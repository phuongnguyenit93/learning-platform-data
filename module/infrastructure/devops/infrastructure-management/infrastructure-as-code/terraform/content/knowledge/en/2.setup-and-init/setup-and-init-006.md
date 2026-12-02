# Quan sát tệp được sinh ra và thay đổi sau khi chạy Terraform

Khi chạy Terraform, thư mục làm việc sẽ xuất hiện một số tệp và thư mục phục vụ việc tải provider, lưu thông tin backend, ghi nhận trạng thái tài nguyên và lưu kế hoạch triển khai. Một số tệp là đầu vào do người viết cấu hình quản lý; một số khác do Terraform hoặc provider sinh ra. Biết tệp nào được tạo ở từng bước giúp kiểm tra kết quả, nhận diện thay đổi ngoài dự kiến và bảo vệ state cùng thông tin nhạy cảm.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học sử dụng HCL để mô tả hạ tầng, chạy `init`, `plan` và `apply`, theo dõi đồ thị phụ thuộc và quản lý state. Bài này tập trung quan sát dấu vết trên hệ thống tệp sau từng lệnh, phân biệt state với metadata của backend, và xác định những tệp cần quản lý bằng Git hoặc cần bảo vệ.

## Mục tiêu

Sau bài học, người học có thể:

- Nhận diện các tệp Terraform tạo ra trong quá trình `init`, `plan`, `apply` và `destroy`.
- Phân biệt cấu hình nguồn, lock file, thư mục cache, plan file và state file.
- Quan sát thay đổi của tài nguyên và state sau mỗi lần chạy Terraform.
- Nhận biết drift khi tệp do Terraform quản lý bị sửa hoặc xóa bên ngoài.
- Quyết định tệp nào nên commit, bỏ qua hoặc bảo vệ khỏi truy cập trái phép.

## 1. Phân biệt cấu hình nguồn và tệp do Terraform tạo ra

Một root module thường chứa các file `.tf` do người viết tạo, chẳng hạn `main.tf`, `variables.tf` và `outputs.tf`. Đây là cấu hình nguồn mô tả tài nguyên mong muốn. Terraform đọc các file `.tf` trong cùng thư mục như một cấu hình thống nhất; tên file chỉ giúp con người tổ chức nội dung.

Khi khởi tạo và triển khai, Terraform bổ sung các tệp phục vụ thực thi. Ví dụ:

| Tệp hoặc thư mục | Được tạo hoặc cập nhật khi nào | Vai trò |
| --- | --- | --- |
| `.terraform/` | Thường được tạo khi chạy `terraform init` | Thư mục làm việc cục bộ chứa plugin provider, module đã tải và metadata backend. |
| `.terraform/providers/` | Khi `init` tải provider | Chứa các gói thực thi provider theo nguồn, phiên bản và nền tảng. |
| `.terraform/modules/` | Khi `init` tải module | Chứa bản module đã tải và metadata về module. |
| `.terraform.lock.hcl` | Khi `init` chọn provider, nếu dự án có provider cần khóa | Ghi phiên bản provider đã chọn và checksum để tái lập việc cài đặt. |
| `terraform.tfstate` | Khi dùng local backend và Terraform cần lưu state | Ghi nhận các đối tượng Terraform đang quản lý cùng thuộc tính và liên kết của chúng. |
| `terraform.tfstate.backup` | Có thể xuất hiện khi local state được cập nhật | Bản sao state trước đó do local backend lưu lại. |
| `tfplan` hoặc tên do người dùng chọn | Khi chạy `terraform plan -out=...` | Kế hoạch nhị phân đã lưu để xem xét và áp dụng sau. |
| `terraform.tfstate.lock.info` | Có thể xuất hiện tạm thời khi local backend khóa state | Thông tin khóa trong lúc một thao tác đang giữ state lock. |

Danh sách thực tế có thể khác nhau theo backend, workspace, phiên bản Terraform và provider. Không phải mọi dự án đều có tất cả các tệp trên. Đặc biệt, tên `terraform.tfstate` thường chỉ state của local backend; với remote backend, state được lưu ở dịch vụ từ xa.

## 2. Quan sát trước khi chạy Terraform

