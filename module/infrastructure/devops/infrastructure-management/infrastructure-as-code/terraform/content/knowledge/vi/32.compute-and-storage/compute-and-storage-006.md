# Nhận diện tài nguyên có tên duy nhất hoặc giới hạn dung lượng khi tạo trước hủy sau

Khi Terraform thay thế một tài nguyên, thứ tự mặc định thường là hủy tài nguyên cũ rồi mới tạo tài nguyên mới nếu provider yêu cầu replacement. Với một số loại tài nguyên, khoảng gián đoạn đó có thể ảnh hưởng tới ứng dụng hoặc người dùng. Lifecycle rule `create_before_destroy` cho phép Terraform tạo đối tượng thay thế trước, sau đó mới hủy đối tượng cũ. Cách làm này hữu ích khi hai phiên bản có thể cùng tồn tại trong một khoảng thời gian ngắn.

Tuy nhiên, tạo trước hủy sau chỉ hoạt động khi hệ thống cho phép hai đối tượng cùng tồn tại. Nếu tên tài nguyên phải duy nhất trong phạm vi account hoặc toàn dịch vụ, đối tượng mới không thể dùng lại tên của đối tượng cũ khi cả hai còn sống. Nếu quota hoặc dung lượng đã gần chạm giới hạn, việc giữ đồng thời hai phiên bản có thể làm thao tác tạo mới thất bại. Vì vậy, cần kết hợp chiến lược tên duy nhất, giới hạn dung lượng, quota và kiểm tra dependency trước khi bật lifecycle rule.

Bài học này trình bày cách phân biệt Terraform address với tên tài nguyên từ provider, tạo tên duy nhất có thể truy vết, dùng `create_before_destroy` đúng chỗ, giới hạn capacity bằng validation và policy, tính headroom cho giai đoạn overlap, bảo vệ dữ liệu và review kế hoạch replacement trước khi apply.

## 1. Nhận diện tài nguyên và phạm vi tên duy nhất

Một tài nguyên Terraform có nhiều loại định danh. Nhầm lẫn các định danh này dễ dẫn đến collision, replacement ngoài dự kiến hoặc xóa nhầm tài nguyên.

### 1.1. Terraform resource address

Resource address là định danh Terraform dùng để tham chiếu một đối tượng trong cấu hình và state.

Ví dụ:

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "team-artifacts-example"
}
~~~

Địa chỉ Terraform là `aws_s3_bucket.artifacts`. Địa chỉ này xác định resource block trong module hiện tại. Nếu resource nằm trong module hoặc dùng `for_each`, địa chỉ sẽ có thêm module path hoặc instance key.

Resource address không phải tên bucket trên cloud. Có thể đổi label Terraform mà không đổi tên remote object, hoặc đổi tên remote object trong khi giữ nguyên label. Hai thao tác có tác động khác nhau tới state và kế hoạch thay đổi.

### 1.2. Remote name hoặc provider ID

Provider thường trả về một ID hoặc tên nhận diện từ API cloud:

- S3 bucket có tên bucket.
- Database có identifier hoặc endpoint.
- Disk có volume ID.
- VM có instance ID và có thể có name tag.
- DNS zone có zone ID và domain name.

Phạm vi duy nhất phụ thuộc dịch vụ. Tên bucket có thể duy nhất toàn cầu trong partition của dịch vụ; tên database có thể duy nhất trong một account/region hoặc trong một network; tên VM có thể chỉ là tag không cần duy nhất. Cần đọc giới hạn của resource type cụ thể.

### 1.3. Các phạm vi uniqueness thường gặp

| Phạm vi | Ví dụ | Hệ quả khi tạo trước hủy sau |
|---|---|---|
| Toàn dịch vụ/toàn cầu | Tên bucket trong namespace toàn cầu | Phải tạo tên mới khác tên cũ |
| Account/project | Tên resource duy nhất trong một account | Có thể dùng cùng tên ở account khác nhưng không cùng account |
| Region | Identifier duy nhất trong region | Tạo phiên bản mới ở region khác có thể không xung đột |
| Parent resource | Tên child phải duy nhất trong một cluster/database | Cần chọn tên child mới hoặc đổi parent |
| Không yêu cầu duy nhất | Tag Name của VM | Có thể cùng tên hiển thị, nhưng cần ID để phân biệt |

Không suy ra phạm vi duy nhất từ tên thuộc tính. Kiểm tra tài liệu provider và API service trước khi thiết kế naming strategy.

