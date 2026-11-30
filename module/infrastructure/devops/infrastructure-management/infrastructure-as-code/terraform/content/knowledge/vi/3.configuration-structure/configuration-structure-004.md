# Sử dụng khối terraform để khai báo yêu cầu công cụ và provider

## Vai trò của khối terraform

Trong một cấu hình Terraform, khối `terraform` khai báo những yêu cầu và thiết lập ở cấp module mà Terraform cần biết trước khi xử lý tài nguyên. Hai nội dung thường gặp nhất trong khối này là phiên bản Terraform CLI được hỗ trợ và các provider mà cấu hình phụ thuộc vào.

Với module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc khai báo rõ yêu cầu công cụ và provider là nền tảng để quản lý hạ tầng bằng HCL một cách có thể lặp lại. Provider cung cấp kết nối đến API của nền tảng; resource mô tả tài nguyên cần quản lý; module tổ chức các cấu hình có thể tái sử dụng. Khi yêu cầu phiên bản và nguồn provider được khai báo minh bạch, nhóm có thể khởi tạo môi trường nhất quán, xem xét thay đổi qua `plan` và kiểm soát việc nâng cấp trong CI/CD.

Một khối `terraform` cơ bản có thể viết như sau:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Trong ví dụ này, `required_version` đặt giới hạn phiên bản Terraform CLI có thể chạy cấu hình. `required_providers` liệt kê các provider mà module cần, cùng địa chỉ nguồn và giới hạn phiên bản tương ứng. Hai khai báo này có mục đích khác nhau: Terraform CLI là công cụ thực thi, còn provider là plugin giúp Terraform làm việc với một nền tảng hoặc dịch vụ.

## Khai báo phiên bản Terraform CLI bằng required_version

`required_version` là một version constraint áp dụng cho phiên bản Terraform CLI. Terraform kiểm tra ràng buộc này khi khởi tạo hoặc thực thi cấu hình. Nếu phiên bản đang chạy không thỏa mãn, Terraform dừng và báo lỗi để người vận hành chọn phiên bản tương thích.

Ví dụ:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

Ràng buộc trên cho phép các phiên bản từ `1.6.0` trở lên nhưng thấp hơn `2.0.0`. Dấu phẩy kết hợp các điều kiện theo phép giao: phiên bản phải thỏa mãn tất cả điều kiện. Có thể dùng các toán tử phổ biến như:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Bằng đúng phiên bản | `= 1.8.5` |
| `!=` | Loại trừ một phiên bản | `!= 1.8.2` |
| `>` | Lớn hơn | `> 1.6.0` |
| `>=` | Lớn hơn hoặc bằng | `>= 1.6.0` |
| `<` | Nhỏ hơn | `< 2.0.0` |
| `<=` | Nhỏ hơn hoặc bằng | `<= 1.9.0` |
| `~>` | Cho phép nâng cấp trong phạm vi tương thích được chỉ định | `~> 1.6.0` |

Toán tử `~>` (pessimistic constraint) giới hạn phần phiên bản được phép thay đổi theo số thành phần được ghi. Chẳng hạn, `~> 1.6.0` chấp nhận các bản vá từ `1.6.0` đến trước `1.7.0`; `~> 1.6` chấp nhận các phiên bản từ `1.6.0` đến trước `2.0.0`. Cần chú ý số thành phần trong ràng buộc vì `~> 1.6` rộng hơn `~> 1.6.0`.

Không nên nhầm `required_version` với phiên bản provider. Việc nâng cấp AWS provider không thay đổi phiên bản Terraform CLI, và việc cài Terraform CLI mới cũng không tự động nâng cấp provider. Trong nhóm phát triển, có thể đồng bộ phiên bản CLI bằng công cụ quản lý phiên bản hoặc cấu hình môi trường CI; `required_version` đóng vai trò kiểm tra tương thích ở cấp cấu hình.

## Khai báo provider bằng required_providers

Khối con `required_providers` khai báo các provider mà module sử dụng. Mỗi mục gồm tên cục bộ (local name) và một đối tượng mô tả provider. Hai thuộc tính thường dùng là:

- `source`: địa chỉ nguồn xác định provider cần tải.
- `version`: ràng buộc các phiên bản provider mà module chấp nhận.

Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

