# Quyết định khôi phục cấu hình hay chấp nhận thay đổi bên ngoài

## Mục tiêu

Hạ tầng được quản lý bằng Terraform vẫn có thể thay đổi ngoài quy trình `terraform apply`: kỹ sư chỉnh sửa trực tiếp trên cloud console, một pipeline khác gọi API, autoscaler thay đổi số lượng instance hoặc một controller cập nhật thuộc tính do nó sở hữu. Những thay đổi này có thể tạo ra drift — trạng thái thực tế của tài nguyên khác với cấu hình Terraform mong muốn.

Khi phát hiện drift, không nên tự động khôi phục mọi giá trị hoặc chấp nhận mọi thay đổi. Có thay đổi là thao tác trái quy trình cần hoàn tác; có thay đổi là quyết định vận hành hợp lệ cần đưa trở lại HCL; cũng có thuộc tính được một hệ thống khác quản lý và Terraform cần tôn trọng ranh giới đó. Bài học này hướng dẫn cách thu thập bằng chứng, phân loại thay đổi và chọn cách đồng bộ phù hợp.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Drift và đồng bộ`, trọng tâm là quyết định khôi phục cấu hình hay chấp nhận thay đổi bên ngoài dựa trên ownership, ý định vận hành, rủi ro và bằng chứng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt cấu hình mong muốn, state đã ghi nhận và trạng thái thực tế trên nền tảng.
- Nhận diện drift qua normal plan và refresh-only plan.
- Phân biệt đồng bộ state với cập nhật cấu hình HCL.
- Quyết định khi nào nên khôi phục tài nguyên về cấu hình, khi nào nên tiếp nhận thay đổi hợp lệ.
- Xử lý thuộc tính do autoscaler hoặc controller bên ngoài quản lý.
- Sử dụng `ignore_changes` có giới hạn và có owner rõ ràng.
- Thiết kế quy trình drift review có bằng chứng, approval và audit trail.
- Xác minh sau đồng bộ để tránh drift lặp lại hoặc thay đổi phá hủy ngoài dự kiến.

## Ba trạng thái cần phân biệt

Để ra quyết định đúng, cần phân biệt ba nguồn thông tin:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Cấu hình HCL | Trạng thái mong muốn do nhóm khai báo | `instance_type = "t3.small"` |
| Terraform state | Thông tin Terraform đã lưu về resource và lần refresh gần nhất | State ghi nhận instance đang có ID và thuộc tính nào |
| Remote reality | Trạng thái tài nguyên thật mà provider đọc được từ API | Instance đã bị đổi thủ công thành `t3.large` |

Drift xuất hiện khi remote reality thay đổi ngoài cấu hình và state hiện có. Terraform thường refresh thông tin provider trước khi lập kế hoạch, rồi so sánh trạng thái đọc được với HCL. Vì vậy, state có thể chưa phản ánh thay đổi ngay khi thay đổi vừa xảy ra; một lần refresh/plan sẽ giúp Terraform đọc lại thông tin từ provider.

Ví dụ:

```hcl
resource "aws_instance" "api" {
  ami           = var.api_ami_id
  instance_type = "t3.small"
}
```

Nếu một kỹ sư đổi instance type trên AWS Console thành `t3.large`, HCL vẫn khai báo `t3.small`, state có thể còn ghi giá trị cũ cho tới lần refresh tiếp theo, còn remote reality đã là `t3.large`. Normal plan có thể phát hiện khác biệt và đề xuất đưa instance về `t3.small`.

Điểm quan trọng: drift là một khác biệt cần điều tra, chưa tự nói được thay đổi đó đúng hay sai. Quyết định phụ thuộc vào ai sở hữu thuộc tính, vì sao thay đổi xảy ra và trạng thái nào cần trở thành nguồn sự thật.

## Drift đến từ đâu?

Các nguồn phổ biến gồm:

- Người vận hành thay đổi trực tiếp qua cloud console hoặc CLI.
- Script hoặc pipeline khác gọi API mà không cập nhật Terraform source/state.
- Autoscaler điều chỉnh desired capacity, replica hoặc số lượng worker.
- Kubernetes operator hoặc controller cập nhật thuộc tính của resource.
- Dịch vụ cloud tự thay đổi giá trị được provider đọc lại, chẳng hạn metadata hoặc trạng thái vận hành.
- Một resource bị xóa, thay đổi hoặc thay thế ngoài Terraform.
- Quyền truy cập bị dùng sai, thay đổi khẩn cấp hoặc quy trình break-glass.

Không phải mọi khác biệt đều là drift có thể sửa bằng cách thay HCL. Một số thuộc tính là computed hoặc do nền tảng tự quản lý; một số thay đổi là kết quả mong muốn của autoscaling; một số khác là sự cố bảo mật cần khôi phục ngay.

Terraform chỉ phát hiện những tài nguyên được cấu hình/state quản lý và những thuộc tính provider có thể đọc. Tài nguyên hoàn toàn nằm ngoài state không tự động trở thành drift của root module. Cần công cụ inventory, policy hoặc cloud discovery riêng để phát hiện resource unmanaged.

## Phát hiện drift bằng normal plan

Thông thường, `terraform plan` refresh các resource trong state trước khi tính toán thay đổi:

```shell
terraform plan
```

Plan có thể hiển thị một phần drift được provider đọc từ remote reality, sau đó trình bày các hành động Terraform đề xuất để đưa hạ tầng về cấu hình HCL. Ví dụ, nếu `instance_type` đã bị đổi ngoài Terraform, plan có thể cho thấy thuộc tính hiện tại khác giá trị cấu hình và đề xuất update hoặc replace tùy schema/provider.

Normal plan hữu ích để trả lời hai câu hỏi cùng lúc:

1. Tài nguyên thật đã khác state/config ở những điểm nào?
2. Nếu tiếp tục theo HCL hiện tại, Terraform sẽ thay đổi tài nguyên ra sao?

Không apply ngay chỉ vì plan có drift. Trước hết cần xác định thay đổi bên ngoài là hợp lệ, trái phép, tạm thời hay do controller sở hữu.

### Lưu plan để review

Có thể tạo saved plan để review:

```shell
terraform plan -out=drift-review.tfplan
terraform show drift-review.tfplan
```

Saved plan gắn với state snapshot và cấu hình tại thời điểm tạo. Bảo vệ file plan như dữ liệu nhạy cảm vì nó có thể chứa thông tin từ state và input variables. Nếu state hoặc cấu hình thay đổi trước khi apply, plan có thể không còn hợp lệ; hãy tạo và review plan mới thay vì cố áp dụng artifact cũ.

## Phát hiện thay đổi chỉ để đồng bộ state bằng refresh-only

Terraform có chế độ refresh-only để xem những thay đổi ở remote reality và cập nhật state/output mà không yêu cầu Terraform sửa tài nguyên thật theo HCL trong cùng plan đó.

Tạo refresh-only plan:

```shell
terraform plan -refresh-only
```

Để lưu kế hoạch review:

```shell
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

