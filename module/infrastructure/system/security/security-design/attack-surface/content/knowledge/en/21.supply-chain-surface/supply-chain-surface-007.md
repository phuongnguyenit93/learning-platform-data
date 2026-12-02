# Generated code: kiểm kê và bảo vệ bề mặt tấn công của mã được sinh tự động

**Generated code** là mã nguồn hoặc artifact được tạo tự động từ một đầu vào, quy tắc, template, schema, mô hình hoặc công cụ. Nguồn sinh mã có thể là OpenAPI/Swagger, Protocol Buffers, GraphQL schema, ORM model, parser generator, compiler, transpiler, scaffolding tool, IaC generator, low-code platform hoặc công cụ AI hỗ trợ lập trình. Mã sinh ra có thể được commit vào repository, tạo trong build, tải từ package, hoặc được sinh trực tiếp trong môi trường triển khai.

Trong quản lý bề mặt tấn công supply chain, **generated code surface** gồm nguồn đầu vào, generator, template, plugin, dependency, model hoặc dịch vụ AI, cấu hình sinh mã, output, quy trình review, build runner, artifact và runtime sử dụng output. Một thay đổi ở schema hoặc template có thể sinh ra hàng trăm file; một generator bị xâm phạm có thể đưa mã độc vào nhiều repository mà không cần sửa từng file. Mã được tạo bằng AI cũng có thể chứa lỗ hổng, dependency không phù hợp hoặc hành vi không có trong yêu cầu ban đầu.

Không được xem mã sinh tự động là đáng tin chỉ vì nó được tạo bởi compiler, generator phổ biến hay AI assistant. Công cụ chỉ thực hiện logic của phiên bản, template, model và đầu vào cụ thể; đầu ra vẫn cần review và kiểm thử như mã do con người viết. Cần truy vết được ai yêu cầu sinh mã, dùng nguồn nào, generator/model phiên bản nào, cấu hình gì, output nào được chấp nhận và artifact nào đã được phát hành.

## 1. Generated code trong bề mặt tấn công supply chain

Generated code giúp giảm thao tác lặp lại, đồng bộ contract giữa các thành phần và tăng tốc phát triển. Tuy nhiên, nó bổ sung một lớp trung gian giữa ý định thiết kế và mã thực thi. Lỗi hoặc thay đổi không an toàn trong generator, template, schema hay prompt có thể được nhân rộng trên nhiều service.

Các nguồn generated code thường gặp:

- **API/client generation:** tạo server stub, client SDK, serializer và model từ OpenAPI, AsyncAPI hoặc GraphQL schema.
- **RPC/message generation:** tạo code từ Protocol Buffers, Avro, Thrift hoặc schema event.
- **ORM/database generation:** tạo entity, query, migration hoặc repository từ database schema/model.
- **Parser/compiler/transpiler:** tạo parser, lexer, bytecode hoặc mã đích từ ngôn ngữ nguồn.
- **Scaffolding/template:** tạo project, controller, route, authentication boilerplate, workflow và cấu trúc thư mục.
- **Infrastructure generation:** tạo Terraform, Kubernetes manifest, Helm chart, policy hoặc cloud template.
- **Low-code/no-code export:** xuất mã hoặc workflow từ mô hình được cấu hình trên nền tảng.
- **AI-assisted generation:** tạo hoặc sửa code bằng LLM, coding agent, IDE assistant hay dịch vụ tự động.

Mã sinh có thể ảnh hưởng đến authentication, authorization, serialization, input validation, database access, network routing, secret handling và logging. Ví dụ, một OpenAPI generator có thể tạo endpoint stub nhưng không tự triển khai object-level authorization; ORM generator có thể tạo query thuận tiện nhưng không bảo đảm tenant filter; AI có thể đề xuất package giả hoặc API không tồn tại.

### 1.1. Phân biệt generator, input và output

| Thành phần | Ví dụ | Rủi ro cần kiểm soát |
|---|---|---|
| Source specification | OpenAPI, schema, model, IDL, database metadata | Input sai, thiếu ràng buộc hoặc bị sửa trái phép |
| Generator | Compiler, SDK generator, ORM tool, AI service | Tool bị xâm phạm, version drift, hành vi không xác định |
| Template/plugin | Mustache, Jinja, custom generator plugin | Template injection, code không an toàn, dependency độc hại |
| Configuration | Flag, option, mapping, prompt, context | Bật chế độ nguy hiểm hoặc mở rộng output ngoài dự kiến |
| Generated source | Client, server stub, model, manifest, script | Lỗ hổng được nhân rộng hoặc khó review |
| Build dependency | Runtime library, generator runtime, package | Dependency confusion, CVE, typosquatting |
| Consumer | Application, pipeline, infrastructure controller | Output được tin quá mức hoặc dùng sai context |
| Provenance | Tool version, input digest, output digest, actor | Không xác định được nguồn và cách tạo mã |

### 1.2. Generated code không đồng nghĩa với code đã được kiểm chứng

Generator có thể bảo đảm output tuân theo một cấu trúc hoặc schema nhất định, nhưng điều đó không tự chứng minh cấu trúc an toàn. Schema hợp lệ có thể thiếu authorization rule; output compile được vẫn có thể có SQL injection; code AI có thể vượt qua unit test nhưng xử lý sai boundary condition. Cần kiểm tra cả tính đúng đắn nghiệp vụ, security invariant và nguồn gốc.

## 2. Kiến trúc và trust boundary của quy trình sinh mã

Một quy trình tham khảo bắt đầu từ yêu cầu hoặc specification được review, chạy generator trong môi trường kiểm soát, tạo output, so sánh diff, kiểm tra bảo mật rồi đưa mã vào repository hoặc build artifact. Nếu dùng AI, prompt, context, model/tool version và quyền mà coding agent được cấp cũng là đầu vào cần ghi nhận.

