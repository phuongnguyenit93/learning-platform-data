# Vai trò minh họa của Terraform, OpenTofu, Pulumi và CloudFormation

Infrastructure as Code (IaC) có thể được triển khai bằng nhiều công cụ. Các công cụ cùng hướng đến mục tiêu mô tả, tạo và quản lý hạ tầng bằng mã, nhưng khác nhau về ngôn ngữ cấu hình, phạm vi nền tảng, cách lưu trạng thái, hệ sinh thái tích hợp và quy trình triển khai.

Bốn công cụ thường được nhắc đến là Terraform, OpenTofu, Pulumi và AWS CloudFormation. Terraform và OpenTofu sử dụng mô hình cấu hình khai báo với HCL; Pulumi cho phép mô tả hạ tầng bằng các ngôn ngữ lập trình phổ biến; CloudFormation cung cấp mô hình khai báo tích hợp trực tiếp với các dịch vụ AWS. Hiểu vai trò và đặc điểm của từng công cụ giúp nhóm chọn cách quản lý phù hợp với môi trường, kỹ năng và yêu cầu vận hành.

## 1. Một yêu cầu, nhiều công cụ có thể triển khai

Giả sử nhóm phát triển dịch vụ đơn hàng cần một bucket Amazon S3 để lưu bản sao lưu. Bucket cần được tạo tại vùng Singapore, chặn truy cập công khai, bật versioning, mã hóa mặc định và gắn metadata nhận diện.

Yêu cầu có thể được biểu diễn bằng nhiều công cụ:

- Terraform mô tả bucket và các cấu hình liên quan bằng resource block HCL.
- OpenTofu có thể dùng cấu hình HCL theo mô hình tương tự Terraform, sau đó thực thi bằng CLI `tofu`.
- Pulumi mô tả tài nguyên bằng mã trong một ngôn ngữ như Python hoặc TypeScript, sử dụng thư viện provider.
- CloudFormation mô tả tài nguyên bằng template YAML hoặc JSON và quản lý chúng trong một stack AWS.

Mục tiêu cấu hình là tương tự nhau, nhưng cách tổ chức mã, theo dõi trạng thái và vận hành thay đổi có khác biệt. Công cụ không thay thế việc xác định yêu cầu. Trước khi chọn công cụ, nhóm vẫn phải làm rõ vùng triển khai, quyền truy cập, mã hóa, lưu giữ dữ liệu, chi phí và cách khôi phục.

## 2. Terraform: mô tả khai báo với HCL và hệ sinh thái provider

**Terraform** là công cụ IaC do HashiCorp phát triển. Người dùng khai báo tài nguyên và thuộc tính mong muốn bằng HashiCorp Configuration Language (HCL). Terraform sử dụng provider để giao tiếp với nền tảng hoặc dịch vụ bên ngoài, chẳng hạn AWS, Azure, Google Cloud, Kubernetes và nhiều hệ thống khác.

### 2.1. Cách Terraform tổ chức cấu hình

Một cấu hình Terraform thường gồm:

- **Provider:** định nghĩa plugin kết nối với nền tảng quản lý tài nguyên.
- **Resource:** khai báo tài nguyên cần tạo hoặc quản lý.
- **Data source:** đọc thông tin từ tài nguyên hoặc hệ thống đã tồn tại.
- **Variable và output:** nhận đầu vào và công bố giá trị cần dùng ở nơi khác.
- **Module:** đóng gói các resource và cấu hình liên quan để tái sử dụng.
- **State:** lưu ánh xạ giữa địa chỉ resource trong mã với tài nguyên thực tế.

Ví dụ đơn giản dưới đây khai báo bucket S3 và các thuộc tính bảo mật, versioning:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

variable "bucket_name" {
  type = string
}

