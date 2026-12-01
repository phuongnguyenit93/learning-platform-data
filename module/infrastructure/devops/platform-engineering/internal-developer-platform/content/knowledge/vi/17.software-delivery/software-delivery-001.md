# Cung cấp quy trình build, test và phát hành artifact có thể tái sử dụng

Một developer tạo dịch vụ mới từ template của **Internal Developer Platform (IDP)**, đẩy mã lên repository và mong muốn nhận được một kết quả rõ ràng: mã được **build**, **kiểm thử**, **đóng gói** và **phát hành thành artifact** có thể dùng lại để triển khai ở staging hoặc production. Nếu mỗi nhóm phải tự thiết kế pipeline, chọn runner, quản lý credentials registry, định nghĩa kiểm thử và cấu hình ký artifact, IDP chưa thực sự cung cấp một *golden path* cho software delivery.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, nền tảng được thiết kế như **sản phẩm nội bộ** giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Chương **Phân phối phần mềm** đặt câu hỏi: làm sao cung cấp một **dịch vụ build–test–release dùng lại được**, có hợp đồng rõ giữa developer và platform, cho phép nhiều stack tham gia nhưng vẫn duy trì chất lượng, bảo mật, khả năng truy vết và vận hành?

Bài học này xây dựng kiến trúc tham chiếu cùng những quyết định quan trọng: artifact bất biến, **build once – promote the same artifact**, kiểm thử theo tầng, pipeline template có version, quyền CI tối thiểu, provenance/SBOM/signing, chính sách phát hành, API/portal tự phục vụ, trách nhiệm vận hành, đo lường hiệu quả và xử lý sự cố. Các schema, endpoint và pipeline sau đây là **ví dụ minh họa**, không phải API hoặc cấu hình chính thức của một hệ thống CI/CD cụ thể.

> **Kết quả của pipeline không chỉ là dấu tick màu xanh.** Một hành trình delivery đáng tin cậy phải trả lời: *artifact nào được tạo từ source nào; đã chạy kiểm tra gì; ai và hệ thống nào tạo nó; artifact có bất biến không; được phép dùng ở đâu; làm sao triển khai lại chính xác artifact đó?*

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **build**, **test**, **package**, **publish**, **release**, **promotion** và **deployment**.
2. Thiết kế một **reusable delivery product** thay vì sao chép pipeline YAML giữa các repository.
3. Xác định hợp đồng đầu vào/đầu ra của build request, test result, artifact record và release operation.
4. Thiết kế artifact **bất biến, định danh bằng digest**, có metadata truy vết source commit, builder và pipeline version.
5. Chọn các tầng kiểm thử phù hợp với loại service và giới hạn phản hồi nhanh cho developer.
6. Gắn các kiểm soát supply chain vào golden path: isolated build, least privilege, provenance, SBOM, security scans và verification.
7. Tách **build một lần** khỏi **triển khai qua nhiều environment**; hiểu khi nào một cấu hình môi trường làm hỏng tính tái sử dụng.
8. Định nghĩa failure modes, retry/idempotency, approval và rollback ở từng giai đoạn.
9. Đánh giá trải nghiệm qua thời gian tới artifact dùng được, success rate, flaky tests, cache và khả năng chẩn đoán lỗi.
10. Thiết kế một hành trình thực tế cho service <code>booking-api</code> từ commit tới artifact được phê duyệt để triển khai.

## 2. Vấn đề thường gặp: mỗi team tự làm pipeline riêng

Giả sử tổ chức có ba đội:

- <code>team-rentals</code> phát triển <code>booking-api</code>, một HTTP service.
- <code>team-messaging</code> phát triển <code>notification-worker</code>, một background consumer.
- <code>team-analytics</code> phát triển <code>reporting-job</code>, một batch workload.

Ba nhóm đều cần build, test, artifact registry và triển khai. Nhưng nếu mỗi nhóm tự lắp ráp:

| Điều mỗi nhóm tự làm | Hệ quả có thể xảy ra |
| --- | --- |
| Viết pipeline YAML từ đầu | Cùng logic bị nhân bản và phân kỳ |
| Tự lấy mật khẩu registry vào CI secrets | Credentials khó luân chuyển, phạm vi quyền quá rộng |
| Dùng image tag mutable như <code>latest</code> | Không xác định chắc bản build nào đã được deploy |
| Build lại từ source cho production | Artifact khác staging dù cùng commit |
| Tùy chọn bỏ qua tests khi “gấp” | Rủi ro lọt lỗi và thiếu audit |
| Copy artifact từ laptop vào registry | Không có provenance kiểm chứng được |
| Ghép artifact version từ tên branch | Dễ xung đột hoặc không truy vết được |
| Chạy dependency install không kiểm soát | Build không ổn định, rủi ro supply chain |
| Không lưu test report | Khó biết thất bại do source hay hạ tầng |
| Không ghi pipeline/template version | Khó giải thích vì sao hai service có kết quả khác nhau |

Một IDP có thể cải thiện bằng cách cung cấp **delivery workflow có version, chuẩn đầu vào và chứng cứ đầu ra**. Developer chịu trách nhiệm mã nguồn, test và khai báo nhu cầu ứng dụng; platform chịu trách nhiệm builder, runner, secret/access, artifact registry, policy gate, observability và support route.

Điều này **không có nghĩa** mọi repository phải giống hệt nhau. Golden path nên có hợp đồng chung và các **build profile** được chứng nhận cho nhiều ngôn ngữ hoặc loại workload.

## 3. Phân biệt các khái niệm trong chuỗi delivery

| Khái niệm | Mục đích | Kết quả |
| --- | --- | --- |
| **Source revision** | Một trạng thái mã nguồn xác định | Commit ID, tree/repository reference |
| **Build** | Biến source cùng inputs thành output | Binary, package, image layers hoặc testable bundle |
| **Test** | Kiểm tra các thuộc tính theo phạm vi đã công bố | Test report, pass/fail, evidence |
| **Package** | Đóng output thành đơn vị phân phối | OCI image, package archive, binary artifact |
| **Publish** | Đưa artifact tới registry/store có kiểm soát | Artifact coordinate/digest và metadata |
| **Release** | Công bố artifact đã qua policy để có thể được sử dụng trong phạm vi xác định | Release record, approval/eligibility |
| **Promotion** | Chấp thuận **cùng artifact** cho environment/class khác | Authorization và trạng thái promotion |
| **Deployment** | Áp dụng artifact lên runtime tại một environment | Deployment revision, rollout status |
| **Rollback** | Chuyển runtime về artifact/config đã biết và được phép | Một deployment/promotion action mới, có audit |

Một image đã publish **không tự động là release production**. Một release production-eligible **không tự động đã được triển khai**. Một deployment đã có artifact **không chứng minh service đang khỏe**.

### 3.1. Artifact là gì?

Artifact là **đầu ra có thể định danh và phân phối được**, ví dụ:

- OCI container image cho HTTP service, worker hoặc job.
- Binary Java/Go/.NET, package Python/Node hoặc thư viện chia sẻ.
- Helm chart, deployment bundle hoặc manifest được render nếu nằm trong contract.
- Firmware/binary/toolchain output trong nền tảng chuyên biệt.
- SBOM và provenance statement có thể được **liên kết với artifact chính** nhưng không thay thế nó.

Một service có thể tạo nhiều artifact, như container image và package migration. IDP phải biết quan hệ và quy tắc release từng loại.

### 3.2. “Artifact tái sử dụng” nghĩa là gì?

Có ba lớp tái sử dụng:

1. **Tái sử dụng quy trình:** nhiều team gọi cùng delivery workflow/template có version.
2. **Tái sử dụng artifact build:** một kết quả build bất biến được dùng cho nhiều môi trường/đợt phát hành.
3. **Tái sử dụng bằng chứng:** test report, provenance, SBOM, chữ ký và policy assessment được gắn đúng artifact, không phải một tag mơ hồ.

Không đánh đồng “copy pipeline YAML” với tái sử dụng sản phẩm; nếu copy phải sửa riêng trong mỗi repo thì platform vẫn chịu chi phí phân kỳ.

## 4. Kiến trúc tham chiếu cho delivery product

