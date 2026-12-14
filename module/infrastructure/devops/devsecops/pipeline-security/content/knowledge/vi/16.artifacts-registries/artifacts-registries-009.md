# Lưu giữ phiên bản phục vụ điều tra và phục hồi

Registry và kho artifact không chỉ là nơi tải image hoặc package mới nhất. Chúng còn là nguồn bằng chứng để xác định phần mềm nào đã được build, kiểm tra, phát hành và triển khai tại một thời điểm. Khi xảy ra sự cố bảo mật, lỗi phát hành hoặc cần rollback, nhóm phải tìm được đúng artifact cũ cùng digest, provenance, SBOM, chữ ký, kết quả kiểm tra và lịch sử triển khai. Nếu tag bị ghi đè, artifact cũ bị xóa sớm hoặc metadata bị mất, tổ chức có thể không xác định được nội dung đang chạy và không thể tái tạo trạng thái đã biết là tốt.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xây dựng chính sách **lưu giữ phiên bản phục vụ điều tra và phục hồi**. Chính sách xác định loại artifact và bằng chứng cần giữ, thời gian lưu, cách bảo vệ khỏi sửa/xóa, quyền truy cập, sao lưu/nhân bản, quy trình legal hold hoặc incident hold và cách kiểm tra khả năng phục hồi. Lưu giữ có kiểm soát giúp điều tra được quá khứ và phục hồi đúng phiên bản, đồng thời tránh lưu trữ vô hạn những dữ liệu không còn mục đích.

## 1. Vì sao cần lưu nhiều phiên bản?

Chỉ giữ phiên bản mới nhất là không đủ cho hoạt động DevSecOps. Các nhu cầu thường gặp gồm:

- **Điều tra sự cố:** xác định digest nào đã được triển khai trong khoảng thời gian xảy ra xâm nhập hoặc lỗi.
- **So sánh trước và sau:** đối chiếu artifact, SBOM, provenance, cấu hình và dependency giữa các bản phát hành.
- **Rollback:** khôi phục artifact đã được kiểm tra và biết là tốt khi bản mới gây lỗi.
- **Tái tạo môi trường:** triển khai lại một bản cũ để xác minh lỗi, tái hiện sự cố hoặc phục vụ kiểm thử hồi quy.
- **Đáp ứng kiểm toán:** chứng minh ai phát hành, nội dung nào được duyệt, security gate nào đã chạy và artifact nào đã được sử dụng.
- **Phân tích lỗ hổng mới:** tìm tất cả artifact lịch sử có chứa package hoặc image bị ảnh hưởng bởi advisory vừa công bố.
- **Điều tra chuỗi cung ứng:** bảo toàn artifact đáng ngờ, log và bằng chứng để phân tích mà không làm thay đổi bản gốc.

Việc giữ lại artifact không có nghĩa mọi phiên bản đều được phép triển khai. Registry cần phân biệt artifact còn được phép sử dụng, artifact chỉ được giữ để điều tra và artifact đã bị thu hồi hoặc cấm triển khai.

## 2. Xác định những gì cần lưu giữ

Chính sách lưu giữ cần bao phủ artifact và bằng chứng liên quan. Nếu chỉ giữ image/package mà xóa provenance hoặc deployment record, nhóm có thể có nội dung nhưng không biết nó được tạo và sử dụng như thế nào.

| Nhóm | Nội dung nên giữ | Mục đích |
|---|---|---|
| Artifact phát hành | Image, package, binary, archive và digest bất biến | Rollback, so sánh và tái triển khai |
| Artifact trung gian quan trọng | Build output, package đã ký, bundle triển khai theo policy | Điều tra lỗi build hoặc chuỗi chuyển giao |
| Nguồn và dependency | Commit SHA, lockfile, SBOM, dependency manifest, image nền/digest | Truy vết thành phần và tái tạo đầu vào |
| Provenance và chữ ký | Attestation, chữ ký, certificate chain, trust metadata | Xác minh builder và nguồn gốc artifact |
| Kết quả kiểm tra | Test, scan, policy gate, exception và approval record | Chứng minh điều kiện phát hành tại thời điểm đó |
| Metadata registry | Repository, version/tag, digest, publisher, thời điểm publish và lịch sử promote | Tìm kiếm và kiểm toán vòng đời |
| Metadata triển khai | Digest đã deploy, môi trường, workflow, deployer, approver và rollout result | Xác định phiên bản đang chạy hoặc cần rollback |
| Nhật ký liên quan | CI run/job, registry audit, signing, identity và access logs | Điều tra hành động và truy cập bất thường |

