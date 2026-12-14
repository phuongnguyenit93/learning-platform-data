# Xác minh danh tính bên ký, nguồn tin cậy và điều kiện chấp nhận

Trong pipeline CI/CD, sự hiện diện của chữ ký không đủ để cho phép phát hành hoặc triển khai artifact. Bên nhận phải xác định chữ ký được tạo bởi ai, danh tính đó được xác thực dựa trên nguồn tin cậy nào, signer có được phép ký loại artifact này trong ngữ cảnh hiện tại hay không, và bằng chứng còn đáp ứng chính sách tại thời điểm xác minh hay không.

Cần tách ba bước:

- **Xác thực chữ ký:** chữ ký có hợp lệ trên đúng nội dung hoặc digest không?
- **Xác minh danh tính:** khóa hoặc certificate dùng để ký thuộc về principal/workload nào, và chuỗi tin cậy có hợp lệ không?
- **Ủy quyền ký:** principal đó có được phép ký artifact này cho repository, workflow, branch, môi trường và mục đích phát hành cụ thể không?

Một chữ ký có thể hợp lệ về mặt toán học nhưng được tạo bởi khóa không nằm trong trust store. Một certificate có thể được cấp bởi CA được tin cậy nhưng identity bên trong không thuộc workflow phát hành được phê duyệt. Một workload có thể có danh tính đúng nhưng chỉ được phép ký artifact staging, không được phép ký release production. Policy cần kiểm tra cả ba lớp trước khi chấp nhận.

Bài học này tập trung vào xác minh danh tính bên ký, thiết lập nguồn tin cậy và định nghĩa điều kiện chấp nhận. Nội dung áp dụng cho chữ ký artifact, container image, package, SBOM, provenance và attestation trong chuỗi cung ứng phần mềm.

## 1. Mô hình quyết định tin cậy

Một quyết định chấp nhận chữ ký cần trả lời các câu hỏi theo thứ tự:

1. Nội dung được xác minh là artifact hoặc statement nào?
2. Chữ ký có hợp lệ trên đúng nội dung đó không?
3. Khóa/certificate có thể liên kết với danh tính nào?
4. Danh tính đó được xác thực qua trust root hoặc issuer nào?
5. Trust root có nằm trong tập nguồn được tổ chức chấp nhận không?
6. Principal có được phép ký loại artifact và phạm vi này không?
7. Các claim về repository, workflow, ref, environment và builder có đạt policy không?
8. Certificate/key có hợp lệ tại thời điểm ký và chưa bị thu hồi theo chính sách không?
9. Attestation có gắn với đúng digest, đúng run và đúng ngữ cảnh không?
10. Policy version hiện tại có chấp nhận bằng chứng này không?

Có thể biểu diễn quyết định như sau:

~~~text
ACCEPT IF
  signature_valid == true
  AND signer_identity_verified == true
  AND trust_root IN approved_trust_roots
  AND signer_authorized_for_artifact == true
  AND source_and_workflow_claims_match_policy == true
  AND certificate_or_key_status_is_acceptable == true
  AND attestation_subject_digest == artifact_digest
ELSE REJECT
~~~

Đây là logic khái niệm. Tên claim, cách xác minh certificate, trạng thái thu hồi và cấu trúc policy phụ thuộc hệ thống ký. Không nên thay thế các điều kiện bằng một kết quả boolean chung như verified=true nếu không biết công cụ đã kiểm tra những gì.

## 2. Phân biệt signer, key, certificate và trust root

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Thành phần | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| Signer | Người, service hoặc workload yêu cầu ký | Principal nào thực hiện thao tác ký? |
| Private key | Bí mật dùng tạo chữ ký | Khóa nào đã ký dữ liệu? |
| Public key | Phần công khai để xác minh chữ ký | Chữ ký có khớp với khóa này không? |
| Certificate | Tài liệu ràng buộc public key với identity và thời hạn | CA/issuer nào xác nhận mối liên hệ này? |
| Trust root | Khóa/CA/issuer được bên xác minh cấu hình tin cậy | Vì sao bên xác minh chấp nhận chuỗi certificate hoặc identity này? |
| Trust policy | Quy tắc chấp nhận signer theo ngữ cảnh | Identity nào được phép ký artifact nào? |

