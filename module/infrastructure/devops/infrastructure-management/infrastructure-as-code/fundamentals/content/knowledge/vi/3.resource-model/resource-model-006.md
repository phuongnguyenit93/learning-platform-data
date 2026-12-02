# Giá trị mặc định của công cụ, nhà cung cấp và dịch vụ đích

Khi mô tả hạ tầng bằng Infrastructure as Code (IaC), không phải thuộc tính nào cũng xuất hiện rõ trong mã nguồn. Một số giá trị được khai báo trong module, một số do công cụ hoặc provider tự điền, và một số chỉ được nền tảng đích quyết định khi nhận yêu cầu tạo tài nguyên. Vì vậy, hai cấu hình trông giống nhau vẫn có thể tạo ra hạ tầng khác nhau nếu chúng chạy với phiên bản công cụ, provider, môi trường hoặc chính sách dịch vụ khác nhau.

Giá trị mặc định (default value) giúp giảm phần cấu hình lặp lại và làm cho việc sử dụng module thuận tiện hơn. Tuy nhiên, một giá trị mặc định cũng là một quyết định cấu hình. Nếu người viết không biết nó đến từ đâu, giá trị thực tế có thể bị che khuất, thay đổi theo thời gian hoặc khác với điều nhóm vận hành dự đoán.

Trong module DEVOPS_IAC_FUNDAMENTALS, hiểu nguồn gốc của giá trị mặc định giúp nhóm mô tả trạng thái mong muốn rõ ràng, quản lý phụ thuộc và state chính xác hơn, rà soát kế hoạch thay đổi, và tái tạo môi trường nhất quán qua CI/CD.

## 1. Giá trị mặc định là gì?

Giá trị mặc định là giá trị được sử dụng khi người gọi không cung cấp giá trị cụ thể cho một tham số hoặc thuộc tính. Giá trị này có thể được xác định trong mã nguồn, trong công cụ, trong provider hoặc ở dịch vụ đích.

Ví dụ, một module tạo máy ảo có thể cho phép người dùng bỏ qua kích thước máy. Module sẽ chọn một kích thước mặc định. Nếu module không chọn, provider có thể dùng giá trị mặc định của nó. Nếu provider cũng không gửi thuộc tính đó tới API, dịch vụ đích có thể tự áp dụng quy tắc của dịch vụ.

Điểm cần phân biệt là:

- **Giá trị được khai báo:** người viết chỉ định trực tiếp trong mã hoặc đầu vào.
- **Giá trị mặc định của module:** module chọn thay người gọi khi đầu vào bị bỏ qua.
- **Giá trị mặc định của công cụ hoặc provider:** công cụ hoặc provider điền hay suy ra giá trị trong quá trình xử lý cấu hình.
- **Giá trị mặc định của dịch vụ đích:** API hoặc nền tảng áp dụng khi yêu cầu không chỉ định thuộc tính.
- **Giá trị hiệu lực:** giá trị cuối cùng thực sự được dùng cho tài nguyên trong môi trường cụ thể.

Không nên coi những khái niệm này là đồng nghĩa. Giá trị ghi trong mã có thể khác giá trị provider gửi tới API; giá trị API nhận có thể khác giá trị được lưu hoặc hiển thị sau khi tài nguyên được tạo.

## 2. Ba lớp thường cung cấp giá trị mặc định

### 2.1. Mặc định do mã nguồn và module IaC định nghĩa

Lớp đầu tiên nằm trong chính mã của nhóm. Một module có thể đặt giá trị mặc định cho biến đầu vào, hoặc định nghĩa một giá trị dùng chung bằng local. Khi người gọi không truyền đầu vào, module sử dụng giá trị đã định nghĩa.

Ví dụ với HCL:

~~~hcl
variable "instance_size" {
  description = "Kích thước máy cho dịch vụ web"
  type        = string
  default     = "small"
}

resource "example_instance" "web" {
  size = var.instance_size
}
~~~

