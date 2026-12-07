# Đánh giá quy tắc tùy chỉnh, khả năng giải thích và chất lượng bằng chứng

## Mục tiêu bài học

Hai công cụ có thể cùng gắn nhãn **SQL injection**, **XSS** hoặc **SSRF**, nhưng tạo ra chất lượng kết quả rất khác nhau. Một công cụ tìm được nhiều dòng code đáng ngờ nhưng không nói rõ dữ liệu đến từ đâu; một công cụ khác cho thấy đường source → sink; một scanner động lại ghi được request/response nhưng khó xác định đoạn mã chịu trách nhiệm. Câu hỏi khi lựa chọn công cụ không chỉ là **“có phát hiện không?”**, mà còn là **“có viết được quy tắc theo đặc thù ứng dụng, người xử lý có hiểu và xác minh được vì sao bị báo, và bằng chứng có đủ để quyết định sửa hay không?”**

Bài học thuộc chương **Lựa chọn công cụ** của module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt phân tích tĩnh **SAST** với kiểm thử động **DAST**, lựa chọn kỹ thuật đúng để phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc/xác minh kết quả, xử lý cảnh báo sai và tích hợp **Semgrep, CodeQL, OWASP ZAP** vào CI/CD.

Bài này tập trung vào **ba trục đánh giá công cụ**:

1. **Quy tắc tùy chỉnh (custom rules):** đội có thể diễn đạt chính sách riêng bằng pattern, dataflow query hoặc kiểm tra HTTP/runtime đến mức nào?
2. **Khả năng giải thích (explainability):** finding có diễn giải được rule, vị trí, điều kiện, đường đi dữ liệu và giới hạn của kết luận không?
3. **Chất lượng bằng chứng (evidence quality):** dữ liệu gốc có đủ cụ thể, đúng phiên bản, tái hiện được, không chứa bí mật và có thể hỗ trợ triage/retest không?

Sau khi hoàn thành, bạn có thể:

- Chọn **SAST hay DAST** theo đối tượng quan sát và loại giả thuyết muốn kiểm tra, không ép một công cụ làm nhiệm vụ ngoài phạm vi.
- Viết một **đặc tả rule** gồm mục đích, source/sink/điều kiện, negative cases, độ nghiêm trọng dự kiến và giới hạn.
- Phác thảo rule **Semgrep** theo cấu trúc mã và hướng xây rule taint; hiểu khi nào cần **CodeQL** path query hoặc **ZAP** script/add-on.
- Thiết kế bộ test **positive/negative/edge cases** và đánh giá **precision, recall, false positives, false negatives** đúng mẫu số.
- Kiểm tra **nguồn gốc và độ đầy đủ của evidence**: file/line/commit/source–sink hoặc URL/method/role/request/response.
- Dùng scorecard thử nghiệm thực tế, lựa chọn công cụ theo use case và đánh giá chi phí bảo trì custom rules.
- Đưa custom rule vào CI/CD với kiểm thử rule, review, versioning, suppression, quality gate và kế hoạch rollback.

## 1. Ba trục đánh giá không thay thế nhau

Một quy tắc có thể **phát hiện đúng loại code** nhưng sinh ra hàng trăm cảnh báo không thể triage. Một alert ZAP có thể có request/response rất rõ nhưng thiếu bối cảnh **quyền và root cause**. Một query CodeQL có thể mô hình hóa đường dataflow liên hàm nhưng chưa hiểu wrapper riêng của hệ thống.

| Trục | Câu hỏi cốt lõi | Bằng chứng đánh giá |
| --- | --- | --- |
| **Khả năng tùy chỉnh** | Diễn đạt được điều kiện bảo mật riêng mà không tạo quá nhiều nhiễu? | Rule/query/script, tests dương/âm, khả năng mô hình hóa framework |
| **Khả năng giải thích** | Developer có biết chính xác **vì sao** kết quả xuất hiện? | Rule ID, vị trí, source/sink, trace, request/response, điều kiện thiếu |
| **Chất lượng bằng chứng** | Có đủ căn cứ để tái hiện, phân loại, sửa và retest? | Commit/deploy, scope, role, proof, sanitizer/guard, artifact, status |

Chúng liên hệ nhưng không đồng nhất:

- Custom rule **dễ viết** không nhất thiết **đúng** hoặc **giải thích tốt**.
- Path trace **dài** không tự chứng minh exploit; nhiều bước có thể do mô hình tĩnh.
- DAST response khác biệt **không tự xác nhận lỗ hổng**, có thể do gateway, cache, lỗi ứng dụng hoặc phiên.
- Một rule cho ra ít false positives trên **bộ test tự chọn** chưa chắc hiệu quả ở repository lớn, nhiều framework.

**Nguyên tắc:** phải kiểm tra cùng lúc **đúng vấn đề cần tìm**, **mức độ chứng minh được** và **chi phí xử lý hậu quả của kết quả**.

## 2. Bắt đầu từ câu hỏi bảo mật, không bắt đầu từ tên scanner

Hãy mô tả điều cần xác minh trước khi chọn engine:

| Nhu cầu của hệ thống | Bằng chứng lý tưởng | Hướng công cụ phù hợp |
| --- | --- | --- |
| Cấm một API không an toàn trong JavaScript | AST match tại lời gọi, vị trí và rule ID | Semgrep structural rule hoặc CodeQL AST query |
| Theo request parameter qua service tới SQL sink | Dataflow source → propagation → sink và điều kiện bảo vệ | CodeQL path query hoặc Semgrep taint khi khả năng engine/rule phù hợp |
| Kiểm tra middleware authorization có thực sự bảo vệ operation | Test principal/role/object và side effect | API integration test và DAST/HTTP observation |
| Cookie phiên thiếu cờ phù hợp ở proxy cuối | Header thực tế trên đúng deploy | ZAP passive/HTTP assertion |
| Kiểm tra cấu hình secret trong code | Tệp, dòng, mẫu và quy định xử lý | SAST/secret scanning với xác minh phù hợp |
| Kiểm tra API trả trường dữ liệu không được phép | Request/response theo role và DTO serializer | DAST/API tests + SAST review của serializer |
| Thực thi policy custom cho một HTTP response | Rule passive trên message hoặc contract test | ZAP passive scan script/add-on, API test |
| Thấy request tới đích URL bị cấm sau redirect | Đích thực, egress log và trạng thái mock | Integration network test + DAST có kiểm soát |

**Không đánh giá Semgrep/CodeQL là yếu vì không tự cung cấp request/response runtime**, và không đánh giá ZAP là yếu chỉ vì không chỉ ra chính xác tệp Java. Đó là khác biệt **đơn vị quan sát** của SAST và DAST.

### Một sơ đồ lựa chọn dựa trên nguồn bằng chứng

~~~mermaid
flowchart TD
    A["Cần kiểm chứng điều gì?"] --> B{"Điều kiện nằm trong mã hay hành vi runtime?"}
    B -->|Mã, cấu trúc hoặc luồng dữ liệu| C{"Chỉ cần pattern hay phải theo dataflow?"}
    C -->|Pattern/cấu trúc| D["Semgrep pattern hoặc CodeQL AST"]
    C -->|Liên hàm/source-sink| E["CodeQL path query / Semgrep taint phù hợp"]
    B -->|HTTP/session/gateway/response| F["ZAP + API/browser tests"]
    D --> G["Kiểm thử rule và khả năng giải thích"]
    E --> G
    F --> H["Đúng deploy/role/coverage và side effect?"]
    G --> I["Triage và evidence rubric"]
    H --> I
    I --> J["Pilot, đo chất lượng và lựa chọn"]
~~~

## 3. Một custom rule tốt cần bản đặc tả có thể kiểm thử

Trước khi viết YAML, QL hay script, hãy lập một **rule specification**. Nếu không, người viết thường tối ưu cho một ví dụ dễ phát hiện, rồi phát hiện hàng chục false positives trong code thực.

~~~yaml
rule_specification:
  id: "org.javascript.untrusted-html-rendering"
  purpose: "Tìm đường dữ liệu bên ngoài tới HTML parsing sink"
  category: "potential-dom-xss"
  target_languages: ["javascript", "typescript"]
  target_frameworks: ["browser-dom"]
  source_model:
    - "location.search"
    - "URLSearchParams từ URL do người dùng điều khiển"
  sink_model:
    - "element.innerHTML"
    - "element.insertAdjacentHTML"
  accepted_controls:
    - "Dùng textContent khi chỉ cần hiển thị văn bản"
    - "Sanitizer rich-HTML đã được kiểm định theo ngữ cảnh"
  expected_true_cases:
    - "Input URL chưa kiểm soát được gán vào innerHTML"
  expected_false_cases:
    - "HTML hằng do developer viết"
    - "Input được chuyển thành textContent"
  severity_policy: "Do đội triage xác định theo tác động thực"
  test_owner: "frontend-security"
  review_cycle: "Khi đổi framework/ruleset và theo lịch"
~~~

Đây là **YAML mô tả yêu cầu nội bộ**, không phải cấu hình của Semgrep, CodeQL hoặc ZAP. Các trường accepted_controls là **giả thuyết kiểm soát** phải được kiểm thử; đặt tên một hàm là sanitize() không tự làm đầu vào an toàn.

### Danh sách câu hỏi đặc tả

