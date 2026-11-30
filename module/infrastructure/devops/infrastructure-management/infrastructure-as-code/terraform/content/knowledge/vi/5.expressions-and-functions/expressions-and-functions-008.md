# Đọc tệp và kết xuất mẫu bằng file cùng templatefile

Terraform có thể sử dụng nội dung tệp đã tồn tại trong thư mục cấu hình để tạo giá trị cho resource, output hoặc các biểu thức khác. Hàm `file()` đọc nguyên văn một tệp văn bản UTF-8; hàm `templatefile()` đọc một tệp mẫu, thay các biến được truyền vào và trả về chuỗi đã kết xuất. Hai hàm này giúp tách dữ liệu tĩnh và nội dung mẫu khỏi mã HCL, từ đó cấu hình dễ đọc, tái sử dụng và bảo trì hơn.

Trong quy trình Infrastructure as Code, các tệp được đọc thường là cấu hình ứng dụng, script khởi tạo, cloud-init, chính sách hoặc mẫu cấu hình dịch vụ. Cần hiểu rõ cách Terraform tìm đường dẫn, cách template nhận dữ liệu, cách xử lý ký tự đặc biệt và giới hạn thời điểm đọc tệp để tránh tạo phụ thuộc không được Terraform quản lý.

## 1. Hàm `file()` dùng để làm gì?

`file(path)` đọc nội dung của tệp tại đường dẫn `path` và trả về một chuỗi. Hàm này phù hợp với tệp văn bản đã tồn tại trước khi Terraform bắt đầu chạy, chẳng hạn banner, script, cấu hình mẫu hoặc nội dung chính sách.

Ví dụ, dự án có cấu trúc:

```text
terraform-project/
├── main.tf
└── assets/
    └── application.conf
```

Nội dung `assets/application.conf`:

```text
server_name = app.internal
log_level = info
```

Có thể đọc tệp trong HCL:

```hcl
locals {
  application_config = file("${path.module}/assets/application.conf")
}

output "application_config" {
  description = "Nội dung cấu hình ứng dụng đã đọc"
  value       = local.application_config
}
```

`local.application_config` chứa toàn bộ nội dung văn bản của tệp, bao gồm các dòng mới. Hàm không phân tích nội dung thành object HCL, JSON hoặc YAML; nó chỉ trả về chuỗi. Nếu cần chuyển đổi chuỗi JSON hoặc YAML thành cấu trúc dữ liệu, cần dùng các hàm giải mã tương ứng như `jsondecode()` hoặc `yamldecode()`.

`file()` yêu cầu nội dung là UTF-8 hợp lệ. Với dữ liệu nhị phân, dùng `filebase64()` để đọc nội dung và biểu diễn dưới dạng Base64 thay vì cố đọc bằng `file()`.

## 2. Xác định đường dẫn bằng `path.module` và `path.root`

Đường dẫn tương đối trong Terraform cần được xây dựng có chủ đích để cấu hình hoạt động ổn định khi chạy từ nhiều thư mục hoặc khi module được gọi lại ở dự án khác.

| Biểu thức | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| `path.module` | Đường dẫn thư mục của module hiện tại | Đọc tệp được đóng gói cùng module |
| `path.root` | Đường dẫn thư mục của root module | Đọc tệp thuộc cấu hình gốc của dự án |
| `path.cwd` | Thư mục làm việc hiện tại của tiến trình Terraform | Chỉ dùng khi thực sự cần phụ thuộc vào thư mục chạy lệnh |

Với một module có thư mục `templates/` hoặc `assets/` riêng, nên dùng `path.module`:

```hcl
locals {
  policy_document = file("${path.module}/policies/read-only.json")
}
```

Nếu module nằm trong `modules/network/`, biểu thức trên vẫn trỏ tới thư mục `modules/network/` của module đó, bất kể root module gọi nó từ đâu. Đây là cách đóng gói tệp đi kèm module để người dùng có thể tái sử dụng module mà không phải sửa đường dẫn.

`path.root` hữu ích khi tệp thuộc riêng dự án gốc, ví dụ:

```hcl
locals {
  environment_banner = file("${path.root}/environment/${var.environment}/banner.txt")
}
```

