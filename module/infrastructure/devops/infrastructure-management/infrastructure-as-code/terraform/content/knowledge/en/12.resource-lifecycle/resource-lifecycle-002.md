# Sử dụng create_before_destroy và đánh giá điều kiện tên hoặc dung lượng

Khi một thuộc tính của resource buộc Terraform thay thế tài nguyên, thứ tự mặc định thường là hủy đối tượng cũ rồi tạo đối tượng mới. Với dịch vụ cần duy trì tính sẵn sàng, khoảng thời gian không có tài nguyên có thể gây gián đoạn. Lifecycle rule `create_before_destroy` thay đổi thứ tự đó: Terraform tạo đối tượng thay thế trước, sau đó mới hủy đối tượng cũ.

Thứ tự mới chỉ khả thi khi hệ thống cho phép hai đối tượng cùng tồn tại trong một khoảng thời gian. Tên tài nguyên có thể phải duy nhất trong một phạm vi nhất định; quota, dung lượng, địa chỉ IP, license hoặc giới hạn dịch vụ có thể không đủ để chứa cả bản cũ lẫn bản mới. Vì vậy, trước khi bật `create_before_destroy`, cần đánh giá cả quy tắc đặt tên lẫn khả năng cấp phát tạm thời.

Sau bài học này, người học có thể:

- Giải thích sự khác nhau giữa thay đổi tại chỗ và thay thế resource.
- Sử dụng `create_before_destroy` để thay đổi thứ tự tạo và hủy.
- Xác định phạm vi duy nhất của tên tài nguyên và chọn chiến lược đặt tên cho phép hai phiên bản cùng tồn tại.
- Ước lượng dung lượng và quota cần thiết trong giai đoạn thay thế.
- Hiểu ảnh hưởng của lifecycle rule đến dependency graph và các resource phụ thuộc.
- Đọc plan để đánh giá khả năng thay thế an toàn và xử lý khi bước tạo mới thất bại.

## 1. Terraform thay thế resource như thế nào?

Provider mô tả thuộc tính nào có thể cập nhật tại chỗ và thuộc tính nào buộc phải tạo lại resource. Khi một thay đổi rơi vào nhóm buộc thay thế, Terraform lập kế hoạch cho hai thao tác: tạo một đối tượng mới và loại bỏ đối tượng cũ.

Theo thứ tự mặc định, Terraform thường hủy đối tượng cũ trước rồi tạo đối tượng mới. Cách này phù hợp khi nền tảng không cho phép hai đối tượng cùng tồn tại, khi tên phải được giữ nguyên, hoặc khi dung lượng chỉ đủ cho một đối tượng. Tuy nhiên, trong lúc chuyển đổi có thể xuất hiện khoảng trống dịch vụ.

Ví dụ, đổi AMI của một EC2 instance thường yêu cầu thay thế instance. Cấu hình sau minh họa một resource có thể được thay thế khi `ami` đổi:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name = var.application_name
  }
}
```

Nếu plan cho thấy `aws_instance.application` cần thay thế, hãy xem ký hiệu thay đổi và lý do thay thế trước khi apply. Không phải mọi thay đổi đều cần thay thế; nhiều thuộc tính có thể được cập nhật tại chỗ tùy schema của provider và API dịch vụ.

### `create_before_destroy` thay đổi thứ tự

Khai báo lifecycle rule trong resource:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name = var.application_name
  }

  lifecycle {
    create_before_destroy = true
  }
}
```

Khi Terraform cần thay thế instance, thứ tự sẽ là:

1. Tạo instance mới.
2. Chờ thao tác tạo mới hoàn tất theo hợp đồng của provider.
3. Hủy instance cũ.

Địa chỉ resource trong cấu hình và state vẫn là `aws_instance.application`; Terraform chuyển địa chỉ đó sang đối tượng mới sau khi thay thế hoàn tất. Trong thời gian chuyển đổi, đối tượng cũ và mới cùng tồn tại trên nền tảng.

