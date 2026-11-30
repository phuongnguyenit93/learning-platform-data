# Đánh giá phạm vi tài nguyên hiện có trước khi đưa vào Terraform

Đưa hạ tầng đang chạy vào Terraform là quá trình tiếp nhận quyền quản lý, không phải chỉ tạo vài block HCL rồi chạy import. Trước khi import, nhóm cần biết tài nguyên nào tồn tại, ai sở hữu, chúng phục vụ hệ thống nào, phụ thuộc vào những thành phần nào và có nên đưa vào cùng một state hay không. Nếu bỏ qua bước đánh giá, Terraform có thể quản lý nhầm tài nguyên dùng chung, tạo ra hai state cùng nhận một resource hoặc đề xuất thay đổi ngoài dự kiến ngay sau khi import.

Mục tiêu của bước đánh giá là xác định phạm vi quản lý có chủ đích. Một số tài nguyên nên được Terraform quản lý trực tiếp; một số chỉ cần đọc thông tin qua data source; một số thuộc nhóm hoặc hệ thống khác và cần giữ nguyên; một số đã lỗi thời hoặc cần thay thế theo kế hoạch riêng. Quyết định này phải dựa trên ownership, vòng đời, ranh giới bảo mật, khả năng import của provider và rủi ro vận hành.

Bài học này trình bày cách kiểm kê hạ tầng, phân loại tài nguyên, lập bản đồ phụ thuộc, chọn ranh giới root module/state, đánh giá khả năng import và chuẩn bị một kế hoạch tiếp nhận có thể review trước khi thay đổi state.

## 1. Import là tiếp nhận quyền quản lý

Terraform state liên kết địa chỉ resource trong cấu hình với đối tượng thực tế trên nền tảng. Khi import một tài nguyên, Terraform ghi nhận mối liên kết đó vào state để những lần plan/apply sau có thể quản lý tài nguyên theo cấu hình.

Import không tạo ra tài nguyên mới và cũng không tự động biến mọi thuộc tính hiện có thành cấu hình HCL hoàn chỉnh. Người vận hành vẫn cần viết hoặc sinh cấu hình, kiểm tra thuộc tính, hiểu quan hệ phụ thuộc và review plan sau khi import.

Quy trình khái quát:

~~~mermaid
flowchart TD
    A["Kiểm kê hạ tầng hiện có"] --> B["Xác định ownership và phạm vi"]
    B --> C["Phân loại: manage, reference, exclude"]
    C --> D["Lập bản đồ dependency và state boundary"]
    D --> E["Kiểm tra provider có hỗ trợ import"]
    E --> F["Thiết kế địa chỉ và cấu hình HCL"]
    F --> G["Review kế hoạch tiếp nhận"]
    G --> H["Import theo từng đợt"]
    H --> I["Plan và reconcile cấu hình với thực tế"]
    I --> J["Review, apply thay đổi đã được duyệt"]
~~~

Điểm quan trọng là quyết định phạm vi xảy ra trước thao tác import. Nếu chưa biết ai sở hữu tài nguyên hoặc tài nguyên thuộc state nào, chưa nên ghi nhận nó vào state mới.

### 1.1. Phân biệt import với tạo mới

| Hoạt động | Kết quả |
|---|---|
| Khai báo resource và chạy apply khi chưa có tài nguyên | Terraform yêu cầu provider tạo đối tượng mới |
| Import tài nguyên có sẵn | Terraform ghi liên kết giữa địa chỉ resource và đối tượng hiện hữu vào state |
| Khai báo data source | Terraform đọc thông tin đối tượng, không nhận quyền quản lý vòng đời |
| Đưa resource ra khỏi state | Terraform ngừng quản lý đối tượng qua state đó; bản thân đối tượng thường vẫn tồn tại |
| Destroy resource được quản lý | Terraform yêu cầu provider xóa đối tượng theo cấu hình và state |

Import chỉ là một phần của quy trình tiếp nhận. Sau khi import, plan có thể cho thấy Terraform muốn sửa, thay thế hoặc xóa tài nguyên nếu cấu hình không khớp với trạng thái thực tế.

### 1.2. Không phải mọi tài nguyên được phát hiện đều cần import

Một tài khoản cloud có thể chứa hàng trăm hoặc hàng nghìn tài nguyên. Đưa tất cả vào Terraform chỉ vì chúng đang tồn tại sẽ tạo ra state lớn, ownership mơ hồ và phạm vi thay đổi khó review.

Chỉ import những tài nguyên có lý do quản lý rõ ràng, có owner, có vòng đời phù hợp và có thể mô tả chính xác bằng resource type của provider.

## 2. Xác định ranh giới kiểm kê

Trước khi lập danh sách, xác định rõ phạm vi mà đợt tiếp nhận sẽ khảo sát. Một cuộc kiểm kê không có ranh giới dễ bỏ sót tài nguyên hoặc trộn nhiều môi trường.

Phạm vi nên ghi rõ:

- Tổ chức, cloud account, subscription hoặc project.
- Region, zone hoặc khu vực triển khai.
- Môi trường: development, staging, production hoặc sandbox.
- Hệ thống, sản phẩm hoặc dịch vụ liên quan.
- Nhóm resource type được xem xét.
- Khoảng thời gian và nguồn dữ liệu kiểm kê.
- Người yêu cầu và owner xác nhận kết quả.

Ví dụ, thay vì ghi “import hạ tầng AWS”, hãy xác định cụ thể “kiểm kê VPC, subnet, route table và security group trong account production của ứng dụng thanh toán tại ap-southeast-1”.

### 2.1. Xác nhận đúng tài khoản và môi trường

