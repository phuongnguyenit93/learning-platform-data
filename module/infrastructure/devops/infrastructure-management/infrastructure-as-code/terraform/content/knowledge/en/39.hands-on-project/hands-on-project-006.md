# Nhập tài nguyên có sẵn rồi đưa plan về trạng thái không có thay đổi ngoài ý muốn

## 1. Mục tiêu dự án thực hành

Trong nhiều môi trường, hạ tầng đã được tạo trước khi Terraform được đưa vào sử dụng. Tài nguyên có thể được tạo thủ công trên cloud console, bằng CLI, qua một công cụ IaC khác hoặc bởi một nhóm vận hành trước đó. Nếu viết một resource block mới rồi chạy `terraform apply`, Terraform có thể cố tạo thêm tài nguyên trùng lặp.

Quy trình import đưa tài nguyên đang tồn tại vào Terraform state và liên kết nó với một resource address trong cấu hình. Sau đó, ta điều chỉnh HCL để mô tả đúng trạng thái mong muốn. Kết quả cần đạt là một plan không còn thay đổi ngoài ý muốn: Terraform nhận diện đúng tài nguyên, không đề xuất tạo mới, xóa hoặc thay thế chúng, và mọi cập nhật còn lại đều đã được hiểu, phê duyệt hoặc xử lý.

Trong dự án này, ta tiếp nhận một VPC và một subnet AWS đã tồn tại. Bạn sẽ kiểm kê tài nguyên, chuẩn bị state, viết HCL, import bằng import block, đối chiếu plan và lặp lại cho đến khi cấu hình khớp với hạ tầng thực tế.

Sau khi hoàn thành, bạn có thể:

- Phân biệt import tài nguyên với tạo tài nguyên mới.
- Chọn đúng resource address và import ID.
- Sử dụng import block hoặc lệnh `terraform import`.
- Đối chiếu HCL, Terraform state và cấu hình cloud thực tế.
- Phân tích update, create, destroy và replacement trong plan.
- Xử lý drift và chứng minh plan đã đạt trạng thái no-op.

## 2. Bối cảnh và phạm vi bài lab

Giả sử nhóm nền tảng đã tạo sẵn các tài nguyên sau trong một AWS account và region:

| Tài nguyên | Định danh ví dụ | Trạng thái mong muốn |
| --- | --- | --- |
| VPC | `vpc-0123456789abcdef0` | CIDR `10.40.0.0/16`, bật DNS support và DNS hostnames |
| Subnet ứng dụng | `subnet-0123456789abcdef0` | CIDR `10.40.16.0/20`, thuộc VPC trên, đặt trong AZ đã chọn |

Các ID chỉ là placeholder. Khi thực hành, thay bằng ID thật của tài nguyên trong account lab. Không sử dụng ID ví dụ như thể chúng là tài nguyên đang tồn tại.

Phạm vi lab chỉ gồm hai resource để tập trung vào quy trình import. Route table, security group, network ACL, gateway và các association liên quan không tự động được import cùng VPC hoặc subnet. Nếu muốn Terraform quản lý chúng, cần kiểm kê, khai báo và import từng resource theo đúng loại.

## 3. Các khái niệm phải phân biệt

| Thành phần | Vai trò |
| --- | --- |
| Remote object | Tài nguyên thực tế đang tồn tại trên cloud |
| Resource block | Cấu hình HCL mô tả cách Terraform quản lý một loại tài nguyên |
| Resource address | Địa chỉ logic trong cấu hình/state, ví dụ `aws_vpc.existing` |
| Import ID | Định danh mà provider dùng để tìm remote object, ví dụ VPC ID |
| Terraform state | Ánh xạ resource address với remote object và lưu metadata cần quản lý |
| Plan | So sánh cấu hình, state và dữ liệu refresh để đề xuất hành động |

Import không tạo ra VPC hoặc subnet. Nó ghi nhận tài nguyên đã tồn tại vào state tại một địa chỉ cụ thể. Import cũng không tự viết một cấu hình HCL hoàn chỉnh cho mọi resource; người vận hành vẫn phải mô tả cấu hình mong muốn và xử lý khác biệt.

Một remote object chỉ nên được quản lý bởi một resource address trong một state tại một thời điểm. Import cùng một object vào nhiều địa chỉ/state có thể gây xung đột và khiến nhiều pipeline cùng sửa một tài nguyên.

## 4. Sơ đồ quy trình

