# Phòng tránh lộ bí mật qua output, provisioner và nhật ký gỡ lỗi

## Mục tiêu

Một secret có thể được đánh dấu `sensitive` nhưng vẫn xuất hiện trong đầu ra JSON, file plan, lệnh provisioner, shell trace hoặc nhật ký gỡ lỗi của provider. Rủi ro thường xuất hiện khi nhóm cần debug một lần apply, in output để hỗ trợ ứng dụng hoặc chạy script cấu hình máy chủ. Chỉ cần một bước ghi giá trị ra log hoặc artifact, secret có thể được lưu lâu hơn thời hạn credential và được nhiều người truy cập hơn dự kiến.

Bài học này tập trung vào ba đường rò rỉ thường gặp trong Terraform: output, provisioner và debug log. Bạn sẽ học cách thiết kế output không chứa secret, xử lý dữ liệu khi xuất ở dạng raw/JSON, truyền dữ liệu cho provisioner mà giảm nguy cơ lộ trên command line, kiểm soát log và artifact trong CI/CD, cũng như xử lý sự cố khi secret đã xuất hiện ngoài phạm vi.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Bảo mật và bí mật`, trọng tâm là bảo vệ bí mật xuyên suốt các điểm xuất dữ liệu, chạy provisioner và thu thập nhật ký.

Sau khi hoàn thành, bạn có thể:

- Giải thích `sensitive` redacts output ở những trường hợp nào và giới hạn của nó.
- Nhận diện các lệnh `terraform output`, `terraform show` và state inspection có thể trả về dữ liệu nhạy cảm.
- Thiết kế output chỉ công bố metadata hoặc secret reference thay vì secret value.
- Tránh truyền secret trực tiếp trong provisioner command hoặc shell argument.
- Sử dụng `environment`, `quiet` và script wrapper đúng giới hạn.
- Nhận biết rủi ro của `TF_LOG`, `TF_LOG_PATH`, TRACE logging và shell tracing.
- Bảo vệ log, saved plan, JSON output và CI artifacts bằng quyền truy cập cùng retention phù hợp.
- Xử lý secret đã bị lộ bằng rotation, audit và làm sạch bản sao theo quy trình.

## Secret có thể rò rỉ qua những đường nào?

Trong một lần Terraform plan/apply, dữ liệu có thể đi qua nhiều nơi:

```text
Variable / provider / resource
          |
          +------> Terraform output
          |             |
          |             +--> CLI / JSON / CI log
          |
          +------> Provisioner
          |             |
          |             +--> command line / environment / script output
          |
          +------> Provider diagnostics
                        |
                        +--> TF_LOG / TF_LOG_PATH / CI artifact
