# Ngăn một người tự đề xuất, tự duyệt và tự cấp quyền nhạy cảm

Trong bảo vệ kho mã và pipeline CI/CD, một thay đổi nguy hiểm có thể đi qua nhiều cổng kiểm soát mà vẫn chỉ do một người điều khiển. Người đó tạo pull request, tự phê duyệt, sửa quy tắc bảo vệ nhánh, cấp secret cho workflow rồi dùng quyền triển khai để đưa thay đổi lên production. Mỗi hành động riêng lẻ có thể trông hợp lệ trong hệ thống, nhưng khi một principal vừa đề xuất, vừa quyết định, vừa tự mở rộng quyền để thực hiện hành động thì các cổng kiểm soát không còn độc lập.

Rủi ro này thường được gọi là xung đột nhiệm vụ hoặc thiếu phân tách nhiệm vụ (separation of duties). Mục tiêu là bảo đảm một người không thể tự mình hoàn tất toàn bộ chuỗi hành động nhạy cảm. Người đề xuất cung cấp thay đổi và lý do; người phê duyệt độc lập đánh giá bằng chứng; người hoặc hệ thống quản trị danh tính cấp quyền theo chính sách đã được kiểm soát. Danh tính thực thi của pipeline chỉ nhận quyền cần thiết sau khi các điều kiện được đáp ứng.

Trong phạm vi bảo vệ toàn bộ pipeline CI/CD — từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành — cần bảo vệ cả nội dung mã lẫn những cơ chế quyết định ai được thay đổi mã, ai được duyệt và ai được cấp quyền. Một quy tắc review tốt sẽ mất tác dụng nếu cùng người đó có thể tự sửa quy tắc hoặc tự thêm mình vào nhóm có quyền bỏ qua review.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện các chuỗi hành động mà một principal có thể tự đề xuất, tự phê duyệt và tự cấp quyền.
- Thiết kế phân tách nhiệm vụ giữa người đóng góp, reviewer, chủ sở hữu môi trường, quản trị viên repository và người quản lý danh tính.
- Bảo vệ quy tắc branch protection, CODEOWNERS, workflow, secret và quyền quản trị khỏi thay đổi đơn phương.
- Áp dụng quyền tối thiểu, phê duyệt độc lập và cấp quyền có thời hạn cho hành động nhạy cảm.
- Thiết kế ngoại lệ khẩn cấp có kiểm soát và bằng chứng kiểm toán để truy vết quyết định.
- Đánh giá rủi ro còn lại khi tổ chức nhỏ không thể bố trí đủ người cho mọi vai trò.

## 1. Hiểu đúng xung đột nhiệm vụ

### Ba hành động cần được kiểm soát độc lập

Một thay đổi trong pipeline có thể đi qua ba nhóm hành động:

1. **Đề xuất:** tạo hoặc sửa mã, workflow, cấu hình build, quy tắc phát hành, yêu cầu secret hay quyền truy cập.
2. **Phê duyệt:** xác nhận thay đổi đáp ứng yêu cầu kỹ thuật, bảo mật và vận hành; cho phép hợp nhất hoặc triển khai.
3. **Cấp quyền:** cấp hoặc thay đổi quyền repository, quyền quản trị, quyền truy cập secret, quyền runner, quyền registry hay quyền cloud để hành động có thể diễn ra.

Một người có thể tham gia nhiều giai đoạn ở các công việc rủi ro thấp. Điều cần ngăn là một người có thể tự kiểm soát trọn vẹn một hành động nhạy cảm mà không có kiểm tra độc lập. Chẳng hạn, người tạo pull request không được tính là người review độc lập cho chính pull request đó. Người yêu cầu quyền quản trị production không được tự phê duyệt và tự cấp quyền ấy nếu chính sách yêu cầu kiểm soát hai người.

Phân tách nhiệm vụ không có nghĩa mọi thao tác đều cần một hội đồng. Hãy xác định các hành động có thể làm thay đổi ranh giới tin cậy, mở rộng đặc quyền, bỏ qua security gate hoặc ảnh hưởng đến production; sau đó yêu cầu một principal độc lập kiểm tra đúng những hành động đó.

