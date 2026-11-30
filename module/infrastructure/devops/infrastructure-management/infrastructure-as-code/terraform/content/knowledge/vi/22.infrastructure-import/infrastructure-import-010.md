# Thực hành nhập theo lô nhỏ và lưu bằng chứng đối chiếu tài nguyên

Khi một tổ chức đã có hạ tầng được tạo bằng console, CLI hoặc công cụ khác, Terraform có thể tiếp nhận quyền quản lý các tài nguyên đó thông qua thao tác import. Import gắn một resource address trong cấu hình với một đối tượng thật trên nền tảng và ghi nhận mapping vào state. Nó không tạo lại tài nguyên, cũng không tự bảo đảm cấu hình HCL đã mô tả đầy đủ trạng thái mong muốn.

Với hệ thống đang vận hành, nhập hàng loạt resource trong một lần dễ làm khó xác định nguyên nhân khi ID sai, địa chỉ cấu hình không khớp hoặc plan phát hiện nhiều khác biệt. Một quy trình an toàn chia công việc thành các lô nhỏ theo nhóm tài nguyên và mức độ rủi ro, lưu bằng chứng trước/sau, đối chiếu từng remote ID với resource address, rồi review plan sau mỗi lô. Bằng chứng giúp nhóm trả lời được tài nguyên nào đã được nhập, vào state nào, bởi ai, từ nguồn nào và còn khác biệt gì cần xử lý.

Sau bài học này, người học có thể:

- Lập inventory tài nguyên hiện có và xác minh remote ID trước khi import.
- Ánh xạ chính xác remote object với resource address trong Terraform.
- Phân biệt `terraform import` CLI với import block khai báo.
- Chia import thành các lô nhỏ có phạm vi và tiêu chí hoàn thành rõ ràng.
- Sao lưu và bảo vệ state trước khi thay đổi mapping.
- Review plan sau import để phát hiện drift và khác biệt cấu hình.
- Lưu bằng chứng đối chiếu có thể kiểm tra lại mà không làm lộ dữ liệu nhạy cảm.
- Xử lý lỗi import, import trùng và trường hợp một resource thuộc nhiều state.

## 1. Import là gì và không phải là gì?

Terraform cần state để ánh xạ resource address trong HCL tới remote object do provider quản lý. Khi một tài nguyên đã tồn tại nhưng chưa có trong state của root module, import giúp Terraform bắt đầu quản lý đối tượng đó.

Ví dụ cấu hình:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Nếu bucket đã tồn tại trên AWS nhưng chưa được quản lý trong state hiện tại, có thể import vào địa chỉ `aws_s3_bucket.logs` bằng ID mà AWS provider yêu cầu.

Import thực hiện ba việc ở mức khái niệm:

1. Xác định resource address trong cấu hình.
2. Gọi provider để nhận diện remote object bằng ID hoặc identity phù hợp.
3. Ghi mapping và các thuộc tính provider đọc được vào Terraform state.

Import không tự động:

- Tạo resource block hoàn chỉnh trong HCL khi dùng lệnh CLI truyền thống.
- Làm cho cấu hình hiện tại khớp với mọi thuộc tính thực tế.
- Sửa drift hoặc tự quyết định thuộc tính nào nên thay đổi.
- Chuyển resource giữa nhiều state một cách an toàn nếu không có quy trình migration.
- Bảo đảm các resource phụ thuộc cũng đã được import.

Sau import, Terraform mới có đủ mapping để so sánh cấu hình với trạng thái provider đọc được. Plan tiếp theo có thể đề xuất cập nhật, thay thế hoặc hủy nếu HCL không phản ánh đúng resource hiện tại.

## 2. Xây inventory trước khi nhập

Không bắt đầu bằng việc chạy import cho mọi ID tìm thấy trong cloud account. Trước tiên cần lập inventory, xác định phạm vi ownership và kiểm tra chất lượng định danh.

Inventory nên được tạo từ nguồn có thẩm quyền như cloud API, CMDB, tài liệu vận hành hoặc export được phê duyệt. Với mỗi resource, ghi lại ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| `environment` | Môi trường như dev, staging hoặc production. |
| `account_project` | Cloud account, subscription hoặc project sở hữu resource. |
| `region` | Region/zone nếu dịch vụ có phân vùng. |
| `resource_type` | Loại resource và provider tương ứng. |
| `remote_id` | ID hoặc identity mà provider dùng để import. |
| `resource_address` | Địa chỉ Terraform dự kiến quản lý resource. |
| `owner` | Nhóm hoặc hệ thống chịu trách nhiệm về resource. |
| `dependencies` | Resource liên quan cần được import trước hoặc cùng lô. |
| `risk` | Mức độ ảnh hưởng nếu import hoặc reconcile sai. |
| `evidence_source` | API, CMDB, ticket hoặc nguồn xác minh ID. |

