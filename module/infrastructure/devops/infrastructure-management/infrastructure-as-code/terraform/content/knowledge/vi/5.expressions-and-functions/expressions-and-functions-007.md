# Chuyển đổi dữ liệu với jsonencode, jsondecode, yamlencode và yamldecode

Terraform thường phải trao đổi dữ liệu với hệ thống bên ngoài: tạo chính sách IAM dạng JSON, sinh cấu hình cloud-init dạng YAML, đọc tệp cấu hình môi trường hoặc nhận dữ liệu từ một API. HCL có kiểu dữ liệu riêng, trong khi các hệ thống đó thường dùng JSON hoặc YAML. Bốn hàm `jsonencode`, `jsondecode`, `yamlencode` và `yamldecode` tạo cầu nối giữa hai cách biểu diễn này.

Hiểu đúng các hàm này giúp cấu hình dữ liệu có cấu trúc an toàn, tránh lỗi dấu nháy và escape khi ghép chuỗi thủ công, đồng thời kiểm soát được những khác biệt về kiểu dữ liệu khi chuyển qua lại giữa HCL, JSON và YAML. Đây là kỹ năng quan trọng khi thực hành Terraform từ resource, module và biểu thức đến triển khai hạ tầng có kiểm soát.

## 1. Hai hướng chuyển đổi dữ liệu

Các hàm encode và decode có hướng hoạt động ngược nhau:

| Hàm | Đầu vào | Kết quả | Mục đích |
| --- | --- | --- | --- |
| `jsonencode(value)` | Giá trị Terraform | Chuỗi JSON | Sinh JSON từ dữ liệu HCL |
| `jsondecode(string)` | Chuỗi JSON hợp lệ | Giá trị Terraform | Đọc JSON thành dữ liệu có thể truy cập trong biểu thức |
| `yamlencode(value)` | Giá trị Terraform | Chuỗi YAML | Sinh YAML từ dữ liệu HCL |
| `yamldecode(string)` | Chuỗi YAML hợp lệ theo tập con Terraform hỗ trợ | Giá trị Terraform | Đọc YAML thành dữ liệu có thể truy cập trong biểu thức |

Có thể ghi nhớ đơn giản: `encode` chuyển giá trị Terraform thành văn bản có định dạng; `decode` phân tích văn bản định dạng thành giá trị Terraform. Các hàm này xử lý biểu diễn dữ liệu trong quá trình đánh giá cấu hình. Chúng không tự gửi dữ liệu đến API, tạo tài nguyên hoặc lưu nội dung vào tệp.

Ví dụ, một object HCL có thể được chuyển thành chuỗi JSON để gán cho thuộc tính `policy` của resource. Ở chiều ngược lại, một tệp JSON có thể được đọc bằng `file` rồi phân tích bằng `jsondecode` để truy cập các trường cấu hình.

## 2. Chuyển giá trị Terraform thành JSON với jsonencode

`jsonencode` nhận một giá trị Terraform và trả về chuỗi JSON. Hàm này phù hợp khi một thuộc tính resource, provider hoặc công cụ bên ngoài yêu cầu nội dung JSON.

Ví dụ, tạo chính sách truy cập cho một bucket:

```hcl
variable "bucket_arn" {
  description = "ARN của bucket chứa tài liệu"
  type        = string
}

locals {
  read_policy = {
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${var.bucket_arn}/*"
      }
    ]
  }

  read_policy_json = jsonencode(local.read_policy)
}
```

`local.read_policy` là object Terraform chứa một list statement. `jsonencode` chuyển toàn bộ cấu trúc thành chuỗi JSON hợp lệ, tự xử lý dấu nháy, dấu phẩy, dấu ngoặc và escape ký tự cần thiết. Khi một resource cần chuỗi JSON, có thể truyền `local.read_policy_json` vào thuộc tính tương ứng theo schema của provider.

