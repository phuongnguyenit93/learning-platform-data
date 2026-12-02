# Giữ một nguồn quản lý rõ ràng cho mỗi tài nguyên hoặc thuộc tính

Một môi trường hạ tầng có thể được quản lý bởi nhiều công cụ: Terraform hoặc OpenTofu tạo cloud resource, Ansible cấu hình hệ điều hành, CloudFormation quản lý một số stack AWS, Kubernetes controller duy trì workload, còn GitOps đồng bộ manifest từ Git. Mỗi công cụ có thể phù hợp với một lớp công việc khác nhau. Vấn đề xuất hiện khi hai công cụ cùng cho rằng mình có quyền quyết định trạng thái của cùng một tài nguyên hoặc cùng một thuộc tính.

Ví dụ, Terraform đặt số replica của Deployment là 3 trong khi Horizontal Pod Autoscaler (HPA) điều chỉnh số replica theo tải. Một lần apply có thể đưa số replica về 3; HPA lại tăng lên 6; lần apply tiếp theo có thể ghi đè kết quả autoscaling. Tương tự, Ansible có thể chỉnh file cấu hình trên máy chủ trong khi một image hoặc cloud-init khác lại ghi nội dung khác vào cùng file.

Để tránh xung đột, cần xác định **một nguồn quản lý có thẩm quyền cho mỗi tài nguyên hoặc phạm vi thuộc tính**. Điều đó không có nghĩa toàn bộ hệ thống chỉ được dùng một công cụ. Nhiều công cụ có thể phối hợp nếu ranh giới sở hữu rõ ràng, giao diện bàn giao được kiểm soát và mọi thay đổi đều có đường đi được xác định.

## 1. Nguồn quản lý có thẩm quyền là gì?

Nguồn quản lý có thẩm quyền (authoritative source) là nơi xác định trạng thái mong muốn và có quyền áp dụng thay đổi cho một tài nguyên hoặc thuộc tính cụ thể.

Nguồn đó có thể là:

- Một root configuration Terraform/OpenTofu cùng state tương ứng.
- Một CloudFormation stack và template của stack.
- Một Pulumi project và stack.
- Một playbook hoặc role Ansible chịu trách nhiệm cho cấu hình máy chủ.
- Một Git repository được GitOps controller đồng bộ.
- Một Kubernetes controller như Deployment controller, HPA hoặc operator.
- Một hệ thống quản lý cấu hình hoặc nền tảng cloud có cơ chế điều khiển riêng.

Cần phân biệt nguồn mô tả mong muốn với công cụ thực thi. Git có thể là nơi lưu manifest đã review; Argo CD hoặc Flux là controller đọc Git và áp dụng manifest vào cluster. Trong trường hợp đó, Git là nguồn mong muốn, còn GitOps controller là tác nhân reconcile.

Tương tự, mã Terraform trong repository mô tả tài nguyên, backend state ghi nhận những đối tượng Terraform quản lý và pipeline thực thi plan/apply. Ba phần này có vai trò khác nhau nhưng cùng thuộc một chuỗi quản lý.

## 2. Vì sao một tài nguyên không nên có nhiều người ghi không phối hợp?

Khi nhiều công cụ cùng quản lý một đối tượng, mỗi công cụ có thể giữ một bản mô tả hoặc bản ghi trạng thái riêng. Nếu chúng không trao đổi thay đổi, các lần reconcile có thể ghi đè lẫn nhau.

Các vấn đề thường gặp:

- **Ghi đè qua lại:** công cụ A đặt giá trị X, công cụ B đặt giá trị Y; mỗi lần chạy lại làm trạng thái đổi liên tục.
- **Drift liên tục:** công cụ đọc thấy khác biệt và liên tục cố đưa tài nguyên về trạng thái riêng của nó.
- **Mất thay đổi hợp lệ:** autoscaler, operator hoặc người vận hành điều chỉnh một thuộc tính nhưng công cụ khác hoàn nguyên.
- **Khó truy nguyên:** audit log cho thấy nhiều danh tính thay đổi cùng một tài nguyên; không rõ thay đổi nào là quyết định có chủ đích.
- **Plan khó dự đoán:** công cụ đọc state cũ hoặc không biết một công cụ khác đã thay đổi thuộc tính nào.
- **Khôi phục không nhất quán:** rollback một công cụ có thể làm hỏng trạng thái do công cụ còn lại quản lý.

