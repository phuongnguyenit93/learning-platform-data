# Kiểm tra thay đổi hợp đồng trước khi nâng cấp thành phần

Module IaC giúp nhóm đóng gói cấu hình hạ tầng thành thành phần có thể tái sử dụng. Một module có thể tạo mạng, máy chủ, cụm dịch vụ hoặc một nền tảng ứng dụng hoàn chỉnh. Khi nhiều môi trường và nhóm cùng sử dụng module, thay đổi bên trong module có thể ảnh hưởng đến nhiều nơi mà người phát triển module không trực tiếp vận hành.

Để nâng cấp an toàn, cần hiểu **hợp đồng (contract)** mà thành phần cung cấp cho người dùng: đầu vào nào được chấp nhận, đầu ra nào được cam kết, hành vi nào được duy trì và những điều kiện nào phải đúng khi sử dụng. Thay đổi hợp đồng có thể làm cấu hình của caller không còn hợp lệ, khiến tài nguyên bị thay thế hoặc làm ứng dụng nhận giá trị khác dù mã gọi module không đổi.

Trong module DEVOPS_IAC_FUNDAMENTALS, kiểm tra hợp đồng là bước quan trọng khi tái sử dụng cấu hình, quản lý dependency và rà soát plan. Nó giúp nhóm phát hiện ảnh hưởng tới consumer trước khi phát hành phiên bản mới hoặc áp dụng thay đổi vào môi trường đang chạy.

## 1. Hợp đồng của một thành phần IaC gồm những gì?

Hợp đồng là tập các cam kết mà thành phần đưa ra cho bên sử dụng. Với một module Terraform, hợp đồng không chỉ là danh sách biến đầu vào. Nó còn bao gồm:

- **Đầu vào:** tên biến, kiểu dữ liệu, giá trị mặc định, validation, ý nghĩa và điều kiện sử dụng.
- **Đầu ra:** tên output, kiểu và cấu trúc giá trị, ý nghĩa, độ ổn định và mức nhạy cảm.
- **Hành vi:** tài nguyên nào được tạo, cập nhật hoặc xóa; quy tắc đặt tên; quan hệ phụ thuộc; chính sách mạng, bảo mật, sao lưu và lưu trữ.
- **Điều kiện tương thích:** phiên bản Terraform, provider, module phụ thuộc và nền tảng được hỗ trợ.
- **Vòng đời tài nguyên:** địa chỉ resource, định danh thực tế, quy tắc thay thế và cách chuyển state khi cấu trúc thay đổi.
- **Yêu cầu vận hành:** quyền cần có, secret cần cung cấp, khả năng chạy lại, cách xử lý lỗi và tín hiệu kiểm tra sau triển khai.

Ví dụ, module mạng có thể công bố biến **cidr_block**, **subnet_count** và **enable_nat**, đồng thời xuất **network_id** và danh sách **subnet_ids**. Caller có thể phụ thuộc vào tên output, kiểu dữ liệu và ý nghĩa của chúng. Nếu module đổi **subnet_ids** từ danh sách ID sang danh sách object chứa ID và vùng, cấu hình caller tham chiếu trực tiếp có thể không còn hoạt động.

Hợp đồng cũng có thể tồn tại ở các lớp khác. Provider có schema tài nguyên và data source; API nền tảng có request, response, trạng thái và quy tắc lỗi; script hoặc pipeline có tham số và mã thoát. Khi module bao bọc các lớp này, thay đổi ở lớp dưới có thể trở thành thay đổi hợp đồng của module.

## 2. Vì sao phải kiểm tra hợp đồng trước khi nâng cấp?

Một thay đổi nội bộ không nhất thiết làm thay đổi hợp đồng. Ví dụ, module có thể đổi cách tổ chức file hoặc tách local value mà vẫn giữ nguyên đầu vào, đầu ra và hành vi quan sát được. Ngược lại, một thay đổi chỉ gồm một dòng cũng có thể phá vỡ consumer nếu nó đổi tên output hoặc thay đổi địa chỉ tài nguyên.

Các rủi ro thường gặp:

1. **Caller không còn tương thích:** biến bị xóa, đổi tên hoặc đổi kiểu khiến cấu hình gọi module lỗi khi validate.
2. **Giá trị hiệu lực thay đổi:** default mới làm máy có kích thước khác, mạng có phạm vi khác hoặc chính sách bảo mật thay đổi.
3. **Tài nguyên bị thay thế:** thay đổi thuộc tính bất biến hoặc địa chỉ resource có thể dẫn đến destroy/create.
4. **Output thay đổi cấu trúc:** module downstream không còn đọc được giá trị theo đường dẫn cũ.
5. **Provider thay đổi hành vi:** cùng cấu hình nhưng provider mới chuẩn hóa giá trị khác hoặc xử lý thuộc tính khác.
6. **Ảnh hưởng ngoài dự kiến:** module được dùng ở nhiều môi trường hoặc repository mà nhóm phát triển không biết đầy đủ.

Kiểm tra hợp đồng giúp phát hiện những rủi ro này trước khi cập nhật dependency hoặc apply. Plan cho biết công cụ dự định thay đổi tài nguyên nào; contract review giải thích vì sao thay đổi đó có thể ảnh hưởng tới người sử dụng thành phần.

## 3. Phân biệt thay đổi tương thích và thay đổi phá vỡ

Một cách phân loại hữu ích là xem thay đổi từ góc nhìn của caller hiện có.

| Loại thay đổi | Ví dụ | Ảnh hưởng thường gặp |
| --- | --- | --- |
| Bổ sung tùy chọn tương thích | Thêm input có default hợp lý; thêm output mới không làm đổi output cũ | Caller cũ thường tiếp tục hoạt động |
| Sửa lỗi không đổi cam kết | Sửa lỗi tính toán để kết quả đúng với hợp đồng đã công bố | Có thể làm giá trị thực tế thay đổi so với hành vi lỗi trước đây; cần đánh giá |
| Thay đổi hành vi mặc định | Đổi default số replica, vùng, mã hóa hoặc chính sách truy cập | Cấu hình caller không đổi nhưng kết quả triển khai có thể khác |
| Thay đổi phá vỡ (breaking) | Xóa/đổi tên input hoặc output; đổi kiểu; thêm input bắt buộc | Caller hiện tại có thể không validate hoặc không hoạt động |
| Thay đổi vòng đời tài nguyên | Đổi resource address hoặc thuộc tính buộc thay thế | Có thể cần migration state hoặc tạo lại tài nguyên |
| Thay đổi dependency | Nâng phiên bản provider hoặc module phụ thuộc | Có thể thay đổi schema, plan và cách đọc state |

Không nên chỉ dựa vào việc mã có biên dịch hay validate thành công để kết luận thay đổi tương thích. Một default mới có thể không làm caller lỗi nhưng vẫn gây thay đổi lớn về chi phí, bảo mật hoặc tính sẵn sàng.

### 3.1. Thay đổi đầu vào

Giả sử phiên bản đầu của module có biến:

~~~hcl
variable "instance_type" {
  type        = string
  description = "Loại máy chủ"
  default     = "small"
}
~~~

Nếu đổi tên biến thành **machine_type**, mọi caller đang truyền **instance_type** cần được cập nhật. Nếu bỏ default và biến trở thành bắt buộc, caller trước đây không truyền giá trị sẽ không còn hợp lệ.

Thay đổi kiểu dữ liệu cũng có thể phá vỡ hợp đồng:

~~~hcl
# Trước đây
variable "subnet_ids" {
  type = list(string)
}

# Phiên bản mới đổi sang cấu trúc object
variable "subnets" {
  type = list(object({
    id   = string
    zone = string
  }))
}
~~~

Đây có thể là mô hình dữ liệu tốt hơn cho phiên bản mới, nhưng caller cần chuyển đổi dữ liệu và cập nhật tham chiếu. Nếu cần chuyển tiếp, có thể duy trì input cũ trong một giai đoạn, đánh dấu deprecated trong tài liệu và xác định thời điểm loại bỏ.

### 3.2. Thay đổi đầu ra

Output thường được caller dùng để nối các module hoặc cấu hình ứng dụng. Xóa output, đổi tên hoặc đổi cấu trúc của nó có thể làm các module downstream hỏng.

Ví dụ, caller đang sử dụng:

~~~hcl
module "network" {
  source = "../modules/network"
}

