# Kiểm tra chữ ký tại điểm công bố và điểm triển khai

Chữ ký artifact chỉ có tác dụng bảo vệ chuỗi cung ứng khi consumer thực sự kiểm tra chữ ký trước khi đưa artifact vào kênh phát hành hoặc chạy trong môi trường đích. Việc tạo chữ ký trong build job chưa đủ: chữ ký có thể bị bỏ qua, được xác minh bằng khóa không đáng tin hoặc không gắn với đúng digest. Một pipeline an toàn cần có hai điểm kiểm tra rõ ràng: **publication gate** trước khi artifact được công bố/promote sang kênh phát hành và **deployment gate** trước khi artifact được triển khai hoặc thực thi.

Ở điểm công bố, hệ thống xác minh artifact đã lưu trong registry, chữ ký, danh tính signer, provenance và các điều kiện release policy. Ở điểm triển khai, deployment controller hoặc admission control xác minh lại đúng digest sẽ chạy, kiểm tra signer/provenance theo policy của môi trường đích và bảo đảm approval còn hiệu lực. Hai điểm này bảo vệ hai ranh giới khác nhau: đưa artifact vào kênh chính thức và đưa artifact vào môi trường đang vận hành.

Với `DEVSECOPS_PIPELINE_SECURITY`, việc kiểm tra phải dựa trên digest bất biến, trust policy được quản trị độc lập và bằng chứng có thể kiểm toán. Không coi việc lệnh ký chạy thành công là kết quả kiểm tra; không coi tag đã được duyệt là định danh nội dung; và không cho phép deployment tiếp tục chỉ vì artifact đã từng được xác minh ở một môi trường khác.

## 1. Hai điểm kiểm tra và mục tiêu bảo vệ

**Điểm công bố (publication point)** là thời điểm artifact được chuyển từ vùng build/staging sang release repository, release channel hoặc vị trí mà consumer có thể lấy để phát hành. Trước khi công bố, hệ thống cần xác nhận artifact đúng là sản phẩm của build được phép và đáp ứng các điều kiện bắt buộc. Upload vào một registry staging có thể diễn ra trước bước này; điều quan trọng là artifact chưa được quảng bá thành bản phát hành có thể sử dụng.

**Điểm triển khai (deployment point)** là thời điểm artifact được chọn để chạy trong staging, production, cluster, máy chủ hoặc thiết bị. Ở đây cần xác minh artifact thực tế được tham chiếu, policy của môi trường đích, approval và trạng thái trust hiện tại. Một artifact từng được công bố hợp lệ vẫn có thể bị thu hồi, signer có thể bị xâm nhập, policy có thể thay đổi hoặc một tag có thể bị trỏ sang nội dung khác.

| Điểm kiểm tra | Câu hỏi chính | Bằng chứng cần xem | Hành động khi không đạt |
|---|---|---|---|
| Sau build, trước publication | Artifact trong staging có đúng digest, signer và nguồn build được phép không? | Digest, artifact signature, provenance, scan/SBOM, policy result | Giữ trong quarantine, không promote |
| Sau promotion, trước release visibility | Nội dung ở release repository có giữ nguyên digest và bằng chứng không? | Digest nguồn/đích, signature/attestation có thể truy xuất, registry audit | Dừng công bố và điều tra sai lệch |
| Trước deployment | Đúng artifact đã được duyệt cho môi trường này chưa? | Digest, signer identity, provenance, scan freshness, approval, policy version | Từ chối admission hoặc giữ deployment |
| Khi runtime kéo image/package | Nội dung được tải có khớp digest đã kiểm tra không? | Digest immutable và kết quả xác minh tại control plane/runtime | Không chạy nội dung không khớp |

Không nhất thiết mọi tổ chức phải triển khai bốn service riêng. Tuy nhiên, cần xác định rõ ai kiểm tra, ở đâu, dùng policy nào và kết quả được lưu ở đâu tại từng ranh giới.

## 2. Phân biệt upload, publication và deployment

Đưa artifact lên registry không nhất thiết đồng nghĩa với công bố release. Có thể dùng registry hoặc namespace staging để lưu output trước khi policy gate hoàn tất. Publication là hành động làm artifact trở thành bản phát hành được consumer hoặc môi trường triển khai chấp nhận. Deployment là hành động đưa artifact vào môi trường thực thi.

Phân tách các trạng thái giúp pipeline xử lý thất bại an toàn:

- **Built:** builder tạo output và ghi nhận digest.
- **Staged/quarantined:** artifact đã lưu nhưng chưa được release consumer tin cậy.
- **Verified:** các bước xác minh chữ ký, provenance và policy đã đạt cho digest cụ thể.
- **Published/promoted:** artifact được đưa vào release channel sau khi gate đạt.
- **Deployable:** artifact còn đáp ứng policy của môi trường đích và có approval cần thiết.
- **Deployed:** môi trường đã triển khai đúng digest được phê duyệt.

