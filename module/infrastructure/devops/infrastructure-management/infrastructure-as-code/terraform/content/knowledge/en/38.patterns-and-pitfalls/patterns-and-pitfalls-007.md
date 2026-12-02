# Tránh lạm dụng -target, -auto-approve và ignore_changes

## Mục tiêu

Terraform được thiết kế để so sánh cấu hình mong muốn với state và hạ tầng thực tế, sau đó lập một plan thể hiện toàn bộ thay đổi cần thiết trong phạm vi root module. Một số tùy chọn có thể thay đổi cách Terraform lập plan, yêu cầu xác nhận hoặc xử lý khác biệt giữa cấu hình và giá trị runtime. Dùng chúng thiếu kiểm soát dễ che mất thay đổi liên quan, bỏ qua review hoặc để drift kéo dài.

Ba cơ chế cần hiểu rõ:

- **-target:** giới hạn một lần plan/apply vào resource hoặc module được chỉ định cùng các dependency cần thiết. Đây là công cụ ngoại lệ để xử lý tình huống đặc biệt, không phải cách chia nhỏ triển khai thường ngày.
- **-auto-approve:** bỏ bước hỏi xác nhận tương tác trước apply. Nó không kiểm tra plan có an toàn, không thay thế approval của tổ chức và không tự thêm policy gate.
- **lifecycle.ignore_changes:** yêu cầu Terraform bỏ qua khác biệt ở các thuộc tính được chỉ định trong giai đoạn lập kế hoạch cập nhật. Nó chuyển quyền kiểm soát những thuộc tính đó sang một cơ chế khác và có thể che drift.

Bài học thuộc module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương **Mẫu thiết kế và lỗi thường gặp**, bài này tập trung tránh lạm dụng ba cơ chế trên, hiểu hệ quả đối với dependency graph, review, drift và quy trình triển khai.

Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao targeted plan không đại diện cho toàn bộ thay đổi trong root module.
- Nhận biết trường hợp hiếm hoi có thể dùng -target và cách quay lại full plan.
- Phân biệt -auto-approve với approval gate trong CI/CD hoặc HCP Terraform.
- Dùng saved plan để review và apply đúng artifact đã được duyệt.
- Hiểu chính xác thuộc tính nào bị bỏ qua bởi ignore_changes và tác động đến drift.
- Xác định owner của thuộc tính do autoscaler hoặc controller bên ngoài quản lý.
- Chọn biện pháp thay thế như -replace, module/state boundary hoặc điều chỉnh ownership.
- Thiết kế exception có lý do, phạm vi, thời hạn và bằng chứng kiểm chứng.

## Ba cơ chế và rủi ro chính

| Cơ chế | Thay đổi hành vi nào? | Rủi ro khi lạm dụng |
|---|---|---|
| -target | Giới hạn resource/module được xét cùng dependency cần thiết | Plan không đầy đủ; thay đổi liên quan bị hoãn; state và output có thể chưa phản ánh toàn bộ cấu hình |
| -auto-approve | Bỏ prompt xác nhận tương tác của Terraform CLI | Apply có thể chạy mà không có người review plan; lỗi trigger/credential có thể dẫn tới thay đổi ngoài ý muốn |
| ignore_changes | Bỏ qua diff update ở thuộc tính đã chỉ định | Drift hoặc thay đổi bảo mật ở thuộc tính đó không còn được Terraform đề xuất sửa |

Ba cơ chế giải quyết ba vấn đề khác nhau. Không dùng một cơ chế để bù cho thiếu sót của cơ chế khác. Ví dụ, -target không thay thế module boundary; -auto-approve không thay thế approval; ignore_changes không thay thế một thiết kế ownership rõ ràng.

## Vì sao không nên dùng -target như quy trình triển khai thường ngày?

