# Public resource exposure

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích public resource exposure và phân biệt tài nguyên có thể truy cập từ Internet với tài nguyên cho phép truy cập ẩn danh.
- Kiểm kê các loại tài nguyên cloud có thể bị phơi lộ như compute, network, storage, database, snapshot, container registry, Kubernetes và serverless.
- Phân tích đường truy cập từ DNS, public IP, load balancer, gateway và firewall tới workload và dữ liệu.
- Đánh giá quyền truy cập kết hợp giữa network rule, IAM, resource policy, ACL và cấu hình ứng dụng.
- Phát hiện cấu hình public ngoài chủ đích, đường truy cập trực tiếp bỏ qua CDN/gateway và quyền chia sẻ liên tài khoản.
- Thiết kế guardrail, private-by-default, least privilege và quy trình phê duyệt ngoại lệ.
- Ưu tiên xử lý exposure theo khả năng truy cập, độ nhạy cảm, quyền của identity và khả năng bị khai thác.
- Giám sát thay đổi cấu hình, kiểm thử public exposure và ứng phó khi tài nguyên bị lộ.

## 1. Public resource exposure là gì?

**Public resource exposure** là tình trạng tài nguyên cloud có thể được truy cập từ một phạm vi rộng hơn dự kiến, đặc biệt từ Internet hoặc từ principal bên ngoài tổ chức. Exposure có thể đến từ địa chỉ mạng công khai, firewall rule quá rộng, public endpoint, resource policy, ACL, cấu hình chia sẻ hoặc lỗi xác thực và phân quyền.

Cần phân biệt hai khái niệm:

- **Publicly reachable:** tài nguyên có đường mạng từ Internet hoặc mạng không tin cậy tới endpoint. Tài nguyên vẫn có thể yêu cầu authentication và authorization.
- **Publicly accessible:** dữ liệu hoặc hành động có thể được truy cập bởi người dùng ẩn danh hoặc principal công khai mà không có kiểm soát phù hợp.

Một website công khai có thể được thiết kế để publicly reachable. Một database quản trị hoặc bucket chứa dữ liệu khách hàng thường không nên publicly reachable, và càng không nên publicly accessible.

Public exposure không nhất thiết đồng nghĩa đã xảy ra xâm nhập. Nó cho biết có một đường tiếp cận cần được đánh giá theo mục đích, dữ liệu, identity, cấu hình và các lớp kiểm soát.

### 1.1. Vì sao cloud dễ phát sinh exposure?

Cloud cho phép tạo tài nguyên nhanh bằng console, API, IaC và pipeline. Một thay đổi nhỏ như gắn public IP, mở port, bật anonymous access hoặc sửa bucket policy có thể làm thay đổi phạm vi truy cập ngay lập tức.

Exposure cũng có thể xuất hiện gián tiếp:

- Một load balancer mới được tạo với listener công khai.
- Một security group được tái sử dụng cho workload khác.
- Một object storage bucket được bật public website hosting.
- Một snapshot hoặc machine image được chia sẻ với account ngoài.
- Một database được chuyển từ private subnet sang subnet có route Internet.
- Một CDN được cấu hình đúng nhưng origin vẫn truy cập trực tiếp.
- Một IAM role hoặc resource policy cho phép principal ngoài tổ chức.

### 1.2. Public exposure là vấn đề nhiều lớp

Để xác định một tài nguyên có thực sự lộ hay không, cần xem đồng thời:

1. **Network reachability:** có đường mạng tới endpoint không?
2. **Service exposure:** port, protocol và ứng dụng nào đang lắng nghe?
3. **Authentication:** người gọi có phải chứng minh danh tính không?
4. **Authorization:** principal được phép làm gì trên resource?
5. **Data sensitivity:** tài nguyên chứa dữ liệu hoặc chức năng gì?
6. **Operational context:** exposure có chủ đích, có owner và có giám sát không?

Chỉ kiểm tra một lớp có thể dẫn tới kết luận sai. Ví dụ, database có public IP nhưng firewall chỉ cho phép một địa chỉ quản trị cố định có mức exposure khác database mở cho toàn Internet.

## 2. Tài sản cloud thường bị phơi lộ