1. **Mối đe dọa:** rủi ro là loại nào và ảnh hưởng nào thực sự cần ngăn?
2. **Đối tượng:** ngôn ngữ, framework, API version, endpoint, deployment nào?
3. **Nguồn tin cậy:** dữ liệu client, queue, database hay cấu hình có quyền gì?
4. **Điểm nhạy cảm:** API nào thực sự biến dữ liệu thành lệnh/query/HTML/URL/file path?
5. **Kiểm soát:** parameterization, output encoding, authorization, schema validation có đúng ngữ cảnh không?
6. **Các trường hợp không báo:** test, generated code, hằng số, wrapper đã kiểm định?
7. **Điều kiện triage:** finding là tín hiệu cần xem hay đủ mạnh để chặn merge?
8. **Độ phủ:** quy tắc có thấy dữ liệu qua helper, alias, async callback, framework extension không?
9. **Ai duy trì:** owner, phiên bản, test suite, SLA sửa false positive?
10. **Bằng chứng đầu ra:** cần hiện file/line, path, request/response, role và reproduction steps nào?

Một rule specification tốt giúp so sánh **cùng một nhiệm vụ** trên nhiều giải pháp mà không biến benchmark thành cuộc thi ai có nhiều cảnh báo hơn.

## 4. Semgrep: quy tắc cấu trúc dễ đọc nhưng có giới hạn

Semgrep có thể viết rule bằng mẫu cú pháp mã. Đây thường là cách bắt đầu nhanh cho **API misuse, cấm hàm không an toàn, cấu trúc code trái chuẩn** và một số guardrail theo framework.

### 4.1. Ví dụ phát hiện gán vào HTML parsing sink

~~~yaml
rules:
  - id: org.javascript.review-innerhtml
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Có lời gán vào innerHTML. Xác minh nguồn dữ liệu,
      sanitizer phù hợp ngữ cảnh và cân nhắc textContent.
    pattern: $ELEMENT.innerHTML = $VALUE
    metadata:
      category: security
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
      confidence: LOW
~~~

Đây là ví dụ **rule structural matching**, không tự chứng minh **$VALUE do attacker điều khiển**. Một số báo cáo sẽ chỉ đánh dấu vị trí lời gán:

~~~javascript
const notice = new URLSearchParams(window.location.search).get("notice");
document.querySelector("#notice").innerHTML = notice || "";
~~~

Nhưng nó cũng có thể báo trường hợp:

~~~javascript
const fixedHelp = "<strong>Welcome</strong>";
document.querySelector("#help").innerHTML = fixedHelp;
~~~

**Cùng match không đồng nghĩa cùng rủi ro**. Rule giúp phát hiện vị trí phải review; để đánh giá XSS cần xác định nguồn, điều kiện thực thi và cách browser xử lý dữ liệu.

### 4.2. Ví dụ rule test dương và âm

~~~javascript
// ruleid: org.javascript.review-innerhtml
const raw = new URLSearchParams(location.search).get("q") || "";
document.getElementById("output").innerHTML = raw;

// ruleid: org.javascript.review-innerhtml
document.getElementById("help").innerHTML = "<b>Help</b>";

// ok: org.javascript.review-innerhtml
document.getElementById("output").textContent = raw;
~~~

Các nhãn **ruleid/ok** thể hiện ý tưởng xây **fixture kiểm thử Semgrep rule**; cần chạy bằng CLI đã pin, kiểm tra cú pháp/tính năng và bảo đảm fixture được test runner nhận đúng. Fixture thứ hai cho thấy rule structural **cố tình phát hiện cả hằng số**: nếu yêu cầu là chỉ cảnh báo **nguồn không tin cậy**, precision của pattern này có thể chưa đạt.

### 4.3. Quy tắc taint cần nhiều cấu phần hơn

Khi mục tiêu là **“đầu vào không tin cậy tới sink nguy hiểm”**, phải định nghĩa:

- **Source**: ví dụ tham số HTTP, URL query, message queue.
- **Propagation**: gán biến, tham số, return value, property, helper và thư viện.
- **Sink**: phương thức biến dữ liệu thành cú pháp SQL/HTML/shell hoặc network destination.
- **Sanitizer/barrier**: kiểm soát **đúng loại sink**, có thể bị bỏ sót nếu model quá hẹp.
- **Scope**: liên hàm, thư viện ngoài, template hoặc framework theo khả năng engine được dùng.

Ví dụ **khung tư duy**, không phải bản quy tắc taint hoàn chỉnh:

~~~yaml
taint_rule_design:
  source: "Giá trị lấy từ URL query của trình duyệt"
  propagation: "Qua biến, hàm format, component props"
  sink: "Gán HTML chưa tin cậy vào innerHTML"
  sanitizer: "Sanitizer rich-HTML đã được chứng minh đúng ngữ cảnh"
  expected_trace: "URL query -> component prop -> DOM sink"
  known_gaps: "Framework helpers và lời gọi động chưa được mô hình hóa"
~~~

Rule taint Semgrep thật sử dụng định dạng rule/engine phù hợp (ví dụ **mode: taint** với các định nghĩa source/sink/sanitizer). Phải kiểm tra **phiên bản/cấp tính năng và khả năng xử lý liên hàm thực tế** trước khi khẳng định rule sẽ theo được một luồng phức tạp.

### 4.4. Khi nào Semgrep phù hợp?

**Phù hợp:** cần rule nhanh, dễ review, ví dụ cụ thể, có thể kiểm thử cùng code trong repository, phát hiện mẫu cấu trúc hoặc một số dataflow mà engine hỗ trợ. **Không nên kỳ vọng:** mọi rule cấu trúc đều có path trace, mọi alias/callback/framework được theo dõi, hoặc một match tự động là lỗ hổng có thể khai thác.

## 5. CodeQL: custom query khi cần mô hình chương trình và đường dataflow

CodeQL cho phép đặt câu hỏi trên một **database biểu diễn chương trình**; tùy ngôn ngữ và thư viện, người viết có thể dùng AST, control flow, dataflow/taint models và xây query phân tích một điểm hoặc **path query**.

### Khả năng thường cần đánh giá

- Truy vấn được những **node/method/call/property** nào của ngôn ngữ?
- Có phân biệt **nguồn dữ liệu** với **sink** và các bước trung gian không?
- Có mô hình riêng cho framework/library hiện dùng không?
- Path query có trả **source, sink và các bước truy vết** với thông điệp hữu ích không?
- Custom query có kiểm thử dương/âm và benchmark performance trên database lớn không?
- Query pack dependencies và database/extractor có tương thích phiên bản công cụ không?

### 5.1. Khung logic query, không phải CodeQL có thể chạy ngay

~~~text
QUERY DESIGN: Potential dynamic SQL in Java/Spring

FROM:
  - HTTP request parameter/body field (source)
VIA:
  - Controller -> Service -> Repository
TO:
  - SQL execution API consuming constructed query text (sink)
EXCLUDE / REVIEW:
  - Parameter binding correctly preserves value as data
  - Custom query helper has proven safe semantics
OUTPUT:
  - Rule ID and primary sink location
  - Source and source-to-sink path if supported
  - Clear recommendation and limitations
~~~

Đây là **đặc tả query ở dạng pseudo**, cố ý không trình bày là QL hoàn chỉnh. Một implementation CodeQL thật phải dùng **API QL và library/model được hỗ trợ bởi version cụ thể**, biên dịch query, tạo database từ dự án thử, kiểm chứng path, chạy test và đo chi phí.

### 5.2. Evidence của một path query

~~~text
Rule: org/java/untrusted-dynamic-sql
Repository: demo-orders
Revision: example-commit-sha

1. SOURCE        OrderController.java:22    @RequestParam code
2. PROPAGATION   OrderService.java:41       search(code)
3. CONSTRUCTION  OrderRepository.java:67    "SELECT ... '" + code
4. SINK          OrderRepository.java:68    jdbcTemplate.query(sql, ...)

Interpretation: dynamic SQL text constructed with externally influenced data.
Open questions: authorization, branch reachability, runtime deployment and query API.
~~~

Đường dataflow giúp developer **định vị nguyên nhân**, nhưng là **mô hình tĩnh**, không phải log cho thấy request đã chạy thật. SAST có thể không nhìn thấy proxy guard, reflection, native methods hoặc wrapper riêng. Nếu sink được tham số hóa đúng, path mô hình thiếu sanitizer có thể dẫn tới false positive.

### 5.3. Chi phí custom query và mô hình liên hàm

Một query CodeQL quá rộng có thể tăng đáng kể thời gian chạy hoặc tiêu thụ tài nguyên. Cần đo:

- **Thời gian tạo database** và khả năng build/extract module.
- **Thời gian chạy riêng query**, mức bộ nhớ và timeout trên các repository đại diện.
- Số result thực, số kết quả lặp do nhiều paths và chi phí triage.
- Khả năng nâng cấp query pack, library API và dataflow models.
- Sự ổn định của path khi refactor, thay framework hoặc dependency.

**Đừng chọn CodeQL chỉ vì muốn báo cáo dài hơn.** Nếu chỉ cần phát hiện một API cấm rõ ràng, rule Semgrep cấu trúc có thể dễ bảo trì hơn. Nhưng nếu phải chứng minh đường liên hàm và triage theo source–sink, query có dataflow thường cung cấp ngữ cảnh hữu ích hơn.

## 6. OWASP ZAP: custom policy trên HTTP và runtime

ZAP quan sát HTTP/WebSocket/ứng dụng đang chạy qua proxy, các rule passive/active, context/authentication và các bước khám phá. Tùy add-on/version, có thể mở rộng bằng **scripts, rules hoặc integration**.