~~~mermaid
flowchart TD
    DEV["Developer / Pull Request / CLI"] --> SOURCE["Source repo + commit"]
    SOURCE --> REQUEST["Delivery API / CI trigger"]
    REQUEST --> POLICY["Identity + Authz + Profile + Policy"]
    POLICY --> ORCH["Delivery Orchestrator"]
    ORCH --> RUN["Isolated build runners"]
    RUN --> TEST["Test reports + quality checks"]
    RUN --> PACKAGE["Package / OCI image"]
    PACKAGE --> CHECK["Scan + SBOM + Provenance + Signing"]
    TEST --> GATE["Publish/Release policy gates"]
    CHECK --> GATE
    GATE --> REG["Immutable Artifact Registry"]
    REG --> CAT["Artifact catalog + evidence"]
    CAT --> PROMO["Promotion / Release API"]
    PROMO --> DEPLOY["Deployment controller"]
    DEPLOY --> ENV["staging / production"]
    ENV --> STATUS["Observed runtime / rollout"]
    STATUS --> CAT
~~~

Luồng không bắt buộc một công cụ duy nhất. Runner có thể dùng một hệ thống CI, registry có thể là OCI registry, còn deployment controller là một hệ thống khác. IDP chịu trách nhiệm **gắn chúng thành một hành trình thống nhất**.

### 4.1. Ba lớp trách nhiệm

**Developer-facing:** chọn service/component, source revision, build profile, test targets, artifact type và mục tiêu release trong quyền.

**Platform control plane:** kiểm tra danh tính, policy, xác định template/version, tạo operation, lên lịch runner, thu thập evidence, quyết định publish/eligibility và cung cấp trạng thái.

**Execution plane:** CI runner, build tool, test infrastructure, registry, scanner, signing identity, deploy engine.

Bất kỳ thay đổi từ runner A sang runner B đều cần bảo toàn contract của artifact và bằng chứng; không nhất thiết phải bắt mọi repo đổi workflow.

### 4.2. Những đối tượng logic nên có

