# Nhập tài nguyên có sẵn vào phạm vi quản lý của công cụ

Trong nhiều tổ chức, hạ tầng đã tồn tại trước khi nhóm áp dụng Infrastructure as Code (IaC). Máy chủ, mạng, database, bucket, IAM role hoặc load balancer có thể được tạo thủ công, bằng một công cụ khác hoặc bởi một nhóm vận hành khác. Khi muốn quản lý các tài nguyên đó bằng Terraform, không nên khai báo resource rồi apply như thể chúng chưa tồn tại: Terraform có thể cố tạo thêm tài nguyên, gây xung đột tên, trùng dịch vụ hoặc làm gián đoạn hệ thống.

Quy trình phù hợp là **nhập tài nguyên hiện hữu vào phạm vi quản lý (import)**. Import liên kết một đối tượng đang tồn tại trên nền tảng với một địa chỉ resource trong Terraform state. Sau đó, nhóm viết hoặc điều chỉnh cấu hình để mô tả đúng tài nguyên, chạy plan để xem sai lệch và chỉ apply những thay đổi đã được review.

Import không tạo bản sao tài nguyên, không tự động chuyển quyền sở hữu vận hành và cũng không bảo đảm cấu hình sau import đã chính xác. Đây là bước nhận diện và đưa tài nguyên vào state. Việc chuẩn hóa mã, xử lý drift, quản lý dependency và xác định trách nhiệm tiếp tục là công việc cần thực hiện.

Trong module DEVOPS_IAC_FUNDAMENTALS, nhập tài nguyên có sẵn giúp mở rộng quản lý IaC từ hạ tầng mới sang hệ thống đang vận hành, đồng thời giữ được khả năng truy vết, review và tái tạo trạng thái mong muốn.

## 1. Import giải quyết vấn đề gì?

Terraform quản lý tài nguyên thông qua địa chỉ resource trong cấu hình và bản ghi tương ứng trong state. Khi một resource được khai báo nhưng chưa có ánh xạ trong state, Terraform thường xem nó là tài nguyên cần tạo.

Giả sử tổ chức đã có một bucket lưu trữ tên **team-assets**. Nhóm viết cấu hình:

~~~hcl
resource "example_bucket" "assets" {
  name = "team-assets"
}
~~~

Nếu bucket đã tồn tại nhưng chưa được quản lý trong state, plan có thể đề xuất tạo bucket mới. API có thể từ chối vì tên đã được sử dụng, hoặc một loại tài nguyên khác có thể bị tạo trùng.

Import giúp Terraform biết resource address example_bucket.assets đại diện cho bucket đang tồn tại có ID tương ứng. Sau khi import, Terraform có thể đọc thuộc tính từ provider và lưu ánh xạ vào state.

### 1.1. Ba việc cần phân biệt

| Việc | Mục đích | Có thay đổi tài nguyên từ xa không? |
| --- | --- | --- |
| Khai báo resource | Mô tả loại tài nguyên và trạng thái mong muốn | Chưa, bản thân cấu hình không tạo tài nguyên |
| Import | Liên kết tài nguyên hiện có với địa chỉ resource trong state | Không tạo tài nguyên mới; thao tác chủ yếu cập nhật state |
| Apply plan thông thường | Đưa hạ tầng thực tế về cấu hình mong muốn | Có thể tạo, cập nhật, thay thế hoặc xóa |

Import là bước nhận diện tài nguyên. Sau import, plan có thể vẫn đề xuất thay đổi nếu cấu hình không khớp với trạng thái thực tế.

### 1.2. Import không đồng nghĩa với chuyển giao quyền sở hữu

Một tài nguyên có thể đang được một nhóm khác vận hành hoặc một công cụ khác quản lý. Đưa nó vào Terraform state không tự động giải quyết xung đột quyền sở hữu.

Trước khi import, cần xác định:

- Ai là owner nghiệp vụ và kỹ thuật?
- Công cụ nào đang quản lý tài nguyên?
- Có pipeline khác đang thay đổi cùng tài nguyên không?
- Những thuộc tính nào do Terraform quản lý, những thuộc tính nào do hệ thống khác kiểm soát?
- Nhóm nhận quản lý có trách nhiệm backup, bảo mật, vận hành và phục hồi không?

