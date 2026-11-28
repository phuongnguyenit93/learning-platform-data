# Restrict egress: giới hạn lưu lượng đi ra để giảm bề mặt tấn công

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích egress traffic và lý do cần giới hạn kết nối đi ra từ ứng dụng, máy chủ, container và môi trường cloud.
- Lập danh mục đích, giao thức, danh tính và mục đích nghiệp vụ của các luồng outbound.
- Thiết kế chính sách default deny kết hợp allowlist theo nhu cầu, danh tính và phạm vi tài nguyên.
- Áp dụng kiểm soát ở lớp ứng dụng, DNS, proxy, firewall, cloud network và nền tảng container.
- Phát hiện dấu hiệu exfiltration, SSRF, kết nối tới đích lạ và thay đổi egress bất thường.
- Triển khai chính sách theo từng giai đoạn, kiểm chứng tác động và quản lý ngoại lệ có thời hạn.

## 2. Egress là gì và vì sao cần giới hạn?

**Egress traffic** là lưu lượng được khởi tạo từ một hệ thống hoặc workload đi tới đích khác. Đích có thể nằm trên Internet, trong mạng nội bộ, trong một cloud account khác, tại nhà cung cấp hoặc trong một tenant khác. Egress bao gồm HTTP/HTTPS, DNS, SMTP, SSH, database protocol, message broker, API cloud, đồng bộ tệp và nhiều giao thức khác.

Nhiều hệ thống tập trung bảo vệ inbound traffic vì đó là nơi người dùng và dịch vụ bên ngoài gửi yêu cầu vào. Tuy nhiên, một workload đã bị xâm nhập có thể dùng quyền kết nối outbound sẵn có để tải công cụ, gọi hạ tầng điều khiển, truy vấn metadata, gửi dữ liệu ra ngoài hoặc tiếp cận dịch vụ nội bộ khác. Nếu mọi workload đều được phép kết nối tới mọi đích, phạm vi hành động sau khi xâm nhập sẽ rất rộng.

**Restrict egress** là việc chỉ cho phép các kết nối đi ra đáp ứng mục đích đã xác định, đồng thời ghi nhận và giám sát những kết nối bị từ chối hoặc có dấu hiệu bất thường. Kiểm soát này làm giảm số đích mà một workload có thể tiếp cận và tạo thêm cơ hội phát hiện hành vi trái với hoạt động thông thường.

Egress restriction có ba mục tiêu chính:

1. **Giảm khả năng tiếp cận:** workload chỉ kết nối tới dịch vụ cần thiết.
2. **Giảm khả năng thất thoát dữ liệu:** giới hạn các kênh và đích gửi dữ liệu.
3. **Tăng khả năng quan sát:** kết nối outbound được gắn với workload, danh tính, mục đích và chính sách.

Chặn toàn bộ outbound có thể làm hỏng cập nhật phần mềm, phân giải DNS, gửi email, gọi API, đồng bộ dữ liệu và các quy trình nghiệp vụ. Vì vậy, cần hiểu luồng thực tế và xác định ngoại lệ có kiểm soát trước khi áp dụng rộng.

### 2.1. Phân biệt inbound, east-west và egress

| Loại lưu lượng | Hướng đi | Ví dụ |
|---|---|---|
| Inbound | Từ nguồn bên ngoài vào workload hoặc vùng mạng | Người dùng gọi API, đối tác gửi webhook |
| East-west | Giữa các workload hoặc vùng bên trong môi trường | Service gọi database, worker gửi message |
| Egress | Từ workload hoặc vùng đang xét đi tới đích bên ngoài phạm vi đó | Ứng dụng gọi nhà cung cấp, máy chủ gửi telemetry |

Một kết nối có thể được xem là east-west ở cấp mạng doanh nghiệp nhưng là egress ở cấp service hoặc tenant. Khi thiết kế chính sách, cần ghi rõ ranh giới đang xét để tránh hiểu nhầm rằng lưu lượng nội bộ luôn an toàn.

### 2.2. Những rủi ro khi egress quá rộng

