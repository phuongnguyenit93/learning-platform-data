# Cung cấp luồng thăng cấp cùng artifact qua các môi trường

Một nhóm phát triển vừa kiểm thử <code>booking-api</code> thành công trên staging và muốn đưa phiên bản đó lên production. Nếu pipeline production **build lại source**, môi trường production có thể nhận một image khác với image đã được thử nghiệm: base image đã đổi, dependency không được khóa phiên bản, build timestamp khác, hoặc toolchain đã được cập nhật giữa hai lần chạy. Developer nghĩ mình triển khai “cùng commit” nhưng thực tế đang chạy **artifact khác**.

Một **Internal Developer Platform (IDP)** cần biến hành trình thăng cấp này thành một năng lực tự phục vụ có kiểm soát: **build một lần, tạo artifact bất biến, kiểm chứng một lần theo subject cụ thể, sau đó lần lượt phê duyệt và triển khai chính artifact ấy qua các môi trường**. Mỗi môi trường có cấu hình, quyền, quy định chất lượng và mức rủi ro riêng, nhưng không được âm thầm thay bytes của artifact đã được xây dựng và kiểm chứng.

Bài nằm trong chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Trong module, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden path, kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển. Ở đây, **luồng thăng cấp (artifact promotion)** được mô hình hóa thành một sản phẩm delivery với hợp đồng rõ, không chỉ là nút “Deploy production” trong portal.

Những API, YAML, policy và tên thực thể <code>idp.example/v1</code> là **ví dụ kiến trúc giả định**. Chúng không phải chuẩn API của bất kỳ CI/CD, OCI registry, GitOps controller hay cloud provider cụ thể nào.

> **Nguyên tắc cốt lõi:** Thăng cấp **cùng artifact** nghĩa là quyết định sử dụng và triển khai **cùng content identity đã được xác thực**. Những thứ thay theo môi trường — runtime config, secret bindings, identity, rollout, approval — phải được quản lý **riêng**, truy vết được và không biến một release đã kiểm chứng thành một lần build không kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **build**, **publish**, **release candidate**, **promotion**, **deployment** và **runtime readiness**.
2. Giải thích tại sao **cùng commit** hoặc **cùng tag** không đủ để bảo đảm đang dùng **cùng artifact**.
3. Thiết kế chuỗi build-once → staging → verification → production promotion → rollout với immutable digest.
4. Tách **artifact identity** khỏi **cấu hình và quyền theo môi trường**.
5. Xác định evidence và policy gate trước/sau mỗi lần thăng cấp, cùng chủ thể có thẩm quyền quyết định.
6. Thiết kế promotion record, release eligibility, approval, operation status và deployment intent.
7. Tích hợp luồng này với CI/CD và GitOps hiện hữu mà không tạo hai writer cho cùng deployment.
8. Xử lý registry mirror/copy, nhiều kiến trúc CPU, thiếu evidence, trạng thái chưa biết và retry an toàn.
9. Lựa chọn chiến lược canary, progressive rollout, pause, rollback và forward-fix.
10. Đánh giá thời gian thăng cấp, khả năng truy vết, độ tin cậy và trải nghiệm của developer.

## 2. Tình huống xuyên suốt: booking-api qua ba môi trường

Giả sử hệ thống đặt chỗ có component <code>booking-api</code> thuộc <code>team-rentals</code>. Nhóm sử dụng một repository Git, hệ thống CI đã được tổ chức vận hành, OCI registry nội bộ và GitOps controller cho staging/production.

Luồng mong muốn:

~~~mermaid
flowchart TD
    C["Protected source commit C"] --> B["Trusted CI: build/test một lần"]
    B --> D["Immutable image digest D"]
    B --> E["Test + provenance + SBOM + signature"]
    D --> QA["Candidate verification"]
    E --> QA
    QA --> DEV["Development / sandbox: D"]
    DEV --> STAGE["Staging: D + config S"]
    STAGE --> ST["Integration/smoke evidence on D + S"]
    ST --> GATE{"Production policy & approval"}
    GATE -->|"Allowed"| PROD["Production: D + config P"]
    GATE -->|"Blocked"| FIX["Remediate / add evidence"]
    PROD --> ROLLOUT["Canary → progressive rollout"]
    ROLLOUT --> OBS["Observe runtime digest D + config P"]
~~~

**Bất biến trọng tâm:** digest D của OCI image **không đổi** qua các giai đoạn build, kiểm thử artifact, staging, production. **Cấu hình S/P có thể khác** và được xác minh theo policy từng môi trường.

| Thực thể | Development | Staging | Production |
| --- | --- | --- | --- |
| Source commit | C | C | C |
| Build run | B | Không cần build lại | Không cần build lại |
| Artifact image digest | D | D | D |
| Artifact provenance | Evidence cho D | Dùng lại, xác minh | Dùng lại, xác minh |
| Runtime config | DevConfig | StageConfig | ProdConfig |
| Identity/secret refs | Quyền dev | Quyền staging | Quyền production |
| Policy/approval | Gate thử nghiệm | Staging eligibility | Production eligibility |
| Deployment observation | Riêng | Riêng | Riêng |
| Health/SLO | Mục tiêu dev | Mục tiêu staging | Mục tiêu production |

**Điểm quan trọng:** Staging Ready không tự chứng minh production Ready; artifact giống nhau nhưng network, secret, data, quota và runtime có thể rất khác.

### 2.1. Bốn câu hỏi cần trả lời trước production

1. **Artifact nào?** Digest D, artifact record nào, source và build run nào?
2. **Được kiểm chứng ra sao?** Tests nào chạy trên source/build/artifact; signer và builder nào được tin?
3. **Được phép dùng ở đâu?** Approval và release policy nào chấp thuận D cho production?
4. **Thực tế đã chạy chưa?** CD/runtime quan sát digest D và config P đúng generation, đúng health chưa?

Không được dùng một Boolean “Released=True” để thay toàn bộ bốn câu hỏi.

## 3. Từ điển: thăng cấp khác với build, tag và deploy

| Khái niệm | Hành động | Thay đổi artifact bytes? |
| --- | --- | --- |
| **Build** | Biến source + inputs thành output | Có, tạo output mới |
| **Package** | Đóng output thành image/package | Có thể tạo object mới |
| **Publish** | Lưu content vào registry và xác nhận digest | Không nên sửa nội dung sau publish |
| **Release candidate** | Một artifact cụ thể được đưa vào quy trình đánh giá | Không |
| **Promotion** | Cho phép artifact đã xác minh được dùng ở phạm vi cao hơn | Không trong luồng build-once |
| **Copy/replicate** | Phân phối object sang registry/vùng khác | Lý tưởng giữ nguyên manifest bytes/digest; phải kiểm chứng |
| **Retag** | Tạo/chuyển alias trỏ content | Không đổi bytes, nhưng alias có thể đổi |
| **Deployment** | Đưa digest + runtime config vào environment | Không cần build lại image |
| **Rollout** | Phân phối deployment revision tới replicas/traffic | Không đổi digest của revision |
| **Rollback** | Triển khai lại một known-good digest/config có thẩm quyền | Không cần rebuild; có thể phải chọn cấu hình khác |

Một **promotion record** cho production có thể đã thành công ngay cả khi CD vẫn đang triển khai. Ngược lại, một deployment tạo pod thành công chưa chứng minh policy về artifact đã được cưỡng chế đúng nếu có đường bypass.

### 3.1. Promotion không đồng nghĩa copy image

Có hai cách triển khai hợp lệ về mặt thiết kế:

- **Metadata/authorization promotion:** một immutable image D trong registry được cấp eligibility cho staging/production; CD pull D từ nơi có quyền.
- **Copy-based promotion:** một service sao chép/replicate artifact đã xác minh sang repository hoặc registry thuộc trust zone cao hơn, rồi kiểm chứng bytes, digest, metadata và chính sách tại đích.

Trong cả hai, **không build lại source trong bước promotion**. Nếu việc copy làm rewrite manifest và digest thay, phải xử lý như thay đổi content identity, không tiếp tục khẳng định một digest chưa còn đúng.

### 3.2. Promotion khác release train

Release train là mô hình tổ chức lịch phát hành nhiều service. Artifact promotion có thể là thành phần của release train, nhưng mỗi artifact vẫn cần ID, evidence và decision riêng. Một release train không cho phép một image chưa xác minh tự thừa hưởng bằng chứng của image khác.

## 4. Vì sao “build once, deploy many” quan trọng?

Giả sử commit C được build lúc 09:00 cho staging và 17:00 cho production.

~~~text
09:00  Commit C + base-image:stable (digest X)
       → build staging → digest D1 → tests Passed

17:00  Cùng commit C + base-image:stable (đã đổi sang digest Y)
       → build production → digest D2

Kết quả: source C giống nhau, nhưng D1 khác D2.
D1 đã được thử staging; D2 chưa nhận cùng bằng chứng đó.
~~~

Một trường hợp khác: build tool tự gắn timestamp vào binary. Hai lần build tạo output bytes khác dù dependencies đã pin. Cùng source commit **không phải bằng chứng content identity**.

### 4.1. Giá trị của build-once

- Giữ nguyên subject đã được test/scanned/signed.
- Giảm biến số thay đổi khi production gặp sự cố.
- Hỗ trợ rollback tới digest được lưu từ trước.
- Tránh việc CI production dùng environment-specific credentials khi build.
- Dễ truy vết commit → build → digest → environment.
- Giảm chi phí build lặp lại và ma sát developer.
- Ngăn “staging đã thử một thứ, production chạy thứ khác”.

### 4.2. Những điều build-once không tự bảo đảm

