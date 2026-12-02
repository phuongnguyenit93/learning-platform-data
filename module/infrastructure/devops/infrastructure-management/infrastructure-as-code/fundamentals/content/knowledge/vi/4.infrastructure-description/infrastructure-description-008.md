# Các giới hạn của việc sinh cấu hình động quá phức tạp

Infrastructure as Code (IaC) giúp mô tả và quản lý hạ tầng bằng mã có thể kiểm tra, quản lý phiên bản và tái tạo. Khi số lượng môi trường, dịch vụ và tài nguyên tăng lên, nhóm thường dùng biến, vòng lặp, biểu thức, template và module để sinh cấu hình động. Những kỹ thuật này giảm lặp lại và giúp tái sử dụng, nhưng nếu kết hợp quá nhiều lớp biến đổi, điều kiện và mặc định ẩn, cấu hình trở nên khó hiểu và khó dự đoán.

Một cấu hình động tốt giúp người đọc nhận ra tài nguyên nào sẽ được tạo, vì sao nó được tạo và giá trị của từng thuộc tính đến từ đâu. Khi phải lần theo nhiều tệp và nhiều biểu thức mới trả lời được các câu hỏi đó, mức độ trừu tượng đã vượt quá lợi ích mà nó mang lại. Bài học này phân tích các giới hạn của việc sinh cấu hình động quá phức tạp và cách giữ mã IaC dễ đọc, kiểm thử, rà soát và vận hành.

## 1. Sinh cấu hình động trong IaC là gì?

Sinh cấu hình động là việc dùng dữ liệu đầu vào và biểu thức để tạo ra một tập hợp tài nguyên hoặc khối cấu hình thay đổi theo môi trường hay yêu cầu. Thay vì viết riêng từng tài nguyên, người viết mô tả quy tắc và dữ liệu, sau đó công cụ mở rộng chúng thành cấu hình cụ thể.

Các cơ chế thường gặp gồm:

- **Biến đầu vào (input variables):** nhận giá trị như vùng triển khai, kích thước máy, số bản sao hoặc dải địa chỉ mạng.
- **Biểu thức điều kiện:** chọn giá trị hoặc bật/tắt tài nguyên theo môi trường hay một tính năng.
- **Vòng lặp và phép biến đổi tập hợp:** dùng `for_each`, `count`, `for` expression hoặc hàm tương tự để tạo nhiều tài nguyên từ một tập dữ liệu.
- **Khối động (dynamic block):** sinh các khối lặp lại bên trong một tài nguyên, ví dụ nhiều quy tắc ingress.
- **Module và template:** đóng gói cấu hình có thể tái sử dụng hoặc kết xuất nội dung từ mẫu.
- **Công cụ sinh mã:** tạo tệp cấu hình từ dữ liệu hoặc từ một mô hình cấp cao hơn.

Ví dụ, thay vì khai báo riêng ba máy chủ ứng dụng, Terraform có thể dùng `count` để tạo số lượng máy được truyền vào:

```hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "aws_instance" "app" {
  count         = var.instance_count
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  tags = {
    Name = "app-${count.index + 1}"
  }
}
```

Đoạn trích giả định `ami_id`, `instance_type` và `aws_subnet.app` đã được khai báo ở phần cấu hình liên quan; mục đích ở đây là minh họa cách điều khiển số lượng tài nguyên bằng một biến.

Trong ví dụ này, số lượng máy chủ được điều khiển bởi một biến rõ nghĩa. Người đọc có thể nhanh chóng tìm ra nơi điều chỉnh số lượng và biết mỗi phần tử được đặt tên như thế nào. Đây là mức động đơn giản, có mục đích cụ thể.

## 2. Khi nào cấu hình động trở nên quá phức tạp?

Không có một số lượng vòng lặp hay module cố định để xác định cấu hình đã quá phức tạp. Vấn đề xuất hiện khi các lớp trừu tượng che khuất hành vi thực tế hoặc khiến người đọc phải tái dựng quá nhiều bước để hiểu kết quả.

Một số dấu hiệu thường gặp:

- Một giá trị tài nguyên được tạo qua nhiều lớp `locals`, module, template và biểu thức lồng nhau.
- Nhiều điều kiện `if`, toán tử điều kiện và giá trị mặc định khiến khó xác định tài nguyên nào sẽ tồn tại trong một môi trường cụ thể.
- Dữ liệu được chuyển đổi qua nhiều cấu trúc map/list, `flatten`, `merge`, `lookup`, `try` hoặc hàm tương tự mà không có mô tả rõ ràng.
- Tên tài nguyên hoặc khóa `for_each` được ghép từ nhiều trường, khiến khó dự đoán địa chỉ tài nguyên trong state.
- Một module có quá nhiều tham số, cờ bật/tắt và trường hợp đặc biệt để phục vụ các nhu cầu khác nhau.
- Mã được sinh tự động nhưng nhóm không dễ xem hoặc kiểm tra đầu ra cuối cùng.
- Thay đổi nhỏ trong dữ liệu đầu vào gây ra một kế hoạch rất lớn hoặc ảnh hưởng đến nhiều tài nguyên không liên quan.

