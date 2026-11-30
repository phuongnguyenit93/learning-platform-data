# Quản lý nhiều tài khoản hoặc vùng bằng provider alias và module composition

Một hệ thống có thể cần triển khai tài nguyên ở nhiều tài khoản cloud, nhiều region hoặc nhiều môi trường có quyền truy cập khác nhau. Terraform hỗ trợ mô hình này bằng provider configuration và alias: cùng một provider source có thể có nhiều cấu hình với thông tin xác thực, tài khoản hoặc region khác nhau. Root module sau đó kết hợp các child module và truyền đúng provider configuration cho từng module.

Thiết kế tốt cần làm rõ ba lớp: provider configuration xác định Terraform gọi API bằng danh tính và vùng nào; module đóng gói một phần hạ tầng có giao diện input/output; root module composition kết nối các module và quyết định provider nào được dùng ở từng nơi. Provider alias không tạo state riêng, không tự cấp quyền cross-account và cũng không thay thế quy trình phân tách môi trường.

## 1. Khi nào cần nhiều provider configuration?

Một root module có thể cần nhiều cấu hình của cùng provider trong các trường hợp:

- Triển khai cùng một ứng dụng ở hai region để tăng khả năng sẵn sàng.
- Tạo tài nguyên nền tảng trong tài khoản shared-services và workload trong tài khoản ứng dụng.
- Quản lý tài nguyên ở tài khoản production và security/audit bằng các role khác nhau.
- Sao chép dữ liệu từ region chính sang region dự phòng.
- Đọc dữ liệu từ một tài khoản trung tâm nhưng tạo tài nguyên trong tài khoản khác.

Ví dụ, cùng provider AWS có thể được cấu hình cho tài khoản production ở Singapore và region dự phòng ở Tokyo. Terraform cần biết rõ resource nào dùng cấu hình nào để tránh tạo nhầm tài nguyên ở sai tài khoản hoặc region.

## 2. Khai báo provider alias tại root module

Provider configuration thường được khai báo ở root module. Một cấu hình không có alias là cấu hình mặc định; các cấu hình bổ sung có alias riêng:

~~~hcl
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
  alias  = "tokyo"
  region = "ap-northeast-1"
}
~~~

Trong ví dụ, aws là provider configuration mặc định và aws.tokyo là cấu hình có alias. Resource không chỉ định provider sẽ dùng cấu hình mặc định; resource cần tạo ở Tokyo phải chỉ định alias:

~~~hcl
resource "aws_s3_bucket" "singapore_logs" {
  bucket = "example-singapore-logs"
}

resource "aws_s3_bucket" "tokyo_logs" {
  provider = aws.tokyo
  bucket   = "example-tokyo-logs"
}
~~~

Tên alias là định danh tĩnh do người viết chọn. Nó không phải input variable và không phải tên tài khoản do AWS tự phát hiện. Hãy dùng tên có ý nghĩa như production, security, singapore hoặc disaster_recovery để người review nhận biết phạm vi của từng cấu hình.

## 3. Kết hợp alias với nhiều tài khoản bằng assume role

Để triển khai cross-account, danh tính chạy Terraform thường xác thực ban đầu bằng workload identity, profile hoặc cơ chế được tổ chức phê duyệt, sau đó assume role trong từng tài khoản đích. Mỗi alias có thể dùng một role ARN và region riêng:

~~~hcl
provider "aws" {
  alias  = "production_sg"
  region = "ap-southeast-1"

  assume_role {
    role_arn = "arn:aws:iam::111122223333:role/TerraformDeploy"
  }
}

provider "aws" {
  alias  = "production_jp"
  region = "ap-northeast-1"

  assume_role {
    role_arn = "arn:aws:iam::444455556666:role/TerraformDeploy"
  }
}
~~~

Hai cấu hình dùng cùng provider source nhưng assume role ở hai tài khoản và region khác nhau. Để hoạt động, danh tính gốc phải được phép gọi sts:AssumeRole; trust policy của role đích phải tin cậy danh tính đó; role đích phải có quyền cần thiết đối với resource mà module tạo.

Không nhúng access key hoặc secret key dài hạn vào HCL. Dùng environment variables, shared credentials/configuration, OIDC/workload identity hoặc cơ chế xác thực do nền tảng CI/CD hỗ trợ. Role nên có quyền tối thiểu, giới hạn theo môi trường và được audit.

