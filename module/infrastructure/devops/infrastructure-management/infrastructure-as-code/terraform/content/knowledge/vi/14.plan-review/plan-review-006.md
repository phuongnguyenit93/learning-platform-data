# Đánh giá tác động tới tên, địa chỉ mạng, dữ liệu và quyền truy cập

Một Terraform plan có thể hiển thị rất nhiều thay đổi, nhưng số lượng resource không cho biết đầy đủ mức độ rủi ro. Một thay đổi tên có thể làm mất liên kết với hệ thống giám sát; thay đổi CIDR hoặc route có thể làm dịch vụ mất kết nối; thay thế database có thể gây gián đoạn hoặc mất dữ liệu; mở rộng IAM policy có thể cấp quyền vượt nhu cầu. Vì vậy, review plan cần đánh giá tác động thực tế của từng thay đổi đối với hệ thống đang vận hành.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc review plan kết nối cấu hình resource, state, dependency graph và quy trình `plan/apply`. Bài thuộc chương **Đọc và duyệt kế hoạch**, hướng dẫn đánh giá thay đổi theo bốn nhóm: tên và định danh, địa chỉ mạng, dữ liệu và quyền truy cập. Mục tiêu là xác định điều gì thay đổi, thành phần nào chịu ảnh hưởng, mức độ rủi ro và điều kiện cần có trước khi phê duyệt.

## 1. Đọc plan theo tác động, không chỉ theo số lượng resource

Terraform plan so sánh cấu hình mong muốn với state và thông tin đọc từ provider để đề xuất hành động. Khi review, cần xác định cả hành động trực tiếp lẫn hệ quả đối với những thành phần phụ thuộc.

Các ký hiệu phổ biến trong plan dạng văn bản:

| Ký hiệu | Hành động | Câu hỏi cần đặt ra |
|---|---|---|
| `+` | Tạo resource | Tài nguyên mới có tên, vị trí mạng, dữ liệu và quyền phù hợp không? |
| `~` | Cập nhật tại chỗ | Thay đổi thuộc tính có ảnh hưởng đến kết nối, khả năng tương thích hoặc bảo mật không? |
| `-` | Xóa resource | Có dữ liệu, workload hoặc dịch vụ nào đang phụ thuộc không? |
| `-/+` | Phá hủy rồi tạo lại | Có downtime, mất dữ liệu hoặc thay đổi định danh/IP không? |
| `+/-` | Tạo mới rồi phá hủy cũ, thường do `create_before_destroy` | Có thể tồn tại đồng thời hai đối tượng không; tên, quota và giới hạn dịch vụ có cho phép không? |

Một plan có ít dòng thay đổi vẫn có thể có rủi ro cao. Ví dụ, mở một security group từ CIDR nội bộ sang `0.0.0.0/0` chỉ là thay đổi một thuộc tính nhưng có thể làm dịch vụ lộ ra Internet. Ngược lại, hàng chục thay đổi tag có thể có tác động vận hành thấp nếu các tag đó không được dùng làm khóa định tuyến, phân quyền hoặc tính phí.

Khi đọc từng resource, hãy xác định:

- Địa chỉ Terraform và môi trường mà resource thuộc về.
- Thuộc tính nào thay đổi và nguyên nhân thay đổi.
- Provider sẽ cập nhật tại chỗ hay thay thế resource.
- Resource nào phụ thuộc vào nó.
- Tác động tới người dùng, dữ liệu, kết nối và quyền truy cập.
- Có thể rollback hay cần kế hoạch migration riêng.

## 2. Đánh giá tên và định danh tài nguyên

Tên thường được dùng để nhận diện tài nguyên trong cloud console, log, monitoring, DNS, inventory và quy trình vận hành. Khi plan thay đổi tên, cần phân biệt tên hiển thị với định danh mà nền tảng dùng để quản lý đối tượng.

### 2.1. Phân biệt địa chỉ Terraform, tên tài nguyên và định danh từ provider

