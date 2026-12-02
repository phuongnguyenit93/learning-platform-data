# Tránh dùng timestamp hoặc giá trị không ổn định gây thay đổi liên tục

## Vì sao một giá trị không ổn định tạo ra thay đổi liên tục?

Terraform so sánh cấu hình mong muốn với state và dữ liệu mà provider đọc được từ hệ thống đích. Khi một thuộc tính trong cấu hình nhận giá trị khác nhau ở mỗi lần đánh giá, Terraform có thể liên tục đề xuất cập nhật hoặc thay thế resource dù mục tiêu hạ tầng không thực sự thay đổi. Hiện tượng này thường được gọi là perpetual diff hoặc noisy plan.

Ví dụ phổ biến là gắn `timestamp()` vào tag của một instance, dùng `uuid()` làm tên resource, tạo `keepers` từ thời điểm hiện tại hoặc lấy dữ liệu từ một chương trình ngoài có đầu ra thay đổi ở mỗi lần chạy. Mỗi lần plan, giá trị mới lại khác giá trị đang lưu trong state, khiến plan luôn có thay đổi. Nếu thuộc tính đó buộc resource replacement, một biểu thức tưởng như chỉ để ghi nhận thời gian có thể gây thay thế máy, database hoặc tài nguyên quan trọng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cấu hình nên mô tả trạng thái mong muốn ổn định. Một thay đổi chỉ nên xuất hiện khi có thay đổi có chủ đích trong input, dependency, phiên bản hoặc trạng thái thực tế. Timestamp, UUID, dữ liệu API và giá trị ngẫu nhiên vẫn có chỗ dùng phù hợp, nhưng cần xác định rõ chúng là dữ liệu một lần, dữ liệu có chu kỳ, hay dữ liệu cần thay đổi theo mỗi lần triển khai.

## Nhận diện perpetual diff trong plan

Một dấu hiệu điển hình là cùng một thuộc tính bị cập nhật ở mọi lần chạy:

```text
  # aws_instance.api will be updated in-place
  ~ resource "aws_instance" "api" {
      ~ tags = {
          ~ "LastPlannedAt" = "2026-11-29T08:00:00Z" -> (known after apply)
        }
    }
```

Nếu không có thay đổi input nào liên quan mà plan vẫn đề xuất cùng một cập nhật, hãy kiểm tra:

- Giá trị có được tạo từ `timestamp()`, `uuid()` hoặc hàm ngẫu nhiên mỗi lần đánh giá không?
- `for_each` hoặc `count` có phụ thuộc vào thứ tự không ổn định không?
- Một external data source có trả thêm timestamp, random token hoặc dữ liệu thay đổi theo thời điểm không?
- Provider có chuẩn hóa giá trị khác với cách cấu hình biểu diễn không?
- API có tự thêm default hoặc thay đổi thuộc tính computed không?
- Một resource khác hoặc hệ thống ngoài Terraform có liên tục ghi đè thuộc tính không?
- Version provider hoặc module có thay đổi schema/default giữa các lần chạy không?

Đừng chỉ nhìn dòng tổng kết “Plan: 0 to add, 1 to change”. Hãy xem resource address, thuộc tính cụ thể, giá trị trước/sau và action. Phân biệt cập nhật in-place với replacement vì mức độ ảnh hưởng rất khác nhau.

## Timestamp và các hàm thời gian của Terraform

### `timestamp()` không phải giá trị cấu hình ổn định

`timestamp()` trả về thời điểm hiện tại theo UTC. Vì thời điểm thay đổi theo mỗi lần đánh giá, dùng nó trực tiếp trong thuộc tính được lưu vào state thường làm thuộc tính đó thay đổi ở các lần plan tiếp theo.

Ví dụ dễ gây perpetual diff:

```hcl
resource "aws_instance" "api" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name          = "orders-api"
    LastEvaluated = timestamp()
  }
}
```

