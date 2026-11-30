# Hiểu provider mặc định, provider kế thừa và giới hạn của module dùng nhiều provider

## 1. Provider làm nhiệm vụ gì?

Terraform Core đọc cấu hình HCL, xây dựng kế hoạch và điều phối vòng đời tài nguyên. Để giao tiếp với API của một nền tảng như AWS, Azure, Google Cloud hoặc Kubernetes, Terraform sử dụng provider. Provider là plugin định nghĩa các resource và data source mà Terraform có thể quản lý hoặc truy vấn.

Khi làm việc với provider, cần phân biệt hai khái niệm:

- **Provider requirement** xác định provider nào cần được cài đặt, lấy từ địa chỉ nguồn nào và phiên bản nào được chấp nhận.
- **Provider configuration** cung cấp cấu hình kết nối và hành vi cho một lần sử dụng provider, chẳng hạn region, endpoint hoặc thiết lập mặc định. Thông tin xác thực thường được lấy từ môi trường, hồ sơ CLI hoặc danh tính workload.

Một module khai báo provider requirement trong khối `terraform.required_providers`. Root module thường khai báo provider configuration để chọn tài khoản, region và các thiết lập kết nối. Child module khai báo requirement của riêng nó, rồi nhận provider configuration từ module cha.

## 2. Khai báo provider requirement

Ví dụ root module sử dụng AWS provider:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

Trong khai báo trên:

- `aws` là local name mà module dùng trong cấu hình.
- `source` xác định địa chỉ provider trên registry, ở đây là `hashicorp/aws`.
- `version` đặt ràng buộc phiên bản được chấp nhận.
- `required_version` đặt ràng buộc cho phiên bản Terraform CLI.

Local name không phải địa chỉ nguồn. Một module khác có thể chọn local name khác cho cùng provider source, nhưng cách đặt tên nhất quán như `aws`, `azurerm` hoặc `google` giúp cấu hình dễ đọc.

Khi chạy `terraform init`, Terraform đọc yêu cầu từ các module, tìm phiên bản provider tương thích với toàn bộ ràng buộc và tải plugin cần thiết. Tệp `.terraform.lock.hcl` trong root module ghi lại phiên bản provider đã được chọn và thông tin kiểm tra gói. Đưa tệp khóa này vào hệ thống quản lý phiên bản giúp các lần khởi tạo sau sử dụng cùng lựa chọn provider trong phạm vi ràng buộc. Lệnh `terraform init -upgrade` yêu cầu Terraform xem xét nâng cấp các provider và module theo ràng buộc hiện tại, vì vậy cần xem lại thay đổi trong lock file.

Ràng buộc phiên bản của các module được kết hợp. Nếu root module và một child module yêu cầu các khoảng phiên bản không giao nhau, Terraform không thể chọn phiên bản provider thỏa mãn và `terraform init` sẽ báo lỗi. Một provider có nhiều configuration alias vẫn là cùng một provider plugin và cùng phiên bản đã được chọn; alias không cài một phiên bản plugin riêng.

## 3. Provider configuration mặc định

Provider configuration được khai báo bằng khối `provider`:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}
```

Khối này cấu hình AWS provider với region Singapore. Đây là configuration mặc định của provider có local name `aws` trong module hiện tại. Resource hoặc data source dùng AWS provider mà không chỉ định thuộc tính `provider` sẽ sử dụng configuration mặc định tương ứng.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "example-training-logs"
}

data "aws_caller_identity" "current" {}
```

Hai khối trên dùng provider configuration mặc định `aws`. Resource không cần khai báo lại region nếu region đã được đặt trong provider configuration.

Thông tin xác thực không nên được viết cố định trong mã nguồn. Có thể sử dụng hồ sơ AWS CLI, biến môi trường, IAM role của máy chạy hoặc cơ chế cấp danh tính ngắn hạn của CI/CD. Cách này giúp cùng một cấu hình có thể chạy trong môi trường phát triển và pipeline mà không lưu khóa bí mật trong repository.

