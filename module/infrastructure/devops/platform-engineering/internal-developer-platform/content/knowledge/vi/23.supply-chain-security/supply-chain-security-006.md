# Giới hạn khả năng thực thi mã tùy ý từ biểu mẫu và tham số người dùng

## 1. Một trường cấu hình nhỏ có thể trở thành lệnh chạy trong control plane

Developer tạo service `orders-api` qua **Internal Developer Platform (IDP)**. Biểu mẫu yêu cầu tên service, runtime, repository, profile database và một trường tùy chọn `postCreateCommand` để chạy bước tùy chỉnh sau khi tạo. Người dùng nhập giá trị hợp lệ cho mục đích của họ; backend ghép chuỗi đó vào shell script và thực thi bằng runner có quyền tạo repository, cấp secret reference và provision database.

Nếu trường command chứa biểu thức shell ngoài dự kiến, input có thể thay đổi luồng lệnh, đọc file, gọi network hoặc dùng credential mà runner đang giữ. Tình huống tương tự xuất hiện khi một trường tên service đi vào template engine, một tham số URL được đưa thẳng vào HTTP client, một biểu thức được chuyển cho evaluator, hoặc một biến YAML được chèn vào CI workflow.

Đây là vấn đề **taint flow từ dữ liệu do người dùng kiểm soát tới điểm thực thi**. Input có thể bắt đầu từ portal, API, CLI, GitOps manifest, webhook, template parameter, catalog metadata hoặc integration event. Nó có thể đi qua nhiều lớp chuẩn hóa rồi tới shell, SQL, template interpreter, dynamic loader, IaC engine, browser DOM hay network client.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*, với service catalog, template, self-service API, guardrail, vận hành và đo trải nghiệm developer. Vì IDP thường chạy với quyền cao hơn người dùng cuối để tạo tài nguyên, **một lỗi thực thi từ input có thể biến thành privilege escalation ở cấp nền tảng**.

**Nguyên tắc trung tâm:** biểu mẫu và API nên nhận **ý định có cấu trúc**, không nhận mã/lệnh tùy ý để chạy với quyền của platform. Mọi giá trị do người dùng kiểm soát phải được xác thực theo schema, gắn đúng ngữ cảnh khi sử dụng, và bị giới hạn ở capability được phép. Nếu một chức năng thực sự cần chạy mã mở rộng, phải có ranh giới thực thi riêng, danh tính/quyền tối thiểu và kiểm soát vòng đời.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện nguồn input không tin cậy và execution sinks trong portal, API, template, CI/CD và provisioning.
2. Phân biệt validation, canonicalization, contextual encoding, parameterization và authorization.
3. Thay thế arbitrary shell/SQL/expression execution bằng API và capability có schema.
4. Bảo vệ template rendering, path/file operations, URL/network access và deserialization.
5. Thiết kế input contract có enum, bounds, ownership checks và safe defaults.
6. Xây taint analysis, negative tests và sandbox cho extension code không thể tránh.
7. Giới hạn quyền, audit và ứng phó khi input gây ra side effect.
8. Đo tỷ lệ sink được bảo vệ, lỗi validation, bypass và thời gian khắc phục.

## 2. Data flow: từ nguồn input đến execution sink

Một giá trị không an toàn không nhất thiết gây lỗi ngay tại nơi nhận. Rủi ro xuất hiện khi nó được dùng trong **một ngữ cảnh có diễn giải**.

### Các nguồn input phổ biến trong IDP

- Form fields: service name, description, repo URL, runtime version, command options.
- Query/path/header của API và webhook payload.
- Template parameters, scaffold choices và post-create fields.
- YAML/JSON manifest trong GitOps.
- Catalog metadata được đồng bộ từ repository hoặc plugin.
- Environment variables, build arguments và workflow inputs.
- CLI flags, config files và generated command options.
- Values từ external integrations, ticketing hoặc cloud inventory.
- Metadata do service owner, team admin hoặc plugin maintainer khai báo.
- Output từ một tool khác được truyền vào bước tiếp theo.

### Execution sinks thường gặp

| Sink | Ngữ cảnh diễn giải | Rủi ro điển hình |
| --- | --- | --- |
| Shell/process creation | Command interpreter và argument parser | Command injection |
| SQL/query builder | SQL grammar | SQL injection |
| Template engine | Template syntax, helper execution | Server-side template injection |
| Expression evaluator | Runtime expression/language | Arbitrary expression/code execution |
| Dynamic module loader | Package/import path | Load module không được phép |
| CI workflow generator | YAML/expressions/commands | Pipeline injection, token abuse |
| IaC engine/provider | HCL/DSL/provider execution | Provisioning tùy ý |
| Filesystem/archive | Path, symlink, file metadata | Path traversal, overwrite |
| URL/network client | Scheme, host, DNS, redirects | SSRF, data exfiltration |
| HTML/DOM | Markup/script context | XSS, credential theft |
| Deserializer | Object graph/type metadata | Unsafe object construction |
| Logging/terminal | Control characters/format strings | Log injection, misleading audit |

### Sơ đồ taint flow

~~~mermaid
flowchart LR
    User["Portal / API / CLI / Git / Webhook"] --> Input["User-controlled input"]
    Input --> Parse["Parse + schema validation"]
    Parse --> Domain["Canonical domain object"]
    Domain --> Auth["Authorization + policy"]
    Auth --> SafeAPI["Typed capability API"]
    SafeAPI --> Broker["Broker / adapter"]
    Broker --> Resource["Provider API / resource"]
    Input --> Taint["Taint tracking / code review"]
    Taint --> Sink{"Execution sink?"}
    Sink --> Shell["Shell / eval / dynamic loader"]
    Sink --> Template["Template / expression"]
    Sink --> URL["URL / network"]
    Sink --> File["Path / archive"]
    Sink --> Query["SQL / query"]
    SafeAPI --> Audit["Decision + operation audit"]
~~~

Sơ đồ nhấn mạnh rằng schema validation không tự loại bỏ mọi rủi ro. Cần **authorization, typed APIs và sink-specific safeguards**. Nếu giá trị vẫn đi vào interpreter, phải xử lý theo semantics của interpreter đó.

## 3. Phân biệt validation, canonicalization, encoding và authorization

Bốn khái niệm thường bị gộp vào một hàm `sanitize()` chung. Chúng giải quyết những câu hỏi khác nhau.

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Validation** | Giá trị có nằm trong miền được chấp nhận không? | Runtime thuộc enum; storage từ 1 đến 500 GiB |
| **Canonicalization** | Các cách biểu diễn tương đương được chuẩn hóa ra sao? | Chuẩn hóa service slug hoặc Unicode theo quy tắc |
| **Contextual encoding** | Làm sao biểu diễn dữ liệu để nó không bị hiểu thành cú pháp trong context đích? | HTML text escaping, URL component encoding |
| **Parameterization** | Làm sao tách dữ liệu khỏi ngôn ngữ truy vấn/lệnh? | SQL prepared statements, process args |
| **Authorization** | Actor này có được làm hành động trên resource này không? | Team chỉ tạo resource thuộc service mình sở hữu |
| **Policy evaluation** | Hành động có đáp ứng guardrail/risk profile không? | Không cho public ingress trên production |

Không có một thao tác `sanitize` nào thay thế được tất cả.

### Ví dụ

- Service name hợp lệ về cú pháp vẫn có thể thuộc team khác: cần authorization.
- Một chuỗi được HTML-escape có thể vẫn là URL nguy hiểm: cần URL policy.
- Một URL có schema hợp lệ vẫn có thể trỏ vào metadata endpoint: cần SSRF/network controls.
- Một command argument được quote vẫn có thể chọn executable không được phép: cần allowlist và quyền runner.
- JSON parse thành công không có nghĩa object graph/deserialization an toàn: cần schema và type restrictions.

**Kiểm tra input là điều kiện đầu vào, không phải ranh giới duy nhất.** Sử dụng API có cấu trúc và quyền thực thi tối thiểu để giảm số trường hợp cần tự xử lý cú pháp nguy hiểm.

## 4. Mẫu nguy hiểm: ghép input vào shell command

### Anti-pattern

~~~javascript
// Ví dụ minh họa không an toàn
const command = "git clone " + userRepo + " " + workspace;
exec(command);
~~~

