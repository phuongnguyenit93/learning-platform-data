# Viết cấu hình khớp hiện trạng và kiểm tra trước khi cho phép sửa

Đưa một hệ thống đã tồn tại vào quản lý bằng Infrastructure as Code (IaC) đòi hỏi hiểu rõ cấu hình đang chạy trước khi khai báo trạng thái mong muốn. Nếu viết mã dựa trên giả định hoặc giá trị mặc định mà không kiểm tra hiện trạng, lần **terraform plan** đầu tiên có thể đề xuất mở rộng quyền, thay đổi mạng, thay thế máy chủ hoặc xóa dữ liệu. Một cấu hình hợp lệ về cú pháp không có nghĩa là nó phản ánh đúng hệ thống đang vận hành.

Quy trình tiếp nhận an toàn bắt đầu bằng việc kiểm kê tài nguyên và thuộc tính thực tế, xác nhận quyền sở hữu, ánh xạ tài nguyên vào state, rồi viết cấu hình phù hợp với hiện trạng. Sau đó, nhóm kiểm tra plan và chỉ cho phép thay đổi khi mọi sai khác đã được giải thích và phê duyệt. Trong module **DEVOPS_IAC_FUNDAMENTALS**, cách làm này giúp đưa hạ tầng có sẵn vào quản lý IaC mà vẫn giữ state, dependency và vòng đời tài nguyên nhất quán.

## Vì sao cần khớp hiện trạng trước khi thay đổi?

Hạ tầng đang chạy thường đã tích lũy nhiều cấu hình qua console, script, công cụ khác hoặc các lần bàn giao. Ví dụ, một VPC có thể có CIDR, DNS setting, flow logs, route và tag được thiết lập từ nhiều thời điểm. Nếu cấu hình Terraform chỉ mô tả một phần và vô tình dùng giá trị mặc định khác với thực tế, plan có thể đề xuất sửa các thuộc tính đó.

Các rủi ro thường gặp khi tiếp nhận hệ thống có sẵn:

- **Thay đổi ngoài ý định:** Terraform đề xuất cập nhật thuộc tính mà nhóm chỉ muốn quản lý và ghi nhận.
- **Replacement không mong muốn:** một thuộc tính không thể cập nhật tại chỗ khiến provider phải thay thế tài nguyên.
- **Mất kết nối:** thay đổi CIDR, route, security group, DNS hoặc endpoint làm gián đoạn workload.
- **Ảnh hưởng dữ liệu:** database, bucket, volume hoặc key bị thay đổi vòng đời, retention hay encryption.
- **Xung đột quyền sở hữu:** tài nguyên đang được state hoặc công cụ khác quản lý nhưng bị import thêm vào state mới.
- **Drift khó giải thích:** mã, state và trạng thái thực tế không được phân biệt rõ, khiến reviewer không biết nguồn nào là chuẩn.

Vì vậy, mục tiêu ban đầu không phải là làm cho Terraform thay đổi thật nhiều tài nguyên. Mục tiêu là xác định đúng hiện trạng, tạo binding chính xác và hiểu mọi chênh lệch trước khi cho phép apply.

## Phân biệt cấu hình, state và hiện trạng thực tế

Khi quản lý một tài nguyên, cần phân biệt ba góc nhìn:

1. **Configuration:** khai báo trong mã IaC, thể hiện trạng thái mà nhóm muốn quản lý.
2. **Terraform state:** dữ liệu Terraform lưu để ánh xạ resource address với đối tượng từ xa và các thuộc tính đã đọc/ghi nhận.
3. **Remote reality:** cấu hình và trạng thái hiện tại của tài nguyên trên cloud hoặc nền tảng đích.

~~~mermaid
flowchart TD
    A[Configuration trong Git] --> D[Terraform plan]
    B[Terraform state] --> D
    C[Remote reality qua provider/API] --> D
    D --> E[No-op: cấu hình đã khớp]
    D --> F[Update: có khác biệt cần giải thích]
    D --> G[Replace hoặc destroy: cần dừng và review tăng cường]
~~~

Nếu tài nguyên chưa được Terraform quản lý, state có thể chưa có binding dù đối tượng đã tồn tại trên cloud. Trong trường hợp đó, cần kiểm kê và import trước khi đánh giá chênh lệch giữa mã, state và thực tế.

