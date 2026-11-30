# Kiểm tra quyền sở hữu trước khi cùng quản lý tài nguyên bằng nhiều công cụ

Một tài nguyên hạ tầng có thể được nhìn thấy từ Terraform, cloud console, Ansible, Kubernetes, Helm, pipeline triển khai hoặc hệ thống policy. Việc nhiều công cụ có thể đọc cùng tài nguyên không có nghĩa chúng nên cùng thay đổi vòng đời và cấu hình của tài nguyên đó. Nếu hai công cụ cùng ghi một thuộc tính, công cụ chạy sau có thể ghi đè công cụ chạy trước. Terraform có thể báo drift và đề xuất đưa resource về cấu hình trong code, trong khi controller khác tiếp tục sửa lại giá trị.

Trước khi đưa tài nguyên hiện có vào Terraform hoặc cho một công cụ khác cùng tham gia quản lý, cần xác định **ai sở hữu resource**, **ai sở hữu từng thuộc tính có thể thay đổi**, **state nào ghi nhận resource**, và **quy trình chuyển giao khi đổi công cụ**. Ranh giới rõ ràng giúp tránh hai hệ thống liên tục ghi đè lẫn nhau, tránh import trùng và giảm nguy cơ destroy nhầm.

Bài học này trình bày cách lập inventory và ownership map, phân biệt quyền đọc với quyền quản lý, xác định ranh giới giữa Terraform và các công cụ khác, chuyển giao resource hiện có vào state, xử lý drift và thiết kế quy trình phối hợp có thể kiểm toán.

## 1. Phân biệt nhìn thấy, sử dụng và sở hữu tài nguyên

Một công cụ có thể truy vấn thông tin về resource mà không sở hữu vòng đời của resource đó. Cần phân biệt ba vai trò:

- **Read/observe:** đọc trạng thái để hiển thị, kiểm tra hoặc làm đầu vào cho quyết định.
- **Consume/reference:** sử dụng ID, endpoint hoặc output của resource do hệ thống khác quản lý.
- **Manage/own:** có quyền tạo, sửa, thay thế và xóa resource hoặc các thuộc tính được giao.

Ví dụ, Terraform tạo VPC và subnet. Một pipeline Kubernetes đọc cluster endpoint để triển khai workload. Kubernetes controller quản lý Deployment và ReplicaSet. Ba công cụ có thể cùng quan sát một môi trường, nhưng mỗi loại đối tượng có owner riêng.

### 1.1. Quyền đọc không đồng nghĩa quyền ghi

Một data source trong Terraform đọc thông tin từ provider API nhưng không nhận quyền quản lý vòng đời của đối tượng đó. Tương tự, Ansible có thể thu thập facts về VM mà không tạo hoặc xóa VM.

Khi thiết kế integration, ưu tiên truyền output hoặc ID từ owner sang consumer. Consumer chỉ nên có quyền đọc nếu không cần thay đổi resource.

### 1.2. Quyền sở hữu theo đối tượng và thuộc tính

Có hệ thống cho phép nhiều công cụ cùng cập nhật các phần khác nhau của một đối tượng. Ví dụ Kubernetes Server-Side Apply theo dõi field manager sở hữu từng field và có thể trả conflict khi manager khác ghi cùng field.

Field-level ownership chỉ an toàn khi API hoặc cơ chế apply hỗ trợ ranh giới rõ ràng. Nếu hai công cụ cùng ghi một field như replica count, image version hoặc IAM policy document, vẫn có xung đột dù mỗi công cụ tuyên bố sở hữu một phần hệ thống.

### 1.3. Một owner chính cho mỗi vòng đời

Với mỗi resource, xác định một công cụ chịu trách nhiệm cho:

- Tạo và định danh resource.
- Thay đổi thuộc tính cấu hình.
- Replacement và migration.
- Xóa và retention.
- State hoặc inventory chính thức.
- Audit và xử lý drift.

Các công cụ khác có thể đọc hoặc quản lý đối tượng phụ thuộc. Nếu cần chia sẻ ownership, ghi cụ thể field nào được chia sẻ và cách giải quyết conflict.

## 2. Vì sao nhiều công cụ cùng quản lý dễ gây xung đột?

Các công cụ IaC và automation thường so sánh trạng thái mong muốn với trạng thái thực tế rồi thực hiện thay đổi để hai trạng thái gần nhau hơn. Nếu có hai nguồn desired state khác nhau, chúng có thể tạo vòng lặp ghi đè.

