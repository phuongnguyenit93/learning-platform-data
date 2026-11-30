# Gọi module từ đường dẫn cục bộ, kho Git hoặc Registry

Terraform module giúp đóng gói các resource, data source, biến đầu vào và output thành một đơn vị có thể tái sử dụng. Một root module có thể gọi module con từ thư mục cục bộ, tải mã nguồn từ kho Git hoặc lấy một phiên bản đã phát hành trong Terraform Registry. Cách chọn nguồn ảnh hưởng đến khả năng tái sử dụng, quy trình phát hành, xác thực, tính lặp lại và cách cập nhật hạ tầng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc xây dựng module cần đi cùng quy trình quản lý phiên bản và nguồn cung cấp rõ ràng. Bài học này trình bày cú pháp `source`, cách chọn local path, Git và Registry, cách ghim phiên bản, xác thực private source và vai trò của `terraform init` khi tải module.

## Mục tiêu

Sau bài học, người học có thể:

- Khai báo module từ đường dẫn tương đối hoặc cục bộ.
- Gọi module từ kho Git bằng URL, thư mục con và `ref`.
- Gọi module từ public hoặc private Terraform Registry bằng version constraint.
- Phân biệt cách ghim phiên bản giữa Registry và Git.
- Cấu hình xác thực an toàn cho private registry và private Git repository.
- Giải thích vai trò của `terraform init`, `-upgrade` và module cache.
- Review nguồn module để bảo đảm tính lặp lại và an toàn chuỗi cung ứng.

## 1. Module block và thuộc tính source

Một module được gọi bằng block `module` trong root module hoặc trong một module khác. Thuộc tính `source` cho Terraform biết nơi lấy mã nguồn module; các thuộc tính còn lại thường truyền input variables cho module con.

Ví dụ cấu trúc:

```hcl
module "network" {
  source = "./modules/network"

  name       = var.network_name
  cidr_block = var.network_cidr
}
```

Trong ví dụ:

- `network` là tên local của module instance trong cấu hình.
- `source` chỉ thư mục chứa module con.
- `name` và `cidr_block` là input variables do module con khai báo.

Tên local `network` tạo thành một phần địa chỉ Terraform, ví dụ `module.network`. Khi module được gọi nhiều lần bằng `for_each` hoặc `count`, mỗi instance có địa chỉ riêng theo key hoặc index.

`source` phải là chuỗi tĩnh được khai báo trực tiếp trong cấu hình. Không thể ghép source từ input variable, output hoặc biểu thức runtime. Terraform cần biết nguồn module trong giai đoạn khởi tạo trước khi đánh giá resource graph.

## 2. Gọi module từ đường dẫn cục bộ

Local path phù hợp khi module nằm cùng repository hoặc được phát triển đồng thời với root module. Đường dẫn thường được viết tương đối với thư mục của module đang gọi.

Ví dụ cấu trúc thư mục:

```text
terraform-project/
├── main.tf
├── variables.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Root module gọi module con:

```hcl
module "network" {
  source = "./modules/network"

  network_name = "orders-dev"
  cidr_block   = "10.20.0.0/16"
}
```

Một số dạng đường dẫn thường dùng:

| Source | Ý nghĩa |
| --- | --- |
| `./modules/network` | Thư mục con `modules/network` bên cạnh root module. |
| `../shared/network` | Thư mục module nằm ở cấp cha, theo vị trí module gọi. |
| `./components/database` | Module cục bộ khác trong cùng repository. |

Đường dẫn cục bộ có một số đặc điểm:

- Không cần tải module từ mạng.
- Thay đổi trong source module được dùng trực tiếp ở lần plan tiếp theo.
- Không dùng thuộc tính `version` cho local path.
- Khi thay đổi chính giá trị `source`, cần chạy lại `terraform init` để Terraform cập nhật module installation metadata.
- Root module và module con thường được review, kiểm thử và phát hành cùng một repository.

Local path rất thuận tiện khi phát triển, nhưng cần cân nhắc cấu trúc repository và ranh giới tái sử dụng. Nếu module cần được nhiều repository hoặc nhóm khác nhau dùng độc lập, Registry hoặc Git source có thể phù hợp hơn.

## 3. Gọi module từ kho Git

Terraform có thể tải module từ Git repository bằng source URL có tiền tố `git::`. Có thể chỉ định repository root hoặc một thư mục con trong repository.

Ví dụ lấy module từ repository:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"

  network_name = "orders-dev"
  cidr_block   = "10.20.0.0/16"
}
```

