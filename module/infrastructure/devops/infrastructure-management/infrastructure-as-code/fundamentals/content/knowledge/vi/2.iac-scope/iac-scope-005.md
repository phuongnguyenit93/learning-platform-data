# Máy chủ, mạng, lưu trữ, DNS và quyền truy cập trong mô hình IaC

Infrastructure as Code (IaC) có thể quản lý nhiều lớp của một môi trường công nghệ: máy chủ cung cấp năng lực xử lý, mạng kết nối các thành phần, lưu trữ giữ dữ liệu, DNS định tuyến tên miền và quyền truy cập xác định ai hoặc dịch vụ nào được phép thao tác. Khi đưa các thành phần này vào IaC, nhóm cần xác định rõ tài nguyên nào thuộc phạm vi quản lý, ai sở hữu vòng đời của chúng và các thành phần phụ thuộc nhau ra sao.

Phạm vi IaC không chỉ là danh sách dịch vụ mà một công cụ có thể tạo ra. Đó còn là ranh giới trách nhiệm giữa mã cấu hình, công cụ thực thi, nền tảng đích và những quy trình khác đang vận hành hệ thống. Một phạm vi được xác định rõ giúp môi trường có thể tái tạo, thay đổi có thể rà soát và tài nguyên không bị nhiều hệ thống cùng quản lý ngoài ý muốn.

## 1. Xác định phạm vi hạ tầng được quản lý bằng IaC

Một mô hình IaC thường mô tả các tài nguyên có vòng đời tương đối rõ ràng và được quản lý thông qua API hoặc giao diện điều khiển của nền tảng. Phạm vi có thể gồm tài nguyên cloud, thiết bị mạng, máy chủ tại trung tâm dữ liệu, cụm Kubernetes hoặc dịch vụ SaaS có provider phù hợp.

Trước khi viết cấu hình, nhóm nên trả lời bốn câu hỏi:

1. **Tài nguyên nào cần được quản lý?** Xác định cụ thể loại tài nguyên, thuộc tính và môi trường, ví dụ máy ảo ứng dụng, subnet riêng, bucket lưu log, bản ghi DNS và vai trò dịch vụ.
2. **Ai chịu trách nhiệm về vòng đời?** Chọn một nguồn quản lý chính cho mỗi tài nguyên để tránh Terraform, Ansible, script và thao tác thủ công cùng thay đổi một thuộc tính.
3. **Công cụ có thể quản lý đến đâu?** Kiểm tra provider hoặc API hỗ trợ thao tác tạo, đọc, cập nhật, xóa và import. Một dịch vụ có thể chỉ hỗ trợ một phần vòng đời.
4. **Đâu là ranh giới với hệ thống khác?** Phân biệt cấu hình hạ tầng với triển khai ứng dụng, dữ liệu nghiệp vụ, danh tính người dùng và các hoạt động vận hành thường ngày.

Phạm vi có thể thay đổi theo tổ chức. Một nhóm nền tảng có thể quản lý VPC, subnet, firewall và DNS dùng chung; nhóm ứng dụng quản lý máy chủ, bucket và bản ghi DNS riêng của ứng dụng. Điều quan trọng là trách nhiệm được ghi nhận và các nhóm phối hợp qua đầu ra, giao diện hoặc hợp đồng rõ ràng.

## 2. Máy chủ và năng lực tính toán

Trong IaC, lớp máy chủ thường bao gồm máy ảo, nhóm máy tự mở rộng, node pool, cấu hình máy bare-metal hoặc tài nguyên tính toán do nhà cung cấp cloud cung cấp. Mã nguồn có thể mô tả:

- Loại máy, số lượng, vùng hoặc khu vực triển khai.
- Image hệ điều hành, kích thước CPU và bộ nhớ.
- Khóa hoặc cơ chế truy cập quản trị được nền tảng hỗ trợ.
- Đĩa gắn kèm, network interface, subnet và security group.
- Metadata, tag, lịch tắt/mở và chính sách tự mở rộng.
- Liên kết với load balancer, role hoặc service account.

