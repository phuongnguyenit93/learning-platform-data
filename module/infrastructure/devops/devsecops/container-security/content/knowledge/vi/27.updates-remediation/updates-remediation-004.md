# Quảng bá cùng một image digest qua các môi trường

## 1. Tình huống mở đầu: kiểm thử một image, chạy production một image khác

Một nhóm phát triển dịch vụ thanh toán sử dụng pipeline CI để xây dựng container image. Trong môi trường development, image `payments:latest` vượt unit tests. Sang staging, team xây dựng lại từ cùng Git commit nhưng dùng một base image đã được cập nhật. Đến production, job CI xây dựng lần thứ ba và đặt tag `payments:release`. Trong ba lần build có thể xuất hiện khác biệt về base image, package versions, timestamps, toolchain, dependency resolution hoặc build arguments, kể cả khi repository và commit không đổi.

Khi production gặp sự cố, đội vận hành nói “chúng ta đã kiểm thử đúng release đó ở staging”. Tuy nhiên **cùng tên tag, cùng version ứng dụng hay cùng commit không chứng minh cùng bytes OCI image**. Đội bảo mật cũng khó liên kết SBOM, quét CVE, chữ ký và kết quả test ở staging với image đang chạy nếu các bước build đã tạo ra những digest khác nhau.

Mẫu giải quyết là **build once, promote the same verified image digest**: CI tạo một artifact bất biến, kiểm tra và ký bằng chứng gắn với digest; các bước development, staging, pre-production và production sử dụng **chính digest đã được xác nhận**. Các môi trường có thể khác về ConfigMap, Secret, resource quota, ServiceAccount, traffic, database hoặc chính sách vận hành, nhưng **không được lén thay container image bytes** trong quá trình quảng bá.

Bài thuộc chương **Cập nhật và khắc phục** của module **DEVSECOPS_CONTAINER_SECURITY**. Mục tiêu chung của module là bảo vệ container từ thiết kế/build, image scanning, SBOM, registry đến giới hạn quyền Linux, secrets, Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này đi sâu **“Quảng bá cùng một image digest qua các môi trường”** như một phương pháp hạn chế drift và tăng độ tin cậy của quá trình vá lỗ hổng/phát hành.

> **Phân biệt quan trọng:** Bảo toàn digest giúp chứng minh **image manifest/index bytes** giống nhau khi kiểm đúng content-addressed graph. Nó **không** chứng minh cùng hành vi ứng dụng, môi trường đạt cùng mức an ninh, hoặc artifact không có CVE. Mỗi môi trường vẫn phải có authorization, configuration, policy gate và runtime validation riêng.

### 1.1. Kết quả học tập

Sau bài này, học viên có thể:

1. Giải thích vì sao rebuild ở staging/production khác quảng bá cùng artifact.
2. Phân biệt tag, Docker local image ID, OCI manifest digest, OCI index digest, config/layer digests và workload imageID theo CRI.
3. Thiết kế pipeline build→test→sign→scan→staging→production giữ nguyên OCI digest với mọi platform cần thiết.
4. Xác minh raw manifest/index digest trước/sau khi copy registry và nhận diện trường hợp re-compression, media-type conversion hoặc registry mutation.
5. Gắn SBOM, SLSA/in-toto provenance, image signatures, vulnerability reports, test results và promotion attestations với đúng subject digest.
6. Kiểm soát trạng thái release bằng GitOps, policy-as-code, registry promotion RBAC, image digest pinning, admission và audit.
7. Tách image bất biến khỏi cấu hình/credentials khác nhau theo môi trường mà không cần rebuild image.
8. Hiểu sự khác biệt giữa build integrity, vulnerability freshness, image authorization, runtime security và rollout availability.
9. Áp dụng chiến lược canary/blue-green, rollback bằng previously approved digest và xử lý schema migration.
10. Thực hiện các lab an toàn bằng Python standard library/fixture và lệnh Kubernetes chỉ đọc hoặc dry-run được phê duyệt.

## 2. Định nghĩa “quảng bá” và đơn vị bất biến

### 2.1. Build, deploy, promote

- **Build:** biến source và dependency inputs thành OCI image/index artifacts; bước này có thể thay bytes.
- **Test:** kiểm artifact cụ thể qua unit/integration/security/performance tests.
- **Promote:** chấp nhận **cùng OCI digest** vào một trust/environment tier mới sau khi đạt các gate tương ứng, có thể là thêm tag tham chiếu, copy nguyên manifest/index/blob graph sang repository/registry khác và ghi signed approval.
- **Deploy:** cập nhật desired state Kubernetes/controller đến image reference `registry/repo@sha256:digest` đã được approve.
- **Rollback:** chuyển desired state về một **previously verified and currently allowed digest**, không tự động chạy lại build cũ hoặc đổi tag mutable.

Một promotion hợp lệ có thể tạo **metadata, tag hoặc approval mới**, nhưng điều kiện “cùng image digest” đòi **OCI root manifest/index bytes không đổi**. Nếu registry/tool thay manifest bytes khiến digest đổi, phải báo **digest drift**, điều tra và xử lý như artifact khác; không âm thầm gọi là cùng artifact.

### 2.2. Một tiêu chuẩn thành công

~~~text
Release ID: REL-EXAMPLE-042
Source OCI root index digest: sha256:<64 hex chars>
Development reference: registry.dev.example.invalid/team/payments@sha256:<same root>
Staging reference:     registry.stage.example.invalid/team/payments@sha256:<same root>
Production reference:  registry.prod.example.invalid/team/payments@sha256:<same root>
Platform descriptors:  linux/amd64 + linux/arm64, đúng child manifest digests
Build provenance subject: source root digest
SBOM and signatures: linked to source root / declared platform subjects
Promotion approvals: independent records referencing same exact digest
Runtime image refs: deployed from approved internal registries
~~~

Các URL/digests có dấu `<...>` là **placeholder**, không thể deploy nguyên mẫu. Không được lấy việc repository hostname khác nhau để kết luận digest khác nhau: cùng raw root manifest/index bytes có thể giữ cùng digest khi copy đúng. Nhưng **không được giả định** mọi tool/registry sẽ bảo toàn digest khi mirror.

### 2.3. “Đúng digest” và “đúng môi trường” là hai trục riêng

Giữ nguyên image digest không đồng nghĩa cấu hình production giống staging. Production có thể dùng nhiều replicas hơn, CPU requests khác, database khác, TLS/Secret riêng, network controls chặt hơn và workload identity ít quyền hơn. Các khác biệt được quản lý như **environment configuration**, có policy review và tránh nhúng vào image bằng build args.

## 3. Từ mutable tag tới digest bất biến

### 3.1. Tag có thể đổi mục tiêu

~~~text
08:00  registry.example.invalid/payments:release-42 -> sha256:AAA...
10:00  pipeline vô tình push lại :release-42  -> sha256:BBB...
11:00  staging vẫn dùng :release-42 cũ (cache), production pull bản mới
~~~

Tên tag giống nhau nhưng OCI manifest/index digest khác. `imagePullPolicy: Always` không giải quyết hoàn toàn vì nó vẫn resolve tag **tại thời điểm pull**, còn tag có thể đổi. Registry tag immutability giúp giảm rủi ro nhưng không thay pin digest trong release manifest.

### 3.2. Docker image ID không phải luôn registry digest

Docker local `Image ID` thường tương ứng với **hash của image config JSON**, trong khi Kubernetes/registry dùng OCI manifest/index digests để xác định artifact được phân phối. Một multi-platform tag có thể trỏ tới OCI **index digest**, rồi node chọn platform-specific **manifest digest**. `.status.containerStatuses[*].imageID` của Kubernetes lại có định dạng phụ thuộc container runtime/CRI; không nhất thiết là root index digest.

### 3.3. Hash những đối tượng khác nhau

| Đối tượng | Ví dụ | Ý nghĩa kiểm chứng |
|---|---|---|
| Mutable tag | `payments:1.6.2` | Tên tiện dụng có thể trỏ tới digest khác |
| OCI image index digest | `repo@sha256:INDEX` | Hash raw index bytes, danh sách manifests/platform descriptors |
| OCI image manifest digest | `repo@sha256:MANIFEST` | Hash raw manifest bytes, references config/layers |
| OCI config digest | `sha256:CONFIG` | Hash OCI image config bytes |
| Compressed layer digest | `sha256:LAYER` | Hash layer blob bytes được phân phối |
| Rootfs diffID | `sha256:UNCOMPRESSED` | Hash nội dung layer **sau giải nén**, không giống compressed blob digest |
| Docker image ID | `sha256:CONFIG` trong nhiều workflows | Không thay bằng chứng OCI registry root index |
| `sha256(export.tar)` | Hash file bundle/tar | File-transfer integrity, không tự chứng minh OCI graph unchanged |

### 3.4. Digest và format

Digest sử dụng content-addressing: thay **một byte** trong raw manifest JSON sẽ làm digest đổi (bỏ qua va chạm hash về lý thuyết). Các công cụ có thể chuyển đổi OCI media type sang Docker schema hoặc re-compress layers làm thay digest mà ứng dụng vẫn có filesystem tương đương. **Tính tương đương hành vi** không cho phép gán chữ ký cũ sang digest mới như thể bytes giống hệt.

## 4. OCI index, manifest và đa kiến trúc

### 4.1. Cấu trúc tối giản

~~~mermaid
flowchart TD
  I["OCI Index @ sha256:INDEX"] --> A["linux/amd64 Manifest @ sha256:AMD64"]
  I --> B["linux/arm64 Manifest @ sha256:ARM64"]
  A --> AC["Config amd64"]
  A --> AL["Layer blobs amd64"]
  B --> BC["Config arm64"]
  B --> BL["Layer blobs arm64"]
  S["SBOM / signature / attestations"] -.->|"subject digest references"| I
~~~

Một release đa kiến trúc có thể dùng **index digest làm root identity**, đồng thời ghi child manifests/digests từng architecture. Khi node ARM/AMD chọn platform, image chạy là child manifest tương ứng. **Không gán hình minh họa thành guarantee** rằng tất cả signing/SBOM tools mặc định ký root index hay child giống nhau; phải kiểm subject binding thực.

### 4.2. “Same image digest” trong multi-platform release

Nếu dùng root OCI index digest, phải:

1. Xác minh destination index digest bằng chính raw bytes/descriptor.
2. Xác minh danh sách platform descriptors giống nhau, bao gồm `os`, `architecture`, `variant` nếu có.
3. Xác minh child manifests và referenced config/layer blobs tồn tại, đúng sizes/hashes.
4. Kiểm các artifact signature/SBOM/provenance bind đúng root hoặc per-platform subject như policy quy định.
5. Test pull/runtime trên node platform đích, không chỉ trên laptop CI.

### 4.3. Điều gì dễ khiến digest lệch?

| Thao tác | Có thể giữ root digest? | Rủi ro |
|---|---|---|
| Mirror raw manifest/index+blobs, không rewrite | Có, nếu bytes y nguyên | Registry/tool compatibility, referrer transfer |
| `docker pull/tag/push` qua daemon | **Không giả định** | Platform selection, media-type conversion/recompression |
| Skopeo copy với đúng multiarch options | Có thể, phải kiểm sau | `--all` chưa chắc copy signatures/referrers |
| Rebuild từ cùng Git commit | Không bảo đảm | Base image, timestamps, dependencies, toolchain |
| Sửa OCI config env/entrypoint | Không | Config/manifest digest thay |
| Recompress layer bằng algorithm/level khác | Không | Blob digest và manifest bytes thay |
| Thêm OCI referrer riêng | Không nhất thiết đổi root manifest | Registry artifact discovery/retention vẫn cần |
| Thêm descriptor vào chính index | **Đổi root index digest** | Một số build/attestation workflows có thể thay index |

### 4.4. Provenance cần pin thứ gì?

Với release có root index digest, provenance có thể có các subject cho root và/hoặc từng platform artifact theo workflow. Release record phải định nghĩa **chính xác** giá trị expected digest cho mỗi gate; không chấp nhận một statement ký cho child amd64 rồi suy mọi arm64 content đã được ký.

## 5. Build once: chuỗi tin cậy bắt đầu từ nguồn

### 5.1. Các đầu vào cần kiểm soát

Container image có thể phụ thuộc:

- Git repo/commit/tag và protected branch.
- Dockerfile/Containerfile, compiler toolchain, build arguments.
- Base image **được pin bằng digest**, không chỉ `ubuntu:latest`.
- Package manager indexes và package versions, checksum/lock files.
- Remote build scripts, binary downloads, CI plugins và secrets.
- BuildKit/Buildx/runner version, CPU architecture và BuildKit cache.
- Build timestamp, locale và file metadata.

Một pipeline rebuild ở production có thể lấy base image mới dù source commit không đổi; đó là **release artifact mới**. Mục tiêu build once loại bỏ cả một lớp drift này.

### 5.2. Signing và provenance là các thuộc tính của artifact

CI nên ghi source commit, builder identity, workflow/run ID, materials, build toolchain, artifact root digest và các signatures/provenance. Chữ ký hình thành từ trusted key hoặc keyless identity theo policy; signature **không tự** chứng minh app không có vulnerabilities hoặc builder chưa bị compromise.