Trạng thái `verified` không nên được biểu diễn bằng một tag có thể ghi đè hoặc một biến do build job tự đặt. Hãy lưu quyết định trong release controller/control plane, gắn với digest, policy version và thời điểm kiểm tra.

## 3. Xác định chính xác đối tượng cần xác minh

Trước khi kiểm tra chữ ký, cần biết chính xác đối tượng. Với file package, đối tượng có thể là byte của file. Với OCI image, đối tượng có thể là manifest hoặc image index. Với release bundle, đối tượng có thể là archive hoặc manifest liệt kê digest từng file.

Các trường cần giữ:

- Registry/repository hoặc vị trí artifact.
- Artifact name/type và phiên bản hiển thị.
- Digest đầy đủ cùng thuật toán.
- OCI index digest và platform manifest digest nếu là image đa nền tảng.
- Build run ID, source commit và producer workflow.
- Signature/attestation reference liên kết với digest.

Không dùng tên file, tag hoặc version string làm khóa duy nhất. Nếu release manifest mô tả nhiều file, phải xác minh chữ ký manifest và digest từng file theo danh sách cho phép; không bỏ qua file thừa trong archive.

Ví dụ tham chiếu OCI bất biến:

```text
registry.example.internal/team/service-api@sha256:<full-digest>
```

Digest phải được lấy từ registry hoặc metadata phát hành đã xác thực. Không nhận digest do job xử lý pull request tự khai báo rồi dùng làm đối tượng đã phê duyệt.

## 4. Trust policy phải độc lập với artifact được kiểm tra

Verifier cần có trust policy xác định signer, issuer, repository, workflow, builder và loại artifact được phép. Nếu job tạo artifact cũng có thể sửa trust policy hoặc thay public key mà verifier sử dụng, kiểm tra chữ ký có thể bị vô hiệu hóa.

Trust policy nên được lưu trong repository được bảo vệ hoặc dịch vụ quản trị policy có quyền ghi hạn chế. Thay đổi policy cần review, audit, phiên bản và thời điểm hiệu lực. Job untrusted không được phép:

- Thêm public key hoặc signer identity vào allowlist.
- Tắt bước verify hoặc đổi verifier sang chế độ permissive.
- Sửa issuer/subject condition để chấp nhận workflow khác.
- Hạ yêu cầu provenance hoặc bỏ qua scan/approval gate.
- Ghi đè kết quả xác minh được release controller sử dụng.

Verifier nên nhận policy từ control plane tin cậy và ghi policy version trong kết quả. Nếu policy không tải được hoặc không thể xác định phiên bản, trạng thái phải là `unknown/error` và được xử lý theo quy tắc đã định; không tự coi là pass.

## 5. Xác minh chữ ký gồm hai lớp

Một chữ ký có thể hợp lệ về mặt mật mã nhưng không được phép theo chính sách. Vì vậy, verification cần hai lớp:

1. **Cryptographic verification:** chữ ký khớp với nội dung/statement và public key hoặc certificate tương ứng; payload không bị thay đổi sau khi ký.
2. **Trust/policy verification:** signer identity, issuer, repository, workflow, ref, môi trường và mục đích ký nằm trong phạm vi được phép.

Ví dụ, một chứng thư do issuer hợp lệ cấp có thể thuộc về một repository khác. Nếu policy chỉ kiểm tra issuer mà không kiểm tra identity, workflow của dự án khác có thể ký artifact mà pipeline chấp nhận. Với key-based signing, public key đúng cũng chưa đủ nếu key đó chỉ được phép ký artifact staging nhưng đang được dùng để phát hành production.

Kết quả nên phân biệt ít nhất: chữ ký thiếu, chữ ký sai, signer không được phép, identity không khớp, subject digest không khớp, policy không tải được và bằng chứng hợp lệ. Các trạng thái khác nhau cần có thông báo và cách xử lý khác nhau.

## 6. Xác minh bằng key-based signing

Trong mô hình key-based, signer dùng private key được bảo vệ trong KMS/HSM hoặc signing service; verifier dùng public key hoặc certificate đã được phân phối qua kênh tin cậy. Không lấy public key từ chính artifact chưa xác minh rồi mặc định tin nó.

Quy trình:

1. Lấy public key từ trust store hoặc cấu hình verifier được quản trị.
2. Lấy chữ ký gắn với artifact digest.
3. Xác minh chữ ký trên đúng đối tượng.
4. Kiểm tra key ID, mục đích và trạng thái trust/rotation theo policy.
5. Đối chiếu key với loại artifact, repository và môi trường được phép.
6. Lưu kết quả cùng digest và policy version.