### 6.1. Passive custom check

Ví dụ đội muốn mọi response HTML được phát hành qua HTTPS trên staging có chính sách header nhất định. Một passive check phù hợp:

~~~text
CUSTOM PASSIVE CHECK (pseudocode)
INPUT: HTTP request and response already collected by ZAP
IF:
  response content-type is HTML
  AND route belongs to approved application scope
  AND required header is absent or violates policy
THEN:
  generate an alert with
    rule ID, method, URL, observed response headers,
    policy expected value, confidence and remediation note
ELSE:
  no alert
~~~

Đây là **pseudocode**, không phải API script native của ZAP. Cần implement theo loại script/add-on và callback phù hợp của phiên bản được pin, test cả case có/không header và các proxy routes.

Một passive rule chỉ phân tích message đã có **không tự khám phá mọi URL**. Nếu scanner chỉ quan sát trang login, việc không báo trên API private **không chứng minh API private đạt policy**.

### 6.2. Active custom check

Active rule có thể cần phát thêm HTTP requests hoặc thay input. Nó đòi hỏi điều kiện an toàn cao hơn:

- Target phải thuộc **scope đã phê duyệt**, thường là staging cô lập.
- Role/tenant và dữ liệu fixture phải được chuẩn bị.
- Có request/response baseline, giới hạn rate/time/concurrency.
- Không thử operation tạo side effect khi chưa có kế hoạch reset.
- Không follow redirect tới host ngoài scope.
- Bằng chứng phải xác minh được **tác động dự kiến**, không chỉ status code thay đổi.

Ví dụ một API trả **HTTP 200** với body chứa marker chỉ chứng minh **marker được trả lại**, chưa chứng minh XSS. Một request bị HTTP 403 chỉ cho biết kết quả của **principal và operation đó**; vẫn cần kiểm tra không có side effect xảy ra trước khi từ chối.

### 6.3. ZAP hay một API integration test tùy chỉnh?

Không phải policy HTTP nào cũng cần viết ZAP plugin. Nếu muốn khẳng định **“USER A không thể đọc object của tenant B”**, bài test có **expected state/side effect** thường phù hợp hơn là một rule ZAP chung. ZAP có thể giúp thu traffic, proxy và xuất evidence, nhưng không tự biết chính sách quyền đối với từng bản ghi.

**Kết luận lựa chọn:** dùng ZAP custom rule khi đối tượng chính là **message, header, request/response pattern** hoặc runtime security behavior có thể kiểm thử an toàn; dùng contract/integration tests khi phải đối chiếu **quyền và hậu quả nghiệp vụ cụ thể**.

## 7. So sánh khả năng tùy chỉnh theo lớp công cụ

| Tiêu chí | Semgrep | CodeQL | OWASP ZAP |
| --- | --- | --- | --- |
| **Loại** | SAST trên mã/AST, có tính năng taint tùy rule/engine | SAST trên database chương trình/query | DAST trên ứng dụng chạy và HTTP messages |
| **Điểm tùy chỉnh chính** | Rule YAML pattern, metavars, taint definitions | QL query, library/model, query packs | Scripts/passive/active rules, add-ons, context/auth |
| **Thế mạnh điển hình** | API misuse, pattern chính sách, phản hồi nhanh | Luồng dữ liệu liên hàm, phân tích code chuyên sâu | Header/session/runtime behavior và HTTP evidence |
| **Dạng evidence cơ bản** | Rule ID, file/line, snippet; trace khi loại rule hỗ trợ | Location, source–sink path khi query hỗ trợ, SARIF | URL/method/parameter, request/response và alert metadata |
| **Phụ thuộc chất lượng** | Rule design, scope, parser/engine, framework model | Build/extractor, query library, dataflow model | Auth, route discovery, deployment, scope, scan policy |
| **Chi phí rule** | Thường dễ bắt đầu; tuning FP rất quan trọng | Đòi hiểu chương trình/QL; chi phí query và upkeep | Đòi setup môi trường, tài khoản và side-effect safety |
| **Không thể tự kết luận** | Runtime reachability hoặc exploit | Runtime reachability, gateway config | Đúng source line/root cause của ứng dụng |

Bảng là khung **đánh giá năng lực**, không phải xếp hạng tuyệt đối. Các tính năng và mức cấp phép có thể thay đổi giữa phiên bản/edition; trước khi mua hoặc áp dụng, phải **chạy pilot trên bản công cụ được phép sử dụng** và xác minh chức năng cụ thể đang có.

## 8. “Khả năng giải thích” của finding gồm những câu hỏi gì?

Explainability không chỉ là lời nhắn “potential security issue”. Một finding cần giúp người đọc chuyển từ **quan sát** đến **nguyên nhân khả dĩ**, **điều còn thiếu** và **cách chứng minh bản sửa**.

### Sáu câu hỏi tối thiểu

1. **Quy tắc nào cảnh báo?** Có rule/query ID, phiên bản và mô tả điều kiện phát hiện?
2. **Vị trí nào bị báo?** Có file/line/function hoặc URL/method/parameter/role chính xác?
3. **Tại sao đây là vấn đề?** Có nêu source–sink, cú pháp nhạy cảm, header expectation hay runtime behavior?
4. **Bằng chứng cụ thể là gì?** Có snippet/trace/request/response và bản raw được phép truy xuất?
5. **Giới hạn của kết luận?** Scanner có biết authentication, build revision, control flow, policy và side effect không?
6. **Hành động tiếp theo?** Developer phải kiểm tra gì, sửa tầng nào và retest với điều kiện nào?

| Mức mô tả | Ví dụ message | Khả năng hành động |
| --- | --- | --- |
| Mơ hồ | “Security vulnerability” | Thấp: thiếu vị trí và cơ chế |
| Có rule/vị trí | “InnerHTML use at notice.js:24” | Trung bình: biết chỗ xem, chưa hiểu input |
| Có ngữ cảnh | “URL query value reaches HTML parsing sink” | Tốt hơn: có giả thuyết source–sink |
| Có kiểm soát cần xét | “Verify URL source, sanitizer and DOM context; use textContent for plain text” | Hữu ích: có hướng điều tra và fix |
| Có đường/tái hiện được | Trace/revision hoặc request/response + test role, expected vs observed | Hỗ trợ triage và retest cụ thể |

Đây là **cấp độ mô tả cho mục đích đánh giá**, không phải thang chất lượng chuẩn được các công cụ sử dụng. Một snippet rất rõ vẫn có thể là false positive nếu đường vào thực tế bị chặn; một alert thiếu trace có thể vẫn đủ để sửa policy rõ ràng, chẳng hạn cấu hình cấm một API.

### Cẩn thận với “explanation” được tự động tạo

Một hệ thống có thể bổ sung phần giải thích bằng template hoặc AI. Phần diễn giải đó chỉ là **lớp giải thích**, không phải bằng chứng độc lập. Hãy đối chiếu từng kết luận với:

- Rule definition và dữ liệu tool gốc.
- Code/revision chính xác.
- HTTP messages và auth context nếu là DAST.
- Kiểm thử hoặc policy thực sự đang có.

**Không cho phép câu giải thích tự tạo bịa thêm source, sink, role, request hoặc kết quả exploit** mà scanner chưa quan sát.

## 9. Chất lượng bằng chứng: đúng, đầy đủ, truy vết được, bảo vệ được

Bằng chứng có ích phải trả lời được **“ai kiểm tra, kiểm tra cái gì, trên phiên bản nào, có thể tái hiện thế nào và điều gì vẫn chưa được chứng minh?”**

### 9.1. Sáu chiều kiểm tra

| Chiều | Tiêu chí đạt | Dấu hiệu thiếu |
| --- | --- | --- |
| **Provenance** | Repo/commit, build/deployment, tool/ruleset/version, thời gian | Chỉ có ảnh chụp alert không biết từ bản nào |
| **Specificity** | File/line/function hoặc URL/method/parameter/role | Chỉ có CWE và severity |
| **Causal relevance** | Bằng chứng liên hệ trực tiếp cơ chế root cause cần điều tra | Chỉ có HTTP 500 hoặc kết quả regex không liên quan |
| **Reproducibility** | Test case, input an toàn, expected/observed, fixture và điều kiện chạy | “Không nhớ cách tái hiện” |
| **Completeness/caveats** | Có scope, auth, scan errors và những nhánh chưa kiểm | 0 alerts nhưng login thất bại hoặc build lỗi |
| **Integrity/confidentiality** | Raw evidence có kiểm soát truy cập, chống sửa nhầm, che secrets | Token/PII bị gửi vào ticket công khai |

Đánh giá **chất lượng bằng chứng** không phải đánh giá **mức độ nghiêm trọng**. Một vấn đề risk cao có thể có bằng chứng ban đầu yếu và cần xác minh khẩn; một chứng cứ rất chắc về lỗi header ít ảnh hưởng có thể là vấn đề ưu tiên thấp.

### 9.2. Evidence cho SAST

Một hồ sơ tốt có thể chứa:

~~~text
Tool                 : CodeQL / pinned-version
Rule/query           : org/java/untrusted-dynamic-sql
Repository           : demo-orders
Revision             : example-commit-c6
Analysis scope       : Java, orders-service
Primary location     : OrderRepository.java:68
Source location      : OrderController.java:22
Propagation summary  : Controller -> Service -> Repository
Sink                 : JDBC query consuming constructed SQL
Candidate control    : Parameter binding absent in relevant call
Scan completeness    : Completed for required files/queries
Limitations          : No runtime exploitation demonstrated
Retest requirement   : Bound parameter test + rerun same query
~~~

