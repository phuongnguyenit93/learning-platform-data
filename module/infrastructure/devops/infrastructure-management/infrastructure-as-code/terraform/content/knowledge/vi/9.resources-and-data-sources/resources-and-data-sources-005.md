# Phân biệt tạo mới tài nguyên với tham chiếu tài nguyên bên ngoài

Khi viết Terraform, cần xác định rõ đối tượng nào cấu hình sẽ quản lý vòng đời và đối tượng nào chỉ cần đọc thông tin để sử dụng. Resource block mô tả một đối tượng hạ tầng Terraform quản lý: tạo mới nếu chưa có trong state, cập nhật khi cấu hình thay đổi và có thể xóa khi cấu hình yêu cầu. Data source block truy vấn thông tin từ provider về một đối tượng hoặc dữ liệu đã tồn tại; Terraform dùng kết quả đó làm đầu vào cho cấu hình khác.

Chọn sai giữa resource và data source có thể dẫn đến quản lý trùng một đối tượng, tạo nhầm tài nguyên, hoặc để cấu hình phụ thuộc vào dữ liệu không ổn định. Bài học này hướng dẫn cách nhận diện quyền sở hữu, viết cấu hình cho hai trường hợp, nối dependency và đưa một tài nguyên có sẵn vào quản lý Terraform khi thật sự cần.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt resource và data source theo vai trò quản lý vòng đời.
- Nhận biết khi nào cần tạo đối tượng mới và khi nào chỉ cần đọc thông tin hiện có.
- Viết resource block và data source block bằng HCL.
- Tham chiếu đúng địa chỉ `resource` và `data` trong biểu thức.
- Hiểu cách Terraform đọc data source trong plan/apply và xây dựng dependency graph.
- Nhận biết rủi ro khi nhiều state cùng quản lý một đối tượng.
- Phân biệt đọc tài nguyên bên ngoài bằng data source với import tài nguyên vào state.
- Kiểm tra plan để tránh tạo, thay thế hoặc xóa tài nguyên ngoài dự kiến.

## 2. Resource và data source giải quyết hai nhu cầu khác nhau

### 2.1. Resource: quản lý vòng đời đối tượng

Resource block khai báo một đối tượng mà Terraform chịu trách nhiệm quản lý thông qua provider. Ví dụ, một VPC, subnet, máy ảo, bucket hoặc bản ghi DNS có thể được mô tả bằng resource tương ứng.

```hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "application-vpc"
    Environment = "dev"
    ManagedBy   = "Terraform"
  }
}
```

Trong ví dụ, `aws_vpc` là loại resource do AWS provider cung cấp, còn `application` là tên định danh trong cấu hình hiện tại. Terraform dùng resource address `aws_vpc.application` để theo dõi đối tượng trong state.

Khi chạy plan/apply, Terraform so sánh cấu hình, state và thông tin đọc từ provider để xác định cần tạo, cập nhật, thay thế hay xóa đối tượng. Resource block thể hiện ý định quản lý vòng đời của đối tượng đó.

### 2.2. Data source: đọc thông tin đã tồn tại

Data source block yêu cầu provider truy vấn một đối tượng hoặc thông tin mà cấu hình cần dùng. Data source không yêu cầu Terraform tạo, cập nhật hay xóa đối tượng được truy vấn.

