# Hiểu drift khi hạ tầng thực tế khác với cấu hình và state

**Chương: Drift và đồng bộ**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi hạ tầng được thay đổi qua console, CLI, API hoặc một hệ thống tự động khác, trạng thái thực tế có thể không còn khớp với cấu hình Terraform và state. Sự sai lệch này được gọi là **configuration drift** hoặc ngắn gọn là **drift**.

Drift cần được phát hiện và xử lý có chủ đích. Nếu bỏ qua, Terraform có thể tiếp tục lập kế hoạch dựa trên một trạng thái không còn đúng, khiến thay đổi tiếp theo tạo ra kết quả bất ngờ. Nếu đồng bộ state một cách máy móc, nhóm có thể vô tình chấp nhận một thay đổi ngoài quy trình hoặc làm mất dấu thông tin cần thiết để quản lý tài nguyên.

Bài học này giải thích mối quan hệ giữa cấu hình, state và hạ tầng thực tế; cách Terraform phát hiện drift qua refresh và plan; sự khác nhau giữa refresh-only và apply thông thường; cách quyết định giữ hay hoàn tác thay đổi bên ngoài; cùng quy trình phát hiện drift định kỳ trong môi trường cộng tác và CI/CD.

## 1. Drift là gì?

Terraform quản lý hạ tầng bằng cách so sánh trạng thái mong muốn trong cấu hình với trạng thái mà provider đọc được từ nền tảng đích. Trong quá trình đó, cần phân biệt ba thành phần:

- **Configuration (C):** trạng thái mong muốn được mô tả bằng HCL.
- **State (S):** thông tin Terraform ghi nhận gần nhất về resource và đối tượng thực tế.
- **Remote infrastructure (R):** trạng thái hiện tại của tài nguyên trên cloud hoặc hệ thống đích.

Drift xuất hiện khi trạng thái thực tế R khác với state S ở những thuộc tính mà provider có thể quan sát. Cấu hình C cũng có thể khác R, nhưng nguyên nhân và cách xử lý cần được phân biệt.

~~~text
HCL configuration (C)
        |
        | desired state
        v
Terraform compares
        ^
        | last known state
Terraform State (S)
        ^
        | refresh through provider API
        |
Remote infrastructure (R)
~~~

Ví dụ, HCL khai báo một EC2 instance có instance type là t3.medium. State ghi nhận lần gần nhất là t3.medium. Một quản trị viên đổi instance type trực tiếp trên AWS Console thành t3.large. Khi đó:

| Thành phần | Giá trị |
|---|---|
| Configuration | t3.medium |
| State trước refresh | t3.medium |
| Remote infrastructure | t3.large |

Đây là drift vì remote infrastructure đã thay đổi ngoài lần cập nhật state được Terraform ghi nhận.

## 2. Phân biệt drift với thay đổi cấu hình có chủ đích

Không phải mọi khác biệt giữa cấu hình và state đều là drift.

Ví dụ, khi người vận hành sửa HCL từ t3.medium thành t3.large nhưng chưa apply, cấu hình C đã khác state S, trong khi remote R vẫn là t3.medium. Đây là một thay đổi mong muốn đang chờ triển khai, không phải thay đổi ngoài Terraform.

| Tình huống | Configuration | State | Remote | Diễn giải |
|---|---|---|---|---|
| Đang đồng bộ | Khớp | Khớp | Khớp | Không có thay đổi cần xử lý |
| HCL vừa được sửa | Mới | Cũ | Cũ | Thay đổi cấu hình đang chờ apply |
| Có thay đổi ngoài Terraform | Cũ | Cũ | Mới | Drift ở remote |
| State vừa refresh | Cũ | Mới | Mới | State đã ghi nhận remote, nhưng HCL có thể còn khác |
| HCL đã chấp nhận thay đổi ngoài | Mới | Cũ hoặc mới | Mới | Cần plan để xác minh hội tụ |

Mô hình ba chiều giúp tránh nhầm lẫn giữa drift và một thay đổi cấu hình hợp lệ. Khi đọc plan, hãy hỏi: ai đã thay đổi thành phần nào, thay đổi đó có được phê duyệt không và mục tiêu cuối cùng là giữ trạng thái nào?