Các phần của source:

- `git::` yêu cầu Terraform dùng cơ chế tải Git.
- `https://github.com/example-org/terraform-modules.git` là địa chỉ repository.
- `//modules/network` chỉ thư mục con chứa module bên trong repository.
- `?ref=v1.4.0` chọn Git ref, trong ví dụ là tag `v1.4.0`.

Hai dấu gạch chéo `//` phân cách repository root với đường dẫn thư mục con. Nếu module nằm ngay ở root repository, có thể bỏ phần `//subdirectory`.

### Chọn Git ref

Git source có thể dùng branch, tag hoặc commit SHA:

```hcl
# Dùng tag phát hành
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"

# Dùng branch (có thể thay đổi theo thời gian)
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"

# Dùng commit SHA cụ thể
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
```

Branch như `main` có thể trỏ tới commit mới khi repository thay đổi. Điều này làm kết quả cài đặt module khác nhau giữa hai lần init. Với môi trường production, nên dùng tag phát hành bất biến theo chính sách repository hoặc commit SHA đã được review.

Tag cũng có thể bị di chuyển nếu repository cho phép sửa tag. Nếu yêu cầu tính lặp lại cao, commit SHA là cách ghim chính xác nội dung source. Nhóm vẫn cần kiểm soát provenance và bảo vệ quyền ghi tag/branch.

### Dùng SSH cho repository riêng

Với private Git repository, có thể dùng SSH URL:

```hcl
module "network" {
  source = "git::ssh://git@github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"
}
```

Máy chạy Terraform cần có SSH key hoặc agent được cấp quyền đọc repository. Trong CI/CD, dùng deploy key hoặc danh tính máy với quyền tối thiểu. Không đặt private key, password hoặc access token trực tiếp trong URL `source` vì URL có thể xuất hiện trong cấu hình, log hoặc metadata.

## 4. Gọi module từ Terraform Registry

Terraform Registry cung cấp địa chỉ module theo namespace, tên module và provider. Khi dùng Registry, có thể chỉ định version constraint trong thuộc tính `version`.

Ví dụ:

```hcl
module "network" {
  source  = "example-org/network/aws"
  version = "~> 2.3"

  name       = "orders-dev"
  cidr_block = "10.20.0.0/16"
}
```

Địa chỉ `example-org/network/aws` gồm:

- `example-org`: namespace hoặc publisher.
- `network`: tên module.
- `aws`: provider mà module hướng tới.

`version = "~> 2.3"` là version constraint. Terraform chọn phiên bản Registry phù hợp với constraint khi chạy init. Trong ví dụ, constraint cho phép các bản vá trong nhánh `2.x` bắt đầu từ `2.3`, nhưng không tự chuyển sang `3.0`.

### Version constraint phổ biến

| Constraint | Ý nghĩa khái quát |
| --- | --- |
| `"2.3.1"` | Chọn đúng phiên bản `2.3.1`. |
| `"~> 2.3"` | Cho phép cập nhật trong nhánh tương thích `2.x`, từ `2.3` trở lên nhưng dưới `3.0`. |
| `">= 2.3, < 3.0"` | Khai báo khoảng phiên bản rõ ràng. |
| `">= 2.3"` | Chỉ đặt giới hạn dưới; phiên bản mới hơn có thể được chọn. |

Với module dùng trong production, nên đặt constraint có chủ đích và review thay đổi version. Constraint rộng có thể khiến `terraform init -upgrade` chọn phiên bản mới có thay đổi hành vi hoặc interface.

