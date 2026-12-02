# Hiểu kết quả thành công một phần khi một tài nguyên tạo thất bại

Một lần triển khai Infrastructure as Code (IaC) có thể tạo thành công một số tài nguyên rồi thất bại khi tạo một tài nguyên khác. Ví dụ, công cụ đã tạo mạng, subnet và nhóm bảo mật, nhưng API từ chối tạo máy chủ do hết quota. Một tình huống khác là API đã nhận yêu cầu tạo database, resource thực tế đã tồn tại nhưng công cụ hết thời gian chờ trước khi xác nhận trạng thái cuối cùng.

Đây là **thành công một phần (partial success)**. Nó xảy ra vì provisioning thường gồm nhiều thao tác độc lập và phụ thuộc, gọi nhiều API, có thể chạy song song và không được bao bọc trong một giao dịch nguyên tử duy nhất. Khi một thao tác thất bại, những thao tác đã hoàn tất không tự động được hoàn tác toàn bộ.

Điều quan trọng là xác định chính xác tài nguyên nào đã được tạo, tài nguyên nào đang ở trạng thái dở dang, state đang ghi nhận những gì và bước tiếp theo có thể gây thay đổi nào. Nếu chạy lại apply hoặc xóa state ngay mà chưa kiểm tra, nhóm có thể tạo resource trùng, bỏ sót resource mồ côi hoặc phá hủy một thành phần đang được sử dụng.

## 1. Partial success trong IaC là gì?

Partial success là trạng thái một phần công việc triển khai đã hoàn thành, trong khi một hoặc nhiều thao tác khác thất bại hoặc chưa xác định được kết quả.

Ví dụ một môi trường cần tạo VPC, subnet, security group, máy chủ ứng dụng và load balancer. Nếu VPC, subnet và security group đã được tạo, nhưng thao tác tạo máy chủ thất bại, hệ thống đã có một phần hạ tầng. Load balancer có thể chưa được tạo vì phụ thuộc vào máy chủ hoặc nhóm đích. Trạng thái cuối cùng không phải là “không có gì xảy ra”.

| Tình huống | Trạng thái thực tế có thể có | Hành động cần làm rõ |
|---|---|---|
| API từ chối trước khi tạo | Resource chưa tồn tại | Sửa nguyên nhân rồi thử lại |
| API đã nhận yêu cầu nhưng client timeout | Resource có thể đang tạo hoặc đã tồn tại | Truy vấn API để xác định trạng thái |
| Resource được tạo nhưng bước cấu hình tiếp theo lỗi | Resource tồn tại nhưng chưa hoàn chỉnh | Kiểm tra thuộc tính và bước còn thiếu |
| Resource tạo thành công, resource phụ thuộc thất bại | Một phần đồ thị đã hoàn tất | Giữ resource hợp lệ, xử lý dependency lỗi |
| Provider báo lỗi sau khi đã nhận ID | Resource có thể được ghi vào state hoặc chưa | Đối chiếu state và actual state |
| Pipeline bị hủy giữa chừng | Có thể còn thao tác đang chạy hoặc resource đã tạo | Xác nhận tiến trình kết thúc rồi kiểm tra |

Kết quả cần được xác định từ log, state và nền tảng đích. Chỉ nhìn mã thoát khác 0 hoặc thông báo apply failed không đủ để kết luận resource chưa được tạo.

## 2. Vì sao một lần apply không phải giao dịch nguyên tử?

Giao dịch nguyên tử (atomic transaction) thường có ý nghĩa mọi thao tác trong giao dịch cùng thành công hoặc cùng được hoàn tác. Provisioning hạ tầng hiếm khi có bảo đảm như vậy trên toàn bộ nhiều resource và nhiều dịch vụ.

Một lần apply có thể gọi API tạo VPC, chờ VPC sẵn sàng, tạo subnet, tạo security group, tạo máy chủ, chờ máy chủ chuyển sang trạng thái running rồi gắn máy chủ vào load balancer. Các thao tác này có thể thuộc nhiều API, mỗi API có trạng thái và thời gian xử lý riêng. Cloud provider thường xử lý một số yêu cầu bất đồng bộ.