Ví dụ với Cosign và public key đã được phân phối tin cậy:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign verify --key /etc/release-trust/cosign.pub "$IMAGE"
```

Đây là mẫu lệnh minh họa; cần pin phiên bản Cosign và kiểm tra cách registry lưu chữ ký. Public key phải đến từ trust store được quản trị. Nếu key bị rotation hoặc thu hồi, verifier cần áp dụng policy mới và đánh giá các artifact đã ký trong khoảng thời gian ảnh hưởng.

## 7. Xác minh keyless/workload identity

Keyless signing dùng identity của workload được issuer xác thực, thường thông qua certificate ngắn hạn. Consumer cần kiểm tra issuer và certificate identity cụ thể, không chỉ kiểm tra rằng certificate được cấp bởi một CA được tin cậy.

Với Cosign, có thể ràng buộc identity và issuer khi xác minh:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign verify \
  --certificate-identity "https://ci.example.internal/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://issuer.example.internal" \
  "$IMAGE"
```

Các giá trị identity/issuer ở trên chỉ là ví dụ. Hãy lấy claim thực tế từ hệ thống OIDC và signer đang dùng, rồi đặt điều kiện chính xác theo repository, workflow, ref hoặc environment. Một regex identity quá rộng có thể chấp nhận workflow không được phép. Không dùng `--certificate-identity-regexp` với mẫu chung chung nếu không có lý do và kiểm thử rõ ràng.

Keyless không có nghĩa không cần quản lý trust. Cần bảo vệ issuer, OIDC audience, workflow permissions và điều kiện cấp token. Nếu job untrusted có thể yêu cầu identity được phép ký production, certificate hợp lệ vẫn có thể được cấp cho workflow sai.

## 8. Publication gate: xác minh trước khi quảng bá artifact

Một quy trình publication an toàn có thể triển khai theo các bước:

1. Build job tạo artifact trong runner/builder cô lập.
2. Artifact được tải vào registry staging hoặc quarantine; registry trả về digest.
3. Signing service ký đúng digest bằng identity được phép.
4. Builder hoặc control plane phát hành provenance gắn subject digest.
5. Scanner tạo SBOM và kết quả scan gắn cùng digest.
6. Release verifier xác minh chữ ký, signer identity, provenance, subject digest và policy.
7. Release controller kiểm tra scan, license, approval và ngoại lệ.
8. Nếu tất cả gate đạt, promote đúng digest sang release repository/channel.
9. Xác minh digest sau promotion và lưu release record.

Sơ đồ tham khảo:

```mermaid
flowchart TD
    A[Build trong runner cô lập] --> B[Push vào staging/quarantine]
    B --> C[Nhận digest từ registry]
    C --> D[Ký artifact và tạo provenance]
    D --> E[Tạo SBOM và scan attestation]
    E --> F[Publication verifier]
    F --> G{Signature, identity, provenance và security policy đạt?}
    G -- Không --> H[Giữ quarantine và tạo finding]
    G -- Có --> I[Promote đúng digest]
    I --> J[Kiểm tra digest tại release registry]
    J --> K[Đánh dấu published và lưu audit]
```

Artifact có thể được push trước khi ký vì registry staging cần có object để signer tham chiếu. Tuy nhiên, quyền truy cập staging và release channel phải tách biệt. Consumer không được coi artifact staging là đã phát hành chỉ vì nó tồn tại trong registry.

## 9. Publication verifier không nên chỉ tin build job

Build job thường chạy mã từ repository, script build và dependency. Nếu chính job đó vừa tạo artifact, vừa tự khai báo `signature_verified=true`, vừa ghi quyết định release, ranh giới kiểm soát bị gom vào một nơi.

Với release quan trọng, nên có thành phần kiểm tra độc lập:

- Build job chỉ được push vào staging và yêu cầu ký theo quyền hẹp.
- Signing service xác minh caller identity và chỉ ký đối tượng/nguồn được phép.
- Attestation service phát hành provenance từ dữ liệu build đã được xác thực.
- Release controller lấy artifact và bằng chứng từ registry/control plane, tự xác minh theo policy.
- Chỉ release controller hoặc promotion service được phép ghi vào release channel.

Độc lập không nhất thiết là một sản phẩm riêng. Có thể là một job riêng với identity và quyền tách biệt, nhưng job đó phải lấy policy và bằng chứng từ nguồn tin cậy, không sử dụng kết quả do job trước tự khẳng định.

## 10. Xác minh provenance tại điểm công bố

Publication gate cần kiểm tra provenance mô tả đúng artifact và đúng quy trình. Các claim thường cần đối chiếu:

- Subject digest khớp digest của artifact trong staging.
- Source repository/project thuộc allowlist.
- Commit SHA/ref thuộc nhánh hoặc tag được bảo vệ.
- Workflow definition và revision là phiên bản được review.
- Builder identity thuộc pool/service được quản trị.
- Build type và tham số đáp ứng policy.
- Invocation/run ID liên kết được với build record.
- Attestation signer được phép phát hành provenance.

Chỉ xác minh chữ ký provenance không đủ. Attestation có thể được ký bởi một identity hợp lệ nhưng chứa source hoặc builder không được phép. Verifier phải parse statement theo schema, kiểm tra subject và đánh giá claim.

