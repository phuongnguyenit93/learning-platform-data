# Phân tách tài khoản, dự án, vùng mạng và quyền truy cập

Một tổ chức thường duy trì nhiều môi trường cho cùng một hệ thống: phát triển (dev), kiểm thử (staging hoặc test), tiền sản xuất và sản xuất (production). Mỗi môi trường có mục đích, dữ liệu, mức độ quan trọng và nhóm người sử dụng khác nhau. Nếu các môi trường dùng chung tài khoản, mạng, state và quyền truy cập mà không có ranh giới rõ ràng, một thao tác thử nghiệm có thể tác động đến production; một credential bị lộ có thể mở đường đến nhiều hệ thống; hoặc dữ liệu kiểm thử có thể bị truy cập từ workload không phù hợp.

Tách biệt môi trường (environment isolation) là việc thiết kế ranh giới để giới hạn nơi một thay đổi có thể tác động, ai được phép thực hiện thay đổi và dữ liệu nào có thể đi qua giữa các môi trường. Với Infrastructure as Code (IaC), ranh giới này cần được thể hiện đồng bộ trong cấu trúc tài khoản hoặc project, mạng, danh tính, state, secret, pipeline và cấu hình triển khai.

Không có một cách phân tách duy nhất phù hợp với mọi tổ chức. Mức cô lập nên tương ứng với mức độ rủi ro, yêu cầu tuân thủ, quy mô vận hành và chi phí quản lý. Mục tiêu là để một lỗi hoặc credential bị xâm phạm ở môi trường ít quan trọng không dễ dàng lan sang môi trường quan trọng hơn.

## Vì sao cần tách biệt môi trường?

### Giới hạn phạm vi ảnh hưởng

Nhóm phát triển thường cần tạo và xóa tài nguyên nhanh để thử nghiệm. Production cần tính ổn định, thay đổi được review và quyền hạn chế hơn. Nếu hai môi trường dùng chung tài khoản và role quản trị rộng, một lệnh apply nhầm workspace hoặc một biến đầu vào sai có thể thay đổi tài nguyên đang phục vụ người dùng thật.

Phân tách tài khoản, project hoặc subscription giúp tạo ranh giới quản trị rõ hơn. Khi role dev chỉ có quyền trong tài khoản dev, lỗi trong pipeline dev khó tác động trực tiếp đến tài nguyên production. Ranh giới này không thay thế kiểm soát ở các lớp khác, nhưng làm giảm phạm vi ảnh hưởng khi một lớp bị cấu hình sai.

### Bảo vệ dữ liệu và bí mật

Dữ liệu production có thể chứa thông tin khách hàng, giao dịch hoặc dữ liệu vận hành nhạy cảm. Dữ liệu này không nên tự động được sao chép sang môi trường dev hoặc staging. Tài khoản, mạng và quyền riêng giúp kiểm soát ai có thể đọc dữ liệu, nơi dữ liệu được lưu và cách dịch vụ truy cập secret.

Khi cần dữ liệu đại diện để kiểm thử, nên dùng dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh theo chính sách. Nếu phải dùng bản sao dữ liệu thật, cần có quy trình phê duyệt, giới hạn người truy cập, mã hóa, thời hạn lưu và biện pháp xóa an toàn.

### Kiểm soát chi phí và trách nhiệm

Tài khoản hoặc project riêng giúp phân bổ chi phí theo môi trường, nhóm và workload. Nhóm có thể đặt ngân sách, hạn mức, cảnh báo và chính sách dọn dẹp khác nhau. Ví dụ, dev có thể tự động dừng máy ngoài giờ hoặc xóa môi trường thử nghiệm tạm; production cần cơ chế dự phòng và lưu trữ dài hạn.

### Đáp ứng yêu cầu bảo mật và tuân thủ

Một số hệ thống cần giới hạn vị trí lưu dữ liệu, quyền truy cập quản trị, luồng mạng hoặc khả năng truy cập từ Internet. Tách biệt môi trường giúp áp dụng chính sách phù hợp với mức độ nhạy cảm và chứng minh phạm vi kiểm soát trong quá trình kiểm toán.

## Các lớp cô lập cần phối hợp

Tách biệt môi trường hiệu quả không chỉ là đặt tên khác nhau cho tài nguyên. Nên xem xét nhiều lớp cùng lúc:

