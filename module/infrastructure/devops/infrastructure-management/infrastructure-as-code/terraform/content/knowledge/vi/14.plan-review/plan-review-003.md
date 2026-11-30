# Hiểu giá trị known after apply và giới hạn suy luận trước khi thực thi

## Vì sao plan có những giá trị chưa thể xác định?

Khi chạy `terraform plan`, Terraform đọc cấu hình HCL, nạp các biến đầu vào, đối chiếu state và thường làm mới thông tin tài nguyên qua provider. Từ những dữ liệu đó, Terraform tính toán các hành động dự kiến và hiển thị khác biệt để người vận hành review trước khi thay đổi hạ tầng.

Tuy nhiên, không phải mọi thuộc tính đều có thể biết trước khi thực thi. Một số giá trị chỉ được nền tảng cấp khi tạo hoặc cập nhật tài nguyên, chẳng hạn ID, địa chỉ IP động, hostname hoặc ARN do API trả về. Trong plan, các giá trị đó thường hiển thị là **`(known after apply)`**. Terraform biết vị trí và kiểu dữ liệu dự kiến của giá trị nhưng chưa biết nội dung cụ thể tại thời điểm lập kế hoạch.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, hiểu trạng thái known và unknown là kỹ năng quan trọng khi đọc plan, thiết kế resource phụ thuộc, kiểm tra `count`/`for_each` và đánh giá rủi ro trước `apply`. Plan là dự đoán có cơ sở từ cấu hình, state và phản hồi provider; nó không thể biết chắc mọi kết quả của API, môi trường chạy hoặc ứng dụng sau khi triển khai.

## Known value và unknown value

**Known value** là giá trị Terraform có thể xác định tại giai đoạn đánh giá hiện tại. Ví dụ, chuỗi khai báo trực tiếp, biến đầu vào đã được cung cấp và biểu thức chỉ phụ thuộc vào các giá trị đã biết thường có thể tính trong plan:

```hcl
variable "environment" {
  type = string
}

locals {
  service_name = "orders-${var.environment}"
  replica_count = 3
}
```

Nếu đầu vào `environment` là `staging`, Terraform có thể tính `local.service_name` thành `orders-staging` ngay khi lập kế hoạch.

**Unknown value** là giá trị chưa thể xác định ở giai đoạn hiện tại. Terraform vẫn biết giá trị đó nằm ở đâu trong biểu thức và thường biết kiểu dữ liệu của nó, nhưng nội dung cụ thể chỉ có sau một thao tác hoặc truy vấn tiếp theo.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.130.0.0/16"
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

Khi VPC chưa tồn tại, AWS chưa cấp ID. Trong plan, output có thể hiển thị:

```text
vpc_id = (known after apply)
```

Đây là trạng thái bình thường. Khi `apply` tạo VPC và provider nhận được ID, Terraform có thể xác định giá trị output và lưu nó trong state.

`(known after apply)` là cách hiển thị trong giao diện plan, không phải literal HCL để người viết gõ vào cấu hình. Unknown cũng không đồng nghĩa với lỗi: nó chỉ cho biết Terraform chưa thể suy ra giá trị tại thời điểm đó.

## Những nguồn thường tạo ra unknown value

### Thuộc tính do provider cấp khi tạo resource

Các thuộc tính như `id`, `arn`, `public_ip`, `private_dns` hoặc endpoint thường do provider đọc từ API sau khi tạo tài nguyên. Trước khi tạo, những thuộc tính này chưa có giá trị cụ thể.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.app.id
}

output "web_public_ip" {
  value = aws_instance.web.public_ip
}
```

Nếu instance mới được tạo, `aws_instance.web.public_ip` có thể unknown trong plan. Terraform vẫn có thể lập kế hoạch tạo instance vì các đầu vào bắt buộc như AMI, loại máy và subnet đã xác định.

### Thuộc tính phụ thuộc vào resource khác

Unknown có thể lan truyền qua các tham chiếu. Nếu subnet cần VPC ID chưa được cấp, thuộc tính `vpc_id` của subnet cũng chưa biết trong plan:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.140.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.140.1.0/24"
}
```

Terraform biết `aws_subnet.app` phụ thuộc vào `aws_vpc.main` nhờ tham chiếu thuộc tính. Đồ thị phụ thuộc cho phép Terraform tạo VPC trước, lấy ID từ provider rồi dùng ID đó để tạo subnet. Unknown ở đây không ngăn việc xác định thứ tự thực thi.

