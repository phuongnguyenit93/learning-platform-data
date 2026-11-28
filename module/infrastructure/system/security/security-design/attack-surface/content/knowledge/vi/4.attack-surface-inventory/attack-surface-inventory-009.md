# Admin interface inventory: kiểm kê giao diện quản trị

**Admin interface** là giao diện cho phép người hoặc hệ thống có quyền phù hợp quản lý, cấu hình, vận hành hoặc thay đổi trạng thái của một dịch vụ hay nền tảng. Giao diện quản trị có thể là trang quản trị trên web, cloud console, API quản trị, SSH/RDP, Kubernetes dashboard, control plane, công cụ quản lý cơ sở dữ liệu, cổng hỗ trợ hoặc chức năng quản trị nằm ngay trong ứng dụng.

Các giao diện này thường có quyền tác động lớn: tạo hoặc xóa tài nguyên, thay đổi cấu hình bảo mật, cấp quyền, đọc dữ liệu, triển khai phần mềm hoặc khôi phục dịch vụ. Một giao diện quản trị bị lộ hoặc được cấp quyền không phù hợp có thể cho phép vượt qua nhiều lớp kiểm soát của ứng dụng. Vì vậy, kiểm kê giao diện quản trị là phần quan trọng của attack surface inventory.

**Admin interface inventory** là danh mục xác định từng giao diện quản trị, mục đích, phạm vi tác động, đường truy cập, danh tính được phép, cơ chế xác thực và phân quyền, chủ sở hữu cùng các biện pháp giám sát. Danh mục phải phản ánh cả giao diện công khai, nội bộ, chỉ dành cho quản trị viên, giao diện máy với máy và các control plane của nhà cung cấp cloud hoặc SaaS.

Mục tiêu không chỉ là tìm trang đăng nhập quản trị. Cần hiểu ai có thể tiếp cận giao diện, họ có thể thực hiện hành động gì, phiên truy cập đi qua những ranh giới tin cậy nào và sự cố tại giao diện đó có thể ảnh hưởng đến tài sản nào.

## 1. Vì sao phải kiểm kê giao diện quản trị?

Giao diện quản trị là điểm vào có giá trị cao vì nó thường được thiết kế để thay đổi trạng thái hệ thống. Một API quản trị có thể tạo người dùng, cấp role, xuất dữ liệu hoặc thay đổi chính sách; một cloud console có thể quản lý nhiều dịch vụ; một pipeline control plane có thể đưa mã mới vào production. Nếu chỉ kiểm kê giao diện người dùng cuối, tổ chức có thể bỏ sót các đường truy cập có quyền mạnh hơn nhiều.

Kiểm kê đầy đủ giúp tổ chức:

- Nhận diện giao diện quản trị đang tồn tại, kể cả giao diện cũ hoặc ít được sử dụng.
- Phân biệt giao diện quản trị với giao diện nghiệp vụ thông thường và xác định phạm vi quyền của từng loại.
- Phát hiện giao diện có thể truy cập từ Internet, mạng rộng hoặc thiết bị không được quản lý.
- Xác định danh tính con người, tài khoản dịch vụ và workload có thể sử dụng giao diện.
- Đánh giá nguy cơ từ quyền quản trị tập trung, quyền liên tài khoản và quyền nâng cấp.
- Gắn mỗi giao diện với owner, tài sản đích, dữ liệu, phụ thuộc và quy trình vận hành.
- Kiểm tra nhật ký, cảnh báo, quản lý phiên và quy trình thu hồi quyền.
- Ưu tiên đóng, giới hạn hoặc gia cố giao diện có rủi ro cao.

Một giao diện không có endpoint công khai vẫn có thể là điểm tác động lớn nếu nó truy cập được từ VPN, mạng văn phòng, mạng đối tác, workload hoặc một công cụ quản trị dùng chung. Do đó, đánh giá phải xem cả khả năng tiếp cận thực tế và quyền hiệu lực.

## 2. Những loại giao diện quản trị cần đưa vào danh mục

Phạm vi kiểm kê nên bao gồm giao diện do tổ chức tự vận hành và giao diện quản trị của dịch vụ bên thứ ba mà tổ chức sử dụng.

