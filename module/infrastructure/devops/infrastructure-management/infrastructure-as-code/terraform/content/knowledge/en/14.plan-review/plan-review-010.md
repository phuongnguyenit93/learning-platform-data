# Xây dựng tiêu chí phê duyệt plan và lưu dấu vết người chấp thuận

## 1. Vì sao cần quy trình phê duyệt Terraform plan?

`terraform plan` cho biết Terraform dự định tạo, cập nhật, thay thế hoặc xóa những tài nguyên nào để đưa hạ tầng về trạng thái được mô tả trong cấu hình. Một plan có thể thay đổi một thẻ nhỏ, nhưng cũng có thể thay thế máy chủ, mở cổng truy cập, xóa ổ đĩa hoặc tác động đến cơ sở dữ liệu đang lưu dữ liệu quan trọng.

Vì vậy, trước khi apply ở môi trường dùng chung hoặc sản xuất, nhóm cần có tiêu chí để đánh giá mức độ an toàn và xác định người có quyền chấp thuận. Quy trình phê duyệt cần trả lời được các câu hỏi:

- Plan được tạo từ commit, workspace, backend và bộ biến nào?
- Những tài nguyên nào sẽ thay đổi và tác động dự kiến là gì?
- Có thao tác destroy, replacement, thay đổi quyền hoặc thay đổi mạng nhạy cảm không?
- Người review đã kiểm tra các rủi ro và điều kiện vận hành nào?
- Ai là người chấp thuận, chấp thuận lúc nào và cho đúng plan nào?
- Sau khi được duyệt, pipeline có apply đúng artifact đã review không?

Một quy trình tốt gắn quyết định phê duyệt với một plan cụ thể, lưu lại bằng chứng đủ để kiểm toán và cho phép truy vết từ thay đổi mã nguồn đến thao tác thực tế trên hạ tầng.

## 2. Phân biệt người tạo, người review, người phê duyệt và người apply

Trong quy trình triển khai có kiểm soát, các vai trò nên được xác định rõ:

| Vai trò | Trách nhiệm |
| --- | --- |
| Người đề xuất thay đổi | Tạo hoặc cập nhật cấu hình, giải thích mục tiêu và phạm vi thay đổi |
| Người tạo plan | Chạy Terraform trong đúng môi trường, tạo saved plan và đính kèm thông tin nguồn gốc |
| Người review kỹ thuật | Kiểm tra tài nguyên, thuộc tính, phụ thuộc, bảo mật, dữ liệu và tác động vận hành |
| Người phê duyệt | Đưa ra quyết định approve/reject theo chính sách và ghi nhận lý do |
| Người hoặc pipeline apply | Áp dụng đúng saved plan đã được chấp thuận và lưu kết quả thực thi |

Ở nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng với thay đổi có rủi ro cao nên tách người đề xuất và người phê duyệt. Người tạo plan không nên tự phê duyệt mọi thay đổi của chính mình trong môi trường sản xuất nếu chính sách yêu cầu kiểm soát chéo.

Terraform CLI không tự cung cấp một quy trình phê duyệt theo danh tính tổ chức. Việc xác thực người dùng, phân quyền approve, ghi nhận quyết định và bảo vệ lịch sử thường do hệ thống quản lý mã nguồn, CI/CD, ticket hoặc hệ thống quản trị thay đổi thực hiện. Terraform tạo plan và áp dụng plan; nền tảng điều phối phải bảo đảm đúng người có quyền thực hiện từng bước.

## 3. Tạo plan có thể review và tái sử dụng

Trước khi tạo plan, xác nhận đang ở đúng thư mục root module, backend, workspace và danh tính cloud. Cấu hình provider, phiên bản Terraform, provider lock file và các giá trị đầu vào đều có thể ảnh hưởng đến kết quả.

Quy trình cơ bản:

```bash
terraform fmt -check
terraform init
terraform validate
terraform workspace show
terraform plan -out=tfplan
```

