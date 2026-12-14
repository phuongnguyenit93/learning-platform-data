# Phân loại tài sản và lập mô hình đe dọa cho từng giai đoạn

Bài thực hành này giúp bạn lập bản đồ tài sản, ranh giới tin cậy và mối đe dọa xuyên suốt một pipeline CI/CD. Trong `DEVSECOPS_PIPELINE_SECURITY`, cần xem pipeline như một chuỗi xử lý có quyền: source code và workflow tạo đầu vào; runner thực thi; dependency và cache bổ sung vật liệu; artifact được kiểm tra, ký và publish; deployment identity đưa artifact vào môi trường đích. Một điểm yếu ở giai đoạn đầu có thể truyền tác động đến production nếu các giai đoạn sau tin kết quả mà không xác minh.

Bạn sẽ thực hiện một tình huống giả lập cho dịch vụ thanh toán, phân loại tài sản theo mức độ nhạy cảm và tác động, vẽ luồng dữ liệu, chia các trust boundary, lập threat model cho từng giai đoạn và chuyển kết quả thành các kiểm soát có thể kiểm tra. Kết quả cần chỉ ra tài sản nào quan trọng, ai có thể tác động, điều gì có thể xảy ra, kiểm soát nào ngăn chặn/phát hiện và bằng chứng nào chứng minh kiểm soát hoạt động.

## 1. Mục tiêu và sản phẩm cần bàn giao

Sau bài thực hành, bạn có thể:

- Liệt kê tài sản kỹ thuật, danh tính, dữ liệu và cấu hình ảnh hưởng đến tính toàn vẹn pipeline.
- Phân loại tài sản theo confidentiality, integrity, availability và mức độ ảnh hưởng đến release.
- Xác định actor, entry point, trust boundary và đường đi của dữ liệu/quyền.
- Lập threat model cho source, workflow, runner, dependency, cache, artifact, signing, registry và deployment.
- Đánh giá rủi ro bằng likelihood, impact và mức độ tin cậy của giả định.
- Chọn biện pháp phòng ngừa, phát hiện, containment và recovery cho từng threat.
- Xác định evidence cần thu thập để kiểm tra hiệu lực của kiểm soát.

Sản phẩm cuối cùng gồm bốn phần: asset inventory, sơ đồ data flow/trust boundary, threat register và kế hoạch kiểm chứng kiểm soát. Mỗi mục phải có owner và trạng thái xác minh. Một danh sách rủi ro không có asset, actor hoặc đường tác động cụ thể chưa đủ để làm threat model.

## 2. Tình huống thực hành

Bạn là thành viên nhóm DevSecOps của công ty giả lập Acme. Nhóm vận hành dịch vụ `payments-api`, một API xử lý giao dịch. Source nằm trong Git repository; CI chạy khi có pull request và khi merge vào protected branch. Workflow build container image, tải dependency, chạy test và scan, tạo SBOM/provenance, ký image, publish vào registry rồi triển khai staging và production.

Kiến trúc giả định:

- Developer tạo pull request; reviewer phê duyệt thay đổi trước khi merge.
- Git platform chạy workflow trên hosted runner cho pull request và runner pool riêng cho release.
- Build lấy package từ registry nội bộ và public registry theo lockfile.
- Cache package/build có thể được dùng để giảm thời gian pipeline.
- Artifact là container image, được tham chiếu bằng digest trong release record.
- Signing service nhận request từ job release đã xác thực.
- Deployment job dùng OIDC để nhận credential ngắn hạn cho staging hoặc production.
- Production environment yêu cầu approval và chỉ nhận release tag được bảo vệ.
- Log CI, IAM audit, registry audit và deployment audit được gửi về hệ thống tập trung.

Trong bài này, hãy giả định chưa có bằng chứng rằng tất cả các kiểm soát trên đã được cấu hình đúng. Bạn phải xác minh thay vì mặc định tin cậy. Các tên tổ chức, repository, service và địa chỉ trong ví dụ đều là dữ liệu giả lập.

## 3. Chuẩn bị phạm vi và giả định

Trước khi phân tích, ghi rõ phạm vi để nhóm không mô hình hóa toàn bộ hạ tầng ngoài mục tiêu.

| Trường | Giá trị thực hành |
|---|---|
| Service | `payments-api` |
| Repository | `acme/payments-api` |
| Artifact | Container image `payments-api` |
| Release target | Staging và production |
| CI entry points | Pull request, merge vào protected branch, release tag |
| Build environment | Hosted runner cho PR; runner release được quản lý riêng |
| Identity | CI workload identity, signer identity, deploy identity |
| Dependency source | Registry nội bộ và public registry được allowlist |
| Security gates | Test, SAST, SCA, image scan, provenance, signature, approval |

Ghi các giả định còn thiếu, ví dụ: runner có ephemeral không; cache có chia sẻ giữa PR và release không; signer có quyền ký mọi repository không; deployment role giới hạn theo namespace hay cluster; registry có immutable digest/tag policy không. Không tự điền câu trả lời nếu chưa có bằng chứng. Gắn mỗi giả định với người xác minh và thời hạn.

## 4. Bước 1 — Lập danh sách tài sản