### 5.3. Artifact được đưa vào một immutable release record

~~~text
releaseId: REL-EXAMPLE-042
sourceRepo: trusted.example.invalid/org/payments
sourceCommit: <approved commit SHA>
builder: protected-ci-pipeline-id
rootIndexDigest: sha256:<64 hex>
architectures: linux/amd64, linux/arm64
provenanceRef: <signed attestation digest>
sbomRefs: <one or more signed SBOM subjects>
scanReportRef: <scanner/db snapshot and policy result>
signatureRef: <signing identity and verification bundle>
buildTime: <trusted timestamp>
promotionState: candidate
~~~

Đây là format khái niệm, không phải một chuẩn SLSA/in-toto/OCI có thể parse trực tiếp. Metadata phải được ràng buộc bằng signed attestation/audit record theo policy, **không** tin một file YAML chỉ vì nó ghi `approved=true`.

## 6. Kiến trúc quy trình từ dev tới production

~~~mermaid
flowchart TD
  G["Git approved commit"] --> CI["Protected CI build ONCE"]
  CI --> D["Resolve and lock OCI index digest"]
  D --> SB["SBOM + CVE scan + provenance + signatures"]
  SB --> DV["Dev integration / functional tests"]
  DV --> QA{"Security and quality gate"}
  QA -->|"PASS"| ST["Promote exact digest to staging registry/repo"]
  QA -->|"FAIL"| REJ["Hold, remediate, rebuild new digest"]
  ST --> STT["Staging tests on exact digest"]
  STT --> PR{"Production risk, freshness and approval gate"}
  PR -->|"PASS"| PROD["Copy/promote exact digest to production"]
  PR -->|"FAIL"| REJ
  PROD --> R["Verify destination root and platform digests"]
  R --> GIT["Signed GitOps change pins repo@sha256"]
  GIT --> DEP["Canary / rollout / runtime admission"]
  DEP --> OBS["Post-release telemetry and SLO/CVE monitoring"]
  OBS -->|"Recovery required"| RB["Rollback to prior approved digest"]
~~~

### 6.1. Các ranh giới trách nhiệm

| Bước | Producer | Verifier/approver | Bằng chứng phải lưu |
|---|---|---|---|
| Build | CI builder | Supply-chain/security policy | Commit, workflow, image digest, provenance |
| Dev testing | App CI/tests | CI gate | Test outcome bound to digest |
| Stage intake | Artifact promoter | Registry/platform verifier | Destination digest, child manifests, signature refs |
| Staging tests | QA/SRE | Release manager | Integration/performance/security reports |
| Prod promotion | Registry automation | Security/change approvers | Signed promotion decision và trust policy |
| GitOps deployment | GitOps controller | Admission/cluster policy | PR, commit, manifest `repo@digest` |
| Runtime | Kubelet/CRI | SRE/SOC monitoring | Pod UIDs, imageID, rollout history, telemetry |

### 6.2. Không tái build khi đổi tier

Dev→staging→prod là **thay đổi mức tin cậy của một artifact**, không phải lời yêu cầu “build lại source lần nữa”. Nếu cần vá CVE mới, thay base image, patch dependency hoặc sửa Dockerfile, phải tạo **digest mới**, kiểm thử lại và đưa qua gates với release record mới.

## 7. Release identity không đồng nghĩa version tag

Mỗi promotion phải tham chiếu đúng OCI root digest trong immutable release record; tag, commit hoặc version không thay thế content identity.

### 7.1. Một release record dùng chung

~~~text
releaseId: REL-042
displayVersion: v4.8.2
sourceCommit: <approved commit SHA>
rootIndexDigest: sha256:<64 hex characters>
platforms: linux/amd64, linux/arm64
buildProvenance: signed attestation subject = rootIndexDigest
sbomReferences: signed, subject-matched records
scanDbVersion: <snapshot identifier and scan date>
developmentTestVerdict: PASS / FAIL
stagingTestVerdict: PASS / FAIL
productionApproval: PENDING / APPROVED / REVOKED
lastVerifiedProductionDigest: sha256:<same root digest>
rollbackDigest: sha256:<previous approved artifact>
~~~

Đây là schema minh họa, không phải chuẩn OCI/in-toto. Nếu ứng dụng gồm nhiều images, release record cần một **danh sách component→digest**; một digest duy nhất không đại diện cho toàn hệ thống. Người phê duyệt không được đổi immutable subject record mà không có revision/audit.

### 7.2. Ai có quyền tạo trạng thái?

CI build chỉ phát hành candidate và provenance; QA ký kết quả test; Security xác minh signature, SBOM và CVE; release approver chấp thuận target; automation copy digest; GitOps controller triển khai. Nếu một principal có mọi quyền không giám sát, chuỗi approval có thể bị bypass dù dùng digest.

## 8. Registry và repository: cùng digest, đường dẫn khác

| Mô hình | Quảng bá ra sao | Tradeoff |
|---|---|---|
| Một registry chung | Mọi môi trường pull cùng `repo@digest` | Ít copy, shared availability/trust zone |
| Repository theo tier | Candidate→staging→approved repositories | RBAC rõ, phải kiểm raw digest khi copy |
| Registry theo vùng | Mirror OCI graph sang stage/prod | Boundary mạng/credentials, rủi ro rewrite |
| Air-gapped | Export+signed inventory→quarantine→import | Custody, offline verification, DB freshness |

Ví dụ kỳ vọng sau khi **đã xác minh**:

~~~text
registry.ci.example.invalid/team/api@sha256:<D>
registry.stage.example.invalid/approved/api@sha256:<D>
registry.prod.example.invalid/approved/api@sha256:<D>
~~~

Các dấu `<D>` là placeholder cho **cùng một root OCI digest thực**, không phải syntax dùng trong lệnh thật. Digest tính trên content bytes, không bao gồm hostname hay repository path. Tuy nhiên tên repository có thể ảnh hưởng cách discover signatures/legacy tags và chính sách phân quyền.

### 8.1. Copy image không mặc nhiên copy bằng chứng

OCI signature, SBOM, provenance, test attestations có thể được lưu dưới dạng **OCI referrers** hoặc legacy signature tags. Công cụ copy image graph không bảo đảm mang theo toàn bộ metadata này. Inventory evidence trước copy, chuyển theo transport/registry support, kiểm lại tại đích và verify đúng subject/identity.

### 8.2. Tag immutability hỗ trợ nhưng không thay pin digest

Khóa tag `release-042` để không overwrite giúp audit, nhưng GitOps/Pod vẫn nên dùng `repo@sha256:<D>`. Không chỉ dựa vào tag vì một principal đặc quyền, replication hoặc rollback thiếu kiểm soát vẫn có thể tạo drift.

## 9. Copy giữ đúng OCI digest

~~~bash
# REFERENCE ONLY; không chạy trực tiếp. SOURCE_DIGEST phải là 64 hex thực.
skopeo --version
skopeo inspect --raw docker://registry.ci.example.invalid/team/api@sha256:SOURCE_DIGEST
skopeo copy --all \
  docker://registry.ci.example.invalid/team/api@sha256:SOURCE_DIGEST \
  docker://registry.stage.example.invalid/approved/api:release-042
skopeo inspect --raw docker://registry.stage.example.invalid/approved/api:release-042
~~~

`skopeo copy --all` xử lý multi-image/multi-platform manifests khi được phiên bản tool hỗ trợ, **không tự khẳng định signatures/SBOM/referrers được copy**. Tool/registry có thể chuyển OCI→Docker media types, re-compress layer, serialize lại manifest hoặc chọn thiếu platform. Exit code 0 không chứng minh digest đích bằng digest nguồn.

### 9.1. Chế độ kiểm bắt buộc

- Resolve root source manifest/index digest trước copy, không chỉ tên tag.
- Copy raw OCI manifest/index graph theo mode/tool đã rehearsal.
- Resolve **destination root digest từ registry thật**, không đoán theo source.
- So child platform descriptors, configs, layer blobs, sizes/hashes.
- Liệt kê/verify signatures, attestations và subject binding tại destination.
- Nếu khác digest: `HOLD_DIGEST_DRIFT`, không promote/deploy.

Docker `pull/tag/push`, crane, oras, regctl hoặc native registry replication có behavior khác nhau theo version. Không ghép flags giữa tools. Nếu TLS báo `x509`, sửa CA/trust chain, không dùng `--tls-verify=false` để vượt bảo vệ registry.

## 10. Kiểm đúng bytes và đầy đủ OCI graph

### 10.1. Hai loại PASS không được đánh đồng

| Kết luận | Yêu cầu | Chưa chứng minh |
|---|---|---|
| `CONTENT_IDENTITY_PASS` | Source/dest root digest bằng nhau; expected platform descriptors và blobs đầy đủ | Build trusted, scanner mới, approval production |
| `RELEASE_PROMOTION_PASS` | Content identity + trusted signatures/provenance, scan freshness, tests, change approval, target policy | Runtime chắc chắn không lỗi |

Một index có digest đúng nhưng referenced config/layer blob thiếu vẫn có thể làm Pod `ImagePullBackOff`. Vì vậy digest comparison **chưa đủ** nếu không kiểm descriptor closure. Với multiarch, staging trên amd64 PASS chưa xác nhận child arm64 có thể pull/run ở production.

### 10.2. Bản ghi kiểm chứng

~~~text
source repository / root media type / root digest:
source platforms / child manifest digests / blob presence:
destination repository / raw root digest:
destination platforms and child manifests:
source == destination root digest?:
all expected blobs retrievable and correct?:
required referrers and signatures verified?:
copy tool/version/options and timestamp:
verifier identity/policy and result:
~~~

### 10.3. Digest drift

| Nguồn drift | Biểu hiện | Quyết định |
|---|---|---|
| Build lại | Same commit, different image digest | New release, re-test, re-sign |
| Registry rewrite | Docker schema vs OCI media type | HOLD; fix transport/restore raw copy |
| Re-compression | Blob digests đổi | HOLD; đánh giá contents và regenerate release if needed |
| Multiarch loss | Destination chỉ còn amd64 | HOLD; copy index/platform đầy đủ |
| Tag race | Tag trỏ digest mới khi copy | Resolve/copy source `@digest` |
| Registry tamper | Unexpected digest/manifest | Quarantine và security investigation |

Yêu cầu bài học là **same digest**: nếu policy cho phép chuyển đổi có chủ ý, phải ghi đây là artifact identity khác, tạo mapping/new attestations, re-validate và phê duyệt như một ngoại lệ thay đổi yêu cầu. **Không báo PASS same digest khi source≠destination**.

## 11. SBOM, chữ ký và provenance phải bind đúng subject

### 11.1. Bốn loại bằng chứng khác nhau

| Bằng chứng | Câu hỏi | Phép kiểm |
|---|---|---|
| SBOM SPDX/CycloneDX | Thành phần nào hiện diện, theo scanner coverage? | Signed subject digest + generator/schema |
| CVE scan/VEX | Rủi ro biết được tại DB snapshot nào? | Subject digest, scanner version, DB age, exception policy |
| SLSA/in-toto provenance | Ai build, source/commit, workflow/materials? | Builder identity, signed envelope, subject |
| Cosign/Sigstore hoặc chữ ký tương đương | Signer nào xác nhận artifact? | Signature cryptography **và** signer authorization |

Một signature có giá trị toán học với public key bất kỳ **không đủ**: khóa/issuer/identity phải được allow cho repository, workflow và production environment. Một file `sbom.json` không có signed subject-binding không đủ chứng minh nó mô tả đúng digest đang deploy.

### 11.2. Build provenance khác promotion attestation

Build provenance mô tả **quá trình tạo** image. Promotion attestation/approval mô tả **quyết định chuyển** image digest đã tồn tại sang môi trường đích, ví dụ:

~~~text
subject: sha256:<same root digest>
sourceTier: staging
targetTier: production
stagingTests: signed evidence references
securityGate: approved scan/policy verdict
approver: authorized-release-principal
changeId: CHANGE-042
decisionTime/expiry: trusted timestamps
signedBy: production promotion authority
~~~

Đây là khái niệm, không phải JSON/in-toto schema hoàn chỉnh. Không tái ký chữ ký của build để tạo ấn tượng người approve production cũng là builder. Cần tách roles và authority.

### 11.3. Khi evidence ở registry khác nhau

OCI referrers/legacy signatures có thể discovery theo repository. Cùng root digest tại source/destination **không bảo đảm** signatures/SBOM tự xuất hiện ở đích. Nếu workflow sử dụng signature bundle riêng, phải bảo toàn bundle và verify offline/trong nội bộ đúng key/certificate/identity/policy.

## 12. Lỗ hổng có thể đổi mức rủi ro dù bytes không đổi

### 12.1. Tình huống

Image digest `D` scan PASS lúc build, staging test qua. Ba ngày sau CVE critical được công bố trong library có mặt ở image `D`. Artifact **vẫn đúng digest D**, nhưng production promotion có thể phải HOLD theo chính sách security.

### 12.2. Gate freshness

~~~text
Root image digest:
Scanner tool and version:
Vulnerability database provider/snapshot ID and age:
Severity/exploitability/asset exposure:
VEX exceptions with trusted signer and justification:
Latest approved CVE/advisory cut-off:
Risk acceptance owner and expiry:
Production decision: APPROVE / HOLD / REJECT:
~~~

