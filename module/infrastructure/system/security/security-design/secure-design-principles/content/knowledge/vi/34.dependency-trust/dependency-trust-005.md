# Verify artifact và provenance

> **Chương:** Dependency trust  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Bối cảnh:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công trong thiết kế chuỗi cung ứng phần mềm.

## 1. Mục tiêu của việc verify artifact và provenance

Một hệ thống có thể triển khai mã nguồn đã được review nhưng vẫn chạy phần mềm bị thay thế, vì thứ được triển khai thường là **artifact** tạo ra sau quá trình build: OCI image, tệp nhị phân, gói thư viện, mobile app, firmware, Helm chart, tệp cấu hình hay bộ cài đặt. Giữa commit nguồn và artifact cuối cùng tồn tại nhiều bước phụ thuộc vào runner, công cụ build, dependency, cache, registry, kho lưu trữ và tác nhân có quyền xuất bản.

**Verify artifact** là xác minh rằng artifact thực tế được sử dụng có danh tính nội dung và bằng chứng xác thực phù hợp. **Verify provenance** là xác minh thông tin có thể kiểm chứng về **nguồn gốc và quá trình tạo artifact**, sau đó đối chiếu với quy tắc tin cậy của tổ chức.

Sau bài học, người học cần có khả năng:

1. Phân biệt hash/digest, chữ ký số, attestation, provenance, SBOM và trạng thái bảo mật của artifact.
2. Xác định ranh giới tin cậy giữa mã nguồn, CI, signing service, registry và môi trường triển khai.
3. Viết chính sách chấp nhận artifact dựa trên **nội dung, danh tính người xây dựng, nguồn, workflow và bằng chứng** thay vì tên tệp hoặc tag.
4. Triển khai bước xác minh trước khi phát hành và trước khi chạy; từ chối an toàn khi bằng chứng không đạt yêu cầu.
5. Thiết kế quy trình thay khóa, thu hồi, xử lý sự cố, ngoại lệ và quan sát được mà không tạo đường bypass lâu dài.

Một điểm cần nhớ: **chữ ký hợp lệ không có nghĩa phần mềm an toàn**, và **provenance hợp lệ không chứng minh mọi dependency đều vô hại**. Mỗi loại bằng chứng trả lời một nhóm câu hỏi khác nhau.

## 2. Thuật ngữ cốt lõi và giá trị của từng bằng chứng

| Khái niệm | Trả lời câu hỏi nào? | Không tự chứng minh |
|---|---|---|
| **Artifact** | Byte nào sẽ được tải, cài hoặc chạy? | Ai tạo ra, có được phép chạy không |
| **Digest/hash** (ví dụ SHA-256) | Hai bên có đang nói đến cùng một chuỗi byte không? | Danh tính tác giả, tính hợp pháp của nguồn |
| **Chữ ký số** | Một khóa có ký vào dữ liệu đã xác định không? | Chủ khóa đáng tin hay được phép phát hành |
| **Chứng chỉ/chứng thực danh tính** | Khóa được ràng buộc với danh tính nào theo bên cấp chứng chỉ? | Danh tính đó có quyền phát hành bản này không |
| **Attestation** | Một bên đưa ra khẳng định có cấu trúc về một đối tượng | Khẳng định chắc chắn đúng nếu bên xác nhận không tin cậy |
| **Build provenance** | Ai hoặc hệ thống nào đã build, dùng nguồn và quy trình nào? | Artifact không có lỗi bảo mật hay code độc hại |
| **SBOM** | Thành phần/phụ thuộc nào được khai báo thuộc phần mềm? | Các thành phần ấy sạch lỗ hổng hoặc SBOM chắc chắn đầy đủ |
| **Security scan** | Công cụ đã phát hiện gì trong phạm vi quét? | Không tồn tại lỗ hổng chưa biết hay bị bỏ sót |
| **Policy decision** | Artifact và bằng chứng có thỏa quy tắc tổ chức không? | Bảo vệ đầy đủ nếu policy quá lỏng hoặc bộ xác minh bị chiếm |

Ví dụ digest `sha256:abc...` là địa chỉ theo nội dung, không phải tên phiên bản. Tên `payments:stable` có thể trỏ đến image khác sau một lần push hoặc đổi manifest; digest của manifest OCI dùng để định danh nội dung manifest cụ thể.

**Provenance** khác với **SBOM**. Provenance tập trung vào *quá trình sinh artifact* và những nguồn được builder khai báo; SBOM tập trung vào *thành phần có trong phần mềm*. Cả hai có thể được ký và đối chiếu cùng artifact digest, nhưng không nên dùng cái này thay thế cái kia.

## 3. Chuỗi cung ứng và các điểm có thể bị tác động

Một luồng triển khai thường trải qua:

```mermaid
flowchart LR
  D["Developer / code review"] --> S["Repository / commit"]
  S --> B["CI builder"]
  T["Toolchain + dependencies"] --> B
  B --> A["Artifact + digest"]
  B --> P["Provenance attestation"]
  K["Signing identity / trust service"] --> P
  A --> R["Registry / storage"]
  P --> R
  R --> V["Independent verifier / policy gate"]
  O["Trust roots + release policy"] --> V
  V -->|ALLOW| E["Production deployment"]
  V -->|DENY| X["Quarantine / review"]
```

Sơ đồ có nhiều chỗ cần phòng vệ riêng:

- **Repository:** nhánh release có được bảo vệ không; ai có quyền thay workflow, dependency manifest, tag hoặc submodule?
- **CI runner:** có dùng runner không tin cậy, job có thể bị pull request chưa review chi phối, cache có bị đầu độc không?
- **Builder:** có được quyền ký một artifact tùy ý không; dữ liệu provenance có được lấy từ quá trình build thật không?
- **Signer:** khóa ký hoặc danh tính OIDC có thể bị dùng bởi job ngoài danh sách được phép không?
- **Registry:** tag có thể bị đổi; registry có bị sửa các bản build đã phát hành không?
- **Verifier:** có kiểm tra đúng artifact digest **đang triển khai** và chính sách release, hay chỉ kiểm tra một tệp metadata khác?
- **Runtime:** image đã được xác minh lúc CI có còn là image được node thực tế kéo về và chạy không?