```mermaid
flowchart TD
  A[Kiểm kê remote resources] --> B[Chọn account, region và backend]
  B --> C[Backup state và xác nhận locking]
  C --> D[Viết resource blocks và import blocks]
  D --> E[terraform init]
  E --> F[terraform plan]
  F --> G{Plan chỉ import hoặc có thay đổi ngoài ý muốn?}
  G -->|Có thay đổi ngoài ý muốn| H[Đối chiếu HCL, ID, provider và remote attributes]
  H --> D
  G -->|Import đã được review| I[Apply kế hoạch import]
  I --> J[Kiểm tra state và remote object]
  J --> K[Chạy plan bình thường]
  K --> L{No-op và không có action ngoài ý muốn?}
  L -->|Chưa| H
  L -->|Đạt| M[Ghi nhận ownership và bàn giao]
```

Mỗi lần quay lại bước đối chiếu cần xác định rõ thuộc tính nào sai và tại sao. Không dùng `ignore_changes` hoặc xóa resource khỏi cấu hình chỉ để làm plan trông sạch hơn.

## 5. Điều kiện trước khi bắt đầu

Chuẩn bị các điều kiện sau trong môi trường lab:

- Terraform CLI phiên bản hỗ trợ import block (Terraform 1.5 trở lên) nếu dùng cách khai báo import trong HCL.
- AWS provider version được khóa trong `.terraform.lock.hcl`.
- AWS identity có quyền đọc VPC/subnet và quyền cần thiết để Terraform quản lý chúng.
- Đúng AWS account và region chứa tài nguyên cần import.
- Remote backend đã được tổ chức phê duyệt, có quyền truy cập và state locking.
- Một working directory riêng cho bài lab.
- ID chính xác của VPC và subnet cần tiếp nhận.

Nếu dùng Terraform CLI cũ hơn 1.5, có thể dùng lệnh `terraform import` truyền thống. Hãy thống nhất Terraform version giữa máy phát triển và CI runner trước khi thực hiện.

## 6. Xác minh danh tính và môi trường cloud

Trước khi đọc hoặc thay đổi hạ tầng, xác minh danh tính đang được sử dụng. Ví dụ với AWS CLI:

```bash
aws sts get-caller-identity
aws configure list
```

Đối chiếu account ID, role/user và region với change request. Không chỉ dựa vào tên profile hoặc tên workspace vì chúng không bảo đảm đang trỏ tới đúng account.

Nếu cần, chỉ định region rõ ràng cho lệnh kiểm kê:

```bash
aws ec2 describe-vpcs \
  --vpc-ids vpc-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-subnets \
  --subnet-ids subnet-0123456789abcdef0 \
  --region ap-southeast-1
```

Thay region và ID bằng dữ liệu thật. Nếu API trả về `NotFound`, kiểm tra account, region, ID và quyền trước khi kết luận resource không tồn tại.

## 7. Kiểm kê thuộc tính remote trước khi viết HCL

Ghi lại các thuộc tính cần thiết của VPC:

- VPC ID và CIDR IPv4/IPv6.
- DNS support và DNS hostnames.
- Instance tenancy nếu có yêu cầu đặc biệt.
- Tags hiện tại.
- Các thuộc tính liên quan khác mà module cần quản lý.

Đối với subnet:

- Subnet ID và VPC ID cha.
- CIDR IPv4/IPv6.
- Availability Zone hoặc AZ ID.
- `map_public_ip_on_launch`.
- `assign_ipv6_address_on_creation` nếu có IPv6.
- Tags và các thuộc tính provider quản lý khác.

Có thể lưu bảng kiểm kê trong change record, nhưng không đưa credential hoặc dữ liệu nhạy cảm vào tài liệu chia sẻ rộng. Nếu account có nhiều VPC/subnet, lọc theo tag, CIDR, owner và môi trường để tránh import nhầm.

## 8. Kiểm tra Terraform state trước khi import

Xác nhận working directory đang dùng đúng backend và workspace. Các lệnh tham khảo:

```bash
terraform workspace show
terraform state list
terraform providers
```

Kiểm tra resource address dự kiến chưa tồn tại trong state. Nếu `aws_vpc.existing` đã được quản lý, không import một remote VPC khác vào cùng address. Nếu remote VPC đã nằm trong state dưới một address khác, cần xác định có phải migration/rename hợp lệ hay không.