~~~mermaid
flowchart TD
    A["Terraform desired state: replicas = 3"] --> C["Kubernetes API"]
    B["Controller khác: replicas = 5"] --> C
    C --> D["Giá trị thực tế bị thay đổi liên tục"]
    D --> E["Terraform phát hiện drift"]
    E --> F["Terraform đề xuất đưa về 3"]
    F --> C
    C --> G["Controller khác lại đưa về 5"]
    G --> D
~~~

Hậu quả có thể gồm plan liên tục hiển thị thay đổi, pipeline ghi đè cấu hình do operator cập nhật, controller liên tục reconcile, resource bị replacement hoặc xóa ngoài dự kiến, và audit log khó xác định nguồn thay đổi hợp lệ.

### 2.1. Xung đột giá trị

Hai công cụ đặt cùng một field thành hai giá trị khác nhau. Ví dụ Terraform đặt desired capacity bằng 3, còn autoscaler thay đổi thành 5. Nếu Terraform liên tục áp lại 3, hai hệ thống sẽ tranh quyền điều khiển.

### 2.2. Xung đột vòng đời

Một công cụ tạo resource, công cụ khác import hoặc quản lý resource đó rồi có thể xóa nó khi không còn xuất hiện trong cấu hình. Nếu hai state cùng ghi nhận một remote object, thao tác destroy từ một state có thể làm state còn lại trở nên stale.

### 2.3. Xung đột dependency

Một công cụ có thể xóa hoặc thay thế network, disk, identity hoặc cluster mà công cụ khác đang dùng. Nếu dependency không được thể hiện trong cùng quy trình, consumer có thể mất kết nối hoặc bị xóa tài nguyên nền tảng.

## 3. Lập inventory trước khi nhận ownership

Trước khi đưa resource vào Terraform, cần biết resource đang tồn tại ở đâu và được quản lý bởi hệ thống nào.

| Trường | Ý nghĩa |
|---|---|
| Resource ID | ID từ API/provider |
| Resource type | Loại tài nguyên |
| Account/project/region | Phạm vi quản lý |
| Current owner | Công cụ hoặc nhóm hiện quản lý |
| State/inventory reference | State file, workspace hoặc inventory record |
| Consumers | Hệ thống đang phụ thuộc |
| Writable fields | Thuộc tính công cụ hiện tại có thể thay đổi |
| Lifecycle policy | Ai được tạo, replace, delete |
| Criticality | Mức độ ảnh hưởng khi thay đổi |
| Handoff status | Chưa chuyển, đang chuyển, đã chuyển |

Không dựa vào tên resource hoặc tag đơn lẻ để kết luận ownership. Tag có thể thiếu, sai hoặc đã cũ; đối chiếu ID, state, API metadata, pipeline history và người chịu trách nhiệm.

### 3.1. Xác minh resource và state hiện tại

Đối chiếu resource ID, account/project và region. Cùng một tên có thể xuất hiện ở nhiều account hoặc region; truy vấn nhầm context có thể khiến nhóm tưởng resource chưa tồn tại và tạo thêm resource trùng chức năng.

Trong root module và workspace đã được xác định, có thể dùng các lệnh đọc state:

~~~bash
terraform workspace show
terraform state list
terraform state show 'aws_instance.application'
~~~

Resource có thể nằm trong state khác, nên đối chiếu với inventory backend/workspace đã được phê duyệt. Không kết luận resource chưa được quản lý chỉ vì không xuất hiện trong state hiện tại.

### 3.2. Kiểm tra lịch sử thay đổi

Xem pipeline run, audit event và change record gần nhất. Nếu console hoặc automation đã thay đổi resource, xác định thay đổi có chủ đích hay là drift ngoài quy trình.

### 3.3. Đặt owner và người chịu trách nhiệm

Owner kỹ thuật là công cụ hoặc hệ thống authoritative. Resource owner là nhóm chịu trách nhiệm nghiệp vụ. Hai vai trò có thể khác nhau nhưng phải có người xác nhận thay đổi, xử lý incident và phê duyệt handoff.

## 4. Xây dựng ownership map

Ownership map quy định công cụ nào sở hữu resource hoặc field nào. Đây là tài liệu vận hành để reviewer và pipeline biết thay đổi nào được phép.

| Resource/field | Owner chính | Công cụ consumer | Quy tắc |
|---|---|---|---|
| VPC, subnet, route table | Terraform network state | Kubernetes, Ansible | Consumer chỉ đọc ID/output |
| VM lifecycle và instance type | Terraform compute state | Ansible | Ansible cấu hình OS, không tạo/xóa VM |
| OS packages và service config | Ansible | Monitoring agent | Terraform không sửa cấu hình bên trong OS |
| Kubernetes cluster/node pool | Terraform platform state | Kubernetes controllers | Controller quản lý workload trong cluster |
| Deployment và replicas | Kubernetes/Helm controller | Monitoring | Không để Terraform và autoscaler cùng ghi replicas |
| DNS zone | Terraform DNS state | ExternalDNS | Chỉ định rõ record nào do ExternalDNS quản lý |
| IAM policy document | Một owner được chỉ định | Workload identities | Tránh nhiều công cụ ghi đè cùng policy |

