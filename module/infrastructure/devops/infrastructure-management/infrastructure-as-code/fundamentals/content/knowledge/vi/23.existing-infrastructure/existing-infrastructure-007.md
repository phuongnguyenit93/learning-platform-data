# Chuyển trách nhiệm quản lý giữa các thành phần hoặc công cụ

Một tài nguyên cloud có thể được tạo bởi Terraform, CloudFormation, Pulumi, một nền tảng nội bộ hoặc thao tác thủ công. Theo thời gian, tổ chức có thể muốn chuyển tài nguyên sang module mới, workspace khác, một nhóm vận hành khác hoặc một công cụ quản lý mới. Việc chuyển đổi này cần giữ nguyên tài nguyên và dữ liệu, đồng thời bảo đảm chỉ có một hệ thống chịu trách nhiệm thực hiện thay đổi tại một thời điểm.

**Chuyển trách nhiệm quản lý là quá trình bàn giao quyền quản lý một tài nguyên hoặc nhóm tài nguyên từ một state, stack, module, nhóm hoặc công cụ sang chủ sở hữu mới mà không vô tình tạo trùng, xóa hoặc thay thế tài nguyên đang hoạt động.** Quá trình này cần xác định rõ danh tính tài nguyên, quyền sở hữu state, dependency, thời điểm ngừng ghi của công cụ cũ, cách tiếp nhận của công cụ mới và bằng chứng xác minh sau bàn giao.

Mục tiêu của IaC là duy trì một nguồn sự thật có thể kiểm soát. Nếu hai công cụ cùng nghĩ rằng chúng có quyền điều chỉnh một tài nguyên, mỗi lần chạy có thể ghi đè thay đổi của công cụ kia. Nếu công cụ cũ bị bỏ mà chưa bàn giao state hoặc quyền sở hữu, tài nguyên có thể trở thành orphan, không còn được cập nhật hoặc bảo vệ đúng cách.

## Vì sao cần chuyển quyền quản lý?

Những tình huống thường dẫn tới bàn giao:

- Một nhóm ứng dụng chuyển tài nguyên nền tảng sang nhóm platform chuyên trách.
- Một root module lớn được tách thành các stack nhỏ hơn để giảm phạm vi thay đổi.
- Tài nguyên được tạo thủ công cần được đưa vào IaC để quản lý nhất quán.
- Tổ chức chuyển từ một công cụ IaC sang công cụ khác.
- Một module cũ được thay thế bằng module mới nhưng cần giữ nguyên resource đang chạy.
- Một account, project hoặc subscription được chuyển sang nhóm quản trị khác.
- Một dịch vụ được chuyển từ quản lý tự xây dựng sang dịch vụ managed hoặc controller chuyên dụng.
- Một team giải thể hoặc repository bị archive, cần chuyển ownership cho team khác.

Việc bàn giao có thể liên quan tới cấu hình, state, credential, pipeline, monitoring, backup, policy và tài liệu vận hành. Chỉ đổi tên repository hoặc copy mã không hoàn thành việc chuyển quyền quản lý. Chủ sở hữu mới phải chứng minh rằng họ có thể đọc trạng thái, lập kế hoạch không gây thay đổi ngoài dự kiến và thực hiện thay đổi trong phạm vi được giao.

## Phân biệt tài nguyên, địa chỉ và quyền sở hữu

Khi chuyển quyền quản lý, cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Remote resource identity | Định danh của đối tượng thực tế trên nền tảng cloud | AWS ARN, resource ID, Azure resource ID, Google Cloud resource name |
| IaC resource address | Địa chỉ của resource trong cấu hình hoặc state của công cụ | `aws_instance.web`, `module.network.aws_vpc.main` |
| State binding/ownership | Liên kết giữa địa chỉ trong state và resource thực tế mà công cụ đang quản lý | Terraform state ghi nhận `aws_instance.web` tương ứng với một instance ID cụ thể |

Đổi địa chỉ trong mã không nhất thiết làm thay đổi resource thực tế. Ngược lại, xóa binding khỏi state không xóa tài nguyên trên cloud. Đây là điểm quan trọng khi bàn giao: mục tiêu thường là chuyển binding hoặc thiết lập binding mới cho cùng remote identity, sau đó bảo đảm công cụ cũ không còn quyền điều khiển tài nguyên.

