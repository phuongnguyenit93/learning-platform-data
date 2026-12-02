# Xử lý địa chỉ IP, tên miền và liên kết khi thay thế tài nguyên

Khi một tài nguyên hạ tầng phải được thay thế, đối tượng mới thường có ID, địa chỉ mạng hoặc endpoint khác đối tượng cũ. Nếu ứng dụng, DNS, firewall, load balancer hoặc tài nguyên khác vẫn tham chiếu thông tin cũ, việc thay thế có thể làm gián đoạn dịch vụ dù Terraform đã tạo tài nguyên mới thành công.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, quản lý vòng đời tài nguyên cần xem xét cả danh tính tài nguyên lẫn các mối liên kết xung quanh nó. Đặc biệt, địa chỉ IP, tên miền và association cần được thiết kế để có thể chuyển sang tài nguyên mới theo trình tự có kiểm soát. Mục tiêu là duy trì một điểm truy cập ổn định, giảm thời gian gián đoạn và bảo đảm state phản ánh đúng quan hệ sau thay đổi.

## Vì sao thay thế tài nguyên có thể làm thay đổi endpoint?

Một số thuộc tính hạ tầng có thể cập nhật tại chỗ; một số thuộc tính khác buộc provider phải xóa đối tượng cũ và tạo đối tượng mới. Khi replacement xảy ra, các thông tin sau có thể thay đổi:

- Resource ID hoặc instance ID.
- Địa chỉ IPv4/IPv6 công khai hoặc riêng tư.
- Network interface, subnet hoặc địa chỉ được gán động.
- DNS name do nền tảng cấp.
- Endpoint, target hoặc liên kết với load balancer.
- Association giữa máy tính, IP, volume, route, security group hoặc target group.

Ví dụ, một máy ảo được thay thế có thể nhận instance ID và public IP mới. Nếu client đang kết nối trực tiếp đến IP cũ, client có thể không kết nối được sau khi máy cũ bị xóa. Nếu ứng dụng truy cập qua một DNS name ổn định trỏ đến load balancer, việc thay máy ảo phía sau có thể không làm thay đổi endpoint mà client sử dụng.

Điểm quan trọng là phân biệt **địa chỉ của một tài nguyên cụ thể** với **địa chỉ dịch vụ mà người dùng hoặc ứng dụng tiêu thụ**. Địa chỉ tài nguyên có thể thay đổi theo vòng đời; endpoint dịch vụ nên ổn định khi kiến trúc cho phép.

## Phân biệt IP động, IP tĩnh và IP riêng

### Địa chỉ IP động

Địa chỉ IP động được nền tảng cấp theo vòng đời hoặc cấu hình mạng của tài nguyên. Khi instance bị thay thế, địa chỉ có thể thay đổi. Không nên giả định public IP hoặc private IP sẽ được giữ nguyên nếu nền tảng không cam kết điều đó.

IP động phù hợp khi:

- Client không kết nối trực tiếp bằng IP của instance.
- Dịch vụ được truy cập qua load balancer, DNS hoặc service discovery.
- Hệ thống có thể tự cập nhật địa chỉ qua registry hoặc API.
- Việc thay địa chỉ không ảnh hưởng đến hợp đồng kết nối của ứng dụng.

### Địa chỉ IP tĩnh hoặc được cấp phát riêng

Một địa chỉ IP được cấp phát thành tài nguyên độc lập có thể tồn tại lâu hơn instance. Khi máy chủ thay thế, nhóm có thể chuyển association của IP đó sang instance hoặc network interface mới, tùy khả năng nền tảng.

Trên AWS, Elastic IP là ví dụ về địa chỉ IPv4 công khai có thể được cấp phát độc lập và liên kết với tài nguyên phù hợp trong cùng region. Có thể mô hình hóa địa chỉ và association thành hai resource riêng:

```hcl
resource "aws_eip" "service" {
  domain = "vpc"

  tags = {
    Name = "orders-api-public-ip"
  }
}

resource "aws_eip_association" "service" {
  allocation_id = aws_eip.service.id
  instance_id   = aws_instance.app.id
}
```

