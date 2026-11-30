# Xác định mức tin cậy của nguồn artifact và tài khoản xuất bản

> **Chương:** Chuỗi cung ứng  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Đánh giá nguồn artifact, danh tính publisher và đường đi của artifact trong Sonatype Nexus Repository; thiết kế trust policy cho hosted/proxy/group, CI/CD, chữ ký, provenance, digest, quyền, phê duyệt và ứng phó sự cố.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt độ tin cậy của nguồn artifact, danh tính publisher và tính toàn vẹn của bytes.
2. Xác định nguồn trực tiếp và nguồn gián tiếp qua hosted, proxy, group.
3. Đánh giá publisher dựa trên danh tính, quyền, pipeline, source revision và bằng chứng build.
4. Xác minh artifact bằng digest, chữ ký, provenance và SBOM theo policy.
5. Thiết kế trust boundary giữa upstream, CI candidate, hosted release và consumer.
6. Giới hạn tài khoản xuất bản bằng role, token, repository scope và phê duyệt.
7. Tránh dependency confusion, namespace collision, tag overwrite và artifact substitution.
8. Ghi lại quyết định tin cậy và phản ứng khi publisher, token, upstream hoặc artifact bị nghi xâm phạm.

**Nguyên tắc:** một artifact chỉ đáng tin khi nguồn, publisher, quy trình tạo và nội dung đều có bằng chứng phù hợp. Repository lưu trữ thành công chỉ chứng minh Nexus đã nhận bytes; nó không tự chứng minh bytes an toàn hoặc do đúng tổ chức tạo ra.

## 2. Ba câu hỏi khi đánh giá artifact

Khi nhận package, image, chart hoặc file từ Nexus, trả lời ba câu hỏi độc lập:

| Câu hỏi | Điều cần xác minh | Bằng chứng điển hình |
|---|---|---|
| Artifact đến từ đâu? | Repository, upstream, namespace, path và lịch sử phân phối | Repository configuration, proxy remote URL, component path, audit/log |
| Ai đã xuất bản? | User/service account, pipeline, identity và quyền lúc upload | Publisher identity, token owner, CI run, approval, audit event |
| Nội dung có đúng và nguyên vẹn? | Bytes, version, source revision và quy trình build | Digest/checksum, signature, provenance, SBOM, test/scan result |

Không dùng một bằng chứng thay cho tất cả. TLS bảo vệ kênh truyền tới endpoint; nó không chứng minh người upload được phép phát hành package. Digest nhận diện bytes; nó không chứng minh ai tạo bytes. Chữ ký chứng minh một identity ký nội dung theo key đã xác minh; nó không tự chứng minh code hoặc build process an toàn.

```mermaid
flowchart TD
  A["Artifact được yêu cầu"] --> B["Nguồn và repository"]
  B --> C["Publisher identity"]
  C --> D["Build provenance"]
  D --> E["Digest và signature"]
  E --> F["SBOM, scan và policy"]
  F --> G{"Đủ bằng chứng và đạt policy?"}
  G -->|Có| H["Approve và promote"]
  G -->|Không| I["Quarantine / reject / investigate"]
  H --> J["Consumer deploy đúng digest"]
```

## 3. Lập bản đồ nguồn artifact trong Nexus

Nexus có thể lưu artifact do tổ chức publish và proxy nội dung từ upstream. Group tạo một endpoint đọc hợp nhất nhiều member. Điều này tiện cho client, nhưng consumer cần biết nội dung thực tế đến từ đâu.

### 3.1. Hosted repository

Hosted là nơi tổ chức publish artifact:
- Maven/npm package nội bộ.
- Docker/OCI image do CI build.
- Helm chart do platform team phát hành.
- Raw binary, tài liệu, checksum và release bundle.

Hosted thể hiện nơi bytes được lưu, nhưng không tự xác thực source commit hoặc publisher có quyền hợp lệ. Với hosted release, liên kết upload event với service account, pipeline run, approval và digest.