~~~mermaid
erDiagram
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ BUILD_REQUEST : requests
    BUILD_PROFILE ||--o{ BUILD_REQUEST : configures
    BUILD_REQUEST ||--o{ BUILD_RUN : starts
    BUILD_RUN ||--o{ TEST_RESULT : produces
    BUILD_RUN ||--o{ ARTIFACT : publishes
    ARTIFACT ||--o{ RELEASE_RECORD : eligible_in
    ARTIFACT ||--o{ ATTESTATION : evidenced_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : used_by
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
~~~

Một artifact có thể được nhiều deployment dùng. Mỗi deployment cần ghi **artifact digest thực tế**, không chỉ tên tag. Mỗi test result cần trỏ về **build run và source revision** mà nó kiểm tra.

## 5. Hợp đồng đầu vào: BuildRequest

Một self-service build request chỉ nên hỏi những gì developer thật sự kiểm soát. Ví dụ:

~~~yaml
# Schema minh hoa idp.example/v1
apiVersion: idp.example/v1
kind: BuildRequest
metadata:
  name: booking-api-build
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildProfileRef: build-profile:go-http-v3
  artifact:
    type: oci-image
    logicalName: booking-api
  tests:
    profile: pull-request-verified
  publish:
    target: internal-registry
~~~

Đây là hợp đồng minh họa. Giá trị commit là placeholder trông giống SHA; trong thực tế server phải kiểm tra commit tồn tại, thuộc repository và có quyền sử dụng. Không cho người dùng gửi đường dẫn runner host hoặc tài khoản registry bất kỳ như một cách né policy.

### 5.1. Bảng trường input và owner

| Thuộc tính | Ai chọn? | Quy tắc |
| --- | --- | --- |
| <code>componentRef</code> | Developer/CI trong phạm vi được phép | Phân giải từ catalog, kiểm tra ownership |
| <code>repositoryRef</code> | Từ component metadata hoặc caller được quyền | Không cho build repository không được phép |
| <code>source.commit</code> | Caller/CI | Bất biến, verified, không chỉ branch name |
| <code>buildProfileRef</code> | Chọn từ các profile được platform hỗ trợ | Có version và capability rõ |
| <code>artifact.type</code> | Theo component/contract | OCI image, binary, package |
| <code>tests.profile</code> | Theo path/quality policy | Không cho giảm gate bắt buộc tùy tiện |
| <code>publish.target</code> | Theo authorization/policy | Registry đã được phê duyệt |
| Builder image, runner pool | Platform | Không lộ quyền admin trong request |
| Registry credential, signing key | Platform | Không nhận plaintext secret |
| Artifact digest, test status | Controller/build system | Read-only observed fields |

Một client có thể đề xuất **thêm test** nhưng không nên được quyền bỏ các policy gate bắt buộc trên branch/commit production mà không có ngoại lệ được phê duyệt.

### 5.2. BuildRequest không đồng nghĩa artifact có thể publish

Request được nhận, nhưng source có thể không build được, tests có thể thất bại hoặc policy từ chối publish. **Accepted**, **Built**, **Tested**, **Published** và **ReleaseEligible** là những mốc khác nhau.

### 5.3. Idempotency và cạnh tranh

Nếu API timeout sau khi nhận yêu cầu, client có thể retry với **idempotency key** và cùng payload để lấy lại operation cũ. Một key cùng payload nhưng thay commit hoặc build profile phải được báo conflict. Chỉ dựa vào commit cũng chưa đủ: cùng source commit với build profile/toolchain khác có thể tạo artifact khác.

## 6. Build profile: nơi platform chuẩn hóa đường đi

Một **build profile** là gói cấu hình, toolchain, quality gates và giới hạn đã được product hóa cho loại workload. Ví dụ <code>go-http-v3</code>, <code>node-service-v2</code> hoặc <code>java-service-v4</code>.

~~~yaml
# Dinh nghia profile gia dinh
apiVersion: idp.example/v1
kind: BuildProfile
metadata:
  id: build-profile-go-http-v3
  name: go-http-v3
spec:
  sourceKinds:
    - git-commit
  build:
    builderImageRef: builder-image:go-toolchain-pinned
    entrypointRef: workflow:go-container-build-v3
    networkProfile: restricted
    runnerClass: standard-isolated
  tests:
    required:
      - format-and-static-check
      - unit-tests
      - dependency-vulnerability-check
    conditional:
      - integration-tests
      - contract-tests
  artifact:
    type: oci-image
    registryRef: registry:internal
    immutability: digest-required
  supplyChain:
    provenanceRequired: true
    sbomRequired: true
    signatureRequired: true
  owner:
    teamRef: team:org-rental/team-platform-delivery
~~~

Profile minh họa không có nghĩa tổ chức nào cũng có đủ từng kiểm soát ngay. Khi giới thiệu gói này, platform phải xác minh thực tế từng bước đã được triển khai; không công bố <code>signatureRequired: true</code> nếu chưa có hệ thống ký và kiểm tra.

### 6.1. Chọn profile thay cho 30 biến pipeline

Nếu developer chỉ cần một Go HTTP service, profile có thể quyết định runner, toolchain policy, cache strategy, standard tests, build cache, registry và quyền xuất bản. Developer được điều chỉnh những điểm cần thiết như package entrypoint hoặc test command trong giới hạn.

**Build profile có version** giúp platform thay đổi implementation có kiểm soát mà không phá mọi repository. Có thể cho các service critical pin version trong cửa sổ hỗ trợ, hoặc dùng channel tương thích có công bố.

### 6.2. Các nhóm workload

| Workload | Điều khác biệt cần hỗ trợ |
| --- | --- |
| HTTP service | Container image, health/readiness contract, API tests |
| Worker/consumer | Container image, message handling tests, idempotency/contract |
| Scheduled job | Batch image, job exit code, data dependency mocks |
| Shared library | Package registry, public API compatibility, package signing |
| CLI/binary | Nhiều OS/architecture, checksums, installation provenance |
| Frontend bundle | Build outputs, cache headers, runtime config, integrity |
| Infrastructure module | Lint, policy/unit tests, module release/registry |
| Database migration bundle | Migration plan, compatibility tests, deploy-order constraints |

Không cố ép tất cả vào một shell script duy nhất. Hãy chuẩn hóa **hợp đồng điều phối** và tạo profile phù hợp nơi khác biệt thực sự cần được quản lý.

## 7. Một pipeline chuẩn từ source đến artifact

~~~mermaid
flowchart TD
    SOURCE["Source commit đã xác định"] --> FETCH["Trusted checkout + dependency resolution"]
    FETCH --> CHECK["Lint / format / static analysis"]
    CHECK --> UNIT["Unit tests"]
    UNIT --> INTEG["Integration / contract tests"]
    INTEG --> BUILD["Compile / Package"]
    BUILD --> SCAN["SCA / vulnerability / license checks"]
    SCAN --> SBOM["Generate SBOM + provenance"]
    SBOM --> SIGN["Sign / attest artifact"]
    SIGN --> GATE{"Policy gates đạt?"}
    GATE -->|"Không"| FAIL["Failed / Blocked + reason"]
    GATE -->|"Có"| PUB["Publish immutable artifact"]
    PUB --> RECORD["Artifact catalog + digest + evidence"]
    RECORD --> PROMO["Release / promotion (riêng)"]
~~~

Thứ tự thực tế có thể tối ưu cho tốc độ; ví dụ unit tests và static checks chạy song song, một số integration tests chạy trên artifact đã build, scanning/SBOM được tạo trước hoặc sau packaging. Cốt lõi là:

- Test evidence phải gắn đúng source/artifact.
- Artifact không được publish là “đã kiểm định” khi kiểm tra bắt buộc chưa đạt.
- Các yêu cầu an toàn không bị bỏ qua vì pipeline chia nhánh.
- Kết quả được tổng hợp bằng một policy gate có giải thích.

### 7.1. Tách fast feedback và full verification

Một pull request nên phản hồi nhanh để developer biết mã có lỗi hay không. Kiểm thử sâu có thể chạy ở giai đoạn khác theo quy tắc:

| Điểm chạm | Kiểm tra gợi ý | Lý do |
| --- | --- | --- |
| Local/pre-commit (tùy chọn) | Format, lint cơ bản, unit tests nhanh | Sửa trước khi đẩy mã |
| PR validation | Compile, unit tests, static analysis, thay đổi dependencies | Phản hồi sớm trước merge |
| Protected-branch build | Full required suite, integration, policy scan | Tạo artifact đủ điều kiện phát hành |
| Release/promotion gate | Verify provenance/signatures, policy, môi trường, approval | Quyết định artifact có được dùng |
| Post-deployment | Smoke tests, health checks, SLO/canary | Xác nhận runtime, không thay thế build tests |

Các mốc là **gợi ý**, không phải bắt buộc mọi tổ chức chạy đúng năm tầng. Với hệ có yêu cầu nghiêm ngặt, nhiều bài kiểm tra cần chạy trước khi artifact được công bố; với nhánh thử nghiệm có thể tối ưu latency nhưng không làm mất guardrail.

### 7.2. Pipeline là đồ thị phụ thuộc, không phải một danh sách tùy ý

Nếu có test sử dụng image đã build, phải ghi rõ image digest được test. Nếu hai workflow độc lập build lại cùng commit, kết quả không nhất thiết có cùng bytes. Nên quyết định **artifact nào được kiểm thử**, **artifact nào được ký**, và bảo đảm đó là thứ cuối cùng được publish/promote.

## 8. Bài toán artifact bất biến

Một artifact tốt cần có **identity** và **integrity** rõ ràng.

### 8.1. Tag, version và digest

| Thành phần | Ý nghĩa | Có nên làm deployment identity? |
| --- | --- | --- |
| Tên artifact/repository | Nhóm artifact logic | Chưa đủ |
| Tag <code>main</code> hoặc <code>latest</code> | Alias có thể di chuyển | Không |
| Tag release <code>v1.4.0</code> | Nhãn phiên bản sản phẩm; có thể bị đẩy lại nếu không khóa | Chưa đủ nếu registry không enforce immutability |
| OCI digest <code>sha256:…</code> | Định danh nội dung image manifest | Phù hợp làm đầu vào deploy sau khi xác thực |
| Artifact record ID | Định danh nội bộ, nối metadata/evidence | Dùng cho catalog, cần map ra digest |
| Source commit | Định danh mã nguồn | Không đủ nếu build inputs khác nhau |

Digest như <code>sha256</code> chứng minh **đối tượng content-addressed** tại registry trùng bytes được tham chiếu, nhưng một digest tự thân **không nói ai đã tạo, có an toàn hay đã qua test**. Cần kết hợp provenance, attestations, policy và xác minh identity của builder.

### 8.2. Nguyên tắc bất biến

1. Publish artifact có digest cố định.
2. Không cho phép thay bytes của một artifact record đã được phê duyệt.
3. Tag có thể là alias thuận tiện, nhưng deployment lưu/resolve digest tại thời điểm xét duyệt.
4. SBOM/provenance/signature phải **ràng buộc đúng digest**.
5. Registry policy cần ngăn overwrite hoặc ít nhất bảo vệ các release tags trong phạm vi cam kết.
6. Retention và garbage collection phải xét các deployment, rollback candidates và bằng chứng liên quan.

### 8.3. Ví dụ ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-01
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  kind: oci-image
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    runRef: build-run:org-rental/build-381
    profileRef: build-profile:go-http-v3
  artifact:
    registryRef: registry:internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    mediaType: application/vnd.oci.image.manifest.v1+json
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Published
  verifiedAt: "2026-12-01T08:30:00Z"
~~~

Các giá trị digest, mediaType và metadata là **dữ liệu ví dụ**. Một hệ thống thật cần kiểm tra object trong registry, các refs bằng identity có thẩm quyền và không cho client tự sửa <code>verifiedAt</code>/<code>phase</code>.

### 8.4. Đa kiến trúc không nên bị bỏ quên

OCI image có thể là một manifest đơn cho một architecture hoặc **image index** trỏ nhiều manifest cho nhiều nền tảng. Nếu build multi-arch, phải xác định **digest nào là artifact phát hành**, kiểm tra đầy đủ những platform được hỗ trợ và liên kết evidence đúng cấp. Không dùng một digest architecture đơn lẻ để đại diện vô điều kiện cho toàn bộ multi-arch index.

## 9. Build once, deploy many: nguyên tắc vận hành

Một anti-pattern là:

~~~text
Commit abc
  → build staging image
  → chạy test staging
  → build lại production image từ branch main
  → deploy production image

Rủi ro: branch, dependency, toolchain, timestamp, base image
và cấu hình build có thể thay đổi giữa hai lần build.
~~~

Hành trình mong muốn:

~~~mermaid
flowchart LR
    SOURCE["Source commit"] --> BUILD["Trusted build + tests"]
    BUILD --> ART["Immutable artifact digest D"]
    ART --> STAGE["Deploy staging: digest D"]
    STAGE --> CHECK["Environment-specific tests"]
    CHECK --> PROMO["Promotion gate"]
    PROMO --> PROD["Deploy production: digest D"]
~~~

Từ staging đến production, **artifact bytes giữ nguyên**. Điều thay đổi là **runtime configuration**, service bindings, secret refs, policies, approvals và deployment intent của môi trường.

### 9.1. Cấu hình nào nên ở runtime?

- Endpoint hoặc logical ref của database/queue.
- Feature flags và những tùy chọn môi trường có kiểm soát.
- Resource limits/replica bounds theo class.
- Workload identity và secret references.
- External domains/route policy theo environment.

Không bake plaintext production secrets vào image; không build lại chỉ vì URL database khác. Nếu một frontend cần config tại build time, cần thiết kế riêng: dùng runtime config an toàn, hoặc thừa nhận các artifact variant khác nhau và công bố rõ rằng **không còn là cùng một artifact qua mọi environment**.

### 9.2. Đừng lẫn release với deploy

Cùng digest có thể được:

- Publish vào registry lúc build.
- Release đủ điều kiện dùng ở staging.
- Promote đủ điều kiện dùng ở production sau kiểm thử/approval.
- Deploy lên production vào thời điểm đã chọn.

Một release record có thể tồn tại mà chưa có deployment; một deployment có thể đã thành công nhưng runtime sau đó bị Degraded. Catalog phải giữ các trạng thái riêng.

## 10. Hợp đồng test: không chỉ “pass/fail”

Kiểm thử phải tạo được **bằng chứng có thể đọc, truy vết và giải thích**. Với mỗi test suite nên lưu:

- Suite ID và test profile version.
- BuildRun và source commit/artifact digest liên quan.
- Loại test, tổng số pass/fail/skip, thời gian chạy.
- Runner/environment và những dependency giả định.
- Test result location, log đã lọc secret, timestamp.
- Condition failure, retry/quarantine nếu có.
- Policy quyết định kết quả có đủ để release không.

### 10.1. Các loại kiểm thử thường dùng

| Loại | Giúp phát hiện | Giới hạn |
| --- | --- | --- |
| **Unit tests** | Logic cục bộ và nhánh xử lý | Không chứng minh tích hợp hệ thống |
| **Static analysis/lint** | Lỗi cấu trúc, style, một số bug patterns | Không thay thế runtime tests |
| **Type checking** | Sai kiểu/hợp đồng compile-time | Không phát hiện mọi lỗi nghiệp vụ |
| **Integration tests** | Tương tác DB, queue, API, dependency | Có thể chậm và phụ thuộc môi trường |
| **Contract tests** | Thỏa thuận producer–consumer/API | Không thay mọi end-to-end flows |
| **Security tests** | Những lỗ hổng/thực hành không an toàn trong phạm vi tool | Không chứng minh toàn hệ thống an toàn |
| **Performance/load tests** | Latency/throughput dưới tải mô phỏng | Kết quả phụ thuộc workload và môi trường |
| **End-to-end tests** | Luồng nghiệp vụ xuyên thành phần | Tốn thời gian và dễ flaky |
| **Artifact verification** | Digest, signature, provenance/SBOM association | Không chứng minh ứng dụng đúng nghiệp vụ |

Một platform nên công bố **test contract theo profile**: bài nào bắt buộc, điều kiện khi nào chạy, có giới hạn thời gian nào và ai được phê duyệt ngoại lệ.

### 10.2. Ví dụ test report

~~~json
{
  "testReportId": "test-booking-381",
  "buildRunId": "build-381",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "profile": "go-http-v3",
  "suites": [
    { "name": "unit", "status": "Passed", "passed": 216, "failed": 0 },
    { "name": "integration", "status": "Passed", "passed": 32, "failed": 0 },
    { "name": "contract", "status": "Passed", "passed": 18, "failed": 0 }
  ],
  "overall": "Passed",
  "reportRef": "test-report:org-rental/booking-api-381"
}
~~~

Đây là số liệu minh họa. Test result đã pass trên commit A không được dùng để bảo đảm artifact từ commit B. Nếu một bài test chạy trên image riêng, phải ghi digest chính xác của image được kiểm thử.

### 10.3. Test flakiness là lỗi sản phẩm delivery

Test lúc pass lúc fail mà không đổi code gây mất niềm tin và khiến developer tìm cách bypass. Nên:

- Phân loại flaky tests bằng lịch sử chạy và evidence.
- Tách lỗi ứng dụng khỏi lỗi runner/dependency.
- Retry có giới hạn và ghi rõ retry count.
- Quarantine có owner, lý do và thời hạn, không âm thầm bỏ toàn bộ gate.
- Đo tỷ lệ flaky theo suite/profile và đưa vào roadmap cải thiện.

Một retry thành công sau lần đầu fail không xóa dấu vết bất ổn; policy cần quyết định cách đánh giá kết quả đó.

## 11. Toolchain, dependency và khả năng tái lập build

**Build reproducibility** là khả năng tái tạo output tương đương trong điều kiện kiểm soát. Đây là một mục tiêu mạnh nhưng không tự xảy ra chỉ vì commit đã được pin.

### 11.1. Những đầu vào cần kiểm soát

| Đầu vào | Rủi ro khi thả nổi | Hướng xử lý |
| --- | --- | --- |
| Source commit | Branch thay đổi khi build | Resolve commit bất biến |
| Toolchain/compiler | Version thay làm output khác | Pin toolchain/profile version |
| Base image | Tag mutable trỏ bytes mới | Resolve/pin digest theo chính sách |
| Dependencies | Range tự cập nhật, mirror không ổn định | Lockfile và integrity verification |
| Build scripts | Tải code tùy ý từ internet | Trusted builder/network policy |
| Timestamps/locale | Build bytes khác nhau | Chuẩn hóa khi yêu cầu reproducibility |
| Build cache | Cache poisoning hoặc stale dependency | Scope và verify keys/integrity |
| Secrets | Rò rỉ vào artifact/log | Inject tạm thời, không ghi vào image |
| External service | Kết quả phụ thuộc thời điểm/network | Mock/pin snapshot hoặc ghi rõ dependency |
| Architecture | Byte outputs khác theo platform | Matrix builds và evidence từng target |

Một build có **lockfile và pinned toolchain** thường ổn định hơn, nhưng chưa chắc byte-identical. Nếu tổ chức yêu cầu reproducible builds, phải có **thử nghiệm tái lập độc lập** và quy tắc so sánh phù hợp.

### 11.2. Cache phải vừa nhanh vừa an toàn

Build cache cải thiện tốc độ, nhưng nếu untrusted PR được ghi vào cache dùng chung của protected branch, có rủi ro nhiễm độc. Nên:

- Phân vùng cache theo trust boundary/tenant/profile.
- Tạo cache key từ lockfile/toolchain/architecture khi thích hợp.
- Giới hạn ghi cache từ untrusted jobs.
- Verify artifact/dependency integrity.
- Cân nhắc TTL và storage cost.
- Có đường chạy **clean build** khi điều tra lỗi.

Cache hit rate cao nhưng build không còn đáng tin **không** phải thành công của platform.

### 11.3. Ephemeral runner và cô lập

Runner nên được xem là môi trường thực thi mã từ repository, có thể chứa code chưa đáng tin. Đối với PR từ nguồn không tin cậy, không cấp secrets của protected environment, signing identity hoặc quyền publish production. Thiết kế runner isolation, network egress, filesystem cleanup và quyền registry theo trust level.

## 12. Supply chain security nằm trong golden path

Một artifact có thể build thành công nhưng không đủ bằng chứng về nguồn gốc hoặc chứa dependency rủi ro. Nền tảng nên tích hợp các kiểm soát chuỗi cung ứng phần mềm **trong luồng mặc định**, không đòi mỗi developer tự lắp công cụ riêng.

### 12.1. Các lớp kiểm soát

1. **Source integrity:** repository/ref được xác minh, protected branch/review policy theo yêu cầu.
2. **Builder identity:** biết hệ thống nào chạy build, với quyền gì.
3. **Dependency integrity:** lockfile, checksums, nguồn package được phê duyệt.
4. **Isolation:** bảo vệ secrets, signing keys, runner và cache.
5. **Scanning:** code/dependency/container/configuration theo policy rủi ro.
6. **SBOM:** danh sách thành phần phần mềm và phiên bản được ghi nhận trong phạm vi tool hỗ trợ.
7. **Provenance:** thông tin source, build profile, builder, inputs và subject digest.
8. **Signing/attestation:** gắn chứng thực có thể kiểm tra với artifact/evidence.
9. **Release admission:** xác minh danh tính và policy trước khi promote/deploy.
10. **Revocation/response:** xử lý khi key, builder hoặc dependency bị phát hiện không đáng tin.

### 12.2. SBOM không phải chứng chỉ “an toàn”

**Software Bill of Materials (SBOM)** giúp biết thành phần nào được đóng vào artifact, từ đó hỗ trợ phân tích lỗ hổng, license và incident. SBOM có thể không đầy đủ với mọi thành phần runtime hoặc build-generated. Nó **không tự chứng minh** code không có lỗ hổng.

Cần ghi tool/version, artifact digest, timestamp và phạm vi SBOM, kiểm tra SBOM có thực sự gắn với artifact release.

### 12.3. Provenance và attestation

Một attestation minh họa:

~~~json
{
  "subject": {
    "name": "services/booking-api",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  },
  "predicate": {
    "sourceRepository": "repository:org-rental/booking-api",
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "buildProfile": "go-http-v3",
    "builderIdentity": "ci-builder:trusted-build-pool",
    "buildRunId": "build-381"
  }
}
~~~

Đây là **minh họa ý tưởng**, không phải một tài liệu attestation hoàn chỉnh theo định dạng tiêu chuẩn. Khi triển khai, dùng một định dạng/chính sách ký đã chọn và xác minh subject digest, issuer/identity của builder, integrity, trust root, thời hạn và ngữ cảnh.

### 12.4. Chữ ký có giá trị khi có verifier

Ký artifact nhưng không kiểm tra khi promote/deploy không đủ tạo bảo vệ. Promotion gate nên xác thực:

- Digest của artifact trùng digest mà signature/attestation đề cập.
- Identity của builder thuộc danh sách được tin cậy.
- Source repository/branch và build profile đáp ứng policy.
- Evidence bắt buộc hiện hữu và hợp lệ.
- Không có revocation hoặc policy conflict đang chặn release.

**Không nên tin chữ ký chỉ vì signature được đính kèm**. Trust policy và verifier mới quyết định có chấp nhận nguồn chứng thực hay không.

## 13. Chất lượng và security gate: minh bạch, không cực đoan

Một gate có thể chặn artifact vì test fail, một dependency nghiêm trọng hoặc thiếu provenance. Nhưng kết quả scan cũng có thể có false positive; cần cơ chế exception **có quản trị**, không cho người dùng sửa trực tiếp kết quả.

### 13.1. Mô hình policy

| Điều kiện | Cách phản ứng minh họa |
| --- | --- |
| Compile/unit tests bắt buộc fail | Build run Failed, không release-eligible |
| Integration/contract tests bắt buộc fail | Block release theo profile |
| Không tạo được SBOM bắt buộc | Block hoặc WaitingForEvidence theo policy |
| Provenance/identity verifier thất bại | Không promote vào protected environment |
| Vulnerability vượt ngưỡng đã phê duyệt | Block, tạo remediation guidance |
| Scanner unavailable tạm thời | Không giả Passed; giữ Unknown hoặc retry có giới hạn |
| License không được phép | Chặn release và yêu cầu thay dependency/exception |
| Flaky suite bị quarantine hợp lệ | Ghi exception, expiry và visibility |
| Artifact có signature nhưng digest khác | Chặn do integrity mismatch |

Không có ngưỡng severity phổ quát đúng cho mọi đội. Nên có risk policy rõ theo environment, service criticality, exploitability, reachability khi có dữ liệu hỗ trợ và thời hạn remediation. **False positive** cần đánh giá; **rủi ro thật** không được bỏ qua chỉ vì developer gặp deadline.

### 13.2. Một error envelope hữu dụng

~~~json
{
  "error": {
    "code": "RELEASE_POLICY_BLOCKED",
    "category": "policy",
    "message": "Artifact chưa đủ điều kiện phát hành production.",
    "retryable": false,
    "violations": [
      {
        "check": "PROVENANCE_VERIFIED",
        "status": "Failed",
        "reason": "UNTRUSTED_BUILDER_IDENTITY"
      }
    ],
    "artifactRef": "artifact:org-rental/artifact-booking-api-01",
    "nextActions": [
      {
        "action": "REBUILD_WITH_APPROVED_PROFILE",
        "label": "Build lại bằng profile đã được phê duyệt"
      }
    ],
    "requestId": "req-release-391"
  }
}
~~~

Response không nên tiết lộ private signing materials hoặc các chi tiết nội bộ nhạy cảm. Developer cần biết **vì sao**, **chủ thể nào chịu trách nhiệm** và **cách sửa**.

### 13.3. Ngoại lệ có giới hạn

Một security exception phải có:

- Artifact/package hoặc phạm vi được áp dụng.
- Lý do và đánh giá tác động.
- Chủ sở hữu rủi ro, người phê duyệt.
- Thời hạn và điều kiện thu hồi.
- Biện pháp giảm thiểu và remediation plan.
- Audit/reassessment khi có build mới hoặc environment mới.

Không cho client gửi <code>securityGatePassed=true</code> để né policy; đó là observed decision của hệ thống có thẩm quyền.

## 14. Phát hành và promotion là một hợp đồng riêng

**Publish** nói artifact đã được lưu với identity và evidence. **Release/promotion** quyết định artifact có được sử dụng cho một phạm vi cụ thể không.

### 14.1. Release eligibility theo environment

Một artifact có thể đủ điều kiện staging nhưng chưa đủ điều kiện production vì còn cần test ở môi trường tương tự production, change approval hoặc kiểm tra supply chain bổ sung.

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseRequest
metadata:
  name: booking-api-release-candidate
spec:
  componentRef: component:org-rental/booking-api
  artifactRef: artifact:org-rental/artifact-booking-api-01
  targetEnvironmentClass: production
  evidence:
    requireArtifactSignature: true
    requireTestProfile: release-verified
  change:
    reason: "Phat hanh booking API"
    approvalPolicyRef: approval-policy:production-standard
~~~

**Không dùng user-provided Boolean** như <code>testsPassed=true</code> làm bằng chứng. Promotion service phải truy dữ liệu test/provenance từ nguồn có thẩm quyền, kiểm tra digest và policy hiện hành.

### 14.2. Một release record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseRecord
metadata:
  id: release-booking-api-2026-12-01
spec:
  componentRef: component:org-rental/booking-api
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  targetEnvironmentClass: production
  approvedEvidenceRefs:
    - test-report:org-rental/booking-api-381
    - provenance:org-rental/booking-api-381
    - signature:org-rental/booking-api-381
  policyVersion: release-policy-v3
status:
  phase: Eligible
  verifiedAt: "2026-12-01T09:00:00Z"
~~~

Một release record Eligible không nghĩa deployment đã bắt đầu, đã hoàn tất hay runtime khỏe. Deployment API vẫn cần authorization, rollout strategy và observed status riêng.

### 14.3. Promotion theo digest

Một chuyển đổi hợp lệ:

~~~text
artifact digest D (được build và kiểm thử)
   ↓ staging promotion & deploy D
smoke/integration tests trên staging
   ↓ production release gate chấp thuận D
production deployment dùng digest D
   ↓ observed revision và health xác nhận
~~~

Nếu registry dùng nhiều vùng hoặc cần mirror, phải bảo đảm bản sao giữ **nội dung và digest tương ứng**, đồng thời provenance/signature còn được xác thực. Không coi “copy image theo tag giống nhau” là bằng chứng hai artifact giống nhau.

## 15. Pipeline template như một sản phẩm có version

Để tái sử dụng thực sự, platform có thể cung cấp **reusable workflows**, pipeline libraries hoặc một orchestration API chung. Template dự án chỉ gắn vào khả năng đó.

### 15.1. Pipeline contract minh họa

~~~yaml
# Pseudocode CI trung lap nha cung cap; khong phai workflow chay truc tiep
pipeline:
  name: standard-service-delivery
  profileRef: build-profile:go-http-v3
  triggers:
    - pull-request
    - protected-branch
  inputs:
    componentRef: component:org-rental/booking-api
    sourceCommit: resolved-by-trusted-ci
  stages:
    - validate-source-and-policy
    - compile-and-unit-tests
    - integration-and-contract-tests
    - package-artifact
    - security-and-dependency-checks
    - generate-sbom-and-provenance
    - sign-and-verify
    - publish-immutable-artifact
  outputs:
    - artifactRecordRef
    - buildRunRef
    - testReportRefs
    - evidenceRefs
~~~

Nền tảng có thể ánh xạ cấu hình này sang engine CI thực tế. Khi có nhiều engine, contract đầu ra phải nhất quán; không bắt portal hiểu YAML của từng vendor.

### 15.2. Template không phải bản sao pipeline bất biến

Khi scaffold một repository, có thể thêm metadata và lời gọi reusable workflow đã pin version. Không nên copy 400 dòng pipeline nội bộ vào từng repo rồi mong mọi người sửa thủ công khi policy thay đổi.

Tuy nhiên nếu workflow version mới thay behavior, cần:

- Công bố changelog và mức tương thích.
- Có giai đoạn hỗ trợ version cũ.
- Contract/integration tests với một tập service đại diện.
- Kênh thông báo cho owner.
- Đường nâng cấp hoặc pin có kiểm soát.
- Cơ chế thu hồi phiên bản có rủi ro.

### 15.3. Không pin các dependency điều khiển CI vào tag mutable tùy ý

Đối với thành phần CI có quyền publish hoặc ký artifact, nên xác minh nguồn và pin version/digest hoặc dùng cơ chế update được quản lý. Một reference như <code>main</code> có thể thay bất kỳ lúc nào; nó không cung cấp tính tái lập và có thể làm tăng rủi ro chuỗi cung ứng.

## 16. Quản lý secret, identity và ranh giới tin cậy của CI

CI thường có quyền nhạy cảm: đọc source, lấy dependency riêng, publish registry, ký artifact và đôi khi deploy. Một pipeline reusable phải **phân tách quyền theo giai đoạn**.

| Giai đoạn | Quyền tối thiểu nên có |
| --- | --- |
| PR validation không tin cậy | Read source/dependencies công khai hoặc được phép; không có production secrets |
| Build từ protected source | Read source và approved dependency sources |
| Test | Truy cập môi trường test có scope và dữ liệu giả |
| Publish | Quyền ghi đúng artifact repository/scope |
| Sign | Workload identity đã xác thực, không lộ signing key |
| Promotion | Quyền kiểm chứng artifact/policy, không mặc định có quyền deploy |
| Deployment | Quyền triển khai tới environment cụ thể, không có admin toàn hạ tầng |

Nếu dùng short-lived credential hoặc workload federation, cần kiểm tra issuer/audience/scope và vòng đời token. Nếu chưa dùng được, phải có chính sách rotation/least privilege và không đưa secret vào logs/artifacts.

### 16.1. Phân biệt trusted và untrusted source

Mã từ PR fork hoặc nguồn chưa được phê duyệt không nên được cấp quyền ký release production hoặc xuất bản vào registry chính. Phải ngăn untrusted code lợi dụng pipeline, cache, artifact upload hoặc reusable workflow để lấy credential của protected branch.

### 16.2. Tài nguyên build có thể là một shared platform resource

Runner pool, build cache và registry có nhiều team sử dụng. Cần quota, rate limit, isolation, cost allocation và support route. Một team build loop vô hạn không được làm nghẽn toàn bộ đội khác. Đó là bài toán **multi-tenancy** của chính sản phẩm delivery.

## 17. Self-service API và trạng thái bất đồng bộ

Build/publish thường không hoàn thành trong một HTTP request. API cần operation ID và trạng thái rõ.

### 17.1. Nhận một build request

~~~http
POST /api/v1/build-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-api-commit-2e7b-profile-v3
Authorization: Bearer <access-token>

{
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "buildProfileRef": "build-profile:go-http-v3"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-build-381

{
  "operationId": "op-build-381",
  "buildRunId": "build-381",
  "phase": "Queued",
  "links": {
    "operation": "/api/v1/operations/op-build-381",
    "build": "/api/v1/build-runs/build-381"
  }
}
~~~

**202 Accepted** không phải artifact đã Published. CI có thể chưa được runner nhận việc.

### 17.2. Vòng đời một build run

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Preparing
    Preparing --> Building
    Building --> Testing
    Testing --> Packaging
    Packaging --> Verifying
    Verifying --> Publishing
    Publishing --> Succeeded
    Queued --> Cancelled
    Preparing --> Failed
    Building --> Failed
    Testing --> Failed
    Packaging --> Failed
    Verifying --> Blocked
    Publishing --> Failed
    Succeeded --> [*]
    Failed --> [*]
    Blocked --> [*]
    Cancelled --> [*]
~~~

Đây là state machine tham khảo. Có thể chạy nhiều stage song song hoặc có trạng thái <code>WaitingForApproval</code>; phải định nghĩa khi nào một build run **terminal** và khi nào tạo operation mới để retry.

### 17.3. Build run response

~~~json
{
  "buildRunId": "build-381",
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "profileRef": "build-profile:go-http-v3",
  "phase": "Succeeded",
  "finishedAt": "2026-12-01T08:30:00Z",
  "artifactRefs": [
    "artifact:org-rental/artifact-booking-api-01"
  ],
  "testReportRefs": [
    "test-report:org-rental/booking-api-381"
  ],
  "evidenceRefs": [
    "provenance:org-rental/booking-api-381",
    "sbom:org-rental/booking-api-381"
  ],
  "error": null
}
~~~

Không cho client tự sửa <code>phase</code>, <code>artifactDigest</code> hoặc <code>verifiedAt</code>; đó là dữ liệu từ controller/runner/registry có thẩm quyền.

### 17.4. Một source có thể có nhiều build run

Hai build run cùng commit có thể khác toolchain, build args hoặc dependencies. Mỗi build có ID và evidence riêng. Không dùng source commit làm **khóa duy nhất** của artifact; cũng không trộn test report từ build A với artifact B nếu không có cơ chế xác minh tương đương được công bố.

## 18. Phân loại lỗi để developer tự xử lý

| Error code minh họa | Nguyên nhân thường gặp | Retry? | Chủ thể xử lý |
| --- | --- | --- | --- |
| <code>INVALID_BUILD_PROFILE</code> | Profile không được hỗ trợ hoặc sai kind | Không trước khi sửa | Developer/platform product |
| <code>SOURCE_REF_UNAUTHORIZED</code> | Caller không có quyền với repo/commit | Không trước khi đổi quyền | Repo/service owner |
| <code>DEPENDENCY_RESOLUTION_FAILED</code> | Dependency không tải được hoặc lockfile sai | Tùy nguyên nhân | Developer hoặc network/registry operator |
| <code>COMPILATION_FAILED</code> | Code không compile | Không trước khi sửa code | Developer |
| <code>TESTS_FAILED</code> | Suite bắt buộc fail | Không trước khi sửa, trừ flaky đã xác minh | Developer |
| <code>RUNNER_CAPACITY_UNAVAILABLE</code> | Pool thiếu tài nguyên | Có điều kiện | Platform |
| <code>RUNNER_ISOLATION_VIOLATION</code> | Job không đáp ứng trust policy | Không | Platform/security |
| <code>REGISTRY_RATE_LIMITED</code> | Registry giới hạn thao tác | Có với backoff | Platform |
| <code>ARTIFACT_PUBLISH_UNKNOWN</code> | Timeout sau publish, kết quả chưa rõ | Chỉ sau đối soát | Platform |
| <code>SBOM_GENERATION_FAILED</code> | Evidence không tạo được | Tùy tool/input | Platform/developer |
| <code>UNTRUSTED_BUILDER_IDENTITY</code> | Provenance verification thất bại | Không cho tới khi có build hợp lệ | Platform/security |
| <code>RELEASE_POLICY_BLOCKED</code> | Artifact không đủ điều kiện release | Không trước khi khắc phục | Theo violation |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Bytes/artifact identity không khớp | Không; cần điều tra | Platform/security |
| <code>OPERATION_CONFLICT</code> | Retry key trùng nhưng payload khác | Không trước khi sửa request | Caller |

### 18.1. Một response lỗi nên có gì?

- <code>code</code> máy đọc được; <code>message</code> dễ hiểu.
- <code>stage</code>, <code>buildRunId</code>, <code>requestId</code>.
- <code>retryable</code> và hướng retry nếu an toàn.
- <code>diagnosticRef</code>/test report/log được lọc secret.
- <code>nextActions</code> như sửa code, kiểm tra dependencies, xin quota, mở ticket.
- Ownership/support route, không yêu cầu developer tự đoán đội nào chịu trách nhiệm.

Một lỗi build không phải lúc nào là lỗi developer. Runner bị đầy, registry mất kết nối hoặc signing service không có quyền thuộc trách nhiệm vận hành platform.

### 18.2. Publish timeout: không tạo record trùng

Nếu registry đã nhận artifact nhưng API mất kết nối, retry mù có thể tạo thêm tag hoặc record không nhất quán. Nên dựa trên operation ID, artifact digest và lookup ở registry để **đối soát trước khi publish lại**. Nếu không xác định được kết quả, trả <code>Unknown</code>/<code>Blocked</code> có lý do, không giả thành công.

## 19. Chính sách promotion và deployment an toàn

Một service đã có image digest D và evidence đầy đủ. Nền tảng có thể:

1. **Validate:** artifact/certificates/evidence khớp digest.
2. **Authorize:** caller/team có quyền promote cho target environment?
3. **Check policy:** class, vulnerabilities, signing identity, change window, quota.
4. **Record:** tạo promotion/release operation có ID, source và decision.
5. **Deploy:** gửi digest D và runtime config đến deployment controller.
6. **Observe:** kiểm tra revision, rollout, health, traffic/canary.
7. **Audit:** ai triển khai, artifact nào, policy version nào và kết quả.

Nếu production yêu cầu phê duyệt, approval chỉ là **một điều kiện**; không thay thế verification. Ngược lại, một artifact đã ký vẫn không tự cấp quyền cho mọi caller triển khai production.

### 19.1. Rollback là triển khai một artifact đã biết

Rollback có thể dùng digest D-cũ đã được lưu lại và vẫn đạt các điều kiện security/policy hiện hành, kèm kiểm tra compatibility và data migration. **Không tự động rollback database schema** chỉ vì image cũ được triển khai lại.

### 19.2. Phân biệt failure của build, promotion và runtime

| Vấn đề | Nằm ở đâu | Hướng xử lý |
| --- | --- | --- |
| Compile fail | Build run | Sửa mã/compile config |
| Unit tests fail | Test stage | Sửa logic/test |
| Signature invalid | Artifact verification/promotion | Điều tra nguồn build/evidence |
| Approval chưa có | Promotion operation | Chờ người có thẩm quyền |
| Image pull fail | Deployment/runtime | Kiểm tra registry access/digest |
| Rollout không khỏe | Deployment health | Canary/rollback/incident |
| Production latency tăng sau deploy | Runtime observability | Điều tra ứng dụng/infra, không sửa lịch sử build |

Một build đã Succeeded không bị đổi thành Failed chỉ vì deployment sau này lỗi. Catalog liên kết đủ các đối tượng để điều tra cả hành trình.

## 20. Vận hành delivery product

IDP không hoàn thành khi template chạy được một lần. Platform cần **vận hành product** qua nhiều team và nhiều năm.

### 20.1. Phân chia trách nhiệm

| Chủ thể | Trách nhiệm |
| --- | --- |
| **Developer / component owner** | Source, tests, dependency choices trong phạm vi cho phép, ứng dụng đúng nghiệp vụ |
| **Build profile owner** | Contract profile, toolchain, quality gates, changelog, support |
| **Runner/platform operator** | Cô lập runner, autoscaling, capacity, cache, network và incidents |
| **Artifact registry operator** | Availability, immutability, retention, replication và access |
| **Security/policy owner** | Supply-chain trust, scan gates, exceptions, approval |
| **Release manager/authorized owner** | Quyết định phát hành trong phạm vi tổ chức |
| **Deployment platform owner** | Runtime apply, rollout status, gating và rollback capability |

Một on-call route nên phân biệt “code không compile” (developer) với “builder image bị lỗi quyền registry” (platform). Platform có thể cung cấp **support diagnostics** thay vì chỉ trả raw CI logs.

### 20.2. Quota và chi phí shared runner

- Concurrent jobs và priority theo tenant/team.
- CPU/memory/time limits của build runners.
- Cache storage quota và retention.
- Artifact size limit và registry bandwidth/storage.
- Build minutes/usage attribution, nếu tổ chức đo.
- Giới hạn retry để tránh vòng lặp tốn chi phí.
- Fair scheduling để team nhiều jobs không chiếm hết pool.

Quota nên phản ánh workload/profile; một build multi-arch nặng có thể được xếp vào runner class riêng. Cần công bố giới hạn và hướng xin quota thay vì để pipeline kẹt vô hạn trong hàng đợi.

### 20.3. Retention và garbage collection

Artifact cũ có thể vẫn được dùng cho deployment đang chạy, rollback, incident forensics hoặc audit. Trước khi GC cần kiểm tra:

1. Còn deployment/release/rollback candidate tham chiếu digest không?
2. Artifact thuộc release class có retention bắt buộc không?
3. SBOM/provenance/signatures cần lưu bao lâu?
4. Có legal hold/compliance hoặc incident đang điều tra không?
5. Nếu xóa, có tombstone/audit và lý do không?
6. Có replica/mirror vẫn giữ artifact và policy nhất quán không?

Không xóa artifact chỉ vì tag branch không còn; digest có thể vẫn được production dùng.

## 21. Quan sát và đo trải nghiệm developer

Một product build–test–release nên đo theo **hành trình từ commit/request tới artifact sử dụng được**, không chỉ “bao nhiêu pipeline xanh”.

| Chỉ số | Định nghĩa tham khảo | Điều phản ánh |
| --- | --- | --- |
| **Time to first feedback** | PR gửi tới kết quả kiểm tra đầu tiên có ích | Trải nghiệm lặp sửa mã |
| **Queue wait time** | Request Accepted tới khi runner bắt đầu | Capacity và công bằng |
| **Build duration** | Bắt đầu build tới kết thúc | Toolchain/cache/profile |
| **Time to verified artifact** | Request tới artifact published, verified | Tốc độ delivery thực |
| **First-attempt success rate** | % build đạt ở lần đầu, theo error category | Chất lượng quy trình |
| **Flaky test rate** | % test có kết quả bất ổn không đổi input | Độ tin cậy tests |
| **Cache hit rate** | % bước đủ điều kiện dùng cache | Hiệu quả performance, cần kèm integrity |
| **Artifact provenance coverage** | % artifact có provenance hợp lệ gắn digest | Tính truy vết |
| **SBOM/signature coverage** | % artifact yêu cầu có evidence hợp lệ | Thực thi supply-chain baseline |
| **Promotion lead time** | Artifact đủ điều kiện tới được phê duyệt | Ma sát release |
| **Policy rejection clarity** | % lỗi có code, field và next action | Khả năng tự giải quyết |
| **Support escalations** | Ticket/100 build hoặc release operations | Gánh nặng platform |
| **Recovery time** | Thời gian xử lý runner/registry failure | Chất lượng vận hành |
| **Developer satisfaction** | Phản hồi sau build/release | Giá trị thực với người dùng |

Không dùng cache hit rate hoặc success rate làm mục tiêu duy nhất; chúng có thể bị cải thiện giả bằng cách bỏ tests hoặc cho phép untrusted cache. Chỉ số phải đi cùng **chất lượng evidence, false-green incidents và security guardrails**.

### 21.1. Phân nhóm dữ liệu

Nên phân theo build profile, source language, component type, environment class, runner pool, tenant và failure category. Một pipeline frontend nhanh không so trực tiếp với build integration-heavy của monorepo nếu không có ngữ cảnh.

### 21.2. Thu phản hồi từ người dùng

Khi pipeline lỗi, hỏi developer liệu họ hiểu lý do, có thể tự sửa không, logs có đủ ngữ cảnh không, thời gian chờ có chấp nhận được không. Các chỉ số kỹ thuật có thể không phản ánh số lần developer phải hỏi một người hiểu hệ thống CI.

## 22. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mỗi repo copy nguyên pipeline | Đứt chuẩn và khó nâng cấp | Reusable workflow/build profile |
| Tag <code>latest</code> làm deployment identity | Không biết artifact thực | Pin digest + artifact record |
| Rebuild cho production | Artifact khác staging | Build once, promote digest |
| Build và test output không cùng identity | Test evidence không có giá trị cho release | Gắn test subject/source/digest |
| CI giữ registry admin credential dài hạn | Khó cô lập và audit | Short-lived scoped identity |
| Untrusted PR có quyền publish/sign | Supply-chain compromise | Ranh giới trust và runner isolation |
| Coi SBOM có nghĩa “secure” | Bỏ qua vulnerability/verification | SBOM + policy + scans + remediation |
| Ký artifact nhưng không verify | Chữ ký không bảo vệ deployment | Enforce verification tại release/admission |
| Chỉ kiểm tra SHA digest | Không biết nguồn/độ tin cậy | Provenance/attestation/trust policy |
| Bỏ qua scanner khi outage và tự đánh Passed | False green | Unknown/Blocked hoặc ngoại lệ có audit |
| Quarantine flaky test vô thời hạn | Bỏ mất kiểm thử quan trọng | Owner/expiry/metric và remediation |
| Một runner pool chung không có quota | Noisy neighbor, chờ lâu | Isolation, fair scheduling, quota |
| Cache dùng chung giữa untrusted và trusted | Rủi ro cache poisoning | Scope/verify/cache policy |
| Chỉ giữ artifacts vài ngày | Không rollback/điều tra được | Retention theo references/policy |
| Không version hóa build profile | Toolchain đổi làm output bất ngờ | Changelog, pins, compatibility tests |
| Coi 202 Accepted là Published | Client deploy artifact chưa tồn tại | Operation/status/conditions |
| Coi build Succeeded là production Ready | Không phát hiện rollout/runtime lỗi | Trạng thái riêng theo cấp |
| Rollback image mà không xét database migration | Dữ liệu không tương thích | Rollback plan có dependency |
| Chỉ đo pipeline màu xanh | Không đo chờ đợi/ma sát | Time to verified artifact, diagnostics |

## 23. Bài thực hành: dựng golden path cho booking-api

**Bối cảnh:** <code>booking-api</code> là HTTP service dùng PostgreSQL, được tạo từ template của IDP. Team rentals muốn một workflow chuẩn: commit → build → unit/integration tests → package OCI image → scan → SBOM/provenance → publish → promote staging → promote production. Nền tảng phục vụ nhiều team, có registry nội bộ và build runner dùng chung.

### 23.1. Bài tập A — Thiết kế hợp đồng

1. Định nghĩa <code>BuildProfile</code> cho service HTTP, gồm version, toolchain, test suites, artifact type, signing/provenance policy và owner.
2. Viết một <code>BuildRequest</code> tham chiếu component, source commit cụ thể và profile.
3. Phân biệt field developer được chọn với field platform-managed như runner pool, registry credentials, signing key và digest.
4. Viết <code>ArtifactRecord</code> gắn source commit, profile, build run, test reports, SBOM và digest.
5. Định nghĩa điều kiện <code>BuildSucceeded</code>, <code>ArtifactPublished</code> và <code>ReleaseEligible</code> là các kết luận **khác nhau**.

### 23.2. Bài tập B — Thiết kế test và supply chain

1. Chọn các bài test bắt buộc tại PR và protected-branch build; giải thích vì sao một số test được chạy ở môi trường riêng.
2. Xác định cách build kiểm soát source, base image, lockfile, toolchain và build cache.
3. Đề xuất cách tách quyền của untrusted PR và trusted release job.
4. Mô tả signing/provenance verifier phải kiểm tra gì trước khi artifact được promote.
5. Viết policy response nếu image có digest đúng nhưng được build từ builder identity chưa được phê duyệt.
6. Thiết kế cơ chế xử lý flaky integration test có owner, thời hạn và audit.

### 23.3. Bài tập C — Release và vận hành

1. Vẽ hành trình **cùng digest** đi qua staging và production.
2. Xác định runtime config/secret nào được gắn vào deployment thay vì bake vào image.
3. Đề xuất rollback strategy khi production không khỏe, lưu ý migration database.
4. Thiết kế API operation trạng thái khi registry timeout sau publish.
5. Lập retention policy cho artifact đang được production sử dụng.
6. Chọn 5 metric để đánh giá tốc độ, khả năng tự sửa lỗi và mức độ tin cậy.

### 23.4. Một phương án tham khảo

**Profile:** <code>go-http-v3</code> pin toolchain theo chuẩn platform, chạy lint, unit, integration/contract tests và dependency scan theo policy; xuất OCI image vào registry nội bộ, yêu cầu provenance/SBOM/signature nếu hạ tầng đã triển khai được.

**Build request:** tham chiếu repository và full commit ID, không chỉ <code>main</code>. Caller có quyền với component nhưng không sở hữu signing identity/registry admin credentials.

**Artifact:** có stable artifact record ID, immutable digest, buildRunRef, test reports và evidence refs; status được controller xác nhận. Tag release chỉ là alias, không thay digest.

**Promotion:** staging và production đều triển khai **digest D**. Promotion kiểm tra signature/provenance, policy và approval. Deployment kiểm tra rollout/health riêng; build Succeeded không đồng nghĩa production Ready.

**Lỗi:** nếu registry timeout, đọc lại artifact theo digest/operation ID trước retry. Nếu builder identity không hợp lệ, chặn release và hướng dẫn rebuild bằng profile được tin cậy.

**Đo lường:** time to first feedback, time to verified artifact, flaky test rate, policy rejection clarity và support escalations theo profile/team.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Build, publish và release có đồng nghĩa không?  
**Đáp án:** Không. Build tạo output, publish lưu artifact, release xác nhận điều kiện sử dụng theo policy.

**Câu 2.** Image tag <code>v1.2.0</code> có mặc nhiên bất biến?  
**Đáp án:** Không. Phải có registry policy; digest là tham chiếu nội dung phù hợp hơn.

**Câu 3.** Cùng source commit, hai build luôn cho cùng digest?  
**Đáp án:** Không chắc. Toolchain, dependencies, base image, timestamps và inputs khác có thể thay output.

**Câu 4.** Một artifact có SBOM thì chắc chắn an toàn?  
**Đáp án:** Không. SBOM giúp kê thành phần, không thay scanner, review, mitigation hoặc kiểm tra code.

**Câu 5.** Artifact đã được ký có cần verify lúc promote không?  
**Đáp án:** Có. Phải xác minh identity, digest và trust policy.

**Câu 6.** Vì sao không cho untrusted PR dùng production registry credential?  
**Đáp án:** Code PR có thể không đáng tin, có thể lấy credential hoặc giả mạo artifact.

**Câu 7.** Tại sao build once–deploy many tốt hơn rebuild production?  
**Đáp án:** Tránh tạo output khác giữa môi trường, giúp cùng artifact đã kiểm chứng được sử dụng.

**Câu 8.** Runtime config environment-specific có làm image phải build lại không?  
**Đáp án:** Không nếu thiết kế config ở runtime. Nếu config chỉ nhúng lúc build, phải công bố artifact variants.

**Câu 9.** Một test pass trên source A có đủ làm evidence cho artifact từ source B?  
**Đáp án:** Không. Evidence phải gắn đúng source/artifact theo contract.

**Câu 10.** Pipeline trả HTTP 202. Có thể deploy ngay không?  
**Đáp án:** Chưa. Cần xác nhận artifact published, verified và release-eligible.

**Câu 11.** Runtime bị lỗi sau deployment có cần đổi build run Succeeded thành Failed?  
**Đáp án:** Không. Build là lịch sử; runtime health và deployment status được theo dõi riêng.

**Câu 12.** Scanner unavailable có thể tự gán Passed để giữ tốc độ?  
**Đáp án:** Không. Trả Unknown/Blocked/retry hoặc ngoại lệ đã phê duyệt và audit.

**Câu 13.** Vì sao cache cần phân vùng theo trust boundary?  
**Đáp án:** Ngăn untrusted jobs ghi nội dung có thể ảnh hưởng protected builds.

**Câu 14.** Một artifact đang chạy production có thể bị xóa vì tag không còn?  
**Đáp án:** Không nên. Retention phải dựa trên deployment/reference và policy.

**Câu 15.** Ai chịu trách nhiệm nếu code compile lỗi và ai chịu trách nhiệm nếu runner pool không có capacity?  
**Đáp án:** Developer sửa lỗi code; platform vận hành runner/capacity, cùng phối hợp khi nguyên nhân chưa rõ.

## 25. Checklist triển khai reusable delivery product

- [ ] Xác định loại workload/artifact được hỗ trợ và owner của sản phẩm delivery.
- [ ] Có build profiles được version hóa, tài liệu hành vi và support route.
- [ ] Build requests xác thực component/repository/commit và quyền caller.
- [ ] Toolchain/base image/dependencies có chính sách pin và integrity.
- [ ] Runner phân vùng trust, secrets và quyền phù hợp.
- [ ] Test suites bắt buộc rõ theo profile/branch/environment.
- [ ] Test evidence gắn đúng source/build run/artifact subject.
- [ ] Artifact record có digest bất biến, owner và metadata truy vết.
- [ ] Registry có permission/immutability/retention policy.
- [ ] SBOM, provenance, signing và verification hoạt động theo chính sách đã công bố.
- [ ] Policy gate không bị bypass bằng Boolean do client tự gửi.
- [ ] Có idempotency, operation status, error codes và diagnostic links.
- [ ] Staging/production promotion sử dụng cùng digest khi contract yêu cầu.
- [ ] Deployment status, rollout và runtime health tách khỏi build status.
- [ ] Có approval, exception, incident và rollback/forward-fix playbook.
- [ ] Có metric về latency, flakiness, queue, security evidence và developer satisfaction.
- [ ] Đã kiểm thử đường lỗi: provider timeout, registry unavailable, scanner failure, untrusted PR, invalid signature và artifact GC.

## 26. Ghi nhớ

Cung cấp quy trình **build, test và phát hành artifact có thể tái sử dụng** không chỉ là tạo một pipeline mẫu. Đó là xây dựng một **năng lực platform có hợp đồng ổn định**: developer yêu cầu build từ source revision đã xác định; hệ thống chọn build profile/runner hợp lệ, chạy các kiểm tra bắt buộc, tạo và xác minh artifact bất biến, lưu evidence rồi cho phép release/promotion trong đúng phạm vi.

Nguyên tắc **build once, promote/deploy the same digest** giúp thu hẹp sự khác biệt giữa staging và production. **Provenance, SBOM, signature và policy verification** bảo vệ chuỗi cung ứng khi được triển khai đúng; **test reports, idempotency, diagnostics và observed status** giúp developer tin kết quả và tự xử lý thất bại. Những kiểm soát đó cần đi kèm isolation, quota, retention, ownership, versioning và support vì runner/registry là tài nguyên dùng chung có tác động lớn.

Khi **service catalog** liên kết source, build, artifact, release và deployment; **template** chỉ gọi reusable workflow; **self-service API** cho biết trạng thái và lỗi rõ; và team platform đo được thời gian tới artifact sử dụng được, IDP đã chuyển từ “mỗi team tự vận hành pipeline” sang **một sản phẩm phân phối phần mềm nội bộ đáng tin cậy**. Đó là nền tảng để các nhóm phát triển đưa thay đổi vào môi trường đúng cách, nhanh hơn mà không tự ý đánh đổi bảo mật và khả năng kiểm chứng.
