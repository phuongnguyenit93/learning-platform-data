# Tránh module tổng quát với quá nhiều cờ điều kiện

Module IaC giúp đóng gói tài nguyên và quy tắc cấu hình để nhiều môi trường hoặc ứng dụng có thể dùng lại. Tuy nhiên, một module tổng quát có quá nhiều cờ điều kiện dễ trở thành một tập hợp các nhánh cấu hình khó hiểu. Người gọi phải biết tổ hợp cờ nào hợp lệ, người duy trì phải kiểm thử nhiều biến thể và một thay đổi cho trường hợp này có thể làm hỏng trường hợp khác.

Trong Infrastructure as Code (IaC), mục tiêu của tái sử dụng là giảm lặp mã và làm rõ trách nhiệm. Module tốt cung cấp một giao diện nhỏ, thể hiện một năng lực có ý nghĩa và có hành vi dễ dự đoán. Module không nên cố gắng đáp ứng mọi kiến trúc bằng cách thêm liên tục các biến boolean.

## 1. Module tổng quát với nhiều cờ điều kiện là gì?

Một cờ điều kiện (*conditional flag*) thường là biến boolean như `enable_database`, `use_spot_instances`, `create_public_endpoint` hoặc `enable_backup`. Module dùng các biến này để quyết định tạo tài nguyên nào, chọn cấu hình nào hoặc bật/tắt hành vi nào.

Một vài cờ có thể hữu ích. Ví dụ, `enable_deletion_protection` có ý nghĩa rõ nếu module luôn tạo cùng một loại database và cờ chỉ điều khiển một thuộc tính bảo vệ. Vấn đề xuất hiện khi nhiều cờ độc lập cùng quyết định cấu trúc và trách nhiệm của module.

Ví dụ giao diện bắt đầu phình to:

```hcl
module "application" {
  source = "../../modules/application"

  name                   = "orders"
  enable_database        = true
  enable_cache           = false
  enable_queue           = true
  create_public_endpoint = true
  use_private_subnets    = true
  enable_backup          = true
  enable_replication     = false
  use_spot_instances     = false
  enable_autoscaling     = true
  enable_monitoring      = true
}
```

Module này có thể đang cố gắng quản lý ứng dụng, database, cache, queue, mạng, backup, replication, compute và monitoring cùng lúc. Người gọi phải hiểu rất nhiều chi tiết nội bộ để sử dụng nó an toàn.

## 2. Vì sao quá nhiều cờ làm module khó duy trì?

### Số tổ hợp cấu hình tăng nhanh

Với `n` cờ boolean độc lập, số tổ hợp lý thuyết là:

\[
2^n
\]

| Số cờ boolean | Số tổ hợp lý thuyết |
|---:|---:|
| 2 | 4 |
| 4 | 16 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1.024 |

Không phải mọi tổ hợp đều hợp lệ hoặc cần được hỗ trợ, nhưng module phải xử lý rõ những tổ hợp bị cấm. Ví dụ, `enable_replication = true` có thể yêu cầu `enable_database = true`; `create_public_endpoint = true` có thể không tương thích với `use_private_subnets = true` trong một thiết kế cụ thể. Nếu quy tắc này chỉ tồn tại trong suy nghĩ của người viết module, lỗi sẽ xuất hiện ở plan hoặc khi triển khai.

### Giao diện không còn phản ánh một trách nhiệm rõ ràng

Một module tên `application` có thể tạo mạng, IAM, database, cache, queue và máy chủ. Khi một nhóm chỉ muốn sửa cấu hình backup database, họ phải đọc và hiểu cả những phần không liên quan. Quyền apply cũng có thể phải bao gồm nhiều nhóm tài nguyên hơn mức cần thiết.

### Giá trị mặc định che giấu quyết định kiến trúc

Một cờ có `default = false` có thể âm thầm bỏ qua một thành phần mà ứng dụng cần. Một cờ có `default = true` có thể tạo tài nguyên công khai, tốn chi phí hoặc có quyền rộng ngoài ý muốn. Khi module có nhiều cờ, người gọi khó biết giá trị nào cần khai báo tường minh và giá trị nào có thể để mặc định.

### Output và trạng thái trở nên khó dự đoán

