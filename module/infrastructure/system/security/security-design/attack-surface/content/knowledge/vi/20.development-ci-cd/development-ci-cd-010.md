# Khóa ký số (Signing key)

Signing key là khóa mật mã được dùng để tạo chữ ký số cho một đối tượng như commit, tag phát hành, gói phần mềm, container image, build artifact hoặc metadata phát hành. Trong mô hình khóa công khai, private key thực hiện thao tác ký; public key tương ứng được dùng để xác minh chữ ký. Chữ ký giúp bên nhận kiểm tra nội dung có bị thay đổi sau khi ký hay không và chữ ký được tạo bởi một khóa thuộc danh tính signer nào.

Trong quy trình phát triển và CI/CD, signing key tạo ra ranh giới tin cậy giữa mã nguồn, hệ thống build, kho artifact và môi trường triển khai. Một artifact được ký không tự động có nghĩa là an toàn: chữ ký chỉ có giá trị khi tổ chức tin cậy đúng khóa, đúng danh tính signer, đúng quy trình build và đúng policy xác minh. Nếu pipeline bị chiếm quyền hoặc private key bị lộ, attacker có thể ký artifact độc hại trông giống một bản phát hành hợp lệ.

Quản lý signing key cần bao gồm toàn bộ vòng đời: xác định thứ gì phải ký, tạo và bảo vệ khóa, giới hạn principal được phép ký, liên kết chữ ký với provenance, xác minh trước khi triển khai, xoay vòng và thu hồi, lưu bằng chứng và ứng phó khi khóa bị compromise. Bài học này tập trung vào signing key trong source control, build pipeline, package registry, container registry và release process.

## 1. Signing key và chữ ký số

Trong hệ thống chữ ký bất đối xứng, một cặp khóa có quan hệ toán học được tạo ra:

- **Private signing key:** bí mật, được dùng để tạo chữ ký.
- **Public verification key:** được phân phối cho bên xác minh để kiểm tra chữ ký.
- **Digital signature:** kết quả ký trên dữ liệu hoặc digest của dữ liệu.
- **Key identity:** định danh hoặc chứng thư liên kết public key với một chủ thể.
- **Trust policy:** quy tắc xác định key hoặc signer nào được chấp nhận.

Một luồng đơn giản:

~~~mermaid
flowchart LR
    A[Artifact bytes] --> H[Cryptographic digest]
    H --> S[Private signing key]
    S --> G[Digital signature]
    A --> V[Verifier]
    G --> V
    P[Trusted public key / identity] --> V
    V --> R[Valid or rejected]
~~~

Bên xác minh tính digest của artifact, kiểm tra chữ ký bằng public key và đánh giá danh tính signer theo trust policy. Nếu artifact thay đổi dù chỉ một byte, digest sẽ khác và chữ ký không còn xác minh được cho nội dung mới.

Chữ ký số không mã hóa nội dung. Người có quyền đọc artifact vẫn có thể đọc nội dung đó. Chữ ký cũng không chứng minh artifact không có lỗ hổng, không chứa mã độc hoặc được build từ source tốt; nó chứng minh quan hệ mật mã giữa dữ liệu được xác minh và khóa ký.

## 2. Phân biệt signing key với encryption key và TLS key

Các loại khóa có mục đích khác nhau. Dùng nhầm khóa hoặc dùng một key cho nhiều mục đích có thể làm tăng tác động khi key bị lộ.

| Loại khóa | Mục đích | Thao tác chính |
|---|---|---|
| Signing key | Xác thực nguồn gốc và integrity | Sign / verify |
| Encryption key | Bảo vệ tính bí mật dữ liệu | Encrypt / decrypt |
| TLS private key | Xác thực endpoint trong TLS | Handshake / certificate proof |
| SSH host/user key | Xác thực máy chủ hoặc người dùng | Challenge-response / signature |
| Package repository key | Xác minh metadata hoặc package repository | Sign / verify |
| KMS wrapping key | Bảo vệ key material khác | Wrap / unwrap |

Một khóa có thể hỗ trợ nhiều thuật toán hoặc API operation nhưng policy nên tách theo mục đích. Không dùng TLS private key của web server để ký release nếu không có thiết kế, chứng thư và key usage phù hợp. Không dùng encryption key làm signing key.

Với X.509 certificate, kiểm tra key usage và extended key usage. Certificate dùng cho code signing cần được cấp cho mục đích phù hợp, có chain tin cậy và chính sách thu hồi rõ ràng.

## 3. Signing trong chuỗi cung ứng phần mềm

Một artifact có thể đi qua nhiều bước và hệ thống trước khi tới production:

~~~mermaid
flowchart TD
    C[Source commit and tag] --> R[Review and protected branch]
    R --> B[Isolated build pipeline]
    B --> A[Artifact and image]
    B --> P[Build provenance and SBOM]
    A --> D[Digest]
    D --> S[Signing service]
    P --> S
    S --> G[Signature and attestations]
    G --> N[Package / container registry]
    N --> V[Deployment verification]
    V --> K[Production deployment]
~~~

Các đối tượng thường được ký hoặc gắn attestation:

- Git commit hoặc release tag.
- Source archive hoặc source bundle.
- Binary, installer và package.
- Container image theo digest.
- Helm chart hoặc deployment bundle.
- Firmware hoặc mobile application package.
- Release manifest và checksum manifest.
- Build provenance, SBOM hoặc security attestation.
- Metadata của repository hoặc update channel.

Cần lập danh mục chính xác đối tượng nào được ký, ở bước nào, bằng key hoặc identity nào và bên nào xác minh. Ký một file checksum riêng nhưng không ràng buộc checksum với artifact được triển khai sẽ không tạo ra chuỗi tin cậy đầy đủ.

## 4. Threat model của signing key

Signing key là tài sản có thể cho phép attacker giả mạo nguồn phát hành. Cần xem xét cả việc lấy cắp key lẫn việc lạm dụng quyền ký hợp lệ.

Các tình huống:

- Private key được lưu trong repository, CI variable hoặc image.
- Runner bị chiếm quyền và đọc key material.
- Pipeline từ pull request không tin cậy có thể gọi signer production.
- Principal có quyền ký quá nhiều repository hoặc artifact.
- Attacker thay đổi workflow để ký artifact khác.
- Release tag có thể bị sửa hoặc tạo bởi người không được phép.
- Signing service nhận digest hoặc metadata do caller tùy ý cung cấp.
- Public key hoặc trust policy bị thay thế để chấp nhận chữ ký giả.
- Key bị xóa hoặc thu hồi khiến không thể xác minh bản phát hành cũ.
- Certificate hết hạn nhưng verifier xử lý sai timestamp.
- Build bị compromise trước khi ký, tạo artifact độc hại nhưng chữ ký vẫn hợp lệ.
- Audit log của thao tác ký bị tắt hoặc có thể bị sửa.
- Key rotation không đồng bộ giữa signer, registry và deployment verifier.

Threat model cần phân biệt compromise của key, compromise của signer identity, compromise của build environment và compromise của trust policy. Các trường hợp này cần biện pháp phát hiện và khắc phục khác nhau.

## 5. Inventory signing key và đối tượng được ký

Không thể bảo vệ key nếu không biết key nào đang tồn tại, được dùng ở đâu và ai sở hữu.

Inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Key ID | Định danh duy nhất, không phải private key |
| Key purpose | Commit, package, image, release, firmware hoặc attestation |
| Algorithm | Thuật toán và tham số theo baseline |
| Key type | HSM, KMS, file-based, token hoặc keyless identity |
| Public key / certificate | Tham chiếu public material |
| Signer identity | Principal hoặc workload được phép ký |
| Key owner | Nhóm kỹ thuật và owner nghiệp vụ |
| Key custody | KMS, HSM, vault hoặc thiết bị bảo vệ |
| Scope | Repository, project, registry, environment |
| Trust policy | Verifier và điều kiện chấp nhận |
| Created / expiry | Ngày tạo và thời hạn nếu áp dụng |
| Rotation / revocation | Kế hoạch và trạng thái |
| Audit source | Log của KMS, signer và pipeline |
| Dependencies | Build workflow, registry và deployment gate |

Inventory không lưu private key, passphrase, recovery code hoặc token. Dùng key ID, certificate fingerprint và secret reference. Bao gồm cả key cũ vẫn cần để xác minh artifact lịch sử.

## 6. Phân loại signing key theo phạm vi

Không phải signing key nào cũng cần cùng mức bảo vệ. Mức kiểm soát nên dựa trên tác động nếu key bị lạm dụng.

| Nhóm | Ví dụ | Mức tác động |
|---|---|---|
| Developer commit key | Ký commit hoặc tag cá nhân | Có thể giả mạo thay đổi của một developer |
| CI build key | Ký artifact từ một pipeline | Có thể phát hành artifact của service |
| Release key | Ký package hoặc release production | Có thể giả mạo bản phát hành chính thức |
| Organization root key | Ký hoặc xác nhận trust metadata cấp cao | Có thể ảnh hưởng nhiều dự án |
| Firmware / update key | Ký firmware hoặc bản cập nhật thiết bị | Có thể ảnh hưởng thiết bị đã triển khai |
| Attestation key | Ký provenance hoặc security attestation | Có thể giả mạo bằng chứng build |
| Test key | Ký artifact không production | Chỉ được tin cậy trong test environment |

Tách key theo environment và mức tin cậy. Không dùng test key để ký production. Không dùng một key tổ chức duy nhất cho mọi repository nếu có thể tách signer theo project hoặc release domain.

## 7. Chọn mô hình quản lý khóa

Có ba mô hình phổ biến:

**File-based key:** private key được lưu trong file được mã hóa hoặc bảo vệ bằng passphrase. Dễ triển khai nhưng key material có thể bị sao chép vào runner hoặc máy người dùng.

**KMS/HSM-backed key:** private key được giữ trong dịch vụ quản lý khóa hoặc thiết bị phần cứng; pipeline yêu cầu dịch vụ thực hiện thao tác ký mà không cần xuất private key. Cần cấu hình IAM, key policy và audit.

**Keyless signing:** pipeline dùng workload identity ngắn hạn để nhận chứng thư hoặc quyền ký tạm thời; chữ ký được liên kết với identity claims và bằng chứng trong transparency log nếu nền tảng hỗ trợ. Mô hình này giảm nhu cầu phân phối key dài hạn nhưng phụ thuộc identity provider, issuer và trust policy.

