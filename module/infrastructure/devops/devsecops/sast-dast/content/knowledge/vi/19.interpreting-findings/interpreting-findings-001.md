# Cấu trúc một phát hiện: quy tắc, vị trí, bằng chứng và khuyến nghị

## Mục tiêu bài học

Khi chạy **SAST** bằng Semgrep hoặc CodeQL, hay **DAST** bằng OWASP ZAP, đầu ra không đơn giản là danh sách “lỗi bảo mật”. Mỗi dòng cảnh báo là một **phát hiện (finding)**: công cụ ghi nhận một mẫu mã, một luồng dữ liệu hoặc một hành vi của ứng dụng có thể liên quan đến rủi ro. Người đọc cần biết **công cụ phát hiện điều gì, ở đâu, dựa vào bằng chứng nào và khuyến nghị xử lý ra sao** trước khi xác nhận hoặc bác bỏ.

Bài học thuộc chương **Đọc kết quả** trong module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, chúng ta phân biệt phân tích bảo mật tĩnh trên **mã nguồn** với kiểm thử động trên **ứng dụng đang chạy**, luyện đọc và xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Ba công cụ xuyên suốt bài là **Semgrep, CodeQL và OWASP ZAP**; ví dụ không phụ thuộc một phiên bản cụ thể.

Sau bài này, bạn có thể:

- Giải thích bốn phần cốt lõi của finding: **quy tắc (rule)**, **vị trí (location)**, **bằng chứng (evidence)** và **khuyến nghị (recommendation)**.
- Đọc các trường đi kèm như **tool/version, rule ID, severity, confidence, CWE, URL, file/line, source/sink, HTTP request/response**.
- Phân biệt **vị trí công cụ chỉ đến** với **nguyên nhân gốc** cần sửa.
- Đánh giá sức mạnh của bằng chứng trong SAST và DAST mà không suy diễn từ tên rule hoặc mã trạng thái.
- Chuẩn hóa finding từ nhiều công cụ, gom trùng, đánh giá false positive và xác định chủ sở hữu xử lý.
- Viết một ticket có bằng chứng, bản sửa đề xuất, kiểm thử hồi quy và trạng thái rõ ràng cho CI/CD.

## 1. Finding không phải kết luận đã khai thác được

Một finding là **tuyên bố có phạm vi** của công cụ: “Tại một vị trí, quy tắc của tôi nhận thấy điều kiện hoặc tín hiệu có thể nguy hiểm”. Tín hiệu có thể:

- Là **pattern cú pháp**: code có gán dữ liệu vào DOM bằng innerHTML.
- Là **đường dữ liệu tĩnh**: giá trị từ request được truyền tới một sink đáng chú ý.
- Là **thuộc tính phản hồi runtime**: cookie phiên không có thuộc tính Secure.
- Là **phản ứng với phép thử có kiểm soát**: một đầu vào thử làm thay đổi phản hồi theo cách cần xác minh.
- Là **lỗi cấu hình hoặc thực thi scanner**: đăng nhập sai, không đến được endpoint, false positive.

Vì vậy phải tách ba câu hỏi:

1. **Rule có khớp hoặc phép đo có xảy ra không?** Đây là tầng quan sát của công cụ.
2. **Điều kiện đó có tạo thành lỗ hổng theo ngữ cảnh thực không?** Đây là tầng xác minh kỹ thuật và chính sách.
3. **Rủi ro đối với sản phẩm là bao nhiêu và cần làm gì?** Đây là tầng đánh giá tác động, ưu tiên và xử lý.

Một match ở innerHTML có thể là vấn đề thật hoặc chỉ xử lý chuỗi cố định; một response HTTP 500 có thể là lỗi xử lý input hoặc lỗi hạ tầng; một cảnh báo “High” chưa phải bằng chứng có thể khai thác. **Không dùng một trường đơn lẻ làm quyết định cuối cùng.**

### Mô hình bốn thành phần

~~~mermaid
flowchart TD
    F["Một security finding"] --> R["1. Quy tắc: nhận diện điều gì và tại sao?"]
    F --> L["2. Vị trí: file/line hoặc URL/endpoint nào?"]
    F --> E["3. Bằng chứng: code path hay request/response nào?"]
    F --> C["4. Khuyến nghị: sửa nguyên nhân và xác minh thế nào?"]
    R --> T["Triage: xác thực ngữ cảnh và tác động"]
    L --> T
    E --> T
    C --> T
    T --> D["Kết luận + owner + mức ưu tiên + test hồi quy"]
~~~

## 2. Trường dữ liệu thường gặp trong một finding

Tên field khác nhau giữa Semgrep, CodeQL, ZAP và các hệ thống quản lý kết quả, nhưng ý nghĩa chung tương đối giống nhau.

| Nhóm | Trường nên tìm | Câu hỏi cần trả lời |
| --- | --- | --- |
| Nguồn quét | tool, tool_version, scanner_profile, scan_id | Công cụ nào đã chạy, cấu hình/rule set nào? |
| Định danh | finding_id, rule_id, fingerprint | Có thể phân biệt và theo dõi cảnh báo này qua các lần chạy không? |
| Quy tắc | title, message, description, CWE, reference | Điều kiện phát hiện và loại điểm yếu được mô tả là gì? |
| Vị trí | file, line, column, function, URL, HTTP method, parameter | Finding gắn với chỗ nào trên code hoặc ứng dụng đang chạy? |
| Bằng chứng | snippet, dataflow, code path, request, response, observed value | Công cụ dựa vào điều gì để nêu cảnh báo? |
| Đánh giá của tool | severity, confidence, risk, level | Mức độ do công cụ gán và độ chắc chắn của tín hiệu là gì? |
| Biện pháp | recommendation, solution, fix, remediation | Công cụ khuyến nghị kiểm soát gì? Có phù hợp root cause không? |
| Bối cảnh | repo, commit, branch, build, deployment, environment, account/role | Kết quả thuộc phiên bản và phạm vi nào? |
| Vòng đời | first_seen, last_seen, status, owner, exception | Ai chịu trách nhiệm, đã được xác minh, xử lý hay ngoại lệ chưa? |

**Không phải finding nào cũng có tất cả trường.** Một rule Semgrep đơn giản có thể chỉ có file/line/message; một CodeQL path query có thể có nhiều bước dataflow; một ZAP alert có thể lưu URL, request/response và parameter nhưng không biết file nguồn. Những trường thiếu cần được xem là **giới hạn bằng chứng**, không tự điền giá trị phỏng đoán.

### “Severity”, “confidence” và “risk” không đồng nghĩa

- **Severity do tool gán:** mức độ nghiêm trọng ước tính của **loại vấn đề**; có thể là ERROR/WARNING/INFO, High/Medium/Low hoặc cấp khác.
- **Confidence:** mức công cụ tin vào điều kiện đã báo hoặc độ chắc chắn của phương pháp phát hiện, **không phải xác suất bị tấn công thành công**.
- **Risk đã triage:** mức ảnh hưởng trong sản phẩm cụ thể, sau khi xem dữ liệu, quyền, tính tiếp cận, biện pháp bảo vệ và tính khả thi.
- **CVSS (nếu tổ chức sử dụng):** phương pháp chấm điểm có các đầu vào cần được xác định đúng; **không tự suy ra điểm CVSS từ một nhãn High**.
- **Priority:** thứ tự xử lý của đội vận hành, có thể còn xét mức phơi lộ, SLA và giá trị tài sản.