Ở đây, `aws` là tên cục bộ được dùng trong cấu hình, còn `hashicorp/aws` là địa chỉ nguồn provider. Địa chỉ nguồn đầy đủ có dạng `hostname/namespace/type`; khi bỏ hostname, Terraform mặc định dùng Terraform Registry công khai (`registry.terraform.io`). Vì vậy, `hashicorp/aws` tương ứng với provider có namespace `hashicorp` và type `aws` trên registry đó.

Tên cục bộ và địa chỉ nguồn không phải cùng một khái niệm. Tên cục bộ là tên module dùng để tham chiếu provider trong các khối `provider`, `resource` và `module`. Địa chỉ nguồn cho Terraform biết phải tải plugin nào. Nếu dùng provider của tổ chức hoặc provider tùy chỉnh, cần khai báo đúng hostname và namespace, ví dụ `registry.example.com/platform/internal-cloud`.

Một module có thể phụ thuộc nhiều provider:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }

    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 4.0"
    }
  }
}
```

Terraform dùng các khai báo này để tìm và cài đúng plugin khi chạy `terraform init`. Khai báo provider không tự tạo tài nguyên và cũng chưa cấu hình vùng triển khai hay thông tin xác thực. Những việc đó thuộc về các khối `provider` riêng.

## Chọn version constraint cho provider

Ràng buộc phiên bản provider xác định tập phiên bản có thể được Terraform lựa chọn. Ví dụ `version = "~> 5.0"` chấp nhận các bản phát hành thuộc nhánh 5.x và không chấp nhận 6.0 trở lên. Ràng buộc `version = ">= 5.0, < 6.0"` biểu đạt một khoảng tương tự.

Một số cách khai báo thường gặp:

| Ràng buộc | Phạm vi được chấp nhận | Khi nào cân nhắc |
|---|---|---|
| `= 5.42.0` | Chỉ phiên bản `5.42.0` | Khi cần cố định chính xác một bản đã kiểm thử |
| `>= 5.0, < 6.0` | Các phiên bản từ 5.0 đến trước 6.0 | Khi muốn thể hiện rõ giới hạn major |
| `~> 5.0` | Các phiên bản 5.x | Khi chấp nhận cập nhật minor và patch trong major 5 |
| `~> 5.42.0` | Các phiên bản từ 5.42.0 đến trước 5.43.0 | Khi chỉ muốn nhận cập nhật patch trong nhánh 5.42 |

Ràng buộc quá rộng có thể khiến lần khởi tạo ở hai thời điểm khác nhau chọn các phiên bản provider khác nhau. Ràng buộc quá chặt có thể làm nhóm bỏ lỡ bản sửa lỗi hoặc cập nhật cần thiết. Thực tế thường chọn một khoảng tương thích có chủ đích, sau đó để dependency lock file ghi nhận phiên bản cụ thể đã được chọn và kiểm thử.

Các module con cũng cần khai báo `required_providers` cho những provider mà chính chúng sử dụng. Terraform kết hợp các yêu cầu từ root module và các child module để xác định tập phiên bản tương thích. Vì vậy, một module con có thể yêu cầu `>= 5.0`, trong khi root module giới hạn `< 6.0`; phiên bản được chọn phải thỏa mãn cả hai điều kiện.

## Phân biệt yêu cầu provider với cấu hình provider

`required_providers` trả lời câu hỏi **cần plugin provider nào và chấp nhận phiên bản nào**. Khối `provider` trả lời câu hỏi **plugin đó được cấu hình để kết nối và thao tác với môi trường nào**. Hai phần có liên quan nhưng không thay thế cho nhau.

Ví dụ cấu hình provider AWS:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type = string
}

provider "aws" {
  region = var.aws_region
}
```

`required_providers` bảo đảm Terraform biết phải cài AWS provider. Khối `provider "aws"` cấu hình provider đó sử dụng vùng AWS được truyền qua biến `aws_region`. Thông tin xác thực thường được cung cấp qua môi trường chạy, hồ sơ xác thực hoặc cơ chế danh tính của nền tảng. Không nên ghi khóa truy cập bí mật trực tiếp vào mã HCL hoặc kho mã nguồn.