Key ID chỉ giúp nhận diện khóa, không chứng minh khóa thuộc về một tổ chức hoặc workflow cụ thể. Certificate có thể ràng buộc public key với một identity, nhưng certificate chỉ đáng tin khi chain được xây dựng tới trust root được chấp nhận và các điều kiện khác đạt. Trust root không tự cấp quyền cho mọi identity nằm dưới nó.

Một CA được tin cậy có thể cấp certificate cho nhiều dịch vụ và tổ chức. Bên xác minh vẫn phải kiểm tra subject/SAN, issuer, usage, thời hạn và policy của identity. Tương tự, một OIDC issuer có thể phục vụ nhiều repository; chỉ tin issuer là chưa đủ để cấp quyền ký.

## 3. Xác thực chữ ký trước khi xét danh tính

Bước đầu tiên là xác minh chữ ký trên đúng payload hoặc digest. Cần biết rõ công cụ đang xác minh:

- File artifact trực tiếp hay digest của artifact.
- Manifest hay image index.
- Payload attestation hay envelope chứa payload.
- Thuật toán ký và định dạng serialization.
- Cách canonicalize dữ liệu nếu định dạng yêu cầu.
- Certificate/key được chọn để xác minh.
- Có kiểm tra chữ ký trên đúng bytes hay không.

Không xác minh chữ ký của một file checksum rồi mặc định mọi file cùng thư mục đều được xác thực. Không xác minh chữ ký của manifest rồi deploy tag có thể trỏ đến manifest khác. Subject trong statement cần liên kết tới digest của chính artifact sẽ được publish hoặc deploy.

Nếu chữ ký không hợp lệ, sai payload, thiếu dữ liệu cần thiết hoặc digest không khớp, dừng tại bước này. Không cố gắng khắc phục bằng cách nới lỏng trust policy hoặc bỏ qua lỗi xác minh.

## 4. Nguồn tin cậy và trust root

Trust root là điểm bắt đầu để xác định certificate hoặc identity có thể được chấp nhận. Tùy mô hình, trust root có thể là:

- Root CA hoặc tập CA được quản lý.
- Public key được pin và phân phối qua kênh tin cậy.
- OIDC issuer cùng discovery metadata và signing keys được xác minh.
- Fulcio hoặc CA cấp certificate ngắn hạn trong mô hình keyless.
- Trust configuration của dịch vụ ký hoặc transparency framework.
- Danh tính service account/workload được nền tảng cloud xác thực.

Trust root phải được thiết lập ngoài luồng mà artifact không tin cậy có thể sửa. Nếu workflow build có quyền cập nhật trust store mà deployment gate sử dụng, attacker có thể thêm key của mình rồi ký artifact giả. Cần quản lý trust configuration bằng repository/permission riêng, review độc lập và audit.

Không lấy public key hoặc CA bundle từ cùng một nơi không được xác thực với artifact rồi coi đó là trust root. Phải có bootstrap channel: cấu hình do tổ chức quản lý, package hệ điều hành được xác minh, secret/config management có kiểm soát hoặc trust store của nền tảng.

## 5. Xây dựng và xác minh certificate chain

Trong mô hình certificate-based, bên xác minh kiểm tra chuỗi từ certificate signer qua intermediate CA đến trust anchor. Các kiểm tra thường gồm:

- Chữ ký của từng certificate trong chain.
- Chain kết thúc tại trust anchor được chấp nhận.
- Thời hạn notBefore/notAfter.
- Key usage và extended key usage phù hợp.
- Basic constraints và path length của CA.
- Name constraints hoặc policy constraints nếu được sử dụng.
- Subject Alternative Name (SAN) và identity cần thiết.
- Trạng thái thu hồi theo cơ chế được policy yêu cầu.
- Algorithm và key size đáp ứng chuẩn hiện hành.

