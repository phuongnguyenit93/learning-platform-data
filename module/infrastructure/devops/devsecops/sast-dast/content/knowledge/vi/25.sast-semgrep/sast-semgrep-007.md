# Đánh giá giới hạn phân tích theo ngôn ngữ và chế độ được sử dụng

Một dự án có cả **Java/Spring Boot**, **TypeScript/React**, cấu hình **YAML**, template và một số đoạn **SQL**. Nhóm bảo mật bật Semgrep trong CI, thấy công cụ đọc được hàng nghìn tệp và trả “0 findings” ở một lần chạy. Họ kết luận toàn bộ dịch vụ đã được kiểm tra SAST. Nhưng thực tế, có thể Semgrep chỉ chạy vài rule phù hợp Java, thiếu rule cho TypeScript, bỏ qua template, không theo được dữ liệu đi qua controller–service–repository, hoặc chạy ở một chế độ phân tích không hỗ trợ luồng liên tệp mà nhóm đang kỳ vọng.

**Vấn đề không nằm ở việc Semgrep tốt hay xấu; vấn đề là phạm vi kết luận.** Một kết quả “không phát hiện” chỉ có ý nghĩa khi ta biết **ngôn ngữ nào được phân tích, parser nào hoạt động, những rule nào được áp dụng, chế độ engine/dataflow nào được dùng, đường source–sink nào có thể được theo dõi và code nào không được quét**.

Bài thuộc chương **SAST với Semgrep** của module **DEVSECOPS_SAST_DAST**. Từ mục tiêu phân biệt **phân tích mã nguồn tĩnh SAST** với **kiểm thử động DAST**, chúng ta sẽ đánh giá chính xác giới hạn của Semgrep theo ngôn ngữ, framework và chế độ; đọc/xác minh kết quả; phân biệt false positive với false negative do coverage; và đưa phép kiểm tra vào CI/CD. **CodeQL** và **OWASP ZAP** được đề cập như các kỹ thuật bổ trợ khi dữ liệu/đường thực thi vượt năng lực của một cấu hình Semgrep cụ thể.

> **Lưu ý về phiên bản:** Semgrep có nhiều phiên bản, engine, command mode, gói sản phẩm và tính năng thay đổi theo thời gian. Khả năng phân tích liên hàm/liên tệp, hỗ trợ một ngôn ngữ, rule pack hoặc tích hợp platform **phải được đối chiếu với tài liệu và license của phiên bản thực tế**. Các bảng trong bài là **khung kiểm chứng**, không phải tuyên bố rằng một phiên bản Semgrep bất kỳ luôn có hoặc không có tính năng nào. Ví dụ chỉ dùng code giả trong lab được phép, không chạy exploit vào dịch vụ thật.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **language recognition**, **parse coverage**, **rule coverage**, **dataflow coverage**, **framework modeling** và **runtime coverage**.
2. Giải thích Semgrep dùng **structural pattern matching** theo AST/CST và vì sao khác tìm chuỗi bằng grep/regex.
3. So sánh rule **search/pattern**, **taint**, cách dùng `generic` hoặc `regex`, và những giả định sai khi chuyển giữa chúng.
4. Hiểu **intrafile, interprocedural, interfile**, source–sink–sanitizer và giới hạn đối với reflection/dynamic dispatch/async.
5. Đánh giá sự khác biệt giữa **Semgrep OSS/Community Edition, Pro Engine và các workflow/platform** mà không suy tính năng từ nhãn marketing.
6. Phân tích giới hạn theo **Java/Spring**, **JavaScript/TypeScript**, **Python**, template, SQL nhúng, generated code, cấu hình/IaC.
7. Đọc output và log để biết **file nào được quét, rule nào đã chạy, parse errors, exclusions và suppressions**.
8. Dùng **positive/negative fixtures** đo việc Semgrep phát hiện được các đường rủi ro mong đợi, không chỉ tin “0 findings”.
9. Thiết kế kết luận **PASS, FAIL_SECURITY, INCONCLUSIVE_COVERAGE, NOT_APPLICABLE** theo từng tập rule/ngôn ngữ.
10. Quyết định khi nào cần **CodeQL, runtime/API tests, ZAP hoặc manual review** để kiểm đường rủi ro mà Semgrep chưa chứng minh được.

## 2. Sáu lớp coverage thường bị trộn làm một

Một câu “Semgrep hỗ trợ Java” không nói đủ về khả năng tìm lỗ hổng của **ứng dụng Java/Spring cụ thể**.

| Lớp | Câu hỏi phải hỏi | Ví dụ | Có thể sai nếu bỏ qua |
|---|---|---|---|
| **File discovery** | Tệp thực sự vào tập scan không? | `OrderController.java` trong đúng module | File bị ignore hoặc scan nhầm root |
| **Parsing/language** | Analyzer hiểu cú pháp tệp theo parser phù hợp? | Java source parse thành các node | Một phần file parse lỗi, extension không được xử lý |
| **Rule applicability** | Rule với `languages` tương ứng có được bật? | Rule SQLi áp Java, không chỉ Python | Java được parse nhưng **0 rule thích hợp** |
| **Pattern semantics** | Rule nhận diện đúng cấu trúc/cú pháp? | Nối string tới SQL sink | Rule chỉ tìm `executeQuery(...)` literal và bỏ wrapper |
| **Dataflow/model** | Tool theo được source→propagation→sink? | HTTP param qua service tới repository | Path qua function/file/callback ngoài phân tích |
| **Runtime/policy** | Guard, quyền và môi trường có thực sự an toàn? | Tenant authorization có hiệu lực | Source pattern không chứng minh behavior |

Một scan có thể **PASS ở lớp parsing** nhưng **FAIL ở rule coverage**. Một rule có thể match **đúng cú pháp** mà vẫn **false positive về bảo mật** do code có guard. Ngược lại, một rule đúng về một đường cụ thể không chứng minh mọi đường khác đã được kiểm.

### 2.1. Tách outcome khỏi observation

```text
"Semgrep returned zero findings"
  != "all application code was parsed"
  != "all relevant rules ran"
  != "all source→sink paths were modeled"
  != "the deployed application is secure"
```

Bản ghi nên diễn đạt cụ thể:

> “Semgrep trên commit `abc1234`, ruleset `rules-v3`, engine/mode `E` đã phân tích thành công tập Java source đã kê khai, phát hiện 0 match của các rule SQLi đang bật. Phân tích liên tệp cho luồng Controller→Service→Repository **chưa được xác minh**; phần đó còn phải kiểm bằng review, CodeQL hoặc integration tests.”

Đây là một kết luận **có phạm vi**, không biến thiếu khả năng quan sát thành khẳng định không có lỗ hổng.

### 2.2. Ma trận trả lời nhanh

| Kết quả | Cách diễn giải đúng |
|---|---|
| File Java không được include | `NOT_SCANNED`, không nói “không có lỗi” |
| Java parser fail | `PARSE_INCOMPLETE` hoặc `INCONCLUSIVE_COVERAGE` |
| File parse thành công, không có rule liên quan | `RULE_COVERAGE_GAP` |
| Rule search không match | Không thấy cú pháp mà rule mô tả |
| Rule taint không match | Không thấy flow trong **năng lực/biên giới taint hiện có** |
| Rule match | Có **candidate finding**, cần xem ngữ cảnh |
| Rule match nhưng guard đã chứng minh an toàn | Có thể là `FALSE_POSITIVE` của observation cụ thể |
| DAST không phát hiện | Chỉ có ý nghĩa với đúng route, user, build, payload và scan coverage |

## 3. Semgrep phân tích mã theo những lớp kỹ thuật nào?

Semgrep là công cụ kết hợp **các pattern/rule** với parser và engine phù hợp cho ngôn ngữ, giúp tìm cấu trúc trong mã mà không chỉ dựa vào chuỗi chữ. Tuy nhiên, chính xác mức độ phân tích dataflow, cross-function và cross-file phụ thuộc engine/rule/version.

### 3.1. Structural search: hiểu cấu trúc tốt hơn grep

Ví dụ Python:

```python
# Fixture giả; không triển khai code này.
def run_expression(request):
    user_text = request.args.get("q", "")
    return eval(user_text)
```

Một rule tìm `eval(...)` có thể nhận diện call syntax dù spacing, line break hoặc tên biến khác nhau. Nó không phải chỉ tìm chuỗi `"eval("` trong văn bản.

Với Semgrep pattern, **metavariables** như `$EXPR` có thể đại diện cho một biểu thức phù hợp; `...` mô tả vùng cấu trúc theo syntax Semgrep và không phải regex `.*` thông thường.

Ví dụ rule **search mode**:

```yaml
rules:
  - id: lab.python.eval-call
    languages: [python]
    severity: WARNING
    message: "Review use of eval() with untrusted data."
    pattern: eval(...)
```

Rule này có thể bắt những call đến `eval` trong pattern scope, nhưng **không tự biết input có tin cậy hay không**. Một call dùng constant expression có thể vẫn match; nếu rule chỉ match một tên hàm cụ thể, wrapper hoặc alias có thể tạo false negative.

### 3.2. AST/CST-aware không có nghĩa type-system proof

Structural matching thường có lợi thế trước văn bản thuần trong các bài toán:

- Biết đâu là call expression, assignment, method invocation thay vì comment.
- Tìm pattern qua định dạng spacing/line breaks.
- Kết hợp `patterns`, `pattern-either`, `pattern-not`, `pattern-inside` và metavariables để thu hẹp ngữ cảnh.
- Một số rule có thể dùng thông tin type hoặc semantic matching theo khả năng analyzer/ngôn ngữ.

Nhưng Semgrep **không tự chứng minh toàn bộ chương trình an toàn**. Alias, type inference, polymorphism, dynamic dispatch, dependencies, reflection hoặc generated code có thể nằm ngoài phạm vi của một engine/rule.

### 3.3. Search mode: “đúng hình” không bằng “đúng lỗ hổng”

Một pattern có thể nêu:

```text
If code calls dangerousFunction(...), report candidate.
```

Nó phát hiện **API nguy hiểm/cấu trúc nghi vấn**, chưa chắc có source không tin cậy, reachability hoặc thiếu guard. Nếu giữ pattern quá rộng, false positives tăng; nếu thêm quá nhiều điều kiện, false negatives tăng. Phải đo trên fixture có ground truth.

### 3.4. Taint mode: mô hình nguồn, sink, sanitizer và propagation

Taint analysis hỏi: **dữ liệu đánh dấu không đáng tin có thể đi tới sink nguy hiểm không?**

