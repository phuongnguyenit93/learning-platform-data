# Chạy lại cùng cấu hình để quan sát tính lũy đẳng

Một trong những đặc tính quan trọng của Infrastructure as Code (IaC) là khả năng chạy lại cùng một định nghĩa nhiều lần mà không tạo ra thay đổi ngoài ý muốn. Khi cấu hình mô tả trạng thái mong muốn, công cụ IaC cần đưa hạ tầng về trạng thái đó và giữ trạng thái ổn định qua các lần chạy tiếp theo.

Đặc tính này thường được gọi là tính lũy đẳng (idempotency). Với một cấu hình lũy đẳng, lần chạy đầu có thể tạo hoặc cập nhật tài nguyên; những lần chạy sau với cùng đầu vào sẽ không tạo thêm tài nguyên trùng lặp hoặc lặp lại side effect không cần thiết. Nếu có thay đổi bên ngoài làm hạ tầng lệch khỏi cấu hình, công cụ cần phát hiện sai lệch và đưa hệ thống hội tụ trở lại trạng thái mong muốn theo kế hoạch được review.

Bài thực hành dùng Terraform và provider local để quan sát hành vi này mà không cần tạo tài nguyên cloud. Người học sẽ tạo một file, chạy lại cùng cấu hình, sửa file bên ngoài để mô phỏng drift, sau đó chạy plan/apply để quan sát quá trình hội tụ.

## 1. Hiểu tính lũy đẳng trong IaC

Trong toán học, một phép biến đổi f là lũy đẳng nếu áp dụng nó nhiều lần cho cùng một đầu vào không làm thay đổi kết quả sau lần đầu:

\[
f(f(x)) = f(x)
\]

Trong IaC, có thể hiểu đơn giản:

- Cấu hình mô tả trạng thái mong muốn.
- Công cụ đọc state và trạng thái thực tế mà provider quan sát được.
- Công cụ tính toán phần chênh lệch.
- Apply đưa tài nguyên về trạng thái mong muốn.
- Chạy lại cùng cấu hình khi không có thay đổi bên ngoài sẽ cho kết quả ổn định.

Ví dụ, cấu hình yêu cầu một file có nội dung xác định. Lần apply đầu tạo file. Lần apply tiếp theo nhận thấy file đã tồn tại và nội dung đúng, vì vậy không cần ghi lại hoặc tạo thêm file thứ hai.

Một cấu hình không lũy đẳng có thể tạo thêm tài nguyên mỗi lần chạy, thay đổi giá trị không cần thiết, hoặc kích hoạt side effect lặp lại. Những hành vi này làm pipeline khó dự đoán và tăng rủi ro khi chạy định kỳ.

### Lũy đẳng không có nghĩa là mọi lần chạy đều không làm gì

Nếu hạ tầng bị thay đổi bên ngoài, lần chạy kế tiếp có thể cần sửa lại tài nguyên. Điều đó vẫn phù hợp với mục tiêu hội tụ. Tính lũy đẳng nói về kết quả ổn định khi cùng trạng thái đầu vào và cùng trạng thái mong muốn; nó không có nghĩa công cụ phải bỏ qua drift.

| Tình huống | Hành vi mong đợi |
|---|---|
| Lần chạy đầu, tài nguyên chưa tồn tại | Tạo tài nguyên theo cấu hình |
| Chạy lại, không có thay đổi bên ngoài | Không có thay đổi cần áp dụng |
| Tài nguyên bị chỉnh sửa ngoài IaC | Phát hiện drift và đề xuất hội tụ |
| Mã IaC thay đổi có chủ đích | Tạo plan thể hiện thay đổi mới |
| Đầu vào không ổn định mỗi lần chạy | Có thể tạo thay đổi lặp lại ngoài ý muốn |

## 2. Phân biệt idempotency, convergence và repeatability

Ba khái niệm có liên quan nhưng mô tả các khía cạnh khác nhau.

**Idempotency (tính lũy đẳng)** nói rằng lặp lại cùng một thao tác với cùng điều kiện không tạo thêm tác động ngoài dự kiến sau khi trạng thái đã đạt yêu cầu.

**Convergence (tính hội tụ)** nói về quá trình đưa trạng thái thực tế về trạng thái mong muốn. Nếu tài nguyên bị thay đổi, công cụ phát hiện và điều chỉnh để hai trạng thái trở lại phù hợp.