Mô hình nào cũng cần bảo vệ signer identity và xác minh nguồn build. Không có mô hình nào tự động an toàn nếu pipeline có thể yêu cầu ký bất kỳ digest nào.

## 8. Tạo signing key an toàn

Tạo key cần diễn ra trong môi trường và quy trình được phê duyệt. Không tự tạo khóa production trên runner dùng chung hoặc máy không được quản lý.

Nguyên tắc:

- Dùng cryptographic random generator được nền tảng hỗ trợ.
- Chọn thuật toán, key size và curve theo tiêu chuẩn hiện hành của tổ chức và nền tảng.
- Tránh thuật toán hoặc tham số đã lỗi thời như MD5, SHA-1 cho chữ ký mới.
- Tạo key trong KMS/HSM khi yêu cầu bảo vệ cao.
- Đặt key usage và purpose rõ ràng.
- Đặt owner, key ID, creation date và rotation policy.
- Tạo public key hoặc certificate chain để phân phối.
- Ghi nhận fingerprint qua kênh tin cậy.
- Giới hạn người có thể tạo, disable, rotate hoặc destroy key.
- Kiểm tra backup/recovery theo policy mà không xuất private key trái phép.

Không tự thiết kế thuật toán ký hoặc format chữ ký. Dùng implementation và thư viện đã được duy trì, được nền tảng hỗ trợ.

## 9. Bảo vệ private key bằng KMS hoặc HSM

KMS/HSM giúp giới hạn việc truy cập trực tiếp key material. Pipeline có thể được cấp quyền gọi thao tác ký trên digest, trong khi private key không rời khỏi vùng bảo vệ.

Cần cấu hình:

- Key policy chỉ cho phép principal cụ thể thực hiện sign.
- Tách quyền sign khỏi quyền administer, disable hoặc delete key.
- Hạn chế key theo environment, project và release workflow.
- Không cấp quyền decrypt/export nếu signer không cần.
- Dùng private endpoint hoặc network restriction nếu hỗ trợ.
- Bật audit log cho sign, verify, policy change và key lifecycle.
- Cảnh báo khi principal mới gọi sign hoặc tần suất tăng bất thường.
- Bảo vệ administrative account và recovery process.
- Kiểm tra quota, latency và availability của dịch vụ.
- Có kế hoạch khi KMS/HSM không khả dụng trong release window.

KMS/HSM không ngăn một pipeline hợp lệ nhưng bị compromise yêu cầu ký artifact độc hại. Cần ràng buộc quyền gọi sign với workflow identity, release context và policy ở signer service.

## 10. Tách quyền ký và quyền quản trị key

Một principal không nên mặc nhiên vừa có thể ký artifact, vừa thay đổi policy, xuất key, xóa key và sửa audit.

Tách các quyền:

- **key:sign:** thực hiện ký trong scope được phép.
- **key:verify:** xác minh chữ ký nếu cần.
- **key:read-public:** đọc public key hoặc certificate.
- **key:rotate:** khởi tạo key mới hoặc chuyển phiên bản.
- **key:disable:** tạm ngừng key.
- **key:revoke:** thu hồi theo quy trình.
- **key:admin:** sửa policy hoặc cấu hình.
- **key:destroy:** hủy key material khi đủ điều kiện.

Tách owner của key, người phê duyệt thay đổi policy và workload signer. Với key release có tác động lớn, cần dual control cho rotate, revoke hoặc destroy. Không cấp quyền quản trị key cho build runner.

## 11. Workload identity và quyền ký từ CI/CD

Pipeline cần chứng minh danh tính của workflow trước khi signer cấp quyền. Ưu tiên workload identity hoặc OIDC federation với token ngắn hạn thay vì lưu access key dài hạn.

Trust policy nên kiểm tra các claim phù hợp:

- Issuer và audience.
- Repository hoặc project identity.
- Branch hoặc tag được bảo vệ.
- Workflow file hoặc workflow identity.
- Environment được phê duyệt.
- Event type kích hoạt pipeline.
- Runner group hoặc execution environment.
- Release approval và commit reference.

Không chỉ kiểm tra repository name. Attacker có thể sửa workflow trong repository hoặc chạy workflow từ fork. Cần ràng buộc signer với workflow đã review, protected ref và environment cụ thể.

Ví dụ policy khái niệm:

~~~yaml
signingPolicy:
  issuer: trusted-oidc-provider
  audience: production-signing-service
  repository: org/service-a
  ref: refs/tags/v*
  workflow: .ci/release.yml
  environment: production
  allowedOperation: sign-artifact-digest
~~~

Đây là mô hình minh họa, không phải schema của một nhà cung cấp. Triển khai bằng claim và policy thực tế của nền tảng đang dùng.

## 12. Keyless signing và chứng thư ngắn hạn

Keyless signing thường tạo key pair tạm trong workflow, dùng workload identity để nhận certificate ngắn hạn và ký artifact. Private key tạm được giữ trong thời gian cần thiết rồi loại bỏ; chữ ký và certificate có thể được ghi vào transparency log.