### Phân biệt người dùng, vai trò và danh tính thực thi

- **Người dùng** là cá nhân đã được xác thực trên nền tảng quản lý mã, hệ thống IAM hoặc công cụ triển khai.
- **Vai trò** là tập hợp trách nhiệm và quyền được cấp theo chính sách, ví dụ contributor, reviewer, repository administrator, environment approver hoặc identity administrator.
- **Danh tính thực thi** là principal mà job, runner, bot hoặc service account dùng để gọi API và thao tác tài nguyên.
- **Chủ sở hữu tài nguyên** là nhóm chịu trách nhiệm về repository, môi trường, secret, registry hoặc tài khoản cloud.

Một người có thể giữ nhiều vai trò trong hệ thống, vì vậy chỉ kiểm tra tên vai trò là chưa đủ. Chính sách cần kiểm tra principal thực tế của người yêu cầu và người phê duyệt, quan hệ giữa họ, cũng như danh tính đã cấp hoặc sử dụng quyền. Một bot có tên khác người dùng cũng không tạo ra tính độc lập nếu người đề xuất có thể cấu hình hoặc điều khiển bot để tự duyệt yêu cầu của mình.

### Các tình huống xung đột thường gặp

| Chuỗi hành động | Vì sao nguy hiểm | Kiểm soát cần có |
|---|---|---|
| Tác giả pull request tự approve | Người tạo thay đổi tự xác nhận công việc của mình | Loại tác giả khỏi danh sách reviewer hợp lệ; yêu cầu reviewer độc lập |
| Maintainer sửa branch rule rồi tự hợp nhất | Người có quyền quản trị có thể bỏ qua chính sách review | Bảo vệ cấu hình quản trị, giới hạn bypass và ghi nhận thay đổi chính sách |
| Người đề xuất thêm mình vào CODEOWNERS hoặc nhóm reviewer | Có thể tự tạo ra người phê duyệt trên danh nghĩa | Review độc lập đối với thay đổi quyền sở hữu và cấu hình reviewer |
| Người viết workflow tự cấp secret hoặc quyền cloud cho workflow | Mã do họ kiểm soát nhận quyền cao hơn mà không có đánh giá | Tách quyền sửa workflow, quản lý secret và phê duyệt quyền |
| Người yêu cầu quyền production tự duyệt và tự cấp role | Không có kiểm tra độc lập đối với đặc quyền mới | Quy trình access request có approver độc lập và cấp quyền tự động theo quyết định |
| Người phát hành tự thay artifact sau phê duyệt | Đối tượng được triển khai có thể khác đối tượng đã duyệt | Gắn phê duyệt với digest bất biến và xác minh lại trước triển khai |

## 2. Thiết kế ma trận phân tách nhiệm vụ

Ma trận trách nhiệm giúp phát hiện một principal có thể nắm nhiều quyền xung đột. Có thể dùng RACI hoặc bảng quyền đơn giản, miễn là xác định được ai đề xuất, ai phê duyệt, ai thực thi và ai có quyền thay đổi chính sách.

| Hoạt động | Người đề xuất | Người phê duyệt độc lập | Bên thực thi / cấp quyền | Bằng chứng |
|---|---|---|---|---|
| Thay đổi mã ứng dụng | Contributor | Reviewer hoặc CODEOWNER không phải tác giả | Nền tảng hợp nhất theo branch rule | Pull request, commit SHA, review, trạng thái checks |
| Thay đổi workflow hoặc pipeline | Maintainer / contributor | CODEOWNER của pipeline và reviewer bảo mật khi cần | Nền tảng CI chạy workflow đã được chấp nhận | Diff workflow, phiên bản action, quyền token, kết quả kiểm tra |
| Thay đổi branch protection | Repository administrator yêu cầu | Chủ sở hữu repository hoặc security administrator độc lập | Quản trị viên được ủy quyền áp dụng cấu hình | Yêu cầu thay đổi, snapshot cấu hình trước/sau, audit event |
| Cấp quyền repository hoặc IAM | Người cần quyền hoặc quản lý trực tiếp | Resource owner và/hoặc security/IAM approver theo mức rủi ro | IAM/PAM hoặc administrator được ủy quyền | Access request, scope, thời hạn, quyết định, log cấp quyền |
| Cấp secret hoặc quyền environment | Owner của workflow/job đề xuất | Owner của secret/environment | Secret manager hoặc hệ thống CI cấp quyền | Secret reference, principal được phép đọc, job và môi trường |
| Phát hành production | Release manager hoặc automation yêu cầu | Environment approver độc lập | Deploy job với workload identity riêng | Digest, provenance, security gate, approval và deployment log |

