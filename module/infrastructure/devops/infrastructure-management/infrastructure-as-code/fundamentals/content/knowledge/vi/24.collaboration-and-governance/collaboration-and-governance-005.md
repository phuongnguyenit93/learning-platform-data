# Quy trình thay đổi khẩn cấp và cập nhật lại nguồn quản lý

Khi một sự cố production xảy ra, nhóm vận hành có thể phải thay đổi hạ tầng ngay để khôi phục dịch vụ: mở tạm một luồng mạng, chuyển endpoint, tăng capacity, thu hồi credential, sửa policy hoặc khôi phục một tài nguyên. Trong tình huống này, chờ toàn bộ quy trình thay đổi thông thường có thể kéo dài thời gian gián đoạn. Tuy nhiên, nếu thao tác khẩn cấp được thực hiện trực tiếp qua console hoặc CLI mà không cập nhật lại mã Infrastructure as Code (IaC), hệ thống sẽ rơi vào trạng thái mà hạ tầng thực tế và nguồn quản lý không còn nhất quán.

Một thay đổi khẩn cấp chỉ hoàn tất khi dịch vụ đã được ổn định, hành động đã được ghi nhận, rủi ro còn lại được đánh giá và nguồn quản lý được cập nhật hoặc hạ tầng được đưa trở lại trạng thái đã phê duyệt. Trong module **DEVOPS_IAC_FUNDAMENTALS**, Git lưu cấu hình mong muốn, Terraform state ánh xạ địa chỉ resource với tài nguyên thực tế, còn nền tảng cloud cung cấp trạng thái đang chạy. Quy trình khẩn cấp cần đưa ba phần này về cùng một trạng thái có chủ sở hữu rõ ràng.

## Vì sao cần quy trình thay đổi khẩn cấp?

Quy trình thay đổi thông thường thường có các bước: tạo pull request, chạy kiểm thử, tạo plan, review, approval, apply và xác minh. Với sự cố nghiêm trọng, việc chờ đầy đủ các bước có thể làm tăng thời gian khôi phục (MTTR) và ảnh hưởng người dùng.

Ví dụ:

- Một security group vô tình chặn kết nối đến database, khiến ứng dụng production ngừng phục vụ.
- Một credential bị lộ và cần thu hồi ngay.
- Một workload quá tải cần tăng capacity trước khi hệ thống sụp đổ.
- Một route hoặc DNS record cần được điều chỉnh để chuyển traffic khỏi vùng lỗi.
- Một tài nguyên bị xóa nhầm và cần phục hồi từ snapshot hoặc backup.
- Một policy mới gây gián đoạn và cần khôi phục cấu hình hoạt động gần nhất.

Các thay đổi này cần được thực hiện nhanh nhưng vẫn phải kiểm soát phạm vi, danh tính thực thi, tác động và khả năng phục hồi. Quy trình emergency change cung cấp một đường xử lý rút gọn có điều kiện, có người chịu trách nhiệm và có bằng chứng để rà soát sau sự cố.

Không phải mọi yêu cầu gấp đều là emergency change. Một công việc có deadline gần hoặc một thay đổi được lên kế hoạch muộn không tự động trở thành sự cố khẩn cấp. Cần tiêu chí rõ để tránh dùng đường khẩn cấp nhằm bỏ qua review thông thường.

## Khi nào được kích hoạt emergency change?

Một thay đổi khẩn cấp thường được cân nhắc khi có một hoặc nhiều điều kiện:

- Dịch vụ production đang ngừng hoạt động hoặc suy giảm nghiêm trọng.
- Có nguy cơ mất dữ liệu, lộ dữ liệu hoặc ảnh hưởng tính toàn vẹn dữ liệu.
- Có lỗ hổng hoặc credential bị khai thác cần biện pháp ngăn chặn ngay.
- Một thành phần hạ tầng đang gây ảnh hưởng lan rộng đến nhiều dịch vụ.
- Cần hành động để ngăn sự cố đang diễn ra trở nên nghiêm trọng hơn.
- Thời gian chờ quy trình thông thường vượt quá thời gian phục hồi an toàn.