Một phát hiện có confidence cao vì **header thật sự thiếu** vẫn có thể có rủi ro thấp hơn dự đoán nếu đó là endpoint công khai không nhạy cảm. Ngược lại, một rule SAST confidence thấp có thể dẫn tới vấn đề quan trọng nếu dữ liệu thật chứng minh có thể truy cập chéo tenant.

## 3. Thành phần thứ nhất: quy tắc (rule)

**Rule** mô tả logic phát hiện. Khi đọc finding, trước hết cần xác định:

1. **Rule ID:** định danh ổn định trong bộ quy tắc, ví dụ demo.javascript.html-parsing-sink.
2. **Tên/tiêu đề:** lời tóm tắt, không thay thế mô tả đầy đủ.
3. **Thông điệp và mô tả:** điều kiện làm rule khớp, giới hạn hoặc giả định.
4. **Loại bằng chứng:** pattern matching, taint/dataflow, phân tích cấu hình, passive/active DAST.
5. **Metadata:** CWE/OWASP, tham chiếu, tags, severity/confidence theo công cụ.
6. **Rule version/config:** phiên bản và cách kích hoạt; cùng mã nguồn có thể nhận kết quả khác nếu rule thay đổi.

### 3.1. Một quy tắc Semgrep minh họa

~~~yaml
rules:
  - id: demo.javascript.html-parsing-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Có thao tác đưa string vào HTML parsing sink.
      Kiểm tra nguồn dữ liệu và sanitizer; nếu chỉ cần văn bản,
      ưu tiên textContent thay cho innerHTML.
    pattern: $ELEMENT.innerHTML = $VALUE
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
~~~

Rule này tìm một **mẫu cú pháp**. Nó không chứng minh $VALUE đến từ người dùng, không biết sanitizer có hợp lệ hay không, và không kiểm tra mọi dạng xây HTML. Cùng rule có thể:

- **Khớp đúng pattern nhưng không có lỗ hổng:** gán nội dung HTML cố định chỉ do ứng dụng tạo.
- **Không khớp dù có rủi ro:** dữ liệu đi qua helper tới insertAdjacentHTML hoặc thư viện DOM khác.
- **Khớp và là vấn đề thật:** dữ liệu URL/API do client kiểm soát đi thẳng vào innerHTML.

Đây là **rule học tập**; phải thử cú pháp và độ phủ bằng Semgrep phiên bản đang dùng trước khi đưa vào CI gate. Đừng coi metadata CWE hoặc confidence do tác giả rule viết là bằng chứng tự động rằng finding đã khai thác được.

### 3.2. Quy tắc CodeQL

CodeQL có thể tìm mẫu AST, quan hệ gọi hàm hoặc luồng dữ liệu qua nhiều hàm, tùy query/library và ngôn ngữ. Với một truy vấn dataflow, finding thường quan trọng ở:

- **Source** (điểm đầu): dữ liệu request, URL, file, message hoặc nguồn chưa tin cậy.
- **Propagation** (lan truyền): phép gán, truyền đối số, trả về hàm, property access.
- **Sink** (điểm cuối): nơi dữ liệu được diễn giải ở ngữ cảnh nguy hiểm.
- **Barrier/sanitizer**: kiểm soát làm biến đổi hoặc chặn dữ liệu, nếu query mô hình hóa được.

**Đường dataflow là mô hình tĩnh**, không phải bản ghi chương trình đã chạy theo đúng đường ấy trong production. Một số đường gọi, framework hoặc sanitizer có thể chưa được engine mô hình hóa, nên cần xác minh ngữ cảnh.

### 3.3. Quy tắc ZAP

OWASP ZAP phân loại các **alert** do passive scan hoặc active scan/rule khác tạo ra. Thông thường cần xem:

- **Alert name** và ID/reference của rule.
- **Risk level** và **confidence** theo cách ZAP gán.
- **Description, solution, reference, CWE/WASC** nếu có.
- **URL, method, parameter, attack/evidence** và message/request/response được liên kết.
- **Passive hay active**; request nào đã thực sự được gửi.

Chức năng và trường có thể thay đổi theo phiên bản ZAP/addon; đọc **bản ghi thực** và mô tả rule thay vì giả định mọi alert đều chứa cùng một bộ trường.

## 4. Thành phần thứ hai: vị trí (location)

**Vị trí** trả lời “công cụ thấy tín hiệu ở đâu?” nhưng chưa trả lời “chỗ nào cần sửa?”. SAST và DAST có cách biểu diễn khác nhau:

| Loại | Vị trí thường gặp | Giới hạn |
| --- | --- | --- |
| Semgrep | Repository path, line, column và đoạn code | Line có thể thay đổi sau commit; pattern không giải thích toàn bộ luồng |
| CodeQL | File/line của sink, source và các bước path nếu query hỗ trợ | Không phải mọi query có path; kết quả phụ thuộc build/database và extractor |
| ZAP | Scheme, host, port, URL, method, parameter, HTTP message | Không tự biết file code hoặc controller nào xử lý |
| IaC/config scanner | File config, key hoặc resource | Cấu hình runtime có thể bị gateway/override thay đổi |

### 4.1. File và dòng phải gắn với commit

~~~text
Repository : demo-frontend
Revision   : example-commit-sha
File       : src/components/banner.js
Line       : 18
Rule ID    : demo.javascript.html-parsing-sink
~~~

Khi sửa code, dòng 18 có thể chuyển thành dòng 25. Tài liệu triage nên lưu **commit SHA, đường dẫn, function, đoạn code hoặc fingerprint** để định vị lại. Không đóng finding chỉ vì “dòng báo lỗi không còn ở vị trí cũ” mà chưa xác định **vấn đề đã được sửa hay chỉ di chuyển**.

### 4.2. Source và sink có thể ở những file khác nhau

~~~mermaid
flowchart LR
    S["src/router.js: đọc URL parameter"] --> H["src/utils/message.js: truyền chuỗi"]
    H --> K["src/components/banner.js: innerHTML"]
    K --> U["Trình duyệt parse HTML"]
~~~

Nếu CodeQL đặt vị trí chính ở **sink**, người sửa có thể cần chỉnh helper, giao diện hoặc API contract. Nếu rule chỉ hiển thị source, phải tìm đường đi tới sink. **Vị trí hiển thị đầu tiên** không nhất thiết là nơi mọi biện pháp bảo vệ cần được đặt.

### 4.3. URL/method/parameter là đơn vị tối thiểu cho DAST

~~~text
Environment : isolated-staging
URL         : https://staging-shop.example.test/account
Method      : GET
Parameter   : q (nếu finding liên quan q)
Test role   : customer-test
Deployment  : example-deploy-sha
~~~

Hai operation **GET /api/orders** và **POST /api/orders** có thể chạy code/kiểm soát khác nhau. Một URL có cả JSON body, path params, query, cookie và header; nếu alert nói “parameter” thì phải xác định **vị trí chính xác của tham số**. Với GraphQL hoặc batch API, một HTTP URL có thể chứa nhiều operation logic; ghi thêm **operationName, field hoặc action** nếu chúng quyết định đường xử lý.

### 4.4. Vị trí lỗi có thể thuộc lớp trung gian

Header bị thiếu có thể do Spring, nginx, API gateway hoặc CDN; response không hợp lệ có thể do WAF, reverse proxy hoặc backend. Vì vậy đừng tự động giao ticket cho file controller chỉ vì URL chứa tên chức năng ấy. Xác định **tầng tạo dữ liệu/điều kiện** trước khi sửa.

