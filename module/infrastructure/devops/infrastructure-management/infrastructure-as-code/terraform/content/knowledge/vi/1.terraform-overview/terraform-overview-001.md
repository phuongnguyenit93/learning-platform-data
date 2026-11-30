# Terraform là gì và giải quyết bài toán quản lý hạ tầng như thế nào

## 1. Vì sao cần quản lý hạ tầng bằng mã nguồn?

Một hệ thống phần mềm thường cần nhiều thành phần hạ tầng cùng hoạt động: mạng, máy chủ, cơ sở dữ liệu, lưu trữ, quyền truy cập và các dịch vụ phụ trợ. Khi tạo những thành phần này bằng giao diện quản trị hoặc lệnh thủ công, nhóm vận hành phải ghi nhớ nhiều bước và tự bảo đảm mọi môi trường được cấu hình giống nhau.

Cách làm thủ công dễ phát sinh sai lệch. Một môi trường có thể thiếu quy tắc tường lửa, môi trường khác dùng cấu hình máy chủ khác phiên bản, hoặc một thay đổi được thực hiện trực tiếp trên hệ thống mà không được ghi lại. Khi cần tạo lại môi trường kiểm thử, mở rộng hệ thống hay điều tra sự cố, nhóm vận hành khó biết chính xác trạng thái hạ tầng được hình thành từ những thao tác nào.

Infrastructure as Code (IaC), hay quản lý hạ tầng bằng mã nguồn, giải quyết vấn đề này bằng cách mô tả hạ tầng trong các tệp có thể lưu trữ và quản lý phiên bản. Cấu hình trở thành một phần của quy trình phát triển: có thể xem lịch sử thay đổi, yêu cầu đánh giá trước khi áp dụng, tái sử dụng cho nhiều môi trường và tự động hóa việc triển khai.

IaC giúp nhóm vận hành:

- Tạo lại môi trường theo một cấu hình đã được kiểm soát.
- Giảm khác biệt giữa môi trường phát triển, kiểm thử và sản xuất.
- Xem trước tác động của thay đổi trước khi tác động đến hạ tầng thật.
- Theo dõi ai đã đề xuất và phê duyệt thay đổi thông qua hệ thống quản lý mã nguồn và CI/CD.
- Mở rộng hoặc thay thế tài nguyên theo quy trình có thể lặp lại.

IaC không tự động làm cho mọi thay đổi trở nên an toàn. Cấu hình sai vẫn có thể tạo ra hạ tầng sai hoặc xóa tài nguyên quan trọng. Giá trị của IaC đến từ việc kết hợp mô tả bằng mã với quy trình xem xét, kiểm thử, phân quyền và kiểm soát triển khai.

## 2. Terraform là gì?

Terraform là công cụ IaC của HashiCorp. Công cụ này đọc cấu hình mô tả trạng thái hạ tầng mong muốn, so sánh với trạng thái đã biết và với các tài nguyên thực tế mà provider có thể truy vấn, sau đó đề xuất những thao tác cần thực hiện để đưa hệ thống về trạng thái mong muốn.

Terraform sử dụng cách tiếp cận khai báo (declarative). Người viết cấu hình nêu rõ cần có những tài nguyên nào và các thuộc tính quan trọng của chúng. Terraform tính toán thứ tự thao tác để tạo, cập nhật hoặc xóa tài nguyên. Người dùng không cần tự viết toàn bộ chuỗi lệnh theo thứ tự thủ công cho từng lần triển khai.

Ví dụ, thay vì viết một quy trình riêng để tạo vùng lưu trữ, bật phiên bản hóa và gắn nhãn cho vùng lưu trữ đó, ta mô tả các tài nguyên và mối quan hệ của chúng trong cấu hình. Terraform xác định tài nguyên nào cần được tạo trước, tài nguyên nào phụ thuộc vào kết quả của tài nguyên khác và thay đổi nào cần thực hiện ở lần chạy hiện tại.

