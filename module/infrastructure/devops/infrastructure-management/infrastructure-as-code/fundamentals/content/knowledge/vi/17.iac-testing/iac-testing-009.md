# Kiểm tra tính lũy đẳng và phát hiện lần chạy sau vẫn tạo thay đổi

Một cấu hình Infrastructure as Code (IaC) tốt cần có khả năng hội tụ về trạng thái mong muốn. Sau khi áp dụng thành công, nếu cấu hình, đầu vào và môi trường không thay đổi, lần chạy tiếp theo không nên đề xuất những thay đổi tài nguyên ngoài dự kiến. Đây là cách thực tế để kiểm tra tính lũy đẳng (idempotency) và phát hiện những cấu hình khiến hệ thống liên tục tạo, cập nhật hoặc thay thế tài nguyên.

Một lần apply thành công chưa đủ chứng minh cấu hình lũy đẳng. Tài nguyên có thể được tạo đúng ở lần đầu nhưng lần plan sau vẫn đề xuất cập nhật vì giá trị đầu vào thay đổi theo thời gian, provider chuẩn hóa dữ liệu khác với cấu hình, một hệ thống bên ngoài ghi đè thuộc tính hoặc script có tác động phụ. Nếu không kiểm tra lần chạy lặp lại, những thay đổi này có thể gây deploy lặp, phát sinh chi phí, làm gián đoạn dịch vụ hoặc khiến pipeline không bao giờ đạt trạng thái ổn định.

Trong module DEVOPS_IAC_FUNDAMENTALS, kiểm thử tính lũy đẳng giúp xác minh mã IaC có thể tái sử dụng an toàn, phát hiện drift và bảo đảm quy trình CI/CD không liên tục tạo thay đổi khi không có yêu cầu mới.

## 1. Tính lũy đẳng trong IaC là gì?

Một thao tác được gọi là lũy đẳng khi thực hiện nhiều lần với cùng điều kiện sẽ đưa hệ thống về cùng một kết quả như thực hiện một lần. Trong IaC, điều này có nghĩa công cụ liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn và chỉ thay đổi những gì thực sự cần thiết.

Giả sử cấu hình yêu cầu:

- Một mạng có dải địa chỉ xác định.
- Hai subnet với tên và vùng cố định.
- Một nhóm máy chủ có số lượng và kích thước đã khai báo.
- Một chính sách truy cập chỉ cho phép các cổng cần thiết.

Sau lần apply đầu tiên, những tài nguyên này đã tồn tại và có thuộc tính đúng. Nếu không có thay đổi nào ở cấu hình, đầu vào hoặc môi trường, lần plan tiếp theo nên cho biết không có thay đổi cần áp dụng.

Với Terraform, dấu hiệu phổ biến của trạng thái ổn định là plan thông thường báo không có thay đổi. Điều này không có nghĩa Terraform không thực hiện bất kỳ thao tác đọc nào: Terraform vẫn có thể refresh state và đọc data source để kiểm tra thực tế. Điều cần xác minh là những lần đọc đó không dẫn đến thay đổi tài nguyên ngoài dự kiến.

### 1.1. Lũy đẳng không có nghĩa là mọi lệnh đều không làm gì

Lần chạy đầu tiên có thể tạo tài nguyên. Lần chạy sau có thể cập nhật tài nguyên nếu mã hoặc đầu vào đã thay đổi hợp lệ. Tính lũy đẳng chỉ yêu cầu rằng khi cùng một trạng thái mong muốn được áp dụng trên cùng điều kiện, các lần chạy tiếp theo không tiếp tục tạo ra thay đổi không cần thiết.

Một số quy trình còn có thể thực hiện tác động phụ có chủ đích như gửi thông báo hoặc tạo báo cáo. Những tác động đó cần được thiết kế riêng để tránh lặp không mong muốn; không nên nhầm chúng với việc Terraform quản lý vòng đời resource.

### 1.2. Ba lớp cần ổn định