### 1.4. Tên duy nhất khác với Terraform address ổn định

Với `for_each`, key xác định Terraform address của từng instance. Key nên ổn định theo danh tính nghiệp vụ, ví dụ `blue`, `green` hoặc mã lab. Nếu key thay đổi, Terraform có thể coi instance cũ bị xóa và instance mới được tạo.

Tên remote object có thể được sinh từ key, prefix, environment hoặc suffix. Giữ hai khái niệm riêng giúp thay đổi tên cloud mà không vô tình làm thay đổi identity trong Terraform.

## 2. Thiết kế naming strategy

Tên tài nguyên nên vừa đáp ứng quy tắc provider vừa hỗ trợ truy vết owner, môi trường và vòng đời.

### 2.1. Thành phần của một tên

Một quy ước phổ biến:

~~~text
<organization>-<service>-<environment>-<purpose>-<unique-suffix>
~~~

Ví dụ:

~~~text
acme-payments-prod-artifacts-a1b2c3d4
acme-training-lab-network-7f31a9c2
~~~

Không phải dịch vụ nào cũng cho phép dấu gạch ngang, chữ hoa hoặc tên dài. Chuẩn hóa tên trước khi truyền vào resource và kiểm tra độ dài theo giới hạn của provider.

### 2.2. Dùng prefix theo môi trường và dịch vụ

Tên nên cho biết resource thuộc ứng dụng nào và môi trường nào. Điều này giúp người vận hành nhận diện nhanh khi xem console, billing hoặc audit log.

Không đưa dữ liệu cá nhân, secret, account credential hoặc thông tin nội bộ nhạy cảm vào tên resource. Tên có thể xuất hiện trong URL, log, metric và thông báo lỗi.

### 2.3. Tạo suffix duy nhất

Khi dịch vụ yêu cầu tên duy nhất, có thể dùng một suffix được tạo một lần và lưu trong Terraform state. Ví dụ dùng provider Random:

~~~hcl
terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

variable "name_prefix" {
  type = string

  validation {
    condition     = can(regex("^[a-z0-9-]{3,40}$", var.name_prefix))
    error_message = "name_prefix phải dài 3-40 ký tự và chỉ chứa chữ thường, số hoặc dấu gạch ngang."
  }
}

variable "release_id" {
  description = "Mã release dùng để yêu cầu tên mới khi cần replacement"
  type        = string
}

resource "random_id" "name_suffix" {
  byte_length = 4

  keepers = {
    release_id = var.release_id
  }
}

locals {
  remote_name = format("%s-%s", var.name_prefix, random_id.name_suffix.hex)
}
~~~

`random_id` tạo suffix và giữ giá trị trong state. Khi `release_id` không đổi, suffix được giữ ổn định qua các lần plan/apply. Khi `release_id` đổi, `random_id` được thay thế và sinh suffix mới.

Bốn byte tạo ra suffix hex tám ký tự. Với namespace toàn cầu hoặc quy mô lớn, cần cân nhắc độ dài suffix và xác suất collision; có thể kết hợp account/project ID rút gọn hoặc tăng byte length theo giới hạn tên dịch vụ.

### 2.4. Không dùng timestamp làm suffix mặc định

Gắn timestamp hiện tại vào tên trong mỗi lần plan có thể khiến Terraform nhìn thấy giá trị mới liên tục, dẫn đến replacement không cần thiết. Suffix nên thay đổi theo một sự kiện có chủ đích như release ID, generation hoặc migration ID.

### 2.5. Không coi random suffix là bảo đảm uniqueness tuyệt đối

Random suffix giảm xác suất trùng nhưng không thay thế kiểm tra API. Với dịch vụ có namespace toàn cầu, vẫn có thể xảy ra collision. Provider/API sẽ trả lỗi nếu tên đã được sử dụng.

Nếu collision xảy ra, cần tạo suffix mới theo quy trình có kiểm soát, xem xét state và plan rồi chạy lại. Không sửa state thủ công để ép tên đã bị chiếm.

## 3. Khi nào cần create before destroy?

Terraform có thể thay thế resource khi một thuộc tính không thể cập nhật tại chỗ, provider đánh dấu thuộc tính ForceNew, hoặc dependency khiến resource cần được tạo lại.

Lifecycle rule:

~~~hcl
lifecycle {
  create_before_destroy = true
}
~~~

yêu cầu Terraform ưu tiên tạo resource thay thế trước khi hủy resource cũ.

### 3.1. Thứ tự mặc định và thứ tự tạo trước hủy sau