Nếu quyết định chấp nhận thông tin đọc được từ remote reality vào state, apply đúng refresh-only plan đã review:

```shell
terraform apply refresh.tfplan
```

Refresh-only apply cập nhật Terraform state và output theo thông tin provider đọc được; nó không gọi thao tác update để đưa resource về HCL. Tuy nhiên, nó cũng không sửa HCL. Nếu HCL vẫn khai báo giá trị cũ, normal plan tiếp theo có thể lại đề xuất thay đổi remote resource về giá trị cũ.

Ví dụ: resource thật đã được đổi từ `t3.small` thành `t3.large`. Refresh-only apply có thể cập nhật state ghi nhận `t3.large`; nhưng nếu HCL vẫn đặt `t3.small`, normal plan sau đó vẫn đề xuất đưa resource về `t3.small`. Muốn chấp nhận thay đổi lâu dài, cần cập nhật HCL hoặc input variable để phản ánh giá trị được duyệt.

### Refresh-only không phải là quyết định chấp nhận drift vĩnh viễn

Refresh-only là thao tác đồng bộ state với remote reality. Nó hữu ích để ghi nhận thay đổi được chấp nhận, cập nhật output và tách riêng bước refresh khỏi bước sửa hạ tầng. Nhưng nó không quyết định ownership và không thay thế việc sửa source of truth.

Nếu chỉ chạy refresh-only rồi không cập nhật HCL, cấu hình và remote reality vẫn có thể lệch nhau. Nếu thay đổi bên ngoài không hợp lệ, không nên refresh-only apply chỉ để “làm state mới hơn”; hãy điều tra và quyết định hướng xử lý trước.

Lệnh `terraform refresh` cũ đã bị deprecated. Với quy trình hiện đại, dùng `terraform plan -refresh-only` để xem diff, review và `terraform apply` saved refresh-only plan khi quyết định đồng bộ state.

## Quyết định: khôi phục, chấp nhận hay giao quyền quản lý

