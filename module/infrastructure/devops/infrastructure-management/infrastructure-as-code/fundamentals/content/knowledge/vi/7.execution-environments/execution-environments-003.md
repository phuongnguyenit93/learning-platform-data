# Điều kiện về mạng, DNS, proxy và chứng chỉ để truy cập hệ thống đích

Một quy trình Infrastructure as Code (IaC) chỉ có thể tạo, đọc hoặc cập nhật tài nguyên khi môi trường thực thi kết nối được tới các hệ thống cần thiết. Mã Terraform có thể hợp lệ và thông tin xác thực có thể đúng, nhưng lệnh vẫn thất bại nếu runner không phân giải được tên miền, không có tuyến mạng, bị firewall chặn, proxy không được cấu hình hoặc chứng chỉ TLS không được tin cậy.

Vì vậy, khi chuẩn bị môi trường thực thi IaC, cần kiểm tra toàn bộ đường kết nối từ máy chạy công cụ đến từng endpoint: nền tảng cloud, backend lưu state, registry module/provider, repository mã nguồn và máy chủ đích. Các điều kiện này phải được thiết kế cùng quyền truy cập và bảo vệ bí mật để có thể triển khai nhất quán trong máy cá nhân, runner CI/CD, container hoặc môi trường thực thi từ xa.

## 1. Xác định ai kết nối tới đâu

Trước khi mở firewall hoặc cấu hình proxy, hãy lập danh sách các hệ thống mà một lần chạy IaC cần truy cập. Không phải mọi endpoint đều là tài nguyên được tạo ra; nhiều endpoint là dịch vụ điều khiển và phụ trợ cần thiết để công cụ hoạt động.

| Thành phần | Mục đích kết nối | Ví dụ |
|---|---|---|
| Nền tảng cloud/API provider | Đọc, tạo và cập nhật tài nguyên | AWS, Azure, Google Cloud API |
| Backend state | Đọc, ghi và khóa state | Object storage, dịch vụ state từ xa |
| Registry module/provider | Tải module và provider cần thiết | Terraform Registry hoặc private registry |
| Repository mã nguồn | Lấy mã IaC và module nội bộ | Git server, artifact repository |
| Hệ thống đích riêng tư | Cấu hình hoặc triển khai lên máy chủ/cluster | SSH, WinRM, Kubernetes API |
| Secrets manager | Lấy credential hoặc chứng chỉ cần dùng | Vault hoặc dịch vụ secrets của cloud |
| Dịch vụ danh tính | Lấy token và xác thực workload | OIDC identity provider, STS, OAuth endpoint |
| DNS resolver | Phân giải tên miền thành địa chỉ IP | DNS nội bộ hoặc resolver của VPC |
| Proxy hoặc gateway | Chuyển tiếp lưu lượng ra ngoài hoặc giữa các mạng | HTTP CONNECT proxy, egress gateway |

Một điểm cần phân biệt là **runner thực thi IaC** và **hệ thống đích được quản lý**. Ví dụ, Terraform chạy trên runner CI để gọi AWS API qua HTTPS. Nếu Terraform tạo một máy ảo riêng tư, runner không nhất thiết phải SSH vào máy ảo đó. Nhưng nếu pipeline tiếp tục chạy Ansible để cấu hình máy, runner hoặc một execution node cần đường kết nối tới máy chủ qua SSH.

Với mô hình agent hoặc pull-based, hệ thống đích có thể chủ động kết nối tới control plane hoặc dịch vụ quản lý. Khi đó, hướng kết nối và cổng cần mở sẽ khác. Hãy xác định đúng mô hình trước khi thiết kế firewall.

## 2. Đường đi mạng từ runner đến hệ thống đích

Một kết nối thường đi qua nhiều lớp: giao diện mạng của runner, route table, gateway, firewall, proxy (nếu có), DNS và endpoint đích. Một lớp chặn hoặc cấu hình sai có thể khiến toàn bộ yêu cầu thất bại.

### Luồng kết nối cơ bản

~~~mermaid
flowchart LR
    A["IaC runner"] --> B["DNS resolver"]
    B --> C["Địa chỉ IP của endpoint"]
    A --> D["Route và firewall"]
    D --> E{"Có dùng proxy?"}
    E -->|Có| F["HTTP/HTTPS proxy"]
    E -->|Không| G["Endpoint đích"]
    F --> G
    G --> H["TLS handshake"]
    H --> I["Authentication và authorization"]
    I --> J["Cloud API, backend hoặc máy chủ đích"]