Nếu database chỉ được tạo khi `enable_database = true`, output `database_endpoint` có thể là `null` ở một số trường hợp. Các module gọi phải kiểm tra điều kiện trước khi sử dụng. Nếu nhiều output phụ thuộc vào nhiều cờ, giao diện module sẽ có nhiều giá trị tùy chọn và nhiều trạng thái có thể xảy ra.

### Kiểm thử và review trở nên nặng nề

Người duy trì phải kiểm tra các nhánh tạo/xóa tài nguyên, thuộc tính thay thế, output và phụ thuộc trong nhiều cấu hình. Một thay đổi ở nhánh cache có thể vô tình ảnh hưởng nhánh database vì chúng dùng chung local, dynamic block hoặc điều kiện lồng nhau. Review cũng khó xác định module đang được dùng theo tổ hợp nào ở từng môi trường.

## 3. Nhận diện module đang bị tổng quát hóa quá mức

Các dấu hiệu thường gặp:

- Tên module chung chung như `application`, `platform` hoặc `service`, nhưng module tạo nhiều loại tài nguyên có vòng đời khác nhau.
- Có nhiều biến boolean với tiền tố `enable_`, `use_`, `create_` hoặc `manage_`.
- Một số tổ hợp cờ không hợp lệ và cần nhiều validation để chặn.
- Nhiều khối `count` và `for_each` phụ thuộc vào các biểu thức boolean lồng nhau.
- Output thường là `null`, danh sách rỗng hoặc object có trường chỉ tồn tại trong một số biến thể.
- Module gọi phải truyền nhiều cờ chỉ để tạo một thành phần đơn giản.
- Một thay đổi nhỏ yêu cầu chạy ma trận kiểm thử rộng vì có nhiều nhánh tương tác.
- Tài liệu phải liệt kê nhiều tổ hợp “nếu bật A thì phải bật B, trừ khi C”.
- Các nhóm khác nhau muốn fork module hoặc sao chép mã vì không thể sử dụng giao diện hiện tại một cách an toàn.

Không có một ngưỡng số lượng cờ cố định cho mọi module. Hai hoặc ba cờ có thể đã quá nhiều nếu chúng điều khiển các trách nhiệm không liên quan; một module có nhiều thuộc tính cấu hình vẫn có thể hợp lý nếu tất cả cùng mô tả một tài nguyên hoặc một năng lực thống nhất.

## 4. Ví dụ về thiết kế khó dùng

Giả sử một module `application_stack` có trách nhiệm tạo compute, database và cache. Mã bên trong có thể trông như sau:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_cache" {
  type    = bool
  default = false
}

variable "enable_replication" {
  type    = bool
  default = false
}

variable "use_spot_instances" {
  type    = bool
  default = false
}

resource "aws_db_instance" "main" {
  count = var.enable_database ? 1 : 0

  # Cấu hình database
  identifier = "${var.name}-db"
  # ...
}

resource "aws_db_instance" "replica" {
  count = var.enable_database && var.enable_replication ? 1 : 0

  # Cấu hình replica
  # ...
}
```

Điều kiện `enable_database && enable_replication` thể hiện một ràng buộc, nhưng chưa giải quyết được mọi vấn đề:

- Nếu bật replication nhưng tắt database, module âm thầm không tạo replica. Người gọi có thể mong đợi lỗi rõ ràng.
- Module compute và cache vẫn nằm trong cùng giao diện dù không liên quan đến vòng đời database.
- Output database phải xử lý trường hợp không có instance.
- Khi thay đổi cấu trúc database, nhóm phải kiểm tra cả các nhánh compute/cache có chia sẻ biến hoặc điều kiện hay không.

Có thể thêm validation để ngăn tổ hợp sai:

```hcl
variable "enable_database" {
  type    = bool
  default = false
}