Nếu `userRepo` hoặc `workspace` chứa shell metacharacters hay cách biểu diễn đường dẫn bất ngờ, command có thể bị thay đổi. Việc kiểm tra bằng regex sơ sài hoặc thêm dấu quote thủ công không tạo ra hợp đồng an toàn cho mọi shell/platform.

### Ưu tiên API không qua shell

~~~javascript
// Pseudocode: gọi thư viện Git bằng tham số có cấu trúc
await gitClient.clone({
  repository: validatedRepositoryReference,
  destination: allocatedWorkspace
});
~~~

API thư viện loại bỏ lớp shell parsing. Tuy vậy vẫn cần xác minh repository URL, quyền truy cập, destination path và network policy.

### Nếu bắt buộc gọi executable

- Dùng process API nhận **executable và argv riêng biệt**, không dựng một command string.
- Executable phải là đường dẫn cố định/allowlist do platform quản lý.
- Mỗi argument có schema và giới hạn riêng.
- Không dùng `shell: true` hoặc tương đương với input không tin cậy.
- Working directory là workspace tạm đã cấp.
- Environment chỉ chứa biến tối thiểu; loại bỏ inherited secrets.
- Timeout, process count, CPU/memory và output size có giới hạn.
- Runner có identity/network/filesystem scope riêng.
- Không truyền quyền provisioning cho process xử lý input người dùng.
- Audit command category và operation ID; không log secret/argument nhạy cảm.

### Process API vẫn cần policy

Không dùng shell ngăn command chaining, nhưng user vẫn có thể truyền một argument khiến chương trình mục tiêu làm việc nguy hiểm, ví dụ flag chọn file tùy ý, plugin path hoặc URL remote. Vì vậy cần **allowlist executable, allowlist flags, validate semantic và authorization trên target**.

## 5. Đừng nhận command string khi thực ra cần một capability

Form yêu cầu developer nhập:

~~~json
{
  "postCreateCommand": "terraform apply -auto-approve"
}
~~~

Thực tế, nhu cầu là "tạo database staging theo profile nhỏ". IDP có thể cung cấp:

~~~json
{
  "capability": "managed-database",
  "environment": "staging",
  "profile": "small",
  "backup": true
}
~~~

Cả hai payload đều là dữ liệu, nhưng payload thứ hai mô tả **ý định có thể validate, authorize, plan và audit**. Backend chọn implementation Terraform/provider API đã được platform quản lý.

### Capability API nên có

- Tên capability và version schema.
- Các field có type, enum, bounds và default rõ.
- Target/service/environment được resolve từ identity/catalog.
- Những action/resource được phép.
- Policy/quota/approval requirements.
- Plan/diff trước side effect khi cần.
- Operation ID, idempotency và lifecycle.
- Reason codes và remediation cho lỗi.
- Không có field bí mật tùy ý để truyền lệnh.

**Nếu một form có field "command", "script", "expression" hoặc "raw config", hãy hỏi xem nó có thể thay bằng capability cụ thể hay không.**

## 6. Input schema: đóng miền dữ liệu trước khi xử lý

Một form tự phục vụ nên định nghĩa schema có thể kiểm tra ở client và backend. **Backend là nguồn quyết định**; client validation chủ yếu giúp UX.

### Ví dụ schema minh họa

~~~yaml
service:
  name:
    type: string
    minLength: 3
    maxLength: 40
    pattern: "^[a-z][a-z0-9-]*$"
  runtime:
    type: enum
    values: [node-lts, python-supported, java-supported]
  replicas:
    type: integer
    minimum: 1
    maximum: 12
  database:
    type: object
    properties:
      enabled:
        type: boolean
        default: false
      profile:
        type: enum
        values: [small, medium]
  postCreate:
    type: enum
    values: [none, register-service, create-repository]
~~~

Đây là schema giả định. Cú pháp thực tế phụ thuộc JSON Schema, OpenAPI, CUE hoặc hệ thống form engine.

### Nguyên tắc schema

- **Allowlist** giá trị có nghĩa thay vì denylist chuỗi nguy hiểm.
- Reject field không biết nếu schema không cho phép extension.
- Kiểm tra type nghiêm ngặt; không tự ép `"true"` thành boolean hoặc 1 thành integer.
- Có bounds cho length, size, count, recursion và array items.
- Enum không được map sang executable path do user chọn.
- Default phải an toàn và minh bạch.
- Phân biệt field required, optional, nullable và omitted.
- Validate nested object và cross-field invariants.
- Version schema và hỗ trợ migration có kiểm soát.
- Validate lại ở backend/worker, không chỉ lúc form submit.

### Cross-field invariants

Ví dụ `environment=production` có thể yêu cầu `replicas>=2`, backup profile cụ thể và approval. Đây là **policy/domain rule**, không chỉ JSON schema. Cần đánh giá sau khi resolve actor, service owner và target thật.

## 7. Canonicalization: tránh nhiều cách biểu diễn một giá trị

Một chuỗi có thể được biểu diễn bằng Unicode normalization khác nhau, percent-encoding, case hoặc path separators. Nếu validation và authorization dùng representation khác nhau, có thể xảy ra bypass.

### Ví dụ service slug

- Chấp nhận chữ thường ASCII, số và dấu gạch nối theo contract.
- Normalize trước khi kiểm tra uniqueness và ownership mapping.
- Reject control characters, separators và ký tự ngoài miền.
- Không tự transliterate ký tự một cách không ổn định.
- Lưu canonical value; giữ display name riêng nếu cần Unicode.
- Không để `orders-api`, `orders%2Dapi` và một biến thể Unicode được map khác nhau giữa gateway và backend.

### Quy tắc

1. Parse theo một encoding đã định.
2. Canonicalize theo quy tắc domain rõ ràng.
3. Validate canonical representation.
4. Authorize trên canonical resource identity.
5. Lưu và dùng cùng canonical identity ở downstream.
6. Khi URL/path có encoding nhiều lớp, tránh decode lặp không kiểm soát.
7. Ghi lại raw input chỉ khi thực sự cần điều tra và được phép; tránh log payload nhạy cảm.

Canonicalization không phải "xóa ký tự lạ cho tới khi hợp lệ". **Reject input mơ hồ** thường an toàn hơn tự sửa rồi thực thi một giá trị khác điều user định gửi.

## 8. Contextual encoding: một giá trị, nhiều ngữ cảnh khác nhau

Một chuỗi không có tính chất "safe" chung. Nó chỉ được biểu diễn an toàn trong **một context cụ thể**.

| Context | Biện pháp | Điều không nên làm |
| --- | --- | --- |
| HTML text | HTML text escaping | Chèn raw HTML |
| HTML attribute | Attribute encoding + quote đúng | Dùng text escaping rồi bỏ quote |
| JavaScript | Tránh inline script; serialize data an toàn | Ghép string vào code |
| URL component | Encode component, validate scheme/host riêng | Encode toàn URL rồi coi an toàn |
| SQL value | Prepared statement/parameter binding | Quote chuỗi thủ công |
| Shell/process | API không shell, argv riêng | Ghép command string |
| YAML/JSON | Serializer theo schema | Nối chuỗi để sinh document |
| Template data | Engine autoescape/context-aware, tắt quyền thực thi | Dùng raw/unescaped interpolation |
| Filesystem path | Resolve/containment check và API file an toàn | Chỉ xóa `../` |
| Log | Structured logging, encode control chars | In raw input như format string |

**HTML escaping không ngăn shell injection.** SQL parameterization không bảo vệ URL. Một giá trị đã encode cho HTML không thể tái sử dụng an toàn trong JavaScript hoặc shell.

### Serializer tốt hơn string concatenation

~~~javascript
// Ưu tiên serializer có schema thay vì ghép chuỗi JSON/YAML
const payload = JSON.stringify(validatedDomainObject);
await apiClient.createService(JSON.parse(payload));
~~~

Ví dụ chỉ minh họa. Serialize/parse không thay validation và authorization; nó chỉ đảm bảo cấu trúc dữ liệu được mã hóa đúng định dạng.

## 9. Template rendering: dữ liệu không được trở thành cú pháp

IDP thường dùng template engine để sinh repo, YAML, workflow và config. Một trường mô tả do developer nhập có thể bị engine diễn giải nếu template cho phép expressions hoặc raw interpolation.

### Rủi ro

