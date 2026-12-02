# Loại bỏ cơ chế quản lý cũ sau khi xác minh bàn giao

Khi đưa một hệ thống hiện hữu vào quản lý bằng Infrastructure as Code (IaC), tổ chức thường phải chuyển quyền quản lý từ một cơ chế cũ: thao tác thủ công trên cloud console, script tự viết, pipeline cũ, công cụ cấu hình, CloudFormation, ARM/Bicep, hoặc một state Terraform khác. Bước chuyển giao không kết thúc khi mã IaC mới đã được viết hoặc một lệnh import chạy thành công. Cần xác minh hệ thống mới đã nhận đúng tài nguyên, mô tả đúng cấu hình thực tế, vận hành ổn định và có thể chịu trách nhiệm cho các thay đổi tiếp theo.

Chỉ sau khi xác minh bàn giao mới nên loại bỏ cơ chế quản lý cũ. Nếu tắt công cụ cũ quá sớm, nhóm có thể mất khả năng khôi phục hoặc bỏ sót tài nguyên. Nếu để cả hai hệ thống tiếp tục apply, chúng có thể ghi đè cấu hình của nhau. Nếu xóa stack hoặc state cũ mà không kiểm tra hành vi xóa tài nguyên, việc “dọn dẹp” có thể làm mất hạ tầng hoặc dữ liệu đang phục vụ người dùng.

Mục tiêu của quy trình là chuyển quyền sở hữu quản lý một cách có kiểm soát: xác định tài nguyên và chủ sở hữu hiện tại, đóng băng thay đổi, tiếp nhận tài nguyên vào state mới, đối chiếu cấu hình, kiểm thử vận hành, chuyển quyền thực thi, rồi ngừng cơ chế cũ theo cách không phá hủy tài nguyên.

## Phân biệt loại bỏ cơ chế quản lý với xóa tài nguyên

Đây là khác biệt quan trọng nhất trong quá trình bàn giao.

| Hành động | Ý nghĩa | Tác động mong muốn |
| --- | --- | --- |
| Ngừng pipeline cũ | Không cho workflow cũ tiếp tục triển khai | Dừng thay đổi từ hệ thống cũ |
| Gỡ quyền hoặc credential cũ | Thu hồi danh tính dùng bởi công cụ cũ | Ngăn công cụ cũ tiếp tục sửa tài nguyên |
| Bỏ resource khỏi state cũ | Hệ thống cũ không còn tuyên bố quản lý resource đó | Giữ nguyên resource trên cloud |
| Import vào state IaC mới | Tạo liên kết giữa địa chỉ resource trong mã mới và đối tượng thật | Hệ thống mới nhận trách nhiệm quản lý |
| Xóa cấu hình hoặc controller cũ | Loại bỏ mã và cơ chế triển khai không còn sử dụng | Giảm nhầm lẫn và quyền dư thừa |
| Destroy/delete resource | Xóa đối tượng hạ tầng thật | Chỉ thực hiện khi có yêu cầu xóa tài nguyên riêng biệt |

Loại bỏ cơ chế quản lý cũ thường có nghĩa là dừng pipeline, thu hồi quyền và để hệ thống cũ ngừng quản lý tài nguyên. Nó không mặc nhiên có nghĩa xóa VM, database, network, bucket hoặc stack chứa các tài nguyên đó.

Ví dụ, `terraform state rm` xóa một binding khỏi state hiện tại nhưng không gọi provider để xóa resource thật. Ngược lại, `terraform destroy` được thiết kế để hủy tài nguyên do cấu hình/state quản lý. Hai hành động có mục đích hoàn toàn khác nhau.

Với công cụ quản lý khác, phải kiểm tra chính xác ngữ nghĩa của thao tác detach, forget, retain, remove hoặc delete. Một số công cụ xóa đối tượng quản lý đồng thời xóa cả tài nguyên con; không suy luận hành vi chỉ từ tên nút hoặc lệnh.

## Những rủi ro khi chuyển giao không đầy đủ

### Hai hệ thống cùng quản lý một tài nguyên

Nếu công cụ cũ và IaC mới cùng có quyền apply trên một resource, chúng có thể liên tục đảo cấu hình. Ví dụ, pipeline cũ đặt số replica là 3 trong khi mã IaC mới đặt là 5. Mỗi lần chạy có thể thay đổi qua lại, tạo drift và làm khó xác định cấu hình có thẩm quyền.