- Không bảo đảm production config đúng.
- Không bảo đảm API/downstream dependencies tương thích.
- Không bảo đảm database migration reversible.
- Không bảo đảm runtime pull được từ registry.
- Không bảo đảm artifact an toàn tuyệt đối.
- Không bảo đảm rollout thành công khi resource quota hoặc traffic khác.

Vì vậy golden path cần **release gates theo môi trường** và **post-deployment verification**.

## 5. Những bất biến (invariants) của luồng promotion

Một hợp đồng có thể công bố:

1. **Immutable subject:** mỗi promotion trỏ tới **artifact digest cụ thể**, không chỉ tag hoặc branch.
2. **Source traceability:** digest có thể truy về build run, source revision và builder profile/identity được kiểm chứng.
3. **Evidence binding:** test/provenance/signature/SBOM gắn đúng subject hoặc có liên kết đáng tin được công bố.
4. **No rebuild at promotion:** staging → production không chạy build lại image.
5. **Authorization per target:** mỗi environment có quyền, policy và approval riêng.
6. **Config is separate:** thay config/secret binding không tạo image mới trong luồng chuẩn.
7. **Single deployment writer:** CD/GitOps đã quản lý deployment thì IDP không patch runtime cạnh tranh.
8. **Observed truth:** Ready chỉ khi target digest, config và health đã được runtime/CD xác nhận.
9. **No silent policy bypass:** thiếu evidence hoặc approval không được tự đổi thành Passed.
10. **Auditable decisions:** quyết định, actor, thời gian, policy revision và target được lưu.
11. **Safe retry:** API/webhook retry không tạo hai promotion/deployment ngoài chủ ý.
12. **Recoverability:** known-good artifact/config và rollback window được bảo vệ khỏi GC.

Không phải tổ chức nào cần mọi gate ngay từ ngày đầu, nhưng phải **công bố rõ những điều hiện hỗ trợ và chưa hỗ trợ**.

## 6. Kiến trúc reference: IDP điều phối, CI/CD thực thi

~~~mermaid
flowchart TD
    DEV["Developer / portal / CLI"] --> IDP["IDP: catalog + self-service"]
    SOURCE["Source repository C"] --> CI["Existing CI: build/test"]
    CI --> REG["Registry: immutable digest D"]
    CI --> EVID["Test reports + attestations"]
    REG --> ART["Artifact catalog"]
    EVID --> ART
    IDP --> PROMO["Promotion control plane"]
    ART --> PROMO
    PROMO --> POLICY["Release policy + approval"]
    POLICY --> TARGET{"Target environment"}
    TARGET -->|"Staging"| CD1["Existing CD / GitOps staging"]
    TARGET -->|"Production"| CD2["Existing CD / GitOps production"]
    REG --> CD1
    REG --> CD2
    CD1 --> OBS1["Staging observed D + S"]
    CD2 --> OBS2["Production observed D + P"]
    OBS1 --> IDP
    OBS2 --> IDP
~~~

IDP cung cấp **một điểm vào**; CI hiện hữu tạo image, registry giữ bytes, release policy quyết định eligibility, CD thực thi rollout. Không cần dựng runner thứ hai trong IDP hoặc một deployment controller cạnh tranh nếu tổ chức đã có hệ thống thực thi ổn định.

### 6.1. Nguồn có thẩm quyền theo hành động

| Dữ liệu/hành động | Nơi có thẩm quyền |
| --- | --- |
| Source commit và protected branch | Source provider |
| CI build execution/test result | CI/test evidence system |
| Artifact manifest bytes/digest | Registry |
| Builder provenance/trust evaluation | Trusted attestation/verifier |
| Service/component ownership | Service catalog + directory governance |
| Release eligibility và approval | Release policy/approval authority |
| Desired deployment | GitOps repository hoặc deployment API — chọn một |
| Observed rollout/health | CD/runtime |
| Portal aggregate status | Projection có nguồn/time, không thay source |

IDP có thể lưu trạng thái tổng hợp để cải thiện UX nhưng phải hiển thị **nguồn, thời điểm quan sát và độ mới** khi quyết định ảnh hưởng production.

### 6.2. Không biến portal thành một CI runner mới

Nếu CI đã có branch protection, job isolation và registry credentials, IDP nên **tích hợp** các khả năng đó bằng adapter và reusable workflow. Việc tự chạy <code>docker build</code> trong web service của portal là một đường thực thi mới có nguy cơ bypass trust, audit và quota.

## 7. Hợp đồng PlatformProduct: promotion như một năng lực

Một product trong service catalog có thể mô tả:

~~~yaml
# PlatformProduct minh hoa, khong phai native OCI / Kubernetes schema
apiVersion: idp.example/v1
kind: PlatformProduct
metadata:
  name: artifact-promotion-standard
  tenant: org-rental
spec:
  capability: promote-immutable-artifact
  supportedArtifactKinds:
    - oci-image
  sourceTrustProfiles:
    - protected-branch-trusted-build
  environmentClasses:
    - development
    - staging
    - production
  policy:
    requireDigest: true
    requireTrustedProvenance: true
    requireReleaseDecision: true
  deliveryBackendRef: delivery-backend:org-rental/existing-cd
  ownerTeamRef: team:org-rental/team-platform-delivery
  supportTeamRef: team:org-rental/team-platform-oncall
~~~

Đây là metadata năng lực, không phải chứng cứ rằng mọi backend đã đáp ứng. **Platform team phải thử conformance**: ví dụ production CD có thật sự từ chối image theo tag mutable và yêu cầu signature hợp lệ hay không?

### 7.1. Developer được chọn những gì?

| Field | User/owner chọn | Platform quản lý |
| --- | --- | --- |
| <code>componentRef</code> | Chọn component thuộc quyền | Kiểm tra ownership/tenant |
| <code>artifactRef/digest</code> | Chọn candidate đủ điều kiện | Verify digest/source/evidence |
| <code>targetEnvironmentRef</code> | Chọn mục tiêu có quyền | Resolve CD target/policy |
| <code>configRevisionRef</code> | Chọn config đã đăng ký/được phép | Enforce environment policy/secret mapping |
| <code>rolloutProfileRef</code> | Chọn canary/standard trong choices | Quota, risk gating, execution |
| <code>changeReason</code> | Cung cấp lý do | Lưu audit/approval |
| Registry credentials | Không | Phân phối theo identity |
| Policy decision và Ready | Không | Policy/controller observation |
| Runtime namespace/admin token | Không | Platform/CD mapping |

Self-service không có nghĩa caller tự cấp mọi quyền hay tự khai <code>testsPassed=true</code>.

## 8. Artifact candidate có ID, digest và evidence riêng

Promotion chỉ nên bắt đầu từ artifact đã publish và có metadata đủ để xác minh.

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-build-381
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  build:
    buildRunRef: build-run:org-rental/build-381
    buildProfileRef: build-profile:go-http-v3
    builderIdentityRef: builder:org-rental/trusted-pool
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
  lastVerifiedAt: "2026-12-01T08:30:00Z"
~~~

Các giá trị là **dữ liệu minh họa**. <code>status</code> phải được xác nhận từ registry và verifier; client không được tự gửi Verified.

### 8.1. Candidate khác release record

Artifact D có thể là ứng viên nhưng chưa được production policy chấp thuận. Một release record chấp thuận D cho production chỉ thể hiện **quyết định có điều kiện**; nó chưa có nghĩa deployment hoàn thành.

### 8.2. Một candidate có thể dùng nhiều lần

Cùng digest D có thể:

- Được triển khai nhiều lần vào staging với config S1/S2.
- Được dùng trong canary production trước rollout đầy đủ.
- Được deploy ở hai production regions.
- Được dùng để phục hồi khi deployment config thay nhưng image không đổi.

Không tạo bản sao artifact logic chỉ vì một lần deployment mới.

## 9. Test evidence: chỉ tin những subject đã được kiểm tra

Một câu “staging tests Passed” có thể chưa đủ nếu test chạy trên D-cũ hoặc config khác.

| Evidence | Subject cần ghi | Giá trị sử dụng |
| --- | --- | --- |
| Unit/static tests | Source commit C hoặc build run B | Đánh giá mã nguồn/build |
| Artifact smoke test | Image digest D | Chứng minh D khởi động/đáp ứng trong môi trường test |
| Integration/contract tests | D + config/environment cụ thể | Kiểm tra tương tác thực theo scope |
| Performance/load tests | D + workload profile + environment | Bằng chứng phi chức năng có giới hạn |
| Provenance | Subject digest D và build inputs | Nguồn gốc artifact |
| SBOM | Subject digest D + tool/scope | Danh sách thành phần để kiểm soát rủi ro |
| Signature/attestation | Digest D/statement được ký | Integrity và signer identity để verifier đánh giá |
| Release approval | Digest D + target + đôi khi config revision | Quyết định thẩm quyền |
| Post-deploy health | Observed runtime revision D+P | Kết quả khi thực thi tại môi trường đích |

### 9.1. Không “mượn” report của artifact khác

Nếu staging chạy digest D1 nhưng production request dùng D2, mọi test report gắn D1 phải được đánh giá lại; không cho D2 tự thừa hưởng chúng chỉ vì cùng release tag. Một số source-level tests có thể được tái sử dụng **khi subject và policy khớp**, nhưng không gọi report đó là artifact-level evidence của D2.

### 9.2. Loại bằng chứng có thể dùng lại

Một kết quả CI trusted build của digest D có thể dùng lại khi promote D sang staging và production, **nếu policy version hiện hành chấp thuận điều kiện của evidence ấy**. Các tests phụ thuộc môi trường (smoke, load, access control) cần chạy lại hoặc cung cấp bằng chứng riêng theo target.

### 9.3. Chứng cứ có thể hết hiệu lực

