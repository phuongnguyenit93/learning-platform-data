# Cloud resource: kiểm kê tài nguyên cloud và xác định chủ sở hữu

**Cloud resource** là tài nguyên được tạo, cấu hình hoặc vận hành trên nền tảng điện toán đám mây. Tài nguyên có thể là máy ảo, container, cụm Kubernetes, cơ sở dữ liệu, object storage, mạng ảo, load balancer, hàm serverless, khóa mã hóa, tài khoản dịch vụ, chính sách IAM hoặc thành phần quản trị khác. Mỗi tài nguyên có thể lưu trữ dữ liệu, xử lý yêu cầu, tạo kết nối hoặc cấp quyền cho tài nguyên khác, vì vậy đều có thể góp phần hình thành bề mặt tấn công.

Kiểm kê cloud resource là quá trình phát hiện, định danh, phân loại và duy trì thông tin về các tài nguyên cloud trong phạm vi tổ chức quản lý. Mục tiêu không chỉ là đếm số máy ảo hay liệt kê dịch vụ đang chạy. Một danh mục hữu ích phải cho biết tài nguyên nào tồn tại, phục vụ mục đích gì, chứa hoặc xử lý dữ liệu nào, có thể được tiếp cận từ đâu, phụ thuộc vào thành phần nào và ai chịu trách nhiệm quản lý.

Trong bối cảnh quản lý bề mặt tấn công, **chủ sở hữu tài sản** là nhóm hoặc cá nhân chịu trách nhiệm về mục đích sử dụng, cấu hình, rủi ro và việc xử lý vấn đề của tài nguyên. Người tạo tài nguyên không nhất thiết là chủ sở hữu lâu dài. Nếu tài nguyên không có chủ sở hữu rõ ràng, tổ chức có thể bỏ sót cảnh báo, không đánh giá được tính cần thiết hoặc không biết ai có thẩm quyền thay đổi và ngừng tài nguyên.

## 1. Vì sao cần kiểm kê cloud resource?

Cloud cho phép tạo và hủy tài nguyên nhanh chóng qua console, API, CLI, pipeline hoặc mã hạ tầng. Một nhóm có thể triển khai nhiều tài nguyên trong vài phút; tài nguyên thử nghiệm có thể bị quên sau khi dự án kết thúc; một dịch vụ mới có thể tự tạo log, snapshot, role hoặc endpoint phụ trợ. Do đó, danh sách được lập thủ công một lần thường nhanh chóng không còn phản ánh thực tế.

Kiểm kê có chủ sở hữu giúp tổ chức:

- **Biết phạm vi đang bảo vệ:** xác định tài khoản, subscription, project, region, dịch vụ và tài nguyên thuộc phạm vi quản lý.
- **Tìm điểm phơi lộ:** phát hiện endpoint công khai, cổng quản trị, storage mở, database có đường truy cập rộng hoặc dịch vụ không còn cần thiết.
- **Hiểu quyền và dữ liệu:** nối tài nguyên với danh tính, chính sách IAM, secret, khóa mã hóa và loại dữ liệu mà tài nguyên xử lý.
- **Phân tích quan hệ phụ thuộc:** biết một workload kết nối đến cơ sở dữ liệu nào, dùng role nào, lấy artifact ở đâu và được quản lý bởi pipeline nào.
- **Giao trách nhiệm xử lý:** chuyển phát hiện đến đúng nhóm, theo dõi thời hạn và xác minh kết quả.
- **Theo dõi thay đổi:** nhận biết tài nguyên mới, cấu hình thay đổi, tài nguyên bị bỏ quên hoặc thay đổi làm xuất hiện đường tấn công mới.

Một tài nguyên chưa được xác định không thể được đánh giá đầy đủ. Ngược lại, có tên tài nguyên trong danh mục cũng chưa chứng minh tài nguyên an toàn. Danh mục là nền tảng để liên kết bằng chứng, kiểm soát và trách nhiệm.

## 2. Phạm vi tài nguyên cloud cần nhận diện

Phạm vi kiểm kê nên bao gồm cả tài nguyên đang chạy và tài nguyên có thể tạo ảnh hưởng đến môi trường cloud. Không nên chỉ giới hạn ở máy chủ hoặc dịch vụ có địa chỉ IP.