Ví dụ, Terraform quản lý một EC2 instance và Ansible cài package trên máy đó. Đây là phối hợp hợp lý nếu ranh giới được phân định: Terraform sở hữu vòng đời instance, network interface và security group; Ansible sở hữu package, service và file cấu hình bên trong hệ điều hành. Xung đột xảy ra nếu cả hai cùng quản lý user data, file cấu hình hoặc một thuộc tính mà cả hai đều thường xuyên ghi.

## 3. Phân biệt quyền sở hữu tài nguyên và quyền sở hữu thuộc tính

Có hai mức ranh giới cần xác định.

**Quyền sở hữu tài nguyên (resource ownership)** xác định công cụ nào tạo, cập nhật và xóa đối tượng. Ví dụ, một Terraform state sở hữu một VPC và các subnet của nó.

**Quyền sở hữu thuộc tính (field/attribute ownership)** xác định công cụ nào được phép điều chỉnh một phần cấu hình của đối tượng. Mức này hữu ích khi nhiều controller cần tương tác với cùng một object nhưng mỗi controller chịu trách nhiệm cho một nhóm trường khác nhau.

Ví dụ Kubernetes Deployment có thể được quản lý bởi GitOps controller, trong khi HPA điều chỉnh số replica theo metric. Một cách thiết kế là để Git quản lý template, image, label, resource requests và các trường cấu hình ứng dụng; HPA quản lý số replica runtime thông qua cơ chế autoscaling. Manifest Git không nên liên tục ép replica về một giá trị cố định nếu HPA là bên có thẩm quyền cho thuộc tính đó.

Tuy nhiên, không phải mọi công cụ đều hỗ trợ field ownership tinh vi. Terraform thường quản lý một resource theo schema của provider và có thể gửi cập nhật nhiều thuộc tính cùng lúc. Nếu cần nhiều bên ghi vào cùng một resource, phải xác nhận provider, API và công cụ có hỗ trợ cách phân chia đó hay không. Khi không có cơ chế field ownership đáng tin cậy, hãy tách tài nguyên hoặc chọn một chủ sở hữu duy nhất.

## 4. Lập bản đồ quyền sở hữu trước khi triển khai

Một ownership map ghi rõ tài nguyên, nguồn mong muốn, công cụ thực thi, state hoặc phạm vi, chủ sở hữu nhóm và các bên chỉ được đọc hoặc yêu cầu thay đổi.

Ví dụ:

| Tài nguyên/phạm vi | Nguồn có thẩm quyền | Công cụ thực thi | Bên tiêu thụ |
|---|---|---|---|
| VPC, subnet, route table | Terraform platform state | Terraform | Workload modules |
| IAM role cho workload | Terraform identity state | Terraform | Kubernetes service account / ứng dụng |
| Package và service trên VM | Ansible role | Ansible | Ứng dụng chạy trên VM |
| File cấu hình Nginx | Ansible role hoặc image build, chọn một | Ansible hoặc image pipeline | Nginx |
| Kubernetes Deployment spec | Git repository | Argo CD/Flux | Kubernetes controllers |
| Replica count tự động | HPA policy và metric | HPA controller | Deployment controller |
| Database schema | Migration repository | Migration job | Ứng dụng |
| Database instance và backup policy | Data foundation state | Terraform hoặc CloudFormation | Workload applications |

Bảng này chỉ là ví dụ. Một tổ chức có thể chọn công cụ khác, nhưng phải ghi rõ quyết định thực tế và tránh để một dòng có nhiều nguồn authoritative không được phân định.

Ownership map nên trả lời được:

1. Ai tạo tài nguyên lần đầu?
2. Nơi nào lưu trạng thái mong muốn?
3. Công cụ nào có quyền cập nhật hoặc xóa?
4. Những nhóm nào chỉ đọc hoặc tiêu thụ output?
5. Thuộc tính nào được controller/runtime tự điều chỉnh?
6. Thay đổi khẩn cấp được thực hiện ở đâu và làm sao đưa trở lại nguồn quản lý?
7. Ai phê duyệt khi chuyển quyền sở hữu?

