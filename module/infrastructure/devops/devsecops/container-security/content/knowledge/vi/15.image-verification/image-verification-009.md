# Xử lý khóa bị lộ, danh tính mất tin cậy và image bị thu hồi

> **Bối cảnh mô-đun:** Bài thuộc chương **Xác thực image** của **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container trong cả vòng đời build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, quyền Linux, secrets, Kubernetes policy, runtime monitoring và ứng phó sự cố. Bài này tập trung vào tình huống **cơ sở để tin một image không còn hợp lệ**: khóa ký bị lộ, identity của người ký hoặc CI builder bị chiếm quyền, trust policy bị sai, hay một image digest đã từng được phê duyệt nay phải ngừng sử dụng.

**Nguyên tắc cốt lõi:** Một chữ ký hợp lệ về mặt mật mã **không đủ** để chứng minh image nên được chạy. Người xác minh cần biết **ai ký, ký artifact digest nào, ký qua quy trình nào, vì sao identity ấy đang được tin, chữ ký nằm trong khoảng thời gian đáng tin nào và image có còn được phép triển khai ở thời điểm hiện tại hay không**.

Một sự cố có thể khiến chữ ký cũ vẫn kiểm tra mật mã thành công trong khi image **không còn đáng tin về vận hành**. Ngược lại, một image được ký bởi khóa đã hết hạn/không còn tin cậy không nhất thiết tự động chứng minh bytes của image đã bị sửa. Phải tách **cryptographic validity**, **identity/policy trust**, **artifact risk**, và **deployment state** để xử lý đúng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt khóa ký, public verification key, identity chứng thư/keyless, trust root, transparency log, registry artifact và admission policy.
2. Mô tả điều kiện xác minh image đầy đủ: **digest + signature/attestation + signer identity + issuer/build provenance + trust policy + trạng thái thu hồi/phê duyệt**.
3. Xây threat model cho signing key bị lộ, OIDC/workflow identity bị lạm dụng, CI runner bị chiếm và trust store bị chỉnh sửa.
4. Giải thích sự khác biệt giữa **revoke credential**, **remove trust**, **quarantine image**, **block new deployment**, **roll back/replace running workloads**.
5. Thiết kế runbook xử lý khóa ký bị lộ mà không xóa mất artifact/log pháp chứng; rotate khóa và chính sách tin cậy theo thời điểm.
6. Xác định giới hạn của chứng thư ngắn hạn và transparency logs trong keyless signing: chứng thư hết hạn không đồng nghĩa chữ ký lịch sử tự động vô hiệu; log inclusion không bảo đảm image lành tính.
7. Thiết kế allowlist/denylist theo **OCI digest**, không chỉ tag; bao phủ multi-platform indexes, platform manifests và OCI referrers.
8. Triển khai quy tắc xác minh tại CI/release, registry, Kubernetes admission và vận hành liên tục; hiểu tại sao admission không tự dừng Pod đang chạy.
9. Dùng SBOM, provenance, vulnerability data, registry audit và runtime imageID để xác định blast radius, phục hồi và chứng minh hoàn tất remediation.
10. Thực hành kiểm thử allow/deny, xác minh chữ ký theo identity, tabletop incident, rotation, quarantine và hậu kiểm.

## 2. Ba loại sự cố: không nên dùng một động từ “thu hồi” cho mọi việc

| Loại sự cố | Điều gì mất tin cậy? | Câu hỏi điều tra | Hành động ban đầu |
|---|---|---|---|
| **Khóa ký bị lộ** | Khả năng phân biệt chữ ký hợp lệ của chủ sở hữu với chữ ký do người khác dùng khóa | Khóa nào? Ai có thể sử dụng từ lúc nào? Artifact nào được ký trong cửa sổ đó? | Khóa/secret bị vô hiệu ở nơi phát hành, đóng signing job, điều tra signatures và phạm vi |
| **Danh tính signer/builder bị chiếm** | Identity có thể cấp chứng thư/signature đúng về mật mã nhưng nằm dưới quyền attacker | OIDC subject/issuer, workflow, runner, source ref, token exchange, IAM nào bị chiếm? | Cắt identity/workflow trust, cô lập runner, điều tra provenance và release |
| **Image bị thu hồi** | Quyết định rằng **digest cụ thể** không được deploy tiếp dù trước đây đã approved | Vì sao: malware, secret leak, CVE, policy violation, build compromise? Đang chạy ở đâu? | Quarantine/deny digest cho new deploy, xác định workload, thay thế và verify |

Các sự cố có thể liên quan nhau: khóa ký bị lộ có thể dẫn đến image giả được ký; nhưng image thu hồi do CVE **không mặc nhiên** nghĩa khóa ký bị lộ.

### 2.1. Sự kiện nào chưa phải bằng chứng compromise?

- Public signing certificate đã hết hạn theo lịch.
- CI job không còn quyền access repository sau khi nhân sự chuyển team.
- Signature object bị mất khỏi registry do retention.
- Image bị từ chối vì không có SBOM attestation.
- Một scanner phát hiện CVE HIGH sau khi advisory mới được cập nhật.
- Tag bị thay do release bình thường nhưng digest được pin trong Deployment.

Mỗi trường hợp cần xác minh nguồn và threat model; không gộp toàn bộ thành `KEY_COMPROMISED`.

### 2.2. Một mô hình sự cố xuyên suốt

~~~text
Signing key/identity bị chiếm
       |
       v
Attacker ký image digest M (có thể là image độc hại)
       |
       v
Registry chứa image + chữ ký nhìn hợp lệ
       |
       v
Release/admission verifier chỉ check "signature exists"
       |
       v
Workload được triển khai, ảnh hưởng production
       |
       v
Phát hiện -> containment -> revoke signer -> quarantine M
              -> xác định mọi digests/workloads -> rebuild/release đáng tin
              -> rollout, runtime verify, audit
~~~

Đây là ví dụ đe dọa, không phải mô tả một incident thực. Sai sót trọng tâm là verifier kiểm tra **có chữ ký** nhưng không kiểm tra **signer được tin, workflow provenance, subject digest và trạng thái artifact hiện tại**.

## 3. Mô hình tin cậy image theo nhiều lớp

~~~mermaid
flowchart TD
    A["Source revision / build materials"] --> B["Trusted build process"]
    B --> C["OCI image digest, index + platform manifests"]
    C --> D["Signature + provenance + SBOM attestations"]
    E["Key/KMS/HSM hoặc OIDC + certificate"] --> D
    F["Trust roots, identity policy, revocations"] --> G["Verifier"]
    D --> G
    C --> G
    G --> H{"Policy cho phép ở thời điểm deploy?"}
    H -->|"Yes"| I["Deployment by digest"]
    H -->|"No/Unknown"| J["Deny + investigation"]
    I --> K["Runtime inventory + continuous assessment"]
    K --> L["Revoke/quarantine khi trust thay đổi"]
~~~

### 3.1. Tách năm câu hỏi

1. **Artifact:** Bytes nào? Registry/repository, OCI index digest, platform manifest digest?
2. **Integrity:** Chữ ký/attestation có thực sự bao phủ đúng subject digest không; digest có bị thay?
3. **Identity:** Key hoặc certificate nào đã ký? Issuer, subject, workflow/organization nào?
4. **Authority:** Identity đó có **được phép ký loại image này cho môi trường này** không?
5. **Current eligibility:** Key/identity/artifact có đang bị deny, quarantine, expired approval hay phát hiện compromise không?

Chỉ khi có đủ bằng chứng cho các lớp theo policy mới đưa ra quyết định `ALLOW`. Không biến thiếu dữ liệu thành `ALLOW`.

### 3.2. Các đối tượng phải quản lý riêng

| Đối tượng | Ví dụ | Nguyên tắc |
|---|---|---|
| Private signing key | `kms://.../versions/7`, file private key, HSM key | Không cho workload/CI không được duyệt truy cập |
| Public verification key | Public key PEM, key ID | Có thể công khai, nhưng **trust mapping** phải được quản lý |
| Keyless identity | OIDC issuer + certificate identity/subject | Chỉ tin đúng workflow/ref/environment đã duyệt |
| Trust root | CA, Fulcio root, Notation trust store, TUF root | Khóa chính sách phải được bảo vệ như production policy |
| Signed artifact | Image digest, SBOM/provenance attestation | Không dựa chỉ tag |
| Signature bundle/log evidence | Signature, signing certificate, inclusion/timestamp evidence | Xác minh tính đúng đắn và nguồn của bằng chứng |
| Registry promotion state | approved/quarantined/retired | Thể hiện quyết định vận hành có thể thay theo thời gian |
| Runtime asset | Pod/container imageID | Theo dõi bytes đang chạy và khả năng rollout |

## 4. Chữ ký hợp lệ không đồng nghĩa image an toàn

Một verifier có thể chứng minh:

- Signature tương thích với message/payload hoặc digest được ký.
- Verification key/certificate và chuỗi tin cậy khớp policy đã cấu hình.
- Payload trỏ image digest/attestation subject đúng.
- Với keyless, certificate identity và OIDC issuer phù hợp policy.
- Với một số cơ chế, có bằng chứng timestamp/transparency log phù hợp.

Nhưng verifier **không tự chứng minh**:

- Image không có CVE, malware, secret hay cấu hình nguy hiểm.
- Build dùng source/commit mà chủ dự án mong muốn.
- Signer chưa bị compromise vào thời điểm ký.
- Image chưa bị thu hồi sau khi đã ký.
- Signature thực sự được tạo từ một trusted release workflow nếu policy chỉ match tên tổ chức quá rộng.
- Mọi image trong OCI index đều đã được kiểm tra theo platform.
- Workload đang chạy đã được thay khi incident phát sinh.

**Bảo mật theo lớp:** Kết hợp signature identity, provenance builder/source, SBOM/CVE scan, registry RBAC, immutable tags/digest pinning, admission policy và runtime inventory.

### 4.1. Bốn câu tuyên bố dễ nhầm

| Tuyên bố | Có thể đúng khi nào? |
|---|---|
| “Chữ ký cryptographically valid.” | Signature khớp payload/key; chưa nói key có còn được tin hay không |
| “Signer identity trusted.” | Trust policy chấp nhận key/cert/issuer/subject cho artifact/scope cụ thể |
| “Image eligible for deployment.” | Trust hợp lệ, không bị deny/quarantine và đạt release/risk gate |
| “Hệ thống đã an toàn trở lại.” | Workloads đã chuyển sang digest được xác minh, residual exposure đã xử lý |

## 5. OCI digest và phạm vi thu hồi: đừng chỉ thu hồi tag

### 5.1. Tag có thể đổi

~~~text
registry.example.invalid/team/orders-api:stable  -> sha256:<A>
registry.example.invalid/team/orders-api:2.4.0   -> sha256:<A>
registry.example.invalid/team/orders-api@sha256:<A>
~~~

Sau một lần promotion, `:stable` có thể trỏ digest B; image A vẫn còn trong registry cache, archive, rollback candidates hoặc đang chạy. Chặn mỗi tag `:stable` **không đủ** để ngăn digest A được pull/deploy bằng tham chiếu khác.

### 5.2. Index digest và platform manifests

~~~text
OCI image index I
   |- linux/amd64 manifest M1
   |- linux/arm64 manifest M2
   \- optional artifact descriptors per OCI version/registry
~~~

Một policy chỉ chặn index I nhưng vẫn cho pull/chạy manifest M1 trực tiếp có thể bị bỏ qua tùy cách registry/runtime/admission xử lý reference. Cần xác định:

- Chính sách chặn **index digest**, **platform manifest digests**, hay cả hai?
- Một manifest M1 có thể được tham chiếu riêng qua repository/tag khác không?
- Kubernetes runtime `imageID` báo manifest digest hay một dạng khác?
- Image copy/mirror có thay manifest bytes và digest không?
- SBOM/signatures/attestations gắn với index hay từng platform?

**Hành động:** Chuẩn hóa quan hệ index→manifest và liên kết mirror/digest khi ra quyết định quarantine/deny. Không so chuỗi một digest với digest khác rồi kết luận lệch nếu chúng là các loại OCI object khác nhau.

### 5.3. Artifact subject và referrers

Chữ ký/SBOM/provenance có thể được lưu như OCI artifacts/referrers hoặc theo cơ chế riêng của tool/registry. Khi thu hồi image digest A, không chỉ xóa một signature tag rồi coi bytes A biến mất: image A có thể vẫn pull được, và một signature tương tự có thể được tái phát nếu attacker giữ khóa.

### 5.4. Trạng thái artifact cần có lý do

~~~yaml
# Mô hình catalog minh họa, không phải API áp dụng trực tiếp cho registry.
artifact:
  repository: registry.example.invalid/team/orders-api
  indexDigest: "sha256:<index-I>"
  platformManifests:
    linux/amd64: "sha256:<manifest-M1>"
    linux/arm64: "sha256:<manifest-M2>"
  state: quarantined
  reason: signing-identity-compromise
  incidentId: INC-EXAMPLE
  decidedBy: security-incident-commander
  decidedAt: "<RFC3339>"
  appliesTo:
    - production-deploy
    - promotion
  retainForEvidence: true