### Một tài nguyên chỉ nên có một writer có thẩm quyền

Nguyên tắc vận hành quan trọng là một remote resource chỉ nên có một hệ thống IaC được quyền thực thi thay đổi tại một thời điểm. Các công cụ khác có thể đọc, kiểm kê hoặc kiểm tra policy, nhưng không nên đồng thời apply cấu hình lên cùng thuộc tính mà không có ranh giới ownership rõ ràng.

Ví dụ, Terraform có thể tạo Auto Scaling Group, trong khi autoscaler được phép thay đổi `desired_capacity`. Đây là mô hình chia sẻ quyền sở hữu theo thuộc tính nếu hợp đồng được xác định rõ. Nhưng nếu CloudFormation và Terraform cùng quản lý toàn bộ lifecycle của cùng một security group, hai hệ thống có thể liên tục ghi đè cấu hình ingress/egress.

Trước khi bàn giao, cần lập ma trận ownership:

| Thành phần | Chủ sở hữu trước bàn giao | Chủ sở hữu sau bàn giao | Phạm vi quyền |
|---|---|---|---|
| VPC và subnet | Team ứng dụng / Terraform stack cũ | Team platform / stack mới | Cấu trúc mạng và route |
| IAM role | Team ứng dụng | Team security hoặc platform | Trust policy và permission policy |
| Autoscaling capacity | Terraform khởi tạo | Autoscaler | Chỉ thuộc tính capacity được giao |
| DNS record ứng dụng | Công cụ DNS cũ | Pipeline IaC mới | Record thuộc zone và service cụ thể |
| Backup policy | Console hoặc script cũ | Module backup | Lịch, retention, copy và alert |

Ma trận phải chỉ rõ cả những thuộc tính do controller hoặc dịch vụ managed tự điều chỉnh. Nếu không xác định ranh giới, việc chuyển quyền quản lý có thể tạo ra hai writer hoặc một khoảng trống không có writer.

## Các dạng bàn giao thường gặp

| Dạng bàn giao | Việc cần chuyển | Điểm cần chú ý |
|---|---|---|
| Giữa module trong cùng state | Địa chỉ resource và cấu trúc mã | Dùng `moved` block hoặc cơ chế move phù hợp để tránh destroy/create |
| Giữa Terraform state/workspace | Binding và ownership của remote resource | Đóng băng apply, sao lưu state, import/bàn giao binding và xác minh một writer |
| Giữa repository hoặc team | Mã, pipeline, backend, quyền, owner và runbook | Chuyển cả trách nhiệm vận hành, không chỉ source code |
| Giữa hai công cụ IaC | Resource declaration, identity, state/import record và pipeline | Công cụ cũ phải relinquish quyền; công cụ mới phải nhận diện đúng resource hiện hữu |
| Từ thao tác thủ công sang IaC | Inventory, cấu hình thực tế và ownership | Import trước, sau đó hội tụ cấu hình có kiểm soát |
| Từ IaC sang dịch vụ managed/controller | Quyền quản lý một phần hoặc toàn bộ lifecycle | Xác định thuộc tính nào controller được phép thay đổi và cách giám sát |

Không có một lệnh chung áp dụng cho mọi dạng bàn giao. Cần xác định chính xác công cụ nguồn, công cụ đích, loại state, remote identity và cách nền tảng xử lý resource import/export.

## Chuẩn bị trước khi bàn giao

### Kiểm kê tài nguyên và dependency

Trước khi sửa state hoặc pipeline, hãy lập danh sách tài nguyên nằm trong phạm vi bàn giao. Mỗi mục nên có:

- Resource type, remote ID/ARN và account/project/subscription.
- Region, provider alias và scope quản trị.
- Địa chỉ resource trong state hiện tại.
- Repository, module, workspace và backend đang quản lý.
- Các resource phụ thuộc hoặc consumer sử dụng tài nguyên.
- Thuộc tính quan trọng, đặc biệt là encryption, IAM, network, retention và deletion protection.
- Dữ liệu, backup, snapshot hoặc secret liên quan.
- Owner hiện tại, owner mới và thời điểm bàn giao.

