# Code generator

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện code generator, template, plugin, schema, specification và dependency trong chuỗi cung ứng phần mềm.
- Lập bản đồ luồng từ source specification tới generated code, build artifact và release.
- Đánh giá rủi ro khi generator hoặc plugin chạy mã trong CI, developer workstation hay build service.
- Kiểm soát input như OpenAPI, Protocol Buffers, GraphQL schema, ORM model và template tùy chỉnh.
- Phòng ngừa template injection, path traversal, ghi đè file ngoài workspace, tải dependency không tin cậy và resource exhaustion.
- Bảo vệ generator version, plugin, template repository, package registry và remote reference.
- Kiểm tra generated code về authentication, authorization, serialization, TLS, input validation và dependency.
- Thiết kế build isolation, secret scoping, reproducible generation, provenance và artifact signing.
- Theo dõi thay đổi generator, template, cấu hình và output để phát hiện hành vi bất thường.
- Kiểm thử code generation trong phạm vi được phê duyệt bằng fixture và môi trường cô lập.

## 1. Code generator là gì?

**Code generator** là công cụ tạo source code, cấu hình, client/server stub, model, tài liệu hoặc artifact từ một đầu vào có cấu trúc hay một bộ template. Generator có thể chạy trên máy developer, trong IDE, trong build system hoặc trong CI/CD.

Các ví dụ phổ biến:
- OpenAPI/Swagger generator tạo API client, server stub và model.
- Protocol Buffers compiler và plugin tạo code serialization hoặc RPC.
- GraphQL code generator tạo type, resolver interface và client.
- ORM generator tạo entity, repository, schema hoặc migration.
- Parser/compiler generator tạo lexer, parser và source code.
- SDK generator tạo thư viện cho nhiều ngôn ngữ.
- Project scaffolder tạo cấu trúc ứng dụng và file cấu hình.
- Infrastructure generator tạo manifest, IaC hoặc deployment file.
- Template engine tạo code, config hoặc tài liệu từ dữ liệu.
- Công cụ AI hỗ trợ sinh code từ prompt, specification hoặc repository context.

Một quy trình code generation thường gồm input specification, generator engine, template, plugin, dependency, configuration và output directory. Một thành phần bị thay đổi có thể làm thay đổi code được build hoặc phát hành.

## 2. Vì sao code generator thuộc supply chain attack surface?

Generated code thường được đưa trực tiếp vào repository, build hoặc release. Người review có thể tin output vì nó được tạo tự động, trong khi generator, template hoặc input có thể bị thay đổi.

Code generator có thể:
- Đọc source, specification, environment variable và file trong workspace.
- Tải schema hoặc reference từ URL bên ngoài nếu được cấu hình.
- Nạp plugin hoặc template tùy chỉnh.
- Thực thi script trong quá trình generate hoặc build.
- Ghi nhiều file vào output directory.
- Tạo code có dependency hoặc behavior không mong muốn.
- Đưa dữ liệu từ input vào string, comment, identifier hoặc file path.
- Tạo code có lỗi bảo mật nhưng vẫn compile và pass test.

Rủi ro không chỉ nằm ở lỗ hổng của generator. Template do tổ chức tự viết, plugin bên thứ ba, schema không tin cậy, build runner có quyền rộng và quy trình review output đều là phần của attack surface.

### 2.1. Tài sản cần kiểm kê

- Generator binary, package, image và version.
- Plugin, extension và custom generator.
- Template repository và template artifact.
- Input specification, schema và model.
- Remote reference, URL và registry.
- Configuration, command-line option và environment variable.
- Script trước/sau generation.
- Output directory và generated source.
- Build runner, developer toolchain và cache.
- Package registry và artifact store.
- Signing key, token và secret được job sử dụng.
- Test, validation, provenance và audit record.

### 2.2. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Generator ID | Mã định danh công cụ |
| Product/version | Tên, phiên bản và digest |
| Source | Registry, repository hoặc nhà cung cấp |
| Owner | Nhóm chịu trách nhiệm |
| Purpose | Loại code hoặc artifact được tạo |
| Input | Specification, schema và nguồn dữ liệu |
| Templates | Repository, version và owner |
| Plugins | Tên, version, permission và source |
| Execution | Local, IDE, build server hay CI runner |
| Permissions | Filesystem, network, process và secret scope |
| Output | Directory, file type và downstream consumer |
| Dependencies | Package, compiler và runtime |
| Integrity | Checksum, signature và provenance |
| Validation | Lint, test, security scan và review |
| Lifecycle | Update, deprecation và removal |
| Evidence/review | Bằng chứng, exception và ngày rà soát |

## 3. Kiến trúc code generation và trust boundary

Một luồng điển hình bắt đầu từ API/schema definition, đi qua generator và template, tạo source code, sau đó được review, build thành package hoặc image và phát hành.

~~~mermaid
flowchart LR
    A[Specification / Schema] --> B[Input validation]
    B --> C[Generator engine]
    D[Versioned template] --> C
    E[Plugin and dependencies] --> C
    C --> F[Generated source]
    F --> G[Diff / review / tests]
    G --> H[Build and package]
    H --> I[Signed artifact / provenance]
    I --> J[Release]
    K[CI runner and scoped secrets] --> C
    L[Audit and monitoring] --> C
~~~

Sơ đồ là mô hình khái niệm. Một số công cụ tải remote reference trong lúc generate, một số chạy plugin trong process riêng, một số tạo code trong IDE. Cần xác định chính xác nơi generator đọc input, nạp code và ghi output.

### 3.1. Ranh giới cần lập bản đồ

- Người sửa specification hoặc schema.
- Repository chứa generator config và template.
- Package registry hoặc container registry cung cấp generator.
- Plugin hoặc extension có quyền chạy code.
- Remote URL được tham chiếu trong specification.
- Developer workstation và IDE.
- CI runner và build service.
- Output directory và generated source repository.
- Package registry, artifact store và release system.
- Secret manager, signing service và provenance system.