Tùy chọn -target yêu cầu Terraform tập trung vào một địa chỉ resource hoặc module và những dependency cần thiết để xử lý mục tiêu đó. Nó hữu ích trong một số tình huống phục hồi hoặc khi Terraform hướng dẫn xử lý một dependency graph đặc biệt. Tuy nhiên, nó không phải cơ chế tổng quát để chọn một phần thay đổi tùy ý rồi coi kết quả là trạng thái hoàn chỉnh.

Ví dụ:

~~~bash
terraform plan -target=aws_instance.api
~~~

Terraform có thể đưa vào plan instance và các dependency cần thiết, chẳng hạn subnet hoặc security group mà instance tham chiếu. Những resource khác trong cùng cấu hình có thể không được xét trong lần plan đó, kể cả khi chúng cần thay đổi để đạt trạng thái mong muốn.

### Những gì targeted plan có thể bỏ sót

- Thay đổi ở resource khác không nằm trên dependency path của target.
- Thay đổi cấu hình có liên quan về mặt nghiệp vụ nhưng không được biểu diễn bằng reference trong graph.
- Drift ở resource không được target.
- Output hoặc giá trị downstream chưa được cập nhật theo toàn bộ cấu hình.
- Thay đổi cần thiết ở module khác nhưng không phải dependency của target.
- Một số vấn đề chỉ xuất hiện khi xét toàn bộ graph và toàn bộ tập resource.

Terraform thường cảnh báo khi dùng targeting vì plan kết quả có thể không đại diện đầy đủ cho cấu hình. Sau một lần targeted apply, trạng thái tổng thể có thể vẫn chưa hội tụ.

### Dependency được bao gồm không có nghĩa toàn bộ consumer được bao gồm

Nếu resource A tham chiếu resource B, targeting A thường cần B để A có thể được tạo hoặc cập nhật. Nhưng targeting B không đồng nghĩa mọi resource tiêu thụ B sẽ được đưa vào plan. Đây là lý do targeted plan có thể tạo ra kết quả một phần.

~~~mermaid
flowchart TD
    B[Network resource B] --> A[Application resource A]
    B --> C[Monitoring resource C]
    B --> D[DNS resource D]
    E[Target A] --> F[Terraform xét A và dependency cần thiết]
    F -. không tự động bao gồm .-> C
    F -. không tự động bao gồm .-> D
~~~

Nếu B thay đổi, A, C và D có thể đều cần điều chỉnh. Chỉ target A có thể để C và D chưa được cập nhật.

## Khi nào -target có thể hợp lý?

Chỉ xem xét targeting khi có lý do cụ thể và đã hiểu phạm vi tác động. Một số trường hợp:

1. **Phục hồi sau apply thất bại một phần:** một resource đã tạo thành công nhưng phần còn lại thất bại; cần xử lý một dependency cụ thể sau khi đã đối chiếu remote object với state.
2. **Khắc phục dependency graph trong tình huống đặc biệt:** Terraform hoặc tài liệu provider yêu cầu một thao tác có phạm vi hẹp để đưa hệ thống về trạng thái có thể lập plan đầy đủ.
3. **Thay đổi khẩn cấp có phạm vi hẹp:** quy trình incident đã xác định rõ resource cần xử lý, owner chấp thuận và có kế hoạch chạy full plan ngay sau đó.

Ngay cả trong các trường hợp này, target không được xem là hoàn tất toàn bộ lần triển khai. Hãy ghi lý do, resource address, người phê duyệt, plan artifact và bước xác minh tiếp theo.

### Quy trình targeted operation có kiểm soát

1. Xác định nguyên nhân khiến full plan/apply không thể tiến hành.
2. Đối chiếu resource từ xa với Terraform state; xác định resource đã tồn tại hay chưa.
3. Xác định địa chỉ resource chính xác và dependency liên quan.
4. Tạo targeted plan thành file để review.
5. Kiểm tra action create/update/delete/replace, input và output.
6. Xin approval theo quy trình incident/change management.
7. Apply đúng saved plan đã được review.
8. Chạy full plan không có -target để phát hiện phần thay đổi còn lại.
9. Review và xử lý phần chênh lệch cho đến khi full plan phản ánh trạng thái mong muốn.
10. Ghi lại lý do dùng target và kết quả xác minh.

