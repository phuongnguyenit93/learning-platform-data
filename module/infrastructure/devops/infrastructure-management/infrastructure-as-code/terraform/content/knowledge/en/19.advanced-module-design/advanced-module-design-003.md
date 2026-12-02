# Tránh module quá nhiều cờ điều kiện và giao diện khó hiểu

Một Terraform module tốt giúp người gọi diễn đạt rõ thành phần hạ tầng cần triển khai và các thuộc tính cần cấu hình. Khi module tích lũy quá nhiều cờ boolean, nhiều chế độ hoạt động và các điều kiện phụ thuộc lẫn nhau, giao diện trở nên khó hiểu. Người dùng phải biết tổ hợp nào hợp lệ, thay đổi một cờ có thể tạo hoặc xóa những resource nào và output nào còn tồn tại trong từng trường hợp.

Vấn đề này thường xuất hiện khi một module ban đầu được tạo cho một trường hợp đơn giản rồi tiếp tục nhận thêm trách nhiệm: tạo database, cache, load balancer, monitoring, backup, endpoint công khai và nhiều biến thể môi trường. Thay vì mở rộng module vô hạn, cần xem lại ranh giới thành phần, cách biểu diễn cấu hình và hợp đồng giữa module gọi với module được gọi.

Bài này thuộc chủ đề thiết kế module Terraform nâng cao trong module quản lý hạ tầng bằng Terraform và HCL. Nội dung tập trung vào cách nhận diện giao diện quá nhiều cờ, tách thành phần có vòng đời riêng, gom cấu hình liên quan thành object có kiểu, giữ output ổn định và tiến hành refactor mà không gây thay đổi hạ tầng ngoài dự kiến.

## 1. Dấu hiệu module có quá nhiều cờ điều kiện

Một module có nhiều input variable không nhất thiết là module kém thiết kế. Vấn đề nằm ở việc các input có tạo thành một giao diện nhất quán hay không. Một module thường bắt đầu khó sử dụng khi:

- Có nhiều boolean chỉ để bật/tắt các nhóm resource khác nhau.
- Một cờ chỉ có ý nghĩa khi một hoặc nhiều cờ khác cũng được bật.
- Nhiều cờ tạo ra tổ hợp không hợp lệ hoặc mâu thuẫn.
- Tên biến không cho biết resource nào sẽ được tạo, thay đổi hoặc xóa.
- Người gọi phải hiểu cấu trúc nội bộ của module để truyền đúng giá trị.
- Output có thể là null, list rỗng hoặc object khác cấu trúc tùy tổ hợp cờ.
- Mỗi tính năng mới buộc phải thêm điều kiện vào nhiều resource, local và output.
- Module khó viết ví dụ, tài liệu và kiểm thử vì có quá nhiều nhánh hành vi.

Ví dụ giao diện khó mở rộng:

```hcl
module "application_platform" {
  source = "./modules/application-platform"

  name                    = "catalog"
  enable_database         = true
  enable_cache            = false
  enable_load_balancer    = true
  enable_public_endpoint  = false
  enable_private_endpoint = true
  enable_backup           = true
  enable_multi_az         = true
  enable_read_replica     = false
  enable_monitoring       = true
  enable_alerts           = false
  enable_encryption       = true
  enable_audit_logs       = true
}
```

Chỉ nhìn lời gọi module, người dùng khó biết `enable_backup` có hợp lệ khi `enable_database` là false hay không, `enable_public_endpoint` có xung đột với `enable_private_endpoint` không, hoặc `enable_read_replica` có yêu cầu database engine cụ thể nào. Càng thêm tính năng, người dùng càng phải nhớ nhiều quy tắc ngầm.

Một cách đánh giá hữu ích là hỏi: nếu người dùng cần một database nhưng không cần cache, họ có phải đọc tài liệu của toàn bộ platform module để tìm đúng tổ hợp boolean không? Nếu có, giao diện có thể đang gom nhiều thành phần độc lập vào cùng một module.

## 2. Phân biệt tùy chọn của một thành phần với việc bật cả thành phần

Không phải mọi boolean đều xấu. Một boolean phù hợp khi nó biểu đạt một lựa chọn đơn giản bên trong một thành phần có cùng vòng đời và trách nhiệm.

Ví dụ, `multi_az` có thể là một thuộc tính hợp lệ của cấu hình database. Nó điều khiển cách triển khai database, không làm xuất hiện một nhóm thành phần hoàn toàn khác.

Ngược lại, `enable_database` trong một module ứng dụng lớn có thể bật/tắt cả database, subnet group, parameter group, secret và output liên quan. Nếu cache, monitoring và load balancer cũng có cờ riêng, module đang điều khiển nhiều thành phần độc lập.

Hãy phân biệt:

| Loại lựa chọn | Ví dụ | Cách biểu diễn phù hợp |
| --- | --- | --- |
| Thuộc tính của một thành phần | Database có Multi-AZ hay không | Boolean hoặc enum trong cấu hình database |
| Cấu hình chi tiết của thành phần | Engine, instance class, backup retention | Object có kiểu rõ ràng |
| Sự hiện diện của thành phần độc lập | Có triển khai cache hay không | Module riêng, được gọi khi có cấu hình |
| Biến thể kiến trúc | Web service hay batch worker | Module chuyên biệt hoặc composition rõ ràng |
| Môi trường triển khai | Development, staging, production | Input môi trường, tfvars hoặc root module riêng |

Khi một tính năng có tài nguyên, quyền truy cập, chi phí và vòng đời riêng, hãy cân nhắc tách nó thành module riêng thay vì thêm một cờ vào module tổng hợp.

## 3. Tách module theo trách nhiệm và vòng đời

Ranh giới module nên phản ánh một thành phần hạ tầng có trách nhiệm tương đối rõ, có thể được cấu hình, review và thay đổi mà không cần hiểu toàn bộ thành phần khác.

Ví dụ, một ứng dụng có thể được ghép từ các module:

```text
modules/
  network/
  application-service/
  database/
  cache/
  load-balancer/
  monitoring/
  backup/
environments/
  staging/
  production/
```

Root module của môi trường chịu trách nhiệm kết hợp các thành phần:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
  cidr_block  = var.network_cidr
}

module "application" {
  source = "../../modules/application-service"

  name               = var.name
  environment        = var.environment
  subnet_ids         = module.network.application_subnet_ids
  security_group_ids = [module.network.application_security_group_id]
}

module "database" {
  source = "../../modules/database"

  name       = var.name
  subnet_ids = module.network.database_subnet_ids
  vpc_id     = module.network.vpc_id
}
```

Trong cách tổ chức này, root module thể hiện kiến trúc và quan hệ giữa các thành phần. Module database không cần biết cache có được triển khai hay không; module application không cần có boolean để điều khiển backup của database.

Tách module không có nghĩa mỗi resource phải nằm trong một module riêng. Một module chỉ có một resource đơn giản thường làm tăng số lượng thư mục, input và output mà không tạo ra ranh giới hữu ích. Hãy nhóm các resource cùng phục vụ một trách nhiệm và thường thay đổi cùng nhau.

## 4. Dùng cấu hình tùy chọn để biểu đạt sự hiện diện của thành phần

Thay vì một boolean bật/tắt cộng với nhiều biến cấu hình riêng, có thể dùng một object tùy chọn. Object có giá trị null nghĩa là thành phần không được yêu cầu; object có giá trị nghĩa là thành phần cần được cấu hình và triển khai.

Ví dụ input cho database:

```hcl
variable "database" {
  description = "Cấu hình database; null nếu môi trường không cần database"
  type = object({
    engine_version        = string
    instance_class        = string
    multi_az              = optional(bool, false)
    backup_retention_days = optional(number, 7)
    deletion_protection   = optional(bool, true)
  })
  default = null

  validation {
    condition = var.database == null ? true : var.database.backup_retention_days >= 0
    error_message = "backup_retention_days phải lớn hơn hoặc bằng 0."
  }
}
```

Với giao diện này:

- `database = null` biểu thị môi trường không yêu cầu thành phần database.
- Khi object được cung cấp, các thuộc tính bắt buộc như engine version và instance class phải có.
- Các thuộc tính tùy chọn có giá trị mặc định được nêu rõ trong kiểu object.
- Không cần thêm `enable_database` vì sự hiện diện của object đã biểu đạt ý định tạo thành phần.

Để dùng `optional(...)` trong object type constraint, cần phiên bản Terraform hỗ trợ thuộc tính tùy chọn trong object type, chẳng hạn Terraform 1.3 trở lên. Module nên khai báo `required_version` tương ứng và ghi rõ phiên bản hỗ trợ.

```hcl
terraform {
  required_version = ">= 1.3.0"
}
```

Object tùy chọn phù hợp khi các thuộc tính cùng mô tả một thành phần. Không nên tạo một object khổng lồ chứa mọi cấu hình của toàn bộ platform; điều đó chỉ chuyển sự phức tạp từ nhiều boolean sang một cấu trúc lồng nhau khó đọc.

## 5. Gọi module tùy chọn bằng for_each

Root module có thể dùng `for_each` với map rỗng hoặc map có một phần tử để tạo module tùy chọn. Cách này giữ địa chỉ module có key rõ ràng và không cần truy cập instance theo chỉ số.

Ví dụ:

```hcl
module "database" {
  source = "../../modules/database"

  for_each = var.database == null ? {} : {
    primary = var.database
  }

  name                  = var.name
  engine_version        = each.value.engine_version
  instance_class        = each.value.instance_class
  multi_az              = each.value.multi_az
  backup_retention_days = each.value.backup_retention_days
  deletion_protection   = each.value.deletion_protection
}