Trong ví dụ này, small là mặc định của module. Người dùng module có thể truyền giá trị khác để ghi đè. Mặc định này nằm trong kho mã nguồn, vì vậy nhóm có thể review thay đổi, kiểm thử và quản lý phiên bản cùng với module.

Mặc định ở lớp module phù hợp với những lựa chọn có chủ đích, ổn định và hợp lý cho phần lớn trường hợp sử dụng. Tuy nhiên, nếu module được dùng cho nhiều loại môi trường, một giá trị phù hợp với môi trường thử nghiệm có thể quá nhỏ cho production. Module nên mô tả rõ ý nghĩa, phạm vi áp dụng và cách ghi đè từng đầu vào.

Một module tốt cũng cần kiểm tra đầu vào. Ví dụ, nếu chỉ cho phép một tập kích thước nhất định, có thể dùng validation để từ chối giá trị không hỗ trợ. Nếu giá trị phụ thuộc vào môi trường hoặc vùng triển khai, nên yêu cầu người gọi truyền rõ thay vì âm thầm chọn một giá trị có thể không phù hợp.

### 2.2. Mặc định do công cụ hoặc provider cung cấp

Provider là lớp tích hợp giữa mô hình tài nguyên trong IaC và API của nền tảng đích. Provider định nghĩa các thuộc tính được hỗ trợ, cách chuyển kiểu dữ liệu, cách đọc trạng thái và cách gửi yêu cầu tạo hoặc cập nhật tài nguyên.

Tùy thiết kế, provider có thể:

- Đặt giá trị mặc định cho một thuộc tính nếu cấu hình bỏ trống.
- Đọc giá trị từ biến môi trường, tệp cấu hình hoặc thông tin xác thực của phiên làm việc.
- Suy ra giá trị từ một thuộc tính khác hoặc từ cấu hình provider.
- Không gửi một thuộc tính không được chỉ định để dịch vụ đích tự quyết định.
- Đọc giá trị thực tế từ API sau khi tài nguyên được tạo và ghi nhận vào state.

Ví dụ, provider có thể lấy vùng triển khai từ cấu hình môi trường của pipeline. Mã module không ghi vùng cụ thể, nhưng máy ảo vẫn được tạo ở một vùng vì provider nhận được giá trị từ môi trường chạy. Nếu pipeline staging và production có biến môi trường khác nhau, cùng một mã có thể triển khai vào hai vùng khác nhau.

Provider cũng có thể thay đổi cách xử lý mặc định giữa các phiên bản. Một phiên bản có thể không tự chọn một thuộc tính, trong khi phiên bản mới bổ sung giá trị mặc định hoặc thay đổi cách chuẩn hóa giá trị. Khi nâng cấp provider, kế hoạch có thể xuất hiện thay đổi dù mã nguồn tài nguyên không đổi.

Vì vậy, cần khóa phiên bản provider, xem tài liệu và ghi chú phát hành, đồng thời chạy plan trong môi trường kiểm thử trước khi cập nhật phiên bản sử dụng rộng rãi.

### 2.3. Mặc định do dịch vụ đích hoặc API quyết định

Nếu yêu cầu gửi tới API không có một thuộc tính, dịch vụ đích có thể tự chọn giá trị. Quyết định này có thể dựa trên loại tài nguyên, vùng, tài khoản, chính sách tổ chức, phiên bản API hoặc trạng thái hiện tại của dịch vụ.

Ví dụ, một dịch vụ lưu trữ có thể chọn lớp lưu trữ ban đầu nếu yêu cầu không nêu rõ; một dịch vụ cơ sở dữ liệu có thể dùng cấu hình sao lưu mặc định của tài khoản; hoặc một nền tảng máy tính có thể chọn giá trị mặc định cho một tùy chọn mạng.

Giá trị mặc định của dịch vụ thường được định nghĩa trong tài liệu API hoặc tài liệu sản phẩm. Chúng có thể thay đổi theo thời gian khi nhà cung cấp cập nhật dịch vụ. Một số giá trị còn phụ thuộc chính sách cấp tài khoản hoặc vùng. Vì vậy, cùng một yêu cầu không chỉ định thuộc tính có thể tạo ra kết quả khác nhau ở hai thời điểm hoặc hai môi trường.

