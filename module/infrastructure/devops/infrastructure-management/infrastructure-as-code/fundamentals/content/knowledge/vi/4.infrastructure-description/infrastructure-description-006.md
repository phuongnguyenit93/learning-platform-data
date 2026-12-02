# Thể hiện điều kiện và số lượng tài nguyên mà vẫn dễ kiểm tra

Khi mô tả hạ tầng bằng Infrastructure as Code (IaC), một môi trường có thể cần số lượng tài nguyên khác nhau tùy mục đích sử dụng. Môi trường thử nghiệm có thể chỉ cần một máy chủ, môi trường sản xuất cần nhiều máy chủ; một thành phần có thể chỉ được tạo khi tính năng được bật; một tài nguyên mạng có thể cần nhiều quy tắc cấu hình theo danh sách đầu vào.

IaC cung cấp các cách biểu đạt điều kiện và số lượng để mô hình hóa những khác biệt đó. Nếu sử dụng hợp lý, cấu hình có thể tái sử dụng giữa các môi trường mà vẫn thể hiện rõ tài nguyên nào sẽ được tạo. Nếu biểu thức quá phức tạp, danh tính tài nguyên thay đổi khó đoán hoặc số lượng phụ thuộc vào giá trị chưa biết, kế hoạch thay đổi sẽ khó đọc và khó kiểm soát.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, mục tiêu là mô tả trạng thái hạ tầng mong muốn theo cách nhất quán, có thể rà soát và áp dụng an toàn qua quy trình CI/CD. Bài viết dùng cú pháp gần Terraform/HCL để minh họa; tên thuộc tính và khả năng hỗ trợ cụ thể còn phụ thuộc công cụ IaC và provider.

## 1. Hai câu hỏi cần trả lời khi mô tả tài nguyên

Trước khi viết biểu thức, hãy xác định:

1. **Tài nguyên có cần tồn tại hay không?** Ví dụ, môi trường phát triển có thể không cần bộ cân bằng tải công khai, trong khi môi trường sản xuất cần có.
2. **Cần bao nhiêu bản sao và mỗi bản sao có cấu hình gì?** Ví dụ, mỗi vùng triển khai có một mạng con, hoặc mỗi dịch vụ có một nhóm quy tắc riêng.

Hai câu hỏi này tương ứng với hai kiểu điều khiển thường gặp:

- **Điều kiện:** chọn một giá trị hoặc bật/tắt một phần cấu hình dựa trên biểu thức Boolean.
- **Số lượng/tập hợp:** tạo nhiều thể hiện của một tài nguyên hoặc khối cấu hình từ một số đếm, danh sách, tập hợp hay bản đồ dữ liệu.

Nên tách dữ liệu đầu vào, quy tắc quyết định và định nghĩa tài nguyên thành các phần dễ nhận biết. Người đọc cần hiểu được vì sao một tài nguyên xuất hiện và có bao nhiêu thể hiện trước khi xem chi tiết từng thuộc tính.

## 2. Biểu thức điều kiện

Biểu thức điều kiện (conditional expression) chọn một trong hai giá trị dựa trên một điều kiện đúng hoặc sai. Trong HCL, dạng phổ biến là:

```hcl
condition ? value_if_true : value_if_false
```

Ví dụ, chọn kích thước máy chủ theo môi trường:

```hcl
variable "environment" {
  type = string
}

locals {
  instance_size = var.environment == "production" ? "large" : "small"
}
```

Khi `environment` là `production`, `instance_size` nhận `large`; trong trường hợp còn lại, giá trị là `small`. Quy tắc được đặt ở một nơi và có thể được sử dụng trong nhiều thuộc tính tài nguyên.

### Điều kiện cần rõ ràng và có kiểu dữ liệu phù hợp

Điều kiện nên biểu đạt một quy tắc nghiệp vụ cụ thể, chẳng hạn `enable_public_endpoint`, thay vì lặp lại một biểu thức dài ở nhiều vị trí. Hai nhánh của biểu thức điều kiện cần có kiểu dữ liệu tương thích để công cụ xác định được kiểu kết quả.

Ví dụ:

```hcl
variable "enable_public_endpoint" {
  type    = bool
  default = false
}

locals {
  public_cidr = var.enable_public_endpoint ? "0.0.0.0/0" : null
}
```

Giá trị `null` có thể biểu thị việc không cấu hình thuộc tính tùy chọn, nếu schema của tài nguyên cho phép. Không phải thuộc tính nào cũng chấp nhận `null`; cần kiểm tra tài liệu của công cụ và provider. Với thuộc tính bắt buộc, hãy xác định một giá trị hợp lệ ở cả hai nhánh hoặc tách tài nguyên theo điều kiện.

### Tránh lồng nhiều điều kiện khó đọc

Biểu thức lồng nhau có thể ngắn hơn nhưng khó kiểm tra:

```hcl
# Khó đọc khi số nhánh tăng
locals {
  size = var.environment == "production" ? "large" : (
    var.environment == "staging" ? "medium" : "small"
  )
}
```

Khi có nhiều trường hợp, cân nhắc dùng bản đồ tra cứu hoặc biểu thức `lookup` với giá trị mặc định:

```hcl
locals {
  size_by_environment = {
    development = "small"
    staging     = "medium"
    production  = "large"
  }

  instance_size = lookup(
    local.size_by_environment,
    var.environment,
    "small"
  )
}
```

Cách này làm rõ tập giá trị hợp lệ và giúp người rà soát nhìn thấy chính sách theo môi trường. Nếu môi trường không hợp lệ phải bị từ chối thay vì dùng mặc định, hãy thêm validation cho biến đầu vào.

## 3. Tạo hoặc bỏ qua một tài nguyên bằng `count`

Trong Terraform, meta-argument `count` xác định số thể hiện của một resource hoặc module. Nó thường nhận một số nguyên không âm. Đặt `count` bằng `0` nghĩa là không tạo thể hiện nào; đặt bằng `1` nghĩa là tạo một thể hiện.

Ví dụ bật hoặc tắt một địa chỉ IP công cộng:

```hcl
variable "enable_public_ip" {
  type    = bool
  default = false
}

resource "example_public_ip" "app" {
  count = var.enable_public_ip ? 1 : 0

  name = "app-public-ip"
}

output "public_ip_id" {
  value = var.enable_public_ip ? example_public_ip.app[0].id : null
}
```

Khi `enable_public_ip` là `false`, resource không có thể hiện nào. Khi là `true`, resource có một thể hiện. Vì resource sử dụng `count`, tham chiếu đến nó có dạng danh sách và thể hiện duy nhất được truy cập bằng chỉ số `[0]`.

Điều kiện dùng cho `count` cần xác định được trong giai đoạn lập kế hoạch. Trong Terraform, công cụ phải biết số lượng thể hiện trước khi thực hiện các thao tác tạo hoặc cập nhật từ xa. Vì vậy, không thể dựa vào một ID hoặc thuộc tính chỉ có sau khi apply để quyết định `count` của resource.

### `count` với nhiều thể hiện

Khi cần tạo một số lượng bản sao giống nhau, có thể dùng `count` cùng với `count.index`:

```hcl
variable "worker_count" {
  type    = number
  default = 2

  validation {
    condition     = var.worker_count >= 0 && floor(var.worker_count) == var.worker_count
    error_message = "worker_count phải là số nguyên không âm."
  }
}

resource "example_worker" "pool" {
  count = var.worker_count

  name = "worker-${count.index + 1}"
}
```

Với `worker_count = 2`, công cụ tạo hai thể hiện có địa chỉ logic tương ứng `example_worker.pool[0]` và `example_worker.pool[1]`. `count.index` bắt đầu từ `0`, nên ví dụ cộng `1` để tên hiển thị bắt đầu từ `worker-1`.

`count` phù hợp khi các thể hiện có cấu trúc tương tự và có thể nhận dạng ổn định bằng vị trí. Nếu danh sách thay đổi thứ tự hoặc xóa một phần tử ở giữa, chỉ số của các phần tử phía sau có thể thay đổi. Điều đó có thể làm địa chỉ thể hiện thay đổi và dẫn đến kế hoạch thay thế hoặc điều chỉnh tài nguyên ngoài dự kiến.