Nếu provenance thiếu claim bắt buộc, hãy coi bằng chứng là không đầy đủ. Không suy ra builder từ tên artifact, tên runner hoặc một biến môi trường do job ghi ra.

## 11. Xác minh các bằng chứng bảo mật tại publication gate

Chữ ký và provenance chứng minh mối liên hệ với signer và quy trình tạo; chúng không thay thế security gate. Trước khi công bố, release controller nên kiểm tra kết quả gắn với cùng digest:

- SBOM phản ánh đúng artifact và có phạm vi tạo được ghi nhận.
- SCA kiểm tra dependency và advisory theo policy.
- Container/package scan kiểm tra nội dung thực tế.
- Secret scan và kiểm tra cấu hình phát hiện dữ liệu hoặc cấu hình không được phép.
- License decision đáp ứng nghĩa vụ phân phối.
- Test/security result thuộc đúng source revision và artifact.
- Ngoại lệ có approver, phạm vi và thời hạn còn hiệu lực.

Report cần có scanner/tool version, feed timestamp, policy version và subject digest. Nếu scanner lỗi hoặc kết quả `unknown`, policy phải quyết định rõ; không chuyển thành pass chỉ vì chữ ký report hợp lệ.

## 12. Promotion phải giữ nguyên digest hoặc tạo bằng chứng mới

Sau publication gate, artifact có thể được sao chép từ staging sang release registry hoặc từ registry nội bộ sang registry phân phối. Nếu nội dung không đổi và registry giữ nguyên object digest, chữ ký/attestation vẫn tham chiếu cùng digest. Nếu quá trình promotion repackage, convert hoặc thay đổi object được băm, digest mới xuất hiện.

Quy trình promotion:

1. Lấy artifact đã verified theo digest nguồn.
2. Sao chép/promote bằng cơ chế được kiểm soát.
3. Đọc digest ở registry đích.
4. So sánh đúng loại digest và xác nhận không đổi nếu yêu cầu copy nguyên vẹn.
5. Kiểm tra signature/attestation có thể truy xuất tại đích.
6. Nếu digest thay đổi, tạo liên kết chuyển đổi được xác thực và chạy lại các kiểm tra bắt buộc.
7. Lưu actor, thời gian, registry nguồn/đích, digest và kết quả.

Không chỉ copy tag rồi giả định nội dung giống nhau. Không sao chép nhãn `verified` nếu digest mới chưa được xác minh. Registry replication có thể cần đồng bộ referrers hoặc chữ ký; kiểm thử cả việc push, discover, pull và xác minh sau replication.

## 13. Deployment gate: xác minh ngay trước khi chạy

Deployment gate là điểm kiểm tra cuối trước khi artifact được đưa vào môi trường thực thi. Nó nên chạy trong deployment controller, admission controller hoặc thành phần quản trị có quyền chặn triển khai. Một bước shell trong cùng job có thể hữu ích, nhưng nếu người có quyền sửa manifest hoặc bỏ bước shell cũng có thể bỏ qua verification, enforcement chưa đủ độc lập.

Trước deployment, kiểm tra:

- Image/package được tham chiếu bằng digest bất biến.
- Digest thực tế khớp release record được phê duyệt.
- Artifact signature hợp lệ và signer identity được phép cho môi trường đích.
- Provenance subject/source/builder/workflow đáp ứng policy.
- Security scan và SBOM gắn đúng digest, còn đủ mới theo policy.
- Approval gắn đúng digest, target environment và thời hạn.
- Signer, key, issuer và policy không bị thu hồi hoặc thay đổi theo cách làm artifact mất trust.
- Artifact chưa bị quarantine hoặc revoke.

Deployment controller phải sử dụng đúng digest đã xác minh. Nếu cấu hình deployment dùng tag, hãy resolve tag một lần trong quy trình tin cậy, lưu digest được duyệt và triển khai bằng digest. Không để runtime tự resolve tag lại sau khi approval hoàn tất.

## 14. Kiểm tra lại ở staging và production

Staging và production có thể có policy khác nhau. Một artifact được phép chạy trong môi trường thử nghiệm có thể chưa đủ điều kiện production do thiếu approval, scan freshness, yêu cầu signer hoặc kiểm soát dữ liệu.

Ví dụ:

| Điều kiện | Staging | Production |
|---|---|---|
| Artifact digest và signature | Bắt buộc | Bắt buộc |
| Signer identity | Builder/release identity của staging được phép | Signer phát hành production được allowlist |
| Provenance | Source và builder hợp lệ | Source/ref/workflow/builder đáp ứng mức assurance cao hơn |
| Vulnerability policy | Có thể cho phép một số finding với thời hạn xử lý | Ngưỡng chặn chặt hơn theo policy tổ chức |
| Approval | Nhóm phát triển hoặc tự động theo quy trình | Người có thẩm quyền/environment approval |
| Scan freshness | Theo lịch release | Có thể yêu cầu đánh giá lại gần thời điểm deploy |
| Rollback artifact | Chỉ dùng digest đã được lưu và xác minh | Chỉ dùng digest đã được phê duyệt và còn được tin cậy |

