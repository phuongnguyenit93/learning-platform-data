# Kiểm tra miền giá trị và ràng buộc giữa các đầu vào

Đầu vào của Infrastructure as Code (IaC) quyết định tài nguyên nào được tạo và cấu hình ra sao. Một giá trị có thể đúng kiểu dữ liệu nhưng vẫn không hợp lệ với môi trường. Ví dụ, số replica có kiểu number nhưng giá trị bằng 0 có thể không phù hợp với dịch vụ cần luôn có ít nhất một bản sao; hai giá trị min và max đều là số nhưng min lớn hơn max tạo ra một cấu hình mâu thuẫn.

Vì vậy, kiểm tra đầu vào cần xem xét cả **miền giá trị của từng trường** và **mối quan hệ giữa nhiều trường**. Kiểm tra sớm giúp phát hiện cấu hình sai trước khi công cụ gọi API hoặc thay đổi hạ tầng, đồng thời làm cho lỗi dễ hiểu hơn đối với người viết cấu hình và pipeline.

## 1. Các lớp kiểm tra đầu vào

Một đầu vào IaC có thể được kiểm tra qua nhiều lớp:

1. **Cú pháp:** tệp cấu hình có đúng cú pháp của ngôn ngữ hay không.
2. **Kiểu dữ liệu và cấu trúc:** giá trị có đúng kiểu và đúng cấu trúc mà module yêu cầu hay không.
3. **Miền giá trị:** giá trị có nằm trong phạm vi được phép, chẳng hạn số lượng từ 1 đến 10 hoặc môi trường thuộc một danh sách xác định.
4. **Ràng buộc liên trường:** các giá trị có nhất quán với nhau hay không, chẳng hạn min_size không lớn hơn max_size.
5. **Điều kiện nền tảng:** giá trị có được dịch vụ hoặc provider chấp nhận hay không, chẳng hạn vùng triển khai có hỗ trợ loại máy đã chọn hay không.
6. **Điều kiện vận hành và bảo mật:** tổ hợp đầu vào có đáp ứng chính sách của tổ chức hay không, chẳng hạn môi trường production phải bật sao lưu và mã hóa.

Các lớp này bổ sung cho nhau. Một cấu hình có thể hợp lệ về cú pháp và kiểu dữ liệu nhưng vẫn bị từ chối bởi API vì vùng không hỗ trợ một loại tài nguyên. Tương tự, API có thể chấp nhận một cấu hình nhưng cấu hình đó vẫn vi phạm quy tắc vận hành nội bộ.

## 2. Xác định kiểu dữ liệu và cấu trúc đầu vào

Trong Terraform, biến đầu vào có thể khai báo kiểu dữ liệu để mô tả hình dạng của giá trị mà module nhận:

| Kiểu | Mục đích | Ví dụ |
|---|---|---|
| string | Văn bản, tên, mã vùng hoặc định danh | tên môi trường |
| number | Số lượng, dung lượng hoặc ngưỡng | số replica |
| bool | Giá trị đúng/sai | bật sao lưu |
| list(type) | Danh sách có thứ tự | danh sách subnet CIDR |
| set(type) | Tập hợp giá trị duy nhất | danh sách vùng được phép |
| map(type) | Tập cặp khóa-giá trị cùng kiểu | tag hoặc cấu hình theo vùng |
| object({...}) | Bản ghi có các thuộc tính được định nghĩa | cấu hình triển khai gồm environment, replicas và backup |
| tuple([...]) | Danh sách có kiểu phần tử theo từng vị trí | bộ giá trị có cấu trúc cố định |

Ví dụ khai báo đầu vào:

~~~hcl
variable "replica_count" {
  description = "Number of application replicas"
  type        = number
  nullable    = false
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  nullable    = false
}

variable "tags" {
  description = "Tags applied to managed resources"
  type        = map(string)
  default     = {}
}
~~~

Kiểu dữ liệu giúp Terraform kiểm tra và chuyển đổi giá trị theo quy tắc kiểu của ngôn ngữ. Một số giá trị có thể được tự động chuyển đổi, ví dụ chuỗi biểu diễn số có thể được chuyển thành number trong một số ngữ cảnh. Vì vậy, không nên dựa vào chuyển đổi ngầm để thay thế việc xác định rõ kiểu và miền giá trị mong muốn.

