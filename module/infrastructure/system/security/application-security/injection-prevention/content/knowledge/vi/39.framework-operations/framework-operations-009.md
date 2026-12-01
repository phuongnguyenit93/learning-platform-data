# Dependency version: Quản trị phiên bản thư viện và framework để duy trì phòng vệ chống injection

## 1. Vì sao phiên bản dependency là vấn đề của application security?

Một ứng dụng có thể sử dụng API chống injection đúng cách nhưng vẫn chịu rủi ro khi **thư viện, driver, framework hoặc parser thực sự chạy ở production** khác với giả định của người viết code. Ví dụ:

- Một HTTP framework thay đổi cách parse query parameters, duplicate keys hoặc proxy headers sau khi nâng version.
- Một SQL driver/ORM có khác biệt về cơ chế parameter binding, escaping, identifier quoting hoặc raw-query API.
- Một HTML sanitizer hoặc template engine sửa lỗi xử lý một trường hợp markup, encoding hay DOM bất thường.
- Một XML parser thay đổi default về DTD, external entities, entity expansion hoặc resource loading.
- Một package NoSQL/search client thay đổi serialization của filter objects và query operators.
- Một GraphQL stack cập nhật parser, error masking, validation hay query-complexity support.
- Một dependency transitive chứa lỗi bảo mật, dù ứng dụng không import package ấy trực tiếp.

**Dependency version** là tập hợp quyết định về **chọn, khóa, xác minh, nâng cấp, giám sát và triển khai** phiên bản phần mềm bên thứ ba. Trong bảo mật injection, câu hỏi cốt lõi không chỉ là “package có mới nhất không?”, mà là:

> Phiên bản nào đang chạy, API nào được gọi, parser semantics nào áp dụng, phiên bản đó có advisory liên quan không, và các invariant ngăn dữ liệu trở thành cú pháp thực thi vẫn được kiểm chứng sau thay đổi hay chưa?

Bài thuộc chương **Framework operations** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module giải thích các lỗ hổng khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection — cùng parameterization, output encoding, testing và phòng vệ theo context. Trong phạm vi này, quản trị dependency là **kiểm soát vận hành bổ trợ**, không thay việc sử dụng API an toàn.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt dependency trực tiếp, bắc cầu, runtime, build-time, optional và platform dependencies.
2. Giải thích vì sao manifest version ranges **không luôn cho biết phiên bản thực tế** đã được cài và triển khai.
3. Hiểu quan hệ giữa lockfile, artifact digest, container image, SBOM và production inventory.
4. Đánh giá đúng advisory: affected versions, prerequisites, reachability, exploitability và impact.
5. Nhận diện những ranh giới chống injection nhạy cảm khi nâng cấp SQL/NoSQL drivers, ORM, HTML sanitizer, template, XML, LDAP, GraphQL và search libraries.
6. Dùng dependency locking, integrity verification, controlled registries và review của package scripts để giảm supply-chain risk.
7. Lập quy trình upgrade theo **risk-based prioritization**, tránh cả bỏ qua patch lẫn nâng cấp mù quáng.
8. Thiết kế regression tests chứng minh parser/encoding/binding/authorization vẫn đúng trên version mới.
9. Phân biệt patch workaround, compensating controls, rollback và chấp nhận rủi ro có thời hạn.
10. Xây dependency governance ở CI/CD, staging, production và incident response.

## 2. Một phiên bản cũ không tự đồng nghĩa injection; bản mới không tự bảo đảm an toàn

Có hai lỗi suy luận trái chiều:

**“Package đã cũ nên ứng dụng chắc chắn bị SQL injection.”** Sai. SQL injection xảy ra khi dữ liệu không tin cậy được đưa vào SQL source hoặc query structure không đúng policy. Một thư viện cũ có thể có hoặc không có một lỗ hổng cụ thể. Việc có advisory cần được đánh giá theo đúng sản phẩm, phạm vi version và điều kiện khai thác.

**“Đã update framework lên latest nên không còn injection.”** Cũng sai. Nếu ứng dụng vẫn nối `request.query.sort` vào `ORDER BY`, upgrading ORM không tự biến raw string thành allowlisted identifier. Nếu frontend vẫn dùng `innerHTML` với untrusted content, updating package manager không tự tạo output encoding.

Cần hai tuyến phòng vệ song song:

| Tuyến | Trả lời | Ví dụ |
| --- | --- | --- |
| **Application-controlled defense** | Code có giữ data ngoài syntax và bảo vệ quyền không? | SQL bind parameters, typed filters, output encoding, authz |
| **Dependency/platform hygiene** | Parser/driver/framework có known flaw hoặc default/API drift không? | Patched sanitizer, secure XML parser, locked dependency graph |

Một sản phẩm an toàn cần **cả hai**. Dependency management chủ yếu giảm những rủi ro do code bên thứ ba và thay đổi semantics, trong khi code review và tests ngăn các lỗi ứng dụng tự tạo.

### 2.1. Một số lỗi phụ thuộc trực tiếp vào phiên bản

Không nêu tên CVE nếu chưa xác minh advisory hiện hành. Nhưng các **loại lỗi** thường đáng chú ý:

- HTML sanitizer xử lý không đúng một kiểu DOM hoặc attribute bất thường.
- XML parser có lỗi entity expansion, external resource access hoặc nested structure.
- Template engine/escaping helper có lỗi xử lý một context hoặc encoding.
- URL parser/canonicalizer phân tích hostname, scheme hay percent encoding không nhất quán với HTTP client.
- SQL/NoSQL driver có bug escape/bind hoặc lỗi ở một API overload.
- Framework parser nhận duplicate parameters theo semantics mới làm validation và use không thống nhất.
- Serialization/deserialization library bị lợi dụng trước khi schema validation.

Chỉ dựa vào danh mục lỗi trên **không được kết luận một package/version cụ thể đã bị ảnh hưởng**; cần bằng chứng từ advisory, release notes, code và tests.

### 2.2. Injection vẫn có thể đi qua nhiều parser

```mermaid
flowchart LR
    A["Untrusted data"] --> B["HTTP parser / router"]
    B --> C["App schema + authorization"]
    C --> D["ORM / query builder"]
    D --> E["SQL / NoSQL interpreter"]
    C --> F["Template / HTML sanitizer"]
    F --> G["Browser parser"]
    C --> H["URL / XML / search processor"]
    I["Pinned and verified dependency versions"] --- B
    I --- D
    I --- F
    I --- H
```

Mỗi parser có grammar và threat model riêng. Version upgrade có thể thay đổi behavior của **một** ranh giới, nhưng không xóa trách nhiệm ở các ranh giới khác.

## 3. Những loại dependency cần phân biệt

| Loại | Định nghĩa | Ví dụ có ý nghĩa bảo mật |
| --- | --- | --- |
| Direct | Được dự án khai báo trực tiếp | Express, SQLAlchemy, Hibernate, XML library |
| Transitive | Phụ thuộc của một package khác | Parser helper trong template package |
| Runtime | Được tải hoặc chạy khi service phục vụ request | DB driver, sanitizer, deserializer |
| Build-time | Dùng trong compile/bundle/build | Babel plugin, bundler, code generator |
| Dev/test | Dùng trong lint, test, fuzzing, local dev | Jest, pytest plugin, test fixtures |
| Optional | Cài theo feature/platform/condition | Native parser accelerator |
| Peer/plugin | Version compatibility được framework/plugin quy định | Extension của template hoặc ORM |
| Platform | Runtime, hệ điều hành, JDK, libc, OpenSSL, DB engine | TLS, URL parser, XML/JVM defaults |
| External managed | Service bên ngoài có version/behavior được nhà cung cấp kiểm soát | Hosted search/DB/AI provider |

### 3.1. Transitive dependencies quan trọng vì code thực thi nằm ở đó

Một ứng dụng chỉ import `framework-A`, nhưng parsing có thể do `parser-B` và escaping do `codec-C` thực hiện. Affected version của B có thể tồn tại **không có dòng `import B` trong source**.

Do đó review phải bao gồm **dependency graph đã resolve**, không chỉ danh sách khai báo trực tiếp.

### 3.2. Dev dependencies không tự vô hại

Một build plugin độc hại hoặc có lỗ hổng có thể chạy trong CI, đọc secrets, sửa artifact, hoặc làm thay đổi output bundle. Dù package ấy không chạy ở production, **build pipeline vẫn là security boundary**.

Phân nhóm dependency giúp đặt remediation priority khác nhau, nhưng không cho phép bỏ hoàn toàn build-time risk.

### 3.3. Runtime platform cũng có version

Code thư viện giống nhau nhưng chạy trên các runtime khác nhau có thể có behavior khác:
- Phiên bản Node/Python/JVM/.NET/Go.
- OS và libc trong container.
- DB server version/dialect.
- Browser engine với DOM sanitizer.
- Reverse proxy/API gateway.
- Managed service version và feature flags.

**“Đã pin npm package” chưa có nghĩa toàn bộ parser stack đã được pin hoặc kiểm chứng.**

## 4. Bốn câu hỏi khác nhau về version

Khi một reviewer hỏi “đang dùng version nào?”, phải làm rõ:

1. **Declared:** Dự án cho phép những version nào trong manifest?
2. **Resolved:** Package manager đã chọn chính xác version nào trong graph?
3. **Built:** Binary/container/artifact nào đã được tạo với graph nào?
4. **Running:** Pod/process/browser/client nào **thực tế đang phục vụ người dùng**?

Ví dụ manifest:

```json
{
  "dependencies": {
    "example-parser": "^4.2.0"
  }
}
```

`^4.2.0` là một **version range** theo hệ thống SemVer thường gặp. Nó không chứng minh production đang chạy `4.2.0`. Lockfile có thể resolve thành một patch/minor khác; một container cũ có thể đang dùng artifact trước đó; một browser có thể cache JS bundle cũ.

### 4.1. Source repository không phải production inventory

Một PR tăng version trong manifest nhưng:
- Lockfile chưa cập nhật.
- Docker build dùng cache từ lock cũ.
- Image mới chưa được rollout hết.
- Một worker/service riêng vẫn chạy image cũ.
- Mobile client hoặc CDN asset vẫn còn distribution cũ.

Khi triage advisory, cần **bản đồ build→artifact→deployment**, không chỉ nhìn commit HEAD.

### 4.2. Xác định version tại runtime bằng nguồn đáng tin

Tùy hệ sinh thái có thể dùng:
- SBOM gắn với build artifact.
- Package graph của dependency resolver.
- Container image digest.
- Build provenance/attestations.
- Runtime startup metadata được tạo từ build pipeline.
- Deployment inventory của orchestrator.
- Verified package metadata bên trong artifact.

Không gửi toàn bộ environment/secrets hoặc dependency metadata nhạy cảm ra public error response. Version details thường là thông tin vận hành nội bộ.

## 5. SemVer, version ranges và giới hạn của “compatible”

Theo SemVer thông thường, version `MAJOR.MINOR.PATCH` biểu thị kỳ vọng tương thích:
- Major: thay đổi có thể breaking.
- Minor: thường thêm functionality tương thích.
- Patch: thường sửa bug tương thích.

Tuy vậy, **SemVer là một contract kỳ vọng, không phải bảo đảm bảo mật hoặc runtime compatibility tuyệt đối**. Một patch có thể vô tình gây regression; một major có thể mang fix cần thiết. Pre-1.0 releases có semantics đặc biệt, và versioning của từng ecosystem/package có quy ước riêng.

### 5.1. Các chiến lược khai báo

