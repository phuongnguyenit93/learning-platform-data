# Thiết kế hợp đồng dữ liệu giữa các state để giảm liên kết chặt

Khi một hệ thống Terraform được chia thành nhiều state, mỗi state có thể quản lý một phần hạ tầng và được triển khai độc lập. Cách chia này giúp giảm phạm vi locking, rút ngắn thời gian plan/apply và phân định quyền sở hữu giữa các nhóm. Tuy nhiên, các phần vẫn cần trao đổi thông tin: ứng dụng cần biết ID mạng, subnet hoặc endpoint do lớp nền tảng tạo ra; lớp giám sát có thể cần tên hoặc địa chỉ dịch vụ do nhóm ứng dụng cung cấp.

Nếu các state phụ thuộc trực tiếp vào cấu trúc nội bộ của nhau, một thay đổi nhỏ trong module hoặc cách đặt tên resource có thể buộc nhiều nhóm cập nhật cùng lúc. Hợp đồng dữ liệu (data contract) giải quyết vấn đề này bằng cách công bố một tập thông tin nhỏ, ổn định và có ý nghĩa nghiệp vụ. State sở hữu tài nguyên quyết định cách triển khai bên trong; các state tiêu thụ chỉ dựa vào giao diện đã công bố.

## 1. Vì sao cần hợp đồng giữa các state?

Trong Terraform, state là nơi lưu binding giữa địa chỉ resource và đối tượng thật, cùng các thuộc tính mà provider đọc được. Khi một phần hạ tầng được tách thành state riêng, các state khác không thể tham chiếu trực tiếp resource address của state đó như thể chúng nằm trong cùng một cấu hình. Chúng cần một cơ chế trao đổi dữ liệu, thường là output được đọc qua `terraform_remote_state` hoặc một hệ thống công bố thông tin khác.

Ví dụ, nhóm nền tảng quản lý VPC, subnet và route table trong state `network`. Nhóm ứng dụng quản lý instance, load balancer và autoscaling trong state `application`. Ứng dụng cần `vpc_id` và danh sách subnet riêng tư để tạo resource. Nếu state ứng dụng phải biết tên resource nội bộ như `module.shared.aws_subnet.private[0].id`, thay đổi cấu trúc module của nhóm mạng sẽ làm hỏng consumer dù giao diện hạ tầng không đổi.

Hợp đồng dữ liệu đặt ra ranh giới rõ ràng:

- State producer sở hữu resource, lifecycle, cấu hình và quyền thay đổi tài nguyên đó.
- State consumer đọc những giá trị đã công bố và dùng chúng làm đầu vào cho phần hạ tầng của mình.
- Tên, kiểu dữ liệu và ý nghĩa của output là giao diện cần được duy trì có chủ đích.
- Thay đổi nội bộ producer không ảnh hưởng consumer nếu hợp đồng vẫn giữ nguyên.

Một hợp đồng tốt chỉ công bố dữ liệu mà consumer thực sự cần. Nó không phải bản sao toàn bộ state và cũng không nên trở thành danh sách mọi thuộc tính provider có thể trả về.

## 2. Xác định ranh giới state trước khi định nghĩa output

Ranh giới state nên dựa trên quyền sở hữu và vòng đời vận hành. Các tài nguyên thường được đặt cùng state khi chúng thay đổi, triển khai và khôi phục như một đơn vị. Có thể cân nhắc tách state khi các nhóm sở hữu khác nhau, nhịp thay đổi khác nhau, phạm vi quyền truy cập khác nhau hoặc quy trình triển khai cần độc lập.

Ví dụ một hệ thống có thể chia thành:

| State | Trách nhiệm | Dữ liệu có thể công bố |
| --- | --- | --- |
| `network` | VPC, subnet, route, gateway và quy tắc mạng dùng chung | VPC ID, subnet IDs theo vai trò, network CIDR, security group dùng chung |
| `platform` | Cluster, identity nền tảng, registry và dịch vụ dùng chung | Cluster endpoint, cluster name, registry URL, role ARN |
| `application` | Workload, service, load balancer và cấu hình riêng ứng dụng | Service endpoint, tên tài nguyên, thông tin tích hợp cần thiết |
| `observability` | Log, metric, alert và dashboard | Workspace ID, endpoint nhận telemetry hoặc ID policy |