Thuộc tính nullable điều khiển việc biến có được nhận giá trị null hay không. Đặt nullable bằng false hữu ích khi module cần một giá trị cụ thể. Tuy nhiên, nó không thay thế kiểm tra chuỗi rỗng, danh sách rỗng hoặc giá trị nằm ngoài miền cho phép.

## 3. Kiểm tra miền giá trị của một đầu vào

Miền giá trị xác định những giá trị được chấp nhận cho một đầu vào. Trong Terraform, khối validation bên trong khai báo variable cho phép viết điều kiện và thông báo lỗi riêng.

### Kiểm tra khoảng số

Ví dụ, số replica phải từ 1 đến 10:

~~~hcl
variable "replica_count" {
  type        = number
  description = "Number of application replicas"

  validation {
    condition     = var.replica_count >= 1 && var.replica_count <= 10
    error_message = "replica_count must be between 1 and 10."
  }
}
~~~

Điều kiện phải trả về true hoặc false. Nếu giá trị không nằm trong khoảng cho phép, Terraform báo lỗi bằng thông điệp đã khai báo.

### Kiểm tra danh sách giá trị cho phép

Với môi trường triển khai, nhóm có thể chỉ cho phép dev, staging và production:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["dev", "staging", "production"],
      var.environment
    )
    error_message = "environment must be dev, staging, or production."
  }
}
~~~

Kiểm tra theo danh sách giúp tránh lỗi chính tả hoặc tên môi trường không được tổ chức hỗ trợ.

### Kiểm tra chuỗi và định dạng

Tên tài nguyên thường cần khác chuỗi rỗng và tuân theo một quy ước đặt tên:

~~~hcl
variable "name_prefix" {
  type = string

  validation {
    condition     = length(trimspace(var.name_prefix)) > 0
    error_message = "name_prefix must not be empty or whitespace."
  }

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.name_prefix))
    error_message = "name_prefix must start with a lowercase letter and contain 3 to 20 lowercase letters, digits, or hyphens."
  }
}
~~~

Hàm can giúp biến lỗi khi đánh giá biểu thức như regex thành kết quả false, để validation trả về thông báo dễ hiểu. Quy tắc trong ví dụ là quy ước của module; giới hạn tên thực tế còn phụ thuộc dịch vụ đích.

### Kiểm tra CIDR

Một biến chứa IPv4 CIDR có thể được kiểm tra bằng hàm cidrnetmask:

~~~hcl
variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR range."
  }
}
~~~

Kiểm tra này xác nhận định dạng và khả năng diễn giải CIDR. Nó chưa chứng minh dải mạng không chồng lấn với VPC khác, không vượt giới hạn của nền tảng hoặc phù hợp với sơ đồ mạng tổng thể. Những điều kiện đó cần được kiểm tra ở lớp cao hơn.

## 4. Kiểm tra danh sách, map và object

Với đầu vào dạng tập hợp, ngoài kiểu phần tử còn cần kiểm tra số lượng, tính duy nhất và quan hệ giữa các phần tử.

Ví dụ, danh sách subnet CIDR phải có ít nhất hai phần tử và không chứa giá trị trùng:

~~~hcl
variable "subnet_cidrs" {
  type = list(string)

  validation {
    condition     = length(var.subnet_cidrs) >= 2
    error_message = "At least two subnet CIDR ranges must be provided."
  }

  validation {
    condition     = length(var.subnet_cidrs) == length(distinct(var.subnet_cidrs))
    error_message = "subnet_cidrs must not contain duplicate values."
  }
}
~~~

Hàm distinct loại bỏ các phần tử trùng trong danh sách. So sánh độ dài trước và sau khi loại bỏ giúp phát hiện giá trị lặp.

Với map, có thể kiểm tra khóa bắt buộc hoặc giới hạn tập khóa được dùng. Ví dụ, một module có thể yêu cầu map tags chứa các khóa Owner và Environment. Với object, có thể gom các giá trị liên quan vào cùng một cấu trúc để dễ kiểm tra quy tắc liên trường.

Ví dụ cấu trúc đầu vào cho một triển khai:

~~~hcl
variable "deployment" {
  type = object({
    environment   = string
    min_replicas  = number
    max_replicas  = number
    enable_backup = bool
  })
}
~~~

