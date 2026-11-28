# Phân loại public và internal surface

## Mục tiêu thực hành

Sau bài thực hành này, người học có thể:

- Phân biệt bề mặt tấn công public, internal và các vùng truy cập có điều kiện.
- Phân loại tài sản theo khả năng truy cập thực tế, danh tính, mạng, trust boundary và đường định tuyến.
- Nhận diện dịch vụ nội bộ bị phơi lộ gián tiếp qua proxy, VPN, peering, load balancer hoặc cấu hình cloud.
- Xác định mức độ nhạy cảm, chủ sở hữu, mục đích và bằng chứng cho từng điểm vào.
- Xây dựng inventory và ma trận phân loại để ưu tiên giảm bề mặt tấn công.
- Kiểm chứng phân loại bằng cấu hình, quan sát mạng, log và kiểm thử trong phạm vi được phép.

## 1. Tình huống thực hành

Một doanh nghiệp vận hành ứng dụng thương mại điện tử trên cloud. Website công khai phục vụ khách hàng; API xử lý đơn hàng được đặt trong mạng riêng; database chỉ dành cho backend; nhóm vận hành có dashboard quản trị; hệ thống CI/CD triển khai workload; một số dịch vụ kết nối qua VPN và peering tới hệ thống tại văn phòng.

Inventory hiện tại gắn nhãn `public` cho website và `internal` cho mọi tài sản còn lại. Nhóm an ninh phát hiện một dashboard quản trị có địa chỉ private nhưng được truy cập qua VPN của nhiều nhà thầu; một API nội bộ được public load balancer định tuyến tới; một database không có public IP nhưng có thể được truy cập từ mạng peering rộng; và một endpoint thử nghiệm vẫn được công bố qua DNS công khai.

Nhóm cần phân loại lại toàn bộ surface để xác định điểm nào thực sự public, điểm nào chỉ truy cập được từ một miền nội bộ, điểm nào có đường truy cập gián tiếp và điểm nào chưa đủ bằng chứng. Mục tiêu không chỉ là gắn nhãn mạng, mà là hiểu ai có thể tiếp cận tài sản, bằng danh tính nào, qua đường nào và với quyền gì.

## 2. Public surface và internal surface

**Public surface** là phần hệ thống có thể được tiếp cận từ Internet hoặc từ một miền bên ngoài tổ chức mà tổ chức không kiểm soát đầy đủ. Public surface thường gồm website, API công khai, DNS record, địa chỉ IP public, load balancer, CDN, cổng webhook, dịch vụ file transfer và các endpoint được đối tác bên ngoài gọi.

**Internal surface** là phần hệ thống chỉ có thể tiếp cận qua các miền mạng, danh tính hoặc thiết bị được tổ chức kiểm soát. Ví dụ: API chỉ dành cho workload trong private subnet, database chỉ nhận kết nối từ application security group, dashboard chỉ qua mạng quản trị hoặc service chỉ được gọi bằng workload identity được xác thực.

Tuy nhiên, nhãn `internal` không đồng nghĩa với `trusted` hoặc `safe`. Một mạng nội bộ có thể chứa thiết bị bị xâm nhập, tài khoản nhà thầu, workload đa tenant, VPN có phạm vi rộng hoặc route peering không được giới hạn. Một endpoint private vẫn có thể trở thành đường tấn công nếu kẻ tấn công chiếm được máy trong cùng mạng hoặc danh tính có quyền truy cập.

Vì vậy, phân loại cần xét đồng thời:

- **Khả năng tiếp cận:** Internet, đối tác, VPN, mạng văn phòng, private network, cluster hoặc localhost.
- **Danh tính:** anonymous, người dùng, nhân viên, nhà thầu, service account, workload identity hoặc quản trị viên.
- **Đường truy cập:** DNS, IP, port, protocol, proxy, gateway, load balancer, tunnel, peering và service mesh.
- **Kiểm soát:** xác thực, phân quyền, lọc mạng, thiết bị tin cậy, mã hóa, logging và rate limit.
- **Tác động:** dữ liệu, quyền quản trị, khả năng thực thi, phụ thuộc và mức độ quan trọng nghiệp vụ.

## 3. Mô hình phân loại nhiều vùng

