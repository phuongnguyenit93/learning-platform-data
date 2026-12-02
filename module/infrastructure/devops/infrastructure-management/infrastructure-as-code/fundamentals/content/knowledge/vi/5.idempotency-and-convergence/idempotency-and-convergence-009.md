# Đánh giá tính lặp an toàn bằng những lần thực thi liên tiếp

Một cấu hình Infrastructure as Code (IaC) chỉ hữu ích trong vận hành khi nhóm có thể áp dụng nó nhiều lần với kết quả có thể dự đoán. Pipeline có thể được chạy lại sau một lần triển khai thành công, một lần chạy bị gián đoạn hoặc một thay đổi cấu hình. Nếu mỗi lần chạy lại đều tạo thêm tài nguyên, ghi lặp dữ liệu, thay đổi tên hoặc gây thay thế không cần thiết, quy trình sẽ trở nên khó tin cậy.

Hai khái niệm giúp đánh giá hành vi này là **tính lặp an toàn (idempotence)** và **sự hội tụ (convergence)**. Tính lặp an toàn mô tả kết quả khi thực hiện cùng một thao tác nhiều lần. Sự hội tụ mô tả khả năng đưa trạng thái thực tế tiến gần đến trạng thái mong muốn qua một hoặc nhiều lần đối chiếu và điều chỉnh. Trong IaC khai báo như Terraform, một dấu hiệu quan trọng là sau khi áp dụng thành công cấu hình với cùng đầu vào, lần lập kế hoạch tiếp theo không còn đề xuất thay đổi ngoài dự kiến.

## Tính lặp an toàn là gì?

Một thao tác được gọi là idempotent nếu thực hiện một lần hay lặp lại nhiều lần với cùng đầu vào đều đưa hệ thống về cùng một kết quả cuối. Có thể mô tả ý tưởng bằng biểu thức:

\[
f(f(S)) = f(S)
\]

Trong đó, `S` là trạng thái ban đầu và `f` là thao tác. Sau lần đầu, thực hiện lại `f` không làm trạng thái cuối thay đổi thêm.

Ví dụ, yêu cầu bảo đảm một thư mục `/opt/app` tồn tại là thao tác có thể lặp an toàn. Nếu thư mục chưa có, hệ thống tạo nó; nếu thư mục đã có, lần chạy sau giữ nguyên trạng thái. Ngược lại, lệnh nối thêm một dòng vào tệp mỗi lần chạy sẽ tạo ra nhiều bản sao của cùng một dòng, nên không idempotent.

```bash
# Có thể chạy lặp: thư mục vẫn chỉ tồn tại một lần
mkdir -p /opt/app

# Không idempotent: mỗi lần chạy lại thêm một dòng giống nhau
echo "APP_MODE=production" >> /etc/app.env
```

Với thao tác cấu hình, mục tiêu thường là mô tả trạng thái cần có, sau đó công cụ kiểm tra trạng thái hiện tại và chỉ thay đổi khi cần. Cách này giảm tác dụng phụ khi pipeline chạy lại và giúp xử lý retry sau lỗi an toàn hơn.

## Phân biệt idempotence và convergence

Hai khái niệm liên quan nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong IaC |
| --- | --- | --- |
| Idempotence | Lặp lại cùng thao tác có tạo thêm thay đổi hoặc tác dụng phụ không? | Chạy `terraform apply` lần nữa sau khi đã áp dụng thành công có tạo thêm tài nguyên không? |
| Convergence | Hệ thống có thể tiến về trạng thái mong muốn khi trạng thái thực tế đang khác biệt không? | Nếu ai đó sửa thủ công cấu hình mạng, lần plan/apply tiếp theo có phát hiện và đưa cấu hình về trạng thái đã khai báo không? |

