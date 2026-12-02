# Ngăn bí mật đi vào Git, bản xem trước và gói kết quả CI/CD

Infrastructure as Code (IaC) thường cần thông tin xác thực, mật khẩu, token, khóa API và dữ liệu cấu hình nhạy cảm để tạo hoặc kết nối tài nguyên. Nếu những giá trị này đi vào Git, bản xem trước pull request, Terraform plan, log hoặc artifact CI/CD, chúng có thể được lưu lâu hơn dự kiến và được nhiều người hoặc hệ thống truy cập hơn phạm vi cần thiết.

Bảo vệ bí mật trong quy trình IaC cần bao phủ toàn bộ vòng đời thay đổi: nơi secret được tạo và lưu, cách pipeline nhận danh tính, cách mã tham chiếu secret, cách kiểm tra trước commit, cách tạo plan, cách hiển thị kết quả review và cách lưu artifact. Một secret không xuất hiện trong file mã vẫn có thể bị lộ qua state, plan JSON, output, debug log hoặc báo cáo kiểm thử.

Bài học tập trung vào cách ngăn secret đi vào Git, bản xem trước và gói kết quả CI/CD; đồng thời giải thích giới hạn của Terraform khi xử lý giá trị nhạy cảm và cách ứng phó nếu bí mật đã bị commit.

## 1. Xác định những nơi secret có thể xuất hiện

Secret không chỉ nằm trong file cấu hình. Nó có thể xuất hiện ở nhiều điểm trong chuỗi phát triển và triển khai:

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| Mã nguồn | Password viết trực tiếp trong HCL, shell script hoặc YAML | Bất kỳ ai đọc repository có thể lấy secret |
| File biến | `terraform.tfvars`, `*.auto.tfvars`, `.env` | File có thể bị commit hoặc tải lên artifact |
| Git history | Secret đã bị xóa khỏi commit mới nhưng còn trong commit cũ | Clone, fork và cache vẫn có thể giữ giá trị |
| Pull request preview | Comment chứa toàn bộ plan hoặc output | Người không có quyền production có thể đọc dữ liệu |
| Terraform state | Giá trị secret do resource hoặc data source lưu lại | Người có quyền đọc state có thể lấy giá trị |
| Saved plan | File `.tfplan` hoặc bản JSON của plan | Artifact có thể chứa giá trị nhạy cảm |
| CI log | `echo`, shell tracing, debug log hoặc test report | Secret được lưu trong log và hệ thống tìm kiếm |
| CI artifact | Plan, file output, bundle hoặc báo cáo | Quyền tải xuống có thể rộng hoặc thời hạn lưu quá dài |
| Cache và workspace runner | File tạm, biến môi trường hoặc thư mục làm việc | Secret còn lại sau khi job kết thúc |

Một quy trình an toàn phải xem xét cả dữ liệu đầu vào, dữ liệu sinh ra và bản sao trung gian. Xóa secret khỏi file hiện tại không làm các bản sao trong Git history, state, artifact hoặc log tự biến mất.

## 2. Phân loại dữ liệu trước khi đưa vào IaC

Không phải mọi giá trị cấu hình đều là secret. Phân loại giúp xác định nơi lưu, cách truyền và quyền truy cập phù hợp.

| Loại dữ liệu | Ví dụ | Cách quản lý |
|---|---|---|
| Định danh tài nguyên | VPC ID, subnet ID, ARN | Có thể lưu trong cấu hình hoặc output nếu chính sách cho phép |
| Cấu hình không bí mật | Region, instance type, CIDR | Có thể quản lý trong Git và review |
| Thông tin nội bộ hạn chế | Account ID, tên nội bộ, endpoint riêng | Giới hạn phạm vi công bố theo chính sách |
| Secret | Password, API token, private key | Secret manager hoặc cơ chế cấp phát an toàn |
| Credential của pipeline | Cloud access token, session credential | Danh tính ngắn hạn, quyền tối thiểu |
| Dữ liệu nhạy cảm | PII, dữ liệu khách hàng, nội dung database | Không đưa vào fixture, log hoặc artifact kiểm thử |

Một giá trị có thể không phải mật khẩu nhưng vẫn cần hạn chế công bố. Ví dụ account ID hoặc ARN thường không phải secret theo nghĩa xác thực, nhưng có thể giúp người khác lập bản đồ hạ tầng. Chính sách tổ chức quyết định mức độ chia sẻ của các thông tin này.