Certificate chain hợp lệ chỉ xác nhận issuer đã phát hành certificate theo trust model đó. Bên xác minh vẫn cần kiểm tra identity trong certificate có đúng signer mong đợi hay không và principal có được phép ký artifact hiện tại không.

Không chỉ kiểm tra Common Name nếu hệ thống dùng SAN hoặc URI identity. Tên hiển thị có thể không duy nhất hoặc không đủ ổn định. Policy cần chọn trường identity có ý nghĩa bảo mật và được issuer bảo đảm.

## 6. Xác minh identity trong certificate

Certificate có thể chứa identity dưới dạng DNS SAN, URI SAN, email SAN hoặc subject fields tùy hệ thống. Đối với workload CI/CD, URI SAN hoặc claim tương đương thường có thể mô tả repository, workflow hoặc workload identity rõ hơn tên chung.

Khi đánh giá identity, cần xác định:

- Trường nào chứa danh tính chính thức.
- Issuer nào phát hành certificate.
- Giá trị có được bảo đảm duy nhất không.
- Claim có thay đổi khi repository đổi tên hoặc workflow di chuyển không.
- Có chứa tổ chức, repository, workflow, ref hoặc environment không.
- Có thể phân biệt workflow production với workflow pull request không.
- Identity có bị giả mạo bằng dữ liệu do job tự khai báo không.

Không dùng substring match rộng như chỉ tìm tên repository trong certificate identity. Ví dụ, chuỗi chứa payments có thể khớp nhiều repository hoặc tổ chức khác nhau. Ưu tiên so khớp exact value hoặc biểu thức có ranh giới rõ và đã được kiểm thử.

Nếu issuer không cung cấp claim đủ chi tiết để phân biệt workflow production, cần bổ sung kiểm soát ở trust policy khác, tách signing service/role hoặc dùng một issuer/builder identity riêng.

## 7. Xác minh workload identity và OIDC issuer

Trong mô hình keyless, workload thường nhận token OIDC từ nền tảng CI/CD. Signing service hoặc CA xác minh token rồi cấp certificate ngắn hạn hoặc thực hiện ký thay workload.

Các thuộc tính cần kiểm tra:

- Issuer chính xác.
- Audience dành cho dịch vụ ký.
- Subject claim.
- Organization/tenant ID.
- Repository ID/name.
- Workflow identity hoặc reusable workflow.
- Commit/ref và event type.
- Environment và approval context nếu có.
- Token expiration, issued-at và các claim thời gian.
- Signing service có xác minh chữ ký token và key discovery đúng cách không.

Audience giới hạn nơi token được sử dụng. Subject và các claim khác giới hạn workload. Không chấp nhận token chỉ vì nó đến từ issuer quen thuộc. Cần bảo đảm token được cấp cho đúng audience và chứa identity đúng với policy.

Không giả định claim có tên hoặc cấu trúc giống nhau giữa GitHub Actions, GitLab CI, cloud build service và hệ thống nội bộ. Lấy token mẫu từ job thử nghiệm không có quyền production, đối chiếu tài liệu issuer và kiểm tra cấu hình thực tế.

## 8. Ràng buộc signer với repository và tổ chức

Một signer được phép ký artifact phải thuộc đúng miền quản trị. Trust policy nên xác định tổ chức và repository bằng định danh ổn định khi issuer hỗ trợ.

Các điều kiện có thể gồm:

- Organization hoặc tenant ID được phê duyệt.
- Repository ID hoặc namespace đầy đủ.
- Repository owner.
- Repository không phải fork ngoài tổ chức.
- Repository được bảo vệ bằng branch ruleset.
- Repository thuộc inventory được phép phát hành.
- Chủ sở hữu repository chịu trách nhiệm về workflow và dependency.

