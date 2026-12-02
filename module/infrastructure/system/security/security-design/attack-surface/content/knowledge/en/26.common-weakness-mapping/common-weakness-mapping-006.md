# Security misconfiguration (cấu hình bảo mật sai)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích security misconfiguration và phân biệt lỗi cấu hình với lỗi thiết kế hoặc lỗi lập trình.
- Nhận diện cấu hình làm lộ điểm vào, mở rộng quyền, giảm khả năng phát hiện hoặc phá vỡ ranh giới tin cậy.
- Đánh giá cấu hình trên ứng dụng, máy chủ, cloud, mạng, danh tính, container, database và dịch vụ bên thứ ba.
- Xây dựng baseline an toàn, quản lý thay đổi và phát hiện configuration drift.
- Ưu tiên khắc phục theo khả năng tiếp cận, quyền, dữ liệu và đường tấn công có thể hình thành.
- Thiết kế kiểm tra liên tục để ngăn cấu hình yếu quay trở lại.

## 1. Security misconfiguration là gì?

Security misconfiguration (cấu hình bảo mật sai) xảy ra khi một thành phần được triển khai với thiết lập không đáp ứng yêu cầu bảo mật của hệ thống. Cấu hình có thể quá rộng, thiếu kiểm soát, dùng giá trị mặc định, bật tính năng không cần thiết, để lộ giao diện quản trị, tắt ghi log hoặc cho phép giao thức yếu.

Lỗi cấu hình có thể nằm trong ứng dụng, web server, reverse proxy, hệ điều hành, cloud account, IAM, network policy, database, container, Kubernetes, CI/CD, secret store hoặc dịch vụ SaaS. Một thiết lập riêng lẻ đôi khi ít nguy hiểm, nhưng khi kết hợp với tài sản có thể truy cập từ bên ngoài và danh tính có quyền cao, nó có thể tạo thành đường tấn công nghiêm trọng.

Ví dụ, một object storage bucket được cấu hình public có thể làm lộ dữ liệu. Một security group mở cổng quản trị ra Internet có thể đưa giao diện đăng nhập vào bề mặt tấn công. Một service account có quyền quản trị rộng có thể biến lỗi ở một workload thành quyền kiểm soát nhiều tài nguyên. Một môi trường production bật debug có thể tiết lộ biến môi trường, đường dẫn nội bộ hoặc thông tin nhạy cảm trong lỗi.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, cần xem cấu hình là một phần của bề mặt tấn công có thể thay đổi theo thời gian. Kiểm kê tài sản và điểm vào phải đi cùng kiểm tra cấu hình, quyền, luồng dữ liệu, ranh giới tin cậy và các đường đi mà cấu hình yếu có thể mở ra.

## 2. Vì sao cấu hình sai tạo ra rủi ro?

Cấu hình quyết định thành phần nào có thể được truy cập, ai được phép làm gì, dữ liệu đi qua đâu, lỗi được hiển thị ra sao và hệ thống ghi nhận hoạt động nào. Một cấu hình sai có thể:

- **Mở thêm điểm vào:** bật cổng, endpoint, giao diện quản trị hoặc dịch vụ không cần thiết.
- **Mở rộng quyền:** cấp quyền wildcard, role quản trị, quyền ghi hoặc quyền truy cập chéo tenant.
- **Làm yếu xác thực:** dùng mật khẩu mặc định, cho phép anonymous access hoặc bỏ kiểm tra chứng thư.
- **Làm lộ dữ liệu:** bật public access, directory listing, debug output hoặc log chứa secret.
- **Phá vỡ bảo vệ dữ liệu:** tắt mã hóa, dùng giao thức yếu hoặc đặt quyền file quá rộng.
- **Làm giảm khả năng phát hiện:** tắt audit, thiếu log, retention ngắn hoặc đồng bộ thời gian sai.
- **Tạo đường pivot:** cho phép workload truy cập metadata service, mạng nội bộ hoặc secret không liên quan.

Rủi ro không chỉ đến từ một giá trị “không an toàn”. Nó phụ thuộc vào vị trí tài sản, khả năng tiếp cận, dữ liệu được bảo vệ, quyền của thành phần và các kiểm soát khác. Cùng một cấu hình có thể chấp nhận được trong môi trường thử nghiệm cô lập nhưng nguy hiểm trong production có dữ liệu thật.