Không nên tách state chỉ vì một thư mục module đã lớn hoặc có nhiều resource. Tách state tạo thêm giao diện dữ liệu, quy trình orchestration, quyền đọc state và trách nhiệm xử lý lỗi giữa các phần. Nếu hai nhóm tài nguyên luôn thay đổi cùng nhau và không có ranh giới ownership rõ, giữ chúng trong cùng state có thể đơn giản hơn.

Khi phân chia, xác định rõ một tài nguyên chỉ có một state chịu trách nhiệm quản lý. Các consumer có thể tham chiếu ID của tài nguyên, nhưng không được đồng thời khai báo resource block để quản lý cùng đối tượng đó trong state riêng.

## 3. Thiết kế output như một giao diện công khai

Terraform output ở root module là điểm công bố dữ liệu tự nhiên cho state consumer. Output nên dùng tên ổn định và mô tả vai trò của giá trị thay vì để lộ tên resource nội bộ. Ví dụ, `private_subnet_ids` có ý nghĩa rõ hơn `aws_subnet_private_ids` nếu cấu trúc module có thể thay đổi.

Ví dụ producer `network` công bố một object:

```hcl
output "network_contract" {
  description = "Thông tin mạng dùng chung cho các state consumer"

  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    network_cidr       = aws_vpc.main.cidr_block
    private_subnet_ids = sort([for subnet in aws_subnet.private : subnet.id])
    public_subnet_ids  = sort([for subnet in aws_subnet.public : subnet.id])
  }
}
```

Object gom những trường thuộc cùng một giao diện vào một output. Producer có thể đổi tên resource hoặc chuyển sang module con mà vẫn giữ `network_contract.network_id` và các trường đã công bố. Các danh sách được sắp xếp để consumer nhận thứ tự ổn định giữa các lần plan; nếu thứ tự có ý nghĩa, cần định nghĩa rõ cách sắp xếp hoặc dùng map có key thay vì dựa vào vị trí phần tử.

Output chỉ được đọc từ root module. Nếu giá trị nằm trong child module, root module phải khai báo output trung gian để công bố nó:

```hcl
module "network" {
  source = "./modules/network"
}

output "network_contract" {
  description = "Giao diện mạng công bố cho state khác"
  value       = module.network.network_contract
}
```

Hợp đồng nên có các thuộc tính sau:

- **Tên ổn định:** consumer tham chiếu tên output và tên trường có chủ đích.
- **Kiểu rõ ràng:** ID là string, danh sách ID là list, tập thuộc tính liên quan là object, ánh xạ theo vai trò là map.
- **Ý nghĩa rõ:** `private_subnet_ids` luôn là subnet riêng tư phù hợp cho workload, không thay đổi ý nghĩa theo môi trường.
- **Phạm vi tối thiểu:** chỉ công bố giá trị consumer cần để tích hợp.
- **Có phiên bản:** khi thay đổi không tương thích, có thể đưa ra giao diện mới trong thời gian chuyển đổi.

Không nên xuất toàn bộ object resource hoặc các thuộc tính provider không cần thiết. Điều đó làm consumer phụ thuộc vào chi tiết triển khai và tăng nguy cơ phá vỡ hợp đồng khi provider thay đổi schema hoặc module tái cấu trúc.

## 4. Đọc hợp đồng từ state producer

`terraform_remote_state` là data source tích hợp cho phép cấu hình consumer đọc root outputs của state khác. Ví dụ consumer `application` đọc state `network` lưu trong S3:

```hcl
variable "network_state_bucket" {
  type        = string
  description = "Bucket lưu Terraform state của network"
}

variable "network_state_key" {
  type        = string
  description = "Key state của network environment"
}

variable "aws_region" {
  type = string
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = var.network_state_key
    region = var.aws_region
  }
}

locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network.private_subnet_ids[0]
}
```

Data source cần biết backend, bucket, key và vùng lưu state. Quyền truy cập nên được cấp qua identity của runner hoặc cơ chế xác thực chuẩn của backend; không ghi access key hay secret trực tiếp trong HCL. Các giá trị bucket/key thường được truyền qua biến theo môi trường để consumer trỏ đúng producer state.

`terraform_remote_state` chỉ cung cấp các root outputs trong biểu thức Terraform, nhưng quyền đọc state object của backend thường cho phép đọc toàn bộ snapshot state. State có thể chứa thuộc tính nhạy cảm của resource ngay cả khi không xuất chúng thành output. Vì vậy, quyền đọc remote state là quyền truy cập dữ liệu nhạy cảm ở cấp state, không chỉ là quyền xem một vài output.