Không phải mọi tài sản chỉ thuộc một trong hai nhóm public hoặc internal. Một số tài sản có thể được công bố cho đối tác cụ thể, chỉ dành cho người dùng đã xác thực, hoặc truy cập qua một gateway có kiểm soát. Dùng các lớp dưới đây để mô tả chính xác hơn.

| Lớp surface | Đặc điểm | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|---|
| Public unauthenticated | Có thể truy cập từ Internet mà chưa cần danh tính | Trang giới thiệu, endpoint health công khai | Có lộ thông tin hoặc chức năng không cần thiết không? |
| Public authenticated | Internet có thể tiếp cận; chức năng yêu cầu xác thực | Customer API, portal khách hàng | Có kiểm tra quyền, tenant, rate limit và abuse control không? |
| Partner/external restricted | Chỉ đối tác hoặc nguồn ngoài đã đăng ký được phép gọi | B2B API, webhook, SFTP gateway | Danh tính đối tác, nguồn mạng và credential được giới hạn thế nào? |
| Remote workforce | Truy cập qua VPN, ZTNA hoặc identity-aware proxy | Admin portal, ứng dụng nội bộ cho nhân viên | Ai được vào, thiết bị nào, scope VPN rộng tới đâu? |
| Internal application | Chỉ workload hoặc miền mạng nội bộ được truy cập | Order service, internal API | Có xác thực service-to-service và phân quyền riêng không? |
| Restricted data plane | Chỉ workload hoặc danh tính cụ thể được truy cập | Database, cache, secret manager | Có giới hạn nguồn, quyền và audit ở mức dữ liệu không? |
| Management plane | Giao diện điều khiển hạ tầng hoặc ứng dụng | Cloud console, Kubernetes API, CI/CD | Có tách biệt, MFA, quyền tạm thời và audit không? |
| Local/host-only | Chỉ truy cập từ cùng host, container hoặc process namespace | Admin socket, localhost metrics | Có thể bị proxy, SSRF hoặc container khác tiếp cận không? |
| Unknown/unverified | Chưa đủ bằng chứng để xác định khả năng truy cập | IP lạ, DNS chưa rõ owner, service mới | Cần nguồn dữ liệu hoặc phép kiểm tra nào để phân loại? |

Các lớp có thể được dùng đồng thời. Ví dụ một admin portal là `management plane`, được phân loại `remote workforce` vì chỉ truy cập qua ZTNA. Ghi cả vai trò của tài sản và lớp truy cập thay vì ép mọi thứ vào một nhãn duy nhất.

## 4. Ranh giới tin cậy và đường truy cập

Trust boundary là nơi thay đổi miền quản trị, danh tính, mức tin cậy hoặc chính sách bảo vệ. Ranh giới có thể nằm giữa Internet và CDN, CDN và origin, VPN và mạng ứng dụng, cluster và cloud API, hoặc application và database.

Một dịch vụ chỉ có địa chỉ private không đủ để chứng minh nó là internal theo nghĩa an toàn. Cần xác định đường đi thực tế từ nguồn có thể bị kiểm soát bởi bên ngoài tới dịch vụ đó.

Ví dụ sơ đồ logic:

```mermaid
flowchart LR
    Internet[Internet] --> CDN[CDN / WAF]
    CDN --> LB[Public Load Balancer]
    LB --> Web[Web Frontend]
    Web --> APIGW[API Gateway]
    APIGW --> Order[Private Order API]
    Order --> DB[(Private Database)]

    Vendor[Nhà thầu] --> ZTNA[VPN / ZTNA]
    ZTNA --> Admin[Admin Portal]
    Admin --> Control[Management API]

    Office[Mạng văn phòng] --> Peer[Cloud Peering]
    Peer --> DB
```

Trong sơ đồ, database không có public IP nhưng có đường truy cập từ peering. Vì vậy, nó không phải public Internet surface; tuy nhiên, phạm vi internal của nó rộng hơn dự kiến nếu toàn bộ mạng văn phòng hoặc mạng peering có thể kết nối. Cần ghi rõ nguồn, route, security group, danh tính database và quyền truy vấn.

### 4.1. Phân biệt network exposure và authorization

Network exposure trả lời nguồn nào có thể thiết lập kết nối tới dịch vụ. Authorization trả lời danh tính đã kết nối được phép thực hiện hành động nào. Một dịch vụ có thể bị phơi lộ ở mức mạng nhưng vẫn yêu cầu xác thực mạnh; ngược lại, một dịch vụ nội bộ có thể có authorization yếu.

