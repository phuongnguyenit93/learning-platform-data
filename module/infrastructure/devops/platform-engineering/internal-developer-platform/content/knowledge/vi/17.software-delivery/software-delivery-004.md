# Liên kết commit, kết quả kiểm tra, artifact và cấu hình triển khai

Một developer của <code>booking-api</code> hỏi: **“Bản đang chạy ở production được tạo từ commit nào, đã qua những bài kiểm tra nào, được đóng gói thành image nào và thực sự đang dùng cấu hình gì?”** Nếu phải mở repository, hệ thống CI, artifact registry, GitOps repository, CD dashboard và cluster rồi tự ghép các timestamp, Internal Developer Platform (IDP) mới chỉ cung cấp nhiều liên kết rời rạc, chưa tạo được **hành trình phân phối phần mềm có thể truy vết**.

Câu trả lời đáng tin cần một **chuỗi quan hệ có chứng cứ**:

~~~text
Source revision
    → Build run + test evidence
    → Artifact bất biến
    → Release/promotion decision
    → Deployment intent + configuration revision
    → Observed runtime revision và health
~~~

Chuỗi này giúp phát hành đúng artifact đã được kiểm chứng, debug sự cố nhanh hơn, đánh giá thay đổi cấu hình, rollback có kiểm soát và chứng minh các guardrail đã được thực thi. Nó cũng hỗ trợ một use case quan trọng: **cùng artifact digest ở staging và production có thể chạy khác nhau vì cấu hình, quyền, dependency hoặc runtime**. Do đó phải liên kết cả *code* lẫn *configuration*, không chỉ commit và tag image.

Bài thuộc chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, nơi Internal Developer Platform được thiết kế như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai theo golden path, tích hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển.

Các thực thể <code>idp.example/v1</code>, endpoint và policy bên dưới là **ví dụ thiết kế**, không phải chuẩn API chính thức của Git, OCI, Kubernetes, GitOps hay công cụ CI/CD cụ thể.

> **Nguyên tắc:** Một tuyên bố như “production đang chạy code đã qua kiểm thử” chỉ đáng tin khi có liên kết không nhập nhằng từ **source cụ thể**, **test subject**, **artifact bytes**, **cấu hình được chọn**, **quyết định triển khai** tới **trạng thái quan sát thực tế**. Việc các nhãn có cùng tên hoặc cùng timestamp không đủ làm bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa source revision, build run, test result, artifact, release, deployment intent và observed deployment.
2. Thiết kế **lineage graph** liên kết commit, test evidence, digest, configuration revision và runtime observation bằng những ID ổn định.
3. Phân biệt **source commit** với **toàn bộ build inputs**; biết vì sao hai build cùng commit chưa chắc ra cùng artifact.
4. Liên kết kết quả kiểm thử với **đúng subject**: commit, build run, image digest hoặc environment.
5. Áp dụng nguyên tắc **build once, promote/deploy the same artifact** và giải thích những ngoại lệ cần ghi rõ.
6. Theo dõi deployment configuration dưới dạng versioned intent/effective/observed, không lộ plaintext secrets.
7. Thiết kế release manifest/attestation và API phục vụ truy vấn “cái gì đang chạy, từ đâu mà ra?”.
8. Kiểm tra policy, trust, provenance, approval, drift và reconciliation xuyên CI, registry, GitOps và runtime.
9. Xử lý thiếu evidence, sự kiện đến trễ, stale observation, rollback và hotfix.
10. Đề xuất bộ contract tests, truy vấn debug, audit và các chỉ số đo **traceability coverage** cùng trải nghiệm developer.

## 2. Tình huống: hai bản triển khai trông giống nhau

Giả sử component <code>booking-api</code> thuộc service <code>booking</code>, owner <code>team-rentals</code>. Một commit sửa cách xác nhận đơn được merge lên protected branch.

- CI build từ commit C, chạy unit và contract tests.
- CI xuất OCI image có digest D vào registry nội bộ.
- CD deploy D lên staging với cấu hình S.
- Sau khi kiểm tra staging, release service cho phép D sang production với cấu hình P.
- Production hiện có hai replica chạy D, nhưng một biến cấu hình runtime vừa đổi do thay secret reference.

Nếu chỉ trả “Commit C, image tag v1.4.2”, sẽ bỏ sót **khác biệt cấu hình** và liệu các replica thực sự đã nhận giá trị hiệu lực mới hay chưa.

| Lớp | Staging | Production | Có thể giống nhau? |
| --- | --- | --- | --- |
| Source revision | Commit C | Commit C | Có |
| Artifact digest | D | D | Nên giống khi build once |
| Test evidence | Unit, contract của C/D | Dựa trên evidence liên kết D và gate khác | Có bằng chứng chung, nhưng phạm vi test khác |
| Deployment configuration | S | P | Thường khác |
| Secret binding | Staging identity/secret refs | Production identity/secret refs | Thường khác |
| Deployment intent | Release D với S | Release D với P | Hai ý định riêng |
| Observed runtime | Digest và config S đã áp dụng? | Digest và config P đã áp dụng? | Phải quan sát độc lập |
| Health | Staging Ready | Production Ready hoặc Degraded | Độc lập |

**Cùng digest không có nghĩa cùng behavior.** Ngược lại, cùng source commit không có nghĩa cùng digest nếu toolchain, dependencies hoặc packaging khác.

## 3. Bảy loại đối tượng không được trộn làm một

| Đối tượng | Danh tính gợi ý | Câu hỏi chính | Nguồn có thẩm quyền |
| --- | --- | --- | --- |
| **SourceRevision** | Repository ID + commit/tree ref | Đã chọn trạng thái source nào? | Source provider/Git repository |
| **BuildRun** | CI native run ID + platform ID | Ai build với inputs/profile nào? | CI execution engine |
| **TestReport/Evidence** | Report ID + subject refs | Đã kiểm tra cái gì, kết quả gì? | Test runner và evidence store |
| **ArtifactRecord** | Record ID + OCI digest | Bytes nào đã publish? | Registry và verifier |
| **ReleaseRecord** | Release ID + policy revision | Digest nào được chấp thuận cho phạm vi nào? | Release policy/approval |
| **DeploymentIntent** | Deployment ID + desired generation | Environment cần chạy digest/config nào? | GitOps repo hoặc deployment API |
| **DeploymentObservation** | Runtime revision + observation time | Thực tế đang chạy digest/config gì và có khỏe không? | CD controller/runtime |

Cần phân biệt **đối tượng logic** với **lần thực thi**. Service <code>booking-api</code> tồn tại lâu dài; build run là một lần chạy; artifact có thể dùng cho nhiều release; mỗi environment có deployment intent và observed state riêng.

### 3.1. Những ID liên quan

~~~text
componentRef       component:org-rental/booking-api
repositoryRef      repository:org-rental/booking-api
sourceCommit       2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc
buildRunRef        build-run:org-rental/build-381
testReportRef      test-report:org-rental/booking-api-381
artifactRecordRef  artifact:org-rental/booking-api-build-381
artifactDigest     sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
releaseRef         release:org-rental/booking-api-prod-42
deploymentRef      deployment:org-rental/booking-api-production
configRevisionRef  config-revision:org-rental/booking-production-19
~~~

Tất cả là **dữ liệu giả định**. Không dùng chỉ <code>main</code>, <code>latest</code> hay <code>production</code> làm ID bất biến của chuỗi chứng cứ.

### 3.2. Không gộp result và eligibility

<code>BuildSucceeded</code> không đồng nghĩa <code>ArtifactPublished</code>. <code>ArtifactPublished</code> không đồng nghĩa <code>ReleaseEligible</code>. <code>ReleaseEligible</code> không đồng nghĩa <code>DeploymentReady</code>. Chuỗi lineage phải giữ từng kết luận và nguồn riêng.

## 4. Bản đồ lineage: từ commit đến runtime

~~~mermaid
flowchart TD
    SERVICE["Component booking-api"] --> SOURCE["SourceRevision C"]
    SOURCE --> BUILD["BuildRun build-381"]
    PROFILE["BuildProfile go-http-v3"] --> BUILD
    BUILD --> UNIT["Unit test report"]
    BUILD --> CONTRACT["Contract test report"]
    BUILD --> ART["Artifact digest D"]
    UNIT --> EVID["Evidence bundle for D"]
    CONTRACT --> EVID
    ART --> EVID
    EVID --> RELEASE["ReleaseRecord: D eligible for prod"]
    ART --> RELEASE
    RELEASE --> DEP["DeploymentIntent: prod digest D"]
    CONFIG["ConfigurationRevision P"] --> DEP
    DEP --> GIT["GitOps desired revision"]
    GIT --> CD["CD reconciliation"]
    CD --> OBS["Observed digest D + config P + health"]
~~~

Đồ thị cần cho phép đi **xuôi** và **ngược**:

- Từ commit C: build nào? Artifact nào? Những deployment nào đang dùng?
- Từ digest D: ai build, từ source nào, evidence nào và environment nào đã deploy?
- Từ production deployment: desired config revision nào, observed config nào, policy nào chấp thuận?
- Từ test report: test chạy trên source hay artifact nào, kết quả có áp dụng cho release này không?
- Từ sự cố: thay đổi gần nhất nằm ở source, image, config, secret reference hay provider runtime?

### 4.1. Quan hệ một-nhiều là bình thường

Một commit có thể tạo nhiều build runs; một build run có thể xuất nhiều artifacts (image, migration bundle); một digest có thể được promote sang nhiều environment; cùng deployment intent có thể trải qua nhiều observed revisions. Không thiết kế mô hình chỉ cho phép quan hệ một-một.

### 4.2. Quan hệ phải có provenance

