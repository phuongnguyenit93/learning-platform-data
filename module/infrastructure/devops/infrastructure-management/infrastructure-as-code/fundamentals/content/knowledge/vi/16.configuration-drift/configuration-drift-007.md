# Phối hợp sau thay đổi khẩn cấp thực hiện ngoài IaC

Trong sự cố production, nhóm vận hành đôi khi phải thay đổi hạ tầng trực tiếp qua cloud console, CLI hoặc API để khôi phục dịch vụ. Ví dụ, mở tạm một rule mạng để khôi phục kết nối, tăng kích thước máy chủ database, thay đổi số bản sao ứng dụng hoặc chuyển lưu lượng sang vùng còn hoạt động.

Những thao tác này có thể cần thiết để xử lý sự cố nhanh chóng, nhưng chúng tạo ra **configuration drift**: trạng thái thực tế không còn khớp với cấu hình Infrastructure as Code (IaC). Nếu pipeline chạy lại mà chưa đánh giá thay đổi khẩn cấp, công cụ có thể hoàn nguyên biện pháp đang giúp dịch vụ phục hồi, tạo thêm resource, thay thế resource hoặc xóa một tài nguyên vừa được tạo thủ công.

Sau sự cố, nhóm cần phối hợp giữa người xử lý, chủ sở hữu dịch vụ và người quản lý IaC để ghi nhận thay đổi, xác định trạng thái nào cần giữ, đồng bộ state và mã nguồn, rồi triển khai lại theo quy trình có kiểm soát. Mục tiêu là khôi phục tính nhất quán mà không làm mất dấu quyết định vận hành trong sự cố.

## 1. Vì sao thay đổi khẩn cấp ngoài IaC tạo ra drift?

IaC mô tả trạng thái mong muốn của hạ tầng. Công cụ dùng cấu hình, state và thông tin đọc từ provider để tính toán những thao tác cần thiết. Khi người vận hành thay đổi resource trực tiếp bên ngoài IaC, cấu hình và actual state có thể khác nhau.

Ví dụ:

- Mã IaC giới hạn SSH chỉ từ mạng quản trị, nhưng người trực ca mở tạm SSH từ một địa chỉ hỗ trợ khẩn cấp.
- Mã khai báo database instance class nhỏ, nhưng người vận hành tăng kích thước để giảm nghẽn.
- Mã khai báo ba máy ứng dụng, nhưng người vận hành tăng lên sáu bản sao để hấp thụ tải.
- Một máy chủ lỗi được thay bằng máy mới qua console, nhưng state vẫn ghi ID máy cũ.
- Một rule mạng hoặc volume được tạo thủ công để khôi phục dịch vụ nhưng chưa có resource tương ứng trong state.

Thay đổi trực tiếp có thể giúp dịch vụ hoạt động trở lại. Tuy nhiên, nếu không được ghi nhận và xử lý sau sự cố, nhóm sẽ gặp các rủi ro:

- Lần apply tiếp theo có thể hoàn nguyên thay đổi đang cần thiết.
- Mã IaC không phản ánh cấu hình mà nhóm đang vận hành.
- Người khác không biết lý do, người thực hiện hoặc thời hạn của thay đổi.
- Resource tạo thủ công có thể không được quản lý và bảo vệ bởi IaC.
- Các lần plan tiếp theo có thể đề xuất replace hoặc destroy ngoài dự kiến.
- Kiểm toán và điều tra sự cố thiếu bằng chứng về trạng thái trước và sau.

Drift sau thay đổi khẩn cấp không nhất thiết là lỗi của người xử lý sự cố. Đó là hệ quả cần được quản lý khi quy trình ứng phó cho phép thao tác ngoài luồng IaC.

## 2. Các nguyên tắc phối hợp sau sự cố

Một quy trình tốt cần giữ được tốc độ ứng phó và khả năng kiểm soát thay đổi lâu dài.