Tag `LastEvaluated` thay đổi theo thời điểm Terraform đánh giá cấu hình. Terraform sẽ tiếp tục đề xuất cập nhật tag dù AMI, instance type và workload không đổi. Nếu mục đích chỉ là ghi nhận lần chạy pipeline, hãy lưu timestamp trong metadata của CI/CD hoặc hệ thống audit thay vì đưa nó vào thuộc tính resource cần giữ ổn định.

### `plantimestamp()` chỉ ổn định trong phạm vi một plan

`plantimestamp()` trả về thời điểm tạo plan hiện tại. Nó hữu ích khi một policy hoặc biểu thức cần biết thời điểm plan, nhưng giá trị sẽ khác ở một plan mới. Vì vậy, thay `timestamp()` bằng `plantimestamp()` không giải quyết perpetual diff nếu kết quả vẫn được ghi vào thuộc tính resource tồn tại lâu dài.

```hcl
locals {
  plan_created_at = plantimestamp()
}
```

Có thể dùng giá trị này cho chẩn đoán hoặc policy evaluation trong phạm vi run nếu không đưa nó vào resource argument cần ổn định. Đối với audit triển khai, CI metadata thường là nơi phù hợp hơn vì nó gắn được timestamp với commit, run ID, actor và kết quả job.

### Khi nào nên dùng resource thời gian?

Nếu cần lưu một mốc thời gian được tạo một lần và giữ ổn định trong state, provider `hashicorp/time` có resource `time_static`. Nếu cần thay đổi có chủ đích theo chu kỳ, `time_rotating` có thể phù hợp. Đây là resource có lifecycle và state riêng; không tương đương với việc gọi hàm thời gian trong mỗi plan.

Ví dụ dùng `time_static` để ghi nhận thời điểm tạo một nhóm cấu hình:

```hcl
terraform {
  required_providers {
    time = {
      source  = "hashicorp/time"
      version = "~> 0.13"
    }
  }
}

resource "time_static" "created" {}

resource "aws_ssm_parameter" "provisioned_at" {
  name  = "/orders/${var.environment}/provisioned-at"
  type  = "String"
  value = time_static.created.rfc3339
}
```

Mốc thời gian được lưu trong state của `time_static` và không tự đổi ở mỗi plan. Nếu resource `time_static` bị thay thế hoặc bị xóa khỏi state rồi tạo lại, mốc thời gian có thể thay đổi. Hãy cân nhắc liệu thời điểm này có thực sự cần lưu trong hệ thống đích hay chỉ cần nằm trong audit log.

Với `time_rotating`, thay đổi theo chu kỳ là hành vi được thiết kế. Ví dụ, một resource phụ thuộc vào mốc rotation có thể được thay mới mỗi 30 ngày. Cần xác định trước tác động replacement, thời điểm rollover, cửa sổ bảo trì và cách xử lý khi pipeline không chạy đúng thời điểm.

## UUID và giá trị ngẫu nhiên

### Tránh gọi `uuid()` cho thuộc tính persistent

Hàm `uuid()` tạo UUID mới khi được đánh giá. Dùng trực tiếp trong tên hoặc tag resource có thể làm giá trị thay đổi ở mỗi lần plan.

```hcl
# Không nên: tên thay đổi theo mỗi lần đánh giá.
resource "aws_s3_bucket" "artifact" {
  bucket = "orders-${uuid()}"
}
```

Tên bucket là định danh lâu dài. Thay đổi liên tục không chỉ gây diff mà còn có thể buộc Terraform tạo resource mới, để lại bucket cũ hoặc gặp xung đột tên. Nếu cần định danh ngẫu nhiên một lần, hãy dùng resource của random provider để giá trị được lưu trong state.

### Dùng random provider với keepers ổn định

Ví dụ `random_id` tạo hậu tố ngẫu nhiên và giữ nguyên cho tới khi resource random bị thay thế:

```hcl
terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

resource "random_id" "bucket_suffix" {
  byte_length = 4

  keepers = {
    application = var.application
    environment = var.environment
  }
}

resource "aws_s3_bucket" "artifact" {
  bucket = "${var.application}-${var.environment}-${random_id.bucket_suffix.hex}"
}
```

`keepers` chỉ nên chứa input thể hiện quyết định thay đổi định danh. Khi `application` hoặc `environment` thay đổi, random resource được thay thế và hậu tố mới được tạo. Không đưa `timestamp()` hoặc giá trị biến động vào `keepers`, nếu không random resource sẽ bị thay thế ở mọi lần plan.

### Phân biệt random một lần với random theo chu kỳ

| Nhu cầu | Cách phù hợp | Điều cần kiểm soát |
|---|---|---|
| Hậu tố ngẫu nhiên cho resource tồn tại lâu dài | `random_id`, `random_string` hoặc resource random phù hợp | State phải được giữ; không thay `keepers` liên tục |
| Mật khẩu được tạo và quản lý trong Terraform | Random resource chuyên dụng nếu chính sách cho phép | Secret state, rotation và quyền truy cập |
| Token thay đổi theo từng request | Sinh ở ứng dụng/runtime hoặc hệ thống cấp token | Không đưa token ephemeral vào resource argument persistent |
| ID thay đổi theo chu kỳ | Rotation resource hoặc quy trình rotation chuyên biệt | Tác động thay thế, overlap và rollback |
| UUID cố định do caller quyết định | Input variable hoặc dữ liệu từ hệ thống source of truth | Caller phải giữ giá trị ổn định giữa các lần chạy |

Random provider lưu kết quả trong state; điều này giúp giá trị ổn định giữa các lần plan, nhưng cũng có nghĩa dữ liệu nhạy cảm có thể nằm trong state. Chọn resource random theo mục đích, bảo vệ backend và không xem random provider như secret manager.

## Dùng identity ổn định cho `for_each` và `count`

Giá trị không ổn định không chỉ đến từ timestamp hoặc UUID. Một danh sách thay đổi thứ tự cũng có thể làm Terraform hiểu nhầm resource nào tương ứng với địa chỉ nào.

### `count` gắn identity với chỉ số

Khi dùng `count`, địa chỉ resource chứa chỉ số như `aws_instance.node[0]`, `aws_instance.node[1]`. Nếu danh sách đầu vào bị chèn hoặc xóa phần tử ở giữa, các chỉ số phía sau dịch chuyển. Terraform có thể đề xuất thay đổi hoặc thay thế resource không đúng với ý định của người vận hành.

```hcl
variable "node_names" {
  type = list(string)
}

resource "aws_instance" "node" {
  count         = length(var.node_names)
  ami           = var.ami_id
  instance_type = var.instance_type
  tags = {
    Name = var.node_names[count.index]
  }
}
```

Với danh sách `web-a`, `web-b`, `web-c`, xóa `web-b` sẽ làm `web-c` chuyển từ index 2 về index 1. Nếu resource có thuộc tính khác nhau hoặc provider không thể cập nhật in-place, plan có thể gây replacement ngoài dự kiến.

### Dùng `for_each` với key ổn định

Nếu mỗi phần tử có định danh riêng, dùng map với key ổn định:

```hcl
variable "nodes" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "node" {
  for_each = var.nodes

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name = each.key
  }
}
```

Địa chỉ `aws_instance.node["web-a"]` gắn với key `web-a`, không phụ thuộc vị trí trong danh sách. Thêm hoặc xóa key chỉ tác động tới instance tương ứng nếu các key còn lại giữ nguyên.

Không tạo key từ `uuid()` hoặc timestamp. Key phải đến từ định danh nghiệp vụ ổn định như tên service, mã subnet, application ID hoặc tên workload đã được chuẩn hóa. Đổi key vẫn là đổi địa chỉ Terraform và có thể cần `moved` block hoặc `terraform state mv` để tránh tạo mới/xóa nhầm.