Một vulnerability feed mới, signer bị thu hồi hoặc test policy thay đổi có thể khiến artifact D từng đủ điều kiện nhưng nay bị chặn. Release service nên **đánh giá ở thời điểm quyết định**, ghi policy revision và xử lý các deployments đã tồn tại bằng incident/exception workflow, không âm thầm xóa lịch sử.

## 10. Quyền và ranh giới tin cậy trước khi promote

~~~mermaid
flowchart TD
    CI["Trusted CI identity: publish D"] --> REG["Artifact registry"]
    REG --> CAND["Verified candidate D"]
    DEV["Developer/service owner"] --> REQUEST["Promotion request"]
    CAND --> RELEASE["Release policy authority"]
    REQUEST --> RELEASE
    RELEASE -->|"Allowed"| CD["CD identity: deploy/pull D"]
    RELEASE -->|"Blocked"| ERROR["Reason + next action"]
    CD --> RUN["Environment workload: pull-only"]
~~~

| Principal | Cho phép thường gặp | Không mặc định cho phép |
| --- | --- | --- |
| Developer team owner | Xem candidate, yêu cầu promote theo role | Push production registry trực tiếp |
| Trusted CI publish job | Publish artifact đúng repository | Admin registry, deploy mọi environment |
| Untrusted PR job | Test trong sandbox giới hạn | Ký release/push protected repository |
| Release service | Verify digest/evidence, ghi quyết định | Tự thay bytes artifact |
| CD/GitOps controller | Apply digest/config theo target và policy | Build lại image để deploy |
| Runtime pull principal | Pull đúng artifact/repository được phép | Push hoặc delete artifact |
| Platform operator | Vận hành registry/CD và incident | Tự bỏ qua data ownership/approval |
| Security/approval authority | Cập nhật policy/duyệt theo quyền | Tự sửa test result/provenance |

### 10.1. Publish không cấp quyền production

CI đã push D thành công không có nghĩa D được sản xuất. Production authorization phụ thuộc release policy, environment scope, classification, owner và các gate. CD/admission nên thực thi điều kiện quan trọng tại **đích**, không chỉ dựa trên một nút của portal.

### 10.2. Không cho workflow bất kỳ tự xin môi trường

<code>targetEnvironmentRef</code> phải resolve qua catalog/permission. Không để caller nhập cloud account ID, raw kubeconfig hoặc CD project admin URL để integration token thực thi thay họ.

## 11. Environment contract: các môi trường khác nhau cần những gì?

Một luồng promotion chuẩn nên công bố **bộ yêu cầu theo environment class**:

| Điều kiện | Development/sandbox | Staging | Production |
| --- | --- | --- | --- |
| Build provenance | Theo trust profile | Bắt buộc với candidate chuẩn | Bắt buộc, trusted builder |
| Test suites | Phản hồi nhanh và unit | Integration/contract/smoke | Release suite và môi trường-specific checks |
| Artifact digest | Khuyến khích/bắt buộc trong golden path | Bắt buộc | Bắt buộc |
| SBOM/signature | Theo product class | Kiểm tra theo policy | Kiểm chứng theo policy production |
| Approval | Có thể tự động | Thường tự động khi đủ policy | Risk-based/owner/change approval |
| Network/identity | Non-prod scopes | Staging identity | Production-scoped identity |
| Config secret refs | Dev | Staging | Production, không lộ secret |
| Rollout | Direct hoặc basic rolling | Rolling/canary test | Progressive, canary/rollback strategy |
| Observability | Build/runtime logs | Smoke + health | SLO, error budget, on-call |
| Retention | Ngắn hơn nếu hợp lệ | Gắn candidate/release | Bảo vệ đang chạy và rollback candidates |

Đây là **khung ví dụ**, không phải quy định cho mọi ngành. Không nên copy các gate production nặng vào từng thử nghiệm cá nhân nếu làm chậm feedback vô ích. Ngược lại, không dùng chính sách sandbox để phát hành production.

### 11.1. Staging có vai trò gì?

Staging có thể kiểm tra **hành vi của D khi được deploy với cấu hình tương tự production**, network/auth, migration compatibility và rollout mechanism. Nhưng staging có thể khác data volume, IAM, region, traffic và downstream, vì thế test ở staging **không thay thế** production admission và post-deploy checks.

### 11.2. Promotion giữa environments không bắt buộc tuyến tính tuyệt đối

Một tổ chức có thể có đường dev → QA → staging → production hoặc sandbox → integration → production-canary → production. Có thể hỗ trợ hotfix với policy riêng. Cần công bố **đồ thị môi trường và các gate** thay vì hardcode “mọi nơi đều qua ba bước” khi kiến trúc thật khác.

## 12. Tách runtime config khỏi image

Đây là điều kiện để một digest thực sự dùng lại được.

### 12.1. Những phần nên đưa vào runtime configuration

- Logical database/queue/resource binding refs.
- Feature flags và application settings.
- Environment-specific endpoint/domain theo contract.
- Workload identity, IAM và secret references.
- Replica/resources/timeouts theo environment class.
- Network/route và policy attachment.
- Canary percentage, rollout profile và health objectives.

### 12.2. Một configuration revision tham khảo

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    gitopsRepositoryRef: repository:org-rental/deploy-config
    gitopsCommit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
    policyRevisionRef: policy:org-rental/workload-prod-v6
  runtime:
    replicas: 3
    databaseRef: logical-db:org-rental/booking-production
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
    featureFlagsRef: feature-flags:org-rental/booking-prod-22
  rolloutProfileRef: rollout-profile:org-rental/production-canary
status:
  phase: Resolved
~~~

Không lưu plaintext secrets trong manifest, image, attestations, portal hay CI logs. **Secret rotation** có thể thay runtime behavior mà không đổi image digest hoặc GitOps commit; cần theo dõi version metadata an toàn và observed state.

### 12.3. Khi build-time config là bắt buộc

Một số frontend bundle hoặc binary cần thông số nhúng tại build time. Khi đó:

- Tìm cách dùng runtime configuration nếu phù hợp.
- Nếu phải bake config, xác định **artifact variant** và digest riêng.
- Đừng tự tuyên bố các variants khác nhau là “cùng artifact”.
- Tạo evidence và release policy tương ứng từng variant.
- Nêu giới hạn build-once trong product contract để developer không hiểu sai.

Cố ép một image có plaintext production secret “để thăng cấp cho tiện” là anti-pattern bảo mật.

## 13. PromotionRequest: yêu cầu tự phục vụ có kiểm soát

Một yêu cầu phát hành có thể trỏ tới **artifact record, target environment và configuration revision**.

~~~yaml
apiVersion: idp.example/v1
kind: PromotionRequest
metadata:
  name: booking-api-prod-42
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  artifactRef: artifact:org-rental/artifact-booking-api-build-381
  expectedDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  sourceEnvironmentRef: environment:org-rental/staging
  targetEnvironmentRef: environment:org-rental/production
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  reason: "Phat hanh booking API theo change da duoc kiem chung"
~~~

Đây là **request intent**, không phải chứng cứ đã thành công. Có thể không cần source environment nếu release policy cho phép một artifact verified đi trực tiếp vào target; khi có field source, phải biết policy yêu cầu **bằng chứng từ môi trường nguồn** hay chỉ cần ghi provenance.

### 13.1. Tại sao có <code>expectedDigest</code>?

Nếu người dùng chọn một artifact record nhưng mapping bị thay do dữ liệu bất nhất, <code>expectedDigest</code> cho phép server phát hiện xung đột. Server vẫn phải **tự truy và xác minh registry object**, không tin digest do client gửi để tự phê duyệt.

### 13.2. Quyền ghi được giới hạn

Caller có thể xin promotion nhưng không được gửi <code>status.phase=Succeeded</code>, <code>approvalGranted=true</code>, <code>signatureVerified=true</code> hoặc <code>runtimeReady=true</code>. Đây là observed/authority-owned fields.

## 14. PromotionDecision và ReleaseRecord

~~~yaml
apiVersion: idp.example/v1
kind: PromotionDecision
metadata:
  id: decision-booking-prod-42
spec:
  requestRef: promotion-request:org-rental/booking-api-prod-42
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  targetEnvironmentRef: environment:org-rental/production
  approvedConfigRevisionRef: config-revision:org-rental/booking-production-19
  policyRevisionRef: policy:org-rental/release-prod-v5
  evaluatedEvidenceRefs:
    - test-report:org-rental/booking-api-381
    - provenance:org-rental/booking-api-381
    - signature:org-rental/booking-api-381
    - staging-verification:org-rental/booking-api-42
  approvalRef: approval:org-rental/change-42
status:
  decision: Allowed
  evaluatedAt: "2026-12-01T09:00:00Z"
~~~

Sự tồn tại của một record được đặt tên như trên **không bảo đảm** quyết định thật nếu không được tạo bởi policy authority có quyền. Field status phải được kiểm soát và audit.

### 14.1. Quyết định gắn với những gì?

Tối thiểu nên ghi:

- Artifact digest D.
- Target environment/class.
- Configuration revision hoặc ranh giới config được phê duyệt nếu có.
- Policy revision và data snapshot/evidence refs được dùng.
- Caller, approver và thời điểm.
- Các điều kiện còn phải xác minh tại deployment.
- Expiry/revocation behavior khi chính sách yêu cầu.

Nếu approval chỉ cho D+P19, không được dùng approval đó để triển khai D với P22 nếu P22 thay đổi rủi ro quan trọng.

### 14.2. Promotion result không thay thế deployment result

Promotion service có thể trả <code>Eligible</code> trong khi GitOps PR chưa merge hoặc runtime chưa hội tụ. Portal phải cho phép xem riêng **eligibility**, **deployment operation** và **runtime observed revision**.