- Mã độc hoặc tiến trình bị lạm dụng có thể gọi máy chủ điều khiển hoặc tải thêm thành phần.
- Dữ liệu nhạy cảm có thể được gửi qua HTTPS, DNS, email, cloud storage hoặc dịch vụ chia sẻ hợp lệ.
- SSRF có thể khiến ứng dụng gọi tới địa chỉ nội bộ, metadata endpoint hoặc mặt phẳng quản trị.
- Workload bị chiếm quyền có thể truy cập dịch vụ nội bộ không cần thiết.
- Credential bị lộ có thể được sử dụng từ nguồn mạng không dự kiến.
- Lưu lượng tới dịch vụ bên thứ ba có thể mang theo token, payload hoặc dữ liệu cá nhân.
- DNS, proxy hoặc route cấu hình sai có thể tạo đường đi ngoài chính sách.

Mã hóa TLS bảo vệ nội dung trên đường truyền nhưng không xác nhận rằng đích nhận được phép. Một ứng dụng gửi dữ liệu nhạy cảm tới hostname sai qua TLS vẫn là sự cố rò rỉ.

## 3. Kiểm kê luồng outbound trước khi thiết kế chính sách

Chính sách egress phải dựa trên nhu cầu thực tế của từng workload. Bắt đầu bằng cách lập danh mục kết nối từ mã nguồn, cấu hình, hạ tầng và lưu lượng lúc chạy.

### 3.1. Xác định workload và ranh giới

Phân loại theo các nhóm có hành vi và mức độ nhạy cảm khác nhau:

- Máy chủ ứng dụng, API gateway và reverse proxy.
- Worker, scheduler, batch job và hệ thống xử lý sự kiện.
- Database, cache, message broker và hệ thống lưu trữ.
- Container, Kubernetes pod, serverless function và máy ảo.
- Máy trạm quản trị, bastion, runner và hệ thống CI/CD.
- Công cụ giám sát, log, backup và nền tảng bảo mật.
- Hệ thống thử nghiệm, staging và production.

Không nên dùng một chính sách egress duy nhất cho toàn bộ nhóm nếu các workload có nhu cầu khác nhau. Một worker gửi email không cần cùng quyền outbound với database; một runner build không cần cùng quyền với ứng dụng phục vụ khách hàng.

### 3.2. Tìm đích và giao thức

Kết hợp các nguồn bằng chứng:

| Nguồn | Thông tin cần thu thập |
|---|---|
| Mã nguồn và thư viện | HTTP client, SDK, webhook, SMTP, DNS, database client và telemetry |
| Cấu hình runtime | Hostname, URL, port, proxy, topic, bucket, feature flag và endpoint |
| IaC và cloud config | Route, NAT, firewall, security group, network ACL, private endpoint và gateway |
| DNS resolver | Tên miền được truy vấn, tần suất, workload nguồn và câu trả lời DNS |
| Proxy và firewall | Nguồn, đích, cổng, giao thức, danh tính, thời gian và kết quả policy |
| Endpoint và container telemetry | Process, workload, image, namespace và kết nối được tạo |
| Runtime tracing | Service dependency, outbound span, lỗi và lưu lượng tăng bất thường |
| Tài liệu nhà cung cấp | Endpoint chính thức, region, port, yêu cầu xác thực và thay đổi dịch vụ |

Kiểm tra cả kết nối được tạo gián tiếp bởi thư viện, agent, package manager và hệ điều hành. Một ứng dụng có thể không gọi trực tiếp một hostname nhưng thư viện telemetry hoặc tiến trình cập nhật vẫn tạo outbound traffic.

### 3.3. Mẫu danh mục egress

| Trường | Nội dung cần ghi |
|---|---|
| Workload và chủ sở hữu | Service, namespace, account, nhóm vận hành |
| Nguồn | Subnet, pod, máy chủ, service identity hoặc process |
| Đích | Hostname, service, account, IP range hoặc private endpoint |
| Giao thức và cổng | TCP/UDP, port, TLS hoặc giao thức ứng dụng |
| Mục đích | Nghiệp vụ hoặc vận hành cần kết nối |
| Dữ liệu | Loại dữ liệu và mức phân loại được gửi |
| Danh tính | Workload identity, credential và phạm vi quyền |
| Tần suất | Liên tục, theo sự kiện, theo lịch hoặc chỉ khi triển khai |
| Kiểm soát | Proxy, allowlist, DNS policy, firewall và mã hóa |
| Bằng chứng | Config, flow log, DNS log, trace hoặc xác nhận của chủ sở hữu |
| Ngoại lệ | Người phê duyệt, lý do, thời hạn và ngày xem xét |

