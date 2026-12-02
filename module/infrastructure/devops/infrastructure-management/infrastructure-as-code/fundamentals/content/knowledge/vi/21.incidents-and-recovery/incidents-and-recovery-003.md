# Đọc trạng thái thực trước khi chạy lại hoặc sửa tay

Khi một lần triển khai Infrastructure as Code (IaC) thất bại, không thể kết luận rằng toàn bộ thay đổi đã được hoàn tác. Một số tài nguyên có thể đã tạo thành công, một số đã cập nhật một phần, còn một request khác có thể đã được API xử lý nhưng runner không nhận được phản hồi. Nếu chạy lại ngay hoặc sửa trực tiếp trên console khi chưa biết điều gì đã xảy ra, nhóm có thể tạo tài nguyên trùng, xóa nhầm dữ liệu, làm sai lệch Terraform state hoặc khiến hai tiến trình cùng quản lý một tài nguyên.

Trước khi retry hoặc can thiệp thủ công, cần đọc ba góc nhìn: cấu hình IaC đang yêu cầu gì, Terraform state đang ghi nhận gì và nền tảng thực tế đang có gì. Sau đó đối chiếu log, audit event và kết quả API để xác định thao tác trước đã hoàn tất tới đâu. Đây là cơ sở để chọn đúng hành động: tiếp tục triển khai, cập nhật state, import tài nguyên, sửa cấu hình hoặc phục hồi có kiểm soát.

Trong module DEVOPS_IAC_FUNDAMENTALS, kỹ năng đọc trạng thái thực giúp xử lý sự cố mà vẫn giữ được quan hệ giữa mã nguồn, state và hạ tầng. Mục tiêu là khôi phục khả năng quản lý nhất quán trước khi thực hiện thêm thay đổi.

## 1. Vì sao không nên chạy lại ngay sau khi apply thất bại?

Terraform thực hiện nhiều thao tác theo dependency graph. Một lần apply có thể tạo mạng, subnet, security group, máy chủ và các thành phần phụ trợ theo thứ tự phù hợp. Nếu một thao tác ở giữa thất bại, những thao tác đã hoàn tất trước đó không tự động được rollback toàn bộ.

Ví dụ:

1. Terraform tạo network thành công.
2. Terraform tạo subnet thành công.
3. Terraform gửi yêu cầu tạo instance.
4. API tạo instance nhưng phản hồi bị timeout trên đường về.
5. Job báo thất bại trước khi có thể xác nhận kết quả cuối cùng.

Sau sự cố này, network và subnet có thể đã được ghi vào state. Instance có thể đã tồn tại trên nền tảng nhưng state chưa kịp ghi nhận, hoặc API thực sự chưa tạo instance. Chỉ nhìn mã thoát của job không đủ để phân biệt các trường hợp.

Nếu retry mù quáng, có thể gặp:

- Tạo instance thứ hai vì không nhận ra instance đầu đã tồn tại.
- Lỗi trùng tên hoặc xung đột định danh.
- Tạo lại tài nguyên phụ trợ đã tồn tại nhưng chưa được import vào state.
- Xóa hoặc thay thế tài nguyên đang được ứng dụng sử dụng.
- Ghi state không nhất quán do một pipeline khác đang chạy.
- Mất dấu vết về nguyên nhân và thứ tự thao tác của lần triển khai trước.

Vì vậy, bước đầu tiên là tạm dừng những thay đổi cạnh tranh và xác minh trạng thái thực tế.

## 2. Ba nguồn thông tin phải đối chiếu

Khi điều tra, phân biệt rõ ba nguồn:

| Nguồn | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Cấu hình IaC | Hệ thống được yêu cầu đạt trạng thái nào? | Module khai báo một instance với loại máy medium |
| Terraform state | Terraform đang quản lý những tài nguyên nào và ghi nhận thuộc tính gì? | Địa chỉ example_instance.app ánh xạ tới ID i-123 |
| Trạng thái thực tế | Nền tảng đang có tài nguyên nào và thuộc tính hiện tại ra sao? | API cho thấy instance i-123 đang chạy, loại medium |

Ba nguồn có thể khác nhau sau một lần apply lỗi. State là dữ liệu quản lý, không phải bản sao hoàn hảo của hạ tầng ở mọi thời điểm. API là nguồn để xác minh trạng thái hiện tại, nhưng cách provider đọc và biểu diễn dữ liệu cũng có giới hạn.

