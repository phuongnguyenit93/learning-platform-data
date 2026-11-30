# Khai báo required_providers với source và ràng buộc phiên bản

Terraform sử dụng provider để giao tiếp với nền tảng hạ tầng và các dịch vụ bên ngoài. Provider cung cấp các resource để tạo, cập nhật, xóa tài nguyên và các data source để đọc thông tin. Mỗi module Terraform cần khai báo provider mà nó sử dụng trong block `required_providers`, đặt bên trong block `terraform`. Khai báo này xác định tên cục bộ mà cấu hình dùng, địa chỉ nguồn để Terraform tìm provider và khoảng phiên bản tương thích.

Khai báo đúng `required_providers` giúp Terraform cài đúng provider, tránh nhầm hai provider có tên cục bộ giống nhau và phối hợp yêu cầu phiên bản giữa root module với các child module. Đây là một phần quan trọng của quản lý hạ tầng bằng Terraform và HCL, vì thay đổi provider có thể làm thay đổi cách đọc state, lập plan và giao tiếp với API của nền tảng.

## 1. Provider và block `required_providers`

Provider là plugin mở rộng Terraform để làm việc với một nền tảng cụ thể. Ví dụ, AWS provider cung cấp các resource như `aws_instance`, AzureRM provider cung cấp resource cho Azure và Kubernetes provider quản lý các đối tượng Kubernetes.

Trong mỗi module, khai báo provider nằm trong block `terraform`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Trong ví dụ:

- `aws` là tên cục bộ (local name) mà module dùng để tham chiếu provider.
- `source` xác định địa chỉ nguồn provider trong Registry hoặc một namespace/provider source tương ứng.
- `version` đặt ràng buộc phiên bản mà module chấp nhận.

Block `required_providers` khai báo danh tính và yêu cầu cài đặt provider. Nó không cấu hình region, thông tin xác thực hoặc endpoint kết nối. Những thông tin vận hành đó thuộc block `provider` và cơ chế credential của môi trường chạy.

## 2. Phân biệt local name và source address

Local name là tên ngắn được dùng trong cấu hình HCL. Source address xác định duy nhất provider cần cài. Hai giá trị này có vai trò khác nhau.

Ví dụ:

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