Kiểm soát cần có:

- Issuer OIDC được tin cậy và có cấu hình chặt.
- Audience dành riêng cho signer.
- Subject claim gắn với repository, workflow và ref.
- Certificate lifetime ngắn.
- Transparency log hoặc bằng chứng tương đương.
- Verifier kiểm tra identity claims, issuer và thời gian.
- Không chấp nhận mọi certificate từ cùng một issuer.
- Ràng buộc workflow production với protected branch/tag.
- Kiểm tra chính sách khi issuer hoặc workflow identity thay đổi.

Keyless không có nghĩa là không còn khóa. Nó thay key dài hạn bằng key tạm và trust vào identity issuance. Nếu token OIDC hoặc workflow bị chiếm quyền, attacker vẫn có thể xin certificate và ký.

## 13. Bảo vệ pipeline có quyền ký

Signing stage là một điểm nhạy cảm trong CI/CD. Nếu pull request không tin cậy có thể truy cập signer, attacker có thể dùng pipeline để ký artifact hoặc digest do họ kiểm soát.

Nguyên tắc:

- Không cấp quyền ký production cho pipeline chạy code từ fork hoặc pull request không tin cậy.
- Tách build/test stage khỏi release/sign stage.
- Chỉ ký sau khi review, test và policy gate đạt.
- Dùng protected branch và protected release tag.
- Bảo vệ workflow definition như code có đặc quyền.
- Dùng runner riêng hoặc ephemeral runner cho release.
- Hạn chế network egress và tool trên signing runner.
- Không chạy script không tin cậy trong cùng job sau khi credential ký được cấp.
- Dùng artifact handoff có digest cố định giữa build và sign stage.
- Không cho pipeline tùy ý truyền digest không liên quan tới build run.
- Giới hạn thời gian và số lần gọi signer.
- Ghi log workflow run, commit, builder identity và artifact digest.

Một quy trình an toàn thường tạo artifact trong build job, lưu artifact bất biến theo digest, rồi release signer xác minh provenance và ký digest đó. Signer không cần thực thi source code của ứng dụng.

## 14. Ký commit và release tag

Commit signing giúp xác minh commit được ký bằng một key hoặc identity được tin cậy. Tag signing có thể xác thực mốc phát hành được tạo bởi người hoặc quy trình có thẩm quyền.

Cần kiểm soát:

- Developer key được gắn với identity đã xác minh.
- Public key fingerprint được đăng ký qua kênh tin cậy.
- Private developer key được bảo vệ trên thiết bị quản lý.
- Commit signature verification được bật trong repository policy khi phù hợp.
- Protected branch yêu cầu review độc lập.
- Release tag không thể bị sửa hoặc force-update tùy tiện.
- Tag signer có quyền phát hành phù hợp.
- Bot identity không dùng chung key giữa dự án.
- Key bị mất hoặc compromise có quy trình revoke và thay thế.

Chữ ký commit không thay thế code review, branch protection, test hoặc kiểm tra dependency. Một developer có key hợp lệ vẫn có thể ký code độc hại nếu tài khoản hoặc máy phát triển bị compromise.

## 15. Ký binary, package và container image

Artifact nên được ký sau khi đã hoàn tất build và đóng gói. Chữ ký cần gắn với digest của đúng bytes được phân phối.

Các lưu ý:

- Ký final artifact, không ký một file trung gian rồi thay đổi nội dung sau đó.
- Dùng digest mạnh và định danh artifact bất biến.
- Với container image, xác minh theo digest thay vì chỉ theo mutable tag.
- Ký package metadata hoặc manifest theo format của ecosystem.
- Giữ signature và artifact trong registry hoặc hệ thống lưu trữ có integrity.
- Kiểm tra chữ ký sau khi tải artifact.
- Không cho registry rewrite artifact mà không cập nhật chữ ký.
- Gắn signature với repository, version và release channel.
- Có quy trình xử lý package đã ký nhưng bị thu hồi.
- Kiểm tra các platform/architecture variant đều được ký.

Tag như latest hoặc stable có thể thay đổi. Deployment nên pin digest và xác minh đúng digest trước khi chạy.

## 16. Ký provenance và build attestation

Artifact signature cho biết một key hoặc identity đã ký artifact. Provenance attestation mô tả artifact được tạo như thế nào: source, builder, workflow, dependency, tham số và thời điểm.

Provenance nên nêu:

- Subject artifact và digest.
- Source repository và commit.
- Build workflow và builder identity.
- Build parameters và dependency references.
- Build start/end time.
- Environment hoặc runner class.
- Kết quả kiểm tra policy cần thiết.
- Tham chiếu SBOM và các attestation khác.

Provenance cần được ký hoặc bảo vệ bằng cơ chế integrity phù hợp. Verifier cần kiểm tra cả chữ ký và nội dung provenance theo policy. Một provenance được ký bởi builder không đáng tin không tạo ra bảo đảm về nguồn build.

Không nhầm provenance với chữ ký artifact. Hai loại bằng chứng bổ sung cho nhau: chữ ký ràng buộc digest với signer; provenance mô tả quy trình tạo ra digest đó.

## 17. SBOM và các attestation liên quan