Bảng chỉ là ví dụ. Thực tế cần xét khả năng của API, provider và controller.

### 4.1. Ownership theo resource

Một công cụ sở hữu toàn bộ vòng đời resource. Các công cụ khác chỉ tham chiếu resource qua ID, output, data source hoặc inventory. Đây thường là lựa chọn dễ vận hành nhất cho resource có nhiều thuộc tính liên kết chặt chẽ.

### 4.2. Ownership theo field

Một số API hỗ trợ nhiều writer nếu field ownership được theo dõi rõ. Kubernetes Server-Side Apply là ví dụ: field manager ghi nhận manager sở hữu các field đã apply và có thể trả conflict khi manager khác ghi cùng field.

Nếu dùng cơ chế này, xác định field manager cho từng công cụ, chỉ định field được phép ghi, theo dõi conflict và ownership transfer, không ép ghi đè conflict nếu chưa xác minh owner, và kiểm tra provider/controller thực tế có dùng cơ chế đó hay không.

Không suy ra rằng mọi provider hoặc cloud API đều hỗ trợ field-level ownership.

### 4.3. Ownership theo môi trường và ngoại lệ

Có thể phân quyền theo environment hoặc account/project. Terraform state dev quản lý tài nguyên dev; state production quản lý production. Không để một state quản lý cùng remote resource với state khác chỉ vì cấu hình có cấu trúc tương tự.

Nếu có thao tác khẩn cấp qua console, ghi người thực hiện, resource ID, field thay đổi, lý do, thời gian và thời hạn phải reconcile. Ngoại lệ không được biến thành nguồn desired state thứ hai kéo dài vô thời hạn.

## 5. Ranh giới giữa Terraform và các công cụ khác

Terraform thường phù hợp để quản lý hạ tầng có vòng đời rõ: network, compute, storage, IAM, managed service và nền tảng cloud. Công cụ khác có thể quản lý cấu hình hệ điều hành, workload, triển khai ứng dụng hoặc trạng thái runtime.

### 5.1. Terraform và Ansible

Một cách phân chia thường dùng:

- Terraform tạo VM, network interface, disk, security group và load balancer.
- Terraform xuất IP, hostname, instance ID hoặc connection metadata.
- Ansible dùng inventory từ output để cấu hình OS, package, user và service.
- Ansible không tạo hoặc xóa VM nếu Terraform đã sở hữu vòng đời VM.

Không để Terraform và Ansible cùng quản lý một file cấu hình hoặc cùng ghi một thuộc tính nếu không có cơ chế handoff. Nếu Ansible thay đổi cloud tag trong khi Terraform sở hữu tag đó, plan có thể báo drift.

### 5.2. Terraform và Kubernetes/GitOps

Một ranh giới phổ biến:

- Terraform tạo cluster, node pool, network và IAM integration.
- Kubernetes controllers quản lý Pod, ReplicaSet, Deployment, Service và runtime reconciliation.
- Helm, Argo CD hoặc Flux quản lý release/workload theo quy ước đã chọn.
- Terraform không nên cùng quản lý một Kubernetes object với GitOps controller nếu cả hai cùng reconcile toàn bộ spec.

Có thể dùng Terraform để bootstrap namespace hoặc controller nếu ownership sau đó được chuyển giao rõ ràng. Sau handoff, loại object khỏi Terraform management theo quy trình state phù hợp.

### 5.3. Terraform và cloud console

Console hữu ích cho quan sát và thao tác khẩn cấp. Với resource do Terraform sở hữu, thay đổi ngoài band phải được ghi nhận. Plan tiếp theo cần được review để xác định drift. Nếu thay đổi là mong muốn, cập nhật HCL và input; nếu chỉ tạm thời, có kế hoạch đưa resource về desired state. Không apply plan có thể ghi đè thay đổi khẩn cấp trước khi owner xác nhận.

### 5.4. Terraform và autoscaler

Autoscaler có thể thay đổi capacity theo tải. Nếu Terraform sở hữu cấu hình min/max hoặc policy autoscaling, hãy xác định field nào autoscaler được phép điều chỉnh.

Ví dụ, Terraform có thể sở hữu min/max và scaling policy, trong khi autoscaler sở hữu desired count runtime. Cách phân chia phải được provider và resource API hỗ trợ; dùng ignore_changes có phạm vi hẹp nếu cần để Terraform không liên tục ép desired count về giá trị tĩnh.

