# Xây dựng .gitignore phù hợp và tránh đưa thông tin nhạy cảm vào kho mã

Terraform biến hạ tầng thành mã nguồn có thể review, quản lý phiên bản và triển khai lặp lại. Vì vậy, kho Git của một dự án Terraform cần giữ những tệp cấu hình và thông tin cần thiết để cộng tác, đồng thời loại khỏi lịch sử chia sẻ các dữ liệu sinh ra trong quá trình chạy và các giá trị bí mật. Một tệp .gitignore được thiết kế đúng giúp giảm nguy cơ commit nhầm state, kế hoạch triển khai, biến môi trường hoặc thông tin xác thực.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học làm việc với provider, resource, module, quy trình plan/apply, state, backend, khóa và CI/CD. Những thành phần này tạo ra nhiều loại tệp có mức độ nhạy cảm khác nhau. Bài thuộc chương **Cấu trúc cấu hình**, tập trung vào cách nhận diện tệp cần quản lý trong Git, xây dựng quy tắc bỏ qua phù hợp và xử lý an toàn khi bí mật đã bị đưa vào kho mã.

## 1. Phân biệt tệp cần commit và tệp cần bỏ qua

Không phải tệp nào xuất hiện trong thư mục Terraform cũng nên được chia sẻ qua Git. Hãy phân loại theo mục đích và nội dung của tệp trước khi viết quy tắc.

| Nhóm tệp | Ví dụ | Cách xử lý thông thường | Lý do |
|---|---|---|---|
| Cấu hình Terraform | `*.tf`, `*.tf.json` | Commit | Là mã nguồn mô tả hạ tầng và cần được review |
| Module và tài liệu | Thư mục module, README.md | Commit | Giúp tái sử dụng và giải thích cấu hình |
| Tệp khóa provider | `.terraform.lock.hcl` | Commit | Ghi nhận phiên bản và checksum provider để các môi trường cài dependency nhất quán |
| Thư mục làm việc Terraform | `.terraform/` | Bỏ qua | Chứa dữ liệu làm việc và dependency đã tải về |
| State cục bộ và bản sao | `*.tfstate`, `*.tfstate.*` | Bỏ qua | Có thể chứa thuộc tính tài nguyên, dữ liệu nhạy cảm và metadata hạ tầng |
| Tệp kế hoạch | `*.tfplan`, `*.plan` | Bỏ qua | Có thể chứa giá trị đầu vào và dữ liệu nhạy cảm được dùng trong kế hoạch |
| Tệp biến theo môi trường | `*.tfvars`, `*.tfvars.json` | Thường bỏ qua | Thường chứa cấu hình riêng môi trường, đôi khi có mật khẩu hoặc token |
| Tệp biến mẫu | `*.tfvars.example` | Có thể commit | Minh họa cấu trúc và tên biến bằng giá trị giả |
| Log sự cố | `crash.log`, `crash.*.log` | Bỏ qua | Có thể chứa đường dẫn, dữ liệu cấu hình hoặc thông tin chẩn đoán nội bộ |
| Tệp override cục bộ | `override.tf`, `*_override.tf` | Thường bỏ qua | Có thể làm thay đổi cấu hình hiệu lực chỉ trên máy của một người |
| Thông tin xác thực | `.env`, private key, credential file | Bỏ qua và lưu ngoài kho mã | Cho phép truy cập tài khoản hoặc tài nguyên |

Một quy tắc quan trọng: **`.terraform.lock.hcl` nên được commit**. Tệp này không phải state và không phải nơi lưu mật khẩu. Nó ghi lại lựa chọn provider cùng checksum để Terraform có thể cài đúng dependency đã được nhóm xác nhận. Bỏ qua tệp khóa làm giảm tính nhất quán giữa máy cá nhân và CI.

State cần được bảo vệ ngay cả khi một số giá trị đã được khai báo là `sensitive` trong Terraform. Thuộc tính `sensitive` chủ yếu kiểm soát cách giá trị được hiển thị trong đầu ra; nó không biến dữ liệu lưu trong state hoặc tệp kế hoạch thành dữ liệu vô hại.

## 2. Cách Git áp dụng .gitignore

`.gitignore` là tệp văn bản đặt trong kho Git, chứa các mẫu tên tệp và thư mục mà Git nên bỏ qua khi tìm các tệp chưa được theo dõi. Git đọc quy tắc từ thư mục hiện tại và các thư mục cha; quy tắc trong thư mục con có thể áp dụng riêng cho phần cây thư mục đó.

