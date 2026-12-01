# Thiết kế lộ trình chuẩn (golden path) cho dịch vụ mới

Khi một đội phát triển tạo service mới, họ thường phải tự tìm repository mẫu, cấu hình build, pipeline, quyền truy cập, metadata Catalog, tài liệu kỹ thuật, logging, metrics và quy trình triển khai. Mỗi đội tự giải quyết các bước này sẽ tạo ra nhiều cách làm khác nhau, khó hỗ trợ và khó kiểm soát rủi ro. Golden path gom những lựa chọn đã được tổ chức kiểm chứng thành một quy trình tự phục vụ có thể lặp lại, giúp developer bắt đầu nhanh mà vẫn đáp ứng các tiêu chuẩn nền tảng.

Bài học này thuộc chương **Quản trị nền tảng** của module DEVOPS_BACKSTAGE. Module hướng dẫn xây dựng developer portal với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Người học sẽ thiết kế golden path cho một Java service mới, xác định guardrails và quyền sở hữu, xây Software Template, tạo repository có Catalog metadata và TechDocs, nối CI/CD và kiểm soát bảo mật, rồi đo lường và cải tiến trải nghiệm.

## 1. Golden path là gì?

Golden path là con đường được nền tảng khuyến nghị và hỗ trợ chính thức để tạo, phát triển, triển khai và vận hành một loại workload. Nó đóng gói các quyết định phổ biến thành workflow, template, tài liệu, công cụ và policy có thể tái sử dụng.

Một golden path tốt:

- Giải quyết một nhu cầu phổ biến của developer.
- Đưa ra mặc định an toàn và được hỗ trợ.
- Tự động hóa các bước lặp lại.
- Tạo ra metadata và tài liệu có cấu trúc.
- Tích hợp với hệ thống DevOps mà tổ chức đang vận hành.
- Có owner, version, lifecycle và support model.
- Cho phép mở rộng hợp lý khi service có nhu cầu đặc biệt.
- Được đo lường bằng kết quả developer và vận hành.

Golden path không phải một bộ quy định chỉ tồn tại trong tài liệu, cũng không phải một template tạo repository rồi bỏ mặc developer. Nó là một sản phẩm nội bộ có vòng đời, trải nghiệm người dùng, chất lượng, bảo trì và cơ chế quản trị.

### Golden path khác với paved road và guardrail thế nào?

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Golden path | Workflow khuyến nghị hoàn chỉnh cho một nhu cầu | Tạo Java REST service từ Backstage, có Catalog, docs, CI và deployment |
| Paved road | Bộ nền tảng và capability giúp đi theo đường chuẩn dễ dàng | Base image, CI action, deployment chart, logging library |
| Guardrail | Điều kiện kiểm soát rủi ro hoặc policy bắt buộc | Không deploy production nếu thiếu owner hoặc security scan |
| Exception path | Quy trình có kiểm soát khi nhu cầu không phù hợp mặc định | Service cần runtime hoặc network policy đặc biệt |

Một tổ chức có thể có nhiều golden path: Java service, Python API, frontend application, event consumer, batch job hoặc data pipeline. Không nên ép mọi workload vào cùng một template nếu lifecycle và rủi ro của chúng khác nhau.

## 2. Mục tiêu thiết kế golden path cho dịch vụ mới

Trong bài tập, platform team muốn developer tạo một service Java/Spring Boot mới từ Backstage. Khi hoàn tất, developer nhận được:

1. Repository được tạo từ template đã kiểm thử.
2. Cấu trúc code, build và test tối thiểu.
3. Software Catalog Component có owner, System và metadata đúng.
4. API contract hoặc điểm bắt đầu để khai báo contract.
5. TechDocs có trang hướng dẫn phát triển và vận hành.
6. CI pipeline chạy build, test, scan và policy checks.
7. Cấu hình triển khai theo môi trường và quy trình promotion.
8. Observability baseline: logs, metrics, traces và health checks.
9. Quyền truy cập dựa trên danh tính và vai trò.
10. Hướng dẫn support, incident và decommission.

Golden path phải giúp developer hiểu được kết quả sẽ tạo ra, quyền nào được cấp và những trách nhiệm nào vẫn thuộc service owner.

### Tiêu chí thiết kế

- **Self-service:** developer có thể hoàn thành các bước chuẩn mà không phải mở nhiều ticket thủ công.
- **Secure by default:** secret, identity, permissions và deployment được thiết kế an toàn ngay từ đầu.
- **Discoverable:** service xuất hiện trong Catalog và có thể tìm thấy owner/dependencies.
- **Operable:** service có health, telemetry, runbook và quy trình support.
- **Repeatable:** cùng input tạo ra output có cấu trúc nhất quán.
- **Maintainable:** template có version, test và owner.
- **Extensible:** service có thể bổ sung capability mà không fork toàn bộ golden path.

## 3. Xác định đối tượng sử dụng và phạm vi

Trước khi viết template, platform team cần hiểu developer đang tạo loại service nào và những việc họ muốn hoàn thành.

### Persona