## 3. Không ghi secret trực tiếp trong mã hoặc file biến được commit

Ví dụ không an toàn:

```hcl
variable "database_password" {
  type = string
}

resource "example_database" "main" {
  username = "app_user"
  password = "CorrectHorseBatteryStaple"
}
```

Mật khẩu viết trực tiếp trong HCL sẽ đi vào Git khi file được commit. Ngay cả khi secret được đặt trong file `terraform.tfvars`, file đó vẫn có thể bị commit nhầm hoặc được đính kèm vào pull request.

Nên tách cấu hình không nhạy cảm khỏi secret:

```hcl
variable "database_secret_arn" {
  description = "ARN của secret mà ứng dụng đọc khi chạy"
  type        = string
}

variable "app_instance_profile" {
  description = "Instance profile cấp quyền đọc secret cho ứng dụng"
  type        = string
}
```

Root module chỉ truyền định danh secret và quyền truy cập cần thiết cho workload. Ứng dụng dùng workload identity hoặc instance role để lấy giá trị từ secret manager khi chạy. Cách này giúp Terraform không cần đọc nội dung password chỉ để cấu hình ứng dụng.

Nếu nhà cung cấp tài nguyên yêu cầu Terraform gửi password trong lúc tạo resource, cần kiểm tra provider có hỗ trợ trường write-only hoặc cơ chế ephemeral phù hợp hay không. Nếu secret buộc phải đi qua Terraform, phải đánh giá kỹ việc lưu trong state và plan, giới hạn quyền đọc, mã hóa backend và thời gian lưu artifact.

## 4. Dùng secret manager và danh tính ngắn hạn

Secret manager lưu trữ, phân quyền, ghi nhận truy cập và hỗ trợ rotation cho các giá trị nhạy cảm. Tùy nền tảng, tổ chức có thể dùng AWS Secrets Manager, AWS Systems Manager Parameter Store (SecureString), Azure Key Vault, Google Secret Manager hoặc hệ thống quản lý secret nội bộ.

Nguyên tắc triển khai:

- Mỗi môi trường có secret riêng, tránh dùng chung production secret cho development hoặc staging.
- Cấp quyền đọc theo workload hoặc pipeline cụ thể.
- Chỉ đọc secret khi thực sự cần và tại thời điểm cần.
- Dùng rotation và quy trình thu hồi khi secret bị lộ.
- Ưu tiên để ứng dụng lấy secret lúc chạy bằng workload identity.
- Không in giá trị secret trong log, exception, metric label hoặc tracing.
- Ghi audit log về danh tính và thời điểm truy cập secret.

Với CI/CD, ưu tiên OIDC hoặc cơ chế federation để pipeline nhận credentials ngắn hạn từ cloud provider. Trust policy nên giới hạn repository, branch, workflow và môi trường được phép nhận role.

Không nên dùng một access key dài hạn có quyền quản trị toàn bộ account cho mọi pipeline. Credential ngắn hạn làm giảm thời gian khai thác nếu token bị lộ; quyền tối thiểu làm giảm phạm vi tài nguyên có thể bị tác động.

## 5. Hiểu đúng thuộc tính sensitive của Terraform

Terraform cho phép đánh dấu biến và output là nhạy cảm:

```hcl
variable "database_password" {
  description = "Mật khẩu database được cấp từ secret manager"
  type        = string
  sensitive   = true
}

output "database_connection_secret" {
  value     = var.database_password
  sensitive = true
}
```

Thuộc tính sensitive = true yêu cầu Terraform che giá trị trong một số đầu ra CLI và thông báo để giảm khả năng vô tình hiển thị. Tuy nhiên, đây không phải cơ chế mã hóa và không có nghĩa giá trị bị loại khỏi state hoặc saved plan.

Các giới hạn cần nhớ:

- Giá trị nhạy cảm vẫn có thể được lưu trong Terraform state.
- Saved plan có thể chứa giá trị nhạy cảm.
- Công cụ xuất plan hoặc output sang JSON có thể hiển thị giá trị thực cùng metadata đánh dấu sensitive.
- Người có quyền đọc state hoặc artifact có thể truy cập dữ liệu mà giao diện CLI thông thường đã che.
- Secret có thể bị lộ nếu mã chủ động in nó ra log hoặc truyền vào một công cụ không bảo vệ.