| Biểu thức | Ý nghĩa thường gặp trong npm SemVer | Trade-off |
| --- | --- | --- |
| `"4.2.7"` | Exact requested version | Ít tự thay đổi, cần chủ động update |
| `"^4.2.7"` | Cho phép compatible minor/patch trong major 4 | Dễ nhận fixes nhưng kết quả phụ thuộc resolver/lock |
| `"~4.2.7"` | Thường cho compatible patch cùng minor 4.2 | Hẹp hơn caret |
| `">=4.2.7 <5"` | Range được chỉ định rõ | Có thể nhận nhiều releases |
| `"*"` | Không giới hạn range theo cùng cách | Thường quá rộng cho production controls |
| Pre-release tags | Alpha/beta/rc theo ecosystem rules | Cần đánh giá riêng |

**Bảng minh họa semantics của npm SemVer, không áp thẳng cho Python PEP 440, Maven ranges, Gradle, Go modules hoặc image tags.** Với mỗi ecosystem, đọc resolver và lock behavior thực tế.

### 5.2. Exact version ở manifest chưa đủ nếu transitive unpinned

Dự án có thể pin direct dependency nhưng transitive dependencies vẫn thay đổi khi resolver chạy. Lockfile/graph hoặc artifact pinning giúp xây dựng có thể tái tạo, nhưng phải đánh giá khả năng cài từ registry/artifact store đã chọn.

### 5.3. Đừng dùng phiên bản “mới nhất” như tiêu chí duy nhất

Khi một package không được bảo trì, version cao nhất có thể vẫn có known defects. Tương tự một legacy stable branch có thể nhận security backports được hỗ trợ. Tiêu chí cần xét:
- Có upstream maintenance/security support không?
- Fix có mặt ở version/branch nào?
- Có advisory/patch backport đáng tin không?
- API/config changes là gì?
- Dependency graph và tests có tương thích không?
- Từng service đang chạy version nào?

## 6. Lockfile: snapshot của dependency graph

Một lockfile được tạo bởi package manager thường ghi **resolved versions** và có thể bao gồm integrity/digest/source metadata, tùy ecosystem:

- npm: `package-lock.json`.
- pnpm: `pnpm-lock.yaml`.
- Yarn: loại lockfile tùy Yarn version.
- Python: `poetry.lock`, `uv.lock`, hoặc compiled requirements có hashes khi được cấu hình.
- Ruby: `Gemfile.lock`.
- Rust: `Cargo.lock`.
- Go: `go.mod` chọn module versions, `go.sum` lưu checksum metadata; Go không dùng một lockfile giống npm cho mọi trường hợp.
- Maven/Gradle: resolved dependency graph, dependency locking/version catalogs/BOM tùy cấu hình.
- Containers: image digests thay cho mutable tags khi cần pin artifact.

### 6.1. Tác dụng

Lock/resolution record giúp:
- Reproduce một dependency graph khi build.
- Review diff khi có update.
- Tránh resolver âm thầm chọn bản mới không được test.
- Liên hệ advisory tới actual resolved version.
- Build SBOM và provenance.
- Rollback tới artifact có thành phần đã biết.

### 6.2. Giới hạn

Lockfile **không tự chứng minh**:
- Package chưa bị giả mạo.
- Registry/artifact source đáng tin.
- Build scripts vô hại.
- Native/system dependencies cũng đã pin.
- Production đang deploy đúng artifact.
- Package có thể không có runtime code injection bug.
- Build là hermetic/reproducible byte-for-byte.

Một lockfile tốt cần đi cùng integrity verification, secure build, artifact identity và deployment inventory.

### 6.3. Lock drift là lỗi quy trình

Một pull request chỉ sửa manifest nhưng không cập nhật lock có thể:
- Fail khi chạy frozen/clean install.
- Khiến local development và CI resolve khác nhau.
- Đánh lừa người review rằng patch đã được cài.

Với ứng dụng dùng lockfile, review manifest và lock cùng nhau; CI nên có **clean/frozen install** để phát hiện drift.

## 7. Dependency version là thành phần của “parser contract”

Một API có tên giống nhau giữa các phiên bản không nhất thiết có cùng semantics. Thay đổi có thể đến từ:
- Default option.
- Parser strictness.
- Cách xử lý Unicode/encoding.
- Duplicate key/header behavior.
- Callback/promise error handling.
- Escaping algorithm.
- Auto-detection of text vs syntax.
- URL normalization/redirect rules.
- Content decoding.
- Template autoescape.
- XML external entity settings.
- Query-builder overload/placeholder syntax.

Một upgrade an toàn nên định nghĩa **invariants mà ứng dụng phụ thuộc**. Ví dụ:

| Boundary | Invariant cần giữ |
| --- | --- |
| HTTP query parser | Duplicate security-critical keys xử lý nhất quán |
| SQL driver | User values nằm trong bound params, không vào SQL text |
| ORM raw API | Không gọi unsafe overload với raw fragments |
| MongoDB driver | Client JSON không tự thành query operators |
| HTML sanitizer | Output chỉ chứa markup/attrs/protocols đã phê duyệt |
| Template engine | Untrusted content là variable data, không compile template |
| XML parser | Không tải external entities/resources nếu policy cấm |
| URL parser/HTTP client | Canonical host/IP/destination policy nhất quán qua redirects |
| GraphQL | Field/resource authz và query complexity vẫn được enforce |
| Log formatter | Control characters, size và sensitive fields xử lý đúng |
| LLM tool adapter | Untrusted prompts không được cấp quyền đổi tool policy |

**Version regression tests nên kiểm tra các bất biến này**, thay vì chỉ xác nhận server vẫn khởi động.

## 8. SQL drivers và ORM: những thay đổi version cần review kỹ

### 8.1. Value binding và raw query escape hatches

Một API parameterized:

```python
def get_customer(conn, email: str):
    return conn.execute(
        "SELECT id FROM customers WHERE email = ?",
        (email,),
    ).fetchall()
```

`?` là placeholder trong ví dụ SQLite. Với PostgreSQL psycopg có thể dùng `%s`, với Node pg có `$1`, và một ORM có typed expression API riêng.

Trước/sau upgrade, kiểm tra:
1. Placeholder syntax/API contract có thay đổi không?
2. Driver có tạo bound params thay vì app interpolation không?
3. Có thay đổi implicit conversion types, arrays, decimals, Unicode không?
4. Raw `execute`/`query` overload có semantics mới không?
5. Identifier quoting/helper có khác DB dialect không?
6. ORM có đổi generated SQL khiến tenant predicate/ràng buộc authorization bị sai không?
7. Statement timeout/cancellation hoặc pool behavior có thay đổi không?

**Một driver update không làm `"SELECT ... " + userInput` trở thành safe**.

### 8.2. Test tại điểm gọi driver

Ví dụ Node `pg`:

```javascript
async function findByEmail(pool, email, principal) {
  return pool.query({
    text: "SELECT id FROM users " +
          "WHERE email = $1 AND tenant_id = $2",
    values: [email, principal.verifiedTenantId],
  });
}
```

Khi nâng version, test object truyền cho driver và integration test bằng DB version mục tiêu. Dữ liệu chứa dấu nháy đơn hợp lệ phải được giữ nguyên là data, và SQL text không chứa raw email. `verifiedTenantId` phải đến từ authenticated context.

### 8.3. ORM migration có thể làm thay đường raw-query

ORM có thể đổi tên API hoặc thêm phương thức `raw`, `literal`, `unsafe`. Một refactor vô tình chuyển từ safe tagged/interpolated API sang plain string/raw API có thể làm mất binding.

Review theo **generated SQL + parameters** và source→sink flow. Không đánh giá chỉ bằng tên method hay assumption “dùng ORM là an toàn”.

### 8.4. Dynamic structure vẫn cần allowlist

SQL values có thể bind nhưng tên table/column, sort direction và operators thường cần:
- Server-owned allowlist.
- Typed query builder/AST.
- Dialect-aware identifier APIs.
- Field-level business authorization.

Một dependency version mới không tự cho phép user chọn arbitrary DB column vì identifier đã được quote.

## 9. NoSQL, search libraries và GraphQL dependencies

### 9.1. NoSQL query object không chỉ là dữ liệu JSON

Một client MongoDB/NoSQL nhận object filter chứa operator semantics. Nếu application forward `req.body.filter` nguyên dạng, nâng driver version không tự làm hành vi ấy an toàn.

```javascript
// KHÔNG NÊN: untrusted JSON điều khiển query structure.
const rows = await db.collection("orders")
  .find(req.body.filter)
  .toArray();
```

Tốt hơn: typed DTO, fixed query operators/fields và tenant scope do server kiểm soát.

Khi thay version, kiểm tra:
- Serialization của nested objects/operators.
- Defaults của query APIs.
- Raw/aggregation/stage APIs.
- Object spread/merge behavior ở application.
- Result/cost/cursor limits.
- Server/client compatibility matrix.

### 9.2. Search DSL và query-string grammar

Một search client có thể thay query DSL generated syntax hoặc parser strictness. Ngay cả khi SQL database đã bind, một chuỗi search query-string từ user vẫn có thể được interpreted thành operators/field selectors trong search engine.

Khi upgrade:
- Kiểm tra field/operator allowlist.
- Wildcard/regex/query-string semantics.
- Size/depth/expensive query budgets.
- Tenant filter không bị override.
- Result fields và visibility.
- Engine/plugin version tương thích.

### 9.3. GraphQL framework/parser version

GraphQL libraries có thể thay:
- Schema validation/strictness.
- Resolver execution và error masking.
- Query depth/complexity policy integration.
- Fragment handling/operation selection.
- Scalar parsing và limits.
- Default introspection/transport behavior theo framework/config.

**GraphQL variables ngăn data trở thành GraphQL query source**, nhưng resolver vẫn cần SQL/NoSQL parameter binding và field/resource authorization. Regression phải chạy qua **resolver→DB**, không chỉ parse GraphQL document.

## 10. HTML sanitizer, templates và browser context

### 10.1. Sanitizer version nhạy cảm vì DOM/parser behavior

Nếu ứng dụng cho rich text HTML, sanitizer thường có allowlist tags/attributes/protocols. Một bản cập nhật có thể:
- Bổ sung/fix cách xử lý markup edge cases.
- Thay default allowed tags/attributes.
- Thay URL protocol policy.
- Thay cách xử lý SVG/MathML.
- Phụ thuộc DOM parser/runtime version khác.
- Thay serialized output, gây lỗi hiển thị hoặc mở lại injection sink.

Khi triage advisory của sanitizer cần kiểm tra **phiên bản chính xác và DOM/runtime đi kèm**, không tự suy rằng mọi XSS đều do sanitizer.

### 10.2. Output encoding theo context vẫn bắt buộc

Một text field bình thường không cần được “sanitize HTML” để dùng như plain text nếu output được đưa qua:
- Template autoescape đúng HTML context.
- `textContent`/safe DOM APIs.
- Context-aware encoding cho attribute/URL/JS/CSS khi thực sự cần.

Ngược lại, `innerHTML = untrustedString` là sink nguy hiểm nếu không có kiểm soát rich HTML tương ứng. Updating sanitizer package **không tự sửa** chỗ app bypass sanitizer.

### 10.3. Template engine version và autoescape defaults

Một template engine có thể có khác biệt về:
- Autoescaping mặc định.
- Safe-string marker/taint.
- HTML/attribute context.
- Template inheritance/include behavior.
- Expression evaluation capabilities.
- User-supplied template source.
- Sandbox restrictions.