~~~

Mọi giá trị `<...>` và incident ID trong ví dụ đều hư cấu. Ghi rõ policy source và effective time; không coi trường `quarantined` trong một YAML catalog là cơ chế enforcement nếu admission/registry chưa sử dụng nó.

## 6. Hai mô hình ký image phổ biến

### 6.1. Ký bằng khóa dài hạn (key-based)

~~~text
Private key (KMS/HSM/key file)
   -> ký payload/digest
   -> signature OCI artifact hoặc bundle
Public key/trust store
   -> verify và kiểm tra key ID/scope
~~~

**Ưu điểm:** Có thể vận hành offline; dễ xác định key ID và trust root; phù hợp một số quy trình kiểm soát enterprise. **Rủi ro:** Private key tồn tại lâu có thể bị leak, bị copy, lạm dụng hoặc KMS signing API bị truy cập trái phép. Một khóa dùng chung cho mọi ứng dụng làm tăng blast radius.

### 6.2. Ký bằng chứng thư danh tính ngắn hạn (keyless)

Trong hệ sinh thái Sigstore, một luồng thường dùng:

~~~text
Trusted workload identity/OIDC token
   -> CA/service xác thực identity và cấp certificate ngắn hạn
   -> ký digest bằng ephemeral key
   -> lưu bundle/transparency log evidence theo profile
Verifier
   -> verify signature + certificate chain + identity + OIDC issuer
   -> kiểm tra thời điểm/signing evidence theo policy
~~~

**Ưu điểm:** Không phải quản trị private signing key dài hạn trong CI theo cách truyền thống. **Rủi ro:** Nếu attacker chiếm runner/CI workflow, OIDC token minting hoặc quyền phát hành job, attacker vẫn có thể ký bằng một identity **đúng về mật mã**. Keyless **không có nghĩa không cần quản lý tin cậy**.

### 6.3. Thay đổi cơ chế ký không xóa lịch sử

Một tổ chức có thể chuyển từ khóa tĩnh sang OIDC/keyless, hoặc từ signer v1 sang v2. Cần có:

- Inventory digests được ký bởi key/identity cũ.
- Policy chuyển tiếp chỉ áp dụng với artifact và thời điểm được kiểm chứng.
- Phân biệt “key cũ không được ký release mới” với “mọi image lịch sử được ký bởi key cũ đều phải từ chối”.
- Phương án xử lý rollback/archived releases và audit compliance.

Không tự động re-sign hàng loạt image cũ bằng identity mới trước khi điều tra nếu có nghi vấn khóa cũ đã bị dùng để ký artifact độc hại.

## 7. Trust policy: root of trust là quyền lực có thật

### 7.1. Những điều policy phải ràng buộc

~~~text
Allowed registry/repository
Allowed image digest or release channel
Allowed signer public key IDs OR certificate identities
Allowed OIDC issuer and workflow/source identity
Allowed builder/provenance rules
Required signatures/attestations/SBOM
Current deny/quarantine list
Evidence validity and time policy
Environment-specific policy version
~~~

**Không chỉ kiểm tra “chữ ký được tạo bởi một tài khoản thuộc org”.** Kẻ tấn công có thể lợi dụng workflow test hoặc fork/branch có quyền OIDC nếu policy chỉ match organization rộng. Với production, ràng buộc trusted release workflow/ref/repo/environment và builder identity theo dữ liệu thực của certificate/provenance.

### 7.2. Ví dụ policy intent

~~~yaml
# Pseudocode, KHÔNG phải chính sách Cosign/Notation/Kyverno áp dụng trực tiếp.
imageVerification:
  registry: registry.example.invalid
  repositories:
    - team/orders-api
  require:
    digestPinned: true
    signatureValid: true
    signerIdentity:
      oidcIssuer: https://token.actions.githubusercontent.com
      certificateIdentity: "https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main"
    provenanceBoundToDigest: true
    sbomPresent: true
    notOnQuarantineList: true
  onMissingEvidence: DENY
  onVerifierUnavailable: DENY_NEW_PRODUCTION_ADMISSIONS
  policyOwner: platform-security
~~~

Policy này minh họa điều kiện logic; tên issuer/workflow chỉ là ví dụ, certificate identity thực tế phụ thuộc nền tảng và profile ký. **Không hứa rằng mọi admission controller hỗ trợ mọi trường trên**; phải ánh xạ sang API chính xác và kiểm thử trên môi trường sandbox.

### 7.3. Bảo vệ quyền sửa trust store

Kẻ tấn công không cần ăn cắp signing key nếu có thể **thêm public key của mình vào trust store** hoặc đổi policy để chấp nhận identity giả. Hạn chế:

- Quyền chỉnh policy/trust roots riêng với quyền build/push.
- GitOps hoặc versioned policy với review nhiều người đối với thay đổi rủi ro cao.
- Signed policy/config khi hệ thống hỗ trợ.
- Audit ai đã thêm/xóa root/signer rule, tại thời điểm nào.
- Runtime validation rằng admission controller đã nhận policy version mới.
- Break-glass có phạm vi/hạn dùng, không để wildcard vĩnh viễn.

### 7.4. Trust roots cũng có vòng đời

Root/intermediate CA, TUF metadata, keyless signing CA, Notation trust store hoặc public verification keys có thể được rotate theo nhà cung cấp. Một verification failure có thể do policy cập nhật chậm, certificate chain không phù hợp hoặc artifact bị sửa. **Không tắt xác minh chữ ký** để vượt lỗi rotation; cần phân biệt infrastructure trust-root update hợp lệ với incident compromise và làm theo tài liệu provider/version đang sử dụng.

## 8. Điều tra sự cố khóa ký bị lộ

### 8.1. Dấu hiệu đáng chú ý

- Private key PEM hoặc token dùng KMS signing API xuất hiện trong public CI log/artifact.
- KMS/HSM audit có các lần `Sign` ngoài lịch hoặc từ principal/region lạ.
- Registry có image digests mới được ký bằng key nhưng không có approved release.
- CI build bị chạy trên workflow/runner không tin cậy.
- Signatures trỏ tới digest không có provenance hoặc source commit được duyệt.
- Token/service principal có quyền signing được cấp quá rộng sau khi policy drift.

### 8.2. Phân biệt **key material leak** và **signing authorization compromise**

| Tình huống | Attacker có gì? | Tác động |
|---|---|---|
| Copy được private PEM key | Key material, có thể ký ở nơi khác | Không thể tin các chữ ký mới theo key ấy nếu chưa xác định phạm vi |
| Truy cập KMS `Sign` API | Có thể ký dù không trích xuất private key | Cần revoke IAM/sign permissions, audit KMS operations |
| Chiếm token của signing bot | Có thể điều khiển signer/workflow | Cần revoke token, cô lập job và kiểm tra signer access |
| Chỉ có public verification key | Về nguyên tắc không ký được nếu private key an toàn | Không xem public key publication là compromise |
| Đổi trust store thêm key mới | Verifier có thể chấp nhận signer không được phép | Policy compromise, cần rollback trust roots và audit |

### 8.3. Bốn dữ kiện cần thu ngay

1. **Key identity:** key ID/fingerprint/KMS URI hoặc certificate identity, issuer và trust policy.
2. **Exposure window:** thời điểm sớm nhất key có thể bị lộ đến thời điểm revoke/containment có chứng cứ.
3. **Signing audit:** người/workflow dùng key, timestamps, requested digest/payload, KMS logs và registry artifacts.
4. **Deployment blast radius:** artifact digests được ký, tags, clusters, running Pods, rollback candidates và customer distribution.

Nếu chưa biết thời điểm sớm nhất, đánh dấu `UNKNOWN_START` và áp phạm vi điều tra bảo thủ; không tự bịa một mốc đẹp để giảm impact.

## 9. Quy trình containment cho key-based signer

### 9.1. Các bước cần phối hợp

1. **Declare incident:** Ghi owner/incident commander, mức nghiêm trọng và source evidence.
2. **Freeze affected signing/promotion:** Tạm dừng phát hành qua signer nghi vấn; không tự động chặn mọi workload đang chạy khi chưa đánh giá availability.
3. **Prevent further misuse:** Disable/revoke private key khi cơ chế hỗ trợ, cắt KMS `Sign` permissions, revoke tokens, cô lập runner.
4. **Preserve evidence:** Lưu audit/signing requests, registry manifests/signatures/SBOM/provenance, chính sách trust trước/sau và snapshot thời gian.
5. **Scope inventory:** Tìm tất cả image digests signed by compromised key và các release có liên quan.
6. **Assess trust:** Xem window trước/sau compromise; kiểm tra provenance/attestation độc lập, source và approvals.
7. **Rotate & recover:** Tạo key/identity mới trong KMS/HSM hoặc quy trình được bảo vệ, cập nhật policy/verification roots có kiểm soát.
8. **Revalidate releases:** Rebuild/reissue từ trusted source khi cần; không re-sign image nghi vấn chỉ để làm cho signature “xanh”.
9. **Resume safely:** Test allow/deny, canary admission, verify runtime workloads và giám sát signing anomalies.

### 9.2. Không chỉ xóa private key khỏi ổ đĩa

Nếu attacker đã sao chép private key, xóa file gốc **không hủy bản copy**. Cần ngừng tin key ID/identity theo verifier policy khi thích hợp, hoặc chỉ chấp nhận bằng chứng lịch sử với điều kiện time/source độc lập và được review.

### 9.3. Tại sao revoke KMS permission chưa đủ?

Ngăn principal gọi `kms:Sign`/`Sign` mới có thể cắt đường lạm dụng **nếu private key không rời KMS**. Nhưng các chữ ký đã tạo có thể còn tồn tại trong registry và tiếp tục verify bằng public key. Cần **đổi chính sách tin cậy và/hoặc quarantine digests** theo kết luận incident.

### 9.4. Quy tắc xử lý image lịch sử

| Loại artifact | Bằng chứng | Hành động tham khảo |
|---|---|---|
| Được ký trước window, provenance/approval độc lập hợp lệ | Có audit timestamp đáng tin | Có thể xem xét giữ trong controlled rollback với exception |
| Ký trong window, thiếu evidence độc lập | Không rõ do ai tạo | Quarantine/deny promotion cho tới khi xác minh |
| Ký sau thời điểm key leak nhưng trước revoke | Risk cao về giả mạo | Ưu tiên điều tra, deny new deployment nếu không có chứng cứ |
| Digest được xác nhận độc hại | Artifact và blast radius rõ | Chặn và thay thế workload; giữ forensics |
| Release mới từ trusted signer sau incident | Source/build/provenance mới đã kiểm tra | Cho phép theo release gate hiện hành |

**Lưu ý:** Timestamp của file hoặc metadata do attacker có thể chỉnh sửa **không đủ** để kết luận một chữ ký có trước compromise. Cần nguồn timestamp/log độc lập và quy tắc trust đã được duyệt.

## 10. Rotation: khóa mới, policy mới và bằng chứng cũ

### 10.1. Rotation thường kỳ khác emergency rotation

| Tiêu chí | Rotation theo lịch | Rotation vì compromise |
|---|---|---|
| Mục tiêu | Giảm tuổi key, tuân thủ chính sách | Chặn khả năng ký trái phép và đánh giá lại niềm tin |
| Key cũ | Có thể cho verify lịch sử theo policy | Có thể phải deny ngay hoặc chỉ tin theo điều kiện thời gian có evidence |
| Thời điểm chuyển | Chuẩn bị trước, có thể overlap có kiểm soát | Containment nhanh, scope rủi ro chưa rõ |
| Signer mới | Được provision trước cutover | Phải được tạo trên môi trường xác minh không bị chiếm |
| Artifacts cũ | Không bắt buộc rebuild nếu vẫn đáng tin | Có thể cần rebuild/release lại thay vì re-sign |
| Admission | Staged rollout, test compatibility | Emergency deny/trust update và reconciliation runtime |

### 10.2. Quy trình key-based rotation có kiểm soát

1. Tạo key pair mới trong KMS/HSM hoặc phương án được phê duyệt. Chỉ người/identity cần thiết có quyền `Sign`.
2. Ghi key ID, signer owner, scope repositories, môi trường và ngày bắt đầu dùng.
3. Cập nhật trust policy để **cho phép key mới** tại đúng repository/release channel.
4. Test signer mới trên image **sandbox digest** và kiểm tra verifier chấp nhận.
5. Test một image không được ký/key không được duyệt bị từ chối.
6. Đổi trusted release CI sang key mới, tách build job khỏi signer identity.
7. Cắt quyền `Sign` trên key cũ, thu hồi credential liên quan, theo dõi các signing requests bất thường.
8. Xác định quy tắc verify artifacts được ký trước cutover, retention và rollback window.
9. Xóa key cũ khỏi danh sách được dùng **để ký mới**; với emergency compromise có thể phải **deny trust** sớm hơn.
10. Audit và ghi policy version, timestamps, approval, kết quả canary, inventory digests.