Scan “0 critical” từ database cũ không chứng minh image an toàn hiện tại. Với hệ air-gapped, cập nhật DB phải qua trust channel và ghi rõ freshness uncertainty.

### 12.3. Remediation đúng hướng

Khi CVE cần sửa, **build digest mới** với base/dependency patch, tạo SBOM/provenance/signature mới, chạy tests và promotion gate từ đầu. Không exec vào Pod production cài package rồi tuyên bố runtime vẫn tương đương immutable OCI release.

## 13. Phân quyền CI, promotion, registry và GitOps

~~~text
CI builder -> push candidate artifacts + build provenance
QA/SRE -> signed test evidence, read candidate/stage
Security verifier -> validate signatures/SBOM/CVE/policy, issue verdict
Artifact promoter -> copy only approved digest to target registry
Release approver -> sign environment-specific decision
GitOps controller -> reconcile approved manifests only
Node credential -> pull approved repository, no push
Application Pod -> runtime workload; no CI key or registry admin
Auditor -> read immutable releases, approvals, telemetry
~~~

Không dùng một tài khoản registry admin chung cho mọi giai đoạn, không nhét CI signing key vào image/ConfigMap và không để developer tự thêm một `verified=true` label rồi bypass admission. Quyền chỉnh Kubernetes workload, registry repository và signing trust policy đều là các bề mặt tấn công riêng.

## 14. Cấu hình khác nhau nhưng image không đổi

### 14.1. Hai nguyên tắc

1. **App artifact immutable:** entrypoint, executable, libraries, OCI config/layers/index của release không đổi giữa môi trường.
2. **Environment configuration có version/approval:** ConfigMap, Secrets, resource limits, ServiceAccount, DNS, ingress, network policy và endpoints có thể khác nhưng phải kiểm toán được.

| Thuộc tính | Có nên khác giữa staging/prod? | Phương pháp |
|---|---|---|
| OCI image root digest | **Không** nếu là cùng release | Pin `repo@sha256:D` |
| Replicas, HPA, PDB | Có | K8s overlays/Helm values/GitOps |
| DB hostname, feature gates | Có điều kiện | ConfigMap/Secret riêng, review schema |
| Registry hostname | Có | Mirror **same raw digest**, verify |
| ServiceAccount/RBAC | Có, production thường chặt hơn | Dedicated SA, minimal roles |
| CPU/memory requests/limits | Có | Resource governance; performance tests |
| NetworkPolicy/Ingress/TLS | Có | Environment-specific network/security manifests |
| Application binary, OS packages | **Không** | Rebuild new release nếu phải thay |
| Secrets/private keys | **Phải tách** | Secret manager/KMS; không bake vào image |

### 14.2. App behavior vẫn có thể khác

Giữ digest không bảo đảm application behavior giống nhau nếu flags bật tính năng khác, external dependencies khác, database schema version không tương thích hoặc production có traffic volume lớn hơn. Promotion tests phải kiểm **các giả định môi trường đích**, không tuyên bố “đã test staging nên mọi thứ chắc chắn OK”.

### 14.3. Không đưa credentials vào Dockerfile build args

`ARG`/`ENV` trong Dockerfile hoặc build logs có thể làm lộ secrets qua OCI history/layers/metadata và tạo build khác theo môi trường. Dùng runtime secret injection với phân quyền, TTL, TLS và rollback strategy. Không commit Secret plaintext trong GitOps repo.

## 15. GitOps: quảng bá bằng PR thay vì rebuild

### 15.1. Desired state theo môi trường

Một repository GitOps có thể chứa `environments/dev`, `environments/staging`, `environments/prod` và một release lock file. Promotion PR chỉ đổi reference từ digest cũ sang digest đã được approve (và khi cần đổi config có review độc lập). Không đặt “build image” trong prod deployment job.

### 15.2. Deployment template minh họa

~~~yaml
# TEMPLATE — không apply nguyên mẫu; digest và registry chưa tồn tại.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
  labels:
    app.kubernetes.io/name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      serviceAccountName: payments-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.prod.example.invalid/team/payments@sha256:VERIFIED_64_HEX_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          env:
            - name: API_MODE
              valueFrom:
                configMapKeyRef:
                  name: payments-settings
                  key: mode
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 128Mi
~~~

`VERIFIED_64_HEX_DIGEST` là placeholder cố ý **không hợp lệ**; namespace, ServiceAccount, registry, ConfigMap và readiness probes chưa được kiểm tra. `automountServiceAccountToken: false` phù hợp khi app không cần API token; nếu cần phải thiết kế projected token đúng audience/RBAC. `IfNotPresent` là lựa chọn caching có điều kiện, không thay digest trust. Dùng `Always` nếu chính sách vận hành cần pull/resolve qua registry; digest vẫn là reference bất biến.

### 15.3. Hành vi của GitOps controller

Flux/Argo CD hay reconciler khác chỉ giữ desired state, không tự thực hiện mọi supply-chain verification. Nếu Git commit được approve nhưng chứa tag mutable, controller vẫn có thể deploy tag. Admission phải kiểm image refs/evidence theo policy đích.

## 16. Kustomize và Helm: pin digest đúng chỗ

### 16.1. Kustomize (mẫu khái niệm)

~~~yaml
# Kustomization illustration; verify supported syntax in installed version.
resources:
  - deployment.yaml
images:
  - name: registry.ci.example.invalid/team/payments
    newName: registry.prod.example.invalid/team/payments
    digest: sha256:VERIFIED_64_HEX_DIGEST
~~~

Kustomize `images[].digest` có thể hỗ trợ theo version; cần test rendered manifest và xác minh image cuối ở mọi containers. Nếu source Deployment name reference không match `images[].name`, rewrite có thể không diễn ra. Đây không phải lệnh chạy sẵn.

### 16.2. Helm values

~~~yaml
# Values are chart-specific; no universal Helm field semantics.
image:
  repository: registry.prod.example.invalid/team/payments
  digest: sha256:VERIFIED_64_HEX_DIGEST
  tag: ""
~~~

Helm không chuẩn hóa cấu trúc `image.repository`/`digest`: chart templates phải nối thành `repository@digest` đúng. Kiểm `helm template` trong môi trường lab với chart được cấp phép; không để tag `latest` chặn hoặc ghi đè field digest.

### 16.3. Rendered manifest là đối tượng cần review

CI/GitOps policy nên kiểm image refs của **initContainers, containers và ephemeralContainers (khi có)** sau mọi mutations/templating. Không chỉ đọc `values.yaml` rồi kết luận thực tế không có tag. Mutating webhooks cũng có thể thay image refs; admission cuối phải xem effective object.

## 17. Admission: buộc production chỉ dùng digest được phép

### 17.1. Nhóm rules

~~~yaml
# CONCEPTUAL POLICY DESIGN, NOT a real Kubernetes API resource.
productionImagePolicy:
  approvedRegistries: [registry.prod.example.invalid]
  requireRepoDigestSyntax: true
  requireVerifiedPromotionRecord: true
  requireTrustedImageSigner: true
  requireApprovedSourceBuilderAndCommit: true
  requireCurrentVulnerabilityVerdict: true
  rejectUnknownSubjects: true
  rejectMutableTagOnlyReferences: true
  protectInitAndEphemeralContainerImages: true
  failClosedOnVerificationError: true
~~~

Admission có thể được hiện thực bằng policy engine phù hợp (Kyverno, OPA/Gatekeeper, ValidatingAdmissionPolicy với checks phù hợp, custom webhook...). **Không** suy mọi engine đều có signature/referrer verifier mặc định. Cần review version, registry access, trust roots, caching, timeout/failure policy và quyền thay policy.

### 17.2. Kết quả sign và promotion khác nhau

Một image có chữ ký đúng của builder nhưng release manager chưa approve production vẫn bị deny. Một image đã approved staging không tự có approval production. Promotion gate phải ràng buộc `digest + target environment + expiry/constraints`.

### 17.3. Không tin annotation do developer tự đặt

`metadata.annotations: verified=true` có thể do bất kỳ người có quyền patch workload tự khai. Nếu annotation dùng làm metadata, cần signed/trusted producer và policy độc lập; không dùng chuỗi boolean do client sở hữu làm nguồn sự thật cryptographic.

## 18. Phân biệt cấu hình mong muốn và image đang chạy

### 18.1. Bốn nguồn dữ liệu

| Nguồn | Quan sát gì | Giới hạn |
|---|---|---|
| GitOps release lock | Digest được approve/commit | Chưa chứng minh cluster đã reconcile |
| Deployment/PodSpec | `spec.template.spec.containers[].image` / `spec.containers[].image` | Chưa chứng minh Pod đã pull/run |
| Pod `containerStatuses[].imageID` | Runtime báo reference/ID của image được dùng | Format CRI-dependent, không nhất thiết root OCI index |
| Internal registry manifest/index | Artifact bytes và descriptors hiện có | Không chứng minh Pod đang chạy digest đó |

Khi điều tra drift, đối chiếu cả bốn. Tên Deployment revision hoặc chart version không thay image content identity.

### 18.2. Kubernetes read-only ví dụ

~~~bash
# Chỉ chạy trên cluster và namespace lab được cấp quyền.
kubectl config current-context
kubectl -n training get deployment payments-api \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

kubectl -n training get pods -l app=payments-api -o wide
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.image}{" "}{.imageID}{"\n"}{end}'
~~~

Một Pod status `Running` không chứng minh signer/attestation của image valid, và imageID đôi khi phản ánh child platform manifest hoặc config identifier. Để kiểm root index cần kết hợp registry/CRI metadata và release record, không chỉ so hai chuỗi imageID.

### 18.3. Không vô tình thay đổi sau admission

Kubernetes `imagePullPolicy`, cache trên node và registry availability quyết định pull behavior. Digest pin giảm tag race, nhưng node vẫn cần đúng content có sẵn và pull credentials. Container có writable layer/runtime state; “same image” **không có nghĩa trạng thái filesystem, environment variables hay database content giống nhau**.

## 19. Controller lifecycle và rollout strategies

### 19.1. Deployment rolling update

Khi GitOps đổi digest, Kubernetes tạo ReplicaSet/template mới. `maxSurge`, `maxUnavailable`, readiness/health probes, resource quota, image pull time và PDB liên quan quyết định availability. Nếu image pin đúng nhưng môi trường thiếu Secret/ConfigMap hoặc API tương thích, Pod có thể không Ready.

### 19.2. Canary theo cùng digest

Canary không yêu cầu rebuild image `D`: deployment canary/prod cùng `D` nhưng chia traffic, scale và exposure khác nhau. Tập trung so error rates, p95/p99 latency, CPU/memory, crash loops, business transactions và security telemetry.

### 19.3. Blue-green

Blue giữ previously approved digest `D0`, green triển khai `D1` đã được stage/production-approved. Switch route có kiểm soát sau health tests; vẫn cần session draining, DB compatibility, persistent data và rollback strategy. **Không** hiểu blue-green là hai tags trỏ image không rõ.

### 19.4. Rollout verification

~~~text
change ID / approver:
expected digest D1:
source and destination registry digest verified:
rollout strategy and expected replica counts:
Pod spec images and imageIDs:
startup/readiness and SLO metrics:
runtime security policy results:
time and conditions to rollback to D0:
~~~

Các probes quan sát thành công là evidence về hoạt động, không phải chữ ký supply-chain.

## 20. Stateful systems và schema migrations

### 20.1. Image same digest nhưng dữ liệu đổi

Một release D1 chạy DB migration có thể làm schema thay đổi. Rollback image về D0 có thể **không rollback được database** hoặc phá compatibility. Vì vậy rollback release không chỉ đổi image digest: cần kế hoạch expand/contract schema, data backup, migration ownership, forward/backward compatibility và tests.

### 20.2. Phân loại migration

- **Backward-compatible expand:** thêm column/table/index tương thích D0/D1; thường hỗ trợ chuyển traffic từng bước.
- **Data-transforming migration:** cần idempotency, check-point và backup, có thể mất khả năng rollback hoàn toàn.
- **Destructive contract:** drop/rename column, thay schema không tương thích, phải có plan multi-release hoặc không rollback tùy điều kiện.

### 20.3. Điều kiện promotion thực tế

Staging test trên D1 với dữ liệu giả không đủ chứng minh mọi state production tương thích. Approval production có thể yêu cầu DB migration rehearsal, data-loss risk assessment, restore tests và feature toggle strategy. **Không rebuild D1** để thay migration logic; sửa logic tạo D2 và chạy chuỗi gates.

## 21. Rollback đúng nghĩa: chọn lại known-good digest

### 21.1. Một rollback record

~~~text
Current production D1: sha256:<64hex>
Previous approved D0: sha256:<64hex>
Reason: error rate / incident / policy failure
Known-good status of D0 at current time:
CVE, signer revocation, approval expiry re-evaluated:
DB/schema backward compatibility:
Registry retained root and child blobs:
GitOps PR/change and approver:
Traffic/replica/SLO verification:
~~~

### 21.2. Không dùng tag `previous` thiếu kiểm chứng