Asset inventory phải bao gồm cả tài sản hữu hình và tài sản logic. Ngoài source và artifact, identity, workflow policy, runner image, cache key, signing trust root và audit log đều là tài sản cần bảo vệ.

Hãy rà soát tối thiểu các nhóm sau:

| Nhóm | Tài sản ví dụ | Vì sao quan trọng |
|---|---|---|
| Source | Repository, commit, branch, tag, PR, submodule | Quyết định nội dung được build |
| Pipeline definition | Workflow YAML, reusable workflow, action, build/deploy script | Quyết định code nào chạy và quyền nào được dùng |
| Identity | Developer account, CI identity, OIDC trust, signer, deploy role | Cho phép truy cập và thay đổi hệ thống |
| Runner | Runner host/image, agent, workspace, toolchain, network | Nơi thực thi mã và xử lý credential |
| Dependency | Package, base image, compiler, plugin, lockfile | Ảnh hưởng nội dung và hành vi artifact |
| Cache | Package cache, build cache, action cache, workspace cache | Có thể tái sử dụng dữ liệu hoặc bị đầu độc |
| Artifact | Binary/image, archive, SBOM, provenance, test/scan report | Đầu ra được ký, publish và triển khai |
| Registry | Package namespace, image repository, tag, digest, access policy | Lưu trữ và phân phối artifact |
| Deployment | Environment, cluster, namespace, service, manifest, migration | Nơi artifact tạo tác động thực tế |
| Governance | Branch rules, environment approval, policy, exception | Quyết định điều kiện release |
| Evidence | CI log, IAM audit, registry audit, deployment record | Hỗ trợ điều tra và chứng minh kiểm soát |

Với mỗi tài sản, ghi owner, vị trí, định danh, nguồn tin cậy, phụ thuộc, quyền đọc/ghi và hậu quả nếu bị lộ, sửa hoặc làm gián đoạn. Tránh ghi “runner” hoặc “secret” chung chung; hãy chỉ rõ runner pool/identity và secret reference hoặc key ID.

## 5. Bước 2 — Phân loại tài sản

Chọn thang phân loại đơn giản, nhất quán và phù hợp với chính sách tổ chức. Bảng dưới đây là mô hình minh họa để thực hành, không phải phân loại bắt buộc.

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Public | Có thể công khai mà không gây tác động đáng kể | Tài liệu phát hành công khai, package metadata công khai |
| Internal | Chỉ dùng trong tổ chức | Workflow design, inventory service, build metadata không nhạy cảm |
| Confidential | Lộ có thể gây thiệt hại hoặc hỗ trợ tấn công | Source chưa công bố, topology, log nội bộ, SBOM của sản phẩm nhạy cảm |
| Restricted | Lộ hoặc sửa có thể dẫn đến chiếm quyền, giả mạo release hoặc ảnh hưởng production | Private key, token, signing identity, deploy credential, trust policy quản trị |

Đánh giá ba thuộc tính chính:

- **Confidentiality:** hậu quả nếu người không có quyền đọc được tài sản.
- **Integrity:** hậu quả nếu tài sản bị sửa, thay thế hoặc giả mạo.
- **Availability:** hậu quả nếu tài sản không thể sử dụng đúng lúc.

Với pipeline, integrity thường có mức ưu tiên cao: workflow bị sửa, dependency bị thay hoặc artifact bị giả mạo có thể đưa mã độc vào production. Availability vẫn quan trọng vì registry, signer hoặc CI control plane ngừng hoạt động có thể chặn phát hành và khắc phục sự cố. Confidentiality đặc biệt quan trọng với credential, source và dữ liệu log.

### Worksheet: asset inventory

Điền ít nhất mười tài sản đại diện. Có thể thêm dòng tùy kiến trúc.

| Asset ID | Tài sản/định danh | Owner | Class | C | I | A | Quyền đọc/ghi chính | Hậu quả nếu bị compromise |
|---|---|---|---|---|---|---|---|---|
| A-01 | Repository `acme/payments-api` | Source owner | Confidential | Cao | Rất cao | Cao | Developer/reviewer | Source hoặc workflow bị thay |
| A-02 | Release workflow | CI owner | Confidential | Trung bình | Rất cao | Cao | Workflow maintainers | Job chạy mã/quyền ngoài policy |
| A-03 | Production deploy identity | IAM owner | Restricted | Rất cao | Rất cao | Cao | Release job được federate | Thay đổi production resource |
| A-04 | Signing identity | Signing owner | Restricted | Rất cao | Rất cao | Cao | Signing service | Artifact giả mạo được ký |
| A-05 | Release runner image | Runner owner | Confidential | Trung bình | Rất cao | Cao | Platform automation | Build output bị can thiệp |
| A-06 | Package lockfile | Application owner | Internal | Thấp | Cao | Trung bình | Source/build job | Dependency resolution bị thay |
| A-07 | Build cache | CI owner | Internal | Trung bình | Cao | Trung bình | Build jobs | Cache poisoning hoặc rò dữ liệu |
| A-08 | Container image digest | Release owner | Internal | Trung bình | Rất cao | Cao | Registry consumers | Artifact sai được deploy |
| A-09 | Provenance/SBOM | Supply-chain owner | Internal | Thấp | Rất cao | Trung bình | Build/verify/consumer | Không xác minh được nguồn gốc |
| A-10 | IAM/registry audit | Security operations | Confidential | Cao | Rất cao | Cao | Security/auditor | Mất khả năng truy vết |