Ví dụ dưới đây minh họa một phép biến đổi lồng nhau. Cấu trúc đầu vào giả định có nhiều môi trường, mỗi môi trường có nhiều dịch vụ, mỗi dịch vụ có số bản sao và một số thuộc tính riêng:

```hcl
locals {
  generated_instances = {
    for item in flatten([
      for env_name, env in var.environments : [
        for service_name, service in env.services : [
          for index in range(service.replicas) : {
            key            = "${env_name}-${service_name}-${index}"
            environment    = env_name
            service        = service_name
            instance_type  = coalesce(try(service.instance_type, null), env.default_instance_type)
            subnet_ids     = try(env.subnets[service.network], [])
            enabled        = env.enabled && service.enabled
          } if env.enabled && service.enabled
        ]
      ]
    ]) : item.key => item
  }
}
```

Biểu thức này có thể hợp lệ trong một thiết kế cụ thể, nhưng người đọc phải hiểu cấu trúc của `var.environments`, thứ tự ba vòng lặp, điều kiện lọc, cách chọn kiểu máy mặc định, cách tra subnet và cách tạo khóa. Nếu các quy tắc này còn được phân tán qua nhiều module, việc truy vết một máy chủ cụ thể sẽ khó hơn nhiều. Khi dữ liệu hoặc điều kiện thay đổi, lỗi có thể chỉ xuất hiện ở một tổ hợp môi trường và dịch vụ ít được kiểm thử.

Kỹ thuật động không tự nó là vấn đề. Vấn đề là chi phí hiểu, kiểm thử và dự đoán hành vi tăng nhanh hơn lợi ích giảm lặp lại.

## 3. Những giới hạn và rủi ro chính

### Khó đọc và khó rà soát

Người rà soát pull request cần hiểu thay đổi sẽ ảnh hưởng đến tài nguyên nào. Nếu giá trị cuối cùng chỉ có thể được suy ra sau nhiều lớp biến đổi, việc đánh giá kế hoạch trở nên chậm và dễ bỏ sót. Những biểu thức ngắn nhưng quá cô đọng cũng có thể đẩy chi phí hiểu mã sang người bảo trì tiếp theo.

Một cấu hình nên làm rõ nguồn gốc của các giá trị quan trọng. Nếu `instance_type` được chọn từ biến, mặc định của môi trường, một bảng ánh xạ theo loại dịch vụ rồi ghi đè bởi cờ tùy chọn, quy tắc đó cần được đơn giản hóa hoặc mô tả rõ ràng.

### Khó dự đoán kế hoạch thay đổi

IaC thường lập kế hoạch từ cấu hình đã được đánh giá, state và thông tin provider. Cấu hình động có thể tạo ra nhiều tài nguyên hoặc địa chỉ tài nguyên thay đổi theo dữ liệu đầu vào. Khi khóa `for_each` không ổn định, một thay đổi nhỏ trong dữ liệu có thể khiến công cụ xem tài nguyên cũ là bị xóa và tài nguyên mới là được tạo.

Điều này đặc biệt đáng chú ý với tài nguyên lưu trữ, cơ sở dữ liệu, quyền truy cập và tài nguyên có địa chỉ phụ thuộc vào khóa. Kế hoạch có thể chứa nhiều thao tác thay thế hoặc xóa dù ý định ban đầu chỉ là đổi tên một dịch vụ.

### Lỗi khó tìm và khó kiểm thử

Một module có nhiều nhánh điều kiện tạo ra nhiều tổ hợp đầu vào. Kiểm tra một môi trường mặc định không chứng minh các nhánh dành cho production, vùng thứ hai hoặc dịch vụ tùy chọn đều đúng. Lỗi có thể xuất hiện khi một trường bị thiếu, một map không có khóa, một danh sách rỗng hoặc hai cờ kết hợp theo cách chưa được dự tính.

Nếu đầu ra được sinh từ template hoặc chương trình bên ngoài, nhóm cần kiểm thử cả dữ liệu đầu vào lẫn cấu hình kết quả. Việc chỉ kiểm tra mã generator chưa đủ nếu đầu ra cuối cùng mới là thứ công cụ IaC sử dụng.

