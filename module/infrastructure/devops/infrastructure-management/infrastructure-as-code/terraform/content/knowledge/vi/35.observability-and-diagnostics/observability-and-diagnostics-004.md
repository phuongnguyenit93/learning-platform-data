# Xử lý lỗi API giới hạn tần suất, timeout và tính nhất quán cuối cùng

Khi Terraform tạo hoặc cập nhật hạ tầng, provider gửi yêu cầu đến API của nền tảng đám mây hoặc dịch vụ bên ngoài. Những yêu cầu này có thể bị từ chối do vượt giới hạn tần suất, hết thời gian chờ, hoặc đọc được dữ liệu cũ trong lúc hệ thống đang đồng bộ thay đổi. Vì vậy, một lần `terraform apply` thất bại chưa chắc có nghĩa là tài nguyên chưa được tạo; ngược lại, một lần apply thành công cũng không bảo đảm mọi API đọc liên quan đã nhìn thấy trạng thái mới ngay lập tức.

Trong module Terraform, khả năng chẩn đoán các tình huống này giúp người vận hành phân biệt lỗi tạm thời với lỗi cấu hình, đặt giới hạn chờ phù hợp và khôi phục state an toàn. Cần xem xét cả vòng đời của tài nguyên, cơ chế retry của provider, mức độ song song của một lần apply và các pipeline khác cùng sử dụng API.

## 1. Hiểu ba nhóm sự cố thường gặp

### Giới hạn tần suất API

Nhà cung cấp dịch vụ thường giới hạn số yêu cầu trong một khoảng thời gian hoặc số thao tác đồng thời. Giới hạn có thể áp dụng theo tài khoản, project, tenant, vùng, loại API, người dùng hoặc token. Khi vượt ngưỡng, API có thể trả về HTTP `429 Too Many Requests`, đôi khi kèm header `Retry-After`. Một số nền tảng dùng mã lỗi riêng hoặc trả về `403` hay `503` cho tình huống throttling, vì vậy cần đọc cả mã lỗi và nội dung phản hồi.

Terraform xây dựng đồ thị phụ thuộc và có thể thực hiện nhiều thao tác độc lập đồng thời. Nếu một module tạo hàng trăm resource, các request được gửi dồn dập có thể vượt quota dù từng resource riêng lẻ hợp lệ. Những pipeline khác hoặc người vận hành chạy cùng lúc cũng có thể tiêu thụ chung quota.

### Timeout

Timeout xảy ra khi một bước không hoàn tất trong thời gian cho phép. Có thể API không phản hồi, kết nối mạng bị gián đoạn, dịch vụ nền tảng đang xử lý lâu, hoặc Terraform không nhận được kết quả cuối cùng trước giới hạn của provider hay pipeline.

Điểm cần chú ý là timeout không chứng minh thao tác phía máy chủ đã thất bại. Ví dụ, API đã nhận yêu cầu tạo database và bắt đầu xử lý, nhưng phản hồi bị mất trên đường truyền. Terraform nhìn thấy timeout trong khi database vẫn có thể được tạo thành công sau đó. Chạy lại ngay mà không kiểm tra có thể tạo thao tác trùng hoặc gây xung đột tên.

### Tính nhất quán cuối cùng

Một số hệ thống phân tán cập nhật dữ liệu qua nhiều thành phần. Sau khi API ghi trả về thành công, một API đọc khác có thể chưa thấy thay đổi ngay lập tức. Đây là tính nhất quán cuối cùng (eventual consistency): các bản sao hoặc chỉ mục sẽ hội tụ về cùng trạng thái sau một khoảng thời gian.

Ví dụ, Terraform tạo một IAM role thành công, nhưng truy vấn danh sách role hoặc một dịch vụ khác sử dụng role đó chưa nhìn thấy đối tượng mới. Một data source đọc ngay sau thao tác tạo có thể nhận lỗi không tìm thấy, dù tài nguyên đã tồn tại. Đây có thể là độ trễ lan truyền dữ liệu, không phải dependency bị thiếu.

| Nhóm sự cố | Dấu hiệu thường thấy | Câu hỏi chẩn đoán đầu tiên |
| --- | --- | --- |
| Rate limit / throttling | `429`, `TooManyRequests`, `Throttling`, `Rate exceeded` hoặc thông báo tương đương | Có bao nhiêu request đồng thời và những tiến trình nào đang dùng chung quota? |
| Timeout | `context deadline exceeded`, request timeout, polling timeout hoặc mất kết nối | Request đã đến dịch vụ chưa và thao tác phía máy chủ có thể vẫn đang chạy không? |
| Eventual consistency | Tạo thành công nhưng lần đọc kế tiếp trả `NotFound`, dữ liệu cũ hoặc trạng thái chưa sẵn sàng | API đọc có độ trễ lan truyền và provider có cơ chế chờ trạng thái không? |