Tên repository có thể đổi hoặc chuyển quyền sở hữu. Cần xác minh hành vi claim khi đổi tên/transfer và cập nhật policy có chủ đích. Nếu chỉ dựa vào tên ngắn, một repository khác cùng tên trong namespace khác có thể bị chấp nhận nhầm.

Với nhiều repository, dùng allowlist có quản lý hoặc role/signer identity riêng theo sản phẩm. Tránh wildcard toàn tổ chức nếu chỉ một nhóm repository được phép ký production.

## 9. Ràng buộc signer với workflow và nguồn thực thi

Repository được phê duyệt vẫn có thể chứa workflow thử nghiệm, workflow từ pull request và workflow release. Không phải workflow nào trong repository cũng được phép ký.

Trust policy cần xác định workflow hoặc build definition được phép:

- Workflow path hoặc workflow identity.
- Repository chứa workflow.
- Reusable workflow và revision được pin.
- Commit/ref của workflow nếu issuer cung cấp.
- Event type và nguồn trigger.
- Branch/tag được bảo vệ.
- Environment production hoặc release.
- Workflow revision đã được review.
- Quyền sửa workflow được giới hạn bằng review/CODEOWNERS hoặc cơ chế tương đương.

Nếu certificate chỉ nhận diện repository, bất kỳ workflow nào có thể yêu cầu ký trong repository đó có thể được chấp nhận. Khi signer identity không đủ phân biệt, hãy tách signing permission theo role hoặc service riêng cho release workflow.

Workflow có thể gọi reusable workflow bên ngoài. Cần xác minh cả nguồn reusable workflow và revision của nó; không chỉ kiểm tra file wrapper trong repository ứng dụng.

## 10. Ràng buộc signer với branch, tag và event

Signer cho release nên chỉ được cấp trong ngữ cảnh source đã qua kiểm soát. Một branch name hoặc tag pattern là điều kiện cần nhưng chưa chắc đủ.

Các điều kiện có thể gồm:

- Ref là branch được bảo vệ.
- Commit đã được merge qua review bắt buộc.
- Tag do principal được phép tạo và không thể bị thay thế trái phép.
- Event không phải pull request từ fork.
- Release workflow chạy từ repository chính thức.
- Commit SHA trong provenance khớp commit được phê duyệt.
- Branch protection/ruleset đang có hiệu lực.
- Không chấp nhận ref do workflow input tùy ý truyền vào nếu không xác minh.

Tên tag như v* chỉ là pattern. Nó không chứng minh tag được tạo bởi người có quyền, không bị force-update và trỏ đến commit đã review. Hãy kiểm tra tag protection, signature nếu áp dụng và commit SHA thực tế.

## 11. Ràng buộc signer với environment và approval

Production signing có thể cần gắn với environment được bảo vệ. Tuy nhiên, claim environment chỉ có giá trị khi nền tảng bảo đảm token được phát hành sau khi điều kiện approval đã đạt.

Cần xác minh:

- Environment name và định danh ổn định nếu có.
- Branch/tag được phép vào environment.
- Required reviewers hoặc approval group.
- Thời điểm token được cấp so với approval.
- Người phê duyệt và trạng thái approval.
- Workflow có thể bỏ qua environment protection bằng đường chạy khác không.
- Role/signing service có kiểm tra environment claim không.
- Staging và production có signer identity hoặc permission tách biệt không.

Không để job pull request tự chọn environment production và nhận quyền ký. Signing service nên yêu cầu identity từ workflow release đã qua gate, với claim environment được issuer xác thực.

## 12. So khớp identity chính xác và tránh wildcard nguy hiểm

Policy identity thường thất bại do điều kiện quá rộng hoặc quá phụ thuộc tên hiển thị.

Thực hành tốt:

- Ưu tiên exact match cho issuer, audience, repository ID và signer identity.
- Nếu dùng wildcard, giới hạn một phần có ranh giới rõ, được giải thích và kiểm thử.
- Không dùng pattern chỉ dựa vào substring.
- Không chấp nhận mọi subject thuộc một issuer.
- Không chấp nhận mọi repository thuộc tổ chức nếu role chỉ dành cho một số repo.
- Không chấp nhận mọi workflow trong repo khi chỉ release workflow được ký.
- Tách policy staging và production.
- Lưu policy version và người review.
- Kiểm thử các giá trị gần giống nhưng không hợp lệ.

Ví dụ logic policy:

~~~text
issuer == approved_ci_issuer
AND audience == approved_signing_service
AND organization_id == approved_org_id
AND repository_id == approved_repository_id
AND workflow_identity == approved_release_workflow
AND ref == protected_release_ref
AND environment == production
~~~

Đây là logic khái niệm. Cú pháp thực tế phụ thuộc IAM, CA hoặc signing service. Cần xác minh cách wildcard, case sensitivity, URI normalization và claim mapping hoạt động.

## 13. Xác minh thời hạn certificate và thời điểm ký

Certificate ngắn hạn giảm thời gian sử dụng nếu token hoặc certificate bị lộ, nhưng bên xác minh cần xử lý thời gian đúng cách.

Các kiểm tra:

- notBefore và notAfter của certificate.
- issued-at và expiration của token nếu dùng OIDC.
- Thời điểm ký hoặc tạo attestation.
- Clock skew được cho phép.
- Thời điểm certificate bị thu hồi.
- Chính sách xác minh chữ ký sau khi certificate hết hạn.
- Timestamp hoặc transparency log evidence nếu hệ thống hỗ trợ.

Một certificate hết hạn hôm nay không nhất thiết làm chữ ký được tạo hợp lệ trong thời hạn trước đó trở nên vô hiệu; quyết định phụ thuộc policy, timestamp, revocation và bằng chứng thời gian. Ngược lại, không thể chỉ dựa vào timestamp tự khai báo trong payload để chứng minh chữ ký được tạo trước khi key bị lộ.

Với release cần xác minh dài hạn, lưu timestamp/transparency evidence và metadata certificate. Định nghĩa rõ liệu policy chấp nhận chữ ký lịch sử sau khi certificate hết hạn hay không, và điều kiện nào khiến evidence phải bị thu hồi hồi tố.

## 14. Thu hồi key, certificate và signer identity

Khi key hoặc identity bị xâm nhập, cần ngăn các chữ ký mới và xác định các artifact đã ký trong khoảng thời gian rủi ro.

Các cơ chế thu hồi có thể gồm:

- Certificate Revocation List (CRL).
- Online Certificate Status Protocol (OCSP).
- Disable/delete key trong KMS hoặc signing service.
- Thu hồi workload identity hoặc OIDC trust policy.
- Block signer identity hoặc certificate issuer trong verifier policy.
- Thu hồi token/session và cập nhật trust store.
- Block artifact digest hoặc release bị ảnh hưởng.

Không phải mọi hệ thống keyless đều có cơ chế thu hồi giống PKI truyền thống. Có thể cần cập nhật trust policy, certificate identity allowlist hoặc transparency log policy. Hãy xác định cách verifier phản ánh trạng thái thu hồi và thời gian cache trạng thái đó.

Quy trình xử lý:

1. Xác định key/certificate/identity và khoảng thời gian nghi bị lộ.
2. Ngăn signer tạo chữ ký mới.
3. Thu hồi credential và session.
4. Tìm chữ ký/attestation được tạo trong khoảng thời gian ảnh hưởng.
5. Xác định artifact và deployment liên quan.
6. Đánh giá chữ ký lịch sử theo timestamp và bằng chứng độc lập.
7. Rebuild và ký lại artifact hợp lệ.
8. Cập nhật verifier policy và audit.

Giữ lại chữ ký cũ cho điều tra nhưng đánh dấu trạng thái trust đã bị thu hồi hoặc cần đánh giá lại. Không xóa evidence chỉ để làm sạch registry.