| Lớp | Ranh giới cần thiết lập | Ví dụ |
| --- | --- | --- |
| Tài khoản và quản trị | Phạm vi tài nguyên, chính sách và ngân sách | Tài khoản cloud riêng cho dev, staging, prod |
| Project hoặc subscription | Đơn vị sở hữu và phân quyền workload | Project riêng cho từng ứng dụng hoặc nhóm dịch vụ |
| Mạng | Phạm vi địa chỉ, định tuyến và luồng truy cập | VPC/VNet riêng, subnet riêng, firewall và security group |
| Danh tính và quyền | Ai hoặc workload nào được đọc, thay đổi và triển khai | Role apply staging khác role apply production |
| State IaC | Ai có thể đọc hoặc cập nhật trạng thái quản lý | Backend và khóa state riêng cho từng môi trường |
| Secret và dữ liệu | Nơi lưu, quyền đọc, vòng đời và cách chia sẻ | Secret store riêng, dữ liệu kiểm thử đã ẩn danh |
| Pipeline | Ai được chạy, phê duyệt và áp dụng thay đổi | Production yêu cầu approval và pipeline được bảo vệ |
| Quan sát và audit | Nơi ghi log và cách truy vết thao tác | Log tập trung với phân quyền đọc theo trách nhiệm |

Nếu chỉ tách mạng nhưng dùng chung role có quyền quản trị mọi tài khoản, ranh giới vẫn yếu. Nếu tách tài khoản nhưng dùng chung state có quyền đọc rộng, dữ liệu và thông tin cấu hình vẫn có thể bị lộ. Cần đánh giá đường đi thực tế của quyền và dữ liệu qua tất cả lớp.

## Chọn ranh giới tài khoản, project hoặc subscription

### Tài khoản riêng cho từng môi trường

Đây thường là cách tạo ranh giới mạnh trong các nền tảng cloud có mô hình account. Mỗi môi trường có tài khoản riêng, role riêng, mạng riêng, hạn mức và chính sách riêng.

```text
Tổ chức cloud
├── Tài khoản dev
│   ├── Role triển khai dev
│   ├── Mạng dev
│   └── State dev
├── Tài khoản staging
│   ├── Role triển khai staging
│   ├── Mạng staging
│   └── State staging
└── Tài khoản production
    ├── Role plan production
    ├── Role apply production
    ├── Mạng production
    └── State production
```

Mô hình này giúp giới hạn quyền và tác động theo tài khoản. Đổi lại, tổ chức cần quản lý nhiều tài khoản, cấu hình mạng liên kết, logging, quota, danh tính và quy trình bootstrap. Các dịch vụ dùng chung như DNS, artifact registry hoặc hệ thống audit cần được thiết kế đường truy cập rõ ràng.

### Project hoặc subscription riêng

Trên nền tảng khác, project hoặc subscription có thể là đơn vị cô lập chính. Chúng có thể có IAM, quota, network và billing riêng. Ví dụ, một project Google Cloud cho staging và một project khác cho production; hoặc các Azure subscription được quản lý dưới cùng tenant nhưng có policy và role assignment khác nhau.

Không nên giả định project hoặc subscription luôn tương đương hoàn toàn với account ở nhà cung cấp khác. Cần kiểm tra phạm vi kế thừa IAM, chính sách tổ chức, mạng dùng chung, dịch vụ toàn cục và cách tài nguyên được chia sẻ.

### Nhiều môi trường trong một tài khoản hoặc project

Với hệ thống nhỏ hoặc môi trường phát triển chi phí thấp, có thể đặt nhiều môi trường trong cùng tài khoản/project và phân tách bằng resource group, namespace, VPC/VNet, subnet, nhãn và role giới hạn. Cách này giảm chi phí quản trị nhưng ranh giới thường yếu hơn tài khoản riêng.

Nếu dùng chung tài khoản, cần đặt quy tắc đặt tên và tag bắt buộc, phân quyền theo phạm vi hẹp, tránh role có thể sửa mọi môi trường và kiểm tra kỹ các tài nguyên có phạm vi toàn cục. Không dùng chung một credential rộng chỉ vì các môi trường cùng nằm trong một tài khoản.

### Tổ chức theo môi trường hay theo workload?

