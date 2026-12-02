# Quản lý nhiều tài khoản hoặc nhiều vùng với ranh giới state rõ ràng

Khi một hệ thống Terraform triển khai trên nhiều tài khoản cloud hoặc nhiều vùng địa lý, cấu hình cần xác định rõ tài nguyên nào thuộc phạm vi quản lý của từng state. Nếu gom mọi môi trường, tài khoản và vùng vào một state lớn, một lần thay đổi nhỏ có thể kéo theo kế hoạch rất rộng, tăng quyền truy cập cần thiết và làm nhiều nhóm phụ thuộc vào cùng một nhịp triển khai. Nếu chia state quá nhỏ, việc quản lý phụ thuộc, đầu ra và quy trình phát hành lại trở nên phức tạp.

Thiết kế tốt cần cân bằng ba ranh giới: **provider** xác định Terraform gọi API ở tài khoản và vùng nào; **state** xác định tập tài nguyên Terraform cùng quản lý; **module** đóng gói logic cấu hình có thể tái sử dụng. Ba khái niệm này liên quan nhưng không thay thế nhau. Provider alias không tạo ra state riêng, còn việc tạo nhiều workspace không tự động tạo ranh giới bảo mật giữa các tài khoản.

Sau bài học, người học có thể:

- Chọn ranh giới state theo môi trường, tài khoản, vùng, nhóm dịch vụ và quyền sở hữu.
- Cấu hình provider cho nhiều tài khoản hoặc vùng, bao gồm alias và assume role.
- Thiết kế backend key riêng và quy trình CI/CD cho từng state.
- Chia sẻ thông tin giữa các state mà không tạo phụ thuộc vòng hoặc cấp quyền đọc quá rộng.
- Nhận diện các lỗi thường gặp khi triển khai nhiều tài khoản, nhiều vùng và refactor state.

## 1. Phân biệt provider, state và module

Terraform cần ba lớp cấu trúc để triển khai một hệ thống lớn:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Provider configuration | Chọn API, thông tin xác thực, tài khoản và vùng đích cho thao tác tài nguyên | AWS account `123456789012`, region `ap-southeast-1` |
| State | Lưu ánh xạ địa chỉ Terraform với các đối tượng thật mà state đó quản lý | State của mạng production tại `ap-southeast-1` |
| Module | Đóng gói tài nguyên và logic cấu hình để gọi lại | Module tạo VPC, subnet và route table |

Một cấu hình có thể khai báo nhiều provider configuration bằng `alias`. Một lần chạy Terraform vẫn dùng một state backend và một workspace tại một thời điểm. Vì vậy, hai provider alias trong cùng root module có thể quản lý tài nguyên ở hai tài khoản, nhưng các tài nguyên đó vẫn nằm trong cùng state.

Ngược lại, hai root module độc lập có thể dùng cùng một module nguồn, nhưng mỗi root module khởi tạo với backend key khác nhau và có state riêng. Đây thường là cách phù hợp khi các môi trường hoặc vùng cần triển khai, phân quyền, phê duyệt và phục hồi độc lập.

## 2. Chọn ranh giới state theo vòng đời và quyền sở hữu

### 2.1. Các chiều cần cân nhắc

Không có một công thức duy nhất cho mọi tổ chức. Trước khi tách state, hãy xem xét:

- **Môi trường:** development, staging và production thường cần quyền truy cập, lịch phát hành và mức độ bảo vệ khác nhau.
- **Tài khoản:** tài khoản security, logging, shared services và workload thường có nhóm sở hữu và chính sách quyền riêng.
- **Vùng:** mỗi vùng có thể có endpoint, quota, mạng, dữ liệu và quy trình phục hồi riêng.
- **Nhóm dịch vụ:** mạng nền, identity, database và ứng dụng có thể có vòng đời thay đổi khác nhau.
- **Quyền sở hữu:** nhóm nào được phép đọc, lập kế hoạch và áp dụng thay đổi cho tập tài nguyên đó?
- **Phạm vi ảnh hưởng:** nếu state bị lỗi hoặc một lần apply thất bại, bao nhiêu hệ thống bị ảnh hưởng?