## 15. Trạng thái của một luồng thăng cấp

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> AwaitingEvidence: Missing required evidence
    Validating --> AwaitingApproval: Policy requires approval
    Validating --> Eligible: Gates passed
    AwaitingEvidence --> Validating: Evidence resolved
    AwaitingApproval --> Eligible: Approved and revalidated
    Validating --> Rejected: Policy denied
    AwaitingApproval --> Rejected: Approval denied
    Eligible --> Dispatching: Target deployment requested
    Dispatching --> Progressing: CD acknowledged
    Progressing --> Ready: Target digest/config observed healthy
    Progressing --> Failed: Rollout failed
    Dispatching --> Unknown: Dispatch result uncertain
    Unknown --> Progressing: Reconciled
    Failed --> [*]
    Rejected --> [*]
    Ready --> [*]
~~~

Đây là một **state machine minh họa tổng hợp**. Hệ thống thực tế nên có **PromotionOperation**, **ReleaseEligibility** và **DeploymentOperation** độc lập để không gây nhầm rằng <code>Ready</code> thuộc bản thân quyết định policy. Nếu dùng state machine tổng hợp trong UI, phải ghi rõ sub-status của từng nguồn.

### 15.1. Accepted khác Eligible và Ready

- <code>Accepted</code>: API nhận request.
- <code>Eligible</code>: policy chấp thuận artifact cho target.
- <code>Dispatched</code>: yêu cầu đã được gửi tới CD/GitOps.
- <code>Progressing</code>: runtime đang hội tụ.
- <code>Ready</code>: digest/config/health đã được xác nhận đúng target revision.
- <code>Unknown</code>: không có đủ chứng cứ; không đồng nghĩa Failed.

### 15.2. Định nghĩa terminal rõ

Một operation có thể kết thúc ở <code>Succeeded/Failed/Cancelled/Rejected</code>; <code>AwaitingApproval</code> thường là trạng thái chờ, nhưng phải có timeout/expiry và next action. Không tạo client chờ vô hạn khi một approver rời công ty.

## 16. API self-service: request, inspect, promote

Các endpoint minh họa:

~~~http
GET  /api/v1/components/{componentId}/release-candidates
GET  /api/v1/artifacts/{artifactId}/eligibility?environment=production
POST /api/v1/promotions
GET  /api/v1/promotions/{promotionId}
GET  /api/v1/operations/{operationId}
GET  /api/v1/deployments/{deploymentId}/revision
POST /api/v1/deployments/{deploymentId}:rollback
~~~

Tên endpoint phụ thuộc thiết kế tổ chức. Không nhất thiết phải có hành động rollback trực tiếp cho caller nếu chỉ CD/GitOps controller được quyền thay desired deployment.

### 16.1. Ví dụ request

~~~http
POST /api/v1/promotions HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-d-prod-p19-change42

{
  "componentRef": "component:org-rental/booking-api",
  "artifactRef": "artifact:org-rental/artifact-booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "targetEnvironmentRef": "environment:org-rental/production",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-canary"
}
~~~

### 16.2. Accepted response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-promote-42

{
  "promotionId": "promotion-booking-prod-42",
  "operationId": "op-promote-42",
  "phase": "Validating",
  "links": {
    "operation": "/api/v1/operations/op-promote-42",
    "promotion": "/api/v1/promotions/promotion-booking-prod-42"
  }
}
~~~

Không trả <code>200 Ready</code> chỉ vì request hợp lệ. Policy, registry replication hoặc approval có thể chưa hoàn tất.

### 16.3. Error envelope hữu dụng

~~~json
{
  "error": {
    "code": "PROMOTION_EVIDENCE_MISSING",
    "category": "policy",
    "message": "Artifact chưa có bằng chứng đủ điều kiện production.",
    "retryable": false,
    "artifactRef": "artifact:org-rental/artifact-booking-api-build-381",
    "violations": [
      {
        "requirement": "STAGING_SMOKE_TEST_FOR_DIGEST",
        "reason": "EVIDENCE_SUBJECT_NOT_FOUND"
      }
    ],
    "nextActions": [
      {
        "action": "RUN_APPROVED_STAGING_VERIFICATION",
        "label": "Chạy kiểm chứng staging cho digest đã chọn"
      }
    ],
    "requestId": "req-promotion-42"
  }
}
~~~

Lỗi phải giải thích **vi phạm nào, thuộc quyền ai sửa, có được retry hay không**; không tiết lộ nội dung của tài nguyên khác tenant.

## 17. Promotion pipeline: các gate được thực thi ở đâu?

Một pipeline promotion hợp lý:

~~~mermaid
flowchart TD
    REQUEST["Promotion request D + target E + config P"] --> AUTH["Authn/Authz + ownership + tenant"]
    AUTH --> DIGEST["Registry: verify digest D exists"]
    DIGEST --> TRUST["Provenance/signature/SBOM checks"]
    TRUST --> TEST["Required tests + staging evidence"]
    TEST --> CONFIG["Validate config P and environment policy"]
    CONFIG --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Có"| WAIT["Approval workflow"]
    APPROVAL -->|"Không"| DECIDE["Promotion policy decision"]
    WAIT --> DECIDE
    DECIDE -->|"Allowed"| DISPATCH["CD/GitOps desired D + P"]
    DECIDE -->|"Denied"| BLOCK["Blocked + reason/next action"]
    DISPATCH --> OBS["Observe rollout and target digest"]
    OBS --> HEALTH{"Current revision Ready?"}
    HEALTH -->|"Có"| SUCCESS["Deployment success"]
    HEALTH -->|"Không"| REMEDIATE["Investigate / pause / rollback"]
~~~

### 17.1. Gate trước khi thăng cấp

- Artifact tồn tại và không bị quarantine/revoked.
- Repository/source/caller/target hợp lệ.
- Builder identity, provenance và signature đáp ứng policy.
- Required tests liên kết đúng subject.
- Không có vulnerability/license blocker theo risk policy.
- Staging hoặc previous-stage evidence còn hiệu lực nếu bắt buộc.
- Config revision được phép với target và không lộ secrets.
- Approval/changepolicy hợp lệ.

### 17.2. Gate ở deployment/admission

Đừng chỉ kiểm tra tại portal. CD/admission ở đích nên xác minh release eligibility, digest và workload policy phù hợp; nó ngăn một caller bypass portal để deploy image chưa phê duyệt.

### 17.3. Gate sau rollout

- Observed runtime digest khớp desired digest.
- Cấu hình hiệu lực đúng revision được chấp thuận trong khả năng quan sát.
- Readiness/health theo contract.
- Canary metrics so với baseline và ngưỡng được công bố.
- Rollout không làm vi phạm SLO/critical dependencies.

Một gate post-deploy thất bại không làm CI BuildRun từ Succeeded thành Failed; nó là thất bại của deployment/release operation hiện tại.

## 18. Tách approval khỏi verification

Người phê duyệt có thể cho phép rủi ro triển khai trong change window, nhưng **không thể biến signature sai thành signature đúng**. Ngược lại, image được ký chính xác cũng không tự được phép phát hành production.

| Quyết định | Chủ thể | Ví dụ |
| --- | --- | --- |
| Artifact integrity | Registry/verifier | Digest tồn tại, signature subject khớp |
| Source/build trust | Supply-chain policy | Trusted builder/approved source |
| Tests accepted | Quality policy | Required suites đúng subject |
| Configuration valid | Platform/security policy | Network/IAM/secret references |
| Change approval | Authorized approver/workflow | Thời điểm và rủi ro kinh doanh |
| Deployment permission | Environment/CD authority | Component/target đã được cấp quyền |
| Rollout healthy | Runtime/CD observer | SLO và Ready conditions |

### 18.1. Tránh hai approval authority cạnh tranh

Nếu CD hiện hữu đã có production environment approval, IDP nên **ủy quyền/hiển thị** trạng thái của authority đó hoặc có thiết kế phân lớp approvals được công bố. Không tạo thêm một Boolean approved riêng ở portal rồi cho phép bypass native approval.

### 18.2. Phê duyệt đúng subject và scope

Một approval có thể gắn với D, P19, production region A, policy v5 và thời gian hiệu lực. Nếu đổi target region hoặc config quan trọng, cần xem approval còn phù hợp không; không coi “đã duyệt booking-api” là quyền vô hạn.

## 19. Các mô hình tổ chức môi trường và promotion graph

~~~mermaid
flowchart LR
    C["Verified candidate D"] --> DEV["dev/sandbox"]
    DEV --> INT["integration"]
    INT --> STAGING["staging"]
    STAGING --> CANARY["production canary"]
    CANARY --> PROD["production full"]
    C --> HOTFIX["Emergency exception path"]
    HOTFIX --> CANARY
~~~

Đây là graph minh họa. Đường emergency không được mặc định **bỏ chữ ký/provenance hoặc truy cập production không kiểm soát**. Nó có thể thay bước xét duyệt hoặc thời gian quan sát theo quy trình break-glass đã được quản trị.

### 19.1. Graph có policy trên cạnh

Thay vì hardcode một chuỗi stage cố định, có thể mô hình các **promotion edges**:

| Cạnh | Điều kiện minh họa | Người quyết định |
| --- | --- | --- |
| Candidate → development | Build profile và quyền môi trường | Developer/IDP policy |
| Development → staging | Required integration/contract checks | Quality policy |
| Staging → production canary | Provenance + approval + staging evidence | Release authority |
| Canary → production full | Canary health/SLO gates | CD progressive controller |
| Production → region B | Regional capacity/compliance/pull readiness | Release/environment policy |
| Emergency → production canary | Break-glass scope + audit + baseline security | Authorized incident workflow |

