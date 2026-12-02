# Lựa chọn ràng buộc phiên bản provider và module theo mức tương thích

## 1. Vì sao phải quản lý phiên bản dependency?

Một cấu hình Terraform không chỉ phụ thuộc vào các tệp HCL. Nó còn phụ thuộc vào phiên bản Terraform CLI, provider plugin và các module được gọi. Những dependency này ảnh hưởng trực tiếp đến cách Terraform phân tích cấu hình, đọc schema, gọi API và lập kế hoạch thay đổi hạ tầng.

Nếu không giới hạn phiên bản, hai lần triển khai từ cùng một repository có thể tải các dependency khác nhau. Một provider mới có thể thay đổi schema, loại bỏ thuộc tính cũ hoặc điều chỉnh hành vi resource. Một module mới có thể thay đổi default, input/output hoặc cách tạo resource. Những khác biệt này có thể khiến plan thay đổi hoặc làm cấu hình không còn tương thích.

Ràng buộc phiên bản giúp xác định tập phiên bản được phép sử dụng. Terraform chọn một phiên bản thỏa mãn các ràng buộc và, với provider, ghi nhận lựa chọn cụ thể trong lock file. Với module, người gọi khai báo version constraint cho module Registry hoặc pin Git source bằng ref phù hợp.

Mục tiêu không phải lúc nào cũng dùng phiên bản mới nhất. Mục tiêu là chọn phiên bản đã được kiểm tra, tương thích với cấu hình và có thể tái tạo giữa các môi trường.

Bài này tập trung vào cách:

- Phân biệt phiên bản Terraform CLI, provider và module.
- Đọc và viết các toán tử version constraint.
- Kết hợp ràng buộc của root module và child module.
- Hiểu vai trò của `.terraform.lock.hcl`.
- Chọn phiên bản module từ Registry hoặc Git.
- Đánh giá mức tương thích và nâng cấp có kiểm soát.
- Tránh những cấu hình quá rộng hoặc quá chặt.

## 2. Ba lớp phiên bản cần quản lý

Một dự án Terraform thường có ít nhất ba lớp phiên bản độc lập:

| Thành phần | Khai báo hoặc quản lý ở đâu | Mục đích |
|---|---|---|
| Terraform CLI | `terraform.required_version` | Giới hạn phiên bản CLI có thể chạy cấu hình |
| Provider | `terraform.required_providers` và `.terraform.lock.hcl` | Chọn plugin giao tiếp với API của nền tảng |
| Module | Block `module` với `source` và `version` hoặc Git `ref` | Chọn mã HCL tái sử dụng được tải vào root module |

Ví dụ một root module:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}

module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"
}
~~~

Trong ví dụ:

- Terraform CLI phải nằm trong khoảng đã khai báo.
- AWS provider phải thỏa mãn ràng buộc provider.
- Module Registry phải có phiên bản thuộc khoảng `~> 1.4`.
- Phiên bản provider được chọn cụ thể được ghi trong lock file.
- Phiên bản module được chọn từ Registry theo version constraint và được lưu trong dữ liệu cài đặt module của Terraform.

Không nhầm `required_version` với phiên bản provider. Một cấu hình có thể yêu cầu Terraform CLI 1.6 trở lên nhưng vẫn dùng AWS provider 5.x. Hai ràng buộc giải quyết hai lớp tương thích khác nhau.

## 3. Cách đọc version constraint

Terraform dùng cú pháp version constraint để mô tả tập phiên bản hợp lệ. Phiên bản thường theo dạng major, minor và patch:

~~~text
MAJOR.MINOR.PATCH
5.42.0
1.6.3
2.0.0
~~~

Một số toán tử thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Chỉ chấp nhận phiên bản bằng giá trị chỉ định | `= 5.42.0` |
| `!=` | Loại trừ một phiên bản | `!= 5.41.0` |
| `>` | Lớn hơn phiên bản chỉ định | `> 5.40.0` |
| `>=` | Lớn hơn hoặc bằng | `>= 5.40.0` |
| `<` | Nhỏ hơn | `< 6.0.0` |
| `<=` | Nhỏ hơn hoặc bằng | `<= 5.99.0` |
| `~>` | Pessimistic constraint, giới hạn nâng cấp theo phần phiên bản đã nêu | `~> 5.40` |