**Ưu tiên ổn định dịch vụ.** Trong thời điểm sự cố, người xử lý tuân theo runbook và quyền break-glass đã được phê duyệt. Không trì hoãn biện pháp phục hồi cần thiết chỉ để cập nhật mã IaC ngay lập tức.

**Ghi nhận ngay khi có thể.** Lưu lại resource đã thay đổi, giá trị trước và sau, người thực hiện, thời gian, lý do, ticket hoặc incident ID và kết quả quan sát.

**Không để tự động hóa hoàn nguyên một cách bất ngờ.** Trước khi pipeline apply hoặc controller reconcile, xác định liệu thay đổi khẩn cấp có còn cần thiết hay không và hệ thống tự động nào đang quản lý thuộc tính đó.

**Một nguồn sở hữu cho mỗi thuộc tính.** Xác định công cụ hoặc nhóm nào chịu trách nhiệm cho giá trị sau cùng. Tránh để IaC, autoscaler, controller và người vận hành cùng ghi một trường mà không có quy tắc phối hợp.

**Phân biệt thay đổi tạm thời và thay đổi lâu dài.** Một biện pháp break-glass thường có thời hạn. Nếu quyết định giữ nó lâu dài, cần đưa quyết định đó vào mã, policy và review.

**Khôi phục quy trình chuẩn sau khi xử lý.** Sau khi IaC, state và hạ tầng đã được đối chiếu, triển khai lại qua pipeline được phê duyệt và xác minh dịch vụ.

## 3. Phân loại thay đổi trước khi đồng bộ

Không nên áp dụng cùng một cách xử lý cho mọi thay đổi ngoài IaC. Trước tiên, xác định thay đổi thuộc trường hợp nào.

| Loại thay đổi | Ví dụ | Hướng xử lý sau sự cố |
|---|---|---|
| Tạm thời để phục hồi | Mở rule mạng trong 30 phút để khôi phục truy cập | Giữ trong thời gian cần thiết, đặt thời điểm hết hạn và hoàn nguyên có kiểm soát |
| Thay đổi được chấp nhận lâu dài | Tăng dung lượng database vì nhu cầu vận hành đã thay đổi | Cập nhật mã và review để IaC phản ánh quyết định mới |
| Resource được tạo thủ công | Tạo volume hoặc rule mới để khôi phục dịch vụ | Xác định có giữ không; nếu giữ thì đưa vào quản lý bằng import hoặc cấu hình phù hợp |
| Resource bị thay thế thủ công | Máy chủ cũ được thay bằng máy mới qua console | Đối chiếu ID, dependency và state; cập nhật địa chỉ hoặc import resource mới nếu cần |
| Thay đổi do controller khác | Autoscaler tăng số replica | Xác định controller sở hữu thuộc tính và điều chỉnh ranh giới quản lý |
| Thay đổi không được chấp thuận | Mở rộng quyền truy cập do thao tác nhầm | Đánh giá tác động và khôi phục cấu hình đã được phê duyệt |

Có thể dùng ba quyết định chính:

1. **Giữ thay đổi:** thay đổi trở thành một phần của desired state mới.
2. **Hoàn nguyên thay đổi:** trạng thái IaC đã phê duyệt vẫn đúng và biện pháp khẩn cấp không còn cần thiết.
3. **Giữ tạm thời rồi hoàn nguyên:** thay đổi đang cần cho đến khi có điều kiện an toàn để trở về cấu hình chuẩn.

Quyết định cần được ghi nhận cùng người chịu trách nhiệm và điều kiện kết thúc. Không để một thay đổi tạm thời tồn tại vô thời hạn chỉ vì dịch vụ hiện đang hoạt động.

## 4. Ghi nhận bằng chứng ngay sau thao tác break-glass

Trước khi sửa mã hoặc state, nhóm cần có hồ sơ đủ để tái dựng điều gì đã xảy ra.

Một bản ghi thay đổi khẩn cấp nên có:

- Incident ID hoặc ticket liên quan.
- Resource ID, tên, môi trường, tài khoản và vùng triển khai.
- Người thực hiện và vai trò được sử dụng.
- Thời điểm bắt đầu và kết thúc thao tác.
- Giá trị hoặc cấu hình trước thay đổi.
- Giá trị hoặc cấu hình sau thay đổi.
- Lý do kỹ thuật và triệu chứng cần xử lý.
- Lệnh, API hoặc thao tác console đã dùng nếu có thể lưu an toàn.
- Kết quả quan sát sau thay đổi: health check, metrics, log hoặc kiểm tra nghiệp vụ.
- Người phê duyệt hoặc người xác nhận sau sự cố.
- Thời hạn của thay đổi tạm thời và người chịu trách nhiệm hoàn nguyên.

Không ghi plaintext secret, token hoặc private key vào ticket, log hay nội dung PR. Với credential, ghi định danh secret, hệ thống cấp và quy trình rotation phù hợp.

Nếu nền tảng có audit log, hãy liên kết sự kiện API với incident record. Audit log giúp xác nhận ai đã thay đổi gì và khi nào; bản ghi vận hành giải thích vì sao thay đổi được thực hiện.

## 5. Kiểm soát pipeline và các bộ điều khiển trước khi reconcile

Trước khi chạy plan hoặc apply, cần biết những tiến trình nào có thể tiếp tục thay đổi resource.

Ví dụ:

- Pipeline IaC có thể đang chờ apply từ một pull request cũ.
- Lịch drift remediation có thể tự động tạo hoặc áp dụng thay đổi.
- Một controller liên tục có thể ghi đè số replica hoặc cấu hình runtime.
- Autoscaler có thể điều chỉnh capacity theo tải.
- Một nhóm vận hành khác có thể đang xử lý cùng incident.

Các bước phối hợp:

1. Thông báo trạng thái incident và resource đang được xử lý cho nhóm sở hữu IaC.
2. Kiểm tra có apply hoặc plan đang chạy cho cùng state không.
3. Dừng hoặc tạm hoãn job tự động có nguy cơ hoàn nguyên thay đổi khẩn cấp, theo cơ chế vận hành được phê duyệt.
4. Chỉ giới hạn automation liên quan tới resource hoặc môi trường bị ảnh hưởng; tránh vô hiệu hóa rộng hơn mức cần thiết.
5. Xác định controller nào đang sở hữu các thuộc tính runtime.
6. Bảo đảm không có hai lần apply đồng thời ghi cùng state.

State locking của Terraform giúp ngăn nhiều tiến trình Terraform cập nhật cùng state đồng thời nếu backend hỗ trợ khóa. Nó không ngăn một người thay đổi resource trực tiếp trên cloud, cũng không khóa các hệ thống controller khác. Vì vậy, khóa state là một phần của phối hợp chứ không thay thế trao đổi giữa các nhóm.

Không dùng state lock force-unlock chỉ để vượt qua một tiến trình chưa rõ trạng thái. Trước tiên cần xác định tiến trình giữ khóa đã kết thúc hay chưa và làm theo quy trình backend.

## 6. Quan sát actual state và đối chiếu với state IaC

Sau khi có hồ sơ sự cố và kiểm soát được các tiến trình liên quan, nhóm thu thập trạng thái hiện tại.

Cần phân biệt:

- **Desired state:** cấu hình được nhóm chấp thuận trong mã IaC.
- **IaC state:** dữ liệu công cụ dùng để theo dõi resource và định danh trên nền tảng.
- **Actual state:** resource và thuộc tính hiện đang tồn tại trên nền tảng.

Một thay đổi trực tiếp có thể làm actual state khác desired state. Nếu provider đã quan sát được thay đổi, state cục bộ hoặc state từ xa có thể được làm mới trong quá trình plan. Tuy nhiên, nhóm vẫn phải xác định quyết định vận hành: giữ, hoàn nguyên hay giữ tạm thời.

