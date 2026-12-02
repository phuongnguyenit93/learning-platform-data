# Ví dụ cùng một yêu cầu hạ tầng qua hai cách mô tả

Một yêu cầu hạ tầng có thể được diễn đạt theo nhiều cách. Với cách mô tả mệnh lệnh (imperative), người vận hành nêu các thao tác cần thực hiện và thứ tự thực hiện chúng. Với cách mô tả khai báo (declarative), người viết nêu trạng thái mong muốn của tài nguyên; công cụ IaC phân tích trạng thái hiện tại, xác định phần chênh lệch và lập kế hoạch để đạt kết quả đó.

Hai cách tiếp cận có thể cùng hướng đến một kết quả. Điểm khác nhau nằm ở cách thể hiện ý định, cách theo dõi trạng thái và cách xử lý khi môi trường thay đổi. Bài học này sử dụng một yêu cầu cụ thể và biểu diễn nó bằng AWS CLI theo trình tự thao tác, sau đó bằng Terraform theo trạng thái mong muốn. Qua ví dụ, người học có thể nhận ra khi nào cần điều khiển từng bước và khi nào nên quản lý hạ tầng như một cấu hình có thể kiểm soát qua vòng đời.

## 1. Yêu cầu hạ tầng chung

Giả sử nhóm phát triển dịch vụ đơn hàng cần một Amazon S3 bucket để lưu bản sao lưu. Nhóm đưa ra yêu cầu:

- Tạo một bucket có tên được cấp riêng cho hệ thống.
- Đặt bucket tại vùng AWS Singapore (`ap-southeast-1`).
- Chặn các hình thức truy cập công khai ở cấp bucket.
- Bật versioning để giữ các phiên bản của object.
- Bật mã hóa mặc định phía máy chủ bằng SSE-S3 (AES256).
- Gắn metadata để nhận diện môi trường, hệ thống, mục đích và cách quản lý.

Bảng sau mô tả trạng thái cần đạt:

| Thuộc tính | Trạng thái mong muốn |
|---|---|
| Tên bucket | Tên duy nhất được cấp cho dịch vụ đơn hàng |
| Vùng | `ap-southeast-1` |
| Public access | Bật đủ bốn thiết lập Block Public Access |
| Versioning | Enabled |
| Mã hóa mặc định | SSE-S3, thuật toán `AES256` |
| Tags | `Environment=prod`, `System=orders`, `Purpose=backups`, `ManagedBy=IaC` |

Trong ví dụ, bucket được giả định là tài nguyên mới và tên bucket đã được kiểm tra tính duy nhất theo quy tắc của S3. Yêu cầu “chặn truy cập công khai” tập trung vào cấu hình Block Public Access. Quyền truy cập của người dùng và ứng dụng vẫn cần được kiểm soát bằng IAM và bucket policy phù hợp; bật Block Public Access không thay thế việc thiết kế quyền tối thiểu.

## 2. Cách thứ nhất: mô tả mệnh lệnh bằng AWS CLI

Cách mô tả mệnh lệnh nêu rõ những thao tác mà người vận hành muốn AWS thực hiện. Người thực hiện chia yêu cầu thành các bước: tạo bucket, cấu hình chặn truy cập công khai, bật versioning, cấu hình mã hóa và gắn tag.

Ví dụ dưới đây dùng Bash và AWS CLI. Các biến đầu vào được khai báo trước:

```bash
BUCKET_NAME="orders-backup-example-unique"
AWS_REGION="ap-southeast-1"
```

**Bước 1: tạo bucket**

```bash
aws s3api create-bucket \
  --bucket "$BUCKET_NAME" \
  --region "$AWS_REGION" \
  --create-bucket-configuration "LocationConstraint=$AWS_REGION"
```

Lệnh này yêu cầu AWS tạo bucket ở vùng đã chọn. Tên bucket S3 phải đáp ứng quy tắc đặt tên và duy nhất trong phạm vi toàn cầu. Trong một quy trình thật, nhóm cần kiểm tra tên trước khi tạo và xử lý trường hợp bucket đã tồn tại hoặc tên đã được tài khoản khác sử dụng.

**Bước 2: chặn truy cập công khai**

