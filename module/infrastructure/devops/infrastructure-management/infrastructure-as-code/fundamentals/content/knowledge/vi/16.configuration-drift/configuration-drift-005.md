# Chọn sửa mã, phục hồi cấu hình mong muốn hoặc ghi nhận ngoại lệ

Configuration drift (sai lệch cấu hình) xuất hiện khi trạng thái hạ tầng thực tế khác với trạng thái mà mã Infrastructure as Code (IaC) mô tả hoặc tổ chức đã phê duyệt. Sai lệch có thể do thao tác thủ công, một pipeline khác, dịch vụ tự điều chỉnh, thay đổi từ nhà cung cấp cloud hoặc một tài nguyên bị nhiều hệ thống cùng quản lý.

Khi phát hiện drift, nhóm cần quyết định cách xử lý dựa trên ý định và quyền sở hữu của thay đổi. Có ba hướng chính:

- **Sửa mã IaC:** khi thay đổi thực tế là có chủ đích và cần trở thành trạng thái mong muốn lâu dài.
- **Phục hồi cấu hình mong muốn:** khi thay đổi thực tế không được phê duyệt hoặc gây vi phạm chính sách.
- **Ghi nhận ngoại lệ:** khi một thuộc tính được phép do hệ thống khác điều khiển hoặc cần giữ tạm thời vì lý do vận hành; ngoại lệ phải có phạm vi, chủ sở hữu và thời hạn.

Không nên áp dụng một plan chỉ vì công cụ đề xuất thay đổi. Trước tiên cần hiểu drift đến từ đâu, tài nguyên thuộc quyền quản lý của ai và trạng thái nào đã được phê duyệt.

## 1. Drift là gì và khác gì thay đổi cấu hình?

Mã IaC mô tả trạng thái mong muốn (desired state). Nền tảng và dịch vụ đang chạy tạo nên trạng thái thực tế (actual state). Công cụ IaC đọc state đã lưu và truy vấn provider để so sánh các thuộc tính mà nó quản lý.

Drift xảy ra khi một thay đổi bên ngoài quy trình IaC làm trạng thái thực tế khác với cấu hình mong muốn. Ví dụ:

- Một người thay đổi kích thước máy chủ trực tiếp trên cloud console.
- Một rule firewall được mở thêm ngoài mã nguồn.
- Một tag bị sửa hoặc xóa thủ công.
- Một tài nguyên bị xóa khỏi nền tảng nhưng vẫn còn trong state.
- Một dịch vụ tự điều chỉnh thuộc tính mà IaC cũng đang cố định.
- Một công cụ quản lý cấu hình khác sửa cùng một thuộc tính.

Cần phân biệt drift với thay đổi mong muốn được thực hiện qua mã. Nếu nhóm sửa instance type trong Terraform rồi plan đề xuất thay đổi máy chủ, đó là thay đổi cấu hình có chủ đích, không phải drift. Drift là khi thực tế thay đổi mà định nghĩa mong muốn chưa được cập nhật tương ứng.

~~~mermaid
flowchart TD
    CODE["Mã IaC / trạng thái mong muốn"] --> COMPARE["Đối chiếu state và hạ tầng"]
    STATE["State đã lưu"] --> COMPARE
    REAL["Trạng thái thực tế"] --> COMPARE
    COMPARE --> RESULT{"Có sai lệch?"}
    RESULT -- "Không" --> OK["Trạng thái phù hợp"]
    RESULT -- "Có" --> TRIAGE["Xác định nguyên nhân và ý định"]
    TRIAGE --> DECISION{"Thay đổi có được phê duyệt?"}
    DECISION -- "Có, cần duy trì" --> CODEFIX["Cập nhật mã IaC"]
    DECISION -- "Không" --> RESTORE["Phục hồi trạng thái mong muốn"]
    DECISION -- "Ngoại lệ / owner khác" --> EXCEPTION["Ghi nhận ngoại lệ có kiểm soát"]
    CODEFIX --> PLAN["Tạo plan và review"]
    RESTORE --> PLAN
    EXCEPTION --> CONTROL["Theo dõi ngoại lệ và thời hạn"]