Một thao tác có thể idempotent khi trạng thái đã đúng nhưng không có khả năng tự sửa mọi sai lệch. Ngược lại, một quy trình hội tụ có thể cần nhiều bước hoặc nhiều lần thử để đạt trạng thái mong muốn. Trong IaC, mục tiêu vận hành là kết hợp hai thuộc tính: áp dụng lặp lại an toàn và có khả năng phát hiện, xử lý sai lệch theo chính sách đã chọn.

Hội tụ cũng không có nghĩa là mọi thay đổi bên ngoài đều phải bị ghi đè. Có những thuộc tính được chủ ý giao cho hệ thống khác quản lý. Nhóm cần xác định rõ tài nguyên và thuộc tính nào do IaC sở hữu, thuộc tính nào được phép thay đổi độc lập, và trường hợp nào cần báo lỗi hoặc yêu cầu phê duyệt.

## IaC khai báo hỗ trợ tính lặp như thế nào?

Trong cách quản lý mệnh lệnh, người vận hành thường mô tả từng bước: tạo máy, gắn mạng, cài gói và sửa tệp. Nếu lặp lại toàn bộ các bước mà không kiểm tra trạng thái hiện tại, một số thao tác có thể thất bại hoặc tạo thêm đối tượng.

IaC khai báo mô tả kết quả mong muốn. Công cụ đọc cấu hình, state và trạng thái từ nền tảng để tính toán phần chênh lệch, sau đó chỉ thực hiện những thay đổi cần thiết. Ví dụ, cấu hình một bucket và bật versioning có thể được mô tả như sau:

```hcl
variable "project_name" {
  type    = string
  default = "catalog"
}

variable "environment" {
  type    = string
  default = "dev"
}

locals {
  bucket_name = "${var.project_name}-${var.environment}-audit-logs"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket" "audit_logs" {
  bucket = local.bucket_name
  tags   = local.common_tags
}

resource "aws_s3_bucket_versioning" "audit_logs" {
  bucket = aws_s3_bucket.audit_logs.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

Đây là ví dụ minh họa cho AWS provider; tên bucket cần duy nhất trên phạm vi AWS và phải tuân thủ quy tắc đặt tên của dịch vụ. Sau khi cấu hình được áp dụng thành công, Terraform lưu thông tin tài nguyên vào state. Lần chạy tiếp theo, Terraform đối chiếu cấu hình, state và trạng thái đọc được từ AWS. Nếu chúng khớp nhau, plan thường không còn thay đổi cần áp dụng.

Tính lặp không đến từ việc câu lệnh `apply` tự động bỏ qua mọi thứ. Nó phụ thuộc vào cấu hình ổn định, state được quản lý đúng, provider đọc và cập nhật tài nguyên chính xác, cùng API của nền tảng có hành vi phù hợp.

## Quy trình đánh giá qua các lần thực thi liên tiếp

Để đánh giá một cấu hình, không nên chỉ kiểm tra lần triển khai đầu tiên. Cần quan sát kết quả qua nhiều lần chạy với cùng đầu vào và trong các trạng thái khác nhau.

### Lần chạy thứ nhất: tạo trạng thái ban đầu

Ở lần đầu, một môi trường mới có thể chưa có tài nguyên. Terraform dự kiến tạo những tài nguyên được khai báo. Người vận hành cần xem plan để xác nhận phạm vi tạo mới, các giá trị quan trọng, quan hệ phụ thuộc và mọi thay đổi có thể gây ảnh hưởng.

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

Tệp plan có thể chứa dữ liệu nhạy cảm. Không đưa nó vào repository công khai hoặc lưu trữ như artifact thông thường; cần giới hạn quyền truy cập, thời gian lưu và nơi lưu theo chính sách của tổ chức.

Sau khi apply thành công, cần kiểm tra tài nguyên thực tế trên nền tảng và các đầu ra cần thiết. Một lệnh kết thúc với mã thành công chưa đủ để chứng minh dịch vụ đã sẵn sàng ở tầng ứng dụng.

### Lần chạy thứ hai: xác nhận không còn thay đổi ngoài dự kiến

Giữ nguyên mã nguồn và các giá trị đầu vào, chạy plan lần nữa:

```bash
terraform plan -detailed-exitcode
```

Với `-detailed-exitcode`, Terraform thường trả về:

- `0`: plan thành công và không có thay đổi.
- `1`: có lỗi khi tạo plan.
- `2`: plan thành công nhưng có thay đổi cần xem xét.

Nếu lần đầu đã apply đầy đủ, trạng thái từ xa ổn định và không có thay đổi đầu vào, kết quả mong đợi là mã `0`. Nếu lần thứ hai vẫn đề xuất thay đổi, cần điều tra nguyên nhân trước khi coi cấu hình là idempotent.

Một plan rỗng là bằng chứng hữu ích cho trạng thái được Terraform quản lý tại thời điểm kiểm tra. Nó không chứng minh mọi tác dụng phụ bên ngoài đều không lặp lại, cũng không chứng minh ứng dụng hoạt động đúng. Ví dụ, một script có thể gửi email hai lần trong khi tài nguyên Terraform không đổi.

### Lần chạy thứ ba: kiểm tra khả năng hội tụ khi có sai lệch

Tạo một sai lệch có kiểm soát trên môi trường thử nghiệm, chẳng hạn thay đổi một tag do IaC quản lý hoặc sửa thuộc tính cấu hình được khai báo rõ trong mã. Chạy plan để xác định Terraform phát hiện sai lệch như thế nào.

Với một thuộc tính thuộc quyền sở hữu của IaC, plan nên cho thấy hành động cần thiết để đưa tài nguyên về cấu hình mong muốn. Sau khi review và apply, chạy plan thêm lần nữa. Kết quả mong đợi là không còn chênh lệch ngoài dự kiến.

Không nên thử nghiệm drift bằng cách xóa tài nguyên có dữ liệu quan trọng hoặc thay đổi trực tiếp môi trường sản xuất. Dùng sandbox hoặc một tài nguyên kiểm thử có thể khôi phục, ghi lại trạng thái ban đầu và xác định trước cách hoàn nguyên.

### Lần chạy sau lỗi: kiểm tra retry

Triển khai có thể thất bại giữa chừng vì timeout, giới hạn API, mất kết nối hoặc lỗi ở một tài nguyên phụ thuộc. Một phần tài nguyên có thể đã được tạo trong khi phần khác chưa hoàn tất.

Khi retry, công cụ cần nhận diện phần đã tồn tại và tiếp tục từ trạng thái hiện tại. Với Terraform, state được cập nhật trong quá trình apply; khi lần chạy bị gián đoạn, hãy chạy plan để refresh và kiểm tra những gì đã được tạo trước khi apply lại. Không giả định rằng một lệnh thất bại đồng nghĩa với việc không có thay đổi nào xảy ra.

Nếu state và tài nguyên thực tế không khớp do lỗi kết nối hoặc backend, cần điều tra trước khi sửa state, import hoặc xóa tài nguyên. Các thao tác sửa state có thể làm mất liên kết quản lý và dẫn đến tạo trùng hoặc xóa nhầm tài nguyên.

## Đọc kết quả plan để tìm dấu hiệu không idempotent

Một số dấu hiệu thường gặp khi chạy lặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Cùng một tài nguyên liên tục bị cập nhật | Provider chuẩn hóa giá trị khác với cấu hình, API trả về giá trị không ổn định hoặc trường có giá trị mặc định | So sánh giá trị cấu hình, state và kết quả đọc từ API; kiểm tra phiên bản provider |
| Tài nguyên bị thay thế ở mọi lần chạy | Tên hoặc thuộc tính bắt buộc thay đổi, biểu thức tạo giá trị động, hoặc provider luôn báo khác biệt | Tìm thuộc tính `forces replacement`, giá trị động và nguyên nhân thay đổi địa chỉ tài nguyên |
| Mỗi lần chạy tạo thêm tài nguyên | Dùng tên duy nhất mới, thiếu khóa ổn định, script tạo tài nguyên không kiểm tra tồn tại hoặc state không quản lý đúng đối tượng | Kiểm tra địa chỉ resource, `count`/`for_each`, tên và trạng thái từ xa |
| Plan luôn thay đổi tag hoặc metadata | Giá trị mặc định, thứ tự/chuẩn hóa dữ liệu hoặc bên ngoài liên tục ghi đè | Xác định chủ sở hữu từng thuộc tính và chuẩn hóa nguồn dữ liệu |
| Lần apply thành công nhưng lần sau lại báo thiếu tài nguyên | Đọc API chưa nhất quán, eventual consistency, quyền đọc khác quyền ghi hoặc provider chưa xử lý đúng | Kiểm tra thời gian chờ, quyền, retry và phiên bản provider |
| Lệnh cấu hình tạo tác dụng phụ lặp lại | Provisioner hoặc script không có bước kiểm tra trạng thái | Thiết kế thao tác có thể lặp, dùng công cụ quản lý cấu hình khai báo hoặc cơ chế chống xử lý trùng |

Không phải mọi thay đổi trong plan đều là lỗi. Nếu đầu vào đã thay đổi hoặc trạng thái mong muốn được cập nhật có chủ ý, plan có thay đổi là đúng. Điều cần tìm là thay đổi lặp lại khi đầu vào và ý định không đổi.

## Những nguyên nhân thường phá vỡ tính lặp

### Giá trị thay đổi theo thời gian hoặc mỗi lần đánh giá

Biểu thức tạo giá trị mới ở mỗi lần chạy có thể khiến cấu hình luôn khác. Ví dụ `timestamp()` tạo chuỗi thời gian hiện tại; `uuid()` tạo giá trị UUID mới. Nếu các giá trị này được dùng trực tiếp làm tên tài nguyên, tag hoặc trigger thay thế, plan có thể liên tục đề xuất cập nhật.

```hcl
# Dễ tạo thay đổi ở mỗi lần đánh giá
locals {
  deployment_marker = timestamp()
}
```

Chỉ dùng giá trị biến thiên khi mục đích thực sự là ghi nhận thời điểm hoặc tạo một lần thay đổi mới. Với tên, khóa và metadata cần ổn định, hãy dùng biến đầu vào hoặc giá trị xác định từ dữ liệu có vòng đời rõ ràng. Nếu cần một giá trị ngẫu nhiên được tạo một lần và lưu trong state, hãy dùng cơ chế tài nguyên phù hợp và xác định rõ điều kiện khiến nó được tạo lại.

### Script hoặc provisioner có tác dụng phụ

Các provisioner như `local-exec` và `remote-exec` thực thi lệnh bên ngoài vòng đời khai báo của tài nguyên. Lệnh có thể tạo user, gửi thông báo, ghi thêm dòng vào file, gọi API hoặc phát hành token. Terraform không tự hiểu toàn bộ tác dụng phụ của lệnh để bảo đảm nó có thể chạy lặp an toàn.

Ví dụ, script gọi API `POST /users` mỗi lần chạy có thể tạo nhiều user giống nhau nếu API không có khóa chống trùng hoặc không kiểm tra tài nguyên đã tồn tại. Một cách tốt hơn là dùng provider hoặc công cụ quản lý cấu hình có khả năng khai báo trạng thái user cần có. Nếu bắt buộc gọi API, cần dùng định danh ổn định, kiểm tra trước khi tạo hoặc idempotency key theo hợp đồng của API.

### Bên ngoài thay đổi thuộc tính do IaC quản lý

Một người vận hành, hệ thống autoscaling hoặc một công cụ khác có thể sửa tài nguyên sau khi IaC áp dụng. Lần plan tiếp theo phát hiện drift. Nếu IaC được xác định là chủ sở hữu thuộc tính đó, việc đưa thuộc tính trở lại trạng thái khai báo là hành vi hội tụ mong muốn.

Nếu thuộc tính được giao cho hệ thống khác quản lý, cần thiết kế ranh giới sở hữu rõ ràng. Có thể dùng cơ chế như `lifecycle.ignore_changes` cho một số thuộc tính có chủ đích, nhưng phải hiểu rằng nó làm Terraform bỏ qua thay đổi ở các thuộc tính đó trong quá trình lập kế hoạch. Dùng quá rộng sẽ che khuất drift và làm giảm khả năng kiểm soát cấu hình.

### Nguồn dữ liệu thay đổi

Data source có thể truy vấn thông tin biến động như danh sách image mới nhất, địa chỉ IP hiện tại hoặc cấu hình từ một hệ thống bên ngoài. Dù mã IaC không đổi, kết quả truy vấn có thể thay đổi giữa hai lần chạy. Điều này có thể tạo ra plan mới và đôi khi là hành vi mong muốn.

Nếu yêu cầu tái lập chính xác, hãy ghim phiên bản hoặc định danh cụ thể thay vì truy vấn một giá trị “mới nhất” không ổn định. Nếu cần tự động cập nhật theo dữ liệu mới, hãy coi đó là chính sách thay đổi có chủ đích và review tác động trước khi apply.

### Khác biệt do provider hoặc API

Provider chuyển đổi giữa mô hình khai báo và API của nền tảng. Nếu API chuẩn hóa giá trị, trả về thuộc tính khác với đầu vào hoặc có độ trễ nhất quán, provider có thể hiển thị khác biệt lặp lại. Phiên bản provider, schema và cách đọc trạng thái từ xa đều có thể ảnh hưởng.

Khi gặp hiện tượng này, cần xác minh phiên bản Terraform/provider, đọc tài liệu và changelog, kiểm tra thuộc tính cụ thể, rồi thử trong môi trường cô lập. Không nên thêm `ignore_changes` ngay để che lỗi nếu chưa hiểu nguyên nhân.

## Thiết kế thao tác có thể retry an toàn

Retry là một phần bình thường của hệ thống phân tán. Một yêu cầu có thể đã được xử lý ở phía dịch vụ nhưng phản hồi bị mất trên đường truyền. Người gọi không biết thao tác đã thành công hay chưa và có thể gửi lại. Vì vậy, các thao tác thay đổi trạng thái nên có cơ chế chống tạo trùng hoặc xác định được kết quả của lần gọi trước.

Một số nguyên tắc thiết kế:

1. **Dùng định danh ổn định:** xác định tài nguyên bằng khóa nghiệp vụ hoặc tên ổn định thay vì tạo tên mới ở mỗi lần chạy.
2. **Kiểm tra trạng thái trước khi thay đổi:** nếu tài nguyên đã đạt trạng thái yêu cầu, không thực hiện lại tác dụng phụ không cần thiết.
3. **Dùng thao tác đặt trạng thái:** ưu tiên “đảm bảo số lượng bằng 3” hơn “tăng số lượng thêm 1” khi mục tiêu là quản lý trạng thái cuối.
4. **Dùng idempotency key khi API hỗ trợ:** cùng một yêu cầu logic gửi lại với cùng khóa có thể được API nhận diện là một thao tác.
5. **Phân biệt lỗi tạm thời và lỗi cấu hình:** chỉ retry timeout, throttling hoặc lỗi tạm thời theo chính sách; lỗi xác thực hay dữ liệu sai cần được xử lý nguyên nhân.
6. **Đặt giới hạn retry và backoff:** tránh gửi yêu cầu liên tục gây quá tải hoặc làm trầm trọng sự cố.
7. **Ghi log có định danh tương quan:** lưu mã lần chạy, tài nguyên, thao tác và kết quả để điều tra khi một bước thất bại.

Idempotency key không phải cơ chế phổ quát. API phải hỗ trợ và quy định phạm vi, thời hạn lưu khóa cũng như cách xử lý khi cùng khóa được gửi với payload khác. Nếu API không có tính năng này, ứng dụng gọi phải thiết kế bước kiểm tra và xử lý trùng phù hợp.

## Kiểm thử tính lặp và hội tụ

Một bộ kiểm thử có ích cần bao phủ nhiều trạng thái, thay vì chỉ chạy thành công một lần. Có thể tổ chức ma trận như sau:

| Tình huống | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Triển khai lần đầu | Áp dụng cấu hình trên môi trường mới | Tài nguyên cần thiết được tạo, không có tài nguyên ngoài phạm vi |
| Chạy lại không đổi đầu vào | Chạy plan/apply lần thứ hai | Plan không có thay đổi ngoài dự kiến; không phát sinh tài nguyên hoặc tác dụng phụ trùng |
| Thay đổi đầu vào có chủ đích | Đổi một biến được hỗ trợ | Plan chỉ ra thay đổi đúng phạm vi và không làm mất tài nguyên không liên quan |
| Drift thuộc quyền sở hữu của IaC | Sửa một thuộc tính kiểm thử từ bên ngoài | Plan phát hiện sai lệch và đề xuất hội tụ về trạng thái mong muốn |
| Drift được giao cho hệ thống khác | Sửa thuộc tính đã xác định là do bên khác quản lý | IaC xử lý theo ranh giới sở hữu đã thiết kế, không ghi đè ngoài ý muốn |
| Thất bại giữa chừng | Mô phỏng lỗi ở một bước có thể khôi phục | Retry nhận diện phần đã hoàn tất và tiếp tục an toàn |
| Dữ liệu đầu vào không hợp lệ | Truyền giá trị sai kiểu hoặc ngoài phạm vi | Validation dừng trước khi thay đổi hạ tầng |
| Hai lần chạy đồng thời | Khởi động hai pipeline trên cùng state | State lock hoặc cơ chế điều phối ngăn cập nhật xung đột |

Với Terraform, một chu trình kiểm tra cơ bản có thể gồm:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -detailed-exitcode
```