**Repeatability (khả năng tái lập)** nói rằng cùng mã, phiên bản công cụ, provider, đầu vào và điều kiện môi trường có thể tạo ra kết quả tương đương. Tái lập còn phụ thuộc việc khóa phiên bản, quản lý biến và kiểm soát nguồn dữ liệu.

Ví dụ:

- Một Terraform plan không có thay đổi sau lần apply trước là dấu hiệu hội tụ ổn định.
- Một playbook Ansible dùng module khai báo trạng thái package là present có thể chạy nhiều lần mà không cài lại package đã có.
- Một pipeline dùng timestamp mới trong tag ở mỗi lần chạy có thể không tái lập vì đầu vào thay đổi liên tục.

Cần bảo đảm cả ba khía cạnh: cấu hình có thể chạy lặp lại, trạng thái hội tụ đúng và lần chạy tiếp theo không tạo thay đổi thừa.

## 3. Chuẩn bị môi trường thực hành an toàn

Bài thực hành sử dụng Terraform với provider local để tạo một file thử nghiệm. Toàn bộ thao tác chỉ ảnh hưởng đến thư mục lab hiện tại.

Tạo một thư mục riêng, ví dụ:

~~~text
iac-idempotency-lab/
  main.tf
~~~

Không chạy bài lab trong repository production hoặc thư mục chứa dữ liệu quan trọng. Không dùng backend production, cloud credential hay provider có quyền thay đổi hạ tầng thật cho bài tập này.

Kiểm tra công cụ:

~~~bash
terraform version
~~~

Cần cài Terraform CLI và có quyền ghi trong thư mục lab. Provider local sẽ được tải về khi chạy init.

## 4. Viết cấu hình Terraform đầu tiên

Tạo file main.tf với nội dung:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "greeting" {
  filename = "generated.txt"
  content  = "Infrastructure as Code is repeatable.\n"
}

output "generated_file" {
  description = "Đường dẫn file được quản lý bởi Terraform"
  value       = local_file.greeting.filename
}
~~~

Cấu hình này khai báo một file có tên generated.txt và nội dung cố định. Terraform quản lý file thông qua resource local_file.

Provider version được giới hạn trong một dải tương thích. File dependency lock được tạo khi init để ghi lại phiên bản provider đã chọn. Trong dự án thực tế, cần commit file lock vào version control để các môi trường dùng cùng provider version.

Không thêm timestamp, UUID mới hoặc giá trị ngẫu nhiên vào nội dung file trong bài lab. Mục tiêu là giữ đầu vào ổn định để quan sát kết quả khi chạy lặp lại.

## 5. Định dạng, khởi tạo và xác thực cấu hình

Chạy các lệnh từ thư mục iac-idempotency-lab:

~~~bash
terraform fmt
terraform init
terraform validate
~~~

Ý nghĩa:

- fmt chuẩn hóa định dạng HCL.
- init tải provider và khởi tạo working directory.
- validate kiểm tra cấu trúc và kiểu dữ liệu cấu hình.

Ở bài lab này không khai báo remote backend, do đó Terraform sử dụng local state trong thư mục làm việc. Không dùng cách lưu state local này cho môi trường nhiều người hoặc pipeline production.

Sau khi init, kiểm tra các file được tạo. Terraform có thể tạo thư mục .terraform và file dependency lock. State sẽ xuất hiện sau lần apply đầu.

## 6. Quan sát lần plan và apply đầu tiên

Tạo plan:

~~~bash
terraform plan -out=first.tfplan
~~~

Plan dự kiến cho biết Terraform sẽ tạo resource local_file.greeting vì file chưa được quản lý và chưa tồn tại.

Áp dụng plan:

~~~bash
terraform apply first.tfplan
~~~

Sau khi apply thành công:

- File generated.txt được tạo trong thư mục lab.
- Terraform ghi ánh xạ resource vào state.
- Output generated_file hiển thị đường dẫn file.
- Lần triển khai đầu tiên hoàn tất.

Có thể kiểm tra nội dung file bằng lệnh:

~~~powershell
Get-Content .\generated.txt
~~~

Kết quả mong đợi:

~~~text
Infrastructure as Code is repeatable.
~~~

Đây là lần đầu cấu hình được áp dụng. Việc tạo file là thay đổi dự kiến, không phải dấu hiệu cấu hình thiếu lũy đẳng.