Một edge “Artifact D được tạo bởi build-381” nên được ghi từ CI/registry có thẩm quyền, không do developer tự nhập tùy ý vào catalog. Mỗi liên kết quan trọng có thể lưu <code>sourceSystem</code>, <code>verifiedAt</code>, <code>evidenceRef</code> và policy version để hỗ trợ kiểm toán.

## 5. Source revision: commit không phải toàn bộ build input

Git commit mô tả một trạng thái tree và metadata trong repository; nó **chưa bao gồm** mọi đầu vào ảnh hưởng output.

### 5.1. Cần biết ít nhất điều gì?

- Repository canonical ID, commit full ID và ref/branch đã resolve.
- Source identity/trust: protected branch, review, CI trigger.
- Submodules, generated source hoặc những repository phụ thuộc nếu có.
- Build profile, toolchain và runner image version.
- Dependency lockfile và package nguồn ngoài.
- Base image digest nếu build container.
- Build arguments không nhạy cảm, architecture và feature flags build-time.
- Cách lấy secrets (chỉ tham chiếu/chính sách, không lưu giá trị).
- Tài liệu/metadata cho những đầu vào không pin được và giới hạn reproducibility.

### 5.2. Vì sao cùng commit ra hai digest?

| Đầu vào thay đổi | Ví dụ | Tác động |
| --- | --- | --- |
| Toolchain | Compiler được nâng từ patch A lên B | Có thể đổi binary |
| Base image | Tag <code>runtime:stable</code> bị đẩy lại | Lớp image khác |
| Dependency | Range version tự cập nhật | Mã thư viện khác |
| Timestamp/build metadata | Embed thời gian build | Bytes khác dù source giống |
| Architecture | amd64 và arm64 | Artifact khác nhau |
| Build arguments | Feature build-time khác | Hành vi khác |
| Generated code | Generator/version khác | Output khác |
| Runner/network state | Tải tài nguyên không pin | Tính tái lập giảm |

Do đó, **source commit là một mắt xích**, không phải khóa định danh artifact. Muốn truy vết đủ, record build inputs/profile và digest đầu ra.

### 5.3. Protected source không tự chứng minh trusted artifact

Một commit được review vẫn có thể bị build bởi runner không đáng tin hoặc bị publish nhầm. Release policy cần kiểm tra **CI provenance/builder identity** và subject digest, không chỉ branch name.

## 6. BuildRun: bản ghi về một lần thực thi cụ thể

~~~yaml
apiVersion: idp.example/v1
kind: BuildRun
metadata:
  id: build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  execution:
    ciBackendRef: ci-backend:org-rental/enterprise-ci
    nativeRunId: "ci-8742"
    buildProfileRef: build-profile:go-http-v3
    builderIdentityRef: builder:org-rental/trusted-pool
  targets:
    - oci-image
status:
  phase: Succeeded
  startedAt: "2026-12-01T08:00:00Z"
  finishedAt: "2026-12-01T08:13:00Z"
  outputArtifactRefs:
    - artifact:org-rental/booking-api-build-381
  testReportRefs:
    - test-report:org-rental/booking-api-381
~~~

Dữ liệu minh họa. <code>status</code> là observed-only và không được user gửi trong create request để tự gán Succeeded.

### 6.1. Một commit có nhiều build

<code>build-381</code> và <code>build-382</code> có thể dùng cùng commit nhưng builder version, architecture hoặc dependencies khác. Không nên “kế thừa” test report của build-381 cho artifact build-382 trừ khi policy có bằng chứng xác nhận kết quả áp dụng được và kiểm tra subject một cách tường minh.

### 6.2. Không sửa lịch sử build khi runtime lỗi

Một build đã Succeeded hôm qua vẫn Succeeded nếu hôm nay production bị lỗi kết nối database. Deployment observation hoặc incident record phản ánh sự cố mới. Không biến một đối tượng lịch sử thành trạng thái vận hành hiện tại.

### 6.3. Idempotency và native run

Nếu IDP gọi CI qua adapter, cần liên kết <code>operationId</code> và <code>nativeRunId</code>. Timeout sau dispatch không chứng minh CI chưa chạy; phải đối soát theo correlation token/source inputs trước khi retry để tránh build trùng.

## 7. Test evidence: phải biết test thực sự chạy trên cái gì

Một pipeline có thể chạy nhiều kiểm thử ở những điểm khác nhau:

1. **Source-level tests** trên checkout C, như lint và unit tests.
2. **Build-level tests** trên output của build run, như test binary hoặc package.
3. **Artifact-level tests** chạy trực tiếp image digest D.
4. **Environment tests** trên digest D được triển khai với configuration revision P.
5. **Operational checks** kiểm tra health/SLO sau rollout.

Không nên nói “digest D được integration-test” khi integration suite chỉ chạy trên local dev binary **khác** với image D mà không có cơ chế liên kết/khẳng định được công bố.

### 7.1. Mô hình test subject

| Test subject | Ví dụ | Phạm vi chứng minh |
| --- | --- | --- |
| Commit C | Lint, unit tests từ checkout C | Tính đúng đắn phần source được test |
| BuildRun B | Compile, package tests trong B | Build cụ thể hoạt động theo điều kiện đã test |
| Artifact digest D | Smoke tests trực tiếp image D | Artifact D thỏa những điều kiện đã kiểm tra |
| Deployment revision R | Integration tests sau deploy D+P | Hành vi của bản chạy tại environment |
| Dependency contract revision | API/schema/message compatibility | Tương thích theo phạm vi contract |

Test result phải ghi **subject type + subject ID**, không chỉ gắn vào chuỗi “booking-api”.

### 7.2. TestReport minh họa

~~~json
{
  "testReportId": "booking-api-tests-381",
  "buildRunId": "build-381",
  "source": {
    "repositoryRef": "repository:org-rental/booking-api",
    "commit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  },
  "subjects": [
    {
      "type": "BuildRun",
      "ref": "build-run:org-rental/build-381"
    }
  ],
  "testProfileRef": "test-profile:release-verified-v3",
  "suites": [
    {"name": "unit", "status": "Passed", "passed": 216, "failed": 0},
    {"name": "contract", "status": "Passed", "passed": 18, "failed": 0}
  ],
  "overall": "Passed",
  "issuedAt": "2026-12-01T08:12:00Z",
  "evidenceLocationRef": "test-report:org-rental/booking-api-381"
}
~~~

Đây là test report **gắn với build run**, chưa tuyên bố chính các test đó đã chạy trên image digest. Nếu policy yêu cầu kiểm tra image D, cần kết quả khác hoặc attestation đáng tin nối test subject với D.

### 7.3. Flaky tests và retry

Khi retry một test fail rồi pass, cần giữ lịch sử attempts, reason và policy decision. Không xóa attempt fail khỏi evidence để report “toàn xanh”. Quarantine phải có owner, expiry và approval theo rủi ro; không đồng nghĩa suite không còn cần kiểm tra.

## 8. Artifact record: từ build output tới nội dung bất biến

Một OCI image có thể được tham chiếu bằng tag, nhưng tag có thể thay. **Digest** định danh nội dung manifest/index theo giao thức. Nó là mắt xích cần thiết để đối chiếu artifact được test, ký, lưu, promote và deploy.

### 8.1. ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: booking-api-artifact-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  buildRunRef: build-run:org-rental/build-381
  sourceCommit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  artifact:
    type: oci-image
    registryRef: registry:org-rental/internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    sbomRef: sbom:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
status:
  phase: Verified
  lastRegistryVerificationAt: "2026-12-01T08:17:00Z"
~~~

Đây là schema minh họa. Một catalog record ghi <code>Verified</code> cần dựa trên kết quả kiểm tra registry/evidence thực, không phải Boolean người dùng gửi.

### 8.2. Tag và digest khác nhau

~~~text
registry.internal.example/services/booking-api:production
   có thể trỏ D1 hôm nay, D2 ngày mai.

registry.internal.example/services/booking-api@sha256:aaa...
   xác định một manifest/index có digest cụ thể.
~~~

Deployment nên lưu digest được chấp thuận; nếu dùng tag ở giao diện, phải resolve tag→digest và audit mapping ở thời điểm quyết định.

### 8.3. Image đa kiến trúc

OCI image index và từng platform manifest có digest riêng. Nếu phát hành image đa kiến trúc, phải biết deployment reference là index hay manifest; kiểm chứng evidence/trust cho đúng đối tượng và platform. Không lấy test report cho amd64 rồi mặc định mọi arm64 variant đều được test như nhau.

## 9. Provenance nối source, builder và artifact

**Build provenance** nhằm trả lời: artifact digest D được tạo bởi builder nào, từ source nào và với những build inputs/parameters được ghi nhận nào.

~~~mermaid
flowchart LR
    SRC["Source commit C"] --> PROV["Provenance statement"]
    INPUT["Toolchain + build profile"] --> PROV
    BUILDER["Trusted builder identity"] --> PROV
    PROV --> SUB["Subject: artifact digest D"]
    SUB --> RELEASE["Release verifier"]
~~~

Một statement minh họa:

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
    "buildRunId": "build-381",
    "buildProfile": "go-http-v3",
    "builderIdentity": "builder:org-rental/trusted-pool"
  }
}
~~~

Đây là mô hình ý tưởng, **không phải statement hoàn chỉnh theo chuẩn cụ thể**. Trong triển khai thật, nên dùng định dạng attestation được công cụ hỗ trợ và xác minh signature, signer identity, trust root, subject digest cùng build-type constraints.

### 9.1. Chữ ký không thay thế xác minh người ký

Có chữ ký hợp lệ về mật mã nhưng signer không nằm trong trust policy vẫn chưa đủ để promote. Verifier cần biết **ai ký**, **trong ngữ cảnh nào**, **digest nào được ký** và **mức tin cậy nào cho phép**.