module "application" {
  source    = "../modules/application"
  subnet_id = module.network.subnet_ids[0]
}
~~~

Nếu phiên bản mới đổi **subnet_ids** thành **subnets** và mỗi phần tử là object, caller cần thay đổi cách tham chiếu. Trong trường hợp có thể, nên thêm output mới trước, giữ output cũ trong giai đoạn chuyển tiếp và công bố lịch ngừng hỗ trợ.

### 3.3. Thay đổi giá trị mặc định

Thay đổi default thường được xem là tương thích về mặt cú pháp nhưng có thể thay đổi hành vi. Ví dụ:

- Default mã hóa chuyển từ tắt sang bật.
- Số replica mặc định tăng từ một lên ba.
- Loại máy mặc định chuyển sang cấu hình lớn hơn.
- Quy tắc truy cập mặc định thu hẹp hoặc mở rộng.
- Chính sách lưu giữ dữ liệu thay đổi.

Những thay đổi này có thể ảnh hưởng đến chi phí, khả năng truy cập, dung lượng hoặc việc thay thế tài nguyên. Release note cần nêu rõ default cũ và mới, điều kiện áp dụng và cách caller giữ hành vi cũ nếu cần.

## 4. Thay đổi địa chỉ resource và state

Hợp đồng của module còn bao gồm danh tính tài nguyên mà Terraform quản lý. Địa chỉ resource có thể thay đổi khi nhóm đổi tên resource, chuyển resource vào module con hoặc thay đổi cấu trúc **for_each/count**.

Ví dụ, resource cũ:

~~~hcl
resource "example_network" "main" {
  name = var.name
}
~~~

được chuyển thành:

~~~hcl
module "network_core" {
  source = "./network-core"
  name   = var.name
}
~~~

Ngay cả khi tài nguyên nền tảng vẫn là cùng một mạng, địa chỉ quản lý trong state đã thay đổi. Nếu Terraform không được hướng dẫn ánh xạ địa chỉ cũ sang địa chỉ mới, plan có thể đề xuất xóa tài nguyên cũ và tạo tài nguyên mới.

Trong những trường hợp hỗ trợ, có thể dùng **moved block** để khai báo việc chuyển địa chỉ:

~~~hcl
moved {
  from = example_network.main
  to   = module.network_core.example_network.main
}
~~~

**moved block** giúp Terraform chuyển ánh xạ state cho resource tương ứng. Nó không làm cho mọi thay đổi đều an toàn: nếu thuộc tính tài nguyên cũng thay đổi theo cách buộc thay thế, plan vẫn có thể đề xuất thay thế. Cần kiểm tra chính xác địa chỉ cũ, địa chỉ mới, phiên bản Terraform hỗ trợ và kết quả plan.

Không nên xem **moved block** là cách sửa mọi khác biệt state. Nếu tài nguyên đã được tạo ngoài Terraform hoặc state không có ánh xạ cũ, cần quy trình import hoặc phục hồi riêng. Trước khi migration, cần sao lưu state và bảo đảm không có tiến trình khác cùng ghi state.

## 5. Hợp đồng của provider và API phụ thuộc

Một module tái sử dụng thường gọi provider để tạo tài nguyên trên nền tảng. Vì vậy, contract review cần xét cả dependency:

- Provider có còn hỗ trợ resource và data source đang dùng không?
- Kiểu thuộc tính, giá trị hợp lệ hoặc default có thay đổi không?
- Thuộc tính nào đã deprecated hoặc bị loại bỏ?
- Thay đổi schema có yêu cầu nâng cấp state không?
- API nền tảng có đổi hành vi, giới hạn, trạng thái hoặc quy tắc lỗi không?
- Phiên bản provider mới có yêu cầu phiên bản Terraform khác không?

Ví dụ, module có thể khai báo **enable_encryption = true**, nhưng provider mới đổi cách biểu diễn chính sách mã hóa hoặc bổ sung thuộc tính bắt buộc. Cấu hình cũ có thể không còn đủ để tạo tài nguyên. Trong tình huống khác, provider vẫn chấp nhận cấu hình nhưng đọc lại giá trị mặc định mới từ API, làm plan hiển thị thay đổi.