resource "aws_s3_bucket" "assets" {
  bucket = "example-assets-bucket"
}
```

Tên `aws` xuất hiện trong block `required_providers`, block `provider` và tiền tố loại resource `aws_s3_bucket`. Terraform dùng source address `hashicorp/aws` để biết phải tải plugin nào. Nếu hai tổ chức phát hành provider có local name giống nhau, source address giúp phân biệt chúng.

Local name là tên dùng trong module, vì vậy module có thể chọn tên khác với tên loại provider nếu cần. Ví dụ:

```hcl
terraform {
  required_providers {
    primary_cloud = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "primary_cloud" {
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "assets" {
  provider = primary_cloud
  bucket   = "example-assets-bucket"
}
```

Khi local name khác với tiền tố mặc định mà Terraform suy ra từ loại resource, chỉ định provider tường minh bằng meta-argument `provider`, như `provider = primary_cloud` trong ví dụ. Khi chọn local name, nên giữ quy ước dễ nhận biết và nhất quán trong module. Với nhiều provider cùng loại hoặc nhiều nguồn provider khác nhau, tên cục bộ rõ nghĩa giúp cấu hình dễ đọc hơn.

## 3. Cấu trúc source address

Source address của provider có dạng tổng quát:

```text
[hostname/]namespace/type
```

Trong đó:

- `hostname` là máy chủ Registry cung cấp provider. Nếu bỏ qua, Terraform mặc định sử dụng `registry.terraform.io`.
- `namespace` xác định tổ chức hoặc người phát hành provider trong Registry.
- `type` là tên provider.

Ví dụ `hashicorp/aws` là dạng rút gọn của `registry.terraform.io/hashicorp/aws`. Một provider từ Registry riêng của tổ chức có thể được khai báo như sau:

```hcl
terraform {
  required_providers {
    internal_platform = {
      source  = "app.terraform.io/acme/internal-platform"
      version = "~> 2.4"
    }
  }
}
```

Trong ví dụ này, Terraform tìm provider `internal-platform` thuộc namespace `acme` trên hostname `app.terraform.io`. Tên hostname, namespace và type phải khớp với địa chỉ provider đã được công bố trong Registry.

Không nên chỉ dựa vào local name để xác định nhà phát hành. Hai module đều có thể dùng local name `cloud`, nhưng một module trỏ tới `hashicorp/aws` và module khác trỏ tới provider riêng của tổ chức. Source address mới là danh tính đầy đủ của plugin.

## 4. Vì sao phải khai báo source tường minh?

Terraform cần biết chính xác provider nào cung cấp các resource và data source được sử dụng. Việc khai báo `source` giúp tránh nhập nhằng khi cài đặt, đặc biệt với provider do cộng đồng hoặc tổ chức riêng phát hành.

Ví dụ khai báo hai provider khác nhau:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}
```

Terraform có thể cài cả hai provider trong cùng một cấu hình. Resource có tiền tố `aws_` sử dụng AWS provider; resource `kubernetes_*` sử dụng Kubernetes provider theo quy ước ánh xạ local name và loại resource.

Khai báo source rõ ràng cũng giúp nhóm kiểm tra nguồn cung cấp plugin trong quá trình review. Với provider nội bộ, cần xác minh Registry và namespace thuộc tổ chức đáng tin cậy, đồng thời áp dụng quy trình phát hành và kiểm soát quyền truy cập phù hợp.

## 5. Ràng buộc phiên bản provider

Thuộc tính `version` trong `required_providers` đặt khoảng phiên bản mà module có thể sử dụng. Terraform dùng các ràng buộc này khi giải quyết phiên bản provider trong `terraform init`.

Các toán tử ràng buộc phổ biến:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Chỉ chấp nhận phiên bản đúng bằng giá trị | `= 5.2.0` |
| `!=` | Loại trừ một phiên bản | `!= 5.1.0` |
| `>` | Lớn hơn phiên bản chỉ định | `> 5.0.0` |
| `>=` | Lớn hơn hoặc bằng | `>= 5.0.0` |
| `<` | Nhỏ hơn phiên bản chỉ định | `< 6.0.0` |
| `<=` | Nhỏ hơn hoặc bằng | `<= 5.9.0` |
| `~>` | Ràng buộc pessimistic, cho phép nâng cấp trong giới hạn tương thích | `~> 5.0` |

Có thể kết hợp nhiều điều kiện bằng dấu phẩy:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.20.0, < 6.0.0"
    }
  }
}
```

Ràng buộc trên chấp nhận các phiên bản từ `5.20.0` trở lên nhưng nhỏ hơn `6.0.0`. Khoảng này cho phép nhận các bản cập nhật trong major version 5 sau khi Terraform giải quyết và khóa phiên bản cụ thể.

### Hiểu toán tử `~>`

Toán tử pessimistic `~>` giới hạn mức tăng phiên bản ở thành phần được xác định bởi số phần trong ràng buộc:

| Ràng buộc | Khoảng phiên bản được chấp nhận |
|---|---|
| `~> 5.0` | Từ `5.0.0` đến nhỏ hơn `6.0.0` |
| `~> 5.2.0` | Từ `5.2.0` đến nhỏ hơn `5.3.0` |
| `~> 5.2.1` | Từ `5.2.1` đến nhỏ hơn `5.3.0` |

Ví dụ `~> 5.2.0` phù hợp khi nhóm muốn nhận bản vá trong nhánh `5.2.x`, còn `~> 5.0` cho phép Terraform chọn các bản phát hành thuộc nhánh major `5.x`. Hãy chọn khoảng phiên bản theo mức tương thích đã kiểm thử và chính sách nâng cấp của dự án.

Không nên dùng ràng buộc quá rộng như `>= 1.0.0` mà không có giới hạn trên trong một module production nếu nhóm chưa có quy trình kiểm thử các major version mới. Ngược lại, khóa cứng một phiên bản bằng `= 5.2.0` có thể làm nhóm bỏ lỡ bản vá bảo mật hoặc sửa lỗi cho tới khi chủ động cập nhật ràng buộc.

## 6. Phân biệt `required_version` và phiên bản provider

Trong block `terraform`, `required_version` và `required_providers.version` kiểm soát hai thành phần khác nhau:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

- `required_version` giới hạn phiên bản Terraform CLI có thể chạy cấu hình.
- `required_providers.aws.version` giới hạn phiên bản AWS provider mà module chấp nhận.

Hai ràng buộc này độc lập. Cài đúng provider không khắc phục được việc CLI quá cũ; dùng đúng Terraform CLI cũng không bảo đảm provider đang ở phiên bản mong muốn. Nên khai báo cả hai theo ma trận tương thích đã kiểm thử của dự án.

## 7. Cách Terraform giải quyết phiên bản khi `init`

Khi chạy `terraform init`, Terraform đọc các block `required_providers` trong root module và các module được gọi, tìm phiên bản đáp ứng tất cả ràng buộc, sau đó cài provider từ nguồn đã khai báo hoặc nguồn mirror được cấu hình.

Nếu chưa có lựa chọn provider được khóa trong `.terraform.lock.hcl`, Terraform thường chọn phiên bản mới nhất thỏa mãn toàn bộ ràng buộc. Khi đã có lock file, Terraform sử dụng phiên bản đã ghi nếu phiên bản đó vẫn đáp ứng ràng buộc và xác minh checksum của gói provider.

Ví dụ lệnh khởi tạo:

```bash
terraform init
```

Nếu một provider không có phiên bản nào thỏa mãn ràng buộc, hoặc Terraform không thể tìm thấy source address, `init` sẽ thất bại. Thông báo lỗi thường cho biết provider nào không giải quyết được; cần kiểm tra source, kết nối Registry, quyền truy cập và các ràng buộc phiên bản trong các module.

`terraform init` có thể chạy lại an toàn để chuẩn bị thư mục làm việc sau khi thay đổi cấu hình provider. Khi backend hoặc module source thay đổi, Terraform có thể yêu cầu migrate state hoặc tải lại module; hãy đọc thông báo và xác nhận đúng môi trường trước khi chấp nhận thao tác.

## 8. Vai trò của `.terraform.lock.hcl`

File `.terraform.lock.hcl` ghi lại phiên bản provider cụ thể đã được chọn cùng các checksum dùng để xác minh gói cài đặt. Mục tiêu là giúp các lần khởi tạo sau trên máy cá nhân và CI/CD sử dụng cùng lựa chọn provider, giảm khác biệt do thời điểm chạy khác nhau.

Ví dụ rút gọn về hình dạng lock file:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.40.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-value",
  ]
}
```