## 3. Những nguyên nhân phổ biến gây drift

Drift có thể xuất hiện từ nhiều nguồn:

- Người vận hành thay đổi resource trực tiếp trên cloud console.
- Một script hoặc CLI gọi API mà không đi qua Terraform.
- Một pipeline khác cập nhật cùng tài nguyên.
- Một công cụ quản lý cấu hình hoặc hệ thống tự động thay đổi thuộc tính.
- Autoscaling hoặc dịch vụ managed tự điều chỉnh số lượng hoặc trạng thái instance.
- Một team khác thay đổi tags, firewall rules, policy hoặc quyền truy cập.
- Resource bị xóa thủ công hoặc thay thế ngoài Terraform.
- Cấu hình mặc định hoặc hành vi dịch vụ thay đổi theo thời gian.

Không phải mọi thay đổi tự động đều là lỗi. Autoscaling có thể là hành vi mong muốn của dịch vụ; hệ thống bảo mật có thể bổ sung tag hoặc policy theo quy định. Điều quan trọng là xác định quyền sở hữu thuộc tính và cách thay đổi đó được phản ánh trong cấu hình Terraform.

## 4. Terraform phát hiện drift bằng cách nào?

Khi chạy plan theo mặc định, Terraform thực hiện refresh: provider truy vấn API để đọc trạng thái hiện tại của các resource được quản lý. Terraform dùng kết quả đó để cập nhật thông tin trạng thái trong quá trình lập kế hoạch, rồi so sánh với configuration.

Quy trình tổng quát:

1. Đọc cấu hình HCL.
2. Đọc state hiện tại.
3. Gọi provider để refresh các resource có thể đọc.
4. So sánh remote state vừa quan sát với state trước đó.
5. So sánh trạng thái đã refresh với cấu hình mong muốn.
6. Tạo plan thể hiện các thay đổi cần thiết.

Lệnh cơ bản:

~~~bash
terraform plan
~~~

Plan mặc định có refresh. Nếu remote object đã thay đổi, Terraform có thể hiển thị phần thay đổi ngoài Terraform và đề xuất hành động để đưa hạ tầng trở lại cấu hình.

Refresh trong quá trình plan không có nghĩa Terraform đã ghi state mới vào backend. Việc ghi state chỉ diễn ra khi thao tác apply tương ứng hoàn tất hoặc khi người vận hành thực hiện một quy trình cập nhật state riêng.

## 5. Ví dụ đọc drift trong plan

Giả sử cấu hình khai báo:

~~~hcl
resource "aws_instance" "application" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.medium"

  tags = {
    Name = "application-production"
  }
}
~~~

Một người vận hành đổi instance type trực tiếp trên AWS thành t3.large. Khi chạy plan, Terraform có thể hiển thị:

~~~text
Note: Objects have changed outside of Terraform

  # aws_instance.application has changed
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.medium" -> "t3.large"
    }

  # aws_instance.application will be updated in-place
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.large" -> "t3.medium"
    }
~~~

Phần đầu cho biết provider đã quan sát thay đổi ngoài Terraform. Phần plan tiếp theo cho biết cấu hình vẫn yêu cầu t3.medium, nên Terraform dự kiến đưa remote object trở lại giá trị đó.

Đây là một quyết định vận hành, không chỉ là vấn đề cú pháp. Nếu thay đổi t3.large được phê duyệt và cần giữ lại, phải cập nhật HCL để phản ánh desired state mới. Nếu thay đổi là ngoài ý muốn, có thể dùng plan thông thường để đưa tài nguyên về cấu hình đã được phê duyệt.

## 6. Drift có thể ảnh hưởng đến thuộc tính nào?

Drift có thể xuất hiện ở nhiều nhóm thuộc tính:

| Nhóm | Ví dụ | Tác động có thể có |
|---|---|---|
| Kích thước và capacity | Instance type, disk size, replica count | Chi phí, hiệu năng, khả năng sẵn sàng |
| Network | CIDR, route, subnet, firewall rule | Mất kết nối hoặc mở rộng bề mặt tấn công |
| Security | IAM policy, role binding, encryption | Quyền truy cập quá rộng hoặc thiếu bảo vệ |
| Availability | Multi-AZ, deletion protection, backup retention | Tăng nguy cơ gián đoạn hoặc mất dữ liệu |
| Metadata | Tags, labels, annotations | Sai ownership, billing hoặc automation |
| Service configuration | Version, timeout, parameter, feature flag | Thay đổi hành vi ứng dụng |

Không phải thuộc tính nào cũng được provider refresh đầy đủ. Một số giá trị chỉ đọc, được tính toán hoặc không được API cung cấp. Terraform chỉ có thể phát hiện drift mà provider schema và API cho phép quan sát.

## 7. Phân biệt normal plan và refresh-only plan

Hai chế độ plan có mục tiêu khác nhau:

| Lệnh | Mục tiêu | Kết quả dự kiến |
|---|---|---|
| terraform plan | So sánh trạng thái thực tế đã refresh với HCL | Đề xuất thay đổi hạ tầng để đạt desired state |
| terraform plan -refresh-only | Đánh giá cập nhật state theo trạng thái thực tế | Chỉ đề xuất thay đổi state, không lập kế hoạch sửa remote resource |

Normal plan trả lời câu hỏi: nếu apply, Terraform sẽ làm gì để remote infrastructure khớp với cấu hình?

Refresh-only plan trả lời câu hỏi: nếu chỉ cập nhật state để phản ánh những gì provider đang quan sát, state sẽ thay đổi như thế nào?

Hai kết quả không thể thay thế cho nhau. Refresh-only hữu ích khi nhóm quyết định chấp nhận thay đổi ngoài Terraform và cần đồng bộ state; nó không tự sửa HCL và không đưa hạ tầng về cấu hình cũ.

## 8. Dùng refresh-only để cập nhật state

Khi thay đổi ngoài Terraform đã được phê duyệt và cần ghi nhận vào state, có thể lập kế hoạch refresh-only:

~~~bash
terraform plan -refresh-only
~~~

Terraform đọc remote object và đề xuất cập nhật state để phản ánh trạng thái hiện tại. Nếu plan đúng với quyết định vận hành, có thể áp dụng:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only apply cập nhật state và outputs theo dữ liệu provider quan sát được; nó không gọi các thao tác update/create/delete để đưa remote infrastructure về HCL.

Có thể lưu plan để review trước:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
terraform apply refresh.tfplan
~~~

Saved plan có thể chứa dữ liệu nhạy cảm. Lưu trữ và chia sẻ file plan theo chính sách bảo mật của tổ chức.

Sau refresh-only, hãy chạy normal plan:

~~~bash
terraform plan
~~~

Nếu HCL vẫn yêu cầu trạng thái cũ, normal plan có thể đề xuất thay đổi remote infrastructure để quay lại cấu hình. Vì vậy, refresh-only không phải là cách làm cho drift biến mất khỏi mọi lần plan; nó chỉ đồng bộ state với remote.

## 9. Khi nào nên chấp nhận thay đổi ngoài Terraform?

Một thay đổi ngoài Terraform có thể là hợp lệ nếu đã được phê duyệt, có lý do vận hành và cần trở thành trạng thái mong muốn mới.

Ví dụ, nhóm vận hành tăng instance type từ t3.medium lên t3.large để xử lý tải cao và quyết định giữ cấu hình này lâu dài. Quy trình nên là:

1. Xác minh thay đổi trên remote object.
2. Xác nhận thay đổi có chủ sở hữu và được phê duyệt.
3. Cập nhật HCL từ t3.medium thành t3.large.
4. Chạy plan để xác minh Terraform không đề xuất hoàn tác thay đổi.
5. Áp dụng refresh hoặc refresh-only nếu cần đồng bộ state.
6. Review normal plan lần nữa.
7. Cập nhật tài liệu và thông tin change record.

Khi HCL đã phản ánh đúng remote state, normal plan thường sẽ không đề xuất thay đổi cho thuộc tính đó sau khi refresh thành công.