`terraform plan -out=tfplan` lưu kế hoạch đã tính toán vào tệp nhị phân `tfplan`. Tệp này cho phép bước apply sử dụng chính kế hoạch đã tạo thay vì tính toán lại một kế hoạch khác.

Để xem nội dung theo dạng dễ đọc:

```bash
terraform show -no-color tfplan
```

Để xuất dạng JSON cho công cụ phân tích hoặc policy engine:

```bash
terraform show -json tfplan
```

Không nên chỉ gửi ảnh chụp màn hình phần tổng kết. Người review cần có đủ thông tin để kiểm tra từng tài nguyên và thuộc tính có tác động. Có thể cung cấp bản tóm tắt cho người phê duyệt cùng artifact plan được bảo vệ và báo cáo chi tiết dành cho reviewer kỹ thuật.

## 4. Tiêu chí 1: xác nhận đúng môi trường và nguồn gốc plan

Trước khi đánh giá thay đổi, người review cần xác nhận plan thuộc đúng môi trường dự kiến. Cùng một cấu hình có thể triển khai vào dev, test hoặc prod; chọn nhầm workspace hoặc backend có thể dẫn đến thay đổi sai tài khoản hoặc sai state.

Các thông tin cần đối chiếu:

- Tên repository, nhánh, pull request hoặc change request.
- Commit SHA đã tạo plan.
- Thư mục root module và module con liên quan.
- Tên workspace và định danh backend/state phù hợp với môi trường.
- Tài khoản, project, subscription, region hoặc endpoint mục tiêu.
- Phiên bản Terraform CLI và phiên bản provider được ghi trong `.terraform.lock.hcl`.
- Tệp biến được sử dụng và nguồn cung cấp biến quan trọng.
- Thời điểm tạo plan và pipeline run ID.

Không đưa credential, token hoặc giá trị bí mật vào thông tin audit. Chỉ ghi định danh môi trường và tham chiếu đến secret manager hoặc cơ chế danh tính được dùng.

Nếu không xác nhận được workspace, tài khoản hoặc commit nguồn, plan chưa đủ điều kiện để phê duyệt. Người review cần yêu cầu tạo lại plan trong đúng ngữ cảnh thay vì suy đoán từ tên artifact.

## 5. Tiêu chí 2: hiểu phạm vi tạo, cập nhật, thay thế và xóa

Người review cần đọc toàn bộ thay đổi, không chỉ xem dòng tổng kết `Plan: ...`. Các nhóm thao tác thường gặp:

| Dấu hiệu trong plan | Ý nghĩa thường gặp | Câu hỏi review |
| --- | --- | --- |
| `+` | Tạo resource mới | Tài nguyên có cần thiết, đúng môi trường và đúng cấu hình không? |
| `~` | Cập nhật tại chỗ | Thuộc tính nào thay đổi và có ảnh hưởng dịch vụ không? |
| `-/+` | Hủy resource cũ rồi tạo resource mới | Có downtime, mất dữ liệu hoặc thay đổi định danh không? |
| `+/-` | Tạo resource mới trước rồi hủy resource cũ | Nền tảng có cho phép hai đối tượng cùng tồn tại không? |
| `-` | Xóa resource | Có dữ liệu hoặc dịch vụ phụ thuộc cần giữ lại không? |

Khi plan có replacement hoặc destroy, phải xác định rõ nguyên nhân, đối tượng bị ảnh hưởng, thứ tự thao tác, khả năng khôi phục và người chịu trách nhiệm. Không coi replacement là một cập nhật thông thường chỉ vì số lượng resource trước và sau không đổi.

Các câu hỏi tối thiểu:

- Resource nào được thêm, sửa, thay thế hoặc xóa?
- Có tài nguyên nào thuộc phạm vi dùng chung hoặc được hệ thống khác sử dụng không?
- Thay đổi có tác động đến ID, IP, DNS, endpoint, route hoặc tên tài nguyên không?
- Có phụ thuộc nào bị thay đổi hoặc bị loại bỏ không?
- Kế hoạch có chứa thao tác ngoài phạm vi ticket hoặc pull request không?

