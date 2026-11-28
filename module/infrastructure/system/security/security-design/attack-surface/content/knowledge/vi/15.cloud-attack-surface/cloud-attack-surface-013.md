# Cloud control plane: bảo vệ mặt phẳng quản trị và điều khiển cloud

Cloud control plane là tập hợp các giao diện, API, dịch vụ và cơ chế quản trị dùng để tạo, cấu hình, phân quyền, giám sát và xóa tài nguyên cloud. Khi quản trị viên tạo VM, thay đổi firewall, cấp IAM role, bật API, cấu hình bucket hoặc triển khai workload, thao tác đó thường đi qua control plane. Các workload sau đó xử lý request và dữ liệu trên **data plane**. Hai mặt phẳng có liên hệ chặt chẽ: control plane quyết định tài nguyên nào tồn tại, ai được truy cập và chính sách nào được áp dụng; data plane thực hiện hoạt động của dịch vụ theo cấu hình đã nhận.

Control plane là một phần có giá trị cao của **cloud attack surface**. Nếu một tài khoản quản trị, service principal, CI/CD identity hoặc API credential có quyền điều khiển bị chiếm đoạt, kẻ tấn công có thể tạo tài nguyên mới, thay đổi network, cấp thêm quyền, đọc secret, sửa log sink hoặc làm gián đoạn dịch vụ. Một lỗi ở control plane có thể ảnh hưởng đồng thời đến nhiều workload, project, account hoặc subscription, vì vậy phạm vi tác động thường rộng hơn một endpoint ứng dụng riêng lẻ.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần kiểm kê control plane như một tập hợp tài sản và đường truy cập có quyền thay đổi trạng thái cloud. Cần xác định ai có thể đăng nhập, API nào có thể gọi, identity nào có quyền đặc biệt, thay đổi nào cần phê duyệt, log nào chứng minh hoạt động đã xảy ra và cách khôi phục khi cấu hình bị sửa trái phép. Mục tiêu là bảo vệ danh tính quản trị, giới hạn quyền thay đổi, duy trì tính toàn vẹn của cấu hình và phát hiện sớm hoạt động điều khiển bất thường.

## 1. Control plane là gì?

Control plane là lớp quản lý trạng thái và cấu hình của nền tảng cloud. Nó cung cấp giao diện cho con người, hệ thống tự động và dịch vụ nền tảng để tạo, cập nhật, đọc hoặc xóa resource. Tùy nhà cung cấp, control plane có thể gồm web console, CLI, SDK, REST/gRPC API, identity service, resource manager, policy engine, deployment service và các API quản trị riêng của từng sản phẩm.

Ví dụ thao tác thuộc control plane:

- Tạo hoặc xóa project, account, subscription, folder, resource group hay network.
- Tạo VM, cluster, bucket, database, function hoặc load balancer.
- Thay đổi IAM policy, service account, role assignment hoặc trust relationship.
- Sửa firewall rule, route, DNS, public endpoint hoặc egress policy.
- Bật/tắt API, service, feature hoặc region.
- Tạo, rotate, disable hoặc thay đổi quyền của secret và encryption key.
- Cấu hình backup, retention, logging, alert, cache hoặc security policy.
- Triển khai workload qua IaC, pipeline hoặc managed deployment service.
- Thay đổi billing, quota, budget, organization policy và guardrail.

Control plane thường quản lý **desired state**: trạng thái tài nguyên mà người vận hành muốn nền tảng duy trì. Một số dịch vụ có controller liên tục đối chiếu trạng thái thực tế với desired state và tự sửa drift. Vì vậy, một thay đổi control plane có thể được thực thi ngay, được đồng bộ sau đó hoặc tạo ra một chuỗi thao tác tự động ở nhiều thành phần.

## 2. Phân biệt control plane và data plane

Data plane là lớp xử lý lưu lượng hoặc dữ liệu thực tế của dịch vụ. Ví dụ, control plane tạo một bucket và cấu hình quyền; data plane nhận thao tác đọc/ghi object. Control plane tạo một load balancer và listener; data plane chuyển tiếp request. Control plane cấu hình database instance; data plane xử lý query.

| Tiêu chí | Control plane | Data plane |
|---|---|---|
| Mục đích | Quản lý tài nguyên, cấu hình, quyền và chính sách | Xử lý request, kết nối, dữ liệu và workload |
| Giao diện | Console, CLI, SDK, management API, IaC và policy engine | Endpoint ứng dụng, database protocol, object API, network listener |
| Danh tính thường gặp | Admin, operator, automation identity, service principal | End user, application identity, workload identity, database user |
| Tác động điển hình | Tạo/xóa resource, đổi IAM, route, firewall, key hoặc logging | Đọc/ghi dữ liệu, gọi API, xử lý giao dịch, truyền tải nội dung |
| Rủi ro | Chiếm quyền quản trị, policy tampering, privilege escalation, resource hijack | Data exposure, injection, abuse, service disruption và unauthorized access |
| Bằng chứng | Audit event, configuration history, deployment record, IAM change | Access log, application log, data access event, flow log |

Ranh giới này mang tính chức năng; không phải mọi nhà cung cấp đều triển khai hai mặt phẳng trên hạ tầng vật lý tách biệt. Một API có thể vừa đọc trạng thái quản lý vừa thực hiện thao tác liên quan đến dữ liệu. Một workload cũng có thể gọi control-plane API để tự điều chỉnh cấu hình. Khi thiết kế bảo mật, cần phân loại theo quyền và tác động của thao tác thay vì chỉ dựa vào tên API.