Ví dụ, `terraform output -json` và `terraform show -json` cần được xem là dữ liệu nhạy cảm khi cấu hình có secret. Không gửi kết quả JSON đầy đủ vào pull request comment, log công khai hoặc hệ thống lưu trữ có quyền truy cập rộng.

Sensitive là cơ chế giảm hiển thị vô tình. Nó không thay thế secret manager, mã hóa backend, quyền tối thiểu hoặc kiểm soát artifact.

## 6. Ephemeral value và write-only argument

Từ Terraform 1.10.0, ephemeral input variable cho phép dùng một số giá trị chỉ trong thời gian thực thi và không ghi chúng vào plan hoặc state trong các ngữ cảnh được Terraform cho phép.

Ví dụ khai báo:

```hcl
variable "bootstrap_token" {
  description = "Token dùng tạm trong bước bootstrap"
  type        = string
  sensitive   = true
  ephemeral   = true
}
```

Ephemeral value có giới hạn nơi sử dụng. Không thể truyền nó vào bất kỳ thuộc tính resource thông thường nào và kỳ vọng Terraform sẽ lưu lại. Nó chỉ được dùng trong các ngữ cảnh ephemeral được hỗ trợ, chẳng hạn một số provider configuration, provisioner hoặc write-only argument tương thích.

Một số provider và resource hỗ trợ write-only argument để nhận secret mà không lưu giá trị đó vào state. Cú pháp và khả năng hỗ trợ phụ thuộc provider và phiên bản; cần kiểm tra tài liệu của resource cụ thể trước khi thiết kế.

Không nên mặc định rằng chỉ cần thêm ephemeral = true là mọi secret sẽ an toàn. Nếu provider không hỗ trợ đường truyền write-only phù hợp, cần chọn kiến trúc khác, chẳng hạn workload lấy secret khi chạy, hoặc đánh giá rõ rủi ro state và plan.

## 7. Bảo vệ Terraform state và backend

Terraform state có thể chứa nhiều thuộc tính nhạy cảm mà provider trả về, kể cả giá trị được đánh dấu sensitive. Vì vậy, backend state cần được bảo vệ như một kho dữ liệu bí mật.

Các biện pháp quan trọng:

- Dùng remote backend có xác thực và mã hóa khi lưu trữ.
- Bật mã hóa truyền tải và mã hóa lưu trữ bằng khóa được quản lý phù hợp.
- Giới hạn quyền đọc state theo root module, môi trường và nhóm sở hữu.
- Tách state production khỏi development và staging khi cần ranh giới quyền mạnh.
- Bật locking để tránh nhiều tiến trình cùng ghi một state.
- Bật versioning hoặc backup và kiểm tra khả năng khôi phục.
- Ghi audit log cho truy cập và thay đổi backend.
- Không commit `*.tfstate`, backup state hoặc bản sao state vào Git.
- Không đưa state vào artifact hoặc ticket trừ khi có quy trình bảo vệ được phê duyệt.

Quyền đọc state cần được xem là quyền nhạy cảm. Một pipeline chỉ cần VPC ID có thể không cần quyền đọc toàn bộ state của mạng. Khi cần chia sẻ một vài giá trị, cân nhắc công bố chúng qua Parameter Store hoặc registry với quyền đọc hẹp hơn remote state.

## 8. Ngăn secret đi vào Git

### 8.1. Dùng .gitignore có chủ đích

Một ví dụ .gitignore cho repository Terraform:

```gitignore
# Terraform working directory
.terraform/

# Terraform state and backups
*.tfstate
*.tfstate.*

# Saved plans and crash output
*.tfplan
*.plan
crash.log
crash.*.log

# Local variable files
*.tfvars
*.auto.tfvars
!*.example.tfvars
!*.sample.tfvars

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Environment files
.env
.env.*
!.env.example

# Private keys and local credentials
*.pem
*.key
credentials/
secrets/
```

Không nên bỏ qua .terraform.lock.hcl. Lock file ghi nhận phiên bản provider đã chọn và thường nên được commit để các lần khởi tạo có dependency nhất quán.

Tệp ví dụ như staging.example.tfvars chỉ nên chứa giá trị giả hoặc không nhạy cảm. Không sao chép mật khẩu production vào file mẫu, kể cả khi file có đuôi .example.tfvars.

.gitignore chỉ ngăn những file chưa được Git theo dõi được thêm vào theo các mẫu tương ứng. Nó không tự bỏ theo dõi file đã commit và không xóa secret khỏi Git history. Nếu file đã nằm trong index, nhóm cần xử lý trạng thái theo dõi và điều tra các bản sao trước đó.