output "database_endpoint" {
  description = "Endpoint database; null nếu không triển khai database"
  value       = try(module.database["primary"].endpoint, null)
}
```

Khi `var.database` là null, map `for_each` rỗng và không có module instance. Khi có cấu hình, module được tạo với key `primary`. Output dùng `try` để trả null khi key không tồn tại.

Nếu cần nhiều database có danh tính riêng, input có thể là map theo tên thay vì một object tùy chọn đơn. Khi đó output nên là map cùng key để người gọi biết endpoint nào thuộc database nào.

Không nên dùng `for_each` chỉ để né một boolean nếu thành phần thực tế luôn tồn tại. Chọn cách biểu diễn theo ý nghĩa nghiệp vụ và vòng đời của thành phần.

## 6. Gom các thuộc tính liên quan thành object có kiểu

Một số module cần nhiều input vì thành phần thực sự có nhiều thuộc tính. Có thể nhóm chúng thành object khi các thuộc tính thường được hiểu và thay đổi cùng nhau.

Ví dụ cấu hình logging:

```hcl
variable "logging" {
  description = "Cấu hình log cho dịch vụ"
  type = object({
    retention_days = optional(number, 30)
    format         = optional(string, "json")
    include_trace  = optional(bool, false)
  })
  default = {}

  validation {
    condition     = var.logging.retention_days >= 1
    error_message = "retention_days phải ít nhất là 1 ngày."
  }

  validation {
    condition     = contains(["json", "text"], var.logging.format)
    error_message = "format chỉ nhận json hoặc text."
  }
}
```

Lời gọi module trở nên gọn hơn:

```hcl
module "application" {
  source = "../../modules/application-service"

  name        = var.name
  environment = var.environment
  logging     = var.logging
}
```

Nhóm object nên có ý nghĩa riêng như `logging`, `network`, `scaling` hoặc `database`. Tránh tên chung chung như `options`, `settings` hoặc `advanced` nếu người gọi không biết những thuộc tính nào nằm bên trong.

Đừng gom hai thuộc tính không liên quan chỉ để giảm số input variable. Object tốt giúp người gọi hiểu một khái niệm; object xấu chỉ che giấu một danh sách biến dài.

## 7. Dùng optional attribute và default có chủ đích

Thuộc tính tùy chọn giúp module đưa ra mặc định hợp lý cho các chi tiết ít khi cần tùy chỉnh. Ví dụ:

```hcl
variable "scaling" {
  description = "Cấu hình mở rộng của dịch vụ"
  type = object({
    min_capacity = optional(number, 2)
    max_capacity = optional(number, 6)
    cpu_target   = optional(number, 60)
  })
  default = {}

  validation {
    condition = (
      var.scaling.min_capacity >= 0 &&
      var.scaling.max_capacity >= var.scaling.min_capacity
    )
    error_message = "max_capacity phải lớn hơn hoặc bằng min_capacity."
  }

  validation {
    condition = (
      var.scaling.cpu_target > 0 &&
      var.scaling.cpu_target <= 100
    )
    error_message = "cpu_target phải nằm trong khoảng lớn hơn 0 đến 100."
  }
}
```

Người gọi có thể chỉ truyền giá trị cần thay đổi:

```hcl
module "application" {
  source = "../../modules/application-service"

  scaling = {
    max_capacity = 10
    cpu_target   = 65
  }
}
```

Các thuộc tính không được truyền sẽ nhận default đã khai báo trong object type. Điều này làm giao diện dễ dùng hơn nhưng mặc định phải được chọn có chủ đích, có tài liệu và phù hợp với chi phí/rủi ro vận hành.

Tránh dùng default quá rộng khiến module tự tạo tài nguyên tốn chi phí hoặc mở quyền truy cập mà người gọi không nhận ra. Những lựa chọn có ảnh hưởng lớn tới bảo mật, dữ liệu hoặc chi phí nên được biểu đạt rõ trong input hoặc có mặc định an toàn được giải thích.

## 8. Tránh các cờ boolean phụ thuộc lẫn nhau

Một giao diện khó hiểu thường có các cờ chỉ hợp lệ trong một số tổ hợp:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_read_replica" {
  type    = bool
  default = false
}

variable "enable_backup" {
  type    = bool
  default = false
}
```

Nếu read replica và backup chỉ có ý nghĩa khi database tồn tại, cần kiểm tra quan hệ này. Nhưng tốt hơn là đưa replica và backup vào cấu hình database:

```hcl
variable "database" {
  type = object({
    engine_version = string
    instance_class = string
    backup = optional(object({
      retention_days = number
    }))
    read_replica = optional(object({
      instance_class = string
    }))
  })
  default = null
}
```

Khi database không tồn tại, các cấu hình backup và replica cũng không có nơi để gắn vào. Khi database tồn tại, các cấu hình con biểu đạt rõ quan hệ phụ thuộc của chúng.