- **Server-side template injection (SSTI):** input được parse như template expression.
- Helper/function có side effect được gọi từ input.
- Include/import template path do người dùng kiểm soát.
- Escape bị tắt để chèn HTML/JavaScript.
- Recursive rendering khiến output lại được parse lần hai.
- Template context chứa object có method nhạy cảm.
- Error messages làm lộ file path, secret hoặc template internals.

### Nguyên tắc bảo vệ

1. Template source chỉ đến từ bundle/template version đã xác minh.
2. User input là **data binding**, không bao giờ được parse lại như template source.
3. Tắt arbitrary function/helper execution; expose helper allowlist thuần và không có side effect.
4. Không cho input chọn include path, loader hoặc template file tùy ý.
5. Autoescape output theo context; với YAML/JSON dùng serializer khi có thể.
6. Tách render sandbox khỏi runner có quyền tạo resource.
7. Giới hạn render recursion, CPU, memory, output size và time.
8. Không cung cấp secret hoặc privileged service objects vào template context.
9. Quét/test generated output sau render.
10. Kiểm tra output path, file count và permissions trước khi ghi.

### Ví dụ nguy hiểm

~~~text
description = userInput
renderTemplate("service.yaml", context)
  -> template engine treats userInput as template source
~~~

### Cách đúng

~~~text
templateSource = verifiedTemplateBundle["service.yaml"]
validatedData = validateFormInput(request)
render(templateSource, dataBindings=validatedData)
~~~

Dòng code là pseudocode. **Không gọi `render(userInput)` hoặc compile template từ input** khi chức năng chỉ cần điền dữ liệu vào template được duyệt.

## 10. Tránh expression evaluator và eval trên biểu mẫu

Một số IDP cho phép người dùng nhập điều kiện như `replicas * 2`, filter hoặc rule. Nếu đưa thẳng vào evaluator hỗ trợ function, property access, reflection hay imports, biểu thức có thể làm nhiều hơn tính toán.

### Thay thế theo nhu cầu

| Nhu cầu | Thay vì | Nên dùng |
| --- | --- | --- |
| Chọn profile | Expression trả về tên module | Enum/lookup catalog |
| Điều kiện hiển thị form | Eval JavaScript | Rule schema hạn chế |
| Tính số replica | Arbitrary code | Arithmetic parser với grammar nhỏ |
| Filter catalog | Eval predicate | Query DSL có operator allowlist |
| Mapping field | Script do user viết | Mapping schema/transform đã định nghĩa |
| Workflow branching | Script tùy ý | State machine và condition types |
| Policy | Dynamic code trong request | Policy-as-code được review, version hóa và chạy trong engine riêng |

### Nếu cần expression language

- Grammar nhỏ, không có eval, import, reflection, filesystem hoặc network.
- Allowlist operator và function thuần.
- Giới hạn độ sâu AST, số node, thời gian và kích thước input.
- Kiểm tra kiểu và miền toán học (division by zero, overflow, NaN).
- Không expose object graph chứa credentials hoặc privileged methods.
- Không cho expression trả về command/script.
- Có test cho parser, evaluator và policy semantics.
- Version grammar và tránh thay đổi nghĩa im lặng.

**Không dùng JavaScript/Python/Lua evaluator đầy đủ chỉ để cho phép một điều kiện hiển thị form.** Chọn công cụ có đúng khả năng tối thiểu.

## 11. SQL và query builder: parameterize dữ liệu, allowlist cấu trúc

IDP có thể lưu service catalog, operation history và resource inventory. Query lấy service theo owner, environment hoặc search text cần tách **giá trị** khỏi **cấu trúc query**.

### Anti-pattern

~~~javascript
// Ví dụ minh họa không an toàn
const sql = "SELECT * FROM services WHERE name = '" + input + "'";
db.query(sql);
~~~

### Dùng parameter binding

~~~javascript
// Ví dụ pseudocode
db.query(
  "SELECT id, name, owner FROM services WHERE name = ?",
  [validatedServiceName]
);
~~~

Placeholder syntax phụ thuộc driver. Với các phần SQL không thể parameterize như column name, sort direction hoặc table name, dùng **allowlist mapping**:

~~~javascript
const sortColumns = {
  name: "name",
  created: "created_at",
  owner: "owner_id"
};
const orderBy = sortColumns[request.sort] ?? "name";
~~~

### Cần nhớ

- Parameterization không tự authorize row/tenant.
- Query builder phải thực sự bind parameters, không fallback string interpolation.
- Dynamic identifiers phải allowlist, không chỉ regex.
- Search filters cần bounds và query cost limits.
- Catalog API phải lọc tenant/owner ở backend.
- Không đưa raw SQL vào biểu mẫu tự phục vụ trừ trường hợp quản trị đặc biệt, được cách ly và review.

## 12. CI workflow và generated YAML: input không được thành command

Template có thể sinh workflow CI, pipeline YAML, Helm values hoặc manifest. Một trường branch name, tag, script path hay variable nếu được nối vào `run` có thể tạo pipeline injection.

### Ví dụ nguy hiểm

~~~yaml
steps:
  - name: Deploy
    run: deploy-tool --service USER_CONTROLLED_VALUE
~~~

Cú pháp này minh họa một rủi ro: giá trị được nội suy vào script shell. Việc quoting đúng trong YAML chưa chắc bảo vệ shell parser.

### Thiết kế tốt hơn

- Không đưa user-controlled values vào inline shell source.
- Truyền dữ liệu qua environment/argv riêng, sau đó validate domain.
- Ưu tiên action/task nhận typed inputs thay vì shell string.
- Action references và runner images được pin theo policy.
- PR jobs chạy untrusted code không có write/deploy secrets.
- Tách build, release signing và deploy/provisioning identities.
- Dùng reusable workflows do platform quản lý.
- Required checks và permission policy được enforce ngoài PR file.
- Scan generated workflow và kiểm tra effective permissions.
- Thử payload có newline, quotes, expression syntax và shell metacharacters.

### Không tin YAML chỉ vì parser chấp nhận

Một YAML hợp lệ vẫn có thể định nghĩa `run` command quá quyền, mount host path hoặc cấp service account cluster-wide. Cần **semantic policy checks** trên resource và permission model, không chỉ schema validation.

## 13. IaC và provider configuration: không cho người dùng gửi DSL tùy ý vào privileged apply

Form có thể cung cấp profile database hoặc network. Nếu thay vào đó cho nhập nguyên đoạn Terraform/HCL và apply với identity admin, platform đã biến self-service thành arbitrary infrastructure execution.

### Phân chia chức năng

- Developer chọn **capability/profile** được hỗ trợ.
- IDP tạo IaC từ module đã pin, được review.
- Input values được validate theo schema và policy.
- Plan được tạo trong runner cô lập với quyền cần thiết, không mặc định apply.
- Plan/diff được kiểm tra resource scope, cost, IAM và network.
- Approval gắn với exact plan.
- Apply chạy qua privileged executor riêng với grant ngắn hạn.
- Provider state, lock, outputs và audit được bảo vệ.
- Extension IaC tùy chỉnh phải qua quy trình riêng và risk tier cao hơn.

### Tránh những field nguy hiểm

- `providerConfig` raw.
- `execCommand` tùy ý.
- `provisionerScript` hoặc local-exec string.
- Arbitrary module source URL/ref.
- Backend state path do client chọn.
- Cloud role ARN tự khai.
- Resource target wildcard.
- `skipPolicy` hoặc `disableApproval`.

Nếu sản phẩm cần khả năng mở rộng, hãy cung cấp **module registry có review, version pinning, contract và admission**. Đừng thêm một field raw DSL vào form rồi gọi đó là self-service.

## 14. Dynamic module/package loading: input không được chọn code path

Một tham số `runtimePlugin` hoặc `providerName` có thể đi vào dynamic import, class loader, Python import hoặc package resolver. Nếu không kiểm soát, người dùng có thể yêu cầu nạp module bất kỳ trong context có quyền.

### Kiểm soát

- Map logical capability IDs tới module đã cài/được duyệt.
- Không nhận filesystem path, URL hoặc package name tùy ý để import.
- Pin package version/digest và verify provenance.
- Tắt runtime install/download nếu không có use case đã review.
- Nếu có plugin registry, resolve từ registry canonical và enforce tenant/permission.
- Kiểm tra compatibility API/version trước activation.
- Tách plugin runtime khỏi host process khi mức tin cậy khác nhau.
- Ghi module digest được nạp vào execution audit.
- Reverify module khi cache restore hoặc runtime update.
- Có allowlist/denylist publisher, revocation và rollback policy.