```hcl
variable "shared_vpc_id" {
  type        = string
  description = "ID của VPC đã được nền tảng dùng chung tạo trước"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

Ở đây, Terraform đọc VPC có ID được cung cấp. Cấu hình có thể sử dụng các thuộc tính như `data.aws_vpc.shared.cidr_block`, `data.aws_vpc.shared.id` hoặc `data.aws_vpc.shared.tags` mà không sở hữu vòng đời của VPC.

### 2.3. So sánh nhanh

| Tiêu chí | Resource | Data source |
|---|---|---|
| Mục đích | Quản lý vòng đời đối tượng | Đọc thông tin từ provider |
| Khối HCL | `resource` | `data` |
| Địa chỉ tham chiếu | `aws_vpc.application` | `data.aws_vpc.shared` |
| Tạo đối tượng | Có thể tạo khi chưa tồn tại trong state | Không tạo đối tượng được truy vấn |
| Cập nhật/xóa đối tượng | Có thể thực hiện theo cấu hình và lifecycle | Không quản lý cập nhật/xóa đối tượng nguồn |
| Vai trò trong state | Lưu binding và metadata quản lý resource | Lưu kết quả truy vấn để Terraform dùng trong cấu hình |
| Trường hợp thường gặp | Tài nguyên do stack này chịu trách nhiệm | VPC dùng chung, AMI có sẵn, vùng khả dụng, danh tính tài khoản |

Điểm phân biệt quan trọng là trách nhiệm quản lý. Resource không đơn thuần là “đối tượng mới”; nó là đối tượng Terraform được giao quản lý. Data source không đơn thuần là “đối tượng cũ”; nó là cách đọc dữ liệu mà cấu hình không quản lý vòng đời.

## 3. Tạo resource mới và sử dụng trực tiếp kết quả

Khi một stack chịu trách nhiệm tạo một đối tượng, hãy khai báo resource và tham chiếu trực tiếp thuộc tính của nó ở những resource phụ thuộc.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "application" {
  vpc_id            = aws_vpc.application.id
  cidr_block        = "10.40.1.0/24"
  availability_zone = "ap-southeast-1a"

  tags = {
    Name = "application-subnet"
  }
}
```

Biểu thức `aws_vpc.application.id` vừa cung cấp VPC ID cho subnet vừa tạo dependency ngầm. Terraform hiểu rằng VPC phải tồn tại trước khi tạo subnet. Không cần truy vấn lại VPC bằng data source sau khi vừa tạo nó trong cùng cấu hình.

Khi resource được tham chiếu trực tiếp, Terraform có thể xây dựng đồ thị phụ thuộc chính xác và truyền các giá trị chưa biết ở plan sang bước apply. Đây là cách rõ ràng nhất khi cả hai đối tượng thuộc cùng một cấu hình quản lý.

### 3.1. Vì sao không nên truy vấn lại resource vừa tạo?

Một cấu hình đôi khi tạo VPC bằng resource rồi tìm lại VPC đó qua data source bằng tag hoặc ID. Việc này thường không mang lại lợi ích: Terraform đã có địa chỉ resource và thuộc tính cần dùng. Truy vấn thêm tạo một đường phụ thuộc và một điểm có thể không khớp nếu điều kiện lọc thay đổi.

Ưu tiên tham chiếu trực tiếp:

```hcl
# Ưu tiên khi VPC được tạo trong cùng cấu hình
resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.2.0/24"
}
```

Dùng data source khi đối tượng thuộc một stack, nhóm hoặc hệ thống khác và cấu hình hiện tại chỉ cần đọc thông tin của nó.

## 4. Tham chiếu tài nguyên bên ngoài bằng data source

### 4.1. Tìm đối tượng theo ID

Khi đã biết định danh duy nhất của đối tượng, dùng thuộc tính ID nếu data source hỗ trợ:

```hcl
variable "shared_vpc_id" {
  type = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = "10.80.10.0/24"
  availability_zone = "ap-southeast-1a"
}
```

Resource subnet do cấu hình hiện tại quản lý; VPC là tài nguyên dùng chung được đọc qua data source. Biểu thức `data.aws_vpc.shared.id` cho thấy rõ nguồn dữ liệu và tránh nhầm với resource do module tạo.

### 4.2. Tìm đối tượng theo điều kiện

Một số data source cho phép lọc theo tag, tên, trạng thái hoặc thuộc tính. Ví dụ, đọc subnet đã được đánh dấu để dùng cho workload:

```hcl
data "aws_subnet" "application" {
  filter {
    name   = "tag:Role"
    values = ["application"]
  }

  filter {
    name   = "tag:Environment"
    values = ["shared"]
  }
}
```

Điều kiện lọc phải đủ cụ thể để trả về đúng một đối tượng nếu data source mong đợi một kết quả. Nếu có nhiều đối tượng phù hợp hoặc không có đối tượng nào, provider có thể báo lỗi. Không dựa vào một tag chung như `Name` nếu tag đó không duy nhất trong phạm vi truy vấn.

