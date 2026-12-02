# Nhập danh tính tài nguyên không đồng nghĩa đã có cấu hình hoàn chỉnh

Khi đưa một hệ thống có sẵn vào quản lý bằng Infrastructure as Code (IaC), nhóm thường bắt đầu bằng cách import tài nguyên hiện hữu vào công cụ. Thao tác này giúp công cụ nhận diện một resource đang tồn tại và liên kết nó với một địa chỉ quản lý trong state. Tuy nhiên, import không tự động tạo ra toàn bộ mã mô tả cách tài nguyên cần được cấu hình, vận hành và thay đổi trong tương lai.

Ví dụ, một VPC đã được tạo thủ công từ trước. Sau khi import, Terraform có thể biết ID VPC, CIDR và một số thuộc tính mà provider đọc được. Nhưng mã IaC vẫn cần thể hiện subnet, route table, security group, tag, flow log, policy, quan hệ phụ thuộc và các quyết định cấu hình mà nhóm muốn duy trì. Nếu chỉ import ID rồi coi công việc hoàn tất, lần plan tiếp theo có thể đề xuất thay đổi ngoài dự kiến hoặc bỏ sót những phần quan trọng của hệ thống.

Bài học này giải thích sự khác nhau giữa danh tính resource trong state và cấu hình mong muốn trong mã; trình bày quy trình tiếp nhận hạ tầng hiện hữu, hoàn thiện cấu hình, đối chiếu plan và chuyển giao quyền sở hữu một cách an toàn.

## 1. Import giải quyết vấn đề gì?

Một resource đang tồn tại trên cloud có định danh riêng, chẳng hạn VPC ID, instance ID, database identifier hoặc ARN. Khi resource được tạo ngoài Terraform, state của Terraform chưa biết mối liên hệ giữa resource đó và một địa chỉ resource trong cấu hình.

Import thiết lập mối liên hệ đó:

- **Resource thực tế:** đối tượng đã tồn tại trên nền tảng.
- **Resource address:** địa chỉ logic trong cấu hình Terraform, ví dụ aws_vpc.legacy.
- **Import ID:** định danh mà provider dùng để tìm đúng đối tượng thực tế.
- **State:** dữ liệu ghi nhận resource address ánh xạ tới đối tượng và các thuộc tính mà provider đọc được.
- **Configuration:** mã HCL mô tả các thuộc tính và hành vi mà nhóm muốn quản lý.

Có thể hình dung:

~~~mermaid
flowchart LR
    A["Resource đã tồn tại trên cloud"] --> B["Provider đọc bằng import ID"]
    B --> C["Terraform state"]
    D["Resource address trong HCL"] --> C
    D --> E["Cấu hình mong muốn"]
    C --> F["Plan đối chiếu state và cấu hình"]
    E --> F
    F --> G["Review update / replace / destroy"]
~~~

Import không phải thao tác tạo resource mới. Nó cũng không tự động chứng minh cấu hình trong mã đã đầy đủ hoặc khớp với trạng thái thực tế. Nó chỉ thiết lập quan hệ quản lý để Terraform có thể tiếp tục đọc, lập kế hoạch và quản lý resource qua địa chỉ đã chọn.

## 2. Danh tính resource và cấu hình resource là hai thứ khác nhau

Danh tính trả lời câu hỏi: “Đối tượng nào trên nền tảng được quản lý ở địa chỉ này?”

Cấu hình trả lời câu hỏi: “Đối tượng đó cần có những thuộc tính và hành vi nào?”

Ví dụ, một VPC có thể có ID vpc-0abc123, CIDR 10.20.0.0/16 và thuộc một AWS account ở region cụ thể. Import giúp liên kết ID đó với địa chỉ Terraform. Nhưng cấu hình hoàn chỉnh còn có thể cần mô tả:

- CIDR block và IPv4/IPv6 behavior.
- DNS support và DNS hostnames.
- Instance tenancy.
- Tag và owner.
- Flow logs và đích lưu log.
- Route table, subnet và association.
- Security group và quy tắc truy cập.
- Endpoint, peering hoặc transit gateway attachment.
- Policy bảo mật và yêu cầu quan sát.

