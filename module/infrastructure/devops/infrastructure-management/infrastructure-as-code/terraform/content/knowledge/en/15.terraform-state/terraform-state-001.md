# Hiểu state là ánh xạ cấu hình tới tài nguyên thực tế

**Chương: Terraform State**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Để quản lý hạ tầng an toàn, Terraform cần biết mỗi resource instance trong cấu hình tương ứng với đối tượng nào đang tồn tại trên nền tảng cloud hoặc hệ thống bên ngoài. Terraform State lưu giữ mối liên hệ đó, cùng các thuộc tính mà Terraform cần để lập kế hoạch cho những lần thay đổi tiếp theo.

State là một phần trung tâm của vòng đời Terraform. Nếu hiểu state như một ánh xạ giữa địa chỉ resource trong cấu hình và định danh đối tượng thực tế, người vận hành sẽ hiểu vì sao state phải được bảo vệ, vì sao nhiều lần apply cần khóa state, vì sao thay đổi ngoài Terraform tạo drift và vì sao các thao tác state cần được thực hiện thận trọng.

## 1. Terraform State là gì?

Terraform State là dữ liệu Terraform duy trì để ghi nhớ những tài nguyên mà một cấu hình đang quản lý. State liên kết địa chỉ của từng resource instance trong cấu hình với định danh của đối tượng tương ứng ở hệ thống đích, đồng thời lưu các thuộc tính và metadata cần thiết cho quá trình lập kế hoạch.

Ví dụ, cấu hình có resource:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.100.0.0/16"
}
~~~

Địa chỉ logic của resource trong root module là **aws_vpc.application**. Sau khi Terraform tạo VPC, provider trả về một định danh thực tế, chẳng hạn VPC ID. State lưu binding giữa địa chỉ **aws_vpc.application** và ID đó. Trong lần plan tiếp theo, Terraform dùng binding để biết cần đọc hoặc cập nhật VPC nào thay vì tạo một VPC mới không liên quan.

State không phải bản sao đầy đủ của cấu hình HCL và cũng không phải cơ sở dữ liệu live của cloud. Nó là dữ liệu quản lý mà Terraform dùng để theo dõi các đối tượng đã được gắn với resource instance và những giá trị liên quan.

## 2. State ánh xạ địa chỉ cấu hình tới đối tượng thực tế

Có thể hình dung quan hệ cơ bản như sau:

~~~text
Cấu hình HCL
resource "aws_vpc" "application"
          |
          v
Địa chỉ resource
aws_vpc.application
          |
          v
Terraform State
binding + thuộc tính + metadata
          |
          v
Đối tượng thực tế
VPC ID: vpc-...
~~~

Trong đó:

- **Địa chỉ resource** xác định vị trí của một resource hoặc instance trong cấu hình Terraform.
- **Binding** liên kết địa chỉ đó với một đối tượng cụ thể do provider quản lý.
- **Định danh thực tế** thường là ID do API hoặc dịch vụ đích cấp.
- **Thuộc tính và metadata** giúp Terraform so sánh trạng thái đã biết với cấu hình và dữ liệu đọc được từ provider.

Một resource block có thể tạo ra nhiều instance thông qua **count** hoặc **for_each**. Khi đó, state cần ghi nhận binding riêng cho từng instance.

Ví dụ:

~~~hcl
resource "aws_subnet" "application" {
  for_each = {
    app_a = "10.100.1.0/24"
    app_b = "10.100.2.0/24"
  }

  vpc_id     = var.vpc_id
  cidr_block = each.value
}
~~~

Các địa chỉ instance tương ứng:

~~~text
aws_subnet.application["app_a"]
aws_subnet.application["app_b"]
~~~

Mỗi địa chỉ có binding riêng tới một subnet ID. Nhờ đó, Terraform biết subnet nào thuộc khóa app_a và subnet nào thuộc khóa app_b. Nếu một khóa bị bỏ khỏi cấu hình, Terraform có thể xác định chính xác instance nào không còn được mong muốn.

## 3. State lưu những thông tin nào?

Tùy phiên bản Terraform và provider, state có thể chứa:

- Địa chỉ resource và module instance.
- Định danh của đối tượng từ provider, ví dụ VPC ID, instance ID hoặc database identifier.
- Các thuộc tính đã đọc hoặc đã ghi nhận của resource.
- Metadata phục vụ quản lý instance và provider.
- Thông tin liên quan đến dependency và cách Terraform theo dõi resource.
- Root module outputs.
- Thông tin định danh và phiên bản của state snapshot.

State thường có metadata như **lineage** và **serial**. Lineage giúp nhận diện lịch sử của một state; serial tăng theo các lần cập nhật state. Những giá trị này giúp Terraform và backend nhận biết các snapshot khác nhau, đồng thời hỗ trợ phát hiện một số tình huống ghi đè hoặc sử dụng state không đúng phiên bản.

State có thể chứa nhiều thông tin hơn những gì người dùng nhìn thấy trong một lệnh plan. Một thuộc tính sensitive được che trong CLI vẫn có thể được lưu trong state. Vì vậy, cần xem state như dữ liệu nhạy cảm nếu cấu hình hoặc provider có xử lý credential, token, password hay dữ liệu nội bộ.

## 4. State tham gia vào quy trình plan và apply như thế nào?

Khi chạy Terraform, state giúp Terraform trả lời ba câu hỏi:

1. Cấu hình hiện tại mong muốn những resource nào?
2. Terraform đang theo dõi những đối tượng nào trong state?
3. Provider đọc được trạng thái thực tế nào từ hệ thống đích?

Một quy trình khái quát:

~~~mermaid
flowchart TD
    A[HCL configuration] --> D[Terraform plan]
    B[Terraform state] --> D
    C[Remote infrastructure via provider] --> D
    D --> E[Execution plan]
    E --> F[Review]
    F --> G[Terraform apply]
    G --> H[Provider calls API]
    H --> I[Updated state]
~~~

Ở giai đoạn plan, Terraform thường refresh các resource đang được quản lý bằng cách yêu cầu provider đọc trạng thái thực tế. Terraform so sánh thông tin đã đọc với cấu hình và state để tính ra những thay đổi cần thiết.

Khi apply, provider thực hiện các thao tác tạo, cập nhật, thay thế hoặc xóa theo execution plan. Sau khi thao tác hoàn tất, Terraform cập nhật state để phản ánh binding và thuộc tính mới.

State vì vậy là một phần của vòng lặp quản lý: cấu hình mô tả trạng thái mong muốn, provider đọc và thay đổi hệ thống đích, còn state lưu mối liên hệ và dữ liệu Terraform cần cho lần chạy sau.

## 5. State không phải trạng thái live tức thời

State lưu snapshot thông tin mà Terraform đã ghi nhận ở lần thao tác trước. Một người hoặc hệ thống khác có thể thay đổi tài nguyên trực tiếp qua console, API hoặc công cụ khác mà không cập nhật state của Terraform.

Ví dụ:

- Terraform ghi nhận VPC có CIDR **10.100.0.0/16**.
- Một quản trị viên thay đổi tag của VPC ngoài Terraform.
- State chưa phản ánh tag mới cho đến khi Terraform đọc lại tài nguyên và cập nhật snapshot.

Vì vậy, state có thể chưa phản ánh đầy đủ trạng thái hiện tại của hệ thống đích. Lệnh plan mặc định thường refresh trước khi tính thay đổi, nhưng nếu sử dụng **-refresh=false** hoặc dữ liệu không đọc được do lỗi provider/API, Terraform có thể lập kế hoạch dựa trên thông tin chưa được cập nhật.

Không nên hiểu state là bằng chứng tuyệt đối rằng hạ tầng thực tế đang giống hệt snapshot. Cần xem state cùng với kết quả refresh, plan và các hệ thống quan sát bên ngoài.

## 6. Refresh và phát hiện drift

**Refresh** là quá trình Terraform yêu cầu provider đọc lại các đối tượng đang được quản lý và cập nhật thông tin state theo kết quả đọc được.

**Drift** xảy ra khi trạng thái thực tế của tài nguyên khác với trạng thái mà cấu hình Terraform mong muốn. Drift có thể xuất hiện do:

- Thay đổi trực tiếp qua cloud console hoặc API.
- Một pipeline khác thay đổi tài nguyên.
- Một dịch vụ bên ngoài tự điều chỉnh thuộc tính.
- Một thay đổi thủ công trong quá trình xử lý sự cố.
- Tài nguyên bị xóa hoặc sửa ngoài Terraform.