Để kết quả dễ đối chiếu, hãy tạo một thư mục thực hành mới và lưu các file cấu hình tại đó. Trước khi chạy lệnh, ghi nhận những file hiện có:

Trên Windows PowerShell:

```powershell
Get-ChildItem -Force
```

Trên Linux hoặc macOS:

```bash
ls -la
```

Ở trạng thái ban đầu, thư mục thường chỉ có các file cấu hình `.tf` và những file do người học chủ động thêm như `.gitignore`. Ghi lại danh sách này hoặc dùng `git status --short` nếu thư mục đã được khởi tạo Git. Việc chụp lại trạng thái ban đầu giúp phân biệt file mới được sinh ra với file đã tồn tại từ trước.

Ví dụ, root module có thể bắt đầu với một file `main.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "hello" {
  filename = "${path.module}/generated.txt"
  content  = "Tệp này được Terraform quản lý.\n"
}

output "generated_file_path" {
  description = "Đường dẫn tới tệp được tạo bởi Terraform"
  value       = local_file.hello.filename
}
```

Ví dụ dùng provider `hashicorp/local` để tạo một tệp cục bộ, nhờ đó có thể quan sát trực tiếp thay đổi trên đĩa mà không cần tạo tài nguyên cloud. Provider vẫn là plugin được Terraform tải và quản lý phiên bản như các provider khác.

## 3. Sau `terraform init`: thư mục làm việc và lock file

Chạy lệnh sau trong thư mục chứa `main.tf`:

```bash
terraform init
```

Terraform đọc khối `required_providers`, tìm provider theo địa chỉ `hashicorp/local`, tải phiên bản đáp ứng ràng buộc và chuẩn bị thư mục làm việc. Sau khi lệnh thành công, quan sát lại thư mục bằng `Get-ChildItem -Force` hoặc `ls -la`.

Thông thường sẽ thấy:

- `.terraform/`: thư mục ẩn do Terraform quản lý. Bên trong có thể có `providers/`, `modules/` và metadata của backend đã khởi tạo.
- `.terraform.lock.hcl`: lock file ghi lại phiên bản provider đã chọn và checksum của các gói cài đặt.

Kiểm tra provider đã được cấu hình bằng:

```bash
terraform providers
```

Lock file giúp những lần `init` tiếp theo, trên máy khác hoặc trong CI/CD, chọn cùng phiên bản provider đã được khóa nếu các ràng buộc vẫn tương thích. Khi muốn nâng phiên bản trong phạm vi cho phép, có thể chủ động chạy `terraform init -upgrade`, sau đó xem diff của `.terraform.lock.hcl` và kiểm thử thay đổi. Không sửa lock file bằng tay.

Thư mục `.terraform/` là dữ liệu làm việc cục bộ. Có thể tái tạo thư mục này bằng `terraform init` khi cần, nhưng việc xóa nó sẽ làm mất cache provider/module và metadata backend cục bộ, khiến Terraform phải khởi tạo lại. Thư mục này không thay thế state của local backend.

## 4. Sau `terraform plan`: kế hoạch thay đổi

Chạy:

```bash
terraform plan
```

Terraform đọc cấu hình, kiểm tra state hiện tại, truy vấn provider để làm mới thông tin tài nguyên khi phù hợp, rồi tính toán các hành động dự kiến. Với ví dụ `local_file`, plan sẽ cho biết Terraform dự kiến tạo tệp `generated.txt`.

Lệnh `terraform plan` thông thường hiển thị kế hoạch trên màn hình và không tạo tệp plan đã lưu. Nếu cần lưu kế hoạch để xem xét hoặc chuyển sang một bước triển khai riêng, dùng:

```bash
terraform plan -out=tfplan
terraform show -no-color tfplan
```

Lúc này, `tfplan` là một tệp nhị phân chứa kế hoạch đã tính toán. Có thể chọn tên khác như `reviewed.plan`; phần mở rộng không quyết định định dạng. Dùng `terraform show` để đọc nội dung thay vì mở trực tiếp bằng trình soạn thảo văn bản.