Một state nên chứa những tài nguyên có quan hệ vận hành chặt chẽ, thường được thay đổi cùng nhau và có cùng ranh giới tin cậy. Không nên tách state chỉ vì muốn mỗi resource có một file riêng; điều đó tạo quá nhiều điểm phối hợp và làm tăng số lượng hợp đồng dữ liệu giữa các state.

### 2.2. Ví dụ bố trí state

Một hệ thống có hai môi trường, hai tài khoản workload và hai vùng có thể tổ chức như sau:

| Phạm vi | Backend key minh họa | Mục đích |
|---|---|---|
| Production, account payments, vùng Singapore, network | `prod/payments/ap-southeast-1/network.tfstate` | VPC và mạng của workload payments |
| Production, account payments, vùng Singapore, application | `prod/payments/ap-southeast-1/app.tfstate` | Compute và tài nguyên ứng dụng |
| Production, account payments, vùng Sydney, network | `prod/payments/ap-southeast-2/network.tfstate` | Mạng cho vùng dự phòng hoặc vùng thứ hai |
| Production, account payments, vùng Sydney, application | `prod/payments/ap-southeast-2/app.tfstate` | Compute và tài nguyên ứng dụng ở vùng thứ hai |
| Staging, account staging, vùng Singapore, platform | `staging/platform/ap-southeast-1/platform.tfstate` | Tài nguyên phục vụ kiểm thử |
| Shared services, account dùng chung, vùng Singapore | `shared/services/ap-southeast-1/shared.tfstate` | Dịch vụ dùng chung theo phạm vi được xác định |

Các tên key chỉ là ví dụ. Tổ chức có thể chọn một state cho cả network và application nếu chúng do cùng một nhóm sở hữu, có cùng vòng đời và cần thay đổi cùng nhau. Nếu mạng được quản lý bởi nhóm platform độc lập, tách state giúp giới hạn quyền ghi và phạm vi tác động.

### 2.3. Cấu trúc thư mục root module

Một cách tổ chức phổ biến là tách cấu hình triển khai thực tế (*live configuration*) khỏi module tái sử dụng:

```text
terraform/
  modules/
    network/
    application/
    database/
  live/
    production/
      payments/
        ap-southeast-1/
          network/
          application/
        ap-southeast-2/
          network/
          application/
    staging/
      platform/
        ap-southeast-1/
          platform/
    shared-services/
      ap-southeast-1/
        foundation/
```

Mỗi thư mục triển khai là một root module có thể có backend key, biến đầu vào, provider configuration và pipeline riêng. Các root module gọi module nguồn để tái sử dụng logic, nhưng không chia sẻ state chỉ vì cùng dùng một module.

## 3. Tách backend key cho từng state

Với nhóm làm việc chung, remote backend giúp lưu state tập trung, hỗ trợ kiểm soát truy cập và khóa khi nhiều người cùng thao tác. Mỗi root module độc lập phải trỏ tới một vị trí state riêng. Với S3 backend, có thể dùng cấu hình backend một phần trong HCL:

```hcl
terraform {
  backend "s3" {}
}
```

Ví dụ file cấu hình backend dành cho state network production ở vùng Singapore:

```hcl
bucket  = "company-terraform-state"
key     = "prod/payments/ap-southeast-1/network.tfstate"
region  = "ap-southeast-1"
encrypt = true
```

Khởi tạo root module với file backend tương ứng:

```bash
terraform init -backend-config=backend-prod-payments-sg.hcl
```

File backend dành cho application, vùng Sydney hoặc staging phải có key riêng. Không dùng chung một key cho nhiều root module vì các lần ghi có thể ghi đè state của nhau hoặc làm các pipeline thao tác trên cùng một tập tài nguyên ngoài dự kiến.

Giá trị `region` trong cấu hình S3 backend là vùng lưu bucket state. Nó có thể khác vùng mà AWS provider dùng để tạo tài nguyên. Backend và provider là hai cấu hình riêng, có thể cần danh tính hoặc vai trò truy cập khác nhau.

Không đặt access key, secret key hoặc token dài hạn trong file backend được commit vào repository. Dùng workload identity, biến môi trường, profile hoặc cơ chế xác thực được tổ chức phê duyệt. Bật mã hóa, versioning, phân quyền tối thiểu và cơ chế khóa phù hợp cho nơi lưu state.