Vì vậy:

- Resource đã tạo thành công có thể tiếp tục tồn tại sau lỗi.
- Một thao tác đã gửi có thể hoàn tất ở nền tảng dù client đã timeout.
- Một resource có thể tồn tại nhưng chưa sẵn sàng cho ứng dụng.
- Các resource độc lập có thể được xử lý song song.
- Resource phụ thuộc vào thao tác thất bại thường không thể tiếp tục đúng thứ tự.
- Cleanup hoặc rollback nếu cần phải là một quy trình có chủ đích.

Không nên giả định công cụ IaC sẽ tự động xóa tất cả tài nguyên đã tạo trước khi gặp lỗi. Việc giữ hay thu hồi từng resource phải dựa trên trạng thái thực tế, dependency và mục tiêu phục hồi.

## 3. Dependency graph ảnh hưởng thế nào khi một resource thất bại?

Công cụ IaC dùng đồ thị phụ thuộc để xác định thứ tự thao tác. Một resource chỉ nên được xử lý sau khi các thành phần tiền đề cần thiết đã sẵn sàng.

~~~mermaid
flowchart TD
    V["VPC"] --> S["Subnet"]
    V --> G["Security group"]
    S --> I["Application instance"]
    G --> I
    I --> T["Target group registration"]
    T --> L["Load balancer"]
    V --> D["Database subnet"]
    D --> DB["Database"]
    DB --> APP["Application configuration"]
    I --> APP
~~~

Giả sử thao tác tạo database thất bại:

- VPC và database subnet có thể đã tạo thành công.
- Database không được tạo hoặc kết quả tạo chưa xác định.
- Các bước phụ thuộc database như cấu hình kết nối ứng dụng có thể không chạy.
- Nhánh tạo máy chủ hoặc tài nguyên độc lập có thể đã hoàn tất nếu không phụ thuộc database.

Trong một đồ thị có nhiều nhánh, một lỗi không nhất thiết làm mọi nhánh khác bị hoàn tác. Bộ lập lịch có thể đã thực hiện các thao tác độc lập đồng thời; các thao tác đã bắt đầu có thể vẫn hoàn tất trong khi công cụ xử lý lỗi. Hành vi chi tiết phụ thuộc công cụ, provider và thời điểm lỗi.

Khi điều tra, hãy xác định lỗi nằm ở nút nào, các nút tiền đề đã hoàn tất chưa và những nút nào đã bắt đầu. Đừng chỉ nhìn dòng cuối cùng của log.

## 4. Phân biệt trạng thái của resource sau lỗi

Một resource có thể ở nhiều trạng thái khác nhau sau khi API hoặc provider báo lỗi.

- **Chưa được tạo:** API từ chối yêu cầu trước khi tạo resource. Có thể sửa nguyên nhân rồi thử lại.
- **Đang tạo:** API chấp nhận yêu cầu nhưng quy trình tạo bất đồng bộ chưa hoàn tất. Cần chờ hoặc truy vấn trạng thái thay vì gửi yêu cầu tạo trùng.
- **Đã tạo và sẵn sàng:** resource tồn tại và hoạt động, nhưng một bước sau đó thất bại. Có thể giữ resource và tiếp tục xử lý phần còn lại.
- **Đã tạo nhưng cấu hình chưa hoàn chỉnh:** resource tồn tại nhưng thiếu rule, association, attachment hoặc cấu hình cần thiết. Cần hoàn tất các bước còn thiếu.
- **Đã tạo nhưng chưa được ghi nhận đúng trong state:** resource tồn tại trên cloud nhưng state không có mapping tương ứng. Cần xem xét import hoặc cách đồng bộ phù hợp.
- **Đã tạo và được ghi nhận nhưng đang ở trạng thái lỗi:** state có thể biết resource, trong khi dịch vụ đích báo failed hoặc degraded. Cần sửa, thay thế hoặc thu hồi theo kế hoạch.

Một số provider có thể ghi nhận ID resource trước khi một bước chờ hoặc đọc sau tạo thất bại; provider khác có thể trả lỗi trước khi state nhận được định danh. Vì vậy, không có quy tắc chung rằng resource bị lỗi luôn có hoặc luôn không có trong state.