Một tổ chức có thể chọn phân chia theo môi trường, theo workload hoặc kết hợp cả hai. Ví dụ, tài khoản production có thể được chia thêm project theo nhóm nghiệp vụ; hoặc mỗi workload có account riêng chứa các môi trường của nó.

Khi lựa chọn, hãy xem xét:

- Mức độ nhạy cảm và mức độ quan trọng của workload.
- Nhóm nào chịu trách nhiệm vận hành và phê duyệt.
- Mức độ cần chia sẻ mạng, dữ liệu hoặc dịch vụ dùng chung.
- Quy mô tài nguyên và giới hạn quota.
- Yêu cầu phân bổ chi phí và báo cáo.
- Khả năng tự phục vụ của nhóm phát triển.
- Mức độ độc lập cần có khi xảy ra sự cố hoặc thu hồi quyền.

Mô hình tốt là mô hình mà ranh giới quản trị phản ánh được trách nhiệm và phạm vi ảnh hưởng. Tạo quá nhiều account/project có thể tăng gánh nặng vận hành; tạo quá ít có thể làm quyền và dữ liệu khó cô lập.

## Tách biệt mạng giữa các môi trường

### Mạng riêng và dải địa chỉ riêng

Mỗi môi trường có thể sử dụng VPC, VNet hoặc mạng ảo riêng với dải CIDR không chồng lấn. Ví dụ:

| Môi trường | Dải mạng minh họa | Mục đích |
| --- | --- | --- |
| dev | `10.10.0.0/16` | Máy phát triển và dịch vụ thử nghiệm |
| staging | `10.20.0.0/16` | Kiểm thử tích hợp và nghiệm thu |
| production | `10.30.0.0/16` | Dịch vụ phục vụ người dùng thật |

Các dải trên chỉ là ví dụ. Khi chọn CIDR, cần tính đến mạng tại văn phòng, VPN, mạng đối tác, vùng cloud khác và khả năng mở rộng. Dải địa chỉ chồng lấn có thể gây khó khăn khi kết nối peering, VPN hoặc định tuyến giữa môi trường.

### Phân đoạn subnet và luồng truy cập

Trong mỗi mạng, có thể chia subnet theo vai trò và mức độ phơi bày:

```text
VPC / VNet của một môi trường
├── Subnet public
│   └── Load balancer hoặc điểm vào được kiểm soát
├── Subnet application
│   └── Máy chủ và workload ứng dụng
└── Subnet data
    └── Cơ sở dữ liệu và dịch vụ dữ liệu riêng
```

Subnet chỉ là một lớp phân đoạn. Cần kết hợp route table, security group, network ACL, firewall, private endpoint và chính sách DNS để giới hạn luồng thực tế. Ví dụ, cơ sở dữ liệu chỉ nhận kết nối từ nhóm ứng dụng được phép; không mở cổng database cho toàn bộ dải mạng chỉ để tiện kiểm thử.

### Kiểm soát kết nối giữa môi trường

Thông thường, dev không cần kết nối trực tiếp tới database production. Nếu có yêu cầu truy cập chéo môi trường, cần xác định mục đích, nguồn, đích, giao thức, cổng, thời hạn và chủ sở hữu. Kết nối nên đi qua điểm kiểm soát như VPN, firewall, private link hoặc proxy có xác thực và ghi log.

Một số hệ thống cần production gửi log hoặc metric đến nền tảng quan sát dùng chung. Luồng này nên được giới hạn theo chiều và giao thức cần thiết; không vì nhu cầu giám sát mà mở kết nối hai chiều rộng giữa các mạng.

### Dịch vụ dùng chung

DNS, identity provider, artifact registry, logging, monitoring và CI runner có thể được dùng chung. Dịch vụ dùng chung cần có ranh giới quyền riêng, endpoint rõ ràng và chính sách truy cập theo môi trường. Ví dụ, pipeline production có thể tải image từ registry chung nhưng chỉ được đọc artifact đã ký hoặc đã được phê duyệt.

Không đặt dịch vụ dùng chung vào một vùng mạng có quyền truy cập rộng rồi xem đó là lý do bỏ qua phân đoạn. Cần xác định các workload nào được kết nối và cách thu hồi quyền khi một môi trường bị xâm phạm.

## Tách biệt danh tính và quyền truy cập

### Role riêng cho từng môi trường

