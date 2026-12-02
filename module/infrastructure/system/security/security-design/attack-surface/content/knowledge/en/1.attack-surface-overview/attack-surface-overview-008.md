# Attack surface bên trong

Một hệ thống có thể được bảo vệ tốt ở cổng Internet nhưng vẫn có nhiều điểm truy cập bên trong: API giữa các dịch vụ, giao diện quản trị, máy chủ vận hành, danh tính workload, hệ thống CI/CD, kho secrets, mạng quản trị, cơ sở dữ liệu và các công cụ hỗ trợ. Khi một tài khoản, thiết bị hoặc workload nội bộ bị xâm nhập, những điểm này có thể trở thành đường đi để mở rộng quyền, di chuyển ngang, truy cập dữ liệu hoặc làm gián đoạn hệ thống.

**Attack surface bên trong (internal attack surface)** là tập hợp tài sản, giao diện, dịch vụ, danh tính, giao thức, cấu hình và đường truy cập có thể bị tác động từ các vùng mạng hoặc ngữ cảnh truy cập bên trong tổ chức. Phạm vi bao gồm cả thành phần không công khai trên Internet nhưng có thể truy cập từ VPN, mạng văn phòng, mạng quản trị, cloud VPC/VNet, Kubernetes cluster, service mesh hoặc một workload đã được xác thực.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, việc đánh giá attack surface bên trong giúp xác định những gì có thể bị truy cập sau khi một ranh giới ban đầu bị vượt qua. Mục tiêu là lập bản đồ tài sản và luồng east-west, xác định ranh giới tin cậy, tìm quyền truy cập dư thừa, giới hạn khả năng di chuyển ngang, ưu tiên gia cố và theo dõi thay đổi trong môi trường nội bộ.

## 1. Internal attack surface là gì?

Attack surface bên trong không đồng nghĩa với “mạng riêng” hay “tài nguyên có địa chỉ IP private”. Nó mô tả các điểm mà một tác nhân có thể tương tác với hệ thống trong bối cảnh nội bộ, bao gồm:

- Dịch vụ ứng dụng chỉ nhận kết nối từ mạng nội bộ.
- API giữa microservice hoặc giữa các hệ thống nghiệp vụ.
- Giao diện quản trị, bastion, jump host và hệ thống vận hành.
- Directory, identity provider, DNS, DHCP, PKI và dịch vụ hạ tầng dùng chung.
- Cơ sở dữ liệu, message broker, cache, object storage và hệ thống backup.
- Control plane của cloud, container platform, Kubernetes và service mesh.
- CI/CD runner, artifact registry, source control và hệ thống ký phát hành.
- Service account, workload identity, secret store và chứng thư máy-máy.
- Công cụ giám sát, logging, EDR, vulnerability management và cấu hình bảo mật.
- Kết nối VPN, peering, private link, kết nối đối tác và mạng chi nhánh.

Một dịch vụ không có địa chỉ public vẫn có thể bị tác động bởi người dùng VPN, thiết bị bị xâm nhập, workload khác trong cùng mạng, tài khoản kỹ thuật có quyền rộng hoặc một dịch vụ trung gian được phép gọi nó.

### Phân biệt external và internal attack surface

| Khía cạnh | External attack surface | Internal attack surface |
|---|---|---|
| Điểm xuất phát | Internet hoặc mạng bên ngoài | Mạng tổ chức, workload, VPN, cloud network hoặc tài khoản nội bộ |
| Tài sản thường gặp | Website, public API, DNS, VPN gateway, email gateway | Internal API, admin console, database, directory, CI/CD, management plane |
| Danh tính | Người dùng Internet, khách hàng, đối tác | Nhân viên, quản trị viên, service account, workload, vendor |
| Ranh giới chính | Perimeter, public edge, gateway | Segmentation, identity boundary, workload boundary, management plane |
| Rủi ro nổi bật | Truy cập ban đầu, khai thác dịch vụ công khai | Di chuyển ngang, leo thang quyền, lạm dụng tin cậy nội bộ |
| Bằng chứng | DNS, chứng thư, scan public, gateway log | CMDB/cloud inventory, IAM, flow log, service catalog, audit log |

Hai phạm vi liên kết với nhau. Một điểm vào công khai có thể dẫn tới dịch vụ nội bộ; một tài khoản nội bộ bị lộ có thể mở ra nhiều giao diện quản trị. Vì vậy, cần theo dõi đường đi xuyên qua ranh giới thay vì đánh giá từng mạng riêng biệt.

## 2. Vì sao môi trường nội bộ vẫn có rủi ro?

Mạng nội bộ thường được xây dựng để các thành phần giao tiếp nhanh và thuận tiện. Theo thời gian, quyền truy cập có thể mở rộng do dự án mới, tích hợp tạm thời, migration hoặc thay đổi nhân sự. Khi một điểm trong mạng bị xâm nhập, mức tin cậy rộng có thể giúp tác nhân tiếp cận thêm tài sản.

