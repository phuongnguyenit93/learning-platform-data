# Danh tính tài nguyên trong cấu hình và danh tính trên hệ thống đích

Khi quản lý hạ tầng bằng Infrastructure as Code (IaC), một tài nguyên thường có hai cách nhận diện. Trong mã cấu hình, nó có một địa chỉ logic để người vận hành tham chiếu và để công cụ IaC theo dõi. Trên hệ thống đích, chẳng hạn AWS, Azure, Google Cloud hoặc một nền tảng khác, nó có danh tính do hệ thống đó cấp hoặc quy định. Hai danh tính này liên hệ với nhau, nhưng không phải cùng một giá trị.

Phân biệt được chúng là điều cần thiết khi đọc state, tham chiếu tài nguyên, đổi tên hoặc di chuyển cấu hình, import tài nguyên có sẵn và xử lý kế hoạch thay đổi. Trong module **DEVOPS_IAC_FUNDAMENTALS**, mô hình này giúp IaC duy trì ánh xạ nhất quán giữa trạng thái mong muốn trong mã và tài nguyên thực tế, từ đó tái tạo môi trường có kiểm soát.

## Hai lớp danh tính

### Danh tính trong cấu hình

**Danh tính trong cấu hình (configuration identity)** là tên hoặc địa chỉ logic mà mã IaC dùng để chỉ đến một khai báo tài nguyên cụ thể. Nó thuộc về mô hình cấu hình và cách tổ chức mã. Địa chỉ này cho phép các phần khác của cấu hình tham chiếu đến tài nguyên mà không cần biết trước ID do hệ thống đích cấp.

Với Terraform, địa chỉ tài nguyên thường gồm:

- Đường dẫn module, nếu tài nguyên nằm trong một module con.
- Loại tài nguyên do provider định nghĩa, ví dụ `aws_vpc`.
- Tên cục bộ do người viết cấu hình đặt, ví dụ `main`.
- Chỉ số hoặc khóa của từng instance khi dùng `count` hoặc `for_each`.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = {
    app_a = "10.20.1.0/24"
    app_b = "10.20.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}
```

Các địa chỉ trong cấu hình là:

```text
aws_vpc.main
aws_subnet.private["app_a"]
aws_subnet.private["app_b"]
```

Đây là các địa chỉ logic của Terraform. `main`, `private`, `app_a` và `app_b` là tên do người viết cấu hình chọn; chúng không phải tên hoặc ID mà nhà cung cấp đám mây nhất thiết phải sử dụng.

### Danh tính trên hệ thống đích

**Danh tính trên hệ thống đích (remote identity)** là cách nền tảng thực tế nhận diện một đối tượng đã tồn tại. Nó thường là ID do API của nền tảng trả về, nhưng cũng có thể là ARN, tên tài nguyên, URI, hoặc một tập thuộc tính định danh tùy dịch vụ và provider.

Ví dụ, sau khi Terraform tạo VPC và hai subnet, AWS có thể trả về các ID như:

```text
VPC:     vpc-0a12bc34de56f7890
Subnet A: subnet-0123abcd4567ef890
Subnet B: subnet-0fedcba9876543210
```

Các giá trị này được hệ thống đích sử dụng để truy vấn, cập nhật hoặc xóa đối tượng tương ứng. Người viết cấu hình thường không tự đặt các ID đó. Provider nhận phản hồi từ API và lưu thông tin cần thiết vào state.

Remote ID không nhất thiết duy nhất trên toàn bộ mọi tài khoản và mọi vùng. Một ID có thể chỉ có ý nghĩa trong phạm vi tài khoản, project, subscription, vùng hoặc dịch vụ nhất định. Vì vậy, cần xét cả ngữ cảnh provider và phạm vi đích khi xác định một đối tượng thực tế.

## Terraform liên kết hai danh tính như thế nào?

Terraform dùng **state** để ghi nhận các đối tượng mà một địa chỉ trong cấu hình đang quản lý. Có thể hình dung mối liên kết cơ bản như sau:

```text
Địa chỉ trong cấu hình
  aws_subnet.private["app_a"]
            |
            | được state liên kết với
            v
Đối tượng trên AWS
  subnet-0123abcd4567ef890
```

State còn lưu nhiều thông tin khác như các thuộc tính đã đọc được, metadata của provider và dữ liệu phục vụ việc lập kế hoạch. Vì vậy, state không chỉ là một danh sách ID. Tuy nhiên, quan hệ giữa địa chỉ cấu hình và đối tượng từ xa là một trong những vai trò quan trọng nhất của nó.

Khi chạy `terraform plan`, Terraform đối chiếu cấu hình, state và thông tin hiện tại đọc từ hệ thống đích thông qua provider. Từ đó, công cụ xác định đối tượng nào cần tạo, cập nhật, giữ nguyên hoặc thay thế. Địa chỉ cấu hình giúp Terraform biết khai báo nào đang được xét; remote identity giúp provider tìm đúng đối tượng thực tế.

Ví dụ, cấu hình tham chiếu subnet thông qua địa chỉ logic:

```hcl
resource "aws_instance" "api" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
  subnet_id     = aws_subnet.private["app_a"].id
}
```

Biểu thức `aws_subnet.private["app_a"].id` tham chiếu thuộc tính `id` của tài nguyên đã khai báo. Người viết không cần chép cứng `subnet-0123abcd4567ef890` vào cấu hình. Terraform có thể xác định phụ thuộc và truyền ID thực tế do provider cung cấp.

## Đổi tên địa chỉ cấu hình không giống đổi danh tính tài nguyên thực tế

Giả sử một tài nguyên đang được quản lý dưới địa chỉ `aws_vpc.main`. Người viết đổi tên khối cấu hình thành `aws_vpc.production`:

```hcl
resource "aws_vpc" "production" {
  cidr_block = "10.20.0.0/16"
}
```

Địa chỉ cấu hình đã thay đổi, dù VPC hiện tại trên AWS vẫn là cùng một đối tượng. Nếu Terraform không được thông báo rằng địa chỉ cũ đã chuyển sang địa chỉ mới, kế hoạch có thể coi khai báo mới là tài nguyên cần tạo và địa chỉ cũ là tài nguyên cần hủy. Điều này có thể dẫn đến thay thế ngoài ý muốn.

Với Terraform hỗ trợ `moved` block, có thể khai báo việc chuyển địa chỉ:

```hcl
moved {
  from = aws_vpc.main
  to   = aws_vpc.production
}
```

Khai báo này cho Terraform biết tài nguyên được quản lý ở địa chỉ cũ nay được quản lý ở địa chỉ mới. Nó giúp di chuyển liên kết trong state mà không yêu cầu tạo một VPC mới chỉ vì đổi tên logic. Với các phiên bản hoặc tình huống phù hợp khác, có thể dùng `terraform state mv`; thao tác state cần được thực hiện có kiểm soát và trên đúng backend/workspace.

Ngược lại, địa chỉ cấu hình có thể giữ nguyên trong khi remote identity thay đổi. Ví dụ, khi một thay đổi thuộc tính buộc Terraform thay thế máy ảo, địa chỉ `aws_instance.api` vẫn có thể giữ nguyên nhưng ID máy ảo mới sẽ khác ID cũ. Địa chỉ trả lời câu hỏi “khai báo nào trong cấu hình đang quản lý tài nguyên này?”, còn remote identity trả lời “đối tượng cụ thể nào đang tồn tại trên nền tảng?”.

## `count`, `for_each` và tính ổn định của địa chỉ

Khi một khối tài nguyên tạo nhiều instance, chỉ tên khối là chưa đủ để xác định từng instance. Terraform bổ sung chỉ số hoặc khóa vào địa chỉ.

Với `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
```

Hai địa chỉ là `aws_instance.worker[0]` và `aws_instance.worker[1]`. Chỉ số được gắn với vị trí trong danh sách instance. Nếu danh sách đầu vào thay đổi thứ tự hoặc một phần tử bị xóa ở giữa, ý nghĩa của các chỉ số có thể thay đổi và gây ra kế hoạch cập nhật hoặc thay thế ngoài dự kiến.

Với `for_each`:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api    = "t3.small"
    batch  = "t3.medium"
  }

  ami           = "ami-0123456789abcdef0"
  instance_type = each.value
}
```