Terraform không gắn với riêng một nhà cung cấp đám mây. Provider mở rộng khả năng làm việc với API của nhiều nền tảng và dịch vụ, chẳng hạn AWS, Azure, Google Cloud, Kubernetes, GitHub hoặc các hệ thống có provider tương ứng. Vì vậy, cùng một quy trình Terraform có thể được dùng để quản lý nhiều lớp hạ tầng, tùy theo khả năng của từng provider.

Ở mức khái quát, Terraform gồm các phần sau:

1. **Terraform Core** đọc cấu hình, kiểm tra biểu thức, xây dựng đồ thị phụ thuộc, tạo kế hoạch và điều phối quá trình thực thi.
2. **Provider** là plugin giao tiếp với API của một nền tảng hoặc dịch vụ. Provider định nghĩa những loại tài nguyên và nguồn dữ liệu mà Terraform có thể sử dụng.
3. **Configuration** là tập hợp các tệp `.tf` mô tả tài nguyên, biến, đầu ra, module và các thiết lập khác.
4. **State** ghi nhận mối liên hệ giữa các đối tượng được khai báo trong cấu hình và tài nguyên mà Terraform quản lý.

Terraform quản lý vòng đời hạ tầng thông qua các thao tác có kế hoạch. Công cụ không thay thế hoàn toàn hệ thống giám sát, sao lưu, quản lý cấu hình bên trong máy chủ hay quy trình vận hành ứng dụng. Nó tập trung vào việc mô tả và điều phối các tài nguyên mà provider hỗ trợ.

## 3. HCL và cấu hình Terraform

Terraform thường sử dụng HashiCorp Configuration Language (HCL). HCL là ngôn ngữ cấu hình có cú pháp dễ đọc, hỗ trợ khối (block), thuộc tính (argument), biểu thức, biến, điều kiện, vòng lặp và tham chiếu giữa các giá trị.

Một khối thường có dạng:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  tags = {
    Name      = "artifacts"
    ManagedBy = "Terraform"
  }
}
```

Trong ví dụ này, `resource` là loại khối; `aws_s3_bucket` là loại tài nguyên do AWS provider cung cấp; `artifacts` là tên định danh cục bộ trong cấu hình. `bucket` và `tags` là các thuộc tính. Biểu thức `var.bucket_name` tham chiếu đến một biến đầu vào.

Terraform thường tự động nạp các tệp có phần mở rộng `.tf` trong cùng thư mục làm việc. Có thể chia cấu hình thành nhiều tệp như `providers.tf`, `variables.tf`, `main.tf` và `outputs.tf` để dễ đọc, nhưng Terraform xử lý chúng như một cấu hình thống nhất trong thư mục đó.

### Ví dụ: khai báo một bucket lưu trữ

Ví dụ dưới đây khai báo một bucket S3 và bật versioning. Cấu hình giả định thông tin xác thực AWS đã được cung cấp thông qua cơ chế phù hợp như hồ sơ CLI, biến môi trường hoặc danh tính workload của CI/CD. Tên bucket phải đáp ứng quy tắc đặt tên của S3 và chưa được tài khoản khác sử dụng.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "bucket_name" {
  type        = string
  description = "Tên duy nhất của bucket lưu trữ"
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  tags = {
    Name      = "artifacts"
    ManagedBy = "Terraform"
  }
}

resource "aws_s3_bucket_versioning" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

Để chạy ví dụ, có thể truyền tên bucket qua tệp biến riêng hoặc tham số dòng lệnh, chẳng hạn:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan -var="bucket_name=ten-bucket-duy-nhat-cua-ban" -out=tfplan
terraform apply tfplan
```

Đây là ví dụ tối giản để minh họa cấu trúc và quan hệ phụ thuộc. Khi dùng trong môi trường thật, cần bổ sung các thiết lập bảo mật và vận hành phù hợp, như chặn truy cập công khai, mã hóa, chính sách lưu trữ, giám sát và quy tắc sao lưu.

## 4. Những thành phần cơ bản của cấu hình

