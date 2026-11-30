# Terraform module cho VPC, ECS, OSS và database trên Alibaba Cloud

## 1. Vì sao chia hạ tầng thành Terraform module?

Trong **CLOUD_PROVIDERS_ALIBABA**, người học thực hành xây dựng ứng dụng trên Alibaba Cloud từ mạng VPC, máy chủ ECS, lưu trữ OSS, cơ sở dữ liệu đến container, serverless, giám sát và kiểm soát chi phí. Khi số môi trường tăng từ một máy thử nghiệm lên development, staging và production, tạo tài nguyên bằng thao tác thủ công thường dẫn đến cấu hình lệch nhau, khó kiểm tra quyền truy cập và khó lặp lại khi cần khôi phục.

**Infrastructure as Code (IaC)** là cách khai báo hạ tầng bằng mã có thể xem xét, lưu trong hệ thống quản lý phiên bản và triển khai lặp lại. **Terraform** là công cụ IaC khai báo; **Alibaba Cloud Provider** cung cấp các kiểu tài nguyên như VPC, vSwitch, ECS, OSS và ApsaraDB RDS để Terraform quản lý qua API.

**Terraform module** là một tập các tệp Terraform trong cùng thư mục, có thể nhận đầu vào (**variables**), khai báo resources và trả ra kết quả (**outputs**). Mọi cấu hình Terraform là một module; thư mục được gọi trực tiếp để chạy lệnh là **root module**, còn những module được gọi từ nó là **child module**.

Mục tiêu bài học:

1. Tổ chức module tái sử dụng cho **VPC/vSwitch/security group**, **ECS**, **OSS bucket** và **ApsaraDB RDS**.
2. Kết nối các module bằng outputs và inputs mà không gán cứng ID tài nguyên.
3. Phân biệt cấu hình, state, plan, apply, import và drift.
4. Thiết lập cách quản lý remote state bằng OSS và khóa state khi làm việc nhóm.
5. Tự kiểm tra thay đổi, bảo vệ dữ liệu và tài nguyên quan trọng, đồng thời ước lượng chi phí trước khi triển khai.

Các ví dụ trong bài theo **HCL** của Terraform và dựa trên nhóm tài nguyên phổ biến của **aliyun/alicloud provider**. Tên instance type, image, zone, engine/version và hạn mức phải được xác minh theo tài khoản, region và phiên bản provider đang sử dụng. Các đoạn mã là **mẫu học tập cần điền giá trị môi trường**, không phải một lệnh triển khai được cam kết hoạt động ở mọi region.

## 2. Kiến trúc module cho một ứng dụng

Giả sử đội phát triển ứng dụng quản lý đơn hàng cần một VPC riêng, một ECS chạy backend, một OSS bucket lưu tệp và một RDS MySQL để lưu dữ liệu giao dịch. Mạng nội bộ được chia thành vSwitch ứng dụng và vSwitch cơ sở dữ liệu; cả hai nằm trong VPC.

~~~mermaid
flowchart TD
    R["Root module: live/dev"] --> N["module network"]
    R --> C["module compute"]
    R --> S["module storage"]
    R --> B["module database"]
    N --> V["VPC"]
    N --> SW1["App vSwitch"]
    N --> SW2["DB vSwitch"]
    N --> SG["Security Group"]
    SW1 -. "vswitch_id" .-> C
    SG -. "security_group_id" .-> C
    SW2 -. "vswitch_id" .-> B
    V --> SW1
    V --> SW2
    C --> ECS["ECS instance"]
    S --> OSS["OSS bucket"]
    B --> RDS["RDS MySQL"]
    ECS -. "truy cập private theo chính sách" .-> RDS
    ECS -. "OSS API qua quyền RAM" .-> OSS
~~~

**Không cần tự khai báo depends_on cho mọi module.** Khi module compute nhận **module.network.app_vswitch_id**, Terraform tự xây dependency graph dựa trên tham chiếu. Tuy nhiên, dependency giữa các tài nguyên không có tham chiếu trực tiếp (ví dụ chờ một tác vụ cấu hình bên ngoài) có thể cần điều phối riêng.

| Module | Đầu vào chính | Tạo tài nguyên | Output chính |
| --- | --- | --- | --- |
| network | Name, CIDR, zone | VPC, app/db vSwitch, app security group | vpc_id, app_vswitch_id, db_vswitch_id, app_sg_id |
| compute | Zone, app vSwitch, SG, image, ECS class | ECS instance | instance_id |
| storage | Bucket name, tags | OSS bucket và ACL riêng | bucket_name |
| database | DB vSwitch, app CIDR, RDS class/storage | RDS instance và database logic | instance_id, database_name |

Các module được thiết kế có **một trách nhiệm tương đối rõ**. Trong production có thể cần thêm module ALB, NAT Gateway, PrivateLink/endpoint, KMS, backup, CloudMonitor và multi-zone. Không nên đưa toàn bộ những thành phần này vào một module duy nhất chỉ vì chúng cùng thuộc một ứng dụng.

## 3. Cấu trúc thư mục và hợp đồng giữa các module

Một repository học tập có thể tổ chức:

~~~text
iac-alibaba/
├── modules/
│   ├── network/
│   │   └── main.tf
│   ├── compute/
│   │   └── main.tf
│   ├── storage/
│   │   └── main.tf
│   └── database/
│       └── main.tf
└── live/
    ├── dev/
    │   ├── versions.tf
    │   ├── variables.tf
    │   ├── main.tf
    │   ├── outputs.tf
    │   └── terraform.tfvars.example
    └── prod/
        └── ...
~~~

Ví dụ gom variables, resources và outputs trong **một main.tf cho mỗi child module** để dễ theo dõi. Trong dự án thực tế nên tách **variables.tf**, **main.tf**, **outputs.tf** và **README** khi module đủ phức tạp.

### 3.1. Quy tắc đặt giao diện module

