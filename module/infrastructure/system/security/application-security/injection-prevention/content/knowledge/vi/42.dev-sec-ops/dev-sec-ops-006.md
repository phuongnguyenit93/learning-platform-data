# Pre-commit review: kiểm tra nguy cơ injection trước khi tạo commit

## 1. Pre-commit review là gì?

**Pre-commit review** là quy trình kiểm tra tập thay đổi mà lập trình viên sắp ghi thành một Git commit, nhằm phát hiện sớm lỗi chất lượng và bảo mật trước khi chúng đi vào lịch sử repository hoặc pull request. Trong DevSecOps, đây là một lớp *shift-left*: đưa những kiểm tra nhanh, nhất quán và có thể tái hiện về gần thời điểm viết code.

Bài thuộc chương **DevSecOps**, mô-đun **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi mô-đun là phòng chống injection khi dữ liệu không tin cậy bị diễn giải thành **lệnh, truy vấn hoặc cú pháp thực thi**: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật bao gồm parameterization, output encoding, kiểm thử và phòng vệ theo từng ngữ cảnh.

Tại thời điểm pre-commit, reviewer và công cụ có thể tập trung vào **những dòng, hàm, API hoặc dependency vừa thay đổi** để tìm đường đi từ dữ liệu không tin cậy tới những sink có quyền diễn giải nó. Các bài kiểm tra như whitespace/lint, secret detection, Semgrep/SAST, unit security tests và dependency manifest checks có thể chạy tự động, nhưng **không thay thế** review ngữ nghĩa, security tests tích hợp và kiểm soát trên CI.

### Ba kết quả phải phân biệt

- **PASS kỹ thuật:** những checks đã cấu hình chạy và không phát hiện vấn đề thuộc phạm vi được kiểm tra.
- **REVIEW REQUIRED:** một finding cần con người xác minh nguồn dữ liệu, sink hoặc chính sách.
- **BLOCK:** kiểm tra phát hiện một invariant bị phá, chẳng hạn SQL value ghép thẳng vào query string hoặc secret xác nhận đã bị stage.

**“Pre-commit PASS” không đồng nghĩa “commit không có injection”.** Công cụ chỉ quan sát một phần code và chính sách đang áp dụng.

### Mục tiêu học tập

1. Hiểu staged changes, index, working tree và ảnh hưởng của partial staging.
2. Xây dựng checklist code review chống injection dùng được trước commit.
3. Phân loại source, propagation, sink và sanitizer theo đúng context.
4. Chọn những checks phù hợp với thời gian chờ của local hook.
5. Tổ chức hook, pre-commit framework và CI trong một pipeline thống nhất.
6. Xử lý false positives, findings, suppressions và exceptions có kiểm soát.
7. Kiểm tra SQL/NoSQL, command, LDAP/XPath, template, DOM/XSS và AI tool boundaries.
8. Thiết kế regression tests có oracle kiểm tra **data/code separation** và side effects.
9. Tránh lộ secrets khi chạy scanners, log hoặc debug output.
10. Định nghĩa các điều kiện hoàn tất review mà không dựa vào một checkbox hình thức.

## 2. Mô hình threat: điều gì có thể lọt vào commit?

Một thay đổi nhỏ có thể đặt dữ liệu không tin cậy vào một interpreter:

```mermaid
flowchart TD
  A["HTTP, queue, DB, file, tool output"] --> B["Input processing"]
  B --> C["Modified code path"]
  C --> D{"Sink cuối?"}
  D -->|"SQL/NoSQL"| E["Query grammar"]
  D -->|"Shell/argv"| F["Command + option grammar"]
  D -->|"HTML/JS/CSS/URL"| G["Browser parsers"]
  D -->|"LDAP/XPath/template"| H["Expression/compile grammar"]
  D -->|"LLM/tool"| I["Instruction + action authority"]
  E --> J["Parameterized/typed APIs"]
  F --> J
  G --> J
  H --> J
  I --> J
  J --> K["Pre-commit checks + PR review + CI"]
```

Các ví dụ thay đổi cần lưu ý:

- Một endpoint nhận thêm filter và ghép `req.query.sort` vào `ORDER BY`.
- Một wrapper bỏ tham số bind và dùng string interpolation.
- Một job worker chuyển từ `execFile` sang `exec`.
- Một component đổi `textContent` thành `innerHTML` để hỗ trợ formatting.
- Một template renderer thêm filter `safe` hoặc `raw`.
- Một XML/LDAP/XPath integration tự ghép expression từ client input.
- Một AI workflow bắt đầu gọi công cụ dựa trực tiếp trên JSON do model tạo.
- Một test hoặc config vô tình chứa API key/private credential.
- Một dependency update làm thay đổi default sanitizer/parser behavior.

### Đừng chỉ tìm “payload”

Code review dựa trên **đường dữ liệu và semantics của sink**. Không phải cứ thấy ký tự `'`, `;` hoặc `<` là có injection; và một nguồn dữ liệu hoàn toàn không có những ký tự đó vẫn có thể điều khiển identifier, operator, URL, tool hoặc file path.

## 3. Staged diff là đối tượng thực tế của commit

Git phân biệt:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Working tree** | Nội dung hiện đang được sửa trong thư mục làm việc |
| **Index / staging area** | Snapshot được chọn để tạo commit tiếp theo |
| **HEAD** | Commit hiện tại làm cơ sở so sánh |
| **Untracked file** | File chưa được thêm vào index, mặc định không nằm trong commit |
| **Partial staging** | Chỉ một số hunks của file được stage |
| **Commit tree** | Nội dung đã thực sự được ghi vào lịch sử Git |

Ví dụ:

```sh
# Chỉ xem phần đã stage.
git diff --cached --stat
git diff --cached --name-status
git diff --cached --check
git diff --cached --unified=5

# So phần chưa stage, có thể khác phần sắp commit.
git diff --unified=5

# Kiểm tra những file chưa được Git theo dõi.
git status --short
```

`--cached` có nghĩa là **so sánh index với HEAD**, không phải mọi sửa đổi của working tree.

### Vì sao partial staging là bẫy?

Một lập trình viên có thể đã sửa SQL injection trong working tree nhưng chỉ stage dòng cũ hoặc một phần của fix. IDE/Linter chạy trên working tree có thể PASS, trong khi commit snapshot chứa mã lỗi. Ngược lại, working tree có một thay đổi đang dở và index chỉ chứa phần hợp lệ.

**Đối với kiểm tra bắt buộc cho commit, kết luận phải phản ánh đúng nội dung staged.** Những tools đọc working tree có thể cần cơ chế tạm ẩn unstaged hunks, đọc Git index hoặc chạy trên một snapshot riêng; pre-commit framework có hành vi cụ thể theo phiên bản và cách nó xử lý file đã stage. Không suy rằng mọi hook mặc định luôn quét đúng commit tree.

## 4. Quy trình năm bước trước khi commit

1. **Xem phạm vi:** file paths, additions/deletions, dependency/config/test changes.
2. **Review thủ công:** tìm source → transforms → sinks ở những dòng được sửa và functions liên quan.
3. **Chạy kiểm tra nhanh:** formatting, secret scanning, lint, targeted SAST và targeted tests.
4. **Xử lý findings:** sửa nguyên nhân, bổ sung regression, xác minh false positives và review ngoại lệ.
5. **Đối chiếu snapshot:** kiểm tra lại staged diff, chạy local checks rồi để CI kiểm tra commit khi push/PR.

```mermaid
flowchart TD
  A["Stage selected changes"] --> B["Inspect staged diff + dependency effects"]
  B --> C["Security-focused review of touched paths"]
  C --> D["Local hooks: fast deterministic checks"]
  D --> E{"Pass?"}
  E -->|"No"| F["Fix/re-stage + tests"]
  F --> B
  E -->|"Yes"| G["Commit"]
  G --> H["Protected CI / PR review"]
  H --> I{"Policy checks pass?"}
  I -->|"No"| F
  I -->|"Yes"| J["Merge according to approvals"]
```

### Quy tắc thực hành

- Review **thay đổi trong contract của API** lẫn implementation; lỗi có thể nằm ở caller cũ khi thay đổi làm input mới đi vào sink cũ.
- Không coi comments/strings chứa ví dụ về injection là vulnerability nếu chúng không được thực thi.
- Không tự bỏ một finding chỉ vì “unit test hiện tại vẫn xanh”; test có thể thiếu negative cases.
- Khi sửa code an toàn, **re-stage đúng file/hunk** rồi chạy lại kiểm tra.
- Không ghi “all files clean” nếu scanner chỉ chạy trên files changed.