## 5. Phân ranh giới giữa Terraform và Ansible

Terraform/OpenTofu thường quản lý vòng đời hạ tầng: instance, network, database, load balancer, IAM và các dịch vụ cloud. Ansible thường quản lý trạng thái bên trong máy: package, user, service, file cấu hình và tác vụ vận hành.

Một quy trình phối hợp phổ biến:

1. Terraform tạo VM, network interface, security group và thông tin kết nối.
2. Pipeline lấy địa chỉ hoặc inventory data từ output của Terraform.
3. Ansible kết nối tới VM và cài package, cấu hình service.
4. Ứng dụng được triển khai qua pipeline phát hành riêng.
5. Nếu VM bị thay thế, Terraform tạo máy mới và pipeline chạy lại Ansible trên máy mới.

Ví dụ Terraform công bố địa chỉ máy:

~~~hcl
output "web_private_ip" {
  description = "Địa chỉ riêng của máy web"
  value       = aws_instance.web.private_ip
}
~~~

Ansible inventory có thể được tạo từ output này hoặc lấy từ một nguồn inventory tập trung. Ansible không nên tự tạo một VM khác để thay thế đối tượng do Terraform quản lý.

### Tránh hai công cụ cùng quản lý một file

Nếu cloud-init ghi file Nginx lúc boot và Ansible cũng quản lý file đó, lần chạy Ansible có thể sửa file; lần thay instance tiếp theo cloud-init lại tạo nội dung khác. Chọn một cơ chế làm nguồn chính cho file:

- Nếu file là một phần của image bất biến, quản lý trong image build.
- Nếu file thay đổi theo host hoặc môi trường, quản lý bằng Ansible.
- Nếu cloud-init chỉ bootstrap agent để Ansible tiếp quản, giới hạn cloud-init ở bước bootstrap và không tiếp tục ghi file do Ansible sở hữu.

Ghi rõ ranh giới trong role, template và tài liệu vận hành.

## 6. Phân ranh giới giữa Terraform và CloudFormation

Terraform và CloudFormation đều có thể quản lý tài nguyên AWS. Không nên để cả hai cùng tạo và cập nhật một VPC, bucket hoặc database mà không có cơ chế bàn giao rõ ràng.

Có thể phối hợp theo hai cách:

- Chia theo tài nguyên: CloudFormation sở hữu một stack, Terraform sở hữu các tài nguyên khác và chỉ tham chiếu output của stack kia.
- Chia theo miền hệ thống: một nhóm quản lý stack nền tảng bằng CloudFormation, nhóm khác dùng Terraform quản lý workload trong phạm vi riêng.

Nếu Terraform cần dùng thông tin từ CloudFormation, hãy tiêu thụ outputs qua một giao diện được kiểm soát. Tránh khai báo lại cùng tài nguyên trong Terraform chỉ vì muốn tham chiếu nó.

Khi chuyển tài nguyên từ CloudFormation sang Terraform hoặc ngược lại, phải có quy trình import/adoption và bàn giao quyền sở hữu. Không chạy hai công cụ đồng thời trên cùng resource trong giai đoạn chuyển tiếp nếu chưa có kế hoạch cụ thể để ngăn ghi đè.

## 7. Phân ranh giới giữa Terraform và Kubernetes/GitOps

Terraform có thể tạo cluster, node group, network, IAM role và một số tài nguyên Kubernetes. GitOps controller thường quản lý manifest ứng dụng bên trong cluster.

Một cách phân chia thường gặp:

- Terraform sở hữu cluster, node pool, network, IAM và các thành phần nền tảng.
- GitOps repository sở hữu Deployment, Service, ConfigMap và các manifest ứng dụng.
- Kubernetes controllers sở hữu trạng thái runtime do controller điều khiển, như số Pod thực tế của Deployment.
- HPA sở hữu mục tiêu replica động dựa trên metric.
- Operator sở hữu các tài nguyên con được tạo từ custom resource theo logic của operator.