Object làm rõ rằng các giá trị cùng mô tả một cấu hình triển khai. Người gọi module truyền một đối tượng có các thuộc tính được định nghĩa thay vì nhiều biến rời rạc.

## 5. Ràng buộc giữa các đầu vào

Một số quy tắc chỉ có thể được đánh giá khi xem nhiều đầu vào cùng lúc. Ví dụ:

- min_replicas phải nhỏ hơn hoặc bằng max_replicas.
- Môi trường production phải có ít nhất hai replica.
- Môi trường production phải bật sao lưu.
- Nếu bật tính năng private endpoint thì phải cung cấp subnet riêng.
- Nếu bật mã hóa bằng khóa do khách hàng quản lý thì phải cung cấp mã định danh khóa.

Có thể đặt các giá trị liên quan trong cùng một object rồi kiểm tra chúng trong validation:

~~~hcl
variable "deployment" {
  type = object({
    environment   = string
    min_replicas  = number
    max_replicas  = number
    enable_backup = bool
  })

  validation {
    condition = (
      var.deployment.min_replicas >= 1 &&
      var.deployment.max_replicas >= var.deployment.min_replicas &&
      var.deployment.max_replicas <= 20
    )
    error_message = "Replica counts must satisfy 1 <= min_replicas <= max_replicas <= 20."
  }

  validation {
    condition = (
      var.deployment.environment != "production" ||
      (
        var.deployment.min_replicas >= 2 &&
        var.deployment.enable_backup
      )
    )
    error_message = "Production deployments require at least two minimum replicas and backups enabled."
  }
}
~~~

Hai validation kiểm tra hai loại quan hệ. Quy tắc thứ nhất đảm bảo khoảng replica hợp lệ; quy tắc thứ hai áp dụng yêu cầu bổ sung cho production. Nếu môi trường là dev hoặc staging, nhánh điều kiện production không bắt buộc phải đúng.

Gom các đầu vào có quan hệ chặt chẽ vào object thường làm cho giao diện module dễ hiểu hơn. Tuy nhiên, không nên gom mọi biến vào một object lớn nếu chúng thuộc các chức năng hoặc vòng đời khác nhau. Cấu trúc đầu vào nên phản ánh ranh giới cấu hình thực tế.

### Khi các đầu vào được khai báo thành biến riêng

Trong Terraform từ phiên bản 1.9.0, điều kiện validation của biến có thể tham chiếu đến các đối tượng khác, bao gồm biến đầu vào khác. Điều này cho phép kiểm tra trực tiếp một số quy tắc liên biến:

~~~hcl
variable "environment" {
  type = string
}

variable "min_replicas" {
  type = number

  validation {
    condition = (
      var.environment != "production" ||
      var.min_replicas >= 2
    )
    error_message = "Production requires at least two minimum replicas."
  }
}
~~~

Nếu cần hỗ trợ phiên bản Terraform cũ hơn, có thể gom các giá trị liên quan vào object hoặc đặt quy tắc ở precondition của tài nguyên hay module phù hợp. Khi dùng precondition, điều kiện được kiểm tra trong quá trình đánh giá tài nguyên và có thể phụ thuộc vào dữ liệu chỉ xác định được ở giai đoạn đó.

## 6. Kiểm tra điều kiện phụ thuộc vào tài nguyên

Không phải mọi điều kiện đều có thể kiểm tra chỉ từ giá trị đầu vào. Một số quy tắc cần biết trạng thái hoặc thuộc tính của tài nguyên:

- Vùng triển khai có hỗ trợ loại máy đã chọn hay không.
- Security group có thuộc đúng VPC hay không.
- Một subnet có nằm trong mạng được module dự kiến sử dụng hay không.
- Khóa mã hóa có sẵn và danh tính thực thi có quyền sử dụng hay không.

Các điều kiện này có thể cần data source, thuộc tính được tính toán hoặc kết quả truy vấn từ provider. Trong Terraform, precondition và postcondition cho phép gắn điều kiện vào tài nguyên hoặc output phù hợp.

Ví dụ, một tài nguyên có thể kiểm tra rằng môi trường production không được triển khai với số replica tối thiểu thấp hơn hai:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition = (
        var.environment != "production" ||
        var.min_replicas >= 2
      )
      error_message = "Production requires at least two minimum replicas."
    }
  }
}
~~~

