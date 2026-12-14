# Quyền truy cập kho mã và trách nhiệm quản trị

Kho mã nguồn là điểm gốc của chuỗi cung ứng phần mềm. Mã ứng dụng, định nghĩa workflow CI/CD, script build, cấu hình dependency và chính sách triển khai đều có thể quyết định nội dung nào được thực thi và artifact nào được phát hành. Nếu một người dùng hoặc tích hợp có thể sửa các thành phần này mà không qua kiểm soát phù hợp, họ có thể thay đổi kết quả build, làm lộ secret hoặc đưa mã chưa được duyệt vào production.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ kho mã cần kết hợp hai nhóm kiểm soát: **quản lý quyền truy cập** để mỗi danh tính chỉ có quyền cần thiết, và **quản trị kho mã** để các thay đổi quan trọng được review, phê duyệt, ghi nhận và kiểm toán. Trách nhiệm phải được phân công rõ cho chủ sở hữu tổ chức, quản trị viên repository, maintainer, reviewer, contributor và tài khoản tự động. Không một quyền quản trị rộng nào nên trở thành con đường bỏ qua mọi security gate.

## 1. Kho mã là ranh giới tin cậy của pipeline

Repository thường chứa hoặc tham chiếu đến nhiều tài sản bảo mật:

- Mã nguồn ứng dụng, thư viện nội bộ, test và script hỗ trợ.
- Workflow CI/CD, reusable workflow, action nội bộ và cấu hình runner.
- Manifest, lockfile, Dockerfile, image build, IaC và cấu hình triển khai.
- File quy định quyền sở hữu mã, chính sách review, branch/tag và release.
- Tài liệu vận hành, cấu hình môi trường mẫu và tham chiếu đến secret hoặc dịch vụ bên ngoài.

Người có quyền ghi repository có thể thay đổi các tài sản này. Một thay đổi trong script test có thể làm thay đổi nội dung được thực thi; thay đổi workflow có thể mở rộng quyền token; thay đổi file build có thể đưa dependency mới vào artifact. Vì vậy, quyền ghi mã nguồn cũng là quyền tác động đến pipeline và chuỗi cung ứng phần mềm.

Hãy xác định ranh giới quản trị ở cả cấp tổ chức và repository. Cấp tổ chức quản lý danh tính, nhóm, chính sách dùng chung, ứng dụng tích hợp và yêu cầu tuân thủ. Cấp repository quản lý quyền thành viên, quy tắc nhánh/tag, reviewer, secret theo phạm vi, runner được phép sử dụng và thiết lập phát hành. Chính sách cấp repository không được làm suy yếu yêu cầu bảo mật bắt buộc ở cấp tổ chức.

## 2. Xây dựng mô hình quyền theo danh tính và nhiệm vụ

Mọi quyền cần gắn với một danh tính có thể xác minh: người dùng cá nhân, nhóm được quản lý hoặc workload identity của một ứng dụng tự động. Tránh tài khoản dùng chung vì không thể xác định chính xác ai đã thực hiện thay đổi và khó thu hồi quyền cho một cá nhân mà không ảnh hưởng người khác.

| Vai trò | Nhiệm vụ điển hình | Quyền nên có |
|---|---|---|
| Chủ sở hữu tổ chức | Chịu trách nhiệm chính sách, cấu hình cấp tổ chức và xử lý sự cố nghiêm trọng. | Số lượng rất hạn chế; dùng tài khoản cá nhân có MFA mạnh và quy trình phê duyệt cho thay đổi nhạy cảm. |
| Quản trị viên repository | Quản lý thành viên, quy tắc bảo vệ, tích hợp và thiết lập repository. | Quyền quản trị đúng repository được giao; hành động nhạy cảm cần audit và review độc lập khi phù hợp. |
| Maintainer | Duy trì mã, xử lý issue, điều phối review và phát hành. | Quyền ghi hoặc merge theo phạm vi; không mặc nhiên cần quyền quản trị tổ chức hay quản lý secret production. |
| Reviewer / code owner | Đánh giá thay đổi thuộc lĩnh vực chuyên môn hoặc thành phần nhạy cảm. | Quyền review và phê duyệt; quyền ghi chỉ cấp khi cần cho nhiệm vụ riêng. |
| Contributor | Đề xuất thay đổi mã, tài liệu hoặc test. | Quyền tạo nhánh/đề xuất thay đổi và đọc nội dung được phép; thay đổi đi qua quy trình review. |
| Tài khoản tự động | Kiểm tra, tạo báo cáo, cập nhật phiên bản hoặc phát hành theo workflow. | Token hoặc workload identity giới hạn theo repository, thao tác và thời hạn; không dùng quyền người quản trị nếu không cần. |