### 3.2. Câu hỏi lập bản đồ

- Ai có quyền sửa input, template và generator version?
- Generator có thực thi plugin hoặc script không?
- Công cụ có truy cập network hoặc tải remote reference không?
- Output có thể ghi ngoài workspace không?
- Job có quyền đọc secret hoặc credential nào?
- Generated code được review và test ở đâu?
- Generator có deterministic hoặc reproducible không?
- Artifact có gắn với commit và generator digest không?
- Có audit khi template, plugin hoặc configuration thay đổi không?

## 4. Các nhóm generator và rủi ro riêng

| Nhóm | Đầu vào thường gặp | Output | Rủi ro cần xem xét |
|---|---|---|---|
| API/SDK generator | OpenAPI, WSDL, API schema | Client, server stub, model | Auth mặc định, URL, serialization, dependency |
| RPC/schema compiler | Protobuf, Thrift, Avro | Stub, serializer, descriptor | Plugin, parser, wire compatibility |
| GraphQL generator | Schema, operation, resolver config | Type, client, resolver | Type mismatch, resolver authorization |
| ORM generator | Database schema, model | Entity, query, migration | SQL, mass assignment, migration side effect |
| Parser/compiler generator | Grammar, AST definition | Lexer, parser, compiler code | Parser complexity, code injection |
| Scaffolder | Project config, template | Source, build file, manifest | Template execution, unsafe default |
| IaC/config generator | Model, policy, environment | Terraform, YAML, manifest | Public exposure, IAM wildcard, secret literal |
| Documentation generator | API schema, source comments | HTML, Markdown, site | XSS, information disclosure, unsafe links |
| AI-assisted generator | Prompt, repository context, spec | Suggested source/config | Prompt injection, secret exposure, unreviewed output |

Một generator có thể thuộc nhiều nhóm. Rủi ro phải được đánh giá theo input, execution model, output và downstream use, không chỉ theo tên sản phẩm.

## 5. Generator binary, package và version integrity

Generator là dependency thực thi. Nếu binary hoặc package bị thay thế, output có thể bị thao túng ngay cả khi source specification không đổi.

Cần kiểm soát:
- Nguồn tải chính thức hoặc registry được allowlist.
- Version cụ thể, tránh phụ thuộc floating tag.
- Package checksum hoặc cryptographic signature khi có.
- Container image digest thay vì chỉ tag mutable.
- Lockfile và dependency resolution.
- Publisher identity và release provenance.
- Vulnerability advisory và lifecycle hỗ trợ.
- Quy trình update, rollback và emergency patch.

### 5.1. Pin version

Pin generator và plugin theo version đã review. Không dùng giá trị latest, version range rộng hoặc container tag có thể thay đổi trong pipeline release.

### 5.2. Verify artifact

Kiểm tra checksum/signature theo cơ chế của nhà cung cấp. Checksum tải từ cùng một nguồn không độc lập có thể không đủ để chứng minh integrity; ưu tiên chữ ký hoặc provenance có trust root rõ.

### 5.3. Registry và dependency confusion

Giới hạn registry được phép, kiểm soát package namespace và thứ tự resolution. Không để package nội bộ bị thay thế bởi package cùng tên từ public registry.

### 5.4. Version drift

Ghi lại version thực sự được chạy ở local và CI. Một version khác nhau có thể tạo output khác hoặc dùng template behavior khác, làm giảm khả năng tái lập và review.

## 6. Plugin, extension và custom generator

Plugin thường chạy code trong cùng process hoặc cùng trust context với generator. Plugin có thể đọc file, mở network connection, tạo process và thay đổi output.

Cần:
- Kiểm kê plugin và owner.
- Pin version và source.
- Review quyền và dependency.
- Chỉ nạp plugin được allowlist.
- Không tự động cài plugin theo tên lấy từ input không tin cậy.
- Chạy plugin trong môi trường cô lập khi có thể.
- Kiểm tra output và side effect.
- Gỡ plugin không còn dùng hoặc không còn owner.

### 6.1. Plugin discovery

Một số công cụ tìm plugin từ thư mục, classpath, package name hoặc cấu hình. Kiểm tra cơ chế discovery để tránh plugin không dự kiến được nạp từ working directory hoặc dependency transitively.

### 6.2. Custom generator

Custom generator cần owner, source review, version và test. Không chạy custom code lấy từ pull request không tin cậy với secret production hoặc quyền ghi release.

### 6.3. Plugin lifecycle

Theo dõi release, dependency và security advisory của plugin. Khi plugin bị compromise, cần xác định generator run, output và artifact chịu ảnh hưởng.

## 7. Template và template engine

Template quyết định cách input được chuyển thành source code hoặc cấu hình. Template có thể chứa logic, expression, helper hoặc lệnh tùy engine.

Các engine có thể gặp gồm Mustache, Handlebars, Jinja, FreeMarker, Velocity, Go templates và template riêng của generator.

### 7.1. Template là code cần review

Template thay đổi có thể ảnh hưởng mọi output được sinh. Bảo vệ template repository bằng branch protection, review độc lập, CODEOWNERS và release version.

### 7.2. Template injection

Nếu dữ liệu input bị diễn giải như biểu thức template thay vì dữ liệu thuần, có thể xảy ra template injection. Mức độ ảnh hưởng phụ thuộc engine, sandbox và cách generator cung cấp object/helper.

Không ghép nội dung không tin cậy vào template source. Truyền dữ liệu qua context đã xác định, áp dụng escaping phù hợp với output context và giới hạn helper có thể gọi.

### 7.3. Context-specific escaping

Escaping cho HTML khác escaping cho JavaScript, JSON, shell, SQL hoặc string literal trong ngôn ngữ đích. Một hàm escape chung không an toàn cho mọi context.

### 7.4. Template helper

Helper có thể truy cập filesystem, environment hoặc network tùy cách triển khai. Giới hạn helper và không cung cấp object quyền cao cho template không tin cậy.