Một kết luận đáng tin cậy thường cần kết hợp:

- Cấu hình và commit được triển khai.
- State hiện tại và lịch sử phiên bản state nếu backend hỗ trợ.
- Plan hoặc saved plan của lần chạy trước.
- Log Terraform/provider và mã thoát.
- API hoặc CLI chỉ đọc của nền tảng.
- Audit log, request ID hoặc correlation ID.
- Thông tin về pipeline khác hoặc thao tác thủ công xảy ra cùng thời điểm.

Không dựa vào một nguồn đơn lẻ nếu thao tác có thể ảnh hưởng dữ liệu hoặc tài nguyên quan trọng.

## 3. Bước đầu: dừng thay đổi cạnh tranh và giữ bằng chứng

Trước khi đọc state hoặc gọi API, xác định có job nào khác đang thao tác cùng môi trường hay không.

### 3.1. Ngăn nhiều tiến trình cùng thay đổi state

- Tạm dừng pipeline triển khai mới nhắm tới cùng backend/workspace nếu sự cố chưa được hiểu rõ.
- Kiểm tra job đang chạy, tiến trình Terraform và trạng thái state lock.
- Không chạy apply song song từ máy cá nhân trong khi pipeline vẫn hoạt động.
- Không xóa lock thủ công chỉ để mở đường cho retry.

State locking giúp ngăn các tiến trình ghi đồng thời khi backend hỗ trợ. Nếu lock còn tồn tại, cần xác định tiến trình giữ lock đã kết thúc hay chưa. Chỉ xem xét force-unlock sau khi xác minh lock thực sự bị bỏ lại và không còn apply đang chạy; thao tác sai có thể cho phép hai tiến trình cùng ghi state.

### 3.2. Lưu bằng chứng của lần chạy lỗi

Ghi nhận:

- Commit, branch và phiên bản mã nguồn.
- Phiên bản Terraform CLI, provider và module.
- Backend, workspace, account/project, region và danh tính thực thi.
- Lệnh cuối cùng đã chạy và resource address liên quan.
- Log từ lúc bắt đầu apply tới khi job dừng.
- Mã lỗi, status code, request ID và correlation ID nếu có.
- Saved plan đã dùng, nếu tồn tại.
- Thời điểm thao tác và audit event trên nền tảng.

Log và plan có thể chứa dữ liệu nhạy cảm. Lưu trong nơi có phân quyền phù hợp, lọc secret trước khi chia sẻ và không đưa state hoặc token vào kênh công khai.

### 3.3. Xác nhận đúng môi trường

Trước khi đọc hoặc chạy bất kỳ lệnh nào, xác minh:

- Backend đúng với môi trường đang điều tra.
- Workspace hoặc state key đúng.
- Provider đang dùng đúng account, subscription/project và region.
- Danh tính đang dùng có quyền đọc trạng thái cần thiết.
- Resource ID trong log thuộc đúng phạm vi.

Một lần đọc sai account hoặc region có thể khiến tài nguyên đang tồn tại bị hiểu nhầm là không tìm thấy. Không áp dụng thay đổi state khi chưa xác định đúng đích.

## 4. Đọc Terraform state trước khi quyết định

State cho biết Terraform hiện đang theo dõi những resource nào, địa chỉ nào ánh xạ tới ID nào và các thuộc tính mà provider đã ghi nhận.

### 4.1. Liệt kê resource đang được quản lý

~~~bash
terraform state list
~~~

Lệnh này liệt kê các địa chỉ resource có trong state của backend/workspace hiện tại. Đối chiếu danh sách với tài nguyên mà lần apply vừa thực hiện.

Nếu một resource dự kiến tạo không xuất hiện trong state, điều đó chưa chứng minh tài nguyên không tồn tại trên nền tảng. API có thể đã tạo tài nguyên nhưng client chưa kịp ghi nhận kết quả.

### 4.2. Xem chi tiết một resource

~~~bash
terraform state show example_instance.app
~~~

Lệnh này hiển thị các thuộc tính mà state lưu cho địa chỉ resource. So sánh ID, tên, vùng, subnet, tag và những thuộc tính quan trọng với log cùng dữ liệu đọc từ nền tảng.