Trước khi thu thập danh sách, cần xác nhận danh tính đang dùng để truy vấn cloud:

- Account ID hoặc subscription/project ID.
- Role hoặc principal được sử dụng.
- Region mặc định và các region cần khảo sát.
- Quyền đọc inventory và metadata.
- Bộ lọc tag hoặc naming convention.
- Có bao gồm tài nguyên do dịch vụ tự tạo hay không.

Tên account như production hoặc shared thường chưa đủ để xác định duy nhất môi trường. Dùng định danh chính thức và ghi vào inventory để người review có thể kiểm tra.

### 2.2. Chọn nguồn inventory

Có thể thu thập tài nguyên từ:

- Cloud console hoặc API của nhà cung cấp.
- Công cụ cloud asset inventory hoặc resource graph.
- Danh sách resource trong hệ thống giám sát.
- CMDB hoặc service catalog.
- Tag, label và naming convention.
- Repository IaC hiện có.
- Tài liệu kiến trúc và runbook.
- Xác nhận từ nhóm vận hành hoặc owner dịch vụ.

Mỗi nguồn có giới hạn khác nhau. Cloud inventory cho biết đối tượng được phát hiện, nhưng có thể không giải thích ai chịu trách nhiệm. CMDB có ownership nhưng có thể chưa cập nhật. Repository cũ có thể chứa resource đã bị xóa hoặc không còn phản ánh thực tế.

Nên đối chiếu nhiều nguồn và ghi thời điểm truy vấn. Không coi một danh sách đơn lẻ là bằng chứng đầy đủ cho mọi resource.

### 2.3. Ghi lại chất lượng dữ liệu

Với mỗi nguồn, lưu:

- Thời điểm thu thập.
- Phạm vi account/project/region.
- Bộ lọc được sử dụng.
- Các loại tài nguyên không được nguồn đó phát hiện.
- Dữ liệu thiếu hoặc chưa xác minh.
- Người cung cấp hoặc xác nhận.

Nếu inventory không bao gồm region khác hoặc resource được tạo bởi dịch vụ quản lý, hãy ghi rõ giới hạn. Không suy luận rằng tài nguyên không có trong kết quả là tài nguyên không tồn tại.

## 3. Lập inventory tài nguyên

Inventory là danh sách có cấu trúc về các tài nguyên hiện hữu và bối cảnh của chúng. Đây là đầu vào cho quyết định import và là tài liệu đối chiếu sau khi tiếp nhận.

Một dòng inventory tối thiểu nên có:

| Trường | Ý nghĩa |
|---|---|
| Resource type | Loại đối tượng trên nền tảng |
| Resource ID | Định danh duy nhất theo provider |
| Name/Tags | Tên và nhãn nhận diện |
| Account/Project | Phạm vi sở hữu cloud |
| Region/Zone | Vị trí triển khai |
| Environment | Môi trường phục vụ |
| Service | Dịch vụ hoặc hệ thống sử dụng |
| Owner | Nhóm chịu trách nhiệm |
| Dependencies | Các tài nguyên liên quan |
| Lifecycle | Production, temporary, shared, deprecated |
| Current manager | Terraform, công cụ khác, console hoặc chưa rõ |
| Candidate action | Import, reference, exclude hoặc investigate |
| Evidence | Nguồn và thời điểm xác minh |

### 3.1. Ví dụ inventory rút gọn

| Resource | ID minh họa | Owner | Quan hệ | Đề xuất ban đầu |
|---|---|---|---|---|
| VPC | vpc-0a12... | Platform Network | Chứa subnet | Import vào network state |
| Private subnet | subnet-0b23... | Platform Network | Thuộc VPC | Import sau khi xác định VPC |
| Security group dùng chung | sg-0c34... | Security Platform | Được nhiều ứng dụng dùng | Xác minh owner và ranh giới |
| IAM role ứng dụng | role/app-runtime | Application Team | Gắn với workload | Import nếu team sở hữu vòng đời |
| DNS zone trung tâm | zone-0d45... | Core Infrastructure | Nhiều hệ thống sử dụng | Có thể reference hoặc quản lý riêng |
| Temporary test instance | i-0e56... | Developer | Không có vòng đời dài | Loại khỏi phạm vi hoặc xử lý riêng |

ID trong bảng chỉ minh họa cấu trúc inventory. Khi làm thật, dùng ID lấy từ nguồn inventory và xác minh bằng API/provider phù hợp.

### 3.2. Chuẩn hóa định danh

Một resource có thể có tên giống nhau ở nhiều region hoặc account. Không dùng tên hiển thị làm định danh duy nhất.

Ưu tiên lưu ID provider, account/project, region và resource type. Với resource có định danh composite, ghi đầy đủ thành phần mà lệnh import hoặc import block cần.

### 3.3. Nhận diện resource trùng hoặc không còn tồn tại

Đối chiếu ID với API hiện tại và trạng thái hoạt động. Inventory cũ có thể giữ resource đã bị xóa; tên có thể được tái sử dụng cho đối tượng mới.

Không import chỉ dựa trên tên trong CMDB hoặc tag. Xác minh resource ID và phạm vi cloud trước khi thêm vào state.

## 4. Phân loại tài nguyên trước khi import

Sau kiểm kê, phân loại mỗi resource theo mục tiêu quản lý. Có thể dùng bốn nhóm chính.

### 4.1. Nhóm A — Terraform sẽ quản lý trực tiếp

Chọn nhóm này khi:

- Nhóm có quyền và trách nhiệm thay đổi vòng đời resource.
- Resource thuộc phạm vi của root module/state đã xác định.
- Provider có resource type và hỗ trợ import.
- Các thuộc tính cần quản lý có thể mô tả bằng HCL.
- Có thể kiểm soát dependency và tác động thay đổi.
- Có owner chịu trách nhiệm review và vận hành.