Không phải mọi file log hoặc cache đều cần lưu như artifact phát hành. Phân loại theo giá trị điều tra, yêu cầu pháp lý/kiểm toán, chi phí và độ nhạy cảm. Không lưu credential, token hoặc secret trong hồ sơ; nếu phát hiện secret trong artifact/log, xử lý như sự cố rò rỉ và quản lý theo chính sách riêng.

## 3. Phân loại artifact và đặt thời hạn lưu

Thời gian lưu nên dựa trên mức quan trọng, khả năng ảnh hưởng và nghĩa vụ vận hành. Một image production có thể cần lưu lâu hơn build thử nghiệm của pull request; artifact đáng ngờ có thể cần giữ đến khi sự cố được đóng và các yêu cầu liên quan kết thúc.

| Loại | Ví dụ | Cách đặt retention |
|---|---|---|
| Artifact production | Image/package đã phát hành cho khách hàng | Theo vòng đời hỗ trợ, rollback, hợp đồng và yêu cầu kiểm toán |
| Release candidate/staging | Bản đã qua test để chuẩn bị phát hành | Giữ đủ thời gian đánh giá, so sánh và hoàn tất promotion |
| Artifact build nội bộ | Binary/test package không phát hành | Thời hạn ngắn hơn, trừ khi được dùng làm bằng chứng hoặc đầu vào tái tạo |
| Artifact pull request | Build từ nhánh đóng góp hoặc fork | Thời hạn ngắn, giới hạn quyền đọc và không được nhầm với bản phát hành |
| Artifact bị thu hồi/nghi compromise | Image/package có cảnh báo hoặc bằng chứng sự cố | Cách ly và giữ theo incident hold; cấm triển khai cho đến khi có quyết định |
| Bằng chứng phát hành | SBOM, provenance, chữ ký, approval, deployment record | Giữ ít nhất tương ứng với artifact và thời hạn điều tra/kiểm toán |

Đặt thời hạn cụ thể cho từng nhóm, owner chịu trách nhiệm và cách xử lý khi hết hạn. Tránh quy định chung chung như “giữ đủ lâu”. Thời hạn cần phù hợp với hợp đồng, chính sách nội bộ, nghĩa vụ pháp lý và quy định bảo vệ dữ liệu tại nơi tổ chức hoạt động.

## 4. Giữ định danh bất biến và lịch sử phiên bản

Tag và version label thuận tiện cho con người nhưng có thể bị di chuyển. Để lưu giữ có thể kiểm chứng:

- Dùng digest nội dung làm định danh chính cho image, package hoặc binary.
- Bật immutable tag hoặc repository policy ngăn ghi đè phiên bản phát hành khi nền tảng hỗ trợ.
- Không tái sử dụng tag release đã phát hành cho nội dung mới.
- Ghi mapping giữa tên phiên bản, tag, digest và lần build tạo ra artifact.
- Lưu lịch sử copy/promote giữa các registry, gồm digest nguồn và digest đích.
- Nếu định dạng hoặc manifest thay đổi khi sao chép, lưu quan hệ chuyển đổi và bằng chứng xác minh mới.
- Không chỉ lưu một tag trỏ đến artifact; bảo đảm nội dung theo digest vẫn có thể truy xuất trong suốt thời hạn lưu.

Một tag bất biến ở registry không thay thế backup. Artifact có thể bị xóa bởi tài khoản quản trị, lỗi retention hoặc sự cố hạ tầng. Cần kiểm soát cả quyền xóa và khả năng khôi phục nội dung.

## 5. Bảo vệ khỏi sửa đổi và xóa trái phép