Có thể kết hợp nhiều điều kiện bằng dấu phẩy. Một phiên bản chỉ hợp lệ khi thỏa mãn tất cả điều kiện.

Ví dụ:

~~~hcl
version = ">= 5.40.0, < 6.0.0"
~~~

Ràng buộc này cho phép các phiên bản từ 5.40.0 trở lên nhưng không nhận 6.0.0 hoặc mới hơn.

Ràng buộc:

~~~hcl
version = ">= 5.40.0, != 5.42.1, < 6.0.0"
~~~

cho phép các phiên bản trong khoảng, ngoại trừ đúng phiên bản 5.42.1.

Ràng buộc càng rộng thì có nhiều phiên bản có thể được chọn. Ràng buộc càng hẹp thì khả năng kiểm soát càng cao, nhưng có thể khiến module khó tái sử dụng hoặc không nhận được bản sửa lỗi cần thiết.

## 4. Hiểu chính xác toán tử pessimistic ~>

Toán tử `~>` thường gây nhầm lẫn vì giới hạn trên phụ thuộc số thành phần phiên bản được viết.

| Constraint | Khoảng phiên bản tương đương |
|---|---|
| `~> 5.0` | `>= 5.0.0, < 6.0.0` |
| `~> 5.0.0` | `>= 5.0.0, < 5.1.0` |
| `~> 5.2.3` | `>= 5.2.3, < 5.3.0` |
| `~> 1.4` | `>= 1.4.0, < 2.0.0` |
| `~> 1.4.2` | `>= 1.4.2, < 1.5.0` |

Ví dụ, `~> 5.0` cho phép Terraform chọn các bản 5.x tương thích theo constraint, bao gồm 5.1, 5.2 hoặc 5.9 nếu có. Trong khi đó, `~> 5.0.0` giới hạn ở nhánh 5.0.x.

Hãy chọn số thành phần phù hợp với mức độ nâng cấp muốn cho phép:

- Dùng `~> 5.0` nếu chấp nhận các minor release trong major 5.
- Dùng `~> 5.0.0` nếu muốn giữ trong minor 5.0 và chỉ nhận patch release.
- Dùng `= 5.0.2` nếu cần một phiên bản cụ thể, thường để điều tra hoặc tái tạo một môi trường có kiểm soát.

Không nên chọn `~>` chỉ dựa trên cảm giác rằng nó có nghĩa “chỉ nâng patch”. Hãy đọc chính xác giới hạn trên trước khi đưa vào cấu hình.

## 5. Ràng buộc phiên bản Terraform CLI

Phiên bản Terraform CLI được khai báo bằng `required_version` trong block `terraform`:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

Ràng buộc này được kiểm tra khi Terraform chạy cấu hình. Nếu CLI hiện tại không thỏa mãn, Terraform báo lỗi và yêu cầu dùng phiên bản phù hợp.

Có thể dùng ràng buộc chặt hơn:

~~~hcl
terraform {
  required_version = "~> 1.6.0"
}
~~~

Constraint trên giới hạn CLI trong nhánh 1.6.x. Điều này có thể phù hợp khi tổ chức chỉ kiểm thử module trên một minor release cụ thể, nhưng cũng làm người dùng khó dùng các bản minor mới hơn.

Với module tái sử dụng, nên đặt minimum version dựa trên tính năng Terraform thực sự sử dụng. Root module hoặc pipeline của tổ chức có thể đặt phạm vi hẹp hơn để kiểm soát môi trường triển khai.

Ví dụ, nếu module dùng tính năng chỉ có từ một phiên bản Terraform nhất định, constraint nên phản ánh minimum đó. Không nên đặt minimum quá thấp khiến người dùng gặp lỗi cú pháp, nhưng cũng không nên đặt minimum cao tùy tiện làm giảm khả năng tái sử dụng.

`required_version` không cài đặt Terraform CLI và cũng không tự động nâng cấp binary. Công cụ quản lý phiên bản CLI hoặc pipeline cần đảm bảo runner thực sự dùng phiên bản nằm trong khoảng.

