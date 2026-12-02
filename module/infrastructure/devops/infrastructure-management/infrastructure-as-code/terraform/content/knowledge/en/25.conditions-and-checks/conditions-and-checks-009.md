# Tránh kiểm tra trùng lặp hoặc tạo phụ thuộc không cần thiết

Terraform cung cấp nhiều lớp điều kiện và kiểm tra: variable validation, precondition, postcondition, check block, test và policy trong CI. Chúng có mục đích khác nhau. Nếu đặt cùng một quy tắc ở nhiều nơi, thông báo lỗi dễ mâu thuẫn và người vận hành khó biết đâu là nguồn chuẩn. Nếu dùng `depends_on` để ép thứ tự trong khi tham chiếu HCL đã thể hiện quan hệ, dependency graph có thể trở nên rộng và bảo thủ hơn cần thiết.

Thiết kế tốt bắt đầu bằng việc xác định điều gì cần được kiểm tra, kiểm tra ở thời điểm nào và hệ thống nào chịu trách nhiệm. Mỗi invariant nên có một nơi kiểm tra phù hợp; dependency nên được thể hiện bằng luồng dữ liệu thực tế để Terraform tự xây dựng đồ thị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt variable validation, precondition, postcondition và check block.
- Chọn lớp kiểm tra dựa trên dữ liệu đầu vào, giả định trước hành động, kết quả provider hoặc tình trạng vận hành.
- Tránh lặp cùng một invariant trong nhiều lớp mà không có lý do.
- Hiểu điều kiện có giá trị unknown và thời điểm Terraform có thể đánh giá assertion.
- Phân biệt assertion chặn thao tác với check assertion chỉ phát cảnh báo.
- Nhận biết tham chiếu HCL nào đã tạo implicit dependency.
- Dùng `depends_on` chỉ khi có dependency thực sự nhưng không thể biểu đạt bằng tham chiếu.
- Tránh dependency quá rộng ở cấp module và data source.
- Tổ chức locals, outputs và module inputs để tái sử dụng dữ liệu thay vì lặp truy vấn hoặc kiểm tra.
- Dùng `terraform graph`, plan và test để kiểm tra chất lượng dependency graph.

## 2. Vì sao kiểm tra trùng lặp và dependency dư thừa gây vấn đề?

### 2.1. Kiểm tra trùng lặp làm mờ nguồn chuẩn

Giả sử quy tắc `environment` chỉ nhận `dev`, `staging` hoặc `prod` được kiểm tra trong variable validation, precondition của nhiều resource và một check block. Khi quy tắc thay đổi, nhóm phải sửa nhiều nơi và có thể để sót một assertion cũ.

Các hậu quả thường gặp:

- Nhiều thông báo lỗi khác nhau cho cùng một input.
- Quy tắc ở một nơi được cập nhật nhưng nơi khác vẫn dùng giới hạn cũ.
- Plan/apply có thêm assertion không cần thiết.
- Người review khó xác định điều kiện nào là yêu cầu bắt buộc.
- Module bị ràng buộc với chi tiết triển khai thay vì contract rõ ràng.

### 2.2. Dependency dư thừa làm plan bảo thủ

Terraform tự suy ra dependency khi một biểu thức tham chiếu output hoặc thuộc tính của resource khác. Thêm `depends_on` cho mọi resource hoặc module có thể khiến Terraform phải chờ nhiều thành phần hơn, trì hoãn data source read và làm nhiều giá trị trở thành unknown cho đến apply.

Điều này có thể dẫn đến:

- Plan hiển thị nhiều giá trị `(known after apply)` hơn.
- Data source bị trì hoãn dù input đã có thể biết ở plan.
- Module consumer phụ thuộc vào toàn bộ module producer thay vì đúng output cần dùng.
- Dependency graph khó đọc và khó tìm vòng phụ thuộc.
- Các thay đổi độc lập bị tuần tự hóa không cần thiết.

### 2.3. Nguyên tắc thiết kế

