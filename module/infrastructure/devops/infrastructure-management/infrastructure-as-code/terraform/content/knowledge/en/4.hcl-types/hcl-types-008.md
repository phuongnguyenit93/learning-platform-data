# Viết chuỗi nhiều dòng, nội suy chuỗi và escape ký tự

Trong Terraform, HCL dùng chuỗi để mô tả tên, nhãn, đường dẫn, thông điệp và nội dung cấu hình cần truyền cho provider. Nhiều tình huống thực tế cần tạo chuỗi có nhiều dòng, chèn giá trị từ input variable hoặc local value, hoặc giữ nguyên cú pháp của một ngôn ngữ khác như Bash, JSON hay YAML. Nếu không hiểu cách HCL xử lý template và ký tự đặc biệt, cấu hình có thể tạo ra nội dung sai, thừa khoảng trắng hoặc vô tình diễn giải một biểu thức của shell thành biểu thức Terraform.

Bài học này tập trung vào ba kỹ năng: tạo chuỗi nhiều dòng bằng heredoc, nội suy biểu thức vào chuỗi và escape ký tự mở đầu template. Đây là những kỹ năng thường dùng khi viết user data, cloud-init, nội dung file cấu hình, lệnh khởi tạo máy và template được đọc từ file trong module Terraform.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt chuỗi dạng quoted string và heredoc trong HCL.
- Chọn `<<EOT` hoặc `<<-EOT` để tạo chuỗi nhiều dòng và kiểm soát thụt lề.
- Dùng `${...}` để nội suy giá trị và `%{...}` để viết điều kiện hoặc vòng lặp trong template.
- Dùng đúng escape sequence trong chuỗi có dấu nháy kép và phân biệt với heredoc.
- Giữ nguyên `${...}` hoặc `%{...}` khi nội dung được chuyển tiếp cho Bash hay một template engine khác.
- Dùng `templatefile`, `jsonencode`, `yamlencode` và các hàm chuỗi để tạo nội dung dễ bảo trì.
- Kiểm tra kết quả chuỗi trước khi đưa vào plan/apply.

## 2. Chuỗi trong HCL

### 2.1. Chuỗi dạng dấu nháy kép

Chuỗi thông thường trong HCL được đặt trong dấu nháy kép. Cách viết này phù hợp với giá trị ngắn, một dòng, chẳng hạn tên môi trường, tên tài nguyên hoặc mô tả:

```hcl
variable "environment" {
  type        = string
  description = "Tên môi trường triển khai"
}

locals {
  service_name = "orders-api"
  log_level    = "INFO"
}
```

Trong quoted string, HCL cho phép dùng escape sequence để biểu diễn dấu nháy kép, dấu gạch chéo ngược, tab hoặc xuống dòng. Chuỗi dạng quoted không dùng một dòng văn bản vật lý để tạo nội dung nhiều dòng; hãy dùng `\n` hoặc chuyển sang heredoc khi cần nội dung có nhiều dòng dễ đọc.

### 2.2. Heredoc cho chuỗi nhiều dòng

Heredoc cho phép viết nội dung trên nhiều dòng mà không phải ghép nhiều chuỗi bằng `\n`. Cú pháp bắt đầu bằng `<<` và một dấu kết thúc do người viết chọn. Dấu kết thúc phải xuất hiện riêng trên một dòng:

```hcl
locals {
  startup_script = <<EOT
#!/usr/bin/env bash
echo "Starting ${var.service_name}"
echo "Environment: ${var.environment}"
EOT
}
```

Phần nội dung giữa dòng mở đầu và dòng kết thúc được giữ thành một chuỗi nhiều dòng. Heredoc vẫn là template string: các biểu thức `${...}` và template directive `%{...}` bên trong vẫn được Terraform xử lý. Vì vậy, nếu nội dung là script hoặc file cấu hình có cú pháp trùng với ký hiệu template của HCL, cần escape các ký hiệu đó.