| Lớp | Điều cần ổn định | Dấu hiệu không ổn định |
| --- | --- | --- |
| Cấu hình IaC | Giá trị mong muốn và cách tạo tài nguyên | Giá trị thay đổi theo thời gian hoặc thứ tự không ổn định |
| Trạng thái nền tảng | Thuộc tính thực tế của tài nguyên | Hệ thống khác liên tục ghi đè hoặc dịch vụ tự chuẩn hóa |
| Quy trình thực thi | Dependency, script, provider và đầu vào | Mỗi lần chạy dùng phiên bản, credential hoặc dữ liệu khác nhau |

Một lần chạy lặp lại có thể tạo diff ở bất kỳ lớp nào. Vì vậy, khi điều tra cần xác định diff đến từ cấu hình, state, provider, API hay một tác nhân bên ngoài.

## 2. Kiểm thử lũy đẳng bằng lần chạy thứ hai

Một bài kiểm thử cơ bản có hai lần áp dụng và một lần kiểm tra kế hoạch sau đó:

1. Khởi tạo môi trường thử nghiệm sạch với phiên bản công cụ và dependency đã khóa.
2. Chạy plan và apply lần đầu để tạo hạ tầng.
3. Đợi tài nguyên hoàn tất khởi tạo và đạt trạng thái sẵn sàng.
4. Chạy plan lần thứ hai với cùng mã và cùng đầu vào.
5. Xác minh plan không đề xuất thay đổi tài nguyên.
6. Lặp lại kiểm tra trong một lần chạy độc lập để loại trừ khác biệt do cache hoặc trạng thái runner.

Nếu lần plan thứ hai vẫn có thay đổi, bài kiểm thử cần thất bại và lưu lại plan để điều tra. Không tự động apply những thay đổi lặp này chỉ để pipeline chuyển sang màu xanh.

### 2.1. Ví dụ với Terraform

~~~bash
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate

# Lần chạy đầu
terraform plan -out=first.tfplan
terraform apply first.tfplan

# Chờ tài nguyên sẵn sàng và hoàn tất các bước bootstrap cần thiết

# Kiểm tra lần chạy tiếp theo
terraform plan -detailed-exitcode -out=second.tfplan
~~~

Tùy chọn detailed-exitcode giúp CI phân biệt ba kết quả:

| Mã thoát | Ý nghĩa | Diễn giải trong kiểm thử lũy đẳng |
| --- | --- | --- |
| 0 | Plan thành công và không có thay đổi | Đạt điều kiện không có diff |
| 1 | Lỗi khi tạo plan | Bài kiểm thử không hợp lệ hoặc có lỗi cần xử lý |
| 2 | Plan thành công nhưng có thay đổi | Chưa đạt; cần phân tích diff |

Trong CI, mã thoát 2 là tín hiệu rằng lần chạy tiếp theo vẫn có thay đổi. Cần lưu plan và log an toàn để phân tích. Trên PowerShell, mã thoát của chương trình native có thể được đọc qua biến LASTEXITCODE; cần kiểm tra đúng mã này thay vì chỉ dựa vào trạng thái của pipeline PowerShell.

### 2.2. Chỉ so sánh khi điều kiện thực sự giống nhau

Kết quả kiểm thử chỉ có ý nghĩa khi lần chạy thứ hai dùng cùng:

- Commit hoặc nội dung mã IaC.
- Phiên bản CLI, provider và module.
- Backend, workspace và state.
- Biến đầu vào, biến môi trường và dữ liệu cấu hình.
- Danh tính thực thi và phạm vi quyền.
- Môi trường đích hoặc môi trường thử nghiệm tương đương.

Nếu một trong các yếu tố này thay đổi, plan có thể khác vì điều kiện đã thay đổi chứ không nhất thiết do cấu hình thiếu lũy đẳng. Pipeline nên ghi nhận metadata của mỗi lần chạy để hỗ trợ so sánh.

## 3. Phân biệt diff tài nguyên với hoạt động đọc

Không phải mọi dòng xuất hiện trong plan đều có nghĩa tài nguyên sẽ bị thay đổi.

