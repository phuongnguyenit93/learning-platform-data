# So sánh mô tả khai báo với chuỗi lệnh cho cùng một mục tiêu

Khi quản lý hạ tầng, có thể đạt cùng một kết quả bằng cách mô tả trạng thái mong muốn hoặc viết một chuỗi lệnh chỉ dẫn từng thao tác. Hai cách tiếp cận này khác nhau ở nơi đặt trọng tâm: mô tả khai báo nêu rõ kết quả cần duy trì, còn chuỗi lệnh mệnh lệnh nêu các bước cần thực hiện để đi đến kết quả đó.

Trong Infrastructure as Code (IaC), cách khai báo giúp lưu trạng thái mong muốn trong mã, review thay đổi, xây dựng dependency graph và đối chiếu hạ tầng thực tế với cấu hình. Chuỗi lệnh vẫn hữu ích cho thao tác một lần, bootstrap, chẩn đoán hoặc công việc vận hành cụ thể, nhưng người viết phải tự quản lý thứ tự, trạng thái hiện có, xử lý lỗi, chạy lại và phát hiện sai lệch.

Để so sánh công bằng, cần xét cùng một mục tiêu và cùng các yêu cầu đầu ra. Bài học này dùng ví dụ tạo một S3 bucket lưu artifact, bật versioning, bật mã hóa phía server và gắn nhãn ownership. Sau đó, ta so sánh cách mô tả bằng Terraform với chuỗi lệnh AWS CLI.

## 1. Hai cách diễn đạt một mục tiêu

Giả sử yêu cầu là:

- Có một bucket S3 tên theo cấu hình của môi trường.
- Bucket bật versioning để giữ các phiên bản object.
- Bucket bật server-side encryption bằng SSE-S3.
- Bucket có tags `owner`, `environment` và `purpose`.
- Cấu hình có thể được kiểm tra, triển khai lặp lại và bàn giao cho nhóm vận hành.

Ở cách khai báo, ta mô tả những thuộc tính cần có. Công cụ IaC so sánh mô tả đó với state và hệ thống đích để tính toán hành động cần thực hiện.

Ở cách mệnh lệnh, ta viết các thao tác như tạo bucket, bật versioning, cấu hình encryption và đặt tags theo đúng thứ tự. Script phải biết tài nguyên đã tồn tại chưa và quyết định phải làm gì trong từng trường hợp.

```mermaid
flowchart TD
    A[Mục tiêu: bucket có versioning, encryption và tags] --> B{Cách tiếp cận}
    B --> C[Mô tả khai báo]
    B --> D[Chuỗi lệnh mệnh lệnh]
    C --> E[Terraform đọc cấu hình, state và API]
    E --> F[Plan các hành động cần thiết]
    F --> G[Apply và cập nhật state]
    D --> H[Script chạy từng thao tác theo thứ tự]
    H --> I[Script tự kiểm tra, xử lý lỗi và chạy lại]
    G --> J[Kiểm tra trạng thái sau triển khai]
    I --> J
```

## 2. Cách khai báo bằng Terraform

Terraform mô tả bucket và các cấu hình liên quan thành resource. Ví dụ dưới đây giả định provider AWS đã được cấu hình và region là `us-east-1` để phần lệnh CLI đối chiếu ở mục sau dùng cùng điều kiện:

```hcl
variable "bucket_name" {
  description = "Tên duy nhất của bucket lưu artifact"
  type        = string
  nullable    = false
}

variable "owner" {
  type     = string
  nullable = false
}

variable "environment" {
  type     = string
  nullable = false
}

variable "purpose" {
  type     = string
  nullable = false
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  tags = {
    owner       = var.owner
    environment = var.environment
    purpose     = var.purpose
  }
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
```

Đoạn mã mô tả ba resource liên quan: bucket, cấu hình versioning và cấu hình encryption. Tham chiếu `aws_s3_bucket.artifacts.id` tạo dependency ngầm định. Terraform biết cần có bucket trước khi cấu hình versioning và encryption, nên người viết không phải tự truyền bucket ID giữa các bước.

Để triển khai, nhóm có thể chạy:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

`terraform plan` cho biết Terraform dự kiến tạo hoặc thay đổi những gì. Sau khi review, `terraform apply` thực hiện các hành động cần thiết và cập nhật state. Trong môi trường nhóm, state nên được lưu ở remote backend được bảo vệ và có locking phù hợp.