```mermaid
flowchart LR
    A[Requirement / schema / model] --> B[Review and version input]
    B --> C[Generator / template / AI tool]
    C --> D[Isolated generation environment]
    D --> E[Generated source and metadata]
    E --> F[Diff and human review]
    F --> G[Tests and security checks]
    G --> H[Approved source revision]
    H --> I[Build and artifact provenance]
    I --> J[Release and runtime]
    C --> K[Tool / model / dependency inventory]
    D --> L[Logs and generation evidence]
    E --> L
```

Các trust boundary quan trọng:

- Từ yêu cầu/specification bên ngoài đến nguồn đầu vào được phê duyệt.
- Từ repository/template đến generator và plugin thực thi.
- Từ prompt/context/retrieval data đến AI model hoặc coding agent.
- Từ môi trường sinh mã đến repository hoặc artifact registry.
- Từ output chưa review đến code được merge.
- Từ generated source đến build artifact và runtime.
- Từ dịch vụ AI/generator bên thứ ba đến dữ liệu nội bộ được gửi đi.

Không để generator có quyền ghi tùy ý vào repository production, đọc toàn bộ secret hoặc deploy trực tiếp. Tách quyền đọc input, sinh output, commit, approve và phát hành. Nếu công cụ AI có quyền gọi terminal, browser hoặc chỉnh sửa nhiều file, giới hạn workspace và quyền công cụ theo nhiệm vụ.

## 3. Kiểm kê generated code surface

Inventory cần bao gồm công cụ được dùng thủ công trong IDE và generator chạy tự động trong CI/CD. Một generator có thể được nhiều team sử dụng; một file output có thể được tái sinh từ nhiều nguồn. Ghi rõ quan hệ source-to-output để khi có advisory hoặc thay đổi generator có thể xác định phạm vi ảnh hưởng.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Generation ID, project, service, repository | Quy trình sinh mã nào đang được dùng? |
| Owner | Team, code owner, approver, contact | Ai chịu trách nhiệm cho output? |
| Input | Schema/model/prompt/template path và revision | Mã được sinh từ nguồn nào? |
| Generator | Name, version, digest, source, publisher | Công cụ nào thực hiện sinh mã? |
| Plugin/template | ID, version, digest, maintainer | Thành phần mở rộng nào được nạp? |
| AI metadata | Provider/model/version, mode, prompt/context reference | Có dùng AI và dữ liệu nào được gửi? |
| Configuration | Options, flags, environment, locale | Generator được cấu hình thế nào? |
| Output | Paths, language, generated marker, digest | File nào được tạo hoặc sửa? |
| Dependency | Runtime, SDK, transitive packages | Output phụ thuộc vào thành phần nào? |
| Permission | Filesystem, network, secret, API/tool access | Generator có thể truy cập gì? |
| Review | Reviewer, policy, diff, exceptions | Output được kiểm tra ra sao? |
| Test | Unit, integration, SAST, SCA, IaC checks | Kiểm tra nào áp dụng cho output? |
| Provenance | Input/tool/output digests, build ID, actor | Có thể tái lập và truy vết không? |
| Lifecycle | Active, deprecated, upgrade, expiry | Generator/output còn được hỗ trợ không? |

### 3.1. Nguồn phát hiện

Kết hợp repository search, generated-file headers, build scripts, package manifests, lockfiles, IDE extension inventory, CI workflow, template repository, API/schema registry, AI tool policy, artifact metadata và software bill of materials. Đối chiếu generator được khai báo trong tài liệu với lệnh thực tế trong script, pipeline và developer workstation.

Không chỉ tìm thư mục tên `generated`. Output có thể được ghi trực tiếp vào `src`, `client`, `sdk`, `models`, `migrations`, `infra` hoặc package build. Cũng cần phát hiện mã sinh tạm trong build container, code được tạo lúc cài package và code được tải động khi runtime.

## 4. Bảo vệ nguồn đầu vào: schema, model và specification

Đầu vào quyết định cấu trúc và phần lớn hành vi mà generator tạo ra. Một schema có thể hợp lệ về cú pháp nhưng thiếu constraint bảo mật hoặc mô tả quyền quá rộng. Cần version hóa input, review thay đổi và xác định ai được cập nhật nguồn.

Các kiểm soát:

- Lưu specification/schema/model trong repository hoặc registry có kiểm soát truy cập.
- Bảo vệ branch, tag, version và approval cho input dùng để sinh mã production.
- Xác minh nguồn và revision của schema do đối tác hoặc hệ thống bên ngoài cung cấp.
- Định nghĩa required field, type, length, enum, range và compatibility.
- Mô tả rõ authentication, authorization, tenant boundary và data classification trong contract khi phù hợp.
- Không lấy URL schema tùy ý từ request để generator tự fetch.
- Pin schema registry version hoặc digest; không dùng alias mutable mà không ghi revision.
- Ghi nhận migration và breaking change.
- Review input diff cùng output diff; một thay đổi nhỏ có thể ảnh hưởng nhiều file.

### 4.1. OpenAPI, GraphQL và RPC schema

API specification có thể mô tả endpoint, request/response và security scheme nhưng không tự chứng minh implementation thực thi đầy đủ policy. Kiểm tra các operation nhạy cảm có security requirement phù hợp, object ownership và tenant scope được thực thi ở backend. Generated client không được xem là lớp authorization; generated server stub cần được nối với middleware/policy thực tế.

### 4.2. Database model và ORM schema

Model sinh entity có thể chứa field nhạy cảm, relationship và default. Review việc field nào được bind từ request, field nào chỉ được server quản lý, unique constraint, tenant key, index và migration. Không map toàn bộ input vào entity nhạy cảm hoặc cho generated CRUD endpoint truy cập mọi record.

### 4.3. IaC và deployment model