| Persona | Nhu cầu | Trở ngại thường gặp |
| --- | --- | --- |
| Developer mới | Có project chạy được và biết bắt đầu từ đâu | Không biết cấu trúc repo, CI hoặc owner |
| Tech lead | Chọn kiến trúc và kiểm soát chất lượng | Các service dùng cấu hình khác nhau |
| Service owner | Chịu trách nhiệm production và incident | Thiếu runbook, dashboard hoặc metadata |
| Platform engineer | Duy trì chuẩn dùng chung | Template bị fork và khó nâng cấp |
| Security engineer | Xác minh guardrails | Policy nằm rải rác và khó audit |
| SRE/operations | Hỗ trợ service trong production | Thiếu SLO, telemetry và escalation |

### Xác định workload đầu tiên

Chọn workload đủ phổ biến để tạo giá trị nhưng có phạm vi kiểm soát được. Ví dụ:

- Java 21 và Spring Boot.
- HTTP REST API stateless.
- PostgreSQL là dependency tùy chọn.
- Chạy container trên Kubernetes.
- Build bằng Maven.
- Repository trên GitHub Enterprise hoặc GitHub Cloud.
- Catalog metadata nằm trong repository.
- TechDocs dùng MkDocs.
- CI chạy trên nền tảng tổ chức đang hỗ trợ.

Đây là baseline minh họa. Khi triển khai thực tế, phải chọn runtime, Java version, build tool, container registry, deployment platform và Git provider mà tổ chức thật sự hỗ trợ.

### Viết rõ phạm vi không bao gồm

Ví dụ, golden path Java REST service đầu tiên chưa bao gồm:

- Stateful database cluster tự provision.
- Quyền production cấp tự động không cần approval.
- Public ingress mặc định.
- Quyền truy cập dữ liệu nhạy cảm.
- Tự động tạo cloud account hoặc billing resource.
- Tự động phê duyệt mọi change.

Những capability này có thể là golden path hoặc workflow riêng sau khi có control và owner phù hợp.

## 4. Ánh xạ developer journey

Golden path cần được thiết kế từ kết quả mà developer muốn đạt, không chỉ từ danh sách công cụ platform team đang có.

~~~mermaid
flowchart TD
    A["Developer mở Backstage"] --> B["Chọn Java Service Template"]
    B --> C["Nhập tên, mô tả, owner, System"]
    C --> D["Scaffolder kiểm tra input"]
    D --> E["Tạo repository và source skeleton"]
    E --> F["Đăng ký Component vào Catalog"]
    F --> G["Tạo TechDocs và CI workflow"]
    G --> H["Developer mở PR đầu tiên"]
    H --> I["CI: build, test, scan, policy"]
    I --> J["Review và merge"]
    J --> K["Deploy vào môi trường đầu tiên"]
    K --> L["Kiểm tra health, telemetry và runbook"]
    L --> M["Service được bàn giao cho owner"]
~~~

Mỗi bước cần xác định:

- Input mà developer phải cung cấp.
- Output mà workflow tạo ra.
- Automation/action chịu trách nhiệm.
- Permission cần thiết.
- Failure mode và cách retry.
- Evidence hoặc link trả lại cho developer.
- Owner khi workflow bị lỗi.

Không bắt developer nhập lại thông tin đã có trong Catalog hoặc identity provider nếu có thể chọn entity hiện hữu một cách an toàn.

## 5. Thiết kế contract của golden path

Template là giao diện giữa developer và platform capability. Cần định nghĩa contract trước khi viết YAML.

### Input tối thiểu

| Input | Mục đích | Kiểm tra |
| --- | --- | --- |
| name | Tên service/repository | Pattern, độ dài, uniqueness |
| description | Mô tả chức năng | Bắt buộc, không chỉ là tên |
| owner | Nhóm chịu trách nhiệm | EntityPicker trỏ tới Group hợp lệ |
| system | System nghiệp vụ | EntityPicker trỏ tới System hợp lệ |
| repoUrl | Nơi tạo repository | Chỉ cho phép host/repository được phê duyệt |
| lifecycle | Giai đoạn service | Chọn giá trị được tổ chức định nghĩa |
| language/runtime | Runtime baseline | Chọn phiên bản đang được hỗ trợ |
| deploymentTarget | Môi trường triển khai | Chỉ hiển thị target được phép |

Không cho developer nhập owner dưới dạng text tự do nếu Catalog đã có Group entity. Dùng entity picker giúp giảm sai reference và tạo ownership relation nhất quán.

### Output contract

Khi workflow hoàn tất, cần trả:

- Repository URL.
- Catalog entity reference.
- Link tới TechDocs.
- Link tới CI pipeline hoặc lần chạy đầu tiên.
- Hướng dẫn bước tiếp theo.
- Thông tin support/owner.

Nếu một bước thất bại sau khi repository đã được tạo, workflow cần hiển thị artifact đã tạo và hướng dẫn retry/recovery. Không tuyên bố toàn bộ workflow thành công nếu Catalog registration hoặc publish chưa hoàn tất.

## 6. Thiết kế guardrails và policy

Không phải mọi lựa chọn đều nên là input. Các cấu hình ảnh hưởng tới bảo mật, vận hành hoặc chi phí cần có default và policy rõ ràng.

### Phân loại quy tắc

