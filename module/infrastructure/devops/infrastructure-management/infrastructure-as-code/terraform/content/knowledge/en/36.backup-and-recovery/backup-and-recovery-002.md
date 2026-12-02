# Thiết lập sao lưu và versioning cho backend chứa state

## Vai trò của state và lý do phải bảo vệ

Terraform state là bản ghi ánh xạ giữa các địa chỉ resource trong cấu hình và những đối tượng thực tế do provider quản lý. State còn lưu metadata cần cho các lần refresh, plan và apply tiếp theo, cùng nhiều giá trị thuộc tính do provider trả về. Vì vậy, state là dữ liệu vận hành quan trọng: nếu mất hoặc khôi phục nhầm phiên bản, Terraform có thể không nhận diện đúng hạ tầng hiện có, đề xuất tạo lại resource, bỏ sót thay đổi hoặc thực hiện thao tác không mong muốn.

State cũng có thể chứa dữ liệu nhạy cảm như mật khẩu, token, private key, connection string và giá trị đầu vào được đánh dấu `sensitive`. Thuộc tính `sensitive` chủ yếu kiểm soát cách Terraform hiển thị dữ liệu ở đầu ra; nó không bảo đảm giá trị bị loại khỏi state. Cần bảo vệ state như một kho bí mật và một bản ghi quan trọng của hạ tầng.

Khi dùng remote backend, state được lưu ở dịch vụ lưu trữ từ xa thay vì chỉ nằm trong thư mục làm việc của người chạy Terraform. Remote backend giúp nhiều thành viên và pipeline dùng chung state, đồng thời có thể cung cấp khóa trạng thái. Tuy nhiên, remote backend tự nó không đồng nghĩa đã có chiến lược sao lưu. Người vận hành vẫn phải cấu hình versioning hoặc snapshot ở tầng lưu trữ, kiểm soát quyền truy cập và thử quy trình khôi phục.

## Phân biệt backup, versioning và state locking

Ba cơ chế này giải quyết những vấn đề liên quan nhưng khác nhau:

| Cơ chế | Mục đích | Điều cơ chế đó không tự giải quyết |
|---|---|---|
| Backup hoặc snapshot | Giữ một bản sao có thể khôi phục tại một thời điểm xác định | Không tự ngăn hai pipeline ghi state đồng thời |
| Object versioning | Giữ các phiên bản trước của object khi object bị ghi đè hoặc xóa | Không bảo đảm phiên bản cũ được giữ vô thời hạn hoặc nằm ngoài tài khoản gặp sự cố |
| State locking | Ngăn nhiều thao tác Terraform ghi cùng state đồng thời | Không khôi phục được state bị xóa, ghi sai hoặc bị hỏng |

Versioning là lớp bảo vệ rất hữu ích cho state vì mỗi lần Terraform cập nhật object, dịch vụ lưu trữ có thể giữ lại phiên bản trước. Khi thao tác nhầm hoặc một lần apply ghi state không như dự kiến, người vận hành có thể tìm lại phiên bản trước để điều tra và khôi phục.

Versioning không thay thế backup độc lập. Nếu một tài khoản bị xâm nhập, kẻ tấn công có thể thay đổi chính sách lưu trữ hoặc xóa các phiên bản cũ nếu có đủ quyền. Vì vậy, hệ thống quan trọng nên cân nhắc sao chép bản backup sang tài khoản hoặc dự án riêng, giữ thời hạn lưu trữ phù hợp và hạn chế quyền xóa bản sao.

State locking cũng cần được bật khi backend hỗ trợ. Khóa giúp tránh hai tiến trình `terraform apply` cùng cập nhật một state. Khóa không phải bản sao dự phòng và không thể hoàn tác một thay đổi sai đã được ghi thành công.

## Thiết kế nơi lưu state

Một backend lưu state nên đáp ứng các yêu cầu sau:

- **Lưu trữ từ xa ổn định:** chọn dịch vụ object storage hoặc backend được Terraform hỗ trợ, có độ bền và khả năng phục hồi phù hợp.
- **Mã hóa:** bảo vệ dữ liệu khi truyền qua mạng và khi lưu trên thiết bị lưu trữ. Với dữ liệu quan trọng, cân nhắc khóa mã hóa do tổ chức quản lý.
- **Phân quyền tối thiểu:** chỉ cấp quyền đọc, ghi, liệt kê hoặc quản lý phiên bản cho những vai trò thực sự cần thiết. Quyền quản trị bucket/container nên tách khỏi quyền chạy pipeline.
- **Versioning và retention:** bật lưu phiên bản trước khi phụ thuộc vào backend; xác định thời gian giữ phiên bản cũ và kiểm soát chính sách xóa.
- **Khóa trạng thái:** dùng cơ chế locking của backend để điều phối các thao tác ghi.
- **Phân tách môi trường:** đặt state của production, staging và development ở các key, container hoặc vùng quyền riêng biệt.
- **Theo dõi và kiểm thử:** ghi nhận thao tác truy cập, thay đổi chính sách và xóa phiên bản; định kỳ diễn tập khôi phục.

Không lưu state trong Git, thư mục chia sẻ công khai hoặc artifact pipeline có quyền truy cập rộng. Cũng không nên dùng cùng một key cho nhiều root module độc lập. Ví dụ, các state có thể được phân tách bằng đường dẫn như `prod/network/terraform.tfstate`, `prod/app/terraform.tfstate` và `staging/network/terraform.tfstate`. Cấu trúc key cần nhất quán với ranh giới quyền truy cập và trách nhiệm vận hành.

## Bật versioning cho Amazon S3

Với S3 backend, versioning được cấu hình trên bucket lưu state. Phần tạo bucket và bảo vệ bucket nên được triển khai trước bằng một cấu hình bootstrap hoặc quy trình quản trị riêng. Không nên để chính state cần bảo vệ phụ thuộc hoàn toàn vào bucket được tạo và quản lý bởi cùng state đó; nếu backend biến mất, Terraform có thể mất nơi lưu bản ghi để khôi phục chính backend.

Ví dụ dưới đây minh họa một số thiết lập cơ bản trong cấu hình bootstrap:

```hcl
resource "aws_s3_bucket" "terraform_state" {
  bucket = var.state_bucket_name
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.state_kms_key_arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Trong ví dụ:

- `aws_s3_bucket_versioning` bật versioning cho object trong bucket. Nên bật trước khi Terraform bắt đầu lưu state ở đó để các lần ghi tiếp theo có lịch sử phiên bản.
- Cấu hình mã hóa dùng AWS KMS để mã hóa object ở phía máy chủ. Danh tính chạy Terraform cần được cấp quyền sử dụng khóa KMS phù hợp.
- `aws_s3_bucket_public_access_block` chặn các cấu hình có thể làm bucket hoặc object bị công khai ngoài ý muốn.
- Tên bucket phải duy nhất theo quy tắc của S3; giá trị thực tế nên được quản lý trong cấu hình bootstrap và quy trình quản trị của tổ chức.

Đây là phần cấu hình nền tảng, chưa phải toàn bộ chính sách bảo vệ bucket. Trong môi trường production, cần bổ sung bucket policy giới hạn principal và prefix, yêu cầu mã hóa khi upload nếu phù hợp, audit log, cảnh báo thay đổi chính sách và lifecycle cho phiên bản cũ. Cần kiểm tra quyền xóa phiên bản vì quyền này có thể phá hủy khả năng khôi phục.

Sau khi bucket đã sẵn sàng, root module có thể khai báo S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state-prod"
    key          = "prod/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/example"
    use_lockfile = true
  }
}
```

`use_lockfile = true` sử dụng cơ chế lock file của S3 backend ở các phiên bản Terraform hỗ trợ thuộc tính này. Hãy kiểm tra phiên bản Terraform được pin trong môi trường triển khai và tài liệu backend tương ứng trước khi áp dụng. Nếu tổ chức đang dùng một cơ chế locking khác được hỗ trợ bởi phiên bản cũ, cần thống nhất cách cấu hình và kế hoạch chuyển đổi thay vì bật nhiều cơ chế không cần thiết.

