# Quản lý dashboard, monitors và SLO bằng Terraform

Khi dashboard, monitors và SLO được sửa thủ công ở nhiều nơi, một thay đổi nhỏ có thể làm chúng nói về những tập dữ liệu khác nhau. Dashboard lọc `lab`, monitor vẫn lọc `staging`, còn SLO dùng định nghĩa thành công cũ. Terraform giúp ghi nhận cấu hình mong muốn, xem trước thay đổi và quản lý quan hệ giữa các tài nguyên qua cùng một quy trình.

Bài thực hành tạo một dashboard, hai monitors và một metric-based SLO cho API mẫu. Bạn sẽ đi từ hợp đồng dữ liệu tới HCL, chạy quy trình kiểm tra và plan/apply trong môi trường học tập, sau đó thực hành drift, import và đổi tên resource mà không vô tình tạo bản sao.

Các snippets là cấu hình để người học chuẩn bị trong thư mục lab riêng. Tên metrics và tags là giả định phải ánh xạ hoặc phát dữ liệu trước; Terraform tạo cấu hình quan sát, không tự tạo traffic hay biến một query không có dữ liệu thành phép đo đáng tin.

## 1. Mục tiêu và ranh giới quản lý

Sản phẩm của bài gồm:

| Tài nguyên | Vai trò | Nguồn và cửa sổ |
| --- | --- | --- |
| Dashboard | Xem tốc độ request, tỷ lệ lỗi và IDs tài nguyên liên quan | Metric nguồn theo khoảng đang xem |
| Error ratio monitor | Phát hiện tổng errors / tổng requests vượt ngưỡng | Cửa sổ 5 phút |
| Error count monitor | Theo dõi lượng errors tuyệt đối | Cửa sổ 5 phút |
| Availability SLO | Theo dõi tỷ lệ good / total requests | Cửa sổ 7 ngày, mục tiêu lab 99,5% |

Hai monitors dùng ngưỡng minh họa, không phải bộ cảnh báo sản xuất đã được hiệu chỉnh. Monitor count giúp người học thấy tỷ lệ và lượng tuyệt đối là hai câu hỏi khác nhau; không mặc định cả hai cần cùng một kênh gọi trực.

```mermaid
flowchart LR
    I[Biến môi trường và hợp đồng metrics] --> Q[Locals: scope và queries]
    Q --> M[Hai monitors]
    Q --> S[Metric-based SLO]
    Q --> D[Dashboard]
    M -->|Tham chiếu IDs| D
    S -->|Tham chiếu ID| D
    C[Terraform configuration + state] --> P[Plan được xem xét]
    P --> A[Apply đúng kế hoạch]
    A --> V[Xác minh cấu hình và dữ liệu trên Datadog]
```

SLO trong bài dựa trực tiếp vào metrics, không dựa vào thời gian monitor ở trạng thái OK. Hai loại SLO có semantics khác nhau; việc chúng cùng dùng service name không làm chúng thay thế nhau.

### 1.1. Một tài nguyên có một owner quản lý

Một dashboard hoặc monitor không nên được quản lý đồng thời bởi hai Terraform states, hoặc vừa một state vừa một công cụ khác cùng ghi các fields đó. Tên hiển thị giống nhau không làm Terraform tự nhận diện một object có sẵn.

Nếu object đã tồn tại và cần tiếp quản, dùng quy trình import ở phần sau. Nếu tạo mới cho lab, dùng prefix/tag riêng và ghi rõ state nào sở hữu nó. Không tạo một object mới rồi xóa object cũ chỉ để làm cho tên trong code khớp hơn.

### 1.2. HCL đúng chưa chứng minh dữ liệu đúng

Cần phân biệt ba tầng kiểm tra:

- HCL và schema của provider hợp lệ.
- API chấp nhận query/options cho tài nguyên đích.
- Query có dữ liệu đúng scope, unit và định nghĩa cần đo.

`terraform validate` chưa thay thế hai tầng còn lại. Một apply thành công chưa chứng minh monitor đã đánh giá đúng traffic hoặc SLO có đủ coverage.

## 2. Chuẩn bị môi trường, provider và state

### 2.1. Chọn một môi trường lab riêng

Cần Terraform phù hợp với provider đã chọn và tài khoản Datadog có quyền đọc/ghi các loại tài nguyên của bài. Ghi organization/site, người quản lý, phiên bản CLI/provider và nơi lưu state trước lần apply đầu.

API key của Agent dùng để gửi telemetry không tự bảo đảm quyền quản lý dashboard/monitor/SLO. Luồng API/application keys hoặc cơ chế xác thực khác của provider phải có quyền phù hợp với công việc. Chọn một cơ chế được tổ chức hỗ trợ thay vì đưa nhiều kiểu credentials chồng lên nhau.

Mẫu provider phía dưới dùng API key và application key được cấp qua environment của tiến trình chạy Terraform. Không đặt giá trị thật vào HCL hoặc `lab.tfvars`. Provider Datadog công bố các phương thức xác thực và cấu hình API URL trong [tài liệu provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs).

### 2.2. Thư mục cấu hình của người học

Bố cục đề xuất:

```text
datadog-iac-lab/
  versions.tf
  variables.tf
  main.tf
  monitors.tf
  slo.tf
  dashboard.tf
  outputs.tf
  lab.tfvars
  .terraform.lock.hcl
```

Các files `.tf` trong cùng thư mục thuộc một root configuration; chia file chỉ giúp đọc, không tạo nhiều states hoặc nhiều bước apply riêng.

Không đưa thư mục `.terraform/`, state files, saved plan, crash logs hoặc credential files vào source control. Commit HCL và dependency lock file theo quy trình của đội. Nếu `lab.tfvars` chỉ chứa giá trị không nhạy cảm đã được duyệt, có thể quản lý nó cùng code; đừng mặc định mọi tfvars đều an toàn.

### 2.3. Pin phiên bản ở `versions.tf`

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= <DATADOG_PROVIDER_VERSION>"
    }
  }
}
```

Thay `<DATADOG_PROVIDER_VERSION>` bằng một version số cụ thể đã kiểm tra trước khi chạy init. Đây là placeholder bắt buộc, không phải constraint chạy được nguyên trạng. Chọn version hỗ trợ các fields sử dụng trong bài và đọc tài liệu đúng version đó.

Dependency lock file ghi provider selections; constraints và lock file phối hợp để các lần chạy dùng phiên bản được kiểm soát. [Tài liệu HashiCorp về provider versioning](https://developer.hashicorp.com/terraform/tutorials/configuration-language/provider-versioning).

Không chạy `init -upgrade` trong mọi lượt CI như một phần mặc định. Upgrade provider là một thay đổi cần xem release notes, lock diff và plan mới.

### 2.4. State local cho lab và state dùng chung

Một người thực hành có thể bắt đầu bằng local state trong thư mục được bảo vệ. Khi nhiều người hoặc CI cùng quản lý, chọn remote backend có kiểm soát truy cập, lưu giữ/versioning và locking phù hợp. Không sao chép state qua chat để phối hợp hai lượt apply.

Terraform khóa state ở các thao tác ghi khi backend hỗ trợ; không phải mọi backend đều có locking. [Tài liệu State Locking](https://developer.hashicorp.com/terraform/language/state/locking).

Lock của một backend không ngăn một state khác quản lý nhầm cùng object. Cần cả locking và quy tắc ownership, không chỉ một trong hai.

## 3. Hợp đồng dữ liệu của service mẫu

Bài giả định metric `shop.requests` nhận COUNT events qua nguồn phù hợp, mỗi request hoàn tất được ghi đúng một lần. Nó có tags:

```text
env:lab
service:checkout-api
outcome:ok | error
```

`outcome:error` là server error hoặc lỗi chưa được xử lý theo quy tắc của API. `outcome:ok` là phần còn lại của cùng tập request. Các request health checks không thuộc phạm vi mẫu này. Một 4xx được phân loại theo quy tắc đó không có nghĩa người dùng đã hoàn thành hành trình mua hàng.

Tổng good và bad phải khớp tổng request trong cùng phạm vi. Không dùng error count của downstream chia cho request count ingress nếu chúng có retry hoặc boundaries khác nhau.

### 3.1. Các query nền tảng

```text
Total: sum:shop.requests{env:lab,service:checkout-api}.as_count()
Good:  sum:shop.requests{env:lab,service:checkout-api,outcome:ok}.as_count()
Bad:   sum:shop.requests{env:lab,service:checkout-api,outcome:error}.as_count()
```

Kiểm tra submission type và in-app type của metric thực tế, cùng cách `.as_count()` biểu diễn tổng trong interval. Không dùng một gauge được đặt tên `requests` rồi giả định có thể cộng như COUNT events.

### 3.2. Monitor ratio và SLO khác cửa sổ, khác unit

Error ratio monitor của bài so `bad / total` trong 5 phút với `0.05`, tức 5%. Dashboard nhân tỷ lệ với 100 để hiển thị percent. SLO dùng `good / total` trong 7 ngày với target `99.5`, vì target SLO dùng thang phần trăm.

Ví dụ 10.000 requests và 40 errors cho good ratio 99,6%. Với target 99,5%, lượng bad events được phép trong tập đó là 50; đã dùng 40. Đây là minh họa theo số sự kiện, không chuyển trực tiếp thành số phút downtime.

Không có requests hoặc telemetry bị thiếu cần được kiểm tra coverage. Một object SLO tồn tại và một monitor chưa báo lỗi không chứng minh service hoạt động tốt trong khoảng không được đo.

## 4. Tạo biến và queries dùng chung

### 4.1. `variables.tf`

```hcl
variable "datadog_api_url" {
  type        = string
  description = "API endpoint của đúng Datadog site/organization."
}

variable "environment" {
  type    = string
  default = "lab"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9_.-]*$", var.environment))
    error_message = "environment phải là tag value đơn, không chứa cú pháp filter."
  }
}

variable "service_name" {
  type    = string
  default = "checkout-api"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9_.-]*$", var.service_name))
    error_message = "service_name phải là tag value đơn đã được chuẩn hóa."
  }
}

variable "name_prefix" {
  type    = string
  default = "dd-iac-lab"
}
```

Validation giữ hai giá trị được chèn vào metric filters ở dạng đơn giản theo hợp đồng lab. Nếu môi trường cần tag values khác, thiết kế và kiểm tra việc escape/query thay vì mở rộng input tùy ý vào chuỗi filter.

### 4.2. `main.tf`

```hcl
provider "datadog" {
  api_url = var.datadog_api_url
}