Sau khi apply một thay đổi đã được review, chạy lại `terraform plan -detailed-exitcode` với cùng đầu vào. Mã thoát `0` là tín hiệu không còn thay đổi được đề xuất; mã `2` cần được xem xét; mã `1` cho biết có lỗi. Trong CI/CD, cần xử lý ba mã này riêng biệt thay vì coi mọi mã khác `0` là cùng một trạng thái.

Kiểm thử drift có thể dùng plan thông thường để xem Terraform muốn điều chỉnh tài nguyên theo cấu hình. `terraform plan -refresh-only` giúp xem các khác biệt giữa state và đối tượng từ xa mà không đề xuất thay đổi hạ tầng để khớp cấu hình. Nếu muốn cập nhật state theo trạng thái từ xa, phải review và áp dụng kế hoạch refresh-only theo quy trình của nhóm. Hãy chọn đúng loại plan cho câu hỏi cần trả lời.

Các bài kiểm thử cần chạy trên môi trường thử nghiệm với quyền và dữ liệu phù hợp. Nếu test tạo tài nguyên có chi phí hoặc cần thời gian chờ, phải có bước dọn dẹp được kiểm soát và xác nhận rằng tài nguyên đã được thu hồi.

## Đưa kiểm tra vào CI/CD

Pipeline có thể thực hiện các bước sau cho mỗi thay đổi IaC:

```text
Commit / Pull Request
        |
        v
Kiểm tra định dạng và cú pháp
        |
        v
Validation và kiểm tra chính sách
        |
        v
Tạo plan và lưu kết quả có kiểm soát
        |
        v
Review phạm vi thay đổi
        |
        v
Phê duyệt theo môi trường
        |
        v
Apply
        |
        v
Plan lại để xác nhận trạng thái ổn định
```

Pipeline nên giữ nguyên các đầu vào đã được review giữa bước plan và apply, dùng backend state có khóa và kiểm soát quyền, đồng thời hạn chế quyền ghi state cho các job cần thiết. Không chạy hai pipeline cùng thay đổi một state nếu không có cơ chế khóa hoặc điều phối đáng tin cậy.

Sau apply, có thể tạo một plan xác nhận để phát hiện khác biệt còn lại. Nếu plan vẫn có thay đổi, pipeline cần lưu kết quả và chuyển sang xử lý hoặc review thay vì tự động lặp vô hạn. Một số tài nguyên có độ trễ nhất quán hoặc trạng thái phụ thuộc bên ngoài; khi đó cần chính sách retry có giới hạn, thời gian chờ và tiêu chí thành công cụ thể.

Việc chạy lại pipeline thủ công cũng cần an toàn. Người vận hành phải biết lần chạy trước đã thực hiện đến đâu, state nào được cập nhật, tài nguyên nào đã tồn tại và liệu thao tác bên ngoài có được thực hiện hay chưa. Log, plan, state và mã tương quan giúp xác định điều đó.