Các khối HCL có vai trò khác nhau trong việc mô tả hạ tầng:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `terraform` | Khai báo phiên bản Terraform, provider cần dùng và backend quản lý state | `required_version`, `required_providers` |
| `provider` | Cấu hình plugin kết nối với nền tảng hoặc dịch vụ | `provider "aws"` |
| `resource` | Khai báo một đối tượng mà Terraform quản lý vòng đời | `resource "aws_s3_bucket" "artifacts"` |
| `data` | Đọc thông tin về một đối tượng có sẵn mà cấu hình cần tham chiếu | `data "aws_caller_identity" "current"` |
| `variable` | Nhận giá trị đầu vào để tái sử dụng cấu hình | `variable "aws_region"` |
| `output` | Công bố giá trị đầu ra sau khi áp dụng cấu hình | `output "bucket_id"` |
| `locals` | Đặt tên cho biểu thức hoặc giá trị dùng lại bên trong module | `locals { common_tags = ... }` |
| `module` | Gọi một nhóm cấu hình Terraform có thể tái sử dụng | `module "network"` |

**Provider** quyết định Terraform có thể giao tiếp với hệ thống nào và hỗ trợ những loại tài nguyên nào. Khối `required_providers` xác định nguồn và ràng buộc phiên bản provider. Tệp `.terraform.lock.hcl` ghi lại phiên bản provider đã được chọn cùng thông tin kiểm tra, giúp các lần khởi tạo sau nhất quán hơn. Tệp khóa này thường cần được đưa vào hệ thống quản lý phiên bản.

**Resource** đại diện cho một đối tượng được quản lý, ví dụ mạng ảo, máy ảo, bucket, cơ sở dữ liệu hoặc bản ghi DNS. Địa chỉ như `aws_s3_bucket.artifacts` xác định resource trong cấu hình. Khi thuộc tính thay đổi, provider cho Terraform biết thay đổi đó có thể cập nhật tại chỗ hay cần thay thế tài nguyên.

**Data source** dùng để truy vấn thông tin. Nó hữu ích khi cấu hình cần biết ID của một mạng đã tồn tại, thông tin tài khoản hiện tại hoặc một hình ảnh máy ảo được công bố sẵn. Data source không có vai trò tạo và quản lý vòng đời đối tượng được truy vấn như resource.

**Module** đóng gói một nhóm tài nguyên và logic liên quan thành đơn vị có thể gọi lại. Một module thường nhận đầu vào qua biến và công bố kết quả qua output. Có thể tổ chức module cho mạng, cụm máy chủ, cơ sở dữ liệu hoặc một mẫu triển khai ứng dụng. Module giúp chuẩn hóa cách tạo hạ tầng, nhưng cần thiết kế giao diện đầu vào, đầu ra và phiên bản rõ ràng để tránh phụ thuộc khó kiểm soát.

## 5. Quy trình làm việc: init, plan và apply

Một vòng đời Terraform thường đi qua các bước sau:

1. **Viết cấu hình:** mô tả tài nguyên, thuộc tính, biến, module và các ràng buộc cần thiết trong tệp HCL.
2. **Khởi tạo thư mục:** chạy `terraform init` để tải provider, chuẩn bị module và kết nối backend đã khai báo. Khi thay đổi nguồn module hoặc cấu hình backend, có thể cần chạy lại lệnh này.
3. **Định dạng và kiểm tra:** chạy `terraform fmt` để chuẩn hóa định dạng và `terraform validate` để kiểm tra tính hợp lệ của cấu hình sau khi đã khởi tạo các dependency cần thiết.
4. **Lập kế hoạch:** chạy `terraform plan` để xem Terraform dự định tạo, cập nhật, thay thế hoặc xóa những tài nguyên nào.
5. **Đánh giá kế hoạch:** đọc kỹ các thay đổi, đặc biệt là thao tác thay thế hoặc xóa tài nguyên, thay đổi quyền truy cập, mạng và dữ liệu lưu trữ.
6. **Áp dụng:** chạy `terraform apply` sau khi kế hoạch được chấp thuận. Có thể lưu kế hoạch bằng `terraform plan -out=tfplan`, kiểm tra bằng `terraform show tfplan`, rồi áp dụng đúng tệp đã lưu bằng `terraform apply tfplan`.
7. **Theo dõi kết quả:** kiểm tra trạng thái tài nguyên, ứng dụng và hệ thống giám sát để xác nhận thay đổi đáp ứng mục tiêu.