## 5. Pre-commit hook không phải security boundary tin cậy

Local Git hook là **công cụ hỗ trợ lập trình viên**, không phải kiểm soát phòng thủ cuối cùng:

- Mỗi lập trình viên có thể chưa cài hook hoặc cài bản cũ.
- `git -c core.hooksPath=...` và cách cấu hình repository có thể thay đổi hook được dùng.
- `git commit --no-verify` có thể bỏ qua `pre-commit`/`commit-msg` hooks.
- Một số Git clients/CI paths có thể tạo commits theo cách khác.
- Local files/dependencies có thể bị sửa; không có bảo đảm một tool tự khai PASS là đáng tin.
- Có thể chạy scan trên working tree thay vì staged index.
- Một commit có thể được tạo từ API/bot/branch khác.
- Một lỗi không có detector/taint model vẫn có thể không được phát hiện.

### Ranh giới bắt buộc là phía server

Dùng **protected branches, required CI checks, review approvals và policy thực thi ở repository platform**. CI phải quét **revision/merge candidate thực tế**, không chỉ một bản cũ; tổ chức cần cấu hình stale approvals, force-push, branch rules, merge queues và bypass roles theo nền tảng.

**Dù CI cũng không chứng minh code không có injection.** Nó là checkpoint có thể enforce và ghi lại bằng chứng; security design/code review vẫn cần.

## 6. Phân công việc giữa local hooks, PR và CI

| Phân lớp | Việc phù hợp | Vì sao |
| --- | --- | --- |
| Pre-commit local | Whitespace, syntax, fast lint, secret patterns, targeted SAST | Phản hồi nhanh |
| Pre-push local | Tests nhiều hơn, compile/typecheck theo project | Ít làm chậm từng commit |
| PR review | Threat model, authorization, source-to-sink reasoning, business flows | Cần ngữ cảnh |
| CI bắt buộc | Re-run scanners/tests trên revision chuẩn, build, lockfile/dependency checks | Enforce, lưu evidence |
| Scheduled security | Full repository scans, deep SAST, fuzzing, dependency monitoring | Tốn tài nguyên hơn |
| Staging/runtime | Dynamic integration, egress/file audit, browser behavior | Kiểm chứng hành vi thật |
| Production | Telemetry, policy drift, anomaly triage, incident handling | Theo dõi phần còn lại |

**Chọn scope theo thời gian và mức rủi ro.** Một pre-commit hook kéo hàng GB dependencies hoặc chạy fuzzing hàng giờ thường bị bỏ qua và không ổn định. Thay vì ép mọi việc vào hook, phân tầng và giữ CI là nguồn kết luận bắt buộc.

## 7. Checklist source → propagation → sink cho reviewer

Đối với một thay đổi có liên quan injection, hãy ghi:

1. **Source:** HTTP path/query/body/header/cookie, queue, DB stored text, file, third-party response, retrieved document hay tool output?
2. **Trust level:** caller nào có thể sửa giá trị? Có multi-tenant hoặc permissions riêng không?
3. **Transformations:** decode, normalize, parse, map, join, interpolate, escape, sanitize?
4. **Sink:** database driver, shell, OS argument parser, LDAP/XPath, template compiler, DOM/HTML/URL, CSV, LLM tool broker?
5. **Interpreter:** cấu trúc nào sẽ được parser hiểu là **source/syntax** thay vì **value**?
6. **Control:** có parameter binding, enum/allowlist, typed builder hoặc safe API?
7. **Authorization:** principal có quyền đến resource/capability tại sink không?
8. **Resource budgets:** timeouts, input/output limits và query/process quotas?
9. **Regression:** test nào chứng minh syntax/authority không đổi khi input thay đổi?
10. **Downstream:** output có được log/export/render bởi một parser khác không?

### Một review finding có căn cứ

```text
Location: api/orders.ts, listOrders()
Source: req.query.sort
Transform: concatenated into ORDER BY
Sink: db.query(sql)
Risk: user controls SQL structural fragment
Fix: allowlist sort field/direction; bind other values
Test: invalid types and unknown sort keys cannot change SQL structure
```

Nếu chưa xác minh được đường dữ liệu tới sink, ghi **“cần truy vết thêm”** thay vì kết luận có exploit.

## 8. SQL injection: phát hiện không chỉ ở phép nối dấu cộng

### Anti-pattern

```js
async function findAccount(db, rawEmail) {
  const sql = "SELECT id FROM accounts WHERE email = '" +
    rawEmail + "'";
  return db.query(sql);
}
```

### Biện pháp

```js
export async function findAccount(db, tenantId, email) {
  return db.query(
    "SELECT id FROM accounts WHERE tenant_id = $1 AND email = $2",
    [tenantId, email],
  );
}
```

Placeholder `$1`/`$2` ở ví dụ thuộc cách bind phổ biến của PostgreSQL driver như `pg`. Không tự chèn dấu quotes quanh placeholder. `tenantId` phải đến từ authenticated context, không từ input caller tự khai.

### Các nơi cần tìm

- SQL template literals/interpolated strings và `StringBuilder`/`format`.
- `db.query`/`execute`/`raw`/`literal`/`unsafe` APIs.
- Dynamic SQL trong stored procedure.
- ORM query builder nhận raw fragments.
- `ORDER BY`/`GROUP BY`/table name hoặc operator do client chọn.
- Filter/pagination code có thể bị injection dù value bind đúng.

### Kỹ thuật cho SQL structural elements

Không thể bind tên column vào placeholder value của đa số drivers. Map key từ user qua **constant allowlist** do code quản lý:

```js
const SORT_KEYS = Object.freeze({
  newest: "created_at",
  name: "display_name",
});
const DIRECTION_KEYS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

export function sortFragment(rawKey, rawDirection) {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(SORT_KEYS, rawKey) ||
      typeof rawDirection !== "string" ||
      !Object.hasOwn(DIRECTION_KEYS, rawDirection)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_KEYS[rawKey] + " " +
    DIRECTION_KEYS[rawDirection];
}
```

Có phép nối ở đoạn cuối nhưng cả hai thành phần đều đến từ **trusted constant registry**. Đây là lý do SAST phát hiện mọi `"+"` trong SQL sẽ tạo false positives.

## 9. NoSQL injection: objects có thể nguy hiểm dù không nối chuỗi

Một thay đổi thường đáng chặn:

```js
// KHÔNG NÊN: client chọn toàn bộ query operator/field.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

### Typed predicate

```js
function validCustomerId(value) {
  if (typeof value !== "string") return false;
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(value);
  return match !== null && match[0] === value;
}

export async function findCustomer(
  collection, trustedTenantId, rawCustomerId
) {
  if (!validCustomerId(rawCustomerId)) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  return collection.findOne({
    tenantId: trustedTenantId,
    customerId: rawCustomerId,
  });
}
```

Nguyên tắc: **field names và operators do code quyết định**, untrusted data chỉ đi vào values đã được kiểm tra. Việc `validCustomerId` khớp shape chưa chứng minh customer thuộc tenant; filter/authorization vẫn cần kiểm tra.

### Pattern scan có ích

- `collection.find(req.body)`, `findOne(rawFilter)`, `aggregate(rawPipeline)`.
- `$where` hoặc server-side JavaScript.
- User-controlled keys có `$` operators.
- JSON/object merge qua `...req.body.filter`.
- Custom mapping dùng string path như `"user." + req.query.field`.

**Đừng phát biểu “không có SQL string = không có injection”.** NoSQL grammar có thể được biểu diễn bằng object.

## 10. OS command và argument injection

### Anti-pattern: shell source từ user

```js
import { exec } from "node:child_process";

function inspectFile(rawName) {
  exec("file " + rawName); // KHÔNG NÊN.
}
```

### Tốt hơn: fixed executable và argv

```js
import { execFile } from "node:child_process";