Nếu `payments:previous` đã bị overwrite hoặc bị revoke, rollback sẽ chạy artifact sai. Dùng digest D0 được ghi trong signed history và bảo đảm registry retention không xóa graph/referrers.

### 21.3. Rollback không phải remediation cho mọi CVE

Quay về image cũ có thể mang lại CVE từng được vá. Cần đánh giá hiện trạng security của D0, nhất là khi sự cố do vulnerability/credential leak. Đôi khi giải pháp an toàn là forward-fix D2 hoặc tạm hạn traffic, không tự động quay D0.

## 22. Resource, availability và performance khác giữa các môi trường

### 22.1. Artifact invariant không bảo đảm SLO invariant

Staging có một replica, ít traffic, CPU 2 cores; production có nhiều tenants, HPA và PVC I/O. Cùng image D1 có thể đạt staging nhưng không chịu được production concurrency hoặc memory pressure. Promotion cần test representative workload và deployment constraints, không hứa “cùng digest nghĩa là cùng hiệu năng”.

### 22.2. Metrics nên theo dõi

| Giai đoạn | Metrics | Vì sao |
|---|---|---|
| Pull/startup | Pull latency, image size, startup/Ready, registry 401/403 | Multiarch/registry/credentials |
| Health | CrashLoopBackOff, readiness failures, OOMKilled | Config, resource mismatch |
| Business | Success rate, queue backlog, transaction latency | User impact |
| Security | Unexpected syscalls/privilege escalations, network/identity anomalies | Runtime posture |
| Deployment | desired/updated/ready/available replicas, rollout time | Availability/rollback |
| Supply chain | Missing signatures/SBOM, CVE DB age, promotion drift | Evidence/policy freshness |

Không có Prometheus metric chuẩn cố định cho mọi chỉ số ở bảng; triển khai telemetry theo tooling của tổ chức.

### 22.3. Khôi phục có kiểm soát

Đặt health gates ở canary và staged rollout. Nếu threshold không đạt, ngừng tăng traffic và ra quyết định rollback/forward-fix theo data and security risk. Không tắt admission hoặc đổi sang mutable tag chỉ vì registry pull chậm.

## 23. Khi thêm sidecars và init containers

### 23.1. Một release có thể là nhiều images

Pod gồm app image D1, init migration image M1, sidecar proxy S1 và telemetry agent T1. Quảng bá mỗi image theo subject digest riêng; release record nên chứa **component digest map**, có approval/audit tổng thể. Không gọi toàn bộ Pod “same digest” khi sidecar tự cập nhật bằng tag mutable.

~~~text
payments-api: sha256:<D1>
db-migrate-init: sha256:<M1>
service-mesh-proxy: sha256:<S1>
logging-sidecar: sha256:<T1>
base-node-system-images: governed separately by Platform
~~~

### 23.2. Sidecar injection

Mutating admission webhook có thể inject sidecar image sau khi CI render Deployment. Do đó policy cuối cùng cần xem **effective PodSpec** sau mutation và kiểm injected image/provenance đúng approval. Không giả định app image D1 đủ để xác định toàn Pod runtime supply chain.

### 23.3. Ephemeral debug containers

Người có quyền cập nhật `pods/ephemeralcontainers` có thể thêm debug image khác. Đó là bề mặt khác của chính sách image authorization; phải hạn RBAC, signer/digest policy và audit. Không mở quyền debug rộng để “kiểm digest”.

## 24. Cluster có architecture khác nhau và registry replication

### 24.1. Điểm phân kỳ platform

Dev node amd64 chạy image index D1; production có arm64. Root index D1 vẫn giống, nhưng arm64 child có thể chưa được test hoặc thiếu blob. Cần platform smoke test và signature/scan coverage theo **từng child image** nếu policy yêu cầu.

### 24.2. Retention và garbage collection

Registry có thể xóa blobs không còn tag reference, gây lỗi pull dù release record vẫn ghi root digest. Đảm bảo keep/pin approved digests và rollback digests, config/layer blobs, signatures/referrers, SBOM/provenance cùng backup. Kiểm restore và garbage collection rules theo registry version.

### 24.3. Phân phối xuyên vùng

Replicas/mirror giữa regions có eventual consistency; GitOps deploy sớm hơn registry sync có thể nhận `manifest unknown`. Gate deployment cần xác nhận destination digest và blobs **đã sẵn sàng** ở vùng đích trước khi rollout, thay vì chỉ nhìn CI mirror job succeeded.

## 25. Sự khác nhau giữa digest integrity và trust/authorization

### 25.1. Các bước kiểm

~~~text
Digest mathematical match
  -> OCI graph complete
  -> Trusted image signature
  -> Authorized signer/build workflow
  -> SBOM/provenance exact subject
  -> Vulnerability policy freshness
  -> Staging test result bound to digest
  -> Production approval for same digest
  -> Actual production registry + Pod image ref verified
~~~

Một attacker có thể build image độc hại và tính SHA-256 hoàn toàn hợp lệ; hash không có ngữ nghĩa về nguồn gốc. Cũng có thể có image **được ký bởi CI** nhưng build workflow bị chiếm; phải bảo vệ CI identities, repository permissions, provenance và signing workflows.

### 25.2. Revoke signer và image

Khi khóa ký/CI compromise, cần cập nhật denylist/revocation, kiểm mọi subject digests đã promote, những Pods đang chạy, release approvals và downstream credentials. Không chỉ chặn promotion tương lai. Có thể cần quarantine và rebuild trusted release mới.

### 25.3. Approvals theo thời hạn

Một approval production có expiry, environment scope và policy version. Nếu database CVE mới vượt threshold, image digest D1 có thể bị gỡ quyền deploy trong khi bytes giữ nguyên. Đây là **authorization change**, không phải digest drift.

## 26. Runbook lỗi: staging pass nhưng production digest khác

### 26.1. Dấu hiệu

Staging lưu `sha256:D1`, production registry trả `sha256:D2` sau mirror job. GitOps PR vẫn dự định dùng D1. Một số nodes production chỉ có architecture arm64.

### 26.2. Hành động

1. **HOLD production rollout** và khóa release record D1 theo change-control.
2. Xác minh source/stage/prod root index media types/digests bằng registry APIs hoặc approved tool.
3. Inventory child manifests, platform descriptors và missing blobs; phân biệt media rewrite, tag race hay malicious modification.
4. Kiểm tool/version/options, registry signatures/referrer compatibility và mirror logs.
5. Không thay GitOps expected D1 thành D2 để pipeline “xanh” nếu chưa có approval/re-evaluation.
6. Re-copy byte-preserving graph nếu có thể; xác minh D1 và toàn bộ referenced blobs đã có ở prod.
7. Nếu không thể preserve, xử lý D2 như artifact identity mới và chạy đầy đủ test/sign/provenance/policy theo yêu cầu, không tuyên bố same digest.
8. Chỉ sau khi PASS destination/approval mới mở deployment gate.

### 26.3. Không nên dùng

Không chấp nhận tag `:release` mà không so digest, không bật insecure TLS, không xóa registry logs, không sửa chữ ký cũ, không bỏ qua missing platform chỉ vì một node canary amd64 Ready.

## 27. Runbook remediation khi CVE xuất hiện trước production

### 27.1. Đầu vào

Một image `D1` đã PASS staging, có SBOM và signature hợp lệ. Security advisory mới cho biết base OS/package có CVE critical và exploit đang được khai thác. Release manager đề nghị tiếp tục vì digest vẫn là D1.

### 27.2. Hướng xử lý

1. Xác định package/component version, SBOM coverage và image subject D1, timestamps, scanner DB version.
2. Đánh giá exploitability, exposure của service, severity, policy SLA và VEX hợp lệ nếu có.
3. Nếu rủi ro vượt gate, **HOLD D1 production approval**, không sửa image bên trong cluster.
4. Lập remediation change vào Dockerfile/dependency/base image, rebuild thành **D2** trong CI protected workflow.
5. Tạo SBOM/provenance/signature/report **gắn với D2**.
6. Chạy unit/integration/security tests trên D2, quảng bá D2 dev→staging→prod đúng pipeline.
7. Tạo promotion record mới; cập nhật GitOps PR từ approved D1 (hoặc D0) sang D2.
8. Quan sát rollout/SLO và xác minh images runtime.

### 27.3. Risk acceptance có điều kiện

Nếu business đề nghị exception, Security phải xác định compensating controls và expiry, chữ ký approval và scope theo digest/môi trường. Không vì nguồn CVE DB offline chậm mà tự báo D1 an toàn.

## 28. Phản ứng khi registry hoặc signing infrastructure bị xâm nhập

### 28.1. Khi registry có drift không giải thích được

Khóa permission push/promote theo incident response, giữ source/destination manifest bytes, audit logs và registry access tokens có chain of custody. Rà các release IDs cùng repository/identity bị ảnh hưởng. Không xóa logs/blobs trước forensic review hoặc thử khắc phục bằng `docker push --force`.

### 28.2. Khi CI signer bị compromise

Revocation/denylist và provenance policy cập nhật theo trust governance; xem lại image releases đã ký trong thời gian ảnh hưởng, compare source commits/build workflows và triển khai lại từ trusted builder khi cần. **Giữ digest cũ** trong audit nhưng đánh dấu approval revoked; không sửa metadata lịch sử.

### 28.3. Khi credentials bị lộ ở production

Image D1 có thể hoàn toàn đúng digest nhưng runtime ServiceAccount/cloud API token đã bị lộ. Rotate/revoke credentials ở hệ cấp, kiểm downstream sessions và RBAC, containment network nếu cần. **Promotion same digest không thay incident response** và không đảm bảo Pod runtime an toàn.

## 29. Đo độ tin cậy của promotion pipeline

### 29.1. Các tín hiệu vận hành

| Chỉ số | Mục tiêu |
|---|---|
| % releases có cùng verified root digest ở dev/stage/prod | Phát hiện rebuild/drift |
| % images có SBOM/provenance/signature bound subject | Coverage supply chain |
| % image/sidecar refs pin digest trong effective PodSpec | Không để tag-only creep |
| Promotion failures do missing blobs/referrers/platform | Nhìn khả năng registry transfer |
| Thời gian từ CVE advisory tới release D2 và deploy | Remediation SLA |
| Time-to-Ready và error budget canary | Bảo đảm tính sẵn sàng |
| Registry retention của rollback digests | Khả năng rollback |
| Admission denies do untrusted signer/expired approval | Kiểm governance |
| Unauthorized image/policy changes | Phát hiện drift/bypass |

Tên metrics ở bảng là **khái niệm**, không phải Prometheus standard metric names có sẵn; chọn telemetry thực theo sản phẩm/phiên bản.

### 29.2. Bằng chứng không được giả mạo

Với mỗi release, cần audit trail gồm build/scan/sign results, digest verification ở đích, người approve, GitOps commit, Kubernetes admission và rollout observations. Không chỉ lưu CI console output `All green`.

## 30. Phạm vi và quy tắc an toàn của các lab

Labs A–H là **mô phỏng Python standard library**, không chạy Docker/Kubernetes/registry thật. Lab I kiểm YAML deployment bằng dữ liệu giả; Lab J đọc Kubernetes metadata **chỉ đọc** nếu được cấp quyền; Lab K là server-side dry-run **tùy chọn** trong namespace lab; Lab L là tabletop sự cố. Người học không cần private registry credentials, production kubeconfig, cluster-admin hay signing keys.

**Không thực hiện trong bài:**

- Không rebuild/push/overwrite production image hoặc tag.
- Không chạy `kubectl set image`, `kubectl rollout undo` hay `helm upgrade` trên production.
- Không tạo/sửa registry admin tokens, trust roots hoặc admission policies thật.
- Không tắt TLS/Sigstore verification hoặc đổi release record để ép digest PASS.
- Không tải các OCI blobs/Secret contents/customer data thật lên máy cá nhân.
- Không xóa registry blobs, chạy garbage collection hoặc drain nodes để kiểm rollback.
- Không chạy pipeline từ commit/URL chưa được phê duyệt.
- Không sử dụng Python fixture để tuyên bố đã xác minh cryptographic signature thật.

Mỗi bài thực hành nêu rõ `PASS` / `FAIL` / `NOT_EXECUTED` và **điều được kiểm**, **điều chưa được kiểm**. Nếu không có môi trường Kubernetes lab thì lab J/K là `NOT_EXECUTED`, không xin cluster-admin.

## 31. Lab A — SHA-256 và identity của bytes giả

### 31.1. Mục tiêu

Hiểu rằng cùng nội dung raw manifest cho cùng SHA-256; thay một byte làm digest khác. **Không** tải image hoặc registry. Đây là ví dụ byte-level hashing, không xác thực signer.

~~~python
from hashlib import sha256

source_manifest = b'{"schemaVersion":2,"config":"fixture-A"}'
destination_copy = bytes(source_manifest)
destination_mutated = b'{"schemaVersion":2,"config":"fixture-B"}'

def digest(data):
    return "sha256:" + sha256(data).hexdigest()

source_digest = digest(source_manifest)
copy_digest = digest(destination_copy)
mutated_digest = digest(destination_mutated)