Ví dụ inventory rút gọn:

| Environment | Resource | Remote ID | Terraform address | Owner | Risk |
| --- | --- | --- | --- | --- | --- |
| production | VPC | `vpc-0123456789abcdef0` | `aws_vpc.main` | platform-network | High |
| production | Subnet | `subnet-0123456789abcdef0` | `aws_subnet.private["app_a"]` | platform-network | High |
| production | Security group | `sg-0123456789abcdef0` | `aws_security_group.application` | platform-network | High |
| production | S3 bucket | `company-application-logs-prod` | `aws_s3_bucket.logs` | observability | High |

ID trong ví dụ là dữ liệu minh họa. Định dạng import ID phụ thuộc từng resource/provider; không suy ra ID từ tên hiển thị nếu provider yêu cầu một định danh khác.

### Xác minh remote ID

Trước khi import, đối chiếu:

- ID có tồn tại trong đúng account/project và region không?
- Resource có đúng loại và provider không?
- Tên, tag, owner và môi trường có khớp inventory không?
- Resource có đang được quản lý bởi một Terraform state khác không?
- Có resource nào cùng tên nhưng khác ID không?
- ID import có đúng định dạng mà provider yêu cầu không?

Tên hiển thị không luôn duy nhất. Remote ID thường là định danh quan trọng hơn, nhưng với một số loại resource provider yêu cầu composite ID hoặc identity object. Hãy tra cứu định dạng import của đúng phiên bản provider.

### Xác định ownership trước khi nhập

Một remote object chỉ nên có một state owner chính thức. Nếu resource đã được một root module khác quản lý, không import nó thêm vào state mới chỉ vì stack mới cần đọc một thuộc tính. Consumer nên lấy dữ liệu qua output, data source hoặc cơ chế công bố phù hợp.

Nếu cần chuyển ownership, đó là một migration riêng: xác minh state cũ, sao lưu hai state, chuyển mapping có kiểm soát và kiểm tra plan ở cả hai phía. Import trùng vào hai state có thể dẫn đến hai pipeline cùng thay đổi một remote object.

## 3. Chọn địa chỉ Terraform trước khi import

Resource address xác định vị trí resource trong cấu hình Terraform. Address cần ổn định và phản ánh vai trò của tài nguyên, không nên đặt tùy tiện theo thứ tự tìm thấy trong cloud inventory.

Ví dụ:

```text
aws_vpc.main
aws_subnet.private["app_a"]
module.network.aws_route_table.private["app_a"]
aws_s3_bucket.logs
```

Nếu resource dùng `count`, address có index số:

```text
aws_instance.worker[0]
```

Nếu resource dùng `for_each`, address có key:

```text
aws_instance.worker["api"]
```

Với resource trong module, cần ghi đầy đủ module path:

```text
module.application.aws_instance.web
```

### Tạo resource block tương ứng

Với lệnh `terraform import` CLI truyền thống, resource block phải tồn tại trong cấu hình trước khi import:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Địa chỉ trong lệnh import phải khớp với địa chỉ cấu hình. Nếu cấu hình dùng module, `count` hoặc `for_each`, phải dùng đúng address đầy đủ và đúng key/index.

### Chú ý provider configuration

Import sử dụng provider configuration của resource address. Nếu resource thuộc account hoặc region khác, hãy bảo đảm provider alias và module provider mapping trỏ đúng nơi.

Ví dụ:

```hcl
provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "company-application-logs-prod"
}
```

Credential nên được cấp qua môi trường chạy hoặc workload identity. Không hard-code access key vào HCL hay tệp biến được commit.

## 4. Chuẩn bị state trước khi import

Import là thao tác thay đổi state. Trước mỗi lô, cần xác nhận đúng root module, backend, workspace và provider identity.

Các kiểm tra cơ bản:

```bash
terraform version
terraform workspace show
terraform providers
terraform state list
```

Xác minh thêm:

- Đang ở đúng thư mục root module.
- Backend đang trỏ tới đúng state key/path của môi trường.
- Workspace đang chọn đúng.
- Provider account/project, region và alias khớp inventory.
- Credential có quyền đọc resource và cập nhật state.
- Không có pipeline hoặc người khác đang thực hiện migration trên cùng state.
- State locking được backend hỗ trợ và đang hoạt động.

### Sao lưu state

Trước khi import, tạo bản sao state theo quy trình backend. Với backend hỗ trợ versioning, xác minh version history và chính sách khôi phục. Với local state, lưu bản sao vào vùng được bảo vệ trước khi thay đổi.

Lệnh `terraform state pull` có thể xuất state hiện tại:

```bash
terraform state pull
```

Đầu ra có thể chứa dữ liệu nhạy cảm. Không đưa raw state vào log hoặc kênh chia sẻ rộng. Nếu cần lưu file backup, thực hiện trong vùng mã hóa, giới hạn quyền đọc và ghi lại thời điểm cùng state identity.