### 3.1. Provider mặc định ngầm định

Nếu một module có ít nhất một khối provider cho local name `aws` nhưng tất cả đều có `alias`, Terraform vẫn tạo một provider configuration mặc định ngầm định cho `aws`. Configuration ngầm định này không có các thiết lập tùy chỉnh như region.

Ví dụ:

```hcl
provider "aws" {
  alias  = "west"
  region = "us-west-2"
}

provider "aws" {
  alias  = "east"
  region = "us-east-1"
}
```

Hai configuration trên đều có alias. Không có configuration mặc định được cấu hình tường minh. Nếu một resource AWS không chỉ định `provider = aws.west` hoặc `provider = aws.east`, nó sẽ dùng configuration mặc định ngầm định. Vì configuration này không có region, provider có thể báo lỗi nếu region không được xác định bằng một nguồn cấu hình khác.

Do đó, khi mọi tài nguyên đều cần dùng alias, hãy gán provider rõ ràng cho từng resource/data source hoặc thiết kế một configuration mặc định có chủ đích nếu module có tài nguyên cần dùng nó.

## 4. Provider alias: nhiều cấu hình cho cùng một provider

Một root module có thể cần quản lý nhiều region, tài khoản hoặc endpoint bằng cùng một provider. Khi đó, khai báo nhiều provider configuration và đặt alias cho các configuration bổ sung:

```hcl
variable "primary_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "dr_region" {
  type    = string
  default = "ap-southeast-2"
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "dr"
  region = var.dr_region
}
```

Ở đây, `aws` là configuration mặc định; `aws.dr` là configuration có alias `dr`. Cả hai sử dụng cùng AWS provider plugin, nhưng có thể kết nối đến region khác nhau hoặc sử dụng thông tin xác thực khác nhau.

Resource có thể chọn configuration bằng meta-argument `provider`:

```hcl
resource "aws_s3_bucket" "primary" {
  bucket = "example-primary-data"
}

resource "aws_s3_bucket" "replica" {
  provider = aws.dr
  bucket   = "example-dr-data"
}
```

Resource `primary` sử dụng configuration mặc định; resource `replica` sử dụng `aws.dr`. Meta-argument `provider` nhận tham chiếu provider configuration, không phải chuỗi tên alias.

Alias là tên định danh trong module, không tự động có ý nghĩa toàn cục. Một module có thể dùng alias `dr`, module khác có thể dùng alias `secondary`. Điều quan trọng là module cha ánh xạ đúng configuration của nó sang tên mà child module yêu cầu.

## 5. Provider configuration mặc định được kế thừa như thế nào?

Child module khai báo provider requirement của riêng mình để Terraform biết plugin cần cài và namespace local name được sử dụng. Nếu module cha gọi child module mà không truyền đối số `providers`, child module có thể tự động kế thừa provider configuration mặc định từ module cha theo local name tương ứng.

Ví dụ child module `modules/storage`:

```hcl
# modules/storage/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

# modules/storage/main.tf
resource "aws_s3_bucket" "archive" {
  bucket = var.bucket_name
}
```

Root module gọi child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

module "storage" {
  source      = "./modules/storage"
  bucket_name = "example-archive-bucket"
}
```

Trong trường hợp này, child module dùng provider configuration mặc định `aws` được kế thừa từ root module. Root module chịu trách nhiệm chọn region và cung cấp môi trường xác thực. Child module không cần khai báo lại khối `provider "aws"`.

Kế thừa mặc định giúp module tái sử dụng được ở nhiều môi trường. Cùng một child module có thể nhận configuration mặc định từ root module dev, test hoặc prod mà không phải sửa mã nguồn bên trong module.

## 6. Alias không tự động được kế thừa

Provider configuration có alias không được truyền tự động như configuration mặc định. Nếu child module cần dùng nhiều configuration của cùng provider, root module phải ánh xạ chúng qua meta-argument `providers` trong khối `module`.

Child module khai báo các alias mà nó dự kiến nhận bằng `configuration_aliases` trong provider requirement:

```hcl
# modules/replication/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"

      configuration_aliases = [
        aws.source,
        aws.destination
      ]
    }
  }
}
```

Trong child module, resource sử dụng alias đã khai báo:

```hcl
# modules/replication/main.tf
resource "aws_s3_bucket" "source" {
  provider = aws.source
  bucket   = var.source_bucket_name
}