assert source_digest == copy_digest
assert source_digest != mutated_digest
assert len(source_digest.split(":")[1]) == 64
print("LAB_A_PASS_BYTE_IDENTITY_FIXTURE")
~~~

### 31.2. Điều cần rút ra

Raw JSON whitespace/order cũng là bytes: nếu hai manifest JSON có cùng semantics nhưng serialize khác thứ tự/trắng, digest có thể đổi. Đừng parse rồi serialize lại JSON trước khi so OCI registry digest; dùng raw manifest bytes/OCI descriptor theo tool được phê duyệt.

### 31.3. Giới hạn

Mẫu JSON không là OCI manifest hợp lệ, hash này chỉ mô phỏng. Expected digest được tính tại chỗ, không có signer/trust root, registry hoặc live image; một kẻ độc hại có thể tạo image và SHA-256 hợp lệ.

## 32. Lab B — So sánh source/staging/prod digest và nhận diện drift

### 32.1. Mục tiêu

Tạo gate cố định: **chỉ PASS nếu mọi environment root digest bằng expected digest**. Giá trị là fixture, không phải image được ký.

~~~python
expected = "sha256:" + "a" * 64
release = {
    "id": "REL-042",
    "subject": expected,
    "targets": {
        "development": expected,
        "staging": expected,
        "production": expected,
    },
}

def check_identity(record):
    subject = record["subject"]
    results = {}
    for environment, actual in record["targets"].items():
        results[environment] = (
            "PASS_SAME_DIGEST_FIXTURE"
            if actual == subject
            else "HOLD_DIGEST_DRIFT"
        )
    return results

assert all(v == "PASS_SAME_DIGEST_FIXTURE"
           for v in check_identity(release).values())

drifted = {
    **release,
    "targets": {**release["targets"], "production": "sha256:" + "b" * 64},
}
assert check_identity(drifted)["production"] == "HOLD_DIGEST_DRIFT"
assert check_identity(drifted)["staging"] == "PASS_SAME_DIGEST_FIXTURE"
print("LAB_B_PASS_CROSS_ENVIRONMENT_IDENTITY")
~~~

### 32.2. Phân tích

Một tag giống nhau không được đưa vào gate thay digest. `PASS_SAME_DIGEST_FIXTURE` chỉ cho biết các chuỗi so được với expected; trong hệ thật phải **resolve digest đáng tin** từ từng registry và kiểm raw manifest/index+blobs. Hash hợp lệ với 64 hex chưa chứng minh là artifact tồn tại.

### 32.3. Bài tập

Nếu stage root digest giống production root digest nhưng stage dùng `repo/stage`, prod `repo/prod`, có vi phạm “same digest” không? **Không nếu raw root manifest/index bytes và graph đúng**; registry hostname/path là phần ngoài digest. Nhưng signature/referrer discovery và authorization phải kiểm riêng.

## 33. Lab C — Synthetic OCI index và platform closure

### 33.1. Mục tiêu

Mô phỏng root index tham chiếu tới hai child manifests và phát hiện bị thiếu arm64. Không dựng OCI image thật.

~~~python
from hashlib import sha256
import json

def raw_json(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True).encode()

blobs = {}

def store(payload):
    identity = "sha256:" + sha256(payload).hexdigest()
    blobs[identity] = payload
    return {"digest": identity, "size": len(payload)}

platforms = {}
for arch in ("amd64", "arm64"):
    config = store(raw_json({"architecture": arch, "os": "linux"}))
    layer = store(("fixture-layer-" + arch).encode())
    manifest = raw_json({"config": config, "layers": [layer]})
    desc = store(manifest)
    platforms["linux/" + arch] = desc

index = raw_json({"manifests": [
    {"platform": platform, **desc}
    for platform, desc in sorted(platforms.items())
]})
root = store(index)

def valid_blob(desc):
    payload = blobs.get(desc["digest"])
    return (payload is not None
            and len(payload) == desc["size"]
            and "sha256:" + sha256(payload).hexdigest() == desc["digest"])

assert valid_blob(root)
assert all(valid_blob(d) for d in platforms.values())
assert set(platforms) == {"linux/amd64", "linux/arm64"}

missing = platforms["linux/arm64"]["digest"]
backup = blobs.pop(missing)
assert not valid_blob(platforms["linux/arm64"])
blobs[missing] = backup
print("LAB_C_PASS_SYNTHETIC_GRAPH_CLOSURE")
~~~

### 33.2. Chú ý

Script minh họa **content-addressed references**, không là parser OCI spec: thiếu `schemaVersion`, media types, platform variants và format layer thực. Trong production phải dùng OCI-aware tool đã được kiểm thử để xác minh cả root index, child manifests, configs và layers; một index đúng digest có thể vẫn bị missing blob.

## 34. Lab D — Signer authorization và promotion decision

### 34.1. Mục tiêu

Phân biệt **chữ ký hợp lệ** với **signer có thẩm quyền** và **target environment đã được approve**. Lab dùng Boolean/verifier verdict **giả định đến từ hệ thống tin cậy**, không xác minh chữ ký số thực.

~~~python
policy = {
    "expectedSubject": "sha256:" + "a" * 64,
    "allowedBuilder": "protected-ci",
    "allowedSigner": "APPROVED-KEY-FINGERPRINT-FIXTURE",
    "target": "production",
}

verdict = {
    "cryptographicSignatureVerified": True,  # MOCK result
    "subject": "sha256:" + "a" * 64,
    "builder": "protected-ci",
    "signer": "APPROVED-KEY-FINGERPRINT-FIXTURE",
    "target": "production",
    "promotionApproved": True,  # MOCK, not from client YAML
}

def policy_findings(rule, result):
    reasons = []
    if result["cryptographicSignatureVerified"] is not True:
        reasons.append("SIGNATURE_UNVERIFIED")
    if result["subject"] != rule["expectedSubject"]:
        reasons.append("SUBJECT_MISMATCH")
    if result["builder"] != rule["allowedBuilder"]:
        reasons.append("BUILDER_UNAUTHORIZED")
    if result["signer"] != rule["allowedSigner"]:
        reasons.append("SIGNER_UNAUTHORIZED")
    if result["target"] != rule["target"]:
        reasons.append("WRONG_ENVIRONMENT")
    if result["promotionApproved"] is not True:
        reasons.append("NO_PROMOTION_APPROVAL")
    return reasons

assert policy_findings(policy, verdict) == []
assert "SIGNER_UNAUTHORIZED" in policy_findings(
    policy, {**verdict, "signer": "UNKNOWN"})
assert "NO_PROMOTION_APPROVAL" in policy_findings(
    policy, {**verdict, "promotionApproved": False})
assert "SUBJECT_MISMATCH" in policy_findings(
    policy, {**verdict, "subject": "sha256:" + "b" * 64})
print("LAB_D_PASS_POLICY_REASONING_NOT_SIGNATURE_VERIFICATION")
~~~

### 34.2. Ranh giới giả lập

Nếu người dùng đưa `cryptographicSignatureVerified: true` hoặc `promotionApproved: true` trong manifest do họ tự sửa mà hệ thống tin, đó là lỗ hổng authorization nghiêm trọng. Verdict thật phải được tạo bởi trusted verifier/approval service, qua channel được xác thực và audit; không dùng label/annotation làm nguồn sự thật.

## 35. Lab E — CVE DB freshness khi đang promote

### 35.1. Mục tiêu

Cho thấy artifact D1 giữ nguyên digest nhưng scan evidence từ DB cũ không đủ để production approval. Code dùng thời gian UTC giả và **không quét CVE thật**.

~~~python
from datetime import datetime, timezone, timedelta

review_time = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
max_age = timedelta(days=7)  # example only, organization-specific

scans = [
    {"id": "new-db", "dbTime": review_time - timedelta(days=2),
     "signatureTrusted": True, "openCritical": 0},
    {"id": "stale-db", "dbTime": review_time - timedelta(days=30),
     "signatureTrusted": True, "openCritical": 0},
    {"id": "critical", "dbTime": review_time - timedelta(days=1),
     "signatureTrusted": True, "openCritical": 1},
]

def gate(scan):
    if scan["signatureTrusted"] is not True:
        return "HOLD_UNTRUSTED_SCAN"
    age = review_time - scan["dbTime"]
    if age < timedelta(0):
        return "HOLD_CLOCK_OR_TIMESTAMP_REVIEW"
    if age > max_age:
        return "HOLD_STALE_DB"
    if scan["openCritical"] > 0:
        return "HOLD_CRITICAL_FINDING"
    return "PASS_SCAN_POLICY_FIXTURE_ONLY"

results = {s["id"]: gate(s) for s in scans}
assert results == {
    "new-db": "PASS_SCAN_POLICY_FIXTURE_ONLY",
    "stale-db": "HOLD_STALE_DB",
    "critical": "HOLD_CRITICAL_FINDING",
}
print("LAB_E_PASS_FRESHNESS_AND_RISK_GATES", results)
~~~

### 35.2. Hạn chế

`max_age=7 ngày` là ngưỡng học tập, **không phải chuẩn chung**. `openCritical=0` không chứng minh không còn rủi ro do scanner coverage, false negatives, source code flaws, zero-days và advisory delay. Trong hệ thật phải verify DB snapshot/source, SBOM, exploitability/VEX và policy/clock. Tạo CVE exception cần reviewer và expiry.

## 36. Lab F — State machine promotion phải fail-closed

### 36.1. Mục tiêu

Tập thiết kế release progression: một bước FAIL/HOLD không được phép “skip thẳng” tới production. Mô hình chỉ quản lý state dictionaries, không cấp quyền registry hoặc deploy.

~~~python
STATES = ("BUILT", "DEV_VERIFIED", "STAGE_APPROVED",
          "PRODUCTION_APPROVED", "DEPLOYED")
PROMOTION_GATES = {
    "DEV_VERIFIED": ("buildSignature", "unitTests"),
    "STAGE_APPROVED": ("sameDigestAtStage", "stageTests", "sbomMatches"),
    "PRODUCTION_APPROVED": (
        "sameDigestAtProd", "freshCveVerdict", "releaseApproval"),
    "DEPLOYED": ("admissionPassed", "healthyRollout"),
}

def promote(current, target, checks):
    if current not in STATES or target not in STATES:
        return "HOLD_UNKNOWN_STATE"
    if STATES.index(target) != STATES.index(current) + 1:
        return "HOLD_INVALID_TRANSITION"
    if not all(checks.get(name) is True
               for name in PROMOTION_GATES[target]):
        return "HOLD_MANDATORY_GATE"
    return target

all_checks = {key: True
              for requirements in PROMOTION_GATES.values()
              for key in requirements}
assert promote("BUILT", "DEV_VERIFIED", all_checks) == "DEV_VERIFIED"
assert promote("BUILT", "PRODUCTION_APPROVED", all_checks) == (
    "HOLD_INVALID_TRANSITION")
assert promote("STAGE_APPROVED", "PRODUCTION_APPROVED",
               {**all_checks, "sameDigestAtProd": False}) == (
    "HOLD_MANDATORY_GATE")
assert promote("STAGE_APPROVED", "PRODUCTION_APPROVED", all_checks) == (
    "PRODUCTION_APPROVED")
print("LAB_F_PASS_FAIL_CLOSED_STATE_MACHINE")
~~~

### 36.2. Giới hạn

Mô hình không có concurrency, approvals có chữ ký, expiry, rollback state hay DB transaction. Trong CI/CD thật phải dùng atomic release locks, idempotent promotion, concurrency controls và audit; không nhận các `checks=True` từ client. Muốn vá artifact sau gate, tạo release mới thay vì sửa state history.

## 37. Lab G — Một digest, hai cấu hình môi trường

### 37.1. Mục tiêu

Phân biệt **same artifact** với **different runtime config**. Lab không tạo Kubernetes resources hoặc ghi Secrets.

~~~python
image = "sha256:" + "a" * 64
envs = {
    "staging": {
        "imageDigest": image,
        "replicas": 1,
        "dbHost": "staging-db.internal",
        "serviceAccount": "payments-staging",
        "configVersion": "config-stage-v4",
    },
    "production": {
        "imageDigest": image,
        "replicas": 5,
        "dbHost": "prod-db.internal",
        "serviceAccount": "payments-prod",
        "configVersion": "config-prod-v8",
    },
}

assert envs["staging"]["imageDigest"] == envs["production"]["imageDigest"]
assert envs["staging"]["replicas"] != envs["production"]["replicas"]
assert envs["staging"]["dbHost"] != envs["production"]["dbHost"]
assert envs["staging"]["serviceAccount"] != envs["production"]["serviceAccount"]

# Misconfiguration: image digest has changed while moving environments.
broken = {**envs["production"], "imageDigest": "sha256:" + "b" * 64}
assert broken["imageDigest"] != envs["staging"]["imageDigest"]
print("LAB_G_PASS_ARTIFACT_VS_CONFIGURATION")
~~~

### 37.2. Thảo luận

Trong môi trường thật, thông tin khác nhau nằm trong ConfigMaps/Secrets, resource policies và external dependencies. **Không** nhúng DB password hoặc production certificate vào image. Secret name/version/rotation còn tác động tới runtime behavior, nên cấu hình phải được test và phê duyệt riêng.

### 37.3. Không kết luận quá mức

