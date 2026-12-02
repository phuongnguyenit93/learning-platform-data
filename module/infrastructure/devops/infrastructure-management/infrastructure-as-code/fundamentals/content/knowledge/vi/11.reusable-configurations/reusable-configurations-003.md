# Thiết kế đầu vào và đầu ra rõ ràng cho thành phần

Infrastructure as Code (IaC) thường được chia thành các thành phần có thể tái sử dụng, chẳng hạn module mạng, module máy ứng dụng hoặc module cơ sở dữ liệu. Một thành phần chỉ thực sự dễ tái sử dụng khi người gọi hiểu rõ cần cung cấp dữ liệu gì, thành phần sẽ làm gì và những kết quả nào có thể sử dụng sau khi triển khai.

Đầu vào và đầu ra tạo thành **hợp đồng (interface contract)** giữa thành phần với nơi gọi. Đầu vào xác định các quyết định mà người gọi phải cung cấp và những giá trị có thể mặc định an toàn. Đầu ra công bố thông tin mà nơi gọi cần để kết nối hoặc phối hợp với thành phần. Nếu hợp đồng mơ hồ, người dùng phải đọc mã bên trong, truyền quá nhiều tham số hoặc phụ thuộc vào chi tiết triển khai dễ thay đổi.

Thiết kế tốt tập trung vào mục đích của thành phần, kiểu dữ liệu, quy tắc hợp lệ, hành vi mặc định, dữ liệu nhạy cảm và tính ổn định của đầu ra. Bài học này dùng Terraform để minh họa cách xây dựng giao diện rõ ràng cho các thành phần IaC.

## 1. Thành phần tái sử dụng và hợp đồng giao diện

Trong Terraform, module là một tập hợp tệp cấu hình được quản lý như một đơn vị. Root module là cấu hình tại thư mục đang chạy Terraform; child module được gọi từ root module hoặc từ module khác.

Một module mạng có thể chịu trách nhiệm tạo VPC và subnet. Module ứng dụng có thể tạo máy chủ, gắn chúng vào subnet và thiết lập nhãn. Module cơ sở dữ liệu có thể tạo database, cấu hình sao lưu và công bố endpoint kết nối.

Người gọi không cần biết mọi chi tiết nội bộ của module. Họ cần hiểu:

- **Mục đích:** module giải quyết nhu cầu gì và những gì nằm ngoài phạm vi của nó.
- **Đầu vào bắt buộc:** dữ liệu nào phải có để module hoạt động đúng.
- **Đầu vào tùy chọn:** tham số nào có giá trị mặc định và mặc định đó có ý nghĩa gì.
- **Ràng buộc:** miền giá trị, đơn vị, định dạng, quan hệ giữa các trường và giới hạn nền tảng.
- **Đầu ra:** thông tin nào được công bố và cách sử dụng chúng.
- **Tác động vòng đời:** module sở hữu tài nguyên nào, điều gì có thể bị tạo, cập nhật, thay thế hoặc xóa.

Hợp đồng tốt giúp người gọi sử dụng module mà không cần phụ thuộc vào tên resource nội bộ, cấu trúc file hoặc cách module triển khai từng bước.

## 2. Xác định ranh giới và trách nhiệm của thành phần

Trước khi thiết kế biến, cần xác định module chịu trách nhiệm cho phần nào của hạ tầng. Ranh giới rõ giúp tránh một module trở thành nơi tập hợp nhiều chức năng không liên quan.

Ví dụ, module `application` có thể nhận subnet ID và cấu hình máy chủ từ nơi gọi, sau đó tạo nhóm máy ứng dụng. Module không nhất thiết phải tự tạo VPC, subnet, database, DNS và pipeline. Những thành phần đó có thể có vòng đời và người sở hữu riêng.

Một số câu hỏi để xác định ranh giới:

1. Thành phần có một mục đích chính có thể mô tả bằng một câu không?
2. Các tài nguyên bên trong có thường được tạo, cập nhật và xóa cùng nhau không?
3. Người gọi có thể cung cấp đủ thông tin qua một giao diện nhỏ và ổn định không?
4. Thành phần có phụ thuộc vào dịch vụ hoặc chính sách đặc thù của một nền tảng không?
5. Có tài nguyên nào được chia sẻ hoặc cần vòng đời độc lập với thành phần không?

Nếu một module cần quá nhiều cờ để bật/tắt các nhóm chức năng không liên quan, có thể ranh giới của nó đang quá rộng. Nếu module chỉ bọc một resource mà không thêm quy ước, kiểm tra hoặc giá trị tái sử dụng nào, việc tạo thêm lớp module có thể không cần thiết.