### Không chỉ kiểm tra tên module

Tên `safe-plugin` có thể trỏ sang artifact khác nếu registry/tag mapping thay đổi. Hãy ràng buộc **component ID → version → digest → publisher/evidence → runtime grant**.

## 15. File path, archive và workspace: chống traversal và overwrite

Biểu mẫu có thể nhận tên repository, file path, config destination hoặc tên archive. Nếu nối input vào filesystem path, user có thể thoát khỏi workspace.

### Rủi ro thường gặp

- `../` hoặc encoded traversal.
- Absolute paths, drive letters, UNC paths trên Windows.
- Symlink/hardlink trỏ ra ngoài workspace.
- Case-insensitive collisions hoặc Unicode normalization.
- Archive chứa nhiều file lớn, nested archive hoặc path dài.
- File overwrite config, workflow hoặc script của platform.
- Race giữa kiểm tra path và lúc open file (TOCTOU).
- Path separator khác nhau giữa Windows/Linux runner.

### Biện pháp

1. Dùng workspace do platform tạo, không cho user chọn root tùy ý.
2. Dùng API path-safe và canonicalize theo filesystem đích.
3. Resolve final destination rồi xác minh nằm trong workspace được phép.
4. Chặn symlink escape, device files và path tuyệt đối.
5. Dùng exclusive create/no-follow semantics nếu có.
6. Không tin tên file trong archive; kiểm tra từng entry trước extract.
7. Giới hạn compressed/uncompressed size, file count và recursion.
8. Chặn overwrite các file control plane/runner config.
9. Tách user-generated output khỏi platform control files.
10. Dùng atomic write và kiểm tra ownership/permissions.

**Không chỉ xóa chuỗi `../`**. Encoding, separator và symlink có thể tạo đường vòng. Dùng thư viện/primitive an toàn cho hệ điều hành và kiểm thử trên môi trường thực.

## 16. URL input và SSRF: không để platform gọi địa chỉ tùy ý bằng quyền của nó

Form có thể cho nhập Git URL, webhook endpoint, package registry, docs URL hoặc external integration. Nếu backend fetch URL, nó có thể truy cập địa chỉ nội bộ mà browser của developer không truy cập được.

### Các bề mặt rủi ro

- Cloud metadata service.
- Loopback, private IP, link-local, internal DNS và control plane endpoints.
- Redirect tới host không được phép.
- DNS rebinding hoặc nhiều A/AAAA records.
- Scheme ngoài HTTP/HTTPS như `file:`, `ftp:` hoặc scheme khác tùy client.
- Userinfo trong URL, encoded host hoặc parser disagreement.
- Proxy environment variables và alternate routing.
- URL dùng cho webhook callback sau khi DNS/target thay đổi.

### Biện pháp

- Nếu có thể, nhận **provider/repository ID** thay URL tự do.
- Allowlist scheme, hostname, port và tenant binding.
- Resolve DNS và kiểm tra tất cả địa chỉ đích; kiểm soát redirect từng hop.
- Chặn loopback/private/link-local/metadata theo network policy.
- Dùng egress proxy/broker để cưỡng chế policy.
- Timeout, response size, redirect count và rate limits.
- Không forward Authorization/Cookie headers qua redirect hoặc host khác.
- Tách fetch worker khỏi control plane secrets.
- Revalidate destination ngay trước request và trong webhook lifecycle.
- Audit destination category và decision; không log query token.

**URL hợp lệ về cú pháp không có nghĩa destination được phép.** Network boundary phải bảo vệ kể cả khi parser hoặc validation có lỗi.

## 17. Deserialization và object binding: parse dữ liệu, đừng khởi tạo object tùy ý

API thường nhận JSON/YAML. Parsing thành map/string/number đơn giản khác với deserialization trực tiếp vào object graph có constructor, type metadata, hooks hoặc polymorphic classes.

### Rủi ro

- YAML tags hoặc object constructors có thể gọi code trong một số thư viện/cấu hình.
- Polymorphic deserialization cho phép chọn type không dự kiến.
- Prototype pollution trong hệ sinh thái JavaScript.
- Nested structures quá sâu gây stack/resource exhaustion.
- Duplicate keys gây parser disagreement.
- Unknown fields bị binding vào object nhạy cảm.
- Type coercion khiến authorization/policy nhận giá trị khác.
- Deserializer có thể khởi tạo class với side effects.

### Thiết kế an toàn

1. Dùng parser chế độ data-only; tắt arbitrary object tags/type resolution.
2. Parse vào primitive data structures.
3. Validate bằng schema/version đã định.
4. Reject unknown/duplicate keys nếu contract yêu cầu.
5. Giới hạn depth, collection size, string size và total payload.
6. Map sang domain object do backend tạo; không bind request thẳng vào ORM/entity.
7. Không expose internal fields như `isAdmin`, `ownerId`, `approved`, `policyBypass`.
8. Kiểm tra cross-field invariants và authorization sau mapping.
9. Kiểm thử parser/library version và security advisories.
10. Tránh log raw payload có secret hoặc PII.

### Mass assignment

Nếu API bind trực tiếp JSON vào model service, client có thể gửi thêm `ownerTeam`, `productionRole` hoặc `status=APPROVED`. Hãy dùng request DTO có allowlist fields và để backend tự xác định owner/status/approval.

## 18. Browser-side XSS và server-side execution không giống nhau nhưng cùng nguồn gốc

Một trường description hoặc log output có thể chứa HTML/JavaScript. Khi portal hiển thị raw HTML, mã có thể chạy trong browser với session của người dùng. Đây là **client-side code execution** có thể dẫn tới thao tác IDP bằng quyền người đang đăng nhập.

### Kiểm soát frontend

- Render text theo default escaping; tránh raw HTML.
- Nếu cần rich text, dùng sanitizer đã được duy trì với allowlist tags/attributes/protocols.
- CSP nghiêm ngặt, tránh inline script/unsafe-eval khi khả thi.
- Không đưa token vào DOM/local storage nếu có lựa chọn an toàn hơn.
- Dùng iframe/origin isolation cho nội dung plugin không tin cậy.
- Validate `postMessage` origin, source và message schema.
- Không dùng `innerHTML` với catalog/user-controlled fields.
- Kiểm soát link schemes và `target` behavior.
- Escape log/terminal output để tránh control sequence injection.
- Coi plugin frontend là executable code và áp quy trình supply-chain tương ứng.

### Ví dụ

Một plugin đọc service description từ catalog và render HTML trực tiếp có thể biến metadata thành script. Dù backend không chạy shell, browser session vẫn có thể bị lợi dụng để gọi API. **Catalog data cũng có thể là untrusted input**, đặc biệt nếu được sync từ repo hoặc connector bên ngoài.

## 19. Logging, error messages và terminal output cũng là sink

Input độc hại có thể làm giả audit record, che giấu dòng log hoặc tác động terminal.

### Những ví dụ

- Newline trong service name tạo log entry giả.
- ANSI escape sequences thay đổi màu/ẩn nội dung terminal.
- Control characters làm parser log downstream hiểu sai.
- Format-string placeholder làm logger diễn giải dữ liệu.
- Error response chứa stack trace, path, environment hoặc secret.
- Một chuỗi rất dài làm log/alert pipeline cạn tài nguyên.

### Quy tắc

- Structured logging với field typed.
- Encode/sanitize control characters theo output format.
- Giới hạn độ dài và số lần log.
- Không dùng user input làm format string.
- Redact secret/token và sensitive query params.
- Error cho developer dùng stable code/reason; chi tiết nội bộ có access control.
- Audit record có actor, operation ID, target và decision.
- Bảo vệ log integrity và retention.
- Không cho input tùy ý quyết định severity/category của security event.

## 20. Authorization luôn nằm sau validation và trước side effect

Một giá trị `serviceRef` hợp lệ về cú pháp vẫn có thể thuộc team khác. Một resource ID tồn tại vẫn không có nghĩa actor được phép thao tác.

### Kiểm tra theo quan hệ

- Actor/user/workload identity.
- Component/capability đang gọi.
- Action (create/read/update/delete/execute).
- Resource/service/team/tenant.
- Environment và data classification.
- Approval/plan/operation context.
- Time/expiry và policy version.

