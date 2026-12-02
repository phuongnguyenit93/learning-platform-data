# Phân chia trách nhiệm khi nhập tài nguyên đang do công cụ khác quản lý

## Import là chuyển quyền quản lý, không chỉ thêm một dòng state

Trong thực tế, một tài nguyên cloud có thể đã được tạo và vận hành bởi công cụ khác trước khi dự án áp dụng Terraform. Ví dụ, một VPC được tạo bằng CloudFormation, một bucket được quản lý bởi Pulumi, một máy ảo được provision bằng Ansible hoặc một tài nguyên được tạo thủ công trên cloud console. Khi muốn đưa tài nguyên đó vào Terraform, nhóm cần quyết định hệ thống nào sẽ là nguồn sự thật và công cụ nào chịu trách nhiệm thay đổi vòng đời của nó.

Terraform import liên kết một đối tượng đang tồn tại trên nền tảng với một địa chỉ resource trong Terraform state. Lệnh import hoặc import block không tự động tắt công cụ cũ, không xóa cấu hình cũ và không chuyển trách nhiệm vận hành khỏi hệ thống trước đó. Nếu công cụ cũ vẫn tiếp tục reconcile hoặc apply thay đổi lên cùng đối tượng, Terraform và công cụ cũ có thể liên tục ghi đè lẫn nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, nhập tài nguyên đang được công cụ khác quản lý phải đi cùng việc phân chia ownership. Mỗi đối tượng cần có một hệ thống chịu trách nhiệm ghi và điều khiển vòng đời rõ ràng. Các hệ thống khác có thể đọc thông tin hoặc tiêu thụ output, nhưng không nên cùng quản lý thay đổi trên một tài nguyên nếu không có cơ chế phối hợp được thiết kế rõ.

## Phân biệt import, discovery và tiếp tục dùng công cụ cũ

Không phải tài nguyên nào Terraform nhìn thấy cũng cần import. Hãy xác định Terraform có thực sự cần sở hữu vòng đời tài nguyên hay chỉ cần biết thông tin của nó.

| Cách tiếp cận | Terraform làm gì? | Khi phù hợp |
|---|---|---|
| Import vào resource | Gắn đối tượng hiện có với resource address trong Terraform state để Terraform quản lý | Nhóm quyết định chuyển quyền quản lý thay đổi và vòng đời sang Terraform |
| Data source | Đọc thông tin tài nguyên mà không nhận quyền quản lý vòng đời của đối tượng đó | Một công cụ khác vẫn là owner; Terraform chỉ cần ID, endpoint hoặc thuộc tính |
| Nhận output từ hệ thống khác | Dùng giá trị được công bố qua API, remote state, parameter hoặc registry | Cần tích hợp nhưng không cần truy vấn trực tiếp hoặc quản lý tài nguyên |
| Giữ nguyên công cụ cũ | Công cụ hiện tại tiếp tục quản lý và thay đổi tài nguyên | Chưa có kế hoạch bàn giao an toàn hoặc ranh giới ownership chưa rõ |

Ví dụ, một ứng dụng Terraform cần triển khai instance vào subnet do nhóm network quản lý. Nếu nhóm network vẫn chịu trách nhiệm về VPC và subnet, application root module chỉ cần nhận `subnet_id` qua input hoặc đọc thông tin bằng data source. Import subnet vào state ứng dụng sẽ làm mờ ranh giới trách nhiệm và khiến hai state có nguy cơ cùng quản lý một đối tượng.

Ngược lại, nếu nhóm quyết định chuyển quyền quản lý VPC từ CloudFormation sang Terraform, cần có kế hoạch để CloudFormation ngừng quản lý VPC mà vẫn giữ nguyên đối tượng thật. Sau đó Terraform mới nhận binding vào state và trở thành nơi duy nhất thực hiện các thay đổi được phép.

## Xác định ownership trước khi import

Trước khi chạy lệnh, lập danh sách tài nguyên dự kiến chuyển và trả lời các câu hỏi về quyền sở hữu.

### Ai là owner hiện tại?

Ghi nhận công cụ đã tạo tài nguyên, stack hoặc project chứa nó, cấu hình đang áp dụng, nhóm chịu trách nhiệm và pipeline có quyền ghi. Không chỉ dựa vào tag hoặc tên resource; cần kiểm tra cấu hình và lịch sử triển khai của công cụ nguồn.

### Ai sẽ là owner sau cutover?

