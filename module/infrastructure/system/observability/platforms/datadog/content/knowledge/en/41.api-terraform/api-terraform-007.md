# Quản lý tài nguyên bằng Datadog Terraform provider

Datadog Terraform provider cho phép mô tả các tài nguyên quan sát bằng cấu hình có thể lưu trong Git, xem diff và áp dụng lặp lại. Một monitor hoặc dashboard vì thế có thể được duy trì cùng owner, query, tags và lịch sử thay đổi rõ ràng.

Để sử dụng đúng, cần hiểu cả cấu hình mong muốn lẫn cách Terraform theo dõi tài nguyên thật bằng state. Chép một resource block rồi chạy apply chưa đủ để quản lý vòng đời của tài nguyên đã có.

Bài này dùng hai tài nguyên học tập: một metric monitor và một dashboard cho service `checkout`, environment `learning`. Mọi lệnh tạo, sửa, import hoặc xóa trong ví dụ chỉ thực hiện ở đích đã được cấp quyền và khi công việc tương ứng được cho phép.

## 1. Provider quản lý cấu hình quan sát

Datadog provider làm việc với Datadog API để quản lý các tài nguyên được hỗ trợ, chẳng hạn dashboards, monitors và cấu hình logs. [Datadog Terraform Integration](https://docs.datadoghq.com/integrations/terraform/).

Phân biệt hai dòng công việc:

| Công việc | Ví dụ |
| --- | --- |
| Thu thập telemetry | Agent hoặc ứng dụng gửi metrics, logs, traces |
| Quản lý tài nguyên quan sát | Terraform tạo monitor, dashboard hoặc cấu hình liên quan |

Tạo một dashboard bằng Terraform không tự khiến application bắt đầu gửi dữ liệu. Tạo một monitor hợp lệ cũng không bảo đảm query của nó có dữ liệu thực tế.

Trong ví dụ, metric `learning.checkout.queue_depth` phải được một nguồn học tập gửi nếu muốn graph và monitor có dữ liệu. Terraform chỉ mô tả các tài nguyên sử dụng metric đó.

Lợi ích chính là quản lý thay đổi có thể xem lại, tái sử dụng và đối chiếu. Chất lượng query, ngưỡng và cách điều tra vẫn cần người vận hành quyết định.

## 2. Năm thành phần cần phân biệt

```text
Cấu hình Terraform
→ Terraform CLI và Datadog provider
→ Datadog API
→ tài nguyên thật trong organization

State:
Ánh xạ địa chỉ trong cấu hình tới tài nguyên thật.
```

| Thành phần | Vai trò |
| --- | --- |
| Configuration | Mô tả trạng thái mong muốn |
| Provider | Triển khai cách đọc và thay đổi qua API |
| Remote resource | Monitor/dashboard thật trong Datadog |
| State | Giữ ánh xạ và thông tin Terraform cần để quản lý |
| Plan | Đề xuất thay đổi cho một lần chạy |

Terraform dùng state để ánh xạ tài nguyên thực với cấu hình và quyết định các thay đổi liên quan. [Terraform State](https://developer.hashicorp.com/terraform/language/state).

Ví dụ:

```text
Terraform address:
datadog_monitor.queue_depth

Datadog ID:
ID của monitor thật được theo dõi trong state.

Datadog display name:
[learning] checkout queue depth
```

Ba giá trị này không đồng nhất. Đổi tên hiển thị không phải đổi địa chỉ Terraform. Một monitor ngoài UI trùng tên cũng không tự được nhận làm tài nguyên của resource block.

Giữ đúng ánh xạ là nền tảng để tránh tạo trùng hoặc thay đổi nhầm.

## 3. Khai báo provider khác với cấu hình kết nối

`required_providers` xác định provider cần cài, source và version constraint. Block `provider` cung cấp cấu hình dùng khi làm việc với hệ thống đích. [Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements).

Ví dụ `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= 4.31.0"
    }
  }
}
```

Ví dụ cố định provider 4.31.0 để khớp tài liệu resource dùng trong bài; không coi đây là một cam kết rằng phiên bản đó luôn mới nhất. Chọn toolchain được dự án duy trì và đối chiếu tài liệu của phiên bản sử dụng. [Provider 4.31.0](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/index.md).

Ràng buộc CLI ở trên là mức cú pháp của ví dụ, gồm phần import block ở phía sau. Nó không thay thế quyết định cập nhật CLI trong dự án.

Ví dụ `providers.tf`:

```hcl
provider "datadog" {
  api_url = var.datadog_api_url
}
```

Đối với EU1:

```hcl
variable "datadog_api_url" {
  type        = string
  description = "Datadog API base URL for the target organization"
  default     = "https://api.datadoghq.eu/"
}
```

Dùng API base của đúng Datadog site, không dùng URL trang đăng nhập và không nối `/api/v2` vào `api_url`. Provider chọn các operation mà nó hỗ trợ. [Provider Configuration](https://docs.datadoghq.com/integrations/terraform/#configuration).

Một biến `DD_SITE` dùng cho Agent hoặc SDK khác không nên được mặc định sẽ cấu hình đúng provider. Kiểm tra cấu hình hiệu lực của Terraform.

## 4. Xác thực theo phương thức dự án sử dụng

Đối với phương thức cặp key, provider có thể đọc `DD_API_KEY` và `DD_APP_KEY` từ môi trường để tránh chép secret vào provider block. [Datadog Terraform Setup](https://docs.datadoghq.com/integrations/terraform/#configuration).

Nguồn secret cần được chuẩn bị cho phiên làm việc hoặc runner theo cơ chế của tổ chức. Không ghi giá trị thật vào `.tf`, file ví dụ, command được chia sẻ hoặc log.

Provider 4.31.0 còn mô tả các phương thức như bearer token, Workload Identity Federation và tích hợp phiên đăng nhập pup, với điều kiện cấu hình riêng. Không phải mọi organization hay phiên bản provider đều có cùng khả năng. [Datadog Provider Authentication](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/index.md).

Một phiếu cấu hình có thể ghi:

```text
Organization đích:
Datadog site và API base:
Phương thức xác thực:
Danh tính thực thi:
Quyền đọc/ghi cần cho các resource:
Nguồn secret hoặc identity:
Backend/state sử dụng:
```

Không ghi giá trị credential vào phiếu.

Credentials dùng cho organization A không được thay bằng credentials B chỉ vì cả hai cùng site. Tương tự, thay biến environment trong query không tự thay organization mà provider đang quản lý.

Giữ quyền của automation phù hợp tài nguyên được giao. Không dùng lỗi query hoặc sai site làm lý do cấp quyền rộng mà chưa xác định nguyên nhân.

## 5. Tổ chức ví dụ thành một root configuration nhỏ

Một cấu trúc minh họa:

```text
observability-learning/
├── versions.tf
├── providers.tf
├── variables.tf
├── locals.tf
├── monitors.tf
├── dashboards.tf
├── outputs.tf
└── .terraform.lock.hcl
```

Các file `.tf` trong root configuration cùng tham gia cấu hình; chia file để dễ đọc, không phải để tạo các lần chạy độc lập.

`.terraform.lock.hcl` ghi lựa chọn dependency provider và nên được đưa vào version control để review thay đổi dependency. `terraform init` tạo/cập nhật file theo constraints và lựa chọn đã khóa. [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock).

Phân biệt:

| Đưa vào Git theo quy trình dự án | Quản lý ngoài Git như dữ liệu vận hành |
| --- | --- |
| Resource definitions | State và bản sao state |
| Variables không chứa secret | File plan đã lưu |
| Module code | Credential values |
| Dependency lock file | Cache/provider binaries trong `.terraform` |
| Tài liệu cách sử dụng | Các đầu ra chứa dữ liệu nhạy cảm |

Một file tên `terraform.tfvars` không tự an toàn hoặc không an toàn; nội dung quyết định. Nếu dùng file này, chỉ đưa cấu hình phù hợp vào repository và giữ secret ở cơ chế được chọn.

Không xóa lock file chỉ để làm lỗi dependency biến mất. Trước hết hiểu version constraints, nền tảng chạy và thay đổi đang được đề xuất.

## 6. Khai báo biến và tags dùng chung

Ví dụ `variables.tf` bổ sung:

```hcl
variable "environment" {
  type        = string
  description = "Environment represented by the learning resources"
  default     = "learning"

  validation {
    condition     = var.environment == "learning"
    error_message = "This example is restricted to the learning environment."
  }
}

variable "service_name" {
  type        = string
  description = "Service used by the learning queries"
  default     = "checkout"
}

variable "queue_depth_critical" {
  type        = number
  description = "Illustrative critical queue depth threshold"
  default     = 20

  validation {
    condition     = var.queue_depth_critical > 0
    error_message = "The illustrative threshold must be positive."
  }
}
```

Validation environment là ràng buộc của ví dụ để tránh đổi nhầm nhãn khi thực hành. Nó không phải cơ chế kiểm soát credentials hoặc quyền ở Datadog.

Ví dụ `locals.tf`:

```hcl
locals {
  common_tags = [
    format("env:%s", var.environment),
    format("service:%s", var.service_name),
    "team:checkout",
    "managed_by:terraform",
    "exercise:provider-basics"
  ]

  queue_metric = "learning.checkout.queue_depth"
}
```

Tags cho biết phạm vi và owner, nhưng tag `managed_by:terraform` không khóa tài nguyên khỏi sửa bằng UI.

Đặt quy ước sao cho người vận hành có thể tìm nguồn quản lý và liên hệ đúng đội. Đừng thêm customer ID hoặc secret vào tags để làm định danh tài nguyên.

## 7. Tạo một monitor học tập

Resource `datadog_monitor` quản lý monitor với các trường như name, type, query, message và thresholds. Tài liệu provider 4.31.0 có `draft_status`; giá trị `draft` tạo monitor dạng draft và không gửi notifications theo cơ chế này. [Monitor Resource](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md).

Ví dụ `monitors.tf`:

```hcl
resource "datadog_monitor" "queue_depth" {
  name = format("[%s] %s queue depth", var.environment, var.service_name)
  type = "metric alert"

  query = format(
    "avg(last_5m):avg:%s{env:%s,service:%s} > %s",
    local.queue_metric,
    var.environment,
    var.service_name,
    var.queue_depth_critical
  )

  message = "Learning monitor. Owner: checkout. Inspect queue depth and incoming workload."

  monitor_thresholds {
    critical = var.queue_depth_critical
  }

  draft_status        = "draft"
  notify_no_data      = false
  require_full_window = false
  include_tags        = true

  tags = local.common_tags
}
```

Cùng một biến tạo phần so sánh trong query và `critical`, giúp tránh sửa ngưỡng một nơi mà bỏ sót nơi còn lại.

Các lựa chọn là ví dụ học tập:

| Lựa chọn | Ý nghĩa cần review |
| --- | --- |
| `last_5m` | Cửa sổ đánh giá được chọn |
| Hai `avg` | Cách tổng hợp theo thời gian và series |
| Filter env/service | Phạm vi dữ liệu |
| Critical 20 | Ngưỡng minh họa, không phải khuyến nghị sản xuất |
| Không notify no data | Không dùng bài này để phát hiện mất telemetry |
| Draft | Bước học quản lý tài nguyên trước khi vận hành notifications |

Tạo monitor không thay thế việc xác minh metric tồn tại và query có ý nghĩa.

Muốn chuyển monitor thành hoạt động thực tế, cần quyết định riêng cách đánh giá, no-data, thông báo, owner và dữ liệu kiểm chứng. Không chỉ đổi `draft_status` để coi bài học thành một cấu hình trực production.

## 8. Tạo dashboard JSON và tham chiếu monitor bằng ID

Provider có `datadog_dashboard_json` để quản lý dashboard từ một JSON definition. [Dashboard JSON Resource](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/dashboard_json.md).

Dùng `jsonencode` để biểu diễn JSON từ HCL thay vì nối chuỗi thủ công:

```hcl
resource "datadog_dashboard_json" "checkout" {
  dashboard = jsonencode({
    title       = format("[%s] %s learning dashboard", var.environment, var.service_name)
    description = "Learning resources managed by Terraform."
    layout_type = "ordered"

    widgets = [
      {
        definition = {
          type  = "timeseries"
          title = "Queue depth"

          requests = [
            {
              q = format(
                "avg:%s{env:%s,service:%s}",
                local.queue_metric,
                var.environment,
                var.service_name
              )
              display_type = "line"
            }
          ]
        }

        layout = {
          x      = 0
          y      = 0
          width  = 6
          height = 3
        }
      },
      {
        definition = {
          type     = "alert_value"
          title    = "Learning monitor"
          alert_id = tostring(datadog_monitor.queue_depth.id)
        }

        layout = {
          x      = 6
          y      = 0
          width  = 3
          height = 3
        }
      }
    ]
  })
}
```

Điểm quan trọng là:

```hcl
alert_id = tostring(datadog_monitor.queue_depth.id)
```

Tham chiếu này nối dashboard với monitor do cấu hình quản lý. Không copy một monitor ID cố định từ UI rồi hy vọng nó đúng ở mọi môi trường.

Terraform nhận biết quan hệ qua tham chiếu dữ liệu. Nếu monitor ID chưa biết trước apply, plan có thể hiển thị giá trị chưa xác định; đó khác với một lỗi thiếu ID.

Không tạo chiều tham chiếu ngược từ monitor sang dashboard nếu nó làm hình thành dependency cycle. Đặt quan hệ theo nhu cầu dữ liệu thật.

`jsonencode` giúp tạo JSON đúng hình thức, nhưng không chứng minh mọi widget/query đều đúng schema hoặc ngữ nghĩa Datadog. Vẫn cần plan và kiểm chứng tài nguyên được tạo.

## 9. Xuất định danh để bàn giao

Ví dụ `outputs.tf`:

```hcl
output "queue_depth_monitor_id" {
  description = "ID of the managed learning monitor"
  value       = datadog_monitor.queue_depth.id
}

output "checkout_dashboard_id" {
  description = "ID of the managed learning dashboard"
  value       = datadog_dashboard_json.checkout.id
}
```

Định danh giúp đối chiếu tài nguyên thật, ticket và tài liệu vận hành. Không dùng output làm nơi phát hành secret.

Một bàn giao nên có thêm:

```text
Đường dẫn cấu hình:
Organization/site:
Backend/state:
Resource addresses:
Datadog IDs:
Owner:
Mục đích và giới hạn:
Cách thay đổi:
```

Không chỉ gửi tên monitor. Tên có thể thay đổi hoặc trùng với tài nguyên khác, còn việc quản lý cần biết đúng address và remote ID.

## 10. Khởi tạo, định dạng và kiểm tra cấu hình

Trong thư mục ví dụ đã chuẩn bị, trình tự thường dùng:

```shell
terraform init
terraform fmt -check
terraform validate
terraform plan -out=learning.tfplan
terraform show learning.tfplan
```

Đây là các lệnh minh họa quy trình, chưa phải kết quả chạy của bài.

`init` chuẩn bị working directory và provider. `fmt -check` kiểm tra định dạng; khi muốn sửa định dạng có thể dùng `terraform fmt` theo công việc.

`validate` kiểm tra cấu hình có hợp lệ và nhất quán về cú pháp/kiểu, không xác minh remote services hay dữ liệu thật. `plan` xem cấu hình trong ngữ cảnh đích. [Terraform Validate](https://developer.hashicorp.com/terraform/cli/commands/validate).

Với monitor, provider có thể kiểm tra query qua API trong quá trình plan theo cấu hình mặc định được tài liệu mô tả. Vì vậy, plan có thể cần kết nối và quyền phù hợp; validate thành công chưa chứng minh query được Datadog chấp nhận. [Monitor Query Validation](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md).

Không tắt validation chỉ để bỏ qua một query chưa hiểu. Xác định lỗi syntax, metric/query type hoặc quyền truy cập trước.

Cũng không mặc định plan là một thao tác hoàn toàn offline. Nó đọc thông tin remote theo cơ chế của Terraform/provider, dù không thực hiện các thay đổi tài nguyên được đề xuất.


## 11. Đọc plan theo tác động vận hành

`terraform plan` đọc trạng thái remote liên quan, so sánh với cấu hình và đề xuất các actions. Bản thân plan không thực hiện các thay đổi tài nguyên được đề xuất. [Terraform Plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Nếu root configuration mới chỉ có hai resource mẫu và state chưa quản lý chúng, ta mong đợi tạo monitor và dashboard. Đừng biến con số “2 to add” thành điều kiện đủ để apply: cần xem đúng hai tài nguyên và nội dung của chúng.

Đọc theo thứ tự:

1. Đúng organization/site và state chưa?
2. Resource addresses có đúng phạm vi công việc không?
3. Có delete hoặc replace ngoài dự kiến không?
4. Query và tags có mở rộng phạm vi không?
5. Monitor có thay đổi trạng thái draft/published hay thông báo không?
6. Dashboard có tham chiếu đúng monitor không?
7. Những giá trị chưa biết trước apply có hợp lý không?

Các ký hiệu thường gặp:

| Ký hiệu | Điều cần hiểu |
| --- | --- |
| `+` | Tạo mới |
| `~` | Sửa tài nguyên hiện có |
| `-` | Xóa |
| Các dấu kết hợp tạo/xóa | Replace, cần đọc thứ tự và lý do |
| `known after apply` | Giá trị sẽ có sau khi thực thi, chẳng hạn ID mới |

Ví dụ: query thu hẹp learning nhưng message bất ngờ thêm một notification handle vẫn là thay đổi đáng xem xét. Chỉ đọc phần thresholds sẽ bỏ sót tác động thông báo.

Một plan hợp lệ về kỹ thuật không chứng minh ngưỡng 20 là đúng cho hệ thống thật.

## 12. Apply đúng plan và kiểm chứng sau thay đổi

Sau khi nội dung plan đã được xem và công việc áp dụng được cho phép, có thể thực thi saved plan:

```shell
terraform apply learning.tfplan
```

Khi truyền saved plan, Terraform áp dụng các operations trong file đó và không hỏi lại xác nhận tương tác. Nếu không truyền saved plan, `terraform apply` tạo một plan mới theo cách chạy tương ứng. [Terraform Apply](https://developer.hashicorp.com/terraform/cli/commands/apply).

Vì vậy, việc kiểm soát file plan và đúng lần chạy là một phần của workflow. Không đưa file plan cũ vào một target khác hoặc mặc định một file bất kỳ cùng tên đã được review.

Sau apply:

| Kiểm chứng | Ý nghĩa |
| --- | --- |
| Monitor ID | Đúng tài nguyên vừa quản lý |
| Dashboard ID | Đúng tài sản và organization |
| Query/tags | Phạm vi đúng theo cấu hình |
| Draft status | Vẫn đúng trạng thái học tập dự kiến |
| Dashboard widget | Trỏ tới đúng ID và có query phù hợp |
| Dữ liệu | Có thể đọc nếu nguồn telemetry được thiết lập |
| Plan tiếp theo | Không có thay đổi ngoài ý muốn |

Có thể chạy lại plan sau khi hoàn tất để đối chiếu. No changes là một tín hiệu về sự khớp của cấu hình và dữ liệu provider theo dõi; nó không phải kiểm chứng toàn bộ nghiệp vụ quan sát.

Nếu graph trống, kiểm tra metric, tags, cửa sổ và quyền. Không kết luận Terraform thất bại chỉ vì chưa có nguồn dữ liệu.

Trong bài, monitor là draft; đây chưa phải một lần kiểm thử notifications hay một cấu hình cảnh báo sản xuất.

## 13. Bảo vệ state, plan và backend

Backend xác định nơi Terraform lưu state. [Backend Configuration](https://developer.hashicorp.com/terraform/language/backend).

Local state có thể phù hợp với một bài học cá nhân trong phạm vi được kiểm soát. Khi nhiều người hoặc runner cùng quản lý, cần backend và quyền truy cập phù hợp, cùng cách xử lý versioning/khôi phục theo khả năng của nơi lưu.

Đừng xem state như một file tạm có thể xóa để “làm sạch Terraform”. Mất ánh xạ có thể khiến lần chạy tiếp theo đề xuất tạo mới thay vì nhận ra các tài nguyên đang tồn tại.

State và plan có thể chứa dữ liệu nhạy cảm. `sensitive = true` che giá trị ở một số output nhưng không tự loại giá trị khỏi state/plan. [Manage Sensitive Data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Phân biệt:

```text
Secret dùng để xác thực provider:
Phải được cung cấp và quản lý theo phương thức đã chọn.

Resource attributes:
Có thể chứa dữ liệu nhạy cảm nếu tài nguyên quản lý chúng.

State/plan:
Cần bảo vệ theo nội dung, không chỉ theo phần được CLI che.
```

Không khẳng định mọi credential provider đều được lưu giống nhau. Việc không ghi key vào `.tf` cũng không làm mọi resource attribute trong state tự an toàn để chia sẻ.

Các quyết định vận hành cần có:

- Ai được đọc/ghi state và plan?
- Backend có các cơ chế bảo vệ nào?
- Ai thực hiện khôi phục khi state hoặc một lần chạy gặp lỗi?
- File plan được giữ bao lâu và ai được lấy để apply?
- Runner nào được dùng đúng state đích?

Không gửi toàn bộ state vào ticket rộng để hỏi một lỗi nhỏ. Chọn metadata và nội dung đã chuẩn bị đúng phạm vi.

## 14. State locking khác dependency lock file

Hai từ “lock” thường gây nhầm:

| Cơ chế | Bảo vệ điều gì? |
| --- | --- |
| `.terraform.lock.hcl` | Lựa chọn dependency provider và các thông tin kiểm chứng package |
| State locking | Ngăn các thao tác ghi state đồng thời khi backend hỗ trợ |

Terraform tự dùng state locking theo khả năng backend cho operations có thể ghi state; không phải backend nào cũng hỗ trợ. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

Nếu có lỗi lock, kiểm tra một lần chạy khác có còn hoạt động không. Không coi `-lock=false` là cách sửa mặc định.

State locking cũng không giải quyết mọi kiểu tranh chấp. Hai root configurations dùng hai state khác nhau vẫn có thể cùng quản lý một monitor nếu con người tạo ánh xạ sai.

Giữ một tài nguyên có một nơi chịu trách nhiệm quản lý rõ ràng. Khi phải bàn giao giữa states hoặc công cụ, đó là công việc riêng cần biết đúng ID và trình tự.

## 15. Nhận quản lý tài nguyên đã có bằng import

Datadog hướng dẫn có thể import tài nguyên hiện có để quản lý bằng Terraform hoặc dùng data sources để tham chiếu chúng. [Manage Datadog with Terraform](https://docs.datadoghq.com/account_management/guide/manage-datadog-with-terraform/).

Có hai nhánh khác nhau:

```text
Nhánh tạo mới:
Chưa có remote object phù hợp → resource mới được tạo.

Nhánh import:
Remote object đã có → đưa đúng ID vào quản lý của đúng address.
```

Không import lại monitor mà ví dụ vừa tạo và đã có trong cùng state. Cũng không khai báo một resource mới chỉ dựa vào tên giống tài nguyên ngoài UI rồi mong Terraform tự nhận.

Với Terraform hỗ trợ import block, một ví dụ cấu trúc:

```hcl
import {
  to = datadog_monitor.queue_depth
  id = "123456789"
}
```

ID trên là giá trị minh họa, phải thay bằng ID thật của tài nguyên đã xác định đúng organization và phạm vi. Monitor resource hỗ trợ import bằng monitor ID theo tài liệu provider. [Monitor Import](https://github.com/DataDog/terraform-provider-datadog/blob/v4.31.0/docs/resources/monitor.md#import).

Import workflow cần có resource block đích và ánh xạ phù hợp. [Terraform Import](https://developer.hashicorp.com/terraform/language/import).

Trình tự thực dụng:

1. Xác định tài nguyên và owner hiện tại.
2. Xác nhận nó chưa được state/công cụ khác quản lý.
3. Đọc cấu hình đang hoạt động.
4. Chuẩn bị resource definition phản ánh cấu hình cần giữ.
5. Chọn đúng backend, credentials và address.
6. Plan việc import và đọc mọi diff.
7. Áp dụng công việc import theo quy trình.
8. Kiểm tra ID và plan sau đó.

Không copy nguyên monitor draft học tập lên một monitor production đang cảnh báo. Nếu resource block khác remote object, plan có thể bao gồm thay đổi sau import.

“Import thành công” không có nghĩa mọi field mong muốn đã khớp hoặc query đã tốt. Xem các diff còn lại trước khi tiếp tục.

## 16. Resource và data source phục vụ quyền sở hữu khác nhau

| Trường hợp | Cách tiếp cận |
| --- | --- |
| Đội chịu trách nhiệm tạo và duy trì | Resource có ownership rõ |
| Cần đọc thông tin của tài nguyên do nơi khác quản lý | Data source phù hợp nếu provider hỗ trợ |
| Tài nguyên có sẵn, đội sẽ tiếp quản | Import rồi duy trì resource definition |
| Hai đội muốn cùng ghi một object | Cần làm rõ ownership trước |

Data source giúp đọc/tham chiếu, không phải cách nhận toàn bộ vòng đời quản lý của tài nguyên.

Ví dụ, một team đã được nền tảng quản lý có thể được tra cứu để tham chiếu trong cấu hình khác. Không cần tạo thêm một team trùng tên chỉ vì cấu hình monitor muốn biết team đó. Các data sources được tài liệu Datadog mô tả theo từng loại. [Resources and Data Sources](https://docs.datadoghq.com/account_management/guide/manage-datadog-with-terraform/).

Đọc schema của đúng data source. Không giả định mọi loại tài nguyên đều có một data source cùng tên hoặc cùng bộ filters.

Nếu đang dùng remote ID trực tiếp, ghi rõ ai quản lý ID đó và khi nào nó có thể thay đổi. Tham chiếu có chủ đích khác với copy ID không biết nguồn.

## 17. Xử lý thay đổi trực tiếp từ UI

Khi một tài nguyên Terraform quản lý được sửa bằng UI hoặc API khác, cấu hình mong muốn và remote state có thể không còn khớp.

Ví dụ:

```text
Git:
critical queue depth = 20

UI sau một thao tác khẩn:
critical queue depth = 30

Lần plan tiếp theo:
Cần xem Terraform đề xuất xử lý khác biệt như thế nào.
```

Không mặc định bên nào đúng chỉ vì nó mới hơn.

Một thay đổi khẩn có thể cần giữ; cũng có thể là thử nghiệm cần hoàn nguyên. Trình tự nên làm rõ:

1. Ai thay đổi và vì sao?
2. Trạng thái nào được chọn làm mong muốn?
3. Có cần cập nhật code không?
4. Plan tiếp theo tác động tới fields nào?
5. Có bên quản lý thứ hai đang tiếp tục ghi không?

Nếu quyết định giữ thay đổi UI, đưa cấu hình phù hợp vào code và review như một thay đổi có ý nghĩa. Nếu quyết định quay lại code, đọc plan rồi áp dụng theo phạm vi.

Đừng thêm ignore cho mọi field chỉ để plan không còn báo diff. Một plan im lặng trong khi hai nguồn cùng sửa không tạo ra ownership rõ hơn.

Với fields được phép quản lý ngoài Terraform, cần quy ước cụ thể và dùng khả năng resource hỗ trợ. Không dùng ngoại lệ rộng để che một sự khác biệt chưa hiểu.

## 18. Thay đổi một ngưỡng mà vẫn giữ tính nhất quán

Giả sử bài học muốn đổi ngưỡng minh họa từ 20 thành 25.

Đổi biến:

```hcl
queue_depth_critical = 25
```

ở nguồn giá trị phù hợp của lần chạy. Ví dụ này là một gán trong file values tương ứng, không phải một dòng đặt tùy ý vào mọi file `.tf`.

Vì query và `monitor_thresholds.critical` cùng tham chiếu biến, cả hai được tạo nhất quán.

Review plan vẫn cần kiểm tra:

| Mặt | Mong đợi |
| --- | --- |
| Tài nguyên | Đúng monitor học tập |
| Query | Ngưỡng mới, giữ scope đã định |
| Thresholds | Cùng giá trị |
| Message/notifications | Không có thay đổi bất ngờ |
| ID | Xem plan có update hay replace |
| Dashboard reference | Tiếp tục phù hợp với monitor quản lý |

Không giả định mọi thay đổi field đều update tại chỗ. Tài liệu resource và plan thực tế cho biết ràng buộc.

Nếu thấy replace ngoài dự kiến, dừng để hiểu nguyên nhân như đổi type, address hoặc một ràng buộc khác. Không chỉ đọc dòng cuối tổng số thay đổi.

Sau apply, kiểm tra query/threshold thực tế cùng mục đích. Không chọn ngưỡng chỉ vì số 25 khiến cảnh báo im.

## 19. Đổi địa chỉ Terraform bằng refactor có chủ đích

Đổi label:

```text
datadog_monitor.queue_depth
→ datadog_monitor.queue_depth_learning
```

là thay đổi địa chỉ Terraform. Nếu không có chỉ dẫn phù hợp, Terraform có thể xem resource cũ đã bỏ và resource mới cần tạo.

Terraform có `moved` block để mô tả đổi địa chỉ mà không phá hủy tài nguyên vì riêng việc đổi địa chỉ. [Refactor Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Ví dụ:

```hcl
moved {
  from = datadog_monitor.queue_depth
  to   = datadog_monitor.queue_depth_learning
}
```

Đồng thời đổi label resource và cập nhật các tham chiếu trong dashboard/outputs. Chỉ thêm moved block mà giữ code không nhất quán chưa hoàn thành refactor.

Plan cần phản ánh ý định giữ remote object. Kiểm tra đúng ID và các thay đổi field đi kèm, nếu có.

Không tái sử dụng một địa chỉ cũ cho một tài nguyên có nghĩa khác mà không xem state. Địa chỉ ổn định giúp review và bàn giao đáng tin cậy hơn.

Đối với việc chuyển giữa states, không coi một moved block trong root bất kỳ là giải pháp tự động cho mọi tình huống. Cần quy trình bàn giao riêng theo phiên bản và công cụ dùng.

## 20. Xóa tài nguyên và ngừng quản lý là hai công việc khác nhau

| Ý định | Kết quả cần đạt |
| --- | --- |
| Tài nguyên không còn cần | Xóa đúng remote object theo kế hoạch |
| Tài nguyên tiếp tục tồn tại nhưng đổi bên quản lý | Bàn giao ownership/state đúng cách |
| Đổi tên/address trong cấu hình | Giữ đúng object và cập nhật ánh xạ |
| Chỉ bỏ file local để thử lại | Chưa phải một quy trình quản lý vòng đời |

Bỏ một managed resource khỏi configuration có thể dẫn tới đề xuất xóa remote object ở plan tiếp theo. Đọc plan trước khi áp dụng.

Với monitor/dashboard, xem các quan hệ trước khi kết thúc:

- Monitor có đang phục vụ trực hệ thống không?
- Có SLO, composite monitor hoặc tài nguyên khác tham chiếu không?
- Dashboard còn được dùng trong runbook hoặc investigation không?
- Có người quản lý mới nhận đúng ID chưa?
- Các outputs và tài liệu liên quan đã được cập nhật chưa?

Đừng dùng destroy toàn bộ root configuration để xử lý một tài nguyên nhỏ nếu trong đó có tài nguyên khác cần giữ.

Ngừng theo dõi state không tự xóa remote object. Ngược lại, xóa object ngoài UI mà giữ resource trong code có thể khiến Terraform đề xuất tạo lại khi đối chiếu.

Ghi rõ kết quả mong muốn trước khi chọn thao tác. Trong bài thực hành, chỉ kết thúc các tài nguyên học tập được tạo cho bài và đã xác định ownership.

## 21. Nhiều môi trường cần đích và state rõ ràng

Một biến `environment` thường ảnh hưởng tên, tags và query. Nó không tự chọn Datadog organization, credentials hoặc backend.

Một target đầy đủ:

```text
Target name:
Organization:
Datadog site/API base:
Authentication identity:
Backend/state location:
Input values:
Managed resource scope:
```

Có thể tổ chức nhiều root configurations hoặc một cấu trúc modules phù hợp dự án. Chọn cách giúp reviewer nhìn thấy đích trước khi thực thi, không chỉ giảm số dòng code.

Không chạy cùng code với credentials production rồi cho rằng tag `env:learning` tạo ra một organization sandbox.

Khi dùng nhiều provider configurations hoặc aliases, cần truyền đúng provider cho tài nguyên/module tương ứng theo schema Terraform. Không dựa vào tên module để tự suy ra credentials.

Đối với bài học này, giữ một đích học tập rõ ràng là đủ. Chỉ mở rộng cấu trúc khi nhu cầu và ownership đã xác định.

## 22. CI cần giữ quan hệ giữa code, plan và lần apply

Một workflow có thể gồm:

```text
Thay đổi cấu hình
→ kiểm tra định dạng và validate
→ plan cho đúng target
→ xem thay đổi đề xuất
→ apply đúng plan trong công việc được phép
→ kiểm chứng và lưu kết quả cần thiết
```

Không để một phần code không được tin cậy tự thay backend hoặc provider host rồi nhận credentials có quyền ghi.

Giữ metadata:

| Dữ liệu | Mục đích |
| --- | --- |
| Commit/configuration revision | Biết code nào tạo plan |
| Provider lock selection | Biết dependency đã dùng |
| Target/site/state | Biết đích thực thi |
| Run identifier | Nối plan và apply |
| Plan summary và diff phù hợp | Hiểu tác động |
| IDs và kết quả kiểm chứng | Đối chiếu tài nguyên sau thay đổi |

Không đặt toàn bộ plan binary hoặc state vào artifact có người đọc rộng chỉ vì pipeline cần chia sẻ summary.

Khi dùng `terraform plan -detailed-exitcode`, các mã 0, 1 và 2 lần lượt biểu thị không có thay đổi, lỗi và có thay đổi. Mã 2 không phải lỗi plan. [Plan Exit Codes](https://developer.hashicorp.com/terraform/cli/commands/plan#other-options).

Một pipeline cần xử lý đúng ý nghĩa đó, đồng thời vẫn chặn apply khi có lỗi thật hoặc đích không khớp.

## 23. Apply lỗi không đồng nghĩa chưa thay đổi gì

Terraform không tự rollback toàn bộ một apply đã thực hiện một phần. Sau lỗi, một số tài nguyên có thể đã được tạo/sửa và state được cập nhật cho các thay đổi đã biết. [Apply Errors](https://developer.hashicorp.com/terraform/cli/commands/apply#errors-during-an-apply-operation).

Ví dụ giả định:

```text
Monitor được tạo.
Dashboard gặp lỗi cấu hình.
Apply kết thúc với lỗi.
```

Không xóa state rồi chạy lại từ đầu. Điều đó làm mất thông tin vừa giúp nhận diện monitor đã tạo.

Thay vào đó:

1. Đọc lỗi và tài nguyên liên quan.
2. Kiểm tra state cùng remote objects phù hợp.
3. Xác định phần đã thành công và phần chưa hoàn tất.
4. Sửa nguyên nhân, chẳng hạn widget schema hoặc quyền.
5. Tạo plan mới cho trạng thái hiện tại.
6. Áp dụng phần còn cần theo kết quả review.

Nếu có một request timeout và không rõ object đã được tạo chưa, đối chiếu định danh và tài nguyên thực. Không tạo lại thủ công chỉ để làm pipeline xanh.

Giữ log lỗi đã loại secret để người tiếp theo có đủ bằng chứng.

## 24. Nâng provider là một thay đổi dependency

Provider mới có thể bổ sung resource/field, sửa hành vi hoặc thay đổi cách đọc dữ liệu remote. Không gộp nâng version với nhiều thay đổi tài nguyên lớn nếu điều đó làm diff khó giải thích.

Một trình tự:

1. Chọn version và đọc release notes/tài liệu liên quan.
2. Sửa version constraint có chủ đích.
3. Chạy init theo cách cập nhật dependency phù hợp.
4. Review lock file.
5. Validate và plan trên phạm vi đã chọn.
6. Giải thích các diff phát sinh.
7. Áp dụng khi công việc và tác động đã rõ.

`terraform init -upgrade` cho phép chọn lại provider trong constraints; nó không vượt qua một constraint exact version còn giữ nguyên. [Dependency Installation Behavior](https://developer.hashicorp.com/terraform/language/files/dependency-lock#dependency-installation-behavior).

Nâng provider không có nghĩa mọi Datadog HTTP operation tự đổi thành v2. Provider sử dụng các API phù hợp các resources nó hỗ trợ.

Đừng xóa lock file, bỏ version constraint hoặc tắt validation cùng lúc chỉ để vượt qua lỗi. Những thao tác đó có thể đổi nhiều giả định trước khi nguyên nhân được hiểu.

## 25. Bài thực hành quản lý hai tài nguyên học tập

### Chuẩn bị

Chọn một đích được phép và ghi đầy đủ organization, site, credentials method, state và owner.

Dùng provider/version cùng schema đã đối chiếu. Giữ hai resource mẫu trong phạm vi học tập; metric cần nguồn dữ liệu nếu muốn kiểm chứng graph.

### Tạo mới

1. Chuẩn bị các file cấu hình.
2. Init và kiểm tra định dạng/validate.
3. Tạo saved plan.
4. Đọc từng resource action.
5. Áp dụng theo công việc được phép.
6. Ghi monitor ID và dashboard ID.
7. Xác minh scope, trạng thái draft và liên kết widget.
8. Chạy plan đối chiếu khi cần.

Không ghi kết quả “đã kiểm thử cảnh báo hoạt động” nếu chỉ tạo một monitor draft.

### Thay đổi

Đổi ngưỡng minh họa ở một nguồn giá trị. Kiểm tra query và thresholds cùng thay đổi, giữ scope và đọc action update/replace thực tế.

Sau khi áp dụng, ghi giá trị remote và kết quả đối chiếu.

### Tài nguyên có sẵn

Đây là một nhánh thực hành khác: chọn một tài nguyên học tập có sẵn chưa được state khác quản lý. Chuẩn bị definition phù hợp rồi lập plan import.

Không dùng ID production hoặc nhập tài nguyên vào hai nơi để làm bài.

### Kết thúc và bàn giao

Lập hồ sơ:

```text
Configuration:
Provider version:
Organization/site:
State/backend:
Resource addresses và IDs:
Owner:
Kết quả plan/apply:
Kiểm chứng sau apply:
Thay đổi thủ công đã biết:
Kế hoạch giữ hoặc kết thúc tài nguyên:
Phần chưa kiểm chứng:
```

Bài thực hành đạt mục tiêu khi tài nguyên có ownership rõ, được quản lý bằng đúng state và mọi thay đổi đề xuất được hiểu trước khi thực thi.
