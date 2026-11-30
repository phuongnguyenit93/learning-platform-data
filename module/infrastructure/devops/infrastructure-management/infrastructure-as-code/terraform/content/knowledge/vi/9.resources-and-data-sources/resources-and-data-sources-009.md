# Kiểm soát ranh giới sở hữu khi tài nguyên được quản lý bởi nhiều công cụ

## Mục tiêu

Trong một hệ thống thực tế, hạ tầng có thể được vận hành bằng nhiều công cụ: Terraform tạo mạng và máy chủ, Ansible cấu hình hệ điều hành, Kubernetes controller quản lý workload, còn một nền tảng cloud hoặc đội vận hành có thể quản lý DNS và chính sách bảo mật. Việc phối hợp nhiều công cụ là bình thường, nhưng mỗi tài nguyên cần có ranh giới sở hữu rõ ràng. Nếu hai công cụ cùng nghĩ rằng chúng là chủ sở hữu của một tài nguyên, chúng có thể liên tục ghi đè thay đổi của nhau hoặc một lần triển khai có thể xóa tài nguyên mà công cụ khác đang sử dụng.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Bài này tập trung vào cách xác định công cụ sở hữu tài nguyên, khi nào nên dùng `resource` hoặc `data source`, cách tiếp nhận tài nguyên có sẵn bằng import và cách phối hợp khi chuyển quyền quản lý.

Sau khi hoàn thành, bạn có thể:

- Xác định một tài nguyên đang được quản lý bởi công cụ hoặc Terraform state nào.
- Giải thích vì sao một đối tượng không nên bị quản lý đồng thời bởi nhiều Terraform state hoặc nhiều bộ điều khiển ghi.
- Dùng `data source` để đọc thông tin của tài nguyên do hệ thống khác sở hữu.
- Dùng import để đưa tài nguyên hiện có vào phạm vi quản lý của Terraform.
- Phân biệt `terraform state rm` với thao tác xóa tài nguyên thật.
- Sử dụng `ignore_changes` có chủ đích khi một số thuộc tính được công cụ khác điều khiển.
- Thiết kế quy trình bàn giao ownership có kiểm soát và review được bằng `terraform plan`.

## Ranh giới sở hữu có ý nghĩa gì?

Terraform quản lý tài nguyên thông qua resource block và state. Resource block mô tả trạng thái mong muốn; state lưu ánh xạ giữa địa chỉ resource trong cấu hình với đối tượng thật mà provider quản lý. Khi chạy plan, Terraform so sánh cấu hình, state và thông tin provider đọc được để đề xuất thay đổi.

Một tài nguyên có thể được nhiều hệ thống sử dụng, nhưng nên có một chủ sở hữu có thẩm quyền ghi cho vòng đời của nó. Chủ sở hữu chịu trách nhiệm tạo, cập nhật và xóa tài nguyên. Các công cụ khác có thể đọc thông tin hoặc quản lý một lớp khác có ranh giới rõ ràng.

Ví dụ về phân chia trách nhiệm:

| Đối tượng hoặc lớp cấu hình | Công cụ sở hữu | Công cụ khác có thể làm gì |
|---|---|---|
| VPC, subnet, route table | Terraform network state | Module ứng dụng đọc VPC/subnet ID để triển khai workload |
| Cấu hình hệ điều hành bên trong VM | Ansible | Terraform tạo VM và cung cấp địa chỉ kết nối |
| Deployment, Service trong Kubernetes | Kubernetes controller hoặc GitOps controller | Terraform tạo cluster và xuất endpoint/credential theo cơ chế an toàn |
| DNS zone được quản lý bởi đội DNS | Hệ thống DNS hoặc Terraform state chuyên trách | Terraform ứng dụng đọc zone ID hoặc hostname cần dùng |
| Tài nguyên cloud đã được tạo thủ công | Chủ sở hữu hiện tại cho đến khi bàn giao | Terraform đọc bằng data source hoặc tiếp nhận bằng import sau khi thống nhất |

Ranh giới này cần được xác định ở mức đối tượng và thuộc tính. Ví dụ Terraform có thể sở hữu vòng đời máy ảo, trong khi Ansible quản lý package và file cấu hình bên trong máy. Hai công cụ làm việc trên hai lớp khác nhau nên không tranh chấp việc tạo hoặc xóa cùng một đối tượng cloud.

## Rủi ro khi có nhiều chủ sở hữu