Đây là ví dụ phân tầng, không phải ngưỡng bắt buộc. Tổ chức phải xác định policy thực tế. Không nên dùng kết quả `verified in staging` làm bằng chứng duy nhất cho production nếu policy hoặc thời điểm đánh giá khác nhau.

## 15. Enforce verification trong Kubernetes

Kubernetes không tự động xác minh chữ ký của mọi container image chỉ vì image được tham chiếu bằng digest. Digest giúp định danh nội dung, nhưng việc kiểm tra chữ ký/provenance cần được thực thi bởi admission controller, policy controller hoặc tích hợp runtime phù hợp.

Một mô hình thường dùng:

1. Deployment controller gửi Pod/Deployment manifest có image reference theo digest.
2. Admission control đọc image reference và truy vấn chữ ký/attestation liên quan.
3. Verifier kiểm tra signer identity, issuer, provenance và policy cho namespace/environment.
4. Nếu không đạt, admission từ chối tạo hoặc cập nhật workload.
5. Nếu đạt, Pod được tạo; runtime kéo image theo digest.
6. Audit log lưu policy version, digest, identity và quyết định.

Có thể dùng policy engine hoặc giải pháp như Sigstore Policy Controller, Kyverno hoặc Gatekeeper kết hợp verifier phù hợp. Khả năng và schema của từng giải pháp khác nhau; phải kiểm tra phiên bản, cách truy vấn registry, cách xác minh attestation và cách xử lý cache/offline.

Ví dụ policy mô tả bằng pseudocode:

```yaml
policy:
  scope:
    namespaces: ["production"]
  image_reference:
    require_digest: true
    deny_mutable_tag_only: true
  signature:
    required: true
    allowed_issuer: "https://issuer.example.internal"
    allowed_identity:
      - "https://ci.example.internal/workflows/release.yml@refs/heads/main"
  provenance:
    required: true
    allowed_repository: "https://scm.example.internal/team/service-api"
    allowed_builder: "https://ci.example.internal/builders/protected-release"
  security_evidence:
    require_sbom: true
    require_scan_attestation: true
  on_missing_or_invalid_evidence: deny
```

Đây là cấu trúc minh họa, không phải manifest native của một admission product. Không áp dụng nguyên trạng nếu công cụ không hỗ trợ các trường này. Cần ánh xạ thành policy được engine thực thi và kiểm thử với artifact giả.

## 16. Bảo vệ admission controller và policy engine

Admission controller là điểm chặn quan trọng; nếu nó bị tắt, cấu hình webhook bị sửa hoặc policy được thay đổi, verification có thể mất hiệu lực. Cần bảo vệ:

- Quyền sửa webhook, controller deployment, service account và policy resource.
- Trust store, public key, issuer allowlist và certificate identity condition.
- Registry credential dùng để đọc artifact/signature/attestation.
- Network path từ controller đến registry và transparency service.
- Cấu hình failure policy của webhook.
- Audit log cho quyết định allow/deny và thay đổi policy.
- Phiên bản controller, verifier và dependency của chúng.

Nếu webhook dùng `failurePolicy: Ignore`, lỗi kết nối hoặc timeout có thể khiến request tiếp tục mà không được kiểm tra. Với namespace production, cần đánh giá fail-closed hoặc một chế độ suy giảm có giới hạn, có cảnh báo và approval riêng. Không để một lỗi hạ tầng âm thầm biến verification thành optional.

Policy engine cần chạy bằng identity riêng, không nhận quyền deploy hoặc sửa workload vượt mức cần thiết. Tách quyền quản trị policy khỏi quyền tạo release để một job build không thể tự nới lỏng admission.

## 17. Kiểm tra tại máy chủ triển khai hoặc hệ thống không dùng Kubernetes

Không phải workload nào cũng chạy trong Kubernetes. Với VM, bare metal, serverless platform hoặc thiết bị edge, verification có thể được đặt trong deployment agent, package installer hoặc release controller.

Các yêu cầu chung:

- Deployment agent chỉ nhận artifact theo digest từ kho được phê duyệt.
- Xác minh signature và provenance trước khi cài đặt/chạy.
- Kiểm tra signer và policy phù hợp với môi trường/nhóm thiết bị.
- Ghi digest thực tế được cài đặt vào inventory và audit record.
- Không cho phép script triển khai thay artifact sau bước verify.
- Giới hạn quyền của agent và credential; tránh cho ứng dụng đang chạy có quyền sửa trust store.
- Nếu thiết bị offline, dùng bundle bằng chứng đã lưu và trust policy có phiên bản, cùng quy tắc hết hạn/thu hồi rõ ràng.