Ma trận phải phù hợp với cơ cấu thật. Không nên chỉ ghi tên nhóm chung chung như “DevOps” nếu mọi thành viên trong nhóm đều có thể tự phê duyệt. Hãy định nghĩa tư cách reviewer hợp lệ, quyền được phép sử dụng và cách hệ thống xác minh tính độc lập.

### Định nghĩa các cặp quyền xung đột

Một số cặp quyền cần được đánh giá như xung đột:

- Sửa workflow phát hành và tự phê duyệt thay đổi workflow đó.
- Sửa branch protection hoặc danh sách CODEOWNERS và tự hợp nhất thay đổi.
- Yêu cầu quyền IAM và tự phê duyệt hoặc tự cấp quyền IAM.
- Sửa chính sách secret/environment và tự đọc secret hoặc triển khai.
- Tạo artifact, thay đổi provenance hoặc ký artifact và tự xác nhận artifact đó đủ điều kiện phát hành.
- Quản trị runner có đặc quyền và đồng thời kiểm soát mã không tin cậy chạy trên runner đó.

Một người có thể giữ hai vai trò trong tổ chức nhưng không nên được phép dùng hai quyền xung đột để hoàn tất cùng một yêu cầu. Có thể kiểm tra theo từng transaction: principal đề xuất, principal phê duyệt, principal thực thi thay đổi quyền và principal sử dụng quyền mới phải được ghi nhận riêng.

## 3. Bảo vệ các điểm kiểm soát trong kho mã

### Bảo vệ nhánh và quy tắc hợp nhất

Đối với nhánh phát hành hoặc nhánh chính:

- Yêu cầu pull request thay cho push trực tiếp; giới hạn người được phép ghi trực tiếp.
- Bắt buộc số lượng review phù hợp với mức rủi ro và loại tác giả khỏi reviewer hợp lệ của chính thay đổi đó.
- Yêu cầu review từ CODEOWNER đối với thư mục workflow, script build, cấu hình bảo mật và chính sách phát hành.
- Yêu cầu các status check và security gate bắt buộc phải hoàn tất trước khi hợp nhất.
- Hủy hiệu lực review khi có commit mới làm thay đổi nội dung đã được duyệt, nếu nền tảng hỗ trợ.
- Hạn chế quyền bypass. Nếu cần bypass, yêu cầu lý do, người phê duyệt độc lập và audit log.
- Ngăn người đề xuất thay đổi tự điều chỉnh các điều kiện bảo vệ đang áp dụng cho chính thay đổi đó.

Các tên tùy chọn và hành vi cụ thể khác nhau giữa nền tảng Git. Khi triển khai, hãy kiểm tra tính năng tương đương của nhà cung cấp và xác minh rằng người có quyền quản trị repository không thể âm thầm tắt các quy tắc bắt buộc.

### Dùng CODEOWNERS và review theo khu vực nhạy cảm

CODEOWNERS có thể chỉ định nhóm chịu trách nhiệm review các phần quan trọng của repository. Ví dụ:

```text
# Ví dụ minh họa; thay tên nhóm bằng nhóm được quản trị thực tế
/.github/workflows/       @org/pipeline-security
/build/                   @org/build-platform
/deploy/                  @org/release-engineering
/infra/iam/               @org/identity-security
/secrets-policy/          @org/security-operations
```

Tệp CODEOWNERS tự nó cũng là mã cấu hình có ảnh hưởng đến quyền phê duyệt. Vì vậy, thay đổi tệp này cần được một nhóm sở hữu độc lập review. Không để một pull request vừa thêm người gửi vào CODEOWNERS vừa được người đó tự phê duyệt. Nhóm được chỉ định phải được quản trị qua quy trình thành viên và quyền riêng, có kiểm tra xung đột nhiệm vụ.