### 3.2. Proxy repository

Proxy fetch artifact từ remote repository và cache lại:
- Remote URL xác định upstream được tin cậy.
- Credential upstream quyết định Nexus có thể truy cập nguồn riêng hay không.
- Cache age và negative cache ảnh hưởng thời điểm kiểm tra lại.
- Upstream có thể thay đổi nội dung dưới cùng tên/version nếu không có policy bất biến.

Proxy không tự biến upstream thành nguồn đáng tin chỉ vì đã cache thành công. Đánh giá upstream owner, TLS, namespace, signing/provenance, release process và cách xử lý khi nguồn bị xâm phạm.

### 3.3. Group repository

Group cho consumer một URL đọc nhiều hosted/proxy member. Khi cùng tên/path/version tồn tại ở nhiều member, thứ tự và quy tắc của format có thể ảnh hưởng kết quả. Consumer chỉ nhìn group URL có thể không nhận ra artifact đến từ hosted nội bộ hay proxy upstream.

Do đó:
- Ghi lại group member order.
- Dùng namespace riêng cho nội bộ và vendor.
- Không để private package name trùng public namespace chưa được kiểm soát.
- Xác minh component/repository nguồn khi điều tra.
- Chỉ thêm member vào group production sau review.

### 3.4. Bản đồ nguồn và mức tin cậy

| Nguồn | Rủi ro chính | Bằng chứng cần có |
|---|---|---|
| Hosted release do CI nội bộ publish | CI hoặc credential bị chiếm | Pipeline identity, approval, provenance, signature |
| Hosted do người dùng upload thủ công | Sai người, thiếu review, không tái lập | Owner, ticket/change, checksum, approval |
| Proxy public upstream | Package bị chiếm, namespace giả, upstream thay đổi | Remote URL, publisher identity upstream, signature/digest |
| Proxy private vendor | Credential/tenant/endpoint sai | Vendor account, TLS, token scope, contract/source |
| Group | Member collision hoặc nguồn ngoài dự kiến | Member order, component origin, policy |
| Raw file chia sẻ thủ công | Không có package metadata và lineage | Manifest, hash, signature, uploader và path policy |

Mức tin cậy phụ thuộc bằng chứng và mục đích sử dụng. Artifact đủ tin cậy cho môi trường thử nghiệm chưa chắc đủ điều kiện vào production.

## 4. Xác minh danh tính publisher

### 4.1. User cá nhân và service account

Tách danh tính theo mục đích:
- **Con người:** review, phê duyệt hoặc upload có kiểm soát.
- **CI publisher:** pipeline publish vào hosted repository cụ thể.
- **CI consumer:** pipeline chỉ resolve/pull artifact.
- **Proxy credential:** Nexus dùng để truy cập upstream riêng.
- **Repository administrator:** cấu hình repository, quyền và member.
- **Security administrator:** quản lý user, realm, role và token.

Không dùng chung tài khoản admin cho build jobs. Không dùng token có cả read, add, edit, delete nếu pipeline chỉ cần add. Danh tính riêng giúp truy ngược upload event và thu hồi đúng credential.

### 4.2. Cần xác minh gì về tài khoản?

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Owner | Ai chịu trách nhiệm cho user/service account? |
| Purpose | Account phục vụ pipeline hoặc thao tác nào? |
| Repository scope | Được ghi vào hosted nào? |
| Privileges | Có browse/read/add/edit/delete/admin nào? |
| Credential | Password/token/realm nào được dùng? |
| Lifetime | Token có hạn, rotation và revoke process không? |
| Source network | Pipeline chạy ở runner/identity nào? |
| Audit | Có log liên kết principal với upload không? |

Username có tên giống pipeline không phải bằng chứng đủ. Xác minh account record, owner, role assignment, token lifecycle và job identity.

### 4.3. Tách reader và publisher