Nếu có các lựa chọn loại trừ nhau, hãy dùng kiểu dữ liệu hoặc cấu trúc biểu đạt đúng ý nghĩa. Ví dụ một endpoint có thể có một trong các chế độ `internal` hoặc `public`; đừng tạo hai boolean `enable_internal` và `enable_public` rồi cho phép cả hai cùng true mà không có quy tắc.

Với trường hợp thực sự có nhiều chế độ, một string enum hoặc object theo biến thể có thể rõ hơn, nhưng cần validation và tài liệu giải thích từng lựa chọn.

## 9. Khi nào nên dùng enum hoặc module chuyên biệt?

Một biến `mode` có thể phù hợp khi các chế độ là những biến thể của cùng một thành phần và chia sẻ phần lớn hợp đồng. Ví dụ một dịch vụ có thể chạy theo chế độ `web` hoặc `worker` với các thuộc tính chung như tên, image và environment.

Tuy nhiên, nếu mỗi mode tạo ra một kiến trúc khác nhau, nhiều điều kiện sẽ dồn vào một module:

```hcl
variable "deployment_mode" {
  type    = string
  default = "web"

  validation {
    condition     = contains(["web", "worker", "scheduled"], var.deployment_mode)
    error_message = "deployment_mode phải là web, worker hoặc scheduled."
  }
}
```

Đây là cách có thể chấp nhận nếu các mode thực sự là biến thể của cùng một thành phần và khác biệt được giới hạn. Nếu `web`, `worker` và `scheduled` có resource, quyền, scaling và lifecycle khác nhau đáng kể, nên tách thành các module chuyên biệt và để root module chọn module cần dùng.

Ví dụ:

```hcl
module "web_service" {
  source = "../../modules/web-service"
  count  = var.deployment_mode == "web" ? 1 : 0

  name  = var.name
  image = var.image
}

module "batch_worker" {
  source = "../../modules/batch-worker"
  count  = var.deployment_mode == "worker" ? 1 : 0

  name  = var.name
  image = var.image
}

module "scheduled_job" {
  source = "../../modules/scheduled-job"
  count  = var.deployment_mode == "scheduled" ? 1 : 0

  name  = var.name
  image = var.image
}
```

Ví dụ trên dùng cùng biến `deployment_mode` đã khai báo ở phần trước để lựa chọn một module. Các module chuyên biệt cần có input tương ứng với trách nhiệm của chúng. Nếu nhiều nhánh có cùng output, có thể chuẩn hóa output ở root module để người dùng downstream không phải biết chi tiết module nào được gọi.

Không nên tạo một module mới cho mỗi giá trị enum nếu khác biệt chỉ là một thuộc tính đơn giản. Ranh giới module phải giúp giảm độ phức tạp tổng thể.

## 10. Giữ module tập trung và để root module làm composition

Một reusable child module nên quản lý một thành phần hoặc một nhóm tài nguyên có trách nhiệm rõ ràng. Root module hoặc một composition module có thể kết nối các thành phần:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
}

module "application" {
  source = "../../modules/application-service"

  name              = var.name
  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.network.application_security_group_id
}

module "monitoring" {
  source = "../../modules/monitoring"