### 9.2. SBOM là bằng chứng thành phần, không phải chứng chỉ an toàn

SBOM giúp điều tra dependencies và vulnerability, nhưng không chứng minh phần mềm không có lỗ hổng. Cần gắn SBOM đúng subject digest và ghi tool/version/phạm vi tạo; kết quả scan có thời điểm và có thể thay khi dữ liệu lỗ hổng cập nhật.

### 9.3. Bảo vệ các cạnh của lineage graph

Nếu attacker có thể sửa record “D được build bởi trusted builder”, lineage graph trở thành công cụ tạo bằng chứng giả. Chỉ ingest provenance/evidence từ nguồn đã xác thực, duy trì immutable references, event audit, quyền ghi có scope và kiểm chứng lại khi release.

## 10. Cấu hình triển khai: tại sao commit của ứng dụng chưa đủ?

Một deployment có thể đổi behavior **không cần đổi image**:

- Feature flag thay đổi.
- Database logical binding hoặc endpoint thay.
- Workload identity, permission hoặc network policy đổi.
- Replica/resource limits đổi.
- Env vars/config map được cập nhật.
- Runtime secret reference được rotate.
- Routing, ingress hoặc rollout strategy đổi.
- Service class, policy baseline hoặc admission rule thay.
- Downstream dependency trả dữ liệu hoặc hành vi khác.

Do đó cần một **ConfigurationRevision** hoặc mô hình tương đương cho deployment configuration, có provenance và boundary rõ.

### 10.1. Ba lớp cấu hình

| Lớp | Ví dụ | Chủ thể có quyền |
| --- | --- | --- |
| **Application intent** | Feature mode, logical resource refs, required capabilities | Service owner trong quyền |
| **Platform effective config** | Namespace, IAM binding, placement, policy defaults | Platform control plane/policy |
| **Observed runtime config** | ConfigMap/secret versions đã mount, active env refs, actual replica spec | CD/runtime/controller |

Không nên để developer tự gửi resolved cloud admin credentials vào deployment manifest. Họ khai báo **ý định** và **logical refs**; platform resolve vào hạ tầng theo môi trường/policy.

### 10.2. Cấu hình có thể có nhiều nguồn

Một environment config có thể được tổng hợp từ:

- GitOps repository có commit ID.
- Application config/values file.
- Environment overlays.
- Policy defaults với version.
- Secret manager references/version IDs.
- Service binding claims.
- Feature flag service với targeting/version.
- Rollout profile và runtime admission.

Để trả lời “production đang dùng cấu hình gì”, phải biết **nguồn, version, thứ tự ưu tiên và trạng thái áp dụng**, không chỉ đường dẫn tới một file YAML.

## 11. ConfigurationRevision có version và nguồn gốc

~~~yaml
# Model IDP minh hoa, khong chua plaintext secret
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    gitops:
      repositoryRef: repository:org-rental/deployment-config
      commit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
      path: environments/production/booking-api
    policyRevisionRef: policy:org-rental/workload-prod-v6
    featureFlagSnapshotRef: feature-snapshot:org-rental/booking-prod-22
  runtime:
    replicas: 3
    resourceClass: production-standard
    bindings:
      databaseRef: logical-db:org-rental/booking-production
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
  policy:
    dataClassification: confidential
status:
  phase: Resolved
  resolvedAt: "2026-12-01T09:00:00Z"
~~~

Ví dụ chỉ minh họa **tham chiếu**, không định nghĩa định dạng secret manager. Không đưa plaintext secret hoặc giá trị nhạy cảm vào catalog, event log, attestation công khai hay filename sinh tự động.

### 11.1. ConfigurationRevision không nhất thiết bao gồm secret bytes

Có thể lưu secret reference, version ID hoặc metadata an toàn để phục vụ audit, nhưng không log trực tiếp nội dung bí mật. Khi secret tự rotate, cần xác định **cách biết workload đã dùng version mới** mà không làm lộ giá trị: ví dụ rollout revision, mounted secret version metadata được phép truy cập, controller observation hoặc kết quả health check.

### 11.2. Config fingerprint cần được định nghĩa cẩn thận

Một fingerprint có thể được tính trên **cấu hình đã canonical hóa không chứa secret**, kết hợp version identifiers và policy revisions. Cùng fingerprint chỉ có ý nghĩa khi thuật toán, normalization và phạm vi đầu vào giống nhau.

Nếu các secret values thay nhưng fingerprint không tính secret values, đừng tuyên bố hai runtime “cấu hình giống hệt”. Nên phân biệt:

- <code>declaredConfigRevision</code>: source refs của manifest/config.
- <code>effectiveConfigRevision</code>: policy/default/binding đã resolve.
- <code>observedConfigRevision</code>: trạng thái runtime thực xác nhận.
- <code>secretVersionEvidence</code>: metadata được phép lưu, không chứa bí mật.

## 12. DeploymentIntent liên kết artifact và cấu hình

Một deployment release không nên chỉ nói “chạy image v1.4.2”. Nó cần ràng buộc **digest D**, **configuration revision P** và **environment E**.

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  id: booking-api-prod-deploy-42
  tenant: org-rental
  generation: 4
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRecordRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  releaseRef: release:org-rental/booking-api-prod-42
  rolloutProfileRef: rollout-profile:org-rental/production-http
status:
  phase: Progressing
  observedGeneration: 3
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-production-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: RolloutPending
~~~

Desired generation 4 muốn chạy D+P19; observed generation 3 vẫn ở B+P18. Hệ thống có thể đang phục vụ người dùng ổn định bằng bản cũ, nhưng **không được báo rollout mới đã Ready**.

### 12.1. Truy vết cả source và cấu hình triển khai

Từ record này, portal có thể dẫn tới:

- ArtifactRecord → source commit C, build run và test evidence.
- ConfigurationRevision → GitOps config commit G, policy revision và secret refs.
- ReleaseRecord → approval, risk decision và evidence.
- Observed CD/runtime → digest/config hiện tại, rollout health và timestamp.

Đây là cơ sở cho câu hỏi “lỗi xảy ra sau deploy do code thay hay config thay?”.

### 12.2. Một environment có thể có nhiều deployment revisions

Giữ lịch sử desired/observed theo revision, không ghi đè chỉ còn bản cuối. Lịch sử giúp xác định lúc nào chuyển từ D1/P18 sang D2/P19, ai phê duyệt và phục hồi về đâu khi lỗi.

## 13. Quy tắc release identity: không chỉ version của ứng dụng

Một release có thể được hiểu là **quyết định dùng artifact**; một deployment revision là **artifact + configuration + runtime target**. Hai identity không nên gộp.

### 13.1. Release manifest minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseManifest
metadata:
  id: booking-api-release-42
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/booking-api-381
    provenanceRef: provenance:org-rental/booking-api-381
    signatureRef: signature:org-rental/booking-api-381
  authorization:
    targetEnvironmentClass: production
    releasePolicyVersion: release-policy-v5
    approvalRef: approval:org-rental/production-change-42
status:
  phase: Eligible
  evaluatedAt: "2026-12-01T08:48:00Z"
~~~

Một release đủ điều kiện production **không tự động đã deploy**. Environment-specific config và observed status nằm ở deployment record.

### 13.2. Khi nào đưa config vào release manifest?

Nếu một thay đổi cần **phê duyệt cả artifact và config**, release/change record nên tham chiếu cụ thể tới configuration revision hoặc giới hạn version được phép. Khi đó deployment intent phải đúng phạm vi đã approved. Không lấy approval “D production-eligible” làm quyền triển khai D với bất kỳ config nguy hiểm nào.

### 13.3. Một release có thể có nhiều lần deployment

Cùng artifact D có thể được deploy staging, production region A, production region B ở những thời điểm khác nhau. Mỗi deployment có config, rollout và health riêng; điều đó không cần tạo thêm build/artifact khác.

## 14. Luồng end-to-end tích hợp CI/CD hiện hữu

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant SRC as Source Repository
    participant CI as Existing CI
    participant REG as Artifact Registry
    participant IDP as IDP Catalog/Release
    participant GIT as GitOps Configuration
    participant CD as CD Controller
    participant RUN as Runtime
    Dev->>SRC: Merge commit C
    SRC->>CI: Native build trigger C
    CI->>CI: Tests + build profile
    CI->>REG: Publish artifact digest D
    REG-->>CI: D confirmed
    CI->>IDP: Build run + test reports + provenance D
    IDP->>REG: Verify D and evidence
    Dev->>IDP: Request release D for production
    IDP->>IDP: Policy + approval + artifact trust
    Dev->>GIT: Propose config revision P
    GIT-->>IDP: Approved/merged revision G
    IDP->>GIT: Record/verify desired deployment D + P
    GIT->>CD: Desired manifest revision G
    CD->>RUN: Apply D and P
    RUN-->>CD: Observed digest/config + health
    CD-->>IDP: Runtime observation
    IDP-->>Dev: End-to-end linked delivery view
~~~

Sơ đồ là **minh họa**, không chỉ định thứ tự triển khai ở mọi tổ chức. Một số môi trường dùng CI-driven CD thay vì GitOps; IDP có thể chỉ quan sát native build nếu CI đã được SCM trigger. Trọng tâm là giữ **một nguồn có thẩm quyền thực thi cho từng hành động** và liên kết kết quả.

### 14.1. Không tạo writer cạnh tranh

Nếu GitOps quản lý Deployment, IDP nên đề xuất thay đổi desired source rồi theo dõi reconciliation; không patch cùng image/config trực tiếp ở Kubernetes làm drift ngay sau đó.

### 14.2. Một điểm cần đặc biệt kiểm tra