Nếu hai Terraform state cùng khai báo một VPC bằng resource, mỗi state sẽ duy trì một ánh xạ riêng đến cùng một đối tượng thật. Terraform không tự biết state còn lại đang quản lý đối tượng đó. Một state có thể đề xuất cập nhật hoặc xóa VPC mà state khác vẫn coi là của mình.

Khi hai công cụ cùng ghi vào một đối tượng, có thể xảy ra các tình huống:

- Công cụ A đặt thuộc tính `tags`, sau đó công cụ B ghi lại toàn bộ bộ tag theo cấu hình riêng.
- Terraform plan liên tục đề xuất sửa một giá trị do controller khác chủ động thay đổi.
- Một state bị mất hoặc thay đổi địa chỉ resource, khiến Terraform đề xuất tạo mới trong khi đối tượng cũ vẫn tồn tại.
- Một pipeline chạy destroy và xóa tài nguyên mà một ứng dụng hoặc hệ thống khác đang phụ thuộc.
- Người vận hành không biết công cụ nào là nơi cần sửa cấu hình gốc, dẫn đến drift lặp lại.

State locking giúp tránh nhiều tiến trình đồng thời ghi vào cùng một state khi backend hỗ trợ khóa. Nó không điều phối các Terraform state khác nhau, cũng không khóa thao tác từ Ansible, CloudFormation, giao diện cloud hoặc controller Kubernetes. Vì vậy, locking không thay thế quy tắc ownership.

## Dùng resource hay data source?

`resource` khai báo một đối tượng Terraform chịu trách nhiệm quản lý vòng đời. `data` khai báo một truy vấn chỉ đọc để lấy thông tin về đối tượng được quản lý ở nơi khác hoặc được provider cung cấp.

| Khối HCL | Mục đích | Tác động tới ownership |
|---|---|---|
| `resource` | Tạo, cập nhật hoặc xóa đối tượng theo cấu hình | Terraform state hiện tại nhận quyền quản lý vòng đời đối tượng |
| `data` | Tra cứu và đọc thuộc tính của đối tượng | Không tiếp nhận quyền quản lý vòng đời đối tượng |

Giả sử đội network đã tạo VPC và chịu trách nhiệm quản lý nó. Module ứng dụng chỉ cần VPC ID để tạo security group hoặc subnet bổ sung theo quyền được giao. Nếu module chỉ cần đọc VPC, hãy dùng data source:

```hcl
variable "shared_vpc_id" {
  description = "ID của VPC do đội network quản lý."
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  description = "CIDR của VPC dùng chung."
  value       = data.aws_vpc.shared.cidr_block
}
```

Data source `aws_vpc.shared` tra cứu VPC theo ID và cho phép cấu hình sử dụng các thuộc tính như `cidr_block`. Nó không tạo VPC và không ghi VPC đó thành resource được quản lý trong state. Provider AWS vẫn cần được cấu hình với quyền đọc phù hợp.

Nếu một resource được tạo bởi resource block khác trong cùng cấu hình, hãy tham chiếu trực tiếp resource đó thay vì dùng data source để truy vấn lại. Tham chiếu trực tiếp rõ ràng hơn và tạo dependency trong đồ thị Terraform.

## Đọc dữ liệu từ Terraform state hoặc hệ thống công bố thông tin

Khi một Terraform root module sở hữu VPC và root module khác cần sử dụng thông tin mạng, có một số cách trao đổi dữ liệu:

1. Module cung cấp output và module gọi truyền output đó vào input khi chúng nằm trong cùng một root module.
2. Root module công bố output để hệ thống khác đọc qua `terraform_remote_state`.
3. Hệ thống sở hữu công bố ID hoặc endpoint qua Parameter Store, service catalog, DNS hoặc một registry được kiểm soát; module tiêu thụ dùng data source phù hợp để đọc.

Ví dụ đọc output từ một remote state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "network/prod/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_vpc_id             = data.terraform_remote_state.network.outputs.vpc_id
  shared_private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

Ví dụ giả định state của network được lưu ở S3 và root module network đã công bố hai output có tên tương ứng. Người cấu hình cần cung cấp quyền truy cập backend và chọn đúng key cho môi trường. Không sao chép thông tin xác thực vào cấu hình; dùng role hoặc cơ chế xác thực của môi trường chạy.