```bash
aws s3api put-public-access-block \
  --bucket "$BUCKET_NAME" \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

Bốn thiết lập này giúp ngăn các ACL hoặc bucket policy tạo quyền truy cập công khai theo những cơ chế mà S3 Block Public Access kiểm soát. Tổ chức vẫn cần đánh giá các chính sách IAM và quyền truy cập nội bộ.

**Bước 3: bật versioning**

```bash
aws s3api put-bucket-versioning \
  --bucket "$BUCKET_NAME" \
  --versioning-configuration Status=Enabled
```

Khi versioning được bật, các lần ghi đè object có thể tạo phiên bản mới, hỗ trợ khôi phục phiên bản trước trong một số tình huống. Versioning không thay thế chiến lược sao lưu độc lập hoặc chính sách lưu giữ; nhóm vẫn cần quản lý vòng đời phiên bản và chi phí lưu trữ.

**Bước 4: bật mã hóa mặc định**

```bash
aws s3api put-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
```

Thiết lập này yêu cầu S3 mã hóa object mới theo mặc định bằng SSE-S3. Nếu tổ chức cần tự quản lý khóa hoặc kiểm soát chính sách sử dụng khóa chi tiết hơn, có thể cân nhắc SSE-KMS và cấu hình quyền cho AWS KMS tương ứng.

**Bước 5: gắn tag**

```bash
aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging 'TagSet=[{Key=Environment,Value=prod},{Key=System,Value=orders},{Key=Purpose,Value=backups},{Key=ManagedBy,Value=IaC}]'
```

Tag giúp nhóm tìm kiếm và phân loại bucket trong báo cáo quản trị. Cả hai cách mô tả đều dùng cùng bộ tag yêu cầu `Environment=prod`, `System=orders`, `Purpose=backups` và `ManagedBy=IaC`; giá trị này thể hiện tài nguyên được quản lý theo quy trình Infrastructure as Code.

**Bước 6: kiểm tra kết quả**

Sau khi chạy các lệnh, người vận hành cần truy vấn cấu hình thực tế:

```bash
aws s3api get-public-access-block --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

Các lệnh trên giúp xác minh từng phần cấu hình. Nếu một bước thất bại, người thực hiện cần đọc lỗi, xác định bước nào đã hoàn tất và tiếp tục hoặc sửa chữa theo trạng thái thực tế. Một script hoàn chỉnh thường cần kiểm tra đầu vào, xác minh quyền, xử lý lỗi, ghi log và có cơ chế phát hiện tài nguyên đã tồn tại.

### Đặc điểm của cách mô tả mệnh lệnh

Trong ví dụ này, người viết mô tả **cách thực hiện**: gọi API tạo bucket trước, sau đó gọi các API cập nhật cấu hình. Thứ tự thao tác được thể hiện trực tiếp trong danh sách lệnh.

Cách làm này có ưu điểm là rõ ràng khi cần thực hiện một tác vụ nhỏ, điều tra sự cố hoặc gọi một API cụ thể. Người vận hành kiểm soát từng bước và có thể quan sát phản hồi ngay sau mỗi lệnh.

Tuy nhiên, chuỗi lệnh chưa tự mô tả toàn bộ vòng đời mong muốn của bucket. Nếu ai đó thay đổi cấu hình trên giao diện AWS, script không tự phát hiện và lập kế hoạch đưa tài nguyên về trạng thái chuẩn. Khi chạy lại, người vận hành cần biết lệnh nào có thể thực hiện lại, lệnh nào cần kiểm tra điều kiện trước và có thao tác nào có thể ghi đè cấu hình hiện tại. Các lệnh riêng lẻ có thể có tính lặp lại khác nhau, nhưng toàn bộ quy trình không tự trở thành một bộ điều phối trạng thái chỉ vì được lưu trong script.

## 3. Cách thứ hai: mô tả khai báo bằng Terraform

Với cách mô tả khai báo, người viết mô tả các tài nguyên và thuộc tính mà hệ thống cần duy trì. Terraform đọc cấu hình, đối chiếu với state và thông tin từ nhà cung cấp, rồi tạo kế hoạch thay đổi.

Cùng yêu cầu ở trên có thể được biểu diễn như sau:

```hcl
terraform {
  required_version = ">= 1.5.0"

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
  description = "Globally unique name for the orders backup bucket"
  type        = string
}

locals {
  common_tags = {
    Environment = "prod"
    System      = "orders"
    Purpose     = "backups"
    ManagedBy   = "IaC"
  }
}

resource "aws_s3_bucket" "backups" {
  bucket = var.bucket_name
  tags   = local.common_tags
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

Cấu hình trên mô tả một bucket cùng ba nhóm thiết lập đi kèm. Tag được khai báo ngay trong tài nguyên bucket. Các tài nguyên cấu hình public access, versioning và encryption tham chiếu đến `aws_s3_bucket.backups.id`.

Tham chiếu này có ý nghĩa quan trọng: Terraform suy ra rằng bucket phải tồn tại trước khi áp dụng các cấu hình phụ thuộc vào bucket. Người viết không cần tự sắp xếp từng lệnh tạo và cập nhật trong một script. Công cụ xây dựng đồ thị phụ thuộc từ các tham chiếu trong cấu hình để xác định thứ tự thực thi phù hợp.

### 3.1. Kiểm tra và áp dụng cấu hình

Một quy trình làm việc cơ bản có thể gồm:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
```

- `terraform init` khởi tạo thư mục làm việc và tải provider cần thiết.
- `terraform fmt -check` kiểm tra định dạng mã.
- `terraform validate` kiểm tra cấu trúc và tính hợp lệ của cấu hình.
- `terraform plan` tạo kế hoạch thay đổi dựa trên cấu hình, state và trạng thái đọc được từ provider.
- `terraform show` hiển thị kế hoạch để người review đánh giá.
- `terraform apply` thực hiện kế hoạch đã được xem xét.

Tên bucket được truyền qua biến đầu vào, ví dụ bằng tệp biến hoặc tham số dòng lệnh. Giá trị thực tế phải tuân theo quy tắc đặt tên của S3 và được quản lý theo môi trường.

Trong pipeline CI/CD, nhóm có thể chạy các bước định dạng, xác thực, kiểm tra chính sách và tạo plan cho pull request. Người có thẩm quyền xem xét tài nguyên sẽ được tạo, cập nhật hoặc thay thế trước khi pipeline áp dụng. Tệp plan có thể chứa thông tin nhạy cảm, vì vậy cần kiểm soát nơi lưu trữ, quyền truy cập và thời gian lưu giữ.

### 3.2. Vai trò của state

Terraform sử dụng state để lưu ánh xạ giữa địa chỉ tài nguyên trong cấu hình, chẳng hạn `aws_s3_bucket.backups`, với định danh tài nguyên thực tế do AWS cấp. State hỗ trợ công cụ xác định tài nguyên nào đang được quản lý và so sánh với cấu hình mong muốn.

Trong môi trường nhóm, state nên được lưu ở backend dùng chung có kiểm soát truy cập, mã hóa và cơ chế khóa khi cập nhật đồng thời nếu backend hỗ trợ. State có thể chứa dữ liệu nhạy cảm, nên cần được bảo vệ như một tài sản quan trọng. Không nên đưa state hoặc plan vào kho mã nguồn công khai.

Nếu bucket đã được tạo thủ công từ trước, nhóm cần đưa tài nguyên đó vào phạm vi quản lý Terraform bằng quy trình import phù hợp và xác nhận cấu hình hiện tại trước khi apply. Chỉ viết resource block với cùng tên bucket không tự động khiến Terraform nhận quyền quản lý một tài nguyên đã tồn tại.

## 4. So sánh hai cách mô tả trên cùng yêu cầu

Cả hai cách đều có thể tạo ra bucket đáp ứng yêu cầu, nhưng cách thể hiện ý định và cơ chế quản lý khác nhau.