```mermaid
flowchart TD
    A[Phát hiện thay đổi buộc thay thế] --> B{create_before_destroy?}
    B -- Không --> C[Hủy đối tượng cũ]
    C --> D[Tạo đối tượng mới]
    B -- Có --> E[Tạo đối tượng mới]
    E --> F[Hủy đối tượng cũ]
    D --> G[Hoàn tất thay thế]
    F --> G
```

`create_before_destroy` chỉ điều khiển thứ tự khi Terraform đã quyết định phải thay thế resource. Bản thân lifecycle rule không làm một thuộc tính bình thường trở thành thuộc tính buộc thay thế và cũng không tự tạo một bản triển khai mới.

## 2. Khi nào nên dùng `create_before_destroy`?

Rule này hữu ích khi dịch vụ có thể chạy đồng thời bản cũ và bản mới, và việc giữ bản cũ trong lúc tạo bản mới giúp giảm thời gian gián đoạn.

Một số trường hợp thường gặp:

- Thay máy ảo bằng image mới trong khi cần giữ instance cũ hoạt động cho đến khi instance mới được tạo.
- Thay security group, launch template hoặc cấu hình hạ tầng có thể tạo đối tượng mới với định danh khác.
- Cập nhật chứng chỉ, endpoint hoặc thành phần hạ tầng mà nền tảng cho phép hai phiên bản cùng tồn tại trong giai đoạn chuyển đổi.
- Triển khai tài nguyên theo mô hình blue/green, khi hai nhóm tài nguyên cần hoạt động đồng thời trước khi chuyển lưu lượng.

Rule này không tự bảo đảm không downtime. Terraform chỉ biết thao tác tạo resource đã hoàn tất theo phản hồi provider; nó không nhất thiết biết ứng dụng đã khởi động, health check đã thành công, dữ liệu đã đồng bộ hay lưu lượng đã chuyển sang bản mới. Nếu cần kiểm soát các điều kiện đó, phải kết hợp cơ chế rollout, health check, load balancer hoặc quy trình blue/green phù hợp với dịch vụ.

Không nên bật rule một cách mặc định cho mọi resource. Nếu tên bắt buộc duy nhất và không thể thay đổi, hoặc nền tảng không đủ quota để chứa hai bản cùng lúc, kế hoạch tạo trước có thể thất bại.

## 3. Đánh giá điều kiện tên tài nguyên

Điều kiện tên là một trong những rào cản quan trọng nhất. Một số dịch vụ cho phép nhiều tài nguyên có cùng tên hiển thị; một số dịch vụ yêu cầu tên duy nhất trong project, tài khoản, vùng hoặc trên toàn hệ thống. Phạm vi duy nhất phụ thuộc vào dịch vụ và API cụ thể.

Ví dụ:

- Tên bucket của một số object storage phải duy nhất trên phạm vi rộng.
- Tên security group phải duy nhất trong một VPC.
- Tên một số IAM object hoặc tài nguyên cấu hình phải duy nhất trong tài khoản hay namespace.
- Tag hiển thị như `Name` của EC2 instance thường không phải khóa duy nhất, nên có thể trùng trong lúc thay thế.

Nếu bản mới phải dùng đúng tên đang được bản cũ giữ, thao tác tạo mới có thể bị API từ chối vì trùng tên. `create_before_destroy` không thể tự giải quyết xung đột này.

### Dùng tên có phiên bản hoặc hậu tố duy nhất

Khi dịch vụ hỗ trợ, hãy tạo tên khác nhau cho bản cũ và bản mới. Có thể dùng:

- Mã release hoặc phiên bản triển khai do pipeline cung cấp.
- Hậu tố ngắn từ commit, build number hoặc mã định danh deployment.
- Thuộc tính `name_prefix` nếu provider hỗ trợ và tự sinh hậu tố duy nhất.
- Tên blue/green như `application-blue` và `application-green`.

Ví dụ với AWS security group, provider hỗ trợ `name_prefix` để tạo tên có phần hậu tố phân biệt:

```hcl
variable "security_group_prefix" {
  type    = string
  default = "application-sg"
}

resource "aws_security_group" "application" {
  name_prefix = "${var.security_group_prefix}-"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  lifecycle {
    create_before_destroy = true
  }
}
```

