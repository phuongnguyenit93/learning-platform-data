# Tách hoặc hợp nhất state có khóa, sao lưu và kiểm chứng từng bước

## 1. Vì sao cần tách hoặc hợp nhất Terraform state?

Terraform state ghi nhận các đối tượng hạ tầng mà một root module quản lý. Khi hệ thống phát triển, ranh giới state ban đầu có thể không còn phù hợp với cách tổ chức nhóm, quyền truy cập, nhịp triển khai hoặc vòng đời tài nguyên.

**Tách state (state split)** là chuyển một phần resource từ một state hiện tại sang state khác để tạo ranh giới quản lý độc lập.

**Hợp nhất state (state merge)** là chuyển resource từ nhiều state về một state chung khi các thành phần cần được quản lý cùng nhau.

Các lý do thường gặp:

- Tách môi trường production khỏi development để giới hạn quyền và blast radius.
- Tách nền tảng mạng khỏi workload để hai nhóm có thể triển khai theo lịch riêng.
- Chuyển resource sang root module mới sau khi tái cấu trúc repository.
- Hợp nhất các state nhỏ đang tạo nhiều bước phối hợp và phụ thuộc vận hành.
- Chuyển ownership từ một nhóm sang nhóm khác.
- Điều chỉnh ranh giới state theo yêu cầu bảo mật, compliance hoặc quy trình phê duyệt.

Tách hoặc hợp nhất state là thao tác thay đổi quan hệ giữa resource address và state. Nó không mặc nhiên tạo, cập nhật hay xóa tài nguyên trên cloud. Nếu làm sai, Terraform có thể nghĩ resource đã biến mất khỏi state cũ và cần tạo lại ở state mới, hoặc có thể đề xuất xóa resource thật khi cấu hình và state không còn khớp.

Vì vậy, mỗi lần thay đổi state boundary cần có kế hoạch, khóa thao tác đồng thời, backup, kiểm tra địa chỉ, xác minh mapping và full plan trước khi tiếp tục triển khai.

## 2. Phân biệt thay đổi cấu hình với thay đổi state boundary

Có ba việc khác nhau thường xảy ra cùng lúc khi refactor:

| Việc | Thay đổi | Ví dụ |
|---|---|---|
| Refactor cấu hình | Cách tổ chức HCL và module | Chuyển resource từ root module vào child module |
| Di chuyển địa chỉ | Resource address trong cùng state thay đổi | `aws_instance.app` thành `module.application.aws_instance.app` |
| Tách/hợp nhất state | Resource được chuyển giữa hai state độc lập | Chuyển VPC từ state workload sang state network |

Một thay đổi địa chỉ trong cùng state có thể được khai báo bằng `moved` block hoặc thực hiện bằng `terraform state mv`. Nhưng khi resource cần chuyển sang một state khác, việc chỉ đổi địa chỉ trong HCL là chưa đủ. Phải chuyển mapping state theo quy trình phù hợp.

Không nên nhầm `moved` block với cơ chế tách state. Moved block giúp Terraform hiểu địa chỉ cũ và mới trong cùng state lineage. Nó không tự chuyển resource sang một backend hoặc workspace độc lập khác.

## 3. Chọn ranh giới state trước khi thao tác

Không nên tách state chỉ vì một file HCL quá dài hoặc hợp nhất chỉ vì số state đang nhiều. Ranh giới state nên phản ánh quyền sở hữu và vòng đời vận hành.

Một số tiêu chí:

- **Ownership:** nhóm nào chịu trách nhiệm thay đổi và xử lý sự cố?
- **Lifecycle:** các resource có thường được tạo, nâng cấp và xóa cùng nhau không?
- **Deployment cadence:** chúng có cần triển khai theo lịch độc lập không?
- **Security boundary:** có yêu cầu quyền truy cập khác nhau không?
- **Blast radius:** lỗi hoặc thao tác nhầm có thể ảnh hưởng đến phạm vi nào?
- **Dependency:** các state có cần đọc output của nhau không, và quan hệ có tạo vòng phụ thuộc không?
- **Recovery:** nhóm có thể khôi phục từng phần độc lập không?