Với Terraform, có thể tạo một plan chỉ nhằm cập nhật state theo thông tin quan sát được:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plan giúp xem những thay đổi state và output mà Terraform dự kiến ghi nhận từ resource hiện tại. Nó không tự sửa resource trên cloud để khớp mã.

Nếu nhóm quyết định chấp nhận trạng thái thực tế đã thay đổi vào state, có thể review và apply refresh-only plan theo quy trình. Nếu nhóm quyết định hoàn nguyên thay đổi, một plan thông thường sau khi đánh giá sẽ cho biết hành động cần thiết để đưa resource về cấu hình khai báo.

Cần lưu ý:

- Refresh-only cập nhật cách Terraform ghi nhận resource; nó không cập nhật file cấu hình.
- Một plan thông thường vẫn có thể đề xuất thay đổi để actual state khớp desired state trong mã.
- Nếu provider không đọc được một thuộc tính hoặc API trả về dữ liệu chưa nhất quán, kết quả quan sát có thể chưa đầy đủ.
- Không dùng chế độ bỏ refresh để che drift trong quá trình xử lý sự cố.
- Không xóa state để buộc công cụ tạo lại resource.

## 7. Quyết định giữ hay hoàn nguyên thay đổi

Đây là bước quan trọng nhất sau khi đã hiểu trạng thái thực tế.

### Giữ thay đổi làm trạng thái mong muốn mới

Nếu incident chứng minh cấu hình cũ không còn phù hợp, nhóm có thể quyết định giữ thay đổi.

Ví dụ, database đã được tăng kích thước để phục hồi dịch vụ và đánh giá sau sự cố cho thấy capacity mới là mức cần thiết lâu dài.

Quy trình:

1. Ghi quyết định và lý do trong incident record.
2. Cập nhật biến, resource hoặc module IaC tương ứng.
3. Bổ sung kiểm thử và policy cần thiết.
4. Tạo pull request có liên kết incident.
5. Tạo plan để xác minh cấu hình mới không gây thay đổi ngoài dự kiến.
6. Review và phê duyệt.
7. Apply qua pipeline chuẩn.
8. Xác minh plan tiếp theo không còn đề xuất thay đổi ngoài ý muốn.

Nếu thay đổi trực tiếp trên cloud đã đưa resource về giá trị mới, plan sau khi mã được cập nhật có thể không còn cần thay đổi resource. Điều đó vẫn cần được xác minh bằng provider và state hiện tại.

### Hoàn nguyên về trạng thái đã được phê duyệt

Nếu thay đổi chỉ nhằm khắc phục tạm thời và điều kiện phục hồi đã ổn định, nhóm có thể đưa resource về cấu hình chuẩn.

Ví dụ, rule SSH khẩn cấp được mở để xử lý sự cố. Sau khi đường quản trị chuẩn hoạt động, nhóm xác nhận có thể đóng rule tạm thời.

Quy trình:

1. Kiểm tra biện pháp thay thế đã sẵn sàng.
2. Xác nhận không còn phiên hoặc tác vụ phụ thuộc vào rule tạm thời.
3. Tạo plan để đóng rule hoặc khôi phục thuộc tính cũ.
4. Review tác động và xác nhận không làm mất đường truy cập cần thiết.
5. Apply theo pipeline được phép.
6. Kiểm tra kết nối, log và trạng thái bảo mật sau hoàn nguyên.
7. Đóng incident task và ghi lại thời điểm hoàn nguyên.

### Giữ tạm thời với thời hạn rõ ràng

Có những thay đổi không thể hoàn nguyên ngay. Ví dụ, nhóm cần giữ kích thước database lớn hơn cho đến khi hoàn thành tối ưu truy vấn.

Trong trường hợp này, ghi rõ:

- Lý do giữ tạm.
- Giá trị hiện tại và giá trị mục tiêu cuối cùng.
- Điều kiện cho phép hoàn nguyên.
- Thời hạn hoặc ngày đánh giá lại.
- Người chịu trách nhiệm.
- Cảnh báo hoặc ticket tự nhắc khi gần hết hạn.

Nếu IaC vẫn khai báo giá trị cũ, plan thông thường có thể đề xuất hoàn nguyên ngay. Nhóm cần kiểm soát pipeline hoặc cập nhật cấu hình tạm thời có review để tránh một lần apply tự động làm mất biện pháp đang cần. Mọi ngoại lệ phải có thời hạn và cách kết thúc.

## 8. Cập nhật mã IaC để phản ánh quyết định đã chấp thuận

Khi quyết định giữ thay đổi, mã IaC phải trở thành nguồn thể hiện trạng thái mới.

Những phần có thể cần cập nhật:

- Giá trị biến hoặc file cấu hình theo môi trường.
- Thuộc tính resource.
- Input/output giữa module.
- Policy và rule bảo mật.
- Cấu hình autoscaling hoặc controller.
- Phiên bản image, package hoặc module.
- Tài liệu vận hành và kiểm thử.
- Cấu hình backup, retention và cảnh báo nếu thay đổi làm tăng rủi ro.

Không đưa giá trị chỉ dùng một lần hoặc phụ thuộc sự cố vào mặc định chung của module nếu các môi trường khác không cần. Ưu tiên truyền đầu vào có tên và phạm vi rõ ràng.

Ví dụ, nếu capacity database production được điều chỉnh lâu dài, cập nhật biến theo môi trường:

~~~hcl
variable "database_instance_class" {
  description = "Kích thước instance database theo môi trường"
  type        = string
}

resource "aws_db_instance" "primary" {
  identifier     = "orders-production"
  instance_class = var.database_instance_class
}
~~~

Giá trị thực tế của biến được quản lý ở cấu hình production và phải được review. Không đưa thông tin nhạy cảm vào biến thường hoặc file được commit nếu chính sách yêu cầu secret manager.

Pull request nên nêu:

- Incident ID.
- Thay đổi ngoài IaC đã thực hiện.
- Quyết định giữ, hoàn nguyên hay giữ tạm.
- File và resource được cập nhật.
- Tác động dự kiến lên state và hạ tầng.
- Kết quả test, validate và plan.
- Người review và điều kiện hết hạn nếu là ngoại lệ tạm thời.

## 9. Xử lý resource được tạo thủ công ngoài IaC

Một tình huống khác là người vận hành tạo resource mới trực tiếp trên nền tảng để khôi phục dịch vụ. Khi đó, resource có thể chưa được quản lý trong state.

Trước khi import, cần xác định:

- Resource có cần tồn tại lâu dài không?
- Có resource IaC nào đã quản lý cùng chức năng không?
- Resource mới có trùng hoặc xung đột với resource khác không?
- Địa chỉ logic trong cấu hình sẽ là gì?
- Các thuộc tính quan trọng và dependency đã được mô tả chưa?
- Có thể import mà không gây thay đổi hoặc thay thế ngoài dự kiến không?

Terraform hỗ trợ import block để khai báo resource hiện có cần được đưa vào state:

~~~hcl
import {
  to = aws_instance.recovered
  id = "i-0123456789abcdef0"
}

resource "aws_instance" "recovered" {
  ami           = var.recovered_ami_id
  instance_type = var.recovered_instance_type
}
~~~

Đây là ví dụ minh họa. Resource block cần mô tả các thuộc tính phù hợp với đối tượng hiện có và schema provider. Sau khi import, tạo plan để xem Terraform muốn thay đổi gì. Không giả định import tự động tạo ra một cấu hình đầy đủ hoặc bảo đảm plan sẽ không có thay đổi.