Mỗi môi trường nên có role hoặc service account riêng cho các hoạt động plan và apply. Role dev chỉ có quyền trong phạm vi dev; role staging giới hạn ở staging; production dùng role riêng với điều kiện chặt hơn.

```text
CI identity
   |
   +--> assume role: iac-dev       --> account dev
   |
   +--> assume role: iac-staging  --> account staging
   |
   +--> assume role: iac-prod     --> account production
                                  (approval + short-lived credential)
```

Sơ đồ minh họa một pipeline có thể đảm nhận role khác nhau theo môi trường. Trust policy cần giới hạn repository, branch, tag, workflow hoặc deployment environment được phép yêu cầu role. Chỉ kiểm tra danh tính CI chung mà không giới hạn ngữ cảnh job có thể cấp quyền production cho nhiều pipeline ngoài dự kiến.

### Tách quyền plan và apply

Khi nền tảng cho phép, có thể dùng role đọc để tạo plan và role ghi để apply. Quyền đọc vẫn cần đủ để provider truy vấn trạng thái và backend đọc state; quyền ghi chỉ cấp cho job được phê duyệt. Tách role không thay thế việc review plan, nhưng giúp giảm khả năng một job chỉ cần kiểm tra lại có thể vô tình thay đổi tài nguyên.

### Nguyên tắc đặc quyền tối thiểu

Quyền nên giới hạn theo hành động, tài nguyên và phạm vi. Tránh cấp `Administrator` hoặc quyền owner cho mọi pipeline vì tiện cấu hình. Một số tác vụ bootstrap có thể cần quyền cao hơn, nhưng nên chạy qua quy trình riêng, có người phê duyệt và được ghi nhận.

Quyền con người cũng cần được phân tách. Kỹ sư có thể được xem log và plan production nhưng không nhất thiết có quyền apply trực tiếp. Người phê duyệt nên độc lập với người tạo thay đổi khi quy trình yêu cầu kiểm soát hai người.

### Credential ngắn hạn và thu hồi

Ưu tiên workload identity hoặc federation như OIDC để cấp credential tạm thời cho pipeline. Tránh lưu access key dài hạn trong repository, file `.tfvars`, image container hoặc biến CI không được bảo vệ.

Khi nhân sự đổi nhóm, pipeline ngừng sử dụng hoặc phát hiện credential có nguy cơ lộ, cần thu hồi quyền tương ứng. Vì role riêng theo môi trường, tổ chức có thể thu hồi quyền dev hoặc staging mà không phải thay toàn bộ credential của production.

## Tách state và cấu trúc mã IaC

### State riêng cho từng môi trường

Terraform state lưu liên kết giữa địa chỉ resource trong cấu hình và đối tượng thực tế. State có thể chứa ID, endpoint, thuộc tính nội bộ và dữ liệu nhạy cảm. Vì vậy, mỗi môi trường nên có state riêng để giới hạn phạm vi cập nhật và quyền truy cập.

Ví dụ cấu trúc backend S3 có thể dùng key khác nhau:

```text
s3://company-iac-state/
├── dev/platform/terraform.tfstate
├── staging/platform/terraform.tfstate
└── prod/platform/terraform.tfstate
```

Key riêng chỉ là một phần của cô lập. Cần dùng IAM policy để giới hạn role dev chỉ đọc/ghi state dev; role production mới được truy cập state production. Backend cần bật mã hóa, versioning, khóa state hoặc cơ chế locking được hỗ trợ và audit truy cập.

Không lưu secret trong state nếu có thể tránh. Nếu provider buộc lưu giá trị nhạy cảm, phải coi state là dữ liệu nhạy cảm và giới hạn quyền đọc. Đánh dấu biến hoặc output `sensitive` chỉ giúp che hiển thị trong một số ngữ cảnh; nó không tự mã hóa state.

### Tổ chức thư mục theo môi trường

Một cách phổ biến là tách root module theo môi trường và dùng chung các module con:

```text
infrastructure/
├── modules/
│   ├── network/
│   ├── application/
│   └── database/
└── environments/
    ├── dev/
    ├── staging/
    └── prod/
```

Mỗi thư mục môi trường có thể chứa cấu hình root, backend config và biến riêng. Module dùng chung chứa logic tái sử dụng; môi trường truyền giá trị phù hợp qua input. Cấu trúc thư mục giúp tổ chức mã nhưng không tự tạo ranh giới quyền hoặc state. Backend, role, account và pipeline phải được cấu hình riêng tương ứng.