Tất cả giá trị là **minh họa**, không phải output thực từ CodeQL. Nếu rule chỉ là structural match, **không được điền source location theo suy đoán rồi trình bày như tool đã phát hiện**; field đó phải ghi “reviewer hypothesis” cho tới khi xác minh.

### 9.3. Evidence cho DAST

~~~text
Tool                 : OWASP ZAP / pinned-version
Target               : https://staging.example.test
Deployment           : example-image-digest
Operation            : GET /api/notices?notice=qa-marker
Principal            : anonymous-test
Rule / alert ID      : demo/reflected-value
Expected             : Marker is displayed only as text
Observed             : Marker appears in HTTP response
Redacted request     : Restricted artifact reference
Redacted response    : Restricted artifact reference
Scan mode            : Approved passive observation
Limitations          : DOM parsing/script execution not proven
Retest               : Browser DOM assertion on fixed build
~~~

Một marker được phản chiếu **không tự chứng minh XSS**. Nếu muốn khẳng định browser render dữ liệu như HTML, cần quan sát DOM và ngữ cảnh xử lý. Nếu muốn kiểm chứng chính sách phân quyền, cần biết **principal, owner/tenant, expected authorization và side effect**.

### 9.4. Bằng chứng phải lưu cả điều kiện âm tính

“ZAP không báo XSS” cần kèm dữ liệu:

- Có truy cập được **đúng operation** không?
- Có login thành công nếu route private?
- Có gửi fixture cần thiết không?
- Scanner có bật rule và hoàn tất đúng phase không?
- Các redirect/403/429 có làm request khác dự kiến không?

Nếu không, đó là **coverage gap**, không phải bằng chứng ứng dụng an toàn.

## 10. SARIF, JSON và báo cáo được chuẩn hóa

**Semgrep JSON**, **CodeQL SARIF** và **ZAP reports** khác cấu trúc. Một dashboard có thể chuẩn hóa để tìm kiếm và quản lý, nhưng phải **bảo toàn nguyên bản và nguồn từng trường**.

### 10.1. Những trường nên giữ

| Trường nội bộ | SAST thường lấy từ | DAST thường lấy từ |
| --- | --- | --- |
| tool, version, rule ID | CLI/rule metadata | Add-on/rule/config metadata |
| source revision | CI commit/build ID | Deployment-to-commit mapping nếu được xác minh |
| primary location | File URI/line/column | URL/method/parameter |
| flow/related locations | Semgrep traces, CodeQL codeFlows nếu có | Request chain, redirect, step history |
| observed evidence | Snippet, code path | Header/body/status và side effect |
| expected condition | Rule spec và policy | HTTP contract hoặc business policy |
| execution status | Parse/build/query errors | Connectivity/auth/crawl/scan status |
| confidence/severity | Rule result/trị đo của tool | Risk/confidence do rule ZAP gán |
| triage verdict | Reviewer | Reviewer |
| fix/retest | Commit, tests, rerun | Fixed deployment, operation và role |

**Không tự gán URL cho SAST hoặc source file cho DAST** nếu chưa có mapping đã kiểm chứng. Có thể thêm **derived field** do reviewer nhận định, nhưng phải phân biệt với **raw tool field**.

### 10.2. SARIF path là loại bằng chứng gì?