Với data source trả về collection, hãy kiểm tra số lượng phần tử và khóa trước khi dùng. Nếu cần một đối tượng cụ thể, dùng ID ổn định hoặc lọc theo các thuộc tính thực sự xác định duy nhất.

### 4.3. Đọc thông tin nền tảng không phải resource cụ thể

Data source còn có thể đọc dữ liệu do provider cung cấp như danh tính tài khoản, region hiện tại, availability zones hoặc AMI phù hợp:

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name
  zones      = data.aws_availability_zones.available.names
}
```

Các data source này giúp cấu hình nhận biết môi trường thực thi mà không hard-code những giá trị có thể thay đổi theo tài khoản hoặc region.

## 5. Địa chỉ tham chiếu và cách dùng thuộc tính

Resource và data source có namespace khác nhau. Cần dùng đúng địa chỉ khi tham chiếu:

| Loại block | Cú pháp | Ví dụ |
|---|---|---|
| Resource | `<TYPE>.<NAME>.<ATTRIBUTE>` | `aws_vpc.application.id` |
| Data source | `data.<TYPE>.<NAME>.<ATTRIBUTE>` | `data.aws_vpc.shared.id` |
| Child module output | `module.<LABEL>.<OUTPUT>` | `module.network.vpc_id` |

Ví dụ nối một VPC dùng chung với một resource mới:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application workload"
  vpc_id      = data.aws_vpc.shared.id
}
```

`aws_security_group.application` được quản lý trong state của cấu hình này. `data.aws_vpc.shared` chỉ cung cấp thông tin về VPC hiện có. Cách đặt tên `shared`, `existing` hoặc `current` có thể giúp người đọc nhận biết nguồn dữ liệu, nhưng quan trọng nhất vẫn là địa chỉ và mô tả chính xác.

## 6. Khi nào data source được đọc?

### 6.1. Đọc trong giai đoạn plan

Terraform thường đọc data source trong quá trình plan khi tất cả đối số cần thiết đã biết. Kết quả có thể được đưa vào plan để người dùng review các thay đổi phụ thuộc vào dữ liệu đó.

Ví dụ, nếu `shared_vpc_id` là input variable có giá trị rõ ràng trước plan, provider có thể đọc VPC ngay trong plan:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  description = "CIDR của VPC dùng chung"
  value       = data.aws_vpc.shared.cidr_block
}
```

### 6.2. Trì hoãn đọc đến apply

Nếu đối số của data source phụ thuộc vào giá trị chỉ biết sau khi tạo hoặc cập nhật resource, Terraform có thể trì hoãn truy vấn đến apply. Khi đó kết quả data source sẽ hiện là chưa biết trong plan.

Ví dụ sau minh họa một data source phụ thuộc vào ID của resource vừa được tạo; trong thực tế nếu resource đã có thuộc tính cần dùng, nên tham chiếu trực tiếp thuộc tính đó thay vì truy vấn lại:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.90.0.0/16"
}

data "aws_vpc" "lookup" {
  id = aws_vpc.application.id
}
```

Trong ví dụ này, `aws_vpc.application.id` chưa biết cho đến khi tạo VPC, nên data source có thể được đọc trong apply. Đây là minh họa về thời điểm đọc; trong cấu hình thật, dùng `aws_vpc.application.cidr_block` hoặc `.id` trực tiếp sẽ đơn giản và rõ hơn.

### 6.3. `depends_on` với data source

Data source hỗ trợ `depends_on` khi có dependency thực tế không thể hiện qua các đối số truy vấn. Ví dụ, một data source tìm kiếm đối tượng theo bộ lọc cố định có thể cần đợi một resource khác hoàn tất thao tác tạo hoặc cập nhật metadata làm thay đổi kết quả truy vấn. Khi đó `depends_on` biểu đạt quan hệ mà các đối số của data source không thể hiện.