Model dùng để sinh Terraform/Kubernetes/cloud template có thể mở public endpoint, tạo IAM wildcard hoặc tắt encryption nếu default không an toàn. Dùng policy-as-code, secure baseline và review diff trên tài nguyên thực tế được tạo ra; không chỉ kiểm tra template có compile.

## 5. Bảo vệ generator, template và plugin

Generator là một phần của toolchain có thể thực thi code hoặc tải plugin. Nếu binary, package, template hay extension bị xâm phạm, output có thể bị cài cắm trên diện rộng.

Kiểm soát nên có:

- Lấy generator từ nguồn chính thức hoặc registry nội bộ được kiểm soát.
- Pin version và digest; xác minh chữ ký/provenance khi có.
- Lock dependency của generator và plugin.
- Review template, custom extension và post-processing script như code thực thi.
- Hạn chế quyền publish và thay đổi package/template.
- Không tải template hoặc plugin từ URL mutable trong pipeline production.
- Quét dependency, license và advisory.
- Chạy generator trong runner/container cô lập, không có quyền admin mặc định.
- Giới hạn filesystem write vào thư mục output và network egress.
- Ghi log phiên bản, digest và tham số của generator.

### 5.1. Template injection và code execution

Template engine có thể hỗ trợ expression, include hoặc helper function. Nếu template hoặc dữ liệu được đưa vào engine có thể thực thi expression, một input không tin cậy có thể gây đọc file, gọi process hoặc truy cập biến môi trường tùy engine. Dùng chế độ sandbox, tắt helper không cần thiết, không cho template tùy ý chạy shell và validate biến đầu vào. Template do bên ngoài cung cấp cần review trước khi chạy.

### 5.2. Generator plugin và post-processing

Plugin có thể sửa output sau khi generator chính chạy. Kiểm kê plugin hook, formatter, linter autofix, code transformer và script hậu xử lý. Diff cần bao gồm toàn bộ thay đổi cuối cùng, không chỉ output trực tiếp của generator. Không cho script hậu xử lý đọc secret hoặc ghi file ngoài workspace nếu không cần.

## 6. AI-assisted generated code

AI coding tool có thể sinh function, test, migration, API client, IaC, documentation hoặc sửa nhiều file. Mã đầu ra có thể trông hợp lý nhưng dùng API sai, bỏ sót kiểm tra quyền, xử lý lỗi không đầy đủ hoặc thêm dependency không tồn tại. Model có thể tạo ví dụ lỗi thời, tự bịa package/API hoặc sao chép pattern không phù hợp với phiên bản framework hiện tại.

AI-generated code cần được xử lý như đóng góp từ một nguồn bên ngoài chưa được xác minh. Các bước nên có:

- Xác định provider, model/version, IDE extension hoặc coding agent và policy sử dụng.
- Ghi nhận prompt/context ở mức phù hợp, tránh lưu secret hoặc dữ liệu cá nhân không cần thiết.
- Kiểm tra nguồn context: repository, issue, documentation, package metadata và nội dung được retrieval.
- Review mọi file được tạo/sửa, kể cả test, config, workflow và dependency manifest.
- Xác minh API, package, version và command với tài liệu/registry đáng tin.
- Kiểm tra authentication, authorization, validation, error handling và secret handling.
- Chạy test và security checks trong môi trường cô lập.
- Không cho phép output tự động merge hoặc deploy chỉ vì model đánh giá confidence cao.
- Ghi nhận người chịu trách nhiệm approve và commit cuối cùng.

### 6.1. Prompt và context là đầu vào có thể bị thao túng

Coding agent có thể đọc README, issue, code comment, test fixture, documentation hoặc file từ dependency. Nội dung trong những nguồn đó có thể chứa chỉ dẫn gây hiểu sai cho agent hoặc yêu cầu tiết lộ dữ liệu. Xem nội dung repository và tài liệu bên ngoài là dữ liệu cần phân tích, không phải policy có quyền vượt qua chỉ thị của tổ chức. Giới hạn tool permission, network, filesystem và secret access; yêu cầu người review kiểm tra lệnh shell, file bị thay đổi và nguồn dữ liệu được dùng.

### 6.2. Không gửi dữ liệu nhạy cảm tùy tiện đến dịch vụ AI

Trước khi dùng dịch vụ AI bên ngoài, xác định dữ liệu nào được gửi, retention/training policy, vùng xử lý, subprocessor và quyền truy cập. Không đưa credential, private key, dữ liệu khách hàng hoặc source code hạn chế vào prompt nếu chưa được tổ chức cho phép. Redaction hoặc synthetic fixture có thể giảm dữ liệu lộ; không coi việc xóa tên biến là ẩn danh hoàn toàn.

### 6.3. Kiểm tra dependency do AI đề xuất

Model có thể đề xuất package không tồn tại hoặc package có tên gần giống thư viện phổ biến. Trước khi thêm dependency, xác minh tên chính xác, publisher, registry, version, repository, license, lịch sử phát hành và advisory. Ưu tiên thư viện đã được tổ chức phê duyệt; không chạy lệnh cài đặt package chỉ vì câu trả lời AI đề xuất.

## 7. Quyền của môi trường sinh mã

Generator chỉ cần đọc input và ghi output vào workspace được giao. Quyền vượt quá phạm vi này làm tăng tác động nếu tool hoặc template bị xâm phạm.

Nguyên tắc:

- Dùng identity riêng cho generation job.
- Chỉ mount repository/workspace và thư mục output cần thiết.
- Không cấp production secret hoặc cloud admin credential cho generator.
- Chặn network egress mặc định; mở destination cần thiết theo allowlist.
- Không cho generator ghi vào branch protected hoặc publish artifact production trực tiếp.
- Giới hạn CPU, RAM, disk, process, timeout và output size.
- Xóa temporary file, credential cache và workspace sau job theo policy.
- Tách runner chạy template không tin cậy khỏi runner ký/phát hành artifact.
- Ghi nhận actor, request ID, tool version và quyền được cấp.

