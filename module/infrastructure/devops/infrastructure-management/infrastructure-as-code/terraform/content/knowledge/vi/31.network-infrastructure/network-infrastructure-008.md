# Thực hành thay đổi quy tắc kết nối với plan và bằng chứng kiểm tra

Quy tắc kết nối quyết định workload nào được phép trao đổi dữ liệu, qua giao thức và cổng nào, từ nguồn đến đích nào. Một thay đổi nhỏ như mở thêm cổng quản trị, cho phép subnet mới truy cập database hoặc thay đổi route có thể làm dịch vụ mất kết nối hoặc mở rộng bề mặt tấn công. Vì vậy, thay đổi network infrastructure bằng Terraform cần có phạm vi rõ ràng, plan được review và bằng chứng xác minh sau triển khai.

Terraform giúp mô tả quy tắc kết nối dưới dạng code, so sánh cấu hình với state và tạo plan thể hiện hành động dự kiến. Plan cho biết Terraform định thay đổi resource nào; nó không tự chứng minh rằng luồng mạng thực tế sẽ hoạt động hoặc bị chặn đúng như mong đợi. Sau apply, cần kiểm tra cả cấu hình control plane và hành vi data plane từ nguồn đến đích, lưu lại kết quả để người khác có thể review và truy vết.

Sau bài học này, người học có thể:

- Xác định nguồn, đích, giao thức, cổng và hướng của một luồng kết nối.
- Phân biệt security group, network ACL, firewall rule và route rule.
- Chuyển yêu cầu kết nối thành Terraform configuration có phạm vi tối thiểu.
- Đọc plan để phát hiện rule được thêm, sửa, xóa hoặc thay thế.
- Nhận diện thay đổi có thể gây gián đoạn hoặc mở rộng quyền truy cập.
- Triển khai thay đổi theo quy trình review, approval và saved plan.
- Xác minh cấu hình sau apply và kiểm tra kết nối từ đúng nguồn.
- Thu thập bằng chứng trước/sau, xử lý lỗi và chuẩn bị phương án rollback.
- Phân biệt plan evidence, control-plane evidence và data-plane evidence.

## 1. Mô hình hóa một yêu cầu kết nối

Trước khi sửa HCL, hãy mô tả luồng mạng bằng các thuộc tính cụ thể. Một yêu cầu như “cho application truy cập database” chưa đủ để triển khai an toàn. Cần biết workload nguồn, endpoint đích, giao thức, port, môi trường, lý do nghiệp vụ và thời hạn nếu đây là quyền tạm thời.

Một mô tả luồng nên có:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Source | Workload hoặc network nào khởi tạo kết nối? | Application security group. |
| Destination | Kết nối đi đến service hoặc network nào? | Database security group. |
| Direction | Ingress hay egress tại lớp đang cấu hình? | Ingress vào database. |
| Protocol | TCP, UDP, ICMP hoặc protocol khác? | TCP. |
| Port | Port hoặc port range nào cần thiết? | TCP/5432. |
| Environment | Luồng thuộc dev, staging hay production? | Production. |
| Purpose | Vì sao luồng này cần tồn tại? | Application đọc/ghi PostgreSQL. |
| Owner | Ai chịu trách nhiệm về luồng? | Orders service team. |
| Duration | Quyền lâu dài hay tạm thời? | Đến ngày kết thúc migration. |
| Verification | Làm sao chứng minh luồng đúng? | Connection test từ application subnet. |

### Ví dụ yêu cầu cụ thể

```text
Flow ID: NET-042
Source: orders application workload
Destination: orders PostgreSQL database
Direction: ingress at database boundary
Protocol: TCP
Destination port: 5432
Source identity: application security group
Environment: production
Purpose: application database access
Owner: orders platform team
Verification: TCP connection test from application runtime
Negative check: unrelated workload cannot connect to database
```

Mô tả này giúp reviewer xác nhận rule chỉ cho đúng workload cần thiết. Nếu yêu cầu chỉ ghi `0.0.0.0/0` hoặc “mở port 5432”, chưa đủ thông tin để biết nguồn nào sẽ được cấp quyền.

## 2. Phân biệt các lớp kiểm soát network

Một luồng kết nối có thể đi qua nhiều lớp. Cho phép ở một lớp không có nghĩa mọi lớp khác cũng cho phép.