Chỉ thêm dependency trong trường hợp như vậy và xác định đúng resource cần chờ. Không thêm `depends_on` chỉ để “chắc chắn”: dependency tường minh quá rộng có thể làm kết quả data source chỉ được biết ở apply và khiến plan kém chi tiết. Nếu data source đã tham chiếu thuộc tính của resource trong đối số, Terraform thường suy ra dependency từ biểu thức đó.


## 7. Data source không quản lý vòng đời đối tượng nguồn

Kết quả data source có thể được lưu trong state để Terraform biết dữ liệu đã đọc và sử dụng nó ở lần đánh giá tiếp theo. Tuy nhiên, việc có dữ liệu trong state không có nghĩa Terraform sở hữu vòng đời của đối tượng được truy vấn.

Ví dụ, khi đọc VPC qua `data.aws_vpc.shared`, Terraform không được quyền xóa VPC đó chỉ vì khối data source bị xóa khỏi cấu hình. Data source không tạo resource address quản lý vòng đời như `aws_vpc.shared`.

Khi cấu hình không còn dùng data source, Terraform ngừng truy vấn nó; đối tượng nguồn vẫn tồn tại và tiếp tục do chủ sở hữu hiện tại quản lý. Việc thay đổi hoặc xóa đối tượng nguồn phải được thực hiện bởi hệ thống hoặc stack chịu trách nhiệm quản lý nó.

## 8. Import: khi muốn nhận quản lý một đối tượng đã tồn tại

Đọc đối tượng bên ngoài bằng data source và nhận quản lý đối tượng đó bằng resource là hai mục tiêu khác nhau. Nếu tổ chức quyết định chuyển quyền quản lý một đối tượng hiện có sang Terraform, cần khai báo resource và import đối tượng vào state.

### 8.1. Khi nào nên import?

Import phù hợp khi:

- Tài nguyên đã tồn tại và tổ chức muốn Terraform quản lý thay đổi của nó từ nay về sau.
- Tài nguyên hiện do thao tác thủ công hoặc công cụ khác quản lý và có kế hoạch chuyển quyền sở hữu rõ ràng.
- Cần đưa một phần hạ tầng hiện có vào một state Terraform được chỉ định.

Không import chỉ để đọc ID hoặc thuộc tính của một tài nguyên dùng chung. Nếu stack hiện tại không được giao quản lý vòng đời đối tượng đó, data source là lựa chọn phù hợp.

### 8.2. Khai báo resource và import

Trước khi import, khai báo resource block mô tả đối tượng cần quản lý. Với Terraform hỗ trợ import block (Terraform 1.5 trở lên), có thể mô tả thao tác import trong cấu hình:

```hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.100.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "shared-platform-vpc"
  }
}

import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}
```

ID ở trên chỉ là giá trị minh họa. Phải dùng ID thực của đối tượng trong đúng tài khoản và region. Chạy `terraform plan` để review thao tác import và mọi thay đổi cấu hình dự kiến; chỉ apply sau khi xác nhận Terraform sẽ gắn đúng đối tượng và không đề xuất cập nhật ngoài ý muốn.

### 8.3. Import bằng CLI

Có thể dùng lệnh `terraform import` trong các quy trình phù hợp:

```bash
terraform import aws_vpc.existing vpc-0123456789abcdef0
```

Lệnh import CLI gắn đối tượng hiện có vào địa chỉ resource trong state. Nó không tự tạo đầy đủ cấu hình `.tf`; người vận hành vẫn phải viết resource block phản ánh thuộc tính mong muốn và chạy plan để đối chiếu.

Import không đồng nghĩa với tạo bản sao. Một đối tượng không nên được quản lý đồng thời bởi nhiều state độc lập, vì các state có thể đưa ra các thay đổi xung đột hoặc xóa đối tượng mà bên kia vẫn dùng.

### 8.4. Chuyển từ data source sang resource

Nếu một tài nguyên ban đầu chỉ được đọc bằng data source nhưng sau đó được giao cho stack này quản lý, hãy lập kế hoạch chuyển đổi quyền sở hữu. Không giữ data source và resource như hai cơ chế quản lý độc lập cho cùng một đối tượng nếu điều đó gây nhập nhằng hoặc tạo dependency vòng.