locals {
  scope = "env:${var.environment},service:${var.service_name}"

  total_count = "sum:shop.requests{${local.scope}}.as_count()"
  good_count  = "sum:shop.requests{${local.scope},outcome:ok}.as_count()"
  bad_count   = "sum:shop.requests{${local.scope},outcome:error}.as_count()"
  total_rate  = "sum:shop.requests{${local.scope}}.as_rate()"

  ratio_warning  = 0.02
  ratio_critical = 0.05
  count_critical = 50

  resource_tags = [
    "env:${var.environment}",
    "service:${var.service_name}",
    "team:learning-platform",
    "managed-by:terraform",
    "project:${var.name_prefix}"
  ]
}
```

Đưa credentials vào environment bằng secret injection của môi trường chạy; với phương thức đã chọn, provider đọc API/application keys từ các biến như `DD_API_KEY`, `DD_APP_KEY`. Không in chúng trong bước debug CI hoặc outputs.

Giá trị `api_url` phải là API endpoint của site, không phải URL một dashboard hay tên môi trường. Đối chiếu endpoint với organization trước khi plan; site sai có thể gây lỗi xác thực hoặc tác động sai đích.

Tags gắn lên monitor/SLO giúp quản lý tài nguyên. Chúng không tự thêm tags vào metric nguồn hoặc thay đổi filter của query; scope nằm trong các chuỗi query ở trên.

### 4.3. `lab.tfvars`

```hcl
datadog_api_url = "https://api.datadoghq.com/"
environment     = "lab"
service_name    = "checkout-api"
name_prefix     = "dd-iac-lab"
```

API URL trong ví dụ là cho US1; phải thay khi organization thuộc site khác. File này không chứa credentials. Chọn prefix riêng nếu nhiều người làm lab trong cùng organization, và quản lý state riêng cho từng bộ resources.

## 5. Khai báo hai monitors trong `monitors.tf`

### 5.1. Error ratio trên tổng cửa sổ

```hcl
resource "datadog_monitor" "error_ratio" {
  name = "[${var.name_prefix}] ${var.service_name} error ratio > 5%"
  type = "query alert"

  query = "sum(last_5m):${local.bad_count} / ${local.total_count} > ${local.ratio_critical}"

  message = <<-EOT
    Scope: ${local.scope}.
    Đối chiếu errors và tổng requests trong cùng cửa sổ 5 phút.
    Kiểm tra traffic, deployment và logs/traces trước khi kết luận nguyên nhân.
    Tỷ lệ không có mẫu số hoặc telemetry thiếu cần được điều tra riêng.
  EOT

  monitor_thresholds {
    warning  = local.ratio_warning
    critical = local.ratio_critical
  }

  include_tags        = true
  require_full_window = false
  on_missing_data     = "show_no_data"
  renotify_interval   = 0
  tags                = local.resource_tags
}
```

Query và `monitor_thresholds.critical` lấy cùng một local để tránh ngưỡng trong chuỗi khác ngưỡng cấu hình. Nếu đổi ngưỡng, sửa cả tiêu đề đang mô tả 5% để người đọc không thấy tên cũ.

Trong monitor dùng arithmetic với `.as_count()`, Datadog có evaluation path cộng theo thời gian trước phép chia. Với `sum(last_5m)`, query ở đây hướng tới tổng bad / tổng total trong cửa sổ. [Tài liệu as_count trong Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Ví dụ một bucket có 1.000 requests/10 errors và bucket khác có 10 requests/5 errors: tỷ lệ chung là `15/1.010`, khoảng 1,49%, không phải trung bình `1%` với `50%`.

`on_missing_data` và lựa chọn full window cần được xác minh cho monitor type/provider version đang dùng. Cấu hình bài chọn hiển thị no data khi evaluation không có dữ liệu và không yêu cầu cửa sổ đầy đủ; điều đó chưa đặt ra toàn bộ chính sách phát hiện mất telemetry.

### 5.2. Error count tuyệt đối

```hcl
resource "datadog_monitor" "error_count" {
  name = "[${var.name_prefix}] ${var.service_name} more than 50 errors in 5m"
  type = "query alert"

  query = "sum(last_5m):${local.bad_count} > ${local.count_critical}"

  message = <<-EOT
    Scope: ${local.scope}.
    Error count đã vượt ngưỡng của lab trong cửa sổ 5 phút.
    Đối chiếu total requests và error ratio để hiểu mức ảnh hưởng.
  EOT

  monitor_thresholds {
    critical = local.count_critical
  }

  include_tags        = true
  require_full_window = false
  on_missing_data     = "show_no_data"
  renotify_interval   = 0
  tags                = local.resource_tags
}
```

Một lỗi trên một request tạo ratio 100% nhưng count nhỏ; 100 lỗi trên một triệu requests có ratio thấp nhưng nhiều lỗi tuyệt đối. Hai monitors nhằm thể hiện khác biệt đó. Trong vận hành thực tế, cần thêm chính sách traffic tối thiểu, mức độ tác động và routing phù hợp thay vì để mọi cảnh báo cùng gọi trực.

Schema provider định nghĩa query, thresholds và options; monitor query có thể được API validate trong plan theo cấu hình/provider hỗ trợ. Không tắt validation chỉ để bỏ qua query bị từ chối. [Tài liệu datadog_monitor](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/monitor).

### 5.3. Cấu hình tài nguyên khác với thông báo thực tế

Messages mẫu không chứa handles nhận tin. Tuy nhiên organization có thể có routing/notification rules áp theo tags hoặc loại monitor. Kiểm tra luồng của môi trường lab trước khi tạo và thử trạng thái cảnh báo; không dùng kênh vận hành thật làm nơi thử mặc định.

`renotify_interval = 0` không có nghĩa monitor đã bị disable. Dữ liệu thử vẫn có thể làm nó chuyển trạng thái theo điều kiện. Nếu cần thử routing, thực hiện một bài kiểm tra có người nhận lab và ghi lại cả lần trigger lẫn recovery.

## 6. Khai báo metric-based SLO trong `slo.tf`

```hcl
locals {
  slo_target  = 99.5
  slo_warning = 99.7
}