~~~

Sơ đồ khái quát các bước cần thành công. DNS phân giải tên trước khi kết nối; route và firewall quyết định gói tin có thể tới đích; proxy có thể trở thành điểm trung gian; TLS xác minh kênh bảo mật; sau đó hệ thống đích mới kiểm tra danh tính và quyền.

### Các điều kiện mạng cần kiểm tra

**Định tuyến (routing).** Runner cần có tuyến tới subnet hoặc endpoint đích. Nếu runner nằm trong mạng riêng, cần xác định default route, NAT gateway, VPN, peering, private link hoặc kết nối chuyên dụng phù hợp. Hai mạng có thể cùng tồn tại nhưng không liên lạc được nếu route table không có tuyến hai chiều cần thiết.

**Firewall và security group.** Xác định nguồn, đích, giao thức và cổng thực tế. Ví dụ, gọi cloud API thường dùng HTTPS qua TCP 443; SSH thường dùng TCP 22; WinRM qua HTTPS thường dùng TCP 5986. Kubernetes API thường được cấu hình trên TCP 6443, nhưng endpoint và cổng có thể thay đổi theo nền tảng. Chỉ mở những luồng cần thiết và giới hạn nguồn truy cập.

**Network ACL và firewall của hệ điều hành.** Security group có thể cho phép lưu lượng nhưng network ACL hoặc firewall trên máy đích vẫn có thể chặn. Với firewall stateful, phản hồi thường được theo dõi theo phiên; với ACL stateless, cần kiểm tra cả cổng ephemeral cho lưu lượng trả về.

**Kết nối riêng tư.** Khi API hoặc máy chủ chỉ có địa chỉ private, runner phải chạy trong mạng có tuyến tới endpoint hoặc đi qua VPN/private connectivity được phê duyệt. Một runner hosted trên Internet thường không thể truy cập trực tiếp địa chỉ private của VPC nếu chưa có kết nối riêng.

**Egress.** Nhiều runner cần kết nối đi ra để tải provider, module, image, artifact và gọi API. Nếu môi trường giới hạn outbound, hãy xác định danh sách dịch vụ cần thiết và cách truy cập qua proxy hoặc mirror nội bộ. Một số hệ thống cũng cần inbound từ runner tới máy chủ để quản lý qua SSH/WinRM; không mở inbound rộng hơn phạm vi thực tế.

### Ví dụ về ma trận kết nối

| Nguồn | Đích | Giao thức/cổng thường gặp | Mục đích |
|---|---|---|---|
| IaC runner | Cloud provider API | HTTPS/TCP 443 | Quản lý tài nguyên |
| IaC runner | State backend | HTTPS/TCP 443 | Đọc/ghi state, locking qua dịch vụ |
| IaC runner | Module/provider registry | HTTPS/TCP 443 | Tải dependency |
| IaC runner | Git hoặc artifact server | HTTPS/TCP 443 hoặc SSH/TCP 22 | Lấy mã và artifact |
| IaC runner | Linux target | SSH/TCP 22 | Quản lý cấu hình |
| IaC runner | Windows target | WinRM HTTPS/TCP 5986 | Quản lý cấu hình |
| IaC runner | Kubernetes API | HTTPS, thường TCP 6443 | Quản lý tài nguyên cluster |
| Runner hoặc workload | DNS resolver | UDP/TCP 53 | Phân giải tên miền |

Đây là các giá trị phổ biến để định hướng kiểm tra, không phải danh sách mở cổng áp dụng cho mọi hệ thống. Endpoint, port, IP range và giao thức phải được xác minh theo nền tảng, kiến trúc mạng và chính sách của tổ chức.

## 3. DNS: phân giải đúng tên endpoint

IaC thường cấu hình endpoint bằng hostname thay vì IP cố định. Ví dụ, provider gọi API theo tên miền của nhà cung cấp cloud, backend state dùng hostname của object storage, còn máy chủ nội bộ có thể được gọi bằng tên trong private DNS zone.

Nếu DNS không hoạt động, kết nối sẽ thất bại trước cả bước TLS hoặc xác thực.

