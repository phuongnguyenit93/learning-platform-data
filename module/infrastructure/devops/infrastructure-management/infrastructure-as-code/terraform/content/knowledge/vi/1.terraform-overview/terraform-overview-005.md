# Luồng làm việc từ viết cấu hình đến plan, apply và quản lý thay đổi

Terraform biến mô tả hạ tầng thành những thay đổi có thể xem xét và thực thi lặp lại. Người vận hành khai báo trạng thái mong muốn bằng HCL, khởi tạo thư mục làm việc, kiểm tra cấu hình, tạo kế hoạch, xem xét kế hoạch rồi mới áp dụng. Sau khi triển khai, Terraform dùng state để liên hệ cấu hình với tài nguyên thực tế; backend và cơ chế khóa giúp nhiều người hoặc pipeline cùng làm việc an toàn hơn.

Quy trình này là nền tảng của việc quản lý hạ tầng bằng Terraform: provider kết nối với nền tảng đích, resource mô tả tài nguyên, module gom nhóm cấu hình có thể tái sử dụng, còn đồ thị phụ thuộc xác định thứ tự tạo và cập nhật. `plan` và `apply` tạo thành ranh giới kiểm soát quan trọng giữa ý định trong mã và thay đổi trên hệ thống thật.

## 1. Vòng đời của một thay đổi

Một thay đổi Terraform thường đi qua các bước sau:

| Giai đoạn | Việc thực hiện | Kết quả cần xem xét |
|---|---|---|
| Khai báo | Sửa file `.tf`, biến đầu vào và module | Cấu hình thể hiện trạng thái mong muốn |
| Khởi tạo | Chạy `terraform init` | Provider, module và backend được chuẩn bị |
| Kiểm tra | Chạy `terraform fmt` và `terraform validate` | HCL được định dạng và cấu hình hợp lệ về cấu trúc |
| Lập kế hoạch | Chạy `terraform plan` | Danh sách hành động Terraform dự định thực hiện |
| Phê duyệt | Đọc kỹ plan và xác nhận phạm vi | Người chịu trách nhiệm hiểu tác động trước khi triển khai |
| Áp dụng | Chạy `terraform apply` | Hạ tầng được điều chỉnh và state được cập nhật |
| Theo dõi | Kiểm tra kết quả, drift và các thay đổi tiếp theo | State và hạ tầng tiếp tục được quản lý nhất quán |

Với thay đổi nhỏ trên máy cá nhân, một người có thể thực hiện tuần tự. Trong nhóm hoặc môi trường production, các bước kiểm tra, xem xét và phê duyệt nên được thể hiện rõ trong pull request và pipeline CI/CD.

## 2. Viết cấu hình HCL

Terraform đọc các file `.tf` trong thư mục làm việc như một cấu hình thống nhất. Một cấu hình thường có các thành phần:

- `terraform`: khai báo phiên bản Terraform và các provider cần dùng.
- `provider`: cấu hình cách Terraform xác thực và kết nối tới nền tảng, chẳng hạn AWS, Azure hoặc một dịch vụ khác.
- `resource`: mô tả tài nguyên cần được tạo hoặc quản lý.
- `variable` và `output`: định nghĩa dữ liệu đầu vào và giá trị cần xuất ra.
- `module`: đóng gói cấu hình để tái sử dụng và chia hệ thống thành các phần có trách nhiệm rõ ràng.

Ví dụ tối giản dưới đây khai báo một bucket lưu trữ trên AWS:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type        = string
  description = "Vùng AWS triển khai tài nguyên"
}