Trước thao tác thay đổi state, tạo bản sao lưu theo quy trình của tổ chức. Với backend hỗ trợ, có thể lấy bản state hiện tại để lưu trong kho bảo vệ:

```bash
terraform state pull > state-before-import.json
```

File state có thể chứa secret và dữ liệu nhạy cảm. Lưu trong vị trí mã hóa, giới hạn quyền đọc và không commit vào Git hoặc đính kèm vào ticket thông thường. Với backend có versioning/snapshot, xác nhận cách khôi phục và ai được phép thực hiện.

Không tiếp tục nếu chưa biết backend/workspace đang thao tác hoặc không thể xác định cách bảo vệ và phục hồi state.

## 9. Tạo working directory và khai báo provider

Ví dụ cấu trúc project:

```text
import-existing-network/
  versions.tf
  provider.tf
  variables.tf
  network.tf
  imports.tf
  outputs.tf
  .terraform.lock.hcl
```

Khai báo Terraform và AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

Constraint chỉ là ví dụ cho lab. Dùng provider version được dự án phê duyệt và commit `.terraform.lock.hcl`. Không đặt access key/secret key trực tiếp trong provider block; sử dụng AWS profile, environment credential, role assumption hoặc workload identity theo chính sách.

## 10. Khai báo input variables

Đặt region và các giá trị theo môi trường thành input:

```hcl
variable "aws_region" {
  description = "Region chứa VPC và subnet cần import"
  type        = string
}

variable "environment" {
  description = "Tên môi trường của mạng hiện có"
  type        = string
}
```

Giá trị có thể được truyền bằng `terraform.tfvars` riêng trong môi trường lab hoặc qua cơ chế input của CI. Không commit file chứa credential. Nếu có nhiều môi trường, dùng cấu hình riêng có review và xác nhận account/region trước khi chạy.

## 11. Viết resource blocks khớp remote VPC và subnet

Khai báo resource address trước khi import. Giá trị trong ví dụ cần được thay bằng thuộc tính đã kiểm kê từ cloud:

```hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "shared-vpc"
    Environment = "lab"
  }
}

resource "aws_subnet" "app" {
  vpc_id                  = aws_vpc.existing.id
  cidr_block              = "10.40.16.0/20"
  availability_zone       = "ap-southeast-1a"
  map_public_ip_on_launch = false

  tags = {
    Name        = "app-private-a"
    Environment = "lab"
  }
}
```

Đây là cấu hình minh họa. Thay CIDR, AZ, tags và các thuộc tính bằng giá trị mong muốn đã được xác nhận. `vpc_id` của subnet tham chiếu output từ resource VPC để tạo dependency rõ ràng; sau import, ID của reference phải trỏ tới đúng VPC đã tiếp nhận.

Không khai báo các thuộc tính chỉ vì chúng xuất hiện trong API response. Một số trường là computed/read-only, một số là optional/computed và một số có thể buộc replacement khi thay đổi. Đọc schema và tài liệu đúng phiên bản provider trước khi đưa thuộc tính vào HCL.

## 12. Khai báo import blocks

Terraform 1.5 trở lên hỗ trợ import block khai báo trong HCL. Tạo file `imports.tf`:

```hcl
import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.app
  id = "subnet-0123456789abcdef0"
}
```

`to` là resource address trong cấu hình; `id` là import ID theo định nghĩa của AWS provider. Với hai resource trong ví dụ, import ID là VPC ID và subnet ID tương ứng.

Import block không tự động phát hiện tài nguyên theo tag. Người viết phải cung cấp ID chính xác và bảo đảm provider đang trỏ tới đúng account/region. Nếu ID thuộc account hoặc region khác, provider có thể không tìm thấy resource hoặc import nhầm môi trường.

Sau khi resource được import thành công, có thể giữ import block như một phần hồ sơ tiếp nhận hoặc xóa chúng trong một thay đổi riêng sau khi quy trình đã được xác nhận. Không xóa import block trước khi import được áp dụng thành công.

## 13. Khởi tạo và kiểm tra kế hoạch import

Chạy init:

```bash
terraform init -input=false
```

Sau đó tạo plan:

```bash
terraform plan -input=false -no-color
```

Đọc plan cẩn thận. Một plan import có thể hiển thị hành động import và đồng thời đề xuất update nếu HCL chưa khớp remote object. Mục tiêu ở bước này là xác nhận đúng hai resource address và hai ID được import, đồng thời không có destroy/replacement hoặc update ngoài dự kiến.