## 15. Keyless signing và certificate ngắn hạn

Keyless signing giảm nhu cầu lưu private key dài hạn trên runner. Workload chứng minh danh tính bằng OIDC token; signing service xác minh token và cấp certificate ngắn hạn hoặc tạo chữ ký.

Lợi ích:

- Giảm private key dài hạn trong environment runner.
- Certificate gắn với identity của workload.
- Thời hạn ngắn giúp giới hạn cửa sổ sử dụng.
- Có thể ghi transparency log để hỗ trợ kiểm toán.
- Trust policy có thể giới hạn repository/workflow/ref.

Rủi ro cần quản lý:

- OIDC issuer hoặc trust policy bị cấu hình quá rộng.
- Token được cấp cho audience không phù hợp.
- Workflow không tin cậy được cấp identity ký.
- Verifier không kiểm tra certificate identity và issuer.
- Signing service chấp nhận claim do workload tự khai báo thay vì claim đã xác minh.
- Transparency log hoặc trust root không được xác minh đúng cách.

Keyless không tự động an toàn. Nó thay việc quản lý private key dài hạn bằng việc quản lý issuer, claims, trust policy, certificate và verifier policy.

## 16. Managed key, KMS/HSM và quyền ký

Với khóa dài hạn được quản lý, private key nên ở trong KMS/HSM hoặc signing service. Runner không cần export private key; nó chỉ cần danh tính được phép gọi thao tác ký.

Cần thiết kế:

- Key purpose và thuật toán rõ ràng.
- Key policy giới hạn principal và thao tác ký.
- Workload identity ngắn hạn thay credential tĩnh nếu có thể.
- Giới hạn digest/artifact namespace mà principal có thể ký.
- Separation of duties cho quản trị key và vận hành release.
- Audit cho sign, verify, rotate, disable và delete.
- Quy trình backup/restore và key recovery.
- Rotation và overlap period được kiểm soát.
- Quy trình xử lý compromise và thu hồi.

Một key dùng chung cho mọi repository hoặc môi trường làm giảm khả năng phân biệt nguồn ký. Khi phù hợp, tách key hoặc signing identity theo môi trường, sản phẩm hoặc loại artifact. Không cho phép job build có quyền quản trị key hoặc thay đổi trust policy của chính nó.

## 17. Kiểm tra trust store và cập nhật nguồn tin cậy

Trust store chứa CA, public key, issuer hoặc metadata được dùng để xác minh. Nó cần được quản lý như một cấu hình bảo mật có tác động đến mọi artifact.

Yêu cầu:

- Nguồn trust root được xác minh độc lập.
- Trust store có version và owner.
- Thay đổi được review và audit.
- Có quy trình thêm, thay, thu hồi và xóa trust anchor.
- Kiểm tra duplicate, expired hoặc weak key/certificate.
- Tách trust store development, staging và production khi cần.
- Không cho pipeline untrusted ghi trust configuration.
- Có rollback an toàn khi cập nhật CA/key.
- Kiểm tra verifier cache và propagation delay sau thay đổi.

Khi thêm trust root mới, không chỉ xác minh nó có chữ ký hợp lệ. Cần xác định tổ chức/issuer sở hữu, mục đích, phạm vi certificate được chấp nhận, thời hạn, cách thu hồi và các identity có thể được cấp dưới root đó.

Không tin toàn bộ certificate từ một CA chỉ vì CA nằm trong trust store. Policy identity vẫn phải giới hạn subject/SAN, issuer và mục đích.

## 18. Điều kiện chấp nhận theo loại artifact và môi trường

Mức yêu cầu có thể khác nhau theo tác động của artifact:

| Artifact/đích | Điều kiện tối thiểu gợi ý |
|---|---|
| Artifact thử nghiệm | Digest hợp lệ; signer identity từ workflow test được phê duyệt |
| Package nội bộ | Digest, signer được allowlist, source repo/commit và provenance |
| Container staging | Digest, signer, builder và workflow staging; scan policy đạt |
| Package release | Digest, signer release identity, provenance, source/ref và SBOM theo policy |
| Container production | Digest bất biến, signer production được phép, provenance đạt, vulnerability gate và approval |
| Signing key/config | Thay đổi được phê duyệt độc lập, audit và kiểm soát truy cập đặc biệt |

Không dùng một policy quá yếu cho mọi artifact chỉ để đơn giản hóa. Cũng không áp dụng điều kiện không thể kiểm tra. Mỗi policy cần có chủ sở hữu, mục đích, bằng chứng và cách xử lý khi thiếu dữ liệu.

## 19. Ví dụ: xác minh signer của container image trước deploy

Giả sử registry lưu image của service thanh toán. Deployment gate cần xác minh image được ký bởi release workflow trong repository chính thức và provenance gắn với commit đã review.

Các bước:

1. Lấy image theo digest, không lấy theo tag di động.
2. Tính/kiểm tra digest của image manifest theo platform được triển khai.
3. Lấy signature và attestation liên quan đến digest.
4. Xác minh chữ ký và certificate chain hoặc key trust.
5. Kiểm tra issuer và signer identity.
6. So khớp repository ID, workflow identity, ref và environment với allowlist.
7. Kiểm tra provenance subject khớp image digest.
8. Kiểm tra commit SHA và builder identity.
9. Kiểm tra signer/certificate chưa bị thu hồi theo policy.
10. Kiểm tra SBOM và vulnerability gate nếu policy yêu cầu.
11. Ghi policy version và kết quả.
12. Chỉ triển khai chính digest đã xác minh.

Nếu chữ ký hợp lệ nhưng signer là workflow test, từ chối. Nếu signer đúng nhưng provenance chỉ tới repository fork, từ chối. Nếu identity đúng nhưng certificate bị thu hồi, từ chối hoặc chuyển quy trình xử lý ngoại lệ theo policy đã định nghĩa.

## 20. Kiểm thử policy bằng trường hợp hợp lệ và không hợp lệ

Không chỉ kiểm tra một release hợp lệ. Cần chứng minh policy từ chối identity gần giống nhưng ngoài phạm vi.

| Trường hợp | Kết quả mong muốn |
|---|---|
| Certificate hợp lệ từ trust root được phép, identity đúng | Tiếp tục kiểm tra authorization |
| Certificate từ CA không được tin cậy | Từ chối |
| Chữ ký hợp lệ nhưng signer identity ngoài allowlist | Từ chối |
| Issuer đúng nhưng audience sai | Từ chối |
| Repository cùng tên nhưng khác organization/ID | Từ chối |
| Repository được phép nhưng workflow test thay vì release | Từ chối |
| Workflow đúng nhưng ref không được bảo vệ | Từ chối |
| Environment staging yêu cầu quyền production | Từ chối |
| Certificate hết hạn tại thời điểm xác minh | Xử lý theo policy thời gian; không tự động chấp nhận |
| Certificate/key bị thu hồi | Từ chối theo trạng thái thu hồi |
| Subject/SAN thiếu claim bắt buộc | Từ chối |
| Wildcard vô tình khớp repository ngoài phạm vi | Test phải phát hiện và policy phải từ chối |
| Provenance subject khác artifact digest | Từ chối |
| Chữ ký hợp lệ từ signer đã bị block | Từ chối |
| Trust store thay đổi không có approval | Chặn thay đổi và cảnh báo |

Dùng certificate, key và workload identity thử nghiệm. Không tạo private key giả rồi đưa vào trust store production. Ghi lại expected/actual result, policy version và lý do từ chối.

## 21. Những sai lầm thường gặp