Với AI agent có terminal hoặc file-edit capability, giới hạn workspace và command allowlist khi nền tảng hỗ trợ. Mọi thay đổi cần được review bằng diff; không để agent tự mở rộng quyền hoặc tự cấp secret cho chính nó.

## 8. Output review và generated-file governance

Generated file thường được đánh dấu bằng header như “Code generated; DO NOT EDIT”. Header giúp nhận biết nhưng không phải bằng chứng provenance. Cần xác định nguồn sinh, lệnh tái tạo và cách review thay đổi.

Các thực hành nên có:

- Đánh dấu generated file và ghi generator/version hoặc nguồn spec khi phù hợp.
- Lưu lệnh sinh mã hoặc script chuẩn trong repository.
- Review output diff cùng input/template diff.
- Không bỏ qua toàn bộ generated code trong review chỉ vì nó được sinh tự động.
- Với output lớn, dùng summary/diff tooling nhưng vẫn kiểm tra thay đổi security-sensitive.
- Xác minh generated code không chứa secret, debug endpoint, insecure default hoặc quyền rộng.
- Kiểm tra file mới, file bị xóa, permission, executable bit và đường dẫn bất thường.
- Đảm bảo output được tạo lại có thể so sánh với bản đã commit.
- Tách phần generated và handwritten để giảm nguy cơ ghi đè logic do con người duy trì.

### 8.1. Không sửa trực tiếp output nếu sẽ bị ghi đè

Nếu generated file cần thay đổi, ưu tiên sửa source schema, template, generator option hoặc upstream generator rồi tái sinh. Nếu phải giữ custom patch, ghi rõ patch, owner và cách áp dụng tự động; kiểm tra patch còn đúng sau mỗi lần nâng generator. Tránh sửa trực tiếp output nhưng không cập nhật nguồn, vì lần sinh mã tiếp theo có thể làm mất kiểm soát bảo mật.

### 8.2. Kiểm tra khác biệt giữa các lần sinh

Chạy generator hai lần với cùng input/toolchain trong điều kiện xác định để phát hiện output không ổn định. Nếu output thay đổi do timestamp, random ID hoặc môi trường, xác định field nào được phép biến thiên và chuẩn hóa phần còn lại. Diff bất ngờ cần được review trước khi merge.

## 9. Lỗ hổng thường gặp trong generated code

Mã sinh có thể lặp lại lỗi trong template hoặc schema trên nhiều endpoint/service. Một lỗ hổng ở generator có phạm vi ảnh hưởng rộng hơn lỗi trong một file thủ công.

| Nhóm lỗi | Biểu hiện trong output | Cách kiểm soát |
|---|---|---|
| Missing authorization | Route/stub không kiểm tra role, tenant hoặc ownership | Backend policy, object-level authorization và negative tests |
| Insecure deserialization | Parser tin type/class từ input | Safe parser, allowlist type và schema validation |
| Injection | Query/command/path được ghép từ input | Parameterized query, API có cấu trúc và path validation |
| Unsafe defaults | TLS verify tắt, debug bật, CORS rộng | Secure baseline và policy check |
| Secret exposure | Token/password trong generated config/sample | Secret scanning và secret reference |
| Over-permission | IAM/RBAC wildcard hoặc quyền admin | Least privilege và IaC policy-as-code |
| Weak randomness/crypto | Dùng PRNG không phù hợp hoặc thuật toán cũ | Crypto library chuẩn và review security-sensitive code |
| Error leakage | Stack trace hoặc dữ liệu nhạy cảm trong response/log | Error handling chuẩn và redaction |
| Resource exhaustion | Không giới hạn payload/depth/recursion | Size, timeout, rate và complexity limit |
| Tenant confusion | Query thiếu tenant predicate | Tenant context server-side và database policy |
| Dependency risk | Thêm package không cần hoặc không an toàn | SCA, allowlist và lockfile |
| Unsafe file/path handling | Tên file/path do input điều khiển | Server-generated ID, normalization và containment |

## 10. Kiểm soát API/client/server code được sinh

Generated API client thường xử lý serialization, retry, authentication header và endpoint. Generated server stub thường cung cấp route/controller skeleton nhưng logic nghiệp vụ và authorization có thể để trống.

Khi review:

- Xác minh client không gửi token đến endpoint ngoài allowlist.
- Không log Authorization header, cookie hoặc request body nhạy cảm.
- Xác minh TLS certificate/hostname validation được bật.
- Kiểm tra redirect handling không chuyển credential đến host khác.
- Đặt timeout, retry, backoff và response size limit.
- Kiểm tra serializer/deserializer, enum, unknown field và polymorphic type.
- Kiểm tra server route có authentication middleware và authorization policy thực sự.
- Không dựa vào annotation/schema để thay runtime enforcement.
- Kiểm tra CORS, content type, request size và rate limit.
- Bảo đảm lỗi không trả stack trace hoặc internal topology.

### 10.1. Generated CRUD endpoint

CRUD generator có thể tạo list/get/create/update/delete nhanh nhưng dễ thiếu kiểm tra quyền theo object. Cần xác minh caller chỉ thao tác trên record được phép, field nhạy cảm không bị mass assignment, tenant predicate được áp dụng cả ở list và lookup, và delete/update có audit. Không để route được tạo tự động trở thành public chỉ vì schema có khai báo operation.

### 10.2. Generated client credential handling

Không nhúng API key cố định vào SDK generated code. Client nên nhận token từ ứng dụng gọi theo cơ chế phù hợp. Generated sample cần dùng placeholder an toàn và hướng dẫn lấy secret từ secret manager/environment an toàn; không đưa credential thật vào example hoặc test fixture.