Code chỉ so chuỗi digest được cung cấp; không xác minh registry, API authorization, config schema, network connectivity hoặc DB migration. Một app có cùng digest vẫn có thể có bugs khác nhau theo feature flags.

## 38. Lab H — Rollback theo digest và current policy

### 38.1. Mục tiêu

Nhận biết rollback D0 chỉ hợp lệ nếu D0 còn trong registry, đúng approval và **không bị revoke/known-unsafe** vào thời điểm rollback.

~~~python
releases = {
    "D0": {"digest": "sha256:" + "0" * 64,
           "approved": True, "revoked": False,
           "registryGraphAvailable": True, "schemaCompatible": True},
    "D1": {"digest": "sha256:" + "1" * 64,
           "approved": True, "revoked": True,
           "registryGraphAvailable": True, "schemaCompatible": True},
    "DOLD": {"digest": "sha256:" + "2" * 64,
             "approved": True, "revoked": False,
             "registryGraphAvailable": False, "schemaCompatible": False},
}

def rollback_gate(item):
    if item["approved"] is not True or item["revoked"] is True:
        return "HOLD_UNAUTHORIZED_OR_REVOKED"
    if item["registryGraphAvailable"] is not True:
        return "HOLD_MISSING_IMAGE_BLOBS"
    if item["schemaCompatible"] is not True:
        return "HOLD_SCHEMA_RISK"
    return "PASS_ROLLBACK_PRECONDITIONS_FIXTURE"

assert rollback_gate(releases["D0"]) == "PASS_ROLLBACK_PRECONDITIONS_FIXTURE"
assert rollback_gate(releases["D1"]) == "HOLD_UNAUTHORIZED_OR_REVOKED"
assert rollback_gate(releases["DOLD"]) == "HOLD_MISSING_IMAGE_BLOBS"
print("LAB_H_PASS_ROLLBACK_POLICY")
~~~

### 38.2. Hạn chế

`approved/revoked` là giả và không thay trusted approval service. Rollback trong Kubernetes có thể không rollback ConfigMaps, Secrets, PVC data, DB migrations hoặc user sessions. Dùng GitOps change/approval với exact D0 digest và verify readiness/SLO sau rollback.

## 39. Lab I — Static release map kiểm images và init containers

### 39.1. Mục tiêu

Phát hiện một init image tag-only lọt qua trong khi main app image đã pin. Lab nhận **dữ liệu tổng hợp**, không parse YAML/Helm thật.

~~~python
approved_registry = "registry.prod.example.invalid/"
approved_digests = {"a" * 64, "b" * 64, "c" * 64}

containers = [
    {"kind": "container", "name": "api",
     "image": approved_registry + "team/api@sha256:" + "a" * 64},
    {"kind": "initContainer", "name": "migrate",
     "image": approved_registry + "team/migrate:latest"},
    {"kind": "sidecar", "name": "proxy",
     "image": approved_registry + "team/proxy@sha256:" + "b" * 64},
]

def validate_ref(ref):
    if not ref.startswith(approved_registry):
        return "UNAPPROVED_REGISTRY"
    if ref.count("@sha256:") != 1:
        return "TAG_ONLY_OR_INVALID_REF"
    suffix = ref.split("@sha256:", 1)[1]
    if len(suffix) != 64 or any(ch not in "0123456789abcdef" for ch in suffix):
        return "INVALID_DIGEST_FORMAT"
    if suffix not in approved_digests:
        return "DIGEST_NOT_APPROVED"
    return "PASS_REFERENCE_FORMAT_AND_ALLOWLIST_FIXTURE"

results = {c["name"]: validate_ref(c["image"]) for c in containers}
assert results["api"].startswith("PASS_")
assert results["migrate"] == "TAG_ONLY_OR_INVALID_REF"
assert results["proxy"].startswith("PASS_")
print("LAB_I_PASS_INIT_IMAGE_DRIFT_DETECTION")
~~~

### 39.2. Hạn chế

Parser dùng `startswith` đơn giản không phải image-reference parser production; format của OCI repository/digest cần validator chuẩn hóa để tránh ambiguity. Lab cũng không kiểm signature, registry existence, trusted authority hay mutating webhook injection. Trong pipeline thật kiểm **rendered/effective PodSpec** bao gồm init/sidecar/ephemeral images, không tin chỉ values.yaml.

## 40. Lab J — Kiểm Kubernetes image references chỉ đọc

### 40.1. Điều kiện

Chỉ thực hiện trên cluster lab/namespace được cấp quyền `get/list`. Nếu không có Kubernetes hoặc permission, ghi `NOT_EXECUTED`; không yêu cầu cluster-admin. Lệnh không thay đổi Deployment, Pod, registry hay tags.

~~~bash
kubectl config current-context
kubectl version --client

# Replace 'training' and DEPLOYMENT_NAME with an authorized test workload.
kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{range .spec.template.spec.initContainers[*]}{"init "}{.name}{" "}{.image}{"\n"}{end}{range .spec.template.spec.containers[*]}{"app "}{.name}{" "}{.image}{"\n"}{end}'

# Compare with actual Pod spec after mutation and container runtime report.
kubectl -n training get pods -o wide
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{" spec="}{.image}{"\n"}{end}'
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'
~~~

### 40.2. Kết luận đúng

PodSpec cho biết **đã khai** image gì; containerStatuses/imageID phản ánh runtime với định dạng CRI-dependent. Không thể chỉ lấy `imageID` rồi kết luận giống root OCI index; cần source/staging/prod registry manifest evidence và release record. Không đọc Secret data, kubeconfig/private registry token hoặc runtime credentials.

### 40.3. Phiếu nộp

~~~text
Context/namespace: AUTHORIZED_TEST
Deployment template images: OBSERVED / NOT_EXECUTED
Init/sidecar images: OBSERVED / NOT_EXECUTED
Actual Pod images after admission: OBSERVED / NOT_EXECUTED
Runtime imageID: OBSERVED / NOT_EXECUTED
OCI root manifest/index digest at registry: NOT_VERIFIED
Signature/provenance/scan and promotion approval: NOT_VERIFIED
No live cluster changes: YES
~~~

## 41. Lab K — Server-side dry-run Pod dùng pin digest

### 41.1. Điều kiện và cách hiểu

Lab tùy chọn trên namespace thử `training` và context được phép. `--dry-run=server` gửi object qua API validation/admission nhưng không lưu Pod nếu cluster/webhooks hỗ trợ đúng dry-run; **không pull image, không chứng minh digest tồn tại, không tạo workload thực**. Chỉ dùng khi admission webhooks/sideEffects đã được Platform review.

~~~bash
kubectl config current-context

kubectl -n training create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: digest-promotion-dryrun
  labels:
    app: digest-promotion-dryrun
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      imagePullPolicy: IfNotPresent
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML
~~~

`aaaaaaaa...` là **digest giả dạng 64 ký tự hex**, hostname không có image thực. Lệnh không phải bài test image pull hoặc registry readiness. Nếu admission chặn vì `digest not allowlisted`, đó có thể là kết quả policy **đúng**. Nếu dry-run thành công, chỉ nói server validation/admission chấp nhận PodSpec với context hiện tại, không nói signature verified hoặc deployment lên production đã thành công.

### 41.2. Bảng kết quả

| API response | Kết luận | Không thể kết luận |
|---|---|---|
| Created (server dry run) | Validation/admission request PASS | Image tồn tại/pull được |
| Forbidden by RBAC | Principal thiếu quyền tạo Pod | Image/digest không an toàn |
| Denied by image policy | Cluster gate không cho reference này | Registry digest drift |
| Dry-run webhook error | API admission/webhook config cần điều tra | Runtime app lỗi |

Không xóa Pod sau dry-run vì Pod không được tạo. Không đổi policy thành fail-open để fixture được PASS.

## 42. Lab L — Tabletop: staging cùng digest, prod copy bị đổi

### 42.1. Kịch bản giả

~~~text
RELEASE-IR-TRAINING-042
08:00 CI build payments image root digest D1; signs provenance/SBOM.
09:00 D1 passes development tests and stage integrity checks.
10:00 Staging D1 passes integration/security tests.
11:00 Production mirror job reports success.
11:02 Production manifest index digest observed = D2, not D1.
11:03 Registry reports schema conversion and only linux/amd64.
11:04 Operator suggests editing release record expected digest to D2.
11:05 Security CVE update flags a new critical advisory in base layer.
11:06 Product owner requests immediate production promotion due deadline.
~~~

Đây là **diễn tập**, không phải lệnh copy/triển khai thật.

### 42.2. Nhiệm vụ nhóm

| Vai | Quyết định cần báo |
|---|---|
| CI/release engineer | D1 source digest, build provenance và root index/platforms |
| Registry/Platform | Tìm nguyên nhân D2: rewrite, missing child, wrong tool/options |
| Security | Signature/subject integrity, new CVE risk, exception policy |
| QA | Kết quả staging tests có áp cho D2 không |
| SRE | Rollout readiness, canary SLO, rollback D0 |
| Incident/change lead | HOLD/REJECT, approve retry hoặc create new release |

### 42.3. Đáp án cốt lõi

**HOLD production**. Không sửa source digest trong release record để “pass”. D2 là digest khác D1; staging test evidence không tự bao phủ D2. Cần xử lý mirror để bảo toàn D1+platform graph hoặc tạo artifact mới và chạy lại evidence/gates nếu business chấp nhận đổi yêu cầu. CVE advisory mới cần policy review ngay cả khi giữ được D1. Giữ audit và báo product owner về thời điểm/quy trình recovery theo SLO, không vượt security controls.

### 42.4. Bài nộp

~~~text
Source D1 and build provenance:
Stage D1 raw manifest/index and platform descriptors:
Prod D2 raw manifest/index and platform descriptors:
Difference root cause + tool/registry versions:
Signature/SBOM/CVE subject binding:
New CVE DB/advisory status:
Decision HOLD/REJECT/APPROVE_NEW_RELEASE:
Required remediation and retest:
Approved rollback D0 and DB compatibility:
Owner/change ticket/audit/evidence gaps:
~~~

## 43. Checklist kiểm soát promotion cùng OCI image digest

### A. Source/build integrity

- [ ] Đã ghi đúng source repository/commit được review, protected CI workflow và builder identity.
- [ ] Base image từ `FROM` được pin theo digest; dependencies/lockfiles và toolchain version được quản trị.
- [ ] Không build riêng một image khác cho staging hoặc production từ cùng commit.
- [ ] CI xuất một **immutable root OCI manifest/index digest** sau build.
- [ ] Multi-platform release có danh sách child manifest digests/architectures/variants cần triển khai.
- [ ] Release record có artifact mapping theo component (app/init/sidecar/worker), không chỉ tên chart.
- [ ] Image signing/provenance/SBOM/scan evidence bind đúng subject và builder, không chỉ có filenames.
- [ ] CI builder key và registry credentials không nằm trong app image hoặc public logs.
- [ ] Các nguồn build/scripts không dùng mutable `latest` hoặc remote dependencies không kiểm soát.

### B. Digest và registry graph

- [ ] Source digest được resolve bằng OCI/registry-aware tool và ghi raw manifest/index media type.
- [ ] Copy tool/version/options đã rehearsal, đặc biệt multi-architecture handling.
- [ ] Destination root digest được **đọc lại từ registry đích** sau copy.
- [ ] Source/destination root digest giống hệt, không chỉ tag trùng.
- [ ] Tất cả platform descriptors, child manifests, config/layer blobs đã tồn tại và verified.
- [ ] Không có OCI schema/media conversion hoặc re-compression ngoài policy.
- [ ] Registry replication có kết quả hoàn tất ở đúng region trước GitOps rollout.
- [ ] Signatures/SBOM/provenance/attestations/referrers được chuyển và verify riêng.
- [ ] Registry TLS/CA/SAN/credentials đúng; không tắt TLS verification để chữa lỗi.
- [ ] Tag immutability và repository RBAC hỗ trợ audit, nhưng runtime pin `@digest`.
- [ ] Retention/garbage collection giữ verified release/rollback blobs và evidence.

### C. Security verification

- [ ] Trusted signature verifier có allowlist public key/issuer/identity/target repo.
- [ ] Signature hợp lệ **và** signer được cấp quyền, không tin signer bất kỳ.
- [ ] SLSA/in-toto provenance chứa approved source commit, builder và subject digest.
- [ ] SBOM SPDX/CycloneDX subject/coverage được verify, bao gồm platform artifacts theo policy.
- [ ] CVE scan tool/DB snapshot age và security policy freshness đạt yêu cầu khi promote.
- [ ] VEX/exception có trusted producer, justification, expiry và risk owner.
- [ ] CVE critical mới được xử lý **trước** production, dù image digest unchanged.
- [ ] Admission chặn unapproved digest, tag-only và unknown image/signers.
- [ ] Security policy/trust roots không bị developer tự sửa để làm gate PASS.
- [ ] Có kênh revocation/signer compromise, inventory image releases đã triển khai.

### D. Environment approvals và GitOps

