# Mô phỏng drift và lựa chọn khôi phục hoặc chấp nhận thay đổi có giải trình

## 1. Mục tiêu của bài thực hành

Trong môi trường Terraform, cấu hình HCL mô tả trạng thái mong muốn, state lưu mapping giữa địa chỉ resource và đối tượng thật, còn cloud provider API phản ánh trạng thái đang chạy. Ba nguồn này có thể lệch nhau khi người vận hành thay đổi tài nguyên qua console, CLI, API hoặc một hệ thống tự động khác.

Sự khác biệt giữa trạng thái thật và trạng thái Terraform dự kiến được gọi là **configuration drift**. Drift không tự động đồng nghĩa với sự cố. Nó có thể là:

- Thay đổi trái quy trình cần được khôi phục.
- Thay đổi khẩn cấp đã được phê duyệt nhưng chưa cập nhật HCL.
- Thuộc tính do autoscaler hoặc controller khác quản lý.
- Thay đổi mặc định do cloud provider hoặc API.
- Sai lệch tạm thời do eventual consistency hoặc lỗi đọc trạng thái.
- Resource mới được tạo ngoài Terraform và chưa có owner rõ ràng.

Bài thực hành mô phỏng thay đổi ngoài Terraform, phát hiện drift bằng plan, xác minh nguyên nhân và chọn một trong các hướng: khôi phục theo cấu hình, chấp nhận thay đổi có giải trình, chuyển quyền sở hữu thuộc tính hoặc đưa resource mới vào quản lý.

Sau bài này, người học có thể:

- Phân biệt drift với thay đổi cấu hình có chủ đích.
- Đọc Terraform plan để xác định resource và thuộc tính bị lệch.
- Dùng refresh-only plan để xem thay đổi state mà không thay đổi hạ tầng.
- Đánh giá rủi ro trước khi apply.
- Cập nhật HCL khi chấp nhận thay đổi.
- Thiết kế ranh giới ownership khi controller khác quản lý thuộc tính.
- Ghi nhận bằng chứng, phê duyệt và quyết định remediation.
- Tránh dùng state operation để che giấu sai lệch.

## 2. Mô hình ba trạng thái

Để điều tra drift, cần hiểu ba trạng thái liên quan:

| Thành phần | Vai trò | Câu hỏi |
|---|---|---|
| HCL configuration | Trạng thái mong muốn được khai báo | Terraform được yêu cầu duy trì điều gì? |
| Terraform state | Mapping và thuộc tính gần nhất Terraform ghi nhận | Terraform đang nhớ resource như thế nào? |
| Remote object | Trạng thái hiện tại do provider API trả về | Hạ tầng thực tế đang ở trạng thái nào? |

Khi Terraform chạy plan, provider thường refresh thông tin remote object và so sánh với cấu hình. Nếu người vận hành thay đổi resource ngoài Terraform, remote object có thể lệch với HCL và state.

Ví dụ:

- HCL khai báo tag Owner là platform.
- State gần nhất cũng ghi Owner là platform.
- Người vận hành sửa tag trên cloud console thành operations.
- Lần plan tiếp theo đọc remote object và phát hiện giá trị khác với HCL.

Terraform có thể đề xuất đổi tag về platform. Đây là drift được phát hiện trong quá trình refresh và planning.

State không phải bản sao thời gian thực của cloud. Nếu chưa có plan, refresh hoặc một thao tác state phù hợp, state có thể vẫn chứa giá trị của lần apply trước.

## 3. Drift khác với thay đổi cấu hình thông thường

Một thay đổi HCL có chủ đích cũng tạo ra plan diff, nhưng đó không phải drift do thao tác ngoài Terraform.

| Tình huống | HCL | State | Remote | Phân loại |
|---|---|---|---|---|
| Người dùng sửa HCL | Mới | Cũ | Cũ | Configuration change |
| Người dùng sửa cloud console | Cũ | Cũ | Mới | Drift |
| Apply thành công | Mới | Mới | Mới | Đồng bộ |
| Resource bị xóa ngoài cloud | Cũ | Cũ | Không còn | Drift/deletion |
| Resource mới ngoài Terraform | Không có | Không có | Có | Unmanaged resource |
| Controller thay đổi field được giao cho nó | Có thể khác | Cũ | Mới | External ownership hoặc drift cần phân loại |

Không quyết định remediation chỉ từ việc plan có thay đổi. Hãy xác định thay đổi bắt nguồn từ đâu, ai sở hữu thuộc tính và trạng thái nào đã được phê duyệt.

## 4. Chuẩn bị môi trường mô phỏng an toàn

Thực hiện bài lab trong account/project test hoặc một môi trường cô lập. Không cố ý tạo drift trên production để học thao tác.

Chuẩn bị:

- Một root module Terraform nhỏ.
- Một backend/state riêng cho bài lab.
- Một provider identity chỉ có quyền trên tài nguyên lab.
- Một resource không chứa dữ liệu quan trọng.
- Quyền đọc audit log hoặc activity history.
- Một change record để ghi lại thao tác ngoài Terraform.
- Một cách cleanup đã được xác nhận.