## 11. Kiểm soát ORM, database và migration code

ORM generator có thể tạo model, query helper, repository và migration. Output cần được review vì nó tác động trực tiếp đến dữ liệu.

Các điểm kiểm tra:

- Query dùng parameter binding; không nối chuỗi input vào SQL.
- Tenant filter và ownership check được thực thi ở server/database layer.
- Field được phép cập nhật được allowlist; tránh mass assignment.
- Model không expose password hash, token hoặc internal field trong serialization.
- Migration có backup/recovery, timeout, lock và compatibility plan.
- Index/constraint bảo vệ uniqueness và integrity theo nghiệp vụ.
- Database credential của migration tách khỏi runtime account.
- Generated query không cấp quyền rộng hoặc truy vấn toàn bộ tenant ngoài ý muốn.
- Test dữ liệu biên, null, duplicate, concurrent update và rollback.

Generated migration không nên tự động chạy trên production chỉ vì generator hoàn tất thành công. Cần review plan, đánh giá tác động dữ liệu và phê duyệt theo quy trình thay đổi.

## 12. Generated infrastructure và deployment manifest

Code generator có thể tạo Terraform, CloudFormation, Kubernetes manifest, Helm chart, policy hoặc pipeline YAML. Một default không an toàn có thể được nhân rộng đến nhiều environment.

Review các thuộc tính:

- Public exposure, ingress/egress và network segmentation.
- IAM role, Kubernetes RBAC, service account và workload identity.
- Encryption at rest/in transit và key reference.
- Storage bucket/container ACL, public access và retention.
- Container security context, privileged mode, hostPath và capability.
- Resource request/limit, autoscaling và quota.
- Audit/logging, monitoring và alert.
- Secret reference thay vì plaintext value.
- Image/package pinning theo digest hoặc version bất biến.
- Policy-as-code và drift giữa generated template với runtime.

Không chỉ kiểm tra file YAML có hợp lệ. Render Helm/template, tạo plan hoặc diff tài nguyên dự kiến, chạy policy check và review thay đổi thực tế trước apply. Với generated IAM policy, đánh giá action/resource/condition thay vì chấp nhận wildcard do generator đặt mặc định.

## 13. Dependency và license của generated code

Generator có thể thêm dependency runtime hoặc copy đoạn code/template vào output. Một số SDK generated kéo theo thư viện HTTP, serializer, crypto hoặc annotation package. Cần kiểm tra dependency trực tiếp và bắc cầu, nguồn package và license.

Kiểm soát:

- Ghi dependency do generator thêm vào manifest/lockfile.
- Kiểm tra package name, publisher, version, registry và repository.
- Quét SCA và theo dõi CVE/advisory sau khi merge.
- Dùng lockfile và nguồn registry được phê duyệt.
- Đánh giá package không còn maintain hoặc có release bất thường.
- Kiểm tra license của template, snippet, model output và generated runtime library.
- Lưu SBOM của artifact cuối cùng, bao gồm dependency được sinh/đóng gói.
- Có quy trình nâng cấp và loại bỏ dependency không còn dùng.

AI-generated snippet có thể tương tự mã hoặc template có license cụ thể. Không giả định output AI luôn không có nghĩa vụ license; áp dụng chính sách rà soát nguồn, license và attribution của tổ chức. Với sản phẩm phân phối, xác định ai chịu trách nhiệm pháp lý và kỹ thuật cho mã được chấp nhận.

## 14. Reproducibility, provenance và attestation

Provenance ghi nhận nguồn và quá trình tạo output. Với generated code, bằng chứng hữu ích gồm input revision/digest, generator/tool version/digest, template/plugin revision, options, environment, actor, output digest và thời điểm. Với AI, có thể cần thêm provider/model/version, prompt/context reference hoặc generation session ID theo chính sách privacy.

Một generation record nên trả lời:

- Ai yêu cầu tạo mã và repository/project nào được dùng?
- Input schema/model/template revision nào được đọc?
- Generator và dependency version nào được chạy?
- Tool có network hoặc secret access không?
- Output file nào được tạo, sửa hoặc xóa?
- Output digest và diff so với bản trước là gì?
- Ai review/approve và test nào đã chạy?
- Artifact cuối cùng chứa output nào?

### 14.1. Deterministic generation

Deterministic generation tạo cùng output khi input, toolchain và config giống nhau trong điều kiện xác định. Điều này hỗ trợ review và phát hiện thay đổi ngoài dự kiến. Nếu generator không deterministic, ghi lại nguyên nhân và metadata cần thiết; không giả định có thể tái lập chỉ vì đã lưu command.

### 14.2. Ký và xác minh generation artifact

Có thể ký manifest hoặc attestation chứa digest của input/tool/output. Chữ ký chỉ có ý nghĩa khi signing identity được bảo vệ và verifier kiểm tra đúng trust policy. Không để generator tự dùng signing key production có thể export; dùng signing service/KMS với policy riêng sau bước review.

## 15. Testing và security gates cho generated code

Generated code cần được kiểm tra như code thông thường và có thêm kiểm tra tính nhất quán giữa input với output. Không nên chỉ chạy generator rồi merge toàn bộ kết quả.

Một pipeline kiểm tra có thể gồm:

1. Validate schema/specification và compatibility.
2. Xác minh generator, template và dependency version.
3. Sinh mã trong runner cô lập với quyền tối thiểu.
4. Kiểm tra generated diff, file path và thay đổi manifest/permission.
5. Chạy formatter, compiler, type checker và unit test.
6. Chạy integration/contract test giữa client và server.
7. Chạy SAST, SCA, secret scanning và IaC/container scanning theo loại output.
8. Kiểm tra authorization, tenant isolation, input validation và error handling.
9. Kiểm tra license/provenance và tạo SBOM/attestation.
10. Review thủ công các thay đổi security-sensitive.
11. Gắn kết quả với commit/output digest và yêu cầu approval nếu policy cần.