## 6. Khai báo provider source và version

Provider được khai báo trong `required_providers` của block `terraform`:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

Trong đó:

- `aws` là local name mà cấu hình HCL sử dụng.
- `source` xác định địa chỉ provider, gồm namespace và tên provider.
- `version` xác định các phiên bản được chấp nhận.

Nên khai báo `source` rõ ràng để tránh nhầm provider cùng local name nhưng đến từ namespace khác. Với provider cộng đồng hoặc nội bộ, source address càng quan trọng vì tên ngắn không đủ để xác định nguồn phát hành.

Block `provider` dùng để cấu hình region, endpoint, profile hoặc các thiết lập runtime. Nó không phải nơi khai báo version constraint.

Ví dụ:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Không đặt `version` bên trong block `provider` theo cú pháp cũ. Ràng buộc phiên bản nằm trong `required_providers`.

## 7. Kết hợp ràng buộc provider từ nhiều module

Một root module có thể gọi nhiều child module. Mỗi module có thể khai báo yêu cầu provider riêng trong `required_providers`.

Terraform kết hợp các ràng buộc của provider cùng source address để tìm phiên bản thỏa mãn tất cả yêu cầu.

Ví dụ:

Root module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

Child module A:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.30.0"
    }
  }
}
~~~

Child module B:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.50.0, < 6.0.0"
    }
  }
}
~~~

Tập phiên bản hợp lệ phải thỏa mãn cả ba ràng buộc. Trong ví dụ này, giao của các điều kiện là:

~~~text
>= 5.50.0, < 6.0.0
~~~

Nếu một module yêu cầu `< 5.0.0` trong khi module khác yêu cầu `>= 5.40.0`, không có phiên bản nào thỏa mãn đồng thời. `terraform init` sẽ báo lỗi giải quyết dependency.

Đây là lý do module tái sử dụng nên tránh ràng buộc provider quá chặt nếu không có lý do tương thích cụ thể. Module thường khai báo minimum version cần thiết; root module kiểm soát thêm upper bound theo chính sách môi trường.

## 8. Provider lock file .terraform.lock.hcl

Khi chạy `terraform init`, Terraform lựa chọn phiên bản provider thỏa mãn các constraints và ghi nhận lựa chọn trong `.terraform.lock.hcl`.

Lock file thường chứa:

- Provider source address.
- Phiên bản provider đã chọn.
- Các checksum package dùng để xác minh tính toàn vẹn.
- Thông tin checksum cho các nền tảng mà lock file đã biết.

Ví dụ rút gọn:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.42.0"
  constraints = ">= 5.40.0, < 6.0.0"
  hashes = [
    "h1:example-checksum"
  ]
}
~~~

Đây là ví dụ minh họa cấu trúc, không phải checksum hợp lệ để dùng trong dự án.

Lock file giúp các lần init tiếp theo sử dụng cùng provider version đã được chọn, miễn là phiên bản đó vẫn thỏa mãn constraints. Checksum giúp Terraform xác minh package provider tải về phù hợp với nội dung đã được ghi nhận.

Nên commit `.terraform.lock.hcl` của root module vào version control để các thành viên và CI/CD có cùng provider selection. Không chỉnh sửa checksum thủ công.

### Lock file không thay thế version constraint

Hai cơ chế có vai trò khác nhau:

- Version constraint xác định tập phiên bản được phép.
- Lock file ghi nhận phiên bản cụ thể đã được chọn trong dự án.

Nếu constraint thay đổi và phiên bản đã khóa không còn hợp lệ, Terraform cần chọn phiên bản khác khi init. Nếu chỉ muốn giữ provider version đã khóa, không dùng `-upgrade` một cách không cần thiết.

## 9. Nâng cấp provider có kiểm soát

Lệnh:

~~~bash
terraform init -upgrade
~~~

yêu cầu Terraform xem xét các phiên bản mới hơn thỏa mãn constraints cho provider và cập nhật lựa chọn dependency tương ứng. Lệnh này có thể thay đổi `.terraform.lock.hcl` và module được tải khi có module source phù hợp.