## 4. Xác minh danh tính và region của từng alias

Khi quản lý nhiều tài khoản, cần xác minh provider configuration đang trỏ tới đúng account trước khi apply. Data source aws_caller_identity có thể đọc account ID theo từng alias:

~~~hcl
data "aws_caller_identity" "production_sg" {
  provider = aws.production_sg
}

data "aws_caller_identity" "production_jp" {
  provider = aws.production_jp
}

output "deployment_accounts" {
  value = {
    singapore = data.aws_caller_identity.production_sg.account_id
    tokyo     = data.aws_caller_identity.production_jp.account_id
  }
}
~~~

Có thể thêm validation ở pipeline để đối chiếu account ID mong đợi với account ID thực tế trước khi cho phép apply. Output chỉ nên công bố metadata cần thiết; không xuất credential hoặc token. Với region, hãy kiểm tra provider configuration và các thuộc tính region-specific của tài nguyên trong plan.

## 5. Chỉ định provider cho resource và data source

Resource hoặc data source có thể chọn provider configuration bằng meta-argument provider:

~~~hcl
data "aws_vpc" "shared" {
  provider = aws.production_sg
  id       = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  provider = aws.production_sg

  name   = "catalog-api"
  vpc_id = data.aws_vpc.shared.id
}

resource "aws_s3_bucket" "replica" {
  provider = aws.production_jp
  bucket   = "example-catalog-replica"
}
~~~

provider nhận tham chiếu provider configuration như aws.production_sg, không nhận chuỗi "aws.production_sg" hoặc tên alias từ biến. Tham chiếu này được Terraform xử lý khi xây dựng dependency graph, nên phải xác định tĩnh trong cấu hình.

Nếu resource không chỉ định provider, Terraform dùng provider configuration mặc định cùng local provider name. Khi mọi provider configuration đều có alias, Terraform có thể tạo một cấu hình mặc định rỗng ngầm định; resource vô tình bỏ provider có thể thất bại vì thiếu region hoặc credential. Nên khai báo cấu hình mặc định có chủ đích hoặc chỉ định alias rõ ràng cho các resource cần dùng.

## 6. Module composition: root module kết nối các module chuyên trách

Module composition là cách root module kết hợp các child module có trách nhiệm riêng thành một hệ thống hoàn chỉnh. Ví dụ, một root module có thể gọi module network, application và monitoring. Mỗi module nhận input rõ ràng, công bố output cần thiết và được cấp provider configuration phù hợp.

~~~hcl
module "network_singapore" {
  source = "./modules/network"

  providers = {
    aws = aws.production_sg
  }

  name       = "catalog-sg"
  cidr_block = "10.50.0.0/16"
}

module "application_singapore" {
  source = "./modules/application"

  providers = {
    aws = aws.production_sg
  }

  name   = "catalog-api"
  vpc_id = module.network_singapore.vpc_id
}
~~~

Root module quyết định cả hai module chạy ở tài khoản/region Singapore. Tham chiếu module.network_singapore.vpc_id truyền dữ liệu giữa module và tự tạo dependency cần thiết. Không cần thêm depends_on nếu quan hệ đã được thể hiện bằng input/output.

Module composition giúp tách phần triển khai theo trách nhiệm và tái sử dụng module ở nhiều môi trường. Tuy nhiên, mỗi lần gọi module vẫn tạo resource instance thuộc state của root module đang gọi; dùng cùng source không đồng nghĩa dùng chung state hoặc cùng ownership với một root module khác.

## 7. Truyền provider configuration qua providers map

Khi gọi child module, root module có thể ánh xạ provider configuration của mình sang local provider name mà child module sử dụng:

~~~hcl
module "network_japan" {
  source = "./modules/network"

  providers = {
    aws = aws.production_jp
  }

  name       = "catalog-jp"
  cidr_block = "10.60.0.0/16"
}
~~~

Trong module con, resource dùng provider local name aws như bình thường:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
~~~

Giá trị bên trái của providers là tên provider mà child module yêu cầu; giá trị bên phải là provider configuration của parent. Nhờ ánh xạ này, child module không cần biết alias ở root có tên gì hoặc tài khoản đích là tài khoản nào.

