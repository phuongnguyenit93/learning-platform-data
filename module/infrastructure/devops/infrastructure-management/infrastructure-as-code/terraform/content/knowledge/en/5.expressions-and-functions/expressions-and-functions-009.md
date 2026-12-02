# Hiểu ảnh hưởng của hàm phụ thuộc thời gian hoặc dữ liệu thay đổi tới plan

## Vì sao cùng một cấu hình có thể tạo ra plan khác nhau?

Terraform đánh giá biểu thức HCL khi lập kế hoạch và áp dụng thay đổi. Nhiều biểu thức là xác định: cùng đầu vào sẽ cho cùng kết quả. Ví dụ, `upper("dev")` luôn trả về `DEV`, còn `sha256("hello")` luôn tạo cùng một chuỗi băm. Những biểu thức như vậy giúp kế hoạch có thể dự đoán.

Một số biểu thức lại phụ thuộc vào trạng thái bên ngoài cấu hình: thời điểm chạy, nội dung file trên máy, dữ liệu truy vấn từ API hoặc kết quả của một chương trình bên ngoài. Những dữ liệu này có thể thay đổi giữa hai lần chạy dù mã HCL không đổi. Khi giá trị được dùng trong thuộc tính resource, điều kiện, `count`, `for_each` hoặc output, thay đổi đó có thể làm `terraform plan` xuất hiện cập nhật, thay thế tài nguyên hoặc kết quả khác nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cần hiểu mối liên hệ này để đọc plan chính xác, kiểm soát drift, bảo vệ state và thiết kế pipeline CI/CD có thể review. Một plan khác nhau không nhất thiết do cấu hình HCL vừa được sửa; nguyên nhân có thể đến từ thời gian, file đầu vào hoặc dữ liệu mới từ hệ thống bên ngoài.

## Plan đánh giá biểu thức và dữ liệu như thế nào?

Khi chạy `terraform plan`, Terraform đọc cấu hình, nạp biến, kiểm tra state và thường làm mới thông tin của các resource thông qua provider. Terraform sau đó xây dựng đồ thị phụ thuộc và tính toán các thay đổi dự kiến. Một số giá trị có thể biết ngay trong giai đoạn này; các giá trị chỉ được xác định sau khi thao tác tạo hoặc cập nhật tài nguyên có thể xuất hiện là `(known after apply)`.

Có thể phân biệt ba nhóm đầu vào thường gặp:

- **Biểu thức xác định từ đầu vào đã biết:** kết quả chỉ phụ thuộc vào các giá trị được cung cấp và phép toán thuần, ví dụ `format`, `lower`, `merge`, `cidrsubnet` hoặc `sha256` với cùng đầu vào.
- **Hàm phụ thuộc thời gian hoặc môi trường cục bộ:** kết quả phụ thuộc vào thời điểm đánh giá hoặc nội dung file trên máy chạy Terraform, ví dụ `timestamp`, `plantimestamp`, `file`, `filesha256` và `fileset`.
- **Dữ liệu động từ hệ thống bên ngoài:** kết quả đến từ data source của provider hoặc data source `external`, ví dụ truy vấn AMI mới nhất, vùng khả dụng hoặc thông tin từ một API.

Các nhóm này khác nhau về thời điểm được đánh giá và cách tạo ra thay đổi. Hàm HCL không tự tạo một resource hay một cạnh phụ thuộc trong đồ thị Terraform. Data source thì là một khối cấu hình được provider đọc dữ liệu, và việc đọc có thể được Terraform sắp xếp theo các phụ thuộc.

## Hàm phụ thuộc thời gian

### timestamp(): thời điểm hiện tại thay đổi theo lần chạy

`timestamp()` trả về thời điểm hiện tại theo UTC ở định dạng RFC 3339. Giá trị này thay đổi theo thời gian, vì vậy không phù hợp để gán trực tiếp vào một thuộc tính resource mà ta mong muốn giữ ổn định.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Name       = "application-logs"
    UpdatedAt  = timestamp()
  }
}
```

Vì thời điểm hiện tại không thể được giữ cố định giữa các lần chạy, Terraform có thể đánh dấu giá trị là chưa biết trong plan và tạo ra cập nhật khi áp dụng. Lần plan tiếp theo lại có một thời điểm khác, nên thuộc tính `UpdatedAt` tiếp tục thay đổi dù không có yêu cầu nghiệp vụ nào thay đổi. Hệ quả là plan có thể luôn hiển thị một diff mới, làm tăng số lần cập nhật API và gây nhiễu cho quá trình review.

`timestamp()` phù hợp hơn cho dữ liệu tạm thời hoặc nội dung được tạo trong một lần thực thi, khi việc thay đổi theo thời gian là chủ ý. Không nên dùng nó như một cách lưu dấu thời điểm tạo resource lâu dài trong thuộc tính được quản lý nếu không muốn mỗi lần chạy tạo ra thay đổi.

### plantimestamp(): thời điểm ổn định trong một plan

`plantimestamp()` trả về thời điểm bắt đầu của thao tác Terraform hiện tại. Khác với `timestamp()`, giá trị này được xác định trong giai đoạn plan và giữ nguyên trong phạm vi plan/apply tương ứng. Điều đó hữu ích khi nhiều biểu thức cần dùng chung một mốc thời gian trong cùng một lần chạy.

```hcl
locals {
  plan_started_at = plantimestamp()
}