| Loại | Cách áp dụng | Ví dụ |
| --- | --- | --- |
| Required | Không cho tiếp tục nếu thiếu | Owner và repository name |
| Default | Điền sẵn giá trị chuẩn | Java runtime được hỗ trợ |
| Constrained choice | Chọn từ danh sách cho phép | Deployment target, license |
| Policy gate | Kiểm tra tự động trước promotion | Security scan, branch protection |
| Approval | Yêu cầu vai trò có thẩm quyền | Production access hoặc public ingress |
| Advisory | Khuyến nghị và giải thích | SLO ban đầu, dashboard convention |
| Exception | Quy trình phê duyệt có thời hạn | Runtime ngoài baseline |

### Guardrails nên đặt ở đâu?

- UI template: giúp người dùng chọn input hợp lệ.
- Scaffolder backend: kiểm tra input và thực hiện action có quyền.
- Repository: CODEOWNERS, branch protection và policy files.
- CI: build, test, scan, license và policy checks.
- Deployment platform: admission policy, IAM, network policy và approval.
- Runtime: telemetry, drift detection và compliance monitoring.

Không dựa duy nhất vào UI validation. Người dùng có thể gọi API hoặc sửa repository sau khi template chạy. Các quy tắc bắt buộc phải được thực thi tại hệ thống authoritative như CI, IAM hoặc deployment platform.

### Guardrail không nên trở thành rào cản tùy tiện

Mỗi guardrail cần:

- Mục tiêu rủi ro cụ thể.
- Owner.
- Phạm vi áp dụng.
- Cách kiểm tra.
- Thông báo lỗi có thể hành động.
- Cơ chế exception nếu policy cho phép.
- Evidence và audit trail.

Nếu một rule thường xuyên bị bypass, xem lại tính phù hợp hoặc trải nghiệm của golden path thay vì chỉ tăng số lần cảnh báo.

## 7. Mô hình governance và trách nhiệm

Golden path là sản phẩm chung giữa platform team và các nhóm sử dụng. Cần xác định ai quyết định chuẩn, ai duy trì template, ai phê duyệt exception và ai chịu trách nhiệm service được tạo.

| Vai trò | Trách nhiệm |
| --- | --- |
| Platform product owner | Roadmap, nhu cầu người dùng và ưu tiên |
| Golden path maintainer | Template, skeleton, actions và version |
| Security | Guardrails, identity, secret và policy |
| SRE/platform operations | Deployment baseline, observability, reliability |
| Service owner | Code, business behavior, SLO và incident |
| Developer | Cung cấp input chính xác, review output và vận hành service |
| Architecture/domain owner | Quyết định chuẩn domain và ngoại lệ kiến trúc |

### RACI rút gọn

| Hoạt động | Platform | Security | Service owner | Developer |
| --- | --- | --- | --- | --- |
| Duy trì template | A/R | C | C | I |
| Định nghĩa guardrail | R | A/R | C | I |
| Tạo service | C | I | A | R |
| Phê duyệt production access | C | C | A/R theo policy | I |
| Sửa lỗi service | C | C | A | R |
| Nâng cấp template | A/R | C | C | I |
| Exception | R | A/C theo loại rủi ro | C | I |

RACI cần được điều chỉnh theo tổ chức. A là accountable, R là responsible, C là consulted và I là informed.

### Governance review

Một hội đồng hoặc nhóm platform governance có thể review:

- Golden path mới hoặc thay đổi breaking.
- Runtime/framework baseline.
- Security policy và exception.
- Template deprecation.
- Plugin/action mới có quyền truy cập hệ thống.
- Metrics và phản hồi developer.

Không cần đưa mọi thay đổi văn bản nhỏ qua hội đồng. Dùng risk tier để quyết định mức review phù hợp.

## 8. Cấu trúc Software Template trong Backstage

Backstage Software Templates dùng Scaffolder để nhận input, thực hiện các bước tạo project và trả link kết quả. Template được khai báo thành entity Template và đăng ký vào Catalog.

Một template thường có:

- metadata: name, title, description, tags và annotations.
- spec.type: loại template, ví dụ service.
- spec.parameters: form input.
- spec.steps: các action theo thứ tự.
- spec.output: link hoặc entity reference trả cho developer.

### Ví dụ Template rút gọn

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: java-service-golden-path
  title: Java Service Golden Path
  description: Tạo Spring Boot service có Catalog, TechDocs và CI baseline
  tags:
    - java
    - spring-boot
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
        - description
        - owner
        - system
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z][a-z0-9-]{2,39}$'
        description:
          title: Mô tả
          type: string
          minLength: 20
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
        system:
          title: System
          type: string
          ui:field: EntityPicker
          ui:options:
            allowedKinds:
              - System
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Git repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Tạo project từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}
    - id: publish
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
    - id: register
      name: Đăng ký vào Software Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở trong Catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

Đây là ví dụ để thiết kế và review, không phải cấu hình có thể chạy nguyên trạng trên mọi Backstage instance. OwnerPicker, EntityPicker, RepoUrlPicker, publish:github và các action cần có plugin/action tương ứng được cài đặt và cấu hình. Một số portal dùng phiên bản Scaffolder hoặc action khác; kiểm tra schema của phiên bản đang chạy trước khi publish template.