| Nhóm tài nguyên | Ví dụ | Điểm cần chú ý khi kiểm kê |
|---|---|---|
| Tính toán | Virtual machine, autoscaling group, container, Kubernetes node, serverless function | Image, bản vá, cổng mở, workload identity, quyền thực thi |
| Lưu trữ và dữ liệu | Object storage, block volume, file share, database, data warehouse, snapshot, backup | Phân loại dữ liệu, quyền truy cập, mã hóa, chia sẻ và lưu giữ |
| Mạng | VPC/VNet, subnet, route table, security group, firewall, NAT, peering, load balancer | Ingress, egress, kết nối liên vùng và đường quản trị |
| Danh tính và bảo mật | User, group, role, service principal, managed identity, policy, key, secret, certificate | Quyền hiệu lực, trust relationship, thời hạn và khả năng thu hồi |
| Ứng dụng và tích hợp | API gateway, queue, event bus, webhook, function trigger, SaaS connector | Nguồn gọi, xác thực, dữ liệu trao đổi và giới hạn tin cậy |
| Quản trị và quan sát | Logging workspace, monitoring, audit trail, backup vault, configuration service | Phạm vi bao phủ, quyền sửa log, lưu giữ và khả năng khôi phục |
| Triển khai và chuỗi cung ứng | CI/CD runner, registry, artifact repository, deployment service, IaC state | Người sửa, danh tính triển khai, nguồn artifact và secret trong pipeline |
| Tài nguyên quản lý | Cloud account, subscription, project, organization, folder, policy boundary | Chủ sở hữu cấp cao, phân tách môi trường và chính sách kế thừa |

Tùy nền tảng, cùng một khái niệm có thể có tên khác nhau. Ví dụ, phạm vi quản lý cấp cao có thể là account, subscription hoặc project. Khi xây dựng danh mục đa cloud, nên chuẩn hóa khái niệm chung nhưng vẫn lưu loại tài nguyên và định danh gốc của nhà cung cấp để tránh mất thông tin.

### 2.1. Tài nguyên đang chạy và tài nguyên không hoạt động

Tài nguyên không có trạng thái “running” vẫn có thể quan trọng. Snapshot, image, backup, disk, DNS record, khóa mã hóa, role, policy, registry và cấu hình mạng có thể tiếp tục chứa dữ liệu hoặc cho phép truy cập. Tài nguyên đã dừng có thể được khởi động lại; tài nguyên bị bỏ quên có thể chứa dữ liệu nhạy cảm hoặc giữ lại quyền truy cập.

Vì vậy, cần kiểm kê theo sự tồn tại và khả năng tạo tác động, không chỉ theo trạng thái sử dụng hiện tại. Trạng thái như `stopped`, `disabled`, `detached` hoặc `unused` cần được ghi nhận và xác minh với chủ sở hữu trước khi quyết định giữ, sửa hay loại bỏ.

### 2.2. Tài nguyên tạm thời và tự động mở rộng

Autoscaling, container orchestration, serverless và môi trường preview có thể tạo hoặc xóa tài nguyên liên tục. Nếu chỉ dựa vào danh sách chụp tại một thời điểm, tổ chức có thể bỏ lỡ workload tồn tại ngắn hạn hoặc không liên kết được instance với dịch vụ gốc.

Với tài nguyên động, hãy lưu quan hệ với workload, deployment, autoscaling group, cluster, namespace, service hoặc template đã tạo ra nó. Nên tổng hợp theo nhóm tài nguyên và đồng thời giữ khả năng truy vết đến instance cụ thể khi điều tra. Sự kiện tạo, thay đổi và xóa tài nguyên giúp bổ sung dữ liệu giữa các lần quét định kỳ.

## 3. Các nguồn phát hiện và đối chiếu tài nguyên

Không có một nguồn duy nhất luôn phản ánh đầy đủ mọi tài nguyên. Nên kết hợp nhiều nguồn có mục đích khác nhau và ghi nhận nguồn gốc của từng bản ghi.

### 3.1. API kiểm kê và dịch vụ quản lý cloud