Tuy nhiên **template sandbox không được coi là ranh giới bảo mật tuyệt đối**. Nếu user được compile arbitrary template source, cần thiết kế capability restrictions và trust model riêng; đơn giản nâng sandbox version không đủ.

### 10.4. Checklist upgrade sanitizer/template

1. Pin package và DOM/parser transitive dependency đúng.
2. Xem release notes/advisory và allowed markup changes.
3. Chạy test input plain text có dấu đặc biệt.
4. Chạy rich-text policy tests với tags/attrs/protocols được phép/cấm.
5. Kiểm tra output thực trong browser DOM và đúng frontend rendering APIs.
6. Test saved HTML cũ hiển thị sau upgrade.
7. Kiểm tra server-side rendering/hydration semantics.
8. Đảm bảo không có fallback `dangerouslySetInnerHTML`/`innerHTML` bypass.
9. Tách app-level output encoding bugs khỏi library CVE.
10. Theo dõi false positives/format changes ở clients.

## 11. XML, LDAP, XPath và URL parsers

### 11.1. XML parser defaults phải được cấu hình rõ

Các rủi ro XML đáng review:
- DTD handling.
- External entities.
- Remote/local resource resolution.
- Entity expansion.
- XInclude.
- Document depth/size.
- Schema validation external references.

Một version upgrade có thể đổi default hoặc API options, nhưng **không nên dựa vào default bất kể version**. Khai báo explicit secure parser settings, test một controlled XML fixture trên runtime được hỗ trợ và giới hạn resource use.

### 11.2. XPath/XQuery không được xử lý bằng XML escaping

XPath/XQuery strings có grammar riêng. Dùng variable binding hoặc fixed expressions; nếu user chọn selectors, cần allowlist. XML parser update không làm expression được nối từ user thành safe XPath.

### 11.3. LDAP filter và DN là hai context khác nhau

Version upgrade LDAP client cần kiểm tra helper functions:
- Filter value escaping.
- DN escaping.
- Unicode/encoding.
- Base DN/scope.
- Search result/time limits.

**Không dùng một hàm escape chung cho filter và DN.** Test với text hợp lệ có special characters và xác minh semantics.

### 11.4. URL parser, redirects và SSRF

Một URL library mới có thể thay cách parse:
- Hostname normalization.
- IPv4/IPv6 literals.
- Scheme/port.
- Percent encoding.
- Credentials trong URL.
- IDNA/Unicode domain names.
- Redirect resolution.

Nếu ứng dụng kiểm tra URL bằng parser A nhưng HTTP client thực thi bằng parser B, semantics khác nhau có thể dẫn đến SSRF hoặc policy bypass. Regression phải đánh giá **cùng canonical destination** qua validation, DNS/IP policy và redirects; không chỉ test một string allowlist regex.

## 12. OS command, process helpers và serialization

### 12.1. Process-spawning API

Khi nâng runtime/framework:
- Kiểm tra `shell=True`/shell string vs argv array.
- Option parsing và argument escaping.
- Working directory, environment, PATH resolution.
- Timeout/cancellation.
- File/path handling và privileges.
- Error logging không lộ raw command args.

Một version mới của subprocess wrapper không tự ngăn argument injection nếu ứng dụng truyền user-selected options không có allowlist.

### 12.2. Serialization/deserialization dependencies

Version changes có thể ảnh hưởng:
- Polymorphic type resolution.
- Unsafe object deserialization.
- Duplicate keys.
- Allowed classes/types.
- Parser recursion/depth/size limits.
- YAML tags và implicit constructors.
- Encoding/normalization.

Nên ưu tiên data-only formats/typed schema; không deserialise arbitrary objects từ untrusted sources bằng API có khả năng khởi tạo loại đối tượng ngoài ý định. **Độ tin cậy của dependency không biến raw untrusted bytes thành safe object graph**.

### 12.3. Logs và error formatting

Một framework upgrade có thể thay cách render exception:
- Debug traceback mặc định.
- Raw SQL/parameters trong error output.
- Log formatter escape control characters.
- Headers/status.
- Request ID propagation.

Regression nên kiểm tra public error contract không tiết lộ stack, SQL, file paths, secrets; structured logs có redaction và cardinality hữu hạn.

## 13. LLM/prompt-injection libraries và tool integrations

Một ứng dụng dùng LLM có thể phụ thuộc:
- Model SDK và streaming parser.
- Tool-calling adapters.
- Prompt/template library.
- RAG document loaders.
- HTML/PDF/document parsers.
- Vector-store/search client.
- Workflow/orchestration plugins.

Một version change có thể làm thay:
- Tool-call schema validation.
- Cách serialize instructions và untrusted text.
- Default tool permissions.
- Retry/parallel tool execution.
- How retrieved content is formatted.
- Token/context truncation.
- Error output có chứa secrets/prompts không.

### 13.1. Không xem version upgrade như prompt-injection mitigation đầy đủ

Prompt injection xảy ra khi untrusted content ảnh hưởng hành vi của model/agent trái trust boundaries. Kể cả SDK đã patch, app phải:
- Tách trusted instructions khỏi retrieved/user content.
- Giới hạn quyền tools theo principal/task.
- Không đưa secrets vào contexts không cần.
- Require approval cho privileged/external side effects.
- Validate tool arguments bằng schema và authorization.
- Ghi audit và limit tool-call budgets.

### 13.2. Kiểm thử khi nâng SDK

Trong sandbox với synthetic fixtures:
- Untrusted document text không tự kích hoạt tool privileged.
- Tool arguments phải qua schema validation.
- Cross-tenant data isolation.
- Retry không nhân đôi side effects.
- Output streaming errors không leak private context.
- Context truncation không loại bỏ required policy controls.
- Adapters không tự chuyển plain text thành tool instruction.

Test cases cần được duy trì cùng phiên bản workflow; **không suy tính tương đương behavior chỉ vì package API vẫn compile**.

## 14. Từ danh sách packages sang dependency inventory vận hành

Một dependency inventory có chất lượng nên chứa:
- Service/application và owner.
- Artifact/build ID.
- Declared and resolved versions.
- Direct/transitive relationship.
- Runtime/build/dev scope.
- Package ecosystem, name, namespace.
- Integrity/source location (khi có).
- Container/base image, language runtime.
- Platform/OS/DB/parser dependencies liên quan.
- Advisory matches và triage status.
- Support lifecycle/EOL.
- Deployment environments đang chạy artifact đó.
- Changelog of upgrade/rollback decisions.

Không phải trường nào cũng là **public asset**; xem đây là dữ liệu vận hành có quyền truy cập và retention.

### 14.1. SBOM là gì?

**Software Bill of Materials (SBOM)** liệt kê các thành phần của một software artifact. Những định dạng thông dụng gồm SPDX và CycloneDX. Tùy tooling/SBOM depth, có thể ghi:
- Component name/version.
- Package identifier.
- Dependency relationships.
- Integrity hashes.
- Artifact/build identity.
- Licenses/provenance.
- Vulnerability associations được bổ sung bởi công cụ khác.

SBOM **không tự bảo đảm** các components an toàn. Nó giúp trả lời **“có những gì trong artifact này?”**; việc **“có khai thác được hay cần patch?”** đòi security advisory, context và test.

### 14.2. Inventory theo artifact, không chỉ branch

Một repository có thể build nhiều services/images từ một monorepo. SBOM của worker image khác API image; frontend bundle khác server runtime; staging khác production nếu deployments chưa đồng bộ.

Mỗi artifact cần có identifier và deployment mapping. Nếu một advisory nhắm package chỉ có trong test tooling, mức độ exposure khác package ở public API process.

### 14.3. Product identity và naming

Tên package giống nhau ở hai ecosystems không nhất thiết cùng product. Khi ánh xạ advisory cần **ecosystem, namespace, package ID và version** đúng; một regex trên tên string đơn thuần có thể báo false positive hoặc bỏ sót.

## 15. Advisory, CVE, GHSA và các nguồn cảnh báo: đọc đúng phạm vi

Một thông báo lỗ hổng thường có:
- Advisory ID/CVE ID (nếu được cấp).
- Package/product và affected version ranges.
- Description of flaw/impact.
- Prerequisites và affected APIs/configurations.
- Fixed version hoặc workaround.
- Publication/update date.
- Severity, CVSS/EPSS hoặc các dữ liệu ưu tiên khác.
- References tới upstream maintainers và issue/patch.

Nguồn có thể gồm upstream vendor/security advisory, GitHub Security Advisories, OSV, NVD, language ecosystem advisories và thông báo của distro/container vendor.

**Không dùng CVE ID như phép chứng minh tự động rằng application bị khai thác được.** Đây là tín hiệu để xác định điều kiện liên quan, version thực tế và exposure.

### 15.1. Các trường cần kiểm tra

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, RubyGems, OS package? |
| Package identity | Có đúng package/group/artifact/name không? |
| Affected range | Version **đã resolve** có thuộc khoảng bị ảnh hưởng không? |
| Fixed version | Có patch/backport trên branch đang dùng không? |
| Vulnerable function | Application có gọi đến API/code path ấy không? |
| Prerequisites | Config/defaults, input format, privilege, platform nào cần có? |
| Exposure | Internet-facing route, authenticated endpoint, CI-only task? |
| Trust boundary | User data có vào parser/API tương ứng không? |
| Impact | XSS, SQL injection, SSRF, XXE, DoS, secrets leak hay issue khác? |
| Mitigations | Binding, allowlist, sandbox, network policy, least privilege? |
| Operational status | Patch deployed ở tất cả relevant artifacts chưa? |
| Evidence | Test/trace/review nào ủng hộ kết luận reachability? |

### 15.2. CVSS không thay bối cảnh ứng dụng

Một advisory high severity trong package parse HTML có thể không reachable nếu ứng dụng không render HTML bằng package đó; nhưng có thể rủi ro cao nếu endpoint rich-text public đang dùng chính code path.

Ngược lại, một finding thấp theo scoring chung vẫn cần ưu tiên khi application dùng function ấy trên dữ liệu nhạy cảm với quyền rộng. Đánh giá theo **asset exposure, exploit preconditions, data sensitivity, compensating controls và business impact**.

### 15.3. Version fixed không có nghĩa đã deployed

Sau khi tăng version:
1. Lockfile được resolve đúng.
2. CI build với clean install.
3. Artifact được tạo và scan.
4. Artifact được promote tới môi trường đích.
5. Rollout hoàn thành trên pods/workers/scheduled jobs.
6. Telemetry xác nhận phiên bản/behavior đang chạy.
7. Residual old images/caches/clients được xử lý theo policy.

Nếu thiếu bước cuối, báo “patched in production” có thể không chính xác.

### 15.4. Advisory thay đổi theo thời gian

Một advisory ban đầu có thể được cập nhật phạm vi version, severity hoặc prerequisites. Quy trình triage nên lưu:
- Thời điểm phân tích.
- Source/revision của advisory.
- Dependency graph/build ID.
- Owner.
- Kết luận và lý do.
- Next review date.

Không tạo một nhãn `NOT_AFFECTED` vĩnh viễn chỉ vì ở thời điểm trước đó chưa thấy code path.

## 16. Reachability và exploitability: không đồng nhất “đã cài” với “có thể khai thác”

Một dependency có thể:
- **Present** trong artifact.
- **Loaded** ở runtime.
- **Reachable** từ một code path.
- **Exposed** cho input không tin cậy.
- **Exploitable** khi đáp ứng thêm prerequisites.

Đây là những khái niệm khác nhau.

