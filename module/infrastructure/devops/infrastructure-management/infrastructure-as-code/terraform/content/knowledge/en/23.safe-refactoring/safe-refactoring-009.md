# Kiểm tra plan trước và sau tái cấu trúc để phát hiện thay đổi phá hủy

Tái cấu trúc Terraform thường thay đổi cách tổ chức HCL mà không có ý định thay đổi hạ tầng thực tế. Ví dụ, nhóm đổi tên resource, chuyển resource vào module, tách file, gom biến hoặc thay đổi cấu trúc module. Nếu địa chỉ resource thay đổi mà Terraform không được thông báo về quan hệ giữa địa chỉ cũ và mới, plan có thể hiểu đó là xóa tài nguyên cũ và tạo tài nguyên mới. Với database, network, storage hoặc dịch vụ đang phục vụ production, hành động này có thể gây mất dữ liệu, downtime và thay đổi định danh.

So sánh plan trước và sau refactor giúp phát hiện những thay đổi ngoài ý muốn. Một quy trình an toàn cần giữ nguyên backend, workspace, biến đầu vào, provider version và trạng thái hạ tầng trong lúc so sánh; ghi nhận baseline trước khi sửa HCL; dùng moved block hoặc state operation đúng trường hợp; sau đó tạo plan mới và kiểm tra mọi hành động create, update, delete và replacement trước khi apply.

## 1. Mục tiêu của việc so sánh plan

Plan là mô tả những hành động Terraform dự định thực hiện để đưa hạ tầng tới trạng thái được khai báo. Khi tái cấu trúc thuần túy, mục tiêu thường là thay đổi cách tổ chức cấu hình nhưng giữ nguyên tập tài nguyên và thuộc tính thực tế.

So sánh plan trước/sau giúp trả lời:

- Resource nào bị thêm hoặc mất khỏi kế hoạch?
- Có resource nào chuyển địa chỉ do đổi tên hoặc chuyển vào module không?
- Terraform có đề xuất destroy hoặc replacement ngoài dự kiến không?
- Các thuộc tính quan trọng như ID, CIDR, encryption, retention, endpoint hoặc database settings có thay đổi không?
- Thay đổi nào là mục tiêu chủ ý của refactor và thay đổi nào là hệ quả không mong muốn?
- Có drift hoặc thay đổi môi trường làm phép so sánh không còn tương đương không?

Plan không phải bản sao đầy đủ của hạ tầng và cũng không đảm bảo mọi hành vi của provider đều được dự đoán hoàn hảo. Nó là bằng chứng quan trọng để review, cần được đọc cùng cấu hình, state, release note và hiểu biết về resource đang quản lý.

## 2. Phân biệt refactor địa chỉ với thay đổi hạ tầng

Terraform quản lý resource bằng địa chỉ trong cấu hình và mapping trong state. Ví dụ:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
~~~

Địa chỉ của resource là aws_instance.web. Nếu chuyển block vào module:

~~~hcl
module "application" {
  source = "./modules/application"
}
~~~

và trong module có resource aws_instance.web, địa chỉ mới sẽ là module.application.aws_instance.web. Dù hai block mô tả cùng một máy chủ, Terraform có thể xem địa chỉ cũ và mới là hai đối tượng khác nhau nếu không có chỉ dẫn di chuyển.

| Loại thay đổi | Ví dụ | Kỳ vọng khi review |
|---|---|---|
| Chỉ tổ chức lại file | Chuyển resource từ main.tf sang compute.tf | Không đổi địa chỉ, thường không có diff hạ tầng |
| Đổi tên resource label | aws_instance.web thành aws_instance.application | Giữ nguyên đối tượng bằng moved block hoặc state move |
| Chuyển resource vào module | aws_instance.web thành module.app.aws_instance.web | Khai báo quan hệ địa chỉ cũ/mới |
| Đổi input variable nhưng giữ giá trị | Thay giá trị literal bằng var.instance_type có cùng giá trị | Không có diff thuộc tính |
| Đổi module interface | Đổi tên input/output hoặc cấu trúc object | Cập nhật mọi caller và xác minh giá trị sau refactor |
| Thay đổi thuộc tính thực tế | Đổi instance_type hoặc CIDR | Plan phải thể hiện đúng thay đổi chủ ý và tác động |