Cloud provider thường cung cấp API hoặc dịch vụ inventory/configuration để liệt kê tài nguyên theo account, subscription, project và region. Đây là nguồn quan trọng để truy vấn định danh, loại tài nguyên, trạng thái, cấu hình và một phần quan hệ. Cần xác nhận quyền đọc của tài khoản kiểm kê bao phủ đủ phạm vi, kể cả region hoặc dịch vụ ít được sử dụng.

Nếu tổ chức có nhiều tài khoản, hãy dùng cơ chế truy cập tập trung được phê duyệt để thu thập dữ liệu. Không nên giả định tài khoản quản trị ở một project nhìn thấy toàn bộ tài nguyên của tổ chức. Các ngoại lệ về region, partition, tenant hoặc dịch vụ chuyên biệt cần được ghi nhận.

### 3.2. Infrastructure as Code và cấu hình triển khai

Terraform, CloudFormation, Bicep, Pulumi hoặc công cụ tương tự mô tả tài nguyên mong muốn và giúp xác định nhóm chịu trách nhiệm triển khai. Tuy nhiên, mã hạ tầng không phải danh mục đầy đủ của trạng thái thực tế: tài nguyên có thể được tạo thủ công, bị thay đổi ngoài pipeline, được tạo bởi dịch vụ quản lý hoặc tồn tại từ trước khi IaC được áp dụng.

Hãy đối chiếu cấu hình khai báo với inventory thực tế để phát hiện drift, tài nguyên ngoài quản lý và tài nguyên đã khai báo nhưng không còn tồn tại. Trạng thái IaC cũng có thể chứa thông tin nhạy cảm hoặc định danh tài nguyên, nên cần bảo vệ quyền truy cập và lưu trữ.

### 3.3. Nguồn vận hành và bảo mật

Các nguồn bổ sung gồm CMDB, danh mục ứng dụng, hệ thống ticket, pipeline CI/CD, registry, DNS, certificate inventory, hệ thống IAM, công cụ giám sát, nhật ký audit, CSPM và hệ thống phát hiện workload. Mỗi nguồn nhìn thấy một góc khác nhau: DNS cho biết tên miền, IAM cho biết quan hệ quyền, pipeline cho biết đường triển khai, còn audit log cho biết ai đã tạo hoặc thay đổi tài nguyên.

Đối chiếu các nguồn giúp tìm ra tài nguyên chưa có chủ sở hữu, tài nguyên được tạo ngoài quy trình, tên miền trỏ đến endpoint cũ hoặc role không còn gắn với ứng dụng nào. Khi dữ liệu khác nhau, cần giữ lại thời điểm và nguồn quan sát để xác minh thay vì âm thầm ghi đè một giá trị.

### 3.4. Quan sát chủ động và xác minh có phạm vi

Quét mạng, truy vấn endpoint và kiểm tra cấu hình chủ động có thể bổ sung thông tin về khả năng tiếp cận. Những hoạt động này cần tuân theo phạm vi và quyền hạn đã được phê duyệt. Kết quả quan sát từ bên ngoài không thay thế inventory của control plane vì nó không thể nhìn thấy đầy đủ tài nguyên nội bộ, tài nguyên không công khai hoặc quyền hiệu lực.

Ưu tiên nguồn API và cấu hình có quyền đọc phù hợp; sử dụng kiểm tra chủ động khi cần xác minh một giả định cụ thể. Ghi lại phương pháp, thời điểm, phạm vi và giới hạn của kết quả để người đọc không hiểu nhầm một lần quét là bằng chứng bao phủ toàn bộ cloud.

## 4. Định danh và chuẩn hóa bản ghi tài nguyên

Một danh mục đa nguồn cần tránh việc cùng một tài nguyên xuất hiện thành nhiều bản ghi hoặc hai tài nguyên khác nhau bị gộp nhầm. Tên hiển thị thường không đủ để định danh vì tên có thể trùng hoặc thay đổi.

Nên dùng định danh ổn định của nhà cung cấp kết hợp với phạm vi chứa tài nguyên. Một định danh chuẩn có thể gồm:

- Nhà cung cấp cloud.
- Organization, account, subscription hoặc project.
- Region hoặc location nếu tài nguyên có phạm vi vùng.
- Loại tài nguyên.
- Resource ID gốc của nhà cung cấp.
- Tên hiển thị và alias để hỗ trợ tìm kiếm.