Xác định state đích, resource address, cấu hình thực tế, quyền truy cập và quy trình import. Trước khi apply, review plan để đảm bảo Terraform nhận đúng đối tượng hiện có thay vì đề xuất tạo một đối tượng mới.

## 9. Tránh quản lý trùng và nhầm quyền sở hữu

### 9.1. Một đối tượng chỉ nên có một chủ sở hữu quản lý

Trong kiến trúc nhiều stack, cần xác định rõ stack nào quản lý vòng đời của từng tài nguyên. Stack khác có thể đọc thông tin qua data source hoặc nhận ID qua output/module interface.

Ví dụ:

```text
platform-network stack
  resource "aws_vpc" "shared"
       |
       +---- quản lý VPC và subnet nền tảng
       |
       +---- công bố VPC ID qua output
                    |
                    v
application stack
  data "aws_vpc" "shared"
       |
       +---- đọc VPC hiện có
       |
       +---- tạo security group và workload riêng
```

Ở đây, stack nền tảng quản lý VPC; stack ứng dụng chỉ tham chiếu VPC. Nếu stack ứng dụng cũng khai báo resource cho cùng VPC và import vào state riêng, hai state sẽ cùng tuyên bố quản lý một đối tượng và có thể xung đột.

### 9.2. Dùng output khi có thể, data source khi cần truy vấn

Nếu một root module gọi child module trong cùng cấu hình, ưu tiên dùng output của module đó. Nếu hai stack độc lập và không có kênh truyền giá trị trực tiếp, data source có thể tra cứu đối tượng theo ID hoặc thuộc tính ổn định.

Trong môi trường tổ chức, output qua remote state có thể là một lựa chọn để chia sẻ dữ liệu giữa các cấu hình Terraform. Cần cấp quyền đọc state tối thiểu vì remote state có thể chứa nhiều dữ liệu nhạy cảm hơn những output mà người tiêu dùng thực sự cần. Khi chỉ cần vài thuộc tính công khai, một registry hoặc hệ thống cấu hình chuyên dụng có thể là ranh giới chia sẻ phù hợp hơn.

### 9.3. Tài nguyên do bên ngoài Terraform thay đổi

Data source đọc trạng thái hiện tại từ provider tại thời điểm truy vấn. Nếu chủ sở hữu bên ngoài thay đổi VPC, subnet hoặc policy, lần plan tiếp theo có thể nhận giá trị mới. Các resource phụ thuộc có thể vì vậy tạo ra một plan khác.

Điều này là bình thường khi phụ thuộc vào tài nguyên dùng chung, nhưng cần được tính đến trong quy trình vận hành. Ghi rõ bên sở hữu, nguồn dữ liệu, tiêu chí lọc và tác động khi đối tượng thay đổi. Với ID ổn định và hợp đồng giữa các nhóm, ưu tiên dùng định danh rõ ràng thay vì tìm theo một tag có thể bị đổi.

## 10. Phát hiện drift và kiểm tra thay đổi

Resource và data source tham gia vào quá trình refresh theo cách khác nhau:

- Với resource được quản lý, Terraform đọc trạng thái thực tế để so sánh với state và cấu hình, từ đó phát hiện drift hoặc thay đổi cần thực hiện.
- Với data source, Terraform truy vấn dữ liệu từ provider để cập nhật thông tin mà biểu thức phụ thuộc đang sử dụng.

Ví dụ, nếu một người thay đổi CIDR hoặc tags của VPC dùng chung ngoài Terraform, data source có thể đọc giá trị mới trong lần plan sau. Stack ứng dụng cần xem xét tác động đến resource của nó. Nếu resource do chính stack này quản lý bị sửa ngoài console, plan có thể đề xuất khôi phục thuộc tính theo cấu hình.

Không coi data source là cơ chế phát hiện và sửa drift cho đối tượng nguồn. Nó chỉ cung cấp dữ liệu. Quy trình khắc phục drift thuộc về stack hoặc hệ thống chịu trách nhiệm quản lý tài nguyên đó.