Ví dụ đầu ra có cấu trúc tương đương:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::example-documents/*"
    }
  ]
}
```

Đầu ra thực tế của `jsonencode` thường là JSON rút gọn trên một dòng. Hình thức xuống dòng ở trên chỉ để dễ đọc. Không nên dựa vào khoảng trắng hay cách trình bày của chuỗi được sinh ra; hãy quan tâm đến cấu trúc và giá trị JSON.

### Ánh xạ kiểu Terraform sang JSON

JSON có các kiểu string, number, boolean, null, array và object. Terraform ánh xạ các kiểu dữ liệu sang những dạng tương ứng:

| Giá trị Terraform | Dạng JSON |
| --- | --- |
| `string` | String |
| `number` | Number |
| `bool` | Boolean |
| `null` | Null |
| `list` hoặc `tuple` | Array |
| `set` | Array |
| `map` hoặc `object` | Object |

JSON không có kiểu riêng cho `set`, `tuple` hay `object` có schema. Vì vậy, khi encode, một số khác biệt kiểu của Terraform bị mất. Ví dụ, `list` và `tuple` đều trở thành array; `set` cũng trở thành array và không nên dùng để biểu diễn dữ liệu mà thứ tự phần tử có ý nghĩa. Với set chuỗi, Terraform sắp xếp phần tử theo thứ tự từ điển khi encode; với các kiểu phần tử khác, không nên dựa vào thứ tự của array tạo ra.

## 3. Đọc JSON thành giá trị Terraform với jsondecode

`jsondecode` nhận một chuỗi JSON hợp lệ và trả về giá trị Terraform tương ứng. Hàm này thường kết hợp với `file` để đọc tệp JSON có sẵn trong dự án:

```hcl
locals {
  application_config = jsondecode(
    file("${path.module}/application-config.json")
  )
}

resource "example_service" "app" {
  name = local.application_config.service_name
  port = local.application_config.port
}
```

Giả sử `application-config.json` có nội dung:

```json
{
  "service_name": "catalog-api",
  "port": 8080,
  "enabled": true,
  "allowed_origins": ["https://app.example.com", "https://admin.example.com"]
}
```

Sau khi decode, Terraform có thể truy cập các thuộc tính như `local.application_config.service_name`, `local.application_config.port` và `local.application_config.enabled`. JSON object trở thành object Terraform; JSON array trở thành tuple; các giá trị string, number, boolean và null giữ ý nghĩa tương ứng.

Kiểu cụ thể của kết quả được suy ra từ nội dung JSON. Vì vậy, nếu một tệp có thể thay đổi giữa các môi trường, hãy kiểm tra rằng các trường bắt buộc vẫn tồn tại và có kiểu phù hợp trước khi truyền chúng vào resource hoặc module.

### Truy cập thuộc tính và phần tử

Với object được decode, có thể truy cập thuộc tính bằng dấu chấm khi tên thuộc tính phù hợp:

```hcl
local.application_config.service_name
```

Nếu tên khóa có ký tự đặc biệt hoặc không phù hợp với cú pháp thuộc tính, dùng cú pháp chỉ mục:

```hcl
local.application_config["service-name"]
```

Với array hoặc tuple, dùng chỉ mục bắt đầu từ `0`, ví dụ `local.application_config.allowed_origins[0]`. Trước khi truy cập, cần biết cấu trúc JSON có chứa khóa hoặc phần tử đó hay không; truy cập khóa không tồn tại có thể gây lỗi đánh giá.

## 4. Chuyển giá trị Terraform thành YAML với yamlencode

`yamlencode` chuyển giá trị Terraform thành chuỗi YAML. YAML thường được dùng trong cloud-init, Kubernetes manifest, công cụ cấu hình và các hệ thống cần tệp cấu hình dễ đọc.

Ví dụ, tạo dữ liệu cloud-config cho máy ảo:

```hcl
variable "app_port" {
  type    = number
  default = 8080
}

locals {
  cloud_config = {
    package_update = true
    packages       = ["nginx", "curl"]
    write_files = [
      {
        path        = "/etc/catalog/config.json"
        permissions = "0644"
        content = jsonencode({
          port    = var.app_port
          log_dir = "/var/log/catalog"
        })
      }
    ]
  }

  cloud_config_yaml = yamlencode(local.cloud_config)
}
```

`yamlencode` tạo nội dung YAML từ object, list và các giá trị nguyên thủy. Trong ví dụ, thuộc tính `content` là một chuỗi JSON được tạo bằng `jsonencode`; khi `yamlencode` xử lý object ngoài, chuỗi JSON đó được biểu diễn như một scalar YAML. Cách kết hợp này hữu ích khi một định dạng cấu hình bên ngoài chứa một tệp con ở định dạng khác.

YAML hỗ trợ nhiều kiểu trình bày như block style và flow style. `yamlencode` chọn cách biểu diễn phù hợp với giá trị đầu vào; không nên phụ thuộc vào khoảng trắng, dấu nháy hay thứ tự trình bày để kiểm tra kết quả. Hãy kiểm tra nội dung sau khi parse nếu cần xác nhận cấu trúc.

## 5. Đọc YAML thành giá trị Terraform với yamldecode

`yamldecode` nhận một chuỗi YAML và chuyển thành giá trị Terraform. Khi đọc tệp YAML trong repository, có thể kết hợp với `file`:

```hcl
locals {
  deployment = yamldecode(
    file("${path.module}/deployment.yaml")
  )
}

resource "example_service" "app" {
  name     = local.deployment.service.name
  replicas = local.deployment.service.replicas
}
```

Tệp `deployment.yaml`:

```yaml
service:
  name: catalog-api
  replicas: 3
  enabled: true
  ports:
    - 8080
    - 8443
```

Sau khi decode, có thể truy cập `local.deployment.service.name`, `local.deployment.service.replicas` và các phần tử trong `local.deployment.service.ports`. Mapping YAML trở thành object Terraform; sequence trở thành tuple; scalar được chuyển thành string, number, bool hoặc null theo cách phân tích YAML mà Terraform hỗ trợ.

### YAML có quy tắc nhận diện scalar

YAML có thể suy luận kiểu từ cách viết scalar. Ví dụ:

```yaml
port: 8080
enabled: true
description: "true"
empty_value: null
```

Trong ví dụ, `port` được đọc thành number, `enabled` thành bool, `description` vẫn là string vì đã đặt trong dấu nháy, và `empty_value` thành null. Nếu một giá trị cần được giữ nguyên như chuỗi, hãy đặt trong dấu nháy để tránh việc parser hiểu nó là số, boolean hoặc null.

Các chuỗi như mã vùng, số tài khoản giả lập, phiên bản có số 0 ở đầu hoặc ngày tháng cần đặc biệt chú ý. Ví dụ, `version: "01.02"` thể hiện rõ đây là chuỗi; nếu bỏ dấu nháy, parser có thể diễn giải theo quy tắc scalar và làm thay đổi kiểu hoặc giá trị. Với dữ liệu định danh, nên khai báo rõ dạng chuỗi.

## 6. Ánh xạ kiểu YAML và giới hạn của yamldecode

Terraform hỗ trợ một tập con của YAML 1.2 và ánh xạ các cấu trúc YAML sang kiểu Terraform:

| Cấu trúc YAML | Giá trị Terraform |
| --- | --- |
| Scalar chuỗi | `string` |
| Scalar số nguyên hoặc số thực | `number` |
| Scalar boolean | `bool` |
| Scalar null | `null` |
| Sequence (`- item`) | `tuple` |
| Mapping (`key: value`) | `object` |
| Scalar timestamp được nhận diện | `string` |

Một số giới hạn quan trọng:

- Nội dung đầu vào phải là một tài liệu YAML duy nhất. `yamldecode` không dùng để đọc một stream gồm nhiều tài liệu YAML được ngăn cách bằng `---`.
- Khóa của mapping phải là chuỗi để có thể chuyển thành object Terraform.
- Terraform hỗ trợ một tập con kiểu và tag YAML; tag tùy chỉnh hoặc cấu trúc không ánh xạ được sang kiểu Terraform sẽ gây lỗi.
- YAML anchor và alias được hỗ trợ trong giới hạn của hàm; alias phải tham chiếu anchor đã khai báo trước đó và cấu trúc tham chiếu vòng không được hỗ trợ.
- Timestamp YAML được chuyển thành chuỗi, không trở thành kiểu ngày giờ riêng của Terraform.

Khi nhận YAML do hệ thống khác sinh ra, hãy kiểm tra định dạng, tag, anchor và số lượng tài liệu. Nếu hệ thống tạo multi-document YAML, cần tách từng tài liệu ở bước xử lý phù hợp trước khi đưa từng chuỗi vào `yamldecode`.

## 7. So sánh JSON và YAML khi trao đổi dữ liệu

| Tiêu chí | JSON | YAML |
| --- | --- | --- |
| Cú pháp | Chặt chẽ, dùng dấu ngoặc, dấu phẩy và dấu nháy | Linh hoạt, thường dùng thụt lề và scalar |
| Khả năng đọc | Rõ ràng với cấu trúc nhỏ; nhiều dấu ngoặc khi lồng sâu | Dễ đọc với cấu trúc nhiều tầng |
| Kiểu dữ liệu | String, number, boolean, null, array, object | Scalar, sequence, mapping và một số tag |
| Comment | Không hỗ trợ comment trong chuẩn JSON | Có hỗ trợ comment |
| Tương thích | Rất phổ biến trong API và policy | Phổ biến trong cấu hình triển khai và công cụ DevOps |
| Hàm Terraform | `jsonencode`, `jsondecode` | `yamlencode`, `yamldecode` |

Chọn định dạng theo hợp đồng của hệ thống nhận dữ liệu. Nếu API yêu cầu JSON, dùng JSON dù YAML dễ đọc hơn. Nếu cloud-init hoặc công cụ triển khai yêu cầu YAML, dùng YAML. Không nên chọn định dạng chỉ theo sở thích cá nhân vì định dạng là một phần giao diện giữa Terraform và hệ thống bên ngoài.

## 8. Round-trip không bảo toàn mọi chi tiết

Một thao tác encode rồi decode thường giữ được ý nghĩa dữ liệu có thể biểu diễn ở cả hai định dạng, nhưng không bảo toàn mọi chi tiết ban đầu.

Ví dụ:

```hcl
locals {
  original = {
    name  = "catalog-api"
    ports = [8080, 8443]
  }

  json_text = jsonencode(local.original)
  decoded   = jsondecode(local.json_text)
}
```

`decoded` có cấu trúc dữ liệu tương đương với `original`, nhưng kiểu cấu trúc chi tiết có thể khác: object được decode thành object, array thành tuple; Terraform không khôi phục được ý định ban đầu là `list`, `set`, `tuple`, `map` hay `object` chỉ từ JSON.

Tương tự, `yamlencode` rồi `yamldecode` không giữ comment, cách thụt lề, cách đặt dấu nháy hoặc phong cách trình bày của tệp YAML ban đầu. Các kiểu đặc thù của YAML cũng có thể được quy về kiểu Terraform gần nhất theo tập con được hỗ trợ. Vì vậy, không dùng round-trip như một công cụ định dạng lại tệp nguồn nếu cần giữ nguyên comment hoặc cấu trúc trình bày.

Đối với dữ liệu cần một kiểu đích cụ thể, hãy khai báo type constraint ở input variable hoặc chuyển đổi tường minh bằng các hàm phù hợp. Ví dụ, nếu giá trị decode là tuple nhưng resource hoặc module cần `list(string)`, có thể dùng `tolist(...)` sau khi bảo đảm các phần tử tương thích.

## 9. Kiểm tra dữ liệu trước khi sử dụng

Một tệp JSON/YAML hợp lệ về cú pháp vẫn có thể thiếu trường bắt buộc hoặc chứa kiểu không phù hợp với module. Cần tách hai bước: parse định dạng và kiểm tra cấu trúc/ý nghĩa dữ liệu.

### Kiểm tra chuỗi JSON có parse được không

Nếu nhận JSON qua input variable, có thể dùng `can` trong validation để kiểm tra việc parse:

```hcl
variable "raw_config_json" {
  description = "Cấu hình dịch vụ ở dạng JSON"
  type        = string

  validation {
    condition     = can(jsondecode(var.raw_config_json))
    error_message = "raw_config_json phải chứa một tài liệu JSON hợp lệ."
  }
}
```

Nếu yêu cầu giá trị gốc phải là JSON object, có thể kiểm tra khả năng lấy khóa ngay trong validation của biến:

```hcl
variable "raw_config_json" {
  description = "Cấu hình dịch vụ ở dạng JSON object"
  type        = string

  validation {
    condition     = can(keys(jsondecode(var.raw_config_json)))
    error_message = "Cấu hình JSON phải có object ở cấp cao nhất."
  }
}
```

Điều kiện này kiểm tra khả năng lấy khóa của giá trị sau khi decode, phù hợp với JSON object ở cấp cao nhất. Sau khi parse, tiếp tục kiểm tra các trường cần thiết, kiểu dữ liệu và miền giá trị.

### Xử lý trường tùy chọn

Khi dữ liệu bên ngoài có trường tùy chọn, `try` có thể cung cấp giá trị dự phòng cho trường hợp truy cập gây lỗi:

```hcl
locals {
  deployment = yamldecode(file("${path.module}/deployment.yaml"))
  replicas   = try(local.deployment.service.replicas, 1)
}
```

Trong ví dụ, nếu đường dẫn `service.replicas` không tồn tại hoặc không thể truy cập, Terraform dùng `1`. Chỉ nên dùng fallback khi giá trị mặc định đó có ý nghĩa nghiệp vụ. Với trường bắt buộc như tên tài nguyên, nên để validation báo lỗi rõ ràng thay vì âm thầm tạo giá trị thay thế.

### Kiểm tra cấu hình trong console

`terraform console` giúp thử hàm encode/decode và quan sát kiểu kết quả trong ngữ cảnh của module:

```bash
terraform console
```

Một số biểu thức có thể thử:

```hcl
jsondecode("{\"port\": 8080, \"enabled\": true}")
yamldecode("service:\n  name: catalog-api\n  replicas: 3")
jsonencode({ name = "catalog-api", port = 8080 })
yamlencode({ name = "catalog-api", enabled = true })
```

Có thể dùng `type(...)` trong Terraform console để xem kiểu của kết quả decode, ví dụ `type(jsondecode("[1, 2, 3]"))`. Hàm `type` là công cụ quan sát trong console, không phải hàm để dùng trực tiếp trong biểu thức cấu hình thông thường.

## 10. Đọc tệp dữ liệu và ranh giới đánh giá của Terraform

Mẫu kết hợp thường gặp là:

```hcl
locals {
  json_config = jsondecode(file("${path.module}/config.json"))
  yaml_config = yamldecode(file("${path.module}/config.yaml"))
}
```

`path.module` giúp tham chiếu tệp tương đối với thư mục module đang chứa biểu thức. Điều này hữu ích khi module được gọi từ nhiều root module hoặc từ vị trí khác nhau trong repository.

Các hàm `file`, `jsondecode` và `yamldecode` xử lý tệp có sẵn trong môi trường nơi Terraform đang chạy. Terraform không dùng `file()` để đọc một tệp sẽ được tạo ra bởi resource trong cùng lần `apply`, vì các hàm xử lý tệp được đánh giá trước khi các hành động resource thực thi. Nếu dữ liệu được tạo trong quá trình triển khai, hãy dùng output hoặc thuộc tính của resource/provider để truyền dữ liệu theo đồ thị phụ thuộc thay vì trông chờ `file()` đọc tệp tương lai.

Đối với nội dung template, `templatefile` có thể đọc một tệp mẫu và thay thế các biến được truyền vào. Khi template cần nhúng JSON, nên dùng `jsonencode` cho giá trị có cấu trúc thay vì tự ghép dấu nháy và dấu phẩy:

```hcl
locals {
  rendered_config = templatefile("${path.module}/templates/app.conf.tftpl", {
    service_name = var.service_name
    settings = jsonencode({
      port    = var.app_port
      enabled = var.enable_app
    })
  })
}
```

Trong tệp template, giá trị `settings` có thể được chèn như một chuỗi JSON đã encode. Cách làm này giúp dữ liệu chứa dấu nháy hoặc ký tự đặc biệt được escape đúng định dạng JSON.

## 11. Bảo mật và chất lượng dữ liệu

Encode dữ liệu không làm dữ liệu trở nên bí mật. Nếu JSON/YAML chứa mật khẩu, token, khóa truy cập hoặc thông tin nhạy cảm, chuỗi sau encode vẫn chứa dữ liệu đó ở dạng có thể đọc được sau khi decode. State, plan, log CI và artifact triển khai cũng có thể lưu hoặc hiển thị các giá trị này.

Một số nguyên tắc nên áp dụng:

- Không commit tệp JSON/YAML có bí mật vào repository công khai.
- Giới hạn quyền đọc tệp đầu vào, state, plan và log pipeline.
- Lấy bí mật từ secret manager hoặc nguồn được kiểm soát; tránh hard-code vào HCL hay template.
- Dùng `sensitive = true` cho input/output phù hợp để giảm hiển thị ngoài ý muốn, đồng thời nhớ rằng điều này không tự loại dữ liệu khỏi state.
- Kiểm tra dữ liệu sau decode bằng type constraint và validation trước khi dùng để tạo tài nguyên.
- Dùng `jsonencode` hoặc `yamlencode` để serialize cấu trúc thay vì nối chuỗi thủ công, giảm nguy cơ sai escape và lỗi cú pháp.

Đặc biệt, không dùng `jsondecode` hoặc `yamldecode` trên dữ liệu không đáng tin cậy rồi mặc định mọi trường đều an toàn. Parser chỉ xác nhận cấu trúc định dạng; module vẫn cần kiểm tra trường nào được phép ảnh hưởng đến resource, quyền truy cập hoặc cấu hình mạng.

## 12. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `jsondecode` báo lỗi | Chuỗi JSON sai dấu nháy, dấu phẩy, escape hoặc ngoặc | Kiểm tra chuỗi nguồn và thử trong `terraform console` |
| `yamldecode` báo lỗi | Thụt lề sai, nhiều tài liệu, tag hoặc cấu trúc không được hỗ trợ | Kiểm tra YAML bằng parser phù hợp và bảo đảm một tài liệu |
| Truy cập thuộc tính báo lỗi | Khóa không tồn tại hoặc tên khóa không dùng được với cú pháp dấu chấm | Dùng cú pháp `["key"]`, kiểm tra nội dung sau decode |
| Resource nhận sai kiểu | JSON/YAML suy luận scalar thành number/bool/null thay vì string | Đặt dấu nháy cho scalar cần giữ kiểu chuỗi |
| Mất phần tử trùng hoặc thứ tự | Dữ liệu đã được chuyển qua `set` | Dùng `list` nếu cần giữ thứ tự và phần tử trùng |
| Tệp không được tìm thấy | Đường dẫn tương đối không đúng với module hoặc tệp chưa tồn tại | Dùng `${path.module}` và xác minh tệp đầu vào |
| Dữ liệu bị lộ trong plan/log | Encode không che giấu nội dung nhạy cảm | Rà soát quyền truy cập và cách truyền bí mật |

## 13. Quy trình thực hành

Khi tích hợp JSON hoặc YAML vào module Terraform, có thể làm theo quy trình:

1. Xác định hệ thống nhận dữ liệu yêu cầu JSON hay YAML và cấu trúc chính xác của hợp đồng.
2. Khai báo dữ liệu bằng object, map, list hoặc các kiểu Terraform phù hợp.
3. Dùng `jsonencode` hoặc `yamlencode` để tạo chuỗi đầu ra; tránh tự nối chuỗi có dấu nháy và dấu phẩy.
4. Khi đọc tệp, dùng `file` kết hợp `jsondecode` hoặc `yamldecode`.
5. Kiểm tra dữ liệu sau decode: trường bắt buộc, kiểu, giá trị cho phép và trường tùy chọn.
6. Dùng `terraform fmt`, `terraform validate` và `terraform plan` để kiểm tra cấu hình trước khi apply.
7. Bảo vệ tệp dữ liệu, state, plan và log nếu chúng có thể chứa thông tin nhạy cảm.

Ví dụ, có thể kiểm tra module bằng các lệnh:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Các lệnh này kiểm tra module và kế hoạch thay đổi. Chúng không thay thế việc xác minh hợp đồng JSON/YAML với hệ thống tiêu thụ dữ liệu; cần kiểm tra cấu trúc đầu ra thực tế trong môi trường phù hợp trước khi tích hợp.

## 14. Những nhầm lẫn cần tránh

**“`jsonencode` tạo file JSON.”** Không đúng. Hàm trả về một chuỗi JSON; việc ghi chuỗi ra tệp cần một cơ chế khác và không diễn ra tự động.

**“`jsondecode` trả về một chuỗi.”** Không đúng. Hàm phân tích JSON và trả về giá trị Terraform như string, number, bool, null, tuple hoặc object tùy dữ liệu.

**“JSON/YAML giữ nguyên mọi kiểu collection của Terraform.”** Không đúng. Các định dạng này không lưu đầy đủ khác biệt giữa list, tuple, set, map và object; một số kiểu sẽ được ánh xạ về array hoặc object.

**“`yamlencode` rồi `yamldecode` sẽ giữ comment và định dạng YAML.”** Không đúng. Các hàm chuyển đổi dữ liệu, không bảo toàn phong cách trình bày của tài liệu.

**“Dữ liệu encode đã được bảo mật.”** Không đúng. Encode chỉ thay đổi cách biểu diễn; bí mật vẫn nằm trong chuỗi và có thể xuất hiện trong state hoặc log.

**“Terraform có thể dùng `file()` để đọc tệp do resource tạo trong cùng lần apply.”** Không đúng. Hàm đọc tệp xử lý tệp đã tồn tại trong lúc Terraform đánh giá cấu hình.

## 15. Tự kiểm tra mức độ hiểu bài

1. Khi nào nên dùng `jsonencode` thay vì tự ghép chuỗi JSON bằng interpolation?
2. `jsondecode` chuyển JSON array và JSON object thành kiểu Terraform nào?
3. Vì sao một scalar YAML cần được đặt trong dấu nháy nếu muốn giữ nó là chuỗi?
4. `yamlencode` và `yamldecode` có bảo toàn comment, thứ tự trình bày và cách thụt lề ban đầu không?
5. Vì sao không thể dùng `file()` để đọc một tệp chỉ được tạo bởi resource trong cùng lần `apply`?
6. Cần kiểm tra những gì sau khi decode một tệp cấu hình do hệ thống bên ngoài cung cấp?
7. Vì sao dữ liệu bí mật vẫn cần được bảo vệ dù đã được chuyển thành JSON hoặc YAML?

Khi trả lời được các câu hỏi này, người học có thể lựa chọn đúng định dạng trao đổi, chuyển đổi cấu trúc HCL sang JSON/YAML và ngược lại, kiểm tra dữ liệu đầu vào trước khi dùng, đồng thời tránh các lỗi thường gặp về kiểu dữ liệu, định dạng và bảo mật.