Trong mô hình này, `aws_eip.service` sở hữu địa chỉ được cấp phát; `aws_eip_association.service` mô tả việc gắn địa chỉ với instance. Khi instance thay đổi, association có thể được cập nhật để trỏ đến instance mới trong khi allocation của Elastic IP vẫn giữ nguyên. Cần kiểm tra điều kiện của dịch vụ, vùng, loại network interface và khả năng chuyển association trước khi áp dụng.

IP tĩnh không tự động giải quyết mọi vấn đề chuyển đổi. Trong thời gian disassociate/associate, kết nối có thể bị gián đoạn; instance mới phải sẵn sàng nhận traffic; firewall, route và dịch vụ bên trong phải được cấu hình đúng. Nếu yêu cầu gần như không gián đoạn, cần quy trình chuyển traffic theo giai đoạn hoặc một lớp endpoint ổn định hơn.

### Địa chỉ IP riêng và network interface

Private IP thường gắn với network interface hoặc cấu hình mạng của instance. Nếu ứng dụng phụ thuộc vào private IP cố định, cần xác định nền tảng có cho phép giữ network interface hoặc chuyển interface sang instance mới không. Ví dụ trên AWS, một Elastic Network Interface có thể được quản lý riêng và gắn với instance trong các điều kiện hỗ trợ của nền tảng.

Không nên cố giữ private IP bằng cách gán thủ công một địa chỉ đã được cấp cho interface khác. Hãy kiểm tra subnet, availability zone, giới hạn attachment, địa chỉ primary/secondary và quy tắc bảo mật. Trong nhiều kiến trúc, dùng DNS nội bộ hoặc service discovery sẽ ít ràng buộc với vòng đời máy chủ hơn việc buộc client biết IP riêng.

## Dùng DNS làm lớp định danh ổn định

DNS giúp client sử dụng tên dịch vụ thay vì phải biết IP của từng instance. Khi tài nguyên phía sau được thay thế, nhóm có thể cập nhật bản ghi DNS hoặc giữ nguyên bản ghi nếu tên đó trỏ đến một endpoint trung gian ổn định.

Các mô hình phổ biến:

- **DNS trỏ trực tiếp đến IP instance:** đơn giản nhưng cần cập nhật bản ghi mỗi khi IP thay đổi.
- **DNS trỏ đến IP tĩnh:** có thể giữ tên và IP qua replacement nếu association được chuyển thành công.
- **DNS trỏ đến load balancer:** endpoint client ổn định trong khi instance hoặc target phía sau thay đổi.
- **DNS/service discovery động:** ứng dụng tra cứu danh sách endpoint đang khỏe thay vì giữ một địa chỉ cố định.

### TTL và cache DNS

TTL (Time to Live) quy định thời gian resolver có thể cache một bản ghi DNS. Khi thay đổi A/AAAA/CNAME hoặc alias target, client có thể tiếp tục sử dụng kết quả cũ cho đến khi cache hết hạn. Không phải mọi client đều tuân thủ TTL giống nhau; một số runtime hoặc proxy có thể cache lâu hơn.

Trước một lần chuyển endpoint:

1. Xác định TTL hiện tại và các lớp cache liên quan.
2. Nếu cần giảm thời gian hội tụ, giảm TTL trước thay đổi và chờ TTL cũ hết hiệu lực theo kế hoạch.
3. Tạo và kiểm tra endpoint mới trước khi đổi DNS.
4. Cập nhật record hoặc alias.
5. Theo dõi truy vấn và kết nối từ nhiều vị trí.
6. Chỉ gỡ endpoint cũ sau khi traffic đã chuyển và không còn client hợp lệ sử dụng nó.

Giảm TTL ngay trước khi đổi record không làm các cache đang giữ TTL cũ hết hạn sớm hơn. Vì vậy, cần thực hiện trước đủ thời gian và hiểu hành vi resolver của hệ thống.

### Ví dụ quản lý bản ghi DNS trên AWS

Nếu muốn trỏ một tên miền đến load balancer, có thể dùng Route 53 alias record:

```hcl
resource "aws_route53_record" "api" {
  zone_id = var.hosted_zone_id
  name    = "api.example.com"
  type    = "A"

  alias {
    name                   = aws_lb.api.dns_name
    zone_id                = aws_lb.api.zone_id
    evaluate_target_health = true
  }
}
```