### 5.5. Terraform và policy/controller

Admission controller, cloud policy hoặc security automation có thể sửa tag, encryption, network rule hoặc metadata. Xác định policy là validator chỉ chặn, hay mutator thực sự thay đổi resource. Nếu mutator ghi field mà Terraform cũng sở hữu, phải có hợp đồng ownership hoặc điều chỉnh cấu hình để hai hệ thống không xung đột.

## 6. Terraform state là sổ đăng ký ownership

Terraform state liên kết resource address trong cấu hình với remote object ID. Khi Terraform quản lý resource, state là căn cứ để refresh, plan, update và destroy.

State không phải registry toàn cầu. Hai state khác nhau có thể cùng chứa một remote ID nếu quy trình cho phép ghi trùng; Terraform không tự phát hiện mọi trường hợp ownership trùng giữa backend khác nhau.

### 6.1. Một remote resource không nên được quản lý bởi hai state

Nếu hai root module/state cùng khai báo một resource ID, cả hai có thể đọc cùng remote object; một state có thể apply thay đổi mà state kia chưa biết; một state có thể destroy resource trong khi state kia vẫn nghĩ resource tồn tại. Drift và kế hoạch thay đổi trở nên khó dự đoán.

Chia sẻ output hoặc dùng data source để tham chiếu resource không đòi hỏi đưa resource vào state thứ hai.

### 6.2. State lock có phạm vi giới hạn

Backend locking bảo vệ các thao tác đồng thời trên cùng state nếu backend hỗ trợ locking. Nó không khóa cloud console, API call trực tiếp từ script, Ansible/controller khác, Terraform state khác hoặc backend khác trỏ tới cùng remote object.

Vì vậy, state lock không thay thế ownership map hoặc quy trình phối hợp.

### 6.3. Backup và quyền truy cập state

State có thể chứa thông tin nhạy cảm. Trước khi chuyển ownership, dùng backend được bảo vệ và bật locking nếu hỗ trợ, kiểm soát quyền đọc/ghi, tạo backup theo quy trình, không commit state vào Git, không gửi raw state qua ticket/chat và ghi lại state key/workspace cùng người thực hiện handoff.

## 7. Dùng data source khi chỉ cần tham chiếu

Nếu resource do công cụ khác sở hữu, Terraform có thể đọc nó bằng data source thay vì khai báo managed resource.

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}
~~~

Terraform quản lý subnet do root module tạo, còn VPC được đọc từ bên ngoài. Cần bảo đảm data source truy vấn đúng account/region và ID được cấp từ nguồn authoritative.

### 7.1. Data source không chuyển ownership

Data source chỉ đọc. Nó không đưa VPC vào state như managed resource để Terraform destroy hoặc cập nhật VPC.

### 7.2. Tránh lookup mơ hồ

Không tìm resource bằng tag chung như Environment=production nếu có thể trả về nhiều kết quả. Ưu tiên ID ổn định hoặc filter đủ chặt; xác minh số lượng và phạm vi kết quả.

### 7.3. Remote state output

Một module có thể xuất VPC ID hoặc subnet ID để module khác tham chiếu qua remote state. Consumer nhận dữ liệu output mà không sở hữu resource trong state của producer.

Remote state access cũng có thể mở quyền đọc nhiều dữ liệu trong state; chỉ cấp quyền phù hợp và cân nhắc xuất thông tin cần thiết qua interface riêng.

## 8. Import resource hiện có vào Terraform

Nếu quyết định Terraform sẽ trở thành owner của resource hiện tại, cần chuyển ownership có kiểm soát. Import liên kết remote object với Terraform resource address trong state. Import không tự động bảo đảm HCL đã mô tả đúng mọi thuộc tính.

### 8.1. Chuẩn bị trước import

1. Xác định remote resource ID và account/region.
2. Xác định công cụ/state đang sở hữu resource.
3. Thỏa thuận thời điểm dừng writer cũ.
4. Backup state liên quan.
5. Viết resource block với address ổn định.
6. Kiểm tra provider version và schema.
7. Xác nhận không có state khác cùng quản lý resource.

Không import khi chưa biết resource đang được state nào quản lý. Import cùng remote object vào state khác có thể tạo ownership kép.

### 8.2. Dùng import block

Với Terraform hỗ trợ import block, có thể khai báo:

~~~hcl
import {
  to = aws_s3_bucket.artifacts
  id = "existing-artifacts-bucket"
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "existing-artifacts-bucket"
}
~~~

Sau đó chạy init và plan để xem Terraform dự định import và có đề xuất thay đổi cấu hình nào khác không. Import block được hỗ trợ từ Terraform 1.5.0. Kiểm tra tài liệu và provider import identifier của resource type cụ thể.

