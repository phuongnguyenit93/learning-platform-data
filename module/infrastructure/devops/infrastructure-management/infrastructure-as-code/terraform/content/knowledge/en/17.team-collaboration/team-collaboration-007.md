# Xử lý thay đổi khẩn cấp ngoài quy trình và đưa lại vào quản lý

Trong vận hành hạ tầng, đôi khi nhóm phải thay đổi tài nguyên trực tiếp trên cloud console, CLI của nhà cung cấp hoặc một công cụ khẩn cấp khác thay vì đi qua pull request và quy trình Terraform thông thường. Ví dụ, đội vận hành có thể cần mở tạm một quy tắc mạng để khôi phục dịch vụ, tăng dung lượng database khi hệ thống gần đầy hoặc thay đổi cấu hình load balancer để giảm tác động của sự cố.

Thay đổi ngoài Terraform có thể cần thiết để khôi phục dịch vụ nhanh, nhưng nó tạo ra khoảng cách giữa cấu hình HCL, Terraform state và hạ tầng thực tế. Nếu không ghi nhận và đưa thay đổi trở lại quy trình quản lý, lần `terraform plan` tiếp theo có thể hoàn nguyên thay đổi khẩn cấp, tạo lại tài nguyên đã xóa hoặc thay đổi một cấu hình mà nhóm đang dựa vào để duy trì dịch vụ.

Bài này trình bày cách phối hợp nhóm khi có thay đổi khẩn cấp, ghi nhận quyết định, đánh giá drift, chọn cách đồng bộ HCL và state, kiểm thử kế hoạch rồi đưa hạ tầng trở lại quy trình review và triển khai có kiểm soát.

## 1. Thay đổi ngoài quy trình là gì?

Thay đổi ngoài quy trình (out-of-band change) là thay đổi được thực hiện trực tiếp trên hệ thống đích mà không đi qua luồng quản lý hạ tầng đã thống nhất, chẳng hạn pull request, review, plan và apply. Thay đổi có thể được thực hiện bởi người vận hành, nhóm bảo mật, hệ thống tự động hoặc nhà cung cấp dịch vụ.

Ví dụ:

- Mở một cổng trên security group để khôi phục kết nối tới dịch vụ.
- Tăng kích thước volume hoặc database để xử lý tình trạng thiếu dung lượng.
- Tắt một thành phần đang gây lỗi để giảm ảnh hưởng của sự cố.
- Sửa IAM policy để khôi phục quyền truy cập của workload.
- Tạo thủ công một tài nguyên thay thế khi pipeline Terraform không thể chạy.
- Xóa một tài nguyên bị nghi ngờ gây rủi ro bảo mật.

Thay đổi khẩn cấp có thể hợp lý trong tình huống sự cố. Vấn đề phát sinh khi nhóm không ghi lại thay đổi, không xác định chủ sở hữu hoặc không cập nhật cấu hình quản lý sau khi dịch vụ đã ổn định.

## 2. Ba trạng thái cần đối chiếu

Khi có thay đổi ngoài Terraform, nhóm cần phân biệt ba trạng thái:

| Thành phần | Vai trò | Câu hỏi cần trả lời |
| --- | --- | --- |
| Cấu hình HCL | Mô tả trạng thái mong muốn | Nhóm muốn hạ tầng duy trì cấu hình nào sau sự cố? |
| Terraform state | Ánh xạ địa chỉ Terraform với đối tượng và thuộc tính đã ghi nhận | Terraform đang quản lý đối tượng nào và state có phản ánh lần thay đổi gần nhất chưa? |
| Hạ tầng thực tế | Trạng thái hiện tại trên cloud hoặc hệ thống đích | Tài nguyên đang chạy với cấu hình và ID nào? |

Một thay đổi thủ công thường cập nhật hạ tầng thực tế trước. Terraform state có thể chưa phản ánh thuộc tính mới cho đến khi provider refresh và state được ghi lại. HCL vẫn giữ trạng thái mong muốn cũ cho đến khi nhóm cập nhật mã nguồn.