Ví dụ, VPC dùng chung cho nhiều workload có thể thuộc state nền tảng mạng. Các ứng dụng tiêu thụ VPC ID và subnet IDs qua output hoặc một cơ chế chia sẻ dữ liệu. Điều này tạo ranh giới ownership rõ ràng, nhưng pipeline phải đảm bảo network được triển khai trước workload.

Ngược lại, các resource có vòng đời gắn chặt, luôn được thay đổi cùng nhau và do cùng một nhóm sở hữu có thể phù hợp ở cùng state.

## 4. Tách state làm thay đổi dependency graph như thế nào?

Terraform xây dựng dependency graph trong phạm vi một lần chạy/root module. Khi tách resource sang state khác, graph không còn là một graph thống nhất giữa hai lần chạy.

Ví dụ ban đầu:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnet"]
    SUBNET --> APP["Application instance"]
    APP --> DNS["DNS record"]
~~~

Sau khi tách network state khỏi application state:

~~~mermaid
flowchart TD
    subgraph Network state
      VPC["VPC"] --> SUBNET["Subnet"]
      OUT["Outputs: VPC ID, subnet IDs"]
    end
    subgraph Application state
      IN["Inputs: VPC ID, subnet IDs"] --> APP["Application instance"]
      APP --> DNS["DNS record"]
    end
    OUT -. "pipeline / remote state / catalog" .-> IN
~~~

Các dependency trước đây được biểu diễn bằng tham chiếu resource trong cùng graph có thể trở thành giao diện giữa hai state. Cần thiết kế rõ dữ liệu chia sẻ, thứ tự triển khai và cách xử lý khi output thay đổi.

Có thể dùng output của state nền tảng, data source, remote state hoặc một catalog/service discovery phù hợp. Chỉ chia sẻ các giá trị cần thiết; không dùng remote state như một kênh truyền secret tùy tiện.

Khi state độc lập, Terraform không tự đảm bảo state A apply xong trước state B. Pipeline hoặc quy trình vận hành phải điều phối thứ tự đó.

## 5. Những điều phải chuẩn bị trước khi tách hoặc hợp nhất

Trước khi thay đổi, cần lập một bảng chuyển giao cho từng resource:

| Thông tin | Nội dung cần xác định |
|---|---|
| Source state | Backend, workspace và state key hiện tại |
| Destination state | Backend, workspace và state key mới |
| Source address | Resource address hiện có |
| Destination address | Resource address sau chuyển |
| Remote identity | ID thực tế của resource |
| Configuration owner | Root module nào sẽ chứa resource block |
| Provider | Provider source, alias, account/project/region |
| Dependencies | Resource/output cần thiết ở hai phía |
| Lifecycle | Quy tắc delete, replace, prevent_destroy và retention |
| Reviewer | Người phê duyệt thay đổi state |

Cũng cần xác định:

- Tất cả root module và workspace có liên quan.
- Các pipeline plan/apply đang hoạt động.
- Ai có quyền ghi state nguồn và đích.
- Cơ chế locking của từng backend.
- Quy trình backup và restore.
- Cách kiểm tra sau cutover.
- Kế hoạch rollback nếu mapping hoặc plan không đúng.

Không bắt đầu bằng lệnh state khi chưa biết resource nào sẽ chuyển và ai sẽ quản lý nó sau thay đổi.

## 6. Khóa state và đóng băng các pipeline

State locking giúp ngăn các thao tác Terraform đồng thời ghi vào cùng một state khi backend hỗ trợ locking. Tuy nhiên, việc tách hoặc hợp nhất liên quan đến ít nhất hai state. Locking của một state không tạo ra khóa nguyên tử cho cả hai state.