CODEOWNERS cũng không thay thế branch protection. Cần cấu hình repository để yêu cầu review của code owner thực sự được áp dụng, đồng thời hạn chế bypass và quyền sửa quy tắc.

### Bảo vệ workflow và cấu hình pipeline

Workflow có thể thay đổi cách cấp token, lấy secret, chọn runner và triển khai. Cần coi thay đổi trong các thư mục pipeline là thay đổi đặc quyền:

- Bắt buộc review độc lập cho thay đổi workflow, reusable workflow, composite action, script build và deploy.
- Ghim action và dependency quan trọng bằng phiên bản bất biến hoặc digest khi nền tảng hỗ trợ.
- Review mọi thay đổi tăng quyền token, thêm secret, mở rộng trigger, thay đổi runner hoặc cho phép workflow chạy từ nguồn chưa tin cậy.
- Dùng quyền mặc định tối thiểu và khai báo quyền cụ thể ở từng job.
- Không cho phép một workflow chưa được review sửa branch protection, CODEOWNERS, IAM hoặc chính sách secret.
- Tách workflow kiểm tra mã đóng góp khỏi workflow phát hành có quyền cao.

Review cần tập trung vào tác động của thay đổi. Một dòng YAML có thể mở quyền ghi repository, chuyển runner sang nhóm có quyền cloud hoặc khiến pull request chưa tin cậy chạy trong ngữ cảnh đặc quyền.

## 4. Ngăn tự cấp quyền nhạy cảm

### Quản lý quyền theo vòng đời

Quyền nhạy cảm cần có quy trình riêng, từ yêu cầu đến thu hồi:

1. **Yêu cầu:** người dùng nêu tài nguyên, hành động, lý do nghiệp vụ, thời gian cần quyền và công việc cần hoàn thành.
2. **Xác định chủ sở hữu:** hệ thống xác định owner của repository, environment, secret hoặc tài khoản cloud.
3. **Đánh giá độc lập:** owner hoặc approver được ủy quyền kiểm tra nhu cầu, scope, thời hạn, xung đột nhiệm vụ và mức rủi ro.
4. **Cấp quyền:** IAM/PAM hoặc administrator được ủy quyền cấp đúng role và scope theo quyết định; người đề xuất không tự sửa membership hoặc policy để có quyền.
5. **Sử dụng:** quyền được kích hoạt trong khoảng thời gian cần thiết, có xác thực phù hợp và log hành động.
6. **Thu hồi và rà soát:** quyền tạm thời tự hết hạn; quyền lâu dài được rà soát định kỳ và thu hồi khi không còn nhu cầu.

Nếu hệ thống hỗ trợ, ưu tiên Just-in-Time (JIT) hoặc Privileged Access Management (PAM) để quyền quản trị chỉ được kích hoạt trong thời gian ngắn. Tránh quyền thường trực rộng cho developer, runner hoặc service account.

### Tách quyền quản lý khỏi quyền sử dụng

Một người quản lý secret không nhất thiết phải có quyền đọc giá trị secret. Một người quản trị IAM có thể cấu hình policy mà không cần quyền triển khai production. Một người quản trị runner không nên tự động có quyền sửa mã phát hành. Hãy tách các quyền sau khi phù hợp:

- Quản lý secret và policy truy cập secret.
- Đọc hoặc sử dụng secret trong job.
- Quản lý workload identity và role cloud.
- Sử dụng role cloud để triển khai.
- Quản trị runner, image runner và nhóm runner.
- Sửa workflow hoặc reusable workflow.
- Thay đổi policy branch protection, CODEOWNERS và môi trường.

Tách quyền giúp giảm khả năng một principal vừa mở quyền vừa sử dụng quyền đó để thực hiện hành động trái phép. Các hệ thống cần ghi lại ai thay đổi policy, ai phê duyệt, ai cấp quyền và job nào đã sử dụng quyền.

### Quy tắc cho secret và môi trường