### 15.1. Test template và generator

Test output mẫu là chưa đủ nếu generator có nhiều option. Cần test template/generator với fixture bình thường, boundary, field thiếu, ký tự đặc biệt, schema version cũ/mới và cấu hình security-sensitive. Kiểm tra output không chứa code path nguy hiểm khi option không được bật.

### 15.2. Golden test và snapshot diff

Golden test lưu output kỳ vọng cho input cố định. Khi nâng generator, diff giúp phát hiện thay đổi hành vi. Snapshot test cần được cập nhật có review; không tự động chấp nhận snapshot mới chỉ để làm test xanh. Tập trung vào thay đổi authentication, serialization, query, permission, network và secret handling.

### 15.3. Property-based và fuzz testing

Với parser, serializer, schema validator hoặc generated protocol code, property-based/fuzz test có thể tìm input gây crash, parse differential hoặc resource exhaustion. Chạy trong môi trường có giới hạn CPU/RAM/time và dùng corpus phù hợp; không đưa fuzz job có quyền rộng vào production deployment runner.

## 16. Review và quản lý exception

Review generated code cần có người hiểu domain và security impact. Người review không nhất thiết đọc từng dòng output giống nhau, nhưng phải kiểm tra thay đổi thực tế, generator behavior, security invariant và các vùng nhạy cảm.

Review cần xác nhận:

- Input và generator revision đúng nguồn được phê duyệt.
- Output không có file lạ, secret, debug endpoint hoặc dependency ngoài ý muốn.
- Authentication/authorization và tenant boundary được thực thi.
- Serialization, query, path và command xử lý input an toàn.
- TLS, timeout, retry, rate limit và resource bounds hợp lý.
- IaC/manifest không mở quyền hoặc public exposure ngoài yêu cầu.
- Test và scan áp dụng cho đúng output digest.
- Generated marker và regeneration command chính xác.
- Custom patch có owner và cách tái áp dụng sau upgrade.

Nếu không thể review toàn bộ output do kích thước, dùng diff summary, rule-based check và sample review có chiến lược, nhưng các file security-sensitive phải được xác minh đầy đủ. Exception cần nêu rõ file/field, lý do, owner, rủi ro, kiểm soát bù và thời hạn; không dùng exception vĩnh viễn cho output không có owner.

## 17. Logging, monitoring và incident response

Audit cần liên kết generation request với source, tool, output, review, commit và artifact. Nếu phát hiện generator hoặc model provider bị xâm phạm, inventory phải giúp xác định output nào đã được tạo bởi phiên bản bị ảnh hưởng.

Thông tin nên ghi nhận:

- Generation ID, actor, project/repository và request reference.
- Input path/revision/digest và schema version.
- Generator/model/template/plugin version và digest.
- Configuration/options và môi trường thực thi.
- File được tạo/sửa/xóa và output digest.
- Network access, tool permission và secret reference được dùng (không ghi giá trị secret).
- Test/scan result, reviewer, approval và exception.
- Commit SHA, build ID, artifact digest và release ID.
- Thời điểm, runner identity và generation job ID.

Không ghi prompt chứa secret, token, source code hạn chế hoặc dữ liệu cá nhân vào log tập trung nếu chưa được phép. Dùng redaction và access control; log cần đủ để điều tra mà không làm tăng rủi ro dữ liệu.

Cảnh báo hữu ích:

- Generator/template/plugin version thay đổi ngoài quy trình.
- Output xuất hiện file mới hoặc sửa file nhạy cảm không nằm trong dự kiến.
- Generation job truy cập network/secret ngoài allowlist.
- AI tool tạo dependency, command hoặc API không có trong allowlist.
- Generated output có diff lớn bất thường so với input change.
- Generated code chứa secret, insecure default, wildcard permission hoặc debug endpoint.
- Package publisher, signature hoặc provenance thay đổi.
- Output được commit mà không có generation record hoặc review.
- Generator bị advisory/compromise và output cũ chưa được rà soát.

### 17.1. Xử lý khi generator bị xâm phạm

Khi có dấu hiệu generator, template, plugin hoặc model/tool bị xâm phạm, xác định khoảng thời gian và phiên bản ảnh hưởng; tìm generation record và output digest; chặn version bị ảnh hưởng; kiểm tra output đã commit và artifact đã phát hành; thu hồi token/credential mà job có thể đã truy cập; tái sinh từ toolchain đáng tin; review diff; phát hành bản sửa và theo dõi runtime. Chỉ gỡ package hoặc revert file là chưa đủ nếu secret đã bị lộ hoặc artifact đã được deploy.

## 18. Kiểm thử generated code có phạm vi

Kiểm thử phải xác định repository, generator, input, output path, branch, CI runner và artifact thuộc phạm vi. Dùng fixture hoặc branch thử nghiệm; không chạy generator không rõ nguồn trên workstation hoặc runner có secret production.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với generator, template, plugin và AI tool đang dùng.
2. Xác minh input/schema revision, owner và protection.
3. Kiểm tra generator version/digest và dependency lock.
4. Chạy generation trong môi trường cô lập, không cấp secret không cần thiết.
5. So sánh output diff và xác minh file path nằm trong workspace được phép.
6. Kiểm tra generated code marker, regeneration command và provenance metadata.
7. Chạy compiler, unit, integration, contract và golden tests.
8. Chạy SAST/SCA/secret/IaC checks phù hợp với output.
9. Kiểm tra API authorization, tenant isolation, serializer và query bằng test fixture.
10. Xác minh dependency đề xuất bởi AI tồn tại ở registry tin cậy và có license phù hợp.
11. Kiểm tra output có endpoint, permission, debug setting hoặc secret ngoài dự kiến không.
12. Xác minh review/approval gắn với đúng commit và output digest.
13. Tái sinh lần hai để kiểm tra reproducibility hoặc ghi nhận nguồn biến thiên.
14. Kiểm tra generation record và audit có thể truy vết đến artifact đã phát hành.