Backend block được xử lý khi chạy `terraform init`. Không thể tham chiếu biến Terraform, output hoặc resource như `aws_s3_bucket.terraform_state.id` bên trong backend block. Vì vậy, bucket và khóa mã hóa phải được tạo sẵn; các giá trị backend thường được truyền bằng cấu hình tĩnh hoặc partial backend configuration. Không đặt access key hay secret key trực tiếp trong file backend được commit vào repository. Hãy dùng role, profile, biến môi trường hoặc cơ chế xác thực của runner.

Nếu bucket đã chứa state và trước đó versioning chưa được bật, bật versioning sẽ bảo vệ các lần ghi tiếp theo. Nó không tạo lại lịch sử cho những phiên bản đã bị ghi đè trước thời điểm bật. Có thể cần một bản backup riêng trước khi thay đổi backend hoặc chính sách lưu trữ.

## Versioning trên các backend khác

Cùng nguyên tắc bảo vệ có thể áp dụng với các backend object storage khác:

| Backend | Cơ chế lưu phiên bản cần xem xét | Cơ chế đồng bộ ghi |
|---|---|---|
| Amazon S3 | S3 Bucket Versioning, lifecycle cho noncurrent versions, mã hóa KMS | S3 lock file hoặc cơ chế được backend và phiên bản Terraform hỗ trợ |
| Google Cloud Storage | Object Versioning, retention policy và IAM | Cơ chế locking do GCS backend cung cấp |
| Azure Blob Storage | Blob versioning, soft delete và chính sách retention | Blob lease locking của Azure backend |

Tên tính năng và cách bật phụ thuộc cấu hình tài khoản, loại storage account/bucket và phiên bản dịch vụ. Hãy kiểm tra chính sách versioning ở tầng lưu trữ, không giả định chỉ khai báo backend trong Terraform là đã bật được lịch sử object. Với GCS hoặc Azure, cũng cần bảo đảm tài khoản dịch vụ hoặc danh tính workload có đúng quyền đọc/ghi state và sử dụng cơ chế khóa.

## Thiết lập retention và bản sao dự phòng

Versioning có thể làm tăng dung lượng lưu trữ vì mỗi lần state thay đổi, một phiên bản mới được giữ lại. Cần chọn retention phù hợp với tần suất apply, mức độ quan trọng của môi trường và thời gian có thể phát hiện sự cố.

Khi thiết kế lifecycle:

1. Giữ đủ số ngày hoặc số phiên bản để bao phủ chu kỳ phát hiện lỗi và xử lý sự cố.
2. Chỉ xóa noncurrent versions sau thời hạn đã được phê duyệt.
3. Xem xét giữ phiên bản lâu hơn cho production hoặc các hệ thống có yêu cầu kiểm toán.
4. Theo dõi dung lượng và chi phí của phiên bản cũ.
5. Hạn chế quyền sửa hoặc xóa lifecycle policy đối với danh tính pipeline thông thường.

Không nên đặt retention quá ngắn chỉ để giảm chi phí. Nếu sự cố chỉ được phát hiện sau vài tuần, một chính sách xóa phiên bản cũ sau vài ngày sẽ làm mất lựa chọn khôi phục. Ngược lại, giữ mọi phiên bản mãi mãi có thể gây chi phí tăng và làm lộ dữ liệu nhạy cảm tồn tại lâu hơn. Chính sách cần cân bằng khả năng phục hồi, yêu cầu kiểm toán, chi phí và vòng đời dữ liệu.

Với hệ thống có yêu cầu khôi phục sau sự cố vùng hoặc tài khoản, hãy cân nhắc replication hoặc backup sang tài khoản/dự án riêng. Bản sao nên có quyền quản trị tách biệt, mã hóa riêng và cơ chế ngăn xóa ngoài ý muốn. Replication không phải lúc nào cũng tương đương một bản backup bất biến: một thao tác xóa hoặc ghi sai có thể được sao chép tùy cấu hình. Cần hiểu rõ hành vi replication và retention trước khi coi đó là bản dự phòng độc lập.

