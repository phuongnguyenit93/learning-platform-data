# Mối quan hệ giữa cấu hình, trạng thái mong muốn, state và hạ tầng thực tế

Terraform quản lý hạ tầng bằng cách so sánh điều người vận hành khai báo với những gì Terraform đã ghi nhận và những gì đang tồn tại trên nền tảng đích. Để đọc đúng kết quả `plan`, xử lý thay đổi ngoài dự kiến và tránh làm mất quyền quản lý tài nguyên, cần phân biệt bốn khái niệm: **cấu hình**, **trạng thái mong muốn**, **state** và **hạ tầng thực tế**.

Đây là nền tảng cho quy trình quản lý hạ tầng bằng Terraform và HCL: cấu hình mô tả tài nguyên cần có; provider giao tiếp với API của nền tảng; state giữ ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng từ xa; còn `plan` và `apply` giúp biến chênh lệch đã được xem xét thành thay đổi có kiểm soát.

## 1. Bốn khái niệm cần phân biệt

### Cấu hình Terraform

Cấu hình là tập hợp các tệp `.tf` viết bằng HCL, mô tả tài nguyên, module, provider, biến đầu vào, output và các quan hệ phụ thuộc. Ví dụ, cấu hình có thể khai báo một máy ảo cần dùng image nào, loại máy nào, mạng nào và những thẻ định danh nào.

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0" # Ví dụ minh họa; cần thay bằng AMI hợp lệ.
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
    Env  = "dev"
  }
}
```

Trong ví dụ, `aws_instance.web` là địa chỉ logic của resource trong cấu hình. Các giá trị `ami`, `instance_type` và `tags` là những thuộc tính mà cấu hình yêu cầu Terraform quản lý. Cấu hình có thể được chia thành nhiều tệp `.tf`; Terraform ghép các tệp trong cùng một module trước khi đánh giá chúng.

Cấu hình không phải bản sao của máy chủ đang chạy. Nó là đầu vào khai báo cho Terraform. Một số giá trị có thể được tính từ biến, biểu thức, module hoặc data source; vì vậy trạng thái mong muốn mà Terraform đánh giá được có thể phụ thuộc vào đầu vào của lần chạy.

### Trạng thái mong muốn

Trạng thái mong muốn (*desired state*) là kết quả Terraform suy ra từ cấu hình cùng các biến, giá trị mặc định, biểu thức và dữ liệu cần thiết. Nó mô tả kết quả mà hệ thống cần đạt được sau khi áp dụng thay đổi.

Ví dụ, cấu hình yêu cầu máy ảo `aws_instance.web` dùng loại `t3.micro`, gắn hai tag `Name=web-demo` và `Env=dev`. Với các đầu vào tương ứng, đó là những thuộc tính mong muốn. Nếu người vận hành đổi `instance_type` thành `t3.small`, trạng thái mong muốn thay đổi theo cấu hình mới, dù máy ảo trên AWS chưa được thay đổi.

Trạng thái mong muốn không phải một tệp state riêng. Nó được tính khi Terraform đọc và đánh giá cấu hình cho một lần chạy. Cần phân biệt trạng thái mong muốn với state: một bên mô tả đích cần đạt, bên kia ghi nhận ánh xạ và thông tin Terraform biết về các đối tượng đang quản lý.

### State của Terraform

State là dữ liệu Terraform dùng để ghi nhớ những tài nguyên mà cấu hình đang quản lý và liên kết chúng với đối tượng thực trên nền tảng. Với ví dụ trên, state có thể ghi nhận địa chỉ `aws_instance.web` tương ứng với ID máy ảo do AWS cấp, chẳng hạn `i-0abc123456789def0`, cùng các thuộc tính mà provider đọc hoặc Terraform cần lưu.

State thường chứa:

- Ánh xạ từ địa chỉ resource hoặc module trong Terraform đến định danh đối tượng từ xa.
- Các thuộc tính gần nhất mà Terraform đã ghi nhận từ provider, bao gồm một số giá trị do nền tảng tạo ra.
- Thông tin cần thiết để Terraform tiếp tục quản lý tài nguyên, chẳng hạn metadata và quan hệ phụ thuộc.
- Giá trị output và dữ liệu khác liên quan đến lần quản lý hiện tại.

State không phải cấu hình và cũng không phải bản sao đầy đủ, luôn cập nhật của toàn bộ hạ tầng. Nó không tự thay đổi ngay khi ai đó sửa tài nguyên trên giao diện cloud. Nó được cập nhật qua các thao tác Terraform như `apply`, chế độ refresh-only hoặc những thao tác quản lý state có chủ đích.

State còn có thể chứa dữ liệu nhạy cảm do provider trả về. Đánh dấu một biến hoặc output là `sensitive` chủ yếu kiểm soát cách giá trị được hiển thị; điều đó không có nghĩa giá trị đã bị loại khỏi state hay được mã hóa tự động. Vì vậy cần giới hạn quyền truy cập state, bảo vệ bản sao lưu và chọn backend phù hợp.

### Hạ tầng thực tế

Hạ tầng thực tế là những đối tượng đang tồn tại trên nền tảng đích: máy ảo, mạng, subnet, bucket, cơ sở dữ liệu, chính sách truy cập và các thuộc tính hiện tại của chúng. Terraform truy vấn thông tin này thông qua provider và API của nền tảng.

Hạ tầng thực tế có thể khác cấu hình vì cấu hình vừa được sửa nhưng chưa `apply`, có người thay đổi tài nguyên trực tiếp trên cloud, một thao tác triển khai bị gián đoạn hoặc tài nguyên bị xóa bên ngoài Terraform. Hạ tầng cũng có thể thay đổi bởi các hệ thống tự động khác.

Terraform không liên tục theo dõi mọi thay đổi theo thời gian thực. Nó thường phát hiện khác biệt khi chạy một thao tác có refresh, chẳng hạn `terraform plan` hoặc `terraform apply` theo quy trình thông thường.

## 2. Các mối quan hệ giữa bốn khái niệm

Có thể hình dung luồng quản lý như sau:

```mermaid
flowchart TD
    A[HCL configuration] --> B[Terraform evaluates desired state]
    B --> D[Terraform plan]
    C[State: resource address and last known data] --> D
    E[Real infrastructure] -->|Provider reads / refresh| D
    D --> F[Proposed changes]
    F -->|Review and approve| G[Terraform apply]
    G --> E
    G --> C