Cạnh có thể tham chiếu **đúng artifact digest và configuration revision**, không chỉ tên của stage nguồn.

### 19.2. Không gắn “đã qua staging” vĩnh viễn với artifact

Nếu staging evidence từ D+S cũ không còn phù hợp với production policy mới, cần kiểm chứng lại hoặc bổ sung evidence. Một nhãn “passed-staging” không có subject, timestamp và policy revision là tín hiệu không đủ tin cậy.

## 20. Progressive delivery: production canary và rollout

Một promotion production không nhất thiết chuyển 100% traffic ngay. CD có thể triển khai D tới canary và theo dõi trước khi tăng dần.

~~~mermaid
stateDiagram-v2
    [*] --> Admitted
    Admitted --> Canary
    Canary --> Evaluate
    Evaluate --> Paused: Metric inconclusive
    Paused --> Evaluate: Resume after review
    Evaluate --> Expand: Health gates passed
    Evaluate --> Aborted: Health gates failed
    Expand --> Complete: All targets Ready
    Expand --> Aborted: Regression
    Complete --> [*]
    Aborted --> [*]
~~~

### 20.1. Các tín hiệu chọn gate

| Tín hiệu | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| HTTP/server error rate | Lỗi yêu cầu | Phân biệt app và dependency |
| Latency p95/p99 | Ảnh hưởng người dùng | Cần lưu lượng đủ đại diện |
| Pod readiness/restarts | Sức khỏe container | Không thay thế business SLO |
| Queue lag/retry rate | Worker/consumer behavior | Có thể tăng do upstream |
| Database errors/connections | Data-path regression | Migration và pool config |
| Business success rate | Đơn đặt chỗ thành công | Cần ngữ cảnh và privacy |
| Resource utilization | CPU/memory/GC | So với baseline/workload |
| Alert/incident severity | Rủi ro vận hành | Phải gắn thời điểm/ảnh hưởng |

**Không tự đưa ra ngưỡng 1% lỗi hoặc 5 phút quan sát như quy tắc phổ quát.** Ngưỡng, thời gian và hành động phải dựa trên SLO, traffic, lớp dịch vụ và mức chấp nhận rủi ro.

### 20.2. Canary trên cùng digest, khác traffic scope

Canary và full deployment đều dùng D. Khác biệt là **tỉ lệ traffic, replica count và rollout state**, không phải build image mới. Nếu D chỉ có 1/20 replicas, trạng thái tổng thể nên nói rõ “canary running” thay vì “production full Ready”.

### 20.3. Khi kết quả canary chưa chắc chắn

Traffic quá thấp, telemetry bị lỗi hoặc metric nhiễu → cần trạng thái <code>Inconclusive/Paused</code> hoặc quyết định review; không tự đánh Passed hoặc Failed khi không có đủ bằng chứng.

## 21. Desired, effective và observed: tránh false green

Một DeploymentIntent được admitted không có nghĩa runtime đã hội tụ.

~~~yaml
metadata:
  id: deploy-booking-prod-42
  generation: 5
spec:
  environmentRef: environment:org-rental/production
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-production-19
effective:
  resolvedGeneration: 5
  policyRevisionRef: policy:org-rental/release-prod-v5
  rolloutProfileRef: rollout-profile:org-rental/production-canary
status:
  phase: Progressing
  observedGeneration: 4
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-production-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: PreviousRevisionHealthy
      status: "True"
      reason: ServingTraffic
~~~

Ở đây production **đang phục vụ bản cũ**; không nên báo deploy D/P19 đã thành công.

### 21.1. Khái niệm quan trọng

- **Desired:** D+P19 được yêu cầu.
- **Effective:** D+P19 đã được policy/placement/rollout resolve.
- **Observed:** runtime thực xác nhận digest/config nào.
- **Ready:** tập điều kiện bắt buộc cho revision hiện hành đã đạt.
- **Operation succeeded:** một lần thay đổi đã hoàn tất theo contract; không thay lịch sử build.

### 21.2. Policy đổi độc lập với desired

Cùng DeploymentIntent generation 5, release policy có thể đổi sang v6. Muốn kết luận production đạt yêu cầu mới, cần theo dõi **effective/policy revision** và observation phù hợp, không chỉ so generation.

### 21.3. Stale observation

Nếu CD không truy vấn được, <code>lastObservedAt</code> quá cũ phải dẫn tới <code>Unknown/Stale</code> theo freshness policy, không giữ “Ready” vô thời hạn.

## 22. GitOps integration: thăng cấp bằng desired source

Nếu CD sử dụng GitOps, IDP không nên patch trực tiếp Kubernetes để đổi image. Luồng đúng thường là tạo change trong repository quản lý **desired deployment**.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Promotion API
    participant POL as Release Policy
    participant REG as Artifact Registry
    participant GIT as GitOps Repo
    participant CD as CD Reconciler
    participant RUN as Runtime
    Dev->>IDP: Promote artifact D to production
    IDP->>REG: Verify digest D and evidence
    IDP->>POL: Evaluate D + config P + target
    POL-->>IDP: Allowed + decisionRef
    IDP->>GIT: Create change/PR pinning D + P
    GIT-->>IDP: Change ID, status
    GIT->>CD: Desired commit after merge
    CD->>RUN: Reconcile image D + config P
    RUN-->>CD: Observed digest/config/health
    CD-->>IDP: Verified deployment status
    IDP-->>Dev: Promotion + rollout outcome
~~~

### 22.1. Hai commits khác nhau

- **Application commit C:** source tạo artifact D.
- **GitOps config commit G:** desired deployment thay sang D và P.

Không lẫn hai commit. Một config-only change có thể tạo GitOps commit mới dù image D không đổi.

### 22.2. Merged không đồng nghĩa Ready

PR merged chỉ chứng minh desired source đã thay. CD controller có thể chưa đồng bộ, không pull được digest hoặc rollout lỗi. IDP phải đợi **observed revision** từ CD/runtime.

### 22.3. Không có hai writers

Nếu GitOps đang quản lý <code>booking-api</code>, việc IDP trực tiếp patch image ở cluster có thể bị GitOps revert ngay. Chọn **một đường ghi** cho cùng resource/field; migration authority cần cutover có kiểm soát.

## 23. Registry models: một kho, trust zones và mirror

### 23.1. Mẫu A — Một immutable registry

Artifact D được lưu một lần. Release service cho phép runtime staging/production pull theo policy. Ưu điểm: ít duplicate content; cần kiểm soát entitlement để một target không tự pull artifact chưa được release.

### 23.2. Mẫu B — Repository theo stage hoặc trust zone

Một candidate D được publish vào build repository, sau đó promotion service **copy cùng content** sang release repository. Quyền ghi/đọc được chia theo trust zone. Mục tiêu có thể hỗ trợ governance và network isolation tốt hơn nhưng cần đối soát object thật.

### 23.3. Mẫu C — Multi-region replica

Artifact D được replica gần runtime production. Cần theo dõi <code>SourceVerified</code>, <code>TargetObjectAvailable</code>, <code>TargetDigestVerified</code>, <code>TargetPullAuthorized</code> trước rollout.

| Trạng thái | Có thể deploy theo target mirror chưa? |
| --- | --- |
| Source D verified, target chưa có | Chưa, trừ khi policy cho phép đường pull source phù hợp |
| Target có tag giống nhưng chưa kiểm digest | Chưa đủ |
| Target có digest D và quyền pull hợp lệ | Có điều kiện, còn release/admission/health |
| Target digest thay do manifest rewrite | Cần đánh giá lại content identity/evidence |
| Target artifact bị quarantine | Không deploy mới theo policy |
| Target pull token đã hết hạn | Chưa usable dù bytes tồn tại |

### 23.4. Digest thay khi copy: cần nói đúng

Không phải mọi công cụ mirror/copy giữ nguyên manifest bytes; media type conversion, manifest rewrite hoặc index modification có thể làm digest thay.

- Nếu target giữ nguyên manifest/index bytes và digest, kiểm chứng D như đã công bố.
- Nếu digest thành D2, **D2 là content identity khác**. Phải xác định D2 khác ra sao, kiểm tra bytes/semantics và tạo/xác minh attestation/eligibility liên kết đúng D2.
- Không nói “đã deploy cùng digest D” khi runtime thực sử dụng D2.
- Nếu mục tiêu sản phẩm là **same artifact identity**, hãy chọn công cụ/đường đi giữ digest hoặc công bố rõ khả năng giới hạn.

## 24. OCI multi-platform: thăng cấp đúng subject

Một OCI image có thể là manifest đơn cho một platform hoặc image index chứa nhiều platform manifests.

~~~text
OCI image index digest I
    ├── linux/amd64 manifest digest A
    └── linux/arm64 manifest digest B

Production rollout tham chiếu I.
Runtime theo node architecture chọn A hoặc B.
~~~

Nếu tests mới chạy trên amd64 nhưng production có arm64 nodes, không được tự gán “mọi platform đều đã test đầy đủ” cho I. Build profile/release policy phải có **supported platform matrix** và evidence cho từng target theo nhu cầu.

### 24.1. Tránh tag mutable trong deployment

Release UI có thể cho chọn tag để con người dễ tìm, nhưng server phải **resolve digest I/D tại thời điểm admission** và pin digest. Khi tag đổi giữa approval và rollout, deployment vẫn dùng content được approve hoặc báo xung đột nếu contract yêu cầu.

### 24.2. Chữ ký gắn subject cụ thể

Verifier phải xác minh chữ ký/provenance khớp digest mà deployment sẽ pull, với signer/trust root được phê duyệt. Một chữ ký cho digest A không tự động chứng thực digest I hoặc B trong mọi policy.

## 25. Idempotency, concurrency và race conditions