Một số thuộc tính do provider đọc được có thể là computed value hoặc giá trị mặc định. Chúng xuất hiện trong state nhưng không nhất thiết phải khai báo trực tiếp trong HCL. Ngược lại, một thuộc tính quan trọng có thể cần được khai báo tường minh để tránh phụ thuộc vào mặc định thay đổi theo provider hoặc môi trường.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Import ID | Tìm đúng resource nào? | VPC ID |
| Resource address | Terraform quản lý ở vị trí logic nào? | aws_vpc.legacy |
| State attributes | Provider đã đọc được thông tin nào? | CIDR, ID, DNS flags |
| HCL configuration | Nhóm muốn duy trì trạng thái nào? | CIDR, DNS behavior, tags |
| Dependencies | Resource này liên kết với thành phần nào? | Subnet, route table, security group |
| Policies | Những ràng buộc nào phải luôn đúng? | Flow log bật, tag bắt buộc |

## 3. Vì sao import xong vẫn có thể tạo plan thay đổi lớn?

Sau import, Terraform so sánh cấu hình hiện tại với thông tin state và trạng thái provider quan sát được. Nếu HCL chưa mô tả đúng resource, plan có thể đề xuất cập nhật, thay thế hoặc xóa thuộc tính.

Các nguyên nhân thường gặp:

- Resource block chỉ khai báo vài thuộc tính trong khi resource thực tế có nhiều thiết lập quan trọng.
- Giá trị mặc định của provider khác với cấu hình hiện hữu.
- Provider version mới thay đổi cách đọc hoặc chuẩn hóa thuộc tính.
- Tag hoặc thuộc tính do công cụ khác quản lý không được mô tả.
- Cấu hình tham chiếu nhầm account, region hoặc provider alias.
- Import nhầm resource ID hoặc sai resource address.
- Một resource được nhiều công cụ cùng quản lý.
- Các resource phụ thuộc chưa được import hoặc mô tả.

Ví dụ, VPC đã có DNS support bật, nhưng resource block không thể hiện rõ ý định của nhóm. Nếu provider hoặc schema có mặc định khác, plan có thể đề xuất cập nhật thuộc tính. Với resource có tác động lớn, không nên apply chỉ để làm cho plan hết khác biệt trước khi hiểu lý do.

## 4. Phân biệt import, refresh, data source và tạo resource

Các cơ chế này có mục tiêu khác nhau.

| Cơ chế | Mục đích | Có đưa resource vào state quản lý không? |
|---|---|---|
| Import | Nhận quản lý một resource đã tồn tại | Có |
| Refresh / plan refresh | Đọc lại thuộc tính của resource đã được state quản lý | Cập nhật thông tin state khi áp dụng refresh-only |
| Data source | Đọc thông tin về một đối tượng hoặc dữ liệu bên ngoài để dùng trong cấu hình | Không tạo mapping quản lý resource |
| Resource creation | Tạo một resource mới theo cấu hình | Có sau khi apply thành công |
| State move | Chuyển địa chỉ quản lý của resource đã có trong state | Có, giữ resource mapping ở địa chỉ mới |

Nếu chỉ cần tra cứu VPC ID để cấu hình một module, data source có thể phù hợp. Nếu nhóm muốn Terraform chịu trách nhiệm thay đổi và vòng đời VPC hiện hữu, cần import resource vào state.

Nếu resource đã được Terraform quản lý nhưng địa chỉ trong mã đổi, thường cần dùng moved block hoặc thao tác state move được hỗ trợ. Import không phải cách mặc định để xử lý đổi địa chỉ vì có thể dẫn đến một đối tượng bị quản lý ở hai địa chỉ.

## 5. Chuẩn bị trước khi import hạ tầng hiện hữu

Import là thay đổi state và ownership. Trước khi thực hiện, cần xác định rõ phạm vi.