Xác định root configuration Terraform, backend, workspace, provider account/region và nhóm chịu trách nhiệm review/apply. Ghi rõ ai được thay đổi resource, ai được phê duyệt và hệ thống nào được phép chạy tự động.

### Có công cụ nào khác tiếp tục reconcile không?

Kiểm tra scheduled job, controller, pipeline, stack deployment, policy engine và tác vụ vận hành thủ công. Một công cụ có thể tiếp tục thay đổi tài nguyên dù nhóm đã xóa một file cấu hình khỏi repository. Phải dừng hoặc cấu hình lại mọi luồng ghi liên quan trước khi tuyên bố ownership đã chuyển.

### Phạm vi ownership là cả resource hay chỉ một phần?

Một số công cụ quản lý toàn bộ resource; một số công cụ khác chỉ quản lý thuộc tính hoặc cấu hình con. Terraform thường quản lý resource theo schema của provider, nên nếu công cụ khác vẫn ghi các thuộc tính của cùng đối tượng, hai bên có thể xung đột. Cần xác định ranh giới đủ rõ để chỉ một hệ thống điều khiển resource đó.

### Có thể bàn giao mà không xóa tài nguyên không?

Xác minh công cụ cũ có cơ chế retain, detach hoặc relinquish resource hay không. Ví dụ, khi bỏ một resource khỏi CloudFormation template, hành vi mặc định có thể là xóa resource tùy loại và deletion policy. Cần dùng chính sách giữ lại hoặc quy trình detach phù hợp, kiểm tra trước tác động và bảo đảm các tài nguyên phụ thuộc không bị xóa theo.

## Ma trận phân chia trách nhiệm

Một bảng ownership đơn giản giúp tránh việc hai hệ thống cùng điều khiển một đối tượng:

| Công việc | Công cụ nguồn | Terraform sau cutover | Nhóm vận hành |
|---|---|---|---|
| Tạo tài nguyên mới | Dừng với phạm vi đã bàn giao | Chịu trách nhiệm theo cấu hình | Review và phê duyệt |
| Thay đổi thuộc tính | Không còn reconcile resource đã chuyển | Chịu trách nhiệm qua plan/apply | Kiểm tra tác động |
| Đọc trạng thái | Có thể lưu lịch sử hoặc audit | Đọc qua provider/state | Đối chiếu và giám sát |
| Xóa tài nguyên | Không được tự động xóa sau khi relinquish | Theo lifecycle và quy trình được duyệt | Phê duyệt hành động phá hủy |
| Backup/retention | Theo chính sách dữ liệu đã thống nhất | Theo state/resource policy được giao | Đảm bảo tuân thủ và khôi phục |
| Incident response | Cung cấp lịch sử và thông tin bàn giao | Cung cấp state/plan và log apply | Điều phối xử lý |

Đây là ví dụ phân công; trách nhiệm thực tế cần được ghi trong runbook hoặc quy trình thay đổi của tổ chức. Điều quan trọng là không để một pipeline cũ tiếp tục ghi lên resource sau khi Terraform đã trở thành owner.

## Chuẩn bị tài nguyên và cấu hình Terraform đích

Import không sinh ra một cấu hình HCL hoàn chỉnh. Trước khi import, cần tạo resource block với địa chỉ dự kiến và các thuộc tính mong muốn.