Không dùng firewall thay cho phân quyền ứng dụng. Cũng không dùng xác thực ứng dụng để biện minh cho việc mở mọi cổng quản trị ra Internet. Hai lớp cần bổ trợ nhau.

### 4.2. Đường truy cập gián tiếp

Khi phân loại, tìm cả đường truy cập gián tiếp:

- Public reverse proxy định tuyến tới private backend.
- SSRF trong ứng dụng public có thể gọi private endpoint hoặc metadata service.
- VPN cấp route tới nhiều subnet hơn nhu cầu.
- Peering hoặc transit gateway nối các miền mạng với phạm vi rộng.
- Bastion, jump host hoặc remote desktop có thể truy cập nhiều hệ thống.
- Kubernetes ingress, service mesh hoặc port-forward làm lộ dịch vụ nội bộ.
- CI/CD runner có quyền truy cập management API và production network.
- Serverless function hoặc integration connector có quyền gọi dịch vụ private.

Ghi nhận đường đi từ nguồn ban đầu đến tài sản đích, không chỉ nhìn vào địa chỉ của tài sản đích.

## 5. Quy trình phân loại public và internal surface

### Bước 1 — Chốt phạm vi và thời điểm kiểm kê

Xác định module, hệ thống, cloud account, region, cluster, môi trường và đơn vị sở hữu. Ghi thời điểm snapshot vì DNS, route, IP, workload và policy có thể thay đổi liên tục.

Phạm vi nên bao gồm:

- Ứng dụng, API, web app, hostname, domain và subdomain.
- Public/private IP, port, protocol, load balancer, CDN, ingress và gateway.
- VPN, ZTNA, peering, transit gateway, bastion và mạng văn phòng.
- Database, cache, queue, storage, secret manager và management plane.
- Kubernetes service, ingress, node, control plane và service mesh.
- CI/CD, monitoring, backup, support portal và dịch vụ bên thứ ba.

Xác nhận nguồn dữ liệu được phép dùng và người chịu trách nhiệm xác minh các tài sản chưa rõ owner.

### Bước 2 — Thu thập inventory từ nhiều nguồn

Không phụ thuộc một nguồn duy nhất. Đối chiếu:

- CMDB và inventory ứng dụng.
- DNS zone, certificate inventory và domain registrar record.
- Cloud resource inventory, public IP, load balancer, security group, route table và firewall.
- API gateway, WAF, reverse proxy, ingress và service mesh configuration.
- Kubernetes API và manifest triển khai.
- VPN/ZTNA policy, peering, transit gateway và network segmentation.
- IaC repository, CI/CD pipeline, deployment record và cloud audit log.
- Asset discovery, vulnerability scanner và network telemetry đã được phê duyệt.

Mỗi nguồn có độ trễ và giới hạn riêng. Ví dụ CMDB có thể thiếu tài nguyên tạm thời; DNS có thể còn record cũ; cloud inventory có thể không thấy ứng dụng SaaS; scanner có thể không quan sát được endpoint yêu cầu VPN. Ghi nguồn và thời điểm thay vì coi một danh sách là đầy đủ tuyệt đối.

### Bước 3 — Xác định điểm vào và điểm ra

Liệt kê hostname, IP, port, protocol, API route, ingress, webhook, file transfer và kênh quản trị. Với mỗi điểm vào, xác định:

- Nguồn có thể kết nối: Internet, partner, VPN, office, cluster hoặc localhost.
- Cơ chế định tuyến: DNS, CDN, load balancer, gateway, proxy hoặc direct route.
- Xác thực: anonymous, session, OAuth, mTLS, API key, service identity hoặc SSH certificate.
- Phân quyền: chức năng, đối tượng, tenant, scope và role.
- Chức năng có thể gọi và dữ liệu có thể truy cập.
- Điểm ra: egress tới Internet, API bên thứ ba, metadata, cloud control plane hoặc network khác.

Không bỏ qua egress. Một workload không nhận kết nối inbound từ Internet vẫn có thể gọi tới dịch vụ bên ngoài, gửi dữ liệu hoặc truy cập metadata nếu egress không được giới hạn.

### Bước 4 — Xác minh khả năng truy cập thực tế