Nếu chưa biết đích hoặc mục đích, đánh dấu là chưa xác minh và giao chủ sở hữu xử lý. Không tự động cho phép một hostname chỉ vì nó xuất hiện trong log.

## 4. Nguyên tắc thiết kế chính sách egress

### 4.1. Default deny và allowlist có mục đích

Mô hình thường dùng là mặc định từ chối, sau đó cho phép đúng luồng cần thiết. Mỗi rule cần có:

- Nguồn hoặc workload được phép.
- Đích hoặc nhóm dịch vụ nhận.
- Giao thức và cổng cần dùng.
- Danh tính hoặc điều kiện xác thực khi nền tảng hỗ trợ.
- Mục đích nghiệp vụ và chủ sở hữu.
- Thời hạn hoặc lịch xem xét.
- Cách ghi log và xử lý khi bị từ chối.

Tránh tạo rule kiểu cho phép toàn bộ subnet ra Internet hoặc cho phép mọi giao thức tới một dải IP lớn mà không có căn cứ. Nếu nhà cung cấp dùng IP động, cân nhắc proxy theo hostname, private endpoint hoặc cơ chế xác thực workload thay vì mở rộng dải IP tùy tiện.

### 4.2. Chính sách theo workload và danh tính

Chính sách theo địa chỉ IP có thể khó duy trì khi workload thay đổi hoặc chạy trong môi trường dùng chung. Khi có thể, gắn chính sách với:

- Service account hoặc workload identity.
- Kubernetes namespace, label và service account.
- Cloud account, role hoặc resource identity.
- Process hoặc application identity trên endpoint.
- Nhóm máy chủ có cùng chức năng và chủ sở hữu.

Không nên coi label do workload tự kiểm soát là bằng chứng duy nhất về danh tính. Cần bảo vệ quyền tạo, sửa label, service account và policy gắn với workload.

### 4.3. Giới hạn giao thức và cổng

Chỉ mở giao thức cần thiết. Ví dụ:

- HTTP/HTTPS qua proxy được kiểm soát cho API nhà cung cấp.
- DNS tới resolver được chỉ định.
- SMTP qua relay doanh nghiệp được phê duyệt.
- Kết nối database chỉ tới endpoint cần thiết.
- NTP tới nguồn thời gian đáng tin cậy.
- Giao thức quản trị chỉ từ vùng quản trị và danh tính được phép.

Chặn theo port không đủ nếu cùng một cổng có thể mang nhiều loại ứng dụng hoặc dữ liệu. Cần kết hợp network policy với proxy, application policy, DNS và danh tính.

### 4.4. Giới hạn DNS và xử lý tên miền

DNS là một phần quan trọng của egress vì ứng dụng thường dùng hostname thay vì IP cố định. Cần:

- Chỉ cho phép workload truy vấn resolver đã phê duyệt.
- Ghi log truy vấn, workload nguồn, thời gian và kết quả.
- Theo dõi tên miền mới, domain có entropy cao và tần suất bất thường.
- Bảo vệ cấu hình resolver và ngăn workload tự mở DNS resolver tùy ý.
- Kiểm soát DNS over HTTPS hoặc DNS over TLS theo chính sách tổ chức.
- Rà soát cả IPv4 và IPv6 cùng các cơ chế phân giải thay thế.

DNS filtering không thay thế firewall. Một workload có thể dùng IP trực tiếp hoặc kênh phân giải khác nếu chính sách mạng cho phép. Vì vậy, cần phối hợp kiểm soát DNS với network egress.

## 5. Kiểm soát egress ở các lớp kiến trúc

Một thiết kế tốt dùng nhiều lớp để giảm phụ thuộc vào một điểm thực thi duy nhất.

### 5.1. Lớp ứng dụng