Ghi lại account, region, workspace, commit và provider version trước khi bắt đầu. Xác minh identity thực tế để tránh thao tác nhầm môi trường.

Nếu không có cloud account riêng, có thể dùng sandbox hoặc mock provider theo hướng dẫn của tổ chức. Không dùng resource có thể phát sinh chi phí lớn hoặc ảnh hưởng mạng dùng chung.

## 5. Ví dụ cấu hình ban đầu

Ví dụ dùng S3 bucket để minh họa drift ở tag. Bucket phải có tên duy nhất trong phạm vi AWS và được tạo trong môi trường lab.

~~~hcl
variable "bucket_name" {
  description = "Tên bucket dành riêng cho bài lab"
  type        = string
}

variable "environment" {
  description = "Môi trường của tài nguyên lab"
  type        = string
  default     = "lab"
}

resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = var.environment
    Owner       = "platform"
    Purpose     = "terraform-drift-lab"
  }
}
~~~

Cấu hình này khai báo một bucket và ba tag. Trong triển khai thực tế, cần cấu hình encryption, public access block, logging, versioning và policy theo tiêu chuẩn tổ chức. Bài lab tập trung vào tag để tránh đưa thêm thay đổi không liên quan vào plan.

Không dùng tên bucket production hoặc tái sử dụng bucket đang chứa dữ liệu.

## 6. Tạo trạng thái ban đầu

Trong thư mục root module, khởi tạo backend và provider, sau đó tạo plan để review.

~~~bash
terraform init
terraform validate
terraform plan -out=initial.tfplan
terraform show initial.tfplan
~~~

Nếu plan chỉ tạo đúng bucket lab và không có resource ngoài phạm vi, apply theo quy trình phê duyệt của môi trường test.

~~~bash
terraform apply initial.tfplan
~~~

Sau apply, lưu lại:

- Commit HCL đã dùng.
- Terraform CLI và provider version.
- Workspace/backend key.
- Resource ID hoặc ARN.
- Tag thực tế.
- Run ID và thời điểm apply.
- State version hoặc serial theo cách backend cung cấp.

Bước này tạo baseline để so sánh sau khi mô phỏng drift.

## 7. Mô phỏng drift ngoài Terraform

Sau khi resource đã tồn tại, thay đổi một tag qua cloud console hoặc API được cấp quyền trong môi trường lab.

Ví dụ thay:

~~~text
Owner = platform
~~~

thành:

~~~text
Owner = operations
CostCenter = cc-042
~~~

Không sửa file HCL trong bước mô phỏng. Mục đích là tạo chênh lệch giữa HCL và remote object trong khi state vẫn phản ánh lần apply trước.

Ghi lại:

- Người hoặc identity thực hiện.
- Kênh thay đổi: console, CLI hay API.
- Thời điểm.
- Resource ID.
- Giá trị cũ và mới.
- Lý do thay đổi.
- Ticket hoặc approval nếu có.

Một mô phỏng có giải trình giúp người học phân biệt drift được cho phép trong bài lab với thay đổi trái phép.

## 8. Phát hiện drift bằng terraform plan

Chạy plan bình thường. Terraform refresh các resource đã quản lý rồi tính diff giữa remote state và cấu hình.

~~~bash
terraform plan -out=drift.tfplan
terraform show drift.tfplan
~~~

Trong ví dụ tag, plan có thể cho thấy Owner cần đổi từ operations về platform và tag CostCenter sẽ bị xóa vì chưa được khai báo trong HCL.

Plan output cần được đọc theo ba câu hỏi:

1. Resource nào bị tác động?
2. Thuộc tính nào khác với cấu hình mong muốn?
3. Terraform đề xuất update tại chỗ, replacement hay destroy/create?

Một số provider có thể biểu diễn tag diff dưới dạng thêm, xóa hoặc thay giá trị. Không dựa vào ví dụ minh họa để đoán output của mọi phiên bản provider.

Nếu plan không phát hiện drift, kiểm tra resource có thực sự nằm trong state, provider alias có đúng account/region và thuộc tính có được provider đọc hay không.

## 9. Dùng detailed exit code trong CI

Có thể dùng tùy chọn detailed exit code để pipeline phân biệt không có thay đổi, có thay đổi và lỗi.

~~~bash
terraform plan -detailed-exitcode
~~~

Các mã thoát:

| Exit code | Ý nghĩa |
|---:|---|
| 0 | Plan thành công và không có thay đổi |
| 1 | Lỗi khi tạo plan |
| 2 | Plan thành công và có thay đổi |

Trong một pipeline, exit code 2 không tự chứng minh đó là drift. Nó chỉ cho biết plan có thay đổi. Muốn phân loại drift, cần xem phần refresh/change details, baseline HCL, run history và audit log.

Không cấu hình pipeline coi exit code 2 là lỗi kỹ thuật rồi bỏ qua kết quả. Cần lưu plan và yêu cầu review theo chính sách.

## 10. Phân biệt update, replacement và destroy

Không phải mọi drift đều có cùng mức rủi ro.