### Data source bị trì hoãn đến apply

Data source thường được đọc trong plan nếu các đối số truy vấn đã biết và không có phụ thuộc cần chờ. Nếu một đối số phụ thuộc vào resource đang được tạo hoặc thay đổi, Terraform có thể trì hoãn việc đọc data source đến apply. Khi đó, các thuộc tính của data source cũng có thể unknown trong plan.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.150.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}

output "subnet_ids" {
  value = data.aws_subnets.in_vpc.ids
}
```

Nếu VPC mới chưa có ID trong plan, Terraform chưa thể gửi truy vấn với bộ lọc `vpc-id` hoàn chỉnh. Nó có thể hoãn việc đọc data source đến khi VPC được tạo. Output `subnet_ids` vì vậy cũng chưa biết cho đến sau apply.

Một `depends_on` tường minh trên data source cũng có thể khiến Terraform trì hoãn việc đọc nếu đối tượng phụ thuộc có thay đổi trong cùng kế hoạch. Chỉ thêm `depends_on` khi có quan hệ thực tế không thể thể hiện bằng tham chiếu dữ liệu; việc thêm không cần thiết có thể làm nhiều data source bị đọc muộn hơn và khiến plan có thêm unknown values.

### Giá trị sinh ra từ biểu thức phụ thuộc

Unknown có thể truyền qua phép nội suy chuỗi, phép toán số học, điều kiện và các hàm HCL. Nếu một biểu thức cần thuộc tính chưa biết, kết quả của biểu thức cũng có thể unknown.

```hcl
locals {
  api_url = "https://${aws_lb.app.dns_name}"
  has_ip  = aws_instance.web.public_ip != null
}