Nếu một tài nguyên đã nằm trong state của một Terraform workspace khác, không import cùng tài nguyên vào state mới một cách tùy tiện. Hai state cùng quản lý một đối tượng có thể tạo ra các thao tác xung đột và phá hỏng trạng thái.

## 2. Khảo sát và lập inventory trước khi import

Import an toàn bắt đầu bằng việc hiểu rõ tài nguyên đang tồn tại. Không nên chọn resource ID chỉ dựa trên tên hiển thị hoặc kết quả tìm kiếm gần giống.

### 2.1. Thu thập thông tin tài nguyên

Với mỗi tài nguyên dự kiến nhận quản lý, ghi nhận:

- Loại resource và định danh duy nhất do nền tảng cấp.
- Tên, account/project/subscription và region.
- Trạng thái hoạt động hiện tại.
- Thuộc tính cấu hình quan trọng.
- Network, IAM, encryption và các dependency.
- Dữ liệu được lưu và chính sách backup/retention.
- Owner, môi trường và ứng dụng sử dụng.
- Công cụ hoặc state hiện đang quản lý tài nguyên.

Có thể dùng API, CLI chỉ đọc, inventory service, console hoặc báo cáo từ nền tảng. Ưu tiên ID ổn định thay vì tên có thể trùng hoặc thay đổi.

### 2.2. Xác định ranh giới import

Không nhất thiết phải import mọi tài nguyên nhìn thấy trong account. Chọn phạm vi có quan hệ vận hành rõ ràng và có owner chịu trách nhiệm.

Ví dụ, khi nhận quản lý một ứng dụng, phạm vi có thể gồm:

- Virtual network và subnet chuyên dụng.
- Security group hoặc firewall rule thuộc ứng dụng.
- Instance hoặc nhóm compute.
- Load balancer và target group.
- DNS record do nhóm ứng dụng sở hữu.
- Storage hoặc database được ứng dụng sử dụng.

Những tài nguyên dùng chung như network lõi, IAM role tổ chức hoặc DNS zone toàn công ty có thể thuộc state và quy trình khác. Cần xác định ranh giới trước để tránh import vượt phạm vi.

### 2.3. Phát hiện dependency

Tài nguyên có thể phụ thuộc vào tài nguyên khác nhưng không phải dependency nào cũng được provider biểu diễn trực tiếp trong state. Lập sơ đồ quan hệ giúp xác định thứ tự nhận quản lý và những tham chiếu cần khai báo.

Ví dụ:

~~~mermaid
flowchart TD
    A["Virtual network có sẵn"] --> B["Subnet có sẵn"]
    B --> C["Security group"]
    B --> D["Instance"]
    C --> D
    D --> E["Target group"]
    E --> F["Load balancer"]
    F --> G["DNS record"]
~~~

Trong sơ đồ, nhóm cần biết mỗi resource thuộc cùng một phạm vi quản lý hay do một module/state khác sở hữu. Dependency thực tế cần được phản ánh bằng tham chiếu trong cấu hình hoặc cơ chế kết nối phù hợp.

## 3. Chuẩn bị state và môi trường trước khi import

Import thay đổi state, vì vậy phải xác minh đúng backend và ngăn thao tác đồng thời.

### 3.1. Xác minh backend và workspace

Trước khi chạy lệnh:

- Xác nhận backend đúng môi trường và đúng state key.
- Xác nhận workspace đang chọn.
- Xác nhận provider dùng đúng account, project và region.
- Kiểm tra danh tính có quyền đọc tài nguyên và ghi state.
- Kiểm tra không có pipeline khác đang apply cùng state.

Một lần import vào nhầm workspace có thể khiến resource được quản lý ở sai môi trường hoặc tạo xung đột với state khác.

### 3.2. Sao lưu và bảo vệ state

State có thể chứa ID, cấu hình và giá trị nhạy cảm. Trước thao tác import có ảnh hưởng lớn, cần bảo đảm backend có cơ chế versioning/backup phù hợp hoặc lưu bản sao theo quy trình được kiểm soát.

Có thể đọc bản state hiện tại bằng:

~~~bash
terraform state pull
~~~