Terraform có thể đọc lại data source hoặc refresh thuộc tính của resource. Những thao tác đọc có thể xuất hiện trong kế hoạch, đặc biệt khi giá trị đầu vào của một resource phụ thuộc vào kết quả đọc mới. Cần phân biệt:

- **Read:** đọc dữ liệu từ provider hoặc API.
- **No-op:** tài nguyên không cần thay đổi.
- **Update:** cập nhật thuộc tính tại chỗ.
- **Replace:** tạo tài nguyên mới và loại bỏ tài nguyên cũ.
- **Delete/Create:** xóa hoặc tạo tài nguyên theo kế hoạch.

Mục tiêu của kiểm thử lũy đẳng là không có thao tác thay đổi tài nguyên ngoài dự kiến. Một lần đọc data source không tự động là lỗi lũy đẳng. Tuy nhiên, nếu giá trị đọc được thay đổi liên tục và kéo theo update hoặc replace, cần điều tra nguồn dữ liệu đó.

## 4. Các nguyên nhân thường khiến lần chạy sau vẫn có thay đổi

### 4.1. Giá trị động thay đổi theo thời gian

Một nguyên nhân phổ biến là đưa thời điểm hiện tại hoặc giá trị ngẫu nhiên vào thuộc tính resource. Mỗi lần đánh giá cấu hình, giá trị có thể khác nên Terraform liên tục đề xuất cập nhật hoặc thay thế.

Ví dụ không phù hợp:

~~~hcl
resource "example_object" "deployment" {
  name      = "deployment-marker"
  timestamp = timestamp()
}
~~~

Hàm timestamp trả về thời điểm hiện tại. Khi được dùng trực tiếp trong một thuộc tính được quản lý, giá trị thay đổi qua các lần plan và tạo diff lặp lại.

Tương tự, hàm uuid tạo một giá trị mới khi được đánh giá. Nếu đưa giá trị đó vào thuộc tính resource mà không có cơ chế giữ ổn định, mỗi lần chạy có thể tạo thay đổi.

**Cách xử lý:**

- Chỉ lưu thời điểm hoặc định danh khi thực sự cần và xác định rõ vòng đời của nó.
- Tạo giá trị một lần ở bước khởi tạo rồi truyền vào như input ổn định.
- Dùng resource chuyên dụng của provider để giữ giá trị ngẫu nhiên trong state khi phù hợp.
- Nếu muốn tạo phiên bản mới, dùng một trigger có chủ đích như release ID hoặc checksum artifact.

Không nên dùng timestamp làm cách ép resource thay đổi ở mọi lần apply. Nếu mục tiêu là triển khai phiên bản mới, hãy dùng một giá trị phát hành ổn định và chỉ đổi khi phát hành thực sự thay đổi.

### 4.2. Danh sách hoặc thứ tự không ổn định

Một số API trả về danh sách theo thứ tự không được bảo đảm. Nếu cấu hình chuyển trực tiếp thứ tự đó vào thuộc tính resource, hai lần đọc có thể tạo diff dù tập giá trị không đổi.

Ví dụ, danh sách subnet hoặc zone được lấy từ một nguồn dữ liệu có thể đổi thứ tự. Nếu thứ tự không mang ý nghĩa, cần chuẩn hóa dữ liệu bằng cách sắp xếp theo khóa ổn định hoặc chuyển sang cấu trúc map/set phù hợp.

Với for_each, nên dùng key có ý nghĩa và ổn định như tên dịch vụ hoặc mã môi trường. Dùng chỉ số vị trí của danh sách làm định danh có thể khiến việc chèn hoặc sắp xếp lại phần tử làm thay đổi địa chỉ resource.

Ví dụ:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr = string
    zone = string
  }))
}

resource "example_subnet" "private" {
  for_each = var.subnets

  name = each.key
  cidr = each.value.cidr
  zone = each.value.zone
}
~~~

Key của map đóng vai trò định danh. Khi cần thêm subnet mới, các subnet cũ vẫn giữ địa chỉ resource nếu key của chúng không đổi.