Với mỗi điều kiện, trả lời ba câu hỏi: điều kiện kiểm tra dữ liệu nào, thời điểm nào dữ liệu có thể biết và khi thất bại cần dừng thao tác hay chỉ cảnh báo? Với mỗi dependency, hỏi giá trị nào của node trước thực sự được node sau sử dụng.

## 3. Chọn đúng lớp kiểm tra

| Cơ chế | Kiểm tra điều gì? | Thời điểm | Khi thất bại |
|---|---|---|---|
| Variable validation | Input có đúng kiểu, định dạng và miền giá trị không? | Khi Terraform đánh giá input | Dừng với lỗi validation |
| Preconditions | Giả định cần đúng trước khi tạo/cập nhật resource hoặc công bố output | Trước hành động liên quan | Dừng thao tác liên quan |
| Postconditions | Kết quả provider/resource sau khi đọc hoặc tạo có thỏa yêu cầu không? | Sau khi có kết quả | Báo lỗi và có thể chặn downstream |
| `check` block | Điều kiện vận hành hoặc quan sát cần theo dõi có đang đạt không? | Cuối plan/apply khi assertion có thể đánh giá | Cảnh báo; không tự chặn apply |
| `terraform test` | Cấu hình/module có đáp ứng các ca kiểm thử đã định nghĩa không? | Trong quy trình test | Test thất bại |
| Policy as code | Thay đổi có tuân thủ chính sách tổ chức không? | Trong CI hoặc workflow policy | Tùy enforcement policy |

Không dùng một lớp thay cho tất cả. Đặt assertion tại nơi có đủ dữ liệu và đúng semantics.

## 4. Variable validation: kiểm tra contract đầu vào

### 4.1. Dùng cho quy tắc thuộc input

Variable validation phù hợp với định dạng, miền giá trị, danh sách lựa chọn và cấu trúc của dữ liệu caller truyền vào.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_count" {
  description = "Số lượng instance"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count phải nằm trong khoảng 1 đến 20."
  }
}
```

Quy tắc được đặt ngay tại input, nên caller nhận thông báo gần nơi họ cung cấp dữ liệu.

### 4.2. Tránh lặp validation ở từng resource

Không cần lặp lại `contains(["dev", "staging", "prod"], var.environment)` trong precondition của từng resource nếu đó chỉ là quy tắc hợp lệ của input. Đặt một lần trong variable validation.

Resource precondition nên dành cho giả định gắn với hành động hoặc ngữ cảnh resource, ví dụ production bắt buộc bật logging trước khi tạo một nhóm tài nguyên.

### 4.3. Validation giữa nhiều input

Từ Terraform 1.9, variable validation có thể tham chiếu các object khác trong cấu hình, bao gồm input variables khác. Điều này cho phép kiểm tra quan hệ giữa hai input tại contract layer khi phù hợp.

```hcl
variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size phải lớn hơn hoặc bằng min_size."
  }
}
```

Với module hỗ trợ Terraform trước 1.9, không giả định cross-variable validation hoạt động. Có thể đặt điều kiện ở precondition của resource hoặc yêu cầu phiên bản CLI tối thiểu phù hợp. Khai báo `required_version` tương ứng trong module.

### 4.4. Không dùng validation để kiểm tra trạng thái remote

Variable validation không phải nơi phù hợp để xác nhận resource đã tồn tại, endpoint đang khỏe hay policy đã được áp dụng trên cloud. Những điều kiện đó cần data source, precondition/postcondition hoặc check phù hợp với dữ liệu provider.

## 5. Preconditions: kiểm tra giả định trước hành động

### 5.1. Khi nào dùng?

Precondition phù hợp khi một resource hoặc output chỉ hợp lệ nếu một giả định về ngữ cảnh được thỏa mãn. Assertion nằm gần hành động mà nó bảo vệ.

```hcl
variable "environment" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "Môi trường prod phải bật VPC flow logs."
    }
  }
}
```

Điều kiện này không lặp quy tắc định dạng `environment`; nó kiểm tra một yêu cầu triển khai cụ thể: nếu là production thì flow logs phải được bật.

Precondition ở đây chỉ kiểm tra input khai báo lựa chọn bật flow logs. Module vẫn phải dùng `var.enable_flow_logs` để cấu hình resource flow log tương ứng; assertion này tự nó không tạo flow log và cũng không chứng minh dịch vụ logging đã hoạt động.

### 5.2. Preconditions trong output

Output có thể dùng precondition để đảm bảo giá trị được công bố thỏa contract:

```hcl
output "application_endpoint" {
  value = aws_lb.application.dns_name

  precondition {
    condition     = var.publish_endpoint
    error_message = "Chỉ công bố endpoint khi publish_endpoint được bật."
  }
}
```

Điều kiện nằm tại output vì nó kiểm soát việc công bố giá trị. Nếu điều kiện thực sự là quy tắc của input, hãy đặt ở variable validation thay vì lặp lại ở output.

### 5.3. Precondition có thể phụ thuộc giá trị chưa biết

Một số giá trị chỉ được biết sau khi provider tạo resource hoặc đọc data source. Khi condition chưa thể tính ở plan, Terraform có thể trì hoãn đánh giá đến thời điểm giá trị được biết.

Đừng ép mọi assertion vào precondition chỉ vì muốn lỗi xuất hiện sớm. Chọn đúng lớp và hiểu rằng giá trị unknown có thể khiến kiểm tra được đánh giá muộn hơn.

## 6. Postconditions: kiểm tra kết quả sau provider

### 6.1. Kiểm tra thuộc tính được trả về

Postcondition phù hợp khi cần xác nhận resource hoặc data source trả về kết quả thỏa yêu cầu sau khi được đọc hoặc tạo.

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "tag:Approved"
    values = ["true"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "AMI được chọn phải dùng kiến trúc x86_64."
    }
  }
}
```