## 7. Chạy lại cùng cấu hình để quan sát no-op

Không sửa main.tf, không sửa file generated.txt và không thay đổi biến đầu vào.

Chạy plan lần thứ hai:

~~~bash
terraform plan
~~~

Terraform nên hiển thị thông báo tương đương:

~~~text
No changes. Your infrastructure matches the configuration.
~~~

Sau đó có thể chạy apply lần nữa:

~~~bash
terraform apply
~~~

Terraform sẽ tạo plan mới và thông báo không có thay đổi cần thực hiện. File không bị tạo thành bản sao mới và không có resource bổ sung.

Đây là quan sát cốt lõi của bài lab:

| Lần chạy | Trạng thái trước chạy | Kết quả mong đợi |
|---|---|---|
| 1 | Chưa có file, chưa có binding trong state | Tạo file và ghi state |
| 2 | File có nội dung đúng, state đã ghi nhận | No-op, không có thay đổi |
| 3 | Không có thay đổi kể từ lần 2 | Tiếp tục no-op |

Không cần tạo một file khác cho mỗi lần apply. Resource address local_file.greeting vẫn đại diện cho cùng một đối tượng được quản lý.

### Kiểm tra mã thoát của plan

Có thể dùng tùy chọn detailed-exitcode để phân biệt trạng thái:

~~~powershell
terraform plan -detailed-exitcode
$LASTEXITCODE
~~~

Mã thoát thường được hiểu như sau:

- 0: plan thành công và không có thay đổi.
- 1: lỗi khi tạo plan.
- 2: plan thành công và có thay đổi được đề xuất.

Trong pipeline, cần xử lý mã 2 như trạng thái có thay đổi cần review, không phải lỗi kỹ thuật. Mã 1 mới là lỗi tạo plan.

## 8. Quan sát state và trạng thái thực tế

State lưu thông tin Terraform dùng để liên kết địa chỉ resource với đối tượng thực tế. Với bài lab, có thể xem resource đang được quản lý:

~~~bash
terraform state list
~~~

Kết quả mong đợi có địa chỉ:

~~~text
local_file.greeting
~~~

Xem chi tiết binding:

~~~bash
terraform state show local_file.greeting
~~~

Các thuộc tính quan trọng gồm filename, content hoặc thông tin checksum mà provider lưu trữ, tùy schema phiên bản provider.

Cần phân biệt:

- **Desired configuration:** nội dung và đường dẫn trong main.tf.
- **Terraform state:** dữ liệu ánh xạ và thuộc tính Terraform đã biết.
- **Actual state:** file đang tồn tại trên filesystem.

Một lần plan có thể refresh dữ liệu từ provider rồi so sánh với cấu hình. Nếu file thực tế khác với nội dung mong muốn, Terraform có thể phát hiện khác biệt.

Không chỉnh sửa file state bằng tay. Nếu cần kiểm tra sâu, dùng lệnh state được hỗ trợ và bảo vệ nội dung vì state có thể chứa dữ liệu nhạy cảm trong các dự án thực tế.

## 9. Mô phỏng drift bằng cách thay đổi file bên ngoài

Để quan sát khả năng hội tụ, hãy sửa file generated.txt bằng một thao tác ngoài Terraform.

Ví dụ PowerShell:

~~~powershell
Set-Content -Path .\generated.txt -Value "Changed outside Terraform"
~~~

Đọc lại file:

~~~powershell
Get-Content .\generated.txt
~~~

Bây giờ trạng thái thực tế đã khác cấu hình mong muốn. Chạy:

~~~bash
terraform plan
~~~

Terraform sẽ refresh resource thông qua provider và phát hiện file có nội dung không còn khớp. Plan có thể đề xuất cập nhật hoặc thay thế resource theo schema và hành vi của phiên bản provider.

Điều quan trọng là đọc plan trước khi apply. Với bài lab local, thay đổi chỉ giới hạn ở file generated.txt. Trong môi trường cloud, drift có thể liên quan đến quyền, mạng, database hoặc dữ liệu; không được apply một cách tự động khi chưa hiểu tác động.

### Phân biệt drift với thay đổi mong muốn

Nếu người vận hành cố ý thay đổi nội dung file, cần quyết định một trong hai hướng:

- Cập nhật mã để nội dung mới trở thành desired state.
- Giữ mã hiện tại và để Terraform phục hồi file về nội dung đã khai báo.