Một lệnh Terraform thường lấy lock trong thời gian thực hiện rồi nhả lock khi kết thúc. Không thể dựa vào việc một lệnh vừa hoàn tất để giả định state còn bị khóa cho bước tiếp theo.

Vì vậy, cần kết hợp:

1. **Maintenance window hoặc freeze:** tạm dừng các pipeline plan/apply tự động và yêu cầu người dùng không thao tác hai state.
2. **Backend locking:** giữ cơ chế lock mặc định cho từng lệnh thao tác state.
3. **Orchestration lock:** nếu nền tảng CI/CD hỗ trợ, khóa job hoặc environment để ngăn hai quy trình migration chạy cùng lúc.
4. **Xác nhận owner:** thông báo cho các nhóm tiêu thụ và người có quyền ghi state.
5. **Kiểm soát resume:** chỉ mở lại pipeline sau khi cả source và destination đã được xác minh.

Không tắt locking bằng `-lock=false` để làm thao tác nhanh hơn. Có thể dùng `-lock-timeout` để chờ lock trong khoảng thời gian xác định:

~~~bash
terraform plan -lock-timeout=5m
~~~

Tùy lệnh và phiên bản, các tùy chọn locking được hỗ trợ có thể khác nhau; hãy kiểm tra help của lệnh cụ thể. Nguyên tắc quan trọng là không bỏ qua lock protection trong thao tác ghi state.

## 7. Sao lưu cả source và destination state

Trước khi thay đổi, tạo snapshot của tất cả state liên quan. Với backend hỗ trợ, nên bật versioning hoặc snapshot phía backend để có thêm khả năng phục hồi.

Có thể lấy snapshot hiện tại bằng:

~~~bash
terraform state pull > source-before.tfstate
terraform state pull > destination-before.tfstate
~~~

Hai lệnh phải được chạy trong đúng root module/workspace/backend tương ứng. Không dùng một tên file backup chung cho hai state vì có thể ghi đè snapshot.

State có thể chứa password, token, private key, connection string và thuộc tính nhạy cảm khác. Snapshot cần được lưu ở vị trí bảo vệ, giới hạn quyền truy cập, mã hóa và có thời hạn lưu giữ rõ ràng. Không commit backup state vào Git hoặc đưa vào artifact/log công khai.

Nên ghi lại metadata để nhận diện snapshot:

- Tên root module và workspace.
- Backend và state key.
- Thời điểm tạo.
- State lineage và serial nếu đã kiểm tra.
- Người thực hiện và mục tiêu migration.
- Vị trí backup an toàn.

Backup state không phải backup hạ tầng. Nó chỉ bảo vệ dữ liệu quản lý của Terraform; nếu cloud resource bị xóa hoặc dữ liệu database bị mất, snapshot state không khôi phục được đối tượng đó.

## 8. Hiểu lineage và serial trước khi chuyển state

State có metadata giúp Terraform bảo vệ tính nhất quán:

- **Lineage:** định danh của một dòng state.
- **Serial:** số thứ tự của snapshot trong dòng state đó.

Khi ghi state, Terraform có thể từ chối một snapshot có lineage không phù hợp hoặc serial cũ để tránh ghi đè dữ liệu mới hơn.

Khi tách/hợp nhất, cần giữ lại backup và hiểu rõ state nguồn/đích. Không tự chỉnh `lineage`, `serial` hoặc các trường JSON khác để ép thao tác thành công.

`terraform state push` có các kiểm tra an toàn khi ghi state, nhưng không phải công cụ merge hai state tùy ý. Tùy chọn force có thể bỏ qua một số bảo vệ và gây mất mapping nếu dùng sai. Không dùng `terraform state push -force` như bước mặc định của quy trình split/merge.

Nếu cần phục hồi state, dùng quy trình restore của backend hoặc quy trình state được tổ chức phê duyệt, xác minh lineage/serial và đảm bảo không có thao tác ghi đồng thời.