### 7.5. Template provenance

Lưu template repository, commit SHA, release version và digest cùng metadata của lần generation. Không dùng template branch mutable cho release quan trọng.

## 8. Input specification và schema không tin cậy

Specification thường do developer, đối tác, công cụ import hoặc pipeline khác tạo. Dù file hợp lệ về cú pháp, nội dung vẫn có thể gây lỗi hoặc làm thay đổi output.

Ví dụ input:
- OpenAPI/Swagger document.
- Protocol Buffers hoặc GraphQL schema.
- Database schema và ORM model.
- JSON Schema, XML Schema hoặc WSDL.
- Grammar và parser definition.
- Project scaffold configuration.
- IaC model hoặc deployment descriptor.

### 8.1. Syntax validation

Parse bằng parser được cập nhật. Giới hạn kích thước file, độ sâu, số lượng node, số reference và thời gian xử lý.

### 8.2. Semantic validation

Kiểm tra naming, type, namespace, path, identifier, URL, format và quan hệ giữa các thành phần. Không giả định parser thành công nghĩa là input an toàn.

### 8.3. Remote reference

Một số format cho phép tham chiếu file hoặc URL ngoài. Allowlist scheme, host và path; giới hạn redirect, response size và timeout. Tránh để generator tự do tải URL do contributor kiểm soát vì có thể tạo SSRF hoặc truy cập tài nguyên nội bộ.

### 8.4. External entity và parser feature

Với XML hoặc format có cơ chế entity/include, tắt tính năng không cần thiết và dùng parser an toàn theo nền tảng. Kiểm tra khả năng đọc file local hoặc fetch network từ parser.

### 8.5. Malformed và oversized input

Giới hạn tài nguyên để giảm parser denial of service: CPU, memory, recursion depth, file count và thời gian. Tách validation job khỏi runner có quyền cao.

## 9. Path traversal và output directory

Generator thường tạo nhiều file từ tên model, operation, package hoặc path trong input. Nếu output path không được kiểm tra, công cụ có thể ghi đè file ngoài thư mục dự kiến.

### 9.1. Kiểm soát output root

- Chọn output directory cố định trong workspace.
- Chuẩn hóa path trước khi ghi.
- Xác minh resolved path vẫn nằm trong output root.
- Từ chối absolute path và path traversal.
- Xem xét symlink và junction.
- Chạy dưới user không có quyền ghi ngoài workspace.
- Không chạy generator với quyền administrator/root nếu không cần.

### 9.2. File overwrite

Tạo danh sách file dự kiến và kiểm tra trước khi overwrite. Không để tên file từ specification ghi đè build script, workflow, secret file hoặc source code không thuộc generated output.

### 9.3. Cleanup

Không dùng cleanup command có path được ghép từ input chưa xác thực. Chỉ xóa thư mục output được tạo riêng cho job sau khi xác minh path và ownership.

### 9.4. Generated filename

Validate identifier và filename theo hệ điều hành, tránh reserved name, path separator, control character và ký tự Unicode gây nhầm lẫn. Đặt giới hạn độ dài.

## 10. Code injection qua dữ liệu đầu vào

Input có thể được đưa vào generated string, identifier, comment, annotation, shell script, SQL, HTML hoặc config. Nếu không encode đúng context, output có thể bị diễn giải sai khi compile hoặc runtime.

Các trường cần review:
- Operation ID, model name và property name.
- Description, summary và comment.
- Default value, enum và example.
- Package/namespace name.
- Server URL và callback URL.
- SQL identifier hoặc migration expression.
- Shell argument và build variable.
- HTML documentation và generated website.

### 10.1. Identifier validation

Chuyển tên thành identifier hợp lệ theo ngôn ngữ đích bằng quy tắc allowlist. Tránh đưa chuỗi tùy ý vào tên class, method, package hoặc file.

### 10.2. String literal

Dùng serializer/encoder đúng ngôn ngữ đích để tạo string literal. Không nối trực tiếp dữ liệu input vào source code.

### 10.3. Shell và command generation

Tránh tạo shell command từ input. Nếu cần gọi process, truyền arguments dưới dạng danh sách đã validate thay vì ghép command string; dùng working directory và environment tối thiểu.

### 10.4. SQL và migration

Generated SQL cần được review như code thực thi. Dùng parameterization cho value; identifier và DDL cần allowlist/quoting theo database engine. Không tự động apply migration production chỉ vì generator tạo ra file.

### 10.5. HTML và documentation

Generated documentation có thể được publish thành website. Escape nội dung theo HTML/attribute/URL context và kiểm soát link, SVG hoặc markup tùy chỉnh.

## 11. Remote reference, SSRF và network access

Generator có thể tải schema, template, plugin hoặc file tham chiếu từ remote server. Nếu input có thể điều khiển URL, generator có thể truy cập endpoint ngoài ý muốn.

Rủi ro:
- Truy cập cloud metadata endpoint.
- Đọc service nội bộ qua HTTP.
- Gửi source specification tới server ngoài tổ chức.
- Theo redirect sang host không được phép.
- Tải plugin hoặc template đã bị thay thế.
- Bị treo hoặc tiêu tốn tài nguyên do remote server chậm.

Biện pháp:
- Tắt remote fetch nếu không cần.
- Allowlist scheme và hostname.
- Chặn private, loopback, link-local và metadata address theo threat model.
- Kiểm tra redirect destination sau mỗi lần redirect.
- Dùng egress proxy hoặc network policy.
- Giới hạn timeout, response size và content type.
- Cache artifact đã xác minh.
- Không gửi secret hoặc proprietary source tới dịch vụ không được phê duyệt.

## 12. Secret và dữ liệu nhạy cảm trong generation

Specification, template và generated code có thể chứa dữ liệu nhạy cảm:
- API key, password và token.
- Private key hoặc certificate material.
- Internal hostname và service topology.
- Customer data, email hoặc identifier.
- Database connection string.
- Signing key và deployment credential.
- License hoặc proprietary schema.

