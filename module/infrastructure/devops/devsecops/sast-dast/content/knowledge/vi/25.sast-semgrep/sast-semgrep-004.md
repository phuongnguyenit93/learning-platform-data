# Viết quy tắc so khớp mẫu cho API có rủi ro

## 1. Vì sao cần tự viết quy tắc Semgrep cho API?

Một kho mã API thường chứa các điểm xử lý dữ liệu không tin cậy: tham số query, body JSON, URL path, HTTP headers, cookie, dữ liệu qua message queue, webhook hoặc file upload. Những dữ liệu này có thể đi vào **sink nhạy cảm** như truy vấn SQL, thực thi lệnh hệ điều hành, tải URL từ server, trả HTML, thao tác đường dẫn file hoặc cập nhật thuộc tính đặc quyền. **Semgrep** là công cụ SAST có thể sử dụng **quy tắc so khớp mẫu có nhận biết cú pháp (structural pattern matching)** để đưa những đường xử lý đáng nghi vào hàng review.

Ví dụ: tại một API Express, đoạn `res.redirect(req.query.next)` đáng xem xét vì caller có khả năng ảnh hưởng đến đích chuyển hướng. Một API Java/Spring dùng `Runtime.getRuntime().exec(command)` trong request handler cũng cần phân tích dữ liệu đầu vào. Một rule Semgrep phù hợp có thể phát hiện những mẫu này sớm khi mở pull request (PR), **trước khi ứng dụng chạy**.

Tuy nhiên, **“match một đoạn mã” không đồng nghĩa “đã chứng minh lỗ hổng”**. Một redirect có thể bị allowlist ở tầng trước; một command có thể chỉ sử dụng chuỗi constant; một truy vấn SQL ghép các literal được server chọn có thể khác với ghép untrusted input. Việc viết rule tốt đòi hỏi xác định **đúng hành vi cần review, phạm vi của pattern, negative cases và false-positive/false-negative trade-offs**.

Trong chương **SAST với Semgrep** thuộc mô-đun **DEVSECOPS_SAST_DAST**, bài này đi từ rule YAML đơn giản tới thực hành kiểm thử và vận hành trong CI/CD; đồng thời giải thích khi nào dùng **CodeQL** để phân tích luồng sâu hơn và **OWASP ZAP** để xác minh hành vi runtime. Các ví dụ API chứa mẫu code **cố ý không an toàn để học**, chỉ nên dùng trong repository/lab và môi trường staging được cấp phép, với dữ liệu tổng hợp.

**Mục tiêu sau bài học:**

1. Giải thích vì sao Semgrep structural patterns khác tìm chuỗi bằng `grep` hoặc regex.
2. Viết rule YAML với `id`, `languages`, `severity`, `message`, `pattern`, `patterns`, `pattern-either`, `pattern-inside` và metavariables.
3. Dùng rule để nhận diện **API call nguy hiểm cần review** trong JavaScript/TypeScript Express và Java/Spring.
4. Thiết kế **positive/negative tests**, dùng `ruleid`/`ok`, phân tích FP/FN và cải tiến rule có kiểm soát.
5. Hiểu giới hạn của pattern matching đối với **interprocedural dataflow, sanitizer, authorization và business logic**.
6. Đưa ruleset đã review vào Semgrep scan/test, chuẩn hóa kết quả, đối chiếu CodeQL/ZAP và quản trị security gate của CI/CD.

## 2. Tư duy thiết kế: source, transformation, guard, sink và invariant

Trước khi viết YAML, cần nêu một **giả thuyết bảo mật** rõ ràng:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Source** | Dữ liệu do ai kiểm soát? | `req.query.url`, `@RequestParam`, JSON body |
| **Transformation** | Dữ liệu được ghép/parse/map thế nào? | String concat, DTO mapping, helper |
| **Guard** | Có validation, allowlist, owner/tenant check không? | Policy service, URL destination allowlist |
| **Sink** | API nhạy cảm nào được gọi? | `res.redirect`, `Statement.executeQuery`, `exec` |
| **Invariant** | Điều gì phải luôn đúng? | Client không tự quyết định SQL structure hoặc destination chưa duyệt |
| **Impact** | Điều gì xảy ra nếu kiểm soát thất bại? | Truy cập trái phép, thay state, rò dữ liệu |

```mermaid
flowchart LR
    A["HTTP request / webhook / file"] --> B["Source: query, body, path"]
    B --> C["Mapping / validation / transformations"]
    C --> D{"Guard và security policy đúng?"}
    D -- "Đạt" --> E["Sink xử lý dữ liệu an toàn"]
    D -- "Thiếu hoặc sai" --> F["Rủi ro tại sink: SQL, OS, URL, file, response"]
    G["Semgrep structural rule"] --> H["Match pattern cần review"]
    H --> I["Triaging code + tests + runtime evidence"]
    I --> D
```

Một **rule đơn giản** thường nhận diện **sink hoặc cấu trúc code**; nó chưa chứng minh nguồn đầu vào thật sự đến sink. Để phân tích source–sink qua nhiều hàm cần cân nhắc **Semgrep taint mode phù hợp phiên bản/ruleset**, **CodeQL dataflow** và review; để chứng minh tác động runtime cần test theo môi trường và quyền được cấp.

### 2.1. Bắt đầu từ kiểm soát thiếu, không bắt đầu từ payload tấn công

Ví dụ yêu cầu kiểm chứng: *“Đích chuyển hướng do user nhập phải được đối chiếu với allowlist origin/path trước khi server gửi redirect”*. Viết rule nhận diện đường `res.redirect(req.query.next)` để review, thay vì viết rule tìm một URL độc hại cụ thể trong source. Quy tắc dựa trên **API usage/sink** thường bền hơn quy tắc dựa trên một payload.

## 3. Semgrep nhận diện cấu trúc mã như thế nào?

Semgrep parse các ngôn ngữ được hỗ trợ thành biểu diễn cú pháp và so pattern với code dựa trên cấu trúc, thay vì chỉ so chuỗi ký tự. Các đặc tính hữu ích:

- **Metavariable** như `$X`, `$REQUEST`, `$DEST` khớp một node/biểu thức thích hợp và có thể tái sử dụng để ràng buộc cùng giá trị.
- **Ellipsis `...`** mô tả chuỗi thành phần không quan tâm chi tiết, tùy ngữ cảnh ngôn ngữ/pattern.
- **`pattern-either`** cho nhiều lựa chọn thay thế (**OR**).
- **`patterns`** kết hợp các điều kiện (**AND**), có thể chứa điều kiện loại trừ.
- **`pattern-inside`** giới hạn hoặc ràng buộc kết quả vào một vùng cú pháp lớn hơn.
- **`pattern-not`, `pattern-not-inside`** loại trừ mẫu, nhưng cần thận trọng kẻo loại cả trường hợp nguy hiểm.
- **`metavariable-regex`** và các ràng buộc metavariable khác giúp thu hẹp giá trị match.

Hai code snippets có thể khác whitespace hoặc tên biến nhưng cùng cấu trúc nên cùng match. Ngược lại, code có **ý nghĩa tương đương nhưng biểu diễn khác** có thể không match một structural rule đơn giản. Đó là lý do phải viết **nhiều test variants** và báo cáo giới hạn.

### 3.1. So khớp cú pháp không đồng nghĩa tự hiểu chính sách nghiệp vụ

Semgrep không tự biết order thuộc Alice hay Bob, loại dữ liệu nào bị coi là confidential, hoặc role nào được đổi `approved`. Rule có thể đánh dấu `repository.findById(id)` đáng review, nhưng **không được suy là BOLA** nếu guard đặt ở service khác. Với business authorization, cần policy review và API tests dùng hai tài khoản/tenant.

## 4. Cấu trúc tối thiểu của một Semgrep rule YAML

Mỗi rule thường nằm trong `rules`, có ID ổn định, danh sách ngôn ngữ, severity, message và operator so khớp:

```yaml
rules:
  - id: js.express.review-query-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review redirect destination sourced directly from request query;
      enforce a server-side allowlist before redirecting.
    pattern: res.redirect(req.query.$FIELD)
    metadata:
      category: security
      technology: [express]
      confidence: MEDIUM
      references:
        - https://owasp.org/www-community/attacks/Unvalidated_Redirects_and_Forwards_Cheat_Sheet
```

**Giải thích:**

| Thành phần | Vai trò | Quy ước trong nhóm |
|---|---|---|
| `rules` | Danh sách rule | Một file có thể chứa nhiều rule |
| `id` | Định danh rule | Ổn định, phản ánh stack/lớp lỗi, không thay vô cớ |
| `languages` | Ngôn ngữ được parse | Kiểm tra rule có hỗ trợ cả JS/TS thật không |
| `severity` | Nhãn ưu tiên của rule | Không tự thay business risk |
| `message` | Hướng xử lý khi match | Nêu rủi ro có điều kiện, không kết luận exploit |
| `pattern` | Một cấu trúc cần match | Đây là **một pattern trực tiếp** |
| `metadata` | Thông tin triage | Category, technology, confidence, CWE/references nếu phù hợp |

Rule trên **chỉ bắt một dạng truy cập trực tiếp**: biến đúng tên `res` và `req`, property dạng `req.query.x`. Nó có thể không tìm thấy `response.redirect(request.query.next)`, truy cập bracket, alias, helper hoặc dữ liệu chuyển qua nhiều hàm. Điều này **không phải bug YAML** mà là **giới hạn rõ của rule minh họa**.

### 4.1. Tránh copy rule mà không kiểm tra schema/version

Các phiên bản Semgrep CLI và gói rules có thể khác về flags, metadata hoặc hỗ trợ taint/experimental features. Trước khi đưa vào CI, phải chạy **validation và rule tests với phiên bản được pin**. Trường `references` ở đây chỉ mô tả tài liệu liên quan, không phải bằng chứng rule đã phát hiện mọi open redirect.