## 9. Tách hoặc hợp nhất state local bằng terraform state mv

Với local state file, `terraform state mv` hỗ trợ di chuyển resource giữa hai state file bằng tùy chọn `-state` và `-state-out`.

Ví dụ chuyển resource từ `source.tfstate` sang `destination.tfstate`:

~~~bash
terraform state mv \
  -state=source.tfstate \
  -state-out=destination.tfstate \
  'aws_instance.web' \
  'aws_instance.web'
~~~

Địa chỉ nguồn và đích có thể giống nhau vì chúng thuộc hai state file khác nhau. Nếu cần đổi địa chỉ khi chuyển, có thể chỉ định địa chỉ đích mới:

~~~bash
terraform state mv \
  -state=source.tfstate \
  -state-out=destination.tfstate \
  'aws_instance.web' \
  'module.application.aws_instance.web'
~~~

Lệnh trên chuyển mapping state; nó không tạo hoặc xóa EC2 instance. Tuy nhiên, cấu hình source và destination vẫn phải được điều chỉnh để phản ánh ownership mới.

Các tùy chọn file state này dành cho thao tác với local state file. Không giả định có thể dùng cùng cú pháp để ghi trực tiếp vào hai remote backend. Với remote backend, dùng quy trình import/removal có kiểm soát hoặc cơ chế migration được backend và Terraform hỗ trợ.

Trước khi chạy trên state thật:

- Làm việc trên bản sao backup trong môi trường thử nghiệm nếu có thể.
- Xác minh chính xác source và destination file.
- Kiểm tra resource address.
- Đảm bảo destination chưa có mapping xung đột.
- Giữ backup trước và sau lệnh.
- Đọc state sau chuyển và chạy plan với đúng cấu hình.

## 10. Tách state remote bằng import và state rm

Với hai remote backend hoặc hai workspace độc lập, một cách chuyển giao phổ biến là import resource vào destination rồi loại mapping khỏi source bằng `terraform state rm`. Đây là quy trình có nhiều bước và không nguyên tử; cần freeze cả hai state trong toàn bộ cutover.

Ví dụ:

- Source state đang quản lý `aws_instance.web`.
- Destination state sẽ quản lý `module.application.aws_instance.web`.
- Remote object vẫn là EC2 instance `i-0123456789abcdef0`.

Trước cutover, chuẩn bị destination resource configuration và import block:

~~~hcl
import {
  to = module.application.aws_instance.web
  id = "i-0123456789abcdef0"
}
~~~

Quy trình khái niệm:

1. Freeze pipeline và thao tác thủ công trên cả hai workspace.
2. Backup source và destination state.
3. Cập nhật cấu hình destination để mô tả resource cần nhận.
4. Cập nhật cấu hình source để resource không còn được khai báo sau khi chuyển.
5. Chạy plan destination và xác nhận đúng import target.
6. Chỉ apply sau khi review toàn bộ plan; bảo đảm không có update/replace/delete ngoài ý muốn đi kèm import. Nếu có thay đổi khác, tách chúng thành quyết định review riêng trước khi apply.
7. Trong khi vẫn freeze, xác minh destination state có đúng resource address và remote ID.
8. Xóa mapping cũ khỏi source state bằng `terraform state rm`.
9. Chạy full plan cho source và destination.
10. Chỉ resume pipeline khi không còn dual ownership và cả hai plan đều phù hợp.

Lệnh CLI để bỏ mapping khỏi source sau khi destination đã nhận và xác minh resource:

~~~bash
terraform state rm 'aws_instance.web'
~~~

Lệnh này chỉ xóa mapping khỏi state; nó không xóa EC2 instance. Tuy nhiên, nếu resource block vẫn còn trong source configuration, plan tiếp theo có thể đề xuất tạo một instance mới. Vì vậy, phải chuyển hoặc loại resource block khỏi source configuration trong cùng thay đổi refactor.