SBOM mô tả thành phần phần mềm trong artifact. Có thể ký SBOM hoặc phát hành attestation liên kết SBOM với digest của artifact.

Cần:

- Tạo SBOM từ artifact thực tế hoặc build evidence đáng tin.
- Liên kết SBOM với đúng artifact digest.
- Ký hoặc attest SBOM bằng signer được kiểm soát.
- Ghi công cụ và phiên bản tạo SBOM.
- Xác minh chữ ký và subject digest.
- Theo dõi version, dependency và license.
- Cập nhật SBOM khi artifact được rebuild.
- Không dùng SBOM cũ cho artifact mới chỉ vì version hiển thị giống nhau.

Chữ ký hợp lệ không chứng minh SBOM đầy đủ hoặc chính xác. Cần kiểm tra công cụ, nguồn dữ liệu và quy trình tạo SBOM.

## 18. Trust root, public key distribution và verifier policy

Chữ ký chỉ có ý nghĩa khi verifier biết public key nào được tin cậy và trong phạm vi nào.

Các cách phân phối public material:

- Certificate chain từ CA được tổ chức tin cậy.
- Public key fingerprint qua kênh quản trị độc lập.
- Trust bundle được quản lý bằng configuration-as-code.
- Metadata repository có chữ ký của root key.
- Transparency log và identity claim theo mô hình keyless.

Trust policy cần quy định:

- Trusted issuer hoặc root certificate.
- Allowed signer identity và subject.
- Repository, workflow, branch/tag và environment.
- Artifact type và destination.
- Algorithm và key usage.
- Thời gian hiệu lực và timestamp requirements.
- Revocation behavior.
- Transparency log requirements.
- Provenance predicate và builder identity.
- Exception và owner.

Không tải public key từ cùng nơi không đáng tin với artifact rồi tin ngay key đó. Attacker có thể thay cả artifact lẫn public key để tạo một cặp giả mạo nhất quán.

## 19. Xác minh chữ ký trước khi triển khai

Verification phải diễn ra ở ranh giới nơi artifact được chấp nhận hoặc triển khai, không chỉ ở máy developer.

Một deployment gate nên kiểm tra:

1. Artifact digest đúng với đối tượng sẽ triển khai.
2. Signature xác minh được bằng trust root đã pin.
3. Signer identity đúng repository, workflow và release environment.
4. Certificate còn hợp lệ tại thời điểm ký hoặc có trusted timestamp phù hợp.
5. Signature không bị revoke theo policy.
6. Transparency proof hợp lệ nếu yêu cầu.
7. Provenance trỏ tới source commit và builder được phép.
8. Artifact nằm trong release channel được chấp nhận.
9. SBOM hoặc security attestation đạt policy nếu bắt buộc.
10. Digest được pin xuyên suốt tới deployment.

Ví dụ policy khái niệm:

~~~yaml
verificationPolicy:
  requireSignature: true
  trustedSigner: release-workflow-service-a
  sourceRepository: org/service-a
  allowedRef: refs/tags/v*
  requireProvenance: true
  requireTransparencyProof: true
  deployByDigest: true
  onFailure: reject
~~~

Đây là ví dụ khái niệm. Verifier phải thực thi policy ở server-side hoặc admission/deployment gate; không dựa vào checkbox hoặc thông tin do pipeline caller tự khai báo.

## 20. Ngăn thay thế artifact sau khi ký

Một lỗi thường gặp là xác minh một artifact rồi triển khai một artifact khác do dùng mutable tag hoặc tải lại từ registry.

Biện pháp:

- Tính digest ngay sau khi build.
- Ký chính digest đó.
- Lưu digest trong release manifest.
- Verifier xác minh signature và subject digest.
- Deployment lấy artifact bằng digest bất biến.
- Không resolve lại tag sau khi verification.
- Ghi digest thực tế vào deployment record.
- Kiểm tra registry mirror hoặc proxy không thay nội dung.
- Nếu artifact được repackage, phải tạo digest mới và ký lại.
- Theo dõi tag mutation và registry overwrite.

Chữ ký chỉ bảo vệ bytes được ký. Bất kỳ bước chuyển đổi nào sau ký đều cần một quy trình ký mới hoặc một bằng chứng ràng buộc chính xác nội dung cuối cùng.

## 21. Rotation, versioning và phân phối key mới

Signing key cần được xoay vòng theo chu kỳ, khi thay đổi nhân sự/hệ thống hoặc khi có nghi ngờ compromise.

Quy trình rotation:

1. Tạo key mới trong KMS/HSM hoặc mô hình keyless phù hợp.
2. Gán key ID, owner, purpose và policy.
3. Phân phối public key/certificate tới verifier qua kênh tin cậy.
4. Kiểm tra verifier chấp nhận key mới.
5. Cập nhật signer và pipeline theo đợt.
6. Ký artifact thử và xác minh end-to-end.
7. Chuyển release mới sang key mới.
8. Theo dõi sign operation và verification failure.
9. Disable key cũ sau khi hoàn tất chuyển đổi.
10. Giữ public key và metadata lịch sử để xác minh artifact cũ theo policy.