Record tham chiếu DNS name và zone ID của load balancer. Nếu instance phía sau load balancer được thay thế, bản ghi DNS có thể không cần thay đổi. Nếu chính load balancer bị thay thế, Terraform có thể cập nhật alias target theo giá trị mới. Cần kiểm tra thứ tự tạo load balancer mới, health check, chuyển traffic và xóa load balancer cũ.

Đây là ví dụ cho AWS Route 53 và AWS provider; các nền tảng DNS khác có schema và hành vi riêng. Với DNS record thông thường, cần kiểm tra khả năng cập nhật tại chỗ, TTL, record type và giới hạn của zone. Không phải mọi DNS provider đều hỗ trợ alias theo cách tương tự.

## Duy trì endpoint ổn định bằng load balancer

Một mẫu kiến trúc phổ biến là đặt load balancer hoặc reverse proxy trước nhóm instance. Client chỉ biết DNS name của dịch vụ; backend instance có thể được tạo mới, thay thế hoặc mở rộng mà không cần thay endpoint client.

```mermaid
flowchart TD
    C[Client] --> D[api.example.com]
    D --> L[Load balancer]
    L --> T1[Target group]
    T1 --> A[Instance mới]
    T1 --> B[Instance hiện tại]
```

Quy trình thay instance có thể gồm:

1. Tạo instance mới với cấu hình và phiên bản ứng dụng mong muốn.
2. Đăng ký instance mới vào target group.
3. Chờ health check xác nhận target mới khỏe.
4. Chuyển hoặc phân phối traffic đến target mới.
5. Theo dõi lỗi, latency và chỉ số nghiệp vụ.
6. Drain kết nối và gỡ target cũ.
7. Xóa instance cũ sau khi xác nhận không còn traffic cần giữ.

Load balancer giúp tách endpoint client khỏi địa chỉ từng instance, nhưng bản thân load balancer, listener, target group và DNS vẫn có vòng đời riêng. Nếu thay chính load balancer, cần chiến lược giữ DNS/alias, tạo song song hoặc chuyển traffic theo giai đoạn.

## Quản lý association như một phần của vòng đời

Một tài nguyên thường có nhiều liên kết bên ngoài:

- Elastic IP gắn với instance hoặc network interface.
- Network interface gắn với instance và subnet.
- Volume gắn với instance.
- Instance đăng ký trong target group.
- DNS record trỏ đến IP hoặc load balancer.
- Route table association gắn với subnet.
- Security group được gắn vào network interface.
- Certificate gắn với listener hoặc endpoint.

Nếu association bị bỏ qua, tài nguyên mới có thể tồn tại nhưng không được kết nối đúng với hệ thống. Với Terraform, hãy mô hình hóa association bằng resource hoặc thuộc tính phù hợp của provider và dùng tham chiếu trực tiếp để tạo dependency khi có thể.

Ví dụ, nếu một target group đăng ký instance mới, cấu hình cần tham chiếu instance ID mới. Nếu chỉ dùng một ID được hard-code hoặc lưu trong file cũ, association có thể tiếp tục trỏ đến đối tượng đã bị thay thế.

Không nên để hai công cụ cùng quản lý một association. Ví dụ, Terraform tạo association nhưng script thủ công chuyển IP sang instance khác; state và trạng thái thực tế có thể lệch nhau. Hãy xác định một nguồn sở hữu liên kết, hoặc quy định rõ cách bàn giao và cập nhật state khi hệ thống ngoài thực hiện chuyển đổi.

## Điều khiển thứ tự replacement trong Terraform

Terraform có lifecycle meta-arguments giúp kiểm soát một số hành vi khi thay thế tài nguyên.

### `create_before_destroy`

