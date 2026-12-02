# Quản lý phiên bản, nguồn lấy và tính tương thích của module

Module giúp đóng gói một phần hạ tầng thành đơn vị có thể gọi lại. Một nhóm có thể xây dựng module mạng dùng chung cho nhiều ứng dụng, module cơ sở dữ liệu theo tiêu chuẩn bảo mật của tổ chức hoặc module triển khai dịch vụ với cấu hình giám sát mặc định. Khi nhiều dự án cùng sử dụng module, việc thay đổi module có thể ảnh hưởng đến nhiều môi trường và nhóm vận hành.

Để tái sử dụng an toàn, cần kiểm soát ba khía cạnh: **nguồn lấy module** (mã đến từ đâu và có đáng tin cậy không), **phiên bản module** (đang sử dụng chính xác bản nào và cập nhật ra sao), và **tính tương thích** (bản mới có giữ được hợp đồng mà bên gọi đang sử dụng không). Ba khía cạnh này cần được quản lý cùng với phiên bản Terraform, provider, đầu vào, đầu ra và state.

Bài viết sử dụng Terraform làm ví dụ. Các công cụ IaC khác có cơ chế đóng gói, phân phối và tương thích riêng; cần áp dụng nguyên tắc quản lý nguồn và phiên bản theo tài liệu của công cụ tương ứng.

## Vì sao module cần được quản lý như một phụ thuộc?

Khi cấu hình gọi một module, kết quả triển khai phụ thuộc vào nội dung module được tải về. Nếu nguồn module trỏ tới một nhánh Git đang thay đổi, hai lần chạy cùng một cấu hình có thể tải hai nội dung khác nhau. Nếu module mới đổi kiểu biến, tên output hoặc cách tạo tài nguyên, cấu hình gọi có thể lỗi hoặc tạo ra kế hoạch thay đổi lớn.

Ví dụ, nhiều nhóm sử dụng module mạng để tạo VPC. Một bản cập nhật có thể sửa lỗi tag, bổ sung output subnet hoặc đổi cách đặt tên tài nguyên. Những thay đổi này có thể hữu ích, nhưng cũng có thể ảnh hưởng đến địa chỉ tài nguyên trong state, quyền truy cập, chi phí và các module tiêu thụ.

Vì vậy, module cần được xem như một phụ thuộc phần mềm: xác định nguồn, ghim phiên bản, đọc thay đổi, kiểm thử tương thích và triển khai nâng cấp có kiểm soát.

## Các nguồn lấy module trong Terraform

Terraform hỗ trợ nhiều cách lấy module. Mỗi cách phù hợp với một phạm vi sử dụng và mức kiểm soát khác nhau.

### Module từ Terraform Registry

Registry là nguồn phân phối module có cấu trúc, cung cấp namespace, tên module, provider và các phiên bản đã phát hành. Ví dụ:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"

  name = "catalog-prod"
  cidr = "10.40.0.0/16"
}
```

`source` xác định module trên Registry; `version` giới hạn các phiên bản module được phép chọn. Trong ví dụ, `~> 5.0` cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc version constraint của Terraform. Các biến `name`, `cidr` là đầu vào riêng của module và cần phù hợp với giao diện mà phiên bản đó công bố.

Tổ chức có thể dùng public Registry hoặc private Registry để phân phối module nội bộ. Private Registry giúp tập trung quyền xuất bản, khám phá và quản lý phiên bản; tuy nhiên, quyền truy cập Registry và quyền truy cập hạ tầng khi apply là hai vấn đề riêng.

### Module từ Git

Module có thể lấy trực tiếp từ repository Git. Có thể chỉ rõ thư mục con bằng cú pháp `//` và chọn một tag, branch hoặc commit bằng tham số `ref`:

```hcl
module "network" {
  source = "git::https://github.com/acme/terraform-modules.git//modules/network?ref=v2.4.1"

  environment = var.environment
  region      = var.region
}
```

Trong ví dụ, Terraform lấy module trong thư mục `modules/network` tại ref `v2.4.1`. Với nguồn Git, không khai báo thuộc tính `version` như module Registry; việc chọn phiên bản được thực hiện qua `ref`.