## 4. Cấu hình nhiều tài khoản và nhiều vùng bằng provider alias

### 4.1. Một root module điều phối hai phạm vi

Khi hai nhóm tài nguyên cần được quản lý trong cùng một lần thay đổi, root module có thể khai báo nhiều provider configuration. Ví dụ sau dùng AWS provider để tạo tài nguyên ở tài khoản chính và tài khoản phục hồi:

```hcl
variable "primary_account_id" {
  type = string
}

variable "primary_role_arn" {
  type = string
}

variable "primary_region" {
  type = string
}

variable "dr_account_id" {
  type = string
}

variable "dr_role_arn" {
  type = string
}

variable "dr_region" {
  type = string
}

provider "aws" {
  region              = var.primary_region
  allowed_account_ids = [var.primary_account_id]

  assume_role {
    role_arn = var.primary_role_arn
  }
}

provider "aws" {
  alias               = "dr"
  region              = var.dr_region
  allowed_account_ids = [var.dr_account_id]

  assume_role {
    role_arn = var.dr_role_arn
  }
}

module "primary_network" {
  source = "../../../../../modules/network"

  providers = {
    aws = aws
  }

  network_name = "primary"
}

module "dr_network" {
  source = "../../../../../modules/network"

  providers = {
    aws = aws.dr
  }

  network_name = "disaster-recovery"
}
```

`allowed_account_ids` giúp provider từ chối làm việc nếu danh tính thực tế không thuộc tài khoản được khai báo. Đây là lớp bảo vệ bổ sung chống triển khai nhầm account. Các role trong ví dụ cần có trust policy cho phép danh tính CI/CD hoặc người vận hành assume role, đồng thời chỉ cấp quyền tối thiểu cho tài nguyên cần quản lý.

Root module truyền provider configuration vào module con qua thuộc tính `providers`. Module con dùng provider `aws` được ánh xạ từ root module; module con tái sử dụng không nên tự nhúng thông tin tài khoản hay region cố định.

### 4.2. Quy ước trong module con

Module con nên khai báo provider source và version constraint, nhưng để root module cấp cấu hình xác thực và vùng:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

variable "vpc_cidr" {
  type = string
}

variable "network_name" {
  type = string
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = var.network_name
  }
}
```

Ràng buộc phiên bản trên chỉ minh họa cách khai báo khoảng tương thích; dự án thực tế cần chọn và kiểm thử phiên bản provider phù hợp, đồng thời commit `.terraform.lock.hcl` để các lần khởi tạo có lựa chọn provider nhất quán. Module con không nên khai báo provider block riêng để giữ khả năng tái sử dụng và tương thích với module `for_each` hoặc `count`.

Nếu một module con thật sự cần hai cấu hình provider cùng loại, module phải khai báo alias được chấp nhận trong `configuration_aliases`, rồi root module ánh xạ từng alias qua `providers`. Chỉ thêm alias khi logic module thực sự cần thao tác trên nhiều phạm vi cùng lúc.

Ví dụ module con cần provider thứ hai để cấu hình một tài nguyên ở vùng replica:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.replica]
    }
  }
}

data "aws_caller_identity" "replica" {
  provider = aws.replica
}
```

Ở root module, ánh xạ cấu hình provider cho cả tên mặc định và alias mà module con yêu cầu:

```hcl
module "replication" {
  source = "../../../../../modules/replication"

  providers = {
    aws         = aws
    aws.replica = aws.dr
  }
}
```

### 4.3. Khi nào nên dùng root module và state riêng?

Provider alias phù hợp khi một thay đổi có quan hệ chặt chẽ cần tác động tới nhiều account hoặc region cùng lúc, ví dụ cấu hình một quan hệ replication giữa hai vùng. Nếu các vùng có lịch phát hành, quyền sở hữu hoặc phương án phục hồi độc lập, nên dùng root module và state riêng cho từng vùng.

Không nên đặt hàng trăm tài nguyên thuộc nhiều nhóm và tài khoản vào một state chỉ để có thể tham chiếu provider alias. State lớn làm tăng phạm vi quyền truy cập, thời gian plan và hậu quả của một thao tác sai. Một lần apply cũng có thể thành công một phần: tài nguyên ở account thứ nhất đã thay đổi trong khi API của account thứ hai gặp lỗi.