### Những vấn đề DNS thường gặp

- **Resolver không truy cập được:** runner không thể gửi truy vấn tới DNS server đã cấu hình.
- **Thiếu bản ghi:** hostname chưa có A hoặc AAAA record, hoặc tên nội bộ chưa được đăng ký.
- **Split-horizon DNS:** cùng một hostname trả về địa chỉ khác nhau tùy mạng hoặc resolver. Runner ở ngoài VPC có thể nhận public IP trong khi cần private IP.
- **Private hosted zone chưa được liên kết:** zone nội bộ tồn tại nhưng chưa gắn với VPC hoặc resolver phù hợp.
- **DNS forwarding sai:** truy vấn tới miền nội bộ không được chuyển tới DNS server có thẩm quyền.
- **Search suffix hoặc hostname sai:** tên ngắn được nối thêm suffix không đúng, dẫn tới phân giải nhầm endpoint.
- **IPv4/IPv6 không đồng bộ:** DNS trả cả A và AAAA nhưng runner chỉ có đường đi hoạt động cho một họ địa chỉ.
- **TTL và cache:** bản ghi vừa đổi nhưng resolver hoặc tiến trình còn giữ kết quả cũ.

### Kiểm tra DNS

Trên Windows, có thể dùng:

~~~powershell
Resolve-DnsName api.example.internal
nslookup api.example.internal
~~~

Trên Linux:

~~~bash
getent hosts api.example.internal
dig api.example.internal A
dig api.example.internal AAAA
~~~

Kiểm tra từ đúng môi trường chạy IaC. Nếu runner nằm trong container, hãy chạy truy vấn từ container đó; DNS của máy host có thể khác DNS mà container nhìn thấy. Với runner CI dùng theo job, cần kiểm tra trong chính job hoặc execution image tương ứng.

Kết quả DNS cần được đối chiếu với thiết kế: endpoint private phải trả về địa chỉ có thể định tuyến từ runner; endpoint public cần phân giải đúng và có đường egress. Không nên thay hostname bằng IP cố định chỉ để vượt qua lỗi DNS nếu dịch vụ dùng nhiều IP, load balancer, CDN hoặc TLS SNI.

## 4. Proxy: truy cập Internet qua điểm trung gian

Trong mạng doanh nghiệp, runner có thể không được phép kết nối trực tiếp ra Internet. HTTP/HTTPS proxy được dùng để chuyển tiếp yêu cầu tới endpoint bên ngoài.

Nhiều công cụ và thư viện nhận cấu hình proxy qua biến môi trường. Các tên thường gặp gồm:

- HTTP_PROXY và http_proxy cho yêu cầu HTTP.
- HTTPS_PROXY và https_proxy cho kết nối HTTPS.
- NO_PROXY và no_proxy để chỉ định hostname hoặc địa chỉ không đi qua proxy.

Ví dụ trên Linux:

~~~bash
export HTTPS_PROXY="http://proxy.example.internal:8080"
export HTTP_PROXY="http://proxy.example.internal:8080"
export NO_PROXY="localhost,127.0.0.1,.internal.example"
~~~

Tên biến được hỗ trợ và thứ tự ưu tiên giữa chữ hoa/chữ thường tùy công cụ hoặc thư viện. Một số chương trình xử lý NO_PROXY theo cách khác nhau, đặc biệt với CIDR, wildcard và tên miền có dấu chấm đầu. Hãy kiểm tra tài liệu của runtime và công cụ cụ thể.

### HTTPS qua HTTP proxy hoạt động như thế nào?

Với HTTPS, client thường yêu cầu proxy tạo một đường hầm TCP bằng phương thức CONNECT tới hostname và cổng đích. Sau đó, TLS handshake được thực hiện qua đường hầm. Proxy có thể chỉ chuyển tiếp dữ liệu mã hóa, hoặc trong một số môi trường doanh nghiệp có thể thực hiện TLS inspection theo chính sách.

Nếu proxy yêu cầu xác thực, credential proxy cần được cấp qua secret store hoặc cơ chế bảo mật của runner. Không ghi username/password vào repository, file log hoặc command line có thể bị lưu lại.

### Những lỗi proxy thường gặp

