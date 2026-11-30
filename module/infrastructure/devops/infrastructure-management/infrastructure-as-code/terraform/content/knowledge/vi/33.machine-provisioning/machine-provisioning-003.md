# Kết xuất nội dung khởi tạo bằng templatefile có kiểm soát

## Vì sao nên tách nội dung khởi tạo khỏi HCL?

Khi tạo máy ảo hoặc node ứng dụng, Terraform thường phải truyền thêm dữ liệu khởi tạo như cloud-init, shell script, cấu hình dịch vụ hoặc PowerShell cho Windows. Nếu nhúng toàn bộ nội dung nhiều dòng vào thuộc tính `user_data` hoặc một biểu thức HCL dài, cấu hình sẽ khó đọc, khó review và khó tái sử dụng. Ký tự nội suy của Terraform cũng dễ xung đột với cú pháp shell, YAML hoặc file cấu hình đích.

Hàm `templatefile` cho phép giữ nội dung mẫu trong file riêng, truyền vào một object chứa các biến cần thiết rồi kết xuất thành chuỗi. Cách làm này tách phần điều khiển hạ tầng khỏi nội dung bootstrap của máy, giúp review thay đổi rõ hơn và kiểm tra đầu ra trước khi apply.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc khởi tạo máy cần có hợp đồng input rõ ràng, đường dẫn template ổn định, cách escape đúng ngôn ngữ đích và kiểm soát dữ liệu nhạy cảm. Một template có thể render thành cú pháp hợp lệ nhưng vẫn tạo lệnh nguy hiểm hoặc cấu hình sai nếu dữ liệu đầu vào không được xác thực và encode phù hợp.

## Cách hoạt động của templatefile

Cú pháp tổng quát:

```hcl
templatefile(path, vars)
```

- `path` là đường dẫn tới file template UTF-8 có sẵn trong filesystem tại thời điểm Terraform bắt đầu chạy.
- `vars` là object/map chứa các giá trị được truyền cho template. Mỗi key trở thành tên biến có thể tham chiếu trong nội dung template.
- Kết quả trả về là một chuỗi đã được render; Terraform có thể truyền chuỗi này vào `user_data`, `local_file` hoặc thuộc tính resource phù hợp.

Ví dụ:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    app_name    = var.app_name
    environment = var.environment
    listen_port = var.listen_port
  })
}
```

File `templates/startup.sh.tftpl` có thể dùng `${app_name}`, `${environment}` và `${listen_port}`. Những tên này chỉ tồn tại trong phạm vi template vì đã được truyền qua object `vars`; template không tự truy cập trực tiếp `var.*`, `local.*` hoặc biến bên ngoài object đó.

### Đường dẫn và thời điểm đọc template

Với template nằm cùng module, ưu tiên `${path.module}`:

```hcl
templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
  hostname = var.hostname
})
```

`path.module` trỏ tới thư mục của module chứa biểu thức. Điều này giúp module hoạt động khi được gọi từ root module hoặc tái sử dụng ở nhiều vị trí. Tránh phụ thuộc vào thư mục làm việc của runner bằng đường dẫn tương đối như `templates/cloud-init.yaml.tftpl` nếu pipeline có thể chạy Terraform từ thư mục khác.

`templatefile` đọc file đã tồn tại trước khi Terraform thực hiện graph apply. Hàm đọc file không tạo dependency edge tới resource tạo file đó. Vì vậy, không tạo template trong cùng lượt apply rồi kỳ vọng `templatefile` chờ resource hoàn tất để đọc. Nếu cần dữ liệu được tạo trong apply, hãy truyền trực tiếp thuộc tính resource qua expression hoặc thiết kế một bước riêng có dependency rõ ràng.

Terraform không bắt buộc phần mở rộng `.tftpl`, nhưng đây là quy ước phổ biến để phân biệt template với file cấu hình đầu ra. Giữ template gần module sử dụng nó, đưa vào version control và review cùng HCL; không lưu file chứa secret hoặc dữ liệu môi trường thật trong thư mục template.

```text
modules/
  compute/
    main.tf
    variables.tf
    outputs.tf
    templates/
      cloud-init.yaml.tftpl
      windows-bootstrap.ps1.tftpl