Nếu producer state chứa dữ liệu mà consumer không nên được phép đọc, hãy cân nhắc công bố hợp đồng qua một hệ thống riêng có quyền truy cập hẹp hơn, ví dụ Parameter Store, DNS, service registry hoặc một kho cấu hình được kiểm soát. Producer có thể ghi các giá trị được phép công bố vào hệ thống đó; consumer đọc đúng những trường cần thiết bằng quyền riêng. Cách này giảm việc phải cấp quyền đọc toàn bộ state cho consumer.

## 5. Quy định tính tương thích và phiên bản hợp đồng

Hợp đồng là giao diện dùng chung, nên thay đổi phải được đánh giá giống thay đổi API. Thêm một trường mới thường ít rủi ro nếu consumer cũ không cần trường đó. Xóa hoặc đổi tên trường, đổi kiểu dữ liệu, thay đổi đơn vị hay thay đổi ý nghĩa là thay đổi có thể phá vỡ consumer.

| Thay đổi | Mức tương thích thường gặp | Cách xử lý |
| --- | --- | --- |
| Thêm trường tùy chọn mới | Tương thích nếu consumer cũ bỏ qua trường lạ | Công bố bổ sung và ghi rõ ý nghĩa |
| Thêm trường bắt buộc cho consumer mới | Có thể tương thích với consumer cũ, nhưng cần kiểm tra logic consumer | Cập nhật consumer theo đợt |
| Đổi tên hoặc xóa trường | Không tương thích | Tạo phiên bản output mới, duy trì trường cũ trong giai đoạn chuyển đổi |
| Đổi string thành list hoặc object | Không tương thích | Tạo trường mới với kiểu dữ liệu mới |
| Đổi ý nghĩa hoặc phạm vi của ID | Không tương thích dù kiểu dữ liệu không đổi | Tạo contract version mới và tài liệu hóa sự khác biệt |
| Thay đổi thứ tự list | Có thể phá consumer dùng index cố định | Sắp xếp ổn định hoặc chuyển sang map theo key |

Một cách đơn giản là đặt `contract_version` trong object output. Khi thay đổi không tương thích, producer công bố output mới hoặc object mới với version mới:

```hcl
output "network_contract_v1" {
  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = sort([for subnet in aws_subnet.private : subnet.id])
  }
}

output "network_contract_v2" {
  value = {
    contract_version = 2
    network_id       = aws_vpc.main.id
    subnets_by_zone = {
      for subnet in aws_subnet.private : subnet.availability_zone => subnet.id...
    }
  }
}
```

Trong ví dụ, v2 cung cấp subnet theo map keyed bởi availability zone thay cho list. Consumer mới có thể chọn subnet theo vùng mà không phụ thuộc vào vị trí phần tử. Producer giữ v1 trong giai đoạn migration để consumer cũ tiếp tục hoạt động. Khi mọi consumer đã chuyển sang v2 và không còn phụ thuộc v1, nhóm sở hữu mới lên kế hoạch loại bỏ v1.

Không tăng version chỉ vì một resource nội bộ đổi tên nếu output công khai không đổi. Version phản ánh thay đổi hợp đồng, không phản ánh mọi lần sửa implementation. Đồng thời, không dùng cùng một version cho hai cấu trúc hoặc ý nghĩa khác nhau.

## 6. Tránh phụ thuộc vào chi tiết nội bộ và vòng phụ thuộc

Một hợp đồng tốt công bố capability hoặc vai trò, không phơi bày cách producer tạo ra nó. Ví dụ consumer cần subnet riêng tư có thể dùng `private_subnet_ids`; consumer không cần biết producer dùng `aws_subnet.private`, module `network-core` hay một module bên thứ ba.

Tránh các dạng liên kết sau:

- Consumer dựa vào địa chỉ resource nội bộ của producer hoặc tên module con.
- Consumer lấy toàn bộ state rồi tự tìm các trường không được công bố như giao diện.
- Producer đọc output của consumer để hoàn thành cấu hình của chính nó, tạo vòng phụ thuộc hai chiều.
- Consumer dựa vào index list không được đảm bảo ổn định.
- Một state công bố giá trị được tạo từ resource mà state khác đang sở hữu.