### 4.3. Giá trị mặc định và chuẩn hóa của provider/API

Provider có thể gửi thuộc tính tới API, sau đó API trả về giá trị đã chuẩn hóa hoặc giá trị mặc định. Nếu cấu hình tiếp tục biểu diễn một giá trị khác với giá trị được đọc lại, lần plan sau có thể đề xuất sửa đi sửa lại.

Các tình huống thường gặp:

- API chuyển chuỗi rỗng thành null hoặc ngược lại.
- API chuẩn hóa chữ hoa/chữ thường.
- Provider đọc danh sách theo thứ tự khác với cấu hình.
- Thuộc tính mặc định được dịch vụ tự điền.
- Provider có lỗi so sánh hoặc diff suppression.
- Phiên bản provider khác nhau diễn giải cùng một thuộc tính khác nhau.

**Cách xử lý:**

1. Xác định chính xác thuộc tính nào xuất hiện trong diff.
2. Đọc giá trị trong plan, state và API để biết bên nào đang chuẩn hóa.
3. Kiểm tra tài liệu và ghi chú phát hành của provider.
4. Dùng cách biểu diễn phù hợp với schema, ví dụ null, giá trị mặc định hoặc cấu trúc dữ liệu được khuyến nghị.
5. Thử phiên bản provider đã khóa và phiên bản sửa lỗi trong môi trường riêng.
6. Chỉ dùng ignore_changes nếu thuộc tính thực sự được một hệ thống khác quản lý và ranh giới sở hữu đã được xác định.

Không nên dùng ignore_changes để che một diff chưa hiểu nguyên nhân. Làm vậy có thể khiến drift thực sự bị bỏ qua.

### 4.4. Tác nhân bên ngoài liên tục ghi đè

Một tài nguyên có thể được quản lý đồng thời bởi Terraform và một hệ thống khác như autoscaler, controller trong Kubernetes, công cụ cấu hình hoặc người vận hành.

Ví dụ, Terraform khai báo replica_count là 3 nhưng autoscaler thay đổi số replica theo tải. Lần plan sau Terraform có thể muốn đưa giá trị về 3, trong khi autoscaler tiếp tục thay đổi.

Đây là xung đột quyền sở hữu thuộc tính. Nhóm cần xác định hệ thống nào là nguồn có thẩm quyền cho thuộc tính đó:

- Nếu Terraform sở hữu, hạn chế thay đổi từ bên ngoài và đưa drift về cấu hình.
- Nếu controller khác sở hữu, cấu hình IaC cần thể hiện ranh giới quản lý phù hợp.
- Nếu hai hệ thống cùng cần thay đổi, thiết kế giao diện và quy tắc phối hợp rõ ràng.

Với Terraform, ignore_changes có thể phù hợp cho một số thuộc tính được controller bên ngoài quản lý. Cần ghi rõ lý do, phạm vi thuộc tính và chủ sở hữu để tránh bỏ qua các thay đổi cần được phát hiện.

### 4.5. Script hoặc provisioner có tác động phụ

Một script chạy trong quá trình triển khai có thể ghi file, tạo người dùng, gửi request hoặc thay đổi hệ thống bên ngoài. Nếu script được gọi lặp lại hoặc trigger của nó thay đổi liên tục, tác động phụ có thể lặp theo.

Ví dụ, script luôn thêm một dòng cấu hình vào file thay vì kiểm tra dòng đó đã tồn tại. Mỗi lần chạy sẽ thêm một bản sao. Hoặc script tạo tài khoản mà không kiểm tra tài khoản đã tồn tại, dẫn tới lỗi trùng tên.

**Cách xử lý:**

- Thiết kế script theo kiểu kiểm tra trước, chỉ sửa khi cần.
- Dùng thao tác upsert hoặc API có idempotency key nếu dịch vụ hỗ trợ.
- Tránh dùng provisioner cho việc cấu hình dài hạn nếu có công cụ quản lý cấu hình phù hợp hơn.
- Ghi nhận kết quả thực thi và chỉ chạy lại khi input hoặc trigger thay đổi có chủ đích.
- Tách tác động phụ khỏi resource lifecycle nếu chúng có vòng đời riêng.