### Kiểm tra state hiện tại

```bash
terraform state list
```

Nếu address đã có trong state, không import lại vào cùng địa chỉ. Nếu remote ID đã được quản lý bởi address khác trong cùng state, cần xác định đó là cùng resource hay một mapping sai trước khi thay đổi.

Không dùng `terraform state rm` để “làm sạch” mapping trước khi hiểu ownership. Lệnh đó chỉ bỏ mapping khỏi state và không xóa remote object; dùng sai có thể khiến Terraform đề xuất tạo resource trùng ở lần plan sau.

## 5. Chọn phương thức import

Terraform có hai cách phổ biến để nhập resource: lệnh `terraform import` và import block khai báo trong HCL.

| Tiêu chí | `terraform import` CLI | Import block |
| --- | --- | --- |
| Cách mô tả | Địa chỉ và ID truyền trên dòng lệnh. | Khai báo trong cấu hình HCL. |
| Thời điểm ghi state | Lệnh import thực hiện import trực tiếp. | Import được thể hiện trong plan và thực hiện khi apply. |
| Review trước khi ghi | Cần quy trình và bằng chứng riêng; lệnh CLI không tạo saved plan review theo cách import block. | Có thể review plan trước khi apply. |
| Phù hợp | Import đơn lẻ hoặc quy trình vận hành trực tiếp có kiểm soát. | Import cần review, quản lý bằng Git và CI/CD. |
| Khả năng lặp lại | Lệnh cần được lưu lại trong hồ sơ vận hành. | Block là một phần cấu hình và có thể được review/version hóa. |

Lựa chọn tùy vào quy trình nhóm. Với production hoặc import theo lô, import block thường giúp thể hiện ý định trong HCL và review từng batch trước khi ghi state.

## 6. Cách 1: Import bằng lệnh CLI

Ví dụ resource block:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Import bucket đang tồn tại:

```bash
terraform import aws_s3_bucket.logs company-application-logs-prod
```

Terraform gọi provider để đọc đối tượng theo ID và ghi mapping vào state hiện tại. Lệnh này không tạo bucket mới và không tự sinh cấu hình HCL đầy đủ.

### Import vào module address

```bash
terraform import module.network.aws_vpc.main vpc-0123456789abcdef0
```

Resource block phải tồn tại trong module được gọi và provider mapping phải đúng.

### Import với `for_each`

Ví dụ resource:

```hcl
resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = each.value.ami
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}
```

Import một instance vào key `api`:

```bash
terraform import 'aws_instance.worker["api"]' i-0123456789abcdef0
```

Địa chỉ có dấu ngoặc và dấu nháy cần được quote theo shell đang dùng. Bash, PowerShell và CI runner có quy tắc quoting khác nhau; kiểm tra cú pháp trước khi thực hiện trên môi trường thật.

### Import CLI không tự sửa HCL

Sau khi import, chạy:

```bash
terraform plan
```

Plan có thể đề xuất cập nhật hoặc thay thế vì cấu hình HCL chưa khớp thuộc tính thật. Hãy đối chiếu provider attributes và cập nhật HCL theo trạng thái mong muốn trước khi apply. Không mặc định apply ngay sau import.

## 7. Cách 2: Import bằng import block

Import block được hỗ trợ từ Terraform 1.5 trở lên. Block mô tả remote object cần gắn vào resource address:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-application-logs-prod"
}
```

Resource block vẫn cần được khai báo:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-application-logs-prod"
}
```

Sau đó chạy plan:

```bash
terraform plan -out=import-batch-01.tfplan
```

Plan hiển thị thao tác import và những thay đổi khác nếu cấu hình chưa khớp. Review kỹ trước khi apply:

```bash
terraform show import-batch-01.tfplan
terraform apply import-batch-01.tfplan
```

Khi apply, Terraform thực hiện import theo plan và cập nhật state. Saved plan cần được bảo vệ vì có thể chứa dữ liệu nhạy cảm.

### Import nhiều resource bằng nhiều block

Có thể khai báo nhiều import block trong cùng root module, nhưng nên giới hạn số lượng theo batch nhỏ:

```hcl
import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_b"]
  id = "subnet-0abcdef0123456789"
}
```

Mỗi block cần có address và ID đã được xác minh. Không thêm hàng trăm block chỉ vì inventory có nhiều resource; trước tiên hãy kiểm thử một lô nhỏ, đánh giá plan và quy trình bằng chứng.

### Import lặp bằng `for_each`

Terraform 1.7 trở lên hỗ trợ `for_each` trong import block. Có thể dùng map dữ liệu đã kiểm tra để ánh xạ key và ID:

```hcl
locals {
  existing_subnets = {
    app_a = "subnet-0123456789abcdef0"
    app_b = "subnet-0abcdef0123456789"
  }
}

import {
  for_each = local.existing_subnets
  to       = aws_subnet.private[each.key]
  id       = each.value
}
```