### 8.3. Dùng lệnh terraform import

~~~bash
terraform import aws_s3_bucket.artifacts existing-artifacts-bucket
~~~

Lệnh này ghi mapping vào state. Nó không tự tạo đầy đủ cấu hình HCL và không thay thế bước review plan sau import.

### 8.4. Plan sau import

Sau import, chạy plan để so sánh configuration với remote object. Nếu plan đề xuất update, replace hoặc destroy, chưa apply ngay. Xác định thuộc tính nào đang thiếu hoặc khác và bổ sung cấu hình để khớp với trạng thái mong muốn.

Mục tiêu của bước handoff là plan đầu tiên sau import không chứa thay đổi ngoài ý muốn. Nếu cần thay đổi thực sự, tách thành change riêng có review.

## 9. Chuyển ownership ra khỏi Terraform

Khi một công cụ khác sẽ tiếp quản resource, cần bỏ mapping khỏi Terraform state đúng cách và chuyển cấu hình sang owner mới.

### 9.1. Phân biệt bỏ quản lý với xóa remote object

terraform state rm loại mapping khỏi state nhưng không xóa remote resource. Sau thao tác này, Terraform không còn quản lý object qua address đó.

Không dùng terraform destroy nếu mục tiêu là chuyển ownership mà vẫn giữ resource.

### 9.2. Dùng removed block khi phù hợp

Trong Terraform version hỗ trợ removed block, có thể khai báo việc bỏ resource khỏi state mà không destroy remote object:

~~~hcl
removed {
  from = aws_instance.application

  lifecycle {
    destroy = false
  }
}
~~~

Review plan để xác nhận hành vi là forget/remove mapping, không xóa remote object. Removed block được hỗ trợ từ Terraform 1.7.0; kiểm tra version constraint và tài liệu CLI đang dùng.

### 9.3. Handoff theo thứ tự

- Tạm dừng pipeline ghi của owner cũ.
- Xác nhận owner mới đã có cấu hình và quyền.
- Thực hiện state removal theo phương án đã review.
- Xác minh resource vẫn tồn tại và owner mới có thể đọc.
- Kích hoạt owner mới theo lịch.
- Theo dõi drift và audit sau handoff.
- Xóa cấu hình cũ sau khi xác nhận owner mới hoạt động ổn định.

Không bật writer mới trước khi biết writer cũ đã dừng, trừ khi API có cơ chế field ownership và quá trình chuyển giao đã được thiết kế.

## 10. Dùng lifecycle ignore_changes có giới hạn

ignore_changes có thể hữu ích khi một thuộc tính được công cụ khác chủ động điều khiển. Ví dụ autoscaler điều chỉnh desired capacity trong khi Terraform vẫn quản lý cấu hình còn lại.