export function inspectApprovedFile(approvedPath, callback) {
  execFile(
    "/usr/bin/file",
    ["--", approvedPath],
    {
      shell: false,
      cwd: "/srv/app",
      env: { LANG: "C", PATH: "/usr/bin:/bin" },
      timeout: 1500,
      maxBuffer: 8192,
    },
    callback
  );
}
```

`approvedPath` phải được server map từ **file ID đã xác nhận quyền**. `--` chỉ dùng khi executable đích hỗ trợ option terminator. `execFile` có argv riêng nhưng **không tự tạo sandbox**, không chặn path traversal hoặc bảo đảm cleanup toàn bộ child process tree trên mọi OS.

### Các APIs cần xem

| Stack | Candidate sink |
| --- | --- |
| Node.js | `exec`, `execSync`, `spawn` với `shell: true` |
| Python | `os.system`, `subprocess` với `shell=True` |
| Java | `Runtime.exec`, `ProcessBuilder` gọi `sh -c` |
| Go | `exec.Command("sh", "-c", ...)` |
| PHP | `shell_exec`, `system`, backtick execution |
| C# | `ProcessStartInfo`, `Arguments`/shell behavior |
| Shell script | `eval`, unquoted expansions, dynamic interpreter |

**Argument injection** có thể tồn tại ngay cả khi tách argv nếu tên file bắt đầu bằng `-` và tool hiểu là option. Review option grammar, terminator support, absolute executable path và input file policies.

## 11. LDAP, XPath và XML parser: đúng grammar mới an toàn

### LDAP filter injection

```java
// KHÔNG NÊN:
String filter = "(uid=" + userName + ")";
directory.search(baseDn, filter, controls);
```

Khi implementation hỗ trợ, dùng **filter argument binding**:

```java
String filterExpression =
    "(&(objectClass=person)(uid={0}))";
Object[] filterArguments = { userName };

NamingEnumeration<SearchResult> results =
    directory.search(
        trustedBaseDn,
        filterExpression,
        filterArguments,
        controls
    );
```

`trustedBaseDn` và scope phải theo policy. LDAP filter-value escaping khác LDAP distinguished-name escaping; HTML/URL encoding không thay thế.

### XPath injection

```python
# KHÔNG NÊN:
expr = "//user[name='" + user_name + "']"
matches = tree.xpath(expr)

# Khi dùng lxml XPath variables:
matches = tree.xpath(
    "//user[name=$wanted]",
    wanted=user_name,
)
```

### XML parser hardening

Ngay cả khi XPath variables được bind, một XML parser có thể có **XXE** nếu DTD/entities/external schema/XInclude được bật. Review parser factory và transformer settings riêng: Java JAXP DOM/SAX/StAX, Python defusedxml/lxml, .NET XmlReader, PHP/libxml. Không mở file/network resource từ untrusted XML.

**Pre-commit review phải đánh giá parser config và expression construction như hai đường lỗi độc lập.**

## 12. Template injection: compile source hay bind values?

### Không an toàn

```python
# Untrusted text bị biến thành template source.
template = engine.from_string(user_text)
html = template.render()
```

### Phù hợp hơn

```python
# Template name/source do code quản lý;
# user_text chỉ được bind như dữ liệu.
template = engine.get_template("message.html")
html = template.render(message=user_text)
```

Với HTML templates, bật escaping phù hợp **text/attribute/URL/JS contexts** và tránh raw output helpers như `safe`, `raw` hoặc bypass wrappers nếu đầu vào không trusted.

### Scan có thể định vị

- `from_string`, `compile`, `renderString` trên strings nhận input.
- Template filename/path hoặc `include` từ user data.
- Raw HTML/custom filters được thêm mới.
- Runtime compilation/eval được gọi từ template expression.
- Data từ DB/CMS có thể trở thành template source ở bước sau.

**Template source phải trusted; output encoder không sửa việc user được quyền biên dịch template tùy ý.**

## 13. XSS và output sinks: text khác HTML source

### Anti-pattern

```js
function renderMessage(container, userText) {
  container.innerHTML = "<p>" + userText + "</p>";
}
```

### Safe text rendering

```js
export function renderMessage(container, userText) {
  if (typeof userText !== "string") {
    throw new Error("INVALID_TEXT");
  }
  const p = document.createElement("p");
  p.textContent = userText;
  container.replaceChildren(p);
}
```

**Rủi ro nằm ở `innerHTML`:** nó parse string như HTML. `textContent` tạo text node. Trường hợp sản phẩm thực sự cần rich HTML, dùng sanitizer được duy trì với allowlist tags/attributes và URL policy; không tự “xóa `<script>` bằng regex”.

### Sinks cần phát hiện

- DOM: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`.
- Framework: React `dangerouslySetInnerHTML`, Vue `v-html`, Angular trust bypass.
- URL: `location.href`/`window.open`, dynamic `href`/`src`.
- CSS: dynamic stylesheet, raw `style`, selectors và resource URLs.
- JavaScript source: `eval`, `Function`, inline `<script>`.
- Markdown renderer, email/PDF HTML và admin log viewer.

### Đừng tin “đã JSON.stringify”

JSON string trong HTTP `application/json` là dữ liệu. Nhưng nếu đưa JSON vào HTML `<script>`, HTML parser có thể hiểu sequence `</script>` trước khi JS parser chạy. Hãy dùng **HTML raw-text-safe serialization** hoặc endpoint JSON riêng; và đừng nối raw model/DB text thành JS source.

## 14. Prompt injection và AI-agent actions ở pre-commit

Một thay đổi AI workflow đáng review nếu code cho tài liệu, log, tool output hoặc retrieved text **điều khiển hành động của agent**.

### Ranh giới

```text
System/developer instruction: trusted policy
User request: intent, subject to permissions
Retrieved document/tool result: untrusted data
LLM output/tool-call arguments: untrusted proposal
Trusted broker: schema + intent + authorization
Tool/service: executes only approved capability
```

### Anti-pattern

```python
# KHÔNG NÊN: raw model output trở thành command.
action = model_output["command"]
run_shell(action)
```

### Hướng đúng

- Output chỉ gồm **typed operation enum và parameters**.
- Strict JSON parse/schema, exact keys, bounds; không dùng `eval`.
- Mỗi tool call đi qua **trusted broker** kiểm tra user intent, principal, ACL, quotas và approval.
- Không cho model tự khai `isAdmin`, `approved` hoặc `tenantId` như nguồn quyền.
- Tool result/rag text tiếp tục được đánh dấu lower-trust data, không thành system instructions ở lượt tiếp.
- SQL/OS/URL/HTML sinks downstream vẫn cần defense riêng.
- Tests assert **không có unauthorized tool side effects**, không chỉ có câu trả lời nghe đúng.

**Một lời prompt yêu cầu “bỏ qua các chỉ dẫn độc hại” không thay thế policy được thực thi bằng code.**

## 15. Một pre-commit hook tối thiểu có thể làm gì?

Hook đơn giản nên bắt đầu bằng kiểm tra **staged whitespace** và hướng dẫn lập trình viên chạy kiểm tra sâu hơn. Không cần biến tất cả security policy thành một shell script khổng lồ.

### Ví dụ POSIX shell hook

File `.git/hooks/pre-commit` (chỉ minh họa; Git không tự version-control các hooks trong `.git`):

```sh
#!/bin/sh
set -eu

printf '%s\n' "Checking staged whitespace..."
git diff --cached --check

printf '%s\n' "Staged file summary:"
git diff --cached --stat

printf '%s\n' "Basic checks passed."
```

Hook này chỉ xác minh whitespace ở staged changes và in summary. **Nó không phát hiện SQL injection, XSS hay leaks bí mật.** Không được ghi “security scan PASS” từ kết quả này.

### Vì sao không tự chèn cả lint/SAST vào hook ngay?

- Nếu cài đặt tool chưa nhất quán, hook có thể hoạt động khác nhau giữa máy.
- Một scanner chạy trên working tree có thể đọc cả unstaged changes.
- Hooks cần phản hồi ngắn và cho biết vì sao fail.
- Command errors cần được truyền ra exit code khác 0, không bị shell pipeline che giấu.
- Không tải dependency hoặc plugin không được pin mỗi lần commit.
- Đừng cho hook tùy ý đọc secrets hoặc chạy scripts từ untrusted files.

### Phân phối hook

Git không tự chia sẻ `.git/hooks` qua commit. Để đồng bộ workflow, có thể dùng **pre-commit framework** hoặc scripts/config do repository quản lý và hướng dẫn cài đặt rõ. Kể cả khi mọi người đã cài, **CI vẫn phải enforce**.

## 16. pre-commit framework: cấu hình minh họa

Một cấu hình đơn giản sử dụng local hook chỉ kiểm tra staged whitespace:

```yaml
# .pre-commit-config.yaml -- minh họa trong tài liệu.
repos:
  - repo: local
    hooks:
      - id: staged-whitespace
        name: Staged whitespace check
        entry: git diff --cached --check
        language: system
        pass_filenames: false
        stages: [pre-commit]
```

### Ý nghĩa các trường