| Loại thay đổi | Ý nghĩa | Rủi ro cần xem |
|---|---|---|
| In-place update | Provider có thể sửa thuộc tính trên resource hiện tại | Ảnh hưởng runtime hoặc gián đoạn ngắn |
| Replacement | Resource cũ được thay bằng resource mới | Mất dữ liệu, đổi endpoint, downtime |
| Destroy | Resource sẽ bị xóa | Mất dịch vụ hoặc dữ liệu |
| Create | Resource mới sẽ được tạo | Chi phí, quota, exposure |
| No-op | Không có thay đổi cần thực hiện | Chưa chắc mọi hệ thống ngoài Terraform đã đúng |

Dấu hiệu replacement trong plan thường có ký hiệu như -/+ hoặc thông báo resource sẽ bị thay thế. Đọc toàn bộ plan, kể cả resource phụ thuộc, trước khi chọn remediation.

Nếu drift liên quan database, volume, network, IAM hoặc public exposure, dừng để đánh giá tác động và yêu cầu owner liên quan xác nhận.

## 11. Xác minh drift trước khi quyết định

Plan cho biết Terraform nhìn thấy gì qua provider. Nó không giải thích ai thay đổi, tại sao thay đổi và thay đổi có hợp lệ hay không.

Trước khi sửa:

- Đọc cloud audit log/activity log.
- Xác định principal hoặc automation identity.
- So sánh timestamp với Terraform run.
- Kiểm tra change ticket và approval.
- Xác định controller hoặc service khác có quyền ghi thuộc tính.
- Kiểm tra provider refresh có trả dữ liệu mới nhất không.
- Xác minh remote resource ID và account/region.

Nếu audit log không có thay đổi tương ứng, có thể là provider normalization, eventual consistency, API default hoặc lỗi đọc. Đừng tự động revert khi chưa hiểu nguồn gốc.

## 12. Quyết định remediation: khôi phục hay chấp nhận?

Sau khi xác minh, chọn một hướng có owner và lý do rõ.

| Lựa chọn | Khi nào phù hợp? | Việc cần làm |
|---|---|---|
| Restore to configuration | Thay đổi ngoài quy trình hoặc không được phê duyệt | Giữ HCL, review plan và apply để đưa remote về desired state |
| Accept and codify | Thay đổi được phê duyệt và sẽ trở thành trạng thái mong muốn | Cập nhật HCL, review plan và apply |
| Delegate ownership | Controller khác là owner chính thức của thuộc tính | Xác định field boundary và cấu hình Terraform phù hợp |
| Import/adopt | Resource đã tồn tại nhưng chưa được Terraform quản lý | Viết HCL, import vào state và review plan |
| Remove from Terraform management | Resource được chuyển sang owner khác theo kế hoạch | Thực hiện handoff state/resource có review, không xóa remote object ngoài ý muốn |

Không có một lựa chọn đúng cho mọi drift. Quyết định phải dựa trên nguồn thay đổi, owner, rủi ro, policy và yêu cầu nghiệp vụ.

## 13. Trường hợp A: Khôi phục remote theo HCL

Giả sử tag Owner bị đổi ngoài Terraform mà không có approval. HCL vẫn là nguồn sự thật và tổ chức yêu cầu Owner phải là platform.

Quy trình:

1. Xác minh thay đổi không được phê duyệt.
2. Xác định resource và thuộc tính bị lệch.
3. Kiểm tra plan chỉ tác động bucket lab.
4. Review mọi thay đổi phụ thuộc.
5. Lưu evidence và approval cần thiết.
6. Apply plan đã review.
7. Chạy plan mới để xác minh không còn diff.

~~~bash
terraform plan -out=restore-drift.tfplan
terraform show restore-drift.tfplan
terraform apply restore-drift.tfplan
terraform plan -detailed-exitcode
~~~

Sau apply, remote tag được đưa về cấu hình nếu provider hỗ trợ cập nhật như plan. Nếu plan cho replacement hoặc destroy, không áp dụng quy trình này một cách máy móc.

## 14. Trường hợp B: Chấp nhận thay đổi và cập nhật HCL

Giả sử Owner được chuyển sang operations theo ticket đã phê duyệt và CostCenter mới là metadata bắt buộc.

Khi đó, sửa HCL:

~~~hcl
resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = var.environment
    Owner       = "operations"
    Purpose     = "terraform-drift-lab"
    CostCenter  = "cc-042"
  }
}
~~~

Chạy plan để xác minh HCL mới phản ánh đúng remote state. Nếu remote đã có giá trị như cấu hình, plan có thể không còn diff cho các tag đó.

Cần cập nhật cùng lúc các tài liệu hoặc module interface liên quan nếu Owner/CostCenter là input cần dùng lại. Không chỉ sửa local HCL rồi để các môi trường khác tiếp tục khai báo giá trị cũ.

Lưu change ticket, approver, lý do và thời điểm hiệu lực để người review sau này hiểu tại sao trạng thái mong muốn đã thay đổi.

## 15. Trường hợp C: Chấp nhận quyền sở hữu thuộc tính từ controller

Một số thuộc tính được hệ thống khác điều chỉnh liên tục. Ví dụ:

- Autoscaler thay số lượng instance.
- Kubernetes HPA điều chỉnh replica count.
- Controller gắn metadata hoặc status.
- Service platform quản lý một phần tag.
- Hệ thống policy tự động chuẩn hóa cấu hình.

Nếu Terraform tiếp tục ép giá trị đó về HCL, có thể tạo vòng lặp thay đổi liên tục.

Trước khi giao quyền:

1. Xác định controller cụ thể và owner vận hành.
2. Chọn chính xác thuộc tính được giao.
3. Xác định thuộc tính còn lại do Terraform quản lý.
4. Đánh giá audit và drift visibility.
5. Thêm lifecycle ignore_changes chỉ cho field được ủy quyền nếu phù hợp.
6. Ghi rõ cách controller được giám sát và kiểm tra.

Ví dụ với HPA quản lý replica count:

~~~hcl
resource "kubernetes_deployment" "app" {
  metadata {
    name      = "app"
    namespace = "lab"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "lab-app"
      }
    }

    template {
      metadata {
        labels = {
          app = "lab-app"
        }
      }

      spec {
        container {
          name  = "app"
          image = "example.invalid/lab-app:1.0"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      spec[0].replicas
    ]
  }
}
~~~

Đây là ví dụ minh họa cho ranh giới ownership. Cần xác minh schema resource và provider version đang sử dụng. Khi ignore_changes áp dụng cho replicas, Terraform sẽ không còn là công cụ kiểm soát giá trị đó; HPA và metric/alert phải đảm nhiệm.

Không dùng ignore_changes cho toàn bộ resource hoặc nhiều thuộc tính chỉ để làm plan sạch. Làm như vậy có thể che drift quan trọng.

## 16. Refresh-only plan làm gì?

Refresh-only planning cho phép Terraform đọc remote object và đề xuất cập nhật state để phản ánh trạng thái thực tế, mà không đề xuất thay đổi remote infrastructure.

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

Dùng chế độ này để trả lời:

- Provider đọc được giá trị mới nào?
- Resource nào đã thay đổi ngoài Terraform?
- State sẽ được cập nhật ra sao nếu chấp nhận kết quả refresh?
- Có resource nào không còn tồn tại?

Refresh-only plan không tự quyết định drift hợp lệ. Nó chỉ cho thấy state sẽ thay đổi để phản ánh remote object.

Sau khi review, có thể apply saved refresh-only plan theo quy trình được phê duyệt:

~~~bash
terraform apply refresh.tfplan
~~~

Thao tác này cập nhật state theo kết quả refresh; nó không khôi phục remote object về HCL. Nếu HCL vẫn khai báo giá trị cũ, lần normal plan sau đó vẫn có thể đề xuất thay đổi remote về giá trị trong HCL.

## 17. Khi nào dùng refresh-only?

Refresh-only phù hợp khi muốn ghi nhận trạng thái remote đã thay đổi và cần cập nhật state có kiểm soát, ví dụ:

- Một thay đổi ngoài Terraform đã được phê duyệt.
- Một thuộc tính được hệ thống khác quản lý và cần phản ánh vào state.
- Resource đã bị xóa ngoài cloud và cần cập nhật mapping.
- Cần tách bước quan sát state change khỏi bước thay đổi infrastructure.

Không dùng refresh-only để “sửa” drift khi mục tiêu thực tế là khôi phục remote. Refresh-only không sửa cloud resource.

Trước khi apply refresh-only, kiểm tra HCL. Nếu HCL vẫn giữ giá trị cũ, normal plan tiếp theo có thể tiếp tục đề xuất update. Hãy quyết định có cập nhật HCL, thay đổi ownership hay chấp nhận một remediation khác.

## 18. So sánh ba lệnh/luồng quan trọng

| Luồng | Remote infrastructure | Terraform state | Mục đích |
|---|---|---|---|
| terraform plan bình thường | Không thay đổi | Đọc/refresh trong quá trình lập plan; chưa ghi state như một apply | Phát hiện diff và lập kế hoạch |
| terraform plan -refresh-only | Không thay đổi | Tính các thay đổi state cần thiết | Review remote state changes |
| terraform apply refresh-only plan | Không thay đổi resource theo kế hoạch refresh-only | Ghi state theo remote hiện tại | Chấp nhận kết quả refresh vào state |
| terraform apply normal plan | Thực hiện update/create/delete theo plan | Cập nhật sau thao tác | Đưa remote về desired configuration |

State locking bảo vệ các thao tác ghi state đồng thời theo cơ chế backend. Nó không ngăn người dùng thay đổi cloud resource qua console trong khi Terraform đang chạy.

## 19. Resource bị xóa ngoài Terraform

Nếu một resource trong state bị xóa thủ công, normal plan có thể phát hiện remote object không còn và đề xuất tạo lại để đáp ứng HCL.

Trước khi apply, cần xác định:

- Resource bị xóa có chủ ý không?
- Có phải đã chuyển sang hệ thống khác quản lý?
- Có resource replacement hoặc recreation ảnh hưởng dữ liệu không?
- Resource có identifier hoặc endpoint được hệ thống khác sử dụng không?
- Có backup/restore requirement không?