- **Chỉ kiểm tra chữ ký hợp lệ:** không xác minh danh tính signer.
- **Tin mọi certificate từ CA được tin cậy:** bỏ qua subject/SAN và authorization.
- **Chỉ tin issuer OIDC:** không giới hạn audience, repository và workflow.
- **So khớp identity bằng substring:** cho phép identity gần giống hoặc ngoài namespace.
- **Dùng wildcard toàn tổ chức:** workflow không tin cậy có thể nhận quyền ký.
- **Không ràng buộc workflow/ref/environment:** cùng repository nhưng nhiều mức tin cậy dùng chung signer.
- **Coi key ID là danh tính:** key identifier không chứng minh owner.
- **Không kiểm tra thời gian và thu hồi:** certificate/key đã hết hạn hoặc bị compromise vẫn được chấp nhận.
- **Dùng một key cho mọi môi trường:** khó thu hẹp và thu hồi quyền.
- **Cho runner giữ private key lâu dài:** tăng nguy cơ mất khóa.
- **Cho workflow sửa trust store:** mã không tin cậy có thể tự thêm signer.
- **Không kiểm thử negative case:** policy có thể chấp nhận sai identity mà không ai phát hiện.

## 22. Tiêu chí hoàn thành một vòng xác minh danh tính signer

Một quy trình xác minh signer có thể xem là đủ cơ sở khi:

1. Chữ ký được xác minh trên đúng artifact hoặc attestation payload.
2. Key/certificate được liên kết với signer identity qua trust root đã xác minh độc lập.
3. Certificate chain, usage, thời hạn và trạng thái thu hồi được kiểm tra theo policy.
4. Issuer, audience và identity claim được xác minh.
5. Organization/repository được giới hạn bằng định danh rõ ràng.
6. Workflow, reusable workflow, ref và event đáp ứng điều kiện release.
7. Environment/approval được xác minh đúng thời điểm nếu policy yêu cầu.
8. Signer được ủy quyền cho đúng loại artifact, namespace và môi trường.
9. Provenance subject khớp digest artifact.
10. Trust store và policy có owner, version, review và audit.
11. Có quy trình rotate/disable/revoke key, certificate, issuer và signer.
12. Kiểm thử âm chứng minh identity ngoài phạm vi bị từ chối.
13. Deployment dùng digest đã xác minh và ghi lại quyết định.
14. Có khả năng truy vết từ artifact về signer, builder, repository và workflow.

Nếu issuer hoặc certificate không cung cấp claim cần thiết, hãy ghi nhận giới hạn và bổ sung ranh giới khác như signing role riêng, repository riêng hoặc builder identity riêng. Không tự giả định danh tính từ tên hiển thị hoặc metadata do workflow tự khai báo.

## 23. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ xác minh danh tính signer và nguồn tin cậy:

- **RFC 5280, Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** certificate chain, certificate extensions và CRL.
- **RFC 6960, Online Certificate Status Protocol (OCSP):** kiểm tra trạng thái certificate.
- **OpenID Connect Core:** identity claims và xác thực dựa trên OIDC.
- **RFC 7519, JSON Web Token (JWT):** cấu trúc token và claims.
- **Sigstore documentation:** keyless signing, certificate identity và transparency log.
- **SLSA Provenance:** builder identity và nguồn gốc build.
- **in-toto Attestation Framework:** statement và xác minh attestation.
- **NIST FIPS 186-5, Digital Signature Standard:** thuật toán chữ ký số.
- **NIST SP 800-57 Part 1:** quản lý khóa mật mã, vòng đời và bảo vệ khóa.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ quy trình phát triển và phát hành.

Tên claim, certificate profile, trust root và cách kiểm tra thu hồi phụ thuộc hệ thống ký và phiên bản công cụ. Hãy kiểm tra tài liệu hiện hành, xác minh issuer và trust store độc lập, đồng thời kiểm thử cả signer hợp lệ lẫn identity ngoài phạm vi. Mục tiêu là chỉ chấp nhận chữ ký khi danh tính bên ký được xác thực, nguồn tin cậy được kiểm soát và quyền ký phù hợp với artifact cùng ngữ cảnh phát hành.