### 10.3. Sai lầm khi “xoay khóa bằng cách ghi đè tên file”

Nếu CI sử dụng `/keys/release.pem` nhưng đường dẫn này âm thầm được thay bằng key mới:

- Verifier có thể vẫn giữ public key cũ và đột ngột từ chối release mới.
- Audit thiếu key version/fingerprint và mốc cutover.
- Artifacts cũ không còn tìm được đúng public key.
- Script có thể vẫn đọc bản cache private key cũ.

Hãy gắn key ID/version và record các public key cần verify trong giai đoạn chuyển tiếp thay vì chỉ tin tên file cố định.

### 10.4. Không đưa public key cũ ra khỏi trust một cách mù quáng

Xóa public key khỏi verifier ngay khi rotation bình thường có thể làm rollback image lịch sử thất bại. Ngược lại, giữ key bị compromise trong trust vô hạn tạo đường chấp nhận image giả. Cần hai quyết định khác nhau:

- `May sign new releases?` — thường **No** cho key cũ.
- `May verify historical releases?` — có thể **Conditional** chỉ với digest đã được catalog, bằng chứng độc lập, thời điểm đáng tin và approver.

Policy không hỗ trợ time-scoped/granular trust thì có thể cần **quarantine/rebuild/re-sign sau khi điều tra**, hoặc tạo allowlist digest lịch sử đã thẩm định thay vì tin lại key cũ cho mọi image.

## 11. Keyless: sự cố danh tính CI và OIDC issuer

### 11.1. Ví dụ lạm dụng release workflow

Một tổ chức dùng keyless signing trên CI. Admission tin certificate identity:

~~~text
https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main
~~~

và issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

Nếu attacker kiểm soát code/workflow chạy trên `main` hoặc lấy khả năng mint token dưới identity trusted, họ có thể tạo chữ ký có certificate identity hợp lệ. **Certificate chain đúng không phân biệt job hợp lệ với job đã bị chiếm**.

### 11.2. Dữ kiện cần điều tra

| Dữ kiện | Câu hỏi |
|---|---|
| OIDC issuer | Token được cấp bởi nhà cung cấp identity nào? |
| Certificate identity/SAN | Workflow/service nào được nêu trong certificate? |
| Source repository/ref | Workflow có chạy từ repository/branch/tag được duyệt? |
| CI run ID & environment | Job có approval/reusable workflow protected environment không? |
| Builder identity | Đúng builder tin cậy hay runner ngoài phạm vi? |
| Trigger/event | `push` trusted hay `pull_request_target`/untrusted code bị lạm dụng? |
| Permissions | Workflow có được phép ghi release registry và phát OIDC token không? |
| Certificate/log evidence | Có bundle/signature/timestamp/inclusion proof đáng tin không? |
| Target digest | Image nào được ký/đã deploy theo từng platform? |

Không giả định mọi trường trên đều xuất hiện trong certificate; một số chỉ có trong CI provenance/audit. Chính sách phải chỉ dựa vào claims **thật sự có và đã verify**, không dựa vào text do image developer tự ghi.

### 11.3. Containment cho signer identity

1. Pause compromised workflow/release pipeline và loại bỏ khả năng mint OIDC trong job không được tin.
2. Cô lập runner, thu hồi CI tokens/registry credentials liên quan.
3. Tạm từ chối signer identity/workflow bị ảnh hưởng cho **new production admissions** theo policy.
4. Tìm mọi signature/provenance phát hành từ identity trong compromise window.
5. Đối chiếu source commits, approvals, CI runs và artifact digests với trusted records.
6. Khôi phục workflow từ revision được thẩm định, hạn chế workflow editing và PR permissions.
7. Cập nhật identity restrictions, canary signing/verification và rollout trust policy.
8. Quarantine digests nghi vấn, thay các workloads đã được deploy, tiếp tục giám sát.

**Không thể “rotate OIDC certificate” theo nghĩa thay một private key chung** nếu attacker chiếm quyền chạy workflow được phép. Phải **phục hồi quyền kiểm soát danh tính và điều kiện cấp token**, không chỉ đổi một khóa.

### 11.4. Policy identity quá rộng

**Yếu:** Tin mọi chứng thư do một issuer chung cấp, hoặc mọi GitHub workflow của một organization.

**Mạnh hơn:** Pin đúng issuer, repository, release workflow identity, protected ref/environment, approved builder và source revision trong provenance khi hệ thống hỗ trợ.

Nếu phiên bản certificate profile không ghi được branch/environment, cần điều kiện độc lập từ verified provenance hoặc trusted CI access controls; đừng suy từ tên tag image.

## 12. Transparency log, timestamp và hiệu lực chữ ký lịch sử

### 12.1. Log minh bạch giúp phát hiện, không tự chặn

Trong mô hình Sigstore, Rekor hoặc transparency log tương đương có thể lưu evidence để người khác phát hiện những chữ ký không mong đợi và kiểm chứng tính nhất quán của log. Nó hỗ trợ:

- Tìm signatures phát sinh ngoài lịch.
- Liên kết identity/certificate với artifacts đã ký trong giới hạn dữ liệu được công bố.
- Audit và phát hiện hành vi ký bất thường.
- Xác minh evidence về sự tồn tại/bao gồm trong log theo cơ chế và profile của công cụ.

Nhưng **inclusion trong log không chứng minh image lành tính, signer không bị compromise hay policy chấp nhận digest**.

### 12.2. Ngày hết hạn certificate và thời điểm ký

Certificate ngắn hạn có thể hết hạn sau khi image được ký. Tùy signing profile, verifier có thể tiếp tục chấp nhận chữ ký lịch sử nếu có **trusted timestamp/transparency evidence** chứng minh việc ký xảy ra trong validity window và policy cho phép. Không được coi “certificate expired” mặc nhiên là compromise; cũng không được dùng timestamp do client tự khai để bypass expiry.

### 12.3. Điều gì làm một bằng chứng thời gian có giá trị?

| Bằng chứng | Hạn chế cần ghi |
|---|---|
| Filesystem `mtime` của signature | Người có quyền ghi có thể chỉnh |
| Timestamp từ CI log | Phụ thuộc integrity và identity của log source |
| Signed timestamp từ TSA/verification bundle theo profile | Cần tin timestamp authority, verify cryptographic proof |
| Transparency log inclusion evidence | Cần verify log proof/checkpoints và ý nghĩa của integrated time theo profile |
| Registry push timestamp | Cho biết thời điểm artifact tới registry, không nhất thiết thời điểm ký |

Kết luận “ký trước khi key bị lộ” cần nguồn timestamp có độ tin cậy phù hợp và **cửa sổ compromise đã được điều tra**, không dựa riêng vào chuỗi timestamp do signer cung cấp.

### 12.4. Revocation không tự xảy ra ở mọi offline verifier

Với public-key signing, chữ ký tồn tại có thể vẫn verify cryptographically dù key signing bị disable. Với keyless certificate, verifier offline cũng không tự biết một workflow identity vừa bị đình chỉ trừ khi trust policy/deny data/updated roots được phân phối.

**Cần có kênh cập nhật trust state** và policy:

- Key/identity denylist hoặc policy version.
- Quarantine digest catalog.
- Cập nhật trust roots và certificate/revocation handling theo profile được hỗ trợ.
- Thời hạn tối đa cho cache policy trong admission/verifiers.
- Fail-closed cho new production admissions khi không có trust state đủ mới.

### 12.5. TUF và trust-root rotations

Các hệ thống sử dụng TUF hoặc framework quản trị trust metadata tương tự bảo vệ việc cập nhật root/targets thông qua chữ ký và các quy tắc threshold/expiry. **TUF không tự quyết định workload image nào nên chạy**, mà hỗ trợ phân phối trust metadata an toàn. Khi trust-root compromise, phải áp quy trình recovery của ecosystem có threshold/rotation, không chỉ thay một đường dẫn CA file.

## 13. Công cụ kiểm chứng: ví dụ Cosign an toàn

### 13.1. Xác minh chữ ký theo public key

Trên máy/runner lab có Cosign được duyệt, image digest đã xác định và public verification key **lấy từ nguồn trusted ngoài image**:

~~~bash
# Thay giá trị REPLACE... bằng digest thật của image được phép kiểm tra.
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

# Public key đã được xác minh nguồn và gắn với policy của repository.
cosign version
cosign verify --key ./trusted-release-signing.pub "$IMAGE_REF"
~~~

`cosign verify` chỉ chứng minh những điều phù hợp với phương thức key-based và các policy/cấu hình thực tế. Nếu key bị nghi compromise, một output cryptographic verify thành công **không được coi là release approval**.

**Điều kiện:** Phải có quyền đọc image/signature artifacts và cấu hình trust key đúng. Cú pháp/behavior theo phiên bản Cosign và OCI registry có thể thay đổi, nhất là cách lấy signature/referrer; kiểm tra `cosign verify --help` và docs phiên bản production.

### 13.2. Xác minh keyless với identity bị giới hạn

~~~bash
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify \
  --certificate-identity 'https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  "$IMAGE_REF"
~~~

Ví dụ identity chỉ minh họa quy tắc **pin đầy đủ**; bản ghi certificate thực tế của workflow cần được đọc và đối chiếu. Tùy phiên bản, trust root/bundle/log behavior cần các tham số và cơ chế kiểm chứng bổ sung.

### 13.3. Kiểm tra bằng chứng, không chỉ exit code

Một lần verify đạt ở CLI cần ghi:

~~~text
subject:      registry/repository@sha256:<digest>
platform:     <index or manifest, scope verified>
method:       key-based | keyless
signer:       <key ID or certificate identity>
issuer:       <verified OIDC issuer if keyless>
trustRoot:    <trusted root/key policy version>
evidence:     <signature/certificate/bundle/log reference>
toolVersion:  <cosign version>
policy:       <release policy version>
decisionAt:   <RFC3339>
decision:     ALLOW | DENY | INVESTIGATE
~~~

Không log private keys/tokens. Nếu công cụ chỉ verify signature mà chưa biết current quarantine, policy decision phải **đánh giá thêm denylist và release eligibility** ở bước khác.

### 13.4. Negative tests bắt buộc

Không đủ khi chỉ verify image được phép. Phải thử:

- Image không ký -> deny.
- Image ký bằng key lạ -> deny.
- Identity issuer đúng nhưng subject/workflow khác -> deny.
- Signature valid nhưng subject digest khác -> deny.
- Digest thuộc quarantine list -> deny.
- Trusted signer bị disabled trong policy -> deny dù crypto signature còn valid.
- Verifier không truy cập được policy trust state trong production -> không tự allow.

Mọi bài test được thực hiện trên sandbox, không đổi production images hoặc ngắt workload để thử.

## 14. Notation, Notary và chính sách tin cậy theo profile

**Notation/Notary Project** là một hệ sinh thái khác để ký và xác minh OCI artifacts, có trust store/trust policy và có thể dùng plugin/certificates theo cấu hình. Các lệnh CLI/format khác Cosign:

~~~bash
# Chỉ tham khảo read-only; cần cài Notation và trust policy chính xác.
notation version
notation verify registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

### 14.1. Trust policy phải được kiểm thử cho subject signer

Ví dụ chính sách có thể ràng buộc trust store/certificate authorities, signer identities, registry scope và verification level. Không sao chép cú pháp Cosign vào Notation; đọc docs của phiên bản đang cài và tạo sandbox policy/trust store.

### 14.2. Khi CA/signing certificate mất tin cậy

1. Xác định certificate issuer, chain, key identity và affected artifacts.
2. Kiểm tra cơ chế certificate revocation/CRL/OCSP nếu profile được dùng hỗ trợ và tổ chức triển khai.
3. Cập nhật trust store/policy và phân phối tới tất cả verifiers.
4. Kiểm tra behavior offline và khi revocation data không truy cập được.
5. Xác minh image cũ theo policy thời gian/incident window; không chỉ xem CA còn trong trust store hay không.

**Cẩn trọng:** Tính năng kiểm tra thu hồi, thứ tự xử lý certificates, định nghĩa trust level và cách lưu signatures phụ thuộc phiên bản/plugin/profile. Không mặc nhiên cho rằng tất cả Notation deployments kiểm tra online revocation theo cùng một cách.

### 14.3. So sánh hai hướng tiếp cận

| Đặc điểm | Cosign/Sigstore | Notation/Notary Project |
|---|---|---|
| Mô hình identity điển hình | Public key hoặc keyless OIDC/certificates | X.509 signatures và trust stores/policies/plugins |
| OCI signature storage | Theo tool/registry và OCI artifacts/referrers | OCI signature artifacts/referrers theo hỗ trợ |
| Trust policy | Public key IDs, certificate identity, issuer, policy integration | Trust store/CA, signer identities, verification policy |
| Khi compromise | Thay signer trust/identity policy, artifact denylist và kiểm tra history | Thay trust policy/CA/revocation controls, artifact denylist và history |
| Đường triển khai | CI, registry, admission theo integration | CI, registry, admission theo integration |