## 5. Vai trò của Terraform state trong kết quả thành công một phần

Terraform state liên kết địa chỉ resource trong cấu hình với định danh và thuộc tính mà provider quản lý. Nó giúp Terraform biết resource nào đã tồn tại và tính toán thay đổi ở lần chạy sau.

Sau một lần apply thất bại, state có thể đã ghi nhận các resource tạo thành công trước đó. Tùy resource, provider và giai đoạn xảy ra lỗi, state cũng có thể chứa thông tin về resource mà bước tạo hoặc đọc sau tạo chưa hoàn tất.

Cần hiểu ba điều:

1. **Apply thất bại không đồng nghĩa state không thay đổi.** Các resource đã hoàn tất có thể đã được ghi nhận.
2. **Resource không có trong state chưa chắc không tồn tại.** API có thể đã tạo resource nhưng provider không hoàn tất bước ghi nhận.
3. **State không thay thế việc quan sát actual state.** Cần đối chiếu với API hoặc inventory của nền tảng.

State là dữ liệu quan trọng, có thể chứa thông tin nhạy cảm. Khi cần sao lưu hoặc kiểm tra state, phải dùng backend và quy trình bảo vệ phù hợp. Không gửi nội dung state vào log, ticket hoặc chat không được bảo vệ.

## 6. Ví dụ: tạo máy chủ thất bại sau khi mạng đã được tạo

Giả sử cấu hình Terraform:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "app-test-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.40.1.0/24"
}

resource "aws_security_group" "app" {
  name   = "app-test-sg"
  vpc_id = aws_vpc.app.id
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]
}
~~~

Giả sử VPC, subnet và security group được tạo thành công, nhưng API tạo instance trả lỗi do quota hoặc loại instance không khả dụng.

Kết quả có thể là VPC, subnet và security group tồn tại trên cloud. Instance chưa tồn tại, hoặc yêu cầu tạo instance vẫn đang xử lý nếu lỗi là timeout. Terraform state có thể ghi nhận ba resource đã hoàn tất. Lần plan sau có thể chỉ đề xuất tạo instance, nếu actual state và state đã đồng bộ.

Không nên xóa VPC và subnet ngay chỉ vì instance thất bại. Các resource mạng có thể vẫn hợp lệ và được tái sử dụng trong lần thử tiếp theo. Cần xác minh chúng thuộc đúng lần chạy và không được hệ thống khác sử dụng.

## 7. Ví dụ: API timeout nhưng resource đã được tạo

Một tình huống khó hơn là provider gửi yêu cầu tạo database. Nền tảng tiếp nhận yêu cầu, bắt đầu tạo instance, nhưng client timeout trước khi nhận phản hồi hoàn chỉnh.

Nếu chạy lại apply ngay, công cụ có thể gửi thêm yêu cầu tạo resource thứ hai, nhận lỗi trùng định danh, tạo resource khác nếu tên được sinh tự động hoặc gặp lỗi do quota vì resource đầu tiên vẫn đang được tạo.

Quy trình đúng là truy vấn nền tảng bằng định danh dự kiến, tag, request ID hoặc audit log để biết yêu cầu trước đã tạo ra gì. Nếu resource đang tạo, chờ trạng thái cuối cùng theo cơ chế của dịch vụ. Nếu resource đã sẵn sàng, xác định cách liên kết nó với state. Nếu API xác nhận không có resource, mới xem xét gửi lại yêu cầu.

Timeout là trạng thái kết quả chưa chắc chắn; nó không phải bằng chứng rằng thao tác tạo đã thất bại hoàn toàn.

## 8. Runbook điều tra sau khi apply thất bại

Khi apply báo lỗi, hãy thực hiện các bước theo thứ tự để tránh làm thay đổi tình hình trước khi hiểu trạng thái.

### Bước 1: Dừng các lần apply trùng lặp

- Không chạy lại cùng pipeline nhiều lần liên tiếp.
- Xác nhận tiến trình apply trước đã kết thúc.
- Kiểm tra có job khác đang dùng cùng backend hoặc state không.
- Không force-unlock khi chưa xác minh tiến trình giữ lock đã dừng.
- Tạm dừng automation có thể tiếp tục thay đổi cùng resource nếu runbook cho phép.