Ví dụ, `orders-db` có thể là tên hiển thị ở nhiều môi trường. Định danh cần phân biệt database production ở account sản xuất với database kiểm thử ở account QA. Không nên dùng tên ngắn làm khóa duy nhất trong danh mục.

### 4.1. Trường thông tin cốt lõi

| Trường | Mục đích |
|---|---|
| Resource ID | Định danh duy nhất trong phạm vi nhà cung cấp |
| Provider và scope | Xác định cloud, organization, account/project và region |
| Resource type | Phân loại máy tính, dữ liệu, mạng, IAM, ứng dụng hoặc quản trị |
| Display name | Tên dễ đọc, không dùng làm định danh duy nhất |
| Environment | Production, staging, test, development, sandbox hoặc shared |
| Owner team | Nhóm chịu trách nhiệm chính và kênh liên hệ vận hành |
| Business service | Dịch vụ hoặc năng lực nghiệp vụ mà tài nguyên hỗ trợ |
| Data classification | Loại dữ liệu tài nguyên lưu trữ hoặc xử lý |
| Exposure | Công khai, riêng tư, giới hạn theo mạng hoặc theo danh tính |
| Effective access | Danh tính và quyền có thể tác động đến tài nguyên |
| Dependencies | Tài nguyên, dịch vụ và pipeline liên quan |
| Lifecycle state | Đang dùng, tạm dừng, thử nghiệm, ngừng dùng hoặc chờ xóa |
| Source and observed time | Nguồn phát hiện và thời điểm quan sát gần nhất |
| Review date | Thời điểm chủ sở hữu xác nhận lại thông tin |

Không phải loại tài nguyên nào cũng có đầy đủ mọi trường. Có thể đánh dấu `unknown`, `not-applicable` hoặc `pending-review`, nhưng cần phân biệt rõ các trạng thái này. Để trống không cho biết thông tin không áp dụng hay chưa được thu thập.

### 4.2. Tag và label

Tag hoặc label giúp gắn metadata vào tài nguyên để tìm kiếm, phân bổ chi phí, tự động hóa và quản lý vòng đời. Một bộ tag phổ biến có thể gồm:

```yaml
environment: production
owner_team: payments
service: order-processing
cost_center: CC-042
data_classification: confidential
managed_by: terraform
criticality: high
```

Tên trường và giá trị cần có quy ước chung, ví dụ chữ thường, danh mục giá trị hợp lệ và quy tắc kế thừa cho tài nguyên được tạo tự động. Tránh đưa thông tin nhạy cảm như email cá nhân, dữ liệu khách hàng hoặc secret vào tag vì metadata có thể hiển thị rộng hơn dự kiến.

Tag là tín hiệu quản lý, không phải cơ chế phân quyền. Một tài nguyên gắn `environment=development` vẫn có thể có quyền production; một bucket mang tag `confidential` vẫn có thể bị cấu hình công khai. Cần đối chiếu tag với quyền, cấu hình và hành vi thực tế.

## 5. Xác định chủ sở hữu và trách nhiệm

Chủ sở hữu cần là một đầu mối có khả năng quyết định mục đích, chấp nhận hoặc xử lý rủi ro, duy trì cấu hình và phối hợp khi có sự cố. Tên người tạo hoặc tài khoản triển khai có thể giúp truy vết nguồn gốc nhưng không đủ để xác định trách nhiệm dài hạn.

Một mô hình trách nhiệm đơn giản có thể gồm:

- **Owner team:** chịu trách nhiệm về mục đích nghiệp vụ, mức độ quan trọng, dữ liệu và việc xử lý phát hiện.
- **Platform / cloud operations:** quản lý nền tảng, chuẩn cấu hình, kết nối, năng lực vận hành và hỗ trợ kỹ thuật.
- **Security:** xác định yêu cầu bảo mật, tư vấn kiểm soát, đánh giá phát hiện và xác minh biện pháp giảm thiểu.
- **Data owner:** quyết định phân loại, mục đích sử dụng, quyền truy cập và yêu cầu lưu giữ dữ liệu.
- **Service manager:** điều phối mức dịch vụ, thay đổi, phụ thuộc và kế hoạch ngừng sử dụng.

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng danh mục phải thể hiện ai chịu trách nhiệm cuối cùng cho từng quyết định. Với tài nguyên dùng chung, cần ghi rõ owner chính và các nhóm phụ thuộc; tránh gán trách nhiệm chung chung cho “IT” hoặc “Cloud Team”.