resource "datadog_service_level_objective" "availability" {
  name        = "[${var.name_prefix}] ${var.service_name} server availability"
  type        = "metric"
  description = "Good / total completed API requests; env=${var.environment}. Không đại diện toàn bộ hành trình người dùng."

  query {
    numerator   = local.good_count
    denominator = local.total_count
  }

  thresholds {
    timeframe = "7d"
    target    = local.slo_target
    warning   = local.slo_warning
  }

  timeframe         = "7d"
  target_threshold  = local.slo_target
  warning_threshold = local.slo_warning
  tags              = local.resource_tags
}
```

Provider có resource `datadog_service_level_objective` cho metric-based SLO với numerator/denominator và thresholds. Warning của SLO phải lớn hơn target; các giá trị primary timeframe cần khớp threshold tương ứng. [Tài liệu Terraform SLO Resource](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/service_level_objective).

Không lấy error ratio monitor đang alert hay OK làm tử số good events trong resource này. SLO đo từ metric contract; monitor đánh giá cửa sổ ngắn và điều kiện riêng.

### 6.1. Thay SLO target là một thay đổi có ý nghĩa

Đổi 99,5% thành 99,9% làm thay đổi error budget và cách đội diễn giải kết quả. Không xem đó là sửa một con số để plan đẹp hơn. Ghi lý do, phạm vi và người sở hữu mục tiêu trong review.

Nếu đổi scope hoặc định nghĩa good, cần ghi mốc chuyển ngữ nghĩa. Đổi filter mà giữ nguyên tên không làm lịch sử trước/sau trở thành cùng một phép đo.

### 6.2. Gói dữ liệu còn thiếu

SLO mới tạo không tự đảm bảo có đủ bảy ngày dữ liệu hợp lệ. Kiểm tra thời gian metric đã phát, coverage, quy tắc zero/missing và khả năng dữ liệu còn được truy vấn.

Một query valid nhưng không có events cần được trình bày như giới hạn đo. Không phát số good giả để làm SLO xanh trong lúc chưa có telemetry thực.

## 7. Khai báo dashboard trong `dashboard.tf`

Bài dùng `datadog_dashboard` với HCL có schema, giúp theo dõi từng widget và tham chiếu IDs trực tiếp. `datadog_dashboard_json` là một lựa chọn khác; không quản lý cùng dashboard bằng cả hai resource types.

```hcl
resource "datadog_dashboard" "checkout" {
  title       = "[${var.name_prefix}] ${var.service_name} — ${var.environment}"
  layout_type = "ordered"
  description = "Managed by Terraform. Owner: learning-platform. Metric contract: completed API requests, outcome ok/error."

  widget {
    note_definition {
      content = <<-EOT
        Scope: ${local.scope}
        Request rate: requests/second. Error chart: percent per bucket.
        Monitor ratio ID: ${datadog_monitor.error_ratio.id}
        Monitor count ID: ${datadog_monitor.error_count.id}
        Metric SLO ID: ${datadog_service_level_objective.availability.id}
        SLO: good/total completed requests over 7d, target ${local.slo_target}%.
        Không dùng average của error-percent buckets làm tỷ lệ toàn kỳ.
      EOT
    }
  }

  widget {
    timeseries_definition {
      title = "Completed requests / second"

      request {
        display_type = "line"

        formula {
          formula_expression = "traffic"
        }

        query {
          metric_query {
            name        = "traffic"
            data_source = "metrics"
            query       = local.total_rate
          }
        }
      }
    }
  }

  widget {
    timeseries_definition {
      title = "Server errors / completed requests (% per bucket)"

      request {
        display_type = "line"

        formula {
          formula_expression = "100 * errors / total"
        }

        query {
          metric_query {
            name        = "errors"
            data_source = "metrics"
            query       = local.bad_count
          }
        }

        query {
          metric_query {
            name        = "total"
            data_source = "metrics"
            query       = local.total_count
          }
        }
      }
    }
  }
}
```

Cấu trúc widgets, metric queries và formulas được resource dashboard của provider hỗ trợ. Đối chiếu schema với version đã pin khi thêm loại widget/options khác. [Tài liệu datadog_dashboard](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/dashboard).

Dashboard cố định scope theo input của state này. Nó không có dropdown đổi environment; điều đó giúp tránh việc monitor/SLO vẫn cố định `lab` trong khi dashboard đã được người đọc chuyển sang một scope khác mà không nhận ra.

### 7.1. Tham chiếu tạo dependency thật

Dashboard tham chiếu monitor và SLO IDs nên Terraform hiểu quan hệ giữa chúng. Không cần điền một dãy ID thủ công sau lần apply rồi commit IDs đó vào HCL.

Giữ chiều dependency rõ. Nếu monitor message lại tham chiếu URL dashboard trong khi dashboard tham chiếu monitor ID, bạn có thể tạo cycle. Muốn bổ sung liên kết hai chiều, thiết kế lại cấu trúc/tham chiếu theo nhu cầu; đừng thêm `depends_on` ngẫu nhiên vì nó không xóa được cycle dữ liệu.

### 7.2. Resource metadata không phải data tags

Không giả định mọi loại tài nguyên đều chấp nhận cùng một danh sách tags hoặc cùng schema quyền chỉnh sửa. Mẫu dashboard ghi owner/phạm vi trong description và content; monitor/SLO dùng tags từ locals theo schema của chúng.

Quyền sửa hoặc restriction policy, nếu cần quản lý bằng Terraform, là một phần cấu hình riêng phải đối chiếu provider/API. Một dòng `managed-by:terraform` không ngăn người khác sửa qua UI.

## 8. Outputs và lần plan đầu tiên

### 8.1. `outputs.tf`

```hcl
output "dashboard_id" {
  value = datadog_dashboard.checkout.id
}