Đây là mô tả khai báo vì mã nói rằng bucket cần có versioning và encryption ở trạng thái Enabled. Nó không yêu cầu người vận hành tự gọi một lệnh cụ thể để bật từng thuộc tính mỗi lần triển khai.

## 3. Cách mệnh lệnh bằng AWS CLI

Với AWS CLI, người vận hành chỉ dẫn từng thao tác. Ví dụ sau dùng shell Bash và region `us-east-1`:

```bash
set -euo pipefail

: "${BUCKET_NAME:?BUCKET_NAME is required}"

aws s3api create-bucket \
  --bucket "$BUCKET_NAME" \
  --region us-east-1

aws s3api put-bucket-versioning \
  --bucket "$BUCKET_NAME" \
  --versioning-configuration Status=Enabled

aws s3api put-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      }
    }]
  }'

aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging '{
    "TagSet": [
      {"Key":"owner","Value":"team-platform"},
      {"Key":"environment","Value":"prod"},
      {"Key":"purpose","Value":"artifact-storage"}
    ]
  }'
```

Chuỗi lệnh trên thể hiện rõ các bước và thứ tự: tạo bucket, bật versioning, cấu hình encryption, rồi gắn tags. Nó là ví dụ cho cùng mục tiêu, nhưng chưa phải script production hoàn chỉnh. Tên bucket S3 phải duy nhất trên phạm vi toàn cầu; việc tạo bucket ở region khác `us-east-1` cần thêm cấu hình location phù hợp.

Script dùng `set -e` để dừng khi một lệnh thất bại. Tuy vậy, nếu bucket được tạo thành công rồi lệnh bật versioning thất bại, bucket vẫn tồn tại ở trạng thái một phần. Khi chạy lại, lệnh `create-bucket` có thể báo bucket đã tồn tại. Script cần thêm logic kiểm tra quyền sở hữu, đọc trạng thái hiện tại, xử lý tài nguyên đã tồn tại và tiếp tục an toàn.

`put-bucket-tagging` thay thế bộ tag hiện tại của bucket bằng TagSet được gửi lên. Nếu một hệ thống khác quản lý một số tag, script có thể vô tình xóa chúng. Cần thống nhất một chủ sở hữu cho tag set hoặc đọc và hợp nhất tags trước khi cập nhật.

## 4. So sánh cách tư duy

| Khía cạnh | Mô tả khai báo | Chuỗi lệnh mệnh lệnh |
|---|---|---|
| Trọng tâm | Trạng thái cuối cùng cần duy trì | Các thao tác phải thực hiện |
| Thứ tự | Công cụ suy ra từ dependency graph | Người viết chỉ định thứ tự |
| Trạng thái hiện có | Đối chiếu cấu hình, state và hệ thống đích | Script phải tự kiểm tra hoặc giả định trạng thái |
| Chạy lại | Công cụ tính toán hành động còn thiếu hoặc cần sửa | Script phải thiết kế kiểm tra tồn tại và tính lặp lại |
| Drift | Plan/refresh có thể phát hiện khác biệt trong phạm vi quản lý | Cần tự viết bước đọc và so sánh |
| Lỗi giữa chừng | State và plan giúp tiếp tục đánh giá trạng thái | Script phải xử lý thao tác đã hoàn tất một phần |
| Review | Có plan thể hiện thay đổi dự kiến | Reviewer phải đọc logic từng lệnh và nhánh điều kiện |
| Dependency | Có thể biểu diễn qua tham chiếu tài nguyên | Thường phải truyền ID và sắp thứ tự thủ công |
| Audit | State, plan và lịch sử pipeline hỗ trợ truy vết | Cần tự lưu log, input, kết quả và metadata |
| Phù hợp | Quản lý vòng đời hạ tầng lâu dài | Thao tác một lần, bootstrap, chẩn đoán hoặc vận hành chuyên biệt |

Khác biệt cốt lõi là nơi lưu logic quản lý trạng thái. Với cách khai báo, công cụ IaC thực hiện nhiều công việc đối chiếu và lập kế hoạch. Với cách mệnh lệnh, phần lớn logic này nằm trong script và quy trình vận hành do nhóm tự xây dựng.

## 5. Dependency và thứ tự thực hiện