Resource configuration cần có các instance tương ứng với key `app_a` và `app_b`. Giá trị `for_each` và ID cần xác định được khi lập kế hoạch. Dù dùng `for_each`, vẫn nên chia dữ liệu thành batch nhỏ để dễ đối chiếu, review và xử lý lỗi.

### Sinh cấu hình gợi ý

Terraform 1.5 trở lên có thể tạo cấu hình gợi ý cho resource chưa có block bằng tùy chọn `-generate-config-out`. Trường hợp này, khai báo import block cho address đích nhưng chưa tạo `resource` block tương ứng; Terraform sẽ sinh một cấu hình ban đầu vào file được chỉ định:

```bash
terraform plan -generate-config-out=generated-import.tf
```

Ví dụ import block tối thiểu cho trường hợp sinh cấu hình:

```hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
```

Không khai báo `resource "aws_instance" "legacy"` trước khi chạy lệnh sinh cấu hình. File được sinh là điểm khởi đầu để review, không phải cấu hình production đã hoàn chỉnh. Cần kiểm tra thuộc tính bắt buộc, default, naming, tags, lifecycle, provider-specific fields và loại bỏ phần không phù hợp. Không ghi đè cấu hình hiện có một cách tự động.

## 8. Chia import thành các lô nhỏ

Batch import là cách chia inventory thành các nhóm có phạm vi nhỏ, có thể xác minh độc lập và có tiêu chí hoàn thành rõ ràng. Mục tiêu không phải chọn một con số cố định cho mọi hệ thống, mà là giữ mỗi lô đủ nhỏ để khi có lỗi, nhóm biết resource nào đã được nhập và có thể khôi phục hoặc tiếp tục có kiểm soát.

### Tiêu chí chia batch

Có thể nhóm theo:

- Loại resource: network, security, storage, compute, database.
- Môi trường: dev, staging, production.
- Account/project và region.
- Owner hoặc nhóm vận hành.
- Quan hệ phụ thuộc: VPC trước subnet, subnet trước workload.
- Mức độ rủi ro: tài nguyên stateful hoặc production quan trọng được xử lý riêng.
- Độ phức tạp import ID và provider schema.

Ví dụ kế hoạch batch:

| Batch | Phạm vi | Số lượng minh họa | Tiêu chí hoàn thành |
| --- | --- | ---: | --- |
| 01 | Network foundation: VPC | 1 | Remote ID khớp, state mapping đúng, plan không replacement. |
| 02 | Subnets và route tables | 4 | Dependency và CIDR được đối chiếu, không tạo trùng. |
| 03 | Security groups | 3 | Rule ingress/egress khớp inventory và policy. |
| 04 | Storage | 2 | Encryption, versioning và lifecycle được đối chiếu. |
| 05 | Compute | 3 | Instance ID, AMI, subnet và volume khớp. |

Số lượng chỉ là ví dụ. Với database hoặc tài nguyên chứa dữ liệu, có thể chỉ import một resource mỗi batch để review kỹ hơn.

### Không trộn nhiều môi trường trong một batch

Tránh nhập dev, staging và production trong cùng một lần thao tác nếu chúng dùng state hoặc provider identity khác nhau. Mỗi batch cần một state scope cụ thể. Điều này giúp tránh import nhầm remote ID vào state của môi trường khác.

### Dependency order

Resource nền tảng thường nên được import trước resource phụ thuộc. Ví dụ:

1. VPC/network.
2. Subnet, route table và network association.
3. Security group, network ACL và các policy liên quan.
4. Load balancer, compute và database.
5. DNS, monitoring và các integration khác.

Thứ tự cụ thể tùy provider và kiến trúc. Import không nhất thiết luôn yêu cầu dependency đã được import trước nếu provider có thể đọc resource độc lập, nhưng nhập theo dependency giúp đối chiếu và review dễ hơn.

## 9. Quy trình thực hiện một batch

Một batch nên đi qua các bước nhất quán:

1. **Chốt phạm vi:** danh sách remote ID, resource address, môi trường và owner.
2. **Xác minh nguồn:** đối chiếu ID bằng API/console và inventory có thẩm quyền.
3. **Kiểm tra state:** xác nhận address chưa được quản lý và remote object chưa thuộc state khác.
4. **Sao lưu:** lưu state snapshot trước batch trong vùng bảo mật.
5. **Chuẩn bị HCL:** tạo resource block và import block hoặc chuẩn bị lệnh CLI.
6. **Plan hoặc import:** với import block, tạo plan; với CLI, thực hiện import theo từng address đã kiểm tra.
7. **Review kết quả:** xác nhận đúng số lượng resource, đúng address và đúng remote ID.
8. **Reconcile:** chạy plan bình thường để xem HCL có khớp remote object không.
9. **Xử lý diff:** cập nhật HCL hoặc xác định thay đổi có chủ đích; không apply diff chưa được hiểu.
10. **Lưu bằng chứng:** ghi kết quả, plan summary, state version và người thực hiện.
11. **Đóng batch:** xác nhận tiêu chí hoàn thành rồi mới bắt đầu batch tiếp theo.