| Thành phần | Phạm vi | Đặc điểm | Câu hỏi khi review |
| --- | --- | --- | --- |
| Security group | Gắn với network interface/resource theo cloud provider. | Thường stateful; rule mô tả traffic được phép. | Workload nào được vào/ra resource? |
| Network ACL | Gắn với subnet trong một số cloud. | Với AWS NACL, rule stateless và có thứ tự đánh giá. | Cả chiều đi và chiều về có được cho phép không? |
| Firewall policy | Network boundary hoặc firewall service. | Có thể hỗ trợ stateful/stateless, rule priority và logging. | Rule có đúng zone, policy và thứ tự không? |
| Route table | Quyết định next hop cho traffic. | Không thay thế kiểm soát firewall. | Destination có route đến gateway/network đúng không? |
| DNS | Ánh xạ tên sang địa chỉ. | Không tự cấp quyền kết nối. | Client phân giải đúng endpoint không? |
| Network policy trong cluster | Pod/workload boundary. | Tùy CNI và nền tảng. | Selector và namespace có khớp workload không? |

### Security group và network ACL

Security group AWS là stateful: nếu một kết nối được cho phép, traffic phản hồi của kết nối đó được xử lý theo trạng thái kết nối. Network ACL AWS là stateless: cần xem cả inbound và outbound rule, bao gồm ephemeral port cho traffic phản hồi nếu kiến trúc yêu cầu.

Không áp dụng giả định stateful/stateless cho mọi firewall sản phẩm. Đọc hành vi của dịch vụ cụ thể và kiểm tra cả hai chiều của luồng.

### Route và firewall giải quyết hai vấn đề khác nhau

Route table xác định traffic được chuyển đi đâu. Security group/firewall xác định traffic có được phép hay không. Một route tồn tại không có nghĩa firewall cho phép; một firewall rule cho phép cũng không tạo ra route còn thiếu.

Khi kết nối không hoạt động, cần kiểm tra DNS, route, network policy, firewall, security group, NACL, endpoint listener và ứng dụng theo đúng đường đi.

## 3. Chọn rule theo nguyên tắc least privilege

Một rule an toàn nên cho phép đúng source, destination, protocol và port cần thiết. Hạn chế dùng CIDR rộng hoặc mở toàn bộ port nếu ứng dụng chỉ cần một luồng cụ thể.

Ưu tiên theo thứ tự:

1. Tham chiếu identity của workload hoặc security group nguồn khi nền tảng hỗ trợ.
2. Dùng subnet/CIDR hẹp đã được xác minh nếu không thể tham chiếu identity.
3. Chỉ mở protocol và port cần thiết.
4. Đặt description có mục đích và owner.
5. Có thời hạn hoặc kế hoạch loại bỏ cho rule tạm thời.
6. Xác minh không có rule khác đã cấp quyền rộng hơn khiến rule mới không còn tác dụng bảo vệ.

Ví dụ, database chỉ cần nhận kết nối TCP/5432 từ application security group. Tham chiếu security group thường bền vững hơn việc hard-code địa chỉ IP của từng instance, vì workload có thể scale hoặc thay IP.

### Những cấu hình cần review đặc biệt

- `0.0.0.0/0` hoặc `::/0` cho ingress.
- Mở SSH/RDP hoặc cổng quản trị từ Internet.
- Mở toàn bộ port (`-1`, `0-65535`) không có lý do rõ ràng.
- Egress unrestricted trên workload nhạy cảm.
- Rule cho CIDR chồng lấn hoặc bao trùm nhiều network không liên quan.
- Thay đổi rule dùng chung cho nhiều ứng dụng.
- Xóa rule đang phục vụ health check, replication hoặc management plane.

Không phải mọi egress `0.0.0.0/0` đều tự động sai; có hệ thống cần outbound Internet qua NAT hoặc proxy. Tuy nhiên, phải hiểu đích thực tế, kiểm soát đường đi và giới hạn bằng firewall/proxy/DNS policy nếu cần.

## 4. Quản lý security group bằng Terraform

Ví dụ dưới đây dùng AWS provider để minh họa. Tách security group resource khỏi rule resource giúp mỗi luồng kết nối có address và lifecycle riêng, thuận tiện review thay đổi.

```hcl
resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Network boundary for orders application"
  vpc_id      = var.vpc_id

  tags = {
    Environment = var.environment
    Application = "orders"
    Owner       = "orders-platform"
  }
}

resource "aws_security_group" "database" {
  name        = "orders-database"
  description = "Network boundary for orders database"
  vpc_id      = var.vpc_id

  tags = {
    Environment = var.environment
    Application = "orders"
    Owner       = "orders-platform"
  }
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "NET-042: PostgreSQL from orders application"
}
```

Rule này cho phép nguồn thuộc application security group kết nối đến database security group trên TCP/5432. Tham chiếu resource tạo dependency trong Terraform graph: security group phải tồn tại trước khi rule được tạo.