Các loại ref có độ ổn định khác nhau:

- **Branch** như `main` hoặc `develop` thường thay đổi theo commit mới. Hai lần khởi tạo ở hai thời điểm có thể tải nội dung khác nhau.
- **Tag phát hành** như `v2.4.1` dễ đọc và phù hợp với quy ước phát hành. Repository nên bảo vệ tag để tránh di chuyển hoặc ghi đè tag đã phát hành.
- **Commit SHA** xác định chính xác một commit và phù hợp khi cần nguồn bất biến. Đổi commit cần được review như một lần nâng cấp phụ thuộc.

Với môi trường quan trọng, nên dùng tag được bảo vệ hoặc commit SHA đã được kiểm tra. Tránh để pipeline production lấy module từ nhánh phát triển đang thay đổi.

### Module từ đường dẫn cục bộ

Đường dẫn cục bộ phù hợp khi module nằm trong cùng repository hoặc đang được phát triển đồng thời với cấu hình gọi:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  region      = var.region
}
```

Nguồn cục bộ tiện cho việc phát triển và refactor nhiều module trong một thay đổi. Tuy nhiên, đường dẫn không có thuộc tính `version`; nội dung được lấy từ working tree tại thời điểm chạy. Muốn tái lập, cần quản lý cả repository bằng Git, chạy trên commit xác định và review thay đổi trong module cùng cấu hình gọi.

### Nguồn lưu trữ hoặc gói module

Terraform cũng có thể lấy module từ một số nguồn hỗ trợ khác, chẳng hạn gói archive qua URL hoặc hệ thống lưu trữ được hỗ trợ. Khi dùng nguồn dạng archive, cần xác định URL, phiên bản gói, quyền truy cập và cách bảo đảm nội dung không bị thay đổi ngoài ý muốn. Không dùng một URL tải về luôn trả bản mới nhất cho quy trình cần tái lập.

### So sánh các nguồn

| Nguồn | Cách chọn nội dung | Điểm phù hợp | Điều cần kiểm soát |
| --- | --- | --- | --- |
| Public/Private Registry | Thuộc tính `version` | Module phát hành theo phiên bản, có giao diện và tài liệu rõ | Namespace, quyền truy cập, version constraint và lịch sử phát hành |
| Git | `ref` là tag, branch hoặc commit | Module nội bộ, phát triển theo repository hoặc cần chọn commit cụ thể | Quyền repository, tính bất biến của ref, nguồn phụ thuộc và review commit |
| Local path | Nội dung tại đường dẫn trong working tree | Monorepo hoặc phát triển module cùng cấu hình gọi | Commit repository, đường dẫn, thay đổi chưa commit và tính tái lập |
| Archive/package | Phiên bản hoặc URL gói | Phân phối module đã đóng gói | Nguồn tải, tính toàn vẹn, quyền truy cập và quy trình phát hành |

## Chọn và ghim phiên bản module

### Semantic Versioning

Module thường sử dụng quy ước Semantic Versioning (SemVer) với dạng `MAJOR.MINOR.PATCH`, ví dụ `2.4.1`:

- **MAJOR** tăng khi có thay đổi không tương thích với hợp đồng cũ.
- **MINOR** tăng khi bổ sung khả năng tương thích ngược.
- **PATCH** tăng khi sửa lỗi hoặc cải thiện không làm thay đổi hợp đồng theo cách phá vỡ tương thích.

SemVer là quy ước giúp người dùng hiểu ý định của bản phát hành. Nó chỉ đáng tin khi nhóm duy trì quy tắc nhất quán và kiểm thử thay đổi. Một bản phát hành tăng PATCH nhưng đổi tên output hoặc thay thế tài nguyên ngoài dự kiến vẫn là thay đổi phá vỡ, dù con số phiên bản nói điều ngược lại.

### Version constraint cho module Registry

Terraform cho phép dùng version constraint để giới hạn các bản Registry có thể được chọn:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"
}
```

Constraint `= 5.8.1` yêu cầu đúng phiên bản đó. Một số constraint thường gặp:

| Constraint | Ý nghĩa khái quát |
| --- | --- |
| `= 2.4.1` | Chỉ chấp nhận đúng phiên bản 2.4.1 |
| `>= 2.4.0` | Chấp nhận 2.4.0 trở lên nếu thỏa các constraint khác |
| `~> 2.4` | Chấp nhận các phiên bản từ 2.4.0 đến trước 3.0.0 |
| `~> 2.4.1` | Chấp nhận các phiên bản từ 2.4.1 đến trước 2.5.0 |

Constraint càng rộng thì Terraform càng có nhiều lựa chọn khi khởi tạo hoặc nâng cấp. Với môi trường production, nên chọn phạm vi có chủ đích, tránh cho phép một major mới được đưa vào chỉ vì nó thỏa điều kiện quá rộng.

### Pin Git bằng ref bất biến

Đối với Git, có thể ghim commit:

```hcl
module "network" {
  source = "git::https://github.com/acme/terraform-modules.git//modules/network?ref=8f3b2a1c9d4e6f7081a2b3c4d5e6f7081a2b3c4d"
}
```

Commit SHA giúp xác định nội dung cụ thể hơn branch. Tag phát hành dễ nhận biết và thuận tiện khi trao đổi, nhưng cần bảo vệ tag trong repository để đảm bảo tag đã phát hành không bị di chuyển.

Không nên dùng branch mặc định làm nguồn duy nhất cho môi trường quan trọng. Nếu cần theo dõi branch để phát triển, hãy tách cấu hình thử nghiệm khỏi cấu hình triển khai production và ghi nhận commit thực tế được kiểm tra.

### Nâng cấp module có chủ đích

`terraform init` khởi tạo thư mục làm việc và tải module theo cấu hình nguồn cùng constraint. Khi muốn tìm các phiên bản mới hơn trong phạm vi constraint, có thể dùng:

```bash
terraform init -upgrade
```

Lệnh này có thể cập nhật module và provider trong phạm vi cho phép. Vì vậy, cần xem xét thay đổi của các phụ thuộc sau khi chạy, kiểm tra diff cấu hình hoặc metadata cài đặt, rồi tạo plan để hiểu tác động trước khi apply. Không nên chạy `init -upgrade` trong pipeline production mà không có bước review thay đổi phụ thuộc.

Một điểm dễ nhầm: `.terraform.lock.hcl` khóa lựa chọn phiên bản provider và checksum gói provider; nó không phải lockfile khóa phiên bản module Registry hoặc Git. Phiên bản module cần được kiểm soát qua thuộc tính `version` đối với Registry, `ref` đối với Git, hoặc commit của repository đối với nguồn local.

## Quản lý phiên bản Terraform và provider cùng module

Module không hoạt động độc lập với Terraform CLI và provider. Một module có thể dùng cú pháp chỉ có ở phiên bản Terraform mới hơn hoặc yêu cầu một thuộc tính provider chưa có trong phiên bản provider cũ.

### Ràng buộc phiên bản Terraform

Module có thể khai báo phiên bản Terraform tối thiểu cần thiết:

```hcl
terraform {
  required_version = ">= 1.6.0"
}
```

Root module và các module con đều có thể khai báo `required_version`. Các ràng buộc phải tương thích với nhau; Terraform CLI thực tế phải thỏa tất cả ràng buộc trong cấu hình được tải.

### Ràng buộc provider

Module cần khai báo provider source address và ràng buộc phiên bản phù hợp với tính năng nó sử dụng:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.30.0"
    }
  }
}
```

Module con nên nêu phiên bản tối thiểu mà nó cần. Root module thường chịu trách nhiệm chọn phiên bản provider cụ thể phù hợp với tất cả module được gọi, đồng thời quản lý `.terraform.lock.hcl` để cố định lựa chọn đã được kiểm tra.

Ví dụ root module giới hạn provider trong phạm vi tương thích:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.30"
    }
  }
}
```

Nếu module A yêu cầu `>= 5.30.0` và module B yêu cầu `>= 5.50.0`, root module cần chọn phiên bản đáp ứng cả hai cùng constraint của chính nó. Nếu không tồn tại phiên bản giao nhau, `terraform init` sẽ báo xung đột; không nên sửa bằng cách xóa constraint một cách tùy tiện.