- Proxy hostname không phân giải được hoặc cổng proxy không truy cập được.
- Runner không nhận biến môi trường proxy trong job hoặc container.
- NO_PROXY chứa hostname không khớp endpoint thực tế.
- Proxy từ chối CONNECT tới domain hoặc port đích.
- Proxy yêu cầu xác thực nhưng credential hết hạn hoặc không được cấp.
- Công cụ tải provider/module dùng proxy khác với công cụ gọi cloud API.
- TLS inspection thay chứng chỉ máy chủ bằng chứng chỉ do CA nội bộ ký, nhưng runner chưa tin cậy CA đó.

Không nên thêm toàn bộ domain vào NO_PROXY chỉ để làm cho một lệnh chạy được. Hãy xác định endpoint nào cần truy cập trực tiếp, lý do cần bypass và giới hạn ngoại lệ theo đúng chính sách mạng.

## 5. Chứng chỉ TLS và chuỗi tin cậy

HTTPS bảo vệ dữ liệu truyền giữa runner và endpoint, đồng thời xác minh danh tính máy chủ thông qua chứng chỉ số. Kết nối TLS chỉ thành công nếu client có thể xác minh chứng chỉ và tên máy chủ phù hợp.

Một chứng chỉ máy chủ thường có:

- Subject Alternative Name (SAN) chứa hostname mà client đang truy cập.
- Thời hạn hiệu lực chưa hết.
- Chữ ký có thể xác minh qua chuỗi CA tin cậy.
- Thuật toán và khóa đáp ứng chính sách bảo mật.
- Chuỗi intermediate certificate đầy đủ để client xây dựng đường tin cậy tới root CA.

### Các lỗi chứng chỉ thường gặp

**Unknown CA hoặc self-signed certificate.** Endpoint dùng CA nội bộ hoặc chứng chỉ tự ký mà trust store của runner chưa tin cậy. Cần lấy CA certificate từ nguồn đáng tin cậy và cài vào trust store phù hợp.

**Hostname mismatch.** Client truy cập một hostname không có trong SAN của chứng chỉ. Có thể do cấu hình endpoint sai, proxy thay đổi đích hoặc chứng chỉ được cấp cho tên khác.

**Certificate expired hoặc not yet valid.** Chứng chỉ hết hạn hoặc thời gian hệ thống không chính xác. Kiểm tra cả ngày giờ của runner và chu kỳ cấp phát chứng chỉ.

**Thiếu intermediate certificate.** Máy chủ không gửi đủ chuỗi chứng chỉ để client xác minh. Cần cấu hình server/proxy cung cấp chain đầy đủ.

**TLS inspection.** Proxy doanh nghiệp giải mã và mã hóa lại phiên HTTPS bằng CA nội bộ. Runner phải tin cậy CA doanh nghiệp theo chính sách đã phê duyệt; không tắt kiểm tra chứng chỉ để vượt qua lỗi.

**TLS version hoặc cipher không tương thích.** Client và server không có phiên bản TLS hoặc bộ mã hóa chung theo chính sách. Cần nâng cấp runtime, thư viện hoặc endpoint theo cấu hình hỗ trợ, không hạ bảo mật tùy tiện.

### Cài CA nội bộ cho runner

Nếu tổ chức sử dụng CA nội bộ, quy trình chuẩn thường là:

1. Lấy CA certificate từ kênh phân phối chính thức của đội bảo mật hoặc PKI.
2. Xác minh fingerprint hoặc chữ ký theo quy trình tổ chức.
3. Cài CA vào trust store của hệ điều hành hoặc container image dùng cho runner.
4. Khởi động lại tiến trình cần thiết nếu runtime cache trust store.
5. Kiểm tra lại kết nối TLS tới endpoint.
6. Quản lý vòng đời CA: gia hạn, thay thế, thu hồi và cập nhật image runner.

Một số runtime hoặc SDK dùng trust store riêng. Ví dụ, ứng dụng Java có thể dùng Java truststore; container có thể cần cài CA vào image; một số thư viện Python có thể dùng CA bundle riêng. Biến SSL_CERT_FILE hoặc REQUESTS_CA_BUNDLE chỉ có tác dụng với những thư viện hỗ trợ chúng, không phải cấu hình toàn cục cho mọi công cụ. Cần xác minh runtime thực tế mà Terraform/provider hoặc script đang sử dụng.

## 6. Mutual TLS và chứng chỉ phía client