Ví dụ, một bucket S3 đã tồn tại và đang được bàn giao cho Terraform:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}
```

Địa chỉ Terraform là `aws_s3_bucket.application_logs`; tên bucket là định danh từ AWS và cũng là import ID trong ví dụ này. Import ID không phải lúc nào cũng bằng tên hiển thị hoặc ARN. Mỗi resource type có quy tắc ID riêng; một số resource dùng ID ghép từ nhiều thành phần. Luôn kiểm tra tài liệu import của provider đang dùng.

Trước khi import, xác minh:

- Tài nguyên tồn tại trong đúng account, project và region.
- Provider configuration trong root module trỏ đúng danh tính và vùng.
- Resource type phù hợp với loại đối tượng thực tế.
- Địa chỉ resource là duy nhất trong state đích.
- Import ID đúng định dạng của provider.
- HCL phản ánh các thuộc tính hiện tại hoặc trạng thái mong muốn đã được phê duyệt.
- Backend và workspace đích đã được xác minh, không phải state trống hoặc sai môi trường.

Không import cùng một đối tượng vào nhiều địa chỉ hoặc nhiều state độc lập đang hoạt động. Một remote object cần một binding quản lý chính; nếu tạo nhiều binding, các lần plan/apply có thể gây ra hành động không nhất quán.

## Dùng import block để khai báo việc tiếp nhận

Từ Terraform 1.5, có thể mô tả thao tác import bằng `import` block trong cấu hình. Cách này cho phép đưa việc nhập tài nguyên vào quy trình plan/review/apply thông thường.

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

Chạy plan:

```bash
terraform plan -out=import-logs.tfplan
```

Plan sẽ hiển thị hành động import vào địa chỉ được chỉ định. Đồng thời, Terraform có thể đề xuất cập nhật thuộc tính nếu cấu hình HCL khác trạng thái thực tế mà provider đọc được. Vì vậy, không coi dòng import là bằng chứng rằng apply chỉ thay đổi state. Review toàn bộ plan để xác nhận không có update, replace hoặc destroy ngoài dự kiến.

Sau khi phê duyệt, áp dụng chính saved plan:

```bash
terraform apply import-logs.tfplan
```

Khi import hoàn tất và binding đã nằm trong state, có thể bỏ import block khỏi cấu hình sau khi quy trình tiếp nhận được hoàn tất và lưu dấu vết thay đổi theo chuẩn dự án. Resource block vẫn cần được giữ lại để Terraform tiếp tục quản lý tài nguyên.

## Dùng lệnh terraform import

Một cách khác là dùng lệnh CLI:

```bash
terraform import \
  aws_s3_bucket.application_logs \
  company-production-application-logs