output "api_url" {
  value = local.api_url
}
```

Nếu load balancer hoặc instance mới chưa được tạo, `dns_name` hoặc `public_ip` có thể unknown. Terraform chưa thể tính chuỗi URL hoặc kết quả so sánh cho đến khi có giá trị từ provider.

## Unknown không đồng nghĩa với null hoặc sensitive

Ba khái niệm này có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Known value | Giá trị cụ thể đã xác định | `"staging"`, `3`, `false` |
| Unknown value | Chưa xác định được nội dung ở giai đoạn hiện tại | `(known after apply)` |
| `null` | Biểu thị sự vắng mặt của giá trị trong ngữ cảnh đó | `description = null` |
| Sensitive value | Giá trị được đánh dấu nhạy cảm và được che trong một số đầu ra | Token đã biết nhưng được redacted |

`null` là một giá trị mà Terraform biết rõ: giá trị hiện tại là không có. Unknown là trường hợp Terraform chưa biết giá trị cuối cùng có thể là chuỗi, số, ID hoặc thậm chí `null` hay không. Vì vậy, không được coi unknown như null.

Sensitive cũng độc lập với knownness. Một mật khẩu có thể đã biết khi lập plan nhưng Terraform che nội dung vì được đánh dấu `sensitive`. Ngược lại, một ID tài nguyên chưa được tạo có thể unknown dù nó không nhạy cảm. Đánh dấu sensitive không làm giá trị trở thành unknown và cũng không loại bỏ giá trị khỏi state hoặc plan file.

## Terraform vẫn có thể lập kế hoạch khi thuộc tính còn unknown

Một điểm quan trọng khi review plan là phân biệt **giá trị thuộc tính chưa biết** với **cấu trúc instance chưa xác định**. Terraform có thể giữ unknown ở một đối số resource nhưng vẫn biết cần tạo instance nào. Ngược lại, một số biểu thức quyết định số lượng hoặc danh tính instance phải được biết trước để Terraform xây dựng địa chỉ và đồ thị.

### count cần số lượng đã biết

`count` xác định số instance sẽ được tạo. Vì vậy, giá trị `count` phải là một số nguyên có thể biết khi lập kế hoạch.

Ví dụ không phù hợp nếu số subnet chỉ được biết sau khi tạo VPC:

```hcl
resource "aws_instance" "worker" {
  count = length(aws_subnet.private[*].id)

  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

Nếu Terraform chưa biết số lượng phần tử của collection, nó không thể xác định cần tạo bao nhiêu địa chỉ như `aws_instance.worker[0]`, `[1]` hoặc `[2]`. Khi đó plan có thể thất bại vì `count` chưa xác định.

Nếu số lượng là đầu vào đã biết, có thể dùng biến:

```hcl
variable "worker_count" {
  type    = number
  default = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

### for_each cần khóa đã biết

Với `for_each` dạng map, Terraform phải biết các khóa để xác định địa chỉ từng instance. Giá trị của map có thể unknown nếu khóa đã biết. Với `for_each` dạng set, từng phần tử đồng thời là khóa nên các phần tử phải biết trước.

Ví dụ hợp lệ về cấu trúc khóa đã biết nhưng giá trị có thể unknown:

```hcl
resource "aws_vpc" "this" {
  for_each = toset(["app", "data"])

  cidr_block = each.key == "app" ? "10.160.0.0/16" : "10.170.0.0/16"
}

locals {
  vpc_ids = {
    app  = aws_vpc.this["app"].id
    data = aws_vpc.this["data"].id
  }
}

resource "aws_subnet" "this" {
  for_each = local.vpc_ids

  vpc_id     = each.value
  cidr_block = each.key == "app" ? "10.160.1.0/24" : "10.170.1.0/24"
}
```

Map `local.vpc_ids` có khóa `app` và `data` đã biết trước, dù giá trị ID tương ứng có thể unknown. Terraform xác định được hai instance subnet và địa chỉ của chúng; giá trị `vpc_id` sẽ được điền sau khi VPC được tạo.

Ngược lại, nếu dùng ID VPC chưa được cấp làm khóa `for_each`, Terraform không thể xác định danh tính instance:

```hcl
# Không phù hợp nếu các VPC đang được tạo trong cùng plan
resource "aws_subnet" "this" {
  for_each = toset([
    aws_vpc.this["app"].id,
    aws_vpc.this["data"].id
  ])

  vpc_id     = each.key
  cidr_block = "10.160.1.0/24"
}
```

Trong trường hợp này, các phần tử của set chính là khóa instance và đang unknown. Hãy dùng khóa logic đã biết từ đầu vào, còn ID do provider cấp chỉ nên nằm trong giá trị thuộc tính.

## Điều kiện và validation có thể được đánh giá ở thời điểm khác nhau

Terraform có thể đánh giá một số điều kiện ngay trong plan nếu các đầu vào đã biết. Nếu điều kiện phụ thuộc vào giá trị chỉ có sau apply, việc đánh giá có thể được trì hoãn.

Ví dụ, precondition kiểm tra đầu vào đã biết:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = var.instance_type != ""
      error_message = "instance_type không được để trống."
    }
  }
}
```

Nếu `instance_type` là chuỗi rỗng, Terraform có thể phát hiện điều kiện sai ngay trong plan. Nếu một precondition phụ thuộc vào thuộc tính unknown, Terraform chưa thể kết luận và có thể đợi đến apply để đánh giá.

Postcondition thường kiểm tra kết quả sau khi resource hoặc data source được đọc/tạo. Nếu điều kiện cần thuộc tính do provider cấp sau apply, kết quả chỉ có thể được xác định sau khi thao tác hoàn tất:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    postcondition {
      condition     = self.id != ""
      error_message = "Provider phải trả về instance ID hợp lệ."
    }
  }
}
```

Điều kiện kiểm tra không làm unknown biến thành known trước khi provider trả kết quả. Nó chỉ đặt ra một điều kiện mà Terraform phải kiểm tra ở giai đoạn có đủ dữ liệu.

## Giới hạn suy luận của terraform plan

Plan rất hữu ích để xem trước tác động, nhưng chỉ có thể suy luận dựa trên thông tin Terraform nhận được trong lần lập kế hoạch. Có một số giới hạn cần nhớ:

### Plan không biết trước mọi kết quả của API

Provider có thể xác định hành động dựa trên schema và logic lập kế hoạch, nhưng ID, địa chỉ hoặc kết quả cuối cùng thường chỉ có sau khi gọi API. API có thể trả lỗi, từ chối thao tác hoặc trả dữ liệu khác với dự kiến do điều kiện nền tảng thay đổi.

### Dữ liệu bên ngoài có thể thay đổi sau plan

Data source được đọc trong plan có thể trả về một AMI, phiên bản hoặc cấu hình hiện có tại thời điểm truy vấn. Hệ thống bên ngoài có thể thay đổi sau đó. Plan đã lưu phản ánh dữ liệu tại thời điểm lập kế hoạch; không bảo đảm mọi hệ thống liên quan vẫn giữ nguyên đến khi apply.

### Plan không chứng minh ứng dụng sẽ khỏe

Terraform có thể tạo máy ảo, network hoặc load balancer thành công nhưng không chứng minh ứng dụng bên trong máy khởi động đúng, kết nối database thành công hoặc đáp ứng tải. Các kiểm tra health check, integration test và quan sát sau triển khai thuộc quy trình vận hành và CI/CD.

### Plan không biết mọi thay đổi xảy ra sau thời điểm refresh

Terraform thường refresh resource trong quá trình plan. Nếu có người hoặc hệ thống khác thay đổi tài nguyên sau lần refresh, trạng thái thực tế có thể lệch khỏi thông tin đã dùng để lập kế hoạch. Khi apply, thao tác có thể thất bại hoặc dẫn đến kết quả khác dự kiến. Tránh nhiều hệ thống cùng sửa một tài nguyên mà không có quy trình phối hợp.

### Plan có thể không bao gồm toàn bộ bối cảnh nếu chủ động tắt refresh

Tùy chọn `-refresh=false` bỏ qua bước refresh state từ các đối tượng từ xa trong quá trình plan. Điều này có thể làm kế hoạch dựa trên state cũ và bỏ sót drift. Chỉ dùng khi đã hiểu rõ tác động và có lý do vận hành cụ thể; không coi kết quả đó là mô tả đầy đủ trạng thái thực tế.

### Apply vẫn có thể thất bại

Plan thành công có nghĩa Terraform đã tạo được một kế hoạch hợp lệ theo thông tin hiện có, không phải bảo đảm các thao tác sẽ thành công. Quota, quyền truy cập, giới hạn tên, eventual consistency, sự cố dịch vụ hoặc thay đổi ngoài luồng có thể khiến provider trả lỗi khi apply.

## Đọc known after apply trong plan review

Khi thấy `(known after apply)`, không nên tự động xem đó là lỗi hoặc phê duyệt mà không xem xét. Hãy xác định nguồn gốc và tác động của unknown:

1. **Tìm thuộc tính gốc:** đó là ID, ARN, IP, endpoint hay kết quả data source nào?
2. **Xác định nguyên nhân:** resource mới được tạo, provider chỉ trả giá trị sau apply hay data source bị trì hoãn?
3. **Theo dõi lan truyền:** unknown có ảnh hưởng đến local, output, thuộc tính resource hoặc điều kiện khác không?
4. **Kiểm tra địa chỉ instance:** `count` và khóa `for_each` có biết trước không? Nếu không, Terraform có thể không lập được kế hoạch.
5. **Đánh giá tác động:** unknown chỉ nằm ở thuộc tính được provider điền sau apply hay có thể làm thay đổi số lượng/định danh resource?
6. **Xem xét rủi ro bên ngoài:** có quota, quyền, dữ liệu động hoặc phụ thuộc runtime nào chưa thể kiểm chứng bằng plan không?
7. **Quyết định có kiểm soát:** nếu plan đáp ứng mục tiêu và rủi ro đã được hiểu, lưu kế hoạch để review/phê duyệt; nếu không, bổ sung đầu vào hoặc tách giai đoạn triển khai.

Ví dụ, một output `instance_id` là unknown nhưng resource instance đã được xác định và plan chỉ tạo một máy ảo theo yêu cầu. Đây thường là tình huống bình thường. Ngược lại, nếu Terraform không biết khóa `for_each` vì khóa lấy từ ID resource chưa được tạo, đó là vấn đề cấu trúc kế hoạch cần sửa trước khi apply.

## Saved plan và quy trình apply

Trong CI/CD hoặc môi trường có phê duyệt, có thể tạo saved plan:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
```