Khi GitOps PR merged, điều đó mới chứng minh **desired revision được cập nhật**, chưa chứng minh CD đã áp dụng. Observed runtime digest/config phải từ CD/runtime API, không suy ra từ Git.

## 15. Định danh một deployment revision chính xác

Một khóa deploy logic có thể dựa trên:

~~~text
(component ID, environment ID, rollout operation ID)
    → desired artifact digest D
    → desired config revision P
    → desired GitOps revision G
    → observed workload revision(s)
    → observed digest(s) + effective config evidence
~~~

Không dùng chỉ <code>deploymentName=booking-api</code> để xác định bản phát hành. Trong rolling update có thể cùng lúc có nhiều replica/ReplicaSet với digest khác nhau; một Boolean <code>Running</code> không cho biết rollout đã hoàn tất.

### 15.1. Quan sát khi rollout chưa kết thúc

~~~yaml
status:
  phase: Progressing
  observedGeneration: 4
  observed:
    targetDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    readyReplicas: 2
    desiredReplicas: 3
    activeRevisions:
      - digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        replicas: 2
      - digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        replicas: 1
  conditions:
    - type: RolloutComplete
      status: "False"
      reason: PreviousRevisionStillServing
~~~

**Cùng desiredGeneration** không chứng minh mọi replica đã cập nhật. Tùy contract, cần điều kiện replicas, traffic routing, health và timeout rõ ràng.

### 15.2. Trạng thái config cần bằng chứng runtime

Để xác nhận P19 đã được áp dụng, controller có thể dùng rollout revision, deployment spec hash hoặc config version metadata từ một nguồn có thẩm quyền. Với dynamic feature flags hoặc secret rotation không restart workload, cần cơ chế khác. Không tự nhận P19 đã áp dụng chỉ vì P19 được lưu trong catalog.

## 16. Desired, effective và observed trong software delivery

| Lớp | Nội dung | Ví dụ |
| --- | --- | --- |
| **Requested** | Caller muốn deploy artifact/config nào | Deploy D + P19 tới production |
| **Admitted desired** | Đã kiểm tra quyền/schema và ghi yêu cầu | Deployment gen4 |
| **Effective** | Chính sách resolve environment, rollout, quota, workload identity | D + P19 trên target platform hợp lệ |
| **Last-applied** | CD/controller đã gửi những thay đổi gì | Revision G được apply |
| **Observed** | Runtime thực xác nhận gì | D đang ở 2/3 replica, P19 trên revision mới |
| **Ready/health** | Hợp đồng môi trường đã đạt chưa | RolloutComplete=False |
| **Operation result** | Lần triển khai đã kết thúc ra sao | Rollout operation Running |

Không dùng một trường <code>status=success</code> cho tất cả.

### 16.1. Generation và effective revision

Desired spec đổi thì generation có thể tăng. Nhưng policy/rollout class có thể thay mà user spec không đổi, tạo **effective revision** mới. Muốn kết luận đạt policy mới, cần quan sát đúng effective revision, không chỉ <code>observedGeneration==generation</code>.

### 16.2. Khi observation chưa chắc chắn

Nếu CD API timeout, không đủ chứng cứ kết luận digest nào đang chạy. Trả <code>Unknown/Stale</code> với <code>lastObservedAt</code> thay vì giữ green badge không nguồn. **Không biết** khác với **đã chứng minh không đạt**.

## 17. Cấu hình runtime: không đưa secrets vào artifact hoặc evidence

Artifact có thể tái sử dụng giữa staging và production nếu những phần thay theo môi trường được cấu hình ở runtime.

### 17.1. Những gì nên là runtime configuration

- Connection/resource references, không phải hardcoded provider host nếu có abstraction.
- Feature flag profile và target rule references.
- Database/queue binding references.
- Replica, resource limits, timeouts theo class.
- External route/domain và policy liên quan.
- Workload identity.
- Secret manager references và rotation policy.

### 17.2. Những gì cần tránh

- Bake production password/API keys vào container image.
- Ghi plaintext secret vào GitOps commit, artifact label hoặc build provenance.
- Cấp quyền secret production cho PR build chưa tin cậy.
- Tính fingerprint bằng cách log mọi env var có giá trị nhạy cảm.
- Dùng một plaintext secret chung cho nhiều environment/tenant.

### 17.3. Secret rotation cũng là thay đổi có thể cần truy vết

Một image D không đổi, config Git commit cũng không đổi nhưng secret version vừa rotate. Trên portal cần hiển thị điều phù hợp như **secret reference/version applied**, timestamp và trạng thái health, trong phạm vi quyền; không tiết lộ secret bytes.

Một số hệ thống runtime cache secret trong process; đổi secret trong manager chưa chứng minh ứng dụng đã reload. Runbook phải biết cơ chế reload/restart của workload.

## 18. Mối quan hệ giữa GitOps config và release

Nếu dùng GitOps, source of truth cho **desired deployment** thường là repository cấu hình, không phải portal database.

### 18.1. Hai commit khác nhau

- **Application source commit C:** thay code của <code>booking-api</code>.
- **Deployment config commit G:** thay image digest, replica, config/rollout ở environment.

Cả hai phải được lưu; commit G không thay thế commit C. Khi production thay config P18→P19 mà image D giữ nguyên, **application commit vẫn C** nhưng deployment revision mới phải được ghi nhận.

### 18.2. Ví dụ GitOps overlay minh họa

~~~yaml
# YAML vi du cho deployment config, khong phai mot Kubernetes resource hoan chinh
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
artifactRef: artifact:org-rental/booking-api-build-381
artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
configurationRevisionRef: config-revision:org-rental/booking-production-19
rolloutProfileRef: rollout-profile:org-rental/production-http
~~~

Một GitOps controller hoặc render engine cụ thể sẽ chuyển manifest/overlay được phê duyệt thành native runtime resources. Không tự nhận snippet này chạy trực tiếp trên Kubernetes.

### 18.3. Branch protection và approval phải còn hiệu lực

IDP có thể tạo PR/commit ở đúng repository theo quyền, nhưng không bypass CODEOWNERS/required checks/environment approvals bằng token admin chỉ để giảm số click. Self-service là **đường chuẩn được kiểm soát**, không phải đường vòng bảo mật.

## 19. Test evidence và deployment config: hai phạm vi chứng minh

Một artifact D có thể đã qua unit tests và image smoke tests; tuy nhiên tính ổn định trên production còn phụ thuộc config P, dữ liệu và network.

### 19.1. Bộ kiểm tra theo tầng

| Giai đoạn | Subject | Tác dụng |
| --- | --- | --- |
| PR check | Source commit C | Lint, unit, static/contract checks |
| Trusted build | Build run B | Compile/package + required suites |
| Artifact verification | Digest D | Registry integrity, signature/provenance/SBOM |
| Staging rollout | D + config S + environment E | Smoke/integration tests tại staging |
| Production release gate | D + approval/policy | Có quyền dùng D tại production |
| Production rollout | D + config P + environment E | Runtime readiness và canary |
| Continuous monitoring | Observed deployment | SLO, dependency health, incidents |

### 19.2. Đừng suy rằng staging test bao phủ production config

Staging và production có thể khác replica, IAM, data volume và downstream endpoints. Staging test là bằng chứng hữu ích nhưng không khẳng định production P có mọi điều kiện giống hệt. Release policy nên chỉ rõ những khác biệt được chấp nhận và post-deploy checks cần thiết.

### 19.3. Config-only change vẫn cần verification

Đổi một feature flag, resource limit hoặc secret reference có thể ảnh hưởng lớn dù digest D không đổi. Tạo deployment/change record và test/policy tương ứng với **config revision**, không chỉ bỏ qua vì “không có commit code mới”.

## 20. Release policy: quyết định dựa trên chuỗi evidence

Một release gate có thể yêu cầu:

1. Caller có quyền release component vào environment E.
2. Artifact digest D tồn tại trong registry được chấp thuận.
3. D có provenance từ trusted CI và source C hợp lệ.
4. Bắt buộc test suites phù hợp profile đã Passed và subject liên kết đúng.
5. SBOM/vulnerability/license/signature policy theo class đã được đánh giá.
6. Configuration revision P tồn tại, hợp lệ, không chứa plaintext secrets.
7. P đáp ứng environment policy: workload identity, network, data residency, quota.
8. Approval/change window hợp lệ nếu production yêu cầu.
9. Không có security revocation/quarantine đang ngăn D.
10. CD target có capability pull D và áp dụng P theo policy.

### 20.1. Policy decision minh họa

~~~json
{
  "releaseRequestId": "release-request-42",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "decision": "Allowed",
  "policyVersion": "release-policy-v5",
  "evaluatedEvidence": [
    "test-report:org-rental/booking-api-381",
    "provenance:org-rental/booking-api-381",
    "signature:org-rental/booking-api-381"
  ],
  "approvalRef": "approval:org-rental/production-change-42"
}
~~~

Chỉ là representation giả định. Giá trị <code>decision</code> phải do policy authority ghi, không phải client tự gửi.

### 20.2. Khi evidence thiếu

Nếu không tìm thấy test report phù hợp D, release service không nên mặc định “CI run xanh tức là đủ”. Trả <code>Blocked</code> hoặc <code>Unknown</code> phù hợp, nêu missing evidence và next action.

### 20.3. Policy có thể thay sau khi release

Artifact đã từng được chấp thuận có thể không còn đạt sau phát hiện vulnerability hoặc signer revocation. Nên lưu policy version quyết định cũ để audit và có cơ chế reevaluation cho deployment mới/đang chạy, với incident workflow phù hợp.

## 21. Hợp đồng API truy vết theo hai chiều

IDP có thể cung cấp API/portal truy vấn lineage mà không thay thế hệ CI/CD/registry/CD làm executor.