resource "aws_s3_bucket" "destination" {
  provider = aws.destination
  bucket   = var.destination_bucket_name
}
```

Root module định nghĩa các configuration thật và ánh xạ chúng vào tên alias của child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}

module "replication" {
  source = "./modules/replication"

  source_bucket_name      = "example-primary-bucket"
  destination_bucket_name = "example-dr-bucket"

  providers = {
    aws.source      = aws
    aws.destination = aws.dr
  }
}
```

Trong ánh xạ trên, `aws.source` và `aws.destination` là các configuration alias mà child module khai báo trong `configuration_aliases`. Vế phải `aws` và `aws.dr` là provider configuration có sẵn trong root module. Child module không biết region cụ thể; nó chỉ biết configuration nào dùng cho vai trò source và destination.

Khi một module block có `providers`, đối số này ghi rõ các configuration được truyền vào child module và thay thế hành vi tự động kế thừa mặc định. Nếu child module cần cả configuration mặc định lẫn alias, hãy ánh xạ đầy đủ tất cả configuration cần thiết, bao gồm cả tên provider không alias khi phù hợp.

## 7. Dùng nhiều provider type trong cùng module

Một module có thể cần nhiều loại provider khác nhau, ví dụ AWS để tạo máy chủ và DNS provider để quản lý bản ghi tên miền. Mỗi provider type có requirement riêng, và child module có thể nhận nhiều provider configuration qua `providers` map.

Ví dụ child module yêu cầu AWS và Cloudflare:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }

    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = ">= 4.0"
    }
  }
}
```

Root module cấu hình từng provider và truyền cho child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "cloudflare" {}

module "edge" {
  source = "./modules/edge"

  providers = {
    aws       = aws
    cloudflare = cloudflare
  }
}
```

Trong thực tế, token Cloudflare hoặc thông tin xác thực AWS nên được lấy từ biến môi trường, secret manager hoặc danh tính workload, không ghi trực tiếp trong mã nguồn. Ví dụ trên tập trung vào cách truyền provider configuration giữa các module.

## 8. Giới hạn của module dùng nhiều provider

Module có thể dùng nhiều provider configuration, nhưng cách truyền provider có những giới hạn cần thiết kế từ đầu.

### 8.1. Không tự chọn provider configuration bằng biểu thức động

Meta-argument `provider` của resource cần một tham chiếu provider configuration tĩnh, chẳng hạn `aws.west`. Không thể dùng một biểu thức điều kiện hoặc giá trị từ `each.value` để chọn alias:

```hcl
# Không hợp lệ: provider configuration không thể được chọn động như dữ liệu.
resource "aws_s3_bucket" "example" {
  provider = var.region == "west" ? aws.west : aws.east
  bucket   = var.bucket_name
}
```

Tương tự, giá trị trong `providers` map của module block phải là tham chiếu provider configuration tĩnh. Không thể tạo một map provider alias rồi tra cứu theo tên region ở runtime để chọn configuration cho từng module instance.

Nếu cần triển khai cùng một module ở hai region hoặc hai tài khoản, có thể gọi module nhiều lần với mapping tường minh:

```hcl
module "app_west" {
  source = "./modules/app"

  providers = {
    aws = aws.west
  }
}

module "app_east" {
  source = "./modules/app"

  providers = {
    aws = aws.east
  }
}
```