- Dùng allowlist endpoint trong cấu hình được quản lý.
- Không cho đầu vào người dùng quyết định URL đích của tác vụ có quyền truy cập dữ liệu nội bộ.
- Kiểm tra hostname và địa chỉ phân giải trước khi kết nối; chặn loopback, link-local, private range và metadata endpoint khi không có nhu cầu hợp lệ.
- Kiểm tra lại đích sau DNS resolution và redirect; tắt redirect tự động nếu không cần.
- Giảm thiểu payload và loại bỏ token, mật khẩu, session ID hoặc trường không liên quan.
- Giới hạn kích thước, tần suất, số bản ghi và thời gian chờ.
- Dùng secret manager và credential ngắn hạn có scope phù hợp.
- Ghi log mã tương quan, đích đã định danh và kết quả; không ghi nội dung nhạy cảm.

Các kiểm tra ở ứng dụng giúp chặn yêu cầu sai ngay tại nơi quyết định gửi dữ liệu. Chúng cần đi cùng chính sách mạng vì một lỗi trong code hoặc thư viện vẫn có thể bỏ qua kiểm tra ở lớp ứng dụng.

### 5.2. Firewall, router và egress gateway

- Dùng rule theo nguồn, đích, giao thức và cổng.
- Chuyển outbound traffic qua egress gateway hoặc proxy tập trung khi kiến trúc phù hợp.
- Chỉ cho phép subnet hoặc workload cần thiết đi qua gateway.
- Chặn truy cập trực tiếp tới Internet nếu workload phải dùng proxy.
- Ghi log cả kết nối được cho phép và bị từ chối theo mức cần thiết.
- Tách vùng quản trị, production, development và backup.
- Bảo vệ gateway như một thành phần trọng yếu; cập nhật, phân quyền và giám sát cấu hình.

Egress gateway giúp tập trung policy và quan sát, nhưng cũng trở thành điểm phụ thuộc. Cần dự phòng, kiểm soát thay đổi, giới hạn quyền quản trị và kế hoạch hoạt động khi gateway lỗi.

### 5.3. Cloud networking

Trong cloud, kiểm soát outbound có thể gồm:

- Route table và NAT gateway.
- Security group và network ACL.
- Cloud firewall hoặc secure web gateway.
- Private endpoint, service endpoint và private link.
- VPC/VNet peering, transit gateway và shared services.
- Policy theo account, subscription, project, workload identity và region.

Kiểm tra cả đường đi trực tiếp và đường đi qua shared network. Một workload có thể không có public IP nhưng vẫn ra Internet qua NAT hoặc proxy dùng chung. Ngược lại, private endpoint có thể giảm nhu cầu outbound tới Internet cho dịch vụ cloud nội bộ.

### 5.4. Container và Kubernetes

Với Kubernetes, cần kiểm tra:

- NetworkPolicy áp dụng cho pod và namespace.
- Egress gateway hoặc service mesh egress control.
- DNS policy và resolver của cluster.
- Quyền sửa NetworkPolicy, namespace label và service account.
- Node-level route, host network và quyền privileged.
- Image pull, package download, telemetry và kết nối control plane.
- Luồng từ pod tới metadata endpoint hoặc dịch vụ quản trị cloud.

Ví dụ minh họa một NetworkPolicy chỉ cho phép pod có nhãn ứng dụng gọi DNS resolver và một dịch vụ API trong namespace được xác định:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: platform-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              name: shared-services
          podSelector:
            matchLabels:
              app: order-api
      ports:
        - protocol: TCP
          port: 8443
~~~

Đây là ví dụ cấu trúc policy. Hiệu lực phụ thuộc vào CNI hỗ trợ NetworkPolicy, label thực tế, cách cluster triển khai DNS và các rule khác. Cần kiểm thử từ pod được chọn và kiểm tra rằng workload khác không bị ảnh hưởng ngoài dự kiến.

### 5.5. Endpoint, máy chủ và CI/CD

- Giới hạn outbound từ máy chủ quản trị và runner theo nhu cầu công việc.
- Tách quyền truy cập Internet của runner build khỏi runner triển khai production.
- Chỉ cho phép truy cập registry, package repository và artifact store được phê duyệt.
- Kiểm soát upload log, crash dump, artifact và dữ liệu chẩn đoán.
- Giới hạn tiến trình nào có thể dùng proxy hoặc tạo kết nối outbound khi nền tảng hỗ trợ.
- Theo dõi thay đổi proxy, route, firewall và DNS trên endpoint.