### Phụ thuộc ngầm và khó xác định thứ tự

Một số cấu hình động tạo tên hoặc tham chiếu tài nguyên từ dữ liệu ở nhiều nơi. Khi quan hệ phụ thuộc không được thể hiện rõ bằng tham chiếu, công cụ có thể không suy ra được thứ tự như người viết mong đợi. Việc thêm phụ thuộc tường minh có thể giải quyết một số trường hợp, nhưng lạm dụng nó cũng khiến đồ thị phụ thuộc khó hiểu và có thể tạo chu trình.

### Tăng nguy cơ lỗi bảo mật

Template và dữ liệu đầu vào không được kiểm soát có thể tạo ra quy tắc mạng quá rộng, quyền truy cập dư thừa hoặc cấu hình không an toàn. Giá trị mặc định ẩn có thể vô tình mở cổng, bật dịch vụ hoặc cấp quyền cho một nhóm lớn hơn dự kiến. Bí mật cũng có thể bị đưa vào đầu ra sinh mã, log hoặc state.

Đặc biệt, không nên ghép chuỗi từ dữ liệu không tin cậy vào lệnh shell hoặc template thực thi mà không xác thực và xử lý đúng ngữ cảnh. Cần xác định nguồn dữ liệu, kiểu dữ liệu, miền giá trị và quyền của danh tính thực hiện.

### Khó tái tạo và phụ thuộc vào môi trường chạy

Nếu generator lấy dữ liệu từ API thay đổi theo thời gian, từ biến môi trường trên máy cá nhân hoặc từ phiên bản thư viện không được khóa, cùng một commit có thể sinh ra cấu hình khác nhau ở hai lần chạy. Điều đó làm giảm khả năng tái tạo và gây khó khăn khi điều tra sự cố.

Quy trình cần khóa phiên bản công cụ và provider, quản lý dữ liệu đầu vào, ghi nhận nguồn dữ liệu và tránh phụ thuộc vào trạng thái ngẫu nhiên hoặc không được kiểm soát.

### Chi phí bảo trì và mở rộng

Một module tổng quát có thể bắt đầu đơn giản nhưng dần tích lũy nhiều cờ và ngoại lệ để đáp ứng mọi nhóm. Khi đó, mỗi thay đổi có thể ảnh hưởng đến nhiều trường hợp sử dụng. Người duy trì phải hiểu cả các nhánh không liên quan đến yêu cầu hiện tại, còn người dùng module khó biết tổ hợp tham số nào được hỗ trợ.

## 4. Chọn mức động phù hợp

Nên bắt đầu từ cấu hình tĩnh, dễ đọc, sau đó chỉ thêm tính động khi có một nhu cầu lặp lại rõ ràng. Ví dụ, nếu các môi trường chỉ khác nhau ở vùng triển khai và kích thước máy, biến đầu vào theo môi trường có thể đủ. Không cần tạo một bộ sinh mã tổng quát chỉ để tránh vài dòng cấu hình.

| Nhu cầu | Cách thường phù hợp | Điều cần kiểm soát |
|---|---|---|
| Khác biệt nhỏ giữa dev và prod | Input variables hoặc tệp giá trị riêng | Kiểu dữ liệu, giá trị hợp lệ và mặc định |
| Tạo nhiều tài nguyên cùng loại | `for_each` hoặc `count` | Khóa ổn định, số lượng và tác động lên state |
| Có nhiều khối con cùng cấu trúc | Dynamic block | Đầu vào rõ ràng và giới hạn số khối |
| Nhóm tài nguyên có giao diện dùng chung | Module nhỏ, có trách nhiệm cụ thể | Số tham số, hợp đồng đầu vào/đầu ra và phiên bản |
| Cần kết xuất tệp cấu hình cho ứng dụng | Template có cấu trúc và kiểm tra đầu ra | Escape, xác thực dữ liệu, bí mật và schema đích |
| Quy trình nhiều bước có điều kiện | Pipeline hoặc workflow | Thứ tự, phê duyệt, thử lại và xử lý lỗi |

Một nguyên tắc hữu ích là giữ logic quyết định gần nơi người đọc cần hiểu kết quả. Nếu module chỉ có một người dùng và một trường hợp triển khai, abstraction tổng quát có thể chưa cần thiết. Nếu cùng một mẫu được dùng ổn định ở nhiều nơi, module có thể giảm trùng lặp và tạo chuẩn chung.

## 5. Cách đơn giản hóa cấu hình động

### Làm rõ đầu vào và giới hạn giá trị