- **Inputs** mô tả điều người sử dụng được phép tùy chỉnh: CIDR, zone, loại máy, kích thước lưu trữ. Khai báo **type**, **description**, **validation** khi có thể.
- **Outputs** xuất ID hoặc giá trị các module khác cần, tránh buộc root module tham chiếu thẳng vào resource nội bộ của child module.
- Module không nên tự tạo **provider credentials** hoặc chứa AccessKey. Root xác lập provider và truyền provider nếu dùng nhiều account/alias.
- Không phụ thuộc vào tên tài nguyên phát sinh ngẫu nhiên ở module khác; truyền giá trị bằng outputs.
- Với các thay đổi có thể thay thế hoặc xóa tài nguyên, đặt hướng dẫn migration và kiểm tra plan.
- Đặt phiên bản provider và module rõ ràng, tránh bất ngờ khi cập nhật.

## 4. Provider, xác thực và kiểm tra vùng triển khai

Trong **live/dev/versions.tf**, khai báo phiên bản Terraform/Provider. Phiên bản dưới đây là **ví dụ pin theo nhánh 2.3.x**; nhóm cần đối chiếu phiên bản được phê duyệt và tài liệu tương thích trước khi nâng cấp.

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}

provider "alicloud" {
  region = var.region
}
~~~

Đường đi xác thực nên ưu tiên **RAM Role/STS tạm thời** thay cho khóa dài hạn. Nếu chạy Terraform trên ECS, có thể dùng instance RAM role. Trong ACK/CI có thiết lập tin cậy OIDC, có thể dùng giả định RAM role qua OIDC khi môi trường và provider hỗ trợ. Khi phát triển cục bộ, nhà cung cấp hỗ trợ biến môi trường hoặc profile cấu hình theo hướng dẫn chính thức.

Ví dụ Linux/macOS **chỉ minh họa cách đặt tên biến môi trường**, không ghi giá trị thật vào lệnh được chia sẻ:

~~~bash
export ALICLOUD_ACCESS_KEY="<ID_TU_KHO_BAO_MAT>"
export ALICLOUD_SECRET_KEY="<SECRET_TU_KHO_BAO_MAT>"
# Nếu dùng thông tin xác thực STS tạm thời:
export ALICLOUD_SECURITY_TOKEN="<TOKEN_TAM_THOI>"
~~~

Không commit AccessKey, token, file **.tfvars** chứa secret hay output của CLI vào Git. Credential có thể xuất hiện trong process history/log nếu cung cấp qua đối số dòng lệnh; trong CI dùng cơ chế secret manager và identity federation phù hợp.

### 4.1. Tài nguyên có tính khả dụng theo zone

Một region có thể gồm nhiều zone. ECS instance type và RDS instance class không nhất thiết khả dụng ở mọi zone, hoặc hỗ trợ cùng disk/storage type. Trước khi dùng cấu hình root:

1. Chọn region có dịch vụ cần dùng.
2. Dùng thông tin zone và instance class từ console/API hoặc data source của provider.
3. Đảm bảo VSwitch cho ECS được tạo trong zone tương thích với ECS.
4. Đảm bảo DB VSwitch nằm ở zone RDS hỗ trợ class, engine, storage và loại billing.
5. Đối với production đa zone, phải thiết kế thêm vSwitch và cấu hình High Availability phù hợp; **hai vSwitch trong cùng một zone không tạo HA đa zone**.

Các data source như **alicloud_zones**, **alicloud_db_zones** và **alicloud_db_instance_classes** có thể giúp lựa chọn vùng/lớp máy. Trong ví dụ bên dưới, **zone_id**, **ecs_instance_type**, **image_id** và **rds_instance_type** được truyền vào từ root để người học thấy rõ ràng buộc trước khi áp dụng.

## 5. Child module network: VPC, vSwitch và security group

Tệp **modules/network/main.tf**:

~~~hcl
variable "name"          { type = string }
variable "zone_id"       { type = string }
variable "vpc_cidr"      { type = string }
variable "app_cidr"      { type = string }
variable "db_cidr"       { type = string }

resource "alicloud_vpc" "this" {
  vpc_name   = format("%s-vpc", var.name)
  cidr_block = var.vpc_cidr
}

resource "alicloud_vswitch" "app" {
  vpc_id       = alicloud_vpc.this.id
  zone_id      = var.zone_id
  cidr_block   = var.app_cidr
  vswitch_name = format("%s-app-vsw", var.name)
}

resource "alicloud_vswitch" "db" {
  vpc_id       = alicloud_vpc.this.id
  zone_id      = var.zone_id
  cidr_block   = var.db_cidr
  vswitch_name = format("%s-db-vsw", var.name)
}

resource "alicloud_security_group" "app" {
  name   = format("%s-app-sg", var.name)
  vpc_id = alicloud_vpc.this.id
}

output "vpc_id" {
  value = alicloud_vpc.this.id
}

output "app_vswitch_id" {
  value = alicloud_vswitch.app.id
}

output "db_vswitch_id" {
  value = alicloud_vswitch.db.id
}

output "app_sg_id" {
  value = alicloud_security_group.app.id
}
~~~

Giải thích:

- **alicloud_vpc** khai báo dải CIDR mạng riêng; **alicloud_vswitch** tạo mạng con trong zone đã chọn.
- **VPC CIDR** phải bao phủ cả **app_cidr** và **db_cidr**. Hai mạng con không được chồng lấn.
- **Security group** là lớp lọc mạng cho ECS. Module mẫu chưa cấp inbound public từ Internet. Cần tạo rule cụ thể theo kiến trúc truy cập (qua ALB/bastion/VPN) và kiểm tra **quy tắc mặc định** của loại security group đang dùng.
- Tạo hai vSwitch trong cùng một zone là để phân chia nhiệm vụ trong bài lab; production cần tính zone độc lập, routing, NAT, endpoint và chính sách mạng thật.

Ví dụ mạng:

| Tài nguyên | CIDR minh họa | Vai trò |
| --- | --- | --- |
| VPC | 10.40.0.0/16 | Không gian địa chỉ riêng |
| App vSwitch | 10.40.1.0/24 | ECS ứng dụng |
| DB vSwitch | 10.40.2.0/24 | RDS database |