Các nguyên nhân thường gặp:

- **Implicit trust:** cho phép kết nối chỉ vì nguồn nằm trong subnet hoặc VPN.
- **Flat network:** nhiều hệ thống quan trọng cùng nằm trong vùng mạng có thể giao tiếp rộng.
- **Excessive privilege:** tài khoản người dùng hoặc workload có quyền lớn hơn nhiệm vụ.
- **Shared credentials:** nhiều máy hoặc dịch vụ dùng chung một tài khoản kỹ thuật.
- **Unmanaged interfaces:** cổng quản trị, debug endpoint hoặc service cũ chưa được kiểm kê.
- **Weak east-west controls:** lưu lượng giữa các máy chủ không được phân đoạn hoặc giám sát đầy đủ.
- **Stale access:** quyền của nhân viên, nhà thầu hoặc workload cũ chưa được thu hồi.
- **Shadow services:** dịch vụ thử nghiệm, máy ảo tạm hoặc ứng dụng tự triển khai tồn tại ngoài catalog.
- **Control-plane exposure:** giao diện quản trị cloud, cluster hoặc backup có thể truy cập từ vùng rộng.
- **Dependency trust:** dịch vụ nội bộ tin dữ liệu, header hoặc danh tính do dịch vụ khác chuyển tiếp mà không xác minh.

Không phải mọi kết nối nội bộ đều nguy hiểm. Vấn đề là kết nối, quyền và luồng dữ liệu có được xác định theo mục đích, giới hạn theo nhu cầu và giám sát bằng bằng chứng hay không.

## 3. Xác định phạm vi và góc nhìn của tác nhân

Internal attack surface thay đổi theo vị trí và danh tính của tác nhân. Một người dùng văn phòng, máy trạm quản trị, workload trong production, tài khoản vendor và tài khoản cloud administrator có thể nhìn thấy những tập tài sản khác nhau.

Khi bắt đầu đánh giá, hãy xác định:

- **Nguồn truy cập:** mạng văn phòng, VPN, bastion, cloud subnet, cluster, endpoint hoặc kết nối đối tác.
- **Danh tính:** user, group, service account, workload identity, service principal hoặc vendor identity.
- **Thiết bị/workload:** thiết bị được quản lý, máy chủ, container, runner hoặc thiết bị bên ngoài.
- **Quyền hiện tại:** role, group membership, network policy, security group và resource permission.
- **Mục tiêu:** tài sản, dữ liệu hoặc chức năng cần bảo vệ.
- **Phạm vi thời gian:** trạng thái hiện tại, cửa sổ thay đổi hoặc môi trường cụ thể.
- **Điều kiện kiểm thử:** hệ thống được phép quan sát, mức tải và giới hạn tác động.

### Các góc nhìn nên mô hình hóa

| Góc nhìn | Câu hỏi |
|---|---|
| Nhân viên thông thường | Có thể truy cập ứng dụng, file share, máy in, portal và API nào? |
| Quản trị viên | Có thể quản lý directory, endpoint, cloud, network và backup nào? |
| Workload bị xâm nhập | Identity của workload có thể gọi service, đọc secret hoặc truy cập storage nào? |
| CI/CD runner | Runner có thể lấy source, secret, artifact và triển khai tới môi trường nào? |
| Vendor/đối tác | Kết nối bên ngoài được giới hạn vào tài sản và thời gian nào? |
| Tài khoản khẩn cấp | Có thể truy cập control plane nào và quy trình giám sát ra sao? |

Không giả định rằng một tác nhân có thể truy cập mọi thứ chỉ vì họ “ở trong mạng”. Hãy dùng policy, route, firewall, IAM và bằng chứng kết nối để xác định quyền thực tế.

## 4. Các vùng và tài sản nội bộ thường gặp

### 4.1. Mạng người dùng và văn phòng

Bao gồm máy trạm, Wi-Fi doanh nghiệp, máy in, file share, ứng dụng nội bộ, DNS và các dịch vụ hỗ trợ. Các điểm cần kiểm tra là phân đoạn giữa thiết bị người dùng và máy chủ, quyền truy cập file share, giao thức quản trị từ xa và khả năng kết nối tới vùng nhạy cảm.

### 4.2. Mạng máy chủ và ứng dụng

Gồm web tier nội bộ, application server, API, worker, message broker, cache và database. Cần lập bản đồ giao tiếp east-west, xác định service nào được phép gọi service nào và danh tính nào được sử dụng.

### 4.3. Vùng quản trị và vận hành

Gồm bastion, privileged access workstation, hệ thống quản lý endpoint, hypervisor, network management, backup console, logging và monitoring. Đây là vùng có tác động lớn vì có thể quản lý hoặc quan sát nhiều tài sản khác.

### 4.4. Cloud và container platform