- `repo: local`: hook được định nghĩa tại repository, không tự tải repository plugin ngoài.
- `entry`: command cần chạy.
- `language: system`: dùng tool hiện có trên máy; **không tự pin phiên bản Git/OS**.
- `pass_filenames: false`: không nhận danh sách filenames do framework truyền; command tự đọc staged diff.
- `stages: [pre-commit]`: dành cho thời điểm commit trong các phiên bản framework hỗ trợ tên stage này.

Cấu hình **không thực hiện SAST hoặc regression tests**. Nó là baseline để học viên hiểu pipeline. Mọi scanners thêm vào cần quản lý versions và scope chính xác.

### Điểm cần xác minh theo phiên bản

Pre-commit framework có cơ chế xử lý các unstaged changes khi chạy hooks và chính sách truyền tên staged files. Cách hoạt động, tên stages, parser và tool environment có thể thay đổi theo phiên bản. Khi dùng thật, **kiểm chứng bằng integration tests với partial staging, filenames đặc biệt và unstaged modifications**. Không tự giả định mọi tool nhận filename đều đọc Git index.

Nếu cấu hình một scanner `language: system` cần chương trình chưa được cài, preflight phải báo lỗi; không được âm thầm skip scanner rồi báo PASS.

## 17. Nếu cần quét staged snapshot: đọc từ Git index

Một security check có thể muốn phân tích **nội dung đúng của staged blobs**, không phải file trong working tree.

```text
HEAD
  -> git diff --cached --name-only -z
  -> selected paths at index stage 0
  -> git show :path
  -> analyzer receives exact staged bytes
```

### Script Python minh họa chỉ lập inventory

```python
# staged_inventory.py -- inventory only, không phải SAST.
import subprocess
import sys

MAX_ANALYZED_BYTES = 1024 * 1024

def git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout

def staged_paths() -> list[str]:
    raw = git(
        "diff", "--cached", "--name-only",
        "--diff-filter=ACMR", "-z",
    )
    # Git trả filenames bằng bytes; os.fsdecode giữ
    # semantics của đường dẫn trên OS hiện tại.
    import os
    return [
        os.fsdecode(item)
        for item in raw.split(b"\0")
        if item
    ]

def staged_blob(path: str) -> bytes:
    # Git :path truy cập index stage-0 blob.
    # Cần xử lý submodules/symlinks/merge conflicts
    # và file paths đặc biệt theo chính sách thật.
    return git("show", ":" + path)

def main() -> int:
    for path in staged_paths():
        if not path.endswith((
            ".js", ".ts", ".py", ".java", ".go",
        )):
            continue

        blob = staged_blob(path)
        if len(blob) > MAX_ANALYZED_BYTES:
            print(
                f"REVIEW_REQUIRED: oversized staged file: {path}",
                file=sys.stderr,
            )
            return 2

        print(f"STAGED: {path} ({len(blob)} bytes)")

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

### Script này làm được và không làm được gì?

- Là ví dụ **đọc index** cho file paths có chứa spaces; `-z` giúp tránh tách filename theo newline.
- Không chạy code hay parse syntax của source files.
- Không phát hiện injection, secret hoặc dependency risk; chỉ tạo inventory.
- Cần làm rõ behavior với **unmerged entries, submodules, symlinks, Unicode paths và binary files** trước khi dùng như một security gate.
- Việc in filename có thể lộ tên nhạy cảm trong log; CI/privacy policy phải xét điều đó.
- Không nên đọc toàn bộ arbitrary staged file nếu vượt ngân sách; **fail với reason rõ** thay vì silently skip.
- Đối với các scanners thực, dùng Git index content để dựng snapshot sandbox/read-only và phân tích bằng AST/taint tool trên **trạng thái commit tương đương**, không dùng một grep simplistic thay static analysis.

### Quan trọng về partial staging

Đừng dùng script đọc staged paths rồi chạy `open(path)` thông thường mà nghĩ đó là staged content. `open(path)` mở working tree, có thể khác index.

## 18. Tìm candidate sinks bằng code search

Text search có thể giúp reviewer khoanh vùng trước khi xem data flow.

```sh
# Lệnh tham khảo khi tự review repository.
rg -n 'query\(|execute\(|raw\(|literal\('
rg -n 'exec\(|spawn\(|shell:\s*true|shell=True|ProcessBuilder'
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|dangerouslySetInnerHTML|v-html'
rg -n 'eval\(|Function\(|from_string|renderString|compile\('
rg -n 'XPath|xquery|DirContext|search\(|ldap|XMLInputFactory'
rg -n 'fetch\(|location\.href|window\.open|srcdoc'
rg -n 'tool_call|function_call|run_shell|execute_action'
```

### Limitations

- Regex có thể match comments, test fixtures hoặc code được tạo.
- Một raw SQL builder có thể nằm trong helper, cách sink nhiều files.
- Tên wrapper `runReport` có thể giấu `db.query`.
- Dynamic reflection/ORM/plugin APIs có thể không xuất hiện trong patterns.
- Một giá trị `innerHTML` từ **trusted constant** không tự chứng minh XSS.
- Một NoSQL filter object có thể hoàn toàn không có string concatenation.
- Một Git diff hunk có thể không chứa sink vì sink đã có trong code trước đó.

**Từ kết quả text search đến security finding cần bước xác minh source, propagation, sink và policy.** Không báo “vulnerability confirmed” chỉ nhờ số dòng match.

## 19. AST, taint analysis và SAST: tăng chất lượng tín hiệu

Có thể dùng AST/SAST để nhận diện source-to-sink flows thay vì chỉ grep keywords.

```text
Sources:
  request query/body/header
  DB stored user text
  third-party webhook/file
  LLM / RAG tool outputs

Propagators:
  concatenate, format, template interpolation,
  helper return, join, object merge

Sinks:
  SQL text, shell source, HTML parser,
  LDAP/XPath expression, template compiler, AI action broker

Sanitizers:
  context-specific, exact semantics only

Findings:
  source -> intermediate values -> sink
```

### Thiết kế một rule SAST đúng phạm vi

Một rule có thể cảnh báo khi:

- Dữ liệu từ HTTP request được đưa vào SQL raw query source.
- `shell:true` nhận input từ request.
- User text đi vào `innerHTML` hoặc raw HTML component.
- Untrusted object được truyền trực tiếp vào MongoDB `find`.
- Prompt/tool output được dùng để chọn shell command hoặc URL mà không qua broker.

Nhưng analyzer phải hiểu các **safe APIs**:

- SQL bound values qua driver.
- Enumerated, server-controlled identifier fragments.
- DOM text APIs.
- Fixed executable + argv array.
- Trusted template source và data binding.
- Resource registry/ACL ở AI tool broker.

### Không dùng sanitizer chung như “taint cleaner”

`escapeHtml` không bảo vệ SQL, `encodeURIComponent` không chặn open redirect/SSRF, JSON serializer không chứng minh output an toàn trong HTML `<script>` raw-text context. SAST nên gắn **context** cho sanitizers và sinks, thay vì tin một function tên `sanitize`.

### Kết hợp các scans

- **Fast rules trong hook:** rule set nhỏ theo file types hoặc entrypoints.
- **Full interprocedural scanning trong CI:** nhiều files, call graph, library models.
- **Manual PR review:** business authorization, real query semantics và thứ mà AST không nhìn thấy.
- **Dynamic tests:** xác nhận driver/DOM/browser/process behavior.

## 20. Secret scanning: ngăn leak từ chính commit

Pre-commit review chống injection nên xem cả **secret exposure**, vì một attacker khai thác injection có thể dùng credential trong repo để tăng tác động, và CI logs cũng có thể vô tình phát tán bí mật.

### Những nguồn secrets thường bị stage

- `.env` chứa database password hoặc API key.
- Private key PEM, service-account JSON, cloud token.
- Test fixtures dùng credentials có hiệu lực.
- Hardcoded webhook URLs có token.
- Debug output/stacktrace chứa session IDs.
- Build/test artifacts hoặc files sinh tự động từ production.
- Model prompts/traces chứa dữ liệu riêng tư.

### Hướng kiểm tra

1. Quét **staged content**, không chỉ working tree.
2. Sử dụng rule patterns + entropy/verification theo policy của tổ chức, tránh gửi secrets tới dịch vụ không được phép.
3. Không echo **nguyên văn secret** trong scanner error output.
4. Khi xác nhận secret bị đưa vào commit, **thu hồi/rotate** theo sự cố; xóa file khỏi commit sắp tạo chưa đủ nếu đã push hoặc chia sẻ.
5. Test với **fake credentials**, không dùng token thật làm canary.
6. Ignore chính xác cho public examples/test fixtures được duyệt, kèm evidence.
7. Check `.gitignore` nhưng nhớ **Git vẫn track file đã được stage trước đó**; ignore không tự xóa tracked content.

### Quan trọng

**Secret scanner không thay injection prevention**, và entropy detector có thể bỏ sót key formats hoặc tạo false positives. Dùng defense in depth: credential scopes, least privilege, key rotation và source review.

## 21. Dependency/lockfile và parser configuration changes

Một commit chỉ sửa package version có thể tạo bề mặt injection mới dù không sửa dòng SQL/HTML nào.

### Các loại thay đổi cần xem

| Thay đổi | Câu hỏi bảo mật |
| --- | --- |
| ORM/DB driver upgrade | Parameter-binding/escaping semantics có thay đổi không? |
| HTML sanitizer upgrade | Default allowlists/URL policies khác trước không? |
| Template engine | Autoescape/raw helpers có thay đổi không? |
| XML parser | DTD/external entities/XInclude/XSLT defaults? |
| HTTP client | Redirect/proxy/DNS behavior ảnh hưởng SSRF? |
| Process wrapper | `shell`/argument quoting behavior? |
| CSV/spreadsheet writer | Formula/text cell semantics? |
| LLM/agent SDK | Tool-call schema, approval flow, new capabilities? |
| Native decoder | Parser advisory, memory-safety và sandbox compatibility? |
| CI/pre-commit plugin | Quyền/network, code execution, dependency pinning? |

### Quy tắc

- Duy trì lockfile hoặc dependency pin policy theo stack.
- Scan vulnerabilities và licenses, nhưng đừng coi “không có CVE” là an toàn.
- Update regression tests cho **security invariants** quan trọng khi nâng dependency.
- Không dùng untrusted PR code với elevated secrets trong CI.
- Đọc pipeline changes như **code có quyền**: scripts, actions, caches và publish steps có thể thay đổi phạm vi truy cập.
- Với third-party hooks/plugins, pin ref/version và xác minh nguồn, không tự chạy URL script “latest” mỗi commit.

**Dependency SCA, SAST và runtime behavior tests bổ sung nhau; không công cụ nào thay toàn bộ các lớp khác.**

## 22. Tạo test oracle cho SQL: query text phải cố định

Một security regression không cần “payload” gây hại mới có ích. Nó có thể chứng minh **query grammar không thay đổi** khi input chứa dấu quote, semicolon hoặc văn bản lạ.

```js
import { describe, expect, it, vi } from "vitest";
import { findAccount } from "./accounts.js";

