# Mối liên hệ giữa mã nguồn, công cụ IaC và hệ thống đích

Infrastructure as Code (IaC) cho phép mô tả hạ tầng bằng các tệp cấu hình có thể đọc, quản lý phiên bản và thực thi bằng công cụ. Khi triển khai IaC, cần phân biệt ba thành phần: **mã nguồn IaC**, **công cụ IaC** và **hệ thống đích**. Mã nguồn mô tả trạng thái mong muốn; công cụ diễn giải mô tả đó, xác định các thao tác cần thực hiện và gọi giao diện quản lý của nền tảng; hệ thống đích là nơi các tài nguyên thực sự được tạo, cập nhật hoặc xóa.

Ba thành phần phối hợp với nhau trong một vòng lặp. Mã nguồn cung cấp ý định có thể rà soát, công cụ chuyển ý định thành thay đổi cụ thể, còn hệ thống đích phản hồi trạng thái thực tế. Hiểu đúng mối liên hệ này giúp nhóm biết thay đổi được khai báo ở đâu, thành phần nào thực thi nó và cần kiểm tra kết quả tại đâu.

## 1. Ba thành phần và trách nhiệm của từng thành phần

### Mã nguồn IaC: mô tả trạng thái mong muốn

Mã nguồn IaC là tập hợp tệp cấu hình, biến đầu vào, mô-đun và các thành phần hỗ trợ mà nhóm dùng để mô tả hạ tầng. Tùy công cụ, nội dung có thể được viết bằng HCL, YAML, JSON, ngôn ngữ lập trình hoặc một định dạng riêng.

Mã nguồn có thể khai báo:

- Loại tài nguyên cần có, chẳng hạn mạng ảo, máy ảo, cơ sở dữ liệu, vùng lưu trữ hoặc tài khoản dịch vụ.
- Thuộc tính của tài nguyên như kích thước, vùng triển khai, nhãn, chính sách truy cập và cấu hình mạng.
- Mối quan hệ phụ thuộc, ví dụ máy ảo cần mạng và subnet tồn tại trước.
- Giá trị đầu vào theo môi trường, chẳng hạn tên vùng, số lượng máy hoặc mã định danh của mạng.
- Cách tái sử dụng cấu hình thông qua mô-đun và các giá trị đầu ra.

Mã nguồn thể hiện **trạng thái mong muốn**. Một khai báo tài nguyên không tự tạo ra tài nguyên trên cloud hay máy chủ. Thay đổi chỉ tác động đến hệ thống khi được một công cụ IaC xử lý và thực thi bằng thông tin xác thực có quyền phù hợp.

Việc lưu mã nguồn trong hệ thống quản lý phiên bản tạo ra lịch sử thay đổi có thể truy vết. Nhóm có thể xem ai thay đổi cấu hình, thay đổi nào được đưa vào một phiên bản và nội dung nào đã được rà soát trước khi triển khai.

### Công cụ IaC: diễn giải và thực thi mô tả

Công cụ IaC đọc mã nguồn cùng các đầu vào cần thiết, sau đó chuyển chúng thành những thao tác mà nền tảng đích hiểu được. Công cụ thường đảm nhiệm các công việc sau:

1. **Khởi tạo môi trường thực thi:** tải hoặc chuẩn bị provider, plugin, module và backend cần thiết.
2. **Phân tích cấu hình:** đọc cú pháp, kiểm tra kiểu dữ liệu, biến và tham chiếu.
3. **Xác định quan hệ:** xây dựng đồ thị phụ thuộc để biết thứ tự tạo, cập nhật hoặc xóa tài nguyên.
4. **Đối chiếu trạng thái:** sử dụng state đã lưu và thông tin đọc được từ hệ thống đích để xác định khác biệt.
5. **Lập kế hoạch:** tính toán những thao tác dự kiến, chẳng hạn tạo mới, cập nhật tại chỗ, thay thế hoặc xóa tài nguyên.
6. **Thực thi:** gọi API hoặc giao diện quản lý thông qua provider, driver hay cơ chế kết nối tương ứng.
7. **Ghi nhận kết quả:** cập nhật state và cung cấp output để các bước tiếp theo sử dụng.

Provider hoặc driver là lớp kết nối giữa công cụ và nền tảng. Ví dụ, một công cụ có thể dùng provider để gọi API của nhà cung cấp cloud, hoặc dùng kết nối SSH/API để cấu hình máy chủ. Công cụ IaC không nhất thiết tự quản lý mọi chi tiết của hạ tầng; nó điều phối các thành phần kết nối phù hợp.