Không kết luận một hệ “an toàn hơn tuyệt đối” chỉ từ tên công cụ; cấu hình trust, quản trị key, signer isolation, cập nhật verifier và runtime enforcement mới quyết định mức bảo vệ.

## 15. Khi identity hợp lệ bị chiếm: điều tra pipeline thay vì chỉ chữ ký

Một attacker có thể sửa `release.yml`, thay dependency trong build, khai thác repository permission hoặc lạm dụng runner secrets. Release vẫn được ký theo chính sách cũ vì signer hợp lệ.

### 15.1. Nguồn chứng cứ cần đối chiếu

| Lớp | Evidence |
|---|---|
| Source | Commit/revision, branch protection, CODEOWNERS/reviews, signed commits nếu policy yêu cầu |
| CI | Workflow definition revision, run ID, actor/trigger, approvals, runner identity |
| Materials | Base image digest, dependencies, build inputs và SBOM |
| Builder | Provenance, builder ID, environment, runner image/version |
| Signing | Key ID/cert identity, timestamp/bundle, KMS/issuer audit |
| Registry | Push/retag events, index/manifest digests, signature/referrer writes |
| Runtime | Pod/container imageID, deployments, namespace, environment, owner |

**Đừng chỉ xem source commit:** Một CI runner/registry credential bị chiếm có thể ký artifact không khớp commit được duyệt hoặc chèn package ngoài lockfile. Provenance phải được tạo bởi trusted builder và được verify bằng policy, không tin metadata do artifact tự khai.

### 15.2. Quy trình phục hồi release identity

1. Disable workflow đã bị chiếm.
2. Điều tra và thu hồi workflow permissions, CI/OIDC configuration, registry write identities và KMS signing grants.
3. Khôi phục source/workflow definitions từ revision được kiểm chứng.
4. Xây builder environment mới sạch, rotate access secrets, đối chiếu base image digests.
5. Rebuild image theo trusted pipeline, phát SBOM/provenance/signature mới.
6. Verify artifact bằng policy cập nhật, thử signer hợp lệ và signer bị chặn.
7. Promotion và deploy canary; quan sát runtime và audit.
8. Rà soát artifacts do workflow cũ đã ký trong compromise window.

**Không nên chỉ re-sign image A** nếu A được tạo từ một builder đã bị chiếm: chữ ký mới chỉ xác nhận một identity mới đã ký bytes A, không sửa provenance hoặc malware bên trong.

## 16. Thu hồi image: soft deny, quarantine, hard removal

### 16.1. “Thu hồi” là quyết định vận hành nhiều tầng

| Tầng | Hành động | Hạn chế |
|---|---|---|
| Release catalog | Đánh dấu digest bị thu hồi/quarantine | Không enforce nếu deployment/admission bỏ qua catalog |
| CI/promotion | Chặn promote/re-tag artifact | Không làm Pod đang chạy dừng |
| Registry access | Chặn pull hoặc giới hạn repo theo capability | Node cache/previously pulled bytes vẫn tồn tại |
| Admission control | Deny new Pod create/update dùng digest | Không tự retroactively kill existing Pods |
| Runtime response | Patch/redeploy/scale/isolate/delete Pod theo incident plan | Có thể ảnh hưởng availability, cần rollout safety |
| Retention/delete | Gỡ tag, xóa manifest/blob nếu được duyệt | Có thể phá rollback và bằng chứng forensic |
| Audit/customer notice | Thông báo affected digests và hướng thay | Phải đúng phạm vi và giữ tracking |

**“Image revoked” không phải một cờ chuẩn OCI duy nhất mà mọi registry/kubelet đều tự thực thi.** Tổ chức phải thiết kế danh sách deny/quarantine và tích hợp nó với các điểm enforce cụ thể.

### 16.2. Mẫu trạng thái

~~~text
BUILT -> SCANNED -> SIGNED -> APPROVED -> DEPLOYED
                    |          |           |
                    +----------+-----------+-> QUARANTINED
                                                  |
                                                  v
                                            REMEDIATING
                                                  |
                                                  v
                                      REPLACED / RETIRED
~~~

Trạng thái có thể khác nhau theo release channel. Một digest vẫn nằm trong registry vì forensic retention nhưng không được deploy. Không nhầm `stored` và `allowed`.

### 16.3. “Remove from registry” là bước cuối có điều kiện

Khi có sự cố image độc hại, xóa ngay bytes có thể làm mất forensic evidence, gây lỗi rollback hoặc ảnh hưởng nhà vận hành đang dùng image. Thường nên:

1. Deny promotion/deployment theo digest.
2. Preserve manifest/index/SBOM/signature/provenance/logs và evidence cần thiết trong kho hạn chế quyền.
3. Tìm running workloads và mirror/distribution locations.
4. Phát hành replacement digest đã được verify và rollout.
5. Quyết định retention, tag removal, GC và customer notification theo policy.

Trong tình huống active exploitation cần containment khẩn, incident commander có thể ưu tiên cô lập workload trước; không xem quy trình này như một thứ tự bắt buộc cho mọi sự cố.

## 17. Signed but revoked: danh sách deny phải thắng chữ ký

Một image A có chữ ký từ key tin cậy, SBOM, provenance đầy đủ và đã từng chạy production. Sau đó phát hiện A chứa malware hoặc credential rò rỉ. Signature vẫn valid.

~~~text
image digest A:
  signature cryptographic verification = PASS
  signer identity policy = PASS
  provenance format = PASS
  security disposition = QUARANTINED
  deploy eligibility = DENY
~~~

**Bắt buộc:** Quyết định **current eligibility** phải được đánh giá sau verify, trước promote/admit. Một allowlist key/identity không được override digest denylist.

### 17.1. Deny theo digest cần normalization

- Resolve tag sang OCI digest trước khi quyết định.
- Xác định index digest và platform manifests.
- Xác định image digest có bị copy/mirror/thay manifest representation hay không.
- Tìm aliases/tags trỏ cùng digest và repository khác đang lưu bytes tương đương.
- Bảo vệ denylist như security policy; có owner/approval/version/expiry và audit.

Không dùng tên tag `stable` làm deny key duy nhất; người dùng có thể pull digest cũ bằng một tag khác.

### 17.2. Allowlist lịch sử có điều kiện

Trong sự cố key compromise, đội có thể cần cho phép một số digest đã xác minh trước compromise để rollback. Khi đó:

~~~yaml
# Pseudocode policy exception, không phải admission API.
allowHistorical:
  digest: "sha256:<known-verified-digest>"
  platform: linux/amd64
  environment: recovery-only
  justification: independently-verified-provenance
  approvedBy: incident-commander
  expiresAt: "<RFC3339>"
  requires:
    - validated-origin
    - no-quarantine
    - runtime-monitoring
~~~

**Không khôi phục tin cậy toàn bộ signer bị lộ** chỉ vì có vài image lịch sử đáng tin; allow scoped digest sau khi thẩm định kỹ và xác định nguy cơ residual.

## 18. OCI referrers, SBOM và provenance khi thu hồi

### 18.1. Một digest có nhiều artifact liên quan

~~~text
registry.example.invalid/team/orders-api@sha256:<A>
    ├── Signature Sig1 (signer old-key)
    ├── Signature Sig2 (signer second-key)
    ├── SPDX/CycloneDX SBOM (subject A)
    ├── SLSA/in-toto provenance (subject A)
    └── Vulnerability assessment / release metadata
~~~

Đó là quan hệ logic, **không mặc định tất cả tồn tại như OCI referrers** trên mọi registry hoặc tool. Một bản copy image có thể giữ hoặc không giữ attachments tùy công cụ; cần kiểm tra thực tế.

### 18.2. Hành động khi signer bị thu hồi

1. Tìm signatures/attestations gắn signer ID/identity đó.
2. Đánh giá từng subject digest và thời điểm.
3. Kiểm tra các attestation độc lập còn đáng tin không.
4. Cập nhật verification policy để signer cũ không được chấp nhận cho phạm vi mới.
5. Chặn digests chưa xác minh qua quarantine list.
6. Giữ signatures cũ ở evidence store để điều tra, không cần xóa tất cả ngay.
7. Phát hành signatures/provenance mới **chỉ sau khi artifact đã được tái thẩm định**.

### 18.3. SBOM không chứng minh signer tin cậy

SBOM nêu thành phần, nhưng nếu được tạo bởi pipeline đã bị chiếm, nó có thể thiếu package hoặc khai báo sai. Khi signing/build compromise, cần kiểm tra provenance/binary scan/independent SBOM generator nếu cần, chứ không chỉ tin vào SBOM cũ vì có chữ ký.

### 18.4. Thu hồi một attestation nhưng giữ image

Không phải lúc nào image cũng cần bị loại bỏ. Nếu chỉ một SBOM attestation sai nhưng bytes image vẫn được xác minh từ nguồn độc lập, tổ chức có thể phát hành SBOM mới cho **cùng digest**, thu hồi sự tin cậy với attestation cũ và giữ image sau review. Quyết định này khác với trường hợp image bị compromise và cần rebuild.

## 19. Kubernetes admission: chặn image mới và nhận diện image đang chạy

### 19.1. Admission kiểm soát yêu cầu tạo hoặc cập nhật theo cấu hình

Một admission controller hoặc policy integration như Sigstore policy-controller, Kyverno và các cơ chế tương đương có thể kiểm tra image signatures/attestations, digest, signer identity hoặc denylist trước khi cho một Pod/workload được tạo/cập nhật.

**Tuy nhiên:** Kubernetes **không tự verify tất cả Cosign/Notation signatures chỉ vì image có chữ ký**. Phải triển khai controller/policy đúng phiên bản, cấu hình trust roots, admission scope, exclusion, failurePolicy và khả năng truy cập registry/evidence.

### 19.2. Ma trận thời điểm quyết định

| Sự kiện | Admission policy có cơ hội kiểm tra? | Điều cần bổ sung |
|---|---|---|
| Tạo Pod mới với digest A | Có, nếu policy/controller áp dụng request | Verify signature/trust/digest/denylist |
| Cập nhật Deployment template | Có thể tại Deployment admission; Pod mới cũng có thể qua Pod admission | Kiểm tra enforcement coverage cho cả hai |
| Pod đã chạy khi key bị lộ | **Không tự kiểm tra lại** chỉ vì policy vừa đổi | Runtime inventory, controller reconcile, incident action |
| Pod restart/reschedule sau policy đổi | Pod mới có thể bị kiểm tra | Đảm bảo policy không exclude namespace/controller |
| Image đã nằm trên node cache | Admission vẫn kiểm tra theo cách policy triển khai, nhưng việc pull có thể không xảy ra | Đừng dựa registry auth log để kết luận image đã được verify |
| Registry/verifier tạm không truy cập được | Phụ thuộc failure policy và cache | Fail closed cho new prod admissions, runbook outage |

**Không dùng admission deny mới làm bằng chứng toàn bộ Pod cũ đã bị thay.**

### 19.3. Policy ví dụ logic (không phải manifest)

~~~yaml
# Pseudocode: phải chuyển đổi sang policy engine cụ thể và kiểm thử.
admission:
  target:
    namespaces: [production]
    workloadKinds: [Pod, Deployment, Job]
  imageRequirements:
    digestPinned: true
    signatureValid: true
    identityMatchesTrustedRelease: true
    provenanceMatchesImageDigest: true
    quarantineDigestCheck: true
  onUnknownTrustStatus: DENY
  onSignatureMissing: DENY
  onQuarantinedDigest: DENY
  onAdmissionServiceUnavailable: DENY_NEW_PROD_ADMISSIONS
  exceptions:
    requireOwner: true
    requireExpiry: true
    requireEvidence: true
~~~

Đây không phải cú pháp chính thức của Kyverno/Gatekeeper/policy-controller. Phải kiểm tra cách admission chain xử lý image references, mutating webhooks, digest resolution, timeout/failurePolicy, namespace exemptions, ephemeral containers và workloads được tạo từ controller.

### 19.4. Race condition khi tag mutable

Nếu admission verify `:stable` ở thời điểm A nhưng kubelet pull `:stable` sau khi tag đã trỏ B, policy có thể kiểm tra một artifact và runtime lấy artifact khác nếu không pin đúng digest ở mọi bước. Phương án:

1. Resolve tag thành digest bằng nguồn tin cậy trước admission/promotion.
2. Dùng immutable digest trong Pod spec hoặc mutating policy có validation chính xác.
3. Verify signature/provenance trên **digest được triển khai**.
4. Đối chiếu observed imageID của runtime và release record.

Không khẳng định một webhook kiểm tra tag name là đủ chống TOCTOU.

### 19.5. Cập nhật denylist phải tới mọi cluster