Một quy trình nâng cấp provider an toàn:

1. Đọc release notes của provider.
2. Xác định phiên bản mới có nằm trong constraint không.
3. Tạo branch hoặc thay đổi riêng cho nâng cấp.
4. Chạy `terraform init -upgrade`.
5. Review thay đổi trong `.terraform.lock.hcl`.
6. Chạy `terraform validate`.
7. Chạy `terraform plan` trong môi trường phù hợp.
8. Kiểm tra resource replacement, deprecated attributes và thay đổi hành vi.
9. Chạy test và policy checks.
10. Merge sau khi review và approval hoàn tất.

Không nâng cấp provider đồng thời với nhiều thay đổi hạ tầng không liên quan nếu muốn dễ xác định nguyên nhân khi plan thay đổi. Tách dependency upgrade thành một thay đổi có phạm vi rõ ràng giúp review tốt hơn.

Có thể xem provider đang được dùng bằng:

~~~bash
terraform providers
~~~

Lệnh này hiển thị các provider requirements theo module tree. Nó hữu ích khi cần tìm module nào đang đưa ra ràng buộc provider gây xung đột.

## 10. Khóa checksum cho nhiều nền tảng

Một nhóm có thể chạy Terraform trên Windows, Linux và macOS. Provider package có thể khác nhau theo hệ điều hành và kiến trúc CPU, vì vậy lock file cần có checksum phù hợp cho các nền tảng mà nhóm sử dụng.

Có thể tạo hoặc bổ sung checksum bằng:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64 -platform=darwin_arm64
~~~

Chọn platform theo runner và máy phát triển thực tế. Không cần thêm mọi nền tảng nếu tổ chức không dùng chúng, nhưng cần tránh tình huống máy của developer chạy được còn CI runner không thể xác minh provider package.

Lệnh này cập nhật lock file và có thể lấy checksum từ registry hoặc nguồn xác minh được cấu hình. Review diff sau khi chạy và đảm bảo lock file được commit cùng thay đổi.

Checksum là cơ chế xác minh tính toàn vẹn package provider. Nó không thay thế việc kiểm tra nguồn phát hành, chính sách mirror hoặc quyền truy cập registry.

## 11. Chọn version constraint cho provider tái sử dụng

Module dùng lại thường không nên ép người gọi vào một patch release cụ thể nếu không có yêu cầu đặc biệt.

Ví dụ module cần AWS provider 5.40 trở lên:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0"
    }
  }
}
~~~

Root module có thể đặt giới hạn upper bound:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

Cách này thể hiện:

- Child module công bố minimum version cần để hoạt động.
- Root module quyết định phạm vi provider đã được kiểm tra cho deployment cụ thể.
- Lock file của root module ghi nhận version đã chọn.

Nếu module thật sự không tương thích với một nhánh provider, hãy ghi constraint rõ ràng và giải thích trong tài liệu. Không đặt upper bound tùy tiện chỉ để giữ phiên bản mà maintainer từng dùng.

Với module có nhiều consumer, việc nới constraint nên đi cùng kiểm thử tương thích. Constraint rộng không tự chứng minh module chạy được với mọi phiên bản trong khoảng.

## 12. Version constraint cho module Registry

Module Registry có thể khai báo `version` trong module block:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = ">= 1.4.0, < 2.0.0"

  name     = "application"
  vpc_cidr = "10.200.0.0/16"
}
~~~

Constraint này cho phép các phiên bản từ 1.4.0 trở lên nhưng không nhận major version 2.0.0.

Có thể dùng pessimistic constraint:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"
}
~~~

Constraint `~> 1.4` cho phép các bản từ 1.4.0 trở lên và nhỏ hơn 2.0.0. Nếu muốn chỉ nhận các bản 1.4.x, dùng:

~~~hcl
version = "~> 1.4.0"
~~~

Constraint module Registry được dùng để chọn version module khi Terraform khởi tạo hoặc nâng cấp module. Nếu không khai báo `version` cho module Registry, Terraform có thể lấy phiên bản mới nhất có sẵn theo quy tắc của nguồn; với deployment cần tái tạo, nên đặt constraint rõ ràng.