## 6. Tiêu chí 3: đánh giá bảo mật và quyền truy cập

Các thay đổi liên quan đến danh tính, quyền, mạng và dữ liệu cần được review kỹ vì có thể mở rộng phạm vi truy cập hoặc làm suy yếu kiểm soát hiện có.

Kiểm tra ít nhất:

- IAM role, policy, service account, managed identity và quyền được cấp.
- Quyền mới có tuân theo nguyên tắc đặc quyền tối thiểu không?
- Security group, firewall, network ACL, route và endpoint có mở thêm đường truy cập không?
- Có cổng quản trị hoặc dịch vụ nội bộ nào bị mở ra Internet không?
- Bucket, database, snapshot hoặc storage có bị thay đổi chế độ công khai không?
- Encryption, key management, TLS và logging có bị tắt hoặc thay đổi không?
- Secret hoặc dữ liệu nhạy cảm có xuất hiện trong plan, output hoặc artifact không?

Một thay đổi như `0.0.0.0/0` trên cổng quản trị, cấp quyền `*` cho một principal rộng hoặc tắt mã hóa cần được xem là dấu hiệu rủi ro cao và phải có giải thích, biện pháp giảm thiểu cùng phê duyệt đúng cấp.

Đánh dấu `sensitive` trong Terraform không mã hóa nội dung saved plan. Cần bảo vệ quyền đọc artifact và log, đồng thời tránh sao chép giá trị bí mật vào comment hoặc bản ghi phê duyệt.

## 7. Tiêu chí 4: đánh giá dữ liệu, tính sẵn sàng và khả năng khôi phục

Thao tác thay thế hoặc xóa có thể ảnh hưởng đến dữ liệu và tính liên tục của dịch vụ. Trước khi approve, cần xác định:

- Resource có lưu dữ liệu lâu dài hay không?
- Snapshot, backup hoặc cơ chế replication gần nhất có tồn tại và đã được kiểm tra khả năng khôi phục chưa?
- Có thay đổi storage class, retention, versioning, encryption hoặc backup policy không?
- Thời gian downtime dự kiến và ảnh hưởng tới người dùng là gì?
- Có thể triển khai theo kiểu create-before-destroy, rolling hoặc blue/green không?
- Có quota, capacity hoặc giới hạn API đủ để tạo tài nguyên thay thế không?
- Kế hoạch rollback là gì nếu apply thành công một phần hoặc ứng dụng không hoạt động?

Không nên approve thao tác xóa cơ sở dữ liệu, bucket hoặc ổ đĩa chỉ dựa trên tên resource. Cần xác minh chủ sở hữu dữ liệu, chính sách lưu giữ, yêu cầu backup và xác nhận rằng dữ liệu có thể xóa theo quy trình.

## 8. Tiêu chí 5: đánh giá phụ thuộc và tác động dây chuyền

Một thay đổi có thể ảnh hưởng đến nhiều resource khác thông qua dependency graph. Ví dụ, thay thế VPC có thể kéo theo subnet, route, network interface và máy ảo; đổi khóa `for_each` có thể làm thay đổi địa chỉ state; thay đổi provider hoặc module có thể ảnh hưởng đến nhiều tài nguyên.

Reviewer nên kiểm tra:

- Resource nào phụ thuộc trực tiếp hoặc gián tiếp vào tài nguyên đang thay đổi?
- Có `replace_triggered_by`, `depends_on`, `create_before_destroy` hoặc `prevent_destroy` ảnh hưởng đến kế hoạch không?
- Thay đổi thứ tự list hoặc khóa map có làm địa chỉ resource instance thay đổi không?
- Có resource nào bị replacement dù nội dung nghiệp vụ không đổi không?
- Việc tạo trước resource mới có khả thi với tên duy nhất, quota và giới hạn dịch vụ không?