### 5.1. Khi chưa tìm được chủ sở hữu

Tài nguyên không có owner là một phát hiện cần xử lý. Có thể lần theo creator, tag, repository, pipeline, DNS, log truy cập, kết nối mạng, tên dịch vụ hoặc ticket liên quan để tìm nhóm sử dụng. Các tín hiệu này chỉ giúp đề xuất owner; cần được nhóm có thẩm quyền xác nhận.

Trong thời gian xác minh, đánh dấu tài nguyên là `owner-pending`, đặt người hoặc nhóm điều phối việc truy tìm và thời hạn xử lý. Nếu tài nguyên có khả năng phơi lộ cao hoặc chứa dữ liệu quan trọng, cần ưu tiên đánh giá kiểm soát và giảm rủi ro trong khi xác định chủ sở hữu. Không tự xóa tài nguyên chỉ vì chưa tìm được người nhận trách nhiệm.

### 5.2. Quy trình xác nhận ownership

Một quy trình thực tế có thể gồm:

1. Tạo bản ghi khi tài nguyên được phát hiện lần đầu.
2. Tìm owner từ metadata, IaC, pipeline, dịch vụ liên quan và lịch sử tạo tài nguyên.
3. Gửi yêu cầu xác nhận cho nhóm được đề xuất theo quy trình nội bộ.
4. Owner xác nhận mục đích, môi trường, dữ liệu, mức độ quan trọng và đầu mối hỗ trợ.
5. Ghi ngày xác nhận và chu kỳ rà soát tiếp theo.
6. Khi owner thay đổi, cập nhật người nhận trách nhiệm và kiểm tra quyền, ticket, cảnh báo cùng quy trình vận hành liên quan.

Ownership cần được xác nhận lại khi chuyển giao dịch vụ, tái cấu trúc nhóm, thay đổi mục đích hoặc khi tài nguyên không còn hoạt động như dự kiến.

## 6. Nối tài nguyên với quan hệ phụ thuộc và đường tấn công

Danh mục chỉ liệt kê từng tài nguyên sẽ chưa đủ để hiểu bề mặt tấn công. Một tài nguyên cloud thường có nhiều quan hệ: workload dùng role, role đọc bucket, ứng dụng gọi database, load balancer công khai chuyển yêu cầu đến service, pipeline triển khai image vào cluster, hoặc backup được sao chép sang account khác.

Hãy mô hình hóa các quan hệ có ý nghĩa:

- **Runs on:** ứng dụng chạy trên VM, container, cluster hoặc serverless function nào.
- **Connects to:** tài nguyên giao tiếp với database, queue, API hoặc mạng nào.
- **Reads / writes:** tài nguyên đọc hoặc ghi vùng dữ liệu nào.
- **Assumes / grants:** workload sử dụng role nào; role có thể cấp hoặc chuyển quyền gì.
- **Exposed through:** tài nguyên được đưa ra ngoài qua DNS, CDN, gateway hoặc load balancer nào.
- **Managed by:** tài nguyên được tạo và thay đổi qua repository, pipeline hoặc công cụ nào.
- **Backed up to:** bản sao lưu nằm ở đâu và ai có quyền truy cập.
- **Owned by / supports:** nhóm nào sở hữu và dịch vụ nghiệp vụ nào phụ thuộc.

Sơ đồ quan hệ giúp đặt câu hỏi về khả năng lan rộng. Nếu một VM có quyền đọc storage chứa bản xuất khách hàng, việc đánh giá VM cần xem xét cả role và storage. Nếu một pipeline có quyền triển khai nhiều workload, pipeline có thể là tài sản quan trọng dù không phục vụ trực tiếp người dùng.

```mermaid
flowchart LR
    DNS[DNS / Public endpoint] --> LB[Load balancer]
    LB --> APP[Application workload]
    APP --> ROLE[Workload identity / IAM role]
    ROLE --> DB[(Database)]
    ROLE --> STORE[(Object storage)]
    PIPE[CI/CD pipeline] --> REG[Container registry]
    REG --> APP
    OWNER[Owner team] -. chịu trách nhiệm .-> APP
    OWNER -. chịu trách nhiệm .-> PIPE
    LOG[Audit và monitoring] -. quan sát .-> APP
    LOG -. quan sát .-> ROLE
```