Group được khai báo tại spec.owner của Template, ví dụ platform-engineering, phải tồn tại trong Catalog. Link Catalog trả về Component entity; khi TechDocs đã được build/publish và annotation đúng, developer có thể mở tab TechDocs từ trang entity. Nếu tổ chức có URL tài liệu riêng, chỉ thêm output link sau khi builder cung cấp URL ổn định.

### Các điểm cần review

- Chỉ cho phép repository host nằm trong allowlist.
- Kiểm tra name không trùng với entity/repository hiện hữu.
- Owner/System phải là entity hợp lệ.
- Template owner phải là Group có thật và được duy trì.
- Không yêu cầu developer nhập token hoặc secret.
- Backend action dùng credential service identity có quyền tối thiểu.
- Action publish và register có output rõ ràng.
- Retry không tạo repository hoặc entity trùng ngoài ý muốn.
- Workflow thất bại phải chỉ rõ bước nào đã hoàn tất.

## 9. Skeleton repository cho Java service

Template tạo ra cấu trúc nhất quán:

~~~text
order-service/
  catalog-info.yaml
  pom.xml
  Dockerfile
  mkdocs.yml
  README.md
  docs/
    index.md
    development.md
    operations.md
    architecture.md
  src/
    main/
      java/
      resources/
    test/
      java/
  .github/
    workflows/
      ci.yml
  deploy/
    values.yaml
~~~

Không phải mọi service đều cần cùng thư mục deploy hoặc pipeline. Golden path nên tạo cấu trúc vừa đủ cho workload được hỗ trợ, tránh sinh hàng loạt file mẫu không được duy trì.

### Catalog metadata trong skeleton

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: ${{ values.system }}
~~~

Các biến values.* được truyền từ bước fetch:template trong ví dụ. Template thực tế cần cung cấp đúng mọi biến và xử lý các giá trị có ký tự đặc biệt. Nếu muốn thêm annotation liên kết repository, hãy tạo giá trị từ repository output/owner/repo thực tế theo Git provider đã cấu hình; không tham chiếu một biến chưa được truyền vào skeleton. Không để metadata có placeholder chưa được render.

### Lifecycle ban đầu

Một service mới có thể bắt đầu ở experimental hoặc lifecycle tương đương theo quy ước tổ chức. Chỉ chuyển sang production khi đạt readiness criteria đã định nghĩa. Không mặc định mọi repository mới tạo đều là production-ready.

## 10. Đưa TechDocs vào golden path

TechDocs giúp service có tài liệu kỹ thuật gần code và có thể hiển thị trong Backstage. Một baseline tài liệu nên có:

- Tổng quan và mục đích service.
- Cách chạy local.
- Cách build và test.
- Kiến trúc và dependency.
- API/event contract.
- Cấu hình môi trường.
- Cách deploy.
- Dashboard và alert.
- Runbook và troubleshooting.
- Owner và escalation.

### Ví dụ mkdocs.yml

~~~yaml
site_name: ${{ values.name }}
nav:
  - Tổng quan: index.md
  - Phát triển: development.md
  - Kiến trúc: architecture.md
  - Vận hành: operations.md
plugins:
  - techdocs-core
~~~

### Annotation TechDocs

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Annotation này yêu cầu TechDocs đọc tài liệu từ thư mục repository theo cấu hình. TechDocs backend/build strategy cần được cài đặt và cấu hình phù hợp; chỉ thêm annotation không tự tạo trang tài liệu nếu mkdocs.yml, docs hoặc builder thiếu.

### Chất lượng tài liệu

- Không để các heading chỉ có placeholder.
- Có lệnh local đã kiểm tra.
- Ghi rõ dependency và quyền cần thiết.
- Runbook có trigger, bước xử lý và điều kiện rollback.
- Không đưa secret hoặc dữ liệu production vào docs.
- CI kiểm tra build TechDocs hoặc markdown theo khả năng của pipeline.

## 11. CI baseline và quality gates

Golden path nên tạo pipeline tối thiểu để mọi service có cùng chất lượng cơ bản.

### Các bước CI gợi ý

1. Checkout source.
2. Thiết lập JDK được hỗ trợ.
3. Build bằng Maven/Gradle.
4. Chạy unit test.
5. Chạy static analysis.
6. Kiểm tra dependency và license theo policy.
7. Build container image.
8. Scan image và dependency.
9. Kiểm tra Catalog metadata.
10. Build TechDocs.
11. Publish artifact theo branch/tag policy.

### Ví dụ workflow khái niệm

~~~yaml
name: service-ci
on:
  pull_request:
  push:
    branches:
      - main
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Build and test
        run: ./mvnw --batch-mode verify
      - name: Validate Catalog metadata
        run: ./scripts/validate-catalog-metadata.sh
      - name: Build documentation
        run: mkdocs build --strict
~~~

Workflow trên là ví dụ khái niệm. Action version, runner, Maven wrapper, script và công cụ docs phải được kiểm tra theo môi trường tổ chức. Không dùng permissions: write-all; chỉ cấp quyền tối thiểu cho job cần publish artifact hoặc cập nhật repository.