Tên vai trò và mức quyền cụ thể khác nhau giữa các nền tảng. Khi ánh xạ vào hệ thống thực tế, hãy xem quyền hiệu lực của từng vai trò, bao gồm quyền kế thừa từ nhóm, tổ chức, ứng dụng và token. Không chỉ dựa vào tên role hiển thị.

### 2.1. Áp dụng đặc quyền tối thiểu

Đặc quyền tối thiểu nghĩa là danh tính chỉ được cấp quyền đủ để hoàn thành nhiệm vụ đã xác định. Một reviewer thường chỉ cần đọc và phê duyệt; một bot kiểm tra chất lượng chỉ cần đọc mã và ghi trạng thái kiểm tra; job build có thể cần ghi artifact candidate nhưng không cần triển khai production. Quyền quản trị thành viên, thay đổi branch rules hoặc quản lý tích hợp nên được tách khỏi quyền phát triển mã hằng ngày.

Khi thiết kế quyền, kiểm tra cả các khả năng sau:

- Đọc repository, clone mã riêng tư, xem log và tải artifact.
- Tạo nhánh, push commit, sửa workflow, mở pull request và merge.
- Bỏ qua review hoặc status check, force-push, xóa nhánh/tag và thay đổi default branch.
- Thay đổi branch rules, code owner, secret, variable, runner, webhook hoặc ứng dụng tích hợp.
- Tạo token, cài ứng dụng, cấp quyền cloud hoặc kích hoạt triển khai.

Quyền bypass cần được xem là đặc quyền cao. Nếu nền tảng cho phép admin hoặc một nhóm bypass quy tắc, hãy giới hạn danh tính được phép, ghi lại lý do, yêu cầu ticket/phê duyệt và kiểm tra log sau khi sử dụng. Trường hợp khẩn cấp phải có phạm vi và thời hạn rõ ràng.

## 3. Quản lý danh tính con người

Tài khoản người dùng là cửa ngõ đến mã nguồn và các thao tác quản trị. Tổ chức nên dùng danh tính tập trung, SSO và MFA theo chính sách doanh nghiệp; ưu tiên phương thức chống phishing cho tài khoản có quyền cao. Khi nền tảng hỗ trợ, đồng bộ nhóm và vòng đời tài khoản qua hệ thống quản lý danh tính để giảm việc cấp quyền thủ công không nhất quán.

Các kiểm soát chính gồm:

- Yêu cầu tài khoản cá nhân, không chia sẻ mật khẩu, token hoặc session giữa các thành viên.
- Bật MFA bắt buộc và áp dụng mức xác thực mạnh hơn cho chủ sở hữu tổ chức, admin và người có quyền phát hành.
- Cấp quyền thông qua nhóm theo vai trò và repository; tránh gán trực tiếp nhiều quyền riêng lẻ khó kiểm toán.
- Xác định thời hạn cho quyền tạm thời, quyền của nhà thầu và quyền hỗ trợ bên ngoài.
- Thu hồi session, token và quyền truy cập khi nhân sự rời tổ chức hoặc thay đổi nhiệm vụ.
- Kiểm tra tài khoản không hoạt động, tài khoản khách và thành viên không còn thuộc nhóm được phép.

Không nên xem MFA là biện pháp thay thế cho phân quyền. Một tài khoản đã xác thực mạnh nhưng có quyền admin không cần thiết vẫn tạo ra rủi ro lớn nếu bị chiếm quyền.

## 4. Quản lý danh tính máy và tích hợp tự động