Nếu child module không có providers map, Terraform có thể tự động kế thừa provider configuration mặc định từ parent. Provider configuration có alias không tự động được kế thừa. Khi dùng providers map tường minh, hãy liệt kê đầy đủ các provider configuration mà child module cần, bao gồm cấu hình mặc định được ánh xạ tới alias nếu cần.

## 8. Child module cần nhiều provider configuration

Một module có thể cần hai cấu hình của cùng provider, ví dụ tạo bucket ở region chính và một bucket replica ở region dự phòng. Child module phải khai báo alias mà nó cần trong configuration_aliases:

~~~hcl
# modules/replicated-storage/versions.tf
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.replica]
    }
  }
}
~~~

Trong module con, resource phụ sử dụng alias đã khai báo:

~~~hcl
# modules/replicated-storage/main.tf
resource "aws_s3_bucket" "primary" {
  bucket = var.primary_bucket_name
}

resource "aws_s3_bucket" "replica" {
  provider = aws.replica
  bucket   = var.replica_bucket_name
}
~~~

Root module truyền cả hai provider configuration:

~~~hcl
module "catalog_storage" {
  source = "./modules/replicated-storage"

  providers = {
    aws         = aws.production_sg
    aws.replica = aws.production_jp
  }

  primary_bucket_name = "catalog-primary-sg"
  replica_bucket_name = "catalog-replica-jp"
}
~~~

Ở đây aws và aws.replica là tên provider configuration trong phạm vi child module. Chúng được ánh xạ lần lượt tới aws.production_sg và aws.production_jp ở root. configuration_aliases chỉ khai báo yêu cầu provider; nó không tạo credential, region hoặc role. Những cấu hình thực tế vẫn do root module cung cấp.

Ví dụ này tập trung vào việc ánh xạ provider. Để triển khai S3 replication thực tế, còn cần bật versioning cho hai bucket, tạo IAM role/policy và khai báo replication configuration theo yêu cầu của AWS provider.

## 9. Không khai báo provider configuration bên trong reusable child module

Module dùng lại nên khai báo required_providers và các configuration_aliases cần thiết, nhưng để root module cung cấp provider configuration. Tránh đặt block provider có cấu hình cụ thể bên trong module con:

~~~hcl
# Không nên đặt cấu hình provider cụ thể trong reusable child module
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Nếu child module tự khai báo provider configuration, module đó trở thành module kiểu legacy và có thể bị hạn chế khi dùng count, for_each hoặc depends_on trên module call. Nó cũng làm giảm khả năng root module kiểm soát tài khoản, region và credential.

Thiết kế module con nên tập trung vào resource, data source, input variable và output. Root module hoặc lớp composition chịu trách nhiệm cấu hình provider, chọn alias và quyết định nơi triển khai.

## 10. Gọi cùng một module cho nhiều region hoặc account

Khi danh sách môi trường đã biết, có thể gọi cùng module source nhiều lần với provider alias khác nhau:

~~~hcl
module "application_sg" {
  source = "./modules/application"

  providers = {
    aws = aws.production_sg
  }

  environment = "production-sg"
  vpc_id      = var.vpc_id_sg
}

module "application_jp" {
  source = "./modules/application"

  providers = {
    aws = aws.production_jp
  }

  environment = "production-jp"
  vpc_id      = var.vpc_id_jp
}
~~~

Hai module call dùng cùng source nhưng mỗi call nhận provider configuration và input riêng. Resource address có module path riêng, ví dụ module.application_sg.aws_instance.app và module.application_jp.aws_instance.app.

Không nên tạo tên alias theo quy ước tùy tiện mà không kiểm tra mapping. Một sai sót nhỏ trong providers map có thể triển khai resource vào đúng region nhưng sai account, hoặc ngược lại. Hãy xác minh account ID và region trước khi apply.

## 11. Giới hạn của for_each khi chọn provider alias

Terraform cho phép dùng for_each trên module để tạo nhiều module instance, nhưng các provider configuration được tham chiếu trong module call phải xác định tĩnh. Không thể lấy each.key rồi biến nó thành provider alias như aws[each.key] hoặc dùng một biểu thức động để chọn provider configuration khác nhau cho từng instance.