Nếu resource cần tồn tại, plan tạo lại có thể là hướng đúng. Nếu resource đã được retire, cập nhật HCL theo quy trình để Terraform không cố tạo lại.

Không dùng state rm để làm biến mất một resource khỏi plan trước khi hiểu remote object và ownership. State rm chỉ bỏ mapping trong state; nó không xóa resource và không thay đổi HCL.

## 20. Resource mới được tạo ngoài Terraform

Terraform chỉ phát hiện drift trên các resource nó đang quản lý. Một resource mới ngoài state có thể không xuất hiện trong plan của root module.

Để phát hiện unmanaged resources, cần kết hợp:

- Cloud inventory hoặc asset discovery.
- Audit log.
- Tag/label policy.
- Config management hoặc security posture tool.
- Kiểm tra resource theo account/project.
- Quy trình import/adoption.

Khi quyết định quản lý resource có sẵn:

1. Xác định owner và mục đích.
2. Kiểm tra resource ID và account/region.
3. Viết HCL mô tả resource.
4. Xác định import ID theo provider.
5. Thực hiện import vào state đúng workspace.
6. Chạy plan và xử lý diff.
7. Chỉ apply sau khi xác minh không có replacement ngoài ý muốn.

Terraform import gắn remote object vào resource address; nó không tự tạo ra một cấu hình HCL hoàn chỉnh phù hợp. Cần review plan sau import.

## 21. Import block và quy trình adoption

Với Terraform phiên bản hỗ trợ import block, có thể khai báo import trong cấu hình:

~~~hcl
import {
  to = aws_s3_bucket.lab
  id = "existing-lab-bucket-name"
}
~~~

Resource block tương ứng phải tồn tại trong HCL và mô tả các thuộc tính mong muốn. Sau đó chạy plan để xem kết quả import và các thay đổi Terraform dự kiến.

Import block phù hợp với workflow có thể review trong pull request. Lệnh terraform import CLI vẫn có thể được dùng trong các quy trình phù hợp, nhưng cần backup state và ghi lại thao tác.

Không import một resource đang được state khác quản lý. Một remote object không nên có hai Terraform state độc lập cùng làm owner.

## 22. Drift do default và normalization của provider

Không phải mọi khác biệt đều do người vận hành thay đổi.

Một số provider/API có thể:

- Trả giá trị default mà HCL không khai báo.
- Chuẩn hóa casing hoặc thứ tự danh sách.
- Bổ sung computed field.
- Trả giá trị rỗng khác null.
- Có eventual consistency sau khi update.
- Đọc trạng thái chưa kịp đồng bộ giữa các API.
- Thay đổi behavior giữa các phiên bản provider.

Nếu drift xuất hiện lặp lại sau mỗi apply:

1. Kiểm tra provider version và schema.
2. Đọc changelog hoặc issue phù hợp.
3. Kiểm tra API response thực tế.
4. Xác minh có controller khác ghi thuộc tính.
5. Xác định đây là bug, normalization hay ownership conflict.
6. Ghi lại bằng chứng trước khi thêm ignore_changes.

Không che lỗi provider bằng ignore_changes nếu chưa hiểu nguyên nhân. Cập nhật provider cũng cần lock file, review plan và kiểm tra compatibility.

## 23. Drift và eventual consistency

Một số cloud API cần thời gian để mọi endpoint trả cùng một trạng thái sau khi update. Plan chạy ngay sau thao tác có thể đọc giá trị cũ hoặc một phần trạng thái.

Cách xử lý:

- Chờ thời gian propagation theo tài liệu dịch vụ.
- Đọc lại resource bằng API/CLI chính thức.
- So sánh nhiều lần nếu API có eventual consistency.
- Kiểm tra request ID và timestamp.
- Không chạy apply lặp liên tục khi chưa hiểu trạng thái.
- Tạo plan mới sau khi trạng thái đã ổn định.

Không tự động retry một plan cũ sau khi remote state thay đổi. Saved plan có thể đã stale; hãy tạo plan mới và review lại.

## 24. Drift ở thuộc tính nhạy cảm và bảo mật

Drift liên quan đến security group, firewall, public access, encryption, IAM policy, KMS key hoặc network route cần ưu tiên cao.

Ví dụ:

- Một rule mới mở SSH/RDP từ Internet.
- Bucket bị bật public access.
- Encryption bị tắt hoặc key bị đổi.
- IAM role được thêm quyền administrator.
- Route table chuyển traffic qua gateway không mong muốn.
- Logging hoặc audit bị tắt.

Trong những trường hợp này:

1. Xác định mức độ phơi lộ và thời gian tồn tại.
2. Thu thập audit log và principal.
3. Kích hoạt quy trình incident nếu cần.
4. Chặn rủi ro theo security runbook.
5. Chọn restore hoặc accept theo policy.
6. Xác minh bằng API và security scan sau remediation.

Không chờ tới lịch plan định kỳ nếu drift có thể gây lộ dữ liệu hoặc mở quyền trái phép.