Trong một số môi trường, máy chủ yêu cầu client trình chứng chỉ để xác thực. Cơ chế này gọi là mutual TLS (mTLS). Khi đó, runner cần có:

- Client certificate được cấp cho đúng workload hoặc danh tính.
- Private key tương ứng.
- CA chain để xác minh máy chủ và/hoặc client theo cấu hình.
- Cấu hình để ứng dụng sử dụng certificate/key khi kết nối.
- Quy trình bảo vệ, luân chuyển và thu hồi khóa.

Private key không được commit vào Git hoặc đưa vào image dùng chung. Nên lấy key từ secrets manager, secure file store hoặc cơ chế workload identity được tổ chức phê duyệt. Giới hạn quyền đọc key theo job và xóa file tạm an toàn sau khi sử dụng.

mTLS không thay thế authorization. Chứng chỉ có thể xác minh danh tính client, nhưng API vẫn cần kiểm tra danh tính đó được phép thao tác trên tài nguyên nào.

## 7. Kết nối tới các loại endpoint trong quy trình IaC

### Cloud provider API

Terraform provider thường gọi API của nhà cung cấp qua HTTPS. Runner cần phân giải hostname API, có egress route hoặc proxy phù hợp, tin cậy chứng chỉ và có credential hợp lệ. Với private API endpoint, runner cần chạy trong mạng hoặc kết nối riêng có thể định tuyến tới endpoint đó.

### Backend state và locking

Backend từ xa cần được truy cập ngay trong quá trình khởi tạo hoặc chạy Terraform. Ví dụ, backend object storage có thể cần quyền đọc/ghi bucket, còn cơ chế locking có thể dùng dịch vụ bổ trợ hoặc tính năng locking của backend. Một runner có thể gọi được cloud API nhưng vẫn không khởi tạo được vì backend state không truy cập được.

State chứa thông tin quan trọng và đôi khi có giá trị nhạy cảm. Kết nối tới backend phải dùng TLS, quyền tối thiểu, mã hóa lưu trữ và cơ chế khóa phù hợp. Không chuyển state qua kênh không bảo mật để khắc phục lỗi kết nối.

### Registry và nguồn module/provider

Lệnh terraform init có thể tải provider và module từ registry hoặc nguồn Git. Runner cần truy cập các hostname cần thiết, trust chain hợp lệ và quyền đọc repository riêng tư nếu có. Môi trường egress hạn chế có thể dùng provider mirror hoặc private registry đã được tổ chức cấu hình.

Nếu provider đã có trong cache trên máy cá nhân nhưng runner sạch trong CI không có cache, pipeline có thể thất bại khi tải dependency. Cần kiểm tra khả năng truy cập registry trong môi trường CI thực tế.

### Máy chủ Linux và Windows

Ansible hoặc công cụ quản lý cấu hình cần đường kết nối tới máy đích. Linux thường dùng SSH; Windows có thể dùng WinRM. Kiểm tra DNS, route, firewall, port, host key hoặc chứng chỉ WinRM và quyền tài khoản. Nếu runner nằm ngoài mạng riêng, có thể cần self-hosted runner trong subnet phù hợp, VPN hoặc bastion theo thiết kế bảo mật.

### Kubernetes API

Runner cần phân giải endpoint cluster, có tuyến mạng tới control plane và tin cậy chứng chỉ của API server. Sau khi kết nối TLS, công cụ còn cần kubeconfig hoặc workload identity phù hợp và RBAC cho thao tác được yêu cầu. Nếu cluster private, runner cần đặt trong mạng có thể truy cập endpoint hoặc dùng kết nối riêng được phê duyệt.

## 8. Kiểm tra kết nối theo từng lớp

Khi một lệnh IaC thất bại, kiểm tra từ lớp thấp lên lớp cao để khoanh vùng nguyên nhân. Thực hiện từ chính runner, container hoặc execution agent đang chạy công việc.

### Bước 1: Kiểm tra DNS

~~~powershell
Resolve-DnsName api.example.internal
~~~

Hoặc trên Linux:

~~~bash
dig api.example.internal
~~~

Nếu DNS thất bại, kiểm tra resolver, zone, forwarding, suffix và kết quả A/AAAA.

### Bước 2: Kiểm tra TCP tới endpoint