Thang `C/I/A` có thể dùng `Thấp/Trung bình/Cao/Rất cao`. Nếu một tài sản có nhiều phiên bản hoặc môi trường, tạo dòng riêng. Ví dụ, staging deploy identity và production deploy identity không nên gộp nếu quyền khác nhau.

## 6. Bước 3 — Xác định actor và năng lực

Actor là người, hệ thống hoặc thành phần có thể tương tác với pipeline. Với mỗi actor, xác định nguồn truy cập, quyền hiện có và giới hạn tin cậy.

Các actor trong tình huống:

- Developer nội bộ có quyền tạo PR và đọc source.
- Contributor từ fork hoặc nguồn ngoài tổ chức.
- Reviewer/maintainer có quyền approve và merge.
- CI orchestration service có quyền khởi chạy workflow.
- Job token/OIDC workload identity được phát hành theo claim.
- Runner process và action bên thứ ba thực thi trong job.
- Package registry/mirror cung cấp dependency.
- Signing service ký artifact/attestation.
- Release manager/approver phê duyệt production.
- Deployment controller và cloud/Kubernetes API.
- Attacker có thể chiếm account, đầu độc dependency, sửa action hoặc khai thác runner.

Không chỉ liệt kê actor “attacker”. Mô tả năng lực cụ thể: có thể tạo PR, sửa branch, ghi cache, push package, yêu cầu OIDC token, assume role, gọi signer, thay tag hoặc cập nhật deployment. Nếu actor cần quyền cao hơn để thực hiện threat, ghi rõ đường nâng quyền giả định.

## 7. Bước 4 — Vẽ data flow và trust boundary

Vẽ luồng từ source đến deployment. Đánh dấu nơi dữ liệu đi qua hệ thống khác, nơi identity được cấp và nơi có thể thay đổi trust level.

```mermaid
flowchart LR
    DEV[Developer / Fork PR] -->|Source + review| GIT[Git repository]
    GIT -->|Commit + workflow| CI[CI orchestration]
    CI -->|Job + token claims| RUN[Runner pool]
    RUN -->|Fetch locked packages| DEP[Dependency registry]
    RUN <-->|Read/write cache| CACHE[Cache store]
    RUN -->|Build output| ART[Artifact store]
    ART --> VERIFY[Test / Scan / SBOM / Provenance]
    VERIFY --> SIGN[Signing service]
    SIGN --> REG[Release registry]
    REG -->|Digest + approval| DEPLOY[Deployment control plane]
    DEPLOY --> STAGE[Staging]
    DEPLOY --> PROD[Production]
    CI --> LOG[Central audit / evidence]
    RUN --> LOG
    REG --> LOG
    DEPLOY --> LOG
```

Đánh dấu trust boundary ở ít nhất các điểm sau:

1. Bên ngoài tổ chức/fork vào repository.
2. Source/review vào CI orchestration.
3. CI control plane cấp token cho job.
4. Job không tin cậy vào runner có quyền hoặc cache dùng chung.
5. Runner tải dependency từ registry/mirror.
6. Build output chuyển sang artifact store.
7. Artifact và evidence đi vào signing service.
8. Release registry chuyển artifact sang deployment control plane.
9. Staging tách khỏi production.

Với mỗi boundary, ghi dữ liệu đi qua, principal gửi/nhận, cơ chế xác thực, policy kiểm tra, quyền được cấp và log có thể chứng minh giao dịch. Nếu một boundary không có xác thực hoặc audit rõ, đánh dấu là khoảng trống.

## 8. Bước 5 — Lập threat model theo từng giai đoạn

Sử dụng STRIDE như một checklist để không bỏ sót nhóm đe dọa. Có thể bổ sung threat về supply chain, insider, availability và misconfiguration. Không cần ép mọi threat vào đủ sáu loại STRIDE; hãy chọn loại phù hợp với tài sản và đường tấn công.

| STRIDE | Câu hỏi trong pipeline | Ví dụ |
|---|---|---|
| Spoofing | Có thể giả mạo actor, runner, signer hoặc source không? | Workflow ngoài repository được tin cậy giả làm release job |
| Tampering | Có thể sửa source, workflow, cache, artifact hoặc policy không? | Cache PR được release job restore |
| Repudiation | Có thể phủ nhận hành động do thiếu audit không? | Không lưu actor/session cho thao tác publish |
| Information disclosure | Có thể đọc secret, source hoặc log nhạy cảm không? | PR job in token hoặc đọc production secret |
| Denial of service | Có thể làm CI, registry, signer hoặc deploy không khả dụng không? | Job flood làm cạn runner pool |
| Elevation of privilege | Có thể chuyển từ quyền thấp sang quyền release/production không? | `pull_request_target` chạy mã PR với token ghi |