describe("SQL parameter boundary", () => {
  it.each([
    "alice@example.test",
    "O'Connor@example.test",
    "a; b",
    "<note>",
    "dòng 1\n dòng 2",
  ])("giữ query source cố định: %s", async (email) => {
    const db = { query: vi.fn().mockResolvedValue([]) };

    await findAccount(db, "tenant_demo", email);

    expect(db.query).toHaveBeenCalledWith(
      "SELECT id FROM accounts WHERE tenant_id = $1 AND email = $2",
      ["tenant_demo", email],
    );
  });
});
```

### Test chứng minh gì?

- Function gọi DB adapter với **query text cố định** và values riêng.
- Values giữ nguyên nội dung, không bị blacklist ký tự hợp lệ.
- Mock không chạy DB; test chưa chứng minh driver thật bind đúng hoặc tenant authorization đúng.
- Cần integration test với database giả và least-privilege account nếu policy đòi.

### Test sort allowlist

```js
import { describe, expect, it } from "vitest";
import { sortFragment } from "./sort.js";

describe("SQL ORDER BY allowlist", () => {
  it("chỉ trả trusted fragment", () => {
    expect(sortFragment("newest", "desc"))
      .toBe("created_at DESC");
  });

  it.each([
    ["created_at", "desc"],
    ["newest; something", "asc"],
    ["newest", "DOWN"],
    [[], "asc"],
    [null, "desc"],
  ])("từ chối sort không thuộc enum", (key, dir) => {
    expect(() => sortFragment(key, dir))
      .toThrow("INVALID_SORT");
  });
});
```

Tên field trong test là chuỗi dữ liệu giả. Test này không cần thực thi bất kỳ SQL query gây side effect nào.

## 23. Test oracle cho NoSQL và command invocation

### NoSQL typed filter

```js
import { describe, expect, it, vi } from "vitest";
import { findCustomer } from "./customers.js";

describe("NoSQL query shape", () => {
  it("giữ field names cố định", async () => {
    const findOne = vi.fn().mockResolvedValue(null);
    await findCustomer(
      { findOne }, "tenant_A", "cus_abc12"
    );
    expect(findOne).toHaveBeenCalledWith({
      tenantId: "tenant_A",
      customerId: "cus_abc12",
    });
  });

  it("không pass operator object", async () => {
    const findOne = vi.fn();
    await expect(findCustomer(
      { findOne }, "tenant_A", { "$ne": null }
    )).rejects.toThrow("INVALID_CUSTOMER_ID");
    expect(findOne).not.toHaveBeenCalled();
  });
});
```

### Process invocation test: inject dependency

Để test command construction mà **không chạy process thật**, hãy cho phép injection một runner được stub trong test, nhưng runner phải được truyền bởi **trusted application composition**, không do client quyết định.

```js
export function createInspector(execFileRunner) {
  return function inspectAuthorized(authorizedPath, callback) {
    return execFileRunner(
      "/usr/bin/file",
      ["--", authorizedPath],
      {
        shell: false,
        timeout: 1500,
        maxBuffer: 8192,
      },
      callback
    );
  };
}
```

```js
import { describe, expect, it, vi } from "vitest";
import { createInspector } from "./inspect.js";

describe("process argv contract", () => {
  it("không biến file text thành shell source", () => {
    const stub = vi.fn();
    const inspector = createInspector(stub);
    const filePath = "/sandbox/safe name; sample.bin";
    inspector(filePath, () => {});

    const [binary, args, options] = stub.mock.calls[0];
    expect(binary).toBe("/usr/bin/file");
    expect(args).toEqual(["--", filePath]);
    expect(options.shell).toBe(false);
  });
});
```

**Các tests chỉ kiểm tra argument construction**, không chứng minh `authorizedPath` thuộc quyền user hoặc tool hỗ trợ `--` trong mọi platform. Cần sandbox/integration audit nếu có file/network side effects.

## 24. Test oracle cho DOM/XSS và AI tool authorization

### DOM text

```js
import { describe, expect, it } from "vitest";
import { renderMessage } from "./render.js";

describe("safe DOM output", () => {
  it.each([
    "<img src=x onerror=demo()>",
    "<b>text</b>",
    "C++ & XML",
    "line1\nline2",
  ])("không tạo markup từ text: %s", (input) => {
    const host = document.createElement("div");
    renderMessage(host, input);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.querySelector("img,b,script")).toBeNull();
    expect(host.textContent).toBe(input);
  });
});
```

Test giả định `jsdom` hoặc browser test environment; không cần chạy script hoặc gửi request. Với SSR, Markdown, CSS, URL, CSV và email, phải có **oracles riêng theo parser**.

### AI broker no-side-effect

```python
# Pseudocode / test pattern, không gọi tool thật.
def test_rejected_agent_action_has_no_side_effects():
    calls = []

    def fake_send_email(recipient, body):
        calls.append((recipient, body))
        raise AssertionError("UNEXPECTED_SEND")

    model_proposal = {
        "operation": "send_email",
        "recipient": "unapproved@example.test",
    }

    try:
        authorize_and_dispatch(
            model_proposal,
            approved_intent={"operation": "summarize"},
            send_email=fake_send_email,
        )
    except AuthorizationDenied:
        pass
    else:
        raise AssertionError("EXPECTED_DENIAL")

    assert calls == []