Artifact và bằng chứng phục vụ điều tra cần được bảo vệ khỏi chính các tài khoản có quyền build hoặc publish. Nếu job phát hành có thể xóa artifact cũ, thay provenance hoặc sửa log, chuỗi bằng chứng có thể bị phá vỡ.

Áp dụng các kiểm soát:

- Tách quyền upload, overwrite, delete, promote, quản trị retention và quản trị registry.
- Job build chỉ ghi vào repository hoặc namespace được chỉ định; không có quyền xóa artifact lịch sử.
- Dùng immutable repository, retention lock hoặc WORM storage khi phù hợp.
- Yêu cầu phê duyệt kép hoặc quy trình ticket cho thao tác xóa artifact production và bằng chứng.
- Ghi audit log cho publish, copy, tag update, delete, policy change và quyền truy cập.
- Lưu audit log ở hệ thống riêng, hạn chế workload đang được giám sát sửa hoặc xóa.
- Bảo vệ khóa ký, trust root và metadata xác minh độc lập với registry artifact.
- Đồng bộ thời gian giữa CI, registry, identity provider và hệ thống audit.

WORM/immutability cần được cấu hình với thời hạn và quy trình ngoại lệ phù hợp. Nếu đặt retention lock quá ngắn, bằng chứng có thể bị xóa trước khi điều tra kết thúc; nếu đặt quá dài mà không có cơ chế legal hold/expiration rõ ràng, dữ liệu có thể bị giữ vượt nhu cầu.

## 6. Giữ provenance, SBOM và kết quả security gate cùng artifact

Artifact có thể còn nguyên digest nhưng mất các bằng chứng cho biết nó được tạo từ nguồn nào. Khi lưu artifact, cần lưu hoặc liên kết ổn định các bằng chứng tương ứng:

- Provenance/attestation có subject trỏ đúng digest.
- SBOM tương ứng đúng phiên bản artifact và định dạng.
- Chữ ký artifact và thông tin cần để xác minh chữ ký tại thời điểm sau này.
- Kết quả kiểm tra lỗ hổng, malware, license, secret và policy gate.
- Workflow run ID/attempt, commit SHA, builder identity và build environment.
- Phê duyệt release, exception có thời hạn và deployment record.

Nếu registry hỗ trợ OCI referrers, artifact metadata hoặc liên kết attestation, kiểm tra rằng các đối tượng liên quan được sao chép và giữ cùng artifact. Nếu không, lưu chúng trong kho bằng chứng riêng với mapping theo digest bất biến. Không giả định xóa image sẽ tự động xóa hoặc giữ đúng attestation; kiểm tra hành vi của registry thực tế.

Một scan result là bằng chứng trạng thái tại thời điểm scan, không phải cam kết artifact không có lỗ hổng mãi mãi. Giữ ngày scan, phiên bản scanner, policy và kết quả để có thể đánh giá lại khi có advisory mới.

## 7. Bảo vệ nhật ký và hồ sơ điều tra

Log giúp xác định ai đã tải, publish, sửa, xóa hoặc triển khai artifact. Cần giữ đủ thông tin để liên kết các sự kiện mà không lưu secret.

Các trường quan trọng:

- Actor/workload identity và repository/project.
- Hành động, resource, digest, tag hoặc version bị tác động.
- Source/destination registry và môi trường.
- Workflow run ID, job/attempt, commit và release reference.
- Thời điểm UTC, kết quả, request/correlation ID và nguồn truy cập theo policy.
- Thay đổi quyền, policy, retention hoặc cấu hình registry.
- Approver, ticket và lý do đối với hành động đặc quyền.

Không ghi token, password, private key, header xác thực hoặc nội dung secret. Giới hạn quyền đọc log vì log có thể chứa tên repository nội bộ, cấu trúc hạ tầng hoặc dữ liệu cá nhân. Nếu log có thể bị sửa bởi tài khoản registry, chuyển bản sao audit đến hệ thống độc lập với quyền ghi riêng.

## 8. Incident hold và legal hold

Retention thông thường có thể tự động xóa artifact sau khi hết hạn. Khi xảy ra sự cố hoặc có yêu cầu pháp lý, cần cơ chế tạm dừng xóa đối với đúng tập dữ liệu liên quan.