terraform state show là thao tác đọc state; nó không sửa tài nguyên từ xa. Tuy nhiên, kết quả có thể chứa dữ liệu nhạy cảm. Không sao chép toàn bộ đầu ra vào log hoặc ticket có quyền truy cập rộng.

### 4.3. Xem state tổng thể

~~~bash
terraform show
~~~

Lệnh này hiển thị cấu hình và trạng thái mà Terraform biết từ state hiện tại. Có thể dùng JSON khi cần phân tích tự động:

~~~bash
terraform show -json
~~~

JSON state có thể chứa secret, giá trị nhạy cảm hoặc dữ liệu nội bộ. Chỉ xuất và lưu khi cần, giới hạn quyền truy cập và tránh in toàn bộ nội dung vào log CI.

### 4.4. Sao lưu state khi cần thiết

Với backend hỗ trợ lịch sử phiên bản, xác định phiên bản state trước và sau lần apply lỗi. Khi cần bản sao phục vụ điều tra, có thể dùng:

~~~bash
terraform state pull
~~~

Lệnh này xuất state hiện tại. State pull không phải thao tác sửa tài nguyên, nhưng dữ liệu trả về có thể chứa secret. Lưu bản sao trong kho bảo vệ, mã hóa và giới hạn người truy cập.

Không chỉnh sửa JSON state bằng tay để làm cho danh sách resource trông giống trạng thái mong muốn. Nếu state cần phục hồi hoặc di chuyển, dùng quy trình và lệnh state phù hợp, có bản sao lưu và review rõ ràng.

## 5. Đọc trạng thái thực tế trên nền tảng

Sau khi biết Terraform đang ghi nhận gì, cần xác minh tài nguyên trực tiếp qua API hoặc công cụ chỉ đọc của nền tảng.

### 5.1. Truy vấn theo định danh

Ưu tiên truy vấn bằng ID resource lấy từ state, log hoặc response API. Kiểm tra:

- Tài nguyên có tồn tại không?
- ID, tên, account và region có đúng không?
- Trạng thái hiện tại là provisioning, ready, failed, deleting hay terminated?
- Các thuộc tính quan trọng có đúng như yêu cầu không?
- Tài nguyên có tag/label xác định owner hoặc lần triển khai không?
- Có tài nguyên trùng tên hoặc trùng mục đích được tạo trong khoảng thời gian sự cố không?

Nếu tài nguyên chưa có ID trong state, tìm theo định danh ổn định như request ID, tên có quy tắc, tag môi trường hoặc audit event. Không xóa tài nguyên chỉ vì chưa tìm thấy ánh xạ trong state.

### 5.2. Đọc audit log và lịch sử thao tác

Audit log giúp xác định:

- API nào đã được gọi.
- Danh tính nào thực hiện request.
- Request thành công, bị từ chối hay hết thời gian chờ.
- Thao tác xảy ra lúc nào và trên resource ID nào.
- Có người hoặc hệ thống khác thay đổi tài nguyên sau lần apply không.

Nếu API cung cấp request ID hoặc correlation ID, dùng mã đó để liên kết log provider với log dịch vụ. Đây là cách hữu ích khi client timeout nhưng phía nền tảng có thể đã xử lý request.

### 5.3. Phân biệt trạng thái trung gian với trạng thái cuối

Một tài nguyên có thể đã được tạo nhưng chưa sẵn sàng. Ví dụ, máy ảo đang provisioning, database đang khởi tạo hoặc role vừa tạo chưa được hệ thống IAM truyền bá tới mọi dịch vụ.

Không nên xem tài nguyên đang ở trạng thái trung gian là thất bại và tạo một bản khác ngay. Dùng API đọc trạng thái, waiter hoặc health check có timeout để xác định khi nào tài nguyên đạt trạng thái sẵn sàng.

## 6. Đối chiếu state và hạ tầng thực tế

Sau khi thu thập đủ bằng chứng, phân loại từng resource vào một trong các trường hợp sau:

| State | Hạ tầng thực tế | Diễn giải | Hướng xử lý có thể phù hợp |
| --- | --- | --- | --- |
| Có resource | Có đúng resource | Ánh xạ có thể còn hợp lệ | Kiểm tra thuộc tính, refresh/plan rồi quyết định tiếp |
| Không có resource | Có resource | Tài nguyên có thể được tạo ngoài Terraform hoặc apply chưa ghi nhận | Xác minh ID, sau đó import hoặc dùng quy trình nhận quản lý |
| Có resource | Không có resource | Resource bị xóa ngoài Terraform hoặc ID không còn hợp lệ | Xác minh account/region và refresh-only; sau đó xem cấu hình có cần tạo lại không |
| Có resource | Có resource nhưng thuộc tính khác | Có drift hoặc provider chưa phản ánh thực tế | Xác định trạng thái mong muốn, tạo plan phù hợp |
| Có resource | Có nhiều resource tương tự | Có thể tạo trùng hoặc tồn tại bản cũ/bản mới | Xác định owner và dependency trước khi xóa hoặc import |
| Không rõ | Không xác định được | Bằng chứng chưa đủ hoặc API đang lỗi | Dừng thao tác ghi, tiếp tục điều tra |

Không nên tự động xóa tài nguyên không có trong state. Nó có thể là tài nguyên do nhóm khác quản lý, tài nguyên dùng chung hoặc tài nguyên mới vừa được tạo nhưng chưa được import.

## 7. Dùng refresh-only để cập nhật state sau khi đã xác minh

Terraform có thể đọc lại trạng thái thực tế qua provider và đề xuất cập nhật state bằng chế độ refresh-only.

### 7.1. Tạo plan refresh-only

~~~bash
terraform plan -refresh-only
~~~

Lệnh này đọc trạng thái từ nền tảng và hiển thị những thay đổi state được đề xuất. Nó không sửa tài nguyên từ xa. Cần kiểm tra resource nào bị cập nhật hoặc bị coi là không còn tồn tại.

Nếu provider báo resource không tìm thấy, trước tiên xác minh đúng account, region, quyền và ID. Một lỗi quyền hoặc cấu hình endpoint có thể bị diễn giải nhầm thành resource không tồn tại.

### 7.2. Apply refresh-only khi đã chấp thuận

~~~bash
terraform apply -refresh-only
~~~

Lệnh này ghi nhận những gì provider đọc được vào state. Nó không đưa tài nguyên về cấu hình mong muốn. Nếu thực tế khác cấu hình, plan thông thường sau đó vẫn có thể đề xuất thay đổi tài nguyên.

Có thể lưu và review plan trước khi ghi state:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show -no-color refresh.tfplan
terraform apply refresh.tfplan
~~~

Plan file và đầu ra có thể chứa dữ liệu nhạy cảm. Chỉ sử dụng trong đúng môi trường, backend và workspace đã xác minh.

### 7.3. Refresh-only không phải bước bắt buộc cho mọi sự cố

Plan thông thường của Terraform thường thực hiện refresh trong quá trình lập kế hoạch. Nếu mục tiêu là sửa hạ tầng về cấu hình mong muốn, có thể tạo plan thông thường sau khi đã xác minh state và remote reality.

Refresh-only phù hợp khi cần ghi nhận một thay đổi ngoài luồng đã được chấp thuận hoặc đồng bộ state sau khi xác minh tài nguyên. Không dùng refresh-only chỉ để làm mất cảnh báo drift mà chưa quyết định có giữ thay đổi thực tế hay không.

## 8. Khi tài nguyên tồn tại nhưng chưa có trong state

Tình huống này có thể xảy ra khi:

- API đã tạo tài nguyên nhưng runner timeout trước khi ghi nhận.
- Một người tạo tài nguyên ngoài Terraform.
- State bị mất ánh xạ trong quá trình refactor.
- Một công cụ khác đã tạo resource theo cùng mục đích.

Nếu xác minh tài nguyên thuộc phạm vi Terraform quản lý, có thể cần import.

### 8.1. Import bằng lệnh

Ví dụ:

~~~bash
terraform import example_instance.app i-0123456789abcdef0
~~~

Lệnh import liên kết tài nguyên đang tồn tại với địa chỉ resource trong state. Nó không tạo một instance mới. Sau import, cần kiểm tra cấu hình và chạy plan để xem Terraform có muốn thay đổi thuộc tính nào hay không.