| Nhóm giao diện | Ví dụ | Tác động cần xem xét |
|---|---|---|
| Quản trị ứng dụng | Admin portal, trang cấu hình, màn hình quản lý người dùng, chức năng hỗ trợ | Thay đổi dữ liệu, tài khoản, vai trò và cấu hình nghiệp vụ |
| API quản trị | REST/GraphQL admin API, management endpoint, API cấp quyền | Tạo, sửa, xóa tài nguyên; xuất dữ liệu; thay đổi chính sách |
| Cloud control plane | Cloud console, provider management API, account/subscription administration | Quản lý tài nguyên, mạng, IAM, khóa, log và billing |
| Hạ tầng và hệ điều phối | Kubernetes API server, cluster dashboard, hypervisor manager, container platform | Triển khai workload, thay đổi cluster, secret và network policy |
| Truy cập máy chủ | SSH, RDP, bastion, remote management agent, serial console | Truy cập hệ điều hành, đọc tệp, chạy lệnh và thay đổi dịch vụ |
| Dữ liệu | Database console, query editor, storage management, backup console | Đọc, sửa, xuất, khôi phục hoặc xóa dữ liệu |
| Mạng và bảo mật | Firewall manager, VPN portal, DNS console, WAF, certificate manager | Mở đường kết nối, thay đổi định tuyến, chứng thư và chính sách bảo vệ |
| Danh tính và bí mật | IAM admin, SSO console, identity provider, secrets manager, KMS | Cấp quyền, tạo danh tính, quản lý token, secret và khóa mã hóa |
| Phát triển và phát hành | Git hosting admin, CI/CD control plane, artifact registry, deployment console | Thay đổi mã, pipeline, artifact và bản phát hành production |
| Quan sát và hỗ trợ | Logging console, monitoring, incident platform, support portal | Truy cập dữ liệu vận hành, thay đổi cảnh báo và thực hiện hành động hỗ trợ |
| Dịch vụ bên thứ ba | SaaS tenant admin, payment provider dashboard, customer support platform | Truy cập dữ liệu chia sẻ, cấu hình tích hợp và quyền của nhà cung cấp |

Một hệ thống có thể có nhiều giao diện cho cùng một tài sản. Ví dụ, Kubernetes cluster có API server, dashboard, cloud console, công cụ GitOps và quyền truy cập node. Cần kiểm kê riêng từng đường quản trị vì mỗi đường có cơ chế xác thực, quyền và nhật ký khác nhau.

### 2.1. Giao diện quản trị tương tác và giao diện máy với máy

Giao diện quản trị không nhất thiết có trang web hoặc màn hình. CLI, SDK, API, automation agent, service account và pipeline cũng có thể thực hiện thao tác quản trị. Một tài khoản dịch vụ có quyền cập nhật firewall hoặc triển khai workload cần được xem xét như một chủ thể quản trị.

Với giao diện máy với máy, ghi nhận workload hoặc pipeline gọi giao diện, nơi lưu thông tin xác thực, quyền được cấp, cách xoay vòng token và cách thu hồi quyền. Không nên bỏ qua các API chỉ vì chúng không có giao diện đồ họa.

### 2.2. Giao diện dùng chung và giao diện khẩn cấp

Một cổng quản trị tập trung có thể phục vụ nhiều nhóm hoặc nhiều môi trường. Giao diện dùng chung cần xác định rõ tenant, phạm vi tài nguyên, cách tách quyền và owner của nền tảng. Nếu một phiên quản trị có thể chuyển giữa production và non-production, cần ghi nhận cách kiểm soát lựa chọn phạm vi để tránh thao tác nhầm.

Tài khoản hoặc giao diện khẩn cấp (*break-glass*) cũng thuộc danh mục. Ghi nhận điều kiện kích hoạt, người được phép sử dụng, cách bảo vệ thông tin xác thực, quy trình phê duyệt hoặc thông báo, nhật ký bắt buộc và bước rà soát sau sử dụng.

## 3. Các trường thông tin cần ghi nhận