Đầu ra có thể chứa secret. Không in hoặc lưu state trong artifact công khai. Dùng quyền truy cập hạn chế, mã hóa và thời hạn lưu phù hợp.

### 3.3. Giữ state lock

Backend có hỗ trợ locking sẽ giúp ngăn nhiều tiến trình cùng ghi state. Không bỏ qua lock hoặc force-unlock khi chưa xác minh tiến trình đang giữ lock đã dừng.

Nếu import được thực hiện trong lúc một pipeline khác apply, state có thể bị cập nhật theo thứ tự khó dự đoán. Cần điều phối cửa sổ thay đổi và bảo đảm chỉ một tiến trình có quyền ghi state tại một thời điểm.

## 4. Chuẩn bị resource block trước khi import

Địa chỉ đích của import phải tồn tại trong cấu hình Terraform. Resource block cần có đúng provider type và địa chỉ mà nhóm dự định sử dụng lâu dài.

Ví dụ:

~~~hcl
resource "example_instance" "legacy_api" {
  name = "legacy-api-prod"
}
~~~

Tên resource trong Terraform (legacy_api) là địa chỉ logic trong mã; name là thuộc tính của tài nguyên từ xa. Hai tên này có thể khác nhau.

### 4.1. Chọn địa chỉ resource ổn định

Nên dùng tên mô tả vai trò và môi trường, tránh tên tạm hoặc phụ thuộc vào thứ tự phát hiện tài nguyên.

Ví dụ:

- example_instance.api_prod
- example_bucket.audit_archive
- example_network.shared_services

Với resource nằm trong module, địa chỉ có thể gồm module path. Với resource dùng for_each hoặc count, địa chỉ còn chứa key hoặc index. Cần xác định địa chỉ chính xác trước khi import.

### 4.2. Khai báo cấu hình ban đầu vừa đủ

Resource block cần có các thuộc tính bắt buộc theo schema provider. Không nên đoán hàng loạt thuộc tính tùy chọn rồi apply ngay. Có thể bắt đầu với cấu hình tối thiểu hợp lệ, import resource, sau đó dùng state và tài liệu provider để hoàn thiện.

Ví dụ:

~~~hcl
resource "example_bucket" "assets" {
  name = "team-assets"
}
~~~

Sau import, provider có thể đọc thêm các thuộc tính như versioning, encryption, lifecycle policy hoặc public access. Nhóm cần quyết định thuộc tính nào phải khai báo tường minh trong mã để duy trì trạng thái mong muốn.

### 4.3. Kiểm tra provider schema và phiên bản

Resource type và import ID phụ thuộc provider. Trước khi import:

- Pin phiên bản provider phù hợp.
- Đọc tài liệu import của resource type.
- Kiểm tra thuộc tính bắt buộc và thuộc tính computed.
- Xác định ID format, có thể là một ID đơn hoặc tổ hợp nhiều thành phần.
- Kiểm tra resource có hỗ trợ import hay không.

Không giả định mọi resource đều import bằng tên hoặc ID giống nhau. Một số provider yêu cầu ARN, URL, path, project/name, hoặc chuỗi ghép nhiều ID.

## 5. Import bằng lệnh terraform import

Lệnh CLI terraform import nhận một địa chỉ resource trong cấu hình và ID của tài nguyên hiện có.

Ví dụ:

~~~bash
terraform import example_instance.legacy_api i-0123456789abcdef0
~~~

Lệnh này yêu cầu provider đọc tài nguyên có ID đã chỉ định và thêm ánh xạ vào state tại địa chỉ example_instance.legacy_api. Nó không tạo instance mới.

### 5.1. Import vào resource nằm trong module

Nếu resource được khai báo trong module, cần dùng địa chỉ đầy đủ:

~~~bash
terraform import module.application.example_instance.api i-0123456789abcdef0
~~~

Địa chỉ thực tế phải khớp chính xác với cấu trúc module. Nếu resource nằm trong module được gọi nhiều lần bằng for_each, địa chỉ còn cần key tương ứng.

Ví dụ địa chỉ có key:

~~~bash
terraform import 'module.application["prod"].example_instance.api' i-0123456789abcdef0
~~~