Luồng promotion dài, dễ bị retry, timeout và nhiều người cùng thao tác.

### 25.1. Retry cùng request

~~~text
Caller POST /promotions với key K, payload (D, prod, P19).
IDP tạo operation O42.

Client timeout, gửi lại cùng K và payload.
→ Trả cùng O42 / trạng thái hiện tại.

Caller dùng cùng K nhưng đổi digest thành D2.
→ Conflict, không tái sử dụng O42 cho intent khác.
~~~

<code>Idempotency-Key</code> cần scope theo caller/tenant/action và request fingerprint. Không chỉ dựa vào tag hoặc commit.

### 25.2. Hai promotions cạnh tranh

Giả sử người A muốn D1→production và người B muốn D2→production. Nếu cả hai ghi cùng deployment desired source mà không có concurrency control, request cũ có thể ghi đè request mới.

Giải pháp:

- Truy desired deployment revision/ETag.
- Áp dụng optimistic concurrency hoặc một release queue/lock theo component+environment.
- Xác định ordering và supersession semantics.
- Khi thay đổi đã lỗi thời, báo <code>CONCURRENT_PROMOTION_CONFLICT</code> thay vì âm thầm ghi đè.
- Ghi actor và affected operation IDs.

### 25.3. Dispatch result unknown

Nếu API gọi CD thành công nhưng mất kết nối trước khi lưu native deployment ID, retry mù có thể tạo hai rollout. Giữ <code>DispatchUnknown</code> và tra native operation theo correlation/desired revision trước khi phát lại. Không hứa exactly-once execution khi backend không hỗ trợ.

### 25.4. Webhook có thể đến lặp/đến trễ

Event <code>RolloutCompleted</code> cho generation 4 đến sau event gen5 <code>Progressing</code> không chứng minh gen5 đã Ready. Luôn đối chiếu <code>deployment ID + generation/effective revision + source</code> trước khi update observed state.

## 26. Phân loại lỗi và next action

| Error code minh họa | Điều gì sai? | Ai xử lý / bước tiếp theo |
| --- | --- | --- |
| <code>ARTIFACT_NOT_FOUND</code> | Registry không có digest đã chọn | Kiểm tra ref/retention, platform/CI owner |
| <code>ARTIFACT_DIGEST_MISMATCH</code> | Content/evidence không khớp | Dừng, điều tra integrity |
| <code>UNTRUSTED_BUILDER</code> | Builder identity không đủ trust | Rebuild bằng trusted profile |
| <code>REQUIRED_TEST_EVIDENCE_MISSING</code> | Thiếu test subject phù hợp | Chạy kiểm chứng bổ sung |
| <code>STAGING_VERIFICATION_STALE</code> | Evidence staging quá cũ hoặc khác revision | Chạy lại staging tests theo policy |
| <code>ARTIFACT_QUARANTINED</code> | Artifact bị chặn phát hành | Security/owner remediation |
| <code>CONFIG_POLICY_DENIED</code> | Config P vi phạm ranh giới environment | Sửa config/secret/IAM refs |
| <code>APPROVAL_REQUIRED</code> | Chưa có quyết định đủ thẩm quyền | Xin approval |
| <code>APPROVAL_EXPIRED</code> | Approval không còn hiệu lực | Tái phê duyệt theo policy |
| <code>NOT_AUTHORIZED_FOR_TARGET</code> | Caller không có quyền production | Kiểm tra entitlement/team |
| <code>REGISTRY_REPLICATION_PENDING</code> | Target chưa có image D | Chờ verified target hoặc dùng fallback được phép |
| <code>RUNTIME_PULL_DENIED</code> | CD/node không có pull quyền | Sửa scoped grant/token |
| <code>PROMOTION_CONFLICT</code> | Desired revision đổi trong lúc request | Đọc revision mới rồi review lại |
| <code>DEPLOYMENT_DISPATCH_UNKNOWN</code> | Không rõ CD đã nhận chưa | Reconcile native request |
| <code>ROLLOUT_HEALTH_FAILED</code> | Canary/rollout không đáp ứng SLO | Pause/rollback/runbook |
| <code>OBSERVATION_STALE</code> | CD/runtime không cập nhật trạng thái | Không giả Ready; điều tra telemetry |
| <code>ROLLBACK_INCOMPATIBLE</code> | Bản cũ không tương thích dữ liệu/config hiện tại | Forward-fix hoặc migration plan |

### 26.1. Error envelope

~~~json
{
  "error": {
    "code": "RUNTIME_PULL_DENIED",
    "category": "deployment",
    "message": "Runtime production chưa được phép tải artifact đã chọn.",
    "retryable": false,
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "targetEnvironmentRef": "environment:org-rental/production",
    "nextActions": [
      {
        "action": "VERIFY_RUNTIME_PULL_GRANT",
        "label": "Kiểm tra quyền pull của runtime tại môi trường đích"
      }
    ],
    "operationId": "op-promote-42",
    "requestId": "req-promotion-42"
  }
}
~~~

Định nghĩa retryable nên dựa vào bản chất lỗi; ví dụ registry timeout có thể retry có backoff, còn authz denied cần sửa quyền trước. Không hiển thị secret values hoặc cấu hình tenant khác trong error.

## 27. Rollback và forward-fix khi production gặp sự cố

Sau canary, D mới có thể gây lỗi. “Rollback” phải xác định rõ quay về **artifact nào, config nào và trạng thái dữ liệu nào**.

### 27.1. Known-good deployment

~~~yaml
# Known-good record minh hoa
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
knownGood:
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  configurationRevisionRef: config-revision:org-rental/booking-production-18
  releaseRef: release:org-rental/booking-api-prod-41
  observedHealthRef: health:org-rental/booking-prod-41
  verifiedAt: "2026-11-30T17:00:00Z"
~~~

Một **known-good** không phải chỉ là tag <code>previous</code>. Nó cần digest, config, policy/approval và observed health với timestamp.

### 27.2. Rollback là deployment operation mới

1. Dừng hoặc pause rollout hiện tại.
2. Kiểm tra bản known-good còn trong registry và được quyền pull.
3. Kiểm tra compatibility của DB schema, event contract, feature flags và secrets.
4. Xin approval/emergency authorization theo policy.
5. Tạo deployment intent mới tới digest/config cũ; giữ lịch sử.
6. Quan sát runtime thực quay về và đạt health.
7. Ghi incident, causality analysis và khắc phục.

### 27.3. Tại sao rollback không luôn an toàn?

Nếu D mới đã ghi dữ liệu theo schema mới không backward compatible, D cũ có thể không đọc được. Hoặc D cũ chứa lỗ hổng vừa bị thu hồi. Khi đó cần **forward-fix**, compatibility shim hoặc data recovery workflow, không ép rollback để UI có màu xanh.

### 27.4. Artifact retention cho rollback

Production image D và các known-good rollback candidates phải được giữ theo policy. Garbage collection cần truy release/deployment refs và holds, không xóa chỉ vì tag già.

## 28. Cấu hình và database migration khi thăng cấp

Artifact D không đổi giữa staging/production, nhưng thay đổi dữ liệu có thể làm rollback phức tạp.

### 28.1. Thứ tự rollout với database schema

Một migration tương thích thường theo **expand → migrate → contract**:

1. Mở rộng schema để cả phiên bản ứng dụng cũ và mới có thể hoạt động.
2. Deploy application D mới, quan sát.
3. Chuyển dữ liệu/traffic theo kế hoạch.
4. Thu hồi cột/hành vi cũ chỉ sau khi consumer cũ không còn phụ thuộc.

Không phải mọi DB change đều theo được mô hình này; cần xác nhận schema, data volume, locking, rollback envelope và người chịu trách nhiệm.

### 28.2. Không gộp migration package tùy tiện vào image

Một service có thể phát hành **application image** và **migration bundle** là hai artifacts riêng, có digest/evidence riêng và ordering contract. Nếu migration chạy trong image, vẫn cần ghi rõ operation, kết quả và tính idempotent. Không nên tự chạy destructive migration khi mỗi pod khởi động mà không có điều phối.

### 28.3. Staging test không chứng minh prod data compatibility

Staging có thể ít data hoặc quyền khác. Production gate cần đánh giá khả năng migration dữ liệu thật, SLO và phương án phục hồi. Không hứa “không downtime” chỉ vì D đã boot trên staging.

## 29. Hotfix và đường ngoại lệ

Sự cố production có thể cần hotfix trước khi hoàn tất chu trình staging dài. Một lộ trình khẩn cấp **vẫn phải xác định artifact D-hotfix, trusted builder, digest và thẩm quyền release**.

~~~text
Incident opens
  → protected hotfix source C-hotfix
  → trusted CI build → D-hotfix
  → minimum required tests/evidence theo emergency policy
  → emergency approval có owner + expiry + audit
  → production canary theo giới hạn an toàn
  → verify observed digest/health
  → follow-up tests, review và closure
~~~

### 29.1. Không “fix production” bằng cách push lại cùng tag

Nếu image thay bytes nhưng giữ tag <code>production</code>, audit và rollback khó tin. Hãy tạo artifact digest mới, record mới và release decision riêng.

### 29.2. Break-glass cần thu hồi và kiểm toán

Một emergency approval có thể rút ngắn thời gian chờ nhưng phải có scope, lý do, approver, time limit, incident reference và follow-up. Không biến đường khẩn cấp thành con đường mặc định bỏ test/provenance.

### 29.3. Bảo đảm những environment khác không bị quên

Sau hotfix production, cần reconciliate nhánh/release history và những environment khác để không deploy một build cũ đè lên hotfix. Điều này đòi release graph và concurrency policy rõ.

## 30. Quan sát sản phẩm promotion: DX và vận hành