Gồm VPC/VNet, subnet, private endpoint, load balancer nội bộ, Kubernetes API, control plane, node, pod, service mesh và cloud management API. Cần kiểm tra cả network policy và IAM; một workload có thể không có đường mạng trực tiếp nhưng vẫn có thể gọi control plane qua API được cấp quyền.

### 4.5. Danh tính và dịch vụ nền tảng

Gồm Active Directory hoặc directory service, SSO, MFA, federation, PKI, DNS, DHCP, NTP, secrets manager và certificate authority. Những dịch vụ này thường là điểm phụ thuộc chung của nhiều hệ thống nên cần ưu tiên bảo vệ.

### 4.6. Chuỗi cung ứng và triển khai

Gồm source control, build runner, package registry, artifact repository, container registry, signing service, deployment controller và release management. Quyền trong các hệ thống này có thể ảnh hưởng trực tiếp đến mã chạy trong production.

## 5. Lập bản đồ luồng east-west

East-west traffic là lưu lượng giữa các hệ thống hoặc workload bên trong môi trường. Nó khác với north-south traffic đi giữa môi trường nội bộ và bên ngoài.

Ví dụ:

- Web service gọi application API.
- Application service truy cập database.
- Worker nhận message từ broker và ghi object storage.
- Kubernetes workload gọi internal DNS, secrets service và cloud API.
- CI/CD runner tải artifact rồi triển khai tới cluster.
- Monitoring agent gửi log và metric tới nền tảng tập trung.

### Sơ đồ luồng nội bộ minh họa

~~~~mermaid
flowchart LR
    U["Thiết bị người dùng"] --> A["Internal application"]
    A --> B["API / service layer"]
    B --> D["Database"]
    B --> Q["Message broker"]
    Q --> W["Worker"]
    W --> O["Object storage"]
    P["Admin workstation"] --> J["Bastion / management plane"]
    J --> I["IAM / directory"]
    J --> C["Cloud / cluster control plane"]
    C --> B
    M["Monitoring / logging"] <-- A
    M <-- B
    M <-- W
    classDef user fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef platform fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U,P user
    class A,B,D,Q,W,O,J,I,C,M platform
~~~~

Đây là sơ đồ khái niệm, không phải cấu trúc của một hệ thống cụ thể. Khi áp dụng, hãy thay bằng service, subnet, identity và dependency đã xác minh; ghi cả kết nối được phép, kết nối quan sát được và kết nối bị chặn.

### Với mỗi luồng, ghi nhận

- Source và destination asset.
- Source identity và destination identity.
- Protocol, port, API operation hoặc message topic.
- Hướng kết nối và thành phần trung gian.
- Network zone và trust boundary được vượt qua.
- Loại dữ liệu và mức phân loại.
- Authentication, authorization và encryption.
- Mục đích nghiệp vụ và owner hai phía.
- Log/flow record dùng để xác minh.

Một sơ đồ chỉ thể hiện đường mạng là chưa đủ. Cần thêm danh tính và quyền vì cùng một đường kết nối có thể cho phép các hành động khác nhau tùy token, role hoặc resource policy.

## 6. Ranh giới tin cậy bên trong

Trust boundary là điểm mà dữ liệu, danh tính hoặc quyền đi từ một miền tin cậy sang miền khác. Ranh giới có thể nằm giữa mạng văn phòng và server, giữa tenant, giữa namespace, giữa control plane và workload, hoặc giữa ứng dụng nội bộ và nhà cung cấp.

Ví dụ:

- Thiết bị người dùng sang mạng máy chủ.
- VPN vendor sang subnet hỗ trợ.
- Workload production sang secrets manager.
- Kubernetes namespace này sang namespace khác.
- Application service sang database.
- CI/CD runner sang deployment control plane.
- Cloud account dự án sang organization management account.
- Hệ thống logging sang nền tảng SIEM.

### Không đồng nhất network location với trust

Một request từ private IP không mặc nhiên đáng tin. Một workload nằm trong cùng VPC có thể bị xâm nhập; một tài khoản VPN có thể bị đánh cắp; một service account có thể bị sử dụng ngoài mục đích. Trust cần dựa trên danh tính đã xác minh, quyền tối thiểu, trạng thái thiết bị/workload và ngữ cảnh truy cập.

### Câu hỏi tại mỗi boundary

1. Danh tính nào được phép đi qua?
2. Có xác thực lẫn nhau giữa hai phía không?
3. Quyền được kiểm tra ở gateway hay ở dịch vụ đích?
4. Có giới hạn protocol, port, method hoặc operation không?
5. Dữ liệu nào được phép đi qua và có cần mã hóa không?
6. Có kiểm tra input và schema ở phía nhận không?
7. Có ghi nhận kết nối và hành động để điều tra không?
8. Khi một phía bị xâm nhập, đường nào có thể bị lạm dụng tiếp?

## 7. Internal service và API

API nội bộ thường được xây dựng với giả định caller thuộc cùng tổ chức hoặc cùng mạng. Giả định này có thể tạo ra quyền quá rộng hoặc thiếu xác thực ở service-to-service.