Package manager hoặc installer có thể hỗ trợ chữ ký riêng. Hãy xác định nó ký file, metadata repository hay package index; kiểm tra trust root và policy tương ứng. Không giả định chữ ký của repository metadata tự động xác minh mọi script hậu cài đặt hoặc cấu hình được tải riêng.

## 18. Chống TOCTOU giữa verify và deploy

TOCTOU (time-of-check to time-of-use) xảy ra khi đối tượng được kiểm tra và đối tượng thực sự sử dụng không còn giống nhau. Một ví dụ là pipeline xác minh tag `release`, sau đó tag bị thay trước khi cluster kéo image. Một ví dụ khác là file được verify trong workspace rồi một process khác ghi đè trước khi installer chạy.

Biện pháp:

- Verify bằng digest bất biến, không chỉ bằng tag hoặc tên file.
- Lưu digest được duyệt trong deployment record.
- Deploy đúng digest đã xác minh; không resolve lại tag.
- Giữ artifact immutable hoặc quyền ghi/xóa bị giới hạn sau publication.
- Trên file system, kiểm tra digest ngay trước khi cài đặt và hạn chế process khác ghi file.
- Với OCI, để runtime pull theo digest; kiểm tra digest/platform manifest thực tế nếu policy yêu cầu.
- Gắn approval với digest và environment, không gắn với version string đơn thuần.

Nếu artifact được tải nhiều lần, digest phải được xác minh trên nội dung cuối cùng mà deployment agent sử dụng. Không xác minh một file tạm rồi cài một file khác cùng tên.

## 19. Freshness của bằng chứng và thay đổi policy

Chữ ký và digest không hết giá trị chỉ vì thời gian trôi qua, nhưng trust policy và dữ liệu bảo mật có thể thay đổi. Signer có thể bị thu hồi; dependency có thể xuất hiện advisory mới; approval có thể hết hạn; builder có thể bị phát hiện đã xâm nhập.

Deployment policy nên xác định:

- Thời gian tối đa từ lần scan gần nhất đến deployment.
- Khi nào phải đánh giá lại advisory/feed.
- Cách xử lý signer/key/issuer bị thu hồi.
- Thời hạn approval và phạm vi môi trường.
- Policy version tối thiểu được chấp nhận.
- Cách đánh giá artifact cũ đang được triển khai khi có sự cố mới.
- Khi nào cần rebuild, rescan hoặc chỉ cần re-evaluate bằng chứng hiện có.

Không yêu cầu ký lại chỉ vì scan cần chạy lại nếu nội dung không đổi; có thể tạo scan attestation mới gắn cùng digest. Ngược lại, không dùng scan report cũ cho artifact digest khác chỉ vì cùng version. Freshness phải được đánh giá theo loại bằng chứng và policy, không áp dụng một thời hạn chung cho tất cả.

## 20. Xử lý signer/key bị thu hồi

Khi key hoặc workload identity bị xâm nhập, một chữ ký vẫn có thể kiểm tra được về mặt toán học. Verifier cần biết trạng thái trust và khoảng thời gian ảnh hưởng. Nếu signer bị thu hồi, policy phải xác định artifact nào cần bị từ chối, giữ lại hoặc xác minh lại.

Tại publication:

- Chặn signer bị thu hồi tạo release mới.
- Đánh giá lại artifact trong staging hoặc đã được publish trong khoảng thời gian nghi ngờ.
- Thu hồi release record hoặc chuyển artifact sang quarantine khi cần.

Tại deployment:

- Kiểm tra trust store/policy mới trước khi triển khai.
- Từ chối artifact có signer không còn được chấp nhận theo policy.
- Xác định workload đang chạy có cần rollback/redeploy hay không.
- Lưu quyết định và lý do, không chỉ ghi “signature failed”.

Nếu hệ thống offline chưa nhận được trust policy mới, cần có cơ chế phân phối revocation/denylist và giới hạn thời gian sử dụng policy cũ. Không coi bản trust store cũ là hợp lệ vô thời hạn.

## 21. Xử lý khi registry hoặc dịch vụ xác minh không khả dụng

Publication/deployment có thể không truy cập được registry, transparency log, issuer hoặc policy service. Đây là lỗi kiểm soát, không phải kết quả chữ ký hợp lệ.

Policy nên phân loại:

- **Verified:** mọi bằng chứng bắt buộc đã được lấy và kiểm tra.
- **Rejected:** chữ ký sai, signer không được phép, digest/subject không khớp hoặc claim vi phạm policy.
- **Unknown/unavailable:** không thể lấy bằng chứng hoặc policy service; chưa thể kết luận.
- **Expired/stale:** bằng chứng có nhưng quá cũ hoặc policy không còn chấp nhận.

Với production, thường nên fail-closed khi thiếu bằng chứng bắt buộc. Nếu có cơ chế offline, cần bundle đã xác minh trước, trust policy có chữ ký/phiên bản, giới hạn thời gian và quy trình cập nhật revocation. Không cache một kết quả `pass` vô thời hạn.