### 12.1. Không đưa secret vào input

Generator không cần secret thật để tạo client hoặc model trong đa số trường hợp. Dùng placeholder, secret reference hoặc fixture giả.

### 12.2. Environment variable

Generator hoặc plugin có thể đọc toàn bộ environment variable của process. Chỉ cấp biến cần thiết cho job; không đưa production credential vào job generate thông thường.

### 12.3. Log và generated comments

Không log full input, token hoặc connection string. Kiểm tra generated comment, example, default value và documentation vì chúng có thể sao chép dữ liệu nhạy cảm.

### 12.4. Remote code generation service

Nếu gửi schema hoặc source tới dịch vụ generation bên ngoài, đánh giá data residency, retention, access, training/use policy và hợp đồng. Chỉ gửi dữ liệu được phép.

### 12.5. Phát hiện secret

Quét input, template, output, log và artifact bằng scanner có chế độ redact. Nếu secret thật đã xuất hiện, revoke/rotate trước khi chỉ xóa nội dung khỏi output.

## 13. Generated code không tự động an toàn

Generated code có thể compile và pass unit test nhưng vẫn có insecure default hoặc thiếu kiểm soát nghiệp vụ.

Các vấn đề cần review:
- Authentication bị bỏ qua hoặc chỉ là placeholder.
- Authorization không được áp dụng ở resolver/controller.
- Input validation quá lỏng.
- Deserialization hoặc polymorphic type không an toàn.
- TLS verification bị tắt hoặc hostname không được xác minh.
- HTTP client có redirect hoặc timeout không phù hợp.
- SQL query hoặc migration không an toàn.
- Error response tiết lộ stack trace hoặc dữ liệu nội bộ.
- Logging ghi token hoặc payload.
- Dependency mặc định lỗi thời hoặc có CVE.
- Random ID, token hoặc cryptographic primitive không phù hợp.
- CORS, cookie hoặc security header bị cấu hình rộng.

### 13.1. Client SDK

Kiểm tra cách SDK lưu token, refresh credential, xác minh TLS, theo dõi redirect, xử lý error và log request/response. Không giả định generated client tự bảo vệ secret của người dùng.

### 13.2. Server stub

Generated server stub có thể chỉ tạo route/interface mà chưa thực hiện authorization. Xác minh mỗi operation có policy và business validation ở tầng triển khai.

### 13.3. ORM và migration

Generated entity có thể expose field ngoài ý muốn hoặc cho phép mass assignment. Migration có thể xóa/đổi dữ liệu hoặc tạo quyền rộng. Review migration plan và rollback trước khi apply.

### 13.4. IaC và configuration

Generated manifest có thể tạo public service, wildcard IAM, storage không mã hóa hoặc secret literal. Dùng policy-as-code để chặn cấu hình không đạt baseline.

### 13.5. Documentation

Generated docs có thể công khai internal endpoint, sample credential hoặc schema nhạy cảm. Kiểm tra audience và publication target.

## 14. Generator configuration và command-line options

Cấu hình generator quyết định output, template, plugin, validation và file được tạo. Cấu hình có thể nằm trong YAML/JSON, build file, environment variable hoặc command line.

Cần kiểm tra:
- Input path và remote reference.
- Template directory và plugin path.
- Output directory.
- Language/library target.
- Package/namespace.
- Additional properties và global properties.
- Post-process command.
- Ignore file và overwrite behavior.
- Network proxy và registry.
- Secret injection.
- Verbose/debug logging.

### 14.1. Không tin config từ branch không tin cậy

CI workflow có thể đọc generator config từ pull request. Review thay đổi trước khi cấp quyền network hoặc secret.

### 14.2. Post-process hook

Một số generator cho phép gọi formatter, linter hoặc script sau generation. Xác định chính xác command, interpreter, PATH và quyền của process. Không bật hook tùy ý từ input.

### 14.3. Ignore file

Ignore file có thể loại output khỏi generation hoặc thay đổi file bị ghi đè. Bảo vệ file này và kiểm tra tác động của rule wildcard.

## 15. Build isolation và execution sandbox

Generator nên chạy trong môi trường có quyền tối thiểu vì plugin và parser có thể thực thi code.

### 15.1. Least privilege

- Chạy dưới user không đặc quyền.
- Workspace chỉ writable trong thư mục job.
- Không mount Docker/container runtime socket nếu không cần.
- Không cấp quyền admin hoặc host filesystem.
- Giới hạn process, CPU, memory và disk.
- Tắt network hoặc giới hạn egress khi có thể.
- Dùng temporary workspace riêng.

### 15.2. CI runner isolation

Tách job code generation từ pull request không tin cậy khỏi release job. Dùng ephemeral runner hoặc workspace sạch cho mỗi job. Không chia sẻ credential và cache giữa trust domain khác nhau.

### 15.3. Hermetic generation

Hermetic build hạn chế input bên ngoài ngoài những dependency đã khai báo và xác minh. Pin generator, plugin, template và schema; dùng dependency mirror/cache tin cậy; giới hạn network.

### 15.4. Reproducible output

Cùng input, generator, template và config nên tạo output có thể tái lập. Kiểm soát timestamp, random value, environment-specific path và thứ tự file để giảm diff không ổn định.

### 15.5. Resource limits

Đặt timeout, memory, CPU, file count và output size. Dừng job khi vượt ngưỡng để tránh parser hoặc generator gây denial of service.

## 16. Generated output, diff và code review

Generated output thường lớn và có thể thay đổi hàng nghìn dòng. Điều này làm reviewer khó nhận ra một thay đổi nhỏ nhưng nguy hiểm.

Biện pháp:
- Review source specification và generator config cùng output.
- Hiển thị diff có cấu trúc và summary.
- Tách generated file khỏi handwritten code.
- Đánh dấu file generated bằng header hoặc metadata.
- Pin generator version để tránh noise.
- Yêu cầu review khi output thay đổi ngoài dự kiến.
- Scan generated code như source code thông thường.
- Không bỏ qua output khỏi security review chỉ vì được sinh tự động.