```mermaid
flowchart LR
    A["Source\nHTTP query parameter"] --> B["Assignment / transformation"]
    B --> C["Method call / wrapper"]
    C --> D{"Sanitizer or trusted guard?"}
    D -->|"No / unmodeled"| E["Sensitive sink\nSQL, eval, HTML, command"]
    D -->|"Yes, modeled and valid"| F["Safe path for this property"]
```

Một rule taint cần định nghĩa:

- **Source**: nơi dữ liệu không tin cậy xuất hiện.
- **Sink**: thao tác có hậu quả nếu nhận input không an toàn.
- **Sanitizer**: chuyển đổi bảo vệ đúng sink/context; không phải mọi helper có tên `sanitize` đều an toàn.
- **Propagation**: assignment, transformation, container, field, function calls; mức theo dõi phụ thuộc engine/ngôn ngữ/rule.

**Taint finding là ứng viên cần xác minh**, không tự chứng minh exploitability. Ngược lại, tool không thấy flow không đủ chứng minh flow không tồn tại.

## 4. So sánh search, taint, generic và regex

| Cách dùng | Thế mạnh | Biên giới phân tích | Dễ sai khi |
|---|---|---|---|
| **AST/structural search** | Tìm API/cú pháp theo ngôn ngữ | Không tự theo source→sink tùy ý | Dùng match count làm số lỗ hổng |
| **Taint mode** | Mô tả nguồn–luồng–sink–sanitizer | Giới hạn propagation/framework/engine | Cho rằng bất kỳ wrapper liên file nào cũng được theo |
| **`generic` mode** | Tìm pattern trên cấu trúc văn bản không có parser ngôn ngữ phù hợp | Không có AST/type semantic của ngôn ngữ đích | Dùng để “chứng minh” logic Java/SQL |
| **`regex` mode / regex patterns** | Tìm chuỗi có cấu trúc đơn giản | Khó phân biệt comment, string, nested syntax, dataflow | Dùng regex để phân tích chương trình |
| **Rule bundle/policy** | Kết hợp nhiều checks | Chỉ bao phủ tập đã bật/cấp quyền | Tưởng rule pack là toàn bộ CWE/OWASP |
| **Semgrep engine nâng cao** | Có thể tăng dataflow/cross-file theo tính năng | Khác nhau theo license, mode, version, language | Đánh đồng output CE và Pro |

Các tên `generic`, `regex` và cơ chế engine chính xác phải kiểm trong **version Semgrep thực**. Đôi khi rule cho một loại tệp nằm ở ngôn ngữ cấu hình (YAML/JSON) chứ không dùng parser semantic của ngôn ngữ ứng dụng.

### 4.1. Khi nào dùng structural search?

Thích hợp tìm:

- API có nguy cơ cao xuất hiện trong code.
- Cấu hình security thiếu an toàn khi biểu diễn rõ bằng syntax.
- Những mẫu anti-pattern trong một file hoặc function.
- Việc dùng API deprecated theo policy.
- Nơi cần review manual hoặc thêm test.

**Không phù hợp làm bằng chứng duy nhất** cho lỗ hổng phụ thuộc principal, dữ liệu runtime, call graph liên tệp hoặc dynamic dispatch.

### 4.2. Khi nào dùng taint?

Khi rủi ro phụ thuộc đường dữ liệu:

```text
HTTP parameter → application variable → helper → sink
```

Ví dụ nguy cơ injection, XSS, SSRF hoặc command execution. Tuy nhiên chính khả năng theo đường qua helper, class, module, callback, scope và sanitizer cần được xác minh theo mode.

### 4.3. Khi nào dùng generic/regex?

Có thể dùng khi **chưa có parser ngôn ngữ phù hợp** hoặc muốn tìm text signature đơn giản trong file cấu hình/template. Ví dụ tìm một key đáng ngờ trong cấu hình — **nếu** rule không cần hiểu ngữ nghĩa ứng dụng.

Generic/regex **không tự nâng cấp** sang Java/Python dataflow. Một match của regex trên string literal hoặc comment có thể tạo false positive; một biểu thức được ghép qua nhiều phần có thể không match. Không gọi generic regex scan là “đã phân tích semantic” ngôn ngữ chưa hỗ trợ.

## 5. Search rule và taint rule: hai phép kiểm có câu hỏi khác nhau

### 5.1. Một rule structural minh họa

```yaml
rules:
  - id: lab.python.eval-call
    languages: [python]
    severity: WARNING
    message: "Review eval usage and confirm trusted input."
    pattern: eval(...)
```

Với fixture:

```python
def constant_only():
    return eval("1 + 1")

def request_driven(request):
    expression = request.args.get("expr", "")
    return eval(expression)
```

Cả hai đoạn có thể match **cùng cú pháp**. Điều đó không đồng nghĩa chúng có cùng mức nguy cơ: input constant và input người dùng khác trust boundary. Một rule tìm call **không phải taint rule**.

### 5.2. Một rule taint minh họa

```yaml
rules:
  - id: lab.python.request-to-eval
    languages: [python]
    severity: ERROR
    message: "Untrusted request value may reach eval()."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($EXPR)
```

Mục tiêu là đánh dấu giá trị từ `request.args.get(...)` và tìm đường đến `eval(...)`. Để dùng thực tế:

- Xác minh rule parse và match bằng **Semgrep version đã pin**.
- Xác minh code có dùng đúng framework/API source hay không (Flask `request`, alias, wrapper, FastAPI).
- Đo việc một biến trung gian trong cùng file có được theo không.
- Đo việc chuyển qua function/file khác có được theo không.
- Kiểm các nguồn khác (`request.json`, headers, files, message payload).
- Kiểm sanitizer/boundary ở sink theo chính ngữ cảnh.
- Bổ sung negative fixture để phát hiện false positives.

**Không tuyên bố rule mẫu này bao phủ mọi Python injection**. Nó là một thử nghiệm hẹp. Với ngôn ngữ/engine/version khác, khả năng propagation và cú pháp nguồn cần được xác minh.

### 5.3. Điểm mù khi mô hình source sai

```python
# Source trong app khác với rule chỉ hiểu request.args.get(...).
from fastapi import Request

async def endpoint(req: Request):
    text = req.query_params.get("expr", "")
    return eval(text)
```

Nếu rule chỉ nhận `request.args.get(...)`, nó có thể không nhận `req.query_params.get(...)`. **Python được parser hỗ trợ** không chứng minh rule hiểu mọi HTTP source của mọi framework Python.

### 5.4. Điểm mù khi mô hình sink sai

```python
def unsafe_evaluate(expression):
    return eval(expression)

def handler(request):
    value = request.args.get("expr")
    return unsafe_evaluate(value)
```

Nếu engine/rule không theo được qua function call hoặc chỉ match direct `eval(...)` tại caller, việc không thấy finding ở `handler` không phải bằng chứng an toàn. Một rule structural khác có thể vẫn tìm `eval` ở helper nhưng không biết data source. Hai observations này cần ghép theo risk path.

## 6. Ngôn ngữ được nhận diện không đồng nghĩa lỗ hổng được hiểu

Mỗi ngôn ngữ có cú pháp, hệ kiểu, module loader, framework, runtime và cách biểu diễn dataflow khác nhau. Khi một vendor ghi “hỗ trợ JavaScript”, phải hỏi: *hỗ trợ những kiểm tra nào trên TypeScript decorators, JSX, server components, dynamic import, runtime templates và JavaScript được generate?*

### 6.1. Ma trận để đánh giá từng ngôn ngữ của dự án

| Ngôn ngữ / loại file | Câu hỏi cần thử với đúng tool version | Giới hạn thường gặp |
|---|---|---|
| **Java** | Parser có hiểu source/annotations, Java version, Spring callsites? | Reflection, proxies, Lombok/generated, cross-module calls |
| **JavaScript** | Có parse JS syntax/JSX đang dùng? | Dynamic property access, runtime code, callbacks |
| **TypeScript** | Có hiểu TS/TSX decorators, inferred types và path aliases theo mode? | Type-driven semantics, transpilation, aliases |
| **Python** | Có nhận đúng framework sources/sinks? | Monkey patching, dynamic imports, decorators |
| **Go** | Parser và framework/API models phù hợp? | Interface dispatch, generated code, multiple packages |
| **PHP/Ruby** | Có rules/framework-specific sources và sinks? | Dynamic method dispatch, metaprogramming |
| **Kotlin/Scala/C#/Rust** | Engine hiện có hỗ trợ chính xác ngôn ngữ/feature nào? | Không được suy từ hỗ trợ Java/C-like syntax |
| **SQL files** | Scanner match text hay hiểu dialect/transaction/policy? | SQL nhúng trong string, dynamic SQL, dialect-specific |
| **HTML/templates** | Parser có hiểu template framework/autoescaping context? | Server-side rendering, mixed-language syntax |
| **YAML/JSON/TOML** | Rule có kiểm đúng key/value hierarchy? | Cấu hình runtime/overrides không nằm trong file |
| **Dockerfile/Terraform/IaC** | Có rule và parser cho artifact/DSL thực? | Environment variables, generated configs, deployment drift |
| **Generated/vendor code** | Có included/excluded theo policy và chịu trách nhiệm khắc phục? | Bỏ sót runtime code; nhiều noise |
| **Binary/bytecode** | Engine có được thiết kế cho input này không? | Source scan không chứng minh đã kiểm binary |

**Bảng trên là các câu hỏi đánh giá**, không phải danh sách ngôn ngữ hay tính năng được Semgrep bảo đảm ở mọi phiên bản. Khi chọn chế độ cần tra tài liệu `Supported languages`, `Rule syntax`, `Engine features` và kiểm bằng fixture cho chính ngôn ngữ đó.

### 6.2. “Parser có hỗ trợ” mới là điều kiện cần

Ví dụ với `TypeScript`:

```typescript
// Fixture chỉ dùng để kiểm parser/rule.
export function renderMessage(query: URLSearchParams) {
  const message = query.get("message") ?? "";
  document.querySelector("#msg")!.innerHTML = message;
}
```

Một rule tìm `innerHTML` có thể phát hiện sink. Nhưng để đánh giá nguy cơ XSS cần xét:

- `query.get` có được mô hình là source không?
- `innerHTML` có phải sink trong ngữ cảnh này?
- Dữ liệu có sanitizer/Trusted Types đúng cách trước sink không?
- TypeScript compiled code/JS bundle có thay codepath không?
- Có framework autoescaping hoặc component wrapper?
- Có DOM sink khác qua dynamic property name không?