Tổ chức nên định nghĩa mức độ nghiêm trọng, điều kiện kích hoạt, người có thẩm quyền và phạm vi hành động được phép. Ví dụ, incident commander có thể cho phép một thay đổi giảm thiểu tác động tức thời, trong khi thay đổi có thể xóa dữ liệu hoặc làm thay đổi ranh giới bảo mật cần thêm người phê duyệt có thẩm quyền.

Một hồ sơ emergency change tối thiểu nên có:

| Trường | Nội dung cần ghi |
| --- | --- |
| Incident ID | Mã sự cố liên quan |
| Severity | Mức độ nghiêm trọng và tác động |
| Business impact | Dịch vụ, người dùng hoặc dữ liệu bị ảnh hưởng |
| Change objective | Mục tiêu phục hồi cụ thể |
| Scope | Account/project, region, resource và môi trường |
| Owner | Người thực hiện và nhóm chịu trách nhiệm |
| Approver | Incident commander hoặc người có thẩm quyền |
| Risk/rollback | Rủi ro, điều kiện dừng và phương án phục hồi |
| Execution evidence | Lệnh, API event, log, thời điểm và kết quả |
| Reconciliation owner | Người chịu trách nhiệm cập nhật IaC sau sự cố |

Thông tin cần đủ để người khác có thể hiểu vì sao hành động được thực hiện, ai cho phép, tài nguyên nào bị tác động và điều kiện nào xác nhận dịch vụ đã phục hồi.

## Vai trò và trách nhiệm trong quá trình khẩn cấp

Trong sự cố lớn, một người không nên vừa tự quyết định mức độ rủi ro, tự thay đổi hạ tầng, tự xác nhận thành công và tự đóng sự cố mà không có dấu vết độc lập.

Các vai trò có thể gồm:

- **Incident commander:** điều phối sự cố, xác định ưu tiên, phân công và quyết định khi nào cần emergency change.
- **Change operator:** thực hiện thao tác hạ tầng theo phạm vi đã thống nhất.
- **Technical reviewer:** kiểm tra lệnh, plan hoặc phương án kỹ thuật; trong tình huống cho phép, review có thể diễn ra đồng thời hoặc ngay sau hành động.
- **Service/resource owner:** xác nhận tác động nghiệp vụ, dữ liệu và điều kiện phục hồi.
- **Security owner:** tham gia khi thay đổi ảnh hưởng IAM, credential, network exposure, encryption hoặc audit.
- **Scribe/incident recorder:** ghi lại mốc thời gian, quyết định, lệnh và bằng chứng.
- **IaC maintainer:** cập nhật repository, state và pipeline sau khi hệ thống ổn định.

Với sự cố nhỏ, một người có thể đảm nhiệm nhiều vai trò theo chính sách tổ chức. Với thay đổi có tác động rộng hoặc rủi ro dữ liệu/bảo mật cao, nên có người review độc lập nếu điều kiện cho phép.

## Phân biệt thay đổi khẩn cấp, thay đổi thủ công và thay đổi ngoài băng

Một thay đổi khẩn cấp có thể được thực hiện bằng Terraform, cloud CLI, console hoặc công cụ phục hồi. Việc thao tác trực tiếp trên nền tảng không tự động là sai; vấn đề là phải ghi nhận và đồng bộ lại nguồn quản lý.

- **Emergency change:** thay đổi được kích hoạt bởi sự cố hoặc nguy cơ nghiêm trọng, theo quy trình phê duyệt khẩn cấp.
- **Manual/out-of-band change:** thay đổi trực tiếp ngoài pipeline IaC, có thể là emergency change hoặc thao tác vận hành khác.
- **Drift:** khác biệt giữa cấu hình mong muốn, state và trạng thái tài nguyên thực tế.
- **Reconciliation:** quá trình xác định trạng thái cuối cùng có chủ đích rồi cập nhật mã/state hoặc đưa tài nguyên về cấu hình chuẩn.

Không phải mọi thay đổi ngoài băng đều là emergency change. Một thay đổi thủ công có thể là thao tác không được phép, một hành động ứng phó sự cố, hoặc một thuộc tính được giao cho hệ thống khác quản lý. Cần phân loại trước khi quyết định giữ lại hay hoàn tác.