### Ví dụ

Developer gửi:

~~~json
{
  "serviceRef": "team-finance/payments-api",
  "capability": "database.create",
  "environment": "production"
}
~~~

JSON hợp lệ không chứng minh actor có quyền với service hoặc production. Backend phải resolve ownership từ catalog authoritative, xác minh identity và policy, sau đó mới tạo plan/operation. **Không tin owner/team/environment do client tự khai** nếu chúng có thể được suy ra từ canonical resource.

### Chống confused deputy

Nếu broker có quyền cloud rộng, nó không được dùng quyền đó cho mọi `serviceRef` người dùng gửi. Cần ràng buộc caller → service → target → action, cấp grant theo scope và enforce trong adapter/provider.

## 21. Safe defaults và deny-by-default cho field có thể thay đổi hành vi

Một số field nên không tồn tại trong form thông thường; field khác phải có default an toàn.

| Field | Default/behavior khuyến nghị |
| --- | --- |
| `postCreateCommand` | Không cung cấp trong golden path tiêu chuẩn |
| `customScript` | Không hỗ trợ; nếu có extension, quy trình sandbox riêng |
| `runtime` | Enum các runtime được platform duy trì |
| `region` | Enum/lookup theo entitlement và data residency |
| `publicIngress` | Disabled; enable qua capability/policy riêng |
| `serviceAccount` | Backend chọn identity theo profile, không cho client chọn arbitrary role |
| `repositoryUrl` | Provider/repo reference được xác minh, host allowlist |
| `moduleSource` | Registry/source pin theo digest, không dùng URL tùy ý |
| `templateRef` | Catalog ID/version đã publish |
| `resourceSize` | Profile/enum và quota bounds |
| `environment` | Resolve từ operation/target context, không cho escalation |
| `approvalRequired` | Policy backend quyết định; client không thể tắt |
| `ownerTeam` | Lấy từ identity/catalog authorization, không tin field tự khai |

Deny-by-default không có nghĩa form phải từ chối mọi tùy chỉnh. Nó có nghĩa **mỗi khả năng mở rộng phải có contract, owner, quyền và cách thực thi rõ**.

## 22. Tạo typed capability API thay cho "generic executor"

Một IDP thường muốn tái sử dụng runner cho nhiều loại tác vụ. Một endpoint tổng quát như `execute(command, env, cwd)` tạo ra **quyền thực thi gần như không giới hạn**.

### So sánh

| Generic executor | Typed capability API |
| --- | --- |
| Nhận command string | Nhận operation type và fields |
| Client chọn executable/path | Backend map capability tới adapter |
| Client truyền environment | Backend xây environment tối thiểu |
| Client chọn cwd | Backend cấp workspace |
| Khó phân tích side effects | Action/resource được mô hình hóa |
| Audit chỉ thấy command | Audit thấy capability, target và operation |
| Khó idempotent/reconcile | Có operation lifecycle |
| Thường cần token rộng | Adapter cấp scope hẹp |

### Ví dụ

Thay vì:

~~~json
{"command": "kubectl create namespace team-commerce"}
~~~

Nhận:

~~~json
{
  "capability": "kubernetes.namespace.create",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "profile": "service-default"
}
~~~

Backend xác thực owner, resolve namespace theo naming policy, kiểm tra quota và gọi adapter. Client không thể thay executable, context hoặc cluster target tùy ý.

## 23. Khi nào thực sự cần user-defined code?

Một số tổ chức cần plugin, custom build step, policy expression hoặc hook để hỗ trợ use case đặc biệt. Mục tiêu không phải cấm mọi code mở rộng mà là **đặt code vào ranh giới đúng**.

### Điều kiện trước khi hỗ trợ

- Use case rõ và không thể đáp ứng bằng capability hiện có.
- Component có owner/maintainer, source repository và release lifecycle.
- Artifact immutable, publisher/provenance và dependency evidence.
- Static review, policy review và behavior tests phù hợp.
- Runtime sandbox/identity/network/filesystem constraints.
- Permission manifest và effective scope được duyệt.
- Không nhận privileged secrets trực tiếp.
- Quota/timeouts và cleanup.
- Audit mọi action/resource effect.
- Disable/revoke/upgrade/rollback path.
- Version compatibility và support contract.

### Tách code execution khỏi privileged effects

User-defined code có thể chạy trong sandbox không có provisioning token, tạo ra **structured proposal**. Control plane validate proposal theo schema, authorization, policy và approval, rồi privileged adapter thực hiện các side effects được cho phép.

Nếu code cần quyền truy cập trực tiếp tài nguyên nhạy cảm, cần threat model và review riêng; đừng dùng "đã sandbox" để bỏ qua quyền và data access.

## 24. Taint tracking và code review: tìm đường từ nguồn tới sink

Một quy trình review nên đặt câu hỏi không chỉ "đã validate chưa?" mà là **giá trị này có thể đến sink nào sau bao nhiêu bước?**

### Source labels

- `USER_INPUT`: portal/API/CLI/form.
- `REPO_INPUT`: file/config do PR sửa.
- `EXTERNAL_EVENT`: webhook/vendor.
- `CATALOG_DATA`: metadata được sync.
- `SECRET`: credential/token.
- `TRUSTED_POLICY`: policy bundle do platform quản trị.
- `VERIFIED_ARTIFACT`: bytes đã pin digest và xác minh.

Labels là khái niệm review, không phải tên biến hay implementation cụ thể.

### Sink labels

- `SHELL_EXEC`
- `SQL_QUERY`
- `TEMPLATE_COMPILE`
- `EXPRESSION_EVAL`
- `DYNAMIC_IMPORT`
- `FILE_WRITE/EXTRACT`
- `HTTP_FETCH`
- `HTML_RENDER`
- `DESERIALIZE`
- `PRIVILEGED_API`
- `LOG_OUTPUT`

### Câu hỏi review

1. Source nào kiểm soát giá trị?
2. Parser/schema có reject input không hợp lệ không?
3. Có canonicalization nhất quán không?
4. Dữ liệu được dùng trong context nào?
5. Có parameterization/serializer/API thay sink không?
6. Nếu không, encoding/allowlist/sandbox nào áp dụng?
7. Ai cấp quyền cho thao tác cuối?
8. Có thể đổi target sau validation không?
9. Có TOCTOU giữa verify và execute không?
10. Negative test nào chứng minh đường nguy hiểm bị chặn?

Static analysis có thể phát hiện một số source-to-sink patterns, nhưng không hiểu hết domain authorization. Cần review architecture, tests và runtime enforcement.

## 25. Kiểm tra taint ở pipeline và generated artifacts

Một template được review hôm nay có thể được sửa để nối input vào shell tuần sau. Vì vậy, kiểm tra phải áp dụng ở **source template, generated output và runtime boundary**.

### Gợi ý pipeline

- Lint schema để phát hiện field `command`, `script`, `eval`, raw template hoặc URL tùy ý.
- Static scan tìm shell/process APIs và string concatenation.
- SAST/taint analysis theo ngôn ngữ và framework.
- Policy check generated CI/IaC manifests.
- Unit tests cho validators/canonicalizers.
- Integration tests với payload injection.
- Sandbox behavior tests cho hooks/extensions.
- Verify runner identity và secret/network isolation.
- Check runtime broker authorization.
- Regression test cho template version và API schema migration.

### Tránh false assurance

- Không có SAST finding không chứng minh không có injection.
- Regex tìm từ `exec` có thể bỏ sót wrapper hoặc library khác.
- Một test với `;` không bao phủ mọi shell/platform.
- Schema pass không thay ownership check.
- Một sandbox run không bao phủ delayed/conditional behavior.
- Scan template source không thay scan generated workflow.

Dùng kết quả scan như **evidence có scope**, kết hợp với thiết kế sink elimination và negative tests.

## 26. Fuzzing và property-based testing cho form/API

Các validator, parser và canonicalizer thường có edge cases: Unicode, nested objects, duplicate keys, numeric overflow, path separators, encoding nhiều lớp.

### Những nhóm input nên thử

