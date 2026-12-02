# Thứ tự ưu tiên của nguồn giá trị và nguy cơ ghi đè ngoài ý muốn

Trong Infrastructure as Code (IaC), cấu hình thường nhận giá trị từ nhiều nguồn: giá trị mặc định trong khai báo, biến môi trường, tệp biến, tham số dòng lệnh, module cha và hệ thống quản lý bí mật. Các nguồn này giúp tái sử dụng mã giữa dev, staging và production, nhưng cũng tạo ra nguy cơ một giá trị bị ghi đè mà người triển khai không nhận ra.

Để kiểm soát đầu vào và đầu ra, cần biết giá trị được lấy từ đâu, nguồn nào có ưu tiên cao hơn, giá trị nào được truyền vào module và giá trị nào được xuất ra cho bước tiếp theo. Bài viết dùng Terraform CLI làm ví dụ chính; các công cụ khác như Ansible, Helm hoặc nền tảng CI/CD có quy tắc ưu tiên riêng, cần kiểm tra theo tài liệu của từng công cụ.

## 1. Phân biệt đầu vào, giá trị dẫn xuất và đầu ra

Một cấu hình IaC thường có ba loại dữ liệu:

- **Đầu vào (input):** giá trị được cung cấp từ bên ngoài để quyết định tài nguyên sẽ được tạo hoặc cấu hình ra sao. Ví dụ: vùng triển khai, CIDR, loại máy, số lượng bản sao hoặc tên môi trường.
- **Giá trị dẫn xuất (derived value):** giá trị được tính từ các đầu vào hoặc tài nguyên khác. Ví dụ: tên tài nguyên ghép từ tên dự án và môi trường, hoặc CIDR của subnet được tính từ dải mạng chính.
- **Đầu ra (output):** giá trị được công bố sau khi công cụ đánh giá cấu hình hoặc tạo tài nguyên. Ví dụ: ID VPC, địa chỉ load balancer hoặc endpoint của dịch vụ.

Trong Terraform, `variable` khai báo đầu vào, `locals` dùng cho giá trị dẫn xuất và `output` công bố kết quả. Không nên dùng nhiều biến đầu vào cho cùng một ý nghĩa nếu có thể tính giá trị đó một cách nhất quán từ một nguồn chuẩn.

```hcl
variable "project" {
  type = string
}

variable "environment" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

locals {
  name_prefix = "${var.project}-${var.environment}"
}

output "name_prefix" {
  value = local.name_prefix
}
```

Ở ví dụ này, `project` và `environment` là đầu vào; `name_prefix` được suy ra từ hai giá trị đó; output công bố kết quả để người dùng hoặc bước khác có thể tham chiếu. Nếu tên prefix được nhập riêng ở một nơi khác, nó có thể không còn khớp với hai giá trị gốc.

## 2. Thứ tự ưu tiên biến trong Terraform CLI

Terraform CLI có quy tắc ưu tiên khi cùng một biến được gán ở nhiều nguồn. Với root module, thứ tự từ ưu tiên thấp đến cao thường là:

| Thứ tự | Nguồn giá trị | Ví dụ | Ghi chú |
|---:|---|---|---|
| 1 | `default` trong khai báo `variable` | `default = "t3.small"` | Được dùng khi không có nguồn có ưu tiên cao hơn |
| 2 | Biến môi trường `TF_VAR_...` | `TF_VAR_instance_type=t3.medium` | Hữu ích khi truyền giá trị từ môi trường chạy |
| 3 | `terraform.tfvars` hoặc `terraform.tfvars.json` | `instance_type = "t3.large"` | Tệp biến mặc định trong thư mục làm việc |
| 4 | Các tệp `*.auto.tfvars` hoặc `*.auto.tfvars.json` | `prod.auto.tfvars` | Nhiều tệp được nạp theo thứ tự tên từ điển; giá trị trong tệp nạp sau có thể ghi đè tệp trước |
| 5 | Tham số `-var` và `-var-file` trên dòng lệnh | `-var="instance_type=t3.xlarge"` | Có ưu tiên cao nhất; nếu cùng biến xuất hiện nhiều lần trong các tham số dòng lệnh, giá trị được cung cấp sau cùng được dùng |

Ví dụ, nếu biến `instance_type` có `default = "t3.small"`, môi trường đặt `TF_VAR_instance_type=t3.medium`, tệp `terraform.tfvars` đặt `t3.large`, và lệnh chạy có `-var="instance_type=t3.xlarge"`, giá trị cuối cùng được dùng cho lần chạy đó là `t3.xlarge`.