Assertion kiểm tra kết quả mà data source trả về. Nếu module chỉ cần kiểm tra input `architecture` do caller truyền vào, variable validation sẽ phù hợp hơn.

### 6.2. Postcondition có thể bảo vệ downstream

Khi postcondition của resource/data source thất bại, Terraform báo lỗi và không tiếp tục các thao tác downstream phụ thuộc vào kết quả không đạt yêu cầu.

Điều này phù hợp với invariant về kết quả thực tế, chẳng hạn image phải thuộc owner được phê duyệt hoặc endpoint được trả về phải thỏa một điều kiện bắt buộc.

### 6.3. Không lặp lại cùng một điều kiện ở precondition và postcondition

Precondition kiểm tra giả định trước hành động; postcondition kiểm tra kết quả sau hành động. Chỉ dùng cả hai nếu chúng thực sự là hai invariant khác nhau.

Ví dụ: precondition xác nhận input yêu cầu encryption được bật; postcondition xác nhận resource sau khi tạo thực sự trả về thuộc tính encryption phù hợp. Đây là hai lớp kiểm soát có mục tiêu khác nhau, không phải hai bản sao của cùng một biểu thức.

## 7. Check blocks: giám sát và cảnh báo

### 7.1. Check không phải hard gate

`check` block được giới thiệu từ Terraform 1.5. Nó chứa một hoặc nhiều `assert` để đánh giá điều kiện về trạng thái hoặc hoạt động của hệ thống. Nếu assertion thất bại, Terraform phát cảnh báo nhưng vẫn tiếp tục các thao tác plan/apply.

Vì vậy, check phù hợp với quan sát và health signal không nên tự chặn triển khai. Nếu vi phạm phải dừng tạo resource, dùng variable validation, precondition, postcondition hoặc policy enforcement thích hợp.

### 7.2. Ví dụ kiểm tra health endpoint

```hcl
check "application_health" {
  data "http" "health" {
    url = var.health_endpoint
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Application health endpoint không trả về HTTP 200."
  }
}
```