## 5. Quy trình phát triển một rule không bắt đầu từ “viết regex”

Đề xuất chu trình:

```mermaid
flowchart TD
    A["Chọn API sink và security invariant"] --> B["Tạo positive + hard-negative fixtures"]
    B --> C["Viết minimal Semgrep pattern"]
    C --> D["Validate YAML/parser và chạy rule tests"]
    D --> E{"TP/FP/FN đạt mục tiêu?"}
    E -- "Không" --> F["Phân loại false positives và misses"]
    F --> G["Chỉnh patterns/guards hoặc chuyển sang taint/dataflow"]
    G --> D
    E -- "Có" --> H["Quét code đại diện với source SHA cố định"]
    H --> I["Review findings, severity và coverage"]
    I --> J["Đưa rule vào PR/CI policy theo phiên bản"]
    J --> K["Theo dõi drift, suppression, regression tests"]
```

Nếu rule phát hiện rất nhiều callsites nhưng reviewer không xác định được hành động cần làm, rule nên được **thu hẹp hoặc đổi từ blocking sang review-only** tùy chính sách. Một rule tuyệt vời không phải rule báo nhiều nhất; nó phải **nêu đúng vấn đề, có test, ít gây nhiễu và không bỏ sót các biến thể nguy hiểm trong phạm vi đã tuyên bố**.

## 6. Bài lab 1: phát hiện redirect trực tiếp từ query trong Express

Xét API dùng Express:

```javascript
// Không an toàn nếu 'next' cho phép origin/path ngoài allowlist.
app.get("/login/continue", (req, res) => {
  res.redirect(req.query.next);
});
```

**Giả thuyết:** một giá trị lấy trực tiếp từ `req.query.next` được truyền tới `res.redirect`. Đó là mẫu review cho **open redirect (CWE-601)**. Nhưng chỉ nhìn code chưa biết validator ở middleware đã đảm bảo destination an toàn chưa.

Rule tối thiểu:

```yaml
rules:
  - id: js.express.direct-query-redirect
    languages: [javascript]
    severity: WARNING
    message: Check query-derived redirect target against a server-side allowlist.
    pattern: res.redirect(req.query.$PARAM)
    metadata:
      category: security
      cwe:
        - "CWE-601: URL Redirection to Untrusted Site ('Open Redirect')"
      confidence: MEDIUM
```

### 6.1. Chính xác rule này phát hiện điều gì?

Nó có thể match:

```javascript
// ruleid: js.express.direct-query-redirect
res.redirect(req.query.next);

// ruleid: js.express.direct-query-redirect
res.redirect(req.query.returnUrl);
```

Nó **không** bắt buộc match:

```javascript
// ok: js.express.direct-query-redirect
res.redirect("/dashboard");

// Dữ liệu đã qua biến trung gian: rule direct-only có thể bỏ sót.
const destination = req.query.next;
res.redirect(destination);

// Truy cập bracket hoặc tên biến khác: cần rule variant/tests.
response.redirect(request.query["next"]);
```

**Không nên “khắc phục” bằng cách đổi `req.query.next` thành biến `destination` để scanner im lặng.** Cần giải quyết nguyên nhân bằng destination validation/allowlist đúng semantics, sau đó test redirect hợp lệ và redirect không được phép.

## 7. Viết positive/negative tests với chú thích ruleid và ok

Semgrep hỗ trợ cách tổ chức **rule tests**: tạo file fixture có cùng stem với file rule, thêm chú thích `ruleid: <rule-id>` ngay trước dòng kỳ vọng match và `ok: <rule-id>` trước dòng không nên match. Cú pháp/CLI test cụ thể phải được xác minh bằng phiên bản Semgrep đang pin.

Ví dụ tổ chức **trong repository lab**:

```text
rules/
  js/
    express-query-redirect.yml
    express-query-redirect.js
```

File rule `express-query-redirect.yml` chứa rule `js.express.direct-query-redirect` của phần 6. File fixture `express-query-redirect.js`:

```javascript
const express = require("express");
const app = express();

app.get("/continue", (req, res) => {
  // ruleid: js.express.direct-query-redirect
  res.redirect(req.query.next);

  // ok: js.express.direct-query-redirect
  res.redirect("/dashboard");
});
```

Lệnh minh họa:

```bash
# Chạy trên rule/test fixtures thuộc repo đã được phép chỉnh.
semgrep scan --validate --config rules/js/
semgrep test --config rules/js/
```

Một lần **`semgrep test` PASS** chứng minh rule cư xử như kỳ vọng **trên các fixtures đã viết**, không chứng minh nó tìm được mọi open redirect. Cần thêm nhiều positive/hard negative cases. Nếu bản CLI đang dùng không có đúng subcommand/flag minh họa, dùng cú pháp test được hỗ trợ bởi phiên bản được pin và ghi version trong CI.

### 7.1. Đừng viết test chỉ gồm câu lệnh đã dùng để thiết kế rule

Nếu test chỉ có `res.redirect(req.query.next)`, rule chỉ cần học thuộc một biểu thức. Bổ sung các trường hợp tên property khác, alias, type khác, middleware guard, redirect helper và response functions khác để đánh giá khả năng tổng quát hóa; xác định case nào **có chủ đích ngoài phạm vi**, không giấu misses.

## 8. Mở rộng API patterns với pattern-either

Trong Express, destination có thể đến trực tiếp từ **query hoặc body**. Dùng `pattern-either` khi muốn OR:

```yaml
rules:
  - id: js.express.review-direct-user-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review a redirect target taken directly from query/body input.
    pattern-either:
      - pattern: res.redirect(req.query.$FIELD)
      - pattern: res.redirect(req.body.$FIELD)
    metadata:
      category: security
      technology: [express]
```

Rule match một trong hai dạng. Nó **không tự xác minh** giá trị do attacker kiểm soát ở runtime, đồng thời **không match** tất cả alias của `req`/`res`. Nếu API dùng tên biến khác, có thể chuyển thành các metavariable tổng quát hơn:

```yaml
rules:
  - id: js.express.review-request-object-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review request-derived redirect target and caller validation.
    pattern-either:
      - pattern: $RES.redirect($REQ.query.$FIELD)
      - pattern: $RES.redirect($REQ.body.$FIELD)
```

**Đánh đổi:** rule rộng hơn sẽ match bất kỳ đối tượng nào có shape phù hợp, không chỉ Express. Các biến có thể tên tùy ý; cần rule tests với **hard negatives** và kiến trúc ứng dụng thực để tránh FP. Không nên siết chỉ dựa vào tên `req`/`res` nếu stack dùng alias phổ biến.

### 8.1. OR của patterns khác AND trong patterns

`pattern-either`: chỉ cần **một** nhánh match. `patterns`: các điều kiện của danh sách phải được thỏa trong mối quan hệ vùng match/metavariable mà Semgrep áp dụng. Hai cấu trúc không hoán đổi. Một cấu hình AND nhầm có thể yêu cầu cả `req.query` và `req.body` trong cùng expression, dẫn tới FN.

## 9. Dùng patterns kết hợp điều kiện metavariable-regex

Đôi khi chỉ muốn review các tên field đã biết có rủi ro như `next`, `returnUrl`, `redirectTo`. Có thể lọc metavariable:

```yaml
rules:
  - id: js.express.review-login-redirect-fields
    languages: [javascript, typescript]
    severity: WARNING
    message: Validate a dynamic login redirect destination.
    patterns:
      - pattern-either:
          - pattern: $RES.redirect($REQ.query.$FIELD)
          - pattern: $RES.redirect($REQ.body.$FIELD)
      - metavariable-regex:
          metavariable: $FIELD
          regex: "^(next|returnUrl|redirectTo)$"
```

Đây là **mẫu tìm kiếm hẹp theo tên thuộc tính**, **không phải chính sách an toàn hoàn chỉnh**. Dữ liệu có thể đến từ `callback`, `url`, bracket access hoặc biến trung gian. Không nên dùng filter này làm **blocking gate duy nhất** để khẳng định toàn ứng dụng không có open redirect.

### 9.1. Khi nào nên dùng metavariable-regex?

Nó có ích khi biết cấu trúc code và muốn loại bớt những tên API/property không liên quan. Regex trên metavariable áp dụng cho **biểu diễn mã được capture**, không phải kiểm chứng dữ liệu runtime hay thay cho allowlist ở ứng dụng. Viết regex quá hẹp làm tăng FN; regex quá rộng làm tăng FP. Luôn thử thêm những biểu diễn hợp lệ và biến thể có ý nghĩa bảo mật.

## 10. Dùng pattern-inside để giới hạn vào API handler

Trong một monorepo Node/Express, code ở tests/scripts có thể cũng gọi `res.redirect`. Khi chỉ muốn review các route handler inline, có thể dùng `pattern-inside`:

```yaml
rules:
  - id: js.express.review-route-direct-redirect
    languages: [javascript]
    severity: WARNING
    message: Review redirect from an Express GET route handler.
    patterns:
      - pattern-inside: |
          $APP.get($ROUTE, (req, res) => {
            ...
          })
      - pattern: res.redirect(req.query.$FIELD)
```

Pattern này **cố ý giới hạn**:

- Chỉ một dạng route `$APP.get` và callback arrow với tham số `req, res`.
- Có thể bỏ sót `router.post`, async functions, handlers tách riêng, arrow không block hoặc middleware.
- Không biết route path có thực sự public hoặc auth-required không.

**Giới hạn scope có chủ đích** là hợp lý nếu mục tiêu rule được mô tả đúng. Nhưng không ghi “đã quét mọi API có nguy cơ redirect” khi rule chỉ nhận một route shape.