### 8.2. Kiểm tra trước khi commit

Trước khi commit, xem danh sách file đã stage:

```bash
git status --short
git diff --cached --name-only
git diff --cached
```

Đọc diff để kiểm tra cả nội dung và file mới. Chỉ xem tên file không đủ để phát hiện secret được dán vào một file HCL, YAML hoặc tài liệu có tên bình thường.

Có thể chạy secret scanner trên phần thay đổi hoặc toàn repository. Ví dụ, Gitleaks và TruffleHog hỗ trợ phát hiện nhiều mẫu credential và secret đã biết. Cấu hình scanner cần được cập nhật, false positive cần được xử lý có kiểm soát và kết quả cần được review.

Pre-commit hook có thể phát hiện sớm secret trước khi commit, nhưng hook trên máy cá nhân có thể bị bỏ qua hoặc không được cài đặt. Vì vậy, cần chạy secret scanning độc lập trong CI và bảo vệ nhánh chính bằng kết quả kiểm tra.

### 8.3. Sàng lọc file đã stage

Có thể kiểm tra tên file đã stage theo các mẫu phổ biến bằng PowerShell:

```powershell
git diff --cached --name-only | Select-String -Pattern "\.env|credentials|\.tfstate|\.tfplan|\.pem$|\.key$"
```

Lệnh này chỉ sàng lọc tên file. Không có kết quả không chứng minh nội dung đã stage an toàn. Cần kết hợp review diff và scanner kiểm tra nội dung.

## 9. Ngăn secret xuất hiện trong pull request preview

Pull request preview giúp reviewer hiểu plan trước khi phê duyệt. Tuy nhiên, đăng toàn bộ plan vào comment hoặc trang preview có thể mở rộng quyền đọc dữ liệu nhạy cảm.

Cần thiết kế preview theo nguyên tắc chỉ hiển thị thông tin cần thiết:

- Hiển thị số lượng resource được tạo, cập nhật, thay thế hoặc xóa.
- Hiển thị resource address và thuộc tính không nhạy cảm cần cho review.
- Che hoặc loại bỏ giá trị secret trước khi tạo comment.
- Không đính kèm state, raw plan hoặc plan JSON vào pull request công khai.
- Giới hạn quyền đọc preview theo repository và môi trường.
- Tránh in output nhạy cảm trong job summary.
- Giữ liên kết tới artifact riêng tư có kiểm soát nếu reviewer được phép truy cập.

Không nên tự viết một bộ lọc đơn giản bằng cách tìm chuỗi password hoặc token rồi xóa dòng tương ứng. Secret có thể nằm trong trường khác, trong cấu trúc lồng nhau hoặc trong dữ liệu provider trả về. Một bản preview an toàn cần dùng metadata sensitive của Terraform và chính sách allowlist các trường được phép hiển thị; vẫn phải coi bản JSON thô là dữ liệu nhạy cảm.

Nếu reviewer cần xem plan đầy đủ, cung cấp qua hệ thống artifact riêng có xác thực, phân quyền theo vai trò và thời hạn lưu phù hợp.

## 10. Bảo vệ saved plan và artifact CI/CD

Saved plan hữu ích vì job apply có thể sử dụng chính kế hoạch đã được review. Tuy nhiên, file plan có thể chứa cấu hình, giá trị biến và dữ liệu nhạy cảm.

Ví dụ tạo plan:

```bash
terraform plan -out="production.tfplan"
```

Không nên xem production.tfplan là file vô hại chỉ vì Terraform che secret trên màn hình. Cần bảo vệ plan artifact tương tự state:

- Lưu trong artifact store riêng tư, mã hóa và yêu cầu xác thực.
- Chỉ cấp quyền tải xuống cho reviewer và job apply được phép.
- Không đính kèm raw plan vào pull request công khai hoặc issue.
- Đặt thời hạn lưu ngắn theo nhu cầu review và triển khai.
- Xóa artifact khi hết hạn và tránh sao chép vào cache dùng chung.
- Gắn artifact với commit SHA, root module, môi trường và pipeline run.
- Kiểm tra artifact được apply đúng với lần review và đúng môi trường.
- Không đưa plan JSON đầy đủ vào log hoặc báo cáo công khai.

Lệnh sau có thể xuất biểu diễn JSON của plan:

```bash
terraform show -json production.tfplan
```