| Account | Quyền nên có | Quyền thường không cần |
|---|---|---|
| build-resolver | Read trên group cần resolve | Add/delete/admin |
| image-publisher | Add trên docker-hosted; read nếu inspect | Delete/admin |
| maven-publisher | Add trên maven-releases | Delete toàn repository |
| docs-publisher | Add trên raw-docs | Quản trị repository |
| repository-admin | Quản lý repository theo change | Dùng làm CI credential |

Đặt quyền theo repository cụ thể. Định kỳ rà soát role/group membership và kiểm tra quyền hiệu lực có rộng hơn nhu cầu không.

## 5. Trust boundary giữa các giai đoạn phát hành

Không đưa artifact từ nguồn mới vào production chỉ bằng một lần upload. Chia luồng thành các giai đoạn với policy riêng:

```mermaid
flowchart LR
  U["Upstream / source"] --> P["Proxy hoặc source checkout"]
  P --> C["CI build candidate"]
  C --> T["Candidate hosted"]
  T --> V["Verify: tests, scan, SBOM, provenance"]
  V --> A{"Approval"}
  A -->|Reject| Q["Quarantine / reject"]
  A -->|Approve| R["Release hosted"]
  R --> G["Consumer group"]
  G --> D["Deploy by digest/version"]
```

### 5.1. Candidate repository

Candidate chứa artifact mới build nhưng chưa được phát hành:
- Chỉ CI publisher tương ứng có add.
- QA/security/release approver có quyền đọc cần thiết.
- Consumer production không resolve candidate.
- Artifact gắn build ID và source revision.
- Không tái sử dụng tag/path nếu policy không cho phép.

### 5.2. Release repository

Release hosted chỉ chứa artifact đã qua quality gate:
- Publisher promotion identity riêng.
- Promotion cần approval hoặc policy gate.
- Release version/path không bị ghi đè.
- Consumer production chỉ đọc endpoint đã duyệt.
- Digest và evidence được lưu trước khi mở cho consumer.

Nexus repository không tự tạo đầy đủ separation of duties. Dùng CI workflow, repository privileges, approval system và audit để bảo đảm người tạo artifact không thể âm thầm tự phê duyệt và phát hành nếu policy yêu cầu two-person control.

### 5.3. Promotion cùng nội dung

Nếu build lại artifact sau QA, nội dung có thể khác dù source tag/version giống nhau. Ưu tiên promote đúng artifact đã test:

1. Push candidate.
2. Resolve digest/checksum.
3. Test và scan đúng digest.
4. Lưu approval gắn digest.
5. Promote/copy theo workflow đã xác minh.
6. Đọc lại release artifact và so digest.
7. Consumer deploy digest đã phê duyệt.

Với Maven/npm/Helm/Raw, có thể dùng version/path và checksum. Với Docker/OCI, ghi manifest/index digest và platform digests. Không giả định mọi format có cùng cơ chế promote hoặc write policy.

## 6. Bằng chứng nguồn gốc và tính toàn vẹn

### 6.1. Digest và checksum

Digest hoặc checksum giúp xác minh bytes không đổi:
- SHA-256 của file archive.
- OCI manifest/index digest.
- Maven/npm package checksum.
- Hash của Helm chart archive.
- Hash file Raw và release manifest.

So hash sau readback hoặc qua endpoint consumer. Ghi rõ object được hash: archive, manifest, image index hay layer. Hai digest khác loại không cần bằng nhau.

Checksum được tải cùng file từ cùng nguồn có thể bị thay đồng thời. Checksum hữu ích để phát hiện lỗi truyền/lưu, nhưng cần signature hoặc nguồn độc lập đáng tin để xác thực publisher.

### 6.2. Chữ ký

Signature liên kết artifact digest với signing identity:
- Xác minh chữ ký bằng trusted public key hoặc trust root.
- Kiểm tra signer identity/key ID và trạng thái key.
- Xác minh signature subject đúng digest của artifact cần dùng.
- Từ chối chữ ký không rõ nguồn hoặc không đạt policy.
- Có quy trình thu hồi/rotation key và xử lý key compromise.