### Lập inventory resource

Ghi lại các thông tin:

- Resource ID và loại resource.
- Account, project, subscription và region.
- Owner hiện tại và nhóm chịu trách nhiệm.
- Trạng thái thực tế và thời điểm quan sát.
- Các resource liên quan và dependency.
- Công cụ hiện đang quản lý resource.
- Dữ liệu, secret hoặc thông tin nhạy cảm liên quan.
- Các thay đổi đang diễn ra hoặc cửa sổ bảo trì.

Inventory cần đủ để phân biệt resource cùng loại ở các môi trường khác nhau. Không dùng tên hiển thị làm định danh duy nhất nếu nền tảng có ID ổn định.

### Xác định quyền sở hữu

Trước khi import, phải xác định không có state khác đang quản lý cùng resource. Nếu một stack Terraform khác hoặc công cụ IaC khác đang sở hữu, import vào state mới có thể tạo ra hai nguồn điều khiển cùng một đối tượng.

Cần thống nhất:

- State nào sẽ trở thành nguồn quản lý chính?
- Ai có quyền apply?
- Công cụ cũ sẽ ngừng quản lý ở thời điểm nào?
- Có cần chuyển giao state hoặc resource mapping không?
- Có giai đoạn đóng băng thay đổi trong lúc tiếp nhận không?

### Sao lưu state và bảo vệ dữ liệu

Trước thao tác import hoặc state migration, bảo đảm backend có versioning/backup phù hợp và state lock hoạt động. State có thể chứa secret hoặc thuộc tính nhạy cảm, vì vậy bản sao phải được mã hóa và giới hạn quyền truy cập.

Không đưa state vào repository hoặc log công khai. Không sửa trực tiếp JSON state bằng tay để thay thế quy trình import/move được công cụ hỗ trợ.

### Khóa phiên bản provider và module

Dùng phiên bản provider đã kiểm thử, khóa dependency và xác nhận provider alias trỏ đúng account/region. Thay đổi provider version đồng thời với việc import làm khó phân biệt khác biệt do resource thực tế và khác biệt do schema provider.

## 6. Quy trình import bằng import block

Terraform hỗ trợ import block trong cấu hình. Ví dụ, VPC hiện hữu cần được quản lý ở địa chỉ aws_vpc.legacy:

~~~hcl
resource "aws_vpc" "legacy" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "shared-network"
    Environment = "production"
    ManagedBy   = "terraform"
  }
}

import {
  to = aws_vpc.legacy
  id = "vpc-0abc123456789def0"
}
~~~

Đây là ví dụ minh họa; các thuộc tính phải được xác nhận từ resource thực tế và schema provider đang sử dụng. Không sao chép giá trị giả định vào môi trường thật.

Quy trình tổng quát:

1. Viết resource block với địa chỉ logic dự kiến.
2. Khai báo import block với địa chỉ đích và ID thực tế.
3. Khởi tạo provider và module theo dependency đã khóa.
4. Chạy plan để xem hành động import và các khác biệt liên quan.
5. Review địa chỉ, ID, account, region và thuộc tính.
6. Apply kế hoạch import đã được chấp thuận.
7. Đọc lại state để xác nhận resource được liên kết đúng.
8. Tiếp tục hoàn thiện HCL và kiểm tra plan cho tới khi trạng thái mong muốn được mô tả đầy đủ.

Import block cho phép ghi nhận thao tác import trong cấu hình và review qua plan. Sau khi import thành công, có thể bỏ import block nếu nhóm không muốn giữ lịch sử import trong cấu hình thường trực; resource block và state mapping vẫn là phần quản lý chính.

## 7. Import bằng lệnh CLI truyền thống

Terraform cũng hỗ trợ lệnh CLI:

~~~bash
terraform import aws_vpc.legacy vpc-0abc123456789def0
~~~

Lệnh này liên kết resource hiện hữu với địa chỉ trong state. Resource block tương ứng cần tồn tại trong cấu hình và mô tả phù hợp đối tượng được nhập. Lệnh CLI không tự sinh toàn bộ HCL configuration.