### Dùng CIDR khi cần thiết

Nếu source không phải một security group có thể tham chiếu, có thể dùng CIDR đã được xác minh:

```hcl
resource "aws_vpc_security_group_ingress_rule" "database_from_reporting_subnet" {
  security_group_id = aws_security_group.database.id
  cidr_ipv4         = var.reporting_subnet_cidr
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  description       = "NET-057: PostgreSQL from approved reporting subnet"
}
```

Biến `reporting_subnet_cidr` nên có type/validation phù hợp và được cấp từ nguồn cấu hình đáng tin. Tránh thay CIDR bằng `0.0.0.0/0` chỉ để xử lý lỗi kết nối.

### Egress rule

Nếu security group được cấu hình egress theo danh sách cụ thể, có thể mô tả đích database:

```hcl
resource "aws_vpc_security_group_egress_rule" "application_to_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "NET-042: Application to PostgreSQL"
}
```

Hãy xem xét cả ingress và egress hiện có của security group. Một rule ingress mới không có tác dụng nếu source security group hoặc một network control khác chặn traffic; ngược lại, egress unrestricted có thể khiến một ingress rule hẹp không đủ thể hiện chính sách tổng thể.

Lưu ý: AWS security group có default egress behavior phụ thuộc cách resource được tạo và quản lý. Khi chuyển từ inline rules hoặc thay đổi provider version, hãy đọc plan kỹ để tránh tạo hai nguồn quản lý cùng một rule hoặc vô tình xóa rule mặc định.

## 5. Quản lý network ACL và firewall rule

Network ACL AWS là stateless và rule được đánh giá theo thứ tự rule number. Khi thay đổi NACL, cần mô hình hóa cả chiều inbound và outbound.

Ví dụ minh họa một inbound rule cho phép TCP/443 từ CIDR nội bộ:

```hcl
resource "aws_network_acl_rule" "allow_https_from_internal" {
  network_acl_id = var.network_acl_id
  egress         = false
  rule_number    = 120
  protocol       = "tcp"
  rule_action    = "allow"
  cidr_block     = var.internal_client_cidr
  from_port      = 443
  to_port        = 443
}
```

Khi dùng NACL stateless, hãy kiểm tra rule outbound cho traffic phản hồi và ephemeral ports theo client/server behavior. Một rule inbound cho port 443 riêng lẻ có thể chưa đủ cho kết nối hoạt động.

Với firewall policy khác, các thuộc tính cần review có thể gồm priority, source/destination zone, address group, service object, action, logging và default policy. Không dùng ví dụ HCL của AWS để suy ra schema của Azure Firewall, Google Cloud firewall hoặc thiết bị network của bên thứ ba.

## 6. Chuẩn bị trước khi thay đổi

Trước khi sửa Terraform, hãy xác định baseline và tác động của luồng hiện tại.

Checklist baseline:

- Workspace, account/project, region và VPC/VNet đúng.
- Source và destination identity đã được xác minh.
- Security group/firewall policy hiện tại đã được ghi nhận.
- Port, protocol và direction đã được xác nhận với owner ứng dụng.
- Route, DNS, endpoint và các lớp network liên quan đã được xác định.
- Có bằng chứng kết nối hiện tại hoặc lỗi hiện tại.
- Có change request, owner và thời gian triển khai.
- Có phương án rollback và tiêu chí dừng.

### Bảng before-state

| Rule ID/Address | Source | Destination | Protocol/port | Action | Owner |
| --- | --- | --- | --- | --- | --- |
| `db-from-app` | `sg-orders-app` | `sg-orders-db` | TCP/5432 | Allow | Orders platform |
| `db-from-reporting` | `10.40.8.0/24` | `sg-orders-db` | TCP/5432 | Allow | Data platform |

Đây là dữ liệu minh họa. Bằng chứng thực tế cần dùng resource ID, rule ID hoặc address tương ứng trong môi trường triển khai.

## 7. Tạo thay đổi nhỏ và có mục đích

Một pull request nên mô tả một mục tiêu kết nối chính hoặc một nhóm thay đổi có liên quan. Tránh trộn việc mở port database, đổi route Internet và tái cấu trúc toàn bộ security group trong cùng một change nếu không cần thiết.

Mỗi rule nên có:

- Terraform address ổn định.
- Source/destination rõ ràng.
- Protocol/port chính xác.
- Description liên kết tới change/request ID.
- Owner hoặc application tag nếu nền tảng hỗ trợ.
- Test plan và bằng chứng xác minh dự kiến.

Ví dụ biến hóa cấu hình theo environment:

```hcl
variable "database_port" {
  description = "TCP port của database"
  type        = number
  default     = 5432

  validation {
    condition     = var.database_port >= 1 && var.database_port <= 65535
    error_message = "database_port phải nằm trong khoảng TCP port hợp lệ."
  }
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = var.database_port
  to_port                      = var.database_port
  description                  = "Approved application database access"
}
```

Nếu port là một phần cố định của service contract, không nhất thiết phải biến nó thành input tùy chỉnh. Biến hóa chỉ hữu ích khi consumer thật sự cần chọn giá trị và có validation phù hợp.

## 8. Tạo và đọc Terraform plan

Plan là điểm kiểm tra trước apply. Nó cho biết Terraform dự định thêm, cập nhật, thay thế hoặc xóa resource dựa trên configuration, state và refresh data.

Ví dụ quy trình local/CI:

```bash
terraform fmt -check
terraform validate
terraform plan -out=network-change.tfplan
terraform show -no-color network-change.tfplan
```

Các lệnh trên là ví dụ trong tài liệu, không phải thao tác đã thực hiện trên workspace này. Trong HCP Terraform/Enterprise, plan cũng có thể được tạo và review trong run UI/API theo workflow của workspace.

### Cần đọc gì trong plan?

- Resource address nào được thêm?
- Rule nào được xóa hoặc thay thế?
- Security group ID hoặc network ACL ID có đúng không?
- Source CIDR/security group reference có đúng không?
- Protocol, from_port và to_port có đúng không?
- Có rule nào bị mở rộng từ một CIDR hẹp sang CIDR rộng không?
- Có thay đổi route, subnet association hoặc network gateway ngoài phạm vi không?
- Có replacement làm gián đoạn kết nối không?
- Có thay đổi ngoài ý muốn do provider/schema hoặc inline rule migration không?

### Phân biệt update và replacement

Một thay đổi rule có thể được provider biểu diễn thành add/delete riêng hoặc replacement tùy resource type và thuộc tính. Nếu plan cho thấy security group hoặc network resource bị replace, hãy đánh giá khả năng gián đoạn, thứ tự tạo/xóa và dependency của workload. Không chỉ dựa vào ký hiệu `~` hoặc `-/+`; đọc thuộc tính thay đổi và resource phụ thuộc.

### Saved plan và review

Nếu quy trình yêu cầu apply đúng plan đã review, lưu saved plan trong artifact store riêng tư và apply chính artifact đó. Plan file và JSON plan có thể chứa dữ liệu nhạy cảm; giới hạn quyền truy cập, thời hạn lưu và không đăng raw plan vào nơi công khai.

Nếu source, variables, provider context hoặc state thay đổi sau khi plan được tạo, cần tạo plan mới và review lại. Không apply một plan đã stale chỉ vì đã có approval trước đó.

## 9. Đọc plan theo góc nhìn của luồng kết nối

Không chỉ kiểm tra số resource `add/change/destroy`. Hãy chuyển diff thành câu trả lời cho yêu cầu mạng.

Ví dụ bảng review:

| Hạng mục | Trước | Sau | Đánh giá |
| --- | --- | --- | --- |
| Source | `sg-orders-app` | `sg-orders-app` | Giữ nguyên workload nguồn. |
| Destination | `sg-orders-db` | `sg-orders-db` | Đúng database boundary. |
| Protocol | TCP | TCP | Không đổi. |
| Port | Không có rule 5432 | TCP/5432 | Thêm đúng service port. |
| CIDR | Không áp dụng | Không mở CIDR Internet | Không mở rộng nguồn. |
| Rule description | Không có | `NET-042...` | Có change reference. |

Plan phải thể hiện đúng các giá trị này. Nếu plan hiển thị một CIDR khác hoặc rule có port range rộng hơn, dừng và điều tra trước khi apply.

### Các dấu hiệu cần dừng

- `0.0.0.0/0` hoặc `::/0` xuất hiện mà không có approval cụ thể.
- `protocol = "-1"` hoặc port range rộng không có lý do.
- Resource bị replace nhưng chưa có maintenance plan.
- Rule bị xóa có thể phục vụ health check hoặc traffic hiện tại.
- Thay đổi áp dụng nhầm workspace/account/region.
- Plan có nhiều thay đổi ngoài mục tiêu network request.
- Plan không xác định được source/destination do giá trị unknown.

## 10. Thực hiện apply có kiểm soát

Chỉ apply khi plan được review, đúng workspace/state và đã đạt approval cần thiết.

Quy trình:

1. Xác nhận commit và workspace.
2. Xác nhận provider account/region và backend state.
3. Xác nhận plan artifact chưa stale.
4. Kiểm tra review/approval và policy result.
5. Kiểm tra không có run khác đang apply cùng state.
6. Apply saved plan hoặc confirm run đã được review.
7. Theo dõi diagnostics và trạng thái cuối.
8. Ghi run ID, commit, actor và thời gian.

Không dùng `-target` để triển khai một phần network change như cách thông thường nếu chưa đánh giá dependency graph và tác động. Targeted operations có thể bỏ qua thay đổi cần thiết khác hoặc để hệ thống ở trạng thái trung gian. Nếu buộc phải dùng cho tình huống recovery, ghi rõ lý do, scope và bước đưa cấu hình về trạng thái nhất quán.

Không tắt state locking để vượt qua lock contention. Dừng và xác minh run đang giữ lock trước khi tiếp tục.

## 11. Xác minh sau apply: control plane và data plane

Apply thành công chứng minh Terraform/provider đã hoàn thành thao tác theo run; nó không chứng minh ứng dụng thực sự kết nối được hoặc luồng ngoài ý muốn đã bị chặn.

### Control-plane verification

Kiểm tra cấu hình đã được cloud/provider ghi nhận:

- Security group hoặc firewall rule tồn tại.
- Rule ID và resource ID đúng.
- Source/destination reference đúng.
- Protocol và port đúng.
- Rule priority/action đúng với firewall có thứ tự.
- Route và subnet association đúng nếu thay đổi có liên quan.
- Không có rule trùng hoặc rule cũ còn mở rộng quyền.
- Terraform plan tiếp theo không đề xuất thay đổi ngoài ý muốn.

### Data-plane verification

Kiểm tra kết nối từ đúng nguồn và tới đúng đích:

- DNS phân giải đúng endpoint.
- TCP handshake tới port dự kiến thành công.
- Ứng dụng thực hiện health check hoặc request nghiệp vụ thành công.
- Luồng không được phép bị từ chối theo chính sách.
- Firewall/flow logs ghi nhận đúng source, destination, action và timestamp.

Kiểm tra data plane phải chạy từ network location đại diện cho workload thực tế. Một lệnh kiểm tra từ laptop hoặc runner ngoài VPC không chứng minh application subnet có cùng đường đi hoặc quyền truy cập.

### Positive và negative test

| Test | Kết quả mong đợi | Ý nghĩa |
| --- | --- | --- |
| Application workload kết nối database TCP/5432 | Thành công | Luồng được phép hoạt động. |
| Workload không thuộc application security group kết nối database | Bị từ chối | Rule không mở rộng sang workload ngoài phạm vi. |
| Application kết nối port không được cấp | Bị từ chối | Chỉ port cần thiết được cho phép. |
| Health check từ load balancer | Thành công | Không làm hỏng luồng health check. |

Negative test cần được thực hiện an toàn, không tạo tải hoặc dò quét ngoài phạm vi được phép. Dùng workload test được phê duyệt và ghi nhận nguồn kiểm tra.

## 12. Thu thập bằng chứng kiểm tra

Bằng chứng nên cho reviewer thấy yêu cầu ban đầu, plan được duyệt, thay đổi thực tế và kết quả kiểm tra. Không chỉ chụp một màn hình “apply complete”.

Một bộ evidence tối thiểu:

1. Change request ID, mục đích và owner.
2. Commit SHA hoặc configuration version.
3. Workspace, account/project, region và resource address.
4. Bảng rule trước và sau.
5. Plan summary và plan artifact reference.
6. Reviewer/approver và thời điểm phê duyệt.
7. Apply run ID và trạng thái cuối.
8. Control-plane evidence: rule ID, source, destination, protocol, port và action.
9. Data-plane evidence: kết quả positive test và negative test.
10. Log/flow evidence có timestamp và correlation reference nếu có.
11. Kết quả plan sau apply hoặc drift check.
12. Rollback procedure và người chịu trách nhiệm.

### Mẫu evidence record

```text
Change ID: NET-042
Workspace: network-production
Commit: 8a1b2c3d...
Resource: aws_vpc_security_group_ingress_rule.database_from_application
Source: sg-orders-app
Destination: sg-orders-db
Protocol/port: TCP/5432
Plan: 1 add, 0 change, 0 destroy
Approval: platform-network-owner / approved at 10:30 UTC
Apply run: run-12345 / applied
Control-plane: rule-abc123 confirmed
Positive test: application-to-db TCP connect passed
Negative test: unrelated workload denied
Logs: flow-log reference FL-2026-042
Follow-up: no unexpected diff in post-apply plan
```