## 5. Quản lý thông tin xác thực và ranh giới tin cậy

Mỗi tài khoản nên có role triển khai riêng hoặc một cơ chế liên kết danh tính được kiểm soát. Pipeline lấy danh tính từ workload identity/OIDC hoặc cơ chế xác thực tập trung, sau đó assume role vào đúng account. Hạn chế cấp quyền trực tiếp bằng access key dài hạn cho từng developer.

Các nguyên tắc cần áp dụng:

- Dùng role riêng theo môi trường hoặc phạm vi dịch vụ khi cần tách quyền ghi.
- Giới hạn trust policy theo danh tính, repository, branch, môi trường CI/CD hoặc điều kiện tương ứng của nền tảng.
- Tách quyền đọc state khỏi quyền ghi state và quyền thay đổi hạ tầng nếu hệ thống hỗ trợ.
- Kiểm tra account ID, subscription ID hoặc project ID trước khi thao tác.
- Không dùng cùng một danh tính production cho staging chỉ để đơn giản hóa cấu hình.
- Lưu audit log cho thao tác assume role và thao tác thay đổi tài nguyên.

Tên profile hoặc tên role không đủ để chứng minh đang ở đúng account. Hãy kiểm tra danh tính thực tế bằng provider guard như `allowed_account_ids` và thông tin caller identity trong quy trình xác minh. Region cũng phải được khai báo tường minh; tránh phụ thuộc vào region mặc định từ máy developer hoặc runner.

## 6. Chia sẻ đầu ra giữa các state

Khi state application cần biết ID subnet do state network quản lý, có thể sử dụng `terraform_remote_state` để đọc output của state nền:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "prod/payments/ap-southeast-1/network.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source = "../../modules/application"

  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Đây là ví dụ về cách truyền output, không phải lời khuyên cấp quyền đọc state một cách rộng rãi. Người có quyền đọc remote state object thường có thể đọc toàn bộ nội dung state ở backend, không chỉ những output được tham chiếu. State có thể chứa dữ liệu nhạy cảm. Nếu nhóm application không được phép đọc state network, hãy xuất thông tin cần thiết qua một kênh chia sẻ có kiểm soát hơn, chẳng hạn Parameter Store, service catalog, DNS hoặc artifact đầu ra đã được giới hạn.

Giữ hợp đồng giữa các state nhỏ và ổn định. Chỉ xuất các giá trị cần thiết như VPC ID, subnet ID hoặc endpoint. Tránh để state A đọc state B, trong khi state B lại đọc output của A; phụ thuộc vòng khiến thứ tự triển khai và phục hồi khó xác định.

Nếu cần thay đổi cấu trúc output, hãy cập nhật theo hướng tương thích: bổ sung output mới, cập nhật consumer, quan sát các pipeline đã chuyển đổi rồi mới loại bỏ output cũ. Không đổi tên hoặc xóa output dùng chung mà chưa xác định toàn bộ consumer.

## 7. Thiết kế CI/CD theo từng state

Mỗi root module và state nên có một pipeline hoặc một job có tham số rõ ràng. Pipeline có thể dùng ma trận môi trường/tài khoản/vùng, nhưng mỗi job cần xác định tường minh:

- Thư mục root module và phiên bản Terraform.
- Backend config và key của state.
- Danh tính CI/CD được phép truy cập account đích.
- Biến region, account ID và các giá trị đầu vào.
- File plan, người phê duyệt và phạm vi áp dụng.
- Cơ chế khóa state và giới hạn chạy đồng thời cho cùng state.

Ví dụ một chuỗi bước ở mức khái niệm:

```text
Chọn root module: live/production/payments/ap-southeast-1/network
Lấy danh tính CI/CD và assume role đúng account
terraform init với backend config tương ứng
Kiểm tra workspace, account ID và region
terraform plan -out=tfplan
Lưu plan ở nơi được bảo vệ và yêu cầu phê duyệt
terraform apply tfplan
Kiểm tra output và trạng thái tài nguyên
```