### 2.1. Ví dụ một thao tác đi qua hai mặt phẳng

Khi một nhóm triển khai ứng dụng:

1. Pipeline xác thực với cloud control plane bằng workload identity hoặc service principal.
2. Pipeline gọi API để tạo hoặc cập nhật cluster, service, IAM binding và network rule.
3. Control plane lưu desired state và điều phối tài nguyên nền tảng.
4. Workload được khởi chạy và nhận danh tính runtime.
5. Client gọi endpoint của ứng dụng trên data plane.
6. Ứng dụng đọc/ghi database và object storage theo quyền runtime.

Nếu pipeline identity bị chiếm đoạt, attacker có thể thay đổi bước 2 để tạo workload độc hại hoặc cấp quyền rộng. Nếu workload identity bị chiếm đoạt, attacker có thể khai thác quyền data plane và, nếu được cấp quyền quản trị, tiếp tục gọi control-plane API. Vì thế, cần tách quyền triển khai khỏi quyền runtime và giới hạn khả năng một identity chuyển từ data plane sang control plane.

## 3. Những thành phần tạo nên control plane attack surface

Control plane không chỉ là trang web quản trị. Nó gồm các thành phần và kết nối hỗ trợ thao tác quản lý.

| Thành phần | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Management console | Web portal của nhà cung cấp | MFA, session, device policy, phishing resistance và admin role được kiểm soát ra sao? |
| Management API | Resource, IAM, network, storage và key API | API nào có thể gọi? Token có audience/scope phù hợp không? Có audit không? |
| CLI/SDK | Công cụ vận hành và automation | Credential lưu ở đâu? Profile/credential cache có bị chia sẻ không? |
| Identity provider | Cloud IAM, SSO, federation, directory | Ai có thể cấp danh tính, thay đổi group, trust hoặc MFA policy? |
| Policy engine | IAM evaluation, organization policy, SCP, Azure Policy | Policy nào được kế thừa? Ai có thể sửa hoặc tạo ngoại lệ? |
| Resource manager | Project/account/subscription/folder APIs | Ai có thể tạo, chuyển, suspend hoặc xóa đơn vị quản lý? |
| Deployment service | IaC runner, template engine, managed deployment | Pipeline có quyền gì và artifact có được xác minh không? |
| Secrets/key management | Secret manager, KMS, certificate manager | Ai có thể đọc secret, dùng key hoặc thay đổi key policy? |
| Audit/config history | Admin activity, activity log, configuration history | Log có đầy đủ, độc lập và chống sửa/xóa không? |
| Admin network/access gateway | VPN, bastion, identity-aware proxy | Đường truy cập quản trị có bị public hoặc dùng chung không? |
| Billing/quota | Billing API, budget, quota controls | Ai có thể tạo chi phí lớn hoặc vô hiệu hóa cảnh báo? |

Một số dịch vụ cloud được nhà cung cấp vận hành hoàn toàn; khách hàng không truy cập máy chủ control plane bên dưới. Dù vậy, khách hàng vẫn quản lý identity, policy, API, cấu hình và quyền truy cập vào các giao diện mà nhà cung cấp công bố. Inventory nên tập trung vào những điểm khách hàng có thể cấu hình, gọi hoặc cấp quyền.

## 4. Control plane theo nhà cung cấp

Tên gọi và cấu trúc quản trị khác nhau giữa các nền tảng. Các khái niệm sau chỉ là bản đồ định hướng; cần kiểm tra tài liệu và cấu hình thực tế của nhà cung cấp.

| Nền tảng | Một số thành phần quản trị | Phạm vi cần rà soát |
|---|---|---|
| Google Cloud | Cloud Console, `gcloud`, Google Cloud APIs, Cloud Resource Manager, IAM, Organization Policy, Cloud Audit Logs | Organization/folder/project, service account, IAM policy, API enablement, service agent và audit config |
| AWS | AWS Management Console, CLI/SDK, AWS APIs, IAM, Organizations, Control Tower và service control policies | Organization/OU/account, role trust, permission policy, access key, CloudTrail và service control policy |
| Microsoft Azure | Azure Portal, CLI/PowerShell, Resource Manager APIs, Microsoft Entra ID, management groups, Azure Policy và Activity Log | Tenant, management group, subscription, resource group, role assignment, service principal và diagnostic settings |

Không nên coi role, policy hoặc hierarchy của các nhà cung cấp là tương đương từng-một. Ví dụ, một AWS account là ranh giới quản trị quan trọng; Google Cloud project và Azure subscription có cơ chế riêng. Khi review đa cloud, chuẩn hóa theo câu hỏi: principal nào có thể làm gì, trên tài nguyên nào, qua API nào, với điều kiện nào và sự kiện đó được ghi ở đâu?

## 5. Danh tính có quyền điều khiển cloud

Control plane thường được bảo vệ bằng IAM. Một identity có thể là con người, group, service account, managed identity, service principal, federated workload hoặc service agent. Rủi ro phụ thuộc vào quyền thực tế, cách credential được cấp và phạm vi resource có thể tác động.

### 5.1. Phân loại identity

- **Human administrator:** quản trị viên đăng nhập bằng SSO hoặc tài khoản cloud trực tiếp.
- **Operator:** người vận hành có quyền triển khai, xem log, restart workload hoặc thay đổi cấu hình giới hạn.
- **Security auditor:** người đọc policy, log và finding nhưng không có quyền sửa.
- **CI/CD identity:** pipeline tạo hoặc cập nhật hạ tầng và ứng dụng.
- **Workload identity:** ứng dụng hoặc service chạy trong cloud gọi management API.
- **External/federated identity:** principal từ IdP, đối tác hoặc hệ thống ngoài được tin cậy theo federation.
- **Service agent:** danh tính do nền tảng tạo để managed service thực hiện tác vụ.
- **Break-glass identity:** tài khoản khẩn cấp dùng khi đường SSO hoặc quản trị thông thường gặp sự cố.