- Secret chỉ được cấp cho workflow/job và môi trường có nhu cầu rõ ràng.
- Người đề xuất thay đổi workflow không được tự cấp secret production cho job đó.
- Việc thêm hoặc thay đổi người được phép đọc secret cần có owner phê duyệt và audit event.
- Environment production nên có protection rule hoặc approval gate độc lập.
- Chỉ deploy job được nhận workload identity có quyền triển khai; job build/test không được kế thừa quyền production.
- Thay đổi policy của environment hoặc secret phải được review như thay đổi đặc quyền.

Không dùng việc che giá trị secret trong log làm bằng chứng rằng quyền truy cập đã được kiểm soát. Cần ngăn principal không hợp lệ nhận secret ngay từ đầu.

## 5. Kiểm soát tính độc lập của phê duyệt

### Phê duyệt phải gắn với danh tính và nội dung cụ thể

Một quyết định phê duyệt có giá trị khi hệ thống biết ai đã phê duyệt và họ đã phê duyệt đối tượng nào. Bằng chứng nên bao gồm:

- Principal người đề xuất và principal người phê duyệt đã được xác thực.
- Mã pull request hoặc yêu cầu truy cập, repository và commit SHA.
- Nội dung thay đổi, đặc biệt các file workflow, CODEOWNERS, branch rules và cấu hình quyền.
- Quyết định approve/reject, thời điểm và lý do.
- Security gate, kết quả kiểm tra và chính sách áp dụng.
- Môi trường, artifact digest hoặc phạm vi quyền được cho phép.
- Principal thực thi việc hợp nhất, cấp quyền hoặc triển khai.

Không coi một bình luận “LGTM” từ cùng người tạo pull request là bằng chứng review độc lập. Cũng không dựa vào tên hiển thị hoặc email commit do người dùng tự khai báo; cần dùng actor ID hoặc principal từ hệ thống xác thực.

### Kiểm tra xung đột tự động

Có thể tự động từ chối phê duyệt khi principal phê duyệt trùng với người tạo yêu cầu. Pseudocode minh họa:

```text
if request.proposer_id == approval.approver_id:
    deny("Self-approval is not allowed")

if approval.approver_id not in policy.eligible_approvers:
    deny("Approver is not authorized")

if request.resource in approval.approver_conflict_scope:
    require_independent_approver()

if request.scope exceeds policy.max_scope:
    require_security_owner_approval()
```

Đây là logic minh họa, không phải cấu hình sẵn cho một nhà cung cấp. Trong triển khai thực tế, kiểm tra cả danh tính liên kết, nhóm thành viên, delegated approver và tài khoản automation. Một người không được né quy tắc bằng cách gửi yêu cầu dưới tên bot mà mình kiểm soát.

### Không để người phê duyệt tự thay đổi điều kiện

Người phê duyệt cần độc lập với người đề xuất và với thay đổi chính sách đang được xét. Ví dụ, khi yêu cầu tăng quyền production, người phê duyệt không được tự sửa danh sách approver để thêm mình vào rồi chấp thuận. Khi thay đổi CODEOWNERS, nhóm reviewer hiện hành phải review thay đổi theo quy tắc đã có trước đó.

Đối với thay đổi chính sách gốc như branch protection, danh sách administrator, trust policy của workload identity hoặc quyền bypass, nên có hai lớp kiểm soát: một người đề xuất và một người có thẩm quyền độc lập phê duyệt; thao tác áp dụng được thực hiện qua tài khoản quản trị được ủy quyền và ghi log.

## 6. Xử lý ngoại lệ và tình huống khẩn cấp

Không phải lúc nào cũng có đủ người để đáp ứng quy trình thông thường. Một sự cố production có thể yêu cầu hành động nhanh. Ngoại lệ cần được thiết kế trước thay vì tạo một tài khoản dùng chung hoặc bỏ toàn bộ branch protection.

Một quy trình break-glass có kiểm soát nên có:

- Tài khoản hoặc role khẩn cấp riêng, được bảo vệ bằng xác thực mạnh và không dùng hàng ngày.
- Phạm vi quyền nhỏ nhất đủ xử lý sự cố và thời gian kích hoạt ngắn.
- Lý do, mã sự cố, người yêu cầu, người phê duyệt hoặc cơ chế phê duyệt khẩn cấp đã định trước.
- Cảnh báo tức thời đến nhóm an ninh/vận hành khi quyền được kích hoạt.
- Log bất biến về principal, lệnh hoặc API action, tài nguyên và thời điểm.
- Rà soát sau sự cố bởi người độc lập; thu hồi quyền, xoay vòng credential nếu cần và ghi nhận hành động khắc phục.