Đối chiếu cấu hình với đường mạng thực tế. Với public exposure, kiểm tra DNS resolution, public IP, load balancer listener, firewall/security group, WAF, route và backend target. Với internal exposure, kiểm tra route VPN, peering, security group source, network policy, service mesh identity và quyền truy cập của workload.

Chỉ thực hiện kết nối hoặc kiểm thử trong phạm vi được phép. Ưu tiên đọc cấu hình và log; khi cần kiểm tra chủ động, dùng nguồn kiểm thử đã xác định, giới hạn tốc độ và không thử credential hoặc khai thác ngoài phạm vi.

Phân biệt các kết quả:

- **Reachable:** có bằng chứng đường mạng cho phép kết nối từ nguồn thử nghiệm.
- **Blocked:** có bằng chứng chính sách hoặc quan sát xác nhận kết nối bị chặn từ nguồn cụ thể.
- **Authenticated:** kết nối yêu cầu danh tính và xác thực đã được kiểm tra.
- **Authorized:** danh tính được phép thực hiện một chức năng hoặc thao tác cụ thể.
- **Unknown:** chưa đủ dữ liệu để kết luận.

Một lần kết nối thất bại không chứng minh tài sản không thể truy cập từ mọi nơi. Ghi rõ nguồn thử, thời điểm, giao thức và điều kiện kiểm tra.

### Bước 5 — Gắn nhãn surface và mức tin cậy

Gắn lớp truy cập phù hợp cho từng tài sản. Nên ghi cả trạng thái xác minh:

- `verified-public`: đã có bằng chứng public reachable.
- `declared-public`: cấu hình khai báo public nhưng chưa xác minh đường truy cập.
- `verified-internal`: đã kiểm tra đường truy cập giới hạn theo miền nội bộ xác định.
- `restricted-external`: truy cập từ đối tác hoặc người dùng từ xa theo policy.
- `management-plane`: chức năng quản trị, ghi rõ lớp truy cập thực tế.
- `unknown`: thiếu bằng chứng hoặc có mâu thuẫn giữa các nguồn.

Không đánh đồng `declared-private` với `verified-internal`. Tài sản được gắn nhãn private theo IaC nhưng vẫn có thể được truy cập qua proxy, peering hoặc route khác.

### Bước 6 — Đánh giá độ nhạy cảm và tác động

Ghi loại dữ liệu, quyền, khả năng thay đổi trạng thái và mức độ quan trọng nghiệp vụ. Một API public chỉ trả dữ liệu công khai có thể có rủi ro thấp hơn một API internal có quyền xuất dữ liệu khách hàng hoặc thay đổi IAM.

Các thuộc tính nên đánh giá:

- Dữ liệu công khai, nội bộ, cá nhân, tài chính, bí mật hoặc thông tin xác thực.
- Quyền đọc, ghi, xóa, export, thực thi mã hoặc quản trị.
- Phạm vi ảnh hưởng: một user, một tenant, một namespace, một cluster hay toàn tổ chức.
- Mức phụ thuộc và khả năng tạo đường đi tới tài sản quan trọng khác.
- Khả năng giám sát, audit, phát hiện và khôi phục.

### Bước 7 — Xác định sai lệch và ưu tiên xử lý

So sánh nhãn dự kiến với khả năng truy cập thực tế. Tìm tài sản public không có owner, internal nhưng route quá rộng, management plane không có MFA, endpoint cũ, port không cần thiết và tài sản chưa rõ nguồn.

Ưu tiên theo khả năng tiếp cận, mức nhạy cảm, quyền có thể đạt được, khả năng khai thác, tác động và độ tin cậy của bằng chứng. Giao owner và thời hạn cho mỗi phát hiện.

### Bước 8 — Cập nhật inventory và kiểm tra lại

Lưu phân loại, bằng chứng, ngày xác minh, nguồn, owner, lý do ngoại lệ và ngày review tiếp theo. Khi thay đổi DNS, route, firewall, gateway, VPN, peering, workload hoặc identity policy, cập nhật phân loại và đánh giá lại các đường truy cập liên quan.

## 6. Ma trận phân loại minh họa

Giả sử inventory phát hiện các tài sản sau trong hệ thống thương mại điện tử:

| Tài sản | Cấu hình quan sát | Phân loại đề xuất | Lý do và việc cần làm |
|---|---|---|---|
| `shop.example.test` | CDN và public load balancer, trang khách hàng | Public authenticated/unauthenticated theo route | Tách route public và route đăng nhập; kiểm tra WAF, TLS, rate limit |
| `api.example.test` | Public gateway, OAuth cho phần lớn API | Public authenticated | Kiểm tra authorization theo function/object/tenant và abuse control |
| `orders.internal` | Private IP, chỉ route từ application subnet | Internal application | Xác minh security group, service identity và egress |
| `db-prod-01` | Private subnet, chỉ nhận từ app security group và peering văn phòng | Restricted data plane | Peering mở rộng phạm vi; thu hẹp source và xác minh DB role |
| `admin.example.test` | Public DNS nhưng yêu cầu ZTNA ở proxy | Management plane / remote workforce | Xác minh backend không truy cập trực tiếp và policy ZTNA đúng scope |
| `ci-runner-07` | Runner trong private subnet có quyền deploy production | Management plane / internal | Tách runner, giới hạn egress, credential ngắn hạn và audit pipeline |
| `staging-old.example.test` | DNS public, backend thử nghiệm chưa rõ owner | Public, unknown owner | Xác minh có dữ liệu thật/credential; hạn chế hoặc gỡ sau khi kiểm tra phụ thuộc |
| `metrics.local` | Bind localhost trong container | Local/host-only, cần xác minh | Kiểm tra port-forward, sidecar, SSRF và quyền host/container |

Ma trận là ví dụ. Phân loại cuối cùng phải dựa trên cấu hình và bằng chứng thực tế của môi trường. Một hostname public không nhất thiết mọi route đều public; một proxy có thể yêu cầu ZTNA nhưng backend vẫn bị lộ qua IP hoặc listener khác.

## 7. Phân loại các trường hợp dễ nhầm

### 7.1. Public DNS không đồng nghĩa public service

DNS public chỉ cho phép tra cứu tên. Dịch vụ có thể vẫn bị chặn bởi firewall hoặc yêu cầu gateway có xác thực. Tuy nhiên, DNS công khai tiết lộ tên host và có thể giúp người ngoài nhận diện tài sản. Ghi riêng trạng thái DNS và trạng thái reachable.

### 7.2. Private IP không đồng nghĩa internal an toàn

Private IP không được định tuyến trực tiếp trên Internet công cộng, nhưng có thể được tiếp cận qua VPN, peering, bastion, compromised workload hoặc proxy. Xác định miền nguồn nào có route và quyền tới IP đó.

### 7.3. VPN không tự động tạo trust

VPN chỉ cung cấp kết nối vào một miền mạng. Cần kiểm tra ai được cấp VPN, thiết bị có posture phù hợp không, route có giới hạn theo vai trò không và người dùng có thể truy cập tới những subnet/port nào. VPN rộng có thể biến tài khoản người dùng bị chiếm thành điểm vào cho nhiều dịch vụ nội bộ.

### 7.4. Internal API vẫn cần xác thực và phân quyền

Không dựa vào vị trí mạng để tin mọi request. Dùng service identity, mTLS hoặc cơ chế xác thực tương đương, authorization theo chức năng và đối tượng, đồng thời log actor và hành động. Nếu một workload bị xâm nhập, lớp kiểm soát ứng dụng sẽ giới hạn khả năng di chuyển ngang.

### 7.5. Management plane cần phân loại riêng

Cloud console, Kubernetes API, CI/CD, secret manager và dashboard vận hành có thể nằm trên private network nhưng mang quyền ảnh hưởng lớn. Đánh dấu management plane để yêu cầu MFA, quyền tạm thời, audit, tách tài khoản và giới hạn nguồn truy cập.

## 8. Mẫu inventory cho public/internal surface

Mỗi tài sản nên có các trường sau:

| Trường | Nội dung |
|---|---|
| `asset_id` | Định danh ổn định |
| `name` / `type` | Hostname, service, API, database, console, workload hoặc network endpoint |
| `environment` | Production, staging, development hoặc lab |
| `owner` | Nhóm kỹ thuật và owner nghiệp vụ |
| `business_purpose` | Mục đích sử dụng |
| `network_zone` | Public, partner, VPN, office, private app, data, management hoặc local |
| `reachability` | Nguồn nào có thể kết nối; verified/declared/unknown |
| `entry_points` | DNS, IP, port, protocol, route, gateway hoặc proxy |
| `identity` | Anonymous, user, partner, service account hoặc workload identity |
| `authorization` | Role, permission, scope, tenant và chức năng được phép |
| `data_classification` | Loại dữ liệu có thể đọc/ghi |
| `trust_boundaries` | Ranh giới đi qua và kiểm soát tại từng ranh giới |
| `dependencies` | Proxy, peering, database, queue, cloud service và bên thứ ba |
| `evidence` | Cấu hình, log, scan, test hoặc xác nhận owner |
| `observed_at` | Thời điểm thu thập/kiểm chứng |
| `risk` / `status` | Mức ưu tiên, trạng thái xử lý và ngoại lệ |
| `review_due` | Ngày cần rà soát lại |