### 21.1. Một số endpoint minh họa

~~~http
GET /api/v1/components/{componentId}/delivery-history
GET /api/v1/build-runs/{buildRunId}
GET /api/v1/artifacts/{artifactRecordId}/lineage
GET /api/v1/artifacts/by-digest/{digest}
GET /api/v1/deployments/{deploymentId}/revision
GET /api/v1/environments/{environmentId}/running-artifacts
POST /api/v1/releases:validate
POST /api/v1/deployments
GET /api/v1/operations/{operationId}
~~~

Endpoint chỉ minh họa mô hình IDP. Các giá trị path có thể cần encode/resolve thay vì đưa thẳng digest chứa dấu hai chấm vào URL, tùy thiết kế API.

### 21.2. Query: “Production đang chạy cái gì?”

~~~http
GET /api/v1/deployments/booking-api-production/revision HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "deploymentId": "booking-api-production",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "desired": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "generation": 4
  },
  "observed": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "generation": 4,
    "readyReplicas": 3,
    "desiredReplicas": 3,
    "observedAt": "2026-12-01T09:16:00Z"
  },
  "lineage": {
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "buildRunRef": "build-run:org-rental/build-381",
    "artifactRef": "artifact:org-rental/booking-api-build-381",
    "releaseRef": "release:org-rental/booking-api-prod-42",
    "testReportRefs": ["test-report:org-rental/booking-api-381"]
  },
  "conditions": [
    {"type": "DesiredRevisionApplied", "status": "True"},
    {"type": "RolloutReady", "status": "True"}
  ]
}
~~~

Đây là ví dụ khi đủ bằng chứng. Trong thực tế, nếu không thể xác minh observed config revision, **không** được điền bằng desired revision để response trông đẹp.

### 21.3. Query ngược: một digest đang ở đâu?

API có thể liệt kê các deployment/environment hiện dùng D và bản ghi lịch sử tương ứng, nhưng phải tuân thủ tenant/data visibility. Biết digest không tự cấp quyền xem production config hoặc bí mật của team khác.

## 22. Self-service API ghi yêu cầu, không cho giả evidence

Một deployment request có thể:

~~~http
POST /api/v1/deployments HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-prod-deploy-42
Authorization: Bearer <access-token>

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-http"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-deploy-42

{
  "operationId": "op-deploy-42",
  "deploymentId": "booking-api-production",
  "phase": "Accepted",
  "links": {
    "operation": "/api/v1/operations/op-deploy-42"
  }
}
~~~

**HTTP 202 không chứng minh rollout đã xảy ra.** API phải kiểm tra quyền, resolve refs và policy; workflow gửi intent vào CI/CD/GitOps theo authority đã chọn; controller quan sát lại runtime.

### 22.1. Những field không được client tự đặt

- <code>testsPassed</code>.
- <code>artifactVerified</code>.
- <code>provenanceTrusted</code>.
- <code>observedGeneration</code>.
- <code>runtimeReady</code>.
- <code>approvalGranted</code>.
- <code>deploymentSucceeded</code>.

Đây là những kết luận của nguồn có thẩm quyền, không phải thông tin đầu vào self-service.

### 22.2. Phòng chống sửa đích giữa kiểm tra và sử dụng

Một release service có thể kiểm tra tag trỏ D nhưng runtime sau đó pull tag đã chuyển sang D2. Nên giữ digest đã resolve và dùng digest trong deployment. Nếu config ref là alias mutable, phải pin revision/ETag hoặc dùng optimistic concurrency để tránh người khác đổi config sau approval.

## 23. Truy vết theo event nhưng không phụ thuộc hoàn toàn vào event

CI, registry và CD có thể gửi webhook/status events. Event hữu ích cho cập nhật nhanh nhưng có thể **mất, trùng hoặc đến lệch thứ tự**.

### 23.1. Event envelope minh họa

~~~json
{
  "eventId": "event-delivery-381",
  "eventType": "ArtifactPublished",
  "sourceSystem": "enterprise-ci",
  "occurredAt": "2026-12-01T08:17:00Z",
  "operationId": "op-build-381",
  "nativeRunId": "ci-8742",
  "componentRef": "component:org-rental/booking-api",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "evidenceRefs": [
    "provenance:org-rental/booking-api-381"
  ]
}
~~~

Sự kiện phải được **xác thực sender**, đối chiếu tenant/component mapping, kiểm tra event id/replay và giới hạn payload. Không nhận một event không tin cậy tự gán <code>ProductionReady=True</code> cho environment.

### 23.2. Idempotent ingestion

- Cùng <code>eventId</code> đến nhiều lần không tạo thêm artifact record.
- Event cũ không ghi đè observed generation mới.
- Nếu <code>BuildSucceeded</code> đến trước <code>BuildRunning</code>, không chuyển terminal về Running.
- Khi event không chứa đủ evidence, adapter truy hệ thống nguồn thay vì tự suy diễn.
- Reconciliation định kỳ đối soát CI runs, registry digests, GitOps desired và CD observed.

### 23.3. Last observed và freshness

Catalog projection phải ghi <code>sourceSystem</code>, <code>lastObservedAt</code> và condition stale/unknown nếu cần. Một deployment “green” trên trang portal nhưng không đọc được CD suốt nhiều giờ không thể được mô tả là realtime.

## 24. Lineage graph và service catalog

Service catalog là nơi developer biết component thuộc ai, nằm trong system nào và được phát hành qua pipeline nào.