Không nên gom tất cả vào một nhóm “admin”. Mỗi loại cần mục đích, owner, credential, scope, thời hạn và quy trình review riêng.

### 5.2. Least privilege cho control plane

Quyền quản trị cần được tách theo hành động và phạm vi. Một developer có thể cần triển khai một service nhưng không cần thay đổi organization policy, IAM của toàn project hoặc billing. Một security auditor cần đọc log nhưng không cần xóa log sink. Một pipeline có thể cần cập nhật một nhóm tài nguyên nhưng không cần tạo principal mới hoặc cấp quyền cho chính nó.

Các nguyên tắc:

- Dùng role có phạm vi hẹp theo nhiệm vụ và resource.
- Tách quyền đọc, triển khai, quản trị IAM, quản trị network, quản trị key và quản trị audit.
- Tránh quyền Owner/Administrator toàn account/project cho công việc thường ngày.
- Giới hạn quyền tạo role, sửa policy, cấp token và impersonate identity.
- Dùng group được quản lý thay vì gán quyền trực tiếp không có owner.
- Rà soát quyền kế thừa từ organization, folder, OU, management group hoặc subscription.
- Dùng thời hạn hoặc just-in-time access cho quyền đặc quyền khi nền tảng hỗ trợ.
- Thu hồi quyền ngay khi nhiệm vụ, hợp đồng hoặc vòng đời workload kết thúc.

### 5.3. MFA và xác thực chống phishing

Tài khoản có quyền điều khiển cloud cần MFA. Với quyền cao, ưu tiên phương thức chống phishing như security key hoặc passkey được quản lý theo chính sách tổ chức. OTP qua SMS hoặc mã một lần có thể giảm rủi ro so với mật khẩu đơn lẻ nhưng vẫn có thể bị phishing hoặc chuyển tiếp thời gian thực.

MFA không thay thế session security, device posture, risk-based sign-in hoặc least privilege. Cần bảo vệ quy trình khôi phục MFA, đăng ký thiết bị mới, thay đổi phương thức xác thực và helpdesk reset vì đây có thể là đường vòng vào tài khoản quản trị.

### 5.4. Tài khoản break-glass

Break-glass identity cần tồn tại để khôi phục quản trị khi SSO/IdP gặp sự cố, nhưng không nên là tài khoản dùng hằng ngày. Bảo vệ bằng credential lưu trữ an toàn, MFA mạnh, quyền tối thiểu cần thiết, cảnh báo mỗi lần sử dụng và quy trình kiểm tra sau sự kiện. Kiểm tra định kỳ khả năng truy cập mà không để credential bị dùng rộng rãi.

## 6. Credential và token cho management API

Console, CLI, SDK và automation thường dùng access token, refresh token, client secret, certificate hoặc key để gọi management API. Token là credential có thể mang quyền đáng kể; cần bảo vệ như secret.

### 6.1. Ưu tiên credential ngắn hạn

Ưu tiên SSO, workload identity federation, managed identity hoặc cơ chế cấp token ngắn hạn thay cho access key dài hạn. Credential ngắn hạn giảm thời gian một secret bị lộ có thể được sử dụng, nhưng vẫn cần scope, audience, issuer, subject và permission được kiểm tra chặt.

Với workload federation:

- Chỉ tin issuer đã xác minh.
- Giới hạn subject/repository/branch/environment hoặc workload attribute theo mục đích.
- Kiểm tra audience và token lifetime.
- Không cho mọi workload cùng một trust condition rộng.
- Rà soát ai có thể sửa federation configuration hoặc identity provider.
- Ghi audit khi trust relationship thay đổi.

### 6.2. API key và access key dài hạn

Nếu nền tảng hoặc tích hợp buộc dùng key tĩnh:

- Gán key cho một identity và workload cụ thể.
- Lưu trong secret manager, không commit vào repository hoặc image.
- Giới hạn quyền và phạm vi API.
- Có owner, ngày tạo, ngày review và rotation/revocation process.
- Theo dõi last-used, nguồn sử dụng và hoạt động bất thường.
- Không ghi token/key vào shell history, debug output hoặc CI log.
- Thu hồi key cũ sau khi xác minh client đã chuyển sang credential mới.

Không lưu giá trị credential trong cloud inventory hoặc audit report. Dùng key ID, fingerprint, secret reference và trạng thái.

### 6.3. Token scope và audience

Một token hợp lệ về chữ ký hoặc issuer chưa chắc phù hợp với API đang gọi. Resource server cần xác minh issuer, audience, expiry, not-before, signature/key rotation và permission/scope. Token được cấp cho một API không nên được chấp nhận ở API khác chỉ vì cùng một identity provider phát hành.

Với JWT, không chỉ decode payload rồi tin claim. Phải xác minh chữ ký bằng key tin cậy và kiểm tra claim theo hợp đồng. Với opaque token, dùng introspection hoặc cơ chế xác minh được nhà cung cấp quy định. Tránh chấp nhận token không có audience hoặc scope rõ ràng khi hệ thống yêu cầu chúng.

## 7. Bảo vệ management API và giao diện quản trị

Management API có thể tạo hoặc thay đổi tài nguyên, IAM, network, secret và logging. API cần được bảo vệ ở nhiều lớp:

- Authentication mạnh và xác minh token đầy đủ.
- Authorization theo action, resource, scope và điều kiện.
- Kiểm soát nguồn truy cập quản trị khi nền tảng hỗ trợ, nhưng không dùng IP allowlist thay cho identity.
- TLS và certificate validation.
- Rate limit, quota, request size và timeout cho API phù hợp.
- Audit event cho hành động thành công và thất bại quan trọng.
- Từ chối request không hợp lệ, API version cũ hoặc field quản trị không được hỗ trợ.
- Tách API public cho workload khỏi API quản trị khi sản phẩm có lựa chọn.
- Bảo vệ endpoint metadata, discovery và debug để không tiết lộ thông tin không cần thiết.

Không phải mọi management API đều có thể giới hạn bằng private network; nhiều control plane API là dịch vụ public của nhà cung cấp và dựa vào IAM/token. Trong trường hợp đó, cần bảo vệ identity, điều kiện truy cập, device posture, federation trust và audit. Nếu có private endpoint hoặc private service access, cần đánh giá cả DNS, route và quyền truy cập mạng tương ứng.

### 7.1. Console và session quản trị

Console thường dùng session cookie và browser session. Áp dụng MFA, session timeout phù hợp, reauthentication cho hành động nhạy cảm, device policy, secure cookie và bảo vệ trình duyệt quản trị. Tránh dùng profile trình duyệt admin cho duyệt web thông thường hoặc cài extension không được phê duyệt.

Quản lý session cần bao gồm đăng xuất, thu hồi session khi nhân sự rời tổ chức, phát hiện đăng nhập bất thường và bảo vệ luồng khôi phục tài khoản. Một session quản trị đang hoạt động có thể đủ để gọi nhiều API mà không cần nhập lại mật khẩu.

## 8. Policy, guardrail và cấu hình bảo vệ

Cloud control plane cho phép định nghĩa policy ở nhiều cấp. Policy có thể ngăn tạo public IP, giới hạn region, cấm service account key, yêu cầu encryption, giới hạn external sharing hoặc quy định cách tạo resource.

Ví dụ guardrail:

- Chỉ cho phép deploy vào region được phê duyệt.
- Chặn public access cho bucket chứa dữ liệu nội bộ.
- Hạn chế tạo service account key dài hạn.
- Bắt buộc bật audit hoặc export log.
- Hạn chế public IP và port quản trị.
- Yêu cầu encryption key hoặc TLS profile theo chuẩn.
- Giới hạn principal bên ngoài organization.
- Ngăn xóa hoặc thay đổi log sink và security control quan trọng.
- Bắt buộc label/owner cho project hoặc resource mới.

### 8.1. Policy inheritance và ngoại lệ

Policy có thể được áp dụng ở organization, folder, account, subscription, project hoặc resource. Cần hiểu quy tắc kế thừa, deny/allow precedence, condition và ngoại lệ của từng nhà cung cấp. Một policy ở cấp thấp không nhất thiết có thể nới lỏng policy cấp cao.

Ngoại lệ cần owner, lý do, phạm vi resource, thời hạn và biện pháp bù trừ. Không tạo ngoại lệ rộng chỉ để giải quyết một workload; ưu tiên exception theo resource hoặc service cụ thể.

### 8.2. Policy drift

Drift xảy ra khi cấu hình thực tế khác baseline hoặc IaC. Drift có thể do thao tác console, automation khác, emergency change hoặc thay đổi mặc định của nhà cung cấp. Cần so sánh định kỳ effective policy với desired state, phân loại thay đổi và xử lý theo mức độ rủi ro.

Không tự động rollback mọi drift mà không xác minh nguyên nhân; một thay đổi có thể là emergency fix hợp lệ. Nhưng drift ở IAM, public exposure, logging hoặc key policy cần được phát hiện nhanh và có audit.

## 9. Quản lý thay đổi control plane

Thay đổi control plane có thể tạo tác động rộng, vì vậy quy trình thay đổi cần phân biệt thao tác thường, thao tác đặc quyền và thao tác phá hủy.

Một quy trình quản lý thay đổi:

1. Xác định mục đích, tài nguyên và phạm vi ảnh hưởng.
2. Kiểm tra dependency, trust relationship và dữ liệu liên quan.
3. Tạo plan/diff có thể review trước khi áp dụng.
4. Đánh giá quyền cần dùng và dùng identity riêng cho thay đổi.
5. Yêu cầu approval hoặc separation of duties cho thay đổi rủi ro cao.
6. Thực hiện trong cửa sổ thay đổi phù hợp, có rollback hoặc recovery plan.
7. Xác minh trạng thái sau thay đổi và kiểm tra security control còn hiệu lực.
8. Ghi audit, ticket, người phê duyệt và kết quả.
9. Cập nhật inventory, diagram và IaC để phản ánh trạng thái mới.

Thay đổi rủi ro cao thường gồm: cấp quyền Owner/Admin, sửa trust policy, thay đổi public exposure, tắt logging, đổi KMS key policy, xóa backup, thay route/eBGP/VPN, thay DNS production hoặc xóa resource quan trọng. Những thay đổi này cần kiểm tra tác động và approval theo chính sách tổ chức.

## 10. IaC và automation là một phần của control plane

Infrastructure as Code (IaC) và pipeline tự động gọi control-plane API để tạo hoặc sửa tài nguyên. Chúng là một control path có thể mở rộng quyền trên nhiều môi trường. Nếu runner, state file, provider credential hoặc module dùng chung bị xâm phạm, attacker có thể thực hiện thay đổi quy mô lớn.