  target_arn = module.application.service_arn
}
```

Các tham chiếu output tạo phụ thuộc ngầm giữa module. Terraform có thể suy ra thứ tự cần thiết mà không cần thêm `depends_on` nếu dữ liệu đã thể hiện quan hệ.

Composition module có thể hữu ích khi một tổ chức thường xuyên triển khai cùng một kiến trúc. Tuy nhiên, nó nên là lớp kết hợp rõ ràng, có input/output phù hợp và không biến thành một module khổng lồ chứa mọi tùy chọn có thể tưởng tượng.

## 11. Thiết kế input variable dễ hiểu

Một input variable tốt có tên cụ thể, mô tả mục đích, kiểu dữ liệu và validation phù hợp. Hãy thiết kế theo các nguyên tắc:

- Dùng tên phản ánh khái niệm nghiệp vụ, chẳng hạn `database`, `network` hoặc `logging`.
- Đặt description cho biến và thuộc tính quan trọng.
- Dùng type constraint để loại bỏ đầu vào không đúng cấu trúc.
- Dùng optional attribute cho chi tiết có default hợp lý.
- Dùng `null` có chủ đích để biểu đạt không cung cấp hoặc không triển khai thành phần.
- Thêm validation cho miền giá trị và quan hệ giữa các thuộc tính.
- Tránh tên boolean mơ hồ như `enabled`, `advanced`, `custom` nếu không nói rõ tính năng nào.
- Không lặp cùng một thông tin ở nhiều biến nếu có thể lấy từ một nguồn có thẩm quyền.

Ví dụ:

```hcl
variable "network" {
  description = "Thông tin mạng mà dịch vụ sử dụng"
  type = object({
    vpc_id             = string
    private_subnet_ids = set(string)
    assign_public_ip   = optional(bool, false)
  })

  validation {
    condition     = length(var.network.private_subnet_ids) > 0
    error_message = "Cần ít nhất một private subnet."
  }
}
```

Tên `network` có ý nghĩa vì các thuộc tính cùng mô tả kết nối mạng của dịch vụ. `assign_public_ip` vẫn là boolean hợp lệ vì nó là một lựa chọn cụ thể của cấu hình network, không phải một cờ bật/tắt cả nhóm tài nguyên độc lập.

## 12. Validation cho các cấu hình liên quan

Khi một object chứa nhiều thuộc tính có quan hệ, validation giúp báo lỗi gần input thay vì để provider trả lỗi khó hiểu ở bước apply.

Ví dụ kiểm tra scaling:

```hcl
variable "scaling" {
  type = object({
    min_capacity = number
    max_capacity = number
    desired      = number
  })

  validation {
    condition = (
      var.scaling.min_capacity <= var.scaling.desired &&
      var.scaling.desired <= var.scaling.max_capacity
    )
    error_message = "desired phải nằm giữa min_capacity và max_capacity."
  }
}
```

Với điều kiện phụ thuộc vào resource hoặc giá trị chỉ có trong quá trình plan, có thể dùng precondition hoặc postcondition ở lifecycle phù hợp. Validation thường phù hợp cho tính hợp lệ của input; precondition phù hợp cho điều kiện phải đúng trước thao tác resource; postcondition kiểm tra kết quả sau khi provider đọc hoặc tạo đối tượng.

Không dùng validation để tái tạo một hệ thống luật phức tạp mà người gọi không thể hiểu. Nếu cần nhiều quy tắc phụ thuộc lẫn nhau, đó có thể là dấu hiệu module đang nhận quá nhiều trách nhiệm hoặc object đầu vào cần được chia lại.

## 13. Output là một phần của giao diện module

Giao diện module không chỉ có input. Output cũng cần ổn định, dễ hiểu và không buộc người gọi biết cấu trúc nội bộ.

Một output tốt nên:

- Công bố các giá trị mà module gọi thực sự cần.
- Có tên rõ ràng, mô tả ý nghĩa và kiểu kết quả dễ dự đoán.
- Giữ cấu trúc nhất quán khi số instance thay đổi.
- Không công bố toàn bộ object resource nếu người gọi chỉ cần một vài thuộc tính.
- Không vô tình công bố secret hoặc dữ liệu nhạy cảm.

Ví dụ module network chỉ công bố những giá trị cần cho module khác:

```hcl
output "vpc_id" {
  description = "ID VPC được module network quản lý"
  value       = aws_vpc.main.id
}

output "application_subnet_ids" {
  description = "ID các subnet dành cho application"
  value       = [for subnet in aws_subnet.application : subnet.id]
}

output "application_security_group_id" {
  description = "Security group ID dành cho application"
  value       = aws_security_group.application.id
}
```

Không nên tạo output `all_resources` chứa toàn bộ thuộc tính của mọi resource. Output như vậy làm lộ chi tiết triển khai và khiến module khó thay đổi nội bộ mà không ảnh hưởng người gọi.

Nếu thành phần là tùy chọn, hãy chọn hợp đồng rõ ràng: output đơn có thể là `null`, list có thể rỗng hoặc map có thể không có key. Ghi rõ hành vi đó trong description và tài liệu module.

## 14. Tránh output có kiểu và ý nghĩa thay đổi theo cờ

Một giao diện khó sử dụng có thể trả cùng một output theo các kiểu khác nhau:

- Khi cờ A bật, output là string.
- Khi cờ B bật, output là list.
- Khi cả hai tắt, output là null.

Người gọi phải thêm điều kiện để đoán kiểu kết quả. Hãy chuẩn hóa output thành một kiểu ổn định, ví dụ luôn là map theo tên thành phần hoặc luôn là list các endpoint.

Ví dụ map kết quả:

```hcl
output "service_endpoints" {
  description = "Endpoint theo tên thành phần; map rỗng nếu không có endpoint"
  value = merge(
    {
      application = module.application.endpoint
    },
    {
      for name, cache in module.cache :
      name => cache.endpoint
    }
  )
}
```

Đây là ví dụ composition khi `module.cache` được gọi bằng `for_each`. Trong module thực tế, các key phải có ý nghĩa ổn định và không được thay đổi tùy tiện vì consumer có thể dựa vào chúng.

Đừng chuẩn hóa bằng cách đưa mọi thứ vào một map không có cấu trúc hoặc đặt tên key khó đoán. Output cần giữ hợp đồng rõ ràng, có tài liệu và tương thích với người gọi.

## 15. Provider configuration và ranh giới module

Module con tái sử dụng nên khai báo provider requirement và nhận provider configuration từ root module. Không nên nhúng thông tin xác thực hoặc cấu hình provider riêng vào child module dùng chung.

Ví dụ root module cấu hình provider:

```hcl
provider "aws" {
  region = var.aws_region
}

provider "aws" {
  alias  = "security"
  region = var.security_region
}

