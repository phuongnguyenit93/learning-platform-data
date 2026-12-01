# Kiểm thử template bằng dự án sinh thực tế và kết quả build

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao template của Internal Developer Platform (IDP) phải được kiểm thử bằng **dự án thực sự được sinh ra**, thay vì chỉ kiểm tra file mẫu hoặc template repository.
2. Thiết kế contract cho template: metadata, input parameters, defaults, constraints, generated files, ownership, dependencies, lifecycle và supported toolchain.
3. Xây dựng bộ kiểm thử generation cho nhiều tổ hợp tham số, bao gồm positive, negative, boundary, conditional files và naming collisions.
4. Tự động tạo project từ template, cài dependency, chạy lint/typecheck/test/build, khởi động dependency và xác minh artifact đầu ra.
5. Kiểm tra dự án sinh ra trong local, Dev Container, remote workspace và CI để phát hiện khác biệt môi trường.
6. Xác minh pipeline, service catalog metadata, ownership, security defaults, secret handling, deployment manifests và observability của project mới.
7. Kiểm thử nâng cấp template, migration của project đã sinh, backward compatibility và quy trình rollback.
8. Thiết kế test matrix, fixture, ephemeral environment, artifact retention, quality gates và KPI đo chất lượng template lẫn trải nghiệm developer.

## 1. Bối cảnh: template repository xanh nhưng dự án sinh ra không chạy

Platform team tạo một template service Node.js. Repository template có README, source code, Dockerfile, workflow CI và cấu hình catalog. Unit tests của template đều pass. Tuy nhiên developer chọn template trong portal, nhập tên service, team và database option, rồi sinh project mới. Project mới bị lỗi vì:

- Placeholder trong package name chưa được thay hết.
- File workflow CI tham chiếu đường dẫn không tồn tại sau khi render.
- Tên service có dấu gạch ngang nhưng tên package hoặc Kubernetes resource cần quy tắc chuyển đổi khác.
- Một file chỉ dành cho database option vẫn được sinh khi developer chọn no-database.
- Biến môi trường bắt buộc có trong README nhưng không có trong sample env hoặc CI.
- Generated project có package lock không tương ứng package.json.
- Dockerfile build được trong template repository nhưng không build được từ thư mục project đã sinh.
- Owner/team trong catalog metadata là giá trị giả định, không phải team developer đã chọn.
- Secret placeholder bị ghi vào file cấu hình như một credential dùng được.
- Template mới thêm field required khiến project được sinh từ version cũ không thể cập nhật.
- README hướng dẫn chạy test bằng lệnh khác với CI.
- CI xanh vì chỉ chạy trên template repository, không chạy trên một project được render từ template.

Điều này cho thấy **template source không phải sản phẩm cuối cùng**. Sản phẩm thực tế là project được tạo ra, với tên, cấu hình, dependencies, metadata, pipeline và hành vi build/test có thể dùng được.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP cung cấp service catalog, template, self-service API và golden path để developer tự tạo service, cấp tài nguyên và triển khai theo quy trình chuẩn. Vì vậy, template phải được kiểm thử như một factory tạo project: input hợp lệ tạo ra project hợp lệ; input không hợp lệ được giải thích rõ; project mới có thể build, test, chạy và tiếp tục được bảo trì.

> **Nguyên tắc:** kiểm thử template bằng cách render thành project mới trong môi trường cô lập, rồi xác minh chính project đó thực hiện được workflow đã cam kết.

## 2. Phân biệt template test và generated-project test

Template có nhiều lớp cần kiểm tra. Không một loại test đơn lẻ nào chứng minh toàn bộ golden path hoạt động.

| Lớp kiểm thử | Đối tượng | Câu hỏi cần trả lời |
|---|---|---|
| **Metadata validation** | Template manifest/catalog metadata | Template có đúng ID, owner, version, tags và supported lifecycle? |
| **Parameter validation** | Input schema và constraints | Input hợp lệ được chấp nhận; input sai bị từ chối rõ ràng? |
| **Rendering test** | Template engine và file tree | Placeholder, conditionals, loops và file transforms có đúng? |
| **Generated-project test** | Project vừa render | Project có đủ file, tên, cấu hình và dependencies? |
| **Build/test test** | Project được sinh | Lint, typecheck, test, package và build có pass? |
| **Runtime smoke test** | Application chạy thật | Health endpoint, config và dependency có hoạt động? |
| **Pipeline test** | CI workflow của project mới | Pipeline được phát hiện, chạy và tạo report/artifact? |
| **Platform integration test** | Portal, catalog, provisioning API | Developer có thể tạo project qua golden path? |
| **Upgrade test** | Project cũ và template version mới | Migration có an toàn, có thể review và rollback? |
| **Experience test** | Developer journey | Từ chọn template đến first successful build mất bao lâu? |

### 2.1. Kiểm tra template repository chưa đủ

Template repository có thể tự build vì nó chứa tên package cố định, file đã render thủ công, dependency đã cài sẵn, Git history và configuration không có trong project mới, environment variables có trên runner nhưng không được khai báo, CI workflow chỉ chạy trong repository template, hoặc generated file bị ignore/không được commit.

Project sinh ra có thể khác template repository đáng kể. Do đó cần có test tạo một project mới trong thư mục tạm hoặc repository sandbox và chạy workflow trên project đó.

### 2.2. Generated project là test subject

Một test subject hợp lệ cần có:
- Project directory riêng.
- File tree sau render.
- Metadata đã resolve.
- Dependency lockfile.
- Source và configuration.
- CI workflow.
- Build/test reports.
- Artifact digest hoặc runtime smoke evidence.
- Generation input và template version để truy vết.

Không sửa template test subject bằng tay để làm cho test pass. Nếu cần chỉnh sửa, thay đổi phải quay lại template hoặc generator rồi render lại.

## 3. Template như một contract có version

Template nên có contract rõ ràng tương tự API contract. Contract xác định input, output, behavior, compatibility và trách nhiệm hỗ trợ.

### 3.1. Các phần của template contract

