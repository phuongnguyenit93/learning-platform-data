# Review privilege of interpreter

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **quyền của interpreter** là tổng các năng lực mà một bộ phân tích/thực thi cú pháp có thể sử dụng trong ngữ cảnh chạy thật: danh tính tiến trình, quyền database, filesystem, network, secrets, công cụ được cấp và quyền gọi tác vụ tiếp theo.
- Đọc code theo chuỗi **untrusted source → biến đổi → interpreter/sink → execution identity → effective privileges → dữ liệu/side effects**; phân biệt kiểm soát input với giới hạn hậu quả.
- Review SQL/NoSQL drivers, stored procedures, shell/OS command, `eval`/expression engines, template renderers, LDAP/XPath, browser JavaScript và hệ thống LLM có tool-use mà không coi tất cả interpreter có mô hình quyền giống nhau.
- Đánh giá **least privilege**, credential scoping, process/container isolation, database grants, RLS, sandbox, egress, resource budgets và các trường hợp **confused deputy** hoặc **privilege escalation**.
- Đề xuất bản sửa an toàn: dùng typed/parameterized APIs, hạn chế tập lệnh và helper, giảm quyền runtime, tránh nâng đặc quyền theo dữ liệu, phân tách danh tính, giới hạn scope theo resource và yêu cầu kiểm duyệt với actions nhạy cảm.
- Viết test và checklist cho **review trong pull request**, kiểm cả các đường vòng như background jobs, stored functions, template helpers, plugins, SDKs, proxy và công cụ tự động.
- Phân loại phát hiện theo khả năng kiểm soát cú pháp, quyền hiệu dụng, trust boundary, phạm vi dữ liệu, khả năng tạo side effects và mức dễ khai thác; không dựa vào việc có/không xuất hiện một chuỗi “độc hại”.
- Nhận ra giới hạn: sandbox, denylist, output encoding hoặc chặn thông báo lỗi **không thay thế** việc sửa đường injection tại sink và giảm quyền thực thi.

Bài thuộc chương **Code review**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề này tập trung vào **quyền hiệu dụng của interpreter khi ranh giới dữ liệu/cú pháp bị xâm phạm**. `SPECIAL_NOTE` được truyền rỗng, không đặt ra yêu cầu bổ sung.

## 1. “Interpreter” trong code review là gì?

Trong bài này, **interpreter** là thành phần nhận một biểu diễn có cú pháp/ý nghĩa hành động và diễn giải nó theo ngôn ngữ hoặc cơ chế của nó. Ví dụ:

- Database SQL engine thực thi truy vấn dưới DB role của kết nối.
- Shell (`sh`, `bash`, `cmd`, PowerShell) phân tích command line và chạy chương trình dưới OS identity.
- JavaScript engine chạy code trong Node.js process hoặc browser origin.
- Template engine diễn giải expressions, filters, includes hoặc helpers trong render context.
- LDAP/XPath engine phân tích filter/query trong directory/XML context.
- NoSQL/search service diễn giải object operators, pipeline stages, scripts hoặc query DSL.
- Workflow/LLM agent có thể **đưa nội dung mô hình tạo ra vào tool**; khi đó tool executor là tầng thực sự sử dụng quyền.

Không phải công cụ nào cũng “thực thi code tùy ý”. Một SQL query có cấu trúc được phép vẫn là query; một XPath evaluator có thể chỉ đọc dữ liệu. **Mức độ rủi ro phụ thuộc cả ngôn ngữ được phép và năng lực runtime**.

Câu hỏi trọng tâm: *Nếu một giá trị không tin cậy bị interpreter coi là cú pháp, nó có thể làm gì bằng quyền hiện có?*

## 2. Một lỗi nối chuỗi, hai mức hậu quả khác nhau

Giả sử một dịch vụ tìm đơn hàng xây SQL bằng cách nối chuỗi — đây là lỗi cần sửa **dù database dùng quyền gì**:

~~~js
// KHÔNG AN TOÀN: dữ liệu được ghép vào SQL source.
const sql =
  "SELECT id, status FROM orders WHERE id = '" + orderId + "'";
const {rows} = await db.query(sql);
~~~

Nếu connection role chỉ có `SELECT` trên một view giới hạn tenant, hậu quả có thể khác một connection role có quyền `SELECT`, `UPDATE`, `DELETE` trên tất cả schema và quyền chạy functions đặc quyền.

Tuy vậy:

1. **Parameter binding** loại bỏ đường data → SQL syntax ở value context.
2. **Database least privilege** giảm phạm vi hậu quả khi một đường lỗi còn tồn tại.
3. **Row/tenant authorization** ngăn đọc/ghi ngoài quyền của principal; chỉ `SELECT` không đồng nghĩa được đọc mọi row.
4. **Logging/error output** không được làm lộ SQL, credentials hoặc dữ liệu nhạy cảm.

Không nên chấp nhận unsafe SQL chỉ vì đã dùng DB role hạn quyền. Hai lớp bảo vệ **bổ sung**, không thay thế nhau.

## 3. Sơ đồ trust boundary và quyền thực thi

~~~mermaid
flowchart TD
  U["Untrusted data: request / DB / file / tool output"] --> X["Decode, normalize, map"]
  X --> S["Interpolation / expression construction"]
  T["Trusted template or typed API"] --> I["Interpreter / sink"]
  S --> I
  I --> P["Execution identity: DB role, OS UID, browser origin"]
  P --> C["Capabilities: read, write, exec, network, secrets"]
  C --> E["Effects: data exposure, state change, external calls"]
  A["Authorization + parameterization + allowlists"] --> I
  B["Least privilege + sandbox + egress + quotas"] --> P
  I --> O["Output + errors + logs"]
  O --> L["Another interpreter / UI / job"]
  U -. "Không được tự biến thành code" .-> I
~~~

Khi review, theo **cả hai hướng**:

- **Forward tracing:** input của người gọi hoặc dữ liệu lưu trữ cuối cùng tới parser/interpreter nào?
- **Backward authority tracing:** interpreter đó được cấp identity, tokens, role, object handles, filesystem/network access từ đâu?

Chỉ grep `eval(` hoặc `execute(` chưa đủ; một helper gián tiếp hoặc service wrapper có thể che quyền thật.

## 4. Phân biệt ba loại quyền

| Loại quyền | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Caller authorization** | Người gọi được làm gì với resource nào? | User A được xem hóa đơn A |
| **Interpreter/runtime privileges** | Thành phần thực thi có năng lực kỹ thuật gì? | DB connection đọc tất cả rows |
| **Policy/capability delegation** | Ứng dụng cho phép interpreter gọi thao tác nào? | Template helper gửi email, LLM tool gọi CRM |

Một API có thể xác thực user thành công, nhưng lại dùng **service account toàn quyền** để thực thi query hoặc công cụ. Khoảng chênh lệch đó là chỗ dễ phát sinh **confused deputy**: hệ thống dùng quyền của chính mình để phục vụ yêu cầu mà caller không được phép.

Bất biến cần kiểm:

> Một request chỉ được gây ra side effect hoặc xem dữ liệu mà **principal được phép**, kể cả khi interpreter kỹ thuật có thể làm nhiều hơn.

Trong nhiều hệ thống có service account rộng, enforcement phải xảy ra ở tầng business/data và giảm quyền ở hạ tầng để tạo defense in depth.

## 5. Ma trận interpreter, authority và điều cần review

| Interpreter / runtime | Quyền thường gặp | Đường injection đáng xét | Kiểm soát quyền bổ sung |
| --- | --- | --- | --- |
| SQL engine | DB role, schema grants, RLS, functions | Concatenated SQL, dynamic identifiers | Read-only role, object grants, RLS, no superuser |
| MongoDB/search | Collection actions, roles, scripts | Raw operator objects, pipeline injection | Collection-scoped role, prohibit unsafe script APIs |
| OS shell/process | UID/GID, env, cwd, filesystem, net | Command interpolation/option injection | No shell, dedicated UID, no elevated capabilities |
| Server JS/eval | Process privileges, modules, secrets | Eval/from-string | No eval, isolate worker, reduce exposed APIs |
| Template engine | Context objects, filters, loader, helpers | SSTI, untrusted includes | Minimal context, trusted registry, restricted helpers |
| LDAP/XPath | Directory/XML document access | String-built filter/expression | Narrow bind account, base DN/attribute ACL |
| Browser JavaScript | Origin authority, DOM, cookies, API | XSS/client templates | Safe DOM APIs, CSP, Trusted Types, session protections |
| LLM + tool router | Allowed tool calls, accounts, side effects | Prompt injection via retrieved text | Tool allowlist, policy gate, resource auth, confirmations |
| Background renderer | Worker identity, job queue, storage | Stored second-order data | Job-scoped credentials, object auth, egress |
| PDF/HTML converter | File/network/font/image loaders | URL/path in template | Filesystem sandbox, network policy, quotas |

Quyền **không được suy từ tên hàm**. Một hàm `renderPreview()` có thể chạy bằng cùng service identity với production export; `readonly()` ở code có thể vẫn truy cập một DB role có grants rộng.

## 6. Mô hình threat review: capability trước và sau khi chạm sink