```

## Cú pháp nội suy và điều khiển

Template của Terraform hỗ trợ nội suy biểu thức và directive điều khiển.

### Nội suy giá trị

```text
hostname: ${hostname}
environment: ${environment}
```

`${...}` được Terraform đánh giá khi gọi `templatefile`. Giá trị được chuyển sang dạng chuỗi theo quy tắc Terraform; điều đó không tự bảo đảm chuỗi phù hợp với cú pháp YAML, JSON hay shell. Cần dùng hàm encode đúng với định dạng đích.

### Vòng lặp

```text
packages:
%{ for package in packages ~}
  - ${yamlencode(package)}
%{ endfor ~}
```

Directive `for` lặp qua danh sách `packages`. Dấu `~` điều khiển loại bỏ whitespace liền kề để tránh dòng trống ngoài ý muốn. Khi tạo YAML, dùng `yamlencode` cho từng giá trị giúp escape chuỗi theo cú pháp YAML thay vì chèn trực tiếp tên package có thể chứa ký tự đặc biệt.

### Điều kiện

```text
%{ if enable_monitoring ~}
  - [ systemctl, enable, --now, node-exporter ]
%{ else ~}
  - [ echo, "Monitoring agent is disabled" ]
%{ endif ~}
```

Điều kiện trong template nên dựa trên input boolean rõ ràng. Tránh dùng chuỗi `"yes"` hoặc `"no"` rồi dựa vào truthiness, vì người gọi có thể truyền giá trị không nhất quán.

### Escape cú pháp cần xuất nguyên văn

Trong template, `${` và `%{` có ý nghĩa đặc biệt với Terraform. Nếu cần tạo ra chính các ký tự này để shell hoặc công cụ khác xử lý sau khi bootstrap, dùng escape:

| Muốn xuất ra | Viết trong template |
|---|---|
| `${` | `$${` |
| `%{` | `%%{` |

Ví dụ file shell template:

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "Bootstrapping ${app_name}"
echo "Home directory is $${HOME}"
echo "Hostname at runtime is $$(hostname)"
```

Sau khi render, shell nhận `${HOME}` và `$(hostname)` để đánh giá khi script chạy. Nếu quên escape, Terraform sẽ cố đánh giá `${HOME}` ngay lúc plan và có thể báo thiếu biến.

## Thiết kế object vars có kiểu rõ ràng

Không nên truyền hàng chục biến rời rạc hoặc một object không có hợp đồng. Hãy xác định rõ các giá trị template cần dùng, validate đầu vào ở module và chỉ truyền dữ liệu thực sự cần thiết.

```hcl
variable "hostname" {
  description = "Tên host được cấu hình trong máy."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", var.hostname))
    error_message = "hostname phải dùng chữ thường, số và dấu gạch nối; độ dài tối đa 63 ký tự."
  }
}

variable "app_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,30}$", var.app_name))
    error_message = "app_name phải bắt đầu bằng chữ thường và chỉ chứa chữ thường, số hoặc dấu gạch nối."
  }
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "listen_port" {
  type = number

  validation {
    condition     = var.listen_port >= 1 && var.listen_port <= 65535
    error_message = "listen_port phải nằm trong khoảng 1 đến 65535."
  }
}

variable "packages" {
  description = "Danh sách package cần cài đặt."
  type        = list(string)
  default     = ["ca-certificates", "curl"]

  validation {
    condition     = alltrue([for package in var.packages : can(regex("^[a-z0-9.+-]+$", package))])
    error_message = "packages chỉ được chứa tên package theo dạng chữ thường, số, dấu chấm, cộng hoặc gạch nối."
  }
}

variable "enable_monitoring" {
  description = "Có cài và bật monitoring agent trong bootstrap hay không."
  type        = bool
  default     = true
}
```

Các validation trên kiểm tra format đầu vào, không chứng minh package tồn tại trong repository của hệ điều hành hoặc có thể cài đặt trong region hiện tại. Nếu cần kiểm tra sâu hơn, hãy xử lý ở integration test hoặc trong bước provisioning có diagnostic rõ ràng.

Khi gọi `templatefile`, tạo object chỉ chứa các giá trị cần thiết:

```hcl
locals {
  cloud_init = templatefile("${path.module}/templates/cloud-init.yaml.tftpl", {
    hostname     = var.hostname
    app_name     = var.app_name
    environment  = var.environment
    listen_port  = var.listen_port
    packages     = var.packages
    enable_monitoring = var.enable_monitoring
    service_name = "${var.app_name}.service"
    app_config = {
      app_name    = var.app_name
      environment = var.environment
      listen_port = var.listen_port
    }
  })
}
```

Object `app_config` gom dữ liệu cấu hình liên quan thành một cấu trúc; template có thể serialize nó thành JSON. Giữ object nhỏ giúp reviewer thấy rõ những gì được đưa vào máy và giảm nguy cơ truyền nhầm dữ liệu nhạy cảm.

## Ví dụ cloud-init YAML có kiểm soát

File `templates/cloud-init.yaml.tftpl`:

```yaml
#cloud-config
hostname: ${hostname}

packages:
%{ for package in packages ~}
  - ${yamlencode(package)}
%{ endfor ~}

write_files:
  - path: /etc/${app_name}/config.json
    owner: root:root
    permissions: '0640'
    content: |
      ${indent(6, jsonencode(app_config))}

runcmd:
  - [ systemctl, daemon-reload ]
  - [ systemctl, enable, --now, ${yamlencode(service_name)} ]
```

Ở đây:

- `yamlencode(package)` bảo vệ chuỗi package khi đưa vào YAML list.
- `jsonencode(app_config)` tạo JSON hợp lệ cho file cấu hình ứng dụng.
- `indent(6, ...)` giữ nội dung JSON nằm đúng cấp thụt lề của YAML block scalar.
- `runcmd` dùng dạng list argument thay vì ghép một chuỗi shell dài, giúp tránh một số lỗi quoting.

Tên `app_name` đã được validate theo quy tắc ký tự trước khi dùng trong đường dẫn. Nếu input có thể chứa dấu `/`, dấu cách hoặc ký tự điều khiển, cần validate chặt hơn hoặc dùng một giá trị path được module cố định.

Với cấu hình YAML/JSON phức tạp, cân nhắc dựng object trong HCL rồi dùng `yamlencode`/`jsonencode` cho toàn bộ tài liệu thay vì tự ghép nhiều đoạn YAML. `templatefile` phù hợp khi cần file mẫu có bố cục rõ ràng hoặc chứa nội dung bootstrap nhiều dòng; encoder phù hợp khi dữ liệu có cấu trúc và cần bảo đảm cú pháp.

## Gắn nội dung đã render vào máy ảo

Ví dụ với AWS provider và `aws_instance`:

```hcl
resource "aws_instance" "application" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  user_data                   = local.cloud_init
  user_data_replace_on_change = false

  tags = {
    Name        = var.hostname
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Với `aws_instance.user_data`, AWS provider nhận nội dung dạng chuỗi và xử lý encoding theo schema của resource. Không tự `base64encode` lần nữa nếu thuộc tính đang dùng mong đợi plaintext. Với một số resource khác, chẳng hạn launch template, thuộc tính `user_data` có thể yêu cầu dữ liệu đã base64 encode:

```hcl
resource "aws_launch_template" "application" {
  name_prefix   = "${var.app_name}-"
  image_id      = var.ami_id
  instance_type = var.instance_type
  user_data     = base64encode(local.cloud_init)
}
```

Luôn kiểm tra schema của resource và phiên bản provider đang pin. Không áp dụng quy tắc encoding của `aws_instance` cho `aws_launch_template` hoặc provider khác.

### Thay đổi user_data có thể ảnh hưởng vòng đời instance

Thay đổi `user_data` có thể dẫn đến hành vi khác nhau tùy resource/provider và thuộc tính lifecycle. Với AWS `aws_instance`, `user_data_replace_on_change` điều khiển việc thay đổi user data có yêu cầu replacement hay không theo hành vi provider. Khi để `false`, provider có thể cập nhật user data bằng thao tác stop/start theo API; khi đặt `true`, thay đổi có thể thay instance. Cần đọc plan và tài liệu provider version cụ thể trước khi apply.

Ngoài ra, cập nhật metadata user data trên cloud không bảo đảm cloud-init chạy lại toàn bộ bootstrap trên máy đã tồn tại. Cloud-init thường có cơ chế frequency riêng cho từng module; script cần idempotent và có cơ chế rerun có chủ đích nếu vận hành yêu cầu. Không giả định thay đổi template sẽ tự cài lại package hoặc khởi động lại dịch vụ trên mọi máy đang chạy.

## Template shell script và PowerShell

Với bootstrap script, tách template thành file riêng để kiểm tra syntax và review dễ hơn.

### Shell template

File `templates/startup.sh.tftpl`:

```bash
#!/usr/bin/env bash
set -euo pipefail

APP_NAME=${jsonencode(app_name)}
ENVIRONMENT=${jsonencode(environment)}
LISTEN_PORT=${listen_port}

install -d -m 0755 "/etc/$${APP_NAME}"
cat > "/etc/$${APP_NAME}/environment" <<EOF
ENVIRONMENT=$${ENVIRONMENT}
LISTEN_PORT=$${LISTEN_PORT}
EOF

%{ if enable_monitoring ~}
echo "Monitoring enabled for $${APP_NAME}"
%{ else ~}
echo "Monitoring disabled for $${APP_NAME}"
%{ endif ~}
```

Template dùng `jsonencode` để tạo literal chuỗi có quoting rõ ràng cho các giá trị đầu vào và escape `${...}` của shell thành `$${...}` để shell đánh giá lúc runtime. Tuy nhiên, `jsonencode` không phải bộ escape tổng quát cho mọi ngữ cảnh shell: không đưa chuỗi tùy ý vào cú pháp lệnh, URL hoặc file format mà không hiểu quy tắc của ngữ cảnh đó. Với dữ liệu tự do, ưu tiên ghi ra file bằng encoder phù hợp rồi đọc lại theo cách an toàn.

Ví dụ trên cũng minh họa directive `if`. Giá trị `enable_monitoring` phải được truyền trong object `vars` dưới dạng boolean; không được lấy từ biến ngầm không khai báo.

### PowerShell template

File `templates/windows-bootstrap.ps1.tftpl`:

```powershell
$AppName = ${jsonencode(app_name)}
$Environment = ${jsonencode(environment)}
$ListenPort = ${listen_port}

New-Item -Path "C:\ProgramData\$AppName" -ItemType Directory -Force | Out-Null
Set-Content -Path "C:\ProgramData\$AppName\environment.txt" -Value "ENVIRONMENT=$Environment"
Set-Content -Path "C:\ProgramData\$AppName\environment.txt" -Value "LISTEN_PORT=$ListenPort" -Append
```

PowerShell có cú pháp `$variable` riêng, còn Terraform bắt đầu nội suy ở `${...}` hoặc directive `%{...}`. Dùng `jsonencode` để tạo chuỗi literal trong ví dụ, nhưng vẫn cần kiểm tra đầu ra bằng PowerShell parser và tránh ghép dữ liệu không tin cậy vào biểu thức lệnh.

## Dùng yamlencode và jsonencode thay vì tự nối chuỗi

`templatefile` không tự hiểu nội dung đích là YAML, JSON hay shell. Nếu chèn một chuỗi chứa dấu nháy, dấu hai chấm hoặc xuống dòng trực tiếp vào file, đầu ra có thể sai cú pháp hoặc thay đổi ý nghĩa.

Ví dụ không nên tự ghép JSON:

```hcl
locals {
  # Dễ hỏng khi app_name chứa dấu nháy hoặc ký tự đặc biệt.
  config_json = "{\"app_name\": \"${var.app_name}\", \"port\": ${var.listen_port}}"
}
```

Nên dùng encoder:

```hcl
locals {
  config_json = jsonencode({
    app_name = var.app_name
    port     = var.listen_port
  })

  config_yaml = yamlencode({
    app_name = var.app_name
    port     = var.listen_port
  })
}
```

Encoder đảm nhiệm quoting và escaping theo format. Nếu file đích là YAML cloud-init có các trường đặc thù, có thể dựng toàn bộ object YAML trong HCL rồi dùng `yamlencode`, hoặc dùng template cho bố cục cố định và encode từng giá trị động.

Không dùng `yamlencode` để tạo shell command line hoặc `jsonencode` để tạo PowerShell expression nếu chưa xác định chính xác cách parser đích diễn giải chuỗi. Encoding phải phù hợp với định dạng mà consumer thực sự đọc.

## Quản lý secret trong nội dung bootstrap

User data và bootstrap template thường được lưu hoặc hiển thị qua nhiều lớp: Terraform plan/state, API của cloud, instance metadata, log khởi tạo, cloud-init output và hệ thống quản trị máy. Vì vậy, không nên nhúng password, access key, private key hoặc token dài hạn trực tiếp vào template.

Không an toàn:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    database_password = var.database_password
  })
}
```

Ngay cả khi biến được đánh dấu `sensitive`, giá trị vẫn có thể được lưu trong state hoặc xuất hiện ở nơi khác nếu được truyền vào resource. `sensitive = true` chủ yếu kiểm soát cách Terraform hiển thị giá trị; nó không mã hóa state và không ngăn provider gửi user data tới API.

Thiết kế tốt hơn là truyền danh tính hoặc tên secret, sau đó để máy lấy secret lúc runtime bằng identity có quyền tối thiểu:

```hcl
locals {
  startup_script = templatefile("${path.module}/templates/startup.sh.tftpl", {
    secret_id = var.database_secret_id
  })
}
```

Máy có thể dùng instance role/managed identity để đọc secret từ secret manager sau khi khởi tạo. ID secret không nên chứa thông tin bí mật; quyền truy cập phải giới hạn theo workload, môi trường và đường dẫn secret. Bootstrap log không được in secret ra stdout/stderr.

Nếu bắt buộc phải truyền dữ liệu nhạy cảm lúc tạo máy, cần đánh giá khả năng hiển thị qua cloud API, state, plan, metadata và log; dùng cơ chế bảo vệ của nền tảng và có kế hoạch rotation. Không coi việc đánh dấu biến `sensitive` là giải pháp bảo mật hoàn chỉnh.

## Kiểm tra template và nội dung render

Template nên được kiểm tra như một phần của module, trước khi triển khai máy thật.

### Kiểm tra cấu trúc và biểu thức

```bash
terraform fmt -check
terraform validate
```

`terraform validate` kiểm tra cấu hình và nhiều lỗi biểu thức/template có thể được phát hiện khi đánh giá. Tuy nhiên, không thay thế việc kiểm tra nội dung đầu ra theo schema cloud-init, YAML, JSON, shell hoặc PowerShell.

### Kiểm tra plan và rendered output

Có thể tạo output tạm trong môi trường test để kiểm tra các thuộc tính không nhạy cảm của chuỗi đã render:

```hcl
output "rendered_cloud_init" {
  value     = local.cloud_init
  sensitive = false
}
```

Không công bố output này trong root module production nếu nó chứa dữ liệu riêng tư hoặc cấu hình nội bộ. Trong test fixture, có thể assert các dòng cần thiết:

```hcl
run "renders_cloud_init" {
  command = plan

  assert {
    condition     = strcontains(output.rendered_cloud_init, "hostname: orders-api")
    error_message = "Cloud-init phải chứa hostname orders-api sau khi render template."
  }

  assert {
    condition     = strcontains(output.rendered_cloud_init, "listen_port")
    error_message = "Cloud-init phải ghi file cấu hình có thuộc tính listen_port."
  }
}
```

Test này minh họa việc kiểm tra nội dung render qua output của module. Trong dự án thật, nên kiểm tra cả trường hợp input tùy chọn bật/tắt, danh sách rỗng/nhiều phần tử, ký tự đặc biệt và các giá trị biên; tránh assert trên output chứa secret.

### Kiểm tra định dạng đích

Sau khi render trong môi trường test:

- Parse YAML bằng parser phù hợp để xác minh cấu trúc cloud-init.
- Parse JSON bằng `jq` hoặc thư viện JSON để xác nhận file cấu hình hợp lệ.
- Chạy shellcheck trên shell script đã render nếu pipeline có công cụ này.
- Dùng PowerShell parser để kiểm tra cú pháp script Windows.
- Kiểm tra newline, encoding và quyền file nếu template tạo file cấu hình trên máy.

Các bước này là kiểm thử nội dung đầu ra; chúng không thay thế plan review về vòng đời resource. Một template hợp lệ vẫn có thể làm `user_data` thay đổi và gây stop/start hoặc replacement tùy provider.

## Những lỗi thường gặp khi dùng templatefile

**Dùng sai đường dẫn.** Đường dẫn phụ thuộc working directory khiến local chạy được nhưng CI thất bại. Dùng `${path.module}` cho file thuộc module và kiểm tra file được đóng gói trong source module.

**Template không tồn tại trước khi Terraform chạy.** `templatefile` không chờ resource tạo file trong cùng apply. Đưa template vào repository hoặc truyền giá trị động qua expression/resource dependency phù hợp.

**Quên escape cú pháp shell.** `${HOME}` trong template bị Terraform coi là interpolation. Dùng `$${HOME}` để xuất literal `${HOME}` cho shell.

**Chèn chuỗi trực tiếp vào YAML/JSON.** Dấu nháy hoặc newline có thể làm hỏng cấu trúc. Dùng `yamlencode` hoặc `jsonencode` cho giá trị động.

**Ghép input không tin cậy vào shell command.** Một chuỗi có ký tự điều khiển có thể thay đổi ý nghĩa lệnh. Validate input, tránh shell interpolation tự do và ưu tiên truyền argument dạng list hoặc ghi file có encode.

**Truyền quá nhiều biến vào template.** Object `vars` lớn và không có contract làm template khó review. Chỉ truyền giá trị cần thiết và gom cấu hình liên quan thành object có kiểu.

**Nhúng secret vào user data.** User data có thể xuất hiện trong state, API hoặc log. Dùng secret manager và instance identity để lấy secret lúc runtime.

**Cho rằng user data thay đổi sẽ tự chạy lại bootstrap.** Cloud-init có frequency riêng và provider có hành vi update/replacement riêng. Thiết kế script idempotent, xác minh lifecycle và plan.

**Encode sai thuộc tính provider.** Một resource nhận plaintext, resource khác yêu cầu base64. Kiểm tra schema provider và chỉ encode đúng một lần.

**Chỉ kiểm tra HCL mà không kiểm tra output.** Template có thể render ra YAML/JSON/shell sai cú pháp. Kiểm tra nội dung sau render bằng parser hoặc test phù hợp.

## Checklist review template khởi tạo máy

| Hạng mục | Điều kiện đạt |
|---|---|
| File template | UTF-8, tồn tại trước plan, được version control và đặt trong module phù hợp |
| Path | Dùng `path.module` hoặc đường dẫn đã xác định rõ |
| Vars contract | Object chỉ chứa input cần thiết, type/validation rõ |
| Template syntax | Interpolation, `for`, `if` và whitespace trim được kiểm tra |
| Escaping | `${`/`%{` literal được escape bằng `$${`/`%%{` |
| Output encoding | Dùng YAML/JSON encoder đúng định dạng; không nối chuỗi tùy tiện |
| Shell safety | Input được validate; tránh command injection và quoting sai |
| Cloud-init | YAML parse được và script có thể chạy idempotent |
| Provider field | Xác minh plaintext/base64 và hành vi thay đổi user data |
| Lifecycle | Plan không có replacement/stop-start ngoài dự kiến |
| Secrets | Không nhúng secret vào user data hoặc log; runtime identity có quyền tối thiểu |
| Tests | Có test cho output render, input biên và tùy chọn bật/tắt |
| Operations | Có log bootstrap, health check và quy trình xử lý khi cloud-init thất bại |

## Kết luận

`templatefile` giúp tách nội dung bootstrap khỏi HCL và kết xuất file khởi tạo máy từ một object input có kiểm soát. Hãy lưu template UTF-8 trong module, dùng `path.module`, truyền đúng các biến cần thiết, validate input và escape cú pháp Terraform khi muốn shell hoặc công cụ khác xử lý ở runtime. Với YAML/JSON, ưu tiên `yamlencode`/`jsonencode`; với user data, kiểm tra encoding và lifecycle theo từng resource/provider. Không nhúng secret trực tiếp vào bootstrap; để máy lấy secret lúc runtime bằng identity có quyền tối thiểu. Cuối cùng, kiểm tra cả nội dung đã render lẫn plan resource để bảo đảm template đúng cú pháp, đúng dữ liệu và không tạo ra thay đổi vòng đời máy ngoài dự kiến.