Plan file có thể chứa giá trị nhạy cảm từ cấu hình, state hoặc output. Hãy giới hạn quyền đọc, không commit file này lên Git và xóa khi không còn cần giữ theo quy trình của nhóm. Khi áp dụng một plan đã lưu, Terraform sử dụng chính kế hoạch đó:

```bash
terraform apply tfplan
```

Vì plan đã lưu là đầu vào cho bước apply, hãy xem xét kỹ nó trước khi chuyển cho pipeline hoặc người thực thi. Nếu cấu hình, state hoặc môi trường thay đổi khiến plan không còn phù hợp, hãy tạo và xem xét một plan mới.

## 5. Sau `terraform apply`: tài nguyên và state

Khi đã xem xét kế hoạch, chạy:

```bash
terraform apply
```

Terraform yêu cầu xác nhận trước khi thực hiện kế hoạch tương tác. Với ví dụ local provider, thao tác sẽ tạo `generated.txt` trong thư mục root module. Sau khi apply thành công, quan sát lại danh sách file: ngoài `.terraform/` và `.terraform.lock.hcl`, có thể thấy `generated.txt` và `terraform.tfstate` nếu dự án đang dùng local backend.

State là bản ghi Terraform dùng để liên kết địa chỉ resource trong cấu hình với đối tượng thực tế mà provider quản lý. Trong ví dụ, resource có địa chỉ `local_file.hello`. Có thể quan sát resource trong state bằng:

```bash
terraform state list
terraform state show local_file.hello
```

Lệnh `terraform state list` liệt kê địa chỉ resource đang được theo dõi. `terraform state show` hiển thị thuộc tính của một resource. Có thể dùng `terraform show` để xem biểu diễn state hiện tại theo dạng dễ đọc.

Với local backend mặc định, state thường nằm ở `terraform.tfstate` trong thư mục root module. Khi state được cập nhật, local backend có thể tạo `terraform.tfstate.backup` để giữ bản state trước đó. Backup này không phải cơ chế sao lưu dài hạn: nó nằm cùng môi trường lưu trữ và có thể mất nếu thư mục hoặc máy bị hỏng.

Không phải mọi dự án đều có `terraform.tfstate` ở thư mục hiện tại. Khi dùng remote backend, state được lưu ở nơi backend quy định, chẳng hạn dịch vụ lưu trữ từ xa. Thư mục `.terraform/` vẫn giữ dữ liệu làm việc và thông tin backend cục bộ, nhưng không có nghĩa bản state chính được lưu tại đó. Với remote backend, hãy dùng công cụ của backend để kiểm tra quyền truy cập, lịch sử phiên bản, mã hóa và cơ chế khóa.

Một số cấu hình backend có metadata trong `.terraform/terraform.tfstate`. File này lưu thông tin cấu hình backend đã khởi tạo; nó không phải state tài nguyên ở root module. Không chỉnh sửa hoặc commit metadata này. Tránh truyền secret backend trực tiếp trong cấu hình hoặc tham số init vì thông tin nhạy cảm có thể bị lưu trong metadata, log hoặc lịch sử shell.

## 6. Quan sát thay đổi qua các lần chạy

Sau lần apply đầu tiên, sửa nội dung `content` trong resource:

```hcl
resource "local_file" "hello" {
  filename = "${path.module}/generated.txt"
  content  = "Nội dung đã được cập nhật bởi Terraform.\n"
}
```

Chạy lại:

```bash
terraform plan
```

Terraform so sánh cấu hình mới với state và thông tin provider đọc được. Kế hoạch sẽ cho biết tệp cần được cập nhật hoặc thay thế theo cách resource `local_file` định nghĩa vòng đời của nó. Đọc ký hiệu hành động trong plan, đặc biệt các dấu hiệu tạo, cập nhật và xóa/tạo lại. Chỉ sau khi hiểu tác động mới chạy `terraform apply`.

Có thể theo dõi diff cấu hình bằng Git:

```bash
git status --short
git diff -- main.tf
```

Git hiển thị thay đổi ở file nguồn và các file được theo dõi. File state, cache và plan thường bị `.gitignore` bỏ qua, vì vậy chúng có thể không xuất hiện trong `git status`. Muốn quan sát các file đó, dùng lệnh liệt kê thư mục hoặc kiểm tra trực tiếp bằng công cụ hệ điều hành.