JSON output có thể chứa giá trị nhạy cảm ở dạng rõ, ngay cả khi metadata cũng đánh dấu trường đó là sensitive. Không nên coi terraform show -json là một bước redaction tự động. Nếu cần phân tích JSON bằng công cụ policy, xử lý trong job riêng có quyền hạn hẹp, tránh log nội dung và chỉ xuất kết quả đã được lọc theo allowlist.

## 11. Bảo vệ log, biến môi trường và workspace runner

CI log thường được lưu lâu, lập chỉ mục và có thể được chia sẻ với nhiều nhóm. Một lệnh debug vô tình in secret có thể tạo ra bản sao khó thu hồi.

Các quy tắc vận hành:

- Không dùng echo hoặc Write-Output để in secret.
- Không bật shell tracing như set -x trong đoạn xử lý bí mật.
- Không in toàn bộ environment variables.
- Không đặt secret trực tiếp trong command-line argument vì có thể xuất hiện trong process listing hoặc log.
- Không bật Terraform debug logging (TF_LOG) trong pipeline thường xuyên; nếu cần điều tra, giới hạn quyền và thời gian lưu log.
- Không in terraform output -json hoặc terraform show -json vào log.
- Không đưa secret vào tên resource, tag, commit message, test assertion hoặc exception.
- Dọn file tạm và workspace runner sau job theo chính sách.
- Dùng runner riêng hoặc môi trường cô lập cho triển khai production khi phù hợp.

Biến CI được đánh dấu masked chỉ giúp che một số chuỗi trong log theo quy tắc của nền tảng. Masking không ngăn script đọc biến, gửi secret ra mạng hoặc ghi vào artifact. Cần kết hợp bảo vệ biến, quyền truy cập job, network policy và review mã pipeline.

## 12. Tổ chức pipeline an toàn

Một pipeline IaC có thể chia thành các giai đoạn:

```mermaid
flowchart TD
    A["Pull request"] --> B["Secret scan và kiểm tra diff"]
    B --> C["fmt, validate và test"]
    C --> D["Nhận danh tính ngắn hạn qua OIDC"]
    D --> E["Tạo plan trong runner được bảo vệ"]
    E --> F["Lưu plan vào artifact store riêng tư"]
    F --> G["Tạo preview đã lọc"]
    G --> H["Review và phê duyệt"]
    H --> I["Apply đúng artifact đã duyệt"]
    I --> J["Kiểm tra sau triển khai"]
    J --> K["Hết hạn và xóa artifact"]
```

Pipeline cần đảm bảo:

- Pull request từ fork không tự động nhận secret production.
- Workflow production chỉ chạy từ branch/tag và protected environment được phép.
- Role chỉ có quyền cần thiết cho root module và môi trường.
- Plan và apply sử dụng cùng artifact đã được review, có kiểm tra nguồn gốc.
- Artifact và log có quyền truy cập, mã hóa và thời hạn lưu phù hợp.
- Job thất bại vẫn kích hoạt cleanup cho file tạm và runner.
- Secret scanning chạy trên thay đổi mới và định kỳ trên repository.
- Các bước có thể in dữ liệu nhạy cảm được chạy trong môi trường hạn chế.

Đừng truyền secret production vào job chỉ cần chạy terraform fmt, validate hoặc test bằng mock provider. Tách job không cần credentials khỏi job plan/apply giúp giảm số thành phần có thể truy cập bí mật.

## 13. Xử lý khi secret đã bị commit hoặc xuất hiện trong artifact

Nếu phát hiện secret bị lộ, cần ưu tiên vô hiệu hóa khả năng sử dụng secret trước khi xử lý lịch sử Git.

Quy trình ứng phó tham khảo:

1. **Xác định loại secret và phạm vi:** secret nào bị lộ, ở repository, branch, commit, log, PR preview hay artifact nào.
2. **Thu hồi hoặc rotate ngay:** vô hiệu hóa token, đổi password, thay khóa hoặc thu hồi certificate theo khả năng dịch vụ.
3. **Kiểm tra truy cập:** xem audit log, hoạt động đăng nhập, API call và tài nguyên có dấu hiệu bị thay đổi.
4. **Giới hạn bản sao:** thu hồi quyền truy cập artifact/log bị lộ, xóa bản tải lên theo chính sách và thông báo cho owner.
5. **Xử lý Git history:** nếu secret đã vào commit, phối hợp rewrite history khi cần và thông báo các nhóm có clone/fork cần đồng bộ.
6. **Quét lại:** chạy secret scanner trên branch, lịch sử và artifact liên quan để tìm bản sao khác.
7. **Cập nhật nguồn cấp phát:** chuyển sang secret manager hoặc cơ chế identity an toàn hơn.
8. **Ghi nhận sự cố:** lưu thời điểm, phạm vi, hành động thu hồi và biện pháp ngăn tái diễn mà không sao chép secret vào báo cáo.

