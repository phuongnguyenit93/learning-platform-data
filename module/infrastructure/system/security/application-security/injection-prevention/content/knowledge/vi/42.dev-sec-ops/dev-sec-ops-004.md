# Dependency update

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **cập nhật dependency là một hoạt động DevSecOps phòng chống injection**, không chỉ là tăng số phiên bản hoặc xử lý cảnh báo từ công cụ quét.
- Nhận diện các thư viện nằm trên **ranh giới dữ liệu → cú pháp**: SQL/NoSQL driver, ORM, query builder, LDAP/XPath client, shell/process wrapper, template engine, HTML sanitizer, URL parser, CSV writer, deserializer, GraphQL và LLM/tool SDK.
- Phân biệt **direct dependency, transitive dependency, development/build dependency, runtime dependency**, cấu phần được đóng gói nhưng không thực sự chạy và thành phần nằm trong container/base image.
- Xây quy trình từ **inventory/SBOM → advisory/impact analysis → chọn bản sửa → đánh giá khác biệt về ngữ nghĩa → kiểm thử → phát hành có kiểm soát → giám sát → đóng finding**.
- Hiểu rõ các giới hạn của CVE/CVSS, semver, dependency bots, vulnerability scanners, lockfile và SBOM: mỗi cơ chế cho một loại bằng chứng, không cơ chế nào tự chứng minh code chống injection an toàn.
- Thiết kế kiểm thử hồi quy xác nhận **data vẫn là data** khi nâng thư viện: parameter binding, allowlisted SQL/NoSQL structure, HTML/URL context, template rendering, shell argv, schema validation và quyền thực thi tool.
- Giảm rủi ro supply chain qua **nguồn gói tin cậy, pinning, kiểm integrity/provenance khi có, review changelog, tránh scripts không cần thiết, CI với quyền tối thiểu**.
- Xử lý cập nhật gấp khi có lỗ hổng bị khai thác, cùng chiến lược giảm thiểu tạm thời, compatibility matrix, canary rollout, rollback và ghi nhận ngoại lệ có thời hạn.
- Xây checklist dùng trong pull request, pipeline CI/CD và vận hành, gắn các chỉ số có ý nghĩa với hiệu quả khắc phục thực tế.

Bài thuộc chương **DevSecOps** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nội dung module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này chỉ tập trung vào **Dependency update** trong vòng đời đó. Không có ràng buộc bổ sung vì `SPECIAL_NOTE` được truyền rỗng.

## 1. Dependency update giải quyết vấn đề gì?

Ứng dụng không tự viết mọi parser, serializer hoặc query driver. Nó sử dụng thư viện để:

- Chuyển JSON/HTTP bytes thành object.
- Bind giá trị vào database query.
- Biên dịch template, escape HTML, sanitize rich text.
- Phân tích URL, XML, Markdown hoặc archive.
- Kết nối LDAP, MongoDB, GraphQL, search engine.
- Gọi tiến trình con, gửi request hoặc sử dụng LLM/tool SDK.

Một lỗi trong các thành phần này có thể tạo điều kiện cho dữ liệu được diễn giải thành **SQL, shell, template, HTML/JS, XPath/LDAP hoặc tool instruction** ngoài ý định. Cập nhật có thể bổ sung kiểm soát, sửa parser bug, chặn bypass hoặc thay đổi API mặc định.

Tuy nhiên, **cập nhật một thư viện không tự sửa ứng dụng đang ghép chuỗi SQL, dùng `shell=True` hoặc gọi `innerHTML` với raw user input**. Dependency update là một lớp của phòng vệ tổng thể, cần kết hợp sửa source→sink và kiểm quyền.

## 2. Ranh giới dữ liệu → cú pháp là tâm điểm đánh giá bản cập nhật

~~~mermaid
flowchart LR
  A["Untrusted request, DB value, document"] --> B["Parser / decoder dependency"]
  B --> C["Schema + authorization"]
  C --> D["Query / template / command / output adapter"]
  D --> E["Interpreter or downstream sink"]
  E --> F["DB changes, HTML, external calls"]
  G["Dependency update"] -. "Có thể đổi parser và data/syntax behavior" .-> B
  G -. "Có thể đổi escaping, quoting, protocol semantics" .-> D
  H["Regression invariants"] --> E
~~~

Với mỗi thư viện được cập nhật, reviewer phải hỏi:

1. Nó xử lý input nào?
2. Input đó đến từ vùng tin cậy nào?
3. Thư viện chỉ parse data hay có quyền thực thi biểu thức/lệnh?
4. Phiên bản mới thay đổi cách **decode, normalize, quote, bind hoặc serialize** không?
5. Defaults, options, extension points, escape functions hoặc helper APIs có đổi không?
6. Nếu behavior thay đổi, dữ liệu hợp lệ và authorization có còn đúng không?
7. Có một lớp downstream nào **render/parse lại** output của thư viện không?

Một bản vá có thể đúng về bảo mật nhưng làm ứng dụng dựa vào hành vi cũ bị lỗi; đó là lý do phải kiểm cả **security invariants lẫn functional correctness**.

## 3. Direct, transitive, build và runtime dependencies

| Loại | Ý nghĩa | Ví dụ bề mặt cần xem |
| --- | --- | --- |
| Direct | Project khai báo phụ thuộc trực tiếp | ORM, template engine, API client |
| Transitive | Do package khác kéo vào | Parser, HTML sanitizer submodule, HTTP client |
| Runtime | Thực sự có mặt khi service chạy | Database driver, renderer, web framework |
| Build/development | Chạy ở CI/build/test | Bundler, code generator, linter, test runner |
| Container/OS | Base image hoặc package hệ thống | OpenSSL, libc, image/PDF converters |
| Vendored/embedded | Nguồn hoặc binary được chép vào ứng dụng | Copy của JS parser, bundled archive library |
| External managed service | Runtime do provider vận hành | Managed DB/search/LLM service API |

Một dependency có thể đồng thời thuộc nhiều loại, ví dụ direct runtime dependency. **Transitive không đồng nghĩa ít nguy hiểm**: một parser gián tiếp có thể nằm ngay trên đường nhận dữ liệu không tin cậy.

Ngược lại, một package cảnh báo trong toolchain chỉ chạy trên build agent cô lập có threat model khác thư viện đang xử lý HTTP requests production; vẫn cần đánh giá cả nguy cơ supply chain và quyền CI.

## 4. Dependency graph và đường thực thi quan trọng hơn tên package

~~~mermaid
flowchart TD
  APP["Web service"] --> ORM["ORM (direct)"]
  ORM --> SQL["SQL driver (transitive)"]
  APP --> TMP["Template renderer (direct)"]
  TMP --> ESC["Escaper / HTML helper (transitive)"]
  APP --> MARK["Markdown extension (direct)"]
  MARK --> SAN["HTML sanitizer (transitive)"]
  APP --> SDK["Tool / LLM SDK (direct)"]
  SDK --> HTTP["HTTP/URL parser (transitive)"]
~~~

Để xác định có cần cập nhật gấp, hãy liên hệ:

- Package nào mang advisory hoặc behavior change?
- Service/build nào chứa package đó?
- Đường code nào gọi tới API có ảnh hưởng?
- Untrusted input có thể đi tới đường code đó không?
- Config có bật tính năng bị ảnh hưởng không?
- Runtime identity có quyền gì nếu dữ liệu bị diễn giải sai?
- Có defense in depth nào thật sự giảm phạm vi tác động không?

**“Có trong lockfile” không đủ khẳng định lỗ hổng khai thác được**, cũng không đủ khẳng định an toàn nếu scanner không tìm ra advisory.

## 5. Inventory và SBOM: biết chính xác đang chạy gì

SBOM (*Software Bill of Materials*) có thể mô tả:

- Package name, ecosystem, version, qualifiers/purl.
- Dependency relationships.
- Thành phần trực tiếp/gián tiếp, scope.
- Hash/identifiers, nguồn build nếu tooling hỗ trợ.
- Metadata về artifact/image và phiên bản được triển khai.

Các chuẩn trao đổi phổ biến là **CycloneDX** và **SPDX**. Một SBOM hữu ích khi nó gắn với **build artifact thực** và có thể đối chiếu phiên bản đã triển khai. SBOM từ một manifest chưa lock hoặc từ working tree chưa build có thể không phản ánh production.

Câu hỏi kiểm tra:

1. Có cả JavaScript/Python/Java/Go hoặc đa ngôn ngữ trong monorepo không?
2. Container/base image và binary đóng gói bên ngoài được thống kê chưa?
3. Có package được vendor/bundle nhưng scanner manifest không thấy không?
4. Có dependencies được tải lúc runtime/dynamic plugin không?
5. Có artifact, commit, build ID và environment link đến SBOM không?
6. SBOM có được cập nhật cùng lần build không, hay stale?
7. Có thể truy vết một advisory đến các service đang chạy để ưu tiên xử lý không?

Không cần công bố SBOM công khai nếu nó chứa thông tin hạ tầng nhạy cảm; quản lý quyền truy cập phù hợp.

## 6. Advisory: CVE, CWE, CVSS, OSV và thông tin nhà cung cấp

Các nguồn điều tra có thể gồm:

- **Advisory của maintainer/vendor** và release notes chính thức.
- **CVE** và **NVD** cho định danh/mô tả lỗ hổng đã công bố.
- **OSV** và advisory databases theo hệ sinh thái package.
- **CWE** để phân loại bản chất lỗi (ví dụ injection hoặc improper neutralization).
- **CVSS** để hỗ trợ đánh giá mức nghiêm trọng kỹ thuật.
- Bản sửa/source diff, issue/commit công khai khi có và đáng tin.
- Threat intelligence về dấu hiệu bị khai thác, nếu phù hợp hệ thống.

**Không nên lấy một điểm CVSS làm quyết định cuối cùng**. Một bug liên quan template engine được bật trên public email preview có thể khác cùng package ở tool offline không xử lý input ngoài.

Ngược lại, một dependency chưa có CVE có thể vẫn chứa behavior sai với cách ứng dụng sử dụng. Tìm hiểu **affected versions, affected feature, preconditions, fixed versions và workaround** là bước quan trọng.

## 7. Đánh giá khả năng ảnh hưởng thực tế

Một bản ghi triage nội bộ:

~~~yaml
findingId: DEP-2026-TEST-017
component: example-template-engine
affectedRange: "<version-range-from-advisory>"
deployedVersion: "example-current-version"
affectedFeature: "dynamic template compilation"
reachableFrom: "public preview endpoint"
untrustedInput: true
runtimeCapability: "render service with network disabled"
fixStrategy: "upgrade + stop compiling untrusted source"
verification: "integration test and runtime egress checks"
status: TRIAGED
~~~

Đây là **dữ liệu minh họa**, không phải advisory có thật hoặc yêu cầu tạo file YAML. Trường `affectedRange` phải được đối chiếu nguồn chính thức trong công việc thực.

Những phân loại hữu ích:

- **Affected/reachable:** code thực sử dụng tính năng chịu ảnh hưởng.
- **Affected/not currently reachable:** package tồn tại nhưng đường lỗi không được gọi trong deployment hiện tại.
- **Not affected by configuration:** tính năng/vulnerable mode không được bật theo evidence.
- **Uncertain:** chưa xác minh được vì reflection/plugin/dynamic loader hoặc thiếu telemetry.
- **Not applicable:** package/sản phẩm khác, version không thuộc affected range, false match.

Mỗi quyết định `not affected` nên có **bằng chứng, owner và thời điểm review**, không chỉ lời nhận xét “internal only”.

## 8. Severity phải bao gồm quyền và tác động của sink

Khi đánh giá ưu tiên, xét ít nhất:

| Trục | Câu hỏi |
| --- | --- |
| Exposure | Public HTTP, partner API, job hay offline build? |
| Source control | User có sửa input, file, URL, prompt hoặc template không? |
| Reachability | Dữ liệu có tới parser/path bị ảnh hưởng không? |
| Grammar | Parser chỉ đọc text hay có script/query/helper capabilities? |
| Privilege | DB role, OS UID, cloud tokens, tool permissions rộng đến đâu? |
| Blast radius | Một field, một tenant hay nhiều services? |
| Exploit conditions | Cần auth, feature flag, cấu hình đặc biệt hay privilege? |
| Controls | Authorization, typed API, sandbox, egress, output limits có enforce? |
| Availability | Có bản vá, workaround hoặc cô lập tạm thời không? |
| Evidence quality | Có advisory/source diff/test tái hiện đáng tin không? |

Một dependency update cần ưu tiên có thể xuất phát từ lỗ hổng injection đang reachable, hoặc **khắc phục code sử dụng API dễ lỗi** dù package chưa được gắn CVE. Không dựa vào “không public” như bằng chứng không có rủi ro.

## 9. Cập nhật không chỉ là `npm update` hoặc đổi version string

Một thay đổi dependency có thể kéo theo:

- Thay đổi **transitive resolution**.
- New default parser/escape/sanitizer behavior.
- New exposed methods/helpers.
- Runtime engine hoặc language version yêu cầu cao hơn.
- Phá tương thích kiểu dữ liệu từ JSON/ORM/GraphQL.
- Thay đổi API đã deprecated.
- Khác biệt output HTML/email/PDF.
- New install/build scripts và network access lúc build.
- Thay đổi package provenance/ownership hoặc publishing process.
- Thay đổi native binary/ABI hoặc OS libraries.

Vì thế cần review **lockfile diff**, release notes, affected feature, tests, rollout và monitoring. Tăng version số không phải là một kiểm chứng bảo mật.

## 10. Security invariants cần giữ nguyên qua dependency update

Một update được coi là tốt khi các bất biến quan trọng vẫn đúng:

~~~text
DATA/SYNTAX:
  Untrusted values không đổi SQL, shell, template, DOM source.

AUTHORIZATION:
  Không đọc/ghi resources ngoài quyền principal/tenant.

OUTPUT:
  Text hiển thị như text; URL/header/CSV đúng sink.

ERRORS:
  Không lộ SQL/query params, file paths, stack, credentials.

SIDE EFFECTS:
  Không phát sinh thêm query, command, email, network call.

RESOURCES:
  Parsing/rendering có bounded time, size, memory, concurrency.

COMPATIBILITY:
  Input hợp lệ vẫn được chấp nhận; output/business meaning đúng.
~~~

Không nên đặt mục tiêu “mọi input chứa dấu nháy hoặc dấu góc đều bị reject”. **Dữ liệu hợp lệ phải hoạt động** khi được giữ đúng ở vai trò data.

## 11. Baseline và phiên bản kiểm thử phải có thể tái lập

Trước khi nâng package:

1. Xác định commit, lockfile và build image của baseline.
2. Tạo synthetic data fixtures, test principals A/B và DB/container cô lập.
3. Ghi lại contract behavior của phiên bản hiện tại.
4. Chạy unit/integration/security regression suite trước khi thay đổi.
5. Ghi lại các lỗi đã biết để không gán nhầm cho bản cập nhật.
6. Ghi branch/PR build ID, test corpus version và runtime config quan trọng.
7. Không copy production secrets hoặc dữ liệu khách hàng sang fixture.
8. Đảm bảo baseline kiểm bằng **đúng entrypoints** của production, không chỉ mock utilities.

Nếu kết quả sau update khác baseline, phải phân biệt **sửa lỗi mong muốn**, thay đổi semantics có chủ đích và regression. Baseline có thể đang chứa bug nên **không phải luôn là chuẩn đúng về security**.

## 12. Vòng đời cập nhật dependency trong DevSecOps

~~~mermaid
flowchart TD
  INV["Inventory + SBOM + advisories"] --> TRI["Impact/reachability triage"]
  TRI --> SEL["Choose patched release or mitigation"]
  SEL --> PATCH["PR: manifest + lockfile + code adaptations"]
  PATCH --> TEST["Unit + integration + security invariants"]
  TEST --> REV["Diff review + supply-chain checks"]
  REV --> STAGE["Staging / canary rollout"]
  STAGE --> MON["Observe errors, safety, latency"]
  MON --> DEC{"Acceptance criteria met?"}
  DEC -->|"Yes"| PROD["Controlled production rollout"]
  DEC -->|"No"| FIX["Fix / rollback in supported way"]
  FIX --> TEST
  PROD --> CLOSE["Verify deployed artifact + close finding"]
~~~

Một pipeline tốt tạo **traces of decisions**: ai đánh giá affected range, vì sao chọn version, các test nào chạy, artifact được phát hành có đúng dependency mới và có cơ chế rollback không.

## 13. Database driver: kiểm lại parameter binding, không chỉ API names

Một SQL driver update có thể thay behavior:

- Cách truyền prepared statement parameters.
- Mapping `NULL`, booleans, arrays, dates và binary values.
- Type inference/cast, encoding hoặc server-side preparation.
- Quoting identifiers, nếu driver có API đó.
- Multiple statements, batching, cancellation và timeout semantics.
- Connection pooling, transaction/session state và error mapping.