~~~

State không phải bản sao hoàn chỉnh của hạ tầng. Nó là dữ liệu quản lý giúp công cụ ánh xạ địa chỉ resource với đối tượng thực tế và lưu các thuộc tính đã biết. Vì vậy, cần xem xét cả mã, state, kết quả provider và lịch sử thay đổi khi điều tra drift.

## 2. Những nguyên nhân thường gây drift

### Thao tác thủ công ngoài IaC

Người vận hành có thể thay đổi cấu hình trực tiếp để xử lý sự cố, thử nghiệm hoặc khắc phục nhanh. Nếu thay đổi không được đưa lại vào mã hoặc hoàn nguyên sau sự cố, môi trường sẽ lệch khỏi định nghĩa.

### Nhiều hệ thống cùng quản lý một thuộc tính

Terraform có thể quản lý cấu hình tài nguyên trong khi autoscaler, Kubernetes controller hoặc một công cụ khác cũng điều chỉnh cùng thuộc tính. Nếu hai bên không có ranh giới rõ, chúng có thể liên tục ghi đè lẫn nhau.

### Dịch vụ tự điều chỉnh

Một số dịch vụ thay đổi thuộc tính theo tải, trạng thái vận hành hoặc chính sách nội bộ. Ví dụ, bộ điều khiển mở rộng số lượng instance hoặc nền tảng cập nhật trường trạng thái do hệ thống quản lý. Cần xác định thuộc tính nào là đầu vào mong muốn và thuộc tính nào được phép biến động.

### Pipeline và cấu hình không đồng bộ

Một pipeline có thể triển khai từ commit cũ, dùng file biến sai hoặc ghi vào backend khác. Khi nhiều root configuration hoặc workspace cùng tồn tại, việc chọn nhầm phạm vi cũng tạo ra sai lệch.

### Thay đổi từ nhà cung cấp

Provider hoặc dịch vụ cloud có thể cập nhật giá trị mặc định, trường được tính toán hoặc cách biểu diễn thuộc tính. Không phải mọi khác biệt khi refresh đều là thay đổi ngoài ý muốn. Cần đọc chi tiết thuộc tính và tài liệu provider trước khi kết luận.

### Tài nguyên ngoài phạm vi quản lý

Một tài nguyên được tạo thủ công có thể nằm cạnh tài nguyên IaC quản lý nhưng chưa được import vào state. Nó không nhất thiết là drift của resource đã quản lý; đó có thể là tài nguyên chưa được đưa vào phạm vi quản lý hoặc là tài nguyên được chủ động để ngoài IaC.

## 3. Phát hiện drift

Không nên chỉ chờ người dùng báo có thay đổi. Drift cần được phát hiện bằng plan định kỳ, sự kiện audit và kiểm tra trạng thái từ nền tảng.

### Dùng Terraform plan

Lệnh terraform plan thông thường refresh dữ liệu từ provider trước khi tính toán thay đổi. Nếu resource bị sửa ngoài Terraform và provider có thể đọc thuộc tính đó, plan có thể hiển thị khác biệt giữa cấu hình và trạng thái thực tế.

~~~bash
terraform plan
~~~

Ví dụ mã yêu cầu máy chủ có loại instance cố định:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = "t3.medium"

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

Nếu người vận hành đổi máy chủ thành t3.large trên console, plan có thể đề xuất đưa thuộc tính về t3.medium. Nếu người vận hành xóa tag ManagedBy, plan có thể đề xuất thêm lại tag đó.

Kết quả chính xác phụ thuộc schema và khả năng đọc thuộc tính của provider. Có thuộc tính được tính toán, không hỗ trợ refresh đầy đủ hoặc có hành vi riêng của dịch vụ; không phải mọi thay đổi đều được phát hiện.