### 10.1. Tránh pattern-inside quá dài và cứng

Việc đưa toàn bộ source handler, tên controller và những chi tiết không liên quan vào `pattern-inside` có thể làm rule rất mong manh trước refactor. Chỉ ràng buộc **ngữ cảnh bảo mật quan trọng**; nếu cần xác định dữ liệu qua helper nhiều bước, nên chuyển sang phân tích taint/dataflow thay vì kéo dài structural pattern vô hạn.

## 11. Dùng metavariable lặp lại để ràng buộc cùng biểu thức

Một ý tưởng quan trọng: nếu cùng `$DEST` xuất hiện ở những vị trí trong pattern, Semgrep có thể dùng ràng buộc metavariable để giảm match không liên quan trong **cấu trúc mà rule biểu diễn**. Ví dụ review biến nhận trực tiếp từ query rồi dùng redirect:

```yaml
rules:
  - id: js.express.review-local-query-redirect
    languages: [javascript]
    severity: WARNING
    message: Review a redirect from a request query value copied into a local variable.
    patterns:
      - pattern-inside: |
          const $DEST = req.query.$FIELD;
          ...
          res.redirect($DEST);
      - pattern: res.redirect($DEST)
```

**Giới hạn:** đây là một **shape code cụ thể**: `const`, cùng tên `$DEST`, không có biến đổi trung gian, cùng vùng code. Nếu alias được gán lại, chuyển qua helper hoặc dùng destructuring khác, rule có thể bỏ sót hoặc chưa đủ chứng minh đường dữ liệu. Cần kiểm thử cú pháp, behavior và tính khớp của metavariable bằng Semgrep version đã pin; không coi nó là bộ máy truy dấu liên thủ tục hoàn chỉnh.

### 11.1. Việc ghi “dữ liệu đi qua biến” trong mô tả không biến structural rule thành taint mode

Một rule `patterns` vẫn chủ yếu kiểm tra **hình dạng code và quan hệ các match**. Nó không tự tính mọi nhánh control flow, reassignment, sanitizers hay dynamic dispatch. Muốn tuyên bố có unsafe flow qua nhiều method, phải dùng phân tích phù hợp và xác minh model.

## 12. Bài lab 2: Java/Spring và API thực thi lệnh hệ điều hành

Một API nguy hiểm khi đưa input không được kiểm soát tới command execution:

```java
@RestController
class MaintenanceController {
    @PostMapping("/maintenance/run")
    public String run(@RequestParam String command) throws Exception {
        // VÍ DỤ CỐ Ý KHÔNG AN TOÀN - KHÔNG TRIỂN KHAI THẬT.
        Runtime.getRuntime().exec(command);
        return "submitted";
    }
}
```

Đây là một **sink nguy hiểm** cần review. Để tạo rule đầu tiên, chỉ cần nhận diện API execution:

```yaml
rules:
  - id: java.review-runtime-exec
    languages: [java]
    severity: ERROR
    message: >-
      Review OS command execution. Ensure request or external data cannot
      influence the command structure; prefer fixed operations.
    pattern: Runtime.getRuntime().exec($CMD)
    metadata:
      category: security
      technology: [java]
      confidence: MEDIUM
```

Rule có thể match `Runtime.getRuntime().exec(command)`, nhưng **không tự biết** `command` có đến từ request hay là constant. Severity `ERROR` trong rule là **ưu tiên kiểm tra**, không tự kết luận impact CRITICAL hoặc command injection đã khai thác.

### 12.1. Các trường hợp khác nhau cần phân biệt

```java
// ruleid: java.review-runtime-exec
Runtime.getRuntime().exec(command);

// Vẫn match nếu chuỗi constant, nhưng cần review để hiểu chính sách.
Runtime.getRuntime().exec("echo synthetic");

// Không thuộc pattern Runtime.exec, dù có thể là sink rủi ro khác.
new ProcessBuilder("echo", "synthetic").start();
```

**Hard negative:** một lời gọi command cố định từ service đã được bảo vệ có thể không là *command injection* dù vẫn sử dụng API rủi ro. Cách khắc phục đáng tin thường là **không cho client quyết định command**, dùng operation IDs được allowlist và tham số được kiểm tra, không chỉ thêm comment suppress.

## 13. Viết rule có ngữ cảnh controller cho Java/Spring

Nếu mục tiêu là tập trung những lệnh chạy trực tiếp bên trong handler `@PostMapping`:

```yaml
rules:
  - id: java.spring.review-command-in-post-handler
    languages: [java]
    severity: WARNING
    message: Review command execution directly in an HTTP POST handler.
    patterns:
      - pattern-inside: |
          @PostMapping(...)
          public $RET $METHOD(...) {
            ...
          }
      - pattern: Runtime.getRuntime().exec($CMD)
```

**Đây là rule review theo một annotation/method shape**; không bao quát `@GetMapping`, `@RequestMapping`, phương thức không `public` theo đúng pattern, hoặc sink nằm ở service gọi gián tiếp. Với Spring, controller thường gọi service; một rule chỉ tìm trong controller có thể bỏ lỡ phần nguy hiểm nhất của ứng dụng.

### 13.1. Chọn phạm vi đúng thay vì tạo cảm giác coverage giả

Hai cách:

1. **Sink-centric rule:** bắt mọi `Runtime.exec` trong mã ứng dụng, reviewer xác định reachability/nguồn.
2. **Handler-centric rule:** bắt một kiểu execution trực tiếp từ HTTP handler, ít FP hơn nhưng dễ FN qua helper/service.

Có thể chạy **cả hai ở mức ưu tiên khác nhau** nếu chi phí triage phù hợp. Không nên dùng handler-centric pattern như căn cứ rằng tất cả command sinks đã được review.

## 14. Java/Spring: phát hiện truy vấn SQL nối chuỗi ngay tại sink

Một dấu hiệu đáng review:

```java
// Không an toàn khi userReference điều khiển SQL structure.
String prefix = "SELECT id FROM orders WHERE reference = '";
ResultSet rs = statement.executeQuery(prefix + userReference + "'");
```

Rule tập trung vào việc **truyền phép nối chuỗi trực tiếp** tới `executeQuery`:

```yaml
rules:
  - id: java.sql.review-concat-at-execute-query
    languages: [java]
    severity: WARNING
    message: >-
      Review SQL text built with concatenation directly at executeQuery;
      bind untrusted values and allowlist dynamic SQL identifiers.
    pattern: $STMT.executeQuery($LEFT + $RIGHT)
    metadata:
      category: security
      technology: [jdbc]
```

**Điều rule bắt:** một phép cộng/concatenation trực tiếp trong đối số method `executeQuery`. Nó có thể báo cả code nối literal do server kiểm soát (FP theo định nghĩa injection). Nó **không tìm được** tất cả câu truy vấn ghép trước rồi gán vào biến.

```java
// Có thể bỏ sót bởi rule direct-at-call:
String sql = "SELECT id FROM orders WHERE reference = '" + reference + "'";
ResultSet rs = statement.executeQuery(sql);

// An toàn hơn cho giá trị đầu vào:
PreparedStatement ps = connection.prepareStatement(
    "SELECT id FROM orders WHERE reference = ?"
);
ps.setString(1, reference);
ResultSet safe = ps.executeQuery();
```

### 14.1. Parameter binding khác allowlist SQL identifiers

Placeholder `?` hoặc named parameters phù hợp để bind **values**. Chúng không thay trực tiếp cho **table/column names, SQL keywords hoặc ORDER BY identifiers**. Nếu API cho phép chọn sort column, ánh xạ enum/allowlist sang **literal SQL token** cố định từ server. Khi review false positives, phải phân biệt **nối identifier đã allowlist** với **nối giá trị do client kiểm soát**.

## 15. Mở rộng SQL rule với pattern-either và kiểm soát phạm vi

`executeUpdate` cũng có thể nguy hiểm khi SQL được ghép trực tiếp. Một biến thể:

```yaml
rules:
  - id: java.sql.review-direct-dynamic-statement
    languages: [java]
    severity: WARNING
    message: Review concatenated SQL supplied directly to a JDBC Statement.
    pattern-either:
      - pattern: $STMT.executeQuery($LEFT + $RIGHT)
      - pattern: $STMT.executeUpdate($LEFT + $RIGHT)
```

**Phạm vi và hạn chế:**

- Rule không kiểm tra type của `$STMT` thực sự là `java.sql.Statement`.
- Có thể match method cùng tên ở type khác.
- Không bắt `StringBuilder`, `String.format`, text blocks, dataflow từ helper hoặc JPA/JPQL xây query động theo cách khác.
- Không tự xử lý authorization: parameterization **không sửa BOLA** nếu query trả order của tenant khác.

Trong hệ thống có nhiều query frameworks, cần **suite nhiều rule hoặc taint/model** hơn là cố ép một pattern duy nhất “phát hiện mọi SQL Injection”.

## 16. SSRF: mẫu HTTP client dùng URL động cần review

Ở Java/Spring, một điểm sink liên quan SSRF có thể là `RestTemplate.getForObject`, nhưng không phải mọi URL động đều do attacker điều khiển:

```java
@GetMapping("/api/preview")
public String preview(@RequestParam String url) {
    // Lab-only: URL không có destination policy.
    return restTemplate.getForObject(url, String.class);
}
```

Rule tìm **HTTP client call**:

```yaml
rules:
  - id: java.spring.review-resttemplate-destination
    languages: [java]
    severity: WARNING
    message: Review remote URL destination and SSRF network boundaries.
    pattern: $CLIENT.getForObject($URL, ...)
    metadata:
      category: security
      technology: [spring]
```