Module Registry version không được ghi vào `.terraform.lock.hcl` như provider version. Vì vậy, quản lý module version cần được thực hiện trong module block và quy trình kiểm soát source riêng.

## 13. Module source từ Git dùng ref, không dùng version

Với module từ Git, địa chỉ source có thể chỉ định tag, branch hoặc commit bằng query `ref`:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//network?ref=v1.4.2"
}
~~~

Với Git source, không khai báo argument `version` như module Registry. Thay vào đó, ref trong source URL quyết định revision được tải.

Các lựa chọn:

| Ref | Đặc điểm | Khuyến nghị |
|---|---|---|
| Branch như `main` | Nội dung có thể thay đổi | Dùng cho phát triển, tránh dùng production |
| Tag như `v1.4.2` | Dễ đọc và gắn với release | Bảo vệ tag để không bị di chuyển |
| Commit SHA | Trỏ đến một revision cụ thể | Phù hợp khi cần pin chính xác |

Ví dụ pin commit:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

Pin commit giúp tái tạo source chính xác hơn. Tuy nhiên, cần giữ repository và commit đó có thể truy cập trong thời gian deployment còn được duy trì.

Khi thay đổi ref, chạy `terraform init -upgrade` hoặc quy trình init phù hợp để Terraform tải source mới. Sau đó review mã module và plan.

## 14. Module version và provider version có chính sách khác nhau

Provider là plugin có schema và logic giao tiếp API. Module là mã HCL kết hợp resource, data source, variables, outputs và module con. Vì vậy, cách quản lý version không giống nhau.

| Khía cạnh | Provider | Module Registry | Module Git |
|---|---|---|---|
| Nguồn | Provider Registry hoặc mirror | Module Registry | Git repository |
| Khai báo phiên bản | `required_providers.version` | `module.version` | `?ref=` trong source |
| Lock file | `.terraform.lock.hcl` | Không dùng provider lock file | Không dùng provider lock file |
| Xác minh package | Checksum trong lock file | Theo cơ chế registry/source | Theo Git ref và kiểm soát repository |
| Nâng cấp | `terraform init -upgrade` | Init/upgrade module | Thay ref rồi init/upgrade |
| Tương thích | Provider schema/API behavior | Module interface và resource behavior | Module source revision |

Không nên áp dụng cùng một chính sách version cho mọi dependency. Provider cần lock file và checksum. Module Registry cần version constraint. Git module cần ref có thể tái tạo và bảo vệ quyền thay đổi tag/commit.

## 15. Xây dựng ma trận tương thích

Một module có thể được dùng với nhiều phiên bản Terraform CLI và provider. Maintainer nên xác định rõ tổ hợp nào đã được kiểm thử.

Ví dụ ma trận tham khảo:

| Terraform CLI | AWS provider | Trạng thái |
|---|---|---|
| 1.6.x | 5.40.x | Đã kiểm thử |
| 1.7.x | 5.50.x | Đã kiểm thử |
| 1.8.x | 5.70.x | Đang đánh giá |
| 1.8.x | 6.x | Chưa hỗ trợ |

Đây chỉ là ví dụ chính sách. Trạng thái thực tế cần dựa trên CI/test và release notes của module.

Ma trận tương thích nên bao gồm:

- Phiên bản Terraform CLI tối thiểu và tối đa đã kiểm thử.
- Provider source và version range.
- Module dependency version.
- Nền tảng chạy CI nếu có khác biệt.
- Các tính năng Terraform/provider được sử dụng.
- Những phiên bản đã ngừng hỗ trợ.
- Ngày hoặc release xác nhận ma trận.

Không cần kiểm thử mọi tổ hợp có thể. Có thể chọn các phiên bản đại diện cho minimum, phiên bản được khuyến nghị và phiên bản mới nhất trong phạm vi hỗ trợ. Với major upgrade, cần một lượt kiểm tra riêng trước khi mở rộng constraint.

## 16. Đánh giá breaking changes

Một version mới có thể thỏa mãn constraint nhưng vẫn tạo ra thay đổi đáng kể. Cần đọc release notes và xem hành vi provider/module thay đổi như thế nào.