variable "bucket_name" {
  type        = string
  description = "Tên bucket duy nhất trên AWS"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "assets" {
  bucket = var.bucket_name

  tags = {
    ManagedBy = "Terraform"
    Purpose   = "assets"
  }
}
```

Tên provider trong `required_providers` xác định nguồn plugin và ràng buộc phiên bản. Khối `provider` cung cấp cấu hình kết nối; thông tin xác thực nên được cấp qua cơ chế phù hợp của môi trường chạy, chẳng hạn biến môi trường hoặc danh tính workload, thay vì ghi khóa truy cập trực tiếp vào file `.tf`.

Resource có địa chỉ Terraform theo dạng `loại.tên`, ở ví dụ này là `aws_s3_bucket.assets`. Địa chỉ này được dùng trong tham chiếu giữa các phần cấu hình. Khi một resource tham chiếu thuộc tính của resource khác, Terraform có thể suy ra quan hệ phụ thuộc và sắp xếp thứ tự thực thi. Chỉ dùng `depends_on` khi có phụ thuộc thực sự mà Terraform không thể suy ra từ các tham chiếu dữ liệu.

Khi cấu hình lớn hơn, có thể chuyển nhóm resource liên quan vào module. Module giúp tái sử dụng quy ước, đầu vào và đầu ra; nó không loại bỏ nhu cầu đọc plan ở cấp cấu hình gốc, vì một thay đổi trong module vẫn có thể tác động tới nhiều tài nguyên.

## 3. Khởi tạo và kiểm tra cấu hình

Trong thư mục gốc của cấu hình, chạy:

```bash
terraform init
```

Lệnh này tải các provider cần thiết, lấy module được tham chiếu và khởi tạo backend đã khai báo. Với dự án dùng Git, nên commit `.terraform.lock.hcl` để nhóm chia sẻ lựa chọn phiên bản provider đã được giải quyết. Thư mục `.terraform/` là dữ liệu làm việc cục bộ và thường không được commit.

Sau khi khởi tạo, định dạng và kiểm tra cấu hình:

```bash
terraform fmt -recursive
terraform validate
```

`terraform fmt` chuẩn hóa cách trình bày HCL; `-check` có thể được dùng trong CI để báo lỗi khi file chưa được định dạng mà không tự sửa file:

```bash
terraform fmt -check -recursive
```

`terraform validate` kiểm tra tính hợp lệ của cấu hình, tham chiếu và kiểu dữ liệu trong phạm vi Terraform có thể xác minh. Lệnh này không chứng minh rằng tài khoản đích có đủ quyền, quota còn trống, tên tài nguyên hợp lệ trên nền tảng hay thao tác sẽ an toàn. Những điều đó cần được đánh giá thêm qua plan và môi trường triển khai.

Chỉ dùng `terraform init -upgrade` khi chủ động muốn cập nhật provider hoặc module theo các ràng buộc phiên bản. Sau khi nâng cấp, xem xét thay đổi trong `.terraform.lock.hcl`, chạy lại kiểm tra và đánh giá plan trước khi đưa thay đổi vào nhánh chính.

## 4. Tạo và đọc execution plan

Lệnh `terraform plan` so sánh cấu hình mong muốn với state và thông tin đọc được từ hạ tầng, sau đó tính toán những hành động cần thiết:

```bash
terraform plan
```

Các ký hiệu phổ biến trong plan:

| Ký hiệu | Ý nghĩa |
|---|---|
| `+` | Tạo tài nguyên |
| `-` | Xóa tài nguyên |
| `~` | Cập nhật tài nguyên tại chỗ |
| `-/+` | Xóa rồi tạo lại tài nguyên |
| `<=` | Đọc dữ liệu trong quá trình áp dụng |

Không nên chỉ nhìn dòng tổng kết số lượng tạo, cập nhật và xóa. Hãy xem từng resource, thuộc tính nào thay đổi, thay đổi có buộc thay thế tài nguyên hay không, và có ảnh hưởng tới dữ liệu hoặc dịch vụ đang chạy không. Một thay đổi nhỏ trong HCL có thể dẫn đến việc thay thế một tài nguyên quan trọng nếu thuộc tính đó không thể cập nhật tại chỗ.

Để lưu plan thành file phục vụ review và áp dụng đúng kế hoạch đã xem:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
```

File plan đã lưu là đầu vào cho `terraform apply change.tfplan`. File này có thể chứa dữ liệu nhạy cảm, kể cả giá trị được đánh dấu sensitive trong cấu hình; cần giới hạn quyền truy cập, thời gian lưu và nơi lưu trữ. Không đưa plan artifact công khai vào log hoặc kho mã nguồn.

Trong script CI, `-detailed-exitcode` giúp phân biệt trạng thái không có thay đổi, có thay đổi và lỗi:

```bash
terraform plan -detailed-exitcode
```

Mã thoát `0` nghĩa là không có thay đổi, `1` nghĩa là có lỗi, và `2` nghĩa là plan có thay đổi cần xem xét. Pipeline phải xử lý ba trạng thái này riêng biệt; không nên coi mọi mã khác `0` là cùng một loại lỗi.

### Đồ thị phụ thuộc

Terraform xây dựng đồ thị từ các tham chiếu giữa resource, data source và module. Ví dụ, nếu một resource dùng ID do resource khác xuất ra, Terraform biết resource cung cấp ID phải sẵn sàng trước. Đồ thị cho phép Terraform thực hiện các nhánh độc lập song song, đồng thời giữ đúng thứ tự ở những nơi có phụ thuộc.

Có thể xuất đồ thị để hỗ trợ phân tích:

```bash
terraform graph
```

Lệnh trả về biểu diễn DOT của đồ thị. Khi cần hình ảnh, có thể chuyển kết quả qua Graphviz. Đồ thị hữu ích khi tìm phụ thuộc vòng, hiểu vì sao một tài nguyên bị tạo lại hoặc xác định các thao tác có thể chạy song song. Không nên thêm `depends_on` tràn lan vì phụ thuộc thủ công quá rộng có thể làm giảm khả năng thực thi song song và khiến plan khó hiểu.

## 5. Review và áp dụng thay đổi

Trước khi apply, người review nên xác nhận:

1. Workspace, tài khoản, vùng và backend đang trỏ tới đúng môi trường.
2. Các resource được tạo, cập nhật hoặc xóa đúng với mục tiêu thay đổi.
3. Thay thế hoặc xóa tài nguyên đã được đánh giá về dữ liệu, thời gian gián đoạn và phụ thuộc.
4. Thay đổi quyền truy cập, mạng, mã hóa và các thiết lập bảo mật đã được xem xét.
5. Giá trị nhạy cảm không bị lộ trong nội dung review hoặc log.

Với plan tương tác, `terraform apply` tạo plan mới và yêu cầu xác nhận trước khi thực thi:

```bash
terraform apply
```

Trong quy trình đã review một plan được lưu, áp dụng chính file đó:

```bash
terraform apply change.tfplan
```

Khi truyền file plan đã lưu, Terraform thực thi các hành động trong plan đó mà không yêu cầu xác nhận tương tác lần nữa. Vì vậy, quyền phê duyệt phải được kiểm soát trước bước apply trong pipeline. Nếu state hoặc hạ tầng thay đổi khiến plan không còn phù hợp, Terraform có thể từ chối áp dụng; khi đó cần tạo plan mới và review lại.

Sau khi apply, đọc kết quả lệnh và kiểm tra hệ thống đích. Một lần apply thành công cho biết Terraform hoàn thành các thao tác mà provider báo cáo, nhưng không thay thế việc kiểm tra ứng dụng, kết nối, giám sát và tiêu chí vận hành của dịch vụ.

## 6. Quản lý state, backend và khóa

State ánh xạ địa chỉ resource trong cấu hình với định danh và thuộc tính của đối tượng thực tế. Terraform dùng state để biết resource nào đã được quản lý, phát hiện khác biệt và xác định các thao tác tiếp theo. State có thể chứa mật khẩu, ID nội bộ, địa chỉ mạng hoặc dữ liệu nhạy cảm khác; cần xem state là dữ liệu quan trọng cần bảo vệ.

Trong môi trường nhóm, nên dùng remote backend phù hợp để lưu state tập trung. Backend cần đáp ứng yêu cầu về quyền truy cập, mã hóa, sao lưu, lưu phiên bản và khả năng khóa state. Cấu hình backend thường được khởi tạo bằng `terraform init`; khi thay đổi backend, hãy đọc kỹ thông báo migrate hoặc reconfigure và xác nhận state được đặt ở đúng nơi.

Khóa state ngăn nhiều tiến trình cùng ghi state của một workspace vào cùng thời điểm. Khi một thao tác đang giữ khóa, tiến trình khác thường phải chờ hoặc kết thúc với thông báo khóa. Không xóa khóa thủ công chỉ để vượt qua lỗi; trước tiên xác minh tiến trình đang giữ khóa đã dừng và làm theo quy trình khôi phục của backend. Không phải backend nào cũng hỗ trợ locking, vì vậy cần kiểm tra đặc tính backend đang dùng.

Một số lệnh hỗ trợ quan sát state:

```bash
terraform state list
terraform state show aws_s3_bucket.assets
```

Các lệnh này giúp xem resource Terraform đang quản lý và thuộc tính của một địa chỉ cụ thể. Tránh sửa trực tiếp file state bằng trình soạn thảo. Với thao tác can thiệp state như di chuyển địa chỉ hoặc loại một resource khỏi quản lý, cần sao lưu, xác định chính xác workspace và thực hiện theo quy trình có review; thao tác sai có thể làm Terraform mất liên kết với tài nguyên thật.

## 7. Phát hiện và xử lý drift

Drift xảy ra khi hạ tầng thực tế thay đổi ngoài cấu hình và quy trình Terraform, chẳng hạn một người chỉnh tài nguyên trực tiếp trên console hoặc một hệ thống tự động thay đổi thuộc tính. Trong một lần plan thông thường, Terraform làm mới thông tin từ provider và so sánh với cấu hình để chỉ ra khác biệt.

Khi phát hiện drift, cần xác định thay đổi ngoài luồng có chủ ý hay không:

- Nếu thay đổi ngoài luồng không được phép và cấu hình vẫn là nguồn chuẩn, xem plan để Terraform đưa hạ tầng trở lại trạng thái mong muốn.
- Nếu thay đổi là quyết định mới cần giữ lại, cập nhật HCL tương ứng, tạo plan mới và review như một thay đổi bình thường.
- Nếu mục tiêu là cập nhật state phản ánh trạng thái thực tế mà không thay đổi hạ tầng, dùng chế độ refresh-only sau khi kiểm tra kỹ:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

`refresh-only` cập nhật state theo thông tin đọc từ hạ tầng; nó không thay thế việc cập nhật cấu hình để mô tả trạng thái mong muốn về lâu dài. Không nên tự động chấp nhận mọi drift mà chưa hiểu nguyên nhân, vì điều đó có thể hợp thức hóa một thay đổi ngoài quy trình hoặc che giấu sự cố bảo mật.

## 8. Đưa quy trình vào CI/CD

Một pipeline Terraform có kiểm soát thường tách bước lập kế hoạch và bước áp dụng:

1. Khi tạo pull request, pipeline kiểm tra định dạng, validate và tạo plan cho đúng workspace/môi trường.
2. Plan được lưu dưới dạng artifact có quyền truy cập giới hạn để người review kiểm tra tác động.
3. Người có thẩm quyền phê duyệt pull request hoặc bước triển khai theo quy định của nhóm.
4. Pipeline apply sử dụng plan đã được duyệt, với thông tin xác thực ngắn hạn và quyền tối thiểu cần thiết.
5. Kết quả triển khai được ghi nhận; lỗi được xử lý theo quy trình vận hành và không tự động bỏ qua trạng thái khóa hoặc lỗi state.

Pipeline cần bảo đảm plan và apply dùng cùng cấu hình, phiên bản Terraform, provider lock file, workspace và backend. Không chạy nhiều apply đồng thời trên cùng state. Có thể dùng cơ chế concurrency của hệ thống CI/CD kết hợp với khóa backend để giảm xung đột. Secret nên được cấp từ kho bí mật hoặc danh tính workload; không lưu trong biến HCL, file `.tfvars` được commit hay log build.

Các file thường được quản lý trong Git gồm `.tf`, file biến mẫu không chứa bí mật và `.terraform.lock.hcl`. Những dữ liệu như `.terraform/`, state cục bộ, file plan và file biến chứa bí mật cần được loại khỏi kho mã nguồn hoặc lưu trong nơi bảo vệ riêng theo chính sách của nhóm.

## 9. Ví dụ quy trình từ đầu đến cuối

Với cấu hình bucket ở phần trên, một lượt làm việc cơ bản có thể thực hiện như sau:

```bash
# 1. Khởi tạo provider và backend
terraform init

# 2. Chuẩn hóa và kiểm tra HCL
terraform fmt -recursive
terraform validate

# 3. Tạo plan để review
terraform plan -out=change.tfplan -var="aws_region=ap-southeast-1" -var="bucket_name=ten-bucket-duy-nhat"
terraform show change.tfplan

# 4. Sau khi plan được phê duyệt, áp dụng đúng plan đã review
terraform apply change.tfplan

# 5. Quan sát các resource Terraform đang quản lý
terraform state list
```

Các giá trị ví dụ cần được thay bằng vùng và tên hợp lệ của môi trường triển khai. Trong dự án thực tế, nên quản lý đầu vào qua file biến phù hợp hoặc hệ thống cấp biến của CI/CD; không đặt thông tin xác thực trong dòng lệnh vì tham số có thể xuất hiện trong lịch sử shell hoặc log tiến trình. File `change.tfplan` cũng cần được bảo vệ vì có thể chứa dữ liệu nhạy cảm.

Nếu thay đổi HCL sau khi tạo plan, hãy tạo lại plan và review phiên bản mới. Nếu có một lần apply khác hoặc thay đổi ngoài luồng tác động tới state, cũng cần đánh giá lại plan trước khi triển khai.

## 10. Lỗi thường gặp và thực hành tốt

| Tình huống | Cách xử lý |
|---|---|
| Provider hoặc module chưa được tải | Chạy `terraform init` trong đúng thư mục cấu hình và kiểm tra kết nối, nguồn cùng ràng buộc phiên bản |
| `terraform validate` báo thiếu biến hoặc tham chiếu | Kiểm tra khai báo biến, kiểu dữ liệu, tên resource và đầu vào của module |
| Plan đề xuất thay thế hoặc xóa tài nguyên | Xem thuộc tính gây thay đổi, tác động dữ liệu và phụ thuộc trước khi phê duyệt |
| State đang bị khóa | Xác minh tiến trình đang chạy và backend; chỉ xử lý khóa bị bỏ lại theo quy trình khôi phục |
| Plan không thể apply vì state đã thay đổi | Tạo plan mới, đọc lại khác biệt và xin phê duyệt lại nếu phạm vi thay đổi |
| Có drift giữa cấu hình và hạ tầng | Xác định nguồn gốc, quyết định trạng thái mong muốn rồi cập nhật HCL hoặc dùng refresh-only có kiểm soát |

Khi quản lý hạ tầng lâu dài, hãy giữ cấu hình trong version control, khóa phiên bản provider, review plan trước thay đổi có ảnh hưởng, bảo vệ state và plan artifact, dùng backend có khóa cho môi trường nhóm, và ghi nhận rõ ai được quyền apply. Khi cần hoàn tác, thường nên sửa hoặc revert cấu hình về trạng thái mong muốn trước đó rồi tạo plan mới để xem Terraform sẽ làm gì. Không dùng `terraform destroy` như một thao tác rollback chung, vì lệnh đó có thể xóa toàn bộ tài nguyên được quản lý trong phạm vi thực thi.

Quy trình `viết cấu hình → init và validate → plan → review → apply → theo dõi` giúp mỗi thay đổi hạ tầng có thể giải thích, kiểm tra và truy vết. Khi được kết hợp với state được bảo vệ, backend có khóa, kiểm soát phiên bản và CI/CD có phê duyệt, Terraform hỗ trợ triển khai hạ tầng nhất quán qua nhiều môi trường và giảm rủi ro từ các thay đổi thủ công.