Pipeline thường cần truy cập repository, package registry, artifact registry, hệ thống ký hoặc cloud. Mỗi tích hợp cần một danh tính riêng để có thể xác định nguồn thao tác và thu hồi độc lập. Tránh sử dụng token cá nhân dài hạn của nhân viên làm credential mặc định cho bot hoặc workflow.

Ưu tiên theo thứ tự phù hợp với nền tảng:

1. **Workload identity hoặc OIDC:** job chứng minh danh tính thông qua issuer tin cậy và nhận credential ngắn hạn. Policy phía đích cần ràng buộc repository, workflow, nhánh, môi trường và audience phù hợp.
2. **Ứng dụng/tài khoản dịch vụ được quản lý:** cấp quyền cài đặt ở phạm vi repository cần dùng, giới hạn các permission theo thao tác và xoay vòng khóa theo lịch.
3. **Token truy cập có phạm vi hẹp:** chỉ dùng khi không có phương thức tốt hơn; giới hạn repository, quyền, thời hạn và chủ sở hữu. Theo dõi ngày hết hạn và quy trình thu hồi.
4. **Deploy key hoặc credential chuyên biệt:** chỉ gắn với một mục đích và repository khi có thể; tránh tái sử dụng cùng một khóa ở nhiều pipeline.

Mỗi danh tính máy cần có hồ sơ gồm chủ sở hữu, mục đích, repository được phép truy cập, permission, nguồn cấp, thời hạn, cách xoay vòng, nơi lưu secret và quy trình thu hồi. Bot không còn được sử dụng phải bị vô hiệu hóa và credential liên quan phải được thu hồi. Không để một ứng dụng tích hợp có quyền ghi toàn tổ chức chỉ vì một workflow cần cập nhật một repository.

## 5. Bảo vệ nhánh chính và lịch sử thay đổi

Nhánh chính hoặc nhánh phát hành là nguồn đầu vào trực tiếp cho build đáng tin. Cấu hình branch protection hoặc ruleset để kiểm soát ai có thể đưa thay đổi vào nhánh này. Những yêu cầu thường cần thiết gồm:

- Chỉ cho phép thay đổi thông qua pull request hoặc quy trình review tương đương.
- Yêu cầu số lượng phê duyệt phù hợp và phê duyệt từ code owner cho file/đường dẫn nhạy cảm.
- Yêu cầu các status check bắt buộc, như test, phân tích tĩnh, quét secret và kiểm tra dependency.
- Hủy hoặc yêu cầu review lại khi commit mới được push sau phê duyệt, tùy mức rủi ro.
- Chặn force-push và xóa nhánh được bảo vệ.
- Giới hạn hoặc loại bỏ bypass; mọi ngoại lệ cần được ghi nhận và kiểm toán.
- Bảo vệ tag phát hành và quy tắc tạo release nếu tag được dùng làm trigger build/deploy.

Status check bắt buộc cần được xác định ổn định, gắn với workflow đáng tin và tránh tình huống tên check có thể bị job khác giả mạo. Với repository quan trọng, có thể dùng merge queue hoặc cơ chế tương đương để kiểm tra trạng thái tích hợp trước khi merge. Việc bật một quy tắc mà không có chủ sở hữu duy trì hoặc không theo dõi kết quả sẽ tạo cảm giác an toàn giả.

## 6. Review thay đổi và quản lý CODEOWNERS

Review là điểm kiểm soát để phát hiện thay đổi sai mục đích, lỗi bảo mật hoặc thay đổi làm suy yếu pipeline. Quy trình review cần nêu rõ ai có thẩm quyền phê duyệt, số lượng phê duyệt, điều kiện cần review lại và cách xử lý khi reviewer có xung đột lợi ích.

Các đường dẫn thường nhạy cảm trong repository DevSecOps gồm:

- `.github/workflows/` hoặc thư mục workflow tương đương.
- Script build, test, release, deploy và script bootstrap runner.
- `Dockerfile`, image build, file cấu hình container và manifest triển khai.
- Lockfile, file khai báo dependency, danh sách action/plugin và cấu hình package source.
- IaC, policy bảo mật, cấu hình quyền, quy tắc phê duyệt và file quản lý môi trường.
- Công cụ ký, tạo provenance, SBOM và kiểm tra artifact.