Các kiểm soát:

- Dùng identity riêng cho từng pipeline, repository và môi trường.
- Ưu tiên OIDC/workload federation hoặc credential ngắn hạn.
- Giới hạn quyền theo resource và action; tách plan, apply, IAM admin và production deployment.
- Review plan/diff trước khi apply thay đổi nhạy cảm.
- Dùng branch protection, code review và approval bắt buộc cho production.
- Pin provider/module version và kiểm tra nguồn module.
- Bảo vệ IaC state backend bằng IAM, encryption, versioning và audit.
- Không lưu secret trong plaintext variable hoặc state nếu có giải pháp secret reference phù hợp.
- Dùng policy-as-code để chặn public exposure, quyền rộng và cấu hình không đạt baseline.
- Phát hiện drift giữa cloud thực tế và IaC.
- Ghi lại commit, pipeline run ID, identity, approval và deployment result.

Không coi việc mọi thay đổi đều đi qua IaC là mặc định đúng. Console, service API, auto-remediation và managed service có thể thay đổi trạng thái. Cần inventory từ cloud control plane để đối chiếu với repository.

## 11. Service agent và quyền tự động của nền tảng

Managed service có thể tạo service agent hoặc service principal để thực hiện tác vụ thay mặt người dùng, ví dụ đọc artifact, ghi log, quản lý network hoặc truy cập storage. Các identity này đôi khi có quyền rộng theo thiết kế của dịch vụ.

Khi review:

- Xác định service agent nào được tạo và dịch vụ nào sở hữu.
- Kiểm tra permission được cấp tự động và phạm vi resource.
- Không xóa hoặc thu hẹp quyền service agent chỉ dựa trên tên lạ; xác minh dependency trước.
- Kiểm tra ai có thể impersonate hoặc thay đổi quyền của service agent.
- Rà soát service agent của API không còn dùng và tài nguyên đã xóa.
- Ghi nhận hoạt động service agent trong audit log khi nền tảng hỗ trợ.
- Tách service agent theo project/account nếu kiến trúc cho phép.

Một service agent bị cấp quyền vượt nhu cầu hoặc được impersonate ngoài dự kiến có thể trở thành đường mở rộng quyền. Tuy nhiên, một số quyền nền tảng là cần thiết để managed service hoạt động; cần dựa trên tài liệu nhà cung cấp và bằng chứng sử dụng.

## 12. Bảo vệ audit log và configuration history

Control plane cần để lại bằng chứng về ai đã thực hiện thao tác gì, vào lúc nào, trên resource nào và kết quả ra sao. Nếu attacker có thể sửa hoặc xóa log cùng với cấu hình, việc điều tra sẽ khó hơn.

### 12.1. Các loại sự kiện cần ghi

- Đăng nhập, MFA, thay đổi session và thay đổi phương thức xác thực quản trị.
- Tạo, xóa, chuyển hoặc suspend project/account/subscription/resource.
- Thêm/xóa IAM binding, role, group, service account, federation trust và credential.
- Thay đổi firewall, route, DNS, load balancer, public endpoint và egress policy.
- Bật/tắt API, service, feature và region.
- Đọc/ghi secret, dùng/rotate/disable/destroy KMS key theo khả năng audit của dịch vụ.
- Thay đổi bucket/database policy, backup, snapshot, export và retention.
- Thay đổi logging, alert, security posture và policy exception.
- Thay đổi billing, quota, budget và resource limit.
- Thao tác từ CLI/SDK, IaC pipeline, console và automation service.

### 12.2. Bảo vệ tính toàn vẹn log

- Gửi audit log quan trọng đến account/project security riêng.
- Tách quyền tạo log, đọc log, thay đổi sink, sửa retention và xóa log.
- Dùng storage retention lock/immutability khi phù hợp với yêu cầu pháp lý và vận hành.
- Giám sát thay đổi log configuration và export destination.
- Đồng bộ thời gian, lưu principal, source, request ID, resource ID và result.
- Giới hạn quyền quản trị có thể xóa cả resource và bằng chứng.
- Kiểm tra log coverage của từng service; data access log có thể cần bật riêng.
- Bảo vệ log export, SIEM connector và credential tích hợp.

Không phải mọi dịch vụ đều ghi mọi thao tác hoặc mọi lần đọc dữ liệu mặc định. Hãy xác minh loại audit log, trạng thái bật, retention, phí và giới hạn của từng dịch vụ. Không log secret value, private key, token hoặc request body nhạy cảm nếu không có yêu cầu và kiểm soát đặc biệt.

## 13. Phát hiện hoạt động control plane bất thường

Một sự kiện đơn lẻ có thể là hoạt động vận hành hợp lệ. Cần kết hợp principal, thời điểm, nguồn, loại thao tác, resource, lịch thay đổi và hành vi trước đó để xác định bất thường.

Các tín hiệu cần theo dõi:

- Tài khoản quản trị đăng nhập từ thiết bị, vị trí hoặc phương thức xác thực chưa từng xuất hiện.
- MFA bị tắt, reset, bypass hoặc thêm phương thức mới bất thường.
- Tạo access key, service account key hoặc federation trust mới.
- Cấp role quản trị, wildcard permission hoặc quyền impersonation.
- Tạo project/account/subscription, public endpoint hoặc workload mới ngoài quy trình.
- Sửa firewall/route/DNS để mở đường đến dịch vụ nội bộ.
- Tắt audit, xóa sink, giảm retention hoặc thay đổi alert.
- Thay đổi KMS policy, disable key hoặc lên lịch destroy key.
- Tạo snapshot/export hoặc copy dữ liệu đến vùng khác.
- Tạo resource ở region chưa dùng hoặc tăng quota bất thường.
- Pipeline deploy từ branch, runner, identity hoặc artifact ngoài baseline.
- Thay đổi organization policy, SCP, management group policy hoặc guardrail.
- Nhiều API call quản trị trong thời gian ngắn hoặc nhiều lỗi authorization.