### Drift khi tệp bị thay đổi bên ngoài

Giả sử sau khi apply, người học mở `generated.txt` và sửa nội dung thủ công, hoặc xóa tệp khỏi thư mục. Lần `terraform plan` tiếp theo, provider `local_file` có thể phát hiện nội dung không còn khớp với state và cấu hình, rồi đề xuất tạo lại hoặc điều chỉnh resource. Đây là một dạng drift: trạng thái quan sát được của đối tượng khác với trạng thái Terraform kỳ vọng.

Nếu một file khác được tạo thủ công mà không có resource tương ứng trong cấu hình, Terraform không tự động nhận quyền quản lý file đó. Terraform chỉ quản lý những đối tượng được khai báo và theo dõi trong state. Không sửa trực tiếp `terraform.tfstate` để ép Terraform nhận một thay đổi; hãy dùng các lệnh state phù hợp hoặc điều chỉnh cấu hình theo quy trình được kiểm soát.

## 7. Workspace, khóa state và các tệp tạm

Workspace cho phép một cấu hình root module duy trì các state độc lập. Kiểm tra workspace hiện tại bằng:

```bash
terraform workspace show
terraform workspace list
```

Với local backend, state của workspace `default` thường nằm tại `terraform.tfstate`. Các workspace khác thường có state trong thư mục `terraform.tfstate.d/<workspace-name>/`. Vì vậy, khi kiểm tra file state, cần xác nhận workspace đang được chọn trước để tránh đọc nhầm môi trường.

Khi một lệnh cần độc quyền cập nhật state, Terraform sử dụng state locking nếu backend hỗ trợ. Với local backend, có thể thấy tệp thông tin khóa như `terraform.tfstate.lock.info` trong thời gian thao tác; tệp này thường được dọn sau khi lệnh kết thúc. Remote backend có thể dùng cơ chế khóa riêng như lease hoặc bản ghi khóa từ dịch vụ lưu trữ. Không xóa tệp khóa khi chưa xác minh tiến trình Terraform đã dừng và khóa thực sự bị bỏ lại. Nếu cần giải phóng khóa từ xa, chỉ dùng quy trình và lệnh `terraform force-unlock` khi đã xác nhận lock ID cùng tình trạng thao tác.

Nếu Terraform gặp lỗi nghiêm trọng, có thể xuất hiện `crash.log` chứa thông tin chẩn đoán. Kiểm tra và xử lý log theo quy định bảo mật của nhóm vì log có thể chứa đường dẫn, cấu hình hoặc dữ liệu nhạy cảm. Đây không phải tệp luôn được tạo trong mỗi lần chạy.

## 8. Sau `terraform destroy`: điều gì còn lại?

Trong môi trường thực hành, sau khi xác nhận không còn cần tài nguyên, chạy:

```bash
terraform destroy
```

Terraform lập kế hoạch xóa các resource được quản lý và yêu cầu xác nhận. Với ví dụ này, `generated.txt` sẽ bị xóa. State được cập nhật để phản ánh các resource đã bị loại bỏ; file state của local backend thường vẫn còn để ghi nhận trạng thái rỗng và thông tin liên quan. Các file cấu hình, `.terraform/` và `.terraform.lock.hcl` vẫn còn.

`terraform destroy` không có nghĩa là xóa thư mục dự án, lock file hoặc cache provider. Nó xóa các resource mà cấu hình và state đang quản lý. Nếu mục tiêu là dọn sạch thư mục cache, hãy xử lý riêng sau khi các thao tác Terraform đã kết thúc và bảo đảm không nhầm với state hoặc file cấu hình.

## 9. Quyết định file nào được đưa vào Git

Một `.gitignore` cơ bản cho root module thực hành có thể là:

```gitignore
# Terraform working directory
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plans
tfplan
*.tfplan
*.plan

# Variable files that may contain secrets
*.tfvars
*.tfvars.json

# Crash logs
crash.log
crash.*.log
```