| Nhóm tài sản | Ví dụ | Rủi ro chính |
|---|---|---|
| Compute | VM, instance, public IP | Port quản trị hoặc dịch vụ dễ tổn thương |
| Network | Security group, firewall, route, NAT | Đường vào rộng hoặc sai phân đoạn |
| Load balancing | Public load balancer, ingress | Lộ backend hoặc route không cần thiết |
| Object storage | Bucket, container, blob | Đọc/ghi dữ liệu ẩn danh |
| Database | SQL/NoSQL, cache, search cluster | Lộ dữ liệu, credential hoặc management port |
| Backup và snapshot | Disk snapshot, backup vault, image | Sao chép dữ liệu nhạy cảm ngoài phạm vi |
| Container | Registry, image, orchestration API | Image hoặc control plane bị truy cập công khai |
| Kubernetes | API server, dashboard, ingress | Truy cập cluster hoặc workload |
| Serverless | Function URL, API endpoint, event trigger | Endpoint không xác thực hoặc role quá rộng |
| Secrets | Secret store, key management endpoint | Lộ credential hoặc quyền giải mã |
| Monitoring/admin | Dashboard, metrics, tracing, console | Lộ topology và thông tin vận hành |

Inventory phải bao gồm cả tài nguyên tạm, tài nguyên thử nghiệm, bản sao và tài nguyên không còn owner. Một snapshot cũ có thể chứa dữ liệu production dù workload gốc đã bị xóa.

## 3. Public attack path và trust boundary

Một tài nguyên có thể bị phơi lộ qua nhiều thành phần nối tiếp. Cần lập sơ đồ đường đi thực tế thay vì chỉ đánh dấu một thuộc tính như `public_ip=true`.

~~~text
Internet / External principal
            |
            v
      Public DNS / CDN
            |
            v
   Load balancer / API gateway
            |
            v
     Firewall / ingress rule
            |
            v
       Application service
            |
       +----+------+
       |           |
       v           v
   Database    Object storage
       |           |
       +-----+-----+
             |
             v
       Backup / snapshots
~~~

Các trust boundary thường gồm:

- Internet tới cloud perimeter.
- CDN hoặc WAF tới origin.
- Public subnet tới private subnet.
- Ingress gateway tới service.
- Workload tới managed database/storage.
- Một cloud account/project/subscription tới account khác.
- Production tới staging hoặc môi trường phát triển.
- Organization tới partner hoặc SaaS provider.

### 3.1. Kiểm tra cả đường truy cập trực tiếp

Nếu website chỉ được dự kiến truy cập qua CDN/WAF, cần xác minh origin không thể bị truy cập trực tiếp từ Internet ngoài policy. Nếu ứng dụng dùng API gateway, kiểm tra endpoint backend và load balancer không tạo đường bypass.

Không coi việc DNS trỏ tới CDN là bằng chứng origin đã được bảo vệ. Attacker có thể thử truy cập public IP hoặc hostname gốc nếu biết được.

### 3.2. Control plane và data plane

- **Data plane exposure:** endpoint phục vụ request, dữ liệu hoặc traffic ứng dụng.
- **Control plane exposure:** console, API quản trị, Kubernetes API, database admin endpoint hoặc giao diện điều khiển hạ tầng.

Control plane thường có quyền cao và có thể làm thay đổi nhiều tài nguyên. Cần bảo vệ bằng private access, strong authentication, MFA, RBAC, privileged access workflow và audit.

## 4. Public IP, subnet và route

### 4.1. Public IP không đồng nghĩa mọi port đều mở

Public IP tạo khả năng định tuyến tới instance nhưng truy cập còn phụ thuộc route, firewall/security group, network ACL, host firewall và service listener. Ngược lại, tài nguyên không có public IP vẫn có thể bị lộ qua load balancer, NAT mapping, proxy hoặc dịch vụ công khai khác.

### 4.2. Public subnet và private subnet

Tên subnet không chứng minh tính chất truy cập. Cần kiểm tra route table, Internet gateway, NAT gateway, firewall và cấu hình địa chỉ của workload.

- Subnet có route tới Internet gateway có thể cho phép tài nguyên public trao đổi trực tiếp nếu có địa chỉ phù hợp và rule cho phép.
- Private subnet thường dùng NAT hoặc egress proxy để truy cập outbound mà không nhận inbound trực tiếp.
- Route tới peering, VPN, transit gateway hoặc private link có thể mở đường từ mạng khác.

### 4.3. Inbound rule quá rộng