## 25. Phân loại drift theo mức ưu tiên

Có thể dùng ma trận đơn giản:

| Mức | Ví dụ | Phản ứng |
|---|---|---|
| Critical | Public exposure, encryption off, admin privilege trái phép | Incident response và xử lý ngay theo policy |
| High | Network route, firewall hoặc IAM sai | Owner xác minh khẩn cấp, remediation có approval |
| Medium | Instance size, storage setting hoặc tag ảnh hưởng vận hành | Review trong change window gần nhất |
| Low | Description/tag không ảnh hưởng policy | Ghi nhận và cập nhật theo lịch |

Mức ưu tiên phải dựa trên dữ liệu, workload, exposure và business impact. Một tag tưởng như ít quan trọng có thể là điều kiện của chargeback hoặc backup policy; đừng chỉ đánh giá theo tên thuộc tính.

## 26. Quyết định accept phải có giải trình

Chấp nhận drift không có nghĩa là bỏ qua. Một record tốt cần có:

- Resource address và remote ID.
- Thuộc tính bị thay đổi.
- Giá trị trước/sau.
- Nguồn thay đổi.
- Principal và timestamp.
- Lý do nghiệp vụ.
- Người phê duyệt.
- Cấu hình HCL mới hoặc owner của thuộc tính.
- Ảnh hưởng tới security/cost/compliance.
- Kế hoạch kiểm tra sau thay đổi.
- Ngày review lại nếu là ngoại lệ tạm thời.

Nếu thay đổi chỉ được chấp nhận trong thời gian ngắn, ghi ngày hết hạn và người chịu trách nhiệm đưa cấu hình về trạng thái chuẩn.

Không ghi secret, access token hoặc nội dung credential vào change record.

## 27. HCL là nguồn mong muốn sau khi accept

Nếu thay đổi được chấp nhận lâu dài và Terraform tiếp tục sở hữu thuộc tính, cập nhật HCL để mô tả trạng thái mới.

Ví dụ:

~~~hcl
tags = {
  Environment = "lab"
  Owner       = "operations"
  Purpose     = "terraform-drift-lab"
  CostCenter  = "cc-042"
}
~~~

Sau đó:

- Tạo pull request.
- Gắn change ticket và lý do.
- Review plan.
- Xác nhận không có resource ngoài phạm vi.
- Merge theo quy trình.
- Chạy plan/apply trong workspace đúng.
- Lưu evidence và xác minh no-op sau apply.

Không sửa trực tiếp file trên runner hoặc chỉ cập nhật state mà quên HCL. Nếu HCL vẫn mô tả giá trị cũ, lần apply tiếp theo có thể hoàn tác thay đổi đã được chấp nhận.

## 28. Dùng ignore_changes có giới hạn

ignore_changes có thể biểu diễn việc một thuộc tính do hệ thống khác quản lý. Tuy nhiên, nó làm Terraform bỏ qua diff của thuộc tính đó trong quá trình lập kế hoạch.

Nguyên tắc:

- Chỉ ignore đúng field được giao ownership.
- Ghi tên controller/owner.
- Ghi lý do và thời hạn nếu là ngoại lệ.
- Có monitoring độc lập cho field đó.
- Review lại khi controller hoặc provider thay đổi.
- Không ignore thuộc tính security-critical nếu chưa có policy thay thế.
- Không dùng ignore_changes = all để che drift toàn resource.

Nếu controller ngừng hoạt động, Terraform có thể không phát hiện field bị lệch. Cần alert từ controller hoặc inventory system.

## 29. State locking không ngăn drift ngoài Terraform

Backend locking giúp tránh hai Terraform operation cùng ghi state theo cơ chế lock của backend. Nó không phải distributed lock cho toàn bộ cloud account.

Ví dụ:

- Terraform apply đang chạy và giữ state lock.
- Người dùng có quyền cloud console vẫn có thể thay tag hoặc security group.
- Terraform có thể đọc remote object trước hoặc sau thao tác tùy thời điểm.
- Lock không bảo đảm remote resource bất biến trong suốt plan/apply.

Để giảm race condition:

- Hạn chế quyền thay đổi ngoài pipeline.
- Dùng change window.
- Gắn ownership rõ cho từng resource.
- Không chạy nhiều hệ thống cùng quản lý một field.
- Kiểm tra plan mới nếu có thay đổi remote trong lúc review.
- Theo dõi audit log và run timestamp.

State lock vẫn rất quan trọng, nhưng không thay thế IAM, process control và change management.

## 30. Drift detection theo lịch

Terraform CLI không tự chạy nền để liên tục phát hiện drift. Muốn có detection thường xuyên, tổ chức cần scheduled plan hoặc dịch vụ hỗ trợ drift detection.

Một lịch tham khảo:

| Workload | Nhịp kiểm tra tham khảo |
|---|---|
| Production IAM/network/public endpoint | Nhiều lần mỗi ngày hoặc liên tục bằng policy/security tooling |
| Production compute/storage | Hàng ngày |
| Staging | Hàng ngày hoặc theo release |
| Development | Theo ngày làm việc hoặc trước release |
| Resource ít thay đổi | Theo tuần |