Rủi ro này còn xuất hiện khi có autoscaler, operator Kubernetes, service controller hoặc script định kỳ. Không phải mọi bộ điều khiển đều có thể tắt; cần xác định hệ thống nào sở hữu từng thuộc tính. Có thể IaC quản lý cấu hình nền, còn controller runtime quản lý replica count hoặc trạng thái động.

### Import nhầm resource hoặc sai phạm vi

Một resource ID có thể tồn tại ở nhiều account, region hoặc project. Import vào sai backend, workspace hoặc địa chỉ Terraform có thể khiến plan sau đó thay đổi nhầm tài nguyên. Cần xác minh account/project/subscription, region, resource ID, state key và địa chỉ resource trước khi import.

### Mã mới không phản ánh cấu hình hiện tại

Import chỉ tạo liên kết state; nó không tự viết đầy đủ cấu hình mong muốn. Nếu HCL khai báo khác thực tế, plan sau import có thể đề xuất cập nhật, thay thế hoặc xóa tài nguyên. Áp dụng plan đó trước khi hiểu khác biệt có thể gây gián đoạn hoặc mất dữ liệu.

### Mất dấu vết vận hành

Nếu tắt log, pipeline và kho cấu hình cũ trước khi lưu lại lịch sử thay đổi, nhóm có thể mất bằng chứng về ai đã tạo resource, vì sao có cấu hình đặc biệt hoặc cách khôi phục trước đây. Cần lưu hồ sơ bàn giao và giữ cấu hình cũ ở chế độ chỉ đọc trong thời hạn phù hợp.

## Xác định phạm vi và chủ sở hữu hiện tại

Trước khi thay đổi, lập danh sách resource thuộc phạm vi bàn giao. Không nên bắt đầu bằng cách import toàn bộ account hoặc project nếu chưa xác định resource nào thuộc ứng dụng và ai đang vận hành.

### Tạo inventory tài nguyên

Với từng resource, ghi nhận tối thiểu:

| Trường | Nội dung cần ghi |
| --- | --- |
| Resource ID | ID/ARN/resource name chính xác từ nền tảng |
| Loại tài nguyên | Network, VM, database, storage, IAM, load balancer... |
| Account/project/region | Phạm vi chứa resource |
| Chủ sở hữu nghiệp vụ | Service, team và người chịu trách nhiệm |
| Cơ chế quản lý hiện tại | Console, script, pipeline, stack, controller hoặc state cũ |
| Địa chỉ cũ | Stack logical ID, Terraform address hoặc định danh trong công cụ cũ |
| Địa chỉ IaC mới | Resource address/module sẽ quản lý sau bàn giao |
| Trạng thái dữ liệu | Stateful/stateless, backup, retention và phụ thuộc |
| Trạng thái thay đổi | Có thay đổi đang chạy hoặc đang chờ không |
| Quyết định | Import, giữ ngoài IaC, thay thế có kế hoạch hoặc ngừng riêng |

Inventory nên lấy từ nhiều nguồn: API/cloud inventory, state cũ, cấu hình cũ, tag, CMDB hoặc danh sách dịch vụ. Các nguồn có thể không đồng nhất. Cần đánh dấu nguồn và thời điểm thu thập để tránh coi dữ liệu cũ là hiện trạng.

### Xác định ranh giới sở hữu

Một tài nguyên có thể được chia sẻ giữa nhiều ứng dụng. Ví dụ, một VPC hoặc cluster có thể được quản lý bởi platform team, trong khi các workload bên trong thuộc nhóm ứng dụng. Không import tài nguyên dùng chung vào state của một ứng dụng nếu điều đó làm sai ranh giới trách nhiệm.

Chia phạm vi thành các nhóm:

- Resource được chuyển hoàn toàn sang IaC mới.
- Resource tiếp tục do hệ thống chuyên biệt quản lý.
- Resource dùng chung cần một state/module do nhóm nền tảng sở hữu.
- Resource sẽ được thay thế hoặc loại bỏ theo dự án riêng.
- Resource chưa rõ chủ sở hữu, cần làm rõ trước khi bàn giao.