### 4.6. Tài nguyên chưa hội tụ hoặc API có độ trễ

Một số dịch vụ cần thời gian để hoàn tất khởi tạo hoặc đồng bộ trạng thái giữa các API. Nếu chạy plan ngay sau apply, provider có thể đọc một trạng thái trung gian và đề xuất thay đổi.

Ví dụ, một dịch vụ vừa tạo có thể trả về trạng thái provisioning, chưa có endpoint cuối cùng hoặc chưa phản ánh đầy đủ cấu hình ở mọi vùng.

Không nên giải quyết bằng cách thêm sleep cố định một cách tùy tiện. Nên dùng waiter, readiness check hoặc truy vấn trạng thái có timeout và retry có giới hạn. Chỉ chạy bài kiểm thử lần hai sau khi tài nguyên đạt tiêu chí sẵn sàng đã định nghĩa.

### 4.7. Dependency hoặc đầu vào thay đổi giữa các lần chạy

Nếu module, provider, image, package hoặc dữ liệu từ data source thay đổi theo thời điểm, plan lần sau có thể hợp lệ nhưng khác lần trước.

Ví dụ, module được lấy từ một nhánh Git có thể thay đổi nội dung dù mã caller không đổi. Image dùng tag latest có thể trỏ tới digest khác. Một data source truy vấn phiên bản mới nhất có thể trả về giá trị khác sau khi nhà cung cấp phát hành.

Để kiểm thử lũy đẳng có ý nghĩa:

- Pin phiên bản module và provider.
- Dùng tag hoặc digest bất biến cho image.
- Ghi nhận dữ liệu đầu vào của lần chạy.
- Không dùng nguồn dữ liệu thay đổi liên tục nếu không có yêu cầu rõ.
- Tách kiểm thử nâng cấp dependency khỏi kiểm thử lặp lại cùng một cấu hình.

## 5. Đọc diff lặp lại để tìm nguyên nhân

Khi lần plan thứ hai vẫn có thay đổi, không nên chỉ nhìn tổng số resource. Hãy đọc từng thuộc tính và xác định nguồn giá trị.

Một bảng điều tra hữu ích:

| Quan sát trong plan | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Một thuộc tính thời gian đổi ở mọi lần chạy | timestamp hoặc dữ liệu động | Tìm hàm thời gian trong mã và so sánh giá trị giữa hai plan |
| Resource thay thế dù input không đổi | thuộc tính ForceNew hoặc ID/địa chỉ thay đổi | Đọc lý do replace và schema provider |
| Danh sách đổi thứ tự | API trả thứ tự không ổn định | So sánh tập phần tử và chuẩn hóa thứ tự |
| Giá trị null/rỗng liên tục đổi | API/provider chuẩn hóa | So sánh cấu hình, state, response API và phiên bản provider |
| Một thuộc tính bị thay đổi lại sau mỗi lần apply | controller hoặc người khác ghi đè | Kiểm tra audit log và nguồn quản lý khác |
| Data source được đọc lại nhưng resource không đổi | thao tác đọc bình thường | Xác nhận không có update/replace/delete |
| Plan thay đổi sau khi nâng dependency | provider/module/API thay đổi | So sánh lock file và release note |
| Resource thay đổi sau khi chạy script | script có tác động phụ hoặc không lũy đẳng | Chạy script độc lập trong môi trường thử nghiệm và kiểm tra đầu ra |

### 5.1. So sánh plan và state

Plan giúp xem Terraform dự kiến làm gì; state cho biết Terraform đang lưu gì; API cho biết nền tảng thực tế có gì. Đối chiếu cả ba lớp sẽ giúp xác định:

- Cấu hình mong muốn khác trạng thái thực tế.
- State chưa phản ánh thay đổi ngoài luồng.
- Provider đọc hoặc chuẩn hóa thuộc tính khác với dự kiến.
- Một thay đổi ngoài Terraform đang xảy ra sau mỗi lần apply.