## 5. Gọi module từ private Registry

Tổ chức có thể phát hành module trong private registry, chẳng hạn HCP Terraform/Terraform Enterprise hoặc một registry tương thích. Với private registry, source thường bao gồm hostname:

```hcl
module "network" {
  source  = "app.terraform.io/example-org/network/aws"
  version = "~> 2.3"

  name       = "orders-prod"
  cidr_block = "10.40.0.0/16"
}
```

Hostname `app.terraform.io` xác định registry; namespace, module name và provider xác định module cần tải. Với private registry khác, dùng hostname và địa chỉ theo quy ước của dịch vụ đó.

Private registry cần xác thực trước khi `terraform init` tải module. Trên máy cá nhân, có thể dùng:

```bash
terraform login app.terraform.io
```

Lệnh này hỗ trợ lưu token vào CLI credentials configuration. Trong CI/CD, cấp token qua secret store hoặc biến môi trường theo cơ chế Terraform hỗ trợ, ví dụ:

```text
TF_TOKEN_app_terraform_io
```

Không ghi token vào file `.tf`, commit CLI credentials file hoặc in token ra log. Dùng token có quyền tối thiểu, giới hạn phạm vi workspace/organization nếu dịch vụ hỗ trợ và luân chuyển khi cần.

## 6. So sánh ba cách lấy module

| Tiêu chí | Local path | Git repository | Terraform Registry |
| --- | --- | --- | --- |
| Nguồn | Thư mục trong filesystem | Repository Git | Registry public/private |
| Cách ghim phiên bản | Theo commit của repository chứa root/module | `ref` là tag, branch hoặc commit | `version` constraint |
| Xác thực | Quyền truy cập filesystem | SSH key, credential helper hoặc cơ chế Git | Registry token/credentials |
| Cập nhật source | Thay đổi trực tiếp trong thư mục | Chọn ref mới hoặc cập nhật ref đang dùng | Chọn version mới trong constraint |
| Phù hợp | Phát triển cùng repository, module nội bộ nhỏ | Chia sẻ source và quy trình review Git | Phát hành module có version và catalog rõ ràng |
| Hạn chế | Phụ thuộc cấu trúc thư mục/repository | Cần quản lý ref và quyền repository | Cần quy trình publish và quản lý version |

Không có một nguồn phù hợp cho mọi tình huống. Local path tối ưu cho phát triển gần nhau; Git thuận tiện khi nhóm muốn kiểm soát source theo repository; Registry phù hợp khi cần phát hành và tiêu thụ module theo phiên bản.

## 7. Source phải tĩnh và không thể chọn bằng biến

Terraform cần xác định nguồn module trong giai đoạn init. Vì vậy, `source` phải là chuỗi literal trong module block.

Ví dụ không hợp lệ:

```hcl
variable "module_source" {
  type = string
}

module "network" {
  source = var.module_source
}
```

Không thể thay source bằng `var`, `local`, output hoặc phép nối chuỗi. Nếu cần chọn giữa hai module implementation, hãy khai báo các module block với source tĩnh và điều khiển cách sử dụng output bằng thiết kế cấu hình phù hợp, hoặc tổ chức root module riêng cho từng biến thể.

Tương tự, không thể xây source Git bằng cách ghép branch/ref từ input variable. Hãy khai báo ref cụ thể trong source để người review nhìn thấy chính xác mã nguồn được tải.

## 8. Module source và for_each

Module block có thể dùng `count` hoặc `for_each` để tạo nhiều instance từ cùng một source:

```hcl
variable "environments" {
  type = map(object({
    cidr_block = string
  }))
}

module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Mỗi instance dùng cùng source nhưng nhận input riêng. Terraform không cho mỗi phần tử trong cùng một module block chọn một source khác nhau bằng `each.value`; source vẫn là chuỗi tĩnh.

Địa chỉ module instance có dạng `module.network["dev"]` hoặc `module.network["prod"]`. Khóa `for_each` trở thành một phần identity trong state, vì vậy cần ổn định nếu muốn tránh việc Terraform xem đổi khóa là xóa instance cũ và tạo instance mới.

## 9. Vai trò của terraform init khi tải module

`terraform init` khởi tạo working directory, cài provider và tải các module cần thiết theo source trong cấu hình. Đây là bước cần thực hiện trước khi plan/apply trong một working directory mới hoặc sau khi có thay đổi về module source.

Ví dụ:

```bash
terraform init
```

Terraform lưu module đã cài trong thư mục `.terraform/modules` và metadata liên quan trong `.terraform/modules/modules.json`. Đây là dữ liệu cục bộ phục vụ working directory; không phải nguồn cấu hình chính thức để review module.

Khi thay đổi source, chẳng hạn từ local path sang Git hoặc đổi địa chỉ Registry, chạy lại `terraform init` để tải/cập nhật module installation. Khi chỉ chỉnh sửa file bên trong một local module, Terraform đọc nội dung mới ở lần plan tiếp theo; thường không cần init chỉ vì nội dung file thay đổi.

### Cập nhật module với -upgrade

Khi muốn Terraform tìm phiên bản module mới hơn phù hợp với version constraint, dùng:

```bash
terraform init -upgrade
```

`-upgrade` yêu cầu Terraform cập nhật các dependency có thể cập nhật, bao gồm provider và module theo các ràng buộc đang khai báo. Vì vậy, sau khi chạy lệnh, cần review cả thay đổi provider selection và module selection.

Với Registry, Terraform có thể chọn phiên bản module mới hơn nhưng vẫn thỏa constraint. Với Git source, ref được cấu hình quyết định commit được tải; branch ref có thể trỏ tới nội dung mới sau khi upgrade. Với commit SHA, nội dung được ghim cụ thể.

Không dùng `-upgrade` như bước vô thức trong mọi lần deploy production. Hãy thực hiện nâng cấp trong thay đổi riêng, xem lại source/version được chọn và chạy kiểm thử module trước khi triển khai.

## 10. Phân biệt module version và provider lock file

`.terraform.lock.hcl` ghi nhận lựa chọn provider và checksum của provider package. File này không phải lockfile quản lý phiên bản Terraform module.

Đối với module:

- Registry module dùng thuộc tính `version` và version constraint trong module block.
- Git module dùng `ref` trong source URL.
- Local module phụ thuộc vào nội dung trong đường dẫn đã khai báo và phiên bản repository chứa nó.
- `.terraform/modules/modules.json` lưu metadata cài đặt cục bộ, không thay thế việc ghim source/version trong cấu hình.

Do đó, khi review pull request nâng cấp module, hãy kiểm tra thay đổi `version` hoặc Git ref trong `.tf`. Không chỉ nhìn `.terraform.lock.hcl` để kết luận module không đổi.

## 11. Xác thực an toàn với nguồn riêng tư

Module private có thể nằm trong Git repository hoặc Registry riêng. Xác thực cần được cấp cho môi trường chạy Terraform, nhưng không nên trở thành một phần của source address hoặc file cấu hình.

### Với private Git

- Dùng SSH deploy key hoặc credential helper do CI/CD quản lý.
- Chỉ cấp quyền đọc repository cần thiết.
- Ưu tiên host key verification để tránh kết nối tới máy chủ giả mạo.
- Không nhúng token hoặc password trong URL `source`.
- Kiểm tra log init để bảo đảm credential không bị in ra.

### Với private Registry

- Dùng `terraform login` trên máy cá nhân hoặc credentials helper/CLI config theo hướng dẫn của dịch vụ.
- Trong CI, cấp token qua secret store và biến môi trường được Terraform hỗ trợ.
- Dùng token ngắn hạn hoặc giới hạn quyền khi có thể.
- Không commit credentials file và không truyền token qua tham số dòng lệnh dễ bị ghi log.

Nếu `terraform init` báo lỗi xác thực, kiểm tra hostname, token scope, thời hạn token, quyền truy cập namespace và cấu hình mạng trước khi thay đổi source.

## 12. Thiết kế module để có thể tái sử dụng

Nguồn module chỉ giải quyết việc lấy mã. Để module dùng được lâu dài, interface của module cần rõ ràng:

- Input variables có tên và kiểu dữ liệu cụ thể.
- Validation cho giá trị quan trọng như CIDR, tên, kích thước hoặc environment.
- Outputs công bố thông tin mà caller thực sự cần.
- Provider requirements khai báo trong module; provider configuration thường được quản lý ở root module và truyền vào child module.
- Không hard-code credentials hoặc phụ thuộc vào state của root module khác.
- README hoặc tài liệu phát hành mô tả input, output, yêu cầu provider và ví dụ gọi.

Ví dụ root module truyền provider alias cho child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name       = "orders-secondary"
  cidr_block = "10.50.0.0/16"
}
```