### Dùng refresh-only plan

terraform plan -refresh-only tập trung vào việc cập nhật state theo những gì provider đọc được từ hạ tầng thực tế. Nó hữu ích để xem những thay đổi bên ngoài mà Terraform nhận thấy.

~~~bash
terraform plan -refresh-only
~~~

Nếu review và quyết định cập nhật state để phản ánh thực tế, có thể áp dụng:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only apply cập nhật state theo dữ liệu provider đọc được mà không sửa hạ tầng để khớp cấu hình. Vì vậy, nó không tự giải quyết drift; nó chỉ ghi nhận trạng thái thực tế vào state. Nếu mục tiêu là phục hồi cấu hình mong muốn, cần dùng plan thông thường và xem xét các thao tác điều chỉnh.

Không nên áp dụng refresh-only một cách tự động khi chưa xác định thay đổi có được chấp nhận hay không. Việc cập nhật state có thể làm thay đổi thông tin mà các plan sau dùng để quyết định hành động.

### Kết hợp với nguồn quan sát khác

Các nguồn sau có thể bổ sung bối cảnh:

- Audit log của cloud để biết ai đã thay đổi thuộc tính và vào thời điểm nào.
- Configuration inventory hoặc dịch vụ quản lý cấu hình để so sánh trạng thái.
- Cloud policy và compliance scanner để phát hiện cấu hình vi phạm.
- Kubernetes events và controller status để tìm thay đổi do controller tạo ra.
- Log pipeline để biết commit, biến, role và backend của lần triển khai gần nhất.

Plan cho biết công cụ IaC nhìn thấy khác biệt nào; audit log và hệ thống quan sát giúp giải thích vì sao khác biệt xuất hiện.

## 4. Phân loại drift trước khi hành động

Khi có sai lệch, hãy xác định tối thiểu bốn thông tin:

1. **Tài nguyên và thuộc tính nào thay đổi?** Ví dụ ingress rule, instance type, replica count, tag hoặc retention.
2. **Ai hoặc hệ thống nào tạo thay đổi?** Người dùng, pipeline, autoscaler, controller hay nhà cung cấp.
3. **Thay đổi có được phê duyệt không?** Có ticket, incident, change record hoặc quyết định của owner không?
4. **Thuộc tính đó thuộc quyền quản lý của ai?** IaC hiện tại, một module khác hay dịch vụ tự điều chỉnh?

| Loại sai lệch | Ví dụ | Hướng xử lý ban đầu |
|---|---|---|
| Thay đổi có chủ đích, đã phê duyệt | Tăng dung lượng để đáp ứng tải | Sửa mã IaC và review plan |
| Thay đổi ngoài ý muốn | Mở cổng SSH công khai | Đánh giá rủi ro và phục hồi theo chính sách |
| Thay đổi khẩn cấp trong incident | Tăng capacity để khôi phục dịch vụ | Ghi nhận thay đổi, ổn định hệ thống rồi cập nhật mã hoặc hoàn nguyên |
| Thuộc tính do hệ thống khác điều khiển | Autoscaler điều chỉnh desired capacity | Xác định owner và thiết kế ranh giới quản lý |
| Giá trị động hoặc do provider tính toán | ID, timestamp hoặc trạng thái dịch vụ | Xác minh có phải drift cần xử lý hay chỉ là thuộc tính động |
| Tài nguyên chưa được quản lý | Tài nguyên được tạo ngoài IaC | Quyết định import, giữ ngoài phạm vi hay loại bỏ theo quy trình |

Phân loại trước giúp tránh hai lỗi phổ biến: ghi đè một thay đổi hợp lệ bằng cấu hình cũ, hoặc giữ lại một thay đổi nguy hiểm chỉ vì nó đang hoạt động.

## 5. Quyết định 1: Sửa mã IaC khi thay đổi thực tế là có chủ đích