module "network" {
  source = "../../modules/network"

  providers = {
    aws = aws
  }
}

module "security_controls" {
  source = "../../modules/security-controls"

  providers = {
    aws = aws.security
  }
}
```

Child module khai báo `required_providers` với source address và version constraint phù hợp. Nếu module cần provider alias, khai báo `configuration_aliases` trong `required_providers` và để root module truyền alias qua `providers` map.

Child module tái sử dụng không nên chứa block `provider` có cấu hình riêng như một cách tự chọn credential hoặc region. Legacy child module tự định nghĩa provider configuration có thể không tương thích với `count`, `for_each` hoặc `depends_on` trên module call và làm việc composition khó kiểm soát.

## 16. Giữ giao diện module tương thích qua các phiên bản

Module là một hợp đồng giữa người cung cấp và người sử dụng. Khi thay đổi input hoặc output, cần đánh giá ảnh hưởng tới các root module đang gọi nó.

Các thay đổi có thể phá vỡ tương thích:

- Đổi tên input variable hoặc output.
- Đổi type của input hoặc output.
- Đổi ý nghĩa mặc định.
- Chuyển output từ string sang object hoặc ngược lại.
- Thay đổi key của map output.
- Thay đổi hành vi null/empty.
- Thêm validation làm các cấu hình trước đây không hợp lệ.
- Thay đổi resource address khiến Terraform hiểu nhầm là resource mới.

Các nguyên tắc quản lý phiên bản:

1. Ưu tiên bổ sung input tùy chọn có default an toàn khi cần thêm khả năng mới.
2. Giữ tên, type và semantics của input/output hiện có nếu không có lý do phá vỡ tương thích.
3. Đánh dấu input cũ là deprecated trong description và tài liệu trước khi loại bỏ.
4. Nếu có breaking change, phát hành phiên bản major mới theo chính sách versioning của module.
5. Cung cấp hướng dẫn nâng cấp và ví dụ chuyển đổi.
6. Dùng `moved` block khi refactor địa chỉ resource/module mà cần giữ binding state.

Không nên thêm một boolean mới chỉ để giữ tương thích với một thiết kế cũ nếu nó làm giao diện ngày càng khó hiểu. Có thể lên kế hoạch deprecate và loại bỏ cờ cũ trong phiên bản major tiếp theo.

## 17. Refactor module mà không tạo thay đổi hạ tầng ngoài dự kiến

Khi tách một module lớn thành nhiều module nhỏ, địa chỉ resource có thể thay đổi. Ví dụ địa chỉ cũ:

```text
module.application_platform.aws_db_instance.main
```

Sau khi tách database thành module riêng, địa chỉ mới có thể là:

```text
module.database.aws_db_instance.main
```

Nếu chỉ di chuyển block HCL, Terraform có thể xem địa chỉ cũ đã bị bỏ và địa chỉ mới cần tạo. Cần khai báo chuyển địa chỉ bằng `moved` block phù hợp hoặc thực hiện quy trình state migration có backup, review và kế hoạch rollback.

Ví dụ moved block ở root module:

```hcl
moved {
  from = module.application_platform.aws_db_instance.main
  to   = module.database.aws_db_instance.main
}
```

Địa chỉ `from` và `to` phải phản ánh chính xác địa chỉ cũ và mới trong state. Trước khi apply, chạy plan để xác nhận Terraform nhận diện thao tác là move thay vì destroy/create. Với thay đổi state phức tạp hoặc nhiều workspace, cần có kế hoạch migration riêng và kiểm tra từng state.

Không xóa module cũ hoặc bỏ moved block ngay khi chưa xác nhận mọi môi trường đã chuyển đổi. Module được dùng chung có thể có nhiều state và mỗi state cần được nâng cấp theo nhịp riêng.

## 18. Khi nào dynamic block làm giao diện khó hiểu hơn?

`dynamic` block giúp sinh các nested block theo collection. Nó hữu ích khi số lượng block thực sự thay đổi, nhưng không nên dùng để biến mọi cấu hình thành một ngôn ngữ tổng quát khó hiểu.

Ví dụ có thể hợp lý khi module nhận nhiều rule ingress:

```hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = set(string)
    description = optional(string)
  }))
  default = {}
}