Mỗi threat phải có: asset bị tác động, actor/entry point, điều kiện cần, đường tấn công, hậu quả, kiểm soát hiện có, khoảng trống và evidence xác minh. Không ghi “có thể bị hack” mà không mô tả cách tác động cụ thể.

## 9. Threat model giai đoạn source và review

Tài sản chính: repository, commit, branch/tag, PR metadata, CODEOWNERS và review record.

Threat cần xem xét:

- Account maintainer bị chiếm và attacker merge thay đổi workflow hoặc build script.
- Branch/tag protection bị tắt hoặc bypass bằng quyền quản trị.
- PR từ fork kích hoạt workflow có quyền truy cập secret.
- Commit được đưa vào release mà không có review bắt buộc.
- Tag release bị di chuyển sau approval.
- Submodule hoặc source archive tải từ nguồn không được kiểm soát.

Kiểm soát gợi ý:

- Protected branch/tag, required review và CODEOWNERS cho workflow/build/deploy files.
- Tách quyền quản trị repository khỏi quyền merge thông thường.
- Không cấp secret hoặc production identity cho workflow chạy mã PR không tin cậy.
- Ghi commit SHA và resolved ref vào build record.
- Audit branch/tag ruleset, force push và permission change.
- Pin submodule và xác minh nguồn source bổ sung.

Kiểm chứng: tạo PR thử nghiệm thay đổi workflow trong môi trường sandbox; xác nhận required review được yêu cầu, job PR không nhận production secret và tag protected không thể bị di chuyển bởi developer thông thường.

## 10. Threat model giai đoạn workflow và orchestration

Tài sản chính: workflow YAML, trigger, reusable workflow, action, permission, environment và job dependency graph.

Threat cần xem xét:

- Trigger không an toàn như `pull_request_target` hoặc `workflow_run` làm mã không tin cậy chạy trong context đặc quyền.
- Event input được nội suy trực tiếp vào shell, dẫn đến command injection.
- `permissions: write-all` hoặc quyền ghi rộng tạo khả năng sửa source/package.
- Action bên thứ ba được gọi bằng tag di động và thay đổi code ngoài review.
- Job release không phụ thuộc security gate bắt buộc hoặc có đường skip.
- Reusable workflow nhận secret/quyền rộng hơn nhu cầu.
- Concurrency hoặc rerun cho phép artifact cũ/khác được promote.

Kiểm soát gợi ý:

- Khai báo permission tối thiểu ở workflow/job.
- Tách workflow PR, build, sign, publish và deploy theo trust level.
- Pin action/reusable workflow bằng full commit SHA.
- Dùng environment protection và required reviewers cho production.
- Tránh ghép input không tin cậy vào command; dùng environment variable và validate.
- Dùng `needs` để bảo đảm release phụ thuộc test/scan/provenance gate.
- Quét workflow bằng lint và policy-as-code.

Kiểm chứng: chạy static analysis trên workflow; thử một run với gate thất bại và xác nhận publish/deploy không chạy; kiểm tra resolved action SHA và quyền thực tế của từng job.

## 11. Threat model giai đoạn identity và secret

Tài sản chính: CI job token, OIDC trust, cloud role, registry credential, signing identity, secret manager và Kubernetes service account.

Threat cần xem xét:

- OIDC trust policy chỉ kiểm tra organization, không ràng buộc repository/workflow/ref/environment.
- Token dài hạn bị lộ trong log, cache, workspace hoặc process.
- Job PR có thể yêu cầu role production.
- Signing job và deploy job dùng chung identity.
- Deploy role có quyền IAM/RBAC quản trị hoặc resource wildcard.
- Secret manager cho phép job đọc secret của service/environment khác.

Kiểm soát gợi ý:

- Dùng workload identity/OIDC với issuer, audience, subject và workflow claims được giới hạn.
- Dùng credential tạm, session duration ngắn và revoke theo quy trình.
- Tách role staging, production, signing, publish và build.
- Giới hạn resource/action và không cấp quyền tự nâng quyền.
- Không truyền secret vào job không cần; masking log không thay thế việc giảm secret scope.
- Audit issuance, exchange, assume-role, secret access và API action.

Kiểm chứng: thử assume role từ ref/repository không được phép và xác nhận bị từ chối; kiểm tra job build không thể đọc production secret; xác minh deploy role không thể sửa IAM hoặc tài nguyên ngoài service.

## 12. Threat model giai đoạn runner

Tài sản chính: runner host/image, agent, workspace, process, filesystem, network, metadata service và ephemeral credential.

Threat cần xem xét:

- Runner persistent giữ lại file, process hoặc credential từ job trước.
- PR job chạy trên runner có quyền production hoặc network nội bộ.
- Runner image/toolchain bị thay đổi hoặc chứa package độc hại.
- Job truy cập Docker socket, host path hoặc metadata endpoint ngoài nhu cầu.
- Runner registration token bị lộ, cho phép đăng ký runner trái phép.
- Job độc hại làm cạn CPU, disk, memory hoặc runner capacity.

Kiểm soát gợi ý:

- Dùng ephemeral runner cho job có mức tin cậy khác nhau.
- Tách runner group theo PR, build, release và deploy.
- Tạo image từ pipeline được quản lý, pin digest và scan baseline.
- Chạy user không đặc quyền, giới hạn filesystem và network egress.
- Drain/revoke runner khi nghi compromise; tái tạo thay vì chỉ xóa workspace.
- Giám sát registration, job assignment, process và cleanup.

Kiểm chứng: chạy job thử để xác nhận workspace được làm sạch; xác nhận PR không thể chọn runner production; thử truy cập endpoint không được phép từ runner sandbox và kiểm tra bị chặn/log.

## 13. Threat model giai đoạn dependency và cache

Tài sản chính: lockfile, package registry, mirror, base image, build tool, plugin và cache.

Threat cần xem xét:

- Dependency confusion hoặc package namespace bị chiếm.
- Package/version bị overwrite hoặc source registry thay đổi.
- Install script thực thi mã trong build job.
- Lockfile không pin integrity hoặc package manager tự cập nhật dependency.
- Cache poisoning từ PR hoặc branch không tin cậy.
- Restore key quá rộng khiến release job dùng cache từ nguồn khác.
- Base image/toolchain `latest` thay đổi mà không có review.

Kiểm soát gợi ý:

- Frozen lockfile, checksum/integrity verification và registry allowlist.
- Pin base image/toolchain bằng digest/version.
- Tách cache theo repository và trust level; key bao gồm lockfile/toolchain/config digest.
- Không cho PR ghi cache mà release job tin cậy đọc.
- Quét SCA/SBOM và theo dõi registry audit.
- Hạn chế network egress và quyền của install/build scripts.

Kiểm chứng: tạo fixture package/cache trong môi trường test; xác nhận cache key khác khi lockfile thay đổi; thử đọc cache từ trust level không được phép và xác nhận không restore.

## 14. Threat model giai đoạn build và artifact

Tài sản chính: build invocation, materials, output directory, artifact store, digest và build record.

Threat cần xem xét:

- Build script thay đổi output sau khi test hoặc sau khi tính digest.
- Artifact được ghi đè dưới cùng tên/tag.
- Artifact được tạo từ commit khác với commit đã review.
- Build output chứa file ngoài danh sách dự kiến hoặc secret.
- Artifact được upload từ run không tin cậy nhưng job release tải lại theo tên.
- Build không tái lập và không có provenance để giải thích khác biệt.

Kiểm soát gợi ý:

- Tính digest sau bước đóng gói cuối cùng.
- Lưu artifact bất biến hoặc theo digest; không promote bằng tag di động.
- Ràng buộc producer run/job, commit, workflow và builder identity.
- Tạo provenance và SBOM từ artifact thực tế.
- Tách quyền build khỏi publish/deploy.
- Kiểm tra file manifest và loại bỏ secret khỏi artifact.

Kiểm chứng: thay artifact sau khi test trong sandbox và xác nhận digest mismatch làm gate fail; thử tải artifact từ run khác và xác nhận producer/run ID không khớp.

## 15. Threat model giai đoạn scan, signing và provenance

Tài sản chính: test/scan report, scanner configuration/database, SBOM, provenance, signing key/identity và verification policy.

Threat cần xem xét:

- Scanner lỗi nhưng pipeline vẫn pass do `continue-on-error` hoặc `|| true`.
- Report thuộc digest/source khác nhưng được dùng làm bằng chứng.
- Vulnerability database quá cũ hoặc rule set bị thay.
- Signer identity bị lạm dụng để ký artifact không qua gate.
- Attestation có chữ ký hợp lệ nhưng subject/builder/source claim sai.
- Signing key hoặc certificate bị lộ và chữ ký cũ không được đánh giá lại.

Kiểm soát gợi ý:

- Gate fail-closed khi thiếu report, scanner error hoặc evidence mismatch.
- Ràng buộc evidence với digest/source snapshot, tool version và timestamp.
- Xác minh signer, issuer, subject, builder và provenance claims.
- Tách signing service khỏi runner build; cấp identity ngắn hạn.
- Giữ lịch sử key/certificate và có quy trình revoke/denylist.
- Lưu evidence bất biến và audit mọi signing request.

Kiểm chứng: dùng artifact digest sai, report stale và signer không nằm trong allowlist; xác nhận verify/promotion bị từ chối và decision log ghi nguyên nhân.

## 16. Threat model giai đoạn registry và deployment

Tài sản chính: registry namespace, package/image digest, tag, deploy identity, environment approval, deployment manifest và runtime resource.

Threat cần xem xét:

- Tag bị di chuyển sau approval, khiến deploy lấy nội dung khác.
- Token ghi registry bị lạm dụng để thay package/image.
- Deployment role có quyền trên nhiều service/namespace/account.
- Production job nhận OIDC token từ branch/event không được phép.
- Approval staging bị dùng như approval production.
- Deployment controller chạy tiếp sau khi CI job bị cancel.
- Runtime manifest cho phép image không pin digest hoặc service account quá quyền.

Kiểm soát gợi ý:

- Deploy bằng digest đã verify, không resolve tag di động sau approval.
- Registry immutability, access control và audit push/retag/delete.
- Role riêng theo environment/service/resource; session ngắn hạn.
- Protected release tag và production environment approval.
- Admission policy giới hạn registry, digest, service account và security context.
- Kiểm tra runtime digest, rollout state và deployment audit sau khi áp dụng.