Ví dụ sau không hợp lệ về mô hình provider reference:

~~~hcl
module "application" {
  for_each = var.accounts
  source   = "./modules/application"

  # Không thể chọn provider alias động từ each.key
  # providers = { aws = aws[each.key] }
}
~~~

Nếu cần triển khai cho một tập account/region đã biết, hãy khai báo module call tường minh cho từng alias hoặc chia thành các root module riêng với backend/state riêng. for_each vẫn hữu ích khi mọi instance của module dùng cùng một provider configuration và chỉ khác input dữ liệu.

Provider block cũng không hỗ trợ count hoặc for_each để sinh nhiều provider configuration. Terraform cần biết provider configuration trước khi đánh giá các resource phụ thuộc vào nó. Vì vậy, alias là các tham chiếu cấu hình tĩnh, không phải danh sách provider có thể tạo động bằng HCL.

## 12. Chọn một state hay nhiều root module?

Provider alias cho phép một root module quản lý tài nguyên ở nhiều account/region trong cùng state. Cách này thuận tiện khi các resource có quan hệ triển khai chặt chẽ và cùng một nhóm chịu trách nhiệm vận hành.

Tuy nhiên, một state đa tài khoản cũng tạo phạm vi ảnh hưởng rộng hơn. Một plan có thể thay đổi tài nguyên ở nhiều account; người chạy pipeline có thể cần quyền trên tất cả account; sự cố state hoặc apply có thể ảnh hưởng nhiều môi trường.

| Tiêu chí | Một root module với nhiều alias | Nhiều root module/state riêng |
|---|---|---|
| Quan hệ triển khai | Phù hợp khi resource cần phối hợp trong một lần plan/apply | Phù hợp khi mỗi account/region có vòng đời độc lập |
| Phạm vi state | Một state chứa resource từ nhiều account/region | Mỗi root module có state riêng |
| Quyền truy cập | Pipeline có thể cần quyền trên nhiều account | Có thể giới hạn quyền theo root module và môi trường |
| Khả năng triển khai song song | Locking áp dụng trên cùng state | Các state độc lập có thể apply song song; cần orchestration khi có dependency |
| Phạm vi tác động | Một plan có thể tác động nhiều account/region | Thay đổi thường được giới hạn trong một state |
| Trao đổi dữ liệu | Tham chiếu module output trực tiếp | Cần remote state, data source hoặc giao diện khác |

Chọn theo ranh giới ownership, blast radius, quyền truy cập và chu kỳ phát hành. Không nên gom tất cả account vào một state chỉ vì provider alias hỗ trợ điều đó.

## 13. Tách provider credentials khỏi backend credentials

Provider configuration xác định danh tính gọi API quản lý tài nguyên. Backend configuration xác định nơi đọc/ghi state và danh tính có quyền truy cập kho state. Đây là hai lớp xác thực độc lập.

Ví dụ, AWS provider có thể assume role vào tài khoản production, trong khi S3 backend lưu state ở một tài khoản tooling riêng. Quyền đọc/ghi bucket state không tự cấp quyền tạo EC2 hoặc VPC; quyền của provider cũng không tự cấp quyền đọc state object.

Thực hành phù hợp:

- Dùng workload identity hoặc OIDC để pipeline nhận credential ngắn hạn.
- Giới hạn role assume theo account và môi trường.
- Tách role backend và role provider nếu mô hình bảo mật yêu cầu.
- Không ghi access key, secret, session token hoặc private key vào file .tf/.tfvars được commit.
- Giới hạn quyền đọc plan artifact và state vì chúng có thể chứa dữ liệu nhạy cảm.
- Ghi nhận account ID, workspace, backend key và commit trong log triển khai.

## 14. Provider alias, state address và drift

Alias xác định provider configuration được dùng để thao tác resource, nhưng không trở thành một phần địa chỉ resource trong state. Địa chỉ vẫn dựa trên module path, resource type, resource name và index/key. Ví dụ aws_s3_bucket.replica không đổi địa chỉ chỉ vì resource được chuyển từ provider aws.production_sg sang aws.production_jp.