Điểm quan trọng là giá trị được dùng có thể khác với giá trị hiển thị trong tệp cấu hình mà người triển khai vừa mở. Khi nhiều nguồn cùng gán một biến, cần kiểm tra toàn bộ ngữ cảnh chạy, đặc biệt là biến môi trường của runner và tham số pipeline.

### Ví dụ về ghi đè từ dòng lệnh

```bash
# env/dev.tfvars đặt instance_type = "t3.small"
terraform plan -var-file="env/dev.tfvars"

# Tham số -var có độ ưu tiên cao hơn giá trị trong file
terraform plan -var-file="env/dev.tfvars" -var="instance_type=t3.large"
```

Lệnh thứ hai dùng `t3.large` cho biến `instance_type` trong lần chạy đó. Nếu pipeline thêm `-var` động từ một biến CI, thay đổi có thể không xuất hiện trong diff của tệp `.tfvars`. Vì vậy, log an toàn hoặc phần tóm tắt plan nên cho biết nguồn cấu hình và giá trị không nhạy cảm đã được chọn.

Quy tắc trên áp dụng cho biến của root module trong Terraform CLI. Biến môi trường `TF_VAR_name` không tự truyền trực tiếp vào child module; module cha phải chuyển giá trị qua đối số trong khối `module`. HCP Terraform/Terraform Enterprise, wrapper script hoặc công cụ điều phối có thể bổ sung lớp biến và quy tắc riêng, vì vậy cần xem cấu hình thực tế của nền tảng chạy.

## 3. Nhiều tệp biến có thể ghi đè lẫn nhau

Tệp biến giúp tách mã dùng chung khỏi giá trị theo môi trường. Ví dụ:

```text
infra/
  main.tf
  variables.tf
  terraform.tfvars
  env/
    dev.tfvars
    staging.tfvars
    production.tfvars
  region.auto.tfvars
```

Việc có nhiều tệp không tự động có nghĩa là cấu hình rõ ràng. Nếu cùng một biến xuất hiện trong `terraform.tfvars`, `region.auto.tfvars` và `production.tfvars` được truyền bằng `-var-file`, giá trị cuối cùng phụ thuộc vào quy tắc ưu tiên và thứ tự gọi lệnh.

Các rủi ro thường gặp:

- Tệp `.auto.tfvars` cũ vẫn còn trong thư mục làm việc và được Terraform tự động nạp.
- Hai tệp `.auto.tfvars` cùng gán một biến, nhưng người viết không để ý thứ tự tên tệp.
- Pipeline truyền `-var-file` của môi trường khác hoặc thêm `-var` để ghi đè giá trị chuẩn.
- Runner tái sử dụng workspace và còn sót tệp biến từ job trước.
- Nhà phát triển có `terraform.tfvars` cục bộ không được commit; kết quả trên máy cá nhân khác với CI.

Để giảm nhầm lẫn, nên có quy ước rõ: tệp nào là cấu hình chuẩn, tệp nào được phép dùng tự động, tệp nào chỉ dùng trong CI và lệnh plan/apply phải truyền những tệp nào. Có thể giữ một tệp mẫu như `terraform.tfvars.example` trong Git, còn tệp có giá trị nhạy cảm hoặc theo môi trường được tạo từ secret manager hoặc biến bảo vệ của CI/CD.

Một lệnh có thể thể hiện tường minh môi trường:

```bash
terraform plan -var-file="env/production.tfvars"
```

Pipeline production nên gọi lệnh theo một mẫu đã kiểm soát, tránh ghép thêm nhiều nguồn biến động mà không được review. Nếu cần override khẩn cấp, hãy ghi rõ lý do, người phê duyệt và giá trị không nhạy cảm bị thay đổi.

## 4. Khai báo biến có kiểu và điều kiện hợp lệ

Khai báo `type`, `description`, `default` và `validation` giúp giới hạn đầu vào. Giá trị sai định dạng hoặc nằm ngoài phạm vi mong đợi nên bị chặn trước khi tạo plan hoặc apply.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment phải là dev, staging hoặc production."
  }
}

variable "instance_count" {
  description = "Số máy chủ ứng dụng"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}