Một cách tổ chức khác là repository riêng cho từng môi trường hoặc workload. Cách này có thể giúp tách quyền repository và quy trình review, nhưng tăng số lượng nơi cần đồng bộ module và policy. Nên chọn cấu trúc dựa trên ranh giới sở hữu, không chỉ theo thói quen đặt thư mục.

### Workspace không phải ranh giới bảo mật mạnh

Terraform CLI workspaces cho phép một cấu hình sử dụng nhiều state khác nhau trong cùng backend. Workspace tiện khi các môi trường có cấu trúc gần giống và cùng một nhóm quản lý. Tuy nhiên, workspaces không tự tạo account riêng, role riêng, network riêng hoặc quyền truy cập state riêng.

Nếu cùng một danh tính có thể chọn workspace `prod` và `dev`, người đó vẫn có thể tác động đến cả hai. Backend permissions cũng thường được cấp ở phạm vi backend hoặc bucket, tùy cách thiết kế. Với môi trường cần cô lập mạnh, nên cân nhắc root module/backend riêng, account/project riêng và role riêng. Nếu dùng workspace, phải có cơ chế xác minh workspace và tài khoản đích trước plan/apply.

## Tách biệt dữ liệu và secret

### Dữ liệu theo môi trường

Mỗi môi trường nên có dữ liệu và tài nguyên lưu trữ phù hợp với mục đích. Dev có thể dùng database nhỏ với dữ liệu tổng hợp; staging có thể dùng tập dữ liệu đã ẩn danh để kiểm thử luồng nghiệp vụ; production giữ dữ liệu thật theo chính sách lưu trữ và truy cập.

Không nên dùng chung một database cho dev và production chỉ để giảm chi phí. Nếu ứng dụng dev có quyền ghi vào dữ liệu production, lỗi test hoặc script dọn dẹp có thể làm hỏng dữ liệu thật.

### Secret store riêng hoặc phân vùng quyền

Secret có thể được lưu trong hệ thống quản lý bí mật của cloud hoặc nền tảng chuyên dụng. Nên tách namespace, project, vault hoặc policy theo môi trường. Role dev chỉ đọc secret dev; role production chỉ đọc secret production cần thiết.

Không dùng cùng mật khẩu database, API token hoặc encryption key giữa các môi trường. Khi một secret dev bị lộ, phạm vi thiệt hại sẽ nhỏ hơn nếu secret đó không được tái sử dụng ở production.

### Mã hóa và vòng đời dữ liệu

Mã hóa dữ liệu khi truyền và khi lưu, quản lý khóa theo môi trường hoặc mức độ nhạy cảm phù hợp. Quyền giải mã cũng cần được kiểm soát; có khóa mã hóa không đồng nghĩa mọi workload đều được phép dùng khóa đó.

Xác định thời gian lưu log, backup, snapshot và bản sao dữ liệu. Môi trường dev có thể có thời gian lưu ngắn; production cần chính sách backup và phục hồi phù hợp. Khi xóa môi trường thử nghiệm, cần xử lý cả snapshot, volume, object storage và secret còn sót.

## Triển khai IaC an toàn giữa các môi trường

Một thay đổi thường được kiểm tra ở dev trước, sau đó chuyển qua staging rồi mới production. Cấu hình và module có thể dùng chung, nhưng mỗi môi trường cần đầu vào, danh tính, state và quyền riêng.

```text
Commit / Pull Request
        |
        v
Kiểm tra định dạng, validate và policy
        |
        v
Plan dev -> Review -> Apply dev
        |
        v
Kiểm thử tích hợp
        |
        v
Plan staging -> Approval -> Apply staging
        |
        v
Kiểm thử nghiệm thu
        |
        v
Plan production -> Approval độc lập -> Apply production
        |
        v
Kiểm tra sức khỏe và quan sát sau triển khai
```

Không nhất thiết mọi thay đổi đều phải đi qua cùng một chuỗi nếu có quy trình hotfix hoặc thay đổi khẩn cấp. Tuy nhiên, mọi ngoại lệ cần có người chịu trách nhiệm, phạm vi rõ, dấu vết và bước xác minh sau đó.

### Giữ cùng mã nguồn, tách đầu vào

Có thể dùng cùng module và cùng logic Terraform cho nhiều môi trường, sau đó truyền biến khác nhau:

```hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

File biến dev và production có thể cung cấp kích thước tài nguyên, CIDR, số bản sao và tính năng phù hợp. Không nên để file biến quyết định một cách tự do account ID hoặc role có thể triển khai; danh tính đích cần được xác minh bằng policy và pipeline.

### Xác minh môi trường và tài khoản trước apply

Pipeline nên xác nhận đồng thời:

- Commit hoặc artifact đã được review.
- Môi trường được chọn và tệp biến tương ứng.
- Workspace hoặc root module đúng.
- Backend và state key đúng.
- Danh tính thực thi và account/project/subscription đích đúng.
- Region và provider alias đúng.
- Plan không chứa thay đổi ngoài phạm vi mong đợi.

Với AWS, có thể dùng `aws_caller_identity` để đưa account ID và ARN vào output kiểm tra; với Azure hoặc Google Cloud, dùng cơ chế tương ứng để xác nhận subscription hoặc project. Pipeline nên so sánh danh tính thực tế với danh sách cho phép và dừng nếu không khớp.

### Bảo vệ phê duyệt production

Production nên có môi trường deployment được bảo vệ, yêu cầu phê duyệt, branch protection và role apply riêng. Người tạo plan có thể khác người phê duyệt hoặc người apply theo chính sách tổ chức. Không để một biến đầu vào tùy ý trong pull request cho phép chuyển job sang role production.

### Phát hiện sai lệch và kiểm tra sau triển khai

Chạy plan định kỳ để phát hiện drift trong từng môi trường. Kết quả cần được gắn với đúng state, account và vùng. Nếu phát hiện thay đổi ngoài IaC, xác định chủ sở hữu thuộc tính trước khi đưa trạng thái về cấu hình khai báo; không tự động ghi đè thay đổi vận hành có chủ đích.

Sau apply, kiểm tra tài nguyên thực tế, endpoint, health check, log và metric. Việc Terraform apply thành công chỉ xác nhận các thao tác provider đã hoàn tất theo mức phản hồi của API; nó không chứng minh ứng dụng đã hoạt động đúng.

## Ví dụ cấu hình provider theo môi trường

Ví dụ dưới đây minh họa chọn role và region theo môi trường. Account ID và ARN là dữ liệu giả định, cần thay bằng giá trị của tổ chức.

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

locals {
  deployment = {
    dev = {
      account_id = "111111111111"
      role_name  = "iac-dev"
      region     = "ap-southeast-1"
    }
    staging = {
      account_id = "222222222222"
      role_name  = "iac-staging"
      region     = "ap-southeast-1"
    }
    prod = {
      account_id = "333333333333"
      role_name  = "iac-prod"
      region     = "ap-southeast-1"
    }
  }

  target = local.deployment[var.environment]
}

provider "aws" {
  region = local.target.region

  assume_role {
    role_arn = "arn:aws:iam::${local.target.account_id}:role/${local.target.role_name}"
  }
}

data "aws_caller_identity" "current" {}

output "deployment_context" {
  value = {
    environment       = var.environment
    expected_account  = local.target.account_id
    actual_account    = data.aws_caller_identity.current.account_id
    actual_caller_arn = data.aws_caller_identity.current.arn
    region            = local.target.region
  }
}
```

Ví dụ giúp chọn role và vùng theo biến môi trường, đồng thời hiển thị account ID thực tế mà provider sử dụng. Trong môi trường thật, cần thêm kiểm tra để so sánh `actual_account` với `expected_account` và làm pipeline dừng nếu khác nhau. Trust policy của role phải chỉ cho phép đúng workload identity; role production cần quyền hẹp và điều kiện phê duyệt riêng.

Không nên xem biến `environment` là cơ chế bảo mật. Người có quyền sửa biến vẫn có thể chọn môi trường khác nếu role và pipeline không kiểm soát. Ranh giới thực tế đến từ IAM, account/project, backend permissions, network policy và quyền thay đổi pipeline.

## Những cách tách biệt dễ tạo cảm giác an toàn giả