Đồ thị dependency của Terraform chỉ mô tả các quan hệ trong một lần chạy cấu hình. `terraform_remote_state` là data source đọc snapshot của state producer; nó không tạo một dependency graph xuyên qua hai state. Terraform không tự biết phải apply state `network` trước state `application`, cũng không tự chạy lại consumer khi output producer thay đổi.

Do đó, quy trình CI/CD hoặc hệ thống điều phối phải quản lý thứ tự: triển khai producer, chờ apply hoàn tất, sau đó mới plan/apply consumer. Nếu consumer có thể chạy độc lập, pipeline vẫn cần bảo đảm producer đã công bố contract cần thiết. Không thể dùng `depends_on` trong consumer để buộc một state khác được apply trước.

Thiết kế ownership theo một chiều giúp tránh vòng phụ thuộc. Ví dụ, state network công bố subnet IDs; state application tiêu thụ subnet IDs và công bố endpoint ứng dụng; state observability tiêu thụ endpoint để cấu hình giám sát. Nếu network cần thông tin của ứng dụng để tạo route hoặc policy, xem xét đưa thông tin chung vào một input contract do pipeline hoặc hệ thống cấu hình quản lý, thay vì để hai state đọc lẫn nhau.

## 7. Quản lý thay đổi và thời điểm đọc dữ liệu

Output producer được cập nhật khi state producer được ghi sau một lần apply thành công. Consumer đọc snapshot đang tồn tại tại thời điểm data source được đánh giá. Nếu producer vừa thay đổi nhưng chưa apply, consumer vẫn đọc giá trị cũ. Nếu producer đang apply, consumer có thể đọc snapshot trước lần cập nhật mới được ghi.

Vì vậy, khi một thay đổi producer làm thay đổi contract:

1. Xác định output nào thay đổi và liệu thay đổi có tương thích ngược không.
2. Triển khai producer và xác nhận apply đã hoàn tất, state đã ghi snapshot mới.
3. Đọc lại các output công bố hoặc kiểm tra dữ liệu qua kênh công bố.
4. Chạy plan consumer để xem thay đổi nào phát sinh từ giá trị mới.
5. Đánh giá tác động đến resource đang chạy trước khi apply consumer.

Nếu consumer plan trước khi producer apply, nó có thể tạo plan dựa trên output cũ. Với saved plan, giá trị remote state đã đọc tại thời điểm tạo plan được lưu trong plan; không giả định apply plan cũ sẽ tự đọc lại contract mới. Khi producer đã thay đổi, tạo plan consumer mới để đánh giá trạng thái hiện tại.

Tránh để consumer apply đồng thời với thay đổi phá vỡ hợp đồng của producer. Một giai đoạn chuyển đổi có thể giữ cả v1 và v2 trong producer, chuyển consumer từng bước, xác nhận không còn consumer dùng v1 rồi mới xóa v1. Cách này cho phép các nhóm triển khai theo nhịp riêng mà vẫn duy trì giao diện tương thích.

## 8. Bảo mật và phân quyền dữ liệu công bố

Outputs được lưu trong state. Thuộc tính `sensitive = true` giúp Terraform che giá trị trong một số đầu ra CLI và giao diện, nhưng không mã hóa giá trị trong state và không biến output thành một kênh bí mật an toàn. Không công bố password, private key, token, database credential hoặc secret chỉ vì consumer cần sử dụng chúng.

```hcl
output "database_endpoint" {
  description = "Endpoint kết nối database"
  value       = aws_db_instance.main.address
}
```

Endpoint thường là thông tin định tuyến chứ không phải credential. Consumer cần lấy secret bằng cơ chế quản lý bí mật phù hợp và identity runtime có quyền tối thiểu. Ví dụ, producer có thể công bố ARN hoặc tên tham chiếu của secret; workload lấy giá trị secret trực tiếp từ secret manager khi chạy. Cách này tránh đưa bí mật vào output và state của nhiều workspace.

Phân quyền đọc state producer cần được đánh giá kỹ. Nếu dùng `terraform_remote_state`, người hoặc runner có thể cần quyền đọc object state đầy đủ. Hạn chế quyền theo bucket/key hoặc workspace khi backend hỗ trợ, bật mã hóa và audit truy cập, và không cấp quyền đọc state rộng cho mọi consumer nếu dữ liệu trong state không phù hợp để chia sẻ.