variable "enable_public_access" {
  description = "Có cho phép điểm vào công khai hay không"
  type        = bool
  default     = false
  nullable    = false
}
```

Kiểu dữ liệu giúp phát hiện một số đầu vào không phù hợp, còn validation kiểm tra quy tắc nghiệp vụ. Ví dụ, biến `environment` chỉ nhận ba tên môi trường được chấp thuận; `instance_count` không thể nhỏ hơn một hoặc vượt quá giới hạn đã chọn.

`nullable = false` ngăn biến nhận `null` khi cần một giá trị cụ thể. Tuy nhiên, `default` không thay thế việc kiểm tra nguồn cấp giá trị. Với môi trường production, không nên dựa vào default cho các tham số có ảnh hưởng lớn như vùng triển khai, CIDR, loại máy, chính sách public access hoặc mức bảo vệ dữ liệu nếu nhóm cần xác nhận tường minh.

## 5. Giá trị đầu vào từ môi trường và CI/CD

CI/CD thường truyền giá trị vào Terraform thông qua biến môi trường, tệp biến hoặc tham số dòng lệnh. Mỗi cách có ưu điểm và rủi ro riêng:

| Cách truyền | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| `TF_VAR_name` | Giá trị do runner hoặc môi trường triển khai cấp | Biến còn sót từ job trước hoặc bị ghi đè bởi nguồn ưu tiên cao hơn |
| `-var-file` | Cấu hình theo môi trường có thể review | Chọn nhầm tệp hoặc truyền nhiều tệp có giá trị trùng |
| `-var` | Override rõ ràng cho một lần chạy | Khó nhìn thấy trong diff; có thể xuất hiện trong process argument hoặc log |
| Secret manager | Mật khẩu, token, private key hoặc giá trị nhạy cảm | Phân quyền quá rộng, bí mật bị in ra log hoặc ghi vào state |
| Default trong mã | Giá trị an toàn, ổn định và dùng chung | Default không phù hợp cho production nhưng vẫn được dùng khi thiếu đầu vào |

Một pipeline nên khởi tạo runner sạch, nạp đúng biến cho một môi trường, xác nhận các đầu vào bắt buộc và tạo plan. Không nên dùng lại thư mục làm việc giữa các môi trường nếu không có bước làm sạch và xác minh tệp biến. Nếu dùng `TF_VAR_...`, cần kiểm tra rõ các biến được đặt trong job và xóa chúng khi kết thúc theo cơ chế của nền tảng CI/CD.

### Không để bí mật đi qua nguồn không an toàn

Không commit mật khẩu hoặc token vào `terraform.tfvars`, không truyền bí mật bằng `-var` nếu nó có thể xuất hiện trong lịch sử shell, process list hoặc log. Nên lấy bí mật từ secret manager hoặc kho biến được bảo vệ của CI/CD và cấp quyền theo danh tính job.

Đánh dấu biến là `sensitive = true` giúp Terraform che giá trị trong một số đầu ra giao diện, nhưng không loại bỏ giá trị khỏi state hoặc mọi log. State, saved plan và artifact liên quan vẫn phải được bảo vệ bằng phân quyền, mã hóa và thời hạn lưu giữ phù hợp.

## 6. Đầu vào của child module và ranh giới truyền giá trị

Child module nhận giá trị từ module cha thông qua các đối số trong khối `module`. Ví dụ:

```hcl
module "network" {
  source = "../../modules/network"

  name       = local.name_prefix
  cidr_block = var.vpc_cidr
  environment = var.environment
}
```

Trong module `network`, các biến `name`, `cidr_block` và `environment` được khai báo riêng. Chúng nhận giá trị từ module cha. Nếu module cha không truyền một đối số bắt buộc và child module không có default, Terraform sẽ báo lỗi.

Không nên để child module tự phụ thuộc vào biến môi trường của runner hoặc tự đọc tệp biến của root module. Cách đó làm module khó tái sử dụng và khó kiểm thử. Module nên nhận đầu vào qua giao diện đã khai báo, nhờ đó người gọi nhìn thấy rõ dữ liệu nào được truyền vào.

Nên giữ giao diện module nhỏ và có ý nghĩa:

- Đầu vào mô tả điều người gọi cần quyết định.
- Giá trị dẫn xuất nội bộ được tính bằng `locals` khi không cần người gọi điều khiển.
- Đầu ra chỉ công bố những thông tin mà module sử dụng cần biết.
- Thay đổi tên, kiểu hoặc ý nghĩa biến cần được review như một thay đổi giao diện có thể ảnh hưởng các module gọi nó.

## 7. Đầu ra, output và việc truyền dữ liệu sang bước khác

Output công bố giá trị do cấu hình tạo ra hoặc truy vấn được. Ví dụ:

```hcl
output "vpc_id" {
  description = "ID của mạng ứng dụng"
  value       = aws_vpc.app.id
}