## 3. Các nhóm cấu hình sai thường gặp

| Nhóm | Ví dụ cấu hình sai | Rủi ro chính |
|---|---|---|
| Giá trị mặc định | Tài khoản/mật khẩu mặc định, sample app, key mẫu, secret dùng chung. | Truy cập trái phép hoặc chiếm quyền ban đầu. |
| Exposed services | Cổng quản trị, debug endpoint, database hoặc dashboard mở công khai. | Tăng điểm vào và khả năng dò quét. |
| Access control | IAM wildcard, bucket public, quyền đọc/ghi quá rộng, thiếu phân tách tenant. | Lộ dữ liệu hoặc leo thang quyền. |
| Authentication | Anonymous access, session yếu, MFA không bắt buộc cho tài khoản đặc quyền. | Mạo danh hoặc chiếm tài khoản. |
| Transport security | TLS yếu, chứng thư không được xác minh, HTTP nội bộ không bảo vệ dữ liệu nhạy cảm. | Nghe lén, sửa đổi hoặc giả mạo kênh. |
| Security headers và browser policy | Thiếu CSP, HSTS hoặc cookie flags phù hợp; CORS quá rộng. | Tăng nguy cơ tấn công phía trình duyệt hoặc lộ dữ liệu qua origin khác. |
| Error handling và debug | Stack trace, debug console, verbose error hoặc source map nhạy cảm ở production. | Lộ cấu trúc nội bộ, secret hoặc chi tiết triển khai. |
| File và storage | Directory listing, quyền file rộng, backup public, log chứa dữ liệu nhạy cảm. | Lộ cấu hình, dữ liệu và thông tin xác thực. |
| Network segmentation | Flat network, ingress/egress rộng, không giới hạn east-west traffic. | Pivot giữa workload và tài sản quan trọng. |
| Container và orchestration | Privileged container, hostPath rộng, service account token không cần thiết, dashboard mở. | Thoát ranh giới container hoặc chiếm quyền cluster. |
| Database và cache | Tài khoản admin dùng chung, bind public, không bật authentication hoặc encryption. | Truy cập và thay đổi dữ liệu. |
| Logging và monitoring | Audit bị tắt, log không có correlation ID, retention thiếu hoặc quyền log quá rộng. | Khó phát hiện và điều tra sự cố. |

Các nhóm trên có thể chồng lấn. Ví dụ, database public là lỗi network exposure, nhưng nếu database dùng tài khoản admin mặc định thì đồng thời có lỗi authentication và privilege management.

## 4. Cấu hình sai và attack path

Không nên đánh giá một finding chỉ bằng tên thiết lập. Hãy nối cấu hình sai với tài sản và đường đi cụ thể:

1. Xác định tài sản và chức năng của nó.
2. Ghi giá trị cấu hình hiện tại, trạng thái mong muốn và bằng chứng quan sát.
3. Xác định chủ thể có thể tiếp cận thành phần từ đâu.
4. Xác định quyền hoặc dữ liệu mà thành phần cung cấp.
5. Lần theo bước pivot sang tài sản tiếp theo.
6. Xác định kiểm soát hiện có và nơi có thể cắt đường đi.

```mermaid
flowchart LR
    A[Internet / nguồn ngoài] --> B[Load balancer hoặc API]
    B --> C{Admin endpoint bị expose?}
    C -- Có --> D[Quản trị hoặc dịch vụ nội bộ]
    D --> E{IAM role quá rộng?}
    E -- Có --> F[Cloud API / secret store]
    F --> G[Database hoặc object storage]
    C -- Không --> X[Điểm vào bị giới hạn]
    E -- Không --> Y[Quyền pivot bị giới hạn]
```

Sơ đồ là ví dụ về một đường có điều kiện. Khi đánh giá hệ thống thật, phải xác minh từng cạnh bằng network rule, route, IAM policy, log truy cập và cấu hình đang chạy. Không suy luận rằng một endpoint có thể truy cập chỉ vì nó tồn tại trong source code.

### Ví dụ: bucket public kết hợp dữ liệu nhạy cảm