| Thành phần | Ví dụ | Kiểm tra |
|---|---|---|
| Template identity | §service-node-api§ | ID duy nhất, ổn định |
| Version | §2.4.0§ | Version không mơ hồ |
| Owner | §group:platform-developer-experience§ | Owner tồn tại và chịu trách nhiệm |
| Project type | §backend-service§ | Catalog classification đúng |
| Parameters | name, owner, runtime, database | Schema, default và validation |
| Generated paths | src/, tests/, .github/workflows/ | File bắt buộc tồn tại |
| Conditional features | database, queue, observability | File và dependencies theo lựa chọn |
| Toolchain | Node, package manager, container engine | Version được hỗ trợ |
| Commands | bootstrap, lint, test, build | Lệnh có thể thực thi |
| Dependencies | runtime packages, platform APIs | Version/registry policy |
| CI workflow | build/test/scan | Workflow chạy trên generated project |
| Security defaults | non-root, permissions, secret references | Guardrail được áp dụng |
| Lifecycle | upgrade, deprecation, support window | Project cũ có lộ trình |
| Documentation | README, runbook, ownership | Hướng dẫn khớp hành vi thực tế |

### 3.2. Version template và version generator

Cần phân biệt:
- **Template version:** nội dung và cấu trúc project được sinh.
- **Generator version:** engine xử lý placeholder, conditionals và transformations.
- **Platform API version:** API portal gọi để khởi tạo project hoặc resource.
- **Toolchain version:** compiler, runtime, package manager, base image.
- **Generated project version:** version được ghi trong metadata của project mới.

Nếu chỉ ghi template version, khi generator thay đổi behavior có thể khó tái tạo project cũ. Generation record nên ghi cả template và generator version.

### 3.3. Contract của output

Template contract cần cam kết những file luôn xuất hiện; những file chỉ xuất hiện khi bật option; placeholder phải được thay; lệnh build/test được hỗ trợ; dependency hoặc external resource được yêu cầu; policy/security defaults áp dụng; bước developer cần hoàn tất sau generation; và behavior chưa được hỗ trợ.

Không hứa rằng template tạo ra production-ready service nếu project mới vẫn cần owner, secret binding, domain, database approval hoặc deployment target.

## 4. Thiết kế input schema và validation

### 4.1. Input parameters phải có kiểu và constraints

Một form template có thể nhận project/service name, display name và description, owner team, repository visibility, runtime/language, database/cache/message broker options, deployment target, observability profile, data classification, region và dependency preferences.

Mỗi input cần type và allowed values; required/optional; default; min/max length hoặc numeric range; pattern/format; cross-field constraints; authorization rule; sanitization/escaping policy; mapping vào file output.

### 4.2. Ví dụ manifest input

Ví dụ sau dùng schema minh họa của tổ chức, không phải định dạng bắt buộc của Backstage hay một template engine cụ thể.

~~~yaml
apiVersion: platform.example/v1
kind: ProjectTemplate
metadata:
  name: service-node-api
  version: "2.4.0"
  owner: group:platform-developer-experience
spec:
  parameters:
    - name: serviceName
      type: string
      required: true
      pattern: "^[a-z][a-z0-9-]{2,39}$"
    - name: owner
      type: catalog-entity-ref
      required: true
    - name: runtime
      type: enum
      required: true
      values:
        - node-22
        - node-24
      default: node-22
    - name: database
      type: enum
      required: true
      values:
        - none
        - postgres
      default: none
    - name: enableObservability
      type: boolean
      default: true
  output:
    projectRoot: "{{ values.serviceName }}"
    commands:
      bootstrap: "make bootstrap"
      test: "make test"
      build: "make build"
~~~

### 4.3. Validation cần chạy ở server

Portal có thể validate để đưa feedback tức thời, nhưng self-service API phải xác minh lại:
- Caller có quyền tạo project trong owner/team được chọn.
- Entity reference tồn tại và active.
- Service name không trùng trong namespace/scope.
- Runtime option đang được hỗ trợ.
- Database/region option phù hợp policy.
- Parameter không chứa path traversal hoặc template injection.
- Feature combination tương thích.
- Quota và budget đủ nếu generation tự cấp resource.

Không tin dữ liệu từ browser chỉ vì UI đã kiểm tra.

### 4.4. Positive, negative và boundary inputs

| Nhóm | Ví dụ | Kết quả |
|---|---|---|
| Positive | §checkout-api§ | Accept |
| Positive | §orders-worker-2§ | Accept |
| Boundary min | Tên đúng độ dài tối thiểu | Accept nếu rule cho phép |
| Boundary max | Tên đúng giới hạn tối đa | Accept |
| Negative | Chuỗi rỗng | Reject |
| Negative | Bắt đầu bằng số | Reject theo pattern |
| Negative | Có dấu cách hoặc ký tự path | Reject |
| Negative | Tên trùng | Conflict có remediation |
| Negative | Owner không tồn tại | Reject |
| Negative | Caller không thuộc owner team | Deny |
| Negative | Runtime đã deprecated | Reject hoặc warning theo policy |
| Negative | Combination database/region không hỗ trợ | Reject rõ field liên quan |

Không chỉ test một input mặc định. Cần cover các loại ký tự, length, optional fields và tổ hợp conditional.

## 5. Template rendering và kiểm thử file tree

### 5.1. Kiểm tra placeholder đã được resolve

Sau khi render, tìm placeholder còn sót:
- §{{ values.serviceName }}§
- §{{ values.owner }}§
- Token theo syntax của generator cụ thể.

Cần tránh false positive với placeholder hợp lệ trong tài liệu mẫu hoặc runtime template. Có thể scan các file output theo allowlist và syntax placeholder được biết.

### 5.2. Snapshot test file tree

Snapshot hữu ích để phát hiện file mới/bị xóa, đường dẫn thay đổi, nội dung config khác, CI workflow thay đổi và metadata không còn được sinh.

Nhưng snapshot chỉ là một lớp kiểm thử. Một file Dockerfile xuất hiện trong snapshot không chứng minh Docker build thành công. Một package.json đúng snapshot không chứng minh dependencies có thể cài hoặc tests có thể chạy.

### 5.3. File conditional