Trên Windows:

~~~powershell
Test-NetConnection api.example.internal -Port 443
~~~

Trên Linux có thể dùng:

~~~bash
nc -vz api.example.internal 443
~~~

Kết quả TCP thành công chỉ xác nhận có thể thiết lập kết nối tới cổng; chưa chứng minh TLS, xác thực hay quyền API hoạt động.

### Bước 3: Kiểm tra HTTPS và proxy

~~~bash
curl -v --connect-timeout 10 https://api.example.internal/
~~~

Quan sát hostname được phân giải, địa chỉ đích, proxy được sử dụng, kết quả CONNECT và mã lỗi TLS. Endpoint API có thể trả HTTP 401 hoặc 403 nếu yêu cầu thiếu credential; điều đó vẫn cho thấy DNS, TCP và TLS đã đi đủ xa để nhận phản hồi HTTP.

Không đưa token, mật khẩu hoặc header Authorization vào lệnh có thể bị ghi lại trong lịch sử shell hoặc log CI. Khi cần xác thực, sử dụng cơ chế secret injection của runner.

### Bước 4: Kiểm tra chuỗi chứng chỉ

~~~bash
openssl s_client \
  -connect api.example.internal:443 \
  -servername api.example.internal \
  -showcerts
~~~

Kiểm tra subject/SAN, issuer, thời hạn và chuỗi intermediate. Tham số servername giúp gửi SNI đúng hostname khi endpoint dùng nhiều chứng chỉ trên cùng địa chỉ IP.

### Bước 5: Kiểm tra công cụ ở đúng execution context

Chạy lệnh init hoặc lệnh kiểm tra tương ứng trong đúng job:

~~~bash
terraform init
terraform plan
~~~

Nếu DNS, TCP và TLS đều hoạt động nhưng Terraform trả lỗi, kiểm tra tiếp credential, quyền IAM/RBAC, endpoint tùy chỉnh, cấu hình backend, provider version và policy của nền tảng. Không suy luận rằng mọi lỗi kết nối đều là lỗi xác thực hoặc ngược lại.

## 9. Tổ chức môi trường thực thi nhất quán

Cùng một mã IaC có thể chạy ở máy cá nhân, hosted runner, self-hosted runner, container hoặc remote execution agent. Mỗi môi trường có DNS, route, proxy, trust store và quyền truy cập khác nhau. Vì vậy, không nên chỉ kiểm tra trên laptop rồi kết luận pipeline production sẽ kết nối được.

Một môi trường thực thi chuẩn nên xác định:

- **Execution location:** runner chạy ở đâu, trong subnet nào, container image nào hoặc remote agent nào.
- **Network path:** endpoint cần truy cập, route, firewall, VPN, private endpoint và proxy.
- **DNS behavior:** resolver, private zone, forwarding, search domain và cách xử lý IPv4/IPv6.
- **Trust configuration:** CA bundle, trust store, chứng chỉ client và lịch luân chuyển.
- **Identity:** workload identity, credential tạm thời, quyền provider, backend và target.
- **Dependency access:** registry, Git, artifact store, provider mirror và cache.
- **Observability:** log kết nối, thời gian DNS/TCP/TLS, lỗi HTTP và dấu vết audit mà không lộ bí mật.

Với runner container, cần đưa cấu hình CA, proxy và DNS vào đúng container hoặc image. Cấu hình trên máy host không tự động được kế thừa đầy đủ. Nếu container dùng network namespace riêng, route và DNS có thể khác máy host.

Trong CI/CD, có thể tạo một bước preflight read-only để kiểm tra DNS, TCP, TLS và khả năng truy cập các endpoint bắt buộc trước khi chạy plan/apply. Bước này nên dùng cùng image và network context với job IaC. Kết quả có thể ghi rõ endpoint nào đạt, endpoint nào thất bại và lớp nào cần kiểm tra tiếp.

## 10. Bảo mật khi mở kết nối

Kết nối được không có nghĩa là nên mở rộng quyền truy cập không giới hạn. Mỗi đường mạng cần có mục đích và phạm vi rõ ràng.