Đây là mẫu dữ liệu minh họa. Trong thực tế, không ghi secret, token, private IP nhạy cảm hoặc thông tin có thể làm lộ topology nội bộ vào ticket công khai. Dùng kho evidence có quyền truy cập phù hợp.

### Bằng chứng phải có thể truy vết

Ảnh chụp màn hình có thể hữu ích nhưng nên đi kèm dữ liệu có cấu trúc: run ID, timestamp, resource ID, test source, destination và kết quả. Bằng chứng cần chỉ ra đúng môi trường và đúng phiên bản cấu hình đã được apply.

## 13. Xử lý khi kết nối không hoạt động sau thay đổi

Nếu apply thành công nhưng kết nối thất bại, không nên mở rộng CIDR hoặc port ngay lập tức. Hãy xác định lớp nào đang chặn.

Quy trình điều tra:

1. Xác nhận client chạy trong đúng subnet/network và dùng đúng identity.
2. Kiểm tra DNS và endpoint address.
3. Kiểm tra route table, gateway, peering, transit gateway hoặc VPN path.
4. Kiểm tra security group ingress/egress ở source và destination.
5. Kiểm tra NACL inbound/outbound nếu sử dụng.
6. Kiểm tra firewall policy, priority và default action.
7. Kiểm tra endpoint listener, process và application health.
8. Kiểm tra flow logs hoặc firewall logs để tìm accepted/rejected traffic.
9. Đối chiếu rule ID và plan đã apply.
10. Tạo change nhỏ tiếp theo nếu cần, có plan và approval mới.

### Ví dụ phân loại lỗi

| Triệu chứng | Lớp có thể liên quan | Bằng chứng cần xem |
| --- | --- | --- |
| DNS name không resolve | DNS/private hosted zone/resolver | DNS query result và resolver logs. |
| TCP timeout | Route, firewall, SG, NACL hoặc endpoint | Route path, flow logs và connection test. |
| Connection refused | Endpoint listener hoặc service process | Listener/health status và application logs. |
| Một chiều hoạt động, chiều khác lỗi | Stateless ACL/firewall hoặc asymmetric route | Inbound/outbound rule và route hai chiều. |
| Chỉ một subnet bị lỗi | Subnet association, route table hoặc NACL | Subnet-to-route/NACL association. |
| Plan sau apply lại muốn thay rule | Drift, provider normalization hoặc duplicate ownership | State, remote rule và provider diagnostics. |

## 14. Rollback và phương án phục hồi

Rollback network cần được chuẩn bị trước khi apply, nhất là khi rule ảnh hưởng database, management plane, VPN hoặc shared network.

Một rollback plan nên có:

- Terraform commit trước thay đổi hoặc commit revert đã chuẩn bị.
- Rule address và giá trị trước thay đổi.
- Các resource phụ thuộc và thứ tự phục hồi.
- Điều kiện kích hoạt rollback.
- Người có quyền quyết định và thực hiện.
- Cách xác minh kết nối trở lại trạng thái an toàn.
- Bằng chứng và thời điểm rollback.

Nếu thay đổi chỉ thêm một rule mới, rollback có thể là loại bỏ rule đó qua HCL và tạo plan mới. Nếu thay đổi thay thế resource hoặc chuyển ownership rule, cần xem xét state mapping và remote configuration trước khi revert.

Không sửa trực tiếp cloud console rồi bỏ qua Terraform. Nếu cần thao tác khẩn cấp ngoài Terraform để khôi phục dịch vụ, ghi lại thay đổi, sau đó reconcile HCL/state và chạy plan để đưa nguồn sự thật về nhất quán.

### Không dùng state restore như rollback mặc định

Khôi phục state backup không tự khôi phục remote firewall/security group. State cũ có thể khiến Terraform hiểu sai remote object hiện tại. Ưu tiên revert configuration hoặc tạo migration có kiểm soát, rồi review plan trước khi apply.

## 15. Phát hiện drift và xử lý thay đổi ngoài Terraform

Network rule có thể bị sửa ngoài Terraform bởi console, automation khác hoặc hệ thống bảo mật. Khi đó configuration, state và remote infrastructure có thể không còn đồng nhất.

Khi phát hiện drift:

1. Xác định rule nào thay đổi và ai thực hiện nếu audit log có dữ liệu.
2. Đánh giá thay đổi là hợp lệ, khẩn cấp hay trái policy.
3. Kiểm tra ảnh hưởng tới kết nối và security posture.
4. Nếu thay đổi hợp lệ, cập nhật HCL theo change process.
5. Nếu thay đổi trái policy, tạo kế hoạch khôi phục có review.
6. Chạy plan để xem Terraform sẽ thay đổi remote rule như thế nào.
7. Lưu evidence và owner của quyết định.