output "application_endpoint" {
  description = "Endpoint của ứng dụng"
  value       = aws_lb.app.dns_name
}
```

Người dùng có thể đọc output bằng `terraform output`; pipeline có thể dùng `terraform output -json` để nhận dữ liệu có cấu trúc và truyền sang bước sau. Output của child module có thể được module cha tham chiếu qua `module.<tên>.<output>`.

Output không phải là nguồn override đầu vào. Nó là giao diện công bố kết quả. Nếu một module tạo VPC và xuất `vpc_id`, module khác có thể nhận ID đó làm input. Việc truyền này tạo ra quan hệ dữ liệu rõ ràng và giúp công cụ xác định phụ thuộc.

Khi dùng output để bàn giao giữa các job hoặc hệ thống, cần xác định schema, kiểu dữ liệu, phiên bản và phạm vi môi trường. Không nên đọc output từ workspace hoặc state khác chỉ dựa vào tên gần giống; cần xác minh đúng account, project, region và môi trường.

### Cẩn trọng với output nhạy cảm

Output có thể chứa endpoint nội bộ, tên tài nguyên hoặc giá trị nhạy cảm. Nếu một output được đánh dấu `sensitive = true`, Terraform có thể che nó trong một số hiển thị mặc định, nhưng lệnh xuất JSON hoặc truy cập trực tiếp vẫn có thể cung cấp giá trị. Giá trị output cũng có thể được lưu trong state.

Không nên đưa password, private key, token hoặc secret value vào output chỉ để truyền cho job khác. Thay vào đó, xuất một secret reference hoặc định danh bí mật, rồi cấp quyền cho job đích lấy giá trị trực tiếp từ secret manager.

## 8. Đọc output từ state khác và tránh phụ thuộc không cần thiết

Terraform có thể đọc output của một cấu hình khác bằng data source `terraform_remote_state`. Cách này hữu ích khi một state nền tảng công bố VPC ID hoặc subnet ID cho state ứng dụng.

Ví dụ minh họa:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  private_subnet_id = data.terraform_remote_state.network.outputs.private_subnet_id
}
```

Đây là ví dụ cấu hình, cần điều chỉnh backend và xác thực theo môi trường thực tế. Người dùng state phải có quyền đọc backend tương ứng. Trong một số backend, quyền đọc state có thể cho phép truy cập nhiều dữ liệu hơn phần output mà cấu hình đang sử dụng. Vì vậy, không nên xem `terraform_remote_state` là cơ chế chia sẻ bí mật hoặc giao diện công khai an toàn cho mọi nhóm.

Nếu cần chia sẻ dữ liệu giữa nhóm hoặc hệ thống với quyền truy cập khác nhau, có thể công bố các giá trị không nhạy cảm qua artifact, parameter store, service catalog hoặc một giao diện API có kiểm soát. Chỉ xuất những trường thực sự cần dùng.

## 9. Nguy cơ ghi đè ngoài ý muốn và cách phát hiện

Một giá trị bị ghi đè thường khó phát hiện nếu chỉ đọc mã nguồn. Các dấu hiệu và cách kiểm soát gồm:

| Nguyên nhân | Biểu hiện | Cách kiểm soát |
|---|---|---|
| Có nhiều tệp biến cùng gán một biến | Giá trị cuối không giống tệp đang xem | Liệt kê tệp được nạp và thứ tự tên tệp; dùng lệnh rõ ràng |
| CI truyền `-var` hoặc `TF_VAR_...` | Plan dùng giá trị khác với tệp môi trường | Review cấu hình pipeline và in nguồn/giá trị không nhạy cảm |
| Runner giữ biến từ job trước | Kết quả thay đổi theo lịch sử runner | Dùng runner sạch và khai báo tường minh đầu vào |
| Default được dùng do thiếu biến | Production triển khai với giá trị mặc định | Bỏ default cho đầu vào bắt buộc hoặc thêm validation |
| Module cha truyền nhầm biến | Child module nhận cấu hình sai | Review giao diện module và kiểm tra plan |
| Output lấy từ state sai môi trường | Tài nguyên mới liên kết nhầm VPC/subnet | Kiểm tra backend key, workspace, account và region |
| Secret bị ghi vào output/state | Dữ liệu nhạy cảm có thể bị lộ | Dùng secret reference, bảo vệ state và hạn chế output |
| Cùng một ý nghĩa được nhập ở nhiều nơi | Các giá trị dần khác nhau | Dùng một nguồn chuẩn và tính giá trị dẫn xuất bằng locals |