### Breaking change của provider

Ví dụ:

- Resource hoặc data source bị loại bỏ.
- Argument đổi tên hoặc đổi kiểu.
- Giá trị mặc định thay đổi.
- Provider thay đổi cách đọc hoặc cập nhật thuộc tính.
- Một thay đổi trước đây update tại chỗ nay yêu cầu replace.
- Cách xác thực hoặc API endpoint thay đổi.

### Breaking change của module

Ví dụ:

- Xóa input variable hoặc output.
- Đổi tên input hoặc thay đổi type.
- Thay đổi default có thể làm resource thay thế.
- Đổi resource address nội bộ mà không có migration.
- Thay đổi module source hoặc provider requirement.
- Thay đổi semantics của input dù tên và type giữ nguyên.

Với module dùng Semantic Versioning, major release thường dành cho thay đổi phá vỡ giao diện. Tuy nhiên, ngay cả patch/minor release cũng cần review plan vì một bug fix có thể thay đổi hành vi resource thực tế.

## 17. Quy trình nâng cấp dependency trong repository

Một quy trình nâng cấp có thể thực hiện như sau:

1. Xác định dependency cần nâng cấp: Terraform CLI, provider hay module.
2. Đọc changelog, release notes và tài liệu migration.
3. Kiểm tra constraints hiện tại và các yêu cầu từ child module.
4. Tạo nhánh thay đổi riêng.
5. Cập nhật constraint nếu cần.
6. Chạy `terraform init -upgrade` để cập nhật dependency được phép nâng cấp.
7. Review `.terraform.lock.hcl` và module source/version đã tải.
8. Chạy `terraform fmt -check` và `terraform validate`.
9. Tạo `terraform plan` trong môi trường phù hợp.
10. Review resource changes, đặc biệt replace/delete và thuộc tính nhạy cảm.
11. Chạy test/policy checks.
12. Merge và áp dụng theo quy trình môi trường.

Nếu chỉ nâng cấp provider, không nên thay đổi module version cùng lúc trừ khi có quan hệ kỹ thuật cần thiết. Nếu nâng cấp module, hãy pin provider theo lock file hiện tại để dễ xác định nguồn gốc khác biệt.

Sau khi nâng cấp ở môi trường thử nghiệm, có thể dùng cùng lock file và module source revision cho các môi trường tiếp theo để giảm khác biệt giữa dev, staging và production.

## 18. Xử lý constraint conflict

Khi các module yêu cầu các khoảng phiên bản không giao nhau, `terraform init` không thể chọn provider phù hợp.

Ví dụ:

Root module:

~~~hcl
version = ">= 5.0.0, < 6.0.0"
~~~

Child module A:

~~~hcl
version = ">= 5.40.0"
~~~

Child module B:

~~~hcl
version = "< 5.30.0"
~~~

Không có phiên bản nào vừa >= 5.40.0 vừa < 5.30.0.

Quy trình xử lý:

1. Chạy `terraform providers` để xem module nào yêu cầu provider.
2. Đọc thông báo lỗi từ `terraform init`.
3. Xác định constraint cụ thể của root module và child module.
4. Kiểm tra xem module có thực sự cần giới hạn đó hay constraint quá chặt.
5. Nâng cấp hoặc chọn version module có yêu cầu tương thích phù hợp.
6. Nếu không thể nâng cấp, tách root module hoặc ranh giới triển khai nếu kiến trúc cho phép.
7. Chạy init và validate lại sau khi điều chỉnh.

Không sửa lock file để ép Terraform dùng một provider version nằm ngoài constraint. Lock file không giải quyết được mâu thuẫn logic giữa các module.