Mặc định, một số replacement được thực hiện theo thứ tự destroy rồi create. `create_before_destroy = true` yêu cầu Terraform tạo đối tượng thay thế trước khi hủy đối tượng cũ khi resource/provider cho phép:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
```

Điều này có thể giảm khoảng thời gian không có instance, nhưng không tự chuyển IP, DNS, volume hoặc traffic. Nếu tên tài nguyên phải duy nhất hoặc quota không cho phép tồn tại hai bản cùng lúc, create-before-destroy có thể thất bại. Cần xem xét các dependency và association liên quan trước khi chọn.

### `prevent_destroy`

`prevent_destroy = true` có thể chặn một plan phá hủy tài nguyên khi lifecycle rule còn nằm trong cấu hình:

```hcl
resource "aws_db_instance" "primary" {
  identifier = "orders-primary"
  # Các thuộc tính database khác

  lifecycle {
    prevent_destroy = true
  }
}
```

Đây là lớp bảo vệ bổ sung cho tài nguyên quan trọng, không phải phương án backup hay quy trình phê duyệt. Nếu khai báo resource bị xóa khỏi cấu hình, rule lifecycle cũng không còn ở đó để chặn việc xóa. Vẫn cần review plan, backup và kiểm soát quyền apply.

### Tham chiếu trực tiếp và `depends_on`

Nếu association tham chiếu thuộc tính của tài nguyên mới, Terraform có thể suy ra thứ tự từ tham chiếu. Chỉ dùng `depends_on` khi có quan hệ phụ thuộc thực sự nhưng không thể thể hiện qua dữ liệu đầu vào/đầu ra. Cả tham chiếu lẫn `depends_on` đều chỉ giúp sắp xếp thao tác trong graph; chúng không đảm bảo dịch vụ đã đạt readiness hoặc traffic đã chuyển thành công.

## Chiến lược thay thế theo giai đoạn

Đối với dịch vụ quan trọng, không nên xem replacement như một thao tác đơn lẻ. Có thể chọn một trong các chiến lược sau:

| Chiến lược | Cách thực hiện | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Stop then create | Dừng hoặc xóa bản cũ rồi tạo bản mới | Tài nguyên không thể tồn tại song song và downtime chấp nhận được | Thời gian gián đoạn, phục hồi nếu tạo mới thất bại |
| Create before destroy | Tạo bản mới, xác minh rồi xóa bản cũ | Có thể chạy song song và quota cho phép | Trùng tên, quota, IP, dữ liệu và association |
| Blue/green | Duy trì hai môi trường, chuyển traffic sau khi kiểm tra | Cần rollback nhanh và endpoint có lớp định tuyến | Đồng bộ dữ liệu, chi phí tạm thời, chuyển traffic |
| Rolling replacement | Thay từng instance/nhóm nhỏ | Có nhiều bản sao và ứng dụng hỗ trợ phân tán tải | Capacity, session, drain và tính tương thích phiên bản |
| DNS cutover | Tạo endpoint mới rồi đổi DNS | Client truy cập qua DNS và chấp nhận thời gian hội tụ | TTL, cache, client giữ kết nối cũ |

Chọn chiến lược dựa trên yêu cầu availability, dữ liệu, quota, khả năng tồn tại song song và thời gian phục hồi. Một thay đổi có thể kết hợp nhiều chiến lược, ví dụ tạo target mới, đăng ký target vào load balancer rồi cập nhật DNS sau khi health check đạt.

## Kiểm tra trước khi thay thế

Trước khi apply, hãy lập danh sách các định danh và liên kết sẽ thay đổi:

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| Resource ID | ID cũ và ID mới là gì? Tài nguyên nào phụ thuộc ID đó? |
| Public/private IP | IP có thay đổi không? Có cần giữ IP tĩnh hoặc chuyển network interface không? |
| DNS | Record nào cần cập nhật? TTL và cache ảnh hưởng bao lâu? |
| Load balancer | Target mới đã khỏe chưa? Khi nào drain target cũ? |
| Association | EIP, volume, security group, certificate và target group được gắn lại thế nào? |
| Data | Dữ liệu có được giữ, snapshot hoặc replicate không? |
| Access | Quyền, firewall và route có cho phép tài nguyên mới hoạt động không? |
| Rollback | Có thể trỏ lại IP/DNS/target cũ không? Tài nguyên cũ còn tồn tại bao lâu? |
| Ownership | Công cụ hoặc nhóm nào quản lý từng association và endpoint? |

Sau apply, xác minh cả trạng thái Terraform lẫn hành vi thực tế: địa chỉ mới, DNS resolution, kết nối từ các mạng liên quan, health check, log và chỉ số dịch vụ. Plan thành công chỉ xác nhận các thao tác quản lý đã hoàn tất theo provider; nó không tự chứng minh mọi client đã chuyển sang endpoint mới.

## Ví dụ: thay instance nhưng giữ endpoint dịch vụ

Giả sử `orders-api` đang chạy trên một instance phía sau load balancer. Instance cũ cần được thay bằng image mới.

**Thiết kế dễ gây gián đoạn:** client kết nối trực tiếp đến public IP của instance. Khi instance bị thay thế, IP có thể đổi và client phải cập nhật cấu hình. Nếu DNS trỏ thẳng đến IP đó, record cũng cần được đổi và client có thể tiếp tục dùng kết quả cũ trong thời gian cache.

**Thiết kế tách endpoint:** client truy cập `api.example.com`, DNS trỏ đến load balancer, load balancer gửi traffic đến target group. Terraform tạo instance mới, đăng ký target, chờ health check, sau đó loại instance cũ. DNS client không đổi khi chỉ backend instance được thay thế.

Trước khi thực hiện, nhóm cần kiểm tra target group health, capacity, session handling, kết nối database và khả năng rollback. Nếu load balancer cũng phải thay thế, cần một kế hoạch riêng cho alias/DNS và thời gian chuyển traffic.

## Những sai lầm thường gặp

- **Giả định IP sẽ giữ nguyên sau replacement.** IP động có thể được cấp lại; hãy dùng endpoint ổn định hoặc tài nguyên IP được quản lý riêng khi thật sự cần.
- **Chỉ tạo tài nguyên mới mà quên association.** Instance mới có thể không có EIP, volume, security group hoặc target group phù hợp.
- **Coi DNS update là tức thời.** Resolver và client có thể giữ cache cũ theo TTL hoặc chính sách riêng.
- **Dùng `create_before_destroy` cho mọi resource.** Một số tài nguyên không thể tồn tại song song do tên duy nhất, quota hoặc ràng buộc nền tảng.
- **Coi `prevent_destroy` là bảo vệ dữ liệu.** Nó không thay thế backup, restore test và quyền kiểm soát apply.
- **Chuyển IP trước khi endpoint mới sẵn sàng.** Client có thể bị chuyển đến một tài nguyên chưa phục vụ được.
- **Để script và Terraform cùng quản lý association.** State có thể không còn phản ánh liên kết thực tế.
- **Không kiểm tra client sau DNS cutover.** Một số client có thể tiếp tục dùng IP cũ hoặc giữ kết nối hiện tại.
- **Xóa tài nguyên cũ ngay sau khi tạo mới.** Cần thời gian xác minh, drain và khả năng rollback phù hợp.

## Bài tập tự kiểm tra

Một API nội bộ hiện chạy trên một máy ảo có private IP cố định mà nhiều hệ thống khác đã cấu hình trực tiếp. Nhóm cần thay máy ảo do cập nhật hệ điều hành. Hãy xác định:

1. Có thể đặt một DNS name ổn định trước khi replacement không? Những client nào cần chuyển từ IP sang DNS?
2. Nếu phải giữ IP, nền tảng có hỗ trợ quản lý network interface hoặc IP riêng độc lập với instance không?
3. Có thể tạo máy mới song song, kiểm tra health rồi chuyển association không?
4. Route, security group, certificate, volume và monitoring nào cần gắn lại?
5. Nếu chuyển endpoint thất bại, cách nào đưa traffic về máy cũ?
6. Sau khi chuyển, cần kiểm tra DNS, kết nối, log và metric nào trước khi xóa tài nguyên cũ?

Gợi ý: ưu tiên giảm phụ thuộc của client vào IP instance bằng DNS hoặc endpoint trung gian. Nếu yêu cầu bắt buộc giữ IP, kiểm tra cơ chế IP/network interface của nền tảng và điều kiện chuyển association. Chỉ chuyển traffic sau khi máy mới sẵn sàng, giữ đường rollback trong khoảng thời gian đã định và xác nhận các client thực tế đã chuyển.

Khi thay thế tài nguyên, hãy theo dõi đồng thời **danh tính tài nguyên, IP, DNS và các association**. Thiết kế endpoint ổn định, chuyển liên kết theo thứ tự, kiểm tra readiness và giữ phương án phục hồi giúp thay đổi vòng đời diễn ra có kiểm soát mà không làm client phụ thuộc vào địa chỉ tạm thời của một instance.