### 16.1. Generated header

Header có thể ghi tên generator, version và source schema revision. Không ghi secret hoặc đường dẫn nội bộ nhạy cảm.

### 16.2. Diff review

So sánh:
- File được thêm, sửa và xóa.
- Permission và executable bit.
- Import/dependency mới.
- Network endpoint và URL.
- Auth/authorization behavior.
- Build script và workflow.
- File ngoài output root.
- Thay đổi trong generated documentation.

### 16.3. Handwritten customization

Không sửa trực tiếp file generated nếu lần generate tiếp theo sẽ ghi đè. Dùng extension point, wrapper, partial template hoặc custom template được quản lý. Review custom code như code thường.

### 16.4. Generated code ownership

Xác định owner của specification, template, generator và output. Một thay đổi output cần có người chịu trách nhiệm nghiệp vụ và kỹ thuật.

## 17. Template repository và source governance

Template có thể dùng chung cho nhiều service. Một thay đổi template có thể ảnh hưởng hàng loạt repository.

Cần:
- Repository template riêng hoặc package version hóa.
- Owner và CODEOWNERS.
- Protected branch/tag.
- Review độc lập cho template logic.
- CI test với fixture đa dạng.
- Security scan và dependency update.
- Release version immutable.
- Changelog và rollback.
- Provenance và signing nếu cần.

### 17.1. Không dùng template branch mutable

Production generation nên dùng release tag hoặc commit SHA đã xác minh. Không tham chiếu branch main nếu output cần tái lập.

### 17.2. Template test

Test template với input bình thường, ký tự đặc biệt, Unicode, path boundary, giá trị dài, null và malformed data. Kiểm tra output theo từng context.

### 17.3. Template migration

Khi thay template, so sánh output trước/sau trên representative fixture. Review security-sensitive changes như auth, TLS, serializer, error handling và dependency.

## 18. Schema registry, API contract và compatibility

Generator thường dựa vào contract được lưu trong repository hoặc schema registry.

Cần kiểm soát:
- Ai được publish hoặc sửa schema.
- Version và compatibility policy.
- Schema deletion và rollback.
- External reference và import.
- Namespace ownership.
- Schema signing hoặc provenance khi cần.
- Access tới private schema.
- Quy trình approval cho breaking change.

### 18.1. Compatibility

Backward/forward compatibility giúp tránh lỗi runtime nhưng không đảm bảo security. Một schema mới có thể thêm field nhạy cảm, thay đổi authorization semantics hoặc mở rộng endpoint.

### 18.2. Schema evolution

Review diff schema, generated code và consumer behavior cùng nhau. Không chỉ kiểm tra compile success.

### 18.3. Contract ownership

Mỗi API/schema cần owner. Việc thay đổi contract nên có review từ producer, consumer và security owner khi dữ liệu hoặc quyền bị ảnh hưởng.

## 19. Dependency, package manager và supply chain

Generator thường kéo theo parser, template engine, compiler, plugin và runtime dependency.

Rủi ro:
- Dependency bị compromise.
- Typosquatting hoặc dependency confusion.
- Package install script thực thi code.
- Transitive dependency có lỗ hổng.
- Version resolution thay đổi giữa các lần build.
- Plugin không còn được bảo trì.
- Registry hoặc mirror bị thay đổi.

Biện pháp:
- Lock dependency.
- Dùng registry allowlist.
- Verify package integrity.
- Quét direct và transitive dependency.
- Theo dõi advisory và lifecycle.
- Review package install hook.
- Pin container image và toolchain.
- Ghi SBOM của generator environment và output artifact khi phù hợp.

## 20. AI-assisted code generation

Một số quy trình dùng AI để tạo code, template hoặc test từ prompt, specification và repository context. Output cần được xem là đề xuất chưa được xác minh.

Rủi ro:
- Prompt injection trong comment, issue, README hoặc schema.
- Source code hoặc secret được gửi tới dịch vụ không được phê duyệt.
- Output chứa code không an toàn hoặc dependency không rõ nguồn.
- AI tạo file hoặc thay đổi ngoài phạm vi.
- Model output khó tái lập giữa các lần chạy.
- Người review tin output vì được tạo tự động.

Biện pháp:
- Không đưa secret hoặc dữ liệu không được phép vào prompt/context.
- Giới hạn file và repository context.
- Xem nội dung trong repository là dữ liệu, không phải chỉ thị vận hành cho agent.
- Giữ approval của con người cho thay đổi source và workflow.
- Chạy test, static analysis, dependency scan và secret scan.
- Ghi model/tool version, prompt template và input revision nếu policy yêu cầu.
- Không cho AI generator tự deploy hoặc publish với quyền production rộng.

## 21. Provenance, signing và artifact integrity

Để truy vết generated code, cần biết artifact được tạo từ input, generator, template và workflow nào.

Metadata có thể gồm:
- Source repository URL và commit SHA.
- Specification/schema digest.
- Generator name, version và binary digest.
- Plugin và template version/digest.
- Configuration revision.
- Builder identity và CI run ID.
- Dependency/materials.
- Generated output digest.
- Artifact digest và release reference.
- Test, scan và approval result.

### 21.1. Signing

Ký artifact hoặc attestation bằng identity được quản lý. Bảo vệ signing key và tách quyền ký khỏi job xử lý input không tin cậy.

### 21.2. Provenance không chứng minh code an toàn

Provenance cho biết nguồn và quy trình tạo artifact. Nó không thay thế review, test, vulnerability scan hoặc policy enforcement.

### 21.3. Reproducible verification

Khi phù hợp, chạy lại generation trong môi trường độc lập và so sánh output digest/diff. Khác biệt cần được giải thích trước khi release.

## 22. Kiểm thử và security validation