## 4. Tạo tài nguyên theo khóa với `for_each`

Khi mỗi thể hiện có một danh tính riêng, `for_each` thường dễ kiểm soát hơn `count`. Trong Terraform, `for_each` có thể nhận một map hoặc một set các chuỗi. Mỗi phần tử được định danh bằng khóa hoặc giá trị chuỗi của nó.

Ví dụ tạo mạng con theo tên vùng:

```hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    zone       = string
  }))

  default = {
    app_a = {
      cidr_block = "10.30.1.0/24"
      zone       = "zone-a"
    }
    app_b = {
      cidr_block = "10.30.2.0/24"
      zone       = "zone-b"
    }
  }
}

resource "example_subnet" "app" {
  for_each = var.subnets

  name       = each.key
  cidr_block = each.value.cidr_block
  zone       = each.value.zone
}
```

Trong ví dụ:

- `each.key` là khóa như `app_a` hoặc `app_b`;
- `each.value` là đối tượng chứa CIDR và zone tương ứng;
- địa chỉ thể hiện có dạng `example_subnet.app["app_a"]`;
- thêm hoặc xóa một khóa chỉ tác động đến thể hiện mang khóa đó, miễn là các khóa còn lại được giữ nguyên.

Với `for_each`, khóa cần ổn định và có thể biết ở thời điểm lập kế hoạch. Giá trị thuộc tính bên trong map có thể chứa dữ liệu chỉ biết sau khi apply nếu khóa đã xác định và cấu trúc vẫn hợp lệ. Không nên dùng ID được cấp phát sau khi tạo tài nguyên làm khóa `for_each` cho chính một nhóm tài nguyên cần được tạo trong cùng lượt áp dụng.

### Chọn `count` hay `for_each`?

| Tiêu chí | `count` | `for_each` |
|---|---|---|
| Đầu vào | Số nguyên không âm | Map hoặc set chuỗi |
| Định danh thể hiện | Chỉ số từ `0` | Khóa map hoặc phần tử set |
| Trường hợp phù hợp | Bật/tắt hoặc tạo N bản sao tương tự | Tạo các thể hiện có tên/khóa riêng |
| Ảnh hưởng khi danh sách thay đổi | Chèn/xóa giữa danh sách có thể làm đổi chỉ số | Thay đổi một khóa thường chỉ ảnh hưởng thể hiện mang khóa đó |
| Cách tham chiếu | `resource.example[0]` | `resource.example["key"]` |

Quy tắc lựa chọn thực tế:

- Dùng `count = condition ? 1 : 0` cho một tài nguyên tùy chọn.
- Dùng `count` khi số lượng là điều quan trọng và các thể hiện không cần danh tính riêng ngoài chỉ số.
- Dùng `for_each` khi mỗi tài nguyên có tên, vai trò hoặc cấu hình riêng cần duy trì qua các lần thay đổi.
- Không chuyển từ `count` sang `for_each` tùy tiện trên tài nguyên đang tồn tại; việc thay đổi địa chỉ thể hiện cần được lập kế hoạch và di chuyển state theo hướng dẫn của công cụ.

## 5. Sinh các khối lồng nhau bằng `dynamic`

Một số tài nguyên có các khối cấu hình lặp lại bên trong, ví dụ nhiều quy tắc ingress trong một nhóm bảo mật hoặc nhiều cấu hình đĩa trong một máy chủ. Trong Terraform, `dynamic` có thể tạo các nested block từ một tập dữ liệu.

Ví dụ tạo các quy tắc ingress từ biến đầu vào:

```hcl
variable "ingress_rules" {
  type = map(object({
    port        = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    https = {
      port        = 443
      protocol    = "tcp"
      cidr_blocks = ["10.30.0.0/16"]
    }
    health = {
      port        = 8080
      protocol    = "tcp"
      cidr_blocks = ["10.40.0.0/16"]
    }
  }
}

resource "example_security_group" "app" {
  name = "app-security-group"

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      description = ingress.key
      from_port   = ingress.value.port
      to_port     = ingress.value.port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
```