```

| Đường rò rỉ | Ví dụ | Vì sao cần chú ý |
|---|---|---|
| Output | `terraform output -json` | Dạng JSON có thể chứa giá trị sensitive ở dạng rõ |
| Plan/state inspection | `terraform show -json`, `terraform state pull` | Dữ liệu raw phục vụ automation có thể chứa secret và metadata nhạy cảm |
| Provisioner | `local-exec` với token trong command | Secret có thể xuất hiện trong command echo, process arguments hoặc shell trace |
| Provisioner output | Script in biến môi trường hoặc response | Output của tiến trình có thể được Terraform và CI ghi lại |
| Debug log | `TF_LOG=TRACE` | Log có thể chứa request/response, cấu hình provider hoặc dữ liệu nhạy cảm |
| CI artifact | Plan, JSON, log, crash report | Bản sao tồn tại sau job và có thể được chia sẻ rộng |
| Shell tracing | `set -x`, PowerShell transcript | Lệnh đã mở rộng biến có thể được ghi vào log |

Hãy xem raw output, state, plan và debug log là dữ liệu nhạy cảm nếu chúng có thể chứa giá trị từ provider hoặc resource. Việc terminal hiển thị `(sensitive value)` không chứng minh các bản dữ liệu khác cũng đã được che.

## Bảo vệ output

### Đánh dấu output nhạy cảm

Nếu module thực sự cần công bố một giá trị bí mật, đánh dấu output là sensitive:

```hcl
output "bootstrap_password" {
  description = "Mật khẩu bootstrap được đánh dấu nhạy cảm."
  value       = var.bootstrap_password
  sensitive   = true
}
```

Terraform che output nhạy cảm trong các lệnh hiển thị thông thường. Ví dụ `terraform output` có thể hiển thị:

```text
bootstrap_password = <sensitive>
```

Redaction giúp giảm việc secret vô tình xuất hiện trong terminal hoặc log thông thường. Nó không loại giá trị khỏi state và không phải cơ chế mã hóa. Nếu output nhạy cảm được lưu trong root module state, người có quyền đọc raw state có thể lấy giá trị thật.

Đừng tạo output secret chỉ để thuận tiện cho người dùng cuối hoặc pipeline. Ưu tiên công bố secret reference, chẳng hạn ARN, resource ID hoặc tên secret manager; workload lấy secret trực tiếp khi chạy bằng identity riêng.

### Cẩn thận với terraform output -raw và -json

Các tùy chọn `-raw` và `-json` được thiết kế cho automation và có thể xuất giá trị sensitive ở dạng rõ. Ví dụ:

```shell
terraform output -raw bootstrap_password
terraform output -json
```

Không chạy các lệnh này trong pipeline log công khai, step summary, pull request comment hoặc terminal đang được ghi hình nếu output có thể chứa secret. Nếu automation thực sự cần raw value, truyền nó qua kênh bảo mật và không echo ra stdout.

Ví dụ shell có rủi ro:

```shell
# Tránh: giá trị được in ra log của job.
terraform output -raw bootstrap_password
```

Nếu script cần lấy một giá trị không nhạy cảm, chỉ truy xuất output cụ thể và xử lý theo nguyên tắc tối thiểu. Nếu cần secret, hãy xem xét việc để workload đọc trực tiếp từ secret manager thay vì đưa secret qua Terraform output.

### terraform show -json và state inspection

`terraform show -json` có thể xuất dữ liệu plan/state dưới dạng JSON cho policy engine hoặc công cụ tự động. Các giá trị sensitive có thể vẫn xuất hiện trong JSON; metadata sensitive giúp consumer nhận biết trường nhạy cảm nhưng không tự loại bỏ giá trị.

```shell
terraform show -json tfplan
```

Tương tự, `terraform state pull` lấy raw state hiện tại và các lệnh state inspection có thể hiển thị thuộc tính nhạy cảm. Hạn chế chạy chúng trong log, chia sẻ output hoặc lưu JSON vào artifact không được bảo vệ.

Nếu policy engine cần plan JSON:

- Chuyển JSON qua pipe hoặc file tạm có quyền đọc hạn chế.
- Không dùng `tee` để sao chép JSON vào log job.
- Bảo vệ file tạm và artifact bằng quyền truy cập, mã hóa và retention.
- Xóa file tạm theo chính sách sau khi policy evaluation hoàn tất.
- Kiểm tra policy/report không đưa giá trị nhạy cảm vào thông báo lỗi.

### Công bố metadata thay vì secret value

Thay vì output nội dung password, token hoặc private key, hãy công bố định danh của secret:

```hcl
output "database_secret_arn" {
  description = "ARN để workload tìm secret trong secret manager."
  value       = aws_secretsmanager_secret.database.arn
}
```

Ứng dụng sử dụng workload identity để gọi secret manager và đọc secret khi cần. Terraform chỉ quản lý secret resource, access policy và reference; nó không cần đọc nội dung bí mật để xuất ra output.

Không nhầm secret ARN/reference với secret value. Reference thường không đủ để truy cập nội dung nếu IAM policy được cấu hình đúng, nhưng vẫn là metadata nội bộ và không nhất thiết nên công bố công khai.

### Output từ child module và remote state

Child module cần đánh dấu output sensitive nếu output đó mang giá trị nhạy cảm. Root module cũng phải giữ tính sensitive khi truyền tiếp. Tuy nhiên, sensitivity chỉ điều khiển hiển thị; raw state vẫn có thể chứa dữ liệu.

Nếu module khác dùng `terraform_remote_state`, hãy tránh đưa secret value vào output để chia sẻ. Consumer có thể cần quyền đọc state object, và quyền đọc state có thể rộng hơn việc chỉ lấy một output. Dùng secret manager với policy riêng hoặc công bố reference không nhạy cảm thay cho secret.

## Provisioner là một bề mặt rò rỉ

Provisioner chạy lệnh hoặc script trong quá trình Terraform tạo, cập nhật hoặc hủy resource. Các loại thường gặp:

- `local-exec`: chạy lệnh trên máy đang chạy Terraform.
- `remote-exec`: chạy lệnh trên máy từ xa thông qua connection block.
- `file`: sao chép file từ máy chạy Terraform tới máy từ xa.

Provisioner có thể hữu ích cho một số bước bootstrap, nhưng Terraform khuyến nghị ưu tiên cơ chế native của nền tảng, image baking, cloud-init, configuration management hoặc hệ thống triển khai chuyên dụng khi có thể. Provisioner làm tăng phụ thuộc vào máy chạy, SSH/WinRM, thứ tự thao tác và xử lý lỗi; chúng cũng tạo thêm đường để secret đi qua command, environment và output.

### Tránh nội suy secret trực tiếp vào command

Ví dụ không an toàn:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "deploy-tool login --token '${var.api_token}'"
  }
}
```