Không thể suy từ một match **mọi entrypoint XSS** trong frontend đã được kiểm.

### 6.3. Parse errors và skip files cần có dashboard riêng

Một scan “thành công” về mặt process có thể có file parse lỗi hoặc file bị ignore vì size/extension/config. Nếu các file đó thuộc **critical security path**, thiếu coverage phải được báo riêng, không hạ thành warning vô hình.

## 7. Java/Spring: framework semantics vượt khỏi syntax match

Một service Spring Boot có các tầng:

```text
HTTP controller
  → DTO binding / validation
  → Service logic
  → Repository / JDBC / HTTP client
  → Database / external API
```

Một lỗ hổng có thể cần theo input từ `@RequestParam` qua nhiều hàm/tệp đến sink, cộng với kiểm principal từ Spring Security. Điều này không tự có chỉ vì `OrderController.java` được parse.

### 7.1. Ví dụ controller → service → sink

```java
// OrderController.java — lab fixture, không đưa lên production.
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/orders/search")
    List<Order> search(@RequestParam String name) {
        return service.search(name);
    }
}
```

```java
// OrderService.java — purposely unsafe lab fixture.
class OrderService {
    private final JdbcTemplate jdbc;

    List<Order> search(String name) {
        String sql = "SELECT id FROM orders WHERE customer_name = '"
            + name + "'";
        return jdbc.query(sql, orderMapper);
    }
}
```

**Root cause:** request input tham gia ghép cú pháp SQL. Một rule tìm nối chuỗi ở sink có thể match độc lập với controller. Nhưng một rule bắt đầu tại `@RequestParam` và theo flow tới `jdbc.query` **qua class/tệp khác** phụ thuộc khả năng liên hàm/liên tệp của engine và cách rule định nghĩa models.

### 7.2. Bản sửa và regression

```java
// Fix principle: input is bound data, not SQL syntax.
List<Order> search(String name) {
    return jdbc.query(
        "SELECT id FROM orders WHERE customer_name = ?",
        orderMapper,
        name
    );
}
```

Dùng parameter binding cho **giá trị**. Với identifier/column/order by được client chọn, cần allowlist; `?` không thay mọi cấu trúc SQL. Sau fix cần test đặc trưng dataflow, review và scan đúng source/build, không chỉ dựa alert biến mất.

### 7.3. Security annotation không tự nói policy đúng

Ví dụ:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id) {
    return service.findById(id);
}
```

Role `VIEWER` có thể đúng nhưng thiếu **object ownership/tenant/share policy**. Một rule structural có thể không biết một người dùng VIEWER không được đọc private object của VIEWER khác. Cần:

- Code review policy tại đúng entrypoint.
- SAST taint/security rules phù hợp nếu có.
- API integration test user A/B, same-role cross-owner, cross-tenant.
- DAST ZAP có authentication hoặc targeted authorization tests.
- Kiểm response body **và side effects**, không chỉ `403`.

### 7.4. Trường hợp dễ tạo lỗ hổng coverage

- `@RequestParam`, `@PathVariable`, `@RequestBody` và Jackson custom deserialization.
- Spring Security filters/custom authorization managers, `@PreAuthorize`, method security, proxies.
- Bean injection và interface implementations.
- Lombok/generated methods, annotation processors, MapStruct.
- JPA native queries, `JdbcTemplate` wrappers, query builder, dynamically assembled SQL.
- Spring MVC + WebFlux/reactive chains và async callbacks.
- Custom validation/sanitizers chỉ đúng một sink/context.
- Modules được build bằng profile khác, feature flags, source sets.
- Reflective calls, plugin loaders hoặc dynamic classpath.

Mỗi mục là **câu hỏi cần thử**, không mặc định Semgrep luôn không thể xử lý.

## 8. JavaScript/TypeScript: động, bất đồng bộ và framework rendering

Một rule chạy trên JS/TS có thể match DOM sink, Node.js API hoặc unsafe configuration. Nhưng runtime semantics có thể phụ thuộc bundler, transpiler, callback, component, environment và external data.

### 8.1. DOM XSS: cùng biến nhưng hai sinks khác nhau

```javascript
const input = new URLSearchParams(location.search).get("m") || "";

// Candidate unsafe rendering:
document.querySelector("#target").innerHTML = input;

// Safer for text-only:
document.querySelector("#target").textContent = input;
```

Một rule match `innerHTML` có thể tìm candidate. Để gọi flow này là XSS thật cần xét **source, context, sanitizer, CSP/Trusted Types và khả năng khai thác**; `textContent` tránh HTML parsing khi chỉ cần text, nhưng không có nghĩa toàn ứng dụng không còn XSS.

### 8.2. Framework abstractions

- React thông thường escape text bindings, nhưng việc dùng raw HTML sink cần review.
- Angular/Vue/Svelte và các templating engines có cơ chế escaping, trust/unsafe APIs khác nhau; **không áp một sanitizer model chung**.
- Next.js/Nuxt hoặc SSR+client hydration có hai ranh giới trust khác nhau.
- Dynamic imports, lazy loading và generated bundles có thể thay runtime path.
- AST match trên source không cho biết response sau CDN/proxy và browser policy.

### 8.3. JavaScript callback và dynamic property

```javascript
function write(node, key, value) {
  node[key] = value;
}
const property = config.dynamicProperty;
write(document.querySelector("#target"), property, userInput);
```

Nếu `property` là `"innerHTML"`, đây có thể là nguy cơ; nếu `"textContent"` thì không có cùng HTML interpretation. Pattern chỉ tìm literal `.innerHTML` có thể bỏ qua dynamic property. Taint/dataflow qua callback/helper và giá trị property phụ thuộc analyzer/mode.

### 8.4. TypeScript types không phải runtime validation

```typescript
type Url = string;
function fetchDocument(url: Url) {
  return fetch(url);
}
```

Type `Url` chỉ là alias compile-time, không chứng minh URL đã được allowlist hay không dẫn SSRF. SAST rule cần mô hình **giá trị/nguồn/sink**; DAST và integration tests có thể xác minh redirects, egress, DNS và runtime configuration.

## 9. Python và ngôn ngữ động: thuận tiện cho mẫu thử, khó chứng minh đầy đủ

Các cơ chế có thể khiến một rule hẹp không bao phủ hết:

- `getattr`, monkey patching, dynamic imports.
- Decorators thay đổi control flow hoặc auth behavior.
- Framework source khác nhau: Flask, FastAPI, Django và các wrappers.
- SQLAlchemy/Jinja2 templating với safe/unsafe APIs và context-specific escaping.
- Async tasks, message consumers, Celery callbacks.
- Alias `import subprocess as sp` hoặc wrapper nội bộ.
- Custom sanitizer chỉ hoạt động trong một số contexts.

### 9.1. Cần phân biệt API và dataflow

```python
# Parser có thể nhận rõ call, nhưng rule phải nhận đúng wrapper.
def execute_expression(expression):
    return eval(expression)

async def handle(req):
    raw = req.query_params.get("expr")
    return execute_expression(raw)
```

Nếu rule source là `request.args.get(...)` và sink là `eval(...)`, route này dùng `req.query_params.get(...)`. Không match **không phải kết luận an toàn**, mà là source model chưa phù hợp framework.

### 9.2. Safe fixture cũng phải tồn tại

```python
def safe_display(value):
    return {"text": str(value)}

def safe_constant():
    return eval("2 + 2")  # Still review whether eval is permitted by policy.
```

Test negative cases giúp giảm noise; không nhất thiết mọi `eval` literal đều an toàn theo coding standard, nhưng finding injection phải tách **policy violation** và **untrusted-taint flow**.

## 10. Không được coi generic/regex là semantic analysis của file chưa được parse

Giả sử có template trộn HTML và cú pháp server:

```html
<div>{{ displayName }}</div>
<script>
  const value = "{{ message }}";
</script>
```

Một generic pattern có thể tìm `{{ message }}` nhưng không biết:

- Engine template có autoescape HTML/JS contexts không?
- `message` là dữ liệu đã tin hay chưa?
- Chuỗi ở trong JavaScript có được escape cho JS-string context không?
- File rendered output có dùng Content Security Policy/Trusted Types?
- Có hai layer escaping diễn ra ở frontend và backend không?

**Sự hiện diện của placeholder không tự là XSS**, còn vắng pattern generic không chứng minh template an toàn.

### 10.1. SQL nhúng trong Java/Python/JS

Một file `.sql` riêng có thể được match theo parser hoặc text rule; **SQL nằm trong Java string** cần rule hiểu cấu trúc Java và query building. Nếu phần SQL được ghép từ nhiều fragments, một regex tìm `SELECT ... WHERE` dễ sai hoặc bỏ sót.

### 10.2. IaC, YAML và secret-like text

Một YAML rule có thể kiểm `debug: true` hoặc một key config, nhưng:

- Key có thể bị override bằng env var/Helm/Kustomize/ConfigMap.
- Tệp không được deploy.
- Mẫu khác ứng dụng dùng `debug` như dữ liệu, không phải security flag.
- Một secret-like text có thể là dữ liệu giả hoặc credential thật cần triage.
- AST parser cho YAML không hiểu toàn bộ semantics Kubernetes/Terraform.

Với infrastructure security, có thể dùng Semgrep rules thích hợp cộng với chuyên dụng IaC validation và **deployed configuration checks**, tránh diễn giải quá mức.

## 11. Giới hạn *intrafile*, *interprocedural* và *interfile*

Trong review kết quả Semgrep, cần phân biệt **đường dữ liệu nằm ở đâu**:

- **Intra-expression:** trong cùng biểu thức, ví dụ `eval(request.args.get("x"))`.
- **Intraprocedural:** qua nhiều câu lệnh trong cùng function/method.
- **Interprocedural:** qua lời gọi function/method, có thể cùng file hoặc khác file.
- **Interfile/cross-module:** qua tệp, package, class, module, dependency hoặc service boundary.
- **Interservice/runtime:** qua HTTP/message broker/database và hoạt động thực tế của nhiều service.

Đây là các khái niệm phân tích, không phải lời hứa rằng một chế độ Semgrep bất kỳ hỗ trợ đầy đủ mọi mức.

### 11.1. Bốn fixtures khác nhau có cùng ý nghĩa bảo mật

**Trường hợp A — source và sink trong cùng biểu thức:**

```python
from flask import request

def route_a():
    return eval(request.args.get("expr", ""))