### Dùng alias khi cần nhiều cấu hình của cùng provider

Một module có thể cần thao tác trên nhiều vùng hoặc nhiều tài khoản. Khi đó, khai báo nhiều khối `provider` cùng loại và đặt `alias` cho các cấu hình bổ sung:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "replica"
  region = "ap-northeast-1"
}

resource "aws_s3_bucket" "primary" {
  bucket = "example-primary-logs"
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = "example-replica-logs"
}
```

Khối `provider "aws"` không có alias là cấu hình mặc định. Resource thường sử dụng cấu hình mặc định tương ứng với provider type. Thuộc tính `provider = aws.replica` chọn cấu hình có alias `replica`. Alias là tên cấu hình trong module; nó không phải tên provider mới và cũng không làm thay đổi địa chỉ nguồn `hashicorp/aws`.

### Truyền provider vào child module

Child module có thể kế thừa cấu hình provider mặc định từ module gọi. Khi child module cần một cấu hình có alias, nó phải khai báo alias đó trong yêu cầu provider bằng `configuration_aliases`, sau đó root module truyền cấu hình phù hợp qua đối số `providers` của khối `module`.

Ví dụ trong child module:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.primary, aws.replica]
    }
  }
}

resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = var.replica_bucket_name
}
```

Root module truyền các cấu hình tương ứng:

```hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "replica"
  region = "ap-northeast-1"
}

module "storage" {
  source = "./modules/storage"

  providers = {
    aws.primary = aws.primary
    aws.replica = aws.replica
  }

  primary_bucket_name = var.primary_bucket_name
  replica_bucket_name = var.replica_bucket_name
}
```

Ví dụ này minh họa nguyên tắc truyền provider giữa các module. Trong dự án thực tế, cần khai báo đầy đủ biến đầu vào và ràng buộc phiên bản của child module. Khi thêm hoặc đổi alias, phải kiểm tra cả `configuration_aliases` ở module con và ánh xạ `providers` ở module gọi; thiếu một trong hai có thể khiến Terraform báo không tìm thấy cấu hình provider phù hợp.

## Dependency lock file và tính nhất quán của provider

Sau khi chạy `terraform init`, Terraform tạo hoặc cập nhật file `.terraform.lock.hcl` ở root module. File này ghi lại phiên bản provider cụ thể đã được chọn và các checksum dùng để xác minh gói provider. Có thể hiểu hai lớp kiểm soát như sau:

- `required_providers` và thuộc tính `version` mô tả **những phiên bản được phép**.
- `.terraform.lock.hcl` ghi nhận **phiên bản cụ thể đã chọn** cho lần làm việc của root module, cùng thông tin kiểm tra tính toàn vẹn.

Ví dụ, cấu hình có thể cho phép AWS provider ở nhánh 5.x, trong khi lock file ghi phiên bản 5.x cụ thể đã được chọn. Khi một thành viên khác hoặc pipeline chạy `terraform init` mà không yêu cầu nâng cấp, Terraform ưu tiên phiên bản trong lock file nếu phiên bản đó vẫn thỏa mãn các ràng buộc. Nhờ vậy, các môi trường có thể cài cùng phiên bản provider thay vì tự chọn phiên bản mới nhất mỗi lần.

Với root module được quản lý trong Git, thông thường nên commit `.terraform.lock.hcl` để chia sẻ lựa chọn phiên bản và checksum giữa các máy phát triển và pipeline. File này không chứa cấu hình tài nguyên; nó quản lý lựa chọn dependency của provider. Thư mục làm việc `.terraform/` chứa dữ liệu cài đặt cục bộ và thường không được commit.

Khi chủ động cập nhật provider trong phạm vi ràng buộc, dùng:

```bash
terraform init -upgrade
```

Lệnh này yêu cầu Terraform tìm các phiên bản provider mới hơn nhưng vẫn thỏa mãn version constraints, sau đó cập nhật lock file. Nhóm nên xem xét diff của `.terraform.lock.hcl`, chạy kiểm tra cấu hình và đánh giá kế hoạch thay đổi trước khi đưa bản nâng cấp vào nhánh chính. Nếu muốn thay đổi major version, trước tiên cần điều chỉnh constraint và kiểm tra hướng dẫn nâng cấp cũng như các thay đổi tương thích của provider.