output "plan_started_at" {
  value = local.plan_started_at
}
```

Tuy nhiên, một plan mới có thời điểm bắt đầu mới. Nếu gán `plantimestamp()` vào thuộc tính resource được lưu lâu dài, mỗi lần tạo plan mới vẫn có thể tạo ra một giá trị khác và dẫn đến diff. Tính ổn định trong một plan không đồng nghĩa với tính ổn định giữa nhiều plan.

### Chọn cách lưu thời điểm phù hợp

| Nhu cầu | Cách tiếp cận phù hợp | Lưu ý |
|---|---|---|
| Hiển thị mốc thời gian của lần chạy hiện tại | `plantimestamp()` | Ổn định trong một plan, thay đổi ở plan tiếp theo |
| Tạo nội dung tạm thời cần thời điểm hiện tại | `timestamp()` | Giá trị thay đổi theo thời gian; tránh gắn trực tiếp vào thuộc tính cần ổn định |
| Lưu thời điểm tạo một lần trong state | Resource `time_static` của Time provider | Giá trị được lưu trong state và giữ nguyên cho đến khi resource bị thay thế |
| Chủ động xoay vòng theo chu kỳ | Resource `time_rotating` của Time provider | Khi đến hạn, giá trị thay đổi có chủ đích và có thể kích hoạt thay đổi phụ thuộc |

Ví dụ dùng `time_static` để ghi nhận một mốc thời gian tồn tại cùng resource:

```hcl
terraform {
  required_providers {
    time = {
      source  = "hashicorp/time"
      version = "~> 0.12"
    }
  }
}

resource "time_static" "created" {}

resource "aws_s3_bucket" "archive" {
  bucket = var.archive_bucket_name

  tags = {
    CreatedAt = time_static.created.rfc3339
  }
}
```

Trong ví dụ này, `time_static` là một resource có state riêng. Nó ghi lại thời điểm khi được tạo và không tự thay đổi ở mỗi lần plan. Cần quản lý vòng đời của resource này như các resource khác; nếu bị thay thế hoặc xóa khỏi state, mốc thời gian có thể được tạo lại.

## Hàm tạo giá trị ngẫu nhiên hoặc không ổn định

`uuid()` tạo một UUID ngẫu nhiên. Kết quả không được bảo đảm giữ nguyên giữa các lần chạy, nên nếu dùng trực tiếp trong thuộc tính resource, nó có thể làm giá trị thay đổi ngoài mong đợi.

```hcl
resource "aws_s3_bucket" "example" {
  bucket = "logs-${uuid()}"
}
```

Đây là cách tạo tên khó dự đoán và không thích hợp cho tài nguyên cần có định danh ổn định. Terraform có thể xem giá trị này là chưa biết trong quá trình lập kế hoạch, rồi tạo ra một giá trị khác ở lần thực thi tiếp theo. Nếu cần một giá trị ngẫu nhiên được lưu và tái sử dụng qua nhiều lần chạy, hãy cân nhắc resource từ Random provider, chẳng hạn `random_uuid` hoặc `random_id`; resource lưu kết quả trong state và chỉ thay đổi khi có điều kiện thay thế phù hợp.

Nếu cần một mã định danh có thể tái tạo từ cùng dữ liệu đầu vào, dùng hàm xác định như `uuidv5` với namespace và tên ổn định, hoặc dùng hàm băm như `sha256`:

```hcl
locals {
  stable_key = substr(sha256("${var.environment}/${var.service_name}"), 0, 16)
}
```

Giá trị trên chỉ giữ nguyên khi `environment` và `service_name` giữ nguyên. Nếu đầu vào thay đổi, kết quả cũng thay đổi. Vì vậy, cần chọn đầu vào phản ánh định danh nghiệp vụ ổn định, không lấy dữ liệu có thể đổi theo thời gian nếu không muốn tài nguyên bị đổi tên hoặc thay thế.

## Hàm đọc file và dữ liệu trên máy chạy Terraform

Các hàm như `file`, `templatefile`, `filesha256`, `filebase64`, `fileexists` và `fileset` phụ thuộc vào nội dung hoặc sự tồn tại của file trên hệ thống chạy Terraform. Chúng thường được đánh giá khi Terraform xử lý cấu hình trong plan.

Ví dụ dùng `filesha256` để theo dõi nội dung script khởi tạo:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  user_data = file("${path.module}/cloud-init.yaml")

  tags = {
    UserDataChecksum = filesha256("${path.module}/cloud-init.yaml")
  }
}
```