Nếu thực sự chỉ có một người trực, có thể dùng phê duyệt khẩn cấp theo chính sách đã được tổ chức phê chuẩn trước, sau đó yêu cầu hậu kiểm độc lập trong thời hạn xác định. Không được biến ngoại lệ này thành con đường thường xuyên để tự phê duyệt. Mọi lần sử dụng phải có lý do và bằng chứng.

## 7. Áp dụng khi nhóm nhỏ hoặc tổ chức phân tán

Nhóm nhỏ có thể không có đủ nhân sự để tách riêng từng vai trò. Có thể giảm rủi ro bằng cách:

- Dùng reviewer thuộc nhóm khác hoặc CODEOWNER cấp tổ chức cho các thay đổi nhạy cảm.
- Yêu cầu hai người cho các hành động có thể mở rộng quyền hoặc triển khai production.
- Dùng policy engine để tự động kiểm tra điều kiện khách quan, nhưng vẫn giữ phê duyệt con người cho quyết định rủi ro cao.
- Đưa việc cấp quyền vào IAM/PAM tập trung để người quản lý dự án không tự thêm mình vào role.
- Dùng quyền tạm thời, scope hẹp và tự động hết hạn.
- Gửi audit log đến nhóm độc lập hoặc hệ thống lưu trữ mà người vận hành pipeline không thể sửa.
- Nếu một người buộc phải xử lý ngoại lệ, yêu cầu hậu kiểm và thu hồi quyền theo quy trình đã định.

Tự động hóa có thể giảm tải việc kiểm tra, nhưng không tự tạo ra độc lập nếu người đề xuất có thể thay đổi chính sách hoặc đầu vào của bộ máy tự động. Hãy bảo vệ policy, nguồn dữ liệu và danh tính của automation bằng quyền riêng, review và log.

## 8. Ví dụ: thay đổi workflow cần quyền truy cập production

Giả sử một maintainer muốn thêm bước triển khai mới vào workflow. Bước này cần đọc secret triển khai và gọi API cloud. Nếu maintainer có thể tự sửa workflow, tự approve pull request, tự thêm secret và tự cấp role cloud, một thay đổi mã có thể mở rộng quyền mà không có đánh giá độc lập.

Luồng kiểm soát phù hợp:

1. Maintainer tạo pull request, mô tả lý do, tài nguyên đích, quyền API cần thiết và cách rollback.
2. CODEOWNER của pipeline review thay đổi workflow; security reviewer đánh giá việc sử dụng secret, token và runner. Tác giả không được tính là reviewer của chính thay đổi.
3. Security gate kiểm tra quyền token, action/dependency, trigger, nguồn mã và việc job có thể chạy từ pull request chưa tin cậy.
4. Chủ sở hữu environment production đánh giá yêu cầu truy cập. IAM/security approver xác nhận scope và thời hạn của workload identity.
5. Quản trị viên được ủy quyền hoặc IAM automation cấp role giới hạn cho deploy job. Người đề xuất không thể tự thay đổi trust policy để nhận role đó.
6. Deploy job chỉ chạy sau khi artifact digest và provenance được xác minh, security gate đạt và environment approval còn hiệu lực.
7. Hệ thống ghi lại pull request, commit, reviewer, quyết định cấp quyền, principal deploy, digest và môi trường.
8. Khi công việc hoàn tất, quyền tạm thời hết hạn hoặc được thu hồi; quyền thường trực được đưa vào lịch rà soát.

Nếu pull request thay đổi workflow sau khi review, review cần được làm mới theo chính sách. Nếu digest artifact thay đổi, phê duyệt phát hành phải áp dụng lại cho digest mới. Nếu quyền cần thiết vượt quá scope đã duyệt, pipeline phải dừng để xin phê duyệt bổ sung.

## 9. Bằng chứng kiểm toán và giám sát