Một attacker không cần sửa mã nguồn nếu có thể thay artifact trong registry, kiểm soát khóa ký, thay workflow build hoặc lợi dụng chỗ verifier bị bỏ qua.

## 4. Thiết lập ranh giới tin cậy và threat model

Trước khi chấp nhận artifact, nhóm cần viết rõ:

- **Tài sản:** mã nguồn, bản build, khóa ký, danh tính CI, metadata provenance, artifact đã phát hành, chính sách và log quyết định.
- **Tác nhân:** developer, reviewer, CI bot, registry admin, signing service, deploy controller, bên phát hành dependency, đối tượng tấn công bên ngoài và người trong nội bộ bị xâm nhập.
- **Điểm vào:** pull request, dependency download, runner image, action/plugin CI, secret store, artifact upload, webhook, registry tag, cache, deploy API.
- **Tác động:** chạy code ngoài ý muốn, chiếm quyền production, dùng dependency bị thay thế, rò rỉ bí mật, phá cập nhật và gây từ chối dịch vụ.
- **Giả định:** ai có quyền tạo và ký bằng chứng; những sự kiện nào không thể kiểm tra độc lập; trust root được quản lý thế nào.

| Ranh giới | Giả định nguy hiểm | Kiểm soát thiết kế |
|---|---|---|
| Source → build | Commit được gắn nhãn release chắc chắn được build đúng | Liên kết digest artifact với revision và thông tin build, bảo vệ nhánh và workflow |
| Build → provenance | Metadata do job gửi chắc chắn trung thực | Dùng builder có ranh giới tin cậy rõ, attestation ràng buộc run thực, hạn chế job tự khai |
| Signer → consumer | Ai có chữ ký là được phát hành | Xác minh danh tính và **quyền phát hành** theo repo/branch/workflow/tenant |
| Registry → deploy | Tag/version không thể đổi | Triển khai bằng immutable digest, đối chiếu trước và tại điểm sử dụng |
| Policy → verifier | Rule đang chạy luôn là rule được duyệt | Quản trị thay đổi policy, review, version, test và ghi lại quyết định |
| Verifier → runtime | CI đã verify nên mọi node đều tải đúng artifact | Admission control hoặc kiểm tra tương đương ở điểm triển khai, kiểm soát image pull và cache |
| Attestation → người đánh giá | Có provenance đồng nghĩa build an toàn | Đánh giá chất lượng builder, phụ thuộc, isolation, tính đầy đủ và các bằng chứng bổ sung |

**Nguyên tắc đặc quyền tối thiểu:** job chỉ build dependency test không được mang danh tính hoặc khóa dùng để ký release production. Repo phụ cũng không được phép phát hành dưới danh tính workflow chính.

## 5. Các lớp bằng chứng: toàn vẹn, danh tính, thẩm quyền, quá trình

Quá trình đánh giá nên tách các lớp độc lập:

1. **Toàn vẹn nội dung:** tính digest từ byte nhận được, khớp với digest kỳ vọng.
2. **Tính xác thực bằng chứng:** xác minh chữ ký/attestation bằng thuật toán được phép và trust root đáng tin.
3. **Danh tính bên ký:** xác định khóa, chứng chỉ, issuer, workflow hoặc service principal đã ký.
4. **Thẩm quyền phát hành:** danh tính đó **có được** phát hành artifact thuộc sản phẩm, môi trường và version này không?
5. **Liên kết build:** attestation tham chiếu đúng digest đang dùng, đúng source revision, builder và quy trình mong đợi.
6. **Chính sách bảo mật:** dependency, source review, môi trường build, vulnerability, license, thời hạn và trạng thái thu hồi có thỏa yêu cầu không?
7. **Điểm thực thi:** kết quả kiểm tra được ràng buộc tới artifact mà môi trường đích thực sự tải/chạy.

Một chữ ký có thể hợp lệ về mật mã nhưng bị từ chối ở bước 4 vì do workflow nhánh thử nghiệm tạo. Một attestation có thể khớp digest nhưng thiếu source revision, phải bị từ chối theo chính sách đòi thông tin nguồn.

### Hash không thay cho chữ ký

Nếu ai đó có thể thay cả artifact và tệp `checksums.txt` nằm cạnh nó, hash vẫn khớp. Hash phát hiện thay đổi so với **giá trị digest đã tin cậy**, không xác định ai xuất bản.

### Chữ ký không tự cấp quyền

Một attacker có thể ký malware bằng khóa của chính mình. Việc kiểm tra `signature_valid=true` chỉ có ý nghĩa bảo mật khi đi cùng chính sách tin cậy và danh tính được phép.

### Attestation không tự bảo đảm tính trung thực

Nếu runner bị chiếm, attacker có thể tạo artifact độc hại và provenance mô tả một commit hợp lệ. Cần đánh giá nguồn tin của attestation, kiến trúc builder, isolation và quyền của người tạo dữ liệu. Provenance là **bằng chứng để ra quyết định**, không phải phép thử thay thế cho toàn bộ threat model.

## 6. Định danh artifact chính xác bằng digest

### Pin theo nội dung

Thay vì chỉ triển khai bằng tag dễ thay đổi:

```yaml
# Không đủ làm danh tính triển khai:
image: registry.example.org/billing/api:stable

# Minh họa cách pin theo digest bất biến:
image: registry.example.org/billing/api@sha256:<64-hex-character-digest>
```