Khi nội dung `cloud-init.yaml` thay đổi, `file()` trả về nội dung mới và `filesha256()` trả về checksum mới. Terraform có thể phát hiện thay đổi trong thuộc tính và lập kế hoạch cập nhật hoặc thay thế resource tùy schema và hành vi của provider. Điều đó hữu ích khi file là một phần đầu vào triển khai, nhưng cũng có nghĩa plan phụ thuộc vào phiên bản file trên máy đang chạy.

`fileset` có thể tạo ra tập tên file từ một thư mục. Nếu danh sách file thay đổi, một biểu thức `for_each` dùng tập đó có thể tạo thêm hoặc loại bỏ địa chỉ resource. Điều này cần được kiểm soát kỹ vì thay đổi file trong thư mục có thể dẫn đến thay đổi số lượng resource:

```hcl
locals {
  policy_files = fileset("${path.module}/policies", "*.json")
}

resource "aws_iam_policy" "managed" {
  for_each = local.policy_files

  name   = trimsuffix(each.value, ".json")
  policy = file("${path.module}/policies/${each.value}")
}
```

Nếu thêm hoặc xóa file JSON trong thư mục `policies`, tập khóa `for_each` thay đổi; Terraform sẽ đề xuất tạo hoặc hủy resource tương ứng. Vì vậy, cần review cả thay đổi file lẫn plan hạ tầng.

Các hàm đọc file không tạo phụ thuộc đến một resource khác. Ví dụ, nếu một resource `local_file` tạo ra file trong quá trình apply, `file()` không thể dùng để đọc kết quả mới tạo đó trong cùng lượt chạy như thể nó là một cạnh phụ thuộc. Các hàm đọc file yêu cầu file đã tồn tại khi Terraform đánh giá cấu hình. Với dữ liệu do resource tạo ra, nên tham chiếu trực tiếp thuộc tính output của resource đó.

Để plan có thể lặp lại, nên lưu các file đầu vào trong cùng kho mã nguồn, dùng đường dẫn ổn định như `path.module`, và bảo đảm pipeline chạy đúng commit. Tránh để một file cấu hình được tạo thủ công hoặc sửa ngầm trên runner mà không được review.

## Data source và dữ liệu thay đổi từ provider

Data source là khối `data` dùng để đọc thông tin từ provider hoặc hệ thống bên ngoài. Nó không giống hàm HCL thuần: Terraform gọi provider để truy vấn dữ liệu, và kết quả có thể thay đổi khi hệ thống bên ngoài thay đổi.

Ví dụ truy vấn AMI mới nhất phù hợp bộ lọc:

```hcl
data "aws_ami" "app" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.app.id
  instance_type = "t3.micro"
}
```

Khi có một AMI mới được phát hành và thỏa mãn bộ lọc, lần plan tiếp theo có thể đọc được ID khác. Vì AMI ID thường là thuộc tính buộc thay thế máy ảo, plan có thể đề xuất thay thế `aws_instance.app`. Không có dòng HCL nào thay đổi, nhưng dữ liệu bên ngoài đã thay đổi và làm kết quả kế hoạch khác đi.

Nếu cần khả năng tái tạo, hãy pin AMI ID hoặc dùng một đầu vào phiên bản đã được phê duyệt thay vì luôn truy vấn bản mới nhất. Nếu mục tiêu là chủ động cập nhật theo bản mới, giữ truy vấn động nhưng phải review kỹ plan và kiểm thử ứng dụng trước khi apply.

### Data source được đọc ở plan hay apply?

Terraform thường đọc data source trong giai đoạn plan nếu các đối số truy vấn đã biết và không có thay đổi phụ thuộc khiến việc đọc cần trì hoãn. Khi đầu vào data source phụ thuộc vào thuộc tính unknown hoặc resource có thay đổi cần apply trước, Terraform có thể hoãn việc đọc đến giai đoạn apply. Khi đó, các thuộc tính của data source cũng có thể hiển thị là `(known after apply)` trong plan.