Child module cần khai báo provider requirement tương ứng. Việc truyền provider configuration qua `providers` map giúp root module kiểm soát credentials, region và alias mà module con sử dụng.

## 13. Review nguồn module trước khi sử dụng

Module là mã Terraform được thực thi trong quá trình plan/apply. Vì vậy, nguồn module là một phần của chuỗi cung ứng phần mềm và cần được review như source code thông thường.

Trước khi dùng module public hoặc private, hãy kiểm tra:

1. Publisher/namespace có đáng tin cậy và đúng tổ chức không?
2. Repository hoặc Registry có lịch sử phát hành và tài liệu rõ ràng không?
3. Version/ref có được ghim để tránh thay đổi bất ngờ không?
4. Module có tạo resource, IAM policy, network rule hoặc quyền truy cập ngoài dự kiến không?
5. Module có khai báo provider requirements và version constraints phù hợp không?
6. Có sử dụng external data source, provisioner hoặc script có tác động ngoài Terraform không?
7. Input/output có làm lộ secret hoặc dữ liệu nhạy cảm không?
8. Module có được kiểm thử ở môi trường phù hợp trước khi nâng cấp production không?

Đối với Git source, kiểm tra commit/tag và review diff. Đối với Registry, đọc release notes và so sánh version. Đối với local path, review thay đổi cùng repository và xác nhận module không phụ thuộc file ngoài phạm vi kiểm soát.

## 14. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Module not found` hoặc source không hợp lệ | Sai đường dẫn, địa chỉ Registry hoặc cú pháp Git | Kiểm tra `source`, hostname, namespace và phần `//subdirectory`. |
| Module source thay đổi nhưng Terraform vẫn dùng bản cũ | Chưa chạy init sau khi đổi source | Chạy `terraform init` trong đúng root module. |
| Không tải được private Git | SSH key/token thiếu quyền hoặc host key không hợp lệ | Kiểm tra credential helper, deploy key và quyền đọc repository. |
| Private Registry trả về unauthorized | Token thiếu quyền, hết hạn hoặc hostname sai | Cấp token đúng scope và kiểm tra credentials configuration. |
| Registry không tìm thấy version | Version constraint không khớp phiên bản đã publish | Kiểm tra release hiện có và điều chỉnh constraint sau khi review. |
| Git branch cho kết quả khác giữa hai lần init | Branch ref thay đổi theo commit mới | Ghim tag phát hành được bảo vệ hoặc commit SHA. |
| `version` không được chấp nhận với Git/local source | `version` dùng cho Registry module source | Dùng `ref` cho Git hoặc bỏ version với local path. |
| `terraform init -upgrade` làm provider thay đổi | Lệnh upgrade cập nhật dependency provider theo constraint | Review `.terraform.lock.hcl`, kiểm thử và tách thay đổi nâng cấp. |
| Nghĩ `.terraform.lock.hcl` khóa module | Lockfile này quản lý provider package | Ghim Registry version hoặc Git ref trong module block. |
| Source module dùng biến | Terraform cần source tĩnh trong giai đoạn init | Khai báo source literal và thiết kế module block riêng cho từng nguồn. |