Một điểm cần phân định là **hạ tầng máy chủ** và **cấu hình bên trong hệ điều hành**. IaC có thể tạo máy, chọn image, gắn đĩa và cấp thông tin khởi tạo. Việc cài package, tạo file cấu hình, quản lý dịch vụ hoặc cập nhật người dùng trên hệ điều hành có thể do cloud-init, Ansible, công cụ quản lý cấu hình hay image đã chuẩn hóa đảm nhiệm.

Ranh giới này không cố định cho mọi tổ chức. Nhóm có thể dùng user data hoặc cloud-init để thực hiện bước khởi tạo ngắn, nhưng nên tránh để nhiều công cụ cùng sở hữu một cấu hình hệ điều hành. Nếu máy chủ được tạo lại thường xuyên, image bất biến đã đóng gói sẵn ứng dụng và phụ thuộc có thể giúp việc tái tạo dễ dự đoán hơn.

Khi mô tả máy chủ, cần xem xét cả vòng đời. Ví dụ, thay đổi loại máy có thể cập nhật tại chỗ hoặc yêu cầu thay thế tùy nền tảng. Thay thế máy chủ có thể làm mất dữ liệu trên đĩa tạm, thay đổi địa chỉ IP hoặc gây gián đoạn nếu hệ thống không có nhiều bản sao. Kế hoạch IaC cần được rà soát cùng các tác động đó.

## 3. Mạng và kết nối giữa các thành phần

Mạng xác định tài nguyên có thể giao tiếp với nhau theo đường nào và qua những cổng nào. Đây thường là một trong những lớp nền tảng được tạo trước khi triển khai máy chủ hoặc dịch vụ.

Các tài nguyên mạng thường gặp gồm:

| Nhóm tài nguyên | Ví dụ | Vai trò trong môi trường |
|---|---|---|
| Mạng riêng | VPC, VNet, virtual network | Tạo không gian địa chỉ và ranh giới mạng |
| Phân đoạn mạng | Subnet, subnet route association | Chia vùng triển khai hoặc vùng tin cậy |
| Định tuyến | Route table, internet gateway, NAT gateway | Xác định đường đi của lưu lượng |
| Kiểm soát lưu lượng | Security group, network ACL, firewall rule | Giới hạn nguồn, đích, giao thức và cổng |
| Kết nối liên mạng | Peering, VPN, transit gateway | Kết nối mạng giữa môi trường hoặc địa điểm |
| Cân bằng tải | Load balancer, listener, target group | Phân phối yêu cầu đến các đích phù hợp |

Khi quản lý mạng bằng IaC, cần làm rõ dải CIDR, quy tắc định tuyến, vùng công khai và riêng tư, luồng vào/ra và quan hệ giữa các mạng. Tránh khai báo quyền truy cập quá rộng chỉ để làm cho ứng dụng kết nối được; hãy xác định luồng cần thiết rồi giới hạn theo nguồn, đích và cổng.

Các tài nguyên mạng thường có quan hệ phụ thuộc. Subnet cần mạng cha; route table cần được liên kết với subnet; máy chủ cần network interface trong subnet; load balancer cần listener và nhóm đích. Dùng tham chiếu giữa tài nguyên trong mã nguồn để công cụ xác định thứ tự thực thi, thay vì sao chép các mã định danh dễ thay đổi vào nhiều nơi.

Không phải mọi luồng mạng đều được thể hiện bằng một tài nguyên IaC. DNS, chính sách của firewall bên ngoài, kết nối của nhà cung cấp viễn thông hoặc quy tắc trên thiết bị không có provider có thể nằm ngoài phạm vi. Nhóm nên ghi nhận các phụ thuộc ngoài hệ thống để tránh cho rằng triển khai IaC đã tự động tạo đủ kết nối đầu cuối.

## 4. Lưu trữ và vòng đời dữ liệu

IaC có thể tạo và cấu hình các dịch vụ lưu trữ, chẳng hạn:

- **Object storage:** bucket hoặc container để lưu log, bản sao lưu, tệp tĩnh và đối tượng dữ liệu.
- **Block storage:** volume gắn với máy ảo hoặc máy chủ.
- **File storage:** hệ thống tệp dùng chung qua giao thức mạng.
- **Database storage:** dịch vụ cơ sở dữ liệu được quản lý, bao gồm cấu hình dung lượng, sao lưu và khả năng phục hồi.