`terraform_remote_state` cung cấp output của root module, nhưng quyền đọc backend thường đồng nghĩa với khả năng đọc đối tượng state lưu trữ. Vì state có thể chứa nhiều thuộc tính nhạy cảm hơn các output đang dùng, hãy đánh giá quyền truy cập thật kỹ. Nếu người tiêu thụ chỉ cần một vài ID công khai trong nội bộ, một Parameter Store hoặc registry với quyền truy cập giới hạn có thể tạo ranh giới bảo mật tốt hơn.

## Tiếp nhận tài nguyên có sẵn bằng import

Đôi khi Terraform cần trở thành chủ sở hữu của một tài nguyên đã tồn tại, chẳng hạn VPC được tạo thủ công trước khi dự án áp dụng Infrastructure as Code. Không nên khai báo resource rồi apply để tạo một VPC trùng lặp. Hãy dùng import để gắn đối tượng thật vào địa chỉ resource trong Terraform state.

Với Terraform hỗ trợ import block (Terraform 1.5 trở lên), có thể mô tả việc tiếp nhận trong cấu hình:

```hcl
resource "aws_vpc" "shared" {
  cidr_block           = "10.30.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name      = "shared-prod"
    ManagedBy = "Terraform"
  }
}

import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
```

`to` là địa chỉ resource đích trong cấu hình; `id` là định danh mà provider dùng để tìm tài nguyên hiện có. ID trong ví dụ chỉ là giá trị giả. Hãy lấy ID từ hệ thống có thẩm quyền và kiểm tra đúng tài khoản, region, VPC cùng quyền sở hữu trước khi import.

Quy trình tiếp nhận an toàn:

1. Xác định ai đang sở hữu VPC và liệu công cụ cũ có còn tự động cập nhật nó hay không.
2. Thống nhất thời điểm bàn giao; tạm dừng các pipeline hoặc controller có thể ghi vào cùng đối tượng trong lúc chuyển quyền.
3. Viết resource block mô tả đúng các thuộc tính mà Terraform sẽ quản lý.
4. Thêm import block hoặc dùng lệnh `terraform import` với địa chỉ và ID đã xác minh.
5. Chạy `terraform plan` và đọc kỹ các khác biệt giữa cấu hình với trạng thái thực tế.
6. Chỉ apply khi kế hoạch không đề xuất thay đổi ngoài phạm vi bàn giao.
7. Cập nhật tài liệu ownership và tắt đường ghi cũ sau khi xác nhận Terraform đã nhận quản lý.

Import chỉ đưa đối tượng vào state; nó không tự bảo đảm resource block đã mô tả đầy đủ hoặc khớp trạng thái thực tế. Sau import, Terraform có thể đề xuất thay đổi nếu cấu hình không khớp. Đặc biệt, cần kiểm tra thuộc tính có thể gây thay thế hoặc xóa tài nguyên trước khi apply.

Lệnh CLI truyền thống cũng có thể dùng:

```shell
terraform import aws_vpc.shared vpc-0123456789abcdef0
```

Lệnh này cập nhật state để Terraform quản lý đối tượng tại địa chỉ đã nêu. Bạn vẫn cần có resource block tương ứng trong cấu hình và review plan sau import.

## Chuyển tài nguyên giữa hai Terraform state

Một trường hợp nhạy cảm hơn là chuyển một tài nguyên từ state A sang state B, ví dụ tách network ra khỏi một root module lớn thành một state riêng. Mục tiêu là duy trì một chủ sở hữu trong toàn bộ quá trình và tránh để cả hai state cùng quản lý cùng một đối tượng.

Trước khi chuyển:

- Xác định chính xác địa chỉ resource trong state nguồn và ID thật của đối tượng.
- Sao lưu state nguồn theo quy trình của backend và bảo đảm có thể khôi phục.
- Tạm dừng apply ở cả hai pipeline để không có thay đổi đồng thời.
- Chuẩn bị cấu hình đích và import block với đúng thuộc tính.
- Thống nhất thứ tự gỡ resource khỏi cấu hình/state nguồn và tiếp nhận vào state đích.

`terraform state rm` có thể gỡ một địa chỉ khỏi state mà không xóa đối tượng thật:

```shell
terraform state rm aws_vpc.shared
```