```mermaid
flowchart TD
    A["Advisory matches resolved package/version"] --> B{"Artifact deployed?"}
    B -->|"Không"| C["Build/dev exposure review"]
    B -->|"Có"| D{"Vulnerable API reachable?"}
    D -->|"Chưa rõ"| E["Investigate graph + instrumentation"]
    D -->|"Có"| F{"Untrusted input/config prerequisites?"}
    F -->|"Có"| G["Prioritize patch + controlled mitigation"]
    F -->|"Không"| H["Document evidence and residual risk"]
    E --> I["Time-bound triage + rescan"]
    H --> I
    C --> I
    G --> J["Upgrade / verify / deploy"]
    J --> K["Confirm running versions and regression"]
```

### 16.1. Các ví dụ

**Sanitizer vulnerability:** Package nằm trong bundle nhưng component rich-text có hoặc không sử dụng API bị ảnh hưởng? Input đến từ người dùng hay trusted pre-rendered content? DOM implementation/version nào dùng?

**XML parser issue:** Parser có bật external entity resolution không? DTD có bị disabled? Input XML đến từ public upload hay chỉ từ một signed source? Có thể đọc file/network resource với process permissions nào?

**SQL driver bug:** Ứng dụng dùng API binding được khuyến nghị hay raw escape path bị ảnh hưởng? Query value đi từ HTTP không? DB dialect/encoding nào?

**Build tool flaw:** Package không chạy trong API pod nhưng có thể thực thi trong CI với registry tokens/secrets. Vậy exposure là supply-chain, không phải end-user HTTP injection.

### 16.2. Không dùng reachability analysis như lý do trì hoãn vô hạn

Static call graph có thể không thấy:
- Reflection/dynamic imports.
- Serialization callbacks.
- Plugin hooks.
- Code generation.
- Dependency-internal invocation.
- Feature flags bật ở production.
- Worker jobs hoặc indirect runtime paths.

Kết luận “not reachable” cần **bằng chứng và giới hạn tin cậy**, không chỉ vì một tool không tìm thấy reference.

### 16.3. Một số lỗi dễ bị kích hoạt không cần gọi API rõ ràng

Nếu package chạy lifecycle scripts trong install/build, execution xảy ra trước runtime business call graph. Vì thế reachability của supply-chain/build risk không đo được bằng cách tìm `import` ở source code ứng dụng.

## 17. Triage và ưu tiên nâng cấp theo rủi ro

Một rubric minh họa:

| Yếu tố | Thấp hơn | Cao hơn |
| --- | --- | --- |
| Runtime exposure | Build-only trong isolated runner | Public API parser |
| Input control | Trusted static files | Anonymous upload/request |
| Sensitive data | Public catalog | Secrets, tenant-private records |
| Code path | Không reachable có bằng chứng | Direct reachable vulnerable API |
| Privileges | Least-privilege isolated process | Broad DB/filesystem/network rights |
| Detection/containment | Verified guard + alert | Không logging/monitoring |
| Available remediation | Patch + tests dễ triển khai | No fix, major migration khó |
| Operational blast radius | Một internal service | Nhiều internet-facing services |

### 17.1. Một số cấp độ xử lý

- **Khẩn:** Upstream công bố issue có tính khai thác thực tế và exposed path rõ; thực hiện containment, patch/disable feature hoặc restrict access theo incident policy.
- **Ưu tiên cao:** Affected version đang chạy ở boundary untrusted; patch available hoặc workaround xác minh được.
- **Theo chu kỳ:** Security maintenance/compatibility patch với exposure thấp hơn; đưa vào lịch cập nhật có owner.
- **Theo dõi có điều kiện:** Không affected theo verified version, hoặc code path không reachable với bằng chứng; phải rescan nếu dependency/feature thay đổi.

Đây là định hướng, **không phải SLA phổ quát**. Các tổ chức có thể có SLA cố định theo criticality, regulatory obligations hoặc exploited-vulnerability policies.

### 17.2. Đừng trộn hai nhóm issue vào một kết luận

1. **Application vulnerability:** Ví dụ raw `ORDER BY` ghép từ HTTP.
2. **Third-party vulnerability:** Ví dụ parser có advisory ảnh hưởng version hiện tại.

Cả hai có thể tồn tại cùng lúc. Cập nhật parser giải quyết issue thứ hai (nếu patch đúng) nhưng **không tự sửa** issue thứ nhất.

### 17.3. Rủi ro gián đoạn do cập nhật cũng cần quản lý

Nếu nâng major ORM làm sai query builder và tenant scoping, một patch vội có thể gây lỗi phân quyền. Mục tiêu là **giảm rủi ro tổng thể**:
- Dùng môi trường staging.
- Test authorization/injection invariants.
- Canary release.
- Có rollback plan.
- Ưu tiên backport/security-supported branch khi phù hợp.
- Đặt temporary compensating controls với thời hạn và người chịu trách nhiệm.

Không giữ một dependency known vulnerable mãi mãi chỉ vì regression tests chưa được viết; phải ưu tiên xây tests và kế hoạch khắc phục.

## 18. Chọn chiến lược nâng cấp: patch, minor, major, replace, isolate

### 18.1. Patch/minor có phạm vi nhỏ

Thường là lựa chọn đầu tiên nếu fixed release nằm trong supported branch và semantics được giữ. Quy trình:
1. Đọc release notes và advisory.
2. Kiểm tra graph transitive.
3. Update lock và clean build.
4. Chạy contract/security regression.
5. Deploy canary và quan sát.
6. Promote theo rollout policy.

### 18.2. Major upgrade hoặc thay dependency

Khi package không còn support, fix chỉ nằm ở major hoặc API bị deprecate:
- Phân tích breaking changes.
- Tách adapter/wrapper để giảm ảnh hưởng.
- Viết **behavioral tests trước migration**.
- Review lại secure defaults và raw escape hatches.
- Kiểm tra performance/cost trên workload tiêu biểu.
- Lập migration theo services/call sites.
- Có rollback/migration fallback được duyệt.

### 18.3. Workaround không thay patch lâu dài

Một workaround có thể là:
- Disable vulnerable parser feature.
- Hạn chế untrusted input path.
- Tắt rich-text editing tạm thời.
- Chuyển sang fixed schema/typed parser.
- Network egress restriction.
- Giảm role privileges, thêm resource limits.
- Tạm route qua feature đã được kiểm chứng khác.

**Workaround cần có threat model, tests, owner và expiration/review date**, không ghi “WAF đã chặn nên dependency không cần update” vô thời hạn.

### 18.4. Rollback không đồng nghĩa trở về trạng thái an toàn

Nếu bản cũ có known issue nhưng bản mới gây regression, rollback là một **incident trade-off**. Cần:
- Containment bổ sung cho bản cũ nếu còn exposure.
- Hành động sửa regression.
- Tài liệu risk acceptance có thời hạn.
- Monitoring và priority kế tiếp.

Đừng tự hủy dữ liệu hoặc áp rollback migration không tương thích khi chưa kiểm tra schema/data changes.

## 19. npm/Node.js: manifest, lockfile và clean install

Ví dụ `package.json`:

```json
{
  "name": "secure-api",
  "private": true,
  "dependencies": {
    "express": "^5.0.0"
  }
}
```

**Tên/version chỉ là ví dụ cú pháp, không phải khuyến nghị rằng phiên bản trong snippet hiện đang là bản mới hoặc bảo mật.** Khi áp dụng thực tế, chọn release supported đã được xác minh theo release notes và advisory.

### 19.1. Các lệnh phục vụ kiểm tra (chạy trong repository được phép)

```bash
# Xem graph đã resolve cho package đang điều tra.
npm ls express

# Đọc advisory theo metadata resolver/registry.
npm audit

# Kiểm tra dependency updates do package manager đề xuất.
npm outdated

# CI/production build từ lockfile hiện có, không tự resolve tùy ý.
npm ci
```

**Không dùng `npm audit fix --force` như bước production mặc định.** Công cụ có thể đề xuất nâng major hoặc thay dependency graph theo cách cần review. Không sử dụng `npm install` vô điều kiện trong CI nếu yêu cầu frozen lock.

### 19.2. Phân biệt `npm ci` và `npm install`

Thông thường `npm ci` yêu cầu lockfile và package manifest nhất quán, cài clean graph theo lock; `npm install` có thể cập nhật lock/resolution theo nhu cầu. Cần kiểm tra npm version và các install flags đi kèm vì behavior có thể phụ thuộc cấu hình.

**Không cho rằng npm ci bảo vệ khỏi malicious install scripts hoặc compromised registry**. Nó giúp kiểm soát resolved graph, còn provenance/integrity và script policy là vấn đề bổ sung.

### 19.3. `overrides` và transitive dependencies

Nếu advisory liên quan một package transitive, npm có `overrides` để điều chỉnh graph trong những trường hợp phù hợp. Tuy nhiên:
- Xác minh version thay thế thực sự compatible với parent.
- Tránh ép một bản làm API behavior sai.
- Chạy tests và review lockfile diff.
- Không dùng override để che package không còn support vô thời hạn.
- Ghi lý do và lịch xóa override.

### 19.4. Frontend bundles và sanitizer

Ngay cả khi npm graph ở server đã patch, một frontend build có thể còn cached trong CDN hoặc người dùng đang chạy bundle cũ. Quan sát static asset versions/digests và áp cache invalidation/release policy phù hợp.

### 19.5. Install scripts và token exposure

Các package scripts có thể chạy lệnh trong quá trình cài/build. CI nên:
- Dùng credentials tối thiểu.
- Không cấp production secrets cho install job không cần.
- Review packages có native/postinstall behaviors.
- Cân nhắc script restrictions theo khả năng tương thích.
- Cố định registry/source và integrity.
- Quản lý cache và provenance.

**Chặn scripts toàn bộ có thể làm một số native packages không build được**; cần đánh giá từng pipeline, không coi một flag duy nhất là đủ.

## 20. Python: version constraints, hashes và security scanning

Python ecosystem có nhiều workflow: `pip`, `pip-tools`, Poetry, uv, lock/resolve files. Không có một cơ chế giống npm duy nhất cho mọi dự án.

### 20.1. `requirements.txt` và constraint pins

Ví dụ:

```text
# Ví dụ minh họa, không phải bảng versions được đề xuất.
example-parser==2.7.1
example-client==1.4.3
```

Pins làm rõ requested versions, nhưng vẫn cần biết:
- Transitive graph và platform markers.
- Build isolation dependencies.
- Wheels vs source distributions.
- Native/system libraries.
- Python interpreter version.
- Lock/reproducibility tool đang dùng.

### 20.2. `pip --require-hashes`

Trong workflow pip phù hợp, hashed requirements có thể buộc packages có hashes khớp với artifacts được phép. Nhưng cần quản lý đầy đủ transitive dependencies/hash entries và platform builds; không tự thêm flag khi requirements chưa đáp ứng để rồi bỏ kiểm tra vì build fail.

Ví dụ minh họa command shape:

```bash
python -m pip install --require-hashes -r requirements.txt
```

Cần chuẩn bị requirements có pinned versions và hashes hợp lệ. **Không tự xem hash integrity là bằng chứng package không chứa vulnerability**: một artifact độc hại vẫn có hash hợp lệ nếu hash của chính artifact ấy được chấp nhận mà không có provenance đáng tin.

### 20.3. Advisory scanning

`pip-audit` và các công cụ ecosystem tương ứng có thể phân tích packages/advisories. Ví dụ (khi tool đã được chọn/cài trong pipeline):