Một bucket lưu bản export khách hàng được cấu hình public-read. Đường rủi ro gồm: Internet → bucket endpoint → object dữ liệu → thông tin cá nhân hoặc token trong file. Điểm vào là quyền public; tài sản đích là object; tác động là lộ dữ liệu. Kiểm soát cần có gồm chặn public access ở cấp account và bucket, policy chỉ cho principal cụ thể, mã hóa phù hợp, rà soát object hiện có và audit việc thay đổi policy.

### Ví dụ: workload với service account quá quyền

Một ứng dụng web bị khai thác qua lỗ hổng ứng dụng. Pod chạy với service account có quyền đọc secret của nhiều namespace và sửa deployment. Đường đi có thể là: điểm yếu ứng dụng → thực thi trong pod → lấy token workload → gọi Kubernetes API → đọc secret hoặc sửa workload khác. Cấu hình sai không phải lỗ hổng ứng dụng ban đầu, nhưng làm tăng tác động và mở rộng phạm vi xâm nhập.

## 5. Phân tích cấu hình theo lớp kiến trúc

### 5.1 Ứng dụng và API

- Tắt debug mode, debug toolbar, test route, sample endpoint và stack trace chi tiết trong production.
- Bảo vệ endpoint quản trị bằng xác thực mạnh, phân quyền riêng, giới hạn mạng khi phù hợp và audit.
- Xác định CORS theo danh sách origin cần thiết; không phản chiếu origin tùy ý hoặc kết hợp wildcard với credential.
- Thiết lập cookie `Secure`, `HttpOnly` và `SameSite` theo luồng xác thực.
- Áp dụng security headers phù hợp với ứng dụng, chẳng hạn Content Security Policy và HSTS khi điều kiện triển khai cho phép.
- Giới hạn request size, timeout, upload type, rate và concurrency.
- Đảm bảo lỗi không trả token, secret, connection string, query nhạy cảm hoặc thông tin nội bộ.
- Kiểm tra cấu hình proxy để bảo vệ header danh tính và địa chỉ client; chỉ tin forwarded headers từ proxy được xác thực.

### 5.2 Máy chủ và hệ điều hành

- Tắt service, module, protocol và port không cần thiết.
- Xóa tài khoản mẫu, sample content, compiler hoặc công cụ quản trị không cần trên máy production.
- Áp dụng bản vá theo mức độ phơi bày và khả năng khai thác.
- Dùng quyền file/thư mục tối thiểu; bảo vệ private key, cấu hình và log.
- Hạn chế đăng nhập quản trị từ mạng công cộng; dùng bastion hoặc cơ chế truy cập quản trị có kiểm soát.
- Đồng bộ thời gian để log và chứng cứ có thể đối chiếu.
- Thiết lập audit, process monitoring và log forwarding tới nơi lưu trữ được bảo vệ.

### 5.3 Cloud và IAM

- Chặn public access mặc định cho storage và dịch vụ dữ liệu; tạo ngoại lệ có owner và thời hạn.
- Tránh policy wildcard như `*` khi có thể giới hạn action, resource và condition.
- Tách quyền quản trị, deploy, đọc log và vận hành dữ liệu.
- Dùng role/workload identity thay cho access key dài hạn; giới hạn audience, scope và thời hạn.
- Bảo vệ root hoặc break-glass account, yêu cầu MFA mạnh và giám sát mọi lần sử dụng.
- Kiểm soát trust policy giữa account, project, subscription và tenant.
- Bật audit control-plane và cảnh báo khi policy, network, key hoặc public access thay đổi.
- Xem xét metadata service và giới hạn khả năng workload lấy credential của node hoặc instance.

### 5.4 Mạng và dịch vụ

- Chỉ mở ingress từ nguồn và port cần thiết; không dùng `0.0.0.0/0` cho cổng quản trị nếu không có lý do được phê duyệt.
- Thiết lập egress theo nhu cầu để giảm khả năng callback hoặc pivot.
- Tách public subnet, private workload, data tier và management plane.
- Áp dụng network policy giữa workload; không mặc định mọi dịch vụ nội bộ đều đáng tin.
- Bảo vệ DNS, service discovery, load balancer và control plane.
- Dùng TLS phù hợp giữa các ranh giới có dữ liệu hoặc danh tính nhạy cảm; xác minh chứng thư và tên máy chủ.
- Kiểm tra cấu hình reverse proxy, firewall, WAF và API gateway đồng bộ với chính sách ở dịch vụ phía sau.