- [ ] Staging tests và production approval gắn exact subject digest, không chỉ version string.
- [ ] Production approver có quyền phù hợp và tách với CI builder/push principal.
- [ ] Signed promotion record ghi source tier, target tier, change ID, time/expiry, approvals.
- [ ] GitOps PR chỉ trỏ target internal `repo@sha256:<verified>`, không rebuild image.
- [ ] Rendered Helm/Kustomize manifest đã được kiểm sau templating, mutations và webhook injection.
- [ ] Các image trong init/sidecar/ephemeral containers đều có verified digests.
- [ ] Environment-specific ConfigMap/Secret/RBAC/NetworkPolicy quản lý riêng, không bake vào image.
- [ ] Không in production secrets/kubeconfig trong PR/ticket/lab.
- [ ] Admission gate ở production kiểm cả digest, signatures/provenance và promotion authorization.
- [ ] GitOps drift detection và manual changes được audit; không áp command `set image` ngoài quy trình.

### E. Kubernetes runtime và availability

- [ ] Kubelet/node có internal registry pull access phù hợp; node không được push production.
- [ ] Effective PodSpec có correct digest references sau mọi admission mutations.
- [ ] Runtime `imageID` được giải thích theo CRI và platform, không nhầm Docker config ID với OCI index.
- [ ] Node pools dùng amd64/arm64 được test child artifacts phù hợp.
- [ ] Readiness/startup/probes, PDB, rollout strategy và resource quotas được xác minh.
- [ ] Canary/blue-green test đúng **same digest**, không xây image canary đặc biệt.
- [ ] Error rates, latency, memory, startup, backend compatibility và security telemetry được quan sát.
- [ ] Cấu hình môi trường ngoài image có version/approval và phù hợp release.
- [ ] Quản trị ServiceAccount/RBAC, secrets, imagePullSecrets, TLS, NetworkPolicy và runtime hardening.
- [ ] Không tuyên bố cùng digest = cùng app behavior hoặc cùng trạng thái database.

### F. Rollback và data compatibility

- [ ] Previous known-good D0 vẫn còn trong registry, đủ OCI graph/evidence.
- [ ] D0 còn được phép theo current CVE/signature/revocation policy.
- [ ] DB schema/data migration có khả năng backward compatibility hoặc restore strategy rõ.
- [ ] Rollback qua GitOps PR/change với exact D0 digest và approver.
- [ ] Có plan canary rollback, traffic drain, SLO checks, failure threshold.
- [ ] Không dùng mutable tag `previous` làm nguồn sự thật.
- [ ] Không xóa blobs/referrers khi registry GC/retention ngoài release policy.
- [ ] Audit ghi D1→D0 và lý do, trạng thái credentials và open vulnerabilities.

### G. Recovery khi có drift/sự cố

- [ ] Production mirror digest khác expected D1 ⇒ HOLD, không sửa record cho khớp.
- [ ] Missing platform hoặc blob ⇒ copy lại/verify OCI graph, không phớt lờ vì một node chạy được.
- [ ] Signature/referrer missing ⇒ bổ sung signed evidence và verify subject tại đích.
- [ ] Critical CVE mới ⇒ HOLD/re-evaluate; khi cần build mới D2, test và promote từ đầu.
- [ ] Registry/CI signer compromised ⇒ khóa quyền, preserve audit, revoke trust và kiểm running artifacts.
- [ ] Registry x509/401/403 ⇒ sửa TLS/RBAC/credentials thay vì dùng insecure bypass.
- [ ] Release owner, SRE, Security và incident commander có đường escalation.
- [ ] Có telemetry và root-cause record; không xóa raw manifests/logs trước IR theo retention policy.

### H. Báo cáo và audit

- [ ] Mỗi gate có PASS/HOLD/REJECT, input subject digest và versioned policy.
- [ ] Có source root manifest/index, child digests, destination roots, copy tool/config versions.
- [ ] Có SBOM/provenance/signature, security scan DB, staging test và approvals.
- [ ] Có GitOps commit/PR, rendered Pod refs, rollout evidence và imageID observation.
- [ ] Có owner của mỗi exception, expiry, approval và residual risk.
- [ ] Có thông tin chưa verify tách biệt với những gì fixture/lab đã kiểm.
- [ ] Cấm ghi `PRODUCTION_VERIFIED` chỉ vì hash chuỗi trong Python bằng nhau.

## 44. Ba mươi tình huống thực tế và cách ra quyết định

### Tình huống 1 — Cùng commit, build ba lần

Development/staging/production cùng `git SHA` nhưng sử dụng ba image digests. **Quyết định:** chưa đạt build-once; khóa một artifact CI, đưa qua gates và promote cùng root digest. Không dùng same commit thay bằng chứng content identity.

### Tình huống 2 — Tag `release-042` được ghi đè

Registry tag đổi khi staging đã pull. **Quyết định:** pin `@sha256:D` trong release record/manifest, bật tag immutability và audit registry push identities.

### Tình huống 3 — Docker image ID khác OCI index digest

Operator so local image ID (config digest) với root index rồi báo tampering. **Quyết định:** phân biệt các đối tượng hash; dùng raw registry manifests/index và child digests.

### Tình huống 4 — Chỉ mirror amd64

CI dùng `skopeo copy` không chọn all platforms, production arm64 `ImagePullBackOff`. **Quyết định:** mirror root index cùng child graphs đúng platform, kiểm destination và test trên architecture đích.

### Tình huống 5 — Root digest bằng nhau nhưng thiếu layer

Registry có đúng index D nhưng thiếu referenced blob. **Quyết định:** image graph chưa complete; HOLD, sửa mirror/storage/retention và verify descriptor closure.

### Tình huống 6 — Registry re-compress layer

Ứng dụng chạy tương đương nhưng destination manifest digest mới. **Quyết định:** same-digest invariant FAIL, không dùng staging test/approval D1 cho D2; sửa byte-preserving copy hoặc tạo release identity mới.

### Tình huống 7 — OCI→Docker media type conversion

Registry rewriting tạo digest khác với root OCI index gốc. **Quyết định:** kiểm copy options/registry support, giữ original raw content hoặc HOLD để re-evaluate dưới policy khác.

### Tình huống 8 — Mirror job success, signature mất

`skopeo copy --all` chuyển image nhưng thiếu Sigstore referrers. **Quyết định:** nhận biết `--all` không đồng nghĩa copy mọi referrer; inventory/copy/verify signatures, SBOM và attestations riêng.

### Tình huống 9 — Signature valid, signer không được phép

Image được ký bằng test key. **Quyết định:** cryptographic valid ≠ production authorized; deny và đối chiếu trusted key/issuer/identity.

### Tình huống 10 — Builder workflow không protected

Provenance subject đúng D1 nhưng build từ unreviewed branch. **Quyết định:** signer chưa đủ; kiểm source/commit/builder workflow policy trước promotion.

### Tình huống 11 — SBOM bind nhầm digest

SBOM của D0 được đính kèm release D1. **Quyết định:** reject evidence subject mismatch, tạo/verify SBOM đúng D1; không sửa signed statement bằng tay.

### Tình huống 12 — CVE critical xuất hiện sau stage PASS

Bytes D1 không đổi nhưng rủi ro thay. **Quyết định:** kiểm scan freshness/advisory/exception policy; HOLD hoặc approve có điều kiện theo authority, thường cần build D2 đã vá.

### Tình huống 13 — VEX `not_affected` không có nguồn tin cậy

Một JSON tự khai miễn trừ CVE. **Quyết định:** kiểm signed producer/subject/justification và authority; không miễn chỉ vì file tồn tại.

### Tình huống 14 — Manual hotfix trong Pod

Operator `exec` vào container production để cài package. **Quyết định:** writable runtime diverges from immutable artifact; incident remediation phải build/test/promote image digest mới, không tuyên bố cùng release state.

### Tình huống 15 — Dockerfile có env production key

Build args làm image có password, mỗi môi trường build khác. **Quyết định:** dừng secrets trong image, rotate key và dùng runtime secret management; không bỏ qua supply-chain exposures.

### Tình huống 16 — Stage và prod DB schemas khác

D1 vượt integration test staging, migration production không backward compatible với D0. **Quyết định:** cần plan expand/contract, backups, release ordering và rollback risk assessment; same digest không giải quyết data compatibility.

### Tình huống 17 — Canary image khác production image

Canary tự rebuild từ cùng branch rồi dùng image C1, production dùng D1. **Quyết định:** đo canary trên chính D1 với traffic khác, không lấy kết quả C1 làm guarantee D1.

### Tình huống 18 — Helm values khai digest nhưng template dùng tag

Rendered Pod image vẫn `:latest`. **Quyết định:** kiểm rendered/effective PodSpec, sửa template/chart version, admission block tag-only.

### Tình huống 19 — Kustomize rewrite không match source image name

`images[].name` không trùng tên Deployment image cũ. **Quyết định:** rendered object còn image nguồn; fail CI, sửa kustomization và kiểm output trước GitOps merge.

### Tình huống 20 — Mutating webhook inject sidecar tag mutable

App D1 pin digest nhưng service mesh sidecar là `proxy:latest`. **Quyết định:** xét toàn Pod release/supply chain; policy mọi init/sidecar/ephemeral image sau mutation.

### Tình huống 21 — Người dùng patch image trực tiếp ở cluster

GitOps source ghi D1, Deployment hiện ghi D2. **Quyết định:** drift; xác định principal/audit, reconcile theo approved release, không hợp thức hóa thủ công bằng thay Git record.

### Tình huống 22 — Production mirror chưa replicate xong

Registry A báo D1, region B `manifest unknown`. **Quyết định:** gate deployment phải kiểm readiness/digest/blob closure ở từng vùng đích, không chỉ success từ một mirror job.

### Tình huống 23 — Registry x509 fail

Release engineer bật `--tls-verify=false`. **Quyết định:** sửa CA/SAN/certificate/time/trust chain, không biến lỗi availability thành credential interception risk.

### Tình huống 24 — CI builder có quyền push production

Một compromised pipeline có thể tự promote. **Quyết định:** tách publisher, security verifier, approver, promoter và GitOps roles, audit changes và revoke leaked tokens.

### Tình huống 25 — Artifact được ký nhưng promotion chưa duyệt

CI signer hợp lệ, QA chưa có staging results. **Quyết định:** subject trusted build ≠ production authorized; HOLD chờ test/approval evidence.

### Tình huống 26 — imagePullPolicy IfNotPresent và node cache

Pod chạy từ cache của node. **Quyết định:** same digest pin vẫn giúp content identity nhưng cần verify cache/CRI behavior và chính sách registry/attestation; cache không tự cấp authorization.

### Tình huống 27 — Rollback `:previous` đã đổi

Tag cũ trỏ digest revoked. **Quyết định:** chọn D0 exact digest, kiểm current CVE/signature policy, registry retention, DB schema và change approval.

### Tình huống 28 — Rollback image D0 không rollback database

D1 đã drop column và D0 cần column đó. **Quyết định:** không chỉ thay Deployment image; có data recovery/migration plan, xem forward-fix hay backward-compat release.

### Tình huống 29 — Signer bị lộ sau khi releases đã deploy

Đội Security cập nhật trust denylist nhưng production vẫn chạy images do signer đó ký. **Quyết định:** inventory running releases và revocation scope, incident response, rebuild/reapprove trusted digests, không chỉ chặn future promotion.

### Tình huống 30 — Image cùng digest nhưng business logic vẫn lỗi

Staging/prod cùng D1, production lỗi do feature flag hoặc permissions. **Quyết định:** invariant image identity PASS nhưng environment/runtime tests FAIL; xử lý cấu hình, secret/RBAC/traffic/dependencies và release gate riêng.

### Kiểm tra nhanh

1. Cùng Git commit có chắc cùng OCI digest? **Không.**
2. Tag là identity bất biến? **Không.**
3. Docker image ID luôn bằng OCI index digest? **Không.**
4. Thay thứ tự JSON trong raw manifest có thể đổi digest? **Có.**
5. Cùng root index digest có bảo đảm blob đã được lưu đầy đủ? **Không.**
6. `skopeo copy --all` có tự copy mọi signature/referrer? **Không được giả định.**
7. Same digest có cho phép image khác nhau giữa environments? **Không.**
8. ConfigMap/Secret theo môi trường có thể khác dù image giống? **Có.**
9. Image signature toán học valid có đủ quyền production? **Không.**
10. Staging test D1 có áp dụng trực tiếp cho rewritten D2? **Không.**
11. CVE mới có thể thay risk verdict dù D1 không đổi? **Có.**
12. Fix CVE bằng sửa running container có tạo immutable release mới? **Không.**
13. Admission cần kiểm image của init/sidecar? **Có.**
14. `--dry-run=server` có pull image thật? **Không.**
15. Pod `Running` có chứng minh SBOM và signer valid? **Không.**
16. Rollback nên dùng exact previously approved digest? **Có.**
17. Rollback OCI image có tự rollback schema/PVC? **Không.**
18. Registry replication success có thể chưa đủ nếu missing platform? **Có.**
19. Signed promotion attestation có được thay build provenance không? **Không.**
20. Same image digest có bảo đảm production SLO giống staging? **Không.**

## 45. Rubric đánh giá và phiếu nộp bằng chứng

### 45.1. Tiêu chí đạt