Nếu resource chỉ là biện pháp tạm thời và sẽ bị thu hồi, nhóm có thể không cần đưa nó vào state dài hạn. Tuy nhiên, vẫn phải ghi nhận quyền sở hữu, dependency, thời hạn và quy trình xóa để tránh resource mồ côi.

## 10. Xử lý resource bị thay thế thủ công

Trong sự cố, người vận hành có thể xóa một instance lỗi và tạo instance khác qua console. State có thể vẫn ghi ID của instance cũ.

Cần xác định cách provider và công cụ IaC nhận biết resource mới:

- Nếu resource cũ đã mất và resource mới chưa được quản lý, có thể cần import resource mới vào địa chỉ phù hợp.
- Nếu công cụ đã phát hiện resource cũ bị mất và cấu hình yêu cầu tạo mới, plan có thể đề xuất create.
- Nếu resource được thay thế bằng một resource có địa chỉ logic khác, cần xác định có cần chuyển địa chỉ state hay quản lý như resource mới.
- Nếu resource mới là một phần của nhóm autoscaling hoặc controller, cần xác định controller nào sở hữu instance.

Không sửa state thủ công khi chưa hiểu resource mapping và dependency. Ưu tiên lệnh hoặc cấu trúc import/move được công cụ hỗ trợ, lưu backup state theo quy trình và review plan trước khi apply.

## 11. Đối chiếu plan sau khi mã và state đã được cập nhật

Sau khi nhóm đã ghi nhận actual state và cập nhật mã theo quyết định, tạo một plan mới để xác minh.

Ví dụ:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

Các bước này có mục đích khác nhau:

- Format check xác nhận định dạng.
- Init tải dependency theo lựa chọn đã khóa.
- Validate kiểm tra cấu hình.
- Plan đối chiếu cấu hình, state và thông tin provider đọc được để tính hành động.

Khi review plan, cần chú ý:

- Có resource nào bị destroy hoặc replace không?
- Có thuộc tính nào đang được hoàn nguyên ngoài dự kiến không?
- Có resource mới nào chưa được import hoặc mô tả trong mã không?
- Có dependency nào thay đổi thứ tự hoặc output không?
- Có thay đổi quyền, mạng hoặc dữ liệu ngoài phạm vi incident không?
- Plan có phản ánh đúng quyết định giữ hoặc hoàn nguyên đã ghi nhận không?

Nếu plan vẫn đề xuất thay đổi ngoài dự kiến, dừng trước apply và xác định nguyên nhân. Có thể mã chưa phản ánh actual state, state chưa được đồng bộ, provider không đọc đủ thuộc tính hoặc một controller khác vẫn đang thay đổi resource.

Không dùng một saved plan cũ từ trước incident để apply sau khi hạ tầng đã thay đổi. Plan cần được tạo lại từ trạng thái hiện tại và review lại.

## 12. Phối hợp giữa IaC và controller/autoscaler

Không phải mọi thay đổi ngoài lần chạy IaC đều là drift cần Terraform sửa. Một số thuộc tính được giao cho controller chuyên trách.

Ví dụ, Kubernetes Horizontal Pod Autoscaler (HPA) điều chỉnh số replica theo tải. Nếu Terraform liên tục ép số replica về một giá trị cố định trong khi HPA điều khiển trường đó, hai bộ điều khiển có thể ghi đè nhau.

Sau sự cố, cần phân định:

- IaC quản lý cluster, node pool, policy và cấu hình HPA.
- HPA quản lý số replica runtime trong giới hạn min/max.
- Controller khác quản lý rollout hoặc trạng thái workload.
- Người vận hành chỉ thay đổi trực tiếp theo quy trình break-glass và ghi nhận rõ phạm vi.

Nếu một thay đổi khẩn cấp điều chỉnh thuộc tính do controller quản lý, hãy xác định desired state của controller và nguồn cấu hình tương ứng. Không cố đồng bộ giá trị runtime vào một module IaC nếu module đó không phải chủ sở hữu của trường.