Không phải mọi thay đổi API đều được phản ánh ngay trong schema provider. Dịch vụ đích có thể cập nhật chính sách hoặc hành vi ở phía máy chủ. Với thuộc tính quan trọng, cần kiểm tra giá trị hiệu lực qua API hoặc policy độc lập sau khi triển khai.

## 6. Tìm tất cả consumer trước khi thay đổi

Một module dùng chung có thể được gọi từ nhiều môi trường, repository hoặc nhóm. Người sửa module cần xác định phạm vi sử dụng trước khi phát hành.

Một quy trình tìm consumer có thể gồm:

1. Tìm các tham chiếu đến source module trong các cấu hình mà nhóm quản lý.
2. Xác định phiên bản hoặc Git ref mà từng caller đang dùng.
3. Ghi nhận input được truyền và output được tham chiếu.
4. Phân loại caller theo môi trường và mức độ quan trọng.
5. Xác định consumer có thể nâng cấp ngay, cần chuyển đổi hoặc cần duy trì phiên bản cũ.

Không nên giả định rằng chỉ những caller trong cùng repository mới phụ thuộc module. Nếu module được phát hành lên registry nội bộ hoặc dùng qua Git, cần kiểm tra danh sách dự án sử dụng và thông tin phát hành.

Một bảng tương thích đơn giản giúp theo dõi:

| Consumer | Phiên bản hiện tại | Input/output bị ảnh hưởng | Hành động |
| --- | --- | --- | --- |
| staging | 1.4.0 | Dùng output subnet_ids | Thử nâng cấp và chạy integration test |
| production | 1.3.2 | Truyền instance_type | Giữ phiên bản hiện tại đến khi hoàn tất chuyển đổi |
| sandbox | Git tag v1.4.0 | Không dùng output bị đổi | Xác minh plan trước khi nâng cấp |

Thông tin cụ thể cần lấy từ repository và hệ thống phát hành của tổ chức. Bảng trên chỉ minh họa cách ghi nhận tác động.

## 7. Kiểm thử hợp đồng của module

Kiểm thử hợp đồng xác minh rằng thành phần tiếp tục đáp ứng những cam kết đã công bố. Nên kiểm tra cả tính hợp lệ của cấu hình, đầu ra, hành vi tài nguyên và cách consumer tích hợp.

### 7.1. Kiểm tra giao diện đầu vào

- Các biến công khai có tên và kiểu dữ liệu đúng như tài liệu không?
- Default có phù hợp và không gây thay đổi ngoài ý muốn không?
- Validation có chấp nhận giá trị hợp lệ và từ chối giá trị sai không?
- Các biến bắt buộc có thông báo lỗi rõ ràng khi bị thiếu không?
- Giá trị null, danh sách rỗng và object thiếu thuộc tính được xử lý ra sao?

### 7.2. Kiểm tra đầu ra

- Output có tồn tại và giữ đúng tên không?
- Kiểu dữ liệu, cấu trúc và ý nghĩa có ổn định không?
- Output có trả đúng ID hoặc endpoint của tài nguyên được tạo không?
- Giá trị nhạy cảm có được đánh dấu phù hợp và có cần xuất ra hay không?
- Các module downstream có thể sử dụng output mà không cần truy cập nội bộ module không?

### 7.3. Kiểm tra hành vi và plan

Với mỗi phiên bản module, nên kiểm tra:

- Plan ban đầu có tạo đúng nhóm tài nguyên dự kiến không?
- Apply lần đầu có tạo hạ tầng theo yêu cầu không?
- Plan lần thứ hai có ổn định khi không có thay đổi đầu vào không?
- Thay đổi input có gây update hay replace đúng như tài liệu không?
- Tắt một tính năng có xóa tài nguyên hoặc mở rộng quyền ngoài dự kiến không?
- Migration địa chỉ resource có giữ nguyên tài nguyên thực tế không?

Plan lần thứ hai không có thay đổi ngoài dự kiến là một tín hiệu hữu ích về tính lặp an toàn. Tuy nhiên, vẫn cần kiểm tra các tác động phụ của script và hệ thống bên ngoài mà plan không thể quan sát.

### 7.4. Kiểm thử consumer thực tế