Khi chạy trên shell, cần quote địa chỉ có dấu ngoặc hoặc ký tự đặc biệt theo quy tắc của shell đang dùng. Sai địa chỉ có thể khiến import thất bại hoặc nhắm tới một instance address khác.

### 5.2. Import với count hoặc for_each

Nếu resource dùng count, địa chỉ có dạng example_instance.app[0]. Nếu dùng for_each, địa chỉ có key như example_instance.app["api"].

Ví dụ:

~~~bash
terraform import 'example_instance.app["api"]' i-0123456789abcdef0
~~~

Key phải khớp cấu hình. Trước khi import nhiều phần tử, nên xác định mapping giữa ID từ nền tảng và key logic trong mã.

### 5.3. Import CLI không tự viết đầy đủ cấu hình

Lệnh CLI import cập nhật state. Nó không tự tạo resource block đầy đủ hoặc quyết định trạng thái mong muốn. Sau import, nếu cấu hình thiếu hoặc khác thực tế, plan có thể đề xuất thay đổi.

Một số phiên bản Terraform có hỗ trợ sinh cấu hình trong các tình huống cụ thể, nhưng kết quả cần được review và chuẩn hóa. Không xem cấu hình sinh tự động là mã production hoàn chỉnh.

## 6. Import bằng import block trong cấu hình

Terraform hỗ trợ import block để mô tả việc nhận quản lý tài nguyên ngay trong mã. Cách này cho phép review thao tác import cùng với những thay đổi cấu hình khác trong plan.

Ví dụ:

~~~hcl
import {
  to = example_instance.legacy_api
  id = "i-0123456789abcdef0"
}

resource "example_instance" "legacy_api" {
  name = "legacy-api-prod"
}
~~~

Sau đó chạy:

~~~bash
terraform plan
~~~

Plan sẽ hiển thị thao tác import dự kiến cùng các thay đổi liên quan. Khi đã review và chấp thuận:

~~~bash
terraform apply
~~~

Apply thực hiện việc import vào state và những thay đổi khác trong plan nếu có. Vì vậy, cần đọc kỹ plan để xác nhận thao tác import không đi kèm update, replace hoặc destroy ngoài dự kiến.

### 6.1. Ưu điểm của import block

- Thao tác import được thể hiện trong mã và có thể review qua pull request.
- Có thể kết hợp import với cấu hình resource.
- Hỗ trợ quản lý import theo quy trình CI/CD và approval.
- Có thể dùng for_each trong những trường hợp phù hợp để khai báo nhiều import.
- Có thể xóa import block khỏi cấu hình sau khi quá trình nhận quản lý đã hoàn tất, trong khi resource block tiếp tục quản lý tài nguyên.

### 6.2. Khi nào chọn CLI import hoặc import block?

| Tiêu chí | CLI import | Import block |
| --- | --- | --- |
| Cách thực hiện | Lệnh trực tiếp cập nhật state | Khai báo trong cấu hình, plan rồi apply |
| Review trước khi ghi state | Cần quy trình review lệnh và state riêng | Có thể review thao tác trong plan |
| Tự động hóa nhiều resource | Cần script hoặc điều phối lệnh | Có thể dùng cấu trúc cấu hình và for_each khi phù hợp |
| Truy vết thay đổi | Log lệnh và audit state | Có thể review qua version control |
| Phù hợp | Import đơn lẻ hoặc thao tác vận hành có kiểm soát | Quy trình nhận quản lý lặp lại, có review và CI |

Lựa chọn phụ thuộc phiên bản Terraform, provider, quy mô và quy trình kiểm soát thay đổi của tổ chức.

## 7. Hoàn thiện cấu hình sau import

Sau import, state đã có ánh xạ nhưng cấu hình có thể chưa phản ánh đầy đủ thuộc tính hiện tại hoặc trạng thái mong muốn.

### 7.1. Đọc lại resource trong state

~~~bash
terraform state list
terraform state show example_instance.legacy_api
~~~

Xác nhận địa chỉ resource ánh xạ đúng ID. Đối chiếu thuộc tính quan trọng như region, size, subnet, tag, encryption và policy.

### 7.2. Chạy plan và phân tích drift

~~~bash
terraform plan
~~~

Plan giúp xác định:

- Resource đã được import đúng chưa.
- Thuộc tính nào đang thiếu trong cấu hình.
- Thuộc tính nào được provider tính toán hoặc tự chuẩn hóa.
- Có update tại chỗ nào được đề xuất không.
- Có thao tác replace hoặc destroy không.
- Có dependency nào chưa được khai báo không.

Không apply chỉ để làm cho plan hết diff. Trước tiên phải quyết định cấu hình nào là trạng thái mong muốn và hiểu tác động của từng thay đổi.

### 7.3. Phân biệt computed, optional và required

Provider schema thường phân biệt:

- **Required:** người dùng phải khai báo giá trị.
- **Optional:** người dùng có thể khai báo hoặc để provider áp dụng mặc định.
- **Computed:** provider đọc giá trị từ nền tảng, người dùng không trực tiếp đặt theo cách thông thường.

Một thuộc tính computed có thể xuất hiện trong state nhưng không cần khai báo trong mã. Một thuộc tính optional có default có thể tạo diff nếu API trả về cách biểu diễn khác. Cần đọc schema và tài liệu provider trước khi thêm hoặc bỏ thuộc tính.

### 7.4. Khai báo trạng thái mong muốn một cách tường minh

Với thuộc tính quan trọng về bảo mật, dữ liệu và chi phí, nên cân nhắc khai báo rõ thay vì dựa vào default không ổn định.

Ví dụ, nếu bucket phải bật versioning và encryption, cấu hình nên mô tả rõ các thuộc tính này theo schema provider. Sau đó plan cần cho thấy không có thay đổi ngoài ý muốn.

## 8. Xử lý drift phát hiện sau import

Tài nguyên hiện hữu có thể đã tích lũy thay đổi thủ công trong nhiều năm. Import ghi nhận trạng thái provider đọc được, nhưng không tự quyết định thay đổi nào được giữ.

Có ba hướng:

1. **Chấp nhận trạng thái hiện tại:** cập nhật cấu hình để phản ánh thuộc tính đã được phê duyệt.
2. **Khôi phục trạng thái mong muốn:** giữ cấu hình theo chuẩn và apply thay đổi sau khi review.
3. **Phân chia quyền sở hữu:** để một số thuộc tính cho controller hoặc hệ thống khác quản lý, đồng thời ghi rõ ranh giới và dùng cơ chế phù hợp như ignore_changes khi có lý do.

Không dùng ignore_changes để che mọi diff sau import. Nếu thuộc tính ảnh hưởng bảo mật hoặc dữ liệu, cần xác định owner và tiêu chí kiểm soát rõ ràng.

### 8.1. Tránh thay thế tài nguyên ngoài dự kiến

Plan sau import có thể đề xuất replace nếu một thuộc tính bất biến không khớp cấu hình. Thay thế một database, bucket hoặc load balancer đang vận hành có thể gây downtime hoặc mất dữ liệu.

Trước khi apply:

- Đọc lý do replace.
- Kiểm tra provider đánh dấu thuộc tính nào yêu cầu replacement.
- Xác nhận cấu hình mong muốn và trạng thái thực tế.
- Đánh giá backup, migration, endpoint và dependency.
- Dùng môi trường thử nghiệm hoặc plan review bổ sung nếu rủi ro cao.

Nếu mục tiêu chỉ là nhận quản lý tài nguyên hiện hữu, không nên vô tình thay thế nó trong lần apply đầu tiên sau import.

## 9. Import nhiều tài nguyên có kiểm soát

Khi nhận quản lý một hệ thống lớn, số lượng tài nguyên có thể lên tới hàng trăm hoặc hàng nghìn. Import hàng loạt cần mapping rõ giữa resource address và remote ID.

### 9.1. Tạo bảng mapping

| Resource address | Remote ID | Môi trường | Owner | Trạng thái |
| --- | --- | --- | --- | --- |
| example_network.main | net-001 | production | Network team | Đã xác minh |
| example_subnet.private["a"] | subnet-101 | production | Platform team | Đã xác minh |
| example_instance.api | i-0123 | production | API team | Chờ kiểm tra |
| example_bucket.logs | bucket-logs-prod | production | Security team | Đã xác minh |

Bảng này là ví dụ minh họa. Trong thực tế, mapping cần lưu ở nơi được kiểm soát, không chứa credential và phải liên kết với owner cùng phạm vi state.