```

**Trường hợp B — qua biến trong cùng function:**

```python
from flask import request

def route_b():
    raw = request.args.get("expr", "")
    normalized = raw.strip()
    return eval(normalized)
```

**Trường hợp C — qua function ở cùng file:**

```python
from flask import request

def unsafe_evaluate(value):
    return eval(value)

def route_c():
    value = request.args.get("expr", "")
    return unsafe_evaluate(value)
```

**Trường hợp D — qua module khác:**

```python
# api.py
from flask import request
from helpers import unsafe_evaluate

def route_d():
    value = request.args.get("expr", "")
    return unsafe_evaluate(value)
```

```python
# helpers.py
def unsafe_evaluate(value):
    return eval(value)
```

Các ví dụ chỉ được đặt trong **lab fixture**. Chúng giúp xác nhận engine/rule có thực sự theo được dữ liệu ở từng boundary. Nếu A/B match nhưng C/D không, không được kết luận C/D an toàn — đó là **giới hạn mô hình/engine trong phép thử**, có thể cần đổi mode/rules hoặc phân tích bổ sung.

### 11.2. Mức độ mạnh phụ thuộc ngôn ngữ và engine

Một engine có thể theo được call graph trong một ngôn ngữ nhưng không hỗ trợ cùng semantics ở ngôn ngữ khác. Ngay cả trong cùng ngôn ngữ, virtual dispatch, generic wrappers, dynamic import hoặc callback thường cần mô hình cụ thể. Không thể suy:

> “Semgrep có tùy chọn interfile” ⇒ “mọi rule trên mọi ngôn ngữ đều có interfile dataflow”.

Cần đo bằng chính fixture B/C/D, trên **đúng engine, license, CLI command và ruleset** đang dùng.

### 11.3. Không nhầm dataflow với call hierarchy đơn giản

Một scanner có thể nhận diện sink trong `helpers.py` và tìm caller ở `api.py` nhưng vẫn **không chứng minh taint từ source đi qua tham số**. Một call graph edge không đủ để suy giá trị dữ liệu hoặc điều kiện guard; taint propagation và sanitizer modeling là vấn đề riêng.

### 11.4. Biên giới service khác biên giới file

```text
Gateway HTTP header
  → Service A controller
  → message publish
  → Worker B consumer
  → SQL sink
```

Một Semgrep scan source của Service A không tự kiểm toàn bộ Worker B, đặc biệt khi khác repo/ngôn ngữ và có serialization. Dù cả hai được scan, kết nối qua message schema, routing, deployment config và runtime semantics có thể không được tool liên kết. Cần **threat-model review, CodeQL nếu phù hợp, integration/contract tests và DAST/API checks**.

## 12. Community/OSS Engine, Pro Engine và platform: tách mode khỏi cách sử dụng

Semgrep thay đổi tên sản phẩm và giới hạn tính năng qua các phiên bản. Khi đánh giá, cần lưu **định danh cụ thể của engine đang thực thi**, version, ngôn ngữ, mode, scan command và license, không dựa vào “đã cài Semgrep”.

### 12.1. Ma trận xác minh, không phải bảng cam kết tính năng

| Lớp sản phẩm/chế độ | Câu hỏi phải thử | Bằng chứng nên lưu |
|---|---|---|
| **CLI Community/OSS local** | Các rule local có chạy? Mode search/taint xử lý chính xác ca nào? | Version, command, configs, fixture results |
| **Engine nâng cao/Pro** | Có thực sự bật? Interprocedural/interfile hỗ trợ ngôn ngữ/rule nào? | Engine identification, license/feature settings, cross-file fixtures |
| **Platform-connected CI** | Scan code ở đâu? Ai giữ findings? Rule policies/suppressions/baseline hoạt động thế nào? | Run ID, CLI+server config, payload/data flow, result export |
| **Local full scan** | Files/rules có được cover toàn bộ scope đã khai? | Inventory/skip/parse diagnostics |
| **PR/diff-oriented scan** | Chỉ tìm mới/changed findings, hay vẫn đánh giá toàn bộ code? | Baseline/diff scope, full scan companion job |
| **Secrets/SCA/AI-related features** | Có được bật và trong plan nào? | Product documentation và run evidence riêng |

**Không đánh đồng** “Semgrep scan thành công” với “Pro engine đang chạy”; cũng không coi platform-connected `semgrep ci` như đồng nghĩa scan toàn repo hoặc enable mọi rule. Mọi thay đổi license, ruleset, environment hoặc command đều có thể làm đổi coverage.

### 12.2. Local `semgrep scan` và CI `semgrep ci`

Các CLI workflows thường có hai ý định:

- `semgrep scan`: chạy rules được chỉ định (ví dụ local `--config`) để kiểm source và sinh output/triage.
- `semgrep ci`: workflow tích hợp CI/platform, có thể dùng rules/policies và semantics của môi trường CI tùy cấu hình, auth và edition.

**Không kết luận** `semgrep ci` mặc định luôn quét khác `semgrep scan` theo một cách cố định. Hãy pin command, kiểm effective configuration, result scope và cách baseline/diff filtering đang được áp dụng. Những flags/khả năng cụ thể phải xem `semgrep --help` của version được dùng trước khi dùng trong production.

### 12.3. Phân tích chỉ “new findings” không phải “full assurance”

Ví dụ pipeline trên PR chỉ block **new high** findings; một lỗ hổng cũ ở một service không bị chặn nếu policy cho phép legacy baseline. Đó là chiến lược ưu tiên hữu ích, nhưng **không có nghĩa repository đã hết lỗ hổng**.

```text
PR gate: no new blocking findings
  != existing confirmed findings fixed
  != full code scanned at every PR
  != required cross-file flows verified
```

Để biết tình trạng tổng thể cần có full/scheduled scans, owner/waiver của legacy findings và dữ liệu coverage.

### 12.4. Kỹ thuật bật một tính năng không chứng minh nó có hiệu lực

Một config có thể chứa cờ tên “interfile”, “pro”, “deep” nhưng bị bỏ qua do version, license, language hoặc rule. Cách chứng minh tốt hơn:

1. Tool report nói engine/mode thực.
2. Fixture cross-file đáng lẽ tạo finding **thực sự được phát hiện**.
3. Một negative fixture safe không bị báo sai.
4. Report ghi files/rules/parse coverage và known limitations.

Không dựa duy nhất vào tên flags do người dùng tự đặt trong YAML.

## 13. Một mẫu ma trận năng lực theo ngôn ngữ và mode

Đánh giá team nên xuất bảng **với dấu “đã thử/không thử/không hỗ trợ/chưa rõ”**, không tự điền checkmark theo cảm giác.

| ID | File/language | Detection family | Mode mong muốn | Fixture độc lập | Kết quả |
|---|---|---|---|---|---|
| `CAP-01` | Java | SQL concat/JDBC | Structural search | Unsafe/safe query | Chưa chạy |
| `CAP-02` | Java | HTTP source→JDBC same method | Taint | Positive/negative | Chưa chạy |
| `CAP-03` | Java | Controller→Service→Repository | Interfile taint nếu khả dụng | Separate classes | Chưa chạy |
| `CAP-04` | TS/TSX | URL input→DOM sink | Search/taint | `innerHTML`/`textContent` | Chưa chạy |
| `CAP-05` | JS | Dynamic property assignment | Dataflow/value reasoning | `node[key]` | Chưa chạy |
| `CAP-06` | Python | Flask request→eval same function | Taint | Same-file | Chưa chạy |
| `CAP-07` | Python | FastAPI source through wrapper | Taint/framework | Different source API | Chưa chạy |
| `CAP-08` | YAML | Spring config anti-pattern | YAML structural | Key path variants | Chưa chạy |
| `CAP-09` | HTML/template | Unsafe raw HTML rendering | Context-aware if available | Escaped/unescaped | Chưa chạy |
| `CAP-10` | SQL embedded | Dynamic query construction | Java/Python rules | String fragments | Chưa chạy |
| `CAP-11` | Generated sources | Relevant output code | Search/taint | Generated path | Chưa chạy |
| `CAP-12` | DAST/API | Same-role object isolation | ZAP + custom tests | A/B ownership | Chưa chạy |

**Không dùng ma trận này làm bằng chứng đã scan.** Đây chỉ là **test plan**. Sau PoC, thêm `toolVersion`, `engine`, `ruleId`, `scanRun`, `expected`, `actual`, `coverageStatus` và reviewer.

### 13.1. Trạng thái có thể ghi theo từng case

```text
SUPPORTED_AND_VERIFIED:
  Positive vulnerable fixture detected; safe fixture treated correctly;
  parser, rule and scope confirmed.

PARTIALLY_VERIFIED:
  Direct flow detected but cross-function/cross-file not demonstrated.

NOT_SUPPORTED_IN_THIS_MODE:
  Tool/version/rule does not provide required behavior;
  documented or proven through negative capability test.

NOT_TESTED:
  No run/evidence for this case.

INCONCLUSIVE:
  Parse failed, scanner error, skip, unknown configuration
  or fixtures not valid.

FALSE_POSITIVE:
  Actual observed rule match is demonstrably not risky for its claim.

FALSE_NEGATIVE:
  Known vulnerable fixture within declared rule/scan scope not detected.
```

Một case `NOT_SUPPORTED_IN_THIS_MODE` không nhất thiết là lỗi của sản phẩm; đó là **gap cần thiết kế kiểm soát bù đắp** hoặc chọn công cụ/mode khác.

## 14. Thử rule bằng fixture có nhãn trước khi đặt CI gate

Việc viết một rule YAML không chứng minh rule sẽ match source thực. Hãy thử **cả trường hợp cần báo lẫn trường hợp không được báo** trong repository sandbox.

### 14.1. Thư mục ví dụ (chỉ mô tả, không tạo ngoài bài này)

```text
lab-semgrep/
  rules/
    python-eval.yml
  fixtures/
    eval-unsafe.py
    eval-safe.py
  expected/
    coverage-contract.yml
```

### 14.2. Rule local có mục tiêu rất hẹp

```yaml
rules:
  - id: lab.python.direct-flask-to-eval
    languages: [python]
    severity: ERROR
    message: "Untrusted Flask query value may reach eval."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($EXPR)
```

Rule này được dùng để kiểm ***liệu engine theo được dữ liệu từ API chính xác tới sink hay không***, không dùng làm policy “mọi Python injection đều đã được kiểm”.

### 14.3. Vulnerable fixture và safe fixture

```python
# fixtures/eval-unsafe.py — synthetic lab only
from flask import request