Các điểm cần rà soát:

- API có yêu cầu authentication giữa các service không?
- Service identity có riêng cho từng workload và môi trường không?
- Token có audience, scope, issuer và thời hạn phù hợp không?
- Authorization có kiểm tra resource, tenant và action ở phía đích không?
- API debug, health, metrics hoặc admin có bị mở cho mạng rộng không?
- Internal API có được ghi vào catalog và có owner không?
- Gateway và backend có cùng policy không?
- Có endpoint cũ hoặc phiên bản chưa được quản lý không?
- Request header, metadata và dữ liệu từ service upstream có được xác minh không?

### Service-to-service identity

Ưu tiên workload identity, mTLS hoặc token ngắn hạn phù hợp với nền tảng. Tránh chia sẻ một API key dài hạn cho nhiều service. Khi một workload bị xâm nhập, credential riêng giúp giới hạn phạm vi và hỗ trợ thu hồi chính xác hơn.

### API nội bộ vẫn cần authorization

Network policy chỉ quyết định kết nối có thể được thiết lập. Nó không chứng minh caller được phép đọc một hồ sơ, thay đổi trạng thái đơn hàng hoặc truy cập tenant cụ thể. Dịch vụ đích vẫn cần kiểm tra quyền trên chức năng, object và property.

## 8. Danh tính, quyền và đường leo thang

Internal attack surface gắn chặt với identity attack surface. Một người dùng hoặc workload có thể có quyền trực tiếp, quyền qua nhóm, quyền kế thừa hoặc khả năng tự cấp quyền mới.

Các điểm cần kiểm tra:

- Nhóm quản trị và nhóm lồng nhau.
- Quyền local administrator trên endpoint/server.
- Service account có quyền đọc secrets hoặc truy cập nhiều database.
- Cloud role có quyền gán role, sửa policy hoặc tạo credential.
- Kubernetes service account có quyền truy cập API server hoặc secrets.
- CI/CD identity có quyền sửa pipeline, artifact hoặc deployment.
- Tài khoản vendor có quyền rộng hoặc không có ngày hết hạn.
- Tài khoản không hoạt động nhưng vẫn có quyền.
- Quyền break-glass và quy trình sử dụng khẩn cấp.

### Xây dựng attack path

Attack path mô tả chuỗi điều kiện cho phép đi từ một điểm ban đầu tới tài sản quan trọng. Ví dụ khái niệm:

1. Một máy trạm người dùng bị xâm nhập.
2. Tài khoản người dùng có quyền đọc một file share chứa cấu hình.
3. Cấu hình để lộ credential của một service account.
4. Service account có quyền gọi internal API.
5. API cho phép đọc dữ liệu của một hệ thống nghiệp vụ.

Mỗi bước cần được xác minh bằng quyền, cấu hình và bằng chứng; không suy đoán rằng có thể truy cập chỉ vì hai tài sản cùng mạng.

## 9. Management plane và giao diện quản trị

Management plane có thể điều khiển nhiều tài sản hơn data plane. Ví dụ gồm cloud console/API, Kubernetes control plane, hypervisor manager, network controller, endpoint management, backup console và hệ thống quản lý danh tính.

Rủi ro tăng nếu:

- Giao diện quản trị truy cập được từ mạng người dùng hoặc Internet.
- Tài khoản quản trị dùng thường xuyên cho tác vụ không đặc quyền.
- MFA hoặc step-up authentication không được yêu cầu cho thao tác quan trọng.
- Một danh tính có quyền quản trị trên nhiều môi trường không liên quan.
- API quản trị không có rate limit hoặc audit.
- Backup, EDR hoặc logging admin có thể tắt kiểm soát mà không có cảnh báo.
- Tài khoản nhà cung cấp có quyền quản trị kéo dài.

Biện pháp:

- Đặt management plane trong vùng truy cập chuyên biệt.
- Dùng privileged access workstation, bastion hoặc PAM khi phù hợp.
- Tách danh tính quản trị và danh tính sử dụng hàng ngày.
- Cấp quyền JIT/JEA và giới hạn theo resource.
- Yêu cầu xác thực mạnh cho hành động nhạy cảm.
- Ghi audit event độc lập và cảnh báo khi policy bảo vệ bị thay đổi.
- Bảo đảm có quy trình khôi phục nếu hệ thống quản trị trung tâm gặp sự cố.

## 10. Hạ tầng dùng chung và điểm tập trung rủi ro

Một số dịch vụ nội bộ có vai trò nền tảng cho nhiều hệ thống. Khi chúng bị xâm nhập hoặc cấu hình sai, tác động có thể lan rộng.