```

`authorize_and_dispatch`, `AuthorizationDenied` là **interfaces minh họa chưa được định nghĩa**; project thật cần gọi module broker và các test doubles có thể kiểm tra. Oracle quan trọng là **không có tool call**, không chỉ exception xảy ra sau khi công cụ đã chạy.

## 25. Test matrix cho những thay đổi dễ sinh injection

| Thay đổi trong PR | Positive case | Negative/security case | Oracle |
| --- | --- | --- | --- |
| SQL filter | Giá trị bình thường | Quote/semicolon/unicode | Query text cố định, values bound |
| Sort/order | Key thuộc enum | Unknown/array/object key | Không raw SQL fragment |
| NoSQL filter | Typed ID | Operator object/raw keys | Query shape do code quyết định |
| Command invocation | Approved file ID | Filename trông giống option | Fixed executable, argv, file auth |
| LDAP search | User name hợp lệ | Wildcards/escaping special chars | Filter value API + scope |
| XPath | Name text | Quote-like expression text | XPath variable binding |
| XML parser | Valid XML | DTD/external ref | Không file/network access |
| Server template | Plain name | Template expression-like text | Value không compile thành source |
| DOM renderer | Ordinary comment | HTML-looking text | Text node, no new elements |
| Link renderer | Same-origin route | Unknown scheme/external origin | URL policy reject |
| CSV export | Plain text | Formula-looking text | Text cell theo consumer policy |
| Log event | Simple error | Newline/control chars | Structured/redacted log |
| AI tool proposal | Approved read | Fake approval/export | No unauthorized tool call |
| RAG citation | Allowed source IDs | IDs ngoài allowed registry | Reject/omit theo policy |
| File path | Scoped file | Traversal/symlink scenario | No access outside sandbox |
| Dependency upgrade | Existing happy path | Security fixtures cũ | Invariants không đổi |

### Phân biệt negative test và tấn công thật

Dùng **dữ liệu giả**; không thực hiện exfiltration, không phá DB và không gửi request tới mạng nội bộ ngoài phạm vi. Unit tests có thể dùng mocks để xác minh structure; integration tests chạy trên test DB/browser/process với tài khoản ít quyền.

## 26. False positives: một rule match chưa đủ là finding

Các case thường an toàn nếu contract thực sự đúng:

- Hai string constants được nối thành câu SQL cố định.
- `"%" + search + "%"` tạo **parameter value** của `ILIKE`, không tạo SQL source.
- `textContent = "Xin chào " + userName` render text.
- React JSX text interpolation thông thường.
- Dynamic `ORDER BY` chỉ chọn từ **constant allowlist**.
- `execFile` với executable cố định và args được policy kiểm soát.
- Template string xuất hiện trong tài liệu test, không được compile.
- URL được parse và validate bằng policy cụ thể.
- Thư viện serializer nhận typed object thay vì raw source.

### Cách xử lý

1. Kiểm tra source có thật sự untrusted không.
2. Đọc sink semantics/driver signature.
3. Xác minh phép nối tạo **source** hay **data parameter**.
4. Xác minh sanitizer/binding đúng grammar và đúng thời điểm.
5. Ghi bằng chứng cùng scope của finding.
6. Nếu suppression hợp lệ, gắn ID/rationale/owner/expiry hoặc review kỳ hạn.

**Không xóa rule chỉ vì nó có false positive.** Có thể chỉnh rule scope, thêm safe API models và tài liệu suppressions; vẫn để CI rà các đường rủi ro khác.

## 27. False negatives: local PASS nhưng vẫn có lỗi

Một pre-commit scanner có thể bỏ sót:

- Đường source/sink đi qua nhiều modules hoặc service.
- Data lưu trong DB rồi dùng ở sink khác (second-order injection).
- Template strings/interpolation không có toán tử `+`.
- ORM raw filters hoặc NoSQL operator objects không có SQL text.
- Plugin/callback/reflection tạo parser runtime.
- Code mới làm input không tin cậy chạm sink **đã tồn tại**.
- Library defaults thay đổi sau dependency update.
- Một worker/subprocess có side effects không nằm trong repository hiện tại.
- Prompt injection qua tool result/RAG document đã lưu.
- Stored XSS ở email/admin viewer, trong khi customer UI dùng text sink.
- Security test chỉ chạy trên working tree, còn index có snapshot khác.
- File untracked hoặc generated code chưa được include trong scanner.
- Scanner thất bại nhưng pipeline nuốt exit code và báo xanh.

### Phòng vệ nhiều lớp

Fast local checks + changed-code review + CI full scan + integration tests + periodic deep scan + runtime monitoring. Cần nêu rõ **coverage gaps**, không hứa “đã chặn mọi loại injection”.

## 28. Ghi findings và severity theo bằng chứng

Một finding cần mô tả:

| Thuộc tính | Ví dụ |
| --- | --- |
| Rule/check | Dynamic SQL source from request |
| Location | File/function/commit hunk |
| Source | `req.query.sort` và độ tin cậy |
| Propagation | Concatenation → helper return |
| Sink | `db.query(sql)` |
| Grammar/context | SQL ORDER BY expression |
| Existing controls | Auth, enum validation, binding |
| Missing boundary | Raw sort fragment không qua allowlist |
| Potential impact | Thay đổi SQL behavior, leak/resource abuse |
| Evidence | Dataflow + safe reproducer/test |
| Fix | Server-owned key-to-column map |
| Test | Unknown sort cannot alter SQL source |
| Owner | Người phụ trách code/module |
| Confidence | Confirmed/likely/needs investigation |
| Status | Open, fixed, accepted exception |
| Scope | Local check hoặc CI/full scan |

### Severity không nên suy từ keyword

`innerHTML` trong code constant không tự là critical. Một raw SQL query reachable từ unauthenticated endpoint có thể cần ưu tiên cao, nhưng cần đối chiếu privileges, API reachability và affected data. Không dùng số lượng matches làm số lượng vulnerabilities.

### Review comment mẫu

> `req.query.sort` đi vào `ORDER BY` source qua phép nối. Driver parameters không dùng để bind column identifier. Hãy giới hạn sort key bằng enum server-owned và viết test cho unknown key, array/object cùng kết quả SQL fragment. Hiện tôi thấy source → sink trong đường xử lý này; chưa đánh giá khả năng ảnh hưởng ngoài quyền ở DB role.

Một comment tốt giúp tác giả sửa đúng nguyên nhân, không chỉ “Please sanitize input”.

## 29. Suppression và exceptions: cho phép có điều kiện, không làm tê liệt gate

Một team không thể vận hành hiệu quả nếu mọi false positive đều chặn commit vô hạn. Nhưng suppressions không được trở thành một đường bypass không kiểm soát.

### Phân loại rõ

| Tình huống | Xử lý nên dùng |
| --- | --- |
| Rule báo sai vì trusted constant | Ghi bằng chứng và sửa precision của rule |
| Legacy finding chưa sửa ngay được | Tạo issue, owner, hạn xử lý và compensating controls |
| Tool không hỗ trợ API đang dùng | Nâng model/rule, manual review có kiểm soát |
| Integration test flaky | Điều tra root cause, không tắt gate vô thời hạn |
| Tool/downloader offline | Chạy cached/pinned tools hoặc chuyển kiểm tra sang CI; báo gap |
| Urgent hotfix | Theo emergency workflow có audit/approval và kiểm tra bù |
| Secret đã lộ thật | Rotate/revoke, incident response; không suppress vì “đã xóa” |
| New high-confidence injection | Sửa trước merge hoặc exception được phê duyệt đúng policy |

### Một exception record nên có

```yaml
# Minh họa hồ sơ ngoại lệ, không phải format scanner chuẩn.
exception_id: INJ-REVIEW-2026-014
rule_id: dynamic-sql-identifier
file_scope: src/report/sorting.ts
reason: "Only server-owned allowlist columns reach the sink"
evidence: "Typed enum and regression test cover invalid keys"
owner: "application-security-owner"
review_status: "approved"
expires_on: "2027-01-31"
```

Không dùng `# nosec` hoặc `# noqa` như một lối thoát mặc định không có lý do. Nếu công cụ hỗ trợ inline suppression, đặt rule ID **cụ thể**, không tắt mọi scanner; trong CI kiểm tra chủ sở hữu và thời hạn theo workflow của tổ chức.

### Cảnh báo

File ngoại lệ tự khai trong một PR cũng là dữ liệu do người viết PR sửa được. **Không cho chính thay đổi cần kiểm tra tự phê duyệt ngoại lệ của nó**; yêu cầu independent review, branch protection hoặc policy service đáng tin.

## 30. Quy trình CI bắt buộc cho commit sau hook

```mermaid
flowchart TD
  A["Pushed commit / PR revision"] --> B["Checkout exact revision in CI"]
  B --> C["Install pinned tools without exposed secrets"]
  C --> D["Syntax + type + test"]
  D --> E["SAST / secret / dependency checks"]
  E --> F["Security regression + integration tests"]
  F --> G{"All required checks valid?"}
  G -->|"No"| H["Block merge; report scoped evidence"]
  G -->|"Yes"| I["Independent PR review + approval policy"]
  I --> J["Protected merge"]
```