Ví dụ database option:
- database=none: không sinh migration, DB client hoặc DB workflow.
- database=postgres: sinh migration, DB config, Compose service, integration tests và documentation.
- observability=false: không sinh collector config hoặc instrumentation dependency nếu contract nói vậy.
- observability=true: sinh tracing/metrics configuration và hướng dẫn local.

Test từng nhánh và kiểm tra cả file presence lẫn absence. File không được chọn mà vẫn được sinh có thể kéo theo dependency, secret hoặc policy không cần thiết.

### 5.4. Path safety và naming transforms

Một input serviceName có thể được biến đổi thành package name, directory name, Docker image name, Kubernetes resource name, catalog entity name, DNS label và database/schema name.

Mỗi target có quy tắc riêng. Display name có thể chứa khoảng trắng và Unicode nhưng package name/DNS label có giới hạn. Cần test collision, normalization, lowercase, truncation và reserved words.

Không dùng string replace tùy tiện cho mọi output. Một input có thể cần escaping khác nhau cho YAML, JSON, shell, SQL, URL và source code.

## 6. Sinh project thật trong test harness

### 6.1. Luồng kiểm thử generation

~~~mermaid
flowchart TD
    Input["Test input + template version"] --> Validate["Validate parameters and policy"]
    Validate --> Render["Render into isolated temp directory"]
    Render --> Inspect["Inspect generated file tree and placeholders"]
    Inspect --> Install["Install locked dependencies"]
    Install --> Static["Lint / typecheck / static checks"]
    Static --> Unit["Run unit and component tests"]
    Unit --> Build["Build/package generated project"]
    Build --> Runtime["Start app and ephemeral dependencies"]
    Runtime --> Smoke["Health, API and dependency smoke tests"]
    Smoke --> CI["Validate generated CI workflow"]
    CI --> Evidence["Collect reports, artifact and provenance"]
    Evidence --> Cleanup["Destroy temporary resources"]
~~~

### 6.2. Test harness cần làm gì?

Harness có thể:
1. Chọn template version cố định.
2. Tạo unique test run ID.
3. Cấp input fixture.
4. Render project vào temporary workspace.
5. Lưu generation manifest và template/generator version.
6. Chạy các command contract.
7. Thu logs, exit codes và reports.
8. Lưu artifact metadata.
9. Cleanup directory, containers, namespaces và cloud resources.
10. Trả kết quả tổng hợp cho CI.

Mỗi run phải độc lập để parallel tests không ghi đè project hoặc tài nguyên của nhau.

### 6.3. Không dùng output cache cũ làm bằng chứng generation

Mỗi test phải render project mới hoặc xác minh cache key bao gồm template version, generator version, input values và relevant environment. Nếu chỉ build một project được tạo từ tuần trước, test không chứng minh template hiện tại sinh output đúng.

### 6.4. Test run manifest

Ví dụ record:

~~~json
{
  "testRunId": "template-test-2026-001",
  "template": "service-node-api",
  "templateVersion": "2.4.0",
  "generatorVersion": "1.8.2",
  "inputFixture": "postgres-observability",
  "sourceRevision": "abc1234",
  "toolchainProfile": "node-22-linux-amd64",
  "generatedProjectDigest": "sha256:example",
  "result": "PENDING"
}
~~~

Giá trị digest trong ví dụ là placeholder, không phải checksum thực. Manifest nên ghi trạng thái cuối và liên kết reports/artifacts khi run hoàn tất.

## 7. Kiểm thử generated project bằng build thực tế

### 7.1. Các bước tối thiểu

Một generated project nên chạy được các bước được template contract cam kết:
1. Bootstrap toolchain.
2. Install dependencies theo lockfile/frozen mode.
3. Lint và format check.
4. Typecheck hoặc compile.
5. Unit/component tests.
6. Build/package.
7. Kiểm tra generated configuration.
8. Runtime smoke test nếu template tạo runnable service.

Không yêu cầu mọi template chạy tất cả bước. Template library, CLI, service, Terraform module và data pipeline có acceptance criteria khác nhau. Test suite phải theo project type.

### 7.2. Build phải chạy từ project root đã sinh

Tránh chạy command trong template repository rồi chỉ kiểm tra output file. Harness phải đổi working directory sang generated project root, dùng đúng lockfile và không dựa vào file ở thư mục cha ngoài project.

### 7.3. Không để môi trường test che thiếu dependency

Một generated project có thể build trên runner vì runner đã cài global tool không được khai báo. Để phát hiện:
- Dùng clean runner/container image.
- Không cài tool thủ công ngoài contract.
- Dùng package manager lockfile.
- Ghi lại tool versions.
- Chạy doctor để xác minh prerequisite.
- Thử project mới trong Dev Container hoặc remote workspace profile.

### 7.4. Kết quả build có thể truy vết

Lưu template/generator version, input fixture ID (không lưu secret), generated project digest, commit/source revision, toolchain/base image digest, command và exit code, build/test report, artifact digest, runtime smoke result và cleanup status.

Khi template test fail, team phải tái tạo được project cùng inputs và versions.

## 8. Kiểm thử nhiều tổ hợp parameters

### 8.1. Test matrix

Giả sử template có runtime node-22 hoặc node-24; database none hoặc postgres; observability true hoặc false; deployment Kubernetes hoặc serverless. Full Cartesian product có 2×2×2×2 = 16 combinations. Với nhiều parameters, số tổ hợp tăng nhanh. Không phải mọi tổ hợp đều cần test trên mọi commit, nhưng phải chọn chiến lược có lý do.

### 8.2. Chiến lược matrix

| Chiến lược | Cách dùng | Khi phù hợp |
|---|---|---|
| **Full matrix** | Test mọi combination | Số lựa chọn nhỏ, rủi ro cao |
| **Pairwise** | Mọi cặp giá trị xuất hiện ít nhất một lần | Nhiều parameter, tương tác đôi |
| **Risk-based** | Ưu tiên combination phức tạp/critical | Có lịch sử lỗi hoặc feature risk |
| **Boundary matrix** | Test min/max/empty/invalid | Validation và naming |
| **Smoke matrix** | Một vài cấu hình chuẩn | Mỗi PR cần feedback nhanh |
| **Nightly matrix** | Matrix rộng định kỳ | Giảm thời gian PR |

Pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện ở tương tác ba hoặc bốn parameters. Những combination critical cần explicit tests.

### 8.3. Representative fixtures

Nên có fixtures rõ tên:
- §minimal-no-database§
- §postgres-with-observability§
- §restricted-region§
- §serverless-deployment§
- §maximum-name-boundary§
- §legacy-compatible-input§

Fixture chỉ chứa dữ liệu không nhạy cảm. Không hardcode user/team thật hoặc token.

### 8.4. Test default values

Default là một phần contract. Test không truyền optional input; truyền explicit default; truyền empty string/null nếu schema cho phép; thay đổi default trong version mới; default có tương thích policy và supported toolchain không.

Default thay đổi có thể làm project mới sinh khác đáng kể dù developer không đổi lựa chọn. Cần release note và test.

## 9. Kiểm thử dependency, lockfile và package integrity

Generated project cần dependency graph nhất quán với manifest:
- Package manager/version đúng.
- Lockfile tồn tại và đồng bộ.
- Frozen install thành công.
- Registry được phép truy cập.
- Dependency version không dùng mutable/latest ngoài policy.
- Scripts cài đặt không yêu cầu quyền không cần thiết.
- Native modules build trên supported architectures.
- Dependency vulnerabilities được scan theo policy.

Ví dụ test:

~~~bash
corepack enable
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
~~~

Đây là command minh họa cho template Node/pnpm. Test harness cần chạy từng command với timeout và lưu output; không giả định một package manager phù hợp mọi template.

### 9.1. Lockfile consistency

Nếu template thay package.json nhưng không cập nhật lockfile, frozen install phải fail. Đây là lỗi template, không phải lý do để CI tự resolve dependency mới rồi tiếp tục.

### 9.2. Dependency update policy

Template có thể pin dependencies để reproducibility, nhưng cần quy trình update:
- Security update cadence.
- Runtime support window.
- Automated dependency PR.
- Build/test matrix.
- Template version release.
- Migration notes cho generated projects.

### 9.3. Offline và registry mirror

Nếu tổ chức dùng private registry/mirror, test phải xác minh project mới dùng registry đúng và không chứa token. Cache có thể giúp tốc độ nhưng không được thay thế integrity verification.

## 10. Kiểm thử Dockerfile và container image

Nếu template tạo Dockerfile:
- Build image từ generated project root.
- Xác minh build context không phụ thuộc file template cha.
- Xác minh non-root user khi policy yêu cầu.
- Kiểm tra healthcheck/entrypoint/port.
- Xác minh image không chứa secret hoặc development-only file.
- Scan image và base image theo policy.
- Kiểm tra multi-architecture nếu được hỗ trợ.
- Run container với resource/security constraints tương ứng.

### 10.1. Build context là nguồn lỗi phổ biến

Dockerfile có thể tham chiếu §COPY ../../shared§ vốn chỉ tồn tại trong template repository hoặc monorepo test. Generated project độc lập sẽ fail. Hãy build đúng từ project root và xác minh mọi COPY/ADD source tồn tại.

### 10.2. Runtime smoke test

Sau build:
1. Run container trên ephemeral network.
2. Chờ readiness.
3. Gọi health endpoint.
4. Kiểm tra startup config.
5. Kiểm tra dependency failure behavior.
6. Dừng container và cleanup.
7. Thu logs đã redacted.

Health endpoint trả 200 không chứng minh mọi business flow đúng; nó chỉ là một smoke signal.

## 11. Kiểm thử generated CI workflow

### 11.1. Static validation

Kiểm tra YAML parse được; trigger đúng branch/event; file path và working directory tồn tại; workflow gọi đúng command contract; permissions tối thiểu; secrets được tham chiếu qua secret store; cache key không thiếu toolchain/lockfile input; artifact/report path tồn tại; action/plugin version theo policy; job dependencies và conditions hợp lý.

### 11.2. Execute pipeline thật

Static YAML lint không chứng minh workflow chạy. Cần tạo repository sandbox hoặc test branch; push generated project; kích hoạt workflow bằng CI API/test harness; chờ jobs hoàn tất; thu run ID, logs, test reports và artifacts; xác minh status và cleanup.

Nếu không thể chạy CI provider trên mỗi PR, dùng local workflow runner hoặc validate layer trong PR, rồi nightly/periodic end-to-end run trên sandbox. Phải phân biệt static validation với provider execution.

### 11.3. Không đưa quyền production vào template test

Generated CI workflow nên chạy với test identity và resource sandbox. Fork/untrusted PR không được cấp release secret. Không sử dụng production deployment key để chứng minh pipeline deploy được.

### 11.4. Kiểm tra workflow sau generation

Các placeholder như repository URL, owner, branch, project name và secret names phải được thay hoặc giữ ở dạng reference có hướng dẫn. Không được để workflow trỏ vào repository của template gốc hoặc deploy nhầm namespace dùng chung.

## 12. Kiểm thử runtime và integration của generated service

Nếu template sinh một runnable service:
- Start application với generated configuration.
- Kiểm tra startup và shutdown.
- Gọi health/readiness endpoint.
- Gọi một API hoặc command smoke.
- Kiểm tra logging/tracing/metrics nếu option bật.
- Xác minh graceful handling khi DB/cache unavailable.
- Kiểm tra migration và database connection.
- Xác minh default port, route và config không collision.
- Cleanup resource.

### 12.1. Ephemeral dependencies

Có thể cấp database, queue hoặc cache tạm thời theo test run. Mỗi dependency cần unique ID/namespace; TTL; credentials ngắn hạn; network scope giới hạn; readiness checks; cleanup/retention rule; owner và correlation ID.

Không dùng một database shared rồi reset toàn bộ giữa các test. Parallel tests có thể phá dữ liệu của nhau.

### 12.2. Test migration

Nếu template sinh migration:
1. Provision database mới.
2. Apply migrations từ đầu.
3. Xác minh schema revision.
4. Chạy seed/fixtures.
5. Chạy application smoke và integration tests.
6. Nếu có upgrade path, migrate từ previous supported schema.
7. Cleanup database.