### Incident hold

Incident hold áp dụng khi có điều tra bảo mật, nghi ngờ compromise, lỗi phát hành nghiêm trọng hoặc cần bảo toàn bằng chứng. Hồ sơ hold nên xác định:

- Incident ID, người chỉ huy/owner và phạm vi thời gian.
- Artifact digest, repository, phiên bản, registry và môi trường liên quan.
- Provenance, SBOM, chữ ký, log, scan result và deployment record cần giữ.
- Các bản sao/cache/replica có thể chứa cùng artifact.
- Người được phép đọc, sao chép hoặc giải phóng hold.
- Điều kiện và người phê duyệt kết thúc hold.

### Legal hold

Legal hold được áp dụng theo chỉ đạo của bộ phận pháp chế hoặc người có thẩm quyền. Không tự suy đoán thời hạn pháp lý; ghi nhận phạm vi và chỉ dẫn do chủ thể có thẩm quyền cung cấp. Trong thời gian hold, tạm dừng lifecycle deletion đối với dữ liệu thuộc phạm vi và bảo toàn lịch sử truy cập.

### Kết thúc hold

Khi hold được giải phóng, xác minh incident/legal owner đã phê duyệt, ghi lại thời điểm và người thực hiện. Artifact có thể trở lại retention thông thường hoặc được giữ thêm theo quyết định. Không xóa ngay dữ liệu hold nếu còn hold khác hoặc yêu cầu lưu trữ độc lập.

## 9. Kiểm soát truy cập và phân tách nhiệm vụ

Quyền truy cập artifact cũ có thể nhạy cảm như artifact mới. Image và package có thể chứa mã nội bộ, debug symbol, dữ liệu test hoặc cấu hình không còn được sử dụng. Phân quyền theo nhiệm vụ và môi trường:

- **Build identity:** publish artifact mới vào namespace được chỉ định, không xóa lịch sử.
- **Release manager:** promote digest đã được duyệt và quản lý release metadata trong phạm vi cho phép.
- **Deployment identity:** đọc artifact đã duyệt và triển khai đúng môi trường.
- **Security/incident responder:** đọc artifact, provenance, log và scan result để điều tra; chỉ có quyền cách ly khi được ủy quyền.
- **Registry administrator:** quản lý cấu hình và lifecycle; thao tác xóa hoặc thay đổi policy cần audit và phê duyệt.
- **Auditor:** quyền đọc bằng chứng theo phạm vi và thời hạn kiểm toán.

Ưu tiên workload identity và credential ngắn hạn. Không dùng tài khoản admin chung cho job CI. Bật MFA và kiểm soát truy cập đặc quyền cho người vận hành. Định kỳ rà soát principal không còn nhu cầu và quyền truy cập của nhà cung cấp/đối tác.

## 10. Sao lưu và nhân bản artifact

Replication giúp artifact sẵn có ở nhiều vùng hoặc registry, nhưng không thay thế backup. Replication có thể sao chép nhầm thao tác xóa, tag bị ghi đè hoặc nội dung bị đầu độc sang bản sao khác. Backup cần có khả năng khôi phục độc lập với nguồn chính.

Thiết kế sao lưu nên xem xét:

- Sao lưu nội dung artifact theo digest, không chỉ metadata/tag.
- Sao lưu provenance, SBOM, chữ ký, registry metadata, policy và audit record.
- Tách quyền ghi/xóa backup khỏi tài khoản publish và quản trị registry thường ngày.
- Dùng bản sao bất biến hoặc offline/isolated khi mức rủi ro yêu cầu.
- Mã hóa dữ liệu khi truyền và khi lưu; quản lý khóa mã hóa tách khỏi quyền registry.
- Có bản sao ở failure domain hoặc vùng địa lý khác theo yêu cầu sẵn sàng.
- Kiểm tra tính toàn vẹn backup bằng digest/manifest và kiểm tra định kỳ khả năng đọc.
- Ghi nhận lịch backup, phạm vi, kết quả, lỗi và người chịu trách nhiệm.