Scheduled plan cần:

- Identity chỉ có quyền đọc nếu mục tiêu là phát hiện.
- Backend access và state lock.
- Provider version được khóa.
- Lưu plan/log an toàn.
- Phân loại drift và thông báo owner.
- Không tự động apply mọi diff nếu chưa có policy được phê duyệt.

Không chia sẻ raw plan công khai; plan/state có thể chứa giá trị nhạy cảm.

## 31. Dùng plan JSON và bảo vệ dữ liệu

Terraform có thể xuất plan ở định dạng JSON để policy engine hoặc pipeline phân tích. Ví dụ:

~~~bash
terraform show -json drift.tfplan
~~~

JSON plan có thể chứa giá trị nhạy cảm ngay cả khi giao diện plan đánh dấu một số trường là sensitive. Cần:

- Lưu artifact trong storage được phân quyền.
- Hạn chế người đọc.
- Không commit plan JSON vào repository.
- Không in toàn bộ JSON ra log công khai.
- Xóa artifact theo retention.
- Chỉ truyền những field cần thiết cho policy.

Một báo cáo drift nên ưu tiên resource address, action, field path và phân loại; tránh hiển thị secret value.

## 32. Bài lab: phát hiện và khôi phục drift

Thực hiện theo các bước sau trong account test.

**Bước 1 — Baseline**

- Tạo bucket lab bằng Terraform.
- Xác nhận plan sau apply không còn diff.
- Lưu commit, state/workspace và resource ID.

**Bước 2 — External change**

- Dùng console/API đổi tag Owner.
- Thêm một tag CostCenter.
- Ghi principal, timestamp và lý do mô phỏng.

**Bước 3 — Detect**

- Chạy normal plan.
- Lưu plan output.
- Xác định tag nào sẽ được cập nhật hoặc xóa.
- Xác nhận account/region/provider alias.

**Bước 4 — Classify**

- Xác định thay đổi có được phê duyệt không.
- Kiểm tra audit event.
- Xác định Terraform hay hệ thống khác là owner.

**Bước 5 — Restore**

- Giữ HCL ban đầu.
- Tạo plan mới.
- Review đúng resource/field.
- Apply plan trong lab.
- Chạy plan lại và xác nhận no-op.

Bài lab này kết thúc khi remote tag khớp HCL và evidence đã được lưu.

## 33. Bài lab: chấp nhận drift có giải trình

Dùng lại môi trường lab hoặc tạo một workspace riêng.

**Bước 1 — External change được duyệt**

- Đổi Owner sang operations.
- Thêm CostCenter.
- Ghi change ticket và approver.

**Bước 2 — Cập nhật HCL**

- Sửa tag trong HCL theo giá trị đã duyệt.
- Giữ nguyên các thuộc tính khác.
- Tạo pull request với lý do thay đổi.

**Bước 3 — Review plan**

- Xác nhận Terraform không định revert tag.
- Kiểm tra resource khác không bị tác động.
- Kiểm tra provider alias và workspace.

**Bước 4 — Apply và xác minh**

- Apply saved plan đã review.
- Chạy normal plan lần nữa.
- Xác nhận không còn diff ngoài dự kiến.
- Ghi change record và owner.

Bài lab kết thúc khi HCL, state và remote object nhất quán với quyết định mới.

## 34. Bài lab: refresh-only và state reconciliation

Mục tiêu là quan sát state update mà không thay đổi remote infrastructure.

**Bước 1 — Tạo drift có thể quan sát**

- Thay tag ngoài Terraform.
- Giữ HCL cũ để thấy normal plan đề xuất restore.

**Bước 2 — Tạo refresh-only plan**

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

**Bước 3 — Review state changes**

- Xác định thuộc tính remote đã thay đổi.
- Xác minh audit log.
- Xác định có chấp nhận ghi nhận trạng thái đó vào state không.

**Bước 4 — Apply refresh-only plan nếu được duyệt**

~~~bash
terraform apply refresh.tfplan
~~~

**Bước 5 — Chạy normal plan**

~~~bash
terraform plan
~~~

Nếu HCL vẫn giữ giá trị cũ, normal plan có thể tiếp tục đề xuất đưa remote về HCL. Điều này minh họa rằng refresh-only cập nhật state, không phải accept drift vào desired configuration.

## 35. Kịch bản thực hành tổng hợp

Một nhóm vận hành nhận cảnh báo rằng security group của ứng dụng có thêm rule SSH từ dải địa chỉ rộng. Terraform plan cho thấy rule này không có trong HCL.

Nhóm cần:

1. Xác minh resource address, VPC, account và region.
2. Kiểm tra audit log để tìm principal và thời điểm thay đổi.
3. Xác định rule có được cấp trong incident response hay không.
4. Đánh giá exposure và kích hoạt security process nếu cần.
5. Kiểm tra HCL và module ownership.
6. Nếu trái phép, chọn remediation theo security runbook và review plan.
7. Nếu được phê duyệt, cập nhật HCL với CIDR hẹp và lý do.
8. Apply theo approval.
9. Chạy security scan và normal plan.
10. Ghi evidence, owner và thời điểm đóng finding.