Một lệnh plan thông thường có thể refresh thông tin của các tài nguyên đã có trong state trước khi so sánh. Nó không tự động phát hiện rồi import mọi tài nguyên chưa được quản lý. Việc phát hiện tài nguyên có sẵn cần inventory/API query, cloud asset inventory hoặc quy trình discovery riêng.

## Bước 1: kiểm kê hiện trạng trước khi viết cấu hình

Trước khi tạo resource block, thu thập thông tin từ nền tảng bằng các API/CLI chỉ đọc hoặc giao diện quản trị có kiểm soát. Phạm vi kiểm kê nên bao gồm:

| Nhóm | Thuộc tính cần ghi nhận | Ví dụ câu hỏi |
| --- | --- | --- |
| Danh tính | Resource ID, tên, account/project, region, owner | Có đúng đối tượng cần tiếp nhận không? |
| Mạng | VPC/VNet, subnet, CIDR, route, security group, endpoint | Workload nào phụ thuộc vào luồng kết nối này? |
| Bảo mật | IAM, trust policy, encryption, public access, key | Quyền và cơ chế bảo vệ hiện tại có đáp ứng tiêu chuẩn không? |
| Dữ liệu | Versioning, backup, retention, lifecycle, deletion protection | Có dữ liệu nào không được phép mất hoặc thay đổi? |
| Vận hành | Monitoring, logging, health check, maintenance | Ai nhận cảnh báo và xử lý sự cố? |
| Chi phí | SKU/size, capacity, storage, traffic, license | Có chi phí định kỳ hoặc giới hạn nào cần giữ? |
| Liên kết | Association, DNS, load balancer, dependency, state khác | Những thành phần nào sẽ bị ảnh hưởng nếu tài nguyên đổi? |
| Quản trị | Tag, policy, change window, approval, owner | Ai có quyền thay đổi và phê duyệt? |

Ghi rõ nguồn và thời điểm thu thập. Trạng thái tài nguyên có thể thay đổi giữa lúc kiểm kê và lúc plan; với tài nguyên quan trọng, cần truy vấn lại ngay trước khi tạo plan cuối.

### Xác minh đúng phạm vi tài khoản và provider

Một ID hợp lệ vẫn có thể trỏ đến tài nguyên ở account hoặc region khác. Trước khi import hoặc đọc dữ liệu, xác nhận:

- Credential hoặc workload identity đang dùng.
- Account, subscription, project hoặc organization.
- Region/zone và provider alias.
- Backend, workspace và state key.
- Resource ID đầy đủ theo API của nền tảng.

Không dựa vào cấu hình mặc định trên máy cá nhân hoặc runner. Nên dùng biến đầu vào và provider configuration rõ ràng, đồng thời kiểm tra danh tính thực thi bằng API phù hợp trước khi đọc hoặc thay đổi tài nguyên.

## Bước 2: xác định quyền sở hữu tài nguyên

Một tài nguyên có thể đang được quản lý bởi:

- Một Terraform state hiện có.
- Một dự án IaC khác hoặc công cụ native của cloud.
- Một hệ thống quản lý cấu hình.
- Một nhóm vận hành thực hiện thủ công.
- Một controller hoặc dịch vụ tự động điều chỉnh thuộc tính.

Trước khi tiếp nhận, cần xác định nguồn nào là chủ sở hữu vòng đời. Không import cùng một remote object vào hai state đang hoạt động. Nếu state cũ đang sở hữu tài nguyên, cần quy trình bàn giao rõ ràng: đóng băng thay đổi, sao lưu state, chuyển binding hoặc gỡ binding khỏi state cũ theo đúng kế hoạch, sau đó xác minh state mới.

Nếu một số thuộc tính do dịch vụ khác quản lý, hãy ghi rõ ranh giới. Ví dụ, Terraform có thể quản lý VPC và subnet, trong khi Kubernetes controller quản lý số replica của workload. Tránh để hai công cụ cùng ghi một thuộc tính vì chúng có thể liên tục ghi đè lẫn nhau.

## Bước 3: ánh xạ tài nguyên hiện có vào Terraform state