Không chỉ chạy refresh-only mà bỏ qua cập nhật HCL. Nếu configuration vẫn chứa giá trị cũ, lần plan sau có thể tiếp tục đề xuất đưa remote về giá trị cũ.

## 10. Khi nào nên hoàn tác drift?

Nếu thay đổi ngoài Terraform không được phê duyệt hoặc vi phạm desired state, nhóm có thể chọn đưa remote infrastructure về cấu hình đã quản lý.

Quy trình:

1. Xác định ai hoặc hệ thống nào tạo ra thay đổi.
2. Đánh giá ảnh hưởng và kiểm tra xem có sự cố đang diễn ra không.
3. Xác nhận HCL là nguồn desired state hợp lệ.
4. Chạy normal plan và review mọi update/replacement/destroy.
5. Nếu plan phù hợp, apply theo quy trình phê duyệt.
6. Kiểm tra remote object và state sau apply.
7. Xử lý nguyên nhân gốc để tránh drift lặp lại.

Không apply ngay chỉ vì Terraform đề xuất hoàn tác. Có thể thay đổi bên ngoài là biện pháp khẩn cấp để khôi phục dịch vụ hoặc bảo vệ hệ thống. Hãy xác minh bối cảnh trước khi đảo ngược.

## 11. Resource bị xóa hoặc thay thế ngoài Terraform

Nếu một resource bị xóa thủ công, provider refresh có thể xác định remote object không còn tồn tại. Normal plan thường đề xuất tạo lại resource để đáp ứng cấu hình.

Nếu mục tiêu là tiếp tục quản lý resource, cần review kế hoạch tạo mới và các dependency. Với resource có dữ liệu hoặc identity quan trọng, tạo mới có thể không tương đương với khôi phục tài nguyên cũ.

Nếu resource bị thay thế ngoài Terraform bằng một object mới, cần xác định provider có nhận ra identity mới và có thể refresh state hay không. Trong một số trường hợp, phải import object mới vào đúng resource address hoặc xử lý binding cũ theo quy trình state được kiểm soát.

Không xóa state entry chỉ để làm mất drift. Thao tác quên resource có thể khiến Terraform không còn quản lý đối tượng cũ, trong khi remote object vẫn tồn tại.

## 12. Giới hạn của drift detection

Terraform không phải hệ thống giám sát mọi thay đổi trên cloud theo thời gian thực.

Giới hạn thường gặp:

- Chỉ phát hiện khi có lần chạy Terraform thực hiện refresh.
- Provider có thể không đọc được mọi thuộc tính hoặc không cung cấp đầy đủ dữ liệu.
- Một số dịch vụ có giá trị computed hoặc thay đổi tự động theo thời gian.
- API có thể trả dữ liệu cuối cùng sau một khoảng trễ.
- Quyền provider không đủ có thể làm refresh thất bại hoặc không đọc được một số resource.
- Resource ngoài state sẽ không được phát hiện như drift của resource đang quản lý.
- Thay đổi trong dịch vụ bên ngoài có thể không được biểu diễn trong Terraform schema.

Vì vậy, cần kết hợp Terraform plan với audit log, cloud configuration monitoring, policy evaluation và quy trình change management nếu môi trường yêu cầu phát hiện liên tục.

## 13. Vai trò của provider và quyền truy cập khi refresh

Refresh phụ thuộc vào provider đang được cấu hình trong root module. Provider cần đủ quyền đọc các thuộc tính cần thiết để xác định remote state.

Nếu thiếu quyền:

- Plan có thể thất bại khi đọc resource.
- Một số data source hoặc resource không thể refresh.
- Terraform có thể báo lỗi authorization thay vì cung cấp kết quả drift đáng tin cậy.

Không nên giảm quyền đọc chỉ để plan không báo lỗi. Hãy xác định API nào provider cần, cấp quyền tối thiểu phù hợp và xác minh danh tính đang chạy Terraform.

Provider version cũng ảnh hưởng cách schema và thuộc tính được đọc. Khi nâng cấp provider, hãy review changelog và plan vì cách chuẩn hóa giá trị hoặc default có thể thay đổi.