Tránh để Terraform và GitOps cùng áp dụng một Deployment. Nếu Terraform tạo object đó trong khi Argo CD/Flux cũng reconcile manifest, mỗi lần chạy có thể ghi đè trường của bên kia hoặc tạo drift liên tục.

Có thể để Terraform cài đặt Argo CD hoặc Flux, nhưng sau khi controller tiếp quản ứng dụng, Terraform không nên tiếp tục quản lý cùng manifest ứng dụng nếu không có cơ chế bàn giao được hỗ trợ và kiểm chứng.

## 8. Kubernetes field ownership và Server-Side Apply

Kubernetes Server-Side Apply (SSA) cho phép API server theo dõi field manager nào quản lý những trường nào trong object thông qua metadata managed fields. Điều này hỗ trợ nhiều actor cùng cập nhật object khi các phạm vi trường được phân chia rõ.

Ví dụ, GitOps manager có thể quản lý image, labels và pod template; HPA controller cập nhật trường replicas. API server có thể phát hiện xung đột khi một manager cố nhận quyền sở hữu trường đang do manager khác quản lý.

Một số lưu ý:

- Field manager cần có tên ổn định để audit và nhận diện.
- Tránh dùng force conflicts như giải pháp mặc định; thao tác này có thể chiếm quyền sở hữu trường từ manager khác.
- Kiểm tra managedFields khi điều tra xung đột.
- Không giả định mọi client hoặc controller đều dùng SSA; một số dùng update/patch theo cơ chế khác.
- Cấu hình GitOps phải loại trừ hoặc bỏ quản lý các trường do controller khác chịu trách nhiệm khi cách tích hợp yêu cầu.
- Kiểm tra hành vi cụ thể của phiên bản Kubernetes và công cụ GitOps.

SSA hỗ trợ chia quyền sở hữu trường ở cấp API object; nó không tự động giải quyết mọi xung đột giữa Terraform, Helm, kubectl, operator và GitOps. Phải xác định ai quản lý từng trường và cách từng công cụ gửi cập nhật.

## 9. Controller runtime và dữ liệu do hệ thống tự điều chỉnh

Không phải mọi thay đổi trên tài nguyên đều là drift cần hoàn nguyên. Một số thuộc tính được thiết kế để thay đổi trong runtime:

- HPA thay đổi số replica.
- Cluster autoscaler tăng hoặc giảm node.
- Kubernetes controller cập nhật status và endpoint.
- Cloud provider gán địa chỉ IP, ARN, endpoint hoặc metadata.
- Load balancer thay đổi trạng thái backend.
- Managed service tự điều chỉnh thuộc tính vận hành.

Cần phân biệt **spec/configuration** (cấu hình mong muốn do người quản lý đặt), **status/runtime** (trạng thái do controller và nền tảng báo cáo) và **computed attributes** (thuộc tính được nền tảng cấp phát).

Nguồn quản lý nên sở hữu các trường cấu hình có chủ đích. Không nên cố ghi đè status hoặc giá trị runtime do controller quản lý. Khi provider có schema phản ánh các trường đó, hãy kiểm tra tài liệu và dùng cơ chế ignore hoặc field ownership phù hợp thay vì bỏ qua toàn bộ drift.

## 10. Dùng ignore_changes có chọn lọc

Terraform có lifecycle meta-argument **ignore_changes** để bỏ qua thay đổi của một số thuộc tính trong quá trình lập kế hoạch cập nhật. Cơ chế này hữu ích khi một hệ thống khác được chỉ định quản lý thuộc tính cụ thể.

Ví dụ minh họa:

~~~hcl
resource "aws_autoscaling_group" "app" {
  name             = "payments-app"
  min_size         = 2
  max_size         = 10
  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Trong trường hợp này, Terraform vẫn quản lý Auto Scaling Group và các thuộc tính khác, còn thay đổi desired capacity được bỏ qua để một cơ chế autoscaling khác điều chỉnh.

Cần kiểm tra tương tác với provider và chính sách autoscaling cụ thể. **ignore_changes không chuyển quyền sở hữu tự động** cho công cụ khác; nó chỉ thay đổi cách Terraform lập kế hoạch cho thuộc tính đó. Tổ chức vẫn phải ghi rõ ai là bên có thẩm quyền, ai được phép thay đổi và cách xử lý khi bên kia ngừng hoạt động.

Không nên dùng ignore_changes rộng trên nhiều thuộc tính chỉ để làm plan sạch. Làm vậy có thể che drift quan trọng và khiến cấu hình không còn phản ánh trạng thái mong muốn. Mỗi thuộc tính bị bỏ qua cần có lý do, owner và cách kiểm tra riêng.

## 11. Chia sẻ tài nguyên bằng tham chiếu, không tạo bản sao

Một tài nguyên dùng chung nên có một nơi sở hữu. Các thành phần khác tiêu thụ thông tin cần thiết thông qua output, data source, API hoặc configuration store.

Ví dụ, một network state tạo VPC và subnet; workload state chỉ nhận subnet ID:

~~~hcl
variable "private_subnet_ids" {
  type        = list(string)
  description = "Subnet riêng do network foundation cung cấp"
}

resource "aws_instance" "app" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_ids[count.index]
}
~~~

Workload sử dụng ID đã được cấp. Nó không khai báo lại VPC hoặc subnet. Điều này giữ quyền sở hữu ở network foundation và giảm nguy cơ hai state cùng quản lý một tài nguyên.

Khi chia sẻ dữ liệu giữa state, chỉ công bố outputs cần thiết. Remote state có thể chứa nhiều thông tin nhạy cảm hơn những giá trị consumer cần. Với yêu cầu bảo mật cao, dùng parameter store hoặc interface hẹp thay vì cấp quyền đọc toàn bộ state.

## 12. Import và chuyển giao quyền sở hữu

Trong thực tế, tài nguyên có thể được tạo thủ công hoặc đang do công cụ khác quản lý. Để chuyển sang một nguồn có thẩm quyền mới, cần quy trình adoption thay vì chỉ thêm resource block rồi apply.

Một quy trình bàn giao điển hình:

1. Xác định tài nguyên, ID thực, owner hiện tại và mọi công cụ đang tác động.
2. Chọn nguồn quản lý mới và xác định phạm vi thuộc tính sẽ tiếp quản.
3. Dừng hoặc khóa các pipeline cũ có thể ghi vào tài nguyên trong thời gian chuyển giao.
4. Backup state và cấu hình của công cụ hiện tại; lưu lại thuộc tính quan trọng.
5. Import/adopt tài nguyên vào công cụ mới bằng cơ chế được hỗ trợ.
6. Hoàn thiện cấu hình để phản ánh trạng thái thực tế và chính sách mong muốn.
7. Chạy plan/preview và xác nhận không có destroy/create ngoài ý muốn.
8. Chỉ sau khi xác minh mới gỡ liên kết quản lý cũ theo quy trình của công cụ cũ.
9. Cập nhật ownership map, quyền IAM, pipeline và tài liệu.
10. Theo dõi các lần reconcile tiếp theo để xác nhận không còn ghi đè.

Terraform import hoặc import block liên kết một tài nguyên có sẵn với địa chỉ resource trong state. Nó không tự động tạo ra cấu hình hoàn chỉnh và không đảm bảo plan sau import sẽ không thay đổi tài nguyên. Cần kiểm tra schema, giá trị mặc định, thuộc tính computed và hành vi replace của provider.

Không xóa state cũ trước khi bàn giao hoàn tất. Mất state có thể làm công cụ cũ quên tài nguyên vẫn đang tồn tại, trong khi pipeline cũ vẫn có thể chạy và tạo xung đột.

## 13. Xử lý thay đổi khẩn cấp và drift

Có thể cần sửa trực tiếp trên console hoặc cluster trong sự cố. Điều đó không nhất thiết sai, nhưng phải có quy trình đưa thay đổi trở lại nguồn quản lý có thẩm quyền.

Quy trình đề xuất:

1. Ghi nhận lý do khẩn cấp, người thực hiện, thời gian và phạm vi thay đổi.
2. Xác định tài nguyên/thuộc tính nào bị sửa và công cụ nào sở hữu nó.
3. Nếu thay đổi cần duy trì, cập nhật source of truth và review qua pull request hoặc quy trình tương đương.
4. Nếu thay đổi chỉ tạm thời, ghi rõ thời hạn và cách hoàn nguyên.
5. Chạy plan/refresh/diff phù hợp để hiểu drift.
6. Kiểm tra các công cụ khác có thể ghi đè thay đổi hay không.
7. Đồng bộ trạng thái và xác minh lần reconcile kế tiếp.
8. Đóng sự cố bằng bằng chứng và cập nhật ownership map nếu ranh giới cũ chưa rõ.

Không nên chỉ sửa trực tiếp trên nền tảng rồi để mã cũ tồn tại. Lần apply hoặc reconcile tiếp theo có thể hoàn nguyên thay đổi, tạo gián đoạn hoặc khiến nhóm không thể tái tạo môi trường.

## 14. Kiểm soát quyền ghi ở pipeline và nền tảng

Ownership rõ ràng cần được thực thi bằng quyền truy cập và thiết kế pipeline.

Một số biện pháp:

- Dùng IAM role hoặc service identity riêng cho từng pipeline/state.
- Giới hạn quyền update/delete theo phạm vi tài nguyên.
- Pipeline consumer chỉ đọc outputs hoặc configuration cần thiết.
- Tách quyền deploy compute khỏi quyền thay đổi database và backup.
- Dùng concurrency control để tránh nhiều job cùng ghi một state hoặc stack.
- Yêu cầu review/approval cho thay đổi có tác động rộng.
- Ghi audit log và giữ request ID để truy nguyên.
- Không dùng credential quản trị toàn quyền cho mọi công cụ.
- Đặt policy kiểm tra ownership metadata hoặc tag nếu nền tảng hỗ trợ.

Tag như **ManagedBy**, **Owner**, **Environment** và **Service** có thể hỗ trợ truy vấn và audit. Tuy nhiên, tag chỉ là metadata; nó không thay thế state, quyền IAM hoặc cơ chế ngăn một công cụ khác sửa tài nguyên.

## 15. Kiểm tra xung đột ownership trong review

Trước khi merge hoặc apply, người review có thể kiểm tra:

- Tài nguyên mới đã có owner trong ownership map chưa?
- Tài nguyên có đang tồn tại trong state hoặc stack khác không?
- Một pipeline khác có quyền ghi cùng tài nguyên không?
- Có controller/autoscaler nào quản lý một thuộc tính trong manifest không?
- Có thuộc tính nào được ignore_changes hoặc bỏ qua trong GitOps không? Owner của chúng là ai?
- Output/data source có được dùng để tham chiếu tài nguyên dùng chung không?
- Thay đổi có chuyển resource từ công cụ này sang công cụ khác không?
- Có import/adoption và kế hoạch rollback phù hợp không?
- Quyền pipeline có khớp với phạm vi sở hữu không?
- Audit log và cảnh báo drift có thể xác định nguồn ghi không?

Có thể bổ sung kiểm tra tự động bằng policy as code, static analysis hoặc script đối chiếu ownership registry với resource address, tag và stack inventory. Kiểm tra tự động hỗ trợ phát hiện trùng lặp nhưng không thay thế việc xác định trách nhiệm nghiệp vụ.

## 16. Ví dụ tổng hợp: Terraform, Ansible và Kubernetes cùng hoạt động

Một ứng dụng web có thể được quản lý như sau:

~~~mermaid
flowchart TD
    A["Terraform platform state"] --> B["VPC, subnet, security group, VM/cluster"]
    B --> C["Outputs / inventory"]
    C --> D["Ansible"]
    D --> E["OS packages and host services"]
    F["Git repository"] --> G["GitOps controller"]
    G --> H["Kubernetes Deployment and Service"]
    H --> I["Deployment controller"]
    J["HPA metrics policy"] --> K["HPA controller"]
    K --> I
~~~

Quyền sở hữu được chia như sau:

| Phạm vi | Owner | Công cụ khác được phép |
|---|---|---|
| VPC, subnet, security group | Terraform platform state | Đọc ID và tham chiếu |
| VM và cluster infrastructure | Terraform | Ansible cấu hình bên trong VM |
| Package, service và file OS | Ansible | Ứng dụng sử dụng service |
| Deployment manifest | Git repository | GitOps controller áp dụng |
| Replica count runtime | HPA | GitOps không ép giá trị tĩnh xung đột |
| Pod status và ReplicaSet | Kubernetes controllers | Người vận hành quan sát và điều tra |
| Database schema | Migration repository/job | Ứng dụng dùng schema đã phát hành |

Nếu Terraform và Ansible cùng sửa file Nginx, hoặc Terraform và GitOps cùng áp dụng Deployment, ranh giới này đã bị phá vỡ. Cần điều chỉnh ownership map và pipeline để mỗi phạm vi có một nguồn quyết định.

## 17. Những lỗi thường gặp

**Cho rằng chỉ cần một công cụ cho toàn bộ hạ tầng.** Nhiều công cụ có thể cùng tồn tại nếu mỗi công cụ quản lý một phạm vi rõ ràng. Vấn đề là chồng lấn quyền ghi không được kiểm soát.

**Để hai state cùng quản lý một tài nguyên.** Mỗi state có thể nghĩ mình sở hữu đối tượng đó và tạo hành động trái ngược. Xác định một state có thẩm quyền và chuyển giao có kiểm soát.

**Để Terraform và Ansible cùng sửa một cấu hình trên máy.** Một lần chạy có thể hoàn nguyên thay đổi của lần chạy kia. Chọn một owner cho file hoặc chia rõ bootstrap với cấu hình runtime.

**Để Terraform và GitOps cùng quản lý một Deployment.** Hai controller có thể liên tục ghi đè spec. Chọn một bên quản lý manifest và xác định rõ trường runtime do controller khác sở hữu.

**Dùng ignore_changes để che mọi drift.** Thuộc tính bị bỏ qua không còn được kiểm tra theo cách thông thường của Terraform. Chỉ ignore trường có owner khác và có cơ chế giám sát riêng.

**Cho rằng tag ManagedBy đủ để ngăn xung đột.** Tag hỗ trợ nhận diện nhưng không khóa quyền ghi. Cần state ownership, IAM và pipeline control.

**Import tài nguyên nhưng không dừng công cụ cũ.** Công cụ cũ có thể tiếp tục reconcile và ghi đè tài nguyên sau khi công cụ mới tiếp quản. Phải có bước freeze và xác minh bàn giao.

**Xóa state cũ quá sớm.** Điều đó có thể làm mất liên kết quản lý và gây khó khăn cho rollback. Giữ backup và hoàn tất chuyển giao trước khi dọn state.

**Dùng force apply hoặc force conflict theo thói quen.** Ép ghi có thể chiếm quyền sở hữu trường hoặc ghi đè thay đổi hợp lệ. Chỉ dùng khi hiểu rõ owner hiện tại và có phê duyệt.

**Không đưa thay đổi khẩn cấp trở lại source of truth.** Lần reconcile sau có thể hoàn nguyên sửa chữa. Cập nhật mã hoặc ghi nhận ngoại lệ có thời hạn.

## 18. Ghi nhớ

Nhiều công cụ IaC và automation có thể phối hợp trong cùng một hệ thống, nhưng mỗi tài nguyên hoặc phạm vi thuộc tính cần có một nguồn quản lý có thẩm quyền. Terraform có thể sở hữu cloud infrastructure, Ansible sở hữu cấu hình hệ điều hành, GitOps sở hữu manifest ứng dụng, còn Kubernetes controller và HPA duy trì trạng thái runtime được giao cho chúng.

Hãy lập ownership map, chia ranh giới resource và field, dùng output hoặc API để tiêu thụ tài nguyên dùng chung, giới hạn quyền ghi của pipeline và có quy trình import/adoption khi chuyển giao. Với thay đổi khẩn cấp, ghi nhận nguyên nhân rồi đưa trạng thái mong muốn trở lại nguồn có thẩm quyền. Các biện pháp này giảm ghi đè qua lại, làm drift dễ truy nguyên và giúp mỗi lần triển khai có kết quả dự đoán được hơn.