### Không dựa vào thứ tự của set

Set không có semantics về thứ tự như list. Khi thứ tự không mang ý nghĩa, hãy dùng set hoặc chuẩn hóa list bằng `sort()` trước khi tạo nội dung cần deterministic. Nếu mỗi phần tử cần identity riêng, map keyed by stable ID thường dễ hiểu hơn việc chuyển set thành list rồi dùng index.

```hcl
locals {
  normalized_subnets = sort(tolist(toset(var.subnet_ids)))
}
```

Chỉ loại bỏ trùng lặp hoặc sắp xếp khi thứ tự không phải dữ liệu nghiệp vụ. Nếu thứ tự có ý nghĩa, hãy giữ list và mô tả rõ quy tắc thứ tự thay vì sort làm thay đổi semantics.

## Chuẩn hóa dữ liệu trước khi so sánh hoặc tạo hash

API, file cấu hình và module caller có thể biểu diễn cùng một giá trị theo nhiều cách: chữ hoa/chữ thường, khoảng trắng đầu/cuối, thứ tự phần tử hoặc phần tử trùng lặp. Nếu các khác biệt không mang ý nghĩa nhưng được đưa thẳng vào resource argument, Terraform có thể thấy diff không cần thiết.

Có thể chuẩn hóa dữ liệu ở locals:

```hcl
variable "allowed_cidrs" {
  type = list(string)
}

variable "application_name" {
  type = string
}

locals {
  normalized_application = lower(trimspace(var.application_name))
  normalized_cidrs = sort(distinct([
    for cidr in var.allowed_cidrs : trimspace(cidr)
  ]))
}
```

`lower` và `trimspace` chuẩn hóa chuỗi; `distinct` loại bỏ phần tử trùng; `sort` tạo thứ tự nhất quán. Trước khi chuẩn hóa, cần xác định quy tắc đó có hợp lệ với miền dữ liệu không. Ví dụ, không tự chuyển chữ hoa/thường nếu hệ thống đích phân biệt case hoặc không loại bỏ duplicate nếu duplicate mang ý nghĩa.

### Hash từ cấu hình chuẩn hóa

Nếu cần hash một cấu hình để phát hiện thay đổi thực sự, hãy hash biểu diễn đã chuẩn hóa thay vì nối chuỗi tùy ý:

```hcl
locals {
  rendered_config = jsonencode({
    application = local.normalized_application
    cidrs       = local.normalized_cidrs
  })

  config_digest = sha256(local.rendered_config)
}
```

Hash chỉ ổn định nếu dữ liệu đầu vào và cách chuẩn hóa ổn định. Không thêm timestamp hoặc random nonce vào object trước khi hash. Nếu cần trigger một hành động khi cấu hình thay đổi, hash nội dung cấu hình đã chuẩn hóa thường phù hợp hơn việc trigger theo thời điểm.

## Tránh external data source trả dữ liệu biến động

External data source cho phép gọi chương trình bên ngoài để trả JSON cho Terraform. Đây là điểm tích hợp hữu ích nhưng cũng dễ tạo perpetual diff nếu chương trình trả timestamp hiện tại, random ID hoặc dữ liệu thay đổi ở mỗi lần chạy dù input không đổi.

Ví dụ chương trình không ổn định:

```json
{
  "application": "orders",
  "checked_at": "2026-11-30T09:00:00Z",
  "nonce": "new-value-every-run"
}
```

Nếu output này được dùng trong resource argument hoặc trigger, Terraform sẽ thấy thay đổi ở mỗi lần đọc. Chỉ trả về dữ liệu có ý nghĩa với cấu hình mong muốn; giữ metadata quan sát như thời điểm kiểm tra ở log của chương trình hoặc hệ thống monitoring.

Khi dùng external data source:

- Input nên xác định rõ và ổn định.
- Chương trình nên idempotent, không tạo side effect trong lúc Terraform refresh.
- Output JSON nên có schema rõ và chỉ chứa trường cần dùng.
- Không trả về timestamp, random value hoặc dữ liệu không liên quan nếu downstream không cần.
- Nếu dữ liệu remote thay đổi theo thời gian, xác định rõ đó là desired input hay thông tin quan sát.
- Không dùng external data source để thực hiện thao tác provisioning; dùng resource/provider phù hợp cho hành động có lifecycle.

Nếu dữ liệu bên ngoài thật sự phải được đồng bộ thường xuyên, perpetual diff có thể phản ánh thay đổi thực. Khi đó, cần đặt lịch và owner cho quá trình reconcile thay vì che dấu diff.

## Hiểu provider computed fields và giá trị được chuẩn hóa

Không phải mọi thuộc tính xuất hiện trong state đều do cấu hình HCL điều khiển. Provider có thể đánh dấu một thuộc tính là `Computed`, `Optional`, `Required` hoặc kết hợp `Optional` và `Computed`. API cũng có thể trả về giá trị canonical khác với chuỗi đầu vào.

Ví dụ:

- Resource ID hoặc ARN do API cấp.
- Timestamp tạo resource do cloud trả về.
- DNS name hoặc endpoint do provider đọc sau khi tạo.
- Default protocol, region, status hoặc thuộc tính được API chuẩn hóa.
- Danh sách được API trả về theo thứ tự khác với input.

Không cố gán giá trị do provider quản lý chỉ để làm plan “đẹp”. Hãy đọc schema và tài liệu của provider version đang pin, phân biệt argument do người dùng cấu hình với attribute chỉ đọc. Nếu provider normalize giá trị, xác định cách biểu diễn canonical được hỗ trợ và kiểm tra có phải bug provider hay không.

Provider version có thể thay đổi cách normalize, default hoặc tính diff. Pin version trong `required_providers`, commit `.terraform.lock.hcl` và review thay đổi provider như một dependency upgrade. Không tự động nâng provider trong cùng thay đổi với một refactor lớn nếu chưa tách được nguyên nhân diff.

## Dùng `ignore_changes` đúng phạm vi

`lifecycle.ignore_changes` có thể phù hợp khi một thuộc tính được một hệ thống khác quản lý sau khi Terraform tạo resource. Ví dụ, một autoscaler bên ngoài điều chỉnh số lượng instance hoặc một agent cập nhật trường metadata được tổ chức giao cho hệ thống đó.

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "orders-asg"
  min_size            = 2
  max_size            = 8
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Trong ví dụ, autoscaling policy có thể điều chỉnh `desired_capacity`; Terraform không liên tục đưa giá trị này về con số cấu hình ban đầu. Tuy nhiên, `min_size`, `max_size` và các thuộc tính khác vẫn được Terraform quản lý.

Không dùng `ignore_changes` để che perpetual diff chưa hiểu nguyên nhân. Nó có thể khiến Terraform bỏ qua drift thật, bao gồm thay đổi bảo mật hoặc cấu hình cần được kiểm soát. Tránh `ignore_changes = all` trừ trường hợp ownership của resource đã được thiết kế rất đặc biệt và được review kỹ; với hầu hết module, nó làm mất giá trị quản lý desired state.

Khi dùng ignore_changes, ghi rõ:

- Thuộc tính nào được bàn giao cho hệ thống ngoài Terraform.
- Hệ thống nào là owner thực sự.
- Cách kiểm tra giá trị và phát hiện drift nguy hiểm.
- Điều kiện để đưa thuộc tính trở lại quyền quản lý Terraform.
- Ai chịu trách nhiệm khi hệ thống ngoài ghi giá trị sai.

## Tránh trigger resource theo timestamp

Một pattern cũ là dùng `null_resource` với `triggers` để chạy provisioner mỗi lần một giá trị thay đổi. Nếu trigger là timestamp, resource sẽ bị thay thế mỗi lần plan.