**Không mở 0.0.0.0/0 vào cổng SSH 22 hoặc cổng database 3306** để làm cho demo hoạt động. Nếu cần kết nối quản trị, dùng cơ chế truy cập kiểm soát như bastion hoặc VPN được phê duyệt.

## 6. Child module compute: ECS nằm trong mạng đã tạo

Tệp **modules/compute/main.tf**:

~~~hcl
variable "name"              { type = string }
variable "zone_id"           { type = string }
variable "vswitch_id"        { type = string }
variable "security_group_id" { type = string }
variable "instance_type"     { type = string }
variable "image_id"          { type = string }

resource "alicloud_instance" "this" {
  instance_name              = var.name
  availability_zone          = var.zone_id
  instance_type              = var.instance_type
  image_id                   = var.image_id
  vswitch_id                 = var.vswitch_id
  security_groups            = [var.security_group_id]
  system_disk_category       = "cloud_essd"
  instance_charge_type       = "PostPaid"
  internet_max_bandwidth_out = 0
}

output "instance_id" {
  value = alicloud_instance.this.id
}
~~~

Tại sao cấu hình này có ích?

1. Module ECS không tự tạo VPC: nó nhận ID VSwitch và security group từ module network. Một lần thay đổi địa chỉ mạng có thể được đánh giá xuyên qua dependency graph.
2. **image_id** và **instance_type** là đầu vào để không gán cố định một image/instance class đã hết hạn hoặc không bán ở region khác.
3. **internet_max_bandwidth_out = 0** giữ bài lab ở mô hình ECS không được cấp băng thông Internet công khai qua thông số này; việc có IP public còn phụ thuộc các tham số/tài nguyên mạng khác nên phải kiểm tra thực tế.
4. **system_disk_category = cloud_essd** chỉ phù hợp khi zone và instance class hỗ trợ. Cần điều chỉnh theo dữ liệu khả dụng.

Để đưa ECS vào phục vụ web, kiến trúc production còn cần cân bằng tải, health check, triển khai ứng dụng, khả năng mở rộng, cập nhật image và quản lý secret. Terraform khai báo tài nguyên cơ sở, không tự cài ứng dụng nếu không có cơ chế provisioning/deployment bổ sung.

## 7. Child module storage: OSS bucket và quyền private

OSS là dịch vụ lưu trữ đối tượng của Alibaba Cloud, thường dùng cho ảnh sản phẩm, tài liệu, backup và tệp tĩnh. Tên bucket phải **duy nhất trong phạm vi namespace OSS theo quy định của dịch vụ**. Một bucket dữ liệu ứng dụng cần quyền riêng tư, mã hóa và chính sách lưu trữ phù hợp.

Tệp **modules/storage/main.tf**:

~~~hcl
variable "bucket_name" { type = string }
variable "tags" {
  type    = map(string)
  default = {}
}

resource "alicloud_oss_bucket" "this" {
  bucket        = var.bucket_name
  storage_class = "Standard"
  tags          = var.tags

  server_side_encryption_rule {
    sse_algorithm = "AES256"
  }

  versioning {
    status = "Enabled"
  }

  lifecycle {
    # ACL được tài nguyên riêng quản lý.
    ignore_changes = [acl]
  }
}

resource "alicloud_oss_bucket_acl" "private" {
  bucket = alicloud_oss_bucket.this.bucket
  acl    = "private"
}

output "bucket_name" {
  value = alicloud_oss_bucket.this.bucket
}
~~~

**Lưu ý phiên bản provider:** thuộc tính **acl** trực tiếp trong **alicloud_oss_bucket** đã bị deprecate ở các phiên bản provider hiện đại; mẫu dùng **alicloud_oss_bucket_acl** riêng. Khi cùng quản lý một thuộc tính bằng bucket và sub-resource, có nguy cơ Terraform liên tục báo diff đối nghịch; cấu hình **ignore_changes = [acl]** trong bucket tránh xung đột với ACL sub-resource.

Các kiểm soát bổ sung nên xem xét:

- **Block Public Access**, bucket policy và RAM policy theo nguyên tắc quyền tối thiểu; ACL private đơn lẻ chưa chứng minh bucket không thể bị lộ qua policy khác.
- **SSE-KMS** khi có yêu cầu quản lý key tập trung; ví dụ dùng AES256 để giữ module đơn giản. Cần chọn phương án được tổ chức phê duyệt.
- **Versioning** bảo vệ trước ghi đè/xóa nhầm nhưng có thể tăng chi phí do phiên bản cũ vẫn chiếm dung lượng.
- **Lifecycle rule** để xóa hoặc chuyển lớp lưu trữ cho đối tượng hết hạn khi phù hợp quy định; đặc biệt cần thận trọng với version cũ.
- **Logging, access auditing, retention và replication** tùy yêu cầu nghiệp vụ và quy định dữ liệu.

Không đưa AccessKey trực tiếp vào cấu hình ứng dụng để truy cập OSS. ECS/ACK nên dùng **RAM Role** hoặc cơ chế identity phù hợp, chỉ cấp các quyền OSS cần thiết trên bucket/prefix cụ thể.

## 8. Child module database: ApsaraDB RDS MySQL

**ApsaraDB RDS** là dịch vụ database được quản lý. Module có thể tạo RDS instance, cấu hình cơ sở dữ liệu logic và xuất ID để các bước quản lý quyền/ứng dụng sử dụng tiếp.

Tệp **modules/database/main.tf**:

~~~hcl
variable "name"           { type = string }
variable "vswitch_id"     { type = string }
variable "app_cidr"       { type = string }
variable "instance_type"  { type = string }
variable "storage_gb"     { type = number }

resource "alicloud_db_instance" "this" {
  instance_name            = var.name
  engine                   = "MySQL"
  engine_version           = "8.0"
  instance_type            = var.instance_type
  instance_storage         = var.storage_gb
  db_instance_storage_type = "cloud_essd"
  instance_charge_type     = "Postpaid"
  vswitch_id               = var.vswitch_id

  # Lab: chỉ cho phép dải ứng dụng kết nối ở lớp whitelist RDS.
  security_ips = [var.app_cidr]
}