## 14. State locking không ngăn thay đổi ngoài Terraform

Remote backend có thể hỗ trợ state locking để ngăn nhiều tiến trình Terraform cùng ghi một state tại một thời điểm. Locking giúp tránh các lần apply cạnh tranh và ghi đè state.

Locking không khóa cloud API. Một quản trị viên vẫn có thể thay đổi security group trên console trong khi một Terraform run đang giữ state lock, nếu quyền cloud cho phép.

Do đó:

- Locking bảo vệ tính nhất quán của thao tác state.
- IAM/RBAC kiểm soát ai được thay đổi tài nguyên.
- Audit log ghi nhận hoạt động.
- Drift detection phát hiện khác biệt khi Terraform refresh.

Các lớp này bổ trợ cho nhau. Không xem state lock là cơ chế ngăn mọi thay đổi ngoài Terraform.

## 15. Cẩn trọng với ignore_changes

Lifecycle meta-argument **ignore_changes** cho phép Terraform bỏ qua một số thay đổi thuộc tính khi lập kế hoạch update. Nó có thể phù hợp khi một hệ thống khác được chỉ định sở hữu một thuộc tính.

Ví dụ:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
~~~

Ở đây, hệ thống quản lý bản vá có thể cập nhật tag LastPatchedBy, còn Terraform quản lý các thuộc tính khác.

Không dùng ignore_changes để che mọi drift hoặc làm plan luôn sạch. Nếu bỏ qua một thuộc tính security group, encryption hoặc public access, Terraform có thể không còn cảnh báo khi giá trị đó thay đổi ngoài mong muốn.

Hãy ghi rõ:

- Thuộc tính nào bị bỏ qua.
- Hệ thống nào sở hữu thuộc tính đó.
- Lý do cần bỏ qua.
- Cách kiểm tra thay đổi và audit.
- Thời điểm rà soát hoặc loại bỏ ngoại lệ.

## 16. Phân biệt drift với dữ liệu do dịch vụ tự điều chỉnh

Một số dịch vụ có các thuộc tính thay đổi như một phần hoạt động bình thường:

- Autoscaling điều chỉnh số lượng instance.
- Managed database cập nhật trạng thái bảo trì hoặc version patch.
- Kubernetes controller điều chỉnh replica count.
- Load balancer cập nhật địa chỉ node hoặc trạng thái target.
- Cloud service bổ sung metadata hoặc trạng thái vận hành.

Provider có thể mô hình hóa các thuộc tính này dưới dạng computed, optional/computed hoặc resource/data source riêng. Không nên ép Terraform quản lý một thuộc tính do dịch vụ tự điều chỉnh nếu schema và mô hình vận hành không hỗ trợ.

Hãy xác định thuộc tính nào là desired state, thuộc tính nào là kết quả vận hành và thuộc tính nào do một controller khác quản lý. Với thuộc tính có nhiều chủ sở hữu, cần thống nhất một nguồn điều khiển hoặc quy tắc phối hợp.

## 17. Phát hiện drift định kỳ trong CI/CD

Vì drift có thể xuất hiện giữa hai lần triển khai, nhóm có thể chạy một workflow plan định kỳ để phát hiện thay đổi ngoài Terraform.

Một quy trình tham khảo:

1. Runner lấy đúng commit và Terraform version đã pin.
2. Khởi tạo backend và provider theo môi trường.
3. Chọn đúng workspace hoặc state key.
4. Chạy plan có refresh.
5. Lưu plan output ở nơi riêng tư.
6. Phân loại thay đổi cấu hình dự kiến và drift.
7. Gửi thông báo hoặc tạo yêu cầu review khi có thay đổi.
8. Không tự động apply chỉ vì phát hiện drift.

Ví dụ lệnh:

~~~bash
terraform init
terraform plan -detailed-exitcode
~~~

Với tùy chọn **-detailed-exitcode**, mã thoát thường có ý nghĩa:

| Exit code | Ý nghĩa |
|---|---|
| 0 | Plan không có thay đổi |
| 1 | Lỗi khi tạo plan |
| 2 | Plan có thay đổi |