Khi tài nguyên đã tồn tại nhưng chưa có binding trong state, dùng import để kết nối resource address với import ID do provider quy định.

Ví dụ, một VPC đã có trên AWS với ID vpc-0123456789abcdef0. Cấu hình dự kiến dùng địa chỉ aws_vpc.shared:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  instance_tenancy     = "default"

  tags = {
    Name        = "shared-production"
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
~~~

Đây là ví dụ minh họa; các giá trị CIDR, DNS setting và tag phải lấy từ hiện trạng đã xác minh hoặc từ quyết định thay đổi được phê duyệt. Import ID và schema resource phải theo đúng phiên bản AWS provider đang dùng.

Có thể dùng import block trong cấu hình để review cùng pull request, hoặc dùng lệnh CLI:

~~~bash
terraform import aws_vpc.shared vpc-0123456789abcdef0
~~~

Import chỉ tạo binding trong state; nó không tự bảo đảm cấu hình đã khớp và không tự tạo đầy đủ resource block. Sau import, dùng các lệnh sau để đọc địa chỉ và thuộc tính mà provider ghi nhận:

~~~bash
terraform state list
terraform state show aws_vpc.shared
~~~

Output state có thể chứa dữ liệu nhạy cảm. Không commit state hoặc đưa output đầy đủ vào log công khai.

## Bước 4: viết cấu hình phản ánh đúng hiện trạng

Sau khi kiểm kê và import, viết resource block với các thuộc tính cần quản lý. Cần phân biệt:

- **Thuộc tính do người dùng cấu hình:** nên khai báo rõ khi chúng có ảnh hưởng đến hành vi, bảo mật hoặc vận hành.
- **Thuộc tính computed/read-only:** provider đọc từ API và không cho cấu hình trực tiếp.
- **Giá trị mặc định:** có thể do Terraform/provider/API áp dụng; cần kiểm tra giá trị thực tế và phiên bản provider.
- **Thuộc tính không thuộc quyền sở hữu của module:** không nên tùy tiện đưa vào quản lý nếu một controller khác là owner.

Không sao chép máy móc mọi thuộc tính xuất hiện trong state show vào mã. Một số giá trị là output do API sinh ra, một số là trường tổng hợp, và một số không thể đặt trực tiếp. Ngược lại, các thuộc tính quan trọng như mã hóa, public access, retention, backup, deletion protection và network exposure nên được xem xét tường minh.

### Ví dụ đối chiếu VPC

Giả sử API cho biết VPC hiện có:

| Thuộc tính | Giá trị thực tế đã xác minh |
| --- | --- |
| VPC ID | vpc-0123456789abcdef0 |
| CIDR | 10.40.0.0/16 |
| DNS support | true |
| DNS hostnames | true |
| Tenancy | default |
| Name tag | shared-production |

Resource block cần mô tả các giá trị thuộc quyền quản lý và khớp với dữ liệu đã xác minh. Nếu cấu hình đặt enable_dns_hostnames = false trong khi thực tế là true, plan có thể đề xuất tắt DNS hostnames. Nếu đây chỉ là bước tiếp nhận, thay đổi đó không nên được áp dụng âm thầm.

### Provider defaults và chuẩn hóa giá trị

Provider có thể áp dụng giá trị mặc định, chuẩn hóa danh sách hoặc hợp nhất tag từ provider-level configuration. Điều này có thể làm plan hiển thị khác biệt dù ý nghĩa cấu hình gần giống nhau.

Ví dụ, AWS provider có thể dùng default_tags để bổ sung tag chung. Resource tags và thuộc tính tổng hợp tags_all có thể khác nhau vì tag được kế thừa. Cần hiểu nguồn tag và xác định tag nào do resource quản lý, tag nào đến từ provider defaults hoặc công cụ khác.

Khi plan báo một thuộc tính thay đổi:

1. Kiểm tra giá trị trong API hiện tại.
2. Kiểm tra schema và hành vi của phiên bản provider đã khóa.
3. Xác định giá trị được cấu hình trực tiếp hay do provider/API mặc định.
4. Kiểm tra có controller hoặc công cụ khác đang quản lý thuộc tính đó không.
5. Chỉnh cấu hình hoặc ranh giới ownership nếu cần, rồi tạo plan mới.

Không nên thêm giá trị vào mã chỉ để làm mất diff mà chưa hiểu tác động. Một thay đổi trông như chuẩn hóa có thể làm thay đổi hành vi thật.

## Bước 5: kiểm tra refresh và drift có kiểm soát

Với tài nguyên đã có trong state, terraform plan thông thường refresh thông tin từ provider trước khi tính toán thay đổi, trừ khi dùng tùy chọn thay đổi hành vi refresh. Có thể chạy refresh-only plan để xem khác biệt giữa state và remote reality:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

Refresh-only plan tập trung vào cập nhật state để phản ánh trạng thái hiện tại của tài nguyên đã được quản lý. Nó không sửa cấu hình trong Git và không tự đưa cloud về cấu hình mong muốn. Nếu cần chấp nhận cập nhật state theo remote reality, review rồi mới chạy:

~~~bash
terraform apply refresh.tfplan
~~~

Việc apply refresh-only cập nhật state theo dữ liệu đọc được từ provider; nó không thực hiện các thay đổi cấu hình thông thường lên tài nguyên từ xa. Dù vậy, vẫn phải review vì state là dữ liệu quan trọng và có thể ảnh hưởng đến các plan tiếp theo.

Lưu ý: refresh-only không discovery tài nguyên chưa được quản lý và không thay thế import. Nó cũng chỉ nhìn thấy thuộc tính mà provider có thể đọc và đưa vào state.

## Bước 6: tạo plan bình thường và phân loại mọi khác biệt

Sau khi binding và cấu hình đã được chuẩn bị, tạo một plan bình thường:

~~~bash
terraform plan -input=false -out=adoption.tfplan
terraform show -no-color adoption.tfplan
~~~

Đọc plan theo từng resource address và phân loại:

| Kết quả plan | Ý nghĩa | Cách xử lý trong giai đoạn tiếp nhận |
| --- | --- | --- |
| No changes | Mã, state và dữ liệu provider đọc được đang khớp | Có thể xem xét hoàn tất baseline nếu các yêu cầu khác cũng đạt |
| Update in-place | Một hoặc nhiều thuộc tính sẽ thay đổi | Giải thích từng thuộc tính, xác nhận có nằm trong mục tiêu tiếp nhận không |
| Create | Terraform chưa có binding hoặc cấu hình yêu cầu thêm tài nguyên | Xác minh tài nguyên có thực sự cần tạo hay đang tồn tại nhưng chưa import |
| Replace | Resource cần bị thay thế | Dừng và điều tra nguyên nhân, dữ liệu, downtime và phương án phục hồi |
| Destroy | Resource sẽ bị xóa | Không tiếp tục nếu chưa có quyết định xóa rõ ràng và approval phù hợp |
| Unknown after apply | Giá trị chỉ xác định trong lúc thực thi | Xác định nguồn và đánh giá liệu có làm thay đổi quyết định quan trọng không |

Trong lần tiếp nhận ban đầu, một plan no-op thường là bằng chứng tốt rằng cấu hình đã được đồng bộ với hiện trạng trong phạm vi Terraform quản lý. Tuy nhiên, no-op không chứng minh mọi yêu cầu bảo mật hoặc hành vi ứng dụng đều đúng; vẫn cần kiểm tra policy, API và hành vi phù hợp.

Nếu plan có update, không mặc định đó là lỗi. Có thể nhóm đã chủ động muốn chuẩn hóa tag hoặc bật logging. Nhưng mỗi thay đổi phải được giải thích và tách rõ khỏi bước chỉ tiếp nhận hiện trạng. Với thay đổi có rủi ro cao, nên hoàn tất baseline trước rồi tạo pull request riêng cho thay đổi mong muốn.

## Cách xử lý các loại sai khác phổ biến

### Giá trị trong mã khác với hiện trạng

Nếu mã đặt một giá trị khác với API, xác định giá trị nào là mục tiêu được phê duyệt. Trong giai đoạn tiếp nhận, thường nên điều chỉnh mã để khớp hiện trạng đã xác minh. Nếu tổ chức muốn thay đổi, hãy ghi rõ thay đổi đó là một yêu cầu riêng và đánh giá tác động trước khi apply.

### Thuộc tính do công cụ khác quản lý

Một số thuộc tính có thể được controller hoặc dịch vụ khác cập nhật liên tục. Nếu Terraform cũng cố áp đặt giá trị, hai hệ thống có thể tạo vòng lặp drift. Trước hết xác định owner của thuộc tính. Có thể:

- Chuyển quyền sở hữu thuộc tính sang Terraform theo kế hoạch bàn giao.
- Giữ thuộc tính ngoài phạm vi module và không khai báo resource quản lý nó.
- Dùng lifecycle.ignore_changes có phạm vi hẹp khi thật sự cần để Terraform bỏ qua thay đổi ở một thuộc tính được hệ thống khác quản lý.

Ví dụ:

~~~hcl
resource "aws_autoscaling_group" "app" {
  # Các thuộc tính khác

  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Ví dụ này có thể phù hợp nếu một autoscaler bên ngoài được xác định là owner của desired_capacity. Nhưng nếu Terraform cần bảo đảm capacity chính xác, bỏ qua thuộc tính này sẽ làm suy yếu desired state. ignore_changes không phải cách sửa mọi diff; chỉ dùng khi có ranh giới ownership rõ và có giám sát thay thế.

### Thuộc tính computed hoặc do API chuẩn hóa

Provider có thể đọc một giá trị đã được API chuẩn hóa khác với chuỗi cấu hình ban đầu. Hãy kiểm tra tài liệu provider và plan. Không dùng ignore_changes để che khác biệt trước khi xác định đó là normalization hợp lệ hay cấu hình sai.

### Tài nguyên tồn tại nhưng chưa có state binding

Nếu plan đề xuất create trong khi inventory cho thấy đối tượng đã tồn tại, không apply để thử. Xác minh resource ID, account, region và owner, sau đó import vào đúng address. Tạo plan mới để xem Terraform có nhận diện đối tượng đó hay không.

## Dùng cấu hình sinh tự động như bản nháp

Một số phiên bản Terraform hỗ trợ tạo cấu hình gợi ý khi lập plan import, ví dụ:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Tùy chọn này cần được dùng cùng import block và phiên bản Terraform hỗ trợ. Cấu hình được sinh có thể chứa nhiều thuộc tính hơn mức cần thiết, tên chưa phù hợp với chuẩn module hoặc giá trị cần được xem xét. Hãy dùng nó như bản nháp, không coi là mã production hoàn chỉnh.

Sau khi sinh cấu hình:

1. Kiểm tra resource type và provider version.
2. Loại bỏ hoặc điều chỉnh thuộc tính read-only/computed không cần thiết.
3. Đặt tên resource, biến và output theo quy ước repository.
4. Tách module và dependency theo ranh giới sở hữu.
5. Xác nhận không có secret hoặc dữ liệu nhạy cảm bị ghi vào mã.
6. Chạy fmt, validate và plan lại.
7. Review mọi hành động update, replace hoặc destroy.

Nếu phiên bản Terraform hoặc provider không hỗ trợ đúng cách sinh cấu hình, viết resource block dựa trên tài liệu và dữ liệu đã kiểm kê.

## Kiểm tra trước khi cho phép apply

Một quy trình review có thể dùng các gate sau:

1. **Scope gate:** đúng account/project, region, workspace, backend và state key.
2. **Ownership gate:** không có state hoặc công cụ khác đang sở hữu cùng tài nguyên trái quy trình.
3. **Inventory gate:** thuộc tính quan trọng đã được thu thập và xác minh.
4. **Configuration gate:** mã phản ánh đúng hiện trạng hoặc nêu rõ thay đổi có chủ đích.
5. **Plan gate:** mọi create/update/replace/destroy đều được phân loại và giải thích.
6. **Security gate:** IAM, encryption, public access, network và secrets đã được xem xét.
7. **Data gate:** backup, retention, deletion protection và khả năng phục hồi được xác nhận.
8. **Dependency gate:** tài nguyên phụ thuộc, state khác và dịch vụ ngoài đã được kiểm tra.
9. **Approval gate:** owner và reviewer phù hợp phê duyệt đúng plan artifact.
10. **Post-apply gate:** API, state và hành vi dịch vụ được xác minh sau khi triển khai.

Nếu mục tiêu của pull request chỉ là tiếp nhận tài nguyên, hãy ưu tiên một plan không có thay đổi từ xa ngoài ý muốn. Nếu plan có thay đổi đã được phê duyệt, nên nêu rõ đó là phần chuẩn hóa bổ sung và có kế hoạch triển khai riêng phù hợp.

~~~mermaid
flowchart TD
    A[Kiểm kê tài nguyên hiện có] --> B[Xác minh account, region và owner]
    B --> C[Kiểm tra state hiện tại]
    C --> D{Tài nguyên đã có binding?}
    D -- Chưa --> E[Import vào đúng resource address]
    D -- Có --> F[Đọc state và refresh]
    E --> G[Viết cấu hình khớp hiện trạng]
    F --> G
    G --> H[Validate và tạo plan]
    H --> I[Phân loại mọi khác biệt]
    I --> J{No-op hoặc mọi thay đổi đã được duyệt?}
    J -- Không --> K[Dừng, sửa cấu hình hoặc bổ sung review]
    K --> G
    J -- Có --> L[Approval và apply đúng saved plan nếu cần]
    L --> M[Kiểm tra API, state và hành vi]
    M --> N[Theo dõi drift và ownership]
~~~

## Ví dụ: tiếp nhận một VPC production có sẵn

Giả sử nhóm Platform cần đưa VPC production hiện tại vào Terraform. VPC có CIDR 10.40.0.0/16, DNS support và DNS hostnames đang bật, tenancy là default, đồng thời có tag owner và environment. Các subnet, route table và security group đang được nhóm khác sử dụng.

Quy trình phù hợp:

1. Dùng API/CLI chỉ đọc để xác nhận VPC ID, account, region, CIDR, DNS setting, tags và các association.
2. Xác nhận nhóm Platform là owner của VPC và không có state khác đang quản lý đối tượng này.
3. Kiểm tra backend/workspace đích và backup state theo quy trình.
4. Viết resource block với các thuộc tính khớp dữ liệu đã xác minh.
5. Thêm import block cho VPC ID chính xác.
6. Chạy plan import và review các hành động.
7. Apply thao tác import theo quy trình được phê duyệt.
8. Chạy plan bình thường và kiểm tra xem Terraform có đề xuất thay đổi CIDR, DNS, tag hoặc thuộc tính mạng không.
9. Nếu có diff, kiểm tra nguyên nhân và xác định thay đổi nào là ngoài mục tiêu tiếp nhận.
10. Chỉ khi plan không còn thay đổi ngoài ý muốn hoặc các thay đổi có chủ đích đã được duyệt, mới cho phép apply kế hoạch tương ứng.
11. Xác minh VPC ID không đổi, subnet/route/association vẫn đúng và workload tiếp tục kết nối.

Nếu plan đề xuất tắt DNS hostnames hoặc thay CIDR, dừng lại. Không dùng ignore_changes để che diff đó. Trước hết xác minh dữ liệu API, phiên bản provider và cấu hình. Nếu giá trị thực tế đã được xác nhận và nhóm chỉ muốn tiếp nhận, cập nhật resource block để phản ánh hiện trạng rồi tạo plan mới.

## Phân biệt tiếp nhận hiện trạng với chuẩn hóa bảo mật

Một hệ thống cũ có thể không đáp ứng đầy đủ tiêu chuẩn hiện tại. Ví dụ, bucket chưa bật versioning hoặc một security group còn rule rộng. Khi tiếp nhận, cần ghi nhận đúng hiện trạng và phân loại vấn đề, tránh vô tình sửa nhiều thứ trong cùng một bước mà chưa đánh giá tác động.

Có thể chia thành hai giai đoạn:

- **Adoption/baseline:** xác minh owner, import, viết cấu hình khớp hiện trạng và chứng minh plan không có thay đổi ngoài ý muốn.
- **Remediation/hardening:** tạo các thay đổi riêng để đưa hệ thống về tiêu chuẩn mong muốn, có đánh giá rủi ro, test, approval, maintenance window và rollback.

Nếu có vi phạm bảo mật nghiêm trọng cần xử lý ngay, có thể ưu tiên remediation theo quy trình incident hoặc emergency change. Khi đó, phải ghi rõ lý do, owner, phạm vi, bằng chứng và cách đồng bộ mã/state sau hành động khẩn cấp.

Không nên làm cho cấu hình trông đúng chuẩn bằng cách giả định hiện trạng đã được sửa. Mã, state và tài nguyên thực tế cần phản ánh cùng một trạng thái đã xác minh.

## Những sai lầm thường gặp

- **Viết mã theo giả định:** giá trị mặc định hoặc tài liệu cũ không phản ánh hiện trạng hiện tại.
- **Import trước khi xác định owner:** có thể tạo hai state cùng quản lý một tài nguyên.
- **Nhầm refresh với discovery:** refresh chỉ cập nhật tài nguyên đã có binding, không tự tìm mọi tài nguyên chưa quản lý.
- **Apply ngay sau import:** plan có thể chứa update, replacement hoặc destroy ngoài ý muốn.
- **Sao chép mọi field từ state show:** có thể đưa computed/read-only field vào mã hoặc làm cấu hình khó bảo trì.
- **Dùng ignore_changes để làm plan sạch:** có thể che drift quan trọng và làm mất kiểm soát desired state.
- **Gộp adoption và hardening:** làm khó phân biệt thay đổi nào cần thiết để tiếp nhận và thay đổi nào là cải tiến mới.
- **Bỏ qua provider defaults:** tag, giá trị mặc định hoặc normalization có thể tạo diff không được giải thích.
- **Không kiểm tra dependency:** một resource có thể được quản lý đúng nhưng việc thay đổi nó ảnh hưởng nhiều workload khác.
- **Không lưu bằng chứng inventory:** khó giải thích vì sao cấu hình được viết theo giá trị cụ thể.
- **Cho rằng no-op chứng minh mọi thứ an toàn:** plan no-op không thay thế policy, security review và behavior test.

## Bài tập tự kiểm tra

Một nhóm tiếp nhận một security group production đang được gắn với nhiều workload. API cho biết hiện có các rule cho phép HTTPS từ dải mạng nội bộ và SSH từ một subnet quản trị. Resource block ban đầu của nhóm chỉ khai báo HTTPS và bỏ sót rule SSH.

Hãy trả lời:

1. Trước khi viết mã, cần kiểm kê những thuộc tính và workload nào?
2. Làm thế nào xác định security group chưa được một state khác quản lý?
3. Sau import, plan đề xuất xóa rule SSH. Vì sao không nên apply ngay?
4. Nếu rule SSH là yêu cầu vận hành đã được phê duyệt, cần thể hiện nó trong cấu hình như thế nào?
5. Nếu rule SSH là ngoại lệ cũ không còn cần thiết, cần quy trình nào để loại bỏ?
6. Vì sao ignore_changes trên toàn bộ ingress rules không phải cách giải quyết phù hợp?
7. Bằng chứng nào cần lưu trước và sau khi tiếp nhận?

Gợi ý: kiểm tra security group ID, VPC, account, region, rule IPv4/IPv6, owner và mọi workload đang gắn với group. Xác nhận không có state khác sở hữu trước import. Nếu rule SSH là hiện trạng cần giữ trong giai đoạn baseline, khai báo đúng rule và tạo plan mới. Nếu muốn loại bỏ, đó là thay đổi bảo mật riêng cần xác nhận owner, đánh giá luồng truy cập, test và approval. Không bỏ qua toàn bộ ingress bằng ignore_changes vì như vậy Terraform không còn kiểm soát các rule quan trọng.

Khi đưa một hệ thống có sẵn vào IaC, hãy bắt đầu từ **hiện trạng đã kiểm chứng**, xác định rõ owner, ánh xạ đúng tài nguyên vào state và viết cấu hình phản ánh các thuộc tính thuộc phạm vi quản lý. Đọc plan như một bản kiểm tra trước khi cho phép sửa: mọi khác biệt phải có nguyên nhân, tác động và quyết định rõ ràng. Cách tiếp cận này giúp tiếp nhận hạ tầng an toàn, tạo baseline đáng tin cậy và mở đường cho các thay đổi chuẩn hóa tiếp theo.