CODEOWNERS hoặc cơ chế tương đương giúp ánh xạ đường dẫn đến nhóm/người chịu trách nhiệm review. Ví dụ minh họa:

```text
# Vi du minh hoa; thay ten nhom theo danh tinh thuc te cua to chuc
/.github/workflows/       @platform-security
/scripts/release/         @release-engineering
/deploy/                  @platform-operations
/infra/                   @cloud-security
```

File CODEOWNERS chỉ xác định người sở hữu/reviewer theo cấu hình nền tảng. Để việc phê duyệt có hiệu lực bảo vệ, repository vẫn phải bật yêu cầu review của code owner trong branch rules. Kiểm tra nhóm được chỉ định còn hoạt động, có đủ thành viên và có người thay thế khi vắng mặt. Thay đổi CODEOWNERS cũng cần được review bởi chủ thể có thẩm quyền phù hợp, vì thay đổi đó có thể chuyển quyền phê duyệt sang một nhóm khác.

Reviewer cần kiểm tra mục đích thay đổi, nguồn dependency, quyền workflow, dữ liệu đầu vào được đưa vào shell, secret có thể truy cập, artifact đầu ra và ảnh hưởng đến môi trường triển khai. Với thay đổi security-sensitive, yêu cầu reviewer có chuyên môn và tách biệt người viết với người phê duyệt nếu mức rủi ro đòi hỏi.

## 7. Kiểm soát quyền workflow gắn với repository

Workflow được lưu trong repository có thể thay đổi cùng mã nguồn, vì vậy quyền sửa workflow phải được bảo vệ như quyền sửa logic ứng dụng. Một thay đổi nhỏ trong file CI có thể cấp thêm token permission, chọn runner có quyền cao hoặc bỏ qua security gate.

Các biện pháp nên áp dụng:

- Đặt quyền mặc định của token workflow ở mức chỉ đọc; nâng quyền tại job cụ thể khi có lý do rõ ràng.
- Yêu cầu review của code owner cho file workflow, script build/release và cấu hình runner.
- Pin action, reusable workflow và image ngoài vào revision hoặc digest bất biến khi nền tảng hỗ trợ.
- Tách job kiểm tra mã đóng góp khỏi job cần secret, quyền ghi artifact hoặc quyền triển khai.
- Không cấp secret production cho workflow xử lý mã từ fork hoặc pull request chưa được tin cậy.
- Sử dụng environment protection, phê duyệt triển khai và danh tính workload ngắn hạn cho bước có đặc quyền.
- Theo dõi thay đổi permission, runner label, điều kiện trigger, reusable workflow và các bước có thể thực thi mã ngoài.

Một cấu hình tham khảo ở mức khái niệm:

```yaml
repository_governance:
  default_workflow_token: read_only
  protected_branches:
    - main
    - release/*
  pull_request:
    required_review: true
    require_code_owner_review: true
    required_checks:
      - tests
      - secret_scan
      - dependency_audit
  workflow_changes:
    require_security_owner: true
  untrusted_contributions:
    production_secrets: none
    deploy_permissions: none
  production_deploy:
    environment_approval: required
    workload_identity: short_lived
    artifact_reference: immutable_digest
```

Đây là ví dụ mô tả chính sách, không phải cấu hình trực tiếp cho một nền tảng cụ thể. Cần chuyển các yêu cầu thành branch rules, permission, environment protection và policy tương ứng trong hệ thống đang dùng.

## 8. Quản trị tích hợp, webhook và ứng dụng

Ứng dụng được cài vào tổ chức hoặc repository có thể đọc mã, nhận sự kiện, ghi trạng thái hoặc thay đổi nội dung. Quản trị viên cần kiểm tra danh sách ứng dụng được cài, chủ sở hữu, permission, repository được cấp quyền, webhook endpoint, event subscription và ngày đánh giá gần nhất.