### CI không thay thế runtime policy

CI chứng minh một số kiểm tra đã chạy trên source/artifact. Deployment platform vẫn cần xác minh image provenance, policy, identity, environment approval và runtime configuration.

## 12. CD và promotion theo môi trường

Golden path nên chuẩn hóa cách đưa artifact qua các môi trường:

~~~text
Pull Request
    |
    v
CI build + test + scan
    |
    v
Immutable artifact
    |
    v
Development
    |
    v
Staging + integration checks
    |
    v
Production approval / policy gate
    |
    v
Production rollout
    |
    v
Health + SLO + business validation
~~~

### Nguyên tắc

- Build một artifact rồi promote cùng digest qua các môi trường.
- Không build lại nội dung khác nhau cho production.
- Tách config môi trường khỏi artifact.
- Dùng identity riêng cho deployment automation.
- Production approval theo risk tier.
- Có health gate và rollback/roll-forward plan.
- Ghi release ID, artifact digest và deployment event.

Golden path có thể tạo pipeline file và deployment manifest, nhưng quyền triển khai production vẫn phải được cấp bởi IAM/RBAC và policy. Template không nên nhúng credential production vào repository.

## 13. Identity và quyền trong Scaffolder

Scaffolder backend thực hiện action thay mặt workflow. Vì vậy, quyền của backend action có thể rộng hơn quyền của developer đang bấm nút nếu không được thiết kế cẩn thận.

### Tách các loại identity

| Identity | Mục đích | Nguyên tắc |
| --- | --- | --- |
| Developer identity | Xác định ai khởi tạo template | Xác thực qua provider được tổ chức hỗ trợ |
| Backstage backend identity | Đọc/ghi hệ thống tích hợp | Least privilege và secret management |
| Repository automation identity | Tạo repository/PR | Chỉ quyền cần thiết cho org/project |
| CI identity | Build/scan/publish artifact | Federation/OIDC nếu hỗ trợ, tránh long-lived key |
| Deployment identity | Promote workload | Scope theo environment và service |
| Runtime service identity | Service truy cập dependency | Workload identity, không dùng user credential |

### Kiểm soát Scaffolder action

- Chỉ cài action cần thiết.
- Giới hạn allowed hosts và URL fetch.
- Kiểm tra input trước khi thực thi.
- Không cho template nhận shell command tùy ý.
- Dùng credential từ secret store/config backend.
- Audit task initiator và action execution.
- Hạn chế quyền publish repository theo namespace/team.
- Không ghi secret vào task log hoặc output.

### Owner không phải permission

spec.owner trong Catalog giúp xác định trách nhiệm. Nó không tự cấp quyền tạo repository, deploy production hoặc đọc secret. Dùng permission framework và hệ thống IAM để quyết định ai được chạy template/action và ai được truy cập tài nguyên.

## 14. Tích hợp Software Catalog và metadata governance

Mỗi service tạo từ golden path cần có:

- Component entity.
- Owner hợp lệ.
- System nếu service thuộc một hệ thống nghiệp vụ.
- Lifecycle ban đầu.
- Repository annotation.
- TechDocs annotation.
- API entity hoặc reference khi có contract.
- Resource/dependency references khi đã biết.

### Metadata tối thiểu

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  description: Service xử lý đơn hàng
  annotations:
    github.com/project-slug: acme/order-service
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

Đây là ví dụ minh họa. Owner và System phải tồn tại trong Catalog. Annotation repository cần khớp Git provider đã tích hợp. Nếu service chưa thuộc System, không tạo reference giả.

### Kiểm soát metadata

- Validate schema trong CI.
- Check owner reference.
- Check duplicate entity identity.
- Review thay đổi ownership.
- Định kỳ rà soát entity orphan.
- Đưa Catalog metadata vào pull request cùng code.

## 15. Security baseline của golden path

Golden path cần tạo service có tư thế bảo mật hợp lý ngay từ đầu.

### Source và dependency

- Repository private hoặc visibility theo policy.
- Branch protection và required review.
- Dependency pinning/lock theo build tool.
- Dependency vulnerability scanning.
- Secret scanning.
- License policy nếu tổ chức yêu cầu.
- CODEOWNERS cho thư mục nhạy cảm.

### Container và runtime

- Base image được duy trì.
- Không chạy root nếu runtime cho phép.
- Không nhúng secret vào image.
- Resource requests/limits có giá trị khởi đầu hợp lý.
- Readiness/liveness/startup probes phù hợp.
- Non-root filesystem và security context theo nền tảng.
- Network egress tối thiểu.
- Image digest/provenance được xác minh.

### Identity và data

- Không tạo credential tĩnh nếu có workload identity.
- Secret lấy từ secret manager.
- TLS cho kết nối cần bảo vệ.
- Data classification và logging redaction.
- Authorization theo role/scope.
- Không mặc định service có quyền truy cập mọi database/topic.

### Security gate

Một finding vượt ngưỡng policy có thể chặn promotion. Exception cần owner, lý do, phạm vi, compensating control và expiry. Không để template tự tạo exception hoặc tự approve policy.

## 16. Observability và operational readiness