Mỗi giao diện quản trị nên có một bản ghi riêng với định danh ổn định. Nếu một sản phẩm có nhiều giao diện, hãy dùng ID khác nhau và liên kết chúng về cùng dịch vụ hoặc tài sản.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Interface ID, tên, loại, sản phẩm/dịch vụ | Đây là giao diện nào? |
| Phạm vi | Tài sản đích, account/tenant, môi trường, region | Giao diện có thể tác động đến những gì? |
| Owner | Owner team, technical contact, business owner | Ai chịu trách nhiệm vận hành và xử lý rủi ro? |
| Điểm truy cập | URL, hostname, API path, protocol, port, network zone | Người gọi truy cập qua đường nào? |
| Exposure | Public, private, VPN-only, bastion-only, identity-restricted | Những nguồn hoặc danh tính nào có thể tiếp cận? |
| Danh tính | User, group, role, service account, workload identity | Ai hoặc hệ thống nào được phép sử dụng? |
| Xác thực | SSO, MFA, certificate, token, mutual TLS, session | Danh tính được xác minh ra sao? |
| Phân quyền | Role, scope, action, resource boundary, approval | Có thể thực hiện hành động nào trên tài sản nào? |
| Phiên truy cập | Thời hạn, idle timeout, re-authentication, session revocation | Phiên được giới hạn và thu hồi thế nào? |
| Nhật ký | Audit events, log destination, retention, integrity | Hành động có thể truy vết và điều tra không? |
| Kiểm soát | IP/device policy, privileged access, approval, alerting | Các lớp bảo vệ nào đang áp dụng? |
| Vòng đời | Active, deprecated, emergency-only, retirement date | Giao diện còn cần thiết không? |
| Bằng chứng | Nguồn phát hiện, thời điểm xác minh, ticket hoặc policy | Thông tin được xác nhận từ đâu và khi nào? |

Nếu chưa biết một trường, hãy đánh dấu `unknown` hoặc `pending-validation` và giao người xác minh. Không suy ra rằng giao diện là riêng tư chỉ từ tên hostname hoặc nhãn môi trường.

## 4. Phát hiện giao diện quản trị từ nhiều nguồn

Không có một nguồn nào luôn phát hiện đầy đủ tất cả giao diện quản trị. Cần kết hợp nguồn kiến trúc, cấu hình, danh tính và runtime.

### 4.1. Danh mục ứng dụng và tài liệu kiến trúc

Bắt đầu từ service catalog, CMDB, sơ đồ kiến trúc, tài liệu vận hành, danh sách endpoint và hồ sơ tích hợp. Hỏi owner về các cổng quản trị, API vận hành, tài khoản khẩn cấp, công cụ hỗ trợ và giao diện chỉ được dùng trong bảo trì. Tài liệu là điểm khởi đầu; cần đối chiếu với trạng thái triển khai.

### 4.2. DNS, chứng thư và cấu hình định tuyến

DNS record, certificate inventory, CDN, load balancer, reverse proxy, API gateway, ingress controller và cấu hình firewall có thể chỉ ra hostname hoặc route liên quan đến quản trị. Tìm các tên miền và route theo quy ước như `admin`, `manage`, `console`, `ops` hoặc `control` có thể hỗ trợ tìm kiếm, nhưng không nên dựa vào tên gọi để kết luận chức năng hay exposure.

Kiểm tra cả endpoint cũ, subdomain thử nghiệm, route không còn backend và chứng thư còn hiệu lực. Một hostname không có traffic gần đây vẫn có thể tồn tại và được kích hoạt lại; cần owner xác nhận trước khi ngừng.

### 4.3. Cấu hình cloud và nền tảng

Cloud inventory, IAM, security group, private endpoint, bastion, Kubernetes API, container platform, database management endpoint và remote management service giúp xác định các control plane. Cần thu thập cả tài nguyên ở nhiều account, subscription, project và region theo phạm vi được giao.

Kiểm tra cấu hình cho biết đường mạng và khả năng tiếp cận, trong khi IAM cho biết chủ thể có quyền thao tác. Hai nguồn này cần được nối với nhau để xác định quyền hiệu lực. Một endpoint private nhưng có nhiều workload được phép gọi có thể có phạm vi tiếp cận rộng hơn dự kiến.

### 4.4. Nguồn danh tính và quyền đặc quyền

IAM, SSO, identity provider, PAM, privileged access management, secrets manager và danh sách service principal có thể phát hiện tài khoản hoặc nhóm có quyền quản trị. Đối chiếu role assignment với các giao diện mà danh tính có thể sử dụng. Chú ý quyền kế thừa, trust relationship liên tài khoản, OAuth application, token dài hạn và tài khoản không còn người phụ trách.