Plan và state có thể chứa secret. Khi xuất JSON hoặc lưu plan để phân tích, cần hạn chế quyền truy cập và không đưa dữ liệu thô vào log công khai.

### 5.2. Dùng refresh-only đúng mục đích

Terraform plan thông thường thực hiện refresh trong quá trình lập kế hoạch, trừ khi chủ động tắt refresh. Refresh-only hữu ích khi muốn xem hoặc ghi nhận thay đổi thực tế vào state mà không sửa tài nguyên từ xa.

~~~bash
terraform plan -refresh-only
~~~

Lệnh này giúp kiểm tra những khác biệt provider đọc được và các cập nhật state được đề xuất. Nó không phải cách sửa drift trên hạ tầng.

Nếu áp dụng refresh-only, state sẽ phản ánh thực tế mới. Sau đó, plan thông thường vẫn có thể đề xuất thay đổi nếu cấu hình mong muốn khác thực tế. Không nên áp dụng refresh-only chỉ để làm plan thông thường tạm thời hết diff; trước tiên phải quyết định trạng thái thực tế có được chấp nhận hay không.

## 6. Thiết kế bài kiểm thử lũy đẳng trong CI

Một pipeline kiểm thử lũy đẳng nên chạy trong môi trường cô lập, có thể tạo và thu hồi, đồng thời dùng dependency cố định.

### 6.1. Các bước kiểm thử

1. Checkout commit cần kiểm thử.
2. Cài đúng phiên bản công cụ IaC.
3. Khởi tạo dependency từ lock file.
4. Tạo state riêng cho bài kiểm thử.
5. Chạy format, validate, lint và policy check.
6. Tạo plan đầu tiên và lưu bằng chứng.
7. Apply để tạo tài nguyên.
8. Chờ tài nguyên đạt readiness.
9. Chạy plan lần thứ hai với cùng input.
10. Yêu cầu exit code không thay đổi.
11. Nếu có diff, lưu plan và phân loại nguyên nhân.
12. Thu hồi môi trường thử nghiệm theo quy trình cleanup.

Không dùng state production cho bài kiểm thử phá hủy hoặc kiểm thử tạo tài nguyên. Môi trường thử nghiệm cần có quota, credential và giới hạn chi phí riêng.

### 6.2. Điều kiện đạt

Một bài kiểm thử có thể đặt tiêu chí:

- Lần apply đầu tiên hoàn tất thành công.
- Tài nguyên đạt trạng thái sẵn sàng trong thời gian cho phép.
- Lần plan thứ hai trả về mã 0 với detailed-exitcode.
- Không có thay đổi resource ngoài dự kiến.
- Không có lỗi provider hoặc API bị che giấu.
- Cleanup hoàn tất và không để lại tài nguyên mồ côi.

Với hệ thống có thuộc tính thay đổi hợp lệ do controller khác sở hữu, tiêu chí cần nêu rõ những thuộc tính được loại khỏi phép so sánh và lý do. Không nên đặt mục tiêu no-op một cách máy móc nếu kiến trúc có autoscaling hoặc dữ liệu động được thiết kế chủ đích.

### 6.3. Phân biệt kiểm thử lặp lại và kiểm thử nâng cấp

Kiểm thử lũy đẳng giữ nguyên phiên bản công cụ, dependency, mã và input để xác nhận lần chạy tiếp theo không tạo diff.

Kiểm thử nâng cấp thay đổi có chủ đích phiên bản Terraform, provider, module hoặc image. Kết quả có thể có diff vì dependency mới làm thay đổi schema hoặc hành vi. Hai bài kiểm thử cần được tách để biết thay đổi đến từ đâu.

## 7. Kiểm thử module và thành phần IaC

Ngoài kiểm tra lần chạy thứ hai, có thể kiểm thử ở nhiều mức:

| Mức kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Static checks | Phát hiện lỗi cấu hình trước khi truy cập hạ tầng | fmt, validate, lint, secret scan, policy check |
| Unit/module tests | Kiểm tra input, output, validation và logic biểu thức | Giá trị CIDR hợp lệ, default, điều kiện bật/tắt |
| Plan tests | Kiểm tra kế hoạch thay đổi | Đúng resource, đúng thuộc tính, không có replace ngoài dự kiến |
| Integration tests | Kiểm tra tương tác với provider và dịch vụ đích | Tạo mạng, kiểm tra route và kết nối |
| Convergence/idempotency tests | Kiểm tra lần chạy sau không tạo diff không mong muốn | Apply lần đầu, readiness, plan lần hai |
| Cleanup tests | Kiểm tra tài nguyên được thu hồi đúng phạm vi | Destroy, kiểm tra inventory và tài nguyên còn sót |

Terraform có lệnh test trong các phiên bản hỗ trợ. Test có thể dùng run block và fixture để kiểm tra cấu hình, plan hoặc triển khai thử nghiệm. Cần hiểu rõ test đang chạy ở chế độ nào vì một số test có thể tạo tài nguyên thực và cần cơ chế cleanup. Kiểm thử lũy đẳng vẫn nên có bước plan độc lập sau khi apply để kiểm tra hội tụ.

## 8. Không che diff để làm bài kiểm thử đạt

Khi plan liên tục có thay đổi, một cách xử lý sai là bỏ qua thuộc tính hoặc tắt refresh mà không hiểu nguyên nhân.

Một số cơ chế cần dùng thận trọng:

- **ignore_changes:** bỏ qua so sánh một số thuộc tính. Chỉ dùng khi thuộc tính do hệ thống khác sở hữu và phạm vi được ghi rõ.
- **-refresh=false:** bỏ qua refresh trong một lần plan/apply. State có thể cũ và plan có thể bỏ sót drift.
- **depends_on quá rộng:** có thể làm tăng phụ thuộc và khiến nhiều giá trị chỉ biết ở apply, làm plan khó dự đoán.
- **replace_triggered_by không cần thiết:** có thể yêu cầu thay thế resource khi một giá trị thay đổi dù tài nguyên không cần thay thế.
- **Lifecycle hoặc trigger không ổn định:** có thể khiến resource thay thế liên tục.

Mục tiêu không phải là làm cho plan luôn trống bằng mọi cách. Mục tiêu là xác định diff có cần thiết hay không, ai sở hữu thuộc tính và hệ thống nào cần thay đổi.

## 9. Ví dụ: phát hiện timestamp gây diff liên tục

Giả sử một nhóm dùng timestamp để gắn nhãn lần triển khai:

~~~hcl
resource "example_instance" "app" {
  name = "app"

  tags = {
    DeploymentTime = timestamp()
  }
}
~~~

Lần đầu apply tạo máy và ghi thời điểm. Khi chạy plan lần hai, timestamp đã đổi nên Terraform đề xuất cập nhật tag. Apply lần hai lại ghi thời điểm mới. Plan lần ba tiếp tục có diff.

Nếu mục tiêu chỉ là theo dõi lần phát hành, nên dùng release ID hoặc thời điểm được tạo một lần trong pipeline và truyền vào:

~~~hcl
variable "release_id" {
  type = string
}

variable "deployment_time" {
  type = string
}

resource "example_instance" "app" {
  name = "app"

  tags = {
    ReleaseId      = var.release_id
    DeploymentTime = var.deployment_time
  }
}
~~~

Pipeline giữ nguyên hai input cho cùng một lần kiểm thử. Khi có bản phát hành mới, release_id và deployment_time được thay đổi có chủ đích. Lần chạy thứ hai của cùng một commit vẫn nhận cùng giá trị nên không tạo diff chỉ vì thời gian trôi qua.

## 10. Ví dụ: autoscaler và thuộc tính do hệ thống khác quản lý

Giả sử Terraform khai báo số replica ban đầu là 3. Một autoscaler điều chỉnh replica theo tải và tăng lên 5. Lần plan tiếp theo có thể đề xuất đưa replica về 3, tạo ra xung đột với autoscaler.