Giá trị đã nội suy có thể xuất hiện trong command được thực thi, process arguments, shell trace hoặc log của công cụ. Ngay cả khi Terraform che một phần output, tiến trình con hoặc script vẫn có thể ghi secret ra nơi khác.

Không đưa password, token hoặc private key vào command string, URL, tham số dòng lệnh hay thông báo lỗi. Đặc biệt tránh bật `set -x` trong script có xử lý secret.

### Truyền dữ liệu qua environment khi bắt buộc dùng local-exec

Nếu một provisioner là lựa chọn bắt buộc, có thể truyền giá trị qua `environment` thay vì nội suy vào command:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "./scripts/configure-app.sh"

    environment = {
      API_TOKEN = var.api_token
      APP_NAME  = var.app_name
    }
  }
}
```

Script đọc `API_TOKEN` từ environment và không in giá trị ra stdout/stderr. Cách này giảm việc secret nằm trực tiếp trong command line, nhưng không loại bỏ mọi rủi ro: environment có thể được đọc bởi tiến trình có quyền phù hợp trên cùng máy, child process có thể log biến và Terraform/provider vẫn có thể lưu dữ liệu tùy ngữ cảnh.

Ví dụ script nên chỉ xác nhận biến đã có mà không in giá trị:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${API_TOKEN:?API_TOKEN is required}"
deploy-tool login --token-stdin <<EOF
${API_TOKEN}
EOF
unset API_TOKEN
```

Chỉ dùng giao diện `--token-stdin` nếu công cụ thực sự hỗ trợ. Không giả định mọi CLI đều có stdin secret input. Nếu công cụ chỉ nhận secret qua argument, hãy cân nhắc lại cách tích hợp và rủi ro process inspection trước khi dùng.

Script không nên bật shell tracing (`set -x`) khi có secret trong environment. Nếu script gọi tool con, kiểm tra tool có log request, command hoặc biến môi trường hay không. `unset` giảm thời gian tồn tại trong shell hiện tại nhưng không xóa các bản sao mà tiến trình khác đã ghi.

### Hiểu đúng quiet của local-exec

`local-exec` hỗ trợ `quiet = true` để Terraform không in command được thực thi trong output thông thường:

```hcl
resource "terraform_data" "configure_app" {
  provisioner "local-exec" {
    command = "./scripts/configure-app.sh"
    quiet   = true
  }
}
```

`quiet` không phải secret vault và không mã hóa command. Nó không ngăn script tự in secret, không chặn shell tracing, không bảo vệ process environment và không làm sạch debug log. Dùng `quiet` như một biện pháp giảm hiển thị bổ sung, không thay cho thiết kế truyền secret an toàn.