Khi quyết định deny digest A:

- Publish policy version có integrity và owner.
- Xác nhận mọi production cluster/admission controller đã nhận policy.
- Đánh dấu clusters chưa cập nhật là `NOT_PROTECTED/UNKNOWN`.
- Thử negative admission với artifact disposable đã ký nhưng bị quarantine.
- Giám sát stale policy cache/telemetry và lỗi tải trust roots.

**Denylist chỉ có hiệu lực ở nơi policy đã được triển khai và kiểm tra.**

## 20. Runtime response: thu hồi không tự dừng container

### 20.1. Năm lớp phải truy vết

~~~text
Revoked digest A
  -> Registry/release catalog
  -> OCI indexes / platform manifests / mirrors
  -> Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod specs
  -> Actual running container status/imageID
  -> Service exposure, secrets, network/IAM impact
~~~

Nếu image bị độc hại và đang chạy, cần xử lý **sự hiện diện của bytes ấy ở workload**, không chỉ chặn pull cho lần tiếp theo.

### 20.2. Kiểm kê chỉ đọc trên Kubernetes

Trên cluster/namespace được cấp phép:

~~~bash
# Lấy image references được khai báo; nên giới hạn namespace theo phạm vi.
kubectl -n demo get pods -o wide
kubectl -n demo get pods -o yaml

# Xem imageIDs do runtime báo cho application containers.
kubectl -n demo get pods \
  -o jsonpath='{range .items[*]}{.metadata.namespace}{"/"}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{": "}{.imageID}{"\n"}{end}{end}'
~~~

Đối với init containers và ephemeral containers, xem `status.initContainerStatuses` và `status.ephemeralContainerStatuses` khi có. Các imageIDs do CRI báo có thể có prefix/syntax khác; **đối chiếu index→manifest descriptors thay vì so chuỗi mù**.

### 20.3. Không chỉ xem Deployment spec

Một Deployment có thể đã chuyển image từ A sang B nhưng còn Pod cũ dùng A do rollout pending, node issues, PodDisruptionBudget hoặc readiness failures. Kiểm chứng:

1. Observed generation/rollout state theo controller.
2. Ready/available replicas và Pod lifecycle.
3. Actual imageIDs của containers.
4. Jobs/CronJobs/DaemonSets, sidecars và pods nằm ngoài label chọn.
5. Mirror repositories và rollback references còn trỏ A không.
6. Registry/CI pipeline có còn khả năng phát lại A không.

Chỉ đóng remediation khi **đúng phạm vi rủi ro đã hết A** hoặc có exception/containment được duyệt.

### 20.4. Containment có thể cần ưu tiên khác nhau

| Sự cố | Hành động tham khảo |
|---|---|
| Có malware đang exfiltrate dữ liệu | Incident commander có thể cô lập workload/network/IAM nhanh, bảo toàn chứng cứ |
| Key bị lộ nhưng chưa phát hiện image giả | Freeze signing/promotion, deny signer có rủi ro, audit affected digests và monitor |
| Image có CVE chưa có exploit và chưa được vá | Triage/mitigate theo exposure, xây release mới, hạn chế new deploy |
| Image rollback bị thu hồi nhưng không chạy | Chặn rollback/promotion, tìm replacement, giữ evidence/retention |
| Certificate hết hạn theo lịch | Review time evidence/trust root; không tự xóa tất cả running pods |

Không có một lệnh “revoke image” duy nhất thay thế threat assessment và rollout plan.

### 20.5. Registry pull denial không thu hồi cached images

Chặn pull ở registry có thể ngăn download mới nhưng node đã cache image có thể vẫn dùng được tùy pull policy/runtime. Nó cũng không làm container đang chạy tự stop. Muốn giảm ảnh hưởng cần **runtime/workload action** và verify theo imageID.

## 21. Khôi phục tin cậy sau compromise: không “ký lại cho xong”

### 21.1. Cần xác định thứ gì đã bị chiếm

- Nếu **chỉ signing key bị lộ** còn build artifacts được kiểm chứng độc lập, có thể thẩm định những digests lịch sử theo audit và trust policy đặc biệt.
- Nếu **CI builder/source workflow bị chiếm**, phải xem integrity của bytes image và provenance; thường cần rebuild từ trusted source/environment.
- Nếu **registry write token bị lộ**, attacker có thể thay tags/manifests hoặc push artifact mới; cần kiểm tra digests trước/sau và signatures/attestations.
- Nếu **trust store bị sửa**, có thể có nhiều “valid signatures” do policy bị nới; cần rollback policy và kiểm tra mọi releases trong window.
- Nếu **image bị thu hồi vì vulnerability** mà signer vẫn tin cậy, có thể vá dependencies/base, tạo image B và policy deny A, không nhất thiết rotate signer key.

### 21.2. Chuỗi phục hồi được khuyến nghị

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Contain signer/identity/promotion"]
    B --> C["Preserve evidence, define exposure window"]
    C --> D["Inventory artifacts and running workloads"]
    D --> E{"Source/build integrity trusted?"}
    E -->|"No/Unknown"| F["Rebuild from reviewed sources in clean builder"]
    E -->|"Yes, independently verified"| G["Review historical digest and evidence"]
    F --> H["New artifact digest + SBOM/provenance"]
    G --> H
    H --> I["Sign with recovered trusted identity"]
    I --> J["Verify policy, scan, negative tests"]
    J --> K["Controlled promotion + canary rollout"]
    K --> L["Verify observed imageID / response"]
    L --> M["Retire/quarantine compromised artifacts"]
    M --> N["Postmortem and monitor"]
~~~

Trong nhánh artifact cũ đã được thẩm định, có thể không cần rebuild nếu chính sách và rủi ro cho phép; sơ đồ gom về bước tạo bằng chứng release mới, không có nghĩa mọi trường hợp phải tạo **bytes mới**. Nếu giữ cùng digest A, phải ghi rõ re-attestation/re-sign decision và evidence hỗ trợ.

### 21.3. Clean builder không chỉ là runner được restart

Một môi trường build sạch cần xem:

1. Source revision và branch protections đã được review.
2. CI workflow definition/runner image và plugins không bị compromise.
3. Secrets/tokens/KMS grants bị lộ đã thu hồi.
4. Base image digests được verify, vulnerabilities được triage.
5. Dependency lockfiles và package repositories tin cậy.
6. Provenance builder identity/inputs được tạo từ trusted process.
7. Artifact signer mới chỉ nhận build digest được approve.

“Đã restart runner” **không chứng minh** root cause hay persistence bị loại bỏ.

### 21.4. Tránh re-sign một image độc hại bằng key mới

Nếu ký lại A trước khi xác minh nguồn/bytes, verifier mới sẽ thấy A như một release hợp lệ của signer mới. Điều đó **rửa danh tính artifact** chứ không chữa incident. Chỉ ký artifact đã được thẩm định độc lập theo pipeline hiện hành, và ghi rõ source/build/provenance.

## 22. Fail-open và fail-closed khi verifier hoặc registry sự cố

### 22.1. Chọn hành vi theo môi trường và rủi ro

| Điều kiện | Production new deployment | Dev/test sandbox |
|---|---|---|
| Signature không tồn tại | Deny (trừ exception được duyệt) | Có thể cảnh báo theo policy riêng |
| Signer identity không match | Deny | Deny hoặc thử nghiệm có isolate |
| Signer bị deny do compromise | Deny | Không mặc định cho phép |
| Image digest bị quarantine | Deny | Chỉ forensic sandbox được phép, không runtime thường |
| Verification service timeout | Thường fail-closed theo policy | Có thể audit-only nếu môi trường cô lập |
| Registry/referrer unavailable | Không khẳng định verified, block/retry | Có thể đánh giá offline bundle đáng tin |
| Trust policy cache quá cũ | Deny/alert khi vượt TTL policy | Ghi STALE, không gọi PASS |
| Certificate hết hạn nhưng có trusted historical signing-time evidence | Áp dụng signing profile và policy đã duyệt | Kiểm thử riêng, không bypass bằng cách bỏ certificate checks |

Đây là **khung đề xuất**, không phải một rule pháp lý chung. Lựa chọn fail-closed có thể gây outage khi signer service/trust store hỏng; phải có **break-glass có hạn** cho tình huống phục hồi khẩn nhưng không mở wildcard production vô thời hạn.

### 22.2. Break-glass phải nhỏ và có audit

~~~yaml
# Pseudocode, không phải manifest controller.
exception:
  environment: production
  subjectDigest: "sha256:<approved-emergency-digest>"
  scope:
    - namespace: emergency-recovery
  reason: recovery-while-trust-root-service-unavailable
  approvedBy: security-incident-commander
  expiresAt: "<UTC-expiry>"
  compensatingControls:
    - independent-digest-and-provenance-verification
    - restricted-network-egress
    - elevated-runtime-monitoring
  requirePostIncidentReview: true
~~~

Không biến `verify=false` hoặc `imagePolicy=allowAll` thành cách sửa lỗi mặc định. Nếu policy engine không hỗ trợ exception theo digest/namespace/time, cần phương án tách riêng và review residual risk thay vì giả định rule ở YAML sẽ được enforce.

### 22.3. Offline verification

Trong air-gapped environments, cần bundle/public keys/certificates/trust roots có nguồn và integrity được kiểm tra, policy version và denylist được cập nhật qua kênh được phê duyệt. Một verifier offline có thể xác minh cryptographic evidence nhưng **không biết signer hoặc digest vừa bị thu hồi** nếu chưa nhập dữ liệu mới. Vì vậy cần giám sát `trustStateAge`, timestamps và cơ chế chặn deployment khi vượt SLO.

### 22.4. Quản lý thời gian và clock skew

Certificate validity, signing timestamp và policy expiry phụ thuộc thời gian. Đồng hồ sai có thể gây false deny hoặc false allow. Ghi RFC3339 UTC, dùng nguồn time sync tin cậy, không chỉnh clock để bỏ qua expired certificate và không coi client-provided timestamp là signed timestamp.

## 23. Quan sát và cảnh báo sau khi trust thay đổi

### 23.1. Tín hiệu theo lớp

| Nguồn | Tín hiệu quan trọng |
|---|---|
| KMS/HSM | Signing requests bất thường, principal mới, thay grants, key disable/rotation |
| OIDC/CI | Unexpected workflow identity, trigger/ref, runner, failed approvals, token issuance |
| Transparency log | New signatures/certificates cho identity không dự kiến |
| Registry | Push/retag/delete ngoài release window, signature/SBOM artifact changes |
| Trust policy | Thay root/key/issuer/allowlist/denylist, policy rollout drift |
| CI release | Unsigned artifact promotion, signature/provenance mismatch |
| Admission | Denials do signer mới, signature thiếu, quarantined digest, timeout |
| Runtime inventory | Pods vẫn chạy digest revoked, digest không có release record |
| SBOM/CVE scan | Malware/advisory/secret leak khiến image cần thu hồi dù signer hợp lệ |

### 23.2. Alert phải dẫn tới owner

Ví dụ:

~~~text
ALERT: SIGNER_IDENTITY_UNEXPECTED
Signer: <certificate-identity>
Issuer: <verified-issuer>
Repository: registry.example.invalid/team/orders-api
Artifact digest: sha256:<digest>
Signing time evidence: <timestamp/bundle-reference>
Expected release workflow: <workflow-id>
Observed: mismatch
Owner: platform-security + release-team
Action: halt promotion, investigate CI run, quarantine if indicated
~~~

Không gửi bearer token, private key, signing secret hoặc nội dung sensitive artifact vào hệ alert có audience rộng. Dùng links tới evidence store có ACL.

### 23.3. Chỉ số để đo effectiveness

| SLI/SLO | Đo gì? |
|---|---|
| Time to disable compromised signer | Detection → credential/signing grant disabled |
| Time to update verifier trust | Decision → clusters nhận policy mới |
| Quarantine coverage | Phần trăm affected digest/index/platform aliases bị deny |
| Active affected workload count | Số Pod/Job/DaemonSet đang chạy revoked digest |
| Time to trusted rebuild | Incident → artifact mới có source/provenance độc lập |
| Time to verified rollout | Incident → toàn bộ workload scope chạy digest được duyệt |
| Unknown verification rate | Số request thiếu bằng chứng/policy state hợp lệ |
| Historical exception exposure | Digests cũ được phép tạm và ngày hết hạn |
| Signer scope drift | Principal/key/issuer được tin ngoài policy mong muốn |

Không tự đặt ngưỡng SLO cố định cho mọi tổ chức; gắn với threat model, quy mô cluster, khả năng build, availability và incident severity.

## 24. Runbook sự cố tổng hợp

### 24.1. Tình huống mẫu

Một KMS signing role của `orders-api` bị lạm dụng từ lúc chưa xác định. Registry có ba digest A, B, C được ký cùng key; image A và B đang chạy, C chưa deploy. Một tag production bị thay và hệ thống admission chưa kịp cập nhật policy.