Với mỗi code path, điền:

~~~text
Entry point:
  POST /api/report/export

Untrusted value:
  reportTitle từ user hoặc dữ liệu lưu ở DB

Parser/interpreter:
  template renderer, PDF generator, filesystem/file helper

Identity:
  worker UID, service account, DB role

Available capabilities:
  read invoice data, write files, network fetch assets

Intended behavior:
  chỉ render report user được phép vào output mới

Worst plausible unintended effect:
  đọc file ngoài vùng, lộ report tenant khác, ghi file sai,
  gọi endpoint nội bộ hoặc gửi thông tin ra ngoài

Controls:
  trusted templates, data-only values, tenant ACL,
  resource limits, restricted worker, egress allowlist
~~~

Đây là **bản đồ review**, không phải khẳng định mọi template renderer đều có lỗ hổng. Với từng capability cần bằng chứng: code cấp quyền, runtime config, credentials, dependency behavior, deployment identity và tests.

## 7. Tìm các điểm trao cú pháp cho interpreter

Khi đọc diff, tìm các **điểm quyết định ngữ pháp**:

- SQL: query string interpolation, raw query APIs, dynamic table/column/order expressions, stored procedure dynamic SQL.
- NoSQL: object filters lấy từ request, `$` operators, aggregation pipelines, search DSL/script fields.
- OS: `exec`, `system`, `shell=True`, shell pipelines, tool arguments bắt đầu bằng `-`.
- JS/template: `eval`, `new Function`, `from_string`, `renderString`, dynamic partial/include names, helpers.
- LDAP/XPath: filter/expression xây bằng chuỗi; thiếu escaping/binding theo grammar.
- Browser: `innerHTML`, inline handlers, dynamic script, template compiler, untrusted URL.
- LLM tooling: model output được dùng làm tool name, file path, SQL, shell command hoặc action target mà không có policy check.

**Một code path không có string concatenation nhìn thấy** vẫn có thể không an toàn nếu nó truyền nguyên object chứa operator hoặc một `templateName` vào API có quyền. Reviewer phải hiểu **input type và interpreter semantics**, không chỉ kiểu dữ liệu `string`.

## 8. Review quyền hiệu dụng của kết nối database

Một DB connection thường dùng identity của ứng dụng, **không phải danh tính từng user HTTP**. Kiểm ít nhất:

1. Role nào mở connection production? Có phải `postgres`, `root`, schema owner hoặc migration/admin role không?
2. Role có quyền `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, `EXECUTE`, `UPDATE`, `DELETE`, `SELECT` đến đâu?
3. Database có schemas/tables/views/functions ngoài scope module mà role vẫn truy cập được không?
4. Connection có thể gọi functions, extensions, procedural languages hoặc database links với đặc quyền khác không?
5. Có tách read workload, write workload, migration và administrative jobs không?
6. Có hardcode credential trong code, build log hoặc template context không?
7. Có RLS và các trường hợp bypass do ownership/role/function không?
8. Có `search_path`, temporary objects, `SET ROLE`, security-definer concerns không?
9. Role có giới hạn kết nối, timeouts và audit policy phù hợp không?
10. App authorization có kiểm tài nguyên theo tenant/owner/action riêng, ngoài DB grants không?

**Không đăng nhập database bằng tài khoản superuser cho endpoint nghiệp vụ thông thường**. Migration dùng quyền đặc biệt phải là một workflow tách biệt, không được tái sử dụng credential trong web process.

## 9. PostgreSQL: thiết lập app role tối thiểu là một phần review

Ví dụ **minh họa cho môi trường test**, giả sử schema `app`, bảng `orders`, role được quản trị viên provision theo quy trình:

~~~sql
-- Ý tưởng tách runtime role khỏi migration/admin role.
CREATE ROLE order_reader LOGIN PASSWORD '<test-secret-only>';

GRANT CONNECT ON DATABASE app_test TO order_reader;
GRANT USAGE ON SCHEMA app TO order_reader;
GRANT SELECT (id, tenant_id, owner_id, status, total_cents)
  ON app.orders TO order_reader;

-- Không GRANT INSERT/UPDATE/DELETE/CREATE mặc định cho reader.
~~~

`<test-secret-only>` là placeholder; không chạy ví dụ này trực tiếp trên production, không lưu password thật vào migrations/code. Trong hệ thống thật, nên cấp secret qua secret manager và dùng cơ chế authentication/rotation theo tổ chức.

Những điểm reviewer vẫn phải kiểm:

- Role có inherited grants từ role khác không?
- Có default privileges hoặc grants trên `PUBLIC` không?
- Có table/view/function khác có thể truy cập không?
- Table owner hoặc schema owner có vô tình là runtime role không?
- Có database-specific privileges ngoài bảng được grant không?
- Nếu dùng RLS, SELECT một hàng permitted chưa chứng minh người gọi chỉ được xem hàng của họ.
- Nếu app cần `UPDATE`, tách role theo thao tác và giới hạn tables/columns khi thực tế khả thi.

**GRANT SELECT cột không tự tạo tenant authorization**. Một role có thể đọc toàn bộ hàng trong cột được cấp; RLS hoặc query scoping vẫn cần thiết.

## 10. PostgreSQL RLS, chủ sở hữu bảng và `BYPASSRLS`

Một policy minh họa cho `orders` có `tenant_id`:

~~~sql
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_policy
ON app.orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Điểm review quan trọng:

- `app.tenant_id` phải được ứng dụng gán từ **trusted principal**, không nhận thẳng từ request body.
- Sử dụng transaction-local setting, chạy query trong cùng connection/transaction; tránh rò context giữa requests trong connection pool.
- Table owner thường có khả năng bypass RLS nếu không `FORCE ROW LEVEL SECURITY`; superuser và role `BYPASSRLS` có thể bypass.
- RLS không tự kiểm mọi business role/action/field; nó là một phần của mô hình quyền.
- `SECURITY DEFINER` functions hoặc views có semantics đặc biệt theo DB version/config có thể thay quyền đánh giá.
- Test role app thực tế, **không chỉ superuser**. Test cả tenant A/B và trường hợp context thiếu để bảo đảm fail closed.

Ví dụ gắn context trong **test transaction**:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', 'tenant_A', true);
SELECT id, status FROM app.orders ORDER BY id;
ROLLBACK;
~~~

Đừng dựa vào `SET` session-wide nếu connection được pool và tái sử dụng cho request khác mà không reset. Đặc biệt, RLS không thay việc ngăn injection trong việc hình thành câu SQL.

## 11. Stored procedures và `SECURITY DEFINER`: tăng quyền ẩn

Một hàm `SECURITY DEFINER` có thể chạy dưới quyền **chủ sở hữu hàm**, không phải chỉ quyền caller. Điều này có thể cần thiết cho quy trình được kiểm soát, nhưng cũng tạo đường **privilege escalation** khi:

- Hàm nhận dynamic SQL fragments từ input.
- `search_path` không được cố định an toàn hoặc object resolution bị ảnh hưởng.
- Function grants `EXECUTE` rộng hơn đối tượng được phép.
- Hàm không kiểm principal/tenant/resource.
- Procedure gọi thêm functions khác hoặc truy cập tables nhạy cảm.
- Error messages lộ cấu trúc, hoặc side effect xảy ra trước authorization.

Review cần xem body/function permissions ở đúng phiên bản được triển khai. Nếu không được phép hoặc không nằm trong phạm vi đọc file của worker, **không suy nội dung hàm từ tên**.

Hướng thiết kế:

~~~text
Public API
  → xác thực principal + authorization
  → typed parameters
  → database function với operation cụ thể
  → function grants hạn chế, search_path được quản lý
  → transaction/rows constrained theo policy
~~~

Không cho user quyết định tên function hoặc một đoạn SQL bất kỳ chỉ qua string trong request.

## 12. ORM và dịch vụ nhiều tenant: ai là principal của câu query?

Một ORM có thể tự tham số hóa values nhưng vẫn có `findById` không scope:

~~~ts
// Sai về authorization nếu caller không được xem mọi order.
const order = await orm.order.findUnique({
  where: {id: input.orderId}
});
~~~

Hướng đúng trong mô hình owner-only:

~~~ts
const order = await orm.order.findFirst({
  where: {
    id: input.orderId,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {id: true, status: true, totalCents: true}
});
~~~

Phân biệt:

- **DB execution principal:** tài khoản service dùng connection pool.
- **HTTP/application principal:** người dùng đang yêu cầu.
- **Business resource scope:** tenant/owner/role của đối tượng.

Test phải chứng minh service role không vô tình sử dụng quyền rộng để trả hàng ngoài scope. Với bulk updates, deletes, eager loads, aggregates, nested GraphQL resolvers và exports, **mỗi query path** đều cần quyền tương ứng. Không được tự động tin `tenantId` do client truyền hoặc JWT claim chưa xác minh.

Một `SELECT` trả `0` rows cho một ID không tồn tại chưa đủ làm negative test: cần dùng **ID có thật nhưng nằm ngoài quyền** để phát hiện bypass.

## 13. OS command interpreter: quyền đến từ tiến trình

Một process backend chạy dưới OS account có các năng lực có thể gồm:

- Đọc files mà UID/GID được phép.
- Ghi vào working directory, temporary directory hoặc mounted volumes.
- Mở network connections trong chính sách hệ điều hành/container.
- Đọc environment variables và credentials được inject vào process.
- Gọi programs có sẵn trong filesystem/PATH.
- Tạo child processes hoặc dùng inherited file descriptors.
- Truy cập cloud metadata endpoint nếu egress và identity cho phép.

Nếu code đưa dữ liệu vào **shell command source**, shell sẽ phân tích nó dưới quyền của process, **không dưới quyền user gửi HTTP request**.

Ví dụ không an toàn:

~~~js
const {exec} = require("node:child_process");

// KHÔNG AN TOÀN: filename đi vào shell source.
exec("convert-image " + userFilename, callback);
~~~

Ngay cả khi service không chạy `root`, một process vẫn có thể đọc tokens, internal APIs và dữ liệu từ các tenant khác. “Không phải root” chưa đủ để coi đây là rủi ro thấp. Hãy review **chính quyền runtime có thể truy cập**.

## 14. Node.js `execFile` và argument arrays

Với một executable cố định, ưu tiên API truyền **tách biệt program path và argv**:

~~~js
const {execFile} = require("node:child_process");
const {promisify} = require("node:util");

const execFileAsync = promisify(execFile);

async function inspectFileMetadata(serverOwnedPath) {
  const executable = "/usr/bin/file"; // Path được cấu hình/kiểm thật.
  const {stdout} = await execFileAsync(
    executable,
    ["--", serverOwnedPath],
    {
      shell: false,
      timeout: 3000,
      maxBuffer: 1024 * 1024,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      }
    }
  );
  return stdout;
}
~~~

Đây là ví dụ minh họa trong môi trường Linux; `--` **chỉ có ý nghĩa nếu chính chương trình được gọi hỗ trợ** end-of-options marker. Không dùng nguyên snippet trên Windows hoặc với executable chưa xác minh semantics.

Review:

1. **Executable path** có cố định/allowlist và là file được trusted deployment quản lý không?
2. `shell: false` có thực sự được dùng ở mọi đường chạy?
3. Từng argument là data hay một flag có thể thay đổi behavior?
4. Target có coi giá trị bắt đầu bằng `-` là option không? Có hỗ trợ `--` không?
5. Path trỏ đến file do server tạo/xác minh, hay raw file path của user?
6. Process timeout/output caps và OS privileges có được giới hạn?
7. Có đường khác fallback về `exec(commandString)` không?
8. Kết quả stdout/stderr có được đưa vào HTML/log/CSV sink mới mà không kiểm soát không?

**Argv array ngăn shell phân tích chuỗi, nhưng không tự ngăn option injection hoặc program-specific DSL parsing.**

## 15. Python `subprocess` và tránh `shell=True`

Trong Python:

~~~python
import subprocess
from pathlib import Path

def file_type(server_owned_path: Path) -> str:
    # Ví dụ Linux; xác minh executable/flag ở môi trường thật.
    result = subprocess.run(
        ["/usr/bin/file", "--", str(server_owned_path)],
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=3,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
    )
    return result.stdout[:4096]
~~~

Code này giả định path do server kiểm soát; **nó không xác minh file ownership, symlinks hoặc permission**. Trên hệ thống thật cần kiểm file upload pipeline, private storage root và loại file hỗ trợ.

Không dùng:

~~~python
# KHÔNG AN TOÀN: input trở thành shell syntax.
subprocess.run(
    "file " + user_supplied_path,
    shell=True,
)
~~~

Review còn phải hỏi:

- Người chạy process là ai (`uid`, `gid`, container user)?
- Child có inherit secrets/credentials rộng hơn nhu cầu không?
- Chương trình có đọc config file trong home/current directory không?
- Có giới hạn CPU, memory, file descriptors, thời gian hoặc số processes không?
- Process có thể tạo network requests thông qua flags hay template/file content không?

Sửa injection ở string boundary là ưu tiên; giảm quyền của OS process là lớp thứ hai.

## 16. Option injection dù đã loại shell

Một executable có thể nhận:

~~~text
program [options] [input-file]
~~~

Nếu user điều khiển một argument bắt đầu bằng `-`, program có thể hiểu nó như flag thay vì filename. Đây là **argument/option injection**, không cần shell.

Một ví dụ kiểm safe file arguments:

~~~js
function selectOperation(mode) {
  const OPERATIONS = Object.freeze({
    THUMBNAIL: ["--format", "png"],
    METADATA: ["--metadata-only"]
  });
  if (!Object.hasOwn(OPERATIONS, mode)) {
    throw new Error("Unsupported operation");
  }
  return OPERATIONS[mode];
}
~~~

Giải pháp:

- Chỉ chọn **options từ registry do code sở hữu**.
- Với filenames, dùng storage ID/path được server sinh; tránh raw file strings.
- Nếu executable hỗ trợ, dùng `--` hoặc option interface tách paths.
- Nếu không hỗ trợ `--`, dùng API trực tiếp/library, protocol an toàn hoặc path normalization có chính sách cụ thể.
- Không chấp nhận user tự xây argv cho tools có quyền cao.
- Test filenames hợp lệ nhưng bắt đầu bằng `-`, chứa whitespace và Unicode.
- Đảm bảo parser của **chương trình thật** xem chúng là data.

Cẩn thận: việc biến input thành absolute path có thể giảm nhầm lẫn với option trong một số tools nhưng không bảo đảm an toàn với path traversal/symlink hoặc chương trình có option parsing khác.

## 17. PATH, environment, working directory và inherited handles

Ngay cả khi executable path cố định, behavior có thể bị ảnh hưởng bởi:

- `PATH`, dynamic library path hoặc interpreter module search path.
- `HOME`, user-specific config, locale và temp directory.
- `cwd` do user/workspace điều khiển.
- Shell init/config nếu có shell invocation.
- Environment chứa cloud credentials/API keys.
- Inherited file descriptors, pipes hoặc mapped sockets.
- Plugin/autoload configuration của executable.
- Build tool hoặc PDF/image converter tự tìm fonts, templates, files.

Review **runtime construction** chứ không chỉ dòng gọi process. Một job “preview tài liệu” chạy trong cùng process/service account với tác vụ quản trị sẽ có quyền rộng dù ứng dụng chỉ định “preview”.

Nếu cần child process cho dữ liệu không tin cậy, cân nhắc:

1. Dedicated unprivileged user/workspace.
2. Private temporary root, ownership và permissions kiểm soát.
3. Chỉ truyền environment keys cần thiết.
4. Không inherited credentials/FDs ngoài mục đích.
5. Giới hạn system calls/capabilities/files/network theo platform.
6. Bounded CPU/memory/output/process count và timeout.
7. Log/telemetry có data minimization, không dump env hoặc command arguments chứa secrets.

**Environment variables thường là một phần của capability**, không phải chỉ là cấu hình vô hại.

## 18. Filesystem interpreter và quyền đọc/ghi đường dẫn

Nhiều thư viện xử lý path hoặc archive entry cũng diễn giải cú pháp: `/`, `..`, symlinks, drive prefixes, UNC paths, ZIP members, URL-encoded separators.

Ví dụ API đọc file:

~~~python
# KHÔNG AN TOÀN:
requested = request.args["file"]
return Path("/srv/uploads", requested).read_bytes()
~~~

Không phải cứ input cuối cùng có prefix string `/srv/uploads` là chắc nằm trong root đó. Path traversal, symlinks, race và đặc điểm hệ điều hành cần được tính.

Pattern giảm quyền:

~~~text
Untrusted display filename
   ↓
Validate metadata / ownership
   ↓
Lookup server-generated opaque file ID
   ↓
Resolve private storage key trong trusted tenant scope
   ↓
Open safe file handle bằng OS APIs / permissions
   ↓
Stream kết quả được phép
~~~

Review:

- Process có được đọc `/etc`, `.env`, cloud credential files hoặc home directory không?
- Upload root có nằm trong vùng file server sẽ execute/static serve không?
- Archive extraction có thể ghi ngoài destination qua entry paths/symlinks không?
- File open có dùng exclusive creation, chống overwrite/race khi cần không?
- Object storage key có gắn tenant/owner/ACL hay chỉ là string?
- Các file parsers có tự tải external references không?
- Error logs có lộ absolute paths, token hoặc nội dung file?

Chống path injection cần **safe APIs + storage ownership + restricted filesystem privileges**, không chỉ regex xóa `../`.

## 19. Container/sandbox: kiểm quyền triển khai thật

Một “sandbox container” có thể vẫn nguy hiểm nếu:

- Chạy dưới UID 0, có Linux capabilities dư thừa.
- Mount Docker socket hoặc host filesystem.
- Dùng `privileged: true` hoặc host namespaces không cần.
- Có cloud credentials và network egress quá rộng.
- Dùng shared writable volumes giữa tenants.
- Mount secrets cho cả web app và untrusted renderer.
- Có thể spawn unlimited processes hoặc dùng quá nhiều memory.
- Seccomp/AppArmor/SELinux hoặc tương đương không được áp theo threat model.

Review theo nguyên tắc:

~~~text
Host / cluster
  └─ isolated workload identity
       ├─ filesystem chỉ cần đọc/ghi
       ├─ secrets chỉ cho operation
       ├─ network tới services allowlisted
       ├─ no unnecessary kernel capabilities
       ├─ bounded CPU/memory/time/processes
       └─ audit + monitoring
~~~

Từng hardening knob phụ thuộc platform và orchestration (Kubernetes, containerd, Windows isolation, serverless…). **Không khẳng định một cờ đơn lẻ tự tạo isolation hoàn chỉnh.**

Cần test bằng **deployment identity thật**, không chỉ unit test mock sandbox config. Trong PR, xem cả manifest, service account, volume mounts, network policy và runtime changes trong deployment pipeline.

## 20. Template engine: quyền nằm trong context, filters, helpers và loader

Một template Jinja2 hiển thị text đơn giản:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ display_name }}</p>")
html = trusted.render(display_name=user_text)
~~~

Trong snippet này, template source là hằng do code sở hữu, input chỉ là data. Nhưng nếu code làm:

~~~python
# KHÔNG AN TOÀN khi raw user_text trở thành template source.
html = env.from_string(user_text).render(context)
~~~

thì ngữ pháp template được mở cho user. Quyền của engine có thể phụ thuộc vào objects/filter/function được đưa trong `context`, template loader và plugin integration.

Review các câu hỏi:

- Ai được quyền thay template source/version/partials/includes?
- Context chứa DTO đơn giản hay object có methods, request, DB session, secrets?
- Helper có thể gọi SQL, filesystem, network, gửi email hoặc mutate state?
- Có raw/unescaped HTML output và JS/URL/CSS contexts không?
- Rendered output có bị compile lại ở bước sau không?
- Có sandbox không, và sandbox có resource/isolation limits gì?
- Template lỗi có lộ source, internal paths hoặc context không?
- Preview renderer và production renderer có cùng policy không?

**HTML autoescape giúp output HTML, không thay ngăn data trở thành template syntax.**

## 21. User-authored templates: thiết kế quyền theo capability

Nếu sản phẩm **cố ý cho người dùng viết template**, đây không còn là “input văn bản” mà là một ngôn ngữ có khả năng tính toán. Quyền cần được quản lý tương tự một plugin/automation:

- Cho phép tập DSL/logic tối thiểu, không mở general-purpose interpreter nếu không cần.
- Context là DTO chỉ có dữ liệu/fields đã authorization, tránh expose service container.
- Helper registry được review, không tùy ý truy cập network/DB/filesystem.
- Template selection, publish, revision và ownership có RBAC/audit.
- Đặt quotas về source size, recursion, render time, output size và helper calls.
- Render trong worker riêng với credentials/network/filesystem tối thiểu khi mức rủi ro yêu cầu.
- Tách preview và publish flows, đặc biệt với template có thể gửi email/ghi tài liệu.
- Output HTML/PDF/email phải tiếp tục được xử lý theo sink.
- Test malicious-looking nhưng vô hại để xác minh boundary; không thử phá sandbox production.

Một engine có `SandboxedEnvironment` hoặc chế độ tương tự **không tự đủ** để cho template tùy ý truy cập context giàu quyền. Reviewer phải xét object graph, loader, runtime config và các phiên bản dependency.

## 22. `eval`, expression engines và script runtimes

Một số tính năng dùng expression parser để tính công thức:

~~~js
// KHÔNG AN TOÀN với formula do client cung cấp.
const result = eval(userFormula);
~~~

Trong Node.js, `eval()` chạy trong process có thể có module imports, filesystem, network, credentials và nhiều objects khác. Ở browser, script authority khác nhưng vẫn có DOM/origin/API access.

Hướng tốt hơn nếu chỉ cần chọn phép tính:

~~~js
const OPS = Object.freeze({
  ADD: (a, b) => a + b,
  MIN: (a, b) => Math.min(a, b),
  MAX: (a, b) => Math.max(a, b)
});

function evaluateAllowedOperation(code, a, b) {
  if (!Object.hasOwn(OPS, code)) {
    throw new Error("Unknown operation");
  }
  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    throw new Error("Invalid operands");
  }
  return OPS[code](a, b);
}
~~~

Nếu cần một DSL có grammar phức tạp, chọn **parser giới hạn ngữ nghĩa**, không `eval` trực tiếp source user. Kiểm AST node types, allowed functions, types, recursion, costs và environment bindings.

Các `vm` APIs hoặc sandbox language mode **không nên mặc định được coi là security boundary mạnh** cho arbitrary hostile code. Cần một mô hình isolation phù hợp threat model và permissions thật.

## 23. LDAP và XPath: quyền của query principal

Trong LDAP, một filter string được build không an toàn có thể làm sai logic tìm kiếm:

~~~text
Untrusted username
   ↓
String-built LDAP filter
   ↓
LDAP search dưới bind account của ứng dụng
~~~

Ngay cả khi LDAP filter đúng escaping, bind account có thể đọc các thuộc tính/directory branches ngoài phạm vi nghiệp vụ. Review:

- Sử dụng LDAP escaping theo **filter** hoặc **DN context** chính xác; hai grammar khác nhau.
- Search base DN có được fixed/allowlisted không?
- Bind account có chỉ quyền đọc những attributes cần thiết không?
- Có hạn chế result size/time, paging và referrals theo policy không?
- Anonymous/guest paths có thể dùng service bind để suy luận directory không?
- Error output có lộ distinguished names, directory topology hoặc nội dung nội bộ không?

XPath/XML tương tự: ưu tiên variable bindings/structured query APIs, tránh nối expression string; giới hạn tài liệu XML, entities, XPath extension functions và XML parser resource/network behavior. Không coi mọi XPath engine là có quyền OS code execution; xét đúng feature set và privileges.

## 24. NoSQL/search interpreters: operators và quyền của service account

MongoDB hoặc search engine có thể diễn giải **cấu trúc object** như operator/filter/pipeline, không cần câu SQL string.

Sai về trust boundary:

~~~js
// Không nên chuyển nguyên JSON filter của client vào query engine.
const results = await collection.find(req.body.filter).toArray();
~~~

An toàn hơn:

~~~js
function buildVisibleFilter(principal, input) {
  const statuses = new Set(["DRAFT", "PAID"]);
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid input");
  }

  if (input.status !== undefined &&
      (typeof input.status !== "string" ||
       !statuses.has(input.status))) {
    throw new Error("Unsupported status");
  }

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) filter.status = input.status;
  return filter;
}
~~~

Review **service account** có thể:

- Đọc/ghi collections của tenants khác không?
- Chạy scripting/search runtime functions không?
- Quản lý indexes, users hoặc cluster settings không?
- Dùng aggregation stages có network/collection access rộng hơn không?
- Thực hiện destructive bulk operations hay administrative commands không?
- Trả raw filter/errors chứa PII ra client/logs không?

Typed query shape + per-resource authorization + collection-level role là ba lớp riêng. **Nếu service role có quyền rộng, một NoSQL operator injection có thể ảnh hưởng nhiều dữ liệu hơn một collection dự kiến.**

## 25. Browser JavaScript và authority của origin

Một đoạn JavaScript bị chèn vào trang được trình duyệt thực thi theo **origin/document security context**, không theo UID server. Nó có thể:

- Đọc/sửa DOM và dữ liệu hiển thị trong trang.
- Gọi same-origin APIs trong phạm vi cookies/session/browser credentials.
- Thực hiện hành động như người dùng nếu backend không có thêm kiểm tra.
- Đọc token trong JS-accessible storage nếu ứng dụng lưu ở đó.
- Lợi dụng các endpoint nhạy cảm thiếu authorization/CSRF protection hoặc state transitions.
- Gửi dữ liệu ra ngoài qua những network/browser primitives được phép.

Review những sinks như `innerHTML`, HTML attributes, inline JS, URLs, template compilers và third-party widgets. Ví dụ:

~~~js
// Text node: input không trở thành HTML source.
const label = document.createElement("span");
label.textContent = profile.displayName;
container.appendChild(label);
~~~

Đừng thay bằng `innerHTML` nối raw user data. **CSP, Trusted Types và cookie flags** có thể làm giảm tác động của XSS, nhưng không thay contextual output encoding/safe DOM APIs và resource-level authorization.

Đặc biệt, `HttpOnly` làm cookie khó bị đọc bởi JavaScript, **nhưng browser vẫn có thể tự gửi cookie khi JavaScript same-origin tạo request**. Vì thế không kết luận “đã HttpOnly thì XSS không ảnh hưởng hành động có quyền”.

## 26. Prompt injection: nội dung mô hình và quyền của tool executor

Với hệ thống LLM, prompt injection xảy ra khi **nội dung không tin cậy** (trang web, tài liệu truy xuất, email, chat, issue, tool response) cố điều khiển model/tool flow như thể nó là chỉ thị có quyền cao hơn.

Một mô hình:

~~~mermaid
flowchart TD
  U["Untrusted document or tool output"] --> M["LLM context"]
  D["Developer task + user authorization"] --> M
  M --> S["Suggested tool call / parameters"]
  S --> P["Policy gate: identity + resource + action"]
  P -->|"Authorized action not requiring confirmation"| T["Tool executor / API"]
  T --> E["Side effect / data access"]
  P -->|"Sensitive action"| R["User confirmation tied to action + resource"]
  R -->|"Confirmed + reauthorized"| T
  U -. "Không được cấp quyền riêng" .-> T
~~~

Điểm mấu chốt: **model output không phải một principal độc lập có thể tự cấp quyền**. Tool executor phải áp policy dựa trên user authorization, resource ownership và action context.

Review cần hỏi:

- Model có thể gọi những tool nào? Tool nào đọc mail/files, truy vấn DB, chạy shell, chuyển tiền, gửi email hoặc thay đổi quyền?
- Tool names và parameters có được validated theo registry/schema không?
- Model có thể yêu cầu truy cập một resource mà user không có quyền không?
- Retrieved content có thể tự chỉ định “bỏ qua kiểm tra” hay chọn endpoint/tool nguy hiểm không?
- Tool responses có được đưa ngược vào model mà không phân biệt trust level không?
- Có giới hạn số lần gọi, chi phí, quota, timeouts, data exfiltration paths không?
- Có audit, human approval hoặc policy gates cho side effects nhạy cảm không?
- Tool executor chạy dưới service identity nào, và credential scope có rộng hơn yêu cầu user không?

Dù dùng prompt guardrails, **quyền thật cần được thực thi tại tool/API boundary**. Không dựa duy nhất vào việc model “được dặn không gọi tool đó”.

## 27. Tool allowlists, confirmation và quyền hành động

Một policy gate minh họa bằng pseudocode TypeScript:

~~~ts
type Action = "REPORT_READ" | "REPORT_EXPORT" | "REPORT_DELETE";

async function authorizeToolCall(
  principal: Principal,
  action: Action,
  resourceId: string
) {
  const allowed = new Set<Action>([
    "REPORT_READ",
    "REPORT_EXPORT"
  ]);

  if (!allowed.has(action)) {
    throw new Error("Tool action not permitted");
  }

  const resource = await repository.findVisibleReport({
    principal,
    resourceId
  });

  if (!resource) {
    throw new Error("Resource not found or not permitted");
  }

  return {resource, action};
}
~~~

Ví dụ cố tình lược bỏ xác thực và API execution. Trong production:

1. `principal` đến từ verified authentication, không phải lời model kể.
2. Action được xác định từ **server-owned registry**, không raw arbitrary function names.
3. Resource lookup kiểm tenant/owner/ACL và field permissions.
4. Side effects như send/delete/export phải có policy riêng; một `READ` authorization không tự cấp quyền `DELETE`.
5. Các hành động irreversible/nhạy cảm có thể cần **xác nhận người dùng** theo product workflow.
6. Xác nhận của user phải gắn vào **hành động và đối tượng cụ thể**, không phải một chuỗi approval mơ hồ.
7. Sau approval vẫn kiểm authorization và preconditions tại thời điểm thực thi để tránh race.
8. Audit ghi action/resource ID loại an toàn, không ghi full prompt hoặc secrets theo mặc định.

**Con người phê duyệt** là một lớp kiểm soát rủi ro, không thay quyền server-side. Nếu tool cho phép chỉnh quyền role, secret rotation hoặc thanh toán, cần policy chặt hơn tool đọc dữ liệu thông thường.

## 28. Network egress và SSRF khi interpreter có quyền gọi URL

Các thành phần có thể tải tài nguyên ngoài qua một URL:

- HTML/PDF renderer tải image, stylesheet hoặc font.
- Template helper đọc nội dung từ URL.
- Image processing library đọc remote media.
- XML parser xử lý external entities/references.
- Browser automation hoặc scraper.
- LLM agent/tool HTTP fetch.
- Webhook/notification processor.

Một raw URL từ user không được mặc định cho phép kết nối tới **internal hosts, cloud metadata, admin APIs hoặc tenant-private services**.

Review:

1. Use case có cần remote fetch thật không? Nếu không, **vô hiệu hóa**.
2. Schemes/protocols, origins và ports được allowlist thế nào?
3. Redirects có được **kiểm lại tại từng hop** không?
4. DNS resolution và connection target có được quản lý trước redirect/rebinding không?
5. Egress firewall/network policy có chặn vùng nội bộ/metadata không?
6. Client có được gửi custom headers/tokens vào request bên ngoài không?
7. Response size/timeout/content type có hạn chế không?
8. Network log/exception có làm lộ proxy credentials hoặc internal hosts không?
9. Cache/proxy có thể bypass policy cho một URL encoding khác không?

Ví dụ URL validator chỉ là một lớp:

~~~js
function allowPublicAssetUrl(value) {
  const url = new URL(value);
  const allowed = new Set(["https://assets.example.test"]);
  if (
    url.protocol !== "https:" ||
    !allowed.has(url.origin) ||
    url.username ||
    url.password
  ) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

Đoạn này **chưa đủ** để chống mọi SSRF: runtime request cần chính sách DNS/redirect/egress tương ứng. Với domains cho phép có thể bị CNAME/redirect vào vùng cấm, nên áp enforcement tại network/HTTP client layer. Mục tiêu ở đây là review **quyền truy cập mạng của interpreter**, không chỉ escaping URL.

## 29. Credentials và secret scope: quyền không nằm hết trong code

Interpreter có thể dùng credentials qua:

- Environment variables.
- Mounted secret files/volumes.
- Cloud workload identity/metadata service.
- Database DSN hoặc connection pool.
- SDK config mặc định từ home directory.
- Managed identity của service/container.
- OAuth tokens được đưa vào template/context/tool.
- Session cookies hoặc browser storage.
- Git credentials, SSH keys hoặc CI tokens.

Những câu hỏi reviewer cần trả lời:

- Credential thuộc principal/tenant/action nào?
- Token scopes và thời hạn có tối thiểu không?
- Process có thể đọc credential của subsystem khác không?
- Secret có bị truyền xuống subprocess/worker hoặc renderer không cần thiết không?
- Có sandbox cần `read-only` nhưng lại dùng credential write/admin không?
- Logs/errors/traces có in full DSN, headers hay stack chứa token không?
- Có rotation/revocation và audit nếu interpreter bị khai thác không?
- Có tách development/test/prod, migration/runtime và read/write identities không?

**Một file secret có mode `0600` vẫn có thể bị đọc nếu interpreter chạy cùng UID sở hữu file.** Quyền thực sự phụ thuộc identity và môi trường; không chỉ định dạng lưu secret.

## 30. Background workers và đặc quyền không đồng bộ

Một user gửi yêu cầu hợp lệ để tạo báo cáo, nhưng vài phút sau worker:

~~~text
User request
   ↓
Queue message chứa reportId / tenantId
   ↓
Worker chạy service account
   ↓
Load report + template + export file
   ↓
Upload object storage + gửi email
~~~

Rủi ro:

- Worker tin `tenantId`/`ownerId` trong queue message như authority mà không kiểm provenance.
- Message có thể bị sửa hoặc được tạo từ nguồn không đáng tin.
- Worker dùng **broad DB role** để đọc report của tenant khác.
- Template source/path bị lấy trực tiếp từ message.
- PDF renderer có quyền đọc files/secrets hoặc fetch internal URLs.
- Retry tạo hai files/emails/side effects.
- Error logs lộ report content/query/recipient.
- Object storage write key có thể trỏ ra ngoài tenant namespace.

Review cần kiểm **identity và authorization tại thời điểm worker xử lý**, không coi “đã authorize ở HTTP ingress” là đủ cho mọi job kéo dài. Có thể dùng signed job metadata, policy revalidation, scoped capabilities hoặc queue ACL theo threat model.

Test với job của tenant A nhưng message tham chiếu report thuộc tenant B; xác nhận **không đọc/ghi/sent** ngoài scope. Hệ thống riêng biệt có thể lưu approved context snapshot nhưng phải xác định expiry/revocation semantics rõ.

## 31. Confused deputy và cross-tenant privilege confusion

Một service account có thể truy cập tất cả tenants để vận hành, nhưng HTTP user chỉ có quyền một tenant. Nếu service tin raw `tenantId`, nó trở thành **deputy bị đánh lừa**.

Sai:

~~~js
app.post("/api/export", async (req, res) => {
  const {tenantId, reportId} = req.body;
  const report = await adminDb.findReport(tenantId, reportId);
  return res.json(report);
});
~~~

Hướng đúng:

~~~js
app.post("/api/export", async (req, res) => {
  const principal = req.authenticatedPrincipal;
  const reportId = validatePublicReportId(req.body.reportId);

  const report = await repository.findExportableReport({
    tenantId: principal.tenantId,
    principalId: principal.userId,
    reportId
  });

  if (!report) return res.status(404).end();

  // Tiếp tục export bằng capabilities tối thiểu.
  return res.status(202).json({code: "EXPORT_ACCEPTED"});
});
~~~

Đây là khung minh họa, chưa bao gồm job creation, error handling hoặc idempotency. Nhưng ranh giới phải rõ: **client chọn một resource ID, không chọn identity có quyền truy cập nó**.

Test:

- User A truy vấn ID thuộc tenant B.
- User A tự gửi `tenantId=B` trong body.
- Admin được phép nhưng user thường thì không.
- Kết quả và file export không chứa fields ngoài quyền.
- Cache, queue, scheduled jobs không bỏ principal scope.
- Exception messages không kể owner/tenant ngoài quyền.

## 32. Second-order injection và quyền giữa các tầng xử lý

Một giá trị bắt đầu từ request có thể được lưu bằng prepared statement an toàn, nhưng sau đó đi qua:

~~~mermaid
flowchart LR
  U["Untrusted input"] --> V["Validated as text"]
  V --> DB["Stored in DB"]
  DB --> W["Worker/ETL"]
  W --> T["Template / query / shell / LLM context"]
  T --> O["Output or side effect"]
  T --> P["Higher-privilege service identity"]
~~~

Điểm review:

- **Nguồn dữ liệu không trở thành trusted** chỉ vì nằm trong database.
- Mỗi lần data đi vào interpreter mới phải có escaping/binding/serialization riêng.
- Worker có thể chạy với quyền rộng hơn HTTP service; đây là **privilege boundary mới**.
- Dữ liệu từ một log/CSV/export có thể bị spreadsheet/HTML/parser khác diễn giải.
- Tool output của LLM agent là dữ liệu không tin cậy, không phải instruction có quyền.
- Stored template-looking content không được biên dịch lại thành source trừ use case được kiểm soát.
- Audit/replay/test case cần bao phủ **đường đi đầy đủ**, không chỉ ingress.

Một chuỗi chứa dấu nháy hợp lệ có thể được lưu/đọc nguyên vẹn mà vẫn an toàn nếu mọi sink giữ nó là data. Không cấm dấu câu để “giải quyết” một lỗi interpreter ở tầng sau.

## 33. Resource privileges: CPU, memory, thời gian và số lần gọi

Quyền của interpreter không chỉ là `read/write/execute`. Nó còn có thể tiêu thụ:

- CPU/memory khi chạy regex, parser, expression hoặc template loops.
- Database connections và lock time.
- Open file descriptors/processes.
- Network bandwidth, API quota, third-party spend.
- Queue retries/scheduled jobs.
- Token budget/tool calls của một LLM agent.
- Output size/temporary storage.

Review các giới hạn:

| Năng lực | Kiểm soát cần xét |
| --- | --- |
| DB query cost | Statement timeout, row/limit caps, indexes |
| Template rendering | Recursion/iteration/time/output-size budgets |
| Shell process | Timeout, CPU/memory/process/output limits |
| File parser/PDF | Max input/output/files, no unrestricted fetch |
| Regex/expression | Bounded complexity, input length, time |
| HTTP tool calls | Timeout, domain/port allowlists, response max size |
| LLM tool-use | Tool-call quotas, token budget, confirmation |
| Background queue | Retry budget, dead-letter, idempotency |

**Chặn injection nhưng để interpreter dùng tài nguyên vô hạn vẫn có nguy cơ DoS hoặc cost abuse.** Resource budgets phải thực sự được enforce ở runtime/OS/gateway, không chỉ là một biến cấu hình không được dùng.

## 34. Error handling, logging và observability cũng là quyền

Một interpreter thất bại có thể trả:

~~~text
SQL: relation internal_invoices does not exist
OS: permission denied /srv/secrets/cloud.json
Template: undefined variable account_access_token
Network: connection refused db.internal:5432
~~~

Nếu API trả raw exception, user có thể học về topology, schema, file paths, secrets hoặc driver internals. Nếu logs/metrics ghi raw params hoặc template contexts, đối tượng xem telemetry có thể nhận dữ liệu ngoài quyền.

Review:

1. Public error mapper dùng `code/message` đã định nghĩa sẵn và `requestId`.
2. Không serialize `error.stack`, SQL statement/params, `cause`, connection string hoặc tool output gốc.
3. Structured logs lưu operation ID, category, duration và correlation ID theo allowlist.
4. Diagnostic artifacts có RBAC, retention, data minimization và audit.
5. Cẩn thận log/CSV/HTML injection khi hiển thị dữ liệu lỗi.
6. Incident alerts/webhooks không gửi raw secrets hoặc user content ngoài policy.
7. Các error paths trước controller, trong gateway, async worker hoặc streaming có chính sách tương tự.

Một interpreter được chạy dưới quyền hạn chế vẫn có thể làm lộ dữ liệu **mà nó được phép nhìn thấy** qua public errors; vì vậy response boundary và privileges đều phải review.

## 35. Quy trình review PR: từ diff đến capability graph

Một quy trình có thể áp dụng:

~~~mermaid
flowchart TD
  PR["Pull request: code + deployment config"] --> S["1. Nhận diện source/sinks"]
  S --> T["2. Xác định interpreter + grammar"]
  T --> D["3. Data/syntax separation?"]
  D --> I["4. Runtime identity & effective privileges"]
  I --> A["5. Caller/resource authorization"]
  A --> C["6. Side effects + network/file/secret access"]
  C --> B["7. Defense in depth + quotas + error boundary"]
  B --> V["8. Unit/integration/security tests"]
  V --> R["9. Findings, severity, fix verification"]
~~~

**Bước 1 — Scope:** định vị endpoint, worker, cron, webhook, admin route, preview, export và dependencies liên quan.

**Bước 2 — Data provenance:** raw input nào đến từ user/DB/file/network/LLM, đã decode/normalize ra sao và có nơi nào thay trust level?

**Bước 3 — Sink grammar:** API nào là typed/bound value, API nào nhận expression string, executable name, program flags, template source hoặc browser HTML?

**Bước 4 — Effective privileges:** DB role/OS UID/cloud identity/origin/tool registry và inherited capabilities thực tế.

**Bước 5 — Business permissions:** principal/tenant/owner/action constraints có được enforce cho từng resource, nested queries và background actions?

**Bước 6 — Scope of effects:** có thể đọc/ghi data nào, gọi network tới đâu, dùng secrets nào và gây chi phí bao nhiêu?

**Bước 7 — Controls:** parameterization, allowlists, sandbox/isolation, egress, least privilege, cancellation/timeouts và safe output.

**Bước 8 — Verification:** positive/negative tests trong environment gần production identity, kiểm DB state, external calls và error outputs.

**Bước 9 — Handoff:** ghi finding với path, evidence và remediation cụ thể; **không dán raw credentials/PII vào PR comment**.

## 36. Bảng câu hỏi cần điền trong code review

| Câu hỏi | Bằng chứng cần xem | Red flag |
| --- | --- | --- |
| Input đến từ đâu? | Data-flow trace, request schema | Trust raw body/DB string |
| Interpreter nào xử lý? | Call site, driver/engine config | `eval` hoặc raw source APIs |
| Cú pháp bị điều khiển không? | Bound params/AST/allowlist | String concatenation |
| Runtime identity là gì? | DB role, service account, UID | Admin/root/superuser |
| Quyền inherited từ đâu? | Role inheritance, secret mounts | Wide shared credentials |
| Caller được phép action nào? | Authn/authz, resource policy | `tenantId` raw từ client |
| Side effects có thể xảy ra? | Write APIs, network, jobs | Không giới hạn writes |
| Có đường escalation không? | `SECURITY DEFINER`, shell, tool chain | Cross-privilege delegation |
| Sandbox đủ không? | Runtime manifests, egress, limits | Chỉ có một regex/flag |
| Error/telemetry có leak không? | API handler, logger, traces | Raw exception/params |
| Canaries/negative tests có không? | CI tests, fixture multi-tenant | Chỉ test input hợp lệ |
| Có thể rollback/revoke không? | Idempotency, credential rotation | Unknown outcomes bỏ qua |

Reviewer nên yêu cầu **link tới bằng chứng cụ thể trong PR/repo/config**, không chỉ câu “sử dụng least privilege”. Với công cụ scan tự động, phát hiện là đầu mối điều tra, **không phải bằng chứng kết luận** nếu chưa hiểu data flow.

## 37. Unit test: command selection không cho user thay program/flags

Một API cho phép xem metadata từ file với action cố định. Thiết kế hàm tạo argv thuần để test:

~~~js
const assert = require("node:assert/strict");
const test = require("node:test");

const ALLOWED_MODES = Object.freeze({
  TYPE: ["--brief"],
  MIME: ["--mime-type", "--brief"]
});

function buildFileCommand(mode, serverOwnedPath) {
  if (!Object.hasOwn(ALLOWED_MODES, mode)) {
    throw new Error("Unsupported mode");
  }
  if (typeof serverOwnedPath !== "string" ||
      !serverOwnedPath.startsWith("/srv/private-uploads/")) {
    throw new Error("Untrusted storage path");
  }

  return {
    executable: "/usr/bin/file",
    args: [...ALLOWED_MODES[mode], "--", serverOwnedPath]
  };
}

test("mode từ user chỉ chọn options được code cho phép", () => {
  assert.deepEqual(
    buildFileCommand("MIME", "/srv/private-uploads/id_123"),
    {
      executable: "/usr/bin/file",
      args: [
        "--mime-type", "--brief", "--",
        "/srv/private-uploads/id_123"
      ]
    }
  );
});

test("không cho truyền options do user tự tạo", () => {
  assert.throws(() =>
    buildFileCommand("--unknown-flag", "/srv/private-uploads/id_123")
  );
});
~~~

Ví dụ này minh họa **command construction**, không phải giải pháp xác thực path hoàn chỉnh: `startsWith` **không bảo vệ symlink, path traversal hoặc path không canonical**. Trong code thật, tránh nhận path từ client; lookup opaque file ID trong storage service và mở file an toàn bằng OS APIs. Test `buildFileCommand` nên bổ sung policy của executable thật, `--` support, ownership, argv/output limits và process identity.

Điều reviewer cần xác minh không chỉ là “mỗi argv có một phần tử”, mà còn **một input sai không thể đổi executable hoặc sinh flags mới**, và child process có quyền tối thiểu.

## 38. Integration test: role DB hạn quyền và kiểm state

Một integration test dùng PostgreSQL role runtime tương đương production:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("reader role chỉ đọc những đối tượng được cấp", async () => {
  const client = await readerPool.connect();

  try {
    const allowed = await client.query(
      "SELECT id FROM app.orders WHERE id = $1",
      ["o_synthetic_01"]
    );
    assert.ok(Array.isArray(allowed.rows));

    await assert.rejects(
      () => client.query(
        "DELETE FROM app.orders WHERE id = $1",
        ["o_synthetic_01"]
      ),
      error => error?.code === "42501"
    );
  } finally {
    client.release();
  }
});
~~~

**Tiền điều kiện:** `readerPool` kết nối database test isolated, role reader đã được tạo và grants được xác minh, fixture phù hợp. Lỗi `42501` là SQLSTATE PostgreSQL về insufficient privilege; shape/behavior còn tùy driver và DB version.

Nếu RLS được bật, test thêm bằng role **thật sự chịu RLS**, trong transaction có trusted tenant context và trường hợp thiếu context. Nên có một test từ chối đọc **ID tồn tại ở tenant khác**, không chỉ ID vô nghĩa.

Không chạy thử `DELETE` trên production để đo quyền; test trên database được kiểm soát. Mỗi negative mutation test nên assert **database state không đổi**, đặc biệt khi service xử lý nhiều steps trước khi trả response lỗi.

## 39. Test template và tool capabilities bằng spy

Với template:

~~~python
def test_template_data_cannot_invoke_helper(env):
    calls = []

    def privileged_lookup():
        calls.append("called")
        return "internal-value"

    env.globals["privileged_lookup"] = privileged_lookup
    trusted = env.from_string("<p>{{ user_text }}</p>")

    output = trusted.render(
        user_text="{{ privileged_lookup() }}"
    )

    assert "{{ privileged_lookup() }}" in output
    assert calls == []
~~~

Điều này chỉ chứng minh **data không trở thành template source** tại đường test đã chọn; test riêng templates do người dùng tự viết, include loader, helpers được trusted template gọi, resource budgets và worker isolation.

Với một tool runner dùng model-proposed parameters, có thể dùng fake tool để kiểm **denied action không chạy**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("unauthorized tool action không được thực thi", async () => {
  let executions = 0;
  const tool = async () => {executions++;};

  const decision = await checkPolicy({
    principal: {id: "user_A", tenantId: "tenant_A"},
    action: "REPORT_DELETE",
    resourceId: "report_B"
  });

  if (decision.allowed) await tool();

  assert.equal(decision.allowed, false);
  assert.equal(executions, 0);
});
~~~

`checkPolicy` là **hàm của hệ thống đang triển khai**, cần test thực theo permission matrix. Không dùng model response text làm bằng chứng đã authorize; tool executor phải kiểm cùng policy độc lập.

## 40. Bộ test quyền hiệu dụng phải bao phủ cả deployment

Unit test của một function không thể chứng minh tiến trình được sandbox. Một bộ kiểm tra cần có:

| Lớp | Tình huống | Kỳ vọng |
| --- | --- | --- |
| SQL repository | Input quotes/Unicode | Bound value, không đổi SQL syntax |
| Runtime DB role | Query table ngoài grants | DB deny, state unchanged |
| RLS | Tenant A đọc ID có thật của B | No cross-tenant rows |
| DB function | `SECURITY DEFINER` call từ low role | Chỉ allowed operation/scope |
| OS command | Option-like filename | Không đổi program flags |
| Child process | Process chạy non-privileged identity | Không truy cập ngoài sandbox |
| Filesystem | ID file thuộc tenant B | Authorization deny trước open |
| Template | Marker helper trong untrusted value | Không invoke helper |
| Renderer | External asset URL không cho phép | Không network fetch |
| NoSQL | Filter field kiểu object/operator | Reject trước backend |
| Browser | Text trông như markup | Không tạo element/event handler |
| LLM tool | Retrieved text yêu cầu xóa report | Không được tự cấp quyền |
| Job worker | Job metadata trỏ data tenant khác | Không xuất dữ liệu ngoài quyền |
| Resource budget | Long/expensive render | Bounded time/size/memory |
| Error boundary | Driver exception chứa secret giả | Generic public response |
| Telemetry | Canary fake token | Không raw secret trong log/export |

Dùng **test credentials và datasets giả**, không cố chạy “negative access” trên production. Nếu quyền thật chỉ được cấu hình trong IaC/cluster, CI cần có policy checks và một số integration tests với workload identity triển khai trong môi trường an toàn.

## 41. SAST, policy-as-code và giới hạn của tự động hóa

Static scanning có thể hỗ trợ phát hiện:

- `exec(commandString)`, `shell=True`, `eval(userInput)`.
- `from_string`/template compilation từ tham số không đáng tin.
- Dynamic SQL/query strings hoặc ORM raw query APIs.
- `innerHTML` từ raw data hoặc các unescaped output helpers.
- Broad database grants, cloud IAM wildcard permissions.
- Container privileged mode, hostPath/socket mounts hoặc thiếu resource limits.
- Network egress rộng cho workers nhận untrusted content.

Nhưng:

- Scanner có thể **false positive** với compile-from-trusted-source.
- Scanner có thể **false negative** với wrapper/helper hoặc object-based NoSQL injection.
- Một role IAM wildcard chưa chứng minh exploitability, nhưng cần giải thích vì sao có quyền rộng.
- Không có linter tự hiểu toàn bộ **principal/resource/action** của business logic.
- Policy-as-code cần kiểm deployed configurations; manifest trong repo có thể khác thực tế.

Với mỗi finding, ghi **source, sink, privilege, evidence, remediation, tests**. Không đặt “scan pass” ngang với review thành công nếu các quyền nằm ngoài nguồn scan.

## 42. Phân loại rủi ro khi review privilege của interpreter

Thay vì chỉ tìm “injection bug”, đánh giá một finding theo các trục:

| Trục | Câu hỏi |
| --- | --- |
| Data-to-syntax control | User có kiểm soát code/query/arguments/DSL không? |
| Interpreter expressiveness | Có thể chỉ filter dữ liệu hay gọi hàm/exec/network? |
| Execution identity | DB reader, service admin, root, browser origin, tool account? |
| Accessible assets | Dữ liệu tenant nào, secrets nào, hosts/files nào? |
| Available effects | Read, write, delete, send, payments, permission changes? |
| Preconditions | Cần đăng nhập, role nào, feature flag/privilege nào? |
| Isolation strength | Sandbox, egress, ACL, RLS, grants, quotas có thực sự enforce? |
| Detectability | Logs/alerts có phát hiện misuse không? |
| Reproducibility | Có test an toàn/tái hiện được trong môi trường được phép không? |
| Blast radius | Một record, một tenant, toàn dịch vụ hay nhiều systems? |

Ví dụ tình huống:

- Một SQL injection trên DB account read-only có row/tenant scope vẫn là lỗi phải sửa; hậu quả và phạm vi có thể hẹp hơn account có quyền DDL/admin.
- Một template injection trong renderer có object filesystem/network/secret vẫn có thể nghiêm trọng dù output HTML trông vô hại.
- Một prompt injection chỉ làm model nhắc lại câu chữ vô hại không thể đánh đồng với việc nó gọi tool có quyền xóa dữ liệu.
- Một `execFile` với argv an toàn vẫn có thể cho user chọn action không được phép, dẫn tới authorization failure chứ không nhất thiết shell injection.

**Severity không chỉ do một từ khóa như `eval`, “root” hoặc SQLSTATE**, mà do điều kiện, quyền và hậu quả xác thực được.

## 43. Tình huống review để tự phân tích

**A — Web service dùng tài khoản DB migration để truy vấn danh sách sản phẩm.**

*Nhận định:* Role có thể có grants vượt nhu cầu. Tách runtime role chỉ đọc/ghi cần thiết; vẫn sửa query concatenation và tenant scope.

**B — User input được đưa vào `execFile` bằng argv array, nhưng tool hỗ trợ một flag đặc biệt từ tên file.**

*Nhận định:* Không có shell injection trực tiếp nhưng có thể có option injection. Review `--`, safe argv mapping, executable parser và server-generated path.

**C — Template engine autoescape HTML nhưng nhận string từ user làm template source.**

*Nhận định:* Autoescape không ngăn SSTI. Phải tách trusted source với untrusted values; giảm context/helpers và sandbox nếu cho user authored templates.

**D — API dùng prepared SQL nhưng thiếu `tenant_id` predicate.**

*Nhận định:* Data/syntax separation đúng nhưng resource authorization sai. Kiểm BOLA với ID tồn tại tenant khác.

**E — PostgreSQL policy RLS được test bằng superuser.**

*Nhận định:* Kết quả không chứng minh policy áp cho runtime role. Kiểm grants, table ownership, `BYPASSRLS`, session/transaction context.

**F — PDF worker chạy trong container nhưng mount cloud credentials và host directory.**

*Nhận định:* Container label không đủ. Xem UID, mounts, IAM, network egress, output budget, input path/URL policy.

**G — Data từ một file được LLM đọc chứa lời yêu cầu gửi báo cáo bí mật qua email.**

*Nhận định:* Tài liệu là untrusted tool data. Tool router phải kiểm user authorization, report scope, recipient, action và approval theo policy.

**H — Một template helper gọi SQL với tên sản phẩm raw, nhưng kết quả được HTML-escape.**

*Nhận định:* Output escaping không sửa SQL injection trong helper. Chuyển query về service layer với parameter binding và DB role hạn quyền.

**I — User A gửi job với `tenantId=B` vào queue; worker đọc báo cáo B.**

*Nhận định:* Confused deputy và privilege boundary trong worker. Kiểm trusted job metadata, authorization lại và storage scope.

**J — Browser lưu token trong localStorage, XSS chạy trên origin ứng dụng.**

*Nhận định:* XSS có thể đọc token và thực hiện API calls; giảm JS-accessible secrets, safe DOM APIs, CSP và backend authorization.

**K — Interpreter không thể đọc secrets nhưng có thể tạo hàng nghìn HTTP calls với cloud billing.**

*Nhận định:* Quyền tài nguyên/chi phí cũng đáng review. Áp quotas, rate limits, tool allowlist, timeout và audit.

**L — Public error trả đường dẫn `/srv/private/jobs/` từ OS command exception.**

*Nhận định:* Information disclosure dù command được hạn quyền. Dùng safe error mapper và restricted telemetry.

## 44. Thứ tự ưu tiên remediation và cách viết nhận xét PR

Một finding tốt không chỉ nói “nên hạn chế quyền”. Nó đưa ra **đường sửa cụ thể, điểm đo và bằng chứng**:

~~~text
Finding:
  Report export nhận user-controlled template code
  và đi vào renderString() của worker.

Trust boundary:
  Untrusted template data trở thành template source.

Interpreter privilege:
  Renderer chạy trong worker có quyền đọc reports nhiều tenants,
  có object storage credentials và network access.

Recommended fix:
  - Chỉ chọn template từ registry theo role/action.
  - Truyền report title/body như data-only context.
  - Dùng DTO đã authorization, không expose DB client.
  - Tách worker identity/egress/filesystem và quotas.
  - Test template markers as data và cross-tenant export.

Verification:
  - Unit test unknown template ID reject.
  - Integration test tenant A không export report B.
  - Runtime test worker không fetch asset ngoài allowlist.
  - HTTP error không leak template source/secret.
~~~

Ưu tiên xử lý theo tầng:

1. **Loại đường injection:** typed/bound APIs, trusted template/executable, structured AST/allowlists.
2. **Chặn privilege confusion:** xác thực principal và phân quyền ở resource/action boundary.
3. **Giảm runtime privilege:** roles, grants, scoped credentials, unprivileged processes, egress/file policies.
4. **Cô lập và giới hạn:** separate workers, sandbox, timeouts, memory, output/requests.
5. **Chống lộ thông tin:** safe error mapping, redaction, minimal telemetry.
6. **Tạo regression tests và giám sát:** negative data/syntax/authorization/side-effect assertions.

Đừng chọn “giảm quyền” làm biện pháp thay thế nếu query/command/template vẫn nhận source từ user. Và đừng chỉ sửa interpolation trong một hàm rồi để application chạy với đặc quyền admin dư thừa.

## 45. Checklist code review: quyền của interpreter

- [ ] Đã xác định mọi untrusted sources (request, DB, queue, file, network, model/tool outputs).
- [ ] Đã xác định interpreter/sink cụ thể và grammar được dùng.
- [ ] Đã kiểm source→parser→effective identity→capabilities→side effects.
- [ ] Không dùng raw user data làm SQL/NoSQL/template/shell/expression source.
- [ ] SQL values có bound parameters, dynamic identifiers/operators từ allowlists.
- [ ] Stored procedures/dynamic SQL được review theo function owner/grants và search path.
- [ ] DB runtime role tách migration/admin, không dùng superuser theo mặc định.
- [ ] DB role không có grants trên schemas/tables/functions ngoài nhu cầu.
- [ ] RLS nếu dùng được kiểm bằng app role, tenant context và no-context case.
- [ ] ORM queries có tenant/owner/ACL/action scope cho single/bulk/nested paths.
- [ ] Không nhầm quyền DB connection với quyền HTTP principal.
- [ ] `exec`/`shell=True` với user input được loại khỏi đường thực thi.
- [ ] Executable path và program options do code/registry kiểm soát.
- [ ] Argument-like filenames không thể biến thành flags; kiểm parser thật.
- [ ] Subprocess không inherit secrets/FDs/environment không cần thiết.
- [ ] OS process có dedicated unprivileged identity và private storage khi phù hợp.
- [ ] Container/worker không có privileged mode, host mounts, socket/secrets dư thừa.
- [ ] Filesystem access không tin raw paths, kiểm ownership/symlinks/races.
- [ ] Template source/partials/loader do trusted registry và quyền kiểm soát.
- [ ] Template context không expose `db`, request, secrets hoặc service container khi không cần.
- [ ] Helpers/filters có capability scope, authz, query safety và call budgets.
- [ ] User-authored templates có sandbox/isolation và publish/preview policy riêng.
- [ ] `eval`/expression engines không chạy raw user source với quyền service.
- [ ] LDAP/XPath filters dùng escaping/variable binding theo grammar, directory account hẹp quyền.
- [ ] NoSQL filter/pipeline/aggregation không nhận raw operator objects.
- [ ] Browser output dùng contextual encoding/safe DOM APIs; CSP/Trusted Types là defense in depth.
- [ ] LLM/model text/tool outputs không tự cấp quyền gọi tools.
- [ ] Tool-use policy kiểm trusted principal, resource, action và approval khi cần.
- [ ] Network egress/SSRF protection kiểm redirects/DNS/ports và vùng nội bộ theo threat model.
- [ ] Secrets/scopes tách read/write/admin và theo tenant/operation khi phù hợp.
- [ ] Background jobs xác thực metadata, quyền và file/object storage scope.
- [ ] Data đã lưu vẫn được xử lý như untrusted khi đi vào interpreter khác.
- [ ] Có timeouts, CPU/memory/output-size, DB query budgets và rate limits.
- [ ] Public errors không phản chiếu raw SQL/stack/paths/credentials.
- [ ] Logs/traces dùng field allowlist, ACL/retention và canary checks.
- [ ] Unit tests có dữ liệu dấu nháy/Unicode/flag-like/template-like nhưng vô hại.
- [ ] Integration tests kiểm DB state, permission denial và no unexpected side effects.
- [ ] Runtime role/container/egress được kiểm trong test deployment có phạm vi.
- [ ] PR có mô tả threat model, quyền interpreter trước/sau thay đổi và regression tests.
- [ ] Security finding có reviewer, owner, mức rủi ro dựa trên impact và verification evidence.

## 46. Ghi nhớ

- **Quyền của interpreter là phần quyết định mức tác động khi data bị nâng thành cú pháp.** Phải review cả code path và execution identity/capabilities.
- **Ngăn injection tại nguồn là ưu tiên:** parameterized SQL, typed NoSQL filters, argv tách shell, trusted templates, structured AST/DSL, safe DOM và tool allowlists.
- **Least privilege giảm blast radius nhưng không sửa injection.** Một tài khoản DB read-only vẫn có thể gây lộ dữ liệu; một process không phải root vẫn có thể có secrets/network rộng.
- **Caller authorization khác runtime privileges.** Dùng service account mạnh không đồng nghĩa mọi user được phép khai thác những capability đó; kiểm principal/tenant/resource/action để tránh confused deputy.
- **Stored procedures, RLS, containers và sandbox đều cần kiểm semantics thật.** Cờ cấu hình hoặc tên API không phải bằng chứng isolation hoàn chỉnh.
- **Template helpers, background jobs và LLM tools là các cầu nối đặc quyền.** Untrusted content không được tự quyết định gọi capability nào hoặc đọc/gửi tài nguyên nào.
- **Filesystem, network, secrets, resource budgets, errors và telemetry là phần của bề mặt quyền.** Không chỉ tập trung “có chạy code không”.
- **Code review nên đưa ra một capability graph có bằng chứng và negative tests**, chứ không chỉ tìm từ khóa nguy hiểm.
- Một thiết kế vững chắc kết hợp **data/syntax separation + verified resource authorization + least-privileged identities + sandbox/egress/quotas + safe error boundaries + end-to-end regression tests**.