```mermaid
flowchart TD
    A[Chốt inventory và batch] --> B[Xác minh remote IDs và ownership]
    B --> C[Sao lưu đúng state]
    C --> D[Chuẩn bị HCL và import mapping]
    D --> E[Tạo plan hoặc chạy import CLI]
    E --> F[Đối chiếu address và remote ID]
    F --> G[Chạy plan reconcile]
    G --> H{Diff đã được giải thích?}
    H -- Không --> I[Dừng batch và điều tra]
    I --> D
    H -- Có --> J[Lưu bằng chứng trước/sau]
    J --> K[Đóng batch và chuyển batch kế tiếp]
```

Với import block, plan/apply tạo quy trình review rõ ràng. Với CLI import, state thay đổi ngay khi lệnh thành công; cần bảo vệ quyền thực thi và lưu log/evidence cho từng thao tác.

## 10. Đối chiếu sau import bằng Terraform plan

Sau khi import, chạy plan để kiểm tra cấu hình và trạng thái thực tế:

```bash
terraform plan
```

Kết quả mong muốn thường là không còn thay đổi ngoài dự kiến. Tuy nhiên, một số thuộc tính có thể được provider chuẩn hóa hoặc có giá trị mặc định. Cần đọc từng diff và phân loại.

### Các loại khác biệt thường gặp

| Dấu hiệu trong plan | Ý nghĩa có thể | Hướng xử lý |
| --- | --- | --- |
| No changes | HCL và state/provider đã phù hợp với cấu hình hiện tại. | Lưu plan summary và bằng chứng đối chiếu. |
| Update in-place (`~`) | HCL khác một hoặc nhiều thuộc tính có thể cập nhật tại chỗ. | Xác định desired state; sửa HCL hoặc chấp thuận thay đổi có chủ đích. |
| Replacement (`-/+` hoặc `+/-`) | Có thuộc tính buộc resource phải tạo lại. | Dừng batch nếu replacement không phải mục tiêu; kiểm tra schema và HCL. |
| Destroy (`-`) | Resource có trong state nhưng không còn trong cấu hình hoặc phụ thuộc bị thay đổi. | Xác minh ownership và lý do trước khi apply. |
| Unknown (`known after apply`) | Terraform chưa biết giá trị tại thời điểm plan. | Xác định nguồn unknown và ảnh hưởng đến resource downstream. |
| Data source read during apply | Việc đọc bị trì hoãn do dependency hoặc giá trị chưa biết. | Kiểm tra dependency và khả năng xác minh trước apply. |

### Không dùng apply để làm plan hết diff

Nếu plan sau import đề xuất thay đổi, không nên apply ngay với suy nghĩ Terraform cần “đồng bộ” state. Hãy phân biệt:

- HCL cần được cập nhật để phản ánh resource hiện tại.
- Hạ tầng cần được thay đổi để đạt desired state.
- Provider đang chuẩn hóa giá trị hoặc schema khác phiên bản.
- Resource bị import nhầm address hoặc ID.
- Có drift từ thao tác thủ công trước đó.

Chỉ apply sau khi nhóm hiểu và phê duyệt các thay đổi thực sự cần thiết. Mục tiêu của import thường là tiếp nhận quyền quản lý mà không làm thay đổi remote object ngoài ý muốn.

## 11. Lưu bằng chứng đối chiếu tài nguyên

Bằng chứng là hồ sơ cho thấy remote object nào đã được nhập vào resource address nào, ở state nào, theo quy trình và kết quả gì. Bằng chứng nên đủ để một người khác có thể kiểm tra lại, nhưng không chứa raw state hoặc secret không cần thiết.

### Bằng chứng trước import

Lưu các thông tin:

- Batch ID và phạm vi môi trường.
- Ngày giờ thực hiện và người chịu trách nhiệm.
- Backend/state key và workspace.
- Provider identity, account/project và region.
- Nguồn inventory và thời điểm truy vấn.
- Resource type, remote ID, tên/tag và owner.
- Resource address dự kiến.
- Trạng thái state trước import.
- Bản sao lưu state hoặc version ID của backend.

### Bằng chứng sau import

Lưu:

- Resource address đã xuất hiện trong state.
- Remote ID được ghi nhận sau import.
- Kết quả import hoặc import plan/apply.
- State serial/version hoặc backend version mới nếu có.
- Plan reconcile sau import và tổng kết create/update/replace/destroy.
- Các diff được chấp nhận, diff cần xử lý và lý do.
- Người review, người thực thi và thời điểm hoàn tất.
- Link tới pull request, ticket hoặc change record liên quan.