Ví dụ: VPC riêng của ứng dụng do Platform Network sở hữu, subnet và route table trong cùng phạm vi quản lý.

### 4.2. Nhóm B — Chỉ tham chiếu bằng data source

Dùng data source khi nhóm cần đọc thông tin nhưng không sở hữu vòng đời của resource.

Ví dụ:

- VPC trung tâm do đội Core Network quản lý.
- AMI được phát hành bởi nhóm image platform.
- Hosted zone dùng chung do đội DNS sở hữu.
- KMS key do nhóm security quản lý.
- Subnet được cấp sẵn cho workload nhưng không thuộc quyền thay đổi của nhóm.

Data source cho phép cấu hình đọc các thuộc tính cần dùng. Nó không đưa resource vào state dưới dạng resource do module hiện tại quản lý.

Không import một resource chỉ để lấy ID hoặc thuộc tính nếu data source đáp ứng nhu cầu. Import tạo trách nhiệm quản lý và có thể dẫn tới plan thay đổi ngoài quyền của nhóm.

### 4.3. Nhóm C — Loại khỏi phạm vi

Một số tài nguyên không nên được đưa vào đợt tiếp nhận:

- Resource thuộc nhóm khác và không có thỏa thuận chuyển ownership.
- Tài nguyên tạm thời hoặc đang chờ xóa.
- Resource do dịch vụ quản lý tự tạo và không được hỗ trợ import theo cách dự kiến.
- Resource có rủi ro cao nhưng chưa có owner hoặc phương án phục hồi.
- Resource ngoài account, region hoặc hệ thống đã thống nhất.

Ghi lý do loại trừ và owner hiện tại. “Không import” cần là quyết định có thể giải thích, không phải một khoảng trống không ai chịu trách nhiệm.

### 4.4. Nhóm D — Cần điều tra hoặc xử lý trước

Đưa vào nhóm chờ khi:

- Không xác định được owner.
- Không rõ resource phục vụ dịch vụ nào.
- ID hoặc trạng thái thực tế chưa xác minh.
- Provider chưa có import support rõ ràng.
- Resource đang drift hoặc có thay đổi ngoài kế hoạch.
- Resource có quan hệ phụ thuộc chưa được hiểu.
- Có dấu hiệu tài nguyên trùng với state Terraform khác.

Không cố import để “xem Terraform phản ứng thế nào”. Hoàn tất điều tra, chọn owner và cập nhật phạm vi trước.

### 4.5. Ma trận quyết định

| Câu hỏi | Có | Không |
|---|---|---|
| Nhóm có ownership và quyền quản lý vòng đời? | Tiếp tục đánh giá | Reference hoặc exclude |
| Resource thuộc đúng account/environment/scope? | Tiếp tục | Dừng, xác minh phạm vi |
| Provider có hỗ trợ import cho resource type? | Tiếp tục | Điều tra phương án khác |
| Có ID/identity chính xác? | Tiếp tục | Chưa import |
| State đích đã xác định và không có owner khác? | Tiếp tục | Dừng và giải quyết ownership |
| Có thể mô tả cấu hình và review plan? | Lập kế hoạch import | Hoãn hoặc thiết kế lại |

Một câu trả lời “không rõ” được xử lý như điều kiện chưa sẵn sàng. Cần có bằng chứng trước khi chuyển sang bước ghi state.

## 5. Xác định ownership và quyền quản lý

Ownership không chỉ là ai tạo ra resource. Nhóm cần xác định ai chịu trách nhiệm về cấu hình, thay đổi, chi phí, bảo mật và sự cố của resource.

Các câu hỏi cần làm rõ:

- Ai là owner kỹ thuật?
- Ai có quyền thay đổi resource?
- Ai phê duyệt thay đổi production?
- Có nhóm nào khác đang quản lý resource bằng Terraform hoặc công cụ IaC khác?
- Resource có phải tài sản dùng chung không?
- Nếu import, nhóm nào sẽ xử lý incident và drift?
- Ai chịu trách nhiệm backup, phục hồi hoặc decommission?

### 5.1. Không để hai state cùng quản lý một resource

Một đối tượng thực tế nên có một địa chỉ quản lý có thẩm quyền trong state được chọn. Import cùng một resource vào hai state độc lập có thể khiến hai root module cùng nghĩ rằng chúng có quyền thay đổi hoặc destroy đối tượng đó.

Hậu quả có thể gồm:

- Hai pipeline tạo plan trái ngược.
- Một state cập nhật resource mà state còn lại không biết.
- Một nhóm vô tình xóa resource do nhóm khác đang sử dụng.
- Drift và state reconciliation khó giải thích.
- Không xác định được ai có quyền xử lý sự cố.

Trước khi import, hỏi owner xem resource đã được Terraform quản lý ở state khác chưa. Kiểm tra các repository và hệ thống IaC liên quan theo quy trình nội bộ; nếu không thể xác minh, đánh dấu chưa sẵn sàng.

### 5.2. Xác định chuyển giao ownership

Nếu resource hiện do nhóm khác quản lý, cần thỏa thuận chuyển giao:

1. Owner hiện tại xác nhận resource và vòng đời.
2. Hai nhóm thống nhất state đích và thời điểm chuyển.
3. Tạm dừng pipeline có thể thay đổi resource trong cửa sổ chuyển giao.
4. Thực hiện quy trình chuyển state hoặc loại resource khỏi state cũ theo kế hoạch.
5. Import vào state mới.
6. Xác minh plan và quyền apply.
7. Owner mới xác nhận nhận trách nhiệm.

