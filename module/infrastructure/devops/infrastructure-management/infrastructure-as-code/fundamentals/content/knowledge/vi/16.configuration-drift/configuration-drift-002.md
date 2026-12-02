# Nguồn sai lệch từ thao tác thủ công, dịch vụ tự quản lý và công cụ khác

Infrastructure as Code (IaC) mô tả trạng thái hạ tầng mong muốn và giúp đưa tài nguyên thực tế về trạng thái đó. Trong môi trường vận hành, trạng thái thực tế có thể thay đổi từ nhiều nguồn: người quản trị sửa trực tiếp trên cloud console, dịch vụ tự điều chỉnh tài nguyên theo tải, hoặc một công cụ khác như Ansible, Kubernetes controller hay pipeline triển khai thực hiện cập nhật.

Những thay đổi này có thể tạo ra *configuration drift* (sai lệch cấu hình): trạng thái thực tế khác với trạng thái mà mã IaC mô tả hoặc công cụ IaC đang theo dõi. Tuy nhiên, không phải mọi thay đổi runtime đều là drift cần sửa. Autoscaler tăng số replica theo thiết kế, dịch vụ managed tự thay thế node lỗi hoặc controller điều chỉnh trạng thái workload có thể là hành vi mong muốn. Điều quan trọng là xác định nguồn nào có quyền sở hữu từng thuộc tính, thay đổi nào được phép và cách đồng bộ quyết định đó vào mô hình quản lý.

## 1. Phân biệt cấu hình mong muốn, state và trạng thái thực tế

Để điều tra drift, trước hết cần phân biệt ba lớp:

- **Cấu hình khai báo:** mã IaC thể hiện trạng thái nhóm muốn duy trì, ví dụ CIDR, quy tắc firewall, loại máy, số lượng tối thiểu và quyền IAM.
- **State:** dữ liệu công cụ IaC dùng để ánh xạ địa chỉ tài nguyên trong mã với tài nguyên đã quản lý và lưu các thuộc tính cần cho những lần chạy sau.
- **Trạng thái thực tế:** thuộc tính tài nguyên đang tồn tại trên nền tảng cloud hoặc hệ thống đích tại thời điểm quan sát.

Drift có thể xuất hiện khi trạng thái thực tế thay đổi mà mã khai báo không được cập nhật. State có thể chưa phản ánh thay đổi đó cho đến khi công cụ refresh hoặc truy vấn provider. Vì vậy, so sánh file state cũ với mã nguồn chưa chắc phát hiện được mọi thay đổi mới xảy ra.

Ví dụ, mã khai báo security group chỉ cho phép HTTPS từ load balancer. Một người vận hành mở thêm cổng SSH từ mạng công cộng để xử lý sự cố. Trạng thái thực tế đã khác với mã; lần plan tiếp theo có thể đề xuất xóa rule được thêm thủ công. Nếu không hiểu lý do thay đổi, apply có thể làm mất đường truy cập đang được dùng hoặc bỏ qua một lỗ hổng cần xử lý.

## 2. Nguồn drift từ thao tác thủ công

Thao tác thủ công thường xuất hiện khi người vận hành cần xử lý nhanh, kiểm tra sự cố hoặc thay đổi một thuộc tính qua giao diện quản trị. Những thay đổi này không nhất thiết đi qua repository, pull request, plan và quy trình phê duyệt của IaC.

Các ví dụ thường gặp:

- Sửa security group, firewall rule, route table hoặc network ACL trực tiếp trên cloud console.
- Thay đổi instance type, số lượng máy, disk size hoặc metadata của máy chủ.
- Sửa IAM policy, role trust relationship hoặc quyền truy cập bucket để khắc phục lỗi.
- Thay đổi database parameter, backup retention, maintenance window hoặc deletion protection.
- Thêm DNS record, đổi target của load balancer hoặc thay chứng chỉ TLS.
- Sửa file cấu hình, cài package hoặc khởi động lại dịch vụ trực tiếp trên máy chủ.
- Xóa hoặc đổi tag tài nguyên khiến automation, billing hoặc policy không còn nhận diện đúng.