Các rule như `0.0.0.0/0` hoặc `::/0` mở nguồn tới mọi địa chỉ IPv4 hoặc IPv6 tương ứng. Chúng có thể phù hợp cho listener web công khai nhưng thường không phù hợp với SSH, RDP, database, admin port hoặc giao thức quản trị.

Mỗi rule cần có:

- Mục đích và service.
- Source CIDR hoặc security principal cụ thể.
- Port/protocol cần thiết.
- Owner và thời hạn nếu là ngoại lệ.
- Log/monitoring và review định kỳ.

Không chỉ kiểm tra IPv4. IPv6 rule có thể mở exposure độc lập nếu chỉ rà soát `0.0.0.0/0`.

### 4.4. Egress cũng quan trọng

Outbound rule quá rộng có thể giúp workload bị xâm nhập gọi command-and-control, tải payload hoặc truy cập dịch vụ nội bộ khác. Kiểm soát egress theo use case, DNS, destination, protocol và proxy; không coi exposure chỉ là vấn đề inbound.

## 5. Load balancer, ingress và API endpoint

Load balancer và gateway thường là điểm vào công khai có chủ đích. Cần xác định chính xác service, route và backend mà chúng expose.

### 5.1. Listener và route

- Chỉ mở port và protocol cần thiết.
- Ưu tiên HTTPS và cấu hình TLS được duy trì.
- Tắt listener HTTP hoặc redirect tới HTTPS theo policy.
- Kiểm tra host-based và path-based routing.
- Không để route mặc định trỏ tới admin service hoặc backend nhạy cảm.
- Giới hạn upload size, request timeout và rate.
- Xác minh health check endpoint không tiết lộ dữ liệu.

### 5.2. WAF không thay thế xác thực

WAF có thể lọc một số request và giảm rủi ro khai thác phổ biến. Nó không thay thế authentication, authorization, patching hoặc bảo vệ backend. Không coi việc có WAF là lý do để mở database hay management endpoint ra Internet.

### 5.3. Origin protection

Nếu dùng CDN/WAF, origin nên chỉ nhận traffic từ CDN/gateway được phê duyệt hoặc qua cơ chế xác thực origin phù hợp. Kiểm tra public IP, DNS record cũ, load balancer phụ và endpoint debug để tránh direct-origin bypass.

### 5.4. API endpoint

API công khai cần authentication phù hợp, authorization theo object/tenant, rate limit, schema validation và monitoring. Endpoint chỉ dùng nội bộ nên được đặt trong private network hoặc bảo vệ bằng identity/network policy thay vì dựa vào URL khó đoán.

## 6. Object storage và public bucket

Object storage thường bị lộ do ACL, bucket/container policy, public website setting hoặc quyền chia sẻ liên tài khoản.

### 6.1. Phân biệt public read và public write

- Public read có thể làm lộ tài liệu, backup, log hoặc dữ liệu cá nhân.
- Public write có thể cho phép upload nội dung độc hại, thay thế object, lưu trữ dữ liệu trái phép hoặc gây chi phí.
- Public list có thể làm lộ tên object, cấu trúc dự án và dữ liệu metadata.
- Quyền ghi rộng kết hợp public hosting có thể biến bucket thành nguồn phát nội dung giả mạo.

### 6.2. Kiểm soát mặc định

- Tắt anonymous/public access nếu use case không yêu cầu.
- Dùng block-public-access hoặc public-access-prevention guardrail ở cấp tổ chức/account/project khi phù hợp.
- Ưu tiên private bucket và cấp quyền qua identity cụ thể.
- Tách bucket public asset khỏi bucket chứa dữ liệu nghiệp vụ.
- Không lưu backup, log, export hoặc secret trong bucket public.
- Dùng signed URL có thời hạn và scope hẹp nếu cần chia sẻ tạm thời.
- Bật versioning, audit và bảo vệ xóa cho dữ liệu quan trọng.

Ví dụ theo provider có thể gồm Amazon S3 Block Public Access, Google Cloud Public Access Prevention và cấu hình ngăn anonymous blob access của Azure Storage. Tên tính năng và phạm vi áp dụng cần xác minh theo dịch vụ, account và phiên bản triển khai thực tế.

### 6.3. Signed URL

Signed URL là cơ chế cấp quyền truy cập có thời hạn. Cần giới hạn object, method, thời gian và quyền; không ghi URL đầy đủ vào log hoặc ticket nếu query chứa chữ ký. Không dùng signed URL dài hạn như thay thế cho IAM.