def unsafe():
    value = request.args.get("expr", "")
    return eval(value)
```

```python
# fixtures/eval-safe.py — safe for this specific untrusted-taint claim
def constant_math():
    return eval("2 + 2")

def display_as_text(value):
    return {"text": str(value)}
```

**Lưu ý:** Một coding standard có thể cấm mọi `eval` dù input constant. Khi đó một *structural policy rule* vẫn có thể báo `constant_math` hợp lệ; nhưng một rule **taint từ request** không nên gọi đó là cùng đường rủi ro. Test phải dựa trên **claim của rule** chứ không tự tuyên bố safe tổng quát.

### 14.4. Gọi CLI tại thư mục lab (lệnh minh họa)

```bash
# Chạy trong sandbox repo giả, Semgrep CLI và rules đã pin.
semgrep scan \
  --config ./rules/python-eval.yml \
  --json \
  --output ./artifacts/semgrep-local.json \
  ./fixtures
```

Các tham số `scan`, `--config`, `--json`, `--output` và cách chỉ path thường được dùng, nhưng phải **kiểm trên phiên bản Semgrep được tổ chức pin** trước khi gọi đây là script production. Ví dụ không chạy thật trong bài; không có file fixture/JSON được tạo bởi tài liệu.

### 14.5. Đọc kết quả đúng cách

```json
{
  "exampleOnly": true,
  "ruleId": "lab.python.direct-flask-to-eval",
  "expectedUnsafeFindings": 1,
  "expectedSafeFindings": 0,
  "observedUnsafeFindings": null,
  "observedSafeFindings": null,
  "validationStatus": "NOT_RUN"
}
```

Đây là **expected-result specification**, không phải format Semgrep JSON thực. Output thực phụ thuộc version, nên hãy parse những fields do producer cung cấp như rule/check ID, path, line/location, severity, diagnostics/errors, skipped items và engine context; đừng tự phát minh `observedUnsafeFindings=1` trước khi thực thi.

### 14.6. Tránh false PASS do exit code

- CLI kết thúc thành công có thể chỉ nghĩa scan chạy được, **không phải** mọi security check đã pass.
- Rule có thể bị skipped vì parser error, unsupported language hoặc ignore.
- Output có thể không chứa findings vì file không được quét.
- Các chế độ `--error`/CI policy có semantics tùy version và workflow.
- Nếu JSON file rỗng, parser lỗi hoặc artifact bị cũ, nên `SCAN_FAILED`/`INCONCLUSIVE` chứ không báo `0 findings`.
- Negative safe fixture không bị báo là tốt, nhưng phải đi cùng **positive fixture phát hiện được lỗi** để chứng minh rule hoạt động.

## 15. Phân tích riêng *false positives* và *false negatives*

### 15.1. False positive: match là đúng, kết luận lỗ hổng có thể sai

Ví dụ rule tìm mọi `eval(...)` có thể báo:

```python
def calculate_constant():
    return eval("1 + 1")
```

Rule pattern **match đúng cú pháp**. Nếu finding mô tả “untrusted input đến eval” thì bằng chứng **không có input untrusted** cần được xem xét. Một reviewer có thể triage là false positive **đối với giả thuyết taint**, hoặc vẫn ghi coding-standard violation nếu policy cấm toàn bộ eval.

**Không đánh `FALSE_POSITIVE` chỉ vì không có exploit ngay lập tức**; có thể thiếu đường mà reviewer chưa xem.

### 15.2. False negative: rule không thấy path mà mình cần bao phủ

Ví dụ taint rule source `request.args.get` không match `req.query_params.get` trong FastAPI. Nguyên nhân là **source model/taint propagation gap**, không phải parser “không hỗ trợ Python”.

### 15.3. Các nguyên nhân cần phân loại khi rule không tìm thấy

| Nguyên nhân | Dấu hiệu | Hành động |
|---|---|---|
| File excluded | Không có path trong scanned set | Sửa scan root/ignore |
| Parser failed | Lỗi parse hoặc unsupported syntax | Nâng parser/version hoặc fallback |
| Rule not applicable | `languages` không trùng / rule disabled | Chọn rule/đúng language |
| Pattern too narrow | Wrapper/alias/API đổi | Mở rộng pattern có test |
| Source not modeled | Framework input API khác | Thêm source patterns |
| Sink not modeled | Custom wrapper/ORM method | Thêm sink models |
| Propagation gap | Same-file pass, cross-file fail | Xác minh engine/interfile, thêm kiểm bổ trợ |
| Sanitizer modeled incorrectly | Flow bị coi sạch dù sanitizer sai context | Sửa sanitizer/negative tests |
| Constant/branch reasoning | Tool không giải hết feasibility hoặc paths | Manual review / targeted tests |
| Baseline filters | Finding cũ bị ẩn trong PR view | Xem full/raw results và policy |
| Suppression | `nosemgrep` hoặc platform dismissal | Audit scope/expiry |
| Report ingestion | Upload/SARIF parsing fail | Chẩn đoán data lineage; không auto fixed |

### 15.4. Một cảnh báo có thể “biến mất” mà code không đổi

```text
R1:
  rule SQL_INJECTION enabled
  OrderService.java included
  finding at JDBC sink

R2:
  rule disabled or file ignored
  finding count = 0

Wrong:
  "SQL injection fixed."

Correct:
  "Detection coverage decreased; remediation not demonstrated."
```

Kết luận fix phải có **code change xử lý root cause, regression tests và comparable coverage**, không chỉ khác số alerts.

### 15.5. Phân biệt những nhãn thông tin

- **FP của observation:** Rule báo path đã chứng minh không vi phạm trong context.
- **Accepted risk:** Lỗ hổng có thật nhưng được chấp nhận tạm theo thẩm quyền.
- **Suppression:** Tool/UI ẩn alert; rủi ro có thể vẫn tồn tại.
- **Not observed:** Scan mới không thấy; còn phụ thuộc coverage.
- **Verified fix:** Code/runtime đã thay security behavior và test phù hợp PASS.
- **Coverage gap:** File, rule, parser hoặc dataflow không được kiểm đủ.

Không dùng một nhãn `ignored` để thay cho toàn bộ khác biệt này.

## 16. Tính khả thi của đường dữ liệu: match không đồng nghĩa reachable

Ngay cả khi dataflow analyzer tìm đường giữa source và sink, kết quả có thể phụ thuộc:

- Điều kiện `if/else` không thể xảy ra trong cùng trạng thái.
- Feature flag, build profile, environment-dependent guard.
- Nullability/exception flows và short-circuit logic.
- Type dispatch, overloads, generics, reflection.
- Server validation ở layer khác mà tool chưa mô hình.
- Sanitizer có tác dụng thật hay chỉ thay chuỗi không đủ.
- Đường gọi không còn được route đăng ký hoặc module đã ngừng dùng.

### 16.1. Một ví dụ infeasible branch

```java
String userInput = request.getParameter("value");
boolean useUnsafePath = false; // giả định compile-time fixed flag