### Bước 2: Lưu bằng chứng

- Giữ log đầy đủ của apply.
- Ghi thời gian bắt đầu, thời điểm lỗi và mã lỗi provider/API.
- Ghi resource address, resource ID và request ID nếu có.
- Ghi workspace, backend, environment và commit đang triển khai.
- Bảo vệ file plan, state backup và log nếu chúng chứa dữ liệu nhạy cảm.

Không sao chép secret hoặc toàn bộ state vào incident ticket. Chỉ lưu định danh và bằng chứng cần thiết theo chính sách.

### Bước 3: Xác định resource nào đã hoàn tất

- Đọc log từ đầu để nhận biết thao tác đã thành công.
- Xác định thao tác nào đang chạy khi lỗi xảy ra.
- Xác định resource nào bị chặn do dependency.
- Kiểm tra output và ID mà provider đã trả về.
- Phân biệt lỗi tạo resource với lỗi health check hoặc bước cấu hình sau tạo.

### Bước 4: Kiểm tra state và actual state

- Kiểm tra resource address trong state.
- Dùng lệnh hoặc giao diện đọc state để xác định resource được ghi nhận.
- Truy vấn cloud inventory hoặc API ở chế độ đọc.
- Đối chiếu ID, tag, tên, account, region và thời điểm tạo.
- Tìm resource mồ côi hoặc resource đang ở trạng thái provisioning.

### Bước 5: Chọn hướng khôi phục

Với từng resource, quyết định giữ và tiếp tục sử dụng, chờ thao tác bất đồng bộ hoàn tất, import resource đã tồn tại vào state, sửa cấu hình và retry, thay thế resource lỗi hoặc thu hồi resource tạm không còn cần thiết. Mỗi quyết định cần được review theo dependency và rủi ro dữ liệu.

## 9. Các lệnh Terraform hữu ích khi điều tra

Các lệnh sau hỗ trợ kiểm tra trạng thái; chúng không tự giải quyết mọi trường hợp partial success.

Xem resource mà state đang quản lý:

~~~bash
terraform state list
~~~

Xem chi tiết một resource trong state:

~~~bash
terraform state show aws_instance.app
~~~

Xem trạng thái và output đã lưu:

~~~bash
terraform show
~~~

Tạo plan để đối chiếu cấu hình, state và actual state:

~~~bash
terraform plan
~~~

Tạo plan refresh-only để xem thay đổi state dựa trên thông tin provider đọc được:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plan không sửa resource trên cloud. Nó giúp review cách state sẽ được cập nhật theo trạng thái đang quan sát. Nếu resource không có trong state, refresh thông thường không tự tìm và quản lý mọi resource mồ côi.

Có thể sao lưu state trước một thao tác state management bằng quy trình bảo vệ của backend. Ví dụ, lệnh terraform state pull xuất state hiện tại; đầu ra phải được lưu ở nơi được mã hóa và giới hạn quyền vì state có thể chứa secret.

Không xóa file state, xóa resource mapping hoặc sửa JSON state bằng tay để làm sạch lỗi. Những thao tác đó có thể khiến Terraform mất khả năng theo dõi resource vẫn còn trên cloud.

## 10. Khi resource tồn tại nhưng chưa có trong state

Nếu kiểm tra xác nhận resource đã được tạo nhưng state không có địa chỉ tương ứng, có thể cần import resource để Terraform tiếp tục quản lý.

Với phiên bản Terraform hỗ trợ import block, cấu hình có thể khai báo:

~~~hcl
import {
  to = aws_instance.app
  id = "i-0123456789abcdef0"
}
~~~

Trước khi import:

- Xác định đúng resource ID và account/region.
- Viết resource block mô tả resource hiện tại.
- Kiểm tra resource chưa được quản lý ở một địa chỉ state khác.
- Xác minh không có state khác đang sở hữu cùng resource.
- Tạo plan import và review các thay đổi đi kèm.

