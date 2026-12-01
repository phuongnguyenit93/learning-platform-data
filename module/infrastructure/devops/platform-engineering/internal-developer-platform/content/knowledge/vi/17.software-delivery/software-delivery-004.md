# Liên kết commit, kết quả kiểm tra, artifact và cấu hình triển khai

Một quy trình phân phối phần mềm đáng tin cậy cần trả lời được bốn câu hỏi: phần mềm được tạo từ thay đổi mã nguồn nào, thay đổi đó đã vượt qua những kiểm tra nào, artifact nào được tạo ra và artifact đó đang được triển khai với cấu hình nào. Nếu các thông tin này nằm rời rạc trong Git, CI logs, container registry, hệ thống quản lý release và cluster, đội phát triển khó chứng minh một phiên bản đang chạy được tạo ra từ commit đã review và đã qua các kiểm tra cần thiết.

Internal Developer Platform (IDP) có thể kết nối các bước này thành một chuỗi truy vết xuyên suốt. Commit là điểm bắt đầu của thay đổi; pull request và kết quả kiểm tra cung cấp bằng chứng review; build tạo artifact có định danh bất biến; metadata và attestation mô tả nguồn gốc; cấu hình triển khai xác định cách artifact được chạy trong từng môi trường; deployment record xác nhận điều gì đã thực sự được đưa vào vận hành. Khi các liên kết này được lưu có cấu trúc, developer có thể biết một service đang chạy phiên bản nào, vì sao phiên bản được phép phát hành và cách quay lại một release đã biết.

Liên kết commit, kết quả kiểm tra, artifact và cấu hình triển khai không chỉ là thêm một nhãn commit vào image. Cần có định danh ổn định, dữ liệu có thể xác minh, artifact bất biến, quy tắc promotion rõ ràng, phân quyền theo môi trường và cơ chế ghi nhận trạng thái thực tế. Bài học này trình bày cách thiết kế chuỗi đó trong IDP, từ lúc developer tạo commit đến khi release được xác minh ở runtime.

## 1. Chuỗi phân phối phần mềm và nhu cầu truy vết

Một luồng phân phối điển hình có các bước:

1. Developer thay đổi source code và tạo commit.
2. Pull request liên kết commit với yêu cầu thay đổi và reviewer.
3. CI chạy build, unit test, integration test, static analysis và các kiểm tra bảo mật.
4. Build tạo artifact, ví dụ container image, package hoặc binary.
5. Hệ thống ghi metadata về source revision, build environment, dependency và kết quả kiểm tra.
6. Artifact được lưu trong registry hoặc repository có kiểm soát.
7. Release configuration xác định artifact, môi trường đích và các tham số triển khai.
8. CD hoặc GitOps controller triển khai artifact vào môi trường.
9. Runtime verification xác nhận workload đang chạy đúng artifact và cấu hình dự kiến.
10. Hệ thống lưu deployment record để hỗ trợ audit, troubleshooting và rollback.

~~~mermaid
flowchart LR
    A["Commit"] --> B["Pull request và review"]
    B --> C["CI checks"]
    C --> D["Build"]
    D --> E["Artifact bất biến"]
    E --> F["SBOM và provenance"]
    F --> G["Release descriptor"]
    G --> H["Deployment config"]
    H --> I["CD hoặc GitOps"]
    I --> J["Runtime verification"]
    J --> K["Deployment record"]
~~~

Mỗi bước tạo ra dữ liệu khác nhau. Nếu chỉ lưu commit SHA trong container label, hệ thống vẫn chưa biết commit đó đã được review chưa, test nào đã chạy, artifact có bị thay thế không hoặc deployment đang dùng cấu hình nào.

### 1.1. Những câu hỏi truy vết cần trả lời

Một IDP nên hỗ trợ trả lời nhanh:

- Service đang chạy artifact digest nào ở production?
- Artifact đó được build từ repository, branch và commit nào?
- Commit có thuộc pull request đã được review và merge không?
- Những test và policy check nào đã chạy trên source hoặc artifact?
- SBOM và provenance của artifact ở đâu?
- Artifact có chữ ký hợp lệ và được tạo bởi pipeline đáng tin cậy không?
- Cấu hình triển khai nào đã được áp dụng cho môi trường?
- Ai phê duyệt release và ai khởi chạy deployment?
- Deployment bắt đầu và kết thúc lúc nào, kết quả ra sao?
- Có thể xác định release trước đó để rollback không?

Đây là nền tảng cho audit, incident response, software supply chain security và cải thiện tốc độ phân phối.

## 2. Phân biệt các định danh trong chuỗi phân phối

Nhiều lỗi truy vết xuất phát từ việc dùng một định danh thay cho một định danh khác. Mỗi bước cần ID riêng và liên kết rõ ràng.

| Định danh | Đại diện cho | Ví dụ |
|---|---|---|
| Repository ID | Nguồn mã được quản lý | commerce/order-api |
| Commit SHA | Một trạng thái source cụ thể | 40 ký tự hoặc hash tương ứng |
| Pull request ID | Một đề xuất thay đổi | PR 482 |
| Pipeline run ID | Một lần thực thi CI/CD | build-2026-00418 |
| Build ID | Một lần tạo artifact | order-api-build-981 |
| Artifact digest | Nội dung bất biến của artifact | sha256:... |
| Artifact tag | Tên tham chiếu dễ đọc | order-api:1.8.2 |
| Release ID | Một lần phát hành có chủ đích | rel-order-2026-042 |
| Config revision | Phiên bản cấu hình triển khai | commit hoặc revision của config repo |
| Deployment ID | Một lần triển khai vào môi trường | dep-prod-01J... |
| Environment ID | Môi trường đích | env-order-prod |

Commit SHA nhận diện source revision, còn artifact digest nhận diện chính xác nội dung artifact. Hai artifact có thể được build từ cùng commit nhưng khác digest do dependency, toolchain, timestamp hoặc build process khác nhau. Ngược lại, cùng một artifact digest có thể được triển khai nhiều lần ở các môi trường khác nhau.

Artifact tag thuận tiện cho con người nhưng có thể bị di chuyển nếu registry cho phép ghi đè tag. Vì vậy, deployment nên tham chiếu digest thay vì chỉ tham chiếu tag. Tag như 1.8.2 có thể được giữ để tra cứu, còn digest là định danh nội dung được triển khai.