## 7. Database, cache và managed service

Database và cache thường chứa dữ liệu nhạy cảm, nhưng đôi khi bị đặt trong subnet có route công khai hoặc có firewall rule quá rộng.

### 7.1. Kiểm soát network

- Tắt public endpoint nếu ứng dụng không cần.
- Dùng private endpoint/private service access khi phù hợp.
- Giới hạn source theo security group, subnet hoặc workload identity.
- Không mở port database cho toàn Internet.
- Hạn chế admin console và management interface.
- Xác minh host firewall và network policy cùng cloud firewall.

### 7.2. Authentication và authorization

Network private không phải bằng chứng đủ về quyền. Database vẫn cần authentication mạnh, TLS, account riêng, least privilege và phân tách read/write/admin. Không dùng một credential quản trị chung cho mọi service.

### 7.3. Cache, search và message broker

Redis, Memcached, Elasticsearch/OpenSearch, Kafka và broker tương tự có thể bị lộ qua public listener hoặc policy quá rộng. Kiểm tra authentication, TLS, network exposure, anonymous access, management port và data retention.

### 7.4. Backup và snapshot

Snapshot hoặc backup có thể chứa dữ liệu đầy đủ của hệ thống. Kiểm soát quyền chia sẻ, cross-account copy, encryption key, retention và restore role. Public sharing hoặc chia sẻ với account ngoài cần phê duyệt rõ và có thời hạn.

## 8. Compute, container và Kubernetes

### 8.1. Compute instance

Kiểm tra public IP, inbound rule, host firewall, service listener, patch level và quyền instance role. Tách management access qua bastion, VPN, zero-trust access hoặc session manager được kiểm soát; tránh mở SSH/RDP cho toàn Internet.

### 8.2. Container registry

Registry công khai có thể là lựa chọn chủ đích cho image public, nhưng image nội bộ không nên vô tình public. Kiểm tra quyền pull/push, tag mutable, secret trong layer, image provenance và scan. Không đưa credential vào image build context hoặc layer.

### 8.3. Kubernetes control plane

API server, dashboard, metrics và management endpoint cần giới hạn nguồn và yêu cầu identity mạnh. Kiểm tra public endpoint setting, authorized network, RBAC, admission policy và quyền service account.

### 8.4. Ingress và service type

Service có thể được expose qua LoadBalancer, NodePort, ingress hoặc gateway. Kiểm kê mọi đường public và route tới service. Không giả định service nội bộ chỉ vì namespace hoặc tên service có chữ internal.

### 8.5. Workload identity

Pod hoặc container không cần quyền cloud không nên nhận identity có quyền rộng. Tách service account, dùng workload identity, hạn chế node role và kiểm soát truy cập metadata endpoint.

## 9. Serverless và managed application endpoint

Serverless function, API endpoint, event handler và managed application có thể được expose trực tiếp qua URL công khai.

Kiểm tra:

- Function URL hoặc HTTP trigger có anonymous invocation không.
- API gateway có yêu cầu authentication không.
- Authorization được kiểm tra ở từng operation.
- Event source có thể được giả mạo hoặc gửi từ account ngoài không.
- Function role có quyền vượt nhu cầu không.
- CORS có allow origin quá rộng không.
- Secret và environment variable có được bảo vệ không.
- Concurrency, timeout, payload size và rate limit có giới hạn không.

Một endpoint có URL khó đoán vẫn là endpoint công khai nếu không yêu cầu identity hoặc policy phù hợp.

## 10. IAM, resource policy và chia sẻ liên tài khoản

Public exposure có thể được tạo bởi quyền identity hoặc resource policy ngay cả khi network path không mở.

### 10.1. Identity policy và resource policy

- Identity policy gắn quyền cho user, role hoặc service account.
- Resource policy gắn quyền trực tiếp trên resource như bucket, key, queue hoặc secret.
- ACL có thể bổ sung một lớp chia sẻ riêng.
- Organization policy hoặc service control policy có thể đặt guardrail ở cấp cao hơn.

Cần đánh giá quyền hiệu lực (effective permissions), không chỉ đọc một policy riêng lẻ. Một policy deny có thể chặn quyền; một policy allow rộng ở lớp khác có thể tạo quyền ngoài dự kiến tùy semantics của provider.