Ví dụ cần khai báo và cấu hình HTTP provider tương ứng. Check đánh giá endpoint như một tín hiệu vận hành; assertion thất bại tạo warning chứ không phải cơ chế authorization hoặc hard gate.

### 7.3. Không dùng check để lặp variable validation

Không cần một check block để lặp lại điều kiện `environment` chỉ nhận ba giá trị nếu variable validation đã xử lý. Check block nên đánh giá điều kiện có ý nghĩa ở thời điểm vận hành, ví dụ endpoint có phản hồi hay dịch vụ bên ngoài còn đáp ứng.

### 7.4. Check có thể tạo thêm truy vấn

Data block bên trong check có thể gọi provider/data source để lấy tín hiệu. Tránh tạo nhiều check trùng lặp cùng truy vấn một endpoint hoặc cùng đọc một resource nếu một lần lấy dữ liệu có thể được dùng lại.

Chỉ tạo check khi kết quả bổ sung thông tin vận hành. Nếu assertion không được ai theo dõi hoặc không dẫn đến hành động, check sẽ tăng thời gian và độ phức tạp mà không mang lại giá trị.

## 8. Dùng đúng lớp kiểm tra: một ví dụ tổng hợp

Giả sử module tạo VPC cho một ứng dụng. Có bốn yêu cầu:

1. `environment` phải là một trong ba giá trị được hỗ trợ.
2. Production phải bật flow logs.
3. CIDR VPC mà provider trả về phải khớp CIDR đã cấu hình.
4. Endpoint giám sát bên ngoài phải phản hồi HTTP 200.

Có thể đặt chúng ở các lớp khác nhau:

| Yêu cầu | Lớp phù hợp | Lý do |
|---|---|---|
| Environment thuộc tập giá trị cho phép | Variable validation | Quy tắc input |
| Production phải bật flow logs | Resource precondition | Giả định trước khi tạo resource |
| CIDR thực tế sau provider khớp cấu hình | Resource postcondition | Kiểm tra kết quả provider |
| Endpoint giám sát trả HTTP 200 | Check block | Health signal, chỉ cảnh báo |

Không cần lặp tất cả bốn điều kiện ở cả bốn lớp. Mỗi invariant có một vị trí chính phù hợp với thời điểm và dữ liệu cần thiết.

## 9. Phân biệt checks với test và policy

### 9.1. Terraform test

`terraform test` chạy các test case được mô tả trong file `.tftest.hcl`. Test phù hợp để kiểm tra module behavior, input hợp lệ/không hợp lệ, output và resource plan theo fixture.

```hcl
variable "environment" {
  type = string
}

output "environment" {
  value = var.environment
}

test {
  name = "valid_environment"

  run "accepts_staging" {
    command = plan

    variables {
      environment = "staging"
    }

    assert {
      condition     = output.environment == "staging"
      error_message = "Output environment phải giữ giá trị staging."
    }
  }
}
```

Ví dụ là cấu trúc minh họa; test thực tế cần khai báo đủ các biến và module/resource liên quan. Test không thay thế runtime guardrail trong cấu hình được triển khai.

### 9.2. Policy as code

Các quy tắc tổ chức như cấm public storage, yêu cầu encryption hoặc giới hạn region có thể được kiểm tra bằng policy engine trong CI hoặc workflow Terraform Cloud/HCP Terraform phù hợp.

Không nhúng toàn bộ policy tổ chức vào nhiều precondition giống nhau trong từng resource. Dùng một lớp policy tập trung khi quy tắc áp dụng xuyên nhiều module hoặc repository.

### 9.3. Chọn nơi kiểm tra theo phạm vi

| Phạm vi quy tắc | Nơi thường phù hợp |
|---|---|
| Một input của module | Variable validation |
| Một resource hoặc output cụ thể | Precondition/postcondition |
| Sức khỏe hoặc tín hiệu vận hành | Check block/monitoring |
| Hành vi module qua nhiều ca | Terraform test |
| Chính sách áp dụng toàn tổ chức | Policy as code trong CI/platform |