Ví dụ tạo plan giới hạn:

~~~bash
terraform plan -target=aws_instance.api -out=targeted.tfplan
terraform show targeted.tfplan
~~~

Sau khi review và được duyệt:

~~~bash
terraform apply targeted.tfplan
~~~

Tiếp theo phải tạo full plan:

~~~bash
terraform plan -out=full-after-target.tfplan
terraform show full-after-target.tfplan
~~~

Full plan là bước kiểm tra bắt buộc để biết còn thay đổi nào chưa được thực hiện. Không mặc định rằng targeted apply thành công có nghĩa toàn bộ cấu hình đã đồng bộ.

### Tránh dùng -target để chia module thành nhiều đợt

Nếu nhóm thường xuyên target từng resource để triển khai một hệ thống lớn, hãy xem lại cấu trúc module và state:

- Nhóm resource có lifecycle và owner độc lập nên có module hoặc state boundary phù hợp.
- Resource có dependency rõ nên tham chiếu output/input để Terraform xây dựng graph.
- Nếu cần orchestration theo giai đoạn, dùng pipeline stage có điều kiện và contract rõ ràng.
- Nếu nhiều nhóm thay đổi cùng một vùng, xác định ownership và concurrency.

Không nên dùng target như một bộ điều phối thủ công thay cho dependency graph. Cách đó khiến người vận hành phải nhớ thứ tự, dễ bỏ sót resource và làm plan khó review.

## Phân biệt -target với -replace

Hai tùy chọn phục vụ mục đích khác nhau:

| Tùy chọn | Ý nghĩa |
|---|---|
| -target=ADDRESS | Giới hạn tập resource/module được xét cùng dependency cần thiết |
| -replace=ADDRESS | Yêu cầu Terraform thay thế một resource cụ thể trong plan |

Nếu mục tiêu là tạo lại một instance bị lỗi hoặc cần thay thế có chủ đích, -replace thường diễn đạt đúng ý định hơn là target resource đó. Ví dụ:

~~~bash
terraform plan -replace=aws_instance.api -out=replace.tfplan
terraform show replace.tfplan
~~~

Review kỹ việc replacement có gây downtime, đổi IP, mất dữ liệu hoặc làm thay đổi dependency hay không. -replace không phải lệnh “chỉ chạy resource đó”; Terraform vẫn lập plan cho cấu hình đầy đủ và bao gồm các thay đổi liên quan.

## Vì sao -auto-approve cần được kiểm soát?

Trong chế độ tương tác, Terraform hiển thị plan rồi yêu cầu người dùng xác nhận trước khi apply. Tùy chọn -auto-approve bỏ prompt đó:

~~~bash
terraform apply -auto-approve
~~~

Điều này hữu ích trong automation đã có các lớp review/approval khác. Nhưng nếu pipeline gọi lệnh này trực tiếp sau một trigger không được bảo vệ, Terraform có thể thực hiện thay đổi phá hủy mà không có người xem plan.

-auto-approve chỉ bỏ prompt xác nhận của Terraform CLI. Nó không:

- Xác minh plan có đúng mục tiêu nghiệp vụ.
- Phân biệt resource an toàn với resource production quan trọng.
- Thay thế code review, change approval hoặc policy-as-code.
- Bảo đảm credential của pipeline có phạm vi tối thiểu.
- Bảo đảm plan được tạo từ commit đã được review.
- Tự kiểm tra quota, chi phí, downtime hoặc data loss.
- Bảo vệ khỏi một pipeline trigger nhầm branch hoặc artifact cũ.

### Prompt của Terraform khác approval của tổ chức

Prompt CLI là một tương tác tại terminal. Approval của tổ chức là một quyết định có danh tính, quyền hạn, bằng chứng và audit trail. Hai thứ không tương đương.

Một pipeline có thể bỏ prompt CLI nhưng vẫn có manual approval stage, protected environment, policy check và quyền apply riêng. Ngược lại, bỏ prompt mà không có approval gate sẽ loại bỏ một lớp kiểm soát quan trọng.