resource "alicloud_db_database" "app" {
  instance_id = alicloud_db_instance.this.id
  name        = "shopdb"
}

output "instance_id" {
  value = alicloud_db_instance.this.id
}

output "database_name" {
  value = alicloud_db_database.app.name
}
~~~

Ở đây:

- **instance_type** phải là RDS class hỗ trợ **MySQL 8.0**, **cloud_essd**, kiểu tính phí và zone phù hợp. Nếu không hỗ trợ, Terraform có thể plan được nhưng API từ chối khi apply.
- **storage_gb** phải thuộc khoảng và bước tăng mà class RDS cho phép. Ví dụ giá trị 20 GB chỉ là điểm khởi đầu minh họa, không phải cam kết mọi class đều chấp nhận.
- **security_ips** là whitelist mạng ở RDS. Cho phép cả app subnet dễ hiểu trong lab, nhưng production nên thu hẹp phạm vi theo mô hình IP/SG được hỗ trợ, kết hợp VPC và cơ chế bảo vệ khác.
- Ví dụ tạo **database logic shopdb**, chưa tạo user/password. Cần cấu hình tài khoản có quyền tối thiểu, quản lý secret riêng và kiểm tra SSL/TLS phía client trước khi kết nối.
- Dữ liệu RDS quan trọng cần backup, phương án khôi phục, theo dõi dung lượng, high availability và **deletion protection** khi phù hợp. Những khả năng này cần được cấu hình và đánh giá riêng, không được mặc định đã bật với tài nguyên mẫu.

**Tránh tạo password bằng một chuỗi hard-code trong HCL.** Ngay cả biến có thuộc tính **sensitive = true** cũng chỉ giúp che một số hiển thị CLI, không mặc nhiên ngăn secret được lưu trong state. Cần dùng cơ chế secrets và quản lý truy cập state tương ứng.

## 9. Root module kết nối VPC, ECS, OSS và RDS

### 9.1. Khai báo variables cho môi trường dev

Tệp **live/dev/variables.tf**:

~~~hcl
variable "region" {
  type    = string
  default = "cn-hangzhou"
}

variable "zone_id" {
  type        = string
  description = "Zone hỗ trợ ECS class và RDS class đã chọn"
}