Nếu plan đề xuất tạo mới resource, kiểm tra import block có đúng địa chỉ và ID không, block có nằm trong root module đang chạy không, và Terraform CLI/provider version có hỗ trợ import block không. Nếu plan đề xuất thay đổi thuộc tính, đối chiếu HCL với remote attributes trước khi apply.

## 14. Apply import plan có kiểm soát

Khi plan đã được review và chỉ chứa thao tác import được chấp nhận, lưu và áp dụng đúng saved plan:

```bash
terraform plan -input=false -no-color -out=import.tfplan
terraform apply -input=false import.tfplan
```

Saved plan cần được bảo vệ như dữ liệu nhạy cảm. Chỉ người/pipeline được phê duyệt mới được đọc và apply. Nếu plan có update/destroy/replacement chưa được chấp thuận, không apply; quay lại điều chỉnh HCL hoặc xác minh tài nguyên.

Import block được thực thi trong quá trình apply plan. Apply import ghi liên kết resource vào state; nó không tạo lại VPC hoặc subnet đã tồn tại. Tuy nhiên, nếu plan kèm theo thay đổi cấu hình, Terraform có thể thực hiện các thay đổi đó trong cùng lần apply, vì vậy phải review toàn bộ action.

## 15. Kiểm tra state sau import

Sau khi apply thành công, kiểm tra các địa chỉ resource:

```bash
terraform state list
terraform state show aws_vpc.existing
terraform state show aws_subnet.app
```

Đối chiếu ID trong state với ID đã kiểm kê. Kiểm tra subnet trỏ tới VPC đúng, CIDR/AZ/tags và các thuộc tính quan trọng khớp với remote object.

Nếu resource address không xuất hiện, không tiếp tục chạy apply như thể import đã thành công. Kiểm tra workspace/backend, output apply và import block. Nếu resource đã nằm trong state dưới address khác, xử lý migration address có chủ đích thay vì import duplicate.

## 16. Đưa plan về trạng thái no-op

Sau khi import, chạy plan bình thường:

```bash
terraform plan -input=false -no-color
```

Kết quả mục tiêu là Terraform báo không có thay đổi cần thực hiện. Nếu còn action, phân loại theo nhóm:

- **Update in-place:** HCL khác thuộc tính remote mà provider đọc được.
- **Create:** resource address chưa có binding trong state hoặc cấu hình có resource mới.
- **Destroy:** resource trong state không còn được mô tả hoặc cấu hình yêu cầu xóa.
- **Replace:** một hoặc nhiều thuộc tính buộc resource phải tạo lại theo schema provider.
- **Read/data source:** Terraform cần đọc dữ liệu từ API; đây không nhất thiết là thay đổi hạ tầng.

Không đánh đồng mọi dòng trong plan với thay đổi tài nguyên. Hãy đọc action symbol, phần `will be updated in-place`, `must be replaced` và tổng kết cuối plan.

## 17. Cách xử lý khi plan đề xuất update

Nếu plan muốn update in-place, so sánh giá trị HCL với giá trị remote. Ví dụ:

- Tag trong HCL thiếu hoặc khác tag trên VPC.
- `enable_dns_hostnames` trong HCL không khớp remote.
- `map_public_ip_on_launch` của subnet khác cấu hình.
- CIDR, AZ hoặc các thuộc tính khác không khớp.

Có hai hướng xử lý hợp lệ:

1. Nếu cấu hình hiện tại trên cloud là trạng thái được phê duyệt, sửa HCL để mô tả đúng trạng thái đó.
2. Nếu thay đổi cloud là mục tiêu đã được phê duyệt, giữ HCL như desired state và review update plan như một thay đổi triển khai riêng.

Không tự động chọn hướng thứ nhất chỉ để có no-op. Mục tiêu là đồng bộ có chủ đích giữa desired configuration và remote infrastructure, không phải che đi khác biệt.

## 18. Cách xử lý khi plan đề xuất replacement hoặc destroy

Replacement thường được biểu diễn bằng dấu `-/+` hoặc thông báo resource phải được thay thế. Destroy thường được biểu diễn bằng dấu `-`. Với VPC/subnet đang phục vụ workload, các hành động này có thể gây gián đoạn kết nối hoặc làm mất tài nguyên phụ thuộc.

Khi thấy replacement/destroy:

1. Dừng trước khi apply.
2. Xác nhận resource address và import ID có đúng không.
3. Đối chiếu các thuộc tính `ForceNew`/replacement theo tài liệu provider.
4. Kiểm tra resource có bị quản lý bởi state khác hoặc module khác không.
5. Xác nhận có thay đổi kiến trúc được phê duyệt hay không.
6. Nếu cấu hình chỉ mô tả sai, sửa HCL và plan lại.
7. Nếu replacement/destroy là mục tiêu, tạo kế hoạch migration, backup và approval riêng.

Không dùng `-target`, `ignore_changes` hoặc xóa resource block để làm biến mất action nguy hiểm mà chưa hiểu nguyên nhân.

## 19. Import bằng lệnh terraform import truyền thống

Nếu dùng Terraform CLI trước 1.5 hoặc quy trình yêu cầu import trực tiếp, có thể dùng lệnh:

```bash
terraform import aws_vpc.existing vpc-0123456789abcdef0
terraform import aws_subnet.app subnet-0123456789abcdef0
```

Resource block phải có trong cấu hình để Terraform biết provider và resource address. Lệnh import truyền thống ghi state ngay khi hoàn tất; nó không chạy một plan đầy đủ và không tự sinh cấu hình HCL.

Sau mỗi lệnh, kiểm tra exit code và state. Tiếp theo chạy `terraform plan` để tìm khác biệt giữa cấu hình và remote object. Nếu lệnh import thành công nhưng plan đề xuất update/replacement, xử lý như các bước trên trước khi apply.

Với resource nằm trong module hoặc dùng `for_each`, address cần đầy đủ, ví dụ:

```bash
terraform import 'module.network.aws_vpc.main' vpc-0123456789abcdef0
terraform import 'aws_instance.app["web"]' i-0123456789abcdef0
```

Khi dùng PowerShell, Bash hoặc CI shell, giữ nguyên cách quote phù hợp để address có dấu ngoặc và key string được truyền như một đối số duy nhất.

## 20. Sinh cấu hình ban đầu từ import block

Terraform có thể hỗ trợ sinh cấu hình cho resource được import bằng tùy chọn `-generate-config-out` trong `terraform plan`. Đây là một nhánh thay thế cho bước viết resource block thủ công ở phần trước, hữu ích khi chưa biết đầy đủ schema cần khai báo. Không chạy cách này đồng thời với resource block đã khai báo cho cùng address; trong working copy dành cho việc sinh cấu hình, giữ import block nhưng chưa tạo resource block tương ứng:

```hcl
import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}
```

Sau đó, trong phiên bản Terraform hỗ trợ tính năng này:

```bash
terraform plan -generate-config-out=generated.tf
```

Terraform có thể tạo cấu hình khởi đầu trong file đích. File output không nên tồn tại trước khi chạy lệnh theo yêu cầu của Terraform. Kết quả sinh tự động là bản nháp cần review: có thể chứa nhiều thuộc tính hơn cần thiết, thiếu cách tổ chức module phù hợp hoặc phản ánh giá trị hiện tại thay vì contract mong muốn.

Sau khi file được sinh, đưa resource block vào cấu hình chính, đọc schema provider, loại bỏ thuộc tính không cần thiết một cách có hiểu biết, thêm variable/locals/tags và chạy plan lại. Không apply chỉ vì Terraform đã sinh được file.

## 21. Đối chiếu drift với refresh-only plan

Drift xảy ra khi remote infrastructure thay đổi ngoài cấu hình/state mà Terraform quản lý. Sau import, một refresh-only plan giúp xem Terraform sẽ cập nhật state ra sao theo remote values:

```bash
terraform plan -refresh-only -input=false -no-color
```

Refresh-only plan không thay đổi remote infrastructure. Nếu quyết định chấp nhận remote changes vào state, có thể apply refresh-only plan theo quy trình được phê duyệt. Sau đó chạy plan bình thường để so sánh desired configuration với trạng thái đã refresh.

Phân biệt:

- Refresh-only cập nhật góc nhìn state về remote object.
- Plan bình thường so sánh cấu hình với state đã refresh và đề xuất thay đổi để hội tụ.
- Import liên kết một remote object chưa được quản lý với resource address.

Không dùng refresh-only để hợp thức hóa một thay đổi cloud không được phê duyệt. Xác định owner và change record trước khi chấp nhận drift.

## 22. Chứng minh plan không còn thay đổi ngoài ý muốn