Một service được tạo từ golden path cần có baseline để đội vận hành nhận biết trạng thái và điều tra sự cố.

### Logs

- Structured logs.
- Timestamp có timezone.
- Correlation/trace ID.
- Service name/version/environment.
- Không ghi secret hoặc payload nhạy cảm.

### Metrics

- Request rate.
- Error rate.
- Latency percentiles.
- Saturation/capacity.
- Dependency errors/timeouts.
- Business metric quan trọng.

### Tracing

- Propagate trace context.
- Instrument inbound/outbound request.
- Ghi dependency span.
- Sampling theo policy.
- Tránh đưa PII/secret vào span attributes.

### Health endpoints

- Readiness phản ánh khả năng nhận traffic.
- Liveness phát hiện process không thể phục hồi.
- Startup probe bảo vệ ứng dụng khởi động chậm.
- Không để liveness phụ thuộc trực tiếp vào mọi dependency nếu điều đó gây restart storm.

### Operational documentation

TechDocs nên có dashboard link, alert, SLO, runbook, dependency owner và cách rollback. Một service chưa có telemetry/runbook không nên được xem là production-ready chỉ vì deployment thành công.

## 17. SLO và maturity gates

Golden path có thể cung cấp SLO starter nhưng không nên áp một con số chung cho mọi service. Service owner cần chọn SLI phù hợp business criticality.

### Ví dụ maturity stages

| Stage | Tiêu chí |
| --- | --- |
| Created | Repository và Catalog entity đã được tạo |
| Development Ready | Build/test chạy, docs và owner đầy đủ |
| Deployable | Artifact, config, CI/CD và security gates hoạt động |
| Production Candidate | Staging validation, dashboard, alert và rollback plan |
| Production Ready | Approval, SLO, on-call, runbook, access và recovery đạt |
| Mature | SLO review, dependency review, patching và lifecycle governance định kỳ |

### Promotion criteria

Trước production:

- Owner và escalation path được xác nhận.
- Health/readiness hoạt động.
- Logs/metrics/traces có thể truy cập.
- Security scan và policy gate đạt.
- Deployment strategy phù hợp.
- Rollback/roll-forward được đánh giá.
- SLO/SLI và alert có owner.
- Data backup/migration plan nếu service lưu state.
- Dependencies và access scope được review.

Không nên đánh dấu service production chỉ dựa trên lifecycle field trong YAML. Cần kết hợp metadata với evidence từ pipeline và runtime.

## 18. Versioning và nâng cấp golden path

Golden path cần thay đổi khi Java runtime, framework, base image, pipeline hoặc security baseline thay đổi. Nếu template chỉ có một bản và bị copy vào repository, platform team khó nâng cấp service đã tạo.

### Versioning strategy

- Gắn version cho template hoặc release notes.
- Ghi version golden path vào metadata/README của service.
- Duy trì changelog.
- Phân loại update: patch, minor, breaking.
- Có compatibility window cho thay đổi lớn.
- Thử nâng cấp trên sample repositories.
- Cung cấp migration guide.
- Có thời điểm deprecate và support end date.

### Template version không tự nâng cấp repository

Tạo repository từ template là thao tác khởi tạo. Khi template thay đổi, repository đã tạo không tự động nhận thay đổi. Cần cơ chế riêng như:

- Dependabot/Renovate hoặc bot cập nhật dependency.
- Pull request mẫu từ platform team.
- Reusable workflow/action versioning.
- Base image update automation.
- Codemod/migration script có review.
- Golden path adoption dashboard.

Không push thay đổi trực tiếp vào repository của developer mà bỏ qua review, trừ khi policy tổ chức đã định nghĩa rõ cơ chế automation đó.

### Deprecation

Khi một golden path hết hỗ trợ:

1. Công bố lý do và ngày deprecation.
2. Xác định service đang dùng version cũ.
3. Cung cấp migration guide và tool.
4. Theo dõi adoption.
5. Hỗ trợ exception có thời hạn nếu cần.
6. Ngừng tạo service mới từ template cũ.
7. Retire template sau support window.

## 19. Thiết kế exception path

Không phải mọi service đều phù hợp với một golden path. Một workload có thể cần runtime khác, network boundary riêng hoặc quy trình dữ liệu đặc biệt.

Exception path cần:

- Nhu cầu và lý do kỹ thuật.
- Golden path baseline đã thử và giới hạn cụ thể.
- Rủi ro phát sinh.
- Owner chịu trách nhiệm.
- Guardrail thay thế hoặc compensating control.
- Người phê duyệt theo risk tier.
- Thời hạn và ngày review.
- Kế hoạch quay về paved road nếu có thể.

Exception không nên trở thành một template tùy biến không có owner. Nếu nhiều đội lặp lại cùng một exception, platform team cần xem xét mở rộng golden path.

## 20. Đo lường hiệu quả golden path

Không đánh giá golden path chỉ bằng số template đã tạo hoặc số repository được sinh ra.

### Adoption metrics

- Số service được tạo qua template.
- Tỷ lệ service mới dùng golden path.
- Tỷ lệ service còn ở template/version được hỗ trợ.
- Tỷ lệ service có owner/System/TechDocs đầy đủ.