- Empty, null, omitted và wrong types.
- Boundary lengths, huge arrays, nested depth.
- Unicode normalization, combining characters, confusables.
- Quotes, newline, NUL, control characters.
- Shell metacharacters, spaces, wildcard, leading dash.
- URL schemes, userinfo, encoded hosts, redirects, IPv4/IPv6 forms.
- Path separators, absolute paths, drive letters, symlinks.
- Duplicate JSON/YAML keys, unknown fields, type tags.
- Large compressed files, nested archives và decompression bombs.
- Expression depth, arithmetic overflow và pathological regex.
- Webhook replay, duplicate event IDs và malformed signatures.

### Properties hữu ích

- Input không hợp lệ luôn bị reject, không tự biến thành lệnh.
- Canonicalization là deterministic và idempotent theo contract.
- Resource authorization không thay đổi khi input có representation khác tương đương.
- Serializer round-trip giữ nguyên domain meaning.
- Không payload nào có thể ghi ra ngoài workspace được cấp.
- URL policy không cho request đi tới forbidden address qua redirect.
- Same idempotency key/payload không tạo side effect trùng.
- Rejected request không phát hành privileged grant.

Fuzzing cần chạy trong môi trường test, có giới hạn tài nguyên và không dùng credentials/targets production.

## 27. Template injection và output encoding trong các loại file

IDP có thể sinh nhiều định dạng; mỗi định dạng có quy tắc parser riêng.

| Output | Rủi ro khi nối chuỗi | Cách ưu tiên |
| --- | --- | --- |
| YAML | Newline/indent/tag/type interpretation | YAML serializer và schema |
| JSON | Quote/escape, duplicate fields | JSON serializer và DTO |
| Shell script | Metacharacters/expansion | Không sinh command từ input; argv/API |
| CI workflow | Expression/command injection | Reusable workflow + typed inputs |
| Terraform/HCL | Expression/provider behavior | Module registry + typed variables + plan policy |
| HTML | Script/attribute injection | Autoescape/sanitizer/CSP |
| SQL | Query grammar injection | Prepared statements |
| Dockerfile | Instruction injection | Base template cố định, allowlisted build args |
| Kubernetes YAML | Privilege/resource injection | Typed manifests + admission policy |
| .env | Newline/key injection/secret exposure | Secret binding và serializer/format rules |

### Generated output phải được parse lại

Sau khi render, parse output bằng parser chuẩn và validate semantic policy. Với CI workflow, kiểm tra job permissions và command contexts; với Kubernetes, kiểm tra securityContext, hostPath, serviceAccount và RBAC; với Terraform plan, kiểm tra resource/actions. **Syntactic validity không phải security approval.**

## 28. Regex và parser: tránh tự viết validator cho ngôn ngữ phức tạp

Regex có thể phù hợp cho service slug hoặc một token format đơn giản, nhưng không nên tự dùng regex để xác minh shell command, URL, SQL, YAML hay biểu thức phức tạp.

### Nguyên tắc chọn công cụ

- Dùng parser/serializer chuẩn cho ngôn ngữ.
- Dùng schema validator có type semantics rõ.
- Dùng URL parser phù hợp runtime, sau đó policy trên resolved destination.
- Dùng SQL driver parameter binding.
- Dùng process API thay shell parser.
- Dùng expression grammar nhỏ có AST và evaluator hạn chế.
- Dùng path API của filesystem, không chỉ string prefix.
- Dùng policy engine cho domain/resource authorization.
- Giới hạn CPU/time để tránh ReDoS hoặc parser exhaustion.

### Một lỗi path-prefix phổ biến

Nếu workspace là `/work/app`, kiểm tra chuỗi `path.startsWith("/work/app")` có thể chấp nhận `/work/application-secret`. Phải so sánh **path segments/canonical resolved path**, không chỉ prefix text. Trên Windows còn cần drive, UNC và case rules.

## 29. Regex denial of service và giới hạn tài nguyên input

Một pattern regex không tốt có thể mất rất lâu trên chuỗi đầu vào được thiết kế đặc biệt. Form/API công khai cho nhiều team có thể bị lạm dụng vô tình hoặc cố ý.

### Bảo vệ

- Ưu tiên regex tuyến tính hoặc engine có giới hạn.
- Tránh nested quantifiers/backtracking nguy hiểm.
- Giới hạn input length trước regex.
- Timeout/CPU budget nếu engine hỗ trợ.
- Không cho user nhập regex tùy ý vào backend privileged path nếu không có sandbox.
- Rate limit theo actor/tenant.
- Giới hạn payload, collection count, recursion và response size.
- Theo dõi p95/p99 validation time và rejected payload size.
- Có fallback/error code rõ khi validation quá hạn.

Một regex validator service slug nên rất đơn giản, ví dụ allowlist ký tự ASCII và giới hạn độ dài. Không cần biến một field tên service thành một ngôn ngữ pattern tùy ý.

## 30. Webhook và external events: không để payload thành lệnh

Integration có thể nhận event như `repository.created` hoặc `pull_request.approved` rồi kích hoạt provisioning/deployment. Payload được ký vẫn là **dữ liệu bên ngoài**.

### Quy trình xử lý

1. Verify signature/authentication theo provider contract.
2. Kiểm tra timestamp/event ID và chống replay.
3. Parse data-only và validate schema/version.
4. Resolve tenant/repository/service từ installation identity đã xác minh.
5. Kiểm tra actor/event có quyền tạo operation đó không.
6. Map event sang capability nội bộ allowlisted.
7. Tạo operation ID/idempotency record.
8. Đưa vào queue; không chạy command trong webhook handler.
9. Worker revalidate policy/approval trước side effect.
10. Audit event ref, mapping, decision và provider result.

**Không nhận field command trong webhook rồi chạy ngay.** Provider signature chứng minh event đến từ nguồn được xác thực theo cơ chế, không chứng minh event được phép yêu cầu mọi hành động của IDP.

## 31. Secrets trong input và command-line arguments

Một số công cụ nhận password/token qua command-line argument. Điều này có thể lộ trong process listing, logs, crash dump hoặc CI trace.

### Ưu tiên

- Workload identity thay credential tĩnh.
- Secret manager reference và broker.
- File descriptor/secret mount có permission hẹp nếu tool hỗ trợ.
- Mask/redact logs và error outputs.
- Không đưa secret vào template parameter hoặc generated repository.
- Không ghi secret vào plan/operation record.
- Không dùng command-line flags chứa secret nếu có lựa chọn khác.
- Xoay credential khi nghi đã lộ; xóa khỏi source không thu hồi token.
- Tách secret access khỏi build code không tin cậy.

### Nếu tool chỉ nhận CLI secret flag

Đánh giá process isolation, process visibility, runner host, audit/logging và thời gian tồn tại. Dùng runner riêng, grant ngắn hạn và dọn ngay sau operation. Ghi nhận giới hạn này trong threat model; không khẳng định secret được bảo vệ hoàn toàn chỉ vì log masking bật.

## 32. Error handling: reject an toàn và cho developer biết cách sửa

Một validation failure nên có error code ổn định, field/path và hướng sửa. Không cần lộ stack trace hoặc nội dung secret.

### Response minh họa

~~~json
{
  "error": {
    "code": "INPUT_VALUE_NOT_ALLOWED",
    "message": "Giá trị runtime không thuộc danh sách được hỗ trợ.",
    "field": "runtime",
    "allowedValues": ["node-lts", "python-supported"],
    "operationId": "op-6150",
    "retryable": false
  }
}
~~~

Ví dụ không phản ánh API thực.

### Quy tắc UX

- Nêu field/path và điều kiện hợp lệ.
- Không echo nguyên payload nguy hiểm vào HTML/log.
- Phân biệt validation, authorization, policy, provider và internal errors.
- Có request/operation ID để support tra cứu.
- Không tiết lộ resource tồn tại trong tenant khác.
- Retry chỉ khi lỗi có thể retry; input sai không khuyến khích retry vô hạn.
- Nếu lỗi ở backend, không yêu cầu developer sửa input tùy tiện.
- Không trả stack trace, filesystem path hoặc environment secrets.
- Ghi telemetry với reason code và field category, không cần raw secret.

## 33. Audit và telemetry cho input-to-execution

Để điều tra, cần biết **giá trị đến từ đâu, được chuẩn hóa thế nào, policy nào áp dụng và sink nào thực thi**. Nhưng audit không nên lưu nguyên mọi dữ liệu người dùng.

### Event fields gợi ý