Mỗi module call có provider mapping xác định ngay trong cấu hình. Cách này dễ xem xét hơn khi số môi trường ít và có danh tính rõ ràng. Nếu có nhiều region hoặc tài khoản cần chọn động, nên xem xét cách chia root module, pipeline hoặc cấu trúc triển khai phù hợp thay vì cố biến provider configuration thành dữ liệu động.

### 8.2. Một module instance không thể dùng `for_each` để chọn provider khác nhau cho từng phần tử

`for_each` và `count` có thể tạo nhiều instance của module, nhưng các instance trong cùng module call dùng cùng provider mapping được khai báo cho module call đó. Không thể đặt một provider configuration khác nhau cho từng phần tử của `for_each` bằng cách đọc trường region trong mỗi phần tử.

Nếu từng region hoặc account cần provider configuration khác nhau, hãy tạo các module call tường minh với mapping riêng hoặc tách thành các root module triển khai độc lập. Cách tổ chức này cũng giúp tách state và quyền triển khai khi các môi trường có vòng đời khác nhau.

### 8.3. Child module không nên tự cấu hình provider cho module cha

Reusable child module nên khai báo provider requirement và nhận provider configuration từ caller. Không nên đặt thông tin region, tài khoản hoặc credential cố định trong child module. Nếu child module tự khai báo khối `provider`, cấu hình đó trở thành provider configuration gắn với module và làm giảm khả năng tái sử dụng.

Module kiểu cũ tự chứa provider configuration không tương thích với các meta-argument `count`, `for_each` và `depends_on` ở module call. Đây là lý do nên chuyển provider configuration lên root module và truyền xuống child module bằng kế thừa mặc định hoặc `providers` map.

### 8.4. Mỗi module phải khai báo provider requirement của riêng mình

Không nên giả định child module sẽ tự hiểu provider chỉ vì root module đã khai báo. Mỗi module cần khai báo local name, source và version constraint cho các provider mà chính nó sử dụng. Với alias, child module phải khai báo `configuration_aliases` tương ứng. Điều này giúp Terraform xác định dependency plugin và kiểm tra cấu hình chính xác.

### 8.5. Provider configuration phải còn tồn tại để quản lý tài nguyên trong state

Terraform cần provider configuration để đọc, cập nhật hoặc hủy resource instance đã tạo. Nếu xóa provider configuration hoặc alias khỏi root module trong khi state vẫn còn tài nguyên tham chiếu đến nó, các thao tác tiếp theo có thể thất bại vì Terraform không còn configuration phù hợp để gọi provider.

Khi ngừng dùng một alias hoặc child module, hãy dọn hoặc chuyển các resource instance liên quan theo kế hoạch trước, xác minh state, rồi mới xóa provider configuration. Không xóa alias chỉ vì resource block đã bị xóa khỏi mã nguồn; state có thể vẫn cần provider đó để hoàn tất việc hủy.

## 9. Cấu trúc ví dụ hoàn chỉnh: một module triển khai ở hai region

Giả sử một root module cần tạo bucket chính ở region thứ nhất và bucket dự phòng ở region thứ hai. Có thể tổ chức cấu hình như sau:

```text
terraform/
  main.tf
  providers.tf
  versions.tf
  variables.tf
  modules/
    replication/
      main.tf
      outputs.tf
      variables.tf
      versions.tf
```

Root module khai báo provider requirements và hai configuration:

```hcl
# versions.tf ở root module
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

```hcl
# providers.tf ở root module
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "backup"
  region = var.backup_region
}
```

Child module khai báo alias và resource cần dùng:

```hcl
# modules/replication/versions.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"

      configuration_aliases = [aws.primary, aws.backup]
    }
  }
}
```

```hcl
# modules/replication/main.tf
resource "aws_s3_bucket" "primary" {
  provider = aws.primary
  bucket   = var.primary_bucket
}

resource "aws_s3_bucket" "backup" {
  provider = aws.backup
  bucket   = var.backup_bucket
}
```

Root module ánh xạ configuration:

```hcl
module "replication" {
  source = "./modules/replication"