### Provider configuration được truyền từ root

Module con thường khai báo provider requirement, còn provider configuration như region, credential và role nên được thiết lập ở root module rồi truyền xuống. Cách này giúp root kiểm soát tài khoản và vùng triển khai, đồng thời module con tái sử dụng được ở nhiều môi trường.

```hcl
provider "aws" {
  region = var.region
}

module "network" {
  source = "./modules/network"

  providers = {
    aws = aws
  }
}
```

Với provider alias, module con cần khai báo `configuration_aliases` trong `required_providers` nếu nó yêu cầu cấu hình alias từ bên gọi. Không nên để module con tự tạo credential tĩnh hoặc giả định tài khoản đích cố định trong mã nguồn.

## Tính tương thích của giao diện module

Một module tái sử dụng có hai phần giao diện chính: input mà bên gọi truyền vào và output mà module công bố. Thay đổi một trong hai phần có thể ảnh hưởng đến tất cả bên tiêu thụ.

### Thay đổi input

Các thay đổi input có thể có mức độ ảnh hưởng khác nhau:

| Thay đổi | Khả năng tương thích | Lý do |
| --- | --- | --- |
| Thêm biến tùy chọn có default hợp lý | Thường tương thích ngược | Bên gọi cũ vẫn có thể chạy mà không truyền biến mới |
| Thêm biến bắt buộc không có default | Không tương thích | Bên gọi cũ thiếu giá trị đầu vào |
| Đổi tên biến | Không tương thích | Cấu hình gọi vẫn truyền tên cũ và bị lỗi |
| Đổi kiểu biến | Có thể không tương thích | Giá trị cũ có thể không chuyển đổi được hoặc thay đổi ý nghĩa |
| Thu hẹp validation | Có thể không tương thích | Một số giá trị trước đây hợp lệ bị từ chối |
| Đổi default | Có thể làm thay đổi hành vi | Bên gọi không truyền biến sẽ nhận cấu hình khác |

Đặc biệt, đổi giá trị mặc định đôi khi tạo ra thay đổi hạ tầng dù mã gọi không thay đổi. Vì vậy, default là một phần hành vi công khai của module và cần được review như thay đổi hợp đồng.

### Thay đổi output

Đổi tên hoặc kiểu output có thể làm module tiêu thụ lỗi khi validate hoặc plan. Thay đổi ý nghĩa mà vẫn giữ tên và kiểu có thể nguy hiểm hơn vì cấu hình vẫn hợp lệ nhưng nhận dữ liệu khác với kỳ vọng.

Nếu cần thay output, nên công bố output mới song song, cập nhật các bên tiêu thụ, kiểm thử tích hợp rồi mới loại bỏ output cũ trong một major release. Mô tả output nên nói rõ giá trị thuộc môi trường, vùng, tài khoản nào và vòng đời của nó.

### Thay đổi tài nguyên nội bộ và địa chỉ state

Refactor module có thể thay đổi địa chỉ tài nguyên Terraform, ngay cả khi input/output không đổi. Ví dụ, chuyển `aws_subnet.private` sang module con hoặc đổi tên resource block có thể khiến Terraform nghĩ rằng một tài nguyên cũ bị xóa và tài nguyên mới được tạo.

Khi thay đổi địa chỉ quản lý, cần xem xét `moved` block hoặc quy trình `terraform state mv` phù hợp để giữ liên kết giữa địa chỉ cũ và mới. Việc dùng `moved` block cần được kiểm thử trên state thử nghiệm và xem kỹ plan; không được giả định mọi refactor đều tự động giữ nguyên tài nguyên.

## Quy trình nâng cấp module an toàn

Nâng cấp module là một thay đổi IaC có thể tác động đến hạ tầng đang chạy. Quy trình nên bao gồm kiểm tra nguồn, tương thích và kế hoạch thay đổi.