Với môi trường phát triển ít rủi ro, tổ chức có thể cho phép tiếp tục theo chế độ suy giảm có thời hạn, nhưng phải ghi rõ trạng thái `unknown`, tạo audit event và yêu cầu đánh giá bù trước khi promotion. Không được hiển thị trạng thái degraded như verified.

## 22. Lưu audit record cho publication và deployment

Mỗi quyết định cần có thể tái dựng: artifact nào được kiểm tra, bằng chứng nào đã dùng, policy nào áp dụng và ai/điều gì cho phép hành động.

Audit record nên có:

- Artifact repository, name, type và digest đầy đủ.
- Source repository, commit, workflow, run ID và builder identity.
- Signature reference, signer identity, issuer và verification result.
- Provenance/SBOM/scan attestation reference cùng subject digest.
- Scanner version, feed timestamp, policy version và finding summary.
- Approval identity, environment, thời điểm và expiry.
- Publication/promotion actor, registry nguồn/đích và digest sau promotion.
- Deployment controller/cluster/namespace/target và digest thực tế đã chạy.
- Decision (allow/deny/unknown), lý do và thời điểm.

Audit record cần được lưu ở nơi job không tin cậy không thể sửa. Không đưa private key, token hoặc secret vào log. Có thể lưu reference đến bundle/attestation thay vì sao chép toàn bộ payload, miễn là bằng chứng còn truy cập được trong thời hạn retention.

## 23. Ví dụ luồng release và deploy bằng digest

Pseudocode sau mô tả cách một release controller và deployment controller sử dụng cùng digest:

```text
# Publication gate
candidate = registry.fetch(staging_reference)
digest = registry.resolve_digest(candidate)

verify_artifact_signature(candidate, digest, publication_trust_policy)
verify_provenance(candidate, digest, approved_source_and_builder)
verify_sbom_and_scan(candidate, digest, publication_security_policy)
verify_release_approval(digest, release_environment)

registry.promote_by_digest(candidate, digest, release_repository)
assert registry.resolve_digest(release_repository, digest) == digest
record_publication_decision(digest, policy_version, evidence_refs)

# Deployment gate
requested = deployment_manifest.image
require_digest_reference(requested)
deploy_digest = parse_digest(requested)

verify_artifact_signature(requested, deploy_digest, environment_trust_policy)
verify_provenance(requested, deploy_digest, environment_source_policy)
recheck_security_evidence(deploy_digest, current_policy)
verify_approval(deploy_digest, target_environment)

admit_and_run_exact_digest(deploy_digest)
record_deployment(deploy_digest, cluster, namespace, decision)
```

Đây là logic minh họa, không phải API cụ thể. `resolve_digest` chỉ được dùng trong bước tin cậy để cố định candidate; deployment manifest cuối cùng phải chứa digest. Mỗi hàm verify phải xác minh chữ ký lẫn claim theo policy, không chỉ kiểm tra sự tồn tại của signature.

## 24. Ma trận lỗi và cách phản ứng

| Phát hiện | Publication gate | Deployment gate |
|---|---|---|
| Digest không khớp | Giữ artifact trong quarantine, kiểm tra registry/build output | Từ chối chạy; không kéo theo tag thay thế |
| Chữ ký thiếu hoặc sai | Không promote; yêu cầu ký lại từ producer tin cậy sau điều tra | Admission deny hoặc giữ deployment |
| Signer không nằm trong allowlist | Từ chối release; kiểm tra workflow/key identity | Từ chối dù chữ ký toán học hợp lệ |
| Provenance thiếu/sai source hoặc builder | Yêu cầu tạo lại bằng chứng từ builder được phép | Không triển khai artifact không truy nguyên được |
| Scan fail | Giữ release, xử lý finding hoặc exception hợp lệ | Chặn deploy theo policy hiện hành |
| Scan/provenance stale | Chạy đánh giá lại hoặc tạo attestation mới | Re-evaluate trước khi triển khai |
| Approval hết hạn/sai environment | Không publish vào channel cần approval | Từ chối deployment hoặc yêu cầu approval mới |
| Registry/policy service unavailable | Giữ trạng thái unknown; không công bố theo fail-closed policy | Fail closed hoặc dùng offline bundle còn hiệu lực theo policy |
| Digest đổi sau promotion | Dừng release, kiểm tra transform/copy | Từ chối digest không khớp release record |
| Signer/key bị thu hồi | Quarantine và đánh giá lại artifact bị ảnh hưởng | Từ chối theo trust policy mới; đánh giá workload đang chạy |

Không nên tự động ký lại artifact chỉ để làm cho verification pass. Nếu nội dung hoặc nguồn có vấn đề, cần xác định nguyên nhân, build lại từ source được phê duyệt và tạo digest/bằng chứng mới.