variable "enable_replication" {
  type    = bool
  default = false

  validation {
    condition     = !var.enable_replication || var.enable_database
    error_message = "Replication chỉ được bật khi database được bật."
  }
}
```

Validation giúp thông báo lỗi sớm hơn, nhưng nếu một module có nhiều ràng buộc tương tự thì đó có thể là dấu hiệu các trách nhiệm nên được tách ra.

Ví dụ validation trên tham chiếu `enable_database` từ khối khai báo biến khác, vì vậy cần Terraform 1.9 trở lên. Với phiên bản cũ hơn, hãy kiểm tra tương thích của biểu thức validation hoặc đặt điều kiện liên quan ở cấp cấu hình gọi bằng cơ chế phù hợp của phiên bản đang dùng.

## 5. Tách module theo năng lực và vòng đời

Một cách thiết kế thường dễ hiểu hơn là tạo module chuyên trách cho từng năng lực có ý nghĩa, sau đó kết hợp chúng ở root module hoặc một module composition mỏng.

```text
modules/
  application-compute/
  database/
  cache/
  queue/
  network/
  workload-identity/
live/
  production/
    orders/
      main.tf
```

Root module `production/orders` quyết định thành phần nào cần tồn tại và truyền dữ liệu giữa các module:

```hcl
module "network" {
  source = "../../../modules/network"

  name       = "orders-production"
  cidr_block = var.vpc_cidr
}

module "compute" {
  source = "../../../modules/application-compute"

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
  min_size   = 2
  max_size   = 6
}

module "database" {
  source = "../../../modules/database"

  name      = "orders-production"
  subnet_ids = module.network.database_subnet_ids
  backup_retention_days = 14
}

module "cache" {
  source = "../../../modules/cache"

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
}
```

Root module thể hiện rõ hệ thống production cần compute, database và cache. Module `database` không cần biết ứng dụng có dùng cache hay queue; module `cache` không cần biết database có bật replication hay không. Thay đổi một năng lực có thể được review và kiểm thử tập trung hơn.

Nếu một thành phần thực sự tùy chọn, có thể điều khiển việc gọi module ở root module bằng `count` hoặc `for_each`. Khi đó, quyết định kiến trúc nằm ở lớp composition, nơi có đầy đủ ngữ cảnh của môi trường:

```hcl
variable "enable_cache" {
  description = "Có triển khai cache cho môi trường này hay không"
  type        = bool
  default     = false
}

module "cache" {
  source = "../../../modules/cache"
  count  = var.enable_cache ? 1 : 0