Các thuộc tính thường được quản lý gồm dung lượng hoặc loại lưu trữ, vùng đặt dữ liệu, mã hóa, versioning, chính sách vòng đời, quyền truy cập, retention và cấu hình sao lưu. Nhóm cần xác định yêu cầu về độ bền, khả năng phục hồi, thời gian lưu và vị trí dữ liệu trước khi chọn loại tài nguyên.

Một phân biệt quan trọng là **tài nguyên lưu trữ** và **nội dung dữ liệu**. IaC thường phù hợp để tạo bucket, volume, database instance, chính sách mã hóa hoặc cấu hình sao lưu. Dữ liệu nghiệp vụ, bản ghi đang thay đổi liên tục và nội dung file thường được ghi bởi ứng dụng hoặc quy trình dữ liệu. Không nên xem việc tái tạo tài nguyên lưu trữ là đồng nghĩa với tái tạo được dữ liệu bên trong.

Thao tác xóa hoặc thay thế tài nguyên lưu trữ có thể gây mất dữ liệu hoặc làm dịch vụ không thể truy cập. Với tài nguyên quan trọng, cần thiết lập chính sách bảo vệ khi xóa, sao lưu và quy trình khôi phục. Một số nền tảng có tùy chọn ngăn xóa hoặc lưu lại dữ liệu khi hủy tài nguyên; cần kiểm tra hành vi cụ thể của provider và dịch vụ.

## 5. DNS và định danh dịch vụ

DNS ánh xạ tên miền hoặc tên máy chủ sang thông tin định tuyến như địa chỉ IP, tên đích hoặc các bản ghi dịch vụ. Trong mô hình IaC, DNS thường gồm:

- Hosted zone hoặc vùng DNS tương đương.
- Bản ghi A, AAAA, CNAME, TXT, MX, SRV và các loại được nhà cung cấp hỗ trợ.
- Alias hoặc bản ghi trỏ đến load balancer, CDN hay endpoint của dịch vụ.
- TTL, routing policy, health check hoặc cơ chế định tuyến theo vùng.

Ví dụ, ứng dụng có thể được truy cập qua app.example.com, trong khi bản ghi DNS trỏ đến load balancer. Khi IaC tạo load balancer và bản ghi DNS, cần thể hiện quan hệ giữa chúng để bản ghi dùng đúng tên đích hoặc địa chỉ đầu ra.

DNS cũng có ranh giới sở hữu. Nhà đăng ký tên miền (registrar), máy chủ DNS có thẩm quyền, hosted zone và bản ghi là các khái niệm liên quan nhưng không giống nhau. Một nhóm có thể quản lý bản ghi trong hosted zone mà không quản lý việc đăng ký hoặc gia hạn tên miền. Nếu nameserver tại registrar không trỏ đến zone mà IaC quản lý, các bản ghi được tạo trong zone đó có thể không có hiệu lực với người truy vấn bên ngoài.

Khi thay đổi DNS, cần chú ý TTL và thời gian lan truyền theo cơ chế cache của resolver. Việc cập nhật cấu hình thành công trên nền tảng không đảm bảo mọi client nhìn thấy giá trị mới ngay lập tức. Với thay đổi ảnh hưởng đến lưu lượng thật, nhóm nên lập kế hoạch chuyển đổi và có cách quay lui phù hợp.

## 6. Quyền truy cập và danh tính

Lớp quyền truy cập xác định ai hoặc dịch vụ nào được phép tạo, đọc, sửa hay xóa tài nguyên. Trong IaC, nhóm có thể quản lý:

- Role, policy, group và binding của hệ thống IAM.
- Quyền của workload hoặc service account.
- Trust relationship cho phép một danh tính đảm nhận role.
- Chính sách truy cập bucket, database, secret hoặc tài nguyên mạng.
- Quyền quản trị theo môi trường và ranh giới tài khoản hoặc project.

Mô hình quyền nên tuân theo nguyên tắc quyền tối thiểu: cấp đúng hành động, đúng tài nguyên và đúng thời hạn hoặc điều kiện khi nền tảng hỗ trợ. Tách danh tính triển khai CI/CD khỏi tài khoản cá nhân; dùng role hoặc workload identity thay cho khóa truy cập dài hạn nếu nền tảng cho phép.