Khác với mặc định được viết trong module, mặc định phía dịch vụ có thể không xuất hiện đầy đủ trong mã nguồn hoặc kế hoạch trước khi apply. Công cụ có thể chỉ đọc được giá trị hiệu lực sau khi tài nguyên đã được tạo và làm mới trạng thái.

## 3. Luồng hình thành giá trị hiệu lực

Có thể hình dung quá trình xử lý như sau:

~~~mermaid
flowchart TD
    A["Người gọi module"] --> B["Đầu vào và mặc định trong module"]
    B --> C["Công cụ IaC xử lý cấu hình"]
    C --> D["Provider áp dụng quy tắc và cấu hình môi trường"]
    D --> E["Yêu cầu gửi tới API"]
    E --> F["Dịch vụ đích áp dụng mặc định của nền tảng"]
    F --> G["Tài nguyên với giá trị hiệu lực"]
    G --> H["Provider đọc lại trạng thái"]
    H --> I["State và kết quả refresh"]
~~~

Đây là mô hình khái quát. Thứ tự và cách ưu tiên cụ thể phụ thuộc vào ngôn ngữ IaC, schema provider và API của dịch vụ. Trong một số trường hợp, provider điền giá trị trước khi gửi yêu cầu; trong trường hợp khác, provider bỏ qua thuộc tính và để dịch vụ đích quyết định. Không có một quy tắc ưu tiên duy nhất áp dụng cho mọi công cụ.

Một nguyên tắc thường gặp là giá trị được người gọi chỉ định rõ sẽ được ưu tiên hơn mặc định của module. Tuy nhiên, khi thuộc tính bị bỏ qua, không thể tự suy ra lớp nào sẽ cung cấp giá trị tiếp theo. Cần kiểm tra hợp đồng của module, schema và tài liệu provider, cùng tài liệu API của dịch vụ.

| Nguồn giá trị | Ai kiểm soát? | Có thể thay đổi khi nào? | Cách xác minh |
| --- | --- | --- | --- |
| Đầu vào khai báo | Người gọi module hoặc nhóm sở hữu mã | Khi sửa mã hoặc biến đầu vào | Review mã, biến đầu vào và plan |
| Mặc định module | Nhóm phát triển module | Khi phát hành phiên bản module mới | Đọc mã module, tài liệu và kiểm thử |
| Mặc định công cụ/provider | Dự án IaC và nhà phát triển provider | Khi nâng cấp công cụ/provider hoặc thay đổi môi trường chạy | Khóa phiên bản, schema, ghi chú phát hành và plan |
| Mặc định dịch vụ/API | Nhà cung cấp dịch vụ và chính sách tài khoản | Khi dịch vụ, vùng hoặc chính sách thay đổi | Tài liệu API, truy vấn cấu hình thực tế và state sau refresh |
| Giá trị hiệu lực | Tổng hợp từ các lớp trên và môi trường thực tế | Khi bất kỳ nguồn liên quan nào thay đổi | Đọc trạng thái tài nguyên, kiểm tra chính sách và kiểm thử runtime |

## 4. Mặc định ẩn tạo ra rủi ro gì?

### 4.1. Cùng mã nguồn nhưng môi trường khác nhau

Nếu vùng, loại máy, lớp lưu trữ hoặc tùy chọn mạng được lấy từ môi trường chạy, hai pipeline có thể triển khai cùng module với kết quả khác nhau. Điều này có thể là chủ đích, nhưng nếu không được ghi nhận thì việc tái tạo môi trường sẽ khó khăn.

Ví dụ, một pipeline có biến vùng mặc định là region-a còn pipeline khác lấy region-b từ cấu hình agent. Người đọc mã nguồn không thấy khác biệt vì giá trị không được truyền trực tiếp trong module. Khi sự cố xảy ra, nhóm có thể khó xác định tài nguyên được tạo ở đâu và vì sao.