Chữ ký không đảm bảo artifact không có lỗ hổng. Nó cung cấp bằng chứng một key đã ký nội dung được chỉ định; policy quyết định key đó có được tin cậy cho sản phẩm/repository/production hay không.

### 6.3. Provenance/attestation

Provenance mô tả artifact được tạo ra như thế nào:
- Source repository và commit.
- Build platform/builder identity.
- Build invocation/parameters.
- Dependencies/base image.
- Pipeline run và workflow.
- Subject digest.
- Timestamp và signer/issuer.

Consumer xác minh provenance theo policy: source repo có được phép không, branch/tag hợp lệ không, builder có trusted identity không, workflow có được duyệt không, dependency có bị cấm không và subject digest có trùng artifact đang cài không.

Không coi JSON provenance tồn tại là bằng chứng đáng tin nếu chưa xác minh signature, issuer, subject và predicate.

### 6.4. SBOM

SBOM liệt kê thành phần phần mềm:
- Package và version.
- Ecosystem/source.
- Dependency relationship.
- License metadata nếu được thu thập.
- Vulnerability matching context.

SBOM hỗ trợ inventory và risk analysis nhưng không chứng minh publisher. Liên kết SBOM với digest cụ thể; nếu image/package thay đổi, cần tạo hoặc đánh giá SBOM cho digest mới.

## 7. Đánh giá upstream và proxy

### 7.1. Allowlist upstream

Xây dựng danh sách upstream đã review:
- Canonical HTTPS URL.
- Chủ sở hữu/vendor.
- Format và namespace được phép.
- Cơ chế authentication.
- TLS trust chain.
- Signing/provenance policy.
- Contact/security advisory channel.
- Cache và retention expectations.

Không cho người dùng tự tạo proxy đến URL tùy ý nếu điều đó có thể mở lối SSRF, rò rỉ credential hoặc tải artifact không kiểm soát.

### 7.2. Namespace và dependency confusion

Dependency confusion xảy ra khi hệ thống resolve package từ nguồn không mong muốn do tên package, priority hoặc configuration. Ví dụ private package company-auth vô tình được resolve từ public registry có package cùng tên.

Giảm rủi ro:
1. Dùng namespace/scope riêng cho package nội bộ.
2. Dùng repository group có member order được kiểm soát.
3. Cấu hình package manager dùng registry nội bộ cho namespace private.
4. Không trộn private/public namespace mơ hồ.
5. Pin version và lockfile.
6. Kiểm tra package origin khi resolve.
7. Chặn publisher không được phép publish vào namespace nội bộ.

Với Maven, quản lý groupId và repository policy; với npm, scope registry; với Docker, namespace/path; với Helm, chart name/repository; với Raw, path prefix. Quy tắc khác nhau theo ecosystem.

### 7.3. Kiểm soát cache

Proxy cache tăng khả năng sẵn có và giảm tải upstream, nhưng có thể giữ artifact cũ:
- Theo dõi cache age và remote status.
- Negative cache có thể giữ 404 trong TTL.
- Khi upstream bị xâm phạm, xác định package/version/path và cache đã phân phối.
- Invalidation không thu hồi bytes đã tải về consumer.
- Ghi remote URL và thời điểm artifact được cache/phát hiện.

Nếu upstream thay bytes dưới cùng version, so digest và kiểm tra policy redeploy/immutability. Không tự động chấp nhận bản thay thế vì version string không đổi.

## 8. Xác minh theo loại artifact