### 10.2. Public principal và wildcard

Các policy dùng principal wildcard hoặc điều kiện quá rộng có thể cấp quyền cho bên ngoài. Đánh giá cả action, resource, condition, source account, organization ID, network và encryption context khi có.

Không kết luận policy an toàn chỉ vì có điều kiện; xác minh điều kiện thực sự ràng buộc được principal và resource như mong muốn.

### 10.3. Cross-account sharing

Chia sẻ snapshot, image, key, bucket, database hoặc service với account khác cần:

- Account ID và owner được xác minh.
- Resource và action cụ thể.
- Thời hạn hoặc điều kiện thu hồi.
- Encryption key policy tương ứng.
- Audit và review định kỳ.
- Quy trình khi đối tác hoặc account không còn tin cậy.

### 10.4. Public access guardrail

Dùng organization-level policy hoặc cơ chế tương đương để ngăn public access ngoài ngoại lệ được duyệt. Guardrail nên có owner, scope, quy trình exception và cảnh báo khi bị thay đổi. Không tạo exception toàn account chỉ để hỗ trợ một bucket public asset.

## 11. DNS, domain và chứng thư

Public exposure còn phụ thuộc DNS và cấu hình domain.

- Kiểm kê public DNS record, wildcard và subdomain.
- Xóa record trỏ tới tài nguyên đã bị decommission.
- Kiểm tra dangling CNAME hoặc alias có thể dẫn tới subdomain takeover.
- Bảo vệ registrar, DNS provider và quyền sửa zone.
- Bật MFA và audit cho tài khoản quản trị domain.
- Quản lý certificate, expiry và hostname.
- Tránh để staging/admin hostname công khai không cần thiết.
- Kiểm tra origin IP và endpoint cũ không bị lộ ngoài policy.

DNS record không tự tạo quyền truy cập, nhưng có thể tiết lộ tài nguyên hoặc duy trì đường tới endpoint đã quên.

## 12. Discovery và inventory public exposure

### 12.1. Nguồn inventory

Kết hợp:

- Cloud asset inventory và configuration API.
- Network route, public IP, firewall/security group.
- Load balancer, gateway, ingress và DNS.
- Storage, database, snapshot và registry policy.
- IAM/resource policy và cross-account sharing.
- Kubernetes service, ingress và API server.
- External attack surface discovery từ DNS/certificate/public scan.
- IaC, CI/CD và cloud posture management.

Không dựa vào một nguồn duy nhất. Cloud inventory có thể không phát hiện subdomain cũ hoặc origin public không còn gắn đúng với resource; external scan có thể không biết policy IAM và dữ liệu bên trong.

### 12.2. Asset record

Mỗi tài nguyên nên có:

- Resource ID, account/project/subscription và region.
- Service type, owner và environment.
- Public endpoint, IP, hostname và port.
- Network path và firewall rule.
- Authentication/authorization mode.
- Data classification và business criticality.
- Resource/IAM policy và sharing principal.
- Exposure rationale, exception và expiry.
- Last observed time và evidence source.

### 12.3. Phát hiện drift

So sánh trạng thái thực tế với baseline hoặc IaC. Cảnh báo khi:

- Public IP mới xuất hiện.
- Inbound rule mở rộng.
- Bucket hoặc registry chuyển sang public.
- Database bật public endpoint.
- Resource policy thêm principal ngoài.
- Snapshot/image được chia sẻ.
- DNS record hoặc certificate mới xuất hiện.
- Kubernetes service được chuyển sang LoadBalancer.
- API/serverless endpoint đổi sang anonymous.

### 12.4. Exposure review

Review không chỉ hỏi “có public không?” mà cần hỏi “ai truy cập được, bằng cách nào, tới dữ liệu nào, vì sao và trong bao lâu?”. Một exposure hợp lệ phải có business owner, technical owner, scope và ngày review.

## 13. Ưu tiên rủi ro và remediation

Không phải mọi public endpoint đều có cùng mức rủi ro. Ưu tiên dựa trên exposure, sensitivity, identity và exploitability.

### 13.1. Yếu tố đánh giá