| Khía cạnh | Mệnh lệnh bằng AWS CLI | Khai báo bằng Terraform |
|---|---|---|
| Nội dung mô tả | Chuỗi thao tác/API cần thực hiện | Tài nguyên và trạng thái mong muốn |
| Thứ tự | Người viết thể hiện thứ tự lệnh | Công cụ suy ra thứ tự từ quan hệ phụ thuộc |
| Phạm vi | Từng thao tác được gọi | Tập tài nguyên được khai báo và quản lý |
| Theo dõi trạng thái | Cần truy vấn và kiểm tra bằng lệnh hoặc script | Dùng state kết hợp với dữ liệu provider |
| Thay đổi ngoài quy trình | Cần chủ động phát hiện và điều tra | Có thể phát hiện khi refresh/plan tùy cấu hình và khả năng provider |
| Tái sử dụng | Có thể đóng gói thành script và hàm | Có thể đóng gói thành module và biến đầu vào |
| Review thay đổi | Review script và từng lệnh | Review cấu hình cùng kế hoạch thay đổi |
| Quản lý phụ thuộc | Người viết sắp xếp hoặc tự xử lý trong script | Đồ thị phụ thuộc được suy ra từ tham chiếu |
| Phù hợp | Tác vụ cụ thể, thao tác điều tra, tích hợp API | Quản lý vòng đời hạ tầng qua nhiều lần thay đổi |

Cần lưu ý rằng bảng này mô tả cách dùng trong ví dụ. AWS CLI có thể được bọc trong script có kiểm tra, xử lý lỗi và logic idempotent; Terraform cũng có thể thực thi một kế hoạch sai nếu cấu hình hoặc quyết định review không đúng. Chất lượng vận hành phụ thuộc vào thiết kế quy trình và cách kiểm soát quyền, không chỉ vào tên công cụ.

## 5. Điều gì xảy ra khi yêu cầu thay đổi?

Giả sử nhóm muốn đổi mục đích bucket từ lưu backup chung sang lưu backup production và thêm một tag `DataClass=internal`.

Với cách mệnh lệnh, người vận hành viết và chạy thêm lệnh cập nhật tag. Nhóm cần biết tag hiện tại gồm những gì, vì thao tác thay thế bộ tag có thể loại bỏ các tag cũ nếu không gửi lại đầy đủ tập giá trị cần giữ. Người thực hiện cũng cần cập nhật script gốc để lần sau có thể tái tạo cùng cấu hình.

Với Terraform, người viết cập nhật `local.common_tags` trong cấu hình. Khi chạy plan, công cụ hiển thị thay đổi metadata dự kiến trên bucket. Người review xác nhận tác động, sau đó apply. Cấu hình trở thành nơi thể hiện bộ tag mong muốn cho các lần quản lý tiếp theo.

Một tình huống khác là có người bật lại một thiết lập public access bằng giao diện quản trị. Đây là một thay đổi ngoài quy trình IaC. Với script CLI đơn thuần, nhóm cần có bước kiểm tra hoặc giám sát riêng để phát hiện. Với Terraform, lần refresh/plan tiếp theo có thể cho thấy khác biệt và đề xuất hành động đưa tài nguyên về cấu hình khai báo. Hành vi cụ thể phụ thuộc vào provider, quyền đọc, loại thuộc tính và cách nhóm chạy plan; vì vậy vẫn cần quan sát và kiểm tra sau triển khai.

## 6. Đọc kế hoạch thay đổi và đánh giá tác động

Khi dùng công cụ khai báo, kế hoạch thay đổi là điểm kiểm soát quan trọng giữa mô tả và thực thi. Người review cần hiểu:

- Tài nguyên nào sẽ được tạo mới?
- Thuộc tính nào sẽ được cập nhật tại chỗ?
- Tài nguyên nào có thể bị thay thế hoặc xóa?
- Có thay đổi nào ảnh hưởng đến quyền truy cập, mã hóa, lưu giữ hoặc dữ liệu không?
- Có tài nguyên nào ngoài phạm vi dự kiến bị tác động do phụ thuộc không?

Trong ví dụ bucket, bật versioning hoặc cập nhật tag thường là thay đổi cấu hình của tài nguyên hiện có. Tuy vậy, nhóm vẫn phải đọc plan thực tế thay vì dự đoán dựa trên tên thuộc tính. Một thay đổi tên bucket hoặc thay đổi thuộc tính có yêu cầu thay thế có thể dẫn đến hành động có tác động lớn. Việc xóa và tạo lại bucket có thể ảnh hưởng đến dữ liệu, ứng dụng đang tham chiếu và chính sách lưu giữ.

Không nên tự động phê duyệt mọi plan chỉ vì lệnh validate thành công. Validate kiểm tra tính hợp lệ của cấu hình; plan cho biết thay đổi dự kiến; review đánh giá xem thay đổi đó có đúng mục tiêu và chấp nhận được hay không.