Các giá trị checksum trong ví dụ chỉ minh họa cấu trúc; Terraform tạo nội dung thực tế khi khởi tạo. Không tự viết hoặc sửa tay các checksum. Với dự án sử dụng Git, thông thường nên commit `.terraform.lock.hcl` để mọi thành viên và pipeline chia sẻ lựa chọn provider đã được giải quyết.

Lock file áp dụng cho provider. Nó không khóa phiên bản module được tải từ Registry; phiên bản module được quản lý riêng bằng thuộc tính `version` trong block `module` khi sử dụng module Registry. Không nhầm hai cơ chế này.

Khi thêm provider mới hoặc thay đổi ràng buộc, chạy `terraform init` rồi review diff của `.terraform.lock.hcl`. Nếu file lock thay đổi, hãy xem provider nào được chọn, phiên bản có nằm trong khoảng mong muốn và checksum có được tạo đầy đủ cho các nền tảng chạy của nhóm hay không.

## 9. Nâng cấp provider có kiểm soát

Khi cần chủ động tìm phiên bản mới hơn trong các khoảng ràng buộc, sử dụng:

```bash
terraform init -upgrade
```

Lệnh này yêu cầu Terraform cập nhật lựa chọn provider và module theo các ràng buộc hiện có. Sau khi chạy, cần xem xét thay đổi trong `.terraform.lock.hcl`, đọc tài liệu phát hành của provider, chạy định dạng/validate, tạo plan và kiểm thử các thay đổi trước khi triển khai production.