Import CLI có thể thuận tiện trong quy trình tương tác hoặc script đã được kiểm soát. Tuy nhiên, import block thường giúp thao tác có thể review trong pull request và phù hợp hơn với quy trình GitOps/CI có kế hoạch rõ ràng.

Dù dùng cách nào, cần bảo đảm đúng backend, workspace, provider alias, account và region. Import nhầm state có thể làm một môi trường khác nhận quyền quản lý resource không thuộc phạm vi của nó.

## 8. Sinh cấu hình ban đầu không đồng nghĩa đã có cấu hình đúng

Một số phiên bản Terraform hỗ trợ tạo cấu hình gợi ý cho resource được import khi dùng import block cùng tùy chọn generate config. Ví dụ:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Khả năng và cú pháp cụ thể phụ thuộc phiên bản Terraform. Cấu hình được sinh ra có thể giúp khởi đầu nhanh, nhưng vẫn cần review.

Cấu hình sinh tự động có thể:

- Bao gồm nhiều thuộc tính hơn mức cần thiết.
- Ghi các giá trị hiện tại thành literal thay vì biến hoặc module input.
- Chứa giá trị mặc định không cần khai báo.
- Chưa phản ánh ý định và chính sách của tổ chức.
- Thiếu dependency hoặc resource liên quan.
- Chưa có mô hình tái sử dụng giữa development, staging và production.
- Chưa xử lý secret hoặc dữ liệu nhạy cảm đúng cách.

Không nên xem file generated là cấu hình đã hoàn tất. Hãy dùng nó như bản nháp, sau đó chuẩn hóa tên, biến, module, tag, lifecycle, policy và output theo thiết kế được chấp thuận.

## 9. Đọc state sau khi import

Sau khi import thành công, xác minh địa chỉ và ID đã được ghi nhận.

Liệt kê resource trong state:

~~~bash
terraform state list
~~~

Xem thuộc tính của resource cụ thể:

~~~bash
terraform state show aws_vpc.legacy
~~~

Đọc state tổng thể:

~~~bash
terraform show
~~~

Kết quả giúp xác nhận Terraform nhận đúng resource và provider đã đọc được những thuộc tính nào. Tuy nhiên, state show không phải báo cáo cấu hình hoàn chỉnh. Nó có thể hiển thị computed attributes, giá trị mặc định hoặc trường không nên khai báo trực tiếp.

Cần đối chiếu từng thuộc tính có ý nghĩa vận hành với HCL và policy. Ví dụ, VPC ID và CIDR là thông tin nhận dạng/cấu hình cơ bản; flow logs, subnet, route, security rule và network attachment có thể là resource riêng cần import hoặc mô tả riêng.

## 10. Hoàn thiện cấu hình theo trạng thái mong muốn

Sau import, hãy xác định nhóm muốn tiếp tục quản lý những gì.

### Khai báo thuộc tính quan trọng

Những thuộc tính ảnh hưởng bảo mật, mạng, dữ liệu, khả năng sẵn sàng hoặc chi phí nên được xem xét khai báo rõ. Không nhất thiết phải chép mọi computed attribute từ state vào HCL.

### Dùng biến cho khác biệt theo môi trường

Nếu cùng một module quản lý nhiều môi trường, đưa những giá trị có chủ đích thay đổi thành input. Ví dụ CIDR, tag environment hoặc cấu hình DNS có thể được truyền từ root module.

### Tách module theo trách nhiệm

Một VPC có thể liên quan tới subnet, route, security group, endpoint và flow log. Chọn ranh giới module theo ownership và vòng đời. Không gom mọi resource vào một module chỉ vì chúng được import cùng lúc.

### Khai báo dependency

Resource phụ thuộc cần được liên kết qua tham chiếu input/output rõ ràng. Import một VPC không tự import subnet hoặc route table; mỗi resource cần được đưa vào state riêng nếu Terraform sẽ quản lý nó.