Nên có baseline theo loại identity và workload. Ví dụ pipeline deployment thường chỉ sửa một nhóm resource trong cửa sổ triển khai; nếu pipeline bắt đầu cấp IAM role hoặc tạo access key, đó là thay đổi hành vi cần điều tra.

## 14. Attack path thường gặp trong control plane

### 14.1. Tài khoản admin bị phishing

Attacker chiếm session hoặc credential của quản trị viên, sau đó dùng console/API để tạo identity mới, cấp quyền và thay đổi logging. Nếu admin có quyền toàn organization và không có just-in-time access, phạm vi ảnh hưởng có thể bao gồm nhiều project hoặc account.

Giảm rủi ro bằng MFA chống phishing, device posture, session protection, quyền admin tạm thời, approval cho thay đổi nhạy cảm, audit độc lập và quy trình thu hồi session nhanh.

### 14.2. CI/CD identity quá quyền

Pipeline dùng một service principal có quyền quản trị cả development và production. Attacker sửa workflow hoặc chiếm runner để gọi management API, tạo workload và lấy dữ liệu.

Giảm rủi ro bằng identity riêng theo repository/environment, federation token ngắn hạn, branch protection, plan approval, giới hạn resource/action và tách deploy khỏi IAM administration.

### 14.3. Workload runtime có quyền gọi control plane

Một ứng dụng bị khai thác có thể lấy token từ managed identity hoặc metadata service. Nếu identity runtime có quyền sửa firewall, cấp role hoặc tạo credential, attacker có thể biến lỗi data plane thành compromise control plane.

Giảm rủi ro bằng cách tách runtime identity khỏi deployment identity, không cấp quyền quản trị cho ứng dụng, giới hạn token audience/scope và theo dõi management API call từ workload.

### 14.4. Policy hoặc audit bị vô hiệu hóa

Principal có quyền cao sửa organization policy, tắt audit hoặc xóa log sink trước khi tạo tài nguyên public. Nếu log và policy cùng nằm trong một phạm vi quản trị mà principal có thể kiểm soát, attacker có thể che giấu hành vi.

Giảm rủi ro bằng cách tách security/logging account, dùng deny/guardrail ở cấp cao, hạn chế quyền thay đổi audit, alert ngoài băng và review mọi thay đổi policy/logging.

### 14.5. Federation trust quá rộng

Một trust policy chấp nhận token từ issuer hoặc repository quá rộng có thể cho workload ngoài dự kiến nhận cloud credential. Nếu identity đó có quyền quản trị, một thay đổi ở hệ thống CI bên ngoài có thể trở thành đường vào control plane.

Giảm rủi ro bằng cách giới hạn issuer, subject, audience, branch, environment và claim; bảo vệ cấu hình federation và kiểm tra token exchange event.

## 15. Quản lý sự cố control plane

Khi nghi ngờ control plane bị xâm phạm, cần ưu tiên ngăn thay đổi trái phép và bảo toàn bằng chứng.

Một quy trình phản ứng:

1. Xác định principal, token/session, API, resource và khoảng thời gian nghi ngờ.
2. Thu thập audit log, identity log, pipeline log, configuration history và network telemetry từ nơi lưu độc lập.
3. Thu hồi session/token/key bị ảnh hưởng; vô hiệu hóa identity hoặc trust relationship khi cần theo quy trình.
4. Chặn hoặc giới hạn quyền quản trị đáng ngờ, có phối hợp với owner để tránh làm sập dịch vụ.
5. Kiểm tra thay đổi IAM, service account, federation, firewall, route, public exposure, secret, KMS, backup và logging.
6. Xác định resource được tạo mới, dữ liệu bị truy cập/export và các đường truy cập tồn tại sau khi credential bị thu hồi.
7. Khôi phục cấu hình từ nguồn đã xác minh, IaC hoặc backup sạch; không tự động áp dụng state chưa được kiểm tra.
8. Kiểm tra workload, image, pipeline và runtime identity có bị cài cắm hoặc thay đổi không.
9. Xác minh audit, alert và guardrail đã hoạt động trở lại.
10. Cập nhật inventory, attack path, owner và biện pháp ngăn tái diễn.

Thu hồi một key không đủ nếu attacker đã tạo identity khác, thêm credential mới hoặc thay đổi trust policy. Cần rà soát các persistence mechanism và quyền được cấp trong thời gian compromise.

## 16. Inventory cho cloud control plane

Một inventory control plane cần nối identity, API, policy, resource và audit evidence:

| Trường | Nội dung cần ghi |
|---|---|
| Control plane ID | Định danh nền tảng/tenant/organization/account/project |
| Provider and hierarchy | Nhà cung cấp, organization, OU, folder, subscription và project liên quan |
| Management endpoints | Console, API endpoint, CLI/SDK path và private/public access model |
| Identity provider | SSO, IdP, federation issuer và trust configuration |
| Privileged principals | Admin, operator, service principal, service account, service agent và break-glass |
| Roles/permissions | Role, scope, condition, inherited binding và permission đặc biệt |
| Credential model | MFA, session, token lifetime, federation, key ID và secret reference |
| API/service inventory | API được bật, service agent, version và owner |
| Policy/guardrails | IAM, organization policy, SCP, Azure Policy, exception và inheritance |
| Change path | Console, CLI, IaC, CI/CD, automation và approval workflow |
| Critical resources | IAM, network, KMS, secret, logging, backup, billing và public endpoint |
| Audit coverage | Admin event, data access, identity event, log sink, retention và access control |
| Network boundary | Admin access path, private endpoint, egress và direct access constraints |
| Recovery | Break-glass, rollback, backup, key recovery và incident owner |
| Evidence/review | Config reference, audit sample, test result, owner và review date |