Không nên vừa thay đổi file ngoài Terraform vừa mong lần apply tiếp theo giữ thay đổi đó trong khi mã vẫn mô tả giá trị cũ.

## 10. Apply để đưa trạng thái về cấu hình mong muốn

Trong bài lab, nếu mục tiêu là khôi phục nội dung khai báo trong main.tf, chạy plan và review trước:

~~~bash
terraform plan -out=reconcile.tfplan
~~~

Xác nhận plan chỉ tác động đến file lab rồi áp dụng:

~~~bash
terraform apply reconcile.tfplan
~~~

Kiểm tra lại:

~~~powershell
Get-Content .\generated.txt
~~~

Nội dung cần trở về:

~~~text
Infrastructure as Code is repeatable.
~~~

Chạy plan thêm một lần:

~~~bash
terraform plan
~~~

Kết quả mong đợi là no-op. Quá trình quan sát gồm ba giai đoạn:

1. Tạo tài nguyên từ trạng thái chưa tồn tại.
2. Chạy lại cùng cấu hình và không có thay đổi.
3. Phát hiện drift, hội tụ về desired state, rồi trở lại no-op.

Đó là cách thể hiện trực quan giữa idempotency và convergence.

## 11. Thử thay đổi cấu hình có chủ đích

Tính lũy đẳng không ngăn nhóm thay đổi hạ tầng khi yêu cầu thực sự thay đổi. Nếu desired state thay đổi trong mã, Terraform cần tạo plan mới tương ứng.

Ví dụ sửa content trong main.tf:

~~~hcl
resource "local_file" "greeting" {
  filename = "generated.txt"
  content  = "The desired state has been updated.\n"
}
~~~

Chạy plan:

~~~bash
terraform plan
~~~

Plan sẽ thể hiện thay đổi cần thiết để file khớp nội dung mới. Review và apply:

~~~bash
terraform apply
~~~

Chạy plan lại sau apply. Nếu không có thay đổi bên ngoài, kết quả phải trở về no-op.

Như vậy, lũy đẳng không có nghĩa cấu hình bất biến. Nó có nghĩa cùng một cấu hình và điều kiện không tạo ra thay đổi mới sau khi trạng thái đã hội tụ.

## 12. Những mẫu cấu hình làm mất tính lũy đẳng

Một số mẫu có thể khiến mỗi lần chạy tạo ra giá trị khác hoặc lặp lại side effect.

### Dùng giá trị thời gian thay đổi ở mỗi lần plan

Ví dụ:

~~~hcl
resource "some_resource" "example" {
  name = "application"

  tags = {
    LastEvaluatedAt = timestamp()
  }
}
~~~

timestamp() được đánh giá lại trong mỗi lần chạy. Giá trị tag thay đổi liên tục, khiến plan có thể luôn đề xuất update.

Nếu cần ghi nhận thời điểm release, hãy truyền một release identifier ổn định từ pipeline và chỉ thay đổi khi có release mới. Không dùng thời gian hiện tại làm giá trị cấu hình thường trực nếu không có yêu cầu rõ ràng.

### Tạo tên resource ngẫu nhiên mỗi lần

Nếu mã tự tạo một tên mới trong mỗi lần chạy bằng script ngoài Terraform, pipeline có thể tạo resource mới thay vì nhận diện resource cũ.

Hãy dùng tên xác định từ environment, service và một định danh ổn định. Nếu cần random provider, lưu kết quả trong state và chỉ thay đổi khi input hoặc keeper được thay đổi có chủ đích.

### Dùng count với danh sách có thứ tự không ổn định

Nếu danh sách đầu vào thay đổi thứ tự, resource address dựa trên index có thể bị dịch chuyển và tạo plan thay đổi nhiều resource.

Với tập đối tượng có định danh ổn định, cân nhắc for_each dùng key có ý nghĩa. Điều này giúp Terraform liên kết từng instance với đúng đối tượng khi danh sách thay đổi.

~~~hcl
variable "subnets" {
  type = map(string)
}

resource "some_resource" "subnet_binding" {
  for_each = var.subnets

  subnet_id = each.value
}
~~~

Đây là ví dụ cấu trúc; resource type và thuộc tính phải được thay bằng loại tài nguyên thực tế của provider.