## Những giới hạn cần hiểu khi đánh giá

Plan không có thay đổi là tín hiệu tốt nhưng không phải bằng chứng tuyệt đối về toàn bộ hệ thống. Terraform chỉ có thể đối chiếu những gì cấu hình, state, provider và API của nó quan sát được. Các dịch vụ bên ngoài, tác dụng phụ của script, dữ liệu ứng dụng và những thay đổi không được provider đọc có thể nằm ngoài phạm vi kiểm tra.

Tính lặp cũng không loại bỏ nhu cầu bảo vệ dữ liệu. Một cấu hình có thể lặp an toàn khi tạo tài nguyên nhưng vẫn có thể xóa dữ liệu nếu thay đổi đầu vào làm tài nguyên bị thay thế hoặc hủy. Cần xem kỹ các hành động destroy/replace, chính sách lưu giữ, backup và cơ chế bảo vệ tài nguyên trước khi apply.

Cuối cùng, idempotence không đồng nghĩa với “không bao giờ có thay đổi”. Khi trạng thái mong muốn thay đổi, một plan có thay đổi là đúng. Tiêu chí là cùng một ý định và cùng đầu vào phải cho kết quả có thể dự đoán; sau khi trạng thái mong muốn đã đạt, việc chạy lại không tạo ra thay đổi hoặc tác dụng phụ ngoài ý muốn.