## 15. Quy trình thêm hoặc nâng cấp module

Khi thêm một module mới:

1. Xác định module nằm local, Git hay Registry dựa trên mục tiêu tái sử dụng và phát hành.
2. Chọn địa chỉ source chính xác; với Git, xác định repository, thư mục con và ref.
3. Với Registry, chọn version constraint phù hợp và kiểm tra release.
4. Cấp xác thực private source qua cơ chế an toàn của máy hoặc CI/CD.
5. Khai báo module block và truyền input variables cần thiết.
6. Chạy `terraform init` để cài module.
7. Chạy `terraform validate` và `terraform plan` để kiểm tra interface và tác động.
8. Review resource/module address, provider mapping, quyền truy cập và thay đổi state.
9. Lưu source/version trong Git để các môi trường dùng cùng một định nghĩa.

Khi nâng cấp module:

1. Đọc release notes hoặc Git diff của phiên bản mới.
2. Cập nhật Registry `version` hoặc Git `ref` trong thay đổi có review.
3. Chạy `terraform init -upgrade` khi cần chọn phiên bản mới.
4. Kiểm tra thay đổi provider selection và `.terraform.lock.hcl` nếu có.
5. Chạy plan và phân tích replacement, destroy, quyền mới hoặc thay đổi output.
6. Kiểm thử trong môi trường thấp hơn trước khi triển khai production.

## 16. Bài thực hành

Tạo root module và một local child module để quan sát cách Terraform gọi module. Không cần tài khoản cloud.

Cấu trúc thư mục:

```text
module-lab/
├── main.tf
└── modules/
    └── service-info/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

Trong `modules/service-info/variables.tf`:

```hcl
variable "service_name" {
  type = string
}

variable "service_port" {
  type = number
}
```

Trong `modules/service-info/main.tf`:

```hcl
resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = var.service_port
  }
}
```

Trong `modules/service-info/outputs.tf`:

```hcl
output "service_info" {
  value = terraform_data.service.output
}
```

Trong root `main.tf`:

```hcl
module "api" {
  source = "./modules/service-info"

  service_name = "orders-api"
  service_port = 8080
}

output "api_info" {
  value = module.api.service_info
}
```

Thực hiện:

1. Chạy `terraform init`, `terraform validate` và `terraform plan`.
2. Xác định địa chỉ resource bên trong module bằng `terraform state list` sau khi apply trong thư mục lab.
3. Thay đổi input của module và quan sát plan.
4. Tạo một Git repository thử nghiệm chứa cùng module, đổi source sang Git URL với `ref` là tag hoặc commit đã tạo.
5. Thử source có thư mục con bằng cú pháp `//modules/service-info`.
6. Mô tả cách khai báo module từ private Registry và cách cấp token an toàn trong CI.
7. Giải thích sự khác nhau giữa Registry `version`, Git `ref` và local path.
8. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Không cần publish module lên Registry thật để hoàn thành bài tập. Có thể mô tả cấu hình Registry bằng ví dụ và giải thích quy trình init/authentication.

## Tự kiểm tra

- `source` trong module block có nhiệm vụ gì?
- Đường dẫn `./modules/network` được phân giải tương đối với thư mục nào?
- Cú pháp `git::...//modules/network?ref=v1.4.0` gồm những phần nào?
- Khi nào nên ghim Git source bằng commit SHA?
- Registry module address gồm những thành phần nào?
- `version` khác `ref` ra sao và dùng với loại source nào?
- Vì sao `source` phải là chuỗi tĩnh?
- Khi nào cần chạy `terraform init` và khi nào dùng `-upgrade`?
- `.terraform.lock.hcl` có khóa phiên bản module không?
- Cần bảo vệ credentials thế nào khi tải private Git hoặc private Registry?