output "dashboard_url" {
  value = datadog_dashboard.checkout.url
}

output "monitor_ids" {
  value = {
    error_ratio = datadog_monitor.error_ratio.id
    error_count = datadog_monitor.error_count.id
  }
}

output "slo_id" {
  value = datadog_service_level_objective.availability.id
}
```

Outputs phục vụ bàn giao và đối chiếu object thật. Không output credentials hoặc raw provider configuration để thuận tiện debug.

### 8.2. Init, format và validate

Sau khi thay provider version placeholder và chuẩn bị environment xác thực:

```shell
terraform init
terraform fmt -check -recursive
terraform validate
```

Nếu format check báo khác, chạy `terraform fmt` trong thư mục lab rồi đọc diff. `validate` kiểm tra cấu hình/schema theo provider đã cài, không xác nhận query đã có dữ liệu đúng kỳ vọng.

Giữ `.terraform.lock.hcl` được init tạo và kiểm tra provider/version trong đó. Lần chạy tiếp theo phải dùng cùng lock file của cấu hình đã được xem xét.

### 8.3. Tạo saved plan và đọc nội dung

```shell
terraform plan -var-file=lab.tfvars -out=review.tfplan
terraform show -no-color review.tfplan
```

Với state lab mới và chỉ các resources của bài, kỳ vọng bốn objects được tạo: hai monitors, một SLO, một dashboard. Nếu có import, state cũ hoặc cấu hình bổ sung, đọc theo tình trạng thực tế thay vì ép số lượng phải bằng bốn.

IDs chưa biết trước apply là bình thường. Điều cần xem gồm đúng site/inputs, queries, ngưỡng, options missing data, target SLO và các actions create/update/delete/replace. Một dòng summary không đủ để đánh giá nội dung thay đổi.

Terraform cho phép lưu plan để apply chính kế hoạch đó; saved plan cần được quản lý như artifact có thể chứa thông tin cấu hình nhạy cảm. [Tài liệu terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan).

Nếu cấu hình hoặc dữ liệu đầu vào thay đổi sau review, tạo plan mới và đọc lại. Không apply một plan cũ chỉ vì tên file vẫn là `review.tfplan`.

## 9. Apply và kiểm tra cả cấu hình lẫn hành vi

### 9.1. Apply đúng saved plan đã đọc

Sau khi kế hoạch phù hợp phạm vi lab và quy trình review của đội:

```shell
terraform apply review.tfplan
terraform output
```

Lệnh apply saved plan thực thi kế hoạch đã lưu; việc kiểm tra/review phải diễn ra trước bước này. Không thay nó bằng một lệnh apply tạo plan mới nếu mục tiêu là thực hiện đúng artifact đã được xem xét.

Nếu apply lỗi giữa chừng, một phần tài nguyên có thể đã được tạo hoặc cập nhật. Đọc lỗi, trạng thái và ID thực tế; tạo plan mới sau khi hiểu tình trạng. Không xóa state rồi chạy lại để “làm sạch”, vì object đã tạo có thể vẫn còn trên Datadog.

### 9.2. Kiểm tra object thật theo IDs

Dùng outputs và mở đúng site. Đối chiếu:

| Object | Nội dung cần kiểm tra |
| --- | --- |
| Dashboard | Scope, rate unit, công thức percent và IDs ở note |
| Ratio monitor | Query 5 phút, ngưỡng 0,02/0,05 và hành vi missing data |
| Count monitor | Ngưỡng 50 errors trong 5 phút, không phải 50 errors/second |
| SLO | Metric-based, good/total, cửa sổ 7 ngày và target 99,5% |

Xem dữ liệu nguồn của một khoảng có traffic đã biết. Nếu widget rỗng, kiểm tra metric/tag/timeframe trước khi sửa HCL thành filter rộng hơn.

Sau khi xác minh cấu hình:

```shell
terraform plan -var-file=lab.tfvars -detailed-exitcode
```

`-detailed-exitcode` dùng `0` cho plan không có thay đổi, `1` cho lỗi và `2` cho plan có thay đổi. CI phải phân biệt các trường hợp này. [Tài liệu terraform plan về exit codes](https://developer.hashicorp.com/terraform/cli/commands/plan#other-options).

Một plan sạch chứng minh sự đồng bộ cấu hình theo phạm vi provider/state đang đọc, không chứng minh SLO đạt mục tiêu hoặc monitor đã thử thành công.

### 9.3. Thử hành vi bằng dữ liệu có giới hạn

Chuẩn bị traffic hoặc bộ phát metric lab đúng hợp đồng, ghi timestamp và chờ cửa sổ đánh giá tương ứng. Ví dụ các tập quan sát riêng:

| Tổng requests | Errors | Error ratio | Điều cần phân biệt |
| ---: | ---: | ---: | --- |
| 500 | 5 | 1% | Dưới các ngưỡng minh họa |
| 200 | 20 | 10% | Ratio vượt 5%, count chưa vượt 50 |
| 10.000 | 60 | 0,6% | Count vượt 50, ratio dưới warning 2% |
| 0 | 0 | Không xác định | Không thể suy service thành công 100% |

Các số là dữ liệu bài tập, không yêu cầu tạo tải lớn trên một service thật. Nếu windows chồng nhau hoặc có traffic khác, kết quả monitor dựa trên toàn tập đúng cửa sổ, không chỉ batch vừa chạy.

Đối chiếu warning, alert và recovery cùng query thực tế. Với SLO, dùng good/total của khoảng được đo để kiểm tra; đừng lấy trạng thái monitor 5 phút thay cho tỷ lệ bảy ngày.

## 10. Xử lý drift qua một thay đổi nhỏ có chủ đích

### 10.1. Tạo drift trong tài nguyên lab

Sau baseline apply, chọn ratio monitor do state này sở hữu và đổi một trường dễ đối chiếu qua UI, ví dụ warning từ 2% sang 3%. Ghi ID, field và mốc thay đổi; chỉ làm trong phạm vi lab đã chuẩn bị.

Chạy plan lại với cùng inputs. Terraform cần cho thấy khác biệt liên quan giữa cấu hình mong muốn và object đang đọc. Phân biệt thay đổi do người sửa UI với thay đổi do defaults/provider normalization.

Nếu không thấy diff, kiểm tra có đang dùng đúng state, đúng organization/ID, đúng field được provider quản lý hoặc có cơ chế ignore nào đã áp dụng hay không. Không mặc định drift detection bị hỏng chỉ từ một plan ở nhầm thư mục.

### 10.2. Chọn nguồn cấu hình sẽ được giữ

Có hai hướng hợp lệ theo mục đích:

- Giữ HCL làm cấu hình mong muốn: đọc plan khôi phục warning về giá trị trong code, rồi apply kế hoạch đó.
- Tiếp nhận thay đổi UI: cập nhật HCL có review, kiểm tra query/threshold/title liên quan và tạo plan mới.

Không giữ một thay đổi khẩn cấp chỉ ở UI nhiều ngày rồi tiếp tục các lần apply khác như thể code đã phản ánh nó. Ghi lại thay đổi và đưa nó về cùng quy trình quản lý.

### 10.3. Đừng che drift quan trọng

`ignore_changes` rộng cho query, thresholds hoặc cả tài nguyên có thể khiến plan im lặng trong khi semantics đã đổi. Chỉ dùng cơ chế bỏ qua field khi có chủ sở hữu và lý do cụ thể, hiểu khả năng provider/API của đúng version.

Một tag quản trị được hệ thống khác bổ sung có thể cần mô hình ownership riêng; điều đó không tự là lý do bỏ qua mọi tags và options. Plan sạch do bỏ qua phần quan trọng không đạt tiêu chí của bài.

## 11. Tiếp quản tài nguyên có sẵn bằng import

Phần này là quy trình cho một object chưa thuộc state, không phải bước cần chạy lại trên bốn resources vừa tạo. Trước import, xác nhận object không đang được quản lý bởi state/công cụ khác và xác định người sở hữu việc tiếp quản.

### 11.1. Chuẩn bị cấu hình sát object hiện có

Đọc đúng monitor cần nhận quản lý, ghi ID, query/type, thresholds, message, tags và options liên quan. Viết resource block với trạng thái mong muốn có chủ đích; đừng lấy nguyên mẫu monitor ratio để gắn vào một monitor có loại và ý nghĩa khác.

Ví dụ import block cho monitor chưa được quản lý:

```hcl
import {
  to = datadog_monitor.error_ratio
  id = "<EXISTING_MONITOR_ID>"
}
```

Thay ID bằng giá trị thực tế đã xác minh. Resource `datadog_monitor.error_ratio` phải có trong cấu hình và chưa gắn với một remote object khác ở state này.

Terraform hỗ trợ import blocks trong vòng plan/apply; định dạng ID phụ thuộc resource/provider. [Tài liệu import block](https://developer.hashicorp.com/terraform/language/block/import).

### 11.2. Đọc cả import và các updates đi kèm

```shell
terraform plan -var-file=lab.tfvars -out=adopt.tfplan
terraform show -no-color adopt.tfplan
```

Plan có thể vừa nhận object vào state vừa dự kiến cập nhật fields để khớp HCL. Việc thấy chữ import không có nghĩa lần apply chỉ đọc metadata. Nếu chưa muốn đổi ngữ nghĩa object lúc tiếp quản, điều chỉnh cấu hình và đọc lại cho tới khi các actions đúng mục tiêu.

Khi áp dụng kế hoạch đã kiểm tra, đối chiếu ID trước/sau và tạo plan xác minh. Ghi object đã chuyển ownership sang state nào. Các dashboard/SLO nhận quản lý cũng theo nguyên tắc đó, với ID/schema import của từng resource.

### 11.3. Import không tái tạo ý định thiết kế

Import không biết lý do ngưỡng được chọn, ai được gọi khi alert hoặc query có bao phủ service không. Terraform cũng không tự dựng đầy đủ quan hệ nghiệp vụ giữa các objects chỉ từ ID. [Tài liệu HashiCorp về giới hạn import](https://developer.hashicorp.com/terraform/tutorials/state/state-import).

Cần bổ sung mô tả contract, owner và các tham chiếu trong code. Không đặt một object dưới Terraform rồi coi như đã hoàn tất việc hiểu và nghiệm thu nó.

## 12. Đổi resource address mà giữ object

Tên `error_ratio` trong `datadog_monitor.error_ratio` là địa chỉ Terraform, khác với `name` hiển thị trên Datadog và khác với ID remote object. Đổi một loại tên có tác động khác với đổi các loại còn lại.

Giả sử muốn đổi label resource thành `server_error_ratio` để rõ nghĩa. Đổi resource label, cập nhật tất cả references trong dashboard/outputs và thêm:

```hcl
moved {
  from = datadog_monitor.error_ratio
  to   = datadog_monitor.server_error_ratio
}
```

Đọc plan để xác minh đây là address move và không có destroy/create ngoài ý định. Chỉ riêng việc đổi tên block không chứng minh Terraform hiểu bạn muốn giữ object cũ.

`moved` block cho Terraform biết mapping địa chỉ khi refactor, tránh diễn giải một thao tác đổi địa chỉ như xóa/tạo lại trong trường hợp phù hợp. [Tài liệu Refactor Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring).

Giữ mapping trong thời gian những states dùng phiên bản cấu hình cũ còn cần nâng cấp theo đường đó. Khi chuyển sang module hoặc `for_each`, lập mapping theo địa chỉ từng instance, không suy từ tên hiển thị giống nhau.

Một replacement thật có thể làm ID đổi, ảnh hưởng links/references và cách đội sử dụng object. Cần đọc field nào gây replacement và các hệ thống ngoài Terraform còn tham chiếu ID trước khi thực hiện.

## 13. Đưa quy trình vào CI với state và credentials được quản lý

Luồng đề xuất:

```text
Pull request
  → init với provider lock và backend đúng
  → fmt / validate
  → plan đúng môi trường
  → xem diff, đặc biệt delete/replace/query/target/routing
  → apply saved plan tương ứng theo quy trình của đội
  → plan xác minh và kiểm tra dữ liệu/đối tượng thật