Các thông báo chỉ là dấu hiệu để định hướng. Hãy kiểm tra mã lỗi cụ thể của dịch vụ, request ID, thời điểm xảy ra và log của provider trước khi kết luận nguyên nhân.

## 2. Giảm áp lực lên API khi Terraform chạy song song

Terraform mặc định có thể thực hiện tối đa 10 thao tác trong đồ thị cùng lúc. Có thể giảm số thao tác đồng thời bằng tùy chọn `-parallelism`:

```bash
terraform plan -out=tfplan
terraform apply -parallelism=4 tfplan
```

Giảm từ mức mặc định xuống 4 giúp phân tán tải trong một lần apply. Đây là biện pháp vận hành hữu ích khi API có quota thấp hoặc module tạo nhiều tài nguyên độc lập. Hãy thử với một giá trị nhỏ, quan sát tỷ lệ throttling và thời gian triển khai, rồi điều chỉnh dần.

`-parallelism` giới hạn số graph operation đang chạy đồng thời trong tiến trình Terraform đó. Nó không đặt giới hạn chính xác cho số HTTP request mà một provider phát ra bên trong một operation, cũng không kiểm soát các pipeline khác. Nếu nhiều workspace hoặc nhóm dùng chung quota, cần phối hợp giới hạn concurrency ở CI/CD, lịch triển khai hoặc cơ chế điều phối của tổ chức.

State lock cũng không phải bộ giới hạn tần suất API. Khóa state ngăn nhiều tiến trình cùng sửa một state được bảo vệ tại một thời điểm; các state khác nhau vẫn có thể gửi request đồng thời đến cùng API. Vì vậy, một hệ thống có khóa state đúng vẫn có thể bị throttling.

Trước khi giảm song song, xem xét cấu trúc module và quan hệ phụ thuộc. Không thêm `depends_on` tùy tiện chỉ để tuần tự hóa toàn bộ hệ thống: điều đó làm mất khả năng chạy song song, kéo dài thời gian apply và che khuất quan hệ thực giữa các tài nguyên. Dùng `-parallelism` hoặc concurrency control ở pipeline để giới hạn tải có chủ đích.

## 3. Retry, backoff và cách phân loại lỗi

Retry phù hợp với lỗi tạm thời mà thao tác có thể thử lại an toàn. Cơ chế phổ biến là exponential backoff: tăng dần thời gian chờ sau mỗi lần thất bại, thường thêm jitter (độ lệch ngẫu nhiên) để nhiều client không cùng gửi lại vào một thời điểm. Nếu phản hồi có `Retry-After`, client nên tôn trọng hướng dẫn đó trong giới hạn chính sách của mình.

| Loại phản hồi | Cách xử lý thường phù hợp |
| --- | --- |
| `429` hoặc mã throttling của nhà cung cấp | Chờ theo `Retry-After` nếu có; retry với backoff và giới hạn số lần thử |
| `408`, lỗi kết nối tạm thời hoặc một số lỗi `5xx` | Có thể retry có giới hạn nếu thao tác an toàn và provider xác định đây là lỗi tạm thời |
| `400` do cấu hình hoặc tham số sai | Sửa đầu vào; retry cùng request thường không giải quyết được |
| `401` hoặc `403` do xác thực và quyền | Kiểm tra credential, identity, policy và phạm vi quyền; không lặp vô hạn |
| `404` ngay sau thao tác tạo | Xác minh độ trễ nhất quán cuối cùng và hành vi API; không mặc định mọi `404` đều là lỗi tạm thời |
| Xung đột tên hoặc tài nguyên đã tồn tại | Đối chiếu tài nguyên từ xa với state; xác định cần import, sửa cấu hình hay xử lý xung đột |

Provider Terraform thường có cơ chế retry và polling riêng. Cách cấu hình, loại lỗi được retry, thời gian chờ và số lần thử phụ thuộc vào từng provider và từng resource. Hãy đọc tài liệu của đúng phiên bản provider đang khóa trong `required_providers` và kiểm tra changelog khi nâng phiên bản. Không giả định một thuộc tính retry có tên giống nhau tồn tại ở mọi provider.