Test migration trên database trống chưa đủ nếu project cần nâng cấp từ version đã tồn tại.

### 12.3. Test failure behavior

## 13. Kiểm thử service catalog metadata và ownership

Template thường sinh metadata để project mới đăng ký vào catalog.

Kiểm tra:
- Entity kind/name/namespace hợp lệ.
- Owner reference trỏ đến entity tồn tại.
- Component type/lifecycle/system metadata đúng.
- Repository location trỏ đến repo mới.
- Links tới docs/CI/dashboard không trỏ về template repository.
- Tags/annotations không chứa placeholder còn sót.
- Metadata không giả mạo owner hoặc classification.
- Catalog parser/importer chấp nhận entity.
- Permission model cho phép đúng nhóm đọc/chỉnh sửa.

Ví dụ metadata minh họa:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Checkout API service
  annotations:
    github.com/project-slug: commerce/checkout-api
spec:
  type: service
  lifecycle: experimental
  owner: team-commerce
  system: commerce-platform
~~~

Đây là ví dụ theo phong cách Backstage catalog descriptor. Entity reference và annotation thực tế phải khớp catalog deployment của tổ chức. Một file YAML parse được chưa chứng minh entity được import hoặc owner có quyền.

## 14. Kiểm thử security defaults và policy guardrails

Template có thể nhân bản cấu hình sai trên hàng trăm project. Vì vậy security defaults phải được kiểm tra trong generated output.

### 14.1. Checklist security

- Container chạy non-root khi phù hợp.
- Không hardcode secret, password hoặc private key.
- CI permissions tối thiểu.
- Dependency registry và base image theo policy.
- Image build có provenance/scan.
- Kubernetes manifest có securityContext/resource requests/limits nếu thuộc scope.
- Network exposure không mở public mặc định.
- IAM/workload identity theo least privilege.
- Secret reference dùng broker/secret manager.
- Data classification và region được thể hiện rõ.
- Debug endpoints và sample credentials không bật ngoài dev.
- Logs không chứa token hoặc PII không cần thiết.

### 14.2. Negative security tests

Render với input malicious:
- Tên có path traversal hoặc path separator.
- Chuỗi chứa YAML/JSON special characters.
- Repository URL không được phép.
- Owner/team giả.
- Region bị cấm.
- Feature option không được hỗ trợ.
- Template variable chứa shell metacharacters.

Xác minh generator từ chối hoặc escape an toàn, không tạo file ngoài project root, không thực thi input và không tạo manifest sai cấu trúc.

### 14.3. Policy-as-code

Nếu tổ chức dùng policy engine:
- Chạy policy trên generated manifests.
- Xác minh violation có rule ID và remediation.
- Kiểm tra policy không chặn template hợp lệ.
- Test exception có scope, owner và expiry.
- Re-run policy sau khi render tất cả conditionals.

Không chỉ test template source; policy cần đánh giá đúng file output cuối cùng.

## 15. Kiểm thử README và developer journey

README là một phần của template product. Nó phải khớp project được sinh:
- Tên service và owner đã resolve.
- Prerequisites và supported toolchain.
- Bootstrap command.
- Local dependencies và ports.
- Lệnh lint/test/build/run.
- Environment variable names, không phải secret values.
- Cách tạo resource binding/secret.
- Cách chạy CI và xem report.
- Cách deploy theo golden path.
- Support owner, runbook và link đúng.

### 15.1. Documentation test

Có thể tự động:
- Extract command blocks và kiểm tra syntax.
- Kiểm tra file path được README tham chiếu có tồn tại.
- Kiểm tra links không hỏng.
- Chạy selected commands trong generated project.
- So sánh supported runtime với manifest.
- Kiểm tra không còn placeholder hoặc tên template gốc.

Không nên chạy mọi command trong README nếu có thao tác destructive. Tag từng command theo loại: read-only, local, external resource, destructive.

### 15.2. First successful task

Một test journey có thể đo:
1. Developer chọn template.
2. Điền parameters.
3. Generation hoàn tất.
4. Repository được tạo.
5. Developer clone/open project.
6. Bootstrap hoàn tất.
7. Unit test pass.
8. Build pass.
9. CI run pass.

Ghi từng timestamp và failure reason để xác định bước tạo ma sát. Không chỉ đo thời gian generator render nếu developer còn phải sửa tay nhiều bước.

## 16. Kiểm thử template upgrade và migration

Template mới không tự động cập nhật project đã sinh. Cần phân biệt:
- **New project generation:** project mới dùng template version mới.
- **Existing project upgrade:** thay đổi template được áp dụng vào project cũ.
- **Runtime dependency update:** nâng runtime/library trong project.
- **Platform workflow update:** thay CI/profile/policy.
- **Breaking migration:** cần thay đổi thủ công hoặc owner approval.

### 16.1. Upgrade contract

Mỗi template version nên mô tả version trước được hỗ trợ nâng cấp; files được tạo/sửa/xóa; conflict resolution strategy; required manual actions; migration scripts; rollback support; deprecation window; known incompatibilities.

### 16.2. Upgrade test từ project thật

1. Sinh project từ version N.
2. Commit baseline generated project.
3. Apply migration N→N+1.
4. Review diff.
5. Kiểm tra file user-owned không bị ghi đè.
6. Cài dependency và chạy tests/build.
7. Validate CI/catalog/security.
8. Kiểm tra rollback hoặc forward recovery.
9. Lưu migration report.

Không chỉ test migration script trên một thư mục rỗng. Project đã được developer chỉnh sửa có thể có diff, file mới và local conventions.

### 16.3. User-owned và template-owned files

Nên phân loại:
- File do template quản lý và có thể cập nhật.
- File generated một lần rồi developer sở hữu.
- File shared/mergeable như CI workflow.
- File do platform controller quản lý.
- File sensitive không được tự động thay.

Upgrade engine phải biết khi nào overwrite, merge, tạo conflict hoặc yêu cầu manual step. Không ghi đè thay đổi của developer một cách âm thầm.

### 16.4. Deprecation và support window