Nên commit các file cấu hình `.tf`, file ví dụ biến không chứa secret như `terraform.tfvars.example`, và `.terraform.lock.hcl`. Lock file giúp nhóm tái lập phiên bản provider; không đưa nó vào `.gitignore`. Cần xem xét nội dung trước khi commit mọi file vì output, plan và state có thể chứa dữ liệu nhạy cảm.

| Nhóm | Xử lý khuyến nghị | Lý do |
| --- | --- | --- |
| File `.tf` và ví dụ cấu hình | Commit sau khi review | Đây là cấu hình nguồn cần chia sẻ và kiểm soát phiên bản. |
| `.terraform.lock.hcl` | Commit | Khóa phiên bản provider và checksum đã chọn. |
| `.terraform/` | Bỏ qua | Cache và metadata làm việc cục bộ, có thể tạo lại bằng `init`. |
| State và state backup | Không commit; lưu theo backend an toàn | Có thể chứa thuộc tính nhạy cảm và dữ liệu liên kết tài nguyên. |
| Saved plan | Không commit; lưu tạm có kiểm soát nếu cần | Là tệp nhị phân có thể chứa dữ liệu nhạy cảm và kế hoạch triển khai cụ thể. |
| File `.tfvars` thật | Chỉ lưu an toàn, không commit nếu chứa bí mật | Có thể chứa mật khẩu, token hoặc ID môi trường nội bộ. |

Không coi `.gitignore` là biện pháp bảo vệ dữ liệu đã được commit trước đó. Nếu state hoặc secret đã bị đưa vào Git, cần xử lý sự cố, thu hồi hoặc xoay vòng thông tin xác thực có liên quan và làm sạch lịch sử theo quy trình của tổ chức.

## 10. Bài thực hành quan sát vòng đời file

Tạo một thư mục mới với file `main.tf` theo ví dụ ở phần 2. Thực hiện lần lượt các bước và ghi lại file nào xuất hiện hoặc thay đổi:

1. Chạy `Get-ChildItem -Force` hoặc `ls -la` để ghi nhận trạng thái ban đầu.
2. Chạy `terraform init`, quan sát `.terraform/` và `.terraform.lock.hcl`.
3. Chạy `terraform plan`, xác nhận plan dự kiến tạo `generated.txt`; kiểm tra thư mục để thấy plan mặc định không được lưu thành file.
4. Chạy `terraform plan -out=tfplan`, sau đó dùng `terraform show -no-color tfplan` để đọc plan đã lưu.
5. Chạy `terraform apply tfplan`, kiểm tra `generated.txt`, `terraform.tfstate` nếu dùng local backend và kết quả `terraform state list`.
6. Sửa nội dung `content` hoặc sửa/xóa `generated.txt` bằng trình soạn thảo, chạy `terraform plan` và giải thích drift được phát hiện.
7. Chạy `terraform apply` sau khi review plan, quan sát file và state thay đổi.
8. Chạy `terraform destroy`, xác nhận `generated.txt` được dọn và ghi nhận các file cấu hình, lock file, cache hoặc state còn lại.

Trong báo cáo thực hành, ghi rõ backend và workspace đã sử dụng. Nếu dùng remote backend, chỉ ra nơi state được lưu theo cấu hình thực tế; không kết luận rằng state phải xuất hiện dưới dạng `terraform.tfstate` trong thư mục dự án.

## Tự kiểm tra

- Sau `terraform init`, thư mục `.terraform/` và `.terraform.lock.hcl` phục vụ những mục đích nào?
- Vì sao `.terraform.lock.hcl` nên được commit nhưng thư mục `.terraform/` thường bị bỏ qua?
- `terraform plan` mặc định khác gì với `terraform plan -out=tfplan` về tệp được tạo ra?
- `terraform.tfstate` khác `.terraform/terraform.tfstate` ở vai trò nào?
- Khi dùng remote backend, state chính được lưu ở đâu và vì sao có thể không thấy `terraform.tfstate` tại root module?
- Việc sửa hoặc xóa `generated.txt` thủ công có thể được phát hiện như thế nào ở lần plan tiếp theo?
- Sau `terraform destroy`, những file nào thường còn lại và state thể hiện điều gì?