## 13. Quy trình kết thúc thay đổi khẩn cấp

Một quy trình sau incident có thể được tổ chức theo các bước:

~~~mermaid
flowchart TD
    A["Thực hiện thay đổi break-glass"] --> B["Ghi incident, resource, before/after"]
    B --> C["Ổn định dịch vụ và kiểm tra"]
    C --> D["Thông báo chủ sở hữu IaC"]
    D --> E["Kiểm soát pipeline/controller liên quan"]
    E --> F["Quan sát actual state và state"]
    F --> G{"Quyết định vận hành"}
    G -- "Giữ lâu dài" --> H["Cập nhật mã IaC và policy"]
    G -- "Hoàn nguyên" --> I["Lập plan khôi phục cấu hình"]
    G -- "Giữ tạm" --> J["Đặt thời hạn và điều kiện kết thúc"]
    H --> K["Validate, plan, review"]
    I --> K
    J --> K
    K --> L["Apply theo quyền được duyệt"]
    L --> M["Xác minh, cập nhật incident record"]
    M --> N["Đóng ngoại lệ và khôi phục pipeline chuẩn"]
~~~

Một checklist kết thúc:

1. Dịch vụ đã ổn định theo tiêu chí sự cố chưa?
2. Mọi thay đổi ngoài IaC đã được ghi nhận chưa?
3. Chủ sở hữu resource và thuộc tính đã được xác định chưa?
4. Có automation nào có thể hoàn nguyên thay đổi bất ngờ không?
5. Đã quyết định giữ, hoàn nguyên hay giữ tạm chưa?
6. Mã IaC và state đã phản ánh quyết định đó chưa?
7. Resource tạo thủ công đã được import hoặc có kế hoạch thu hồi chưa?
8. Plan mới đã được review chưa?
9. Apply có dùng đúng quyền và môi trường không?
10. Health check, log, metrics và kiểm tra nghiệp vụ đã xác nhận kết quả chưa?
11. Ngoại lệ tạm thời có owner và thời hạn không?
12. Incident record đã lưu bằng chứng và quyết định chưa?

## 14. Ví dụ tổng hợp: mở rộng database trong sự cố tải cao

Giả sử một database production bị quá tải. Người trực ca tăng instance class trực tiếp qua cloud console để khôi phục khả năng xử lý truy vấn. Dịch vụ ổn định trở lại, nhưng mã IaC vẫn khai báo instance class cũ.

**Giai đoạn 1 — Ứng phó**

Người trực ca liên kết thao tác với incident ID, ghi nhận class cũ và mới, thời điểm thay đổi, lý do và metrics trước/sau. Nhóm kiểm tra database, kết nối ứng dụng và độ trễ truy vấn.

**Giai đoạn 2 — Đánh giá**

Nhóm database và nhóm IaC xác định thay đổi mới có phải nhu cầu lâu dài không. Nếu cần giữ class mới, chủ sở hữu cập nhật biến production trong repository. Nếu chỉ cần trong giờ cao điểm, nhóm đặt thời hạn và điều kiện để giảm về class cũ.

**Giai đoạn 3 — Đối chiếu state**

Terraform đọc actual state qua provider. Nhóm có thể tạo refresh-only plan để xem state cần cập nhật ra sao. Nếu chấp nhận trạng thái hiện tại vào state, review và apply refresh-only theo quy trình. Bước này không thay đổi database class trên cloud.

**Giai đoạn 4 — Cập nhật mã và plan**

Pull request cập nhật biến instance class theo quyết định đã duyệt. Pipeline chạy format, init, validate và plan. Reviewer xác nhận plan không đề xuất thay thế database, xóa snapshot hoặc thay đổi mạng ngoài dự kiến.

**Giai đoạn 5 — Hoàn tất**

Apply theo pipeline chuẩn nếu cần, kiểm tra plan tiếp theo không còn drift ngoài ý muốn, xác minh metrics và đóng incident task. Nếu thay đổi chỉ tạm thời, tạo một công việc có owner và hạn hoàn nguyên.