## 10. Dependency graph: Terraform tự suy ra quan hệ từ tham chiếu

### 10.1. Implicit dependency

Khi một resource sử dụng thuộc tính của resource khác, Terraform tự tạo dependency trong graph.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}
```

`aws_subnet.application` tham chiếu `aws_vpc.main.id`, vì vậy Terraform biết VPC phải được tạo trước subnet và có thể đọc ID cần thiết.

Không cần thêm `depends_on = [aws_vpc.main]` trong ví dụ này. Tham chiếu thuộc tính đã thể hiện chính xác dependency.

### 10.2. Tham chiếu module output

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Module application phụ thuộc vào output `private_subnet_ids` của module network. Terraform suy ra dependency từ tham chiếu output; không cần thêm `depends_on = [module.network]` chỉ để đảm bảo network chạy trước.

### 10.3. Dependency là quan hệ dữ liệu, không phải thứ tự dòng

Terraform không chạy resource theo thứ tự xuất hiện trong file. Các file `.tf` trong root module được ghép thành cấu hình và graph được xây dựng từ các tham chiếu cùng các dependency tường minh.

Đổi thứ tự block hoặc file thường không phải cách điều khiển thứ tự triển khai. Hãy biểu diễn dữ liệu đầu ra mà resource sau thực sự cần.

## 11. Khi nào cần depends_on?

### 11.1. Dependency ẩn không thể biểu đạt bằng thuộc tính

`depends_on` phù hợp khi có quan hệ thứ tự thực sự nhưng resource sau không tham chiếu trực tiếp một thuộc tính từ resource trước.

Ví dụ, một hệ thống triển khai cần policy attachment hoàn tất trước khi một tác vụ bên ngoài sử dụng role, nhưng API cấu hình của resource consumer không có argument tham chiếu attachment. Trong trường hợp này, dependency có thể cần được khai báo rõ.

```hcl
resource "aws_iam_role" "application" {
  name               = "orders-application"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

resource "terraform_data" "post_role_setup" {
  input = aws_iam_role.application.arn

  depends_on = [
    aws_iam_role_policy_attachment.application,
  ]
}
```

Ví dụ dùng `terraform_data` để minh họa một bước cần chờ attachment dù input chỉ tham chiếu role ARN. Trong module thật, chỉ giữ dependency này nếu bước tiếp theo thực sự yêu cầu policy đã được gắn xong; nếu không có thao tác hoặc điều kiện phụ thuộc thực tế thì bỏ resource điều phối.

### 11.2. Dùng depends_on hẹp nhất

Khai báo dependency đúng resource cần chờ thay vì thêm vào toàn bộ module hoặc nhiều resource không liên quan. Phạm vi càng rộng, Terraform càng phải bảo thủ khi lập kế hoạch.

### 11.3. Không thêm depends_on khi đã có reference

Ví dụ không cần:

```hcl
resource "aws_subnet" "application" {
  vpc_id = aws_vpc.main.id

  depends_on = [aws_vpc.main]
}
```

`vpc_id` đã tạo implicit dependency. `depends_on` ở đây lặp lại cùng quan hệ và không bổ sung thông tin.

## 12. Tránh depends_on quá rộng ở module

### 12.1. Module-level depends_on

Có thể khai báo `depends_on` trên module block, nhưng nó tạo quan hệ giữa module consumer và toàn bộ module được chỉ định. Nếu consumer chỉ cần một output, tham chiếu output thường mô tả quan hệ chính xác hơn.

Không dùng:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.network]
}
```

Trong ví dụ này, `subnet_ids` đã tham chiếu output của network module. Module-level dependency là dư thừa.

### 12.2. Hệ quả của dependency module rộng

Khi module consumer phụ thuộc toàn bộ module producer, Terraform có thể trì hoãn việc đọc data source và đánh giá một số giá trị đến apply. Điều này làm plan ít cụ thể hơn và có thể tạo thay đổi dây chuyền không cần thiết.

### 12.3. Dùng interface để thể hiện đúng dependency

Thiết kế module với input/output cụ thể:

- Producer xuất đúng IDs hoặc endpoints consumer cần.
- Consumer nhận các giá trị đó qua input variables.
- Terraform tự suy ra dependency từ các output references.
- Chỉ thêm explicit dependency cho quan hệ ẩn còn lại.

## 13. Data source và thời điểm đọc

### 13.1. Data source có thể được đọc ở plan

Khi các argument của data source đã biết và không có dependency khiến nó phải chờ resource thay đổi, Terraform thường có thể đọc data source trong plan.

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name
}
```

Các data source này cung cấp thông tin có thể được dùng nhiều nơi trong root module mà không cần lặp cùng truy vấn hoặc thêm depends_on cho từng consumer.

### 13.2. Explicit dependency có thể trì hoãn data read

Nếu data source được khai báo phụ thuộc vào resource sẽ thay đổi trong cùng apply, Terraform có thể phải trì hoãn việc đọc đến apply. Khi đó giá trị data source có thể unknown trong plan.

Chỉ thêm `depends_on` cho data source nếu kết quả đọc thật sự phụ thuộc vào thay đổi của resource trước. Không dùng nó như cách ép Terraform đọc lại mọi data source trong mỗi lần apply.

### 13.3. Dùng một data source cho nhiều nơi

Khi nhiều resource cần cùng một account ID, region hoặc thông tin lookup giống nhau, khai báo một data source ở phạm vi phù hợp rồi tham chiếu kết quả qua locals hoặc trực tiếp.

Không sao chép cùng một data block vào nhiều module nếu có thể lấy dữ liệu từ một interface rõ ràng ở root module. Tuy nhiên, tránh biến một module thành nơi chứa mọi lookup không liên quan; đặt data source gần domain sở hữu dữ liệu.

## 14. Locals giúp tái sử dụng biểu thức, không tạo dependency giả

### 14.1. Tập trung giá trị dẫn xuất

```hcl
locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  is_production = var.environment == "prod"
}
```

Các resource có thể sử dụng `local.common_tags` và `local.is_production` để tránh lặp biểu thức. Local value không phải resource và không tạo API call; nó là cách đặt tên cho biểu thức trong cấu hình.

### 14.2. Không lặp cùng một điều kiện ở mọi resource

Nếu nhiều resource cần cùng một giá trị dẫn xuất, dùng local. Nếu đó là input contract, giữ validation tại variable. Nếu là điều kiện bắt buộc của một resource cụ thể, đặt precondition tại resource đó.

Không tạo nhiều precondition giống hệt nhau chỉ vì nhiều resource dùng chung một local; xác định điều kiện thực sự bảo vệ hành động nào và đặt ở phạm vi phù hợp.

## 15. Tránh dependency cycle

### 15.1. Vòng phụ thuộc trực tiếp

Ví dụ logic:

```text
Resource A cần output của Resource B
Resource B cần output của Resource A
```

Terraform không thể sắp xếp thứ tự tạo hai resource này nếu mỗi bên cần bên kia trước. Thêm `depends_on` không giải quyết được vòng; nó chỉ làm dependency rõ hơn và graph vẫn cyclic.

### 15.2. Cách tháo vòng

- Tách giá trị nền tảng dùng chung thành input được cấp từ root module.
- Tạo resource bootstrap độc lập trước hai thành phần.
- Chuyển một phần cấu hình sang giai đoạn triển khai sau.
- Thiết kế output không phụ thuộc ngược vào consumer.
- Gộp các resource có quan hệ khởi tạo không thể tách thành cùng một module/state nếu phù hợp.

### 15.3. Không dùng depends_on để thay thế thiết kế dữ liệu

Dependency graph phản ánh quan hệ cần thiết để tạo và cập nhật tài nguyên. Nếu không thể mô tả được dữ liệu cần truyền, hãy xem lại interface module hoặc vòng đời resource thay vì thêm nhiều thứ tự tường minh.

## 16. Đọc và kiểm tra dependency graph

### 16.1. Xem graph

```bash
terraform graph
```

Lệnh xuất biểu diễn graph ở định dạng DOT. Có thể dùng Graphviz để render thành hình khi cần phân tích cấu hình lớn.

### 16.2. Tập trung vào các dấu hiệu bất thường

- Một module có quá nhiều node phụ thuộc chỉ vì một `depends_on` rộng.
- Data source bị trì hoãn dù argument không cần chờ resource mới.
- Các resource độc lập bị nối chuỗi không có lý do.
- Có vòng dependency hoặc chuỗi dependency dài khó giải thích.
- Một consumer phụ thuộc toàn bộ module producer dù chỉ dùng một output.

### 16.3. Kết hợp graph với plan

Graph cho biết quan hệ phụ thuộc, còn plan cho biết hành động Terraform dự định thực hiện. Dùng cả hai khi điều tra vì sao một resource bị trì hoãn, tại sao giá trị unknown hoặc vì sao một thay đổi kéo theo nhiều node.

Không cố làm graph nhỏ nhất bằng mọi giá. Một dependency thực sự cần thiết phải được giữ lại, kể cả khi graph dài hơn.

## 17. Ví dụ tổng hợp: kiểm tra đúng lớp và dependency tối thiểu

Ví dụ root module sau minh họa input validation, precondition, output reference và implicit dependency:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr phải là CIDR hợp lệ."
  }
}

variable "subnet_cidr" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "Production phải bật flow logs."
    }

    postcondition {
      condition     = self.cidr_block == var.vpc_cidr
      error_message = "VPC CIDR do provider trả về không khớp input."
    }
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}

output "vpc_id" {
  description = "ID của VPC được tạo"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "ID subnet ứng dụng"
  value       = aws_subnet.application.id
}
```