Một số cú pháp thường dùng:

| Mẫu | Ý nghĩa |
|---|---|
| `.terraform/` | Bỏ qua thư mục có tên `.terraform` ở bất kỳ cấp nào trong phạm vi tệp quy tắc |
| `*.tfstate` | Bỏ qua tên tệp kết thúc bằng `.tfstate` |
| `*.tfstate.*` | Bỏ qua bản sao hoặc tệp phụ có hậu tố sau `.tfstate.`, ví dụ `terraform.tfstate.backup` |
| `/terraform.tfvars` | Chỉ áp dụng cho tệp `terraform.tfvars` ở cùng cấp với .gitignore |
| `logs/` | Bỏ qua thư mục `logs` |
| `!example.tfvars` | Ngoại lệ: không bỏ qua tệp khớp với mẫu trước đó, nếu các thư mục cha của nó vẫn có thể được Git duyệt |

Dấu `!` dùng để mở lại một đường dẫn đã bị bỏ qua. Nếu một thư mục cha đã bị bỏ qua hoàn toàn, chỉ thêm ngoại lệ cho tệp con thường chưa đủ; cần mở lại cả thư mục cha theo đúng thứ tự quy tắc. Khi dùng ngoại lệ, hãy kiểm tra kết quả bằng `git check-ignore`.

Quy tắc bỏ qua chỉ ảnh hưởng tới tệp chưa được Git theo dõi. Nếu một tệp đã được commit, thêm tên tệp vào .gitignore không tự động loại tệp đó khỏi index hoặc lịch sử. Đây là điểm cần nhớ khi xử lý một tệp bí mật đã lỡ commit.

Có ba nơi thường dùng để khai báo quy tắc:

- `.gitignore` trong repository: quy tắc được chia sẻ cho cả nhóm và nên chứa các quy ước của dự án.
- `.git/info/exclude`: quy tắc riêng cho một bản clone, không được commit.
- Tệp ignore toàn cục của Git: phù hợp với tệp tạm của hệ điều hành hoặc IDE trên máy cá nhân, không nên dùng để thay thế quy tắc chung của dự án.

## 3. Mẫu .gitignore cho dự án Terraform

Một cấu hình khởi đầu có thể như sau:

```gitignore
# Terraform working directory and downloaded dependencies
.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Saved plan files and exported plan data
*.tfplan
*.plan
*.tfplan.json
*.plan.json

# Crash logs
crash.log
crash.*.log

# Variable files that may contain environment-specific values or secrets
*.tfvars
*.tfvars.json

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# User-specific Terraform CLI configuration
.terraformrc
terraform.rc

# Local environment files
.env
.env.*
!.env.example

# Private keys and certificate bundles (adjust to project conventions)
*.pem
*.key
*.p12
*.pfx
```

Đây là mẫu nền tảng, cần điều chỉnh theo quy ước và loại tệp thực tế của dự án. Hãy hiểu ý nghĩa từng nhóm trước khi sao chép:

- `.terraform/` chứa dữ liệu làm việc, plugin và module đã tải cho thư mục cấu hình. Những dependency này có thể được tải lại từ registry khi chạy `terraform init`.
- `*.tfstate` và `*.tfstate.*` bao phủ state cục bộ cùng các bản sao lưu có hậu tố. State thường chứa định danh tài nguyên, thuộc tính cấu hình, thông tin kết nối và đôi khi cả giá trị bí mật.
- `*.tfplan` và `*.plan` bao phủ các tệp kế hoạch được lưu bằng tùy chọn `-out`. Tệp kế hoạch có thể chứa dữ liệu đầu vào nhạy cảm, kể cả khi một số giá trị được đánh dấu `sensitive`.
- `*.tfvars` và `*.tfvars.json` bao phủ tệp cung cấp giá trị cho input variables. Một số dự án có thể có tệp biến mẫu an toàn để commit; nên dùng tên rõ ràng như `dev.tfvars.example` và chỉ điền giá trị giả.
- Các tệp override có thể thêm hoặc thay thế cấu hình trong quá trình chạy, vì vậy chúng thường dành cho thử nghiệm cục bộ. Nếu dự án chủ động quản lý override trong Git, hãy bỏ các mẫu tương ứng khỏi .gitignore và review chúng như mã nguồn bình thường.
- `.terraformrc` và `terraform.rc` là cấu hình CLI theo người dùng, có thể chứa thông tin xác thực cho private registry hoặc thiết lập máy cá nhân.
- `.env` và `.env.*` thường chứa biến môi trường cục bộ. Ngoại lệ `!.env.example` giữ lại tệp mẫu để hướng dẫn cấu trúc biến mà không đưa giá trị thật vào kho.
- Các mẫu private key và certificate bundle chỉ nên thêm khi quy ước dự án sử dụng các định dạng đó. Đừng dùng mẫu quá rộng nếu dự án có tệp mã nguồn hợp lệ mang cùng phần mở rộng.