```bash
python -m pip_audit
```

Version/flags/tool availability phải xác minh theo môi trường; report scanner còn cần con người đánh giá reachability/exposure, không dùng “0 findings” như chứng nhận an toàn tuyệt đối.

### 20.4. Python parser/security nuances

Khi nâng:
- SQLAlchemy/psycopg: binding, textual SQL, typed expressions, dialect.
- YAML deserializer: safe loader vs arbitrary constructors.
- Jinja/template: autoescape, safe string, expression policies.
- XML lxml/ElementTree: parser features, entity/network behavior.
- URL/httpx/requests: redirects, decoding, proxies, host validation.
- Markdown/HTML sanitizers: allowlist và downstream DOM semantics.

**Không đánh đồng Python interpreter version với package graph**: cần quản trị cả hai.

## 21. Java/Maven/Gradle và dependency mediation

### 21.1. Maven BOM/dependencyManagement

Maven có `dependencyManagement`/BOM để điều phối versions, nhưng:
- Phiên bản thực tế có thể bị ảnh hưởng bởi parent POM, dependency mediation và overrides.
- Một dependency có nhiều versions trong graph cần được xem version effective.
- Plugins/build classpath cũng có dependency risk.
- App server/JDK runtime nằm ngoài POM.

Một lệnh hỗ trợ kiểm tra graph (trên dự án được phép):

```bash
mvn dependency:tree
```

Với security response, kiểm tra cả direct/transitive dependencies và JAR có thực sự nằm trong artifact được deploy.

### 21.2. Gradle dependency locking và verification

Gradle hỗ trợ các cơ chế như:
- Dependency constraints/version catalogs.
- Dependency locking.
- Dependency verification (checksums/signatures theo cấu hình).
- Resolution reports/insight.
- Build scans/provenance tùy tooling.

Ví dụ lệnh khám phá phụ thuộc:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency example-library
```

**Các task/lệnh phụ thuộc build scripts, wrapper và cấu hình dự án**; không giả định chạy mọi lệnh là an toàn hoặc offline. Trong workflow worker hiện tại, các lệnh chỉ là tài liệu, không được thực thi.

### 21.3. Framework upgrade và secure defaults

Với Spring Boot/Hibernate hoặc Java XML frameworks:
- Cấu hình parser/security filters/exception handling có thể đổi.
- API `@Query` vs raw native SQL có semantics khác.
- Template engine autoescape cần test.
- Jackson/YAML polymorphic deserialization cần type constraints.
- Servlet/WebFlux proxy/header/URL parsing có thể khác.

Viết integration tests với actual JDK/app server/DB/dialect, không chỉ unit test code tự viết.

### 21.4. Đừng override một transitive JAR chỉ vì tên version lớn hơn

Một framework BOM thường xác định compatibility matrix. Ép upgrade từng package lẻ ngoài matrix có thể dẫn tới runtime exceptions, classpath conflicts hoặc behavior drift. Nếu security fix buộc override, cần vendor guidance, tests và kế hoạch nâng platform release phù hợp.

## 22. Go modules, .NET/NuGet, Rust/Cargo và container images

### 22.1. Go

Go module graph thường được quản lý bởi `go.mod` và checksum `go.sum`. Các lệnh có thể hỗ trợ xem:

```bash
go list -m all
go mod graph
```

Đánh giá security cần xét:
- Module version đã chọn theo Go module version selection.
- Go toolchain version và standard library issues.
- Native/system integration.
- Whether affected code is reachable trong binary.
- Dependency replacements/forks và source trust.

`go.sum` chứa checksum records; nó không tự là full list của tất cả code được link hoặc chứng nhận runtime không có vulnerability. Với Go binary, binary/module metadata và SBOM giúp nối tới deployed artifact.

### 22.2. .NET / NuGet

Trong .NET:
- PackageReference versions và transitive restore graph.
- `packages.lock.json` khi bật lock-file feature.
- Target framework/runtime version.
- EF Core/raw SQL API behavior.
- Hosting/reverse proxy configuration.
- NuGet package sources, signatures và cache.

Một release .NET runtime có security fix khác với NuGet dependency upgrade; phải quản trị cả runtime và packages.

### 22.3. Rust/Cargo

`Cargo.toml` chứa constraints; `Cargo.lock` ghi resolved versions theo use case. `cargo audit`/RustSec ecosystem tools có thể hỗ trợ triage khi được cấu hình, nhưng patch vẫn cần tests/compatibility. `unsafe` code, FFI và native libraries có risk khác Rust type safety.

### 22.4. Container/base image

Ví dụ tham chiếu:

```dockerfile
# Demo format: digest chỉ mang tính minh họa, không dùng để build.
FROM python:3.13-slim@sha256:EXAMPLE_DIGEST
```

**Không dùng literal `EXAMPLE_DIGEST` trong build thật.** Production image cần digest chính xác được tool/vendor xác minh. Digest pin cho artifact identity nhưng:
- Không tự nhận security patch khi base image update.
- Cần rebuild/uprev digest định kỳ.
- OS packages/runtime có advisories riêng.
- Multi-stage builds có nhiều surfaces.
- SBOM nên phân biệt base/runtime/app layers.
- CI provenance và registry policies vẫn cần.

### 22.5. Mutable image tags

`latest` hoặc `stable` có thể trỏ tới artifact khác theo thời gian. Khi cần reproducibility, pin image digest và có chính sách theo dõi upstream updates để không giữ digest cũ có lỗ hổng vô thời hạn.

## 23. Supply-chain controls: version đúng chưa đủ, nguồn artifact cũng quan trọng

Các nguy cơ liên quan:
- Dependency confusion/typosquatting.
- Registry/package-account compromise.
- Malicious install/build scripts.
- Unreviewed transitive updates.
- Mutable tags/URLs.
- Credential theft trong CI.
- Compromised build runner.
- Poisoned caches/artifact repositories.
- Thiếu provenance/signature/integrity verification.

### 23.1. Trust boundaries trong dependency retrieval

```mermaid
flowchart LR
    A["Manifest + reviewed lock"] --> B["Resolver"]
    B --> C["Approved registry / mirror"]
    C --> D["Integrity + provenance checks"]
    D --> E["Isolated build"]
    E --> F["Artifact + SBOM + attestations"]
    F --> G["Scanned / signed deployment"]
    G --> H["Runtime inventory + monitoring"]
    I["Review rules / access control"] --- B
    I --- E
    I --- G
```

### 23.2. Pinning khác provenance

- **Version pinning:** xác định package release mong muốn.
- **Artifact hash:** xác minh bytes nhận khớp digest được ghi.
- **Signature/provenance:** cung cấp bằng chứng về nguồn, quy trình build hoặc publisher theo trust roots/policy.
- **SBOM:** mô tả components.
- **SCA/advisory scan:** ánh xạ components tới known issues.
- **Runtime verification:** xác định artifact đang chạy.

Mỗi kiểm soát giải quyết vấn đề khác nhau; không một thứ nào tự thay tất cả phần còn lại.

### 23.3. Không chấp nhận cache cũ là “patch đã áp”

Một CI cache có thể giúp build nhanh nhưng cũng có thể giữ artifact/version cũ hoặc nguồn không mong muốn. Cần kiểm soát cache key theo lockfile/toolchain, integrity checks và policy xóa/invalidate khi incident.

### 23.4. Một package không còn bảo trì

Nếu không có upstream security support:
1. Xem fork/community maintenance có đáng tin không.
2. Có khả năng thay dependency bằng API tối thiểu hơn không.
3. Có thể cô lập vulnerable parser trong restricted service không.
4. Có thể loại feature/format không cần không.
5. Lập migration timeline và owner.
6. Không coi “không có CVE được công bố” là “không có lỗi”.


## 24. Regression suite cho dependency upgrade liên quan injection

Một dependency update không nên chỉ được kiểm bằng test “server còn trả 200”. **Kiểm tra các bất biến mà ứng dụng dựa vào**: dữ liệu không trở thành cú pháp thực thi, quyền không bị thay đổi, parser chặn đúng những cấu trúc nguy hiểm và không rò thông tin lỗi.

### 24.1. Bốn nhóm kiểm thử cần phân biệt

1. **Positive semantic tests:** Text hợp lệ chứa apostrophe, Unicode, HTML-special characters, JSON delimiters vẫn được giữ nguyên là data.
2. **Negative grammar tests:** User không tự chọn SQL fragment, NoSQL operator, XPath selector, template expression, URL destination trái policy.
3. **Authorization tests:** Tenant/principal/resource/field scopes vẫn có hiệu lực sau query, render hoặc tool call.
4. **Resource/error tests:** Body/depth/query limits, timeout, cleanup, safe error envelope và redacted logs.

| Dependency boundary | Positive case | Negative/security case |
| --- | --- | --- |
| SQL driver | Apostrophe/Unicode được bind | Raw interpolation không vào SQL text |
| ORM | Approved filters có kết quả đúng | User sort không thành arbitrary column |
| MongoDB | Scalar string giữ nguyên nghĩa | Raw operator-like object bị reject |
| HTML sanitizer | Allowed rich markup còn đúng | Disallowed attributes/schemes bị loại |
| Template engine | Text special chars render đúng | User content không compile template |
| XML parser | Valid XML parse | DTD/external resource access disabled |
| URL parser/client | Approved URL hoạt động | Redirect/private network policy đúng |
| LDAP | Filter value chứa special characters | Không thay filter grammar/DN |
| XPath | Variable binding trả đúng node | Selector ngoài allowlist bị từ chối |
| GraphQL | Variables/scalars đúng semantics | Field authz/depth limits không đổi |
| Search client | Keyword search hợp lệ | Query-string operators không được lạm dụng |
| LLM tool adapter | Valid structured args chạy | Untrusted content không đổi quyền tools |
| Logging/error layer | Stable codes, redaction | Không echo SQL/stack/token |
| Multipart/parser | Body hợp limit đi qua | Oversized/deep input bị reject sớm |

**Không thay toàn bộ bộ test bằng blacklist payload.** Mỗi dependency có interpreter và grammar riêng.

### 24.2. Test sát giới hạn trong môi trường được phép

Đối với body/field/array/depth, test `N-1`, `N`, `N+1` bằng synthetic fixtures nhỏ. Với URL redirects, dùng local fake HTTP client/server; với XML, dùng controlled resolver trong sandbox. Nếu có ReDoS hoặc decompression risk, áp deadline/CPU/RAM budget; không chạy payload vô hạn trên production.

### 24.3. Một mock không thay dependency thực

- **Unit test:** xác minh code gọi đúng API và truyền parameter collection.
- **Component test:** chạy parser/driver/sanitizer thật trên fixture tổng hợp.
- **Integration test:** chạy qua gateway→app→DB/browser/worker trong test environment.
- **Canary:** xác minh compatibility/observability sau rollout có giới hạn.

Nếu upgrade ảnh hưởng thư viện parser, chỉ test mock của chính thư viện ấy sẽ **không kiểm tra phần implementation vừa thay đổi**.

## 25. Ví dụ Python: test binding ở application boundary

```python
from dataclasses import dataclass

@dataclass
class CapturedQuery:
    text: str
    params: tuple

class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, text, params):
        self.calls.append(CapturedQuery(text, tuple(params)))
        return []

def lookup_user(conn, email, trusted_tenant):
    if type(email) is not str or len(email) > 254:
        raise ValueError("Invalid email")

    return conn.execute(
        "SELECT id FROM users " +
        "WHERE email = ? AND tenant_id = ?",
        (email, trusted_tenant),
    )