Chọn dấu kết thúc dễ nhận biết như `EOT`, `SCRIPT`, `CLOUD_CONFIG` hoặc một tên đặc thù để tránh trùng với một dòng nội dung. Dòng kết thúc không phải một phần nội dung của chuỗi.

### 2.3. Heredoc có xử lý thụt lề

Khi muốn căn lề nội dung theo cấu trúc HCL bên ngoài, dùng dạng `<<-MARKER`. Terraform sẽ loại bỏ phần thụt lề chung khỏi các dòng nội dung, giúp chuỗi kết quả không bị thêm khoảng trắng chỉ vì code được đặt trong một block:

```hcl
locals {
  cloud_init = <<-CLOUD
    #cloud-config
    packages:
      - nginx
      - jq
    runcmd:
      - systemctl enable nginx
      - systemctl start nginx
  CLOUD
}
```

Với heredoc dạng `<<-`, các dòng có thể được thụt vào trong file HCL và Terraform loại bỏ phần thụt lề chung. Các mức thụt lề tương đối bên trong nội dung vẫn thể hiện cấu trúc YAML. Với dạng `<<` thông thường, khoảng trắng đầu dòng được giữ nguyên.

Chọn dạng heredoc theo nội dung đích. YAML, cloud-init và file cấu hình có cấu trúc thường cần giữ thụt lề tương đối chính xác. Sau khi thay đổi indentation, hãy kiểm tra chuỗi kết quả vì một mức thụt lề sai có thể làm file đầu ra không còn hợp lệ.

## 3. Nội suy chuỗi bằng `${...}`

### 3.1. Chèn giá trị biến và biểu thức

Ký hiệu `${...}` đánh dấu một biểu thức Terraform cần được đánh giá rồi chuyển thành nội dung chuỗi. Ví dụ:

```hcl
variable "service_name" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  resource_name = "${var.service_name}-${var.environment}"
  description   = "Deploy ${var.service_name} into ${var.environment}"
}
```

Biểu thức trong `${...}` có thể tham chiếu input variable, local value, output của module hoặc kết quả hàm. Terraform đánh giá biểu thức khi tính cấu hình và tạo giá trị chuỗi tương ứng.

Với một biểu thức đơn giản, có thể gán trực tiếp mà không cần template interpolation:

```hcl
locals {
  service_name  = var.service_name
  resource_name = "${var.service_name}-${var.environment}"
}
```

Ở ví dụ trên, `service_name` chỉ cần nhận giá trị của biến, còn `resource_name` cần ghép nhiều thành phần nên dùng chuỗi template.

### 3.2. Ghép chuỗi và định dạng

Có thể nội suy nhiều biểu thức trong cùng một chuỗi. Khi cần định dạng có quy tắc rõ ràng, hàm `format` thường dễ đọc hơn:

```hcl
locals {
  display_name = format("%s-%s", var.service_name, var.environment)
  endpoint     = format("https://%s.%s.example.net", var.service_name, var.environment)
}
```

Các hàm chuỗi thường dùng khác gồm:

| Hàm | Công dụng | Ví dụ |
|---|---|---|
| `format` | Định dạng chuỗi theo placeholder | `format("%s-%02d", "node", 3)` tạo `node-03` |
| `join` | Ghép danh sách thành chuỗi với dấu phân cách | `join(",", var.subnet_ids)` |
| `formatlist` | Định dạng từng phần tử của một danh sách | `formatlist("%s.example.net", var.hosts)` |
| `replace` | Thay thế phần khớp trong chuỗi | `replace(var.name, "_", "-")` |
| `indent` | Thêm khoảng trắng đầu dòng cho các dòng sau dòng đầu tiên | `indent(4, local.config_text)` |
| `chomp` | Bỏ ký tự xuống dòng cuối chuỗi | `chomp(local.multiline_text)` |
| `trimspace` | Bỏ khoảng trắng ở hai đầu chuỗi | `trimspace(var.description)` |

Không cần chuyển mọi phép ghép thành một template dài. Dùng `join` cho danh sách, `format` cho chuỗi có định dạng lặp lại và `trimspace` hoặc `chomp` khi muốn xử lý khoảng trắng có chủ đích.