Khối `dynamic` tạo các khối con `ingress` theo từng phần tử trong `ingress_rules`. Nó giúp giảm lặp mã khi cấu trúc của các khối con giống nhau và dữ liệu có thể biểu diễn thành một tập hợp.

`dynamic` không tạo resource độc lập. Nó chỉ sinh các nested block mà schema của resource cha hỗ trợ. Nếu mỗi phần tử cần vòng đời, quyền quản lý hoặc phụ thuộc độc lập, hãy xem xét mô hình hóa thành resource riêng nếu provider cung cấp loại tài nguyên phù hợp.

Không nên dùng `dynamic` chỉ để làm cấu hình ngắn hơn khi số khối ít và cố định. Các khối viết tường minh đôi khi dễ đọc và dễ rà soát hơn.

## 6. Chuẩn hóa dữ liệu trước khi lặp

Biến đầu vào thường được cung cấp từ nhiều môi trường hoặc hệ thống khác nhau. Có thể dùng `locals` để chuẩn hóa dữ liệu trước khi truyền cho `count`, `for_each` hoặc `dynamic`.

Ví dụ, chuyển danh sách tên dịch vụ thành map có khóa ổn định:

```hcl
variable "service_names" {
  type    = set(string)
  default = ["api", "worker"]
}

locals {
  services = {
    for name in var.service_names : name => {
      service_name = name
      port         = name == "api" ? 8080 : 9090
    }
  }
}

resource "example_service_config" "service" {
  for_each = local.services

  name = each.value.service_name
  port = each.value.port
}
```

Trong ví dụ, `locals.services` tạo một map với khóa là tên dịch vụ. Resource sử dụng map này để mỗi dịch vụ có địa chỉ ổn định. Quy tắc gán cổng được viết một lần trong biểu thức chuyển đổi dữ liệu.

Khi chuẩn hóa dữ liệu, nên giữ phép biến đổi đơn giản, đặt tên thể hiện ý nghĩa và tránh tạo ra nhiều tầng map/list khó theo dõi. Nếu một biểu thức cần nhiều bước giải thích, tách nó thành nhiều local có tên rõ ràng.

## 7. Xác thực điều kiện và số lượng

Biểu thức hợp lệ về cú pháp vẫn có thể tạo ra hạ tầng không mong muốn. Cần kiểm tra dữ liệu đầu vào và các điều kiện có ý nghĩa vận hành.

Các kiểm tra thường dùng gồm:

- số lượng là số nguyên không âm và nằm trong giới hạn được phép;
- khóa trong map không rỗng và tuân thủ quy ước đặt tên;
- môi trường chỉ nhận các giá trị đã hỗ trợ;
- các CIDR không chồng lấn ngoài dự kiến;
- danh sách vùng hoặc subnet phù hợp với số lượng bản sao;
- bật endpoint công khai phải đi kèm danh sách nguồn truy cập được phê duyệt.

Với Terraform, có thể dùng `validation` trong biến để kiểm tra đầu vào:

```hcl
variable "environment" {
  type = string

  validation {
    condition = contains(
      ["development", "staging", "production"],
      var.environment
    )
    error_message = "environment phải là development, staging hoặc production."
  }
}
```

Các điều kiện liên quan đến tài nguyên có thể dùng precondition hoặc postcondition khi phù hợp với phiên bản và loại đối tượng được hỗ trợ. Ví dụ, trước khi tạo cấu hình mạng, có thể kiểm tra CIDR hoặc quan hệ giữa các thuộc tính. Sau khi tạo, có thể xác nhận một thuộc tính đáp ứng điều kiện vận hành.

Đối với điều kiện ảnh hưởng đến an toàn hoặc chi phí, nên có kiểm tra ở pipeline và bước xem xét kế hoạch. Không dựa duy nhất vào việc người viết nhớ đặt biến đúng.

## 8. Giữ kế hoạch thay đổi dễ đọc

Kế hoạch IaC là tài liệu để người vận hành hiểu trước những gì sẽ thay đổi. Khi dùng điều kiện và lặp, người rà soát cần có khả năng trả lời nhanh:

- Có bao nhiêu thể hiện sẽ được tạo, cập nhật hoặc xóa?
- Vì sao một tài nguyên bị bỏ qua hoặc được bật lên?
- Khóa hoặc chỉ số nào xác định từng thể hiện?
- Thay đổi đầu vào có làm đổi danh tính tài nguyên hay không?
- Có giá trị nào chỉ biết sau khi apply khiến kế hoạch chưa thể thể hiện đầy đủ không?

Một số nguyên tắc giúp kế hoạch dễ hiểu:

1. **Dùng biến Boolean có tên rõ nghĩa.** `enable_private_endpoint` dễ hiểu hơn một biểu thức so sánh lặp lại ở nhiều resource.
2. **Tập trung quy tắc dùng chung trong locals.** Đặt tên cho giá trị đã chuẩn hóa và biểu thức điều kiện để tránh lặp logic.
3. **Ưu tiên khóa ổn định.** Dùng `for_each` khi các thể hiện có danh tính nghiệp vụ như `api`, `worker`, `zone-a`.
4. **Giữ cấu trúc dữ liệu đơn giản.** Một map có cấu trúc object rõ ràng thường dễ kiểm tra hơn nhiều danh sách song song phải ghép bằng chỉ số.
5. **Giới hạn lồng ghép.** Tránh nhiều tầng điều kiện, comprehension và `dynamic` trong cùng một biểu thức.
6. **Xem xét kế hoạch trước khi áp dụng.** Kiểm tra địa chỉ tài nguyên, số lượng, thuộc tính thay đổi và các thao tác destroy/replace.
7. **Không che giấu thay đổi danh tính.** Nếu thay đổi cách định địa chỉ tài nguyên, lập kế hoạch migration state và đánh giá tác động trước khi triển khai.

Nếu kế hoạch hiển thị nhiều thay đổi ngoài dự kiến, hãy dừng để tìm nguyên nhân. Kiểm tra dữ liệu đầu vào, thứ tự danh sách, khóa `for_each`, điều kiện và state trước khi chấp thuận áp dụng.

## 9. Giới hạn quan trọng với giá trị chưa biết khi chạy

Không phải mọi giá trị đều có thể dùng để quyết định số lượng tài nguyên. Công cụ cần biết trước tập thể hiện cần quản lý để xây dựng kế hoạch và địa chỉ tài nguyên.

Trong Terraform:

- giá trị `count` phải xác định được trước khi thực hiện thao tác từ xa;
- các khóa của map hoặc phần tử của set dùng cho `for_each` phải xác định được ở thời điểm lập kế hoạch;
- giá trị bên trong map có thể chứa thuộc tính chưa biết nếu khóa đã biết và công cụ có thể xác định tập thể hiện;
- dữ liệu nhạy cảm không nên dùng làm khóa `for_each`, vì khóa xuất hiện trong địa chỉ tài nguyên và kế hoạch.

Ví dụ, nếu ID của một mạng chỉ được cấp sau khi tạo, không dùng ID đó làm khóa `for_each` cho nhóm mạng con trong cùng một lượt áp dụng. Thay vào đó, dùng khóa logic đã biết như tên subnet, rồi tham chiếu ID mạng trong giá trị cấu hình:

```hcl
resource "example_subnet" "app" {
  for_each = {
    app_a = "10.50.1.0/24"
    app_b = "10.50.2.0/24"
  }

  network_id = example_network.main.id
  name       = each.key
  cidr_block = each.value
}
```

Ở đây, các khóa `app_a` và `app_b` đã biết khi lập kế hoạch. `network_id` có thể chưa biết đến khi mạng được tạo, nhưng không ảnh hưởng đến việc xác định số lượng và danh tính mạng con.