Không nên mặc định dùng `path.cwd` cho tệp đi kèm module vì thư mục làm việc có thể khác nhau giữa máy cá nhân, pipeline và cách gọi Terraform. Đường dẫn nên phản ánh vị trí thực của tài nguyên cấu hình mà nó thuộc về.

## 3. Hàm `templatefile()` và dữ liệu đầu vào

`templatefile(path, vars)` đọc một tệp mẫu UTF-8, kết xuất các biểu thức template bằng dữ liệu trong đối tượng `vars` và trả về chuỗi. Đối số thứ nhất là đường dẫn tệp mẫu; đối số thứ hai là một object chứa các giá trị mà template được phép sử dụng.

Ví dụ:

```hcl
variable "application_name" {
  type        = string
  description = "Tên ứng dụng"
}

variable "listen_port" {
  type        = number
  description = "Cổng ứng dụng lắng nghe"
  default     = 8080
}

locals {
  application_config = templatefile("${path.module}/templates/application.conf.tftpl", {
    app_name = var.application_name
    port     = var.listen_port
  })
}
```

Tệp `templates/application.conf.tftpl`:

```text
application = ${app_name}
listen_port = ${port}
```

Nếu `application_name` là `catalog-api` và `listen_port` là `8080`, kết quả sẽ là:

```text
application = catalog-api
listen_port = 8080
```

Trong template, `app_name` và `port` là các tên thuộc tính được truyền vào object `vars`. Template không tự động nhận mọi biến trong module. Nếu template cần một giá trị, hãy truyền giá trị đó rõ ràng trong lời gọi `templatefile()`; cách này giúp nhìn thấy giao diện dữ liệu giữa HCL và tệp mẫu.

Tên phần mở rộng `.tftpl` là quy ước phổ biến để nhận diện tệp template Terraform. Terraform không bắt buộc phần mở rộng này, nhưng dùng quy ước nhất quán giúp editor, reviewer và pipeline dễ nhận biết tệp nào được kết xuất.

## 4. Cú pháp nội suy và chỉ thị trong template

Template của Terraform sử dụng cú pháp string template. Có hai nhóm cấu trúc chính:

- Nội suy `${...}` đánh giá một biểu thức và chèn kết quả vào chuỗi.
- Chỉ thị `%{...}` điều khiển cách tạo nội dung, ví dụ điều kiện `if`, vòng lặp `for` và nhánh `else`.

Ví dụ template có điều kiện:

```text
application = ${app_name}

%{ if enable_metrics }
metrics = enabled
%{ else }
metrics = disabled
%{ endif }
```

Nếu `enable_metrics` là `true`, kết quả chứa `metrics = enabled`; nếu là `false`, kết quả chứa `metrics = disabled`.

Ví dụ vòng lặp:

```text
packages:
%{ for package in packages }
  - ${package}
%{ endfor }
```

Với `packages = ["nginx", "curl"]`, template tạo danh sách hai dòng tương ứng. Có thể dùng tên biến vòng lặp tùy ý; tên đó chỉ tồn tại trong phạm vi vòng lặp.

Các chỉ thị có thể lồng nhau để kết xuất cấu hình phức tạp, nhưng nên giữ template đơn giản và dễ đọc. Nếu có nhiều logic lựa chọn hoặc tính toán dữ liệu, hãy xử lý phần lớn logic trong HCL rồi truyền kết quả đã chuẩn bị vào template.

## 5. Kết xuất YAML hoặc JSON an toàn

Khi template tạo YAML hoặc JSON, cần chú ý dấu nháy, ký tự xuống dòng và ký tự đặc biệt. Ghép chuỗi thủ công có thể làm tài liệu đầu ra sai cú pháp nếu dữ liệu đầu vào chứa dấu nháy hoặc dấu xuống dòng.

Đối với giá trị scalar cần được biểu diễn như chuỗi, có thể dùng `jsonencode()` để tạo cách escape chuỗi an toàn. Chuỗi JSON được trích dẫn hợp lệ cũng là scalar hợp lệ trong YAML:

```text
application:
  name: ${jsonencode(app_name)}
  port: ${port}
```