```

Trong lần chạy thông thường, Terraform sử dụng cấu hình để xác định trạng thái mong muốn, dùng state để biết những đối tượng nào đang thuộc quyền quản lý và gọi provider để đọc trạng thái hiện tại của các đối tượng đó. Từ thông tin này, Terraform tạo kế hoạch thay đổi.

Ba phép so sánh thường gặp giúp giải thích kết quả:

1. **Cấu hình so với state:** xác định cấu hình đã thay đổi ra sao kể từ lần áp dụng trước, ví dụ resource được thêm, đổi thuộc tính hoặc bị xóa khỏi cấu hình.
2. **State so với hạ tầng thực tế:** xác định thông tin đã lưu có còn khớp với đối tượng từ xa hay không. Bước đọc lại này thường được gọi là refresh.
3. **Trạng thái mong muốn so với hạ tầng thực tế sau refresh:** xác định cần tạo, cập nhật, thay thế hay xóa tài nguyên để đạt mục tiêu.

State là cầu nối nhận diện tài nguyên giữa cấu hình và nền tảng. Địa chỉ Terraform như `aws_instance.web` là tên logic trong cấu hình; ID như `i-0abc123456789def0` là định danh của đối tượng trên AWS. State giữ mối liên hệ giữa hai loại định danh này.

## 3. Terraform phát hiện và xử lý khác biệt như thế nào?

Khi chạy `terraform plan`, Terraform mặc định đọc lại thông tin tài nguyên qua provider để làm mới dữ liệu trong bộ nhớ của lần lập kế hoạch. Sau đó Terraform so sánh thông tin đã đọc với cấu hình và state để đề xuất hành động. Kết quả `plan` là kế hoạch; nó chưa tự thay đổi hạ tầng.

Các ký hiệu phổ biến trong kế hoạch gồm:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `+` | Tạo tài nguyên hoặc thuộc tính mới |
| `~` | Cập nhật tài nguyên tại chỗ |
| `-` | Xóa tài nguyên |
| `-/+` | Xóa rồi tạo lại tài nguyên (thay thế) |
| `+/-` | Tạo tài nguyên mới trước, sau đó xóa tài nguyên cũ khi thứ tự này được cấu hình và hỗ trợ |

Khả năng cập nhật tại chỗ hay phải thay thế phụ thuộc vào schema và hành vi của provider đối với từng thuộc tính. Không nên suy luận rằng mọi thay đổi thuộc tính đều chỉ gây cập nhật tại chỗ. Hãy đọc kỹ phần kế hoạch, đặc biệt các dòng báo thuộc tính buộc phải thay thế.

Khi chạy `terraform apply`, Terraform thực hiện các hành động trong kế hoạch đã được chấp thuận. Sau khi thao tác thành công, state được cập nhật để phản ánh kết quả mà Terraform ghi nhận. Nếu thao tác thất bại giữa chừng, một phần hạ tầng có thể đã thay đổi; cần đọc thông báo lỗi, chạy lại `plan` để đánh giá tình trạng mới và xử lý theo kế hoạch tiếp theo.

## 4. Ví dụ: cấu hình và hạ tầng lệch nhau

Giả sử cấu hình đang yêu cầu:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
    Env  = "dev"
  }
}
```