Provisioner output có thể được hiển thị trong quá trình apply. Giữ stdout/stderr tối giản; chỉ in trạng thái thành công/thất bại và mã lỗi đã làm sạch. Không in environment, command response hoặc nội dung file chứa secret.

### remote-exec và connection block

`remote-exec` thường cần thông tin kết nối như host, user, password hoặc private key. Ví dụ:

```hcl
resource "terraform_data" "remote_setup" {
  connection {
    type        = "ssh"
    host        = var.host_address
    user        = var.ssh_user
    private_key = var.ssh_private_key
  }

  provisioner "remote-exec" {
    inline = [
      "sudo install -d -m 0750 /opt/app",
      "sudo systemctl restart app"
    ]
  }
}
```

Đây là ví dụ cấu trúc, không phải khuyến nghị đưa private key vào HCL hoặc tfvars được commit. Nếu buộc phải dùng SSH, cấp key ngắn hạn từ cơ chế an toàn của CI/secret manager, giới hạn quyền trên runner và máy đích, tránh in connection details và thu hồi key sau thao tác.

Không truyền private key qua command line. Không đặt nội dung key vào `inline` command, file provisioner hoặc user data nếu các thành phần đó được lưu trong state, plan, API metadata hoặc log. Ưu tiên Session Manager, managed identity hoặc cơ chế kết nối không cần key dài hạn khi nền tảng hỗ trợ.

### File provisioner và user data không phải secret store

File provisioner sao chép nội dung file tới máy đích. Nếu file chứa secret, bản sao có thể còn trên runner, artifact, máy đích hoặc backup. Hãy giới hạn quyền file, truyền qua kênh bảo mật, xóa theo quy trình và tránh đưa secret vào repository.

Cloud-init hoặc user data thường phù hợp cho bootstrap, nhưng không mặc định an toàn để mang secret lâu dài. User data có thể được lưu trong state hoặc metadata dịch vụ, đọc được qua API bởi identity có quyền và xuất hiện trong log bootstrap. Nên dùng user data để cài workload identity hoặc secret retrieval agent, sau đó để ứng dụng lấy secret runtime từ secret manager.

## Hạn chế provisioner và chọn phương án thay thế

Ưu tiên theo thứ tự phù hợp với nền tảng:

| Nhu cầu | Phương án nên xem xét | Lợi ích bảo mật/vận hành |
|---|---|---|
| Bootstrap máy ảo | Image baking, cloud-init với dữ liệu không bí mật | Giảm lệnh chạy từ runner và tránh đưa secret vào user data |
| Cấp secret cho ứng dụng | Workload identity + secret manager | Ứng dụng lấy secret runtime; Terraform chỉ quản lý policy/reference |
| Cài đặt và cấu hình hệ điều hành | Configuration management hoặc image pipeline | Có lifecycle và logging chuyên dụng hơn |
| Chạy lệnh trên cloud VM | SSM/managed session hoặc công cụ quản trị có audit | Giảm phụ thuộc SSH key dài hạn |
| Triển khai ứng dụng | CI/CD hoặc deployment controller | Tách vòng đời ứng dụng khỏi provisioning hạ tầng |
| Tạo dữ liệu cấu hình | Resource/provider native hoặc template không chứa secret | Dễ review và ít phụ thuộc shell |

Provisioner không nên là nơi lưu hoặc chuyển secret lâu dài. Nếu cần dùng, giới hạn tác vụ, quyền và thời gian; không để script tự tạo log chứa bí mật.

## Bảo vệ debug log của Terraform

Terraform có hệ thống logging điều khiển qua biến môi trường. Khi bật debug, log có thể ghi thông tin nội bộ của Terraform core và provider, bao gồm dữ liệu request/response hoặc giá trị cấu hình có liên quan tới secret.

Các biến thường gặp:

| Biến | Vai trò |
|---|---|
| `TF_LOG` | Bật logging và chọn mức độ như `ERROR`, `WARN`, `INFO`, `DEBUG`, `TRACE` hoặc `JSON` theo hỗ trợ của phiên bản |
| `TF_LOG_CORE` | Điều khiển mức log của Terraform core |
| `TF_LOG_PROVIDER` | Điều khiển mức log của provider |
| `TF_LOG_PATH` | Ghi log vào file được chỉ định khi logging được bật |

Mức `TRACE` rất chi tiết và không nên bật trong pipeline thông thường hoặc trên môi trường production nếu chưa có lý do và biện pháp bảo vệ. Log JSON vẫn có thể chứa dữ liệu nhạy cảm; định dạng máy đọc được không làm dữ liệu an toàn hơn.

Ví dụ bật debug có kiểm soát trong một phiên làm việc cô lập:

```bash
export TF_LOG=DEBUG
export TF_LOG_PATH="./terraform-debug.log"
terraform plan
unset TF_LOG TF_LOG_PATH
```

Đây chỉ là ví dụ thao tác. Trước khi bật log, xác định thư mục file có quyền đọc hạn chế, retention ngắn và không được đồng bộ vào thư mục chia sẻ. Sau khi thu thập xong, tắt logging và xử lý file theo chính sách. Không gửi log thô lên issue công khai hoặc chat không được phân loại.

### Dùng mức log thấp nhất đủ để chẩn đoán

- Bắt đầu từ thông báo lỗi thông thường và provider diagnostics.
- Chỉ tăng lên `INFO`/`DEBUG` khi cần thêm thông tin.
- Chỉ dùng `TRACE` cho tình huống đã xác định, trong thời gian ngắn và phạm vi cô lập.
- Nếu chỉ lỗi thuộc một provider, xem xét `TF_LOG_PROVIDER` thay vì bật trace cho toàn bộ Terraform core.
- Không giữ `TF_LOG` hoặc `TF_LOG_PATH` trong cấu hình runner mặc định.
- Gỡ biến môi trường sau khi debug và xác minh job kế tiếp không kế thừa cấu hình đó.

Không giả định Terraform sẽ redacts mọi giá trị trong provider debug log. Provider có thể tự ghi request, response, header hoặc payload. Hãy xử lý log debug như dữ liệu nhạy cảm ngay cả khi bạn không nhìn thấy secret trong terminal.

### Bảo vệ TF_LOG_PATH

Nếu dùng `TF_LOG_PATH`, file có thể tồn tại sau khi lệnh Terraform kết thúc. Cần:

1. Ghi vào thư mục tạm có quyền truy cập hạn chế.
2. Không đặt đường dẫn vào workspace được public làm artifact mặc định.
3. Không dùng tên file chứa secret hoặc thông tin cá nhân.
4. Đặt retention ngắn và xóa an toàn theo policy runner.
5. Nếu cần chia sẻ, tạo bản đã rà soát và redacted thủ công; giữ bản gốc ở nơi hạn chế quyền.

Xóa file khỏi workspace không bảo đảm nó đã bị xóa khỏi cache, snapshot, backup hoặc artifact upload trước đó. Cần kiểm tra toàn bộ nơi pipeline lưu trữ.

## Shell tracing và output của công cụ con

Secret có thể bị lộ ngoài Terraform. Ví dụ shell script dùng `set -x` sẽ in lệnh sau khi biến được mở rộng:

```bash
set -x
deploy-tool --token "$API_TOKEN"
```

Không bật tracing trong đoạn xử lý secret. Nếu cần trace phần khác, tắt tracing quanh đoạn nhạy cảm và bảo đảm không có trap/error handler in environment:

```bash
set +x
deploy-tool --token-stdin < "$TOKEN_FILE"
```

Ví dụ này chỉ phù hợp nếu tool hỗ trợ stdin và file được bảo vệ. Hạn chế tạo file secret; nếu phải tạo, dùng quyền truy cập tối thiểu, thư mục tạm riêng, không upload artifact và xóa sau khi sử dụng.

PowerShell transcript, verbose mode, command history và CI shell tracing cũng có thể ghi lệnh hoặc dữ liệu mở rộng. Tắt transcript/verbose trong phần nhạy cảm theo policy của runner, không echo biến và kiểm tra error output trước khi gửi đi.