### 5.5 Container và Kubernetes

- Chạy container bằng non-root user khi có thể; tránh privileged mode và host namespace.
- Bỏ Linux capabilities không cần thiết; dùng seccomp, AppArmor hoặc cơ chế tương đương phù hợp nền tảng.
- Dùng read-only root filesystem khi ứng dụng hỗ trợ; mount volume chỉ vào đường dẫn cần thiết.
- Không mount Docker/container runtime socket vào workload thông thường.
- Tắt service account token automount nếu workload không cần gọi Kubernetes API.
- Tạo Role/RoleBinding theo namespace và resource/action cần thiết; hạn chế ClusterRole rộng.
- Dùng Pod Security controls, network policy, resource limits và admission policy.
- Pin image bằng digest và kiểm tra nguồn gốc trước khi triển khai.
- Tách secret khỏi image và manifest công khai; kiểm soát ai có thể đọc Secret và audit truy cập.

### 5.6 Database, cache và hệ thống lưu trữ

- Không expose trực tiếp database hoặc cache ra Internet nếu không có nhu cầu được phê duyệt.
- Bật authentication, TLS và quyền theo database/schema/table hoặc collection cần thiết.
- Tránh dùng tài khoản admin chung cho ứng dụng; tách migration, runtime và read-only reporting.
- Giới hạn network source và egress của database; không cho ứng dụng không liên quan kết nối.
- Mã hóa backup và snapshot; giới hạn quyền export, restore và chia sẻ.
- Bảo vệ log truy vấn và dữ liệu cache khỏi lộ secret hoặc thông tin cá nhân.
- Định nghĩa retention và xóa dữ liệu theo yêu cầu; kiểm tra bản sao và bản backup.

## 6. Baseline bảo mật và cấu hình theo môi trường

Baseline bảo mật là tập hợp cấu hình tối thiểu được tổ chức phê duyệt cho một loại tài sản hoặc workload. Baseline giúp đội ngũ biết trạng thái mong muốn và phát hiện thiết lập lệch chuẩn.

Một baseline có chất lượng nên nêu:

- Phạm vi áp dụng: loại máy chủ, ứng dụng, cloud account, cluster, database hoặc môi trường.
- Giá trị mong muốn và lý do bảo mật cho từng thiết lập.
- Thiết lập bắt buộc, thiết lập khuyến nghị và ngoại lệ được phép.
- Chủ sở hữu, phiên bản baseline, ngày hiệu lực và quy trình cập nhật.
- Cách đo trạng thái thực tế và bằng chứng kiểm tra.
- Cách xử lý khi không thể áp dụng vì ràng buộc kỹ thuật.

Không nên dùng một cấu hình giống hệt cho mọi môi trường. Development có thể cần debug hoặc công cụ thử nghiệm, nhưng phải giới hạn mạng, dữ liệu giả và quyền. Production phải tắt debug, dùng dữ liệu thật theo chính sách, có audit, backup và quyền quản trị được kiểm soát. Staging cần đủ tương đồng để kiểm tra policy trước production nhưng không nên chia sẻ secret production.

Ngoại lệ cần có lý do, phạm vi, owner, biện pháp bù trừ và thời hạn hết hiệu lực. Ngoại lệ vô thời hạn dễ trở thành cấu hình mặc định ngoài quy trình.

## 7. Infrastructure as Code và ngăn configuration drift

Infrastructure as Code (IaC) cho phép mô tả cấu hình bằng file có thể review, version control và kiểm tra tự động. Đây là cơ chế hữu ích để chuẩn hóa baseline, nhưng IaC không tự bảo đảm cấu hình an toàn.