```

Resource block cần được khai báo trước để Terraform biết địa chỉ và provider configuration. Lệnh này đọc đối tượng từ provider rồi ghi binding vào state hiện tại. Nó không tự tạo HCL và không tự reconcile mọi khác biệt giữa cấu hình với thực tế.

Sau khi import bằng CLI, chạy:

```bash
terraform state show aws_s3_bucket.application_logs
terraform plan
```

Đọc state để xác nhận đúng đối tượng, sau đó review plan để phát hiện các thay đổi mà HCL đang yêu cầu. Nếu plan đề xuất cập nhật hoặc replacement, xác định nguyên nhân trước khi apply.

Import block thường phù hợp với quy trình có review vì thao tác import xuất hiện trong plan và có thể lưu thành artifact. Lệnh `terraform import` có thể thuận tiện cho thao tác một lần, nhưng cần kỷ luật readback và plan review ngay sau khi import.

## Ví dụ bàn giao từ CloudFormation sang Terraform

Giả sử một bucket log được tạo bởi CloudFormation và nay nhóm nền tảng muốn Terraform quản lý. Việc chuyển không chỉ gồm import bucket vào state mới; CloudFormation cũng phải ngừng điều khiển bucket mà không xóa dữ liệu.

### Trước cutover

Ghi nhận stack, logical resource ID, bucket name, encryption, versioning, lifecycle policy, bucket policy, notification, replication và các resource phụ thuộc. Xác định stack có deletion policy hoặc retain behavior nào đang áp dụng. Sao lưu template, parameters, stack outputs và thông tin audit theo quy trình tổ chức.

Tạm dừng pipeline cập nhật stack trong cửa sổ cutover. Nếu cần tách resource khỏi stack, sử dụng cơ chế retain/detach được CloudFormation hỗ trợ và xác nhận thao tác không xóa bucket. Không chỉ xóa resource khỏi template rồi apply khi chưa biết deletion behavior.

### Cấu hình Terraform

Trong root configuration Terraform, khai báo resource với các thuộc tính cần quản lý. Ví dụ:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-production-application-logs"

  tags = {
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

Các thiết lập liên quan như versioning, encryption, lifecycle, ownership controls và policy có thể là resource riêng hoặc resource con tùy schema provider. Cần inventory đầy đủ để không vô tình bỏ sót cấu hình mà stack cũ đang quản lý.

### Review và tiếp nhận

Sau khi CloudFormation đã relinquish bucket theo quy trình giữ lại, chạy plan Terraform. Xác nhận đúng bucket được import, không có hành động xóa hoặc thay thế, và mọi thay đổi thuộc tính đều được giải thích. Apply saved plan đã được phê duyệt, sau đó kiểm tra state và cấu hình thật trên AWS.

### Sau cutover

Chuyển pipeline, cảnh báo và runbook sang Terraform. Giữ template và lịch sử CloudFormation theo chính sách audit, nhưng không để stack cũ tiếp tục cập nhật bucket. Nếu stack cũ vẫn quản lý các tài nguyên khác, kiểm tra dependency và output của stack để bảo đảm việc tách bucket không làm các resource còn lại bị thay đổi ngoài ý muốn.

## Không phải lúc nào cũng nên import toàn bộ stack

Một hệ thống có thể gồm nhiều tài nguyên với owner và vòng đời khác nhau. Không nên import cả stack chỉ vì các resource được tạo cùng một lần. Hãy chia theo trách nhiệm:

- Network team quản lý VPC, subnet, route và gateway.
- Security team quản lý policy, key và role bảo mật.
- Application team quản lý workload và cấu hình dịch vụ.
- Data team quản lý database, backup và retention.

Nếu Terraform application chỉ cần subnet ID, hãy nhận output từ network state hoặc dùng data source. Không import subnet vào state ứng dụng nếu network team vẫn là owner. Nếu nhóm muốn chuyển một phần resource khỏi stack cũ, xác minh cơ chế detach và các dependency còn lại trước khi thực hiện.

Ranh giới tốt thường gắn với quyền sở hữu, blast radius, vòng đời và quy trình phê duyệt. Tách quá nhỏ có thể tạo nhiều state và pipeline khó điều phối; gộp tất cả vào một state có thể làm quyền và rủi ro thay đổi quá rộng.

## Đánh giá plan sau import

Sau khi import, plan là bước quan trọng nhất để xác nhận Terraform đã nhận đúng tài nguyên và cấu hình HCL phù hợp.

| Dấu hiệu trong plan | Ý nghĩa | Cách xử lý |
|---|---|---|
| Import vào đúng resource address, không có thay đổi khác | Terraform nhận binding; cấu hình tương thích với trạng thái đọc được | Xác minh state và ownership rồi hoàn tất bàn giao |
| Import kèm update in-place | HCL khác một số thuộc tính hiện tại | Xác định có chủ đích chuẩn hóa hay cần điều chỉnh HCL |
| Import kèm replacement | Có thuộc tính buộc tạo lại hoặc resource type/config không tương thích | Dừng; không apply cho đến khi hiểu rõ tác động |
| Import kèm destroy | Có cấu hình hoặc dependency tạo hành động phá hủy | Dừng và điều tra địa chỉ, lifecycle, state và module graph |
| Không thấy import action | Resource đã có trong state, import block không được nạp hoặc địa chỉ/ID không đúng | Kiểm tra backend, workspace, cấu hình và state hiện tại |
| Provider không đọc được đối tượng | Sai ID, account, region, quyền hoặc loại resource | Xác minh provider identity và import ID |

Không dùng `-target` hoặc bỏ qua phần diff để che giấu các hành động không mong muốn. Nếu cấu hình chưa mô tả đúng resource, điều chỉnh HCL và tạo plan mới để review lại.

## Sau khi import: ai chịu trách nhiệm điều gì?

Khi Terraform đã trở thành owner, cần chuyển giao cả quy trình vận hành chứ không chỉ state binding.

| Trách nhiệm | Việc cần hoàn tất |
|---|---|
| Cấu hình | HCL mô tả đầy đủ các thuộc tính Terraform được giao quản lý |
| State | Resource address, backend, workspace và locking đúng môi trường |
| Quyền | Credential và IAM policy cho phép đúng nhóm/pipeline thực hiện thay đổi |
| Pipeline | Job cũ đã dừng ghi; pipeline Terraform có plan review và approval |
| Monitoring | Cảnh báo và dashboard phản ánh owner mới, nhưng lịch sử cũ vẫn được lưu |
| Backup/retention | Chính sách dữ liệu, snapshot, versioning và khôi phục được duy trì |
| Incident response | Runbook chỉ rõ cách kiểm tra state, plan, drift và rollback |
| Audit | Ghi nhận thời điểm, người phê duyệt, công cụ nguồn, ID và kết quả cutover |

Chuyển ownership cần được xác nhận với các nhóm liên quan. Một resource có thể được import thành công nhưng chưa được bàn giao vận hành nếu pipeline cũ, cảnh báo hoặc quyền thay đổi vẫn chưa cập nhật.

## Xử lý dependency và tài nguyên liên quan

Một resource có thể phụ thuộc vào những tài nguyên vẫn do công cụ cũ quản lý. Ví dụ, Terraform quản lý instance nhưng subnet và security group vẫn thuộc network stack. Trong trường hợp này, Terraform consumer có thể nhận ID từ output hoặc data source; không cần import toàn bộ dependency chain.

Ngược lại, nếu resource được import có các resource con hoặc cấu hình liên quan do công cụ cũ quản lý, cần xác định ai sẽ quản lý từng phần. Với một số dịch vụ, provider biểu diễn cấu hình con bằng resource riêng; nếu import parent mà bỏ qua child resources, plan có thể đề xuất xóa hoặc thay đổi cấu hình liên quan. Inventory và plan review phải bao gồm các thành phần phụ thuộc, không chỉ đối tượng chính.

Nếu chuyển nhiều resource có dependency, nhập theo nhóm có thứ tự và giữ các ID tham chiếu rõ ràng. Đừng để Terraform tạo mới dependency mà công cụ cũ vẫn quản lý, hoặc để công cụ cũ xóa dependency sau khi Terraform đã nhận resource phụ thuộc.

## Rollback khi bàn giao không thành công

Rollback phải khôi phục quyền sở hữu mà không vô tình xóa tài nguyên thật hoặc tạo hai owner cùng ghi.

Một quy trình rollback có kiểm soát:

1. Dừng pipeline Terraform và pipeline của công cụ nguồn.
2. Xác định Terraform đã import hay đã apply thay đổi thuộc tính nào lên resource.
3. Kiểm tra state, plan, log provider và trạng thái thực tế của đối tượng.
4. Nếu Terraform chỉ mới import và chưa thay đổi resource, có thể loại binding khỏi state bằng quy trình `terraform state rm` đã review; lệnh này không xóa đối tượng thật. Không chạy nếu chưa xác minh địa chỉ và state.
5. Nếu Terraform đã apply thay đổi, đánh giá từng thay đổi và khôi phục trạng thái phù hợp trước khi trao lại quyền cho công cụ cũ.
6. Khôi phục cấu hình/ownership ở công cụ nguồn theo cơ chế import/adopt hoặc attach được hỗ trợ; không bật lại pipeline cũ khi nó chưa nhận diện đúng tài nguyên hiện tại.
7. Chạy plan ở cả hai phía theo cách chỉ đọc/review để xác nhận công cụ nguồn là owner duy nhất và Terraform không còn đề xuất quản lý đối tượng đó.
8. Ghi lại nguyên nhân, thời điểm, state backup và hành động khôi phục.

`terraform state rm` chỉ xóa binding khỏi Terraform state, không xóa resource trên nền tảng. Nếu resource block vẫn còn trong HCL, plan tiếp theo có thể đề xuất tạo một resource mới. Vì vậy, cần phối hợp loại bỏ hoặc điều chỉnh cấu hình Terraform và dừng import block trước khi trả quyền quản lý. Không dùng `terraform destroy` để rollback một lần import nếu mục tiêu là giữ nguyên tài nguyên.

## Bảo vệ state và thông tin bàn giao

State có thể chứa giá trị nhạy cảm mà provider đọc được từ tài nguyên. Trong quá trình import và bàn giao:

- Sao lưu state trước khi thay đổi binding.
- Bảo vệ backend bằng mã hóa, IAM và state locking theo khả năng dịch vụ.
- Không commit state, plan file hoặc credential vào repository.
- Giới hạn quyền đọc state cho nhóm thực sự cần thiết.
- Không gửi ID nhạy cảm, output state hoặc thông tin xác thực qua kênh công khai.
- Lưu inventory, owner cũ/mới, import ID, resource address, backend/workspace và phê duyệt trong hệ thống audit phù hợp.
- Giữ lịch sử cấu hình và runbook của công cụ cũ theo chính sách tổ chức.

Import không làm cho state trở thành dữ liệu ít nhạy cảm hơn. Việc chuyển quyền quản lý phải đi kèm chuyển quyền truy cập và quy trình bảo vệ state.

## Quy trình cutover mẫu

Một trình tự thực hành có thể dùng cho mỗi nhóm resource:

1. **Inventory:** xác định remote object, provider type, import ID, account/region và dependency.
2. **Ownership review:** xác nhận owner hiện tại, owner mới, quyền ghi và hệ thống nào sẽ ngừng reconcile.
3. **Scope:** quyết định resource nào import, resource nào tiếp tục thuộc công cụ cũ và resource nào chỉ cần data source/output.
4. **Backup:** sao lưu state nguồn nếu có, cấu hình công cụ cũ và metadata cần cho audit.
5. **Freeze:** tạm dừng pipeline/job có thể ghi vào resource trong cửa sổ cutover.
6. **Relinquish:** dùng cơ chế retain/detach của công cụ cũ để giữ nguyên tài nguyên và ngừng quản lý nó.
7. **Prepare Terraform:** xác minh backend/workspace/provider, khai báo resource block và import ID.
8. **Plan import:** dùng import block hoặc CLI theo quy trình; review mọi hành động đi kèm.
9. **Apply:** chỉ apply saved plan đã được phê duyệt khi không có replacement/destroy ngoài mục tiêu.
10. **Verify:** kiểm tra state show, cloud object, thuộc tính quan trọng và plan tiếp theo.
11. **Transfer operations:** chuyển pipeline, monitoring, backup, runbook và quyền phê duyệt sang owner mới.
12. **Close:** ghi nhận cutover, giữ lịch sử công cụ cũ và xác nhận chỉ một hệ thống còn quyền ghi.

## Những lỗi thường gặp

**Import nhưng không tắt công cụ cũ.** Công cụ cũ tiếp tục reconcile và có thể ghi đè Terraform. Phải chuyển ownership và dừng mọi pipeline/controller ghi lên cùng resource.

**Xóa resource khỏi template cũ mà không có retain policy.** Công cụ cũ có thể xóa đối tượng thật khi cập nhật stack. Kiểm tra deletion/retention behavior và dùng cơ chế relinquish phù hợp trước cutover.

**Import chỉ vì Terraform cần đọc một ID.** Nếu Terraform không chịu trách nhiệm vòng đời resource, dùng data source hoặc output. Import không phải cơ chế discovery.

**Nhiều state cùng import một đối tượng.** Điều này tạo nhiều binding độc lập cho cùng remote object và có thể gây xung đột. Chỉ duy trì một state quản lý chính.

**Cho rằng import tự sinh HCL.** Import liên kết đối tượng với địa chỉ state; người vận hành vẫn phải khai báo resource block và kiểm tra các thuộc tính.

**Apply ngay sau import mà không đọc plan.** Plan có thể kèm update, replacement hoặc destroy do HCL khác trạng thái thật. Review toàn bộ hành động trước apply.

**Import sai account, region hoặc workspace.** Terraform có thể đọc nhầm đối tượng hoặc ghi binding vào state không đúng môi trường. Xác minh provider identity, backend và workspace trước khi import.

**Dùng destroy để bỏ một lần import.** Destroy sẽ xóa tài nguyên thật nếu provider thực hiện thành công. Nếu chỉ cần bỏ binding, dùng quy trình state rm có kiểm soát và điều chỉnh HCL tương ứng.

## Checklist hoàn tất chuyển ownership

| Hạng mục | Điều kiện đạt |
|---|---|
| Inventory | Đã biết resource type, import ID, account/region và dependency |
| Owner cũ | Đã xác định công cụ, stack, pipeline và nhóm chịu trách nhiệm |
| Owner mới | Đã chỉ định root module, backend, workspace và người phê duyệt |
| Ranh giới | Không có hai hệ thống cùng reconcile một remote object |
| Retention | Công cụ cũ relinquish resource mà không xóa đối tượng thật |
| HCL | Resource block phản ánh thuộc tính đã được thống nhất |
| Import | Địa chỉ và ID đúng; chỉ có một binding quản lý chính |
| Plan | Không có replacement/destroy ngoài mục tiêu; mọi diff được giải thích |
| State | `state show` và backend/workspace xác nhận đúng đối tượng |
| Vận hành | Pipeline, monitoring, backup và runbook đã chuyển giao |
| Audit | Có backup, phê duyệt, lịch sử và kết quả cutover |

## Kết luận

Khi nhập tài nguyên đang do công cụ khác quản lý, việc quan trọng nhất là xác định ai sẽ chịu trách nhiệm thay đổi và vòng đời sau cutover. Terraform import chỉ tạo binding giữa remote object và resource address trong state; nó không tự tắt công cụ cũ hoặc chuyển quyền sở hữu. Nếu Terraform chỉ cần đọc dữ liệu, hãy dùng data source hoặc output. Nếu cần nhận quản lý, hãy inventory dependency, xác minh backend/provider, phối hợp freeze và relinquish tài nguyên ở công cụ nguồn mà vẫn giữ đối tượng thật, rồi import và review plan. Sau khi xác minh state và tài nguyên, chuyển pipeline, quyền, monitoring và runbook sang Terraform để duy trì một owner ghi duy nhất. Quy trình này giúp tránh dual management, xung đột cấu hình và việc xóa nhầm hạ tầng trong quá trình bàn giao.