Import chỉ liên kết resource hiện có với địa chỉ trong state. Nó không tự tạo ra cấu hình hoàn chỉnh và không bảo đảm Terraform sẽ không đề xuất cập nhật hoặc thay thế sau đó. Sau import, chạy plan và xem kỹ thuộc tính nào khác desired configuration.

Nếu resource chỉ tồn tại tạm thời và cần xóa, vẫn phải xác minh owner, dependency và cách thu hồi. Không import một resource chỉ để xóa nó nếu quy trình hoặc công cụ khác đang sở hữu resource đó.

## 11. Khi resource được ghi trong state nhưng actual state không còn

Trường hợp ngược lại là state vẫn có resource address và ID, nhưng resource đã bị xóa thủ công hoặc không còn tồn tại trên nền tảng.

Một plan thông thường có thể phát hiện resource bị mất và đề xuất tạo lại nếu cấu hình vẫn yêu cầu resource đó. Trước khi apply, cần xác định:

- Resource bị xóa có chủ đích hay do sự cố?
- Có dữ liệu hoặc attachment cần phục hồi không?
- Resource phụ thuộc có còn trỏ tới ID cũ không?
- Việc tạo lại có sinh endpoint hoặc ID mới ảnh hưởng hệ thống khác không?
- Có cần restore từ snapshot hoặc backup thay vì tạo mới rỗng không?

Nếu resource là database hoặc storage có dữ liệu, không nên mặc định tạo lại là đủ. Có thể cần restore, recover hoặc chuyển dữ liệu trước khi đưa ứng dụng hoạt động.

Nếu resource đã bị thay thế bên ngoài IaC, cần xác định resource mới có phải được import vào địa chỉ cũ hay được quản lý như một resource mới. Thực hiện bằng thao tác state được hỗ trợ và review plan trước khi apply.

## 12. Sửa nguyên nhân rồi retry có kiểm soát

Sau khi hiểu trạng thái, sửa nguyên nhân gốc của lỗi trước khi thử lại.

| Nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Quota/capacity | Hết quota instance hoặc IP | Kiểm tra quota, giảm quy mô hoặc xin tăng hạn mức |
| Input không hợp lệ | CIDR chồng lấn, tên sai quy tắc | Sửa biến và validation |
| Permission | Role thiếu quyền tạo resource | Cấp đúng quyền tối thiểu |
| Dependency chưa sẵn sàng | API trả lỗi vì subnet hoặc policy chưa sẵn sàng | Kiểm tra dependency và readiness |
| Provider/API timeout | Tạo resource lâu hơn timeout | Xác minh actual state, điều chỉnh timeout khi có căn cứ |
| Region/AZ không hỗ trợ | Loại instance không khả dụng | Chọn cấu hình được hỗ trợ |
| Giới hạn dịch vụ | Vượt số rule, attachment hoặc API rate | Giảm concurrency hoặc điều chỉnh thiết kế |
| Policy từ chối | Resource không đạt yêu cầu bảo mật | Sửa cấu hình theo policy đã duyệt |

Sau khi sửa:

1. Xác nhận không còn apply cũ đang chạy.
2. Xác minh resource đã tạo ở lần trước.
3. Đồng bộ hoặc import state nếu cần.
4. Tạo plan mới.
5. Review create, update, replace và destroy.
6. Chỉ apply khi plan phản ánh đúng trạng thái và mục tiêu.

Không retry liên tục một thao tác timeout khi chưa biết request trước đã được chấp nhận hay chưa. Với API hỗ trợ idempotency token, sử dụng đúng cơ chế để tránh tạo trùng khi gửi lại yêu cầu.

## 13. Khi nào nên thay thế resource bị lỗi?

Một resource có thể đã tạo nhưng ở trạng thái lỗi, cấu hình không hợp lệ hoặc không thể phục hồi. Khi đó, thay thế có thể là hướng xử lý phù hợp.

Trước khi thay thế, cần xác minh resource có lưu dữ liệu hay trạng thái duy nhất không, có thể tạo resource mới song song không, có cần chuyển traffic hoặc attachment không, dependency nào đang tham chiếu ID cũ, có deletion protection hay lifecycle guard không, và có cần snapshot trước khi thu hồi không.