### 2.1. Commit không phải build

Một commit có thể được build nhiều lần:

- Build thử từ developer workstation.
- Build CI trên pull request.
- Build lại sau khi cập nhật runner hoặc dependency.
- Build release từ commit đã merge.

Do đó, không nên chỉ dùng commit SHA làm ID cho mọi build. Pipeline run và build ID giúp phân biệt các lần thực thi. Mỗi build cần ghi lại source revision, builder identity, toolchain, dependency inputs và artifact digest.

### 2.2. Artifact không phải release

Artifact là đầu ra được tạo từ source và build process. Release là quyết định đưa một artifact cụ thể cùng cấu hình tương ứng tới một môi trường hoặc nhóm người dùng.

Một artifact có thể có nhiều release: đầu tiên vào staging, sau đó vào production. Mỗi release có thể dùng cùng digest nhưng có approval, deployment config và deployment ID khác nhau.

### 2.3. Config revision không phải artifact version

Cấu hình triển khai có thể thay đổi mà không build lại ứng dụng. Ví dụ, service tăng replica từ 3 lên 5 hoặc đổi timeout. Vì vậy cần ghi nhận cả artifact digest lẫn config revision. Khi điều tra một sự cố, chỉ biết image digest chưa đủ nếu cấu hình runtime đã thay đổi.

## 3. Gắn commit với pull request và review

Commit là đơn vị thay đổi source. Pull request tập hợp một hoặc nhiều commit, mục đích thay đổi, reviewer, discussion và kết quả kiểm tra. IDP nên lưu liên kết từ service catalog tới repository, từ build tới commit và từ commit tới pull request.

Một commit record hữu ích có thể gồm:

- Repository ID và URL chuẩn.
- Commit SHA đầy đủ.
- Branch hoặc ref tại thời điểm build.
- Author và committer identity theo hệ thống nguồn.
- Commit timestamp.
- Pull request ID và trạng thái merge.
- Base revision và target branch.
- Reviewer và approval evidence.
- Ticket hoặc change request liên quan nếu có.

Không nên chỉ lưu tên branch. Branch là tham chiếu có thể di chuyển; commit SHA mới là định danh chính xác của source revision.

### 3.1. Chỉ build release từ source revision được chấp thuận

CI có thể chạy cho mọi pull request, nhưng artifact dùng cho release cần tuân thủ chính sách branch và review. Một số chính sách thường gặp:

- Pull request phải được merge vào branch được bảo vệ.
- Required reviewers đã phê duyệt.
- Required status checks đều đạt.
- Commit không thay đổi sau lần kiểm tra cuối cùng trước merge.
- Build release sử dụng đúng commit đã merge.
- Không cho phép pipeline dùng source tree chưa được ghi nhận.

Nếu hệ thống nguồn cập nhật commit sau khi check hoàn tất, kết quả check cũ không được tự động coi là bằng chứng cho commit mới. Cần gắn check result với đúng SHA.

### 3.2. Commit metadata trong artifact

Artifact có thể chứa OCI labels hoặc package metadata để giúp tra cứu:

~~~dockerfile
LABEL org.opencontainers.image.source="https://git.example.internal/commerce/order-api"
LABEL org.opencontainers.image.revision="8f31a7c..."
LABEL org.opencontainers.image.version="1.8.2"
LABEL org.opencontainers.image.created="2026-12-01T08:30:00Z"
~~~

Labels hữu ích nhưng không thay thế provenance có thể xác minh. Người có quyền push image có thể ghi bất kỳ label nào. Muốn chứng minh artifact được tạo từ commit nào, cần kết hợp build attestation do builder đáng tin cậy ký và xác minh chữ ký.

## 4. Kết quả kiểm tra và bằng chứng chất lượng

Kết quả kiểm tra phải gắn với đúng source revision hoặc artifact digest mà nó đánh giá. Một dấu tích màu xanh trong giao diện CI không đủ nếu không thể xác định pipeline đã kiểm tra commit nào và bằng tiêu chí nào.

Các nhóm kiểm tra có thể gồm:

| Nhóm | Ví dụ | Thời điểm |
|---|---|---|
| Source validation | Format, lint, type check | Trước hoặc trong build |
| Unit tests | Kiểm thử hàm và module | CI |
| Integration tests | Database, queue, API dependency | CI/test environment |
| Contract tests | Tương thích giữa producer và consumer | CI hoặc pre-release |
| Security analysis | SAST, dependency scan, secret scan | CI |
| Container checks | Image scan, base image policy | Sau build |
| Infrastructure checks | IaC validation, policy scan | Trước apply |
| License/compliance | License allow-list, policy kiểm soát | CI hoặc release gate |
| Performance tests | Load, latency, resource profile | Pre-release hoặc định kỳ |
| Smoke tests | Kiểm tra chức năng cơ bản sau deploy | Sau deployment |

### 4.1. Lưu kết quả kiểm tra có cấu trúc

Mỗi check result nên có:

- Check ID và check type.
- Repository ID, commit SHA hoặc artifact digest được kiểm tra.
- Pipeline run ID.
- Tool name và tool version.
- Policy/rule set version.
- Thời điểm bắt đầu và kết thúc.
- Trạng thái: passed, failed, skipped hoặc inconclusive.
- Summary và link tới report.
- Actor hoặc workload identity thực hiện.

Ví dụ dữ liệu kết quả:

~~~json
{
  "checkId": "check-01J9TEST",
  "subject": {
    "repository": "commerce/order-api",
    "commit": "8f31a7c9d4e1..."
  },
  "pipelineRunId": "build-2026-00418",
  "check": {
    "type": "integration-test",
    "tool": "platform-test-runner",
    "toolVersion": "4.6.1",
    "policyVersion": "test-policy-v3"
  },
  "result": "passed",
  "startedAt": "2026-12-01T08:10:00Z",
  "completedAt": "2026-12-01T08:17:42Z",
  "report": "https://ci.example.internal/runs/build-2026-00418/tests"
}
~~~

Đây là schema minh họa. Hệ thống thực tế cần định nghĩa retention, quyền truy cập report và cách xử lý dữ liệu nhạy cảm trong log.