| Format | Định danh nên ghi | Kiểm tra nguồn/publisher |
|---|---|---|
| Maven | groupId:artifactId:version, file hash | POM/source, repository origin, signer/provenance nếu có |
| npm | package name/version, tarball integrity | Scope/registry, lockfile integrity, publisher token |
| Docker/OCI | image reference và manifest/index digest | Registry namespace, publisher, signature/attestation, SBOM |
| Helm | chart name/version, archive hash hoặc OCI digest | Chart source, provenance/signature, dependencies |
| Raw | Path, filename, SHA-256 | Uploader, release manifest, signature, approval |
| Generic ZIP | Version/path, archive hash | Build record, signed manifest, source revision |

Không có một lệnh xác minh duy nhất dùng cho mọi format. Dùng client và cơ chế integrity phù hợp, nhưng giữ release evidence schema chung.

### 8.1. Docker/OCI

Với image, tag là tên tham chiếu có thể đổi; digest xác định manifest hoặc image index. Ghi registry/repository/tag, index digest nếu đa kiến trúc, child manifest digests theo platform, publisher identity, pipeline run, signature/provenance/SBOM subject digest và digest trong deployment/runtime.

Production nên pin digest đã duyệt thay vì chỉ dùng mutable tag.

### 8.2. Maven và npm

Maven coordinates và npm name/version chỉ định package logical; không tự chứng minh package do publisher mong muốn tạo. Dùng repository origin, POM/package metadata, lockfile integrity, build evidence và policy nguồn. Tách publisher credentials khỏi read-only credentials.

npm lockfile integrity giúp xác minh tarball bytes theo lockfile; lockfile cần review và bảo vệ trong source control. Không cập nhật lockfile tự động từ nguồn chưa được duyệt trong pipeline release.

### 8.3. Helm và Raw

Helm chart cần xác minh chart version, dependencies, package hash và provenance/signature phù hợp. Với OCI chart, phân biệt archive hash với OCI manifest digest.

Raw file không có package metadata tự động. Dùng versioned path, release manifest, SHA-256 và signature; xác minh uploader, approval và direct/group endpoint. Nếu nhiều file thuộc một release, manifest liệt kê path, size và hash từng file.

## 9. Quyền xuất bản và separation of duties

| Role | Quyền | Không nên có mặc định |
|---|---|---|
| Artifact consumer | Browse/read group/repository được phép | Add/edit/delete |
| CI candidate publisher | Add vào candidate hosted | Release approval, admin |
| Release promoter | Đọc candidate, promote/publish release | Quản lý user/realm |
| Repository administrator | Tạo/sửa repository, member và config | Dùng làm build token |
| Security administrator | Quản lý identity/roles/realm | Publish artifact thường ngày |
| Cleanup operator | Chạy cleanup được ủy quyền | Publish rộng |

Một số quy trình yêu cầu two-person approval: một principal build/publish candidate, principal khác phê duyệt promote. Nếu cùng token/job có thể tạo, duyệt và phát hành, separation of duties chỉ tồn tại trên giấy.

### 9.1. Review publisher

Trước khi cấp publisher:
- Xác nhận owner và mục đích.
- Gắn role vào repository cụ thể.
- Giới hạn namespace/path nếu hỗ trợ.
- Cấp token riêng, scope nhỏ, expiration/rotation.
- Lưu pipeline identity và runner trust.
- Test upload vào đúng hosted; từ chối hosted khác.
- Test publisher không thể delete hoặc thay config nếu không cần.

### 9.2. Bảo vệ credential

- Lưu trong secret manager của CI.
- Không để trong source, Docker image, chart values, Raw artifact hoặc build log.
- Không dùng credential cá nhân lâu dài cho automation.
- Rotate theo policy và sau incident.
- Revoke token khi runner/job/user nghỉ.
- Theo dõi lần sử dụng ngoài lịch hoặc network bất thường.
- Không bật anonymous write.

Nếu token bị lộ, giả định mọi artifact được publish bằng token trong thời gian bị lộ có thể bị ảnh hưởng cho tới khi điều tra xong.

## 10. Trust policy: accept, quarantine hay reject