Ví dụ, cấu hình mong muốn tag **Environment=production**, nhưng một người thay đổi tag thành **staging** trên console. Trong lần plan tiếp theo, Terraform refresh có thể phát hiện khác biệt và đề xuất cập nhật tag trở lại theo cấu hình.

Các chế độ plan liên quan:

~~~bash
terraform plan
terraform plan -refresh-only
~~~

Lệnh **terraform plan** thông thường refresh các resource rồi tính thay đổi để đưa hệ thống về gần cấu hình mong muốn. **terraform plan -refresh-only** tạo kế hoạch chỉ cập nhật state theo trạng thái thực tế đã đọc, không đề xuất thay đổi hạ tầng để khớp cấu hình.

Nếu muốn ghi nhận trạng thái thực tế vào state, có thể review rồi chạy:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only hữu ích khi tổ chức quyết định chấp nhận một thay đổi ngoài Terraform và muốn cập nhật state để phản ánh thực tế. Tuy nhiên, sau đó cần xem lại HCL: nếu cấu hình vẫn mô tả giá trị cũ, lần plan thông thường tiếp theo có thể đề xuất đưa tài nguyên trở về giá trị cũ.

Không dùng refresh-only như cách tự động chấp nhận mọi thay đổi ngoài băng. Trước khi ghi state, hãy xác định thay đổi có hợp lệ, có được phê duyệt và có cần cập nhật cấu hình hay không.

## 7. Quan hệ giữa resource address và state

Resource address là tên định danh mà Terraform sử dụng để tham chiếu một resource instance. Một số dạng địa chỉ thường gặp:

| Loại | Ví dụ |
|---|---|
| Resource trong root module | **aws_vpc.main** |
| Resource có count | **aws_instance.worker[0]** |
| Resource có for_each | **aws_subnet.private["app_a"]** |
| Resource trong module | **module.network.aws_vpc.main** |
| Module có for_each | **module.region["ap-southeast-1"]** |
| Resource trong module instance | **module.region["ap-southeast-1"].aws_vpc.main** |

Địa chỉ là danh tính ở phía Terraform; ID là danh tính do hệ thống đích cấp. Hai giá trị có mục đích khác nhau.

Ví dụ:

~~~text
Địa chỉ Terraform:
module.network.aws_vpc.main

ID từ AWS:
vpc-0123456789abcdef0
~~~

Nếu đổi tên resource từ **aws_vpc.main** thành **aws_vpc.application** mà không thông báo cho Terraform, địa chỉ mới có thể được xem là một resource mới, còn địa chỉ cũ có thể bị xóa. Khi chỉ đổi địa chỉ nhưng vẫn muốn quản lý cùng một đối tượng, có thể khai báo **moved block**:

~~~hcl
moved {
  from = aws_vpc.main
  to   = aws_vpc.application
}
~~~

Moved block cho Terraform biết binding cần được chuyển từ địa chỉ cũ sang địa chỉ mới. Hãy kiểm tra plan để xác nhận thao tác là chuyển địa chỉ state, không phải destroy/create ngoài ý muốn.

## 8. State file và state snapshot

Với local backend, Terraform thường lưu state trong file **terraform.tfstate** ở thư mục làm việc. Tùy thao tác, Terraform cũng có thể tạo file backup như **terraform.tfstate.backup**.

State file có định dạng JSON, nhưng không nên sửa trực tiếp bằng text editor. Cấu trúc state là dữ liệu nội bộ mà Terraform và provider cần hiểu đúng; một thay đổi thủ công sai có thể làm mất binding, hỏng thuộc tính hoặc khiến Terraform đưa ra plan không an toàn.

Với remote backend, state được lưu ở hệ thống lưu trữ từ xa thay vì chỉ nằm trên máy chạy lệnh. Backend có thể cung cấp versioning, encryption, access control và state locking tùy dịch vụ và cấu hình.

Dù dùng local hay remote backend, state cần được xem là tài sản quan trọng. Mất state không nhất thiết làm mất ngay tài nguyên cloud, nhưng Terraform có thể mất khả năng biết những đối tượng nào đang thuộc quyền quản lý của cấu hình.