Kiểm chứng: đổi tag trong môi trường test sau approval và xác nhận deploy vẫn yêu cầu digest đã duyệt; thử role staging truy cập production và xác nhận bị từ chối.

## 17. Bước 6 — Chấm điểm và ưu tiên rủi ro

Chấm điểm để xác định việc nào cần xử lý trước, không phải để tạo cảm giác chính xác tuyệt đối. Dùng thang likelihood và impact từ 1 đến 5; ghi rõ giả định và evidence.

| Điểm | Likelihood | Impact |
|---|---|---|
| 1 | Hiếm, cần nhiều điều kiện khó xảy ra | Ảnh hưởng nhỏ, dễ phục hồi |
| 2 | Không thường xuyên, có kiểm soát hạn chế | Ảnh hưởng cục bộ, không có quyền nhạy cảm |
| 3 | Có thể xảy ra trong điều kiện thực tế | Ảnh hưởng service hoặc release đáng kể |
| 4 | Dễ xảy ra nếu thiếu kiểm soát | Ảnh hưởng production, credential hoặc nhiều consumer |
| 5 | Đã có dấu hiệu hoặc đường khai thác rõ | Có thể giả mạo release, chiếm quyền production hoặc ảnh hưởng diện rộng |

Risk score minh họa = `Likelihood × Impact`. Có thể phân nhóm: 1–4 thấp, 5–9 trung bình, 10–16 cao, 17–25 nghiêm trọng. Tổ chức có thể dùng phương pháp khác; không thay thế đánh giá chuyên môn hoặc policy severity.

### Ví dụ threat register

| ID | Giai đoạn | Threat | L | I | Score | Kiểm soát ưu tiên |
|---|---|---|---:|---:|---:|---|
| T-01 | Source | PR không tin cậy làm thay workflow release | 3 | 5 | 15 | CODEOWNERS, protected branch, tách PR workflow |
| T-02 | Workflow | Action tag di động bị thay code | 3 | 4 | 12 | Pin full SHA, review và allowlist action |
| T-03 | Identity | OIDC trust cho phép branch không bảo vệ assume production role | 3 | 5 | 15 | Ràng buộc issuer/audience/subject/ref/environment |
| T-04 | Runner | Runner persistent giữ credential từ job trước | 3 | 5 | 15 | Ephemeral runner, cleanup, pool isolation |
| T-05 | Dependency/cache | PR đầu độc cache mà release job restore | 4 | 4 | 16 | Cache namespace theo trust level, key theo digest |
| T-06 | Artifact | Artifact bị thay nhưng cùng tag/name | 3 | 5 | 15 | Digest binding, immutable registry, verify trước deploy |
| T-07 | Signing | Signer ký artifact không qua gate | 2 | 5 | 10 | Signing policy, evidence verification, signer isolation |
| T-08 | Deployment | Deploy role staging có quyền production | 2 | 5 | 10 | Role tách environment và resource scope |

Điểm số chỉ là ví dụ. Nếu một threat đã được quan sát trong incident, likelihood cần được đánh giá lại. Nếu impact có thể ảnh hưởng dữ liệu thanh toán hoặc toàn bộ release chain, không giảm điểm chỉ vì hiện chưa có bằng chứng khai thác.

## 18. Bước 7 — Chuyển threat thành control và evidence

Một threat model hữu ích phải dẫn đến hành động có thể xác minh. Với mỗi threat, ghi control owner, cách triển khai, phép thử và evidence cần giữ.

| Threat | Control phòng ngừa | Control phát hiện | Evidence kiểm chứng |
|---|---|---|---|
| PR workflow truy cập production secret | Tách workflow/identity, không cấp secret cho PR | Audit secret access và OIDC exchange | Run event, job permissions, IAM audit |
| Action bị thay | Pin SHA, allowlist và review update | Dependency scanner/allowlist check | Resolved action SHA, review record |
| Runner bị persistence | Ephemeral runner, image sạch, cleanup | Host telemetry và drift detection | Runner lifecycle, image digest, cleanup result |
| Cache poisoning | Namespace/key theo trust boundary | Cache writer/reader audit | Cache key, writer run, integrity metadata |
| Artifact bị thay | Digest immutable, producer binding | Verify digest trước promote/deploy | Build record, registry manifest, deploy digest |
| Signer bị lạm dụng | Isolated signer, policy-gated identity | Signing audit và anomaly alert | Sign request, signer ID, attestation verify |
| Deploy quá quyền | IAM/RBAC resource scope | Cloud/Kubernetes audit | Policy snapshot, denied request, API audit |

Control cần có owner và trạng thái: planned, implemented, verified hoặc exception. `Implemented` chỉ có nghĩa đã cấu hình; `Verified` cần có phép thử và evidence cho thấy hành vi đúng. Ngoại lệ phải có lý do, người phê duyệt, phạm vi, thời hạn và biện pháp bù trừ.

## 19. Bước 8 — Thực hành kiểm tra một số trust boundary