Giả sử thay đổi một thuộc tính khiến resource phải replacement.

**Thứ tự mặc định:**

~~~mermaid
flowchart LR
    A["Destroy resource cũ"] --> B["Create resource mới"]
~~~

**Khi bật create_before_destroy:**

~~~mermaid
flowchart LR
    A["Create resource mới"] --> B["Kiểm tra dependency / chuyển traffic"] --> C["Destroy resource cũ"]
~~~

Terraform điều khiển thứ tự thao tác trong dependency graph. Bước chuyển traffic hoặc kiểm tra health thường cần được thiết kế bằng resource/service riêng hoặc quy trình triển khai của ứng dụng; lifecycle rule tự nó không tạo ra bước chuyển traffic.

### 3.2. Gắn lifecycle vào resource cần thay thế

Ví dụ EC2 instance có thể cần replacement khi AMI thay đổi:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name = var.instance_name
  }
}
~~~

Trong lúc replacement, hai instance có thể cùng tồn tại. Điều này hữu ích nếu hệ thống có đủ quota và ứng dụng có thể phục vụ từ cả hai instance. Nhưng nếu instance name chỉ là tag, việc trùng tag không nhất thiết gây lỗi; hãy dùng instance ID hoặc suffix để quan sát rõ hai phiên bản.

### 3.3. Lifecycle rule áp dụng cho replacement

`create_before_destroy` không tạo một bản sao mới ở mọi lần apply. Nó ảnh hưởng tới thứ tự khi Terraform cần thay thế resource. Nếu thuộc tính thay đổi được cập nhật tại chỗ theo provider, có thể không có replacement.

Luôn đọc plan để biết provider đang đề xuất update in-place hay destroy/create.

### 3.4. Không bảo đảm zero downtime

Tạo resource mới trước giúp giảm khoảng trống giữa hai phiên bản, nhưng không tự bảo đảm dịch vụ không gián đoạn. Còn cần:

- Resource mới đã sẵn sàng và health check đạt.
- Load balancer hoặc service discovery chuyển traffic đúng lúc.
- Session, connection và dữ liệu được xử lý phù hợp.
- Dependency downstream có thể dùng đồng thời hai phiên bản.
- Có bước xác nhận trước khi xóa resource cũ.

Với database, volume hoặc resource giữ dữ liệu, cần kế hoạch migration riêng.

## 4. Tên duy nhất để hai phiên bản cùng tồn tại

Nếu provider yêu cầu tên duy nhất, dùng cùng một tên cho resource cũ và mới sẽ khiến create-before-destroy thất bại. Phải tạo tên mới cho phiên bản mới.

### 4.1. Ví dụ bucket có tên mới khi release thay đổi

~~~hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = local.remote_name

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    ManagedBy = "terraform"
    Purpose   = "release-artifacts"
  }
}
~~~

Khi `release_id` thay đổi, suffix của `random_id.name_suffix` thay đổi, làm `local.remote_name` có tên mới. Terraform có thể tạo bucket mới trước khi xóa bucket cũ.

Ví dụ này chỉ minh họa vòng đời tên. Bucket cũ có thể chứa object; việc tạo bucket mới không tự sao chép dữ liệu, policy, notification hoặc lifecycle configuration từ bucket cũ. Cần migration/copy và chuyển consumer trước khi xóa bucket cũ. Với S3, bucket còn object thường không thể xóa nếu chưa làm rỗng; chỉ xóa object sau khi đã xác nhận retention, backup và migration. Không bật force_destroy một cách tùy tiện để làm replacement thành công.

### 4.2. Tên versioned hoặc blue/green

Một số hệ thống dùng hai slot tên cố định:

~~~text
service-blue
service-green
~~~

Tại mỗi lần phát hành, slot không hoạt động được cập nhật trước, sau đó traffic chuyển sang slot mới. Cách này cần quản lý trạng thái active slot rõ ràng và có đủ capacity cho cả hai slot.

Nếu dùng slot cố định, phải tránh việc Terraform cố tạo slot đang tồn tại khi old resource chưa được giải phóng. Có thể dùng resource identity và state phù hợp cho từng slot.

### 4.3. Tách tên resource và endpoint ổn định

Consumer không nên phụ thuộc trực tiếp vào tên versioned của backend nếu có thể. Dùng load balancer, DNS alias, service discovery hoặc một endpoint ổn định để chuyển từ resource cũ sang mới.

Quy trình thường gồm:

1. Tạo resource mới với tên/version mới.
2. Cấu hình và kiểm tra health.
3. Chuyển endpoint/traffic.
4. Quan sát hoạt động.
5. Thu hồi resource cũ.

Terraform có thể quản lý các thành phần của luồng này, nhưng cần biểu diễn dependency và điều kiện readiness phù hợp.

## 5. Hiểu dependency graph khi tạo trước hủy sau

Terraform xây dựng dependency graph từ tham chiếu trong cấu hình và các quan hệ explicit dependency. Graph quyết định thứ tự create, update và destroy.

### 5.1. Dependency giữa resource

Ví dụ instance tham chiếu subnet:

~~~hcl
resource "aws_instance" "application" {
  subnet_id = aws_subnet.private.id
  ami       = var.ami_id
}
~~~

Terraform biết instance phụ thuộc subnet qua reference. Khi tạo, subnet phải tồn tại trước instance. Khi destroy, thứ tự thường đảo lại để xóa instance trước subnet.

### 5.2. Propagation của create_before_destroy

Khi một resource bật `create_before_destroy`, Terraform có thể lan truyền hành vi này tới dependency của nó để giữ đúng thứ tự graph. Điều này giúp tránh việc dependency bị xóa trước khi resource mới phụ thuộc vào nó được tạo.

Sự lan truyền có thể ảnh hưởng tới thứ tự replacement của các resource liên quan. Không nên bật lifecycle một cách máy móc ở mọi resource; đọc plan graph và đánh giá cả dependency.

### 5.3. Dependency cycle

Nếu hai resource phụ thuộc vòng tròn, Terraform không thể xác định thứ tự an toàn. Lifecycle rule không giải quyết được dependency cycle. Cần thiết kế lại graph, tách resource, dùng output/data source hoặc tạo bước triển khai riêng.

### 5.4. depends_on không thay thế readiness check

`depends_on` yêu cầu thứ tự giữa các resource/module nhưng không chứng minh dịch vụ đã sẵn sàng về mặt ứng dụng. Một VM có thể đã được tạo nhưng service bên trong chưa khởi động hoặc chưa qua health check.

Dùng health check, deployment controller hoặc pipeline validation để xác nhận readiness trước khi chuyển traffic và destroy phiên bản cũ.

## 6. Giới hạn dung lượng bằng input validation

Dung lượng storage và compute capacity cần có giới hạn hợp lý. Module nên khai báo min/max, đơn vị và quy tắc số nguyên nếu provider yêu cầu.

### 6.1. Giới hạn dung lượng volume

~~~hcl
variable "volume_size_gib" {
  description = "Dung lượng EBS volume tính theo GiB"
  type        = number
  default     = 20

  validation {
    condition = var.volume_size_gib >= 8 &&
      var.volume_size_gib <= 100 &&
      var.volume_size_gib == floor(var.volume_size_gib)

    error_message = "volume_size_gib phải là số nguyên từ 8 đến 100 GiB."
  }
}
~~~

Giới hạn ví dụ phải được điều chỉnh theo loại volume, account quota và yêu cầu lab. Phân biệt GB với GiB vì dịch vụ và giao diện có thể dùng đơn vị khác nhau.

### 6.2. Giới hạn số lượng resource

~~~hcl
variable "node_count" {
  type    = number
  default = 1

  validation {
    condition = var.node_count >= 1 &&
      var.node_count <= 3 &&
      var.node_count == floor(var.node_count)

    error_message = "node_count phải là số nguyên từ 1 đến 3."
  }
}
~~~

Số lượng node không chỉ ảnh hưởng chi phí mà còn ảnh hưởng quota instance, IP, disk và network interface.

### 6.3. Kiểm tra capacity giữa nhiều input

Có thể kiểm tra tổng dung lượng dự kiến dựa trên số lượng volume và kích thước mỗi volume:

~~~hcl
variable "volume_count" {
  type = number

  validation {
    condition     = var.volume_count >= 1 && var.volume_count <= 5 && var.volume_count == floor(var.volume_count)
    error_message = "volume_count phải là số nguyên từ 1 đến 5."
  }
}

variable "volume_size_gib" {
  type = number

  validation {
    condition     = var.volume_size_gib >= 8 && var.volume_size_gib <= 100
    error_message = "volume_size_gib phải từ 8 đến 100 GiB."
  }
}

variable "max_lab_storage_gib" {
  type    = number
  default = 250
}

locals {
  requested_storage_gib = var.volume_count * var.volume_size_gib
}
~~~