Khai báo kiểu dữ liệu cụ thể cho biến, dùng object có trường rõ nghĩa và kiểm tra các giá trị quan trọng. Với Terraform, có thể dùng validation để từ chối giá trị không hợp lệ ngay khi cấu hình được đánh giá.

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "instance_type" {
  type = string

  validation {
    condition     = length(trimspace(var.instance_type)) > 0
    error_message = "instance_type không được để trống."
  }
}
```

Kiểm tra đầu vào giúp lỗi xuất hiện sớm và có thông báo cụ thể. Không nên dùng `try` hoặc giá trị mặc định để che mọi lỗi thiếu dữ liệu. Chỉ đặt mặc định khi có một giá trị an toàn và đúng với ý nghĩa nghiệp vụ.

### Giữ khóa tài nguyên ổn định

Với `for_each`, nên dùng khóa có ý nghĩa và ổn định như tên dịch vụ hoặc mã định danh đã được quản lý. Tránh dùng vị trí trong danh sách làm định danh nếu thứ tự danh sách có thể thay đổi. Khi khóa thay đổi, địa chỉ tài nguyên trong state cũng có thể thay đổi và dẫn đến kế hoạch xóa/tạo mới.

Nếu cần đổi khóa hoặc cấu trúc địa chỉ tài nguyên, hãy xem xét cơ chế `moved` block hoặc thao tác di chuyển state được công cụ hỗ trợ. Kiểm tra kế hoạch sau khi thay đổi để xác nhận công cụ nhận diện đây là di chuyển tài nguyên khi phù hợp.

### Giảm số lớp biến đổi

Tách biểu thức dài thành các `locals` có tên diễn đạt ý nghĩa, nhưng không chia nhỏ đến mức người đọc phải mở quá nhiều nơi. Mỗi local nên biểu diễn một khái niệm có thể giải thích, chẳng hạn `selected_environment`, `application_subnets` hoặc `enabled_services`.

Tránh tạo một local tổng quát chỉ để chuyển đổi qua lại giữa nhiều cấu trúc dữ liệu. Nếu một phép biến đổi cần nhiều lời giải thích hơn chính cấu hình được sinh ra, hãy cân nhắc viết các tài nguyên hoặc module rõ ràng hơn.

### Chia module theo trách nhiệm

Module nên có mục đích cụ thể, giao diện đầu vào/đầu ra ổn định và ít ngoại lệ. Có thể tách module mạng, module máy ứng dụng và module cơ sở dữ liệu nếu chúng có vòng đời hoặc trách nhiệm riêng. Không nên tạo một module khổng lồ với hàng chục cờ tùy chọn để điều khiển mọi loại tài nguyên.

### Giữ đầu ra có thể quan sát

Nếu dùng công cụ sinh mã, hãy lưu hoặc hiển thị cấu hình kết quả trong quy trình build để người rà soát có thể kiểm tra. Ghi nhận phiên bản generator, dữ liệu đầu vào và các tham số đã sử dụng. Đầu ra cần ổn định giữa các lần chạy với cùng một đầu vào.

## 6. Kiểm thử và rà soát cấu hình được sinh

Kiểm thử cấu hình động cần nhiều lớp vì một lần chạy thành công chỉ chứng minh một tổ hợp đầu vào cụ thể đã đi qua quy trình.

1. **Kiểm tra kiểu và validation.** Xác nhận đầu vào có đúng cấu trúc, giá trị nằm trong miền cho phép và trường bắt buộc không bị thiếu.
2. **Kiểm tra định dạng và cú pháp.** Với Terraform, chạy `terraform fmt -check` và `terraform validate` trong môi trường đã khởi tạo phù hợp.
3. **Kiểm tra nhiều trường hợp đầu vào.** Bao gồm dev, staging, production, danh sách rỗng, số lượng biên, dịch vụ bị tắt và trường hợp tùy chọn.
4. **Tạo kế hoạch cho từng môi trường.** Xem tài nguyên được thêm, sửa, thay thế và xóa. Chú ý thay đổi địa chỉ tài nguyên, quyền, mạng và lưu trữ.
5. **Kiểm tra chính sách và bảo mật.** Quét cấu hình sinh ra, xác thực quy tắc mạng, quyền truy cập và việc xử lý bí mật.
6. **Kiểm thử tích hợp ở môi trường phù hợp.** Xác minh tài nguyên được tạo hoạt động như yêu cầu và không làm hỏng thành phần phụ thuộc.
7. **Kiểm tra khả năng tái tạo.** Chạy lại với cùng phiên bản công cụ và cùng đầu vào để xác nhận đầu ra ổn định.

Ví dụ, một module tạo máy chủ theo danh sách dịch vụ cần được kiểm tra khi danh sách có một phần tử, nhiều phần tử và không có phần tử; khi một dịch vụ bị tắt; khi tên dịch vụ thay đổi; và khi môi trường dùng cấu hình mạng khác. Với production, kế hoạch cần được rà soát và phê duyệt trước khi áp dụng.

Không nên chỉ kiểm tra số lượng tài nguyên. Cần xem cả thuộc tính được sinh ra, liên kết giữa tài nguyên, quyền truy cập và các thay đổi ngoài dự kiến. Một kế hoạch tạo đúng số máy chủ nhưng đặt chúng vào subnet sai vẫn là kết quả không đạt.

## 7. Ví dụ: từ cấu hình quá tổng quát đến cấu hình dễ hiểu

Giả sử dev và production chỉ khác kích thước máy và số bản sao. Một cách làm dễ hiểu là khai báo dữ liệu môi trường rõ ràng:

```hcl
variable "environment" {
  type = string
}