if (useUnsafePath) {
    runtimeDangerousSink(userInput);
}
```

Một rule tìm source→sink có thể báo tùy phân tích; nhưng reviewer cần xem flag thực tế có compile-time constant hay runtime override. Ngược lại, đừng đánh false positive khi `useUnsafePath` có thể bật bởi config trong production.

### 16.2. Sanitizer phải đúng context

- Escape HTML text không tự an toàn cho HTML attribute, JavaScript string hoặc URL.
- Encode URL không chứng minh URL được phép fetch qua SSRF boundary.
- SQL string escaping bằng helper tự chế không tương đương parameter binding.
- Path normalization không tự chặn symlink/TOCTOU.
- Một `@Valid` annotation không tự bảo đảm object-level authorization.

Semgrep chỉ nên coi một sanitizer là tin cậy khi **ngữ nghĩa bảo vệ được review**, không vì hàm tên `sanitize`.

## 17. Lỗi parser, skipped files và generated code

### 17.1. Không áp logic “đã đọc file” cho mọi input

Semgrep có thể bỏ qua file vì:

- Vị trí scan root/path filtering.
- `.semgrepignore` hoặc ignore rules.
- File size, encoding, permissions hoặc generated/vendor exclusions.
- Không khớp extension/language discovery.
- Unparseable syntax/grammar version.
- Tool-level errors, timeouts hoặc resource limits.
- Rule `paths.include`/`paths.exclude` thu hẹp phạm vi.
- Baseline/changed-files logic ở CI.

**Mỗi lý do ảnh hưởng coverage khác nhau.** Trong repo lớn, bỏ qua vendor dependencies có thể hợp lý, nhưng bỏ qua source module tự phát triển chứa security sink là rủi ro.

### 17.2. Khi generated code lại là nơi thực thi thực tế

Một số ứng dụng dùng Lombok, MapStruct, GraphQL code generation, OpenAPI client/server, proto gRPC hoặc frontend bundles. Cần quyết định:

1. Source template/generator có được scan?
2. Generated output có được scan ở dạng parser xử lý?
3. Nếu generated code không có trong repo checkout, scan trước hay sau build?
4. Nếu generated code được excluded để giảm noise, security-critical logic nằm ở đâu?
5. Khi generator cập nhật, test/rule có kiểm output tương ứng?
6. Nếu JS runtime bundle khác source, DAST có kiểm đúng deployed bundle không?

**Không tự động bật scan mọi generated/vendor file** làm dashboard đầy noise; cần inventory, ownership, codepath và controls thay thế.

### 17.3. Lý do bỏ qua cần có chủ sở hữu

Báo cáo file excluded nên chứa `reason`, `owner`, `approval` và điều kiện review nếu ảnh hưởng security-critical path. Một ignore pattern quá rộng như `**/security/**` hoặc `src/**` có thể vô tình loại mã cốt lõi; thay đổi ignore file cần code review như thay rule.

## 18. Coverage theo rule và loại lỗ hổng

Một bộ rule “OWASP Top 10” không tự đồng nghĩa đã kiểm đầy đủ mọi CWE trong mỗi hạng mục. **OWASP Top 10 là taxonomy nhóm rủi ro**, không phải hợp đồng rằng pattern matching sẽ chứng minh ứng dụng không có lỗi trong nhóm đó.

| Risk category | Semgrep có thể trợ giúp | Điều cần bổ sung |
|---|---|---|
| SQL/command injection | Unsafe API, taint source→sink | DB driver/parameter binding, runtime behavior, CodeQL nếu cần |
| XSS | DOM/templating sinks, unsafe raw rendering | Context-specific escaping, browser execution, CSP |
| SSRF | URL from untrusted source→HTTP client | DNS/redirect/egress/allowlist tests |
| Path traversal | Path composition/file I/O sinks | Canonicalization, symlink/TOCTOU, storage API tests |
| Authorization/BOLA | Missing/weak guard patterns khi mô hình được | Principal/owner/tenant policy, API A/B tests |
| Authentication/session | Config/weak API use | Runtime cookie/CSRF/login flows |
| Secrets | Secret-like constants/patterns nếu feature/rules phù hợp | Provenance, rotation, approved secrets tool |
| Vulnerable dependencies | Manifest usage/known packages nếu SCA được triển khai | SBOM, advisories, reachability/vendor fixes |
| IaC misconfiguration | Config keys/rules theo DSL | Effective deployment config, cloud posture review |
| Cryptography misuse | Hardcoded IV/weak algorithm API | Threat model, correct protocol/keys |
| Business logic | Một số risky APIs/guards | Domain-specific integration/manual tests |

Semgrep hữu ích cho **code-level candidate findings**. Nhưng các rủi ro phụ thuộc trạng thái/tenant/workflow khó được chứng minh đầy đủ chỉ bằng một pattern/rule pack. Khi chọn CodeQL, ZAP, manual testing cần so sánh cụ thể loại vấn đề và nguồn evidence.

## 19. CI/CD: đo “scan completion” khác “coverage completeness”

Một job Semgrep có thể trả exit code thành công khi **không có alert vi phạm gate**, nhưng vẫn có file bị skip, rule bị tắt hoặc warnings. Pipeline nên có **hai chiều đánh giá**:

```text
Scanner execution:
  invocation completed, output parsed, tool/version recorded

Coverage completeness:
  required files/languages/rules/modes included,
  expected parser success, no critical skips,
  positive control detection capability verified
```

Nếu một chiều fail, không báo `SAST_PASS` đầy đủ.

### 19.1. CI outcome matrix

| Execution | Required coverage | Security findings | Verdict |
|---|---|---|---|
| PASS | COMPLETE | Không có blocking finding | `PASS_WITH_DECLARED_SCOPE` |
| PASS | COMPLETE | Blocking finding được xác minh | `FAIL_SECURITY` |
| PASS | INCOMPLETE | 0 alerts | `INCONCLUSIVE_COVERAGE` |
| FAIL | UNKNOWN | Không có JSON hợp lệ | `SCAN_FAILED` |
| PASS | COMPLETE | Có exception còn hiệu lực | `PASS_WITH_APPROVED_EXCEPTIONS` (risk vẫn tồn tại) |
| PASS | NOT_APPLICABLE | Không có source target phù hợp | `NOT_APPLICABLE`, không phải “secure” |
| PASS | COMPLETE | Rule upgrade tạo kết quả mơ hồ | `REVIEW_REQUIRED` |

`PASS_WITH_DECLARED_SCOPE` không bảo đảm ứng dụng không có lỗ hổng; nó nói **gate của phạm vi đã kiểm** đạt.

### 19.2. Không giấu lỗi parser bằng suppression

Semgrep suppression comment như `nosemgrep` hoặc platform dismissal ảnh hưởng **alert visibility**. Nó không khôi phục file parse lỗi hoặc phát hiện đường chưa được mô hình. Khai báo ngoại lệ có owner/expiry không biến một lỗ hổng thành verified fix.

### 19.3. Chạy PR và full-scope scan bổ sung nhau

Tùy CI policy:

- PR scan ưu tiên feedback nhanh trên thay đổi.
- Scheduled full scan phát hiện findings cũ/rule pack mới trên phạm vi rộng.
- Release candidate scan kiểm đúng artifact/source revision, không chỉ changed files.
- Rule/version upgrade phải kiểm fixture/FP/FN và compare changes.
- Khi một path được rename, stable logical finding ID ngăn “closed” nhầm do line number đổi.

## 20. Một hợp đồng coverage có thể đọc bằng máy

Nếu tổ chức muốn bảo đảm một bộ đường rủi ro được kiểm, có thể mô tả **expected coverage** bên ngoài tool engine:

```yaml
coverageContract:
  service: orders-api
  sourceRevision: abc1234
  scanner:
    product: Semgrep
    expectedVersion: pinned-by-ci
    engineMode: explicitly-recorded
    ruleSet: rules-v3

  requiredLanguages:
    - java
    - typescript
    - yaml

  requiredSourceRoots:
    - src/main/java
    - web/src
    - config

  requiredRuleFamilies:
    - java-sql-injection
    - java-unsafe-command-execution
    - typescript-dom-xss
    - spring-security-config

  requiredPaths:
    - "Controller request → Service → JDBC sink"
    - "Browser query data → DOM sink"

  requiredFixtureChecks:
    - cap-java-sqli-direct
    - cap-java-sqli-cross-file
    - cap-ts-dom-xss
    - cap-spring-security-configuration

  thresholds:
    criticalSourceSkips: 0
    criticalParserErrors: 0

  evidence:
    actualScanRunId: to-be-filled-from-ci
    scopeReadback: required
    ruleExecutionReadback: required
    fixtureResultReadback: required
```

Đây là **schema tự thiết kế**, không phải Semgrep YAML configuration. Những trường `requiredPaths` là yêu cầu threat model; nếu engine không đáp ứng `java-sqli-cross-file`, gate phải ghi coverage gap hoặc thêm CodeQL/manual tests được phê duyệt.

### 20.1. Không tin contract do PR author tự khai

Để tránh một PR đổi `criticalSourceSkips: 999` hoặc xóa `requiredRuleFamilies` rồi gate xanh, giữ baseline của coverage contract ở policy repository được bảo vệ, có code-owner review và kiểm thực sự từ scan logs/results. Tool invocation cũng phải được pin bởi CI trusted workflow.

### 20.2. Liên kết contract với actual evidence

```text
For each required item:
  expectedLanguage
  expectedFileGroup
  expectedRules
  expectedAnalyzerMode
  positiveFixtureExpectedDetection
  actualScanRunEvidence
  verdict: PASS / FAIL / INCONCLUSIVE / NOT_APPLICABLE
```

Thay vì chỉ so tổng số files, cần biết **những file/đường nào** đã nằm trong phạm vi; bỏ 100 file test có thể ít quan trọng hơn bỏ một authorization service.

## 21. Có thể tin bao nhiêu vào số lượng file/rule?

Ví dụ:

```text
Total repository files: 12,400
Semgrep output: "scanned 9,000 files"
Rules executed: 120
Alerts: 0
```

Chưa thể kết luận 9.000/12.400 ≈ 73% là **security coverage** vì:

- 3.400 file có thể là assets, node_modules, generated code, docs hoặc critical source.
- 120 rules có thể áp cùng một ngôn ngữ và không áp source chính.
- Parser errors trong một số file security-critical làm biến mất findings.
- Một rule pattern hẹp có thể không match wrapper/path khác.
- Mode CE và Pro có khả năng follow dataflow khác nhau.
- Full scan vs diff scan có scope khác nhau.
- Một route runtime có thể được tạo từ config ngoài source.

Cần báo thêm **coverage theo risk path**, không chỉ count:

| Layer | Ví dụ metric | Bất cập |
|---|---|---|
| Files | Required files scanned / total required files | Chỉ là discovery |
| Parser | Required files parsed without critical errors | Không chứng minh semantic |
| Rules | Required rule IDs enabled and executed | Có thể rule quá hẹp |
| Fixtures | Known unsafe/safe cases behave as expected | Chỉ kiểm những cases có trong corpus |
| Dataflow | Same-file/cross-file paths detected where required | Cần engine compatibility và model |
| Runtime | DAST/API tests hit expected route/identity | SAST không tự bảo đảm runtime |

### 21.1. Quality gate cần chọn tiêu chí theo rủi ro

Với một service payment có path `HTTP → repository.query`, rule cross-file fixture có thể bắt buộc. Với một static utility library không có HTTP entrypoint, kiểm này có thể `NOT_APPLICABLE`. **Không bắt buộc mọi bài kiểm cho mọi repo**, nhưng quyết định applicability phải được ghi và review.

## 22. Khi nào cần bổ sung CodeQL, ZAP hoặc kỹ thuật khác?

Semgrep hữu ích khi muốn nhận diện API/cấu trúc đáng ngờ, viết rule riêng và dùng taint analysis theo phạm vi engine/mode thực. Nhưng **không scanner nào tự chứng minh toàn ứng dụng an toàn**. Chọn công cụ bổ trợ theo *câu hỏi chưa được trả lời*, không dựa vào tên vendor.

### 22.1. CodeQL như một lớp SAST bổ sung

**CodeQL** có hệ thống query, extracted database và các mô hình dataflow/taint phù hợp ngôn ngữ/query đã cấu hình. Nó có thể tăng khả năng review những đường semantic mà rule Semgrep hiện tại chưa xử lý. Nhưng CodeQL cũng phụ thuộc build/extraction, source/sink models, query coverage và phiên bản. **Không khẳng định CodeQL luôn hiểu mọi đường liên tệp hoặc reflection**.

| Risk path | Semgrep | CodeQL | Kiểm chứng ngoài scanner |
|---|---|---|---|
| Java request→SQL trong cùng method | Search/taint nếu rule phù hợp | Java SQLi/dataflow query | Test parameter binding và DB behavior |
| Java Controller→Service→Repository | Kiểm fixture interfile trên engine thực | Cross-method/dataflow query phù hợp | Review source→sink và integration test |
| TypeScript URL→DOM sink | Structural/taint nếu hỗ trợ | JS/TS dataflow query | Browser DOM regression |
| Spring role vs object owner | Misconfig/policy patterns | Custom query có thể bổ trợ | API A/B same-role ownership |
| Generated code | Chỉ files thực được include | Extracted source qua build đúng | Build artifact provenance |
| Custom wrappers | Custom rules/models | Custom libraries/queries/models | Positive/negative fixtures |

Hai tools phát hiện cùng source→sink chưa chắc là **hai vulnerabilities**. Giữ từng observation và deduplicate theo **logical finding/root cause**, rồi xác minh theo test.

### 22.2. OWASP ZAP bổ trợ ở runtime

**ZAP** quan sát HTTP/API/browser behavior của **ứng dụng đang chạy**, có thể kiểm:

- Headers, cookies, redirects, error pages tại final ingress.
- Một số input-validation weaknesses khi request tới đúng endpoint.
- Session/login/CSRF behavior khi Context/auth được cấu hình.
- API discovery/active scan theo phạm vi đã cấp phép.

Nhưng ZAP không tự hiểu rằng user A không được đọc private object của B. Cần **test credentials A/B, cùng role/tenant, fixture owner và expected policy**. Nếu ZAP chỉ vào `/login` rồi trả 0 alerts, đó là **coverage gap**, không phải bằng chứng sửa authorization.

### 22.3. Chọn loại evidence theo câu hỏi

| Câu hỏi | Nguồn kiểm tốt |
|---|---|
| Source có gọi API nguy hiểm? | Semgrep structural rule + review |
| Untrusted data tới sink qua helper? | Semgrep taint/CodeQL + cross-file fixtures |
| Wrapper nội bộ có được hiểu? | Fixture và source-to-sink review |
| Bản sửa SQL còn nối input vào query? | Code diff + DB integration test |
| User A đọc được object của user B? | Authenticated API/DAST test A/B |
| DOM input trở thành HTML element? | Browser Playwright regression |
| Header cookie có trên response cuối? | ZAP/browser qua ingress |
| Scanner 0 alerts do rule/file không chạy? | Scan diagnostics, coverage manifest |

**Kết luận về SAST/DAST phải giới hạn đúng evidence từng công cụ**, không ép một công cụ làm mọi việc.

## 23. Case study: Spring Boot + TypeScript trong một CI

### 23.1. Cấu trúc hệ thống giả lập

```text
orders-service/
  src/main/java/.../OrderController.java
  src/main/java/.../OrderService.java
  src/main/java/.../OrderRepository.java
web/
  src/pages/Search.tsx
  src/utils/render.ts
config/
  application.yml
  ingress.yml
generated/
  openapi-client.ts
```

Những câu hỏi bảo mật bắt buộc:

1. Java input HTTP tới JDBC query có dùng bind parameters?
2. Flow Controller→Service→Repository nằm trong năng lực phân tích nào?
3. TypeScript query input tới DOM sink có thể tạo HTML node không?
4. Controller method security có áp đúng object/tenant authorization?
5. Header/cookie policy trên ingress đã deploy có đúng không?

### 23.2. Bảng kế hoạch

| Kịch bản | Semgrep coverage cần chứng minh | Bổ trợ | Trạng thái trước khi thử |
|---|---|---|---|
| SQLi direct Java | Java parser + rule source/sink + fixture | JDBC unit/integration | NOT_TESTED |
| SQLi cross-file | Same source/sink qua class khác | CodeQL + manual trace | NOT_TESTED |
| DOM XSS TSX | TSX parser + DOM sink rule | Browser render test | NOT_TESTED |
| Object policy BOLA | Code/config rules nếu có | A/B API tests | NOT_TESTED |
| Ingress headers | YAML/config rule | ZAP final response | NOT_TESTED |
| Generated clients | Include/exclude và code ownership | Build/test coverage | NOT_TESTED |

Nếu CI chỉ chạy rule Java, báo `Java checks evaluated`, không ghi `TSX XSS verified` hay `BOLA safe`.

### 23.3. So sánh trước/sau khi nâng scanner

Một engine/rule upgrade có thể:

- Phát hiện một path trước đây bỏ sót.
- Tạo false positive vì pattern rộng hơn.
- Thay fingerprint/line của finding mà không sửa code.
- Ngừng match vì parser thay đổi, rule disabled hoặc ignore.
- Thay định dạng report/import dẫn đến dashboard thiếu alerts.

Chạy **cùng corpus có nhãn** trước/sau và đối chiếu effective configuration. “Số alerts ít hơn” không tự nghĩa rủi ro giảm.

## 24. Mẫu báo cáo năng lực theo run

Một báo cáo tốt nói **đã kiểm gì, còn thiếu gì, lý do và người chịu trách nhiệm**.

```yaml
assessment:
  service: orders-api
  commit: abc1234
  scanRunId: semgrep-427
  tool: Semgrep
  toolVersion: pinned-version-from-ci
  engine: record-effective-mode-from-run
  rulePack: sast-v3
  scanType: full-declared-source-scope

requiredCoverage:
  languages: [java, typescript, yaml]
  roots:
    - src/main/java
    - web/src
    - config
  criticalParserErrors: 0
  criticalFileSkips: 0
  rulesEnabled: verified-by-ci

fixtures:
  javaDirectSqlTaint:
    expected: DETECT
    observed: DETECT
  javaControllerToRepository:
    expected: DETECT
    observed: NOT_DETECTED
    verdict: COVERAGE_GAP
  tsDomUnsafeSink:
    expected: DETECT
    observed: DETECT
  tsSafeTextContent:
    expected: NO_DETECT
    observed: NO_DETECT

observations:
  rawAlerts: 3
  confirmedLogicalFindings: 1
  reviewedFalsePositives: 1

gate:
  execution: COMPLETED
  coverage: INCOMPLETE
  verdict: INCONCLUSIVE_COVERAGE
  action: "Add cross-file analysis or approved compensating tests"
```

**Mọi số liệu là ví dụ, không phải kết quả quét thật.** Những fields `criticalFileSkips`, `engine`, `rulesEnabled` phải được kiểm từ tool logs, scan config và artifacts đáng tin. Không để người tạo PR tự ghi `COVERAGE_COMPLETE` trong YAML rồi bypass gate.

### 24.1. “Không có parse error” vẫn có thể thiếu semantic capability

```text
Java source parsing: PASS
Framework source model: UNKNOWN
Cross-file propagation: FAILED on required fixture
SQLi risk-path verification: INCONCLUSIVE
```

Parser hiểu cú pháp không chứng minh tool hiểu dataflow của `@RequestParam` qua controller và repository.

### 24.2. Stable finding identity

Khi code được di chuyển, line number hoặc native fingerprint có thể đổi; không tự kết luận “finding fixed”. Lưu logical issue theo service, function, source/sink, asset và root cause; khi mapping mơ hồ phải review. Hai alerts Semgrep/CodeQL có thể chỉ cùng risk path nhưng vẫn giữ hai raw observations.

## 25. Quality gate mẫu: scanner chạy thành công chưa đủ

Pseudocode sau là **logic tổ chức minh họa**, không phải API Semgrep hoặc cấu hình CI chạy trực tiếp.

```javascript
function evaluateSastGate(state) {
  if (!state.scanCompleted ||
      !state.reportParsed ||
      state.scannerErrors > 0) {
    return "SCAN_FAILED";
  }

  if (!state.commitMatchesExpected) {
    return "WRONG_SOURCE";
  }

  if (!state.requiredLanguagesCovered ||
      !state.criticalSourceFilesIncluded ||
      !state.requiredRulesEnabled ||
      state.criticalParserErrors > 0 ||
      state.criticalSkippedFiles > 0) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (!state.requiredCapabilityFixturesPassed) {
    return "INCONCLUSIVE_COVERAGE";
  }

  if (state.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }

  if (state.activeRiskExceptions > 0) {
    return state.allExceptionsApprovedAndValid
      ? "PASS_WITH_APPROVED_EXCEPTIONS"
      : "FAIL_POLICY";
  }

  return "PASS_WITH_DECLARED_SCOPE";
}
```

### 25.1. Các giả định không được giấu

- `requiredCapabilityFixturesPassed` phải dựa trên fixture đúng ngôn ngữ, mode, rule và source–sink.
- Parse error ở docs không giống parse error trong auth controller; phân loại critical scope bằng policy.
- `confirmedBlockingFindings` khác raw count; cần triage và evidence.
- Suppression `nosemgrep` không tự chứng minh approved exception.
- Nếu CodeQL, ZAP hoặc manual review là bắt buộc cho một risk path, cần **gate tổng hợp** ngoài Semgrep.
- PASS chỉ trong **phạm vi đã khai báo**, không bảo đảm mọi lỗ hổng của hệ thống đều không tồn tại.

## 26. Quy trình áp dụng vào CI/CD

```mermaid
flowchart TD
    A["PR / release candidate"] --> B["Inventory languages, source roots and risk paths"]
    B --> C["Pin Semgrep version, engine, rules"]
    C --> D["Run scan and retain diagnostics"]
    D --> E["Validate file/parser/rule coverage"]
    E --> F["Verify capability fixtures"]
    F --> G["Map raw results to logical findings"]
    G --> H["Triage false positive / accepted risk / open finding"]
    H --> I{"All mandatory coverage complete?"}
    I -->|"No"| J["INCONCLUSIVE_COVERAGE\nadd test/tool or fix scan"]
    I -->|"Yes"| K{"Blocking finding?"}
    K -->|"Yes"| L["FAIL_SECURITY"]
    K -->|"No"| M["PASS within declared scope"]
    J --> N["Evidence and CI decision"]
    L --> N
    M --> N
```

### 26.1. Checklist thực thi một run

1. Checkout đúng commit/branch và lưu source revision.
2. Dùng Semgrep CLI image/version, engine mode và rule pack đã được duyệt.
3. Ghi chính xác command và policy: full scan hay PR/diff scan.
4. Xem file discovery, `.semgrepignore`, rule-specific includes/excludes.
5. Kiểm errors, warnings, parser failures, resource timeouts.
6. Xác minh rule applicability theo languages và source roots.
7. Chạy positive/negative fixtures cho risk paths quan trọng.
8. Triage raw alerts thành logical findings; lưu source/sink evidence.
9. Ghi từng false positive/accepted risk/suppression với owner và review.
10. Bổ sung CodeQL/manual/API/DAST tests khi capability bắt buộc còn thiếu.
11. Đưa trạng thái `INCONCLUSIVE` ra dashboard/CI nếu chưa kiểm đủ.
12. Bảo vệ raw reports, SARIF và source data theo access/retention policy.

### 26.2. Metadata nên thu thập

```text
Scanner:
  tool version, edition/engine identification
  command and effective config
  rule ids, rule-pack version and languages
  scanned/skipped files and skip reasons
  parser diagnostics by source language
  suppression events and raw findings

CI:
  repository and commit
  branch trust level / runner type
  fixture test results and coverage contract
  raw artifact reference and retention
  logical findings, reviewer and verdict
```

Với metadata tool không cung cấp được, ghi `NOT_REPORTED`, không suy hoặc tự bịa số “files analyzed”.

## 27. Những tình huống kết luận sai và cách sửa

### Tình huống A — Java parse thành công nhưng SQLi interfile không báo

Lỗi còn ở Controller→Service→Repository, nhưng rule chỉ bắt direct call. **Hành động:** xem source/sink models, engine/mode, cross-file fixture và exclusions; bổ sung CodeQL/manual trace. Kết luận `COVERAGE_GAP`, không `FIXED`.

### Tình huống B — Python rule tìm Flask source, project dùng FastAPI

`request.args.get(...)` không match `req.query_params.get(...)`. **Hành động:** cập nhật source rules và fixtures, không tuyên bố “Python parser không hỗ trợ”.

### Tình huống C — TypeScript dùng `node[key]`

Rule `node.innerHTML` không thấy dynamic property. **Hành động:** xem value/source analysis và browser behavior, đặc biệt khi `key` có thể là `innerHTML`.

### Tình huống D — `eval("2+2")` bị cảnh báo

Một structural policy cấm mọi `eval` có thể match đúng. Một finding claim “user-tainted input” có thể sai. **Hành động:** xác định claim của rule và kiểm source evidence trước khi đánh false positive.

### Tình huống E — ZAP 0 alerts vì login thất bại

DAST chỉ chạm `/login`. **Hành động:** xác minh ZAP Context/user session/route, positive controls, không dùng 0 alerts phủ định SAST finding.

### Tình huống F — CodeQL báo SQLi nhưng Semgrep không báo

**Hành động:** review CodeQL trace, xác minh root cause và Semgrep coverage; không dismiss tool khác vì hai engine bất đồng.

### Tình huống G — Semgrep alerts giảm sau thêm `.semgrepignore`

**Hành động:** compare file/scan scope, khôi phục security-critical paths và triage exceptions. Alert count giảm không phải remediation.

### Tình huống H — Pro Engine bật nhưng reflective path vẫn không match

**Hành động:** fixture theo ngôn ngữ/framework, xem giới hạn dynamic dispatch/reflective call; không suy “Pro = mọi interfile flow”.

### Tình huống I — CI chỉ báo 2 new findings thay vì 10 raw alerts

**Hành động:** tách PR new-only gating và full-scope findings, không gọi 8 alerts còn lại “fixed”.

### Tình huống J — Semgrep và CodeQL cùng báo một sink

**Hành động:** map về logical finding, giữ hai scan observations và gán owner/remediation cho root cause, không tự nhân đôi số lỗ hổng.

### Tình huống K — Code đã dùng prepared statements nhưng pattern vẫn báo

**Hành động:** review query semantics, integration tests, sanitizer/parameter binding; có thể false positive của rule hiện tại, không tắt toàn bộ SQLi detection.

### Tình huống L — Rule upgrade tạo 20 alerts mới khi code không đổi

**Hành động:** phân biệt mới phát hiện với mới đưa vào code, compare versions và fixture TP/FP/FN, không quy trách nhiệm sai cho PR.

## 28. Bài tập thực hành

### Bài 1 — Phân biệt hỗ trợ cú pháp và detection

Semgrep parse 200 file Java, 50 file TypeScript. Ruleset chỉ có 5 rule Java. Có thể báo TS SAST coverage đầy đủ chưa?

**Định hướng:** Không. Cần rule applicability và capability tests cho TS.

### Bài 2 — Search vs taint

Rule `pattern: eval(...)` báo cả constant và request input. Viết lại claim chính xác của structural rule và đề xuất source–sink rule.

### Bài 3 — Flask/FastAPI

Rule source cho Flask không match FastAPI. Đây là thiếu parser hay framework source model? Cần kiểm dữ liệu nào?

### Bài 4 — Liên hàm/liên tệp

A/B same-function fixture match, C/D cross-function/cross-file không match. Điền `PARTIALLY_VERIFIED` và thiết kế bổ sung.

### Bài 5 — Dynamic JavaScript

`node[key] = value` có thể tương đương `node.innerHTML`. Vì sao literal structural pattern bỏ sót? Chọn test khác.

### Bài 6 — Spring Security/BOLA

Controller có `hasRole('VIEWER')` nhưng user A đọc private object B. Tại sao static role check không đủ? Thiết kế A/B same-role same-tenant tests.

### Bài 7 — Template generic

Generic scan trên template không thấy XSS trong JS-string context. Giải thích vì sao regex không thể tự chứng minh context-aware escaping.

### Bài 8 — Parser fail

`SecurityConfig.java` parse lỗi, job exit 0 và 0 alerts. Kết luận nào đúng? Cách sửa?

### Bài 9 — Suppression

Developer thêm `nosemgrep` và exclude `src/security/**`. Phân biệt suppression, coverage change và remediation.

### Bài 10 — Engine/mode khác nhau

Hai runs cùng ruleset nhưng khác engine; interfile fixture chỉ match một. Cần metadata gì để so công bằng?

### Bài 11 — PR baseline

Local full scan có 10 findings, CI PR chỉ báo 2 new findings. Tám findings cũ đã được sửa chưa?

### Bài 12 — Coverage contract

Viết ma trận Java direct SQLi, Java cross-file SQLi và TS DOM XSS với safe/unsafe fixtures, expected verdict và owner.

### Bài 13 — ZAP chỉ thấy login

ZAP 0 alerts do mất auth; Semgrep cũng không phát hiện BOLA. Kết luận có thể nói gì? Cần API tests thế nào?

### Bài 14 — Dedup

CodeQL và Semgrep cùng chỉ JDBC sink. Tạo một logical finding nhưng giữ hai observations có rule IDs/version.

### Bài 15 — Nâng rule pack

Code không đổi, alerts tăng từ 5 lên 20. Tách newly detected, newly introduced, false positive và scope changes.

### Bài 16 — Gate thực hành

Viết pseudocode trả `INCONCLUSIVE_COVERAGE` khi parser skip critical source, dù finding count bằng 0. Thêm điều kiện positive fixture detect.

### Bài 17 — Báo cáo hai cách

Viết một kết luận sai (“0 Semgrep alerts = ứng dụng an toàn”) và kết luận đúng có scope/version/rules/mode/limitations.

### Bài 18 — Kế hoạch nhiều công cụ

Với Spring + React, đề xuất Semgrep, CodeQL, ZAP/Playwright cho SQLi, DOM XSS, BOLA và runtime headers. Ghi nhiệm vụ/tồn đọng của mỗi tool.

## 29. Checklist đánh giá giới hạn Semgrep

- [ ] Đã xác định ngôn ngữ, framework và source roots thực của repository.
- [ ] Scanner CLI/version, edition/engine và effective mode được ghi.
- [ ] Có danh sách ruleset/rule IDs và ngôn ngữ mà chúng áp dụng.
- [ ] Không suy parsing support đồng nghĩa đủ rule/framework/dataflow.
- [ ] Đã kiểm `.semgrepignore`, path includes/excludes và skipped files.
- [ ] Parser errors ở critical files không bị che bởi exit code thành công.
- [ ] Structural search, taint, generic và regex được phân biệt.
- [ ] Generic/regex không được báo là semantic AST/dataflow analysis.
- [ ] Taint sources/sinks/sanitizers khớp framework/API thực.
- [ ] Có fixture direct source–sink và same-function propagation.
- [ ] Có fixture cross-function/interfile khi rủi ro yêu cầu.
- [ ] Positive unsafe fixture tạo observation như expected.
- [ ] Negative safe fixture không bị báo sai claim của rule.
- [ ] Không suy engine Pro tự hiểu mọi dynamic dispatch/reflection.
- [ ] Java/Spring controller–service–repository paths có coverage plan.
- [ ] TS/JSX/DOM sinks và browser contexts có tests phù hợp.
- [ ] Python framework sources đúng Flask/FastAPI/Django use case.
- [ ] Template, SQL nhúng, YAML/IaC, generated/vendor code được xem xét.
- [ ] Source code parsing và runtime authorization được tách biệt.
- [ ] Full-scope scan và PR/diff scan khác nhau được ghi rõ.
- [ ] Rule/engine upgrade chạy corpus regression trước khi thay gate.
- [ ] Raw alerts, logical findings, accepted risk và suppressions được tách.
- [ ] False positive có lý do, reviewer và evidence.
- [ ] False negative/capability gap có owner và kiểm soát bù đắp.
- [ ] Không coi `nosemgrep`/rule disable/file exclude là verified fix.
- [ ] Finding IDs không bị nhầm khi line/rule identifiers thay đổi.
- [ ] CI gate fail/inconclusive khi required parser/rule/mode thiếu.
- [ ] CodeQL được dùng theo risk path khi cần semantic evidence bổ sung.
- [ ] ZAP/API/browser tests được dùng cho deployed behavior/role/tenant.
- [ ] Không lưu source/secrets/tokens trong reports ngoài policy.
- [ ] Mỗi scan có evidence commit/version/scope và known limitations.
- [ ] Không gọi “0 alerts” là “ứng dụng không còn lỗ hổng”.

**Kết luận:** Câu hỏi quan trọng khi sử dụng Semgrep không chỉ là **“công cụ có hỗ trợ Java, TypeScript hay Python không?”**, mà là **“trong ngôn ngữ, rule và chế độ đang chạy, công cụ chứng minh được risk path nào và bỏ sót risk path nào?”**. Search rules tìm cấu trúc; taint rules cần source–sink và propagation models; generic/regex không thay AST semantics; khả năng interprocedural/interfile phải được thử **trên chính engine và phiên bản**. Một run “0 findings” nhưng chưa bao phủ source hoặc flow bắt buộc là **INCONCLUSIVE_COVERAGE**, không phải bằng chứng an toàn. Kết hợp Semgrep với CodeQL, ZAP và kiểm thử hồi quy giúp CI/CD phát hiện chính xác hơn, triage false positives có căn cứ và không đánh đồng việc scanner im lặng với lỗ hổng đã được sửa.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, engines, rules, languages và integration workflows.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — structural patterns, metavariables và cách cấu hình rule.
- [Semgrep Taint Mode](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode) — sources, sinks, sanitizers và dataflow.
- [Semgrep Supported Languages](https://semgrep.dev/docs/supported-languages) — đối chiếu language/parser/features theo thời điểm và version.
- [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) — tham số scan và CI workflows.
- [CodeQL Documentation](https://codeql.github.com/docs/) — query, database, semantic và taint analysis.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — nguồn, sink và propagation trong static analysis.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử runtime, evidence và scope.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, Context, authentication và scan results.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — kiểm quyền BOLA/BOPLA/BFLA trên API.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameter binding và SQL injection prevention.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding và safe DOM sinks.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — JSON reporting, locations và traces.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — thực hành xác minh lỗ hổng và bảo mật SDLC.