Với replication liên tục, xác định độ trễ chấp nhận được và cách xử lý khi replica chưa có artifact hoặc metadata mới nhất. Không promote từ replica chưa hoàn tất đồng bộ nếu chưa xác minh digest và bằng chứng.

## 11. Kiểm tra khả năng phục hồi, RPO và RTO

Backup chỉ có giá trị khi có thể phục hồi đúng dữ liệu trong thời gian cần thiết. Xác định:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, tính theo thời gian từ điểm khôi phục gần nhất.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc khả năng truy cập artifact.

RPO/RTO cần được đặt theo mức quan trọng của artifact và quy trình phát hành. Registry production có thể cần mục tiêu khác kho cache build hoặc artifact thử nghiệm.

Kiểm thử phục hồi nên gồm:

1. Chọn một artifact digest và bộ metadata/provenance/SBOM tương ứng.
2. Khôi phục vào registry hoặc kho thử nghiệm tách biệt.
3. Tính lại digest và xác minh nội dung không thay đổi.
4. Xác minh chữ ký, provenance, metadata và mapping đến commit/run.
5. Thử tải artifact bằng digest và thực hiện một quy trình deploy/restore mô phỏng.
6. Đo thời gian, dữ liệu thiếu, lỗi quyền và độ đầy đủ của audit record.
7. Ghi kết quả, người thực hiện, hành động khắc phục và lịch kiểm tra lại.

Kiểm thử cần bao gồm cả tình huống mất registry chính, xóa nhầm artifact, mất metadata hoặc khóa xác minh không truy cập được. Không chỉ kiểm tra rằng backup job báo thành công.

## 12. Quy trình phục hồi và rollback

Khi cần phục hồi sau lỗi release hoặc sự cố registry:

1. Xác định môi trường, dịch vụ và thời điểm cần khôi phục.
2. Tìm deployment record để xác định digest trước đó đã được kiểm tra và biết là tốt.
3. Xác minh artifact có còn được phép sử dụng không; kiểm tra advisory, trạng thái thu hồi và incident hold.
4. Lấy artifact từ registry/backup bằng digest, không chỉ bằng tag cũ.
5. Xác minh checksum, chữ ký, provenance, SBOM và nguồn lưu trữ.
6. Kiểm tra cấu hình runtime và secret reference tương thích; không đưa credential cũ vào artifact.
7. Phê duyệt rollback theo quy trình vận hành và triển khai digest đã chọn.
8. Xác minh digest runtime, health check, chức năng và log sau phục hồi.
9. Ghi lại lý do, approver, digest trước/sau, kết quả và bài học.

Rollback không được dùng để quay về artifact đã bị xác định compromise hoặc có lỗ hổng đang bị khai thác nếu chưa có quyết định rủi ro được phê duyệt. Nếu artifact cũ không còn an toàn, chọn bản sửa đã xác minh hoặc phương án giảm thiểu thay thế.

## 13. Quản lý xóa và hết hạn

Khi hết thời hạn lưu, artifact và metadata cần được xóa theo lifecycle policy. Xóa phải có kiểm soát để không vô tình phá vỡ bằng chứng hoặc tham chiếu của release đang hoạt động.

- Kiểm tra artifact có đang được môi trường chạy, release đang hỗ trợ hoặc rollback window tham chiếu không.
- Kiểm tra incident hold, legal hold, audit request và yêu cầu lưu trữ khác.
- Xác định artifact, digest, tag, attestation, SBOM, replica, backup và log liên quan.
- Áp dụng phê duyệt và quyền xóa tách biệt với quyền publish.
- Ghi audit event về ai xóa, đối tượng nào, lý do, thời điểm và kết quả.
- Kiểm tra lifecycle có xóa cả bản sao hoặc metadata ngoài dự kiến không.
- Giữ lại hồ sơ tối thiểu về việc xóa theo chính sách, không giữ secret hoặc dữ liệu không cần thiết.

Nếu dữ liệu được giữ trong backup bất biến, ghi nhận thời điểm hết hạn thực tế theo chu kỳ backup và quy định liên quan. Không hứa xóa tức thời khỏi mọi bản sao nếu kiến trúc lưu trữ có retention lock hoặc bản sao lưu theo chu kỳ.