`terraform init` chuẩn bị môi trường làm việc. `terraform plan` tính toán và trình bày các thay đổi dự kiến; bản thân lệnh plan không triển khai các thay đổi đó. `terraform apply` thực hiện các thao tác cần thiết theo kế hoạch. Với quy trình cần phê duyệt, việc lưu và áp dụng cùng một tệp kế hoạch giúp người phê duyệt xem xét đúng tập thay đổi sẽ được thực thi. Tệp kế hoạch có thể chứa dữ liệu nhạy cảm, vì vậy phải bảo vệ nó như một hiện vật triển khai.

Khi cần ngừng quản lý và xóa các tài nguyên thuộc cấu hình, `terraform destroy` tạo kế hoạch xóa rồi yêu cầu xác nhận trước khi thực hiện. Đây là thao tác có thể gây mất dịch vụ hoặc dữ liệu; cần kiểm tra kỹ phạm vi và chính sách sao lưu trước khi chạy.

## 6. Đồ thị phụ thuộc và thứ tự triển khai

Terraform xây dựng đồ thị phụ thuộc (dependency graph) từ các tham chiếu trong cấu hình. Nếu một resource sử dụng giá trị đầu ra của resource khác, Terraform hiểu rằng resource cung cấp giá trị phải sẵn sàng trước.

Trong ví dụ bucket ở trên, `aws_s3_bucket_versioning.artifacts` tham chiếu `aws_s3_bucket.artifacts.id`. Tham chiếu này tạo ra phụ thuộc ngầm: bucket phải được tạo trước khi Terraform cấu hình versioning cho bucket. Khi xóa, thứ tự thường được đảo lại để gỡ phần phụ thuộc trước.

Đồ thị giúp Terraform thực hiện song song các thao tác độc lập và sắp xếp các thao tác có quan hệ phụ thuộc. Nhờ đó, người viết cấu hình mô tả mối quan hệ giữa tài nguyên thay vì tự duy trì một danh sách lệnh tuyến tính.

Trong một số trường hợp, quan hệ phụ thuộc không thể hiện qua tham chiếu giá trị. Khi đó có thể dùng `depends_on` để khai báo phụ thuộc tường minh. Chỉ nên dùng khi có quan hệ thực sự cần thiết nhưng Terraform không thể suy ra từ cấu hình. Khai báo phụ thuộc quá rộng làm giảm khả năng chạy song song và khiến kế hoạch khó hiểu hơn.

Nếu các phụ thuộc tạo thành vòng lặp, Terraform không thể xác định thứ tự thực hiện và sẽ báo lỗi chu trình. Cần xem lại thiết kế tài nguyên, tách các bước hoặc điều chỉnh cách truyền thông tin để loại bỏ vòng lặp.

## 7. State: Terraform biết mình đang quản lý tài nguyên nào bằng cách nào?

State là dữ liệu quan trọng của Terraform. Nó lưu ánh xạ giữa địa chỉ resource trong cấu hình và định danh của đối tượng thực tế, cùng một số thông tin cần thiết để Terraform lập kế hoạch cho lần chạy tiếp theo. Ví dụ, state cho biết `aws_s3_bucket.artifacts` tương ứng với bucket có ID nào trên AWS.

Nếu không có state phù hợp, Terraform khó xác định chính xác tài nguyên nào thuộc quyền quản lý của cấu hình. Vì vậy, state không đơn thuần là tệp kết quả có thể tùy ý xóa hoặc tạo lại. Mất state có thể khiến việc quản lý tài nguyên hiện hữu trở nên phức tạp, thậm chí dẫn đến tạo trùng hoặc thao tác sai nếu không khôi phục và đối chiếu cẩn thận.