Thực hiện trong repository, runner và cloud sandbox được phép. Không dùng production credential hoặc cố tình đưa payload độc hại vào hệ thống thật.

**Bài thử A: PR và workflow permission**

1. Tạo một repository sandbox hoặc branch thử nghiệm.
2. Tạo PR từ fork/test branch thay đổi một workflow file.
3. Kiểm tra job event, token permissions, environment và secret availability.
4. Xác nhận workflow không thể nhận production identity hoặc secret.
5. Kiểm tra branch protection/CODEOWNERS có yêu cầu review cho workflow.
6. Lưu run ID, workflow revision và permission snapshot.

**Bài thử B: OIDC trust**

1. Dùng identity test có quyền rất hẹp.
2. Thử exchange token từ repository/ref/environment được phép.
3. Thử từ ref hoặc repository không được phép.
4. Xác nhận provider từ chối claim không khớp.
5. Kiểm tra audit có issuer, audience, subject, principal và thời điểm.

**Bài thử C: Cache isolation**

1. Tạo cache entry giả trong trust level PR.
2. Chạy release job thử nghiệm với cache namespace riêng.
3. Xác nhận release job không restore entry PR.
4. Thay lockfile/toolchain digest và xác nhận cache key thay đổi.
5. Ghi cache writer/reader run ID và kết quả.

**Bài thử D: Artifact digest binding**

1. Build artifact mẫu và tính digest.
2. Tạo test evidence gắn với digest đó.
3. Thay nội dung artifact trong sandbox và tính digest mới.
4. Chạy verify gate với evidence cũ.
5. Xác nhận gate từ chối do subject digest không khớp.

**Bài thử E: Deployment scope**

1. Dùng staging deploy role trong sandbox.
2. Thử đọc hoặc cập nhật resource staging được phép.
3. Thử truy cập resource production hoặc IAM administration.
4. Xác nhận thao tác ngoài scope bị từ chối và audit được ghi.

Không thực hiện các phép thử trên hệ thống thật nếu chưa có phê duyệt và phạm vi rõ. Mọi credential thử nghiệm phải là credential giả hoặc tạm thời, không có quyền production.

## 20. Mẫu threat register để hoàn thiện

Sử dụng bảng dưới đây để ghi kết quả của nhóm. Mỗi threat cần tham chiếu asset ID và trust boundary.

| Threat ID | Stage/Boundary | Asset ID | Actor/Entry point | Threat scenario | Existing control | Gap | L | I | Owner | Verification evidence | Status |
|---|---|---|---|---|---|---|---:|---:|---|---|---|
| T-09 | Runner/cache | A-05/A-07 | PR job | Cache PR được release job restore | Cache key theo branch | Trust scope dùng chung | 4 | 4 | CI owner | Writer/reader audit, sandbox test | Open |
| T-10 | Sign/deploy | A-03/A-04 | Release workflow | Job deploy có thể gọi signer và deploy role | OIDC | Role scope chưa rõ | 3 | 5 | IAM owner | Trust policy, signer audit, denied test | Open |

Khi thêm threat, không để trống actor, asset hoặc owner. Nếu chưa xác định, ghi `unknown` và tạo action để tìm hiểu. Đánh dấu status `open`, `mitigating`, `verified`, `accepted` hoặc `closed` theo quy trình tổ chức.

## 21. Mẫu asset inventory có thể lưu thành YAML

```yaml
service: payments-api
inventory_version: 1
assets:
  - id: A-01
    name: source-repository
    identifier: acme/payments-api
    owner: source-platform
    classification: confidential
    confidentiality: high
    integrity: very_high
    availability: high
    trust_boundary: source-to-ci
    critical_dependencies:
      - branch-protection
      - workflow-review
  - id: A-02
    name: production-deploy-identity
    identifier: payments-api-production-role
    owner: iam-security
    classification: restricted
    confidentiality: very_high
    integrity: very_high
    availability: high
    trust_boundary: ci-to-production
    critical_dependencies:
      - oidc-trust-policy
      - environment-approval
      - release-provenance
```

Đây là schema minh họa. Hãy thay giá trị bằng định danh thật trong môi trường được phép và xác nhận owner. Không đưa secret value, private key hoặc token vào inventory; chỉ lưu ID/reference. Nếu tổ chức có CMDB hoặc asset catalog, liên kết record thay vì tạo nguồn dữ liệu trùng lặp.

## 22. Mẫu trust-boundary review

Với mỗi boundary, trả lời các câu hỏi sau:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Ai gửi dữ liệu/quyền qua boundary? | Principal, service, workflow hoặc actor |
| Dữ liệu nào đi qua? | Source, input, package, artifact, token claim, report |
| Cơ chế xác thực là gì? | OIDC, signature, mTLS, access token, repository policy |
| Authorization kiểm tra gì? | Repository, ref, environment, action, resource scope |
| Có biến đổi dữ liệu không? | Build, repackage, scan, sign, promote, deploy |
| Kiểm soát integrity là gì? | Digest, checksum, signature, immutable storage |
| Log nào chứng minh giao dịch? | CI audit, IAM audit, registry/deployment event |
| Nếu kiểm soát thất bại thì sao? | Fail closed, quarantine, alert, manual review |
| Ai chịu trách nhiệm? | Owner và escalation contact |