Giải pháp là khai báo rõ những đầu vào có ảnh hưởng lớn như vùng, tài khoản, mạng, loại máy và lớp lưu trữ. Pipeline nên ghi nhận các đầu vào đã dùng cùng với artifact và kết quả triển khai.

### 4.2. Mặc định thay đổi theo phiên bản

Giả sử một provider thay đổi mặc định của thuộc tính lưu trữ trong phiên bản mới. Khi dự án nâng cấp provider, những tài nguyên mới có thể nhận giá trị khác. Tùy cách provider biểu diễn thuộc tính, plan cũng có thể đề xuất cập nhật tài nguyên hiện có.

Tương tự, một dịch vụ đích có thể thay đổi mặc định cho tài nguyên mới mà không thay đổi các tài nguyên đã tồn tại. Khi đó, hai tài nguyên được tạo từ cùng mã ở hai thời điểm có thể không giống nhau.

Để giảm rủi ro, cần khóa phiên bản công cụ và provider, lưu lock file trong kho mã nguồn, ghi nhận phiên bản module và đọc ghi chú phát hành. Với thay đổi có ảnh hưởng đến dữ liệu, bảo mật, chi phí hoặc khả năng sẵn sàng, cần thử nghiệm trong môi trường đại diện và xem xét giá trị thực tế sau khi tạo tài nguyên.

### 4.3. Giá trị mặc định có thể không an toàn hoặc không phù hợp

Giá trị mặc định thường tối ưu cho tính tiện dụng hoặc hành vi chung của dịch vụ, không nhất thiết phù hợp với yêu cầu của tổ chức. Ví dụ:

- Một tùy chọn truy cập có thể mặc định rộng hơn chính sách bảo mật mong muốn.
- Một chính sách lưu giữ dữ liệu có thể ngắn hơn yêu cầu tuân thủ hoặc dài hơn mức cần thiết, làm tăng chi phí.
- Một loại máy mặc định có thể không đủ tài nguyên cho tải thực tế hoặc dư thừa so với nhu cầu.
- Một cơ chế sao lưu mặc định có thể không đáp ứng mục tiêu RPO và RTO.
- Một tùy chọn mạng mặc định có thể tạo đường truy cập không phù hợp với kiến trúc.

Không nên giả định mặc định của nhà cung cấp luôn an toàn nhất. Với thuộc tính ảnh hưởng đến quyền truy cập, mã hóa, lưu giữ dữ liệu, kết nối mạng, sao lưu, tính sẵn sàng và chi phí, nhóm cần xác định yêu cầu rõ ràng và khai báo tường minh.

### 4.4. Khó hiểu kế hoạch thay đổi

Plan là công cụ quan trọng để xem trước tác động. Tuy nhiên, một số thuộc tính chỉ được biết sau khi apply hoặc sau khi provider đọc lại tài nguyên. Kế hoạch có thể hiển thị giá trị chưa xác định, giá trị suy ra hoặc không làm nổi bật một mặc định do dịch vụ đích áp dụng.

Do đó, plan không phải lúc nào cũng thể hiện đầy đủ mọi giá trị hiệu lực. Người review cần nhận diện thuộc tính nào đang bị bỏ qua, thuộc tính nào được provider tính toán và thuộc tính nào do API quyết định. Sau khi apply, cần kiểm tra lại các thuộc tính quan trọng bằng state, truy vấn API hoặc công cụ kiểm tra chính sách.

### 4.5. Drift và khác biệt giữa state với thực tế

State ghi nhận thông tin mà provider đọc được và quản lý. Khi provider hỗ trợ đọc lại một thuộc tính, giá trị thực tế có thể được ghi vào state dù mã nguồn không khai báo trực tiếp thuộc tính đó. Nếu dịch vụ đích thay đổi giá trị hoặc quản trị viên chỉnh sửa thủ công, lần refresh tiếp theo có thể cho thấy sai lệch.

Tuy nhiên, không phải mọi giá trị mặc định đều được provider đọc lại hoặc lưu trong state. Nếu provider không theo dõi thuộc tính đó, plan có thể không phát hiện drift. Vì vậy, với các thuộc tính quan trọng, cần kiểm tra qua API hoặc policy kiểm soát độc lập, đồng thời quy định nguồn nào là có thẩm quyền khi có khác biệt.