Trong khoảng ngắn giữa destination import và source state rm, cùng một remote object có thể xuất hiện trong cả hai state. Không chạy plan/apply hoặc cho phép pipeline tự động trong khoảng này. Sau khi source mapping đã được gỡ, xác minh chỉ destination còn quản lý object đó.

## 11. Vì sao không nên dùng state push để hợp nhất tùy tiện?

Một state file không phải tập JSON có thể ghép bằng cách nối các phần tử `resources`. State còn có lineage, serial, provider metadata, instance data và các cấu trúc nội bộ khác.

Nếu lấy state A và state B rồi tự ghép JSON:

- Có thể tạo resource address trùng nhau.
- Có thể làm mất metadata hoặc dependency information.
- Có thể trộn lineage và serial không hợp lệ.
- Có thể tạo mapping trùng cho cùng remote object.
- Có thể khiến Terraform không đọc được state hoặc đề xuất thay đổi nguy hiểm.

`terraform state push` ghi một snapshot state vào backend và có các kiểm tra an toàn. Nó không tự phân tích hai state, giải quyết address collision hay hợp nhất dependency.

Không sửa JSON bằng editor/jq để merge. Hãy dùng `terraform state mv` trong phạm vi local state được hỗ trợ, hoặc quy trình import và state removal cho các backend remote theo kế hoạch đã review.

## 12. Quy trình tách state local: ví dụ từng bước

Giả sử một local state đang quản lý VPC, subnet và EC2. Nhóm muốn tách EC2 sang root module application.

Trạng thái ban đầu:

~~~text
network/
  main.tf
  terraform.tfstate
    aws_vpc.main
    aws_subnet.app
    aws_instance.web
~~~

Sau refactor, mục tiêu:

~~~text
network/
  main.tf
  terraform.tfstate
    aws_vpc.main
    aws_subnet.app

application/
  main.tf
  terraform.tfstate
    aws_instance.web
~~~

Quy trình:

**Bước 1 — Freeze và backup**

- Dừng plan/apply ở cả hai root module.
- Sao lưu state nguồn.
- Chuẩn bị destination state và backup ban đầu (nếu đã tồn tại).
- Xác minh hai file là đúng state.

**Bước 2 — Chuẩn bị HCL**

- Xóa resource block EC2 khỏi source configuration.
- Tạo resource block tương ứng trong destination configuration.
- Truyền VPC/subnet ID qua input hoặc output phù hợp.
- Xác định provider và account/region đúng.

**Bước 3 — Chuyển mapping**

~~~bash
terraform state mv \
  -state=network/terraform.tfstate \
  -state-out=application/terraform.tfstate \
  'aws_instance.web' \
  'aws_instance.web'
~~~

Đây là ví dụ minh họa; đường dẫn state phải được xác định theo cấu trúc local backend thực tế và lệnh cần chạy từ vị trí phù hợp. Không chạy trên file duy nhất mà không có backup.

**Bước 4 — Kiểm tra hai state**

Trong từng root module, dùng:

~~~bash
terraform state list
terraform state show 'aws_instance.web'
~~~

Xác nhận EC2 không còn trong source state và có mặt trong destination state với đúng ID. Xác nhận VPC/subnet vẫn thuộc source state.

**Bước 5 — Plan cả hai phía**

Chạy full plan độc lập trong network và application root module. Source không được đề xuất xóa hoặc tạo lại resource đã chuyển. Destination không được đề xuất tạo EC2 mới nếu mapping đã được chuyển và HCL mô tả đúng trạng thái.

Chỉ resume sau khi cả hai plan được review và dependency giữa hai root module đã được cung cấp đúng.

## 13. Quy trình hợp nhất hai state local

Giả sử state application và state database được hợp nhất vào một root module mới. Trước khi chuyển:

- Kiểm tra address collision.
- Chọn địa chỉ đích cho từng resource.
- Xác định provider alias cần thiết.
- Chuyển HCL vào root module đích.
- Xác định output/data flow trước đây giữa hai root module.