Các địa chỉ là `aws_instance.worker["api"]` và `aws_instance.worker["batch"]`. Khóa chuỗi trở thành một phần của địa chỉ. Khóa có ý nghĩa và ổn định thường giúp theo dõi instance rõ ràng hơn khi tập hợp được bổ sung hoặc thay đổi.

Nếu đổi khóa `api` thành `service-api`, địa chỉ cấu hình cũng đổi. Terraform cần được hướng dẫn di chuyển địa chỉ cũ sang địa chỉ mới nếu đó vẫn là cùng một đối tượng cần tiếp tục quản lý:

```hcl
moved {
  from = aws_instance.worker["api"]
  to   = aws_instance.worker["service-api"]
}
```

Hãy chọn khóa dựa trên danh tính nghiệp vụ hoặc vai trò ổn định của instance, chẳng hạn `api`, `batch` hoặc `private-a`. Tránh dùng giá trị có thể thay đổi thường xuyên như vị trí tạm thời trong danh sách nếu việc đổi vị trí không có nghĩa là muốn thay tài nguyên.

## Quản lý tài nguyên đã tồn tại bằng import

Một tài nguyên có thể đã được tạo thủ công hoặc bởi một hệ thống khác trước khi đưa IaC vào quản lý. Trong trường hợp đó, remote identity đã tồn tại nhưng state của Terraform chưa có liên kết với địa chỉ cấu hình tương ứng.

Quy trình import khái quát gồm:

1. Viết khai báo tài nguyên với địa chỉ logic mong muốn.
2. Xác định đúng remote ID và đúng ngữ cảnh provider, tài khoản, project hoặc vùng.
3. Import đối tượng từ xa vào địa chỉ cấu hình tương ứng.
4. Chạy plan, điều chỉnh cấu hình để phản ánh trạng thái mong muốn và rà soát mọi thay đổi được đề xuất.

Ví dụ với cú pháp import block:

```hcl
import {
  to = aws_vpc.production
  id = "vpc-0a12bc34de56f7890"
}
```

Trong ví dụ này, `to` là địa chỉ trong cấu hình; `id` là danh tính của VPC trên hệ thống đích. Import tạo liên kết quản lý trong state, không phải lệnh tạo một VPC mới. Sau import, vẫn cần kiểm tra cấu hình và kế hoạch để tránh Terraform đề xuất thay đổi không mong muốn. Cú pháp và khả năng import cụ thể phụ thuộc provider và phiên bản Terraform.

Một đối tượng từ xa không nên bị gắn đồng thời vào nhiều địa chỉ quản lý độc lập trong cùng hoặc các state khác nhau nếu các quy trình đó cùng định thay đổi vòng đời của nó. Nhiều chủ thể cùng quản lý một đối tượng có thể tạo ra các kế hoạch xung đột, ghi đè cấu hình hoặc xóa nhầm tài nguyên. Hãy xác định rõ một chủ sở hữu state cho mỗi tài nguyên được quản lý.

## Phân biệt các thao tác thường gặp