## 5. Ví dụ: cùng một tài nguyên nhưng có nhiều nguồn mặc định

Giả sử nhóm có module tạo một máy ảo. Module cho phép truyền kích thước máy và vùng triển khai. Nếu người gọi không truyền kích thước, module chọn small. Nếu vùng không được truyền, provider có thể đọc vùng từ biến môi trường. Một số thuộc tính tùy chọn khác được bỏ qua để dịch vụ đích chọn giá trị.

~~~hcl
variable "instance_size" {
  type        = string
  description = "Kích thước máy ảo"
  default     = "small"
}

variable "region" {
  type        = string
  description = "Vùng triển khai"
}

provider "example" {
  region = var.region
}

resource "example_instance" "web" {
  size = var.instance_size
  # Các thuộc tính tùy chọn khác có thể được provider
  # hoặc dịch vụ đích xử lý theo mặc định của chúng.
}
~~~

Trong ví dụ này:

- small là mặc định do module định nghĩa.
- region là đầu vào bắt buộc; pipeline phải cung cấp rõ.
- Provider nhận vùng đã khai báo và dùng nó khi gọi API.
- Những thuộc tính tùy chọn bị bỏ qua có thể nhận mặc định của provider hoặc dịch vụ đích, tùy schema và cách provider triển khai.

Giả sử nhóm triển khai staging với kích thước small và production với kích thước medium. Đây là khác biệt có chủ đích nếu pipeline truyền đầu vào tương ứng và ghi nhận chúng. Nếu production vô tình bỏ qua biến kích thước rồi dùng mặc định small, mã vẫn có thể hợp lệ nhưng tài nguyên không đáp ứng tải dự kiến.

Một cách cải thiện là yêu cầu caller cung cấp những giá trị cần quyết định theo môi trường, đồng thời giữ mặc định cho những lựa chọn ít rủi ro:

~~~hcl
variable "instance_size" {
  type        = string
  description = "Kích thước máy ảo của môi trường"

  validation {
    condition     = contains(["small", "medium", "large"], var.instance_size)
    error_message = "instance_size phải là small, medium hoặc large."
  }
}
~~~

Khi không có default, người gọi phải truyền giá trị. Điều này làm quyết định được thể hiện rõ trong cấu hình môi trường hoặc pipeline. Cách làm này phù hợp với thuộc tính có ảnh hưởng lớn và không có một lựa chọn chung an toàn cho mọi trường hợp.

## 6. Khi nào nên khai báo tường minh, khi nào có thể dùng mặc định?

Không cần khai báo lại mọi thuộc tính nếu giá trị mặc định ổn định, có tài liệu và phù hợp với mọi môi trường đang dùng. Việc lặp lại quá nhiều giá trị có thể làm mã dài, khó cập nhật và tạo ra cấu hình không cần thiết.

Tuy nhiên, nên khai báo tường minh khi giá trị:

- Ảnh hưởng đến bảo mật, quyền truy cập, mã hóa hoặc ranh giới mạng.
- Quyết định nơi lưu trữ, thời gian lưu giữ hoặc khả năng khôi phục dữ liệu.
- Tác động đáng kể đến chi phí, hiệu năng, khả năng mở rộng hoặc tính sẵn sàng.
- Cần nhất quán giữa nhiều tài khoản, vùng, dự án hoặc môi trường.
- Có thể thay đổi khi nâng cấp provider hoặc khi dịch vụ đích cập nhật.
- Là một phần của yêu cầu nghiệp vụ, chính sách nội bộ hoặc tiêu chí tuân thủ.

Có thể chấp nhận mặc định khi giá trị ít rủi ro, hành vi được tài liệu hóa, thay đổi của nó không gây tác động lớn và nhóm có cơ chế phát hiện khi giá trị hiệu lực thay đổi.