Không phải mọi refactor đều thuần địa chỉ. Một lần sửa HCL có thể đồng thời đổi tên resource, thay giá trị mặc định, đổi provider alias hoặc thay module source. Nên tách các mục tiêu độc lập thành những thay đổi riêng để biết nguyên nhân của từng diff.

## 3. Điều kiện để so sánh plan có ý nghĩa

Plan trước và sau chỉ có thể so sánh đáng tin cậy khi bối cảnh chạy được kiểm soát. Cần giữ nhất quán:

- Root module và working directory tương ứng.
- Backend, state key và workspace.
- Provider source/version và lock file.
- Giá trị biến, var-file và environment variables.
- Provider credentials, account/project/subscription và region.
- Phiên bản Terraform CLI.
- Quyền truy cập API và khả năng đọc các thuộc tính.
- Trạng thái hạ tầng thực tế trong khoảng thời gian so sánh.

Nếu trước refactor chạy plan bằng development.tfvars nhưng sau refactor lại dùng production.tfvars, diff không phản ánh riêng tác động của việc tái cấu trúc. Tương tự, nếu một người thay đổi resource trên console giữa hai lần plan, diff có thể chứa drift.

Ghi lại commit, workspace, backend key, provider version và lệnh chạy cho cả hai lần. Nếu có thay đổi vận hành cần thiết trong thời gian đó, hãy dừng so sánh, tạo baseline mới hoặc ghi nhận rõ thay đổi để reviewer không nhầm chúng với hệ quả của refactor.

## 4. Tạo baseline plan trước khi sửa cấu hình

Trước khi refactor, kiểm tra repository đang ở trạng thái có thể review và tạo plan baseline:

~~~bash
terraform workspace show
terraform version
terraform providers
terraform plan -out=before-refactor.tfplan
terraform show before-refactor.tfplan
~~~

Lưu ý trạng thái ban đầu:

1. Xác nhận đúng root module, backend và workspace.
2. Kiểm tra plan có thay đổi nào đang chờ xử lý không.
3. Nếu plan đã có drift hoặc thay đổi khác, xác định nguyên nhân trước khi bắt đầu refactor.
4. Lưu plan artifact và log ở nơi có kiểm soát truy cập.
5. Ghi lại commit và biến đầu vào đã dùng.

Với một refactor chỉ đổi cách tổ chức HCL, baseline tốt nhất thường là plan không có thay đổi ngoài dự kiến. Nếu baseline đã có thay đổi hợp lệ đang chờ apply, không nên trộn chúng với refactor. Có thể hoàn tất thay đổi trước đó theo quy trình riêng rồi tạo baseline mới.

Không apply baseline plan chỉ để “làm sạch” trước khi refactor. Plan baseline là mốc tham chiếu để so sánh; quyết định apply là một bước triển khai riêng cần review.

## 5. Lưu plan và xuất JSON để kiểm tra chi tiết

Terraform có thể lưu plan vào file và xuất biểu diễn JSON:

~~~bash
terraform plan -out=before-refactor.tfplan
terraform show -json before-refactor.tfplan > before-refactor.json
~~~

Sau refactor, tạo file tương ứng:

~~~bash
terraform plan -out=after-refactor.tfplan
terraform show -json after-refactor.tfplan > after-refactor.json
~~~

JSON hữu ích cho việc kiểm tra tự động hoặc so sánh các trường như resource address, action, before/after và replace_paths. Tuy nhiên, không nên so sánh toàn bộ JSON bằng phép diff văn bản rồi kết luận có thay đổi hạ tầng: plan có metadata, thứ tự và thông tin đã tính toán có thể khác nhau dù hành động resource không đổi.