| Thao tác | Danh tính cấu hình | Danh tính trên hệ thống đích | Ý nghĩa |
| --- | --- | --- | --- |
| Đổi tên `aws_vpc.main` thành `aws_vpc.production` và khai báo `moved` | Thay đổi | Giữ nguyên | Chuyển địa chỉ quản lý cho cùng đối tượng |
| Thay thế máy ảo do thay đổi không thể cập nhật tại chỗ | Giữ nguyên | Thay đổi | Cùng địa chỉ quản lý một đối tượng mới |
| Import một VPC có sẵn | Địa chỉ mới được khai báo hoặc chọn | Đã tồn tại từ trước | Tạo liên kết giữa state và đối tượng thực tế |
| Đổi khóa `for_each` | Thay đổi | Có thể vẫn là cùng đối tượng nếu được di chuyển đúng | Thay đổi địa chỉ instance trong cấu hình |
| Xóa khai báo mà không chuyển hoặc giữ tài nguyên trong state | Bị loại bỏ | Có thể bị hủy theo kế hoạch | Có nguy cơ xóa đối tượng từ xa nếu Terraform vẫn quản lý nó |

## Các lỗi dễ gặp và cách phòng tránh

**Nhầm tên cục bộ với ID từ xa.** Tên `aws_vpc.main` do cấu hình đặt, còn `vpc-...` do AWS trả về. Không dùng tên logic như thể nó là ID API, và không giả định ID từ xa có thể được tự tạo tùy ý.

**Đổi tên tài nguyên rồi áp dụng ngay.** Việc đổi nhãn hoặc đường dẫn module có thể làm thay đổi địa chỉ trong state. Trước khi apply, cần đọc plan và dùng `moved` block hoặc thao tác di chuyển state phù hợp nếu đây là refactor cùng một tài nguyên.

**Chọn khóa instance không ổn định.** Với `for_each`, khóa là một phần địa chỉ. Với `count`, chỉ số phụ thuộc thứ tự. Hãy cân nhắc ý nghĩa của khóa và tác động khi danh sách thay đổi.

**Import nhầm đối tượng hoặc nhầm phạm vi.** Một ID nhìn có vẻ hợp lệ vẫn có thể thuộc tài khoản, project hoặc vùng khác. Kiểm tra provider, thông tin xác thực và phạm vi đích trước khi import.

**Cho nhiều state cùng quản lý một đối tượng.** Điều này có thể tạo ra hai nguồn cấu hình cạnh tranh. Xác định quyền sở hữu rõ ràng và dùng cơ chế chia sẻ đầu ra hoặc tham chiếu phù hợp giữa các state.

**Sửa state bằng tay.** State chứa cấu trúc và metadata mà Terraform cần để quản lý tài nguyên. Không chỉnh sửa trực tiếp nội dung state bằng trình soạn thảo thông thường. Dùng các lệnh state được hỗ trợ, sao lưu và khóa state theo quy trình phù hợp.

## Quy trình kiểm tra trước khi thay đổi danh tính

Trước một lần đổi tên, chuyển module, thay khóa `for_each` hoặc import, hãy thực hiện các bước sau:

1. Xác định địa chỉ hiện tại và địa chỉ dự kiến của tài nguyên.
2. Xác nhận remote identity, provider và phạm vi tài khoản/vùng của đối tượng thực tế.
3. Xác định mục tiêu là tiếp tục quản lý cùng một đối tượng hay chủ ý tạo đối tượng mới.
4. Nếu là cùng đối tượng, khai báo việc di chuyển địa chỉ hoặc import đúng cách để giữ liên kết state.
5. Chạy `terraform plan` và đọc kỹ các thao tác tạo, cập nhật, thay thế, hủy hoặc import.
6. Chỉ áp dụng khi kế hoạch phản ánh đúng ý định và đã được rà soát theo quy trình của môi trường.

Khi đọc một địa chỉ như `module.network.aws_subnet.private["app_a"]`, hãy xem đó là tên định vị tài nguyên trong mô hình cấu hình. Khi đọc một giá trị như `subnet-0123abcd4567ef890`, hãy xem đó là định danh của đối tượng ở hệ thống đích trong một phạm vi provider cụ thể. State giữ mối liên hệ giữa hai lớp này; quản lý chính xác mối liên hệ đó giúp IaC refactor, import và thay đổi hạ tầng mà vẫn kiểm soát được vòng đời tài nguyên.