Một repository dùng PostgreSQL `pg`:

~~~js
async function findByName(client, tenantId, name) {
  return client.query(
    `SELECT id, name
       FROM customers
      WHERE tenant_id = $1 AND name = $2`,
    [tenantId, name]
  );
}
~~~

Update acceptance criteria:

1. Query **text/structure** không chứa `name` nối vào source.
2. Driver bind `name` đúng khi có apostrophe, Unicode, newline hoặc ký tự template-looking.
3. Tenant ID lấy từ trusted principal, không từ raw body.
4. Không đọc hàng khác tenant.
5. Không thay đổi transaction isolation/commit behavior ngoài chủ đích.
6. Không lộ raw SQL/parameter trong public error.
7. Statement cancellation/timeout vẫn hoạt động khi input dài hoặc truy vấn nặng.

**Driver an toàn không sửa raw SQL được dựng bằng string concatenation trong repository.** Nếu source đang sai, update và refactor query phải có tests riêng.

## 14. ORM/query builder update: raw APIs và structural arguments

ORM thường tự parameterize **values**, nhưng một số APIs nhận SQL fragments, raw expressions, column names hoặc order definitions. Khi nâng phiên bản:

- Kiểm raw query APIs có đổi semantics hoặc đánh dấu unsafe không.
- Kiểm sanitizer/identifier quoting không bị lạm dụng cho values.
- Kiểm `orderBy`, `where`, `select`, `include`/relations và filter operators có yêu cầu kiểu mới.
- Kiểm default scope hoặc tenant/soft-delete filters có còn được áp.
- Kiểm SQL được sinh trong các nested queries, bulk updates và migrations.
- Kiểm pagination/order deterministic để tránh pagination leak khi thay planner.
- Kiểm async context/connection transaction propagation.

Một code smell:

~~~ts
// Nguy hiểm nếu input.orderBy là raw SQL expression.
const rows = await orm.queryRaw(
  `SELECT * FROM orders ORDER BY ${input.orderBy}`
);
~~~

Hướng thay:

~~~ts
const ORDER_BY = {
  NEWEST: "created_at DESC, id DESC",
  OLDEST: "created_at ASC, id ASC"
} as const;

function trustedOrderBy(code: string): string {
  if (!Object.hasOwn(ORDER_BY, code)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  return ORDER_BY[code as keyof typeof ORDER_BY];
}
~~~

Khi dùng ORM thật, ưu tiên typed order API thay SQL string. **Đoạn code chỉ minh họa registry; không nên tự thay thế mọi capability của query builder bằng interpolation thủ công.**

## 15. NoSQL driver/search DSL: schema object là ngữ pháp

Một upgrade NoSQL/search library có thể thay:

- Object-to-query serialization.
- Xử lý operator keys, dotted field names và nested objects.
- Escaping cho query strings hoặc regex.
- Script/search-expression APIs.
- Aggregation stages, pagination, sorts và projections.
- Implicit type conversion hoặc empty-filter behavior.

Không chuyển raw object vào engine:

~~~js
// Không an toàn nếu request body tự quyết định operators.
const query = req.body.filter;
const rows = await collection.find(query).toArray();
~~~

Sửa bằng builder có cấu trúc do server sở hữu:

~~~js
function buildFilter(principal, input) {
  const allowed = new Set(["OPEN", "CLOSED"]);
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("INVALID_FILTER");
  }

  if (input.status !== undefined &&
      (typeof input.status !== "string" ||
       !allowed.has(input.status))) {
    throw new Error("INVALID_STATUS");
  }

  return {
    tenantId: principal.tenantId,
    ...(input.status === undefined ? {} : {
      status: input.status
    })
  };
}
~~~

Test sau update trên backend thật: object-looking input trong trường string bị từ chối; không có operator injection; query luôn gắn tenant/owner scope; fields nhạy cảm không lộ. **Không đánh giá chỉ bằng snapshot object builder**.

## 16. Template engine update: source/data và helper capability

Đổi phiên bản Jinja2, Nunjucks, Handlebars hoặc engine tương tự có thể ảnh hưởng:

- Autoescape mặc định.
- Cú pháp template, expression parsing và undefined-variable behavior.
- Raw/unescaped output helpers.
- Sandboxed attribute access.
- Template inheritance/partials/includes và loader resolution.
- Custom filters/helpers có thể gọi file, DB, network.
- Cache compiled templates và tenant scoping.
- Ký tự Unicode, markup-escaping và cách biểu diễn errors.

Một invariant cần giữ:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
trusted = env.from_string("<p>{{ name }}</p>")