Không nên chặn tùy tiện các dịch vụ cập nhật bảo mật hoặc nguồn package mà tổ chức cần. Hãy đưa các nguồn này vào danh mục được quản lý và xác minh tính toàn vẹn của artifact.

## 6. Phòng chống exfiltration và SSRF qua egress

### 6.1. Giảm kênh exfiltration

Kẻ tấn công có thể lợi dụng dịch vụ hợp lệ để đưa dữ liệu ra ngoài. Cần:

- Giới hạn đích gửi dữ liệu theo workload và mục đích.
- Giảm quyền upload tới cloud storage, file sharing và email.
- Dùng DLP hoặc content inspection tại điểm phù hợp để phát hiện dữ liệu nhạy cảm.
- Theo dõi lưu lượng outbound theo dung lượng, tần suất và loại dữ liệu.
- Cảnh báo khi workload gửi dữ liệu tới domain mới hoặc dịch vụ chưa được phê duyệt.
- Giới hạn DNS resolver, proxy và giao thức có thể bị lạm dụng làm kênh truyền.
- Tách danh tính gửi telemetry khỏi danh tính xử lý dữ liệu nghiệp vụ.

DLP có thể tạo false positive hoặc không đọc được nội dung mã hóa đầu cuối. Không dựa vào DLP như lớp duy nhất; kết hợp giới hạn đích, quyền, khối lượng và giám sát hành vi.

### 6.2. Ngăn SSRF và truy cập hạ tầng nội bộ

SSRF có thể khiến server gửi yêu cầu tới đích do người dùng điều khiển. Chính sách egress cần chặn các địa chỉ và dịch vụ không thuộc mục đích của ứng dụng:

- Loopback và địa chỉ của chính máy chủ.
- Link-local và metadata service.
- Private IP range hoặc mạng quản trị không cần thiết.
- Endpoint quản trị, control plane và dịch vụ discovery.
- Đích sau redirect hoặc DNS resolution có thể thay đổi ngoài dự kiến.

Ứng dụng cần parse URL đúng chuẩn, kiểm tra scheme, hostname, port và địa chỉ phân giải; xử lý IPv4/IPv6; kiểm tra lại khi redirect; tránh DNS rebinding và dùng proxy hoặc gateway có policy. Không nên chỉ kiểm tra chuỗi hostname trước khi phân giải.

### 6.3. Bảo vệ dữ liệu và credential

- Chỉ gửi các trường dữ liệu cần thiết.
- Mã hóa TLS và xác minh hostname, chứng thư.
- Dùng mTLS hoặc workload identity khi cần xác thực hai chiều.
- Giới hạn token theo audience, scope và thời hạn.
- Không ghi token hoặc payload nhạy cảm vào log.
- Xoay vòng credential khi có dấu hiệu bị lộ.
- Kiểm tra dữ liệu được lưu tại đích, retention và khả năng xóa.

## 7. Giám sát, cảnh báo và điều tra

### 7.1. Telemetry cần thu thập

| Nguồn | Trường thông tin |
|---|---|
| Firewall / flow log | Source, destination, port, protocol, action, bytes và timestamp |
| Proxy / secure web gateway | Workload, user hoặc identity, hostname, URL category, policy và kết quả |
| DNS | Query, resolver, response, workload nguồn và tần suất |
| Cloud audit | Thay đổi route, NAT, firewall, security group, endpoint và policy |
| Endpoint / container | Process, image, pod, namespace, service account và kết nối |
| Application tracing | Service, endpoint, correlation ID, lỗi và thời gian |
| DLP / data platform | Loại dữ liệu, policy match, destination và kết quả xử lý |

Gắn sự kiện với danh tính workload giúp phân biệt kết nối hợp lệ của một service với kết nối bất thường từ một máy chủ khác dùng chung subnet.

### 7.2. Dấu hiệu bất thường

- Một workload kết nối tới hostname hoặc IP chưa từng xuất hiện.
- Lưu lượng outbound tăng đột biến so với baseline.
- Một service chỉ cần API nghiệp vụ nhưng bắt đầu dùng DNS, SMTP hoặc cổng không có trong thiết kế.
- Nhiều lần kết nối tới địa chỉ bị từ chối hoặc endpoint metadata.
- DNS query có độ dài, entropy hoặc tần suất bất thường.
- Một workload gửi dữ liệu tới dịch vụ chia sẻ tệp hoặc cloud storage không được phê duyệt.
- Egress policy, route table, proxy hoặc DNS resolver bị thay đổi ngoài quy trình.
- Một pod hoặc runner mới có quyền outbound rộng hơn các workload cùng nhóm.