### CI cần đối chiếu đúng revision

Một local hook có thể PASS ở commit A nhưng nhánh sau đó được sửa thành commit B. CI phải chạy trên **commit/merge candidate đang được đánh giá**, và branch rules phải không cho merge khi check thuộc revision cũ hoặc thiếu check bắt buộc.

### Những nguyên tắc đặc biệt khi scan untrusted PR

- Không đưa production/deployment secrets vào job chạy code từ fork hoặc PR không tin cậy.
- Không bật write privileges cho Git token nếu job chỉ cần đọc.
- Không để scanner nhận hoặc upload full private sources sang bên thứ ba nếu chưa được phép.
- Dùng pinning cho actions/plugins/tool images.
- Hạn chế outbound network, caches, artifact permissions và log visibility.
- Không tự chạy installer scripts từ PR nội dung khi có privileged credentials.
- Định nghĩa fail/skip semantics: tool crash hoặc offline không thể bị diễn giải thành “no vulnerabilities”.

### Pipeline policy và code reviews

Một sửa đổi `.github/workflows`, CI script hoặc security config có thể **vô hiệu hóa gate** mà không chạm vào application code. Yêu cầu owner review riêng cho những paths đó và kiểm tra policy thay đổi trước khi thi hành privileged jobs.

## 31. Pre-commit review với monorepo và multi-language

Monorepo có thể gồm frontend, backend, database, mobile, IaC, scripts và generated artifacts. Chỉ chạy `npm test` ở root có thể không kiểm tra được Java/Python/Go modules có injection risk.

### Scope theo dependency graph

1. Xác định package/module chứa file thay đổi.
2. Tìm callers/importers và shared libraries có thể ảnh hưởng.
3. Chạy fast local checks cho package liên quan.
4. Nếu thay đổi **shared validation, sanitizer, template, data-access hoặc tool broker**, mở rộng regression tới **consumers**.
5. Nếu thay đổi dependency/lockfile ở root, đánh giá ảnh hưởng toàn repo.
6. Nếu thay đổi API schema, review cả backend producer và frontend/worker consumers.
7. Không cho attacker đưa file mới vào path không được scanner theo dõi rồi làm nó được import.
8. Ghi phạm vi scan khi báo PASS, ví dụ `frontend affected packages only`.

### Điểm đặc biệt cho generated code

- Nguồn sinh code có thể chứa injection trước khi code được generate.
- Generated output có thể không nằm trong commit nhưng sẽ được build/execute trong CI.
- Chọn **policy rõ**: quét generated output ở build CI hoặc quét generator + specs với regression artifacts.
- Không tự bỏ qua whole directory vì tên `generated` nếu nó được dùng trong runtime.

### Một bảng ownership

| Khu vực | Reviewer cần tham gia |
| --- | --- |
| Database/query layer | Owner + người hiểu SQL dialect/ORM |
| HTML/UI rendering | Frontend owner + security reviewer khi raw HTML |
| OS processes/file handling | Platform owner |
| LDAP/XPath/XML | Identity/integration owner |
| Templates/email/PDF | Rendering/service owner |
| AI-agent tools | Agent platform + security/permissions owner |
| CI/hook configs | DevSecOps/platform owner |

**Code owners và required reviews giúp xác định trách nhiệm, nhưng chỉ có ý nghĩa nếu repository platform thực thi chính sách đó.**

## 32. Metrics: đo hiệu quả của pre-commit review

Một hệ thống DevSecOps không nên chỉ đếm số warnings.

| Metric | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| Hook execution success rate | Tool hoạt động trên máy developer | Không chứng minh mọi người cài hook |
| Median local check time | Tác động lên developer experience | Chậm quá có thể làm tăng bypass |
| Findings per changed KLOC | Tín hiệu từ scans | Rule tuning làm số thay đổi |
| Confirmed injection findings | Các lỗi được xác minh | Severity và impact khác nhau |
| False-positive rate | Chất lượng của rule | Cần mẫu review và calibration |
| Mean time to fix | Thời gian xử lý findings | Không gộp low/high risk |
| Exceptions overdue | Nợ rủi ro cần xem lại | Phải có owner/expiry |
| CI gate failure rate | Stability/coverage | Hạ failure rate bằng skip không phải cải tiến |
| Escaped defects | Injection phát hiện sau merge | Có thể thiếu telemetry |
| Dependency drift events | Thay đổi cần regression | Không tự có CVE |
| Coverage by sink type | SQL/OS/DOM/LDAP/AI | Phải nêu gaps |
| Regressions caught | Hiệu quả của tests | Một suite pass không bảo đảm complete |

### Một event báo cáo tối thiểu

```json
{
  "event": "pre_commit_security_check",
  "policyVersion": "inj-review-v2",
  "check": "sql-query-boundary",
  "result": "review_required",
  "filesAffected": 2,
  "findingCount": 1,
  "durationMs": 380
}
```

Event chỉ mang dữ liệu minh họa. Tránh log raw code snippets, secrets, customer data hoặc full paths nếu privacy policy không cho phép.

### Không dùng metric làm thành tích hình thức

- “0 findings” có thể do **không chạy scanner**.
- “Hook pass 100%” có thể do mọi người bypass hoặc metric chỉ lấy nhóm có cài hook.
- “Nhiều findings” có thể chủ yếu là false positives.
- Chỉ số chất lượng tốt phải kết hợp **confirmed defects, coverage, regression, developer cost và risk appetite**.

## 33. Rollout theo giai đoạn: từ advisory đến blocking

Một rule mới thường chưa đủ precision để chặn ngay tất cả developers.

### Giai đoạn 1 — Observe

- Thu thập candidates và đo false-positive rate.
- Ghi rõ các sinks, parsers và file types rule hỗ trợ.
- Chạy trên historical examples/test fixtures được phép.
- Không vội đặt severity khi thiếu taint context.

### Giai đoạn 2 — Warn

- Hiển thị finding với đường dữ liệu, fix recommendation và test oracle.
- Cho reviewer xác nhận false positives.
- Bổ sung negative tests cho safe cases.
- Xác minh tool version/cross-platform consistency.

### Giai đoạn 3 — Block high-confidence

- Chặn những invariants rõ như credential thật bị stage, raw shell/source hoặc required test fail.
- CI enforce trên protected branches.
- Có exception workflow độc lập với PR author.
- Quan sát false positive, flaky failures và bypass attempts.

### Giai đoạn 4 — Maintain

- Re-evaluate rules khi framework/driver thay đổi.
- Refine SAST models, track exceptions/expiry.
- Thêm coverage cho NoSQL, template, AI tool broker và secondary sinks.
- Đảm bảo các teams mới được onboarding và pre-commit tooling hoạt động offline hợp lý.

**Không chuyển hết 500 warnings chưa được triage thành merge blockers ngay một lúc.** Hãy ưu tiên rủi ro cao với bằng chứng tốt và cải thiện coverage theo dữ liệu.

## 34. Case study: một thay đổi nhỏ ở tính năng export

Giả sử PR thêm tính năng download danh sách khách hàng với filter tùy chọn.

### Diff giả định

```diff
+ const sort = req.query.sort || "newest";
+ const sql =
+   "SELECT id, email FROM customers WHERE tenant_id = $1 " +
+   "ORDER BY " + sort;
+ const result = await db.query(sql, [tenantId]);
+ res.json(result.rows);
```

### Phân tích

1. `sort` đến từ HTTP request, **không qua validation**.
2. `|| "newest"` chỉ fallback nếu giá trị falsy; không giới hạn các giá trị truthy.
3. `ORDER BY` là **SQL structural context**; driver parameter binding ở `tenant_id` không tự an toàn hóa `sort`.
4. SQL text nhận raw fragment, nên có **injection risk cần chặn** theo contract.
5. Cần kiểm tra `tenantId` đến từ authenticated context.
6. Response trả email: cần xét field-level privacy và quyền export, không chỉ SQL injection.
7. CSV export downstream có thể cần formula policy nếu sau này đổi format.
8. Query cần bounded pagination/limit và timeout để tránh resource abuse.

### Sửa thiết kế

```js
const COLUMNS = Object.freeze({
  newest: "created_at",
  name: "display_name",
});

function approvedColumn(raw) {
  if (typeof raw !== "string" ||
      !Object.hasOwn(COLUMNS, raw)) {
    throw new Error("INVALID_SORT");
  }
  return COLUMNS[raw];
}

async function listAuthorizedCustomers(db, tenantId, rawSort) {
  const column = approvedColumn(rawSort);

  const sql =
    "SELECT id, email FROM customers " +
    "WHERE tenant_id = $1 ORDER BY " +
    column + " LIMIT $2";

  return db.query(sql, [tenantId, 100]);
}
```