### 9.2. Nhập theo nhóm dependency

Một thứ tự có thể phù hợp:

1. Tài nguyên nền như network, subnet và route.
2. Security group, firewall và IAM policy.
3. Compute, database và storage.
4. Load balancer, target group và DNS.
5. Monitoring, backup và tài nguyên phụ trợ.

Thứ tự thực tế phụ thuộc dependency và module. Import không nhất thiết phải theo đúng thứ tự tạo ban đầu, nhưng cấu hình cuối cùng cần tham chiếu được các resource và không tạo xung đột địa chỉ.

### 9.3. Chia lô và xác minh sau mỗi lô

Không nên import toàn bộ môi trường bằng một script lớn mà không có checkpoint. Chia theo module, nhóm chức năng hoặc owner:

- Import một lô nhỏ.
- Đọc lại state và xác minh ID.
- Chạy plan để kiểm tra diff.
- Lưu bằng chứng và cập nhật mapping.
- Chỉ tiếp tục lô sau khi kết quả đã rõ.

Nếu một lô lỗi, dừng ở lô đó và điều tra. Không tiếp tục import hàng loạt khi state hoặc mapping đang không chắc chắn.

### 9.4. Dùng for_each khi key ổn định

Import block có thể dùng for_each trong trường hợp phù hợp để nhận nhiều resource theo map ID:

~~~hcl
locals {
  existing_instances = {
    api    = "i-0123"
    worker = "i-0456"
  }
}

resource "example_instance" "existing" {
  for_each = local.existing_instances
  name     = each.key
}

import {
  for_each = local.existing_instances
  to       = example_instance.existing[each.key]
  id       = each.value
}
~~~

Đây là ví dụ khái niệm; resource arguments và import ID phải theo provider thực tế. Key cần ổn định và duy nhất. Không dùng index phụ thuộc thứ tự danh sách API nếu thứ tự đó có thể thay đổi.

## 10. Trường hợp import không đơn giản

Không phải tài nguyên nào cũng có thể import theo cùng cách. Một số trường hợp cần xử lý riêng.

### 10.1. Resource type không hỗ trợ import

Nếu provider không hỗ trợ import cho resource type, không thể dùng lệnh import thông thường để nhận quản lý. Có thể cần:

- Dùng data source nếu chỉ cần đọc và tham chiếu tài nguyên.
- Chọn resource type hoặc provider khác có hỗ trợ phù hợp.
- Viết provider/custom integration nếu tổ chức có khả năng duy trì.
- Tiếp tục quản lý bằng công cụ hiện tại và xác định ranh giới phối hợp.

Không tạo một resource block rồi giả định Terraform có thể tự nhận diện tài nguyên chỉ vì tên trùng.

### 10.2. Tài nguyên được tạo bởi module khác hoặc workspace khác

Nếu một tài nguyên đã được quản lý trong state khác, cần quyết định có chuyển quyền quản lý hay không. Chuyển giao thường gồm:

1. Dừng pipeline của state cũ.
2. Sao lưu state liên quan.
3. Xác định địa chỉ và ID chính xác.
4. Chọn quy trình chuyển state hoặc bỏ quản lý có kiểm soát.
5. Import vào state mới nếu cần.
6. Xác minh state cũ không còn quản lý cùng resource.
7. Chạy plan ở cả hai phạm vi để xác nhận không có thao tác phá hủy ngoài dự kiến.

Không để hai state cùng apply lên một resource nếu không có cơ chế phối hợp rõ ràng.

### 10.3. Tài nguyên có nhiều ID hoặc composite ID

Một số provider yêu cầu import ID gồm nhiều phần, ví dụ project, region và tên resource ghép lại. Định dạng chính xác cần lấy từ tài liệu import của resource type và phiên bản provider đang dùng.

Không tự suy ra composite ID từ tên hiển thị. Sai định dạng có thể làm import thất bại hoặc trỏ tới đối tượng khác.

### 10.4. Tài nguyên có dữ liệu nhạy cảm

Database, secret store, key management service hoặc storage có thể chứa dữ liệu nhạy cảm. Import chỉ nhận quản lý resource, không thay thế kiểm tra backup, encryption, access policy và retention.