| Loại thuộc tính | Cách xử lý gợi ý | Lý do |
| --- | --- | --- |
| Vùng triển khai và tài khoản đích | Khai báo tường minh | Tránh tạo tài nguyên nhầm môi trường hoặc nhầm phạm vi |
| Quyền truy cập và mã hóa | Khai báo chính sách rõ ràng | Mặc định có thể không đáp ứng yêu cầu bảo mật |
| Lưu giữ, sao lưu và xóa dữ liệu | Khai báo tường minh | Ảnh hưởng đến khôi phục, tuân thủ và chi phí |
| Kích thước máy hoặc cấp dịch vụ | Chọn theo môi trường và tải | Mặc định chung có thể không đáp ứng năng lực cần thiết |
| Nhãn mô tả tùy chọn | Có thể dùng mặc định module | Tác động vận hành thường thấp nếu quy ước được thống nhất |
| Thuộc tính nội bộ ít ảnh hưởng | Có thể giữ mặc định đã tài liệu hóa | Giảm cấu hình lặp lại |

Quyết định sử dụng mặc định cần được ghi lại trong tài liệu module: giá trị đến từ đâu, khi nào được dùng, cách ghi đè và những rủi ro liên quan.

## 7. Quản lý mặc định trong module và CI/CD

### 7.1. Thiết kế giao diện module rõ ràng

Module nên phân biệt đầu vào bắt buộc với đầu vào có mặc định. Tên biến cần thể hiện ý nghĩa, kiểu dữ liệu và đơn vị nếu có. Mô tả cần nói rõ phạm vi áp dụng và giá trị mặc định có được dùng cho production hay không.

Nếu đầu vào có một tập giá trị hợp lệ, hãy dùng validation. Nếu hai đầu vào có quan hệ phụ thuộc, hãy kiểm tra điều kiện kết hợp. Tránh dùng giá trị mặc định ngầm để che lỗi thiếu thông tin, đặc biệt với vùng, tài khoản, quyền và chính sách dữ liệu.

### 7.2. Khóa và kiểm soát phiên bản

Một lần triển khai có thể phụ thuộc vào nhiều phiên bản: phiên bản công cụ IaC, provider, module, plugin và API. Nhóm cần:

- Khóa phiên bản provider trong cấu hình và lưu lock file tương ứng.
- Ghim phiên bản module hoặc commit/tag đã phát hành.
- Ghi nhận phiên bản công cụ chạy trong pipeline.
- Đọc ghi chú phát hành trước khi nâng cấp.
- Chạy plan và kiểm thử trong môi trường thử nghiệm trước khi cập nhật production.

Khóa phiên bản không làm cho mặc định của dịch vụ đích bất biến. Nó chỉ giúp kiểm soát một phần nguồn thay đổi. Nhà cung cấp vẫn có thể cập nhật API hoặc chính sách dịch vụ, vì vậy cần kiểm tra giá trị hiệu lực sau khi triển khai.

### 7.3. Kiểm tra plan và giá trị sau apply

Một pipeline có thể triển khai theo trình tự:

1. Kiểm tra format, validate, lint và đầu vào bắt buộc.
2. Xác nhận phiên bản công cụ, provider và module đúng với lock file.
3. Tạo plan và lưu cùng metadata về môi trường, đầu vào và commit nguồn.
4. Chạy policy check để phát hiện thuộc tính quan trọng bị bỏ qua hoặc giá trị không đáp ứng chính sách.
5. Yêu cầu review các thay đổi ảnh hưởng đến quyền, mạng, dữ liệu, chi phí và tính sẵn sàng.
6. Apply sau khi được chấp thuận.
7. Đọc lại trạng thái tài nguyên, xác minh giá trị hiệu lực và chạy kiểm thử sau triển khai.

Plan đã được phê duyệt có thể trở nên lỗi thời nếu đầu vào, state hoặc tài nguyên thay đổi trước khi apply. Pipeline cần tạo lại hoặc xác minh tính hợp lệ của plan theo cơ chế công cụ hỗ trợ. Không nên áp dụng một kế hoạch cũ chỉ vì nó từng được chấp thuận.