  primary_bucket = var.primary_bucket
  backup_bucket  = var.backup_bucket

  providers = {
    aws.primary = aws
    aws.backup  = aws.backup
  }
}
```

Trong cấu hình này, child module nhận hai provider configuration khác nhau, nhưng không tự quyết định region. Root module nắm quyền chọn nơi triển khai và có thể thay đổi region qua biến đầu vào. Khi chạy, cần bảo đảm tên bucket đáp ứng quy tắc toàn cục của S3 và thông tin xác thực có quyền tạo tài nguyên ở cả hai region.

## 10. Kiểm tra cấu hình provider và module

Quy trình kiểm tra cơ bản:

```bash
terraform fmt -check
terraform init
terraform validate
terraform providers
terraform plan
```

`terraform fmt -check` kiểm tra định dạng. `terraform init` tải provider và module theo các requirement. `terraform validate` kiểm tra tính hợp lệ của cấu hình. `terraform providers` hiển thị các provider requirement theo module và provider configuration liên quan đến state. `terraform plan` cho biết các thay đổi dự kiến với provider mapping hiện tại.

Khi có lỗi provider, nên kiểm tra theo thứ tự:

1. `required_providers` trong root và child module có cùng source address phù hợp hay không.
2. Các version constraint có giao nhau và lock file có phù hợp hay không.
3. Resource/data source đang dùng default configuration hay alias nào.
4. Child module có khai báo `configuration_aliases` cho alias cần nhận hay không.
5. `providers` map trong module call có ánh xạ đúng tên alias phía child sang configuration phía parent hay không.
6. Provider configuration cần thiết có còn tồn tại để quản lý các resource instance trong state hay không.

Không nên sửa lỗi bằng cách xóa state hoặc xóa provider configuration một cách vội vàng. Trước tiên cần xác định resource nào đang tham chiếu configuration bị thiếu và lập kế hoạch chuyển đổi hoặc hủy tài nguyên có kiểm soát.

## 11. Nguyên tắc thiết kế module với provider

- Đặt provider configuration ở root module để root module quyết định region, account, subscription, project và thông tin kết nối.
- Trong mỗi module, khai báo `required_providers` với source address và version constraint phù hợp.
- Để child module nhận provider mặc định qua cơ chế kế thừa khi chỉ cần một configuration cho mỗi provider type.
- Dùng alias và `configuration_aliases` khi child module thực sự cần nhiều configuration của cùng provider type.
- Truyền alias qua `providers` map và đặt tên theo vai trò, ví dụ `aws.source`, `aws.destination`, thay vì chỉ dựa vào tên region khó hiểu.
- Không đưa credential vào mã nguồn; dùng danh tính workload hoặc secret manager.
- Tránh child module tự khai báo provider configuration nếu module cần tái sử dụng hoặc dùng `count`, `for_each`, `depends_on`.
- Giữ provider configuration đến khi các resource instance phụ thuộc đã được dọn hoặc chuyển đổi xong.
- Khi cần triển khai nhiều region/account với mapping khác nhau, dùng các module call tường minh hoặc tách root module và state phù hợp.

## 12. Kết luận

Provider requirement cho biết Terraform cần plugin nào và phiên bản nào; provider configuration cho biết cách plugin kết nối và hoạt động trong một môi trường. Root module thường sở hữu các configuration mặc định và alias. Child module khai báo requirement của riêng mình, có thể kế thừa configuration mặc định hoặc nhận alias qua `providers` map cùng `configuration_aliases`.

Module dùng nhiều provider configuration cần được thiết kế có chủ đích. Alias không tự động kế thừa, provider mapping phải tĩnh, các instance của một module call không thể chọn configuration khác nhau theo từng phần tử, và provider configuration phải còn tồn tại để quản lý tài nguyên trong state. Hiểu rõ các quy tắc này giúp module tái sử dụng được giữa nhiều tài khoản và region mà vẫn giữ quyền kiểm soát triển khai ở root module.