### 4.2. Không gộp mọi kết quả thành một boolean

Một pipeline có thể có test pass nhưng security scan bị skipped do scanner unavailable. Nếu chỉ ghi checksPassed=true, người đọc không biết bằng chứng nào còn thiếu.

Nên phân biệt:

- Passed: check đã chạy và đạt.
- Failed: check đã chạy và không đạt.
- Skipped: check không chạy theo rule hoặc cấu hình.
- Inconclusive: không thể kết luận, ví dụ hệ thống kiểm tra bị lỗi.
- Not required: policy xác định check không áp dụng.

Release policy có thể yêu cầu một tập check cụ thể phải Passed; các trạng thái Skipped hoặc Inconclusive cần được xử lý theo rule, không tự động xem như đạt.

### 4.3. Source test và artifact test

Unit test thường kiểm tra source hoặc binary trong build. Image scan cần kiểm tra chính image digest sẽ được triển khai. Smoke test sau deploy kiểm tra hành vi ở môi trường thực tế.

Một check trên commit không tự động chứng minh artifact cuối cùng an toàn nếu build process hoặc image packaging thay đổi. Cần gắn từng bằng chứng với subject chính xác mà nó đánh giá.

## 5. Build artifact bất biến

Build pipeline chuyển source thành artifact mà hệ thống triển khai có thể lấy và chạy. Artifact có thể là OCI container image, package, binary, chart, static bundle hoặc manifest package.

Một artifact tốt cần:

- Được tạo bởi pipeline/builder có danh tính xác định.
- Có định danh nội dung bất biến như digest hoặc checksum.
- Được lưu trong registry có quyền truy cập và retention.
- Có metadata liên kết tới source và build.
- Có thể được xác minh trước khi triển khai.
- Không bị thay thế âm thầm sau khi release.

### 5.1. Build once, promote many

Một nguyên tắc quan trọng là build artifact một lần từ source revision đã được chấp thuận, sau đó promote chính artifact đó qua development, staging và production.

Nếu build lại ở mỗi môi trường, artifact production có thể khác artifact đã test ở staging dù cùng commit. Khác biệt có thể đến từ dependency, build argument, toolchain hoặc runner.

Luồng đề xuất:

1. CI build artifact từ commit được chọn.
2. Tạo digest và metadata.
3. Chạy kiểm tra trên artifact.
4. Lưu artifact vào registry.
5. Promotion workflow tham chiếu digest đó.
6. Mỗi môi trường chỉ thay đổi deployment configuration và approval.

~~~mermaid
flowchart TD
    A["Commit được merge"] --> B["Build một lần"]
    B --> C["Artifact digest D"]
    C --> D["Scan, test và attest"]
    D --> E["Deploy development"]
    E --> F["Promote cùng digest D tới staging"]
    F --> G["Approval"]
    G --> H["Promote cùng digest D tới production"]
    H --> I["Verify runtime digest"]
~~~

Không phải mọi hệ thống đều có thể dùng cùng một artifact cho mọi môi trường. Một số frontend build-time values hoặc binary theo kiến trúc cần phân biệt. Khi đó cần ghi rõ biến thể artifact, build inputs và quan hệ giữa các digest; không nên giả định chỉ commit SHA là đủ.

### 5.2. Tag và digest

Tag như latest, stable hoặc 1.8.2 thuận tiện cho người dùng nhưng có thể bị ghi đè. Digest gắn với nội dung chính xác. Deployment nên dùng:

~~~yaml
image: registry.example.internal/commerce/order-api@sha256:0123456789abcdef...
~~~

Catalog và portal có thể hiển thị cả tag và digest, nhưng digest là tham chiếu có thẩm quyền cho deployment.

### 5.3. Multi-architecture image

OCI image index có thể trỏ tới manifest cho nhiều kiến trúc CPU. Digest của index xác định tập manifest đa kiến trúc, còn runtime sẽ chọn manifest phù hợp node. Deployment record nên lưu digest được khai báo và, nếu cần cho điều tra sâu, platform-specific manifest digest thực tế.

## 6. Build provenance và Software Bill of Materials

Provenance mô tả artifact được tạo ra như thế nào và bởi ai. Nó có thể ghi source repository/revision, builder identity, build invocation, build parameters, dependencies và output digest.

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm có trong artifact, ví dụ package, library, version và quan hệ dependency. SBOM hỗ trợ vulnerability response, license review và đánh giá tác động khi một dependency có lỗ hổng.

### 6.1. Provenance

Provenance nên liên kết:

- Source repository và commit SHA.
- Build definition hoặc pipeline revision.
- Builder identity và execution environment.
- Build parameters có ảnh hưởng tới output.
- Dependency inputs và lockfile.
- Artifact name và digest.
- Build timestamp và run ID.

Provenance có giá trị khi được tạo bởi builder đáng tin cậy và được ký hoặc attested. Một file JSON tự tạo bởi ứng dụng không đủ để chứng minh nguồn gốc nếu người tạo có thể tự khai báo mọi thông tin.

### 6.2. SBOM

SBOM nên được gắn với artifact digest cụ thể. Khi một image được rebuild từ cùng commit nhưng dependency thay đổi, SBOM cũng có thể khác.

SBOM có thể được tạo theo các định dạng phổ biến như SPDX hoặc CycloneDX. IDP nên lưu SBOM cùng artifact metadata và hỗ trợ tra cứu theo package/version hoặc digest.

### 6.3. Chữ ký và xác minh

Artifact hoặc attestation có thể được ký bằng hệ thống signing phù hợp. Deployment admission hoặc release controller xác minh:

- Chữ ký hợp lệ.
- Signer identity thuộc danh sách tin cậy.
- Subject digest trùng với artifact đang được yêu cầu.
- Provenance đáp ứng policy.
- SBOM và security evidence có mặt nếu policy yêu cầu.

Không nên chỉ kiểm tra rằng image có chữ ký bất kỳ. Cần kiểm tra ai ký, ký cho digest nào và signer có được phép phát hành service đó hay không.

## 7. Artifact registry và quản lý vòng đời

Registry là nơi lưu artifact và metadata liên quan. IDP cần chuẩn hóa registry theo tổ chức, domain hoặc service, đồng thời áp dụng quyền push/pull và retention.

Các nguyên tắc:

- Chỉ CI identity được phép push release artifact.
- Developer có thể push artifact thử nghiệm vào namespace riêng nếu policy cho phép.
- Production runtime chỉ pull từ registry được tin cậy.
- Artifact đã phát hành không được ghi đè nội dung.
- Digest được giữ trong deployment history.
- Retention không xóa artifact còn được deployment hoặc rollback policy tham chiếu.
- Vulnerability finding có thể được liên kết với digest.

### 7.1. Tách artifact thử nghiệm và artifact phát hành

Artifact từ pull request chưa merge có thể được dùng cho preview environment nhưng không nên tự động có quyền promotion production. Có thể dùng repository namespace hoặc tag convention riêng, nhưng policy vẫn phải dựa trên provenance và source status chứ không chỉ dựa vào tên tag.

### 7.2. Retention và garbage collection

Registry có thể dọn image không được tham chiếu. Tuy nhiên, artifact cần cho rollback, audit hoặc incident response phải được giữ theo thời hạn đã định.

Một artifact có thể được coi là đang được tham chiếu nếu:

- Đang chạy ở một environment.
- Được giữ trong release history còn hiệu lực.
- Là bản rollback được phê duyệt.
- Được legal/security hold.
- Đang được điều tra incident.

Garbage collection nên dựa trên metadata deployment và release, không chỉ dựa vào tuổi của image.

## 8. Tách artifact khỏi deployment configuration

Artifact chứa phần mềm đã build. Deployment configuration mô tả cách chạy artifact trong một môi trường.

Các thông tin thường thuộc deployment configuration:

- Artifact digest.
- Namespace, cluster hoặc target environment.
- Replica count và autoscaling policy.
- CPU/memory requests và limits.
- Runtime environment variables không nhạy cảm.
- Secret references và service bindings.
- Network route, ingress và service exposure.
- Probe, timeout, rollout strategy.
- Feature flags hoặc runtime settings.
- Policy profile và resource quota reference.

Không nên nhúng secret vào release manifest hoặc Git. Cấu hình nhạy cảm cần được tham chiếu từ secret manager và được cấp cho workload theo identity.

### 8.1. Ví dụ deployment configuration

~~~yaml
apiVersion: delivery.platform.example/v1
kind: ApplicationDeployment
metadata:
  serviceId: svc-order
  environmentId: env-order-staging
spec:
  artifact:
    repository: registry.example.internal/commerce/order-api
    digest: sha256:0123456789abcdef...
  source:
    repository: commerce/order-api
    commit: 8f31a7c9d4e1...
  config:
    revision: 4c8d2e1...
    values:
      replicas: 3
      requestTimeout: 2s
      logLevel: info
    secretBindings:
      - name: order-database
        reference: secret://commerce/staging/order-db
  rollout:
    strategy: rolling
    maxUnavailable: 0
    maxSurge: 1
~~~

Ví dụ chỉ minh họa contract. Schema thực tế cần kiểm tra digest format, environment permission, allowed values, secret reference và rollout strategy.

### 8.2. Cấu hình môi trường thay đổi độc lập

Staging và production có thể dùng cùng artifact digest nhưng khác:

- Database endpoint và secret reference.
- Replica count.
- Resource sizing.
- Ingress hostname.
- Feature flag.
- Timeout và concurrency.
- Autoscaling target.

Sự khác biệt cần được review và quản lý như một phần của release. Một cấu hình production sai vẫn có thể gây incident dù artifact đã được test tốt.

## 9. Release descriptor và release manifest

Release descriptor là bản ghi kết hợp artifact, source revision, evidence và deployment configuration để mô tả một release có thể được promote hoặc truy vết.

Một release descriptor có thể gồm:

- Release ID và service ID.
- Artifact digest.
- Source repository và commit.
- Pipeline/build ID.
- Check results và policy decisions.
- SBOM/provenance/signature references.
- Deployment config revision.
- Target environment.
- Approval evidence.
- Change request hoặc ticket.
- Rollout strategy và rollback reference.

Ví dụ:

~~~yaml
apiVersion: delivery.platform.example/v1
kind: Release
metadata:
  id: rel-order-2026-042
  serviceId: svc-order
spec:
  source:
    repository: commerce/order-api
    commit: 8f31a7c9d4e1...
    pullRequest: 482
  build:
    runId: build-2026-00418
    artifact: registry.example.internal/commerce/order-api
    digest: sha256:0123456789abcdef...
  evidence:
    unitTests: passed
    integrationTests: passed
    imageScan: passed
    sbom: sbom://artifacts/order-api/sha256-0123
    provenance: attestation://artifacts/order-api/sha256-0123
    signature: signature://artifacts/order-api/sha256-0123
  deployment:
    configRepository: delivery/order-api-config
    configRevision: 4c8d2e1...
    environment: staging
  approval:
    policyDecision: allowed
~~~

Release descriptor không nhất thiết phải là một file duy nhất. Có thể lưu các record liên kết trong database hoặc hệ thống delivery metadata. Điều quan trọng là dữ liệu có định danh ổn định, có thể truy vấn và không bị sửa mà không có audit.

## 10. Pipeline CI/CD và các điểm kiểm soát

Pipeline nên chia rõ giai đoạn kiểm tra source, build, kiểm tra artifact và deploy. Mỗi stage cần xuất kết quả có cấu trúc và liên kết với subject.

~~~mermaid
flowchart TD
    A["Push hoặc pull request"] --> B["Checkout đúng commit"]
    B --> C["Lint, type check, unit test"]
    C --> D{"Source checks đạt?"}
    D -- "Không" --> X["Fail và lưu evidence"]
    D -- "Có" --> E["Build artifact"]
    E --> F["Tạo digest và SBOM"]
    F --> G["Scan và ký provenance"]
    G --> H{"Artifact policy đạt?"}
    H -- "Không" --> X
    H -- "Có" --> I["Publish registry"]
    I --> J["Tạo release descriptor"]
    J --> K["Deploy preview hoặc development"]
    K --> L["Smoke test và verify"]
    L --> M["Promote staging/production"]
    M --> N["Approval và policy gate"]
    N --> O["Deploy cùng digest"]
    O --> P["Runtime verification và deployment record"]
~~~

### 10.1. CI checks