Trong ví dụ:

- Variable validation kiểm tra environment và CIDR input.
- Precondition kiểm tra yêu cầu riêng của production.
- Postcondition xác nhận kết quả provider.
- Subnet tham chiếu `aws_vpc.main.id`, nên dependency đã được Terraform suy ra.
- Không cần `depends_on` trên subnet hoặc output.

Ví dụ chỉ minh họa vị trí của điều kiện. Trong module triển khai thật, cần thêm resource flow log và cấu hình destination tương ứng; precondition chỉ xác nhận input `enable_flow_logs` đã được bật ở production.

Nếu cần theo dõi health endpoint sau triển khai, thêm một check block riêng cho tín hiệu đó; không sao chép các validation của input vào check.

## 18. Quy trình rà soát điều kiện và dependency

1. Liệt kê từng invariant và dữ liệu mà nó cần.
2. Phân loại invariant thuộc input, giả định trước hành động, kết quả provider hay tín hiệu vận hành.
3. Đặt mỗi invariant ở lớp phù hợp và chọn một nơi chính làm nguồn chuẩn.
4. Xóa assertion trùng lặp không bổ sung thời điểm hoặc semantics mới.
5. Kiểm tra mọi tham chiếu HCL đã thể hiện dependency dữ liệu cần thiết chưa.
6. Chỉ thêm `depends_on` khi tồn tại quan hệ ẩn không thể biểu đạt bằng argument/output reference.
7. Thu hẹp dependency đến đúng resource hoặc module cần chờ.
8. Xem xét data source có bị trì hoãn không cần thiết không.
9. Chạy fmt, validate, test và plan trong môi trường phù hợp.
10. Dùng `terraform graph` khi cần điều tra quan hệ phức tạp.
11. Đọc plan để xác nhận giá trị không bị unknown hoặc hành động bị trì hoãn ngoài dự kiến.
12. Tài liệu hóa lý do của các explicit dependency và assertion vận hành.

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Lặp input validation ở nhiều resource | Nhiều lỗi và quy tắc dễ lệch nhau | Đặt contract tại variable validation |
| Dùng check block cho điều kiện phải chặn apply | Assertion thất bại chỉ tạo warning | Dùng validation, pre/postcondition hoặc policy enforcement |
| Dùng precondition để kiểm tra health sau deploy | Kiểm tra sai thời điểm | Dùng postcondition hoặc check/monitoring phù hợp |
| Dùng postcondition để kiểm tra input đơn giản | Điều kiện nằm quá muộn | Chuyển về variable validation |
| Thêm depends_on dù đã tham chiếu attribute | Dependency dư thừa | Dựa vào implicit dependency |
| depends_on ở cấp module quá rộng | Data read bị trì hoãn và plan kém cụ thể | Truyền output cụ thể và thu hẹp dependency |
| Dùng depends_on để sửa dependency cycle | Graph vẫn cyclic | Thiết kế lại input/output hoặc bootstrap sequence |
| Lặp cùng data source ở nhiều nơi | Tăng API calls và khó quản lý | Đặt lookup tại một nơi phù hợp và tái sử dụng output |
| Dùng try/can để che mọi lỗi | Input sai có thể bị biến thành fallback âm thầm | Chỉ dùng cho trường hợp optional/normalization có chủ đích |
| Không kiểm tra graph khi plan có nhiều unknown | Không tìm ra dependency rộng | Kết hợp graph, plan và data source timing |