Terraform hỗ trợ tùy chọn replace để yêu cầu thay thế một resource cụ thể trong plan:

~~~bash
terraform plan -replace=aws_instance.app
~~~

Đọc plan để xác nhận thao tác destroy/create dự kiến. Chỉ apply khi đã đánh giá dependency, dữ liệu và phương án chuyển đổi. Replace không phải cách sửa mọi lỗi create; nếu resource chưa tồn tại hoặc state không đúng, cần giải quyết mapping trước.

Với database hoặc volume, thay thế có thể mang rủi ro dữ liệu cao hơn nhiều so với máy chủ stateless. Cần chọn phương án restore, migration hoặc failover phù hợp.

## 14. Roll forward và rollback sau partial success

Có hai hướng phục hồi phổ biến.

**Roll forward** là sửa nguyên nhân và tiếp tục đưa hệ thống tới trạng thái mong muốn. Ví dụ, VPC và subnet đã tạo thành công; nhóm sửa quota rồi tạo instance còn thiếu.

**Rollback** là đưa hệ thống về trạng thái trước thay đổi bằng cách thu hồi các resource đã tạo hoặc khôi phục cấu hình trước đó. Ví dụ, một môi trường thử nghiệm đã tạo một phần nhưng không còn cần thiết; nhóm lập destroy plan để thu hồi các resource thuộc lần chạy.

Không phải lúc nào rollback cũng an toàn:

- Resource có thể đã nhận dữ liệu mới.
- Resource khác có thể đã bắt đầu sử dụng nó.
- Việc xóa có thể không đảo ngược được.
- Snapshot hoặc backup có thể cần thiết trước khi thu hồi.
- Một số thao tác bên ngoài IaC không có hành động rollback tự động.

Trong production, roll forward thường được ưu tiên nếu có thể khôi phục trạng thái đúng mà không phá hủy dữ liệu. Với môi trường ephemeral được cô lập, rollback/destroy có thể đơn giản hơn. Quyết định phụ thuộc mục tiêu sự cố, dependency và chính sách dữ liệu.

## 15. Không dùng các thao tác nguy hiểm để che partial success

Một số thao tác có thể khiến state và hạ tầng lệch nhau nghiêm trọng nếu dùng sai.

- **Xóa state:** không xóa state để buộc Terraform bắt đầu lại. Resource vẫn có thể tồn tại và trở thành orphan.
- **terraform state rm:** lệnh này bỏ resource khỏi state, không xóa resource trên cloud. Chỉ dùng khi chủ đích là ngừng quản lý resource đó và đã có kế hoạch ownership khác.
- **Force unlock:** không force-unlock khi một apply vẫn đang chạy hoặc chưa rõ trạng thái. Có thể dẫn đến hai tiến trình cùng cập nhật state.
- **Apply lặp liên tục:** có thể tạo trùng hoặc gây thêm lỗi nếu API trước vẫn đang xử lý.
- **Target tùy tiện:** target có thể bỏ qua phần dependency hoặc thay đổi cần thiết trong plan tổng thể. Đây là công cụ cho trường hợp ngoại lệ có chủ đích, không phải cách mặc định để sửa mọi lần apply lỗi.
- **Tắt refresh:** bỏ qua thông tin actual state có thể che drift và khiến plan không phản ánh resource hiện tại.
- **Xóa thủ công trên cloud:** thao tác console có thể làm state mất mapping hoặc phá dependency. Nếu cần can thiệp, phải ghi nhận và đồng bộ lại qua quy trình.

## 16. Runbook khôi phục theo từng nhóm kết quả

Sau khi thu thập log, state và actual state, có thể áp dụng bảng quyết định sau:

| State ghi nhận? | Resource thực tế? | Trạng thái | Hướng xử lý |
|---|---|---|---|
| Có | Có | Resource khỏe mạnh | Giữ và tiếp tục xử lý phần còn thiếu |
| Có | Có | Resource đang tạo | Chờ hoặc truy vấn trạng thái; không gửi create trùng |
| Có | Có | Resource lỗi | Đánh giá sửa tại chỗ, restore hoặc replace |
| Không | Có | Resource đã sẵn sàng | Xem xét import và plan reconcile |
| Không | Có | Resource đang tạo/dở dang | Theo dõi, xác định có thể hoàn tất hay cần thu hồi |
| Có | Không | Resource bị mất | Xác định có chủ đích; plan recreate hoặc restore dữ liệu |
| Không | Không | Chưa được tạo | Sửa nguyên nhân và retry |
| Không rõ | Không rõ | Timeout hoặc mất kết nối | Truy vấn API/audit log trước khi retry |

Runbook ngắn:

1. Dừng retry và xác nhận apply cũ đã kết thúc.
2. Giữ log, request ID và thông tin môi trường.
3. Kiểm tra state và actual state ở chế độ đọc.
4. Lập danh sách resource thành công, thất bại, đang tạo và bị bỏ sót.
5. Đánh giá dependency và dữ liệu.
6. Chọn giữ, chờ, import, retry, replace hoặc cleanup.
7. Sửa nguyên nhân gốc.
8. Tạo plan mới và review toàn bộ hành động.
9. Apply bằng đúng backend, workspace và danh tính.
10. Xác minh dịch vụ và state sau triển khai.
11. Ghi incident, quyết định và bài học.

## 17. Ví dụ tổng hợp: triển khai môi trường ứng dụng thất bại ở database

Một pipeline tạo môi trường kiểm thử gồm network, database và application. Network tạo thành công. API database nhận yêu cầu nhưng provider timeout khi chờ database chuyển sang trạng thái available. Application chưa được cấu hình vì phụ thuộc database endpoint.

**Bước 1 — Dừng retry:** xác nhận pipeline đầu tiên đã kết thúc và không có job khác dùng cùng state.

**Bước 2 — Kiểm tra log:** tìm resource address, request ID và thời điểm timeout. Xác định provider timeout xảy ra ở bước tạo hay bước chờ readiness.

**Bước 3 — Kiểm tra actual state:** truy vấn database theo identifier, account và region. Nếu database đang tạo, chờ trạng thái hoàn tất. Nếu đã available, ghi nhận ID và endpoint thực tế.

**Bước 4 — Kiểm tra state:** xác minh Terraform đã ghi nhận database hay chưa. Network đã tạo có thể đã có trong state.

**Bước 5 — Đồng bộ:** nếu database tồn tại nhưng chưa có trong state, chuẩn bị resource block phù hợp và import theo quy trình. Nếu đã có trong state, dùng plan để xem Terraform quan sát trạng thái thế nào.

**Bước 6 — Tạo plan mới:** xác minh plan không tạo database thứ hai, không thay đổi network ngoài dự kiến và có thể tiếp tục cấu hình application.

**Bước 7 — Apply và xác minh:** hoàn tất các resource phụ thuộc, kiểm tra kết nối ứng dụng tới database, health check và dữ liệu thử nghiệm.

Nếu database không tồn tại vì API đã từ chối yêu cầu, nhóm sửa nguyên nhân rồi retry. Nếu database tồn tại nhưng không thể phục hồi, cần đánh giá snapshot và dữ liệu trước khi thay thế hoặc thu hồi.

Ví dụ này cho thấy lỗi timeout không đủ để quyết định resource chưa được tạo. Chỉ khi đã đối chiếu state và actual state, nhóm mới chọn được cách phục hồi an toàn.

## 18. Phòng ngừa partial success và giảm tác động

Không thể loại bỏ hoàn toàn lỗi một phần khi provisioning nhiều dịch vụ, nhưng có thể giảm xác suất và giới hạn ảnh hưởng.

- Chia triển khai thành các thành phần có trách nhiệm và vòng đời rõ ràng.
- Kiểm tra cú pháp, validate, policy và plan trước khi apply.
- Dùng dependency graph rõ ràng, tránh phụ thuộc ngầm.
- Kiểm tra quota, capacity và quyền trước khi tạo resource lớn.
- Chọn timeout phù hợp với thời gian provisioning thực tế.
- Dùng idempotency token nếu API hỗ trợ.
- Giới hạn concurrency phù hợp với API rate limit.
- Dùng tag có owner, environment và deployment ID.
- Bảo vệ state backend, bật locking và backup theo chính sách.
- Thiết kế resource có dữ liệu với backup, retention và phương án restore.
- Dùng môi trường test cô lập để diễn tập lỗi.
- Ghi log có resource address, request ID và operation ID.
- Có cleanup job cho resource ephemeral bị bỏ lại sau thất bại.
- Thiết kế runbook cho import, retry, replace và rollback.