Nếu `app_name` chứa dấu nháy hoặc ký tự đặc biệt, `jsonencode()` xử lý việc escape thay vì chèn chuỗi thô. Với cấu trúc JSON hoàn chỉnh, thường nên tạo object HCL rồi gọi `jsonencode()` trực tiếp thay vì viết toàn bộ dấu ngoặc và dấu phẩy trong template:

```hcl
locals {
  application_json = jsonencode({
    name = var.application_name
    port = var.listen_port
    tags = var.tags
  })
}
```

Tương tự, `yamlencode()` có thể chuyển object hoặc collection HCL thành YAML:

```hcl
locals {
  application_yaml = yamlencode({
    application = var.application_name
    port        = var.listen_port
    packages    = var.packages
  })
}
```

Nếu không cần bố cục văn bản tùy biến, `jsonencode()` hoặc `yamlencode()` thường dễ kiểm tra và ít lỗi escaping hơn. `templatefile()` phù hợp khi cần một mẫu có cấu trúc, chú thích, định dạng hoặc các đoạn văn bản được kiểm soát thủ công.

## 6. Ví dụ hoàn chỉnh: tạo cloud-config từ template

Giả sử module triển khai một máy chủ cần nhận cấu hình cloud-init. Thư mục module:

```text
modules/application-server/
├── main.tf
├── variables.tf
└── templates/
    └── cloud-config.yaml.tftpl
```

File `variables.tf`:

```hcl
variable "application_name" {
  type        = string
  description = "Tên ứng dụng được cấu hình trên máy chủ"
}

variable "listen_port" {
  type        = number
  description = "Cổng lắng nghe của ứng dụng"
  default     = 8080
}

variable "packages" {
  type        = list(string)
  description = "Danh sách gói cần cài đặt"
  default     = ["nginx", "curl"]
}

variable "enable_metrics" {
  type        = bool
  description = "Có bật cấu hình metrics hay không"
  default     = false
}
```

File `templates/cloud-config.yaml.tftpl`:

```yaml
#cloud-config
hostname: ${jsonencode(app_name)}
packages:
%{ for package in packages }
  - ${jsonencode(package)}
%{ endfor }
write_files:
  - path: /etc/application/config.yaml
    content: |
      name: ${jsonencode(app_name)}
      port: ${listen_port}
%{ if enable_metrics }
metrics:
  enabled: true
%{ else }
metrics:
  enabled: false
%{ endif }
```

File `main.tf`:

```hcl
locals {
  cloud_config = templatefile("${path.module}/templates/cloud-config.yaml.tftpl", {
    app_name       = var.application_name
    listen_port    = var.listen_port
    packages       = var.packages
    enable_metrics = var.enable_metrics
  })
}

output "rendered_cloud_config" {
  description = "Cloud-config được kết xuất cho máy chủ"
  value       = local.cloud_config
}
```

Khi gọi module với `application_name = "catalog-api"`, cổng `8080`, danh sách gói mặc định và `enable_metrics = true`, Terraform tạo chuỗi cloud-config với hostname, các gói cần cài và phần cấu hình metrics được bật. Trong dự án thật, chuỗi này có thể được truyền vào thuộc tính khởi tạo của resource máy chủ mà provider hỗ trợ, chẳng hạn `user_data` của một số resource AWS.

Ví dụ này cũng cho thấy template chỉ nhận những dữ liệu đã truyền trong object: `app_name`, `listen_port`, `packages` và `enable_metrics`. Khi thêm một biến mới vào template, cần bổ sung thuộc tính tương ứng trong lời gọi `templatefile()`.

## 7. Đọc tệp tĩnh và kết xuất template trong cùng module

Một module có thể kết hợp cả hai hàm: đọc một tệp tĩnh bằng `file()` và tạo nội dung có biến bằng `templatefile()`.

```hcl
locals {
  legal_notice = file("${path.module}/assets/legal-notice.txt")

  service_config = templatefile("${path.module}/templates/service.conf.tftpl", {
    service_name = var.service_name
    port         = var.service_port
  })
}
```