### Vì sao thao tác thủ công tạo ra drift?

Thay đổi thủ công thường chỉ tác động đến trạng thái hiện tại. Nếu mã IaC không được cập nhật, lần plan/apply sau vẫn dựa trên cấu hình cũ. Một thay đổi khẩn cấp có thể cần thiết trong vài phút nhưng tồn tại nhiều tuần vì không có bước ghi nhận và đồng bộ.

| Tình huống | Thay đổi ngoài IaC | Rủi ro về sau |
|---|---|---|
| Khắc phục truy cập | Mở cổng hoặc thêm CIDR nguồn | Rule tạm thời trở thành đường truy cập thường trực |
| Tăng năng lực | Đổi loại máy hoặc tăng số lượng instance | Chi phí tăng; IaC có thể đưa về cấu hình cũ |
| Sửa IAM | Thêm quyền rộng để ứng dụng chạy | Quyền vượt quá nguyên tắc least privilege |
| Xử lý database | Tắt deletion protection hoặc đổi retention | Dữ liệu khó phục hồi nếu có sự cố |
| Hotfix hệ điều hành | Sửa package hoặc file cấu hình trực tiếp | Máy chủ khác không có thay đổi tương tự; lần thay thế máy làm mất hotfix |

Thay đổi thủ công khẩn cấp nên được xem là ngoại lệ có thời hạn. Người thực hiện cần ghi lại lý do, phạm vi, thời điểm hết hiệu lực và người chịu trách nhiệm chuyển thay đổi vào mã hoặc hoàn nguyên.

## 3. Nguồn drift từ dịch vụ tự quản lý

Nhiều dịch vụ cloud và nền tảng runtime tự điều chỉnh một phần trạng thái để duy trì tính sẵn sàng, hiệu năng hoặc khả năng mở rộng. Các controller này có thể thay đổi thuộc tính tài nguyên mà IaC đã tạo.

Ví dụ:

- **Autoscaling:** tăng hoặc giảm số instance/replica theo tải, lịch hoặc metric.
- **Managed database:** chuyển primary, thay node lỗi, cập nhật bản vá theo maintenance policy hoặc điều chỉnh endpoint sau failover.
- **Kubernetes controllers:** Deployment controller tạo replica, HPA điều chỉnh số pod, operator cập nhật các đối tượng phụ thuộc.
- **Load balancer:** cập nhật trạng thái target, địa chỉ node hoặc thành viên backend theo autoscaling.
- **Dịch vụ lưu trữ:** tự nhân bản dữ liệu, thay node vật lý hoặc điều chỉnh phân vùng bên dưới.
- **Certificate manager:** gia hạn chứng chỉ và cập nhật phiên bản chứng chỉ được gắn vào listener.
- **Cloud policy/remediation service:** tự gắn tag, bật encryption, chặn public access hoặc sửa cấu hình vi phạm chính sách.

Những thay đổi này có thể là hành vi được thiết kế. Nếu IaC cố định một thuộc tính mà controller cần tự điều chỉnh, hai bên sẽ liên tục ghi đè nhau.

### Ví dụ: autoscaling và desired capacity

Giả sử Terraform tạo một Auto Scaling Group với `desired_capacity = 2`. Khi tải tăng, autoscaler mở rộng lên 5 instance. Nếu Terraform tiếp tục coi giá trị 2 là trạng thái mong muốn, lần plan sau có thể đề xuất giảm số instance về 2. Nếu apply được thực hiện trong lúc tải còn cao, thay đổi có thể làm giảm năng lực phục vụ.

Trong thiết kế này, cần quyết định công cụ nào sở hữu từng thuộc tính:

- IaC quản lý giới hạn `min_size`, `max_size`, launch template và policy autoscaling.
- Autoscaler quản lý `desired_capacity` hoặc số replica runtime.
- Quy trình giám sát kiểm tra số lượng thực tế có nằm trong giới hạn và policy hay không.

Terraform có thể bỏ qua thay đổi của một thuộc tính cụ thể bằng `lifecycle.ignore_changes` khi thuộc tính đó được một hệ thống khác chủ động quản lý. Cần dùng rất chọn lọc; bỏ qua quá rộng có thể che giấu thay đổi trái phép hoặc khiến cấu hình khai báo không còn phản ánh đúng ý định vận hành.

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "orders-app"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    # Autoscaler bên ngoài chịu trách nhiệm thay đổi desired_capacity.
    ignore_changes = [desired_capacity]
  }
}
```

Đây là ví dụ minh họa. Khi dùng `ignore_changes`, cần bảo đảm autoscaler thực sự sở hữu thuộc tính đó và có giới hạn phù hợp. IaC vẫn nên quản lý các giới hạn, policy và cấu hình nền tảng cần thiết.

## 4. Nguồn drift từ công cụ và pipeline khác

Một hệ thống có thể sử dụng nhiều công cụ cùng lúc. Nếu ranh giới sở hữu không rõ, công cụ này có thể thay đổi tài nguyên mà công cụ khác đang quản lý.

Các trường hợp phổ biến:

- Terraform tạo máy ảo, Ansible sửa cấu hình hệ điều hành; nhưng cloud-init hoặc script khởi động cũng ghi lại cùng file cấu hình.
- Terraform quản lý Kubernetes Deployment, trong khi Argo CD hoặc Flux cũng đồng bộ manifest cho chính Deployment đó.
- Một pipeline cloud CLI cập nhật security group ngoài Terraform.
- Một script gọi API tạo DNS record trong khi Terraform cũng khai báo record đó.
- Configuration management sửa package version, nhưng image pipeline tạo image mới với phiên bản khác.
- Một công cụ policy remediation sửa resource để đáp ứng quy định, còn IaC tiếp tục khai báo cấu hình cũ.
- Một nhóm dùng console hoặc tool riêng để thay đổi resource trong khi nhóm nền tảng đang chuẩn bị apply.

| Công cụ/nguồn | Phạm vi thay đổi có thể gặp | Cách phân định trách nhiệm |
|---|---|---|
| Terraform/OpenTofu | Cloud resources và thuộc tính provider hỗ trợ | Một state/root module làm chủ mỗi nhóm tài nguyên |
| Ansible/Chef/Puppet | Package, user, file, service trên máy | Chỉ quản lý cấu hình bên trong máy đã được bàn giao |
| Packer/image pipeline | Image hệ điều hành và phần mềm nền | Phát hành image bất biến; IaC tham chiếu image ID/version |
| Kubernetes/GitOps | Deployment, Service, ConfigMap và workload | GitOps quản lý workload; IaC quản lý cluster và nền tảng được phân công |
| Cloud CLI/script | Bất kỳ resource nào API cho phép thay đổi | Hạn chế quyền, ghi nhận audit và không dùng song song với owner chính |
| Policy remediation | Thuộc tính được tự động sửa để tuân thủ | Xác định policy là owner hay chỉ cảnh báo; đồng bộ thay đổi vào mã |

Mỗi tài nguyên hoặc thuộc tính nên có một chủ sở hữu ghi chính. Công cụ khác có thể đọc, kiểm tra hoặc đề xuất thay đổi. Nếu cần chuyển quyền sở hữu, hãy có quy trình bàn giao state, inventory, quyền và lịch triển khai để tránh hai hệ thống cùng quản lý trong thời gian dài.

## 5. Phân biệt drift thật với thay đổi runtime được phép

Không nên xem mọi khác biệt trong API response là lỗi. Một số thuộc tính thay đổi liên tục hoặc được dịch vụ quản lý thay cho người dùng.

Ví dụ về khác biệt có thể được chấp nhận:

- Số replica thay đổi do HPA trong giới hạn đã khai báo.
- Số instance thay đổi theo autoscaling policy.
- Trạng thái target health thay đổi theo vòng đời máy chủ.
- Managed database failover sang node khác nhưng endpoint dịch vụ vẫn được duy trì.
- Metadata hoặc trường computed được provider trả về sau khi tạo resource.
- Một dịch vụ tự gia hạn chứng chỉ theo quy trình đã cấu hình.

Ví dụ về drift cần điều tra:

- Firewall mở thêm cổng từ Internet mà không có yêu cầu được duyệt.
- IAM role được cấp quyền quản trị rộng hơn chính sách.
- Database bị tắt encryption hoặc giảm backup retention.
- Một resource production bị đổi region, subnet hoặc endpoint ngoài kế hoạch.
- Tệp cấu hình máy chủ bị sửa thủ công khiến các node cùng nhóm không còn nhất quán.
- Công cụ khác thay đổi thuộc tính do IaC sở hữu mà không có thỏa thuận.

Để phân loại, cần hỏi:

1. Thuộc tính nào thay đổi và ai thực hiện thay đổi?
2. Thay đổi có nằm trong hành vi tự động đã thiết kế không?
3. Thuộc tính đó do IaC hay controller khác sở hữu?
4. Giá trị mới có nằm trong giới hạn và policy đã phê duyệt không?
5. Mã nguồn, state, audit log và telemetry có thể chứng minh nguồn gốc không?

Một khác biệt được phép nên được ghi thành hợp đồng rõ ràng, ví dụ “HPA quản lý replicas trong khoảng 3–12; GitOps quản lý min/max và cấu hình metric”. Không nên dựa vào nhận định miệng rằng “dịch vụ tự thay đổi như vậy là bình thường”.

## 6. Phát hiện drift bằng plan và công cụ quan sát

Với Terraform, `terraform plan` thường refresh thông tin tài nguyên từ provider trước khi tính toán kế hoạch, trừ khi hành vi refresh bị tắt hoặc có giới hạn. Nếu phát hiện khác biệt giữa cấu hình, state và trạng thái provider trả về, plan có thể đề xuất cập nhật để đưa tài nguyên về cấu hình hoặc ghi nhận thay đổi hiện tại.

Một số lệnh thường dùng:

```bash
# Tạo plan và quan sát thay đổi phát hiện được
terraform plan