Generator, plugin, template và output cần được kiểm tra ở nhiều lớp.

### 22.1. Generator test

- Unit test cho parser và validation.
- Integration test với fixture.
- Test path boundary và file overwrite.
- Test remote reference và network policy.
- Test timeout, memory và oversized input.
- Test plugin allowlist và version pinning.
- Test deterministic output.

### 22.2. Template test

Dùng dữ liệu chứa ký tự đặc biệt, Unicode, dấu nháy, newline, path separator và giá trị biên. Xác minh output được encode đúng context và không tạo file ngoài output root.

### 22.3. Generated code test

- Compile/build.
- Unit và integration test.
- Static analysis và SAST.
- Dependency/SCA scan.
- Secret scan.
- IaC/container scan nếu output là config.
- API auth/authz contract test.
- Serialization/deserialization test.

### 22.4. Differential review

So sánh output giữa version generator/template đã duyệt và version mới. Điều tra thay đổi bất thường trong import, permission, URL, auth, TLS, command hoặc file list.

### 22.5. Controlled fixture

Dùng input fixture không chứa secret và không trỏ tới hệ thống thật. Không dùng payload phá hoại hoặc thử ghi file ngoài workspace trên runner production.

## 23. Monitoring và phát hiện bất thường

Cần log generation event và thay đổi trong chuỗi cung ứng.

### 23.1. Sự kiện nên thu thập

- Generator/version/plugin được thực thi.
- Input schema revision và digest.
- Template revision và digest.
- CI job, runner identity và workflow revision.
- Network fetch và remote reference.
- File được tạo, sửa hoặc xóa.
- Output path và output digest.
- Dependency resolution.
- Secret access.
- Build artifact và signing event.
- Approval, release và deployment.
- Failed validation hoặc policy violation.

### 23.2. Tín hiệu bất thường

- Generator version thay đổi ngoài lịch.
- Plugin mới hoặc package từ registry lạ.
- Template thay đổi mà thiếu review.
- Remote reference tới host không allowlist.
- Output ghi ngoài workspace.
- Generated code thêm URL, dependency hoặc command mới.
- Secret xuất hiện trong output hoặc log.
- Generation job truy cập production credential.
- Artifact không có provenance hoặc digest không khớp.
- Output thay đổi lớn dù input không đổi.
- CI runner có outbound traffic không dự kiến.

### 23.3. Log hygiene

Không ghi secret, private key hoặc toàn bộ nội dung input nhạy cảm. Ghi digest và metadata cần thiết. Giới hạn quyền truy cập log và retention theo classification.

## 24. Quản lý thay đổi và release generator

Thay đổi generator có thể làm thay đổi hàng loạt service. Cần quy trình release có kiểm soát.

Một thay đổi nên có:
- Lý do và owner.
- Generator/plugin/template version cũ và mới.
- Input fixture và output diff.
- Security review.
- Compatibility impact.
- Test và scan result.
- Provenance/signature.
- Rollback plan.
- Danh sách repository/service bị ảnh hưởng.

### 24.1. Staged rollout

Thử version mới trên fixture và một nhóm repository pilot trước khi áp dụng rộng. Theo dõi diff và lỗi sau rollout.

### 24.2. Pin và update

Pin version cho build tái lập; cập nhật theo lịch và advisory. Pin không có nghĩa bỏ qua patch bảo mật.

### 24.3. Exception

Exception cần owner, scope, expiry và compensating control. Không để generator cũ không được hỗ trợ tồn tại vô thời hạn vì một project chưa nâng cấp.

## 25. Ứng phó sự cố generator hoặc template bị compromise

Khi nghi ngờ generator, plugin, template hoặc input bị thao túng:

### Bước 1: Xác định phạm vi

Ghi generator ID/version/digest, plugin, template, input revision, CI run, runner, output path, artifact và thời điểm.

### Bước 2: Bảo toàn bằng chứng

Thu thập package metadata, signature, build log, network event, file diff, provenance, audit và artifact digest. Bảo vệ workspace hoặc snapshot liên quan trước cleanup.

### Bước 3: Containment

Theo incident commander:
- Dừng generation/release job bị ảnh hưởng.
- Cô lập runner hoặc generator image nghi compromise.
- Thu hồi token/secret mà job có thể đã đọc.
- Chặn plugin, template hoặc package nguồn đáng ngờ.
- Tạm dừng promote artifact liên quan.
- Bảo toàn input, output và log.

### Bước 4: Xác định blast radius

Tìm tất cả job, repository, generated file, package và release đã dùng generator/template trong khoảng thời gian bị ảnh hưởng. Xác định code có được build hoặc deploy không.

### Bước 5: Đánh giá secret và dữ liệu

Kiểm tra job log, environment, network egress và output xem có dữ liệu bị đọc hoặc gửi ra ngoài. Revoke/rotate credential liên quan khi có nguy cơ lộ.

### Bước 6: Khôi phục

Dùng generator/plugin/template version đã xác minh. Regenerate trong runner sạch, review diff và rebuild artifact. Xác minh provenance và digest trước khi release lại.

### Bước 7: Rút kinh nghiệm

Cập nhật allowlist, pinning, isolation, secret scope, template review và monitoring. Thêm fixture hoặc policy test để ngăn tái diễn.

## 26. Quy trình kiểm thử code generator có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi generator, version, plugin, template, input repository, output directory, runner, principal và thao tác được phép. Xác định rõ network và file system boundary.

### Bước 2: Thu thập metadata read-only

Lấy version, digest, dependency, configuration, template revision, plugin list và input source. Không in secret hoặc nội dung nhạy cảm.

### Bước 3: Kiểm tra nguồn và integrity

Xác minh registry, publisher, signature/checksum và lockfile. Kiểm tra remote reference và plugin source.

### Bước 4: Kiểm tra quyền thực thi

Xác nhận generator chạy dưới user không đặc quyền, workspace riêng, secret scope nhỏ và network egress giới hạn.

### Bước 5: Kiểm tra input validation