Tệp `legal-notice.txt` được đọc nguyên văn; `service.conf.tftpl` được kết xuất theo dữ liệu đầu vào. Có thể sử dụng từng local ở nơi phù hợp, ví dụ truyền `service_config` vào thuộc tính cấu hình của resource và `legal_notice` vào một output hoặc tệp nội dung khác.

Việc tách tệp tĩnh, template và logic HCL giúp các thành phần có trách nhiệm rõ ràng. Tệp văn bản thuần không cần cú pháp template; tệp `.tftpl` chỉ nên dùng khi thực sự cần nội suy hoặc điều khiển nội dung.

## 8. Giới hạn quan trọng: tệp phải tồn tại trước khi Terraform chạy

`file()` và `templatefile()` là các hàm xử lý tệp có sẵn, không phải resource. Chúng không tham gia vào đồ thị phụ thuộc Terraform. Vì vậy, Terraform chỉ có thể đọc tệp đã tồn tại khi quá trình chạy bắt đầu; việc tạo tệp bởi một resource trong cùng lượt `apply` không tạo ra quan hệ phụ thuộc để các hàm này chờ tệp xuất hiện.

Ví dụ thiết kế không phù hợp là tạo một tệp bằng `local_file` rồi kỳ vọng `file()` đọc được tệp đó trong cùng lần apply. Terraform có thể đánh giá hàm đọc trước khi resource tạo tệp, dẫn tới lỗi tệp không tồn tại. Thêm `depends_on` cho resource không khắc phục được giới hạn này vì lời gọi hàm không phải một node trong đồ thị resource.

Nếu dữ liệu được tạo bởi resource khác, hãy truyền trực tiếp thuộc tính đầu ra của resource đó vào nơi tiêu thụ. Ví dụ, dùng `local_file.generated.content` hoặc thuộc tính tương ứng do resource cung cấp thay vì gọi `file(local_file.generated.filename)` để đọc lại tệp vừa tạo. Nếu template cần dữ liệu động, hãy truyền dữ liệu đó qua object `vars` của `templatefile()`.

Tương tự, thay đổi nội dung một tệp template trên đĩa không tự biến nó thành một tài nguyên được quản lý. Khi chạy lại Terraform, hàm sẽ đọc nội dung hiện có tại thời điểm đánh giá; các thay đổi ảnh hưởng tới resource được quyết định bởi plan và cách provider xử lý thuộc tính đó.

## 9. Escape ký tự template và xử lý nội dung cần giữ nguyên

Trong một số tệp, nội dung cần kết xuất có thể chứa ký hiệu giống cú pháp template. Ví dụ, script shell có `${HOME}` hoặc một cấu hình khác có `%{ if ... }`. Nếu để nguyên, Terraform có thể hiểu nhầm đây là biểu thức hoặc chỉ thị template.

Terraform cung cấp hai cách escape:

| Viết trong template | Kết quả trong chuỗi được kết xuất |
|---|---|
| `$${` | `${` nguyên văn |
| `%%{` | `%{` nguyên văn |

Ví dụ, template shell:

```bash
#!/bin/sh
echo "Deploying ${app_name}"
echo "Home directory: $${HOME}"
```

Nếu `app_name` là `catalog-api`, kết quả:

```bash
#!/bin/sh
echo "Deploying catalog-api"
echo "Home directory: ${HOME}"
```

Terraform thay `${app_name}` bằng giá trị được truyền vào, còn `$${HOME}` trở thành `${HOME}` để shell xử lý khi script chạy. Nếu muốn giữ nguyên chỉ thị `%{` trong nội dung kết quả, dùng `%%{` trong tệp mẫu.

## 10. Bảo mật khi đọc và kết xuất tệp

Tệp được đọc bằng `file()` hoặc nội dung sinh ra từ `templatefile()` có thể chứa cấu hình nhạy cảm. Nếu chuỗi đó được gán vào thuộc tính resource, output hoặc dữ liệu khác được Terraform quản lý, nội dung có thể xuất hiện trong state hoặc plan tùy theo cách sử dụng và schema provider.

Một số nguyên tắc cần áp dụng:

- Không commit file chứa mật khẩu, token, private key hoặc thông tin xác thực.
- Chỉ đóng gói các tệp thực sự cần thiết cùng module; kiểm soát quyền đọc và quyền truy cập repository.
- Dùng hệ thống quản lý secret hoặc cơ chế danh tính của môi trường triển khai để cấp bí mật.
- Đánh dấu biến và output nhạy cảm bằng `sensitive` khi phù hợp để hạn chế hiển thị thông thường, nhưng vẫn bảo vệ state và plan vì cờ này không mã hóa dữ liệu.
- Không in toàn bộ nội dung file hoặc template chứa bí mật ra log CI/CD.
- Kiểm tra plan để hiểu dữ liệu nào được đưa vào thuộc tính resource trước khi apply.

Không nên xem `file()` là một kho bí mật. Hàm này chỉ đọc tệp từ filesystem; nó không tự mã hóa, phân quyền hoặc che giấu nội dung.

## 11. Lỗi thường gặp và cách xử lý

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Tệp không tồn tại | Đường dẫn sai hoặc file chưa có ở đầu lượt chạy | Kiểm tra vị trí file và dùng `path.module` hoặc `path.root` đúng ngữ cảnh |
| Nội dung không phải UTF-8 | Dùng `file()` hoặc `templatefile()` để đọc dữ liệu nhị phân hay encoding khác | Chuyển đổi tệp sang UTF-8 hoặc dùng `filebase64()` cho dữ liệu nhị phân |
| Template báo thiếu biến | Tên dùng trong `${...}` hoặc `%{ for ... }` không có trong object `vars` | Bổ sung thuộc tính vào lời gọi `templatefile()` hoặc sửa tên biến |
| Template tạo YAML/JSON không hợp lệ | Ghép chuỗi thủ công, thiếu escape hoặc sai thụt lề | Dùng `jsonencode()`/`yamlencode()` cho dữ liệu có cấu trúc và kiểm tra đầu ra |
| `${...}` trong script bị Terraform nội suy | Nội dung cần giữ nguyên nhưng chưa escape | Dùng `$${` để tạo `${` nguyên văn |
| `%{` bị hiểu là chỉ thị | Template có nội dung literal trùng cú pháp điều khiển | Dùng `%%{` để tạo `%{` nguyên văn |
| Đọc file do resource tạo trong cùng apply thất bại | Hàm file không tham gia dependency graph | Truyền trực tiếp output của resource hoặc dữ liệu vào template |
| Nội dung nhạy cảm xuất hiện trong state hoặc log | Đọc secret như tệp thường và đưa vào thuộc tính được lưu | Dùng secret manager, giới hạn quyền và bảo vệ state, plan cùng log |

## 12. Quy trình thực hành và kiểm tra

Khi đưa `file()` hoặc `templatefile()` vào một module, có thể làm theo trình tự:

1. Xác định tệp là nội dung tĩnh hay template có biến; chọn `file()` hoặc `templatefile()` tương ứng.
2. Đặt tệp trong thư mục module phù hợp, ví dụ `assets/` hoặc `templates/`, rồi tham chiếu bằng `path.module`.
3. Với template, liệt kê rõ các giá trị cần dùng và truyền tất cả qua object `vars`.
4. Kiểm tra encoding UTF-8, đường dẫn, thụt lề YAML/JSON và escape các ký hiệu `${` hoặc `%{` cần giữ nguyên.
5. Chạy `terraform fmt` và `terraform validate` để kiểm tra cấu hình HCL.
6. Tạo plan, kiểm tra nội dung và tác động dự kiến; bảo vệ plan nếu có dữ liệu nhạy cảm.
7. Apply theo quy trình review của nhóm và kiểm tra ứng dụng hoặc dịch vụ nhận cấu hình sau triển khai.

Trong module Terraform, `file()` phù hợp để đọc dữ liệu văn bản đã tồn tại; `templatefile()` phù hợp để kết xuất nội dung dựa trên đầu vào có cấu trúc. Kết hợp đường dẫn rõ ràng, object biến tường minh, hàm encode cho dữ liệu có cấu trúc và hiểu giới hạn dependency graph sẽ giúp cấu hình dễ tái sử dụng, dự đoán và kiểm soát hơn.