- Chỉ cho phép runner truy cập hostname, subnet và port cần thiết.
- Ưu tiên private endpoint hoặc kết nối riêng cho API và máy chủ nhạy cảm khi kiến trúc hỗ trợ.
- Dùng proxy hoặc egress gateway có kiểm soát khi tổ chức yêu cầu tập trung lưu lượng outbound.
- Dùng TLS với xác minh hostname và CA chain đầy đủ.
- Không tắt certificate validation hoặc dùng chế độ bỏ qua lỗi TLS trong môi trường thật.
- Không lưu proxy password, client private key hoặc API token trong repository, image hay log.
- Dùng credential ngắn hạn hoặc workload identity nếu nền tảng hỗ trợ.
- Cấp quyền riêng cho plan/read và apply/write khi phù hợp.
- Ghi audit log cho thay đổi firewall, route, DNS, CA và proxy.
- Theo dõi thời hạn chứng chỉ và kiểm tra quy trình gia hạn trước khi chứng chỉ hết hạn.

Nếu proxy thực hiện TLS inspection, việc tin cậy CA của proxy phải là quyết định có kiểm soát của tổ chức. Không cài một CA không rõ nguồn gốc vào trust store chỉ để bỏ qua lỗi kết nối.

## 11. Những lỗi thường gặp

**Kiểm tra kết nối trên máy cá nhân nhưng không kiểm tra runner CI.** Máy cá nhân có VPN, DNS nội bộ và CA đã cài, còn runner hosted không có những điều kiện đó. Hãy kiểm tra từ đúng môi trường thực thi.

**Mở cổng nhưng quên route hoặc DNS.** Firewall cho phép không tạo ra tuyến mạng và không giúp hostname tự phân giải. Kiểm tra lần lượt DNS, route, firewall và TCP.

**Cấu hình proxy trên host nhưng job không nhận được.** Container hoặc runner process có môi trường riêng. Xác minh biến proxy trong đúng execution context, đồng thời không in giá trị chứa credential ra log.

**Bỏ qua NO_PROXY cho endpoint nội bộ.** Yêu cầu tới private API hoặc metadata service có thể bị gửi qua proxy không thể định tuyến tới địa chỉ đó. Chỉ thêm ngoại lệ cần thiết và xác minh cách công cụ xử lý domain suffix/CIDR.

**Dùng IP thay hostname để né DNS.** TLS có thể cần SNI và SAN theo hostname; dịch vụ còn có thể dùng load balancer hoặc nhiều địa chỉ IP. Sửa DNS hoặc route đúng cách thay vì cố định IP không được hỗ trợ.

**Tắt kiểm tra chứng chỉ.** Bỏ qua xác minh TLS che giấu lỗi CA, hostname hoặc proxy inspection và làm suy yếu bảo mật. Hãy cài đúng CA, sửa hostname hoặc cấu hình chain.

**Nhầm lỗi TLS với lỗi credential.** Lỗi certificate xảy ra trước khi API kiểm tra quyền. Ngược lại, phản hồi HTTP 401/403 thường cho thấy kết nối đã tới dịch vụ nhưng danh tính hoặc quyền chưa phù hợp.

**Chỉ kiểm tra cloud API mà quên backend và registry.** Terraform có thể gọi được provider API nhưng vẫn thất bại ở terraform init vì không truy cập được state backend, Git hoặc provider registry. Hãy lập danh sách endpoint theo từng giai đoạn.

**Đưa private key hoặc proxy password vào log.** Log chẩn đoán có thể được lưu lâu và nhiều người đọc. Che dữ liệu nhạy cảm, dùng secret injection và giới hạn quyền truy cập log.

## 12. Ghi nhớ

Để IaC truy cập được hệ thống đích, runner cần có đường mạng phù hợp, DNS phân giải đúng, proxy được cấu hình chính xác và TLS trust được thiết lập đầy đủ. Sau khi các lớp này hoạt động, hệ thống đích mới có thể xác thực danh tính và kiểm tra quyền thao tác.

Hãy lập danh sách endpoint cho provider API, state backend, registry, Git, secrets manager và máy chủ/cluster đích. Kiểm tra từ đúng runner hoặc container theo thứ tự DNS, TCP, proxy, TLS rồi đến authentication và authorization. Giữ kết nối ở phạm vi tối thiểu, bảo vệ CA và private key, đồng thời đưa các kiểm tra preflight vào CI/CD để phát hiện sớm khác biệt giữa môi trường phát triển và môi trường thực thi thật.