Sơ đồ là ví dụ khái quát. Khi lập bản đồ thật, hãy phân biệt quan hệ đã xác minh với quan hệ suy đoán, ghi nguồn bằng chứng và thời điểm quan sát. Không nên suy ra rằng hai tài nguyên có cùng tag thì chắc chắn có quan hệ phụ thuộc.

### 6.1. Từ quan hệ đến đánh giá rủi ro

Một đường tấn công thường kết hợp nhiều điều kiện. Ví dụ:

1. Endpoint của workload được công khai ngoài dự kiến.
2. Workload dùng role có quyền đọc nhiều vùng storage.
3. Một vùng storage chứa bản xuất dữ liệu nhạy cảm.
4. Nhật ký truy cập không đủ để phát hiện việc đọc bất thường.

Mỗi tài nguyên trong đường đi có thể có owner khác nhau. Bản đồ quan hệ giúp xác định nhóm cần phối hợp và kiểm soát nào có thể chặn hoặc giới hạn đường đi. Khi báo cáo, hãy nêu rõ điều kiện và bằng chứng; không kết luận có thể khai thác chỉ dựa trên một kết nối hoặc một quyền được liệt kê.

## 7. Ưu tiên tài nguyên cần rà soát

Không thể xử lý mọi tài nguyên cùng lúc. Nên ưu tiên theo mức độ quan trọng và khả năng tạo tác động, dựa trên các yếu tố:

- **Phơi lộ:** tài nguyên có endpoint công khai, cổng quản trị, chia sẻ liên tài khoản hoặc kết nối từ mạng rộng không?
- **Dữ liệu:** tài nguyên có lưu trữ hoặc xử lý dữ liệu nhạy cảm, bí mật hoặc dữ liệu nghiệp vụ quan trọng không?
- **Quyền:** danh tính gắn với tài nguyên có quyền quản trị, truy cập rộng hoặc khả năng nâng quyền không?
- **Khả năng lan rộng:** tài nguyên có kết nối đến nhiều dịch vụ, account, môi trường hoặc miền tin cậy không?
- **Mức độ quan trọng:** sự cố có thể làm gián đoạn dịch vụ, gây thiệt hại tài chính hoặc ảnh hưởng nghĩa vụ pháp lý không?
- **Tình trạng kiểm soát:** tài nguyên có thiếu owner, thiếu log, cấu hình drift hoặc không được vá/cập nhật không?

Có thể dùng mức Thấp, Trung bình và Cao để sàng lọc. Một storage công khai có dữ liệu nhạy cảm hoặc một role có quyền quản trị trên nhiều account thường cần được rà soát sớm hơn tài nguyên thử nghiệm không có dữ liệu quan trọng và không có kết nối ra ngoài. Tuy nhiên, kết luận cần xét bối cảnh, biện pháp bù trừ và bằng chứng thực tế.

Một bảng ưu tiên nên có resource ID, owner, lý do ưu tiên, bằng chứng, hành động đề xuất, người xử lý và thời hạn. Nếu chưa biết owner, giao một đầu mối điều phối để tránh phát hiện bị bỏ quên.

## 8. Vòng đời tài nguyên và phát hiện drift

Kiểm kê cần theo dõi tài nguyên từ lúc được yêu cầu đến khi ngừng sử dụng. Vòng đời điển hình gồm:

1. **Yêu cầu và phê duyệt:** xác định mục đích, owner, môi trường, dữ liệu, region và nhu cầu kết nối.
2. **Tạo tài nguyên:** dùng mẫu hoặc IaC được quản lý; áp dụng tag và baseline bảo mật.
3. **Vận hành:** theo dõi cấu hình, quyền, phơi lộ, bản vá, chi phí, log và thay đổi.
4. **Rà soát:** xác nhận owner, mục đích, phụ thuộc và nhu cầu tồn tại theo chu kỳ.
5. **Ngừng sử dụng:** kiểm tra phụ thuộc, lưu giữ dữ liệu, thu hồi quyền và secret, xử lý DNS, backup và bản sao.
6. **Đóng hồ sơ:** lưu bằng chứng ngừng hoạt động và cập nhật danh mục để tránh coi tài nguyên đã xóa là còn tồn tại.

