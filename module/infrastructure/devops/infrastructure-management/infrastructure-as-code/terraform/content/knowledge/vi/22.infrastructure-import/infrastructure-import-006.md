# Sử dụng chức năng sinh cấu hình khi phù hợp và rà soát kết quả

## Mục tiêu

Khi tiếp nhận hạ tầng đã tồn tại, nhóm thường biết tài nguyên thật đang chạy nhưng chưa có đầy đủ HCL để Terraform quản lý. Viết lại toàn bộ cấu hình bằng tay có thể tốn thời gian và dễ bỏ sót thuộc tính quan trọng. Terraform hỗ trợ sinh cấu hình ban đầu cho một số resource được import, giúp người vận hành có điểm khởi đầu từ dữ liệu provider đọc được. Phần cấu hình sinh ra vẫn cần được kiểm tra, chuẩn hóa và đối chiếu với kiến trúc mong muốn trước khi apply.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Nhập hạ tầng có sẵn`, bài này tập trung vào chức năng sinh cấu hình trong quy trình import và cách rà soát kết quả để cấu hình cuối cùng phản ánh đúng ownership, bảo mật và quy ước vận hành.

Sau khi hoàn thành, bạn có thể:

- Giải thích chức năng sinh cấu hình hỗ trợ quá trình tiếp nhận resource có sẵn như thế nào.
- Phân biệt import block, `terraform import` và `terraform plan -generate-config-out`.
- Xác định điều kiện cần có trước khi yêu cầu Terraform sinh HCL.
- Tạo cấu hình ban đầu cho resource được import bằng Terraform 1.5 trở lên.
- Đọc và chỉnh sửa HCL do Terraform sinh ra theo chuẩn module của nhóm.
- Phát hiện giá trị hard-code, thuộc tính dư thừa, dữ liệu nhạy cảm và tham chiếu chưa đúng.
- Kiểm tra plan sau khi rà soát để tránh tạo mới, thay thế hoặc xóa tài nguyên ngoài ý muốn.
- Lập kế hoạch import an toàn vào đúng backend, workspace và state owner.

## Chức năng sinh cấu hình giải quyết vấn đề gì?

Import đưa một tài nguyên thật vào Terraform state để Terraform bắt đầu theo dõi nó. Tuy nhiên, state và HCL là hai thành phần khác nhau:

- State lưu ánh xạ resource address với tài nguyên thật cùng các thuộc tính provider ghi nhận.
- HCL mô tả trạng thái mong muốn và các thuộc tính Terraform cần quản lý trong những lần plan tiếp theo.

Nếu chỉ import một resource mà chưa có resource block tương ứng, state có thể biết ID của tài nguyên nhưng cấu hình chưa mô tả nó. Với các phiên bản Terraform hỗ trợ sinh cấu hình, có thể dùng import block kết hợp `terraform plan -generate-config-out=...` để Terraform đọc thông tin resource từ provider và tạo HCL ban đầu.

HCL được sinh là bản nháp dựa trên dữ liệu provider trả về và schema resource. Nó giúp giảm công việc nhập tay, nhưng không biết đầy đủ ý định kiến trúc, quy ước đặt tên, ranh giới module hay chính sách của tổ chức. Người vận hành phải review và chỉnh sửa trước khi dùng làm cấu hình chuẩn.

## Phân biệt ba cơ chế import

| Cơ chế | Vai trò | Có sinh HCL không? | Khi nào dùng? |
|---|---|---|---|
| `import` block | Khai báo resource address và ID cần import trong cấu hình | Không tự sinh HCL nếu resource block đã có; có thể kết hợp với `-generate-config-out` khi chưa có block | Quy trình import khai báo được trong HCL, có thể review qua plan/apply |
| `terraform import` CLI | Ghi ánh xạ resource có sẵn vào state | Không | Khi đã viết resource block và cần import trực tiếp vào state |
| `terraform plan -generate-config-out=FILE` | Sinh resource configuration cho import target chưa có HCL | Có | Khi cần Terraform tạo bản HCL ban đầu từ dữ liệu provider |

`terraform import` CLI không tự tạo resource block. Ngược lại, `-generate-config-out` là tùy chọn của `terraform plan`, cần có import block xác định target và ID để Terraform biết resource nào cần đọc và sinh cấu hình.

## Điều kiện và giới hạn phiên bản

Chức năng sinh cấu hình bằng `-generate-config-out` có từ Terraform 1.5.0. Cấu hình cần dùng provider và resource type có hỗ trợ import. Provider phải biết cách đọc resource theo import ID và trả về các thuộc tính cần thiết để tạo cấu hình.

Trước khi bắt đầu, kiểm tra:

1. Phiên bản Terraform CLI đáp ứng yêu cầu, tối thiểu 1.5.0 cho quy trình này.
2. Provider source và version constraint đúng với tài nguyên cần import.
3. Tài liệu provider xác nhận resource type hỗ trợ import và định dạng ID hợp lệ.
4. Credential có quyền đọc resource và account/region đúng.
5. Resource chưa được một state khác quản lý hoặc đã có kế hoạch chuyển ownership.
6. Backend/workspace hiện tại là nơi state owner dự kiến quản lý resource.
7. State đã được backup và nhóm có thể khóa thay đổi trong thời gian import.

Không phải mọi provider resource đều hỗ trợ import theo cùng cách. Có resource dùng một ID đơn, có resource dùng composite ID gồm nhiều thành phần. Không tự đoán định dạng ID từ tên resource; hãy tra tài liệu import của đúng provider version đang khóa.

## Chuẩn bị root module và backend

Ví dụ một root module dùng AWS provider:

```hcl
terraform {
  required_version = ">= 1.5.0"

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

Trước khi import, xác minh provider đang truy cập đúng account và region. Với nhiều provider alias, import block có thể chỉ rõ provider configuration tương ứng:

```hcl
import {
  to       = aws_instance.legacy_api
  id       = "i-0123456789abcdef0"
  provider = aws.production
}
```

Ví dụ trên giả định root module đã khai báo provider alias `aws.production`. Nếu bỏ `provider`, import block dùng provider configuration mặc định phù hợp. Đừng chỉ dựa vào tên alias để kết luận account đúng; xác minh identity và region bằng cơ chế của provider.

Backend phải là nơi owner dự kiến quản lý tài nguyên. Nếu đang dùng remote backend, kiểm tra key, workspace, quyền truy cập và locking. Tránh import vào local state tạm rồi quên chuyển state sang backend chính thức.

## Quy trình sinh cấu hình bằng import block

Giả sử một EC2 instance đã tồn tại với ID `i-0123456789abcdef0`, nhưng root module chưa có resource block mô tả nó.

### Bước 1: Khai báo import block

Trong file HCL, thêm:

```hcl
import {
  to = aws_instance.legacy_api
  id = "i-0123456789abcdef0"
}
```

`to` là địa chỉ resource mà Terraform sẽ quản lý sau import. Địa chỉ phải hợp lệ theo cấu trúc root module, có thể gồm module path hoặc instance key/index khi import vào một instance cụ thể. `id` là import ID theo định nghĩa của provider.

Ví dụ import vào module:

```hcl
import {
  to = module.application.aws_instance.api
  id = "i-0123456789abcdef0"
}
```

Module đích phải tồn tại trong cấu hình và resource address phải khớp với resource type/name bên trong module. Nếu module dùng `count` hoặc `for_each`, địa chỉ đích cần chỉ rõ instance tương ứng.

### Bước 2: Sinh cấu hình

Chạy từ root module:

```shell
terraform init
terraform plan -generate-config-out=generated.tf
```

Terraform đọc import block, truy vấn provider và ghi HCL cho import target chưa có resource configuration vào file `generated.tf`. Đường dẫn đầu ra cần trỏ tới file chưa tồn tại; nếu file đã tồn tại, hãy chọn một tên file mới để tránh ghi đè nội dung đang có.

Lệnh plan cũng hiển thị kế hoạch import và các thay đổi Terraform dự kiến. Việc sinh file cấu hình không tự apply import và không tạo lại tài nguyên cloud. Hãy đọc file vừa sinh trước khi quyết định bước tiếp theo.

### Bước 3: Đọc và chuẩn hóa HCL

Mở `generated.tf` và đối chiếu với resource thật. Kiểm tra resource type, provider, tên resource, thuộc tính bắt buộc, các thuộc tính tùy chọn và các giá trị provider đọc được. Chuyển những giá trị phù hợp thành input variables hoặc locals nếu cần tái sử dụng.

Không mặc định mọi thuộc tính trong file sinh ra đều cần giữ nguyên. Một số giá trị là default, computed, phụ thuộc môi trường hoặc không phù hợp với chuẩn cấu hình của nhóm. Ngược lại, không xóa thuộc tính quan trọng chỉ để file ngắn hơn; thay đổi có thể khiến plan đề xuất cập nhật hoặc thay thế resource.

### Bước 4: Chạy lại plan sau khi chỉnh sửa

Sau khi chuẩn hóa cấu hình, chạy lại:

```shell
terraform fmt -recursive
terraform validate
terraform plan
```

Đọc kỹ kế hoạch cuối cùng. Mục tiêu của import là đưa resource hiện có vào state và làm cho cấu hình mô tả đúng trạng thái mong muốn. Nếu plan đề xuất tạo resource khác, thay đổi thuộc tính không mong muốn, replace hoặc destroy, dừng lại để tìm nguyên nhân trước khi apply.

### Bước 5: Apply để hoàn tất import

Khi plan đã được review và phê duyệt, chạy:

```shell
terraform apply
```

Terraform thực hiện import theo import block và cập nhật state. Resource thật không bị tạo lại chỉ vì được import; tuy nhiên, nếu plan chứa các hành động cập nhật hoặc thay thế khác, chúng vẫn có thể được thực hiện khi apply. Vì vậy cần bảo đảm plan cuối cùng chỉ chứa các hành động đã được chấp thuận.

Sau khi apply, kiểm tra state và tạo plan mới để xác nhận cấu hình cùng state đã hội tụ. Import block có thể được giữ lại như một phần lịch sử khai báo hoặc được gỡ sau khi import hoàn tất, tùy quy ước repository; resource block phải tiếp tục tồn tại để Terraform quản lý tài nguyên.

## Ví dụ cấu hình được sinh và cách rà soát

Giả sử provider đọc được một EC2 instance hiện có. HCL sinh ra có thể chứa các thuộc tính tương tự:

```hcl
resource "aws_instance" "legacy_api" {
  ami                         = "ami-0123456789abcdef0"
  instance_type               = "t3.small"
  subnet_id                   = "subnet-0123456789abcdef0"
  vpc_security_group_ids      = ["sg-0123456789abcdef0"]
  associate_public_ip_address = false

  tags = {
    Environment = "prod"
    Name        = "legacy-api"
    Owner       = "platform"
  }
}
```

Đây là ví dụ minh họa; cấu hình thật được provider sinh ra và có thể có nhiều thuộc tính khác tùy resource/provider version. Khi review, có thể chuẩn hóa thành:

```hcl
variable "api_ami_id" {
  description = "AMI đã được phê duyệt cho API."
  type        = string
}

variable "private_subnet_id" {
  description = "Subnet riêng dành cho API."
  type        = string
}

resource "aws_instance" "legacy_api" {
  ami                         = var.api_ami_id
  instance_type               = "t3.small"
  subnet_id                   = var.private_subnet_id
  associate_public_ip_address = false

  vpc_security_group_ids = [aws_security_group.api.id]

  tags = {
    Environment = var.environment
    Name        = "legacy-api"
    Owner       = "platform"
  }
}
```

Trong cấu hình đã chuẩn hóa, ID subnet được thay bằng input variable và security group ID được thay bằng tham chiếu resource do cùng root module quản lý. Chỉ thực hiện thay thế khi các giá trị tham chiếu thực sự đại diện cho cùng tài nguyên đang tồn tại. Nếu `aws_security_group.api` chưa được import hoặc tạo đúng, plan có thể đề xuất tạo mới và làm thay đổi kết nối của instance.

## Checklist rà soát cấu hình được sinh

### 1. Địa chỉ và danh tính resource

- Resource type có đúng với loại tài nguyên thật không?
- Resource name có tuân theo quy ước đặt tên không?
- Module path, `count` index hoặc `for_each` key có đúng không?
- Import ID có trỏ tới đúng resource trong account/region dự kiến không?
- Resource có đang được quản lý bởi một state khác không?

### 2. Provider và môi trường

- Provider source và version có đúng không?
- Provider configuration/alias có trỏ tới đúng account, project hoặc subscription không?
- Region/location có đúng không?
- Backend, state key và workspace có phải state owner chính thức không?
- Identity có đủ quyền đọc resource và ghi state không?

### 3. Thuộc tính được sinh

- Thuộc tính bắt buộc đã có giá trị chưa?
- Giá trị nào chỉ là default do provider/API trả về?
- Có thuộc tính computed-only hoặc không nên khai báo trực tiếp không?
- Có ID, ARN, subnet, security group hoặc reference nào nên đổi thành tham chiếu resource/data source không?
- Có thuộc tính nào phụ thuộc môi trường nên chuyển thành variable/local không?
- Có cấu hình nào mâu thuẫn với chuẩn bảo mật hoặc kiến trúc hiện hành không?

### 4. Bảo mật và dữ liệu nhạy cảm

- HCL sinh ra có chứa password, token, private key hoặc connection string không?
- Có output hoặc variable nhạy cảm nào bị hiển thị trong plan/log không?
- Có cần dùng secret manager hoặc workload identity thay cho giá trị hard-code không?
- State và saved plan được lưu ở backend có mã hóa và phân quyền phù hợp không?
- File sinh ra có vô tình chứa dữ liệu không nên commit không?

### 5. Lifecycle và tác động plan

- Có thuộc tính nào buộc resource bị replace không?
- Có thay đổi network, IAM, encryption, backup hoặc public exposure không?
- Có `ignore_changes` hoặc `prevent_destroy` nào được thêm không, và lý do có rõ không?
- Plan có đề xuất destroy hoặc create resource khác ngoài import target không?
- Các dependency đã được biểu diễn bằng reference đúng chưa?

## Khi nào nên dùng chức năng sinh cấu hình?

Chức năng này hữu ích khi:

- Có nhiều resource cùng loại cần tiếp nhận và việc viết HCL ban đầu bằng tay tốn thời gian.
- Provider trả về đủ thuộc tính để tạo một bản cấu hình khởi đầu có thể review.
- Nhóm chưa có HCL nhưng đã xác định chính xác resource address và import ID.
- Cần kiểm kê resource hiện có và chuẩn hóa dần theo module.
- Cần giảm sai sót khi gõ các thuộc tính hoặc ID từ giao diện cloud.

Không nên phụ thuộc hoàn toàn vào cấu hình sinh ra khi:

- Resource/provider có hỗ trợ import hạn chế hoặc không đọc được các thuộc tính quan trọng.
- Resource có nhiều phụ thuộc phức tạp và cần thiết kế module trước khi import.
- HCL sinh ra chứa nhiều giá trị môi trường hoặc dữ liệu nhạy cảm không phù hợp.
- Nhóm chưa xác định ownership hoặc resource đang được công cụ/state khác quản lý.
- Cần một cấu hình tối giản theo chuẩn nội bộ mà provider output không phản ánh được.

Trong những trường hợp đó, có thể dùng dữ liệu sinh ra như tài liệu tham khảo, hoặc viết resource block theo thiết kế đã review rồi import bằng import block/CLI.

## So sánh import block với terraform import CLI

### Import block

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-existing-logs"
}
```

Sau đó tạo plan và apply theo quy trình thông thường. Import block có thể được review trong pull request, hỗ trợ nhiều import trong cùng một cấu hình và có thể kết hợp với chức năng sinh HCL khi resource block chưa tồn tại.

### CLI import

```shell
terraform import aws_s3_bucket.logs company-existing-logs
```

Lệnh CLI ghi resource vào state theo address đã chỉ định. Resource block cần tồn tại trong cấu hình trước đó. Lệnh này không sinh HCL và không chạy một plan review đầy đủ trước khi ghi state. Sau khi import, cần chạy plan để xác định cấu hình có khớp trạng thái thật hay không.

Hai cách đều không tạo tài nguyên thật. Cả hai đều cần đúng provider, account, region, backend và import ID. Dùng import block thường thuận tiện hơn cho quy trình thay đổi có review và tự động hóa; CLI import có thể phù hợp với thao tác vận hành đặc biệt hoặc quy trình migration đã được kiểm soát.

## Những sai lầm cần tránh

### Apply ngay cấu hình vừa sinh

HCL được sinh từ trạng thái provider đọc được, nhưng có thể chứa giá trị mặc định hoặc cấu hình không phù hợp với chuẩn hiện tại. Apply ngay mà không review có thể khiến Terraform cập nhật resource thật theo các giá trị vừa sinh.

### Nhầm import với tạo resource

Import chỉ ghi nhận resource đã tồn tại vào state. Nếu plan có thêm hành động create/update/replace/destroy ngoài ý muốn, cần xem lại cấu hình và dependency. Không dùng import để thay thế quy trình provisioning.

### Import cùng resource vào nhiều state

Một resource nên có một state owner. Import cùng ID vào hai state có thể khiến hai root module cùng quản lý một tài nguyên và tạo ra kế hoạch xung đột. Kiểm tra ownership trước khi import.

### Tin rằng cấu hình sinh ra đã tối ưu

Provider không biết quy ước module, naming, variable, tagging, security policy hoặc cách chia state của tổ chức. HCL sinh ra chỉ là điểm khởi đầu; người review cần chuẩn hóa theo kiến trúc và trách nhiệm vận hành.

### Xóa thuộc tính mà không kiểm tra plan

Một thuộc tính tưởng như dư thừa có thể khiến provider dùng default khác hoặc thay đổi vòng đời resource. Sau mỗi lần chỉnh sửa HCL, chạy plan và xem kỹ diff trước khi apply.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `-generate-config-out` không tạo file | Không có import block phù hợp hoặc resource đã có configuration | Kiểm tra `import.to`, resource address và trạng thái HCL hiện có |
| Terraform báo file đầu ra đã tồn tại | Đường dẫn `-generate-config-out` trỏ tới file có sẵn | Chọn tên file mới; không ghi đè bản cấu hình đang review |
| Import ID không hợp lệ | Sai định dạng ID hoặc sai resource type | Tra tài liệu import của đúng provider version |
| Provider không đọc được resource | Sai account/region, thiếu quyền hoặc API không hỗ trợ đọc | Xác minh identity, region, IAM và khả năng import của provider |
| Cấu hình sinh ra có nhiều giá trị hard-code | Provider trả về giá trị cụ thể của resource | Chuyển giá trị môi trường thành variable/local và review reference |
| Plan đề xuất replace sau khi sinh HCL | Cấu hình sinh ra không khớp thuộc tính immutable hoặc giá trị đã chuẩn hóa sai | Dừng apply, đối chiếu provider schema và trạng thái thật |
| Plan đề xuất tạo resource mới | Sai resource address, import block không khớp hoặc state chưa nhận resource | Kiểm tra `to`, import ID, backend/workspace và ownership |
| Resource đã được state khác quản lý | Import trùng ownership | Dừng lại; lập kế hoạch chuyển state/bàn giao trước khi import |
| Secret xuất hiện trong file hoặc log | Provider trả về dữ liệu nhạy cảm hoặc output raw | Hạn chế lưu/hiển thị, dùng secret manager và bảo vệ artifact/state |

## Quy trình import và review trong CI/CD

Một quy trình tự động có kiểm soát có thể gồm:

1. Pull request khai báo import block và lý do tiếp nhận resource.
2. Pipeline khởi tạo đúng backend/workspace và provider identity.
3. Job tạo plan với `-generate-config-out` nếu resource chưa có HCL.
4. Cấu hình sinh ra được lưu thành artifact hoặc đưa vào pull request để review theo quy trình của nhóm.
5. Reviewer chuẩn hóa HCL, xác minh resource address, ID, account, region và các thuộc tính bảo mật.
6. Pipeline chạy lại `fmt`, `validate` và plan sau chỉnh sửa.
7. Approval gate kiểm tra không có thay đổi ngoài phạm vi import.
8. Apply đúng plan đã review để hoàn tất import và ghi state.
9. Tạo plan xác minh sau apply; ghi nhận state owner và loại bỏ file sinh tạm nếu không còn cần.

Không nên để pipeline tự động apply ngay lần đầu sinh cấu hình. Plan artifact, state và file sinh ra có thể chứa thông tin nhạy cảm; giới hạn quyền đọc và thời gian lưu. Nếu cần commit file generated, review nội dung trước và không đưa artifact thô chứa secret vào repository.

## Bài tự kiểm tra

1. `terraform import` CLI có tự sinh resource block không?
2. `terraform plan -generate-config-out=...` cần import block để xác định thông tin nào?
3. Vì sao file đầu ra của `-generate-config-out` nên là file chưa tồn tại?
4. Những thuộc tính nào trong HCL sinh ra cần được review trước khi apply?
5. Vì sao cần xác minh backend, workspace, provider identity và import ID trước khi import?
6. Điều gì có thể xảy ra nếu apply cấu hình sinh ra mà không kiểm tra plan?
7. Vì sao không nên import cùng một resource vào hai state?
8. Sau khi chỉnh sửa cấu hình sinh ra, cần chạy lại những bước kiểm tra nào?

Bạn hoàn thành bài khi có thể chọn đúng quy trình import, sinh cấu hình khi phù hợp, rà soát và chuẩn hóa HCL, rồi chứng minh bằng plan rằng Terraform sẽ nhận ownership của resource hiện có mà không tạo thay đổi ngoài dự kiến.

Trong module Terraform, chức năng sinh cấu hình giúp tăng tốc bước đầu của quá trình tiếp nhận hạ tầng, nhưng chất lượng cấu hình cuối cùng vẫn phụ thuộc vào review. Hãy xác minh đúng resource và state owner, sinh HCL như bản nháp, chuẩn hóa theo hợp đồng module và chính sách của tổ chức, rồi chỉ apply khi plan phản ánh chính xác hành động đã được phê duyệt.