Nếu thay đổi đã được phê duyệt và cần duy trì, mã IaC phải trở thành nguồn mô tả trạng thái mới. Nếu chỉ giữ thay đổi trên console, lần apply sau có thể đảo ngược nó và các môi trường khác không nhận được cùng chính sách.

Quy trình:

1. Xác nhận owner và lý do thay đổi.
2. Kiểm tra thay đổi thực tế có đáp ứng bảo mật, chi phí và kiến trúc không.
3. Sửa input hoặc resource trong mã IaC.
4. Cập nhật tài liệu, biến môi trường và test liên quan.
5. Tạo plan để xác nhận mã mới không đề xuất thay đổi ngoài ý muốn.
6. Review và apply theo quy trình thông thường.
7. Chạy plan lần nữa để xác nhận không còn drift tương ứng.

Ví dụ: nhóm vận hành đã quyết định nâng máy chủ ứng dụng từ t3.medium lên t3.large vì tải tăng. Thay đổi được phê duyệt và cần áp dụng lâu dài. Nhóm cập nhật biến:

~~~hcl
variable "instance_type" {
  description = "Loại máy chủ của ứng dụng"
  type        = string
  default     = "t3.large"
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
}
~~~

Trong dự án thực tế, giá trị production thường được cấp qua file biến hoặc pipeline đã bảo vệ thay vì default chung. Điểm quan trọng là thay đổi mong muốn phải được ghi lại trong mã và đi qua review.

Không nên cập nhật mã chỉ để hợp thức hóa mọi thao tác thủ công. Trước khi chấp nhận, cần xác minh thay đổi có đúng chính sách và được đúng owner phê duyệt.

## 6. Quyết định 2: Phục hồi cấu hình mong muốn khi drift không được chấp nhận

Nếu thay đổi thực tế không được phê duyệt, vi phạm policy hoặc tạo rủi ro, mục tiêu là đưa tài nguyên về trạng thái mong muốn đã được xác nhận.

Ví dụ, nhóm bảo mật có rule cho phép HTTPS từ mạng nội bộ. Một người vô tình thêm rule mở SSH từ 0.0.0.0/0. Nếu mã không khai báo rule đó, plan có thể đề xuất loại bỏ rule ngoài cấu hình khi provider quản lý đầy đủ thuộc tính ingress.

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTPS from approved network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.approved_cidr_blocks
  }
}
~~~

Quy trình phục hồi:

1. Đánh giá mức độ rủi ro và xác định có cần xử lý khẩn cấp không.
2. Xác minh mã IaC hiện tại là cấu hình được phê duyệt.
3. Tạo plan và kiểm tra chính xác resource, thuộc tính sẽ thay đổi.
4. Xem xét tác động đến ứng dụng và các kết nối hợp lệ.
5. Phê duyệt theo quy trình; với vi phạm nghiêm trọng có thể cần quy trình incident/break-glass.
6. Apply plan đã review.
7. Kiểm tra lại cấu hình trên nền tảng và chạy plan lần nữa.

Nếu thay đổi có thể gây gián đoạn, cần phối hợp với owner dịch vụ và thực hiện theo quy trình incident hoặc change management. Không áp dụng một plan lớn chỉ vì nó có thể xóa drift; cần hiểu mọi thao tác create, update, replace và destroy trong plan.

## 7. Quyết định 3: Ghi nhận ngoại lệ có kiểm soát

Một số khác biệt là hợp lệ vì thuộc tính do hệ thống khác điều khiển hoặc cần được giữ trong thời gian giới hạn. Khi đó, nhóm có thể ghi nhận ngoại lệ thay vì liên tục cố sửa một thuộc tính mà IaC không phải owner.

Ngoại lệ không nên chỉ là một comment hoặc một lần bỏ qua plan. Một ngoại lệ có kiểm soát cần có:

- Tài nguyên và thuộc tính cụ thể.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Owner chịu trách nhiệm.
- Hệ thống được phép thay đổi thuộc tính.
- Phạm vi môi trường áp dụng.
- Rủi ro và biện pháp bù trừ.
- Ngày bắt đầu, ngày hết hạn hoặc điều kiện xem xét lại.
- Cách phát hiện khi ngoại lệ vượt phạm vi.

### Dùng lifecycle ignore_changes có giới hạn

Trong Terraform, lifecycle.ignore_changes có thể được dùng khi một thuộc tính được một hệ thống khác quản lý có chủ đích. Ví dụ, một autoscaling service điều chỉnh capacity và Terraform chỉ quản lý các thuộc tính cấu hình còn lại:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.initial_desired_capacity
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Trong ví dụ này, desired_capacity được giao cho cơ chế autoscaling điều chỉnh. Terraform vẫn quản lý các thuộc tính khác như min_size, max_size và subnet. Cần xác nhận resource/provider cụ thể hỗ trợ thuộc tính và hành vi như mong muốn.

ignore_changes không phải cách sửa drift chung. Nếu bỏ qua cả block hoặc quá nhiều thuộc tính, nhóm có thể che giấu thay đổi không an toàn. Chỉ ignore đúng thuộc tính được giao cho owner khác, ghi rõ lý do và có ngày xem xét lại.

### Ngoại lệ không thay thế việc phân quyền

Nếu một đội được phép thay đổi một thuộc tính, cần ghi nhận quyền đó trong mô hình sở hữu và kiểm soát truy cập. Không nên dựa vào ignore_changes để giải quyết xung đột giữa hai hệ thống cùng có quyền sửa tài nguyên.

## 8. Phân biệt ngoại lệ hợp lệ với drift bị bỏ qua

Không phải khác biệt nào cũng nên trở thành ngoại lệ. Một ngoại lệ hợp lệ có owner, lý do, phạm vi và thời hạn. Một drift bị bỏ qua thường không có bằng chứng về quyết định hoặc không ai chịu trách nhiệm.

| Tiêu chí | Ngoại lệ hợp lệ | Drift bị bỏ qua |
|---|---|---|
| Lý do | Có quyết định kỹ thuật hoặc nghiệp vụ | Không rõ hoặc chỉ vì chưa có thời gian xử lý |
| Chủ sở hữu | Có cá nhân/nhóm chịu trách nhiệm | Không xác định owner |
| Phạm vi | Chỉ rõ resource và thuộc tính | Có thể bao phủ quá rộng |
| Thời hạn | Có ngày hết hạn hoặc lịch review | Không có thời điểm xem xét |
| Kiểm soát | Có biện pháp bù trừ và giám sát | Không có kiểm soát bổ sung |
| Trạng thái mã | Được biểu diễn hoặc ghi chú theo quy ước | Mã và thực tế lệch không có giải thích |

Một ngoại lệ hết hạn cần được xử lý như một thay đổi: cập nhật mã để nhận quyền quản lý, trả quyền điều khiển cho IaC hoặc phê duyệt lại theo quy trình.

## 9. Quy trình xử lý drift từ phát hiện đến đóng việc

Một quy trình thống nhất giúp nhóm không bỏ qua bước xác minh ý định.

~~~mermaid
flowchart TD
    A["Plan, scanner hoặc audit phát hiện drift"] --> B["Ghi nhận resource và thuộc tính"]
    B --> C["Xác định nguồn thay đổi và owner"]
    C --> D{"Thay đổi có được phê duyệt?"}
    D -- "Có, cần duy trì" --> E["Cập nhật mã IaC"]
    D -- "Không, không được phép" --> F["Lập plan phục hồi desired state"]
    D -- "Ngoại lệ / owner khác" --> G["Ghi nhận ngoại lệ có thời hạn"]
    E --> H["Review, test và plan"]
    F --> H
    G --> I["Đặt giám sát và lịch xem xét"]
    H --> J["Apply theo quy trình"]
    J --> K["Xác minh thực tế và plan tiếp theo"]
    K --> L["Đóng sự việc và cập nhật bằng chứng"]