Vì vậy, không nên giả định rằng sửa trực tiếp trên cloud sẽ tự cập nhật file .tf hoặc state. Terraform cần một quy trình có chủ đích để phát hiện, đánh giá và đưa thay đổi vào quản lý.

## 3. Nguyên tắc ứng phó khi phải thay đổi khẩn cấp

Trong sự cố, mục tiêu đầu tiên là bảo vệ dịch vụ và dữ liệu. Tuy nhiên, mọi thay đổi cần có dấu vết để nhóm khác có thể hiểu và tiếp tục quản lý.

Các nguyên tắc nên áp dụng:

1. Chỉ thay đổi phạm vi nhỏ nhất đủ để giảm tác động hoặc khôi phục dịch vụ.
2. Dùng quyền khẩn cấp theo nguyên tắc least privilege và thời hạn ngắn.
3. Ghi lại người thực hiện, thời điểm, tài nguyên, giá trị trước/sau và lý do.
4. Liên kết thao tác với incident hoặc change record để có một nơi truy vết.
5. Thông báo cho người sở hữu Terraform và người điều phối sự cố ngay khi có thể.
6. Tránh chạy Terraform apply đồng thời với thao tác khẩn cấp trên cùng tài nguyên hoặc state.
7. Sau khi dịch vụ ổn định, đưa quyết định về cấu hình vào pull request và plan được review.

Nếu tình huống đe dọa an toàn dữ liệu hoặc tính sẵn sàng, nhóm có thể cần hành động ngay theo quy trình break-glass đã được phê duyệt. Việc ghi nhận phải được thực hiện trong hoặc ngay sau thao tác, tùy khả năng của hệ thống.

## 4. Phân vai trong nhóm

Phân vai rõ ràng giúp tránh việc nhiều người cùng sửa một tài nguyên hoặc mỗi người đưa ra một trạng thái mong muốn khác nhau.

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối mức độ ưu tiên, quyết định phạm vi ứng phó và thông báo trạng thái |
| Người thực hiện thay đổi | Thực hiện thao tác khẩn cấp, ghi lại bằng chứng và kết quả |
| Terraform owner | Đánh giá ảnh hưởng tới HCL, state, module và pipeline |
| Service owner | Xác nhận hành vi dịch vụ và trạng thái mong muốn sau sự cố |
| Security/Platform reviewer | Đánh giá quyền truy cập, rủi ro và yêu cầu kiểm soát khi cần |
| Người phê duyệt thay đổi | Review plan và cho phép đưa cấu hình trở lại quy trình chuẩn |

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Dù vậy, quyết định khẩn cấp, bằng chứng thao tác và review kế hoạch đưa lại vào Terraform vẫn cần được ghi nhận rõ.

## 5. Ghi nhận thay đổi ngay khi thực hiện

Một change record tốt giúp Terraform owner hiểu chính xác điều gì đã xảy ra. Tối thiểu cần ghi:

- Incident ID hoặc mã thay đổi.
- Người thực hiện và nhóm chịu trách nhiệm.
- Thời gian bắt đầu/kết thúc, múi giờ và công cụ đã dùng.
- Tài khoản cloud, project/subscription, region và workspace liên quan.
- Địa chỉ Terraform hoặc ID tài nguyên trên hệ thống đích.
- Thuộc tính trước thay đổi, giá trị mới và lý do thay đổi.
- Lệnh hoặc thao tác đã thực hiện, kết quả và bằng chứng quan sát.
- Tác động tới dịch vụ, dữ liệu và bảo mật.
- Thời hạn của thay đổi tạm thời, điều kiện rollback và người theo dõi.

Không đưa secret, access key, token hoặc dữ liệu khách hàng vào change record. Có thể ghi tham chiếu tới nơi lưu trữ bằng chứng được kiểm soát quyền truy cập.

Ví dụ một bản ghi rút gọn:

```text
Incident: INC-2048
Resource: aws_security_group.api
Action: Thêm ingress TCP/8443 từ dải IP của hệ thống kiểm tra sức khỏe
Reason: Khôi phục kiểm tra health endpoint sau thay đổi mạng
Actor: on-call-platform
Time: 2026-11-30T09:20:00+07:00
Temporary: Yes
Expiry/Review: Sau khi dịch vụ ổn định, tối đa 2 giờ
Terraform owner: platform-infrastructure
Evidence: Tham chiếu log thay đổi trong cloud audit
```

Thông tin này chỉ minh họa cấu trúc bản ghi. Nhóm cần dùng hệ thống incident/change management đã được tổ chức chọn.

## 6. Điều phối Terraform trong thời gian ứng phó

Thay đổi trực tiếp trên cloud không tự lấy Terraform state lock. Vì vậy, state lock không ngăn một người dùng console sửa tài nguyên trong lúc Terraform đang chạy.

Khi bắt đầu ứng phó:

- Thông báo cho nhóm sở hữu pipeline và state liên quan.
- Tạm dừng job triển khai đang chờ apply nếu nó có thể ghi đè thay đổi khẩn cấp.
- Kiểm tra có tiến trình plan/apply nào đang hoạt động trên cùng state hay không.
- Không chạy hai lệnh apply đồng thời trên cùng state.
- Không dùng `-lock=false` để vượt qua lock conflict.
- Không dùng `terraform force-unlock` nếu chưa xác minh tiến trình giữ khóa đã kết thúc và lock thực sự bị bỏ lại.

Nếu một apply đang chạy, hãy phối hợp với người vận hành pipeline để biết thao tác đang ở giai đoạn nào. Không tùy tiện dừng tiến trình hoặc xóa lock khi chưa hiểu tác động tới state và hạ tầng.

Sau khi thao tác khẩn cấp hoàn tất, xác định một cửa sổ rõ ràng để Terraform owner refresh, lập plan và đưa cấu hình trở lại quản lý. Trong khoảng này, các nhóm cần biết ai đang có quyền thay đổi tài nguyên.

## 7. Phát hiện drift sau thay đổi khẩn cấp

Drift là sự khác biệt giữa cấu hình mong muốn và trạng thái thực tế mà provider đọc được. Sau khi thay đổi ngoài Terraform, có thể chạy plan để quan sát khác biệt:

```bash
terraform plan
```

Plan thông thường refresh resource trước khi tính toán kế hoạch. Nó có thể cho thấy:

- Thuộc tính bị thay đổi tại chỗ.
- Thuộc tính cần thay thế resource.
- Tài nguyên không còn tồn tại.
- Một resource được tạo thủ công chỉ được Terraform quản lý sau khi có cấu hình và được import vào state; Terraform không tự dò tìm mọi tài nguyên mới trong tài khoản cloud.
- Data source hoặc output trả về giá trị khác.

Plan là công cụ quan sát và đánh giá; không nên apply ngay chỉ vì thấy drift. Trước tiên cần xác nhận thay đổi khẩn cấp có được chấp nhận lâu dài hay chỉ là biện pháp tạm thời.

Nếu cần xem state sẽ thay đổi ra sao khi chỉ ghi nhận trạng thái hiện tại, có thể tạo refresh-only plan:

```bash
terraform plan -refresh-only -out=emergency-refresh.tfplan
terraform show emergency-refresh.tfplan
```

Refresh-only plan không thay đổi tài nguyên từ xa. Chỉ sau khi review và phê duyệt mới apply để cập nhật state:

```bash
terraform apply emergency-refresh.tfplan
```

Không dùng refresh-only như cách thay thế cập nhật HCL. Nếu cấu hình vẫn mô tả trạng thái cũ, plan thông thường sau đó có thể đề xuất hoàn nguyên thay đổi khẩn cấp.

## 8. Quyết định: giữ, hoàn nguyên hay loại bỏ thay đổi