| Metric | Cách đo tham khảo | Điều gì được cải thiện |
| --- | --- | --- |
| **Time from artifact verified to staging Ready** | D verified → observed staging Ready | Tốc độ tự phục vụ |
| **Time from staging Ready to production Eligible** | Staging hoàn tất → policy approval | Ma sát release gates |
| **Time from Eligible to production Ready** | Decision allowed → observed Ready | CD/rollout hiệu quả |
| **Promotion lead time** | Request → release/deployment outcome | Trải nghiệm tổng thể |
| **Same-digest promotion rate** | % production deployments đúng digest candidate đã duyệt | Bảo toàn artifact |
| **Rebuild-at-promotion incidents** | Số lần phát hiện xây lại image trên đường promote | Vi phạm invariant |
| **Evidence validity coverage** | % releases có evidence đúng subject/trust | Chất lượng kiểm soát |
| **Policy rejection clarity** | % denial có reason và next action | Khả năng tự sửa |
| **Approval waiting time** | Thời gian chờ người duyệt theo risk class | Hợp lý hóa governance |
| **Canary false-green rate** | Báo passed nhưng runtime/SLO không đạt | Độ tin cậy progressive delivery |
| **Deployment drift/stale rate** | Desired/observed khác hoặc dữ liệu cũ | Điều phối và freshness |
| **Rollback success and latency** | Khôi phục known-good trong policy | Recovery readiness |
| **Duplicate promotion rate** | Các operation trùng ngoài chủ ý | Idempotency/trigger ownership |
| **Support escalations per 100 promotions** | Ticket phải nhờ platform | Chất lượng self-service |
| **Developer satisfaction** | Feedback sau promotion | Giá trị sản phẩm nội bộ |

### 30.1. Không chỉ đo thời gian

Một đường production nhanh vì bỏ mọi gate có thể tạo rủi ro lớn. Kết hợp speed, reliability, evidence quality, security incidents và số lần rollback/forward-fix.

### 30.2. Phân tầng theo rủi ro

Một service sandbox và một payment/booking-critical service có thể cần gate khác nhau. Báo cáo theo environment class, criticality, rollout strategy, platform/backend và độ phức tạp thay đổi.

### 30.3. Ưu tiên các lỗi có thể tự giải quyết

Khi bị chặn, developer nên thấy artifact D, điều kiện thiếu, liên kết test/evidence và người/đường phê duyệt. Nếu liên tục cần nhắn platform để biết “tại sao chưa promote”, product chưa đạt self-service tốt.

## 31. Những anti-pattern phổ biến

| Anti-pattern | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Build lại source cho production | Artifact khác staging | Build once, promote same digest |
| Dựa vào branch/tag thay digest | Tham chiếu mutable, không truy vết | Pin digest được verify |
| Nghĩ cùng commit = cùng image | Toolchain/dependencies có thể đổi | Ghi build inputs và digest |
| Gắn tag <code>prod</code> = approval | Không có trust/evidence | Release decision theo policy |
| Dùng test report D1 cho D2 | False evidence | Subject-aware verification |
| Chỉ kiểm tra signature tồn tại | Có thể ký bởi signer không tin | Verify identity/trust root/digest |
| SBOM có là “an toàn tuyệt đối” | Bỏ qua lỗ hổng/quality | Scan, triage, policy |
| Staging Ready = production Ready | Môi trường khác, runtime chưa chạy | Target-specific observation |
| Bake production secrets vào image | Rò rỉ, không reuse | Runtime secret refs |
| Copy image sang mirror rồi không kiểm digest | Có thể khác subject | Verify target manifest/evidence |
| Dùng CI publish token để runtime pull | Quyền quá rộng | Identity separation |
| Portal approved nhưng native CD bypass/deny | Hai authority | Delegate rõ và enforce ở đích |
| IDP patch runtime GitOps-managed | Drift và writer conflict | Change desired GitOps source |
| HTTP 202 trả “Deployed” | False green | Operation + observed status |
| Retry dispatch mù khi timeout | Duplicate rollout | Correlation/reconciliation |
| Webhook cũ ghi đè generation mới | Stale status | Transition/generation checks |
| Tăng canary lên 100% không xét metrics | Phát hành lỗi diện rộng | Progressive gates + pause |
| Rollback chỉ bằng tag <code>previous</code> | Tag đã đổi/config khác | Known-good digest+config |
| Xóa image ngay sau deploy mới | Mất rollback | Dependency-aware retention |
| Bỏ config-only changes khỏi release audit | Không tìm được nguyên nhân | Version configuration riêng |
| Emergency path không có expiry | Bypass lâu dài | Scoped break-glass + audit |
| Cố dùng một workflow cho mọi workload | Ngoại lệ ngầm và khó bảo trì | Promotion capability/profile per class |
| Chỉ đo green deployments | Không thấy policy bypass/đợi duyệt | DX + trust + reliability metrics |

## 32. Bộ kiểm thử hợp đồng và trường hợp lỗi

| Test case | Kết quả mong đợi |
| --- | --- |
| Promote D từ staging sang production | Production intent tham chiếu **chính D** |
| Promotion request chỉ có tag mutable | Bị từ chối hoặc resolve/pin digest trước admission |
| Cùng source C nhưng artifact D2 khác D1 | Không tái sử dụng artifact-level evidence cho D2 |
| D thiếu required test subject | Blocked với reason code |
| Signature có digest khác | Không production-eligible |
| Builder signer không thuộc trust root | Chặn theo supply-chain policy |
| Artifact từng Eligible bị quarantine | Promotion mới bị chặn, chạy reevaluation |
| Developer không có quyền production | Authz denied tại API/backend |
| Caller tự gửi <code>approvalGranted=true</code> | Không ảnh hưởng policy decision |
| Staging D Ready, production D chưa pull | Production chưa Ready |
| Runtime uses D nhưng config P khác đã duyệt | Condition ConfigNotApplied/NotReady |
| 1/3 replicas còn digest cũ | Không FullRolloutReady |
| GitOps PR đã merge, CD chưa reconcile | Desired updated, observed pending |
| Release gate thiếu approval | WaitingForApproval hoặc Denied theo contract |
| CI/CD webhook duplicate | Không tạo duplicate operation |
| Old generation success đến trễ | Không ghi đè new generation |
| API timeout sau CD dispatch | Reconcile before retry |
| Hai promotion D1/D2 vào cùng target | Conflict/supersession rõ |
| Registry mirror tag đúng nhưng digest sai | Reject hoặc verify lại subject mới |
| Multi-arch release thiếu evidence arm64 | Không giả all-platform verified |
| Canary metrics không đủ dữ liệu | Pause/Unknown, không Passed giả |
| Rollback candidate bị GC | GC phải bị chặn từ trước; phục hồi theo runbook |
| Rollback D-cũ không tương thích DB mới | Chặn/yêu cầu recovery plan |
| Secret version rotate mà D không đổi | Observability ghi runtime config change |
| Production target CD unavailable | Unknown/Stale, không false green |
| Emergency approval hết hạn | Không tái sử dụng cho request mới |

### 32.1. Property cần giữ xuyên công cụ

- **Digest preservation:** candidate digest được duyệt trùng digest runtime ở môi trường đích.
- **Evidence subject consistency:** report/provenance/signer gắn đúng D.
- **Authorization isolation:** caller/CI/CD/runtime chỉ có quyền theo action/scope.
- **Policy fidelity:** decision gắn target, config và revision.
- **No duplicate execution:** retry không tạo thêm rollout không chủ ý.
- **Revision freshness:** Ready được chứng minh trên generation/effective revision hiện hành.
- **Rollback safety:** known-good image/config còn giữ và được đánh giá trước rollback.
- **Audit completeness:** actor, operation ID, timestamp và source of truth rõ.
- **No destructive surprise:** artifact không bị GC khi còn deployment/rollback holds.

### 32.2. Test phải đi tới backend thực

Một API IDP có thể từ chối tag-only deployment nhưng CD runner vẫn có đường deploy tag bất kỳ; guardrail đó chưa thực sự được cưỡng chế. Kiểm thử **direct backend bypass** và **provider admission** bằng principal thật khi an toàn, bên cạnh mocked unit tests.

## 33. Bài thực hành: thiết kế golden path promotion cho booking-api

**Bối cảnh:** <code>team-rentals</code> sở hữu <code>booking-api</code>. CI đang build OCI image từ protected commit C, publish digest D, có unit/integration reports và signed provenance. GitOps quản lý staging và production. Production yêu cầu approval của change manager và rollout canary; runtime được quyền pull image từ một regional mirror. Khi triển khai, service dùng database PostgreSQL, có secret/feature flag theo môi trường.

### 33.1. Nhiệm vụ A — Mô hình artifact và promotion

1. Vẽ chuỗi C → build B → test T → digest D → staging → production.
2. Xác định source of truth cho commit, test, artifact, approval, desired state và observed state.
3. Viết ArtifactRecord gồm digest, builder/profile và evidence refs.
4. Viết PromotionRequest cho D và <code>configurationRevisionRef</code> production.
5. Thiết kế một release decision ghi target, policy revision, approval và evidence.
6. Giải thích vì sao <code>tag:latest</code> không đủ cho promotion.

### 33.2. Nhiệm vụ B — Config và runtime

1. Viết cấu hình staging S và production P tham chiếu cùng digest D nhưng dùng database/secret refs khác.
2. Nêu cách tránh nhúng secrets vào image hoặc provenance.
3. Mô tả cách GitOps PR pin D+P và CD xác nhận rollout.
4. Thiết kế conditions <code>ArtifactVerified</code>, <code>ConfigApplied</code>, <code>RolloutReady</code>.
5. Nếu production chạy 2 replica D và 1 replica D-cũ, UI phải nói gì?
6. Nếu feature flag thay mà GitOps commit không đổi, cần quan sát phiên bản cấu hình thế nào?