Không nên bọc mọi lệnh Terraform trong một vòng lặp retry vô hạn. Nếu lỗi là sai quyền hoặc cấu hình, chạy lại chỉ tạo thêm tải và làm chậm chẩn đoán. Nếu API đã tạo tài nguyên nhưng phản hồi bị mất, retry ở tầng lệnh có thể tạo ra tình huống trùng lặp. Cần để provider xử lý retry cho request mà nó hiểu được, còn người vận hành đánh giá lại trạng thái sau lỗi không rõ kết quả.

## 4. Đặt timeout đúng tầng

Timeout có nhiều tầng và mỗi tầng kiểm soát một phần khác nhau:

1. **Timeout kết nối hoặc request:** giới hạn thời gian mở kết nối hoặc chờ một phản hồi API. Thường được quản lý bởi SDK hoặc cấu hình provider.
2. **Timeout thao tác resource:** giới hạn tổng thời gian tạo, cập nhật hoặc xóa một resource, có thể bao gồm polling đến khi dịch vụ báo trạng thái hoàn tất.
3. **Timeout của pipeline:** giới hạn thời gian job CI/CD hoặc phiên chạy Terraform được phép tồn tại.
4. **Timeout chờ khóa state:** giới hạn thời gian chờ lấy state lock; không kéo dài request API hay thời gian tạo resource.

Một số resource hỗ trợ block `timeouts`. Ví dụ dưới đây dùng `aws_instance`, resource có hỗ trợ các giới hạn create, update và delete:

```hcl
resource "aws_instance" "worker" {
  ami           = var.ami_id
  instance_type = var.instance_type

  timeouts {
    create = "30m"
    update = "20m"
    delete = "20m"
  }
}
```

Block này cho provider thêm thời gian hoàn tất thao tác resource. Nó không tự sửa lỗi mạng, không tăng quota API và không bảo đảm dịch vụ sẽ thành công sau 30 phút. Hỗ trợ `timeouts` và các thao tác được phép đặt thời gian chờ là đặc điểm của từng resource; nếu schema của resource không hỗ trợ block đó, Terraform sẽ báo lỗi cấu hình. Luôn kiểm tra tài liệu resource của phiên bản provider đang dùng.

`-lock-timeout=5m` chỉ điều khiển thời gian Terraform chờ lấy state lock:

```bash
terraform apply -lock-timeout=5m
```

Không tăng `-lock-timeout` để xử lý throttling hoặc timeout từ API. Tương tự, tăng timeout của resource không giúp ích khi credential sai hoặc API liên tục từ chối vì vượt quota. Chọn đúng tầng giúp giới hạn chờ có ý nghĩa và làm log dễ phân tích hơn.

## 5. Xử lý eventual consistency trong đồ thị Terraform

Terraform dùng dependency graph để quyết định thứ tự thao tác. Tham chiếu trực tiếp thuộc tính resource thường tạo dependency ngầm:

```hcl
resource "aws_iam_role" "app" {
  name               = "app-runtime"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name
}
```

Trong ví dụ, tham chiếu `aws_iam_role.app.name` khiến Terraform tạo role trước instance profile. Tuy nhiên, dependency chỉ bảo đảm thứ tự thao tác theo đồ thị; nó không buộc mọi API đọc ở mọi thành phần của nền tảng phải nhìn thấy thay đổi ngay sau khi API tạo trả về.

Nếu một resource phụ thuộc vào tài nguyên khác nhưng không có tham chiếu trực tiếp để thể hiện quan hệ đó, có thể dùng `depends_on`:

```hcl
resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = var.app_policy_arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name

  # Chỉ thêm khi còn một quan hệ phụ thuộc thực sự chưa được biểu diễn.
  depends_on = [aws_iam_role_policy_attachment.app]
}
```

`depends_on` bổ sung thứ tự trong graph. Nó không phải lệnh chờ API đồng bộ và không làm tăng độ tin cậy của một endpoint đọc. Nếu API cần thời gian lan truyền, hãy kiểm tra provider có polling hoặc retry phù hợp không; nếu provider chưa xử lý tình huống đó, cân nhắc một bước chờ có giới hạn như giải pháp tạm thời.

Trong một số trường hợp, resource `time_sleep` của HashiCorp Time provider có thể tạo khoảng chờ tường minh:

```hcl
resource "time_sleep" "wait_for_role" {
  create_duration = "20s"
  depends_on      = [aws_iam_role.app]
}

resource "aws_iam_instance_profile" "app" {
  name = "app-runtime"
  role = aws_iam_role.app.name

  depends_on = [time_sleep.wait_for_role]
}
```