Nếu cần kiểm tra tổng dung lượng so với budget input, có thể đặt điều kiện ở một variable validation hỗ trợ tham chiếu biến khác (Terraform 1.9.0 trở lên) hoặc precondition tại resource/module phù hợp.

Ví dụ precondition ở resource:

~~~hcl
resource "aws_ebs_volume" "data" {
  count             = var.volume_count
  availability_zone = var.availability_zone
  size              = var.volume_size_gib
  type              = "gp3"

  lifecycle {
    precondition {
      condition     = local.requested_storage_gib <= var.max_lab_storage_gib
      error_message = "Tổng dung lượng volume vượt giới hạn lab."
    }
  }
}
~~~

Trong thực tế, cần xác minh precondition phù hợp với cấu trúc resource và phiên bản Terraform của module. Mục tiêu là chặn tổng capacity trước khi tạo các volume.

### 6.4. Validation không thay thế quota của cloud

Input validation chỉ kiểm tra các giá trị trong module. Nó không biết account đã dùng bao nhiêu quota, có bao nhiêu volume đang chạy hoặc service limit hiện tại là bao nhiêu.

Kết hợp:

- Validation ở module.
- Policy trên plan.
- Quota/service limit ở provider.
- Kiểm tra inventory và capacity hiện tại.
- Approval khi vượt ngưỡng.

## 7. Tính headroom cho giai đoạn overlap

Khi tạo trước hủy sau, old và new resource có thể cùng tồn tại. Capacity phải đủ cho tổng hai phiên bản trong thời gian chuyển đổi.

### 7.1. Công thức capacity cơ bản

\[
C_{\text{peak}} = C_{\text{old}} + C_{\text{new}} + C_{\text{other}}
\]

Trong đó:

- `C_old` là dung lượng resource cũ đang chiếm.
- `C_new` là dung lượng resource mới cần tạo.
- `C_other` là capacity đang được các workload khác sử dụng.

Điều kiện cơ bản:

\[
C_{\text{peak}} \leq Q_{\text{limit}}
\]

`Q_limit` là quota tổng được cấp trong phạm vi account/region/zone. `C_other` đã tính phần capacity mà workload khác đang sử dụng, vì vậy so sánh peak demand với giới hạn tổng.

### 7.2. Ví dụ volume

Một lab đang dùng hai volume 40 GiB. Khi thay thế cả hai volume theo cách tạo trước hủy sau, peak demand có thể là bốn volume và 160 GiB, chưa tính snapshot hoặc volume khác trong account.

Nếu quota còn lại chỉ cho phép thêm một volume, replacement có thể thất bại dù cấu hình mới hợp lệ về mặt HCL.

### 7.3. Capacity không chỉ là dung lượng

Một resource có thể tiêu thụ nhiều quota:

- Số lượng instance.
- vCPU quota.
- RAM hoặc accelerator.
- Số lượng disk và tổng GiB.
- IOPS và throughput.
- IP address và network interface.
- Load balancer, target và listener.
- Database instance count và storage.
- Snapshot count và snapshot storage.

Cần tính đúng dimension bị giới hạn. Có đủ GiB không có nghĩa còn đủ IOPS hoặc số lượng volume.

### 7.4. Chừa headroom cho hoạt động bình thường

Không sử dụng 100% quota làm mục tiêu vận hành. Chừa capacity cho scaling, recovery, replacement và những workload khác. Headroom cần được định nghĩa theo môi trường và mức biến động dự kiến.

## 8. Quản lý dung lượng storage theo đặc tính dịch vụ

Các loại storage có quy tắc thay đổi capacity khác nhau. Không áp dụng cùng một giả định cho block storage, object storage và database storage.

### 8.1. Block storage

Block volume thường có kích thước và performance configuration riêng. Một số dịch vụ hỗ trợ tăng dung lượng tại chỗ nhưng không hỗ trợ giảm; một số thay đổi loại volume hoặc zone có thể yêu cầu replacement.

Trước khi thay đổi:

- Kiểm tra size range và increment.
- Kiểm tra khả năng online modification.
- Xác định có cần filesystem resize bên trong VM không.
- Kiểm tra IOPS/throughput quota.
- Xác định snapshot/backup trước migration.
- Xem plan để biết update hay replacement.

### 8.2. Object storage

Object storage thường không khai báo capacity cố định như block volume. Chi phí phụ thuộc số object, tổng byte, request, replication, lifecycle và data transfer.