Khi tạo bucket và cấu hình versioning, encryption, các cấu hình sau phụ thuộc vào bucket đã tồn tại.

Trong Terraform, tham chiếu:

```hcl
bucket = aws_s3_bucket.artifacts.id
```

cho Terraform biết resource cấu hình cần bucket. Terraform xây dựng dependency graph và thực hiện các thao tác theo thứ tự phù hợp. Nếu có nhiều resource độc lập, công cụ có thể thực hiện song song trong giới hạn cho phép.

Trong script mệnh lệnh, người viết phải:

1. Gọi lệnh tạo bucket.
2. Lấy và truyền đúng tên bucket cho lệnh tiếp theo.
3. Chờ thao tác bất đồng bộ hoàn tất nếu dịch vụ yêu cầu.
4. Xử lý lỗi trước khi chạy bước phụ thuộc.
5. Không chạy song song các bước có quan hệ phụ thuộc nếu chưa bảo đảm an toàn.

Chuỗi lệnh phù hợp khi thứ tự thao tác là mục tiêu chính hoặc khi cần gọi API không được provider hỗ trợ. Nhưng khi số lượng tài nguyên và phụ thuộc tăng, script phải tự quản lý một đồ thị phụ thuộc ngày càng phức tạp.

## 6. Idempotency và khả năng chạy lại

Idempotency là tính chất mà khi áp dụng cùng một yêu cầu nhiều lần, trạng thái cuối vẫn như nhau sau lần đầu thành công. Đây là thuộc tính quan trọng của tự động hóa hạ tầng.

Với cách khai báo, Terraform đọc state và trạng thái tài nguyên rồi tính hành động cần thiết. Nếu bucket đã tồn tại và các thuộc tính đã khớp, một plan bình thường có thể báo không có thay đổi. Nếu versioning bị tắt ngoài Terraform, plan có thể đề xuất bật lại theo cấu hình.

Với chuỗi lệnh, một số lệnh `put-*` đặt cấu hình thành giá trị cụ thể nên có thể chạy lại với cùng kết quả. Nhưng lệnh `create-bucket` không tự trở thành an toàn khi chạy lại; script cần xác minh bucket thuộc đúng account và có đúng mục đích. Các thao tác như tạo tài nguyên mới, cấp quyền hoặc thêm bản ghi có thể tạo trùng nếu không có kiểm tra.

Do đó, không nên kết luận rằng mọi lệnh mệnh lệnh đều không idempotent. Có thể viết script idempotent, nhưng người viết phải tự xây dựng và kiểm thử các bước đọc trạng thái, so sánh, cập nhật, xử lý xung đột và phục hồi.

## 7. Phát hiện và xử lý drift

Giả sử một người vận hành tắt versioning trực tiếp trên AWS Console.

Với Terraform, chạy `terraform plan` sẽ refresh các resource được quản lý và so sánh kết quả với cấu hình. Nếu provider đọc được thuộc tính versioning và state/resource được khai báo đúng, plan có thể đề xuất bật lại versioning. Nhóm có thể review rồi apply.

Với script AWS CLI, chuỗi lệnh tạo ban đầu không tự phát hiện thay đổi xảy ra sau đó. Cần viết thêm bước đọc:

```bash
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
aws s3api get-bucket-encryption --bucket "$BUCKET_NAME"
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

Script hoặc người vận hành phải phân tích phản hồi, so sánh với giá trị mong muốn và quyết định có gọi lệnh sửa hay không. Nếu cần chạy định kỳ, nhóm phải quản lý thêm parser, quy tắc so sánh, xử lý trạng thái thiếu, lỗi quyền và thay đổi schema API.

Terraform cũng có giới hạn: nó chỉ quan sát tài nguyên trong phạm vi state/configuration, thuộc tính provider hỗ trợ và quyền đọc được cấp. Nó không tự kiểm kê mọi tài nguyên trong account. Cả hai cách đều cần xác định phạm vi quản lý và chủ sở hữu.

## 8. Xử lý lỗi một phần và phục hồi

Giả sử lệnh tạo bucket thành công nhưng bước cấu hình encryption thất bại do credential thiếu quyền.

Với chuỗi lệnh:

- Bucket đã tồn tại dù script kết thúc với mã lỗi.
- Người vận hành phải xác định bước cuối đã thành công.
- Script chạy lại phải nhận biết bucket thuộc đúng account, không tạo trùng và tiếp tục cấu hình còn thiếu.
- Nếu một thao tác ghi đè cấu hình khác, cần có bước kiểm tra trước và sau khi sửa.

Với Terraform:

- Provider và Terraform cập nhật state theo kết quả thao tác được ghi nhận.
- Lần plan tiếp theo đọc state và refresh tài nguyên để đánh giá phần đã hoàn tất.
- Công cụ có thể đề xuất tiếp tục tạo/cấu hình phần còn thiếu.
- Người vận hành vẫn phải kiểm tra plan, đặc biệt khi thao tác bị timeout hoặc API hoàn tất bất đồng bộ.

Không cách nào loại bỏ hoàn toàn lỗi một phần. Khác biệt là Terraform cung cấp mô hình state và kế hoạch để tiếp tục hội tụ; script cần tự xây dựng cơ chế lưu tiến độ và đối chiếu.

## 9. State và nguồn dữ liệu có thẩm quyền

Terraform dùng state để ánh xạ địa chỉ resource, như `aws_s3_bucket.artifacts`, với bucket thực tế. State hỗ trợ lập kế hoạch, theo dõi thuộc tính và quản lý vòng đời.

Chuỗi lệnh AWS CLI không tự có một state graph tương đương. Nếu tổ chức cần biết tài nguyên nào thuộc script nào, ai sở hữu và lần chạy trước đã làm gì, cần duy trì metadata hoặc inventory riêng, ví dụ:

- Resource ID và account/region.
- Repository và commit đã tạo tài nguyên.
- Owner và mục đích.
- Các bước đã hoàn tất và kết quả API.
- Thời điểm tạo, cập nhật và lần kiểm tra gần nhất.

Không nên để Terraform và script độc lập cùng quản lý một bucket. Hai hệ thống có thể ghi đè tags hoặc cấu hình của nhau, tạo drift liên tục và làm khó xác định nguồn có thẩm quyền. Nếu cần script thực hiện thao tác đặc biệt trên resource do Terraform quản lý, phải xác định ranh giới rõ, tránh sửa thuộc tính thuộc quyền quản lý của Terraform và cập nhật mã khi thay đổi cần được duy trì.

## 10. Review và kiểm soát thay đổi

Một lợi ích quan trọng của IaC khai báo là khả năng tạo plan trước khi thay đổi. Reviewer có thể xem resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa, sau đó phê duyệt đúng môi trường và state.

Với chuỗi lệnh, reviewer phải đọc toàn bộ script và hiểu:

- Lệnh nào tạo, sửa hoặc xóa tài nguyên.
- Các biến môi trường và giá trị đầu vào thực tế.
- Nhánh điều kiện có thể bỏ qua hoặc thay đổi bước nào.
- Script xử lý ra sao khi tài nguyên đã tồn tại.
- Có thao tác nào ghi đè cấu hình hiện tại không.
- Có cơ chế rollback hoặc phục hồi khi bước sau thất bại không.

Có thể bổ sung chế độ `--dry-run` hoặc lệnh chỉ đọc cho script, nhưng hiệu quả phụ thuộc vào cách triển khai. Một dry-run tự viết có thể không phản ánh chính xác tác động của API thật. Terraform plan cung cấp một mô hình kế hoạch nhất quán hơn cho các resource provider quản lý, nhưng vẫn cần review dữ liệu nhạy cảm và hiểu giới hạn của plan.

## 11. Khi nào nên chọn cách khai báo?

Cách khai báo thường phù hợp khi:

- Hạ tầng có vòng đời dài và được thay đổi nhiều lần.
- Có nhiều môi trường cần giữ cùng một chuẩn cấu hình.
- Nhiều resource có dependency rõ ràng.
- Cần review plan và phê duyệt trước khi apply.
- Cần phát hiện drift và duy trì trạng thái mong muốn.
- Nhiều thành viên hoặc pipeline cùng vận hành.
- Cần lưu state, lịch sử thay đổi và bằng chứng triển khai.

Ví dụ: mạng VPC, subnet, IAM role, database, cluster, load balancer, storage và các thành phần nền tảng dùng lâu dài.

## 12. Khi nào chuỗi lệnh mệnh lệnh phù hợp?

Chuỗi lệnh vẫn là lựa chọn hợp lý trong một số trường hợp:

- Bootstrap một backend hoặc danh tính triển khai trước khi IaC có thể quản lý chúng.
- Chẩn đoán, đọc trạng thái hoặc thu thập thông tin từ API.
- Thực hiện tác vụ vận hành tạm thời có phạm vi và phê duyệt rõ.
- Gọi một API hoặc tính năng chưa được provider hỗ trợ.
- Chạy migration hoặc thao tác chuyển đổi có trình tự đặc thù.
- Dọn dẹp dữ liệu kiểm thử hoặc tài nguyên tạm sau khi xác minh.

Với thao tác ghi lên tài nguyên do Terraform quản lý, cần đánh giá nguy cơ tạo drift. Nếu thay đổi cần tồn tại lâu dài, cập nhật cấu hình IaC và review thay đổi để mã tiếp tục là nguồn mô tả có thẩm quyền.

## 13. Cách kết hợp hai cách tiếp cận

Trong thực tế, một quy trình có thể dùng cả IaC khai báo và lệnh mệnh lệnh, nhưng phải xác định ranh giới:

1. Dùng script bootstrap để tạo danh tính hoặc backend cần thiết.
2. Dùng Terraform quản lý resource và cấu hình có vòng đời dài.
3. Dùng lệnh chỉ đọc để kiểm tra trạng thái, thu thập thông tin hoặc hỗ trợ chẩn đoán.
4. Nếu phải dùng lệnh ghi khẩn cấp, ghi nhận actor, thời điểm và tác động.
5. Đánh giá drift và cập nhật cấu hình IaC nếu thay đổi cần duy trì.
6. Tạo plan mới, review và apply qua quy trình chuẩn.

Nguyên tắc quan trọng là một tài nguyên hoặc một thuộc tính cần có nguồn quản lý rõ ràng. Không để script và Terraform cùng thay đổi một phần cấu hình mà không có hợp đồng ownership.

## 14. Các tiêu chí so sánh trước khi lựa chọn

Khi lựa chọn cách triển khai cho một tác vụ, hãy đánh giá:

| Câu hỏi | Nếu câu trả lời là có |
|---|---|
| Tài nguyên tồn tại lâu dài và sẽ được sửa nhiều lần? | Ưu tiên mô tả khai báo và quản lý state |
| Có nhiều tài nguyên phụ thuộc nhau? | Dùng dependency graph hoặc mô hình phụ thuộc có kiểm soát |
| Cần xem trước tác động và phê duyệt? | Chọn quy trình có plan/diff rõ ràng |
| Cần phát hiện drift định kỳ? | Dùng công cụ có khả năng đọc và đối chiếu trạng thái |
| Chỉ là một thao tác chẩn đoán hoặc truy vấn? | Lệnh mệnh lệnh có thể đơn giản và phù hợp |
| API/provider chưa hỗ trợ một thao tác đặc biệt? | Script có thể bổ sung, nhưng cần ranh giới ownership và audit |
| Script có thể chạy lại sau lỗi một phần? | Phải thiết kế idempotency, checkpoint và recovery trước |

Không nên chọn công cụ chỉ dựa trên số dòng mã. Cần cân nhắc tổng chi phí duy trì logic, xử lý lỗi, review, kiểm soát quyền và trách nhiệm vận hành.

## 15. Tình huống thực tế

Một nhóm platform cần tạo bucket lưu artifact cho production. Ban đầu, kỹ sư chạy bốn lệnh AWS CLI để tạo bucket, bật versioning, bật encryption và gắn tags. Cách này nhanh khi thử nghiệm lần đầu.

Vài tháng sau, nhóm có nhiều bucket ở dev, staging và production. Một bucket bị tắt versioning thủ công; một bucket khác thiếu tag owner; một lần chạy script thất bại sau bước tạo bucket. Nhóm phải đọc từng cấu hình, tìm log cũ và sửa script để nhận diện các trạng thái khác nhau.

Khi chuyển sang Terraform, nhóm mô tả bucket và các cấu hình phụ thuộc bằng resource, truyền giá trị theo môi trường, lưu state trong backend riêng và review plan trước apply. Một lần plan định kỳ có thể phát hiện versioning bị tắt hoặc tags khác cấu hình. Nhóm xem xét nguyên nhân, sau đó apply để đưa tài nguyên về trạng thái được duyệt.

Nhóm vẫn giữ AWS CLI cho các lệnh `get-*` phục vụ chẩn đoán và xác minh. Nếu phải thay đổi khẩn cấp bằng CLI, họ ghi nhận sự kiện và cập nhật IaC sau đó để tránh drift kéo dài.

## 16. Những sai lầm thường gặp

- **Cho rằng khai báo tự làm mọi thứ:** Terraform vẫn cần provider, quyền, state, review và apply.
- **Cho rằng chuỗi lệnh luôn không thể chạy lại:** script có thể idempotent nếu có kiểm tra và xử lý trạng thái rõ.
- **Bỏ qua trạng thái hiện tại:** lệnh tạo tài nguyên có thể thất bại hoặc tạo trùng khi chạy lại.
- **Không xử lý lỗi một phần:** script dừng giữa chừng nhưng không ghi nhận bước đã hoàn tất.
- **Để nhiều công cụ cùng sở hữu một resource:** Terraform và script có thể ghi đè cấu hình của nhau.
- **Tin rằng plan bao phủ mọi thứ:** plan chỉ phản ánh phạm vi state, cấu hình, provider và dữ liệu quan sát được.
- **Sửa bằng CLI nhưng không cập nhật IaC:** drift xuất hiện lại ở lần apply sau.
- **Dùng dry-run không đầy đủ:** kết quả mô phỏng không thể hiện tác động API thực tế.
- **Không lưu bằng chứng:** khó xác định ai đã thay đổi gì và dựa trên đầu vào nào.

## 17. Bài tập thực hành

Với mục tiêu tạo bucket artifact có versioning, encryption và tags, hãy thực hiện:

1. Viết cấu hình Terraform mô tả trạng thái mong muốn.
2. Viết chuỗi lệnh AWS CLI thực hiện cùng các thuộc tính.
3. Liệt kê dependency và thứ tự cần thiết trong từng cách.
4. Giả lập tình huống bucket đã tồn tại nhưng chưa bật encryption.
5. Giả lập lỗi sau khi bật versioning nhưng trước khi gắn tags.
6. Mô tả cách mỗi cách tiếp cận phát hiện và xử lý trạng thái một phần.
7. Thử thay đổi tags trực tiếp ngoài IaC và xác định cách phát hiện drift.
8. Đề xuất nguồn quản lý có thẩm quyền và quy trình review cho production.

Khi hoàn thành, so sánh không chỉ số lệnh hoặc số dòng mã mà cả khả năng chạy lại, phát hiện drift, phục hồi, review và bàn giao.

## 18. Những điểm cần ghi nhớ

- Mô tả khai báo nêu trạng thái mong muốn; chuỗi lệnh mệnh lệnh nêu từng thao tác.
- Với khai báo, công cụ có thể xây dựng dependency graph và tính toán hành động cần thiết từ cấu hình, state và trạng thái đọc được.
- Với chuỗi lệnh, người viết cần quản lý thứ tự, trạng thái hiện có, lỗi một phần, chạy lại và đối chiếu.
- Idempotency có thể được thiết kế trong cả hai cách, nhưng script phải tự triển khai nhiều cơ chế hơn.
- Plan hỗ trợ review thay đổi; script cần cung cấp cách preview và bằng chứng tương đương nếu cần.
- Terraform có state và refresh để hỗ trợ phát hiện drift trong phạm vi quản lý; CLI script cần tự đọc và so sánh.
- Không để nhiều công cụ cùng quản lý một resource hoặc thuộc tính mà không có ranh giới rõ.
- Lệnh mệnh lệnh phù hợp cho bootstrap, chẩn đoán và thao tác chuyên biệt; thay đổi lâu dài cần được phản ánh vào IaC.
- Kết hợp hai cách tiếp cận được, miễn là ownership, audit và nguồn cấu hình có thẩm quyền được xác định.

So sánh mô tả khai báo với chuỗi lệnh giúp chọn cách quản lý phù hợp cho từng mục tiêu hạ tầng. Khi tài nguyên có vòng đời dài, nhiều dependency và cần được duy trì nhất quán, mô tả trạng thái bằng IaC tạo cơ sở tốt cho review, đối chiếu và tái tạo. Chuỗi lệnh vẫn có chỗ đứng trong bootstrap và vận hành chuyên biệt, miễn là nhóm kiểm soát được trạng thái, khả năng chạy lại và ảnh hưởng lên tài nguyên đang được quản lý.