| Điều kiện | Quyết định ví dụ |
|---|---|
| Repository/namespace allowlist, publisher hợp lệ, digest và signature đúng, provenance đạt policy | Accept/Promote |
| Nguồn hợp lệ nhưng thiếu SBOM hoặc approval | Hold/Quarantine để hoàn thiện evidence |
| Signature sai hoặc subject digest không trùng | Reject |
| Publisher không được cấp quyền cho repository | Reject và điều tra |
| Version/path bị ghi đè ngoài policy | Quarantine, so digest và audit |
| Upstream không xác định hoặc có cảnh báo compromise | Stop consumption, investigate |
| Vulnerability vượt ngưỡng policy | Reject hoặc exception có owner/expiry |
| Provenance có source/builder không được phép | Reject |

Đừng dùng trust score tùy ý nếu không có model được tổ chức phê duyệt. Bắt đầu bằng hard gates, sau đó bổ sung risk score nếu có dữ liệu và owner chịu trách nhiệm.

### 10.1. Ví dụ policy production

Artifact chỉ được promote khi:
1. Đến từ candidate hosted được chỉ định.
2. Publisher là service account CI đã allowlist.
3. Build run tham chiếu commit/tag đã duyệt.
4. Digest trong release record trùng digest đọc từ Nexus.
5. Signature/attestation hợp lệ và signer được tin cậy.
6. SBOM được tạo và scan đạt policy.
7. Unit/integration/security tests đạt.
8. Có approval theo release workflow.
9. Path/version không vi phạm immutable release policy.
10. Evidence được lưu theo retention/audit requirement.

## 11. Điều tra khi nguồn hoặc publisher bị nghi xâm phạm

### 11.1. Tín hiệu cần chú ý

- Publisher token được dùng ngoài runner/network thường lệ.
- Cùng version/tag xuất hiện digest mới.
- Package metadata/source revision không khớp release record.
- Signature signer lạ, invalid hoặc key bị revoke.
- Proxy remote URL/member order thay đổi bất ngờ.
- Artifact có tên tương tự package nội bộ.
- Group trả bytes khác giữa thời điểm hoặc endpoint.
- Publisher có delete/admin không cần thiết.
- Pipeline run không có trong hệ thống CI hoặc không có approval.

### 11.2. Quy trình phản ứng

1. **Contain:** disable/revoke credential nghi vấn; tạm dừng publish/promote.
2. **Scope:** xác định user, token, repository, path, version, digest, thời điểm và consumer ảnh hưởng.
3. **Preserve:** lưu audit/request log, CI run, repository config, manifest, signature và checksum.
4. **Compare:** so digest với release record, backup, bản đã ký và consumer runtime.
5. **Quarantine:** ngăn consumer mới tải artifact nghi vấn bằng policy/repository workflow phù hợp.
6. **Notify:** liên hệ owner, security và team dùng artifact theo incident process.
7. **Recover:** rebuild từ source/build environment sạch; publish version/digest mới sau kiểm chứng.
8. **Review:** tìm root cause, rotate keys/tokens, điều chỉnh role/selector/allowlist/retention.
9. **Document:** lưu timeline, versions ảnh hưởng, remediation và evidence.

Không chỉ xóa package nghi vấn. Xóa có thể phá chứng cứ và không thu hồi các bản đã tải về. Preserve evidence trước cleanup và xác định cách chặn consumer.

### 11.3. Bảng phạm vi ảnh hưởng

Ghi artifact coordinates/path và digest; repository/member nguồn; publisher principal và token ID (không ghi secret); CI run/commit; first/last seen time; signature/provenance/SBOM status; consumer/deployment reference; containment action và owner.

## 12. Release evidence record

Mẫu evidence chung:

```yaml
artifact:
  name: billing-api
  version: 1.4.2
  format: docker
  repository: docker-releases
  reference: registry.example.internal/team/billing-api
  tag: 1.4.2
  digest:
    type: oci-manifest-or-index
    value: sha256:FULL_DIGEST

source:
  repository: https://git.example.internal/platform/billing-api
  commit: FULL_GIT_SHA
  branch_or_tag: release/1.4.2

publisher:
  principal: ci-billing-release
  pipeline: billing-release
  run_id: pipeline-1842
  runner_identity: trusted-release-runner

verification:
  signature: verified
  signer_identity: release-signing-workload
  provenance: verified
  sbom: attached
  vulnerability_policy: passed
  test_run: qa-982
  approval: release-manager-approval-771

distribution:
  candidate_repository: docker-candidate
  release_repository: docker-releases
  consumer_endpoint: docker-group
  promoted_at: "2026-11-30T10:30:00Z"
```

Đây là schema minh họa, không phải cấu trúc API bắt buộc của Nexus. Không lưu token/password/private key. Với Maven/npm/Helm/Raw, thay fields bằng coordinates/path và loại digest phù hợp. Ghi rõ digest áp dụng cho archive, OCI manifest, index hay file riêng.

## 13. Kết hợp Nexus với CI/CD

Nexus là điểm lưu trữ/phân phối artifact; trust controls cần phối hợp:
- Source control: branch protection, signed commit/tag nếu policy yêu cầu.
- CI: trusted runner, protected variables, isolated build, pinned inputs.
- Artifact build: reproducible build khi khả thi, provenance và SBOM.
- Signing: key/workload identity được quản lý.
- Nexus: repository isolation, RBAC, proxy allowlist, hosted release policy, audit.
- CD: verify signature/provenance/digest trước deploy.
- Runtime: pin digest và ghi deployment evidence.

```mermaid
sequenceDiagram
  participant SCM as Source control
  participant CI as Trusted CI
  participant N as Nexus
  participant V as Verification
  participant A as Approver
  participant CD as Deployment
  SCM->>CI: Protected commit/tag
  CI->>CI: Build + test + SBOM + provenance
  CI->>N: Push candidate as scoped publisher
  N-->>CI: Stored artifact
  CI->>V: Digest + evidence
  V->>V: Verify source, signer, policy, scan
  V->>A: Approval for exact digest
  A-->>V: Approve/reject
  V->>N: Promote same artifact
  CD->>N: Pull approved digest
  N-->>CD: Artifact bytes
  CD->>CD: Verify digest and deploy
```

### 13.1. CI pipeline controls

- Dùng protected branch/tag và review.
- Pin action/plugin/container image của build tool theo version/digest nếu nền tảng hỗ trợ.
- Không chạy release secret trên untrusted pull request/fork.
- Dùng workload identity/short-lived token nếu có.
- Giới hạn publisher vào candidate/release hosted tương ứng.
- Tạo artifact một lần và promote cùng bytes.
- Fail nếu digest, signature, provenance hoặc SBOM không đạt.
- Lưu log/evidence ngoài vòng đời ngắn của runner.

### 13.2. CD controls

- Chỉ resolve từ consumer group/repository approved.
- Pin digest đối với OCI image.
- Với package khác, pin coordinates/version và kiểm tra checksum/signature.
- Verify evidence trước deployment.
- Ghi artifact identity vào deployment record.
- Có rollback version/digest còn lưu.
- Không lấy artifact production từ public upstream trực tiếp nếu policy yêu cầu đi qua Nexus.

## 14. Lab: truy vết một image từ source đến production

**Bối cảnh:** nhóm phát hành billing-api qua Nexus. Mục tiêu là xác minh nguồn và publisher, không chỉ kiểm tra image pull được.

### Phần A — chuẩn bị

1. Tạo hosted candidate và hosted release trong Nexus lab.
2. Tạo CI publisher chỉ có add vào candidate.
3. Tạo consumer chỉ có read qua group.
4. Tạo release approver riêng.
5. Ghi remote/proxy/group configuration và role assignments.

### Phần B — publish candidate