Nếu dùng Parameter Store hoặc service registry làm kênh công bố, chỉ ghi những giá trị được phép chia sẻ, bảo vệ quyền ghi của producer và quyền đọc của consumer, đồng thời quản lý version/namespace để tránh ghi đè nhầm môi trường. Kênh công bố bên ngoài cũng cần một quy ước contract và quy trình thay đổi tương thích.

## 9. Ví dụ hoàn chỉnh về producer và consumer

Producer quản lý network và công bố contract ở root module:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr
  availability_zone = each.key
}

output "network_contract" {
  description = "Contract v1 cho workload dùng mạng riêng"

  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = { for zone, subnet in aws_subnet.private : zone => subnet.id }
  }
}
```

Consumer đọc contract và kiểm tra version trước khi dùng:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = var.network_state_key
    region = var.aws_region
  }
}

locals {
  network_contract = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network_contract.private_subnet_ids[var.availability_zone]

  lifecycle {
    precondition {
      condition     = local.network_contract.contract_version == 1
      error_message = "Network contract version không được consumer này hỗ trợ."
    }
  }
}
```

Precondition giúp dừng plan/apply khi contract version không được hỗ trợ. Consumer cũng cần xử lý trường hợp zone không có trong map, kiểm tra key đầu vào và xác nhận subnet còn phù hợp với workload. Một version check không thay thế kiểm tra nội dung hoặc quyền truy cập.

Ví dụ này minh họa một giao diện nhỏ: consumer biết network ID và subnet theo availability zone, nhưng không cần biết resource name hay module layout của producer. Trong hệ thống thực tế, cần bổ sung backend config, biến, quyền truy cập và các thuộc tính resource còn thiếu theo môi trường cụ thể.

## 10. Checklist đánh giá hợp đồng dữ liệu

Trước khi công bố một output cho state khác, hãy kiểm tra:

1. Có ranh giới ownership rõ ràng và chỉ một state quản lý mỗi tài nguyên không?
2. Consumer thực sự cần trường nào? Có thể bỏ các thuộc tính không dùng không?
3. Tên output và trường có diễn đạt ý nghĩa ổn định thay vì tên resource nội bộ không?
4. Kiểu dữ liệu, đơn vị, thứ tự list, key map và giá trị rỗng đã được định nghĩa chưa?
5. Thay đổi nào là tương thích, thay đổi nào cần version mới?
6. Consumer có thể đọc state producer mà không được cấp quyền quá rộng không?
7. Contract có chứa secret hoặc dữ liệu nhạy cảm không cần thiết không?
8. Pipeline có bảo đảm producer apply xong trước khi consumer tạo plan mới không?
9. Có quy trình deprecate output cũ và xác nhận tất cả consumer đã di chuyển không?
10. Khi producer hoặc consumer thất bại giữa chừng, nhóm nào chịu trách nhiệm khôi phục và đối soát?

## 11. Bài tập tình huống

Một tổ chức có ba state: `network`, `application` và `monitoring`. State application hiện đọc trực tiếp nhiều trường từ remote state network, bao gồm ID của từng subnet, route table và security group nội bộ. Nhóm network muốn đổi cấu trúc module và chia subnet theo availability zone. Nhóm monitoring cũng cần biết endpoint ứng dụng nhưng chưa có output ổn định.

Hãy đề xuất một thiết kế hợp đồng dữ liệu mới và giải thích:

1. Những trường nào network nên công bố cho application? Trường nào nên giữ nội bộ?
2. Nên dùng list hay map cho subnet IDs nếu consumer cần chọn subnet theo availability zone?
3. Làm thế nào giữ consumer cũ hoạt động trong khi chuyển sang contract version mới?
4. Vì sao `depends_on` không thể đảm bảo state network được apply trước state application?
5. Nếu monitoring chỉ cần endpoint công khai, nên đọc remote state hay một kênh công bố hẹp hơn? Xét cả quyền truy cập và dữ liệu state.
6. Khi nào có thể xóa output cũ mà không làm hỏng pipeline của nhóm khác?

Một thiết kế tốt cho phép producer thay đổi implementation độc lập, consumer phụ thuộc vào một giao diện nhỏ và có version, đồng thời pipeline điều phối thứ tự triển khai giữa các state. Hợp đồng cần đủ ổn định để giảm liên kết chặt nhưng đủ rõ để mọi nhóm hiểu chính xác giá trị họ đang sử dụng.