CI cần checkout đúng commit SHA, cài dependency theo lockfile và chạy các check bắt buộc. Nếu pipeline dùng branch name nhưng branch thay đổi trong lúc job chạy, cần xác nhận source revision thực tế được checkout.

Kết quả cần được ghi với:

- Commit SHA.
- Pipeline run ID.
- Check definitions và versions.
- Toolchain versions.
- Status và report references.

### 10.2. Build

Build cần xác định inputs và builder. Nếu có thể, dùng dependency lockfile, pin action/plugin versions và kiểm soát build environment để tăng tính tái lập.

Build output phải được gắn digest ngay sau khi publish hoặc tính từ nội dung artifact. Không nên sử dụng tag mutable làm khóa chính trong metadata.

### 10.3. Artifact checks

Sau build, chạy scan và kiểm tra policy trên artifact cụ thể. Kết quả scan phải tham chiếu digest. Nếu image được rebuild, scan cũ không tự động áp dụng cho digest mới.

### 10.4. Deployment

Deployment stage lấy artifact theo digest, lấy config revision đã được review và áp dụng vào target environment. Controller cần lưu operation/deployment ID và trạng thái thực tế.

Không nên để deployment pipeline tự build lại image nếu mục tiêu là promote cùng artifact. Nếu có yêu cầu rebuild, phải tạo build mới, digest mới và chạy lại các gate cần thiết.

## 11. Promotion giữa các môi trường

Promotion là quá trình đưa một artifact đã được xác minh sang môi trường có mức rủi ro cao hơn. Promotion không nên chỉ là copy tag hoặc chạy lại build.

Một chuỗi promotion tham khảo:

1. Artifact được build từ commit đã merge.
2. Source checks và artifact checks đạt.
3. Artifact được ký và lưu registry.
4. Deploy development hoặc preview.
5. Smoke/integration test ở môi trường đó đạt.
6. Tạo release candidate với digest và evidence.
7. Promote cùng digest tới staging.
8. Chạy test phù hợp và kiểm tra cấu hình staging.
9. Xin approval production nếu policy yêu cầu.
10. Promote cùng digest tới production và xác minh runtime.

### 11.1. Không promote chỉ bằng tag

Nếu staging dùng tag 1.8.2 và production cũng dùng tag 1.8.2 nhưng registry cho phép tag thay đổi, hai môi trường có thể nhận artifact khác nhau. Promotion phải ghi digest và kiểm tra digest ở đích.

### 11.2. Cấu hình có thể khác nhưng phải được quản lý

Cùng artifact digest không có nghĩa cấu hình phải giống nhau. Production thường có replica, resource, endpoint và secret khác staging. Mỗi config revision cần được review và ghi trong release/deployment record.

### 11.3. Approval theo risk

Không phải mọi release đều cần cùng một số approval. Preview có thể tự động; staging có thể cần test gate; production có thể cần service owner hoặc change approver tùy criticality. Policy cần giải thích rõ điều kiện tự động và điều kiện cần người phê duyệt.

## 12. GitOps và cấu hình triển khai

Trong mô hình GitOps, Git chứa desired state của ứng dụng hoặc môi trường. Controller liên tục so sánh desired state với cluster và reconcile.

Một repository cấu hình triển khai có thể chứa:

~~~text
delivery-config/
  services/
    order-api/
      base/
        deployment.yaml
        service.yaml
      environments/
        development/
          kustomization.yaml
          values.yaml
        staging/
          kustomization.yaml
          values.yaml
        production/
          kustomization.yaml
          values.yaml
~~~

Commit trong delivery config repo là một revision độc lập với commit source repo. Release cần liên kết cả hai:

- Source commit: code nào được build.
- Config commit: cách triển khai artifact ở môi trường.

GitOps controller có thể quan sát config commit, tải artifact digest và apply. Deployment record cần ghi cả config revision và artifact digest thực tế.

### 12.1. Pull-based deployment

GitOps controller thường kéo desired state từ repository thay vì CI push trực tiếp vào cluster. Điều này giúp giới hạn quyền cluster credentials trong CI và tạo audit trail từ Git.

Tuy nhiên, cần kiểm soát ai được merge config repo và controller nào được sync vào môi trường nào. Một config commit có thể gây tác động production nếu branch protection hoặc path ownership không đúng.

### 12.2. Promotion qua config change

Promotion có thể được biểu diễn bằng pull request cập nhật digest trong environment overlay. Pull request này liên kết release ID, test evidence và approval. Khi merge, GitOps controller sync cấu hình và tạo deployment operation.

Không nên chỉ ghi tag mới vào config mà thiếu liên kết release descriptor. Nếu thiếu metadata, sau này khó chứng minh vì sao digest đó được chọn.

## 13. Xác minh deployment thực tế

Desired state và deployment request chưa chứng minh runtime đã chạy đúng artifact. Kubernetes rollout có thể thất bại, pod cũ có thể còn chạy hoặc node có thể chưa pull image mới.

Runtime verification nên kiểm tra:

- Deployment controller đã quan sát config revision dự kiến.
- Workload desired replicas và available replicas.
- Image digest trong pod status hoặc runtime metadata.
- Rollout condition và health check.
- Smoke test hoặc synthetic transaction.
- Service endpoint và traffic routing.
- Error rate, latency và saturation sau deploy.
- Policy/admission result.

Deployment chỉ nên được đánh dấu Succeeded khi các điều kiện cần thiết đã đạt. Nếu request được nhận nhưng rollout chưa xong, trạng thái nên là InProgress hoặc Verifying.

### 13.1. Desired image và image thực tế

Manifest có thể chỉ định digest D1 nhưng pod cũ vẫn đang chạy image D0 trong lúc rollout. IDP cần lấy trạng thái từ runtime API để xác nhận pod mới đã sẵn sàng và digest đúng.

Với workload nhiều replica, cần xác minh toàn bộ replica thuộc rollout hoặc theo tiêu chí rollout đã định. Không nên coi một pod mới chạy là deployment hoàn tất nếu các pod còn lại vẫn chưa cập nhật.

### 13.2. Deployment record

Một deployment record có thể lưu:

- Deployment ID và release ID.
- Service và environment ID.
- Artifact digest.
- Source commit và config revision.
- Actor, approver và pipeline identity.
- Start/end time.
- Rollout strategy.
- Previous deployment ID.
- Result, health checks và failure reason.
- Runtime-observed digest.