Không import vào state mới trước khi xử lý ownership cũ. Việc chỉ thêm resource vào state mới không tự động gỡ nó khỏi state cũ.

## 6. Lập bản đồ dependency

Tài nguyên hạ tầng thường phụ thuộc vào nhau. Một ứng dụng có thể cần VPC, subnet, route table, security group, IAM role, load balancer, database và DNS. Import thiếu quan hệ sẽ làm cấu hình khó hiểu và plan có thể thay đổi tài nguyên nền tảng không mong muốn.

Bản đồ dependency giúp xác định:

- Resource nào là nền tảng.
- Resource nào phụ thuộc resource khác.
- Thuộc tính ID nào cần truyền qua output/input.
- Thành phần nào dùng chung.
- Thứ tự tiếp nhận hợp lý.
- Ranh giới state nào phù hợp.

Ví dụ một phần dependency graph:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnets"]
    VPC --> ROUTE["Route tables"]
    SUBNET --> EC2["Application instances"]
    SG["Security groups"] --> EC2
    IAM["IAM role"] --> EC2
    SUBNET --> LB["Load balancer"]
    SG --> LB
    LB --> DNS["DNS record"]
    DB["Database"] --> APP["Application"]
    EC2 --> APP
~~~

Sơ đồ cần được điều chỉnh theo hạ tầng thật. Không phải mọi quan hệ vận hành đều là dependency Terraform; chỉ đưa quan hệ dữ liệu hoặc thứ tự cần thiết vào cấu hình khi có cơ sở.

### 6.1. Phân biệt dependency dữ liệu và quan hệ sử dụng

Một instance có thể sử dụng security group, nhưng dependency trong HCL nên được biểu diễn bằng tham chiếu ID:

~~~hcl
resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

Tham chiếu resource tạo dependency graph. Nếu resource được quản lý trong module khác, truyền ID qua output/input của module.

Không thêm depends_on chỉ vì hai tài nguyên có liên quan về mặt nghiệp vụ. Dùng tham chiếu dữ liệu khi có thể; chỉ dùng depends_on cho quan hệ thứ tự không thể biểu diễn bằng dữ liệu.

### 6.2. Xác định tài nguyên dùng chung

Một số resource có nhiều consumer:

- VPC hoặc subnet trung tâm.
- DNS zone.
- KMS key.
- IAM policy dùng chung.
- Security group chuẩn của tổ chức.
- Logging hoặc monitoring workspace.

Nếu nhiều hệ thống sử dụng một resource, hãy xác định owner và vòng đời của nó. Có thể đặt resource dùng chung trong một root module riêng, còn các root module ứng dụng chỉ tham chiếu output hoặc data source.

### 6.3. Chọn thứ tự import theo dependency

Thường nên tiếp nhận các thành phần nền tảng trước rồi mới tới workload phụ thuộc:

1. Network foundation.
2. Subnet, route table và security group.
3. IAM role/policy.
4. Load balancer, compute và database.
5. DNS, monitoring và integration.

Thứ tự này là gợi ý. Cần dựa trên dependency thực tế và khả năng import của từng resource type. Import không nhất thiết yêu cầu tạo resource theo thứ tự dependency vì đối tượng đã tồn tại, nhưng cấu hình HCL và quá trình reconcile cần thể hiện đúng quan hệ.

## 7. Chọn ranh giới root module và state

Một root module sở hữu state cho toàn bộ resource được quản lý trong lần triển khai đó. Trước khi import, quyết định resource thuộc root module nào và state location nào.

Có thể chọn ranh giới theo:

- Ownership team.
- Vòng đời triển khai.
- Mức độ phụ thuộc.
- Blast radius.
- Quyền đọc/ghi backend.
- Tần suất thay đổi.
- Quy trình phê duyệt.
- Yêu cầu bảo mật và audit.

### 7.1. Ví dụ chia state theo vòng đời

Một hệ thống có thể tách:

| Root module | Phạm vi | Owner |
|---|---|---|
| network-foundation | VPC, subnet, route, shared network policy | Platform Network |
| identity-foundation | IAM role và policy nền tảng | Security Platform |
| application-runtime | Compute, load balancer và scaling | Application Platform |
| data-platform | Database, storage và backup policy | Data Platform |

Không cần tạo một state cho từng resource. Tách quá nhỏ sẽ làm tăng công việc truyền dữ liệu giữa các state và vận hành pipeline. Tách quá lớn lại tạo blast radius và ownership chồng lấn. Chọn ranh giới theo vòng đời và trách nhiệm thực tế.

### 7.2. Phân biệt module với state boundary

Chuyển resource vào child module không tạo state riêng. Nếu tất cả child module được gọi từ một root module, chúng vẫn nằm trong cùng state.

Nếu muốn tách state, cần có root module độc lập và backend/state location riêng. Khi tách, xác định cách các root module trao đổi dữ liệu qua output, remote state, parameter store hoặc cơ chế được tổ chức phê duyệt.

### 7.3. Không import cùng một resource vào nhiều state

Trước khi import, đối chiếu resource ID với danh mục state và owner. Nếu resource đã có trong state khác, không tạo một bản ghi thứ hai. Thực hiện chuyển ownership/state theo quy trình riêng và xác minh state cũ không còn quản lý resource đó.

## 8. Đánh giá khả năng import của provider

Terraform Core cung cấp cơ chế import, nhưng việc import một resource cụ thể phụ thuộc provider và resource type. Không phải mọi resource type đều hỗ trợ import hoặc có cùng định dạng identity.

Trước khi import, cần kiểm tra:

- Provider source và version đang được root module sử dụng.
- Resource type có hỗ trợ import trong phiên bản provider đó không.
- Định dạng ID hoặc import identity cần truyền.
- Resource có nhiều thành phần định danh hay không.
- Import có yêu cầu thuộc tính bổ sung hoặc identity block không.
- Có giới hạn hoặc lưu ý đặc biệt trong tài liệu provider không.

Tài liệu provider đúng phiên bản là nguồn tham chiếu chính cho import format. Không đoán ID từ tên resource hoặc dùng cú pháp của một resource type khác.

### 8.1. Resource ID có thể không đơn giản

Một số resource dùng một ID đơn như VPC ID hoặc bucket name. Resource khác có thể cần chuỗi composite gồm nhiều thành phần như account, region, parent ID hoặc tên policy.

Ví dụ định dạng minh họa:

~~~text
resource A: single-id
resource B: parent-id/child-id
resource C: account-id:region:name
~~~

Các chuỗi trên chỉ minh họa rằng import identity có thể có cấu trúc khác nhau; chúng không phải định dạng thực tế của provider cụ thể. Luôn dùng định dạng trong tài liệu import của resource type.

### 8.2. Phân biệt resource import với data source

Resource đại diện cho đối tượng có vòng đời Terraform quản lý. Data source dùng để đọc dữ liệu về đối tượng hiện có.

Nếu nhóm không sở hữu vòng đời, hoặc chỉ cần tra cứu ID/metadata, hãy cân nhắc data source thay vì import resource. Import không biến một data source thành resource quản lý và không cần thiết chỉ để truy vấn thông tin.

### 8.3. Kiểm tra giới hạn của provider

Có thể provider hỗ trợ import một số resource nhưng không hỗ trợ resource type khác. Một số loại resource có thể import được nhưng thiếu khả năng đọc lại một số thuộc tính hoặc có hành vi diff đặc biệt.

Trước khi mở rộng phạm vi, tạo một thử nghiệm có kiểm soát ở môi trường không quan trọng, review tài liệu và plan. Không thử import trực tiếp resource production khi chưa hiểu identity và hành vi provider.

## 9. Đánh giá cấu hình hiện tại và drift

Trước khi import, ghi nhận trạng thái thực tế và so sánh với cấu hình mong muốn. Resource đang chạy có thể đã được chỉnh sửa thủ công, có default do cloud tự đặt hoặc mang các thuộc tính cũ không còn phù hợp.

Cần phân biệt:

- **Observed configuration:** thuộc tính đang có trên cloud.
- **Desired configuration:** thuộc tính nhóm muốn duy trì bằng Terraform.
- **Provider schema:** các argument và attribute mà resource type hỗ trợ.
- **Terraform state:** dữ liệu Terraform đang lưu, nếu resource đã được quản lý trước đó.

### 9.1. Tạo baseline hiện trạng

Với từng resource candidate, ghi:

- Thuộc tính quan trọng đang có.
- Tag/label và owner.
- Network exposure và quyền truy cập.
- Encryption, backup và retention.
- Capacity, scaling và availability.
- Dependencies và consumer.
- Những thuộc tính không thể đọc hoặc không được provider quản lý.

Baseline giúp nhóm nhận biết plan sau import đang đề xuất thay đổi gì so với hiện trạng.

### 9.2. Không nhầm default với cấu hình chủ động

Provider có thể áp dụng default khi argument bị bỏ qua. Nếu giá trị trên cloud khác default hoặc có ý nghĩa vận hành, cần khai báo rõ trong HCL để tránh diff ngoài dự kiến.

Ngược lại, không cần sao chép mọi thuộc tính computed-only vào cấu hình. Phân biệt argument người dùng có thể quản lý với attribute do provider/cloud trả về.

### 9.3. Drift cần được quyết định trước khi import

Nếu resource đã drift so với tiêu chuẩn, nhóm cần quyết định:

- Chấp nhận trạng thái hiện tại và ghi vào HCL.
- Đưa resource về cấu hình chuẩn trước khi import.
- Import trước rồi tạo plan để reconcile trong một thay đổi riêng.
- Hoãn import cho tới khi owner xử lý sự cố.

Không tự động dùng apply để “sửa hết drift” ngay sau import. Plan có thể chứa replacement hoặc destroy; cần review riêng với owner.

## 10. Kiểm tra rủi ro và khả năng phục hồi

Đưa resource vào state làm thay đổi cách nhóm quản lý nó. Trước khi làm, đánh giá tác động nếu import hoặc lần apply đầu tiên có vấn đề.

### 10.1. Đánh giá mức độ quan trọng

Phân loại tài nguyên theo mức ảnh hưởng:

| Mức | Ví dụ | Yêu cầu trước import |
|---|---|---|
| Thấp | Tài nguyên thử nghiệm có thể tạo lại | Xác minh owner và ID |
| Trung bình | Shared service không chứa dữ liệu quan trọng | Dependency map, plan review và backup |
| Cao | Network, IAM, database production | Owner approval, baseline, recovery plan, cửa sổ thay đổi |
| Rất cao | Identity/control plane hoặc state backend | Review độc lập, kiểm thử phương án phục hồi và kế hoạch chuyển giao |

Mức độ rủi ro phải theo chính sách tổ chức và tác động thực tế. Một security group nhỏ nhưng mở đường truy cập quản trị có thể có mức rủi ro cao hơn một compute instance lớn trong môi trường thử nghiệm.

### 10.2. Backup và bảo vệ state đích

Trước khi import vào state đang tồn tại:

- Xác nhận backend và workspace đúng.
- Kiểm tra state hiện tại và owner.
- Xác nhận backup/versioning theo chính sách.
- Biết cách phục hồi và ai có quyền thực hiện.
- Không lưu bản state hoặc plan vào nơi công khai.
- Không để hai pipeline cùng thao tác state trong thời gian import.