Nhóm cần quyết định quyền sở hữu:

**Nếu Terraform quản lý replica:** không để autoscaler tự thay đổi thuộc tính này, hoặc cấu hình autoscaler theo cách không xung đột. Drift được sửa theo plan và policy.

**Nếu autoscaler quản lý replica:** cấu hình Terraform nên quản lý các thuộc tính nền như namespace, image và policy autoscaling; thuộc tính replica được để cho autoscaler kiểm soát. Có thể dùng ignore_changes cho thuộc tính phù hợp và ghi rõ lý do.

Sau khi thống nhất quyền sở hữu, kiểm thử lại lần chạy thứ hai. Kết quả không nên có diff do hai controller tranh quyền quản lý cùng một thuộc tính.

## 11. Theo dõi tính lũy đẳng sau khi phát hành

Kiểm thử trong CI xác nhận hành vi ở thời điểm kiểm thử. Sau khi triển khai, drift vẫn có thể phát sinh do thay đổi thủ công, controller, sự kiện nền tảng hoặc dependency.

Một số chỉ số hữu ích:

- Tỷ lệ plan không có thay đổi sau lần apply thành công.
- Số lần cùng một thuộc tính xuất hiện diff lặp lại.
- Số resource bị replace ngoài kế hoạch.
- Số lần apply thất bại hoặc phải retry.
- Thời gian từ phát hiện drift đến khi hội tụ.
- Số tài nguyên mồ côi sau cleanup.
- Tần suất thay đổi ngoài IaC và nguồn tạo ra thay đổi.

Các chỉ số này giúp nhận ra cấu hình không ổn định trước khi nó trở thành sự cố hoặc nguồn phát sinh chi phí kéo dài.

## 12. Checklist kiểm tra tính lũy đẳng

- Mã nguồn, dependency và đầu vào có được giữ cố định giữa hai lần chạy không?
- Lần apply đầu tiên đã hoàn tất và tài nguyên đạt readiness chưa?
- Plan lần thứ hai có dùng cùng backend, workspace và state không?
- Exit code của detailed-exitcode có bằng 0 không?
- Có diff nào do timestamp, UUID hoặc giá trị động không?
- Danh sách, map và for_each key có ổn định không?
- Provider/API có chuẩn hóa giá trị khác với cấu hình không?
- Có controller hoặc người vận hành ghi đè thuộc tính không?
- Script và provisioner có tác động phụ lặp lại không?
- Có phân biệt data source read với resource update/replace không?
- Có dùng ignore_changes hoặc tắt refresh mà chưa hiểu tác động không?
- Bài kiểm thử có lưu plan, log và metadata đủ để truy nguyên không?
- Môi trường kiểm thử có được cleanup và xác minh sau khi kết thúc không?

## Kết luận

Kiểm tra tính lũy đẳng bằng cách áp dụng cấu hình rồi lập kế hoạch lại là cách trực tiếp để phát hiện những thay đổi lặp không mong muốn. Với Terraform, plan lần thứ hai không có thay đổi là một tín hiệu quan trọng cho thấy tài nguyên đã hội tụ theo cấu hình hiện tại.

Khi lần chạy tiếp theo vẫn có diff, cần truy nguyên từ giá trị động, thứ tự dữ liệu, chuẩn hóa của provider/API, tác nhân bên ngoài, script, trạng thái chưa sẵn sàng hoặc dependency thay đổi. Chỉ sau khi xác định nguồn gốc mới chọn cách sửa mã, điều chỉnh quyền sở hữu thuộc tính hoặc cập nhật dependency. Một bài kiểm thử tốt giữ điều kiện chạy ổn định, lưu bằng chứng, phân biệt hoạt động đọc với thay đổi tài nguyên và luôn xác minh cleanup. Nhờ vậy, nhóm có thể phát hiện sớm cấu hình không hội tụ và giữ quy trình IaC nhất quán qua nhiều lần chạy.
