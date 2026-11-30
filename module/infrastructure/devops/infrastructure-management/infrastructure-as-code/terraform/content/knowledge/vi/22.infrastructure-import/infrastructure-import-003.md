# Xác định địa chỉ cấu hình và định danh import theo tài liệu provider

Khi nhập một tài nguyên đang tồn tại vào Terraform, cần xác định chính xác hai giá trị độc lập: **địa chỉ resource trong cấu hình Terraform** và **định danh import do provider yêu cầu**. Địa chỉ cho biết Terraform sẽ quản lý đối tượng ở vị trí nào trong cấu hình và state; import identifier giúp provider tìm đúng đối tượng trên nền tảng đích. Nhầm một trong hai có thể khiến import thất bại hoặc đưa nhầm tài nguyên vào state.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, import là bước đưa hạ tầng đã được tạo bên ngoài Terraform vào quy trình quản lý bằng cấu hình, state, plan và apply. Bài thuộc chương **Nhập hạ tầng có sẵn**, hướng dẫn đọc tài liệu provider để tìm import format, xây dựng resource address đúng với module và instance, chọn đúng identifier, rồi kiểm tra kết quả sau khi nhập.

## 1. Phân biệt resource address và import identifier

Một thao tác import cần hai thông tin:

- **Resource address:** vị trí resource trong cấu hình Terraform và state, ví dụ `aws_instance.web` hoặc `module.compute.aws_instance.web`.
- **Import identifier:** giá trị mà provider dùng để xác định đối tượng từ xa, ví dụ instance ID, tên bucket, ARM resource ID hoặc một chuỗi ID ghép theo quy ước của resource.

Ví dụ minh họa:

```text
Terraform resource address: aws_instance.web
Provider import identifier: i-0123456789abcdef0
Remote object: EC2 instance trong AWS
```

Hai giá trị này không thể thay thế cho nhau. `aws_instance.web` không phải ID của EC2 instance; `i-0123456789abcdef0` cũng không phải địa chỉ resource trong cấu hình.

| Khái niệm | Được dùng ở đâu | Ví dụ |
|---|---|---|
| Resource type | Khai báo resource block | `aws_instance` |
| Resource name | Định danh cục bộ trong module | `web` |
| Resource address | Chỉ vị trí resource trong cấu hình/state | `module.compute.aws_instance.web` |
| Import identifier | Provider dùng để tìm remote object | `i-0123456789abcdef0` |
| Remote object ID | Nền tảng đích cấp hoặc dùng để nhận diện đối tượng | Instance ID, ARN, ARM ID |

Trước khi chạy import, cần trả lời hai câu hỏi:

1. Resource sẽ được khai báo ở địa chỉ nào trong cấu hình Terraform?
2. Theo tài liệu của đúng provider và đúng resource type, provider yêu cầu giá trị nào để nhập đối tượng đó?

## 2. Tìm import format trong tài liệu provider

Không có một định dạng import identifier dùng chung cho mọi resource. Mỗi provider và resource type có thể dùng một kiểu khác nhau. Một resource có thể nhập bằng ID đơn giản, trong khi resource khác yêu cầu tên, ARN, đường dẫn đầy đủ hoặc một chuỗi ghép nhiều thành phần.

### 2.1. Mở đúng tài liệu của resource type

Quy trình tra cứu:

1. Xác định resource type trong cấu hình, ví dụ `aws_instance`, `aws_s3_bucket` hoặc `azurerm_resource_group`.
2. Mở tài liệu của đúng provider source, chẳng hạn `hashicorp/aws` hoặc `hashicorp/azurerm`.
3. Tìm trang tài liệu đúng resource type.
4. Tìm phần **Import** hoặc ví dụ import trong trang đó.
5. Đọc định dạng ID, các thành phần bắt buộc và ví dụ import.
6. Đối chiếu định dạng với đối tượng thật trong account, subscription, project và region đang thao tác.

Ví dụ tài liệu chính thức:

- [AWS provider: aws_instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
- [AWS provider: aws_s3_bucket](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket)
- [AzureRM provider documentation](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)

Tài liệu provider là nguồn xác định import format cho resource type và phiên bản provider đang dùng. Không suy đoán identifier chỉ từ tên resource hoặc từ cách import một resource khác.

### 2.2. Xác định đúng resource type và provider source

Tên resource thường có prefix gợi ý provider, nhưng cần đối chiếu với `required_providers` và provider mapping thực tế.

Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }

    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}
```

`aws_instance` thuộc AWS provider; `azurerm_resource_group` thuộc AzureRM provider. Nếu cấu hình dùng provider alias hoặc nhiều account/region, phải xác định provider configuration nào quản lý resource đó.

Một identifier đúng nhưng được import bằng provider configuration trỏ tới sai account hoặc region có thể không tìm thấy đối tượng, hoặc trong một số trường hợp có thể trỏ nhầm tới đối tượng cùng định danh ở môi trường khác.

### 2.3. Đọc ví dụ import như một định dạng

Tài liệu resource thường cung cấp một lệnh ví dụ có dạng:

```shell
terraform import RESOURCE_ADDRESS IMPORT_ID
```

Hãy xác định trong ví dụ:

- `RESOURCE_ADDRESS` là địa chỉ cấu hình mà resource sẽ được quản lý.
- `IMPORT_ID` là định dạng provider yêu cầu.
- Giá trị ID có thể là một chuỗi duy nhất hoặc gồm nhiều thành phần theo thứ tự cụ thể.

Nếu tài liệu nói ID là ARN, hãy dùng ARN đầy đủ. Nếu tài liệu yêu cầu tên resource, không thay bằng Terraform address. Nếu tài liệu yêu cầu ghép ID cha và ID con, phải giữ đúng thứ tự, dấu phân cách và cách viết.

Không dùng ví dụ import của resource khác làm căn cứ cho resource đang xử lý.

## 3. Xác định resource address trong cấu hình

Resource address được tạo từ module path, resource type, resource name và có thể có instance key. Cần xác định địa chỉ trước khi nhập để state nhận đối tượng vào đúng vị trí.

### 3.1. Resource ở root module

Với resource block:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ resource là:

```text
aws_instance.web
```

Tên tệp chứa block không ảnh hưởng tới địa chỉ. Resource ở root module không có prefix `module.<name>`.

### 3.2. Resource nằm trong child module

Giả sử root module gọi child module:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id = var.ami_id
}
```

Bên trong thư mục module có:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Địa chỉ đầy đủ là:

```text
module.compute.aws_instance.web
```

Nếu module nằm sâu nhiều cấp, địa chỉ bao gồm toàn bộ module path, ví dụ:

```text
module.platform.module.compute.aws_instance.web
```

Không import vào địa chỉ root `aws_instance.web` nếu resource được cấu hình bên trong child module. Resource address phải khớp đúng cấu trúc module hiện tại.

### 3.3. Resource dùng count

Nếu resource dùng `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Các địa chỉ instance là:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Mỗi instance có một địa chỉ riêng. Khi import một đối tượng cụ thể, phải chọn đúng index mà cấu hình sẽ dùng cho đối tượng đó.

Ví dụ lệnh CLI nên đặt địa chỉ có dấu ngoặc trong dấu nháy đơn để shell không diễn giải ký tự:

```shell
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
```

Trước khi import nhiều instance, lập bảng ánh xạ giữa index và remote object. Không dựa vào thứ tự trả về từ API nếu thứ tự đó không ổn định.

### 3.4. Resource dùng for_each

Nếu resource dùng `for_each`:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api   = "t3.small"
    batch = "t3.medium"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

Các địa chỉ là:

```text
aws_instance.service["api"]
aws_instance.service["batch"]
```

Khi import, key phải khớp key trong `for_each`:

```shell
terraform import 'aws_instance.service["api"]' i-0123456789abcdef0
```

Key là một phần của resource address và trở thành identity của instance trong state. Chọn key có ý nghĩa, ổn định và dễ đối chiếu với hệ thống bên ngoài.

### 3.5. Module instance dùng count hoặc for_each

Module block cũng có thể tạo nhiều instance. Ví dụ:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"
}
```

Một resource bên trong module có địa chỉ:

```text
module.service["api"].aws_instance.web
```

Địa chỉ import phải bao gồm module instance key và resource address nội bộ. Thiếu key hoặc dùng nhầm key có thể khiến Terraform không tìm thấy resource đích trong cấu hình.

## 4. Xác định import identifier theo loại resource

Provider có thể yêu cầu nhiều dạng identifier. Bảng sau là các dạng thường gặp để định hướng tra cứu; định dạng thực tế luôn phải theo mục **Import** của đúng resource trong tài liệu provider.

| Dạng identifier | Ví dụ minh họa | Điều cần xác nhận |
|---|---|---|
| ID do cloud cấp | `i-0123456789abcdef0` | Đúng loại resource, account và region |
| Tên duy nhất | `company-prod-logs` | Phạm vi duy nhất của tên và quy tắc phân biệt hoa/thường |
| ARN | `arn:aws:...` | Đúng partition, account, region, service và resource path |
| Đường dẫn tài nguyên đầy đủ | `/subscriptions/.../resourceGroups/...` | Đúng subscription, resource group và provider format |
| Chuỗi ghép | `parent-id/child-id` | Đúng thành phần, thứ tự và dấu phân cách theo tài liệu |
| ID số hoặc ID nghiệp vụ | `12345678` | Phạm vi namespace và cách provider tra cứu |

### 4.1. ID do nền tảng cấp

Một số resource dùng ID do API nền tảng cấp. Ví dụ, EC2 instance trong AWS thường được nhận diện bằng instance ID:

```shell
terraform import aws_instance.web i-0123456789abcdef0
```

Đây chỉ là ví dụ về dạng identifier. Khi thao tác thực tế, phải dùng ID lấy từ đúng account và region, đồng thời xác nhận provider configuration đang trỏ tới cùng phạm vi.

### 4.2. Tên resource

Một số resource dùng tên làm import identifier. Ví dụ S3 bucket thường được import bằng tên bucket:

```shell
terraform import aws_s3_bucket.logs company-prod-logs
```

Không tự thêm ARN hoặc prefix vào tên nếu tài liệu resource yêu cầu tên thuần. Tên có thể duy nhất toàn cục hoặc chỉ duy nhất trong một phạm vi; cần kiểm tra quy tắc của dịch vụ.

### 4.3. ARN hoặc resource ID đầy đủ

Một số resource yêu cầu ARN hoặc đường dẫn định danh đầy đủ. Khi sao chép identifier, giữ nguyên toàn bộ thành phần, bao gồm partition, account, region, resource group hoặc đường dẫn con nếu có.

Ví dụ Azure thường biểu diễn tài nguyên bằng ARM resource ID có dạng:

```text
/subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/<namespace>/<type>/<name>
```

Không rút gọn ARM resource ID thành tên resource group nếu tài liệu yêu cầu full resource ID.

### 4.4. Composite import ID

Một số resource không có một ID đơn lẻ đủ để xác định. Provider có thể yêu cầu ghép nhiều giá trị, chẳng hạn ID của đối tượng cha với tên hoặc ID của đối tượng con.

Khi gặp composite ID, ghi lại chính xác:

- Thành phần thứ nhất và thứ hai.
- Thứ tự các thành phần.
- Dấu phân cách như `/`, `:`, `,` hoặc chuỗi khác.
- Quy tắc escape nếu thành phần có chứa dấu phân cách.
- Cách phân biệt ID của parent, child, account hoặc scope.

Không tự tạo composite ID theo suy đoán. Một chuỗi có vẻ hợp lý vẫn có thể bị provider phân tích thành một resource khác hoặc không được chấp nhận.

## 5. Đối chiếu remote object trước khi import

Trước khi đưa resource vào state, xác nhận remote object là đối tượng đúng và chưa bị Terraform quản lý ở một địa chỉ khác trong cùng state.

### 5.1. Xác nhận phạm vi môi trường

Kiểm tra các thông tin:

- Cloud account, subscription, project hoặc tenant.
- Region hoặc location.
- Backend và workspace Terraform đang sử dụng.
- Provider configuration và alias.
- Resource type và remote object ID.
- Owner hoặc hệ thống hiện đang chịu trách nhiệm quản lý resource.