## Nguyên tắc khi thực hiện thay đổi khẩn cấp

### 1. Ưu tiên khôi phục dịch vụ và giảm thiểu tác động

Xác định mục tiêu tối thiểu cần đạt. Ví dụ, nếu một rule firewall chặn luồng kết nối hợp lệ, chỉ mở đúng nguồn, đích, protocol và port cần thiết. Không mở toàn bộ mạng hoặc cấp quyền quản trị rộng chỉ để khôi phục nhanh nếu có lựa chọn hẹp hơn.

### 2. Giới hạn phạm vi

Ghi rõ tài nguyên, account, region và môi trường. Không áp dụng một thay đổi trên nhiều môi trường chỉ vì chúng dùng chung module. Dùng danh tính có quyền tối thiểu và thời hạn ngắn khi có thể.

### 3. Ghi nhận trước, trong và sau thao tác

Lưu incident ID, người thực hiện, thời điểm, lệnh/API action, resource ID, giá trị trước/sau nếu có, kết quả và lý do. Nếu không thể lưu toàn bộ trước hành động, ghi lại ngay khi tình huống cho phép.

### 4. Bảo toàn khả năng phục hồi

Không xóa hoặc thay thế dữ liệu quan trọng khi chưa xác định backup, snapshot và khả năng restore. Nếu cần thao tác không thể đảo ngược, yêu cầu mức phê duyệt phù hợp hoặc chọn biện pháp giảm thiểu tạm thời ít rủi ro hơn.

### 5. Tránh nhiều nguồn cùng ghi một state

Nếu emergency change dùng Terraform, vẫn cần backend locking và điều phối apply theo state. Nếu thao tác qua console/CLI, không chạy một pipeline apply đồng thời trên cùng state mà chưa xác định trình tự. State lock của Terraform không ngăn console hoặc API client khác sửa tài nguyên.

### 6. Không bỏ qua kiểm tra sau hành động

Xác nhận cả trạng thái tài nguyên lẫn hành vi dịch vụ. Một API call thành công không chứng minh ứng dụng đã phục hồi. Cần kiểm tra health, kết nối, metric, log và tác vụ nghiệp vụ liên quan.

## Thực hiện emergency change bằng IaC khi có thể

Nếu pipeline và Terraform vẫn hoạt động an toàn, ưu tiên thể hiện thay đổi trong một nhánh khẩn cấp hoặc pull request có quy trình rút gọn. Cách này giữ được lịch sử mã và tạo plan để review.

Một chu trình có thể là:

1. Tạo nhánh emergency từ phiên bản mã đã xác định.
2. Thực hiện thay đổi nhỏ nhất cần thiết.
3. Chạy format, validate và kiểm tra nhanh phù hợp.
4. Tạo plan trên đúng backend/workspace.
5. Review nhanh bởi người có thẩm quyền theo chính sách khẩn cấp.
6. Apply đúng saved plan.
7. Chạy health check và xác minh hành vi.
8. Merge hoặc đưa thay đổi vào nhánh chuẩn theo quy trình khẩn cấp.
9. Mở PR follow-up nếu cần bổ sung test, tài liệu hoặc cải tiến sau phục hồi.

Ví dụ, một thay đổi rule mạng được thể hiện trong mã:

~~~hcl
resource "aws_vpc_security_group_ingress_rule" "api_from_app" {
  security_group_id = aws_security_group.api.id
  description       = "Emergency restore: allow API traffic from app subnet"
  ip_protocol       = "tcp"
  from_port         = 8443
  to_port           = 8443
  cidr_ipv4         = "10.40.12.0/24"
}
~~~

Các giá trị trong ví dụ chỉ minh họa. Trong sự cố thật, CIDR, port, resource address và lý do phải được xác minh với owner. Sau khi khôi phục, cần đánh giá rule có nên được giữ lâu dài hay chỉ là biện pháp tạm thời. Nếu là tạm thời, ghi rõ thời điểm hết hạn và người chịu trách nhiệm gỡ bỏ.