Giới hạn cần đặt ở tầng ứng dụng, policy, quota hoặc budget. Terraform có thể quản lý bucket, lifecycle và policy, nhưng không phải lúc nào cũng giới hạn được tổng dung lượng object theo cách đơn giản.

### 8.3. Database storage

Database managed có thể tách storage, IOPS, backup retention và instance class. Tăng storage có thể được hỗ trợ tại chỗ; giảm storage có thể yêu cầu migration sang instance mới.

Khi replacement database:

- Xác định downtime chấp nhận được.
- Backup và restore test.
- Replication hoặc migration dữ liệu.
- Endpoint cutover.
- Connection drain và rollback.
- Retention của database cũ.

Không bật create-before-destroy cho database chỉ vì muốn tránh downtime. Hai database cùng chạy không đồng nghĩa dữ liệu được đồng bộ.

### 8.4. Snapshot và backup cũng tiêu thụ capacity

Snapshot có thể tiếp tục tính phí sau khi volume bị xóa. Đặt retention và cleanup policy riêng; không xóa backup chỉ để giảm cost nếu chưa xác nhận yêu cầu khôi phục và retention.

## 9. Ví dụ tạo volume mới trước khi thu hồi volume cũ

Giả sử một ứng dụng cần thay volume vì thuộc tính bất biến như availability zone thay đổi. Hai volume có thể cùng tồn tại tạm thời, nhưng dữ liệu cần được sao chép hoặc phục hồi sang volume mới.

Ví dụ resource:

~~~hcl
resource "aws_ebs_volume" "data" {
  availability_zone = var.availability_zone
  size              = var.volume_size_gib
  type              = "gp3"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name      = var.volume_name
    ManagedBy = "terraform"
  }
}
~~~

Lifecycle rule chỉ điều khiển thứ tự tạo và hủy volume. Nó không tự detach volume cũ, copy filesystem, mount volume mới hoặc bảo đảm dữ liệu nhất quán. Các bước migration cần được thiết kế riêng, có backup và kiểm tra dữ liệu.

Nếu tên tag cần phân biệt hai volume trong thời gian overlap, có thể thêm generation/release suffix vào tag Name. Volume ID vẫn là định danh remote duy nhất.

## 10. Giới hạn replacement trong các tình huống không thể cùng tồn tại

Có resource không thể tạo hai phiên bản đồng thời vì tên cố định, singleton constraint hoặc quota. Trong trường hợp đó, create-before-destroy có thể không khả thi.

### 10.1. Tên cố định không thể đổi

Ví dụ một DNS record hoặc resource có identifier cố định trong parent scope. Nếu API từ chối hai resource cùng tên, Terraform không thể tạo bản mới trước khi bản cũ bị xóa.

Lựa chọn:

- Thiết kế tên versioned nếu dịch vụ hỗ trợ.
- Tách endpoint ổn định khỏi resource versioned.
- Dùng blue/green slot.
- Chấp nhận destroy-before-create với downtime có kế hoạch.
- Thực hiện migration qua một bước trung gian.

### 10.2. Singleton resource

Một số resource chỉ cho phép một đối tượng trong account hoặc parent. Không thể có old/new đồng thời. Lifecycle rule không thể thay đổi giới hạn của API.

Cần xác định trước khi triển khai và ghi rõ chiến lược thay thế trong runbook.

### 10.3. Quota không đủ

Nếu quota không đủ cho overlap, có thể xin tăng quota, giảm kích thước, thay đổi batch hoặc chọn migration có downtime. Không tự động tắt create-before-destroy chỉ để plan thành công nếu điều đó làm thay đổi yêu cầu availability mà chưa được phê duyệt.

## 11. Kết hợp create_before_destroy với các lifecycle rule khác

Terraform có các lifecycle meta-argument khác như `prevent_destroy`, `ignore_changes`, `replace_triggered_by` và precondition/postcondition.

### 11.1. prevent_destroy

`prevent_destroy` chặn kế hoạch destroy resource khi rule còn được khai báo trong cấu hình.