Không thêm `.terraform.lock.hcl` vào danh sách bỏ qua. Kiểm tra rằng tệp khóa vẫn xuất hiện trong `git status` khi được tạo hoặc cập nhật và được đưa vào commit theo quy trình review của nhóm.

### 3.1. Giữ lại tệp mẫu an toàn

Nhóm vẫn có thể chia sẻ cấu trúc biến mà không chia sẻ giá trị thật. Ví dụ, tạo `terraform.tfvars.example`:

```hcl
region        = "example-region-1"
instance_size = "example-small"
environment   = "development"
```

Các giá trị trên chỉ minh họa định dạng. Tệp mẫu không nên chứa token, mật khẩu, khóa riêng hoặc ID nhạy cảm của môi trường thật. Khi cần, người dùng sao chép mẫu thành tệp riêng, chẳng hạn `terraform.tfvars`, rồi điền giá trị cục bộ. Tệp riêng này sẽ được quy tắc `*.tfvars` bỏ qua.

Với dự án có nhiều môi trường, có thể đặt tên mẫu rõ ràng:

```text
environments/
├── dev.tfvars.example
├── staging.tfvars.example
└── production.tfvars.example
```

Nội dung mẫu nên mô tả biến bắt buộc, kiểu dữ liệu và giá trị giả dễ nhận biết. Không dùng một giá trị trông giống credential thật để minh họa.

## 4. Nhận diện dữ liệu nhạy cảm trong dự án Terraform

Thông tin nhạy cảm không chỉ là mật khẩu. Khi review một thay đổi, cần chú ý tới các nhóm sau:

| Nhóm dữ liệu | Ví dụ | Vì sao cần bảo vệ |
|---|---|---|
| Bí mật xác thực | API token, client secret, mật khẩu database | Có thể cho phép đăng nhập hoặc gọi API với quyền được cấp |
| Khóa mật mã | Private key SSH, khóa ký, certificate kèm private key | Có thể cho phép giả mạo danh tính hoặc giải mã dữ liệu |
| Giá trị biến môi trường | `.env`, file biến môi trường theo môi trường | Có thể chứa credential, endpoint nội bộ hoặc thông tin triển khai |
| Terraform state | Địa chỉ, ID, thuộc tính tài nguyên, dữ liệu provider | Có thể tiết lộ cấu trúc hạ tầng và giá trị bí mật |
| Saved plan và output chẩn đoán | Tệp plan, JSON xuất từ plan, log sự cố | Có thể chứa giá trị cấu hình và thông tin nhạy cảm được dùng trong quá trình tính toán |
| Thông tin truy cập registry | Cấu hình CLI hoặc token private registry | Có thể cho phép tải module/provider riêng tư hoặc truy cập tổ chức |

Không nên giả định rằng đánh dấu biến hoặc output là `sensitive` sẽ mã hóa dữ liệu. Ví dụ:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Khai báo `sensitive` giúp Terraform che giá trị trong một số đầu ra CLI và giao diện. Giá trị vẫn có thể được lưu trong state và có thể xuất hiện trong dữ liệu kế hoạch hoặc các đầu ra có quyền truy cập tương ứng. Vì vậy, vẫn cần bảo vệ backend, quyền đọc state, tệp plan, log và nơi lưu bản sao.

## 5. Cung cấp bí mật mà không commit vào Git

Terraform cần nhận giá trị cấu hình và thông tin xác thực khi chạy. Hãy chọn cơ chế cung cấp phù hợp với môi trường, quyền truy cập và quy trình vận hành.

### 5.1. Dùng biến môi trường cho input variables

Terraform hỗ trợ đọc input variable từ biến môi trường có tiền tố `TF_VAR_`. Ví dụ, biến khai báo trong cấu hình là `database_password` có thể được cung cấp qua biến môi trường `TF_VAR_database_password`.

Trên PowerShell:

```powershell
$env:TF_VAR_database_password = "example-only-not-a-real-secret"
terraform plan
Remove-Item Env:TF_VAR_database_password
```