## Khi phải thay đổi trực tiếp qua console hoặc CLI

Có trường hợp pipeline không hoạt động, runner bị lỗi, credential pipeline bị thu hồi hoặc chính pipeline là thành phần đang gây sự cố. Khi đó, người vận hành có thể cần thực hiện thay đổi trực tiếp trên nền tảng.

Quy trình nên gồm:

1. Xác minh danh tính và quyền break-glass theo chính sách.
2. Xác nhận đúng account/project, region và resource ID.
3. Ghi lại cấu hình trước thay đổi nếu thời gian cho phép.
4. Thực hiện hành động nhỏ nhất để đạt mục tiêu phục hồi.
5. Lưu lệnh, API event/request ID, thời điểm và kết quả.
6. Kiểm tra trạng thái tài nguyên sau thao tác.
7. Chạy kiểm tra hành vi dịch vụ.
8. Thông báo cho incident commander và owner.
9. Đánh dấu thay đổi là out-of-band để IaC maintainer reconcile sau đó.

Không chia sẻ credential break-glass trong chat hoặc log. Dùng cơ chế cấp quyền tạm thời, ghi audit và thu hồi quyền sau khi kết thúc. Nếu có thao tác qua console không thể lưu lệnh, lưu ảnh/chứng cứ hoặc audit event theo chính sách, kèm mô tả chính xác những trường đã thay đổi.

## Sau sự cố: quyết định giữ thay đổi hay hoàn tác

Đây là quyết định quan trọng trước khi cập nhật nguồn quản lý. Không phải mọi thay đổi khẩn cấp đều cần giữ lại trong cấu hình dài hạn.

Có hai hướng chính:

### Hướng A: giữ thay đổi khẩn cấp làm trạng thái mong muốn mới

Chọn khi thay đổi đã giải quyết nguyên nhân, được owner chấp nhận và cần duy trì lâu dài.

Các bước:

1. Xác nhận giá trị thực tế sau emergency change.
2. Xác định thuộc tính nào cần được quản lý bằng IaC.
3. Cập nhật cấu hình trong Git để phản ánh trạng thái cuối cùng đã được chấp thuận.
4. Bổ sung biến, module, policy, test và tài liệu nếu cần.
5. Kiểm tra Terraform state và remote reality.
6. Tạo plan mới; mục tiêu thường là no-op đối với thay đổi vừa được tiếp nhận, hoặc chỉ còn các thay đổi bổ sung đã được review.
7. Review và merge thay đổi vào nhánh chuẩn.
8. Theo dõi drift và xác nhận pipeline bình thường đã quản lý được tài nguyên.

### Hướng B: hoàn tác thay đổi và trở về trạng thái mong muốn trước đó

Chọn khi hành động chỉ là biện pháp tạm thời, gây rủi ro mới hoặc không được chấp thuận để duy trì.

Các bước:

1. Xác nhận dịch vụ đã ổn định và có thể thực hiện rollback.
2. Xác định cấu hình đích cần khôi phục.
3. Tạo thay đổi IaC hoặc kế hoạch phục hồi được review.
4. Kiểm tra plan để hiểu tác động.
5. Apply theo quy trình phù hợp.
6. Xác minh dịch vụ và cấu hình đã trở lại trạng thái được phê duyệt.
7. Ghi nhận thời gian tồn tại và cách loại bỏ thay đổi tạm thời.

Không hoàn tác một thay đổi khẩn cấp chỉ vì mã Git chưa được cập nhật. Một thay đổi có thể đang bảo vệ dịch vụ hoặc dữ liệu; phải xác nhận với incident commander và owner trước khi đưa hệ thống về trạng thái cũ.

## Cập nhật lại nguồn quản lý: Git, Terraform state và tài nguyên thực tế

Ba thành phần này có vai trò khác nhau:

| Thành phần | Vai trò | Việc cần làm sau emergency change |
| --- | --- | --- |
| Git/IaC configuration | Lưu trạng thái mong muốn và lịch sử thay đổi được review | Cập nhật mã nếu trạng thái khẩn cấp được giữ lại; hoặc ghi nhận thay đổi phục hồi nếu hoàn tác |
| Terraform state | Lưu binding và thuộc tính mà provider ghi nhận | Refresh/reconcile khi cần; import tài nguyên mới nếu được giữ lại và chưa có binding |
| Remote infrastructure | Trạng thái đang chạy trên nền tảng | Xác minh cấu hình, operation, kết nối và hành vi thực tế |