### Không dùng auto-approve trên mọi branch

Một thiết kế thường gặp:

| Sự kiện | Hành vi phù hợp |
|---|---|
| Pull request từ branch không tin cậy | Format, validate, test; plan trong context an toàn; không có quyền apply production |
| Pull request đã mở review | Tạo plan artifact để reviewer xem |
| Merge vào branch được bảo vệ | Tạo lại plan từ commit đã merge và state hiện tại |
| Deploy staging | Apply theo policy của môi trường; có thể tự động nếu approval đã được thiết kế trước |
| Deploy production | Approval độc lập, protected environment và apply identity giới hạn |
| Incident khẩn cấp | Quy trình break-glass có người chịu trách nhiệm, audit và review sau sự cố |

Không cấp production credential cho code hoặc pipeline có thể bị sửa bởi contributor không đáng tin cậy.

## Saved plan và approval trong CI/CD

Một cách phổ biến để review trước khi apply là tạo saved plan:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
~~~

Sau khi reviewer hoặc approval gate chấp thuận đúng plan artifact:

~~~bash
terraform apply tfplan
~~~

Khi truyền saved plan cho apply, Terraform thực hiện plan đã lưu và không hỏi lại prompt tương tác. Vì vậy, không cần dựa vào -auto-approve để apply một saved plan. Approval phải được thực hiện trước bước apply trong pipeline hoặc hệ thống quản lý thay đổi.

### Saved plan phải được bảo vệ

Plan file có thể chứa thông tin nhạy cảm và dữ liệu hạ tầng. Xử lý nó như artifact bảo mật:

- Chỉ người và job cần thiết được đọc.
- Gắn artifact với commit SHA, workspace, environment và run ID.
- Không upload vào nơi công khai hoặc log.
- Dùng retention ngắn và xóa theo policy.
- Không để job PR không tin cậy thay thế plan artifact của job đặc quyền.
- Apply đúng artifact đã được review; nếu plan stale hoặc state đã đổi, tạo plan mới và review lại.

Saved plan có thể không còn áp dụng được nếu state thay đổi sau khi plan được tạo. Khi Terraform từ chối apply do plan stale, không tìm cách ép dùng artifact cũ; hãy lập plan mới.

### Ví dụ pipeline hai bước

~~~text
Pull request
    |
    v
Format / validate / tests
    |
    v
Plan với identity chỉ đọc cần thiết
    |
    v
Review plan artifact
    |
    v
Merge vào protected branch
    |
    v
Tạo hoặc xác nhận plan gắn với commit đã merge
    |
    v
Policy checks + cost checks
    |
    v
Manual approval / protected environment
    |
    v
Apply đúng saved plan
    |
    v
Post-apply verification
~~~

Nếu pipeline tạo plan từ pull request rồi áp dụng plan đó sau khi merge, cần bảo đảm commit và trạng thái state vẫn tương ứng. Một thiết kế an toàn thường tạo lại plan từ commit đã merge, sau đó review/approve đúng artifact cuối cùng.

## Thiết kế auto-apply có kiểm soát

Không phải môi trường nào cũng cần manual approval. Một nhóm có thể tự động apply staging hoặc môi trường ephemeral nếu đã giới hạn phạm vi và chấp nhận rủi ro. Điều quan trọng là điều kiện tự động phải được định nghĩa trước.

Các điều kiện nên có:

- Branch được bảo vệ và review bắt buộc.
- CI workflow được kiểm soát, không nhận credential production từ fork/PR không tin cậy.
- Plan được lưu và gắn với commit/environment.
- Policy kiểm tra region, encryption, tags, resource allowlist và cost threshold.
- Apply role giới hạn theo workspace/account/project.
- State backend có locking và quyền truy cập thích hợp.
- Pipeline concurrency ngăn nhiều apply xung đột.
- Có kiểm tra health và thông báo kết quả sau apply.
- Có quy trình dừng/rollback hoặc phục hồi khi apply thất bại.