Nếu bỏ runtime hoặc option:
- Thông báo owner project bị ảnh hưởng.
- Có migration guide.
- Có thời hạn hỗ trợ.
- Có test cho old version trong compatibility window.
- Theo dõi adoption và failure.
- Có phương án xử lý project không thể nâng cấp ngay.

 ## 17. Template testing trong CI/CD

### 17.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    PR["Template change"] --> Meta["Validate metadata and input schema"]
    Meta --> Render["Render representative fixtures"]
    Render --> Tree["Check file tree and unresolved placeholders"]
    Tree --> Static["Lint generated manifests and configs"]
    Static --> Install["Install dependencies from clean environment"]
    Install --> Test["Run generated tests and build"]
    Test --> Runtime["Runtime and dependency smoke"]
    Runtime --> Workflow["Execute generated CI workflow"]
    Workflow --> Security["Security and policy checks"]
    Security --> Upgrade["Upgrade compatibility tests"]
    Upgrade --> Publish["Publish template version and evidence"]
~~~

### 17.2. Fast checks và full checks

| Pipeline | Phạm vi | Khi chạy |
|---|---|---|
| PR fast | Metadata, schema, render minimal fixture, file tree, lint | Mỗi pull request |
| PR build | Install, unit tests, build generated project | Mỗi pull request |
| Integration | DB/queue/runtime smoke, generated workflow | PR critical changes hoặc nightly |
| Matrix | Nhiều parameter combinations và OS/architecture | Nightly/release candidate |
| Upgrade | Project cũ migrate lên template mới | Release candidate |
| Security | Policy, image/dependency scan, malicious input | PR/release |
| Experience | Full create-repo-to-first-build journey | Periodic/release |

### 17.3. Quality gates

Không publish template version nếu:
- Input schema không hợp lệ.
- Required fixture render fail.
- Placeholder chưa resolve ngoài allowlist.
- Generated project không install/build.
- Security baseline vi phạm.
- Catalog metadata sai.
- Pipeline generated không hợp lệ.
- Migration test critical fail.
- Artifact/report thiếu traceability.

Có thể có exception có owner, scope, lý do và expiry; không tắt gate vô thời hạn.

### 17.4. Flaky test và retry

Generator/build test có thể flaky vì registry, network hoặc shared CI capacity. Ghi lần chạy đầu, phân loại infrastructure failure với template defect, và chỉ retry lỗi transient theo policy. Không retry rồi coi pass là đủ nếu lần đầu thường xuyên fail.

## 18. Artifact và bằng chứng kiểm thử

Mỗi template release nên lưu:
- Template source revision và version.
- Generator version.
- Input fixtures/matrix.
- Generated project file manifest/digest.
- Toolchain/base image.
- Build/test reports.
- CI workflow run IDs.
- Image/package artifact digests.
- Security/policy results.
- Upgrade migration reports.
- Cleanup results.
- Release approval/owner.

Không lưu secret hoặc dữ liệu người dùng thật vào evidence. Nếu report chứa source snippets hoặc environment, áp dụng access control và retention.

### 18.1. Artifact của generated project

Với service template, có thể build container image và lưu digest. Kiểm tra:
- Image tag không phải định danh duy nhất; digest mới là content identity.
- Image được build từ generated project revision đã ghi.
- SBOM/provenance có nếu policy yêu cầu.
- Base image digest và build inputs được lưu.
- Image không chứa test credentials hoặc local-only files.

### 18.2. Evidence dễ so sánh giữa các version

Dùng cùng fixture và toolchain profile để so template N với N+1. Khi kết quả thay đổi, có thể xác định file tree diff, dependency graph diff, build time delta, test result delta, image size delta, security findings delta và first successful task delta.

## 19. Test ownership, catalog lifecycle và release process

| Hoạt động | Platform template owner | Service owner | Security | Build/CI platform |
|---|---|---|---|---|
| Template contract | R/A | C | C | C |
| Project-specific requirements | C | R/A | C | I |
| Generated project build | R/A | C | I | R |
| Security baseline | R | C | A | C |
| CI runner/action policy | C | I | C | R/A |
| Upgrade migration | R | C/R | C | C |
| Release/deprecation | R/A | C | C | C |

Phân vai cần điều chỉnh theo tổ chức. Mỗi template cần owner trực tiếp chịu trách nhiệm về quality, support và version lifecycle.

### 19.1. Release checklist

Trước khi phát hành:
- Contract và input schema đã review.
- Matrix critical pass.
- Generated build/test evidence có.
- CI workflow đã chạy trên generated project.
- Security/policy checks pass.
- README/links/owner đúng.
- Upgrade impact và deprecation được ghi.
- Template version immutable.
- Changelog và support route được publish.

## 20. Runbook xử lý lỗi template

### 20.1. Generated project không build

**Triệu chứng:** template test pass nhưng project mới build fail.

1. Lấy template version, generator version, input fixture và generation run ID.
2. Tái tạo project mới trong clean directory.
3. Xác minh placeholder/file tree.
4. Chạy doctor và kiểm tra toolchain/lockfile.
5. Chạy command build từ generated project root.
6. So sánh với known-good fixture.
7. Phân loại lỗi render, dependency, environment hoặc source code.
8. Sửa template/generator và chạy lại full critical matrix.

**Không làm:** sửa project output trong test harness rồi đánh dấu template pass.

### 20.2. Workflow CI của project mới fail

1. Kiểm tra repository/branch/trigger và permissions.
2. Xác minh workflow path và generated variables.
3. So sánh commands với contract.
4. Kiểm tra secret references và workload identity.
5. Xem runner/toolchain/cache.
6. Chạy lại trong sandbox với cùng template version.
7. Thu report và correlation ID.
8. Sửa generated workflow và test từ project mới.

### 20.3. Một parameter combination bị lỗi

1. Xác định fixture và parameter combination chính xác.
2. Kiểm tra conditionals và file presence/absence.
3. Kiểm tra dependency và config mapping.
4. Xác minh combination có được support theo contract.
5. Nếu không support, API phải reject rõ trước render.
6. Nếu support, thêm fixture regression và build test.
7. Kiểm tra các combinations liên quan.

### 20.4. Upgrade ghi đè file developer