~~~

Các bước nên được lưu trong ticket hoặc change record:

1. **Phát hiện:** ghi thời điểm, nguồn phát hiện, môi trường, resource address và thuộc tính khác biệt.
2. **Triage:** xác định severity, nguồn thay đổi, owner và ảnh hưởng dịch vụ.
3. **Quyết định:** sửa mã, phục hồi cấu hình hoặc tạo ngoại lệ.
4. **Thực hiện:** thay đổi qua pull request, pipeline và phê duyệt phù hợp.
5. **Xác minh:** kiểm tra trạng thái thực tế, plan và policy.
6. **Đóng việc:** ghi nguyên nhân gốc, biện pháp phòng ngừa và bằng chứng.

Với drift có rủi ro cao như mở public network, tắt mã hóa hoặc giảm backup, cần đánh giá và xử lý theo quy trình incident. Không chờ đến lịch plan định kỳ nếu đã có bằng chứng vi phạm nghiêm trọng.

## 10. Lập lịch phát hiện drift và cảnh báo

Một pipeline có thể chạy plan định kỳ để tìm drift. Job phát hiện nên dùng danh tính chỉ đọc nếu có thể và không tự động apply thay đổi ngoài quy trình đã phê duyệt.

| Phạm vi | Tần suất gợi ý | Cách xử lý |
|---|---|---|
| Production và tài nguyên nhạy cảm | Nhiều lần mỗi ngày hoặc theo yêu cầu policy | Cảnh báo nhanh, triage theo mức độ |
| Staging | Hằng ngày hoặc theo lịch triển khai | Tạo ticket cho drift chưa giải thích |
| Development | Theo lịch phù hợp với tốc độ thay đổi | Gom nhóm sai lệch và xử lý trong chu kỳ làm việc |
| Shared services | Theo mức độ ảnh hưởng và SLA | Thông báo owner và kiểm tra consumer |

Tần suất thực tế phụ thuộc chi phí API, quy mô tài nguyên, giới hạn provider và yêu cầu phát hiện. Không nên chạy quá dày nếu provider có quota thấp hoặc plan tốn kém; cũng không nên dùng lịch thưa cho tài nguyên có rủi ro cao.

Một job phát hiện drift nên:

- Chọn đúng root configuration, workspace, backend và provider identity.
- Dùng commit và biến đã xác định.
- Tạo plan và lưu kết quả ở nơi có kiểm soát.
- Phân loại lỗi truy cập riêng với drift thực sự.
- Gửi cảnh báo kèm resource address và thuộc tính khác biệt.
- Không tự động apply chỉ vì phát hiện drift.
- Tránh đưa secret hoặc toàn bộ state vào thông báo.

## 11. Phòng ngừa drift trong quy trình vận hành

### Hạn chế thay đổi trực tiếp

Dùng IaC pipeline làm con đường thay đổi thông thường. Quyền sửa trực tiếp trên console nên được giới hạn. Với sự cố, có thể dùng break-glass access nhưng phải có audit, lý do, người phê duyệt và bước đồng bộ lại mã.

### Phân quyền theo trách nhiệm

Tách quyền đọc, quyền plan và quyền apply. Người có quyền đọc có thể hỗ trợ điều tra; quyền ghi cần được cấp cho pipeline hoặc nhóm được phê duyệt. Hạn chế quyền quản trị rộng để giảm khả năng thay đổi ngoài IaC.

### Xác định một owner cho từng thuộc tính

Một tài nguyên có thể được nhiều công cụ quan sát, nhưng mỗi thuộc tính cần có nguồn quản lý chính. Ví dụ, Terraform quản lý min/max capacity, trong khi autoscaler điều chỉnh desired capacity. Ranh giới này phải được ghi trong mã và tài liệu.

### Review plan trước khi apply