Exit code 2 không đồng nghĩa chắc chắn có drift. Nó cũng có thể là thay đổi HCL đã được commit nhưng chưa apply. CI cần phân loại nội dung plan hoặc dùng refresh-only plan riêng nếu mục tiêu là kiểm tra state theo remote.

Có thể dùng:

~~~bash
terraform plan -refresh-only -detailed-exitcode
~~~

Lệnh này tập trung vào thay đổi state do refresh quan sát được. Exit code 2 cho biết refresh-only plan có thay đổi cần xem xét; nó không tự xác định thay đổi đó có được phê duyệt hay không.

## 18. Thiết kế workflow phát hiện và xử lý drift

Một workflow tốt tách phát hiện, phân loại và khắc phục:

~~~mermaid
flowchart TD
    A[Scheduled Terraform run] --> B[Init backend và chọn workspace]
    B --> C[Refresh và tạo plan]
    C --> D{Có thay đổi?}
    D -->|Không| E[Ghi nhận không có drift quan sát được]
    D -->|Có| F[Review plan và audit log]
    F --> G{Thay đổi có được phê duyệt?}
    G -->|Có, cần giữ| H[Cập nhật HCL và đồng bộ state]
    G -->|Không| I[Plan đưa remote về desired state]
    G -->|Chưa rõ| J[Điều tra và tạm dừng apply]
    H --> K[Review normal plan]
    I --> K
    J --> F
    K --> L[Apply theo phê duyệt]
    L --> M[Xác minh remote và state]
~~~

Không nên tự động chạy apply trong scheduled drift detection nếu chưa có quy tắc phân loại rõ ràng. Một thay đổi ngoài Terraform có thể là hành động khẩn cấp, một thay đổi đã được phê duyệt nhưng chưa cập nhật HCL hoặc một hành vi tự động của dịch vụ.

## 19. Xử lý drift khi nhiều team cùng quản lý hạ tầng

Trong môi trường nhiều team, drift thường phản ánh vấn đề ownership hoặc quy trình thay đổi.

Nên thống nhất:

- Team nào sở hữu root module và state.
- Ai có quyền thay đổi trực tiếp tài nguyên.
- Khi nào được phép thao tác khẩn cấp ngoài Terraform.
- Thay đổi ngoài Terraform phải được ghi nhận ở đâu.
- Ai cập nhật HCL sau khi thay đổi được chấp nhận.
- Ai chịu trách nhiệm review và apply plan.
- Những thuộc tính nào do dịch vụ hoặc controller khác quản lý.

Nếu nhiều hệ thống cùng ghi một thuộc tính, drift có thể xuất hiện liên tục. Hãy loại bỏ quyền ghi trùng lặp hoặc xác định một cơ chế đồng bộ rõ ràng.

State locking giúp các Terraform run phối hợp với nhau, nhưng không thay thế chính sách quyền cloud hoặc quy trình change management giữa các team.

## 20. Những lỗi thường gặp khi xử lý drift

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhầm thay đổi HCL đang chờ apply là drift | Điều tra sai nguyên nhân | So sánh configuration, state và remote |
| Chỉ chạy plan với refresh bị tắt | Không quan sát được thay đổi remote mới | Dùng refresh mặc định trong workflow drift |
| Chạy refresh-only mà không cập nhật HCL | Normal plan có thể đề xuất hoàn tác lại | Cập nhật desired state nếu chấp nhận thay đổi |
| Apply normal plan mà không xem thay đổi ngoài Terraform | Có thể đảo ngược hành động khẩn cấp | Review audit log và xác nhận ý định |
| Dùng ignore_changes quá rộng | Che giấu thay đổi quan trọng | Chỉ bỏ qua thuộc tính có owner rõ |
| Cho rằng locking ngăn console/API thay đổi | Drift vẫn xảy ra khi lock đang giữ | Kết hợp IAM, audit và drift detection |
| Không đủ quyền refresh | Plan lỗi hoặc thiếu dữ liệu quan sát | Cấp quyền đọc tối thiểu theo provider |
| Tự động apply mọi plan có thay đổi | Có thể phá thay đổi hợp lệ hoặc gây downtime | Tách detection khỏi remediation |
| Quên kiểm tra workspace | Điều tra hoặc apply nhầm môi trường | Xác nhận workspace và backend key |
| Sửa state bằng tay để xóa drift | Làm sai binding hoặc metadata | Dùng refresh-only hoặc quy trình state được hỗ trợ |