### 24.2. Checklist theo thứ tự ưu tiên

1. **Xác nhận incident và phân vai:** Incident commander, Platform Security, IAM/KMS owner, CI owner, Registry owner, SRE, Service owner.
2. **Chặn đường phát hành mới:** Pause compromised signer, promote jobs và quyền ghi registry liên quan theo mức độ.
3. **Vô hiệu hóa khả năng ký tiếp:** Disable KMS `Sign` grants/credential bị chiếm và cô lập runner; ghi chính xác thời điểm.
4. **Giữ chứng cứ:** KMS audit, CI run logs, registry manifests/signatures, trust policy versions, time evidence và source revisions.
5. **Xác định exposure window:** Phân loại chắc chắn, có khả năng, chưa rõ; không đoán thời điểm bắt đầu.
6. **Tìm affected digests:** Kể cả aliases/tags, OCI indexes/manifests, mirrored repos, rollback candidates và OCI referrers.
7. **Cập nhật trust state:** Deny key/identity khi thích hợp, quarantine suspicious digests, rollout policy tới mọi cluster.
8. **Kiểm thử enforcement:** Valid signature từ compromised signer phải bị từ chối theo policy; image trusted mới vẫn được phép.
9. **Kiểm kê running workloads:** Pod/status imageID, init/sidecars, Jobs/CronJobs/DaemonSets, node/container runtime.
10. **Contain runtime:** Phân loại exposure, cô lập/scale down/rollout theo incident decision; không xóa đồng loạt khi chưa có kế hoạch availability/evidence.
11. **Khôi phục CI/builder:** Trusted revision, workflow identity, base images, KMS grants, signing policy, artifact repository.
12. **Phát hành replacement:** Rebuild/re-verify, SBOM, scan, provenance, chữ ký mới, admission canary và rollout theo digest.
13. **Xác minh:** Không còn workload dùng revoked digests trong scope hoặc có exception có hạn; kiểm tra registry/rollback paths.
14. **Hậu kiểm:** Root cause, time-to-detect, blast radius, policy drift, alert gaps, trust-root distribution và training.

### 24.3. Mẫu decision log

~~~text
Incident:            INC-EXAMPLE
Date/time:           <RFC3339>
Affected identity:   <KMS-key-ID-or-OIDC-identity>
Trust policy version:<version>
Compromise window:   <from> .. <to>, confidence: <level>
Affected digests:    <index/manifest IDs, mirrored locations>
Known running:       <cluster/namespace/workload/imageID>
Current decision:    ALLOW | QUARANTINE | DENY | INVESTIGATE
Evidence:            <restricted evidence references>
Owner/approver:      <role/team>
Mitigation:          <completed and pending steps>
Expiration/review:   <timestamp>
Outcome verification:<imageID, admission test, signatures>
~~~

Không đưa private key/token vào decision log. Mọi mốc thời gian cần timezone. Lưu cả **vì sao** quyết định thay đổi, không ghi đè quyết định cũ.

## 25. Hai kịch bản phục hồi cần quyết định khác nhau

### 25.1. Kịch bản A — Key lộ nhưng image bytes chưa bị thay

Key phát hành bị copy từ CI secret store. Các image A/B được build trước khi phát hiện và có independently verified provenance, nhưng thời điểm leak chưa chắc. Giải pháp không đơn giản là “ký lại A và cho chạy”:

- Có thể đóng đường signing/CI và đưa A/B vào trạng thái `under investigation`.
- Đối chiếu trustworthy CI audit, source/revisions, registry events, scanner/SBOM.
- Quyết định digest nào được phép giữ trong rollback với expiry và approval.
- Rebuild/release mới cho digest đáng ngờ hoặc khi không có evidence độc lập.
- KMS key mới và policy mới không được cấp vào runner/shared secret store cũ.

### 25.2. Kịch bản B — Signer không bị lộ nhưng image chứa secret

Image A có chữ ký hợp lệ và provenance đúng, nhưng scanner phát hiện một secret thật đã bị đóng gói vào layer. Cần:

- Xem secret **đã bị lộ** tới tất cả bên có quyền pull image; rotate/revoke nó.
- Quarantine digest A/aliases, chặn new deployment và hạn chế quyền pull liên quan nếu hợp lý.
- Rebuild sạch để secret chưa từng vào layer; đừng chỉ xóa file ở layer sau.
- Phát hành digest B với signing identity hiện tại **nếu identity vẫn đáng tin**.
- Kiểm tra runtime workloads đã chuyển B; giữ evidence A hạn chế truy cập.

**Không cần rotate toàn bộ signing key** nếu không có bằng chứng key bị lộ. Tuy nhiên **secret bên trong image** phải bị rotate và phạm vi exfiltration được đánh giá.

### 25.3. Kịch bản C — Trust store bị sửa

Một admin account bị chiếm và thêm public key của attacker vào production verifier. Chữ ký của image độc hại có thể pass. Phải khôi phục trust policy từ nguồn kiểm chứng, revoke admin/session, kiểm tra mọi changes trong window và những artifact được admit. Chỉ rotate signer chính không giải quyết nếu attacker vẫn sửa trust store.

## 26. Chẩn đoán lỗi và tránh “sửa nhanh” nguy hiểm

| Hiện tượng | Giả thuyết | Cách kiểm tra | Điều không nên làm |
|---|---|---|---|
| `cosign verify` lỗi dù key hợp lệ | Public key sai, digest khác, signature storage không truy xuất được | Check key ID, subject digest, registry auth, tool version | Tắt verify toàn pipeline |
| Keyless verify lỗi issuer/identity | Policy quá cụ thể hoặc certificate thực sự khác | Đọc certificate identity được verify, workflow/OIDC claims | Chấp nhận mọi issuer/subject |
| Chữ ký crypto PASS nhưng release bị deny | Digest bị quarantine hoặc signer bị thu hồi | Review policy version, denylist, audit | Xóa denylist không qua approval |
| Certificate expired | Cần signing-time evidence hoặc đã ký sau validity | Kiểm tra bundle/time proofs/profile | Thay clock hoặc bỏ certificate checks |
| Rekor/inclusion unavailable | Network/trust root/bundle/log service issue | Check evidence mode, offline bundle, freshness policy | Bypass log requirement không evidence |
| Registry không thấy signature | OCI referrer/legacy tag/registry copy/permissions | Inspect artifacts theo supported tool, subject digest | Re-sign bừa trước khi xác nhận source |
| Image tag stable pass ở CI nhưng Pod khác digest | Mutable tag/TOCTOU/pull policy | Resolve digest, kubelet imageID, OCI index manifests | Tin tag string là bằng chứng |
| Key disabled nhưng image cũ vẫn pass | Public-key verification độc lập KMS signing | Trust policy current state, key denylist | Nghĩ rằng disable key đã revoke mọi signature |
| Kube admission deny nhưng Pod cũ vẫn chạy | Admission không retroactive | Query running Pod imageIDs, workload reconciliation | Chỉ cập nhật admission rồi đóng incident |
| Pod imageID không bằng index digest | CRI hiển thị platform manifest/different format | Compare index→manifest descriptors | Đánh dấu drift trước khi phân tích |
| KMS rotation làm rollout cũ fail | Trust policy chưa có transition/historical rule | Key IDs, signing dates, policy deployment | Bật allow-all production |
| Trust policy update một cluster không áp | Cache/sync/controller outage | Policy version health trên từng cluster | Giả định đã đồng bộ vì Git commit |
| Notation verify lỗi revocation status | Trust profile/certificate/revocation sources | Đọc Notation version/docs/logs và store | Tắt toàn bộ certificate validation |
| Scanner báo malware nhưng chữ ký PASS | Image thực bị hại hoặc scanner finding cần triage | SBOM, binary evidence, signer provenance, runtime exposure | Bỏ cảnh báo vì đã ký |
| Quarantine image nhưng rollback vẫn chọn A | Catalog/admission/registry enforcement thiếu liên kết | Rollback allowlist, tag/digest, release tooling | Xóa registry A khi chưa có plan |

### 26.1. Thứ tự debug đúng

1. **Artifact identity:** Image ref, index/manifest digest, platform, registry/mirror.
2. **Signature format:** Signature/payload/subject/bundle truy xuất được không?
3. **Crypto:** Public key/chain và chữ ký có verify được không?
4. **Signer:** Issuer/subject/key ID có đúng trust policy không?
5. **Release evidence:** Provenance, SBOM, CI/source approval có khớp không?
6. **Current eligibility:** Key/identity/digest có bị deny/quarantine/exception không?
7. **Enforcement:** Policy version nào ở cluster/registry/release?
8. **Runtime:** Actual running imageID còn compromised digest không?

Không ép pipeline “xanh” bằng cách loại bỏ bước verify ở bất kỳ tầng nào mà không có risk owner, evidence và expiry.

## 27. Bài thực hành có hướng dẫn

> **Quy tắc an toàn lab:** Dùng image/signature/identity giả hoặc sandbox đã được cấp phép. Các hostname `registry.example.invalid` và giá trị `sha256:<A>`, `INC-EXAMPLE` trong bài là placeholder, không phải credentials/digests thật. Không cố tình làm lộ khóa thật, không vô hiệu KMS production, không sửa trust store/admission của cluster đang phục vụ người dùng và không xóa registry artifacts để kiểm thử. Tình huống sự cố chỉ nên thực hiện tabletop hoặc trên môi trường lab cô lập.

### Lab A — Phân biệt bốn lớp kết luận

Cho bốn image:

| Image | Chữ ký | Signer identity | Release status | Runtime |
|---|---|---|---|---|
| A | Verify PASS | Trusted | Approved | Đang chạy |
| B | Verify PASS | **Đã revoke sau compromise** | Under investigation | Đang chạy |
| C | Verify PASS | Trusted | **Quarantined** vì malware | Không chạy |
| D | Không tìm được signature | Unknown | Candidate | Chưa deploy |

**Yêu cầu:**

1. Image nào có thể deploy mới theo policy yêu cầu signed + trusted + not quarantined?
2. B và C khác nhau như thế nào?
3. Vì sao image B vẫn chạy dù verifier policy mới đã deny?
4. Có thể kết luận D độc hại không?

**Đáp án định hướng:** A có thể đạt các gate được mô tả (vẫn cần các gate scan/provenance khác). B bị deny do signer trust compromise; phải điều tra digests và running workloads. C bị deny do artifact disposition dù signature hợp lệ. D thiếu evidence, cần điều tra, không tự kết luận malware. Admission không tự retroactively dừng B.

### Lab B — Key-based signature verification trên digest

Trong sandbox có Cosign và public verification key được cấp từ nguồn trusted:

~~~bash
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign version
cosign verify --key ./trusted-release-signing.pub "$IMAGE_REF"
~~~

**Yêu cầu:**

1. Ghi image ref, resolved digest, Cosign version và fingerprint/key ID của public key.
2. Verify với đúng public key và artifact được ký trong lab.
3. Verify với một public key khác **không thuộc trust policy**; quan sát deny/failure.
4. Lặp với một image/digest khác không có signature thuộc key hợp lệ.
5. Thảo luận vì sao verify PASS không tự chứng minh key chưa từng bị lộ.

**Đầu ra:** Bảng expected/observed PASS/FAIL, subject digest, key ID, policy decision và redacted evidence. Không cung cấp private key, bearer token hay KMS credentials trong report.

### Lab C — Key rotation bình thường so với emergency compromise

Tổ chức dùng K1 để ký release. Theo kế hoạch K1 sẽ được thay bằng K2. Trong lab, tổ chức có ba digests:

~~~text
A ký K1, ngày D-20, approved historical release.
B ký K1, ngày D-1, rollback candidate.
C chưa ký, là release mới.
~~~

**Yêu cầu:**

1. Thiết kế giai đoạn policy chấp nhận K1/K2 để không ngắt rollback hợp lệ khi rotation bình thường.
2. Xác định tại sao C chỉ được ký bằng K2 sau cutover.
3. Nếu K1 bị lộ từ ngày D-3 thay vì rotation theo lịch, policy cần thay đổi thế nào?
4. Các chứng cứ độc lập nào cho phép đánh giá B còn an toàn hoặc phải quarantine?

**Gợi ý:** Rotation thường kỳ có thể hỗ trợ historical verification của K1; emergency phải xác định window, signer audit, provenance và trust evidence. Một chữ ký của B trong window chưa đủ tin dù cryptographic PASS. Không re-sign B bằng K2 trước kiểm định.

### Lab D — KMS signing grant bị chiếm

Giả lập:

~~~text
Signing key K1: private material không được export khỏi KMS.
09:00 KMS log thấy principal ci-release dùng Sign từ IP/runner lạ.
09:10 Có signature SigX trên digest X không có approved CI run.
09:20 Security disable quyền Sign của principal.
09:30 Cosign verify X bằng public K1 vẫn PASS.
~~~

**Câu hỏi:**