Không tự động apply mọi drift mà chưa xác minh. Một rule được thêm ngoài Terraform có thể là hotfix hợp lệ hoặc là một lỗ hổng; cần hiểu bối cảnh trước khi reconcile.

## 16. Tổ chức Terraform code cho network rules

Khi số lượng rule tăng, cần tổ chức cấu hình để dễ tìm owner và review.

Một cấu trúc minh họa:

```text
network/
├── main.tf
├── variables.tf
├── outputs.tf
├── security-groups.tf
├── security-group-rules.tf
├── network-acls.tf
├── route-tables.tf
└── tests/
    └── network-rules.tftest.hcl
```

Có thể tách module theo application boundary hoặc network domain. Tránh tạo một module quá tổng quát cho mọi rule nếu làm mất ngữ cảnh owner và mục đích của luồng.

### Quy ước đặt tên

- Dùng tên thể hiện source và destination.
- Gắn application/environment vào resource name hoặc tag.
- Description tham chiếu change ID hoặc service purpose.
- Dùng biến có type rõ cho CIDR, port và protocol.
- Không để nhiều resource block cùng quản lý một remote rule.

Ví dụ address:

```text
aws_vpc_security_group_ingress_rule.database_from_application
aws_vpc_security_group_ingress_rule.database_from_reporting_subnet
aws_vpc_security_group_egress_rule.application_to_database
```

## 17. Kiểm thử rule trước khi triển khai

Có thể dùng Terraform Test để xác minh module tạo đúng rule từ input. Test không thay thế kiểm tra network thật, nhưng giúp phát hiện sai source, port hoặc protocol trước apply.

Ví dụ assertion trong `.tftest.hcl`:

```hcl
run "database_rule_uses_application_source" {
  command = plan

  variables {
    database_port = 5432
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.database_from_application.from_port == 5432
    error_message = "Database ingress phải dùng TCP/5432."
  }

  assert {
    condition     = aws_vpc_security_group_ingress_rule.database_from_application.to_port == 5432
    error_message = "Database ingress không được mở rộng port range."
  }
}
```

Để kiểm tra nguồn, có thể assert `referenced_security_group_id` khớp security group của application. Nếu dùng mock provider, cung cấp giá trị xác định cho resource ID.

### Phân biệt test logic và test connectivity

| Loại test | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Terraform Test/plan assertion | HCL tạo đúng source, port, protocol và rule address theo input. | Cloud đã áp dụng rule hoặc network path hoạt động. |
| Control-plane query | Remote rule tồn tại với giá trị mong đợi. | Application thực sự kết nối được qua toàn bộ path. |
| Data-plane connection test | Luồng từ vị trí test thực tế có thể hoạt động hoặc bị chặn. | Mọi workload/subnet khác đều có cùng hành vi. |
| Flow/firewall logs | Có bằng chứng traffic được accept/deny tại điểm quan sát. | Các điểm mạng không có log cũng có cùng kết quả. |

## 18. An toàn khi thay đổi network trong production

Network change có thể ảnh hưởng nhiều workload cùng dùng chung security group, route table hoặc firewall policy. Trước khi triển khai production:

- Xác định tất cả consumer của resource dùng chung.
- Xác nhận maintenance window nếu có nguy cơ gián đoạn.
- Kiểm tra health check, monitoring, replication và management traffic.
- Có owner từ application/network/security cùng review khi cần.
- Ưu tiên thêm rule mới và xác minh trước khi xóa rule cũ nếu chiến lược chuyển đổi cho phép.
- Dùng staged rollout theo môi trường hoặc subnet.
- Có tiêu chí rollback rõ ràng.
- Theo dõi logs và service metrics sau apply.

Không phải mọi thay đổi đều nên dùng chiến lược add-before-remove. Rule cũ có thể quá rộng và cần thu hẹp ngay theo security policy; khi đó cần đánh giá rủi ro và phối hợp với owner trước khi triển khai.