Không lưu password, token, private key hoặc payload dữ liệu cá nhân trong inventory. Dùng tham chiếu tới secret manager hoặc hệ thống quản lý credential nếu cần.

## 9. Đánh giá và ưu tiên rủi ro

Có thể dùng mô hình chấm điểm bán định lượng để sắp xếp công việc. Đây là công cụ hỗ trợ, không thay thế đánh giá chuyên môn.

| Yếu tố | Mức thấp | Mức trung bình | Mức cao |
|---|---|---|---|
| Khả năng tiếp cận | Local hoặc workload cụ thể | VPN/partner/internal rộng | Internet hoặc nhiều miền không tin cậy |
| Danh tính | Service identity giới hạn | User/partner có xác thực | Anonymous hoặc credential không rõ |
| Quyền | Chỉ đọc dữ liệu ít nhạy cảm | Ghi dữ liệu hoặc tác động một nhóm | Quản trị, export diện rộng hoặc thực thi |
| Dữ liệu | Công khai | Nội bộ hoặc cá nhân giới hạn | Tài chính, bí mật, credential hoặc dữ liệu quy mô lớn |
| Phạm vi ảnh hưởng | Một thành phần | Một ứng dụng/tenant | Nhiều tenant, cluster hoặc toàn tổ chức |
| Bằng chứng | Nhiều nguồn khớp | Một nguồn đáng tin | Chưa rõ, mâu thuẫn hoặc thiếu log |

Ví dụ, database private nhưng có peering rộng và chứa dữ liệu khách hàng có thể có mức ưu tiên cao hơn một trang public chỉ hiển thị nội dung công khai. Một admin portal public nhưng có SSO/MFA vẫn là management plane cần xử lý mức cao nếu phạm vi truy cập không được phê duyệt.

Đối với tài sản `unknown`, không tự gán mức thấp. Nếu có thể cung cấp quyền quản trị hoặc truy cập dữ liệu nhạy cảm, ưu tiên xác minh và tạm giới hạn theo playbook phù hợp.

## 10. Kiểm chứng trong thực tế

Thực hiện kiểm chứng theo thứ tự ít xâm lấn:

1. Đọc inventory, IaC, DNS, cloud resource và cấu hình gateway.
2. Đối chiếu firewall, security group, route table, VPN và peering.
3. Kiểm tra listener, target group, ingress, service và policy mạng.
4. Đọc log kết nối, WAF, proxy, identity provider và audit.
5. Xác minh bằng kết nối từ các điểm nguồn được phép, ghi lại kết quả và thời điểm.
6. Kiểm tra quyền ở tầng ứng dụng bằng tài khoản thử nghiệm được cấp.
7. Đối chiếu kết quả với owner và cập nhật nhãn/bằng chứng.

Ví dụ các lệnh đọc cấu hình trong môi trường Kubernetes được cấp quyền:

```bash
kubectl get services -A -o wide
kubectl get ingress -A
kubectl get networkpolicies -A
kubectl get namespaces --show-labels
```

Các lệnh này cho thấy một phần trạng thái cluster, nhưng không đủ để chứng minh khả năng truy cập từ Internet hoặc VPN. Cần đối chiếu cloud load balancer, route, firewall, CNI enforcement và nguồn thử nghiệm thực tế.

Ví dụ các câu hỏi khi review cloud:

- Listener nào có public frontend IP?
- Security group cho phép source CIDR nào và trên port nào?
- Route table có đường tới VPN, peering hoặc transit gateway nào?
- Backend có thể truy cập trực tiếp ngoài gateway không?
- Load balancer có health endpoint hoặc admin path bị mở rộng không?
- Private service có egress tới metadata hoặc control plane không?
- Audit log có cho biết ai thay đổi rule và thời điểm không?