### Bổ sung policy và lifecycle

Xem xét tag bắt buộc, encryption, logging, retention, deletion protection và lifecycle guard. Không thêm prevent_destroy hoặc ignore_changes một cách máy móc; mỗi quy tắc phải phản ánh quyết định ownership và vòng đời.

## 11. Một resource lớn có thể bao gồm nhiều resource nhỏ

Một thao tác tạo hạ tầng qua console đôi khi tạo ra nhiều đối tượng liên quan. Ví dụ, một dịch vụ mạng có thể bao gồm VPC, subnet, route table, route association, internet gateway, NAT gateway, elastic IP và security group.

Import VPC không tự động đưa tất cả các resource này vào state. Cần xác định từng đối tượng:

- Có cần Terraform quản lý không?
- Có được quản lý riêng bởi module hoặc công cụ khác không?
- Có resource nào chỉ nên được tham chiếu bằng data source không?
- Có resource nào được nền tảng tạo và quản lý tự động?
- Có dependency nào phải import trước để cấu hình resource sau?

Đối với một số dịch vụ, một đối tượng hiển thị trên console có thể được provider mô hình hóa thành nhiều resource. Ngược lại, một resource trong IaC có thể quản lý một nhóm thuộc tính của đối tượng nền tảng. Cần đọc tài liệu provider để chọn đúng resource type và import ID.

## 12. Import resource trong module, for_each và count

Khi resource nằm trong module, resource address phải chỉ đúng vị trí trong cây module.

Ví dụ địa chỉ module:

~~~hcl
import {
  to = module.network.aws_vpc.this
  id = "vpc-0abc123456789def0"
}
~~~

Với resource được quản lý bằng for_each, địa chỉ đích cần có key tương ứng:

~~~hcl
import {
  to = aws_subnet.app["private-a"]
  id = "subnet-0123456789abcdef0"
}
~~~

Với count, địa chỉ thường bao gồm chỉ số instance. Các ký tự và cú pháp địa chỉ phải khớp chính xác với cấu hình. Nếu key hoặc index sai, import có thể gắn resource vào địa chỉ không mong muốn.

Trước khi import nhiều instance:

- Xác định key ổn định theo ý nghĩa, không dựa vào thứ tự dễ thay đổi.
- Kiểm tra không có địa chỉ khác đã quản lý cùng ID.
- Xác minh mapping giữa key/index và resource ID.
- Review plan sau import cho từng instance.
- Tránh đổi cấu trúc for_each/count cùng lúc với lần tiếp nhận đầu tiên nếu không cần thiết.

## 13. Xử lý drift sau khi import

Import ghi nhận trạng thái resource mà provider đọc được tại thời điểm thao tác. Nó không làm cho cấu hình tự động khớp với resource.

Sau import, chạy plan thông thường để xem sự khác biệt. Plan có thể cho biết:

- Không cần thay đổi: cấu hình hiện tại khớp với trạng thái provider quan sát được.
- Update in-place: có thuộc tính cần chỉnh sửa mà không thay resource.
- Replace: thay đổi yêu cầu tạo resource mới và thu hồi resource cũ.
- Destroy: cấu hình không còn yêu cầu resource hoặc địa chỉ bị sai.
- Unknown: giá trị chưa thể xác định cho tới khi apply.

Nếu plan đề xuất replace hoặc destroy đối với resource production, dừng và xác minh trước khi apply. Kiểm tra ID, import address, provider, account, region, HCL, default và các thuộc tính ForceNew theo schema provider.

Có thể dùng plan refresh-only để xem thay đổi state dựa trên actual state. Tuy nhiên, refresh-only không hoàn thiện HCL và không sửa resource trên cloud. Sau khi cập nhật state, vẫn cần plan thông thường để xem cấu hình còn yêu cầu thay đổi nào.

## 14. Không dùng ignore_changes để che cấu hình chưa hoàn chỉnh