## Kiểm soát log và artifact trong CI/CD

Một pipeline có thể tạo ra nhiều bản sao dữ liệu:

- Log của Terraform command và provisioner.
- File `tfplan` và JSON được tạo từ `terraform show -json`.
- Debug log theo `TF_LOG_PATH`.
- Test output, crash report và shell transcript.
- Cache, workspace snapshot và artifact upload.
- Summary/comment tự động đăng lên pull request.

Áp dụng các biện pháp:

| Biện pháp | Cách áp dụng |
|---|---|
| Least privilege | Chỉ job cần thiết mới đọc secret/state; tách plan và apply identity |
| Secret masking | Đăng ký secret với hệ thống CI masking, nhưng không dựa vào masking như lớp duy nhất |
| Output minimization | Không echo raw output; chỉ ghi status, resource address và mã lỗi đã làm sạch |
| Artifact access | Hạn chế ai được download plan/log/JSON và yêu cầu xác thực |
| Retention | Đặt thời hạn lưu phù hợp, ngắn nhất có thể theo yêu cầu audit |
| Encryption | Mã hóa artifact và storage; bảo vệ key riêng |
| Redaction review | Kiểm tra report/comment trước khi đăng ra nơi rộng hơn |
| Runner isolation | Dùng runner cô lập cho job xử lý secret, dọn workspace sau job |
| Audit | Ghi ai chạy job, ai tải artifact, ai phê duyệt và identity nào apply |

CI masking chỉ nhận diện các giá trị đã đăng ký và có thể bỏ sót secret sau khi encode, nối chuỗi, cắt bớt hoặc biến đổi. Cách tốt nhất là không đưa secret vào output ngay từ đầu.

### Ví dụ pipeline không in secret output

Không nên:

```yaml
- name: Print Terraform outputs
  run: terraform output -json
```

Nên chỉ công bố output không nhạy cảm cần cho bước tiếp theo, hoặc dùng một bước có quyền hạn chế để đọc secret từ secret manager khi workload cần. Nếu cần chuyển metadata, ghi đúng trường cụ thể và kiểm tra nó không phải secret value.

## Thiết kế thông báo lỗi an toàn

Thông báo lỗi cần đủ thông tin để sửa vấn đề nhưng không chứa secret. Trong HCL, dùng `error_message` mô tả điều kiện và giá trị mong đợi, không nội suy token/password:

```hcl
variable "api_token" {
  type      = string
  sensitive = true

  validation {
    condition     = length(var.api_token) > 0
    error_message = "api_token phải được cấp qua secret manager hoặc CI secret store."
  }
}
```

Không viết:

```hcl
# Không nên: thông báo lỗi có thể làm lộ giá trị.
error_message = "Token không hợp lệ: ${var.api_token}"
```

Script/provisioner nên trả mã lỗi và mã correlation/ticket thay vì in payload hoặc credential. Nếu cần debug request, lưu bản gốc ở nơi hạn chế quyền và tạo bản đã làm sạch để chia sẻ.

## Xử lý khi secret đã xuất hiện trong output hoặc log

Nếu phát hiện password/token/private key trong output, provisioner log, debug log hoặc CI artifact:

1. **Giới hạn truy cập:** ngừng chia sẻ log/artifact và thu hẹp quyền đọc ngay.
2. **Xác định phạm vi:** tìm loại secret, hệ thống đích, quyền của credential và tất cả nơi đã ghi bản sao.
3. **Rotate/revoke:** thu hồi hoặc thay credential tại hệ thống đích; xóa log không thay thế thao tác này.
4. **Kiểm tra audit:** xem credential có bị sử dụng ngoài dự kiến hay không.
5. **Xử lý bản sao:** kiểm tra CI logs, artifact, cache, runner disk, Git history, backup và debug path theo policy.
6. **Cập nhật luồng cấp secret:** chuyển sang workload identity, secret manager, ephemeral value hoặc write-only argument nếu phù hợp.
7. **Xác minh:** chạy lại quy trình với log tối thiểu và xác nhận secret mới không xuất hiện trong output.
8. **Ghi incident:** lưu owner, thời điểm, phạm vi, rotation và biện pháp phòng ngừa; không đưa secret thật vào báo cáo.