State ghi nhận máy ảo `aws_instance.web` có ID `i-0abc123456789def0` và loại máy gần nhất là `t3.micro`. Sau đó một người vận hành đổi loại máy trực tiếp trên AWS thành `t3.small`.

Trước khi refresh, state có thể vẫn ghi `t3.micro`. Khi chạy `terraform plan`, provider đọc lại và phát hiện loại máy thực tế là `t3.small`. Terraform nhận ra hạ tầng đang khác trạng thái mong muốn `t3.micro` và có thể đề xuất đưa loại máy về `t3.micro` theo hành vi của provider. Người vận hành cần xem kế hoạch và tác động trước khi áp dụng.

Ví dụ này thể hiện ba điều:

- Sửa cấu hình làm thay đổi trạng thái mong muốn, nhưng chưa thay đổi hạ tầng.
- Sửa hạ tầng bên ngoài Terraform tạo ra drift; state có thể chưa phản ánh thay đổi đó cho đến lần refresh.
- `plan` giúp nhìn thấy hành động Terraform dự định thực hiện trước khi `apply` thay đổi tài nguyên.

## 5. Drift và các tình huống thường gặp

*Drift* là sự khác biệt giữa thông tin Terraform mong đợi hoặc đã ghi nhận và trạng thái hiện tại của hạ tầng. Drift có thể phát sinh từ thao tác thủ công, công cụ tự động khác, thay đổi do nền tảng thực hiện hoặc việc tài nguyên bị xóa ngoài Terraform.