def test_apostrophe_is_bound_value():
    connection = FakeConnection()
    email = "o'connor@example.com"

    lookup_user(connection, email, "tenant-A")

    assert len(connection.calls) == 1
    command = connection.calls[0]
    assert command.text == (
        "SELECT id FROM users "
        "WHERE email = ? AND tenant_id = ?"
    )
    assert command.params == (email, "tenant-A")
    assert email not in command.text

def test_invalid_type_rejected_before_db():
    connection = FakeConnection()

    try:
        lookup_user(connection, {"unexpected": 1}, "tenant-A")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected input validation failure")

    assert connection.calls == []
```

**Giới hạn:** Test trên chỉ chứng minh **app gửi SQL text và params riêng tới API**. Nó không chứng minh driver version bind đúng khi thực thi thật, và `trusted_tenant` phải đến từ authenticated principal trong production. Bổ sung database integration tests đúng engine/version và BOLA/IDOR tests.

### 25.1. Query structure tests khi dynamic sort

Với sorter cho phép `created` và `total`, test:
- Allowed option sinh đúng trusted identifier.
- Unknown option bị reject trước DB call.
- Direction chỉ nhận enum đã phê duyệt.
- Field-level permission vẫn được enforce.
- Không có raw value trong SQL source.

Test property **“unapproved input không ảnh hưởng query grammar”** mạnh hơn việc xóa vài ký tự rồi kiểm tra xem có crash không.

## 26. HTML/template parser regression sau version bump

Một plain-text output sink có thể dùng `textContent`:

```javascript
import assert from "node:assert/strict";

function renderPlainText(node, value) {
  node.textContent = value;
}

const node = { textContent: "" };
const value = "<b>Report & notes</b>";
renderPlainText(node, value);

assert.equal(node.textContent, "<b>Report & notes</b>");
```

Đây là **unit test của adapter**; không test browser DOM thật. Với rich HTML sanitizer, cần component/browser tests sau sanitize:
- Tag/attribute/protocol nằm ngoài allowlist không có trong output DOM.
- Allowed rich content còn hiển thị đúng.
- SVG/MathML/URL contexts được xử lý theo policy.
- Saved HTML từ phiên bản trước vẫn tương thích và không trở thành XSS.
- Không bypass sanitizer qua raw HTML rendering helper.

**Không chỉ so exact serialized HTML**, vì một bản vá có thể thay attribute order/escaping nhưng giữ DOM semantics. Khi cần, parse output trong cùng browser/runtime mục tiêu rồi assert invariants.

### 26.1. Autoescape không bảo vệ mọi context như nhau

Một template engine có thể hỗ trợ HTML text escape, nhưng JavaScript literal, CSS, URL và DOM sinks có yêu cầu khác. Version upgrade không thay:
- User text phải được coi là data.
- Không compile untrusted template source.
- Cần URL scheme validation trước output.
- Không dùng `innerHTML` cho plain text.
- Không dùng safe-string/raw marker cho untrusted content.

## 27. XML và URL compatibility tests

### 27.1. XML parser config

Trong isolated component test, xác minh:
- DTD/external entities bị tắt nếu policy không cần.
- Không có outbound network/file access do parse input.
- Expansion/depth/bytes limits được áp.
- Valid XML hợp lệ vẫn xử lý.
- Không xuất raw stack trong API error.

**Không suy cấu hình parser an toàn từ default một version**; khai báo rõ options và test trên target runtime.

### 27.2. URL parser và HTTP client phải đồng thuận

Một SSRF guard có thể parse host bằng URL library A và thực hiện request bằng client B. Sau upgrade, cần test:
- Approved scheme/host/port.
- Canonical hostname, IPv4/IPv6 literal, Unicode domain policy.
- Redirects tới denied destination.
- DNS/IP rules và connection-time checks theo threat model.
- Không ghi query chứa token vào logs.
- Không có unbounded redirects/timeouts.

Không đơn giản test một regex allowlist trên URL string. **Điểm cần bảo vệ là destination thực được client kết nối**, bao gồm redirect và name resolution.

### 27.3. Kiểm tra proxy chain

Nếu production có CDN→gateway→app, test HTTP parsing và request-size/duplicate parameter semantics trên topology tương đương. Một test unit của riêng application parser không thể chứng minh CDN/gateway không khác nghĩa.

## 28. Pipeline CI/CD cho dependency update

```mermaid
flowchart TD
    A["Advisory / scheduled update"] --> B["Review graph and lock diff"]
    B --> C["Verify sources, integrity, provenance"]
    C --> D["Generate artifact SBOM"]
    D --> E["SCA + risk triage"]
    E --> F["Isolated clean build"]
    F --> G["Unit + parser contract tests"]
    G --> H["Integration: injection + authz + budgets"]
    H --> I["Versioned artifact with digest"]
    I --> J["Staging + limited canary"]
    J --> K["Verify running version + SLO"]
    K --> L["Promote and close change"]
    M["Rollback / investigate"] --- G
    M --- H
    M --- J
```

### 28.1. Gate có thể kiểm chứng

| Gate | Yêu cầu | Vì sao |
| --- | --- | --- |
| Manifest + lock review | Change được giải thích | Không ẩn transitive upgrades |
| Clean/frozen install | Reproduce resolved graph | Tránh dev/CI khác nhau |
| Source/integrity | Approved packages | Supply-chain boundary |
| SBOM | Artifact→components mapping | Incident/advisory lookup |
| SCA | Findings có triage owner | Không bỏ warnings |
| Unit/component | Bind/encode/parser semantics | Giảm regression |
| Integration | Authz/DB/browser behavior | Bảo vệ flow thật |
| Artifact identity | Image/package digest | Biết chính xác build nào chạy |
| Canary | SLO và error behavior | Giảm blast radius |
| Runtime inventory | Running version matched | Xác nhận remediation deployed |

### 28.2. Khi scanner lỗi hoặc database advisory stale

Không coi “scanner không chạy được” là “zero vulnerabilities”. Ghi scan freshness và policy rõ cho release gate/exception. Có thể block critical release hoặc cho phép với risk approval tùy môi trường; **không tự im lặng bỏ qua dữ liệu không chắc chắn**.

### 28.3. Waiver có thời hạn

Một finding có thể là false positive hoặc package không reachable theo bằng chứng. Nếu exception/waiver:
- Có scope artifact/version rõ.
- Có owner/phê duyệt.
- Nêu lý do và evidence.
- Có expiration/review date.
- Không che metric/advisory hoàn toàn.
- Tự được đánh giá lại nếu code path/version thay đổi.

## 29. Canary, rollback và version thực tế sau deploy

Canary hữu ích để phát hiện:
- Parser rejections hoặc 5xx tăng.
- Query latency/DB errors thay đổi.
- Sanitizer/render compatibility issue.
- Authz field/tenant behavior drift.
- GraphQL resolver cost changes.
- Worker restart/memory pressure.
- Client SDK incompatibility.

Nhưng canary không thể thay security regression suite nếu bug chỉ xuất hiện ở một input edge-case không có trong traffic thật.

### 29.1. Rollback cần xét stateful changes

Rollback plan phải nhìn:
- DB schema/migrations có backward compatibility không?
- Serialized queue messages có tương thích với worker cũ không?
- Frontend bundles/CDN caches có còn version mới không?
- Feature flags đã thay chưa?
- Runtime image cũ có known advisory chưa vá không?
- Các services/cron jobs đã chuyển version đồng bộ chưa?

Nếu rollback đưa hệ thống về một known vulnerable release, đây là **risk trade-off**, cần containment, alert và forward-fix plan; không gọi nó là hoàn toàn an toàn.

### 29.2. Không đóng ticket chỉ vì merge PR

Một remediation hoàn tất khi:
1. Resolved graph có version fixed/mitigated.
2. Builds/tests đã pass.
3. Artifact identity được ghi.
4. Deployed target environments cập nhật.
5. Runtime inventory xác nhận không còn affected artifacts relevant.
6. Security behavior và telemetry ổn.
7. Residual waivers/gaps có owner.

Một worker và API có thể dùng images khác nhau; frontend bundle có thể còn cache. Đánh giá closure theo **toàn bộ deployed surfaces**.

## 30. Risk acceptance và compensating controls

Khi chưa thể nâng version ngay, có thể:
- Disable vulnerable parser feature.
- Tạm khóa rich-text upload/editor.
- Restrict network egress hoặc untrusted import.
- Chuyển parser sang isolated process.
- Giảm quyền DB/service account.
- Limit input sizes/depth/time.
- Áp validated schema và tighter authorization.

Một risk record có thể là:

```yaml
# Minh họa record; không phải metadata phải tạo.
finding_id: ADVISORY-EXAMPLE
component: example-parser
affected_artifact: report-worker
status: temporary_mitigation
owner: platform-security
temporary_controls:
  - disable_untrusted_xml_import
  - outbound_network_restriction
  - parser_size_limits
validation:
  - negative_parser_contract_tests
  - verified_running_artifact
review_date: 2026-12-15
```

**Ngày/ID trong ví dụ không phải một advisory có thật hoặc deadline được áp cho người dùng.** Quản trị thực tế theo security SLA và approval của tổ chức.

### 30.1. Không có exception vĩnh viễn

Mọi waiver nên có owner, affected artifacts/versions, evidence, approval, expiry, next action, monitoring và trigger tái đánh giá. **Không sửa score bằng cách bỏ package khỏi SBOM hoặc disable scanner.**

### 30.2. WAF là defense in depth, không thay patch

Một WAF có thể chặn vài biểu hiện đầu vào nhưng không chứng minh mọi payload/context đều bị ngăn. Nếu parser có advisory xác nhận, cần patch hoặc workaround ở đúng boundary; WAF thường chỉ là compensating control bổ sung.

## 31. Dependency governance trong vận hành

### 31.1. Chu kỳ và ownership

- Trên mỗi PR: Review manifest/lock graph, package sources và build-script changes.
- Định kỳ: Scan deployed SBOM/advisories và EOL/support status.
- Khi security advisory mới: Triage affected versions/exposure, lên remediation có deadline.
- Trước release: Chạy security/parser contract tests và artifact scan.
- Sau deploy: Xác minh runtime graph và observe SLO.
- Trước major migration: Viết behavioral tests và kế hoạch rollback.

Cadence cụ thể phải dựa trên threat model, SLA và quy định áp dụng; không có một lịch phổ quát cho tất cả.

### 31.2. Owners và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Service owner | Xác định API/call sites/behavior contract |
| Platform/build | Registry, lock, CI, provenance, artifact |
| Security | Advisory triage và risk decision |
| QA | Regression suite, test fixtures và compatibility |
| SRE/ops | Canary, monitoring, rollback |
| Data/DB owner | Driver compatibility, DB rights, migrations |

### 31.3. Health metrics

Theo dõi:
- Tỷ lệ deployed artifacts có SBOM/provenance.
- Số affected running artifacts theo risk.
- Số waivers quá hạn.
- Thời gian patch issues có exposure thực tế.
- Runtime/framework còn được support.
- Tỷ lệ clean/frozen installs và deterministic builds.
- Tỷ lệ security tests chạy qua actual driver/parser.
- Số lần rollback/regression do version changes.

**Không thưởng cho mục tiêu “0 advisories” bằng cách khuyến khích xóa packages khỏi inventory hay tắt scanner.**


## 32. Case study A: nâng HTML sanitizer nhưng frontend vẫn có một sink bỏ qua

### 32.1. Bối cảnh

Một ứng dụng hỗ trợ customer notes ở dạng rich HTML. Backend lưu markup đã qua policy, frontend hiển thị trong một dashboard. Dependency inventory phát hiện một sanitizer release có advisory ảnh hưởng những phiên bản nhất định.

**Mục tiêu:** Xác minh phiên bản, đánh giá nguy cơ XSS, cập nhật và kiểm thử không làm sai chức năng rich text.

### 32.2. Sai lầm thường gặp

Một nhóm cập nhật sanitizer trong backend và đóng advisory ticket. Nhưng frontend có hai đường render:

```javascript
// Đường A: rich content theo policy, đi qua sanitizer.
const cleaned = sanitizeRichHtml(note.html);
richPanel.innerHTML = cleaned;