Mã nguồn có thể chứa định nghĩa policy, nhưng không nên chứa mật khẩu, private key, token hoặc secret thực tế. Các giá trị bí mật cần được lấy từ secret manager hoặc hệ thống cấp phát thông tin xác thực trong lúc thực thi. Cần kiểm soát quyền đọc state vì một số provider có thể lưu thuộc tính nhạy cảm trong state dù chúng không xuất hiện rõ trong tệp cấu hình.

Quản lý danh tính con người có thể thuộc hệ thống Identity Provider (IdP) hoặc bộ phận quản trị danh tính trung tâm. IaC của một ứng dụng thường chỉ cần quản lý role và quyền mà workload sử dụng, hoặc cấu hình liên kết đến nhóm do IdP sở hữu. Trước khi quản lý người dùng và nhóm trực tiếp bằng IaC, hãy xác định nguồn dữ liệu chuẩn để tránh xung đột với quy trình cấp quyền của tổ chức.

## 7. Quan hệ phụ thuộc giữa các lớp tài nguyên

Máy chủ, mạng, lưu trữ, DNS và quyền truy cập tạo thành một hệ thống liên kết. Ví dụ, một ứng dụng web đơn giản có thể cần mạng riêng, subnet, quy tắc firewall, máy chủ, role để đọc bucket log và bản ghi DNS trỏ đến load balancer.

~~~mermaid
flowchart TD
    A["Mạng riêng / VPC"] --> B["Subnet và định tuyến"]
    B --> C["Máy chủ ứng dụng"]
    B --> D["Load balancer"]
    E["Quy tắc firewall"] --> C
    E --> D
    F["IAM role / policy"] --> C
    G["Bucket lưu log"] --> H["Chính sách lưu trữ"]
    C --> G
    D --> I["Bản ghi DNS"]
    J["Hosted zone"] --> I
~~~

Khi tổ chức cấu hình, có thể nhóm tài nguyên theo lớp nền tảng hoặc theo dịch vụ. Dù chọn cách nào, các tham chiếu và đầu ra cần thể hiện rõ quan hệ. Ví dụ:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.application_subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = var.application_instance_type
  subnet_id     = aws_subnet.application.id
}
~~~

Trong đoạn mã, subnet tham chiếu VPC và máy chủ tham chiếu subnet. Terraform có thể suy ra thứ tự tạo từ các tham chiếu này. Ví dụ chỉ minh họa quan hệ phụ thuộc; một cấu hình triển khai thực tế còn cần xác định provider, thông tin xác thực, quy tắc mạng, image hợp lệ và các thuộc tính bắt buộc khác.

Một số phụ thuộc nằm ngoài đồ thị của công cụ, chẳng hạn DNS zone được nhóm khác quản lý hoặc quyền được cấp từ IdP. Trong trường hợp đó, cần truyền đầu ra qua biến, data source hoặc giao diện bàn giao được kiểm soát; đồng thời ghi rõ điều kiện tiên quyết và chủ sở hữu.

## 8. Phân định công cụ và quyền sở hữu

Không có quy tắc rằng một công cụ duy nhất phải quản lý mọi thứ. Terraform hoặc OpenTofu có thể quản lý tài nguyên nền tảng qua provider; Ansible có thể cấu hình hệ điều hành; Helm hoặc công cụ triển khai Kubernetes có thể quản lý tài nguyên ứng dụng trong cụm. Điều cần tránh là hai công cụ cùng coi một tài nguyên hoặc cùng một thuộc tính là nguồn sự thật.

Một bảng phân định đơn giản có thể giúp nhóm thống nhất:

| Phạm vi | Công việc IaC thường đảm nhiệm | Ranh giới cần xác định |
|---|---|---|
| Máy chủ | Tạo máy, image, kích thước, đĩa, NIC, metadata | Cấu hình hệ điều hành và triển khai ứng dụng do công cụ nào quản lý |
| Mạng | VPC/VNet, subnet, route, firewall, load balancer | Luồng kết nối bên ngoài, thiết bị không có provider và quy tắc do nhóm mạng sở hữu |
| Lưu trữ | Tạo bucket, volume, database service, mã hóa, retention | Nội dung dữ liệu, migration và thao tác nghiệp vụ |
| DNS | Zone, record, alias, TTL, health check | Registrar, nameserver delegation và zone dùng chung |
| Quyền truy cập | Role, policy, service identity, resource binding | IdP, vòng đời tài khoản con người và nơi lưu secret |