| Dịch vụ dùng chung | Tác động tiềm tàng | Kiểm soát trọng tâm |
|---|---|---|
| Directory/identity provider | Tài khoản, nhóm, xác thực và federation | MFA, tiering, privileged access, audit |
| DNS | Định tuyến và phân giải tên dịch vụ | Zone access control, logging, change review |
| PKI/certificate authority | Cấp chứng thư và danh tính máy | Bảo vệ CA key, issuance policy, revocation |
| Secrets manager | Cung cấp credential cho workload | Identity-based access, scope, audit và rotation |
| Backup platform | Khôi phục hoặc xóa bản sao dữ liệu | Tách quyền, immutable backup, MFA và audit |
| Source control/CI/CD | Thay đổi mã và triển khai | Branch protection, runner isolation, secret scope |
| Artifact/container registry | Cung cấp package và image | Access control, signing, provenance và scanning |
| Logging/SIEM | Quan sát và điều tra | Tách quyền quản trị, bảo vệ retention và cảnh báo |
| Endpoint management/EDR | Quản lý thiết bị và biện pháp phòng thủ | Role separation, tamper protection và audit |
| Network controller | Thay đổi route, firewall và segmentation | Management isolation, approval và change log |

Ưu tiên các dịch vụ có quyền rộng, phụ thuộc lớn hoặc có thể làm suy giảm nhiều lớp kiểm soát cùng lúc. Cần có phương án dự phòng và khôi phục độc lập cho các thành phần nền tảng.

## 11. Network segmentation và giới hạn di chuyển ngang

Segmentation chia môi trường thành các vùng có policy giao tiếp khác nhau. Mục tiêu không chỉ là tổ chức subnet mà là giới hạn đường đi giữa các nhóm tài sản theo nhu cầu nghiệp vụ.

### Các cách phân đoạn

- **Network segmentation:** VLAN, subnet, route, firewall, security group và network ACL.
- **Microsegmentation:** policy ở mức workload, host hoặc identity.
- **Kubernetes segmentation:** namespace, NetworkPolicy, service account và service mesh policy.
- **Cloud segmentation:** VPC/VNet, subnet, security group, private endpoint và organization boundary.
- **Identity segmentation:** tách tài khoản quản trị, workload identity và tenant.
- **Data segmentation:** quyền truy cập theo database, schema, bucket, record và classification.

### Thiết kế theo luồng cần thiết

1. Xác định các service thực sự cần giao tiếp.
2. Ghi protocol, port, method hoặc operation cần thiết.
3. Xác định caller identity và destination resource.
4. Từ chối luồng không có mục đích hoặc owner.
5. Tách vùng người dùng, server, database, quản trị, backup và build/deploy.
6. Kiểm tra cả đường IPv4, IPv6, private endpoint và kết nối qua proxy.
7. Theo dõi flow log và policy hit để phát hiện luồng ngoài dự kiến.
8. Rà soát ngoại lệ định kỳ và sau thay đổi kiến trúc.

Không nên áp dụng segmentation chỉ dựa trên nhãn “internal” hoặc “trusted”. Một service có thể cần gọi database nhưng không cần truy cập management API; một runner có thể triển khai vào namespace cụ thể nhưng không cần quyền quản trị toàn cluster.

## 12. Cloud, container và service mesh

### Cloud network

Đánh giá VPC/VNet peering, transit gateway, route table, security group, network ACL, private endpoint và kết nối hybrid. Tìm đường kết nối chồng lấn hoặc quá rộng giữa các account/project. Xác minh tài nguyên nội bộ có bị expose qua load balancer, private link hoặc rule tạm thời không.

### Kubernetes

Kiểm kê cluster, namespace, node, service, ingress nội bộ, API server, service account, secret và controller. Kiểm tra quyền RBAC, NetworkPolicy, admission control và khả năng workload truy cập metadata hoặc control plane. Namespace không tự động là ranh giới bảo mật nếu network và identity policy không giới hạn.

### Service mesh

Service mesh có thể cung cấp mTLS, service identity và policy giữa workload. Cần xác minh enforcement thực sự được bật trên các workload, identity mapping đúng và policy không có rule mặc định cho phép quá rộng. mTLS mã hóa và xác thực peer ở lớp kết nối nhưng không thay thế authorization ở API.

### Workload identity

Mỗi workload nên có identity riêng, quyền ngắn hạn và scope tối thiểu. Tránh mount một credential quản trị dùng chung vào nhiều pod hoặc container. Khi workload bị xóa, thu hồi binding và credential tương ứng.

## 13. CI/CD và đường từ mã nguồn tới production

CI/CD là một phần của internal attack surface vì runner, pipeline và deployment controller thường có quyền truy cập source, secrets, registry và môi trường production.

Các điểm cần kiểm kê:

- Repository, branch protection và quyền merge.
- Build runner, executor, image và quyền truy cập host.
- Secret được cấp cho pipeline và phạm vi của từng job.
- Artifact registry, container registry và package mirror.
- Signing key, provenance và quy trình xác minh artifact.
- Deployment identity, cluster role và cloud permission.
- Approval gate, change record và rollback.
- Webhook trigger và tích hợp bên ngoài.