Có ba loại định danh thường gặp:

| Loại | Ví dụ | Vai trò |
|---|---|---|
| Địa chỉ Terraform | `aws_instance.app`, `module.network.aws_vpc.main` | Xác định resource trong cấu hình và state |
| Tên hoặc tag hiển thị | `Name = "payments-api"` | Giúp con người, công cụ inventory và monitoring nhận diện |
| Định danh của provider | Instance ID, VPC ID, ARN, bucket name | Định danh đối tượng trên nền tảng đích |

Đổi tên resource trong mã Terraform, ví dụ từ `aws_instance.app` thành `aws_instance.application`, làm thay đổi địa chỉ Terraform. Nếu không có chỉ dẫn di chuyển địa chỉ phù hợp, Terraform có thể xem địa chỉ cũ là resource không còn trong cấu hình và địa chỉ mới là resource cần tạo. Điều này có thể dẫn tới destroy/create dù ý định chỉ là đổi tên trong mã.

Nếu chỉ đổi một tag hiển thị, provider có thể cập nhật tại chỗ. Tuy nhiên, thay đổi thuộc tính định danh như tên bucket hoặc tên một số dịch vụ có thể không được hỗ trợ tại chỗ và buộc thay thế. Hành vi cụ thể phụ thuộc resource schema và provider version; hãy dựa vào plan để xác nhận.

### 2.2. Các câu hỏi khi review thay đổi tên

- Tên mới có tuân theo quy ước đặt tên của dự án, môi trường và region không?
- Tên có duy nhất trong phạm vi yêu cầu của dịch vụ đích không?
- Hệ thống monitoring, alert, backup, inventory hoặc CMDB có truy vấn theo tên cũ không?
- DNS record, URL, certificate, allowlist hoặc policy có tham chiếu tên cũ không?
- Tên có được dùng trong IAM policy, tag condition, automation hoặc quy tắc billing không?
- Việc đổi tên có làm thay thế resource hoặc thay đổi ID/ARN không?
- Nếu tên được dùng bởi hệ thống bên ngoài, thời điểm cập nhật các liên kết đó đã được xác định chưa?

Ví dụ, đổi tag `Name` từ `orders-api` thành `order-service` có thể chỉ ảnh hưởng cách hiển thị. Nhưng đổi tên một bucket hoặc một endpoint có thể ảnh hưởng ứng dụng, pipeline, DNS và quyền truy cập. Không đánh giá hai trường hợp này như nhau chỉ vì cả hai đều được gọi là “đổi tên”.

### 2.3. Đổi địa chỉ resource trong Terraform

Khi chỉ muốn đổi tên định danh resource trong cấu hình mà vẫn quản lý cùng một đối tượng từ xa, có thể dùng `moved` block để thông báo việc chuyển địa chỉ:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

`moved` block giúp Terraform chuyển địa chỉ được quản lý trong state theo thay đổi cấu trúc cấu hình. Nó không đổi tên hoặc thay thế đối tượng từ xa. Khi review plan, cần xác nhận Terraform nhận diện đây là thao tác di chuyển địa chỉ thay vì đề xuất tạo mới và xóa resource.

Nếu resource đang được quản lý qua module hoặc có `count`/`for_each`, địa chỉ nguồn và đích cần bao gồm đúng module path, key hoặc index. Không tự sửa state để che đi một plan chưa được hiểu rõ.

## 3. Đánh giá địa chỉ mạng và khả năng kết nối

Thay đổi mạng có thể tác động tới nhiều workload cùng lúc. Một CIDR, route hoặc security group rule thay đổi có thể làm dịch vụ mất kết nối, mở rộng phạm vi truy cập hoặc tạo ra xung đột địa chỉ.

### 3.1. Kiểm tra CIDR và vùng địa chỉ

Khi plan thay đổi VPC, subnet hoặc dải IP, cần kiểm tra:

- CIDR mới có nằm trong dải mạng được tổ chức phân bổ không?
- Có chồng lấn với VPC, subnet, mạng on-premises, VPN hoặc dải kết nối peering không?
- Subnet có đủ địa chỉ cho workload, load balancer, endpoint và nhu cầu mở rộng không?
- Thay đổi có ảnh hưởng tới địa chỉ IP tĩnh, allowlist, firewall hoặc DNS record không?
- Provider có hỗ trợ thay đổi CIDR tại chỗ hay yêu cầu tạo lại resource?
- Hệ thống có cần giai đoạn chuyển tiếp để chạy song song dải cũ và mới không?

Ví dụ, thay đổi CIDR subnet từ `10.20.1.0/24` sang `10.20.2.0/24` có thể buộc thay thế subnet tùy nền tảng và resource type. Khi subnet được thay thế, các máy ảo, network interface, load balancer hoặc endpoint phụ thuộc có thể cần điều chỉnh theo. Không chỉ xem subnet là một resource riêng lẻ.

### 3.2. Kiểm tra route và đường đi của lưu lượng

Khi plan thay đổi route table, gateway, NAT, VPN hoặc peering, hãy lần theo đường đi của lưu lượng:

```mermaid
flowchart LR
    APP["Application instance"] --> SG["Security group"]
    SG --> SUBNET["Subnet"]
    SUBNET --> RT["Route table"]
    RT --> TARGET{"Route target"}
    TARGET --> IGW["Internet gateway"]
    TARGET --> NAT["NAT gateway"]
    TARGET --> VPN["VPN / transit gateway"]
    TARGET --> LOCAL["Local VPC route"]
```

Các điểm cần review:

- Route `0.0.0.0/0` hoặc `::/0` có thay đổi đích không?
- Subnet nào được gắn route table sau thay đổi?
- Workload private có bị chuyển sang đường đi Internet trực tiếp không?
- NAT gateway, VPN, transit gateway hoặc peering có còn đúng trạng thái không?
- Có route cụ thể nào bị xóa và làm mất kết nối tới dịch vụ nội bộ không?
- DNS resolver, private hosted zone và endpoint có bị ảnh hưởng không?
- Route mới có tạo đường truy cập vượt qua phân đoạn mạng hiện tại không?

Không thể kết luận một subnet là private chỉ từ tên hoặc tag. Cần xem route table, public IP assignment, gateway và các cơ chế truy cập thực tế.

### 3.3. Kiểm tra security group và firewall rule

Security group, network ACL và firewall rule quyết định ai có thể kết nối tới dịch vụ. Khi plan thêm, sửa hoặc xóa rule, đánh giá cả nguồn, đích, giao thức và cổng.

Ví dụ minh họa thay đổi ingress:

```hcl
resource "aws_vpc_security_group_ingress_rule" "https_from_office" {
  security_group_id = aws_security_group.app.id
  description       = "HTTPS from approved office network"
  cidr_ipv4         = var.office_cidr
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}
```

Một thay đổi từ CIDR nội bộ sang `0.0.0.0/0` mở rộng nguồn truy cập tới toàn bộ IPv4. Khi review, cần hỏi:

- Rule mới có giới hạn nguồn theo CIDR hoặc security group phù hợp không?
- Cổng và giao thức có đúng yêu cầu dịch vụ không?
- Rule egress có mở quyền truy cập ra ngoài quá rộng không?
- Có rule cũ bị xóa khiến kết nối hợp lệ bị gián đoạn không?
- Có cổng quản trị như SSH hoặc RDP bị mở cho nguồn công cộng không?
- Thay đổi có ảnh hưởng nhiều workload cùng gắn security group không?

Đánh giá rule theo hiệu lực tổng hợp. Một rule mới có thể không nguy hiểm nếu đã có rule tương đương, nhưng cũng có thể vô hiệu hóa phân đoạn mạng nếu nó mở nguồn truy cập rộng hơn các rule hiện tại.