Tuy nhiên, thay provider configuration có thể làm resource được đọc từ account hoặc region khác. Nếu ID không tồn tại ở nơi mới, provider có thể báo không tìm thấy đối tượng hoặc plan đề xuất tạo mới. Nếu cùng ID có ý nghĩa khác nhau giữa account, cần xác minh account ID và region trước khi thay mapping.

Không thay provider alias chỉ để sửa lỗi xác thực hoặc drift mà chưa xác định resource thực tế đang nằm ở đâu. Trước khi đổi mapping, hãy tạo plan, kiểm tra account identity, backup state khi thao tác có rủi ro và review hành động destroy/create.

## 15. Quy trình thiết kế và review module composition

Khi thiết kế hệ thống nhiều account/region, hãy thực hiện theo trình tự:

1. Xác định account ID, region, môi trường và owner cho từng nhóm tài nguyên.
2. Chọn một state chung hay các root module riêng theo blast radius và chu kỳ phát hành.
3. Khai báo provider aliases tĩnh ở root module, mỗi alias có role và region rõ ràng.
4. Xác minh trust policy, assume-role permission và quyền tối thiểu của từng role.
5. Thiết kế child module chỉ khai báo provider requirements; dùng configuration_aliases cho alias mà module cần.
6. Truyền provider qua providers map ở module call và truyền dữ liệu qua input/output.
7. Dùng module composition để thể hiện quan hệ phụ thuộc bằng tham chiếu; chỉ thêm depends_on cho dependency ẩn thực sự cần thiết.
8. Kiểm tra account ID, region, backend, workspace và state key trước plan/apply.
9. Review plan theo từng account/region, xác minh mọi hành động create/update/destroy/replacement.
10. Lưu plan artifact an toàn và chỉ apply sau khi đúng người có thẩm quyền phê duyệt.

## 16. Lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Resource được tạo ở sai region | Thiếu provider = aws.alias hoặc module map nhầm alias | Kiểm tra provider mapping và region trong từng configuration |
| No valid credential sources found | Pipeline không có credential gốc hoặc workload identity chưa cấu hình | Kiểm tra cơ chế xác thực của runner và quyền assume role |
| AccessDenied khi assume role | Trust policy hoặc quyền sts:AssumeRole không phù hợp | Kiểm tra principal, external ID nếu dùng và policy của danh tính gốc |
| Child module không nhận alias | Chưa khai báo configuration_aliases hoặc thiếu ánh xạ trong providers | Khai báo alias trong required_providers và truyền provider từ parent |
| Module dùng provider mặc định rỗng | Tất cả provider config đều có alias nhưng resource/module call dùng default | Khai báo default config rõ ràng hoặc map alias phù hợp |
| Không thể chọn alias bằng each.key | Provider reference phải tĩnh | Dùng module call tường minh hoặc tách root module/state |
| Một module legacy không dùng được for_each | Module tự khai báo provider configuration | Chuyển provider config lên root module và dùng providers map |
| Plan đề xuất tạo lại resource sau khi đổi alias | Provider đang đọc account/region khác hoặc ID không tồn tại | Xác minh identity và vị trí resource trước khi apply |
| terraform init thay đổi provider lock file | Provider requirements/version thay đổi | Review .terraform.lock.hcl và nâng cấp có chủ đích |

## 17. Thực hành tốt

Đặt provider configuration ở root module và dùng alias có tên thể hiện account/region. Child module khai báo provider source/version và alias cần thiết, còn parent truyền cấu hình qua providers map. Thiết kế module với input/output nhỏ, rõ và không tự giữ credential hoặc region cố định nếu module cần tái sử dụng.

Xác minh account ID và region trong pipeline trước khi apply. Tách backend identity khỏi provider identity, giới hạn quyền assume role và tránh credential dài hạn trong mã nguồn. Chỉ dùng một state cho nhiều account khi các resource có cùng ranh giới vận hành; nếu cần quyền và chu kỳ triển khai độc lập, hãy chia root module/state và điều phối dependency qua CI/CD.

Provider alias và module composition giúp một cấu hình Terraform điều phối hạ tầng trên nhiều tài khoản hoặc vùng một cách có chủ đích. Khi alias được ánh xạ rõ ràng, module có giao diện ổn định và state được phân chia theo ownership, nhóm có thể tái sử dụng cấu hình mà vẫn kiểm soát được danh tính, phạm vi thay đổi và rủi ro triển khai.