Khi resource cần thay thế, provider có thể tạo security group mới với tên được sinh từ prefix trước khi Terraform xóa security group cũ. Cần kiểm tra schema và hành vi của phiên bản AWS provider đang dùng; không phải resource nào cũng hỗ trợ `name_prefix`.

### Dùng mã release ổn định

Nếu dịch vụ chỉ nhận trường `name`, có thể đưa mã phiên bản vào tên:

```hcl
variable "service_name" {
  type = string
}

variable "release_id" {
  type = string
}

resource "example_service" "application" {
  name = "${var.service_name}-${var.release_id}"

  lifecycle {
    create_before_destroy = true
  }
}
```

`release_id` nên được cấp từ quy trình build hoặc release, có định dạng và độ dài phù hợp với quy tắc tên của dịch vụ. Mã này cần ổn định trong một lần triển khai để plan lặp lại không liên tục đề xuất thay thế.

Tránh dùng `timestamp()` trực tiếp trong tên resource. Giá trị timestamp thay đổi theo lần đánh giá, dễ tạo khác biệt ở mỗi plan và dẫn đến thay thế liên tục. Nếu cần mã duy nhất, hãy tạo mã tại bước release và truyền vào như input đã kiểm soát.

### Kiểm tra quy tắc tên trước khi bật rule

| Câu hỏi | Ý nghĩa đối với `create_before_destroy` |
| --- | --- |
| Tên duy nhất trong phạm vi nào? | Xác định hai resource có thể cùng tồn tại hay không. |
| Có thể đổi tên khi thay thế không? | Nếu tên phải giữ nguyên, cần cơ chế khác để tránh xung đột. |
| Provider có `name_prefix` không? | Có thể cho phép tạo tên mới tự động, nhưng cần xác minh schema. |
| Tên có giới hạn độ dài/ký tự không? | Hậu tố phiên bản có thể làm tên vượt giới hạn hoặc không hợp lệ. |
| Tên có được tham chiếu từ hệ thống khác không? | Cần cập nhật DNS, policy, cấu hình client hoặc liên kết phụ thuộc khi chuyển phiên bản. |

Đổi tên có thể ảnh hưởng đến các hệ thống bên ngoài Terraform. Hãy xác định cách consumer tìm tài nguyên mới và cách chuyển tham chiếu trước khi triển khai.

## 4. Đánh giá dung lượng và quota tạm thời

Với `create_before_destroy`, hệ thống cần đủ tài nguyên để giữ cả bản cũ lẫn bản mới cho đến khi thay thế hoàn tất. Hãy tính dung lượng theo giai đoạn chuyển tiếp, không chỉ theo mức sử dụng sau triển khai.

Ví dụ, một instance mới có thể cần thêm:

- Một đơn vị quota instance hoặc vCPU trong vùng.
- Một địa chỉ IP riêng trong subnet.
- Một hoặc nhiều network interface.
- EBS volume bổ sung nếu volume được tạo mới cùng instance.
- Elastic IP hoặc quota liên quan nếu kiến trúc gắn địa chỉ tĩnh.
- License hoặc giới hạn đồng thời do phần mềm bên thứ ba áp dụng.

Các loại resource khác cũng có giới hạn tương tự: số load balancer, số security group, dung lượng snapshot, số database instance, dung lượng storage, số IP khả dụng, quota API hoặc giới hạn theo tài khoản.

### Ước lượng mức đỉnh trong lúc thay thế

Giả sử hiện tại có 8 instance và mỗi instance dùng 4 vCPU. Khi thay thế một instance theo kiểu tạo trước, số lượng tạm thời có thể tăng lên 9 instance, tương ứng 36 vCPU thay vì 32 vCPU. Nếu thay thế đồng thời 3 instance, mức đỉnh có thể là 11 instance và 44 vCPU.

Với nhiều loại tài nguyên, cần tính riêng từng quota:

| Tài nguyên | Hiện tại | Phần tăng tạm thời | Mức đỉnh cần dự trù |
| --- | ---: | ---: | ---: |
| Instance | 8 | 3 | 11 |
| vCPU (4 mỗi instance) | 32 | 12 | 44 |
| IP subnet (1 mỗi instance) | 8 | 3 | 11 |
| Volume dữ liệu (1 mỗi instance) | 8 | 3 | 11 |

Đây là ví dụ tính toán đơn giản. Thực tế còn có thể cần dung lượng cho interface, snapshot, load balancer target, địa chỉ công khai và tài nguyên phụ trợ. Nếu nhiều resource được thay thế song song, mức đỉnh còn phụ thuộc dependency graph, giới hạn song song và cách provider thực hiện API.

### Kiểm tra capacity theo nhiều lớp

1. **Quota tài khoản hoặc vùng:** số instance, vCPU, database, load balancer, volume hoặc IP được phép sử dụng.
2. **Dung lượng trong subnet hoặc network:** IP khả dụng, ENI, địa chỉ tĩnh và giới hạn kết nối.
3. **Giới hạn của resource cha:** storage pool, cluster capacity, node pool, số target hoặc số attachment.
4. **Giới hạn dịch vụ bên ngoài:** license, số phiên hoạt động, API rate limit hoặc giới hạn theo tenant.
5. **Khả năng chịu tải của ứng dụng:** tài nguyên mới có thể tăng tải lên database, queue, cache hoặc backend trong lúc cả hai phiên bản hoạt động.

Nếu quota hiện tại không đủ, hãy xin tăng quota, chia đợt thay thế, giảm số lượng triển khai song song hoặc dùng một chiến lược rollout khác. Không nên kỳ vọng Terraform sẽ tự xếp lịch để mọi giới hạn dịch vụ đều được đáp ứng.

## 5. Ví dụ thay thế EC2 với tên phân biệt và capacity

Giả sử ứng dụng chạy trên một EC2 instance. Khi AMI thay đổi, Terraform cần thay thế instance. Ta muốn tạo instance mới trước và dùng mã release để phân biệt hai instance trong thời gian chuyển đổi.

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "subnet_id" {
  type = string
}

variable "application_name" {
  type = string
}