Cập nhật mã không đồng nghĩa phải sửa state thủ công. State không phải nơi lưu ý định thay đổi; Git configuration mới thể hiện desired state. Không dùng state editing để làm cho plan biến mất khi mã vẫn mô tả trạng thái khác với thực tế.

### Trường hợp tài nguyên đã được Terraform quản lý

Nếu thao tác thủ công chỉ thay đổi thuộc tính của resource đã có binding, tạo plan mới để Terraform refresh thông tin từ provider và so sánh với mã.

Có thể dùng refresh-only plan để xem thay đổi state cần ghi nhận:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

Nếu mục tiêu là cập nhật state để phản ánh remote reality, review rồi mới apply refresh-only plan:

~~~bash
terraform apply refresh.tfplan
~~~

Refresh-only chỉ cập nhật state theo thông tin provider đọc được; nó không sửa cấu hình Git và không tự đưa tài nguyên về desired state. Sau đó, cần quyết định giữ thay đổi hay hoàn tác:

- Nếu giữ thay đổi, cập nhật mã để phản ánh trạng thái mong muốn mới, rồi chạy plan bình thường.
- Nếu hoàn tác, giữ mã theo trạng thái đã được phê duyệt và dùng plan bình thường để đưa tài nguyên về trạng thái đó sau khi xác nhận an toàn.

Trong nhiều quy trình, một plan bình thường đã thực hiện refresh trước khi tính toán thay đổi. Refresh-only hữu ích khi cần xem và phê duyệt riêng việc cập nhật state, nhưng không phải bước bắt buộc cho mọi sự cố.

### Trường hợp tài nguyên mới được tạo ngoài Terraform

Nếu emergency change tạo một resource mới và tổ chức quyết định giữ nó, cần đưa resource vào IaC ownership. Trước khi import:

1. Xác minh resource ID, loại tài nguyên, account/project và region.
2. Xác nhận tài nguyên thuộc đúng incident và không được state khác quản lý.
3. Viết resource block ở địa chỉ dự kiến.
4. Dùng import block hoặc lệnh import theo tài liệu provider.
5. Kiểm tra state và chạy plan để đồng bộ cấu hình.
6. Xác nhận không có replacement hoặc destroy ngoài ý muốn.

Ví dụ:

~~~hcl
resource "aws_s3_bucket" "incident_artifacts" {
  bucket = "company-incident-artifacts"
}

import {
  to = aws_s3_bucket.incident_artifacts
  id = "company-incident-artifacts"
}
~~~

Ví dụ chỉ minh họa cấu trúc. Tên bucket và import ID phải được xác minh; cần kiểm tra versioning, encryption, access policy, retention và dữ liệu trước khi quản lý. Import không tự sinh cấu hình đầy đủ và không thay thế plan review.

### Trường hợp tài nguyên bị xóa hoặc thay thế ngoài Terraform

Nếu tài nguyên đã bị xóa thủ công, state có thể vẫn còn binding nhưng provider không tìm thấy đối tượng. Plan có thể đề xuất tạo lại hoặc báo lỗi tùy resource và provider. Nếu tài nguyên đã được thay bằng một đối tượng mới, cần xác định ID và quan hệ ownership trước khi import hoặc di chuyển binding.

Không chạy state rm hoặc state mv chỉ để xóa lỗi hiển thị. Những lệnh này thay đổi binding trong state, không tự sửa remote resource. Chỉ dùng khi có kế hoạch chuyển quyền sở hữu hoặc điều chỉnh địa chỉ đã được xác minh.

## Cập nhật Git và lịch sử thay đổi sau sự cố

Khi dịch vụ đã ổn định, IaC maintainer cần tạo PR follow-up hoặc hoàn tất PR emergency. Một thay đổi follow-up tốt nên bao gồm:

- Incident ID và liên kết hồ sơ sự cố.
- Mô tả thay đổi khẩn cấp và lý do.
- Resource address và remote resource ID liên quan.
- Giá trị hoặc hành vi được giữ lại/hoàn tác.
- Bằng chứng audit/API và kiểm tra sau thay đổi.
- Terraform plan sau khi cập nhật mã.
- Test hoặc policy mới để ngăn tái diễn.
- Người review, approver và owner.
- Thời hạn loại bỏ nếu thay đổi là tạm thời.

Nếu thao tác ban đầu được thực hiện trực tiếp trên cloud, không nên tạo một commit giả như thể Terraform đã thực hiện nó. Hãy ghi rõ thao tác ngoài băng và liên kết đến audit event. Git history cần phản ánh trung thực thời điểm mã được cập nhật, trong khi incident record lưu thời điểm hành động thực tế.

### Ví dụ commit/PR follow-up

~~~text
Title: Reconcile emergency API ingress change

Context:
- Incident: INC-2048
- Emergency action: restored API traffic from the approved app subnet
- Operator: platform-on-call
- Executed at: 2026-12-02T10:42:00Z

IaC reconciliation:
- Added the approved ingress rule to the Terraform configuration
- Added a test for the allowed source CIDR
- Added a policy check preventing broad administrative ingress
- Verified the production plan contains no unintended replacement

Follow-up:
- Confirmed with service owner
- Reviewed audit event and connectivity test
- Temporary exception expires at the recorded date
~~~

Đây là mẫu nội dung minh họa. Không ghi token, secret hoặc dữ liệu nhạy cảm vào commit/PR. Timestamp và danh tính phải lấy từ hồ sơ thực tế.

## Giữ state an toàn trong quá trình khẩn cấp

Emergency change thường diễn ra khi nhiều người cùng xử lý sự cố. Điều đó làm tăng nguy cơ có nhiều pipeline hoặc người vận hành thao tác cùng state.

Các nguyên tắc:

- Xác định backend, workspace và state key trước mọi lệnh Terraform.
- Dùng backend có locking và giữ locking được bật.
- Không chạy nhiều apply đồng thời trên cùng state.
- Tạm dừng pipeline tự động nếu nó có thể ghi đè thay đổi đang được xử lý.
- Không dùng -lock=false để né lock.
- Nếu apply bị ngắt, xác minh process và operation trước khi force-unlock.
- Sao lưu state theo quy trình được bảo vệ trước thao tác phục hồi nhạy cảm.
- Không sửa trực tiếp state file bằng tay.
- Dùng import/moved/state operations theo kế hoạch và tài liệu Terraform.
- Chỉ mở lại pipeline ghi state sau khi xác minh trạng thái và owner.

State lock của Terraform chỉ điều phối những thao tác đi qua backend và cơ chế locking đó. Nó không khóa console hoặc API client khác. Vì vậy, incident commander cần điều phối cả thao tác thủ công lẫn pipeline để tránh xung đột.

## Break-glass access và thu hồi quyền

Break-glass là cơ chế cấp quyền khẩn cấp khi quy trình truy cập thông thường không đáp ứng nhu cầu phục hồi. Đây là ngoại lệ có kiểm soát, không phải tài khoản dùng chung lâu dài.

Một thiết kế break-glass nên có:

- Danh tính cá nhân hoặc cơ chế nhận diện người sử dụng.
- Xác thực mạnh và ghi audit.
- Quyền tối thiểu theo phạm vi sự cố.
- Thời hạn ngắn và cơ chế tự hết hạn/thu hồi.
- Approval hoặc thông báo theo chính sách.
- Giám sát mọi API action trong thời gian sử dụng.
- Kiểm tra sau sự cố và thu hồi credential/session.
- Quy trình luân chuyển secret nếu credential có nguy cơ bị lộ.

Nếu cần mở quyền rộng để khôi phục dịch vụ, phải ghi rõ lý do, thời hạn và biện pháp giảm thiểu. Sau khi sự cố kết thúc, kiểm tra role assignment, access key, token, firewall rule và các quyền tạm thời đã được gỡ bỏ.

## Post-incident review và ngăn tái diễn