Biện pháp:

- Tách build identity và deploy identity.
- Dùng runner ephemeral hoặc cô lập theo mức tin cậy.
- Không cấp secret production cho job build không cần.
- Giới hạn pipeline có thể deploy tới môi trường và resource nào.
- Bảo vệ branch, workflow file và artifact.
- Xác minh nguồn gốc và chữ ký artifact trước khi triển khai.
- Ghi audit cho thay đổi pipeline, secret và deployment.

## 14. Remote access, VPN và nhà cung cấp

VPN thường đưa người dùng hoặc thiết bị vào một vùng mạng nội bộ. Nếu policy cấp quyền quá rộng, một credential bị lộ có thể tạo đường truy cập tới nhiều hệ thống.

Đánh giá:

- VPN profile và nhóm được phép sử dụng.
- MFA, posture check và trạng thái thiết bị.
- Split tunnel, route và DNS được cấp.
- Quyền truy cập theo user, role và ứng dụng.
- Bastion hoặc jump host cho thao tác quản trị.
- Session timeout, thiết bị được phép và logging.
- Quyền của vendor, thời hạn, người bảo trợ nội bộ và quy trình chấm dứt.
- Khả năng truy cập trực tiếp từ VPN tới database hoặc management plane.

Ưu tiên application-level access hoặc ZTNA khi phù hợp với kiến trúc. Dù dùng VPN hay ZTNA, mỗi dịch vụ vẫn cần xác thực, phân quyền và kiểm tra ngữ cảnh; kết nối vào mạng không đồng nghĩa với quyền truy cập mọi tài nguyên.

## 15. Discovery và kiểm kê nội bộ

Inventory cần kết hợp nguồn cấu hình, nguồn danh tính và bằng chứng hoạt động. Không một nguồn đơn lẻ nào phản ánh đầy đủ trạng thái.

### Nguồn dữ liệu

- CMDB và service catalog.
- Cloud asset inventory và network configuration.
- Directory, IAM, SSO và PAM.
- DNS, DHCP, IPAM và certificate inventory.
- Firewall, router, load balancer và flow logs.
- Kubernetes API, cluster inventory và service mesh.
- EDR, endpoint management và vulnerability management.
- CI/CD, source control, artifact registry và deployment logs.
- Database, message broker, storage và backup catalog.
- Application logs, tracing và service dependency map.

### Đối chiếu ba góc nhìn

| Góc nhìn | Cho biết | Giới hạn |
|---|---|---|
| Declared/configured | Tài sản và luồng được khai báo trong cấu hình | Có thể có cấu hình cũ hoặc không còn hoạt động |
| Observed/runtime | Tài sản và kết nối thực tế được quan sát | Có thể bỏ sót luồng ít xảy ra hoặc bị chặn |
| Authorized/identity | Danh tính có quyền truy cập tài sản và hành động nào | Không chứng minh đường mạng hoặc service đang hoạt động |

Kết hợp cả ba để tìm sai lệch: luồng được cấu hình nhưng không dùng, kết nối thực tế chưa có trong catalog, quyền tồn tại nhưng không còn owner hoặc tài sản hoạt động nhưng chưa được quản lý.

## 16. Controlled discovery và xác minh

Khám phá nội bộ cần có phạm vi, nguồn, thời gian và mức tác động rõ ràng. Việc một hệ thống nằm trong mạng nội bộ không có nghĩa là mọi phép kiểm tra đều được phép.

Quy trình đề xuất:

1. Xác nhận network range, account, subscription, cluster, tenant và ứng dụng thuộc phạm vi.
2. Xác định nguồn discovery và danh tính dùng để quan sát.
3. Ưu tiên đọc cấu hình, inventory, flow log và service catalog.
4. Đối chiếu DNS, IPAM, route, firewall và asset owner.
5. Xác minh service endpoint bằng phương pháp ít tác động được phê duyệt.
6. Đối chiếu service-to-service identity và quyền IAM.
7. Kiểm tra các luồng east-west có mục đích và có log.
8. Xác định đường truy cập tới management plane, secrets và backup.
9. Ghi lại kết quả, thời điểm, nguồn và độ tin cậy.
10. Chuyển phát hiện cho owner và theo dõi khắc phục.

Với kiểm thử chủ động, dùng tài khoản thử, workload thử và cửa sổ đã thống nhất. Tránh quét rộng hoặc tạo tải cao trên hệ thống sản xuất nếu chưa có phê duyệt riêng. Không thử vượt quyền trên dữ liệu thật; có thể xác minh policy bằng cấu hình, test harness hoặc tài nguyên giả lập.

## 17. Internal attack path và cách ưu tiên

Không phải mọi tài sản nội bộ đều có mức rủi ro giống nhau. Ưu tiên dựa trên khả năng tiếp cận, mức quyền, độ nhạy cảm dữ liệu, tác động nghiệp vụ và số đường có thể dẫn tới tài sản đó.