Một cách xử lý dễ gây hiểu nhầm là thêm ignore_changes cho nhiều thuộc tính để plan không còn đề xuất cập nhật.

Lifecycle rule này có thể phù hợp khi một thuộc tính được hệ thống khác quản lý có chủ đích. Nhưng nếu dùng để che khác biệt chưa được điều tra, nhóm sẽ mất khả năng phát hiện drift quan trọng.

Trước khi dùng ignore_changes, hãy trả lời:

- Ai là owner thực sự của thuộc tính?
- Công cụ nào được phép thay đổi nó?
- Giá trị nào là nguồn chuẩn?
- Làm sao phát hiện khi giá trị vượt khỏi policy?
- Thay đổi nào vẫn cần được review hoặc cảnh báo?
- Có thể tách thuộc tính sang resource/module khác để làm rõ ownership không?

Nếu autoscaler hoặc controller sở hữu một trường runtime, hãy thiết kế interface giữa controller và IaC rõ ràng. Không nên bỏ qua cả nhóm thuộc tính chỉ vì một trường có thay đổi động.

## 15. Chuyển quyền sở hữu từ công cụ khác

Hạ tầng hiện hữu có thể đang được quản lý bởi script, console, CloudFormation, ARM/Bicep, Pulumi hoặc một state Terraform khác.

Chuyển ownership cần kế hoạch để tránh hai công cụ cùng ghi một resource.

Một quy trình chuyển giao:

1. Inventory resource và xác định công cụ hiện sở hữu.
2. Chọn thời điểm đóng băng hoặc giới hạn thay đổi.
3. Sao lưu state và cấu hình hiện tại của công cụ cũ.
4. Xác định cách công cụ cũ ngừng quản lý resource mà không xóa nó.
5. Viết cấu hình mới và import resource vào state mới.
6. Review plan để bảo đảm không có thay đổi phá hủy ngoài dự kiến.
7. Chuyển pipeline và quyền apply sang công cụ mới.
8. Theo dõi drift và hoạt động sau chuyển giao.
9. Lưu hồ sơ chuyển quyền sở hữu và phương án quay lui.

Không để công cụ cũ và mới cùng áp dụng thay đổi lên một resource. Nếu cần giai đoạn chuyển tiếp, phải phân chia rõ thuộc tính hoặc thời gian quản lý; tránh hai nguồn điều khiển cạnh tranh.

## 16. Những lỗi thường gặp khi import

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Resource ID không tìm thấy | Sai ID, account, region hoặc provider alias | Xác minh định danh và cấu hình provider |
| Resource đã được quản lý | ID đã nằm trong một state khác hoặc địa chỉ khác | Xác định owner, không import trùng |
| Import thành công nhưng plan muốn replace | HCL hoặc provider schema không khớp | Review thuộc tính, ForceNew và provider version |
| Plan muốn xóa resource | Địa chỉ hoặc cấu hình không còn yêu cầu resource | Kiểm tra resource block và module composition |
| Nhiều thuộc tính thiếu trong HCL | Chỉ khai báo cấu hình tối thiểu | Bổ sung thuộc tính có ý nghĩa vận hành |
| Dependency không tồn tại trong state | Chỉ import resource gốc | Import hoặc tham chiếu dependency theo ownership |
| Import sai state/workspace | Chọn nhầm backend hoặc môi trường | Dừng apply, đánh giá mapping và sửa theo quy trình state |
| Hai công cụ cùng quản lý | Chưa chuyển ownership từ công cụ cũ | Thống nhất chủ sở hữu và quy trình bàn giao |

Nếu import sai địa chỉ hoặc state, không tiếp tục apply để xem điều gì xảy ra. Dừng thay đổi, sao lưu state theo chính sách và xác định thao tác state phù hợp. Mọi thao tác remove/move cần hiểu rõ resource thực tế vẫn tồn tại hay không.

## 17. Ví dụ tổng hợp: tiếp nhận VPC production đã tồn tại

Một tổ chức có VPC production được tạo thủ công từ trước. Nhóm muốn đưa VPC vào Terraform để chuẩn hóa DNS, tag và logging.