### 33.3. Nhiệm vụ C — Gate, security và rollout

1. Lập ma trận điều kiện candidate→staging và staging→production.
2. Nêu nguồn chứng thực builder, test report và signer; xác định kiểm tra subject.
3. Xác định quyền của developer, trusted CI, release service, CD và runtime.
4. Vẽ canary → evaluate → expand/abort, với metric và phạm vi quan sát phù hợp.
5. Thiết kế approval theo digest+target+config revision, tránh approval chung chung.
6. Giải thích vì sao mirror phải verify digest và quyền pull trước rollout.

### 33.4. Nhiệm vụ D — Lỗi và phục hồi

1. CI push D thành công nhưng policy không tìm thấy provenance: lỗi nào trả, next action?
2. IDP timeout sau khi gửi deployment request: làm sao tránh duplicate rollout?
3. Hai developer cùng promote D1 và D2 tới prod: xử lý concurrency thế nào?
4. Production canary gặp lỗi: làm sao pause/rollback và bảo vệ digest known-good?
5. DB migration đã được áp dụng: vì sao D-cũ không chắc rollback được?
6. Thiết kế runbook khi target registry mirror chưa có D.
7. Chọn năm metric đo thời gian, sự tin cậy, policy và ma sát developer.

### 33.5. Một hướng giải tham khảo

**Artifact:** source C được trusted CI build thành D; ArtifactRecord ghi build run, profile, verified digest và evidence. Staging/prod trỏ **D**, không rebuild.

**Config:** staging dùng S, production dùng P. CD deploy theo config đã được phê duyệt, không đưa production secrets vào image. Observed Ready cần đúng D và P, không suy từ GitOps PR merged.

**Gate:** production phải kiểm tra D tồn tại, provenance/signature trusted, test reports đúng subject, staging evidence, config policy, entitlement và approval. Verifier có nguồn thẩm quyền, không nhận Boolean từ client.

**Canary:** rollout D ở phạm vi nhỏ, quan sát error/latency/business SLO trong điều kiện đủ dữ liệu, tăng lưu lượng khi pass; inconclusive thì pause, fail thì abort/rollback theo policy.

**Recovery:** known-good record giữ D-cũ+P-cũ và health evidence, nhưng kiểm tra migration/schema/secrets trước rollback. Timeout dispatch cần reconcile native run; conflict cần optimistic concurrency.

**Metrics:** same-digest promotion rate, verified evidence coverage, Eligible→Ready lead time, stale/false-green incidents và support escalations/100 promotions.

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Cùng source commit ở staging và production có bảo đảm cùng image bytes?  
**Đáp án:** Không. Hai build có thể dùng base image, toolchain, dependency hoặc timestamp khác nhau.

**Câu 2.** Build once–deploy many có nghĩa mọi environment dùng cùng config?  
**Đáp án:** Không. Chỉ artifact content identity giữ nguyên; config, secret, identity, policy và rollout khác theo môi trường.

**Câu 3.** Tag <code>release-42</code> có mặc nhiên immutable?  
**Đáp án:** Không. Cần registry immutability policy và digest verification.

**Câu 4.** Promotion là hành động build lại artifact với production env vars?  
**Đáp án:** Không trong golden path build-once. Production config nên được đưa vào runtime.

**Câu 5.** Artifact đã Published có chắc production-eligible?  
**Đáp án:** Không. Còn tests, trust, policy, approval và target conditions.

**Câu 6.** Chữ ký hợp lệ về mật mã có đủ để release?  
**Đáp án:** Không. Cần xác minh signer identity/trust root/subject digest và các gate khác.

**Câu 7.** Staging Ready có nghĩa production Ready không?  
**Đáp án:** Không. Runtime và config theo environment cần được quan sát riêng.

**Câu 8.** Một GitOps PR đã merge nghĩa production đã nhận D?  
**Đáp án:** Chưa. CD cần reconcile và xác nhận observed digest.

**Câu 9.** Khi CD nói Running nhưng 1/3 replicas còn D-cũ, có thể coi FullRolloutReady?  
**Đáp án:** Không nếu readiness contract yêu cầu toàn bộ replicas/traffic ở revision mới.

**Câu 10.** Nếu mirror đổi OCI manifest khiến digest D thành D2 thì có còn “same digest” không?  
**Đáp án:** Không. Cần xác minh D2/semantics/evidence và phản ánh identity thật.

**Câu 11.** Production runtime có cần CI publish credential?  
**Đáp án:** Không. Runtime chỉ cần read/pull permission theo scope.

**Câu 12.** Approval production có thể tự chứng minh test pass không?  
**Đáp án:** Không. Approval và verification là hai loại quyết định khác nhau.

**Câu 13.** Khi rollout promotion API trả HTTP 202, có thể báo production Ready?  
**Đáp án:** Chưa. 202 chỉ là Accepted; cần kết quả policy/CD/runtime.

**Câu 14.** Vì sao request có idempotency key?  
**Đáp án:** Để retry cùng intent không tạo operation trùng khi mạng lỗi.

**Câu 15.** Khi event cũ đến sau event mới có thể lùi observed status không?  
**Đáp án:** Không. Cần generation/correlation/state transition guard.

**Câu 16.** Artifact D giữ nguyên nhưng secret rotate có thể làm app đổi hành vi không?  
**Đáp án:** Có. Secret version/effective runtime config có vòng đời riêng.

**Câu 17.** Rollback image D-cũ có luôn an toàn khi database migration đã chạy?  
**Đáp án:** Không. Data/schema có thể không backward compatible.

**Câu 18.** Nếu canary không đủ dữ liệu, nên tự Passed để tiếp tục nhanh?  
**Đáp án:** Không. Pause/Unknown hoặc approval theo chính sách rủi ro.

**Câu 19.** Có nên xóa artifact cũ ngay khi deployment mới Ready?  
**Đáp án:** Không. Cần giữ rollback candidates/audit/retention theo policy.

**Câu 20.** Cùng digest giữa staging và prod có chứng minh production sẽ không lỗi?  
**Đáp án:** Không. Config, traffic, data, policy và dependencies vẫn có thể khác.

## 35. Checklist triển khai một sản phẩm promotion đáng tin cậy

- [ ] Catalog biết component owner, artifact repository, runtime environments và support routes.
- [ ] Build profile tạo immutable artifact digest từ source revision đã xác minh.
- [ ] Promotion không rebuild image; deployment pin digest.
- [ ] Test/provenance/SBOM/signatures gắn subject đúng và được verifier kiểm chứng.
- [ ] Release candidate và release decision có ID/trạng thái riêng.
- [ ] Product contract công bố environment classes và promotion graph/gates.
- [ ] Runtime configuration có revision/refs riêng, không bake secrets vào artifact.
- [ ] Caller, CI, release authority, CD và runtime identities tách biệt.
- [ ] Production policy/approval gắn digest, target và config revision thích hợp.
- [ ] Registry/target mirror thực sự có digest và quyền pull hợp lệ.
- [ ] OCI multi-platform targets có matrix/evidence tương ứng.
- [ ] IDP gọi CD/GitOps hiện hữu, không tạo writer cạnh tranh.
- [ ] HTTP 202/approval/eligible/rollout Ready có semantics khác nhau.
- [ ] Desired/effective/observed và generation/policy revision được đối chiếu.
- [ ] Canary/progressive rollout có health gates, pause và abort.
- [ ] Idempotency, concurrency control, webhook dedupe và reconciliation được thử.
- [ ] Error codes có reason/next action/support owner rõ ràng.
- [ ] Known-good digest+config và artifact retention hỗ trợ rollback.
- [ ] DB migration/secret rotation được đánh giá khi rollback/forward-fix.
- [ ] Emergency path có scope/expiry/audit, không mở bypass vô thời hạn.
- [ ] Contract/E2E tests kiểm tra cả API và backend admission.
- [ ] Portal hiển thị artifact D, config P, policy/gate, observed runtime và freshness.
- [ ] Đo same-digest rate, verified evidence coverage, promotion time và false green.
- [ ] Nội dung STEP 4 được đọc lại; QA chuyên môn là một bước tiếp theo riêng.

## 36. Tổng kết

**Cung cấp luồng thăng cấp cùng artifact qua các môi trường** là biến hành trình release thành **một hợp đồng sản phẩm nội bộ có thể kiểm chứng**, trong đó developer chọn artifact candidate bất biến, target environment và cấu hình; platform xác minh nguồn/evidence, thực thi policy/approval, dùng CD/GitOps hiện hữu để triển khai và quan sát runtime trước khi kết luận thành công.

Trọng tâm của thiết kế là **không rebuild giữa staging và production**, **không dùng tag mutable làm identity**, **không đánh đồng approval với verification**, **không suy runtime Ready từ desired GitOps commit**, và **không lấy việc artifact giống nhau để bỏ qua kiểm soát cấu hình theo môi trường**. Mỗi điều kiện được gắn đúng subject, source of truth và revision.

Khi service catalog nối được source–build–artifact–release–deployment, template sử dụng reusable promotion workflow, self-service API trả trạng thái/lỗi rõ, guardrail được cưỡng chế tại backend và platform đo được thời gian cùng độ tin cậy của hành trình, IDP giúp các nhóm **đưa đúng những bytes đã được thử và xác minh** vào những môi trường được phép. Đó là một phần quan trọng để **Internal Developer Platform vận hành như sản phẩm nội bộ**: tốc độ, tính nhất quán và khả năng phục hồi cùng tồn tại trong phần mềm được phát hành.