Nếu công cụ báo không thể xác định số lượng hoặc khóa ở thời điểm lập kế hoạch, hãy tìm cách tách phần dữ liệu quyết định tập tài nguyên thành đầu vào đã biết trước. Chỉ chia triển khai thành nhiều lượt khi phụ thuộc thực sự yêu cầu điều đó và đã có quy trình quản lý state, phê duyệt phù hợp.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao gây khó khăn | Cách cải thiện |
|---|---|---|
| Dùng `count` cho danh sách có phần tử thường xuyên thêm/xóa ở giữa | Chỉ số của các thể hiện phía sau có thể đổi, dẫn đến thay đổi địa chỉ tài nguyên | Dùng `for_each` với khóa ổn định |
| Dùng ID runtime làm khóa `for_each` | Công cụ không biết tập khóa khi lập kế hoạch | Dùng khóa logic đã biết trước và đặt ID runtime ở giá trị thuộc tính |
| Lặp lại biểu thức điều kiện dài ở nhiều resource | Quy tắc có thể lệch nhau khi chỉnh sửa | Đưa quy tắc vào local hoặc biến có tên rõ nghĩa |
| Lồng quá nhiều toán tử điều kiện | Khó xác định nhánh nào đang được chọn | Dùng map tra cứu, validation hoặc tách biểu thức thành local |
| Dùng `dynamic` cho một vài khối cố định | Cấu hình khó đọc hơn so với khai báo trực tiếp | Viết tường minh khi số khối ít và ổn định |
| Quên resource dùng `count` được tham chiếu như danh sách | Tham chiếu thiếu chỉ số có thể không hợp lệ hoặc không thể hiện rõ trường hợp không tồn tại | Xử lý rõ trường hợp `0` hoặc `1` thể hiện khi tham chiếu |
| Chấp thuận kế hoạch mà không kiểm tra thao tác destroy/replace | Có thể xóa hoặc thay thế tài nguyên quan trọng | Rà soát địa chỉ, số lượng và tác động trước khi apply |

## 11. Quy trình thực hành đề xuất

Khi bổ sung điều kiện hoặc số lượng vào một cấu hình IaC, có thể làm theo trình tự:

1. Xác định tài nguyên nào là tùy chọn và tài nguyên nào cần nhiều thể hiện.
2. Chọn kiểu dữ liệu đầu vào: Boolean cho bật/tắt, số nguyên cho số lượng, map/set cho tập thể hiện có danh tính.
3. Đặt tên biến và khóa theo ý nghĩa nghiệp vụ; xác định rõ giá trị nào phải biết trước khi lập kế hoạch.
4. Chuẩn hóa dữ liệu bằng locals nếu cần; giữ biểu thức ngắn và có thể đọc độc lập.
5. Thêm validation cho miền giá trị và các điều kiện quan trọng.
6. Chạy định dạng, xác thực và tạo kế hoạch bằng công cụ IaC.
7. Rà soát số lượng, địa chỉ thể hiện, thay đổi thuộc tính và thao tác xóa/thay thế.
8. Chỉ áp dụng theo quy trình phê duyệt; sau đó xác minh tài nguyên thực tế và state.

## 12. Tự kiểm tra

Với một module triển khai ứng dụng ở môi trường phát triển và sản xuất, hãy trả lời:

- Thành phần nào cần bật/tắt theo môi trường? Điều kiện đó được đặt tên và kiểm tra ở đâu?
- Thành phần nào chỉ khác nhau về số lượng? `count` có phù hợp hay mỗi thể hiện cần một khóa riêng để dùng `for_each`?
- Nếu danh sách đầu vào thay đổi thứ tự hoặc xóa một phần tử, địa chỉ tài nguyên có thay đổi không?
- Các khối cấu hình lặp là nested block hay resource độc lập? Có nên dùng `dynamic` không?
- Những khóa và số lượng nào đã biết ở bước lập kế hoạch? Có giá trị runtime nào đang được dùng sai để quyết định số thể hiện không?
- Kế hoạch thay đổi có thể cho người rà soát biết rõ tài nguyên nào được tạo, cập nhật, xóa hoặc thay thế không?

Khi trả lời được các câu hỏi này, bạn có thể thể hiện điều kiện và số lượng tài nguyên theo cách dễ đọc, duy trì danh tính ổn định qua các lần thay đổi và giúp người vận hành đánh giá kế hoạch IaC trước khi áp dụng.