### 4.5. Repository, pipeline và công cụ vận hành

IaC, cấu hình CI/CD, Git hosting, deployment manifest, script vận hành và runbook có thể chứa endpoint quản trị, tên role, service account hoặc cách kết nối đến control plane. Cần bảo vệ nội dung có secret và chỉ sử dụng quyền đọc được phê duyệt. Kiểm kê phải ghi nhận nguồn và thời điểm phát hiện, không sao chép secret vào danh mục.

### 4.6. Log và quan sát runtime

Audit log, access log, VPN log, bastion session, API gateway log và telemetry có thể xác nhận giao diện đang được sử dụng, nguồn truy cập và hành động quản trị. Log cũng giúp phát hiện giao diện không có trong catalog hoặc tài khoản đang sử dụng một đường truy cập không được dự kiến.

Không có sự kiện trong log không chứng minh giao diện không tồn tại. Có thể log chưa được bật, bị chuyển đến nơi khác hoặc thời gian lưu giữ quá ngắn. Cần ghi nhận độ bao phủ của nguồn log như một phần của đánh giá.

## 5. Phân tích đường truy cập và ranh giới tin cậy

Để hiểu rủi ro của giao diện quản trị, hãy mô tả toàn bộ đường đi từ người hoặc hệ thống khởi tạo đến tài sản bị tác động. Đường đi có thể gồm thiết bị, mạng truy cập, VPN, bastion, identity provider, cổng quản trị và control plane.

Ví dụ, một quản trị viên có thể sử dụng thiết bị công ty, xác thực qua SSO và MFA, mở phiên VPN, truy cập bastion rồi kết nối đến máy chủ production. Mỗi bước tạo một ranh giới cần kiểm soát: thiết bị đến mạng truy cập, mạng người dùng đến vùng quản trị, danh tính đến bastion và bastion đến máy chủ.

```mermaid
flowchart LR
    ADMIN[Quản trị viên] --> DEVICE[Thiết bị được quản lý]
    DEVICE --> IDP[SSO và MFA]
    IDP --> VPN[VPN / Zero Trust access]
    VPN --> PAM[PAM / Bastion]
    PAM --> CONSOLE[Admin interface / Control plane]
    CONSOLE --> ASSET[Production resource]
    CONSOLE --> AUDIT[Audit log và cảnh báo]
```

Với mỗi bước, cần xác định:

- Chủ thể nào khởi tạo kết nối và thiết bị có được quản lý hay không?
- Nguồn mạng nào được phép truy cập và có giới hạn theo vị trí hoặc ngữ cảnh không?
- Danh tính được xác minh bằng cơ chế nào và có MFA phù hợp không?
- Phiên có thời hạn, có thể thu hồi và có yêu cầu xác thực lại cho hành động nhạy cảm không?
- Quyền được giới hạn theo tài nguyên, hành động, môi trường và thời gian như thế nào?
- Hoạt động có được ghi lại ở nguồn độc lập và cảnh báo khi bất thường không?

Không nên xem việc đi qua VPN hoặc mạng nội bộ là bằng chứng đủ để tin cậy. Danh tính, trạng thái thiết bị, quyền và hành động cần được xác minh phù hợp với mức tác động của giao diện.

## 6. Đánh giá mức độ rủi ro của giao diện quản trị

Giao diện có rủi ro cao khi có thể tiếp cận rộng, sở hữu quyền mạnh, tác động đến nhiều tài sản hoặc thiếu khả năng phát hiện. Có thể đánh giá theo các chiều sau:

| Yếu tố | Mức cần chú ý cao khi | Ví dụ bằng chứng |
|---|---|---|
| Exposure | Có thể truy cập từ Internet hoặc mạng không được giới hạn rõ | Route public, firewall rule rộng, không có kiểm soát thiết bị |
| Privilege | Có quyền quản trị, cấp quyền, đọc dữ liệu hàng loạt hoặc thay đổi chính sách | Role owner/admin, wildcard action, quyền liên account |
| Blast radius | Một phiên có thể tác động đến nhiều dịch vụ, tenant hoặc môi trường | Quyền quản lý toàn tổ chức, cluster hoặc nhiều subscription |
| Authentication | Không có MFA phù hợp, token dài hạn hoặc xác thực yếu | Tài khoản local không quản lý, key không có thời hạn |
| Authorization | Nhiều người dùng chung quyền hoặc không giới hạn theo tài nguyên | Shared admin, role quá rộng, không tách nhiệm vụ |
| Session | Phiên tồn tại quá lâu hoặc khó thu hồi | Session không hết hạn hợp lý, không có re-authentication |
| Observability | Không có audit log đầy đủ hoặc log có thể bị sửa bởi cùng danh tính | Thiếu event, retention ngắn, log không được bảo vệ |
| Ownership | Không rõ owner hoặc giao diện không còn được duy trì | Endpoint không có catalog record, ticket không có nhóm xử lý |

Một giao diện private có quyền quản trị toàn bộ cloud có thể rủi ro hơn một trang công khai chỉ đọc thông tin không nhạy cảm. Khi xếp hạng, kết hợp exposure, quyền, mức độ quan trọng của tài sản, khả năng lan rộng và kiểm soát bù trừ. Ghi rõ giả định và bằng chứng thay vì chỉ đưa ra điểm số.

## 7. Biện pháp bảo vệ và gia cố

Sau khi kiểm kê, owner và nhóm bảo mật cần quyết định giao diện nào phải giữ, giới hạn, thay thế hoặc ngừng sử dụng. Các biện pháp dưới đây thường được áp dụng kết hợp.

### 7.1. Giảm số lượng và phạm vi giao diện

Loại bỏ giao diện quản trị trùng lặp hoặc không còn cần thiết. Tắt chức năng quản trị không sử dụng, đóng endpoint cũ và giới hạn giao diện theo môi trường. Nếu có thể, tập trung truy cập qua một đường quản trị được quản lý và ghi log, nhưng phải bảo đảm cổng tập trung không trở thành điểm có quyền quá rộng hoặc điểm lỗi duy nhất.

### 7.2. Hạn chế khả năng tiếp cận

Không công khai giao diện quản trị nếu không có nhu cầu nghiệp vụ rõ ràng. Dùng private endpoint, VPN hoặc giải pháp truy cập theo danh tính và thiết bị; giới hạn nguồn mạng, cổng và giao thức; tách vùng quản trị khỏi vùng người dùng và workload thông thường. Với giao diện cần public access, áp dụng kiểm soát xác thực, phân quyền, bảo vệ phiên, giới hạn tốc độ và giám sát phù hợp.

### 7.3. Xác thực mạnh và quản lý danh tính

Ưu tiên SSO tập trung, MFA phù hợp với mức độ nhạy cảm và danh tính cá nhân có thể truy vết. Hạn chế tài khoản local; bảo vệ tài khoản khẩn cấp; dùng thông tin xác thực ngắn hạn khi nền tảng hỗ trợ; thu hồi token và session khi nhân sự đổi vai trò hoặc kết thúc hợp tác. Tài khoản dịch vụ cần owner, mục đích và vòng đời rõ ràng.

### 7.4. Quyền tối thiểu và phân tách nhiệm vụ

Tách quyền xem, vận hành, thay đổi cấu hình, cấp quyền và quản trị bảo mật. Giới hạn role theo tài nguyên và môi trường; tránh quyền wildcard hoặc quyền liên account không cần thiết. Với thao tác có tác động lớn, có thể yêu cầu phê duyệt bổ sung hoặc xác nhận lại danh tính. Người phát triển mã không mặc nhiên cần quyền quản trị production.

### 7.5. Bảo vệ phiên quản trị

Đặt thời hạn phiên và thời gian không hoạt động phù hợp; yêu cầu xác thực lại cho hành động nhạy cảm; hạn chế phiên đồng thời khi cần; cho phép thu hồi session nhanh; bảo vệ cookie, token và thông tin xác thực khỏi log hoặc trình duyệt không được quản lý. Với SSH/RDP hoặc phiên shell đặc quyền, cân nhắc ghi nhận phiên theo chính sách và bảo vệ dữ liệu ghi lại.

### 7.6. Ghi nhật ký và phát hiện