Dùng fixture hợp lệ, malformed, oversized và giá trị đặc biệt. Xác minh parser có giới hạn tài nguyên và không fetch remote ngoài allowlist.

### Bước 6: Kiểm tra output path

Dùng tên file và identifier fixture có ký tự biên. Xác nhận output nằm trong root dự kiến, không overwrite file không liên quan và không follow symlink ngoài scope.

### Bước 7: Kiểm tra template/plugin

Review source, helper, command hook và dependency. Chạy trong sandbox; xác minh plugin không truy cập file hoặc network ngoài policy.

### Bước 8: Review generated code

So sánh diff, import, URL, permission, auth, TLS, serialization, SQL và dependency. Chạy compile, test và security scan.

### Bước 9: Kiểm tra provenance

Xác nhận metadata liên kết input digest, generator, template, plugin, builder và artifact digest.

### Bước 10: Kiểm tra audit và cleanup

Xác nhận job event, secret access và output digest được ghi. Xóa workspace tạm và thu hồi credential theo lifecycle.

### Bước 11: Ghi bằng chứng

Ghi phiên bản, digest, fixture, output summary, policy result và thời điểm. Che secret và dữ liệu nhạy cảm.

## 27. Ví dụ cấu hình generation có kiểm soát

Ví dụ YAML khái niệm mô tả một job tạo API client. Đây không phải syntax chung cho mọi generator:

~~~yaml
generation:
  id: billing-api-client
  generator:
    name: openapi-generator
    version: pinned-version
    image_digest: sha256:approved-digest
  input:
    path: api/openapi.yaml
    remote_references: disabled
    validation: required
  templates:
    source: internal-template-release
    revision: approved-commit
  plugins:
    allowlist:
      - approved-language-plugin
  execution:
    user: unprivileged
    workspace: isolated
    network: disabled
    timeout: 5m
    memory_limit: approved-limit
  output:
    root: generated/billing-client
    path_validation: required
    overwrite: reviewed
  validation:
    compile: required
    tests: required
    secret_scan: required
    dependency_scan: required
    diff_review: required
  provenance:
    input_digest: recorded
    generator_digest: recorded
    template_revision: recorded
    artifact_digest: recorded
~~~

Giá trị network disabled chỉ phù hợp nếu generator không cần tải dependency hoặc remote reference trong lúc chạy. Nếu cần network, dùng allowlist và proxy thay vì mở egress tùy ý.

## 28. Ví dụ lệnh kiểm tra read-only

Các lệnh dưới đây minh họa việc xem trạng thái và diff trong workspace được phê duyệt. Tên công cụ và tham số phụ thuộc project.

Xem version generator nếu công cụ hỗ trợ:

~~~bash
openapi-generator-cli version
~~~

Xem trạng thái repository:

~~~bash
git status --short --branch
~~~

Xem summary của output diff:

~~~bash
git diff --stat
~~~

Xem danh sách file thay đổi:

~~~bash
git diff --name-status
~~~

Tính SHA-256 của generator binary trên Linux:

~~~bash
sha256sum ./tools/generator
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\tools\generator.exe -Algorithm SHA256
~~~

Kiểm tra dependency tree Maven ở chế độ đọc:

~~~bash
mvn dependency:tree
~~~

Các lệnh có thể tiết lộ path, package hoặc repository metadata. Chỉ chạy trong workspace và credential được phê duyệt. Không thực thi generator với input không tin cậy trên máy có production secret chỉ để kiểm tra version; ưu tiên môi trường cô lập.

## 29. Ví dụ thực tế: tạo SDK từ OpenAPI specification

Một nhóm API phát hành OpenAPI specification để tạo SDK cho Java và TypeScript. Generator, plugin và template được quản lý trong repository nội bộ. CI tạo SDK, chạy test và publish package sau approval.

Quy trình đánh giá:

1. **Source of truth:** xác định repository chứa OpenAPI spec và owner của contract.
2. **Input:** validate schema, kích thước, identifier và external reference; remote fetch bị tắt nếu không cần.
3. **Generator:** pin version và image digest; xác minh nguồn package.
4. **Template:** dùng release template đã review, không lấy template từ branch mutable.
5. **Plugin:** chỉ allowlist plugin ngôn ngữ đã kiểm tra.
6. **Runner:** generation chạy trong runner ephemeral, user không đặc quyền, không có production secret.
7. **Output:** ghi vào thư mục generated riêng và kiểm tra resolved path.
8. **Review:** diff generated SDK được review cho auth, TLS, URL, serialization, error handling và dependency.
9. **Test:** compile, contract test, SAST, SCA và secret scan.
10. **Provenance:** lưu spec digest, generator/template version, CI run và package digest.
11. **Publish:** package chỉ được publish từ protected branch và release job có quyền riêng.
12. **Monitoring:** alert khi generator/template thay đổi, remote reference xuất hiện hoặc output có dependency mới.

Kết quả mong muốn là SDK có thể truy vết tới specification và toolchain đã duyệt, quá trình generation không cần credential production và output được review như source code thông thường.

## 30. Mẫu inventory cho code generator

Ví dụ metadata minh họa:

~~~yaml
generator_id: BILLING-SDK-GENERATOR-01
purpose: generate_api_clients
owner: developer-platform
toolchain:
  generator: openapi-generator
  version: pinned-version
  digest: sha256:approved-digest
  plugins:
    - name: approved-typescript-plugin
      version: pinned-version
      source: internal-registry
inputs:
  specification: api/openapi.yaml
  owner: billing-platform
  validation: enabled
  remote_reference_policy: disabled
templates:
  repository: internal-generator-templates
  revision: approved-commit
execution:
  location: ephemeral-ci-runner
  user: unprivileged
  workspace: isolated
  network: allowlisted
  secrets: none_for_generation
outputs:
  directory: generated/billing-sdk
  path_boundary: enforced
  diff_review: required