**Không xem mỗi match là SSRF đã xác minh.** `$URL` có thể do service quyết định qua allowlist; hoặc helper khác có thể gọi `exchange`/`execute`/`WebClient` mà rule này không nhìn thấy.

### 16.1. Security invariant cho URL input

- Tốt nhất client chỉ được gửi **destination ID** thuộc tập đích đã được server cấu hình.
- Kiểm soát scheme/origin/host và redirects theo nhu cầu thực.
- Kết hợp egress policy, DNS/network constraints, timeout, response size và logging.
- Không dùng string blacklist một vài hostname làm bằng chứng đủ chống SSRF.
- DAST chỉ kiểm thử bằng endpoint **thuộc quyền nhóm** trên mạng staging cô lập, không dò internal metadata hoặc đích ngoài phạm vi.

**Pattern matching chỉ là tín hiệu mở review.** Kiểm chứng đầy đủ đòi code/path review, policy kiểm soát destination và phép thử an toàn.

## 17. File API: tìm đường dẫn file lấy trực tiếp từ request

Với Express:

```javascript
app.get("/download", (req, res) => {
  // Ví dụ có rủi ro nếu file path do client điều khiển.
  res.sendFile(req.query.file);
});
```

Rule:

```yaml
rules:
  - id: js.express.review-request-file-path
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review a file path read directly from request input. Prefer server
      storage IDs, enforced root boundaries and authorization.
    pattern-either:
      - pattern: res.sendFile(req.query.$FIELD)
      - pattern: res.download(req.query.$FIELD)
      - pattern: res.sendFile(req.body.$FIELD)
```

### 17.1. Không nhầm file-path control với object authorization

Ngay cả khi path được normalize dưới một root, API vẫn có thể trả **file riêng của Bob cho Alice**. Fix cần cả **storage key do server kiểm soát, root boundary, symlink/race constraints khi phù hợp và authorization với actor/tenant**. Một rule Semgrep chỉ bắt `sendFile(req.query.file)` không tự chứng minh hai phần này đã đầy đủ.

## 18. Mass assignment: bắt mẫu gán toàn bộ JSON body vào object

Trong Node.js, pattern:

```javascript
app.patch("/profile", (req, res) => {
  // Không an toàn nếu req.body chứa role/isAdmin/tenantId.
  Object.assign(account, req.body);
  res.json({ updated: true });
});
```

Rule:

```yaml
rules:
  - id: js.api.review-object-assign-request-body
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Review bulk assignment of request body to an object; enforce explicit
      writable fields and per-object/field authorization.
    pattern: Object.assign($TARGET, req.body)
```

Rule **chỉ bắt một dạng `Object.assign`**. Nó không bắt `{...req.body}`, ORM `update(req.body)`, spread destructuring, nested patch operations, JSON Patch hoặc mapping trong service. Nó cũng không chứng minh `$TARGET` là persistent entity hay object nhạy cảm.

### 18.1. Cách sửa phải dựa trên ownership của field

Với profile update, API request DTO chỉ cho `displayName`/`phone` và mapping tường minh; không cho client thay `role`, `tenantId`, `approved` hoặc `creditLimit`. Kiểm tra **field-level policy**, owner/tenant và state; dùng API test so state trước–sau. Chỉ đổi `Object.assign` thành một helper vẫn ghi tất cả fields là **che pattern chứ không sửa gốc**.

## 19. Rủi ro XSS ở API trả HTML: nhận diện sink, không đoán impact

Trong Express, `res.send` có thể trả HTML khi nhận chuỗi do client điều khiển, nhưng cũng có thể trả plain text hoặc JSON tùy response content type và framework behavior:

```javascript
app.get("/preview", (req, res) => {
  res.type("html");
  res.send(req.query.preview);
});
```

Rule trực tiếp để review:

```yaml
rules:
  - id: js.express.review-untrusted-html-response
    languages: [javascript, typescript]
    severity: WARNING
    message: Review direct request data returned as HTTP response body.
    patterns:
      - pattern-either:
          - pattern: res.send(req.query.$FIELD)
          - pattern: res.send(req.body.$FIELD)
      - pattern-inside: |
          $APP.get($PATH, (req, res) => {
            ...
          })
```

**Lưu ý:** pattern này không tự ràng buộc `Content-Type: text/html`; tên `review-untrusted-html-response` là **giả thuyết**, không phải chứng nhận XSS. Với response JSON/text hoặc template có escaping, impact có thể khác. Nếu muốn triage chuyên XSS, reviewer phải kiểm tra **HTML/attribute/JS/CSS/URL context, escaping/sanitizer và browser behavior**. ZAP/browser tests với marker vô hại giúp xác minh runtime.

### 19.1. Không dùng CSP để giả vờ sink đã được sửa

CSP là **lớp phòng thủ bổ trợ**, không thay thế output encoding hoặc DOM sink an toàn. Nếu sản phẩm chỉ hiển thị văn bản, dùng `textContent` ở client; nếu cần HTML có kiểm soát, dùng sanitizer phù hợp và test các trường hợp được phép. Không chỉ thêm CSP rồi đóng finding `innerHTML` raw chưa review.

## 20. Vì sao pattern không đủ để phát hiện BOLA/IDOR?

Một API:

```java
@GetMapping("/api/orders/{id}")
public OrderDto get(@PathVariable String id) {
    return orderService.findById(id);
}
```

Đoạn gọi `findById` **không tự chứng minh BOLA**: `orderService.findById` có thể áp owner/tenant policy ở bên trong hoặc được wrapper bảo vệ trước khi trả dữ liệu. Ngược lại, một API có `@PreAuthorize` không tự bảo đảm đã kiểm tra **object-level authorization** chính xác.

Rule review rất thô:

```yaml
rules:
  - id: java.spring.review-get-by-id-controller
    languages: [java]
    severity: INFO
    message: Review object-level authorization for resource lookups.
    pattern: return $SERVICE.findById($ID);
```

Đây chỉ là **điểm gợi ý kiểm tra**, có thể báo vô số FP và bỏ sót nhiều API dùng helper khác. **Không được** cho rule đó vào gate chặn High/CRITICAL mà chưa làm triage trên codebase đại diện.

### 20.1. Bằng chứng BOLA đúng cần những gì?

Phải mô tả actor, owner, tenant, resource và policy. Ví dụ staging:

| Actor | Tenant | Resource | Marker |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `order-a` | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | `order-b` | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | `order-c` | `SYNTHETIC_ORDER_C` |

Positive control: Carol đọc được `order-c`. Negative control: Alice yêu cầu `order-c` phải bị từ chối và không có marker C trong response/side effect. **Rule Semgrep về `findById` chỉ giúp đưa code vào review**; integration/API tests mới xác minh policy nghiệp vụ trong môi trường được cấp quyền.

## 21. Pattern-not: giảm nhiễu nhưng dễ loại mất ca nguy hiểm

Semgrep hỗ trợ **`pattern-not`** để loại trừ một cấu trúc được xác định. Ví dụ minh họa:

```yaml
rules:
  - id: js.express.review-redirect-except-fixed-dashboard
    languages: [javascript]
    severity: WARNING
    message: Review redirect target.
    patterns:
      - pattern: res.redirect($DEST)
      - pattern-not: res.redirect("/dashboard")
```

Điều kiện thứ hai chỉ loại một redirect với **literal path cụ thể**. Nếu nhiều route fixed paths hợp lệ, có thể có nhiều suppressions chính xác hoặc chuyển sang rule phát hiện **input trực tiếp**. **Không nên tạo `pattern-not` quá rộng** như loại mọi lời gọi `res.redirect(safeRedirect(...))` khi chưa hiểu helper có kiểm tra thật không.

### 21.1. Chỉ áp negative pattern khi có invariant và tests

Một pattern suppression tốt phải đi kèm:

1. Case positive đã được bắt và còn bắt sau thay đổi.
2. Hard negative được loại vì thực sự an toàn **theo policy đã kiểm chứng**.
3. Các biến thể nguy hiểm quanh cùng syntax vẫn match.
4. Người sở hữu và lý do review rõ ràng.

**Loại mất cảnh báo không sửa lỗ hổng.** Hãy phân biệt thay đổi rule để giảm FP với thay đổi code để sửa security invariant.

## 22. Pattern-not-inside và nguy cơ bỏ qua guard không thực sự hiệu lực

`pattern-not-inside` có thể dùng để loại những match nằm trong một block đã biết, nhưng đây là một trong những nguồn **false negatives nghiêm trọng** nếu áp dụng máy móc.

Ví dụ không nên suy luận:

```java
if (isTrustedDestination(url)) {
    // Ví dụ: helper có thể kiểm tra thiếu redirect hoặc DNS rebinding.
    return restTemplate.getForObject(url, String.class);
}
```

Nếu rule chỉ loại mọi sink ở bên trong `if (isTrustedDestination(...))`, nó dựa trên **tên helper**, không biết helper đã kiểm soát protocol/host/redirect/network hay chưa. Dù block được match đúng, policy có thể không đủ.

**Nguyên tắc:** chọn `pattern-not-inside` cho **mẫu an toàn đã xác minh theo nghĩa cụ thể**, không phải cho mọi nơi có tên hàm nghe giống validation. Với các guard ngữ nghĩa phức tạp, ưu tiên taint/dataflow review và tests.

## 23. Metavariable-regex, metavariable-pattern và focus-metavariable

Các phép ràng buộc giúp rule chính xác hơn, nhưng cần dùng đúng mục đích:

| Kỹ thuật | Công dụng | Giới hạn |
|---|---|---|
| `metavariable-regex` | Lọc metavariable theo text/regex | Không kiểm tra runtime values |
| `metavariable-pattern` | Áp một pattern khác lên expression đã capture | Cần hiểu parser/lang context và test kỹ |
| `focus-metavariable` | Hướng vị trí báo lỗi vào biểu thức quan trọng | Không làm rule tự thông minh về dataflow |
| `pattern-inside` | Giới hạn match trong vùng cú pháp | Có thể bỏ đường qua helper/service |
| `pattern-not` | Loại một dạng match | Có thể che lỗi nếu loại quá rộng |

Ví dụ **focus metavariable** vào destination:

```yaml
rules:
  - id: js.express.focus-redirect-destination
    languages: [javascript]
    severity: WARNING
    message: Review this redirect destination expression.
    patterns:
      - pattern: res.redirect($DEST)
      - focus-metavariable: $DEST
```

Rule có thể **báo tại `$DEST`** thay vì toàn lời gọi, giúp reviewer tìm đúng input. Nhưng nó vẫn match cả literal an toàn `"/home"` nếu không có filters. Focus cải thiện **location quality**, không cải thiện correctness của risk conclusion.

### 23.1. Ví dụ metavariable-pattern theo biểu thức

```yaml
rules:
  - id: js.express.review-redirect-query-expression
    languages: [javascript]
    severity: WARNING
    message: Review redirect destination derived directly from query.
    patterns:
      - pattern: res.redirect($DEST)
      - metavariable-pattern:
          metavariable: $DEST
          pattern: req.query.$FIELD
```

Khác với ví dụ `pattern` đơn, cách này minh họa việc **capture destination rồi yêu cầu shape** của nó. Cần test Semgrep parser/version tương ứng; không giả định nó bao phủ các wrapper hoặc helper. Nếu chỉ cần direct pattern, cấu hình `res.redirect(req.query.$FIELD)` đơn giản và dễ audit hơn.

## 24. Ellipsis (`...`) có giới hạn theo ngữ cảnh

Semgrep dùng `...` để bỏ qua thành phần không quan trọng, ví dụ:

```yaml
rules:
  - id: java.review-url-client-call
    languages: [java]
    severity: WARNING
    message: Review URL and redirect policy for outbound HTTP requests.
    pattern: $CLIENT.getForObject($URL, ...)
```

Ở đây `...` cho các đối số phía sau `$URL`. Nó **không** có nghĩa “bất kỳ luồng dữ liệu nào xuyên suốt chương trình”. Trong `pattern-inside`, ellipsis có thể đại diện nhiều statement trong block **theo cú pháp của ngôn ngữ**. Các lỗi phổ biến:

- Đặt ellipsis ở nơi parser không cho phép.
- Dùng ellipsis quá rộng khiến match cả logic không liên quan.
- Tin rằng ellipsis bảo đảm các câu lệnh được thực thi theo đúng path runtime.
- Tạo pattern có quá nhiều metavariables không ràng buộc khiến gần như mọi code đều match.

**Giải pháp:** validate rule, có tests cho behavior cụ thể, xem match location/source snippet và ghi scope/limitations trước khi áp CI gate.

## 25. Khi nào cần chuyển từ structural matching sang taint mode?

Nếu source và sink cách nhau nhiều statements/hàm, pattern thường quá cứng:

```java
public String search(String reference) {
    String sql = buildQuery(reference);
    return repository.queryRaw(sql);
}
```

Rule chỉ tìm `$STMT.executeQuery($LEFT + $RIGHT)` sẽ không thấy `buildQuery(reference)` nếu implementation ở file khác. **Taint analysis** mô hình hóa source, cách lan truyền dữ liệu và sink để phát hiện các flow mà chỉ nhìn một expression không thấy được.

Ví dụ **minh họa khái niệm Semgrep taint mode**, bắt nguồn từ API Servlet và sink JDBC. Phải validate theo phiên bản Semgrep và model của dự án:

```yaml
rules:
  - id: java.review-servlet-input-to-statement
    languages: [java]
    severity: WARNING
    mode: taint
    message: >-
      Review servlet input reaching a raw JDBC Statement SQL argument.
      Verify parameter binding and source/sink modeling.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $STMT.executeQuery($SQL)
```

### 25.1. Vì sao taint vẫn có FP và FN?

- Rule đã gắn `getParameter` là source, nhưng dữ liệu có thể được **allowlist/transform** thành cấu trúc cố định.
- Sink `executeQuery` có thể được gọi với **SQL constant** hoặc giá trị không chịu ảnh hưởng từ source.
- Interprocedural propagation, framework abstraction và sanitizer không được mô hình đầy đủ có thể tạo FN.
- Các phiên bản/khả năng taint mode có khác nhau; không thể tuyên bố một cấu hình đơn giản tự nhìn mọi service boundary.
- **Authorization logic** không tự được giải quyết bằng cách đánh dấu dữ liệu tainted.

Taint giúp theo dõi nhiều flow hơn structural patterns, nhưng chỉ tốt khi source/sink/sanitizer và các call paths được kiểm tra. Với trường hợp phức tạp, **CodeQL** có thể bổ sung dataflow/call-graph; runtime tests vẫn cần để xác minh impact.

## 26. CodeQL và Semgrep bổ sung nhau như thế nào?

| Tình huống | Structural Semgrep phù hợp | CodeQL bổ sung được gì? |
|---|---|---|
| Dùng trực tiếp `res.redirect(req.query.next)` | Match nhanh và dễ viết rule | Truy vết biến trung gian/phạm vi khi model hỗ trợ |
| SQL concat ngay ở `executeQuery` | Structural rule trực tiếp | Tìm source–sink qua nhiều function |
| API wrapper tùy biến | Cần nhiều variants hoặc taint | Có thể viết query/model cho flow tùy stack |
| Hardcoded dangerous API | Rule sink-centric rõ | Phân tích reachability/flow thêm nếu query hỗ trợ |
| BOLA thiếu guard | Gợi ý các method đáng review | Call/dataflow có ích nhưng vẫn thiếu business policy |
| Business state transition | Pattern rule trợ giúp review | Không tự chứng minh nghiệp vụ nếu thiếu semantics |

**Không coi CodeQL tự chứng minh “có thể khai thác được”**. Một dataflow trace thiếu model framework có thể gây FP/FN; các nhãn của Semgrep/CodeQL chỉ là **tín hiệu trong triage**, không tự biến thành mức rủi ro cuối cùng.

## 27. OWASP ZAP: xác minh hành vi runtime sau khi Semgrep báo

Ví dụ Semgrep báo redirect lấy từ query. Quy trình xác minh **an toàn**:

1. Review code để xác định route, middleware, destination validation và chính sách origin.
2. Deploy bản build **đúng source commit và artifact digest** lên staging được cấp phép.
3. Dùng destination test **thuộc sở hữu nhóm**, không trỏ đến website người khác để thu dữ liệu.
4. Gửi request hợp lệ và request destination ngoài allowlist; so `Location` và status theo hợp đồng API.
5. Kiểm tra browser behavior khi cần; không suy mức impact chỉ từ một header.
6. Lưu finding ID, scan run ID, test actor, config version, response đã làm sạch và outcome.

**ZAP Baseline** thường dành cho spider/passive checks, **không tự chạy kịch bản API nghiệp vụ sâu** nếu không cấu hình. Một rule Semgrep báo SQLi hay BOLA không được xem đã xác minh chỉ vì ZAP báo `0 alerts`; ZAP có thể chưa tới route, chưa đăng nhập hoặc đang quét image cũ.

```bash
# Chỉ trên staging thuộc quyền kiểm thử, scope và GET paths an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Kịch bản API phân quyền theo tenant cần **client/test riêng** với actor và marker tổng hợp. Active DAST có thể thay đổi dữ liệu; chỉ chạy khi được phê duyệt, có giới hạn và cleanup.

## 28. Bộ test của một rule phải phủ nhiều biến thể

Một rule chỉ được thử trên code mẫu tác giả nghĩ ra sẽ dễ **overfit**. Đề xuất matrix:

| Case ID | Tình huống | Mong đợi với rule direct-query-redirect |
|---|---|---|
| `JS-01` | `res.redirect(req.query.next)` | Match |
| `JS-02` | `res.redirect(req.query.returnUrl)` | Match |
| `JS-03` | `res.redirect("/dashboard")` | Không match |
| `JS-04` | `res.redirect(req.body.returnUrl)` | Không match ở rule query-only; match ở rule mở rộng |
| `JS-05` | `const dest=req.query.next; res.redirect(dest)` | Không bảo đảm match ở rule direct-only |
| `JS-06` | `response.redirect(request.query.next)` | Không match nếu rule hard-code `res`/`req` |
| `JS-07` | `res.redirect(req.query["next"])` | Cần test, không mặc nhiên bao phủ |
| `JS-08` | `res.redirect(validatedUrl)` | Không match direct-only; cần code review validator |
| `JS-09` | `res.redirect(req.query.next)` sau middleware allowlist | Vẫn match direct shape; candidate FP sau triage |
| `JS-10` | Helper `redirectToNext(req, res)` | Cần xem implementation; rule direct-only có thể bỏ sót |

Nếu mục tiêu rule là **review các redirect lấy từ request trực tiếp**, JS-09 vẫn có thể là match hợp lệ của **mẫu rủi ro**, không nhất thiết là FP ở cấp pattern. Nếu mục tiêu được định nghĩa là **open redirect đã khai thác**, JS-09 có thể là FP. **Phải khai báo rõ ground truth mục tiêu** trước khi tính precision.

### 28.1. Test âm tính cần có hard negatives

- Constant destination server-defined.
- Destination enum mapping đã được verify.
- Path được allowlist chính xác sau decode/normalization.
- HTTP client dùng fixed URL dù method có tên trông rủi ro.
- Prepared statement với values bind.
- Controller có object-level guard chính xác ở service.

Không tự đặt negative chỉ vì trong tên helper có chữ `safe` hoặc comment `validated`.

## 29. Cách chạy scan để lấy bằng chứng có thể lặp lại

Ví dụ quét rule đã kiểm thử:

```bash
# Repo phải có source SHA xác định, tool/ruleset versions được pin trong CI.
git rev-parse HEAD