## 9. Một state tương ứng với một phạm vi quản lý

State đại diện cho tập tài nguyên mà một root module và backend/workspace đang quản lý. Một state quá lớn có thể khiến plan/apply phức tạp và tăng phạm vi ảnh hưởng của lỗi. Chia state thành nhiều stack có thể giúp tách ownership và quyền triển khai.

Ví dụ:

~~~text
network stack
  └── VPC, subnet, route, gateway

application stack
  └── compute, load balancer, application security group

data stack
  └── database, storage, backup policy
~~~

Các stack có thể chia sẻ một số dữ liệu qua output hoặc cơ chế tích hợp phù hợp. Cần xác định rõ stack nào sở hữu từng tài nguyên để tránh hai state cùng quản lý một đối tượng.

Không nên khai báo cùng một đối tượng thực tế trong hai state độc lập rồi để cả hai stack cùng apply. Điều đó có thể gây xung đột, ghi đè hoặc thay đổi ngoài dự kiến.

## 10. Workspace và nhiều state

Terraform CLI workspace cho phép một cấu hình làm việc với nhiều state riêng biệt. Mỗi workspace có state riêng trong cùng backend, giúp tách trạng thái của các môi trường hoặc biến thể triển khai khi cấu trúc phù hợp.

Ví dụ:

~~~bash
terraform workspace list
terraform workspace show
terraform workspace new staging
terraform workspace select production
~~~

Trong local backend, các workspace thường được lưu ở các vị trí state riêng dưới thư mục **.terraform**. Remote backend có quy tắc lưu state theo workspace tùy loại backend.

Workspace không phải ranh giới bảo mật hoàn chỉnh. Người có quyền truy cập backend có thể có quyền truy cập nhiều workspace; các credential và quyền cloud cũng cần được tách theo môi trường. Với môi trường production có yêu cầu phân quyền, vòng đời và vận hành độc lập, có thể dùng root module, backend hoặc tài khoản tách biệt thay vì dựa hoàn toàn vào workspace.

Trước khi chạy plan/apply, luôn xác nhận workspace hiện tại:

~~~bash
terraform workspace show
terraform state list
~~~

Một thao tác đúng ở staging có thể gây hậu quả nghiêm trọng nếu vô tình chạy trong production.

## 11. Các lệnh đọc state cơ bản

Terraform cung cấp các lệnh để quan sát state mà không cần mở và chỉnh sửa file JSON trực tiếp.

Liệt kê các resource instance đang được state theo dõi:

~~~bash
terraform state list
~~~

Hiển thị chi tiết một địa chỉ:

~~~bash
terraform state show aws_vpc.application
~~~

Hiển thị thông tin state hoặc cấu hình theo góc nhìn Terraform:

~~~bash
terraform show
terraform show -json
~~~

Các lệnh này hữu ích khi kiểm tra binding, địa chỉ và thuộc tính đã ghi nhận. Tuy nhiên, output có thể chứa thông tin nhạy cảm. Không gửi kết quả state hoặc JSON state vào log công khai, ticket hay kênh chat có quyền truy cập rộng.

## 12. Các thao tác thay đổi binding trong state

Một số lệnh **terraform state** thay đổi cách Terraform theo dõi đối tượng. Chúng không giống thao tác tạo hoặc xóa tài nguyên qua provider.

| Lệnh | Mục đích | Tác động |
|---|---|---|
| **terraform state mv** | Chuyển địa chỉ resource trong state | Giữ binding với địa chỉ mới nếu thao tác đúng |
| **terraform state rm** | Bỏ địa chỉ khỏi state | Terraform ngừng theo dõi; đối tượng thực tế không tự bị xóa |
| **terraform import** | Gắn đối tượng hiện có vào địa chỉ resource | Thêm binding để Terraform quản lý từ cấu hình |
| **terraform state show** | Xem chi tiết một instance | Chỉ đọc |
| **terraform state list** | Liệt kê địa chỉ | Chỉ đọc |

Ví dụ:

~~~bash
terraform state mv aws_vpc.main aws_vpc.application
terraform state rm aws_instance.legacy
terraform import aws_vpc.shared vpc-0123456789abcdef0
~~~