Không chỉ kiểm kê những resource có trong mã. Cần đối chiếu state với inventory thực tế để phát hiện resource được tạo thủ công, resource ngoài state hoặc drift chưa xử lý. Nếu resource đã bị thay đổi ngoài mã, phải quyết định xử lý drift trước hay đưa nó vào phạm vi bàn giao cùng với bằng chứng và phê duyệt.

### Xác định ranh giới ownership

Chủ sở hữu mới cần biết chính xác phần nào được giao. Ví dụ, một stack network có thể quản lý VPC, subnet và route table nhưng không sở hữu DNS record hoặc security group do ứng dụng quản lý. Nếu ranh giới mơ hồ, team mới có thể xóa nhầm shared resource hoặc chỉnh thuộc tính ngoài phạm vi.

Nên lập danh sách:

- Resource được bàn giao toàn bộ.
- Resource chỉ bàn giao một số thuộc tính.
- Shared resource không được thay đổi.
- Resource vẫn thuộc hệ thống cũ.
- Dependency cần phối hợp với owner khác.
- Resource không thể chuyển ngay và cần thời gian chuyển tiếp.

### Sao lưu state và đóng băng thay đổi

State là dữ liệu quản lý quan trọng và có thể chứa thông tin nhạy cảm. Trước khi chuyển binding:

1. Xác định backend, workspace và phiên bản state hiện tại.
2. Lưu bản backup state theo quy trình bảo vệ của tổ chức.
3. Ghi nhận serial/version hoặc metadata cần thiết để đối chiếu.
4. Kiểm tra state locking và quyền truy cập của người thực hiện.
5. Tạm dừng pipeline apply, scheduled run và thao tác thủ công trên tài nguyên trong phạm vi bàn giao.
6. Thông báo change window và người chịu trách nhiệm điều phối.

Không sao chép state file bằng cách tùy tiện nếu backend có cơ chế versioning hoặc locking riêng. Dùng quy trình backup và recovery phù hợp với backend. Không đưa state backup vào Git hoặc artifact công khai.

## Bàn giao địa chỉ resource trong cùng Terraform state

Khi resource chỉ đổi địa chỉ do rename hoặc chuyển vào module khác nhưng vẫn nằm trong cùng state, Terraform có thể cần biết rằng địa chỉ mới đại diện cho cùng resource cũ. Nếu không, plan có thể coi địa chỉ cũ bị xóa và địa chỉ mới cần tạo.

Terraform hỗ trợ `moved` block để khai báo việc chuyển địa chỉ:

```hcl
moved {
  from = aws_instance.web
  to   = module.compute.aws_instance.web
}
```

Sau khi khai báo, Terraform có thể chuyển binding từ địa chỉ cũ sang địa chỉ mới trong quá trình plan/apply mà không cần tạo lại remote resource. Cần xác nhận resource type và cấu trúc địa chỉ tương thích với thao tác move.

Quy trình:

1. Xác định địa chỉ cũ trong state và địa chỉ mới trong cấu hình.
2. Thêm `moved` block tương ứng.
3. Chạy `terraform plan` và xác nhận Terraform nhận diện việc move.
4. Kiểm tra plan không đề xuất destroy/create ngoài dự kiến.
5. Apply theo quy trình review thông thường.
6. Giữ `moved` block trong thời gian cần hỗ trợ người dùng nâng cấp từ phiên bản cấu hình cũ; chỉ loại bỏ khi đã đáp ứng chính sách tương thích của module.

Ví dụ chuyển nhiều resource vào module cần khai báo từng địa chỉ hoặc dùng cấu trúc move phù hợp. Không đổi địa chỉ trong mã rồi giả định Terraform sẽ tự hiểu resource cũ và mới là một.

## Chuyển resource giữa hai Terraform state

Chuyển resource giữa hai state khác với đổi địa chỉ trong cùng state. Mục tiêu là để state đích nhận binding của remote resource và state nguồn ngừng quản lý binding đó. Trong thời gian chuyển đổi, phải ngăn cả hai pipeline apply cùng một resource.

Một quy trình an toàn có thể gồm:

1. **Đóng băng nguồn:** dừng apply từ state/repository cũ và xác nhận không có run đang hoạt động.
2. **Sao lưu:** lưu backup state nguồn và state đích; ghi nhận resource address và remote ID.
3. **Chuẩn bị đích:** viết cấu hình mô tả đúng resource hiện tại, provider, account, region và thuộc tính quan trọng.
4. **Nhận binding:** dùng quy trình import hoặc state transfer được hỗ trợ để state đích nhận resource hiện hữu.
5. **Kiểm tra đích:** refresh/plan ở state đích và xác nhận không có thay đổi ngoài dự kiến.
6. **Relinquish nguồn:** sau khi binding đích đã được xác minh, loại binding khỏi state nguồn mà không destroy remote resource.
7. **Kiểm tra lại:** xác nhận state nguồn không còn quản lý resource, state đích có binding chính xác và không có hai writer.
8. **Mở quyền đích:** bật pipeline mới, cập nhật owner, credential, monitoring và runbook.
9. **Lưu bằng chứng:** ghi commit, state versions, remote ID, plan, approval và thời điểm cutover.

Trong giai đoạn import/relational, cả hai pipeline phải được đóng băng để tránh hai state cùng apply. Không mở pipeline đích trước khi xác nhận pipeline nguồn đã relinquish ownership. Nếu quy trình đích cần tạo binding trước khi xóa binding nguồn, khoảng thời gian hai state cùng tham chiếu phải được kiểm soát tuyệt đối và không có writer hoạt động.

### Import resource vào state đích