Có thể chuyển từng resource từ state nguồn sang state đích bằng `terraform state mv -state=...` và `-state-out=...` trong phạm vi local state file được hỗ trợ.

Ví dụ:

~~~bash
terraform state mv \
  -state=database/terraform.tfstate \
  -state-out=platform/terraform.tfstate \
  'aws_db_instance.primary' \
  'module.database.aws_db_instance.primary'
~~~

Nếu state đích đã có resource ở địa chỉ đó, lệnh sẽ không thể ghi đè mapping một cách an toàn. Hãy quyết định địa chỉ đích khác hoặc giải quyết xung đột sau khi kiểm tra identity; không xóa mapping đích để làm lệnh chạy qua.

Sau khi chuyển:

1. Kiểm tra từng resource address trong state đích.
2. Xác minh không còn mapping tương ứng trong state nguồn.
3. Kiểm tra provider configuration và alias.
4. Kiểm tra reference giữa các resource.
5. Chạy full plan từ root module đích.
6. Chạy plan cho root module nguồn còn lại nếu có.
7. Review mọi update/replace/delete.
8. Chỉ đóng root module cũ khi đã xác nhận không còn resource do nó quản lý.

Hợp nhất state không có nghĩa phải hợp nhất toàn bộ repository hoặc xóa ngay các root module cũ. Hãy giữ các cấu hình và state cũ cho đến khi migration được xác minh và chính sách lưu trữ cho phép kết thúc.

## 14. Address collision khi hợp nhất

Hai state độc lập có thể cùng chứa một địa chỉ như `aws_security_group.app`, dù chúng quản lý các remote object khác nhau. Khi chuyển vào cùng state, hai resource không thể cùng chiếm một địa chỉ.

Trước merge, tạo mapping:

| Source state | Source address | Destination address | Remote ID |
|---|---|---|---|
| network-dev | `aws_security_group.app` | `module.dev.aws_security_group.app` | `sg-...` |
| network-prod | `aws_security_group.app` | `module.prod.aws_security_group.app` | `sg-...` |

Dùng module path, instance key hoặc tên logic để phân biệt. Địa chỉ đích phải phù hợp với cấu hình HCL và ổn định trong tương lai.

Cũng cần kiểm tra cùng remote ID có xuất hiện trong hai state hay không. Nếu có, cần xác định state nào là owner chính và vì sao mapping bị trùng. Không nhập cùng remote object hai lần vào destination state.

Nếu đổi địa chỉ trong cùng state sau khi hợp nhất, dùng moved block hoặc `terraform state mv` theo quy trình phù hợp để tránh Terraform hiểu nhầm là resource mới.

## 15. Thiết kế giao tiếp giữa các state sau khi tách

Sau khi tách, các root module không chia sẻ dependency graph. Nếu application cần VPC ID từ network state, hãy công bố một giao diện dữ liệu rõ ràng.

Ví dụ network root module:

~~~hcl
output "vpc_id" {
  description = "ID của VPC dùng cho workload"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Subnet IDs dành cho workload"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

Application root module có thể nhận giá trị qua input variable:

~~~hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID do network stack cung cấp"
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Subnet IDs dành cho workload"
}
~~~

Pipeline có thể lấy output từ network deployment rồi truyền vào application deployment. Một số tổ chức dùng `terraform_remote_state` hoặc service catalog để đọc dữ liệu. Khi dùng remote state, cần nhớ quyền đọc state có thể cho phép truy cập nhiều output hơn dự kiến; không lưu secret vào outputs chỉ để truyền giữa state.

Thứ tự triển khai cần được điều phối: network trước application; khi teardown, application thường cần được gỡ trước network. Đây là dependency ở cấp pipeline, không phải dependency graph tự động xuyên state.

## 16. Tách state và quyền truy cập