## 19. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plan mở port rộng hơn yêu cầu | `from_port`/`to_port` hoặc protocol sai. | Đối chiếu flow request và sửa HCL trước apply. |
| Rule ingress đúng nhưng app vẫn timeout | Route, egress, NACL, firewall hoặc endpoint chặn. | Kiểm tra toàn bộ network path và flow logs. |
| Kết nối từ laptop được nhưng từ workload không được | Test source không đại diện cho subnet/security identity của workload. | Chạy test từ workload hoặc network location tương ứng. |
| NACL cho phép chiều đi nhưng không có chiều về | NACL stateless hoặc ephemeral port chưa được cho phép. | Kiểm tra cả inbound/outbound và client port behavior. |
| Plan xóa rule không mong muốn | Inline rule và standalone rule cùng quản lý, hoặc provider normalization. | Chọn một mô hình ownership và reconcile state/HCL. |
| Rule thay đổi làm security group bị replace | Thuộc tính/resource behavior yêu cầu replacement. | Đánh giá downtime và dependency; tạo migration plan. |
| Rule mới không có hiệu lực | Một lớp khác vẫn deny hoặc source/destination reference sai. | Kiểm tra control plane từng lớp và data-plane evidence. |
| Apply thành công nhưng không có bằng chứng kết nối | Chỉ kiểm tra Terraform run status. | Bổ sung positive/negative connectivity tests và log references. |
| Sau hotfix console, Terraform muốn revert | Remote drift chưa được phản ánh trong HCL/state. | Xác nhận hotfix, cập nhật code hoặc plan khôi phục có review. |
| Rollback bằng state backup làm sai mapping | Nhầm state restore với remote configuration restore. | Reconcile HCL với remote state hiện tại và lập plan mới. |

## 20. Quy trình thực hành end-to-end

1. **Nhận yêu cầu:** xác định change ID, owner, mục đích và thời hạn.
2. **Mô tả flow:** source, destination, direction, protocol, port và environment.
3. **Xác định control points:** security group, NACL, firewall, route, DNS và network policy.
4. **Thu thập baseline:** rule hiện tại, resource ID và kết quả kết nối trước thay đổi.
5. **Sửa HCL:** thay đổi nhỏ, address rõ và description có change reference.
6. **Chạy kiểm tra tĩnh/test:** format, validate và assertion cho rule quan trọng.
7. **Tạo plan:** xác nhận workspace, account, region, source/destination và action.
8. **Review:** kiểm tra CIDR, protocol, port range, replacement, destroy và resource ngoài phạm vi.
9. **Approve:** owner network/security/application xác nhận theo policy.
10. **Apply:** dùng plan đã review và theo dõi run.
11. **Control-plane check:** xác nhận remote rule/route/firewall policy.
12. **Data-plane check:** chạy positive và negative test từ network location đúng.
13. **Lưu evidence:** plan, approval, run ID, rule ID, logs và test results.
14. **Post-apply plan:** xác nhận không còn diff ngoài ý muốn.
15. **Theo dõi và đóng change:** ghi variance, drift hoặc follow-up nếu có.

## 21. Checklist review trước và sau thay đổi

**Yêu cầu và phạm vi**

- Source/destination có owner và identity rõ ràng không?
- Protocol, port và direction có được xác nhận không?
- Rule có giới hạn đúng CIDR hoặc workload identity không?
- Môi trường/workspace/account/region có chính xác không?
- Có resource dùng chung hoặc consumer bị ảnh hưởng không?

**Terraform plan**

- Plan có đúng rule address và action không?
- Có port range hoặc CIDR rộng hơn yêu cầu không?
- Có rule/resource bị xóa hoặc replace ngoài dự kiến không?
- Có thay đổi route/NACL/firewall ngoài scope không?
- Plan artifact có được bảo vệ và chưa stale không?

**Triển khai và xác minh**

- Approval và change window đã đạt chưa?
- Apply run có đúng commit và workspace không?
- Remote rule có đúng source, destination, protocol và port không?
- Positive test có thành công từ workload thực tế không?
- Negative test có chứng minh luồng ngoài phạm vi bị chặn không?
- Flow/firewall logs có timestamp và correlation reference không?
- Post-apply plan có ổn định không?

**Bằng chứng và phục hồi**

- Có before/after rule table không?
- Có plan, approver, run ID và commit reference không?
- Có test result và log evidence không?
- Có rollback procedure và owner không?
- Có ghi nhận drift hoặc thay đổi ngoài Terraform không?

## Kết luận

Thay đổi quy tắc kết nối bằng Terraform cần bắt đầu từ một flow được mô tả rõ, sau đó chuyển thành rule có source, destination, protocol, port và owner cụ thể. Plan giúp reviewer hiểu Terraform sẽ thêm, sửa, xóa hoặc thay thế thành phần nào; nó không chứng minh luồng mạng thực tế đã hoạt động đúng. Sau apply, hãy xác minh control plane và data plane bằng positive/negative tests từ đúng vị trí workload, lưu plan, approval, run ID, rule ID và log evidence. Quy trình có baseline, plan review, approval, verification và rollback giúp thay đổi network có thể truy vết, giảm nguy cơ gián đoạn và tránh mở quyền kết nối rộng hơn nhu cầu.