Inventory không lưu token, private key hoặc secret value. Dùng identity ID, key fingerprint, secret reference, policy version và link đến hệ thống quản lý chính thức.

## 17. Baseline bảo vệ control plane

Baseline cần phù hợp nhà cung cấp và mức độ nhạy cảm, nhưng có thể bắt đầu từ các nhóm sau:

| Miền | Baseline khuyến nghị |
|---|---|
| Human access | SSO, MFA chống phishing cho admin, device policy và session timeout |
| Privileged access | Least privilege, JIT/PIM khi có, approval và separation of duties |
| Break-glass | Credential bảo vệ riêng, quyền giới hạn, alert và test định kỳ |
| Automation | Identity riêng theo pipeline/workload, federation và token ngắn hạn |
| Management API | Token validation, scope/audience, TLS, authorization và audit |
| Policy | Guardrail cấp cao, exception có thời hạn và policy drift detection |
| Change management | Plan/diff, review, approval, rollback và evidence |
| Secrets/keys | Secret manager, key admin tách biệt, rotation và access audit |
| Logging | Audit export độc lập, retention, quyền xóa hạn chế và alert ngoài băng |
| Network | Admin path hạn chế, private endpoint khi phù hợp, egress control và origin restriction |
| IaC/CI/CD | Branch protection, artifact provenance, state protection và identity giới hạn |
| Monitoring | Alert cho IAM, logging, key, network, public exposure và resource creation |
| Recovery | Quy trình thu hồi credential, phục hồi policy và xác minh persistence |

Baseline nên được triển khai bằng policy-as-code, configuration management hoặc workflow tự động. Ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ.

## 18. Quy trình review control plane có kiểm soát

Một đợt review có thể thực hiện theo các bước:

1. **Chốt phạm vi:** xác định tenant/organization/account/subscription/project, control API, console, identity provider và môi trường.
2. **Lập sơ đồ quản trị:** nối admin, IdP, management API, automation, policy engine, resource manager và audit sink.
3. **Kiểm kê principal:** người dùng, group, service identity, federation, service agent và break-glass.
4. **Đánh giá quyền hiệu lực:** kiểm tra role trực tiếp, quyền kế thừa, resource policy, impersonation và token scope.
5. **Kiểm tra credential:** MFA, session, key tĩnh, federation claim, token lifetime, secret storage và rotation.
6. **Kiểm tra API exposure:** endpoint quản trị, network path, TLS, private access và authorization.
7. **Kiểm tra guardrail:** policy cấp cao, exception, deny/allow behavior và drift.
8. **Kiểm tra change path:** console, CLI, IaC, pipeline, approval và quyền runner.
9. **Kiểm tra audit integrity:** coverage, sink, retention, access, export và khả năng phát hiện việc tắt log.
10. **Mô hình hóa attack path:** credential → management API → IAM/policy → resource/network/data/log.
11. **Ưu tiên remediation:** xử lý identity đặc quyền, federation rộng, audit tampering, runtime-to-control-plane và public management path.
12. **Xác minh lại:** kiểm tra effective access và trạng thái resource sau thay đổi; cập nhật inventory và bằng chứng.

Ưu tiên thao tác đọc metadata, policy analyzer và audit review. Chỉ thực hiện thay đổi thử nghiệm trên môi trường được phép; không tự cấp quyền, tạo resource, tắt log hoặc sửa policy production khi chưa có phê duyệt và kế hoạch rollback.

## 19. Ví dụ: tách quyền triển khai khỏi quyền vận hành runtime

Một nhóm có ứng dụng chạy trên cloud. Ban đầu, cùng một service account được dùng trong pipeline triển khai và gắn vào workload production. Service account có quyền tạo VM, sửa IAM, đọc secret và truy cập database để pipeline có thể hoàn tất mọi bước tự động.

Review cho thấy nếu ứng dụng runtime bị khai thác, attacker có thể dùng chính identity đó gọi control-plane API để thay đổi IAM hoặc tạo tài nguyên mới. Nếu pipeline bị chiếm, attacker cũng có thể truy cập dữ liệu production bằng quyền runtime.

Thiết kế cải thiện:

- Tạo deployment identity riêng cho pipeline và runtime identity riêng cho ứng dụng.
- Deployment identity chỉ có quyền cập nhật nhóm resource cần thiết; thay đổi IAM hoặc network đặc quyền cần approval riêng.
- Dùng federation từ CI provider với điều kiện repository, branch và environment cụ thể; token có lifetime ngắn.
- Runtime identity chỉ có quyền đọc/ghi dữ liệu ứng dụng cần, không có quyền tạo resource hoặc sửa policy.
- Tách secret cho deployment và runtime; không chia sẻ credential giữa hai mặt phẳng.
- Bật audit cho management API và data access; gửi log quan trọng đến security project riêng.
- Alert khi runtime identity gọi API quản trị hoặc pipeline identity truy cập dữ liệu ứng dụng ngoài baseline.
- Định kỳ review quyền hiệu lực và xóa identity/permission không còn cần.