## 3. Thiết kế đầu vào theo nhu cầu của người gọi

Đầu vào nên thể hiện các quyết định thuộc về nơi gọi, còn module chịu trách nhiệm triển khai những chi tiết nằm trong phạm vi của nó.

Ví dụ, module máy ứng dụng có thể cần:

| Đầu vào | Bắt buộc hay tùy chọn | Lý do |
|---|---|---|
| `environment` | Bắt buộc | Xác định môi trường và nhãn tài nguyên |
| `subnet_id` | Bắt buộc | Xác định vị trí triển khai máy |
| `ami_id` | Bắt buộc | Chọn image đã được phê duyệt |
| `instance_type` | Có thể có mặc định | Chọn cấu hình máy thông thường |
| `instance_count` | Có thể có mặc định | Xác định số lượng máy |
| `common_tags` | Tùy chọn có giá trị mặc định phù hợp | Bổ sung nhãn theo chính sách tổ chức |

Không nên bắt người gọi truyền những giá trị mà module có thể tính nhất quán từ dữ liệu khác, ví dụ tên tài nguyên ghép từ môi trường và tên ứng dụng. Những giá trị dẫn xuất như vậy phù hợp hơn với `locals`.

Ngược lại, không nên tự suy đoán các quyết định có ảnh hưởng lớn như tài khoản, vùng, subnet, image production hoặc chính sách mã hóa. Người gọi cần cung cấp rõ hoặc module cần lấy từ một nguồn dữ liệu được xác định và kiểm tra.

## 4. Dùng kiểu dữ liệu cụ thể và tên có ý nghĩa

Tên biến cần nói rõ ý nghĩa; kiểu dữ liệu cần thể hiện cấu trúc mà module mong đợi. Hạn chế dùng kiểu `any` nếu có thể định nghĩa object hoặc collection cụ thể.

Ví dụ khai báo đầu vào cho một nhóm máy ứng dụng:

```hcl
variable "environment" {
  description = "Môi trường triển khai, ví dụ dev, staging hoặc prod"
  type        = string
  nullable    = false
}

variable "subnet_id" {
  description = "ID subnet nơi đặt máy ứng dụng"
  type        = string
  nullable    = false
}

variable "application" {
  description = "Cấu hình số lượng và kích thước máy ứng dụng"
  type = object({
    name          = string
    instance_type = string
    instance_count = number
  })
  nullable = false
}
```

Object gom các trường cùng mô tả một khái niệm, giúp giao diện không có quá nhiều biến rời rạc. Tuy nhiên, không nên gom mọi tham số của hệ thống vào một object rất lớn và lồng sâu. Chỉ nhóm các trường có quan hệ về ý nghĩa và vòng đời.

Với một danh sách tài nguyên có định danh, `map(object({...}))` thường phù hợp khi mỗi phần tử có một khóa ổn định. Ví dụ, map các nhóm ứng dụng theo tên dịch vụ giúp người gọi xác định rõ từng phần tử và hỗ trợ sử dụng `for_each` trong module.

## 5. Quy định giá trị mặc định và trường tùy chọn

Giá trị mặc định nên được dùng khi module có một lựa chọn thông thường, an toàn và dễ hiểu. Các quyết định quan trọng hoặc phụ thuộc môi trường nên được yêu cầu rõ ràng.

Ví dụ:

```hcl
variable "instance_type" {
  description = "Loại máy mặc định cho ứng dụng"
  type        = string
  default     = "t3.small"
}

variable "instance_count" {
  description = "Số máy ứng dụng mặc định"
  type        = number
  default     = 2
}
```

Với object, Terraform hỗ trợ thuộc tính tùy chọn bằng `optional(...)`. Ví dụ dưới đây dùng cú pháp optional attribute có giá trị mặc định, được hỗ trợ từ Terraform 1.3:

```hcl
variable "application" {
  type = object({
    name           = string
    instance_type  = optional(string, "t3.small")
    instance_count = optional(number, 2)
    monitoring     = optional(bool, true)
  })
}
```

Người gọi chỉ cần cung cấp `name`; những trường còn lại nhận giá trị mặc định nếu bị bỏ qua hoặc là `null` theo ngữ nghĩa của optional attribute có default. Cần công bố rõ các mặc định này trong mô tả module để người dùng hiểu module sẽ tạo ra điều gì.

Không nên đặt mặc định cho mọi trường chỉ để giảm số tham số. Ví dụ, module không nên tự chọn subnet production hoặc tắt mã hóa nếu người gọi không truyền giá trị. Giá trị mặc định phải phản ánh chính sách đã thống nhất và không tạo ra rủi ro khi người gọi bỏ quên một quyết định.