### 3.4. Địa chỉ IP và DNS có thể thay đổi sau replacement

Public IP, private IP, địa chỉ network interface và DNS name có thể là giá trị do provider cấp. Khi resource bị thay thế, các giá trị này có thể đổi. Nếu ứng dụng hoặc hệ thống ngoài Terraform lưu cứng các địa chỉ đó, việc replacement có thể gây gián đoạn.

Hãy kiểm tra:

- Có dùng Elastic IP hoặc địa chỉ tĩnh cần giữ không?
- DNS record có tự cập nhật theo output mới không?
- Allowlist của đối tác hoặc firewall bên ngoài có cần cập nhật không?
- Client có cache DNS hoặc kết nối dài hạn không?
- Các dịch vụ phụ thuộc có dùng IP trực tiếp thay vì DNS/service discovery không?

Không giả định output có tên `public_ip` sẽ giữ nguyên sau replacement. Nếu cần địa chỉ ổn định, hãy thiết kế bằng cơ chế IP tĩnh, DNS hoặc service discovery phù hợp với provider.

## 4. Đánh giá tác động tới dữ liệu và lưu trữ

Rủi ro dữ liệu thường xuất hiện khi plan xóa hoặc thay thế database, bucket, volume, file share, snapshot hoặc resource lưu trữ khác. Một thao tác destroy có thể xóa dữ liệu hoặc làm mất khả năng truy cập dữ liệu ngay cả khi bản sao lưu vẫn tồn tại.

### 4.1. Phân loại tài nguyên chứa dữ liệu

| Nhóm tài nguyên | Tác động cần xem xét |
|---|---|
| Database instance/cluster | Mất dữ liệu, downtime, endpoint thay đổi, replica và failover |
| Object storage bucket | Xóa object, version, lifecycle, policy, endpoint hoặc quyền truy cập |
| Block volume | Mất volume, detach khỏi máy chủ, filesystem không còn truy cập |
| File storage | Mất share, mount target, đường dẫn và quyền truy cập |
| Snapshot/backup | Mất điểm khôi phục hoặc thay đổi retention |
| KMS key | Dữ liệu mã hóa có thể không giải mã được nếu key bị xóa hoặc vô hiệu hóa |

Trước khi duyệt thao tác destroy hoặc replacement, xác định resource có chứa dữ liệu lâu dài hay chỉ chứa dữ liệu có thể tái tạo. Phân loại theo vai trò nghiệp vụ, không chỉ theo tên resource.

### 4.2. Xác định hành động thực tế đối với dữ liệu

Khi đọc plan, phân biệt:

- Xóa resource quản lý nhưng dữ liệu bên ngoài có thể vẫn tồn tại.
- Xóa resource và xóa luôn dữ liệu được lưu bên trong.
- Thay thế resource bằng đối tượng mới nhưng không tự động di chuyển dữ liệu.
- Detach một volume khỏi compute instance nhưng giữ volume.
- Xóa backup hoặc snapshot làm giảm khả năng khôi phục.
- Thay đổi encryption key hoặc policy khiến dữ liệu không còn truy cập được.

Hành vi phụ thuộc provider và thuộc tính resource. Ví dụ, database có thể có deletion protection hoặc final snapshot option; bucket có thể có versioning và object lock; volume có thuộc tính quyết định có xóa cùng instance hay không. Hãy kiểm tra schema và tài liệu provider cho đúng resource đang thay đổi.

### 4.3. Kiểm tra backup và phương án phục hồi

Trước khi phê duyệt plan ảnh hưởng dữ liệu, xác nhận:

- Backup gần nhất có hoàn tất và nằm ngoài phạm vi xóa không?
- Có thể restore backup trong thời gian đáp ứng RTO/RPO không?
- Snapshot có nhất quán ứng dụng hay chỉ là bản sao ở mức block?
- Database migration có cần chuyển schema hoặc đồng bộ dữ liệu không?
- Có kế hoạch giữ resource cũ trong giai đoạn chuyển tiếp không?
- Người chịu trách nhiệm kiểm tra dữ liệu sau migration đã được xác định chưa?
- Có cần cửa sổ bảo trì hoặc thông báo người dùng không?