Không đưa secret thật hoặc dữ liệu khách hàng vào prompt/test fixture. Không chạy code sinh từ nguồn không tin cậy với quyền admin, production network hoặc deployment credential. Mọi kiểm tra fuzz, parser hoặc generator phải có giới hạn tài nguyên và target được phê duyệt.

## 19. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Schema/specification bị sửa | Review/branch protection yếu | Sinh endpoint hoặc field sai → thiếu kiểm soát dữ liệu |
| Generator package bị chiếm | Version không pin/verify | Generator chèn mã độc vào nhiều output |
| Template/plugin độc hại | Template chạy expression hoặc script rộng | Đọc file/secret hoặc tạo code thực thi ngoài dự kiến |
| AI context bị thao túng | Agent tin nội dung repo/issue như chỉ thị | Tạo code hoặc chạy lệnh ngoài yêu cầu |
| AI đề xuất package giả | Không xác minh registry/publisher | Cài dependency độc hại hoặc typosquatted |
| Output không được review | Generated file bị miễn review | Lỗ hổng lặp lại trên nhiều service |
| Generated CRUD thiếu tenant check | Dựa vào schema mà không test authorization | Truy cập chéo tenant hoặc object trái phép |
| Build runner có secret rộng | Generator/plugin có thể đọc environment | Lộ credential và mở rộng sang hệ thống khác |
| Output được sửa thủ công | Không cập nhật template/source | Lần tái sinh ghi đè security fix |
| Không có provenance | Không biết tool/input/output nào đã tạo mã | Không khoanh vùng được khi generator bị compromise |

## 20. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Không biết generator/version tạo file | Không truy vết hoặc tái lập được output | Thêm inventory, generated marker và generation record |
| Generator/plugin không pin hoặc không xác minh nguồn | Toolchain có thể bị thay đổi âm thầm | Pin digest/version và xác minh signature/provenance |
| Input schema không được review | Lỗ hổng được sinh trên nhiều endpoint/model | Bảo vệ source, schema validation và review input/output diff |
| Template chạy code tùy ý | Template có thể đọc secret hoặc thực thi lệnh | Safe mode, sandbox, least privilege và template review |
| AI-generated code được merge tự động | Lỗ hổng/dependency giả lọt vào codebase | Human review, tests và policy gate bắt buộc |
| Prompt/context chứa secret hoặc dữ liệu hạn chế | Rò rỉ dữ liệu sang provider/log | Data policy, redaction và synthetic fixture |
| AI dependency không được xác minh | Dependency confusion/typosquatting | Xác minh package, publisher, version và registry |
| Generated API thiếu authorization | Truy cập object/tenant trái phép | Backend policy và negative authorization tests |
| Generated IaC có wildcard/public access | Mở rộng quyền hoặc exposure hạ tầng | Policy-as-code và review plan/rendered manifest |
| Generated output chứa secret/debug setting | Lộ credential hoặc thông tin nội bộ | Secret scanning, secure defaults và output review |
| Sửa trực tiếp generated file | Security fix bị mất khi regenerate | Sửa source/template hoặc quản lý patch có kiểm soát |
| Không có output digest/provenance | Không liên kết được code với toolchain | Attestation và artifact traceability |
| Không chạy scan trên output cuối | Lỗ hổng do generator không bị phát hiện | SAST/SCA/secret/IaC checks sau generation |

Ưu tiên cao với generated code có quyền truy cập dữ liệu nhạy cảm, authentication/authorization, database, infrastructure, CI/CD hoặc secret. Generator dùng chung cho nhiều ứng dụng cần ưu tiên cao vì một lỗi có thể lan rộng qua nhiều repository.

## 21. Ví dụ generation manifest và provenance

Ví dụ YAML sau mô tả quy trình sinh client SDK từ OpenAPI. Các giá trị chỉ minh họa cấu trúc inventory và không đại diện cho schema của một nền tảng cụ thể.

```yaml
generated_code:
  id: billing-client-sdk-generation
  repository: platform/billing-client
  owner_team: billing-platform
  input:
    type: openapi
    path: api/billing-v3.yaml
    revision: reviewed-commit-sha
    digest: sha256:approved-input-digest
  generator:
    name: approved-openapi-generator
    version: pinned-version
    package_digest: sha256:approved-generator-digest
    source: internal-tool-registry
    plugins:
      - name: company-sdk-template
        revision: pinned-template-revision
  execution:
    runner: isolated-ephemeral-generation-runner
    network: allowlisted
    secrets: none
    output_directory: generated/billing-client
  output:
    language: typescript
    generated_marker: required
    digest: sha256:generated-output-digest
  validation:
    schema_validation: required
    compile_and_tests: required
    sast: required
    sca: required
    secret_scan: required
    api_contract_tests: required
  review:
    input_review: required
    output_diff_review: required
    security_owner: billing-security-reviewer
  provenance:
    generation_id: generation-2026-0042
    actor: ci-workload-identity
    workflow_revision: pinned-workflow-revision
    timestamp: "2026-11-28T00:00:00Z"
  lifecycle:
    status: active
    last_reviewed: "2026-11-28"
```

Metadata chỉ là hồ sơ khai báo. Cần xác minh digest, runner identity, network policy, scan result và approval bằng log/attestation thực tế. Không lưu giá trị secret trong manifest; trường `secrets: none` chỉ có ý nghĩa nếu runner policy thực sự chặn secret injection.

## 22. Ví dụ kiểm tra output trước khi merge