### Mẫu bảng đối chiếu

| Batch | Resource address | Remote ID | Trước import | Sau import | Plan reconcile | Evidence reference |
| --- | --- | --- | --- | --- | --- | --- |
| `IMP-001` | `aws_vpc.main` | `vpc-0123...` | Chưa có mapping | Mapping đúng ID | No changes | `change/IMP-001/vpc` |
| `IMP-001` | `aws_subnet.private["app_a"]` | `subnet-0123...` | Chưa có mapping | Mapping đúng ID | No changes | `change/IMP-001/subnet-app-a` |
| `IMP-002` | `aws_s3_bucket.logs` | `company-...-prod` | Chưa có mapping | Mapping đúng ID | `~` tags | `change/IMP-002/logs` |

Các giá trị được rút gọn để minh họa. Trong hồ sơ thật, giữ remote ID đầy đủ trong vùng lưu được phân quyền phù hợp.

### Mẫu record dạng YAML

```yaml
batch_id: IMP-2026-001
environment: production
backend_key: platform/production/network/terraform.tfstate
workspace: default
provider_identity: production-network-importer
source_inventory: cmdb-export-2026-11-30
operator: infrastructure-team
reviewer: platform-reviewer
started_at: "2026-11-30T09:00:00Z"
resources:
  - address: aws_vpc.main
    remote_id: vpc-0123456789abcdef0
    import_method: import_block
    result: imported
    reconcile: no_changes
    evidence: change/IMP-2026-001/vpc-main
  - address: aws_subnet.private["app_a"]
    remote_id: subnet-0123456789abcdef0
    import_method: import_block
    result: imported
    reconcile: no_changes
    evidence: change/IMP-2026-001/subnet-app-a
completed_at: "2026-11-30T09:18:00Z"
```

Đây là mẫu record minh họa, không phải file Terraform state. Không đưa password, token, private key hoặc raw state vào evidence manifest. Nếu evidence reference trỏ tới plan/state backup, quyền truy cập phải được giới hạn.

## 12. Bảo vệ bằng chứng và state

Evidence cần có tính toàn vẹn và khả năng truy vết. Có thể lưu trong hệ thống ticket, artifact store hoặc change management đã được phê duyệt.

Nguyên tắc:

- Gắn batch ID duy nhất và liên kết tới commit/change request.
- Ghi lại thời điểm, người thực hiện và người review.
- Lưu plan summary đã làm sạch thay vì JSON plan thô nếu không cần thiết.
- Lưu state backup trong vùng mã hóa và hạn chế quyền đọc.
- Ghi state version/serial hoặc backend object version để đối chiếu.
- Không ghi secret hoặc toàn bộ thuộc tính nhạy cảm vào bảng evidence.
- Giữ log đủ để xác định lệnh và kết quả nhưng tránh in credential.
- Áp dụng retention và audit cho evidence, plan và backup.

Terraform state và saved plan có thể chứa dữ liệu nhạy cảm. Đánh dấu biến `sensitive` chỉ che hiển thị trong một số đầu ra; không loại bỏ dữ liệu khỏi state hoặc plan. Không đính kèm raw state vào pull request hay ticket công khai.

## 13. Xử lý lỗi import

### Resource address đã tồn tại trong state

Nếu Terraform báo address đã được quản lý, kiểm tra `terraform state show ADDRESS` và xác nhận remote ID hiện có. Có thể resource đã được import trước đó hoặc mapping đã tồn tại dưới cùng address. Không chạy import lặp lại.

### Remote ID không tìm thấy

Nguyên nhân có thể là sai ID, sai account/project, sai region, provider alias hoặc thiếu quyền đọc. `NotFound` không phải lúc nào cũng chứng minh resource đã bị xóa. Xác minh identity và phạm vi trước khi kết luận.

### Resource đã được quản lý ở state khác

Terraform không có cơ chế khóa toàn cục cho một remote object trên mọi state. Nếu resource đã thuộc state khác, dừng import và xác minh owner. Chuyển ownership cần migration riêng, không nhập song song vào state mới.

### Import thành công nhưng plan đề xuất replacement

Kiểm tra các thuộc tính buộc thay thế, provider version, default và HCL. Nếu cấu hình sai, sửa HCL trước. Nếu thay đổi là yêu cầu mới, tách nó thành một change có review riêng sau khi import đã được xác minh.

### Một phần batch đã thành công

Nếu batch có nhiều thao tác và một thao tác thất bại, xác định chính xác resource nào đã được ghi vào state. Không giả định cả batch được rollback tự động. Dùng `terraform state list` và state backup để đối chiếu; tiếp tục từ các mapping còn thiếu sau khi xác minh.

### State bị lỗi hoặc cần phục hồi