Các lệnh thay đổi state cần được thực hiện trong đúng backend và workspace, sau khi đã kiểm tra địa chỉ, sao lưu và phối hợp với những người đang vận hành cùng state.

**terraform state rm** không xóa tài nguyên trên cloud. Sau khi bỏ binding, nếu cấu hình vẫn khai báo resource đó, lần plan sau có thể đề xuất tạo một đối tượng mới. Nếu mục tiêu là ngừng quản lý mà giữ đối tượng, cần cập nhật cấu hình và ownership rõ ràng.

**terraform import** tạo binding cho đối tượng hiện có nhưng không tự sinh đầy đủ cấu hình HCL. Người vận hành vẫn cần viết resource block phù hợp và review plan để tránh Terraform thay đổi hoặc thay thế đối tượng sau khi import.

## 13. State locking bảo vệ các lần ghi đồng thời

Khi nhiều người hoặc pipeline cùng thao tác trên một state, hai lần apply có thể đọc cùng một snapshot rồi cố ghi các kết quả khác nhau. State locking giúp ngăn các thao tác ghi đồng thời trên cùng state khi backend hỗ trợ và locking được cấu hình đúng.

Quy trình tổng quát:

1. Terraform yêu cầu backend khóa state trước thao tác cần ghi.
2. Backend cấp khóa nếu state chưa bị một thao tác khác giữ.
3. Terraform thực hiện plan/apply và cập nhật state.
4. Terraform giải phóng khóa sau khi hoàn tất.

State locking bảo vệ tính nhất quán của state. Nó không khóa tài nguyên cloud khỏi các thay đổi trực tiếp qua console hoặc API và cũng không giới hạn mọi request API trong tài khoản.

Nếu gặp lỗi state lock, hãy xác minh có một tiến trình Terraform khác đang chạy hay không. Không xóa lock hoặc dùng **force-unlock** chỉ để bỏ qua cảnh báo. Chỉ dùng force-unlock khi đã xác nhận khóa bị bỏ lại do tiến trình kết thúc bất thường và chắc chắn không còn thao tác đang chạy với state đó.

## 14. Bảo vệ state như dữ liệu nhạy cảm

State có thể chứa password, token, connection string, private endpoint hoặc thuộc tính nhạy cảm do provider trả về. Thuộc tính **sensitive** chủ yếu giúp che dữ liệu trong các đầu ra hiển thị được hỗ trợ; nó không bảo đảm bí mật bị loại khỏi state.

Các biện pháp cần áp dụng:

- Dùng remote backend có mã hóa lưu trữ và truyền tải theo khả năng dịch vụ.
- Giới hạn quyền đọc/ghi state theo nguyên tắc quyền tối thiểu.
- Bật state locking nếu backend hỗ trợ.
- Bật versioning hoặc cơ chế backup và kiểm soát quyền truy cập các phiên bản cũ.
- Theo dõi audit log của backend.
- Không commit state, state backup hoặc plan artifact vào repository.
- Không in state JSON hoặc output nhạy cảm vào log CI/CD.
- Bảo vệ credential dùng để truy cập backend.

Nếu dùng local backend, file state thường nằm trên máy làm việc và có thể chứa dữ liệu nhạy cảm ở dạng có thể đọc được. Cần bảo vệ thiết bị, quyền file và bản backup; với nhóm làm việc, remote backend thường phù hợp hơn vì có thể tập trung quyền truy cập và locking.

## 15. Khôi phục khi state bị mất hoặc sai

Mất state không đồng nghĩa tài nguyên thực tế tự động bị xóa. Tuy nhiên, Terraform có thể không còn binding để biết tài nguyên nào thuộc cấu hình. Nếu chạy apply trong tình huống này, Terraform có nguy cơ đề xuất tạo lại tài nguyên.

Quy trình khôi phục nên gồm:

1. Dừng các pipeline và thao tác ghi state liên quan.
2. Xác định backend, workspace và snapshot gần nhất còn hợp lệ.
3. Kiểm tra versioning, backup và lịch sử thay đổi.
4. Khôi phục snapshot theo cơ chế được backend hỗ trợ.
5. Kiểm tra lineage, serial và nội dung state sau khôi phục.
6. Chạy plan để đối chiếu state với cấu hình và tài nguyên thực tế.
7. Chỉ tiếp tục apply sau khi đã xác nhận binding và tác động.