Các công cụ có mô hình hoạt động khác nhau. Terraform và OpenTofu thường mô tả tài nguyên theo hướng khai báo, xây dựng đồ thị phụ thuộc và dùng state để theo dõi tài nguyên. Ansible thường tổ chức công việc thành các task và playbook để cấu hình máy hoặc dịch vụ. Pulumi cho phép mô tả hạ tầng bằng các ngôn ngữ lập trình phổ biến. Dù cách biểu đạt khác nhau, vai trò chung vẫn là chuyển mô tả của nhóm thành thao tác có kiểm soát trên hệ thống đích.

### Hệ thống đích: nơi trạng thái thực tế tồn tại

Hệ thống đích là nền tảng hoặc môi trường mà IaC quản lý. Nó có thể là tài khoản cloud, cụm Kubernetes, trung tâm dữ liệu, máy chủ Linux, thiết bị mạng hoặc dịch vụ được cung cấp qua API.

Tại hệ thống đích:

- Tài nguyên được tạo và có mã định danh thực tế.
- Cấu hình được nền tảng áp dụng và vận hành.
- Quyền truy cập, giới hạn dịch vụ và chính sách của nền tảng quyết định thao tác nào được chấp nhận.
- Người vận hành hoặc hệ thống khác có thể tiếp tục thay đổi tài nguyên sau khi IaC đã triển khai.

Hệ thống đích là nguồn thể hiện trạng thái đang vận hành. Vì vậy, mã nguồn và hệ thống đích có thể không còn giống nhau nếu có thay đổi thủ công, thay đổi từ một quy trình khác hoặc thao tác IaC thất bại giữa chừng.

## 2. Luồng từ mã nguồn đến tài nguyên thực tế

Một luồng IaC điển hình có thể được biểu diễn như sau:

~~~mermaid
flowchart LR
    A["Mã nguồn IaC<br/>Tệp cấu hình, biến, module"] --> B["Công cụ IaC<br/>Phân tích và kiểm tra"]
    B --> C["Đồ thị phụ thuộc<br/>và kế hoạch thay đổi"]
    C --> D["Provider / Driver"]
    D --> E["API hoặc control plane"]
    E --> F["Hệ thống đích<br/>Tài nguyên thực tế"]
    B <--> G["State / Backend<br/>Ánh xạ tài nguyên và thuộc tính"]
    F -. "Đọc trạng thái thực tế" .-> B
~~~

Luồng này diễn ra theo các bước chính:

1. **Khai báo:** người phát triển viết hoặc sửa mã nguồn để mô tả tài nguyên mong muốn.
2. **Chuẩn bị:** công cụ nạp cấu hình, biến, thông tin provider và backend state.
3. **Kiểm tra:** công cụ phát hiện lỗi cú pháp, kiểu dữ liệu, tham chiếu hoặc cấu hình không hợp lệ.
4. **Lập kế hoạch:** công cụ so sánh mô tả mong muốn với state và dữ liệu có thể đọc từ hệ thống đích, sau đó trình bày các thay đổi dự kiến.
5. **Rà soát:** người có trách nhiệm xem kế hoạch, kiểm tra tác động và xác nhận thay đổi theo quy trình của nhóm.
6. **Áp dụng:** công cụ gọi API hoặc cơ chế quản lý để thực hiện các thao tác theo thứ tự phụ thuộc.
7. **Ghi nhận:** công cụ cập nhật state và trả về kết quả thực thi. Nhóm kiểm tra tài nguyên thực tế để xác nhận hệ thống đạt trạng thái mong muốn.

Trong nhiều quy trình, các lệnh của Terraform minh họa rõ các giai đoạn này: **terraform init** chuẩn bị thư mục làm việc và provider; **terraform validate** kiểm tra cấu hình; **terraform plan** tạo kế hoạch; **terraform apply** thực thi kế hoạch. Tên lệnh và chi tiết có thể khác ở công cụ khác, nhưng việc tách bước kiểm tra, lập kế hoạch và thực thi vẫn là một thực hành hữu ích.

## 3. Ví dụ: khai báo một tài nguyên lưu trữ

Giả sử một nhóm cần tạo một bucket để lưu log ứng dụng. Với Terraform và provider AWS, mã nguồn tối giản có thể như sau:

~~~hcl
variable "aws_region" {
  type = string
}

variable "bucket_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "application_logs" {
  bucket = var.bucket_name

  tags = {
    Purpose = "application-logs"
    ManagedBy = "terraform"
  }
}
~~~

Trong ví dụ này:

- Khối **variable** nhận giá trị theo môi trường. Mã nguồn không cần cố định tên bucket hoặc vùng triển khai cho mọi môi trường.
- Khối **provider** cho công cụ biết cách kết nối với AWS và vùng cần sử dụng.
- Khối **resource** mô tả bucket mong muốn cùng một số thuộc tính.
- Terraform đọc các khai báo, xác định provider tương ứng và tạo kế hoạch dựa trên state cùng thông tin từ AWS.
- Khi kế hoạch được áp dụng thành công, provider gửi yêu cầu qua API AWS. Bucket xuất hiện trong tài khoản AWS và Terraform ghi nhận thông tin tài nguyên vào state.

Nếu chỉ sửa giá trị **bucket_name** trong mã nguồn mà chưa chạy bước áp dụng, bucket trên AWS chưa tự đổi tên. Nếu thao tác đổi tên đòi hỏi thay thế tài nguyên, kế hoạch có thể cho thấy một bucket sẽ bị xóa và bucket khác được tạo. Người rà soát cần xem kỹ tác động đó trước khi thực thi, đặc biệt khi tài nguyên đang chứa dữ liệu.

## 4. Vai trò của state trong mối liên hệ giữa ba thành phần

State là bản ghi mà công cụ IaC dùng để theo dõi các tài nguyên nó quản lý và liên hệ chúng với khai báo trong mã nguồn. Với Terraform, state thường lưu mã định danh tài nguyên từ nền tảng, một số thuộc tính và thông tin cần thiết cho lần lập kế hoạch tiếp theo.

State giúp công cụ trả lời các câu hỏi như:

- Khai báo nào đang tương ứng với tài nguyên thực tế nào?
- Tài nguyên nào đã được công cụ quản lý từ lần áp dụng trước?
- Thuộc tính nào đã biết và cần được đối chiếu khi lập kế hoạch?

State không phải là mã nguồn và cũng không phải bản sao đầy đủ của hệ thống đích. Nó không thay thế việc sao lưu dữ liệu hoặc kiểm tra trạng thái vận hành. Một số thuộc tính nhạy cảm có thể xuất hiện trong state tùy provider và cách cấu hình, vì vậy backend lưu state cần được bảo vệ bằng quyền truy cập thích hợp, mã hóa và cơ chế khóa khi nhiều người cùng thao tác.

Trong nhóm làm việc, state thường được lưu ở backend dùng chung để các lần chạy sử dụng cùng một bản ghi. Nếu nhiều tiến trình cùng sửa state mà không có khóa hoặc cơ chế phối hợp, chúng có thể ghi đè thông tin của nhau hoặc tạo ra kết quả không nhất quán.

## 5. Khi mã nguồn, công cụ và hệ thống đích không đồng nhất

Mục tiêu của IaC là giúp trạng thái thực tế hội tụ về trạng thái được mô tả. Trong quá trình vận hành, ba thành phần có thể lệch nhau theo một số cách:

| Tình huống | Biểu hiện | Cách xử lý phù hợp |
|---|---|---|
| Mã nguồn thay đổi nhưng chưa thực thi | Cấu hình trong repository khác với tài nguyên đang chạy | Tạo kế hoạch, rà soát và áp dụng khi thay đổi đã được chấp thuận |
| Hệ thống đích bị sửa thủ công | Giá trị thực tế khác với cấu hình và state gần nhất | Làm mới/đối chiếu trạng thái, xác định thay đổi có chủ ý hay ngoài quy trình rồi cập nhật mã nguồn hoặc khôi phục cấu hình |
| State thiếu hoặc sai ánh xạ | Công cụ không nhận diện đúng tài nguyên đã tồn tại | Kiểm tra backend và lịch sử state; dùng quy trình import hoặc thao tác state được công cụ hỗ trợ |
| Provider hoặc plugin không tương thích | Công cụ không đọc được schema hoặc gọi API đúng cách | Kiểm tra phiên bản, nguồn tải và cấu hình provider; cố định phiên bản đã được kiểm chứng |
| Quyền xác thực không đủ | Kế hoạch có thể thành công nhưng thao tác API bị từ chối | Xác định quyền tối thiểu cần thiết và cấp quyền cho đúng danh tính thực thi |
| API hoặc hệ thống đích gặp sự cố | Thực thi dừng giữa chừng hoặc một số tài nguyên chưa đạt trạng thái mong muốn | Đọc lỗi và trạng thái thực tế, kiểm tra state rồi lập kế hoạch lại trước khi chạy tiếp |