Không import chỉ dựa trên tên gần giống. Phải xác minh ID, account, region, owner và resource type để tránh gắn nhầm tài nguyên.

### 8.2. Import bằng import block

Với phiên bản Terraform hỗ trợ import block, có thể khai báo việc nhận quản lý trong cấu hình:

~~~hcl
import {
  to = example_instance.app
  id = "i-0123456789abcdef0"
}
~~~

Sau đó chạy plan và review kế hoạch import. Cách này giúp việc nhận quản lý được thể hiện trong mã và quy trình review.

### 8.3. Sau import cần kiểm tra cấu hình

Import chỉ tạo ánh xạ trong state. Nó không tự sinh ra toàn bộ cấu hình mong muốn hoặc đảm bảo resource không có drift.

Sau import:

1. Đọc state để xác nhận địa chỉ ánh xạ đúng ID.
2. Đối chiếu thuộc tính thực tế với cấu hình.
3. Tạo plan thông thường.
4. Xem kỹ update, replace hoặc destroy.
5. Chỉ apply khi hiểu và chấp thuận tác động.

## 9. Khi state có resource nhưng hạ tầng không còn

Nếu provider xác nhận resource đã bị xóa, refresh-only có thể đề xuất loại bỏ ánh xạ đó khỏi state. Sau khi cập nhật state, plan thông thường sẽ đối chiếu lại với cấu hình.

Nếu cấu hình vẫn khai báo resource, Terraform có thể đề xuất tạo lại. Trước khi apply, cần xác định:

- Resource bị xóa có chủ ý hay do sự cố?
- Dữ liệu có cần phục hồi từ backup không?
- Có tài nguyên thay thế hoặc bản sao khác đang phục vụ không?
- Resource có bị xóa nhầm do account/region sai hoặc quyền đọc thiếu không?
- Việc tạo lại có làm thay đổi endpoint, ID hoặc dependency của ứng dụng không?

Tạo lại database rỗng không tương đương phục hồi database đã mất dữ liệu. Nếu resource chứa dữ liệu, cần thực hiện quy trình restore/migration riêng trước khi kết luận có thể tạo lại an toàn.

## 10. Khi nào được sửa tay trên console hoặc bằng CLI nền tảng?

Sửa thủ công có thể cần thiết trong tình huống khẩn cấp, ví dụ cô lập một rule mạng gây lộ dịch vụ, khôi phục quyền truy cập hoặc dừng một tài nguyên đang gây ảnh hưởng. Tuy nhiên, sửa tay tạo ra thay đổi ngoài luồng IaC và có thể làm cấu hình, state và hạ tầng khác nhau.

### 10.1. Điều kiện trước khi sửa thủ công

- Có incident hoặc yêu cầu thay đổi được ghi nhận.
- Xác định đúng account, project, region và resource ID.
- Xác định owner và phạm vi ảnh hưởng.
- Biết thao tác sẽ thay đổi thuộc tính nào và có thể gây downtime hay mất dữ liệu không.
- Có backup hoặc phương án phục hồi nếu thao tác ảnh hưởng dữ liệu.
- Tạm dừng pipeline có thể ghi đè thay đổi trong lúc xử lý.
- Có người chịu trách nhiệm xác minh và cập nhật IaC sau đó.

Không sửa tay state trên console của backend hoặc chỉnh JSON state trực tiếp. State cần được quản lý bằng backend và lệnh Terraform phù hợp.

### 10.2. Ghi lại thay đổi ngoài luồng

Sau thao tác thủ công, ghi nhận:

- Người thực hiện và thời điểm.
- Resource ID và môi trường.
- Thuộc tính trước và sau thay đổi.
- Lý do và phê duyệt.
- Request ID hoặc audit event.
- Cách xác minh dịch vụ sau thay đổi.
- Quyết định giữ thay đổi trong mã hay hoàn nguyên về cấu hình cũ.

Nếu thay đổi thủ công là trạng thái mới được chấp thuận, cập nhật mã IaC để mô tả trạng thái đó. Nếu thay đổi chỉ là biện pháp khẩn cấp tạm thời, đặt thời hạn và kế hoạch đưa hệ thống về trạng thái quản lý bình thường.

### 10.3. Đồng bộ lại IaC sau sửa tay

Sau khi sửa tài nguyên:

1. Đọc lại trạng thái thực tế qua API.
2. Xác định thay đổi có được giữ lại hay phải hoàn nguyên.
3. Cập nhật cấu hình nếu trạng thái mới được chấp thuận.
4. Chạy plan hoặc plan refresh-only theo đúng mục tiêu.
5. Review diff và state update.
6. Xác minh lần plan tiếp theo không có thay đổi ngoài dự kiến.

Không để thay đổi thủ công tồn tại lâu mà không có owner hoặc mã nguồn phản ánh. Nếu không, pipeline sau có thể ghi đè thay đổi hoặc tạo thêm drift.

## 11. Không chỉnh sửa state thủ công để xử lý sự cố

State là dữ liệu có cấu trúc chứa quan hệ giữa địa chỉ resource, provider, ID và thuộc tính. Chỉnh sửa trực tiếp file state có thể làm hỏng cấu trúc hoặc tạo ánh xạ không đúng với hạ tầng.

Ưu tiên công cụ phù hợp:

| Mục tiêu | Cách xử lý thường dùng | Tác động |
| --- | --- | --- |
| Đọc resource đang quản lý | terraform state list, terraform state show | Chỉ đọc state |
| Ghi nhận trạng thái thực tế | terraform plan/apply -refresh-only | Cập nhật state; không sửa resource từ xa |
| Nhận quản lý resource có sẵn | terraform import hoặc import block | Thêm ánh xạ vào state |
| Chuyển địa chỉ sau refactor | moved block hoặc terraform state mv | Chuyển ánh xạ state |
| Ngừng quản lý nhưng giữ resource | terraform state rm | Xóa ánh xạ, không xóa resource thực tế |
| Phục hồi state hỏng | Quy trình restore backend/state đã được kiểm soát | Có thể thay đổi state; cần backup và review |

terraform state rm không phải lệnh xóa tài nguyên. Nếu cấu hình vẫn khai báo resource sau khi bỏ ánh xạ, plan tiếp theo có thể đề xuất tạo một resource khác. Chỉ dùng khi chủ đích là chuyển quyền quản lý hoặc chuẩn bị import lại.

terraform state push và các thao tác thay thế state có rủi ro cao. Chỉ dùng khi đã xác định chính xác bản state cần phục hồi, xác minh lineage/serial theo quy trình, có bản sao lưu và phối hợp với người quản lý backend.

## 12. Quyết định có nên retry hay không

Retry chỉ an toàn khi hiểu được trạng thái lần gọi trước và nguyên nhân lỗi có thể đã được khắc phục.

| Tình huống | Quyết định |
| --- | --- |
| Validate thất bại do biến thiếu | Sửa input/mã rồi chạy lại kiểm tra |
| API trả 403 do thiếu quyền | Sửa identity/policy; không retry cùng request |
| API trả 429 | Giảm concurrency, tuân thủ Retry-After và retry có giới hạn |
| API trả 5xx khi đọc | Có thể retry với backoff nếu lỗi tạm thời |
| Timeout khi tạo resource | Truy vấn API/state/audit log trước khi gửi lại |
| Apply đã tạo một số resource rồi thất bại | Đối chiếu từng resource trước khi tạo plan mới |
| State lock còn do job đang chạy | Chờ hoặc xử lý tiến trình; không force-unlock tùy tiện |
| Không xác định được resource đã tồn tại chưa | Dừng thao tác ghi và tiếp tục điều tra |

### 12.1. Retry với backoff

Với lỗi tạm thời, dùng số lần thử có giới hạn và khoảng chờ tăng dần. Exponential backoff kết hợp jitter giúp nhiều job không đồng loạt gửi request lại.

Nếu API cung cấp Retry-After, tuân thủ giá trị đó. Nếu request ghi có thể đã được xử lý nhưng response bị mất, truy vấn trạng thái tài nguyên trước khi retry. Dùng idempotency key khi dịch vụ hỗ trợ.

### 12.2. Luôn tạo plan mới sau khi trạng thái thay đổi

Plan cũ có thể không còn hợp lệ nếu state hoặc tài nguyên đã thay đổi sau thời điểm tạo. Sau khi import, refresh-only, sửa tay hoặc khôi phục state, hãy tạo plan mới để đánh giá trạng thái hiện tại.