## 19. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| Không có provider constraint | Có thể chọn version ngoài phạm vi đã kiểm thử | Khai báo minimum và upper bound phù hợp |
| Dùng `= x.y.z` ở mọi child module | Làm module khó kết hợp với module khác | Khai báo minimum cần thiết, để root module kiểm soát thêm |
| Dùng `~> 5.0.0` khi muốn nhận mọi 5.x | Giới hạn nhầm ở nhánh 5.0.x | Dùng `~> 5.0` nếu đó là mục tiêu |
| Không commit lock file | Các runner có thể chọn provider khác nhau | Commit `.terraform.lock.hcl` của root module |
| Dùng branch Git cho production | Source có thể đổi mà không đổi HCL | Pin tag bất biến hoặc commit SHA |
| Nhầm lock file provider với module | Module source không được khóa bằng lock file này | Pin module Registry version hoặc Git ref |
| Chạy init -upgrade tùy tiện | Nhiều dependency có thể đổi cùng lúc | Tách nâng cấp theo phạm vi và review diff |
| Constraint quá rộng nhưng không test | Phiên bản hợp lệ về cú pháp nhưng chưa được xác minh | Công bố ma trận tương thích |
| Giữ constraint cũ sau khi module đã hỗ trợ version mới | Người dùng bị chặn nâng cấp không cần thiết | Cập nhật constraint cùng kiểm thử |
| Bỏ qua plan sau nâng cấp | Có thể không thấy replace/delete ngoài dự kiến | Review plan trong môi trường phù hợp |

## 20. Checklist lựa chọn constraint

Trước khi công bố module hoặc thay đổi dependency, hãy kiểm tra:

**Terraform CLI**

- Minimum version có phản ánh tính năng module sử dụng không?
- Runner và máy phát triển có dùng CLI trong phạm vi hỗ trợ không?
- Có kiểm thử khi nâng cấp CLI minor/major không?

**Provider**

- Source address đã rõ namespace chưa?
- Minimum version có đáp ứng schema mà module cần không?
- Upper bound có lý do tương thích cụ thể không?
- Root và child module có constraint giao nhau không?
- Lock file đã được commit và cập nhật có chủ đích chưa?
- Checksum có hỗ trợ các platform CI/developer cần dùng không?

**Module**

- Registry module đã khai báo version constraint chưa?
- Git source đã pin ref bất biến chưa?
- Breaking changes có được công bố trong changelog không?
- Consumer có biết cách nâng cấp và migration không?
- Có test với các phiên bản trong ma trận hỗ trợ không?

**Nâng cấp**

- Changelog đã được đọc chưa?
- Diff lock file có được review không?
- Plan có thay đổi replace/delete không?
- Policy và test có đạt không?
- Dev/staging đã được kiểm tra trước production chưa?

## 21. Ví dụ cấu hình phiên bản hoàn chỉnh

Ví dụ root module dùng Terraform CLI 1.6 trở lên, AWS provider trong major 5 và một module mạng thuộc major 1:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = ">= 1.4.0, < 2.0.0"

  name     = "application"
  vpc_cidr = "10.210.0.0/16"
}
~~~

Một child module khác có thể yêu cầu AWS provider từ 5.50.0 trở lên. Khi đó root module phải điều chỉnh lower bound lên ít nhất 5.50.0 để giao constraint vẫn tồn tại.

Sau khi chạy `terraform init`, lock file ghi provider version cụ thể được chọn. Khi nâng cấp module, constraint module được giải quyết theo Registry; khi nâng cấp provider, lock file provider được cập nhật theo constraint.

Đây là ví dụ minh họa cấu trúc. Phiên bản và địa chỉ registry cần được thay bằng các bản đã được tổ chức kiểm thử và phát hành.

## 22. Ghi nhớ

Version constraint xác định tập phiên bản được phép, còn lock file provider ghi nhận phiên bản cụ thể đã được chọn và checksum để xác minh package. `required_version` kiểm soát Terraform CLI; `required_providers.version` kiểm soát provider; `module.version` áp dụng cho module Registry; Git module dùng ref trong source URL.

Hãy hiểu rõ toán tử `~>`, kết hợp các constraints từ root và child module, tránh ép patch version không cần thiết trong module tái sử dụng và commit lock file của root module. Với module Registry, pin version constraint; với Git source, dùng tag bất biến hoặc commit SHA. Mỗi lần nâng cấp cần đọc release notes, cập nhật dependency có chủ đích, review lock file, chạy validate/test và kiểm tra plan trước khi triển khai.