Sau khi dịch vụ phục hồi, tổ chức nên tổ chức review phù hợp với mức độ sự cố. Mục tiêu là hiểu nguyên nhân hệ thống, cải thiện kiểm soát và cập nhật IaC để tránh lặp lại.

Các câu hỏi cần xem xét:

- Sự cố bắt đầu từ thay đổi nào hoặc điều kiện nào?
- Tại sao kiểm thử/policy trước triển khai không phát hiện?
- Có thao tác thủ công hoặc đường triển khai ngoài pipeline không?
- Quy trình emergency change có rõ owner và approval không?
- Có thể giảm phạm vi quyền hoặc tự động hóa hành động an toàn hơn không?
- IaC module, test, policy hoặc monitoring nào cần cập nhật?
- Có drift hoặc tài nguyên không còn owner cần xử lý không?
- Thời gian phục hồi có đáp ứng mục tiêu RTO không?
- Dữ liệu có bị ảnh hưởng và RPO có được đáp ứng không?

Kết quả review nên trở thành thay đổi cụ thể: thêm policy, test, alert, runbook, module input validation, backup/restore exercise hoặc cải tiến pipeline. Tránh chỉ ghi “cần cẩn thận hơn” mà không có hành động và owner.

## Quy trình tổng thể từ emergency change đến reconciliation

~~~mermaid
flowchart TD
    A[Phát hiện incident hoặc nguy cơ nghiêm trọng] --> B[Incident commander xác định emergency change]
    B --> C[Xác định mục tiêu, scope, owner và risk]
    C --> D{Pipeline IaC an toàn và sẵn sàng?}
    D -- Có --> E[Emergency branch/PR, test nhanh và plan]
    E --> F[Approval khẩn cấp]
    F --> G[Apply đúng saved plan]
    D -- Không --> H[Break-glass qua console/CLI có audit]
    H --> I[Ghi nhận lệnh, API event và trạng thái]
    G --> J[Kiểm tra health và khôi phục dịch vụ]
    I --> J
    J --> K{Dịch vụ ổn định?}
    K -- Chưa --> L[Tiếp tục incident response]
    L --> C
    K -- Rồi --> M[Quyết định giữ hay hoàn tác thay đổi]
    M --> N[Kiểm tra state và remote reality]
    N --> O[Cập nhật Git hoặc plan hoàn tác]
    O --> P[Import/refresh/reconcile nếu cần]
    P --> Q[Plan mới, review và approval]
    Q --> R[Apply theo quy trình chuẩn nếu cần]
    R --> S[Post-incident review, revoke break-glass và theo dõi drift]
~~~

Quy trình có thể lặp lại nếu phát hiện thêm drift hoặc thay đổi chưa được ghi nhận. Chỉ đóng incident change khi owner xác nhận trạng thái cuối, nguồn quản lý đã được đồng bộ hoặc có kế hoạch xử lý tiếp theo với người chịu trách nhiệm và thời hạn.

## Checklist đóng emergency change

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| Incident và mục tiêu | Incident ID, severity, tác động và mục tiêu phục hồi |
| Quyền thực hiện | Approver, operator, danh tính và thời hạn break-glass |
| Phạm vi | Account/project, region, resource ID và resource address |
| Thao tác | Lệnh/API action, timestamp, request/operation ID và kết quả |
| Dịch vụ | Health check, connectivity, metric và xác nhận service owner |
| Dữ liệu | Backup/restore hoặc xác nhận không ảnh hưởng dữ liệu |
| Quyết định cuối | Giữ thay đổi hay hoàn tác, người phê duyệt |
| Git/IaC | PR/commit follow-up và policy/test cập nhật |
| Terraform state | Binding, refresh/import/reconcile và state backup nếu cần |
| Plan | Plan mới đã review, không có thay đổi ngoài ý muốn |
| Break-glass | Session/credential đã thu hồi, quyền tạm thời đã gỡ |
| Theo dõi | Drift check, alert và post-incident action có owner |

Nếu một mục trọng yếu chưa hoàn tất, ghi rõ trạng thái, rủi ro còn lại, người chịu trách nhiệm và hạn xử lý. Không đánh dấu nguồn quản lý đã đồng bộ chỉ vì dịch vụ đã hoạt động trở lại.