```hcl
# Không nên: timestamp thay đổi khiến null_resource luôn replace.
resource "null_resource" "configure" {
  triggers = {
    run_at = timestamp()
  }

  provisioner "local-exec" {
    command = "echo configure"
  }
}
```

Nếu mục đích là chạy lại khi nội dung cấu hình thay đổi, hãy trigger theo digest của nội dung đã chuẩn hóa hoặc dùng `terraform_data` để mô hình hóa input/replacement rõ ràng. `terraform_data` là resource tích hợp từ Terraform 1.4 và không cần provider ngoài:

```hcl
locals {
  bootstrap_config = jsonencode({
    app_name    = var.app_name
    environment = var.environment
    port        = var.listen_port
  })
}

resource "terraform_data" "bootstrap_revision" {
  input = local.bootstrap_config

  triggers_replace = [sha256(local.bootstrap_config)]
}
```

Resource này thay đổi khi nội dung cấu hình thay đổi, không phải theo thời gian. Nếu cần chạy lệnh ngoài, cân nhắc việc provisioner có idempotent không, có thể chạy lại an toàn không và có nên thay bằng cloud-init, image baking, configuration management hoặc một deployment system chuyên dụng.

Provisioner không phải cơ chế quản lý cấu hình ưu tiên trong Terraform. Dùng nó chỉ khi không có giải pháp khai báo phù hợp và có kế hoạch xử lý retry, partial failure, credentials và logging.

## Phân biệt giá trị quan sát với desired state

Một nguyên tắc quan trọng là không đưa mọi thông tin quan sát vào cấu hình resource.

| Loại dữ liệu | Ví dụ | Nơi phù hợp |
|---|---|---|
| Desired state | Instance type, subnet, encryption, replica count do module quản lý | Terraform resource argument |
| Identity ổn định | Application ID, environment, resource key | Input variable hoặc source of truth |
| One-time creation metadata | Thời điểm tạo một lần cần lưu | `time_static` hoặc metadata được quản lý rõ |
| Run metadata | Commit SHA, pipeline ID, plan time, actor | CI/CD log, artifact manifest, audit system |
| Runtime observation | CPU, health, last seen, request count | Monitoring/observability system |
| Rotating value | Credential rotation date, certificate renewal generation | Rotation workflow/resource có chu kỳ được định nghĩa |
| Provider-computed attribute | ARN, endpoint, creation timestamp từ API | Read từ state/output, không tự gán nếu là computed |

Khi cần gắn metadata triển khai vào resource, chọn những trường thay đổi khi có một deployment mới thực sự, ví dụ `ReleaseVersion` hoặc `CommitSHA`, và chỉ cập nhật khi phiên bản release đổi. Không gắn `LastPlanAt` hoặc `LastPipelineRunAt` nếu mục đích chỉ là audit; những trường này làm resource thay đổi theo từng lần chạy không có thay đổi hạ tầng.

## Quy trình điều tra và sửa perpetual diff

Khi plan lặp lại cùng một thay đổi, làm theo trình tự:

1. Chọn một resource address và thuộc tính cụ thể đang thay đổi.
2. So sánh giá trị cấu hình, state và giá trị provider đọc được.
3. Xác định nguồn giá trị: input, local, function, random resource, data source, provider default hay hệ thống ngoài.
4. Kiểm tra biểu thức có phụ thuộc thời gian, random value, thứ tự collection hoặc dữ liệu remote biến động không.
5. Xác định thuộc tính có buộc replacement hay không và tác động vận hành.
6. Chọn giải pháp: input ổn định, resource lưu giá trị một lần, key ổn định, canonicalization hoặc phân tách metadata quan sát.
7. Chỉ dùng `ignore_changes` nếu ownership của thuộc tính thực sự được bàn giao cho hệ thống khác.
8. Tạo plan mới và xác nhận diff chỉ còn những thay đổi có chủ đích.
9. Ghi lại nguyên nhân và quy tắc thiết kế để tránh tái diễn ở module khác.