## Di chuyển state sang remote backend

Khi chuyển từ local state sang remote backend hoặc đổi vị trí backend, cần chuẩn bị kế hoạch di chuyển và bản backup trước khi chạy lệnh. Một quy trình thông thường gồm:

1. Dừng các pipeline và thao tác Terraform đang có thể ghi state.
2. Xác nhận đúng workspace, đúng root module và đúng state hiện tại.
3. Tạo một bản sao lưu được mã hóa, giới hạn quyền truy cập.
4. Tạo bucket/container, bật versioning, mã hóa, phân quyền và locking.
5. Khai báo backend mới trong root module.
6. Chạy `terraform init -migrate-state` để Terraform hướng dẫn di chuyển state hiện tại sang backend mới.
7. Kiểm tra thông báo di chuyển, xác nhận state đã xuất hiện ở key đích và chạy `terraform plan` để xem Terraform có nhận diện đúng các resource hiện hữu hay không.
8. Chỉ mở lại pipeline sau khi xác nhận backend, workspace, state và quyền truy cập đều chính xác.

`terraform init -migrate-state` yêu cầu Terraform chuyển state hiện có sang backend mới khi cấu hình backend thay đổi. `terraform init -reconfigure` có mục đích cấu hình lại backend mà không tự thực hiện cùng quy trình di chuyển state. Không dùng hai lựa chọn này như thể chúng có cùng ý nghĩa. Nếu chưa rõ state hiện nằm ở đâu hoặc backend đích đã có dữ liệu, hãy dừng để điều tra trước khi khởi tạo.

## Quy trình khôi phục từ phiên bản cũ

Khi phát hiện state có dấu hiệu sai, không vội chép một phiên bản cũ đè lên object hiện tại. Một state cũ có thể không phản ánh những thay đổi hạ tầng đã diễn ra sau thời điểm backup. Khôi phục sai phiên bản có thể khiến Terraform quản lý nhầm resource hoặc đề xuất tạo lại/xóa đối tượng đang chạy.

Quy trình khôi phục có kiểm soát:

1. **Đóng băng thao tác ghi:** tạm dừng pipeline và yêu cầu các thành viên không chạy apply hoặc state command trên backend bị ảnh hưởng.
2. **Xác định đúng state:** kiểm tra account/project, bucket/container, object key, workspace và root module. Không chọn phiên bản chỉ dựa trên tên file.
3. **Tìm thời điểm sự cố:** đối chiếu thời gian apply, log pipeline, audit log và lịch sử phiên bản object để xác định phiên bản ngay trước thay đổi gây lỗi.
4. **Sao lưu hiện trạng:** lưu phiên bản state hiện tại và metadata liên quan trước khi khôi phục để có thể quay lại nếu đánh giá sai.
5. **Kiểm tra phiên bản dự kiến:** xác nhận phiên bản cũ thuộc đúng state, đúng môi trường và phù hợp với hạ tầng hiện tại. Nếu có thể, khôi phục vào bản sao thử nghiệm hoặc môi trường cô lập trước.
6. **Khôi phục theo cơ chế backend:** dùng chức năng khôi phục/copy phiên bản của dịch vụ lưu trữ hoặc quy trình state recovery đã được phê duyệt. Bảo đảm thao tác được thực hiện khi không có writer khác.
7. **Kiểm tra bằng plan:** sau khi khôi phục, chạy `terraform plan` với đúng backend và workspace. Đọc kỹ các thay đổi dự kiến, so sánh với tài nguyên thực tế và xử lý sai lệch trước khi apply.
8. **Mở lại ghi có kiểm soát:** chỉ cho phép pipeline tiếp tục sau khi người phụ trách xác nhận state đúng và khóa hoạt động bình thường.

Terraform kiểm tra lineage và serial khi nhận state bằng các thao tác như `terraform state push`, nhằm ngăn một state cũ ghi đè state mới hơn ngoài ý muốn. Không bỏ qua các kiểm tra đó bằng tùy chọn ép buộc chỉ để làm lệnh thành công. `terraform state push -force` có thể vượt qua một số bảo vệ quan trọng và gây mất dữ liệu state; chỉ cân nhắc trong quy trình khôi phục đã được đánh giá, có bản backup và người chịu trách nhiệm phê duyệt.