Trong tài liệu, `<64-hex-character-digest>` là placeholder cần thay bằng digest thật. Không dùng placeholder khi phát hành. Với image đa kiến trúc, digest có thể trỏ đến image index/manifest list; phải hiểu manifest cho từng platform và đối chiếu đúng đối tượng được verifier/cluster sử dụng.

### Tag và digest khác nhau

- Tag là một **tham chiếu có thể thay đổi** theo chính sách registry; không nên dùng làm bằng chứng bất biến.
- Digest gắn với byte của một manifest hoặc blob cụ thể. Phải xác định **đối tượng nào** đã được hash.
- Một artifact có thể được đóng gói lại, nén lại hoặc đổi manifest khi chuyển registry. Việc byte thay đổi làm digest đổi; cần chuỗi bằng chứng về phép biến đổi hoặc xác minh lại.
- Digest mạnh chỉ có ý nghĩa nếu được tính từ byte thật và so sánh với **giá trị mong đợi từ nguồn tin cậy**, không phải so với digest do chính endpoint không tin cậy vừa báo.

Nếu CI xác minh `image@sha256:A` nhưng CD triển khai `image:latest`, việc verify ở CI không còn ràng buộc được artifact được chạy.

### Không áp dụng cùng digest cho mọi cách biểu diễn

Một gói nguồn `.tar.gz` và cây file giải nén không có cùng digest. OCI image manifest digest không giống digest từng layer; một SBOM/attestation cũng có digest riêng. Policy phải nói rõ `subject digest` là digest của **artifact được chấp nhận**, không nhầm với tệp đi kèm.

## 7. Chữ ký số và mô hình tin cậy

Có hai mô hình triển khai thường gặp:

- **Khóa ký dài hạn được quản lý:** khóa được bảo vệ bằng HSM/KMS/secret manager phù hợp, quyền sử dụng tách khỏi quyền phát hành artifact; verifier giữ danh sách khóa hoặc CA tin cậy, kiểm tra thời hạn và thu hồi.
- **Ký theo danh tính ngắn hạn (keyless):** quy trình build được xác thực bằng danh tính như OIDC; chứng chỉ ngắn hạn ràng buộc public key với identity. Consumer xác minh issuer, identity, trust root, thời điểm và bằng chứng phụ trợ theo mô hình ký được chọn.

Các công cụ phổ biến trong hệ sinh thái như **Sigstore/Cosign** có thể dùng để ký và xác minh OCI artifact. Các định dạng **in-toto attestation**, **DSSE envelope** và **SLSA provenance** cung cấp cấu trúc, quy ước và metadata cho việc đối chiếu. Chọn chuẩn nào phụ thuộc hệ thống, nhưng các nguyên tắc ràng buộc danh tính và artifact vẫn giống nhau.

### Chính sách nhận diện signer

Một chính sách chặt có thể quy định:

| Thành phần | Chính sách minh họa |
|---|---|
| Artifact | `registry.example.org/billing/api@sha256:...` |
| Source repository | `https://github.com/example-org/billing-service` |
| Source revision | Commit cụ thể được phê duyệt, không phải bất kỳ nhánh nào |
| Workflow ký release | `.github/workflows/release.yml` từ repo đúng |
| Ref cho phép | `refs/heads/main` hoặc tag release được bảo vệ theo chính sách |
| OIDC issuer | Issuer chính xác đã được phê duyệt |
| Builder identity | Danh tính CI/builder được phép chạy release |
| Environment | `production`, được quản trị bằng policy và phê duyệt |
| Trust root | Danh sách CA/khóa công khai được quản lý và luân chuyển có kiểm soát |

**Không dùng wildcard quá rộng** như chấp nhận mọi certificate identity có chứa tên tổ chức. Đối với danh tính từ OIDC, cần đối chiếu trường và cách ánh xạ thực tế của nhà cung cấp; một workflow cùng tên ở fork không được coi tương đương với workflow đã bảo vệ ở repo chính.

### Minh họa lệnh kiểm tra image đã ký

Một ví dụ Cosign keyless (các tùy chọn và gói bằng chứng cụ thể cần đối chiếu phiên bản công cụ đang dùng):

```bash
cosign verify \
  --certificate-identity='https://github.com/example-org/billing-service/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com' \
  'registry.example.org/billing/api@sha256:<digest-thuc>'
```

Đây là **bước xác minh chữ ký và danh tính ký** theo mẫu minh họa; quy trình triển khai vẫn phải kiểm tra provenance, source revision, builder và policy release. Không xem việc lệnh trả exit code 0 là phép chấp nhận production đầy đủ.

Nếu sử dụng bundle để xác minh offline hoặc quy trình lưu bằng chứng lâu dài, phải có trust root, dữ liệu cần thiết để kiểm tra chữ ký/chứng chỉ, bằng chứng thời gian và chính sách đánh giá phù hợp. Khả năng xác minh thời điểm ký của chứng chỉ ngắn hạn phụ thuộc mô hình bằng chứng và trust root, không nên chỉ so đồng hồ hiện tại với ngày hết hạn chứng chỉ.

## 8. Provenance: phải gắn đúng artifact và build thực tế

**Build provenance** là attestation về nguồn và cách tạo artifact. Với SLSA provenance, người dùng thường cần quan tâm các nhóm thông tin sau (cấu trúc tên field phụ thuộc phiên bản predicate):

- **Subject:** artifact nào được attestation mô tả, thường xác định bằng digest.
- **Builder:** hệ thống, dịch vụ hoặc builder identity chịu trách nhiệm cho thông tin build.
- **Build definition / build type:** loại quy trình build, đầu vào và tham số đã dùng.
- **Resolved dependencies/materials:** commit nguồn, dependency hoặc đầu vào đã được xác định cụ thể ở thời điểm build.
- **Run details:** thông tin thực thi, định danh run và dữ liệu có thể dùng để kiểm tra nguồn phát hành.