### Đưa dữ liệu không ổn định vào cấu hình

Data source đọc dữ liệu thay đổi liên tục, external program trả kết quả khác nhau hoặc API bên ngoài không ổn định có thể làm plan thay đổi qua mỗi lần chạy.

Cần xác định dữ liệu nào là input có chủ đích, dữ liệu nào là trạng thái động và cách pin hoặc version hóa nguồn dữ liệu.

## 13. Side effect và provisioner

Một số hành động không được quản lý trực tiếp bằng desired state có thể tạo side effect khó lặp lại an toàn.

Ví dụ:

- Gửi email hoặc thông báo mỗi lần pipeline chạy.
- Tạo bản ghi ngoài hệ thống mà không có khóa định danh ổn định.
- Chạy script tạo user mới mỗi lần thực thi.
- Gọi API bên ngoài mà không kiểm tra đối tượng đã tồn tại.
- Dùng provisioner để chạy lệnh không có cơ chế nhận diện trạng thái trước/sau.

Terraform provisioner thường gắn với vòng đời resource, nhưng side effect bên ngoài có thể không được state phản ánh đầy đủ. Khi resource bị thay thế hoặc provisioner chạy lại, hành động có thể lặp lại.

Ưu tiên resource/provider native hoặc công cụ quản lý cấu hình có cơ chế khai báo trạng thái. Nếu bắt buộc dùng script, thiết kế script có tính lũy đẳng:

1. Kiểm tra đối tượng hoặc trạng thái đã tồn tại.
2. Chỉ tạo hoặc cập nhật khi cần.
3. Dùng định danh ổn định để tránh tạo trùng.
4. Xử lý retry và lỗi giữa chừng.
5. Trả exit code phản ánh đúng kết quả.
6. Không ghi secret vào output.
7. Có thể chạy lại sau khi bị gián đoạn.

Một script có thể chạy nhiều lần mà không tạo thêm user, rule hoặc bản ghi trùng lặp nếu nó kiểm tra trạng thái trước khi thực hiện.

## 14. Tính lũy đẳng trong Ansible và công cụ cấu hình

Khái niệm này không chỉ áp dụng cho Terraform. Công cụ quản lý cấu hình như Ansible cũng hướng đến việc mô tả trạng thái cần đạt.

Ví dụ Ansible:

~~~yaml
- name: Ensure nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present

- name: Ensure nginx is enabled and running
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
~~~

Chạy playbook nhiều lần không cần cài lại package nếu package đã hiện diện và service đã chạy đúng trạng thái.

So sánh với cách gọi lệnh trực tiếp:

~~~yaml
- name: Run package installation command
  ansible.builtin.command: apt-get install -y nginx
~~~

Task command chỉ thực thi lệnh; Ansible không tự hiểu đầy đủ trạng thái mong muốn của package. Có thể phải dùng module chuyên biệt hoặc điều kiện creates/removes và changed_when phù hợp. Ưu tiên module khai báo trạng thái vì chúng có thể kiểm tra trạng thái hiện tại trước khi thay đổi.

Tính lũy đẳng của từng task cần được đánh giá cùng thứ tự task và side effect tổng thể của playbook.

## 15. State, locking và chạy đồng thời

Cùng một cấu hình không bảo đảm hai pipeline có thể apply đồng thời một cách an toàn.

Terraform state là dữ liệu dùng để theo dõi resource. Nếu nhiều tiến trình cùng ghi một state, kết quả có thể xung đột hoặc một plan cũ được áp dụng sau khi state đã thay đổi.

Các nguyên tắc:

- Dùng remote backend và locking được hỗ trợ cho môi trường dùng chung.
- Chỉ cho phép một luồng ghi tại một thời điểm trên cùng state.
- Xác định workspace và backend đúng trước khi plan/apply.
- Không tái sử dụng saved plan sau khi state hoặc input thay đổi.
- Tạo plan mới sau khi một lần apply khác đã cập nhật state.
- Phân tách state theo ownership và lifecycle hợp lý.

Locking giúp tuần tự hóa thao tác ghi nhưng không giải quyết việc hai pipeline dùng nhầm backend key hoặc cùng quản lý một resource trong hai state khác nhau. Cần thêm guardrail về identity, workspace và ownership.

## 16. Eventual consistency và thời gian hội tụ