Tên môi trường trong terminal hoặc tên workspace không đủ để chứng minh provider đang trỏ đúng account. Cần xác minh bằng cấu hình xác thực và thông tin account mà provider/API trả về.

### 5.2. Kiểm tra đối tượng đã tồn tại

Sử dụng console, CLI hoặc API của nền tảng để xác nhận:

- Resource có tồn tại và ở trạng thái phù hợp.
- Identifier sao chép là chính xác.
- Các thuộc tính chính như tên, region, network, encryption hoặc tags khớp dự kiến.
- Resource không thuộc môi trường khác có tên tương tự.
- Resource chưa được quản lý trong state hiện tại ở một địa chỉ khác.

Nếu resource đã được Terraform quản lý, import lần nữa có thể tạo ra hai địa chỉ state cùng trỏ tới một remote object. Đây là trạng thái cần tránh vì các thao tác sau có thể xung đột.

### 5.3. Kiểm tra state trước khi import

Có thể kiểm tra workspace và địa chỉ hiện có:

```shell
terraform workspace show
terraform state list
```

Tìm resource type hoặc ID liên quan trong state. Với backend remote, bảo đảm đang kết nối đúng backend và workspace trước khi đọc hoặc thay đổi state.

Nếu cần kiểm tra một object đã được quản lý, dùng:

```shell
terraform state show 'aws_instance.web'
```

Không xóa state entry chỉ để import lại nếu chưa có kế hoạch chuyển quyền sở hữu và backup. Thao tác state có thể làm Terraform mất ánh xạ tới resource đang tồn tại.

## 6. Khai báo resource configuration phù hợp với đối tượng thật

Import chỉ đưa mapping giữa địa chỉ Terraform và remote object vào state. Nó không tự tạo ra cấu hình hoàn chỉnh và không tự bảo đảm các thuộc tính HCL khớp với resource thực tế.