~~~hcl
resource "aws_autoscaling_group" "application" {
  min_size         = var.min_size
  max_size         = var.max_size
  desired_capacity = var.initial_desired_capacity

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Ví dụ minh họa: Terraform không yêu cầu thay đổi desired_capacity trong quá trình update thông thường sau khi resource đã được tạo; autoscaler có thể điều chỉnh giá trị runtime.

### 10.1. ignore_changes không chuyển ownership

Resource vẫn nằm trong Terraform state. Terraform vẫn có thể tạo hoặc destroy resource, quản lý các thuộc tính khác và refresh trạng thái. ignore_changes chỉ điều chỉnh cách Terraform xử lý diff cho thuộc tính được liệt kê.

Nếu một công cụ khác cần sở hữu toàn bộ resource lifecycle, dùng data source hoặc chuyển ownership thay vì thêm nhiều ignore rule.

### 10.2. Chỉ bỏ qua field cụ thể

Tránh ignore_changes = all trừ trường hợp đặc biệt đã được đánh giá kỹ. Bỏ qua quá rộng có thể che drift bảo mật, cấu hình sai hoặc thay đổi ngoài chủ đích.

### 10.3. Ghi rõ owner của field bị bỏ qua

Tài liệu module nên ghi field nào bị ignore, công cụ nào là writer, vì sao cần chia sẻ field, cách kiểm tra giá trị thực tế và ai xử lý khi writer đó ngừng hoạt động. Nếu không có owner rõ ràng, ignore rule chỉ làm giảm khả năng phát hiện drift.

## 11. Drift khi có nhiều công cụ

Drift là khác biệt giữa cấu hình/state mà Terraform mong đợi và trạng thái thực tế được provider đọc. Drift có thể do thay đổi hợp lệ từ công cụ owner khác, thao tác console, controller hoặc thay đổi không được phê duyệt.

| Loại drift | Ví dụ | Cách xử lý |
|---|---|---|
| Authorized drift | Autoscaler thay desired count | Xác nhận field ownership/ignore rule |
| Emergency change | Operator mở tạm firewall | Ghi change, đánh giá và reconcile |
| Accidental drift | Người dùng sửa tag nhầm | Khôi phục desired state hoặc cập nhật code |
| Ownership conflict | Hai controller ghi cùng field | Dừng một writer và làm rõ owner |
| Unknown drift | Không rõ ai thay đổi | Giữ bằng chứng, điều tra audit trước apply |

### 11.1. Plan refresh-only

Có thể dùng refresh-only plan để xem Terraform sẽ cập nhật state thế nào theo trạng thái remote hiện tại:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plan tập trung vào cập nhật state theo remote; nó không đề xuất thay đổi resource để đưa remote về HCL. Review kỹ trước khi apply refresh-only vì state sẽ thay đổi để ghi nhận những gì provider đọc được.

### 11.2. Không tự động sửa mọi drift

Nếu drift là thay đổi hợp lệ do owner khác thực hiện, không vội apply Terraform để ghi đè. Xác định field owner và cập nhật ownership map hoặc ignore rule nếu thiết kế cho phép.

Nếu drift không hợp lệ, cập nhật cấu hình hoặc khôi phục trạng thái theo change process. Luôn giữ audit evidence.

### 11.3. Theo dõi nguồn drift

Kết hợp Terraform plan với cloud audit log, controller events, CI run và change ticket. Terraform có thể phát hiện khác biệt nhưng thường không đủ thông tin để biết chính xác ai đã thay đổi field và vì sao.

## 12. Quản lý tag và metadata khi nhiều công cụ cùng tham gia

Tag thường được nhiều hệ thống dùng để phân loại, cost allocation, inventory và cleanup. Nếu mỗi công cụ ghi toàn bộ tag map, chúng có thể xóa hoặc ghi đè tag của nhau.

### 12.1. Phân chia tag namespace

| Prefix/key | Owner | Ví dụ |
|---|---|---|
| infra:* | Terraform platform | environment, managed-by |
| config:* | Ansible | configuration profile |
| runtime:* | Kubernetes/controller | workload metadata |
| cost:* | FinOps platform | cost center, allocation |
| security:* | Security automation | classification, scan status |

Chỉ áp dụng nếu provider hỗ trợ tag key theo quy ước và các công cụ thực sự chỉ cập nhật phần tag của mình.

### 12.2. Tránh ghi đè toàn bộ tag map

Một số resource/provider coi tag map là một thuộc tính chung. Nếu một công cụ gửi toàn bộ map, tag của công cụ khác có thể bị xóa. Kiểm tra semantics của provider: tags có được merge, replace hay quản lý qua resource riêng.

Nếu API không hỗ trợ partial update an toàn, chỉ định một writer cho toàn bộ tag map hoặc tạo service trung tâm tổng hợp tag.

### 12.3. default_tags và tag riêng

Provider-level default tags giúp chuẩn hóa tag do provider quản lý. Nhưng nếu hệ thống ngoài Terraform thêm tag, cần hiểu provider refresh và diff behavior để tránh Terraform liên tục xóa tag ngoài phạm vi.

Không bỏ qua toàn bộ tags một cách mặc định; việc đó có thể che metadata ownership, security và cost.

## 13. Ownership cho IAM policy và cấu hình dạng document

Một số resource chứa document hoặc danh sách rule mà nhiều công cụ dễ cùng ghi, ví dụ IAM policy, firewall rule, routing rule hoặc Kubernetes manifest.

### 13.1. Một document, một writer

Nếu hai công cụ cùng quản lý một policy document, writer sau có thể thay thế toàn bộ document và xóa statement của writer trước. Tách statement thành resource riêng chỉ khi provider/API thực sự hỗ trợ nhiều attachment độc lập.

### 13.2. Tổng hợp cấu hình ở một nơi

Nếu nhiều nhóm cần đóng góp rule, có thể đưa rule vào source có kiểm soát rồi một owner duy nhất render và apply document cuối. Mỗi nhóm sở hữu phần input của mình; một pipeline sở hữu resource document.

### 13.3. Review quyền thay đổi

Với IAM và network policy, ownership không chỉ là vấn đề vận hành. Ghi ai có quyền sửa, ai review, phạm vi resource và cách rollback. Không cấp quyền rộng để giải quyết xung đột ownership.

## 14. Handoff ownership có kiểm soát

Chuyển giao ownership là một thay đổi vận hành. Cần có thời điểm cutover, bằng chứng và tiêu chí hoàn thành.

### 14.1. Trước handoff

- Xác định resource ID và owner hiện tại.
- Xác định tool/state/inventory đang ghi nhận resource.
- Xác định field và lifecycle operation được owner hiện tại quản lý.
- Xác định consumer và dependency.
- Chọn owner mới và quyền cần thiết.
- Backup state/configuration.
- Chuẩn bị cấu hình đích khớp trạng thái remote.

### 14.2. Trong handoff

- Freeze các writer không liên quan.
- Kiểm tra không có pipeline đang apply.
- Chuyển hoặc import state theo kế hoạch.
- Review plan và xác nhận không có create/replace/destroy ngoài ý muốn.
- Chỉ định thời điểm owner mới bắt đầu reconcile.
- Giữ audit log và change record.

### 14.3. Sau handoff

- Xác nhận owner mới đọc được resource.
- Xác nhận owner cũ không còn ghi resource.
- Chạy plan/read-only reconciliation.
- Theo dõi drift và alert.
- Xác nhận consumer không bị gián đoạn.
- Cập nhật inventory và ownership map.

Handoff chỉ hoàn tất khi có một owner authoritative, state/inventory đúng, writer cũ đã dừng hoặc chỉ còn quyền đọc, owner mới có thể quản lý theo policy và có bằng chứng kiểm tra sau chuyển giao.

## 15. Xử lý sự cố khi hai công cụ đã cùng ghi

Nếu phát hiện hai công cụ đang cùng ghi một resource, trước hết ngăn vòng lặp tiếp tục:

1. Xác định resource ID, field xung đột và hai writer.
2. Tạm dừng một writer theo quyết định của owner có thẩm quyền.
3. Thu thập audit event, plan, controller event và state snapshot.
4. Chọn desired value hợp lệ và owner cuối cùng.
5. Cập nhật cấu hình hoặc field ownership.
6. Reconcile bằng một writer duy nhất.
7. Xác minh resource và consumer.
8. Ghi root cause và biện pháp ngăn tái diễn.

Không chạy hai pipeline liên tiếp để xem công cụ nào thắng. Việc đó làm thay đổi trạng thái và có thể phá hủy bằng chứng.

## 16. Guardrail trong CI/CD

Pipeline có thể ngăn ownership conflict trước khi apply.

### 16.1. Pre-plan checks

- Xác minh root module, backend, workspace và account.
- Kiểm tra resource address có trong ownership inventory.
- Phát hiện resource ID đã được state khác đăng ký nếu có registry trung tâm.
- Kiểm tra provider alias và credential.
- Kiểm tra lock file và commit SHA.

### 16.2. Plan policy

Policy có thể kiểm tra resource type nằm trong phạm vi module, không tạo duplicate resource address/ID theo inventory, không destroy resource có owner khác, field ignore có trong ownership map, thay đổi IAM/network cần approval và import plan không kèm replacement ngoài dự kiến.

Plan policy chỉ kiểm tra được dữ liệu pipeline cung cấp. Nếu không có registry liên công cụ, cần bổ sung inventory hoặc API query đáng tin cậy.

### 16.3. Apply controls

- Chỉ một pipeline được ghi vào cùng state tại một thời điểm.
- Có concurrency group theo state identity.
- Approval gắn với saved plan cụ thể.
- Apply dùng đúng commit, backend, workspace và identity.
- Audit log ghi principal và run ID.
- Nếu state thay đổi làm plan stale, tạo plan mới và review lại.

Concurrency group theo state không ngăn console hoặc công cụ ngoài CI ghi resource. Ownership và quyền API vẫn cần được kiểm soát.

## 17. Ví dụ ranh giới Terraform và Ansible

Terraform tạo VM và xuất thông tin kết nối:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    ManagedBy = "terraform"
    Role      = "application"
  }
}