Nếu credential có thể đã bị truy cập bởi người không được phép, xử lý như một sự cố bảo mật theo quy trình của tổ chức. Không chờ hoàn tất việc xóa artifact mới rotate credential.

## Checklist review output, provisioner và debug log

- [ ] Output chỉ công bố metadata hoặc secret reference khi có thể.
- [ ] Output mang secret được đánh dấu `sensitive` nhưng vẫn được coi là dữ liệu nằm trong state.
- [ ] Không dùng `terraform output -raw` hoặc `-json` trong log công khai khi output có thể chứa secret.
- [ ] `terraform show -json`, state pull và state inspection được xử lý như dữ liệu nhạy cảm.
- [ ] Không nội suy secret trực tiếp vào provisioner command, URL hoặc argument.
- [ ] Nếu cần local-exec, dùng environment hoặc cơ chế stdin được tool hỗ trợ; script không echo secret.
- [ ] `quiet = true` chỉ được xem là giảm hiển thị command, không phải bảo vệ toàn diện.
- [ ] remote-exec connection dùng credential ngắn hạn và không ghi key/password vào source.
- [ ] User data, file provisioner và script artifact không chứa secret lâu dài.
- [ ] Không bật `set -x`, PowerShell transcript hoặc verbose tracing trong đoạn nhạy cảm.
- [ ] `TF_LOG`/`TF_LOG_PROVIDER` chỉ bật khi cần và ở mức thấp nhất đủ dùng.
- [ ] `TF_LOG_PATH` trỏ tới file có quyền hạn chế và retention ngắn.
- [ ] CI artifact, plan, JSON và log có encryption, access control và retention.
- [ ] CI masking chỉ là lớp bổ sung; output được giảm thiểu ngay từ nguồn.
- [ ] Có quy trình rotate/revoke và kiểm tra mọi bản sao khi secret bị lộ.

## Bài tự kiểm tra

1. Vì sao output có `sensitive = true` vẫn có thể bị lộ qua `terraform output -json`?
2. `terraform show -json` và `terraform state pull` cần được bảo vệ như thế nào?
3. Vì sao nội suy token trực tiếp vào `local-exec.command` có rủi ro hơn truyền qua environment?
4. `quiet = true` của local-exec có ngăn script in secret ra stdout không?
5. Vì sao user data hoặc file provisioner không nên được dùng như secret store?
6. `TF_LOG=TRACE` và `TF_LOG_PATH` tạo ra những rủi ro nào trong CI?
7. Vì sao CI masking không thể thay thế output minimization?
8. Khi secret xuất hiện trong log, những bước nào cần làm ngoài việc xóa file log?

Bạn hoàn thành bài khi có thể rà soát một pipeline Terraform, chỉ ra nơi output/provisioner/debug logging có thể làm lộ secret, thiết kế lại luồng truyền dữ liệu và chứng minh log/artifact chỉ chứa thông tin cần thiết.

Trong module Terraform, output, provisioner và debug log là những điểm cần kiểm soát chặt vì chúng có thể tạo bản sao secret ngoài state/backend. Hãy ưu tiên công bố reference thay vì secret value, tránh truyền bí mật trên command line, giới hạn provisioner và chỉ bật debug trong phạm vi cô lập. Bảo vệ mọi JSON, plan, log và artifact như dữ liệu nhạy cảm; nếu đã lộ, rotate credential và kiểm tra toàn bộ bản sao.

## Tài liệu tham khảo

- [Terraform: Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
- [Terraform: Output command](https://developer.hashicorp.com/terraform/cli/commands/output)
- [Terraform: Provisioners](https://developer.hashicorp.com/terraform/language/resources/provisioners/syntax)
- [Terraform: Debugging](https://developer.hashicorp.com/terraform/internals/debugging)