Không sửa state bằng tay để ép plan hết diff. State cần phản ánh binding và thuộc tính đã được provider quản lý; thay đổi state không giải quyết nguyên nhân biểu thức không ổn định trong cấu hình.

## Kiểm thử tính ổn định của cấu hình

Một module nên được kiểm tra qua nhiều lần plan với cùng input. Nếu không có thay đổi đầu vào hoặc remote drift, lần plan tiếp theo nên không đề xuất thay đổi ngoài dự kiến.

Các kiểm tra hữu ích:

- Chạy plan hai lần với cùng input và cùng state; so sánh resource actions.
- Thay đổi một input nghiệp vụ để xác nhận chỉ resource liên quan thay đổi.
- Đảo thứ tự danh sách input để kiểm tra identity có phụ thuộc index không.
- Thêm/xóa một key trong map `for_each` để xác nhận chỉ instance tương ứng bị tác động.
- Kiểm tra external data source với cùng input có trả cùng kết quả cần thiết không.
- Kiểm tra `keepers` chỉ đổi khi thuộc tính được thiết kế làm identity thay đổi.
- Kiểm tra provider upgrade riêng để phân biệt normalization diff với thay đổi cấu hình.
- Kiểm tra plan có replacement và đánh giá rõ downtime/data loss trước apply.

Không nên assert timestamp phải bằng một giá trị cố định trong test vì thời gian thay đổi theo lần chạy. Nếu test cần xác nhận một timestamp được lưu một lần, hãy kiểm tra format hoặc quan hệ thời gian phù hợp, đồng thời xác minh giá trị không bị thay đổi khi plan lặp lại trong cùng state.

## Ví dụ tổng hợp: cấu hình stable cho nhiều worker