## 7. Khi nào chọn mỗi cách mô tả?

Mô tả mệnh lệnh phù hợp khi người vận hành cần thực hiện một thao tác cụ thể, kiểm tra một API, điều tra một sự cố hoặc xử lý một tác vụ có phạm vi nhỏ. Nó cũng hữu ích trong script hỗ trợ vận hành, miễn là script có kiểm tra đầu vào, xử lý lỗi, ghi log và xác minh kết quả.

Mô tả khai báo phù hợp khi nhóm cần quản lý tài nguyên lâu dài, tái tạo môi trường, kiểm soát thay đổi qua Git, theo dõi state và phát hiện sai lệch. Cấu hình có thể được chia thành module, dùng chung cho nhiều môi trường và tích hợp vào pipeline CI/CD.

Trong thực tế, hai cách có thể cùng tồn tại. Một nhóm có thể dùng Terraform để quản lý bucket và các thiết lập dài hạn, đồng thời dùng AWS CLI để truy vấn trạng thái, điều tra sự cố hoặc thực hiện thao tác được phê duyệt ngoài quy trình thông thường. Khi có thay đổi thủ công, nhóm cần ghi nhận và đồng bộ lại cấu hình chuẩn để tránh drift kéo dài.

## 8. Chuyển một quy trình thủ công thành mô tả IaC

Khi chuyển từ các lệnh rời rạc sang cấu hình khai báo, nhóm nên thực hiện theo từng bước:

1. **Ghi lại yêu cầu:** xác định tài nguyên, thuộc tính, quyền truy cập, vùng triển khai, metadata và chính sách cần đáp ứng.
2. **Kiểm kê hiện trạng:** xác định tài nguyên nào đã tồn tại, ai đang sử dụng và có phụ thuộc nào cần giữ.
3. **Chọn phạm vi quản lý:** quyết định tài nguyên nào sẽ được đưa vào IaC và xác định cách import nếu tài nguyên đã tồn tại.
4. **Mô tả trạng thái mong muốn:** tạo resource block, biến đầu vào, tag chung và các quan hệ phụ thuộc.
5. **Kiểm tra và lập kế hoạch:** chạy validate, plan, xem xét thao tác tạo, sửa, thay thế hoặc xóa.
6. **Áp dụng có kiểm soát:** dùng quyền tối thiểu, phê duyệt theo môi trường và backend state phù hợp.
7. **Xác minh sau áp dụng:** truy vấn cấu hình thực tế, kiểm tra ứng dụng và thiết lập giám sát drift.

Không nên chuyển một tài nguyên production đang chứa dữ liệu bằng cách xóa rồi tạo lại chỉ để đưa nó vào IaC. Nhóm cần chọn quy trình import hoặc chuyển giao quyền quản lý phù hợp, sao lưu dữ liệu khi cần và đánh giá tác động trước khi áp dụng.

## 9. Những điểm cần nhớ từ ví dụ

Yêu cầu tạo một bucket backup có thể được diễn đạt bằng một chuỗi lệnh AWS CLI hoặc bằng cấu hình Terraform. Chuỗi lệnh thể hiện các hành động mà người vận hành yêu cầu hệ thống thực hiện. Cấu hình Terraform thể hiện các tài nguyên và thuộc tính mà nhóm muốn duy trì.

Khi hạ tầng phát triển, khác biệt về state, phụ thuộc, khả năng review và xử lý drift trở nên quan trọng. Mô tả khai báo giúp đưa những yếu tố này vào một quy trình quản lý có thể lặp lại. Tuy nhiên, công cụ không thay thế việc hiểu yêu cầu, kiểm tra kế hoạch, bảo vệ state, quản lý bí mật và xác minh kết quả.

## Kết luận

Cùng một yêu cầu hạ tầng có thể được mô tả theo cách mệnh lệnh hoặc khai báo. AWS CLI minh họa cách chỉ rõ từng thao tác tạo và cấu hình bucket; Terraform minh họa cách khai báo bucket cùng trạng thái bảo mật, versioning, mã hóa và metadata cần duy trì. Hiểu sự khác biệt giúp nhóm chọn cách diễn đạt phù hợp, đồng thời kết hợp thao tác trực tiếp với quy trình IaC có kiểm soát trong suốt vòng đời hạ tầng.