Không dùng cùng một plan file cho hai account hoặc hai region. Plan được tạo trong ngữ cảnh cấu hình, provider, biến và state cụ thể; cần tạo lại nếu một trong các yếu tố đó thay đổi. Plan file cũng có thể chứa dữ liệu nhạy cảm, nên phải bảo vệ quyền truy cập và thời hạn lưu trữ.

CI/CD nên khóa hoặc tuần tự hóa các lần apply cùng một state. Các state độc lập có thể chạy song song nếu không có phụ thuộc vận hành hoặc giới hạn API chung gây ảnh hưởng. Nếu state ứng dụng phụ thuộc state mạng, pipeline cần thể hiện thứ tự: triển khai nền tảng trước, sau đó mới triển khai consumer. Tránh dùng một job tổng hợp có quyền production trên mọi tài khoản nếu không cần thiết.

## 8. Xử lý tài nguyên dùng chung và tài nguyên toàn cục

Một số thành phần được dùng ở nhiều vùng hoặc nhiều tài khoản nhưng không nhất thiết phải nhân bản ở mọi nơi. Ví dụ, tổ chức có thể có tài khoản quản lý DNS, tài khoản logging tập trung, mạng hub hoặc kho artifact dùng chung. Hãy xác định tài nguyên nào là:

- **Theo vùng:** VPC, subnet, route table, compute, database và nhiều dịch vụ có endpoint theo region.
- **Theo tài khoản:** IAM role, policy, account baseline, một số cấu hình bảo mật và logging.
- **Dùng chung hoặc toàn cục:** DNS zone, registry trung tâm, danh mục dịch vụ hoặc tài nguyên được nền tảng quản lý tập trung.

Không giả định một resource có tên giống nhau ở hai vùng là cùng một đối tượng. Cũng không giả định resource toàn cục có thể được tạo lặp trong mỗi state. Xác minh phạm vi của dịch vụ và provider resource trước khi chọn state sở hữu. Một đối tượng thật chỉ nên có một địa chỉ Terraform chịu trách nhiệm quản lý trong cùng mô hình vận hành.

## 9. Các lỗi thường gặp khi quản lý nhiều account và region

| Lỗi | Nguyên nhân | Cách phòng tránh hoặc xử lý |
|---|---|---|
| Tạo tài nguyên nhầm account | Dùng credential hoặc profile mặc định không đúng | Assume role tường minh, đặt `allowed_account_ids`, kiểm tra caller identity trước plan/apply |
| Tạo tài nguyên nhầm region | Dựa vào region mặc định của runner hoặc máy cá nhân | Khai báo region trong provider và kiểm tra lại trong pipeline |
| Nhiều root module dùng chung backend key | Sao chép file backend mà quên đổi key | Quy ước key chứa môi trường, account, region và nhóm dịch vụ; kiểm tra key trong review |
| Nghĩ provider alias tạo state riêng | Nhầm lẫn provider và state | Tách root module/backend key nếu cần vòng đời và quyền truy cập độc lập |
| Module con gọi sai provider | Không truyền alias qua `providers` hoặc module tự cấu hình provider | Khai báo mapping ở root và giữ module con có thể tái sử dụng |
| Một state quá lớn | Gom nhiều nhóm sở hữu và nhiều vòng đời vào cùng state | Tách theo quyền sở hữu và blast radius, lập kế hoạch migration có backup |
| Quá nhiều state nhỏ | Chia theo từng resource hoặc từng thuộc tính | Gom các tài nguyên thường thay đổi cùng nhau và giảm số hợp đồng output |
| Phụ thuộc vòng giữa các state | Các root module đọc output lẫn nhau | Thiết kế hướng phụ thuộc một chiều, tách lớp nền và consumer |
| Lộ thông tin nhạy cảm qua remote state | Consumer được cấp quyền đọc state chỉ để lấy vài output | Dùng kênh chia sẻ output hẹp hơn hoặc state không chứa bí mật |
| Apply đồng thời gây xung đột | Nhiều pipeline thao tác cùng state hoặc tài nguyên dùng chung | Dùng state locking, CI concurrency và thứ tự triển khai rõ ràng |
| Drift giữa các vùng | Thay đổi thủ công hoặc triển khai không đồng nhất | Chạy plan riêng từng vùng, quản lý phiên bản module và phát hành có kiểm soát |
| Khó phục hồi sau lỗi một vùng | State và quy trình failover không được kiểm thử | Giữ state tách biệt, backup và diễn tập phục hồi/failover định kỳ |