Ví dụ **cấu trúc minh họa**, không phải attestation được ký hợp lệ:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.org/billing/api",
      "digest": {
        "sha256": "REPLACE_WITH_ACTUAL_MANIFEST_DIGEST"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.org/buildtypes/isolated-oci/v1",
      "externalParameters": {
        "repository": "https://github.com/example-org/billing-service",
        "revision": "REPLACE_WITH_PINNED_COMMIT"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/billing-service@REPLACE_WITH_PINNED_COMMIT",
          "digest": {
            "gitCommit": "REPLACE_WITH_PINNED_COMMIT"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.org/builders/release-v1"
      }
    }
  }
}
```

Những chuỗi `REPLACE_WITH_...` là giá trị giả để học cấu trúc, không phải digest/commit đủ dùng. JSON này **chưa có bằng chứng chữ ký**, nên không được chấp nhận chỉ vì có đủ các trường.

### Kiểm tra provenance theo thứ tự

1. Xác minh envelope/chữ ký hoặc bundle attestation bằng trust root được cấu hình đáng tin.
2. Kiểm tra danh tính người ký/người tạo provenance, loại predicate và phiên bản định dạng được phép.
3. Xác minh `subject.digest` trùng artifact digest thực tế. Có thể có nhiều subject; phải chọn đúng subject cần triển khai.
4. Đối chiếu builder identity với danh sách builder đã được tổ chức đánh giá.
5. Đối chiếu source repository, revision, đường workflow, tham số build và môi trường với phiên bản dự kiến.
6. Kiểm tra các dependency/material được pin và giải thích được; đánh dấu các trường thiếu hoặc dữ liệu không thể kiểm chứng.
7. Kiểm tra các ràng buộc bổ sung: branch protection, review, vùng build, runner isolation, policy SLSA, thời hạn và trạng thái thu hồi.
8. Tạo quyết định **ALLOW/DENY** có lý do, gắn với artifact digest và phiên bản policy.

Một provenance có thể kê khai commit nguồn nhưng không khai báo đầy đủ base image, package lock hay artifact sinh trước đó. Nếu threat model đòi **mọi đầu vào được ghi nhận**, cần chọn builder và predicate đáp ứng yêu cầu; không tự suy luận rằng attestation bất kỳ đồng nghĩa đầy đủ.

### SLSA và các mức bảo đảm

SLSA đưa ra cách suy nghĩ về thuộc tính build và provenance của chuỗi cung ứng. Không nên tuyên bố "đạt SLSA" chỉ vì có file JSON hoặc vì CI tự ký metadata. Mức bảo đảm cần dựa trên đặc tính của build platform, isolation, kiểm soát tampering và tính đáng tin của provenance, được đánh giá theo phiên bản framework áp dụng.

## 9. Ghép provenance với chính sách ủy quyền

Xác minh mật mã và phê duyệt release nên là hai thao tác tách biệt. Một công cụ verify có thể xác thực thành công attestation, trong khi bộ policy từ chối vì thông tin build không đáp ứng quy định tổ chức.

Ví dụ chính sách minh họa:

```yaml
policyId: billing-prod-artifacts-v1
subject:
  registry: registry.example.org
  repository: billing/api
  requireImmutableDigest: true
signature:
  requireVerifiedSignature: true
  allowedIdentity:
    issuer: https://token.actions.githubusercontent.com
    repository: example-org/billing-service
    workflow: .github/workflows/release.yml
    ref: refs/heads/main
provenance:
  requiredPredicate: https://slsa.dev/provenance/v1
  allowedBuilderIds:
    - https://ci.example.org/builders/release-v1
  requireSubjectDigestMatch: true
  requirePinnedSourceRevision: true
release:
  requireApprovedCommit: true
  requireNoOutstandingRevocation: true
failure:
  decision: DENY
```

Đây là **ngôn ngữ policy minh họa**, không phải file cấu hình có thể nạp trực tiếp vào một công cụ cụ thể. Trong hệ thống thực, phải triển khai đầy đủ cách ánh xạ dữ liệu đã xác minh vào thuộc tính policy, bao gồm tenant, environment và nhánh/revision được phê duyệt.

### Pseudocode cho cổng triển khai

```text
function admit(candidate, deployment, trustedRoots, releasePolicy):
    resolved = resolveToImmutableArtifact(candidate)
    bytesOrManifest = fetchArtifact(resolved.digest)
    if sha256(bytesOrManifest) != resolved.expectedDigest:
        return DENY("DIGEST_MISMATCH")

    verifiedSignature = cryptoVerifySignatureAndIdentity(
        artifactDigest = resolved.expectedDigest,
        trustedRoots = trustedRoots,
        allowedAlgorithms = releasePolicy.algorithms
    )
    if not verifiedSignature.valid:
        return DENY("UNTRUSTED_SIGNATURE")

    provenance = cryptoVerifyAndParseAttestation(
        expectedSubject = resolved.expectedDigest,
        trustedRoots = trustedRoots
    )
    if not provenance.valid:
        return DENY("UNTRUSTED_PROVENANCE")

    if not policyAllows(
        verifiedSignature.identity,
        provenance.builder,
        provenance.sourceRevision,
        provenance.materials,
        deployment.environment,
        releasePolicy
    ):
        return DENY("RELEASE_POLICY_FAILED")

    if revoked(resolved.digest, verifiedSignature.identity, provenance):
        return DENY("REVOKED")

    return ALLOW_WITH_PINNED_DIGEST(resolved.expectedDigest)