### 7.4. Theo dõi thay đổi của mặc định

Nhóm nên duy trì danh sách các thuộc tính quan trọng đang dùng mặc định từ provider hoặc dịch vụ đích. Khi nâng cấp provider hoặc nhận thông báo thay đổi dịch vụ, có thể rà soát đúng các thuộc tính đó, thay vì chỉ tìm khác biệt trong mã nguồn.

Với thuộc tính có thể kiểm tra qua API, nên tự động đối chiếu giá trị thực tế với chính sách mong muốn. Ví dụ, policy có thể yêu cầu mã hóa phải bật, quyền truy cập không được công khai và thời gian lưu giữ phải nằm trong khoảng quy định. Các kiểm tra này giúp phát hiện cả trường hợp mặc định dịch vụ thay đổi mà mã IaC không thay đổi.

## 8. Bài tập tư duy: tìm nguồn của một giá trị

Giả sử một nhóm triển khai tài nguyên lưu trữ và không khai báo rõ lớp lưu trữ, chính sách mã hóa hoặc thời gian lưu giữ. Sau khi triển khai, nhóm thấy tài nguyên có các giá trị này trong bảng điều khiển của nhà cung cấp.

Để hiểu vì sao, hãy lần lượt trả lời:

1. Module có đặt default cho các biến liên quan không?
2. Provider có khai báo default trong schema hoặc lấy giá trị từ môi trường không?
3. Provider có gửi các thuộc tính đó trong yêu cầu API không?
4. Nếu yêu cầu không có thuộc tính, tài liệu API nói dịch vụ sẽ áp dụng giá trị nào?
5. Provider có đọc lại và lưu các giá trị hiệu lực vào state không?
6. Có policy độc lập kiểm tra mã hóa và lưu giữ dữ liệu không?
7. Nếu provider hoặc dịch vụ thay đổi mặc định, nhóm sẽ nhận biết bằng cách nào?

Sau khi trả lời, nhóm có thể quyết định thuộc tính nào cần khai báo tường minh, thuộc tính nào có thể tiếp tục dùng mặc định, và kiểm tra nào cần bổ sung vào pipeline.

## 9. Danh sách rà soát trước khi phát hành

- Đã xác định nguồn mặc định của các thuộc tính quan trọng chưa?
- Đầu vào nào là bắt buộc và đầu vào nào được phép dùng mặc định?
- Mặc định của module có phù hợp với mọi môi trường được hỗ trợ không?
- Provider và công cụ đã được khóa phiên bản và có kế hoạch nâng cấp chưa?
- Các mặc định của dịch vụ đích có được tài liệu hóa và kiểm tra lại không?
- Giá trị hiệu lực sau apply có được xác minh bằng state hoặc API không?
- Chính sách bảo mật, lưu giữ dữ liệu, sao lưu, mạng và chi phí có được kiểm tra độc lập không?
- Pipeline có lưu đầu vào, phiên bản và kết quả plan để phục vụ truy vết không?
- Có quy trình xử lý khi mặc định thay đổi hoặc phát hiện drift không?

## Kết luận

Giá trị mặc định có thể đến từ mã nguồn module, công cụ IaC, provider hoặc dịch vụ đích. Các lớp này có cách xử lý và vòng đời khác nhau; giá trị cuối cùng còn phụ thuộc phiên bản, môi trường và chính sách áp dụng. Vì vậy, việc bỏ qua một thuộc tính trong mã không có nghĩa thuộc tính đó không có giá trị hoặc sẽ luôn nhận cùng một giá trị.

Muốn tái tạo hạ tầng đáng tin cậy, nhóm cần biết nguồn của các mặc định quan trọng, khai báo tường minh những lựa chọn ảnh hưởng đến bảo mật, dữ liệu, chi phí và khả năng sẵn sàng, khóa phiên bản công cụ/provider, rà soát plan và xác minh trạng thái thực tế sau apply. Khi các quyết định này được ghi nhận trong module và pipeline, giá trị hiệu lực trở nên dễ hiểu, dễ kiểm tra và dễ truy vết hơn.