1. **Xác định lý do nâng cấp:** sửa lỗi, vá bảo mật, cần tính năng mới hoặc đáp ứng phiên bản Terraform/provider mới.
2. **Đọc release notes và diff:** xác định thay đổi input/output, tài nguyên, default, provider requirement và hành vi mặc định.
3. **Kiểm tra nguồn và phiên bản:** xác nhận Registry/repository tin cậy, tag hoặc commit đúng, và phạm vi version constraint.
4. **Cập nhật phụ thuộc trong nhánh riêng:** thay đổi `version` hoặc `ref`, không thay đổi nhiều thành phần không liên quan trong cùng một lần review.
5. **Khởi tạo lại có kiểm soát:** chạy `terraform init` hoặc `terraform init -upgrade` theo mục tiêu, xem các phụ thuộc đã chọn.
6. **Chạy kiểm tra tĩnh:** `terraform fmt`, `terraform validate` và các kiểm tra chính sách của dự án.
7. **Tạo plan:** xem tài nguyên nào được tạo, cập nhật, thay thế hoặc hủy; chú ý default và địa chỉ state.
8. **Kiểm thử môi trường thấp hơn:** áp dụng trên dev hoặc staging, kiểm tra đầu ra và hành vi dịch vụ.
9. **Triển khai theo phê duyệt:** áp dụng production bằng plan đã được review và đúng ngữ cảnh thực thi.
10. **Xác minh sau nâng cấp:** kiểm tra tài nguyên thực tế, output, log, drift và plan tiếp theo.

Không chỉ kiểm tra rằng `terraform init` và `terraform validate` thành công. Hai bước đó không chứng minh module mới sẽ giữ nguyên hành vi hạ tầng hoặc không thay thế tài nguyên. Plan và kiểm thử trong môi trường phù hợp mới cho thấy tác động vận hành.

## Kiểm thử module trước khi phát hành

Module dùng chung nên có kiểm thử lặp lại được. Một số lớp kiểm thử thường dùng:

### Kiểm tra cấu trúc và cú pháp

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

Các bước này phát hiện lỗi định dạng, cú pháp, kiểu dữ liệu và một số lỗi cấu hình. Chúng không thay thế kiểm thử triển khai trên provider thật hoặc môi trường tích hợp.

### Kiểm thử ví dụ sử dụng

Module nên có thư mục ví dụ minh họa cách gọi với các đầu vào điển hình. Có thể kiểm tra ít nhất trường hợp mặc định, cấu hình tối thiểu và một trường hợp tùy chỉnh. Ví dụ cần được duy trì cùng module để tránh tài liệu và giao diện thực tế lệch nhau.

### Kiểm thử tương thích

Khi phát hành bản mới, chạy các cấu hình tiêu thụ đại diện đang dùng phiên bản trước. Kiểm tra:

- Input cũ còn hợp lệ hay không.
- Output cũ giữ nguyên tên, kiểu và ý nghĩa không.
- Phiên bản Terraform/provider trong dải hỗ trợ có hoạt động không.
- Các địa chỉ resource và state có giữ được liên kết không.
- Plan có tạo thay thế hoặc xóa ngoài dự kiến không.

### Kiểm thử hành vi hạ tầng

Với module quan trọng, triển khai vào tài khoản hoặc project kiểm thử, xác minh tài nguyên, quyền, mạng, log, backup và hành vi xóa. Cần có quy trình dọn dẹp sau test và kiểm tra rằng tài nguyên thử nghiệm đã được thu hồi.

### Kiểm thử bảo mật và nguồn cung ứng

Kiểm tra repository nguồn, người có quyền phát hành, dependency được gọi từ module, secret vô tình bị commit và quyền mà module yêu cầu. Module không nên âm thầm tạo role quyền rộng, mở cổng mạng hoặc công bố bí mật mà không được mô tả và review.

## Phát hành và phân phối module nội bộ

Khi tổ chức có nhiều nhóm, private Registry hoặc repository module được quản lý tập trung giúp chuẩn hóa nguồn dùng chung. Một quy trình phát hành có thể gồm:

```text
Pull Request thay đổi module
          |
          v
Format / Validate / Policy checks
          |
          v
Test examples và integration
          |
          v
Review thay đổi input/output và state
          |
          v
Merge và tạo tag phiên bản
          |
          v
Publish vào Registry nội bộ
          |
          v
Thông báo release notes và hướng dẫn nâng cấp
```