Các biện pháp này không bảo đảm mọi lần apply sẽ hoàn tất. Chúng giúp nhóm quan sát được điều gì đã xảy ra và xử lý phần còn lại một cách có kiểm soát.

## 19. Những hiểu lầm thường gặp

**Apply thất bại nghĩa là không có resource nào được tạo.** Một phần resource có thể đã hoàn tất hoặc đang được tạo bất đồng bộ.

**Terraform tự rollback mọi thay đổi trước lỗi.** Provisioning không phải một giao dịch nguyên tử trên toàn bộ dịch vụ. Resource đã tạo có thể vẫn tồn tại.

**Resource không có trong state chắc chắn không tồn tại.** API có thể đã tạo resource nhưng provider chưa ghi nhận thành công.

**Chạy apply lại ngay sẽ tự sửa.** Nếu yêu cầu trước đã được chấp nhận, lần chạy mới có thể tạo trùng hoặc gặp xung đột.

**Refresh-only sẽ tìm mọi resource mồ côi.** Refresh chủ yếu đọc resource đã được state quản lý; resource ngoài state cần inventory và import hoặc cleanup riêng.

**Import xong là cấu hình đã đúng.** Import chỉ liên kết resource với state. Cần resource block phù hợp và plan review.

**Xóa state là cách khôi phục nhanh.** Có thể làm mất mapping tới resource đang tồn tại và tăng số lượng orphan resource.

**Target đúng resource lỗi là đủ.** Một thay đổi có thể ảnh hưởng dependency và resource liên quan. Cần xem plan tổng thể và chỉ dùng target khi có lý do cụ thể.

## 20. Checklist sau khi một resource tạo thất bại

Ngay sau lỗi:

- Apply cũ đã kết thúc chưa?
- Có pipeline hoặc tiến trình khác đang dùng state không?
- Log có resource address, request ID và lỗi provider/API không?
- Thao tác thất bại trước hay sau khi API nhận yêu cầu?
- Có thao tác độc lập nào đã hoàn tất hoặc đang chạy không?

Khi điều tra:

- Resource nào đã có trong state?
- Resource nào đang tồn tại trên cloud?
- Có resource nào đang provisioning hoặc ở trạng thái failed không?
- Có resource mồ côi hoặc resource trùng không?
- Dependency nào bị chặn vì lỗi?
- Có dữ liệu, snapshot hoặc attachment cần bảo vệ không?

Trước khi retry hoặc cleanup:

- Nguyên nhân gốc đã được sửa chưa?
- Resource đã tồn tại có cần import không?
- Có cần chờ thao tác bất đồng bộ hoàn tất không?
- Retry có thể tạo resource trùng không?
- Replace hoặc destroy có ảnh hưởng dữ liệu và dịch vụ không?
- Plan mới có được review đầy đủ không?
- Đúng backend, workspace, account, region và credential chưa?

Sau khôi phục:

- State có ánh xạ đúng resource thực tế không?
- Các dependency đã hoàn tất chưa?
- Dịch vụ có vượt health check và kiểm tra nghiệp vụ không?
- Resource tạm hoặc orphan đã được thu hồi chưa?
- Incident record có lưu nguyên nhân, quyết định và kết quả không?

Hiểu kết quả thành công một phần giúp nhóm không đánh đồng lỗi triển khai với việc mọi thao tác đều chưa xảy ra. Khi apply thất bại, hãy dừng retry, đối chiếu log, state và actual state, rồi chọn giữ, chờ, import, sửa và retry, thay thế hoặc cleanup theo dependency. Cách xử lý có bằng chứng giúp khôi phục hạ tầng an toàn và tránh làm một sự cố ban đầu trở nên nghiêm trọng hơn.