Sau khi dịch vụ ổn định, incident commander cùng service owner và Terraform owner cần quyết định trạng thái mong muốn cuối cùng.

| Quyết định | Khi phù hợp | Hướng xử lý Terraform |
| --- | --- | --- |
| Giữ thay đổi | Thay đổi khẩn cấp đã chứng minh cần thiết và được chấp nhận lâu dài | Cập nhật HCL/variable/module để mô tả trạng thái mới, rồi review plan |
| Hoàn nguyên | Thay đổi chỉ là biện pháp tạm thời hoặc không còn cần thiết | Giữ cấu hình mong muốn chuẩn, lập plan để đưa hạ tầng về trạng thái đó |
| Thay bằng giải pháp khác | Biện pháp khẩn cấp có rủi ro hoặc chỉ giải quyết triệu chứng | Thiết kế thay đổi mới, kiểm thử và triển khai qua quy trình chuẩn |
| Ngừng quản lý tài nguyên | Tài nguyên không còn thuộc phạm vi Terraform module | Cập nhật cấu hình và xử lý state binding theo kế hoạch được review |

Không để một thay đổi tạm thời tồn tại vô thời hạn chỉ vì dịch vụ đang hoạt động. Hãy gắn thời hạn review hoặc ngày hết hiệu lực cho ngoại lệ.

## 9. Đưa thay đổi được chấp nhận trở lại HCL

Nếu nhóm quyết định giữ thay đổi, Terraform configuration phải thể hiện trạng thái mong muốn mới. Ví dụ security group ban đầu chỉ cho phép HTTPS, nhưng trong sự cố nhóm mở thêm cổng kiểm tra:

```hcl
resource "aws_security_group" "api" {
  name        = "api-service"
  description = "Access rules for API service"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.application_cidrs
  }

  ingress {
    description = "Health check path approved after incident INC-2048"
    from_port   = 8443
    to_port     = 8443
    protocol    = "tcp"
    cidr_blocks = var.health_check_cidrs
  }
}
```

Ví dụ giả định rule mới đã được đánh giá và được phép giữ lại. Trong triển khai thực tế, nên truyền dải CIDR qua input variable, kiểm tra nguồn truy cập tối thiểu cần thiết và tuân theo chính sách mạng của tổ chức. Không sao chép một dải IP rộng từ thao tác khẩn cấp nếu chưa đánh giá rủi ro.

Sau khi cập nhật HCL:

1. Tạo branch và pull request liên kết incident.
2. Giải thích lý do giữ thay đổi, thời hạn nếu còn tạm thời và người chịu trách nhiệm.
3. Chạy `terraform fmt` và `terraform validate`.
4. Tạo plan mới sau khi refresh để so sánh HCL với trạng thái thực tế.
5. Xác nhận plan không vô tình xóa, thay thế hoặc mở rộng quyền ngoài dự kiến.
6. Review và merge theo chính sách repository.

Nếu HCL đã khớp với thay đổi ngoài hệ thống, plan có thể không có hành động thay đổi resource. Việc apply plan được duyệt vẫn giúp Terraform ghi nhận snapshot state mới theo quy trình chuẩn.

## 10. Khi tài nguyên được tạo thủ công trong sự cố

Đôi khi nhóm phải tạo một resource mới trực tiếp trên cloud vì Terraform pipeline không thể hoạt động. Resource đó chưa có binding trong state. Nếu nhóm muốn tiếp tục quản lý nó bằng Terraform, cần:

1. Xác định ID và cấu hình thực tế của resource.
2. Viết resource block tương ứng trong HCL.
3. Dùng import block hoặc lệnh import để liên kết đối tượng có sẵn với địa chỉ Terraform.
4. Chạy plan và điều chỉnh HCL để không tạo thay đổi ngoài dự kiến.
5. Review kế hoạch trước khi apply.

Ví dụ import block:

```hcl
resource "aws_s3_bucket" "incident_archive" {
  bucket = var.incident_archive_bucket_name
}

import {
  to = aws_s3_bucket.incident_archive
  id = "existing-incident-archive"
}
```

Import block cho phép đưa thao tác import vào quy trình plan/apply. Import không tạo bucket mới; nó liên kết resource đã tồn tại với địa chỉ cấu hình. HCL cần mô tả đúng các thuộc tính thực tế để plan không đề xuất thay đổi không mong muốn.

Không import một tài nguyên vào hai địa chỉ Terraform hoặc hai state độc lập cùng lúc. Trước khi import, xác nhận rõ module/state nào là chủ sở hữu chính thức.

## 11. Khi tài nguyên bị xóa thủ công

Nếu resource được quản lý đã bị xóa ngoài Terraform, refresh có thể phát hiện đối tượng không còn tồn tại. Plan thông thường có thể đề xuất tạo lại resource vì HCL vẫn khai báo nó.

Nhóm cần quyết định:

- Nếu xóa là ngoài ý muốn và cần khôi phục, review plan tạo lại, đặc biệt với database, volume hoặc tài nguyên chứa dữ liệu.
- Nếu xóa là chủ đích và tài nguyên không còn cần thiết, cập nhật HCL để phản ánh việc ngừng quản lý rồi review plan.
- Nếu tài nguyên phải được giữ lại nhưng chuyển sang một module hoặc state khác, lập kế hoạch chuyển ownership và binding có kiểm soát.

Không dùng `terraform state rm` chỉ để làm biến mất một resource khỏi plan. Lệnh đó bỏ binding khỏi state nhưng không xóa tài nguyên từ xa; nếu HCL vẫn khai báo resource, Terraform có thể đề xuất tạo thêm một resource khác.

## 12. Chuyển đổi từ thay đổi tạm thời sang cấu hình chuẩn

Thay đổi khẩn cấp thường được tạo để giảm tác động ngay lập tức, trong khi giải pháp dài hạn cần thời gian thiết kế. Nhóm nên phân biệt:

- **Biện pháp giảm thiểu tạm thời:** Có thời hạn, chủ sở hữu và điều kiện loại bỏ rõ ràng.
- **Giải pháp khắc phục lâu dài:** Được thiết kế, kiểm thử và đưa vào HCL như trạng thái mong muốn chính thức.

Ví dụ, mở tạm một dải IP để khôi phục kết nối có thể giúp dịch vụ hoạt động, nhưng giải pháp dài hạn có thể là kết nối private, cập nhật routing hoặc dùng một nhóm nguồn truy cập nhỏ hơn.

Không nên biến mọi thao tác khẩn cấp thành cấu hình lâu dài chỉ để plan không còn drift. Terraform configuration phải phản ánh quyết định kiến trúc và chính sách được chấp thuận, không chỉ sao chép trạng thái hiện tại.

## 13. Review plan sau khi đưa thay đổi vào mã nguồn

Plan là điểm kiểm soát quan trọng trước khi thay đổi được đưa trở lại quy trình triển khai:

```bash
terraform plan -out=post-incident.tfplan
terraform show post-incident.tfplan
```

Người review cần xác nhận:

- Resource và thuộc tính liên quan đúng với incident record.
- Không có thay đổi ngoài phạm vi incident.
- Không có resource bị replace hoặc destroy ngoài dự kiến.
- Rule mạng, IAM policy và quyền truy cập vẫn theo nguyên tắc least privilege.
- Các giá trị tạm thời đã có thời hạn hoặc kế hoạch loại bỏ.
- Provider, module và state backend đúng môi trường.
- Plan artifact thuộc đúng commit và root module đang được review.

Nếu plan không khớp ý định, dừng quy trình và điều tra. Không dùng `-target` hoặc bỏ qua phần plan chưa hiểu để đẩy thay đổi qua nhanh hơn.

## 14. Quản lý ngoại lệ và quyền break-glass