## 6. Xác thực và thông báo lỗi hữu ích

Kiểu dữ liệu xác nhận dạng của giá trị; validation xác nhận giá trị có hợp lệ theo yêu cầu của module hay không. Ví dụ, `instance_count` là number nhưng cần giới hạn trong khoảng hợp lý.

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_count" {
  description = "Số máy ứng dụng"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count phải nằm trong khoảng từ 1 đến 10."
  }
}
```

Thông báo lỗi tốt nên nói rõ tên trường, điều kiện cần đáp ứng và nếu phù hợp thì nêu tập giá trị được phép. Tránh thông báo chung chung như “invalid input” khiến người gọi phải đọc mã nguồn để tìm nguyên nhân.

Ngoài validation của biến, có thể dùng `precondition` hoặc `postcondition` trong những trường hợp cần kiểm tra giả định về tài nguyên hoặc kết quả. Ví dụ, một module có thể kiểm tra subnet thuộc đúng mạng dự kiến nếu dữ liệu cần thiết có sẵn. Không nên dùng validation để thay thế kiểm tra thực tế của provider hoặc API nền tảng.

## 7. Thiết kế đầu ra như một hợp đồng công khai

Output công bố các giá trị mà nơi gọi cần sử dụng sau khi module tạo hoặc đọc tài nguyên. Đầu ra thường là:

- Định danh tài nguyên như VPC ID, subnet ID hoặc security group ID.
- Endpoint, hostname hoặc địa chỉ dịch vụ.
- Thông tin kết nối không nhạy cảm cần cho thành phần khác.
- Các thuộc tính được tính toán mà người gọi không nên tự dựng lại.

Ví dụ:

```hcl
output "instance_ids" {
  description = "Danh sách ID các máy ứng dụng"
  value       = aws_instance.app[*].id
}

output "application_subnet_id" {
  description = "ID subnet được sử dụng bởi nhóm ứng dụng"
  value       = var.subnet_id
}
```

Output là phần công khai của module. Người gọi nên dùng `module.application.instance_ids` thay vì tham chiếu trực tiếp `aws_instance.app` ở bên trong module. Điều này cho phép tác giả thay đổi cách triển khai nội bộ mà vẫn giữ nguyên hợp đồng đầu ra.

Không nên công bố toàn bộ object của provider nếu người gọi chỉ cần một vài thuộc tính. Provider có thể thêm hoặc thay đổi thuộc tính, khiến người dùng phụ thuộc vào chi tiết không ổn định. Chỉ xuất những giá trị cần thiết, có tên rõ ràng và ý nghĩa lâu dài.

Giá trị output có thể chưa biết tại thời điểm lập kế hoạch và chỉ được xác định sau khi tài nguyên được tạo. Người gọi cần hiểu output nào có sẵn ngay, output nào phụ thuộc vào kết quả API và output nào có thể là `null` theo thiết kế.

## 8. Tránh để lộ bí mật qua đầu ra

Không nên xuất password, private key, token hoặc credential chỉ để module khác dễ sử dụng. Thành phần cần bí mật nên lấy nó từ secret manager hoặc một cơ chế chia sẻ bí mật được kiểm soát.

Nếu một output bắt buộc phải mang giá trị nhạy cảm, cần đánh dấu `sensitive = true`:

```hcl
output "database_connection_secret" {
  description = "Thông tin nhạy cảm được cấp cho thành phần được ủy quyền"
  value       = var.database_password
  sensitive   = true
}
```

Đánh dấu `sensitive` hạn chế cách Terraform hiển thị giá trị, nhưng không loại bỏ giá trị khỏi state hoặc mọi tệp kế hoạch. Người thiết kế nên cân nhắc liệu output nhạy cảm có thực sự cần thiết không, đồng thời bảo vệ backend state, artifact và quyền truy cập.

Một cách thiết kế thường tốt hơn là output một định danh hoặc tên secret, sau đó để thành phần tiêu thụ đọc giá trị bí mật trực tiếp từ secret manager theo quyền riêng của nó.

## 9. Kết hợp module qua đầu vào và đầu ra

Các module có thể kết hợp với nhau bằng cách truyền output của module này thành input của module khác. Ví dụ, module mạng tạo subnet và công bố ID; module ứng dụng nhận ID đó để tạo máy chủ.

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

module "application" {
  source      = "./modules/application"
  environment = var.environment
  subnet_id   = module.network.application_subnet_id

  application = {
    name           = "web"
    instance_type  = "t3.small"
    instance_count = 2
  }
}
```