## 5. Thành phần thứ ba: bằng chứng (evidence)

Bằng chứng là phần quan trọng nhất khi quyết định **finding thật hay cảnh báo sai**. Nó trả lời: **“Công cụ đã nhìn thấy gì, và điều đó chứng minh tới mức nào?”**

| Bằng chứng | Công cụ thường cung cấp | Có thể chứng minh | Chưa đủ để chứng minh |
| --- | --- | --- | --- |
| Dòng mã khớp pattern | Semgrep | Cấu trúc code thỏa pattern | Source có không đáng tin, đường chạy khả thi và tác động |
| Đường source → sink | CodeQL / taint SAST | Theo mô hình tĩnh có đường dữ liệu | Payload thực tế chạy tới sink trong đúng bản deploy |
| Giá trị/config tại vị trí | SAST/config checks | Một cấu hình hoặc hàm đáng review tồn tại | Cấu hình cuối ở production luôn giống repository |
| HTTP response header | ZAP passive | Header/cookie mà proxy quan sát được | Lỗ hổng đã bị khai thác, rủi ro như nhau ở mọi client |
| Cặp request/response | ZAP active / API test | Hành vi quan sát trong môi trường, thời điểm, principal cụ thể | Mọi role, endpoint hoặc môi trường đều có cùng hành vi |
| DOM cuối cùng trong trình duyệt | Browser tests | Dữ liệu được render như HTML hay text tại luồng đó | Mọi input đều có khả năng thực thi hoặc mọi đường đã được thử |
| Log/audit và trạng thái database test | Integration test, vận hành | Side effect hoặc điều kiện nghiệp vụ đã xảy ra | Tự thân chứng minh root cause nếu thiếu trace |

### 5.1. Bằng chứng SAST: source, propagation, sink

Ví dụ frontend đơn giản:

~~~javascript
function readNotice() {
  return new URLSearchParams(window.location.search).get("notice") || "";
}

function showNotice() {
  const notice = readNotice();
  const target = document.querySelector("#notice");

  // SINK: dữ liệu từ URL đi vào HTML parser.
  target.innerHTML = notice;
}
~~~

Khi một rule báo innerHTML, người triage cần truy ngược:

1. **Source:** location.search chịu ảnh hưởng của URL mà người dùng mở.
2. **Propagation:** readNotice → notice không chuyển thành văn bản an toàn.
3. **Sink:** target.innerHTML đưa nội dung vào HTML parsing context.
4. **Điều kiện chạy:** showNotice có được gọi ở route mà người dùng truy cập không?
5. **Biện pháp hiện có:** có sanitizer, Trusted Types hoặc code chặn đầu vào trước khi tới sink không?
6. **Tác động:** liệu ứng dụng cần render văn bản hay rich HTML? URL có thể được chia sẻ với người khác?

**Cách sửa hợp lý nếu chỉ hiển thị thông báo:** dùng **target.textContent = notice**. Không cần biến URL parameter thành HTML rồi dùng regex tự lọc tag. Việc thấy luồng dataflow đáng nghi tạo cơ sở review mạnh, nhưng đánh giá mức độ phải xem render và đường chạy thật.

### 5.2. Bằng chứng DAST: request và response

Giả sử ZAP quan sát một cookie phiên trong môi trường thử:

~~~http
GET /account HTTP/1.1
Host: staging-shop.example.test
Cookie: session=REDACTED_TEST_COOKIE
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: session=REDACTED_TEST_COOKIE; Path=/; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Phần evidence là **Set-Cookie không có Secure** trong phản hồi quan sát được. Điều đó có thể dẫn tới cảnh báo về thuộc tính cookie, nhưng cần xác minh:

- Cookie này có thực sự là **cookie phiên nhạy cảm** hay chỉ mang trạng thái không bí mật?
- Header tới trình duyệt cuối có giống bản ZAP quan sát không, hay gateway/CDN thay đổi?
- URL được phục vụ trên HTTPS hay có đường HTTP khác trong phạm vi?
- Cookie có được gán lại ở một response khác với chính sách khác không?
- Có cần Secure và các thuộc tính khác theo hợp đồng bảo mật của hệ thống không?

Không viết “đã có hành vi đánh cắp cookie” chỉ từ việc **thiếu một thuộc tính**. Nên viết “cookie phiên được quan sát thiếu Secure trên phản hồi X”, sau đó mô tả rủi ro tiềm năng và biện pháp sửa.

### 5.3. “Evidence” có thể chỉ là một chuỗi marker

Với kiểm thử đầu vào, scanner có thể đưa một chuỗi thử vô hại vào request và tìm lại nó trong response:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

Phản hồi chứa marker không tự chứng minh **XSS**. Cần biết marker nằm trong text node đã escape, giá trị attribute, URL, JSON hay HTML parser đã tạo node em. **Bằng chứng về phản chiếu** và **bằng chứng về khả năng thực thi** là hai mức khác nhau.

### 5.4. Lưu bằng chứng theo nguyên tắc tối thiểu

- Giữ **request ID, URL, method, response status, tên field, đoạn code** và dữ liệu thử cần thiết để tái hiện.
- **Che Authorization, Cookie, API key, token, password, nội dung cá nhân thật** trước khi đưa vào ticket/CI artifact.
- Với dữ liệu nhạy cảm, có thể ghi **“field có mặt: true”**, tên field và hash/ID tổng hợp phù hợp thay vì sao chép giá trị.
- Ghi **môi trường, revision, tài khoản/role thử và thời điểm**.
- Hạn chế quyền xem và thời gian lưu báo cáo theo chính sách bảo mật.

Đừng để quá trình tạo ticket bảo mật trở thành một kênh **lộ credential hoặc dữ liệu người dùng**.

## 6. Thành phần thứ tư: khuyến nghị (recommendation)

Khuyến nghị là **hướng xử lý** do rule/tool hoặc người triage đề xuất. Nó cần trả lời “**sửa nguyên nhân nào, ở đâu, và dùng test nào để xác nhận?**” chứ không chỉ là câu “kiểm tra đầu vào”.

### 6.1. Từ lời khuyên chung sang biện pháp đúng ngữ cảnh

| Finding | Lời khuyên quá chung | Khuyến nghị có thể triển khai |
| --- | --- | --- |
| Dữ liệu URL gán innerHTML | “Sanitize input” | Nếu chỉ cần text, thay bằng textContent; test marker không tạo HTML node |
| API trả passwordHash | “Ẩn trường ở UI” | DTO allowlist phía server; response schema và test field cấm cho mọi role |
| Người dùng thường gọi được thao tác admin | “Thêm đăng nhập” | Kiểm tra permission ở server trước side effect, test user denied/admin allowed |
| MongoDB filter nhận nguyên object từ client | “Escape ký tự đặc biệt” | Xác thực schema/kiểu; server tạo filter cố định, ràng buộc tenant |
| Cookie phiên thiếu Secure | “Cập nhật bảo mật cookie” | Xác định tầng phát hành cookie, thêm thuộc tính phù hợp và đọc phản hồi end-to-end |
| Truy vấn SQL được ghép từ input | “Lọc từ khóa” | Dùng parameterized query/prepared statements; test input không đổi cấu trúc query |

**Khuyến nghị của tool là điểm bắt đầu, không phải lệnh sửa máy móc.** Nó có thể quá chung, không biết framework, chưa tính điều kiện nghiệp vụ, hoặc nêu một cách phòng vệ bổ sung thay vì sửa root cause.