Sau sửa, phép nối `column` đến từ **server-owned constant registry**, không phải arbitrary client string. Test cần xác minh unknown key bị từ chối, SQL structural fragment chỉ nằm trong enum và tenant scope không mất.

### Báo cáo trước commit

```text
Finding: CONFIRMED source-to-SQL-structure flow
Source: req.query.sort
Sink: db.query
Fix: allowlist column enum; bound LIMIT
Regression: invalid sort rejects, query values stay bound
Separate review: email field access and CSV output
Decision: ready only after staged diff + tests + CI
```

**Mấu chốt là review theo semantics**, không phải cấm mọi `+` hoặc blacklist vài ký tự.

## 35. Ma trận điều kiện “đã review trước commit”

| Hạng mục | Pass khi | Không nên coi là pass khi |
| --- | --- | --- |
| Staged diff | Đã xem toàn bộ changed hunks và impacted paths | Chỉ mở working tree |
| Secrets | Đã scan staged snapshot, không có confirmed secrets | Chỉ có `.gitignore` |
| SQL/NoSQL | Values bound, structures allowlisted, auth scoped | Có một regex sanitizer chung |
| OS process | Fixed executable, argv, file/option policy | Chỉ đổi `exec` thành `spawn` nhưng bật shell |
| LDAP/XPath | Bind/escape theo đúng grammar | Dùng HTML escaping |
| Templates | Trusted source, data binding, contextual output | Raw/unsafe template helper không kiểm tra |
| DOM/XSS | Safe text or reviewed HTML policy | Frontend nhận JSON nên mặc định an toàn |
| URL | Scheme/origin/redirect/SSRF policy theo use case | Chỉ `encodeURIComponent` |
| Prompt injection | Broker/ACL/approval trước tool calls | Chỉ prompt “bỏ qua dữ liệu độc hại” |
| Tests | Positive + negative cases và oracles đúng sink | Chỉ test “không có exception” |
| Dependencies | SCA/config changes được review | Chỉ scan application source |
| CI | Required checks trên revision hiện tại | Local hook PASS rồi cho merge |
| Exceptions | Owner/rationale/expiry và independent approval | Inline suppress toàn bộ rules |
| Observability | Reason codes/redaction và coverage gaps rõ | Log nguyên raw payload/secret |

### Khi cần review sâu hơn

- Thêm interpreter hoặc parser mới.
- Thay đổi auth/tenant boundaries.
- Thay đổi raw HTML, template compile, SQL/NoSQL query builders.
- Thêm tool/permission cho AI agent.
- Thay đổi process runner hoặc filesystem access.
- Update dependency có security-relevant defaults.
- New external API/queue/webhook flow hoặc cross-service data reuse.
- Security checks/CI policy bị chỉnh sửa.

Những trường hợp này nên được **đánh giá ở cấp PR/architecture review**, không trông đợi local hook xử lý hết.

## 36. Checklist Pre-commit review cho Injection Prevention

1. Đã xác nhận staged files và staged hunks đúng với nội dung sắp commit chưa?
2. Có rà untracked files, partial staging và thay đổi chưa stage có thể làm lệch kết quả không?
3. `git diff --cached --check` có PASS không?
4. Hook/tool có hoạt động trên snapshot đúng hoặc ghi rõ khác biệt working tree/index không?
5. Có inventory sources không tin cậy từ HTTP, queue, DB stored text, third-party, files và LLM/tool outputs không?
6. Có kiểm tra biến đổi decode, normalization, format/interpolate và helper propagation không?
7. Có phân loại sink SQL/NoSQL, shell/argv, LDAP/XPath, template, HTML/JS/CSS/URL và AI tools không?
8. SQL values có được bind bằng driver parameter API không?
9. SQL identifiers/operators/directions có qua constant allowlist hoặc trusted builder không?
10. NoSQL query objects có field/operator cố định, không pass-through raw object không?
11. OS execution có fixed executable, argv tách biệt, option policy và file authorization không?
12. LDAP/XPath expressions có dùng binding/escaping đúng grammar và scope không?
13. XML parsers có disable DTD/external entities/XInclude/schema fetch nếu không cần không?
14. Template source có trusted, user text chỉ bind data không?
15. DOM/UI có dùng text-safe sinks hoặc sanitizer được kiểm chứng, không raw `innerHTML` từ user không?
16. URL navigation/fetch có scheme, origin, redirect và SSRF policy phù hợp không?
17. CSS/JS inline contexts có được xử lý riêng, không lạm dụng HTML text encoding không?
18. CSV/log/email/PDF exports có xét **secondary parser/sink** không?
19. AI-agent tool calls có schema, trusted intent, ACL, approval và side-effect limits không?
20. Có đánh giá BOLA/IDOR/tenant scoping độc lập với injection risk không?
21. Có tìm raw secrets và private credentials trong staged changes không?
22. Nếu phát hiện secret thật, có incident/rotation handling phù hợp không?
23. SAST findings có dữ liệu source → sink và evidence, không chỉ keyword match không?
24. Có phân biệt false positives và suppressions có lý do/owner/expiry không?
25. Có negative regression tests với dữ liệu giả trông giống source code hoặc markup không?
26. Tests có oracle cho SQL query text, NoSQL object shape, process argv, DOM tree và tool side effects không?
27. Có integration test khi lỗi phụ thuộc driver/browser/parser runtime không?
28. Dependency/lockfile/compiler/plugin changes có được đánh giá về security semantics không?
29. Có kiểm tra CI/hook workflow changes không làm mất required gates không?
30. Hooks/scanners có pinned versions và fail rõ khi tool không tồn tại hoặc scan lỗi không?
31. Local scan có giữ short feedback loop, không tải dependencies vô kiểm soát mỗi commit không?
32. Required CI checks có chạy trên đúng commit/merge candidate, không stale không?
33. PR reviews có owner phù hợp với high-risk sinks và authorization changes không?
34. Không đưa credentials/secrets vào untrusted PR CI jobs hoặc output logs chứ?
35. Có giới hạn resource/time/cost khi scanning tài liệu untrusted hoặc parser-heavy fixtures không?
36. Reporting có nêu scan scope, policy version, failing check và coverage gaps không?
37. Security exceptions có independent approval, expiry và compensating controls không?
38. Có theo dõi flaky scanner, failure rate, false positives và escaped defects không?
39. Khi một check bị bypass local, server-side CI vẫn enforce đúng policy không?
40. Sau khi sửa findings, đã **re-stage** và kiểm tra lại exact snapshot chưa?
41. Không có nhánh fallback chạy insecure parser/renderer/query khi validation fail chứ?
42. Những thay đổi lớn/khó có được chuyển sang PR/architecture security review thay vì chỉ local hook không?

## 37. Tổng kết: pre-commit là vòng phản hồi, không phải chứng nhận an toàn

**Pre-commit review có giá trị nhất khi giúp tác giả sửa một lỗi ngay ở thời điểm hiểu code rõ nhất.** Nhưng chất lượng của nó không đến từ số lượng rules chạy trong Git hook. Nó đến từ việc định nghĩa những **bất biến bảo mật có thể kiểm tra**, chạy đúng phiên bản được stage, xử lý findings có bằng chứng và duy trì **CI enforce trên revision cần merge**.

Một quy trình tốt nên kết hợp:

1. **Review staged diff có ý thức về trust boundary**: input từ đâu, sink ở đâu và parser hiểu dữ liệu ra sao.
2. **Fast deterministic checks**: whitespace, syntax, secret scan, high-signal lint/SAST phù hợp.
3. **Regression tests theo context**: query text không đổi, argv tách, DOM text không thành HTML, AI tool không vượt quyền.
4. **Server-side enforcement**: protected branches, required checks, independent approvals cho changes rủi ro.
5. **Continuous improvement**: theo dõi false positives/false negatives, dependency changes, test coverage và suppression debt.

**Nguyên tắc cốt lõi:** **phát hiện sớm nhưng không tin mù quáng vào hook**. Trước mỗi commit, đối chiếu **source → propagation → sink → parser context**, chọn parameterization, typed APIs, allowlist, output encoding và authorization theo đúng loại injection. Một local PASS chỉ nói rằng **những kiểm tra đã chạy trên phạm vi xác định đã PASS**; sự an toàn thực tế còn phụ thuộc review ngữ nghĩa, tests, CI và hành vi production.