Baseline cần được xây dựng theo workload, lịch triển khai và mùa vụ nghiệp vụ. Không nên đặt một ngưỡng lưu lượng chung cho mọi service.

### 7.3. Quy trình điều tra

1. Xác định workload, danh tính, process, nguồn mạng và thời gian.
2. Xác định hostname/IP đích, giao thức, cổng, lượng dữ liệu và kết quả policy.
3. Đối chiếu với danh mục egress đã phê duyệt, thay đổi gần đây và lịch công việc.
4. Kiểm tra log ứng dụng, DNS, proxy, firewall, cloud audit và endpoint.
5. Xác định dữ liệu có thể đã được gửi và credential nào được sử dụng.
6. Đánh giá liệu kết nối có liên quan tới SSRF, exfiltration, malware hoặc cấu hình sai.
7. Chặn hoặc giới hạn luồng theo quy trình ứng phó và bảo toàn bằng chứng.
8. Cập nhật danh mục, rule và cảnh báo sau khi xác định nguyên nhân.

### 7.4. Xử lý sự cố egress

Khi xác nhận hoặc nghi ngờ một luồng outbound nguy hiểm:

- Thu hồi token hoặc credential liên quan.
- Cô lập workload hoặc tạm chặn đích theo mức độ sự cố.
- Giữ lại log, flow record, DNS query và cấu hình policy.
- Kiểm tra các workload khác có cùng image, identity hoặc policy.
- Xác định phạm vi dữ liệu và đích nhận.
- Khôi phục từ cấu hình đã xác minh và kiểm thử lại các luồng hợp lệ.
- Theo dõi tăng cường sau khi khôi phục.

Chặn một IP có thể không đủ nếu đích thay đổi qua DNS hoặc có nhiều endpoint. Cần xác định nguyên nhân và điểm quyết định kết nối để sửa đúng lớp kiểm soát.

## 8. Triển khai chính sách theo từng giai đoạn

Áp dụng default deny trên toàn hệ thống trong một lần có thể làm gián đoạn dịch vụ. Một lộ trình an toàn hơn là triển khai theo nhóm và đo lường.

### 8.1. Giai đoạn khám phá

- Thu thập outbound flow trong khoảng thời gian đủ đại diện cho hoạt động bình thường.
- Bao gồm chu kỳ backup, triển khai, batch job và tác vụ định kỳ.
- Phân loại kết nối theo workload, đích, giao thức và mục đích.
- Xác nhận với chủ sở hữu service và nhà cung cấp.
- Ghi nhận các luồng chưa rõ và hạn xử lý.

### 8.2. Giai đoạn mô phỏng

- Tạo policy ở chế độ audit hoặc monitor-only nếu nền tảng hỗ trợ.
- Ghi nhận kết nối sẽ bị chặn và phân tích tác động.
- Phân biệt kết nối hợp lệ chưa được ghi danh với kết nối không cần thiết.
- Bổ sung allowlist có chủ sở hữu và thời hạn.
- Kiểm tra các tình huống failover, DNS thay đổi và cập nhật dịch vụ.

### 8.3. Giai đoạn thực thi

- Bắt đầu với workload ít rủi ro hoặc môi trường thử nghiệm.
- Bật policy theo nhóm nhỏ, theo dõi lỗi và lưu lượng bị từ chối.
- Có kế hoạch rollback và người chịu trách nhiệm trực.
- Mở rộng dần sang workload quan trọng sau khi xác nhận ổn định.
- Giữ các rule ngoại lệ ở phạm vi nhỏ và có ngày xem xét.

### 8.4. Giai đoạn duy trì

- Review rule định kỳ và khi service thay đổi.
- Loại bỏ rule không còn sử dụng.
- Rà soát hostname, IP range, port và danh tính.
- Kiểm tra quyền sửa policy và cấu hình gateway.
- Theo dõi tỷ lệ luồng đã phân loại và các kết nối mới.
- Diễn tập khi gateway, proxy hoặc DNS resolver không khả dụng.