### Phân tách plan và apply identity

Plan job thường cần quyền đọc state và đọc các resource cần refresh. Apply job cần quyền thay đổi tài nguyên. Nếu nền tảng cho phép, dùng identity khác nhau để giảm rủi ro khi job plan xử lý mã chưa tin cậy.

Không chia sẻ một credential quản trị lâu dài giữa mọi pipeline. Ưu tiên OIDC/federation hoặc credential ngắn hạn, giới hạn theo repository, branch, environment và audience.

## Hiểu đúng lifecycle.ignore_changes

ignore_changes là lifecycle meta-argument trong resource block. Nó yêu cầu Terraform bỏ qua các khác biệt ở thuộc tính đã chỉ định khi lập kế hoạch cập nhật resource. Cơ chế này hữu ích khi một hệ thống khác là owner có chủ đích của một thuộc tính runtime.

Ví dụ, Terraform tạo Auto Scaling Group với desired capacity ban đầu, sau đó autoscaler điều chỉnh số instance theo tải:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = var.asg_name
  min_size            = 2
  max_size            = 8
  desired_capacity    = var.initial_capacity
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = var.launch_template_id
    version = "$Latest"
  }

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Ở đây Terraform vẫn tạo ASG với giá trị desired_capacity ban đầu. Trong các lần plan cập nhật tiếp theo, Terraform bỏ qua khác biệt của thuộc tính đó để autoscaler có thể điều chỉnh capacity mà không bị Terraform kéo ngược về giá trị cấu hình.

### ignore_changes không bỏ qua mọi thứ

Điều cần nhớ:

- Nó áp dụng cho các thuộc tính được chỉ định, không tự động bỏ qua mọi thay đổi của resource.
- Nó tác động tới diff trong giai đoạn update; giá trị cấu hình vẫn được dùng khi tạo resource ban đầu.
- Các thuộc tính không nằm trong danh sách vẫn được Terraform quản lý bình thường.
- Nó không bỏ qua lỗi API, lỗi provider hoặc lỗi xác thực cấu hình.
- Nó không ngăn Terraform destroy resource khi cấu hình loại bỏ resource hoặc lifecycle cho phép xóa.
- Nó không tự tạo cơ chế quan sát, audit hay bảo mật thay cho owner bên ngoài.

### ignore_changes = all

Terraform hỗ trợ ignore_changes = all để bỏ qua mọi khác biệt thuộc tính trong các lần cập nhật. Resource vẫn được tạo ban đầu theo cấu hình và vẫn có thể bị destroy khi bị loại khỏi cấu hình. Dùng all làm Terraform gần như không còn reconcile các thuộc tính của resource sau khi tạo.

Đây là lựa chọn rất rộng. Chỉ xem xét khi resource được quản lý hoàn toàn bởi hệ thống khác sau bootstrap và lifecycle/ownership đã được thiết kế rõ. Trong phần lớn trường hợp, chỉ nên ignore một thuộc tính cụ thể.

## Khi nào ignore_changes hợp lý?

Một số trường hợp:

1. **Autoscaler quản lý capacity:** Terraform tạo cấu trúc Auto Scaling Group, autoscaler điều chỉnh desired capacity theo metric.
2. **Controller quản lý một annotation/label:** Kubernetes controller thêm hoặc cập nhật field được xác định rõ, còn Terraform quản lý phần cấu hình khác.
3. **Dịch vụ quản lý một giá trị runtime:** một dịch vụ khác cập nhật thuộc tính được xác định là external-owned và không nên bị Terraform ghi đè.

Mỗi trường hợp phải có owner cụ thể, nguồn dữ liệu chuẩn, cách kiểm tra và quy trình thay đổi. Nếu không có các yếu tố này, ignore_changes dễ trở thành cách che drift.

### Không dùng ignore_changes để che lỗi cấu hình

Ví dụ không tốt:

~~~hcl
resource "aws_security_group" "application" {
  name   = var.security_group_name
  vpc_id = var.vpc_id

  lifecycle {
    ignore_changes = all
  }
}
~~~

Nếu một nhóm khác vô tình mở ingress ra Internet, Terraform có thể không đề xuất sửa lại các thuộc tính bị ignore. Điều đó có thể che drift bảo mật nghiêm trọng.

Hãy sửa nguồn gây khác biệt nếu:

- Một người sửa resource ngoài Terraform mà không có ownership contract.
- Provider trả giá trị khác với cấu hình do bug hoặc normalization.
- Module đặt default sai hoặc cấu hình không ổn định.
- Nhiều state cùng quản lý một resource.
- Một controller thay đổi field mà Terraform vẫn phải kiểm soát.

Không dùng ignore_changes như cách làm cho plan “xanh” khi chưa hiểu nguyên nhân diff.

## Xác định ownership của thuộc tính

Trước khi bỏ qua một thuộc tính, ghi rõ ai là owner của nó:

| Thuộc tính | Owner | Nguồn chuẩn | Kiểm soát |
|---|---|---|---|
| VPC CIDR | Network Terraform state | HCL và review change | Full plan, policy |
| ASG desired capacity | Autoscaler | Scaling policy/metrics | Monitoring và autoscaler event |
| ASG min/max capacity | Platform Terraform state | HCL | Plan và approval |
| Kubernetes replica count | HPA hoặc GitOps, tùy thiết kế | HPA spec hoặc GitOps repo | Metrics, rollout, audit |
| Security group ingress | Security/network team | Policy và Terraform code | Security scan, drift detection |

Không để hai hệ thống cùng là owner của một thuộc tính. Nếu Terraform và autoscaler cùng ghi desired capacity, một hệ thống có thể liên tục đảo ngược thay đổi của hệ thống kia.

### Ownership contract cần ghi gì?

- Tên thuộc tính chính xác và resource address.
- Hệ thống chịu trách nhiệm thay đổi thuộc tính.
- Lý do thuộc tính cần được quản lý ngoài Terraform.
- Phạm vi và thời hạn áp dụng.
- Cách theo dõi giá trị runtime và phát hiện thay đổi bất thường.
- Ai được thay đổi ownership hoặc gỡ ignore_changes.
- Kế hoạch xử lý khi controller bên ngoài ngừng hoạt động.

Nếu owner bên ngoài không còn hoạt động, cần quyết định chuyển quyền kiểm soát về Terraform và xóa ignore_changes theo một change có review.

## ignore_changes và drift detection

Drift là khác biệt giữa cấu hình/state mong muốn và hạ tầng thực tế. Khi một thuộc tính nằm trong ignore_changes, Terraform chủ động không đề xuất điều chỉnh thuộc tính đó trong plan update. Vì vậy, plan bình thường không còn là bằng chứng đầy đủ rằng thuộc tính runtime đang đúng theo policy.

Muốn kiểm soát thuộc tính external-owned:

- Dùng monitoring/API inventory để quan sát giá trị thực tế.
- Đặt threshold và alert cho giá trị vượt giới hạn.
- Kiểm tra controller có đang hoạt động và ghi audit event.
- Có policy độc lập kiểm tra các invariant bảo mật.
- Review định kỳ danh sách ignore_changes và owner.

Ví dụ: autoscaler có thể điều chỉnh desired capacity, nhưng min_size và max_size vẫn phải được Terraform quản lý. Policy hoặc monitoring cần cảnh báo nếu capacity vượt giới hạn kinh doanh hoặc nếu autoscaler không hoạt động.

### Bỏ ignore_changes có kiểm soát

Khi chuyển ownership về Terraform:

1. Xác nhận controller bên ngoài đã dừng ghi thuộc tính.
2. Đọc giá trị runtime hiện tại.
3. Quyết định giá trị mong muốn và cập nhật HCL.
4. Xóa đúng thuộc tính khỏi ignore_changes.
5. Chạy plan và xác minh Terraform chỉ đề xuất thay đổi dự kiến.
6. Apply theo approval.
7. Theo dõi controller và resource sau thay đổi để bảo đảm không có hai writer.