Plan file và JSON plan có thể chứa giá trị nhạy cảm, bao gồm dữ liệu từ state và provider. Bảo vệ chúng như state artifact: giới hạn quyền đọc, không commit vào Git, không gửi vào log công khai và đặt thời hạn lưu phù hợp.

## 6. Hiểu các action trong plan

Khi review, hãy đọc hành động theo từng resource thay vì chỉ nhìn dòng tổng kết.

| Action trong plan | Ý nghĩa | Mức độ cần chú ý |
|---|---|---|
| no-op | Không cần thay đổi resource | Kỳ vọng với refactor thuần địa chỉ sau khi mapping đúng |
| update | Cập nhật resource tại chỗ | Kiểm tra thuộc tính trước/sau và lý do thay đổi |
| create | Tạo resource mới | Xác minh đây là tài nguyên mới có chủ ý hay địa chỉ cũ bị mất |
| delete | Xóa resource | Kiểm tra ownership, dữ liệu và phụ thuộc |
| delete rồi create | Replacement, xóa đối tượng cũ và tạo đối tượng mới | Rủi ro cao với dữ liệu, định danh và downtime |
| create rồi delete | Tạo mới trước rồi xóa cũ, nếu lifecycle/provider hỗ trợ | Vẫn là replacement; kiểm tra quota, tên và dependency |

Trong JSON plan, trường change.actions thể hiện các action dự kiến. Một replacement thường chứa cả create và delete theo thứ tự thực thi. Trường replace_paths có thể chỉ ra các thuộc tính khiến resource phải thay thế. Hãy xem cả hai trường cùng với phần text plan và schema của provider.

Không phải mọi action create/delete đều sai. Refactor có thể cố ý thay một resource bằng resource khác, nhưng mục tiêu đó phải được ghi rõ, có phương án dữ liệu/cutover và được phê duyệt riêng.

## 7. Đổi tên resource bằng moved block

Khi resource vẫn đại diện cho cùng một đối tượng nhưng label thay đổi, moved block khai báo địa chỉ cũ và mới:

~~~hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
~~~

Terraform có thể dùng mapping này để chuyển địa chỉ trong state thay vì destroy resource cũ rồi tạo resource mới. Plan thường hiển thị thông báo resource đã được chuyển từ địa chỉ cũ sang địa chỉ mới và không đề xuất thay đổi thuộc tính nếu cấu hình còn lại tương đương.

Mỗi moved block cần chỉ rõ một cặp địa chỉ hợp lệ. Không khai báo nhiều mapping mâu thuẫn hoặc tạo chuỗi chuyển địa chỉ không rõ ràng. Nếu module được dùng bởi nhiều caller, giữ moved block đủ lâu để các state của caller có thể đi qua đường nâng cấp đó.

## 8. Chuyển resource vào module bằng moved block

Ví dụ trước refactor:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
  }
}
~~~

Sau refactor, resource nằm trong module storage:

~~~hcl
module "storage" {
  source            = "./modules/storage"
  logs_bucket_name  = var.logs_bucket_name
  environment       = var.environment
}

moved {
  from = aws_s3_bucket.logs
  to   = module.storage.aws_s3_bucket.logs
}
~~~

Trong module:

~~~hcl
variable "logs_bucket_name" {
  type = string
}

variable "environment" {
  type = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = var.environment
  }
}
~~~

Điều quan trọng là resource đích phải tồn tại tại địa chỉ mới và mô tả cùng đối tượng thực tế. Module call cần truyền giá trị tương đương với cấu hình trước refactor. Nếu vô tình đổi tên bucket, encryption hoặc lifecycle policy cùng lúc, plan có thể chứa diff thuộc tính ngoài ý muốn.

## 9. Refactor module có count hoặc for_each

Địa chỉ có index hoặc key cần được giữ chính xác. Ví dụ, resource cũ:

~~~hcl
resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
}
~~~

Sau khi chuyển vào module:

~~~hcl
module "compute" {
  source  = "./modules/compute"
  workers = var.workers
  ami_id  = var.ami_id
}

moved {
  from = aws_instance.worker
  to   = module.compute.aws_instance.worker
}
~~~

Với resource có for_each, Terraform cần giữ nguyên key để mapping từng instance chính xác. Nếu key đổi từ api sang catalog-api, đó có thể là thay đổi địa chỉ instance chứ không đơn thuần là chuyển module. Hãy khai báo moved mapping phù hợp cho các instance hoặc thiết kế bước chuyển đổi riêng.

Không thay đổi key, count, provider và thuộc tính resource cùng lúc nếu không cần thiết. Tách từng loại thay đổi giúp đọc plan rõ hơn và giảm khả năng một instance bị hiểu nhầm là resource mới.

## 10. Khi nào dùng terraform state mv?

Moved block là cách khai báo chuyển địa chỉ trong HCL, phù hợp cho refactor có thể lặp lại và review qua version control. Lệnh terraform state mv thực hiện chuyển mapping trực tiếp trong state:

~~~bash
terraform state mv aws_instance.web aws_instance.application
~~~

State mv có thể phù hợp khi cần thao tác chuyển đổi một lần, khi quản lý state theo quy trình vận hành hoặc khi làm việc với trường hợp mà moved block không phù hợp. Lệnh này thay đổi state ngay, nên cần:

- Xác nhận backend/workspace và hai địa chỉ chính xác.
- Sao lưu state trước thao tác.
- Dừng các pipeline ghi cùng state.
- Thực hiện trong thời gian có kiểm soát.
- Chạy state list/show và plan sau khi chuyển.

Không chạy state mv rồi đồng thời giữ moved block mâu thuẫn cho cùng một chuyển đổi. Chọn một cơ chế phù hợp, ghi lại quyết định và xác minh state sau thao tác.

## 11. So sánh địa chỉ và action trong JSON plan

JSON plan có thể được kiểm tra theo resource_changes. Mỗi phần tử thường chứa address, change.actions, before, after và có thể có previous_address hoặc replace_paths tùy trường hợp.

Ví dụ minh họa phần rút gọn:

~~~json
{
  "resource_changes": [
    {
      "address": "module.application.aws_instance.application",
      "previous_address": "aws_instance.web",
      "change": {
        "actions": ["no-op"],
        "before": {
          "instance_type": "t3.small"
        },
        "after": {
          "instance_type": "t3.small"
        }
      }
    }
  ]
}
~~~

Ví dụ thể hiện một địa chỉ mới có liên hệ với địa chỉ trước đó và thuộc tính chính không thay đổi. JSON thật có nhiều trường hơn và giá trị before/after có thể chứa dữ liệu nhạy cảm hoặc unknown value. Đừng giả định mọi plan hoặc mọi loại resource đều có đủ các trường minh họa.

Khi kiểm tra, hãy tổng hợp:

- Địa chỉ cũ và mới.
- Resource type và provider configuration.
- Actions.
- Thuộc tính before/after.
- Replace paths.
- Thông tin moved/import nếu có.
- Các resource phụ thuộc cũng thay đổi theo.

Địa chỉ khác nhau không nhất thiết là thay đổi hạ tầng nếu Terraform nhận biết mapping. Ngược lại, địa chỉ giữ nguyên cũng không bảo đảm thuộc tính không bị thay đổi.

## 12. Phân biệt replacement với thay đổi địa chỉ

Replacement thường xuất hiện khi một thuộc tính được provider đánh dấu cần tạo lại resource hoặc khi Terraform không còn nhận diện mapping cũ. Các nguyên nhân có thể gồm:

- Thiếu moved block khi đổi tên hoặc chuyển module.
- Thay đổi thuộc tính ForceNew/replace-required.
- Thay đổi resource type hoặc provider behavior.
- Thay đổi key của for_each hoặc index của count.
- Thay provider alias khiến Terraform đọc một account/region khác.
- HCL mới mô tả một đối tượng khác với resource đã lưu trong state.

Khi thấy replacement, đừng chỉ thêm moved block để làm biến mất diff. Trước tiên xác minh đối tượng cũ và mới có thực sự là cùng một tài nguyên hay không. Moved block chỉ chuyển mapping; nó không làm hai resource khác nhau trở thành một đối tượng và không ngăn provider yêu cầu replacement vì thuộc tính bất biến.

Nếu replacement là thay đổi chủ ý, review tác động tới dữ liệu, IP, DNS, endpoint, IAM, quota, downtime và dependency. Nếu replacement không chủ ý, tìm nguyên nhân ở địa chỉ, input, provider và schema trước khi apply.

## 13. Kiểm tra drift trước khi bắt đầu refactor

Drift là thay đổi ngoài Terraform kể từ lần state được cập nhật trước đó. Nếu baseline plan đã phát hiện drift, plan sau refactor có thể chứa cùng drift hoặc cách provider mới diễn giải drift khác đi.

Trước khi refactor:

1. Chạy plan trong đúng backend/workspace.
2. Đọc phần thông báo objects changed outside Terraform nếu có.
3. Xác định thay đổi ngoài luồng có được phê duyệt hay không.
4. Cập nhật HCL hoặc khôi phục hạ tầng theo quyết định đã thống nhất.
5. Tạo baseline mới khi trạng thái đã rõ ràng.

Không dùng -refresh=false để làm baseline trông sạch hơn. Bỏ qua refresh có thể che drift và khiến so sánh trước/sau không phản ánh hạ tầng thực tế.

Nếu không thể giải quyết drift trước refactor, ghi nhận chính xác drift đã tồn tại ở baseline và tách nó khỏi diff do refactor. Không áp dụng đồng thời một thay đổi drift chưa rõ nguồn gốc với một refactor lớn.

## 14. Đọc plan sau refactor theo checklist

Sau khi thay đổi HCL, tạo plan mới bằng cùng tham số:

~~~bash
terraform plan -out=after-refactor.tfplan
terraform show after-refactor.tfplan
~~~

Review theo thứ tự:

1. Tổng số resource sẽ create, update, delete hoặc replace.
2. Resource address nào thay đổi và có moved mapping tương ứng không.
3. Có resource cũ biến mất mà resource mới không được nhận diện là cùng đối tượng không.
4. Các thuộc tính nhạy cảm như storage, database, encryption, network và access policy có diff không.
5. Có replacement hoặc destroy ở dependency chain không.
6. Provider/account/region có giữ nguyên không.
7. Output, module interface và data source có thay đổi ngoài dự kiến không.
8. Plan có cảnh báo drift, deprecation hoặc unknown value không.

Với refactor chỉ thay đổi cấu trúc, kỳ vọng là resource được chuyển địa chỉ hoặc không có thay đổi hành động. Nếu plan có update do default/computed behavior, cần xác định có phải hệ quả của provider hoặc input thay đổi không.

## 15. So sánh tổng kết trước và sau

Một bảng review có thể ghi lại:

| Hạng mục | Baseline | Sau refactor | Kết luận |
|---|---|---|---|
| Backend/workspace | production/network | production/network | Phải giống nhau |
| Terraform/provider version | Đã ghi nhận | Đã ghi nhận | Phải giống nhau nếu mục tiêu chỉ là refactor |
| Resource address | aws_instance.web | module.app.aws_instance.web | Có moved mapping |
| Resource identity | i-0123456789abcdef0 | i-0123456789abcdef0 | Phải là cùng đối tượng |
| Instance type | t3.small | t3.small | Không đổi |
| Actions | no-op | no-op | Không tạo/xóa/replacement |
| Drift | Không có | Không có | So sánh tương đương |