Không dùng saved plan cũ chỉ vì lần apply trước thất bại. Không tạo plan mới rồi apply tự động nếu thay đổi chưa được review theo chính sách.

### 12.3. Thận trọng với -target

Tùy chọn -target có thể giới hạn thao tác vào một phần resource graph, nhưng không nên dùng như cách mặc định để bỏ qua lỗi hoặc ép pipeline tiếp tục. Targeting có thể để lại các thay đổi khác chưa được áp dụng và làm trạng thái tổng thể khó hiểu.

Chỉ dùng khi có lý do cụ thể, hiểu các dependency bị ảnh hưởng và có kế hoạch chạy plan tổng thể sau đó. Không dùng target để che resource đang ở trạng thái không xác định.

## 13. Ví dụ: apply tạo subnet nhưng timeout khi tạo máy chủ

Giả sử cấu hình yêu cầu tạo một subnet và một máy chủ trong subnet đó. Pipeline báo lỗi timeout ở bước tạo máy chủ.

**Bước 1 — Giữ nguyên hiện trường:** tạm dừng pipeline khác trên cùng state, lưu log và request ID. Xác nhận backend, workspace, account và region.

**Bước 2 — Đọc state:** dùng terraform state list và terraform state show để kiểm tra subnet đã có trong state chưa, máy chủ có ánh xạ hay chưa.

**Bước 3 — Đọc API:** truy vấn subnet và máy chủ theo ID, tên hoặc tag. Kiểm tra máy chủ có tồn tại, đang provisioning hay không; đối chiếu audit log để biết request trước được xử lý tới đâu.

**Bước 4 — Phân loại:**

- Nếu subnet và máy chủ đều tồn tại, xác minh ID và thuộc tính; không tạo thêm máy chủ.
- Nếu subnet tồn tại, máy chủ không tồn tại, tạo plan mới để tiếp tục phần còn thiếu.
- Nếu máy chủ tồn tại nhưng chưa có trong state, xác minh owner và import đúng ID trước khi lập plan.
- Nếu API chưa thể xác định trạng thái, tiếp tục điều tra và không gửi lại request ghi.

**Bước 5 — Reconcile:** sau khi state và hạ tầng được đối chiếu, tạo plan mới. Kiểm tra plan chỉ thực hiện các thao tác còn cần thiết.

**Bước 6 — Xác minh:** sau khi triển khai hoàn tất, kiểm tra máy chủ, network interface, subnet, route, security group và health check. Chạy plan tiếp theo để xác nhận không còn thay đổi ngoài dự kiến.

Ví dụ này cho thấy cùng một thông báo timeout có thể dẫn tới các hành động khác nhau. Quyết định phải dựa trên trạng thái thực tế và state, không chỉ dựa trên dòng lỗi cuối cùng.

## 14. Quy trình phục hồi chuẩn cho pipeline IaC

Một runbook có thể chia thành các giai đoạn:

~~~mermaid
flowchart TD
    A["Apply hoặc pipeline thất bại"] --> B["Dừng thay đổi cạnh tranh"]
    B --> C["Lưu log, plan, request ID"]
    C --> D["Xác minh backend, workspace, identity"]
    D --> E["Đọc Terraform state"]
    E --> F["Đọc API và audit log"]
    F --> G["Đối chiếu state với remote reality"]
    G --> H{"Đã xác định trạng thái?"}
    H -->|Chưa| I["Dừng thao tác ghi, tiếp tục điều tra"]
    I --> F
    H -->|Rồi| J{"Cần cập nhật state?"}
    J -->|Có| K["Refresh-only hoặc import/state move phù hợp"]
    J -->|Không| L["Tạo plan thông thường"]
    K --> L
    L --> M["Review plan mới"]
    M --> N{"Được phê duyệt?"}
    N -->|Không| O["Sửa cấu hình hoặc lập phương án phục hồi"]
    N -->|Có| P["Apply có kiểm soát"]
    P --> Q["Xác minh API, state và dịch vụ"]
    Q --> R["Ghi nhận và đóng sự cố"]
~~~

Trình tự chi tiết:

1. Tiếp nhận lỗi và đánh giá mức độ ảnh hưởng.
2. Dừng thao tác cạnh tranh trên cùng state/resource.
3. Lưu log, plan, request ID và metadata của lần chạy.
4. Xác minh môi trường, danh tính và backend.
5. Đọc state hiện tại và lịch sử state nếu có.
6. Truy vấn trạng thái thực tế bằng API hoặc công cụ chỉ đọc.
7. Đối chiếu từng resource và xác định phần đã hoàn tất.
8. Chọn cập nhật state, import, sửa mã, phục hồi dữ liệu hoặc thao tác thủ công có phê duyệt.
9. Tạo plan mới và review toàn bộ tác động.
10. Apply bằng đúng danh tính và phạm vi.
11. Xác minh tài nguyên, ứng dụng và plan tiếp theo.
12. Ghi nguyên nhân gốc, hành động khắc phục và biện pháp phòng ngừa.

## 15. Những sai lầm cần tránh

- Cho rằng apply thất bại đồng nghĩa không có tài nguyên nào được tạo.
- Retry ngay sau timeout mà không truy vấn API.
- Xóa state lock trong khi job cũ vẫn chạy.
- Chỉnh sửa JSON state bằng tay để làm mất diff.
- Dùng state rm khi mục tiêu thực sự là xóa tài nguyên.
- Import tài nguyên chỉ dựa vào tên mà chưa xác minh ID và owner.
- Apply refresh-only mà chưa quyết định có chấp nhận thay đổi ngoài luồng hay không.
- Dùng plan cũ sau khi state hoặc hạ tầng đã thay đổi.
- Chạy lệnh trong nhầm workspace, account hoặc region.
- Sửa tay trên console nhưng không cập nhật mã IaC hoặc không ghi nhận ngoại lệ.
- Dùng -target để né lỗi mà không có kế hoạch reconcile tổng thể.
- Retry liên tục lỗi 4xx hoặc lỗi quota chưa được khắc phục.

## 16. Checklist trước khi retry hoặc sửa thủ công

- Đã dừng các pipeline khác có thể ghi cùng state chưa?
- Đã xác minh đúng backend, workspace, account, region và danh tính chưa?
- Đã lưu log, request ID, plan và phiên bản công cụ an toàn chưa?
- Đã đọc danh sách resource và chi tiết state chưa?
- Đã truy vấn API để xác định tài nguyên có tồn tại và đang ở trạng thái nào chưa?
- Đã kiểm tra audit log để biết request trước có được xử lý không?
- Đã xác định thao tác apply có thể hoàn tất một phần chưa?
- Đã quyết định rõ cần cập nhật state, sửa tài nguyên hay cập nhật cấu hình chưa?
- Nếu resource tồn tại nhưng chưa có trong state, đã xác minh ID và owner trước import chưa?
- Nếu sửa tay, đã có phê duyệt, backup và kế hoạch reconcile chưa?
- Đã tạo plan mới sau mọi thay đổi state hoặc hạ tầng chưa?
- Plan mới có chứa replace/destroy hoặc thay đổi dữ liệu ngoài dự kiến không?
- Sau apply đã xác minh API, state, ứng dụng và plan tiếp theo chưa?
- Đã ghi nhận nguyên nhân và biện pháp phòng ngừa chưa?

## Kết luận

Sau một lần apply thất bại, Terraform state và hạ tầng thực tế có thể không còn đồng nhất. Trước khi retry hoặc sửa tay, cần dừng thay đổi cạnh tranh, xác minh đúng môi trường, đọc state, truy vấn API và đối chiếu audit log. Bằng chứng này cho biết thao tác nào đã hoàn tất, tài nguyên nào tồn tại và phần nào cần được tiếp tục hoặc phục hồi.

Refresh-only giúp ghi nhận trạng thái thực tế vào state mà không sửa tài nguyên; import giúp nhận quản lý tài nguyên đang tồn tại; plan/apply thông thường có thể thay đổi hạ tầng theo cấu hình. Sửa thủ công chỉ nên dùng khi có lý do và quyền hạn rõ ràng, sau đó phải reconcile lại mã, state và tài nguyên. Chỉ retry khi đã xác định trạng thái lần gọi trước, tạo plan mới và review tác động. Cách làm này giữ cho quá trình phục hồi có thể truy vết và tránh biến một lỗi triển khai thành sự cố lớn hơn.