Backup chỉ có giá trị khi có thể khôi phục. Một plan xóa database production không nên được duyệt chỉ vì “đã bật backup”; cần biết bản backup nào sẽ được dùng, thời gian khôi phục và cách xác minh dữ liệu.

### 4.4. Kiểm tra encryption và quyền truy cập dữ liệu

Thay đổi KMS key, key policy, bucket policy, database parameter hoặc secret reference có thể khiến ứng dụng không đọc được dữ liệu. Đánh giá cả việc mã hóa dữ liệu hiện có, khả năng decrypt, quyền của workload và vòng đời key.

Một thay đổi key có thể không xóa dữ liệu nhưng vẫn làm dữ liệu không thể sử dụng. Vì vậy, cần kiểm tra quan hệ giữa key, principal, policy, role và resource đang dùng key đó.

## 5. Đánh giá quyền truy cập và phạm vi đặc quyền

Plan có thể thay đổi IAM policy, role, trust policy, permission boundary, resource policy, security group hoặc quyền truy cập dữ liệu. Cần xem quyền mới được cấp cho ai, đối với tài nguyên nào và trong điều kiện nào.

### 5.1. Đọc quyền theo principal, action và resource

Một IAM policy thường cần được đánh giá theo ba thành phần:

- **Principal:** danh tính hoặc dịch vụ nhận quyền, ví dụ user, role hoặc service principal.
- **Action:** hành động được cho phép hoặc từ chối, ví dụ đọc object, ghi log, tạo instance hoặc giải mã dữ liệu.
- **Resource:** tài nguyên mà hành động có thể tác động.