| Cách làm | Vấn đề còn lại | Cách cải thiện |
| --- | --- | --- |
| Chỉ đặt tên tài nguyên có hậu tố `dev` hoặc `prod` | Tên không giới hạn quyền hoặc phạm vi tác động | Tách account/project hoặc phân quyền theo resource scope |
| Dùng workspace riêng nhưng cùng role quản trị | Một danh tính vẫn có thể chọn workspace production | Dùng role và backend permission riêng; xác minh workspace trước apply |
| Dùng VPC riêng nhưng role có quyền toàn tổ chức | Người giữ role có thể thay đổi mạng hoặc tài nguyên ở môi trường khác | Giới hạn role theo account và phạm vi tài nguyên |
| Tách account nhưng chia sẻ state có quyền đọc rộng | Người dùng dev có thể đọc dữ liệu state production | State/backend riêng và IAM policy theo môi trường |
| Dùng chung secret giữa dev và prod | Lộ secret dev có thể mở quyền vào production | Secret riêng, credential ngắn hạn và xoay vòng |
| Có approval nhưng job có thể tự chọn role prod | Approval có thể bị né qua workflow khác | Bảo vệ environment, branch, workflow và trust policy |
| Chặn kết nối mạng nhưng chia sẻ dữ liệu qua snapshot không kiểm soát | Dữ liệu vẫn có thể đi qua kênh lưu trữ | Kiểm soát backup, snapshot, export và quyền khôi phục |
| Tách môi trường nhưng không kiểm tra sau apply | Cấu hình có thể đúng một phần hoặc drift | Full plan, health check và quan sát theo từng môi trường |

## Quy trình rà soát thiết kế cô lập môi trường

Khi thiết kế mới hoặc đánh giá lại kiến trúc, có thể thực hiện theo trình tự:

1. **Phân loại môi trường và dữ liệu:** xác định dev, staging, production, dữ liệu nhạy cảm và mức độ quan trọng.
2. **Chọn ranh giới quản trị:** quyết định account, project, subscription hoặc resource group nào cần tách riêng.
3. **Thiết kế mạng:** phân bổ CIDR không chồng lấn, subnet, route, firewall và luồng kết nối cần thiết.
4. **Thiết kế danh tính:** tạo role riêng theo môi trường, quyền plan/apply, trust policy và cơ chế credential ngắn hạn.
5. **Tách state và secret:** xác định backend, key, locking, mã hóa, quyền đọc/ghi và secret store cho từng môi trường.
6. **Tổ chức mã IaC:** dùng module chung, root module hoặc repository phù hợp; quản lý biến và provider theo môi trường.
7. **Thiết lập pipeline:** giới hạn người kích hoạt, artifact, phê duyệt và role được phép đảm nhận.
8. **Kiểm thử ranh giới:** xác nhận dev không thể đọc state, secret hoặc thay đổi tài nguyên production ngoài quyền được cấp.
9. **Kiểm tra khả năng quan sát:** tập trung log và audit nhưng vẫn giới hạn quyền đọc và luồng dữ liệu.
10. **Rà soát định kỳ:** kiểm tra quyền dư thừa, kết nối mạng không còn cần thiết, state/secret mồ côi và thay đổi ngoài IaC.

## Checklist trước khi đưa môi trường vào sử dụng

- Mỗi môi trường có mục đích, chủ sở hữu và mức độ quan trọng rõ ràng không?
- Ranh giới account/project/subscription có phù hợp với mức rủi ro không?
- Dải CIDR có tránh chồng lấn và có kế hoạch mở rộng không?
- Luồng mạng giữa môi trường có lý do, chủ sở hữu và logging không?
- Role người dùng và workload có được tách theo môi trường không?
- Credential có thời hạn phù hợp và có quy trình thu hồi không?
- State backend có tách quyền đọc/ghi, mã hóa và khóa đồng thời không?
- Secret, dữ liệu, backup và snapshot có được phân vùng theo chính sách không?
- Pipeline có xác minh commit, môi trường, account, region, workspace và state trước apply không?
- Production có approval và role apply riêng không?
- Có kiểm tra drift, health check và audit sau triển khai không?
- Đã thử nghiệm rằng lỗi hoặc credential của dev không dễ lan sang production chưa?

Phân tách tài khoản, project, vùng mạng và quyền truy cập tạo thành các lớp bảo vệ bổ sung cho nhau. Khi ranh giới được phản ánh trong mã IaC, state, danh tính, secret và pipeline, mỗi môi trường có thể phát triển với mức tự chủ phù hợp trong khi phạm vi tác động của lỗi và thay đổi được giới hạn rõ ràng.