- Reachability từ Internet hoặc mạng không tin cậy.
- Anonymous access hay authentication bắt buộc.
- Dữ liệu public, internal, confidential hay regulated.
- Quyền read, write, execute, admin hoặc control plane.
- Có lỗ hổng đã biết hoặc dấu hiệu bị khai thác không.
- Endpoint có WAF, rate limit, MFA hoặc network restriction không.
- Có đường bypass qua origin, IPv6, DNS hoặc alternate port không.
- Resource có thể tạo đường di chuyển sang account/service khác không.

### 13.2. Ma trận ưu tiên tham khảo

| Exposure | Dữ liệu/quyền | Ưu tiên tham khảo |
|---|---|---|
| Public anonymous write/admin | Dữ liệu hoặc control plane nhạy cảm | Critical |
| Public anonymous read | PII, backup, secret hoặc dữ liệu regulated | Critical/High |
| Public management port | Service có quyền cao hoặc dễ tổn thương | High/Critical |
| Public app endpoint có auth và patch tốt | Dữ liệu theo quyền | Theo mức nhạy cảm và kiểm soát |
| Public static asset đã phê duyệt | Nội dung công khai | Thấp hơn, vẫn cần integrity/abuse controls |
| Private endpoint có quyền cross-account rộng | Resource nhạy cảm | High tùy principal và đường mạng |

Ma trận chỉ là điểm khởi đầu. Cần xem exploitability, business impact, regulatory scope và threat intelligence.

### 13.3. Remediation

Các hành động thường gặp:

- Tắt public endpoint hoặc public access.
- Chuyển resource sang private subnet/private endpoint.
- Thu hẹp CIDR, port, protocol và source identity.
- Sửa IAM/resource policy và loại bỏ principal không cần.
- Tách public asset khỏi dữ liệu nội bộ.
- Bảo vệ origin và management plane.
- Bật authentication, MFA, TLS và authorization.
- Xoay credential nếu có khả năng đã lộ.
- Xóa hoặc bảo vệ snapshot, backup và object public.
- Thêm guardrail để ngăn tái diễn.

### 13.4. Exception management

Nếu business cần public exposure, ghi rõ:

- Resource và endpoint.
- Mục đích.
- Data classification.
- Owner và approver.
- Controls bổ sung.
- Ngày hết hạn/review.
- Điều kiện thu hồi.
- Evidence và monitoring.

Ngoại lệ cần tự hết hạn hoặc được review định kỳ. Không để rule mở rộng tồn tại vô thời hạn vì “có thể cần”.

## 14. Logging, monitoring và incident response

### 14.1. Sự kiện cần theo dõi

- Thay đổi public IP, route, firewall và security group.
- Public access setting của bucket/container/registry.
- Database, cache hoặc control plane bật public endpoint.
- IAM/resource policy, ACL và cross-account sharing.
- Snapshot/image export hoặc share.
- DNS, certificate và gateway route changes.
- Anonymous request, access denied và unusual data download.
- Tăng đột biến outbound traffic hoặc data egress.
- Thay đổi organization guardrail hoặc exception.
- Drift giữa IaC và cloud runtime.

### 14.2. Dấu hiệu cần cảnh báo

- Tài nguyên mới public ngoài change window.
- Bucket chứa dữ liệu nhạy cảm có anonymous read.
- Public write hoặc admin action được cấp.
- Database port mở từ mọi nguồn.
- Origin được truy cập trực tiếp ngoài CDN.
- Một principal ngoài tổ chức truy cập resource lần đầu.
- Snapshot hoặc image được chia sẻ với account lạ.
- DNS trỏ tới resource không còn owner.
- Public exposure tồn tại quá thời hạn exception.

### 14.3. Ứng phó khi tài nguyên bị lộ

1. Xác định resource, account/project, region, owner và thời gian exposure.
2. Thu thập policy, network config, access log, audit event và bằng chứng.
3. Chặn public access hoặc thu hẹp đường truy cập theo quy trình khẩn cấp.
4. Xác định dữ liệu, hành động và principal có thể đã truy cập.
5. Xoay/revoke credential hoặc key nếu có khả năng bị lộ.
6. Kiểm tra snapshot, object copy, CDN cache và backup liên quan.
7. Kiểm tra persistence hoặc thay đổi cấu hình sau khi exposure bắt đầu.
8. Thông báo owner và bộ phận xử lý dữ liệu theo quy trình tổ chức.
9. Sửa IaC/guardrail để ngăn tái diễn.
10. Xác minh exposure đã đóng từ cả cloud config và góc nhìn external.