State có thể chứa dữ liệu nhạy cảm. Bảo vệ state, plan artifact và log trong suốt quá trình.

### 10.3. Xác định điều kiện dừng

Dừng đợt import nếu:

- Không xác định được resource ID.
- Ownership đang tranh chấp.
- Resource có trong state khác.
- Provider import identity chưa rõ.
- Dependency quan trọng chưa được xác định.
- Backend/workspace không khớp.
- Plan sau import có destroy hoặc replacement chưa được giải thích.
- Không có người phê duyệt thay đổi có rủi ro cao.

Điều kiện dừng cần được thống nhất trước để người thực hiện không phải tự quyết định trong lúc đang thao tác production.

## 11. Thiết kế địa chỉ Terraform trước khi import

Địa chỉ resource là tên Terraform dùng để quản lý đối tượng trong cấu hình và state. Cần chọn địa chỉ ổn định trước khi import vì đổi tên sau này sẽ cần migration state hoặc block moved.

Ví dụ:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block = "10.90.0.0/16"

  tags = {
    Name = "shared-network"
  }
}
~~~

Địa chỉ là **aws_vpc.shared**. Khi import, phải trỏ chính xác vào địa chỉ này.

### 11.1. Chọn tên theo vai trò và phạm vi

Tên nên giúp người đọc hiểu mục đích:

- **main** cho resource chính khi module chỉ quản lý một đối tượng cùng loại.
- **private** hoặc **public** cho nhóm subnet theo chức năng.
- **application** cho resource phục vụ workload cụ thể.
- **shared** cho tài nguyên dùng chung thuộc owner rõ ràng.

Tránh đặt tên chỉ theo ID cloud hoặc tên người tạo. ID có thể được dùng làm input/identity; địa chỉ Terraform nên phản ánh vai trò trong cấu hình.

### 11.2. Chọn count hay for_each

Nếu resource có khóa logic ổn định, **for_each** thường giúp địa chỉ dễ nhận diện hơn:

~~~hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}
~~~

Địa chỉ có dạng:

~~~text
aws_subnet.private["app-a"]
aws_subnet.private["app-b"]
~~~

Với resource đã tồn tại, chọn key có ý nghĩa và ổn định. Không dùng chỉ số list thay đổi theo thứ tự nếu có thể dùng key logic rõ ràng.

### 11.3. Tính trước địa chỉ import

Nếu resource nằm trong module hoặc dùng for_each, địa chỉ import cần bao gồm đầy đủ module path và key.

Ví dụ:

~~~text
module.network.aws_vpc.main
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.web["blue"]
~~~

Khi truyền địa chỉ có dấu ngoặc và dấu nháy qua shell, cần quoting đúng theo shell đang sử dụng. Xác nhận Terraform nhận đúng một địa chỉ trước khi chạy lệnh import.

## 12. Chuẩn bị HCL trước khi import

Trước khi ghi state, tạo resource block tương ứng với resource type và địa chỉ dự kiến. Cấu hình cần mô tả những thuộc tính mà nhóm muốn Terraform duy trì.

Ví dụ một VPC hiện có:

~~~hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.90.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "legacy-network"
    Environment = "production"
  }
}
~~~

Các giá trị trong ví dụ cần được thay bằng giá trị xác minh từ resource thực tế và chính sách nhóm. Không sao chép ví dụ vào production mà chưa đối chiếu.

### 12.1. Khai báo đủ thuộc tính có ý nghĩa

Một cấu hình import nên:

- Mô tả các argument quan trọng và có thể quản lý.
- Dùng input variable cho giá trị theo môi trường.
- Khai báo tag/label theo chính sách.
- Giữ nguyên thuộc tính cần thiết để tránh diff không mong muốn.
- Không cố khai báo attribute chỉ đọc hoặc computed-only.
- Dùng output/input để thể hiện dependency.

Không nhất thiết phải khai báo mọi thuộc tính provider trả về. Mục tiêu là cấu hình rõ ràng, có thể duy trì và phản ánh trạng thái mong muốn.

### 12.2. Không đưa secret vào HCL hoặc inventory

Nếu resource có password, token hoặc secret, dùng secret manager hoặc cơ chế cấp biến được bảo vệ. Tránh ghi giá trị nhạy cảm vào Markdown, ticket, shell history hoặc plan review không kiểm soát.

Đánh dấu variable/output sensitive giúp hạn chế hiển thị trong một số đầu ra, nhưng state và plan vẫn cần được bảo vệ.

## 13. Chọn phương thức import

Terraform hỗ trợ hai cách phổ biến: lệnh CLI truyền thống và import block khai báo trong HCL.

### 13.1. Lệnh terraform import

Cú pháp tổng quát:

~~~bash
terraform import ADDRESS ID
~~~

Ví dụ:

~~~bash
terraform import aws_vpc.existing vpc-0a12bc34de56f7890
~~~

Lệnh này nhập một đối tượng vào địa chỉ resource đã chỉ định trong state của root module hiện tại. Định dạng ID phụ thuộc resource type và provider.

Với phương thức CLI truyền thống, resource block tương ứng cần tồn tại trong cấu hình để Terraform biết địa chỉ đích. Lệnh import cập nhật state; nó không tự viết đầy đủ cấu hình HCL cho resource.

Sau import, chạy plan để xem cấu hình hiện tại có khớp với trạng thái provider đọc được không.

### 13.2. Import block trong HCL

Import block được hỗ trợ từ Terraform 1.5.0 trở lên. Ví dụ:

~~~hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.90.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "legacy-network"
  }
}

import {
  to = aws_vpc.existing
  id = "vpc-0a12bc34de56f7890"
}
~~~