| Tiêu chí | Đạt khi | Sai hoặc chưa đạt khi |
|---|---|---|
| Build once | Chỉ có một OCI release subject cho cùng release | Rebuild image ở từng environment |
| Tag vs digest | Phân biệt mutable tag và immutable OCI content identity | Tin `:release` là nội dung cố định |
| Root vs child digest | Phân biệt index/manifest/config/layer và multiarch | So Docker image ID với index digest |
| Raw manifest hashing | Hash raw bytes theo OCI descriptor/registry | Tự parse/serialize JSON rồi coi digest không đổi |
| Graph closure | Đủ child manifests/config/layer blobs | Root index đúng nhưng missing arm64 layer |
| Registry mirror | Đọc lại destination digest và media type | Kết luận copy success = digest match |
| Referrers | Kiểm SBOM/signatures/provenance tại đích | Tin `--all` chuyển tất cả attestation |
| Build provenance | Đúng builder/source/commit/workflow/subject | Tin một string `trusted-builder` chưa ký |
| SBOM | Đúng subject/coverage và signed identity | Gắn SBOM của D0 cho D1 |
| Signer authorization | Trusted signer/issuer/repository scope | Dùng bất kỳ signature hợp lệ |
| CVE freshness | Rà DB version/age/exception khi promote | Dùng scan quá cũ như PASS vĩnh viễn |
| Promotion authority | Approval environment riêng với builder | CI một mình tự push và approve production |
| GitOps | PR/change pin exact `repo@digest` | Tag-only hoặc manual patch ngoài source of truth |
| Config separation | Image same; runtime config/Secrets riêng | Rebuild image để thêm DB password |
| Effective PodSpec | Kiểm init/sidecar/mutated image references | Chỉ kiểm `values.yaml` |
| Admission | Checks artifact + signed approval, fail-closed | Tin client annotation `verified=true` |
| Runtime identity | Đối chiếu PodSpec/CRI imageID đúng semantics | Gọi mọi imageID là OCI index digest |
| Rollout | Canary/blue-green cùng D và đo SLO | Canary test image khác |
| DB/state compatibility | Có migration/rollback planning | Chỉ undo Deployment image |
| Rollback | Chọn D0 allowed, available, schema compatible | Dùng mutable `previous` |
| Incident readiness | HOLD khi drift/revocation/critical CVE | Sửa expected digest để bỏ gate |
| Lab A/B | So bytes và cross-env digest strings đúng | Tuyên bố đã kiểm OCI registry thật |
| Lab C | Nhận diện missing platform/blob | Bỏ qua graph closure |
| Lab D | Tách crypto verdict và signer authority | Tin Boolean do untrusted input |
| Lab E/F | DB freshness + state machine fail-closed | Skip gate khi production gấp |
| Lab G/H | Environment config khác và rollback preconditions | Nhầm same digest = same DB data |
| Lab I | Phát hiện tag-only init container | Chỉ check app container |
| Lab J/K | Read-only/dry-run đúng quyền, đúng giới hạn | Báo deployed/verified từ dry-run |
| Lab L | HOLD khi stage D1/prod D2 | Tự update release record D2 |
| Reporting | PASS/FAIL/NOT_EXECUTED và unknowns trung thực | Bịa chữ ký/registry production evidence |

### 45.2. Mẫu bài nộp

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: updates-remediation-004
Topic: Quảng bá cùng một image digest qua các môi trường
Scope: synthetic fixtures / authorized Kubernetes test cluster
Production Docker/registry/Kubernetes changes: NONE

Artifact release:
  release ID:
  approved source repo + commit:
  builder/workflow:
  OCI root manifest/index digest:
  root media type:
  platforms and child manifest digests:
  SBOM / signed provenance / signature references:
  scanner and vulnerability database snapshot:
  source test evidence:

Transfer:
  source registry and digest:
  staging registry and observed digest:
  production registry and observed digest:
  copy tools/versions and preservation settings:
  child blobs/platform completeness:
  signatures/SBOM/provenance at destination:
  content identity: PASS / HOLD / NOT_VERIFIED

Environment approval:
  staging test evidence bound to subject:
  production signature and signer authorization:
  CVE freshness, open findings, exceptions:
  release approver, target, scope, expiry:
  GitOps PR/commit and image reference:
  rendered PodSpec images incl init/sidecars:
  runtime imageID observations:
  config/secrets/schema compatibility risks:

Lab results:
  A raw bytes SHA256: PASS / FAIL / NOT_EXECUTED
  B cross-environment digests: PASS / FAIL / NOT_EXECUTED
  C synthetic OCI graph: PASS / FAIL / NOT_EXECUTED
  D signer/promotion policy: PASS / FAIL / NOT_EXECUTED
  E CVE DB freshness: PASS / FAIL / NOT_EXECUTED
  F promotion state machine: PASS / FAIL / NOT_EXECUTED
  G environment config separation: PASS / FAIL / NOT_EXECUTED
  H rollback prerequisites: PASS / FAIL / NOT_EXECUTED
  I static init/sidecar reference: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only: PASS / FAIL / NOT_EXECUTED
  K Kubernetes dry-run: PASS / FAIL / NOT_EXECUTED
  L incident tabletop: PASS / FAIL / NOT_EXECUTED

Deployment/recovery decision:
  current approved digest and target:
  rollout strategy, SLO/error budget:
  D0 rollback digest and current security status:
  DB migration/PVC compatibility:
  PASS / HOLD / REJECT / NOT_VERIFIED:
  evidence gaps, owner, approval and next actions:
~~~

### 45.3. Chấm điểm trung thực

Không có registry/cluster lab thì ghi `NOT_EXECUTED` cho J/K; phần Python không xác thực cryptographic signature thật. Dùng hình thức `CONTENT_IDENTITY_PASS_FIXTURE` thay vì “production has been verified”. Tài liệu forensic có thể chứa registry URLs, access IDs, image digests và CI metadata nhạy cảm; dùng redaction theo chính sách, tuyệt đối không đính kèm raw private keys/token/kubeconfig.

### 45.4. Dọn môi trường

Labs A–I chạy trong Python memory và không tạo image/registry objects; J read-only; K server-side dry-run không tạo Pod; L tabletop. Không dọn bằng cách xóa namespaces, chạy registry garbage collection hoặc `docker system prune`. Nếu học viên mở rộng thành integration lab ở vùng riêng, chỉ sửa/xóa đối tượng thuộc quyền với approval và giữ audit trail.

## 46. Tài liệu tham khảo và cách kiểm chứng theo phiên bản

Các ví dụ trong bài mang tính minh họa, không chứng minh options/format hiện có trong tất cả versions. Hãy tra release docs chính xác của OCI tooling, registry, Kubernetes, CI/CD, GitOps và policy engine mà tổ chức sử dụng trước khi thay đổi production.

### 46.1. OCI và container image digests

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest/index/config/layers, content descriptors.
2. [OCI Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — OCI manifest media types, config/layer references.
3. [OCI Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — multi-platform manifests và platform descriptors.
4. [OCI Image Layout](https://github.com/opencontainers/image-spec/blob/main/image-layout.md) — `oci-layout`, `index.json`, `blobs`.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry API, digests, referrers, content transfer.
6. [OCI Artifacts Guidance](https://github.com/opencontainers/image-spec/blob/main/artifacts-guidance.md) — artifact manifests và attached evidence.
7. [Skopeo](https://github.com/containers/skopeo) — `copy`, `inspect`, multiarch và image transports.
8. [containers/image Transports](https://github.com/containers/image/blob/main/docs/containers-transports.5.md) — `docker://`, OCI archive/layout và transport behavior.
9. [go-containerregistry / crane](https://github.com/google/go-containerregistry) — registry digest/manifest tooling.
10. [ORAS](https://oras.land/) — OCI artifacts/referrers handling.
11. [Docker Image Digest documentation](https://docs.docker.com/dhi/core-concepts/digests/) — digests, pins và distribution concepts, đối chiếu theo Docker release.

### 46.2. Supply chain, scanning, evidence

12. [Sigstore Docs](https://docs.sigstore.dev/) — image signatures, keyless identity và trust materials.
13. [Cosign](https://github.com/sigstore/cosign) — verification và signature subjects theo exact release.
14. [SLSA Framework](https://slsa.dev/) — build integrity, provenance và levels/requirements.
15. [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — builders, subjects và source.
16. [in-toto](https://in-toto.io/) — supply-chain statements và signed attestations.
17. [SPDX](https://spdx.dev/) — Software Bill of Materials tiêu chuẩn.
18. [CycloneDX](https://cyclonedx.org/) — SBOM formats và dependency evidence.
19. [Syft](https://github.com/anchore/syft) — tạo SBOM cho container images.
20. [Grype](https://github.com/anchore/grype) — vulnerability scanning/database considerations.
21. [Trivy](https://github.com/aquasecurity/trivy) — vulnerability/SBOM scans và DB lifecycle.
22. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — release integrity và secure development.

### 46.3. Kubernetes, GitOps, admission và rollback

23. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tag/digest, pull policy, image references.
24. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSet, rolling update, rollback.
25. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — container statuses, Pod readiness.
26. [Kubernetes — Pull from Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — imagePullSecrets/credentials.
27. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — API admission pipeline.
28. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — validation capabilities và limitations.
29. [Kubernetes — Dynamic Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — dry-run, failurePolicy và side effects.
30. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime hardening tiếp tục cần.
31. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits và memory.
32. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDB và availability controls.
33. [Kustomize](https://kustomize.io/) — overlays và image transformations theo tooling version.
34. [Helm Documentation](https://helm.sh/docs/) — templates và environment values (chart-specific).
35. [Argo CD](https://argo-cd.readthedocs.io/) — GitOps reconciliation và drift monitoring.
36. [Flux CD](https://fluxcd.io/flux/) — GitOps deployment và image automation tùy cấu hình.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — admission, RBAC, network/security policies.

### 46.4. Quy tắc trước khi sao chép lệnh vào pipeline

~~~text
Release lock and source OCI digest:
Image copy tool + exact version:
OCI media types/registries and multiarch support:
Source/destination root and child digests:
Signature/attestation storage and referrer support:
Verifier trust roots/identity policy:
SBOM/schema and CVE DB snapshot freshness:
GitOps renderer, chart and admission engine versions:
Kubernetes/CRI/runtime imageID semantics:
Rollback/DB migration and SLO approval:
~~~

Không copy một lệnh production từ tutorial mà chưa chạy trong môi trường staging được cấp quyền. Khi package/OCI spec/API thay theo release, ưu tiên tài liệu chính thức và CI integration tests với exact versions.

## 47. Tổng kết: cùng bytes là nền tảng, cùng niềm tin cần nhiều gate

**Quảng bá cùng một image digest** biến release từ chuỗi “build lại ở mỗi môi trường” thành quá trình **nâng mức tin cậy của một artifact bất biến**. Cùng một root OCI manifest/index digest từ development qua staging đến production giảm drift, giúp liên kết chính xác evidence, dễ điều tra, rollback và kiểm toán. Nhưng chỉ khi kiểm được **raw digest, OCI graph đầy đủ, bằng chứng chữ ký/provenance/SBOM/CVE, môi trường đích, và trạng thái Kubernetes thực tế**.

Mười điều cần nhớ:

1. **Build once:** một approved source commit tạo một OCI artifact digest; mọi bản vá/sửa Dockerfile tạo release/digest mới.
2. **Pin exact root:** GitOps/Pod dùng `repo@sha256:D`, không phụ thuộc tags; phân biệt OCI index/manifest, child platform digest và Docker local image ID.
3. **Verify destination:** sau copy stage/prod phải đọc raw root digest và bảo đảm descriptor graph/blob closure; success của copy job chưa phải PASS.
4. **Giữ đa kiến trúc:** index và per-platform manifests/layers phải hiện diện; kiểm node architectures và signatures/scan subjects tương ứng.
5. **Carry evidence:** signatures, SBOM, provenance, CVE scan, test results và promotion approvals gắn với **cùng exact subject**, có thể cần chuyển OCI referrers riêng.
6. **Security gate có thời gian:** digest giữ nguyên nhưng CVE mới, signer revoked hoặc approval expiry vẫn có thể làm production HOLD.
7. **Separate configuration:** Secrets, ConfigMaps, RBAC, NetworkPolicy, resources và DB có thể khác giữa environments mà image không đổi; đó là trust/configuration boundary riêng.
8. **Control promotion authority:** builder, verifier, approver, registry promoter, GitOps và cluster admission có quyền tách biệt, không tin metadata do client tự gắn.
9. **Rollout và rollback có evidence:** canary/blue-green, observability, SLO và known-good D0; rollback image không tự rollback database.
10. **Không hợp thức hóa drift:** nếu production root digest D2 khác staging D1 thì HOLD, điều tra, khôi phục byte-preserving transfer hoặc chạy release gate cho artifact mới; **không báo same digest PASS**.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cuối của mỗi release không phải **“Chúng ta đã dùng cùng tag ở dev, stage và prod chưa?”** mà là **“Từng môi trường đã thực sự nhận đúng cùng OCI root digest với đầy đủ platform/blob graph, bằng chứng nào ràng buộc chính artifact đó, approval còn hiệu lực không, Pod thực chạy image nào, và rollback được kiểm soát ra sao nếu có sự cố?”**