Trước khi đưa vào state, cần hiểu provider lưu thuộc tính nào và giá trị nào có thể xuất hiện trong state. Bảo vệ backend, log và plan theo mức độ nhạy cảm của dữ liệu.

## 11. Import và data source: chọn đúng mô hình

Nếu nhóm chỉ cần tham chiếu một tài nguyên do nhóm khác quản lý, không nhất thiết phải import nó thành resource.

| Mục tiêu | Mô hình phù hợp |
| --- | --- |
| Nhóm chịu trách nhiệm quản lý vòng đời tài nguyên | Resource block và import vào state |
| Chỉ cần đọc thuộc tính để tạo tài nguyên phụ thuộc | Data source |
| Tài nguyên do state/module khác sở hữu | Output hoặc giao diện chia sẻ có kiểm soát |
| Chỉ cần tra cứu thông tin nền tảng | API hoặc inventory service |

Ví dụ, nhóm ứng dụng có thể cần ID của một virtual network dùng chung. Nếu network thuộc sở hữu của platform team, dùng data source hoặc output từ module/state được chia sẻ sẽ phù hợp hơn việc import network vào state của ứng dụng.

Import chỉ nên thực hiện khi nhóm thực sự nhận trách nhiệm quản lý tài nguyên và có quyền thay đổi vòng đời của nó.

## 12. Quy trình import tài nguyên hiện hữu từ đầu đến cuối

Một quy trình có thể chia thành các giai đoạn:

~~~mermaid
flowchart TD
    A["Chọn tài nguyên hiện hữu"] --> B["Inventory và xác minh owner/ID"]
    B --> C["Xác định state và ranh giới quản lý"]
    C --> D["Sao lưu state, khóa thay đổi cạnh tranh"]
    D --> E["Viết resource block và dependency"]
    E --> F["Import bằng CLI hoặc import block"]
    F --> G["Đọc lại state và xác minh ID"]
    G --> H["Hoàn thiện cấu hình"]
    H --> I["Tạo plan và review drift"]
    I --> J{"Plan an toàn và đúng mục tiêu?"}
    J -->|Không| K["Điều chỉnh cấu hình hoặc dừng"]
    K --> H
    J -->|Có| L["Apply nếu có thay đổi được duyệt"]
    L --> M["Xác minh resource và lần plan tiếp theo"]
~~~

Các bước chi tiết:

1. **Inventory:** liệt kê tài nguyên, ID, region, owner, dependency và công cụ đang quản lý.
2. **Xác định phạm vi:** quyết định tài nguyên nào thuộc state/module mới và tài nguyên nào chỉ cần tham chiếu.
3. **Kiểm tra quyền:** xác nhận quyền đọc tài nguyên, ghi state và trách nhiệm vận hành.
4. **Chuẩn bị state:** xác minh backend/workspace, backup và state lock.
5. **Viết cấu hình:** khai báo resource address ổn định, provider và dependency.
6. **Import:** dùng CLI hoặc import block theo định dạng ID của provider.
7. **Xác minh:** đọc state và đối chiếu ID, thuộc tính với nền tảng.
8. **Hoàn thiện mã:** khai báo trạng thái mong muốn, validation, tag và policy.
9. **Plan:** phân tích update, replace, destroy và drift.
10. **Review:** owner và reviewer chấp thuận các thay đổi có tác động.
11. **Apply:** chỉ áp dụng plan đã được phê duyệt.
12. **Theo dõi:** kiểm tra tài nguyên, dịch vụ và plan sau triển khai.

## 13. Ví dụ: nhận quản lý một máy chủ production

Giả sử một máy chủ API đã được tạo thủ công từ trước. Nhóm muốn đưa nó vào Terraform mà không tạo máy chủ mới.

**Khảo sát:** dùng API nền tảng để xác định instance ID, region, subnet, image, loại máy, security group, IAM role và tag. Kiểm tra máy chủ có đang được state khác quản lý không.

**Chuẩn bị:** xác nhận backend production, workspace và quyền ghi state. Sao lưu state theo quy trình. Tạm dừng pipeline khác có thể thay đổi cùng resource.

**Khai báo:** tạo resource block với địa chỉ ổn định:

~~~hcl
resource "example_instance" "api_prod" {
  name = "api-prod-01"
}
~~~

**Import:** chạy lệnh theo ID provider:

~~~bash
terraform import example_instance.api_prod i-0123456789abcdef0
~~~

**Xác minh:** đọc state để xác nhận địa chỉ example_instance.api_prod ánh xạ tới đúng ID. Đối chiếu region, subnet và thuộc tính quan trọng với API.

**Hoàn thiện cấu hình:** thêm các thuộc tính cần quản lý như instance type, image, network, security group, tag và monitoring theo schema provider. Chạy plan để xem thay đổi nào được đề xuất.

**Review:** nếu plan đề xuất thay thế máy chủ production, dừng và điều tra lý do. Không apply cho tới khi hiểu rõ tác động, dependency, backup và phương án cutover.

**Hoàn tất:** khi cấu hình khớp trạng thái mong muốn, plan tiếp theo nên không còn thay đổi ngoài dự kiến. Nhóm ghi nhận owner và quy trình vận hành trong hệ thống quản lý thay đổi.

## 14. Những sai lầm thường gặp khi import

- Import tài nguyên theo tên mà chưa xác minh ID và account.
- Import vào nhầm workspace hoặc state key.
- Import tài nguyên đang được state khác quản lý.
- Nghĩ rằng import tự sinh đầy đủ cấu hình mong muốn.
- Apply ngay sau import mà không đọc plan.
- Bỏ qua thao tác replace hoặc destroy trong plan.
- Import cả tài nguyên dùng chung dù nhóm không sở hữu vòng đời.
- Dùng sai định dạng ID hoặc địa chỉ resource.
- Import hàng loạt mà không có mapping và checkpoint.
- Dùng ignore_changes để che mọi diff.
- Không bảo vệ state, plan và log có dữ liệu nhạy cảm.
- Không dừng pipeline khác đang thay đổi cùng tài nguyên.

## 15. Checklist trước và sau khi import

**Trước import**

- Tài nguyên có tồn tại và đã được xác minh bằng ID chưa?
- Đúng account, project, region và môi trường chưa?
- Owner và quyền quản lý vòng đời đã được thống nhất chưa?
- Tài nguyên có đang được state hoặc công cụ khác quản lý không?
- Đã xác định resource address và provider type chưa?
- Provider version và import ID format đã được xác minh chưa?
- Backend, workspace và state lock đã đúng chưa?
- State đã được backup và bảo vệ chưa?
- Dependency và phạm vi import đã được xác định chưa?

**Sau import**

- State đã có đúng resource address và remote ID chưa?
- Các thuộc tính quan trọng có khớp với API không?
- Cấu hình đã mô tả đúng trạng thái mong muốn chưa?
- Plan có đề xuất replace hoặc destroy ngoài dự kiến không?
- Drift đã được phân loại và có owner xử lý chưa?
- Các resource dùng chung có được tham chiếu qua đúng giao diện không?
- Plan đã được review trước khi apply chưa?
- Lần plan tiếp theo có ổn định không?
- Backend, state, log và artifact có được bảo vệ không?
- Trách nhiệm vận hành và thay đổi đã được ghi nhận chưa?

## Kết luận

Nhập tài nguyên có sẵn vào Terraform là quá trình liên kết một đối tượng đang tồn tại trên nền tảng với địa chỉ resource trong state. Trước khi import, cần khảo sát inventory, xác minh ID và owner, xác định ranh giới quản lý, kiểm tra dependency, backend và quyền truy cập. Có thể dùng lệnh terraform import hoặc import block để thực hiện việc nhận quản lý.

Sau import, nhóm phải đọc lại state, hoàn thiện resource block và chạy plan để phát hiện drift. Import không tự sửa hạ tầng, không tự sinh đầy đủ cấu hình và không chuyển quyền sở hữu vận hành. Chỉ apply khi hiểu rõ các thay đổi được đề xuất, đặc biệt là thao tác replace hoặc destroy trên tài nguyên production. Khi mã, state và hạ tầng đã được đối chiếu, nhóm có thể tiếp tục quản lý tài nguyên hiện hữu bằng quy trình IaC có review, truy vết và kiểm soát vòng đời.