Để chứng minh phân tách nhiệm vụ có hiệu lực, hãy liên kết các sự kiện qua một mã yêu cầu hoặc correlation ID:

| Sự kiện | Trường nên lưu |
|---|---|
| Đề xuất thay đổi | Actor ID, repository, pull request, commit SHA, file nhạy cảm thay đổi, thời điểm |
| Review | Approver ID, quan hệ với proposer, trạng thái review, phạm vi đã xem, thời điểm |
| Thay đổi chính sách | Người yêu cầu, người phê duyệt, administrator áp dụng, cấu hình trước/sau, lý do |
| Cấp quyền | Principal nhận quyền, approver, resource/scope, role, thời hạn, ticket/request ID |
| Sử dụng quyền | Workload principal, job/run ID, token audience, tài nguyên được truy cập, hành động |
| Phát hành | Artifact digest, provenance, security gate, approver, environment, deploy principal và kết quả |
| Ngoại lệ khẩn cấp | Incident ID, người kích hoạt, scope, thời hạn, cảnh báo, hậu kiểm và thu hồi |

Gửi audit log đến hệ thống tập trung với quyền ghi riêng và kiểm soát chống sửa đổi. Người có quyền triển khai không nên có thể xóa dấu vết về lần triển khai của chính mình. Theo dõi các dấu hiệu như:

- Một người liên tục tự approve hoặc được thêm vào danh sách approver trước khi duyệt.
- Branch protection, CODEOWNERS, environment protection hoặc IAM policy bị nới lỏng ngay trước khi hợp nhất/phát hành.
- Một principal yêu cầu và nhận quyền nhạy cảm mà không có approver độc lập.
- Token hoặc role được cấp dài hạn cho runner/job không cần quyền đó.
- Bypass được dùng ngoài cửa sổ sự cố hoặc không có incident ID.
- Artifact được triển khai có digest khác với digest đã phê duyệt.

Cảnh báo cần gắn với hành động và tài nguyên cụ thể để nhóm xử lý xác minh được. Không nên cảnh báo chỉ theo tên người dùng nếu hệ thống có actor ID, principal hoặc resource ID đáng tin cậy hơn.

## 10. Checklist đánh giá phân tách nhiệm vụ

- [ ] Người tạo pull request không thể tự tính là reviewer độc lập cho chính thay đổi của mình.
- [ ] Thay đổi workflow, script build/deploy, CODEOWNERS và branch protection được review theo chính sách đã có trước đó.
- [ ] Người đề xuất không thể tự sửa danh sách approver hoặc điều kiện phê duyệt cho yêu cầu của mình.
- [ ] Quyền bypass được giới hạn, có lý do, có log và có hậu kiểm.
- [ ] Yêu cầu cấp quyền repository, secret, runner hoặc cloud có approver độc lập với người yêu cầu.
- [ ] Người quản lý policy được tách khỏi người sử dụng quyền nhạy cảm khi phù hợp.
- [ ] Quyền production và quyền quản trị được cấp theo scope tối thiểu, ưu tiên JIT và có thời hạn.
- [ ] Job build/test và job deploy dùng danh tính thực thi khác nhau khi ranh giới rủi ro yêu cầu.
- [ ] Phê duyệt gắn với commit SHA, artifact digest, môi trường và bằng chứng security gate.
- [ ] Ngoại lệ khẩn cấp có tài khoản/role riêng, thời hạn, cảnh báo và hậu kiểm.
- [ ] Audit log liên kết được người đề xuất, người phê duyệt, người cấp quyền, principal thực thi và hành động trên hệ thống đích.
- [ ] Có lịch rà soát quyền và cơ chế thu hồi khi vai trò, nhiệm vụ hoặc nhu cầu thay đổi.

Một kho mã được bảo vệ tốt phải khiến việc đề xuất thay đổi, quyết định chấp thuận và cấp quyền nhạy cảm trở thành các trách nhiệm có thể kiểm tra độc lập. Khi một người không thể tự sửa luật, tự duyệt ngoại lệ và tự mở rộng quyền cho chính mình, branch protection, security gate và quy trình triển khai mới tạo thành ranh giới tin cậy có giá trị.