Trên bash hoặc zsh:

```shell
export TF_VAR_database_password="example-only-not-a-real-secret"
terraform plan
unset TF_VAR_database_password
```

Chuỗi minh họa ở trên không phải mật khẩu dùng thật. Không ghi giá trị bí mật vào script được commit, command history dùng chung, log CI hoặc ảnh chụp màn hình. Biến môi trường giúp tách giá trị khỏi tệp cấu hình nhưng không tự động giải quyết mọi rủi ro: tiến trình có quyền phù hợp vẫn có thể đọc môi trường, và cách lưu trữ shell history tùy hệ thống.

### 5.2. Dùng secret manager hoặc cơ chế danh tính của nền tảng

Trong môi trường dùng chung, nên ưu tiên hệ thống quản lý bí mật hoặc danh tính workload do tổ chức và nền tảng hỗ trợ. Ví dụ gồm secret manager của cloud, kho bí mật của CI/CD, HashiCorp Vault, HCP Terraform variable sets hoặc cơ chế workload identity.

Các nguyên tắc cần áp dụng:

1. Cấp quyền tối thiểu cho người dùng, pipeline và workload.
2. Tách credential theo môi trường và mục đích; tránh dùng chung một khóa quản trị cho mọi tác vụ.
3. Ưu tiên danh tính ngắn hạn hoặc cơ chế cấp credential tự động khi nền tảng hỗ trợ.
4. Giới hạn quyền đọc state và secret store theo vai trò.
5. Theo dõi việc truy cập và luân chuyển credential theo chính sách tổ chức.
6. Không in giá trị bí mật vào log, output, artifact hoặc thông báo lỗi của pipeline.

CLI của nhà cung cấp cloud có thể hỗ trợ đăng nhập và cấu hình profile trên máy phát triển. Tệp cấu hình cá nhân thường nằm ngoài repository; không sao chép thư mục credential vào dự án để tiện chia sẻ.

### 5.3. Tách cấu hình công khai và giá trị bí mật

Một cấu hình Terraform có thể khai báo tên biến, kiểu dữ liệu và cách sử dụng biến. Giá trị thật được cung cấp từ môi trường chạy hoặc kho bí mật.

```hcl
variable "region" {
  type        = string
  description = "Region used by the deployment"
}

variable "database_password" {
  type        = string
  sensitive   = true
  description = "Password supplied at runtime"
}
```

Đoạn cấu hình có thể commit vì nó chỉ khai báo giao diện đầu vào. Giá trị của `database_password` phải được cung cấp qua cơ chế bí mật đã chọn. Hãy review cả giá trị mặc định, ví dụ, test fixture và tài liệu để chắc chắn chúng không vô tình chứa thông tin truy cập thật.

## 6. Kiểm tra quy tắc ignore trước khi commit

Sau khi tạo hoặc cập nhật .gitignore, hãy kiểm tra cả quy tắc và trạng thái repository. Không chỉ dựa vào việc tệp không xuất hiện trong danh sách thay đổi.

### 6.1. Kiểm tra một đường dẫn có bị bỏ qua hay không

Dùng `git check-ignore -v` để biết tệp nào bị bỏ qua và quy tắc đến từ dòng nào:

```shell
git check-ignore -v terraform.tfstate
git check-ignore -v terraform.tfvars
git check-ignore -v .env
```

Nếu lệnh không in kết quả, đường dẫn có thể không khớp quy tắc ignore hoặc đã được Git theo dõi. Có thể dùng `--no-index` để kiểm tra mẫu kể cả khi tệp đã được theo dõi:

```shell
git check-ignore --no-index -v path/to/file
```

Kiểm tra tệp mẫu và tệp khóa provider:

```shell
git check-ignore -v terraform.tfvars.example
git status --short
```

Tệp mẫu an toàn và `.terraform.lock.hcl` thường không nên bị bỏ qua. Nếu một tệp cần commit lại bị ignore, xem quy tắc đang khớp, thứ tự các mẫu và ngoại lệ `!`.

### 6.2. Xem những tệp đang chờ commit

Trước khi commit, kiểm tra danh sách thay đổi:

```shell
git status --short
git diff --cached --name-only
git diff --cached
```

Lệnh đầu tiên hiển thị thay đổi trong working tree và index. Lệnh thứ hai liệt kê tên tệp đã đưa vào staging. Lệnh thứ ba hiển thị nội dung diff đã stage để review.

Hãy kiểm tra thủ công rằng:

- State, bản sao state và tệp plan không nằm trong danh sách commit.
- Tệp biến có giá trị thật, tệp .env và credential không nằm trong danh sách.
- Private key, certificate bundle và log chứa bí mật không được stage.
- Cấu hình Terraform, tài liệu, tệp mẫu an toàn và `.terraform.lock.hcl` được giữ lại khi cần.
- Diff không chứa token, mật khẩu, endpoint riêng tư hoặc dữ liệu người dùng.

Có thể bật secret scanning ở repository hoặc pipeline để phát hiện một số mẫu credential phổ biến. Công cụ quét hỗ trợ review nhưng không thay thế việc thiết kế quyền truy cập và quản lý bí mật.

## 7. Xử lý khi đã lỡ đưa tệp nhạy cảm vào Git

Nếu một tệp nhạy cảm đã được commit, thêm quy tắc vào .gitignore chỉ ngăn các tệp chưa được theo dõi trong tương lai. Git vẫn giữ bản đã commit trong index và lịch sử.

Với một tệp đã được theo dõi nhưng muốn giữ bản cục bộ, có thể bỏ theo dõi bằng:

```shell
git rm --cached -- path/to/secret-file
git commit -m "Stop tracking local secret file"
```

Lệnh `git rm --cached` loại tệp khỏi index nhưng giữ bản làm việc trên máy. Sau đó, bảo đảm quy tắc ignore phù hợp đã có trong .gitignore. Chỉ dùng cách này khi tệp chưa cần được theo dõi nữa và đã có phương án cung cấp dữ liệu an toàn.

Nếu credential thật đã xuất hiện trong commit hoặc bị chia sẻ ra ngoài:

1. Thu hồi hoặc luân chuyển credential ngay. Xem credential đã lộ là không còn an toàn, kể cả khi commit sau đã xóa tệp.
2. Kiểm tra log, artifact CI, bản clone, fork và bản sao lưu có thể chứa giá trị đó.
3. Nếu cần xóa dữ liệu khỏi lịch sử, dùng quy trình viết lại lịch sử Git đã được nhóm phê duyệt và phối hợp với tất cả người đang dùng repository. Việc này làm thay đổi commit hash và có thể ảnh hưởng các nhánh, fork hoặc bản clone.
4. Kiểm tra lại repository sau khi xử lý và xác nhận credential cũ không còn được chấp nhận.
5. Rà soát nguyên nhân để bổ sung ignore rule, secret scanning, review hoặc kiểm soát pipeline phù hợp.

Xóa một tệp khỏi commit mới không xóa được giá trị khỏi các commit cũ. Viết lại lịch sử cũng không thay thế việc thu hồi credential: bản sao cũ có thể vẫn tồn tại ở máy khác hoặc hệ thống lưu trữ.

## 8. Checklist trước khi đưa thay đổi Terraform vào kho mã

- [ ] .gitignore có quy tắc bỏ qua thư mục .terraform/.
- [ ] State cục bộ và bản sao state được bỏ qua.
- [ ] Tệp saved plan và các bản xuất plan chứa dữ liệu nhạy cảm được bỏ qua.
- [ ] Tệp biến theo môi trường và .env có giá trị thật không được commit.
- [ ] Tệp credential, private key và certificate bundle được lưu ngoài repository.
- [ ] Tệp mẫu chỉ chứa giá trị giả và có thể commit để hướng dẫn cấu hình.
- [ ] .terraform.lock.hcl được giữ lại và review như một phần của dependency.
- [ ] Tệp override cục bộ và CLI config cá nhân được xử lý theo quy ước dự án.
- [ ] git check-ignore -v xác nhận các mẫu quan trọng hoạt động như mong đợi.
- [ ] git status và staged diff đã được xem trước khi commit.
- [ ] Không có token, mật khẩu hoặc thông tin nhạy cảm trong mã, tài liệu, log và artifact.
- [ ] Bí mật được cung cấp bằng secret manager, biến môi trường hoặc cơ chế danh tính phù hợp.
- [ ] Nếu đã lộ credential, credential cũ đã được thu hồi hoặc luân chuyển và lịch sử được xử lý theo quy trình của nhóm.

## Tài liệu tham khảo

- [Git documentation: gitignore](https://git-scm.com/docs/gitignore)
- [Git documentation: git check-ignore](https://git-scm.com/docs/git-check-ignore)
- [Terraform documentation: Sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform CLI documentation: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform documentation: Input variables](https://developer.hashicorp.com/terraform/language/values/variables)