Ví dụ policy minh họa:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::app-reports/*"]
    }
  ]
}
```

Khi plan thay policy, hãy kiểm tra:

- Có thêm action nhạy cảm như `Delete`, `Put`, `PassRole`, `AssumeRole` hoặc quyền quản trị không?
- Resource có bị mở rộng từ ARN cụ thể sang wildcard `*` không?
- Principal có bị mở rộng sang nhiều user, role hoặc account không?
- Condition giới hạn nguồn, tag, region hoặc thời điểm có bị xóa không?
- Policy mới có xung đột với permission boundary hoặc explicit deny không?
- Trust relationship có cho phép một account hoặc service khác assume role không?

Không đánh giá policy chỉ dựa trên số dòng. Một wildcard có thể mở rộng quyền rất lớn dù plan chỉ thay đổi một chuỗi.

### 5.2. Đánh giá quyền của role và service account

Khi role được gắn vào compute instance, function hoặc workload identity, kiểm tra cả role policy lẫn trust policy. Thay đổi trust policy có thể cho phép một principal mới nhận role; thay đổi attached policy có thể tăng quyền của principal vốn đã được phép assume role.

Các câu hỏi cần đặt ra:

- Workload nào đang sử dụng role này?
- Role có được dùng chung bởi nhiều dịch vụ không?
- Quyền mới có thực sự cần cho chức năng được triển khai không?
- Có thể giới hạn quyền theo resource ARN hoặc condition không?
- Có cấp quyền quản trị hoặc quyền chuyển tiếp role ngoài ý định không?
- Có thay đổi nào làm mất quyền đọc secret, ghi log hoặc truy cập KMS khiến dịch vụ ngừng hoạt động không?

Review cả quyền được thêm và quyền bị thu hồi. Thu hẹp quyền quá mức cũng có thể làm ứng dụng lỗi, pipeline không triển khai được hoặc tác vụ backup không còn quyền thực hiện.

### 5.3. Đánh giá quyền mạng và quyền truy cập dữ liệu

Quyền truy cập không chỉ nằm trong IAM. Security group, network ACL, firewall rule, bucket policy, database grants, key policy và endpoint policy đều có thể quyết định ai truy cập được dịch vụ.

Đối với mỗi thay đổi, xác định:

- Nguồn truy cập: user, role, account, CIDR, VPC hoặc service.
- Đích truy cập: API, database, bucket, endpoint hoặc network segment.
- Hành động: read, write, delete, connect, administer hoặc decrypt.
- Phạm vi: một resource, một nhóm resource hay toàn bộ account.
- Điều kiện: tag, region, network path, encryption context hoặc session.

Đặc biệt chú ý các thay đổi đồng thời ở IAM và network. Một role có quyền đọc database nhưng không có đường mạng có thể không truy cập được; ngược lại, mở đường mạng không có nghĩa ứng dụng đã được cấp quyền dữ liệu đúng cách.

## 6. Đánh giá tác động dây chuyền và thứ tự thay đổi

Một resource thường là một phần của dependency graph. Khi resource bị thay thế hoặc xóa, các resource phụ thuộc có thể bị cập nhật theo, hoặc dịch vụ có thể tạm thời mất kết nối.

Ví dụ:

```mermaid
flowchart TD
    VPC["VPC / CIDR"] --> SUBNET["Subnet"]
    SUBNET --> NIC["Network interface"]
    NIC --> VM["Compute instance"]
    SG["Security group rules"] --> VM
    VM --> APP["Application"]
    DNS["DNS record"] --> APP
    ROLE["IAM role and policy"] --> APP
    KEY["KMS key and policy"] --> DATA["Database / storage"]
    APP --> DATA
```

Khi plan thay đổi một node nền tảng, hãy lần theo các phụ thuộc và dịch vụ tiêu thụ nó. Ví dụ:

- Thay subnet có thể ảnh hưởng network interface và compute instance.
- Thay security group có thể làm workload mất kết nối.
- Thay role policy có thể làm ứng dụng mất quyền truy cập secret hoặc storage.
- Thay KMS key policy có thể làm workload không decrypt được dữ liệu.
- Thay DNS record có thể khiến client kết nối sai endpoint.
- Thay database endpoint có thể cần cập nhật secret, config và client connection pool.

Xem xét thứ tự create/destroy. `create_before_destroy` có thể giúp tạo resource mới trước khi xóa resource cũ, nhưng không đảm bảo migration dữ liệu hoặc chuyển traffic tự động. Một số dịch vụ không cho phép hai đối tượng cùng tên hoặc có giới hạn quota, nên replacement vẫn có thể thất bại.

## 7. Đọc plan và ghi nhận tác động theo từng nhóm

Có thể xem plan đã lưu bằng:

```shell
terraform show -no-color tfplan
```

Nếu cần phân tích tự động hoặc tích hợp policy, có thể xuất JSON:

```shell
terraform show -json tfplan
```

JSON plan có thể chứa giá trị nhạy cảm ở dạng rõ. Chỉ xử lý nó trong môi trường có quyền truy cập phù hợp và tránh ghi toàn bộ nội dung vào log hoặc artifact công khai.

Một bảng review theo bốn nhóm giúp người duyệt không bỏ sót tác động:

| Nhóm | Nội dung cần ghi nhận | Ví dụ rủi ro |
|---|---|---|
| Tên và định danh | Địa chỉ Terraform, tên hiển thị, ID/ARN, DNS và liên kết bên ngoài | Đổi tên gây replacement hoặc làm mất liên kết monitoring |
| Địa chỉ mạng | CIDR, subnet, route, IP, DNS, firewall và security group | Chồng lấn CIDR, mất kết nối, mở dịch vụ ra Internet |
| Dữ liệu | Database, bucket, volume, snapshot, backup, encryption và retention | Mất dữ liệu, downtime, không thể restore hoặc decrypt |
| Quyền truy cập | Principal, action, resource, trust, condition, network/data policy | Mở rộng đặc quyền hoặc thu hồi quyền cần thiết |

### 7.1. Ví dụ review một plan có nhiều nhóm thay đổi

Giả sử một plan đề xuất:

1. Đổi tag `Name` của compute instance.
2. Thay CIDR được phép truy cập HTTPS từ mạng văn phòng sang `0.0.0.0/0`.
3. Thay thế một database instance do thay đổi thuộc tính không hỗ trợ update tại chỗ.
4. Thêm quyền `s3:DeleteObject` cho role ứng dụng.

Có thể ghi nhận như sau:

| Thay đổi | Tác động cần đánh giá | Điều kiện trước khi duyệt |
|---|---|---|
| Đổi tag `Name` | Monitoring, inventory, cost report hoặc automation có thể tìm theo tag cũ | Xác nhận hệ thống phụ thuộc tag và quy ước tên mới |
| Mở ingress HTTPS toàn Internet | Bất kỳ nguồn IPv4 nào có thể thử kết nối tới cổng 443 | Xác nhận dịch vụ được thiết kế public, có kiểm soát ở lớp ứng dụng và được phê duyệt |
| Replacement database | Có thể downtime, đổi endpoint và ảnh hưởng dữ liệu | Có backup đã kiểm tra, kế hoạch migration, cutover và rollback |
| Thêm quyền xóa object | Ứng dụng có thể xóa dữ liệu trong phạm vi ARN được cấp | Giới hạn resource, condition và action theo nhu cầu tối thiểu |

Không nên phê duyệt cả plan chỉ vì một thay đổi nhỏ đã được xác nhận. Mỗi nhóm rủi ro cần có người chịu trách nhiệm và điều kiện chấp nhận rõ ràng.

## 8. Phân loại mức độ rủi ro và quyết định review

Có thể dùng ma trận đơn giản để phân loại tác động. Mức độ thực tế phải căn cứ vào môi trường, dữ liệu và chính sách của tổ chức.

| Mức | Dấu hiệu | Cách xử lý |
|---|---|---|
| Thấp | Thay đổi tag hoặc metadata không được hệ thống khác dùng làm định danh | Review thông thường, xác nhận không ảnh hưởng automation |
| Trung bình | Thay đổi cấu hình có thể ảnh hưởng kết nối hoặc hành vi dịch vụ nhưng có phương án rollback rõ | Review kỹ dependency, kiểm thử và thời điểm triển khai |
| Cao | Replacement, xóa dữ liệu, đổi CIDR/route, thay DNS/IP quan trọng hoặc mở rộng quyền truy cập | Cần chủ sở hữu hệ thống, kế hoạch migration/rollback và phê duyệt bổ sung |
| Nghiêm trọng | Có nguy cơ mất dữ liệu không thể phục hồi, mở quyền quản trị rộng, phá vỡ phân đoạn mạng trọng yếu hoặc tác động nhiều môi trường | Dừng phê duyệt cho tới khi rủi ro được xử lý và có phương án được chấp thuận |

Không gán mức rủi ro chỉ từ ký hiệu `+`, `~` hoặc `-`. Một update tại chỗ có thể có mức rủi ro nghiêm trọng nếu mở quyền truy cập rộng hoặc thay đổi chính sách mã hóa.

## 9. Quy trình review trước khi apply

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Xác nhận phạm vi:** đúng repository, commit, root module, workspace, backend và môi trường.
2. **Đọc toàn bộ plan:** xác định resource được tạo, cập nhật, thay thế và xóa.
3. **Đánh giá tên và định danh:** xem địa chỉ Terraform, tên hiển thị, ID, ARN, DNS và hệ thống phụ thuộc.
4. **Đánh giá mạng:** kiểm tra CIDR, subnet, route, IP, DNS, firewall và security group.
5. **Đánh giá dữ liệu:** xác định database, storage, volume, backup, snapshot, encryption và retention.
6. **Đánh giá quyền:** kiểm tra principal, action, resource, trust policy, condition và phạm vi mạng.
7. **Đánh giá dependency:** xác định tác động dây chuyền, replacement order, downtime và quota.
8. **Xác định biện pháp:** backup, migration, test, rollback, maintenance window và người chịu trách nhiệm.
9. **Ghi nhận quyết định:** approve, reject hoặc yêu cầu cập nhật plan; gắn quyết định với đúng artifact.
10. **Apply đúng plan đã duyệt:** nếu cấu hình, input hoặc state thay đổi làm plan không còn hợp lệ, tạo và review plan mới.

Quy trình này có thể được tích hợp vào pull request hoặc CI/CD. Người review cần xem đúng saved plan artifact của commit và môi trường đang được phê duyệt; không dùng kết quả plan mới được tạo ở bước apply thay cho artifact đã review.

## 10. Lỗi thường gặp khi đánh giá tác động

| Lỗi review | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Chỉ nhìn số resource thay đổi | Bỏ qua một thuộc tính có tác động lớn | Đọc từng diff và đánh giá theo bốn nhóm rủi ro |
| Xem tag và tên định danh là một | Có thể bỏ sót replacement hoặc liên kết bên ngoài bị hỏng | Phân biệt tag, resource address và provider ID |
| Chỉ kiểm tra CIDR mới có hợp lệ về cú pháp | CIDR vẫn có thể chồng lấn hoặc phá vỡ định tuyến | Đối chiếu IPAM, VPC, VPN, peering và mạng on-premises |
| Nghĩ rằng thay security group chỉ ảnh hưởng một máy | Nhiều workload có thể dùng chung security group | Tìm tất cả resource và dịch vụ gắn với nhóm đó |
| Thấy backup là duyệt thao tác xóa | Backup có thể lỗi, cũ hoặc không đáp ứng thời gian phục hồi | Xác minh restore test, RPO/RTO và trách nhiệm khôi phục |
| Chỉ đọc IAM Action mà bỏ qua Resource và Condition | Quyền có thể áp dụng rộng hơn dự kiến | Đánh giá đủ principal, action, resource và condition |
| Bỏ qua giá trị unknown trong plan | IP, ID hoặc endpoint cuối cùng có thể chưa biết | Xác định nguồn giá trị và cách kiểm tra sau apply |
| Phê duyệt plan rồi để pipeline tạo plan khác | Artifact được áp dụng không còn là artifact đã review | Gắn approval với đúng plan file và apply chính file đó |

## Checklist

- [ ] Đã xác nhận đúng commit, môi trường, workspace và backend.
- [ ] Đã đọc toàn bộ resource action trong plan, gồm create, update, replace và delete.
- [ ] Đã phân biệt Terraform address, tên hiển thị và provider identifier.
- [ ] Đã xác định hệ thống bên ngoài phụ thuộc tên, ID, ARN hoặc DNS.
- [ ] Đã kiểm tra CIDR, subnet, route, IP, DNS và security group.
- [ ] Đã đánh giá khả năng mất kết nối hoặc mở rộng phạm vi mạng.
- [ ] Đã xác định resource có chứa dữ liệu và tác động khi destroy/replace.
- [ ] Đã kiểm tra backup, restore, retention, snapshot và encryption.
- [ ] Đã đánh giá principal, action, resource, trust policy và condition.
- [ ] Đã xem xét quyền mạng và quyền dữ liệu cùng với IAM.
- [ ] Đã lần theo dependency graph và tác động dây chuyền.
- [ ] Đã xác định downtime, migration, rollback và người chịu trách nhiệm.
- [ ] Plan artifact được review chính là artifact sẽ được apply.
- [ ] Các rủi ro cao đã có điều kiện xử lý và phê duyệt phù hợp.

## Tài liệu tham khảo

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
- [Terraform Language: Resource Lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform Language: Moved Blocks](https://developer.hashicorp.com/terraform/language/moved)
- [AWS Provider: Security Group](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/security_group)