Tag phát hành chỉ nên được tạo sau khi các kiểm tra đã hoàn tất. Quyền publish cần giới hạn cho người hoặc pipeline được giao trách nhiệm. Release notes cần ghi rõ thay đổi tương thích, yêu cầu phiên bản Terraform/provider, cách chuyển đổi và các hành động có thể thay thế tài nguyên.

Với module dùng qua Git, có thể bảo vệ nhánh chính, yêu cầu review, ký hoặc xác minh tag theo quy trình của tổ chức và ghim commit ở bên tiêu thụ. Với Registry nội bộ, cần quản lý namespace, quyền publish, quyền tải và chính sách lưu trữ phiên bản.

## Ví dụ: gọi module Registry với phiên bản và provider được kiểm soát

Ví dụ root module dưới đây minh họa việc chọn module mạng từ Registry, giới hạn phiên bản và cấu hình provider tại nơi gọi:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.30"
    }
  }
}

provider "aws" {
  region = var.region
}

module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"

  name = "${var.project_name}-${var.environment}"
  cidr = var.vpc_cidr

  azs             = var.availability_zones
  private_subnets = var.private_subnet_cidrs
  public_subnets  = var.public_subnet_cidrs
}

output "vpc_id" {
  description = "ID VPC được module mạng công bố"
  value       = module.network.vpc_id
}
```

Ví dụ giả định phiên bản module được chọn hỗ trợ các biến đầu vào và output nêu trên; khi sử dụng thực tế, phải kiểm tra tài liệu đúng phiên bản Registry đã ghim. Root module chịu trách nhiệm cấu hình provider và phiên bản provider. `.terraform.lock.hcl` được commit để giữ lựa chọn provider đã kiểm tra; version constraint của module vẫn được quản lý trong khối `module`.

Khi muốn nâng cấp module trong phạm vi 5.x, nhóm có thể chạy `terraform init -upgrade` trong nhánh nâng cấp, sau đó đọc thay đổi được tải và tạo plan. Nếu module phát hành phiên bản 6.x với thay đổi không tương thích, constraint `~> 5.0` không tự cho phép chuyển sang major mới; nhóm cần chủ động cập nhật constraint, đọc hướng dẫn migration và kiểm thử lại.

## Checklist quản lý module tái sử dụng

Trước khi đưa module vào sử dụng hoặc nâng cấp, hãy kiểm tra:

- Nguồn module có đáng tin cậy, có chủ sở hữu và có quyền truy cập rõ ràng không?
- Đang dùng Registry, Git, local path hay archive; cách chọn phiên bản có phù hợp không?
- Có ghim phiên bản Registry hoặc tag/commit Git ổn định không?
- Có tránh dùng branch thay đổi liên tục cho môi trường quan trọng không?
- SemVer có phản ánh đúng mức độ tương thích của thay đổi không?
- `required_version` và provider constraints có tương thích với root module không?
- `.terraform.lock.hcl` đã được quản lý cho provider và có hiểu rõ rằng nó không khóa module không?
- Input, output, default, validation và ý nghĩa hợp đồng có giữ tương thích không?
- Refactor có làm thay đổi địa chỉ resource trong state không; có cần `moved` block hoặc migration không?
- Release notes, ví dụ và hướng dẫn nâng cấp có được cập nhật không?
- Module đã qua format, validate, kiểm thử tích hợp và kiểm tra bảo mật chưa?
- Plan có tạo, thay thế hoặc xóa tài nguyên ngoài dự kiến không?
- Nâng cấp production có được review, phê duyệt và xác minh sau apply không?

Quản lý nguồn lấy, phiên bản và tính tương thích giúp module trở thành phụ thuộc có thể tin cậy. Khi mỗi module có nguồn rõ ràng, phiên bản được ghim, hợp đồng được duy trì và thay đổi được kiểm thử trước khi nâng cấp, các nhóm có thể tái sử dụng cấu hình mà vẫn kiểm soát được tác động lên state, tài nguyên và quy trình CI/CD.