Plan cần được xem xét để phát hiện thay đổi ngoài dự kiến. Đặc biệt chú ý các thao tác replace và destroy, thay đổi IAM, network, encryption, backup và public exposure.

### Ghi nhận mọi thay đổi khẩn cấp

Sau khi thao tác break-glass, cần tạo ticket và cập nhật mã hoặc hoàn nguyên. Nếu thay đổi được duy trì, cập nhật mã trước lần triển khai tiếp theo. Nếu không, phục hồi cấu hình mong muốn và xác minh plan sạch.

### Kiểm tra module và policy dùng chung

Module dùng chung cần có policy, test và owner rõ ràng. Thay đổi module có thể ảnh hưởng nhiều môi trường; cần xác định consumer và tạo plan cho các root configuration liên quan.

## 12. Drift trong môi trường có nhiều bộ điều khiển

Trong một hệ thống hiện đại, Terraform, Ansible, Kubernetes controllers, autoscaler và dịch vụ cloud có thể cùng tham gia quản lý. Điều này không nhất thiết sai, miễn là mỗi công cụ sở hữu phần việc rõ ràng.

Ví dụ một cụm Kubernetes:

- Terraform tạo cluster, network và node pool.
- Kubernetes controllers quản lý replica của workload.
- Helm quản lý release và chart.
- Autoscaler điều chỉnh số node hoặc số replica theo chính sách.
- Ansible cấu hình máy chủ ngoài cluster nếu cần.

Nếu Terraform cố định một thuộc tính mà autoscaler cần thay đổi, plan có thể liên tục đề xuất đưa thuộc tính về giá trị cũ. Cần xác định công cụ nào quản lý thuộc tính đó, dùng giao diện phù hợp và tránh để hai controller tranh quyền.

| Thành phần | Owner đề xuất | Thuộc tính/vòng đời |
|---|---|---|
| Cluster và network | Terraform | Tạo, cập nhật và hủy nền tảng |
| Workload Deployment | Kubernetes/Helm | Replica, image và rollout |
| Desired capacity động | Autoscaler | Điều chỉnh theo tải và policy |
| Cấu hình OS trên VM | Ansible | Package, service và file cấu hình |
| Logging/metrics platform | Nhóm observability hoặc IaC nền tảng | Hạ tầng thu thập và quyền truy cập |

Nếu cần thay đổi quyền sở hữu, hãy bàn giao có kiểm soát. Không để hai công cụ cùng ghi một resource trong thời gian dài.

## 13. Đánh giá mức độ nghiêm trọng của drift

Không phải mọi drift đều có mức độ rủi ro giống nhau. Một tag mô tả sai có thể ít ảnh hưởng hơn việc mở database ra Internet hoặc tắt mã hóa.

Có thể phân loại theo các tiêu chí:

- Mức độ phơi lộ dữ liệu hoặc quyền truy cập.
- Ảnh hưởng đến tính sẵn sàng và toàn vẹn dịch vụ.
- Phạm vi tài nguyên và môi trường bị ảnh hưởng.
- Khả năng khôi phục.
- Thay đổi có được phê duyệt và có owner không.
- Có vi phạm policy hoặc yêu cầu tuân thủ không.

| Mức | Ví dụ | Hành động |
|---|---|---|
| Nghiêm trọng | Mở public access, tắt encryption, cấp quyền admin ngoài chính sách | Incident response, cô lập hoặc phục hồi khẩn cấp theo quy trình |
| Cao | Thay đổi network route, backup retention hoặc IAM policy | Triage ưu tiên, review owner và xử lý sớm |
| Trung bình | Sai cấu hình capacity, logging hoặc tag vận hành | Lên kế hoạch sửa mã hoặc reconcile |
| Thấp | Metadata không ảnh hưởng vận hành | Sửa theo chu kỳ hoặc ghi nhận nếu được phép |

Bảng chỉ là ví dụ. Tổ chức cần định nghĩa severity theo hệ thống phân loại sự cố và yêu cầu tuân thủ của mình.