Xóa dòng secret trong commit mới không làm secret cũ mất hiệu lực. Rewrite Git history cũng không thu hồi credential đã lộ; secret vẫn phải được rotate hoặc revoke. Các clone, fork, cache, log và artifact có thể tiếp tục giữ bản sao.

Nếu secret xuất hiện trong plan hoặc state, cần xử lý cả artifact và backend theo quy trình bảo mật. Không tải state hoặc plan về máy cá nhân để chia sẻ trong ticket hay chat nhằm xác minh secret.

## 14. Checklist trước khi tạo PR preview và artifact

Trước khi công bố kết quả pipeline, reviewer hoặc người vận hành có thể xác nhận:

- [ ] Không có secret viết trực tiếp trong HCL, YAML, shell hoặc file cấu hình.
- [ ] File tfvars, auto.tfvars, env, state, backup và saved plan không bị commit.
- [ ] File ví dụ chỉ chứa dữ liệu giả hoặc không nhạy cảm.
- [ ] .terraform.lock.hcl được giữ trong Git theo chính sách dependency.
- [ ] Secret scanner đã chạy trên diff và repository theo quy định.
- [ ] Pull request từ fork không nhận credentials production.
- [ ] Pipeline dùng OIDC hoặc credential ngắn hạn và quyền tối thiểu.
- [ ] Backend state được mã hóa, khóa và giới hạn quyền đọc.
- [ ] Preview chỉ hiển thị trường được phép; không đăng raw plan hoặc JSON.
- [ ] Plan artifact được lưu riêng tư, mã hóa, giới hạn người tải và có thời hạn.
- [ ] Log không in secret, environment variables hoặc JSON nhạy cảm.
- [ ] Workspace và file tạm được dọn sau job.
- [ ] Quy trình rotate/revoke đã sẵn sàng khi phát hiện lộ secret.

## 15. Những lỗi thường gặp khi bảo vệ secret trong IaC

- **Chỉ dựa vào .gitignore:** file đã được theo dõi vẫn có thể được commit và secret cũ vẫn còn trong history.
- **Cho rằng sensitive = true xóa secret khỏi state:** thuộc tính này chủ yếu kiểm soát hiển thị.
- **Đăng toàn bộ plan vào PR:** plan và JSON có thể chứa dữ liệu nhạy cảm.
- **Tin rằng masked CI variable là đủ:** script vẫn có thể đọc và gửi secret ra ngoài.
- **Lưu plan ở artifact công khai:** người không có quyền triển khai có thể tải dữ liệu.
- **Đưa secret vào command-line argument:** giá trị có thể lộ qua process listing hoặc log.
- **Bật debug log trong production:** log chi tiết có thể chứa request, response hoặc cấu hình nhạy cảm.
- **Chỉ xóa secret khỏi commit mới:** lịch sử cũ, fork, cache và artifact vẫn giữ bản sao.
- **Chỉ rewrite Git history mà không rotate:** credential đã lộ vẫn có thể sử dụng được.
- **Dùng Terraform đọc secret chỉ để chuyển tiếp cho ứng dụng:** giá trị có thể đi vào state hoặc plan dù ứng dụng chỉ cần ARN hoặc tên secret.

## Kết luận

Ngăn bí mật đi vào Git, bản xem trước và gói kết quả CI/CD đòi hỏi bảo vệ cả đầu vào lẫn dữ liệu được sinh ra trong quá trình IaC. Hãy lưu secret trong secret manager, ưu tiên danh tính ngắn hạn, để workload lấy bí mật khi chạy, bảo vệ state và saved plan như dữ liệu nhạy cảm, quét secret trong Git và chỉ công bố preview theo allowlist. sensitive = true giúp che hiển thị nhưng không loại giá trị khỏi state hoặc plan; ephemeral value và write-only argument chỉ hữu ích trong các ngữ cảnh được hỗ trợ. Khi secret bị lộ, rotate hoặc revoke trước, sau đó xử lý Git history, log và artifact để giảm các bản sao còn tồn tại.