Không ép mọi đối tượng vào Terraform chỉ để đạt tỷ lệ quản lý cao. Một số tài nguyên được quản lý tốt hơn bởi dịch vụ chuyên dụng hoặc controller có vòng đời riêng.

## Chuẩn bị trước khi tiếp nhận

### Lưu lại trạng thái và bằng chứng cũ

Trước khi đóng băng hoặc thay đổi cơ chế cũ, lưu lại:

- Export cấu hình hoặc template hiện tại.
- State cũ và backup state nếu công cụ có state.
- Danh sách resource ID và thuộc tính quan trọng.
- Phiên bản công cụ, plugin, provider và module đang dùng.
- Pipeline definition, lịch chạy và trigger tự động.
- Log triển khai, lịch sử thay đổi và các ngoại lệ đã phê duyệt.
- Backup/snapshot và hướng dẫn phục hồi cho resource stateful.
- Danh tính, role và credential được công cụ cũ sử dụng.

Các bản export và state có thể chứa secret hoặc thông tin nội bộ. Lưu trong kho có mã hóa, quyền truy cập giới hạn và thời hạn lưu rõ ràng. Không đưa bản sao state hoặc secret vào repository IaC mới.

### Kiểm tra khả năng phục hồi

Với database, volume, object storage và tài nguyên quan trọng, xác minh backup gần nhất, thời hạn retention, khóa giải mã và quy trình restore. Nếu chưa từng thử restore, ghi nhận đây là rủi ro trước khi bàn giao. Không coi snapshot tồn tại là bằng chứng đủ rằng dữ liệu có thể phục hồi.

### Xác định thay đổi đang diễn ra

Kiểm tra có pipeline, scheduled job, autoscaling policy, operator hoặc script nào đang cập nhật resource trong lúc bàn giao hay không. Xác định những thay đổi nào là mong đợi và những thay đổi nào phải tạm dừng.

Với hệ thống có thay đổi liên tục, chọn cửa sổ bảo trì hoặc cơ chế freeze. Nếu không thể đóng băng toàn bộ, phải xác định rõ các thuộc tính do từng controller sở hữu và cách đồng bộ baseline tại thời điểm chuyển.

## Đóng băng và chuyển quyền thay đổi

Trước khi import, ngăn hệ thống cũ tiếp tục tạo ra thay đổi ngoài dự kiến.

Một quy trình freeze có thể gồm:

1. Thông báo thời gian chuyển giao và người chịu trách nhiệm.
2. Dừng lịch chạy tự động của pipeline cũ.
3. Chặn thao tác apply từ nhóm hoặc service account cũ.
4. Giữ quyền đọc và audit trong thời gian cần đối chiếu.
5. Xác nhận không còn job hoặc deployment đang chạy.
6. Thu thập baseline cuối cùng từ API và công cụ cũ.
7. Ghi timestamp, resource ID và trạng thái freeze.

Không nhất thiết thu hồi ngay mọi quyền đọc. Trong giai đoạn đối chiếu, nhóm tiếp nhận có thể cần quyền đọc cấu hình hoặc log cũ. Tuy nhiên, quyền ghi cần được khóa để tránh hai hệ thống cùng điều khiển resource.

### Trường hợp không thể dừng controller cũ

Một số controller liên tục reconcile trạng thái, chẳng hạn Kubernetes operator hoặc autoscaler. Thay vì tắt bừa bãi, cần phân tích ownership theo trường/thuộc tính và thiết kế ranh giới:

- IaC quản lý cluster, node pool hoặc cấu hình nền.
- Operator quản lý custom resource và trạng thái ứng dụng.
- Autoscaler điều chỉnh số replica trong giới hạn đã khai báo.
- Hệ thống secrets controller đồng bộ secret theo policy riêng.

Không để IaC liên tục ghi đè một thuộc tính mà controller khác có quyền điều chỉnh. Dùng cơ chế ignore hoặc ownership được hỗ trợ khi có lý do rõ ràng, nhưng ghi lại vì sao thuộc tính đó nằm ngoài quyền quản lý của IaC.

## Tiếp nhận tài nguyên vào Terraform state

### Import không tự tạo cấu hình hoàn chỉnh