// Đường B: legacy shortcut, bỏ sanitizer hoàn toàn.
legacyPanel.innerHTML = note.rawHtml;
```

Ngay cả khi package sanitizer mới đã khắc phục bug của nó, **đường B vẫn nguy hiểm ở application code**.

### 32.3. Dataflow cần rà soát

```mermaid
flowchart TD
    A["User-supplied rich text"] --> B["Server input policy"]
    B --> C["Stored note"]
    C --> D{"Frontend path"}
    D -->|"Modern panel"| E["Updated sanitizer"]
    E --> F["Browser HTML sink"]
    D -->|"Legacy panel"| G["Raw innerHTML bypass"]
    G --> H["Application-level XSS risk"]
    I["SBOM + bundle version"] --- E
    J["Code review + DOM security tests"] --- D
```

Các câu hỏi:
1. Sanitizer bị advisory có thực sự ở resolved frontend/backend artifact không?
2. Code path bị affected có reachable không?
3. Cùng sanitized output có đi qua library/DOM parser đúng version không?
4. `legacyPanel` có chạy ở production và nhận untrusted content không?
5. Output có được kiểm tra theo allowed tags, attrs, URL schemes không?
6. Browser bundle cũ có còn cache không?

### 32.4. Remediation

- Upgrade sanitizer và graph liên quan theo advisory.
- Bỏ raw `innerHTML` path cho untrusted content.
- Dùng `textContent` cho plain text.
- Với rich HTML, dùng một **single reviewed sanitize/render boundary** theo policy.
- Hạn chế allowed tags/attrs/protocols.
- Viết component/browser tests trên DOM thật.
- Xác minh artifact mới và frontend cache invalidation.
- Theo dõi render errors và security reports.

**Lesson:** Patch một library giải quyết **library flaw**, không tự xóa **unsafe application sink** mà library ấy không được gọi.

## 33. Case study B: nâng ORM/SQL driver và thay đổi API raw-query

### 33.1. Bối cảnh

Một team nâng ORM để giải quyết security advisory và hỗ trợ DB version mới. Trước migration, search API dùng typed query builder và SQL bind.

Sau refactor, một helper mới xuất hiện:

```javascript
// KHÔNG NÊN: user sort đi thẳng vào SQL source.
async function getOrders(db, principal, sortField) {
  const text =
    "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
    sortField;

  return db.query({
    text,
    values: [principal.verifiedTenantId],
  });
}
```

Driver version mới không thể giúp nếu `sortField` là raw user data đã ghép vào query text.

### 33.2. Bài toán gồm **hai việc độc lập**

**Việc A:** Xác nhận ORM/driver upgrade đã áp patch đúng và artifacts không còn affected version.

**Việc B:** Review raw query helper, đưa dynamic sort về allowlist/AST; bind mọi scalar values, kiểm tra tenant/field access, result limits.

Một PR fix dependency có thể **đồng thời giới thiệu injection mới**. Version review phải đọc functional changes của adapter/call sites, không approve chỉ vì scanner report sạch.

### 33.3. Sửa cấu trúc dynamic query

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

async function getOrders(db, principal, sortField) {
  if (
    typeof sortField !== "string" ||
    !Object.hasOwn(SORTS, sortField)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const text =
    "SELECT id FROM orders " +
    "WHERE tenant_id = $1 ORDER BY " + SORTS[sortField];

  return db.query({
    text,
    values: [principal.verifiedTenantId],
  });
}
```

Ở đây `SORTS` là literals do server kiểm soát; thêm business field-level authorization nếu `total_amount` chỉ được một số principals sử dụng.

### 33.4. Test acceptance

1. DB driver/ORM patch version đúng trong resolved graph.
2. SQL text không chứa user-selected raw expression.
3. Allowed sorts tạo đúng approved fields.
4. Unknown sorts bị reject trước query.
5. Tenant lấy từ authenticated context.
6. Principal A không xem documents của B.
7. Query duration/rows trong budget.
8. Unexpected SQL errors không lộ raw details.
9. Rollout không làm thay schema/serialization trái contract.
10. Old app pods/workers đã được xử lý theo deployment plan.

**Lesson:** Update dependency là một **code change security-sensitive**, không chỉ chỉnh số version trong manifest.

## 34. Case study C: XML parser transitive dependency ở worker import

### 34.1. Kiến trúc

Một service tiếp nhận XML qua file import:

```text
Authorized upload
  -> API body-size limit
  -> queue event
  -> report-worker
  -> document processing library
  -> transitive XML parser
  -> storage/DB write
```

Một advisory xuất hiện cho XML parser được kéo vào **qua document processing library**, không được khai báo trực tiếp.

### 34.2. Vấn đề của chỉ xem manifest

API service không import XML parser trực tiếp. Nếu chỉ search source code `import xml-parser` hoặc nhìn danh sách direct packages, team có thể kết luận sai “không bị ảnh hưởng”.

Để triage đúng:
1. Resolve worker dependency graph.
2. Xem XML parser version đã chọn.
3. Liên hệ advisory affected range và API/features.
4. Kiểm tra worker có parse untrusted uploads không.
5. Kiểm tra parser options và process network/filesystem permissions.
6. Xem fix có ở parent library update hay override/backport đáng tin.
7. Chạy controlled parser tests trong isolated worker.
8. Nâng version và build worker artifact mới.
9. Xác nhận queue consumers đang chạy artifact fixed.
10. Theo dõi retry, partial imports và error behavior.

### 34.3. Compensating controls khi chưa thể patch ngay

Có thể:
- Disable XML import tạm thời.
- Chỉ nhận một schema nhỏ có streaming/size/depth limits.
- Tắt DTD/external entities/XInclude theo policy.
- Hạn chế network egress và filesystem permissions.
- Isolate parser worker, giới hạn CPU/RAM.
- Quarantine unsupported inputs và fail với safe error code.

Những controls chỉ có giá trị khi **được xác minh trên parser và topology thật**. Không đóng finding “fixed” chỉ vì config option trên giấy.

### 34.4. Kiểm thử sau patch

- Valid XML samples được parse đúng.
- Controlled fixture với external resource bị từ chối/không truy cập mạng.
- Deep/oversized XML bị reject theo budget.
- Queue không retry vô hạn cùng poison message.
- Failed import không commit partial data trái contract.
- Không log file contents/secrets.
- Worker chỉ dùng least-privilege credentials.
- Dependency graph/artifact SBOM xác nhận version mới.

**Lesson:** Dependency transitive không có import trực tiếp vẫn có thể xử lý untrusted data ở worker có quyền cao.

## 35. Decision tree: khi phát hiện package có cảnh báo bảo mật

```mermaid
flowchart TD
    A["Scanner/advisory identifies package"] --> B["Confirm package + ecosystem + version"]
    B --> C{"Present in deployed artifact?"}
    C -->|"Không"| D["Check CI/build-only exposure; document scope"]
    C -->|"Có"| E["Read advisory: affected API + prerequisites"]
    E --> F{"Path reachable from untrusted input?"}
    F -->|"Có / nghi ngờ mạnh"| G["Contain + schedule verified patch"]
    F -->|"Không có evidence"| H["Document and time-box review"]
    F -->|"Chưa rõ"| I["Trace call graph / instrument in sandbox"]
    G --> J["Lock + build + component tests"]
    H --> K["Rescan on code/version changes"]
    I --> J
    J --> L["Staging + canary + runtime verification"]
    L --> M["Close with evidence and residual risk"]
```

### 35.1. Câu hỏi để tránh kết luận vội

- Có đúng package/vendor/version không?
- Advisory đã update phạm vi impacted versions chưa?
- Package nằm ở build/dev hay internet-facing runtime?
- Code path cần cấu hình nào?
- Untrusted input có thực sự vào path ấy không?
- Đã có patch/backport cho supported branch chưa?
- Có regression test bao phủ parser semantics không?
- Artifact nào đã deploy? Worker/background job cũng đã đổi chưa?
- Có compensating control nào được test không?
- Quyền data/process nếu exploit thành công là gì?

### 35.2. Đối với lỗ hổng ứng dụng không có advisory

Nếu code review tìm raw SQL concat, **không cần đợi CVE**: sửa code bằng binding/allowlist, thêm tests và review quyền. Một scanner không báo lỗi dependency không phản bác lỗ hổng ở application source.

## 36. Anti-pattern: quản trị dependency sai cách

| Anti-pattern | Vì sao nguy hiểm? | Thay thế |
| --- | --- | --- |
| “Dùng latest nên an toàn” | Latest có thể regression/unsupported | Supported verified release + tests |
| “Package cũ chắc chắn bị injection” | Thiếu affected path/evidence | Advisory + reachability |
| “Scanner sạch là code safe” | SCA không thấy app SQL concat | Code review/DAST/unit tests |
| “Có lockfile thì supply chain safe” | Lock không chứng minh provenance | Integrity, approved registry, CI isolation |
| Chỉ nhìn manifest | Không biết resolved/transitive graph | Inspect lock/SBOM/artifact |
| Chỉ scan main branch | Production có image cũ | Runtime deployment inventory |
| Chỉ cập nhật API, quên worker | Transitive issue vẫn còn | Asset/artifact mapping |
| Ép transitive override mù | Compatibility regressions | Vendor guidance + tests |
| Chạy auto-fix force không review | Major API changes tiềm ẩn | Controlled diff/review |
| Tắt scanner để release | Mất tín hiệu bảo mật | Time-bound exception |
| Đổi package name để tránh CVE | Che rủi ro thật | Remediation/waiver |
| Không test sanitizer sau upgrade | DOM behavior drift | Browser component tests |
| Tin template autoescape cho mọi context | JS/URL/CSS khác grammar | Context-aware encoding |
| Upgrade ORM rồi giữ raw sort | App injection không đổi | Allowlisted identifiers |
| XML parser default assumed safe | Version/config drift | Explicit config + tests |
| Thấy version fixed trong PR là xong | Artifact chưa deploy | Runtime confirmation |
| Giữ image digest mãi | Không nhận upstream patches | Tracked digest refresh |
| Mutable `latest` image tag | Build/deploy không tái hiện | Immutable digest + update policy |
| Không review install scripts | CI supply-chain attack | Credential isolation + script policy |
| Dùng plain hash mà không provenance | Hash có thể của artifact không tin cậy | Approved source + attestation |
| Waiver không hết hạn | Known risk kéo dài | Owner/review date/expiry |
| Rollback vô điều kiện | Bản cũ có issue/migration mismatch | Risk-aware rollback |
| Test chỉ HTTP 200 | Không thấy parser/security drift | Contract/security regression |
| Test chỉ mock driver | Không kiểm tra patched implementation | Component/integration tests |
| Log raw SQL/error khi upgrade | Secrets/structure disclosure | Redacted diagnostics |
| Bỏ EOL vì không có CVE | Không còn security support | Replace/isolate/migrate |
| Không theo dõi artifact→service | Không biết nơi còn vulnerable | SBOM + deployment inventory |
| Coi WAF rule là patch | Parser vẫn có bug | Patch/disable feature/restrict scope |
| Bỏ authorization vì binding đúng | Injection và access control khác nhau | Principal/tenant policies |