Quyền break-glass cho phép một số vai trò thực hiện thao tác khẩn cấp khi quy trình thông thường không đáp ứng yêu cầu thời gian. Quyền này cần được kiểm soát như một ngoại lệ có thể kiểm toán.

Một chính sách phù hợp có thể yêu cầu:

- Quyền khẩn cấp chỉ cấp cho nhóm on-call hoặc vai trò được chỉ định.
- MFA hoặc cơ chế xác thực mạnh.
- Phạm vi quyền giới hạn theo tài khoản, project, resource hoặc loại hành động.
- Thời hạn cấp quyền ngắn và tự động hết hạn nếu nền tảng hỗ trợ.
- Ghi log đầy đủ thao tác và người thực hiện.
- Review sau sự cố bởi người không trực tiếp thực hiện nếu tổ chức yêu cầu tách nhiệm vụ.
- Thu hồi quyền khẩn cấp sau khi hoàn tất.

Không dùng tài khoản dùng chung không truy vết được. Nếu cần quyền cao hơn để xử lý sự cố, change record phải ghi rõ lý do và thời gian sử dụng.

## 15. Đưa quy trình trở lại vận hành bình thường

Sau khi thay đổi đã được đồng bộ với HCL và state, nhóm cần đóng vòng đời sự cố:

1. Xác nhận dịch vụ ổn định theo chỉ số và kiểm tra của service owner.
2. Xác nhận HCL phản ánh trạng thái được phê duyệt.
3. Xác nhận state đang quản lý đúng resource và không có binding trùng.
4. Chạy plan cuối để kiểm tra drift còn lại.
5. Merge pull request và lưu liên kết tới incident/change record.
6. Khôi phục pipeline triển khai và thông báo trạng thái cho các nhóm liên quan.
7. Thu hồi quyền break-glass và dọn credential tạm theo chính sách.
8. Đóng các ngoại lệ tạm thời hoặc chuyển chúng thành backlog có owner và deadline.
9. Thực hiện post-incident review để xác định cách giảm nhu cầu thao tác ngoài quy trình trong tương lai.

Nếu một thay đổi được giữ lại, cần cập nhật tài liệu vận hành hoặc module interface khi nó làm thay đổi cách nhóm sử dụng hạ tầng.

## 16. Ví dụ luồng xử lý hoàn chỉnh

Giả sử trong sự cố, on-call mở tạm cổng kiểm tra sức khỏe trên security group để khôi phục dịch vụ API. Sau khi dịch vụ ổn định, nhóm xác định rule cần giữ lại nhưng thu hẹp nguồn truy cập.

Quy trình:

```mermaid
flowchart TD
  A[Phát hiện sự cố] --> B[Incident commander xác định phạm vi]
  B --> C[On-call thực hiện thay đổi khẩn cấp]
  C --> D[Ghi incident record và bằng chứng]
  D --> E[Ổn định dịch vụ, tạm dừng apply xung đột]
  E --> F[Terraform owner chạy plan để phát hiện drift]
  F --> G{Quyết định trạng thái mong muốn}
  G -->|Giữ thay đổi| H[Cập nhật HCL và mở pull request]
  G -->|Hoàn nguyên| I[Giữ cấu hình chuẩn và review plan khôi phục]
  H --> J[Review plan và phê duyệt]
  I --> J
  J --> K[Apply theo quy trình chuẩn]
  K --> L[Kiểm tra state, dịch vụ và đóng ngoại lệ]
```

Kết quả cần có là một cấu hình HCL được review, state tiếp tục quản lý đúng tài nguyên, incident record liên kết với pull request và quyền khẩn cấp đã được thu hồi.

## 17. Những sai lầm thường gặp

**"Thay đổi trên cloud sẽ tự cập nhật HCL."** Không đúng. Terraform không tự sửa file cấu hình; nhóm phải quyết định và cập nhật mã nguồn.