Một số API cloud không phản ánh thay đổi ngay lập tức trên mọi endpoint. Sau khi tạo IAM role, DNS record hoặc load balancer target, một số truy vấn có thể tạm thời trả về trạng thái cũ.

Đây là eventual consistency. Nó có thể khiến lần kiểm tra ngay sau apply chưa thấy kết quả cuối cùng dù thao tác tạo đã thành công.

Cách xử lý:

- Dùng waiter hoặc cơ chế chờ trạng thái do provider/SDK hỗ trợ.
- Đặt timeout tổng thể.
- Retry có giới hạn cho lỗi tạm thời.
- Phân biệt lỗi propagation với lỗi cấu hình.
- Không retry vô hạn.
- Sau khi đạt trạng thái, chạy kiểm tra chức năng thực tế.

Không nên thêm sleep cố định dài vào mọi resource nếu có waiter hoặc health check cụ thể. Một điều kiện chờ dựa trên trạng thái thực tế dễ dự đoán hơn một khoảng delay tùy ý.

## 17. Kiểm tra tính lũy đẳng trong CI/CD

Pipeline có thể biến bài thực hành thành một kiểm soát tự động.

Một luồng tham khảo:

~~~mermaid
flowchart TD
    CODE["Commit mã IaC"] --> STATIC["Format, validate và lint"]
    STATIC --> PLAN1["Tạo plan lần đầu"]
    PLAN1 --> REVIEW["Review và approval"]
    REVIEW --> APPLY1["Apply"]
    APPLY1 --> VERIFY["Kiểm tra resource và dịch vụ"]
    VERIFY --> PLAN2["Tạo plan lần hai"]
    PLAN2 --> RESULT{"Có thay đổi ngoài dự kiến?"}
    RESULT -- "Không" --> PASS["Đạt kiểm tra hội tụ"]
    RESULT -- "Có" --> INVESTIGATE["Điều tra drift hoặc input không ổn định"]
    INVESTIGATE --> FIX["Sửa mã hoặc xử lý ngoại lệ"]
    FIX --> PLAN2
~~~

Các kiểm soát nên có:

- Format, validate và lint.
- Pin provider/module version và lưu dependency lock file.
- Tạo plan trong đúng backend/workspace.
- Review thao tác replace/destroy.
- Apply theo approval.
- Kiểm tra trạng thái resource sau apply.
- Chạy plan lại để xác nhận không còn thay đổi ngoài dự kiến.
- Ghi nhận drift nếu plan tiếp theo không no-op.
- Bảo vệ state và artifact chứa dữ liệu nhạy cảm.

Trong môi trường production, không nên tự động apply lần hai chỉ để kiểm tra lũy đẳng. Hãy chạy plan và yêu cầu review nếu có thay đổi. Bài lab local mới dùng apply lặp lại để quan sát hành vi một cách an toàn.

## 18. Đọc kết quả khi plan thứ hai vẫn có thay đổi

Nếu plan lần hai vẫn đề xuất thay đổi, không kết luận ngay provider bị lỗi. Hãy kiểm tra theo thứ tự:

1. Có ai hoặc tiến trình nào thay đổi tài nguyên ngoài IaC không?
2. Biến đầu vào có ổn định giữa hai lần chạy không?
3. Có timestamp, UUID hoặc dữ liệu động trong cấu hình không?
4. Provider có đọc được đầy đủ thuộc tính thực tế không?
5. Có dịch vụ khác đang điều khiển cùng thuộc tính không?
6. Có resource bị thay thế hoặc tạo lại do địa chỉ/index thay đổi không?
7. Có eventual consistency hoặc lỗi API tạm thời không?
8. Có pipeline khác đang cập nhật cùng state hoặc resource không?

Bảng chẩn đoán:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mỗi lần plan đều đổi tag | Giá trị thời gian hoặc input thay đổi | Tìm timestamp và nguồn biến |
| Resource liên tục bị replace | ForceNew attribute, ID hoặc key không ổn định | Đọc diff và schema provider |
| Resource xuất hiện trùng lặp | Tên tạo động hoặc state không nhận diện resource cũ | Kiểm tra địa chỉ, ID và state |
| Plan thay đổi sau thao tác thủ công | Drift | Đối chiếu actual state và audit log |
| Lần chạy ngay sau apply chưa thấy resource | Eventual consistency | Dùng waiter và kiểm tra trạng thái sau timeout |
| Hai pipeline có plan khác nhau | Backend, input hoặc commit khác nhau | So sánh run metadata và state |
| Ansible luôn báo changed | Task dùng command/shell không khai báo trạng thái | Chuyển sang module chuyên biệt hoặc điều kiện idempotent |