resource "aws_security_group" "application" {
  name   = var.name
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      description = ingress.value.description
      from_port   = ingress.value.from_port
      to_port     = ingress.value.to_port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
```

Đây là giao diện phù hợp nếu người gọi thật sự cần cung cấp một tập rule. Tuy nhiên, nếu module có nhiều nested object lồng nhau, nhiều trường tùy chọn và nhiều quy tắc điều kiện để sinh các block không liên quan, hãy cân nhắc tách trách nhiệm hoặc dùng resource riêng theo pattern provider hỗ trợ.

Một giao diện tốt không phải giao diện có ít dòng HCL nhất. Nó là giao diện mà người gọi có thể hiểu và dự đoán kết quả mà không phải đọc toàn bộ implementation.

## 19. Tài liệu và ví dụ là một phần của giao diện

Module dễ sử dụng cần có tài liệu trả lời được:

- Module quản lý thành phần nào và không quản lý điều gì?
- Input bắt buộc là gì, input nào tùy chọn?
- `null`, default và collection rỗng có ý nghĩa gì?
- Những tổ hợp cấu hình nào hợp lệ?
- Output nào có thể null hoặc rỗng?
- Provider nào cần được truyền vào?
- Phiên bản Terraform/provider tối thiểu là gì?
- Thay đổi input/output có thể tác động state như thế nào?

Nên cung cấp ví dụ nhỏ cho các trường hợp phổ biến thay vì một ví dụ duy nhất bật mọi tính năng:

```text
examples/
  minimal/
  with-database/
  with-cache/
  production/
```

Ví dụ tối thiểu cho thấy module có thể dùng với ít input nhất. Ví dụ có database hoặc cache minh họa cách composition. Ví dụ production nên giải thích những lựa chọn có ảnh hưởng đến bảo mật, tính sẵn sàng và chi phí.

Ví dụ phải phản ánh đúng interface hiện tại. Khi thay đổi input, cập nhật ví dụ và tài liệu cùng lúc để người dùng không học theo một hợp đồng đã lỗi thời.

## 20. Kiểm tra chất lượng giao diện module

Review module nên tập trung vào cách người dùng gọi module, không chỉ số lượng resource bên trong.

Một checklist review:

- [ ] Mỗi module có một trách nhiệm và vòng đời dễ giải thích.
- [ ] Các thành phần độc lập có thể được composition ở root module.
- [ ] Không có boolean trùng lặp với sự hiện diện của object cấu hình.
- [ ] Boolean còn lại mô tả một lựa chọn cụ thể, không bật/tắt cả subsystem.
- [ ] Object input có tên, type, description và default rõ ràng.
- [ ] Validation phát hiện các giá trị hoặc tổ hợp không hợp lệ.
- [ ] Output có type và semantics ổn định.
- [ ] Module con nhận provider từ caller và không chứa credential.
- [ ] Có ví dụ tối thiểu và ví dụ cho các thành phần tùy chọn.
- [ ] Có hướng dẫn versioning, deprecation và migration.
- [ ] Refactor địa chỉ resource có kế hoạch bảo vệ state.

Các bước kiểm tra kỹ thuật thường dùng:

```bash
terraform fmt -check
terraform validate
terraform plan
```

Với module có nhiều nhánh tùy chọn, cần kiểm tra ít nhất trường hợp không có thành phần tùy chọn, trường hợp chỉ bật một thành phần, và các tổ hợp được hỗ trợ. Có thể dùng `terraform test` hoặc các kiểm thử module trong CI để xác minh input validation, output và hành vi plan. Bài này không chạy các lệnh kiểm tra; đây là quy trình tham khảo để nhóm áp dụng trong repository thực tế.

Không cần kiểm thử mọi tổ hợp boolean nếu thiết kế đã loại bỏ các tổ hợp vô nghĩa. Mục tiêu là kiểm tra các cấu hình được hỗ trợ và những biên quan trọng của interface.

## 21. Quy trình refactor một module quá nhiều cờ

Khi gặp module có giao diện phức tạp, có thể tiến hành theo các bước:

1. Liệt kê input, output và resource mà mỗi input điều khiển.
2. Đánh dấu các cờ phụ thuộc lẫn nhau hoặc tạo tổ hợp không hợp lệ.
3. Nhóm input theo thành phần và trách nhiệm: network, database, cache, logging, scaling.
4. Xác định thành phần có vòng đời độc lập để tách module.
5. Chuyển cấu hình chi tiết thành object có type constraint và optional attribute phù hợp.
6. Dùng `null` hoặc collection rỗng để biểu đạt sự vắng mặt của thành phần theo một hợp đồng nhất quán.
7. Giữ output ổn định và có mô tả rõ.
8. Thêm validation cho các điều kiện nghiệp vụ còn lại.
9. Thiết kế migration state bằng `moved` block hoặc quy trình state migration khi địa chỉ thay đổi.
10. Cập nhật ví dụ, tài liệu, version constraint và hướng dẫn nâng cấp.
11. Chạy kiểm tra cho các cấu hình được hỗ trợ và review plan ở từng môi trường trước khi apply.

Refactor nên được chia thành các thay đổi nhỏ có thể review. Nếu vừa thay đổi giao diện, vừa chuyển địa chỉ resource, vừa đổi provider hoặc backend trong một lần, sẽ khó xác định nguyên nhân khi plan có hành động ngoài dự kiến.

## 22. Ví dụ trước và sau khi thiết kế lại

Giả sử module cũ quản lý ứng dụng, database và cache với nhiều cờ:

```hcl
module "platform" {
  source = "./modules/platform"

  name                = var.name
  enable_database     = true
  enable_cache        = false
  enable_backup       = true
  enable_read_replica = false
  enable_multi_az     = true
  enable_monitoring   = true
  enable_alerting     = false
}
```

Sau khi phân tích, nhóm nhận thấy database, cache và monitoring có vòng đời riêng. Giao diện mới có thể tách chúng:

```hcl
module "application" {
  source = "./modules/application-service"

  name        = var.name
  environment = var.environment
}

module "database" {
  source = "./modules/database"

  for_each = var.database == null ? {} : {
    primary = var.database
  }

  name                  = var.name
  engine_version        = each.value.engine_version
  instance_class        = each.value.instance_class
  multi_az              = each.value.multi_az
  backup_retention_days = each.value.backup_retention_days
}

module "cache" {
  source = "./modules/cache"

  for_each = var.cache == null ? {} : {
    primary = var.cache
  }

  name           = var.name
  node_type      = each.value.node_type
  engine_version = each.value.engine_version
}

module "monitoring" {
  source = "./modules/monitoring"

  target_arn = module.application.service_arn
}
```

Ví dụ giả định `var.database` và `var.cache` là object tùy chọn có type constraint được khai báo ở root module. Backup là một phần cấu hình database; monitoring được composition riêng. Người gọi có thể đọc lời gọi module và thấy ngay những thành phần nào được triển khai.

Thiết kế mới không nhất thiết giảm tổng số dòng HCL. Giá trị của nó nằm ở chỗ mỗi module có trách nhiệm rõ, các thành phần có thể thay đổi độc lập và giao diện của từng thành phần chỉ chứa các lựa chọn liên quan.

## 23. Những nhầm lẫn thường gặp

**"Module càng ít input variable càng tốt."** Không đúng. Module vẫn cần đủ input để diễn đạt cấu hình hợp lệ. Mục tiêu là input có ý nghĩa và nhóm theo trách nhiệm, không phải giảm số lượng bằng mọi giá.

**"Mọi boolean đều là dấu hiệu thiết kế xấu."** Không đúng. Boolean phù hợp với một lựa chọn cụ thể, đơn giản của cùng một thành phần, như `multi_az` hoặc `assign_public_ip`.

**"Chỉ cần gom tất cả biến vào một object là giao diện đã tốt."** Không đúng. Object khổng lồ hoặc lồng sâu có thể khó hiểu hơn nhiều input độc lập. Chỉ nhóm các thuộc tính cùng một khái niệm.

**"Dùng null thay cho mọi boolean sẽ giải quyết mọi vấn đề."** Không đúng. `null` phù hợp để biểu đạt thành phần tùy chọn; nó không thay thế các lựa chọn boolean có ý nghĩa bên trong thành phần.

**"Một module lớn có thể quản lý mọi thành phần để dễ triển khai."** Điều đó thường làm các vòng đời độc lập bị ghép chặt. Hãy dùng root module hoặc composition module để kết hợp các thành phần có trách nhiệm riêng.

**"Tách module chỉ là di chuyển block HCL."** Không đúng. Địa chỉ resource có thể thay đổi và tác động đến state. Cần dùng `moved` block hoặc quy trình migration có kiểm soát.

**"Output có thể thay đổi kiểu tùy theo tính năng được bật."** Điều này làm consumer khó sử dụng. Hãy giữ kiểu và ý nghĩa output ổn định, dùng null hoặc collection rỗng có chủ đích.

**"Dynamic block làm module linh hoạt hơn trong mọi trường hợp."** Không đúng. Dynamic block hữu ích cho collection nested block thực sự biến thiên, nhưng có thể che giấu một giao diện quá tổng quát.

## 24. Tự kiểm tra mức độ hiểu bài

1. Những dấu hiệu nào cho thấy module đang có quá nhiều cờ điều kiện?
2. Phân biệt boolean mô tả thuộc tính của một thành phần với boolean bật/tắt một subsystem.
3. Khi nào nên tách database, cache hoặc monitoring thành module riêng?
4. Cách dùng object tùy chọn để biểu đạt thành phần có thể không được triển khai là gì?
5. Vì sao `optional(...)` trong object type giúp đơn giản hóa input?
6. Khi nào nên dùng enum, và khi nào nên tách thành module chuyên biệt?
7. Vì sao output cần giữ type và semantics ổn định?
8. `moved` block giúp gì khi refactor module và thay đổi địa chỉ resource?
9. Những trách nhiệm nào nên nằm ở root module composition thay vì reusable child module?
10. Cần kiểm tra những trường hợp nào trước khi phát hành phiên bản module mới?

Khi trả lời được các câu hỏi này, người học có thể đánh giá độ phức tạp của module interface, tách thành phần theo trách nhiệm, thiết kế input/output có kiểu rõ ràng và refactor module mà vẫn giữ quyền kiểm soát đối với Terraform state và kế hoạch thay đổi hạ tầng.