## 9. Quản lý ngoại lệ và khắc phục lỗi vận hành

Một số kết nối có thể cần thiết nhưng khó mô tả bằng IP cố định, ví dụ CDN, API nhà cung cấp hoặc dịch vụ cloud có endpoint thay đổi. Ngoại lệ cần có căn cứ và giới hạn.

Mỗi ngoại lệ nên ghi:

- Workload và chủ sở hữu.
- Đích, giao thức, cổng và phạm vi dữ liệu.
- Lý do nghiệp vụ và bằng chứng từ nhà cung cấp.
- Chính sách xác thực và mã hóa.
- Người phê duyệt và thời hạn.
- Cách giám sát và tiêu chí thu hồi.
- Ngày đánh giá lại.

Khi ứng dụng không hoạt động sau khi áp dụng policy, hãy điều tra theo trình tự:

1. Xác định request thất bại và hostname đích.
2. Kiểm tra DNS có phân giải đúng và dùng resolver được phép không.
3. Kiểm tra route, NAT, proxy, firewall và NetworkPolicy.
4. Xác minh chứng thư, TLS, proxy authentication và timeout.
5. Kiểm tra đích có thay đổi IP, region hoặc hostname không.
6. Đối chiếu policy với nhu cầu thực tế và chỉ mở đúng luồng đã xác minh.

Không nên giải quyết sự cố bằng cách cho phép toàn bộ outbound. Nếu cần rule khẩn cấp, giới hạn nguồn, đích và thời hạn; ghi rõ người phê duyệt và tạo việc rà soát sau sự cố.

## 10. Ví dụ thực tế: giới hạn outbound cho dịch vụ xử lý đơn hàng

Một dịch vụ xử lý đơn hàng chạy trong Kubernetes. Nó cần gọi API thanh toán, gửi message tới broker nội bộ, truy vấn DNS và gửi telemetry. Trước khi kiểm soát, pod có thể kết nối tới nhiều đích Internet và subnet nội bộ.

Danh mục luồng hợp lệ được xác định:

| Đích | Mục đích | Kiểm soát |
|---|---|---|
| DNS resolver của cluster | Phân giải tên dịch vụ | Chỉ cho phép UDP/TCP DNS tới resolver |
| API thanh toán | Xử lý giao dịch | HTTPS qua egress gateway, hostname được phê duyệt |
| Message broker nội bộ | Gửi sự kiện đơn hàng | Chỉ cho phép broker và port cần thiết |
| Nền tảng telemetry | Gửi số liệu vận hành | HTTPS qua proxy, payload đã lọc |
| Metadata endpoint | Không có nhu cầu nghiệp vụ | Từ chối |

Các bước triển khai:

1. Thu thập flow log và tracing trong các chu kỳ vận hành, backup và triển khai.
2. Xác nhận endpoint thanh toán và telemetry với chủ sở hữu dịch vụ.
3. Tạo NetworkPolicy giới hạn pod tới DNS resolver và broker nội bộ.
4. Dùng egress gateway để kiểm soát API bên ngoài theo hostname và workload identity.
5. Chặn đường trực tiếp tới Internet và metadata endpoint từ pod.
6. Kiểm thử giao dịch hợp lệ, retry, failover và telemetry.
7. Theo dõi kết nối bị từ chối, điều chỉnh rule có bằng chứng và gỡ ngoại lệ hết hạn.

Kết quả mong đợi là pod chỉ tiếp cận các đích phục vụ đơn hàng. Nếu pod bị lạm dụng để kết nối tới một dịch vụ chia sẻ tệp hoặc endpoint quản trị, policy sẽ từ chối và log giúp xác định workload nguồn.

## 11. Chỉ số và checklist đánh giá

### 11.1. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ workload có danh mục egress | Đo mức độ bao phủ kiểm kê |
| Tỷ lệ rule có chủ sở hữu và mục đích | Đo chất lượng quản trị chính sách |
| Số kết nối outbound chưa phân loại | Tìm luồng chưa được xác minh |
| Số rule ngoại lệ hết hạn | Phát hiện quyền tạm thời chưa thu hồi |
| Số kết nối bị từ chối theo workload | Theo dõi hành vi sai policy và lỗi cấu hình |
| Số workload có egress Internet trực tiếp | Đánh giá mức độ phụ thuộc vào đường ra trực tiếp |
| Số sự kiện DNS hoặc destination bất thường | Đo khả năng phát hiện |
| Thời gian xử lý ngoại lệ | Đo tốc độ quản lý yêu cầu mới |