Không chỉ xóa public rule rồi kết thúc điều tra. Cần xác định dữ liệu đã bị truy cập hoặc sao chép chưa và kiểm tra đường truy cập thay thế.

## 15. Kiểm thử public resource exposure có phạm vi

Kiểm thử phải xác định rõ account/project/subscription, region, resource, domain, IP, môi trường và cửa sổ thời gian. Chỉ quét hoặc truy cập tài nguyên do tổ chức sở hữu hoặc được ủy quyền. Không tải dữ liệu thật không cần thiết để chứng minh exposure.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Public IP | Instance có public IP ngoài nhu cầu | Bị loại bỏ hoặc có exception |
| Inbound rule | SSH/RDP/database/admin mở rộng | Chỉ nguồn quản trị được phép |
| IPv6 | Rule `::/0` không được rà soát | Có policy tương đương IPv4 |
| Load balancer | Listener/route/backend ngoài scope | Chỉ endpoint đã phê duyệt |
| Origin bypass | Truy cập trực tiếp origin ngoài CDN/WAF | Bị chặn hoặc yêu cầu kiểm soát tương đương |
| Object storage | Anonymous list/read/write | Bị chặn nếu không có use case |
| Database/cache | Public endpoint hoặc management port | Private hoặc source restriction chặt |
| Snapshot/image | Chia sẻ ngoài account/organization | Chỉ principal đã duyệt |
| Container registry | Image nội bộ public hoặc push rộng | Private, pull/push theo role |
| Kubernetes | API server/dashboard/ingress công khai | Access theo identity và source policy |
| Serverless | Function/API anonymous invocation | Authentication/authorization đúng contract |
| IAM/resource policy | Wildcard hoặc external principal ngoài nhu cầu | Least privilege và explicit trust |
| DNS | Dangling record hoặc origin cũ | Không còn endpoint bỏ quên |
| Cross-account | Resource share tới account lạ | Bị thu hồi hoặc có approval |
| Drift | Runtime khác IaC/baseline | Có alert và remediation |
| Logging | Public access/download bất thường | Có audit và cảnh báo |
| Incident response | Tắt public access và xác minh lại | Exposure đóng, evidence được giữ |

### 15.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Tạo account/project/subscription hoặc region mới.
- Thêm public IP, load balancer, API gateway hoặc CDN.
- Thay security group, firewall, route hoặc network ACL.
- Thay bucket policy, ACL hoặc public access prevention.
- Thay IAM role, resource policy hoặc cross-account sharing.
- Thêm database, snapshot, registry, Kubernetes hoặc serverless endpoint.
- Thay DNS, certificate, origin hoặc WAF.
- Thay organization guardrail hoặc IaC module.

Mỗi phát hiện cần gắn resource ID, endpoint, principal, data classification, policy, bằng chứng, owner, remediation và kết quả xác minh lại.

## 16. Ví dụ: phát hiện và xử lý bucket backup public

Một nhóm vận hành tạo bucket để lưu backup phục vụ khôi phục. Trong một lần thử nghiệm, policy được thay đổi để cho phép anonymous read và bucket chứa snapshot export có dữ liệu nội bộ.

### 16.1. Đường exposure

- Bucket có public endpoint.
- Resource policy cho phép principal công khai đọc object.
- Object backup chứa dữ liệu production.
- Không có exception được phê duyệt.
- Access log chưa được review thường xuyên.

### 16.2. Xử lý

1. Xác nhận bucket, account, owner và phân loại dữ liệu.
2. Chặn public access ở cấp bucket và áp dụng guardrail ở account/organization nếu phù hợp.
3. Kiểm tra ACL, policy, access point và các đường chia sẻ khác.
4. Rà soát access log và audit event trong khoảng thời gian exposure.
5. Xác định object đã được đọc hoặc tải xuống hay chưa.
6. Kiểm tra bản sao, replication, signed URL và CDN cache.
7. Xoay credential nếu backup có chứa secret hoặc token.
8. Chuyển backup vào bucket private, mã hóa và cấp quyền theo role.
9. Sửa IaC/pipeline để ngăn public policy.
10. Kiểm thử lại anonymous access và lưu bằng chứng.

### 16.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Organization | Public access guardrail |
| Storage | Private-by-default, bucket policy và ACL review |
| Identity | Role riêng cho backup writer/reader |
| Network | Private endpoint khi phù hợp |
| Data | Encryption, classification và retention |
| Detection | Config drift, access log và alert |
| Operations | Owner, exception, incident response và verification |