Không quét dải IP, thử credential hoặc gửi payload khai thác nếu không nằm trong phạm vi và phương pháp kiểm thử đã được cho phép.

## 11. Biện pháp giảm bề mặt tấn công

### 11.1. Đối với public surface

- Chỉ công bố hostname, port, route và chức năng cần thiết.
- Đặt WAF, API gateway hoặc reverse proxy ở điểm vào phù hợp.
- Yêu cầu xác thực cho dữ liệu/chức năng không công khai và phân quyền theo đối tượng.
- Bật TLS với cấu hình phù hợp, quản lý certificate và cảnh báo hết hạn.
- Giới hạn rate, payload, concurrency và timeout.
- Loại bỏ endpoint debug, test, admin và health detail khỏi public route.
- Giới hạn egress và bảo vệ backend khỏi truy cập trực tiếp.
- Theo dõi DNS, certificate, public IP và listener mới.

### 11.2. Đối với internal surface

- Chia mạng theo workload, dữ liệu, môi trường và mức tin cậy.
- Giới hạn nguồn/đích bằng security group, firewall, NetworkPolicy hoặc cơ chế tương đương.
- Dùng service identity và xác thực service-to-service.
- Áp dụng authorization ở backend; không tin mọi request chỉ vì đến từ private network.
- Giới hạn route VPN, peering và bastion theo nhiệm vụ.
- Tách production khỏi development/staging và ngăn đường truy cập chéo không cần thiết.
- Giám sát lateral movement, DNS nội bộ, egress và kết nối bất thường.

### 11.3. Đối với management plane

- Tách mạng và danh tính quản trị khỏi luồng ứng dụng thông thường.
- Bắt buộc MFA/SSO và quyền tạm thời cho thao tác đặc quyền.
- Giới hạn nguồn truy cập qua bastion hoặc identity-aware proxy.
- Ghi audit log cho thay đổi role, policy, route, secret và deployment.
- Dùng tài khoản riêng cho quản trị và quy trình phê duyệt khi tác động rộng.
- Kiểm tra backend không có listener hoặc endpoint quản trị thay thế.

## 12. Bài tập thực hành

Với tình huống thương mại điện tử ở phần đầu, lập một inventory tối thiểu gồm 10 tài sản: website, API gateway, order API, database, admin portal, CI/CD runner, VPN/ZTNA, peering, endpoint staging và metrics endpoint.

Với mỗi tài sản:

1. Ghi owner, mục đích, môi trường và loại dữ liệu.
2. Ghi hostname/IP, port, protocol và các đường định tuyến.
3. Xác định nguồn có thể truy cập: Internet, partner, VPN, office, workload hoặc local.
4. Ghi danh tính và quyền cần có.
5. Đánh dấu trust boundary và kiểm soát tại ranh giới.
6. Ghi bằng chứng, thời điểm và mức độ tin cậy.
7. Phân loại surface và nêu lý do.
8. Chọn ba sai lệch cần xử lý trước, giao owner và thời hạn.

### Kết quả mong đợi

Một kết quả tốt có thể nhận diện ít nhất các vấn đề sau:

- Endpoint staging còn public DNS và backend hoạt động nhưng không có owner.
- Admin portal có thể chỉ được bảo vệ ở proxy, trong khi backend vẫn truy cập trực tiếp.
- Database private nhưng peering cho phép nguồn rộng hơn nhu cầu.
- CI/CD runner là management plane dù đặt trong private subnet.
- Metrics endpoint localhost cần xác minh khả năng bị truy cập qua SSRF, sidecar hoặc port-forward.

Không mặc định mọi phát hiện đều là lỗ hổng đã khai thác. Ghi rõ cấu hình, khả năng tiếp cận, bằng chứng và điều kiện để xác nhận tác động.

## 13. Tiêu chí hoàn thành

- Inventory bao gồm tài sản public, internal, partner, remote workforce, data plane và management plane trong phạm vi.
- Mỗi tài sản có owner, mục đích, môi trường và phân loại dữ liệu.
- Có bằng chứng về DNS, route, listener, nguồn truy cập và danh tính.
- Phân biệt được public DNS, public reachable, private IP và verified internal.
- Các đường truy cập gián tiếp qua proxy, VPN, peering, bastion, CI/CD và workload được xem xét.
- Các tài sản unknown có owner xác minh và thời hạn.
- Phát hiện được xếp ưu tiên theo khả năng tiếp cận, quyền, dữ liệu và phạm vi ảnh hưởng.
- Biện pháp giảm surface có kế hoạch, người phụ trách và bước kiểm tra lại.
- Inventory có timestamp, nguồn bằng chứng và lịch rà soát sau thay đổi.