**Bước 1 — Inventory:** xác định VPC ID, account, region, CIDR, DNS flags, subnet, route table, gateway và owner hiện tại.

**Bước 2 — Ownership:** xác nhận không có state Terraform khác hoặc công cụ khác đang áp dụng thay đổi lên VPC. Chọn state production phù hợp và sao lưu theo chính sách.

**Bước 3 — Resource block:** tạo địa chỉ logic và khai báo những thuộc tính quan trọng mà nhóm muốn duy trì.

**Bước 4 — Import:** dùng import block hoặc CLI với VPC ID chính xác. Review kế hoạch import trước khi thực hiện.

**Bước 5 — State check:** kiểm tra địa chỉ resource và ID trong state. Xác minh provider đọc đúng VPC.

**Bước 6 — Dependency:** xác định subnet, route, security group, gateway và flow log nào cần được Terraform quản lý. Import từng resource theo ownership đã thống nhất.

**Bước 7 — Configuration reconciliation:** hoàn thiện HCL, variables, modules, tags, logging và policy. Không dùng ignore_changes để che khác biệt chưa hiểu.

**Bước 8 — Plan review:** tạo plan thông thường. Kiểm tra update, replace và destroy; đặc biệt xác minh không có hành động làm gián đoạn network hoặc xóa resource production.

**Bước 9 — Apply có kiểm soát:** chỉ áp dụng thay đổi đã được review và phê duyệt theo quy trình môi trường.

**Bước 10 — Vận hành:** theo dõi drift, audit log và plan định kỳ; cập nhật tài liệu ownership.

Mục tiêu cuối cùng là Terraform có thể quản lý VPC theo cấu hình được nhóm chấp thuận. Chỉ việc import VPC ID vào state chưa hoàn thành quá trình tiếp nhận.

## 18. Checklist trước và sau import

### Trước import

- Resource có thật và đang ở đúng account/project/region không?
- Import ID có đúng theo tài liệu provider không?
- Resource hiện do công cụ hoặc state nào quản lý?
- Địa chỉ Terraform đích đã được chọn chưa?
- Provider version và alias đã được khóa đúng chưa?
- State backend đã được sao lưu và bảo vệ chưa?
- Resource block có mô tả các thuộc tính quan trọng không?
- Có kế hoạch import dependency liên quan không?

### Sau import

- State đã ánh xạ đúng resource address và ID chưa?
- Provider đọc được những thuộc tính nào?
- HCL đã thể hiện desired state và policy cần thiết chưa?
- Plan có update, replace hoặc destroy ngoài dự kiến không?
- Các resource liên quan đã được import hoặc tham chiếu đúng chưa?
- Có hai state hoặc công cụ cùng quản lý một resource không?
- Secret và thuộc tính nhạy cảm có được bảo vệ trong state/plan không?
- Có kiểm thử, review và phê duyệt trước apply không?
- Owner và quy trình vận hành đã được cập nhật chưa?

### Khi plan chưa ổn định

- Xác minh provider, account, region và workspace.
- Đọc kỹ thuộc tính khác biệt và lý do provider yêu cầu thay thế.
- Kiểm tra default, computed value và schema version.
- Đối chiếu actual state với state.
- Xác định controller hoặc công cụ khác đang quản lý thuộc tính.
- Bổ sung cấu hình hoặc điều chỉnh ranh giới ownership.
- Tạo plan mới và review lại trước apply.

Import là bước nhận diện và đưa resource hiện hữu vào state quản lý. Cấu hình hoàn chỉnh còn cần thể hiện ý định, thuộc tính quan trọng, dependency, policy, vòng đời và quyền sở hữu. Khi inventory rõ, import đúng địa chỉ, hoàn thiện HCL và review plan cẩn thận, nhóm có thể tiếp nhận hạ tầng sẵn có mà không nhầm việc ghi nhận danh tính với việc đã mô tả đầy đủ cách quản lý tài nguyên.