Khoảng chờ cố định chỉ là biện pháp dự phòng. Nếu hệ thống đồng bộ trong 2 giây, 20 giây gây chậm không cần thiết; nếu hệ thống cần 45 giây, 20 giây vẫn chưa đủ. Ưu tiên cơ chế waiter/polling dựa trên trạng thái thực tế do provider cung cấp. Chỉ dùng `time_sleep` khi đã xác nhận lỗi do độ trễ lan truyền, chọn khoảng chờ có giới hạn, và ghi rõ lý do trong cấu hình để có thể xem xét lại.

Data source cũng cần được xem xét theo thời điểm đọc. Terraform có thể đọc data source trong giai đoạn plan nếu các đầu vào đã biết, hoặc trì hoãn đến apply nếu nó phụ thuộc vào giá trị chỉ có sau khi tạo resource. Nếu API đọc chưa thấy đối tượng mới, data source có thể thất bại dù dependency graph đúng. Hãy xác định data source được đọc ở giai đoạn nào, đầu vào nào chưa biết và API nào đang trả dữ liệu cũ.

## 6. Khôi phục sau timeout hoặc apply thất bại

Khi apply thất bại giữa một thao tác API, trước hết cần xác định trạng thái thực tế của tài nguyên từ phía nhà cung cấp. Đừng mặc định Terraform đã không tạo gì chỉ vì terminal báo timeout. Thực hiện quy trình sau:

1. Ghi lại địa chỉ resource trong Terraform, thời điểm lỗi, thông báo lỗi, request ID và thao tác đang chạy.
2. Kiểm tra console, API hoặc công cụ CLI của nhà cung cấp để biết thao tác đã hoàn tất, đang chạy hay đã thất bại.
3. Đọc log provider và log dịch vụ theo request ID; phân biệt lỗi throttling, timeout mạng, lỗi xác thực và lỗi lan truyền trạng thái.
4. Chạy một plan mới để xem Terraform hiện quan sát được gì. Đọc kỹ các hành động create, update, replace và delete trước khi apply lại.
5. Nếu tài nguyên đã tồn tại từ xa nhưng chưa được quản lý trong state, xác minh đúng ID và địa chỉ resource rồi import theo quy trình của module.
6. Nếu thao tác vẫn đang chạy, chờ trạng thái ổn định và refresh/plan lại trước khi quyết định bước tiếp theo.

Ví dụ, nếu API tạo một security group nhưng phản hồi bị mất, state có thể chưa ghi nhận ID của security group đó. Một lần apply tiếp theo có thể thử tạo lại và gặp lỗi trùng tên. Khi đó cần đối chiếu tài nguyên từ xa, cấu hình và state; nếu đối tượng đúng là tài nguyên cần quản lý, import nó vào địa chỉ Terraform thích hợp trước khi tiếp tục.

Không chỉnh sửa trực tiếp file state để tự thêm ID, và không dùng `terraform state rm` như cách chữa lỗi chung. Những thao tác state có thể làm Terraform mất liên kết với tài nguyên thật hoặc dẫn đến tạo/xóa ngoài ý muốn. Hãy dùng quy trình import và state management được kiểm soát, sao lưu state theo chính sách của nhóm và xem xét plan sau mỗi thay đổi.

Khi cần đồng bộ lại thông tin đã có từ API, có thể dùng refresh-only plan để xem các thay đổi bên ngoài ảnh hưởng đến state như thế nào:

```bash
terraform plan -refresh-only
```

Chỉ áp dụng refresh-only sau khi đã hiểu các thay đổi được đề xuất. Refresh cập nhật góc nhìn của Terraform về tài nguyên từ xa; nó không sửa cấu hình sai, không làm API hội tụ nhanh hơn và không thay thế bước import khi một resource chưa có trong state.

## 7. Thu thập log và dấu vết chẩn đoán

Khi lỗi khó tái hiện, bật log Terraform trong một lần chạy có kiểm soát. Ví dụ trên shell kiểu POSIX:

```bash
export TF_LOG=DEBUG
export TF_LOG_PATH=./terraform-debug.log
terraform apply -parallelism=4
```

Trong PowerShell, thiết lập biến môi trường cho phiên hiện tại như sau:

```powershell
$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = ".\terraform-debug.log"
terraform apply -parallelism=4
```

Log chi tiết có thể chứa URL endpoint, tên tài nguyên, dữ liệu request hoặc thông tin nhạy cảm tùy provider. Hạn chế người có quyền truy cập, rà soát và che credential/token trước khi chia sẻ, rồi tắt biến log sau khi điều tra. Không đưa file log thô vào issue công khai hoặc kho mã nguồn.

Khi ghi nhận sự cố, nên lưu các thông tin sau:

- Phiên bản Terraform CLI và phiên bản provider đã khóa.
- Workspace, account/project, region và địa chỉ resource liên quan.
- Thời điểm bắt đầu, thời điểm lỗi, thời gian thao tác đã chạy.
- Mã HTTP hoặc mã lỗi riêng của dịch vụ, request/correlation ID và thông báo đã được làm sạch bí mật.
- Giá trị `-parallelism`, số pipeline triển khai đồng thời và thay đổi gần nhất trong module.
- Trạng thái tài nguyên ở phía dịch vụ và kết quả plan sau sự cố.

Những dữ liệu này giúp so sánh sự cố giữa các lần chạy và xác định liệu giới hạn quota, thời gian xử lý hay độ trễ đồng bộ có thay đổi theo tải hay không.

## 8. Quy trình phòng ngừa và vận hành

Một quy trình triển khai có kiểm soát nên kết hợp các biện pháp sau:

| Khu vực | Thực hành đề xuất | Kết quả cần quan sát |
| --- | --- | --- |
| Thiết kế module | Khai báo dependency qua tham chiếu; tránh tạo quá nhiều resource không cần thiết | Đồ thị dễ hiểu, ít request thừa |
| Tải API | Chọn `-parallelism` phù hợp; điều phối concurrency giữa pipeline dùng chung quota | Tỷ lệ throttling giảm mà thời gian triển khai vẫn chấp nhận được |
| Retry | Dùng retry/backoff có giới hạn theo hướng dẫn provider; tôn trọng `Retry-After` khi có | Lỗi tạm thời được phục hồi mà không retry vô hạn |
| Timeout | Đặt timeout resource theo thời gian xử lý thực tế; giữ timeout pipeline đủ rộng | Thao tác có thời gian hoàn tất hợp lý và kết thúc rõ ràng khi vượt giới hạn |
| Eventual consistency | Ưu tiên waiter/polling theo trạng thái; dùng khoảng chờ cố định chỉ khi có căn cứ | Resource phụ thuộc chỉ tiếp tục khi điều kiện cần đã đạt |
| Khôi phục | Đối chiếu API với state trước khi chạy lại; import tài nguyên đã tồn tại nếu phù hợp | Không tạo trùng hoặc làm mất quản lý tài nguyên |
| Quan sát | Lưu request ID, provider version, thời điểm và log đã làm sạch | Có đủ dấu vết để tìm nguyên nhân và so sánh các lần chạy |

Trước mỗi thay đổi lớn, tạo plan và xem xét số lượng thao tác, các resource bị thay thế và các dependency. Khi một lần apply gặp lỗi API, xác định loại lỗi và trạng thái từ xa trước khi quyết định retry. Sau khi khôi phục, theo dõi các lần chạy tiếp theo để biết biện pháp giảm song song, timeout hoặc waiter có thực sự giải quyết nguyên nhân hay chỉ trì hoãn biểu hiện.

## 9. Bài tập tình huống

Một pipeline triển khai 80 resource độc lập vào cùng một project. Apply thường thất bại với thông báo throttling khi chạy vào giờ cao điểm. Một nhóm khác cũng triển khai vào project đó. Trong một lần chạy khác, Terraform báo timeout khi tạo một role; sau đó API đọc trả về `NotFound`, nhưng vài chục giây sau role xuất hiện trong console.

Hãy phân tích và đề xuất cách xử lý:

1. Những bằng chứng nào giúp xác nhận lỗi đầu tiên là giới hạn tần suất thay vì lỗi cấu hình?
2. Bạn sẽ thử mức `-parallelism` nào trước, và đo lường những chỉ số nào để chọn giá trị tiếp theo?
3. Vì sao chỉ giảm song song của pipeline hiện tại có thể chưa giải quyết hết vấn đề khi nhóm khác vẫn triển khai?
4. Với lần tạo role bị timeout, cần kiểm tra những gì trước khi chạy apply lại?
5. `depends_on` có bảo đảm API đọc nhìn thấy role ngay sau khi tạo không? Hãy giải thích và nêu cách xử lý phù hợp nếu provider chưa có waiter cần thiết.
6. Khi nào nên import tài nguyên vào state, và vì sao không nên sửa state bằng tay?

Một phương án tốt phải giải quyết cả tải API, thời gian chờ, độ trễ đồng bộ và trạng thái quản lý tài nguyên. Không có một giá trị timeout hoặc `-parallelism` phù hợp cho mọi hệ thống; các giá trị cần dựa trên quota, thời gian xử lý thực tế, số pipeline dùng chung và hành vi của provider.