**"Chỉ cần refresh-only là đã đưa thay đổi vào quản lý lâu dài."** Không đúng. Refresh-only cập nhật state theo thực tế đọc được, nhưng HCL cũ vẫn có thể khiến plan sau đó đề xuất hoàn nguyên.

**"State lock ngăn người khác sửa resource trên console."** Không đúng. Lock điều phối các thao tác state của Terraform; nó không khóa API cloud đối với thao tác ngoài Terraform.

**"Plan không có create nghĩa là không có thay đổi."** Không đúng. Plan có thể chứa update, replace, destroy hoặc thay đổi output/state.

**"Resource tạo thủ công nên xóa đi rồi tạo lại bằng Terraform."** Không phải lúc nào cũng đúng. Nếu resource cần giữ, import có thể đưa nó vào state và tiếp tục quản lý.

**"Dùng state rm sẽ xóa resource khỏi cloud."** Không đúng. Lệnh này chỉ bỏ binding khỏi state.

**"Thay đổi khẩn cấp có thể giữ vô thời hạn nếu dịch vụ vẫn chạy."** Không đúng. Ngoại lệ cần owner, thời hạn review và quyết định chính thức.

**"Có thể bỏ qua review vì thay đổi đã được thực hiện trong sự cố."** Không đúng. Review sau sự cố là bước đưa quyết định trở lại quản lý có kiểm soát và ngăn drift kéo dài.

## 18. Checklist sau thay đổi khẩn cấp

Trước khi đóng incident và khôi phục pipeline, hãy xác nhận:

- [ ] Có incident/change record với người thực hiện, thời điểm, tài nguyên và giá trị trước/sau.
- [ ] Lý do và tác động của thay đổi đã được service owner xác nhận.
- [ ] Terraform owner đã kiểm tra đúng root module, workspace và backend.
- [ ] Không còn tiến trình Terraform xung đột đang apply trên cùng state.
- [ ] Drift đã được đánh giá bằng plan; refresh-only chỉ dùng khi phù hợp.
- [ ] Đã quyết định giữ, hoàn nguyên, thay thế hoặc ngừng quản lý thay đổi.
- [ ] HCL và variable đã được cập nhật nếu thay đổi được giữ lại lâu dài.
- [ ] Resource tạo thủ công đã được import nếu cần tiếp tục quản lý.
- [ ] Plan sau thay đổi đã được review và phê duyệt.
- [ ] State quản lý đúng resource và không có binding trùng.
- [ ] Quyền break-glass và credential tạm đã được thu hồi.
- [ ] Ngoại lệ còn lại có owner, deadline và kế hoạch xử lý.

## 19. Tự kiểm tra mức độ hiểu bài

1. Thế nào là thay đổi ngoài quy trình và vì sao nó tạo drift?
2. Phân biệt cấu hình HCL, Terraform state và hạ tầng thực tế sau một thao tác khẩn cấp.
3. Vì sao state lock không ngăn thao tác trực tiếp trên cloud console?
4. Khi nào nên giữ thay đổi bằng cách cập nhật HCL, khi nào nên hoàn nguyên?
5. `terraform plan -refresh-only` và `terraform apply -refresh-only` khác nhau như thế nào?
6. Nếu một resource được tạo thủ công nhưng cần tiếp tục quản lý bằng Terraform, nhóm nên làm gì?
7. Vì sao không nên dùng `terraform state rm` để xóa một tài nguyên trên cloud?
8. Những bằng chứng nào cần có trong incident/change record?
9. Ai cần review plan sau khi thay đổi khẩn cấp được đưa vào HCL?
10. Cần làm gì để quyền break-glass không trở thành một đường triển khai thường trực?

Khi trả lời được các câu hỏi này, người học có thể phối hợp nhóm khi phải thay đổi hạ tầng khẩn cấp, ghi nhận và đánh giá drift, lựa chọn cách giữ hoặc hoàn nguyên thay đổi, đưa cấu hình trở lại HCL/state và khôi phục quy trình Terraform có review.