Trước khi apply, người review nên kiểm tra các biến quan trọng trong plan: region, account, CIDR, instance type, số lượng, public access, encryption, backup, retention và các ID tài nguyên được tham chiếu. Nếu giá trị không đúng, cần tìm nguồn ghi đè trước khi apply thay vì sửa trực tiếp hạ tầng sau triển khai.

## 10. Quy trình kiểm soát đầu vào và đầu ra trong CI/CD

Một quy trình tham khảo có thể thực hiện như sau:

1. **Chọn môi trường:** pipeline nhận environment từ lựa chọn đã được bảo vệ hoặc từ nhánh/tag được quy định.
2. **Nạp nguồn biến chuẩn:** chỉ nạp tệp biến của môi trường tương ứng và các biến CI đã khai báo.
3. **Kiểm tra đầu vào:** xác nhận biến bắt buộc, kiểu dữ liệu, validation và giá trị không nằm ngoài phạm vi.
4. **Tạo plan:** chạy Terraform với phiên bản công cụ/provider đã cố định và các tham số được ghi nhận.
5. **Rà soát giá trị hiệu lực:** xem plan để phát hiện giá trị bị ghi đè, sai môi trường hoặc ID tham chiếu không đúng.
6. **Phê duyệt và apply:** áp dụng đúng saved plan đã được duyệt; nếu đầu vào hoặc state thay đổi, tạo plan mới và review lại.
7. **Xuất và bàn giao output:** xuất các output cần thiết, loại bỏ bí mật và gắn chúng với release ID.
8. **Xác minh:** bước tiếp theo kiểm tra output thuộc đúng môi trường và tài nguyên thực tế hoạt động đúng.

Ví dụ lệnh trong pipeline:

```bash
terraform init
terraform validate
terraform plan -var-file="env/production.tfvars" -out=tfplan
terraform show tfplan
```

Job apply sau phê duyệt có thể dùng:

```bash
terraform apply tfplan
terraform output -json
```

Các lệnh trên chỉ minh họa luồng; pipeline thực tế phải cấu hình backend, danh tính, quyền locking, nơi lưu saved plan và cách bảo vệ output. `terraform output -json` có thể chứa giá trị nhạy cảm, do đó không nên in toàn bộ vào log công khai. Nếu cần truyền output, hãy lưu dưới dạng artifact được bảo vệ hoặc lọc đúng trường không nhạy cảm.

## 11. Nguyên tắc duy trì giao diện đầu vào/đầu ra rõ ràng

- Mỗi thông số quan trọng có một nguồn chuẩn; tránh khai báo cùng ý nghĩa trong nhiều tệp hoặc nhiều biến.
- Chỉ dùng default cho giá trị an toàn và có ý nghĩa chung; các giá trị quyết định môi trường production nên được truyền tường minh.
- Dùng kiểu dữ liệu, validation và `nullable` để kiểm soát đầu vào.
- Chọn tệp biến theo môi trường một cách rõ ràng; rà soát thứ tự ưu tiên của các nguồn.
- Giữ child module độc lập với môi trường chạy; truyền dữ liệu qua đối số module.
- Dùng `locals` cho giá trị dẫn xuất để tránh nhiều bản sao của cùng một thông tin.
- Xem output như giao diện công khai có kiểm soát; chỉ xuất dữ liệu cần thiết.
- Không xuất secret value qua output, log hoặc artifact không được bảo vệ.
- Gắn output và artifact với môi trường, commit và release ID để tránh dùng nhầm dữ liệu cũ.
- Review giá trị hiệu lực trong plan trước khi apply.

Khi nắm rõ thứ tự ưu tiên của nguồn giá trị và thiết kế giao diện input/output có chủ đích, nhóm có thể tái sử dụng module giữa nhiều môi trường mà vẫn kiểm soát được cấu hình thực sự được áp dụng. Việc chọn một nguồn chuẩn, ghi nhận override và bảo vệ output giúp giảm lỗi do giá trị bị ghi đè ngoài ý muốn, đồng thời làm quy trình IaC dễ kiểm tra và tái tạo hơn.