### Các yếu tố đánh giá

- **Reachability:** tài sản có thể được tiếp cận từ những vùng hoặc identity nào?
- **Privilege:** caller có thể đọc, sửa, xóa, cấp quyền hoặc thay đổi policy không?
- **Exposure:** có giao diện quản trị, debug hoặc giao thức cũ không?
- **Dependency:** bao nhiêu service hoặc hệ thống phụ thuộc vào tài sản?
- **Data sensitivity:** tài sản lưu hoặc xử lý dữ liệu gì?
- **Control strength:** authentication, segmentation, encryption và monitoring có hiệu lực không?
- **Path length:** có bao nhiêu bước từ một điểm khởi đầu thực tế tới tài sản trọng yếu?
- **Recovery:** backup, rollback và khả năng khôi phục có độc lập không?

### Ví dụ xếp ưu tiên

| Phát hiện | Tác động tiềm tàng | Ưu tiên xử lý |
|---|---|---|
| Workload identity có quyền Owner trên toàn cloud project | Một workload bị xâm nhập có thể thay đổi nhiều tài nguyên | Cao |
| Internal admin console truy cập từ mạng người dùng | Mở rộng đường tiếp cận tới control plane | Cao |
| CI runner dùng chung secret production | Mã hoặc job không tin cậy có thể lấy credential | Cao |
| File share cũ không có owner nhưng chứa dữ liệu nhạy cảm | Truy cập và lưu giữ ngoài kiểm soát | Trung bình đến cao tùy dữ liệu |
| Service test không còn hoạt động nhưng vẫn có route | Điểm truy cập dư thừa và khó quản lý | Theo mức tiếp cận và quyền |
| Flow giữa hai service đã được xác minh và có scope hẹp | Rủi ro được giới hạn theo thiết kế | Theo dõi và rà soát định kỳ |

Một attack path cần có bằng chứng cho từng cạnh: quyền, route, dependency hoặc policy. Không gán mức nghiêm trọng cao chỉ vì một chuỗi có vẻ khả thi trên sơ đồ.

## 18. Biện pháp giảm thiểu theo lớp

| Lớp | Biện pháp chính |
|---|---|
| Asset management | Inventory, owner, classification, lifecycle và discovery định kỳ |
| Network | Segmentation, deny-by-default, egress control và flow monitoring |
| Identity | Unique identity, MFA, JIT, least privilege và credential rotation |
| Application/API | Authentication, object-level authorization, schema validation và rate limit |
| Workload | Hardened image, patching, runtime isolation và workload identity |
| Data | Classification, encryption, access policy, backup isolation và retention |
| Management plane | Admin network, bastion/PAM, step-up auth và audit |
| CI/CD | Runner isolation, secret scoping, signed artifacts và deployment approval |
| Monitoring | Centralized logs, flow logs, EDR, alert và incident response |
| Governance | Owner, exception expiry, change review và periodic access review |

### Zero Trust như nguyên tắc thiết kế

Zero Trust không có nghĩa là bỏ qua mạng hoặc không tin bất kỳ ai. Nó yêu cầu xác minh rõ danh tính, thiết bị, workload, ngữ cảnh và quyền cho từng truy cập; đồng thời giới hạn phạm vi và giả định rằng một thành phần có thể bị xâm nhập.

Các nguyên tắc thực hành:

- Không cấp trust chỉ dựa vào vị trí mạng.
- Xác thực và phân quyền gần tài nguyên cần bảo vệ.
- Cấp quyền tối thiểu và theo thời gian cần thiết.
- Tách các vùng có mức rủi ro khác nhau.
- Ghi nhận và đánh giá liên tục tín hiệu truy cập.
- Giảm blast radius khi một danh tính hoặc workload bị xâm nhập.

## 19. Quản lý ngoại lệ và thay đổi nội bộ

Luồng nội bộ thường được mở vì một dự án, migration hoặc hỗ trợ sự cố. Nếu không có thời hạn, ngoại lệ tạm thời có thể trở thành đường truy cập lâu dài.

Mỗi ngoại lệ nên có:

- Owner nghiệp vụ và owner kỹ thuật.
- Nguồn, đích, protocol/port hoặc API operation.
- Danh tính và phạm vi quyền.
- Lý do và thời hạn cần thiết.
- Biện pháp bù trừ và cách giám sát.
- Người phê duyệt và change/ticket ID.
- Ngày rà soát và tiêu chí thu hồi.

Khi thay đổi subnet, route, peering, IAM, cluster, service account, pipeline hoặc service endpoint, cập nhật inventory và đánh giá attack path liên quan. Không chỉ cập nhật sơ đồ; cần xác minh policy thực tế và owner.

## 20. Ví dụ áp dụng: đánh giá đường truy cập tới database nội bộ