  name       = "orders-production"
  subnet_ids = module.network.private_subnet_ids
}
```

Đây là một cờ có ý nghĩa rõ: nó quyết định có dùng năng lực cache ở môi trường này hay không. Module cache vẫn tập trung vào trách nhiệm cache, không cần chứa nhiều nhánh để biến thành module database hoặc queue.

## 6. Dùng cấu hình có cấu trúc thay cho một túi cờ

Không phải mọi khác biệt đều cần tách thành module riêng. Nếu các thuộc tính cùng mô tả một tài nguyên, có thể gom chúng thành một object có cấu trúc và validation rõ ràng.

Ví dụ, cấu hình backup của một database có thể được nhóm lại:

```hcl
variable "backup" {
  description = "Cấu hình sao lưu cho database"
  type = object({
    enabled         = bool
    retention_days  = number
    preferred_window = string
  })

  default = {
    enabled          = true
    retention_days   = 7
    preferred_window = "03:00-04:00"
  }

  validation {
    condition = (
      var.backup.retention_days >= 1 &&
      var.backup.retention_days <= 35
    )
    error_message = "retention_days phải nằm trong khoảng 1 đến 35."
  }
}
```

Object này có liên kết ngữ nghĩa: các trường cùng mô tả chính sách backup. Người gọi có thể hiểu và review như một đơn vị. Tuy nhiên, gom nhiều cờ không liên quan vào một object lớn cũng chỉ chuyển sự phức tạp từ nhiều biến sang một biến; cấu trúc dữ liệu chỉ hữu ích khi các trường có quan hệ thực sự.

Với nhiều thành phần cùng loại, dùng `map(object(...))` hoặc `list(object(...))` có thể phù hợp hơn việc tạo một biến boolean cho từng bản sao. Ví dụ, danh sách node group có thể mô tả tên, loại máy, số lượng và subnet cho từng nhóm. Không nên dùng object động để che giấu nhiều chế độ kiến trúc hoàn toàn khác nhau.

## 7. Khi nào nên giữ cờ điều kiện?

Boolean không phải lúc nào cũng là dấu hiệu thiết kế xấu. Có thể giữ một cờ khi tất cả điều kiện sau phù hợp:

- Cờ điều khiển một hành vi nhỏ, có phạm vi rõ trong trách nhiệm của module.
- Bật/tắt không làm thay đổi bản chất hoặc giao diện chính của module.
- Cả hai trạng thái đều có ý nghĩa và được hỗ trợ chính thức.
- Giá trị mặc định an toàn, dễ hiểu và được ghi rõ.
- Output và phụ thuộc không trở nên mơ hồ khi cờ thay đổi.
- Các trạng thái có thể được kiểm thử mà không cần ma trận tổ hợp quá lớn.

Ví dụ, module database có thể có `deletion_protection_enabled` vì đó là thuộc tính bảo vệ của database. Module compute có thể có `enable_detailed_monitoring` nếu nó chỉ điều khiển một khả năng giám sát của nhóm compute. Nhưng nếu module compute có thêm `enable_database`, `enable_cache`, `enable_dns`, `enable_vpn` và `enable_backup`, giao diện đã vượt khỏi trách nhiệm compute.

Khi một cờ điều khiển sự tồn tại của một năng lực lớn, hãy cân nhắc để root module quyết định có gọi module chuyên trách đó hay không.

## 8. Chọn giữa module riêng, wrapper và composition

Có một số cách tổ chức khi nhiều môi trường hoặc ứng dụng cần cấu hình gần giống nhau:

| Cách tổ chức | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Module chuyên trách | Thành phần có trách nhiệm và vòng đời riêng | Giữ giao diện nhỏ, input/output rõ |
| Composition ở root module | Hệ thống cần kết hợp nhiều năng lực tùy theo môi trường | Root module thể hiện kiến trúc; tránh lặp quá nhiều wiring |
| Wrapper module theo biến thể | Có một số mẫu triển khai được chuẩn hóa, ví dụ `web-service` và `worker-service` | Wrapper nên mỏng, không sao chép toàn bộ logic tài nguyên |
| Object cấu hình có cấu trúc | Các thuộc tính cùng mô tả một tài nguyên hoặc chính sách | Không biến object thành túi tùy chọn không liên quan |
| Module tổng quát | Các biến thể thực sự chia sẻ cùng vòng đời và hành vi cốt lõi | Cần giới hạn số nhánh và kiểm thử rõ mọi biến thể được hỗ trợ |

Ví dụ, `web-service` và `worker-service` có thể cùng sử dụng module `application-compute`, nhưng mỗi wrapper chọn cấu hình mạng, load balancer hoặc autoscaling phù hợp. Nếu hai biến thể khác nhau sâu về vòng đời và quyền truy cập, module riêng thường dễ hiểu hơn một module duy nhất có nhiều cờ.

## 9. Refactor module đang có quá nhiều cờ

Không nên xóa hàng loạt cờ ngay lập tức vì module có thể đang được nhiều root module sử dụng. Hãy chuyển đổi theo từng bước:

1. **Lập danh sách cách sử dụng hiện tại:** tìm các root module đang gọi module, giá trị cờ thực tế và tài nguyên được tạo ở mỗi trường hợp.
2. **Nhóm cờ theo trách nhiệm:** xác định cờ nào cùng mô tả compute, database, network, backup hoặc monitoring.
3. **Tìm các tổ hợp đang được dùng:** phân biệt biến thể hợp lệ trong thực tế với tổ hợp chỉ tồn tại về mặt lý thuyết.
4. **Xác định ranh giới mới:** tách module theo năng lực, quyền sở hữu hoặc vòng đời khác nhau; giữ phần dùng chung ở module nhỏ hơn.
5. **Tạo giao diện mới:** định nghĩa input/output rõ ràng, default an toàn và validation cho các điều kiện thật sự cần thiết.
6. **Chuyển từng consumer:** cập nhật một root module hoặc một môi trường, tạo plan và review tài nguyên dự kiến bị thay thế hoặc tạo lại.
7. **So sánh hành vi:** xác nhận cấu hình mới tạo cùng trạng thái mong muốn, không vô tình xóa dữ liệu hoặc thay đổi quyền truy cập.
8. **Ngừng giao diện cũ:** chỉ bỏ cờ và module cũ khi tất cả consumer đã chuyển và phiên bản tương thích đã được xử lý.

Nếu module được phát hành qua registry, nên dùng phiên bản mới cho thay đổi giao diện có thể phá vỡ tương thích. Không nên đổi giao diện module đang dùng trong production mà không có kế hoạch migration và review plan của từng consumer.

## 10. Kiểm thử module có giao diện đơn giản

Giao diện nhỏ giúp giảm số trường hợp cần kiểm thử, nhưng vẫn cần kiểm tra các hành vi quan trọng:

- Kiểm tra đầu vào bắt buộc, kiểu dữ liệu, validation và giá trị biên.
- Kiểm tra module tạo đúng tài nguyên và phụ thuộc khi nhận cấu hình hợp lệ.
- Kiểm tra cờ tùy chọn nếu có: bật và tắt phải cho kết quả dự kiến.
- Kiểm tra output có kiểu và ý nghĩa ổn định.
- Kiểm tra plan khi nâng cấp module, đặc biệt là thay thế hoặc xóa tài nguyên.
- Kiểm tra chính sách bảo mật, mã hóa, backup và quyền truy cập.
- Kiểm thử composition ở root module để xác nhận các module phối hợp đúng.

Pipeline có thể chạy format, validate, lint, kiểm tra policy, test module và plan cho các root module bị ảnh hưởng. Nếu module dùng chung, cần xác định consumer liên quan để kiểm thử tương thích. Không cần chạy mọi tổ hợp boolean không được hỗ trợ; cần định nghĩa rõ tổ hợp hợp lệ và chặn những tổ hợp không hợp lệ bằng validation.

## 11. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Một module tạo network, compute, database và cache bằng nhiều cờ | Trách nhiệm và vòng đời bị trộn | Tách module theo năng lực và kết hợp ở root module |
| Boolean lồng nhau trong nhiều `count`/`for_each` | Khó đọc và khó dự đoán tài nguyên nào tồn tại | Đưa quyết định composition lên lớp gọi, giảm nhánh bên trong module |
| Cờ có default tạo tài nguyên nhạy cảm | Người gọi không nhận ra hành vi mặc định | Dùng default an toàn hoặc yêu cầu đầu vào tường minh |
| Nhiều output chỉ có giá trị trong một số chế độ | Module gọi phải xử lý nhiều trường hợp null | Tách giao diện theo năng lực hoặc xuất object có schema rõ |
| Dùng một object chứa hàng chục thuộc tính không liên quan | Giao diện vẫn phức tạp nhưng khó nhận ra hơn | Chia object theo tài nguyên hoặc chính sách có quan hệ |
| Sao chép module thành nhiều bản gần giống | Các bản sửa lỗi không đồng bộ | Tách phần dùng chung có ý nghĩa và dùng wrapper mỏng |
| Thêm cờ mới để đáp ứng từng yêu cầu riêng lẻ | Module tiếp tục phình to | Đánh giá trách nhiệm và vòng đời trước khi mở rộng giao diện |

## 12. Danh sách kiểm tra trước khi thêm một cờ mới

- [ ] Cờ này có điều khiển một hành vi thuộc trách nhiệm chính của module không?
- [ ] Hai trạng thái bật/tắt đều có ý nghĩa và được hỗ trợ không?
- [ ] Giá trị mặc định có an toàn và dễ dự đoán không?
- [ ] Cờ có phụ thuộc vào cờ khác hoặc tạo tổ hợp không hợp lệ không?
- [ ] Có thể mô hình hóa lựa chọn ở root module bằng composition không?
- [ ] Một module chuyên trách hoặc wrapper mỏng có làm giao diện rõ hơn không?
- [ ] Output và state có ổn định giữa các trạng thái không?
- [ ] Có thể kiểm thử các biến thể được hỗ trợ mà không tạo ma trận quá lớn không?
- [ ] Thay đổi giao diện có ảnh hưởng consumer hiện tại hoặc yêu cầu migration không?

Tái sử dụng cấu hình hiệu quả đến từ việc nhận diện phần thực sự chung và đóng gói nó với một trách nhiệm rõ ràng. Khi module tập trung vào một năng lực, root module chịu trách nhiệm kết hợp các năng lực theo môi trường và cờ điều kiện chỉ được dùng cho những lựa chọn có ý nghĩa, mã IaC sẽ dễ đọc, dễ kiểm thử và dễ thay đổi hơn mà không làm tăng rủi ro ghi đè hoặc triển khai ngoài dự kiến.