Dừng pipeline, giữ log và state snapshot. Khôi phục theo backend/versioning hoặc quy trình recovery đã được phê duyệt. Không chỉnh JSON state bằng tay hoặc dùng `terraform state push -force` chỉ để vượt qua cảnh báo lineage/serial.

## 14. Import resource có `count` hoặc `for_each`

Với resource lặp, address là một phần quan trọng của contract. Key/index phải ổn định và ánh xạ đúng đối tượng.

Ví dụ `for_each`:

```hcl
variable "buckets" {
  type = map(string)
}

resource "aws_s3_bucket" "application" {
  for_each = var.buckets
  bucket   = each.value
}
```

Import block:

```hcl
import {
  for_each = var.buckets
  to       = aws_s3_bucket.application[each.key]
  id       = each.value
}
```

Mỗi key cần ánh xạ tới đúng bucket name/ID theo import semantics của provider. Không dùng index tạm thời hoặc key thay đổi theo thứ tự inventory.

Với `count`, address chứa index số. Nếu danh sách thay đổi thứ tự, index có thể trỏ sang đối tượng khác. Khi resource có danh tính tự nhiên, `for_each` với key ổn định thường dễ đối chiếu hơn `count`.

## 15. Import resource trong module

Khi module được tái sử dụng, resource address phải bao gồm module path và instance key nếu có.

Ví dụ:

```hcl
module "network" {
  source = "./modules/network"

  name     = "production"
  vpc_cidr = "10.40.0.0/16"
}
```

Resource trong module có thể được import bằng:

```bash
terraform import module.network.aws_vpc.this vpc-0123456789abcdef0
```

Nếu module được gọi nhiều lần bằng `for_each`, address cần có module instance key, ví dụ:

```text
module.network["production"].aws_vpc.this
```

Địa chỉ chính xác phụ thuộc cách root module khai báo module. Kiểm tra cấu hình và `terraform state list` trước khi nhập.

### Không thay đổi module source giữa các batch

Trong lúc import nhiều resource, tránh đồng thời nâng cấp module hoặc provider version. Nếu schema thay đổi giữa các batch, việc đối chiếu plan có thể khó hơn và evidence không còn cùng một ngữ cảnh. Ghi nhận phiên bản Terraform, provider lock file và module revision trong batch record.

## 16. Phân biệt import với các thao tác state khác

| Thao tác | Mục đích | Tác động tới remote resource |
| --- | --- | --- |
| `terraform import` | Gắn remote object hiện có vào resource address. | Không tạo hoặc xóa resource. |
| Import block + apply | Thực hiện import theo kế hoạch khai báo. | Không tạo hoặc xóa resource chỉ vì import. |
| `terraform state mv` | Đổi địa chỉ mapping trong state. | Không thay đổi remote object. |
| `terraform state rm` | Bỏ mapping khỏi state. | Không xóa remote object. |
| `terraform apply` plan thường | Đưa resource về desired configuration. | Có thể tạo, cập nhật, thay thế hoặc hủy. |
| `terraform destroy` | Hủy resource được quản lý. | Xóa resource theo kế hoạch. |

Import không phải state move. Nếu resource đã được quản lý trong cùng state nhưng cần đổi address, cân nhắc `moved` block hoặc `terraform state mv` theo quy trình migration phù hợp. Không import lại cùng resource vào address mới khi chưa xử lý mapping cũ.

## 17. Ví dụ thực hành: nhập một batch network nhỏ

Giả sử inventory có một VPC và hai subnet private trong production. Mục tiêu là tiếp nhận quyền quản lý mà không thay đổi hạ tầng.

### Bước 1: Resource configuration

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = {
    app_a = "10.40.1.0/24"
    app_b = "10.40.2.0/24"
  }

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value
}
```

Đây là cấu hình tối giản để minh họa address. Cấu hình thật cần bao gồm các thuộc tính đang được quản lý như availability zone, tags, route associations và các thuộc tính khác theo thiết kế.

### Bước 2: Import blocks

```hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_subnet.private["app_b"]
  id = "subnet-0abcdef0123456789"
}
```

### Bước 3: Plan và review

```bash
terraform plan -out=network-import-batch-01.tfplan
terraform show network-import-batch-01.tfplan
```

Review xác nhận ba thao tác import vào đúng address. Nếu plan còn đề xuất update hoặc replacement, dừng để đối chiếu HCL với remote attributes.

### Bước 4: Apply import plan

Sau khi được review:

```bash
terraform apply network-import-batch-01.tfplan
```

### Bước 5: Xác minh mapping

```bash
terraform state list
terraform state show aws_vpc.main
terraform state show 'aws_subnet.private["app_a"]'
terraform state show 'aws_subnet.private["app_b"]'
```

Đối chiếu remote IDs trong state với inventory. Sau đó chạy plan bình thường:

```bash
terraform plan
```

Chỉ đóng batch khi mọi diff đã được giải thích và không có thao tác hủy/thay thế ngoài dự kiến.

## 18. Mẫu biên bản hoàn tất batch

Một batch nên có record ngắn gọn để người khác có thể kiểm tra:

```markdown
Import batch IMP-2026-001