```

Ví dụ này tập trung vào thứ tự đánh giá. Các hàm `cryptoVerify...` phải dùng thư viện/công cụ đã được đánh giá, không được tự viết thuật toán chữ ký. Trong thực tế, việc kiểm tra digest phải đúng **đối tượng byte đã ký**, còn việc resolve digest, tải nội dung và truyền quyết định cho runtime phải tránh thay đổi đối tượng giữa kiểm tra và sử dụng (**TOCTOU**).

### Vì sao nên pin quyết định vào digest?

Giả sử policy đã phê duyệt `api@sha256:A`. Nếu deploy API nhận chuỗi `api:latest`, một bên khác có thể đổi tag thành digest `B` sau khi kiểm tra `A`. Hãy lưu và chuyển **digest đã được phê duyệt**, đồng thời xác minh tại điểm triển khai khi môi trường có thể thay artifact.

## 10. Tách người tạo bằng chứng và người ra quyết định

Một thiết kế đáng tin nên làm rõ ít nhất bốn vai trò:

| Vai trò | Quyền được giao | Giới hạn cần giữ |
|---|---|---|
| Build job | Đọc source đã được phép, tạo artifact trong môi trường build | Không tự sửa policy admission production |
| Attestation/signing service | Ký bằng chứng cho artifact gắn với build identity thật | Không cấp quyền ký release cho job ngoài phạm vi |
| Registry | Lưu và cung cấp artifact/attestation | Không tự quyết định artifact nào được chạy production |
| Verification/admission service | Kiểm tra chứng cứ và policy, cấp quyết định triển khai | Không tự phát hành artifact hoặc tự sửa trust root mà không review |

Nếu build job có thể tự khai bất kỳ repo/ref nào rồi tự ký, provenance chỉ là lời tự khai của một thành phần đã có quyền rộng. Nên dùng identity từ hệ thống CI/builder được kiểm soát, ràng buộc challenge/run và signing eligibility; tránh cho tham số từ pull request chưa tin cậy quyết định danh tính release.

**Không chuyển trách nhiệm kiểm tra sang registry.** Ngay cả khi registry có bảo vệ truy cập tốt, deployment vẫn cần kiểm tra artifact theo chính sách. Registry hoặc mirror có thể bị cấu hình sai, hoặc được dùng cho nhiều dự án với mức tin cậy khác nhau.

## 11. Kiểm soát dependency theo lớp

Tên chương *Dependency trust* nhắc rằng artifact của chúng ta thường được tạo từ các artifact của người khác.

### Các cấp dependency

- **Source dependency:** thư viện nguồn, package lock, git submodule, vendor directory.
- **Build dependency:** compiler, linker, plugin, action CI, image runner, script tải từ mạng.
- **Runtime dependency:** base image, thư viện động, sidecar, service gọi từ xa, agent chạy kèm.
- **Deployment dependency:** Helm chart, Terraform module, operator, admission webhook.
- **Trust dependency:** CA, signing service, IdP, transparency log, registry và cập nhật trust root.

Với từng cấp, cần trả lời:

1. Phụ thuộc có được **pin phiên bản và nội dung** không?
2. Nhà phát hành có danh tính và bằng chứng đáng tin theo policy không?
3. Artifact có bị thay đổi qua mirror, repackaging hoặc proxy không?
4. Nội dung phụ thuộc thực sự đi vào bản build ở đâu, có bị tải động lúc chạy không?
5. Khi dependency bị thu hồi hoặc phát hiện mã độc, hệ thống xác định được những artifact nào chịu ảnh hưởng không?

Một provenance tốt giúp truy vết đầu vào build; SBOM giúp đối soát thành phần. Kết hợp hai loại thông tin sẽ hữu ích hơn khi xem xét lỗ hổng hoặc sự cố dependency.

### Không để phụ thuộc không được pin làm mất giá trị provenance

Một quy trình build dùng `curl https://example.org/install.sh | sh` mà không pin nội dung có thể tạo đầu ra khác nhau dù source revision không đổi. Kể cả khi provenance ghi đúng commit của ứng dụng, phần shell script từ mạng vẫn là đầu vào đáng tin thiếu kiểm soát.

Giải pháp có thể gồm pin digest, dùng internal mirror có kiểm tra, lưu metadata về resolved dependencies, hạn chế truy cập mạng của runner và áp dụng policy build. Tổ chức phải quyết định trường nào là bắt buộc theo mức rủi ro.

## 12. Quy trình chuẩn từ build đến production

### Bước 1 — Bảo vệ source và workflow

- Bảo vệ branch/tag release; có review cho thay đổi build workflow và signing policy.
- Pin version hoặc digest của công cụ CI, action và runner image theo khả năng nền tảng.
- Hạn chế secret và token OIDC cho job thực sự cần; job build từ pull request không đáng tin không được ký release production.
- Định nghĩa nguồn nào, workflow nào, ref nào và builder nào được phép phát hành.

### Bước 2 — Build trong môi trường kiểm soát

- Build từ commit đã được chọn cụ thể; ghi nhận source revision.
- Dùng dependency đã pin và bộ toolchain phù hợp.
- Hạn chế quyền runner, tránh chia sẻ workspace/cache nhạy cảm giữa trust domain.
- Ghi nhận build invocation/resolved dependencies trong phạm vi được builder hỗ trợ.
- Thu artifact cuối cùng, tính digest từ đối tượng thực tế sẽ phát hành.

### Bước 3 — Phát hành bằng chứng

- Tạo provenance attestation ràng buộc **subject digest** chính xác.
- Ký artifact/bằng chứng theo hệ thống tin cậy đã chọn và quyền được phép.
- Lưu attestation và thông tin cần thiết để verify; không nhúng private key, token OIDC hay bí mật runtime vào metadata.
- Nếu có SBOM và báo cáo scan, gắn chúng với cùng artifact digest hoặc xác định quan hệ được ký.

### Bước 4 — Kiểm tra ở cổng release

- Xác thực signature và signer identity với trust root do đội an ninh/quản trị policy kiểm soát.
- Xác minh provenance, subject, builder, source revision và các thuộc tính bắt buộc.
- Kiểm tra bổ sung review, approval, kết quả kiểm thử, dependency policy, scan khi phù hợp.
- Ghi quyết định, lý do, policy version và digest, không ghi secret.

### Bước 5 — Kiểm tra khi triển khai