Sau khi tách, compromise runtime không mặc nhiên cấp quyền triển khai hạ tầng. Compromise pipeline vẫn là rủi ro đáng kể, nhưng phạm vi quyền và khả năng truy cập dữ liệu đã được giới hạn rõ hơn.

## 20. Checklist kiểm thử và xác minh

Thực hiện trên tenant/project thử nghiệm hoặc bằng thao tác đọc được phê duyệt:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Admin đăng nhập không có MFA theo policy | Bị yêu cầu MFA hoặc bị chặn |
| Operator cần deploy một service | Không có quyền sửa organization policy hoặc toàn bộ IAM |
| Runtime identity gọi API tạo resource | Bị từ chối nếu không thuộc chức năng được phép |
| Pipeline identity truy cập dữ liệu production | Bị từ chối nếu quyền đó không cần cho deployment |
| Federation token từ branch/repository ngoài allowlist | Không được exchange thành cloud credential |
| Token có audience/scope không phù hợp | Management API từ chối |
| Principal cố impersonate admin identity | Bị từ chối và có audit event |
| Thay đổi IAM/public exposure/log sink | Có approval/audit/alert theo policy |
| Tắt audit hoặc giảm retention | Bị ngăn hoặc phát cảnh báo độc lập |
| Policy drift so với baseline | Được phát hiện và gán owner xử lý |
| Direct management endpoint từ mạng không được phép | Bị chặn theo access model |
| Break-glass identity được sử dụng | Có cảnh báo, audit và review sau sự kiện |
| Key tĩnh không có owner/last-used | Được phát hiện và xử lý theo vòng đời |
| Resource mới ngoài IaC | Được phát hiện qua cloud inventory/audit |
| Log có credential hoặc secret | Không được ghi; redaction được xác minh |
| Recovery sau credential compromise | Session/key/trust và persistence được rà soát đầy đủ |

Lưu principal ID, API/action, resource ID, policy version, request ID, thời điểm và kết quả. Không lưu token, private key hoặc dữ liệu nhạy cảm vào báo cáo. Kiểm tra cả thao tác hợp lệ để bảo đảm guardrail không chặn quy trình nghiệp vụ cần thiết.

## 21. Sai lầm thường gặp

- **Coi control plane chỉ là web console:** CLI, SDK, API, IaC, federation và service agent đều có thể thay đổi tài nguyên.
- **Dùng một identity cho deploy và runtime:** biến compromise ở một mặt phẳng thành quyền ở mặt phẳng còn lại.
- **Cấp quyền admin rộng cho automation:** một pipeline bị chiếm có thể ảnh hưởng nhiều project/account.
- **Chỉ bật MFA cho người dùng thường:** admin và break-glass cũng cần xác thực mạnh, quy trình khôi phục an toàn.
- **Tin token chỉ vì chữ ký hợp lệ:** vẫn phải kiểm tra issuer, audience, expiry, scope và permission.
- **Tin private network là đủ:** nhiều management API là dịch vụ public được bảo vệ bằng IAM; workload nội bộ vẫn có thể bị xâm phạm.
- **Không xem quyền kế thừa:** policy ở cấp organization/folder/OU có thể cấp quyền rộng hơn dự kiến.
- **Không kiểm soát federation trust:** issuer/subject quá rộng có thể cho workload ngoài dự kiến nhận credential.
- **Cho runtime identity quyền sửa IAM hoặc firewall:** mở đường từ lỗi ứng dụng đến compromise control plane.
- **Để cùng một admin sửa cả resource và audit:** attacker có thể xóa dấu vết sau khi thay đổi cấu hình.
- **Coi IaC là nguồn trạng thái duy nhất:** console và automation khác có thể tạo drift.
- **Không giám sát service agent:** quyền tự động của managed service có thể bị thay đổi hoặc lạm dụng.
- **Thu hồi một key nhưng bỏ qua persistence:** attacker có thể đã tạo identity, token hoặc trust mới.
- **Áp dụng guardrail mà không quản lý exception:** ngoại lệ tồn tại vô thời hạn và làm suy yếu baseline.
- **Không kiểm tra recovery:** quy trình break-glass hoặc rollback có thể không hoạt động khi sự cố xảy ra.

## 22. Tự kiểm tra

1. Control plane khác data plane ở mục đích và tác động như thế nào?
2. Vì sao control plane có thể tạo blast radius lớn hơn một endpoint ứng dụng?
3. Những identity nào có thể gọi management API và vì sao cần phân loại chúng?
4. Vì sao nên tách deployment identity khỏi runtime identity?
5. Token hợp lệ về chữ ký vẫn cần kiểm tra những claim và quyền nào?
6. Policy inheritance và exception có thể làm suy yếu guardrail ra sao?
7. IaC/CI/CD trở thành control path như thế nào và cần bảo vệ những thành phần nào?
8. Vì sao audit log cần được gửi đến phạm vi quản trị độc lập?
9. Khi nghi ngờ control plane bị chiếm quyền, vì sao thu hồi một credential là chưa đủ?
10. Inventory control plane cần nối những thực thể nào để dựng attack path từ identity đến resource?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê control plane từ console, API và identity đến policy, automation và audit; phân biệt quyền điều khiển với quyền xử lý dữ liệu; giới hạn quyền đặc quyền; và phát hiện thay đổi có thể mở rộng phạm vi xâm nhập. Bảo vệ cloud control plane đòi hỏi quản lý danh tính, credential, policy, thay đổi và bằng chứng xuyên suốt vòng đời của mọi tài nguyên cloud.