```

Chạy init trước validate để provider và backend của job được xác định. Giữ các bước theo phụ thuộc của chúng và lưu kết quả cùng code revision được kiểm tra.

### 13.1. Inputs của plan và apply phải thuộc cùng môi trường

Giữ nhất quán code revision, lock file, backend/state, organization/site và var file. Saved plan không thể được coi là artifact dùng chung giữa `lab` và `prod` chỉ vì HCL giống nhau.

Tách states theo ranh giới owner/môi trường được đội chọn. Terraform workspace là một công cụ tổ chức state, không tự tạo ra đầy đủ cách ly credentials, quyền và quy trình review. Đừng đổi một biến `environment` trong cùng state rồi tưởng đang quản lý thêm môi trường thứ hai độc lập.

### 13.2. Credentials và plan/state artifacts

Secret injection cần giới hạn cho job và đúng môi trường. Chỉ job cần ghi mới được dùng quyền ghi theo mô hình của tổ chức; plan có thể cần đọc và validate qua API, nên xác định quyền theo thao tác thực tế.

`sensitive` giúp che giá trị khỏi một số output, không tự mã hóa hoặc loại nó khỏi state/plan. HashiCorp lưu ý state và saved plans có thể chứa thông tin nhạy cảm và phải được quản lý tương ứng. [Tài liệu quản lý sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Không upload full state hoặc plan JSON lên một artifact store công khai để tiện review. Giới hạn truy cập, thời gian giữ và logs theo nhu cầu. Source control chứa HCL/lock file không thay thế việc bảo vệ backend.

### 13.3. Một state chỉ có một lượt ghi tại một thời điểm

Dùng locking của backend và cơ chế concurrency của CI cho cùng state. Nếu lock còn tồn tại, tìm lượt chạy đang giữ nó trước khi làm gì khác; không tự chạy `-lock=false` để vượt qua.

State lock không ngăn người sửa object qua UI, vì vậy vẫn cần ownership và cách xử lý thay đổi khẩn cấp. Nếu apply thành công một phần, lượt tiếp theo cần đọc tình trạng mới thay vì dùng lại một artifact cũ không còn phù hợp.

## 14. Các lỗi thực hành thường gặp

| Hiện tượng | Điều cần xác minh |
| --- | --- |
| Init từ chối version constraint | Placeholder đã thay, version tồn tại, registry/network và CLI phù hợp |
| Validate báo field không được hỗ trợ | Provider đang khóa khác schema tài liệu đang đọc |
| Plan bị API từ chối query | Monitor type, cú pháp, modifier, threshold và scope |
| 401/403 hoặc lỗi đọc tài nguyên | Cơ chế xác thực, site/organization và quyền thực tế |
| Apply tạo bản sao object có sẵn | Object chưa import, state/address/ownership không đúng |
| Sau apply plan luôn đổi cùng một field | Defaults/normalization, provider version hoặc field do hệ thống khác quản lý |
| Dashboard xanh nhưng monitor báo lỗi | Unit, aggregation, scope và cửa sổ của hai phép tính |
| SLO không có dữ liệu | Metric contract, good/total, time range, coverage và data availability |
| Rename dẫn tới destroy/create | Mapping `moved` hoặc địa chỉ/ID chưa đúng |
| Xóa monitor bị chặn bởi dependency | References trong/ngoài state và kế hoạch tháo liên kết |

Không tắt validate hoặc force delete như phản xạ đầu tiên. Giữ lỗi cụ thể cùng resource address, ID và version để xác định đúng chỗ cần sửa.

Khi plan bất ngờ muốn xóa nhiều objects, dừng dependent apply và kiểm tra đang ở đúng thư mục, backend, workspace, var file và code revision. Một lỗi context có thể có tác động rộng dù diff của file vừa sửa rất nhỏ.

## 15. Nghiệm thu và dọn tài nguyên lab

### 15.1. Tiêu chí hoàn thành của người học

| Nội dung | Đạt khi |
| --- | --- |
| Hợp đồng dữ liệu | Giải thích được good/bad/total, units và boundaries |
| Cấu hình | Bốn objects có scope nhất quán, query/threshold/target đúng |
| Phiên bản | Provider cụ thể và lock file được ghi nhận |
| State | Biết backend/state sở hữu IDs nào, không có hai chủ quản lý |
| Plan/apply | Có saved plan được đọc, apply đúng và kiểm tra lại |
| Hành vi | Phân biệt ratio/count, warning/alert/recovery và no data |
| Drift | Phát hiện thay đổi UI và đưa quyết định về code |
| Tiếp quản/refactor | Hiểu khi dùng import, khi dùng moved, kiểm tra IDs trước/sau |
| Credentials | Không đưa secrets/state/plan nhạy cảm vào nơi chia sẻ không phù hợp |

Mẫu bàn giao ngắn:

```text
Organization/site và môi trường:
Code revision / Terraform / provider / lock file:
Backend/state owner:
Dashboard ID, monitor IDs và SLO ID:
Metric contract, mục tiêu và các giới hạn:
Plan/apply đã thực hiện, thời điểm và kết quả:
Khoảng dữ liệu đã đối chiếu, timezone:
Drift/import/move đã thử và bằng chứng:
Các phần chưa kiểm tra:
Quyết định giữ hoặc dọn resources lab:
```

### 15.2. Dọn qua kế hoạch destroy có phạm vi rõ

Nếu đây là state riêng chỉ chứa tài nguyên lab và không còn người sử dụng, tạo kế hoạch dọn:

```shell
terraform plan -destroy -var-file=lab.tfvars -out=destroy.tfplan
terraform show -no-color destroy.tfplan
```

Kiểm tra đúng IDs, dependencies và tác động tới những đối tượng bên ngoài state. Khi đã thống nhất dọn đúng phạm vi, thực hiện kế hoạch đó:

```shell
terraform apply destroy.tfplan
```

Nếu một tài nguyên đang được dashboard, SLO, monitor khác hoặc quy trình vận hành tham chiếu, giải quyết quan hệ đó theo owner trước. Không bật force delete chỉ để bước dọn lab hoàn tất.

### 15.3. Xóa khỏi state khác với xóa object

`terraform state rm` bỏ binding khỏi state và để remote object tiếp tục tồn tại; nếu cấu hình vẫn còn, lần plan sau có thể dự kiến tạo object khác. [Tài liệu terraform state rm](https://developer.hashicorp.com/terraform/cli/commands/state/rm).

Vì thế, không dùng thao tác này như một cách dọn dashboard/monitor/SLO. Bàn giao ra khỏi Terraform cũng cần quy trình ownership và cấu hình tương ứng, khác với kế hoạch destroy.

Kết quả có giá trị của bài là một cấu hình có thể xem xét, áp dụng và đối chiếu với objects thật, cùng khả năng giải thích vì sao mỗi query và ngưỡng tồn tại. Quản lý bằng Terraform giữ được ý định vận hành khi dashboard, monitors và SLO cùng thay đổi theo hệ thống.