Khi cần, dùng `terraform graph` để quan sát quan hệ phụ thuộc. Đồ thị giúp hiểu thứ tự và phạm vi ảnh hưởng, nhưng plan vẫn là căn cứ chính để biết thao tác cụ thể trong lần triển khai này.

## 9. Tiêu chí 6: kiểm tra giá trị chưa xác định, drift và chi phí

Một số thuộc tính có thể hiển thị `known after apply` vì Terraform chỉ nhận được giá trị sau khi tạo hoặc truy vấn tài nguyên. Reviewer cần phân biệt giá trị chưa biết hợp lý với dữ liệu quan trọng chưa được xác định nhưng vẫn cần phê duyệt.

Đối với các giá trị chưa biết, hãy hỏi:

- Có ảnh hưởng đến quyền truy cập, phạm vi mạng hoặc định tuyến không?
- Có ảnh hưởng đến vị trí dữ liệu, encryption key hoặc endpoint không?
- Giá trị có được provider hoặc dịch vụ nền tảng kiểm soát theo cách dự đoán được không?
- Có thể xác minh kết quả sau apply bằng output hoặc bước kiểm tra riêng không?

Plan có thay đổi không đồng nghĩa cấu hình mới là nguyên nhân duy nhất. Provider refresh có thể phát hiện drift do thay đổi thủ công ngoài Terraform. Hãy đối chiếu với commit, lịch sử thay đổi và thông tin vận hành để xác định nguồn gốc.

Đánh giá chi phí khi plan tạo máy chủ, database, NAT gateway, load balancer, storage hoặc dịch vụ tính phí theo thời gian và lưu lượng. Nếu có thay đổi đáng kể, cần ước tính tác động theo chính sách ngân sách hoặc yêu cầu người phụ trách tài chính/kỹ thuật xác nhận.

## 10. Tiêu chí 7: kiểm tra policy và chất lượng cấu hình

Ngoài review thủ công, nhóm có thể tự động kiểm tra plan bằng policy-as-code. Terraform có thể xuất plan JSON:

```bash
terraform show -json tfplan > tfplan.json
```

Policy engine hoặc công cụ kiểm tra có thể đánh giá các điều kiện như:

- Không cho phép resource công khai ngoài danh sách được phê duyệt.
- Không cho phép tắt mã hóa hoặc logging ở môi trường sản xuất.
- Không cấp quyền quản trị rộng nếu không có ngoại lệ.
- Không xóa tài nguyên được bảo vệ hoặc chứa dữ liệu quan trọng.
- Bắt buộc tag owner, environment, cost center hoặc dữ liệu quản trị.
- Giới hạn loại máy chủ, region hoặc dịch vụ được phép sử dụng.

Kết quả policy check nên được lưu cùng pipeline run và gắn với đúng plan artifact. Policy pass không thay thế review con người cho thay đổi có tác động lớn; policy chỉ kiểm tra các điều kiện đã được mã hóa thành quy tắc.

Plan JSON và saved plan có thể chứa dữ liệu nhạy cảm. Hãy bảo vệ chúng như artifact có quyền truy cập hạn chế, tránh in toàn bộ JSON vào log công khai và đặt thời hạn lưu giữ phù hợp.

## 11. Phân loại mức rủi ro và cấp phê duyệt

Nhóm có thể xây dựng ma trận rủi ro để quyết định ai cần review và mức phê duyệt nào được yêu cầu. Ví dụ:

| Mức | Ví dụ | Yêu cầu review/phê duyệt |
| --- | --- | --- |
| Thấp | Thêm tag, mô tả hoặc thay đổi không ảnh hưởng runtime | Một reviewer kỹ thuật hoặc quy trình phê duyệt chuẩn |
| Trung bình | Thêm resource không lưu dữ liệu, thay đổi capacity hoặc cấu hình mạng nội bộ | Reviewer kỹ thuật và chủ sở hữu dịch vụ |
| Cao | Replacement máy chủ, thay đổi IAM, public network, database, storage hoặc xóa tài nguyên | Reviewer chuyên môn, chủ sở hữu dịch vụ và người phê duyệt có thẩm quyền |
| Rất cao | Thay đổi production diện rộng, xóa dữ liệu, thay đổi nền tảng bảo mật hoặc ảnh hưởng nhiều hệ thống | Phê duyệt nhiều bên, change window và kế hoạch rollback đã xác nhận |