# Chạy rule trên code; lưu JSON để triage thay vì chỉ nhìn console.
semgrep scan \
  --config rules/js/express-query-redirect.yml \
  --json --output semgrep-results.json .
```

Với nhiều rulesets:

```bash
semgrep scan \
  --config rules/security/ \
  --json --output semgrep-security-results.json .
```

**Không đánh đồng “scanner process exit success” và “không có findings”.** Một scan có thể hoàn tất với alerts; CI cần kiểm **tool health**, output schema, scanned files và policy gates riêng. Các flags, profile và exit semantics tùy Semgrep version; pin version, thử trong CI sandbox và ghi manifest.

### 29.1. Kiểm tra độ bao phủ

Phải biết:

- Repository và source SHA đang quét có đúng PR head/synthetic merge không?
- Ruleset revision có đúng bản được duyệt không?
- Những paths nào bị exclude do config hoặc CLI?
- JavaScript/TypeScript/Java được parser hỗ trợ trong mode hiện tại?
- File quá lớn/generated file có bị bỏ qua không?
- Có parser errors, timeouts, scan partial hoặc missing rules không?

**Report không có alert** ở vùng không được quét không chứng minh không có lỗ hổng.

## 30. Đọc kết quả Semgrep: từ rule ID đến quyết định

Một JSON result **giả định rút gọn** để hiểu các trường logic:

```json
{
  "check_id": "js.express.direct-query-redirect",
  "path": "src/routes/login.js",
  "start": {"line": 12, "col": 3},
  "end": {"line": 12, "col": 31},
  "extra": {
    "message": "Check query-derived redirect target against a server-side allowlist.",
    "severity": "WARNING"
  }
}
```

Đây là **dữ liệu minh họa**, không phải một report Semgrep thực được chạy trong bài. Trường cụ thể/metadata/fingerprint có thể khác theo version/output mode. Khi triage, reviewer nên ghi:

| Trường cần bổ sung | Lý do |
|---|---|
| Rule ID/version | Rule có thay kể từ baseline không? |
| File/symbol/call site | Xác định nơi sửa hoặc nguồn |
| Source commit + scanned scope | Đảm bảo finding ở code cần review |
| Candidate source và sink | Dữ liệu nào tác động lời gọi? |
| Guard/middleware/context | Có kiểm soát tương đương không? |
| Exploit preconditions | Route có reachable, role nào, flag gì? |
| Confidence và business impact | Chưa xác minh hay runtime-confirmed? |
| Decision/owner/deadline | FP, confirmed, needs review, mitigation/fix |

Không quyết định severity cuối bằng mỗi `extra.severity`. Một rule High có thể là candidate false positive; một rule Warning trong data-access path nhạy cảm có thể cần ưu tiên cao hơn.

## 31. Precision/recall của rule: đánh giá bằng cases đã gắn nhãn

Giả sử bộ thử **giả định** gồm 30 API cases thực sự có redirect từ input chưa được kiểm soát và 40 API cases an toàn theo invariant, độc lập với Semgrep:

| Kết quả | Số case |
|---|---:|
| True Positive (TP) | 23 |
| False Positive (FP) | 5 |
| False Negative (FN) | 7 |
| True Negative (TN) | 35 |

\[
\mathrm{Precision}=\frac{TP}{TP+FP}=\frac{23}{28}\approx82{,}1\%
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}=\frac{23}{30}\approx76{,}7\%
\]

\[
\mathrm{F1}=\frac{2TP}{2TP+FP+FN}=\frac{46}{58}\approx79{,}3\%
\]

**Không áp những con số này cho Semgrep thực tế.** Chúng chỉ minh họa cách đo sau khi có ground truth và matching policy. `TN` chỉ đếm những negative opportunities được khai báo, không phải tất cả dòng code không tạo alert. `NOT_ASSESSED`/scan errors phải được ghi riêng, không tính vào TN.

### 31.1. Không tính recall bằng cách chỉ kiểm alert của chính scanner

Nếu một nhóm chỉ xem 28 alert rồi xác định 23 đúng, họ có thể đo **precision trên alerts đã review**. Họ **không biết 7 FN** nếu chưa có independent positive cases. Quy trình tốt có review bảo mật hoặc test fixture độc lập để tìm những lỗi scanner bỏ sót.

## 32. False positives: phân tích nguyên nhân thay vì suppress hàng loạt

Các loại FP thường gặp của structural rules:

1. **Pattern quá rộng:** `$CLIENT.getForObject` match cả HTTP client không chứa untrusted destination.
2. **Guard nằm ở nơi khác:** input đã được allowlist/normalized trước lời gọi.
3. **Constant/literal:** command/query/destination không do caller kiểm soát.
4. **Library type mismatch:** method cùng tên nhưng thuộc một type khác.
5. **Mã chỉ dùng cho tests/demo:** rule chạy trên sample cố ý chứa ví dụ lỗi.
6. **Framework semantics:** path hoặc request body đã qua một mapper sanitizer thực sự có hiệu lực.

**Quy trình triage:** đọc source–sink và guard; xác minh build/route; nếu cần test behavior trên fixture; kết luận **TRUE_POSITIVE, FALSE_POSITIVE, NEEDS_REVIEW hoặc NOT_ASSESSED** theo policy. Không dùng việc “không tái hiện vì token hết hạn” làm chứng minh false positive.

### 32.1. Chỉnh rule hay tạo exception?

| Tình huống | Hành động ưu tiên |
|---|---|
| FP lặp lại trên pattern có thể mô tả chính xác hơn | Cải thiện rule kèm regression tests |
| FP chỉ ở một module có wrapper đã xác minh | Scope-limited exception/review, không loại cả repo |
| Finding đúng nhưng remediation chưa hoàn thành | Giữ ticket và owner/SLA; không gọi false positive |
| Rule thiếu model framework | Ghi gap, điều chỉnh rule/taint/CodeQL model |
| Scanner output thay sau ruleset upgrade | Rule migration triage, không tự coi lỗi code mới |

**Đừng dùng `nosemgrep` hoặc loại trừ file chỉ để dashboard xanh.** Suppression có lý do hợp lệ phải có reviewer, phạm vi hẹp, bằng chứng và ngày xem lại.

## 33. False negatives: phát hiện bằng testing có chủ đích

Một rule `res.redirect(req.query.$PARAM)` có thể bỏ sót:

```javascript
// Mẫu source/flow tương đương nhưng không match direct-only.
const destination = req.query.next;
res.redirect(destination);

const { next } = req.query;
res.redirect(next);

const destinationFromBody = request.body.redirectTo;
response.redirect(destinationFromBody);
```

Nguyên nhân FN có thể là **khác shape, alias, scope, interprocedural flow, parser, exclusions hoặc guard model**. Thêm tất cả patterns tùy tiện có thể làm FP tăng nhanh. Quy trình:

1. Ghi case ID và con đường bị bỏ sót.
2. Xem đó có thuộc phạm vi rule đã tuyên bố hay không.
3. Nếu có, thêm positive test rồi cải tiến rule.
4. Nếu không phù hợp với structural matching, chuyển sang taint/CodeQL/custom integration test.
5. Báo coverage gap và residual risk, không tự gắn rule `100% complete`.

**FN quan trọng hơn về bảo mật khi nó nằm trên API nhạy cảm**, nhưng không có nghĩa bỏ kiểm soát FP. Chọn ngưỡng theo data classification, criticality và khả năng reviewer.

## 34. Quản lý scope và exclusions có kiểm soát

Một số team muốn loại `vendor` hoặc generated files để scan nhanh. Điều này có thể hợp lý nếu có chính sách dependency/generated-code scanning riêng, nhưng không được loại code ứng dụng vì quá nhiều alerts.

```yaml
rules:
  - id: js.express.review-direct-user-redirect
    languages: [javascript, typescript]
    severity: WARNING
    message: Review user-derived redirect destinations.
    pattern-either:
      - pattern: res.redirect(req.query.$FIELD)
      - pattern: res.redirect(req.body.$FIELD)
    paths:
      exclude:
        - "vendor/**"
        - "**/*.generated.js"