### Developer experience metrics

- Time to first successful build.
- Time to first deployment.
- Thời gian hoàn thành onboarding.
- Tỷ lệ workflow thành công ngay lần đầu.
- Tỷ lệ task thất bại và số lần retry.
- Developer satisfaction/feedback.

### Operational metrics

- Tỷ lệ pipeline pass.
- Security finding theo service cohort.
- Tỷ lệ service có dashboard/alert/runbook.
- Deployment failure/change failure rate.
- Mean time to restore nếu dữ liệu được thu thập.
- Số service orphan hoặc owner không hợp lệ.

### Platform cost

- Chi phí vận hành Backstage và plugin.
- Chi phí build/scan/docs.
- Chi phí hỗ trợ và maintenance template.
- Chi phí hạ tầng do default resource requests.

### Cẩn trọng khi dùng metrics

Không khuyến khích developer chọn golden path chỉ để đạt KPI adoption. Nếu template không phù hợp workload, hãy ghi nhận lý do và cải tiến. Metrics nên giúp tìm điểm ma sát và rủi ro, không dùng để xếp hạng cá nhân.

## 21. Governance lifecycle cho golden path

Golden path có vòng đời sản phẩm:

~~~text
Discover need
    |
    v
Design journey and controls
    |
    v
Prototype with pilot teams
    |
    v
Security / architecture review
    |
    v
Publish template and documentation
    |
    v
Measure adoption and outcomes
    |
    v
Maintain / improve / version
    |
    +----> Deprecate and migrate
~~~

### Các hoạt động định kỳ

- Review framework/runtime support.
- Update base image và dependency policy.
- Test template end-to-end.
- Review Scaffolder actions và credential scopes.
- Kiểm tra TechDocs build.
- Review permission và integration.
- Thu thập phản hồi developer.
- Rà soát service dùng version cũ.
- Công bố thay đổi và deprecation.

## 22. Runbook xử lý golden path lỗi

Khi developer không tạo được service:

1. Ghi task ID, template name/version và người khởi tạo.
2. Xác định step thất bại: fetch, publish, register hoặc output.
3. Kiểm tra input và entity references.
4. Kiểm tra backend logs và Scaffolder task logs.
5. Xác minh credential/service identity và repository permission.
6. Kiểm tra action/plugin version và cấu hình.
7. Xác định repository đã được tạo hay chưa.
8. Xác định Catalog entity đã được đăng ký hay chưa.
9. Retry hoặc cleanup theo idempotency và policy.
10. Ghi incident và remediation nếu lỗi ảnh hưởng nhiều developer.

### Partial failure

Scaffolder workflow có thể hoàn tất tạo repository nhưng thất bại ở bước register Catalog. Khi đó:

- Không tạo repository thứ hai theo phản xạ.
- Lưu repository URL và task output.
- Sửa nguyên nhân register.
- Retry riêng bước phù hợp nếu workflow hỗ trợ, hoặc thực hiện đăng ký theo quy trình được phép.
- Kiểm tra Catalog entity không bị duplicate.

Mỗi action nên có behavior khi retry rõ ràng. Nếu action không idempotent, thiết kế recovery path và thông báo partial output cho developer.

## 23. Bài thực hành: thiết kế Java Service Golden Path

**Tình huống:** Platform team muốn giảm thời gian tạo service mới và chuẩn hóa metadata, docs, CI và security baseline. Một đội Commerce sẽ thử nghiệm golden path với order-service.

### Phần A — Xác định nhu cầu và policy

1. Phỏng vấn developer, tech lead và service owner.
2. Chọn workload Java REST service stateless.
3. Chọn runtime, build tool, repository provider và deployment target được hỗ trợ.
4. Liệt kê input, output và failure mode.
5. Phân loại required/default/constrained/approval/exception.
6. Xác định platform owner, security reviewer và service owner.

### Phần B — Thiết kế template

1. Tạo Template entity java-service-golden-path.
2. Thêm input name, description, owner, System và repository.
3. Kiểm tra name pattern và repository host.
4. Tạo skeleton Java/Spring Boot.
5. Sinh catalog-info.yaml.
6. Sinh mkdocs.yml và docs starter.
7. Thêm CI workflow build/test/metadata/docs.
8. Publish repository và đăng ký Component.
9. Trả link repository, Catalog và TechDocs.

### Phần C — Thêm guardrails

1. Yêu cầu owner Group hợp lệ.
2. Hạn chế repository host theo allowlist.
3. Không cho template nhận secret.
4. Dùng backend integration credential có least privilege.
5. Bật branch protection và required review.
6. Chạy dependency/image scan.
7. Yêu cầu deployment approval theo môi trường.
8. Định nghĩa exception path có expiry.

### Phần D — Pilot và đo lường

1. Mời một đội pilot tạo service.
2. Theo dõi task completion và lỗi theo step.
3. Đo time to first build/deploy.
4. Kiểm tra Catalog ownership và TechDocs.
5. Kiểm tra CI/security gates.
6. Phỏng vấn developer sau khi sử dụng.
7. Ưu tiên sửa friction lớn nhất.

### Phần E — Publish và vận hành