Đây là mẫu tham khảo. Mỗi tổ chức cần định nghĩa tiêu chí cụ thể theo mức độ quan trọng của hệ thống, yêu cầu tuân thủ và khả năng khôi phục. Không nên chỉ dùng số lượng resource để phân loại rủi ro; một thay đổi duy nhất vào policy IAM hoặc database có thể có tác động lớn hơn hàng chục thay đổi tag.

## 12. Lưu dấu vết người chấp thuận

Một bản ghi phê duyệt cần liên kết được người chấp thuận với chính xác plan đã review. Tối thiểu nên lưu:

| Trường thông tin | Mục đích |
| --- | --- |
| Repository và commit SHA | Xác định mã nguồn tạo plan |
| Pull request/change ticket | Liên kết plan với yêu cầu thay đổi |
| Pipeline run ID | Truy vết lần chạy tạo artifact |
| Environment, workspace và backend identifier | Xác định phạm vi hạ tầng |
| Terraform version và provider lock file | Ghi nhận công cụ và provider được dùng |
| Plan artifact name và SHA-256 | Nhận diện và kiểm tra tính toàn vẹn của tệp plan |
| Thời điểm tạo plan | Xác định tuổi và bối cảnh của kế hoạch |
| Người review và người approve | Xác định trách nhiệm và quyền chấp thuận |
| Thời điểm quyết định | Ghi nhận khi nào plan được duyệt hoặc từ chối |
| Quyết định và lý do | Lưu trạng thái approve/reject cùng nhận xét |
| Apply run ID và kết quả | Liên kết quyết định với lần thực thi thực tế |

Không nên chỉ lưu tên hiển thị của người phê duyệt. Hãy dùng danh tính đã xác thực từ hệ thống quản lý mã nguồn hoặc CI/CD, ví dụ user ID, email tổ chức hoặc định danh tài khoản có thể truy vết. Bản ghi cần có dấu thời gian và quyền chỉnh sửa hạn chế.

Terraform không tự ghi lại quyết định approve của một cá nhân. Cần dùng cơ chế approval của nền tảng CI/CD, pull request review hoặc change management system để ghi nhận danh tính, thời điểm và quyết định. Nếu tổ chức yêu cầu audit bất biến, hãy lưu log trong hệ thống có kiểm soát sửa/xóa và chính sách retention phù hợp.

## 13. Gắn approval với đúng saved plan

Một rủi ro phổ biến là người review xem một plan, nhưng pipeline lại chạy `terraform apply` để tính toán hoặc áp dụng một plan khác. Để tránh tình huống này, approval cần gắn với artifact cụ thể.

Quy trình đề xuất:

1. Pipeline checkout đúng commit và khởi tạo đúng backend/workspace.
2. Pipeline chạy `terraform plan -out=tfplan`.
3. Pipeline tạo bản hiển thị dễ đọc bằng `terraform show -no-color tfplan` và có thể xuất JSON để policy check.
4. Pipeline tính SHA-256 của `tfplan`, lưu cùng metadata và tải artifact lên kho lưu trữ được bảo vệ.
5. Reviewer kiểm tra nội dung plan, policy result và thông tin nguồn gốc.
6. Người có thẩm quyền approve đúng pipeline run và đúng artifact hash.
7. Bước apply tải lại artifact đã được duyệt, xác minh hash và chạy `terraform apply tfplan`.
8. Pipeline ghi nhận actor thực thi, thời gian, kết quả apply và liên kết tới approval record.

Có thể tính hash của artifact trên Bash:

```bash
sha256sum tfplan
```

Hoặc PowerShell:

```powershell
Get-FileHash tfplan -Algorithm SHA256
```

Hash giúp phát hiện artifact bị thay đổi giữa lúc review và apply. Tuy nhiên, hash chỉ có giá trị khi bản ghi hash được lưu trong hệ thống đáng tin cậy và gắn với quyền truy cập/approval đã xác thực. Nếu tạo lại plan, kể cả từ cùng commit, cần xem đó là một artifact mới và review lại theo chính sách.

## 14. Kiểm tra tính hợp lệ của saved plan trước khi apply

Saved plan phản ánh cấu hình, đầu vào và state tại thời điểm tạo. Nó không phải giấy phép áp dụng vô thời hạn. Trong khoảng thời gian chờ review, state có thể thay đổi do một lần triển khai khác, thay đổi thủ công hoặc một quy trình tự động khác.

Terraform có thể từ chối apply saved plan nếu state đã thay đổi khiến kế hoạch không còn hợp lệ. Khi đó, không nên cố áp dụng bằng cách bỏ qua kiểm tra. Hãy tạo plan mới, đánh giá các khác biệt và xin phê duyệt lại.

Trước khi apply, pipeline cần xác minh:

- Artifact đúng với pipeline run đã được approve.
- SHA-256 khớp với hash trong approval record.
- Artifact thuộc đúng commit, workspace, backend và môi trường.
- Plan chưa bị thay thế bởi artifact khác.
- Thời gian từ lúc plan đến lúc apply còn trong giới hạn chính sách.
- Approval chưa bị thu hồi và chưa hết hiệu lực.

Nếu có thay đổi cấu hình, provider version, biến đầu vào hoặc state sau khi phê duyệt, cần đánh giá xem plan có còn phản ánh đúng ý định đã duyệt hay không. Thông thường, thay đổi có ý nghĩa sẽ yêu cầu tạo plan mới và review lại.

## 15. Mẫu bản ghi phê duyệt

Một bản ghi có thể được lưu trong hệ thống ticket, pull request hoặc CI/CD. Ví dụ cấu trúc dữ liệu minh họa:

```yaml
change_id: CHG-2026-0142
repository: infrastructure-live
commit_sha: 7f3a1d9c...
pull_request: 284
pipeline_run: terraform-prod-5831
environment: production
workspace: production
backend_ref: prod-state/terraform.tfstate
terraform_version: 1.9.x
provider_lock_digest: sha256:...
plan_artifact: tfplan
plan_sha256: 4b1c...
plan_created_at: 2026-11-30T09:30:00Z
reviewer:
  identity: reviewer@example.org
  reviewed_at: 2026-11-30T09:45:00Z
approver:
  identity: approver@example.org
  decision: approved
  approved_at: 2026-11-30T10:00:00Z
  comment: "Đã kiểm tra replacement, backup và cửa sổ triển khai."
apply:
  run_id: terraform-prod-5832
  actor: deployment-service
  completed_at: 2026-11-30T10:12:00Z
  result: succeeded
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc, không phải thông tin của một lần triển khai thực tế. Không đưa mật khẩu, token, access key hoặc nội dung nhạy cảm của plan vào bản ghi. `backend_ref` nên là định danh an toàn, không chứa thông tin xác thực.

## 16. Từ chối, thu hồi hoặc hết hạn phê duyệt

Phê duyệt cần có trạng thái rõ ràng. Nếu reviewer phát hiện thay đổi ngoài phạm vi, rủi ro chưa được xử lý hoặc thiếu bằng chứng, họ có thể từ chối plan và yêu cầu cập nhật. Khi plan thay đổi sau review, quyết định cũ không nên được tự động chuyển sang artifact mới.

Một số trường hợp cần yêu cầu phê duyệt lại:

- Commit hoặc cấu hình Terraform thay đổi sau khi plan được tạo.
- Provider lock file hoặc phiên bản Terraform thay đổi.
- Bộ biến đầu vào hoặc workspace/backend thay đổi.
- State bị cập nhật bởi một lần apply khác.
- Artifact hash không khớp.
- Approval đã hết hạn hoặc bị thu hồi.
- Plan mới có thao tác destroy/replacement hoặc thay đổi bảo mật ngoài phạm vi đã duyệt.

Nếu plan hết hạn, hãy tạo plan mới và review lại. Không dùng saved plan cũ chỉ vì artifact vẫn còn tồn tại trong kho lưu trữ.

## 17. Lưu trữ audit trail và bảo vệ bằng chứng

Bản ghi review và approval cần được lưu theo thời hạn phù hợp với chính sách vận hành, kiểm toán và tuân thủ. Nên lưu liên kết giữa pull request, pipeline run, plan artifact, approval record và apply result để có thể truy vết xuyên suốt.

Các biện pháp nên áp dụng:

- Giới hạn quyền đọc saved plan và plan JSON theo nguyên tắc đặc quyền tối thiểu.
- Lưu artifact trong kho có kiểm soát phiên bản, retention và quyền tải xuống.
- Ghi nhận actor và timestamp từ hệ thống xác thực, không cho phép người dùng sửa tùy ý.
- Giữ lại log policy check, review comment và kết quả apply.
- Ghi lại lý do cho các ngoại lệ hoặc quyết định phê duyệt khẩn cấp.
- Không lưu credential hoặc giá trị secret trong ticket, comment hoặc audit manifest.
- Đặt thời hạn xóa artifact theo chính sách vì plan có thể chứa dữ liệu nhạy cảm.

Audit trail cần đủ chi tiết để trả lời ai đã đề xuất, ai đã review, ai đã approve, plan nào được áp dụng và kết quả ra sao. Đồng thời, cần giới hạn dữ liệu nhạy cảm để bằng chứng kiểm toán không trở thành nguồn rò rỉ thông tin.

## 18. Checklist review và phê duyệt plan

- [ ] Đúng repository, commit, pull request và change ticket.
- [ ] Đúng tài khoản/project/subscription, region, backend và workspace.
- [ ] Phiên bản Terraform và provider lock file đã được xác nhận.
- [ ] Đã đọc toàn bộ resource tạo, cập nhật, replacement và destroy.
- [ ] Đã kiểm tra IAM, network, public exposure, encryption và logging.
- [ ] Đã xác minh dữ liệu, backup, retention và kế hoạch khôi phục.
- [ ] Đã đánh giá dependency graph, downtime, quota và chi phí.
- [ ] Đã xem xét các giá trị `known after apply` có ảnh hưởng đến an toàn.
- [ ] Policy checks đã chạy và kết quả được lưu.
- [ ] Người review và người approve đúng thẩm quyền, có danh tính xác thực.
- [ ] Approval gắn với đúng plan artifact và SHA-256.
- [ ] Saved plan chưa hết hạn và vẫn hợp lệ với state hiện tại.
- [ ] Pipeline apply đúng artifact đã được phê duyệt.
- [ ] Apply run ID, actor, thời gian và kết quả được ghi vào audit trail.

## 19. Kết luận

Phê duyệt Terraform plan cần dựa trên phạm vi thay đổi, môi trường, bảo mật, dữ liệu, phụ thuộc, chi phí và khả năng khôi phục. Người review cần hiểu các thao tác tạo, cập nhật, replacement và destroy, còn người phê duyệt phải có thẩm quyền phù hợp và đưa ra quyết định gắn với một kế hoạch cụ thể.

Lưu dấu vết commit, pipeline run, workspace, backend, provider version, plan hash, danh tính reviewer/approver, thời điểm và kết quả apply giúp tổ chức truy vết đầy đủ từ yêu cầu thay đổi đến hạ tầng thực tế. Khi pipeline áp dụng đúng saved plan đã được review, xác minh tính toàn vẹn artifact và lưu audit trail có kiểm soát, quy trình triển khai trở nên minh bạch, có thể kiểm toán và giảm nguy cơ thay đổi ngoài ý muốn.