### 8.1. Phát hiện thay đổi ngoài quy trình

Drift là khác biệt giữa trạng thái được phê duyệt hoặc khai báo và trạng thái thực tế. Ví dụ, một security group được mở thêm cổng, một bucket đổi chính sách chia sẻ, một role được gắn quyền mới hoặc một máy ảo được tạo thủ công ngoài IaC. Drift có thể do thay đổi hợp lệ nhưng chưa cập nhật hồ sơ, thao tác khẩn cấp hoặc cấu hình sai.

Khi phát hiện drift, cần xác định:

- Giá trị trước và sau thay đổi là gì?
- Thay đổi xảy ra khi nào và qua danh tính hoặc công cụ nào?
- Có ticket, pull request hoặc phê duyệt tương ứng không?
- Owner có xác nhận mục đích và tác động không?
- Cần khôi phục cấu hình, cập nhật mã khai báo hay chấp nhận ngoại lệ có thời hạn?

Không tự động ghi đè mọi drift mà chưa hiểu tác động. Một thay đổi có thể là biện pháp khẩn cấp hoặc phụ thuộc vận hành; cần đối chiếu với owner và quy trình thay đổi trước khi xử lý.

### 8.2. Tài nguyên mồ côi và không còn cần thiết

Tài nguyên mồ côi (*orphaned resource*) là tài nguyên không còn owner hoặc không còn liên kết rõ ràng với dịch vụ đang hoạt động. Ví dụ gồm disk không gắn VM, snapshot cũ, IP tĩnh không dùng, load balancer không có backend, role không còn workload sử dụng hoặc DNS record trỏ đến endpoint đã ngừng.

Tài nguyên mồ côi có thể tiếp tục phát sinh chi phí, giữ dữ liệu hoặc tạo điểm truy cập. Trước khi loại bỏ, cần kiểm tra người sử dụng, phụ thuộc, chính sách lưu giữ, yêu cầu khôi phục và bằng chứng phê duyệt. Việc xóa tài nguyên cloud có thể không khôi phục được, vì vậy cần thực hiện theo quy trình quản lý thay đổi và lưu giữ dữ liệu của tổ chức.

## 9. Ví dụ bản ghi cloud resource

Giả sử nhóm thanh toán vận hành một workload xử lý đơn hàng trên cloud. Bản ghi dưới đây minh họa cách gắn định danh, owner, dữ liệu, khả năng tiếp cận và quan hệ. Giá trị là giả định, không đại diện cho cấu hình của một nhà cung cấp cụ thể.

```yaml
resource:
  provider: example-cloud
  scope: account-prod-payments
  region: ap-southeast-1
  type: managed-database
  id: db-7f31a9
  display_name: orders-db-prod
  environment: production
ownership:
  owner_team: payments-platform
  business_service: order-processing
  contact_channel: payments-oncall
  last_confirmed: "2026-11-28"
data:
  classification: confidential
  contains: order-and-payment-reference
exposure:
  network: private-subnet
  public_endpoint: false
access:
  workload_identity: orders-service-role
  administrative_access: privileged-access-workflow
dependencies:
  - orders-api
  - backup-vault-prod
controls:
  encryption_at_rest: enabled
  audit_logging: enabled
  backup_policy: daily
lifecycle:
  state: active
  managed_by: infrastructure-as-code
inventory:
  source: cloud-resource-inventory-api
  observed_at: "2026-11-28T09:30:00Z"
  review_status: confirmed
```

Từ bản ghi, người đánh giá biết database thuộc account và region nào, nhóm nào chịu trách nhiệm, dữ liệu có mức phân loại nào, workload nào truy cập và backup nằm ở đâu. Những trường như `public_endpoint: false` hoặc `encryption_at_rest: enabled` cần được xác minh bằng cấu hình thực tế và bằng chứng từ nền tảng; không nên chỉ tin vào giá trị do người tạo nhập.

## 10. Tự động hóa kiểm kê và chất lượng dữ liệu