## Checklist đánh giá một cấu hình

Trước khi đưa cấu hình IaC vào quy trình triển khai thường xuyên, hãy kiểm tra:

- Tên và khóa tài nguyên có ổn định giữa các lần chạy không?
- Cùng đầu vào có tạo ra cùng giá trị dẫn xuất không?
- Tài nguyên đã tồn tại có được nhận diện thay vì tạo bản sao không?
- Tham chiếu và state có xác định đúng tài nguyên được quản lý không?
- Có script, provisioner hoặc API call nào tạo tác dụng phụ lặp lại không?
- Sau apply thành công, lần plan kế tiếp có rỗng hoặc chỉ có thay đổi đã giải thích được không?
- Khi có drift, công cụ có phát hiện và xử lý theo ranh giới sở hữu không?
- Khi apply thất bại giữa chừng, retry có thể tiếp tục mà không tạo trùng hoặc mất dữ liệu không?
- Pipeline có khóa state, giới hạn retry và lưu dấu vết để review không?
- Các hành động thay thế hoặc xóa tài nguyên có được kiểm tra và bảo vệ phù hợp không?

Đánh giá tính lặp bằng nhiều lần thực thi liên tiếp giúp phát hiện sớm cấu hình không ổn định, tác dụng phụ khó kiểm soát và ranh giới sở hữu chưa rõ. Khi cấu hình vừa có thể chạy lại an toàn vừa có khả năng hội tụ theo trạng thái mong muốn, nhóm có nền tảng vững chắc để tái tạo môi trường nhất quán và vận hành IaC tin cậy trong CI/CD.