Sau khi phát hiện drift, phân loại thay đổi theo ownership và ý định:

| Tình huống | Quyết định | Cách thực hiện |
|---|---|---|
| Thay đổi ngoài quy trình, không được phê duyệt | Khôi phục cấu hình | Giữ HCL làm nguồn sự thật, review normal plan và apply để hoàn nguyên |
| Thay đổi khẩn cấp đã được phê duyệt và cần duy trì | Chấp nhận và mã hóa vào HCL | Cập nhật variable/resource/module, review plan rồi apply hoặc refresh state theo quy trình |
| Thuộc tính do autoscaler/controller khác sở hữu | Giao quyền quản lý thuộc tính đó cho controller | Xác định một writer, dùng `ignore_changes` hẹp hoặc thiết kế resource boundary phù hợp |
| Thay đổi tạm thời có thời hạn | Chấp nhận có điều kiện | Ghi owner, ticket, thời hạn và kế hoạch hoàn nguyên; không để drift vô thời hạn |
| Thay đổi làm suy yếu bảo mật hoặc gây rủi ro dữ liệu | Khôi phục hoặc xử lý sự cố | Dừng triển khai liên quan, đánh giá tác động và thực hiện remediation có approval khẩn cấp |
| Resource bị xóa ngoài ý muốn | Khôi phục hoặc thay thế theo kế hoạch | Xác minh backup/data protection, đọc plan và quyết định recreate hay phục hồi dữ liệu |

Không quyết định chỉ dựa trên việc plan báo update hay replace. Cần hiểu tác động nghiệp vụ, dữ liệu, bảo mật, downtime và quyền sở hữu thuộc tính.

## Trường hợp 1: Khôi phục cấu hình đã khai báo

Chọn hướng này khi thay đổi bên ngoài không được phê duyệt, vi phạm policy hoặc tạo rủi ro. Ví dụ, ai đó mở public access cho bucket vốn phải private.

HCL:

```hcl
resource "aws_s3_bucket_public_access_block" "logs" {
  bucket = aws_s3_bucket.logs.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

Nếu một thay đổi thủ công làm một trong các cờ trên bị tắt, normal plan có thể đề xuất khôi phục giá trị cấu hình. Trước apply:

1. Xác minh đúng account, region, backend và workspace.
2. Thu thập audit event để biết ai thay đổi và khi nào.
3. Đánh giá liệu có sự cố bảo mật hoặc tác động dịch vụ đang diễn ra.
4. Review plan, đặc biệt các hành động replace/destroy liên quan.
5. Apply theo quy trình incident/change approval.
6. Kiểm tra lại cấu hình cloud và chạy plan mới.

Nếu thay đổi là một thao tác khẩn cấp hợp lệ, không hoàn nguyên máy móc trước khi phối hợp với owner của incident. Có thể cần cập nhật HCL sau khi rủi ro được xử lý.

## Trường hợp 2: Chấp nhận thay đổi và cập nhật HCL

Chọn hướng này khi thay đổi bên ngoài phản ánh quyết định vận hành đã được duyệt và cần duy trì lâu dài. Ví dụ nhóm đã tăng instance type để đáp ứng tải, sau đó quyết định giữ cấu hình mới.

Ban đầu:

```hcl
variable "api_instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "api" {
  ami           = var.api_ami_id
  instance_type = var.api_instance_type
}
```

Sau khi thay đổi được duyệt, cập nhật giá trị đầu vào hoặc giá trị cấu hình theo quy ước môi trường:

```hcl
variable "api_instance_type" {
  type    = string
  default = "t3.large"
}
```

Nếu giá trị phụ thuộc môi trường, nên đặt trong file `.tfvars` hoặc hệ thống cấu hình được quản lý thay vì sửa default dùng chung một cách không chủ đích.

Sau khi cập nhật HCL:

```shell
terraform plan
```

Plan lý tưởng không còn đề xuất đưa instance về giá trị cũ. Nếu state chưa refresh, normal plan sẽ đọc trạng thái thật và so sánh với HCL mới. Nếu plan vẫn đề xuất thay đổi, kiểm tra thuộc tính khác, provider defaults, drift bổ sung và input thực tế mà pipeline đang truyền.

Refresh-only apply có thể được dùng trước đó để ghi nhận remote state, nhưng không bắt buộc nếu normal plan đã refresh và HCL được cập nhật đúng. Mục tiêu là source code và remote reality hội tụ, không phải chạy một lệnh refresh theo thói quen.

## Trường hợp 3: Thuộc tính do hệ thống bên ngoài quản lý

Một số thuộc tính thay đổi liên tục theo một controller khác. Ví dụ autoscaler điều chỉnh `desired_capacity` của Auto Scaling Group dựa trên tải. Nếu Terraform luôn ép thuộc tính này về một giá trị cố định, hai hệ thống sẽ liên tục ghi đè nhau.

Ví dụ:

```hcl
resource "aws_autoscaling_group" "api" {
  name                = "orders-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

Ở đây Terraform vẫn quản lý min/max size và các thuộc tính khác, còn autoscaler được giao quyền thay đổi desired capacity sau khi resource được tạo. `ignore_changes` giới hạn việc Terraform lập kế hoạch cập nhật thuộc tính được chỉ định; nó không biến toàn bộ resource thành unmanaged và không ngăn thao tác destroy.

Chỉ dùng cách này khi đã xác định controller nào là owner của thuộc tính. Nếu Terraform và autoscaler cùng được xem là writer chính, hệ thống sẽ khó dự đoán và plan có thể không phản ánh đúng ý định vận hành.

### Dùng ignore_changes có giới hạn

Nguyên tắc:

- Chỉ liệt kê thuộc tính thực sự do hệ thống khác sở hữu.
- Ghi rõ tên controller, owner và lý do trong code hoặc tài liệu vận hành.
- Giữ Terraform quản lý các thuộc tính còn lại.
- Định kỳ kiểm tra giá trị thực tế và policy của controller.
- Không dùng `ignore_changes = all` để che drift hoặc làm plan trông sạch.
- Khi ownership thay đổi, cập nhật lại lifecycle rule và quy trình bàn giao.

`ignore_changes` không xóa dữ liệu khỏi state. Khi refresh, Terraform vẫn có thể ghi nhận giá trị provider đọc được; lifecycle rule điều chỉnh cách Terraform xử lý khác biệt khi lập kế hoạch cập nhật.

## Trường hợp 4: Chấp nhận thay đổi tạm thời

Trong incident hoặc đợt kiểm thử tải, nhóm có thể tạm thời thay đổi cấu hình ngoài Terraform. Nếu chưa thể cập nhật HCL ngay, cần ghi nhận:

- Người hoặc nhóm phê duyệt thay đổi.
- Ticket/incident và lý do thay đổi.
- Resource address và thuộc tính bị thay đổi.
- Giá trị trước/sau và thời điểm thay đổi.
- Thời hạn chấp nhận drift.
- Người chịu trách nhiệm cập nhật HCL hoặc hoàn nguyên.
- Cách theo dõi để không có pipeline vô tình ghi đè trong thời gian tạm.

Không để trạng thái “tạm thời” trở thành vĩnh viễn. Khi hết thời hạn, chọn một trong hai hướng: cập nhật HCL để tiếp nhận quyết định hoặc khôi phục giá trị theo cấu hình đã duyệt.

## Phân biệt drift với thay đổi mong muốn từ cấu hình

Không phải mọi thay đổi xuất hiện trong plan đều là drift. Plan có thể chứa:

- Drift: remote resource thay đổi ngoài Terraform.
- Configuration change: HCL hoặc input variable vừa được sửa.
- Replacement do thuộc tính immutable thay đổi.
- Resource mới hoặc resource bị xóa có chủ đích trong source.
- Giá trị computed thay đổi do provider/API trả về.

Hãy đối chiếu diff với commit, variable values, audit logs và state. Nếu plan được tạo sau một commit thay đổi `instance_type`, thay đổi đó có thể là cấu hình mới chứ không phải drift. Nếu HCL không đổi nhưng remote reality thay đổi, đó là tín hiệu drift cần điều tra.

## Quy trình ra quyết định xử lý drift

### Bước 1: Xác nhận đúng phạm vi

Kiểm tra root module, backend, state key, workspace, provider identity, account/project/subscription và region. Một plan trên nhầm state có thể tạo kết luận sai về drift hoặc bỏ sót thay đổi ở môi trường cần kiểm tra.

```shell
terraform workspace show
terraform providers
```

Đối chiếu thêm với cấu hình backend và identity của provider. Tên workspace hoặc biến `environment` không tự chứng minh provider đang truy cập đúng tài khoản.

### Bước 2: Tạo plan và ghi nhận bằng chứng

```shell
terraform plan -out=drift-review.tfplan
terraform show drift-review.tfplan
```

Ghi lại resource address, thuộc tính drift, giá trị trong HCL, giá trị state và giá trị provider đọc được nếu plan thể hiện. Với thuộc tính quan trọng, xác minh trực tiếp qua API/cloud console và audit log.

### Bước 3: Xác định owner và nguyên nhân

Hỏi ai sở hữu resource và thuộc tính đó. Kiểm tra change request, incident, autoscaler policy, controller hoặc pipeline khác. Không kết luận thay đổi là trái phép chỉ vì nó không được Terraform tạo ra.

### Bước 4: Chọn hành động

- Khôi phục: giữ HCL và apply normal plan sau review.
- Chấp nhận lâu dài: cập nhật HCL/variables rồi plan lại.
- Giao controller quản lý: dùng ranh giới ownership và `ignore_changes` hẹp khi phù hợp.
- Chấp nhận tạm thời: ghi TTL, owner và kế hoạch hoàn nguyên.
- Sự cố nghiêm trọng: xử lý theo incident response, ưu tiên bảo vệ dữ liệu và bảo mật.

### Bước 5: Đồng bộ state khi cần

Nếu quyết định chấp nhận trạng thái provider đọc được vào state mà chưa muốn Terraform thay đổi resource, tạo refresh-only plan, review rồi apply. Không dùng refresh-only như một cách che drift khi chưa có quyết định ownership.

### Bước 6: Xác minh hội tụ

Sau khi cập nhật HCL hoặc hoàn nguyên, chạy normal plan mới. Xác nhận không còn thay đổi ngoài dự kiến và giá trị thực tế phù hợp với source of truth. Nếu có controller bên ngoài, xác minh Terraform không tranh quyền với controller trên thuộc tính đã giao.

### Bước 7: Ghi audit và ngăn tái diễn

Ghi lại quyết định, người phê duyệt, plan artifact, state/workspace, thay đổi HCL và kết quả. Nếu drift xuất phát từ quyền thao tác quá rộng hoặc pipeline khác, điều chỉnh IAM, quy trình change management hoặc policy-as-code.

## Tự động phát hiện drift trong CI/CD

Một pipeline định kỳ có thể chạy plan mà không apply:

```shell
terraform init -input=false -lockfile=readonly
terraform plan -input=false -detailed-exitcode
```

Với `-detailed-exitcode`, mã thoát thường có ý nghĩa:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công và không có thay đổi |
| `1` | Lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi |

Exit code `2` không tự chứng minh có drift; nó cũng có thể phản ánh thay đổi HCL có chủ đích. Pipeline cần lưu plan/output và phân loại thay đổi, hoặc so sánh với commit/source change để xác định drift. Không tự động apply chỉ vì phát hiện exit code `2`.

Scheduled drift job nên:

- Dùng đúng backend, workspace và provider identity của môi trường.
- Có quyền đọc state và đọc resource nhưng không cần quyền apply nếu chỉ phát hiện.
- Không chạy đồng thời với một apply khác trên cùng state nếu có thể tránh.
- Lưu kết quả plan ở nơi có quyền truy cập hạn chế vì plan có thể chứa dữ liệu nhạy cảm.
- Tạo alert/ticket có resource address, môi trường và mức độ rủi ro.
- Chuyển quyết định khôi phục/chấp nhận cho owner hoặc approval gate.

State locking bảo vệ các thao tác state theo backend; nó không ngăn người dùng thay đổi cloud resource qua console trong khi drift job đang chạy. Với môi trường quan trọng, cần quy trình phối hợp thay đổi và kiểm soát concurrency.

## Giới hạn của phát hiện drift

Drift detection phụ thuộc vào provider và API:

- Provider cần có quyền đọc đủ thuộc tính; thiếu quyền có thể gây lỗi hoặc dữ liệu không đầy đủ.
- API có thể có eventual consistency, khiến giá trị vừa thay đổi chưa xuất hiện ngay.
- Một số thuộc tính là computed hoặc không được provider đọc lại theo cách mong muốn.
- Resource unmanaged ngoài state không tự động xuất hiện trong plan của root module.
- Controller có thể thay đổi thuộc tính liên tục, khiến plan lặp lại có diff.
- `-refresh=false` bỏ qua bước refresh và có thể che drift; không dùng nó như phương pháp phát hiện.
- Plan chỉ là ảnh chụp tại thời điểm chạy; trạng thái thật có thể thay đổi sau khi plan được tạo.

Vì vậy, với thay đổi có rủi ro cao, hãy xác minh bằng audit log và API của nền tảng, không chỉ dựa vào một dòng plan.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Normal plan liên tục đề xuất hoàn nguyên thuộc tính | HCL vẫn giữ giá trị cũ trong khi thay đổi ngoài Terraform được giữ lại | Quyết định adopt và cập nhật HCL, hoặc hoàn nguyên remote value |
| Refresh-only apply xong nhưng plan vẫn có diff | Refresh-only cập nhật state, không sửa HCL | Cập nhật cấu hình mong muốn hoặc xác định controller owner |
| Drift xuất hiện lặp lại sau mỗi lần apply | Controller bên ngoài tiếp tục ghi thuộc tính Terraform quản lý | Chọn một writer; dùng `ignore_changes` hẹp hoặc đổi kiến trúc ownership |
| Plan không phát hiện thay đổi thủ công | Provider không đọc thuộc tính, thiếu quyền hoặc dùng `-refresh=false` | Kiểm tra provider schema, IAM và bảo đảm refresh được bật |
| Plan báo thay đổi nhưng không rõ là drift hay config | HCL/input cũng vừa thay đổi | Đối chiếu commit, variables, state và audit event |
| `ignore_changes` che cả thay đổi cần quản lý | Danh sách ignore quá rộng hoặc dùng `all` | Thu hẹp thuộc tính, bổ sung owner và review lifecycle policy |
| Scheduled plan báo exit code 2 liên tục | Pipeline chỉ đếm thay đổi mà không phân loại | Lưu plan, so sánh source change và tạo quy trình triage |
| Refresh-only plan có giá trị nhạy cảm | State/provider data chứa secret | Bảo vệ artifact, giới hạn quyền đọc và retention |
| Resource bị xóa nhưng plan đề xuất tạo lại | Remote resource không còn tồn tại trong khi HCL vẫn khai báo | Xác minh deletion, backup và quyết định recreate hay phục hồi dữ liệu |

## Checklist trước khi đồng bộ drift

- [ ] Đúng root module, backend, state key và workspace.
- [ ] Provider identity, account/project và region đã được xác minh.
- [ ] Resource address và thuộc tính drift được xác định cụ thể.
- [ ] Đã so sánh HCL, state và remote reality.
- [ ] Đã kiểm tra audit log, ticket/incident và owner thay đổi.
- [ ] Đã xác định ai sở hữu resource và từng thuộc tính bị thay đổi.
- [ ] Quyết định revert, adopt, delegate hoặc accept temporarily có lý do rõ.
- [ ] Nếu adopt lâu dài, HCL/variables đã được cập nhật.
- [ ] Nếu controller sở hữu thuộc tính, `ignore_changes` được giới hạn và có tài liệu.
- [ ] Refresh-only chỉ được apply sau khi review và hiểu tác động tới state.
- [ ] Saved plan, state và log được bảo vệ như dữ liệu nhạy cảm.
- [ ] Normal plan sau xử lý không còn thay đổi ngoài dự kiến.
- [ ] Có audit trail, owner và biện pháp ngăn drift tái diễn.

## Bài tự kiểm tra

1. Ba trạng thái nào cần so sánh để xác định drift?
2. Normal plan và refresh-only plan khác nhau như thế nào?
3. Vì sao refresh-only apply không đồng nghĩa chấp nhận drift lâu dài?
4. Khi nào nên giữ HCL và khôi phục resource về cấu hình?
5. Khi nào nên cập nhật HCL để tiếp nhận thay đổi bên ngoài?
6. `ignore_changes` phù hợp với tình huống nào và vì sao không nên dùng `all`?
7. Exit code `2` của `terraform plan -detailed-exitcode` có đủ để kết luận drift không?
8. Vì sao cần kiểm tra audit log và ownership trước khi apply plan hoàn nguyên?

Bạn hoàn thành bài khi có thể đọc plan để xác định khác biệt, truy nguyên owner và nguyên nhân, chọn đúng hướng xử lý, rồi xác minh HCL, state và remote reality hội tụ theo một nguồn sự thật đã được thống nhất.

Trong module Terraform, drift là tín hiệu để điều tra và ra quyết định về ownership. Hãy khôi phục những thay đổi không được phép, mã hóa các thay đổi hợp lệ vào HCL, và giao rõ thuộc tính cho controller khi có hệ thống khác chịu trách nhiệm. Chỉ đồng bộ state sau khi đã hiểu quyết định; sau đó chạy plan mới và lưu lại bằng chứng để ngăn thay đổi ngoài quy trình lặp lại.