output "app_private_ip" {
  value = aws_instance.app.private_ip
}
~~~

Ansible nhận IP từ inventory do pipeline tạo và cấu hình OS. Ansible có thể cài package, cập nhật file cấu hình ứng dụng và khởi động service. Terraform tiếp tục sở hữu VM lifecycle, subnet và network interface.

Nếu Ansible cần thay đổi cloud tag, hãy xác định tag đó thuộc namespace nào. Không để Ansible thay đổi thuộc tính mà Terraform coi là authoritative nếu chưa có handoff hoặc ignore rule rõ ràng.

## 18. Ví dụ ranh giới Terraform và Kubernetes

Terraform tạo cluster và network; GitOps controller quản lý workload:

~~~hcl
resource "aws_eks_cluster" "platform" {
  name     = var.cluster_name
  role_arn = var.cluster_role_arn

  vpc_config {
    subnet_ids = var.private_subnet_ids
  }
}

output "cluster_name" {
  value = aws_eks_cluster.platform.name
}
~~~

Pipeline bootstrap có thể dùng output để cấu hình kube context và cài GitOps controller. Sau đó controller quản lý Deployment, Service và các manifest thuộc repository ứng dụng.

Không khai báo cùng một Deployment trong cả Terraform Kubernetes provider và GitOps repository nếu cả hai cùng reconcile spec. Nếu cần chuyển object đã tồn tại, thực hiện handoff rõ ràng và xác nhận owner cũ không còn apply object đó.