Một kết quả SARIF có thể chứa:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Illustrative SAST tool",
          "rules": [{ "id": "demo/java/dynamic-sql" }]
        }
      },
      "results": [
        {
          "ruleId": "demo/java/dynamic-sql",
          "message": { "text": "Review query constructed from input" },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/OrderRepository.java"
                },
                "region": { "startLine": 68 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là **ví dụ SARIF 2.1.0 rút gọn mang tính minh họa**, không phải output đầy đủ của một run CodeQL. Trường **results[].locations** thường mô tả vị trí finding; với path query, **results[].codeFlows** có thể chứa steps. **Không phải mọi result có codeFlows**, vì còn tùy rule/query và công cụ sản xuất.

### 10.3. Một schema tương quan nội bộ

~~~yaml
finding_record:
  observation_id: "SAST-DEMO-017"
  raw_evidence_ref: "restricted://scan-017/raw"
  tool_fields:
    tool: "CodeQL"
    rule_id: "demo/java/dynamic-sql"
    commit: "example-commit-c6"
    file: "src/main/java/demo/OrderRepository.java"
    line: 68
  reviewer_fields:
    verdict: "needs-information"
    potential_cause: "SQL text may include request input"
    confidence_reason: "Trace supports source-to-sink, runtime not checked"
    owner: "orders-team"
    next_action: "Review binding and add repository regression test"
  evidence_quality:
    provenance_ok: true
    coverage_ok: true
    runtime_confirmed: false
    secrets_redacted: true
~~~

Schema này là **nội bộ**, không phải định dạng cấu hình cho tool. Cần lưu raw evidence theo chính sách bảo mật, dấu vết thay đổi khi reviewer sửa verdict và giới hạn truy cập. Không gộp một source code path với một URL chỉ vì cùng CWE.

## 11. Ground truth: không thể đo rule mà không định nghĩa “đúng”

Để so sánh quy tắc, cần **bộ mẫu đã được gán nhãn** theo yêu cầu cụ thể. Ví dụ đánh giá rule **“URL query tới innerHTML mà không có kiểm soát phù hợp”**:

### 11.1. Những mẫu dương tính cần có

- Giá trị từ URL query được gán trực tiếp vào innerHTML.
- Input đi qua một hàm format không bảo vệ rồi tới sink.
- Giá trị nằm trong component prop hoặc state rồi được render.
- Input đã lưu trong database nhưng có nguồn từ người dùng, sau đó được render.
- Đường gọi được tạo qua helper nội bộ mà rule cần hỗ trợ.

### 11.2. Những mẫu âm tính cần có

- Giá trị được đưa vào **textContent** thay vì HTML parsing.
- HTML tĩnh là hằng do developer tạo, không bị dữ liệu ngoài ảnh hưởng.
- Rich HTML đi qua sanitizer **đúng ngữ cảnh**, đã được kiểm chứng.
- Các đoạn mã giống nhau về từ khóa nhưng thực tế không gọi sink.
- Code không thuộc phạm vi/ngôn ngữ rule phải đánh giá.

### 11.3. Các mẫu biên dễ gây tranh cãi

- Sanitizer tự viết có **tên an toàn** nhưng implementation không an toàn.
- Một condition có thể chặn luồng dữ liệu chỉ ở một nhánh.
- Hàm framework tên giống sink nhưng thực tế có parameter binding.
- Generated code hoặc minified bundle không tương ứng source thực.
- Code không còn được build, nhưng vẫn nằm trong repository.
- Một source lưu trong database trở thành **second-order flow**.

Các mẫu biên phải được reviewer thống nhất expected verdict. Nếu đội không thống nhất definition of positive/negative, mọi phép tính “độ chính xác” sẽ thiếu ý nghĩa.

### 11.4. Tập dữ liệu pilot cần đại diện cho ứng dụng thật

Không chỉ dùng mười ví dụ tự viết có tên biến **userInput** và **unsafeQuery**. Hãy lấy mẫu từ nhiều module/framework, nhiều kiểu code, các ca đã từng được xác minh và cả nguồn third-party/library wrappers. Với dữ liệu nhạy cảm, tạo **fixture tổng hợp** giữ đặc trưng cần kiểm thử nhưng không lộ secret/PII.

**Cẩn thận thiên lệch lựa chọn:** nếu chỉ đưa những ca scanner A đã tìm ra vào bộ benchmark, scanner A sẽ được lợi thế. Nên có tập độc lập được chuyên gia review, không phụ thuộc một tool duy nhất, và ghi rõ cách chọn mẫu.

## 12. Precision, recall và ma trận nhầm lẫn

Đặt nhãn theo **các trường hợp đã được reviewer xác minh**, không chỉ nhãn scanner:

| | Thực tế dương tính | Thực tế âm tính |
| --- | ---: | ---: |
| **Scanner báo** | **TP** – True Positive | **FP** – False Positive |
| **Scanner không báo** | **FN** – False Negative | **TN** – True Negative |

### 12.1. Những chỉ số cơ bản

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

\[
F_1 = 2 \times \frac{\text{Precision}\times\text{Recall}}
{\text{Precision}+\text{Recall}}
\]

**Precision** đo tỷ lệ cảnh báo là đúng trong các cảnh báo được tạo. **Recall** đo tỷ lệ các ca dương tính đã biết được rule phát hiện. **FPR** đo tỷ lệ ca âm tính bị báo nhầm. **F1** là trung bình điều hòa của precision và recall, nhưng không thay được đánh giá ảnh hưởng của false negative nghiêm trọng.

### 12.2. Ví dụ tính toán

Giả sử bộ test được review có **100 ca**, gồm **30 ca dương tính** và **70 ca âm tính**. Một rule tạo kết quả:

| Loại | Số ca |
| --- | ---: |
| TP | 24 |
| FN | 6 |
| FP | 7 |
| TN | 63 |

Khi đó:

\[
\text{Precision} = 24/(24+7) \approx 77,4\%
\]

\[
\text{Recall} = 24/(24+6) = 80\%
\]

\[
\text{FPR} = 7/(7+63) = 10\%
\]

\[
F_1 \approx 78,7\%
\]

Các con số trên là **dữ liệu giả định**, chỉ minh họa cách tính. Không được dùng chúng để khẳng định hiệu suất Semgrep, CodeQL hay ZAP ngoài thực tế.

### 12.3. Chú ý đơn vị đếm

Một case có thể tạo **nhiều paths**, một scanner có thể tạo ba findings cho cùng sink, hoặc một DAST alert có thể áp lên nhiều URL. Để tính confusion matrix, phải định nghĩa **đơn vị nhãn**:

- Một **vị trí source–sink**?
- Một **root cause/issue**?
- Một **endpoint + method + role**?
- Một **file/callsite**?
- Hay một **test case cố định**?

Không lấy **số alerts** của scanner này chia cho **số root causes** của scanner khác mà gọi là precision. Cần **mapping từ raw findings đến đơn vị benchmark**, quy tắc dedup và cách xử lý nhiều đường dẫn.

### 12.4. Các chỉ số khác cũng quan trọng

| Chỉ số | Vì sao cần |
| --- | --- |
| **Triaged findings per hour** | Số kết quả reviewer xử lý được trên thực tế |
| **Median review time** | Khả năng giải thích ảnh hưởng chi phí con người |
| **Rule runtime / memory** | Phù hợp PR nhanh hay chỉ deep scan |
| **Coverage** | Rule hỗ trợ bao nhiêu ngôn ngữ/module/source/sink mục tiêu |
| **Stability across versions** | Nâng cấp engine/query pack có làm kết quả thay đổi lớn không |
| **Actionable remediation rate** | Finding có dẫn tới sửa thật và test được không |
| **Reproducibility** | Reviewer độc lập có tái hiện cùng kết luận không |
| **Noise after baseline** | Số cảnh báo mới phải review trên mỗi PR/release |

Nếu tập test thiếu các trường hợp âm tính thực tế, **precision có thể bị thổi phồng**. Nếu nhãn chủ yếu được tạo từ kết quả của chính scanner, recall cũng bị thiên lệch. Đánh giá bằng nhiều nguồn evidence và review độc lập.

## 13. Benchmark nhiều công cụ một cách công bằng

### 13.1. Không dùng chung một thước đo khi nhiệm vụ khác nhau

**Semgrep và CodeQL** có thể được so sánh trên một use case **SAST cùng ngôn ngữ/source/sink**. **ZAP** cần bài kiểm thử riêng cho **runtime HTTP behavior**; nó không thể được chấm cùng confusion matrix “đã phát hiện lời gọi innerHTML ở tệp JavaScript nào?” vì đó không phải đối tượng ZAP quan sát.

Khi một lỗ hổng có cả mã tĩnh và hành vi động, có thể đo:

- **SAST detection quality** của Semgrep/CodeQL trên code cases.
- **DAST detection quality** của ZAP/API tests trên deployed scenarios.
- **Correlation quality** khi ghép observations của hai phía.
- **Triage value** khi evidence được đưa cho reviewer.

### 13.2. Kiểm soát biến của phép thử

Trước pilot, cố định:

1. Tool versions, edition/license và available features.
2. Rule set/query pack, custom rules và độ phức tạp tương đương.
3. Repository revisions, build/extractor configuration.
4. DAST deployment, session/role, fixture, target inventory.
5. Runner resources, timeout/parallelism, network budget.
6. Một tập test có labels độc lập và người review.
7. Quy ước deduplicate kết quả và tính chỉ số.
8. Cách xử lý scan incomplete hoặc tool failure.

**Không cộng một run thất bại vào số true negatives.** Nếu scanner không parse được code hoặc ZAP mất xác thực, case đó là **not evaluated/coverage missing**, không phải “không tìm thấy”.

### 13.3. Mẫu kế hoạch pilot

~~~text
Scenario ID        : PILOT-SAST-04
Security question  : Untrusted user input reaches SQL query text
Language           : Java/Spring
Repositories       : Service A and Service B (synthetic copies)
Positive cases     : 20 independently reviewed dataflow paths
Negative cases     : 30 reviewed safe query usages
Tools              : Semgrep profile X; CodeQL query Y
Allowed budget     : CI runner limits defined by team
Expected outputs   : location, rule ID, trace if supported, remediation
Ground truth owner : AppSec + developer reviewers
Metrics            : TP/FP/FN/TN, runtime, review time, scope
Stop condition     : tool crash, missing build, incomplete required files
~~~

Với DAST, thay “repository cases” bằng **approved staging operations + method + principal + expected side effect**, thêm egress/safety limits và cách reset state.

## 14. Thang đánh giá bằng chứng dùng trong pilot

Để tránh đánh giá chỉ dựa trên cảm giác, có thể dùng **rubric chấm từng tiêu chí**. Ví dụ cho mỗi chiều: **0 = thiếu, 1 = có nhưng không đủ, 2 = rõ và có thể kiểm chứng**.

| Chiều | 0 | 1 | 2 |
| --- | --- | --- | --- |
| **Provenance** | Không biết revision/deploy | Biết repo hoặc môi trường | Có tool/rule/version + commit/deploy chính xác |
| **Định vị** | Chỉ tên lỗi | Có file hoặc URL | Có file/line/function hoặc URL/method/role/parameter |
| **Cơ chế** | Thông điệp chung | Nêu sink hoặc dấu hiệu | Có source–sink/path hoặc expected–observed behavior |
| **Tái hiện** | Không có bước test | Có input nhưng thiếu fixture | Có fixture, điều kiện, test và expected/observed |
| **Giới hạn** | Không đề cập | Nêu một số giả định | Ghi rõ scope, auth, errors và điều chưa chứng minh |
| **Bảo mật evidence** | Lộ secret hoặc không kiểm soát | Redact thủ công chưa kiểm | Có redaction, RBAC, retention và raw reference |

**Không suy ra “12/12 = exploit đã được chứng minh”**. Điểm rubric đánh giá **hồ sơ evidence**, không đo severity, exploitability hay xác suất lỗ hổng thật. Có thể lưu điểm theo từng chiều và nhận xét thay vì chỉ tổng số.

### Minh họa một review

~~~text
Finding: Potential DOM XSS, Semgrep structural rule
Provenance         : 2/2 (commit, rule version có đủ)
Location           : 2/2 (file/line/sink rõ)
Mechanism          : 1/2 (innerHTML match, chưa biết source)
Reproducibility    : 1/2 (có fixture code, chưa có DOM runtime test)
Limitations        : 2/2 (đã ghi pattern-only)
Evidence security  : 2/2 (không có secrets, artifact có quyền)

Triage state       : NEEDS_INFORMATION
Next action        : kiểm tra dataflow và thêm browser DOM assertion
~~~

Thay vì ghi “cảnh báo chất lượng 10/12 nên auto-block”, hãy giải thích **thiếu source và runtime test**. Sau khi có chứng cứ, cập nhật rubric và verdict; đừng cố ép mọi loại rule thành một score.

## 15. Khả năng giải thích ảnh hưởng trực tiếp chi phí triage

Một tool phát hiện thêm ca đúng nhưng tạo quá nhiều cảnh báo khó hiểu có thể kéo dài thời gian xử lý. Để đo:

- Chọn tập findings được trộn, ẩn tên công cụ khi khả thi.
- Giao reviewer độc lập triage theo cùng playbook.
- Đo **thời gian tìm location, hiểu cơ chế, ra verdict, ghi fix và retest**.
- Ghi số lần phải hỏi author rule hoặc mở lại source/raw report.
- Ghi **agreement rate** giữa reviewer, sau đó đối chiếu bằng chứng bất đồng.
- Tách ca chưa đủ evidence thay vì ép chọn TP/FP.

### Ví dụ so sánh hai message

**Thông điệp A:**

~~~text
Rule: potential-injection
Message: Dangerous input
Severity: High
Location: UserApi.java:37
~~~

**Thông điệp B:**

~~~text
Rule: org/java/dynamic-sql
Revision: example-c6
Primary: UserRepository.java:62, jdbcTemplate.query(sql, ...)
Source: UserController.java:19, @RequestParam name
Trace: name -> service.search(name) -> SQL concatenation -> query
What to verify: parameter binding, callers, authorization and query API
Suggested fix: use parameterized SQL; unit/integration regression
Limitation: static path only, runtime not confirmed
~~~

Nếu B dựa trên **trace thật và rule hợp lệ**, developer thường dễ điều tra hơn. Nhưng nếu tác giả **tự bịa trace** để message trông đẹp, B lại tệ hơn A vì nó gây tin tưởng sai. Vì vậy phải đánh giá **độ đúng của explanation** cùng **độ đầy đủ**.

## 16. Chọn công cụ theo tổng chi phí sở hữu và năng lực đội ngũ

Một custom rule có thể viết trong một buổi nhưng cần được duy trì trong nhiều năm. Tổng chi phí không chỉ gồm license hay thời gian scanner chạy.

### 16.1. Các loại chi phí cần tính

| Loại | Câu hỏi đánh giá |
| --- | --- |
| **Khởi tạo** | Cần học YAML/QL/scripting bao lâu, có mẫu nội bộ không? |
| **Build/CI** | Cần DB/extractor, application staging, browser hay HTTP proxy nào? |
| **Rule authoring** | Tạo rule cho chính framework đang dùng dễ đến mức nào? |
| **Coverage engineering** | Cần model source/sink/sanitizer, API inventory hay auth scripts? |
| **Maintenance** | Nâng cấp framework, engine, rule pack làm hỏng bao nhiêu tests? |
| **Execution** | Runtime, RAM, runner, lưu artifact, DAST staging và fixture |
| **Triage** | Một tuần phát sinh bao nhiêu false positives và reviewer tốn bao lâu? |
| **Governance** | Ai phê duyệt rule, suppression, exception và baseline? |
| **Compliance** | Source code/traffic lưu ở đâu, retention và quyền truy cập? |
| **Vendor/edition** | Tính năng cần dùng có thực sự có ở bản được cấp không? |

Ví dụ **Semgrep structural rule** có thể dễ viết và chạy nhanh, nhưng nếu dùng để kiểm tra một vấn đề cần dataflow liên hàm thì số finding pattern-based có thể khiến review tốn kém. **CodeQL query** có thể cung cấp path tốt hơn, nhưng cần người hiểu QL, build/extractor và model. **ZAP custom scan** có thể cho runtime proof hữu ích, nhưng đội phải duy trì staging, test users, target inventory và reset fixture.

### 16.2. Hạ tầng là một phần của chất lượng công cụ

Nếu CodeQL không tạo được database của một module Java hoặc ZAP mất phiên trước khi quét route private, đó là **coverage failure của triển khai pilot**. Không nên chấm trường hợp này như **“0 findings”**. Tuy nhiên, đó vẫn là dữ liệu về **mức độ phù hợp vận hành** của công cụ với môi trường tổ chức.

Nên ghi hai kết quả:

- **Detection effectiveness khi scan hợp lệ**.
- **Operational reliability/coverage rate của toàn bộ các run dự kiến**.

Một tool có precision tốt trong lab nhưng thường xuyên không hoàn thành trên monorepo production sẽ cần thêm đầu tư trước khi làm quality gate bắt buộc.

## 17. Một scorecard lựa chọn có kiểm soát

Scorecard hữu ích khi nhóm đã thống nhất **use case, trọng số và phép đo** trước pilot. Không nên tạo bảng xếp hạng tuyệt đối “Semgrep vs CodeQL vs ZAP” khi chúng giải quyết vấn đề tĩnh/động khác nhau.

### 17.1. Trọng số minh họa cho một pilot SAST

| Nhóm tiêu chí | Trọng số ví dụ | Phép đo đề xuất |
| --- | ---: | --- |
| Chất lượng phát hiện trong scope | 30% | Precision, recall, critical FN, coverage gaps |
| Chất lượng giải thích và bằng chứng | 25% | Rubric evidence, reviewer reproduction/review time |
| Khả năng viết và duy trì custom rules | 20% | Effort tạo rule, tests, version drift, ownership |
| Tích hợp CI/CD và độ ổn định | 15% | Runtime p95, scan completion, artifact/provenance |
| Bảo mật dữ liệu và chi phí vận hành | 10% | RBAC, secret handling, runner/staging/license cost |
| **Tổng** | **100%** | Chỉ áp dụng cho use case này |

Các trọng số là **ví dụ để học cách ra quyết định**, không phải chuẩn chính thức hoặc lời khuyên mua công cụ. Có thể yêu cầu **điều kiện tối thiểu bắt buộc** (chẳng hạn hỗ trợ ngôn ngữ hoặc kiểm soát nơi lưu source) rồi mới chấm điểm.

### 17.2. Ví dụ đánh giá hai phương án trên cùng use case

Use case: tìm **SQL query text bị nối dữ liệu request** trong Java/Spring ở một tập code có nhãn độc lập. Giả sử nhóm pilot có điểm đánh giá từ 1 đến 5, sau khi đã đo và review:

| Tiêu chí | Trọng số | Semgrep custom | CodeQL custom |
| --- | ---: | ---: | ---: |
| Chất lượng phát hiện | 30% | 3 | 4 |
| Explainability/evidence | 25% | 3 | 5 |
| Custom rule maintenance | 20% | 5 | 3 |
| CI reliability | 15% | 5 | 3 |
| Governance/cost | 10% | 4 | 3 |
| **Điểm tổng minh họa** | **100%** | **3,80/5** | **3,80/5** |

Tính điểm Semgrep: 0,30×3 + 0,25×3 + 0,20×5 + 0,15×5 + 0,10×4 = **3,80**. CodeQL: 0,30×4 + 0,25×5 + 0,20×3 + 0,15×3 + 0,10×3 = **3,80**.

Để tránh sai điểm tổng, nhóm nên sử dụng công thức được kiểm thử và ghi rõ nguồn của từng điểm thành phần; kết quả tổng hợp không nên được điền hoặc sửa thủ công chỉ để ưu tiên một công cụ.

Kết quả **không nói hai công cụ tương đương**: Semgrep có thể thuận tiện cho phản hồi nhanh; CodeQL có thể giải thích luồng liên hàm tốt hơn. Đội có thể chọn **cả hai theo hai nhịp**, hoặc một tool chính + targeted query, dựa trên mục tiêu và ngân sách.

### 17.3. Scorecard riêng cho DAST

Đối với ZAP/API tests, thay các tiêu chí SAST bằng:

- Khả năng đăng nhập và duy trì session/role.
- Độ phủ operation/method/parameter và context.
- Độ chắc chắn của expected/observed runtime behavior.
- Hỗ trợ test không có side effect hoặc có fixture và cleanup.
- Hạn chế request/redirect/egress để không vượt scope.
- Chất lượng HTTP evidence, redaction và retest trên đúng deploy.

Chấm ZAP thấp vì **không có CodeQL source path** là không công bằng; hãy chấm **chất lượng runtime evidence** của nó so với mục tiêu DAST.

## 18. Vòng đời custom rule trong repository

Một custom rule nên được quản lý như **mã có kiểm thử**, không phải một đoạn cấu hình vô chủ được sửa trực tiếp trên dashboard.

~~~mermaid
flowchart TD
    A["Security requirement / threat model"] --> B["Rule specification + owner"]
    B --> C["Implement pattern / query / script"]
    C --> D["Positive/negative/edge tests"]
    D --> E["Benchmark trên code/HTTP fixture đại diện"]
    E --> F{"Precision, coverage, performance đạt ngưỡng?"}
    F -->|Chưa| C
    F -->|Đạt| G["Peer review + version + staging/shadow"]
    G --> H["Release rule, quan sát triage noise"]
    H --> I["Tuning, suppression có lý do, regression tests"]
    I --> J["Periodic review / upgrade / deprecation"]
    J --> B
~~~

### 18.1. Một pull request thêm rule nên có

- **Rule ID ổn định**, message, category/CWE đúng cơ chế, metadata chủ sở hữu.
- **Mục tiêu** và các trường hợp không thuộc phạm vi (rule limitations).
- **Test dương, âm, biên**, không chỉ ví dụ muốn bắt.
- **Kết quả benchmark** và rule runtime trên source thực đã được phê duyệt.
- **Kế hoạch rollout:** ban đầu cảnh báo không chặn hoặc chỉ chặn rule high-confidence.
- **Kế hoạch rollback** nếu rule lỗi cú pháp hoặc tăng nhiễu đột ngột.
- **Tài liệu triage:** khi nào true positive, false positive, needs information.
- **Approval:** developer/maintainer và AppSec; phân quyền cho người thay rule.

### 18.2. Khi nâng cấp engine/ruleset

1. Pin version hiện tại và chạy một tập baseline fixture đã biết.
2. Chạy phiên bản mới trên **cùng revision và cùng scope**.
3. So khác biệt finding IDs, locations, path traces, parse errors và runtime.
4. Kiểm tra các trường hợp đã suppress có còn hợp lệ hay không.
5. Chạy lại positive/negative/edge cases của custom rule.
6. Đánh giá FP/FN mới, thay đổi CI budget và tính tương thích report parser.
7. Chỉ publish thay đổi sau review; lưu changelog và phương án rollback.

**Không kết luận rule cải thiện chỉ vì số findings giảm.** Có thể scanner bỏ module, parse errors tăng hoặc thay đổi fingerprint. **Không kết luận code kém an toàn hơn chỉ vì rule mới phát hiện nhiều hơn**.

### 18.3. Lúc nào nên bỏ một rule?

Một rule có thể được retire nếu:

- API mục tiêu không còn tồn tại trong hệ thống.
- Đã có rule khác phủ cùng điều kiện với chất lượng tốt hơn.
- Chi phí FP/triage vượt lợi ích và có control thay thế được xác minh.
- Query phụ thuộc framework quá cũ và không còn dùng.

Quyết định retire phải ghi **lý do, thay thế, coverage và owner**, không xóa âm thầm để giảm số cảnh báo.

## 19. Suppression, exception và giảm cảnh báo sai

Đội sẽ có false positives, nhất là rule cấu trúc. Cần có cách giảm nhiễu **không vô hiệu hóa khả năng phát hiện vấn đề thật**.

| Cách | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Tinh chỉnh source/sink pattern | Rule bắt quá rộng | Có thể mất trường hợp thật nếu quá hẹp |
| Thêm sanitizer/barrier model đúng | Framework có helper an toàn được xác minh | Model sai có thể tạo false negatives diện rộng |
| Giới hạn scope đúng sản phẩm | Mã generated/test không thuộc release | Có thể bỏ module thật nếu exclusions rộng |
| Suppress đúng finding với lý do | Một exception đã review | Tồn tại quá lâu, mất chủ sở hữu |
| Baseline known findings | Giảm nhiễu PR, quản lý nợ bảo mật | Có thể che tồn đọng nếu không có SLA |
| Risk acceptance có hạn | Vấn đề thật được phê duyệt | Không được dùng thay false-positive verdict |

**False positive** nghĩa là điều kiện rule cảnh báo **không áp dụng thành rủi ro được mô tả** trong ngữ cảnh đã xác minh. **Risk accepted** nghĩa là vấn đề thật vẫn tồn tại nhưng được phép trì hoãn/không sửa trong phạm vi có thẩm quyền. Hai điều không được gộp.

### Ví dụ wrapper query an toàn

Giả sử Semgrep rule báo một phương thức repo vì tên executeQuery:

~~~java
List<User> findByName(String name) {
    return safeQuery.execute(
        "SELECT id, name FROM users WHERE name = ?",
        List.of(name)
    );
}
~~~

Nếu implementation của safeQuery.execute **bind tham số đúng cách** và đoạn SQL không được tạo bằng ghép dữ liệu ngoài, alert có thể không phản ánh SQL injection. Nhưng **không được kết luận an toàn chỉ từ tên safeQuery**; cần đọc implementation, test và quyền truy cập. Nếu rule đang coi wrapper là sink nguy hiểm cho mọi trường hợp, có thể cần model phân biệt **SQL template** và **bound values**.

### Ngoại lệ phải có thời hạn và bằng chứng

~~~yaml
rule_exception:
  id: "EXC-DEMO-041"
  rule_id: "org.javascript.review-innerhtml"
  scope: "src/ui/staticHelp.js:showHelp"
  type: "false-positive"
  reason: "HTML là hằng không chịu ảnh hưởng dữ liệu ngoài; code đã review"
  evidence_ref: "restricted://review-exc-041"
  owner: "frontend-team"
  approved_by: "appsec-reviewer"
  review_by: "example-review-date"
~~~

Đây là **schema nội bộ minh họa**, không phải định dạng suppression native của Semgrep/CodeQL/ZAP. Nếu cấu trúc đổi hoặc giá trị trở thành dữ liệu bên ngoài, exception phải được xem lại. Không suppress cả rule trên toàn repository để giải quyết một false positive.

## 20. Từ pilot tới CI/CD: rule failure không phải no findings

Một quy tắc custom chưa được kiểm thử có thể gây **lỗi parser, compile, query timeout, ZAP script exception**. Quality gate cần có **hai điều kiện tách biệt**:

1. **Rule và scanner chạy hoàn tất, đủ scope.**
2. **Findings được xử lý theo policy.**

### 20.1. Ma trận cho một custom security check

| Kết quả | Trạng thái thực thi | Hành động đúng |
| --- | --- | --- |
| Rule chạy đủ, không có finding | COMPLETED_NO_FINDINGS | Có thể PASS trong phạm vi đã quét |
| Rule chạy đủ, có finding mới | COMPLETED_WITH_FINDINGS | Triage theo rule quality và risk |
| YAML rule Semgrep lỗi cú pháp | FAILED_RULE_CONFIGURATION | Không coi là 0 findings; sửa rule và chạy lại |
| CodeQL query compile lỗi | FAILED_QUERY | Không có kết luận từ query đó |
| CodeQL database thiếu module | INCOMPLETE_COVERAGE | Bổ sung build/extraction, không PASS phần thiếu |
| ZAP script crash nhưng passive queue vẫn chạy | PARTIAL_RESULTS | Bảo lưu alerts khác; custom check incomplete |
| ZAP không đăng nhập | INCOMPLETE_AUTH | Không chứng nhận private API đã test |
| Rule timeout | TIMED_OUT | Xem phạm vi đã làm, tối ưu và retest |
| DAST active vượt scope hoặc tạo side effect | STOPPED_FOR_SAFETY | Dừng, điều tra và phê duyệt trước retry |

### 20.2. Các nhịp rollout

- **Shadow mode:** chạy rule mới, chỉ ghi metrics và review, chưa tự chặn PR.
- **Warn mode:** thông báo developer với message/trace và quy trình triage.
- **Required check:** chỉ khi rule, độ phủ, error handling và false positives đủ ổn định.
- **Periodic deep scan:** dành cho query tốn tài nguyên hoặc kiểm thử runtime active đã duyệt.

Không đưa rule có tỷ lệ false positive cao thành gate bắt buộc chỉ vì rule bắt được một ca trong demo. Ngược lại, nếu một rule hữu ích nhưng hơi chậm, có thể đặt ở **scheduled/risk-triggered lane** thay vì bỏ hẳn.

### 20.3. Ví dụ workflow khung

~~~yaml
name: custom-rule-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-custom-rules:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Validate rule syntax and positive/negative fixtures
        run: ./ci/security/test-custom-rules.sh
      - name: Run approved SAST profile and emit manifest
        run: ./ci/security/run-sast-profile.sh
      - name: Evaluate completeness and findings policy
        if: always()
        run: ./ci/security/evaluate-security-gate.sh
~~~

**Đây là workflow skeleton**, không thể chạy nếu dự án chưa cung cấp các script trong ci/security, toolchain và profile. Việc dùng **if: always()** chỉ hỗ trợ kiểm tra kết quả ở các trường hợp runner còn hoạt động; nếu runner bị hủy/timeout, cần branch protection/monitoring nhận diện **missing result**. Với production, cân nhắc pin actions và scanner images theo reviewed SHA/digest, quyền CI tối thiểu, không cấp secrets cho PR không tin cậy.

## 21. Bảo vệ code, HTTP evidence và chính quy tắc quét

Custom rules và scan scripts đôi khi được chạy với quyền cao: đọc toàn repository, gọi service qua proxy, lấy tài khoản staging hoặc ghi artifact. **Rule authoring trở thành một vấn đề supply-chain/security governance**, không đơn thuần là cấu hình.

### Kiểm soát quyền và tính toàn vẹn

- **Code review custom rules/scripts:** không cho một người âm thầm thay quy tắc release gate.
- **Least privilege:** SAST job chỉ cần quyền đọc source khi không cần upload; DAST job có credential test, không có credential production.
- **Không tin PR chưa review:** không chạy code/script từ PR không tin cậy trong job có secret hoặc network nội bộ.
- **Version pinning:** lưu scanner version, rule pack revision, CodeQL query pack/DB setup, ZAP add-ons/scripts.
- **Artifact integrity:** report gắn đúng run ID, source revision/deploy, timestamps, scope và phần lỗi.
- **Redaction:** che Authorization, Cookie, API key, access token, signed URL, PII và private data khỏi ticket.
- **Access control/retention:** raw traffic/source snippet có thể nhạy cảm, cần RBAC và vòng đời lưu trữ.
- **Egress/scope:** ZAP active không được vượt target/route/method được phép; có RPS, timeout, stop condition và cleanup.

### Giảm nguy cơ khi viết ZAP script

Một script passive được thiết kế để chỉ **đọc response headers** không nên lén mở network ngoài scope, gửi dữ liệu tới bên thứ ba hoặc thay đổi session. Active script cần được **peer review** kỹ hơn vì nó có thể gửi requests. Dùng mock backend và fixture được reset; không gửi thử nghiệm tới hệ thống bên ngoài nếu không được phê duyệt.

## 22. Bài tập 1 — Lựa chọn custom rule đúng đối tượng

Bạn được giao ba yêu cầu:

**A.** Trong source JavaScript, cấm dùng **eval** ngoài một module test đã định.

**B.** Trong Java/Spring, tìm dữ liệu từ HTTP request đi qua service/helper đến SQL query text.

**C.** Trên staging, phát hiện các response HTML không thỏa chính sách Content-Security-Policy của tổ chức ở một tập route.

### Câu hỏi

1. Với A, nên bắt đầu bằng pattern, taint query hay active DAST? Vì sao?
2. Với B, yêu cầu explainability tối thiểu là gì? Một query chỉ báo tên file có đủ không?
3. Với C, custom passive check và crawl có vai trò gì khác nhau?
4. Có thể dùng chung một precision/recall set để xếp hạng ba nhiệm vụ không?
5. Khi nào custom rule A hoặc B được phép trở thành required merge gate?

### Đáp án

**1.** A là **mã cấu trúc**; Semgrep pattern hoặc CodeQL AST query đều phù hợp. Không cần active DAST để tìm một lời gọi API cấm trong source. Rule nên có scope/exception chính xác và fixtures xử lý tên hàm, wrapper, comment/string.

**2.** B cần ít nhất **source, propagation, sink, file/line/revision và control cần kiểm tra**; nếu dùng query CodeQL có path visualization hoặc Semgrep taint được cấu hình đúng thì evidence tốt hơn lời báo chung. Vẫn phải review parameter binding, control flow và mô hình framework. Một query chỉ báo sink vẫn có thể là tín hiệu, nhưng chưa đáp ứng mục tiêu giải thích đường liên hàm.

**3.** Passive check kiểm tra **HTTP responses đã thu thập**; crawl/browser/API tests tạo **traffic trong phạm vi** để có response mà passive check phân tích. Có một passive rule không có nghĩa mọi route đã được kiểm tra.

**4.** Không. A/B là mục tiêu SAST trên code; C là runtime HTTP. Có thể dùng rubric bằng chứng chung nhưng test cases, labels và đơn vị confusion matrix phải khác nhau.

**5.** Sau khi có specification, positive/negative/edge fixtures, đo precision/recall/coverage, triage quy tắc đủ tin cậy, runtime ổn định, fail-safe khi rule lỗi và owner/rollback rõ. Không biến rule mới chưa hiệu chuẩn thành chặn mọi PR.

## 23. Bài tập 2 — Tính metrics và quyết định cải thiện

Một nhóm kiểm thử rule mới trên **100 ca có nhãn độc lập**, gồm **30 positive/70 negative**. Rule báo đúng 24 positive, bỏ sót 6 positive và báo sai 7 negative.

### Câu hỏi

1. Tính TP, FN, FP, TN, precision, recall, FPR.
2. Nếu mỗi false positive mất 15 phút review, 7 false positives tạo bao nhiêu thời gian review?
3. Nếu sáu false negatives đều ở một sink nhạy cảm mà scanner không mô hình hóa, nên điều chỉnh gì?
4. Nếu đổi ruleset làm số alerts giảm nhưng parse errors tăng, có thể gọi là cải thiện không?

### Đáp án

**1.** TP=24, FN=6, FP=7, TN=63; precision≈77,4%; recall=80%; FPR=10%.

**2.** 7×15 = **105 phút**, tức **1 giờ 45 phút** trong bộ thử. Chi phí triển khai thật còn phụ thuộc tần suất xuất hiện và số PR.

**3.** Phải bổ sung source/sink/framework model, mở rộng coverage hoặc chọn engine/query khác; không chỉ thay message hay severity. Thử lại trên các positive đã bỏ sót để xác minh nguyên nhân cải thiện.

**4.** Không đủ căn cứ. Phải giữ cùng scope/ground truth và phân biệt kết quả mới từ bộ rule với phần **chưa được scan**; lỗi parse không được tính true negative.

### Bài thực hành kiểm thử rule

Thiết kế một **golden test set** với các cột:

~~~text
Case ID | Language/framework | Source | Sink | Expected label
Reason for label | Tool output | Match location/trace
Reviewer verdict | Runtime | Missing coverage | Notes
~~~

Để đo khả năng giải thích, thêm **reviewer time** và **thông tin còn thiếu**. Khi một case sinh nhiều alert, phải có quy ước dedup theo đơn vị benchmark.

## 24. Bài tập 3 — Phân biệt chất lượng bằng chứng SAST và DAST

Xem bốn observations giả định:

| ID | Công cụ | Bằng chứng |
| --- | --- | --- |
| O-1 | Semgrep | message.js:18 dùng innerHTML, structural pattern |
| O-2 | CodeQL | URL query → helper → innerHTML trong cùng revision |
| O-3 | ZAP | GET /notices phản chiếu marker trong HTML response |
| O-4 | Browser test | Marker tạo một node HTML trong DOM ở đúng deploy và role |

### Câu hỏi

1. O-1 có tự chứng minh XSS không?
2. O-2 có phải trace runtime không?
3. O-3 đã chứng minh browser parse marker thành HTML chưa?
4. O-4 tăng chất lượng evidence theo cách nào?
5. Có nên gộp tất cả thành một issue chỉ vì cùng nhãn CWE-79?
6. Khi sửa thành textContent, cần retest những gì?

### Đáp án

**1.** Không. O-1 chỉ cho thấy pattern gán HTML.

**2.** Không. O-2 là **dataflow tĩnh**, chưa chứng minh request đó đã chạy ở môi trường triển khai.

**3.** Chưa. Marker trong HTTP response có thể được escape hoặc nằm trong JSON, comment hay một ngữ cảnh không được parse thành HTML.

**4.** O-4 cho thấy **hành vi DOM cụ thể** trên đúng bản deploy/role, hỗ trợ cơ chế HTML parsing. Vẫn không tự chứng minh script đã chạy hoặc mức độ tác động cuối cùng.

**5.** Không. Cần xác minh revision, route-to-component mapping, cùng source/sink và root cause. Cùng CWE hoặc cùng tên trang không đủ chứng minh cùng lỗ hổng.

**6.** Test rằng input được hiển thị như **text**, không sinh HTML node; quét lại SAST trên commit sửa; browser/API retest trên bản deploy chứa fix; xem các component/caller khác dùng helper đó và xác nhận coverage.

## 25. Sai lầm thường gặp khi đánh giá công cụ

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Chọn scanner có nhiều findings nhất | Nhiều noise/duplicates không có giá trị | Dùng ground truth, precision/recall và reviewer time |
| Chọn scanner có ít findings nhất | Có thể bỏ sót hoặc không quét đủ | Kiểm tra coverage, FN và scan completeness |
| So ZAP với CodeQL bằng số source lines | So sai đơn vị quan sát | Đánh giá riêng SAST và DAST use cases |
| Coi structural match là chứng cứ exploit | False positives và severity sai | Review source–sink, guard, runtime khi cần |
| Coi CodeQL codeFlows là runtime traces | Kết luận vượt bằng chứng | Ghi rõ đường theo mô hình tĩnh |
| Coi marker reflected là XSS | Không kiểm tra DOM context | Có browser/runtime test tương ứng |
| Rule message được viết hay nhưng bịa source | Explainability giả tạo | Liên kết explanation với raw evidence |
| Chỉ test positive cases | Precision nhìn có vẻ cao | Bổ sung negative/edge cases độc lập |
| Đếm alerts là units TP | Đếm trùng nhiều paths | Định nghĩa case/root cause và dedup |
| Test toàn mẫu từ scanner A | Thiên lệch benchmark | Independent gold set và reviewer |
| Không tính failed runs | Giấu reliability/coverage gaps | Theo dõi completion rate riêng |
| CodeQL không build nhưng report 0 findings | Tưởng đã quét thành công | Incomplete/failure, repair and rerun |
| ZAP quét login mà coi đạt private scope | Bỏ sót route/role | Auth preflight và operation matrix |
| Không version custom rule | Không tái hiện được kết quả | Pin rule/query/script và engine |
| Suppress global vì một false positive | Gây false negatives rộng | Suppress hẹp, có evidence, expiry và owner |
| Mỗi lần update rule lại thay baseline âm thầm | Che nợ bảo mật | Review changes, lưu changelog |
| Cấp secrets cho untrusted PR scripts | Lộ credential/source/data | CI least privilege và isolation |
| Chỉ so giá license | Bỏ chi phí reviewer/CI/staging | Tính tổng chi phí sở hữu |
| Lưu raw ZAP traffic không che cookie | Tạo lỗ hổng mới | Redaction, RBAC và retention |

## 26. Checklist trước khi quyết định sử dụng công cụ

**Nhu cầu và phạm vi**

- [ ] Có threat model và câu hỏi bảo mật cụ thể.
- [ ] Đã phân loại use case là source code, dataflow, configuration hay runtime behavior.
- [ ] Đã chọn ngôn ngữ/framework, repository/build và staging operation/role liên quan.
- [ ] Đã xác minh phiên bản/edition công cụ có những tính năng cần dùng.
- [ ] Có owner của rule, báo cáo và remediation.

**Custom rules**

- [ ] Có rule specification, source/sink/guard và các trường hợp không áp dụng.
- [ ] Có positive, negative, edge fixtures đã gán nhãn độc lập.
- [ ] Có quy tắc dedup và đơn vị confusion matrix rõ.
- [ ] Đã đo precision, recall, false negatives và chi phí reviewer.
- [ ] Đã kiểm tra runtime, build, query/script timeouts và phiên bản rule.
- [ ] Có peer review, change log, rollback và cách suppress có hạn.

**Explainability và evidence**

- [ ] Finding có rule ID, location và commit/deploy đúng.
- [ ] Phân biệt structural match, taint/path query và runtime HTTP observation.
- [ ] Có trace hoặc expected/observed đúng năng lực thực tế của tool.
- [ ] Không tự suy source/role/exploit từ tên CWE hoặc message.
- [ ] Có điều kiện tái hiện, fixture, auth state, scan scope và limitations.
- [ ] Raw evidence được bảo vệ, redacted, có retention và nguồn tham chiếu.

**CI/CD và vận hành**

- [ ] Scanner lỗi, parse/build lỗi, timeout, mất auth không được coi là “0 findings”.
- [ ] Fast/deep profiles và required checks được xác định theo event/risk.
- [ ] Rule mới trải qua shadow/warn trước khi trở thành blocking gate khi cần.
- [ ] Kết quả có tool/ruleset version, scan scope, run ID và reviewer verdict.
- [ ] DAST chỉ chạy với permission, staging, request limits và safety controls.
- [ ] Người viết rule không tự vô hiệu hóa branch protection hoặc cấp secrets cho PR không tin cậy.
- [ ] Có lịch đánh giá lại hiệu suất và false-positive patterns khi nâng cấp stack.

## Ghi nhớ

**Lựa chọn công cụ SAST/DAST phải dựa trên công việc cần chứng minh, không dựa trên tên thương hiệu hay số lượng cảnh báo.** Với **Semgrep**, hãy đánh giá khả năng diễn đạt pattern/taint, test rule và độ nhiễu; với **CodeQL**, hãy đánh giá mô hình chương trình, dataflow path, chi phí query và khả năng giải thích; với **OWASP ZAP**, hãy đánh giá HTTP/runtime evidence, auth/operation coverage và an toàn active testing. Một finding tốt phải có **nguồn gốc rõ, vị trí chính xác, cơ chế được giải thích, giới hạn minh bạch và cách tái hiện/kiểm chứng bản sửa**. Custom rules cần **bộ test độc lập, precision/recall, reviewer feedback, owner, versioning và CI/CD failure handling**. Quan trọng nhất: **cảnh báo nhiều chưa chắc tốt, cảnh báo ít chưa chắc an toàn, và một bản giải thích thuyết phục không thay thế được bằng chứng thực tế.**