### 6.2. Thế nào là khuyến nghị đủ tốt?

Một khuyến nghị tốt có năm thành phần:

1. **Root cause:** dữ liệu chưa tin cậy được dùng làm HTML source, thiếu kiểm tra permission, serialize entity...
2. **Vị trí/tầng cần sửa:** frontend component, controller/service, serializer, gateway hoặc hạ tầng.
3. **Kiểm soát chính:** safe sink, allowlist, parameterization, server-side authorization, cookie config...
4. **Kiểm soát bổ sung nếu cần:** CSP, monitoring, rate limit, audit hoặc hạn mức.
5. **Tiêu chí chấp nhận:** test nào phải PASS, behavior nào phải bị chặn, bằng chứng nào cần so sánh.

Ví dụ:

> **Nguyên nhân:** banner đưa dữ liệu query parameter vào innerHTML. **Sửa:** chuyển sang textContent vì nghiệp vụ chỉ cần hiển thị chữ. **Kiểm thử:** URL chứa marker HTML phải hiển thị nguyên văn, không sinh node mới; chạy lại SAST và browser test trên bản deploy đã sửa.

### 6.3. Tránh “sửa scanner” thay cho “sửa lỗ hổng”

Các hành vi không đủ để đóng finding:

- Đổi tên biến/file để rule không còn khớp.
- Tắt rule trên toàn repository mà không có phân tích.
- Chặn request thử riêng của scanner trong khi chức năng vẫn sai quyền.
- Dựa vào CSP hoặc WAF nhưng không sửa sink/authorization sai.
- Chỉ xử lý một URL trong khi nhiều route dùng chung service nguy hiểm.
- Đặt trạng thái “accepted” mà không có người phê duyệt, điều kiện và hạn rà soát.

Một suppression/exception có thể hợp lệ khi finding được xác minh không áp dụng hoặc rủi ro được chấp nhận chính thức. Nó cần **bằng chứng, owner và phạm vi hẹp**, không nên chỉ là cách làm pipeline xanh.

## 7. Ví dụ đọc finding của Semgrep

Giả sử một bản quét trên commit thử báo:

~~~text
Tool           : Semgrep
Rule ID        : demo.javascript.html-parsing-sink
Rule severity  : WARNING
File           : src/components/banner.js
Start          : line 9, column 3
Message        : Có thao tác đưa string vào HTML parsing sink
Code           : target.innerHTML = notice;
Repository     : demo-frontend
Revision       : example-commit-sha
Status         : Needs verification
~~~

### Phân tích bốn phần

| Phần | Giá trị trong ví dụ | Cần đọc thêm |
| --- | --- | --- |
| **Quy tắc** | demo.javascript.html-parsing-sink | Chỉ pattern hay taint? Điều kiện khớp chính xác là gì? |
| **Vị trí** | banner.js:9 | Function nào gọi tới? File có nằm trong build đang deploy? |
| **Bằng chứng** | target.innerHTML = notice | Notice lấy từ đâu? Có kiểm soát trước sink không? |
| **Khuyến nghị** | Dùng textContent nếu hiển thị text | Nghiệp vụ có yêu cầu rich HTML không? Cần test nào? |

Người triage không nên ghi “XSS xác nhận” nếu mới biết duy nhất dòng gán innerHTML. Nếu source là URL chưa được kiểm soát và route thực thi có thể truy cập được, finding mạnh hơn nhiều. Ghi rõ **đã quan sát** và **chưa xác minh**.

### Dữ liệu xuất Semgrep

Tùy định dạng và phiên bản, kết quả Semgrep có thể có các trường như **check_id**, **path**, **start/end**, **extra.message**, **extra.severity**, **extra.metadata** hoặc nội dung fix nếu rule cung cấp. Đây là các tên thường gặp, không phải hợp đồng cố định giữa mọi phiên bản/đầu ra. Khi chuẩn hóa, hãy lấy giá trị từ **file kết quả thực tế** và lưu rule/config revision.

## 8. Ví dụ đọc finding của CodeQL

Giả sử CodeQL báo một đường dữ liệu từ URL tới DOM HTML parsing sink:

~~~text
Tool       : CodeQL
Query ID   : example/js/client-input-to-html
Source     : src/router.js:14       location.search
Step       : src/utils/notice.js:7  readNotice()
Sink       : src/components/banner.js:9   target.innerHTML
Severity   : query-specific level
Revision   : example-commit-sha
Status     : Needs verification
~~~

ID và vị trí ở đây là **dữ liệu minh họa**, không phải query ID chính thức của CodeQL. Đọc finding theo thứ tự:

1. **Rule/query:** query nhằm phát hiện kiểu luồng dữ liệu nào? Có mô hình sanitizer hoặc framework không?
2. **Source:** URL có thể bị một bên không tin cậy điều khiển không?
3. **Propagation:** có thao tác chuyển đổi hay kiểm tra nào bị lược trong path không?
4. **Sink:** innerHTML thực sự tạo HTML; DOM có được bảo vệ bởi Trusted Types/sanitizer phù hợp không?
5. **Runtime:** code chạy trên trang nào; user/role nào truy cập; cùng bản deploy không?
6. **Fix:** sửa ở sink, ở ranh giới API, hoặc cả hai để tránh lặp lại lỗi?

### Path visualization không phải trace runtime

Một CodeQL path có thể thể hiện **khả năng luồng dữ liệu theo mô hình phân tích tĩnh**. Nó không chứng minh một request đã chạy trên production, cũng không bảo đảm mọi call target, dynamic dispatch hoặc biến thể framework đều được mô hình hóa. Cần kết hợp review code và test runtime khi quyết định mức độ.

## 9. Ví dụ đọc alert của OWASP ZAP

Một alert minh họa:

~~~text
Tool          : OWASP ZAP
Alert         : Session Cookie Without Secure Flag (tên minh họa)
Risk          : Medium (tool-assigned, ví dụ)
Confidence    : Medium (tool-assigned, ví dụ)
URL           : https://staging-shop.example.test/account
Method        : GET
Parameter     : session cookie
Evidence      : Set-Cookie: session=REDACTED; Path=/; HttpOnly; SameSite=Lax
Environment   : isolated-staging
Revision      : example-deploy-sha
Status        : Needs verification
~~~

### Phân tích bốn phần

- **Quy tắc:** kiểm tra thuộc tính cookie được phát hành. Hãy xem rule áp dụng cho mọi cookie hay chỉ cookie phiên.
- **Vị trí:** response ở GET /account trên staging; không tự suy URL này là nơi cookie được tạo trong code.
- **Bằng chứng:** header Set-Cookie không có Secure tại lớp proxy đã quan sát.
- **Khuyến nghị:** xác định tầng phát hành cookie, đặt thuộc tính Secure cho cookie nhạy cảm trên HTTPS, kiểm tra lại ở client cuối.

### Khi ZAP có trường “attack” hoặc “evidence”

- **Attack** có thể chỉ giá trị thử nghiệm mà rule active đã gửi, **không tự nó chứng minh khai thác thành công**.
- **Evidence** có thể là đoạn response được phát hiện hoặc dữ liệu so sánh; cần đọc cả HTTP message và ngữ cảnh.
- **Risk/confidence** do rule gán có thể hữu ích để ưu tiên triage, nhưng không thay thế kiểm tra môi trường và tác động.
- **Method/URL/parameter** là vị trí quan sát; với lỗ hổng ở gateway, root cause có thể nằm ngoài repository ứng dụng.