~~~hcl
resource "aws_s3_bucket" "important_data" {
  bucket = var.bucket_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Nếu replacement cần destroy object cũ, prevent_destroy có thể làm plan thất bại. Chỉ dùng cho resource cần bảo vệ khỏi thao tác xóa và hiểu rõ quy trình migration. Bỏ resource block khỏi cấu hình cũng có thể làm mất cơ chế bảo vệ này, nên cần thêm IAM/policy và backup.

### 11.2. ignore_changes

`ignore_changes` bỏ qua một số thay đổi thuộc tính trong diff. Nó không phải cách giải quyết quota hoặc collision tên và có thể che drift quan trọng.

Dùng khi có thuộc tính được một hệ thống khác quản lý theo thiết kế rõ ràng. Ghi lý do và review định kỳ.

### 11.3. replace_triggered_by

`replace_triggered_by` có thể yêu cầu resource replacement khi một resource hoặc attribute liên quan thay đổi. Khi dùng với create-before-destroy, cần tính capacity cho replacement và xác định resource nào sẽ được tạo lại.

Không dùng trigger thay thế nếu thay đổi chỉ cần update in-place.

### 11.4. Preconditions và postconditions

Precondition có thể chặn thao tác nếu điều kiện đầu vào hoặc capacity chưa đáp ứng. Postcondition có thể kiểm tra thuộc tính sau khi resource được tạo/đọc.

Các điều kiện này bổ sung cho quota và policy; chúng không tự truy vấn mọi service quota nếu cấu hình không có data source hoặc cơ chế kiểm tra tương ứng.

## 12. Review Terraform plan khi có replacement

Trước khi apply, đọc kỹ plan để xác định resource nào bị thay thế và lý do.

### 12.1. Nhận biết replacement

Terraform plan thường đánh dấu resource sẽ bị destroy/create hoặc replacement. Kiểm tra:

- Resource address.
- Thuộc tính gây replacement.
- Remote name/identifier cũ và mới.
- Thứ tự create/destroy.
- Dependency bị ảnh hưởng.
- Dữ liệu có cần migration không.
- Capacity peak và quota.
- Chi phí trong thời gian overlap.

Không chỉ nhìn ký hiệu replacement; cần hiểu provider và API đang yêu cầu điều gì.

### 12.2. Kiểm tra uniqueness

Với resource có tên duy nhất:

- Tên mới có khác tên cũ không?
- Tên có đúng quy tắc ký tự và độ dài không?
- Có thể collision với resource ngoài state không?
- Suffix có ổn định giữa plan và apply không?
- Resource consumer có thể chuyển sang tên mới không?

### 12.3. Kiểm tra capacity và quota

Tính peak demand trong lúc hai phiên bản cùng tồn tại. Kiểm tra quota ở đúng account, region, zone và service. Nếu quota cần tăng, phải có kết quả xác nhận trước khi apply.

### 12.4. Kiểm tra dữ liệu và rollback

Với resource giữ dữ liệu, xác định:

- Backup/snapshot có tồn tại và restore được không?
- Data migration thực hiện ở bước nào?
- Có dual-write hoặc replication không?
- Endpoint cutover ra sao?
- Khi phiên bản mới lỗi, có thể quay về bản cũ không?
- Khi nào được phép xóa bản cũ?

Terraform replacement không tự tạo rollback cho dữ liệu ứng dụng.

## 13. Đưa guardrail vào CI/CD

Pipeline có thể kiểm tra naming, capacity và replacement trước khi cho phép apply.

### 13.1. Các kiểm tra trước plan

- Format và validate cấu hình.
- Validate input name, size và count.
- Kiểm tra required provider và lock file.
- Chọn đúng backend/state và environment.
- Xác minh account/region identity.

### 13.2. Các kiểm tra sau plan

- Phát hiện replacement.
- Tính peak capacity.
- Kiểm tra resource type và region allowlist.
- Xác minh tên duy nhất hoặc suffix versioned.
- Cảnh báo chi phí overlap.
- Kiểm tra resource có dữ liệu cần migration.
- Yêu cầu approval cho destructive change.

### 13.3. Tách plan và apply

Saved plan cần được review và apply đúng artifact đã duyệt. Không tạo lại plan khác sau approval nếu muốn giữ nguyên nội dung đã review.

Nếu state thay đổi và plan stale, tạo plan mới và review lại. Không dùng force unlock hoặc sửa state để ép một replacement cũ chạy tiếp.

### 13.4. Ghi metadata cho replacement

Metadata có thể lưu:

- Commit SHA.
- Resource address.
- Old/new remote identifier.
- Thuộc tính gây replacement.
- Capacity trước, trong và sau replacement.
- Quota check result.
- Migration/backup reference.
- Approval và người thực hiện.

Không đưa secret vào metadata hoặc log.

## 14. Các lỗi thường gặp

### Dùng lại tên cũ khi hai resource phải cùng tồn tại

API có thể từ chối tạo resource mới vì collision. Dùng tên versioned hoặc suffix duy nhất.

### Suffix thay đổi mỗi lần plan

Tên remote liên tục thay đổi khiến resource bị replacement không cần thiết. Dùng suffix ổn định được lưu trong state và chỉ đổi theo release/generation có chủ đích.

### Cho rằng create_before_destroy bảo đảm zero downtime

Resource mới có thể chưa sẵn sàng hoặc traffic chưa được chuyển. Thêm health check, cutover và readiness workflow.

### Không tính quota cho hai phiên bản

Resource mới có thể thất bại vì old resource vẫn chiếm capacity. Tính peak usage trước khi apply.

### Dùng lifecycle rule cho resource singleton

API không cho phép hai resource cùng tồn tại. Chọn migration có bước trung gian hoặc downtime có kế hoạch.

### Giảm dung lượng storage trực tiếp

Một số dịch vụ không hỗ trợ shrink tại chỗ. Kiểm tra khả năng resize; nếu cần replacement, lên kế hoạch copy/restore dữ liệu.

### Xóa resource cũ ngay sau khi tạo mới

Resource mới có thể chưa health hoặc dữ liệu chưa đồng bộ. Chỉ cleanup sau khi cutover và xác nhận thành công.

### Bỏ qua resource phụ trợ

Snapshot, IP, volume attachment hoặc backup có thể còn tồn tại và tiếp tục tính phí. Kiểm tra inventory sau replacement.

### Dùng prevent_destroy như backup

Lifecycle guard chỉ chặn một số kế hoạch Terraform. Nó không thay thế backup, IAM hoặc recovery test.

## 15. Checklist trước khi dùng create_before_destroy

Trước khi bật lifecycle rule, kiểm tra:

- [ ] Resource type có hỗ trợ hai phiên bản cùng tồn tại không?
- [ ] Phạm vi uniqueness của tên đã được xác định.
- [ ] Tên mới khác tên cũ nếu dịch vụ yêu cầu.
- [ ] Naming suffix ổn định và có thể truy vết.
- [ ] Resource address/for_each key không thay đổi ngoài chủ đích.
- [ ] Provider có yêu cầu replacement cho thuộc tính đang đổi không?
- [ ] Dependency graph không có cycle.
- [ ] Dependency cần được tạo trước có đủ capacity.
- [ ] Quota đủ cho old + new + workload khác.
- [ ] Chi phí overlap đã được tính.
- [ ] Có health check và traffic cutover nếu cần.
- [ ] Dữ liệu được backup/migrate nếu resource có stateful data.
- [ ] Resource cũ chỉ bị xóa sau khi phiên bản mới được xác nhận.
- [ ] Plan artifact và approval gắn với đúng commit/state.
- [ ] Có phương án xử lý khi create hoặc migration thất bại.

## 16. Checklist giới hạn dung lượng và quota

Trước khi mở rộng capacity:

- [ ] Đơn vị GB/GiB được ghi rõ.
- [ ] Min/max và integer constraint được khai báo.
- [ ] Tổng dung lượng được tính theo số lượng resource.
- [ ] IOPS/throughput được xem xét riêng.
- [ ] Quota được kiểm tra theo account, region và zone.
- [ ] Headroom đủ cho replacement hoặc recovery.
- [ ] Storage shrink có được hỗ trợ không đã xác minh.
- [ ] Snapshot, backup và replica có giới hạn retention.
- [ ] Cost estimate phản ánh dung lượng và thời gian overlap.
- [ ] Policy/approval được áp dụng khi vượt ngưỡng.

## 17. Ghi nhớ

Terraform address xác định resource trong cấu hình/state; remote name và provider ID xác định đối tượng trên dịch vụ. Khi cần hai phiên bản cùng tồn tại, tên remote phải đáp ứng phạm vi uniqueness của provider. Suffix ổn định theo release/generation giúp tránh collision và hạn chế replacement không chủ đích.

`create_before_destroy` điều khiển thứ tự replacement trong dependency graph, nhưng không tự tạo zero downtime, health check, data migration hoặc traffic cutover. Cần xác minh resource có thể cùng tồn tại và quota đủ cho old + new trong giai đoạn overlap.

Giới hạn dung lượng bằng input validation, policy và quota; phân biệt đơn vị, size, IOPS và throughput. Với storage không hỗ trợ shrink hoặc resource giữ dữ liệu, cần backup và migration riêng. Review plan để xác định replacement, tên mới, capacity peak và thứ tự dependency trước khi apply; chỉ xóa resource cũ sau khi phiên bản mới đã được kiểm chứng.