## 17. Sai lầm thường gặp

- **Coi public IP đồng nghĩa mọi dịch vụ đều mở:** cần kiểm tra route, firewall và listener.
- **Coi không có public IP là private tuyệt đối:** load balancer, proxy hoặc service khác có thể tạo đường public.
- **Chỉ kiểm tra IPv4:** bỏ sót IPv6 rule và endpoint.
- **Tin bucket name khó đoán:** bảo mật dựa vào bí mật tên không thay authorization.
- **Chỉ kiểm tra IAM identity policy:** resource policy, ACL và organization policy cũng ảnh hưởng quyền hiệu lực.
- **Tin WAF bảo vệ mọi backend:** origin có thể bị truy cập trực tiếp.
- **Coi authentication là đủ:** principal đã đăng nhập vẫn có thể có quyền quá rộng.
- **Bỏ quên snapshot và backup:** bản sao có thể giữ dữ liệu nhạy cảm lâu hơn workload gốc.
- **Bỏ quên staging và tài nguyên tạm:** môi trường không production vẫn có thể chứa dữ liệu thật hoặc credential.
- **Dùng wildcard để xử lý nhanh:** rule rộng có thể mở nhiều resource ngoài mục đích.
- **Không có owner cho exception:** public rule tồn tại vô thời hạn.
- **Chỉ dựa vào IaC scan:** runtime drift và cấu hình sửa trực tiếp có thể không được phát hiện.
- **Chỉ dựa vào external scan:** không nhìn thấy IAM, anonymous policy hoặc dữ liệu bên trong.
- **Đóng exposure mà không điều tra:** không xác định được dữ liệu đã bị truy cập hoặc sao chép.
- **Không kiểm tra đường bypass:** alternate hostname, origin IP hoặc gateway phụ có thể vẫn mở.

## 18. Checklist rà soát Public resource exposure

- [ ] Tất cả public endpoint, public IP, DNS và cloud resource được kiểm kê.
- [ ] Phân biệt public reachability với anonymous/public data access.
- [ ] Mỗi exposure có business owner, technical owner và mục đích.
- [ ] Network route, subnet, security group, firewall và IPv4/IPv6 được rà soát.
- [ ] SSH, RDP, database, cache và admin port không mở rộng ngoài nhu cầu.
- [ ] Load balancer, ingress, API gateway và backend route có scope rõ.
- [ ] CDN/WAF origin không có đường bypass ngoài policy.
- [ ] Object storage, registry và static hosting không bật public access ngoài phê duyệt.
- [ ] Database, cache, search và message broker dùng private access khi phù hợp.
- [ ] Snapshot, backup, image và cross-account share được kiểm soát.
- [ ] Kubernetes API, dashboard và management endpoint được bảo vệ.
- [ ] Serverless/API endpoint có authentication, authorization và rate limit phù hợp.
- [ ] IAM, resource policy, ACL và effective permission được đánh giá cùng nhau.
- [ ] Organization-level public access guardrail được bật và có quy trình exception.
- [ ] DNS, subdomain, certificate và dangling record được quản lý.
- [ ] IaC, cloud inventory và external discovery được đối chiếu để phát hiện drift.
- [ ] Data classification và business impact được gắn với từng resource.
- [ ] Public exposure exception có owner, approval, expiry và review date.
- [ ] Log/audit/alert theo dõi public access, policy change và data egress.
- [ ] Có quy trình đóng exposure, điều tra, rotate credential và xác minh lại.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Public resource exposure xảy ra khi tài nguyên cloud có thể được tiếp cận từ phạm vi rộng hơn mục đích thiết kế. Rủi ro không chỉ phụ thuộc public IP mà còn nằm ở route, firewall, gateway, resource policy, IAM, ACL, DNS và các đường truy cập thay thế. Quản lý hiệu quả cần inventory liên tục, private-by-default, least privilege, guardrail ở cấp tổ chức, exception có thời hạn và monitoring cấu hình thực tế. Khi kết hợp kiểm tra từ góc nhìn cloud control plane với external reachability và phân loại dữ liệu, tổ chức có thể phát hiện exposure ngoài chủ đích, ưu tiên remediation và giảm nguy cơ lộ dữ liệu hoặc chiếm quyền tài nguyên.