Với mỗi tài nguyên, nên ghi nhận chủ sở hữu, môi trường, công cụ quản lý, backend/state tương ứng và quy trình thay đổi. Nếu chuyển tài nguyên đang tồn tại sang IaC, cần kiểm tra khả năng import và đưa tài nguyên vào state theo hướng dẫn của công cụ. Không nên tạo một tài nguyên mới trùng với tài nguyên hiện hữu chỉ vì cấu hình chưa có khai báo.

## 9. Áp dụng phạm vi IaC trong một ví dụ thực tế

Giả sử nhóm cần triển khai một ứng dụng web nội bộ. Phạm vi IaC có thể được chia như sau:

1. **Nền tảng mạng:** tạo mạng riêng, subnet ứng dụng, route và firewall chỉ cho phép lưu lượng cần thiết.
2. **Năng lực tính toán:** tạo máy chủ hoặc nhóm máy, gắn vào subnet, gắn role dịch vụ và cấu hình health check.
3. **Lưu trữ:** tạo bucket để lưu log, bật mã hóa, versioning và chính sách vòng đời phù hợp.
4. **DNS:** tạo bản ghi tên ứng dụng trỏ đến load balancer trong hosted zone do nhóm sở hữu.
5. **Quyền truy cập:** cấp role cho máy chủ chỉ được ghi log vào bucket; cấp quyền triển khai riêng cho pipeline.

Pipeline có thể kiểm tra cấu hình, tạo kế hoạch và yêu cầu phê duyệt trước khi áp dụng. Sau triển khai, nhóm xác minh máy chủ ở trạng thái hoạt động, load balancer nhận được health check, bucket có cấu hình bảo vệ dữ liệu và DNS phân giải đến đích dự kiến. Kiểm tra kết nối thực tế giúp phát hiện trường hợp từng tài nguyên được tạo thành công nhưng liên kết giữa chúng vẫn chưa đúng.

Nếu mạng dùng chung do nhóm nền tảng quản lý, nhóm ứng dụng có thể chỉ nhận ID của VPC và subnet qua một giao diện đã thống nhất. Nhóm ứng dụng quản lý máy chủ, bucket, role riêng và bản ghi DNS trong zone được phân quyền. Cách chia này làm rõ quyền thay đổi và giảm nguy cơ một nhóm vô tình sửa tài nguyên nền tảng của nhóm khác.

## 10. Các nguyên tắc khi mở rộng phạm vi quản lý

- **Bắt đầu từ ranh giới sở hữu:** xác định nhóm nào chịu trách nhiệm cho từng tài nguyên và thuộc tính trước khi đưa vào state.
- **Ưu tiên API và provider được hỗ trợ:** kiểm tra khả năng đọc, tạo, cập nhật, xóa và import để biết công cụ thực sự quản lý được phần nào.
- **Thể hiện phụ thuộc bằng tham chiếu:** dùng output và input có kiểm soát cho các ranh giới giữa module hoặc nhóm.
- **Bảo vệ tài nguyên có dữ liệu:** xem xét backup, retention, mã hóa, ngăn xóa và tác động thay thế trước khi áp dụng kế hoạch.
- **Giới hạn quyền của danh tính thực thi:** tách quyền đọc/plan và quyền apply khi quy trình cho phép; dùng danh tính dịch vụ phù hợp và quản lý secret an toàn.
- **Quản lý tài nguyên dùng chung cẩn thận:** phân định quyền sở hữu zone DNS, mạng, IAM và state để tránh nhiều nhóm ghi đè cấu hình.
- **Xác minh liên kết đầu cuối:** kiểm tra đường đi mạng, quyền truy cập, DNS và khả năng đọc/ghi dữ liệu sau khi triển khai.

Phạm vi IaC tốt giúp nhóm biết rõ tài nguyên nào được mô tả, công cụ nào chịu trách nhiệm thực thi và hệ thống nào là nguồn trạng thái thực tế. Khi các lớp máy chủ, mạng, lưu trữ, DNS và quyền truy cập được phân định cùng các phụ thuộc của chúng, hạ tầng có thể được tái tạo và thay đổi một cách nhất quán hơn.