### 10.1. Đọc plan trước khi apply

Khi dùng data source, xem phần đọc dữ liệu và các thay đổi của resource phụ thuộc. Kiểm tra:

- Data source có truy vấn đúng tài khoản, region và đối tượng không?
- Bộ lọc có đủ cụ thể và trả đúng đối tượng không?
- Giá trị data source có thay đổi so với lần chạy trước không?
- Resource được quản lý có thay đổi vì dữ liệu mới không?
- Có thao tác xóa hoặc thay thế ngoài dự kiến không?
- Đối tượng nguồn có chủ sở hữu khác và có quy trình thông báo thay đổi không?

Plan có thể hiển thị dữ liệu chưa biết nếu data source được trì hoãn đến apply. Nếu thay đổi có rủi ro cao, tìm cách cung cấp các định danh ổn định trước plan để tăng khả năng review.

## 11. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng resource cho VPC do stack khác quản lý | Có nguy cơ quản lý trùng hoặc tạo đối tượng mới | Dùng data source nếu chỉ cần đọc thông tin |
| Dùng data source cho đối tượng stack cần quản lý | Stack không quản lý lifecycle và khó kiểm soát thay đổi | Khai báo resource và xác định quy trình import nếu đối tượng đã tồn tại |
| Truy vấn lại resource vừa tạo | Tăng độ phức tạp và có thể tạo truy vấn không cần thiết | Tham chiếu trực tiếp `resource.address.attribute` |
| Bộ lọc data source quá rộng | Có thể trả nhiều kết quả hoặc không xác định đúng đối tượng | Dùng ID hoặc điều kiện đủ cụ thể |
| Quên namespace `data` | Tham chiếu sai địa chỉ trong HCL | Dùng `data.<TYPE>.<NAME>.<ATTRIBUTE>` |
| Cho rằng xóa data block sẽ xóa đối tượng nguồn | Hiểu sai quyền sở hữu | Nhớ rằng data source chỉ đọc dữ liệu |
| Import một đối tượng vào hai state | Hai state có thể cùng thay đổi hoặc xóa một đối tượng | Chỉ định một state quản lý vòng đời |
| Không review plan sau khi data source thay đổi | Resource phụ thuộc có thể đổi ngoài dự kiến | Kiểm tra giá trị truy vấn và toàn bộ thay đổi trong plan |
| Dùng `depends_on` rộng không cần thiết | Data source có thể bị trì hoãn đến apply, plan ít thông tin hơn | Dựa vào dependency qua biểu thức khi có thể |

## 12. Quy trình chọn resource hay data source

Trước khi viết block, trả lời các câu hỏi sau:

1. Stack hiện tại có được giao trách nhiệm tạo, cập nhật và xóa đối tượng này không?
2. Đối tượng đã tồn tại và do một nhóm hoặc hệ thống khác quản lý chưa?
3. Cấu hình chỉ cần một vài thuộc tính để tạo resource phụ thuộc hay cần nhận quản lý lifecycle?
4. Nếu đối tượng đã tồn tại nhưng cần chuyển sang Terraform, state nào sẽ là chủ sở hữu sau import?
5. Định danh hoặc bộ lọc nào bảo đảm đọc đúng đối tượng?
6. Nếu dữ liệu nguồn thay đổi, resource phụ thuộc sẽ phản ứng thế nào?

Có thể biểu diễn lựa chọn cơ bản như sau:

```mermaid
flowchart TD
  A[Đã xác định đối tượng cần dùng] --> B{Stack này quản lý lifecycle?}
  B -- Có --> C{Đối tượng đã tồn tại ngoài state?}
  C -- Không --> D[Khai báo resource để tạo và quản lý]
  C -- Có --> E[Xác nhận quyền sở hữu và import vào một state]
  B -- Không --> F[Chỉ cần đọc thuộc tính?]
  F -- Có --> G[Khai báo data source]
  F -- Không --> H[Xác định lại ranh giới module và nhu cầu]
  G --> I[Review dữ liệu và plan phụ thuộc]
  D --> I
  E --> I
```

## 13. Lộ trình thực hành