Một quy trình nâng cấp thường gồm:

1. Xác định lý do nâng cấp, ví dụ bản vá bảo mật, lỗi provider hoặc tính năng mới.
2. Kiểm tra changelog và breaking changes của phiên bản mục tiêu.
3. Điều chỉnh ràng buộc `version` nếu cần để thể hiện khoảng tương thích mới.
4. Chạy `terraform init -upgrade` trong nhánh làm việc riêng.
5. Review `.terraform.lock.hcl` và các thay đổi plan.
6. Chạy kiểm thử module và xác nhận hành vi với môi trường phù hợp.
7. Đưa thay đổi qua pull request và quy trình phê duyệt của nhóm.

Không nên chạy `init -upgrade` một cách tự động trong mọi lần triển khai production nếu mục tiêu là tái lập chính xác lựa chọn provider đã review. Với pipeline thông thường, dùng lock file đã commit và `terraform init` để cài đúng lựa chọn được khóa.

## 10. Ràng buộc provider giữa root module và child module

Mỗi module nên khai báo provider mà chính nó sử dụng trong `required_providers`. Child module không nên giả định rằng chỉ cần root module khai báo provider là đủ để xác định source address cho toàn bộ cây module.

Ví dụ root module:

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

module "network" {
  source = "./modules/network"
}
```

Trong `modules/network/versions.tf`, child module cũng khai báo provider cần dùng:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.10.0, < 6.0.0"
    }
  }
}
```

Các ràng buộc trong toàn bộ module tree phải có giao nhau. Root module yêu cầu `~> 5.0`, child module yêu cầu `>= 5.10.0, < 6.0.0`; Terraform có thể chọn một phiên bản thỏa cả hai. Nếu một module yêu cầu `< 5.0.0` trong khi module khác yêu cầu `>= 5.10.0`, không có phiên bản nào thỏa mãn và `terraform init` sẽ báo lỗi xung đột.

Khai báo `required_providers` xác định source và yêu cầu phiên bản; nó không tự truyền cấu hình kết nối provider như region hoặc credentials. Provider configuration thường được đặt ở root module và được kế thừa bởi child module theo quy tắc của Terraform. Khi cần nhiều cấu hình provider hoặc alias, root module có thể ánh xạ rõ ràng qua thuộc tính `providers` của lời gọi module và child module khai báo alias cần nhận trong `configuration_aliases`.

## 11. Ví dụ đầy đủ với nhiều provider

Một root module có thể khai báo nhiều provider và ràng buộc phiên bản riêng cho từng provider:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