Ví dụ này cho thấy đồng bộ state và cập nhật mã là hai việc riêng. State ghi nhận điều đang tồn tại; mã thể hiện điều nhóm quyết định duy trì.

## 15. Những sai lầm thường gặp

**Chạy apply ngay sau khi incident kết thúc.** Pipeline có thể hoàn nguyên biện pháp khẩn cấp hoặc xóa resource vừa tạo. Cần phân loại và review thay đổi trước.

**Coi mọi thay đổi ngoài IaC là trái phép.** Một số thay đổi break-glass là cần thiết để khôi phục dịch vụ. Cần ghi nhận, đánh giá và đưa chúng về quy trình quản lý sau sự cố.

**Chỉ cập nhật state mà không cập nhật mã.** State có thể phản ánh actual state nhưng lần plan tiếp theo vẫn hướng về cấu hình cũ trong repository.

**Chỉ cập nhật mã mà không kiểm tra state và actual state.** Resource mới hoặc ID đã thay đổi có thể chưa được quản lý đúng. Plan có thể đề xuất tạo trùng hoặc thay thế.

**Dùng refresh-only để sửa hạ tầng.** Refresh-only cập nhật state theo thông tin provider đọc được; nó không thay đổi resource trên cloud để khớp mã.

**Import resource mà chưa kiểm tra cấu hình.** Import liên kết resource với địa chỉ state nhưng không tự sinh đầy đủ cấu hình mong muốn. Cần viết resource block phù hợp và review plan.

**Quên thời hạn của thay đổi tạm thời.** Rule mở khẩn cấp hoặc capacity tăng tạm thời có thể tồn tại lâu hơn dự kiến nếu không có owner và hạn xử lý.

**Cho nhiều bộ điều khiển cùng quản lý một thuộc tính.** Terraform, autoscaler và controller có thể liên tục ghi đè nhau. Cần chỉ định nguồn sở hữu cho từng trường.

**Nhầm state locking với khóa thay đổi cloud.** State lock không ngăn người dùng console hoặc hệ thống khác sửa resource trực tiếp.

**Đóng incident mà chưa xác minh.** Dịch vụ có thể đã phục hồi tạm thời nhưng IaC, state, policy hoặc dependency vẫn còn sai lệch.

## 16. Câu hỏi tự kiểm tra

Sau một thay đổi khẩn cấp ngoài IaC, hãy thử trả lời:

- Resource nào đã thay đổi và incident nào giải thích thay đổi đó?
- Ai thực hiện, bằng quyền nào và vào thời điểm nào?
- Giá trị trước và sau thay đổi được lưu ở đâu?
- Thay đổi là tạm thời, lâu dài hay do controller sở hữu?
- Pipeline hoặc controller nào có thể hoàn nguyên nó?
- Desired state, IaC state và actual state hiện khác nhau ở đâu?
- Khi nào nên dùng refresh-only và nó thay đổi phần nào?
- Resource mới tạo thủ công có cần import không?
- Mã IaC cần cập nhật ở biến, resource hay module nào?
- Plan mới có hành động replace hoặc destroy ngoài dự kiến không?
- Ai phê duyệt và ai chịu trách nhiệm hoàn nguyên ngoại lệ?
- Kiểm tra nào xác nhận dịch vụ và cấu hình đã ổn định?

Phối hợp sau thay đổi khẩn cấp là một phần của quản lý configuration drift. Nhóm cần giữ bằng chứng, hiểu actual state, quyết định trạng thái mong muốn, đồng bộ state và mã IaC, rồi xác minh bằng plan và kiểm tra runtime. Khi ngoại lệ có chủ sở hữu, thời hạn và quy trình kết thúc rõ ràng, tổ chức vừa có thể ứng phó nhanh vừa duy trì hạ tầng nhất quán và có thể kiểm toán.