Có thể thực hành trong một tài khoản sandbox theo các bước:

| Chặng | Việc thực hiện | Kết quả cần xác nhận |
|---|---|---|
| 1. Tạo tài nguyên | Khai báo VPC resource và subnet resource phụ thuộc | Plan cho thấy VPC được tạo trước subnet |
| 2. Đọc tài nguyên có sẵn | Dùng data source đọc VPC theo ID | Output hiển thị đúng CIDR và ID |
| 3. Tạo tài nguyên phụ thuộc | Tạo security group trong VPC được đọc | Resource mới dùng đúng `data.aws_vpc.shared.id` |
| 4. Thử bộ lọc | Truy vấn subnet hoặc AMI theo điều kiện cụ thể | Bộ lọc trả đúng đối tượng hoặc báo lỗi rõ ràng |
| 5. Quan sát thời điểm đọc | Dùng đối số đã biết và đối số phụ thuộc resource | Phân biệt data source đọc ở plan và bị trì hoãn đến apply |
| 6. Thử import an toàn | Dùng tài nguyên thử nghiệm đã có và import vào state riêng | Plan sau import không đề xuất tạo bản sao hoặc thay đổi ngoài ý muốn |
| 7. Kiểm tra drift | Thay đổi có kiểm soát một thuộc tính bên ngoài Terraform | Phân biệt cách resource và data source phản ánh thay đổi |

Không thực hiện import trên tài nguyên production hoặc tài nguyên do nhóm khác quản lý nếu chưa có quy trình chuyển giao rõ ràng. Bài tập import nên dùng đối tượng sandbox có thể khôi phục và state riêng.

## 14. Checklist review

- [ ] Đã xác định rõ ai sở hữu vòng đời của từng đối tượng.
- [ ] Resource chỉ được dùng cho đối tượng mà cấu hình này chịu trách nhiệm quản lý.
- [ ] Data source chỉ được dùng để đọc dữ liệu cần thiết từ provider.
- [ ] Không truy vấn lại resource vừa tạo khi có thể tham chiếu trực tiếp.
- [ ] Địa chỉ resource và data source dùng đúng namespace.
- [ ] Bộ lọc data source đủ cụ thể và có kết quả xác định.
- [ ] Dependency được thể hiện bằng tham chiếu; `depends_on` chỉ thêm khi có quan hệ ẩn thực sự.
- [ ] Đã đánh giá thời điểm data source được đọc và các giá trị chưa biết trong plan.
- [ ] Không có hai state cùng quản lý một đối tượng.
- [ ] Import chỉ được thực hiện khi đã xác định state đích và quyền sở hữu.
- [ ] Plan được review để phát hiện tạo, cập nhật, thay thế hoặc xóa ngoài dự kiến.
- [ ] Tài liệu ghi rõ nguồn dữ liệu và chủ sở hữu của tài nguyên dùng chung.

## 15. Câu hỏi tự đánh giá

1. Resource block và data source block khác nhau ở trách nhiệm nào?
2. Vì sao nên tham chiếu trực tiếp resource vừa tạo thay vì truy vấn lại bằng data source?
3. Cú pháp tham chiếu thuộc tính của data source là gì?
4. Điều gì xảy ra nếu data source được lọc theo một tag không duy nhất?
5. Trong trường hợp nào Terraform trì hoãn đọc data source đến apply?
6. Vì sao `depends_on` không nên được thêm một cách tùy tiện vào data source?
7. Data source có xóa đối tượng nguồn khi bị bỏ khỏi cấu hình không?
8. Import khác việc đọc đối tượng bằng data source như thế nào?
9. Vì sao một đối tượng không nên được quản lý bởi hai state độc lập?
10. Khi tài nguyên dùng chung thay đổi ngoài Terraform, stack phụ thuộc cần kiểm tra những gì?

Người học sẵn sàng cho bài thực hành tiếp theo khi có thể xác định đúng quyền sở hữu của một đối tượng, chọn resource hoặc data source phù hợp, giải thích dependency trong plan và trình bày quy trình import an toàn khi cần chuyển giao quản lý.