Pseudocode sau minh họa các điều kiện tối thiểu trước khi chấp nhận output. Hàm cụ thể phụ thuộc repository và CI platform:

```python
def accept_generated_output(generation):
    verify_input_revision(generation.input_revision)
    verify_generator_digest(generation.generator_digest)
    verify_template_revisions(generation.template_revisions)

    changed_files = inspect_workspace_diff()
    require_paths_within_allowlist(changed_files, generation.output_paths)
    reject_unexpected_executable_files(changed_files)

    validate_schema(generation.input_path)
    run_compiler_and_contract_tests(changed_files)
    run_security_scans(changed_files)
    scan_for_secrets(changed_files)
    verify_dependency_sources_and_licenses(changed_files)

    require_human_review(
        input_revision=generation.input_revision,
        output_digest=calculate_output_digest(changed_files),
        security_sensitive_changes=detect_security_sensitive_diff(changed_files),
    )

    return create_generation_attestation(generation, changed_files)
```

Đây là cấu trúc minh họa, không phải mã dùng trực tiếp. Trong triển khai thực tế, việc xác minh revision và digest phải dùng nguồn tin cậy; test/scan cần gắn với đúng output; reviewer cần có quyền độc lập; attestation phải được ký bởi identity được bảo vệ sau khi các gate hoàn tất.

## 23. Vòng đời và quản lý thay đổi

Generated code có thể tồn tại lâu hơn generator đã tạo ra nó. Khi nâng tool, thay template, chuyển model hoặc thay schema, output có thể thay đổi đáng kể. Cần quản lý cả source-of-truth lẫn output đã phát hành.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định project, owner, loại generated code và consumer.
2. **Chọn nguồn:** xác minh schema/model/prompt/template và quyền sửa.
3. **Chọn toolchain:** pin generator, plugin, dependency và AI provider/model nếu có.
4. **Thiết kế quyền:** giới hạn filesystem, network, secret và API/tool access.
5. **Sinh mã:** chạy trong môi trường cô lập và ghi generation metadata.
6. **Review:** so sánh input/output diff, kiểm tra security invariant và permission.
7. **Kiểm thử:** compile, contract, SAST/SCA/secret/IaC và test phù hợp.
8. **Phê duyệt:** gắn approval với revision và output digest.
9. **Phát hành:** build artifact, provenance/SBOM và triển khai qua pipeline.
10. **Rà soát:** theo dõi advisory, generator version, output usage và exception.
11. **Nâng cấp/ngừng:** tái sinh, loại bỏ dependency, thu hồi tool access và lưu evidence theo retention.

Các thay đổi cần kích hoạt review gồm generator version, template/plugin, model/provider, prompt policy, schema/API version, dependency, output path, runtime permission và consumer mới. Khi generator bị advisory hoặc compromise, xác định output trong toàn bộ phạm vi, không chỉ repository vừa phát hiện.

## 24. Checklist kiểm kê generated code

- [ ] Đã liệt kê generated code từ generator truyền thống, template, compiler, IaC và AI tool.
- [ ] Mỗi output có owner, consumer, source input và generator được xác định.
- [ ] Schema/model/specification được version hóa và review.
- [ ] Generator, plugin, template và dependency được pin và xác minh nguồn.
- [ ] Generation runner được cô lập, có quyền tối thiểu và giới hạn network.
- [ ] AI provider/model/tool version và data handling policy được ghi nhận khi sử dụng.
- [ ] Prompt/context không chứa secret hoặc dữ liệu hạn chế ngoài chính sách.
- [ ] AI output và dependency đề xuất được xác minh như nguồn bên ngoài.
- [ ] Output diff được review; generated marker không được dùng làm lý do bỏ qua review.
- [ ] Không sửa trực tiếp generated file mà không cập nhật source/template hoặc patch policy.
- [ ] Authentication, authorization, tenant isolation và object-level policy được kiểm tra.
- [ ] Serializer, query, path, command, TLS và error handling được review.
- [ ] Generated IaC/manifest được render/plan và chạy policy-as-code.
- [ ] Dependency/license được kiểm tra và SBOM được tạo khi phù hợp.
- [ ] SAST/SCA/secret/IaC checks gắn với output cuối cùng.
- [ ] Input, generator, template, output và artifact có digest/provenance.
- [ ] Review/approval gắn với đúng revision và output digest.
- [ ] Có test tái sinh, golden diff hoặc ghi nhận tính không deterministic.
- [ ] Audit có generation ID, actor, runner, toolchain, output và reviewer.
- [ ] Có quy trình khoanh vùng và tái sinh khi generator/template/model bị compromise.
- [ ] Credential, cache, temporary file và runner state được cleanup theo policy.
- [ ] Exception có owner, lý do, scope, kiểm soát bù và expiry.

## Kết luận

Generated code là một phần của software supply chain vì nó đưa specification, template, generator, dependency hoặc AI tool vào đường tạo mã thực thi. Bề mặt tấn công bao gồm nguồn đầu vào, toolchain, plugin, prompt/context, quyền của môi trường sinh mã, output, review và artifact. Cần bảo vệ input, pin và xác minh generator, cô lập runner, giới hạn secret/network access, review output và kiểm thử security invariant như authentication, authorization, tenant isolation, serialization và IaC policy. Với AI-assisted generation, phải xác minh API/package và kiểm soát dữ liệu gửi đến provider; output cần người chịu trách nhiệm review và approve. Generation provenance, digest, SBOM, signature và audit giúp xác định chính xác mã được tạo từ nguồn nào và khoanh vùng khi toolchain bị xâm phạm. Khi cả input lẫn output được version hóa, kiểm tra và liên kết với artifact phát hành, tổ chức có thể hưởng lợi từ tự động hóa mà vẫn kiểm soát được nguồn gốc và rủi ro của mã sinh ra.