Trước khi cài hoặc mở rộng một tích hợp, xác định:

- Tích hợp giải quyết nhiệm vụ nào và có chủ sở hữu nội bộ nào chịu trách nhiệm?
- Nó cần đọc/ghi dữ liệu gì, ở repository nào và có thực sự cần quyền tổ chức không?
- Nhà cung cấp, quy trình cập nhật, chính sách lưu trữ dữ liệu và cơ chế xử lý sự cố ra sao?
- Webhook có xác thực chữ ký, bảo vệ secret, chống phát lại và ghi log sự kiện không?
- Credential có thể xoay vòng hoặc thu hồi mà không ảnh hưởng tích hợp khác không?

Gỡ bỏ ứng dụng không còn cần thiết, thu hồi token liên quan và kiểm tra webhook còn tồn tại. Khi thay đổi quyền tích hợp, lưu lại người yêu cầu, người phê duyệt, phạm vi mới và thời điểm có hiệu lực.

## 9. Trách nhiệm quản trị và phân tách nhiệm vụ

Quản trị kho mã là trách nhiệm liên tục. Chủ sở hữu tổ chức đặt chính sách và chịu trách nhiệm rủi ro tổng thể; admin repository triển khai chính sách trong phạm vi được giao; maintainer duy trì chất lượng và quy trình merge; code owner đánh giá thay đổi chuyên môn; nhóm IAM quản lý vòng đời danh tính; nhóm DevSecOps quản lý tiêu chuẩn pipeline và bằng chứng kiểm soát.

| Hoạt động | Chủ thể chịu trách nhiệm chính | Kiểm soát phối hợp |
|---|---|---|
| Phê duyệt chính sách quyền cấp tổ chức | Chủ sở hữu tổ chức / security governance | IAM, DevSecOps và các chủ sở hữu dịch vụ |
| Cấp hoặc thu hồi quyền thành viên | IAM hoặc quản trị viên được ủy quyền | Quản lý trực tiếp xác nhận nhu cầu; lưu ticket và audit log |
| Cấu hình branch rules và CODEOWNERS | Admin repository / maintainer | Code owner và security reviewer kiểm tra các đường dẫn nhạy cảm |
| Phê duyệt thay đổi workflow đặc quyền | Code owner / security reviewer | Maintainer bảo đảm status check và policy được đáp ứng |
| Quản lý ứng dụng và webhook | Admin tích hợp được chỉ định | Security và chủ sở hữu hệ thống đánh giá scope, endpoint, secret |
| Quản lý token và workload identity | Chủ sở hữu tích hợp / DevSecOps | IAM hoặc cloud security kiểm tra permission, thời hạn và rotation |
| Phê duyệt triển khai production | Người có thẩm quyền môi trường | Người yêu cầu và người phê duyệt được tách biệt theo chính sách |
| Rà soát quyền định kỳ | Chủ sở hữu repository và IAM | Security governance theo dõi ngoại lệ và kết quả khắc phục |
| Điều tra sự cố truy cập | Security incident response | Admin repository, IAM, DevSecOps và chủ sở hữu dịch vụ |

Phân tách nhiệm vụ nhằm giảm khả năng một người tự tạo thay đổi, tự phê duyệt và tự triển khai thay đổi đó trong một luồng có rủi ro cao. Không phải mọi thay đổi nhỏ đều cần nhiều lớp phê duyệt; mức tách biệt cần tương xứng với quyền và tác động của thay đổi. Quyền khẩn cấp phải được kiểm soát, giới hạn và rà soát sau khi sử dụng.

## 10. Vòng đời cấp, thay đổi và thu hồi quyền

Quyền truy cập cần được quản lý theo vòng đời nhân sự và vòng đời tích hợp:

1. **Yêu cầu:** người quản lý hoặc chủ sở hữu dịch vụ nêu repository, nhiệm vụ, mức quyền và thời hạn cần thiết.
2. **Phê duyệt:** chủ sở hữu repository hoặc người có thẩm quyền xác nhận nhu cầu; quyền cao cần phê duyệt bổ sung.
3. **Cấp quyền:** thêm người dùng vào nhóm phù hợp, cấu hình quyền repository và xác nhận MFA/SSO theo chính sách.
4. **Thay đổi:** khi vai trò thay đổi, đánh giá lại quyền cũ trước khi cấp quyền mới; không tích lũy quyền qua nhiều dự án.
5. **Rà soát:** định kỳ xác nhận quyền vẫn cần thiết, đúng chủ sở hữu và đúng phạm vi.
6. **Thu hồi:** khi rời tổ chức, hết hợp đồng hoặc tích hợp bị ngừng, thu hồi thành viên, token, session, khóa và quyền liên quan.

Rà soát quyền cần bao gồm quyền trực tiếp, quyền qua nhóm, quyền thừa kế từ tổ chức, quyền của ứng dụng, deploy key, token cá nhân và quyền bypass. Kiểm tra cả danh sách người có quyền admin, người có thể thay đổi ruleset, người có thể cài ứng dụng và người có thể tạo hoặc dùng credential production.

Với quyền tạm thời, ghi rõ người yêu cầu, lý do, người phê duyệt, phạm vi và ngày hết hạn. Nếu nền tảng không hỗ trợ tự hết hạn, tạo cơ chế nhắc và xác nhận thu hồi. Không coi việc người dùng không đăng nhập gần đây là bằng chứng duy nhất rằng quyền có thể thu hồi; cần hỏi chủ sở hữu nhiệm vụ và kiểm tra phụ thuộc đang hoạt động.

## 11. Nhật ký, kiểm toán và bằng chứng quản trị

Một quy trình quản trị chỉ có thể kiểm chứng khi có bằng chứng. Bật và bảo vệ audit log ở cấp tổ chức/repository nếu nền tảng hỗ trợ; chuyển log đến nơi lưu trữ có quyền ghi hạn chế và thời hạn lưu giữ phù hợp. Theo dõi ít nhất các sự kiện:

- Thêm/xóa thành viên, thay đổi nhóm, vai trò, quyền admin và quyền bypass.
- Thay đổi branch rules, ruleset, CODEOWNERS, default branch và bảo vệ tag.
- Thay đổi workflow, secret/variable, runner group, environment protection và quyền token.
- Cài/gỡ ứng dụng, thay đổi permission, webhook, deploy key và token.
- Tạo/xóa repository, thay đổi visibility, transfer, archive và thao tác release.
- Merge, force-push, xóa nhánh/tag, phê duyệt và triển khai có liên quan đến môi trường nhạy cảm.

Với mỗi sự kiện quan trọng, cần xác định danh tính thực hiện, thời điểm, đối tượng, giá trị trước/sau nếu có, nguồn yêu cầu và ticket/phê duyệt liên quan. Đồng bộ thời gian giúp đối chiếu log giữa hệ thống quản lý mã, CI, IAM, cloud và hệ thống phát hành. Không ghi secret thô vào log hoặc ticket; chỉ lưu tham chiếu an toàn và metadata cần thiết.

Các chỉ số quản trị có thể theo dõi gồm tỷ lệ repository bật branch protection, tỷ lệ workflow dùng token read-only mặc định, số tài khoản admin, số token không có ngày hết hạn, số tích hợp không có owner, số quyền tạm thời quá hạn và thời gian thu hồi quyền sau khi nhân sự rời tổ chức. Chỉ số cần gắn với mục tiêu và chủ sở hữu khắc phục, tránh thu thập số liệu mà không có hành động.

## 12. Xử lý sự cố liên quan đến quyền kho mã

Khi nghi ngờ tài khoản, token hoặc tích hợp bị chiếm quyền, ưu tiên ngăn truy cập tiếp theo và bảo toàn bằng chứng:

1. Xác định danh tính, repository, tổ chức, token/app và khoảng thời gian có thể bị ảnh hưởng.
2. Thu hồi session/token/khóa bị lộ; vô hiệu hóa ứng dụng hoặc webhook nếu cần để chặn hành động tiếp diễn.
3. Tạm giới hạn quyền ghi, merge, bypass hoặc triển khai ở phạm vi bị ảnh hưởng theo quy trình ứng phó.
4. Bảo toàn audit log, commit, pull request, workflow run, runner log, artifact digest và lịch sử phê duyệt.
5. Kiểm tra thay đổi trong workflow, CODEOWNERS, branch rules, secret, dependency, runner và tích hợp.
6. Xác định commit hoặc artifact nào bị ảnh hưởng; nếu cần, tạo lại artifact từ revision đã xác minh và xác nhận provenance trước khi phát hành.
7. Khôi phục quyền theo nguyên tắc tối thiểu, cập nhật chính sách và ghi lại nguyên nhân, phạm vi, hành động khắc phục.

Không xóa repository, log hoặc runner image trước khi xác định nhu cầu bảo toàn bằng chứng. Việc cô lập hoặc tạm dừng phải do người có thẩm quyền thực hiện theo kế hoạch ứng phó để tránh làm mất dữ liệu phục vụ điều tra.

## 13. Checklist quản trị kho mã

- [ ] Mỗi người dùng có danh tính cá nhân, SSO/MFA theo chính sách và quyền được cấp qua nhóm phù hợp.
- [ ] Số lượng chủ sở hữu tổ chức và admin repository được giới hạn, có chủ sở hữu và lý do rõ ràng.
- [ ] Contributor, reviewer, maintainer và bot có quyền tách biệt theo nhiệm vụ.
- [ ] Quyền bypass, force-push, xóa nhánh/tag và thay đổi ruleset được giới hạn và kiểm toán.
- [ ] Nhánh chính và nhánh phát hành yêu cầu review, status check và bảo vệ phù hợp.
- [ ] File workflow, script release, IaC, dependency và cấu hình triển khai có code owner.
- [ ] Thay đổi CODEOWNERS được review; yêu cầu phê duyệt code owner đã được bật trong rules.
- [ ] Workflow token mặc định chỉ đọc; job có đặc quyền chỉ được cấp quyền cần thiết.
- [ ] Job xử lý mã không đáng tin không được truy cập secret production hoặc quyền deploy.
- [ ] Tài khoản tự động dùng danh tính riêng, token hẹp/ngắn hạn hoặc workload identity.
- [ ] Ứng dụng, webhook, deploy key và tích hợp có owner, permission tối thiểu và quy trình thu hồi.
- [ ] Quyền người dùng và máy được rà soát định kỳ, có xử lý tài khoản không còn nhu cầu.
- [ ] Audit log bao phủ thay đổi quyền, policy, workflow, tích hợp và thao tác phát hành.
- [ ] Có quy trình thu hồi credential, bảo toàn bằng chứng và khôi phục sau sự cố truy cập.

## 14. Đầu ra cần lưu sau mỗi đợt rà soát

Một đợt quản trị nên tạo ra hồ sơ có thể kiểm toán, gồm:

1. **Ma trận danh tính và quyền:** người dùng/nhóm/bot, repository, vai trò, permission hiệu lực, chủ sở hữu và thời hạn.
2. **Danh sách kiểm soát repository:** branch/tag rules, required checks, CODEOWNERS, default token permission, secret, runner và environment protection.
3. **Danh mục tích hợp:** ứng dụng, webhook, deploy key, token và workload identity cùng scope, owner, expiry/rotation và cách thu hồi.
4. **Bảng trách nhiệm:** ai yêu cầu, phê duyệt, triển khai, rà soát và xử lý sự cố cho từng hoạt động quản trị.
5. **Bằng chứng và ngoại lệ:** audit log, kết quả kiểm tra, ticket phê duyệt, ngoại lệ có thời hạn và kế hoạch khắc phục.

Rà soát lại khi tổ chức thay đổi cấu trúc nhóm, mở repository mới, thêm runner hoặc tích hợp, thay đổi quy trình release hay mở rộng quyền triển khai. Bảo vệ kho mã có hiệu quả khi quyền được cấp đúng người và đúng nhiệm vụ, thay đổi nhạy cảm có người chịu trách nhiệm review, và mọi thao tác quản trị quan trọng đều có thể truy vết từ yêu cầu đến kết quả.