Mặc định, Terraform có thể lưu state cục bộ trong `terraform.tfstate`. Cách này phù hợp cho thử nghiệm cá nhân, nhưng không đáp ứng tốt nhu cầu cộng tác của một nhóm: nhiều người có thể làm việc với các bản state khác nhau, khó kiểm soát quyền truy cập và không có cơ chế khóa dùng chung đáng tin cậy.

Với môi trường dùng chung, nên cấu hình **remote backend** để lưu state ở nơi tập trung. Tùy backend, hệ thống có thể cung cấp mã hóa, phân quyền, lịch sử phiên bản, sao lưu và khóa state. Ví dụ về lựa chọn gồm HCP Terraform hoặc backend lưu trữ từ xa được Terraform hỗ trợ. Cần kiểm tra khả năng và cách cấu hình cụ thể của backend đang dùng.

### Bảo vệ state và khóa thao tác

State có thể chứa thông tin nhạy cảm được provider trả về, chẳng hạn thuộc tính cấu hình, thông tin kết nối hoặc giá trị bí mật. Đánh dấu một biến hay output là `sensitive` chủ yếu giúp hạn chế hiển thị giá trị trong đầu ra; điều đó không đồng nghĩa dữ liệu đã được mã hóa trong state hoặc tệp kế hoạch.

Các biện pháp bảo vệ cần có gồm:

- Lưu state ở backend có mã hóa khi lưu trữ và khi truyền, nếu backend hỗ trợ.
- Giới hạn quyền đọc và ghi state theo nguyên tắc đặc quyền tối thiểu. Quyền đọc state cũng cần được xem là quyền nhạy cảm.
- Bật lịch sử phiên bản hoặc cơ chế sao lưu để có thể phục hồi khi state bị hỏng hay ghi nhầm.
- Không commit `terraform.tfstate`, các bản sao state hoặc tệp kế hoạch vào kho mã nguồn công khai.
- Không ghi bí mật trực tiếp vào mã nguồn hoặc tệp biến được commit. Ưu tiên secret manager và cơ chế cấp danh tính ngắn hạn.
- Chỉ cho phép những pipeline hoặc người vận hành được ủy quyền thực hiện thao tác ghi state.

**State locking** ngăn hai tiến trình cùng lúc ghi vào một state dùng chung. Khi một thao tác cần khóa bắt đầu, backend hỗ trợ locking sẽ cấp khóa; tiến trình khác phải chờ hoặc dừng thay vì ghi đè thay đổi của tiến trình đang chạy. Khả năng khóa và cách triển khai phụ thuộc backend. Không nên tùy tiện dùng lệnh `force-unlock`: chỉ thực hiện sau khi đã xác minh tiến trình giữ khóa thực sự không còn hoạt động và đã hiểu rủi ro.

## 8. Phát hiện và xử lý drift

Drift là sự khác biệt giữa cấu hình mong muốn, state Terraform đang lưu và trạng thái thực tế của tài nguyên. Drift có thể xảy ra khi một người thay đổi tài nguyên trực tiếp trên giao diện đám mây, một hệ thống tự động khác cập nhật tài nguyên, hoặc một thuộc tính bị thay đổi ngoài quy trình Terraform.

Trong lần lập kế hoạch thông thường, Terraform có thể làm mới thông tin từ provider để đối chiếu tài nguyên thực tế với state và cấu hình. Nếu phát hiện khác biệt, `terraform plan` sẽ trình bày những thay đổi mà Terraform dự định thực hiện để đạt trạng thái mong muốn. Ví dụ, nếu ai đó thay đổi một thẻ quản lý ngoài Terraform, kế hoạch có thể đề xuất khôi phục giá trị được khai báo.

Khi phát hiện drift, nhóm vận hành cần xác định thay đổi bên ngoài có chủ đích hay là sai lệch ngoài quy trình:

- Nếu thay đổi bên ngoài là không mong muốn, cập nhật hạ tầng bằng một kế hoạch Terraform đã được xem xét để đưa tài nguyên về cấu hình chuẩn.
- Nếu thay đổi là quyết định hợp lệ, cập nhật mã nguồn để phản ánh trạng thái mong muốn mới, rồi lập kế hoạch và áp dụng theo quy trình bình thường.
- Nếu cần ghi nhận trạng thái thực tế vào state mà không thay đổi hạ tầng, có thể xem xét `terraform plan -refresh-only` và chỉ áp dụng sau khi hiểu rõ tác động. Thao tác này cập nhật nhận thức của Terraform về tài nguyên; nó không tự sửa cấu hình HCL.

Terraform không tự giám sát liên tục mọi tài nguyên. Muốn phát hiện drift thường xuyên, nhóm có thể lên lịch chạy plan trong CI/CD hoặc dùng dịch vụ quản lý Terraform có khả năng kiểm tra định kỳ. Kết quả cần được chuyển thành cảnh báo hoặc quy trình xử lý để sai lệch không bị bỏ qua.

## 9. Tổ chức module và môi trường

Khi số lượng tài nguyên tăng, đặt toàn bộ cấu hình trong một thư mục lớn sẽ khó bảo trì. Module giúp chia cấu hình thành các phần có trách nhiệm rõ ràng và tái sử dụng được. Chẳng hạn, module mạng có thể nhận CIDR, vùng triển khai và các tùy chọn subnet; module ứng dụng nhận thông tin mạng và cấu hình máy chủ; module cơ sở dữ liệu nhận thông số lưu trữ và quyền truy cập.

Một module tốt có giao diện đơn giản, tài liệu đầu vào và đầu ra rõ ràng, giá trị mặc định an toàn và không giả định quá nhiều về môi trường gọi nó. Khi dùng module từ registry hoặc kho mã nguồn khác, nên kiểm soát phiên bản để thay đổi của module không âm thầm làm thay đổi hạ tầng.

Các môi trường phát triển, kiểm thử và sản xuất có thể dùng chung module nhưng cần tách biệt dữ liệu và quyền triển khai. Có thể tổ chức bằng các thư mục cấu hình gốc riêng, backend key riêng, tài khoản hoặc subscription riêng và quyền truy cập tương ứng. Terraform workspaces cung cấp nhiều state cho cùng một cấu hình, nhưng workspace không phải ranh giới bảo mật. Với môi trường có mức độ quan trọng hoặc quyền truy cập khác nhau, nên thiết kế sự cô lập ở backend và nền tảng hạ tầng thay vì dựa vào workspace đơn lẻ.

## 10. Kiểm thử và tích hợp CI/CD

Kiểm thử cấu hình Terraform cần diễn ra trước khi thay đổi được áp dụng lên môi trường dùng chung. Một pipeline có thể kiểm tra định dạng, cú pháp, tính hợp lệ, kết quả plan và các chính sách bảo mật. Với phiên bản Terraform hỗ trợ, `terraform test` có thể chạy các bài kiểm thử được mô tả trong tệp `.tftest.hcl`; cần thiết kế test và môi trường thực thi phù hợp vì một số bài kiểm thử có thể tạo tài nguyên thật.

Một quy trình CI/CD thường được tổ chức như sau:

1. Khi tạo pull request, pipeline kiểm tra định dạng bằng `terraform fmt -check`, khởi tạo dependency, chạy `terraform validate` và các kiểm tra tĩnh hoặc kiểm tra chính sách của nhóm.
2. Pipeline tạo `terraform plan` cho môi trường mục tiêu. Kết quả plan được lưu để người đánh giá xem các thao tác tạo, cập nhật, thay thế và xóa.
3. Người có thẩm quyền xem xét thay đổi, xác nhận phạm vi tác động và phê duyệt pull request hoặc bước triển khai theo chính sách.
4. Sau khi thay đổi được hợp nhất, pipeline triển khai dùng đúng cấu hình, phiên bản provider và kế hoạch đã được phê duyệt theo quy trình của nhóm. Với quy trình dùng saved plan, cần bảo đảm pipeline áp dụng đúng tệp plan đã được kiểm tra.
5. Pipeline hoặc lịch kiểm tra định kỳ có thể chạy plan để phát hiện drift và thông báo khi trạng thái thực tế thay đổi ngoài dự kiến.