1. Dừng migration rollout.
2. Lấy backup/diff và template migration report.
3. Xác định file ownership/conflict strategy.
4. Khôi phục file bị ảnh hưởng theo version control/backup.
5. Sửa migration để merge hoặc yêu cầu manual resolution.
6. Test trên project đã có local modifications.
7. Chỉ tiếp tục sau khi owner xác nhận diff.

### 20.5. Resource tạm không được cleanup

1. Tra test run ID và provider resource IDs.
2. Kiểm tra resource còn consumer hoặc retention hợp lệ không.
3. Xác minh quyền cleanup và owner.
4. Deprovision theo resource ID, không theo prefix mơ hồ.
5. Kiểm tra provider state và billing/resource inventory.
6. Ghi cleanup failure, retry có giới hạn và alert owner.
## 21. KPI đo chất lượng template và trải nghiệm developer

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Template generation success rate** | Successful renders / valid generation requests | Generator ổn định? |
| **Generated build pass rate** | Generated projects build pass / projects được build | Output có dùng được? |
| **Generated test pass rate** | Generated projects pass required tests / projects test được | Test contract có đúng? |
| **First successful build time** | Từ generation request tới build đầu tiên thành công | Onboarding friction |
| **First successful test time** | Từ generation request tới test đầu tiên thành công | Developer readiness |
| **Manual fix rate** | Project cần sửa tay trước first build / projects được tạo | Template completeness |
| **Placeholder leakage rate** | Generated files còn placeholder ngoài allowlist / files được scan | Rendering correctness |
| **CI workflow success rate** | Generated repositories có workflow pass / workflow runs hợp lệ | Pipeline quality |
| **Upgrade success rate** | Upgrade migrations pass / migrations attempted | Maintainability |
| **Security baseline pass rate** | Generated projects pass baseline / projects assessed | Secure defaults |
| **Cleanup success rate** | Temporary resources được cleanup / resources phải cleanup | Test hygiene |
| **Template adoption** | Projects mới dùng template / projects mới thuộc scope | Golden path usage |
| **Developer satisfaction** | Feedback survey/task study theo template | UX |
| **Support tickets per generated project** | Ticket liên quan template / project mới | Hidden friction |

### 21.1. Ví dụ manual fix rate

Trong một tháng:
- 80 project được sinh.
- 20 project phải sửa tay trước khi build lần đầu thành công.

~~~text
Manual fix rate = 20 / 80 × 100% = 25%
First-build-ready rate = 60 / 80 × 100% = 75%
~~~

Số liệu giả định. Cần định nghĩa “manual fix” rõ: sửa file generated do lỗi template hay thay đổi nghiệp vụ bình thường của developer. Không tính mọi commit đầu tiên là lỗi template.

### 21.2. Không tối ưu một KPI đơn lẻ

Generation có thể rất nhanh nhưng build fail; build pass nhưng CI thiếu security checks; test pass nhưng README sai; adoption cao vì bắt buộc nhưng satisfaction thấp. Nên đọc KPI theo cohort, template version, project type, option combination và platform profile.

### 21.3. Phân vị và cohort

Đo P50/P95 first-build time theo runtime/project type. So sánh template versions trên cùng fixtures. Phân tích failure theo generator version, OS/architecture, registry, dependency options và CI runner. P50 tốt có thể che P95 rất chậm do một nhánh conditional.

## 22. Lộ trình triển khai kiểm thử template

1. **Inventory templates:** lập danh sách template, owner, version, project type, inputs và consumer teams.
2. **Chuẩn contract:** input schema, defaults, constraints, output files, commands, lifecycle và supported matrix.
3. **Tạo harness:** render project mới vào workspace cô lập với generation manifest.
4. **Thêm fixtures:** minimal, full-featured, boundary, negative và legacy inputs.
5. **Build generated project:** clean install, lint, typecheck, tests và package/build.
6. **Runtime/integration:** ephemeral dependencies, migration, smoke tests và cleanup.
7. **CI workflow:** validate generated pipeline và execute trên repository sandbox.
8. **Security/catalog:** policy scan, owner/metadata, secret references và catalog import.
9. **Upgrade tests:** migrate project cũ, bảo vệ user-owned files và rollback.
10. **Evidence/metrics:** reports, digests, test run IDs, build pass rate và first-build time.
11. **Release governance:** quality gates, owner approval, version và deprecation.
12. **Mở rộng:** pairwise/nightly matrix, nhiều toolchain và project types.

### 22.1. MVP có ích

MVP có thể bắt đầu với một template backend phổ biến:
- Input schema và 3 fixtures: minimal, database-enabled, invalid.
- Generation harness tạo project mới.
- Placeholder/file tree checks.
- Frozen dependency install.
- Lint, unit test và build.
- Docker image build hoặc runtime smoke.
- CI workflow static validation.
- Owner metadata và security baseline.
- Reports gắn template version.
- Dashboard generation/build pass rate.

Sau khi MVP ổn định, thêm full integration, generated CI execution, upgrade migration và matrix rộng. Không cần kiểm thử mọi template option trên mọi OS ở mỗi PR nếu chi phí quá lớn; critical paths phải chạy thường xuyên, matrix còn lại chạy nightly/release.

## 23. Bài tập tình huống: kiểm thử template tạo service mới cho Commerce

**Bối cảnh:** IDP có template §node-service§ để tạo API service. Developer chọn owner team, service name, runtime, database, observability và deployment target. Template sinh source code, package manifest, Dockerfile, CI workflow, catalog metadata, Kubernetes manifests và README.

Hiện trạng:
- Template repository CI xanh.
- 15% project sinh ra cần sửa tay trước khi build.
- Database option đôi khi sinh thiếu migration script.
- CI workflow trỏ về template repository trong một số branch.
- Project name có ký tự đặc biệt làm Docker image name sai.
- Generated Docker image chạy root.
- Owner metadata có lúc là default team.
- Không có test nâng cấp project từ template version trước.
- Build time P95 là 18 phút.
- Test harness hiện chỉ render một fixture mặc định.

### Yêu cầu