Ví dụ, data source cần ID của một resource mới:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
```

Nếu VPC đang được tạo trong cùng kế hoạch, ID của nó chưa biết. Terraform có thể trì hoãn truy vấn subnet cho đến khi VPC được tạo. Output vì vậy có thể unknown trong plan và được xác định sau apply. Đây là hành vi bình thường khi có phụ thuộc hợp lệ.

Một số data source phản ánh trạng thái thay đổi thường xuyên như vùng khả dụng, địa chỉ IP, phiên bản phần mềm hoặc bản phát hành mới nhất. Kết quả của chúng có thể khác nhau giữa các lần plan. Cần xem xét liệu thay đổi đó có nên ảnh hưởng đến hạ tầng được quản lý hay chỉ nên là thông tin tham khảo.

## Data source external và chương trình bên ngoài

Provider `external` cho phép Terraform gọi một chương trình bên ngoài để đọc dữ liệu và nhận kết quả dưới dạng JSON. Cách này có thể hữu ích khi chưa có provider phù hợp, nhưng kết quả phụ thuộc vào chương trình, môi trường chạy, biến môi trường và dữ liệu mà chương trình truy cập.

Ví dụ khái quát:

```hcl
data "external" "build_metadata" {
  program = ["python", "${path.module}/scripts/build_metadata.py"]

  query = {
    environment = var.environment
  }
}

output "build_version" {
  value = data.external.build_metadata.result.version
}
```

Chương trình được gọi cần đọc JSON từ standard input và trả về JSON hợp lệ trên standard output; các giá trị trong kết quả cần có dạng chuỗi theo giao thức external provider. Nếu chương trình trả về thời gian hiện tại, đọc một file thay đổi liên tục hoặc gọi API không ổn định, output data source có thể khác nhau giữa các lần plan.

Chương trình external nên có hành vi chỉ đọc, kết quả xác định theo đầu vào và không tạo side effect. Không dùng nó để thay thế quy trình tạo hoặc cập nhật tài nguyên, vì Terraform không thể quản lý đầy đủ vòng đời các side effect tùy ý của chương trình. Nếu có provider chính thức cho hệ thống cần truy vấn, ưu tiên data source của provider đó để có schema và hành vi rõ ràng hơn.

## Ảnh hưởng đến plan và state

Dữ liệu động có thể tạo ra nhiều dạng thay đổi khác nhau:

- **Cập nhật thuộc tính:** một tag, nội dung template hoặc cấu hình thay đổi khi timestamp hoặc file đầu vào đổi.
- **Thay thế resource:** một thuộc tính bất biến như AMI ID thay đổi do data source tìm được image khác.
- **Thêm hoặc xóa instance:** tập file hoặc khóa đầu vào của `for_each` thay đổi.
- **Giá trị unknown trong plan:** đầu vào chỉ có sau khi apply hoặc data source bị trì hoãn.
- **Plan không ổn định:** cùng một commit nhưng dữ liệu bên ngoài thay đổi giữa các lần chạy, khiến kết quả kế hoạch khác nhau.

State lưu trạng thái mà Terraform quản lý, nhưng không biến một nguồn dữ liệu động thành nguồn bất biến. Khi plan refresh resource và đọc lại data source, Terraform có thể nhận được thông tin mới. Nếu thông tin mới khác với state hoặc cấu hình, plan sẽ phản ánh sự khác biệt. Đây có thể là drift do thay đổi ngoài Terraform hoặc là kết quả dự kiến của một truy vấn động.

Không nên tự động kết luận mọi diff là drift. Hãy truy ngược nguồn dữ liệu: biểu thức nào tạo giá trị, file nào được đọc, data source nào được gọi và thuộc tính provider nào đã đổi. Sau đó xác định thay đổi là mong muốn, cần pin đầu vào hay cần cập nhật cấu hình.

## Chiến lược giữ plan có thể dự đoán

Để hạn chế các thay đổi không mong muốn, có thể áp dụng các nguyên tắc sau:

1. **Dùng biểu thức thuần cho định danh ổn định.** Nếu cùng đầu vào cần cùng kết quả, dùng hàm xác định như `sha256` hoặc `uuidv5`; tránh `uuid()` cho tên resource cần giữ lâu dài.
2. **Chọn đúng cách dùng thời gian.** Dùng `plantimestamp()` cho mốc của một plan; dùng resource thời gian có state nếu cần lưu mốc tạo; chỉ dùng `timestamp()` khi giá trị thay đổi theo thời gian là chủ ý.
3. **Pin dữ liệu triển khai quan trọng.** Chọn AMI ID, phiên bản image hoặc artifact đã được phê duyệt nếu cần bảo đảm cùng một đầu vào giữa các môi trường.
4. **Quản lý file đầu vào trong Git.** Đưa template, script và policy vào kho mã nguồn, review diff file cùng plan, và chạy pipeline trên cùng commit.
5. **Giữ data source có thể dự đoán.** Dùng bộ lọc rõ ràng, tránh truy vấn "mới nhất" khi không muốn tự động đổi phiên bản; nếu chấp nhận dữ liệu động, yêu cầu review khi kết quả thay đổi.
6. **Giữ external data source chỉ đọc.** Truyền đầu vào tường minh, không phụ thuộc vào biến môi trường ngẫu nhiên hoặc thời gian của runner, và bảo đảm output JSON ổn định.
7. **Review kế hoạch trước khi apply.** Trong CI/CD, tạo plan file bằng `terraform plan -out=tfplan`, lưu kết quả để review và áp dụng đúng plan đã được phê duyệt bằng `terraform apply tfplan`.

Ví dụ quy trình với một file kế hoạch:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
# Review kế hoạch và phê duyệt theo quy trình của nhóm
terraform apply tfplan
```