Nếu một trong các điều kiện nền tảng khác nhau, kết luận so sánh cần được xem xét lại. Không kết luận “refactor an toàn” chỉ vì tổng số thay đổi bằng 0; hãy xác minh đúng resource, đúng state và đúng môi trường.

## 16. Những trường hợp plan có thể gây hiểu nhầm

Một số khác biệt có thể làm plan khó so sánh:

- Provider version thay đổi giữa hai lần chạy.
- State được refresh hoặc apply bởi pipeline khác.
- Data source trả về kết quả khác theo thời gian.
- API cloud trả về thuộc tính computed hoặc danh sách theo thứ tự khác.
- Biến môi trường hoặc tfvars bị thay đổi.
- Resource được tạo thủ công trong thời gian refactor.
- Thay đổi module source hoặc lock file làm provider dependency khác.
- Plan được tạo ở workspace hoặc account khác.

Khi gặp những khác biệt này, kiểm tra bối cảnh trước khi sửa HCL. Có thể cần tạo baseline mới, tách upgrade provider khỏi refactor hoặc chờ thao tác khác kết thúc. Không cố làm cho plan text giống nhau bằng cách tắt refresh hoặc bỏ qua thuộc tính mà chưa hiểu tác động.

## 17. Bảo vệ plan artifact và state trong quá trình review

Saved plan có thể chứa toàn bộ hoặc một phần dữ liệu nhạy cảm từ state, biến và provider. JSON plan cũng có thể chứa các giá trị này ở dạng rõ. Cần:

- Lưu artifact trong hệ thống có phân quyền.
- Không commit plan/state/JSON plan vào repository.
- Không in nội dung JSON đầy đủ vào log công khai.
- Giới hạn thời gian lưu và xóa artifact theo chính sách.
- Không gửi plan production vào kênh trao đổi không được phê duyệt.
- Gắn artifact với commit, workspace và môi trường để tránh apply nhầm.

Plan cũ chỉ là bằng chứng của thời điểm tạo. Nếu state hoặc cấu hình thay đổi, plan có thể không còn áp dụng được. Không dùng saved plan từ trước refactor để apply cấu hình sau refactor.

## 18. Xử lý khi plan phát hiện destroy hoặc replacement ngoài dự kiến

Nếu plan sau refactor đề xuất xóa hoặc thay thế resource:

1. Dừng quy trình apply và giữ lại plan để review.
2. Xác định resource address cũ, address mới và ID thực tế.
3. Kiểm tra moved block hoặc mapping state.
4. So sánh thuộc tính trước/sau và replace_paths.
5. Xác minh backend, workspace, provider alias và biến đầu vào.
6. Kiểm tra resource có bị đổi key, type hoặc ownership không.
7. Sửa HCL/mapping nếu nguyên nhân là refactor địa chỉ.
8. Tạo plan mới và review lại toàn bộ dependency chain.

Không xóa resource block cũ trước khi mapping mới đã được xác định. Không thêm prevent_destroy để che một replacement chưa hiểu rõ; lifecycle rule đó có thể chặn thao tác nhưng không sửa nguyên nhân sai lệch.

Nếu replacement là bắt buộc, lập kế hoạch riêng cho dữ liệu, cutover, backup, downtime và rollback. Khi có resource phụ thuộc, kiểm tra thứ tự destroy/create và khả năng duy trì dịch vụ trong suốt quá trình.

## 19. Áp dụng sau khi review và xác minh

Chỉ apply khi plan sau refactor đã được review, đúng state và không có hành động ngoài dự kiến. Với pipeline, dùng chính plan artifact đã được phê duyệt nếu nó còn hợp lệ với cấu hình/state hiện tại.

Sau apply:

- Chạy state list để kiểm tra địa chỉ resource.
- Dùng state show cho resource quan trọng.
- Chạy plan lần nữa để xác nhận không còn thay đổi ngoài dự kiến.
- Kiểm tra ID, endpoint, network path, encryption và health của dịch vụ.
- Kiểm tra log triển khai và các cảnh báo provider.
- Lưu lại moved block hoặc ghi nhận state operation theo quy ước nhóm.

Nếu dùng moved block trong module dùng chung, giữ mapping cho tới khi các caller cần nâng cấp đã đi qua phiên bản có khai báo chuyển địa chỉ. Xóa moved block quá sớm có thể khiến người dùng module nâng cấp muộn gặp lại kế hoạch destroy/create.

## 20. Quy trình refactor an toàn từ đầu đến cuối

Một quy trình thực tế:

1. Chọn phạm vi refactor nhỏ và ghi rõ điều gì được phép thay đổi.
2. Xác minh root module, backend, workspace, provider và biến đầu vào.
3. Tạo baseline plan và lưu artifact an toàn.
4. Xử lý hoặc ghi nhận drift hiện có.
5. Refactor HCL, module interface hoặc resource address trong nhánh riêng.
6. Thêm moved block hoặc chuẩn bị state mv nếu cần.
7. Chạy fmt, validate và kiểm tra provider/module requirements.
8. Tạo plan sau refactor với cùng bối cảnh như baseline.
9. So sánh resource address, identity, actions, before/after và replace_paths.
10. Điều tra mọi destroy, replacement hoặc update ngoài dự kiến.
11. Review và phê duyệt plan; không apply khi còn diff chưa giải thích.
12. Apply đúng plan đã duyệt và xác minh state cùng hạ tầng thực tế.
13. Lưu bằng chứng so sánh, commit và quyết định review.

## 21. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Resource cũ bị destroy và resource mới được create | Đổi địa chỉ mà thiếu moved mapping | Thêm moved block hoặc dùng state mv theo quy trình |
| Nhiều resource cùng replacement | Provider/version/input hoặc module mapping thay đổi đồng thời | Tách thay đổi, kiểm tra provider schema và từng resource |
| Plan trước/sau khác nhiều dù HCL chỉ chuyển file | Khác workspace, var-file, provider hoặc state | Chuẩn hóa bối cảnh và tạo lại baseline |
| Resource key biến mất | Thay đổi for_each/count key | Giữ key hoặc khai báo mapping cho từng instance |
| Moved block báo địa chỉ không hợp lệ | Sai module path, index/key hoặc mapping xung đột | Kiểm tra địa chỉ từ state list và cấu hình |
| Plan có drift notice | Hạ tầng bị thay đổi ngoài Terraform | Xử lý drift riêng trước hoặc ghi nhận baseline |
| State mv thành công nhưng plan vẫn muốn create | HCL đích không khớp hoặc state destination sai | Kiểm tra state show, address và provider |
| Plan JSON khác nhưng action không đổi | Metadata/unknown/computed value khác | So sánh resource_changes và thuộc tính có ý nghĩa, không diff toàn bộ JSON |
| Saved plan không còn hợp lệ | State hoặc cấu hình đã thay đổi sau lúc tạo | Tạo plan mới và review lại |

## 22. Thực hành tốt

Hãy tạo baseline trước khi refactor, giữ nguyên điều kiện chạy và tách refactor khỏi upgrade provider hoặc thay đổi hạ tầng có chủ đích. Khi resource address thay đổi, dùng moved block để thể hiện quan hệ cũ/mới hoặc dùng state mv với backup và kiểm soát writer. Sau đó đọc plan theo từng resource, chú ý action, identity, before/after và replace_paths.

Không apply khi chưa giải thích được destroy hoặc replacement. Bảo vệ plan artifact và state, giữ moved block đủ lâu cho các caller cần nâng cấp và xác minh lại state/hạ tầng sau apply. So sánh plan trước và sau là cách phát hiện sớm thay đổi phá hủy, nhưng chỉ đáng tin khi hai lần plan dùng cùng môi trường, state và dependency selection.