Một hệ thống quản lý đơn hàng có web tier, API service, worker và database trong cloud VPC. Ban đầu, nhóm cho phép toàn bộ subnet ứng dụng kết nối tới database vì các workload cùng thuộc một môi trường.

Khi lập bản đồ nội bộ, nhóm xác định:

| Nguồn | Đích | Lý do hiện tại | Đánh giá |
|---|---|---|---|
| Web tier | API service | Request nghiệp vụ | Cần thiết, giới hạn port và service identity |
| API service | Database | Đọc/ghi đơn hàng | Cần thiết, scope database/schema rõ |
| Worker | Database | Đọc trạng thái job | Chỉ cần một số bảng và thao tác |
| CI runner | Database | Dùng trong một số lần kiểm tra | Không cần truy cập production trực tiếp |
| Admin workstation | Database | Bảo trì có kiểm soát | Chỉ qua bastion/PAM và cửa sổ được duyệt |
| Monitoring | Database | Thu thập metric | Chỉ quyền đọc metric, không dùng tài khoản DBA |

Nhóm thu hẹp security group theo nguồn/đích cụ thể, tạo danh tính riêng cho API và worker, tách quyền metric khỏi quyền dữ liệu, loại bỏ đường truy cập trực tiếp từ CI runner và yêu cầu truy cập quản trị qua bastion. Flow log được dùng để xác minh không còn kết nối ngoài thiết kế.

Trong kiểm tra staging, nhóm xác minh API vẫn hoạt động, worker chỉ truy cập schema cần thiết và tài khoản monitoring không thể đọc dữ liệu nghiệp vụ. Inventory được cập nhật với owner, luồng, identity, policy, bằng chứng và ngày rà soát.

Ví dụ cho thấy một subnet ứng dụng không nên được xem như một danh tính duy nhất. Mỗi workload cần có quyền và đường giao tiếp tương ứng với nhiệm vụ của nó.

## 21. Chỉ số quản lý internal attack surface

Các chỉ số có thể dùng để theo dõi tiến độ:

- Số tài sản nội bộ có owner và classification.
- Tỷ lệ service/API có trong catalog và được xác minh runtime.
- Số luồng east-west chưa có owner hoặc business purpose.
- Tỷ lệ workload dùng identity riêng và quyền tối thiểu.
- Số quyền quản trị thường trực và tỷ lệ quyền JIT.
- Số đường truy cập trực tiếp tới management plane.
- Số tài khoản/service account không hoạt động hoặc quá hạn.
- Tỷ lệ vùng mạng có flow logging và policy review.
- Số ngoại lệ segmentation quá hạn.
- Thời gian xử lý kết nối hoặc quyền không còn cần.
- Số attack path tới tài sản trọng yếu đã được xác minh và xử lý.

Định nghĩa rõ mẫu số, phạm vi và thời điểm. Ví dụ, số luồng east-west chưa có owner chỉ có ý nghĩa nếu inventory và telemetry bao phủ đủ các vùng mạng quan trọng.

## 22. Danh sách tự kiểm tra

Trước khi coi internal attack surface đã được quản lý, hãy kiểm tra:

1. Phạm vi có bao gồm mạng người dùng, server, quản trị, cloud, container và đối tác không?
2. Tài sản, endpoint, service, identity và owner đã được kiểm kê chưa?
3. Luồng east-west có source, destination, protocol, identity và mục đích không?
4. Trust boundary có được xác định theo danh tính và quyền, không chỉ theo IP/subnet không?
5. Internal API có authentication, authorization và schema validation phù hợp không?
6. Management plane có được tách biệt và giám sát không?
7. Service account và workload identity có quyền tối thiểu, owner và vòng đời rõ ràng không?
8. CI/CD, artifact registry và deployment identity có được đưa vào attack path không?
9. Network segmentation có giới hạn luồng theo nhu cầu và được xác minh bằng flow log không?
10. VPN, vendor và kết nối từ xa có phạm vi, thời hạn và kiểm soát thiết bị không?
11. DNS, directory, PKI, secrets, backup và logging có được bảo vệ như dịch vụ nền tảng trọng yếu không?
12. Controlled discovery có phạm vi, cửa sổ, nguồn và giới hạn tác động không?
13. Attack path tới dữ liệu hoặc control plane quan trọng có bằng chứng cho từng bước không?
14. Ngoại lệ và thay đổi có owner, phê duyệt, thời hạn và ngày rà soát không?
15. Có metric, alert và quy trình xử lý khi một điểm nội bộ bị xâm nhập không?

Nếu chưa thể trả lời, hãy ghi rõ tài sản, vùng mạng, danh tính, luồng hoặc nguồn dữ liệu cần xác minh và người chịu trách nhiệm. Một internal attack surface inventory hữu ích phải cho biết từ một vị trí và danh tính cụ thể có thể tiếp cận tài sản nào, qua đường nào, với quyền gì và những kiểm soát nào giới hạn tác động khi một thành phần nội bộ bị xâm nhập.