Import block khai báo địa chỉ đích và identity của tài nguyên. Khi chạy plan, Terraform hiển thị hành động import cùng các thay đổi cấu hình có thể xảy ra. Khi apply kế hoạch đã được review, Terraform ghi resource vào state.

Ưu điểm của import block là thao tác được lưu trong repository, có thể review qua pull request và áp dụng theo quy trình plan/apply thông thường. Sau khi import hoàn tất, nhóm có thể bỏ import block nếu không còn cần thiết, nhưng phải giữ resource configuration.

### 13.3. So sánh hai cách

| Tiêu chí | terraform import | import block |
|---|---|---|
| Cách khai báo | Lệnh CLI | HCL trong repository |
| Review trước | Thường cần quy trình riêng quanh thao tác CLI | Có thể review trong plan và pull request |
| Hỗ trợ nhiều resource | Chạy từng lệnh | Có thể khai báo nhiều import block |
| Ghi state | Trực tiếp trong thao tác import | Khi apply kế hoạch chứa import |
| Cấu hình HCL | Cần chuẩn bị resource block | Cần resource block hoặc có thể kết hợp generate config |
| Phù hợp | Import đơn lẻ, workflow cũ hoặc thao tác có kiểm soát | Import có review, tái lập và tích hợp CI/CD |

Cả hai cách đều cần ID chính xác, địa chỉ hợp lệ, provider support và quyền truy cập. Import block không loại bỏ yêu cầu review plan.

### 13.4. Sinh cấu hình với generate-config-out

Trong một số trường hợp, Terraform có thể hỗ trợ tạo cấu hình khởi đầu cho resource được khai báo trong import block bằng tùy chọn **-generate-config-out** của lệnh plan:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Cách dùng cụ thể phụ thuộc phiên bản Terraform và cấu hình import. Đây là công cụ hỗ trợ tạo bản nháp HCL, không phải bằng chứng rằng cấu hình đã hoàn chỉnh hoặc phù hợp với chuẩn nội bộ.

Sau khi sinh, cần review:

- Argument được tạo và giá trị default.
- Thuộc tính provider không thể quản lý.
- Tên và cấu trúc resource.
- Tag/label và naming convention.
- Input/output cần đưa thành biến.
- Dependency và module boundary.
- Các thuộc tính nhạy cảm.

Không apply chỉ vì Terraform đã sinh được cấu hình. Chỉnh sửa, review và plan lại cho tới khi diff có chủ đích.

## 14. Quy trình tiếp nhận một đợt tài nguyên

Một đợt import nên được chia thành nhóm nhỏ theo domain hoặc dependency. Không nhập toàn bộ account trong một lần.

### Bước 1 — Chốt phạm vi

Ghi rõ account/project, region, môi trường, resource type, hệ thống và owner tham gia. Đánh dấu ngoài phạm vi ngay trong inventory.

### Bước 2 — Xác minh ownership

Xác nhận nhóm nào chịu trách nhiệm, resource đã được IaC khác quản lý chưa và có cần chuyển giao hay không.

### Bước 3 — Phân loại

Gán mỗi resource vào nhóm manage, reference, exclude hoặc investigate. Chỉ các resource đã sẵn sàng mới đi tiếp.

### Bước 4 — Lập dependency map

Xác định quan hệ parent/child, resource dùng chung, thứ tự và state boundary. Kiểm tra không có hai root module cùng nhận một resource.

### Bước 5 — Xác minh provider import support

Kiểm tra provider source/version, resource type, import identity và giới hạn của provider.

### Bước 6 — Chọn địa chỉ và viết HCL

Thiết kế địa chỉ ổn định, input/output, tag và dependency. Chuẩn bị resource block hoặc import block.

### Bước 7 — Review kế hoạch import

Review danh sách resource, identity, state đích, rủi ro và plan. Đảm bảo không có create/destroy/replacement ngoài dự kiến.

### Bước 8 — Import theo nhóm nhỏ

Bắt đầu từ một nhóm có rủi ro thấp hoặc một domain nền tảng đã được xác nhận. Sau mỗi nhóm, kiểm tra state và plan trước khi mở rộng.

### Bước 9 — Reconcile cấu hình

Điều chỉnh HCL để phản ánh trạng thái mong muốn. Nếu cần thay đổi hạ tầng, tạo thay đổi riêng có review thay vì trộn với thao tác tiếp nhận.

### Bước 10 — Bàn giao ownership

Cập nhật README, runbook, owner, state location, pipeline và lịch sử tiếp nhận. Owner mới xác nhận có thể vận hành resource.

## 15. Đọc plan sau import

Sau khi import, plan là bước kiểm tra quan trọng để xác nhận cấu hình và state phù hợp với hạ tầng thực tế.

Chạy:

~~~bash
terraform plan
~~~

Đọc từng resource và phân loại thay đổi:

| Ký hiệu thường gặp | Ý nghĩa | Câu hỏi review |
|---|---|---|
| No changes | Cấu hình khớp trạng thái Terraform quan sát được | Có đủ thuộc tính quan trọng và đúng owner không? |
| Create | Terraform muốn tạo resource | Có phải resource đã bị bỏ sót hoặc import sai địa chỉ? |
| Update in-place | Terraform muốn sửa thuộc tính | Thay đổi có được chủ động chấp nhận không? |
| Destroy | Terraform muốn xóa resource | Vì sao resource không còn trong cấu hình? |
| Replace | Terraform muốn thay resource | Có nguy cơ downtime hoặc mất dữ liệu không? |
| Unknown | Giá trị chỉ biết sau apply | Có ảnh hưởng quyết định review không? |

### 15.1. Plan có create sau import