Nếu object hiện tại bị xóa trong bucket có versioning, dịch vụ lưu trữ có thể tạo delete marker thay vì xóa ngay các phiên bản cũ. Người vận hành cần hiểu cách liệt kê và phục hồi phiên bản theo backend đang dùng. Với Azure Blob, soft delete và versioning có thể cung cấp các bước phục hồi khác; với GCS, thao tác phụ thuộc Object Versioning và retention. Luôn thử quy trình trên môi trường kiểm thử vì thao tác khôi phục ở tầng storage có thể khác nhau giữa các dịch vụ.

## Kiểm tra định kỳ và diễn tập

Một chính sách backup chỉ đáng tin khi có thể khôi phục được. Định kỳ kiểm tra:

- Versioning đang ở trạng thái Enabled và không bị thay đổi ngoài ý muốn.
- Các phiên bản cũ còn tồn tại trong khoảng retention đã cam kết.
- Mã hóa đang hoạt động và khóa KMS/key vault chưa bị vô hiệu hóa hoặc mất quyền sử dụng.
- Danh tính pipeline chỉ có quyền cần thiết; quyền xóa phiên bản và sửa retention được kiểm soát riêng.
- State locking hoạt động khi có thao tác đồng thời.
- Log audit có thể truy vết ai đã đọc, ghi, xóa hoặc thay đổi chính sách lưu trữ.
- Bản backup ngoài tài khoản hoặc vùng chính có thể truy cập khi cần.
- Người trực vận hành biết key, workspace, tài khoản và quy trình khôi phục tương ứng.

Có thể diễn tập bằng một state thử nghiệm trong bucket hoặc container riêng: tạo một số thay đổi có kiểm soát, xác nhận version mới xuất hiện, chọn một phiên bản trước đó và phục hồi sang key thử nghiệm. Sau đó khởi tạo một root module kiểm thử với state phục hồi và chạy plan để kiểm tra khả năng đọc state. Không diễn tập bằng cách ghi đè state production.

## Checklist trước khi đưa backend vào sử dụng

| Câu hỏi | Tiêu chí đạt |
|---|---|
| Backend đã được tạo độc lập chưa? | Có quy trình bootstrap và chủ sở hữu rõ ràng |
| Versioning đã bật chưa? | Có thể xem các phiên bản object trước |
| Mã hóa đã bật chưa? | Dữ liệu được mã hóa khi truyền và khi lưu |
| Quyền truy cập đã giới hạn chưa? | Pipeline và quản trị viên có quyền riêng phù hợp |
| Locking đã hoạt động chưa? | Không có hai writer đồng thời trên cùng state |
| Retention đã được xác định chưa? | Thời hạn giữ phiên bản đáp ứng mục tiêu phục hồi |
| Có bản sao độc lập chưa? | Có phương án phục hồi khi bucket/tài khoản chính gặp sự cố |
| Đã thử khôi phục chưa? | Có bằng chứng diễn tập thành công và hướng dẫn cập nhật |

## Tự kiểm tra

1. Vì sao bật versioning trên bucket chưa đủ để xem backend state đã được backup hoàn chỉnh?
2. Nếu một pipeline ghi nhầm state, cần kiểm tra những thông tin nào trước khi chọn phiên bản cũ?
3. State locking giải quyết vấn đề gì và vì sao nó không thay thế versioning?
4. Vì sao nên tạo bucket backend bằng một quy trình bootstrap độc lập?
5. Trước khi khôi phục state production, vì sao cần dừng các writer và chạy plan để kiểm tra?

Người học hoàn thành bài này khi có thể thiết kế backend state với versioning, mã hóa, phân quyền và locking; giải thích được giới hạn của từng cơ chế; đồng thời thực hiện một quy trình backup và khôi phục có kiểm soát mà không làm mất dấu quan hệ giữa state và hạ tầng thực tế.