Terraform import liên kết một resource address trong cấu hình với ID của đối tượng đã tồn tại. Import không tạo resource mới và không tự đồng bộ toàn bộ cấu hình mong muốn. Sau import, cần khai báo resource block phù hợp và chạy plan để so sánh.

Ví dụ một resource hiện hữu cần được quản lý:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"
}
```

Có thể dùng import block:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-prod-logs"
}
```

Sau đó chạy:

```bash
terraform init
terraform plan
```

Plan sẽ hiển thị hành động import và các khác biệt giữa cấu hình với đối tượng thực tế. Sau khi review, apply import plan để ghi binding vào state. Cú pháp ID import phụ thuộc resource và provider; phải kiểm tra tài liệu của đúng resource type và phiên bản provider.

### Dùng CLI import khi phù hợp

Lệnh CLI có dạng tổng quát:

```bash
terraform import aws_s3_bucket.logs company-prod-logs
```

CLI import cập nhật state để ghi nhận resource tại địa chỉ chỉ định; nó không tự tạo resource block đầy đủ trong HCL và không thay thế bước plan/review tiếp theo. Sau import, chạy `terraform plan` để xem cấu hình có khớp hiện trạng hay không.

Không chạy import trước khi xác nhận backend, workspace, account và region. Một địa chỉ Terraform chỉ nên được quản lý bởi một state có thẩm quyền. Import cùng một remote object vào nhiều state có thể tạo xung đột và hành vi khó dự đoán.

### Import theo lô cần chia nhỏ

Với hệ thống lớn, không nên import hàng trăm resource cùng lúc mà không kiểm tra. Chia theo nhóm phụ thuộc hoặc service:

1. Network và nền tảng dùng chung.
2. IAM role/policy và danh tính workload.
3. Storage, database và backup.
4. Compute, load balancer và application resources.
5. Monitoring, logging và tài nguyên phụ trợ.

Thứ tự cụ thể tùy dependency graph. Sau mỗi nhóm, xác nhận state, plan và vận hành trước khi chuyển sang nhóm tiếp theo. Ghi lại resource ID, Terraform address và import result để có thể tiếp tục hoặc dừng an toàn.

### Tránh nhầm import với migration state

Import dùng khi state mới chưa có binding tới resource hiện hữu. Migration state/backend là việc chuyển dữ liệu state đã tồn tại sang backend hoặc vị trí mới. Hai thao tác có mục đích khác nhau.

Nếu chỉ chuyển backend cho cùng một state, Terraform có cơ chế migrate state khi khởi tạo backend mới theo quy trình phù hợp. Không cần import lại từng resource nếu binding trong state đã đầy đủ. Ngược lại, nếu chuyển từ một công cụ không dùng Terraform state, thường cần import resource hoặc dùng cơ chế tiếp nhận tương đương.

## Đối chiếu cấu hình sau import

### Đạt trạng thái plan ổn định

Sau khi import, chạy plan và phân tích từng thay đổi. Mục tiêu ban đầu thường là plan không đề xuất thay đổi ngoài dự kiến. Một plan rỗng hoặc không có hành động thay đổi cho nhóm resource đã bàn giao là bằng chứng hữu ích, nhưng cần hiểu phạm vi và các thuộc tính không được provider đọc.

Nếu plan đề xuất update, replace hoặc destroy, không apply chỉ để “làm cho sạch”. Tìm nguyên nhân:

- HCL không khớp cấu hình thật.
- Provider version hoặc schema khác với công cụ cũ.
- Giá trị default hoặc computed attribute được diễn giải khác.
- Một thuộc tính thay đổi ngoài Terraform trong lúc import.
- Resource được import sai ID hoặc sai account/region.
- Có controller khác đang quản lý một phần thuộc tính.
- Cấu hình cũ có giá trị đặc biệt chưa được ghi lại.

Điều chỉnh HCL hoặc ranh giới ownership, sau đó chạy plan lại. Với khác biệt cần thay đổi thật, tạo change request riêng, đánh giá tác động và phê duyệt trước khi apply.

### Kiểm tra dependency và reference

Resource hiện hữu có thể được tham chiếu bởi hệ thống khác qua ID, DNS, endpoint, ARN hoặc IP tĩnh. Sau import, kiểm tra output và data source để tránh vô tình thay đổi các giá trị mà workload đang phụ thuộc.