- Review thay đổi Terraform, CloudFormation, Helm, Kubernetes manifest, policy và file cấu hình như thay đổi mã nguồn.
- Dùng module/template chuẩn đã được kiểm tra; giới hạn quyền sửa module dùng chung.
- Chạy policy-as-code và security checks trong pull request trước khi áp dụng.
- Không lưu secret dạng plaintext trong repository hoặc state file; bảo vệ backend/state và log plan.
- Pin provider, module và action; kiểm soát nguồn và phiên bản.
- Dùng môi trường triển khai có phê duyệt và danh tính ngắn hạn.
- So sánh trạng thái thực tế với trạng thái mong muốn để phát hiện drift.
- Phân biệt drift hợp lệ do thay đổi khẩn cấp với drift trái phép; yêu cầu cập nhật IaC hoặc hoàn nguyên theo quy trình.

Configuration drift xảy ra khi trạng thái đang chạy khác baseline hoặc cấu hình khai báo. Drift có thể do thao tác thủ công, thay đổi console, tự động hóa khác, lỗi triển khai hoặc kẻ tấn công. Cần ghi nhận nguồn thay đổi, thời điểm, principal và tài sản bị ảnh hưởng để điều tra.

## 8. Kiểm tra cấu hình và bằng chứng

Kết quả kiểm tra phải đủ để người khác xác minh. Một finding cấu hình nên chứa:

| Trường | Nội dung cần ghi |
|---|---|
| Asset | ID hoặc tên tài sản, môi trường và owner. |
| Configuration item | Tên thiết lập, policy, port, role hoặc feature liên quan. |
| Expected state | Baseline hoặc chính sách mong muốn. |
| Observed state | Giá trị thực tế, thời điểm và nguồn thu thập. |
| Exposure | Có thể truy cập từ Internet, mạng nội bộ, tenant khác hay principal nào? |
| Attack path | Điểm vào, bước pivot, quyền và tài sản cuối đường đi. |
| Impact | Dữ liệu, tính toàn vẹn, tính sẵn sàng hoặc quyền bị ảnh hưởng. |
| Evidence | Snapshot cấu hình, policy evaluation, log, scan hoặc API response đã khử nhạy cảm. |
| Remediation | Thay đổi cần thực hiện, owner, deadline và kế hoạch rollback. |
| Exception | Lý do, biện pháp bù trừ, người phê duyệt và thời hạn nếu có. |

Ưu tiên nguồn bằng chứng trực tiếp từ control plane, API cấu hình hoặc agent có xác thực. Kết quả scan mạng có thể phát hiện cổng mở nhưng không luôn cho biết rule nào tạo ra exposure. Ảnh chụp màn hình đơn lẻ có thể thiếu thời điểm, account và ngữ cảnh. Kết hợp nhiều nguồn khi cần.

## 9. Quy trình xử lý một finding cấu hình sai

1. **Xác nhận tài sản:** kiểm tra đúng account, region, cluster, namespace, hostname và môi trường.
2. **Thu thập trạng thái:** lấy cấu hình hiện tại, principal thay đổi gần nhất và bằng chứng truy cập.
3. **So với baseline:** xác định thiết lập nào lệch, mức độ lệch và lý do ngoại lệ nếu có.
4. **Lập đường tấn công:** xác định entry point, khả năng tiếp cận, quyền, dữ liệu và bước pivot.
5. **Đánh giá tác động:** xét confidentiality, integrity, availability, tenant và phạm vi lan rộng.
6. **Chọn biện pháp:** đóng điểm vào, thu hẹp quyền, tắt tính năng, bảo vệ dữ liệu hoặc tăng phát hiện.
7. **Thay đổi có kiểm soát:** review, phê duyệt, triển khai theo môi trường và chuẩn bị rollback.
8. **Xác minh sau thay đổi:** kiểm tra cấu hình thực tế, thử truy cập được phép và bị từ chối, xác nhận ứng dụng vẫn hoạt động.
9. **Theo dõi tái phát:** thêm kiểm tra tự động, cảnh báo drift và owner cho baseline.

Nếu cấu hình đang tạo exposure nghiêm trọng, có thể cần containment nhanh như tạm đóng endpoint, chặn public access hoặc thu hồi credential. Ghi lại trạng thái trước thay đổi và đánh giá tác động tới dịch vụ để không làm mất bằng chứng hoặc gây gián đoạn ngoài dự kiến.

## 10. Ưu tiên theo rủi ro

Một cấu hình sai nên được ưu tiên dựa trên tổ hợp yếu tố:

- **Exposure:** tài sản có thể truy cập công khai hay chỉ từ mạng quản trị?
- **Exploitability:** có cần tài khoản, điều kiện đặc biệt hoặc thao tác người dùng không?
- **Privilege:** cấu hình trao quyền đọc, ghi, quản trị hay impersonation nào?
- **Data sensitivity:** tài sản chứa dữ liệu công khai, nội bộ, cá nhân, tài chính hay bí mật?
- **Attack path:** finding có mở đường tới identity, secret, control plane hoặc production không?
- **Blast radius:** một cấu hình ảnh hưởng một workload hay nhiều account/tenant?
- **Detection:** có audit và cảnh báo đủ nhanh để phát hiện lạm dụng không?
- **Compensating controls:** có biện pháp độc lập nào giảm khả năng hoặc tác động không?

Ví dụ, một cổng quản trị mở Internet trên hệ thống không có MFA và chứa quyền quản trị có thể ưu tiên cao. Một header không tối ưu trên trang thông tin công khai có thể có tác động thấp hơn, tùy chức năng và các kiểm soát khác. Không dùng một bảng điểm duy nhất mà bỏ qua bối cảnh đường tấn công.

## 11. Kiểm thử và giám sát liên tục

Kiểm tra cấu hình nên được thực hiện ở nhiều thời điểm:

- **Trước merge:** lint IaC, policy-as-code, secret scan và review thay đổi nhạy cảm.
- **Trước deploy:** xác minh image, manifest, IAM, network, secret reference và môi trường đích.
- **Sau deploy:** kiểm tra trạng thái thực tế, endpoint, security headers, TLS, quyền và audit.
- **Định kỳ:** quét cloud posture, host baseline, container, database và external exposure.
- **Khi có thay đổi:** rà soát account mới, service mới, vendor, region, role, port hoặc public endpoint.
- **Sau sự cố:** xác minh cấu hình không bị thay đổi trái phép và kiểm tra các tài sản có cùng template.

Các ca kiểm thử nên có cả positive và negative test:

- Người dùng không đăng nhập không thể truy cập endpoint quản trị.
- Principal của ứng dụng không thể đọc bucket hoặc secret ngoài phạm vi.
- Workload ở namespace này không thể gọi API quản trị cluster nếu không cần.
- Cổng quản trị không thể truy cập từ Internet; chỉ jump host hoặc mạng quản trị được phép.
- CORS từ origin không được phê duyệt không nhận credential hoặc dữ liệu nhạy cảm.
- Production không trả stack trace hoặc debug metadata.
- Thay đổi public access, IAM wildcard hoặc audit disable tạo cảnh báo và bị policy chặn nếu thuộc nhóm cấm.
- Một thay đổi thủ công ngoài IaC được phát hiện như drift và gắn với principal thực hiện.

Giám sát nên ghi nhận thay đổi cấu hình, không chỉ trạng thái cuối. Một bucket có thể trở lại private sau vài phút nhưng dữ liệu đã bị tải xuống trong khoảng thời gian public. Audit trail giúp xác định ai thay đổi, lúc nào và exposure kéo dài bao lâu.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra khi triển khai lần đầu | Cấu hình có thể thay đổi thủ công hoặc qua automation khác. | Theo dõi drift và audit liên tục. |
| Dùng chung baseline cho mọi môi trường | Test có thể cần quyền khác production; secret và dữ liệu bị dùng lẫn. | Tạo baseline theo loại tài sản và môi trường, có kiểm soát ngoại lệ. |
| Chỉ dựa vào scanner | Scanner có thể thiếu ngữ cảnh, không biết quyền thực tế hoặc đường pivot. | Kết hợp inventory, policy, runtime evidence và attack path. |
| Sửa nhanh trên console nhưng không cập nhật IaC | Drift quay lại ở lần deploy sau và không có review. | Đồng bộ thay đổi vào source of truth và thêm kiểm tra. |
| Tắt tính năng mà không xác minh phụ thuộc | Có thể gây lỗi vận hành hoặc khiến đội ngũ bật lại ngoài quy trình. | Xác định owner, kiểm thử, rollout và rollback. |
| Coi private network là đủ | Workload nội bộ vẫn có thể bị xâm nhập hoặc truy cập chéo. | Xác thực từng workload, phân đoạn mạng và least privilege. |
| Ghi exception không thời hạn | Thiết lập tạm thời trở thành mặc định. | Gắn owner, biện pháp bù trừ và ngày hết hạn. |
| Chỉ đóng finding mà không kiểm tra đường đi | Một cấu hình tương tự có thể tồn tại ở tài sản khác. | Tìm các tài sản dùng cùng template, role, module hoặc policy. |