- Request ID/operation ID.
- Actor identity và tenant/service context.
- Source channel: portal, API, CLI, GitOps, webhook.
- Schema/version và capability.
- Field names và validation outcome.
- Canonical target/resource identity.
- Execution sink category hoặc adapter/action ID.
- Policy version/decision/reason codes.
- Grant identity/scope reference (không lưu token).
- Runner/provisioner ID và artifact digest nếu có.
- Provider resource IDs/result.
- Timestamp, duration, retry/attempt.
- Correlation/trace ID.

### Không log

- Raw passwords, API tokens, private keys.
- Sensitive query strings/Authorization headers.
- Toàn bộ form payload nếu có dữ liệu nhạy cảm.
- Nội dung source/private repository vượt nhu cầu.
- Secret values từ Terraform outputs hoặc environment.
- Webhook signing secrets.

Structured telemetry có thể theo dõi **tỷ lệ input bị reject theo field/reason/source channel**, số lần sink bị chặn, số privileged grants, và p95 validation/execution. Đây là dữ liệu cải thiện sản phẩm, không phải lý do để lưu payload nhạy cảm lâu dài.

## 34. Quy trình remediation khi phát hiện injection path

Nếu phát hiện form/API field có thể đi tới shell/eval/privileged API:

1. Xác định source và mọi sink reachable, bao gồm downstream wrappers.
2. Xác định code path, phiên bản template/API và component owners.
3. Kiểm tra quyền của process/runner tại thời điểm thực thi.
4. Tạm tắt capability/field hoặc giới hạn sink nếu rủi ro đang hoạt động.
5. Xem logs/audit để xác định requests và resource effects bị ảnh hưởng.
6. Revoke/rotate credential có khả năng đã lộ.
7. Thay string execution bằng typed API hoặc sandbox không quyền cao.
8. Thêm schema validation, canonicalization và sink-specific safeguards.
9. Kiểm thử regression với payload và negative cases.
10. Kiểm tra template/repository đã sinh từ phiên bản lỗi.
11. Reconcile resources/permissions/side effects đã tạo.
12. Phát hành fix, theo dõi và đóng incident khi có evidence.

**Không chỉ vá một regex ở frontend.** Bảo vệ phải ở backend/sink; client có thể bị bỏ qua hoặc gọi API trực tiếp.

## 35. Kiểm thử theo từng sink: một bộ test chung không đủ

| Sink | Test quan trọng |
| --- | --- |
| Shell/process | Metacharacters, leading dash, spaces, newline, argv boundaries |
| SQL | Quotes, comments, encoding, parameter binding, row authorization |
| Template | Expression payload, include path, raw interpolation, recursion |
| Expression evaluator | Forbidden functions, object access, AST depth, timeout |
| URL/network | Scheme, private IP, redirect, DNS change, userinfo |
| Filesystem | Traversal, symlink escape, UNC/drive path, prefix confusion, race |
| YAML/JSON | Duplicate keys, unknown fields, tags, type coercion, depth |
| HTML/DOM | Script/attribute contexts, unsafe protocols, message origin |
| CI workflow | Newline/expression injection, job permissions, secret exposure |
| IaC | Dangerous resource/role, arbitrary module, local-exec/provider |
| Webhook | Invalid signature, replay, cross-tenant resource, duplicate event |
| Logging | Newline, ANSI/control chars, secret redaction, oversized input |

### Kiểm thử theo pipeline đầy đủ

- Submit payload qua portal.
- Gọi trực tiếp API cùng payload.
- Tạo manifest trong Git và để GitOps controller đọc.
- Gửi webhook test qua integration gateway.
- Chạy worker với identity thực tế của test environment.
- Xác nhận không có side effect ngoài scope.
- Xác nhận audit/reason code và error UX.
- Chạy cùng test qua upgrade/schema migration.

Mục tiêu là bảo đảm **mọi entry point đi qua cùng backend contract**, không chỉ form UI.

## 36. Những anti-pattern nên loại bỏ khỏi golden path

- Form field command được nối vào shell.
- Field script được chạy bằng provisioning token.
- eval() dùng để xử lý điều kiện/biểu thức đơn giản.
- Template source được compile từ user input.
- innerHTML hiển thị catalog description chưa sanitize.
- SQL query được nối chuỗi từ search/filter.
- URL do user nhập được backend fetch bằng network identity rộng.
- Dynamic import từ package name/path do request chọn.
- YAML/JSON request bind thẳng vào privileged domain entity.
- CI workflow ghép input vào run script.
- IaC raw DSL được apply bằng cloud admin.
- File path kiểm tra bằng prefix string.
- Archive extract không kiểm soát symlink/path.
- Webhook payload được chuyển thành shell command.
- Cache output của untrusted build được privileged runner tin.
- Client tự gửi approved=true, ownerTeam hoặc skipPolicy.
- Secret truyền trong command-line arguments hoặc generated files.
- Scanner error/validation timeout bị chuyển thành success.
- Error response echo nguyên payload độc hại.

### Thay thế tương ứng

| Anti-pattern | Golden-path primitive |
| --- | --- |
| Arbitrary command | Typed capability/action |
| User script in privileged runner | Unprivileged sandbox + validated proposal |
| Raw template expression | Schema data binding |
| SQL concatenation | Prepared query |
| Arbitrary URL fetch | Provider reference + egress broker |
| User-selected module path | Approved catalog component ID/digest |
| Raw IaC apply | Approved module + plan/policy/apply workflow |
| Free-form resource target | Canonical service/resource identity |
| Shared admin token | Workload identity + scoped grant |
| Client-supplied approval | Backend policy and reviewer record |

## 37. Ma trận nghiệm thu end-to-end

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Service name chứa shell metacharacters | Reject theo schema hoặc lưu như data literal; không chạy lệnh |
| Runtime không nằm enum | Backend reject dù client bỏ qua validation |
| Request thêm field ownerTeam | Field không được phép bị reject/ignore theo contract; owner lấy từ backend |
| Input description chứa HTML | Render thành text hoặc sanitize theo rich-text policy |
| Template input chứa expression syntax | Không được compile/execute như template |
| Template chọn include path tùy ý | Backend từ chối path ngoài bundle |
| postCreateCommand gửi qua API | Không có generic executor; reject hoặc chuyển capability review |
| SQL filter có comment/quote | Parameterized query giữ nguyên data |
| Sort column không allowlist | Reject/fallback theo contract, không nối SQL |
| URL trỏ metadata endpoint | Egress/SSRF policy chặn |
| URL redirect tới private IP | Redirect hop bị revalidate và chặn |
| Archive chứa path traversal | Safe extractor từ chối |
| Archive có symlink escape | Không ghi ra ngoài workspace |
| JSON có duplicate keys/type coercion | Parser/schema xử lý deterministic hoặc reject |
| YAML có custom object tag | Data-only parser từ chối |
| Workflow input có newline/expression | Không biến thành shell source |
| IaC request có local-exec tùy ý | Policy chặn |
| Dynamic package name không catalog | Không load/install |
| Webhook signature hợp lệ nhưng tenant sai | Authorization từ chối operation |
| Webhook replay | Không tạo side effect trùng |
| Client gửi approved=true | Backend không coi là approval |
| Developer đổi serviceRef sang team khác | Cross-tenant authorization DENY |
| Input path canonicalize khác ở Windows/Linux | Contract nhất quán; reject mơ hồ |
| Regex validator gặp pathological string | Timeout/bounds, không làm cạn tài nguyên |
| Error chứa raw token | Redaction test thất bại, release bị chặn |
| Portal validation bị bypass | Backend/sink vẫn chặn |
| Provisioner timeout | Operation state/reconciliation rõ, không blind retry |
| Runner có provisioning secret | Isolation policy/test phát hiện |
| Scanner unavailable | Không chuyển thành PASS |
| Template output sinh workflow quá quyền | Generated-output policy chặn |
| Policy schema nâng version | Migration/test, không âm thầm mở rộng quyền |
| Audit ghi input | Có field/reason/source nhưng không lộ secret |
| CLI và GitOps cùng request | Cùng backend validation/authorization semantics |

### Given–When–Then

**Given** một developer nhập command string vào biểu mẫu tạo service, **when** backend nhận request, **then** API không chuyển chuỗi đó tới generic shell executor; chỉ capability đã định nghĩa mới có thể thực thi.