Có thể dùng `-detailed-exitcode` để tự động phân biệt kết quả plan:

```bash
terraform plan -detailed-exitcode -input=false -no-color
```

Exit code có ý nghĩa:

| Exit code | Ý nghĩa |
| --- | --- |
| `0` | Plan thành công và không có thay đổi cần thực hiện |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công nhưng có thay đổi được đề xuất |

Trong CI, xử lý exit code `2` như trạng thái cần review, không mặc định là lỗi kỹ thuật. Với mục tiêu no-op của lab, kết quả cuối cùng mong đợi là exit code `0` và phần tổng kết xác nhận không có thay đổi.

No-op là bằng chứng rằng cấu hình hiện tại và remote state quan sát được đang nhất quán theo provider tại thời điểm chạy. Nó không chứng minh rằng mọi tài nguyên trong account đã được import, không có drift ở resource ngoài state hoặc không có thay đổi xảy ra sau thời điểm plan.

## 23. Vì sao không nên dùng ignore_changes để ép no-op?

`lifecycle.ignore_changes` yêu cầu Terraform bỏ qua một số thay đổi thuộc tính trong quá trình lập plan. Nó có thể hữu ích khi một controller khác là owner có chủ đích của một thuộc tính, nhưng không nên dùng để che mismatch trong quá trình import.

Ví dụ không nên thêm `ignore_changes = all` chỉ vì plan đang đề xuất nhiều update. Làm vậy có thể khiến Terraform không còn phát hiện drift ở các thuộc tính cần quản lý.

Chỉ dùng `ignore_changes` khi:

- Có owner khác chịu trách nhiệm cập nhật thuộc tính đó.
- Ranh giới ownership được tài liệu hóa.
- Có lý do kỹ thuật rõ ràng và consumer hiểu hệ quả.
- Các thuộc tính còn lại vẫn được quản lý và kiểm tra.

Trong bài lab, hãy điều chỉnh HCL hoặc xác minh remote state để hiểu từng action. Không dùng ignore rule như một cách thay thế cho việc đối chiếu.

## 24. Các lỗi import thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy resource | Sai account, region hoặc import ID | Xác minh identity, region và remote inventory |
| Resource address đã tồn tại trong state | Địa chỉ đang quản lý resource khác hoặc đã import trước | Kiểm tra `terraform state show` và xử lý migration có chủ đích |
| Một object bị import vào nhiều address | Nhầm ownership hoặc import lặp | Dừng apply, xác định address chính thức và sửa state theo quy trình |
| Plan muốn tạo resource mới | Import chưa áp dụng hoặc address/ID sai | Kiểm tra import block, state, workspace và provider |
| Plan muốn update nhiều thuộc tính | HCL không khớp remote attributes hoặc provider defaults | Đối chiếu từng thuộc tính và quyết định desired state |
| Plan muốn replace resource | Thay đổi thuộc tính buộc replacement hoặc sai ID/type | Không apply; kiểm tra schema và import mapping |
| Import block không được nhận diện | Terraform CLI quá cũ hoặc file không nằm trong root module | Kiểm tra version và working directory |
| Import ID sai định dạng | Provider dùng composite ID hoặc format riêng | Đọc tài liệu import của đúng resource/provider version |
| Permission denied | Identity thiếu quyền đọc resource hoặc backend | Cấp quyền tối thiểu cần thiết và kiểm tra role |
| State lock timeout | Có tiến trình khác đang giữ lock | Xác minh owner/run đang chạy; không force-unlock mù quáng |

Import ID không có một format chung cho mọi resource. Một số resource dùng một ID đơn, một số dùng chuỗi ghép hoặc định dạng riêng do provider quy định. Luôn đọc tài liệu import của đúng resource type.

## 25. An toàn state và locking trong quá trình import

Import thay đổi Terraform state, vì vậy cần coi nó như một thao tác quản lý state có rủi ro:

- Dùng remote backend được phê duyệt và state locking.
- Chỉ một pipeline/operator thực hiện import trên cùng workspace tại một thời điểm.
- Backup state trước thay đổi và bảo vệ file backup.
- Xác nhận workspace, account, region và resource address trước import.
- Không tắt locking để vượt lock contention.
- Không dùng `terraform state push` để ghi đè state chỉ vì import gặp lỗi.
- Không chỉnh sửa JSON state bằng editor.
- Ghi lại người thực hiện, thời gian, resource ID và change record.