result = trusted.render(name="Người dùng {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in result
~~~

Ở đây `from_string` nhận **hằng template do ứng dụng sở hữu**. Nếu source là raw user text, có thể phát sinh SSTI; cập nhật engine **không thay biện pháp tách source và data**.

Regression suite cần kiểm:

- Delimiters trong data không bị đánh giá lần hai.
- HTML-looking text được escape đúng context.
- Không gọi helper ngoài dự kiến.
- Unknown template IDs/paths bị từ chối.
- Sandbox/loader/filesystem/network settings đúng phiên bản mới.
- Public errors không lộ source, file paths hoặc secrets.

## 17. HTML sanitizer update: bảo vệ XSS nhưng phải test ở DOM thật

HTML sanitizer có thể thay tag/attribute allowlist, URL protocol policy, CSS handling hoặc cách chuẩn hóa DOM khi nâng phiên bản. Một test chỉ so string output có thể bỏ sót browser parsing behavior.

Các câu hỏi:

1. Ứng dụng có cần rich HTML hay chỉ cần plain text?
2. Sanitizer chạy **sau bước tạo HTML cuối cùng** không?
3. Có xử lý URL-bearing attributes, SVG/MathML và namespaced content theo policy không?
4. Có dependency nào decode/mutate output **sau sanitization** không?
5. Sanitizer phía server và client có cùng version/config không?
6. Dữ liệu sanitized có bị đưa vào template engine rồi render lại không?
7. Có fallback dùng raw HTML sink nếu sanitizer ném lỗi không?

Ví dụ test định hướng bảo vệ:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("rich content chỉ tạo tag được phép", () => {
  const input = "<strong>Tin</strong> <custom-tag>Nội dung</custom-tag>";
  const output = sanitizeForArticleHtml(input);

  // sanitizeForArticleHtml là adapter thực của ứng dụng.
  const fragment = renderIntoTestDOM(output);

  assert.equal(fragment.querySelectorAll("strong").length, 1);
  assert.equal(fragment.querySelectorAll("custom-tag").length, 0);
});
~~~

Các functions `sanitizeForArticleHtml` và `renderIntoTestDOM` cần được dự án cung cấp và test trong môi trường browser/DOM tương thích. Không coi tên hàm “sanitize” là bằng chứng đã kiểm chính sách.

## 18. Markdown parser: raw HTML, links và rendering order

Một Markdown parser update có thể thay:

- Cho phép raw HTML, extensions hoặc custom rendering rules.
- Autolinks, URL scheme handling và image processing.
- Cách parse HTML entities, Unicode, nested emphasis hoặc code blocks.
- Cách kết hợp plugin syntax của ứng dụng.
- Output HTML mà downstream sanitizer sẽ xử lý.

Pipeline gợi ý khi thật sự cần rich text:

~~~text
Untrusted Markdown text
  ↓
Markdown parser có cấu hình rõ
  ↓
HTML được sinh
  ↓
Sanitizer cho phép tags/attributes/schemes theo policy
  ↓
Safe HTML sink
~~~

Test các trường hợp:

- Nội dung Markdown trông như HTML không sinh elements ngoài allowlist.
- Links/images chỉ có URL protocol và host được phép khi use case yêu cầu.
- Không có thay đổi HTML **sau bước sanitize cuối**.
- Không tự nhúng input Markdown vào template source hoặc inline JS.
- Unicode và Markdown hợp lệ vẫn hiển thị đúng, không chặn vô cớ.

Nếu chức năng chỉ cần xem text, **dùng text rendering** thường ít bề mặt parser hơn Markdown→HTML.

## 19. URL/HTTP client update: nguy cơ SSRF và open redirect

Library parse URL hoặc HTTP client đổi version có thể ảnh hưởng:

- Canonical hostname/IDN processing.
- Redirect following, proxy variables và header forwarding.
- URL credentials, ports, default schemes.
- Request serialization và percent-encoding.
- DNS resolution, connection reuse và TLS behavior.
- Response decompression/content length/timeouts.

Một URL validator minh họa:

~~~js
function approveAssetUrl(rawUrl) {
  const url = new URL(rawUrl);
  if (url.protocol !== "https:" ||
      url.origin !== "https://assets.example.test" ||
      url.username || url.password) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

**Đây chưa phải bộ chống SSRF hoàn chỉnh.** Khi server fetch URL, phải enforce redirect target mỗi hop, DNS/resolved address restrictions, private/metadata network policy và egress ở runtime theo threat model.

Sau HTTP client update, regression cần kiểm không **gửi bearer tokens/cookies đến host ngoài allowlist** và không tự theo redirects vào nội bộ. Cũng kiểm **URL serialization** khi đưa vào HTML attribute hoặc location header.

## 20. Shell/process wrapper update và option injection

Một process library update có thể đổi cách build argv, shell invocation, encoding, environment inheritance hoặc timeout/error behavior.

Không dùng:

~~~python
# Không an toàn: user data trở thành shell source.
import subprocess
subprocess.run("convert " + user_filename, shell=True)
~~~

Ưu tiên:

~~~python
from subprocess import run

def inspect_owned_file(server_owned_path: str) -> str:
    result = run(
        ["/usr/bin/file", "--", server_owned_path],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=3,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
    )
    return result.stdout[:4096]
~~~

Ví dụ trên chỉ áp dụng nếu executable Linux `/usr/bin/file` và marker `--` có semantics được xác minh; `server_owned_path` phải do service resolve theo ID và quyền, không lấy raw path từ client.

Test sau update:

- Không có fallback về shell.
- Executable path do trusted config sở hữu.
- Filename bắt đầu bằng `-` không thành option.
- Không thêm flags từ user string.
- Subprocess không inherit secrets không cần.
- Timeouts và output byte caps thực sự enforce.
- Errors không leak environment, file paths hoặc stdout nhạy cảm.

## 21. LDAP/XPath clients: phải đúng grammar và account scope

LDAP clients có thể thay escaping DN/filter, referral handling hoặc attribute selection. XPath/XML parsers có thể thay expression support, external entity loading hoặc extension functions.

Không dùng cùng encoder cho:

- LDAP search filter.
- LDAP distinguished name (DN).
- XPath string literal/variable.
- XML attribute/text output.

Các ngữ pháp này khác nhau. Ưu tiên structured/binding APIs khi có; nếu không, dùng encoder **đúng context của thư viện/phiên bản** và test input chứa dấu đặc biệt như `(`, `)`, `*`, quote và backslash dưới dạng dữ liệu.

Review thêm:

- LDAP bind account chỉ có attributes/entries cần thiết.
- Base DN/search scope cố định hoặc allowlisted.
- Không để user chọn arbitrary filter operators.
- XML external entities/network không bật ngoài mục đích.
- Query result không vượt quyền caller.
- Timeout/response size/recursion có giới hạn.

**Nâng client library có thể sửa một parser bug nhưng không thay việc cần authz trên directory/data.**

## 22. Deserialization, XML/YAML và archive dependencies

Các thư viện deserialize hoặc giải nén có thể thay:

- Safe/unsafe object constructors hoặc polymorphic type handling.
- YAML custom tags, XML entities và parser extensions.
- Nested data limits, object depth hoặc memory behavior.
- Zip/tar entry path normalization và symlink semantics.
- MIME sniffing/content type detection.
- File overwrite policy hoặc temporary file handling.

Nguyên tắc:

~~~text
Untrusted bytes
  → data-only parser / safe loader
  → bounded sizes/depth
  → strict DTO/schema
  → trusted business operation
~~~

Không cho raw `typeName`/`className` hoặc archive entry paths chọn arbitrary runtime class, filesystem destination hay executable.

Ví dụ:

~~~python
import yaml

def parse_public_settings(raw: str) -> dict:
    result = yaml.safe_load(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected an object")
    allowed = {"theme", "language"}
    if set(result) - allowed:
        raise ValueError("Unsupported fields")
    return {key: result[key] for key in allowed if key in result}
~~~

`safe_load` giảm một số nguy cơ từ YAML constructors, **không tự thực thi domain validation hoặc resource limits**. Phải hạn chế kích thước trước parse, kiểm value types/ranges và dùng library/config được duyệt. Không thay “safe loader” bằng generic deserialize API chỉ vì major version mới hỗ trợ.

## 23. GraphQL/gRPC updates: typed transport chưa đủ

GraphQL server, schema tooling và gRPC framework updates có thể thay:

- Query/variable coercion và scalar parsing.
- GraphQL depth/complexity validation.
- Resolver execution order, batching và caching.
- Error formatting và debug extensions.
- Schema introspection, federation hoặc persisted operations.
- gRPC interceptors, metadata forwarding và authentication.
- Streaming/cancellation/deadline propagation.

Test sau update:

1. Không đưa `args.filter` raw vào NoSQL/ORM interpreter.
2. Authorization vẫn được kiểm ở nested fields và resource resolver.
3. Alias/fragments/batching không bỏ qua limits.
4. Cache/DataLoader scoped theo principal/tenant.
5. HTTP status/GraphQL error/gRPC status không leak raw SQL/stack/secret.
6. Transport authentication không bị nhầm với user authorization.
7. Parser changes không bất ngờ cho phép filter/operation ngoài contract.

Một `ID!` hoặc protobuf `string` là typed transport **không tự chứng minh ID thuộc quyền caller**. Dependency update không được khiến handler bỏ những check nghiệp vụ này.

## 24. LLM SDK/tool client: role, tool schema và prompt injection

Khi nâng LLM SDK, agent framework, retrieval tool hoặc tool-calling adapter, cần xem:

- Cách truyền message roles và tool results.
- Structured output/tool function definitions có đổi format không.
- Parser trả tool arguments có còn validate như untrusted object không.
- Tool execution có tự động được bật thêm không.
- Streaming partial/tool-call retries có gây side effects lặp không.
- RAG search, file/document connectors có giữ principal/tenant scope không.
- Error/retry telemetry có log full prompts, retrieved docs hoặc credentials không.
- Model/tool default và policy version có đổi ngoài kế hoạch không.

Ranh giới cốt lõi:

~~~mermaid
flowchart TD
  D["Untrusted retrieved text / tool result"] --> L["LLM context"]
  L --> P["Proposed tool call"]
  P --> SC["Server-owned tool schema/registry"]
  SC --> AU["Principal + resource + action authz"]
  AU --> TC["Scoped tool adapter"]
  TC --> R["Side effect + audit receipt"]
  D -. "Không tự cấp quyền" .-> TC
~~~

Model output **là proposal**, không phải authorization. Một SDK update có thể giúp xử lý JSON/schema tốt hơn, nhưng backend vẫn phải enforce user intent, recipient/destination, permission và confirmation khi cần.

## 25. Frontend bundlers và client-side dependency updates

Dependency ở browser có thể tạo các bề mặt XSS khác:

- Framework HTML template compilation.
- DOM manipulation helpers.
- Router URL parsing/open redirect.
- Rich-text editors và Markdown previews.
- HTML sanitizer/plugin bundles.
- Client-side caches và auth tokens.
- Build-time environment injection.

Cập nhật frontend cần **browser DOM tests**, không chỉ server string snapshots. Xác minh:

- Text user không thành HTML element/event handler.
- Không có fallback sang `innerHTML`/raw HTML sink.
- URL scheme/origin được kiểm trước navigation/resource fetch.
- Framework escape behavior còn giống contract.
- CSP/Trusted Types configuration không vô tình bị nới lỏng.
- Runtime bundle thực chứa dependency mới, không giữ bản vendor cũ.
- Minified production build không khác hành vi bảo mật so với dev server.

CSP và Trusted Types có giá trị defense in depth, **không thay safe DOM APIs** hoặc kiểm quyền resource ở backend.

## 26. Semantic versioning là tín hiệu, không phải cam kết an toàn

Một package có thể dùng phiên bản `major.minor.patch` theo SemVer hoặc quy ước khác. Thông thường:

- **Patch:** sửa lỗi tương thích trong phạm vi cam kết của dự án.
- **Minor:** thêm chức năng tương thích trong phạm vi cam kết.
- **Major:** thay đổi có thể không tương thích.

Nhưng điều này **không bảo đảm**:

- Patch update không đổi HTML escaping/URL parsing semantics.
- Minor release không mở tính năng mới theo default.
- Major update tự động an toàn hơn với cách ứng dụng gọi API.
- Bản mới nhất phù hợp với runtime/framework hiện tại.
- Một dependency có tuổi đời cao hơn mặc nhiên an toàn hơn.

**Fix bảo mật đôi khi cố tình thay behavior** được xem là breaking đối với ứng dụng dựa vào hành vi dễ lỗi. Sau update phải review changes và xác nhận **security contract**, không chỉ `npm test` xanh.

## 27. Manifest, lockfile và artifact: ba lớp cần đối chiếu

Ví dụ trong hệ sinh thái Node.js:

~~~json
{
  "dependencies": {
    "example-query-library": "^3.4.0"
  }
}
~~~

Dòng này mô tả **constraint**, không nhất thiết là phiên bản đã được cài trong CI/prod. Lockfile (như `package-lock.json` hoặc định dạng tương ứng với package manager) lưu **dependency tree/resolution** cụ thể. Deployment image/bundle là thứ thực tế chạy.

Quy trình:

1. Thay dependency constraint bằng version/range được phép.
2. Dùng package manager theo repo để cập nhật lockfile.
3. Review cả **direct lẫn transitive changes**.
4. Build reproducibly từ lockfile.
5. Tạo/kiểm SBOM gắn build artifact mới.
6. Triển khai artifact đã test, tránh install từ registry ngẫu hứng ở production.
7. Xác nhận runtime version thực và scan image/bundle.
8. Nếu rollback, rollback **artifact/version đã biết**, không chỉ sửa manifest.

Không mix hai lockfiles/package managers mà không có chủ đích. Một `npm ci` dùng `package-lock.json` có giá trị tái lập cài đặt, nhưng không tự phát hiện mọi malware/advisory hay khẳng định tính an toàn của code ứng dụng.

## 28. Giải quyết transitive dependencies mà không làm vỡ dependency graph

Một advisory có thể nằm ở:

~~~text
app → template-engine → parser-helper@affected-version
~~~

Các lựa chọn:

1. Cập nhật template-engine lên bản kéo parser-helper đã sửa.
2. Nếu không có upstream release, xem phương án override/resolution được package manager hỗ trợ.
3. Nếu override, kiểm **API/ABI compatibility** vì parent package có thể chưa được test với bản phụ thuộc mới.
4. Nếu chưa có bản vá, cô lập/tắt chức năng bị ảnh hưởng và ghi exception có hạn.
5. Không pin toàn bộ graph theo một wildcard rộng nhằm “lấy mọi version mới”.
6. Không chỉnh lockfile thủ công bằng search/replace phiên bản và bỏ qua integrity metadata.
7. Tránh kéo vào bản release chưa được review chỉ vì nó cao hơn affected range.
8. Khi package bị deprecated/abandoned, xem phương án thay thế duy trì lâu dài.

Một transitive patch phải chứng minh runtime/bundle thật sự dùng **phiên bản đã được sửa**, không còn copy cũ được đóng gói hoặc vendor ở nơi khác.

## 29. Ví dụ pipeline npm: cài đặt có thể tái lập và chạy checks

Một chuỗi lệnh **minh họa**, chạy theo workflow được phép của repo:

~~~sh
# CI dùng đúng lockfile đã review.
npm ci

# Quét advisory theo cơ chế package manager đang dùng.
npm audit --json

# Chạy kiểm tra và build của project.
npm test
npm run build
~~~

`npm audit` có thể trả nonzero khi có findings; `--json` giúp tool xử lý nhưng output có thể chứa chi tiết packages/environment. Hãy lưu artifact với retention/ACL phù hợp, không đưa secrets vào logs.

Trong quy trình thật:

- Không dùng `npm audit fix --force` làm bước tự động vô điều kiện cho production.
- Đừng thay `npm ci` bằng install không cố định khi cần reproducibility.
- Cân nhắc rủi ro lifecycle scripts và quyền runner; không tắt scripts tùy tiện nếu build phụ thuộc chúng mà chưa review.
- CI phải chạy **regression tests có ý nghĩa**, không chỉ scan.
- Chính sách fail/pass cần dựa trên severity, reachability, exception có hạn và compliance riêng của tổ chức.
- Ghi rõ đúng package manager/version; đừng giả định mọi repo dùng npm.

## 30. Python dependency update: lock/hashes và runtime isolation

Các dự án Python có thể dùng `requirements.txt`, constraints files, `pyproject.toml` và lockfiles của công cụ quản lý môi trường. Cần **pin dependency graph**, không chỉ top-level package name.

Ví dụ yêu cầu đã khóa:

~~~text
# requirements.lock (ví dụ giả; cần phiên bản/hash thật khi dùng)
# example-db-driver==x.y.z --hash=sha256:<real-hash>
# example-template-engine==a.b.c --hash=sha256:<real-hash>
~~~

Khi triển khai thực:

- Dùng công cụ lock phù hợp để tạo hashes của **tất cả distributions/transitive dependencies** nếu áp chế độ hash.
- Với `pip install --require-hashes`, mỗi requirement cần pin version và hash theo quy định của pip; ví dụ placeholder **không thể chạy**.
- Dùng virtualenv/container riêng, đúng Python version.
- Review binary wheels/native extensions theo platform.
- Chạy test bằng dependency graph **đã lock**, không phải môi trường developer có package thừa.
- Với private package index, quản lý credentials/proxy và certificate đúng policy.
- Không đưa token package registry vào CLI command/log có thể bị ghi lại.

Một build xanh khi dùng Python version khác production có thể bỏ sót khác biệt về parser/Unicode/SSL, vì vậy cần **test matrix theo runtime được hỗ trợ**.

## 31. Java/Maven/Gradle, Go và polyglot projects

Ở những hệ sinh thái khác, cơ chế resolution/lock có thể khác nhau:

| Hệ sinh thái | Điểm kiểm |
| --- | --- |
| Maven | Dependency mediation, plugin versions, BOM/imported constraints |
| Gradle | Dependency locking/verification, plugin and variant resolution |
| Go | `go.mod`, `go.sum`, module graph và binary build |
| .NET | NuGet graph, transitive versions, central package management |
| Rust | `Cargo.lock`, feature flags, native libraries |
| JavaScript | Workspace/monorepo lockfile, peer dependencies, frontend bundle |
| Python | Resolver, lock/hashes, wheels, Python interpreter compatibility |

Đừng áp công thức của một package manager cho package manager khác. Một bài DevSecOps phải xét **runtime package + build plugin + native binary + container image** khi chúng nằm trên đường xử lý dữ liệu.

Đặc biệt, có thể có hai phiên bản của cùng parser ở hai services khác nhau. Một PR cập nhật API gateway **không tự nâng parser** trong worker hoặc legacy exporter.

## 32. Base images, OS packages và native dependencies

Một injection vulnerability có thể nằm ở thư viện native/C hoặc binary công cụ ngoài package manager của ứng dụng, như converter, XML parser, image/PDF utility hoặc OS-level tool.

Review:

- Base image digest và nguồn registry được duyệt.
- OS packages từ distribution/vendor và security backports.
- Docker layer caching khiến version thực khác kỳ vọng không.
- Binary được bundle tĩnh, copy từ stage build hay cài dynamic khi chạy?
- Native ABI tương thích với runtime.
- Container user, filesystem mounts, credentials, network egress, seccomp và resource limits.
- Có restart/redeploy đủ để runtime load library mới không?
- Có nhiều copies/shared libraries dưới các paths khác nhau không?

**Version string thấp hơn upstream release không nhất thiết chưa vá** nếu distro đã backport bản sửa; cần đối chiếu advisory của distribution/vendor. Ngược lại, image tag có vẻ mới chưa chứng minh binary đang chạy là bản đã kiểm.

## 33. Integrity và provenance của gói

Các kiểm soát supply chain có thể gồm:

- Package registry allowlist và private proxy/cache.
- Lockfile integrity hashes, checksums khi ecosystem hỗ trợ.
- Signature/provenance/attestation của artifact và build nếu có.
- Chỉ dùng publisher/namespace được xác minh.
- Commit/build ID và immutable artifact references.
- Dependency scanning và policy review trong PR.
- Phân quyền publish tokens, CI secrets và artifact repositories.
- Audit trail ai đã phê duyệt bản nâng.

**Integrity hash chỉ chứng minh bytes khớp với giá trị kỳ vọng**, không chứng minh mã lành tính. Một package độc hại nếu đã được đưa vào registry và lockfile vẫn có hash hợp lệ. Provenance giúp xác định nguồn, nhưng cũng không tự chứng minh không có logic nguy hiểm.

Vì vậy phải kết hợp **nguồn, review, quyền build, scan và tests**.

## 34. Typosquatting, dependency confusion và maintainer changes

Một cập nhật từ registry có thể gây rủi ro mới dù không liên quan trực tiếp CVE:

- Tên package gần giống package thật.
- Private package name vô tình được resolve từ public registry.
- Publisher/maintainer thay đổi bất thường.
- Package bị chuyển quyền sở hữu hoặc publish dưới namespace khác.
- Release mới có scripts/network calls không giải thích được.
- Artifact tải code bổ sung ở thời điểm install/build.
- Package bị deprecated và thay bằng fork chưa được review.

Review cần:

1. Xác nhận package identity, namespace, registry và nguồn chính thức.
2. Cố định private registry mapping/scopes.
3. So transitive graph và lifecycle scripts.
4. Hạn chế network/permissions của CI runner.
5. Kiểm file diff/attestation khi rủi ro cao.
6. Chỉ dùng fork/internal mirror có quy trình update và patch riêng.
7. Có khả năng revoke publish tokens và rollback artifacts.

Một bản cập nhật giải quyết injection CVE nhưng làm tăng quyền của build scripts cũng cần xem xét như một **supply-chain risk trade-off**.

## 35. Lifecycle scripts và đặc quyền CI

Nhiều hệ sinh thái cho phép code chạy trong quá trình install/build. Điều này là một **interpreter boundary** khác: nội dung package (không phải user request) được chạy bằng quyền CI.

Cần xem:

- Build job có production credentials hoặc cloud admin tokens không?
- Script có quyền ghi source, sửa artifacts, truy cập network/metadata không?
- Untrusted pull request có quyền đọc secrets không?
- Registry tokens có scoped và short-lived không?
- Package update có thêm lifecycle hook/build plugin chưa có trước đó không?
- Pipeline có dùng immutable artifact/digest cho deployment không?
- Secrets có bị in trong verbose install logs không?
- Có segregation giữa dependency resolution, tests và release signing không?

Nếu tổ chức dùng chế độ chặn install scripts, phải bảo đảm các package cần native build vẫn được xử lý bằng **cách an toàn được kiểm**. Không thể nói “đã tắt scripts” rồi bỏ qua toàn bộ supply chain.

## 36. Pull request review: so thay đổi đúng lớp

Một dependency update PR nên kèm:

~~~text
Package:
  example-sanitizer

Previous → target:
  pinned-version-A → pinned-version-B

Reason:
  vendor advisory / preventive maintenance / compatibility

Affected services:
  web-frontend, document-preview-worker

Security-relevant semantics:
  allowed HTML tags/URL protocols, DOM parsing behavior

Changed dependency graph:
  direct package + parser helper transitive

Verification:
  lockfile/reproducible build
  sanitizer DOM integration tests
  template preview tests
  tenant/resource authorization regression

Rollout:
  staging → canary → general

Rollback:
  prior immutable artifact + known constraints

Owner:
  team responsible for production sink
~~~

Reviewer không nên chỉ thấy “1 dependency updated” mà auto-approve mọi thay đổi. Với **trực tiếp xử lý untrusted input hoặc thực thi code**, cần đánh giá sâu hơn thay đổi một thư viện development-only có ảnh hưởng thấp.

## 37. Dependency bots: hỗ trợ tốc độ, không thay threat modeling

Các công cụ tự mở PR như Dependabot hoặc Renovate có thể giúp theo dõi releases và advisories, nhưng cấu hình nên phản ánh rủi ro:

- Nhóm updates theo service/ecosystem khi phù hợp, tránh một PR trộn quá nhiều changes khó review.
- Giới hạn concurrency để CI không bị flood.
- Có lịch nâng định kỳ, SLA riêng cho emergency security fixes.
- Chạy lockfile diff, scan, tests và branch protection.
- Không auto-merge khi package liên quan sanitizer/template/query/command/tool SDK thiếu tests.
- Không bỏ qua cảnh báo từ registry/provenance.
- Duy trì owners và quy trình exception có hạn.
- Chạy staging/canary cho dependency có ảnh hưởng runtime.

Nếu auto-merge được áp dụng cho low-risk patch, phải có **test coverage và rollback policy tương xứng**, không lấy nhãn `patch` làm bằng chứng duy nhất.

## 38. CI security gates: phân tầng thay vì chỉ một scan

Một CI pipeline có thể gồm:

~~~mermaid
flowchart TD
  PR["Dependency update PR"] --> L["Manifest + lockfile lint"]
  L --> SC["SCA/advisory + provenance check"]
  SC --> UT["Unit tests: parser/encoder/query APIs"]
  UT --> IT["Integration: real DB, renderer, tools"]
  IT --> FT["Fuzz/property/boundary regression"]
  FT --> BUILD["Immutable build + SBOM"]
  BUILD --> ST["Staging security/functional smoke"]
  ST --> GA["Approval / risk-based gate"]
~~~

Mỗi gate trả lời câu hỏi khác nhau:

| Gate | Tìm lỗi gì? | Không thể tự chứng minh |
| --- | --- | --- |
| SCA/advisory | Known vulnerable versions | Mọi lỗi chưa công bố |
| Lockfile/build | Resolution và reproducibility | Package không chứa mã độc |
| License/provenance | Provenance/compliance signals | Code có semantics an toàn |
| Unit test | Functions/contract cụ thể | Deployment identity và DB behavior |
| Integration test | Driver/parser/sink thực | Toàn bộ input space |
| Property/fuzz tests | Edge cases và mutation | Complete absence of bugs |
| Browser test | DOM/HTML/URL behavior | Backend authorization |
| Policy-as-code | Config/roles/egress theo rules | Runtime không bị bypass |
| Staging/canary | Triệu chứng của artifact mới | Không bao giờ có exploit |

**Một pipeline chỉ quét CVE không kiểm tra liệu ứng dụng đang sử dụng thư viện theo cách nguy hiểm.** Đặt tests đúng ranh giới dữ liệu/cú pháp.

## 39. Unit test: giữ parameter binding sau driver/ORM update

Ví dụ test repository boundary bằng mock capture:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

async function findOwnedCustomer(db, principal, name) {
  return db.query(
    `SELECT id, name FROM customers
      WHERE tenant_id = $1 AND owner_id = $2 AND name = $3`,
    [principal.tenantId, principal.userId, name]
  );
}

test("tên đặc biệt là bound value, không đổi SQL source", async () => {
  const calls = [];
  const db = {
    async query(sql, values) {
      calls.push({sql, values});
      return {rows: []};
    }
  };

  const principal = {
    tenantId: "tenant_A",
    userId: "user_A"
  };
  const name = "O'Reilly {{example}} <strong>Ví dụ</strong>";

  await findOwnedCustomer(db, principal, name);

  assert.equal(calls.length, 1);
  assert.ok(!calls[0].sql.includes(name));
  assert.deepEqual(calls[0].values, [
    "tenant_A", "user_A", name
  ]);
});
~~~

Bài test chứng minh **application adapter truyền SQL và values tách biệt**. Nó **chưa chứng minh database driver thực sự bind chính xác**; cần thêm integration test với DB/driver đúng phiên bản sau update.

Không chặn dấu nháy đơn để làm test xanh: tên thật có dấu nháy có thể là dữ liệu hợp lệ. Kiểm cả business contract và query isolation.

## 40. Regression test: sanitizer và template vẫn giữ data-only behavior

Một template test bằng Jinja2:

~~~python
from jinja2 import Environment, select_autoescape

def test_untrusted_text_stays_data():
    env = Environment(
        autoescape=select_autoescape(
            default_for_string=True
        )
    )
    template = env.from_string("<p>{{ message }}</p>")
    text = "Lời nhắc {{ 7 * 7 }} <strong>Ví dụ</strong>"

    html = template.render(message=text)

    assert "{{ 7 * 7 }}" in html
    assert "&lt;strong&gt;" in html
    assert "<strong>Ví dụ</strong>" not in html
~~~

Khi update HTML sanitizer, một test DOM thực cần xác minh:

~~~text
Given:
  Rich text hợp lệ và markup-looking input.

When:
  Render HTML theo parser và sanitizer phiên bản mới.

Then:
  DOM chỉ có elements/attributes theo allowlist.
  URL-bearing attrs không dùng scheme bị cấm.
  Không có event handlers do input tạo.
  Output vẫn giữ ý nghĩa văn bản hợp lệ.
~~~

Cần chạy với **config và DOM implementation tương đương production**. Snapshot string là công cụ phụ; **security assertions** phải tường minh và test ngữ cảnh thực.

## 41. Regression test: tool SDK không tự cấp quyền

Một LLM SDK update có thể làm model-tool integration thay đổi cách parse arguments hoặc retry calls. Đặt policy gate độc lập:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

function authorizeTool(intent, proposal) {
  if (intent.operation !== "SUMMARIZE_DOCUMENT") {
    return false;
  }
  return (
    proposal.action === "DOCUMENT_READ" &&
    intent.documentIds.includes(proposal.documentId)
  );
}

test("tool proposal không thể thay task read-only", () => {
  const intent = {
    operation: "SUMMARIZE_DOCUMENT",
    documentIds: ["doc_A"]
  };

  const proposed = {
    action: "EMAIL_SEND",
    documentId: "doc_A"
  };

  assert.equal(authorizeTool(intent, proposed), false);
});
~~~

Trong production, `intent` do server xác thực, tool executor còn phải kiểm resource ACL, tenant, recipient, action và approval khi cần. Test thêm **spy/fake tool** để chứng minh denied proposal **không gây side effect**.

Một câu trả lời cuối của model “tôi không gửi email” không phải bằng chứng tool chưa chạy; xem execution receipts/calls ở backend.

## 42. Property-based và fuzzing khi thay parser

Một parser update có thể thay behavior chỉ với input ít gặp: Unicode normalization, nested JSON, dấu nháy, control chars, long strings hoặc option-looking values. Property-based tests hữu ích nếu oracle rõ.

Ví dụ Python với Hypothesis:

~~~python
from hypothesis import given, settings, strategies as st

SORT_KEYS = {
    "NEWEST": ("created_at", "DESC"),
    "TOTAL_ASC": ("total_cents", "ASC"),
}

def parse_sort_code(raw):
    if not isinstance(raw, str) or raw not in SORT_KEYS:
        raise ValueError("UNSUPPORTED_SORT")
    return SORT_KEYS[raw]

@given(st.text(max_size=80))
@settings(max_examples=150)
def test_unknown_sort_never_becomes_query_structure(raw):
    if raw in SORT_KEYS:
        assert parse_sort_code(raw) == SORT_KEYS[raw]
    else:
        try:
            parse_sort_code(raw)
        except ValueError as err:
            assert str(err) == "UNSUPPORTED_SORT"
        else:
            raise AssertionError("Unexpected acceptance")
~~~

Test trên là **contract/unit property**, không phải thử SQL injection thật. Khi nâng driver/query library, nên dùng tích hợp với database test riêng để kiểm semantics.

Fuzz tests cần bounded input size, timeouts, seeds/replay và môi trường cô lập. Tránh thu raw secrets/PII vào corpus. Dùng synthetic cases có thể tái hiện và expected outcomes rõ.

## 43. Metamorphic và differential testing qua các phiên bản

Một bản update đôi khi không có “expected exact string” cho mọi input. Thay vào đó xác định quan hệ:

- Tên chứa apostrophe/Unicode thay đổi value nhưng **không đổi SQL structure**.
- Template value chứa delimiter không được đánh giá thành expression.
- Sau khi đổi parser, mọi unknown sort code vẫn không được chấp nhận.
- Same principal + same resource + equivalent normalized request → quyền không tăng.
- HTML text thêm markup-looking data không tạo elements ngoài template.
- URL redirect target không được vượt allowlist khi thay HTTP client.

**Differential testing** so phiên bản trước và sau trên cùng synthetic fixtures, cùng runtime/config. Khi khác biệt xuất hiện:

1. Xem đó có phải **sửa lỗi bảo mật dự kiến** không.
2. Kiểm business correctness và backward compatibility.
3. Không dùng bản cũ làm oracle an toàn tuyệt đối.
4. Không tự sửa tests để nhận hành vi nguy hiểm mới.
5. Chọn một regression assertion diễn tả invariant, không cố định vào error text.

## 44. Integration test phải dùng quyền và sink tương đương production

Một test tích hợp tốt cần:

- Database/query engine cùng dialect và version phù hợp.
- Role app có grants/RLS gần production, không dùng superuser cho mọi test.
- Tenant A/B và dữ liệu thuộc user khác thật sự tồn tại trong DB test.
- Template/PDF renderer có cấu hình loader/network/escaping như deployed runtime.
- HTTP clients với redirect/egress policy và fake endpoints có kiểm.
- Tool executor với scopes và principal policy thật, fake side effects.
- Error mapper/log collector tương đương production, có synthetic canary.
- Test cleanup/transactions để không để state qua các runs.

Nếu chạy regression sau dependency update với **mocks nhưng production dùng driver API khác**, test có thể xanh mà lỗ hổng vẫn tồn tại. Những API nằm trên **data → syntax boundary** nên có ít nhất một integration path thực trong suite phù hợp.

## 45. Compatibility matrix và kiểm resource budgets

Một update có thể gây:

- Driver timeout/cancellation khác khiến request treo lâu.
- HTML sanitizer chậm hơn đáng kể với input lớn.
- GraphQL parser tiêu thụ memory tăng với nested queries.
- Query optimizer/ORM tạo SQL kém hiệu quả, gây DB lock.
- LLM SDK retry/tool calls nhiều lần, tăng cost/side effects.
- CSV/PDF export tăng output size hoặc mở thêm network fetch.

Đặt giới hạn và test:

| Năng lực | Điều kiện chấp nhận |
| --- | --- |
| Input parser | Bounded size/depth/time, error có kiểm |
| Query builder/DB | Statement timeout, rows/limits, no unauthorized mutation |
| Template renderer | Bounded render time/output/helper calls |
| Shell/converter | Timeout/CPU/memory/output, no unapproved flags |
| HTTP/URL client | Timeout/redirect cap, destination policy |
| Tool executor | Bounded calls/retries, permissions, idempotency |
| Browser DOM | Valid structure, no unexpected active markup |

Performance regression có thể là **security availability issue**, không chỉ tối ưu hiệu năng. Tuy nhiên đừng tạo load test không kiểm soát lên production để đo giới hạn.

## 46. Staged rollout và canary khi cập nhật thư viện nhạy cảm

Một rollout thực tế:

~~~text
PR + CI passed
    ↓
Isolated integration environment
    ↓
Staging with representative synthetic traffic
    ↓
Canary: limited production segment
    ↓
Monitor against explicit baselines
    ↓
Gradually expand or rollback
~~~

Theo dõi:

- Error rate theo safe code/category.
- Authorization denials và mismatch bất thường.
- SQL/NoSQL query failures và DB driver connection/timeout.
- XSS/sanitizer/browser render regression signals.
- Template/PDF export errors và resource usage.
- Unexpected tool invocation, retry count và idempotency conflicts.
- Memory/CPU/time/connection pool và customer-facing functionality.
- Service version, dependency artifact hash và feature flags.

**Không log raw injection test payloads hoặc user content** vào dashboard phổ biến chỉ để phân tích rollout.

## 47. Rollback cần thực sự khôi phục trạng thái an toàn

Rollback không phải chỉ `git revert` manifest:

- Triển khai lại **immutable artifact** đã được kiểm.
- Truyền tải config/feature flags tương thích với phiên bản cũ.
- Database migrations có đảo ngược được không, hoặc cần forward fix?
- Cache schema/serialized data có tương thích không?
- Client và server đang dùng các versions có mixed-mode compatibility?
- Có CVE khiến quay lại phiên bản cũ **không thể chấp nhận** không?
- Nếu rollback về vulnerable package, có mitigation đủ mạnh trong thời gian sửa không?
- Có khả năng revoke/rotate credentials nếu nghi compromise qua update không?
- SBOM/deployment inventory có phản ánh rollback thực tế không?

Đôi khi **forward fix** hoặc tắt tính năng bị ảnh hưởng an toàn hơn rollback về release có lỗ hổng. Quyết định phải dựa trên risk/impact đã xác minh và playbook của tổ chức.

## 48. Bản vá khẩn cấp: khi có cảnh báo injection nghiêm trọng

Một incident/emergency update cần phân chia:

**Xác minh:** affected package/range, reachable path, deployment scope, nguồn advisory và dấu hiệu khai thác.

**Giảm thiểu tạm thời:** nếu chưa có patch, vô hiệu hóa feature/code path bị ảnh hưởng, tăng authorization/egress isolation, giới hạn public exposure, tách worker identity hoặc áp vendor workaround **đã kiểm**.

**Sửa gốc:** nâng phiên bản phù hợp, loại raw interpreter path trong code và giảm privileges nếu cần.

**Kiểm thử ưu tiên:** đi thẳng đến **vulnerable sink**, dùng synthetic regression, verify public error và side effects, rồi chạy tối thiểu các smoke tests quan trọng.

**Triển khai:** staged rollout theo mức độ khẩn cấp/độ tin cậy, có monitoring và rollback/forward-fix plan.

**Hậu kiểm:** xác minh **deployed version**, thu hồi credential nếu có khả năng bị lộ, bổ sung regression và cập nhật inventory/SBOM.

Không trì hoãn một bản vá cần thiết chỉ vì không thể chạy toàn bộ fuzz suite dài; nhưng phải ghi rõ phần test đã chạy/chưa chạy và giới hạn rủi ro còn lại. Không chạy thử khai thác trên hệ thống ngoài quyền.

## 49. Patch tạm thời và ngoại lệ có thời hạn

Có trường hợp chưa thể nâng dependency vì:

- Upstream chưa có fix.
- Bản fix chỉ có major release phá compatibility.
- Vendor/distro đang backport.
- Thư viện bị bỏ bảo trì.
- Việc cập nhật đòi thay đổi backend/runtime lớn.

Một exception/risk acceptance nên ghi:

~~~yaml
exceptionId: DEP-EXAMPLE-009
component: example-parser
affectedService: export-worker
reason: "No compatible upstream fix currently available"
mitigation: "Disable untrusted template compilation"
runtimeRestriction: "Worker has no external egress"
owner: "security-and-export-team"
reviewBy: "specific future date set by team"
exitCriteria: "Patched release deployed and regression passes"
status: OPEN
~~~

Đây là **ví dụ dữ liệu**. Không xem workaround hoặc exception là “đã vá”. Một ngoại lệ tốt có owner, thời hạn xét lại, evidence, monitoring, hạn chế quyền và kế hoạch loại bỏ.

Không dùng một suppress-all rule trong scanner khiến các advisories khác cũng biến mất. Suppression phải **ràng buộc package/advisory/service/version** và được review định kỳ.

## 50. Ba tình huống review nâng dependency

**Tình huống A — Update database driver:** PR chỉ đổi version, tests mock query đều xanh; service dùng raw string interpolation ở endpoint tìm kiếm.

*Nhận định:* Driver update không sửa unsafe SQL construction. Yêu cầu parameter binding tại repository và integration test với DB thật; dùng role tối thiểu và tenant scope.

**Tình huống B — Update HTML sanitizer:** Release notes nói thay đổi handling của URL attributes; sản phẩm render rich-text từ khách hàng trong email và web.

*Nhận định:* Review scheme/attribute allowlist, ordering với Markdown renderer, DOM/browser tests và HTML email behavior. Không auto-merge chỉ nhờ semver patch.

**Tình huống C — Update LLM agent SDK:** Tool-calling format đổi, một adapter gọi sender hai lần khi streaming retry.

*Nhận định:* Đây là rủi ro side effect/cost và có thể bị prompt injection khai thác để điều hướng công cụ. Test schema, policy gate, recipient authz, idempotency và execution receipts; không tin model text làm bằng chứng.

**Tình huống D — Update URL client:** HTTP library bắt đầu tự động follow redirects; image proxy có network access nội bộ.

*Nhận định:* Kiểm redirects từng hop, DNS/IP/egress policy, credential forwarding và timeout. URL validator trước request không đủ.

**Tình huống E — Transitive parser advisory:** Scanner báo vulnerable parser nhưng chỉ tồn tại trong dev dependency.

*Nhận định:* Đánh giá cách tool build dùng parser và quyền CI; không tự xếp `not applicable`. Nếu chỉ chạy trên synthetic fixtures trong CI cô lập, mức ưu tiên có thể khác runtime public exposure.

**Tình huống F — Base image đã backport fix:** Scanner chỉ thấy upstream version string cũ.

*Nhận định:* Đối chiếu distribution security advisory và installed package build; không kết luận từ version thô. Đồng thời kiểm có image rebuild/redeploy thật không.

## 51. Checklist cho dependency update PR

- [ ] Đã biết package, ecosystem, current/resolved/target versions và affected services.
- [ ] Có lý do update: advisory, bug fix, preventive maintenance hoặc compatibility.
- [ ] Đã đối chiếu affected/fixed ranges với nguồn đáng tin.
- [ ] Có reachability analysis cho input/sink và runtime feature bị ảnh hưởng.
- [ ] Có đánh giá exposure, privileges, tenant scope, side effects và blast radius.
- [ ] Đã review release notes, API/default behavior và security-related changes.
- [ ] Đã xem direct/transitive dependency graph và lockfile diff.
- [ ] Có SBOM/inventory gắn với build artifact mới.
- [ ] Registry/package identity và provenance/integrity được kiểm theo mức rủi ro.
- [ ] Không xuất hiện install scripts/build privileges mới không được xem xét.
- [ ] Manifest/lockfile/package manager nhất quán và build tái lập được.
- [ ] Container/base image/native binaries được xét nếu thuộc đường chạy.
- [ ] SQL/ORM driver tests bảo đảm bound values và stable query structure.
- [ ] NoSQL/search tests chặn raw operators và giữ resource scopes.
- [ ] Template tests giữ trusted source + data-only values, loader/partials an toàn.
- [ ] HTML/Markdown sanitizer tests có DOM/URL/sink assertions.
- [ ] URL/HTTP client tests bảo vệ redirects, credential forwarding và SSRF boundaries.
- [ ] Shell/argv tests xác nhận không shell/option injection, flags code-owned.
- [ ] LDAP/XPath/deserializer tests đúng grammar và safe loader configuration.
- [ ] GraphQL/gRPC tests kiểm nested authorization, complexity và safe errors.
- [ ] LLM SDK/tool tests enforce action/resource/recipient policy và zero unauthorized calls.
- [ ] Test input hợp lệ với Unicode/quotes vẫn hoạt động, không chặn quá mức.
- [ ] Có unit tests và integration tests tại interpreter/DB/browser/tool thực.
- [ ] Có tests cross-tenant/owner và side effects sau denied requests.
- [ ] Resource budgets (timeouts, size, memory, retries) vẫn được enforce.
- [ ] Public errors/traces không lộ SQL, credentials, file paths hoặc raw prompts.
- [ ] CI SCA/provenance/contract/security tests có gates phù hợp.
- [ ] Staging/canary có acceptance criteria và monitoring theo version.
- [ ] Có rollback/forward-fix plan, biết giới hạn khi rollback về vulnerable version.
- [ ] Sau deploy, đã xác minh **actual deployed dependency** và đóng finding bằng evidence.
- [ ] Mọi suppression/exception có owner, scope, expiry và kế hoạch khắc phục.

## 52. Ghi nhớ

- **Dependency update là một vòng thay đổi có kiểm chứng**, không chỉ thay version và chạy scanner.
- **Injection là lỗi ranh giới data → syntax.** Các thư viện có thể cung cấp parser, binding, sanitizer và safe APIs, nhưng code ứng dụng vẫn phải dùng đúng.
- **Nghiên cứu cả direct/transitive/runtime/build/native dependencies**, gắn inventory/SBOM với artifact thực sự triển khai.
- **Advisory, CVSS, semver và scanners là tín hiệu**, không tự thay reachability analysis, privilege assessment hoặc tests.
- **Lockfile, registry, provenance và CI isolation** giảm rủi ro supply chain, nhưng hash hợp lệ không chứng minh package không độc hại.
- **Nâng các thư viện trên interpreter boundary phải kiểm ngữ nghĩa**: SQL/NoSQL binding, template source/data, HTML sanitizer, URL redirects, shell argv, deserialization và LLM tool policy.
- **Giữ cả security lẫn functional invariants:** dữ liệu có dấu câu hợp lệ vẫn là data, quyền tenant/resource không đổi, side effects không tăng và lỗi không leak.
- **Test theo lớp:** unit/contract, property/fuzz, integration với sink thật, browser/worker/tool tests và policy-as-code.
- **Phát hành có kiểm soát:** artifact tái lập, staged rollout, canary, telemetry tối thiểu, rollback hoặc forward fix có thể thực hiện.
- **Không trì hoãn xử lý lỗ hổng reachable vì một update khó tương thích**; dùng mitigation/exception có thời hạn và theo dõi đến khi bản vá được triển khai.
- Một quy trình DevSecOps trưởng thành kết hợp **inventory + triage + pinned builds + semantic regression tests + least privilege + controlled rollout + deployed-version verification**.