Ghi nhận đăng nhập thành công/thất bại, thay đổi role, tạo token, thay đổi cấu hình, thao tác dữ liệu nhạy cảm, sử dụng break-glass và thay đổi audit policy. Gửi log đến nơi lưu trữ có quyền độc lập, bảo vệ khỏi sửa đổi và có thời hạn lưu giữ phù hợp. Thiết lập cảnh báo cho truy cập bất thường, thay đổi ngoài quy trình và hành động đặc quyền có tác động lớn.

### 7.7. Quản lý bên thứ ba

Nhà cung cấp cần dùng danh tính riêng, quyền theo phạm vi và thời hạn. Ưu tiên truy cập có giám sát hoặc phiên hỗ trợ được phê duyệt; ghi lại tài sản và dữ liệu họ có thể tiếp cận; thu hồi quyền, token và tích hợp khi kết thúc công việc. Không chia sẻ một tài khoản quản trị chung cho nhiều nhà cung cấp hoặc nhiều cá nhân.

## 8. Kiểm thử và xác minh có phạm vi

Việc xác minh cần chứng minh danh mục phản ánh đúng thực tế và các kiểm soát đang hoạt động. Trước khi kiểm thử, xác định tài sản, giao diện, tài khoản, môi trường, thời gian, phương pháp, người phê duyệt và giới hạn tác động. Kiểm tra production phải theo quy trình được tổ chức phê duyệt.

Các hoạt động xác minh có thể gồm:

1. Đối chiếu danh mục với DNS, certificate, API gateway, cloud inventory và cấu hình mạng.
2. Xác minh endpoint thực tế, phạm vi tiếp cận và các nguồn có thể gọi.
3. Rà soát role assignment, quyền kế thừa, quyền liên tài khoản và danh tính dịch vụ.
4. Kiểm tra yêu cầu MFA, session timeout, re-authentication và khả năng thu hồi phiên.
5. Xác minh audit log có ghi lại các hành động quản trị quan trọng và được lưu ở nơi bảo vệ phù hợp.
6. Kiểm tra quy trình cấp quyền tạm thời, phê duyệt và sử dụng tài khoản khẩn cấp.
7. Xác nhận giao diện cũ đã được ngừng hoạt động và các token, DNS, route hoặc chứng thư liên quan đã được xử lý.

Ưu tiên rà soát cấu hình và bằng chứng ở chế độ chỉ đọc. Không tự thử mật khẩu, khai thác lỗ hổng, thay đổi quyền hoặc thực hiện thao tác phá hoại trên giao diện thật khi chưa có phê duyệt và phạm vi kiểm thử cụ thể.

## 9. Vòng đời và theo dõi thay đổi

Giao diện quản trị có thể phát sinh khi triển khai dịch vụ mới, bật tính năng quản lý, tạo API, tích hợp SaaS hoặc thay đổi công cụ vận hành. Cần đưa việc đăng ký và rà soát giao diện vào quy trình change management.

Một vòng đời tham khảo gồm:

1. **Đăng ký:** owner khai báo mục đích, tài sản đích, người dùng, exposure và quyền cần thiết.
2. **Phê duyệt:** nhóm nền tảng và bảo mật xem xét ranh giới, xác thực, phân quyền, log và mức độ tác động.
3. **Triển khai:** cấu hình giao diện theo baseline, liên kết danh tính và bật audit.
4. **Vận hành:** theo dõi truy cập, thay đổi quyền, phiên và cảnh báo.
5. **Rà soát:** xác nhận owner, người dùng, phạm vi quyền và nhu cầu tồn tại theo chu kỳ.
6. **Ngừng sử dụng:** đóng route hoặc listener, thu hồi DNS/certificate/token, gỡ role và cập nhật catalog.

Những thay đổi cần theo dõi gồm hostname hoặc port mới, exposure thay đổi từ private sang public, thêm role quản trị, tạo service principal, thay đổi MFA, nới session timeout, tắt audit log, thay đổi bastion hoặc mở thêm đường truy cập từ bên thứ ba.

Các chỉ số có thể dùng để theo dõi:

- Tỷ lệ giao diện quản trị có owner được xác nhận.
- Tỷ lệ giao diện quan trọng có MFA và audit logging phù hợp.
- Số giao diện quản trị có thể tiếp cận công khai.
- Số tài khoản hoặc role đặc quyền không có owner rõ ràng.
- Số giao diện không có traffic hoặc không được rà soát nhưng vẫn hoạt động.
- Thời gian xử lý giao diện quản trị phát hiện ngoài danh mục.
- Tỷ lệ quyền quản trị được rà soát đúng chu kỳ.