Với môi trường cloud lớn, nên tự động thu thập dữ liệu từ API inventory, sự kiện audit, IaC và hệ thống quản lý dịch vụ. Tự động hóa giúp phát hiện tài nguyên mới nhanh hơn và giảm công việc nhập liệu thủ công, nhưng vẫn cần owner xác nhận mục đích, phân loại dữ liệu và mức độ quan trọng.

Một quy trình xử lý dữ liệu có thể gồm:

1. Thu thập bản ghi từ từng account, subscription, project và region bằng quyền đọc được phê duyệt.
2. Chuẩn hóa provider, scope, resource type, ID, trạng thái và timestamp.
3. Hợp nhất bản ghi dựa trên định danh ổn định; lưu nguồn và lịch sử quan sát.
4. Bổ sung owner, service, environment và data classification từ tag, IaC hoặc CMDB.
5. Đánh dấu trường thiếu, dữ liệu xung đột, tài nguyên mới và tài nguyên không còn xuất hiện.
6. Gửi yêu cầu xác nhận đến owner hoặc đầu mối điều phối.
7. Đưa phát hiện về phơi lộ, quyền rộng và drift vào quy trình xử lý có người chịu trách nhiệm.

Chất lượng danh mục nên được đo bằng các tiêu chí cụ thể:

- Tỷ lệ tài nguyên quan trọng có owner được xác nhận.
- Tỷ lệ tài nguyên có môi trường và phân loại dữ liệu.
- Tỷ lệ account/project/region nằm trong phạm vi kiểm kê đã được thu thập thành công.
- Thời gian từ khi tạo tài nguyên đến khi xuất hiện trong danh mục.
- Số tài nguyên không có owner hoặc có metadata xung đột.
- Số phát hiện drift và thời gian xử lý.
- Tỷ lệ tài nguyên đã ngừng sử dụng được đóng hồ sơ đầy đủ.

Các chỉ số cần có mẫu số và phạm vi rõ ràng. “95% tài nguyên có owner” không có ý nghĩa đầy đủ nếu chưa xác định danh sách tài nguyên nào được coi là quan trọng hoặc một số account chưa được kiểm kê.

## 11. Checklist kiểm kê cloud resource

- [ ] Đã xác định organization, account, subscription, project và region thuộc phạm vi quản lý.
- [ ] Danh mục bao gồm compute, storage, network, IAM, ứng dụng, quản trị và thành phần triển khai.
- [ ] Tài nguyên tạm thời, snapshot, backup, role và tài nguyên không chạy vẫn được xem xét.
- [ ] Bản ghi có định danh ổn định, loại tài nguyên, scope và nguồn phát hiện.
- [ ] Owner team, dịch vụ nghiệp vụ, môi trường và mức độ quan trọng được ghi nhận.
- [ ] Dữ liệu tài nguyên lưu trữ hoặc xử lý đã được phân loại.
- [ ] Khả năng tiếp cận, danh tính, quyền và quan hệ phụ thuộc được liên kết.
- [ ] Tag/label tuân theo quy ước và không được xem là biện pháp bảo mật độc lập.
- [ ] Tài nguyên chưa có owner có đầu mối và thời hạn xác minh.
- [ ] Inventory được đối chiếu với IaC, CMDB, IAM, pipeline và audit log.
- [ ] Drift, tài nguyên mồ côi và thay đổi ngoài quy trình được rà soát.
- [ ] Tài nguyên ngừng sử dụng được kiểm tra phụ thuộc, dữ liệu, quyền và quy trình đóng hồ sơ.
- [ ] Danh mục có thời điểm quan sát và chu kỳ xác nhận của owner.
- [ ] Phát hiện quan trọng có bằng chứng, người xử lý và thời hạn.

## Kết luận

Cloud resource là mọi thành phần cloud có thể lưu trữ dữ liệu, xử lý yêu cầu, tạo kết nối hoặc cung cấp quyền. Kiểm kê hiệu quả cần kết hợp nhiều nguồn, định danh tài nguyên ổn định, ghi nhận chủ sở hữu và liên kết tài nguyên với dữ liệu, danh tính, mạng cùng pipeline. Khi danh mục được cập nhật theo vòng đời, đối chiếu drift và xác nhận định kỳ, đội ngũ bảo mật có thể xác định điểm phơi lộ, tìm đường tấn công qua các quan hệ phụ thuộc và giao đúng nhóm xử lý rủi ro.