| Tình huống | Terraform có thể phát hiện | Hướng xử lý thường dùng |
| --- | --- | --- |
| Người vận hành đổi tag trực tiếp trên cloud | Giá trị tag thực tế khác cấu hình sau refresh | Nếu Terraform cần quản lý tag đó, xem plan và apply để đưa tag về cấu hình |
| Người vận hành đổi thuộc tính do Terraform quản lý | Provider đọc được giá trị mới và plan cho thấy chênh lệch | Cập nhật cấu hình nếu thay đổi là chủ đích; nếu không, xem xét áp dụng kế hoạch để khôi phục trạng thái mong muốn |
| Tài nguyên bị xóa ngoài Terraform | Provider báo đối tượng không còn tồn tại | Nếu cấu hình vẫn khai báo resource, plan thường đề xuất tạo lại |
| Tài nguyên được tạo thủ công nhưng chưa có trong state | Terraform chưa có ánh xạ để quản lý đối tượng đó | Khai báo resource tương ứng và import đối tượng vào state trước khi apply các thay đổi tiếp theo |
| Resource được đổi tên trong cấu hình | Địa chỉ mới có thể bị xem là resource mới, địa chỉ cũ bị bỏ | Dùng `moved` block hoặc `terraform state mv` để thông báo việc đổi địa chỉ |
| Thuộc tính thay đổi do nền tảng tự cấp | Provider có thể đọc giá trị mới; không phải giá trị nào cũng được cấu hình kiểm soát | Xác định đó là thuộc tính do provider quản lý hay thuộc tính cần đưa về cấu hình |

Terraform chỉ phát hiện được những thay đổi mà provider có thể đọc và biểu diễn theo schema của nó. Một số thuộc tính được tính toán, bị ẩn hoặc không thể đọc lại đầy đủ; vì vậy một bản `plan` không phải bằng chứng rằng mọi chi tiết của nền tảng đều đã được kiểm tra.

### Chấp nhận thay đổi bên ngoài bằng refresh-only

Không phải mọi drift đều cần hoàn tác. Có trường hợp thay đổi thủ công là chủ đích và cấu hình cần được cập nhật để phản ánh quyết định đó. Trước tiên, hãy xác định giá trị mới có nên trở thành trạng thái mong muốn lâu dài hay không.

Chế độ refresh-only cho phép xem và ghi nhận thay đổi quan sát được vào state mà không yêu cầu Terraform thay đổi hạ tầng:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

Lệnh đầu tạo kế hoạch cập nhật thông tin state theo những gì provider đọc được. Lệnh thứ hai thực hiện cập nhật state sau khi người vận hành xem xét. Nó không đưa tài nguyên về cấu hình và cũng không sửa cấu hình. Nếu thay đổi cần được duy trì, hãy cập nhật HCL tương ứng để các lần `plan` sau không tiếp tục đề xuất khôi phục giá trị cũ.

Trong quy trình thông thường, không nên tắt refresh chỉ để làm kế hoạch ngắn hơn. Tùy chọn `-refresh=false` có thể khiến kế hoạch dựa trên thông tin cũ và bỏ sót drift; chỉ dùng khi đã hiểu rõ hệ quả và có lý do vận hành cụ thể.

### Giới hạn một số thuộc tính bằng lifecycle

Một số resource có thể dùng `lifecycle.ignore_changes` để Terraform bỏ qua thay đổi của các thuộc tính được chỉ định khi lập kế hoạch cập nhật. Ví dụ, hệ thống khác được giao quyền điều chỉnh một tag nhất định:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"

  tags = {
    Name       = "web-demo"
    ManagedBy  = "terraform"
  }

  lifecycle {
    ignore_changes = [tags["ManagedBy"]]
  }
}
```

Đây là lựa chọn cần có ranh giới trách nhiệm rõ ràng. Khi bỏ qua một thuộc tính, Terraform sẽ không chủ động sửa drift của thuộc tính đó trong các kế hoạch cập nhật thông thường. Nếu dùng quá rộng, cấu hình và hạ tầng có thể lệch nhau lâu dài mà người vận hành không nhận được kế hoạch sửa chữa như mong đợi.

## 6. Địa chỉ resource và ánh xạ trong state

Terraform xác định resource bằng địa chỉ logic, ví dụ:

```text
aws_instance.web
module.network.aws_subnet.private[0]
aws_instance.worker["batch"]
```

State dùng địa chỉ này để liên kết cấu hình với đối tượng từ xa. Vì thế, đổi tên resource có thể làm thay đổi ý nghĩa quản lý dù đối tượng cloud vẫn còn nguyên. Ví dụ, đổi `aws_instance.web` thành `aws_instance.frontend` mà không thông báo cho Terraform có thể khiến kế hoạch thể hiện một resource cần tạo và một resource cần xóa.

Với các phiên bản Terraform hỗ trợ `moved` block, có thể khai báo việc chuyển địa chỉ trong cấu hình:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}

resource "aws_instance" "frontend" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"
}
```