**Given** một mô tả service chứa ký tự HTML/JavaScript, **when** catalog hiển thị nội dung, **then** browser render dữ liệu theo context an toàn và không thực thi script.

**Given** một webhook có chữ ký hợp lệ nhưng tham chiếu repository thuộc tenant khác, **when** event được map sang operation, **then** authorization chặn trước khi cấp grant hoặc gọi provider.

**Given** một URL được chấp nhận về cú pháp nhưng redirect tới private metadata address, **when** backend fetch, **then** SSRF policy kiểm tra từng hop và ngăn request.

**Given** một template sinh CI workflow từ user input, **when** generated output được kiểm tra, **then** policy phát hiện input đã đi vào command/expression context và chặn release nếu không có biện pháp an toàn.

**Given** một request có field owner/status không nằm trong schema, **when** backend parse/map domain object, **then** client không thể tự gán owner hoặc trạng thái approval.

**Given** một capability được gọi từ portal, CLI và GitOps, **when** cùng actor/target/payload được đánh giá, **then** backend áp dụng cùng validation, authorization và policy semantics.

## 38. Đo lường chất lượng bảo vệ input-to-execution

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| **Schema validation coverage** | % public input contracts có schema/version và backend validation | Có input path nào chưa được kiểm soát? |
| **Source-to-sink coverage** | % execution sinks có review/test/guardrail | Có đường taint chưa đánh giá? |
| **Arbitrary execution surface** | Số endpoint/field generic command/script/eval còn tồn tại | Blast radius có giảm? |
| **Rejected unsafe input rate** | Theo field/reason/source channel | UX hoặc misuse đang ở đâu? |
| **Backend bypass attempts** | Requests đi thẳng API/Git/CLI bị chặn | Frontend-only gap? |
| **Sink-block events** | Số lần shell/network/file/API guardrail từ chối | Guardrail có được thực thi? |
| **False rejection/appeal rate** | Case input hợp lệ bị reject sai | Schema có quá chặt? |
| **Validation latency** | p50/p95/p99 theo payload/validator | Kiểm tra có làm chậm self-service? |
| **SSRF/path traversal test pass rate** | Security regression tests | Các boundary có hoạt động? |
| **Privileged grant exposure** | Grants được cấp sau input validation và lifetime | Input có kéo theo quyền quá rộng? |
| **Generated artifact policy coverage** | Template output/CI/IaC được kiểm tra | Có bỏ sót code được sinh? |
| **Time to remediate injection finding** | Từ phát hiện tới fix deployed | Response có hiệu quả? |

Không tối ưu bằng cách làm tỷ lệ reject càng thấp càng tốt. Tỷ lệ cao có thể do schema sai; tỷ lệ thấp có thể do không có detection. Đánh giá theo **coverage, correctness, false positives, bypass và side-effect evidence**.

## 39. Lộ trình triển khai cho IDP

### Giai đoạn 1 — Inventory input và execution sinks

Liệt kê form/API/CLI/Git/webhook inputs, template fields, generated outputs và các điểm gọi shell/SQL/template/eval/URL/file/privileged API. Xác định owner và trust boundary.

### Giai đoạn 2 — Loại bỏ generic executor khỏi golden path

Thay command/script fields phổ biến bằng capability APIs, enum/profile, typed inputs và operation contracts. Tách build runner khỏi provisioning identity.

### Giai đoạn 3 — Schema, canonicalization và sink-specific safeguards

Chuẩn hóa input schema ở backend, validate type/bounds/cross-field invariants, dùng serializer/parameterization/argv/path/URL controls phù hợp context.

### Giai đoạn 4 — Generated-output và extension review

Quét template output, CI/IaC, dynamic imports và hooks. Với extension code cần thiết, dùng sandbox, permission manifest, scoped grants và approval.

### Giai đoạn 5 — Tăng kiểm thử và quan sát

Thêm taint analysis, fuzzing, negative tests, source-to-sink tracing, audit reason codes và metric về bypass/false rejects.

### Giai đoạn 6 — Lifecycle và incident response

Revalidate khi schema/template/policy thay đổi; revoke credentials khi nghi lộ; truy vết generated services; reconcile resource side effects và cập nhật golden path.

**Ưu tiên trước tiên:** các input có thể tới sink với quyền cao như shell trong provisioner, CI workflow có deploy token, URL fetch từ control plane và template/eval trong backend. Loại bỏ các đường này trước khi tinh chỉnh các trường ít rủi ro.

## 40. Checklist trước khi phát hành form hoặc API tự phục vụ

- [ ] Mọi input source đã được liệt kê: portal, API, CLI, GitOps, webhook, template và integration.
- [ ] Execution sinks được nhận diện và có owner.
- [ ] Không có generic shell/command executor trong golden path thông thường.
- [ ] Capability APIs nhận schema có version, type, enum, bounds và safe defaults.
- [ ] Backend validate độc lập với client.
- [ ] Unknown fields và mass assignment được xử lý rõ.
- [ ] Canonicalization thống nhất trước authorization và storage.
- [ ] Authorization kiểm tra actor/component/action/resource/environment.
- [ ] Không tin owner/team/approval/role do client tự khai.
- [ ] Shell được thay bằng API; nếu bắt buộc process thì executable cố định và argv riêng.
- [ ] Không dùng shell/eval với input không tin cậy.
- [ ] SQL dùng parameter binding; dynamic identifiers allowlist.
- [ ] Template source được verify và input chỉ là data binding.
- [ ] Không compile/evaluate template từ user input.
- [ ] Generated YAML/JSON/CI/IaC được serialize, parse lại và kiểm tra semantic policy.
- [ ] Dynamic imports/packages được resolve từ catalog và pin digest.
- [ ] Filesystem path kiểm tra containment, symlink và archive limits.
- [ ] URL fetch có scheme/host/IP/redirect/egress policy chống SSRF.
- [ ] Deserialization data-only, type restrictions, depth/size bounds.
- [ ] Frontend render contextual escaping/CSP/origin controls.
- [ ] Logs/error messages redacted, structured và không echo secrets.
- [ ] Webhooks verify signature, freshness, tenant/resource authorization và idempotency.
- [ ] Provisioner không chạy script do PR/template tạo với admin credentials.
- [ ] User-defined code (nếu có) chạy sandbox và không có privileged token.
- [ ] Secrets qua broker/reference; không nằm trong command args hoặc generated repo.
- [ ] Có source-to-sink review/taint analysis và negative tests.
- [ ] Fuzzing kiểm tra encoding, Unicode, path, URL, parser và resource limits.
- [ ] API/portal/CLI/GitOps có cùng validation và policy semantics.
- [ ] Có operation ID, audit và error reason codes.
- [ ] Có runbook cho injection, SSRF, credential exposure và resource side effects.
- [ ] Có metric về coverage, bypass, false reject, validation latency và remediation.
- [ ] Có regression tests cho template/schema version và generated outputs.

## 41. Kết luận

**Giới hạn khả năng thực thi mã tùy ý từ biểu mẫu và tham số người dùng** là một yêu cầu thiết kế cốt lõi của Internal Developer Platform. Những trường nhìn có vẻ đơn giản như service name, repository URL, runtime option hoặc post-create setting có thể đi qua template engine, shell, CI workflow, IaC, network client hay privileged API. Nếu dữ liệu được ghép vào interpreter hoặc chạy với quyền của control plane, một input nhỏ có thể tạo ra tác động lớn.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, golden paths nên biểu diễn nhu cầu developer bằng **typed capability và schema có thể kiểm tra**, để backend xác thực actor, canonical target, policy và side effect trước khi thực thi. Template sử dụng data binding, query dùng parameterization, process dùng argv/API, URL qua egress broker, file qua path-safe operations và mọi code mở rộng chạy trong sandbox có quyền giới hạn.

Khi không thể loại bỏ hoàn toàn user-defined code, nền tảng cần chứng minh đường đi từ source tới sink, giới hạn runtime identity, cô lập filesystem/network, kiểm thử negative cases và giữ audit cho mọi thao tác. **Dữ liệu người dùng phải được giữ ở vai trò dữ liệu; ý định được chuyển thành capability có cấu trúc; quyền thực thi được cấp riêng và kiểm soát tại điểm side effect.** Đó là cách IDP duy trì khả năng tự phục vụ mà không biến form, API hay template thành một cửa ngõ thực thi mã tùy ý.