Nếu lock bị giữ, kiểm tra pipeline/run đang hoạt động và người sở hữu lock. Chỉ force-unlock khi xác định lock là stale và quy trình tổ chức cho phép; thao tác sai có thể khiến hai tiến trình cùng ghi state.

## 26. Bàn giao ownership sau khi import

Sau khi đạt no-op, tài liệu hóa ai sở hữu resource và state:

- Root module/repository quản lý resource address nào.
- Backend/workspace nào lưu state.
- Account/region nào chứa remote resource.
- Ai review và apply các thay đổi tương lai.
- Resource nào vẫn nằm ngoài phạm vi Terraform.
- Quy trình import resource bổ sung và xử lý drift.
- Các giới hạn hoặc ngoại lệ được chấp thuận.

Không kết luận toàn bộ VPC đã được Terraform quản lý chỉ vì VPC resource được import. Subnet, route, gateway, association, security group và endpoint có thể vẫn chưa được quản lý. Bàn giao phải nêu rõ phạm vi resource address đã tiếp nhận.

## 27. Bài tập mở rộng

Sau khi hoàn thành VPC và subnet, chọn thêm một resource đang tồn tại trong cùng môi trường, ví dụ route table hoặc security group:

1. Xác định resource type và import ID theo tài liệu provider.
2. Kiểm tra resource chưa được quản lý bởi state khác.
3. Ghi lại thuộc tính remote và owner.
4. Thêm resource block với address rõ nghĩa.
5. Thêm import block hoặc dùng CLI import theo phiên bản.
6. Review import plan trước khi apply.
7. Kiểm tra state address và ID sau import.
8. Đưa plan về no-op mà không che drift.
9. Cập nhật danh sách ownership và bằng chứng.

Không mở rộng bài lab sang resource production nếu chưa có change approval, backup và kế hoạch rollback.

## 28. Checklist nghiệm thu dự án

- [ ] Đã xác minh đúng AWS account, role và region.
- [ ] Đã kiểm kê VPC/subnet và ghi lại remote attributes.
- [ ] Đã xác nhận resource chưa được quản lý bởi state khác.
- [ ] Đã kiểm tra backend, workspace, state locking và backup.
- [ ] Đã khai báo resource address và HCL phù hợp.
- [ ] Import ID đúng format theo tài liệu provider.
- [ ] Import plan chỉ chứa các hành động đã review.
- [ ] Đã apply import plan được phê duyệt.
- [ ] `terraform state list/show` xác nhận đúng resource address và remote ID.
- [ ] Đã xử lý update/replacement/destroy ngoài dự kiến trước apply.
- [ ] Refresh-only plan đã được review khi cần điều tra drift.
- [ ] Plan bình thường cuối cùng đạt no-op hoặc chỉ còn action đã được giải thích và phê duyệt riêng.
- [ ] `-detailed-exitcode` trả về `0` cho tiêu chí no-op.
- [ ] Không dùng `ignore_changes`, `-target` hoặc tắt locking để che vấn đề.
- [ ] Đã ghi rõ ownership, backend/workspace và phạm vi resource đã tiếp nhận.
- [ ] State backup và saved plan được xử lý theo chính sách dữ liệu nhạy cảm.

## 29. Kết luận

Đưa tài nguyên có sẵn vào Terraform đòi hỏi ba việc phải khớp nhau: remote object đúng, resource address đúng và HCL mô tả đúng trạng thái mong muốn. Import block hoặc `terraform import` chỉ tạo liên kết trong state; chúng không tự bảo đảm cấu hình đã hoàn chỉnh hoặc plan sẽ no-op. Vì vậy, cần kiểm kê account/region, xác nhận ownership, backup state, dùng locking và kiểm tra import ID trước khi thực hiện.

Sau import, đọc state, đối chiếu từng thuộc tính và xử lý mọi update, create, destroy hoặc replacement theo quyết định có chủ đích. Dùng refresh-only plan để điều tra drift và plan bình thường để xác nhận desired configuration. Kết quả `terraform plan -detailed-exitcode` bằng `0` là bằng chứng tại thời điểm đo rằng Terraform không đề xuất thay đổi. Khi kết hợp với state inspection, review và hồ sơ ownership, nhóm có thể tiếp nhận hạ tầng hiện hữu an toàn và tiếp tục quản lý nó bằng Terraform mà không tạo thay đổi ngoài ý muốn.