Người review kiểm tra hành động create, update, replace, destroy, các giá trị unknown và những giới hạn không thể xác nhận trước khi thực thi. Sau khi phê duyệt, pipeline áp dụng chính plan đó:

```bash
terraform apply tfplan
```

Saved plan giữ lại các quyết định và giá trị đã biết/chưa biết tại thời điểm plan. Khi apply thành công, Terraform thực hiện các thao tác theo đồ thị, nhận dữ liệu từ provider và hoàn thiện những giá trị unknown. Nếu state đã thay đổi hoặc plan không còn hợp lệ, Terraform có thể từ chối áp dụng; cần tạo và review lại plan mới.

Plan file có thể chứa thông tin nhạy cảm, kể cả những giá trị bị che trong đầu ra terminal. Hãy bảo vệ file như state: giới hạn quyền truy cập, không commit vào Git, không gửi qua kênh công khai và đặt thời hạn lưu trữ phù hợp.

Sau apply, cần xác minh kết quả ở nhiều lớp:

- Đọc output và state để xác nhận các giá trị provider đã được ghi nhận.
- Kiểm tra tài nguyên trên nền tảng bằng công cụ hoặc API tương ứng.
- Chạy health check và integration test cho ứng dụng.
- Kiểm tra log, metric và cảnh báo để phát hiện lỗi runtime.
- Theo dõi drift trong những lần plan tiếp theo và điều tra thay đổi ngoài luồng.