Plan file giúp áp dụng đúng kế hoạch đã review, nhưng không làm cho dữ liệu đầu vào động trở nên ổn định giữa các lần chạy. Pipeline vẫn cần bảo đảm file đầu vào và môi trường liên quan đúng với commit đã tạo plan.

Không nên dùng `lifecycle.ignore_changes` chỉ để che diff do timestamp, file hoặc data source không ổn định. Cách đó có thể bỏ qua thay đổi hợp lệ và khiến Terraform không còn phát hiện thuộc tính cần được quản lý. Hãy xử lý nguyên nhân ở nguồn dữ liệu hoặc chọn cơ chế lưu trữ phù hợp.

## Kiểm tra nguyên nhân khi plan thay đổi bất ngờ

Khi một plan xuất hiện diff dù mã HCL không đổi, có thể lần lượt kiểm tra:

- **Thời gian:** có `timestamp()` hoặc `plantimestamp()` trong thuộc tính được lưu lâu dài không? Giá trị đó có chủ ý thay đổi ở mỗi plan không?
- **Giá trị ngẫu nhiên:** có `uuid()` hoặc hàm tạo dữ liệu không ổn định được dùng trực tiếp trong thuộc tính resource không?
- **File cục bộ:** nội dung, checksum hoặc tập file có thay đổi trên runner không? Pipeline có checkout đúng commit không?
- **Data source:** truy vấn có trả về ID hoặc phiên bản mới không? API có thay đổi dữ liệu giữa hai lần đọc không?
- **External program:** chương trình có phụ thuộc vào thời gian, biến môi trường, thư mục làm việc hoặc dịch vụ bên ngoài không?
- **Refresh và drift:** tài nguyên thực tế có bị sửa ngoài Terraform không? Provider có trả về thuộc tính mới hoặc cách chuẩn hóa khác không?
- **Phụ thuộc unknown:** data source có bị trì hoãn đến apply do đầu vào chưa biết không? Các khóa `for_each` và số lượng `count` đã biết trước chưa?

`terraform console` có thể giúp thử các biểu thức với đầu vào hiện có. `terraform plan` cho thấy thay đổi mà Terraform dự kiến, còn `terraform providers` giúp kiểm tra provider được dùng trong cấu hình. Trong CI, có thể chạy plan hai lần với cùng commit và cùng đầu vào đã khóa; nếu kết quả khác nhau, cần kiểm tra nguồn dữ liệu động và môi trường chạy thay vì tự động chấp nhận diff.

## Kết luận

Hàm phụ thuộc thời gian như `timestamp()` và `plantimestamp()`, hàm đọc file như `file()` hoặc `filesha256()`, và data source truy vấn hệ thống bên ngoài đều có thể làm plan thay đổi dù mã HCL không đổi. Nguyên nhân là các giá trị đầu vào của biểu thức thay đổi theo thời gian, filesystem hoặc API. Để kiểm soát kết quả, cần phân biệt giá trị tạm thời với giá trị cần lưu lâu dài, pin dữ liệu triển khai quan trọng, quản lý file đầu vào bằng Git, giữ external data source chỉ đọc và review plan trước khi apply. Khi hiểu nguồn gốc của từng giá trị, nhóm có thể giảm diff không mong muốn và triển khai hạ tầng nhất quán hơn.