Các chỉ số phải được phân tích theo mức quan trọng của workload. Một workload xử lý dữ liệu nhạy cảm cần mức bao phủ và giám sát cao hơn một môi trường thử nghiệm dùng một lần.

### 11.2. Checklist rà soát egress

- [ ] Đã xác định workload, ranh giới và chủ sở hữu.
- [ ] Đã kiểm kê đích, giao thức, cổng, danh tính và mục đích outbound.
- [ ] Chính sách mặc định từ chối và chỉ mở các luồng có căn cứ.
- [ ] Chính sách được áp dụng theo workload hoặc danh tính khi có thể.
- [ ] DNS chỉ đi qua resolver được phê duyệt và có giám sát.
- [ ] IPv4, IPv6, UDP, proxy và đường mạng thay thế đã được xem xét.
- [ ] Ứng dụng kiểm tra URL, redirect và địa chỉ phân giải để giảm SSRF.
- [ ] Metadata endpoint và mặt phẳng quản trị được giới hạn.
- [ ] Cloud, container, Kubernetes, endpoint và CI/CD có chính sách phù hợp.
- [ ] Log có thể gắn kết nối với workload, principal và thời gian.
- [ ] Có cảnh báo cho đích mới, lưu lượng tăng và kết nối bị từ chối bất thường.
- [ ] Ngoại lệ có chủ sở hữu, phê duyệt, thời hạn và ngày xem xét.
- [ ] Chính sách đã được mô phỏng, triển khai theo giai đoạn và có kế hoạch rollback.
- [ ] Có quy trình điều tra và thu hồi credential khi nghi ngờ exfiltration.

## 12. Bài tập tự kiểm tra

**Bài tập 1 — Phân loại luồng outbound**

Một dịch vụ báo cáo cần truy cập database nội bộ, gửi email qua relay doanh nghiệp, tải gói cập nhật từ package repository và gửi telemetry. Hãy lập danh mục các luồng cần thiết, xác định giao thức, đích, chủ sở hữu và dữ liệu được gửi.

**Gợi ý:** tách từng mục đích thành rule riêng; kiểm tra xem package repository và telemetry có endpoint được phê duyệt không; giới hạn quyền database theo đúng service.

**Bài tập 2 — Phân tích SSRF**

Một chức năng cho phép người dùng nhập URL để máy chủ tải nội dung. Hãy nêu các rủi ro và lớp kiểm soát cần áp dụng để máy chủ không truy cập mạng nội bộ hoặc metadata endpoint.

**Gợi ý:** kiểm tra URL ở ứng dụng, hostname và IP sau phân giải, IPv4/IPv6, redirect, DNS rebinding, proxy và network egress policy.

**Bài tập 3 — Triển khai default deny**

Một nhóm muốn bật default deny cho toàn bộ workload production. Hãy đề xuất các giai đoạn khám phá, mô phỏng, thực thi và duy trì. Xác định dữ liệu cần thu thập và tiêu chí rollback.

**Gợi ý:** bao gồm tác vụ định kỳ, failover, backup, cập nhật, DNS, telemetry và các endpoint nhà cung cấp. Chỉ chuyển sang thực thi khi các luồng hợp lệ đã có chủ sở hữu và bằng chứng.

## 13. Kết luận

Restrict egress làm giảm số đích mà workload có thể tiếp cận và hạn chế các kênh dùng để tải mã độc, khai thác SSRF hoặc đưa dữ liệu ra ngoài. Để đạt hiệu quả, cần kiểm kê luồng thực tế, xây dựng allowlist theo workload và mục đích, phối hợp kiểm soát ở ứng dụng, DNS, proxy, firewall, cloud và container, đồng thời giám sát và quản lý ngoại lệ. Triển khai theo giai đoạn và kiểm chứng bằng lưu lượng thực tế giúp giảm nguy cơ gián đoạn dịch vụ trong khi thu hẹp bề mặt tấn công.