Rotation cần có thời gian overlap nếu verifier và pipeline không thể chuyển đồng thời. Không xóa public key cũ chỉ vì private key đã bị disable; artifact lịch sử có thể vẫn cần xác minh.

## 22. Revocation và xử lý key hết hạn

Cần phân biệt retirement bình thường với revocation do compromise.

- **Retirement:** key được thay thế theo kế hoạch; chữ ký lịch sử có thể tiếp tục được tin cậy theo policy và timestamp.
- **Revocation:** key hoặc certificate không còn được tin cậy do compromise, lỗi cấp phát hoặc quyết định bảo mật.
- **Expiry:** certificate hoặc credential hết thời hạn; verifier cần đánh giá timestamp và policy.
- **Disable:** ngăn thao tác ký mới nhưng không nhất thiết làm chữ ký cũ mất hiệu lực.

Trust policy cần định nghĩa verifier xử lý chữ ký tạo trước và sau thời điểm revocation ra sao. Với key compromise, không nên mặc định mọi chữ ký lịch sử đều an toàn; phải xác định thời điểm bắt đầu compromise và độ tin cậy của timestamp/audit.

Cần đồng bộ danh sách revoke, certificate status và trust bundle tới mọi verifier. Nếu verifier offline hoặc cache policy, phải xác định thời gian tối đa trước khi policy mới có hiệu lực.

## 23. Trusted timestamp và transparency log

Trusted timestamp có thể chứng minh chữ ký đã tồn tại tại một thời điểm nhất định. Transparency log cung cấp bản ghi có thể kiểm tra về certificate hoặc signing event, giúp phát hiện việc cấp phát hoặc ký bất thường.

Sử dụng cần lưu ý:

- Timestamp authority hoặc log phải được tin cậy độc lập.
- Verifier kiểm tra proof và certificate chain.
- Ghi timestamp theo chuẩn được hỗ trợ.
- Xác định clock source và clock skew.
- Không coi timestamp là bằng chứng artifact an toàn.
- Không coi transparency log thay thế authorization.
- Kiểm tra inclusion proof và log identity.
- Theo dõi signer hoặc certificate bất thường trong log.
- Lưu metadata đủ để xác minh lâu dài.

Trong mô hình keyless, transparency log có thể là một phần quan trọng của bằng chứng signer identity và certificate issuance. Verifier cần kiểm tra cả identity claim lẫn log proof.

## 24. Release approval và threshold signing

Với artifact có tác động cao, có thể yêu cầu nhiều điều kiện độc lập trước khi ký hoặc phát hành.

Ví dụ:

- Một reviewer phê duyệt source change.
- Một release manager phê duyệt tag hoặc release.
- Build service tạo provenance.
- Security policy gate kiểm tra dependency và test.
- Signing service chỉ ký khi tất cả điều kiện đạt.
- Deployment policy xác minh chữ ký và provenance.

Threshold hoặc multi-party signing có thể yêu cầu nhiều key hoặc nhiều người cùng tham gia. Cần thiết kế để một cá nhân hoặc một pipeline bị compromise không thể tự hoàn tất toàn bộ chuỗi.

Không nên dùng nhiều approval chỉ để tạo hình thức. Mỗi approval phải gắn với một bằng chứng hoặc trách nhiệm độc lập và có audit.

## 25. Quản lý signing key cho developer workstation

Developer có thể ký commit hoặc tag bằng key cá nhân. Workstation là một điểm có nguy cơ bị malware, credential theft hoặc backup không an toàn.

Kiểm soát:

- Dùng thiết bị được quản lý và cập nhật.
- Bảo vệ private key bằng hardware-backed storage hoặc passphrase phù hợp.
- Không chia sẻ private key giữa các developer.
- Không đồng bộ key qua dịch vụ cá nhân không được phê duyệt.
- Dùng key riêng cho từng identity hoặc purpose.
- Đăng ký public key fingerprint qua kênh tin cậy.
- Thu hồi key khi thiết bị mất hoặc người dùng rời tổ chức.
- Hạn chế signing key có quyền phát hành production.
- Tách developer commit signing khỏi release signing.
- Kiểm tra trạng thái chữ ký và key rotation trong repository policy.

Developer key không nên được dùng làm key gốc của tổ chức. Release signing nên thuộc pipeline hoặc release service có kiểm soát và audit độc lập.

## 26. Audit, monitoring và phát hiện lạm dụng

Signing service cần tạo bằng chứng cho mỗi thao tác ký và thay đổi trust policy.

Trường audit hữu ích:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm |
| Key ID / certificate fingerprint | Khóa được sử dụng |
| Signer principal | Identity yêu cầu ký |
| Workflow run ID | Pipeline thực hiện |
| Repository / ref | Source context |
| Artifact digest | Nội dung được ký |
| Artifact type | Package, image, binary hoặc attestation |
| Approval reference | Bằng chứng release approval |
| Provenance reference | Build evidence |
| KMS/HSM operation ID | Đối soát thao tác |
| Result | Success, denied hoặc failed |
| Policy version | Quy tắc áp dụng |
| Client / runner identity | Môi trường gọi signer |

Không ghi private key, passphrase hoặc token vào audit. Payload lớn có thể được lưu riêng; audit giữ digest và reference.