Nếu plan đề xuất create một resource đã tồn tại, có thể:

- Resource chưa được import.
- Import ID sai hoặc thuộc account/region khác.
- Địa chỉ HCL không trùng địa chỉ trong state.
- Resource type hoặc provider mapping không đúng.
- State được đọc từ backend/workspace khác.

Dừng lại và kiểm tra địa chỉ, ID, backend và workspace. Không apply để “thử xem” vì Terraform có thể tạo thêm một đối tượng trùng lặp.

### 15.2. Plan có update in-place

Một số thuộc tính thực tế khác cấu hình hoặc provider có default khác. Xác định thay đổi nào là chủ đích, thay đổi nào do thiếu argument hoặc dữ liệu inventory chưa đúng.

Nếu muốn giữ trạng thái hiện tại, cập nhật HCL bằng giá trị đã xác minh. Nếu muốn chuẩn hóa, tạo thay đổi riêng và đánh giá tác động.

### 15.3. Plan có replacement hoặc destroy

Replacement/destroy là tín hiệu cần dừng để review. Kiểm tra thuộc tính nào buộc thay thế, resource có dữ liệu hoặc dependency quan trọng không và liệu provider có thay đổi behavior giữa phiên bản hay không.

Không apply chỉ để làm plan sạch. Mục tiêu là quản lý đúng hạ tầng với thay đổi được phê duyệt, không phải loại bỏ mọi diff bằng mọi giá.

## 16. Quản lý thay đổi địa chỉ sau import

Sau khi resource đã nằm trong state, đổi tên resource hoặc di chuyển module có thể làm Terraform nghĩ đó là địa chỉ cũ bị xóa và địa chỉ mới được tạo.

Có thể dùng **moved block** để mô tả chuyển địa chỉ trong cấu hình:

~~~hcl
moved {
  from = aws_vpc.existing
  to   = module.network.aws_vpc.main
}
~~~

Terraform dùng thông tin này để chuyển địa chỉ state trong quá trình plan/apply mà không tạo lại resource, nếu thao tác di chuyển hợp lệ. Cần review plan để xác nhận Terraform nhận diện là move thay vì destroy/create.

Nếu refactor module hoặc for_each, lập danh sách địa chỉ cũ và mới, kiểm tra key ổn định và ghi lại migration. Không sửa trực tiếp JSON state bằng tay như cách đổi tên resource thông thường.

## 17. Những trường hợp nên hoãn import

Không nên tiếp tục import khi:

- Resource đang trong incident hoặc thay đổi production khẩn cấp.
- Owner chưa đồng ý nhận trách nhiệm.
- Có pipeline khác đang quản lý cùng resource.
- State/backend chưa được bảo vệ hoặc chưa xác định.
- Provider import format chưa được xác minh.
- Resource có dependency chưa hiểu.
- Plan có replacement/destroy ngoài dự kiến.
- Không có backup hoặc quy trình phục hồi phù hợp.
- Resource sắp decommission hoặc được thay thế.
- Dữ liệu inventory đã cũ hoặc không xác định được ID.

Hoãn import là một quyết định quản lý phạm vi hợp lệ. Ghi rõ điều kiện còn thiếu, owner chịu trách nhiệm và thời điểm xem xét lại.

## 18. Checklist trước khi import

Dùng checklist này cho từng nhóm resource:

- [ ] Account/project, region và môi trường đã xác minh.
- [ ] Resource ID được kiểm tra từ nguồn đáng tin cậy.
- [ ] Owner kỹ thuật và nhóm chịu trách nhiệm đã xác nhận.
- [ ] Resource chưa được quản lý bởi state khác hoặc đã có kế hoạch chuyển giao.
- [ ] Quyết định manage/reference/exclude/investigate được ghi nhận.
- [ ] Dependency và consumer đã được lập bản đồ.
- [ ] Root module, backend, workspace và state location đã xác định.
- [ ] Provider source/version và import support đã kiểm tra.
- [ ] Import identity/ID format được xác nhận theo tài liệu provider.
- [ ] Địa chỉ Terraform ổn định và không trùng.
- [ ] Resource configuration mô tả thuộc tính quan trọng.
- [ ] Baseline hiện trạng và drift đã được đánh giá.
- [ ] Backup/state recovery và quyền truy cập đã được xác nhận.
- [ ] Plan không có create/destroy/replacement ngoài dự kiến.
- [ ] Owner/reviewer/approver và điều kiện dừng đã thống nhất.
- [ ] Runbook và handoff được cập nhật sau khi tiếp nhận.

## 19. Ghi nhớ

Trước khi đưa tài nguyên hiện có vào Terraform, hãy kiểm kê đúng account, region và môi trường; xác minh ID, owner, trạng thái và dependency. Phân loại từng resource thành nhóm Terraform quản lý, data source chỉ tham chiếu, loại khỏi phạm vi hoặc cần điều tra thêm. Không import một resource nếu ownership chưa rõ hoặc một state khác đang quản lý nó.

Chọn root module và state theo vòng đời, quyền truy cập và blast radius. Kiểm tra provider có hỗ trợ import, xác minh identity format, thiết kế địa chỉ ổn định và viết HCL phản ánh trạng thái mong muốn. Import bằng CLI hoặc import block đều cần review; import block có thể đưa thao tác vào quy trình plan/apply có thể kiểm soát.

Sau import, đọc plan để phát hiện create, update, replacement hoặc destroy. Điều chỉnh cấu hình và xử lý drift theo quyết định có phê duyệt. Chỉ khi state, cấu hình, ownership và quy trình vận hành đều rõ ràng, tài nguyên mới thực sự được tiếp nhận an toàn vào Terraform.