- Deployment manifest dùng image/artifact digest đã phê duyệt.
- Admission controller hoặc cổng tương đương xác thực cùng digest và policy của môi trường.
- Không cho phép tài khoản vận hành bỏ qua admission bằng quyền sửa workload không được giám sát.
- Định kỳ rà soát artifact đang chạy và chính sách thu hồi, đặc biệt khi có thông báo sự cố mới.

### Bước 6 — Vận hành và thu hồi

- Quản lý vòng đời trust root và signing identity.
- Có cơ chế đánh dấu digest, signer, key, builder hoặc release bị thu hồi theo mức cần thiết.
- Theo dõi artifact bị từ chối, thay đổi policy và yêu cầu ngoại lệ.
- Giữ bằng chứng trong thời hạn phù hợp phục vụ audit, điều tra và tái xác minh sau khi hệ thống ký thay đổi.

## 13. Ví dụ trường hợp lỗi và hành vi fail securely

| Tình huống | Hành động mặc định | Lý do |
|---|---|---|
| Artifact digest tải về khác digest được duyệt | **DENY**, cô lập artifact | Có thay đổi nội dung hoặc nhầm đối tượng |
| Chữ ký đúng nhưng signer không thuộc danh sách cho phép | **DENY** | Xác thực mật mã không đồng nghĩa thẩm quyền |
| Attestation gắn với digest khác | **DENY** | Provenance không chứng minh về artifact đang xét |
| Provenance thiếu builder/source bắt buộc | **DENY** hoặc yêu cầu phê duyệt ngoại lệ theo quy trình | Không đủ bằng chứng cho policy |
| Signature bundle thiếu bằng chứng cần cho chế độ xác minh | **DENY** trong luồng yêu cầu đầy đủ | Không suy đoán niềm tin khi thiếu dữ liệu |
| Registry trả tag mới sau khi đã verify | Dùng digest được duyệt; kiểm tra lại tại deploy | Tránh TOCTOU |
| Tool verifier không đọc được định dạng mới | Tạm dừng rollout, nâng verifier có kiểm tra | Không tự động bật bỏ qua chữ ký |
| Transparency service hoặc CA tạm thời không truy cập được | Áp dụng policy offline/cached evidence đã định trước hoặc dừng | Tránh bypass do sự cố hạ tầng |
| Builder hoặc signer bị nghi bị chiếm | Đóng băng trust phù hợp, thu hồi và điều tra | Chữ ký về sau có thể không đáng tin |
| Deploy khẩn cấp trong sự cố production | Dùng quy trình break-glass đã duyệt, giới hạn và giám sát | Không mở đường miễn kiểm tra vô thời hạn |

**Fail securely** không nhất thiết có nghĩa ngừng toàn bộ hệ thống đang chạy khi một dịch vụ xác minh gián đoạn. Cần phân biệt **cho chạy tiếp artifact đã được duyệt** với **nhận artifact mới chưa được xác minh**. Policy phải nêu rõ TTL cache, bằng chứng offline, trạng thái thu hồi và mức rủi ro từng môi trường.

## 14. Quản trị trust root, thời gian và thu hồi

Trust root là điểm bắt đầu của niềm tin trong quá trình xác minh: CA, khóa công khai hoặc metadata cập nhật khóa. Nếu trust root bị giả mạo hoặc bị cấu hình quá rộng, mọi kiểm tra ở các lớp sau có thể mất giá trị.

### Nguyên tắc quản trị

1. Có owner, cách phê duyệt và kiểm toán khi thêm, thay, thu hồi trust root.
2. Giới hạn trust root theo **sản phẩm, tổ chức và môi trường**; không mặc định mọi khóa trong registry đều được tin.
3. Tách quyền ký và quyền chỉnh policy/trust root.
4. Định kỳ thực hành thay khóa, thay CI issuer, đổi workflow và kịch bản mất khóa.
5. Với xác minh lâu dài, lưu lại bundle và bằng chứng thời gian cần thiết theo mô hình chữ ký đã chọn.
6. Có chính sách nhận diện và xử lý chứng chỉ hết hạn, khóa thu hồi, digest bị cấm, builder không còn tin cậy.
7. Kiểm tra cả đường phân phối cập nhật trust root; cơ chế phân phối cũng là một dependency bảo mật.

### Vấn đề thời điểm

Một chứng chỉ ngắn hạn hết hạn **không tự động** chứng minh rằng chữ ký được tạo khi chứng chỉ còn hiệu lực, và cũng không tự chứng minh chữ ký không hợp lệ trong quá khứ. Kết luận phụ thuộc bằng chứng thời gian đáng tin, chính sách chứng chỉ, trạng thái thu hồi và mô hình xác minh. Không nên dùng thời gian do artifact tự ghi mà không có nguồn xác thực đáng tin.

### Thu hồi có hiệu lực đến đâu?

Thu hồi khóa ký, artifact digest hoặc builder identity không tự xóa phiên bản đang chạy. Cần có quy trình xác định vị trí triển khai, cảnh báo owner, khoanh vùng và thay phiên bản khi cần; danh sách thu hồi phải được verifier nhận và thực thi. Thời gian hội tụ phụ thuộc cache và kiến trúc, nên phải được đo và kiểm thử.

## 15. Mirror, cache, multi-architecture và trường hợp khó

### Artifact được sao chép giữa các registry

Có hai cách an toàn, tùy dạng artifact:

- Nếu byte và cấu trúc đối tượng ký **không thay đổi**, kiểm tra digest và signature còn ràng buộc với cùng nội dung; cần xác định cách registry lưu attestation.
- Nếu có phép biến đổi như đổi manifest, nén lại, sửa metadata hoặc rebuild, digest có thể đổi. Cần kiểm tra nguồn, phép biến đổi, quy trình republish và bằng chứng mới thay vì đơn giản gắn chữ ký cũ vào artifact mới.

### OCI image đa kiến trúc