```hcl
variable "workers" {
  description = "Worker được định danh bằng key ổn định."
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}

variable "application" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  normalized_application = lower(trimspace(var.application))

  worker_config_digest = sha256(jsonencode({
    application = local.normalized_application
    environment = var.environment
    workers     = var.workers
  }))
}

resource "terraform_data" "worker_config" {
  input = local.worker_config_digest
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = {
    Name        = "${local.normalized_application}-${each.key}"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Ở đây, worker identity đến từ map key; tên application được chuẩn hóa; digest chỉ phụ thuộc dữ liệu cấu hình; không có timestamp hoặc random nonce được tạo ở mỗi plan. `terraform_data` lưu digest để có thể được tham chiếu hoặc dùng trong dependency logic nếu cần. Nếu chỉ cần tính digest để so sánh trong biểu thức, local là đủ; không cần tạo resource chỉ để lưu một giá trị không có lifecycle độc lập.

Trong dự án thực tế, cần validate map key và các trường object, xác minh subnet tồn tại trong đúng network, đồng thời review plan để biết thay đổi instance type/subnet có buộc replacement hay không. Một cấu hình ổn định không đồng nghĩa mọi thay đổi đều an toàn; nó chỉ bảo đảm thay đổi xuất hiện vì input hoặc trạng thái đích thực sự đổi.

## Những lỗi thường gặp

**Dùng `timestamp()` trong tag hoặc tên resource.** Mỗi lần đánh giá tạo giá trị mới. Đưa thời điểm chạy vào CI/audit metadata hoặc dùng `time_static` nếu thật sự cần mốc tạo một lần.

**Thay `timestamp()` bằng `plantimestamp()` nhưng vẫn lưu vào resource.** Giá trị chỉ ổn định trong một plan, đổi ở plan tiếp theo và vẫn tạo perpetual diff. Dùng cho policy/run metadata, không dùng làm desired state lâu dài.

**Đưa timestamp vào `keepers`.** Random resource bị thay thế theo mỗi lần plan. Chỉ dùng keepers phản ánh thay đổi nghiệp vụ có chủ đích.

**Tạo resource address từ list index không ổn định.** Chèn/xóa phần tử có thể làm index dịch chuyển. Dùng `for_each` với key nghiệp vụ ổn định.

**Dùng UUID mới cho tên resource mỗi lần chạy.** Tên và identity thay đổi, có thể gây replacement hoặc resource rác. Dùng input ổn định hoặc random resource được lưu trong state.

**Dựa vào thứ tự của set.** Set không bảo đảm semantics thứ tự như list. Dùng map keyed by stable ID hoặc sort khi thứ tự không mang ý nghĩa.

**External data source trả thời điểm kiểm tra.** Output thay đổi dù dữ liệu cấu hình không đổi. Tách telemetry khỏi output được dùng làm resource argument.

**Bật `ignore_changes` để che mọi diff.** Có thể bỏ qua drift thật và thay đổi bảo mật. Chỉ ignore thuộc tính có owner ngoài Terraform và có quy trình giám sát.

**Gán thuộc tính computed của provider.** Terraform/provider có thể chuẩn hóa hoặc chỉ đọc thuộc tính đó. Kiểm tra schema, version và canonical value trước khi sửa cấu hình.

**Dùng provisioner với trigger timestamp.** Lệnh chạy lại mỗi lần và có thể tạo side effect. Trigger theo digest ổn định hoặc chọn cơ chế provisioning chuyên dụng.

## Checklist review giá trị ổn định

| Hạng mục | Điều kiện đạt |
|---|---|
| Time functions | Không lưu `timestamp()` hoặc `plantimestamp()` vào thuộc tính persistent nếu không có mục đích rotation rõ |
| Random values | Giá trị random được lưu bằng resource phù hợp; keepers chỉ chứa input ổn định |
| Resource identity | `for_each` dùng key nghiệp vụ ổn định; không phụ thuộc UUID hoặc list position thay đổi |
| Collections | Set/list/map được dùng đúng semantics; sort chỉ khi thứ tự không có ý nghĩa |
| Canonicalization | Chuỗi, map và list được chuẩn hóa theo quy tắc phù hợp với hệ thống đích |
| External data | Input/output có schema rõ, idempotent và không trả metadata biến động không cần thiết |
| Provider fields | Phân biệt argument với computed attribute; provider version được pin và review |
| Ignore changes | Chỉ ignore thuộc tính được hệ thống khác sở hữu, có owner và cách phát hiện drift |
| Triggers | Trigger theo nội dung cấu hình đã chuẩn hóa, không theo timestamp mỗi lần chạy |
| Lifecycle | Plan được kiểm tra để phát hiện replacement, downtime và nguy cơ mất dữ liệu |
| Testing | Cùng input/state tạo plan ổn định; thay đổi input chỉ tác động resource dự kiến |
| Observability | Run timestamp và runtime metrics được lưu ở log/monitoring/audit phù hợp |

## Kết luận

Terraform cần các giá trị cấu hình ổn định để plan phản ánh thay đổi hạ tầng có chủ đích. Tránh đưa `timestamp()`, `plantimestamp()`, UUID mới hoặc dữ liệu external biến động vào thuộc tính persistent và trigger. Khi cần giá trị ngẫu nhiên hoặc thời gian một lần, dùng resource có state như random provider hoặc `time_static`; khi cần rotation, mô hình hóa chu kỳ và tác động lifecycle rõ ràng. Dùng `for_each` với key ổn định, chuẩn hóa collection và chuỗi theo semantics, phân biệt provider-computed fields với input, và chỉ dùng `ignore_changes` khi ownership đã được bàn giao thật sự. Cuối cùng, kiểm tra nhiều lần plan với cùng input để phát hiện perpetual diff trước khi apply. Nhờ đó, Terraform plan dễ review hơn, tránh replacement ngoài ý muốn và giữ được desired state nhất quán.