## 10. Thay đổi ranh giới state an toàn

Khi một state cần được tách theo tài khoản, vùng hoặc nhóm sở hữu, đây là một hoạt động migration có rủi ro. Không chỉ di chuyển file backend hoặc sao chép object state rồi để hai state cùng quản lý một tài nguyên.

Quy trình migration nên gồm:

1. Kiểm kê resource addresses, ID thực tế, phụ thuộc và nhóm sở hữu trong state hiện tại.
2. Xác định state đích, backend key, provider configuration, quyền và output contract.
3. Tạo backup có thể phục hồi và đóng băng các pipeline ghi state liên quan.
4. Chọn cách chuyển binding phù hợp: chuyển địa chỉ bằng `moved` block hoặc `terraform state mv`, hoặc import vào state đích sau khi gỡ binding khỏi state nguồn theo một quy trình đã kiểm soát.
5. Đảm bảo tại mỗi thời điểm chỉ một state chịu trách nhiệm quản lý một đối tượng.
6. Chạy plan riêng cho state nguồn và state đích; xác nhận không có create/destroy ngoài dự kiến.
7. Cập nhật consumer, pipeline, quyền backend và tài liệu vận hành.
8. Chỉ mở lại apply sau khi có người rà soát độc lập và xác nhận phương án rollback.

Việc chuyển tài nguyên giữa hai state remote có thể cần nhiều bước và cơ chế khác nhau tùy backend, phiên bản Terraform và công cụ quản lý. Hãy thử trước trên bản sao hoặc môi trường kiểm thử. Không chỉnh sửa JSON state bằng tay để thay thế quy trình migration.

## 11. Bài tập thiết kế

Một công ty có ba tài khoản: `shared-services`, `production` và `staging`. Ứng dụng payments cần chạy tại Singapore và Sydney. Mạng do nhóm platform quản lý; nhóm ứng dụng chỉ được phép triển khai compute và database trong các subnet đã cấp. Tài khoản shared-services quản lý logging và DNS dùng chung. Production cần phê duyệt trước apply, staging có thể triển khai tự động.

Hãy đề xuất thiết kế theo các câu hỏi:

1. Nên có những root module và state nào? Tài nguyên nào thuộc state theo account, region hoặc dịch vụ?
2. Pipeline cần assume role nào khi triển khai network, application, logging và DNS?
3. Khi nào dùng provider alias trong một root module, khi nào tạo root module/state riêng cho từng vùng?
4. Làm sao truyền subnet ID và endpoint từ state platform sang state application mà không cấp quyền đọc state quá rộng?
5. Làm thế nào để staging tự động triển khai trong khi production cần phê duyệt?
6. Nếu region Sydney thất bại, làm sao phục hồi region đó mà không tác động state Singapore?

Một thiết kế hợp lý có thể tách state network theo account và region do nhóm platform sở hữu; state application theo môi trường, account, region và dịch vụ; state logging/DNS theo phạm vi dùng chung. Các pipeline dùng role riêng, kiểm tra account ID và region trước plan/apply. State application nhận subnet ID qua hợp đồng output được kiểm soát. Mỗi vùng có backend key và lock riêng; lỗi tại Sydney không buộc phải thay đổi state Singapore. Production có bước phê duyệt, staging dùng cùng module đã kiểm thử nhưng có biến và quyền riêng.

## 12. Ghi nhớ

Provider configuration quyết định Terraform thao tác ở đâu; state xác định Terraform đang quản lý tập đối tượng nào; module giúp tái sử dụng logic. Hãy chọn state theo vòng đời, quyền sở hữu và phạm vi ảnh hưởng; dùng backend key riêng cho từng ranh giới; kiểm tra account và region trước khi triển khai; chia sẻ output theo hợp đồng nhỏ; và tổ chức pipeline độc lập có khóa cùng thứ tự phụ thuộc rõ ràng. Provider alias hữu ích cho một thay đổi điều phối nhiều phạm vi, còn các môi trường hoặc vùng cần vận hành độc lập nên có root module và state riêng.