Một lợi ích của split có thể là phân quyền độc lập. Ví dụ, nhóm network có quyền ghi network state và quản lý VPC; nhóm application chỉ được đọc network outputs và ghi application state.

Cần thiết kế cả hai lớp quyền:

- Quyền truy cập backend/state.
- Quyền API provider để quản lý cloud resource.

Tách state không tự động giới hạn quyền provider. Nếu application role vẫn có quyền sửa VPC, ranh giới ownership chỉ tồn tại trên giấy. Hãy điều chỉnh IAM, backend access và pipeline credentials phù hợp với ranh giới mới.

State có thể chứa dữ liệu nhạy cảm. Quyền đọc state cũng cần được xem xét cẩn thận, kể cả khi nhóm chỉ muốn lấy một output.

## 17. Kiểm chứng sau khi split hoặc merge

Không kết thúc migration chỉ vì lệnh state mv, import hoặc state rm trả về exit code 0. Cần kiểm tra cả state, cấu hình và plan.

Checklist xác minh:

1. Đúng backend, workspace và state key ở mỗi root module.
2. Resource address xuất hiện trong state đích.
3. Resource address không còn trong state nguồn.
4. Remote ID trong state đích đúng với inventory ban đầu.
5. Không có remote object bị quản lý ở hai state.
6. HCL source đã được chuyển đúng.
7. Provider source, version, alias và credentials phù hợp.
8. Input/output hoặc remote-state contract hoạt động.
9. Full plan của từng root module không có create/delete/replace ngoài dự kiến.
10. Pipeline có thứ tự apply/destroy đúng.
11. Backup sau migration được lưu an toàn.
12. Owner mới xác nhận nhận bàn giao.

Có thể dùng:

~~~bash
terraform state list
terraform state show ADDRESS
terraform plan
~~~

Chạy các lệnh trong đúng root module và workspace. Không chỉ kiểm tra destination; source state cũng phải được plan để bảo đảm không còn resource block chưa có mapping hoặc thao tác ngoài dự kiến.

## 18. Rollback nếu migration không đúng

Rollback state và rollback hạ tầng là hai việc khác nhau.

- **Rollback state:** khôi phục mapping state về snapshot trước migration.
- **Rollback hạ tầng:** đảo ngược thay đổi thực tế trên cloud nếu đã có apply làm thay đổi resource.

Nếu migration chỉ chuyển mapping và không apply thay đổi hạ tầng, có thể khôi phục state theo backup và quy trình backend phù hợp. Nhưng cần freeze tất cả thao tác, xác minh snapshot, lineage/serial và trạng thái hiện tại trước khi restore.

Nếu đã apply thay đổi cloud sau migration, việc khôi phục state cũ không tự đảo ngược thay đổi đó. Cần đánh giá hạ tầng thực tế và tạo kế hoạch phục hồi riêng.

Quy trình rollback có kiểm soát:

1. Dừng pipeline và thông báo các owner.
2. Xác định thao tác cuối cùng đã hoàn tất ở source và destination.
3. Xác minh không có apply cloud đang chạy.
4. Bảo vệ snapshot hiện tại để phục vụ điều tra.
5. Chọn backup đúng backend/workspace và thời điểm.
6. Dùng cơ chế restore được backend hỗ trợ.
7. Xác minh lineage/serial và resource mapping.
8. Chạy full plan trước khi resume.
9. Ghi lại nguyên nhân và cập nhật migration plan.