Không đổi tên hoặc thay thế resource chỉ để chuẩn hóa cấu trúc trong cùng thời điểm chuyển quyền. Có thể tách refactor địa chỉ Terraform, `moved` block hoặc đổi tên thành một thay đổi riêng sau khi bàn giao ổn định.

### Kiểm tra drift trước khi chuyển quyền

So sánh:

- Cấu hình khai báo trong IaC.
- Terraform state sau import.
- Cấu hình thực tế đọc từ cloud API.
- Baseline/export từ công cụ cũ.
- Các thuộc tính động do controller hoặc dịch vụ tự quản lý.

Nếu các nguồn không khớp, ghi nhận khác biệt và quyết định nguồn nào là thẩm quyền cho từng thuộc tính. Không mặc định state cũ hoặc mã mới đều đúng hoàn toàn.

## Xác minh vận hành trước khi ngừng cơ chế cũ

Một lần import thành công chỉ chứng minh Terraform đã ghi nhận resource theo ID. Nó không chứng minh hệ thống mới có thể vận hành và phục hồi toàn bộ workload.

### Kiểm tra hạ tầng và ứng dụng

Tối thiểu cần xác minh:

- Resource ID, account/project, region và tag khớp inventory.
- Network route, security group, DNS và kết nối dịch vụ hoạt động.
- IAM role và workload identity có quyền đúng phạm vi.
- Database, storage và volume vẫn truy cập được.
- Backup, snapshot, retention và logging còn hoạt động.
- Health check, latency, error rate và metric không suy giảm bất thường.
- Các job định kỳ, autoscaling và controller liên quan vẫn hoạt động đúng.

### Kiểm tra quyền quản lý mới

Xác nhận pipeline IaC mới có thể:

- Đọc đúng backend và state.
- Chạy plan với provider/module đã ghim.
- Tạo báo cáo và lưu artifact theo chính sách.
- Chỉ assume role của môi trường được phép.
- Apply một thay đổi thử nghiệm nhỏ, có thể đảo ngược, nếu quy trình cho phép.
- Ghi audit event và deployment metadata.

Không cần tạo một thay đổi thật trên production chỉ để chứng minh pipeline chạy được. Có thể xác minh bằng plan, policy, sandbox hoặc thay đổi có rủi ro thấp được phê duyệt. Nếu phải thực hiện canary, cần chọn tài nguyên và tiêu chí thành công cụ thể.

### Tiêu chí hoàn tất bàn giao

Trước khi loại bỏ cơ chế cũ, cần có bằng chứng rằng:

1. Tất cả resource trong phạm vi đã được phân loại và có chủ sở hữu.
2. Resource cần chuyển đã được import hoặc tiếp nhận theo phương thức được duyệt.
3. State mới được lưu ở backend đúng, có lock, backup và quyền truy cập phù hợp.
4. Plan không có thay đổi ngoài dự kiến sau khi đối chiếu cấu hình.
5. Ứng dụng và phụ thuộc vận hành đã qua kiểm tra.
6. Pipeline mới có thể plan và được phép apply theo quy trình.
7. Không còn job cũ có thể apply vào cùng resource.
8. Audit, backup, runbook và hồ sơ bàn giao đã được lưu.
9. Chủ sở hữu dịch vụ và người vận hành chấp nhận bàn giao.

## Loại bỏ cơ chế cũ theo từng loại công cụ

Không có một lệnh chung an toàn cho mọi công cụ cũ. Cần xác định cơ chế cụ thể và kiểm tra hành vi trước khi xóa.

### Pipeline hoặc script tự viết

- Dừng lịch chạy và trigger webhook.
- Tắt quyền ghi của service account cũ.
- Kiểm tra không còn job đang chạy hoặc retry.
- Lưu script, tham số, lịch sử chạy và runbook ở kho lưu trữ chỉ đọc.
- Xóa credential khỏi secret store sau khi xác nhận không còn hệ thống nào dùng.
- Xóa hoặc archive pipeline theo quy trình quản lý mã nguồn.

Chỉ xóa script sau khi xác minh không có job khác gọi nó. Một script cũ có thể còn được dùng bởi quy trình backup, bootstrap hoặc ứng phó sự cố.

### Terraform state cũ

Nếu chuyển resource giữa hai Terraform state, phải đảm bảo không có hai state cùng quản lý một remote object.