## 21. Quy trình xử lý drift an toàn

Khi phát hiện drift, có thể áp dụng trình tự:

1. **Xác nhận phạm vi:** root module, workspace, backend, resource address và provider identity.
2. **Thu thập plan:** chạy plan có refresh và lưu kết quả bảo mật.
3. **Xác định nguồn thay đổi:** kiểm tra audit log, change record, pipeline và người vận hành.
4. **Phân loại:** thay đổi được phê duyệt, thay đổi ngoài ý muốn, hành vi tự động hoặc lỗi provider/API.
5. **Chọn desired state:** giữ thay đổi mới hay đưa remote về cấu hình hiện tại.
6. **Cập nhật HCL:** nếu chấp nhận thay đổi, sửa cấu hình để thể hiện trạng thái mong muốn mới.
7. **Đồng bộ state:** dùng normal apply khi triển khai thay đổi đã review hoặc refresh-only khi chỉ cần cập nhật state theo remote.
8. **Review lại plan:** xác nhận state, HCL và remote đang hội tụ theo mục tiêu.
9. **Xác minh dịch vụ:** kiểm tra health, network, security, dữ liệu và khả năng vận hành.
10. **Ngăn tái diễn:** điều chỉnh quyền, workflow, ownership hoặc policy.

## 22. Checklist review drift

- [ ] Đã xác nhận đúng backend, workspace và root module.
- [ ] Đã chạy plan với refresh mặc định hoặc refresh-only theo mục tiêu.
- [ ] Đã phân biệt thay đổi HCL với thay đổi ngoài Terraform.
- [ ] Đã xác định resource address và thuộc tính bị drift.
- [ ] Đã kiểm tra provider có đủ quyền đọc trạng thái thực tế.
- [ ] Đã xem audit log hoặc change record để tìm nguồn thay đổi.
- [ ] Đã xác định desired state cần giữ hay hoàn tác.
- [ ] Nếu chấp nhận thay đổi, HCL đã được cập nhật.
- [ ] Nếu chỉ cập nhật state, refresh-only plan đã được review.
- [ ] Nếu hoàn tác, normal plan không chứa replacement hoặc destroy ngoài dự kiến.
- [ ] ignore_changes có phạm vi hẹp và owner rõ ràng.
- [ ] Không dùng state lock như biện pháp ngăn thay đổi ngoài Terraform.
- [ ] Saved plan, state và log được bảo vệ.
- [ ] Có xác minh sau apply và hành động ngăn drift tái diễn.

## 23. Kết luận

Drift là sự sai lệch giữa hạ tầng thực tế và thông tin Terraform đã ghi nhận, trong khi configuration mô tả trạng thái mong muốn. Cần xem đồng thời ba thành phần configuration, state và remote infrastructure để phân biệt drift với thay đổi HCL đang chờ triển khai.

Terraform phát hiện thay đổi thông qua refresh trong plan mặc định. Normal plan đề xuất cách đưa hạ tầng về cấu hình; refresh-only plan cho biết state sẽ thay đổi thế nào để phản ánh remote mà không sửa hạ tầng. Nếu chấp nhận thay đổi ngoài Terraform, hãy cập nhật HCL và đồng bộ state có kiểm soát. Nếu cần hoàn tác, review normal plan và tác động trước khi apply.

Drift detection không phải giám sát thời gian thực và phụ thuộc vào provider, API, quyền truy cập cùng tần suất chạy Terraform. Kết hợp plan định kỳ, audit log, least privilege, ownership rõ ràng và quy trình phê duyệt giúp nhóm phát hiện sai lệch sớm, chọn đúng trạng thái cần giữ và duy trì hạ tầng nhất quán.