Không dùng `state push -force` hoặc chỉnh JSON để rollback nhanh. Nếu chưa chắc snapshot nào là đúng, dừng và yêu cầu người quản trị state/backend hỗ trợ.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tách state khi pipeline vẫn chạy | Một bên có thể ghi state trong lúc migration | Freeze cả hai root module và khóa orchestration |
| Chỉ backup source | Không có điểm khôi phục destination | Backup cả source và destination |
| Chỉ kiểm tra state đích | Source có thể vẫn đề xuất tạo/xóa resource | Chạy full plan ở cả hai phía |
| Dùng moved block để chuyển giữa backend | Resource không thực sự được chuyển sang state mới | Dùng phương thức state transfer phù hợp |
| Dùng state push để merge JSON | Có thể mất mapping hoặc lineage | Dùng state mv local hoặc import/removal có kiểm soát |
| Bỏ mapping nguồn quá sớm | Destination có thể chưa nhận đúng resource | Xác minh destination trước khi gỡ source |
| Giữ mapping ở cả hai state sau cutover | Hai root module cùng quản lý một object | Hoàn tất source state rm trước khi resume |
| Quên chuyển HCL | Plan có thể đề xuất create/destroy | Đồng bộ cấu hình với state boundary mới |
| Bỏ qua address collision | Resource address không thể nhập vào state đích | Lập bảng source/destination address trước |
| Không thiết kế cross-state contract | Root module phụ thuộc dữ liệu không rõ nguồn | Dùng outputs/inputs hoặc catalog và pipeline order |
| Coi backup state là backup hạ tầng | Không thể khôi phục resource đã bị xóa | Có backup dữ liệu/hạ tầng riêng |
| Tắt locking để thao tác nhanh | Có nguy cơ ghi đè state đồng thời | Giữ locking và điều phối maintenance window |

## 20. Quy trình chuẩn cho một đợt split/merge

Một runbook thực tế có thể chia thành năm chặng:

**Chuẩn bị**

- Xác định mục tiêu và lý do thay đổi boundary.
- Liệt kê resource, source/destination address và remote ID.
- Thiết kế HCL, module, provider và cross-state interface.
- Xác định owner, reviewer và thời gian freeze.

**Bảo vệ**

- Dừng pipeline và thao tác thủ công.
- Xác minh đúng workspace/backend.
- Backup cả source và destination.
- Xác nhận locking hoạt động.
- Ghi metadata snapshot và kế hoạch rollback.

**Chuyển mapping**

- Với local state file, dùng `terraform state mv` và `-state-out` theo phạm vi hỗ trợ.
- Với remote state, dùng import ở destination rồi gỡ mapping nguồn theo trình tự đã review, hoặc phương thức migration được backend hỗ trợ.
- Không sửa JSON trực tiếp.
- Không để pipeline apply trong thời gian cutover.

**Kiểm chứng**

- Đọc state list/show ở cả hai phía.
- Xác nhận remote ID và resource address.
- Kiểm tra không còn dual ownership.
- Chạy full plan ở mọi root module liên quan.
- Review cross-state outputs và pipeline order.

**Hoàn tất**

- Lưu backup sau migration.
- Cập nhật ownership và tài liệu vận hành.
- Thông báo nhóm tiêu thụ.
- Resume pipeline theo thứ tự đã thiết kế.
- Theo dõi lần plan/apply đầu tiên sau cutover.

## 21. Ghi nhớ

Tách hoặc hợp nhất Terraform state là thay đổi ranh giới ownership và mapping resource, vì vậy cần xác định resource address, remote identity, backend, workspace và dependency trước khi thao tác. Locking bảo vệ từng state trong một lệnh nhưng không tạo giao dịch nguyên tử xuyên hai state; hãy freeze pipeline, backup cả hai phía và điều phối cutover.

Với local state file, `terraform state mv` cùng `-state-out` có thể chuyển mapping giữa các file trong phạm vi được hỗ trợ. Với remote backend, dùng quy trình import destination và gỡ mapping source hoặc cơ chế migration phù hợp; không ghép JSON hay dùng state push như công cụ merge. Sau chuyển, kiểm tra state ở cả hai phía, bảo đảm chỉ một state sở hữu mỗi remote object, chạy full plan và chỉ resume khi mọi thay đổi đã được review. Backup state giúp phục hồi metadata quản lý, còn rollback hạ tầng cần được xử lý riêng nếu đã có thay đổi cloud.