## Những sai lầm thường gặp

- **Dùng emergency change cho công việc gấp thông thường:** làm suy yếu quy trình review và tạo tiền lệ bypass.
- **Thay đổi phạm vi quá rộng:** mở quyền hoặc mạng lớn hơn mức cần thiết để phục hồi.
- **Không ghi lại thao tác:** mất bằng chứng về actor, thời gian, API và giá trị đã đổi.
- **Cho rằng state lock chặn mọi thay đổi:** console và API ngoài Terraform vẫn có thể sửa tài nguyên.
- **Cập nhật state mà không cập nhật mã:** lần plan tiếp theo có thể đưa tài nguyên trở lại cấu hình cũ.
- **Cập nhật mã theo mọi thay đổi thủ công:** có thể hợp thức hóa một thao tác chưa được phê duyệt hoặc không an toàn.
- **Hoàn tác quá sớm:** xóa biện pháp đang giữ dịch vụ ổn định.
- **Import không xác minh ownership:** có thể tạo hai state cùng quản lý một tài nguyên.
- **Dùng state rm hoặc chỉnh state thủ công để làm sạch plan:** có thể mất binding và làm tăng rủi ro tạo/xóa tài nguyên.
- **Quên gỡ quyền break-glass:** để lại quyền truy cập khẩn cấp sau sự cố.
- **Không thêm test/policy sau incident:** nguyên nhân có thể tái diễn trong lần triển khai sau.
- **Đóng sự cố ngay sau khi health check pass:** chưa chắc Git, state và remote reality đã nhất quán.

## Bài tập tự kiểm tra

Một sự cố production khiến API không thể kết nối database. Nhóm on-call dùng console để thêm một rule ingress từ subnet ứng dụng vào security group của database. Dịch vụ phục hồi. Security group đã được Terraform quản lý trong state, nhưng repository chưa có rule mới. Một pipeline tự động đang chờ chạy trên cùng môi trường.

Hãy xác định:

1. Ai cần quyết định đây là emergency change và ai chịu trách nhiệm ghi nhận?
2. Trước khi thay đổi, cần giới hạn CIDR, port, protocol và phạm vi tài nguyên như thế nào?
3. Sau khi thay đổi, bằng chứng nào xác nhận API đã phục hồi?
4. Vì sao cần điều phối pipeline đang chờ trước khi chạy apply?
5. Làm thế nào kiểm tra drift và quyết định giữ rule hay hoàn tác?
6. Nếu giữ rule, cần cập nhật Git và Terraform state ra sao?
7. Nếu rule chỉ là tạm thời, làm thế nào ghi nhận thời hạn và gỡ bỏ an toàn?
8. Quyền break-glass nào cần thu hồi sau sự cố?
9. Test hoặc policy nào có thể ngăn sự cố tương tự tái diễn?

Gợi ý: incident commander xác nhận mục tiêu và quyền thực hiện; operator chỉ thêm rule tối thiểu cần thiết, ghi audit và xác minh kết nối từ đúng subnet. Tạm dừng hoặc điều phối pipeline để tránh apply ghi đè thay đổi. Tạo plan mới để xem Terraform nhận diện drift; nếu giữ rule, cập nhật cấu hình trong PR và xác minh plan không còn thay đổi ngoài ý muốn. Nếu hoàn tác, dùng plan đã review để xóa rule sau khi service owner xác nhận an toàn. Thu hồi quyền tạm thời và bổ sung connectivity test hoặc policy phù hợp.

Quy trình thay đổi khẩn cấp chỉ thực sự hoàn tất khi dịch vụ đã được xác minh, hành động có thể truy vết, quyền tạm thời đã được xử lý và nguồn quản lý phản ánh quyết định cuối cùng. **Khôi phục trước, ghi nhận đầy đủ, rồi reconcile Git, Terraform state và hạ tầng thực tế** giúp nhóm xử lý sự cố nhanh mà vẫn giữ được khả năng kiểm soát và tái tạo hệ thống bằng IaC.