Record này tạo lịch sử có thể truy vết và là đầu vào cho change failure analysis, incident response và rollback.

## 14. Rollback và roll-forward

Rollback là đưa service về một release hoặc cấu hình trước đó. Roll-forward là tạo và phát hành một phiên bản mới để sửa lỗi. Cả hai cần dùng dữ liệu release history, không nên đoán tag cũ.

### 14.1. Rollback artifact

Nếu artifact mới gây lỗi, IDP có thể chọn release trước đó đã được xác minh và triển khai lại digest cũ. Cần xác nhận:

- Artifact cũ còn trong registry.
- Signature và provenance vẫn hợp lệ.
- Cấu hình tương thích với artifact cũ.
- Database schema và data migration cho phép quay lại.
- Dependency hoặc API contract chưa bị thay đổi không tương thích.

### 14.2. Rollback cấu hình

Một deployment có thể lỗi do config revision mới dù artifact không đổi. Khi đó rollback config revision có thể phù hợp hơn rollback image.

Release history cần lưu cả digest và config revision để xác định thành phần nào thay đổi. Nếu cả artifact và config đều thay đổi, cần đánh giá riêng từng phần.

### 14.3. Database migration

Rollback ứng dụng không tự động rollback schema database. Migration phá hủy hoặc không tương thích có thể khiến artifact cũ không chạy được.

Nên dùng chiến lược expand-and-contract:

1. Mở rộng schema theo hướng tương thích với cả phiên bản cũ và mới.
2. Deploy code mới có thể đọc/ghi schema chuyển tiếp.
3. Chuyển traffic và xác minh.
4. Chỉ loại bỏ cột hoặc API cũ sau khi consumer đã chuyển hết.

Release descriptor nên tham chiếu migration version và trạng thái migration. Rollback plan phải xét cả ứng dụng, cấu hình và dữ liệu.

## 15. Bảo mật chuỗi cung ứng phần mềm

Liên kết commit, checks và artifact hỗ trợ supply chain security nhưng không thay thế các biện pháp bảo vệ pipeline.

Các nguyên tắc:

- Bảo vệ branch và review rules.
- Pin dependency và CI actions/plugins ở phiên bản hoặc digest phù hợp.
- Hạn chế quyền token của pipeline.
- Tách identity build và deploy.
- Không đưa secret vào source, artifact, log hoặc metadata.
- Ký artifact hoặc attestation bằng identity được quản lý.
- Xác minh signer và provenance trước khi deploy.
- Quét dependency, image và IaC.
- Giữ audit trail của approval và deployment.
- Bảo vệ registry khỏi ghi đè và xóa trái phép.

### 15.1. Build environment là một phần của trust chain

Nếu runner bị chiếm quyền, attacker có thể tạo artifact độc hại dù source commit hợp lệ. Vì vậy cần kiểm soát runner image, isolation giữa job, quyền network, secret exposure và update process.

Build provenance nên ghi builder identity và các inputs quan trọng. Với yêu cầu bảo đảm cao, dùng builder managed hoặc isolated, workload identity ngắn hạn và attestation được ký.

### 15.2. Policy gate

Policy gate có thể từ chối artifact nếu:

- Source không đến từ repository được phép.
- Commit chưa merge hoặc thiếu approval.
- Required checks chưa đạt.
- Artifact digest không khớp provenance.
- Chữ ký không hợp lệ hoặc signer không tin cậy.
- SBOM thiếu hoặc có vulnerability vượt ngưỡng.
- Artifact được build bởi pipeline không được phê duyệt.
- Deployment config vi phạm policy của environment.

Kết quả từ chối cần có rule ID, subject, lý do và hướng xử lý. Ngoại lệ phải có người phê duyệt, phạm vi và thời hạn.

## 16. Truy vấn chuỗi liên kết từ service catalog

Service catalog là điểm vào hữu ích để developer xem lịch sử phân phối của service. Một service record có thể liên kết:

- Repository và default branch.
- Build pipelines và check definitions.
- Artifact repositories.
- Release history.
- Deployment environments.
- Config repositories.
- Owner, on-call và runbook.
- SBOM, provenance và security findings.

Ví dụ, từ trang order-api, developer có thể chọn deployment production để xem digest đang chạy, mở release descriptor, lần theo pipeline run, xem commit và pull request, rồi mở test report và SBOM tương ứng.

Catalog không nên sao chép toàn bộ dữ liệu log hoặc SBOM vào record service. Nó nên lưu ID, URI và metadata cần tìm kiếm, còn nội dung chi tiết được giữ ở hệ thống chuyên trách với quyền phù hợp.

### 16.1. Truy vấn ngược khi có lỗ hổng

Khi một dependency có lỗ hổng, security team cần biết artifact nào chứa package/version đó và đang chạy ở môi trường nào.

Một chuỗi truy vấn:

1. Tìm SBOM chứa package/version bị ảnh hưởng.
2. Lấy artifact digest tương ứng.
3. Tìm release và deployment records tham chiếu digest.
4. Xác định service, environment và owner.
5. Đánh giá exposure và criticality.
6. Tạo remediation request và theo dõi release thay thế.

Nếu SBOM không gắn digest hoặc deployment chỉ lưu tag mutable, việc truy vấn ngược sẽ thiếu độ tin cậy.

## 17. API và dữ liệu cho release traceability

IDP có thể cung cấp API thống nhất để CI, registry webhook, GitOps controller và portal ghi/đọc delivery metadata.

Các thao tác tham khảo:

| API operation | Mục đích |
|---|---|
| Register build | Ghi build ID, source revision và builder |
| Attach check result | Liên kết kết quả kiểm tra với commit hoặc digest |
| Register artifact | Ghi artifact repository, digest và metadata |
| Attach SBOM/provenance | Lưu tham chiếu evidence |
| Create release | Kết hợp artifact, checks và deployment config |
| Request promotion | Yêu cầu đưa release sang môi trường tiếp theo |
| Record approval | Lưu actor, policy decision và thời điểm |
| Record deployment | Lưu operation, config revision và runtime digest |
| Query lineage | Truy vấn từ service, commit, artifact hoặc deployment |

Ví dụ API tạo release:

~~~http
POST /platform/v1/services/svc-order/releases
Content-Type: application/json
Idempotency-Key: release-order-2026-042
~~~

~~~json
{
  "source": {
    "repository": "commerce/order-api",
    "commit": "8f31a7c9d4e1...",
    "pullRequest": 482
  },
  "build": {
    "runId": "build-2026-00418",
    "artifactDigest": "sha256:0123456789abcdef..."
  },
  "evidence": {
    "checks": [
      "check-unit-901",
      "check-integration-902",
      "check-image-scan-903"
    ],
    "sbom": "sbom://artifacts/order-api/sha256-0123",
    "provenance": "attestation://artifacts/order-api/sha256-0123"
  },
  "deploymentConfig": {
    "repository": "delivery/order-api-config",
    "revision": "4c8d2e1..."
  }
}
~~~

API cần xác thực caller, kiểm tra service ownership và xác minh evidence trước khi chấp nhận release. Idempotency giúp client retry khi timeout mà không tạo release record trùng. Release ID được IDP cấp có thể khác idempotency key của request.

### 17.1. API không thay thế xác minh bằng chứng

Một client có thể gửi JSON khai báo checks passed. IDP không nên tin payload chỉ vì nó đến từ pipeline. Cần xác minh caller identity, nguồn evidence, chữ ký hoặc webhook authentication và subject mà evidence tham chiếu.

Đối với deployment, API cần ghi nhận trạng thái từ controller hoặc runtime observer, không chỉ từ request do client tự báo thành công.

## 18. Quyền truy cập và audit

Các vai trò trong chuỗi phân phối có quyền khác nhau:

| Vai trò | Quyền điển hình |
|---|---|
| Developer | Tạo commit, mở pull request, xem check result |
| Reviewer | Review và approve source change |
| CI builder | Đọc source, chạy check, tạo artifact và provenance |
| Security service | Ghi/đọc scan result, policy decision và SBOM |
| Release manager/owner | Yêu cầu promotion hoặc approval theo policy |
| Deployment controller | Đọc release/config, triển khai và ghi runtime status |
| Auditor | Đọc lineage, approval và deployment history |
| Platform administrator | Quản trị policy, integration và retention |

CI builder không nên có quyền deploy production nếu nhiệm vụ chỉ là build. Application developer không mặc nhiên có quyền sửa deployment record hoặc tự khai báo approval của chính mình.

Audit record nên ghi actor/workload identity, action, subject digest/commit, environment, approval, timestamp và kết quả. Không ghi secret hoặc toàn bộ payload nhạy cảm vào audit.

## 19. Ví dụ end-to-end: từ commit tới production

Giả sử team Commerce thay đổi logic tính phí vận chuyển trong order-api.

**Bước 1: Commit.** Developer tạo commit 8f31a7c trên branch feature và mở pull request 482. Pull request liên kết ticket, mô tả thay đổi và reviewer.

**Bước 2: Review và checks.** Reviewer approve. CI chạy lint, unit test, integration test, dependency scan và secret scan. Mỗi kết quả gắn với commit SHA và pipeline run ID. Nếu commit thay đổi, CI chạy lại trên SHA mới.

**Bước 3: Build.** Sau khi merge, release pipeline checkout đúng merge commit, build container image và publish vào registry. Registry trả digest D1.

**Bước 4: Evidence.** Pipeline tạo SBOM cho D1, scan image, tạo provenance ghi source SHA, builder identity và build inputs, rồi ký attestation.

**Bước 5: Release descriptor.** IDP tạo release rel-order-2026-042, liên kết commit, pull request, build run, digest D1, test evidence, SBOM, provenance và chữ ký.

**Bước 6: Development deployment.** GitOps config revision C1 tham chiếu digest D1. Controller triển khai, chạy smoke test và ghi deployment record D-dev.

**Bước 7: Staging promotion.** IDP kiểm tra evidence, staging policy và config revision C2. Cùng digest D1 được promote; không build lại. Integration test và performance smoke test đạt.

**Bước 8: Production approval.** Service owner hoặc change approver xem release descriptor, test results và rollout plan. Policy xác nhận signer, provenance và artifact digest hợp lệ.

**Bước 9: Production deployment.** Config revision C3 tham chiếu D1. Controller rollout theo chiến lược canary, quan sát error rate và latency, sau đó hoàn tất rollout.

**Bước 10: Runtime verification.** IDP xác nhận các pod chạy digest D1, desired replicas đã available, health checks đạt và deployment record D-prod được tạo.

**Bước 11: Điều tra hoặc rollback.** Nếu có incident, operator có thể tra từ D-prod tới release descriptor, commit, pull request, test evidence và config revision C3. Nếu nguyên nhân là artifact, rollback về digest trước; nếu do cấu hình, rollback config revision phù hợp.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Git as Source Control
    participant CI as CI Builder
    participant Reg as Artifact Registry
    participant IDP as IDP Release Service
    participant CD as GitOps/Deployment Controller
    participant Run as Runtime
    Dev->>Git: Commit và pull request
    Git->>CI: Trigger checks theo commit SHA
    CI-->>Git: Review/check status
    Git->>CI: Merge commit trigger release build
    CI->>Reg: Publish artifact
    Reg-->>CI: Artifact digest
    CI->>IDP: Register digest, SBOM và provenance
    IDP->>IDP: Verify policy và tạo release descriptor
    IDP->>CD: Promote release với config revision
    CD->>Run: Deploy artifact digest
    Run-->>CD: Rollout và runtime status
    CD->>IDP: Deployment result và observed digest
    IDP-->>Dev: Release/deployment lineage
~~~

## 20. Metrics cho software delivery traceability

Ngoài các chỉ số delivery truyền thống, IDP cần đo chất lượng và độ đầy đủ của chuỗi truy vết.