1. Version template.
2. Viết changelog và support policy.
3. Công bố golden path trong Backstage.
4. Thiết lập owner và escalation.
5. Tạo dashboard adoption/quality.
6. Lập lịch review runtime, plugin và credential.
7. Xác định deprecation và migration process.

## 24. Phiếu thiết kế golden path

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| Persona | Ai sẽ sử dụng golden path? |
| Workload | Loại service/runtime nào được hỗ trợ? |
| Developer outcome | Sau workflow developer nhận được gì? |
| Input contract | Field bắt buộc, default và constrained choice |
| Output contract | Repository, Catalog, docs, pipeline links |
| Template owner | Ai duy trì template/action/skeleton? |
| Catalog model | Component, owner, System, API, Resource |
| TechDocs | Cấu trúc docs, builder và publish strategy |
| CI/CD | Build, test, scan, artifact, promotion |
| Identity | Developer, backend, CI, deployment, runtime identities |
| Guardrails | Policy, approval, exception và evidence |
| Observability | Logs, metrics, traces, health và SLO |
| Support | Runbook, escalation và incident ownership |
| Versioning | Template version, changelog, deprecation |
| Metrics | Adoption, developer time, failure và operational quality |

## 25. Tiêu chí nghiệm thu

Golden path được xem là sẵn sàng cho pilot khi:

- Developer hiểu template tạo ra những gì trước khi chạy.
- Input có validation và entity picker phù hợp.
- Owner/System references được kiểm tra.
- Repository được tạo với cấu trúc và branch policy đúng.
- Catalog Component được đăng ký và tìm thấy.
- TechDocs build được và có hướng dẫn hữu ích.
- CI build/test/metadata checks chạy được.
- Secret không xuất hiện trong repository, logs hoặc template output.
- Backend/CI/deployment identities có quyền tối thiểu.
- Có đường xử lý partial failure và retry.
- Có owner, support channel và version policy.
- Pilot developer có thể hoàn thành quy trình mà không cần platform team thao tác thủ công ở các bước chuẩn.

### Điều kiện chưa nên mở rộng

- Template tạo repository nhưng không đăng ký được Catalog.
- Owner mặc định không tồn tại hoặc không đúng trách nhiệm.
- CI dùng credential cá nhân hoặc quyền quá rộng.
- TechDocs chỉ có placeholder.
- Workflow thất bại nhưng không chỉ rõ resource đã tạo.
- Không có cách xử lý duplicate repository/entity.
- Production deployment không có approval hoặc health gate theo policy.

## 26. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xây template theo công cụ thay vì developer journey | Form nhiều trường nhưng không giải quyết onboarding | Bắt đầu từ outcome và friction của developer |
| Một template cho mọi loại workload | Nhiều input tùy chọn và nhánh phức tạp | Tạo golden path riêng theo workload |
| Cho nhập owner tự do | Catalog ownership sai hoặc không resolve | Entity picker và validation |
| Nghĩ Catalog owner là quyền IAM | Quyền truy cập bị thiết kế sai | Tách accountability khỏi authorization |
| Đưa secret vào template parameter/output | Lộ credential trong task logs/repository | Secret manager và backend integration |
| Chỉ validate ở UI | Input có thể bị bypass | Enforce policy tại backend/CI/deployment |
| Không xử lý partial failure | Repository được tạo nhưng Catalog thiếu | Task output, idempotency và recovery |
| Template không có version | Thay đổi phá service đã tạo | Versioning, changelog và migration |
| TechDocs là placeholder | Service không có tài liệu vận hành | Docs starter có nội dung và CI validation |
| Bắt buộc mọi service dùng một deployment strategy | Không phù hợp risk/state của workload | Baseline theo loại service và risk tier |
| Đo adoption bằng số template run | Tối ưu số lượng thay vì chất lượng | Đo time-to-value, success và developer feedback |
| Không có exception path | Developer bypass golden path | Exception có owner, control và expiry |

## 27. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích golden path, paved road, guardrail và exception path.
2. Xác định persona, workload scope và developer journey.
3. Viết input/output contract cho golden path.
4. Thiết kế governance, owner và RACI.
5. Xây Backstage Scaffolder Template có validation và entity picker.
6. Tạo skeleton Java service với Catalog metadata.
7. Tích hợp TechDocs và CI baseline.
8. Thiết kế CD promotion, identity và permission.
9. Đặt security/operational guardrails ở đúng lớp.
10. Xác định maturity gate và SLO readiness.
11. Version, deprecate và nâng cấp golden path.
12. Thiết kế exception path có kiểm soát.
13. Đo adoption, developer experience và operational quality.
14. Thực hiện pilot và xử lý partial failure.

Golden path thành công khi developer có thể tự tạo một service có cấu trúc, ownership, tài liệu, pipeline và guardrails đúng ngay từ đầu, đồng thời platform team có thể duy trì và nâng cấp con đường đó như một sản phẩm nội bộ. Backstage cung cấp giao diện và workflow để kết nối các capability; chất lượng cuối cùng phụ thuộc vào contract rõ ràng, policy được thực thi ở đúng hệ thống, identity an toàn, nguồn metadata đáng tin cậy và vòng phản hồi liên tục từ các đội sử dụng.