Ví dụ resource block:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"

  tags = {
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}
```

Nếu bucket thực tế có versioning, encryption, lifecycle, ownership controls hoặc policy, các phần cấu hình cần được đánh giá và bổ sung theo yêu cầu quản lý. Không giả định resource chỉ có tên bucket là đủ để phản ánh toàn bộ cấu hình hiện có.

### 6.1. Phân biệt argument, computed attribute và default

Khi đọc tài liệu resource, chú ý:

- **Required arguments:** các thuộc tính cấu hình bắt buộc.
- **Optional arguments:** thuộc tính có thể cấu hình và thường có default hoặc hành vi mặc định.
- **Computed attributes:** giá trị provider đọc từ remote object, thường không cần gán trong HCL.
- **Optional and computed:** thuộc tính vừa có thể cấu hình vừa có thể được provider suy ra.
- **Deprecated arguments:** thuộc tính cũ có thể cần thay thế khi quản lý resource.

Sau import, nếu HCL bỏ qua thuộc tính có giá trị thực tế khác với default mà provider áp dụng, plan có thể đề xuất update. Đọc schema và tài liệu để hiểu thuộc tính nào cần khai báo rõ.

### 6.2. Không đưa secret vào cấu hình chỉ để làm plan sạch

Một số resource có secret hoặc dữ liệu nhạy cảm. Không sao chép credential, password hay private key vào HCL hoặc log chỉ để làm plan không còn diff.

Dùng secret manager, biến nhạy cảm và cơ chế xác thực phù hợp. Đánh dấu `sensitive` giúp hạn chế hiển thị nhưng không tự loại giá trị khỏi state hoặc saved plan. Bảo vệ backend và artifact theo chính sách của tổ chức.

## 7. Import bằng lệnh CLI

Lệnh CLI có dạng:

```shell
terraform import [options] ADDRESS ID
```

Trong đó:

- `ADDRESS` là resource address trong cấu hình.
- `ID` là import identifier theo tài liệu provider.
- Các option điều khiển hành vi CLI như input, lock timeout hoặc biến cấu hình nếu cần.

Ví dụ:

```shell
terraform import aws_instance.web i-0123456789abcdef0
```

### 7.1. Quy trình import CLI

1. Khai báo resource block tại địa chỉ mục tiêu.
2. Kiểm tra provider configuration và xác thực.
3. Xác nhận backend, workspace và account/region.
4. Sao lưu state nếu đây là môi trường quan trọng.
5. Tra import identifier trong tài liệu đúng resource.
6. Chạy `terraform import ADDRESS ID`.
7. Đọc state bằng `terraform state show`.
8. Chạy `terraform plan` và xử lý diff có chủ đích.

Lệnh import CLI cập nhật state; nó không tạo resource trên nền tảng đích và không tự viết đầy đủ cấu hình HCL cho resource. Người vận hành vẫn cần hoàn thiện resource configuration.

### 7.2. Import vào địa chỉ có index hoặc key

Ví dụ resource dùng `for_each`:

```shell
terraform import 'aws_s3_bucket.logs["archive"]' company-prod-archive
```

Địa chỉ phải khớp với block resource và key đang tồn tại trong cấu hình. Dùng dấu nháy để bảo vệ ký tự ngoặc vuông và dấu nháy kép khỏi shell.

Với module instance:

```shell
terraform import 'module.compute.aws_instance.web' i-0123456789abcdef0
```

Với module instance dùng `for_each`:

```shell
terraform import 'module.service["api"].aws_instance.web' i-0123456789abcdef0
```

Trước khi chạy, đối chiếu địa chỉ với module block và resource block thực tế. Không đoán module path từ tên thư mục nếu root module gọi thư mục đó bằng một module label khác.

## 8. Import bằng import block trong cấu hình

Terraform hỗ trợ `import` block để mô tả việc nhập resource trong cấu hình. Cách này giúp việc import được review cùng mã nguồn và có thể thực hiện thông qua plan/apply.

Ví dụ:

```hcl
import {
  to = aws_instance.web
  id = "i-0123456789abcdef0"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Trong đó:

- `to` là resource address mà đối tượng sẽ được nhập vào.
- `id` là identifier theo import format của provider.
- Resource block mô tả cấu hình mong muốn sau khi Terraform tiếp quản.

Import block được hỗ trợ từ Terraform 1.5.0. Phiên bản Terraform CLI phải đáp ứng yêu cầu này và provider resource phải hỗ trợ import theo cách được khai báo.

### 8.1. Quy trình plan/apply với import block

Sau khi thêm import block và resource configuration:

```shell
terraform init
terraform plan
```

Đọc plan để xác nhận Terraform dự kiến nhập đúng remote object vào đúng địa chỉ. Nếu plan còn có update, replacement hoặc delete, phân tích từng thay đổi trước khi apply.

Khi plan phù hợp và được phê duyệt, apply theo quy trình của nhóm:

```shell
terraform apply
```

Sau apply, kiểm tra state và plan lại. Import block có thể được giữ lại để thể hiện lịch sử/ý định import trong cấu hình, hoặc được loại bỏ sau khi import thành công theo quy ước repository. Việc bỏ import block không xóa resource khỏi state.

### 8.2. Import nhiều resource bằng for_each

Từ Terraform 1.7.0, import block hỗ trợ `for_each` để nhập nhiều đối tượng theo một tập khóa ổn định.

Ví dụ:

```hcl
locals {
  existing_buckets = {
    logs    = "company-prod-logs"
    archive = "company-prod-archive"
  }
}

resource "aws_s3_bucket" "managed" {
  for_each = local.existing_buckets
  bucket   = each.value
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.managed[each.key]
  id       = each.value
}
```

Ở đây, mỗi key xác định một resource instance và `id` cung cấp bucket name tương ứng. Hãy bảo đảm tập key và giá trị ID không trùng lặp hoặc đổi thứ tự/ý nghĩa giữa các lần plan.

Không dùng `for_each` để che đi việc chưa xác định được mapping giữa remote objects và Terraform addresses. Bảng ánh xạ cần được review trước.

## 9. Lập bảng ánh xạ trước khi import nhiều tài nguyên

Khi nhập nhiều resource, tạo bảng mapping để người review có thể đối chiếu độc lập.

| Resource address | Resource type | Import identifier | Môi trường/phạm vi | Owner xác nhận |
|---|---|---|---|---|
| `aws_instance.web` | `aws_instance` | `i-0123456789abcdef0` | AWS production / region đã xác nhận | Platform |
| `aws_s3_bucket.logs` | `aws_s3_bucket` | `company-prod-logs` | AWS production | Storage |
| `module.network.aws_vpc.main` | `aws_vpc` | `vpc-0123456789abcdef0` | AWS production | Network |

Các giá trị trên là ví dụ minh họa. Trong bảng thực tế, không để placeholder chưa được xác minh hoặc ID lấy từ môi trường khác.

Bảng mapping cần có tối thiểu:

- Địa chỉ Terraform chính xác.
- Resource type và provider source.
- Import identifier đúng định dạng.
- Account/subscription/project và region.
- Nguồn xác nhận identifier.
- Người chịu trách nhiệm resource.
- Kết quả import và hậu kiểm.

Bảng mapping đặc biệt hữu ích khi nhiều người cùng nhập tài nguyên hoặc khi cần review import trong pull request.

## 10. Xử lý khi provider không hỗ trợ import

Không phải mọi resource type đều hỗ trợ import. Nếu tài liệu provider không có mục import hoặc nói resource không hỗ trợ import, không tự tạo ID rồi thử bằng cách suy đoán.

Có thể xem xét các hướng sau:

- Kiểm tra resource type khác có phải loại resource cần quản lý hay không.
- Dùng data source nếu chỉ cần đọc thông tin mà không quản lý vòng đời.
- Dùng resource thay thế có hỗ trợ import nếu phù hợp với mô hình quản lý.
- Giữ resource ngoài Terraform và ghi rõ ranh giới ownership.
- Đánh giá khả năng chuyển đổi hoặc tái tạo resource theo kế hoạch riêng nếu cần Terraform quản lý.

Data source không tương đương import. Data source chỉ đọc thông tin, không chuyển quyền quản lý vòng đời remote object vào state như resource import.

Không tạo một resource block giả hoặc import vào resource type không tương thích để ép Terraform quản lý đối tượng.

## 11. Hậu kiểm sau import

Import thành công chỉ xác nhận Terraform đã ghi nhận mapping state theo địa chỉ. Nó chưa chứng minh cấu hình hoàn chỉnh hoặc không có drift.

Sau import:

```shell
terraform state list
terraform state show 'aws_instance.web'
terraform plan
```

Kiểm tra các điểm:

- Địa chỉ resource trong state đúng với `to` hoặc CLI address.
- Provider ID/identifier khớp với remote object đã xác minh.
- Không có địa chỉ khác trong state đang quản lý cùng một remote object.
- Các thuộc tính cấu hình quan trọng phản ánh đúng trạng thái thực tế.
- Plan không đề xuất create/destroy ngoài ý muốn.
- Các update cần thiết được hiểu và phê duyệt.
- Output, dependency và module caller tham chiếu đúng resource.

Nếu plan đề xuất thay đổi lớn, đừng apply chỉ để làm plan sạch. Phân loại nguyên nhân: HCL thiếu argument, default khác với remote configuration, provider schema thay đổi, drift đã tồn tại hoặc import nhầm đối tượng.

### 11.1. Import không tự đồng bộ toàn bộ cấu hình

Ví dụ một bucket đã tồn tại có versioning, encryption, lifecycle, ownership controls hoặc policy. Import bucket resource không nhất thiết tự tạo các block cấu hình cho toàn bộ tính năng đó. Tùy resource type, một số tính năng có thể là resource riêng hoặc block cấu hình riêng.

Cần đọc tài liệu provider để xác định resource model chính xác. Có thể cần import thêm resource phụ trợ, ví dụ cấu hình versioning hoặc policy, nếu provider biểu diễn chúng thành resource riêng.

Khi nhiều resource đại diện cho các phần của cùng một dịch vụ, xác định rõ ownership để tránh hai resource quản lý cùng một phần cấu hình.

## 12. Lỗi thường gặp khi xác định address và import ID

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Terraform báo không tìm thấy resource address | Sai module path, resource name hoặc instance key | Đối chiếu cấu hình và module call |
| Provider báo không tìm thấy object | Sai ID, account, region hoặc provider alias | Xác minh remote object và provider scope |
| Import thất bại vì ID format | Dùng tên thay vì ARN hoặc thiếu thành phần composite ID | Đọc mục Import trong tài liệu đúng resource |
| Import vào root nhưng resource nằm trong module | Thiếu module path trong address | Dùng địa chỉ đầy đủ từ module root tới resource |
| Import vào sai instance | Dùng nhầm count index hoặc for_each key | Lập mapping từng remote object với instance key |
| Plan đề xuất create sau import | Import vào sai address hoặc state/backend/workspace khác | Kiểm tra state và đúng môi trường |
| Plan đề xuất update nhiều thuộc tính | Resource configuration chưa phản ánh remote object hoặc default khác | Đọc schema và bổ sung cấu hình có chủ đích |
| Một remote object xuất hiện ở nhiều address | Import cùng đối tượng vào nhiều địa chỉ | Xác định một owner và xử lý state mapping có kiểm soát |
| Resource không thể import | Provider/resource type không hỗ trợ import | Dùng data source hoặc phương án ownership khác |
| Import ID có nhiều thành phần bị sai | Sai thứ tự hoặc dấu phân cách | Sao chép format chính xác từ tài liệu provider |

## 13. Quy trình import có kiểm soát

1. **Xác định remote object:** xác nhận môi trường, account, region, loại resource và owner.
2. **Đọc tài liệu provider:** tìm mục Import của đúng resource type và phiên bản provider.
3. **Chọn resource address:** xác định root/module path, resource name và instance key.
4. **Chọn import identifier:** dùng đúng ID, tên, ARN, full resource ID hoặc composite format.
5. **Khai báo resource configuration:** mô tả các thuộc tính cần Terraform quản lý.
6. **Kiểm tra backend và workspace:** bảo đảm state đích là state đúng.
7. **Sao lưu state và điều phối locking:** tránh các thao tác state đồng thời.
8. **Chọn phương thức import:** CLI cho thao tác trực tiếp hoặc import block cho quy trình plan/apply có review.
9. **Review kết quả:** xác nhận đúng địa chỉ và đúng remote ID.
10. **Hậu kiểm plan:** phân tích drift và update trước khi apply.
11. **Ghi nhận ownership:** lưu mapping, nguồn tài liệu và người phê duyệt.

## Checklist

- [ ] Đã xác định đúng provider source và resource type.
- [ ] Đã đọc mục Import trong tài liệu chính thức của resource.
- [ ] Đã phân biệt resource address với import identifier.
- [ ] Đã xác định đúng root/module path và resource name.
- [ ] Đã kiểm tra count index hoặc for_each key nếu có.
- [ ] Đã xác minh account, subscription, project, region và provider alias.
- [ ] Import identifier đúng format: ID, name, ARN, full path hoặc composite ID.
- [ ] Remote object tồn tại và chưa được quản lý tại address khác trong state.
- [ ] Resource configuration mô tả đúng đối tượng thực tế.
- [ ] Backend, workspace, state backup và locking đã được kiểm tra.
- [ ] Đã chọn CLI import hoặc import block phù hợp.
- [ ] Plan được review trước khi apply.
- [ ] State address và remote ID đã được hậu kiểm.
- [ ] Drift, update và replacement được phân tích riêng.
- [ ] Ownership và mapping được ghi nhận rõ ràng.

## Tài liệu tham khảo

- [Terraform CLI: import](https://developer.hashicorp.com/terraform/cli/commands/import)
- [Terraform Language: import block](https://developer.hashicorp.com/terraform/language/import)
- [Terraform Language: Resource Addressing](https://developer.hashicorp.com/terraform/cli/state/resource-addressing)
- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Modules](https://developer.hashicorp.com/terraform/language/modules)
- [AWS Provider: aws_instance import documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance#import)
- [AWS Provider: aws_s3_bucket import documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket#import)