## 37. Checklist code review: Dependency version

1. Đã xác định manifest, lock/resolved graph và running artifact chưa?
2. Version ranges có hiểu đúng theo ecosystem/tool không?
3. Direct và transitive packages đều được xem xét?
4. Runtime, build-time, dev, optional và platform deps được phân loại?
5. Package source/registry/mirror có đáng tin và được phê duyệt?
6. Lockfile có khớp manifest và clean/frozen install?
7. Integrity/provenance/signatures được kiểm theo policy?
8. Build/install scripts có quyền tối thiểu?
9. CI runner không chứa production secrets không cần?
10. Container/base image digest và runtime versions có inventory?
11. Build artifact có SBOM gắn với ID chính xác?
12. Scanner có dùng fresh advisory data, báo lỗi khi lookup fail?
13. Affected package ID/version ranges có khớp thực tế?
14. Đã đọc prerequisites và vulnerable API trong advisory?
15. Có evidence reachability từ untrusted input?
16. Nếu “not reachable”, assumptions và review expiry có rõ?
17. Các service/worker/frontend/CLI bị ảnh hưởng đã được liệt kê?
18. Có owner và remediation timeframe theo SLA?
19. Có release notes/changelog và breaking-change review?
20. Có kiểm tra default parser/escaping changes?
21. SQL values tiếp tục được bind đúng driver/dialect?
22. ORM raw/unsafe APIs có bị refactor nguy hiểm không?
23. Dynamic sort/table/column/query fragments vẫn được allowlist?
24. Tenant/resource authorization và DB roles còn đúng?
25. NoSQL filter/operator object không nhận arbitrary client structure?
26. Search DSL/query-string grammar có guard và cost budget?
27. LDAP filter và DN escaping có đúng context?
28. XPath/XQuery variable binding và external resources vẫn an toàn?
29. XML DTD/entity/XInclude/depth/size policy explicit?
30. URL parsing, DNS/IP/redirect policy thống nhất giữa layers?
31. HTML sanitizer tags/attrs/protocol policy có regression test?
32. Browser DOM/test frontend legacy sinks đã được xem?
33. Template autoescaping/raw/safe markers đúng context?
34. Deserializer arbitrary type/object construction đã bị hạn chế?
35. OS argv/shell/process timeout và option policy được review?
36. GraphQL depth/cost/field authz/resolver queries đã test?
37. AI tool adapters giữ trust boundary, tool permissions và approvals?
38. Logger/error mapper không lộ raw stack, SQL, PII, token?
39. Security tests có cả positive và negative cases?
40. Parser/library implementation thật đã được component-test?
41. Integration tests chạy đúng DB/runtime/framework versions?
42. Tests có giới hạn bytes/CPU/time và dùng synthetic fixtures?
43. Có canary metrics cho query errors, rejections và latency?
44. Có artifact/graph verification sau deploy?
45. Mọi worker/cron/frontend assets đã được cập nhật hoặc scoped exception?
46. Rollback plan xét schema/queue/client compatibility?
47. Version rollback có còn known issue không?
48. Các waivers có owner, scope, expiry, evidence?
49. Có kế hoạch bỏ EOL/unmaintained packages?
50. Patch closure có bằng chứng chứ không chỉ PR merged?
51. Có theo dõi thay đổi advisory và upstream releases tiếp theo?
52. Có phân biệt app-owned injection bugs với library CVEs?

**Một checklist được đánh dấu “PASS” không thay thế bằng chứng chạy trên artifact/parser đúng version.** Mỗi điểm quan trọng phải gắn với test, configuration, dependency graph hoặc decision record có thể review.


## 38. Câu hỏi tự đánh giá

1. Một library version có thể ảnh hưởng prevention dù application code không đổi bằng những cách nào?
2. Vì sao package cũ không tự đồng nghĩa có injection?
3. Vì sao package mới nhất không tự sửa raw SQL concatenation?
4. Phân biệt **declared**, **resolved**, **built** và **running** versions.
5. Một `package.json` có version range cho bạn biết gì và chưa biết gì?
6. SemVer có bảo đảm patch release không thể breaking không?
7. Manifest exact direct dependency có tự pin mọi transitive versions không?
8. Lockfile đóng vai trò gì trong build reproducibility?
9. Vì sao lockfile không thay integrity và provenance checks?
10. SBOM cho biết gì về artifact, và điều gì nó không chứng minh?
11. Vì sao SBOM cần gắn với build ID/container digest thay vì chỉ một branch?
12. Một parser transitive không import trực tiếp có thể tạo rủi ro thế nào?
13. Runtime/build-time/dev dependencies khác nhau về exposure ra sao?
14. Vì sao một build plugin có thể nguy hiểm dù không chạy trong API process?
15. Khi nào runtime/JDK/DB/OS version cần triage cùng application packages?
16. Một advisory cần những thông tin nào trước khi kết luận affected?
17. “Present” khác “loaded”, “reachable”, “exposed” và “exploitable” thế nào?
18. Vì sao call graph không tìm thấy vulnerable API chưa đủ chứng minh không reachable?
19. Cần kiểm tra conditions và options nào của một HTML sanitizer advisory?
20. Một XML parser upgrade có thể thay DTD/external entity behavior như thế nào?
21. Tại sao nên cấu hình secure parser explicitly thay vì dựa vào defaults?
22. DB driver parameter binding và raw query fragment khác nhau ở đâu?
23. ORM mới có thể làm mất safe binding khi thay raw-query overload thế nào?
24. Tên cột `ORDER BY` có thể bind như ordinary value không?
25. Vì sao identifier quoting chưa đủ nếu user được chọn private fields?
26. Một JSON object đi vào NoSQL driver có thể mang query operators ra sao?
27. Sau upgrade search client, tại sao `query_string` và `match` cần phân biệt?
28. GraphQL variables có bảo vệ SQL bên trong resolver không?
29. Một template engine có autoescape thì `innerHTML` bypass còn rủi ro gì?
30. Vì sao output encoding phải đúng HTML text/attribute/URL/JS/CSS context?
31. LDAP filter escaping có dùng thay DN escaping được không?
32. XPath expression nên truyền user values theo cách nào?
33. Vì sao URL validator và HTTP client phải thống nhất canonical destination?
34. Khi upgrade subprocess helper, cần xem `shell`, argv và option policy gì?
35. Một deserializer có safe typed schema khác arbitrary object construction thế nào?
36. Tại sao AI/LLM tool adapter update không tự xử lý prompt injection?
37. Một scanner báo CVE “high” có đủ để kết luận public exploitability không?
38. Khi nào cần ưu tiên fix ngay dù scanner không có finding?
39. Một package “not reachable” cần ghi bằng chứng/assumptions gì?
40. Vì sao một false-positive waiver phải có expiration date?
41. `npm ci` và `npm install` khác nhau về lockfile behavior như thế nào?
42. Vì sao `npm audit fix --force` không nên là auto-production step?
43. Trong Python, `--require-hashes` giúp gì và chưa giải quyết gì?
44. Vì sao override một transitive JAR ngoài framework BOM có rủi ro?
45. Go `go.sum` có phải một SBOM của binary đang chạy không?
46. Vì sao image digest được pin vẫn cần scheduled refresh?
47. Tại sao test trên mock driver chưa chứng minh patched driver xử lý input đúng?
48. Contract test cho sanitizer nên kiểm tra DOM semantics hay chỉ exact string?
49. Tại sao test parser “vẫn trả 200” không đủ để approve upgrade?
50. Khi nào một canary có thể bỏ sót injection regression?
51. Vì sao patch ticket chưa thể đóng khi worker vẫn dùng old image?
52. Rollback từ bản mới lỗi trở về bản có known vulnerability cần những quyết định nào?
53. Nếu scanner advisory backend unavailable, nên ghi release state thế nào?
54. Một CI pipeline dùng frozen lock nhưng chạy malicious install script có thể vẫn gặp rủi ro gì?
55. Tại sao không nên đưa raw SQL/PII/token vào logs khi đo upgrade compatibility?
56. Một dependency update thay GraphQL/URL/XML parser có thể ảnh hưởng authorization gián tiếp ra sao?
57. Supply-chain source verification khác dependency version matching ở điểm nào?
58. Khi nào replace/unmaintained dependency hợp lý hơn cố pin bản rất cũ?
59. Những dữ liệu nào cần để chứng minh bản vá đã chạy ở tất cả production surfaces?
60. Hãy nêu ba biện pháp chống injection **vẫn phải duy trì** ngay cả khi mọi dependencies đều up to date.

## 39. Tổng kết

**Dependency version** là một phần của vận hành bảo mật ứng dụng: ứng dụng phải biết **đang dùng những thành phần nào**, **version được resolve và deployed thực tế**, **nó xử lý loại dữ liệu không tin cậy nào**, và **có advisory/behavior change liên quan tới các parser boundaries hay không**. Một repo manifest đúng không đồng nghĩa production đã được vá; ngược lại, một advisory match cũng chưa chứng minh application exploitable nếu chưa đánh giá actual version, code path, config và trust context.

Quy trình tốt nối **manifest → dependency graph/lockfile → build artifact + SBOM → source/integrity/provenance → advisory triage → code review → unit/component/integration tests → staging/canary → runtime verification**. Mỗi bước có vai trò riêng:
- **Lock/resolution** giúp biết phiên bản được chọn.
- **Integrity/provenance** giúp đánh giá artifact đến từ nguồn đáng tin.
- **SBOM/inventory** giúp tìm artifacts bị ảnh hưởng.
- **Advisories/SCA** phát hiện known issues, nhưng cần reachability và risk assessment.
- **Contract/security tests** chứng minh API behavior tại đúng driver/parser version.
- **Canary/observability/rollback** giới hạn sự cố do cập nhật và xác nhận deployment.

Với injection prevention, nâng cấp **SQL/NoSQL driver, ORM, template engine, HTML sanitizer, XML/LDAP/XPath parser, URL/HTTP client, GraphQL/search stack và AI tool adapters** phải đi kèm review những invariants: user data chỉ đi vào bound values, dynamic structure qua allowlist/typed builder, output encoding đúng context, external resources bị kiểm soát, resource budgets rõ, principal/tenant authorization không thay đổi. Một update có thể sửa library bug nhưng cũng có thể làm lộ application bug lâu nay hoặc tạo regression mới.

**Không có phiên bản thần kỳ ngăn injection.** Prepared statements, safe query construction, correct escaping/binding theo parser, authorization, least privilege, output encoding, input constraints và defense-in-depth vẫn là trách nhiệm ứng dụng. Tương tự, không được trì hoãn patch đã xác nhận vô hạn; khi cần workaround hoặc rollback, ghi rõ phạm vi, quyền phê duyệt, tests, thời hạn và bước khắc phục tiếp.

**Câu hỏi review quan trọng nhất:** “Phiên bản nào đang thực sự chạy trên các đường xử lý dữ liệu không tin cậy, và chúng ta đã có bằng chứng rằng **trước và sau cập nhật, dữ liệu vẫn là dữ liệu, quyền vẫn đúng và parser không mở thêm khả năng thực thi ngoài ý định** chưa?”