Một module có thể vượt qua test nội bộ nhưng vẫn phá vỡ caller do caller dùng một cách kết hợp input/output mà tác giả module không dự đoán. Vì vậy, nên có ít nhất một cấu hình consumer đại diện được kiểm thử cùng phiên bản mới.

Ví dụ, nếu module mạng xuất **subnet_ids** để module ứng dụng dùng, bài kiểm thử cần gọi cả hai module và xác minh kết nối hoặc cấu hình tham chiếu vẫn hợp lệ. Kiểm thử này chứng minh hợp đồng giữa hai thành phần trong ngữ cảnh sử dụng thực tế.

## 8. Quy trình nâng cấp thành phần an toàn

Một quy trình nâng cấp có thể chia thành các bước sau:

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi module/provider"] --> B["So sánh hợp đồng cũ và mới"]
    B --> C["Phân loại tương thích và breaking change"]
    C --> D["Tìm consumer và dependency"]
    D --> E["Kiểm thử module và consumer"]
    E --> F["Tạo plan, rà soát state và tác động"]
    F --> G{"Đã đủ điều kiện phát hành?"}
    G -->|Chưa| H["Sửa đổi hoặc lập kế hoạch migration"]
    H --> B
    G -->|Đã| I["Phát hành phiên bản và hướng dẫn nâng cấp"]
    I --> J["Nâng cấp từng môi trường"]
    J --> K["Kiểm thử và theo dõi"]
~~~

Trình tự thực hiện chi tiết:

1. **Ghi nhận hợp đồng hiện tại.** Lưu danh sách input, output, default, validation, dependency và hành vi tài nguyên.
2. **Mô tả thay đổi.** Nêu rõ trường nào thêm, sửa, xóa; hành vi nào đổi; tài nguyên nào có thể thay thế.
3. **Phân loại mức tương thích.** Xác định thay đổi có phá vỡ caller hoặc làm thay đổi hành vi mặc định không.
4. **Tìm consumer.** Lập danh sách caller và xác định phiên bản đang sử dụng.
5. **Thiết kế đường chuyển tiếp.** Nếu breaking change, cân nhắc giữ input/output cũ trong một phiên bản chuyển tiếp, cung cấp migration guide hoặc phát hành major version.
6. **Chạy kiểm thử hợp đồng.** Kiểm tra module, consumer đại diện, plan và các trường hợp biên.
7. **Rà soát state và plan.** Sao lưu state theo quy trình; xem kỹ create, update, replace, destroy và các thao tác migration.
8. **Phát hành có ghi nhận.** Gắn version hoặc tag bất biến, cập nhật tài liệu và release note.
9. **Nâng cấp theo từng môi trường.** Thử nghiệm ở môi trường ít rủi ro trước, sau đó mới mở rộng.
10. **Xác minh sau nâng cấp.** Kiểm tra trạng thái tài nguyên, policy, kết nối, sức khỏe dịch vụ và drift.

Không nên gộp nhiều thay đổi hợp đồng lớn vào một lần nâng cấp nếu chúng có thể được tách riêng. Khi một plan đề xuất thay thế tài nguyên quan trọng, cần đánh giá thời gian gián đoạn, dữ liệu, backup, DNS, kết nối và phương án rollback trước khi apply.

## 9. Phiên bản và chính sách deprecation

Semantic Versioning (SemVer) là quy ước phổ biến để truyền đạt mức độ thay đổi của thành phần có phiên bản:

- **PATCH:** sửa lỗi tương thích, không chủ ý thay đổi hợp đồng công khai.
- **MINOR:** bổ sung chức năng theo cách tương thích ngược.
- **MAJOR:** thay đổi phá vỡ hợp đồng hoặc yêu cầu caller chuyển đổi.

SemVer chỉ hữu ích khi nhóm định nghĩa rõ phạm vi public contract và tuân thủ quy ước phát hành. Một thay đổi default có thể không làm caller lỗi nhưng vẫn có ảnh hưởng lớn; nhóm cần công bố rõ thay đổi hành vi và đánh giá mức độ ảnh hưởng thay vì chỉ nhìn số phiên bản.

Deprecation là quá trình thông báo một input, output hoặc hành vi sẽ ngừng được hỗ trợ trong tương lai. Một chính sách deprecation tốt nên:

- Nêu rõ thành phần bị deprecated và phương án thay thế.
- Giải thích lý do và tác động.
- Duy trì hỗ trợ trong khoảng chuyển tiếp đã công bố nếu có thể.
- Có cảnh báo hoặc kiểm tra giúp caller phát hiện cách dùng cũ.
- Công bố phiên bản dự kiến loại bỏ và hướng dẫn migration.

Không nên loại bỏ ngay một output hoặc input đang được sử dụng nếu chưa đánh giá consumer. Khi cần loại bỏ vì lý do bảo mật hoặc lỗi nghiêm trọng, cần nêu rõ thời hạn và phương án xử lý khẩn cấp.

## 10. Ví dụ: nâng cấp module mạng đổi cấu trúc output

Giả sử module mạng phiên bản 1.x xuất:

~~~hcl
output "subnet_ids" {
  value = [for subnet in example_subnet.private : subnet.id]
}
~~~

Module ứng dụng sử dụng phần tử đầu tiên:

~~~hcl
subnet_id = module.network.subnet_ids[0]
~~~

Ở phiên bản 2.x, nhóm muốn xuất thêm thông tin vùng và đổi output thành danh sách object:

~~~hcl
output "subnets" {
  value = [
    for subnet in example_subnet.private : {
      id   = subnet.id
      zone = subnet.availability_zone
    }
  ]
}
~~~

Đây là thay đổi cấu trúc output và có thể phá vỡ caller đang dùng subnet_ids. Một lộ trình chuyển tiếp an toàn có thể là:

1. Thêm output subnets mới trong phiên bản chuyển tiếp.
2. Giữ subnet_ids cũ để caller hiện tại tiếp tục hoạt động.
3. Cập nhật tài liệu, ví dụ và cảnh báo deprecation.
4. Chuyển caller sang module.network.subnets[0].id.
5. Chạy validate, plan và integration test cho từng consumer.
6. Chỉ loại bỏ subnet_ids trong major version đã công bố.

Nếu thay đổi output đi kèm việc chuyển resource vào module con, cần kiểm tra địa chỉ state và dùng moved block khi phù hợp. Việc giữ output cũ không tự giải quyết migration resource address.

## 11. Checklist review trước khi nâng cấp

- Đã xác định đầy đủ input, output, default, validation và hành vi công khai của thành phần chưa?
- Thay đổi nào chỉ là nội bộ, thay đổi nào ảnh hưởng caller?
- Có input hoặc output bị xóa, đổi tên, đổi kiểu hay đổi cấu trúc không?
- Default mới có làm thay đổi bảo mật, chi phí, hiệu năng hoặc tính sẵn sàng không?
- Có resource address hoặc thuộc tính nào có thể khiến tài nguyên bị thay thế không?
- Provider, module phụ thuộc và phiên bản công cụ có thay đổi không?
- Đã tìm các consumer và phiên bản họ đang sử dụng chưa?
- Kiểm thử hợp đồng và kiểm thử consumer đại diện đã đạt chưa?
- Plan có chứa thao tác create, replace hoặc destroy ngoài dự kiến không?
- State đã được sao lưu và migration đã được kiểm tra chưa?
- Release note có nêu breaking change, deprecation và cách chuyển đổi không?
- Có kế hoạch nâng cấp từng môi trường, xác minh sau apply và rollback không?

## Kết luận

Hợp đồng của thành phần IaC gồm đầu vào, đầu ra, default, validation, hành vi tài nguyên, dependency và cam kết vận hành. Thay đổi có thể tương thích về cú pháp nhưng vẫn làm thay đổi kết quả hạ tầng; đổi địa chỉ resource hoặc schema có thể ảnh hưởng state và dẫn tới thay thế tài nguyên.

Trước khi nâng cấp module hoặc provider, cần so sánh hợp đồng cũ và mới, phân loại breaking change, tìm consumer, kiểm thử tích hợp và rà soát plan cùng state. Phiên bản, release note và chính sách deprecation giúp caller chuyển đổi có kế hoạch. Khi thay đổi được kiểm tra từ góc nhìn của cả thành phần lẫn consumer, cấu hình tái sử dụng mới có thể phát triển mà không gây bất ngờ cho môi trường đang vận hành.