variable "release_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name    = "${var.application_name}-${var.release_id}"
    Release = var.release_id
  }

  lifecycle {
    create_before_destroy = true
  }
}
```

Khi `ami_id` đổi sang image mới, Terraform tạo instance mới trước khi hủy instance cũ. Tag `Name` giúp phân biệt hai phiên bản trong console và log. Tag không phải tên định danh duy nhất của EC2 nên không gây xung đột API.

Trước khi apply, người vận hành cần xác nhận:

- Quota vCPU và số instance còn đủ cho instance mới.
- Subnet còn ít nhất một IP khả dụng cho instance mới.
- Các volume và interface cần thiết có thể được cấp phát đồng thời.
- Security group, IAM profile, key pair và các phụ thuộc đều sẵn sàng.
- Hệ thống giám sát hoặc load balancer có cách nhận biết instance mới và kiểm tra trạng thái ứng dụng.

Trong ví dụ này, `create_before_destroy` không tự chờ ứng dụng đạt trạng thái healthy. Nếu instance mới chỉ được tạo ở mức hạ tầng nhưng ứng dụng chưa sẵn sàng, việc hủy instance cũ vẫn có thể gây gián đoạn. Cần bổ sung quy trình kiểm tra readiness và chuyển lưu lượng phù hợp, hoặc sử dụng Auto Scaling/blue-green deployment nếu yêu cầu sẵn sàng cao.

## 6. Ảnh hưởng đến dependency graph

Lifecycle rule tham gia vào quá trình Terraform xây dựng dependency graph. Khi bật `create_before_destroy` trên một resource, Terraform truyền hành vi này tới các dependency của resource đó khi cần thiết. Nói cách khác, một resource phụ thuộc vào resource khác có thể khiến Terraform phải tạo mới dependency trước khi hủy phiên bản cũ.

Ví dụ, nếu resource ứng dụng phụ thuộc vào một resource nền tảng phải thay thế, Terraform cần xác định thứ tự để cả hai phiên bản tương ứng có thể tồn tại trong giai đoạn chuyển đổi. Việc truyền lifecycle behavior có thể ảnh hưởng đến những resource không được khai báo `create_before_destroy` trực tiếp.

Điều này giúp tránh một số chu trình phụ thuộc nhưng cũng làm phạm vi thay đổi lớn hơn dự kiến. Khi bật rule, hãy xem xét các resource upstream và dependency graph, đặc biệt nếu resource nền tảng có tên duy nhất hoặc quota hạn chế.

Terraform không cho phép ghi đè hành vi đã được truyền xuống dependency thành `create_before_destroy = false` nếu việc đó tạo dependency cycle. Nếu thiết kế không thể tạo trước dependency, cần xem lại ranh giới resource hoặc cách biểu diễn phụ thuộc.

### Lifecycle meta-argument cần giá trị tĩnh

Lifecycle rule được Terraform xử lý sớm trong quá trình xây dựng graph. Vì vậy, các giá trị trong `lifecycle` phải được khai báo tĩnh, không thể chọn theo biến runtime như ví dụ sau:

```hcl
# Không hợp lệ: lifecycle meta-argument không nhận điều kiện động
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = var.enable_create_before_destroy
  }
}
```

Nếu hai môi trường cần chiến lược lifecycle khác nhau, hãy thể hiện bằng các cấu hình hoặc module có thiết kế tĩnh rõ ràng, thay vì truyền biểu thức điều kiện vào lifecycle meta-argument.

## 7. Tương tác với các lifecycle rule khác

`create_before_destroy` thường được dùng cùng các lifecycle rule khác, nhưng mỗi rule giải quyết một vấn đề khác nhau.

| Rule | Mục đích | Điểm cần lưu ý khi kết hợp |
| --- | --- | --- |
| `create_before_destroy` | Tạo resource mới trước khi hủy resource cũ khi cần thay thế. | Cần tên và dung lượng cho hai resource cùng tồn tại. |
| `prevent_destroy` | Chặn kế hoạch hủy resource khi rule còn được khai báo. | Có thể làm plan thay thế thất bại vì thay thế vẫn cần hủy bản cũ. |
| `ignore_changes` | Bỏ qua một số thay đổi thuộc tính khi lập kế hoạch cập nhật. | Có thể che khuất thay đổi cấu hình mà người vận hành mong muốn; không dùng để né quyết định thay thế. |
| `replace_triggered_by` | Yêu cầu resource thay thế khi resource hoặc thuộc tính được chỉ định thay đổi. | Khi replacement được kích hoạt, thứ tự vẫn chịu ảnh hưởng của `create_before_destroy`. |

Ví dụ kết hợp `replace_triggered_by` (dùng `terraform_data`, có từ Terraform 1.4):

```hcl
resource "terraform_data" "application_release" {
  triggers_replace = var.release_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
    replace_triggered_by  = [terraform_data.application_release]
  }
}
```

Khi `terraform_data.application_release` thay đổi, instance được lên kế hoạch thay thế. `create_before_destroy` quy định tạo instance mới trước khi hủy instance cũ. Cấu hình này vẫn cần tên/định danh có thể cùng tồn tại và đủ quota trong giai đoạn chuyển đổi.

Nếu `prevent_destroy = true` được thêm vào resource, Terraform sẽ từ chối kế hoạch cần hủy resource đó, bao gồm cả bước xóa phiên bản cũ sau khi tạo bản mới. `prevent_destroy` là biện pháp bảo vệ, không phải cơ chế thay thế không gián đoạn.

## 8. Khi tạo mới thất bại thì điều gì xảy ra?

Một lợi ích của create-before-destroy là resource cũ vẫn còn nếu thao tác tạo resource mới thất bại trước khi Terraform có thể chuyển sang bước hủy cũ. Ví dụ API từ chối tạo instance do thiếu quota hoặc tên bị trùng; Terraform báo lỗi và instance cũ thường vẫn còn để dịch vụ tiếp tục hoạt động.

Tuy vậy, cần phân biệt các tình huống:

- **Lỗi trước khi tạo được đối tượng mới:** resource cũ vẫn tồn tại; sửa nguyên nhân rồi chạy plan/apply lại.
- **Tạo mới thành công nhưng thao tác sau đó thất bại:** state có thể phản ánh một phần tiến trình; cần đọc diagnostic và state để xác định resource nào đã được tạo.
- **Đối tượng mới tạo được nhưng ứng dụng không healthy:** Terraform có thể vẫn xem thao tác tạo resource là thành công nếu provider không kiểm tra health ứng dụng; cần cơ chế kiểm tra readiness riêng.
- **Không thể hủy đối tượng cũ:** cả hai phiên bản có thể tiếp tục tồn tại và phát sinh chi phí; xử lý nguyên nhân xóa thất bại rồi lập kế hoạch tiếp.

Khi apply thất bại, không xóa thủ công resource cũ hoặc mới chỉ dựa trên tên hiển thị. Trước tiên hãy kiểm tra plan, diagnostic, state và định danh thực tế trên nền tảng để tránh làm lệch state hoặc xóa nhầm tài nguyên đang phục vụ.

## 9. Đọc plan để đánh giá thay thế

Plan là bước quan trọng để xác nhận Terraform có tạo trước hay hủy trước và những resource nào bị ảnh hưởng do dependency propagation.

Chạy:

```bash
terraform plan
```

Khi review, hãy tìm:

- Resource nào được đánh dấu cần thay thế và thuộc tính nào kích hoạt thay thế.
- Thứ tự `create` và `destroy` có phản ánh `create_before_destroy` không.
- Tên resource mới có thể tồn tại song song với tên cũ không.
- Resource dependency có bị thay thế theo lifecycle propagation không.
- Có data source hoặc output nào trở thành unknown do thay đổi thứ tự không.
- Mức đỉnh tài nguyên có vượt quota hoặc dung lượng của subnet/cluster không.
- Các thao tác xóa cũ có bị chặn bởi `prevent_destroy` hoặc dependency khác không.

Nếu muốn kiểm tra một resource cụ thể trong môi trường thử nghiệm, có thể dùng tùy chọn `-replace` để yêu cầu Terraform lên kế hoạch thay thế:

```bash
terraform plan -replace=aws_instance.application
```

Lệnh này chỉ tạo kế hoạch; nó không thực hiện thay thế cho đến khi apply được xác nhận. Chỉ dùng với workspace và state phù hợp, và review kỹ mọi thay đổi liên quan trước khi triển khai.

## 10. Chiến lược khi tên không thể thay đổi hoặc quota không đủ

Nếu resource bắt buộc giữ nguyên tên và dịch vụ không cho phép hai resource cùng tên, hoặc quota không thể tăng, có một số hướng thiết kế khác.

### Chấp nhận destroy-before-create có kiểm soát

Nếu dịch vụ cho phép gián đoạn ngắn và không thể tạo hai bản cùng lúc, có thể dùng thứ tự mặc định. Hãy lên lịch bảo trì, thông báo consumer, sao lưu dữ liệu và xác nhận khả năng khôi phục trước khi apply.

### Dùng blue/green với hai định danh riêng

Tạo hai resource group hoặc hai module với tên riêng, ví dụ `blue` và `green`. Tạo và kiểm tra phiên bản mới ở nhóm đang không phục vụ, sau đó chuyển DNS, listener hoặc cấu hình định tuyến. Khi xác nhận ổn định, mới hủy nhóm cũ. Cách này cần thiết kế thêm trạng thái chuyển lưu lượng và quản lý vòng đời hai nhóm.

### Chia nhỏ đợt thay thế

Nếu quota chỉ đủ thay từng phần, giới hạn số resource được thay thế đồng thời bằng cách chia rollout thành các nhóm hoặc các lần apply. Không nên chỉ dựa vào giới hạn song song toàn cục để thay thế rủi ro; hãy xác định rõ nhóm nào được triển khai trước và điều kiện tiếp tục.

### Tăng quota hoặc dự trữ capacity

Nếu thời gian tạo trước là yêu cầu bắt buộc, xin tăng quota hoặc dành sẵn capacity cho giai đoạn chuyển tiếp. Xác minh quota đã được áp dụng ở đúng tài khoản và vùng trước khi chạy apply.

## 11. Quy trình thiết kế và triển khai an toàn

Khi cân nhắc `create_before_destroy`, thực hiện theo trình tự:

1. **Xác định nguyên nhân thay thế.** Kiểm tra schema provider và plan để biết thuộc tính nào buộc resource phải tạo lại.
2. **Đánh giá tác động dịch vụ.** Xác định thời gian gián đoạn nếu dùng thứ tự mặc định và mức sẵn sàng cần đạt.
3. **Kiểm tra quy tắc tên.** Xác định phạm vi duy nhất, khả năng đổi tên, `name_prefix` và giới hạn độ dài/ký tự.
4. **Chọn chiến lược định danh.** Dùng release ID, hậu tố duy nhất hoặc blue/green nếu cần hai bản cùng tồn tại.
5. **Tính capacity đỉnh.** Cộng cả bản cũ và bản mới, bao gồm quota, IP, volume, interface, license và dịch vụ phụ trợ.
6. **Kiểm tra dependency propagation.** Xem resource upstream nào có thể bị ảnh hưởng bởi lifecycle rule.
7. **Khai báo lifecycle tĩnh.** Đặt `create_before_destroy = true` trong resource cần thay thế và kiểm tra các rule liên quan.
8. **Chạy plan và review.** Xác nhận thứ tự tạo/hủy, tên mới, tài nguyên phụ thuộc và giới hạn quota.
9. **Chuẩn bị readiness và chuyển lưu lượng.** Dùng health check, load balancer hoặc quy trình blue/green nếu chỉ tạo resource chưa đủ để chứng minh dịch vụ sẵn sàng.
10. **Apply và quan sát.** Theo dõi trạng thái resource, ứng dụng và chi phí cho đến khi bản cũ được hủy thành công.
11. **Đối soát sau triển khai.** Kiểm tra state, số lượng tài nguyên, tên, quota còn lại và các liên kết bên ngoài.

## 12. Checklist review

Trước khi bật `create_before_destroy`, hãy xác nhận:

- Thay đổi có thực sự yêu cầu replacement không?
- Tạo mới trước có giải quyết được khoảng trống dịch vụ mong muốn không?
- Tên bản mới có khác bản cũ trong phạm vi uniqueness của dịch vụ không?
- Provider có hỗ trợ `name_prefix` hoặc cơ chế tạo định danh duy nhất không?
- Hậu tố phiên bản có tuân thủ giới hạn tên không?
- Có đủ quota và dung lượng để giữ cả hai phiên bản cùng lúc không?
- Các dependency có bị truyền lifecycle behavior ngoài dự kiến không?
- Có `prevent_destroy` nào chặn bước xóa bản cũ không?
- Ứng dụng có health check hoặc quy trình xác nhận readiness không?
- Consumer có cách chuyển sang tài nguyên mới và ngừng dùng tài nguyên cũ không?
- Plan có thể hiện đúng thứ tự tạo trước, hủy sau không?
- Có kế hoạch xử lý khi tạo mới thất bại hoặc không thể xóa bản cũ không?

## Kết luận

`create_before_destroy` giúp Terraform tạo resource thay thế trước khi hủy resource cũ, giảm khoảng trống trong quá trình thay thế. Để sử dụng an toàn, cần bảo đảm hai phiên bản có thể cùng tồn tại: tên phải phân biệt được và hệ thống phải có đủ quota, IP, storage cùng các tài nguyên phụ trợ. Lifecycle rule còn ảnh hưởng đến dependency graph và không tự xác nhận ứng dụng đã healthy. Hãy kết hợp đánh giá tên, capacity, dependency, plan và readiness trước khi apply để chọn đúng chiến lược thay thế.