## 14. Những sai lầm cần tránh

**Gắn nhãn internal chỉ vì IP private.** Private IP vẫn có thể được tiếp cận qua VPN, peering, proxy, bastion hoặc workload bị xâm nhập. Phải xác định miền nguồn và đường đi.

**Coi mọi thứ trong VPN là đáng tin.** VPN có thể cấp quyền truy cập rộng cho nhân viên hoặc nhà thầu. Cần giới hạn theo danh tính, thiết bị, subnet, port và nhiệm vụ.

**Chỉ kiểm tra inbound.** Egress tới Internet, metadata, cloud control plane và đối tác cũng tạo attack surface và đường rò rỉ dữ liệu.

**Chỉ dùng một nguồn inventory.** CMDB, DNS, cloud API và scanner đều có điểm mù. Cần đối chiếu và ghi nguồn/thời điểm.

**Coi xác thực là phân quyền.** Một API internal có thể yêu cầu token nhưng vẫn cho phép actor thực hiện hành động vượt nhiệm vụ. Kiểm tra function, object và tenant.

**Bỏ qua management plane.** Cloud console, CI/CD và Kubernetes API có quyền rất lớn dù không public. Phân loại riêng và áp dụng kiểm soát đặc quyền.

**Coi kết quả một lần kiểm tra là chân lý.** Khả năng truy cập thay đổi theo route, policy, thời điểm và nguồn thử. Ghi điều kiện kiểm tra và duy trì cập nhật.

## 15. Checklist phân loại public/internal

- [ ] Chốt phạm vi, môi trường, cloud account, cluster và thời điểm snapshot.
- [ ] Thu thập DNS, IP, port, listener, API, ingress, gateway và proxy.
- [ ] Thu thập route, firewall, security group, VPN, peering và bastion.
- [ ] Ghi cả inbound và outbound/egress.
- [ ] Xác định danh tính, xác thực, authorization và chức năng có thể gọi.
- [ ] Phân biệt public unauthenticated, public authenticated, partner và remote workforce.
- [ ] Xác định internal application, restricted data plane, management plane và local surface.
- [ ] Kiểm tra đường truy cập gián tiếp và truy cập trực tiếp tới backend.
- [ ] Gắn trạng thái verified/declared/unknown kèm bằng chứng.
- [ ] Ghi dữ liệu, quyền và phạm vi ảnh hưởng của từng tài sản.
- [ ] Giao owner và thời hạn cho tài sản chưa rõ nguồn gốc.
- [ ] Ưu tiên giảm các đường public hoặc internal quá rộng có quyền/dữ liệu nhạy cảm.
- [ ] Cập nhật inventory sau thay đổi DNS, route, identity, workload hoặc gateway.

## 16. Tự kiểm tra

1. Vì sao `private IP` không đủ để kết luận một dịch vụ là internal an toàn?
2. Phân biệt public DNS, public reachable và public authenticated.
3. Những đường truy cập gián tiếp nào có thể đưa một request từ Internet tới private backend?
4. Vì sao management plane cần phân loại riêng ngay cả khi chỉ có thể truy cập qua VPN?
5. Cần bằng chứng gì để đánh dấu một dịch vụ là `verified-internal`?
6. Vì sao phải kiểm kê egress cùng với inbound surface?
7. Khi một tài sản chưa rõ owner và chưa xác minh được đường truy cập, nên ghi nhận và ưu tiên ra sao?

## Kết luận

Phân loại public và internal surface cần dựa trên đường truy cập thực tế, danh tính, quyền, trust boundary và dữ liệu mà tài sản có thể xử lý. Public DNS, private IP, VPN hoặc firewall rule chỉ là một phần của bằng chứng. Inventory tốt phải thể hiện cả đường vào gián tiếp, management plane, egress và trạng thái xác minh; từ đó nhóm có thể ưu tiên thu hẹp điểm vào, giới hạn miền tin cậy và kiểm tra lại sau mỗi thay đổi.