Một cách chuyển giao có kiểm soát ở mức khái niệm:

1. Freeze apply ở cả pipeline cũ và mới.
2. Backup state cũ và mới; xác nhận backend và workspace.
3. Import resource vào state mới và xác minh plan.
4. Xác nhận state mới quản lý đúng ID và cấu hình.
5. Loại bỏ binding khỏi state cũ bằng quy trình đã review, chẳng hạn `terraform state rm` cho từng address nếu phù hợp.
6. Chạy plan ở state cũ để xác nhận nó không còn đề xuất quản lý/xóa resource đã bàn giao.
7. Chỉ mở quyền apply cho pipeline mới sau khi xác nhận không còn writer cũ.

`terraform state rm ADDRESS` chỉ xóa binding khỏi state hiện tại và không xóa resource thật. Tuy nhiên, nếu state cũ vẫn có cấu hình khai báo resource đó, plan sau đó có thể đề xuất tạo resource mới cùng địa chỉ. Vì vậy cần xử lý cấu hình cũ và pipeline cũ đồng bộ, không chỉ chạy `state rm` rồi để workflow cũ tiếp tục.

Không xóa toàn bộ state cũ hoặc backend ngay sau khi import. Giữ backup và hồ sơ cần thiết theo retention; thu hồi quyền ghi trước, rồi mới quyết định archive hoặc xóa backend khi đã xác minh các resource khác không còn phụ thuộc.

### CloudFormation stack

CloudFormation stack có thể quản lý nhiều resource. Xóa stack có thể xóa các resource thuộc stack tùy chính sách deletion và retain của từng resource. Trước khi ngừng stack:

- Xác định resource nào đã được chuyển sang IaC mới.
- Kiểm tra `DeletionPolicy` và `UpdateReplacePolicy` cho resource quan trọng.
- Xem xét retain hoặc resource import/detach theo khả năng dịch vụ.
- Kiểm tra nested stack, dependency và custom resource.
- Thử nghiệm quy trình trên môi trường không production nếu có thể.
- Xác minh thao tác bỏ quản lý không xóa resource thật.

Không xóa stack chỉ vì Terraform đã import được một số resource của stack. Stack có thể còn quản lý resource chưa chuyển hoặc có custom resource thực hiện hành động khi xóa.

### Ansible, Puppet, Chef hoặc configuration controller

Các công cụ quản lý cấu hình có thể liên tục áp dụng desired state lên hệ điều hành hoặc dịch vụ. Cần phân biệt resource cloud do Terraform quản lý với cấu hình bên trong máy do công cụ cấu hình quản lý.

Nếu chuyển cả hai lớp sang một hệ thống mới, xác định thuộc tính và file cấu hình nào được chuyển, thứ tự áp dụng, cách tránh hai agent ghi cùng file và cách phục hồi. Có thể giữ công cụ cấu hình cho hệ điều hành trong khi Terraform quản lý hạ tầng cloud; không cần loại bỏ công cụ cũ nếu nó vẫn có vai trò rõ ràng và không xung đột.

### Kubernetes controller và operator

Một controller có thể liên tục reconcile resource. Xóa controller hoặc CRD có thể ảnh hưởng tới custom resource và workload. Trước khi gỡ:

- Xác định CRD và custom resource còn được dùng.
- Kiểm tra finalizer và hành vi cleanup.
- Xác định controller nào sở hữu từng field.
- Kiểm tra replica, service endpoint, volume và secret.
- Chuyển ownership theo hướng dẫn của operator.
- Chỉ xóa controller/CRD khi không còn resource phụ thuộc.

Không gỡ operator chỉ vì manifest đã được chuyển vào Git. GitOps hoặc IaC mới cần chứng minh có thể quản lý đúng loại resource và không tạo vòng lặp reconcile.

## Tránh hai hệ thống cùng apply trong giai đoạn chuyển tiếp

Giai đoạn chuyển tiếp là lúc rủi ro cao nhất vì ownership có thể chưa rõ. Nên duy trì một ma trận quyền:

| Giai đoạn | Hệ thống cũ | IaC mới | Quy tắc |
| --- | --- | --- | --- |
| Khảo sát | Đọc/ghi theo vận hành hiện tại | Chỉ đọc hoặc chạy thử ngoài phạm vi production | Không import hoặc thay đổi khi chưa có inventory |
| Freeze | Không apply; giữ quyền đọc/audit | Chuẩn bị cấu hình và backend | Chốt baseline và đóng băng thay đổi |
| Import | Không apply | Ghi state/import theo lô | Một writer được chỉ định; không có hai apply |
| Xác minh | Read-only | Plan/read/verify | Không apply thay đổi ngoài kế hoạch |
| Cutover | Quyền ghi bị thu hồi | Nhận quyền triển khai | Xác nhận state và owner mới trước khi mở apply |
| Sau bàn giao | Archive/read-only hoặc decommission | Quản lý chính thức | Theo dõi drift và audit |

Nếu phát hiện pipeline cũ vẫn có thể apply, chưa hoàn tất cutover. Tắt schedule nhưng giữ manual trigger có thể vẫn chưa đủ; cần kiểm tra quyền IAM, webhook, token và runner.

## Kế hoạch rollback trong quá trình bàn giao

Rollback không phải lúc nào cũng là bật lại công cụ cũ. Sau khi state mới đã nhận ownership, chạy lại pipeline cũ có thể tạo hai writer hoặc áp dụng cấu hình cũ lên resource mới.

Trước cutover, thống nhất điểm dừng và phương án:

- Nếu import chưa hoàn tất, giữ hệ thống cũ làm owner và dừng quy trình mới.
- Nếu import hoàn tất nhưng chưa chuyển quyền apply, giữ cả hai pipeline ở chế độ không ghi; sửa cấu hình/state mới rồi xác minh lại.
- Nếu IaC mới đã apply thay đổi, đánh giá trạng thái thực tế trước khi khôi phục ownership. Có thể cần roll-forward hoặc import ngược thay vì bật pipeline cũ ngay.
- Nếu có dữ liệu bị ảnh hưởng, phục hồi từ backup/snapshot theo runbook riêng; đổi state không khôi phục dữ liệu.

Mọi rollback ownership cần ghi rõ state nào là nguồn có thẩm quyền, ai có quyền apply và thời điểm chuyển. Không để hai nhóm tự ý khôi phục quyền ghi song song.

## Ví dụ quy trình bàn giao một S3 bucket hiện hữu

Giả sử bucket log production đang được tạo bởi một script cũ và cần chuyển sang Terraform.

### 1. Khảo sát

Thu thập bucket name, region, encryption, versioning, public access block, lifecycle, replication, bucket policy, access logging, object lock và tag. Xác định script/pipeline nào tạo hoặc cập nhật bucket.

### 2. Freeze

Dừng script cập nhật cấu hình bucket, giữ audit log và xác nhận không có job đang chạy. Các workload vẫn được phép ghi log theo policy ứng dụng; freeze chỉ áp dụng cho cơ chế thay đổi cấu hình.

### 3. Khai báo cấu hình khớp hiện trạng

Tạo resource block với các thuộc tính đã xác minh. Không thêm thay đổi bảo mật hoặc lifecycle ngoài phạm vi chỉ vì muốn chuẩn hóa trong cùng lần import.

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.existing_logs_bucket_name
}