## Quy trình khai báo và kiểm tra yêu cầu công cụ, provider

Một quy trình thực tế có thể triển khai theo các bước sau:

1. **Xác định phiên bản Terraform CLI:** chọn phiên bản đã được nhóm hỗ trợ, khai báo trong `required_version` và đồng bộ môi trường phát triển với CI.
2. **Xác định provider cần dùng:** liệt kê các dịch vụ mà cấu hình quản lý, tra cứu đúng địa chỉ nguồn và đặt tên cục bộ dễ hiểu.
3. **Chọn version constraints:** đặt khoảng phiên bản phù hợp với khả năng tương thích và chính sách cập nhật của dự án.
4. **Cấu hình provider:** khai báo vùng, endpoint hoặc các tham số cần thiết trong khối `provider`; đưa thông tin xác thực vào cơ chế quản lý bí mật của môi trường.
5. **Khởi tạo dependency:** chạy `terraform init` để tải provider và tạo hoặc kiểm tra lock file.
6. **Kiểm tra cấu hình:** chạy `terraform validate`, sau đó dùng `terraform providers` để xem các provider mà cấu hình và module phụ thuộc đang yêu cầu.
7. **Kiểm soát nâng cấp:** khi cần nâng phiên bản, chạy `terraform init -upgrade` trong một thay đổi riêng, xem xét lock file và thực hiện kiểm thử trước khi `plan` và `apply`.

Trong CI/CD, các bước `init`, `validate` và kiểm tra định dạng có thể chạy tự động ở giai đoạn kiểm tra. Việc nâng cấp provider và áp dụng hạ tầng nên đi qua quy trình review phù hợp, vì thay đổi phiên bản provider có thể ảnh hưởng đến schema, hành vi đọc dữ liệu, kế hoạch cập nhật hoặc cách Terraform tương tác với API nền tảng.

## Lỗi thường gặp và cách xử lý

**Thiếu hoặc khai báo sai `source`.** Terraform có thể tìm provider không đúng namespace hoặc không tìm thấy provider. Kiểm tra địa chỉ `hostname/namespace/type`, tên cục bộ và nguồn provider trong tài liệu của nhà cung cấp.

**Nhầm `required_version` với `version` của provider.** Nếu thông báo lỗi đề cập phiên bản Terraform CLI, kiểm tra `required_version` và phiên bản executable đang chạy. Nếu lỗi liên quan đến provider package, kiểm tra `required_providers`, registry và lock file.

**Version constraints giữa các module không tương thích.** Một module có thể yêu cầu provider phiên bản mới hơn trong khi module khác giới hạn phiên bản cũ. Dùng `terraform providers` để xem nguồn yêu cầu, sau đó điều chỉnh các module về một khoảng phiên bản giao nhau đã được kiểm thử.

**Lock file không nhất quán với cấu hình.** Khi constraint thay đổi hoặc lock file thiếu lựa chọn phù hợp, chạy `terraform init` để khởi tạo lại dependency. Chỉ dùng `terraform init -upgrade` khi chủ động muốn cập nhật phiên bản trong phạm vi cho phép; không xóa lock file một cách tùy tiện để xử lý lỗi.

**Không tìm thấy provider alias trong child module.** Kiểm tra module con đã khai báo `configuration_aliases` chưa và module gọi đã truyền đúng ánh xạ qua `providers` chưa. Đồng thời kiểm tra resource trong module con tham chiếu đúng alias.

## Kết luận

Khối `terraform` giúp mô tả những yêu cầu nền tảng mà một module cần để hoạt động. `required_version` kiểm soát phiên bản Terraform CLI; `required_providers` xác định nguồn và phạm vi phiên bản của plugin; khối `provider` cấu hình cách plugin kết nối đến môi trường thực tế. Alias và cơ chế truyền provider giúp một module làm việc với nhiều cấu hình hoặc nhiều vùng, còn `.terraform.lock.hcl` giúp các lần khởi tạo dùng lựa chọn provider nhất quán. Khi quản lý các khai báo này bằng kiểm soát phiên bản và CI/CD, nhóm có thể nâng cấp dependency có chủ đích và triển khai hạ tầng dễ kiểm tra hơn.