locals {
  environment_settings = {
    dev = {
      instance_type  = "t3.small"
      instance_count = 1
    }
    prod = {
      instance_type  = "m6i.large"
      instance_count = 3
    }
  }

  selected_settings = local.environment_settings[var.environment]
}

resource "aws_instance" "app" {
  count         = local.selected_settings.instance_count
  ami           = var.ami_id
  instance_type = local.selected_settings.instance_type
  subnet_id     = aws_subnet.app.id

  tags = {
    Name        = "${var.environment}-app-${count.index + 1}"
    Environment = var.environment
  }
}
```

Định nghĩa này dùng một bảng giá trị theo môi trường, chọn cấu hình một lần rồi sử dụng ở tài nguyên. Người đọc có thể nhận ra dev có một máy nhỏ và prod có ba máy lớn hơn. Trong triển khai thực tế, cần xác thực `var.environment` thuộc tập khóa được hỗ trợ và bổ sung các thuộc tính bảo mật, mạng, lưu trữ theo yêu cầu.

Nếu nhu cầu phát triển thành nhiều loại dịch vụ với quy tắc riêng, có thể tách thành các module theo trách nhiệm hoặc các cấu hình môi trường có cấu trúc rõ ràng. Không nên ngay lập tức biến mọi khác biệt thành một ngôn ngữ cấu hình riêng có nhiều tầng kế thừa, điều kiện và template nếu nhóm chưa có nhu cầu đủ lớn để duy trì nó.

## 8. Nguyên tắc thiết kế thực tế

- **Ưu tiên sự rõ ràng.** Người khác cần hiểu tài nguyên được tạo và lý do tạo mà không phải lần theo quá nhiều lớp mã.
- **Chỉ trừu tượng hóa phần lặp lại ổn định.** Tạo module khi có ranh giới trách nhiệm và giao diện có thể duy trì.
- **Giữ dữ liệu có cấu trúc.** Dùng kiểu dữ liệu cụ thể, tên trường rõ nghĩa và validation cho đầu vào.
- **Ổn định định danh tài nguyên.** Chọn khóa `for_each` có ý nghĩa, hạn chế thay đổi địa chỉ tài nguyên ngoài dự kiến.
- **Không che lỗi bằng mặc định tùy tiện.** Giá trị mặc định cần an toàn và được giải thích; dữ liệu bắt buộc phải báo lỗi khi thiếu.
- **Kiểm tra đầu ra thực tế.** Rà soát plan và cấu hình sau sinh, không chỉ đọc mã generator.
- **Bảo vệ dữ liệu nhạy cảm.** Kiểm soát bí mật trong biến, template, log, đầu ra và state.
- **Tái tạo được kết quả.** Khóa phiên bản công cụ và provider, quản lý dữ liệu đầu vào và tránh phụ thuộc không kiểm soát vào môi trường chạy.
- **Giữ khả năng truy vết.** Lưu lịch sử thay đổi, kết quả kiểm tra, kế hoạch và thông tin về phiên bản cấu hình.

Sinh cấu hình động là công cụ hữu ích để giảm lặp lại và quản lý nhiều môi trường. Tuy nhiên, mức độ linh hoạt cần tương xứng với nhu cầu thực tế. Khi cấu hình trở nên khó đọc, khó kiểm thử hoặc khó dự đoán tác động, hãy giảm số lớp biến đổi, làm rõ đầu vào và chia nhỏ trách nhiệm. Một định nghĩa IaC tốt giúp nhóm nhìn thấy trạng thái hạ tầng sẽ được tạo ra, hiểu được thay đổi trước khi áp dụng và duy trì khả năng tái tạo trong suốt vòng đời vận hành.