Boundary chỉ được coi là đã review khi câu trả lời có bằng chứng hoặc có action xử lý gap. Một sơ đồ đẹp nhưng không xác định principal, policy và audit chưa đủ để chứng minh trust boundary.

## 23. Tiêu chí đánh giá kết quả thực hành

Dùng rubric sau để tự đánh giá hoặc review chéo.

| Tiêu chí | Đạt | Cần bổ sung |
|---|---|---|
| Asset inventory | Có source, workflow, identity, runner, dependency/cache, artifact, signer, registry, deployment và evidence | Thiếu tài sản có quyền hoặc ảnh hưởng release |
| Classification | Có C/I/A, owner và hậu quả | Chỉ gắn nhãn mà không giải thích tác động |
| Data flow | Luồng source-to-deploy và trust boundary rõ | Không có principal/dữ liệu/quyền tại boundary |
| Stage threats | Mỗi giai đoạn có actor, scenario và asset cụ thể | Chỉ liệt kê tên tấn công chung chung |
| Risk ranking | Có likelihood/impact, lý do và owner | Điểm số không có giả định hoặc không có ưu tiên |
| Controls | Có phòng ngừa, phát hiện và containment/recovery | Control không gắn threat hoặc không có owner |
| Verification | Có phép thử và evidence mong đợi | Chỉ ghi “đã cấu hình” hoặc “đã kiểm tra” |
| Governance | Có exception, review date và trạng thái | Rủi ro mở không có người chịu trách nhiệm |

Một threat quan trọng không nên được đóng chỉ vì control đã được cấu hình. Cần kiểm tra hành vi thực tế bằng test an toàn, log/audit hoặc policy evaluation. Nếu không thể kiểm thử trực tiếp, ghi lý do, evidence thay thế và mức tin cậy.

## 24. Các câu hỏi review cuối bài

1. Tài sản nào có thể làm thay đổi artifact hoặc quyết định release nếu bị sửa?
2. Boundary nào cho phép mã không tin cậy tiến gần credential hoặc runner có đặc quyền?
3. Có cache, registry hoặc reusable workflow nào được chia sẻ qua trust level không?
4. Artifact được xác định bằng digest ở mọi bước hay còn dùng tag/name?
5. Có thể chứng minh provenance, scan report và approval cùng mô tả một digest không?
6. Identity nào có quyền rộng hơn nhiệm vụ và có đường nâng quyền gián tiếp?
7. Nếu runner bị compromise, log và evidence nào giúp xác định job khác đã bị ảnh hưởng?
8. Threat nào có impact cao nhất và control nào cần triển khai trước?
9. Bằng chứng nào chứng minh control đã hoạt động, và ai giữ bằng chứng đó?
10. Rủi ro nào được chấp nhận tạm thời, ai phê duyệt và khi nào phải review lại?

## 25. Checklist bàn giao bài thực hành

- [ ] Asset inventory có định danh, owner, classification, C/I/A, quyền và hậu quả.
- [ ] Actor list mô tả năng lực và entry point thực tế.
- [ ] Data-flow map thể hiện source-to-deploy, identity flow và trust boundary.
- [ ] Threat model bao phủ source, workflow, identity, runner, dependency, cache, build, artifact, signing, registry và deployment.
- [ ] Mỗi threat liên kết asset, actor, điều kiện, đường tác động và hậu quả.
- [ ] Risk ranking có likelihood/impact, giả định và lý do ưu tiên.
- [ ] Mỗi control có owner, trạng thái và evidence kiểm chứng.
- [ ] Các phép thử được thực hiện trong sandbox, không dùng production credential.
- [ ] Gap/unknown có owner và deadline.
- [ ] Exception có approver, phạm vi, thời hạn và biện pháp bù trừ.
- [ ] Tài liệu không chứa secret value, token hoặc private key.
- [ ] Kết quả được lưu trong hệ thống quản lý tài sản/rủi ro phù hợp và có ngày review.

## 26. Kết luận thực hành

Một threat model pipeline có giá trị khi nối được tài sản với actor, trust boundary, đường tấn công và kiểm soát có thể kiểm tra. Bắt đầu bằng inventory đầy đủ, phân loại theo confidentiality/integrity/availability, sau đó vẽ data flow từ source đến deployment. Phân tích từng giai đoạn để tìm khả năng giả mạo, sửa đổi, lộ dữ liệu, gián đoạn và nâng quyền; ưu tiên các đường có thể biến thay đổi không tin cậy thành artifact được ký hoặc triển khai production.

Kết quả cuối cùng không chỉ là danh sách threat. Nó phải là kế hoạch có owner và evidence: quyền nào cần thu hẹp, boundary nào cần xác minh, cache/artifact nào cần cô lập, gate nào cần fail-closed và phép thử nào chứng minh kiểm soát hoạt động. Khi threat register được review định kỳ cùng thay đổi workflow, runner, dependency, identity và deployment architecture, mô hình đe dọa trở thành một phần của vận hành DevSecOps thay vì tài liệu chỉ tạo một lần.