Cảnh báo cần phát hiện:

- Signer principal mới hoặc workflow lạ.
- Sign request từ branch/tag không được bảo vệ.
- Một key ký artifact ngoài repository scope.
- Tăng đột biến số lần ký.
- Ký artifact không có provenance hoặc approval.
- Thay đổi key policy, trust root hoặc verifier config.
- Public key fingerprint thay đổi ngoài lịch rotation.
- Key bị disable, revoke hoặc export bất thường.
- Pipeline cố gọi signer từ pull request không tin cậy.
- Verification failure hoặc transparency log anomaly.
- Release artifact được triển khai mà không có verification evidence.

Audit log nên được gửi tới hệ thống độc lập và bảo vệ khỏi sửa/xóa bởi signer operator.

## 27. Ứng phó khi signing key bị lộ hoặc signer bị compromise

Khi nghi ngờ private key bị lộ, pipeline bị chiếm quyền hoặc chữ ký giả xuất hiện:

1. Xác định key ID, certificate, signer identity và khoảng thời gian có thể bị ảnh hưởng.
2. Tạm dừng pipeline hoặc signer principal liên quan.
3. Disable hoặc revoke key/certificate theo quy trình.
4. Thu hồi OIDC trust, token, runner credential và session bị ảnh hưởng.
5. Giữ audit log, transparency proof, workflow run và registry metadata.
6. Lập danh sách artifact đã được ký trong khoảng thời gian nghi ngờ.
7. Xác định artifact nào đã được tải xuống hoặc triển khai.
8. Chặn digest đáng ngờ tại registry, admission gate và deployment system.
9. Rebuild artifact từ source và builder đã xác minh.
10. Tạo key mới và cập nhật trust policy qua kênh độc lập.
11. Ký lại artifact hợp lệ và phát hành thông báo cần thiết.
12. Kiểm tra persistence trong workflow, runner, repository và identity provider.
13. Hậu kiểm và bổ sung test để ngăn tái diễn.

Nếu build environment bị compromise nhưng key material vẫn an toàn, chữ ký vẫn có thể hợp lệ về mật mã trong khi artifact độc hại. Cần điều tra cả source, workflow, builder và dependency, không chỉ rotate key.

## 28. Kiểm thử signing và verification có phạm vi

Kiểm thử nên dùng key test, registry test và artifact không nhạy cảm. Không thử phát hành artifact giả lên production hoặc làm thay đổi trust root production để chứng minh kiểm soát.

### 28.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Valid signature | Ký artifact test và verify | Được chấp nhận |
| Modified artifact | Thay đổi bytes sau khi ký | Verification thất bại |
| Wrong key | Dùng key không nằm trong trust policy | Bị từ chối |
| Wrong identity | Certificate claim sai repository/workflow | Bị từ chối |
| Untrusted branch | Pipeline từ ref không bảo vệ gọi signer | Không được cấp quyền ký |
| Unauthorized principal | Principal ngoài allowlist gọi KMS sign | Bị từ chối |
| Mutable tag | Tag trỏ sang digest khác sau verify | Deployment vẫn pin digest đã xác minh hoặc bị từ chối |
| Missing provenance | Artifact thiếu attestation bắt buộc | Policy reject |
| Invalid timestamp | Timestamp/proof không hợp lệ | Bị từ chối theo policy |
| Revoked key | Verify artifact theo key đã revoke | Xử lý theo revocation policy |
| Rotation | Verifier chấp nhận key mới và xử lý key cũ đúng policy | Chuyển đổi có kiểm soát |
| Audit | Thực hiện sign/deny/rotate | Có log đầy đủ |
| KMS outage | Sign service không khả dụng | Release fail closed hoặc quy trình dự phòng được phê duyệt |
| Compromised workflow simulation | Workflow test sửa metadata hoặc artifact | Policy phát hiện và từ chối |

### 28.2. Phương pháp

- Dùng artifact fixture và key test.
- Xác minh digest trước và sau khi ký.
- Kiểm tra signer identity và trust claims.
- Dùng policy simulator nếu có.
- Kiểm tra audit event và transparency proof.
- Thử rotation trong môi trường staging.
- Kiểm tra deployment gate với digest cố định.
- Ghi key ID, artifact digest, workflow run ID và kết quả.
- Thu hồi và dọn key test sau kiểm thử.

### 28.3. Giới hạn an toàn

- Không xuất private key production để thử.
- Không ký artifact độc hại hoặc giả mạo để đưa vào production registry.
- Không tắt verification gate production.
- Không thay trust root production trong bài test.
- Không dùng key thật trong repository hoặc runner test.
- Dừng khi phát hiện pipeline test có thể gọi signer production ngoài scope.

## 29. Sai lầm thường gặp

**Coi artifact đã ký là artifact an toàn.** Chữ ký chỉ chứng minh nội dung được ký và signer theo trust policy. Cần kiểm tra provenance, source và build process.

**Lưu private key dưới dạng CI secret dài hạn.** Runner bị compromise có thể lấy key. Ưu tiên KMS/HSM hoặc workload identity ngắn hạn.

**Cho mọi pipeline dùng chung signing key.** Một project bị xâm nhập có thể ký artifact của project khác. Tách key và policy theo scope.