Đây là ví dụ minh họa vị trí đặt precondition; trong một thiết kế thực tế, quy tắc replica có thể phù hợp hơn ở module quản lý nhóm máy hoặc dịch vụ có khả năng scale. Precondition được đánh giá trước thao tác tạo hoặc cập nhật tài nguyên tương ứng.

Provider cũng thực hiện kiểm tra riêng theo schema và API. Ví dụ, provider có thể kiểm tra định dạng, giới hạn kích thước hoặc thuộc tính bắt buộc. Kiểm tra ở module vẫn cần thiết để đưa ra thông báo phù hợp với quy tắc của tổ chức, nhưng không thay thế xác thực cuối cùng của nền tảng.

## 7. Thiết kế thông báo lỗi hữu ích

Một validation tốt cần giải thích giá trị nào sai và yêu cầu sửa ra sao. Thông báo như “invalid input” quá chung chung, khiến người dùng phải tự tìm nguyên nhân trong cấu hình hoặc log.

Thông báo nên:

- Nêu tên biến hoặc thuộc tính liên quan.
- Nêu miền giá trị hoặc quy tắc cần tuân theo.
- Nêu quan hệ giữa các giá trị nếu lỗi là liên biến.
- Tránh đưa secret hoặc dữ liệu nhạy cảm vào thông báo.
- Dùng ngôn ngữ nhất quán giữa module và pipeline.

Ví dụ:

| Thông báo chưa rõ | Thông báo hữu ích hơn |
|---|---|
| Invalid value | replica_count must be between 1 and 10. |
| Bad configuration | max_replicas must be greater than or equal to min_replicas. |
| Missing field | encryption_key_id is required when customer-managed encryption is enabled. |
| Wrong environment | environment must be dev, staging, or production. |

Với nhiều validation, nên chia theo từng quy tắc để người dùng biết điều kiện nào thất bại. Một biểu thức quá dài kết hợp nhiều điều kiện có thể khó bảo trì và tạo thông báo lỗi không chính xác với nguyên nhân.

## 8. Đưa kiểm tra đầu vào vào quy trình CI/CD

Kiểm tra đầu vào nên diễn ra trước khi thay đổi hạ tầng. Một pipeline IaC có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A["Pull request / thay đổi mã"] --> B["Format và lint"]
    B --> C["Validate cú pháp và kiểu"]
    C --> D["Kiểm tra validation và policy"]
    D --> E["Plan / đánh giá phụ thuộc"]
    E --> F["Rà soát và phê duyệt"]
    F --> G["Apply"]
    G --> H["Xác minh trạng thái"]
~~~

Các bước có mục đích khác nhau:

1. **Format và lint:** giữ cấu hình thống nhất, phát hiện lỗi phong cách hoặc mẫu nguy hiểm.
2. **Validate:** kiểm tra cú pháp, schema và một phần cấu trúc cấu hình.
3. **Kiểm tra đầu vào:** cung cấp các biến đại diện cho môi trường hoặc test case để đánh giá miền giá trị và ràng buộc.
4. **Policy check:** xác minh các quy tắc tổ chức như mã hóa bắt buộc, giới hạn vùng hoặc cấm public access.
5. **Plan:** xem các giá trị đầu vào tạo ra những thao tác hạ tầng nào.
6. **Phê duyệt và apply:** chỉ thực thi sau khi kế hoạch phù hợp với mục tiêu và quy trình kiểm soát.
7. **Xác minh:** kiểm tra tài nguyên thực tế và tín hiệu vận hành sau triển khai.

Lệnh terraform validate kiểm tra cấu hình trong thư mục làm việc đã khởi tạo; nó không thay thế terraform plan với các giá trị đầu vào thực tế. Validation phụ thuộc giá trị biến thường được đánh giá khi Terraform có đủ đầu vào, ví dụ trong quá trình plan. Vì vậy, pipeline cần cung cấp biến môi trường tương ứng hoặc tệp biến phù hợp cho từng môi trường.

## 9. Kiểm thử miền giá trị và ràng buộc

Một tập kiểm thử tốt cần bao gồm giá trị hợp lệ, giá trị biên và giá trị không hợp lệ:

| Quy tắc | Giá trị cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| replica_count từ 1 đến 10 | 1 và 10 | Chấp nhận |
| replica_count từ 1 đến 10 | 0 và 11 | Từ chối |
| environment thuộc danh sách cho phép | dev, staging, production | Chấp nhận |
| environment thuộc danh sách cho phép | test hoặc chuỗi rỗng | Từ chối |
| min_replicas không vượt max_replicas | min = 2, max = 5 | Chấp nhận |
| min_replicas không vượt max_replicas | min = 6, max = 5 | Từ chối |
| production cần backup | production và backup bật | Chấp nhận |
| production cần backup | production và backup tắt | Từ chối |

Nên kiểm thử thêm:

- Giá trị null nếu biến cho phép null.
- Chuỗi chỉ chứa khoảng trắng.
- Danh sách rỗng, danh sách có phần tử trùng và danh sách quá dài.
- Kiểu dữ liệu sai hoặc giá trị có thể bị chuyển đổi ngầm.
- Tổ hợp đầu vào ở các môi trường khác nhau.
- Giá trị hợp lệ về mặt module nhưng không được nền tảng đích hỗ trợ.

Với Terraform, có thể sử dụng test framework tích hợp để kiểm tra module và các trường hợp đầu vào. Các bài test có thể xác minh plan hoặc kết quả đánh giá mà không cần áp dụng tài nguyên thật nếu cấu trúc test và provider cho phép. Với quy tắc phụ thuộc vào API hoặc tài nguyên thật, cần có kiểm thử tích hợp ở môi trường phù hợp.

## 10. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ khai báo type mà không kiểm tra miền giá trị | Nhận giá trị đúng kiểu nhưng không hợp lệ về nghiệp vụ | Thêm validation cho khoảng, danh sách và định dạng |
| Kiểm tra từng biến riêng lẻ | Bỏ sót tổ hợp đầu vào mâu thuẫn | Gom giá trị liên quan vào object hoặc dùng validation liên biến |
| Dùng giá trị mặc định thiếu cân nhắc | Môi trường có thể được tạo với cấu hình không phù hợp | Xác định rõ default và kiểm thử từng môi trường |
| Thông báo lỗi chung chung | Khó tìm và sửa lỗi | Nêu biến, miền giá trị và quan hệ bị vi phạm |
| Chỉ chạy validate | Không đánh giá được mọi validation phụ thuộc giá trị | Chạy plan với đầu vào đại diện cho môi trường |
| Lặp quy tắc ở nhiều module | Quy tắc có thể lệch nhau sau khi cập nhật | Đặt validation ở ranh giới đầu vào có trách nhiệm |
| Đưa secret vào error message hoặc log | Có thể làm lộ dữ liệu nhạy cảm | Chỉ báo tên trường và điều kiện, không in giá trị bí mật |
| Cho rằng module validation thay thế API validation | Có thể bỏ sót giới hạn nền tảng | Kết hợp kiểm tra module, provider, policy và xác minh thực tế |

## 11. Nguyên tắc tổ chức đầu vào có thể bảo trì

- Đặt kiểu dữ liệu cụ thể cho mọi biến quan trọng.
- Dùng miền giá trị rõ ràng cho số lượng, tên, vùng, loại máy và danh sách lựa chọn.
- Gom các giá trị có quan hệ chặt chẽ vào object khi điều đó làm giao diện module rõ hơn.
- Kiểm tra ràng buộc liên biến ở lớp có đủ thông tin và đúng thời điểm.
- Tách kiểm tra đầu vào thuần túy khỏi kiểm tra cần truy vấn nền tảng.
- Viết thông báo lỗi nêu rõ điều kiện cần sửa.
- Xác định default có chủ đích và kiểm thử cả trường hợp người dùng bỏ qua đầu vào.
- Cung cấp bộ test cho giá trị hợp lệ, biên, không hợp lệ và các tổ hợp quan trọng.
- Chạy validate, plan và policy check trong CI/CD trước khi apply.
- Không đưa secret vào thông báo lỗi, đầu ra hoặc log kiểm thử.

Kiểm tra miền giá trị giúp từng đầu vào nằm trong phạm vi được hỗ trợ; ràng buộc liên trường giúp cả cấu hình tạo thành một tổ hợp nhất quán. Khi hai lớp kiểm tra được đặt đúng vị trí và chạy trong pipeline, nhóm có thể phát hiện cấu hình sai trước khi nó trở thành thay đổi hạ tầng, đồng thời làm cho module IaC dễ sử dụng và đáng tin cậy hơn.