Không tự động apply plan restore nếu cần giữ quyền truy cập khẩn cấp đang được incident commander sử dụng. Quyết định phải phối hợp với người đang điều phối sự cố và chính sách bảo mật.

## 36. Quy trình remediation end-to-end

Một quy trình nhất quán có thể dùng như sau:

~~~mermaid
flowchart TD
    A["Scheduled hoặc manual plan"] --> B{"Có diff?"}
    B -->|Không| C["Ghi nhận no-op"]
    B -->|Có| D["Xác minh remote và audit"]
    D --> E{"Nguồn thay đổi hợp lệ?"}
    E -->|Không| F["Đánh giá rủi ro và restore"]
    E -->|Có| G{"Ai sở hữu thuộc tính?"}
    G -->|Terraform| H["Cập nhật HCL và review"]
    G -->|Controller khác| I["Xác định field boundary"]
    F --> J["Approval và apply remediation"]
    H --> J
    I --> K["Cập nhật ownership / policy"]
    K --> L["Theo dõi controller"]
    J --> M["Plan lại và xác minh"]
    L --> M
    M --> N["Lưu evidence và đóng finding"]
~~~

Mỗi nhánh cần có người chịu trách nhiệm. Không dùng một pipeline auto-apply duy nhất cho tất cả loại drift nếu mức độ rủi ro và ownership khác nhau.

## 37. Những lỗi thường gặp khi xử lý drift

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Apply ngay khi thấy diff | Revert thay đổi khẩn cấp hoặc gây downtime | Xác minh nguồn và owner |
| Coi mọi exit code 2 là drift | Nhầm configuration change với external change | Đọc refresh details và lịch sử |
| Dùng refresh-only để restore remote | Remote vẫn giữ trạng thái hiện tại | Dùng normal plan/apply theo HCL |
| Refresh-only nhưng không cập nhật HCL | Normal plan sau đó tiếp tục đề xuất revert | Đồng bộ HCL nếu đã accept |
| ignore_changes quá rộng | Che drift quan trọng | Chỉ giao đúng field |
| Dùng state rm để xóa diff | Resource có thể thành unmanaged | Xác định ownership và lifecycle |
| Chỉ kiểm tra một workspace | Bỏ sót state khác hoặc account khác | Kiểm tra inventory và ownership |
| Dùng saved plan đã cũ | Apply dựa trên remote state không còn đúng | Tạo plan mới |
| Không lưu audit evidence | Không giải thích được thay đổi | Ghi principal, timestamp và ticket |
| Cho hai state quản lý cùng resource | Apply có thể xung đột | Một owner state cho mỗi resource |

## 38. Checklist trước khi chấp nhận hoặc khôi phục drift

**Xác minh**

- Đúng account, project, region và workspace chưa?
- Resource có thuộc state đang kiểm tra không?
- Remote value đã được xác minh qua provider/API chưa?
- Audit log có principal và timestamp không?
- Có ticket hoặc approval liên quan không?

**Tác động**

- Plan là in-place update, replacement hay destroy?
- Có ảnh hưởng dữ liệu hoặc availability không?
- Có thay đổi IAM, public exposure, encryption hoặc route không?
- Có resource phụ thuộc bị tác động không?
- Provider có thể đang normalization hoặc trả trạng thái eventual consistency không?

**Quyết định**

- Terraform hay controller khác là owner của field?
- Khôi phục, accept, delegate hay adopt?
- HCL có cần cập nhật không?
- Có cần refresh-only không?
- Ai phê duyệt và ai chịu trách nhiệm?

**Sau remediation**

- Saved plan có còn phù hợp với trạng thái hiện tại không?
- Apply có thành công không?
- Normal plan tiếp theo có no-op không?
- Security/integration checks có đạt không?
- Evidence và change record đã được lưu chưa?
- Ngoại lệ có thời hạn review không?

## 39. Ghi nhớ

Drift là chênh lệch giữa cấu hình mong muốn và trạng thái remote mà Terraform đọc được. Plan bình thường giúp phát hiện drift; refresh-only plan cho biết state cần cập nhật ra sao mà không thay đổi remote infrastructure. Apply normal plan có thể đưa remote về HCL, còn apply refresh-only plan chỉ ghi nhận trạng thái remote vào state.

Khi phát hiện drift, xác minh account, resource, audit log, nguồn thay đổi và owner trước khi hành động. Nếu thay đổi trái phép, khôi phục theo cấu hình và security/change policy. Nếu thay đổi được chấp nhận, cập nhật HCL hoặc giao rõ quyền sở hữu thuộc tính cho controller khác. Với resource mới ngoài state, dùng inventory và quy trình import/adoption.

Mọi quyết định cần có lý do, người phê duyệt, bằng chứng, đánh giá tác động và bước xác minh sau remediation. Không dùng ignore_changes, state rm hoặc refresh-only để che giấu một thay đổi chưa được giải trình. Một quy trình drift tốt giúp Terraform tiếp tục phản ánh đúng quyền sở hữu và trạng thái mong muốn của hạ tầng.