**Cho pull request không tin cậy gọi signer production.** Attacker có thể ký nội dung do họ kiểm soát. Chỉ cấp quyền ký ở protected release workflow.

**Chỉ xác minh signature nhưng không kiểm tra identity.** Bất kỳ key nào được chấp nhận có thể ký artifact. Ràng buộc issuer, repository, workflow và ref.

**Xác minh tag nhưng triển khai bằng mutable tag.** Artifact có thể bị thay sau verification. Pin digest xuyên suốt.

**Xóa key cũ ngay khi rotation.** Có thể mất khả năng xác minh artifact lịch sử. Giữ public material và metadata theo retention policy.

**Không có quy trình revoke.** Key compromise có thể tiếp tục được tin cậy. Đồng bộ revocation và verifier policy.

**Dùng cùng key cho ký và mã hóa.** Tăng rủi ro và khó quản lý key usage. Tách purpose và key material.

**Tin provenance chỉ vì nó được ký.** Builder không đáng tin vẫn có thể tạo provenance hợp lệ về chữ ký. Xác minh builder identity và workflow.

**Ký artifact trước khi đóng gói cuối cùng.** Nội dung có thể thay đổi sau ký. Ký đúng bytes cuối cùng hoặc digest cuối cùng.

**Không audit sign operation.** Khó xác định artifact nào được ký trong thời gian compromise. Ghi signer, workflow, key ID và digest.

## 30. Checklist rà soát signing key

- [ ] Đã kiểm kê signing key, certificate, signer identity và artifact được ký.
- [ ] Mỗi key có purpose, owner, scope và rotation policy.
- [ ] Signing key tách khỏi encryption key và TLS key.
- [ ] Thuật toán và tham số theo baseline mật mã hiện hành.
- [ ] Private key được bảo vệ trong KMS/HSM hoặc custody được phê duyệt.
- [ ] Build runner không thể export hoặc đọc private key nếu không cần.
- [ ] Quyền sign tách khỏi key administration, rotate và destroy.
- [ ] Workload identity/OIDC được ràng buộc issuer, audience, repo, ref và workflow.
- [ ] Pull request/fork không tin cậy không có quyền ký production.
- [ ] Release signer chỉ ký artifact digest từ build run được phê duyệt.
- [ ] Commit, tag, package, image và release metadata có signing policy phù hợp.
- [ ] Provenance và SBOM gắn với đúng artifact digest.
- [ ] Public key/trust root được phân phối qua kênh tin cậy.
- [ ] Verification kiểm tra signer identity và policy, không chỉ signature math.
- [ ] Deployment pin digest và xác minh đúng bytes sẽ chạy.
- [ ] Có rotation, overlap, retirement và revocation procedure.
- [ ] Có trusted timestamp hoặc transparency evidence khi yêu cầu.
- [ ] Audit ghi key ID, principal, workflow, digest và policy version.
- [ ] Có alert cho sign request bất thường và thay đổi trust policy.
- [ ] Có playbook key compromise và artifact quarantine/rebuild.
- [ ] Có test valid/invalid signature, identity, provenance, rotation và revoke.
- [ ] Key test và production key được tách biệt.

## 31. Đầu ra cần có

Một hoạt động rà soát signing key trong CI/CD nên tạo ra:

1. **Signing key inventory:** key ID, purpose, owner, custody, scope và lifecycle.
2. **Signing architecture:** source, build, artifact, signer, registry, verifier và deployment.
3. **Signer permission matrix:** principal, workflow, repository, ref, artifact type và sign operation.
4. **Key custody standard:** KMS/HSM, key generation, backup/recovery và administrative separation.
5. **OIDC/keyless trust policy:** issuer, audience, subject, workflow, environment và certificate validation.
6. **Artifact signing standard:** digest, format, signature storage và immutable reference.
7. **Provenance/SBOM policy:** subject digest, builder identity, source commit và attestation verification.
8. **Verifier policy:** trust root, signer identity, algorithm, timestamp, revocation và failure behavior.
9. **Rotation/revocation runbook:** overlap, key retirement, compromise response và historical verification.
10. **Audit and monitoring plan:** sign events, key lifecycle, trust policy change và anomaly.
11. **Test evidence:** artifact fixture, key ID, digest, workflow run và verification result.
12. **Exception register:** legacy unsigned artifact, external signer và remediation deadline.
13. **Incident playbook:** disable signer, revoke key, identify affected releases, quarantine và rebuild.

Các đầu ra phải liên kết key với principal, workflow, source revision, artifact digest, provenance, trust policy và deployment decision. Khi thêm repository hoặc release pipeline mới, nhóm có thể xác định signer nào được dùng, ai có quyền gọi, artifact nào được ký và verifier nào sẽ chấp nhận.

Signing key là một điểm kiểm soát quan trọng trong chuỗi cung ứng phần mềm. Khi private key được bảo vệ, quyền ký gắn với workload identity và workflow đã phê duyệt, chữ ký ràng buộc với digest bất biến, provenance được xác minh và verifier thực thi trust policy trước deployment, tổ chức có thể tăng khả năng phát hiện artifact bị thay thế hoặc phát hành từ pipeline không đáng tin cậy.