import {
  to = aws_s3_bucket.logs
  id = var.existing_logs_bucket_name
}
```

Các tính năng bucket như versioning, encryption, lifecycle, policy và public access block thường được quản lý bởi resource riêng trong AWS provider. Cần khai báo đúng các resource tương ứng và tham chiếu bucket ID phù hợp theo phiên bản provider.

### 4. Import và review plan

Chạy init và plan, xác nhận import nhắm đúng bucket. Sau import, kiểm tra plan không đề xuất xóa bucket, tắt encryption, thay đổi lifecycle hoặc ghi đè policy ngoài dự kiến. Nếu có khác biệt, cập nhật cấu hình hoặc tách thay đổi thành change riêng.

### 5. Xác minh vận hành

Kiểm tra ứng dụng tiếp tục ghi/đọc log, lifecycle và retention hoạt động, encryption vẫn bật, public access vẫn bị chặn, audit log tiếp tục ghi nhận hoạt động. Kiểm tra state mới có đúng bucket ID.

### 6. Ngừng script cũ

Thu hồi quyền ghi bucket của identity cũ, archive script và pipeline definition, lưu runbook cũ ở chế độ chỉ đọc. Xác nhận không có scheduled job hoặc người vận hành khác còn dùng credential cũ. Bucket và object bên trong vẫn tồn tại.

Ví dụ này minh họa quy trình, không phải cấu hình đầy đủ cho mọi bucket. Bucket policy, Object Lock, replication và các tính năng đặc biệt cần được mô tả theo hiện trạng và yêu cầu bảo mật cụ thể.

## Hồ sơ bàn giao cần lưu

Một biên bản bàn giao nên ghi:

- Phạm vi resource và inventory trước/sau.
- Hệ thống cũ và mới, nhóm sở hữu và người phê duyệt.
- Thời gian freeze, baseline timestamp và cutover timestamp.
- Resource ID, địa chỉ cũ, địa chỉ IaC mới và backend/state key.
- Import result, plan summary và các khác biệt được chấp nhận.
- Bằng chứng kiểm tra ứng dụng, backup, logging và telemetry.
- Pipeline mới, role thực thi và approval policy.
- Bằng chứng pipeline cũ đã dừng và quyền ghi cũ đã thu hồi.
- Các resource còn ngoài phạm vi hoặc tiếp tục do controller khác quản lý.
- Runbook rollback, restore và người liên hệ khi có sự cố.
- Thời hạn lưu backup state, export cấu hình và log cũ.

Không đưa secret hoặc state đầy đủ vào biên bản. Dùng ID và link tới kho lưu trữ có kiểm soát để tham chiếu bằng chứng nhạy cảm.

## Checklist trước khi loại bỏ cơ chế quản lý cũ

- Đã có inventory đầy đủ và chủ sở hữu cho từng resource chưa?
- Đã xác định công cụ, pipeline, controller và state cũ đang quản lý từng đối tượng chưa?
- Đã lưu export cấu hình, state backup, log và runbook cũ chưa?
- Đã kiểm tra backup/restore cho resource stateful chưa?
- Đã đóng băng pipeline cũ và xác nhận không còn job chạy chưa?
- Đã xác minh account, project, region, resource ID, backend và workspace đích chưa?
- Resource đã được import hoặc tiếp nhận đúng một state có thẩm quyền chưa?
- Plan sau import có không còn thay đổi ngoài dự kiến không?
- Dependency, DNS, network, IAM, secret và ứng dụng đã được kiểm tra chưa?
- Backup, logging, audit, monitoring và alert tiếp tục hoạt động chưa?
- Pipeline mới có thể plan, lưu artifact và apply theo quyền được duyệt chưa?
- Có bằng chứng không còn identity hoặc automation cũ có quyền ghi không?
- Đã phân biệt thao tác detach/forget/state removal với destroy/delete chưa?
- Với stack/controller cũ, đã xác minh deletion policy, retain, finalizer và resource dependency chưa?
- Có rollback plan xác định rõ state và writer có thẩm quyền không?
- Chủ sở hữu dịch vụ đã chấp nhận bàn giao và hồ sơ đã được lưu chưa?

## Checklist sau bàn giao

- Theo dõi drift và plan định kỳ trong giai đoạn ổn định.
- Kiểm tra audit log để phát hiện thao tác từ identity cũ.
- Xác nhận tag, owner và deployment metadata trên resource.
- Rà soát quyền và thu hồi credential cũ không còn sử dụng.
- Giữ backup state và export cũ theo retention đã duyệt.
- Xác nhận pipeline cũ không còn schedule, webhook hoặc manual trigger.
- Cập nhật runbook, sơ đồ ownership và danh sách liên hệ vận hành.
- Ghi nhận ngoại lệ hoặc resource chưa được chuyển và kế hoạch xử lý.

Chỉ loại bỏ cơ chế quản lý cũ khi hệ thống IaC mới đã chứng minh được quyền sở hữu state, độ khớp cấu hình, khả năng triển khai và hoạt động của dịch vụ. Khi chuyển giao theo từng nhóm, chỉ duy trì một writer cho mỗi phạm vi tài nguyên và phân biệt rõ việc bỏ quản lý với việc xóa tài nguyên, tổ chức có thể ngừng công cụ cũ mà vẫn giữ hạ tầng và dữ liệu đang vận hành an toàn.