## 14. Ví dụ chính sách retention ở mức khái niệm

```yaml
artifact_retention:
  production_release:
    immutable: true
    retain_for: "defined-by-support-and-audit-policy"
    preserve: [artifact, digest, sbom, provenance, signature, deployment_record]
  pull_request_build:
    immutable: true
    retain_for: "short-lived-review-window"
    preserve: [artifact_digest, workflow_run, scan_summary]
  incident_hold:
    deletion_suspended: true
    scope: "incident-approved-artifacts-and-evidence"
    release_requires: "incident-owner-approval"
  backup:
    independent_failure_domain: true
    integrity_check: required
    restore_test: scheduled
```

Đây là ví dụ mô tả, không phải schema áp dụng trực tiếp cho một registry. Giá trị thời hạn phải được xác định theo chính sách tổ chức, hợp đồng và yêu cầu pháp lý. Hệ thống thực tế cần thể hiện được retention lock, hold, quyền xóa, backup và restore test tương ứng.

## 15. Checklist lưu giữ phục vụ điều tra và phục hồi

- [ ] Artifact phát hành được lưu theo digest bất biến; tag không bị dùng làm định danh duy nhất.
- [ ] Có danh mục artifact theo loại, owner, mức quan trọng và môi trường sử dụng.
- [ ] Thời hạn lưu được xác định theo vòng đời hỗ trợ, rollback, audit và yêu cầu pháp lý.
- [ ] Provenance, SBOM, chữ ký, scan result, approval và deployment record được giữ hoặc liên kết ổn định với digest.
- [ ] Artifact production và bằng chứng được bảo vệ khỏi overwrite/delete trái phép.
- [ ] Quyền publish, promote, delete, retention admin và audit được phân tách.
- [ ] Audit log registry/CI được lưu ở nơi workload thường không thể sửa/xóa.
- [ ] Có incident hold và legal hold với owner, phạm vi, phê duyệt và quy trình giải phóng.
- [ ] Backup bao gồm artifact content và metadata/bằng chứng cần thiết.
- [ ] Replica/backup được tách failure domain và quyền ghi/xóa.
- [ ] Digest và chữ ký được xác minh sau khi backup/restore.
- [ ] RPO/RTO được xác định cho kho artifact quan trọng.
- [ ] Restore test kiểm tra cả nội dung, provenance, SBOM, mapping và khả năng deploy.
- [ ] Rollback xác minh artifact cũ chưa bị thu hồi hoặc compromise.
- [ ] Lifecycle deletion kiểm tra hold, release đang dùng và bản sao liên quan.
- [ ] Mọi thao tác xóa, phục hồi, hold và thay đổi retention đều có audit trail.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi artifact phát hành và chu kỳ retention, lưu:

1. **Danh mục:** artifact name/type, version, digest, registry, owner, mức quan trọng và môi trường sử dụng.
2. **Bằng chứng nguồn gốc:** commit, workflow run, builder identity, provenance, SBOM, chữ ký và security gate.
3. **Retention policy:** nhóm artifact, thời hạn, ngày hết hạn, ngoại lệ và người phê duyệt.
4. **Access/audit:** principal, quyền, publish/copy/promote/delete event, thay đổi policy và truy cập log.
5. **Hold:** incident/legal ID, phạm vi artifact/bằng chứng, owner, ngày bắt đầu/kết thúc và phê duyệt.
6. **Backup/replication:** vị trí, thời điểm, digest manifest, trạng thái, mã hóa và failure domain.
7. **Restore/rollback:** artifact được phục hồi, digest kiểm tra, RPO/RTO đo được, kết quả triển khai và người phê duyệt.
8. **Deletion:** đối tượng, lý do, hold check, approver, thời điểm và kết quả xóa.

Rà soát lại khi thay đổi registry, hệ thống backup, retention lock, thời hạn hỗ trợ sản phẩm hoặc yêu cầu pháp lý. Lưu giữ có hiệu quả khi artifact và bằng chứng vẫn có thể xác minh, truy xuất và phục hồi trong thời gian cần thiết, còn quyền sửa/xóa được kiểm soát và mọi ngoại lệ đều có người chịu trách nhiệm.