Không tự chạy lại các phép active scan lên môi trường ngoài quyền kiểm thử. Với những endpoint ghi/xóa, cần dữ liệu tổng hợp, hạn mức request và điều kiện dừng rõ.

## 10. SARIF: cách biểu diễn finding có cấu trúc

**SARIF (Static Analysis Results Interchange Format)** là một định dạng trao đổi kết quả phân tích tĩnh thường dùng trong các nền tảng code scanning. Nó hỗ trợ biểu diễn tool, rule, message, vị trí, cấp độ và trong những trường hợp phù hợp có thể chứa **code flow**. Một số công cụ có thể xuất SARIF bên cạnh JSON/HTML riêng.

Ví dụ rút gọn cho một phát hiện SAST:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "demo.javascript.html-parsing-sink",
              "shortDescription": { "text": "HTML parsing sink needs review" }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "demo.javascript.html-parsing-sink",
          "level": "warning",
          "message": {
            "text": "Review potentially untrusted string used in innerHTML"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": { "uri": "src/components/banner.js" },
                "region": { "startLine": 9, "startColumn": 3 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **ví dụ tối giản** để đọc các trường, không phải kết quả do Semgrep/CodeQL tạo trực tiếp:

| SARIF field | Ý nghĩa |
| --- | --- |
| version | Phiên bản định dạng, ở đây 2.1.0 |
| runs[].tool.driver | Công cụ và các định danh rule |
| runs[].results[] | Danh sách kết quả của lần phân tích |
| ruleId | Rule mà result tham chiếu |
| level | Cấp độ kết quả theo chuẩn SARIF, không phải điểm rủi ro đã triage |
| message.text | Thông điệp mô tả |
| locations[].physicalLocation | File và vùng code được nêu |

SARIF có thể còn chứa **codeFlows, relatedLocations, partialFingerprints, properties**, nhưng **không phải kết quả nào cũng có**. Nếu không có codeFlows, đừng tự vẽ một đường source→sink rồi trình bày như dữ liệu từ engine. Khi đưa SARIF vào hệ thống quản lý finding, cần giữ mối liên hệ với **tool version, commit và run metadata** từ pipeline.

## 11. Chuẩn hóa báo cáo từ nhiều công cụ

Trong một pipeline DevSecOps, Semgrep, CodeQL và ZAP có thể báo cùng một root cause dưới các tên hoặc mức độ khác nhau. Để tổng hợp, nên có một **mô hình normalized finding** riêng; không cố ép mọi công cụ vào một nhãn chung rồi bỏ mất bằng chứng gốc.

### 11.1. Mẫu bản ghi normalized

~~~yaml
finding:
  id: "internal-demo-001"
  source_tool: "Semgrep"
  source_rule_id: "demo.javascript.html-parsing-sink"
  source_run: "ci-run-example"
  repository: "demo-frontend"
  revision: "example-commit-sha"
  environment: "isolated-staging"

  category:
    title: "Client input reaches HTML parsing sink"
    cwe: ["CWE-79"]
    tool_severity: "WARNING"
    tool_confidence: "MEDIUM"

  location:
    file: "src/components/banner.js"
    line: 9
    function: "showNotice"
    observed_url: "/notices?notice=qa-marker-001"

  evidence:
    source: "location.search"
    sink: "target.innerHTML"
    code_trace_reviewed: true
    runtime_reproduced: false
    sanitized_reference: "evidence://internal-demo-001"

  triage:
    verdict: "needs-information"
    actual_risk: "not-yet-assessed"
    owner: "frontend-team"
    next_action: "Confirm runtime flow and replace HTML sink if only text"

  remediation:
    recommendation: "Use textContent for a plain-text notice"
    regression_test: "DOM contains text, not a parsed element"
    retest_status: "pending"
~~~

Đây là **schema quản trị nội bộ minh họa**, không phải file mà Semgrep, CodeQL hoặc ZAP tự hiểu. Trong thực tế, các trường như runtime_reproduced và actual_risk chỉ được cập nhật khi có bằng chứng; việc một alert xuất hiện từ SAST **không có nghĩa DAST đã chạy**.

### 11.2. Không xóa nguồn gốc khi chuẩn hóa

Hãy lưu đồng thời:

- **Raw tool result** (đã khử dữ liệu nhạy cảm) để đối chiếu.
- **Normalized fields** để lọc, gom nhóm, tạo ticket và thống kê.
- **Link tới commit/build/scan run**, role, policy và thời điểm.
- **Lịch sử triage**, vì rule hoặc severity có thể thay đổi.

Một normalized record chỉ có “CWE-79 / High / file:9” thường **không đủ** để tái hiện hoặc đánh giá. Không bỏ request/response, path trace và lời giải thích confidence chỉ để dashboard gọn hơn.

## 12. Khi nào hai finding là trùng nhau?

**Duplicate** không chỉ dựa trên cùng CWE hoặc cùng URL. Hai công cụ có thể cùng báo CWE-79 nhưng ở **hai source–sink khác nhau**; chúng cần hai bản sửa. Ngược lại, một root cause trong helper chung có thể sinh nhiều vị trí cảnh báo ở các caller.

### Quy tắc gom trùng thực dụng

| Trường hợp | Có thể cùng root cause? | Cần xác minh |
| --- | --- | --- |
| Semgrep và CodeQL đều báo cùng innerHTML ở banner.js | Có thể | Cùng sink, source, luồng gọi và commit? |
| ZAP báo XSS ở hai URL cùng dùng chung component | Có thể | Có dùng chung logic render và cùng bản sửa không? |
| Hai CWE-79 ở hai component khác nhau | Chưa chắc | Có cùng helper/sanitizer lỗi hay độc lập? |
| Cookie thiếu Secure ở nhiều endpoint | Có thể | Cùng cookie và tầng phát hành không? |
| Một finding GET và một finding POST trên cùng route | Chưa chắc | Cùng operation logic/đường kiểm tra không? |
| DAST báo thuộc tính nhạy cảm và SAST báo serialize entity | Có thể | Response chứa field đó do chính serializer được báo không? |

**Fingerprint** do tool tạo hữu ích để theo dõi, nhưng có thể đổi khi code di chuyển hoặc rule cập nhật. Nên lưu cả logic ghép theo root cause, môi trường, chức năng và bằng chứng.

### Không mất dấu vết các phát hiện đã gộp

Ticket cha nên liên kết đến các rule, scan run và vị trí gốc. Khi sửa một helper, phải **retest tất cả endpoint liên quan**, không chỉ endpoint dùng để chứng minh lỗi đầu tiên.

## 13. Quy trình triage từng bước

~~~mermaid
flowchart TD
    A["Nhận finding và lưu nguồn gốc"] --> B["Kiểm tra scope, commit/deploy, tool/rule version"]
    B --> C["Đọc rule và vị trí chính"]
    C --> D["Kiểm tra bằng chứng, source/sink hoặc HTTP message"]
    D --> E{"Đủ bằng chứng kết luận?"}
    E -->|Chưa| N["Needs information: bổ sung test/trace/owner"]
    E -->|Có| F{"Điều kiện thật và trái policy?"}
    F -->|Không| FP["False positive/Not applicable có lý do"]
    F -->|Có| G["True positive: xác định tác động và root cause"]
    G --> H["Ưu tiên, chỉ định owner, phương án sửa"]
    H --> I["Fix + unit/integration/DAST retest"]
    I --> J{"Tiêu chí chấp nhận đạt?"}
    J -->|Không| H
    J -->|Có| K["Resolved/Verified với bằng chứng"]
~~~

### Bước 1 — Xác nhận bối cảnh quét

Đọc trước **repo, commit, branch, deployment, role, target, rule version**. Nếu CodeQL quét commit A nhưng ZAP đang đánh giá bản B, không tự coi hai kết quả thuộc cùng phiên bản. Nếu ZAP không đăng nhập được và chỉ nhận login page, phần quét nghiệp vụ có thể **chưa được thực hiện**.

### Bước 2 — Hiểu điều kiện rule

Xem đó là pattern, taint flow, passive observation hay phép thử active. Một rule pattern có thể cần nhiều xác minh hơn một runtime finding chứa dữ liệu phản hồi cụ thể, nhưng **không có thứ bậc tuyệt đối**: độ mạnh của evidence phụ thuộc điều kiện được chứng minh.

### Bước 3 — Truy vết đúng vị trí

Với SAST: mở file/line đúng revision, xem các hàm gọi, input validation và output encoding/authorization. Với DAST: xem method, URL, parameter, role, request/response và tầng trung gian.

### Bước 4 — So sánh với chính sách và dữ liệu

Một response 200 chứa email có thể đúng ở /api/me nhưng sai ở profile công khai. Một operation admin trả 403 có thể bị chặn vì thiếu CSRF chứ chưa kiểm chứng authorization. **Cần hợp đồng nghiệp vụ và dữ liệu thử có chủ đích**.

### Bước 5 — Xác minh an toàn

Ưu tiên:

- Review code tại source/sink.
- Unit test không gây tác dụng phụ.
- Integration test với fixture và role thử.
- DAST trên **staging được phép**, chỉ với endpoint và payload an toàn, hạn chế tốc độ và số request.
- Quan sát log/test DB và trạng thái sau thao tác nếu finding liên quan quyền hoặc update.

**Không phát lại request nguy hiểm vào production chỉ vì muốn “chắc chắn”.** Nếu không thể tái hiện an toàn, ghi **needs information**, giả định và kế hoạch kiểm chứng phù hợp.

### Bước 6 — Phân loại và đánh giá rủi ro

| Verdict | Định nghĩa làm việc | Hành động |
| --- | --- | --- |
| **True positive** | Điều kiện bảo mật bị vi phạm theo policy và có bằng chứng phù hợp | Sửa, ưu tiên, test lại |
| **False positive** | Rule/công cụ báo nhưng điều kiện nguy hiểm không tồn tại trong ngữ cảnh đã xác minh | Ghi lý do, cải thiện rule/test nếu cần |
| **Needs information** | Thiếu dữ liệu để xác nhận hoặc bác bỏ | Chủ động thu thập thêm bằng chứng |
| **Not applicable** | Phát hiện không áp dụng cho phạm vi/đường chạy được duyệt | Ghi scope và lý do |
| **Duplicate** | Cùng nguyên nhân với finding đã có | Link và giữ bằng chứng riêng |
| **Risk accepted** | Điều kiện có thật nhưng rủi ro được chấp nhận chính thức, có hạn | Owner, phê duyệt, kiểm soát bù trừ và ngày rà soát |

**“Low priority” không phải “false positive”.** Rủi ro thấp có thể vẫn là true positive; một scanner báo High không có bằng chứng đầy đủ cũng có thể còn ở needs information.

### Bước 7 — Kiểm chứng bản sửa

Một finding chỉ nên được xem là **resolved/verified** khi có bằng chứng rằng **nguyên nhân đã được xử lý trên bản sửa phù hợp**. Việc một rule không còn hiện trên dashboard có thể do file không được quét, rule bị tắt hoặc source map thay đổi, không nhất thiết code đã an toàn.

## 14. Từ finding sang ticket có thể xử lý

Ticket tốt cần **cụ thể**, không sao chép nguyên văn alert rồi giao cho developer tự tìm hiểu từ đầu.

### Mẫu ticket đề xuất

~~~text
Title          : Potential DOM XSS in notice banner
Category       : CWE-79 (needs verification)
Source         : Semgrep; supporting CodeQL path if available
Rule / version : demo.javascript.html-parsing-sink / reviewed rule revision
Repo / commit  : demo-frontend / example-commit-sha
Location       : src/components/banner.js:9, showNotice()
Runtime scope  : staging /notices, customer-test; confirmation pending

Observed       : location.search flows toward target.innerHTML
Evidence       : sanitized code snippet and static dataflow path
Not established: No runtime exploit demonstrated
Expected       : Notice is rendered as plain text
Impact         : Browser may interpret untrusted markup if path executes

Root cause     : Plain-text notice is assigned to HTML parsing sink
Recommendation : Use textContent; avoid string-to-HTML conversion
Owner          : frontend-team
Priority       : Awaiting triage of reachability and exposure
Regression     : DOM test confirms marker remains text
Retest         : SAST + browser test on fixed commit
Verdict        : Needs information
~~~

### Những phần không nên bỏ trống

| Mục | Vì sao cần |
| --- | --- |
| Đúng rule/tool/version | Có thể tái hiện và đánh giá độ chính xác |
| File/line hoặc URL/method | Người sửa tìm đúng vị trí |
| Evidence gốc đã redacted | Không phải tự đoán nguyên nhân từ nhãn severity |
| Expected vs observed | Diễn đạt điều kiện được xem là vi phạm |
| Tính khả thi/chưa xác minh | Không gắn nhãn khai thác được khi chưa đủ bằng chứng |
| Owner và next action | Finding có người chịu trách nhiệm |
| Acceptance criteria | Kiểm tra được bản sửa có giải quyết root cause không |

Không đính kèm **cookie/token thật hoặc dữ liệu khách hàng** vào ticket. Nếu nhóm bảo mật cần xem chứng cứ nhạy cảm, sử dụng kho lưu trữ có quyền hạn, thời gian lưu và redaction theo chính sách.

## 15. SAST và DAST liên hệ như thế nào trong một finding?

Một finding có thể bắt đầu từ SAST rồi được kiểm chứng bằng DAST, hoặc ngược lại.

| Hướng | Ví dụ | Lợi ích | Giới hạn cần ghi |
| --- | --- | --- | --- |
| **SAST → DAST** | CodeQL thấy URL input tới innerHTML → browser test | Xác nhận hành vi trên bản deploy | Không thấy trang chưa được auth/crawl đúng |
| **DAST → SAST** | ZAP thấy cookie thiếu Secure → review Spring/gateway | Tìm tầng cấu hình chịu trách nhiệm | Header có thể do CDN/gateway bên ngoài code |
| **SAST + contract test** | Semgrep thấy res.json(entity) → test response fields | Ràng buộc dữ liệu được phép trả | Phải có data classification và fixture |
| **DAST + authorization test** | API trả dữ liệu khác tenant → review service/repository | Chứng minh tác động quyền bằng data test | Chỉ an toàn để thử trên dữ liệu tổng hợp, có quyền |

**Không suy ra rằng hai công cụ đồng ý thì vấn đề chắc chắn khai thác được.** Cùng root cause có thể được nhìn ở hai tầng, nhưng mỗi bằng chứng vẫn cần kiểm tra chất lượng, thời điểm và phạm vi.

### Một finding không nên có hai verdict mâu thuẫn không giải thích

Ví dụ SAST match ở commit A, DAST không thấy lỗi trên staging B. Những khả năng:

- Bản B đã sửa nhưng chưa cập nhật báo cáo SAST.
- DAST chưa vào được đường xử lý hoặc chưa đăng nhập đúng role.
- Rule SAST đã match dữ liệu an toàn.
- Cấu hình CSP/gateway thay đổi hành vi runtime.
- Một chức năng chỉ bật bởi feature flag.

Kết luận đúng là **ghi rõ nguyên nhân chênh lệch và kiểm tra theo cùng revision**, không tự “lấy trung bình” severity hoặc xóa một cảnh báo.

## 16. Kiểm thử hồi quy dựa trên phần “bằng chứng”

Một cách hay để sửa bền vững là biến **điều kiện finding** thành test có thể chạy tự động.

### 16.1. DOM text test

~~~javascript
function renderNotice(target, value) {
  target.textContent = value;
}

test("notice content stays text, not HTML", () => {
  const target = document.createElement("div");
  const marker = "<em>qa-marker-001</em>";

  renderNotice(target, marker);

  expect(target.textContent).toBe(marker);
  expect(target.querySelector("em")).toBeNull();
});
~~~

Test cho thấy **kết quả mong muốn**: marker trông giống HTML vẫn chỉ là văn bản. Không cần dùng payload gây thực thi để kiểm chứng rule DOM XSS này.

### 16.2. API response field test

~~~javascript
test("public profile never exposes internal fields", async () => {
  const response = await request(app)
    .get("/api/users/user-test-101/public")
    .expect(200);

  expect(Object.keys(response.body).sort()).toEqual([
    "avatarUrl",
    "displayName",
    "id"
  ]);
  expect(response.body).not.toHaveProperty("passwordHash");
  expect(response.body).not.toHaveProperty("internalNotes");
});
~~~

Test cần test app/fixture của dự án và hợp đồng response rõ ràng. Nếu các trường tùy chọn hoặc API version thay đổi, dùng schema/allowlist có chủ đích thay vì nới tất cả property một cách mặc định.

### 16.3. Authorization test: kiểm tra cả side effect

~~~text
Given : user-test không có report:generate
When  : gửi POST /api/admin/reports/jobs trên fixture sandbox
Then  : bị từ chối theo policy và KHÔNG có job nào được tạo

Given : admin-test có report:generate
When  : gửi cùng request sandbox hợp lệ
Then  : được phép và chỉ tạo job fixture đã phê duyệt
~~~

**HTTP 403 không đủ** nếu job hoặc thay đổi quyền đã xảy ra trước khi trả lỗi. Test phải xác nhận side effect dựa trên queue/database/audit ở môi trường thử.

### 16.4. Retest phải theo đúng phiên bản

Ghi:

- **Finding ID/rule ID** và vị trí ban đầu.
- **Commit sửa**, deployment revision và môi trường test.
- Test nào trước đó FAIL, sau sửa PASS.
- SAST/DAST có chạy đủ rule/role/URL không?
- Có xảy ra **scan incomplete**, tool timeout hoặc mất credential không?

Không đóng finding chỉ vì một lần chạy cho kết quả “0 alerts” nhưng scanner không truy cập được phần ứng dụng cần kiểm thử.

## 17. CI/CD: báo cáo phải thể hiện cả kết quả và độ phủ

~~~mermaid
flowchart LR
    C["Commit / pull request"] --> S["Semgrep + CodeQL"]
    S --> B["Build và unit/integration tests"]
    B --> D["Deploy staging"]
    D --> Z["ZAP / API tests được phép"]
    Z --> N["Chuẩn hóa finding + evidence + coverage"]
    N --> T["Triage: verdict, severity thực, owner"]
    T --> G{"Chính sách phát hành"}
    G -->|Phải sửa| F["Fix + regression tests + retest"]
    F --> C
    G -->|Đạt điều kiện| R["Lưu báo cáo và cleanup"]
~~~

### Các loại trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành động pipeline |
| --- | --- | --- |
| **Completed, no findings** | Không thấy finding trong phạm vi/rule đã chạy | Ghi độ phủ, không coi là chứng nhận toàn hệ thống |
| **Completed, with findings** | Có cảnh báo cần triage | Tạo ticket, áp policy theo mức xác minh |
| **Verified security issue** | Vi phạm bảo mật được xác nhận | Chặn hoặc ưu tiên theo quy định phát hành |
| **Incomplete auth/coverage** | Không quét được role/route/luồng cần thiết | Sửa cấu hình và chạy bổ sung |
| **Tool/environment failure** | Runner, rule config, mạng hoặc staging lỗi | Không biến lỗi công cụ thành PASS |
| **Stopped for safety** | Vượt scope, tạo tác động hoặc tải quá mức | Dừng, thông báo owner, không tự retry mù |
| **Risk accepted with expiry** | Rủi ro đã xác minh được chấp nhận có điều kiện | Theo dõi owner, hạn rà soát và biện pháp bù trừ |

### Nên áp gate thế nào?

Một cách làm có thể là:

1. Trên PR, chạy Semgrep/CodeQL với **rule đã hiệu chuẩn**, kết hợp unit test.
2. Sau deploy staging, xác nhận health/auth và chạy ZAP trong scope được phép.
3. So sánh findings mới với baseline, fingerprint và lịch sử triage.
4. Chặn theo **chính sách ưu tiên, mức chắc chắn và loại lỗ hổng**; không mặc định mọi WARNING đều chặn.
5. Phân loại lỗi công cụ/độ phủ không đầy đủ riêng, tránh báo “clean” khi job không chạy.
6. Cho phép ngoại lệ có owner, lý do, phạm vi và hạn hết hiệu lực.
7. Theo dõi **mean time to triage**, **mean time to remediate**, **false-positive rate** và **coverage** với định nghĩa mẫu số rõ.

**Khác biệt quan trọng:** số finding giảm có thể do sửa lỗi thật, rule bị tắt, file bị loại khỏi scan hoặc API không còn được truy cập. Phải so sánh **độ phủ và cấu hình** trước khi dùng biểu đồ xu hướng làm KPI.

## 18. Bài tập đọc kết quả: ba finding từ một lần kiểm tra

Giả sử ứng dụng demo-shop trên staging có kết quả:

~~~text
F-01 — Semgrep
Rule      : demo.javascript.html-parsing-sink
Location  : src/ui/banner.js:18
Evidence  : banner.innerHTML = notice
Context   : notice được lấy từ một helper chưa review
Severity  : WARNING

F-02 — CodeQL
Query     : example/js/client-input-to-html
Location  : source src/router.js:8 -> sink src/ui/banner.js:18
Evidence  : đường dữ liệu tĩnh từ location.search đến innerHTML
Severity  : query-defined level

F-03 — ZAP
Rule      : Cookie without Secure attribute (minh họa)
Location  : GET https://staging-shop.example.test/account
Evidence  : Set-Cookie: session=REDACTED; Path=/; HttpOnly
Risk      : Medium (tool-assigned, minh họa)
~~~

### Câu hỏi

1. F-01 và F-02 có chắc là **hai lỗ hổng riêng** không?
2. F-02 đã chứng minh trình duyệt có thực thi mã ngoài ý muốn chưa?
3. F-03 nên sửa trong file banner.js có được không?
4. Nếu F-03 chỉ xuất hiện trên staging, có thể đóng “false positive” ngay không?
5. Bạn cần bổ sung những thông tin nào trước khi quyết định mức ưu tiên?
6. Nếu sau khi sửa F-01, Semgrep không còn báo nhưng browser vẫn dùng innerHTML ở helper khác, có thể đóng không?

### Đáp án tham khảo

**1.** Chưa chắc. Hai finding có cùng **sink** và có thể cùng root cause. Kiểm tra source, hàm gọi, commit, path và bằng chứng. Nếu cùng nguyên nhân, gộp ticket nhưng giữ hai nguồn báo.

**2.** Chưa. CodeQL trình bày đường dataflow theo mô hình tĩnh. Cần kiểm tra đường chạy, ngữ cảnh DOM, sanitizer và kiểm thử an toàn trên staging.

**3.** Không. F-03 thuộc **cookie response**, cần tìm nơi cookie được cấp tại ứng dụng, middleware hoặc gateway. Vị trí URL không cho biết chính xác file cần sửa.

**4.** Không tự động. Phải xác minh cookie/đường phục vụ, khác biệt cấu hình giữa môi trường và chính sách. Nếu chỉ staging bị lỗi cấu hình, finding có thể vẫn thật **ở staging** nhưng mức ảnh hưởng/quyết định xử lý khác.

**5.** Bản deploy/commit, rule/tool version, source–sink hoặc HTTP message, tài khoản/role, khả năng tiếp cận, loại dữ liệu bị ảnh hưởng, cấu hình bảo vệ hiện có và độ phủ test.

**6.** Không. Cần test behavior sau sửa và rà cùng root cause ở những caller/sink khác. Hết cảnh báo của một rule không chứng minh toàn bộ đường dữ liệu đã an toàn.

### Bài tập mở rộng: viết một ticket

Hãy chọn F-02, ghi **rule, vị trí, bằng chứng, điều chưa xác minh, khuyến nghị và regression test** theo mẫu mục 14. Tránh câu “XSS chắc chắn” nếu chưa có bằng chứng runtime; hãy mô tả **potential DOM XSS** và bước xác minh cụ thể.

## 19. Sai lầm thường gặp khi đọc báo cáo

| Sai lầm | Hệ quả | Cách đọc đúng |
| --- | --- | --- |
| Coi severity cao là lỗ hổng đã chứng minh | Ưu tiên sai, false positive | Xem rule, evidence, môi trường và tác động |
| Chỉ đọc title, bỏ rule ID | Không biết điều kiện hoặc version | Xem logic rule và metadata |
| Chỉ nhìn file/line | Bỏ sót source/sink và caller | Trace dữ liệu/call context |
| Coi CodeQL path là trace runtime | Khẳng định quá mức về tính khai thác | Xác minh trên đúng bản deploy |
| Coi ZAP response 200 là thành công của phép khai thác | Nhầm HTTP status với hành vi bảo mật | Đọc body/DOM/side effect và hợp đồng |
| Coi HTTP 403 là phân quyền đã an toàn | Có thể bị chặn bởi CSRF hoặc vẫn có side effect | Kiểm tra principal, log và dữ liệu |
| Coi reflection của marker là XSS | False positive | Kiểm tra context và DOM |
| Coi thiếu cookie flag là đã đánh cắp session | Suy diễn tác động | Xác minh cookie, đường TLS và rủi ro |
| Chép raw token/PII vào ticket | Tạo rò rỉ mới | Redact và lưu bằng chứng tối thiểu |
| Sửa theo câu recommendation chung | Không giải quyết root cause | Đề xuất biện pháp theo context và test |
| Gộp mọi finding cùng CWE | Mất lỗi độc lập | Gom theo cùng source/sink/root cause |
| Tắt rule để dashboard xanh | Bỏ sót lỗi thật | Triage, suppression hẹp có lý do |
| Đóng khi dòng code di chuyển | Finding vẫn tồn tại ở nơi khác | Liên kết commit/fingerprint và retest |
| Chạy lại DAST ngoài scope để chứng minh | Gây tác động không được phê duyệt | Staging/fixture, scope và ngân sách rõ |
| Báo “0 findings” khi scanner không đăng nhập | False negative do thiếu độ phủ | Báo incomplete auth và chạy bổ sung |

## 20. Checklist kiểm chứng finding trước khi bàn giao

**1. Quy tắc**

- [ ] Ghi đúng tool, phiên bản, scan run, rule ID và mô tả.
- [ ] Biết rule thuộc pattern, dataflow, passive hay active scan.
- [ ] Tách tool severity/confidence khỏi rủi ro đã triage.
- [ ] Ghi CWE/OWASP chỉ khi có căn cứ phù hợp với loại điểm yếu.

**2. Vị trí**

- [ ] Có repository/commit/file/line/function hoặc URL/method/parameter.
- [ ] Đã kiểm tra đúng bản build/deploy, role và môi trường.
- [ ] Biết vị trí scanner chỉ ra có phải root cause không.
- [ ] Đã kiểm tra những caller/endpoint cùng dùng logic liên quan.

**3. Bằng chứng**

- [ ] Có code snippet, đường source–sink hoặc HTTP request/response tương ứng.
- [ ] Phân biệt điều đã quan sát với điều còn suy đoán.
- [ ] Đã xem input validation, sanitization, authorization và tầng trung gian.
- [ ] Với thao tác ghi/quyền, đã xác minh side effect trên dữ liệu thử.
- [ ] Đã khử cookie, token, API key và dữ liệu nhạy cảm khỏi artifact.

**4. Khuyến nghị và xử lý**

- [ ] Khuyến nghị sửa đúng root cause, không chỉ suppress warning.
- [ ] Có owner, mức ưu tiên, deadline và cơ chế ngoại lệ theo policy.
- [ ] Có unit/integration/DAST regression test phù hợp.
- [ ] Đã retest trên commit/bản deploy đã sửa; không dựa chỉ vào việc alert biến mất.
- [ ] Kết luận true positive, false positive, duplicate, needs information hoặc accepted risk có lý do.

**5. CI/CD và báo cáo**

- [ ] Có dữ liệu độ phủ: file/ngôn ngữ, endpoint/role/operation và rule đã chạy.
- [ ] Tool failure, incomplete auth/coverage và safety stop không bị coi là PASS.
- [ ] Bằng chứng được liên kết tới rule/scan run mà không công bố secret.
- [ ] Các finding trùng được liên kết nhưng không mất dấu vết gốc.
- [ ] Có số liệu theo dõi chất lượng triage, thời gian xử lý và kết quả retest.

## Ghi nhớ

Một finding bảo mật hữu ích phải trả lời đủ bốn câu hỏi: **quy tắc nào phát hiện**, **ở vị trí nào**, **bằng chứng cụ thể là gì** và **khuyến nghị nào xử lý nguyên nhân gốc**. Với **SAST**, vị trí thường là file/line cùng pattern hoặc đường source–sink; với **DAST**, đó là URL/method, request/response và hành vi runtime. **Severity và confidence của công cụ không thay thế đánh giá rủi ro thực tế.** Hãy triage có căn cứ, tách phần đã thấy khỏi phần chưa kiểm chứng, lưu bằng chứng đã khử bí mật và biến khuyến nghị thành kiểm thử hồi quy. Khi kết hợp Semgrep, CodeQL và ZAP trong CI/CD, **độ phủ, trạng thái quét và chất lượng bằng chứng** quan trọng không kém số lượng cảnh báo.