Một tag có thể trỏ image index, trong đó chứa manifest riêng cho `linux/amd64` và `linux/arm64`. Policy cần chỉ rõ đang xác minh index digest hay từng image manifest tương ứng, và runtime sẽ thực sự chọn platform nào. Đừng mặc nhiên chữ ký một layer chứng minh cả image index.

### Cache verifier

Nếu hệ thống lưu quyết định `ALLOW` trong cache, khóa cache tối thiểu phải ràng buộc artifact digest, policy version và ngữ cảnh tin cậy/triển khai liên quan. Cache cần quy tắc hết hạn hoặc invalidation khi có thu hồi, đổi trust root, đổi policy hay sự cố. Không nên reuse kết quả từ `dev` cho `prod` chỉ vì cùng digest.

### Kiểm tra offline

Môi trường cách ly mạng có thể dùng bundle chữ ký, certificate chain, trust root và metadata thời gian được cung cấp trước. Offline không đồng nghĩa bỏ qua xác thực: phải kiểm tra hiệu lực bằng chứng và quy tắc cập nhật danh sách thu hồi/phân phối trust root khi mạng không sẵn có.

### Tính tái lập của build

Reproducible build là kiểm soát bổ sung: một bên độc lập tạo lại artifact tương đương từ cùng đầu vào rồi so digest theo quy ước. Điều này có thể giúp phát hiện build pipeline bị can thiệp, nhưng không thay thế chữ ký, provenance hay đánh giá source/dependency. Không phải mọi sản phẩm đều dễ tạo build tái lập do thời gian build, metadata, toolchain hoặc yếu tố không xác định.

## 16. Logging, chỉ số và kiểm tra tuân thủ

### Thông tin cần ghi

- Artifact digest và loại đối tượng đã verify.
- Signing identity, issuer hoặc key ID **đã được xác minh**, không lưu secret.
- Attestation predicate, builder identity, source revision và provenance ID cần thiết.
- Kết quả policy `ALLOW`/`DENY`, mã lý do, policy version, thời điểm và environment.
- Deployment ID, node/cluster nếu cần truy xuất, cùng số tham chiếu audit đã được cấp quyền truy cập.
- Sự kiện đổi trust root, thay policy, thu hồi signer hoặc yêu cầu ngoại lệ.

Không ghi private key, token OIDC, credential của registry, toàn bộ header xác thực, secret CI, giá trị khóa API hoặc dữ liệu có thể dùng để ký lại artifact. Các sự kiện audit nên có tính toàn vẹn và quyền truy cập phù hợp.

### Các chỉ số vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ artifact được phát hành có provenance hợp lệ | Bao phủ của quá trình tạo và lưu bằng chứng |
| Tỷ lệ deploy dùng digest cố định | Rủi ro triển khai nhầm artifact do tag |
| Số từ chối theo lý do | Theo dõi lỗi ký, sai identity, thiếu provenance, policy mismatch |
| Độ trễ verify và lỗi dịch vụ trust | Dự báo ảnh hưởng của cổng kiểm tra đến triển khai |
| Số ngoại lệ quá hạn hoặc chưa có owner | Phát hiện bypass tạm thời trở thành thường trực |
| Thời gian phát hiện và thu hồi digest/signer bị xâm nhập | Khả năng phản ứng sự cố |
| Chênh lệch giữa artifact đã duyệt và đang chạy | Phát hiện drift ở runtime |
| Số lần đổi policy/trust root không qua quy trình | Cảnh báo kiểm soát quản trị bị lạm dụng |

Metric chỉ có giá trị khi phản ánh đúng luồng triển khai. Một dashboard "100% chữ ký hợp lệ" có thể che giấu việc policy chỉ chấp nhận mọi signer hoặc không kiểm tra artifact đang chạy.

## 17. Kiểm thử có chủ đích

### Bộ ca kiểm thử tối thiểu

| Ca | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Artifact đúng | Digest đúng, signature tin cậy, provenance đáp ứng policy | ALLOW |
| Byte bị sửa | Một byte khác với digest chấp nhận | DENY |
| Signer khác dự án | Chữ ký hợp lệ nhưng identity ngoài policy | DENY |
| Đúng signer, sai workflow | Workflow test hoặc fork ký artifact | DENY |
| Subject khác | Attestation hợp lệ cho digest B, deploy digest A | DENY |
| Sai revision | Provenance chỉ commit chưa được duyệt | DENY |
| Metadata thiếu | Provenance thiếu builder/source bắt buộc | DENY |
| Thu hồi | Key, digest hoặc builder bị đặt trạng thái không tin cậy | DENY theo thời hạn policy |
| Đổi tag | Tag trỏ digest khác giữa verify và deploy | Không triển khai digest chưa duyệt |
| Bị lỗi dependency xác minh | Không thể lấy trust root/attestation | Dừng nhận artifact mới hoặc áp dụng cơ chế offline đã phê duyệt |
| Cache sai môi trường | Kết quả ALLOW từ test được dùng ở production | DENY hoặc verify lại |
| Multi-arch | Index đúng nhưng platform được chạy không đáp ứng policy | DENY |

### Kiểm thử đối kháng

- Dùng tệp `checksums.txt` bị thay đồng thời với artifact để chứng minh hash không có trust root là chưa đủ.
- Ký artifact độc hại bằng khóa khác nhưng chữ ký toán học vẫn hợp lệ; hệ thống phải từ chối vì không có thẩm quyền.
- Thay registry tag sau khi CI duyệt để thử chỗ triển khai còn dùng tag.
- Gắn attestation của artifact khác với tên artifact hiện tại; đảm bảo so `subject digest` chứ không chỉ tên.
- Cho workflow của fork hoặc job pull request chưa tin cậy mang OIDC identity tương tự release; đảm bảo scope được ràng buộc.
- Cố sửa policy để bỏ bước verify bằng quyền của build job; kiểm tra phân quyền.
- Làm lỗi mạng, xóa bundle hoặc làm hỏng certificate chain; xác nhận fail securely.
- Diễn tập thu hồi khóa ký và phát lại provenance cũ; ghi nhận cache còn tin cậy bao lâu.
- Thử artifact mirror bị repack và chạy trên kiến trúc khác; so đối tượng ký đúng lớp.