# Chỉ xem các thay đổi cần cập nhật state theo trạng thái thực tế
terraform plan -refresh-only

# Sau khi review, cập nhật state để phản ánh trạng thái thực tế
terraform apply -refresh-only
```

`-refresh-only` cập nhật state và output để phản ánh trạng thái hiện tại mà không yêu cầu Terraform sửa tài nguyên từ cấu hình. Nó không cập nhật mã khai báo. Nếu thay đổi bên ngoài là chủ đích và cần được giữ lại, nhóm vẫn phải sửa mã hoặc điều chỉnh giao diện quản lý tương ứng. Nếu thay đổi không được phép, plan thông thường có thể đề xuất đưa tài nguyên trở lại cấu hình đã khai báo.

Không chạy `apply` hoặc `apply -refresh-only` chỉ để làm mất diff trước khi hiểu nguyên nhân. Trước tiên, hãy đọc plan, xác định resource/attribute bị ảnh hưởng và so sánh với audit log hoặc yêu cầu thay đổi.

### Giới hạn của drift detection

Drift detection phụ thuộc vào những thuộc tính provider có thể đọc, cách provider biểu diễn giá trị và thời điểm truy vấn. Một số trường computed, trường runtime hoặc thay đổi chưa được API phản ánh ngay có thể không xuất hiện như mong đợi. Một plan không có diff không chứng minh toàn bộ hệ thống không có thay đổi ngoài IaC.

Vì vậy, nên kết hợp:

- Terraform plan hoặc drift detection định kỳ.
- Cloud audit log để biết ai gọi API và thời điểm thay đổi.
- Config inventory hoặc asset inventory để so sánh tài nguyên.
- Monitoring và policy scanner để phát hiện cấu hình nguy hiểm.
- Kiểm tra cấu hình bên trong máy chủ bằng công cụ quản lý cấu hình.
- Kubernetes audit log và trạng thái controller cho workload.

## 7. Truy tìm nguồn gốc của một thay đổi

Khi phát hiện drift, mục tiêu đầu tiên là xác định thay đổi đến từ đâu. Không nên vội apply để “sửa cho sạch” vì hành động đó có thể xóa bằng chứng hoặc làm gián đoạn dịch vụ.

Một quy trình điều tra có thể thực hiện:

1. **Xác định tài nguyên và thuộc tính:** ghi lại resource address, ID, môi trường, state và thuộc tính đang khác.
2. **Lấy thời điểm thay đổi:** so sánh thời điểm provider phát hiện khác biệt với thời điểm plan/apply gần nhất.
3. **Đọc audit log:** tìm API call, danh tính, IP nguồn, user agent hoặc pipeline run đã thực hiện thay đổi.
4. **Đối chiếu lịch sử mã:** xem commit, pull request, saved plan và release gần thời điểm đó.
5. **Kiểm tra controller khác:** xem autoscaler, operator, GitOps, Ansible, script hoặc remediation policy có quyền cập nhật thuộc tính không.
6. **Xác định chủ sở hữu:** tìm nhóm chịu trách nhiệm cho resource/attribute và xác nhận thay đổi có được phê duyệt không.
7. **Ghi nhận kết luận:** thay đổi được chấp nhận, cần hoàn nguyên, cần cập nhật mã hay cần sửa ranh giới sở hữu.

Các bằng chứng nên liên kết bằng resource ID, timestamp, principal, commit SHA, pipeline run ID và change ticket. Tránh lưu secret hoặc toàn bộ state trong ticket điều tra; chỉ tham chiếu artifact ở nơi được bảo vệ.

## 8. Xử lý drift theo nguyên nhân

Sau khi hiểu nguồn gốc, chọn cách xử lý phù hợp:

| Nguyên nhân | Quyết định | Hành động |
|---|---|---|
| Thay đổi thủ công hợp lệ và cần giữ | Đồng bộ mã với trạng thái được duyệt | Cập nhật IaC, mở pull request, tạo plan và review |
| Thay đổi thủ công không được phép | Đưa tài nguyên về cấu hình mong muốn | Tạo plan thông thường, đánh giá tác động rồi apply có kiểm soát |
| Thay đổi khẩn cấp tạm thời | Giữ trong thời hạn ngoại lệ | Ghi ticket, người chịu trách nhiệm, hạn hoàn nguyên và kế hoạch cập nhật mã |
| Autoscaler/controller quản lý thuộc tính | Chấp nhận thay đổi trong giới hạn | Chuyển quyền sở hữu thuộc tính cho controller và cấu hình giới hạn trong IaC |
| Hai công cụ cùng ghi một thuộc tính | Sửa ranh giới quản lý | Chọn một owner, chuyển giao và bỏ đường ghi trùng |
| Provider không phản ánh đúng trạng thái | Điều tra giới hạn hoặc lỗi provider | Kiểm tra phiên bản, API, issue và bổ sung xác minh ngoài Terraform |
| Tài nguyên chưa được IaC quản lý | Quyết định import hoặc quản lý ngoài | Import theo quy trình hoặc loại khỏi phạm vi có chủ đích |

### Khi thay đổi ngoài quy trình là hợp lệ

Nếu người vận hành tăng disk size vì sự cố và nhóm quyết định giữ lại, mã IaC cần được cập nhật để mô tả dung lượng mới. Sau đó tạo plan để xác nhận không có hành động thay thế hoặc giảm dung lượng ngoài ý muốn. Một số thay đổi có thể không đảo ngược hoặc không thể giảm kích thước trực tiếp; cần kiểm tra hành vi resource/provider trước khi apply.

### Khi thay đổi không được phép

Nếu một security group bị mở cổng trái phép, cần đánh giá nguồn truy cập và tác động trước khi hoàn nguyên. Plan có thể đề xuất xóa rule; người review phải xác nhận thay đổi đó không làm gián đoạn đường truy cập hợp lệ và không có một controller khác sẽ tạo lại rule.

## 9. Dùng `ignore_changes` có chọn lọc

Terraform `lifecycle.ignore_changes` cho phép bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật. Cơ chế này hữu ích khi một hệ thống khác được giao quản lý thuộc tính đó, nhưng có thể làm drift bị che khuất.

Ví dụ hợp lý: autoscaler điều chỉnh desired capacity, còn Terraform quản lý min/max và cấu hình launch template. Ví dụ không hợp lý: thêm `ignore_changes = all` chỉ vì plan liên tục hiển thị diff do một nhóm sửa tài nguyên thủ công.

Trước khi dùng, cần xác định:

- Thuộc tính cụ thể nào được công cụ khác quản lý?
- Tên công cụ hoặc controller sở hữu thuộc tính đó là gì?
- Giá trị nào là giới hạn an toàn và được IaC tiếp tục quản lý?
- Hệ thống nào sẽ cảnh báo khi giá trị vượt giới hạn?
- Ai chịu trách nhiệm nếu controller thay đổi thuộc tính sai?
- Khi chuyển quyền sở hữu, quy trình bỏ `ignore_changes` và đồng bộ state/mã là gì?

`ignore_changes` không phải cách sửa drift. Nó chỉ thay đổi cách Terraform lập kế hoạch cho những thuộc tính được chỉ định. Các thuộc tính quan trọng khác vẫn cần được theo dõi và bảo vệ bằng policy hoặc công cụ quan sát.

## 10. Ngăn drift lặp lại bằng quy trình và quyền sở hữu

Phát hiện drift chỉ là một phần; cần giảm khả năng drift xuất hiện trở lại.

- **Quy định đường thay đổi chuẩn:** thay đổi thường ngày đi qua Git, pull request, plan, review và apply.
- **Quản lý truy cập thủ công:** giới hạn quyền console/CLI; dùng break-glass access cho tình huống khẩn cấp và ghi audit đầy đủ.
- **Có quy trình ngoại lệ:** mọi thay đổi khẩn cấp có người chịu trách nhiệm, thời hạn và bước đồng bộ hoặc hoàn nguyên.
- **Phân định controller:** ghi rõ IaC, autoscaler, GitOps, configuration management và policy remediation sở hữu resource/attribute nào.
- **Dùng danh tính riêng:** pipeline và workload có quyền tối thiểu; tránh credential dùng chung có thể thay đổi bất kỳ tài nguyên nào.
- **Theo dõi liên tục:** chạy plan/drift detection theo lịch và cảnh báo khi có thay đổi nhạy cảm.
- **Kiểm tra policy:** phát hiện public access, quyền rộng, encryption bị tắt hoặc retention bị giảm.
- **Review thay đổi ranh giới:** khi thêm công cụ mới, cập nhật ma trận ownership và quy trình bàn giao.

Một ma trận ownership đơn giản có thể được lưu cùng tài liệu vận hành:

| Tài nguyên/thuộc tính | Owner ghi chính | Công cụ chỉ đọc/kiểm tra | Quy tắc thay đổi |
|---|---|---|---|
| VPC, subnet, route | Terraform | Policy scanner, monitoring | Qua pull request và plan |
| Security group | Terraform | Cloud audit, security scanner | Ngoại lệ khẩn cấp phải có ticket và hết hạn |
| ASG min/max và launch template | Terraform | Autoscaling metrics | Thay đổi qua IaC |
| ASG desired capacity | Autoscaler | Terraform plan/drift monitor | Controller được thay đổi trong giới hạn |
| OS packages và file cấu hình | Ansible hoặc image pipeline, chọn một owner | Compliance scanner | Qua repository cấu hình hoặc image release |
| Kubernetes replicas | HPA/controller theo thiết kế | GitOps/monitoring | HPA sở hữu số lượng runtime; Git quản lý policy và giới hạn |
| IAM role/policy | Terraform hoặc IAM platform owner | Access analyzer, audit log | Review bảo mật và apply có kiểm soát |

Ma trận phải phản ánh kiến trúc thực tế. Không nên sao chép ví dụ này mà không xác nhận công cụ nào đang thực sự ghi các thuộc tính.

## 11. Ví dụ quy trình xử lý một thay đổi thủ công

Giả sử một người vận hành thêm rule SSH từ một CIDR mới để khắc phục sự cố máy chủ. Ngày hôm sau, Terraform plan báo sẽ xóa rule đó.

Quy trình phù hợp:

1. Xác định rule mới, nguồn CIDR, thời điểm và security group liên quan.
2. Tra audit log để biết ai tạo rule và thông qua console, CLI hay pipeline nào.
3. Kiểm tra change ticket hoặc incident để xác nhận mục đích và thời hạn.
4. Xác định rule có còn cần thiết không; nếu cần, thay bằng đường truy cập được phê duyệt như VPN hoặc bastion với nguồn giới hạn.
5. Nếu giữ thay đổi, cập nhật mã IaC qua pull request; nếu không, để plan xóa rule sau khi xác nhận đường truy cập thay thế.
6. Review plan, đặc biệt các rule khác bị thay đổi cùng security group.
7. Apply sau phê duyệt và kiểm tra kết nối được phép lẫn kết nối bị chặn.
8. Đóng ngoại lệ và lưu bằng chứng, kể cả người phê duyệt và kết quả xác minh.

Không nên thêm `ignore_changes` cho toàn bộ security group chỉ để Terraform ngừng báo diff. Làm vậy có thể che cả những rule nguy hiểm được thêm sau này.

## 12. Danh sách kiểm tra khi phát hiện drift

- [ ] Đã xác định tài nguyên, thuộc tính, môi trường và mức độ ảnh hưởng.
- [ ] Đã phân biệt cấu hình khai báo, state và trạng thái thực tế.
- [ ] Đã kiểm tra plan và provider refresh trước khi quyết định apply.
- [ ] Đã truy tìm nguồn thay đổi qua audit log, pipeline và controller.
- [ ] Đã xác định thay đổi là được phép, ngoại lệ tạm thời hay trái phép.
- [ ] Đã xác nhận owner của tài nguyên và thuộc tính bị thay đổi.
- [ ] Đã quyết định cập nhật mã, hoàn nguyên, import hoặc chuyển quyền sở hữu.
- [ ] Đã đánh giá tác động của replace/delete và ảnh hưởng đến dữ liệu/dịch vụ.
- [ ] `ignore_changes` chỉ áp dụng cho thuộc tính có owner bên ngoài được xác định.
- [ ] Đã kiểm tra controller khác không tiếp tục ghi đè sau khi khắc phục.
- [ ] Đã lưu bằng chứng và biện pháp ngăn drift lặp lại.

Drift có thể đến từ người vận hành, dịch vụ tự quản lý hoặc một công cụ khác. Cách xử lý đúng bắt đầu bằng việc xác định nguồn và quyền sở hữu của thuộc tính thay đổi. Khi mỗi trạng thái có một owner rõ ràng, thay đổi ngoại lệ được ghi nhận và controller runtime được giới hạn trong phạm vi đã thiết kế, IaC có thể duy trì cấu hình nhất quán mà không chống lại các cơ chế tự động cần thiết cho vận hành.