```

**Lưu ý:** `paths.exclude` ở đây giới hạn nơi rule được áp theo logic khớp đường dẫn, nhưng CLI/config repository vẫn có thể có include/exclude ở tầng khác. Cần xem **coverage thực** sau scan. Không dùng glob overly broad như `src/**` nếu bỏ toàn bộ code business. Các file do generator tạo nhưng **được chỉnh tay hoặc xử lý security-sensitive data** vẫn cần policy rõ.

## 35. Kết nối rule tests và CI/CD

Một pipeline đúng nên có các lớp:

```mermaid
flowchart TD
    A["PR source SHA + ruleset revision"] --> B["Validate Semgrep YAML + rule tests"]
    B --> C{"Rule syntax/tests đạt?"}
    C -- "Không" --> X["BLOCKED: rule quality failure"]
    C -- "Có" --> D["Semgrep scan đúng source và scope"]
    D --> E{"Scanner hoàn thành + report hợp lệ?"}
    E -- "Không" --> Y["BLOCKED: scan incomplete"]
    E -- "Có" --> F["Normalize findings + baseline + triage"]
    F --> G{"New blocking security finding?"}
    G -- "Có" --> H["FAIL / mandatory review"]
    G -- "Không" --> I["PR gate PASS theo policy"]
    I --> J["Build immutable artifact + deploy staging"]
    J --> K["CodeQL bổ sung + ZAP/API regression tests"]
    K --> L["Release gate: risk + runtime evidence"]
```

**Rule tests** phải chạy khi chỉnh rule YAML hoặc khi nâng Semgrep version, không chỉ chạy khi thay application code. **Scan failure** phải tạo `BLOCKED`, không chuyển thành `PASS` vì report rỗng. PR có thể quét code bằng Semgrep, trong khi CodeQL full scan và ZAP runtime gate chạy pre-merge/staging tùy ngân sách và policy.

## 36. YAML minh họa hợp đồng pipeline (không phải cấu hình CI chạy ngay)

```yaml
# Pseudocode để minh họa, KHÔNG phải syntax GitHub/GitLab/Jenkins.
workflow: custom-semgrep-security-rules
stages:
  - name: checkout
    require_exact_source_sha: true
    output: [source_sha]
  - name: validate_rules
    tool: Semgrep
    tasks: [validate_rule_schema, run_ruleid_ok_tests]
    require_pinned_version: true
    on_error: BLOCKED
  - name: scan
    tool: Semgrep
    config_ref: approved-security-ruleset
    require_scope_manifest: true
    output: [json_report, scan_status, tool_version, source_sha]
    on_failure_or_partial: BLOCKED
  - name: triage
    inputs: [new_findings, approved_baseline, review_records]
    require_evidence_and_owner_for_exceptions: true
  - name: pr_gate
    fail_on_confirmed_new_blocking_findings: true
    hold_on_unresolved_high_risk: true
  - name: verify_runtime
    tools: [CodeQL, OWASP_ZAP, api_regression_tests]
    staging_only: true
    require_artifact_digest_match: true
  - name: audit
    outputs: [scan_manifest, finding_decisions, policy_revision]
```

Để dùng thật, cần implement lệnh, access controls, parser/validators, runner, secret handling, report upload và policy evaluator. Việc gõ `on_failure_or_partial: BLOCKED` trong YAML không tự khiến nền tảng CI hiểu hoặc thực thi yêu cầu.

### 36.1. Tách policy chặn khỏi việc tool chạy thành công

- **Tool health PASS, alerts có mặt:** policy/triage quyết định findings nào chặn.
- **Tool health PASS, không có alerts trong scope:** không có findings theo ruleset đã chạy, **không chứng minh mọi lỗ hổng đã biến mất**.
- **Tool health FAIL/coverage thiếu:** `BLOCKED`; không gắn `0 vulnerabilities`.

Không dùng `semgrep ... || true` để che scanner crash mà chưa có cơ chế kiểm output. Nếu muốn cho phép review-only rule, cấu hình policy của gate phù hợp và vẫn giữ **scan health** bắt buộc.

## 37. Diff-aware scan và baseline khi kho mã có nhiều lỗi tồn đọng

Một kho mã legacy có thể đã có rất nhiều alerts. Chiến lược:

1. Chạy **full Semgrep scan** trên một commit mốc xác định, lưu ruleset/scope/report hash.
2. Triage legacy findings theo owner, impact, confidence, SLA; baseline **không mặc nhiên accepted risk**.
3. Với PR, chạy full hoặc diff-aware scan phù hợp, chặn **newly introduced blocking findings**.
4. Theo dõi ruleset upgrades: alert mới do thêm rule **newly detected** khác với code PR mới tạo lỗi.
5. Chạy full scan main định kỳ và debt burndown; không tự reset baseline sau mỗi merge.

```bash
# Thí dụ khi Semgrep CLI version hỗ trợ --baseline-commit
# và checkout có đủ Git history để xác định merge-base.
semgrep scan \
  --config rules/security/ \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Diff-aware scan** tập trung báo thay đổi, không thay full scan hoặc security review code cũ được PR làm reachable. Nếu `<MERGE_BASE_SHA>` không tồn tại trong shallow checkout, phải sửa CI preflight thay vì giả định scan không có findings.

## 38. Quy tắc custom phải có “sổ tay vận hành”

Mỗi rule có thể được duy trì như một đơn vị sản phẩm nội bộ:

| Trường | Nên chứa |
|---|---|
| Rule ID | `js.express.direct-query-redirect` |
| Purpose | Review direct query-derived redirects |
| Scope | JS Express route shapes, không bao quát mọi alias/flow |
| Owner | AppSec + chủ sở hữu stack |
| References | CWE/OWASP hoặc design policy, không thay proof |
| Positive fixtures | Dạng request input → redirect cần bắt |
| Hard negative fixtures | Constant paths và validated helper đã review |
| Known false negatives | Bracket access, alias, helper, dataflow |
| Alert message | Phải nêu action, không khẳng định exploit khi chưa review |
| Confidence expectation | Pattern may be suspicious, needs validation |
| CI classification | Review-only trước khi đủ precision để chặn |
| Review triggers | Semgrep upgrade, Express API changes, codebase refactor |

**Không đưa rule rộng mới viết thẳng vào blocking gate trên hàng nghìn repository**. Bắt đầu ở review/report-only, đo TP/FP/FN trên dữ liệu đại diện, xem thời gian triage và nâng mức enforcement có kiểm soát.

## 39. Bài thực hành A: viết rule phát hiện redirect request body

**Đề bài:** API nhận `req.body.returnUrl` rồi gọi `res.redirect` trực tiếp. Viết rule cho JavaScript và tạo positive/negative tests.

```javascript
app.post("/continue", (req, res) => {
  // Cần review: body client quyết định destination.
  res.redirect(req.body.returnUrl);
});

app.get("/dashboard", (req, res) => {
  // Hợp lệ: literal path do server quyết định.
  res.redirect("/dashboard");
});
```

**Yêu cầu:**

1. Chọn tên rule ID rõ ràng và giữ ổn định.
2. Dùng `pattern` hoặc `pattern-either` nếu muốn bao gồm query.
3. Viết `ruleid` cho case body và `ok` cho literal path.
4. Nêu ít nhất **ba FN có thể xảy ra** khi input đi qua biến hoặc helper.
5. Nêu vì sao rule chỉ là **review candidate** chứ không chứng minh open redirect.

### 39.1. Hướng giải

```yaml
rules:
  - id: js.express.review-body-redirect
    languages: [javascript]
    severity: WARNING
    message: Review request body used directly as redirect destination.
    pattern: res.redirect(req.body.$FIELD)
```

Test fixture:

```javascript
// ruleid: js.express.review-body-redirect
res.redirect(req.body.returnUrl);

// ok: js.express.review-body-redirect
res.redirect("/dashboard");
```

**FN dự kiến:** `const x=req.body.returnUrl; res.redirect(x)`, call qua `safeRedirect(req.body.returnUrl)` có implementation không an toàn, hoặc tên biến `response/request` khác. Nên bổ sung test, không xem một pass là đủ.

## 40. Bài thực hành B: thiết kế rule Java Spring đúng phạm vi

**Đề bài:** Tìm **HTTP command execution trực tiếp** tại `@PostMapping`, sau đó phân biệt với tìm mọi sink trong service.

Mã giả lập:

```java
@PostMapping("/maintenance/run")
public String run(@RequestParam String operation) throws Exception {
    // Không dùng code này trong môi trường thật.
    Runtime.getRuntime().exec(operation);
    return "ok";
}

public void runInternalMaintenance() throws Exception {
    Runtime.getRuntime().exec("echo synthetic");
}
```

**Yêu cầu:**

1. Viết handler-centric rule dùng `pattern-inside` và `pattern`.
2. Viết sink-centric rule `Runtime.getRuntime().exec($CMD)`.
3. Giải thích vì sao hai rule có coverage và FP khác nhau.
4. Chỉ ra service-method với input từ controller có thể bị handler-centric rule bỏ sót.
5. Nêu cách sửa gốc: chọn operation ID server-side và kiểm soát argument, không dùng shell command do client cung cấp.

### 40.1. Hướng giải tóm tắt

Handler-centric rule ở phần 13; sink-centric ở phần 12. Không tự gọi mọi match là `command injection confirmed`. Sau static review, viết unit/API tests trên lab để chứng minh **operation IDs được allowlist** và user không thể điều khiển command structure.

## 41. Bài thực hành C: phân loại alert và quyết định CI

Một PR có các tín hiệu giả định:

| Finding | Bằng chứng | Trạng thái hợp lý |
|---|---|---|
| `F1` Semgrep: `res.redirect(req.query.next)`; helper không được gọi | Direct pattern match, chưa biết preconditions | NEEDS_REVIEW |
| `F2` Java `executeQuery($L+$R)` nhưng hai chuỗi là literal allowlisted | Code review xác nhận không có untrusted value | FALSE_POSITIVE theo invariant injection |
| `F3` `Runtime.exec` nhận biến từ `@RequestParam`, route reachable | Có source–sink rõ, chưa kiểm sandbox | HIGH_CONFIDENCE/review khẩn |
| `F4` API Alice đọc marker Carol trên staging đúng build | Runtime impact được xác minh | CONFIRMED; có thể FAIL theo policy |
| `F5` CodeQL database lỗi; report rỗng | Không có scan evidence | BLOCKED |
| `F6` Semgrep rule test fail sau ruleset change | Rule quality invalid | BLOCKED rule promotion |

**Nhiệm vụ:** nêu security invariant, reviewer, fix hoặc follow-up, phạm vi test cần bổ sung cho mỗi case; phân biệt **finding triage status** với **CI gate status**. `F4` là BOLA runtime evidence dù rule Semgrep đơn giản có thể không nhận ra. `F5/F6` không là `PASS` vì output rỗng.

### 41.1. Không dùng severity label thay confidence và impact

Một pattern rule đặt `ERROR` chỉ khiến alert được ưu tiên; nó không tự chứng minh được source do attacker kiểm soát, dataflow reachable hay impact nghiệp vụ. Với trường hợp chưa chắc chắn, quyết định `NEEDS_REVIEW` phải có owner và deadline thay vì âm thầm PASS. Nếu ruleset mới gây nhiều FP, **điều chỉnh rule/test và policy** có review, không đơn giản bỏ luôn lớp rủi ro khỏi gate.

## 42. Gherkin cho kiểm thử quy tắc và hành vi runtime

```gherkin
Feature: Semgrep structural rules cho API có rủi ro

  Scenario: Phát hiện redirect nhận trực tiếp query parameter
    Given một rule Semgrep review res.redirect nhận req.query field
    And JavaScript fixture có res.redirect(req.query.next)
    When chạy rule tests với Semgrep version đã pin
    Then finding được match tại call site đó
    And rule test không phụ thuộc input mạng hoặc browser

  Scenario: Không báo redirect dùng path constant
    Given test fixture có res.redirect("/dashboard")
    When chạy rule js.express.direct-query-redirect
    Then không có match từ rule direct-query đối với dòng đó

  Scenario: Phát hiện thay đổi rule gây regression test
    Given một rule YAML đã có positive và hard-negative fixtures
    And PR thay rule khiến positive fixture không còn match
    When CI chạy Semgrep test
    Then rule-validation job thất bại
    And rule không được promote vào blocking ruleset

  Scenario: Không kết luận mọi SQL Injection từ một pattern direct-call
    Given rule chỉ match Statement.executeQuery với concatenation trực tiếp
    And một service xây query trong biến trung gian
    When scan không báo dòng executeQuery của service
    Then kết quả được ghi là giới hạn detection của rule
    And reviewer xem xét taint/dataflow analysis bổ sung

  Scenario: Semgrep alert BOLA không thay integration authorization test
    Given Alice và Carol có dữ liệu đơn hàng tổng hợp thuộc hai tenant
    And API có route GET theo order ID
    When API negative test gọi tài nguyên Carol với phiên Alice
    Then response không được chứa marker riêng của Carol
    And việc Semgrep không báo không đủ để bỏ qua kiểm thử đó

  Scenario: Scanner thiếu coverage không được đánh dấu PASS
    Given custom ruleset có các Java và JavaScript rules bắt buộc
    And scanner không parse được module Java
    When CI thu report scan với không có alert từ module Java
    Then phần module đó được ghi BLOCKED hoặc NOT_ASSESSED
    And gate không tự coi module an toàn

  Scenario: Fix được xác minh trên đúng bản staging
    Given issue SQLi có fix dùng parameter binding ở source commit c2
    And staging đang chạy image digest của commit c1
    When OWASP ZAP hoặc API test không tái hiện cảnh báo
    Then runtime verification của c2 được ghi BLOCKED
    And finding không được đóng FIXED_VERIFIED cho c2
```

Gherkin là **điều kiện nghiệm thu**, không tự chạy nếu thiếu test step definitions, fixture code, Semgrep CLI, API client và quyền staging. Các tests tĩnh **không cần** thực thi nguy hiểm; chỉ phân tích source. Các tests động phải giới hạn môi trường và dữ liệu theo thỏa thuận.

## 43. Những lỗi thường gặp khi tự viết Semgrep rules

| Vấn đề | Biểu hiện | Cách sửa |
|---|---|---|
| YAML thụt lề sai | Rule không parse | Validate YAML/config trước scan |
| Chọn ngôn ngữ sai | Không tìm code có thể match | Test JS/TS/Java riêng |
| Quên `$` ở metavariable | Match literal identifier, ít hoặc không phát hiện | Review pattern và fixture |
| Dùng `patterns` thay `pattern-either` | AND nhầm các nguồn query/body | Phân biệt AND/OR và test |
| `pattern-inside` quá cứng | Không match handler ngoài shape đã viết | Thêm variants, hoặc mở rộng scope |
| Dùng `metavariable-regex` theo tên field | Bỏ field do business dùng tên khác | Test hạ tầng, ghi known FN |
| `pattern-not` quá rộng | Những ca nguy hiểm biến mất | Kiểm tra hard positives sau khi suppress |
| Tưởng pattern là taint flow | Bỏ biến trung gian/helper | Dùng taint/CodeQL hoặc review |
| Không có hard negatives | FP bùng nổ trên repository lớn | Tạo negative fixture có guard đúng |
| Nhận mọi sink match là exploit | Severity/risk bị thổi phồng | Xác minh source, guard, impact |
| Thay ruleset không theo version | Không giải thích được alerts mới/mất | Pin version và rule migration |
| Quét code cũ nhưng DAST image khác | Xác minh fix sai bản | Liên kết source SHA, build digest |
| Bỏ lỗi tool bằng `|| true` | CI xanh giả | Chặn khi scan health/coverage thất bại |
| Suppress tất cả findings legacy | Nợ mới không được theo dõi | Baseline có phê duyệt và expiry |

### 43.1. Checklist debug một rule không match

1. Rule YAML **đã qua validate** và file nằm trong `--config` thực được load?
2. Ngôn ngữ `languages` khớp file source và parser version?
3. Code có **đúng cấu trúc cú pháp** như pattern không?
4. Metavariable/ellipsis có bắt đúng argument hoặc statement?
5. `patterns` đang AND các điều kiện không thể đồng thời thỏa?
6. `pattern-inside`/`pattern-not` có vô tình loại kết quả?
7. File bị excluded/ignored, quá lớn, parser error hay scan timeout?
8. Test file `ruleid`/`ok` đang dùng đúng rule ID?
9. Giới hạn thuộc **structural matching** hay do code path khác? Cần taint/CodeQL?
10. Có cần **test trên biến thể nguy hiểm mới** trước khi mở rộng rule không?

## 44. Checklist hoàn thiện trước khi merge rule vào CI/CD

- [ ] Mục tiêu rule là một API rủi ro hoặc security invariant cụ thể, không phải “tìm mọi bug”.
- [ ] Rule ID ổn định, có owner, phạm vi, severity, message và guidance rõ.
- [ ] Có test cho source, sink và các variants nguy hiểm **trong phạm vi**.
- [ ] Có negative/hard-negative tests với code an toàn nhưng trông giống rủi ro.
- [ ] Có giải thích **match nghĩa là gì** và những gì chưa thể kết luận.
- [ ] Dùng `pattern` cho một shape, `pattern-either` cho OR, `patterns` cho AND phù hợp.
- [ ] `pattern-inside` giới hạn đúng vùng, không để mất helper/service paths không được khai báo.
- [ ] `metavariable-regex` được kiểm thử với tên/biểu thức ngoài mẫu điển hình.
- [ ] Không suppress bằng `pattern-not`/`pattern-not-inside` khi chưa xác minh guard.
- [ ] Kiểm tra FP/FN trước khi nâng rule từ review-only lên blocking.
- [ ] False positives có evidence/owner/scope và ngày xem lại; không dùng suppression tràn lan.
- [ ] Không xem `Severity: ERROR` là CVSS Critical hoặc exploit confirmed.
- [ ] Semgrep scan/test chạy trên tool version và ruleset commit được pin.
- [ ] YAML/schema và parser validation được thực hiện trước scan full.
- [ ] Rule tests `ruleid`/`ok` chạy trong CI khi đổi ruleset.
- [ ] Không dùng test snippets có credentials hoặc dữ liệu khách hàng thật.
- [ ] Source SHA, scan scope, includes/excludes, tool version và report hash được lưu.
- [ ] Scanner failure/partial/invalid report làm `BLOCKED`, không tạo PASS.
- [ ] Khi dùng baseline, newly introduced khác newly detected do rule upgrade.
- [ ] Với flow phức tạp, đã xem xét Semgrep taint hoặc CodeQL dataflow.
- [ ] Với BOLA/business logic, có API tests theo owner/tenant và side-effect oracle.
- [ ] Với XSS/CORS/redirect, browser/DAST test có context, scope và marker vô hại.
- [ ] ZAP chỉ chạy trên staging được phê duyệt; active scan có giới hạn và cleanup.
- [ ] Fix được xác minh trên đúng source/build/artifact digest và môi trường.
- [ ] Security gate có lý do PASS/FAIL/NEEDS_REVIEW/BLOCKED và audit evidence.
- [ ] Rule changes được review độc lập, không cho PR tự nới rule để bỏ qua finding.
- [ ] Metrics theo dõi TP/FP/FN, reviewer time, rule drift và coverage theo module.

## 45. Tổng kết

**Viết quy tắc so khớp mẫu cho API có rủi ro** với Semgrep bắt đầu từ một **hành vi cần review** và **security invariant** rõ ràng. Sử dụng `pattern` và metavariables để nhận dạng syntax, `pattern-either` cho lựa chọn OR, `patterns` cho điều kiện AND, `pattern-inside` để giới hạn ngữ cảnh, và các bộ lọc/loại trừ **chỉ khi có bằng chứng và tests**. Mỗi rule cần positive/hard-negative fixtures, giải thích FP/FN, phạm vi phát hiện và reviewer guidance — không đánh đồng một sink match với lỗ hổng đã khai thác.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep** giúp phát hiện các callsite nguy hiểm sớm trong PR; **CodeQL** có thể bổ sung truy dấu source–sink phức tạp; **OWASP ZAP và API/browser tests** giúp xác minh hành vi của ứng dụng đang chạy. Pin versions, bảo vệ ruleset, kiểm tra scan health/coverage, xử lý false positives có trách nhiệm và đưa rules vào CI/CD bằng gate dựa trên rủi ro thực. **Một quy tắc tốt không chỉ “báo được”, mà còn được kiểm thử, giải thích được, không che lấp false negatives và giúp lập trình viên sửa đúng nguyên nhân gốc thay vì làm scanner im lặng.**