## 14. Những lỗi thường gặp khi xử lý drift

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Apply ngay plan khi chưa xác định nguồn drift | Có thể ghi đè thay đổi hợp lệ hoặc gây gián đoạn | Triage, xác định owner và ý định trước |
| Cập nhật mã để hợp thức hóa mọi thay đổi console | Đưa cấu hình không an toàn vào nguồn sự thật | Kiểm tra phê duyệt và policy trước khi sửa mã |
| Chạy refresh-only rồi nghĩ drift đã được sửa | State phản ánh thực tế mới nhưng hạ tầng vẫn lệch cấu hình mong muốn | Tạo normal plan và reconcile khi cần |
| Dùng ignore_changes quá rộng | Che giấu sai lệch quan trọng | Ignore đúng thuộc tính do hệ khác sở hữu |
| Không ghi nhận thao tác break-glass | Không truy vết được thay đổi và nguyên nhân | Audit, ticket và đồng bộ mã sau incident |
| Nhiều công cụ cùng quản lý một thuộc tính | Các controller liên tục ghi đè lẫn nhau | Phân định owner và ranh giới quản lý |
| Xem mọi khác biệt provider là drift cần sửa | Tạo thay đổi không cần thiết | Kiểm tra computed attributes và hành vi provider |
| Không kiểm tra resource replacement | Có thể gây downtime hoặc mất dữ liệu | Review plan, backup và rollout phù hợp |
| Chỉ phát hiện drift bằng lịch chạy thủ công | Sai lệch có thể tồn tại quá lâu | Tích hợp scheduled plan, audit và policy scanner |
| Ngoại lệ không có thời hạn | Cấu hình tạm thời trở thành trạng thái vĩnh viễn | Gán owner, expiry và lịch review |

## Danh sách kiểm tra khi xử lý configuration drift

- [ ] Xác định resource, thuộc tính, môi trường và thời điểm phát hiện.
- [ ] Kiểm tra plan và nguồn quan sát bổ sung như audit log hoặc event.
- [ ] Phân biệt drift thực tế với thay đổi mã có chủ đích và thuộc tính động.
- [ ] Xác định người hoặc hệ thống đã tạo thay đổi.
- [ ] Xác định owner của resource và từng thuộc tính liên quan.
- [ ] Đánh giá severity, ảnh hưởng bảo mật, dữ liệu và tính sẵn sàng.
- [ ] Chọn rõ một hướng: cập nhật mã, phục hồi desired state hoặc ghi nhận ngoại lệ.
- [ ] Review plan trước khi apply; đặc biệt xem replace và destroy.
- [ ] Nếu dùng refresh-only, hiểu rằng thao tác này cập nhật state chứ không sửa hạ tầng.
- [ ] Nếu dùng ignore_changes, giới hạn đúng thuộc tính và ghi lý do.
- [ ] Ngoại lệ có owner, phạm vi, biện pháp bù trừ và thời hạn.
- [ ] Xác minh trạng thái thực tế sau xử lý và chạy plan tiếp theo.
- [ ] Ghi lại nguyên nhân gốc và biện pháp phòng ngừa.
- [ ] Tích hợp phát hiện drift định kỳ và cảnh báo theo mức độ rủi ro.

Configuration drift là tín hiệu cho thấy mã, hạ tầng thực tế và quyền sở hữu thay đổi chưa còn đồng bộ. Xử lý đúng bắt đầu từ việc xác định ý định: thay đổi được phê duyệt thì cập nhật mã; thay đổi ngoài ý muốn thì phục hồi trạng thái mong muốn; thuộc tính được giao cho hệ thống khác hoặc cần giữ tạm thời thì ghi nhận ngoại lệ có kiểm soát. Quy trình này giúp giữ IaC làm nguồn sự thật, đồng thời vẫn hỗ trợ các nhu cầu vận hành thực tế.