## 19. Các nguyên tắc để duy trì tính lũy đẳng

- Mô tả trạng thái mong muốn thay vì chỉ liệt kê lệnh phải chạy.
- Dùng resource và module có hành vi khai báo trạng thái.
- Giữ input ổn định và version hóa.
- Dùng định danh resource ổn định.
- Tránh timestamp hoặc random value không cần thiết.
- Quản lý side effect bằng resource native hoặc script có kiểm tra trạng thái.
- Dùng state và locking đúng cách.
- Xác định rõ owner của từng thuộc tính.
- Phát hiện drift và review plan trước khi reconcile.
- Có timeout và retry giới hạn cho API eventual consistency.
- Chạy kiểm tra no-op sau khi apply trong môi trường phù hợp.
- Lưu bằng chứng để truy vết commit, provider, input và state.

Tính lũy đẳng là thuộc tính của cả quy trình, không chỉ của một dòng HCL. Mã, provider, state, pipeline, đầu vào và các hệ thống bên ngoài cần phối hợp để lần chạy lặp lại tạo kết quả ổn định.

## 20. Những lỗi thường gặp khi kiểm tra idempotency

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chạy lại cấu hình nhưng thay đổi input | Không thể kết luận hành vi lũy đẳng | Giữ nguyên commit và biến khi so sánh |
| Dùng timestamp trong resource argument | Plan liên tục đề xuất update | Dùng release identifier ổn định |
| Tạo tên resource ngẫu nhiên ngoài state | Tạo resource trùng lặp | Dùng tên xác định hoặc lưu random result trong state |
| Apply mà không review plan | Có thể reconcile sai hoặc phá tài nguyên | Plan và review trước thay đổi |
| Bỏ qua drift | Hạ tầng không còn khớp desired state | Phân loại và xử lý drift |
| Dùng command task không kiểm tra trạng thái | Task báo changed ở mỗi lần chạy | Dùng module khai báo trạng thái |
| Chạy nhiều apply đồng thời | State race hoặc lock conflict | Locking và concurrency control |
| Retry vô hạn | Che giấu lỗi cấu hình và kéo dài pipeline | Timeout và retry có giới hạn |
| Nhầm no-op với dịch vụ khỏe mạnh | Resource đúng nhưng ứng dụng vẫn lỗi | Kết hợp health, network và permission tests |
| Chỉnh state thủ công | Mất tính nhất quán và khó phục hồi | Dùng state commands được hỗ trợ |

## Danh sách kiểm tra bài thực hành

- [ ] Tạo thư mục lab riêng, không dùng môi trường production.
- [ ] Khóa phiên bản provider và khởi tạo Terraform.
- [ ] Cấu hình resource có đầu vào cố định.
- [ ] Chạy format, init và validate.
- [ ] Tạo plan đầu tiên và xác nhận resource sẽ được tạo.
- [ ] Apply lần đầu và kiểm tra file thực tế.
- [ ] Chạy plan lần hai và xác nhận không có thay đổi.
- [ ] Chạy apply lần hai và xác nhận không có resource mới.
- [ ] Kiểm tra địa chỉ resource trong state.
- [ ] Sửa file bên ngoài để mô phỏng drift.
- [ ] Chạy plan và xác nhận khác biệt được phát hiện.
- [ ] Review plan trước khi reconcile.
- [ ] Apply để đưa file về nội dung mong muốn.
- [ ] Chạy plan lần cuối và xác nhận no-op.
- [ ] Giải thích được khác biệt giữa idempotency, convergence và repeatability.
- [ ] Nhận diện được timestamp, random input, side effect và concurrency có thể phá vỡ tính ổn định.

Qua bài thực hành, người học quan sát được rằng IaC không chỉ tạo tài nguyên một lần. Một cấu hình tốt có thể được chạy lặp lại, phát hiện sai lệch và đưa trạng thái thực tế trở lại trạng thái mong muốn. Khi lần chạy tiếp theo không còn thay đổi ngoài dự kiến, hệ thống đã hội tụ và quy trình có thể tiếp tục vận hành với kết quả dễ dự đoán hơn.