## 20. Checklist review

- [ ] Mỗi invariant được phân loại rõ theo input, precondition, postcondition, check, test hoặc policy.
- [ ] Input constraints nằm tại variable validation khi phù hợp.
- [ ] Preconditions bảo vệ giả định trước hành động.
- [ ] Postconditions kiểm tra kết quả provider thực tế.
- [ ] Check blocks chỉ dùng cho tín hiệu phù hợp với warning semantics.
- [ ] Không lặp cùng assertion ở nhiều lớp nếu không có lý do rõ.
- [ ] Error message nêu điều kiện và cách sửa.
- [ ] Hành vi với unknown values đã được cân nhắc.
- [ ] Resource references đã tạo implicit dependency cần thiết.
- [ ] Không thêm depends_on khi argument đã tham chiếu resource/output.
- [ ] Explicit depends_on có lý do và phạm vi hẹp.
- [ ] Module consumer phụ thuộc vào output cần dùng, không phụ thuộc toàn module nếu không cần.
- [ ] Data source được đọc ở thời điểm phù hợp.
- [ ] Không có dependency cycle.
- [ ] Plan và graph không có chuỗi phụ thuộc hoặc unknown không giải thích được.
- [ ] Test/policy được đặt ở lớp phù hợp với phạm vi quy tắc.

## 21. Câu hỏi tự đánh giá

1. Variable validation khác precondition ở dữ liệu và thời điểm kiểm tra nào?
2. Khi nào nên dùng postcondition thay cho variable validation?
3. Vì sao check assertion thất bại không giống precondition thất bại?
4. Có nên lặp một invariant ở variable validation, precondition và check block không? Vì sao?
5. Terraform tạo implicit dependency từ loại tham chiếu nào?
6. Khi nào `depends_on` thực sự cần thiết?
7. Vì sao module-level depends_on có thể làm plan bảo thủ?
8. Data source có thể bị trì hoãn đến apply trong trường hợp nào?
9. Vì sao thêm depends_on không giải quyết dependency cycle?
10. `terraform graph` giúp phát hiện những vấn đề nào?
11. Khi nào nên dùng test hoặc policy as code thay vì runtime condition?
12. Làm thế nào để giữ một nguồn chuẩn cho mỗi invariant?

Người học sẵn sàng thiết kế điều kiện và dependency khi có thể đặt mỗi kiểm tra ở đúng lớp, phân biệt assertion chặn với cảnh báo, để Terraform suy ra quan hệ từ dữ liệu thực và chỉ khai báo thứ tự tường minh khi thật sự cần thiết.