variable "project" {
  type    = string
  default = "shop-dev"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "app_cidr" {
  type    = string
  default = "10.40.1.0/24"
}

variable "db_cidr" {
  type    = string
  default = "10.40.2.0/24"
}

variable "ecs_instance_type" {
  type = string
}

variable "ecs_image_id" {
  type = string
}

variable "oss_bucket_name" {
  type = string
}

variable "rds_instance_type" {
  type = string
}

variable "rds_storage_gb" {
  type    = number
  default = 20
}
~~~

### 9.2. Gọi module và truyền outputs làm inputs

Tệp **live/dev/main.tf**:

~~~hcl
module "network" {
  source   = "../../modules/network"
  name     = var.project
  zone_id  = var.zone_id
  vpc_cidr = var.vpc_cidr
  app_cidr = var.app_cidr
  db_cidr  = var.db_cidr
}

module "compute" {
  source            = "../../modules/compute"
  name              = format("%s-api", var.project)
  zone_id           = var.zone_id
  vswitch_id        = module.network.app_vswitch_id
  security_group_id = module.network.app_sg_id
  instance_type     = var.ecs_instance_type
  image_id          = var.ecs_image_id
}

module "storage" {
  source      = "../../modules/storage"
  bucket_name = var.oss_bucket_name
  tags = {
    Project     = var.project
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}

module "database" {
  source        = "../../modules/database"
  name          = format("%s-mysql", var.project)
  vswitch_id    = module.network.db_vswitch_id
  app_cidr      = var.app_cidr
  instance_type = var.rds_instance_type
  storage_gb    = var.rds_storage_gb
}
~~~

Trong file này, **module.compute** không cần biết Terraform sẽ tạo vSwitch với ID nào. Tham chiếu **module.network.app_vswitch_id** tự xác lập thứ tự phụ thuộc khi tạo tài nguyên.

Tệp **live/dev/outputs.tf**:

~~~hcl
output "vpc_id" {
  value = module.network.vpc_id
}

output "ecs_instance_id" {
  value = module.compute.instance_id
}

output "oss_bucket_name" {
  value = module.storage.bucket_name
}

output "rds_instance_id" {
  value = module.database.instance_id
}

output "database_name" {
  value = module.database.database_name
}
~~~

Không xuất password, token hoặc secret dưới dạng output. Nếu cần output có tính nhạy cảm, dùng **sensitive = true** và vẫn giới hạn quyền đọc state; thuộc tính này không mã hóa hoặc xóa secret khỏi state.

### 9.3. Tệp biến của môi trường

Tệp mẫu **live/dev/terraform.tfvars.example**:

~~~hcl
region            = "cn-hangzhou"
zone_id           = "<zone-id-supported>"
project           = "shop-dev"
ecs_instance_type = "<ecs-class-supported>"
ecs_image_id      = "<image-id-in-region>"
oss_bucket_name   = "<globally-unique-private-bucket-name>"
rds_instance_type = "<rds-mysql-8-class-supported>"
rds_storage_gb    = 20
~~~

Các giá trị trong ngoặc nhọn là **placeholder bắt buộc thay**. Tệp mẫu này có thể commit vì không chứa secret; tệp cấu hình thực tế và backend secrets cần được quản lý theo chính sách repository. Với OSS bucket, chọn tên duy nhất hợp lệ trong dịch vụ, không dùng tên chung như **my-bucket**.

Để triển khai môi trường khác, tạo một **root module riêng** dưới **live/prod**, dùng module tái sử dụng với biến riêng, backend state riêng và chính sách bảo vệ nghiêm ngặt hơn. Không đổi mỗi tên môi trường rồi kỳ vọng cùng kiến trúc đơn zone sẽ đạt HA production.

## 10. Terraform state và backend OSS

### 10.1. State là gì?

Terraform **state** lưu ánh xạ giữa resource HCL và ID/thuộc tính tài nguyên thật. State giúp Terraform biết phải thêm, cập nhật, thay thế hay xóa gì khi so sánh cấu hình mong muốn với hạ tầng.

Các lệnh cốt lõi:

| Lệnh | Tác dụng | Lưu ý |
| --- | --- | --- |
| terraform init | Khởi tạo provider, module và backend | Chạy lại khi thay backend/provider/module |
| terraform fmt -check | Kiểm tra định dạng HCL | Không kiểm tra tính hợp lệ của mọi API |
| terraform validate | Kiểm tra cú pháp và schema dựa trên provider/module đã cài | Không bảo đảm quota hay vùng hỗ trợ |
| terraform plan | Đọc state/refresh và tính thay đổi dự kiến | Chưa tạo/xóa resource |
| terraform apply | Thực thi thay đổi đã phê duyệt | Có thể phát sinh chi phí và downtime |
| terraform output | Đọc outputs từ state | Cần tránh lộ thông tin nhạy cảm |
| terraform import | Đưa resource hiện hữu vào state theo địa chỉ resource | Phải viết cấu hình phù hợp trước/sau import |
| terraform state mv | Điều chỉnh ánh xạ state khi đổi địa chỉ resource | Cẩn trọng khi refactor module |
| terraform destroy | Yêu cầu xóa tài nguyên do cấu hình quản lý | Rủi ro mất dữ liệu và chi phí phát sinh |

**State có thể chứa thông tin nhạy cảm**, kể cả thuộc tính đánh dấu sensitive hoặc dữ liệu được provider ghi lại. Không commit **terraform.tfstate**, backup state hoặc file plan có dữ liệu nhạy cảm vào Git.

### 10.2. Tại sao cần remote state và locking?

Nếu hai kỹ sư đồng thời **apply** vào cùng state cục bộ hoặc vào một state từ đường chia sẻ không khóa, thay đổi có thể ghi đè và gây sai lệch. Alibaba Cloud hỗ trợ Terraform **OSS backend** để lưu state trong OSS và có thể kết hợp **Tablestore** để khóa state.

~~~mermaid
flowchart LR
    C1["CI pipeline"] --> L["Tablestore lock"]
    C2["Engineer (được phép)"] --> L
    L --> S["State file trong OSS"]
    S --> R["Terraform plan/apply"]
    R --> A["Alibaba Cloud API"]
~~~

Backend state phải **được tạo trước** khi sử dụng (bootstrap). Không nên để cùng một state tạo rồi đồng thời quản lý chính OSS bucket chứa state đó; nếu xóa bucket hoặc sai policy, toàn bộ quy trình quản lý hạ tầng có thể bị gián đoạn.

Ví dụ **backend block** trong tệp **live/dev/backend.tf**, thay các placeholder theo môi trường:

~~~hcl
terraform {
  backend "oss" {
    bucket              = "<dedicated-terraform-state-bucket>"
    prefix              = "environments"
    key                 = "dev/terraform.tfstate"
    region              = "cn-hangzhou"
    encrypt             = true
    tablestore_endpoint = "https://<ots-instance>.<region>.tablestore.aliyuncs.com"
    tablestore_table    = "<existing-lock-table>"
  }
}
~~~

Các lưu ý:

1. **bucket**, **Tablestore instance** và **lock table** phải tồn tại trước; với cơ chế Tablestore locking truyền thống, bảng khóa có primary key **LockID** kiểu String theo tài liệu backend.
2. Kiểm tra tên endpoint, region, đường dẫn prefix/key theo tài khoản thật. Ví dụ trên là **minh họa**, không tự điền host bằng suy đoán trong production.
3. Dùng cơ chế xác thực không đặt bí mật trong backend HCL. Backend có cách lấy credential riêng; **không mặc định provider authentication đã được truyền tự động cho backend**.
4. Bucket state cần **Block Public Access**, quyền RAM tối thiểu, encryption, versioning/audit/backup phù hợp. Cần kiểm soát ai có quyền đọc và sửa state.
5. Chia state **dev/staging/prod** theo phạm vi quyền và blast radius; không dùng cùng key cho nhiều root module.
6. Khóa state bảo vệ thao tác đồng thời trong cùng backend được cấu hình đúng; không đồng nghĩa có cơ chế phê duyệt thay đổi hay chống xóa dữ liệu ngoài ý muốn.

Thao tác migrate local state sang remote state cần chạy **terraform init** theo hướng dẫn Terraform, kiểm tra bản sao/backup an toàn và xác nhận state sau chuyển. Không xóa state cục bộ trước khi xác minh backend mới.

## 11. Quy trình chạy Terraform từ lab đến CI/CD

### 11.1. Chạy an toàn trong môi trường lab

Ở thư mục **live/dev** sau khi đã thay placeholder và xác thực danh tính:

~~~bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=dev.tfplan
terraform show dev.tfplan
~~~

Sau khi người có trách nhiệm **xem kỹ plan và phê duyệt** theo quy trình:

~~~bash
terraform apply dev.tfplan
terraform output
~~~

File **dev.tfplan** có thể chứa thông tin nhạy cảm; giữ nó trong môi trường build an toàn và xóa theo chính sách. Plan đã lưu nên được apply với đúng state/backend/provider/nguồn cấu hình dự kiến. Nếu hạ tầng hoặc state thay đổi sau khi tạo plan, phải tạo lại plan mới.

### 11.2. Các thay đổi cần đọc trong plan

Terraform thường hiển thị:

- **+ create:** tạo tài nguyên mới.
- **~ update in-place:** cập nhật thuộc tính trên tài nguyên.
- **-/+ replace:** xóa rồi tạo lại tài nguyên theo chính sách provider; có thể mất IP, downtime hoặc mất dữ liệu.
- **- destroy:** xóa tài nguyên.
- **No changes:** trạng thái mong muốn không có khác biệt cần áp dụng tại thời điểm plan.

Một thay đổi như **CIDR của vSwitch** hoặc **image_id của ECS** có thể dẫn đến thay thế hoặc reboot tùy thuộc tài nguyên và phiên bản provider. Không phê duyệt dựa trên số lượng dòng HCL thay đổi; cần xem **hành động thực tế Terraform đề xuất**.

Riêng RDS/OSS, review thêm:

| Thay đổi | Nguy cơ | Cách bảo vệ |
| --- | --- | --- |
| Xóa hoặc thay RDS instance | Mất dữ liệu, downtime | Backup, deletion protection, chính sách duyệt |
| Đổi DB class/storage | Chi phí hoặc gián đoạn kết nối | Maintenance window, thử nghiệm, xem tài liệu class |
| Xóa OSS bucket | Xóa dữ liệu ứng dụng | Ngăn destroy, backup/versioning và quyền hạn |
| Mở security group quá rộng | Lộ dịch vụ | Policy-as-code, review rule cụ thể |
| Thay subnet/CIDR | Recreate VSwitch/ECS, ảnh hưởng IP | Kế hoạch migration và xác nhận các phụ thuộc |
| Nâng provider major/minor | Thay schema/hành vi cập nhật | Pin version, test plan trên staging trước |

Với tài nguyên quan trọng, có thể dùng **lifecycle.prevent_destroy** ở resource phù hợp để Terraform từ chối kế hoạch destroy trong điều kiện nhất định. Đây chỉ là một lớp bảo vệ: vẫn cần quyền RAM, backup, cơ chế phê duyệt và quy trình quản trị. Đừng bỏ prevent_destroy chỉ để chạy destroy nhanh khi chưa có kế hoạch dữ liệu.

### 11.3. Pipeline tự động hóa

Một pipeline Terraform điển hình:

~~~mermaid
flowchart LR
    PR["Pull Request"] --> F["fmt + validate"]
    F --> P["plan"]
    P --> G["Code review + policy + cost"]
    G --> A["Approved apply"]
    A --> V["Verify resource + monitor"]
~~~

Trong môi trường doanh nghiệp, nên:

- Chạy **fmt/validate/linters/policy** trên PR, lưu kết quả plan ở nơi được bảo vệ.
- Dùng **RAM Role/OIDC** hoặc danh tính tạm thời với quyền riêng cho plan và apply; chỉ cấp quyền ghi đủ cho pipeline apply.
- Giới hạn ai được approve, xác định bảo vệ branch và quy trình cho sự cố khẩn cấp.
- Lưu bản ghi **ai áp dụng, vào môi trường nào, dùng commit nào**; thu thập audit từ Alibaba Cloud.
- Kiểm tra **drift** định kỳ bằng plan có kiểm soát; xử lý thay đổi ngoài Terraform bằng import hoặc đồng bộ lại cấu hình, không ghi đè tùy tiện.
- Gắn **tags** project/team/environment và giới hạn ngân sách/quota; lưu ý một số resource có giới hạn hoặc schema tags khác nhau.

Không để hai pipeline cùng quản lý một state mà không có locking và serialization theo thiết kế.

## 12. Tái sử dụng module và quản lý vòng đời

### 12.1. Local module và registry module

| Cách dùng | Ví dụ source | Khi nào phù hợp |
| --- | --- | --- |
| Local path | ../../modules/network | Bài lab hoặc monorepo |
| Git source có version cố định | Git repository với ref tag/commit đã kiểm tra | Dùng module giữa nhiều repo |
| Registry module | Module đã phát hành, có version | Tổ chức lớn có chuẩn chung |

Tách **module version** và **provider version**. Module có thể thay giao diện inputs/outputs trong khi provider nâng cấp schema resources; cần kiểm thử cả hai.

### 12.2. Đừng để module trở thành hộp đen

Một module nên có:

- Tài liệu mô tả mục tiêu và tài nguyên được tạo.
- Inputs có kiểu và validation, giá trị mặc định thận trọng.
- Outputs ổn định, không tiết lộ secret.
- Điều kiện tiền đề: vùng hỗ trợ, RDS class, ECS image, quyền RAM.
- Hướng dẫn cập nhật và tác động thay đổi quan trọng.
- Ví dụ root module tối thiểu có thể đọc và kiểm thử.
- Phiên bản phát hành có changelog, hướng dẫn migrate khi đổi địa chỉ resources.

Không nên tạo biến tùy chọn cho mọi thuộc tính có thể có của provider nếu làm module khó hiểu. Dễ tái sử dụng nghĩa là **giao diện nhất quán cho một nhóm nhu cầu**, không có nghĩa gói hết mọi cấu hình trong một module khổng lồ.

### 12.3. Refactor mà không làm Terraform xóa nhầm

Khi chuyển **alicloud_instance.api** ở root vào **module.compute.alicloud_instance.this**, Terraform có thể xem đó là hai địa chỉ state khác nhau. Nếu chỉ di chuyển đoạn HCL mà không có kế hoạch migration, plan có thể đề xuất destroy và create.

Đối với refactor, dùng **moved block** của Terraform khi phù hợp, hoặc **terraform state mv** có kiểm soát, rồi chạy plan để xác nhận không tái tạo tài nguyên ngoài ý muốn.

Ví dụ khái niệm:

~~~hcl
moved {
  from = alicloud_instance.api
  to   = module.compute.alicloud_instance.this
}
~~~

Tên **from** phải là địa chỉ resource cũ trong state, tên **to** phải có resource tương ứng trong cấu hình mới. Nếu đổi cả provider hoặc loại resource, cần xem khả năng hỗ trợ migration riêng; moved block không giải quyết mọi tình huống.

### 12.4. Nhập tài nguyên có sẵn

Nhiều công ty đã có VPC/ECS/OSS/RDS trước khi áp dụng IaC. Cần quyết định tài nguyên nào thuộc quyền quản lý của Terraform. Với tài nguyên đã có, Terraform **import** yêu cầu ID chính xác và cấu hình resource tương ứng:

~~~bash
# Ví dụ một tài nguyên VPC có thật cần được quản lý:
terraform import 'module.network.alicloud_vpc.this' '<vpc-id>'
terraform plan
~~~

Import chỉ đưa ánh xạ vào state; không tự viết đầy đủ mã HCL và không bảo đảm plan không có thay đổi. Sau import, kiểm tra mọi thuộc tính để tránh Terraform âm thầm đề xuất thay thế hoặc bỏ cấu hình đang có.

### 12.5. Môi trường tách biệt và quyền

**Dev, staging, production** nên có state, quyền RAM và quản lý thay đổi riêng. Dùng cùng module nhưng khác variables, policy và phê duyệt.

Không coi Terraform workspaces là ranh giới phân quyền bảo mật giữa các môi trường: nếu cùng backend và IAM identity có quyền vào tất cả state, người vận hành vẫn có thể ảnh hưởng đến production. Trong môi trường quan trọng, phân tách backend/OSS prefix hoặc bucket, account/project và IAM policy theo thiết kế thực tế.

## 13. Chi phí, bảo mật và khả năng khôi phục

### 13.1. IaC không có nghĩa là hạ tầng miễn phí

Từng resource được tạo có thể phát sinh phí:

| Resource | Thành phần chi phí | Cần theo dõi |
| --- | --- | --- |
| ECS | Instance-hours, disk, băng thông, public IP/EIP | Loại instance, thời gian chạy, data disk |
| VPC/vSwitch | Các thành phần mạng liên quan, NAT/endpoint/traffic khi sử dụng | Kiến trúc mạng thực tế |
| OSS | Dung lượng, yêu cầu API, băng thông, versioning và storage tier | Số bucket, object lifecycle, dữ liệu ra Internet |
| RDS | Instance class, storage, backup và các tùy chọn | HA, disk, read replica, I/O theo gói |
| State backend | OSS state, Tablestore lock, audit/log | Kích thước state, retention, quyền và số lần chạy |

Không đưa giá cố định vào template vì giá và khả năng mua thay đổi theo region, gói và thời điểm. Đối chiếu Pricing Calculator/billing thực tế của Alibaba Cloud, lập ngân sách và dùng tags phù hợp để phân bổ chi phí.

### 13.2. Bảo mật vòng đời IaC

Các yêu cầu tối thiểu:

1. **Nhận dạng thực thi:** RAM least privilege và credential ngắn hạn khi có thể.
2. **Bảo vệ state:** backend private, mã hóa, quyền đọc/ghi giới hạn, audit và lock.
3. **Secrets:** không lưu password/AccessKey trong HCL, .tfvars public, output hoặc log; hiểu rõ rủi ro lưu trong state.
4. **Mạng:** không mở security group toàn Internet; RDS private và whitelist hợp lý; không mặc định ECS cần public IP.
5. **Dữ liệu:** OSS block public access, encryption/versioning, RDS backup và recovery test.
6. **Vòng đời thay đổi:** code review, plan kiểm tra replace/destroy, approval trước apply, phương án rollback/migrate.
7. **Giám sát:** CloudMonitor/SLS/ARMS hoặc giải pháp quan sát đã triển khai để xác nhận resource hoạt động sau apply.

Đối với RDS, backup/khôi phục là thao tác nghiệp vụ quan trọng. Lệnh **terraform apply** không phải một công cụ rollback dữ liệu giao dịch: nếu schema hoặc instance bị xóa sai, việc phục hồi cần backup, PITR/khả năng DB tương ứng và kế hoạch được kiểm thử.

### 13.3. Tránh drift giữa console và HCL

Nếu kỹ sư chỉnh security group bằng console mà không cập nhật HCL, lần **terraform plan** sau có thể đề xuất khôi phục cấu hình cũ. Đây là drift giữa thực tế và mong muốn.

Quy trình xử lý:

1. Xác định ai đã sửa và vì sao.
2. So sánh kết quả plan với yêu cầu bảo mật và tình trạng hệ thống.
3. Nếu thay đổi hợp lệ, cập nhật HCL hoặc import/state migration đúng cách.
4. Nếu thay đổi sai, áp dụng cấu hình chính thức qua quy trình review.
5. Không dùng **ignore_changes** tràn lan để giấu drift quan trọng, đặc biệt security group, RDS whitelist hoặc OSS policy.

## 14. Bài thực hành: tạo một stack dev có thể tái sử dụng

**Đề bài:** Triển khai một VPC, hai vSwitch, một ECS riêng tư, một OSS bucket private và một RDS MySQL trong môi trường lab Alibaba Cloud. Không cần cài ứng dụng thật; trọng tâm là kiểm tra cấu trúc module, state và kết quả plan.

### Bước 1 — Chọn thông số được hỗ trợ

Xác minh region/zone, ECS image, ECS instance type, RDS MySQL 8.0 class và storage type, tên bucket duy nhất. Kiểm tra quyền RAM và quota; ước lượng chi phí thử nghiệm.

### Bước 2 — Chuẩn bị repository

Tạo đúng cấu trúc thư mục được mô tả trong bài. Sao chép các ví dụ tương ứng vào từng **main.tf**, khai báo provider ở root, cung cấp giá trị cho variables. Dùng local module paths, xác nhận inputs và outputs liên kết đúng.

### Bước 3 — Kiểm tra trước triển khai

Chạy:

~~~bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

Nếu **validate** báo lỗi schema, xem phiên bản provider và tài liệu resource đúng phiên bản. Nếu **plan/apply** báo thiếu instance class, image hoặc zone, xác minh region/zone thực tế; không khắc phục bằng cách tự gán bừa giá trị.

### Bước 4 — Triển khai có kiểm soát

Sau khi được phê duyệt, áp dụng plan. Chứng minh output trả về ID VPC, ECS, RDS và bucket đúng. Xác minh trên console hoặc API rằng các tài nguyên tồn tại ở region đã chọn.

### Bước 5 — Kiểm tra bảo mật và kết nối

Xác nhận app/db VSwitch không chồng CIDR; ECS không có inbound public ngoài chủ đích; RDS nằm trong VPC, whitelist chỉ cho dải cần thiết; OSS bucket có ACL private và cấu hình encryption/versioning như mong đợi. Nếu truy cập thực tế cần thêm network path hoặc RAM role, mô tả rõ các tài nguyên bổ sung.

### Bước 6 — Kiểm tra thay đổi

Thử thay một tag hoặc một tham số an toàn trên môi trường lab, chạy **plan** để quan sát thay đổi. Kiểm tra trường hợp chỉnh loại ECS hoặc CIDR có thể tạo kế hoạch replace; chỉ áp dụng khi hiểu rõ hậu quả.

### Bước 7 — Bàn giao và dọn lab

Ghi nhận cấu hình, outputs, vùng, chi phí, plan và các vấn đề gặp phải. Muốn hủy tài nguyên lab, **xem trước plan destroy**, kiểm tra backup/dữ liệu và nhận phê duyệt theo quy trình. OSS có object/versioning và RDS có dữ liệu có thể cần xử lý riêng; không giả định destroy sẽ luôn thành công hoặc an toàn.

| Tiêu chí | Bằng chứng hoàn thành |
| --- | --- |
| Module hóa | Bốn child module có inputs/outputs rõ ràng |
| Kết nối | Root truyền app_vswitch_id, db_vswitch_id và SG ID |
| Đúng vùng | Zone và instance class được xác minh hỗ trợ |
| Xác thực | Không có credential hard-code trong HCL |
| State | Backend/locking được mô tả hoặc cấu hình cho môi trường được phép |
| Validation | fmt và validate thành công; plan được kiểm tra |
| Tài nguyên | VPC, ECS, OSS, RDS tạo đúng theo mục tiêu |
| Bảo mật | Security group, DB whitelist, OSS private được kiểm tra |
| Chi phí | Có ước lượng và chính sách dọn lab |

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider không tải được | Sai source/version, proxy hoặc registry không truy cập được | Kiểm tra required_providers, phiên bản Terraform và kết nối |
| Unauthorized/Forbidden | RAM role thiếu quyền, credential sai/hết hạn | Kiểm tra identity thực thi, scope quyền và session STS |
| Invalid zone / instance type | ECS/RDS class không khả dụng trong zone | Dùng data source hoặc console xác minh class/zone |
| InvalidParameter về subnet | CIDR ngoài VPC hoặc hai vSwitch chồng lấn | Kiểm tra thiết kế CIDR và ràng buộc VPC |
| BucketAlreadyExists | Tên OSS bucket đã được dùng | Đặt tên khác hợp lệ và duy nhất |
| RDS không tạo được | Không hỗ trợ engine/class/storage/zone hoặc quota | Kiểm tra tổ hợp cấu hình và quota |
| State lock error | Apply song song, lock cũ hoặc cấu hình Tablestore lỗi | Kiểm tra job khác, quyền, endpoint và lock thực tế; không force-unlock khi chưa chắc |
| Plan muốn replace tài nguyên quan trọng | Thay thuộc tính ForceNew hoặc địa chỉ state đổi | Dừng apply, kiểm tra migration, moved/import và backup |
| Plan lặp lại diff OSS ACL | Bucket và ACL resource cùng quản lý một thuộc tính | Dùng standalone ACL và ignore_changes chính xác trên bucket |
| Có drift sau chỉnh console | Thực tế lệch khỏi HCL/state | Review thay đổi, cập nhật mã hoặc điều chỉnh lại theo chính sách |

## 16. Checklist khi dùng Terraform module trong thực tế

- [ ] Mỗi module có một trách nhiệm rõ ràng, inputs/outputs có type và được ghi tài liệu.
- [ ] Provider và module được pin version, có quy trình cập nhật/thử nghiệm.
- [ ] Root module tách theo môi trường, state và quyền RAM phù hợp.
- [ ] Đã chọn region/zone/instance class/disk phù hợp trước khi apply.
- [ ] VPC/vSwitch CIDR không chồng lấn, security group chỉ mở cổng cần thiết.
- [ ] ECS không bị phơi public ngoài chủ đích; identity của workload không dùng AccessKey dài hạn nếu có lựa chọn an toàn.
- [ ] OSS bucket private, có kiểm soát public access, encryption, lifecycle/versioning theo dữ liệu thực.
- [ ] RDS có quyền truy cập mạng tối thiểu, tài khoản riêng, backup và phương án khôi phục.
- [ ] Remote state trên OSS được bảo vệ, có locking và không để secret lộ qua plan/log/Git.
- [ ] CI thực hiện fmt, validate, plan, policy review và apply có phê duyệt.
- [ ] Mọi replace/destroy resource chứa dữ liệu đều được đánh giá về downtime và backup.
- [ ] Có tags, ước lượng chi phí, giám sát và kế hoạch dọn môi trường lab.

Terraform module giúp nhóm xây dựng hạ tầng Alibaba Cloud một cách nhất quán, có thể tái sử dụng và kiểm tra thay đổi trước khi triển khai. Giá trị lớn nhất nằm ở **giao diện module rõ ràng**, **state được quản lý an toàn**, **tham chiếu tài nguyên đúng**, **quy trình review/plan/apply nghiêm túc** và **khả năng vận hành sau khi tạo tài nguyên**, thay vì chỉ rút ngắn số dòng HCL.

## Tài liệu tham khảo

- [Terraform Registry — Alibaba Cloud Provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs)
- [Terraform Registry — VPC resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/vpc)
- [Terraform Registry — ECS instance resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance)
- [Terraform Registry — OSS bucket resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/oss_bucket)
- [Terraform Registry — RDS instance resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/db_instance)
- [HashiCorp — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss)
- [Alibaba Cloud — Terraform authentication](https://www.alibabacloud.com/help/en/terraform/terraform-authentication)
- [Alibaba Cloud — OSS remote state and Tablestore locking](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend)

Các liên kết là điểm đối chiếu thông số mới nhất trước khi chạy; bài học sử dụng ví dụ có điều kiện, vì khả năng cung cấp tài nguyên và hành vi provider có thể thay đổi theo phiên bản.