Terraform có thể import resource hiện hữu bằng `import` block:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "example-production-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "example-production-logs"
}
```

Hoặc dùng lệnh CLI:

```bash
terraform import aws_s3_bucket.logs example-production-logs
```

Import tạo binding trong state đích cho resource đã tồn tại. Nó không tự tạo đầy đủ cấu hình mong muốn và không tự bảo đảm cấu hình HCL khớp với thực tế. Sau import, cần chạy plan và hoàn thiện resource configuration cho tới khi plan không đề xuất thay đổi ngoài dự kiến.

ID import phụ thuộc resource type và provider. Cần lấy ID chính xác từ API hoặc tài liệu provider, không tự suy ra từ tên hiển thị.

### Relinquish binding khỏi state nguồn

Khi state đích đã nhận và xác minh resource, state nguồn cần ngừng quản lý binding. Trong Terraform, `terraform state rm` loại binding khỏi state nhưng không xóa resource thực tế:

```bash
terraform state rm aws_s3_bucket.logs
```

Lệnh này có tính phá vỡ đối với khả năng quản lý của state nguồn dù không xóa tài nguyên cloud. Phải chạy đúng backend/workspace và đúng địa chỉ resource sau khi đã backup state, đóng băng apply và xác nhận state đích nhận ownership.

Không xóa resource block khỏi mã nguồn cũ rồi chạy apply nếu mục tiêu là bàn giao. Khi resource bị bỏ khỏi cấu hình, Terraform có thể lập kế hoạch destroy. Cần dùng thao tác detach/relinquish phù hợp để state nguồn ngừng quản lý mà không phá hủy remote resource.

### Phân biệt các thao tác state phổ biến

| Thao tác | Thay đổi gì? | Có xóa remote resource không? | Dùng khi nào? |
|---|---|---|---|
| `moved` block | Chuyển địa chỉ binding trong cùng state qua cấu hình | Không | Rename hoặc chuyển resource/module address |
| `terraform state mv` | Di chuyển binding giữa địa chỉ state theo phạm vi lệnh hỗ trợ | Không | Refactor địa chỉ; cần hiểu rõ source/destination state và phiên bản/backend |
| `terraform import` / `import` block | Thêm binding cho resource hiện hữu vào state | Không | Nhận resource từ thao tác thủ công hoặc công cụ khác |
| `terraform state rm` | Loại binding khỏi state | Không | Relinquish quyền quản lý hoặc chuẩn bị bàn giao |
| `terraform destroy` | Lập kế hoạch và xóa resource được quản lý | Có | Khi mục tiêu thực sự là decommission resource |
| Backend/state migration | Chuyển nơi lưu state | Không tự xóa resource | Chuyển backend hoặc vị trí lưu state, không phải chuyển owner của remote resource |

Không nhầm chuyển backend với chuyển quyền sở hữu resource. Backend migration thay đổi nơi state được lưu; import/relinquish hoặc state move thay đổi binding và ownership. Một quy trình có thể cần cả hai nhưng phải xử lý và xác minh riêng.

## Chuyển trách nhiệm giữa các công cụ IaC

Khi chuyển từ Terraform sang CloudFormation, Pulumi hoặc công cụ khác, không thể giả định state format có thể dùng trực tiếp. Mỗi công cụ có mô hình identity, dependency, lifecycle và import riêng.

Một quy trình tổng quát:

1. Lập inventory remote resource và xác định công cụ cũ đang quản lý chúng.
2. Đóng băng mọi pipeline apply và automation có thể ghi lên resource.
3. Sao lưu state hoặc metadata của công cụ cũ và ghi lại remote IDs.
4. Viết cấu hình tương ứng trong công cụ mới, gồm provider/account/region và dependency.
5. Dùng tính năng import/adopt của công cụ mới để nhận resource hiện hữu.
6. Kiểm tra plan/preview của công cụ mới không đề xuất tạo lại hoặc thay đổi ngoài ý muốn.
7. Chạy kiểm tra read-only hoặc drift detection để so sánh trạng thái thực tế.
8. Cho công cụ cũ relinquish resource bằng cách detach khỏi state/stack hoặc cơ chế tương đương, không destroy.
9. Bật writer mới sau khi ownership nguồn đã được xác nhận kết thúc.
10. Theo dõi các lần chạy đầu và lưu audit record.

Ví dụ, khi chuyển một bucket từ CloudFormation sang Terraform, cần xác định bucket physical ID, bucket policy, versioning, encryption, lifecycle, notification và các consumer. Terraform import bucket vào state mới, sau đó plan phải phản ánh cấu hình hiện tại. Stack CloudFormation cũ phải ngừng quản lý bucket mà không xóa bucket; cần dùng cơ chế retain/deletion policy hoặc quy trình relinquish phù hợp với loại resource và trạng thái stack.

Không nên xóa stack cũ bằng thao tác thông thường nếu stack vẫn sở hữu resource. Tùy công cụ, cần tách resource khỏi stack, đặt retention/deletion policy hoặc thực hiện resource import/export theo quy trình được hỗ trợ. Kiểm tra kỹ hành vi mặc định trước khi xác nhận.

### Khác biệt về mô hình giữa các công cụ

Các công cụ có thể biểu diễn resource và dependency khác nhau:

- Terraform dùng resource address, provider schema và state binding.
- CloudFormation dùng logical ID trong template và physical ID của resource, với stack quản lý lifecycle.
- Pulumi dùng URN và state trong stack, hỗ trợ import/adoption theo resource type.
- Kubernetes controller dùng object identity và reconciliation loop để duy trì trạng thái mong muốn.

Do đó, chuyển công cụ không chỉ là đổi cú pháp. Cần ánh xạ lifecycle, dependency, update/replace behavior, deletion policy, import identity và các thuộc tính computed. Nếu công cụ mới không thể biểu diễn một thuộc tính hoặc lifecycle rule tương đương, cần ghi nhận giới hạn và thiết kế biện pháp vận hành bù trừ.

## Chuyển từ quản lý thủ công sang IaC

Đối với tài nguyên hiện có được tạo qua console hoặc CLI, cần import/adopt thay vì khai báo resource mới rồi apply một cách mù quáng.

Quy trình:

1. Kiểm kê tài nguyên và thu thập cấu hình thực tế từ API.
2. Xác định owner, dependency, dữ liệu và policy hiện tại.
3. Viết cấu hình IaC mô tả resource đang tồn tại.
4. Chạy validate và kiểm tra provider/resource schema.
5. Import resource vào state phù hợp.
6. Chạy plan để phát hiện khác biệt giữa mã và thực tế.
7. Điều chỉnh cấu hình hoặc lập kế hoạch thay đổi riêng nếu cần hội tụ.
8. Review plan và xác nhận không có destroy/replace ngoài dự kiến.
9. Chuyển các thay đổi tiếp theo qua repository/pipeline mới.

Không nên cố làm cho plan no-op bằng cách thêm `ignore_changes` hàng loạt. Trước hết cần hiểu từng khác biệt và quyết định thuộc tính nào là nguồn sự thật. Thuộc tính do controller ngoài quản lý có thể được phân quyền rõ, nhưng vẫn cần giám sát độc lập.

## Chuyển quyền giữa các module hoặc nhóm trong cùng tổ chức

Khi bàn giao giữa team, việc kỹ thuật có thể đơn giản hơn chuyển công cụ nhưng vẫn cần bàn giao trách nhiệm vận hành.

Chủ sở hữu mới cần nhận:

- Repository và commit/tag được xác định là phiên bản chuẩn.
- Module source, provider constraints và lock file.
- Backend/state key, workspace và quy trình khôi phục state.
- Pipeline plan/apply, environment protection và quyền deployment.
- Credential/workload identity và quy trình xoay vòng.
- Policy, exception, CODEOWNERS và approval path.
- Monitoring, alert routing, dashboard và runbook.
- Backup, retention, restore và quy trình incident.
- Dependency với các stack, dịch vụ hoặc nhóm khác.
- Danh sách thay đổi đang chờ, drift chưa xử lý và rủi ro đã biết.

Một buổi handover nên kết thúc bằng việc owner mới thực hiện được một lần plan chỉ đọc, giải thích kết quả và xác nhận quyền truy cập. Không cấp quyền apply rộng trước khi xác minh danh tính và phạm vi ownership.

## Xử lý dependency khi chuyển ownership

Resource thường phụ thuộc lẫn nhau. Chuyển một VPC nhưng để route, subnet hoặc security group thuộc state cũ có thể tạo ra ranh giới ownership không rõ. Chuyển database mà không chuyển secret, KMS key hoặc backup policy có thể khiến ứng dụng không thể vận hành.

Trước khi bàn giao, hãy vẽ dependency graph và phân loại:

- Dependency nằm trong cùng state và sẽ chuyển cùng nhau.
- Dependency ở stack khác nhưng được tham chiếu qua output/data source.
- Shared resource do team khác sở hữu.
- External dependency không được quản lý bằng IaC.
- Dependency có thể thay đổi trong thời gian cutover.

Nên chuyển theo một thứ tự có chủ đích. Ví dụ, chuyển network foundation trước, xác minh output và connectivity, sau đó chuyển workload stack. Tuy nhiên, không phải lúc nào cũng cần chuyển cả dependency; có thể giữ shared resource ở owner cũ và thiết lập contract rõ ràng cho owner mới.

Không để hai state cùng quản lý một resource chỉ vì chúng cùng cần đọc output. Một state có thể export output; stack khác có thể tham chiếu qua remote state hoặc data source mà không nhận quyền quản lý resource gốc.

## Provider, account và region phải khớp

Một resource ID có thể chỉ có ý nghĩa trong một account/project và region cụ thể. Khi chuyển ownership, cần xác minh provider configuration và alias tương ứng.

Ví dụ:

```hcl
provider "aws" {
  alias  = "production"
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "logs" {
  provider = aws.production
  bucket   = "example-production-logs"
}
```

Nếu cấu hình mới vô tình dùng provider mặc định trỏ tới account hoặc region khác, import có thể thất bại hoặc plan có thể cố tạo resource ở nơi khác. Trước khi import/apply, cần xác minh account ID, assumed role, region, provider alias và endpoint. Không chỉ dựa vào tên workspace hoặc biến môi trường.

Credential của công cụ cũ và mới cần được quản lý riêng. Chuyển ownership không nên kéo theo việc sao chép token hoặc access key vào repository mới. Ưu tiên workload identity hoặc credential ngắn hạn và thu hồi quyền cũ sau khi bàn giao thành công.

## Kiểm tra trước và sau cutover

Một bàn giao chỉ hoàn tất khi công cụ mới có thể quản lý resource mà không gây thay đổi ngoài dự kiến và công cụ cũ không còn writer.

### Trước cutover

- Plan/preview của công cụ cũ đã được ghi nhận.
- Không có apply hoặc run đang hoạt động.
- State nguồn và state đích đã được backup.
- Resource identity và dependency đã được xác minh.
- Cấu hình đích đã được review.
- Có kế hoạch rollback và người điều phối.
- Pipeline và credential cũ đã được đóng băng.

### Sau khi công cụ mới nhận resource

- Refresh/plan của công cụ mới nhận đúng remote ID.
- Không có create/destroy/replace ngoài dự kiến.
- Các thuộc tính bảo mật, network, encryption và retention được giữ nguyên.
- Resource vẫn hoạt động và dependency kết nối đúng.
- State nguồn không còn binding hoặc stack cũ đã relinquish ownership.
- Pipeline cũ không thể apply lên resource.
- Pipeline mới có quyền tối thiểu và được kiểm tra trong môi trường phù hợp.
- Monitoring, alert và runbook trỏ tới owner mới.
- Audit record lưu đủ bằng chứng và thời điểm bàn giao.

Một plan no-op là tín hiệu tốt nhưng chưa đủ. Cần kiểm tra trạng thái dịch vụ, log, metric và các thao tác đọc/ghi thực tế có ý nghĩa.

## Rollback khi bàn giao thất bại

Kế hoạch rollback phải được chuẩn bị trước khi cutover. Tuy nhiên, rollback không đơn giản là copy state cũ trở lại nếu công cụ mới đã thực hiện thay đổi.

Một phương án theo giai đoạn:

1. **Trước khi relinquish nguồn:** nếu import đích thất bại và chưa có writer nào thay đổi resource, giữ pipeline nguồn ở trạng thái đóng băng, sửa cấu hình đích hoặc hủy bàn giao; khôi phục quyền nguồn sau khi xác minh state nguồn còn chính xác.
2. **Sau khi nguồn đã relinquish nhưng đích chưa apply thay đổi:** có thể chuyển binding trở lại nguồn theo quy trình import/re-adopt có kiểm soát, sau đó xác minh plan nguồn.
3. **Sau khi đích đã apply thay đổi:** không khôi phục state nguồn cũ một cách mù quáng. Trước tiên đóng băng đích, đọc trạng thái thực tế, cập nhật cấu hình/state nguồn để phản ánh thay đổi mới và thực hiện bàn giao ngược có kiểm soát.
4. **Nếu remote resource đã bị thay thế hoặc xóa:** xử lý như một incident phục hồi tài nguyên/dữ liệu, dùng backup hoặc quy trình restore thích hợp. State backup không khôi phục nội dung dữ liệu ứng dụng.

Không bật lại pipeline nguồn chỉ vì pipeline đích thất bại. Phải xác định rõ hệ thống nào đang giữ binding chính xác và có quyền writer trước khi mở apply.

## Ví dụ: chuyển bucket từ CloudFormation sang Terraform

Một bucket lưu log đang được CloudFormation quản lý. Nhóm muốn chuyển sang Terraform để dùng chung module storage và policy kiểm soát.

### Trước bàn giao

- CloudFormation stack có logical ID `ApplicationLogs` và physical bucket name `example-production-logs`.
- Bucket bật versioning, encryption, lifecycle và access logging.
- Một số workload ghi log vào bucket; audit pipeline đọc object.
- Stack hiện tại có deletion policy bảo vệ bucket.

### Quy trình chuyển

1. Lập change record và đóng băng update stack cũ.
2. Sao lưu template, stack metadata và ghi nhận physical ID.
3. Kiểm kê bucket policy, encryption key, versioning, lifecycle, replication và notification.
4. Viết Terraform resource mô tả đúng bucket hiện tại trong account/region chính xác.
5. Dùng import block hoặc CLI import để nhận bucket vào Terraform state mới.
6. Chạy plan và xử lý các khác biệt; không cho phép Terraform tắt encryption hoặc xóa policy hiện tại ngoài ý muốn.
7. Xác minh bucket vẫn hoạt động, workload ghi được và audit pipeline đọc được.
8. Thực hiện bước relinquish trong CloudFormation theo cơ chế phù hợp, bảo đảm stack không còn xóa hoặc cập nhật bucket.
9. Xác nhận Terraform là writer duy nhất, bật pipeline mới và cập nhật owner/runbook.
10. Theo dõi audit log và plan trong các lần chạy đầu.

Nếu bước import hoặc plan không đúng, giữ CloudFormation ở trạng thái quản lý nhưng tiếp tục đóng băng thay đổi; sửa cấu hình Terraform hoặc hủy cutover. Không xóa stack cũ theo thao tác thông thường khi chưa xác minh deletion policy và resource retention.

## Những lỗi thường gặp

- **Xóa resource block khỏi công cụ cũ rồi apply:** có thể khiến công cụ cũ destroy resource. Dùng quy trình relinquish/detach phù hợp.
- **Import vào công cụ mới mà không đóng băng công cụ cũ:** hai writer có thể thay đổi cùng resource. Dừng apply và điều phối cutover.
- **Cho rằng import tự tạo cấu hình đúng:** import chỉ tạo binding; phải viết cấu hình và review plan.
- **Nhầm state migration với ownership transfer:** đổi backend không tự chuyển quyền quản lý resource. Xử lý binding riêng.
- **Không backup state:** sai thao tác có thể làm mất khả năng đối chiếu và phục hồi ownership. Backup và ghi metadata trước cutover.
- **Bỏ qua provider/account/region:** có thể import nhầm resource hoặc tạo tài nguyên ở môi trường khác. Xác minh identity và scope.
- **Chuyển resource mà bỏ dependency:** workload có thể mất network, secret, key, backup hoặc DNS. Lập dependency graph và chuyển theo thứ tự.
- **Để state cũ và mới cùng apply:** có thể gây drift, ghi đè hoặc destroy. Duy trì một writer có thẩm quyền.
- **Chỉ xác nhận plan no-op:** resource có thể vẫn không hoạt động do quyền, kết nối hoặc runtime. Kiểm tra dịch vụ và dependency.
- **Xóa state nguồn quá sớm:** mất bằng chứng ownership trước khi đích nhận thành công. Chỉ relinquish sau khi đích đã được xác minh.
- **Khôi phục state backup cũ sau khi đích đã thay đổi resource:** state có thể không còn khớp remote reality. Reconcile trạng thái thực tế trước khi rollback.
- **Không chuyển pipeline và runbook:** team mới có state nhưng không có quyền, monitoring hoặc quy trình vận hành. Bàn giao cả trách nhiệm vận hành.

## Checklist chuyển trách nhiệm quản lý

Trước khi hoàn tất bàn giao, hãy xác nhận:

**Phạm vi và ownership**

- Danh sách resource, remote ID, account/project, region và resource address đã đầy đủ.
- Owner cũ, owner mới và phạm vi thuộc tính được giao đã được ghi nhận.
- Không có hai hệ thống cùng giữ quyền apply trên cùng resource.
- Shared resource và external dependency đã được phân định.

**State và cấu hình**

- State nguồn/đích đã được backup và quyền truy cập được kiểm soát.
- Backend, workspace, provider alias và credential đã được xác minh.
- Cấu hình đích mô tả đúng resource hiện hữu.
- Import/move/relinquish dùng đúng cơ chế và đúng địa chỉ.
- Plan/preview không có destroy, replace hoặc thay đổi bảo mật ngoài dự kiến.

**Cutover và phục hồi**

- Pipeline apply cũ đã được đóng băng.
- Có change window, người điều phối và kế hoạch rollback.
- Dependency, dữ liệu, backup, key và service connectivity được kiểm tra.
- State nguồn chỉ relinquish sau khi đích đã nhận và xác minh binding.
- Pipeline mới được bật sau khi xác nhận một writer duy nhất.

**Vận hành và bằng chứng**

- Monitoring, alert, budget, backup và runbook đã chuyển owner.
- Credential cũ được thu hồi hoặc giới hạn theo chính sách.
- Audit record lưu commit, state version, remote IDs, plan, approval và kết quả.
- Owner mới thực hiện được plan và xác minh dịch vụ.
- Tài liệu, service catalog và dependency map được cập nhật.

## Kết luận

Chuyển trách nhiệm quản lý giữa các thành phần hoặc công cụ là một thay đổi ownership có kiểm soát. Trọng tâm là giữ nguyên remote resource, chuyển binding đúng cách, xử lý dependency và bảo đảm chỉ có một hệ thống được phép apply tại một thời điểm. Đổi địa chỉ resource trong cùng state, chuyển giữa hai state, import resource hiện hữu và chuyển từ công cụ này sang công cụ khác là những tình huống khác nhau, cần dùng cơ chế phù hợp.

Một quy trình bàn giao đáng tin cậy bắt đầu bằng inventory và xác định owner, tiếp theo là backup state và đóng băng writer cũ, chuẩn bị cấu hình đích, nhận binding, kiểm tra plan, relinquish nguồn rồi mới bật pipeline mới. Cuối cùng, nhóm phải xác minh hoạt động thực tế, chuyển monitoring/runbook và lưu audit record. Khi những bước này được thực hiện rõ ràng, tổ chức có thể tái cấu trúc module, đổi công cụ hoặc chuyển team mà không làm mất quyền kiểm soát đối với hạ tầng đang vận hành.