1. **Template contract:** liệt kê inputs, defaults, validation, output và supported lifecycle.
2. **Test matrix:** thiết kế fixtures cho minimal, database, observability, invalid input và naming boundary.
3. **Rendering:** kiểm tra placeholder, conditional files, path safety và naming transforms.
4. **Build:** tạo project thật trong clean workspace, frozen install, lint, typecheck, test và build.
5. **Database:** cấp ephemeral PostgreSQL, chạy migration, fixtures và integration smoke.
6. **Container:** build image từ generated root, xác minh non-root và scan.
7. **CI:** tạo repository sandbox và chạy generated workflow với test identity.
8. **Catalog:** kiểm tra entity owner, repo link, component type và metadata import.
9. **Security:** thử malicious input, secret leakage, permissions và policy violations.
10. **Upgrade:** tạo project từ version cũ, migrate lên version mới và kiểm tra file developer-owned.
11. **Metrics:** định nghĩa manual fix rate, generated build pass rate, first-build P95 và cleanup success.
12. **Rollout:** thiết kế PR gate, nightly matrix và release candidate checks.

### Gợi ý hướng giải

Bắt đầu bằng ba fixture bắt buộc: minimal không database, Postgres có observability và invalid/malicious input. Mỗi fixture render vào project directory mới. Sau render, kiểm tra file tree và placeholder, cài dependencies bằng frozen lockfile, chạy command contract và build Docker image. Database fixture cấp PostgreSQL tạm, chạy migration rồi integration tests.

Generated workflow cần được test trên repository sandbox, không chỉ YAML lint. Catalog metadata phải lấy owner từ input đã được server authorize; không dùng default team âm thầm. Dockerfile cần chạy non-root theo baseline. Upgrade test dùng project version cũ có file đã chỉnh sửa để kiểm tra conflict strategy. Đo first-build time và manual fix rate trước/sau pilot.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Contract** | Inputs, outputs, defaults và constraints rõ |
| **Rendering** | Không placeholder thừa, path safe, conditionals đúng |
| **Build/test** | Project mới install, test và build trên clean environment |
| **Integration** | Dependency tạm, migration và cleanup được xác minh |
| **CI** | Generated workflow chạy trên repo sandbox |
| **Catalog** | Owner/repository metadata đúng và import được |
| **Security** | Secret không lộ, input được escape, baseline pass |
| **Upgrade** | Project cũ nâng cấp không ghi đè âm thầm |
| **DX** | First-build path rõ, ít sửa tay, lỗi có remediation |
| **Evidence** | Reports gắn đúng template/generator version |

## 24. Câu hỏi tự kiểm tra

1. Vì sao template repository build pass không chứng minh generated project build pass?
2. Template contract cần những thành phần nào?
3. Template version khác generator version ở đâu?
4. Vì sao server phải validate input dù portal đã validate?
5. Làm thế nào test placeholder còn sót mà tránh false positive?
6. Conditional files cần kiểm tra cả presence và absence vì sao?
7. Vì sao snapshot test không thay thế generated build test?
8. Tên service cần transform riêng cho package, DNS và Kubernetes resource như thế nào?
9. Làm sao ngăn path traversal/template injection?
10. Vì sao mỗi test run cần project directory và resource ID riêng?
11. Clean environment giúp phát hiện loại lỗi nào?
12. Pairwise matrix không bảo đảm điều gì?
13. Vì sao lockfile cần frozen install?
14. Docker build context có thể làm template fail ra sao?
15. YAML lint có chứng minh generated CI workflow chạy được không?
16. Vì sao template test không nên dùng production secrets?
17. Catalog owner metadata cần được xác minh như thế nào?
18. Những security defaults nào cần kiểm tra trên generated output?
19. README có thể được kiểm thử tự động bằng cách nào?
20. Template upgrade khác new project generation ra sao?
21. Làm thế nào bảo vệ file developer-owned khi migrate?
22. Vì sao cần test migration từ project version cũ thay vì chỉ render version mới?
23. Manual fix rate cần định nghĩa thế nào để tránh tính nhầm?
24. Vì sao phải xem first-build P95 thay vì chỉ average?
25. Một generated project build pass có đủ để publish template không? Cần thêm evidence nào?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Project template** | Bộ khung và quy tắc sinh project mới |
| **Template contract** | Cam kết về input, output, behavior và lifecycle của template |
| **Generator** | Công cụ render template thành project |
| **Generated project** | Project thực tế sau khi template được render |
| **Fixture** | Input mẫu dùng để kiểm thử generation |
| **Rendering** | Thay placeholder, xử lý conditional và tạo file output |
| **Conditional file** | File chỉ sinh khi lựa chọn/điều kiện tương ứng được bật |
| **Golden path** | Quy trình chuẩn được IDP hỗ trợ |
| **Generated-project test** | Kiểm thử build/test trên project vừa được sinh |
| **Template upgrade** | Áp dụng thay đổi template vào project đã tồn tại |
| **User-owned file** | File developer chịu trách nhiệm chỉnh sửa và sở hữu |
| **Ephemeral dependency** | Database/queue/cache tạm được cấp cho test run |
| **Generation manifest** | Metadata ghi template/generator version và input fixture |
| **Manual fix rate** | Tỷ lệ project cần sửa tay trước khi đạt first build |
| **First successful build time** | Thời gian từ generation tới build đầu tiên thành công |

## Kết luận

**Kiểm thử template bằng dự án sinh thực tế và kết quả build** biến template từ một thư mục chứa file mẫu thành một sản phẩm nền tảng có thể kiểm chứng. Cần xác minh contract và input schema, render nhiều tổ hợp parameters, kiểm tra file tree và placeholder, rồi build/test project mới trong clean environment. Runtime smoke, generated CI execution, catalog ownership, security defaults, dependency isolation và upgrade migration giúp kiểm tra toàn bộ golden path.

Trong **Internal Developer Platform**, template tốt phải giúp developer đi từ lựa chọn trong service catalog đến một repository có thể bootstrap, test, build và tiếp tục được bảo trì. Platform team cần gắn evidence với template/generator version, áp quality gates trước release và theo dõi **generated build pass rate, manual fix rate, first-build time, upgrade success và developer satisfaction**. Mục tiêu là để project mới hoạt động theo contract ngay sau generation, giảm sửa tay và tạo nền tảng nhất quán cho các service team.