Một khái niệm liên quan là **configuration drift** (sai lệch cấu hình): trạng thái thực tế đã thay đổi so với trạng thái được mô tả hoặc theo dõi. Công cụ IaC có thể phát hiện một phần sai lệch khi đọc lại tài nguyên và tạo kế hoạch. Cách phát hiện cụ thể phụ thuộc công cụ, provider, loại thuộc tính và chế độ làm mới trạng thái.

Khi phát hiện sai lệch, nhóm cần xác định nguồn thay đổi và quyết định trạng thái nào mới là chủ đích. Nếu thay đổi thủ công là hợp lệ, hãy đưa nó vào mã nguồn và rà soát như một thay đổi IaC. Nếu thay đổi không được phép, có thể lập kế hoạch để đưa hệ thống trở lại cấu hình đã khai báo. Không nên áp dụng kế hoạch một cách máy móc khi chưa hiểu vì sao sai lệch xuất hiện.

## 6. Tổ chức quy trình để ba thành phần luôn có thể truy vết

Một quy trình IaC đáng tin cậy cần duy trì mối liên hệ rõ ràng giữa phiên bản mã nguồn, công cụ thực thi và môi trường đích:

- **Quản lý mã nguồn:** lưu cấu hình trong Git, chia mô-đun theo trách nhiệm, dùng pull request để xem xét thay đổi và ghi nhận lý do thay đổi.
- **Quản lý phiên bản công cụ:** cố định phiên bản IaC, provider và module phù hợp; cập nhật có kiểm soát để kết quả giữa máy cá nhân và CI/CD nhất quán hơn.
- **Tách đầu vào theo môi trường:** dùng biến hoặc tệp cấu hình môi trường cho các giá trị khác nhau; tránh sao chép toàn bộ cấu hình chỉ để đổi một vài tham số.
- **Rà soát kế hoạch:** lưu kết quả plan hoặc báo cáo tương đương, chú ý thao tác thay thế và xóa tài nguyên, đồng thời yêu cầu phê duyệt theo mức độ ảnh hưởng.
- **Bảo vệ thông tin xác thực:** cấp quyền tối thiểu cho danh tính mà công cụ sử dụng; lấy bí mật từ secret manager hoặc kho bí mật của CI/CD thay vì ghi trực tiếp vào repository.
- **Bảo vệ state:** dùng backend phù hợp, kiểm soát quyền đọc/ghi, mã hóa và khóa state khi công cụ hỗ trợ.
- **Kiểm tra sau triển khai:** xác minh tài nguyên trên hệ thống đích, kiểm tra output và tín hiệu vận hành cần thiết; không xem việc lệnh kết thúc thành công là bằng chứng duy nhất rằng dịch vụ đã hoạt động đúng.

Trong CI/CD, pipeline có thể tự động kiểm tra mã nguồn và tạo kế hoạch cho mỗi thay đổi. Bước áp dụng thường chạy với danh tính có quyền riêng, môi trường được xác định rõ và cơ chế phê duyệt phù hợp. Cách tổ chức này tạo đường truy vết từ thay đổi trong repository đến kế hoạch, lần chạy và tài nguyên được cập nhật trên môi trường đích.

## 7. Những điểm cần ghi nhớ

- **Mã nguồn IaC** mô tả trạng thái mong muốn và là nơi nhóm quản lý ý định thay đổi.
- **Công cụ IaC** phân tích mã nguồn, xử lý phụ thuộc, đối chiếu trạng thái, lập kế hoạch và thực thi qua provider hoặc driver.
- **Hệ thống đích** lưu giữ tài nguyên và trạng thái thực tế sau khi thao tác được nền tảng chấp nhận.
- **State** hỗ trợ công cụ ánh xạ khai báo với tài nguyên đã quản lý; nó không thay thế mã nguồn, hệ thống đích hoặc bản sao lưu.
- Kết quả đáng tin cậy cần có mã nguồn được quản lý phiên bản, công cụ và provider có phiên bản xác định, kế hoạch được rà soát, state được bảo vệ và bước xác minh sau triển khai.

Khi phân tích một thay đổi IaC, hãy lần theo ba câu hỏi: thay đổi được khai báo ở tệp nào, công cụ nào sẽ diễn giải và thực thi nó, và cần quan sát ở đâu trên hệ thống đích để xác nhận kết quả. Ba câu hỏi này tạo nền tảng để hiểu các chủ đề tiếp theo như tổ chức mã, đồ thị phụ thuộc, quản lý state, sai lệch cấu hình và tích hợp IaC vào CI/CD.