1. Checkout commit test cố định.
2. Build image và chạy tests.
3. Push candidate với tag có build ID.
4. Lấy index/manifest digest.
5. Tạo SBOM/provenance/signature hoặc evidence lab tương ứng.
6. Ghi publisher principal, pipeline run và source commit.

### Phần C — verification

1. Đối chiếu source commit trong provenance.
2. Xác minh signer identity và signature subject digest.
3. Xác minh SBOM gắn với digest.
4. Kiểm tra scan/test gate.
5. Thử thay digest trong release record và xác nhận policy không approve.
6. Thử consumer pull candidate và xác nhận bị từ chối nếu policy không cho phép.

### Phần D — approve và release

1. Approver xác nhận exact digest.
2. Promote cùng artifact tới release hosted theo workflow đã cấu hình.
3. Đọc lại release artifact và so digest.
4. Consumer pull bằng group endpoint.
5. Deploy lab bằng digest đã duyệt.
6. Ghi runtime image identity, approval và rollback digest.

### Phần E — mô phỏng compromise

1. Dùng lab publisher thử push lại tag cũ hoặc publish từ account không đúng.
2. Quan sát role/policy có chặn không.
3. Giả lập signature không hợp lệ hoặc provenance source không allowlist.
4. Xác nhận artifact bị giữ/reject.
5. Ghi quy trình revoke token, preserve logs và quarantine.

## 15. Câu hỏi tự kiểm tra

1. Vì sao upload thành công vào Nexus không chứng minh artifact đáng tin?
2. Nguồn artifact khác publisher identity thế nào?
3. Digest chứng minh điều gì và không chứng minh điều gì?
4. Signature gắn với signer identity như thế nào?
5. Vì sao cần xác minh signature subject digest?
6. Provenance nên chứa thông tin nào?
7. SBOM hỗ trợ trust ra sao và giới hạn ở đâu?
8. Hosted, proxy và group tạo trust boundary khác nhau thế nào?
9. Vì sao group member order và namespace collision cần review?
10. Dependency confusion xảy ra trong tình huống nào?
11. Vì sao CI reader và publisher nên dùng credential riêng?
12. Khi nào tách candidate hosted và release hosted?
13. Promotion cùng digest khác build lại sau QA ở điểm nào?
14. Vì sao checksum tải cùng artifact không đủ xác thực publisher?
15. Nếu upstream thay bytes dưới cùng version, cần kiểm tra gì?
16. Dấu hiệu nào cho thấy publisher token bị lạm dụng?
17. Tại sao không xóa ngay artifact nghi vấn trước khi lưu evidence?
18. Release evidence nên liên kết source, publisher và artifact ra sao?

## 16. Tài liệu tham khảo

1. [NIST SP 800-204D — Strategies for the Integration of Software Supply Chain Security in DevSecOps CI/CD Pipelines](https://csrc.nist.gov/pubs/sp/800/204/d/final) — kiểm soát chuỗi cung ứng trong CI/CD.
2. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/) — provenance và mức bảo đảm build.
3. [in-toto Attestation Framework](https://github.com/in-toto/attestation) — định dạng attestation và subject.
4. [Sigstore Cosign](https://docs.sigstore.dev/cosign/) — ký và xác minh container/artifact.
5. [OpenSSF Scorecard](https://scorecard.dev/) — tín hiệu đánh giá security posture của source projects.
6. [OCI Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API, manifests, blobs và digest.
7. [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, descriptors và image index.
8. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group và repository behavior.
9. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — kiểm soát quyền truy cập repository.
10. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — giới hạn nội dung theo format/path.
11. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — authentication với Docker registry trong Nexus.

> **Tiêu chí hoàn thành:** người học truy được artifact về repository, upstream, publisher và pipeline; xác minh digest/signature/provenance/SBOM theo policy; tách candidate khỏi release; giới hạn publisher bằng role/token; xử lý namespace/cache và ghi đầy đủ release evidence trước production deployment.