### Test không cần phụ thuộc thông tin bí mật thật

Dùng artifact và khóa thử nghiệm, trust root riêng môi trường test, commit giả lập và registry sandbox. Không kiểm thử bằng việc phát hành malware thật hay tiết lộ private key production. Test phải bao gồm cả đường hợp lệ và đường bị từ chối để phát hiện verifier luôn `ALLOW` hoặc luôn `DENY`.

## 18. Tình huống thực hành: dịch vụ thanh toán triển khai image từ CI

**Bối cảnh:** ứng dụng `payment-api` đang dùng pipeline GitHub Actions để build OCI image. Artifact được push lên registry dưới tag `stable`. Một đội vận hành triển khai image từ tag; đội phát triển tạo provenance do job CI tự xuất file JSON nhưng chưa ký, và báo cáo rằng đã đạt yêu cầu "có provenance". Bộ phận bảo mật muốn áp dụng chính sách chỉ chấp nhận bản build từ repo chính, workflow release, commit được review và builder đáng tin.

### Câu hỏi phân tích

1. Hãy liệt kê ít nhất năm điểm có thể bị thay artifact hoặc provenance giữa source và pod đang chạy.
2. Việc có tệp JSON provenance nhưng chưa có chữ ký/attestation đủ làm bằng chứng release chưa? Vì sao?
3. Nếu attacker ký image bằng khóa riêng, tại sao phép kiểm tra chữ ký toán học vẫn không đủ?
4. Thiết kế policy ràng buộc repo, workflow, ref, builder, source revision và digest cụ thể.
5. Nếu `stable` bị đổi sau khi pipeline verify, làm thế nào bảo đảm cluster vẫn triển khai artifact đã duyệt?
6. Nếu CI runner hoặc signing identity bị xâm nhập, còn kiểm soát độc lập nào giúp phát hiện hoặc giảm tác động?
7. Khi cần hotfix trong lúc dịch vụ xác minh offline, bạn sẽ xử lý việc cấp quyền triển khai như thế nào?
8. Hãy xây danh sách kiểm thử âm tính để chứng minh hệ thống sẽ từ chối sai signer, sai builder, sai digest và provenance không đầy đủ.

### Gợi ý giải

- Chuyển từ tag sang digest cho artifact được phê duyệt; verifier so digest với byte/manifest dùng khi deploy.
- Sử dụng attestation được ký hoặc bằng chứng xác thực phù hợp, ràng buộc subject digest và danh tính builder được phép.
- Tách signing identity và policy admission; chặn workflow ngoài đường release ngay cả khi có khả năng ký.
- Xây source review, builder isolation và bảo vệ workflow, vì provenance đúng định dạng vẫn có thể bắt nguồn từ builder bị chiếm.
- Lưu kết quả kiểm tra gắn với digest và policy version; áp dụng admission control ở đích triển khai.
- Xử lý lỗi mạng bằng cache/bundle tin cậy đã định nghĩa và quy trình break-glass ngắn hạn được ghi nhận, không mặc định tắt kiểm tra.
- Phân tích dependency và SBOM khi có yêu cầu đánh giá lỗ hổng; không xem provenance là bằng chứng bảo đảm code không có lỗi.

## 19. Checklist thiết kế trước khi production

- [ ] Đã xác định artifact thật sự được chạy và digest của đúng đối tượng.
- [ ] Không dùng tag/tên tệp làm bằng chứng duy nhất về danh tính nội dung.
- [ ] Có source-of-truth và trust root cho digest, signer identity, builder và release policy.
- [ ] Xác minh chữ ký bằng thư viện/công cụ chuẩn, không tự viết mật mã.
- [ ] Kiểm tra signer có quyền phát hành artifact cho repo và môi trường được yêu cầu.
- [ ] Provenance có chữ ký/bằng chứng hợp lệ và `subject digest` trùng artifact.
- [ ] Source repository, revision, workflow, builder và dependency quan trọng được đối chiếu.
- [ ] Hiểu giới hạn của attestation, SBOM, scan và mức bảo đảm của builder.
- [ ] Build job không có quyền sửa trust root, policy admission hoặc tự cấp quyền production.
- [ ] Verifier và deploy controller có kiểm soát TOCTOU, cache và độ trễ thu hồi.
- [ ] Đã xử lý OCI multi-arch, mirror, offline bundle và artifact được repack khi có.
- [ ] Có log quyết định, lý do từ chối, cảnh báo và chính sách bảo vệ dữ liệu nhạy cảm.
- [ ] Có quy trình thay khóa, thu hồi digest/signer, ứng phó incident và ngoại lệ có thời hạn.
- [ ] Đã kiểm thử DENY cho signature sai, danh tính sai, source/builder sai và provenance thiếu.
- [ ] Đã diễn tập lỗi hệ thống xác minh và bảo đảm không tự phát sinh đường bypass.

## 20. Ghi nhớ

**Verify artifact và provenance** là một chuỗi quyết định tin cậy: xác định đúng byte, xác minh bằng chứng mật mã, xác thực **ai tạo và ký**, kiểm tra **họ có quyền phát hành** hay không, đối chiếu **nguồn và cách build**, rồi gắn kết quả với đúng artifact được chạy. Thiết kế an toàn không dừng ở một dấu tích "signed" hoặc "provenance present". Nó phải có ranh giới tin cậy rõ, policy có thể kiểm chứng, đặc quyền tối thiểu, xử lý lỗi an toàn và khả năng thu hồi khi một nguồn tin bị xâm nhập.