Lệnh này chỉ xóa ánh xạ quản lý trong state hiện tại. VPC vẫn tồn tại trong tài khoản cloud. Nếu resource block vẫn còn trong cấu hình của state nguồn, lần plan tiếp theo có thể đề xuất tạo một VPC mới để đáp ứng cấu hình đó. Vì vậy, phải đồng bộ việc gỡ resource block khỏi cấu hình nguồn với thao tác tách khỏi state, trong thời gian đã khóa các pipeline liên quan.

Sau khi đối tượng không còn được state nguồn quản lý, import nó vào state đích theo quy trình ở phần trước. Xác minh state đích có đúng một địa chỉ resource cho đối tượng, rồi chạy plan ở cả hai phía: state nguồn không được đề xuất tạo lại hoặc xóa đối tượng đã bàn giao; state đích không được đề xuất tạo trùng hoặc thay thế tài nguyên ngoài dự kiến.

Không nhầm `terraform state rm` với `terraform destroy`. `state rm` bỏ theo dõi; `destroy` yêu cầu provider xóa tài nguyên thật. Với backend từ xa hoặc môi trường nhiều nhóm, thực hiện bàn giao theo quy trình thay đổi có người review và lưu lại state backup trước khi thao tác.

## Khi công cụ khác chỉ quản lý một số thuộc tính

Đôi khi Terraform sở hữu vòng đời resource nhưng một công cụ khác được phép cập nhật một thuộc tính nhất định. Ví dụ, một hệ thống kiểm kê tự động thêm tag `LastScannedAt` vào instance, trong khi Terraform quản lý các tag định danh và cấu hình máy chủ.

Terraform có lifecycle meta-argument `ignore_changes` để bỏ qua khác biệt ở những thuộc tính đã được ủy quyền cho công cụ khác quản lý:

```hcl
resource "example_instance" "app" {
  image_id      = var.image_id
  instance_type = var.instance_type

  tags = {
    Service     = "orders-api"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

Ví dụ trên minh họa cú pháp, nhưng bỏ qua toàn bộ `tags` thường quá rộng nếu Terraform vẫn phải bảo đảm các tag quan trọng. Trong thực tế, chỉ ignore thuộc tính hoặc phần tử cụ thể mà công cụ khác được quyền thay đổi, nếu provider và schema cho phép tham chiếu phần đó. Hãy ghi rõ công cụ nào được quyền ghi và lý do.

`ignore_changes` ảnh hưởng đến cách Terraform xử lý khác biệt trong các lần cập nhật; nó không chuyển quyền tạo hoặc xóa resource sang công cụ khác. Terraform vẫn sở hữu vòng đời resource và vẫn có thể xóa nó nếu cấu hình yêu cầu. Không dùng `ignore_changes = all` để che một cuộc xung đột ownership chưa được giải quyết.

Nếu có thể, hãy chia tài nguyên thành các đối tượng độc lập thay vì chia sẻ quyền ghi trên một resource. Ví dụ, một Terraform module quản lý VPC và subnet; một hệ thống DNS quản lý record trong zone riêng. Khi các đối tượng có vòng đời độc lập, ranh giới ownership rõ hơn và ít cần bỏ qua drift.

## Tag và tài liệu hóa chủ sở hữu

Tag giúp người vận hành tìm ra ai chịu trách nhiệm cho tài nguyên. Có thể chuẩn hóa các tag như:

```hcl
locals {
  ownership_tags = {
    ManagedBy   = "Terraform"
    OwnerTeam   = "platform-network"
    Service     = "shared-network"
    Environment = var.environment
  }
}
```

Không phải provider hoặc loại tài nguyên nào cũng hỗ trợ tag, nhưng nơi có thể áp dụng thì hãy dùng cùng một quy ước. Tag là tín hiệu hỗ trợ truy vết, không phải cơ chế khóa ownership. Tài liệu của dự án vẫn cần ghi:

- Địa chỉ resource trong Terraform state hoặc tên stack của công cụ sở hữu.
- Team và pipeline có quyền thay đổi tài nguyên.
- Các công cụ khác chỉ đọc hay được phép quản lý thuộc tính nào.
- Output, parameter hoặc registry mà consumer dùng để tìm ID.
- Quy trình import, bàn giao, rollback và xử lý sự cố.

Với tài nguyên dùng chung, xác định rõ người phê duyệt thay đổi và thông báo tới các consumer trước khi đổi output hoặc ID. Điều này giúp tránh việc thay đổi một tài nguyên nền tảng làm ảnh hưởng bất ngờ tới nhiều module ứng dụng.

## Review plan để phát hiện xung đột ownership

Trước khi apply, dùng plan để kiểm tra Terraform có đang cố giành quyền sở hữu hoặc ghi đè thay đổi của công cụ khác hay không:

```shell
terraform init
terraform validate
terraform plan
```

Khi đọc plan, hãy chú ý:

- Resource nào sẽ được tạo dù đối tượng tương tự đã tồn tại ngoài state?
- Resource nào có thuộc tính bị thay đổi lặp lại sau mỗi lần một controller khác reconcile?
- Có hành động `-/+` hoặc destroy đối với tài nguyên dùng chung không?
- Data source có đọc đúng ID, account, region và môi trường không?
- Sau khi import, cấu hình có khớp với trạng thái hiện có không?
- Có `ignore_changes` nào đang che một phạm vi lớn hơn quyền đã thống nhất không?
- Backend và workspace có đúng state sở hữu tài nguyên không?

Nếu thấy hai công cụ cùng ghi, hãy dừng apply và xác định chủ sở hữu có thẩm quyền. Một plan sạch không tự chứng minh ranh giới ownership đúng; công cụ ngoài Terraform có thể thay đổi tài nguyên sau thời điểm plan. Cần kiểm tra pipeline, controller và quy trình vận hành của đối tượng.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform đề xuất tạo resource đã tồn tại | Resource chưa được import vào state hoặc đang ở state khác | Xác minh owner và ID; dùng data source nếu chỉ đọc hoặc import nếu bàn giao cho Terraform |
| Hai state cùng hiển thị một đối tượng | Cùng ID đã được import hoặc khai báo vào nhiều state | Chọn một state sở hữu, tạm dừng apply và gỡ ánh xạ trùng theo quy trình bàn giao |
| Plan liên tục đổi tag hoặc thuộc tính | Công cụ khác đang ghi giá trị khác với cấu hình Terraform | Xác định chủ sở hữu thuộc tính; thống nhất một writer hoặc ignore_changes có phạm vi hẹp |
| `terraform state rm` xong plan lại đề xuất tạo mới | Resource block vẫn còn trong cấu hình nguồn | Gỡ resource block khỏi cấu hình nguồn cùng quy trình chuyển state trước lần plan tiếp theo |
| Import xong plan đề xuất thay thế | Cấu hình không khớp thuộc tính thực tế hoặc có thuộc tính ForceNew | Kiểm tra diff, schema provider và ID; điều chỉnh cấu hình trước khi apply |
| Data source không tìm thấy tài nguyên | Sai ID, region, account, filter hoặc thiếu quyền đọc | Kiểm tra provider config, filter và quyền truy cập; không chuyển sang resource để tạo trùng |
| State locking không ngăn được công cụ khác ghi | Lock chỉ áp dụng cho state/backend hỗ trợ khóa đó | Phối hợp pipeline và controller; áp dụng quy tắc ownership ngoài state lock |

## Bài tự kiểm tra

1. Vì sao một tài nguyên chỉ nên có một chủ sở hữu có thẩm quyền ghi cho vòng đời của nó?
2. Khi module chỉ cần đọc VPC do đội network quản lý, vì sao data source phù hợp hơn resource block?
3. Import khác gì với việc tạo một resource mới bằng `terraform apply`?
4. `terraform state rm` có xóa tài nguyên thật không? Điều gì xảy ra nếu resource block vẫn còn trong cấu hình?
5. State locking có ngăn Ansible hoặc một Terraform state khác thay đổi cùng tài nguyên không?
6. Khi nào `ignore_changes` phù hợp và vì sao không nên dùng nó để che mọi drift?

Bạn hoàn thành bài khi có thể xác định công cụ sở hữu một tài nguyên, chọn giữa đọc bằng data source và tiếp nhận bằng import, giải thích tác động của state rm, và đề xuất một quy trình bàn giao không tạo hai chủ sở hữu đồng thời.

Trong module Terraform, ownership rõ ràng giúp `plan` phản ánh đúng thay đổi mà nhóm chịu trách nhiệm. Hãy thiết kế module, state, output và quy trình CI/CD theo ranh giới tài nguyên; dùng data source cho consumer chỉ đọc, import khi có bàn giao chính thức, và review mọi thay đổi có thể ảnh hưởng đến tài nguyên được nhiều hệ thống sử dụng.