resource "aws_s3_bucket" "backups" {
  bucket = var.bucket_name

  tags = {
    Environment = "prod"
    System      = "orders"
    Purpose     = "backups"
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket = aws_s3_bucket.backups.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "backups" {
  bucket = aws_s3_bucket.backups.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Đây là ví dụ minh họa; tên bucket phải được truyền bằng giá trị hợp lệ và duy nhất theo quy tắc của S3. Các resource cấu hình public access, versioning và encryption tham chiếu đến bucket. Terraform dựa vào những tham chiếu này để xây dựng đồ thị phụ thuộc và xác định thứ tự thực thi.

### 2.2. Quy trình làm việc

Quy trình thường dùng gồm các lệnh:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

- `init` khởi tạo thư mục làm việc và tải provider, module cần thiết.
- `fmt` chuẩn hóa định dạng HCL.
- `validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình.
- `plan` so sánh cấu hình với state và dữ liệu đọc được từ provider để lập kế hoạch thay đổi.
- `apply` thực hiện các thao tác trong kế hoạch đã được xem xét.

Terraform phù hợp khi nhóm muốn quản lý nhiều loại tài nguyên qua một quy trình khai báo, sử dụng module để chuẩn hóa cấu hình và review plan trước khi áp dụng. Nhóm cần thiết kế backend state dùng chung, kiểm soát quyền truy cập, mã hóa và khóa cập nhật đồng thời nếu backend hỗ trợ. State có thể chứa dữ liệu nhạy cảm nên phải được bảo vệ.

### 2.3. Những điểm cần cân nhắc

Terraform có hệ sinh thái provider và module rộng, nhưng chất lượng, mức hỗ trợ và hành vi của từng provider có thể khác nhau. Nhóm cần khóa phiên bản Terraform và provider, kiểm tra thay đổi khi nâng cấp, quản lý state và kiểm thử module. Một plan hợp lệ về cú pháp vẫn có thể đề xuất thay thế hoặc xóa tài nguyên quan trọng; người review cần đánh giá tác động trước khi apply.

## 3. OpenTofu: công cụ IaC mã nguồn mở tương thích với hệ sinh thái Terraform

**OpenTofu** là công cụ IaC mã nguồn mở hình thành từ nhánh mã Terraform sau thay đổi giấy phép của Terraform. OpenTofu duy trì cách mô tả khai báo bằng HCL và mô hình làm việc quen thuộc với provider, module, state, plan và apply.

Điểm gần gũi của OpenTofu với Terraform giúp nhóm có thể tiếp tục sử dụng nhiều cấu hình HCL và kiến thức vận hành đã có. Tuy nhiên, không nên mặc định mọi phiên bản, provider, module hoặc tính năng đều hoàn toàn thay thế cho nhau. Nhóm cần kiểm tra ma trận tương thích và thử nghiệm việc chuyển đổi trên môi trường an toàn.

### 3.1. Cấu hình và lệnh cơ bản

Một cấu hình HCL đơn giản có thể trông giống ví dụ Terraform ở phần trước. Sự khác biệt dễ nhận thấy trong workflow là dùng CLI `tofu`:

```bash
tofu init
tofu fmt -check
tofu validate
tofu plan
tofu apply
```

Các lệnh đảm nhiệm những vai trò tương ứng: khởi tạo provider và module, định dạng, xác thực, lập kế hoạch và áp dụng. OpenTofu cũng quản lý state để liên kết resource trong cấu hình với tài nguyên thực tế.

Khi dùng lại cấu hình từ Terraform, nhóm cần cập nhật metadata như `ManagedBy` theo quy ước quản trị thực tế (ví dụ `OpenTofu` hoặc giá trị chung `IaC`) và kiểm tra provider/module tương thích với phiên bản OpenTofu đã chọn.

### 3.2. Vai trò trong hệ sinh thái IaC

OpenTofu là lựa chọn cho tổ chức muốn sử dụng công cụ IaC mã nguồn mở theo định hướng cộng đồng, đồng thời tận dụng mô hình HCL và nhiều cấu hình quen thuộc trong hệ sinh thái Terraform. Công cụ có thể được dùng để quản lý hạ tầng trên nhiều nền tảng thông qua provider tương ứng.

Khi cân nhắc OpenTofu, nhóm nên xem xét:

- Nguồn phân phối và quy trình cập nhật phiên bản CLI.
- Khả năng tương thích của provider, module và định dạng state đang sử dụng.
- Backend lưu state, cơ chế khóa, mã hóa và phân quyền.
- Công cụ kiểm tra, policy as code và tích hợp CI/CD hiện có.
- Quy trình chuyển đổi, sao lưu state và phương án quay lại nếu gặp vấn đề.

Không nên chạy Terraform và OpenTofu đồng thời trên cùng state nếu chưa có quy trình tương thích và khóa thao tác được kiểm chứng. Hai tiến trình cùng quản lý một tập tài nguyên có thể tạo ra xung đột hoặc trạng thái không nhất quán.

## 4. Pulumi: mô tả hạ tầng bằng ngôn ngữ lập trình

**Pulumi** là nền tảng IaC cho phép mô tả tài nguyên bằng các ngôn ngữ lập trình thông dụng như TypeScript, JavaScript, Python, Go, C# và Java. Cách tiếp cận này phù hợp với nhóm muốn sử dụng kiểu dữ liệu, hàm, vòng lặp, cấu trúc module và các công cụ phát triển phần mềm quen thuộc để tổ chức mã hạ tầng.

Pulumi vẫn vận hành theo mô hình trạng thái mong muốn. Chương trình tạo ra các khai báo tài nguyên và quan hệ phụ thuộc; Pulumi theo dõi các tài nguyên qua state và tính toán kế hoạch cập nhật.

### 4.1. Ví dụ bằng Python

Đoạn mã sau minh họa cách khai báo một bucket S3 và gắn tag bằng Pulumi Python:

```python
import pulumi
import pulumi_aws as aws

config = pulumi.Config()
bucket_name = config.require("bucketName")

backups = aws.s3.Bucket(
    "orders-backups",
    bucket=bucket_name,
    tags={
        "Environment": "prod",
        "System": "orders",
        "Purpose": "backups",
        "ManagedBy": "Pulumi",
    },
)

pulumi.export("backupBucketName", backups.id)
```

Ví dụ tập trung vào cách chương trình tạo resource và xuất một giá trị đầu ra. Trong một triển khai hoàn chỉnh, nhóm sẽ khai báo thêm các resource hoặc thuộc tính phù hợp cho Block Public Access, versioning và mã hóa, theo API của phiên bản Pulumi AWS provider đang dùng. Tên resource và API cụ thể cần được kiểm tra theo phiên bản thư viện.

### 4.2. Workflow và state

Một workflow Pulumi thường dùng:

```bash
pulumi preview
pulumi up
```

- `pulumi preview` hiển thị các thay đổi dự kiến.
- `pulumi up` áp dụng thay đổi sau khi người vận hành xem xét và xác nhận theo cấu hình tương tác hoặc pipeline.

Pulumi lưu state để theo dõi stack và tài nguyên. Nhóm có thể sử dụng dịch vụ quản lý state của Pulumi hoặc backend tự quản lý được hỗ trợ. State cần được bảo vệ, phân quyền và sao lưu theo yêu cầu của tổ chức.

Pulumi phù hợp với nhóm có kỹ năng phát triển phần mềm và muốn tái sử dụng thư viện, kiểm tra kiểu dữ liệu hoặc viết logic tạo tài nguyên bằng ngôn ngữ quen thuộc. Dù dùng ngôn ngữ lập trình, mã hạ tầng vẫn cần được review cẩn thận. Logic phức tạp, vòng lặp hoặc điều kiện quá nhiều có thể khiến người review khó nhìn ra tài nguyên thực tế sẽ được tạo.

## 5. AWS CloudFormation: IaC tích hợp với nền tảng AWS

**AWS CloudFormation** là dịch vụ IaC của AWS. Người dùng mô tả tài nguyên bằng template YAML hoặc JSON, sau đó CloudFormation triển khai và quản lý các tài nguyên đó trong một stack.

CloudFormation tích hợp trực tiếp với hệ sinh thái AWS, vì vậy thường phù hợp khi hạ tầng chủ yếu chạy trên AWS và nhóm muốn dùng dịch vụ quản lý thay đổi do AWS cung cấp. CloudFormation hỗ trợ nhiều loại tài nguyên AWS và có cơ chế mở rộng thông qua registry và custom resource trong các trường hợp phù hợp.

### 5.1. Ví dụ template YAML

Cùng yêu cầu bucket backup có thể được mô tả bằng template sau:

```yaml
AWSTemplateFormatVersion: "2010-09-09"
Description: Orders backup bucket

Parameters:
  BucketName:
    Type: String
    Description: Globally unique S3 bucket name

Resources:
  OrdersBackupBucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Ref BucketName
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        IgnorePublicAcls: true
        BlockPublicPolicy: true
        RestrictPublicBuckets: true
      VersioningConfiguration:
        Status: Enabled
      BucketEncryption:
        ServerSideEncryptionConfiguration:
          - ServerSideEncryptionByDefault:
              SSEAlgorithm: AES256
      Tags:
        - Key: Environment
          Value: prod
        - Key: System
          Value: orders
        - Key: Purpose
          Value: backups
        - Key: ManagedBy
          Value: CloudFormation

Outputs:
  BucketName:
    Description: Name of the backup bucket
    Value: !Ref OrdersBackupBucket
```

Template mô tả một resource S3 cùng các thuộc tính cần duy trì. `Parameters` nhận tên bucket khi triển khai; `Resources` khai báo tài nguyên; `Outputs` công bố giá trị để stack hoặc quy trình khác tham chiếu.

### 5.2. Stack, change set và drift detection

CloudFormation quản lý một tập tài nguyên như một stack. Nhóm có thể tạo stack, cập nhật bằng template mới, xem change set trước khi cập nhật và xóa stack theo chính sách đã định. Change set giúp xem trước các thao tác tạo, sửa hoặc xóa mà một lần cập nhật có thể thực hiện.

CloudFormation cũng hỗ trợ phát hiện drift đối với các tài nguyên và thuộc tính được dịch vụ hỗ trợ. Drift xuất hiện khi cấu hình thực tế khác với template hoặc trạng thái được CloudFormation quản lý. Kết quả phát hiện drift giúp nhóm điều tra và quyết định cập nhật template hoặc đưa tài nguyên về trạng thái mong muốn.

CloudFormation phù hợp khi AWS là nền tảng chính, nhóm muốn tích hợp sâu với IAM, CloudTrail, stack, change set và các dịch vụ AWS. Hạn chế cần cân nhắc là template và mô hình quản lý tập trung vào AWS; khi tổ chức có nhiều nền tảng, nhóm có thể phải kết hợp thêm công cụ khác. Mức hỗ trợ drift, thuộc tính và rollback còn phụ thuộc vào loại resource và dịch vụ cụ thể.

## 6. So sánh vai trò của bốn công cụ

| Tiêu chí | Terraform | OpenTofu | Pulumi | AWS CloudFormation |
|---|---|---|---|---|
| Cách mô tả | HCL khai báo | HCL khai báo | Ngôn ngữ lập trình | YAML hoặc JSON khai báo |
| Phạm vi nền tảng | Nhiều nền tảng qua provider | Nhiều nền tảng qua provider | Nhiều nền tảng qua provider | Chủ yếu hệ sinh thái AWS |
| Cách quản lý trạng thái | State | State | State theo stack | AWS quản lý trạng thái stack |
| Xem trước thay đổi | `plan` | `plan` | `preview` | Change set |
| Tổ chức tái sử dụng | Module | Module | Package, component và module | Nested stack, module và template |
| Điểm nổi bật | HCL và hệ sinh thái provider rộng | Mã nguồn mở, workflow gần Terraform | Dùng ngôn ngữ lập trình quen thuộc | Tích hợp trực tiếp với AWS |
| Cần chú ý | Provider, module, backend và state | Tương thích công cụ, provider và state | Quản lý logic chương trình và state | Phạm vi nền tảng và hỗ trợ resource |

Không có một công cụ tốt nhất cho mọi tổ chức. Terraform và OpenTofu có mô hình gần nhau; Pulumi phù hợp với cách tổ chức mã bằng ngôn ngữ lập trình; CloudFormation có lợi thế tích hợp với AWS. Quyết định cần dựa trên yêu cầu thực tế, kỹ năng nhóm và chi phí vận hành lâu dài.

## 7. Cách chọn công cụ cho một dự án

Trước khi chọn, nhóm nên đánh giá các câu hỏi sau:

### 7.1. Hạ tầng chạy trên nền tảng nào?

Nếu phần lớn hạ tầng nằm trong AWS và tổ chức muốn dùng các cơ chế quản lý stack tích hợp, CloudFormation là một lựa chọn tự nhiên. Nếu hạ tầng trải rộng trên nhiều nhà cung cấp hoặc cần quản lý cả dịch vụ ngoài cloud, Terraform, OpenTofu hoặc Pulumi có thể phù hợp hơn tùy hệ sinh thái provider và yêu cầu cụ thể.

### 7.2. Nhóm quen với cách viết mã nào?

Nhóm vận hành muốn mô tả tài nguyên bằng cấu hình có cấu trúc có thể thích HCL. Nhóm phát triển phần mềm có thể muốn dùng Python, TypeScript hoặc ngôn ngữ đã có trong quy trình build và review. Với CloudFormation, YAML/JSON có thể dễ tiếp cận trong hệ sinh thái AWS, nhưng template lớn cần được tổ chức thành module hoặc thành phần tái sử dụng.

### 7.3. State và cộng tác được quản lý ra sao?

Với Terraform, OpenTofu và Pulumi, nhóm cần chọn backend, phân quyền, mã hóa, sao lưu và cơ chế tránh cập nhật state đồng thời. Với CloudFormation, trạng thái stack được dịch vụ quản lý; nhóm vẫn cần quản lý quyền cập nhật stack, lịch sử template và quyền truy cập vào các tài nguyên được tạo.

Dù dùng công cụ nào, cần có quy trình review và phê duyệt rõ ràng cho môi trường quan trọng. Không để nhiều pipeline hoặc người vận hành cùng thay đổi một phạm vi tài nguyên mà không có cơ chế phối hợp.

### 7.4. Hệ sinh thái và khả năng bảo trì có đáp ứng không?

Kiểm tra provider hoặc resource có hỗ trợ đầy đủ thuộc tính cần dùng hay không, tốc độ cập nhật, tài liệu, cộng đồng, công cụ kiểm thử, policy as code và khả năng quan sát. Nhóm cũng cần xác định quy trình nâng cấp phiên bản và cách kiểm thử thay đổi provider hoặc thư viện.

### 7.5. Có thể chuyển đổi trong tương lai không?

Cấu hình IaC gắn với mô hình tài nguyên, state, module và API riêng của công cụ. Chuyển đổi giữa công cụ có thể cần viết lại cấu hình, import tài nguyên, ánh xạ state và kiểm tra kế hoạch. Vì vậy, nên tránh phụ thuộc không cần thiết vào cấu trúc quá đặc thù và lưu tài liệu về cách chuyển giao quyền quản lý.

## 8. Kết hợp công cụ với quy trình CI/CD

Dù chọn công cụ nào, quy trình CI/CD vẫn cần bảo đảm mã hạ tầng được kiểm tra trước khi thay đổi môi trường:

```mermaid
flowchart TD
    A["Thay đổi mã IaC"] --> B["Pull request và review"]
    B --> C["Format và validate"]
    C --> D["Kiểm tra bảo mật và chính sách"]
    D --> E["Preview hoặc plan"]
    E --> F["Đánh giá tác động và phê duyệt"]
    F --> G["Apply, up hoặc cập nhật stack"]
    G --> H["Kiểm tra sau triển khai"]
    H --> I["Quan sát và xử lý drift"]
```

Tên lệnh khác nhau giữa các công cụ, nhưng các điểm kiểm soát có vai trò tương tự:

- Kiểm tra cú pháp và định dạng để phát hiện lỗi sớm.
- Quét cấu hình để tìm quyền quá rộng, tài nguyên công khai hoặc thiếu mã hóa.
- Tạo plan, preview hoặc change set để người review thấy tác động.
- Bảo vệ state, tệp plan, thông tin xác thực và log.
- Dùng quyền tối thiểu cho pipeline và tách quyền theo môi trường.
- Yêu cầu phê duyệt phù hợp trước khi thay đổi production.
- Xác minh trạng thái thực tế và sức khỏe ứng dụng sau triển khai.

Khi triển khai nhiều môi trường, nhóm nên dùng cùng một quy trình kiểm tra và cấu trúc module/template/component, nhưng truyền tham số riêng cho từng môi trường. Tránh sao chép toàn bộ cấu hình rồi sửa thủ công vì cách đó dễ tạo khác biệt khó kiểm soát.

## 9. Những lỗi thường gặp khi lựa chọn và sử dụng công cụ

- **Chọn theo mức độ phổ biến mà không xét yêu cầu:** công cụ được nhiều nhóm sử dụng chưa chắc phù hợp với nền tảng, kỹ năng và quy trình của tổ chức.
- **Đánh đồng cú pháp với khả năng tương thích:** hai công cụ dùng HCL không có nghĩa mọi provider, module, state và tính năng đều tương thích hoàn toàn.
- **Không quản lý state:** state bị mất, bị lộ hoặc bị cập nhật đồng thời có thể làm công cụ mất khả năng quản lý chính xác tài nguyên.
- **Bỏ qua plan hoặc preview:** cấu hình hợp lệ vẫn có thể tạo thay đổi không mong muốn.
- **Để mã chương trình quá phức tạp:** logic Pulumi khó đọc hoặc module HCL quá nhiều tầng có thể làm người review khó hiểu tài nguyên thực tế.
- **Chỉ dựa vào rollback tự động:** rollback có giới hạn và không bảo đảm khôi phục dữ liệu hoặc đảo ngược mọi thao tác.
- **Không kiểm tra drift:** thao tác trực tiếp ngoài IaC có thể khiến trạng thái thực tế khác với cấu hình được quản lý.
- **Không khóa phiên bản:** cập nhật CLI, provider, package hoặc module không kiểm soát có thể làm thay đổi hành vi triển khai.

## Kết luận

Terraform, OpenTofu, Pulumi và AWS CloudFormation đều hỗ trợ quản lý hạ tầng bằng mã, nhưng phục vụ các cách tổ chức và phạm vi khác nhau. Terraform và OpenTofu dùng HCL cùng mô hình provider và state; Pulumi cho phép mô tả tài nguyên bằng ngôn ngữ lập trình; CloudFormation quản lý tài nguyên AWS thông qua template và stack. Nhóm cần lựa chọn dựa trên nền tảng hạ tầng, kỹ năng, state, hệ sinh thái, khả năng kiểm tra và quy trình cộng tác. Dù công cụ nào được chọn, mã IaC chỉ phát huy hiệu quả khi đi cùng review kế hoạch, bảo vệ state và bí mật, kiểm thử, phân quyền và theo dõi sai lệch cấu hình.