Tham chiếu `module.network.application_subnet_id` tạo mối liên hệ giữa hai module và cho Terraform biết module ứng dụng cần output từ module mạng. Quan hệ dữ liệu này cũng góp phần xác định thứ tự thực thi: tài nguyên mạng cần sẵn sàng trước những tài nguyên ứng dụng phụ thuộc vào nó.

Không nên truyền output vòng qua nhiều module nếu không có lý do. Một luồng dữ liệu dài làm khó truy vết nguồn gốc giá trị và có thể tạo ra sự phụ thuộc không cần thiết. Hãy truyền đúng những dữ liệu mà module tiêu thụ cần.

## 10. Tính ổn định và tương thích của giao diện

Module tái sử dụng thường được nhiều repository hoặc môi trường gọi. Khi giao diện thay đổi, tác động có thể lan đến tất cả nơi sử dụng.

Các thay đổi có mức độ ảnh hưởng khác nhau:

| Thay đổi | Tác động thường gặp | Cách quản lý |
|---|---|---|
| Thêm input có default an toàn | Thường ít ảnh hưởng đến caller hiện tại | Ghi tài liệu và kiểm tra hành vi mặc định |
| Thêm input bắt buộc | Caller hiện tại phải bổ sung giá trị | Phát hành thay đổi có hướng dẫn migration hoặc cung cấp default phù hợp |
| Đổi tên input/output | Caller đang dùng tên cũ bị lỗi | Có giai đoạn chuyển tiếp hoặc phát hành major version |
| Đổi kiểu dữ liệu | Giá trị cũ có thể không còn hợp lệ | Kiểm tra mọi caller và cung cấp migration rõ ràng |
| Xóa hoặc đổi nghĩa output | Module phụ thuộc có thể hỏng | Giữ hợp đồng cũ trong thời gian chuyển đổi nếu có thể |
| Thay đổi default | Hành vi triển khai có thể thay đổi dù caller không sửa | Đánh giá plan trên các môi trường trước khi phát hành |

Nên dùng versioning cho module dùng chung. Caller cần khóa phiên bản hoặc ref cụ thể để thay đổi module không tự động làm thay đổi hạ tầng ngoài dự kiến. Với module được phân phối qua registry, có thể áp dụng Semantic Versioning: thay đổi tương thích ngược ở minor/patch và thay đổi phá vỡ hợp đồng ở major, theo chính sách phát hành của nhóm.

Không chỉ tên biến mới là hợp đồng. Đơn vị, miền giá trị, ý nghĩa của `null`, mặc định, cách xử lý danh sách rỗng và hành vi khi thay thế tài nguyên đều là một phần của giao diện cần được ghi rõ.

## 11. Kiểm thử hợp đồng đầu vào và đầu ra

Một module có thể validate cú pháp nhưng vẫn có giao diện khó sử dụng hoặc đầu ra không đúng kỳ vọng. Cần kiểm tra cả hợp đồng và hành vi thực tế.

Các lớp kiểm tra hữu ích:

1. **Kiểm tra tĩnh:** định dạng, kiểu dữ liệu, validation và cú pháp module.
2. **Trường hợp hợp lệ:** cung cấp đủ input bắt buộc và dùng các giá trị mặc định.
3. **Trường hợp không hợp lệ:** thiếu input, sai kiểu, ngoài miền cho phép hoặc cấu trúc object không đúng.
4. **Kiểm tra output:** tên, kiểu, nội dung và mức độ nhạy cảm của các giá trị được công bố.
5. **Kiểm tra kết hợp:** gọi module qua output/input của module khác để xác nhận hợp đồng hoạt động.
6. **Kiểm tra tương thích:** chạy các caller hiện có với phiên bản module mới và so sánh kế hoạch thay đổi.
7. **Kiểm tra vòng đời:** xem các thao tác update, replacement và destroy có nằm trong phạm vi dự kiến không.

Terraform hỗ trợ kiểm thử cấu hình bằng `terraform test` trong các phiên bản phù hợp. Có thể viết test để cung cấp biến đầu vào, kiểm tra output và xác minh điều kiện. Ngoài ra, pipeline có thể chạy `terraform fmt -check`, `terraform validate` và tạo plan trong môi trường thử nghiệm.

Một kiểm thử tốt không chỉ chứng minh module tạo được tài nguyên. Nó cần chứng minh người gọi có thể sử dụng giao diện đúng như tài liệu và thay đổi nội bộ không làm hỏng các hợp đồng công khai.

## 12. Ví dụ hoàn chỉnh về giao diện module ứng dụng

Giả sử module ứng dụng tạo một nhóm máy ảo trong subnet đã có. Giao diện có thể được tổ chức như sau:

```hcl
# variables.tf
variable "environment" {
  description = "Môi trường triển khai"
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "subnet_id" {
  description = "ID subnet đích"
  type        = string
  nullable    = false
}

variable "ami_id" {
  description = "ID image đã được phê duyệt"
  type        = string
  nullable    = false
}

variable "application" {
  description = "Cấu hình nhóm máy ứng dụng"
  type = object({
    name           = string
    instance_type  = optional(string, "t3.small")
    instance_count = optional(number, 2)
  })
  nullable = false

  validation {
    condition     = length(trimspace(var.application.name)) > 0
    error_message = "application.name không được để trống."
  }
}

# outputs.tf
output "instance_ids" {
  description = "ID các máy ứng dụng"
  value       = aws_instance.app[*].id
}

output "application_name" {
  description = "Tên logic của ứng dụng"
  value       = var.application.name
}
```

Ví dụ trên tập trung vào hợp đồng đầu vào và đầu ra; phần `main.tf` tạo resource được lược bỏ. Người gọi cần cung cấp môi trường, subnet, image và tên ứng dụng. Loại máy và số lượng có mặc định được công bố. Output chỉ cung cấp ID máy và tên logic, không phơi bày toàn bộ cấu trúc nội bộ của module.

Trong thực tế, module còn cần kiểm tra giới hạn số lượng, quy tắc đặt tên theo nền tảng, nhãn bắt buộc, quyền truy cập và các yêu cầu bảo mật. Những điều kiện này nên được thể hiện bằng validation, policy hoặc kiểm tra trong pipeline tùy loại ràng buộc.

## 13. Những lỗi thiết kế giao diện thường gặp

- **Quá nhiều tham số rời rạc:** người gọi phải hiểu hàng chục biến nhỏ không có nhóm ý nghĩa. Có thể gom các trường liên quan thành object có cấu trúc.
- **Dùng `any` cho mọi đầu vào:** dữ liệu dễ truyền nhưng khó biết module mong đợi gì và lỗi thường chỉ xuất hiện khi chạy.
- **Mặc định ẩn quyết định quan trọng:** module tự chọn vùng, subnet hoặc chế độ bảo mật mà người gọi không nhận ra.
- **Tên biến thiếu ngữ cảnh:** `size`, `mode`, `enabled` không cho biết đơn vị hoặc phạm vi áp dụng.
- **Output quá rộng:** công bố toàn bộ thuộc tính provider khiến caller phụ thuộc vào chi tiết nội bộ.
- **Output nhạy cảm:** trả password hoặc token cho caller dù có thể đọc trực tiếp từ secret manager.
- **Phụ thuộc vào resource nội bộ:** caller tham chiếu địa chỉ resource bên trong module thay vì dùng output công khai.
- **Thay đổi giao diện không có versioning:** đổi tên hoặc ý nghĩa input/output khiến nhiều môi trường hỏng cùng lúc.
- **Không kiểm thử trường hợp biên:** module chỉ được thử với một bộ giá trị mặc định, bỏ qua danh sách rỗng, số lượng giới hạn hoặc đầu vào sai.

## 14. Nguyên tắc cần ghi nhớ

- Xác định mục đích và ranh giới trách nhiệm trước khi thiết kế biến.
- Xem input và output là hợp đồng công khai giữa module với nơi gọi.
- Dùng tên có ý nghĩa, kiểu dữ liệu cụ thể, object có cấu trúc khi các trường thực sự liên quan.
- Phân biệt rõ đầu vào bắt buộc, tùy chọn, giá trị mặc định và ý nghĩa của `null`.
- Xác thực miền giá trị và thông báo lỗi để người gọi sửa được vấn đề.
- Chỉ công bố output cần thiết; tránh để caller phụ thuộc vào resource nội bộ.
- Không xuất bí mật nếu có thể dùng định danh secret và quyền truy cập trực tiếp.
- Quản lý tương thích bằng versioning, tài liệu migration và kiểm thử caller.
- Kiểm tra cả trường hợp hợp lệ, không hợp lệ, kết hợp module và vòng đời tài nguyên.

Một thành phần IaC tái sử dụng tốt có giao diện đủ nhỏ để người gọi hiểu nhanh, đủ rõ để công cụ kiểm tra và đủ ổn định để được dùng ở nhiều môi trường. Khi đầu vào thể hiện đúng những quyết định cần thiết và đầu ra chỉ công bố những giá trị có ý nghĩa lâu dài, nhóm có thể thay đổi cách triển khai bên trong mà không làm các thành phần phụ thuộc bị ảnh hưởng ngoài dự kiến.