### 3.3. Nội suy giá trị phức hợp

Template interpolation hướng tới một chuỗi. Khi cần biểu diễn danh sách, map hoặc object trong một định dạng có cấu trúc, không nên ghép thủ công từng dấu ngoặc và dấu nháy. Hãy dùng `jsonencode` hoặc `yamlencode` để Terraform chuyển giá trị sang đúng cú pháp:

```hcl
locals {
  application_config = {
    name        = var.service_name
    environment = var.environment
    ports       = var.application_ports
    labels      = var.common_tags
  }

  application_json = jsonencode(local.application_config)
  application_yaml = yamlencode(local.application_config)
}
```

Cách này giúp xử lý đúng dấu nháy, ký tự xuống dòng, giá trị boolean, số và cấu trúc lồng nhau. Nó cũng giảm nguy cơ tạo JSON hoặc YAML sai khi một input chứa ký tự đặc biệt.

## 4. Escape ký tự trong quoted string

Trong chuỗi dạng dấu nháy kép, dấu gạch chéo ngược `\` mở đầu một escape sequence. Các escape sequence thường dùng gồm:

| Cách viết trong HCL | Ký tự trong kết quả | Ý nghĩa |
|---|---|---|
| `\n` | Xuống dòng | Bắt đầu dòng mới |
| `\r` | Carriage return | Ký tự điều khiển CR |
| `\t` | Tab | Thụt bằng ký tự tab |
| `\"` | `"` | Đưa dấu nháy kép vào trong chuỗi |
| `\\` | `\` | Đưa một dấu gạch chéo ngược vào kết quả |
| `\uNNNN` | Ký tự Unicode | Mã Unicode gồm bốn chữ số hex |
| `\UNNNNNNNN` | Ký tự Unicode | Mã Unicode gồm tám chữ số hex |

Ví dụ tạo một thông điệp nhiều dòng bằng quoted string:

```hcl
locals {
  summary = "Service: ${var.service_name}\nEnvironment: ${var.environment}\nStatus: ready"
}
```

Kết quả có ba dòng. Dùng escape sequence khi chuỗi ngắn và cần một vài ký tự điều khiển. Với một đoạn văn bản dài, script hoặc nội dung có cấu trúc, heredoc thường dễ đọc và ít lỗi hơn.

**Lưu ý:** heredoc không xử lý các escape sequence như quoted string. Trong heredoc, `\n` là hai ký tự dấu gạch chéo ngược và chữ `n`; muốn xuống dòng, hãy tạo một dòng mới thực sự. Heredoc vẫn xử lý nội suy `${...}` và template directive `%{...}`.

## 5. Escape ký hiệu nội suy và template directive

Đôi khi Terraform cần tạo ra nội dung có chứa chính ký hiệu `${` hoặc `%{` để một chương trình khác xử lý sau đó. Ví dụ thường gặp là script Bash sử dụng `${HOME}` hoặc `${PATH}`.

### 5.1. Giữ nguyên `${` bằng `$${`

Trong quoted string và heredoc, viết `$${` để Terraform xuất ra `${` nguyên văn, không bắt đầu một biểu thức Terraform:

```hcl
locals {
  shell_script = <<-SCRIPT
    #!/usr/bin/env bash
    echo "Deploying ${var.service_name}"
    echo "Home directory: $${HOME}"
    echo "Current path: $${PATH}"
    printf "Application: %s\n" "$${APP_NAME:-unknown}"
  SCRIPT
}
```

Trong kết quả, `${var.service_name}` được Terraform thay bằng giá trị biến. Các chuỗi `$${HOME}`, `$${PATH}` và `$${APP_NAME:-unknown}` trở thành `${HOME}`, `${PATH}` và `${APP_NAME:-unknown}` để Bash xử lý khi script chạy.

Không dùng `\${` để escape nội suy. Cơ chế escape template của HCL là `$${` cho ký hiệu `${` và `%%{` cho ký hiệu `%{`.

### 5.2. Giữ nguyên `%{` bằng `%%{`

`%{` mở đầu template directive của HCL, ví dụ `if`, `for`, `else`, `endif` hoặc `endfor`. Nếu đầu ra cần chứa chuỗi `%{` nguyên văn, viết `%%{` trong template:

```hcl
locals {
  literal_template_marker = "%%{ this is text for another template engine }"
}
```

Kết quả bắt đầu bằng `%{`. Cơ chế này hữu ích khi Terraform tạo file cấu hình cho một công cụ khác có cú pháp template riêng.

## 6. Template directive `%{...}`

Ngoài nội suy biểu thức, HCL template hỗ trợ directive để điều khiển phần nội dung được sinh ra. Directive thường dùng là `if` và `for`.

### 6.1. Điều kiện trong template

```hcl
locals {
  nginx_config = <<-NGINX
    server {
      listen 80;
      server_name ${var.hostname};
    %{ if var.enable_status_endpoint }
      location /status {
        return 200 "ok";
      }
    %{ endif }
    }
  NGINX
}
```

Khi `enable_status_endpoint` là `true`, phần `location /status` được đưa vào chuỗi. Khi là `false`, phần đó không xuất hiện. Điều kiện phải trả về boolean để kết quả dễ dự đoán.

### 6.2. Lặp qua danh sách

```hcl
variable "backend_addresses" {
  type = list(string)
}

locals {
  upstream_config = <<-NGINX
    upstream application {
    %{ for address in var.backend_addresses }
      server ${address};
    %{ endfor }
    }
  NGINX
}
```

Với mỗi phần tử của `backend_addresses`, Terraform sinh một dòng `server`. Directive `for` có thể duyệt danh sách, tuple hoặc map; khi duyệt map, có thể nhận cả key và value. Hãy dùng thứ tự ổn định nếu thứ tự đầu ra quan trọng, ví dụ sắp xếp key trước khi tạo danh sách.

### 6.3. Kiểm soát khoảng trắng trong template

Các directive có thể để lại dòng trống hoặc khoảng trắng do chính dòng chứa directive. Dấu `~` giúp loại bỏ khoảng trắng liền kề:

- `%{~` loại bỏ khoảng trắng ngay trước directive.
- `~}` loại bỏ khoảng trắng ngay sau directive.

Ví dụ:

```hcl
locals {
  hosts = <<-EOT
    %{ for host in var.hosts ~}
    server ${host.name} ${host.address};
    %{ endfor ~}
  EOT
}
```

Dấu `~}` ở cuối directive `for` loại bỏ phần whitespace theo sau directive, trong trường hợp này là dòng xuống dòng trước nội dung đầu tiên. Dùng strip marker thận trọng: nếu loại bỏ quá nhiều whitespace, các dòng có thể dính vào nhau hoặc làm hỏng định dạng đầu ra. Hãy xem nội dung thực tế sau khi render.

## 7. Dùng template từ file với `templatefile`

Khi template dài hoặc được nhiều cấu hình dùng chung, đặt nội dung trong một file riêng có thể dễ bảo trì hơn. Hàm `templatefile(path, vars)` đọc file UTF-8 và đánh giá cú pháp template HCL bên trong. Đuôi `.tftpl` là quy ước đặt tên phổ biến để phân biệt file template với file Terraform.

Cấu trúc ví dụ:

```text
terraform-project/
  main.tf
  variables.tf
  templates/
    cloud-init.tftpl
```

Trong `main.tf`:

```hcl
locals {
  rendered_cloud_init = templatefile("${path.module}/templates/cloud-init.tftpl", {
    hostname = var.hostname
    packages = var.packages
    region   = var.region
  })
}
```

Nội dung `templates/cloud-init.tftpl`:

```yaml
#cloud-config
hostname: ${hostname}
package_update: true
packages:
%{ for package in packages ~}
  - ${package}
%{ endfor ~}
write_files:
  - path: /etc/app/region
    content: ${region}
```

Trong file template, các tên `hostname`, `packages` và `region` là thuộc tính của object được truyền vào đối số thứ hai. Template không tự truy cập `var.hostname` hoặc `local.*` từ module bên ngoài; mọi dữ liệu cần dùng phải được truyền rõ ràng trong object `vars`.

`templatefile` đọc file có sẵn khi Terraform bắt đầu đánh giá cấu hình. Không thể dùng nó để đọc một file sẽ được tạo bởi resource trong cùng lần apply. Nếu nội dung cần được tạo từ các giá trị Terraform, hãy dùng hàm template trong cấu hình và truyền kết quả cho resource phù hợp.

Phân biệt `file()` và `templatefile()`:

| Hàm | Hành vi | Khi nên dùng |
|---|---|---|
| `file(path)` | Đọc nội dung file UTF-8 thành chuỗi, không đánh giá `${...}` hoặc `%{...}` như template | File văn bản tĩnh đã hoàn chỉnh |
| `templatefile(path, vars)` | Đọc file UTF-8 và render interpolation/directive với object biến được truyền vào | File mẫu cần chèn biến hoặc lặp/điều kiện |

## 8. Tạo JSON và YAML an toàn

Khi mục tiêu là tạo JSON hoặc YAML, ưu tiên encoder tích hợp của Terraform thay vì tự viết template chứa nhiều dấu nháy và escape.

```hcl
locals {
  app_settings = {
    service     = var.service_name
    environment = var.environment
    enabled     = true
    ports       = var.application_ports
    metadata = {
      managed_by = "terraform"
      team       = var.team_name
    }
  }

  app_settings_json = jsonencode(local.app_settings)
  app_settings_yaml = yamlencode(local.app_settings)
}
```

`jsonencode` chuyển object Terraform thành JSON hợp lệ; `yamlencode` chuyển thành YAML. Các encoder xử lý đúng dấu nháy, dấu gạch chéo ngược, ký tự xuống dòng, số, boolean, danh sách và object lồng nhau. Nếu cần thêm một trường điều kiện, hãy thay đổi object Terraform trước khi encode thay vì nối thêm một đoạn JSON bằng tay.

Ví dụ tạo nội dung cloud-init có thể dùng `yamlencode` cho phần dữ liệu:

```hcl
locals {
  cloud_config = yamlencode({
    hostname      = var.hostname
    package_update = true
    packages      = var.packages
  })
}
```

Đầu ra YAML có thể khác cách căn lề hoặc cách trình bày so với một file YAML được viết thủ công, nhưng vẫn biểu diễn cùng dữ liệu. Nếu một dịch vụ yêu cầu định dạng cụ thể, hãy kiểm tra nội dung cuối cùng và thử bằng parser phù hợp.

## 9. Lưu ý bảo mật và tính đúng đắn của nội dung sinh ra

Terraform chỉ đánh giá template HCL và chèn giá trị vào chuỗi. Nó không tự động escape dữ liệu theo ngữ cảnh của ngôn ngữ đích. Một giá trị hợp lệ trong HCL vẫn có thể làm hỏng JSON, YAML, shell script, SQL hoặc cấu hình web nếu được chèn trực tiếp mà không mã hóa đúng cách.

Áp dụng các nguyên tắc sau:

- Dùng `jsonencode` cho JSON và `yamlencode` cho YAML thay vì tự ghép dấu nháy, dấu phẩy và dấu ngoặc.
- Với script shell, phân biệt biến Terraform cần nội suy với biến shell cần giữ nguyên bằng `$${...}`.
- Không xem interpolation là cơ chế shell quoting hoặc kiểm tra dữ liệu đầu vào. Validate giá trị và dùng cách truyền tham số an toàn của công cụ đích.
- Không ghi token, mật khẩu hoặc khóa truy cập cố định vào heredoc hay file `.tftpl` được commit.
- Nếu template nhận giá trị nhạy cảm, quản lý nguồn bí mật phù hợp và nhớ rằng giá trị có thể xuất hiện trong state, plan hoặc nội dung user data của tài nguyên.
- Kiểm tra quyền đọc file template và quyền truy cập vào kết quả render theo mức độ nhạy cảm của dữ liệu.

Đánh dấu biến hoặc output là `sensitive` giúp che một số giá trị trong CLI, nhưng không xóa giá trị khỏi state. Việc mã hóa state, phân quyền backend và bảo vệ artifact plan vẫn cần được cấu hình riêng.

## 10. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dùng nhiều dòng trực tiếp trong quoted string | Quoted string không phải cú pháp heredoc | Dùng `\n` cho chuỗi ngắn hoặc chuyển sang heredoc |
| Bash `${HOME}` bị Terraform coi là biến | `${` là ký hiệu mở đầu interpolation | Viết `$${HOME}` để giữ nguyên cho Bash |
| Template của công cụ khác bị Terraform xử lý | Nội dung có `%{` trùng cú pháp directive HCL | Viết `%%{` khi cần `%{` nguyên văn |
| Heredoc xuất hiện `\n` thay vì xuống dòng | Heredoc không diễn giải escape sequence như quoted string | Đưa dòng mới thật vào nội dung heredoc |
| File YAML/JSON đầu ra không hợp lệ | Ghép chuỗi thủ công làm sai dấu nháy hoặc escape | Tạo object rồi dùng `yamlencode` hoặc `jsonencode` |
| Kết quả có dòng trống hoặc thụt lề sai | Heredoc hoặc template directive tạo whitespace ngoài dự kiến | Kiểm tra `<<-`, strip marker và chuỗi đã render |
| `templatefile` báo thiếu biến | Biến được dùng trong template chưa có trong object `vars` | Truyền đầy đủ thuộc tính cần thiết vào đối số thứ hai |
| `templatefile` không thấy file mới tạo | File template phải tồn tại khi Terraform đánh giá cấu hình | Đưa file vào source trước khi chạy Terraform |
| Template tạo script chạy sai | Giá trị được chèn không được escape theo cú pháp shell | Validate đầu vào và dùng cách quoting/truyền tham số phù hợp |

## 11. Kiểm tra chuỗi trước khi triển khai

### 11.1. Dùng `terraform fmt` và `terraform validate`

`terraform fmt` chuẩn hóa định dạng HCL, còn `terraform validate` kiểm tra cấu trúc cấu hình và một số lỗi biểu thức. Hai lệnh này nên có trong quy trình kiểm tra thường xuyên:

```bash
terraform fmt -recursive
terraform init -backend=false
terraform validate
```

`validate` không chứng minh nội dung cloud-init, shell script hoặc JSON sinh ra là hợp lệ với chương trình đích. Cần kiểm tra thêm chuỗi kết quả và dùng parser hoặc kiểm thử tương ứng.

### 11.2. Dùng `terraform console` để xem kết quả biểu thức

`terraform console` cho phép đánh giá biểu thức Terraform trong ngữ cảnh cấu hình hiện tại. Có thể kiểm tra heredoc, escape, `jsonencode`, `yamlencode` hoặc hàm chuỗi trước khi áp dụng hạ tầng:

```bash
terraform console
```

Ví dụ biểu thức có thể nhập tại console:

```hcl
"first line\nsecond line"
join(", ", ["web", "worker", "scheduler"])
jsonencode({ name = "orders-api", enabled = true })
```

Khi cần kiểm tra nội dung nhiều dòng, hãy quan sát đầy đủ kết quả và xác nhận các dòng, khoảng trắng và ký tự đặc biệt đúng như chương trình đích mong đợi. Thoát console bằng `exit` hoặc tổ hợp phím kết thúc phiên phù hợp với terminal.

### 11.3. Kiểm thử template theo dữ liệu đại diện

Với một template có nhiều nhánh, tạo các trường hợp kiểm thử cho:

- Chuỗi bình thường không chứa ký tự đặc biệt.
- Chuỗi có dấu nháy kép, dấu gạch chéo ngược, dấu `$` hoặc `%`.
- Danh sách rỗng, danh sách có một phần tử và danh sách có nhiều phần tử.
- Điều kiện bật và tắt.
- Giá trị tùy chọn vắng mặt hoặc rỗng theo hợp đồng input.
- Ký tự Unicode và nội dung nhiều dòng.

Kiểm tra cả nội dung sau render lẫn hành vi của công cụ nhận nội dung. Ví dụ, với JSON có thể parse kết quả bằng parser JSON; với YAML hoặc cloud-init, dùng công cụ xác thực phù hợp; với shell script, kiểm tra cú pháp và chạy thử trong môi trường sandbox. Không cần apply hạ tầng thật chỉ để xác nhận một biểu thức chuỗi.

## 12. Quy trình thực hành

Có thể luyện tập theo các bước sau:

1. Khai báo `service_name`, `environment`, `hostname` và một danh sách package bằng input variable.
2. Tạo một quoted string ngắn có nội suy và escape newline.
3. Tạo một heredoc cloud-init với nhiều dòng, thử cả `<<` và `<<-` để so sánh khoảng trắng.
4. Chèn một điều kiện `%{ if }` để bật hoặc bỏ một cấu hình tùy chọn.
5. Lặp qua danh sách backend bằng `%{ for }` và quan sát dòng trống trong kết quả.
6. Thêm một shell variable như `${HOME}` vào script và dùng `$${HOME}` để Terraform giữ nguyên.
7. Chuyển một template dài sang file `.tftpl`, render bằng `templatefile` và truyền biến qua object.
8. Tạo một object cấu hình và chuyển thành JSON/YAML bằng encoder tích hợp.
9. Kiểm tra kết quả bằng `terraform console`, parser của định dạng đích và môi trường sandbox.

## 13. Checklist trước khi dùng chuỗi template

- [ ] Đã chọn quoted string hay heredoc phù hợp với độ dài và định dạng nội dung.
- [ ] Đã xác định biểu thức nào cần Terraform nội suy và ký hiệu nào cần giữ nguyên cho chương trình khác.
- [ ] Đã dùng `$${` cho `${` nguyên văn và `%%{` cho `%{` nguyên văn.
- [ ] Đã phân biệt escape sequence của quoted string với nội dung heredoc.
- [ ] Đã kiểm tra thụt lề, dòng trống và newline ở cuối kết quả.
- [ ] Đã dùng `jsonencode` hoặc `yamlencode` cho dữ liệu có cấu trúc khi phù hợp.
- [ ] Với `templatefile`, mọi biến đều được truyền trong object `vars` và file tồn tại trước khi chạy.
- [ ] Giá trị đầu vào được validate và escape theo ngữ cảnh của ngôn ngữ đích.
- [ ] Nội dung có thể chứa bí mật được bảo vệ trong state, plan và môi trường đích.
- [ ] Đã kiểm tra kết quả render bằng công cụ phù hợp trước khi apply.

## 14. Câu hỏi tự đánh giá

1. Khi nào nên dùng heredoc thay cho quoted string?
2. Sự khác nhau giữa `<<EOT` và `<<-EOT` là gì?
3. Trong quoted string, `\n` tạo ra kết quả gì? Cùng ký hiệu đó trong heredoc có ý nghĩa gì?
4. `${var.name}` và `%{ if ... }` thực hiện hai loại xử lý nào?
5. Vì sao Bash `${HOME}` cần được viết thành `$${HOME}` trong một template Terraform?
6. Cách viết nào giúp Terraform xuất ra `%{` nguyên văn?
7. `templatefile` nhận các biến từ đâu và khác `file` như thế nào?
8. Vì sao nên dùng `jsonencode` thay vì tự ghép JSON bằng interpolation?

Người học sẵn sàng cho bài thực hành tiếp theo khi có thể tạo một chuỗi nhiều dòng đúng định dạng, giải thích được mọi điểm nội suy và escape, đồng thời chứng minh nội dung cuối cùng hợp lệ với chương trình sẽ sử dụng nó.