Nếu không còn snapshot phù hợp, có thể cần import lại các tài nguyên hiện có. Đây là công việc cần kiểm kê đầy đủ và thực hiện theo từng nhóm để tránh gắn nhầm resource address hoặc bỏ sót đối tượng.

Không ghi đè state bằng một file không rõ nguồn gốc hoặc state của workspace khác. Trước mọi thao tác phục hồi, hãy bảo đảm có bản sao của state hiện tại để có thể quay lại nếu chọn nhầm snapshot.

## 16. Những lỗi thường gặp khi hiểu và vận hành state

| Lỗi | Hậu quả có thể xảy ra | Cách xử lý |
|---|---|---|
| Nghĩ state là cấu hình HCL | Nhầm lẫn giữa trạng thái mong muốn và dữ liệu theo dõi | Phân biệt configuration, state và hạ tầng thực tế |
| Cho rằng state luôn phản ánh live infrastructure | Bỏ qua thay đổi ngoài băng hoặc snapshot cũ | Refresh và review plan |
| Xóa file state để “làm sạch” | Mất binding, plan có thể đề xuất tạo lại tài nguyên | Khôi phục backup hoặc import đúng đối tượng |
| Sửa JSON state bằng tay | Có thể làm hỏng cấu trúc hoặc binding | Dùng lệnh state chuyên dụng và review |
| Dùng chung một state cho hai stack độc lập | Xung đột ownership và dependency | Tách state theo ranh giới quản lý |
| Hai state cùng quản lý một đối tượng | Các lần apply có thể ghi đè lẫn nhau | Chỉ định một state sở hữu resource |
| Commit state vào Git | Lộ dữ liệu nhạy cảm và lịch sử state | Dùng backend an toàn và ignore đúng file |
| Dùng state rm nghĩ rằng resource đã bị xóa | Đối tượng vẫn tồn tại ngoài cloud | Phân biệt bỏ binding với thao tác destroy |
| Force-unlock khi apply vẫn đang chạy | Hai tiến trình có thể cùng ghi state | Xác minh tiến trình trước khi giải phóng lock |
| Chọn nhầm workspace | Thay đổi sai môi trường | Xác nhận workspace và backend trước plan/apply |

## 17. Quy trình làm việc an toàn với state

Trước khi thay đổi hạ tầng, có thể áp dụng quy trình:

1. Xác nhận thư mục root module, backend và workspace.
2. Xác nhận state đang được dùng và có locking phù hợp.
3. Kiểm tra state bằng **terraform state list** hoặc **terraform state show** khi cần.
4. Chạy plan để refresh và so sánh cấu hình với trạng thái thực tế.
5. Phân tích drift, replacement, destroy và các thay đổi không mong muốn.
6. Review plan trước apply; bảo vệ saved plan nếu dùng quy trình phê duyệt.
7. Apply và để Terraform cập nhật state.
8. Xác minh resource và state sau thao tác.
9. Bảo đảm state snapshot và log được lưu theo chính sách bảo mật.

Các lệnh cơ bản:

~~~bash
terraform init
terraform workspace show
terraform state list
terraform plan
terraform apply
terraform state list
~~~

Các lệnh trên minh họa trình tự thao tác, không phải chuỗi lệnh để chạy mù quáng trên production. Trong môi trường thực tế, cần có biến đầu vào, quyền truy cập, review plan và approval phù hợp trước apply.

## 18. Kết luận

Terraform State lưu binding giữa resource address trong cấu hình và đối tượng thực tế mà provider quản lý, cùng các thuộc tính và metadata cần cho việc lập kế hoạch. Terraform dùng state kết hợp với cấu hình và dữ liệu refresh từ provider để xác định cần tạo, cập nhật, thay thế hay xóa tài nguyên.

State không phải bản sao live tức thời của hạ tầng và cũng không phải nơi lưu cấu hình mong muốn. Nó cần được bảo vệ như dữ liệu nhạy cảm, có backend và locking phù hợp, được sao lưu và khôi phục có kiểm soát. Hiểu rõ địa chỉ resource, binding, refresh, drift và các lệnh state giúp người vận hành duy trì quyền quản lý chính xác và giảm nguy cơ thay đổi hạ tầng ngoài ý muốn.