Không xóa ignore_changes trước khi dừng controller nếu controller vẫn tiếp tục ghi giá trị. Hai hệ thống có thể tạo vòng lặp cập nhật.

## Anti-pattern thường gặp

| Anti-pattern | Hệ quả | Hướng thiết kế tốt hơn |
|---|---|---|
| Target từng resource cho mọi lần deploy | Plan thiếu thay đổi liên quan, phải nhớ thứ tự thủ công | Dependency graph, module boundary và pipeline stage |
| Target để tránh nhìn thấy destroy action | Che thay đổi phá hủy cần review | Hiểu nguyên nhân destroy, sửa cấu hình/lifecycle và review full plan |
| Auto-approve ngay sau PR từ fork | Code không tin cậy có thể kích hoạt apply | Tách PR validation khỏi privileged apply |
| Auto-approve trên production mà không có gate | Không có approval độc lập cho thay đổi rủi ro | Saved plan, policy, protected environment và approval |
| Apply plan cũ sau khi state đã đổi | Plan stale hoặc không còn phản ánh trạng thái mới | Tạo plan mới và review lại |
| ignore_changes = all để dập diff | Terraform ngừng reconcile gần như toàn bộ resource | Xác định field external-owned và ignore hẹp |
| Ignore security group rule để tránh conflict | Drift mở quyền có thể không được phát hiện | Phân chia resource ownership và policy security |
| Ignore field vì provider có bug mà không theo dõi | Bug/behavior bất thường bị che lâu dài | Pin version/workaround có thời hạn, issue và test |
| Dùng target để xử lý resource bị timeout mà không kiểm tra state | Có thể tạo trùng hoặc xóa nhầm object | Đối chiếu remote inventory, state và import/recovery |
| Dùng auto-approve như bằng chứng CI đã kiểm tra plan | Nhầm lẫn giữa bỏ prompt và approval | Tạo approval stage riêng, gắn với đúng artifact |

## Ví dụ lựa chọn cách xử lý

### Tình huống 1: một resource bị lỗi sau apply một phần

Một apply tạo network thành công nhưng instance timeout. Không target instance ngay lập tức. Trước tiên kiểm tra instance đã được cloud tạo hay chưa và state đã ghi ID chưa. Nếu resource đã tồn tại nhưng state thiếu, xử lý import/reconciliation theo quy trình. Nếu cần targeted plan để phục hồi, ghi lý do, review dependency và chạy full plan sau đó.

### Tình huống 2: autoscaler thay đổi desired capacity

Nếu autoscaler là owner chính thức, có thể ignore_changes chỉ cho desired_capacity. Terraform vẫn quản lý min/max, subnet và launch template. Monitoring kiểm tra desired capacity thực tế; policy giới hạn min/max và cảnh báo khi autoscaler hoạt động bất thường.

### Tình huống 3: pipeline cần tự động triển khai staging

Có thể dùng automation không prompt nếu branch được bảo vệ, plan gắn với commit, policy và cost check pass, apply identity giới hạn, state có lock và post-apply verification hoạt động. Production vẫn có thể yêu cầu approval riêng.

### Tình huống 4: provider tạo perpetual diff

Không thêm ignore_changes cho toàn resource. So sánh HCL, plan, state và API response; xác định field nào bị normalize hoặc provider bug. Nếu một controller bên ngoài là owner, ignore đúng field đó và ghi contract. Nếu không, nâng cấp/fix provider hoặc sửa cấu hình nguồn.

### Tình huống 5: muốn thay thế một resource cụ thể

Dùng -replace để thể hiện yêu cầu replacement, review plan và tác động. Không dùng -target chỉ vì muốn Terraform “chạm” vào resource đó; target giới hạn tập graph và có thể bỏ sót thay đổi khác.

## Checklist trước khi dùng từng cơ chế

### Trước khi dùng -target