Mỗi chỉ số cần xác định phạm vi và mẫu số. Ví dụ, tỷ lệ MFA chỉ có ý nghĩa khi biết danh sách giao diện và loại danh tính thuộc phạm vi yêu cầu MFA.

## 10. Ví dụ bản ghi admin interface

Ví dụ sau mô tả giao diện quản trị của một dịch vụ cloud. Các giá trị chỉ nhằm minh họa cấu trúc danh mục.

```yaml
admin_interface:
  id: ADM-CLOUD-001
  name: Production cloud console
  type: cloud-control-plane
  service: cloud-platform
  target_scope:
    - account-prod-commerce
    - account-prod-data
  environment: production
  endpoint: https://console.example-cloud.invalid
  exposure:
    access_path: identity-restricted
    network: managed-device-and-secure-access
  ownership:
    owner_team: cloud-platform
    security_contact: cloud-security
  identity:
    allowed_groups:
      - cloud-operations-admin
    authentication: sso-and-mfa
    privileged_access: time-bound-approval
  authorization:
    model: role-based
    scope: assigned-production-accounts
  session:
    idle_timeout: policy-defined
    revocation: supported
  audit:
    events: login-and-administrative-actions
    destination: centralized-security-log
    retention: policy-defined
  lifecycle:
    state: active
    last_review: "2026-11-28"
  evidence:
    source: cloud-iam-and-console-configuration
    validation: pending-owner-confirmation
```

Khi xác minh bản ghi, cần kiểm tra các nhóm được khai báo có đúng là những danh tính hiệu lực được phép truy cập hay không, role có bị kế thừa từ cấp tổ chức hay không, và phạm vi tài khoản có rộng hơn nhu cầu vận hành không. Trường `identity-restricted` chỉ là mô tả; phải có cấu hình và bằng chứng chứng minh giới hạn đó.

## 11. Checklist kiểm kê giao diện quản trị

- [ ] Đã nhận diện giao diện quản trị ứng dụng, API, cloud, hạ tầng, dữ liệu, IAM, CI/CD và bên thứ ba.
- [ ] Đã bao gồm giao diện đồ họa, CLI, API, service account và automation có quyền quản trị.
- [ ] Mỗi giao diện có ID, owner, tài sản đích và phạm vi môi trường.
- [ ] URL, hostname, protocol, port và đường truy cập được ghi nhận.
- [ ] Exposure được xác minh từ cấu hình mạng và danh tính thực tế.
- [ ] Danh tính, MFA, role, quyền hiệu lực và quyền kế thừa được rà soát.
- [ ] Phiên quản trị có thời hạn và khả năng thu hồi phù hợp.
- [ ] Tài khoản khẩn cấp có quy trình bảo vệ, giám sát và rà soát sau sử dụng.
- [ ] Hành động quản trị quan trọng được ghi log và có cảnh báo phù hợp.
- [ ] Giao diện dùng chung và truy cập của bên thứ ba có phạm vi cùng owner rõ ràng.
- [ ] Giao diện cũ hoặc không còn cần thiết có kế hoạch đóng và thu hồi quyền liên quan.
- [ ] Thay đổi endpoint, exposure, role, MFA và audit được theo dõi.
- [ ] Việc kiểm thử có phạm vi, phê duyệt và giới hạn tác động rõ ràng.

## Kết luận

Admin interface inventory giúp tổ chức nhìn thấy các đường quản trị có thể thay đổi cấu hình, quyền, dữ liệu và hoạt động của hệ thống. Danh mục cần bao gồm cả giao diện người dùng lẫn API, CLI, control plane và automation; đồng thời liên kết từng giao diện với owner, tài sản đích, exposure, danh tính, quyền, phiên và nhật ký. Khi kết hợp nhiều nguồn phát hiện, xác minh đường truy cập và theo dõi thay đổi theo vòng đời, đội ngũ có thể ưu tiên gia cố những giao diện có quyền tác động lớn và giảm nguy cơ một điểm quản trị bị lạm dụng để ảnh hưởng toàn hệ thống.