## 25. Kiểm thử publication và deployment enforcement

Kiểm thử cần chứng minh policy thực sự chặn các trường hợp không hợp lệ, không chỉ xác nhận happy path. Dùng artifact giả, signer canary và môi trường staging; không dùng khóa hoặc credential production cho test âm tính.

Test case tối thiểu:

- Artifact đúng digest, signer đúng identity và provenance đạt policy được công bố/triển khai.
- Artifact bị thay sau khi ký bị từ chối.
- Chữ ký hợp lệ từ repository/workflow khác bị từ chối.
- Provenance có subject digest khác artifact bị từ chối.
- Source commit hoặc builder không được allowlist bị từ chối.
- Artifact có scan finding vượt ngưỡng không được promote dù signature hợp lệ.
- Tag mutable bị thay sau approval không làm thay đổi digest được triển khai.
- Artifact được copy sang registry khác phải giữ digest và bằng chứng hoặc bị đánh giá lại.
- Approval cho staging không được dùng cho production nếu policy yêu cầu approval riêng.
- Signer bị thu hồi hoặc policy version cũ bị từ chối.
- Registry/policy service timeout tạo trạng thái unknown và thực thi đúng fail policy.
- Admission controller bị mất kết nối không âm thầm cho Pod production chạy.

Lưu test result, verifier/controller version, trust policy version và digest test. Thực hiện lại khi nâng cấp registry, Cosign, admission controller, issuer hoặc schema attestation.

## 26. Checklist tại điểm công bố

Trước khi promote artifact sang release channel, hãy xác nhận:

- [ ] Candidate đã được lưu trong staging/quarantine và định danh bằng digest đầy đủ.
- [ ] Digest được lấy từ registry hoặc metadata tin cậy, không chỉ từ tag.
- [ ] Chữ ký artifact xác minh thành công trên đúng digest.
- [ ] Signer identity, issuer và quyền ký phù hợp với repository/workflow/release channel.
- [ ] Provenance subject khớp digest; source commit, workflow và builder đáp ứng policy.
- [ ] SBOM, scan, license và test evidence tham chiếu cùng digest.
- [ ] Security findings và trạng thái unknown được xử lý theo policy.
- [ ] Approval và ngoại lệ có phạm vi, approver, thời hạn hợp lệ.
- [ ] Release controller tự đánh giá policy; build job không tự quyết định pass.
- [ ] Promotion giữ digest hoặc tạo bằng chứng mới nếu nội dung thay đổi.
- [ ] Registry release bảo vệ quyền ghi/xóa và audit thao tác.
- [ ] Publication decision, evidence references và policy version được lưu.

## 27. Checklist tại điểm triển khai

Trước khi cho workload chạy, hãy xác nhận:

- [ ] Deployment tham chiếu image/package bằng digest bất biến.
- [ ] Digest khớp release record đã được công bố và phê duyệt.
- [ ] Chữ ký được xác minh theo trust policy của môi trường đích.
- [ ] Signer identity và issuer vẫn được chấp nhận, không nằm trong denylist/revocation policy.
- [ ] Provenance source, builder, workflow và subject digest đạt policy.
- [ ] SBOM/scan evidence gắn đúng digest và còn đủ mới theo yêu cầu.
- [ ] Approval gắn đúng digest, namespace/cluster/environment và chưa hết hạn.
- [ ] Admission/deployment controller thực thi verification độc lập với manifest do ứng dụng cung cấp.
- [ ] Lỗi verifier, registry hoặc policy service không bị biến thành pass mặc định.
- [ ] Runtime kéo đúng digest; không resolve lại tag sau khi xác minh.
- [ ] Audit record lưu quyết định, digest thực tế, controller và policy version.
- [ ] Có quy trình thu hồi artifact và đánh giá workload đang chạy khi signer/builder bị xâm nhập.

## 28. Nguyên tắc áp dụng

Hãy đặt một publication gate trước khi artifact trở thành bản phát hành chính thức và một deployment gate ngay trước khi artifact được chạy. Cả hai gate đều xác minh digest bất biến, chữ ký, danh tính signer và provenance theo trust policy độc lập. Publication gate còn kiểm tra scan, SBOM, license, approval và promotion integrity; deployment gate kiểm tra lại policy hiện hành, freshness, approval của môi trường và digest thực tế sẽ chạy.

Không dựa vào tag mutable, không coi `cosign sign` thành công là đã verify, và không mặc định Kubernetes tự kiểm tra chữ ký. Dùng release controller và admission/deployment enforcement có quyền riêng, bảo vệ trust store và audit log, kiểm thử cả trường hợp sai chữ ký, sai identity, sai subject, stale evidence và dịch vụ xác minh không khả dụng. Chỉ công bố hoặc triển khai đúng digest đã được xác minh và phê duyệt; nếu bằng chứng thiếu hoặc không khớp, giữ artifact và xử lý theo quy trình thay vì bỏ qua kiểm soát.