- [ ] Có lý do ngoại lệ cụ thể và được ghi nhận.
- [ ] Đã xác định resource address chính xác.
- [ ] Đã kiểm tra remote object và state.
- [ ] Hiểu dependency được bao gồm và consumer có thể bị bỏ sót.
- [ ] Targeted plan được lưu và review.
- [ ] Có approval phù hợp với mức độ rủi ro.
- [ ] Apply đúng saved plan đã được duyệt.
- [ ] Có full plan sau targeted apply và xử lý phần còn lại.
- [ ] Không biến targeting thành quy trình deploy định kỳ.

### Trước khi dùng -auto-approve

- [ ] Có approval/policy gate độc lập với prompt CLI.
- [ ] Branch, workflow và artifact được bảo vệ.
- [ ] Plan được review và gắn với commit/environment.
- [ ] Apply identity có quyền tối thiểu.
- [ ] State backend có locking và audit.
- [ ] Có concurrency control và post-apply checks.
- [ ] PR/fork không tin cậy không nhận quyền apply production.
- [ ] Có runbook xử lý apply thất bại và thay đổi phá hủy.

### Trước khi dùng ignore_changes

- [ ] Thuộc tính cụ thể cần bỏ qua đã được xác định.
- [ ] Có external owner và nguồn dữ liệu chuẩn.
- [ ] Không có hai hệ thống cùng ghi thuộc tính.
- [ ] Giá trị runtime vẫn được monitoring/policy kiểm tra.
- [ ] Phạm vi ignore hẹp nhất có thể.
- [ ] Có lý do, owner, ngày review và cách gỡ.
- [ ] Không che drift bảo mật hoặc lỗi provider chưa hiểu.
- [ ] Đã đánh giá ảnh hưởng khi controller bên ngoài ngừng hoạt động.

## Bài tự kiểm tra

1. Vì sao -target có thể tạo một plan không đầy đủ dù dependency của target được bao gồm?
2. Sau targeted apply, cần làm gì để xác minh toàn bộ root module đã hội tụ?
3. Khi nào -replace diễn đạt đúng ý định hơn -target?
4. -auto-approve bỏ bước nào và không thay thế những approval nào?
5. Vì sao saved plan phải được bảo vệ như artifact có thể chứa dữ liệu nhạy cảm?
6. Khi apply một saved plan, điều gì xảy ra nếu state đã thay đổi?
7. ignore_changes ảnh hưởng đến create và update khác nhau như thế nào?
8. ignore_changes = all làm giảm khả năng reconcile ra sao?
9. Vì sao thuộc tính security group không nên bị ignore chỉ để dập diff?
10. Cần có những thành phần nào trong ownership contract cho thuộc tính do autoscaler quản lý?

Bạn hoàn thành bài khi có thể review một pipeline Terraform, giải thích vì sao một lần targeting là ngoại lệ, thiết kế approval độc lập với prompt CLI và chứng minh mọi thuộc tính bị ignore vẫn có owner cùng cơ chế quan sát. Mọi exception cần có phạm vi, lý do, bằng chứng và kế hoạch quay về full reconciliation.

Terraform hoạt động an toàn nhất khi dependency graph thể hiện đầy đủ quan hệ, plan được review trước apply và mỗi thuộc tính có một owner rõ ràng. Hãy dùng -target cho phục hồi hoặc tình huống đặc biệt rồi chạy full plan; chỉ bỏ prompt bằng -auto-approve khi pipeline đã có approval và policy gate tương đương; chỉ dùng ignore_changes cho thuộc tính do hệ thống khác quản lý và vẫn được giám sát. Đừng để ba cơ chế này che khuất trạng thái thực hoặc thay thế quy trình quản trị thay đổi.

## Tài liệu tham khảo

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform: Resource lifecycle meta-arguments](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform: Target resources](https://developer.hashicorp.com/terraform/cli/commands/plan#resource-targeting)
- [Terraform: Automation](https://developer.hashicorp.com/terraform/tutorials/automation/automate-terraform)