## Bảng quyết định nhanh

| Tình huống | Terraform có thể biết trước trong plan? | Cách xử lý khi review |
|---|---|---|
| Biến đầu vào đã được cung cấp | Thường có | Kiểm tra giá trị và nguồn cấp biến |
| ID resource mới | Thường unknown | Xác nhận resource và phụ thuộc được xác định đúng |
| Thuộc tính output của resource mới | Thường unknown | Chờ apply; kiểm tra nơi output được sử dụng |
| Data source có đầu vào đã biết và không cần chờ | Thường đọc được trong plan | Kiểm tra dữ liệu trả về và độ ổn định của truy vấn |
| Data source phụ thuộc resource đang thay đổi | Có thể unknown đến apply | Xác nhận phụ thuộc có chủ đích và tác động downstream |
| `count` dựa trên số lượng unknown | Không thể xác định instance | Chuyển số lượng thành đầu vào đã biết hoặc tách giai đoạn |
| `for_each` map có khóa biết trước, value unknown | Có thể xác định instance | Giữ khóa ổn định; unknown chỉ nằm trong thuộc tính |
| `for_each` set có phần tử unknown | Không thể xác định khóa | Dùng khóa logic đã biết trước |
| Sensitive value đã có | Giá trị có thể known nhưng bị che | Bảo vệ state/plan; không nhầm redaction với unknown |
| Ứng dụng có khỏe sau triển khai không | Plan không chứng minh được | Chạy health check và test sau apply |

## Những nhầm lẫn thường gặp

**Coi mọi `(known after apply)` là lỗi.** Unknown là trạng thái hợp lệ khi provider chỉ trả giá trị sau thao tác. Cần kiểm tra unknown có nằm ở thuộc tính thông thường hay ở vị trí quyết định số lượng/địa chỉ instance.

**Coi unknown như null.** Unknown có thể trở thành một giá trị cụ thể sau apply; `null` biểu thị sự vắng mặt đã biết. Hai trạng thái có hành vi khác nhau trong biểu thức và đối số resource.

**Cho rằng sensitive là unknown.** Sensitive chỉ che giá trị trong một số đầu ra. Giá trị có thể đã biết nhưng vẫn được redacted.

**Dùng ID chưa biết làm khóa for_each.** Terraform cần khóa để xác định địa chỉ instance trước apply. Hãy dùng khóa logic từ input đã biết và giữ ID do provider cấp ở phần value.

**Cho rằng plan thành công bảo đảm apply thành công.** Plan không thể đảm bảo quota, quyền, trạng thái API hoặc dịch vụ bên ngoài sẽ không thay đổi. Theo dõi kết quả apply và xác minh runtime.

**Cho rằng output phải có giá trị cụ thể ngay trong plan.** Output tham chiếu resource mới có thể unknown cho đến apply. Điều này không có nghĩa output khai báo sai.

**Bỏ qua tác động của data source bị trì hoãn.** Khi data source chỉ được đọc sau apply, các resource và output phụ thuộc cũng có thể unknown. Hãy xác nhận đó là phụ thuộc cần thiết, tránh `depends_on` quá rộng.

## Kết luận

`(known after apply)` cho biết Terraform chưa thể xác định một giá trị trong giai đoạn plan, thường vì provider chỉ trả kết quả sau khi tạo hoặc cập nhật tài nguyên, hoặc data source phải chờ phụ thuộc. Terraform vẫn có thể lập kế hoạch khi các thuộc tính unknown nếu nó đã biết cấu trúc và địa chỉ instance. Ngược lại, `count` cần số lượng biết trước và `for_each` cần khóa biết trước; unknown ở những vị trí này có thể khiến plan không thể xây dựng. Khi review, hãy lần theo nguồn unknown, phân biệt nó với `null` và sensitive, đánh giá giới hạn của dữ liệu bên ngoài, rồi áp dụng saved plan đã được phê duyệt và kiểm tra runtime sau triển khai. Plan giúp dự đoán thay đổi từ thông tin hiện có, nhưng không phải bảo đảm tuyệt đối cho kết quả thực thi.