- Environment: production
- Root module: environments/production/network
- Backend/state key: platform/production/network/terraform.tfstate
- Workspace: default
- Terraform version: <version>
- Provider lock revision: <commit or checksum reference>
- Inventory source: <source and timestamp>
- Operator: <identity>
- Reviewer: <identity>
- Change request: <ticket or PR>

## Scope
- VPC: 1
- Private subnet: 2

## Before
- State backup/version: <protected reference>
- Existing addresses: <list or evidence reference>
- Remote IDs verified: 3/3

## Import result
- Imported: 3
- Failed: 0
- Address/ID mismatches: 0

## Reconciliation
- Plan summary: 0 add, 0 change, 0 destroy
- Unresolved differences: none
- Follow-up actions: none

## Evidence
- Import plan: <restricted artifact reference>
- Post-import state version: <version reference>
- Reconcile plan: <restricted artifact reference>
- Inventory comparison: <evidence reference>

## Approval
- Reviewed by: <identity>
- Completed at: <timestamp>
```

Các placeholder cần được thay bằng dữ liệu thực tế. Không ghi raw state, secret hoặc credential vào biên bản. Nếu plan có thay đổi được chấp thuận, phải liệt kê resource, thuộc tính và approval liên quan thay vì ghi “none”.

## 19. Quy trình vận hành import nhiều batch

1. **Định nghĩa phạm vi:** xác định root module, backend, workspace, environment và resource types.
2. **Lập inventory:** thu thập remote IDs, owner, tags, region và dependency.
3. **Kiểm tra ownership:** loại resource đã được state khác quản lý hoặc lập migration riêng.
4. **Chốt resource address:** xác định module path, `for_each` key hoặc `count` index ổn định.
5. **Phân nhóm batch:** chia theo dependency, rủi ro và owner.
6. **Sao lưu state:** ghi state version/backup reference trước mỗi batch.
7. **Chuẩn bị HCL:** mô tả resource và import mapping.
8. **Thực hiện import:** dùng import block nếu cần review plan trước; hoặc CLI theo từng address đã xác minh.
9. **Đối chiếu mapping:** xác nhận remote ID được ghi vào đúng address.
10. **Reconcile:** chạy plan bình thường và giải thích mọi diff.
11. **Lưu evidence:** ghi trước/sau, plan summary, operator, reviewer và artifact reference.
12. **Đóng batch:** xác nhận tiêu chí hoàn thành rồi mới tiếp tục batch tiếp theo.
13. **Tổng hợp:** kiểm tra inventory đã được quản lý đầy đủ, không trùng owner và không còn resource bị bỏ sót.

## 20. Checklist

**Trước import**

- Đúng root module, backend, workspace và provider identity chưa?
- Remote ID có được xác minh trong đúng account/project và region chưa?
- Resource đã có owner state chưa?
- Resource address và module path có chính xác không?
- HCL có khai báo resource block tương ứng không?
- State backup/version reference đã được lưu an toàn chưa?
- Batch có phạm vi nhỏ và tiêu chí hoàn thành rõ ràng không?

**Sau import**

- Đúng số lượng resource đã được nhập chưa?
- Mỗi remote ID có ánh xạ tới đúng address không?
- State version/serial đã được ghi nhận chưa?
- Plan reconcile có diff nào chưa được giải thích không?
- Có replacement hoặc destroy ngoài ý muốn không?
- Provider/module version có được giữ ổn định trong batch không?
- Evidence có operator, reviewer, thời gian và artifact reference không?
- Plan/state/evidence có được bảo vệ và giới hạn quyền đọc không?

**Trước batch tiếp theo**

- Batch hiện tại đã được review và đóng chưa?
- Các lỗi import đã được phân loại và xử lý chưa?
- Có resource nào bị import trùng hoặc thuộc state khác không?
- Dependency và thứ tự batch tiếp theo đã được xác nhận chưa?
- Có cần cập nhật inventory hoặc contract ownership không?

## Kết luận

Import hạ tầng có sẵn là quá trình tiếp nhận quyền quản lý bằng cách ánh xạ remote object vào resource address và state. Để giảm rủi ro, hãy lập inventory có nguồn xác minh, xác định ownership, sao lưu state và chia resource thành các batch nhỏ theo dependency và mức độ ảnh hưởng. Import block giúp review kế hoạch trước khi ghi state; lệnh CLI phù hợp cho thao tác trực tiếp có kiểm soát. Sau mỗi batch, đối chiếu address với remote ID, chạy plan để reconcile HCL và lưu bằng chứng trước/sau. Chỉ chuyển sang batch tiếp theo khi mapping, khác biệt và quyền sở hữu đã rõ ràng.