provider "kubernetes" {
  config_path = var.kubeconfig_path
}
```

Root module có thể dùng AWS provider để tạo hạ tầng mạng và máy chủ, sau đó dùng Kubernetes provider để quản lý tài nguyên trong cluster. Hai provider có source address và khoảng phiên bản riêng; lock file ghi lại lựa chọn cụ thể cho từng provider.

Thông tin xác thực cần được cung cấp theo cơ chế an toàn của từng provider, chẳng hạn credential chain của AWS hoặc kubeconfig được cấp từ pipeline. Không đặt access key, token hoặc nội dung bí mật trong `required_providers`; block này chỉ dành cho danh tính plugin và ràng buộc phiên bản.

## 12. Provider Registry, mirror và nguồn riêng

Terraform Registry là dịch vụ công bố provider và module. Khi `source` trỏ tới Registry công khai, Terraform có thể truy vấn metadata và tải provider tương ứng. Tổ chức cũng có thể dùng private Registry hoặc network mirror để quản lý nguồn phân phối provider trong môi trường doanh nghiệp.

Source address trong `required_providers` xác định danh tính provider. Cấu hình CLI của Terraform có thể quy định installation method hoặc mirror để lấy gói provider, nhưng không nên tùy tiện thay đổi source address chỉ vì tổ chức đang dùng mirror. Việc chọn mirror là cấu hình cài đặt ở môi trường chạy; danh tính provider trong cấu hình module vẫn cần nhất quán.

Với provider nội bộ, cần bảo đảm:

- Registry hoặc hostname nguồn có thể truy cập từ máy phát triển và runner CI.
- Namespace và type đúng với provider đã phát hành.
- Quy trình xác thực và phân quyền tải plugin phù hợp.
- Phiên bản được phát hành và checksum được kiểm tra theo chính sách tổ chức.
- Lock file được review và lưu cùng cấu hình trong version control.

Không cài provider từ nguồn không rõ danh tính hoặc bỏ qua xác minh checksum chỉ để vượt qua lỗi tải gói. Nếu tổ chức có mirror, hãy cấu hình theo hướng dẫn vận hành Terraform CLI của tổ chức và kiểm tra nguồn cài đặt trong log khởi tạo.

## 13. Lỗi thường gặp và cách xử lý

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Failed to query available provider packages | Registry không truy cập được, source sai hoặc namespace không tồn tại | Kiểm tra kết nối, hostname, namespace và type trong `source` |
| Provider requirements cannot be satisfied | Các module yêu cầu những khoảng phiên bản không giao nhau | Đối chiếu `version` trong root và child modules rồi thống nhất khoảng tương thích |
| Required provider not declared | Module dùng provider nhưng chưa khai báo trong `required_providers` | Thêm source address và ràng buộc phiên bản vào block `terraform` của module |
| Provider configuration not present | Resource hoặc module cần cấu hình provider/alias chưa được ánh xạ | Kiểm tra block `provider`, alias và thuộc tính `providers` trong module call |
| Lock file changes are required | Ràng buộc provider thay đổi hoặc lock file chưa được cập nhật | Chạy `terraform init`, review và commit lock file mới |
| Checksum mismatch | Gói tải về không khớp checksum đã khóa hoặc nguồn cài đặt có vấn đề | Kiểm tra Registry/mirror, cache và tính toàn vẹn gói; không bỏ qua xác minh một cách tùy tiện |
| Provider mới gây thay đổi plan | Phiên bản mới thay đổi schema hoặc hành vi | Đọc changelog, kiểm tra diff lock file, tạo plan và kiểm thử trước khi apply |

Khi gặp lỗi, hãy xác định lỗi thuộc source address, ràng buộc phiên bản, cấu hình kết nối hay quá trình tải/cài đặt. Các lớp này có cách xử lý khác nhau. Đọc đầy đủ thông báo `terraform init`, xác định module nào đưa ra ràng buộc xung đột và tránh thay đổi hàng loạt version constraint khi chưa hiểu nguyên nhân.

## 14. Thực hành tốt khi quản lý required providers

Một module Terraform có thể được dùng ở nhiều môi trường và bởi nhiều nhóm. Để việc cài provider ổn định và có thể kiểm tra:

1. Khai báo `required_providers` trong mỗi module có sử dụng provider.
2. Dùng source address đầy đủ và đáng tin cậy, đặc biệt với provider nội bộ.
3. Chọn local name rõ nghĩa, thống nhất giữa resource, data source và provider configuration.
4. Đặt version constraint đủ chặt để kiểm soát tương thích, nhưng vẫn có kế hoạch nhận bản vá.
5. Phân biệt `required_version` của Terraform CLI với `version` của provider.
6. Commit `.terraform.lock.hcl` và review mọi thay đổi lựa chọn provider.
7. Dùng `terraform init -upgrade` trong một thay đổi có chủ đích, kèm kiểm thử và review plan.
8. Bảo vệ thông tin xác thực và dùng Registry/mirror được tổ chức phê duyệt.

`required_providers` là hợp đồng giữa module và hệ sinh thái plugin mà module cần. Source address cho biết Terraform phải cài provider nào; version constraint xác định những phiên bản được chấp nhận; lock file ghi lại lựa chọn cụ thể để các lần khởi tạo có thể tái lập. Khi ba thành phần này được quản lý cùng version control và quy trình CI/CD, việc nâng cấp provider trở nên có kiểm soát và ít gây bất ngờ cho hạ tầng đang vận hành.