Khi lập kế hoạch, Terraform hiểu rằng resource được chuyển từ địa chỉ cũ sang địa chỉ mới và có thể giữ nguyên đối tượng từ xa. Với thao tác di chuyển state một lần, `terraform state mv` cũng có thể được dùng, nhưng cần phối hợp thay đổi cấu hình và state cẩn thận. Trong nhóm làm việc, `moved` block thường dễ review và tái lập hơn vì thay đổi địa chỉ được ghi nhận trong mã nguồn.

Nếu state bị mất ánh xạ tới một đối tượng vẫn đang tồn tại, Terraform có thể đề xuất tạo một đối tượng mới khi thấy resource trong cấu hình chưa được quản lý. Trước khi `apply`, cần khôi phục state từ bản sao lưu hoặc import đối tượng hiện có vào đúng địa chỉ. Import là bước gắn một đối tượng từ xa đã tồn tại với resource trong cấu hình; nó không tự viết đầy đủ cấu hình mong muốn cho người vận hành.

## 7. Quy trình kiểm tra từ cấu hình đến hạ tầng

Một quy trình cơ bản giúp giữ mối quan hệ giữa cấu hình, state và hạ tầng có thể thực hiện theo các bước sau:

```bash
# Khởi tạo thư mục làm việc và backend/provider cần thiết
terraform init

# Kiểm tra định dạng và tính hợp lệ của cấu hình
terraform fmt -check
terraform validate

# Tạo kế hoạch và lưu thành tệp để review
terraform plan -out=tfplan

# Đọc lại kế hoạch đã lưu
terraform show tfplan

# Sau khi kế hoạch được chấp thuận, áp dụng đúng kế hoạch đó
terraform apply tfplan

# Kiểm tra xem còn thay đổi nào cần xử lý hay không
terraform plan
```

Khi review `plan`, cần kiểm tra resource nào được tạo, cập nhật, thay thế hoặc xóa; thuộc tính nào gây ra hành động; các giá trị nhạy cảm có bị hiển thị hay không; và thay đổi có ảnh hưởng tới tài nguyên dùng chung hay môi trường quan trọng không. Tệp kế hoạch đã lưu cũng có thể chứa dữ liệu nhạy cảm, nên cần bảo vệ nó như một artifact có quyền truy cập hạn chế.

Trong CI/CD, pipeline có thể chạy kiểm tra cấu hình và tạo plan ở bước review. Sau khi người có thẩm quyền chấp thuận, pipeline apply chính kế hoạch đã được duyệt trong đúng môi trường và workspace. Cách làm này giúp kết quả review gắn với hành động triển khai cụ thể. Nếu state hoặc điều kiện nền tảng thay đổi khiến kế hoạch không còn hợp lệ, cần tạo và review kế hoạch mới.

## 8. Bảo vệ state để duy trì ánh xạ chính xác

Vì state chứa ánh xạ quan trọng giữa địa chỉ Terraform và tài nguyên thực tế, mất hoặc ghi đè state có thể khiến Terraform không còn nhận diện đúng những đối tượng đang tồn tại. Một số nguyên tắc vận hành cần được áp dụng:

- Với nhóm làm việc, ưu tiên backend từ xa phù hợp để nhiều người dùng cùng một state đã thống nhất. Backend cần có cơ chế lưu trữ và quyền truy cập được quản lý.
- Bật và sử dụng khóa state nếu backend hỗ trợ. Khóa giúp ngăn nhiều thao tác ghi state đồng thời gây ghi đè hoặc làm sai lệch trạng thái.
- Bảo đảm có versioning hoặc bản sao lưu có thể khôi phục; giới hạn quyền đọc và ghi state theo vai trò.
- Không commit state hoặc tệp kế hoạch chứa dữ liệu nhạy cảm vào kho mã nguồn công khai. Không chia sẻ state qua kênh không được bảo vệ.
- Không chỉnh sửa JSON state bằng tay trong quy trình thường ngày. Dùng các lệnh `terraform state` hoặc quy trình import/move được kiểm soát khi cần thay đổi ánh xạ.

Để kiểm tra nội dung state trong phạm vi quyền được cấp, có thể dùng:

```bash
terraform state list
terraform state show aws_instance.web
```

`state list` hiển thị các địa chỉ đang được state quản lý; `state show` hiển thị thông tin của một địa chỉ cụ thể. Kết quả có thể chứa giá trị nhạy cảm, vì vậy chỉ chạy và chia sẻ chúng trong môi trường phù hợp.

## 9. Những nhầm lẫn cần tránh

**“State là trạng thái mong muốn.”** Không đúng. Cấu hình và các đầu vào tạo ra trạng thái mong muốn; state ghi nhận ánh xạ và dữ liệu Terraform đã biết về tài nguyên.

**“State luôn phản ánh hạ tầng hiện tại.”** Không đúng. Thay đổi ngoài Terraform có thể chưa được state ghi nhận cho đến khi refresh. Provider cũng có giới hạn về dữ liệu có thể đọc.

**“Chạy `plan` sẽ sửa hạ tầng.”** Không đúng. `plan` tạo đề xuất. `apply` mới thực hiện thay đổi đã được chấp thuận; riêng `apply -refresh-only` cập nhật state theo thông tin quan sát được mà không sửa hạ tầng.

**“Tài nguyên đã tồn tại trên cloud thì Terraform tự quản lý.”** Không đúng. Terraform cần có ánh xạ trong state. Tài nguyên có sẵn thường phải được import vào địa chỉ resource tương ứng trước khi quản lý bằng cấu hình.

**“Đổi tên block resource chỉ là đổi nhãn.”** Không đúng. Địa chỉ resource là một phần của danh tính quản lý trong state. Cần dùng cơ chế chuyển địa chỉ để tránh Terraform hiểu nhầm thành xóa và tạo mới.

## 10. Tự kiểm tra mức độ hiểu bài

1. Một resource trong HCL yêu cầu `instance_type = "t3.micro"`, nhưng người vận hành đổi máy ảo trên cloud thành `t3.small`. Trước lần refresh tiếp theo, state có thể vẫn ghi giá trị nào? Vì sao?
2. Khi `terraform plan` phát hiện drift, điều gì quyết định Terraform đề xuất khôi phục cấu hình, cập nhật state hay không tạo hành động nào?
3. Một máy ảo đã tồn tại nhưng chưa được quản lý trong state. Cần thực hiện bước nào trước khi để Terraform quản lý máy ảo đó?
4. Vì sao đổi tên `aws_instance.web` thành `aws_instance.frontend` cần được xử lý như một thay đổi địa chỉ resource?
5. Khi nào `terraform plan -refresh-only` và `terraform apply -refresh-only` hữu ích? Hai lệnh này có thay đổi tài nguyên trên cloud không?
6. Vì sao backend từ xa có khóa state và kiểm soát quyền truy cập lại quan trọng khi nhiều người cùng vận hành một module?

Khi trả lời được các câu hỏi này, người học có thể giải thích vì sao Terraform cần cả cấu hình lẫn state, cách provider giúp đối chiếu với hạ tầng thực tế, và cách đọc kế hoạch để quyết định thay đổi nào nên được áp dụng.