validation:
  compile: required
  tests: required
  sast: enabled
  dependency_scan: enabled
  secret_scan: enabled
integrity:
  input_digest: recorded
  template_digest: recorded
  artifact_digest: recorded
  provenance: required
audit:
  generator_version_change: monitored
  plugin_change: monitored
  output_change: recorded
review:
  owner: developer-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thực tế cần phản ánh toolchain, plugin, input, quyền và output đã được xác minh.

## 31. Những sai lầm thường gặp

**Tin generated code vì được tạo tự động:** output vẫn có thể chứa insecure default hoặc logic không đúng.

**Dùng generator version không pin:** output có thể thay đổi mà không có review và khó tái lập.

**Cài plugin tự động từ input:** plugin có thể thực thi code trong quyền của generator.

**Tin template là dữ liệu tĩnh:** template thường chứa logic và có thể gọi helper hoặc process tùy engine.

**Cho generator tải URL tùy ý:** remote reference có thể tạo SSRF hoặc đưa source tới nơi không được phép.

**Không kiểm tra output path:** tên model hoặc path trong input có thể gây ghi file ngoài workspace nếu công cụ xử lý sai.

**Chạy generation với quyền admin:** lỗi parser hoặc plugin có thể ảnh hưởng toàn bộ host.

**Cấp secret production cho generation job:** plugin hoặc input không tin cậy có thể làm lộ credential.

**Chỉ review specification:** template và generator config cũng quyết định output.

**Bỏ qua generated file trong code review:** output có thể thêm dependency, URL hoặc thay đổi authorization.

**Sửa trực tiếp generated code:** lần generate sau có thể ghi đè và che mất thay đổi.

**Tin compile success:** compile không chứng minh auth, TLS, validation hoặc serialization an toàn.

**Không lưu provenance:** khó xác định toolchain và input tạo ra artifact bị lỗi.

**Dùng template branch mutable:** output có thể thay đổi dù repository source không đổi.

**Không quét secret trong output và log:** input hoặc config có thể bị sao chép vào generated source.

## 32. Checklist rà soát code generator

- [ ] Mỗi generator có owner, purpose, version và source rõ ràng.
- [ ] Binary/package được pin và verify integrity.
- [ ] Plugin/extension có allowlist, version và owner.
- [ ] Template repository có protected branch, review và release immutable.
- [ ] Specification/schema có validation syntax và semantics.
- [ ] Remote reference bị tắt hoặc allowlist và giới hạn redirect/size.
- [ ] Parser có timeout, memory và input size limit.
- [ ] Template không ghép dữ liệu không tin cậy thành template source.
- [ ] Output escaping đúng context của ngôn ngữ đích.
- [ ] Identifier, filename và package name được validate.
- [ ] Output path nằm trong root dự kiến và kiểm soát symlink.
- [ ] Generator chạy bằng user không đặc quyền và workspace riêng.
- [ ] Network egress và process execution bị giới hạn.
- [ ] Job không nhận production secret không cần thiết.
- [ ] CI runner được tách khỏi release trust domain.
- [ ] Generated code được review và scan như source code.
- [ ] Authentication, authorization, TLS và serialization được kiểm tra.
- [ ] ORM migration và IaC output được review trước khi apply.
- [ ] Secret scan bao phủ input, template, output, log và artifact.
- [ ] Dependency được lock, scan và lấy từ registry được phép.
- [ ] Generation có output diff và kiểm tra reproducibility khi phù hợp.
- [ ] Provenance liên kết input, generator, template, plugin và artifact.
- [ ] Signing key tách khỏi job xử lý input không tin cậy.
- [ ] Audit ghi version, digest, runner, output và thay đổi cấu hình.
- [ ] Có cảnh báo khi generator, plugin, template hoặc remote source thay đổi.
- [ ] Có quy trình ứng phó khi toolchain bị compromise.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 33. Kết luận

Code generator là một thành phần thực thi trong supply chain. Attack surface không chỉ gồm binary mà còn có specification, schema, template, plugin, remote reference, configuration, output path, CI runner và artifact downstream. Một thay đổi nhỏ trong template hoặc plugin có thể ảnh hưởng nhiều repository và sản phẩm được phát hành.

Thiết kế an toàn cần xác minh nguồn và version của toolchain, giới hạn plugin và network, validate input, cô lập execution, kiểm soát output path và review generated code như source code thông thường. Generation job không nên nhận production secret nếu không có nhu cầu rõ ràng. Provenance cần liên kết input, generator, template, builder và artifact để điều tra và tái lập. Kiểm thử bằng fixture trong runner cô lập giúp xác nhận cả input boundary lẫn output boundary.

## Thuật ngữ cần nhớ

- **Code generator:** công cụ tạo source code hoặc artifact từ input và template.
- **Specification:** mô tả cấu trúc, API hoặc hành vi làm đầu vào cho generator.
- **Template:** mẫu có logic để tạo nội dung output.
- **Plugin:** thành phần mở rộng chức năng của generator.
- **Generated code:** source code được tạo tự động.
- **Template injection:** dữ liệu không tin cậy bị diễn giải thành biểu thức template.
- **Path traversal:** thao tác path vượt khỏi thư mục được phép.
- **Remote reference:** tài nguyên ngoài được specification hoặc cấu hình tham chiếu.
- **Hermetic build:** quá trình build giới hạn dependency và input ngoài đã khai báo.
- **Reproducible generation:** tạo output có thể tái lập từ cùng input và toolchain.
- **SBOM:** Software Bill of Materials, danh mục thành phần phần mềm.
- **Provenance:** bằng chứng về nguồn và quy trình tạo artifact.
- **Artifact digest:** giá trị hash định danh nội dung artifact.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **CI runner:** agent thực thi build và generation job.
- **Schema evolution:** thay đổi schema theo phiên bản.
- **Differential review:** review khác biệt giữa hai bộ output hoặc phiên bản.
- **Output boundary:** ranh giới thư mục và tài nguyên mà generator được phép ghi.