1. Tại sao kết quả 09:30 vẫn PASS?
2. Disable `Sign` đã ngăn được điều gì? Chưa ngăn được điều gì?
3. Những sources cần kiểm tra để biết image X có đang chạy?
4. Khi nào nên deny trust K1 và khi nào dùng digest-specific quarantine?
5. Có nên xóa SigX khỏi registry ngay không?

**Đáp án:** Public-key verify không cần gọi KMS signing API. Cắt grant ngăn principal mint signatures mới nhưng không tự vô hiệu signatures đã tồn tại. Cần KMS logs, registry audit, image index/manifests, admission releases, runtime Pod imageID. Quarantine X và điều tra K1/trust scope; giữ evidence SigX trong kho forensic trước quyết định retention/delete.

### Lab E — Keyless certificate identity bị match quá rộng

Một policy production giả:

~~~text
Accepted issuer: https://token.actions.githubusercontent.com
Accepted identity: any certificate issued for example-org/*
Release repository: example-org/orders-api
Trusted workflow: example-org/orders-api/.github/workflows/release.yml@refs/heads/main
~~~

**Nhiệm vụ:**

1. Phân tích vì sao “cùng organization” chưa đủ.
2. Viết các điều kiện cần thêm cho release workflow/ref/environment.
3. Xây hai negative tests: workflow PR/test khác và fork/untrusted job.
4. Nêu bằng chứng provenance/CI audit cần khi job release bị chiếm.

**Đáp án định hướng:** Pin issuer + certificate identity chính xác trong profile, kiểm tra approved workflow/ref và provenance/builder/subject digest. Không tự tin arbitrary claims mà certificate không mang; kết hợp CI trust boundaries và policy approvals.

### Lab F — Certificate hết hạn và bằng chứng signing time

Giả sử chứng thư keyless hợp lệ từ 10:00 đến 10:10. Image A được ký và transparency evidence hỗ trợ signing time 10:05. Hôm sau verifier thấy certificate expired. Image B có timestamp 10:05 ghi **chỉ trong một file do client tự tạo**.

**Câu hỏi:**

1. Có thể chấp nhận A không và điều kiện nào cần kiểm chứng?
2. Tại sao timestamp của B không đủ?
3. Certificate expired có đồng nghĩa identity compromise?
4. Nếu issuer identity bị mất tin cậy sau đó, verifier có thể tin A mãi mãi không?

**Đáp án:** A có thể được verify theo profile cho phép historical signatures nếu chứng minh signing time bằng evidence đáng tin, chain/bundle/log integrity và identity/policy vẫn hợp lệ. Timestamp không ký không đáng tin; expiry theo lịch không bằng compromise. Current trust/quarantine vẫn là quyết định riêng có thể deny A dù signature lịch sử verify tốt.

### Lab G — Thu hồi theo OCI index và platform

~~~text
Index I (multiarch)
  linux/amd64 -> M1
  linux/arm64 -> M2

Release tag :stable -> I
Archive tag :old    -> I
Node A imageID      -> M1
Node B imageID      -> M2
~~~

**Nhiệm vụ:**

1. Thiết kế quarantine record để deny I, M1, M2 khi phù hợp.
2. Giải thích vì sao chặn chỉ tag `:stable` không đủ.
3. Khi image được mirror và thay manifest representation, phải làm gì?
4. Thiết kế phép thử deny qua index ref, direct platform manifest ref và alternate tag trên sandbox.

**Gợi ý:** Lưu index↔manifest mapping, mirror mappings, exact digest subject và policy version. Runtime imageID có thể báo manifest chứ không phải index. Không dùng string match đơn giản hoặc wildcard vô hạn.

### Lab H — Admission deny không xử lý existing Pods

Một cluster có:

~~~text
Admission policy version 4: key K1 trusted.
10:00 Image A deployed to 6 Pods.
11:00 Key K1 revoked after incident.
11:05 Admission policy version 5 denies K1 and digest A.
11:10 New Pod with A denied.
11:15 Existing 6 Pods still running A.
~~~

**Câu hỏi:**

1. Lúc 11:10 admission đang hoạt động đúng hay sai?
2. Tại sao sáu Pod không bị tự dừng?
3. Làm sao tìm đúng digests đang chạy trong multi-platform cluster?
4. Cần canary/rolling replacement và bằng chứng gì trước khi đóng incident?

**Đáp án:** Admission deny new Pod là đúng; không retroactive kill running containers. Phải query runtime imageIDs, identify index/manifests, đánh giá exposure, xây/release B, canary, rollout và verify tất cả Pod/Jobs/sidecars liên quan.

### Lab I — Trust policy fail-open

Giả định production admission verifier có timeout khi tải trust state. Một thay đổi cấu hình vô tình chuyển `failurePolicy`/hành vi controller sang cho qua.

**Nhiệm vụ:**

1. Nêu hậu quả khi signer đã bị revoke nhưng cluster không tải được denylist.
2. Đề xuất quy tắc khi policy cache quá hạn.
3. Thiết kế break-glass theo digest, namespace, TTL, owner và independent evidence.
4. Viết ba negative tests cho verifier timeout, quarantined digest và unknown signer.

**Gợi ý:** New prod admissions nên fail closed theo policy đã duyệt, có đường recovery có hạn. Không bật `allowAll` vĩnh viễn. Theo dõi policy version rollout và controller health trên mọi cluster.

### Lab J — Một image chứa secret nhưng signer không bị lộ

Image A đã ký/verify đúng, nhưng secret của cloud service bị đưa vào Docker image layer trong build. Developer đã xóa file ở layer sau và muốn re-sign A bằng khóa mới.

**Yêu cầu:**

1. Phân tích vì sao xóa file layer sau không loại bỏ bytes ở layer trước.
2. Xác định token/secret nào phải rotate và vùng ảnh hưởng khi người khác đã pull A.
3. Có cần rotate signing key không? Dựa vào dấu hiệu nào?
4. Đề xuất rebuild image B tránh secret trong tất cả layers và verify.
5. Nêu yêu cầu quarantine, retention/forensic evidence và runtime rollout.

**Đáp án:** Rotate/revoke **secret bị đóng gói** và điều tra exfiltration; rebuild B theo quy trình secrets-safe, SBOM/provenance/signature/scan và rollout. Không rotate signer chỉ vì image chứa secret nếu không có bằng chứng signer compromise; re-sign A không xóa secret.

### Lab K — Trust store bị chỉnh sửa trái phép

Một tài khoản admin đã thêm public key KX của attacker vào trust store. Policy đã nhận KX ở hai cluster nhưng chưa cập nhật ở cluster thứ ba.

**Nhiệm vụ:**

1. Xác định các trust roots, policy versions và thời điểm cần thu thập.
2. Thiết kế rollback policy từ version được ký/đã review.
3. Liệt kê digests được KX ký trong window và runtime workloads liên quan.
4. Vì sao rotation K1 của signer hợp lệ không giải quyết vấn đề?
5. Mô tả test negative với KX tại ba cluster và khi offline cache stale.

**Đáp án:** Lỗi ở verifier trust control plane, không phải chỉ signer chính. Phải revoke admin/session, khôi phục policy nguồn đáng tin, re-evaluate releases đã admit dưới KX, quarantine artifacts và verify policy rollout toàn cluster.

### Lab L — Tabletop incident end-to-end

Tình huống 12 giờ giả lập:

~~~text
00:00 CI signing principal bị lộ trong build logs.
01:30 Registry xuất hiện digest X có signature từ principal ấy.
02:00 Release job có tag production trỏ X, không có approval.
02:30 Một cluster tạo hai Pods với X.
04:00 Security nhận cảnh báo signer anomaly.
05:00 KMS signing grant bị disable, nhưng admission vẫn tin old key.
06:30 Policy deny key + digest X mới tới một trong ba clusters.
09:00 CI trusted đã tạo digest Y từ source đã kiểm chứng.
12:00 Một Pod vẫn chạy X; rollback pool còn X.
~~~

**Bài tập theo vai:** Incident commander, IAM/KMS owner, CI/Supply Chain owner, Registry admin, AppSec, SRE và Service owner.

1. Lập timeline với mức chắc chắn của các mốc.
2. Đưa ra hành động containment và evidence trước mọi thao tác xóa artifact.
3. Xác định cách verify X có nguồn gốc/attestations và Pod nào đang chạy.
4. Thay đổi policy sao cho không làm toàn bộ production downtime ngoài dự kiến.
5. Kiểm thử denial cho signer/key X và digest X ở cả ba cluster.
6. Giải thích vì sao KMS key disable lúc 05:00 chưa đủ.
7. Tạo rollout Y, kiểm chứng manifest/platform imageIDs.
8. Đánh giá lại rollback candidates, registry mirrors và tag aliases.
9. Đưa ra tiêu chí đóng incident và các residual risks.
10. Tổng kết root cause và các SLI cần cải thiện.

**Đầu ra phải nộp:** Incident timeline, signing/trust audit inventory, digest/workload impact table, containment decision log, negative verification tests, new release evidence và danh sách chưa xử lý. Không đưa secret hoặc tokens thật vào tài liệu.

## 28. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Có chữ ký hợp lệ nghĩa image an toàn.” | Signature không thay SBOM, CVE scan, provenance và runtime threat model. |
| “Signature verify PASS nghĩa signer vẫn đáng tin.” | Cryptographic validity và current trust policy là hai phép đánh giá. |
| “Disable private key/KMS làm mọi chữ ký cũ invalid ngay.” | Public-key verifier vẫn có thể kiểm tra chữ ký cũ; phải đổi trust/eligibility policy. |
| “Xóa file private key là revoke.” | Bản private key đã bị copy có thể vẫn ở tay attacker. |
| “Public verification key bị lộ là compromise signing key.” | Public key vốn để verify, không cho phép ký nếu private key an toàn. |
| “Chỉ cần rotate signing key khi image có CVE.” | Vulnerability image không tự chứng minh signer bị chiếm; patch/rebuild đúng artifact. |
| “Keyless ký image nên không còn identity để đánh cắp.” | Attacker có thể chiếm OIDC/workflow/runner quyền ký. |
| “Certificate issuer đáng tin là đủ.” | Cần ràng buộc signer subject/workflow/ref, artifact/release scope. |
| “Một certificate identity từ organization là trusted production.” | Organization-wide matcher có thể chấp nhận workflow không được duyệt. |
| “Certificate hết hạn thì chữ ký lịch sử sai.” | Profile có thể dùng trusted signing-time evidence để verify chữ ký trước expiry. |
| “Certificate còn hạn nghĩa identity không bị compromise.” | Runner/workflow có thể đã bị chiếm dù certificate mới và hợp lệ. |
| “Timestamp ghi trong file signature là bằng chứng đáng tin.” | Cần timestamp/inclusion evidence có integrity và trust theo signing profile. |
| “Transparency log có entry nghĩa code an toàn.” | Log giúp phát hiện/audit, không chứng minh vulnerability-free/trusted build. |
| “Rekor inclusion tự chặn signer bị lộ.” | Log không thay policy deny/revocation và runtime response. |
| “Verifier offline sẽ biết signer vừa bị thu hồi.” | Cần phân phối trust updates/denylist; offline cache có thể cũ. |
| “TUF tự quyết định image production nào an toàn.” | TUF bảo vệ cập nhật metadata, không thay release/admission risk policy. |
| “Root CA rotation chỉ cần thay file PEM ở một cluster.” | Cần rollout đúng policy, version, cache, trust root validation và test toàn fleet. |
| “Bảo vệ signing private key đủ, trust store không cần bảo vệ.” | Attacker chỉnh verifier trust có thể làm chữ ký giả được chấp nhận. |
| “Ký lại image cũ bằng key mới sẽ chữa compromise.” | Re-sign không sửa bytes độc hại hoặc builder bị chiếm. |
| “Image có SBOM signed không thể chứa package ngoài danh sách.” | SBOM có thể thiếu coverage hoặc bị tạo bởi pipeline compromised. |
| “Tag `stable` đã bị chặn là mọi alias của image cũ bị chặn.” | Tag mutable; cần digest/index/manifest/mirror inventory. |
| “Một OCI index digest đại diện cho mọi manifest về mặt policy mà không cần map.” | Platform manifests và direct digest references cần xét. |
| “Gỡ OCI signature là thu hồi image.” | Image bytes có thể còn pull/chạy; release eligibility cần deny policy. |
| “Quarantine nghĩa xóa image ngay.” | Có thể cần giữ evidence, rollback và vận hành; deletion là quyết định khác. |
| “Registry chặn pull thì Pods đang chạy sẽ dừng.” | Node cache và running container không tự bị xóa. |
| “Admission deny cập nhật sẽ thu hồi Pod cũ.” | Admission thường áp dụng request mới; cần runtime reconciliation/response. |
| “Deployment spec trỏ digest B chứng minh tất cả Pod đã vá.” | Phải xem observed imageID, init/sidecars/Jobs/DaemonSets và rollout state. |
| “ImageID khác index digest nghĩa Pod dùng image giả.” | CRI có thể báo platform manifest digest hoặc format khác. |
| “Policy trong Git đã đổi là mọi cluster thực thi.” | Cần xác nhận controller nhận policy version và không stale. |
| “Verifier timeout nên allow để giảm downtime.” | New production admissions cần behavior được phê duyệt; fail-open có thể cho image revoked vào. |
| “Break-glass có thể cấp allow-all vô thời hạn.” | Ngoại lệ cần digest/namespace/environment, owner, expiry, evidence và audit. |
| “Revoke token KMS thì không cần điều tra signatures đã tạo.” | Các signatures/attestations ký trước revoke vẫn cần audit và đánh giá blast radius. |
| “Một chữ ký PASS thì không cần kiểm tra provenance builder.” | Workflow/runner bị chiếm vẫn có thể phát chữ ký với identity hợp lệ. |
| “Xóa image A khỏi registry chứng minh không còn A trong production.” | Workloads/mirrors/cache/rollback có thể còn A. |
| “Chỉ một khóa signing cho mọi team sẽ dễ khắc phục khi lộ.” | Key dùng chung làm tăng blast radius và giảm attribution. |
| “Notary/Notation và Cosign có cú pháp/semantics thu hồi giống hệt nhau.” | Tool/profile/trust store và hỗ trợ revocation khác nhau, cần kiểm tra docs thực tế. |
| “Không tìm thấy signature nghĩa chắc chắn artifact giả.” | Có thể do permission, OCI referrer/legacy storage, registry copy hoặc tool mismatch; vẫn DENY nếu policy yêu cầu. |
| “Đã đưa image B lên registry là incident xong.” | Phải verify B, rollout và chứng minh workloads không còn dùng A. |

## 29. Checklist nghiệm thu quy trình xử lý mất tin cậy

### 29.1. Trust, key và identity

- [ ] Có inventory signing keys/identities, owner, scope repository/environment, key IDs và thời hạn.
- [ ] KMS/HSM/private keys bảo vệ theo least privilege; builder và signer permissions được tách.
- [ ] Không để production private signing key trong source, Dockerfile, image layer hay shared CI cache.
- [ ] Signing credentials được rotate/thu hồi tại issuer/KMS, không chỉ xóa file hoặc logout.
- [ ] Signing requests/KMS audit có principal, thời điểm và request correlation; không log private keys.
- [ ] Keyless policy pin issuer và certificate identity/workflow đáng tin, không wildcard organization không kiểm soát.
- [ ] OIDC minting/CI release identity có branch/environment/workflow protections và trusted runners.
- [ ] Trust roots, public keys, CA bundles và verification policy có owner/version/change approvals.
- [ ] Policy/trust store updates được kiểm thử và rollout tới **tất cả verifiers/clusters** trong scope.
- [ ] Các trust roots bị compromise hoặc signer identities không còn đáng tin đã được xử lý theo playbook.
- [ ] Historical verification và quyền ký release mới là hai quyết định riêng.
- [ ] Có kế hoạch rotation thường kỳ lẫn emergency, kiểm thử release/rollback transition.

### 29.2. Artifact, chữ ký và dữ liệu chứng cứ

- [ ] Image được đánh giá theo immutable digest, không chỉ tag.
- [ ] Có mapping OCI index→platform manifests và mirrored artifact identities.
- [ ] Signature/payload/attestation subject được verify đúng digest/platform.
- [ ] Chữ ký key-based có trusted public key ID; keyless có issuer/certificate identity được xác minh.
- [ ] Với certificate ngắn hạn, signing-time proof/bundle được verify theo profile đang dùng.
- [ ] Transparency log evidence được dùng cho audit, không coi là chứng minh image sạch.
- [ ] SBOM/provenance/vulnerability scan được liên kết digest và nguồn đáng tin; known coverage gaps được ghi.
- [ ] Các OCI referrers hoặc signature artifacts có thể truy xuất bằng tool/registry đang dùng.
- [ ] Artifact bị deny có catalog state, reason, incident ID, owner, time và scope.
- [ ] Deny/quarantine list được bảo vệ tính toàn vẹn, có version và mechanism enforcement.
- [ ] Image đã bị thu hồi không được tái promote bằng alternate tags/mirrors hoặc platform manifests ngoài scope.
- [ ] Forensic evidence về image/signer/signature được giữ trong kho riêng có quyền và retention phù hợp.

### 29.3. Incident containment và recovery

- [ ] Có quy trình xác định khóa vật lý bị lộ, KMS signing authorization abuse và OIDC identity compromise.
- [ ] Khi sự cố xảy ra có incident commander, IAM/KMS, CI, registry, AppSec, SRE và service owner.
- [ ] Cửa sổ compromise có dấu mốc bằng chứng và độ tin cậy, không tự suy từ file timestamp.
- [ ] Có bước tạm dừng signer/promotion, rotate/revoke credentials và cô lập CI runner theo quyết định.
- [ ] Có thể tìm signatures/digests được ký trong incident window và toàn bộ affected release candidates.
- [ ] Có thể phát hiện trust store/policy bị thêm identity/key ngoài kế hoạch.
- [ ] Không tự re-sign artifact nghi vấn trước khi thẩm định source/build/bytes.
- [ ] Trusted clean-builder recovery xác minh source, dependencies, base digests, workflows và secrets.
- [ ] Replacement release có SBOM/provenance/signature/scan mới và admission canary.
- [ ] Thao tác quarantine/retire/delete có approval và cân nhắc availability, rollback, evidence.
- [ ] Break-glass được giới hạn theo digest/environment/time, có owner và hậu kiểm.
- [ ] Incident report giữ old/new policy versions, signer evidence, registry logs và runtime imageIDs.

### 29.4. Kubernetes admission và runtime

- [ ] Admission controller/policy được cấu hình thực sự; Kubernetes không tự verify signatures mặc định.
- [ ] CI/promotion và admission đều kiểm tra **signer identity + current artifact eligibility**.
- [ ] New production admission từ unknown/compromised signer hoặc quarantined digest bị từ chối.
- [ ] Test unsigned image, wrong key/issuer/subject, subject mismatch và revoked digest.
- [ ] FailurePolicy/timeout/cached trust state được thiết kế cho production và đã kiểm thử.
- [ ] Runtime inventory bao gồm application, init, sidecar, ephemeral, Jobs/CronJobs/DaemonSets theo scope.
- [ ] Observed imageID được so với OCI index/platform manifests bằng mapping đúng.
- [ ] Không còn Pod chạy revoked digests khi tuyên bố remediation hoàn thành, trừ exception có hạn.
- [ ] Registry pull denial không được coi thay thế runtime replacement/containment.
- [ ] Policy rollout được xác nhận trên mọi cluster; có cảnh báo nếu controller mất trust update.
- [ ] Rollback pool/archived releases được rà soát khi key/identity/image mất tin cậy.
- [ ] Có monitoring về unexpected signing, admitted revoked digest và lingering affected workloads.

### 29.5. Diễn tập và đo hiệu quả

- [ ] Đã diễn tập khóa ký KMS bị lộ và chữ ký cũ vẫn verify bằng public key.
- [ ] Đã diễn tập OIDC workflow identity bị chiếm dù keyless certificate có vẻ hợp lệ.
- [ ] Đã diễn tập image ký hợp lệ nhưng bị quarantine do malware/secret leak/CVE.
- [ ] Đã kiểm thử deny theo index, platform manifests và alternate tags trong sandbox.
- [ ] Đã kiểm thử verifier timeout/offline policy state và emergency exception TTL.
- [ ] Đã kiểm thử rotation không làm toàn bộ rollback pool fail không kiểm soát.
- [ ] Đã đo detection→key disable, policy rollout latency, quarantine coverage và runtime remediation time.
- [ ] Đã có postmortem với root cause, control gaps, follow-up owners và deadlines.

## 30. Tổng kết

**Khóa ký, danh tính người ký và image digest đều có vòng đời tin cậy riêng.** Một khóa có thể bị lộ trong khi image bytes chưa chắc bị sửa; một workflow keyless có thể bị chiếm dù chứng thư được cấp hợp lệ; một image đã ký đáng tin ngày hôm qua có thể bị thu hồi vì vulnerability hoặc secret leak hôm nay.

Muốn xử lý chính xác:

1. **Xác định loại sự cố:** Key material leak, KMS authorization compromise, OIDC/workflow identity compromise, trust-store manipulation hay artifact risk.
2. **Chặn khả năng phát hành giả:** Disable signer/credential/workflow liên quan, bảo vệ trust store và policy, nhưng không giả định khóa bị vô hiệu sẽ làm signatures cũ sai ngay.
3. **Giữ bằng chứng:** Signing audit, registry manifests, digests, time evidence, transparency/log records, CI provenance và SBOM.
4. **Quyết định theo digest:** Phân biệt cryptographic signature PASS, signer trust PASS và deployment eligibility PASS; chặn quarantine/revoked digests kể cả khi chữ ký đúng.
5. **Kiểm soát new admissions:** CI/promotion, registry policy và Kubernetes admission nhận trust/quarantine updates đủ mới; thử cả allowed và denied cases.
6. **Xử lý workload thực:** Admission không tự thay Pod cũ, registry pull deny không xóa cache. Query imageID và rollout replacement verified digests.
7. **Phục hồi tin cậy thật:** Rebuild từ source/builder sạch khi cần, cấp signer identity mới có giới hạn, phát lại SBOM/provenance/signature và xác minh trên production.
8. **Đóng incident bằng chứng cứ:** Không còn affected workloads ngoài exceptions có thời hạn; các trust roots, policies, keys và release/rollback paths đều được kiểm tra.

Trong **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu của “xác thực image” không dừng ở kiểm tra chữ ký thành công: **artifact nào, ai ký, vì sao danh tính đó được tin hôm nay, có bị thu hồi không, và bytes nào đang thực sự chạy?** Đó là nền tảng kết nối bảo mật build, registry, admission, Kubernetes và ứng phó sự cố.

## Tài liệu tham khảo chính thức

1. [Sigstore Documentation](https://docs.sigstore.dev/): mô hình keyless signing, certificates, transparency, trust và artifact verification.
2. [Sigstore Cosign — Overview](https://docs.sigstore.dev/cosign/overview/): ký và xác minh container images/OCI artifacts.
3. [Sigstore Cosign — Verify](https://docs.sigstore.dev/cosign/verifying/verify/): xác minh key-based và keyless identities, tool flags và bundles.
4. [Sigstore Fulcio](https://docs.sigstore.dev/fulcio/overview/): short-lived signing certificates từ OIDC identities.
5. [Sigstore Rekor](https://docs.sigstore.dev/logging/overview/): transparency logs và audit evidence.
6. [Sigstore Policy Controller](https://docs.sigstore.dev/policy-controller/overview/): image signature policy enforcement trong Kubernetes.
7. [Notary Project — Notation](https://notaryproject.dev/docs/): OCI signing, verification và trust policy/trust store.
8. [Notary Project — Specifications](https://notaryproject.dev/specs/): signature envelopes/OCI artifacts và các mô hình verification.
9. [The Update Framework (TUF)](https://theupdateframework.io/): quản lý trust metadata và bảo vệ quá trình cập nhật khóa/roles.
10. [in-toto](https://in-toto.io/): metadata và kiểm soát integrity của các bước supply-chain.
11. [SLSA](https://slsa.dev/): build provenance và security levels trong software supply chain.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): digest, manifests, indexes và artifact structure.
13. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry distribution, artifacts/referrers và content-addressing.
14. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission lifecycle và behavior.
15. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): webhooks, failurePolicy và kiểm soát khi service không khả dụng.
16. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digest pinning, image pull và runtime behavior.
17. [Kubernetes — Pod API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/): `containerStatuses[].imageID` và các runtime status fields.
18. [Kyverno Documentation](https://kyverno.io/docs/): các cách kiểm tra signed images và enforce admission policy theo phiên bản.
19. [SPDX](https://spdx.dev/): software bill of materials và package inventory.
20. [CycloneDX](https://cyclonedx.org/): BOM, dependency graphs và security metadata.
21. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/registry/runtime security.
22. [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): vòng đời khóa mật mã, quản trị và bảo vệ key material.

> **Lưu ý áp dụng:** Các lệnh Cosign/Notation, kiểu certificate identity, OCI referrer layout, trust-root updates, transparency evidence, KMS/HSM semantics và Kubernetes admission/CRI imageID có thể khác theo sản phẩm/phiên bản. Những tên khóa, hostname, digest và timeline ở trên chỉ là dữ liệu minh họa. Trước khi vận hành production, xác minh tài liệu tool đang dùng, kiểm thử trên sandbox, bảo vệ private key/CI credentials, đánh giá ảnh hưởng availability và có incident commander khi thay policy, disable signer hoặc quarantine image. **Không dùng hoạt động thu hồi hoặc thử nghiệm bảo mật để xóa bằng chứng hay gây dừng workload ngoài phê duyệt.**