## 13. Checklist rà soát security misconfiguration

- [ ] Tài sản, môi trường, owner và cấu hình hiện tại đã được xác định.
- [ ] Baseline bảo mật phù hợp với loại tài sản và môi trường đã được phê duyệt.
- [ ] Giá trị mặc định, sample service, debug và endpoint không cần thiết đã được loại bỏ hoặc giới hạn.
- [ ] Ingress, egress, port và giao diện quản trị chỉ mở cho nguồn cần thiết.
- [ ] IAM, service account, bucket, database và secret store tuân theo least privilege.
- [ ] Authentication, MFA, session, TLS và browser policy được cấu hình theo yêu cầu.
- [ ] File, backup, log và storage không bị public hoặc cấp quyền quá rộng.
- [ ] Container và workload không chạy privileged hoặc mount tài nguyên host không cần thiết.
- [ ] Audit, monitoring, retention và cảnh báo thay đổi cấu hình đã hoạt động.
- [ ] IaC, policy-as-code và quy trình review bao phủ thay đổi bảo mật quan trọng.
- [ ] Configuration drift được phát hiện, phân loại và gắn với principal/owner.
- [ ] Ngoại lệ có lý do, biện pháp bù trừ, phê duyệt và thời hạn.
- [ ] Finding được nối với attack path, tác động và kiểm thử xác minh sau khắc phục.

## 14. Tự kiểm tra

**Tình huống 1:** Một API quản trị không có lỗ hổng code đã biết nhưng được mở công khai và chỉ dùng mật khẩu. Đây có phải vấn đề thuộc bề mặt tấn công không?

**Gợi ý trả lời:** Có. Cấu hình làm endpoint quản trị có thể tiếp cận từ Internet và giảm bảo vệ danh tính. Cần xác định nhu cầu truy cập, giới hạn mạng, yêu cầu MFA, phân quyền và audit.

**Tình huống 2:** Một service account có quyền `*` nhưng hiện chỉ được dùng để đọc một bucket. Có thể coi rủi ro thấp vì hành vi hiện tại ít không?

**Gợi ý trả lời:** Không nên. Policy cho phép nhiều hành động hơn nhu cầu, nên khi workload hoặc credential bị xâm phạm, phạm vi tác động có thể lớn. Hãy giới hạn action/resource/condition và xác minh quyền thực tế.

**Tình huống 3:** Scanner xác nhận cấu hình bucket đã private. Có thể đóng sự cố public exposure ngay không?

**Gợi ý trả lời:** Cần kiểm tra thêm thời gian public, object nào có thể truy cập, audit/download log, principal đã đổi policy và dữ liệu có bị truy cập hay không. Trạng thái hiện tại không chứng minh exposure trước đó không gây rò rỉ.

**Bài tập áp dụng:** Chọn một ứng dụng hoặc workload cloud. Lập danh sách tối thiểu mười cấu hình liên quan tới điểm vào, danh tính, mạng, dữ liệu, logging và runtime. So sánh từng cấu hình với baseline, ghi bằng chứng và vẽ hai attack path có thể hình thành từ các finding. Ưu tiên khắc phục theo exposure, quyền và tác động; xác định kiểm tra tự động để ngăn drift tái diễn.

## Kết luận

Security misconfiguration làm thay đổi cách tài sản được tiếp cận, cách quyền được cấp và cách dữ liệu được bảo vệ. Đánh giá hiệu quả cần nối trạng thái cấu hình với điểm vào, danh tính, luồng dữ liệu và attack path có thể hình thành. Baseline, IaC, least privilege, kiểm tra trước/sau deploy và phát hiện drift giúp duy trì trạng thái an toàn theo thời gian; mọi ngoại lệ cần có owner, biện pháp bù trừ và thời hạn rõ ràng.