Để pipeline an toàn, nên cấp quyền theo môi trường và theo tác vụ, ưu tiên danh tính workload hoặc thông tin xác thực ngắn hạn thay cho khóa dài hạn. State backend phải có phân quyền và locking phù hợp. Tệp plan, log và artifact có thể chứa dữ liệu nhạy cảm nên cần giới hạn người truy cập và thời gian lưu giữ. Những thay đổi có khả năng gây gián đoạn hoặc xóa dữ liệu nên có bước phê duyệt bổ sung và kế hoạch khôi phục.

## 11. Thực hành tốt và giới hạn cần hiểu

Khi xây dựng quy trình Terraform, nên áp dụng một số nguyên tắc sau:

- Lưu cấu hình trong hệ thống quản lý phiên bản và yêu cầu review cho thay đổi hạ tầng quan trọng.
- Khai báo ràng buộc phiên bản Terraform và provider phù hợp; commit `.terraform.lock.hcl` để giữ lựa chọn provider nhất quán.
- Tách cấu hình, biến và module theo trách nhiệm; đặt tên resource, biến và output có ý nghĩa.
- Dùng `terraform plan` để xem xét thay đổi trước khi apply, đặc biệt với tài nguyên có dữ liệu hoặc ảnh hưởng mạng và quyền truy cập.
- Quản lý state bằng backend phù hợp, khóa thao tác, phân quyền tối thiểu và sao lưu có thể phục hồi.
- Không dùng cùng một state cho các nhóm môi trường cần quyền truy cập hoặc vòng đời triển khai độc lập.
- Hạn chế thay đổi tài nguyên trực tiếp ngoài Terraform. Khi buộc phải thay đổi khẩn cấp, cần ghi nhận và đồng bộ lại mã nguồn, state theo quy trình.
- Tránh dùng `-target` như cách triển khai thông thường vì có thể bỏ qua một phần quan hệ phụ thuộc và tạo trạng thái khó hiểu.
- Không chỉnh sửa thủ công state trừ khi có quy trình phục hồi chuyên biệt và người thực hiện hiểu rõ cấu trúc của nó.

Terraform cũng có giới hạn. Kết quả phụ thuộc vào chất lượng provider, API của nền tảng và trạng thái tài nguyên tại thời điểm lập kế hoạch. Một kế hoạch hợp lệ không bảo đảm dịch vụ ứng dụng sẽ hoạt động đúng sau triển khai; vẫn cần kiểm thử tích hợp, giám sát và xác minh ở cấp hệ thống. Những thay đổi ngoài Terraform có thể tạo drift, còn một số thuộc tính khi thay đổi buộc provider phải thay thế tài nguyên. Vì vậy, người vận hành cần hiểu ý nghĩa của từng thay đổi trong plan và tác động lên dữ liệu, khả năng sẵn sàng cũng như chi phí.

## 12. Kết luận

Terraform biến mô tả hạ tầng thành cấu hình có thể đọc, quản lý phiên bản, xem xét và triển khai lặp lại. HCL mô tả trạng thái mong muốn; provider kết nối Terraform với nền tảng; resource và module tổ chức các thành phần hạ tầng; dependency graph xác định thứ tự thao tác; plan cho biết thay đổi dự kiến; apply thực hiện thay đổi; state giúp Terraform theo dõi các tài nguyên đang quản lý.

Để sử dụng Terraform trong nhóm một cách có kiểm soát, cần bảo vệ state, dùng backend và khóa phù hợp, phát hiện drift, kiểm thử cấu hình và tích hợp bước plan, review, apply vào CI/CD. Khi những thành phần này được tổ chức thành một quy trình nhất quán, hạ tầng có thể được tạo lại, thay đổi và kiểm toán với mức độ tin cậy cao hơn.