## 19. Các lỗi thường gặp

### Hai Terraform state cùng import một remote object

State không có registry toàn cục để tự ngăn mọi duplicate. Chọn một state owner; state khác dùng output hoặc data source.

### Dùng data source nhưng cấp quyền ghi rộng

Data source chỉ đọc qua Terraform, nhưng identity vẫn có thể có quyền ghi ở cấp cloud. Giới hạn IAM theo nhu cầu thực tế.

### Coi state lock là khóa toàn bộ cloud resource

State lock chỉ bảo vệ thao tác cùng state qua backend hỗ trợ. Nó không khóa console, Ansible, controller hoặc state khác.

### Dùng ignore_changes để che mọi drift

Ignore rộng làm mất tín hiệu quan trọng và không chuyển lifecycle ownership. Chỉ ignore field được giao cho writer khác.

### Import rồi apply ngay

Import chỉ tạo mapping state. Plan có thể vẫn đề xuất replacement hoặc destroy nếu HCL không khớp remote object. Review plan trước apply.

### Dùng terraform state rm để xóa resource

State rm chỉ bỏ mapping khỏi state, remote object vẫn tồn tại. Dùng đúng mục tiêu handoff và có owner tiếp nhận.

### Hai công cụ cùng ghi tag hoặc policy document

Một công cụ có thể thay thế toàn bộ map/document và xóa phần của công cụ kia. Xác định một writer hoặc cơ chế merge có hỗ trợ.

### Console emergency change không được ghi nhận

Plan sau đó có thể ghi đè thay đổi hoặc tạo replacement. Ghi audit, ticket và reconcile theo quyết định của owner.

### Chuyển owner nhưng writer cũ vẫn chạy

Hai công cụ tiếp tục reconcile và ghi đè. Freeze writer cũ, xác minh state và chỉ bật owner mới sau cutover.

## 20. Checklist xác minh ownership trước khi quản lý chung

- [ ] Resource ID và account/project/region đã xác minh.
- [ ] Current owner và nhóm chịu trách nhiệm đã rõ.
- [ ] State hoặc inventory chính thức đã xác định.
- [ ] Công cụ consumer chỉ có quyền đọc nếu không cần ghi.
- [ ] Owner của từng field có thể thay đổi đã được ghi.
- [ ] Không có hai state cùng quản lý một remote object.
- [ ] Lifecycle create/replace/delete có một owner authoritative.
- [ ] Dependency và consumer đã được liệt kê.
- [ ] Field-level ownership có hỗ trợ thực sự từ API nếu áp dụng.
- [ ] Tag và policy document không bị nhiều writer thay thế toàn bộ.
- [ ] Handoff có freeze, backup, plan review và audit.
- [ ] CI kiểm tra backend, workspace, identity và concurrency.
- [ ] Drift có nguồn xác định và quy trình xử lý.
- [ ] Có tiêu chí rollback hoặc phục hồi khi handoff thất bại.

## 21. Ghi nhớ

Nhiều công cụ có thể cùng quan sát hoặc sử dụng một resource, nhưng quyền ghi và quyền sở hữu vòng đời phải được phân định. Mỗi resource cần một owner authoritative; nếu chia sẻ field ownership, phải có API hỗ trợ và quy ước manager rõ ràng.

Terraform state liên kết resource address với remote ID; state lock chỉ bảo vệ thao tác trên cùng state qua backend hỗ trợ, không khóa console hay công cụ khác. Dùng data source hoặc remote state output khi chỉ cần tham chiếu. Khi Terraform tiếp nhận resource hiện có, xác minh owner cũ, import vào một state duy nhất và review plan trước apply. Khi chuyển giao ra ngoài, bỏ mapping mà không destroy resource rồi xác nhận writer cũ đã dừng.

Ownership map, inventory, IAM least privilege, plan policy, audit log và quy trình handoff giúp các công cụ phối hợp mà không ghi đè lẫn nhau. Nếu phát hiện hai writer cùng thay đổi một field, dừng một writer, xác định desired state và reconcile bằng owner đã được thống nhất.