| Chỉ số | Cách hiểu |
|---|---|
| Commit-to-artifact traceability | Tỷ lệ artifact có source repository và commit xác định |
| Artifact provenance coverage | Tỷ lệ release artifact có provenance hợp lệ |
| SBOM coverage | Tỷ lệ artifact được phát hành có SBOM |
| Signed artifact ratio | Tỷ lệ artifact production có chữ ký được tin cậy |
| Required check completeness | Tỷ lệ release có đủ evidence theo policy |
| Digest deployment coverage | Tỷ lệ deployment dùng digest thay vì tag mutable |
| Config revision coverage | Tỷ lệ deployment lưu config revision |
| Runtime verification success | Tỷ lệ deployment xác nhận digest và health thực tế |
| Promotion consistency | Tỷ lệ cùng artifact digest được promote qua các môi trường |
| Release lead time | Thời gian từ commit được merge đến production |
| Change failure rate | Tỷ lệ deployment dẫn đến rollback hoặc incident |
| Mean time to restore | Thời gian khôi phục sau deployment failure |

Các chỉ số cần phân tách theo service, team và môi trường. Coverage cao không tự động có nghĩa evidence chất lượng cao; cần kiểm tra cả signer trust, tool version, policy version và tính đầy đủ của subject linkage.

## 21. Những sai lầm thường gặp

- **Chỉ gắn commit SHA vào image label:** không chứng minh commit đã được review hoặc artifact thực sự được build từ commit đó.
- **Dùng tag mutable trong production:** tag có thể trỏ sang digest khác sau khi release.
- **Build lại ở từng môi trường:** artifact production có thể khác artifact đã test ở staging.
- **Gắn test result với branch thay vì commit:** branch di chuyển nên evidence có thể không khớp source thực tế.
- **Chỉ lưu trạng thái pass/fail:** không biết tool version, policy version hoặc report cụ thể.
- **Quét source nhưng không quét artifact:** image cuối có thể chứa package hoặc layer không được kiểm tra.
- **SBOM không gắn digest:** không xác định được inventory thuộc artifact nào.
- **Tin provenance do client tự khai báo:** metadata có thể bị giả mạo nếu không xác minh builder/signature.
- **Dùng một credentials cho build và deploy:** pipeline bị xâm nhập có thể vừa tạo artifact vừa phát hành production.
- **Không lưu config revision:** khó phân biệt lỗi do code hay cấu hình.
- **Coi request deploy là deployment thành công:** runtime có thể chưa chạy digest mới.
- **Rollback chỉ image mà quên config/schema:** phiên bản cũ có thể không tương thích với database hoặc runtime config.
- **Xóa artifact cũ quá sớm:** mất khả năng rollback và điều tra.
- **Catalog chỉ hiển thị link rời rạc:** không thể truy vấn lineage từ service tới commit và deployment.

## 22. Checklist thiết kế chuỗi truy vết

Trước khi đưa một pipeline vào IDP, hãy xác nhận:

- [ ] Repository và service catalog có định danh liên kết ổn định.
- [ ] Build checkout đúng commit SHA.
- [ ] Pull request, reviewer và required checks được ghi nhận.
- [ ] Mỗi pipeline run và build có ID riêng.
- [ ] Artifact được nhận diện bằng digest bất biến.
- [ ] Artifact registry có quyền push/pull và retention phù hợp.
- [ ] Test result gắn với commit hoặc digest được kiểm tra.
- [ ] SBOM được tạo và liên kết với artifact digest.
- [ ] Provenance ghi source, builder, build inputs và output digest.
- [ ] Chữ ký/attestation được xác minh theo signer identity tin cậy.
- [ ] Release descriptor liên kết source, evidence, artifact và config revision.
- [ ] Promotion dùng cùng digest qua các môi trường khi phù hợp.
- [ ] Deployment config được review, version hóa và không chứa secret.
- [ ] Deployment record lưu actor, approval, artifact digest và config revision.
- [ ] Runtime verification xác nhận digest thực tế và health.
- [ ] Rollback plan xét artifact, config và database migration.
- [ ] Catalog hỗ trợ truy vấn lineage theo service, commit, digest và deployment.
- [ ] Audit và retention đáp ứng yêu cầu điều tra, bảo mật và tuân thủ.

## 23. Lộ trình triển khai trong IDP

Đội nền tảng có thể triển khai theo từng giai đoạn:

1. **Chuẩn hóa định danh:** thống nhất service ID, repository ID, commit SHA, pipeline run ID, artifact digest, release ID và deployment ID.
2. **Kết nối source control:** lấy pull request, reviewer, merge status và commit metadata.
3. **Chuẩn hóa CI evidence:** yêu cầu pipeline publish check results có cấu trúc gắn với subject.
4. **Chuẩn hóa artifact registry:** dùng digest bất biến, phân quyền và retention.
5. **Bổ sung SBOM và provenance:** tạo evidence trong build pipeline và xác minh chữ ký.
6. **Tạo release descriptor:** kết hợp source, checks, artifact, evidence và deployment config.
7. **Tách promotion:** promote cùng artifact digest, kiểm soát config revision và approval theo môi trường.
8. **Tích hợp GitOps:** liên kết config commit với release và deployment operation.
9. **Runtime verification:** xác nhận digest thực tế, rollout health và deployment status.
10. **Tích hợp service catalog:** hiển thị lineage và cho phép truy vấn từ service tới commit/artifact/deployment.
11. **Đo lường và cải tiến:** theo dõi evidence coverage, promotion consistency, delivery lead time và change failure.

Nên bắt đầu với một service có pipeline ổn định, triển khai đầy đủ chuỗi từ commit tới production rồi dùng nó làm mẫu. Sau khi contract và metadata ổn định, mở rộng integration cho các service khác và đưa policy gate vào các môi trường có mức rủi ro cao.

## 24. Kết luận

Liên kết commit, kết quả kiểm tra, artifact và cấu hình triển khai tạo ra một chuỗi truy vết giúp IDP biết phần mềm đến từ đâu, đã được kiểm tra như thế nào, artifact nào được phát hành và môi trường đang chạy cấu hình nào. Commit SHA, pipeline run ID, artifact digest, config revision, release ID và deployment ID cần được giữ riêng nhưng liên kết nhất quán.

Build once, promote many giúp giảm khác biệt artifact giữa các môi trường. SBOM, provenance, chữ ký và policy gate cung cấp bằng chứng về thành phần và nguồn gốc artifact. Release descriptor và deployment record kết nối evidence với cấu hình, approval và trạng thái runtime. Khi service catalog có thể truy vấn toàn bộ lineage, developer và đội vận hành có thể phát hành, điều tra và rollback với bằng chứng rõ ràng hơn.