~~~mermaid
erDiagram
    SYSTEM ||--o{ SERVICE : contains
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ SOURCE_REVISION : built_from
    SOURCE_REVISION ||--o{ BUILD_RUN : triggers
    BUILD_RUN ||--o{ TEST_REPORT : reports
    BUILD_RUN ||--o{ ARTIFACT_RECORD : produces
    ARTIFACT_RECORD ||--o{ RELEASE_RECORD : authorized_by
    RELEASE_RECORD ||--o{ DEPLOYMENT_INTENT : used_by
    CONFIG_REVISION ||--o{ DEPLOYMENT_INTENT : configures
    ENVIRONMENT ||--o{ DEPLOYMENT_INTENT : hosts
    DEPLOYMENT_INTENT ||--o{ RUNTIME_OBSERVATION : observed_as
~~~

### 24.1. Stable IDs và ref integrity

Catalog nên dùng canonical IDs cho component, repo, team, environment, artifact và deployment. URL hoặc display name có thể đổi; không dùng tên email cá nhân làm ID ownership.

Nếu một ref không resolve được, không tự tạo owner hoặc chuyển component sang team platform để tiếp tục deploy. Trả lỗi rõ <code>REFERENCE_NOT_RESOLVED</code> hoặc workflow review.

### 24.2. Chủ sở hữu từng edge

| Quan hệ | Nguồn đề xuất |
| --- | --- |
| Component → repository | Catalog/repository integration được kiểm chứng |
| Repository → source commit | Source provider |
| Commit → BuildRun | CI provider/trigger records |
| BuildRun → tests | Trusted test runner/evidence store |
| BuildRun → artifact | CI + registry verification |
| Artifact → release approval | Release policy authority |
| Deployment → config revision | GitOps/deployment controller |
| Deployment → observed digest | Runtime/CD observer |

Khi edge bị stale hoặc contradictory, cần hiển thị trạng thái chẩn đoán; không ghi đè nguồn gốc bằng link do người dùng tự khai không được kiểm chứng.

## 25. Versioning của schema, policy và cấu hình

Có nhiều từ “version” nhưng không cùng nghĩa:

| Version | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Source commit | Trạng thái mã nguồn ứng dụng | Commit C |
| Build profile version | Toolchain/test/build workflow contract | go-http-v3 |
| Artifact digest | Bytes của image/package object | D |
| API schema version | Cấu trúc request/response IDP | idp.example/v1 |
| Resource generation | Revision của desired spec | generation 4 |
| Configuration revision | Nguồn cấu hình được chốt | P19 |
| GitOps commit | Revision desired deployment repository | G |
| Policy revision | Guardrails đã dùng để đánh giá | release-policy-v5 |
| Runtime revision | Bản được CD/runtime quan sát | ReplicaSet/rollout revision |
| Secret version reference | Phiên bản bí mật theo nguồn có thẩm quyền | Secret version ID, nếu được tiết lộ an toàn |

Không dùng một trường <code>version: 4</code> để đại diện tất cả.

### 25.1. Schema tiến hóa không được làm đứt lineage

Khi <code>BuildRun</code> schema v1 đổi sang v2, canonical run ID và artifact edges phải giữ nguyên nếu vẫn là cùng đối tượng. Converter không được tự đổi sourceCommit hoặc bỏ testReportRefs có ý nghĩa. Nếu v2 không biểu diễn được field v1, phải có migration path hoặc lỗi lossless conversion rõ.

### 25.2. Policy thay nhưng artifact không đổi

Một artifact D có thể từng release-eligible theo policy v4, nhưng policy v5 yêu cầu attestation mới. Cần reevaluate eligibility hoặc grandfathering theo quyết định được công bố; không tự thay đổi lịch sử quyết định cũ. Chuỗi phải giữ **quyết định với policy version tại thời điểm đó**.

## 26. Phân quyền và bảo vệ thông tin truy vết

Lineage là dữ liệu hữu ích nhưng có thể tiết lộ repository, package, environment, topology, secret references và thông tin release chưa công bố.

### 26.1. Quyền theo hành động

| Hành động | Quyền cần xem xét |
| --- | --- |
| Xem source commit/build của service | Component/team scope |
| Xem test reports/logs | Artifact/build owner, secret redaction |
| Xem artifact metadata/digest | Repository visibility |
| Pull artifact bytes | Registry read entitlement riêng |
| Xem production deployment/config | Environment authorization |
| Xem secret reference metadata | Theo sensitivity; không mặc định public |
| Request release/deploy | Release/deployment permission |
| Approve change | Policy authority |
| Sửa lineage/attestation/status | Chỉ nguồn có thẩm quyền |

### 26.2. Không suy quyền từ việc biết digest

Digest có thể được chia sẻ rộng nhưng việc **tải bytes** vẫn cần registry authorization; xem metadata và xem production configuration có thể là hai quyền khác nhau. Một API lineage không nên trả thông tin sensitive của tenant khác chỉ vì caller đoán được artifact hash.

### 26.3. Không biến thông tin nhạy cảm thành fingerprint có thể đảo ngược

Hash trên một tập bí mật có entropy thấp (chẳng hạn Boolean flag nhạy cảm hoặc một tập token ngắn) có thể để lộ thông tin qua thử đoán. Chỉ lưu metadata và fingerprint khi có lý do và đánh giá bảo mật; không coi “đã hash” là đủ để public mọi config.

## 27. Rollback: về code, artifact hay cấu hình?

Khi production gặp lỗi sau deploy, cần biết **điều gì đã thay đổi**.

| Trường hợp | Hành động khởi đầu | Điều phải kiểm tra |
| --- | --- | --- |
| Chỉ đổi image D1→D2 | Re-deploy digest D1 nếu policy cho phép | DB/schema compatibility, feature flags |
| Chỉ đổi config P18→P19 | Restore approved config revision P18 | Secrets/permissions/rollout behavior |
| Đổi cả image và config | Chọn cặp D1+P18 đã biết tốt | Tính tương thích của cặp |
| Đổi secret version | Rotate/restore theo secret lifecycle policy | Credential validity và security incident |
| Provider/network policy đổi | Platform replan/reconcile theo policy | Không tùy tiện nới security controls |
| Data migration đã thực hiện | Có thể không rollback ứng dụng đơn giản | Dữ liệu, backward compatibility, restore plan |

### 27.1. Known-good deployment phải là một bộ dữ liệu

Một “known-good” có thể cần:

~~~text
Component: booking-api
Environment: production
Artifact digest: D1
Configuration revision: P18
Release policy/approval: R40
Observed runtime revision: O40
Health evidence: H40 (với timestamp, phạm vi)
~~~

Chỉ biết commit C1 không đủ nếu config thay hoặc database đã migrate.

### 27.2. Rollback là một operation mới

Đừng sửa lịch sử DeploymentIntent cũ như chưa từng có release lỗi. Tạo operation mới đưa desired về một artifact/config được phép và ghi actor, reason, approval, observed result. Kiểm tra policy hiện hành và compatibility, đặc biệt với database schema.

### 27.3. Hotfix

Hotfix có thể tạo commit C-hotfix, build B-hotfix, artifact D-hotfix, evidence và release decision mới. Không lấy artifact D-cũ đổi tag thành “hotfix” nếu bytes không đổi và source không tương ứng. Đường khẩn cấp có thể rút ngắn approval trong giới hạn policy, nhưng không giả mạo provenance.

## 28. Incident response: từ một lỗi tìm lại toàn bộ thay đổi

**Tình huống:** production bắt đầu tăng lỗi HTTP sau khi có deployment mới. Portal cho biết image digest không đổi so với bản trước, nhưng config revision vừa tăng.

### 28.1. Các bước chẩn đoán

1. Xác định component, environment và thời điểm incident.
2. Đọc **observed digest/config revision**, không chỉ desired.
3. So sánh với known-good deployment gần nhất.
4. Truy release/generation/operation, GitOps commit và người phê duyệt.
5. Nếu digest đổi, truy artifact → BuildRun → source commit/test/provenance.
6. Nếu config đổi, truy config revision → changed fields/policy/secret refs.
7. Kiểm tra sự khác biệt giữa desired/effective/observed và điều kiện Ready.
8. Truy dependency/service bindings, rollout/canary traffic và SLO.
9. Chọn rollback/mitigation theo loại thay đổi, không dựa vào phỏng đoán.
10. Ghi audit, runbook update và các kiểm thử còn thiếu.

### 28.2. Một bảng phân biệt nhanh

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| D không đổi, P đổi | Config-only regression | GitOps config diff + observed config |
| D đổi, P không đổi | Code/artifact regression | Commit diff + test/provenance |
| D, P không đổi, runtime lỗi | Infra/dependency/data change | Runtime/observability và dependency history |
| Desired D mới, observed D cũ | Rollout chưa hội tụ | CD status/conditions |
| Registry digest không tìm thấy | GC, replication, quyền hoặc reference sai | Registry authoritative query |
| Test report trỏ commit khác | Evidence mismatch | Report subject và BuildRun |
| Build pass, production lỗi ngay | Environment config hoặc gaps trong test | Staging/prod differences |
| Policy revision mới | Guardrail/default thay đổi | Effective revision và policy audit |

### 28.3. Root cause không mặc định nằm ở commit gần nhất

Một sự cố có thể do config, data, external API, IAM hoặc secret rotation; lineage giúp xác định **chính xác cái gì đổi**, nhưng không tự chứng minh causality. Cần telemetry, thí nghiệm và điều tra có kiểm soát.

## 29. Lỗi thường gặp khi xây chuỗi liên kết

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ hiển thị image tag | Tag mutable, không biết bytes | Pin/record digest |
| Đồng nhất commit với artifact | Không thấy toolchain/build inputs | BuildRun + provenance |
| Coi pipeline green là artifact Verified | Registry/evidence có thể thiếu | Verify subject digest |
| Không ghi test subject | Gắn report sai build/artifact | Subject type + ID |
| Chạy test trên source rồi nói đã test image | Overclaim evidence | Ghi chính xác phạm vi test |
| Rebuild lại cho production | Artifact khác staging | Build once, promote digest |
| Đưa environment config vào image | Mất reuse, lộ secrets | Runtime config references |
| Log plaintext secrets vào lineage | Rò rỉ thông tin | Ref/version metadata, RBAC/redaction |
| Không ghi GitOps config commit | Không debug config-only releases | ConfigurationRevision |
| Đồng nhất GitOps Merged với Running | False green | Observed runtime status |
| Không lưu old/new config revision | Khó rollback | Immutable revision history |
| Không xử lý multiple active replicas | Báo Ready khi rollout chưa xong | Per-revision/rollout conditions |
| Không có source timestamp/freshness | Stale dashboard | lastObservedAt + Unknown |
| Webhook tự khai status Ready | Event spoofing/false green | Verify source and reconcile |
| Event đến trễ ghi đè trạng thái | Đảo ngược phase | Generation/sequence guards |
| Dùng một trường version cho mọi thứ | Nhầm schema/engine/config/release | ID/version riêng theo lớp |
| Lưu lineage edges do caller tự nhập | Có thể giả provenance | Trusted ingestion/authz |
| Không đo coverage | Không biết bao nhiêu release thiếu chứng cứ | Traceability metrics |
| Rollback theo tag cũ | Tag đổi và không biết config | Known-good digest+config |
| Chỉ kiểm tra artifact, bỏ config policy | Deploy một cấu hình nguy hiểm | Release checks cả D+P |
| Không giữ audit sau xóa artifact | Điều tra incident khó | Retention/tombstones/forensics |
| Mọi user thấy production config | Lộ topology/secret refs | Scoped disclosure |
| Buộc developer mở 6 công cụ | Ma sát dù dữ liệu có đầy đủ | Portal federated trace view |

## 30. Bộ contract tests và các tính chất cần giữ

| Test | Kết quả mong đợi |
| --- | --- |
| Một commit tạo hai BuildRuns | Có hai run IDs và output/evidence riêng |
| Image tag đổi trỏ digest mới | Deployment cũ vẫn lưu digest đã resolve |
| CI report trỏ source C1, artifact từ C2 | Không dùng report làm evidence cho release D2 |
| Artifact digest không còn trong registry | Catalog condition Missing/Unknown, không báo Verified |
| Provenance signer không nằm trust policy | Release blocked |
| SBOM subject digest sai | Evidence invalid, không pass gate |
| CI event hoàn tất tới trễ | Không ghi đè terminal state mới bằng trạng thái cũ |
| Webhook bị lặp | Không nhân đôi build/artifact records |
| GitOps PR merged, CD chưa sync | Desired updated, observed pending |
| Rollout 2/3 replicas dùng D mới | Chưa kết luận hoàn tất nếu contract cần 3/3 |
| D giống nhau, config khác | Lineage phân biệt hai deployment |
| Config commit giữ nguyên nhưng secret rotate | Có bằng chứng/version về runtime change theo policy |
| User tự gửi <code>testsPassed=true</code> | API từ chối/không dùng field đó |
| Caller không có quyền prod đọc config | API lọc/từ chối theo RBAC/ABAC |
| GitOps và IDP cùng muốn patch runtime | Không tạo hai writers |
| Artifact đã quarantine | Promotion/deployment mới bị chặn theo policy |
| Rollback D1/P18 khi DB schema không tương thích | Có guard hoặc approval workflow |
| Provider runtime API unavailable | Observed Unknown/Stale, không false green |
| Deployment generation 5, observed generation 4 | Không đánh dấu target gen5 Ready |
| Policy đổi nhưng desired không đổi | Theo effective revision, không chỉ generation |
| Multi-arch image thiếu evidence arm64 | Không tuyên bố toàn bộ release profile được kiểm chứng |
| Artifact đang chạy bị yêu cầu GC | Chặn theo deployment reference |
| Một tenant đoán digest của tenant khác | Không tự đọc metadata/config vượt quyền |
| Read lineage từ deployment về commit | Cạnh đủ, nguồn/timestamp rõ |

### 30.1. Những property quan trọng

- **Identity preservation:** canonical component/artifact IDs không tự đổi khi schema/project đổi tên.
- **Subject consistency:** report/provenance luôn trỏ đúng source/build/artifact.
- **No silent evidence downgrade:** thiếu required evidence không trở thành Passed.
- **Digest immutability:** deployment dùng content identity đã chấp thuận.
- **Config revision fidelity:** desired/effective/observed được theo dõi riêng.
- **Authorization isolation:** viewer chỉ thấy phạm vi được phép.
- **Idempotency:** event/API retry không tạo duplicate links hoặc deployment intent.
- **Audit completeness:** actor, action, time, policy revision và result của các quyết định quan trọng.
- **Freshness:** source/time cho observation và cảnh báo stale.
- **No false Ready:** green chỉ khi revision/conditions hiện hành đã hội tụ.

### 30.2. End-to-end trace test

Tạo component từ template, build protected commit C, kiểm chứng test evidence và digest D, chọn config P, xin release/approval, cập nhật desired GitOps, quan sát CD rollout và truy từ runtime về toàn bộ C/B/D/P. Kiểm tra cả **đường ngược**: truy từ D ra environment nào đang chạy và retention có bảo vệ D không.

## 31. Tổ chức API và storage: giữ quan hệ có thể tìm kiếm

Một IDP có thể liên kết dữ liệu từ nguồn ngoài bằng adapter thay vì nhân bản tất cả.

### 31.1. Chọn hệ thống lưu trữ nào?

| Dữ liệu | Nguồn gốc | Catalog có thể lưu |
| --- | --- | --- |
| Source commit, branch protection | Source provider | ID + ref + verified timestamp |
| CI run và step logs | CI engine | Native run ID, phase projection, deep link |
| Test report bytes | CI/evidence store | Report refs, subject, verification state |
| Artifact bytes/digest | Registry | Digest, repository ref, verification result |
| Provenance/signature | Trusted attestation store/registry | Evidence refs, issuer/trust policy result |
| GitOps desired config | Git repository | Commit ID, path, config revision mapping |
| Runtime observation | CD/controller/runtime | Observed digest/config/health/time |
| Ownership | Directory/catalog governance | Stable Team ID và support route |
| Release policy decision | Policy/approval service | Decision ID, policy version, scope |

Đừng xem catalog projection là nguồn duy nhất cho mọi thứ nếu dữ liệu thực nằm ngoài. Adapter cần **revalidate hoặc reconcile** khi thông tin quan trọng thay đổi.

### 31.2. Referential integrity trong hệ phân tán

Một BuildRun có thể hoàn tất trước khi webhook đưa ArtifactRecord đến catalog. Không nên tạo trạng thái giả “artifact không tồn tại” vĩnh viễn; có thể ghi <code>AwaitingArtifactEvidence</code> và đối soát. Ngược lại, nếu resource ref bị xóa, cần tombstone/audit để còn truy vết release lịch sử.

### 31.3. Pagination và queries có quyền

Query “mọi deployment dùng digest D” có thể trả nhiều trang và đụng nhiều tenant; API cần pagination, lọc scope và giới hạn kết quả. Không trả danh sách toàn bộ môi trường production cho bất kỳ ai biết hash.

## 32. API và UI hỗ trợ developer: giải thích thay vì chỉ vẽ graph

Một trang “Delivery Journey” có thể hiển thị:

~~~text
Component: booking-api                 Owner: team-rentals
Source commit: C                       Verified protected branch
Build: build-381                       Succeeded / trusted profile
Tests: unit + contract                 Passed (subject build-381)
Artifact: digest D                     Registry object Verified
Provenance: trusted builder            Verified for digest D
Staging: D + config S18                Ready at 08:50
Production desired: D + config P19      generation 4
Production observed: D + config P18     Updating / config pending
Approval: release-42                   Approved for D + P19
Next action: view CD reconciliation
~~~

Điểm quan trọng là mô tả *có điều kiện*: source tests gắn B không nên được dán nhãn “image smoke-tested” nếu chưa có bằng chứng. Desired config P19 khác observed P18 cần hiển thị nổi bật.

### 32.1. Các câu hỏi developer cần trả lời nhanh

1. Build nào tạo image đang deploy?
2. Vì sao image đủ/chưa đủ điều kiện production?
3. Config source commit nào đang được yêu cầu?
4. Replica nào chưa cập nhật?
5. Lỗi đến từ CI, registry, policy, CD hay runtime?
6. Bản known-good gần nhất có artifact/config nào?
7. Ai có quyền release và ai hỗ trợ khi lỗi?
8. Có thể xem logs/evidence ở đâu mà không cần tự dò nhiều dashboard?

### 32.2. Không biến UI thành kho bí mật

Trang delivery có thể hiển thị tên logical secret ref hoặc version metadata được phép, nhưng không nên có nút “Show raw production secret” chỉ vì user là owner service. Quyền cần do policy/secret manager kiểm soát độc lập.

## 33. Đo traceability và trải nghiệm phân phối phần mềm

| Chỉ số | Cách đo tham khảo | Giá trị |
| --- | --- | --- |
| **End-to-end trace coverage** | % production deployments truy ngược được source/build/artifact/config | Độ hoàn chỉnh lineage |
| **Verified artifact coverage** | % deployments dùng digest có provenance/evidence đạt policy | Supply-chain assurance |
| **Test subject linkage rate** | % release với report subject không nhập nhằng | Chất lượng bằng chứng |
| **Config revision coverage** | % runtime có desired/observed config revision xác định | Khả năng debug config |
| **Lineage query latency** | Thời gian trả câu hỏi “what is running?” | UX và federation reliability |
| **Stale projection rate** | % trạng thái quá ngưỡng freshness | Độ tin cậy portal |
| **False Ready incidents** | Số lần portal nói Ready sai revision | Độ đúng kết luận |
| **Time to identify change** | Từ phát hiện sự cố tới xác định D/P thay đổi | Hiệu quả incident response |
| **Time to verified artifact** | Từ build request tới D có evidence hợp lệ | Tốc độ delivery |
| **Time to deployment Ready** | Từ approved intent tới revision Ready | Hiệu quả CD |
| **Rollback success/latency** | Khôi phục known-good D+P trong phạm vi policy | Recovery readiness |
| **Manual correlation steps** | Số lần phải mở công cụ/nhập IDs thủ công | Ma sát developer |
| **Support tickets per 100 releases** | Số lần cần nhờ platform | Chất lượng self-service |
| **Developer satisfaction** | Phản hồi sau release/debug | Giá trị sản phẩm |

### 33.1. Phân nhóm metric

Phân theo build profile, environment, service criticality, CI/CD backend và loại thay đổi (code-only, config-only, both). Không so time-to-Ready production có approval với staging sandbox thiếu bối cảnh.

### 33.2. Chỉ số không được tạo động cơ sai

Coverage 100% nhưng mọi test report chỉ trỏ “service booking” vẫn chưa chứng minh đúng artifact. Định nghĩa metric cần **tính hợp lệ của subject, freshness, source authority**, không chỉ có một link bất kỳ.

## 34. Tình huống thực hành: cập nhật code và config của booking-api

**Bối cảnh:** <code>booking-api</code> thuộc <code>team-rentals</code>. CI dùng pipeline chuẩn, registry lưu OCI image, GitOps quản lý production deployment. Một thay đổi code C2 được build thành D2 sau khi chạy unit và contract tests. Đồng thời, đội vận hành muốn đổi runtime timeout từ giá trị ở config P18 sang P19. Production hiện chạy D1+P18; staging đã thử D2 với config S19.

### 34.1. Dữ liệu đề bài

| Đối tượng | ID ví dụ | Trạng thái |
| --- | --- | --- |
| Source | C2 | Đã merge protected branch |
| BuildRun | B2 | Succeeded |
| Test report | T2 | Unit/contract Passed, subject B2 |
| Artifact | D2 | Registry digest Verified |
| Provenance | V2 | Trusted builder, subject D2 |
| Release | R2 | Production eligible, approval ghi D2+P19 |
| Config revision | P19 | GitOps PR approved/merged |
| Desired deployment | gen4 | D2+P19 |
| Observed deployment | gen3 | D1+P18, 3/3 ready |
| CD operation | O4 | Progressing |

### 34.2. Nhiệm vụ A — Mô hình lineage

1. Vẽ graph từ Source C2 → Build B2 → Test T2/Provenance V2 → Artifact D2 → Release R2 → Deployment gen4.
2. Nối config P19 và GitOps commit vào deployment gen4.
3. Chỉ định source of truth của từng node/edge.
4. Phân biệt stable component ID, BuildRun ID, artifact digest và deployment generation.
5. Thiết kế truy vấn ngược: “D2 đang được dùng ở những environment nào?” với authorization.
6. Giải thích tại sao test T2 subject B2 không tự chứng minh integration test đã chạy trên D2 ở production.

### 34.3. Nhiệm vụ B — Conditions và hiện trạng

1. Viết trạng thái portal cho production khi desired D2+P19 nhưng observed D1+P18.
2. Định nghĩa <code>DesiredRevisionApplied</code>, <code>ArtifactVerified</code>, <code>ConfigApplied</code> và <code>RolloutReady</code>.
3. Xử lý nếu CD webhook nói success nhưng runtime vẫn có 1 replica chạy D1.
4. Nếu một event cũ của gen3 tới sau event gen4, ngăn status rollback thế nào?
5. Nếu GitOps API không truy được, nên trả Unknown hay False, và vì sao?
6. Nếu secret rotate mà config Git commit không đổi, lineage cần ghi thêm chứng cứ gì?

### 34.4. Nhiệm vụ C — Chính sách và rollback

1. Thiết kế release gate cho D2+P19, bao gồm artifact, provenance, test subject, config policy và approval.
2. Viết response khi T2 gắn sai source commit.
3. Nêu cơ chế ngăn deploy bằng mutable tag sau khi policy chấp thuận digest.
4. Giả sử production gặp lỗi sau rollout, hãy nêu cách phân biệt code regression với config regression.
5. Đề xuất rollback về D1+P18 và các kiểm tra dữ liệu/schema/secret/permission.
6. Viết ba kiểm thử âm tính cho authorization và tampered lineage.

### 34.5. Nhiệm vụ D — Đo lường

Chọn ít nhất năm metric thể hiện:

- Chuỗi trace từ runtime về source đầy đủ hay không.
- Test evidence có liên kết đúng subject hay không.
- Desired/observed config có hội tụ và đủ mới không.
- Bao lâu phát hiện nguyên nhân sự cố do code hay config.
- Developer có tự trả lời được câu hỏi “what is running?” mà không chuyển nhiều công cụ không.

### 34.6. Đáp án định hướng

**Lineage:** C2 xác định source; B2 giữ profile/CI run; T2 có subject B2; V2 chứng nhận source/builder và subject D2; ArtifactRecord giữ registry digest D2; R2 ghi policy/approval; Deployment gen4 tham chiếu D2 và P19. Mỗi edge có nguồn thẩm quyền.

**Production status:** vẫn phục vụ D1+P18; **không Ready cho gen4** dù workload cũ khỏe. Hiển thị “Updating: desired D2+P19, observed D1+P18; CD Progressing”.

**Conditions:** artifact D2 Verified có thể True nhưng ConfigApplied/DesiredRevisionApplied/rollout có thể False/Unknown. Chỉ tổng hợp Ready khi những điều kiện bắt buộc đạt theo generation/effective revision hiện hành.

**Tampered evidence:** test subject không khớp hoặc provenance signer không đáng tin → release Blocked với reason và next action; không cho client tự sửa chứng cứ.

**Rollback:** một operation mới chọn known-good D1+P18 (nếu policy hiện tại cho phép), xác minh database migration/secret compatibility rồi quan sát runtime. Không chỉ đổi tag.

**Metrics:** end-to-end trace coverage, valid subject linkage, config revision coverage, false Ready incidents và time to identify change.

## 35. Câu hỏi tự kiểm tra

**Câu 1.** Commit C có đủ xác định image đang deploy không?  
**Đáp án:** Không. Cần build run, inputs/profile và artifact digest.

**Câu 2.** Hai build cùng commit có luôn cùng digest?  
**Đáp án:** Không. Toolchain, base image, architecture, dependencies và các đầu vào khác có thể làm bytes khác.

**Câu 3.** Unit tests chạy từ checkout C có nghĩa image D đã được smoke-tested?  
**Đáp án:** Không. Phải mô tả chính xác test subject và cách nối evidence với D.

**Câu 4.** Image tag <code>production</code> có phải identity bất biến?  
**Đáp án:** Không. Dùng digest được resolve và audit tag history.

**Câu 5.** Dùng cùng digest ở staging/production có nghĩa config giống nhau?  
**Đáp án:** Không. Runtime config, secret refs, IAM, data và feature flags thường khác.

**Câu 6.** GitOps PR merged có nghĩa runtime đã chạy digest mới?  
**Đáp án:** Không. Cần CD reconcile và observed runtime.

**Câu 7.** Deployment đang Running có thể chứa cả D1 và D2?  
**Đáp án:** Có, trong rolling update. Cần điều kiện rollout và phân bố replica/traffic.

**Câu 8.** Artifact được ký có tự động production-eligible?  
**Đáp án:** Không. Verifier phải kiểm tra identity, subject digest và policy cùng các điều kiện khác.

**Câu 9.** SBOM có chứng minh image an toàn tuyệt đối?  
**Đáp án:** Không. Nó hỗ trợ phân tích thành phần, không loại bỏ mọi rủi ro.

**Câu 10.** Deployment D1+P18 thay thành D1+P19 có cần tracking release/change không?  
**Đáp án:** Có. Config-only changes có thể đổi behavior mà image không đổi.

**Câu 11.** Có nên lưu plaintext production secret trong provenance để tái lập deployment?  
**Đáp án:** Không. Lưu ref/version metadata được phép và quản lý bí mật riêng.

**Câu 12.** Cùng Git config commit có chứng minh secret runtime chưa đổi?  
**Đáp án:** Không. Secret rotation hoặc dynamic flags có lifecycle riêng.

**Câu 13.** Test report ghi <code>Passed</code> nhưng subject khác artifact release; có được dùng?  
**Đáp án:** Không nếu không có chính sách/bằng chứng chứng minh tương đương.

**Câu 14.** BuildSucceeded đồng nghĩa ProductionReady?  
**Đáp án:** Không. Còn registry, release eligibility, config/deployment, runtime.

**Câu 15.** Khi observed generation nhỏ hơn desired generation, có thể báo target mới Ready?  
**Đáp án:** Không. Bằng chứng có thể chỉ thuộc phiên bản cũ.

**Câu 16.** Policy revision đổi nhưng desired generation không đổi; chỉ so generation có đủ?  
**Đáp án:** Không. Cần theo effective revision/observed policy.

**Câu 17.** Timeout khi đọc runtime có nghĩa workload đã Failed?  
**Đáp án:** Không. Thường cần Unknown/Stale và retry/reconciliation.

**Câu 18.** Rollback là sửa record release cũ cho thành công?  
**Đáp án:** Không. Tạo operation mới với known-good artifact/config, giữ lịch sử.

**Câu 19.** Biết digest của team khác có tự được xem production config của họ?  
**Đáp án:** Không. Metadata, artifact pull và config visibility có quyền riêng.

**Câu 20.** Lineage graph có thể chứng minh root cause một mình?  
**Đáp án:** Không. Nó cung cấp các thay đổi và evidence; vẫn cần telemetry/điều tra.

## 36. Checklist triển khai traceability trong IDP

- [ ] Component/service/repository có canonical ID và owner/support route.
- [ ] Source revision dùng full commit ID, ghi trust context của source.
- [ ] BuildRun ghi native CI run ID, profile/toolchain và build inputs cần thiết.
- [ ] TestReport ghi subject type/ID rõ; không gắn mơ hồ vào service name.
- [ ] ArtifactRecord giữ registry digest và kiểm tra object thực tồn tại.
- [ ] Provenance/SBOM/signature/test evidence gắn đúng artifact subject.
- [ ] ReleaseRecord ghi policy version, approval và scope/environment class.
- [ ] DeploymentIntent pin digest thay vì mutable tag.
- [ ] ConfigurationRevision có nguồn GitOps/values/policy/feature refs được version hóa.
- [ ] Secret values không nằm trong image, Git, logs hoặc lineage; chỉ metadata an toàn.
- [ ] Desired/effective/observed config và artifact được mô hình hóa riêng.
- [ ] CD/runtime cung cấp observed digest, conditions và timestamp phù hợp.
- [ ] Rolling update/partial rollout không bị báo Ready sớm.
- [ ] Không có hai writer cạnh tranh vào cùng deployment field/environment.
- [ ] Webhook được xác thực, xử lý duplicate/out-of-order và có reconciliation.
- [ ] Tất cả quan hệ quan trọng có nguồn/provenance, không do caller tự gán.
- [ ] Query xuôi/ngược hỗ trợ pagination và tenant-aware authorization.
- [ ] Artifact retention bảo vệ deployment và rollback references.
- [ ] Có runbook phân biệt code/config/infra changes và known-good D+P.
- [ ] Có contract/e2e tests cho evidence mismatch, stale status, rollback và quyền.
- [ ] Dashboard delivery hiển thị links, source và lastObservedAt, không false green.
- [ ] Có metric về trace coverage, valid evidence, config revision và time to diagnosis.
- [ ] Content QA chuyên môn là bước riêng sau STEP 4, không đánh đồng với ghi file thành công.

## 37. Tổng kết

**Liên kết commit, kết quả kiểm tra, artifact và cấu hình triển khai** là xây dựng một **chuỗi bằng chứng xuyên suốt software delivery**, không phải chỉ ghép một số URL vào service catalog. Source commit xác định mã nguồn; BuildRun và profile xác định cách xây dựng; TestReport nói rõ đã kiểm tra *subject nào*; immutable artifact digest xác định bytes; release record ghi policy/approval; configuration revision thể hiện những gì môi trường cần áp dụng; CD/runtime xác nhận **thực tế** đang chạy digest và config nào.

Chuỗi phải giữ **canonical IDs, provenance, immutable references, phân quyền, source of truth và freshness**. Artifact đã kiểm chứng vẫn có thể chạy lỗi với config mới; GitOps PR merged vẫn có thể chưa được reconcile; cùng commit chưa chắc tạo cùng image; và một trạng thái Ready của revision cũ không chứng minh revision mới đã triển khai. Những phân biệt đó ngăn false green và giúp rollback đến một bộ **artifact + configuration** đã được xác nhận.

Khi IDP cung cấp một trang truy vết từ runtime về source/evidence, template và self-service API sinh đúng quan hệ, CI/CD hiện hữu giữ thẩm quyền thực thi, release policy kiểm tra đúng subject, còn platform đo trace coverage và thời gian chẩn đoán, developer có thể **biết chính xác điều gì đã được phát hành và vì sao nó được phép chạy**. Đây là năng lực cốt lõi của **Internal Developer Platform vận hành như sản phẩm nội bộ đáng tin cậy**, nơi tốc độ phân phối phần mềm đi cùng tính nhất quán, bảo mật và khả năng giải thích.
