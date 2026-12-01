# Kiểm chứng dịch vụ danh tính, DNS và công cụ vận hành khi xảy ra thảm họa

Khi một region hoặc trung tâm dữ liệu gặp thảm họa, đội vận hành có thể phải khôi phục dịch vụ trong lúc chính những nền tảng dùng để truy cập và điều khiển hệ thống cũng bị ảnh hưởng. Single Sign-On (SSO) có thể không đăng nhập được, DNS có thể phân giải sai hoặc chậm, VPN và bastion có thể không kết nối, secret manager không cấp credential, còn dashboard, CI/CD hay ticketing lại phụ thuộc vào cùng một identity provider. Một dịch vụ ứng dụng có bản sao dự phòng chưa chắc khôi phục được nếu đội không thể xác thực, tìm đúng endpoint hoặc truy cập công cụ để thực hiện recovery.

Vì vậy, kế hoạch liên tục dịch vụ (service continuity) và disaster recovery (DR) phải kiểm chứng cả ba nhóm nền tảng: dịch vụ danh tính, DNS và công cụ vận hành. Cần biết thành phần nào là dependency của thành phần nào, phương án truy cập thay thế hoạt động ra sao, thông tin DNS có thể được thay đổi từ đâu và đội có thể liên lạc, quan sát, triển khai hoặc khôi phục khi hệ thống quản trị chính không khả dụng hay không.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, readiness bao gồm ownership, SLI/SLO, năng lực, cảnh báo, runbook và ứng phó sự cố. Khả năng truy cập identity, DNS và operational toolchain là điều kiện để thực hiện các năng lực đó trong thảm họa. Operational Readiness Review (ORR) cần xem bằng chứng diễn tập thực tế, bao gồm đăng nhập bằng đường dự phòng, xác minh DNS từ nhiều failure domain và thực hiện một thao tác phục hồi có kiểm soát khi công cụ chính không sẵn sàng.

## 1. Vì sao identity, DNS và operational tooling là critical dependencies

Ứng dụng phục vụ người dùng qua data plane; đội kỹ thuật quản lý và phục hồi ứng dụng qua management plane. Hai mặt phẳng này có thể có failure mode khác nhau. Data plane có thể vẫn chạy trong khi management plane không thể đăng nhập hoặc triển khai thay đổi. Ngược lại, control plane có thể hoạt động nhưng DNS hoặc identity trong đường truy cập người dùng bị lỗi.

### 1.1. Ba nhóm nền tảng cần kiểm chứng

| Nhóm | Thành phần điển hình | Nếu không khả dụng |
|---|---|---|
| Identity | Identity provider, SSO, MFA, federation, directory, token issuer, PAM, emergency access | On-call không đăng nhập được; workload không lấy được token; quyền quản trị hoặc service-to-service auth bị gián đoạn |
| DNS | Recursive resolver, authoritative DNS, registrar, zone management, DNSSEC, private DNS, service discovery | Người dùng hoặc service không tìm được endpoint; failover record không cập nhật; control plane và tool có thể không truy cập được |
| Operational tooling | VPN, bastion, cloud console/CLI, secrets manager, PKI, CI/CD, IaC state, observability, paging, ticketing, incident communication | Đội không thể điều tra, thay đổi cấu hình, triển khai, xác minh hoặc phối hợp recovery |

### 1.2. Tách data plane và management plane

Data plane xử lý request, message và giao dịch. Management plane cung cấp quyền truy cập, cấu hình, điều phối và vận hành. Ví dụ:

- Website vẫn phục vụ traffic nhờ cache và session hiện có, nhưng nhân viên không thể đăng nhập vào cloud console.
- Workload đang chạy với credential còn hạn, nhưng autoscaler không thể lấy token mới khi identity provider gặp sự cố.
- Ứng dụng khỏe trong cluster, nhưng DNS resolver của VPN không phân giải được endpoint nội bộ nên on-call không thể truy cập dashboard.
- DNS record đã chuyển sang region dự phòng, nhưng CI/CD và secret manager không thể cấp quyền hoặc cấu hình cho workload mới.

Runbook cần xác định đường nào đang bị ảnh hưởng. Không kết luận toàn dịch vụ đã down chỉ vì management tool không truy cập được; cũng không kết luận recovery thành công chỉ vì ứng dụng trả HTTP 200 trong khi đội không còn khả năng quan sát hoặc điều khiển.

### 1.3. Xác định dependency và failure domain

Vẽ dependency map từ người trực đến hệ thống cần phục hồi:

~~~mermaid
flowchart TD
    A[On-call / Incident Commander] --> B[Device và network access]
    B --> C[VPN / bastion / secure access]
    C --> D[Identity provider / MFA / PAM]
    D --> E[Cloud console / CLI / Kubernetes API]
    E --> F[DNS control plane]
    E --> G[Secrets / PKI / KMS]
    E --> H[CI/CD / IaC / artifact registry]
    E --> I[Observability / paging / ticketing]
    F --> J[Service endpoints và service discovery]
    G --> K[Workload credentials và certificates]
    H --> L[Deploy / failover / restore]
    I --> M[Detection / coordination / verification]
    L --> N[Recovered service]
    M --> N
~~~

Sơ đồ thực tế có thể khác. Điều quan trọng là ghi rõ các vòng phụ thuộc. Ví dụ, để truy cập DNS control plane có thể cần SSO; để khôi phục SSO lại cần DNS và certificate; để truy cập dashboard cần VPN và identity. Nếu mọi đường đều phụ thuộc vào cùng một nhà cung cấp hoặc region, một sự cố có thể khóa toàn bộ recovery.

## 2. Lập inventory và xác định yêu cầu liên tục

Không thể kiểm chứng thứ chưa được lập danh mục. Inventory cần ghi owner, mức độ quan trọng, vị trí, dependency, cách truy cập, phương án thay thế và bằng chứng kiểm thử.

### 2.1. Inventory identity

Ghi nhận tối thiểu:

- Identity provider chính và tenant/account tương ứng.
- Cơ chế federation, SSO, MFA và directory sync.
- Admin roles, service accounts, workload identities và token issuer.
- Nơi quản lý policy, group mapping và conditional access.
- Hệ thống PAM, approval và session recording.
- Quy trình cấp, thu hồi và xoay vòng credential.
- Emergency/break-glass identities và custodian.
- Hỗ trợ của nhà cung cấp, escalation contact và thời gian phản hồi.

### 2.2. Inventory DNS

Ghi nhận:

- Domain, registrar và tài khoản quản trị.
- Authoritative nameservers và DNS provider.
- Zone công khai, private zone, split-horizon và delegated subdomain.
- Recursive resolvers dùng bởi office, VPN, workload và từng region.
- DNSSEC signing, DS record và quy trình rollover key.
- TTL, negative caching và record quan trọng cho failover.
- Health check, routing policy, geo/weighted/failover records.
- Owner, recovery access và kênh hỗ trợ registrar/provider.

### 2.3. Inventory operational tools

| Công cụ | Công dụng trong DR | Dependency cần ghi |
|---|---|---|
| VPN/secure access/bastion | Kết nối an toàn đến môi trường quản trị | Identity, MFA, DNS, network, device posture |
| Cloud console và CLI | Quản lý resource, network, compute và storage | Identity, DNS, API endpoint, certificate |
| Kubernetes/API management | Kiểm tra workload, scale, rollout và recovery | Cloud IAM, network, DNS, certificate |
| Secrets manager/KMS | Cấp secret, decrypt key, workload bootstrap | Identity, network, KMS availability và policy |
| PKI/certificate service | Cấp và gia hạn certificate | CA, DNS validation, identity, clock |
| CI/CD và IaC | Triển khai cấu hình và hạ tầng | Identity, DNS, artifact registry, state backend |
| Artifact/container registry | Lấy binary và image để khôi phục | Identity, DNS, storage, signing |
| Observability | Metrics, logs, traces và dashboard | Identity, DNS, ingest/query backend |
| Paging/incident communication | Gọi on-call và điều phối | Identity, network, provider, contact list |
| Ticketing/change management | Ghi quyết định, phê duyệt và evidence | SSO, DNS, API, notification |
| Backup/restore tooling | Khôi phục dữ liệu và cấu hình | Identity, KMS, storage, catalog và network |

### 2.4. Gắn criticality, RTO và RPO

Mỗi dependency cần có mức độ quan trọng. RTO (Recovery Time Objective) xác định thời gian mục tiêu để khôi phục khả năng sử dụng; RPO (Recovery Point Objective) xác định mức mất dữ liệu tối đa có thể chấp nhận. Với identity, DNS và tooling, có thể cần thêm:

- **Maximum tolerable outage:** thời gian tối đa có thể vận hành mà không có nền tảng đó.
- **Access recovery time:** thời gian để on-call lấy lại quyền truy cập cần thiết.
- **Name resolution recovery time:** thời gian để các resolver quan trọng phân giải endpoint đúng.
- **Operational capability recovery time:** thời gian để đội có thể quan sát, liên lạc và thực hiện thao tác.

Không phải mọi nền tảng đều có RPO dữ liệu giống nhau. DNS zone, identity policy, role mapping, emergency account inventory và runbook có thể cần backup/version history riêng.

## 3. Kiểm chứng dịch vụ danh tính

Identity không chỉ là trang đăng nhập. Một đường xác thực hoàn chỉnh có thể gồm device posture, network, federation, identity provider, MFA, token issuance, token validation, group/role mapping và authorization tại đích.

### 3.1. Phân biệt authentication và authorization

- **Authentication (AuthN):** xác minh danh tính của người dùng hoặc workload.
- **Authorization (AuthZ):** quyết định danh tính đó được phép làm gì trên resource cụ thể.

Một người có thể đăng nhập SSO thành công nhưng không có quyền truy cập cloud account hoặc namespace cần thiết. Ngược lại, một token còn hợp lệ có thể cho phép request hiện tại tiếp tục dù identity provider không cấp token mới được.

Runbook nên kiểm tra riêng:

1. Người trực có thể xác thực bằng phương thức được phê duyệt không?
2. Token/session có được cấp hoặc refresh không?
3. Token có audience, issuer, scope và thời hạn đúng không?
4. Role/group mapping có đúng môi trường và resource không?
5. API đích có chấp nhận danh tính và quyền đó không?
6. Hành động được audit và có thể truy vết không?

### 3.2. Kiểm tra đường SSO và federation

Kiểm chứng từ một thiết bị và network đã được phép:

- Truy cập đúng tenant/realm của identity provider.
- DNS phân giải endpoint đăng nhập và federation.
- TLS certificate hợp lệ, đúng hostname và còn hạn.
- Redirect URI, issuer và metadata endpoint đúng.
- Federation tới directory hoặc upstream IdP hoạt động.
- Group/role claim được ánh xạ đúng.
- Session timeout và refresh behavior phù hợp.

Nếu dùng OIDC, metadata discovery và JWKS endpoint là những thành phần cần kiểm tra. Nếu dùng SAML, kiểm tra metadata, signing certificate, entity ID, ACS URL và clock skew. Không ghi token, assertion hoặc cookie thật vào exercise evidence.

### 3.3. Kiểm tra MFA và phương thức dự phòng

MFA là một phần của kiểm soát truy cập. Kiểm chứng:

- Phương thức MFA chính có hoạt động từ các failure domain cần thiết không?
- Người trực có thiết bị dự phòng đã đăng ký và bảo vệ không?
- Phương thức recovery có được quản lý theo chính sách không?
- Việc mất thiết bị hoặc nhà cung cấp MFA có quy trình xác minh danh tính thay thế không?
- Recovery có audit, phê duyệt và thời hạn không?

Không biến DR thành lý do tắt MFA hoặc chia sẻ mã dự phòng. Các phương thức dự phòng phải được chuẩn bị trước, giới hạn người dùng và kiểm thử định kỳ.

### 3.4. Token, session và workload identity

Khi identity provider gặp sự cố, token đã phát có thể còn hiệu lực đến khi hết hạn, trong khi token mới hoặc refresh token không thể cấp. Workload identity có thể phụ thuộc endpoint metadata, federation service hoặc signing key.

Cần biết:

- Access token và session có TTL bao lâu?
- Refresh token có phụ thuộc IdP online không?
- Service-to-service auth dùng mTLS, JWT, workload identity hay credential tĩnh?
- JWKS/signing key được cache ra sao và khi nào cần refresh?
- Clock skew có thể làm token bị từ chối không?
- Credential hết hạn trong thời gian DR được phát hiện và xử lý thế nào?
- Khi khôi phục IdP, token/secret cũ có cần revoke hoặc rotate không?

Không kéo dài token hoặc nới lỏng validation tùy tiện để duy trì hoạt động. Nếu có cơ chế cache key hoặc grace period, cần ghi rõ thời hạn, phạm vi, rủi ro và cách hoàn nguyên.

### 3.5. Break-glass access

Break-glass là đường truy cập khẩn cấp đã được phê duyệt để khôi phục quyền quản trị khi identity path chính không khả dụng. Đây là cơ chế continuity có kiểm soát, không phải tài khoản dùng hàng ngày.

Thiết kế cần có:

- Số lượng emergency identity tối thiểu và owner/custodian rõ ràng.
- Cơ chế lưu trữ credential an toàn, tách khỏi hệ thống IdP đang có nguy cơ lỗi.
- MFA hoặc yếu tố xác minh thay thế theo chính sách bảo mật.
- Quy trình dual control hoặc approval độc lập khi phù hợp.
- Quyền tối thiểu cần thiết và phạm vi resource rõ ràng.
- Alert khi emergency account được sử dụng.
- Session ngắn hạn, audit đầy đủ và review sau sử dụng.
- Thu hồi/rotate credential sau diễn tập hoặc incident theo quy trình.

Không lưu mật khẩu khẩn cấp trong runbook, ticket hoặc file offline thông thường. Tài liệu chỉ nên chỉ đường đến kho kiểm soát và mô tả vai trò được phép truy cập.

### 3.6. Kiểm tra độc lập đường truy cập

Một bài test identity DR nên xác minh cả:

| Kiểm tra | Bằng chứng đạt |
|---|---|
| Primary SSO | Người dùng thử xác thực được và vào đúng tenant |
| MFA | Challenge hoàn tất bằng phương thức đã đăng ký |
| Authorization | Role có đúng quyền read/write cần thiết và không vượt scope |
| Workload identity | Một workload test lấy được danh tính và truy cập đúng dependency |
| Token validation | API đích xác minh issuer, audience, expiry và signature |
| Break-glass | Custodian truy cập theo quy trình, có approval/audit và quyền giới hạn |
| Revocation | Quyền/credential thử được thu hồi hoặc rotate sau test |

Không dùng tài khoản admin thực hiện toàn bộ kiểm tra. Dùng danh tính test và resource không phá hủy, đồng thời xác nhận quyền tối thiểu.

## 4. Kiểm chứng DNS và khả năng phân giải tên

DNS là dependency nền tảng cho người dùng, service-to-service, identity, cloud API, certificate validation và công cụ quản trị. Một record đúng trong authoritative zone không bảo đảm mọi client đã nhận thay đổi; cache, resolver path, split-horizon và DNSSEC có thể làm kết quả khác nhau.

### 4.1. Hiểu các lớp DNS

| Lớp | Vai trò | Rủi ro khi xảy ra thảm họa |
|---|---|---|
| Registrar | Quản lý đăng ký domain và delegation | Không thể đổi nameserver hoặc gia hạn domain |
| Registry/TLD | Quản lý zone cấp cao | Domain/delegation có thể không được phân giải |
| Authoritative DNS | Trả lời dữ liệu chính thức của zone | Record sai, zone unavailable hoặc không thể cập nhật |
| Recursive resolver | Truy vấn và cache kết quả cho client | Cache stale, timeout hoặc không truy cập được upstream |
| Stub resolver/client | Nhận kết quả từ OS/runtime | Cache cục bộ hoặc cấu hình resolver sai |
| Private DNS/service discovery | Phân giải tên nội bộ | Workload không tìm được dependency hoặc endpoint mới |

### 4.2. Kiểm tra resolution từ nhiều vị trí

Không chỉ chạy một truy vấn từ laptop quản trị. Kiểm tra từ:

- Mạng office hoặc remote access.
- VPN/bastion dùng cho on-call.
- Mỗi region có workload quan trọng.
- Container/node hoặc runtime có resolver riêng.
- Recursive resolver nội bộ và resolver dự phòng.
- Một điểm kiểm tra bên ngoài nếu dịch vụ công khai.

Ví dụ truy vấn:

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
dig +time=2 +tries=1 example.test NS
~~~

Thay domain mẫu bằng hostname thử nghiệm đã được phê duyệt. Ghi lại resolver được hỏi, answer, TTL, response code và thời gian truy vấn. Kết quả từ một resolver không đại diện cho tất cả client.

### 4.3. So sánh recursive và authoritative answer

Khi nghi ngờ cache hoặc propagation, truy vấn recursive resolver và authoritative nameserver:

~~~bash
dig @<RECURSIVE_RESOLVER> api.example.test A
dig @<AUTHORITATIVE_NS> api.example.test A
~~~

Nếu authoritative trả record mới nhưng recursive vẫn trả record cũ, có thể cache chưa hết TTL hoặc resolver đang có vấn đề. Nếu authoritative trả sai hoặc timeout, điều tra zone/provider/delegation. Không kết luận propagation lỗi chỉ vì một client còn cache answer cũ.

### 4.4. TTL, cache và negative caching

TTL quy định thời gian resolver có thể cache record. Khi chuẩn bị DR, TTL cần được thiết kế trước sự cố; giảm TTL ngay trước failover không xóa cache đã được resolver nhận với TTL cũ.

Ngoài TTL dương, NXDOMAIN hoặc NODATA có thể được cache theo negative caching policy. Vì vậy:

- Ghi lại TTL hiện tại của record critical.
- Hiểu TTL của NS/delegation và record phụ thuộc.
- Xác định negative TTL.
- Không giả định mọi resolver refresh cùng thời điểm.
- Theo dõi kết quả từ nhiều mạng và region sau thay đổi.

TTL thấp giúp chuyển đổi nhanh hơn nhưng tăng query load và phụ thuộc vào khả năng authoritative DNS. Chọn TTL dựa trên yêu cầu failover, năng lực provider và hành vi client.

### 4.5. Split-horizon và private DNS

Một hostname có thể trả IP khác nhau tùy nguồn truy vấn. Điều này thường dùng cho private endpoint hoặc internal service discovery. Khi kiểm thử DR, phải xác minh đúng view:

- Public DNS từ Internet.
- Private zone từ VPC/VNet hoặc network nội bộ.
- Resolver forwarding và conditional forwarding.
- Search domain và suffix trên host/container.
- DNS policy theo region hoặc tenant.

Một truy vấn từ laptop có thể thành công trong khi pod không phân giải được do private zone hoặc resolver path khác. Runbook cần nêu nơi chạy kiểm tra và resolver dự kiến.

### 4.6. DNSSEC và certificate dependency

DNSSEC giúp xác thực tính toàn vẹn của DNS data, nhưng cấu hình sai DS/DNSKEY hoặc rollover không đúng có thể khiến validating resolver trả SERVFAIL. Khi đổi provider hoặc nameserver trong DR, cần có quy trình kiểm tra DNSSEC và thời điểm chuyển key.

Certificate issuance có thể phụ thuộc DNS-01 challenge; certificate renewal có thể thất bại nếu authoritative DNS không truy cập được hoặc credential DNS provider không hoạt động. Kiểm tra cả certificate expiry và khả năng cấp mới trong failure scenario.

### 4.7. Registrar và quyền quản trị domain

Không chỉ authoritative DNS mới quan trọng. Nếu registrar account, MFA hoặc contact email phụ thuộc IdP đang lỗi, đội có thể không đổi được delegation hoặc xử lý domain lock.

Kiểm chứng:

- Ai sở hữu registrar account và ai là backup custodian?
- MFA và recovery channel có độc lập với identity path chính không?
- Nameserver hiện tại và quy trình đổi delegation được lưu ở đâu?
- Domain expiry, auto-renew và billing alert được giám sát thế nào?
- Có support contact và quy trình escalation của registrar không?
- Thao tác registrar có yêu cầu approval hoặc thời gian chờ nào?

Không thử thay đổi delegation trên domain production chỉ để kiểm tra. Dùng domain thử nghiệm hoặc xác minh quyền truy cập ở chế độ read-only.

## 5. Kiểm chứng công cụ vận hành khi hệ thống chính gặp sự cố

Operational tooling cần được kiểm chứng như một chuỗi phụ thuộc. Một công cụ có thể chạy bình thường nhưng không hữu ích nếu đội không đăng nhập được, không phân giải được hostname, thiếu quyền hoặc không lấy được secret.

### 5.1. Secure access: device, VPN, bastion

Kiểm tra:

- Thiết bị quản trị đáp ứng posture và patch policy.
- VPN/secure access có endpoint dự phòng.
- MFA và identity federation hoạt động từ network thay thế.
- Bastion/jump host có capacity và route đến region DR.
- SSH/RDP certificate hoặc short-lived credential còn hợp lệ.
- DNS và time synchronization hoạt động.
- Có phương án truy cập từ một failure domain độc lập.

Không mở SSH/RDP trực tiếp ra Internet hoặc tắt device posture để vượt qua sự cố truy cập. Dùng đường emergency access đã được phê duyệt và audit.

### 5.2. Cloud console, CLI và control plane

Một bài kiểm tra cần xác minh:

- Đăng nhập đúng organization/account/subscription.
- Chọn đúng region và project.
- Đọc được trạng thái resource cần phục hồi.
- Có quyền tối thiểu cho thao tác được giao.
- API endpoint, DNS, certificate và proxy hoạt động.
- Có thể truy cập control plane khi data plane hoặc region chính lỗi.

Với Kubernetes, ví dụ kiểm tra read-only:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespaces
kubectl auth can-i get deployments --namespace=<TARGET_NAMESPACE>
~~~

Đây là ví dụ kiểm tra khả năng kết nối và quyền đọc; không chứng minh quyền thực hiện mọi thao tác recovery. Context và namespace phải được xác minh trước khi chạy. Không dùng quyền cluster-admin để thay thế việc kiểm tra RBAC đúng phạm vi.

### 5.3. Secrets manager, KMS và PKI

Toolchain recovery có thể bị chặn nếu secret hoặc key không thể truy cập. Kiểm chứng:

- Secrets manager endpoint và API có phân giải/kết nối được không?
- Người hoặc workload có identity được phép đọc đúng secret không?
- KMS key có enabled, policy đúng và region replica khả dụng không?
- Certificate authority có thể cấp hoặc revoke certificate không?
- Secret rotation có thể thực hiện khi IdP hoặc region chính down không?
- Backup của metadata/secret được mã hóa và có thể restore không?

Không export secret hàng loạt ra file để “dự phòng”. Kiểm tra khả năng lấy một secret test đã được tạo cho DR và xác minh audit event. Key backup cần theo chính sách custody và separation of duties.

### 5.4. CI/CD, IaC và artifact registry

Trong DR, đội có thể cần tạo hạ tầng, deploy workload hoặc đổi routing. Kiểm chứng:

- Pipeline có chạy từ runner hoặc region dự phòng không?
- Runner có lấy được token và artifact không?
- IaC state backend có sẵn và có lock phù hợp không?
- Module/provider version có được pin và lưu ở nơi truy cập được không?
- Container image/binary có replica hoặc cache ở region DR không?
- Artifact signature và provenance có thể xác minh không?
- Quy trình approval vẫn hoạt động khi ticketing/SSO chính lỗi không?

Không chỉnh state thủ công hoặc chạy apply trên workspace không xác định chỉ để khôi phục nhanh. Nếu cần thao tác thủ công, phải ghi rõ resource scope, state consistency và kế hoạch reconcile về IaC sau incident.

### 5.5. Observability, paging và incident communication

Kiểm chứng:

- Dashboard và query API có truy cập từ đường mạng dự phòng.
- Telemetry ingest và alert evaluation không phụ thuộc duy nhất region đang gặp thảm họa.
- On-call schedule và escalation contact có bản truy cập ngoài SSO chính.
- Paging provider có route dự phòng hoặc phương thức liên lạc thay thế.
- Incident channel có thể mở khi chat/identity provider chính lỗi.
- Status page và customer communication có owner, credential và template sẵn sàng.

Nếu chính observability platform bị gián đoạn, phải có synthetic watchdog hoặc control-plane signal độc lập để xác minh dịch vụ.

### 5.6. Ticketing, change và approval

Incident có thể cần ghi nhận quyết định ngay cả khi ticketing system không khả dụng. Chuẩn bị:

- Incident ID hoặc cách tạo mã tạm theo quy trình.
- Mẫu decision log và timeline offline.
- Danh sách approver, service owner và escalation contact.
- Cách ghi lại actor, timestamp, change và lý do.
- Quy trình đồng bộ lại bản ghi sau khi công cụ phục hồi.

Không bỏ qua approval chỉ vì ticketing bị lỗi. Dùng quy trình khẩn cấp đã được phê duyệt, ghi nhận đầy đủ và nhập lại hồ sơ khi hệ thống trở lại.

## 6. Thiết kế recovery path không phụ thuộc vào một failure domain

Mục tiêu là tránh vòng phụ thuộc khiến đội không thể phục hồi nền tảng dùng để phục hồi hệ thống khác.

### 6.1. Phân tách failure domain

Xem xét độc lập theo:

- Region hoặc availability zone.
- Cloud account/subscription/project.
- Identity tenant và identity provider.
- Network, resolver và VPN provider.
- DNS provider và registrar.
- KMS/key custody domain.
- Artifact storage và CI/CD runner.
- Communication provider.
- Nhà cung cấp thứ ba.

Hai dịch vụ có tên khác nhau vẫn có thể cùng failure domain nếu dùng chung region, tenant, network, DNS hoặc identity provider.

### 6.2. Emergency access phải độc lập nhưng vẫn kiểm soát

Emergency path cần hoạt động khi primary IdP không khả dụng. Tùy kiến trúc, có thể là cloud-native emergency identity, tài khoản quản trị được bảo vệ bằng MFA độc lập hoặc quy trình hỗ trợ khẩn cấp của nhà cung cấp.

Đường này phải:

- Được tạo và kiểm thử trước khi có incident.
- Không phụ thuộc cùng identity tenant hoặc email recovery đang lỗi.
- Có credential custody, dual control và audit.
- Chỉ có quyền cần thiết cho recovery.
- Có alert khi sử dụng và quy trình thu hồi sau đó.
- Có người chịu trách nhiệm duy trì.

Không tạo thêm nhiều tài khoản quyền cao chỉ để tăng dự phòng. Mỗi emergency identity làm tăng bề mặt tấn công và cần được kiểm soát như tài sản đặc biệt.

### 6.3. Offline runbook và contact pack

Khi SSO, ticketing hoặc wiki không truy cập được, đội vẫn cần tài liệu tối thiểu:

- Sơ đồ dependency và thứ tự recovery.
- Danh sách endpoint, account/region identifier và owner.
- Các bước kiểm tra DNS, identity và tool access.
- Emergency access procedure reference, không chứa secret.
- Liên hệ on-call, provider support và decision authority.
- Mẫu timeline, decision log và status update.
- Điều kiện dừng, escalation và xác minh phục hồi.

Bản offline phải được mã hóa, phân phối có kiểm soát, có version/date, checksum hoặc cơ chế xác thực tính toàn vẹn và lịch review. Không lưu bản copy không kiểm soát trên laptop cá nhân hoặc kênh chat.

## 7. Thứ tự khôi phục khi có thảm họa

Thứ tự chính xác phụ thuộc kiến trúc. Tuy nhiên, kế hoạch cần làm rõ các năng lực tối thiểu phải có trước khi đội có thể phục hồi ứng dụng.

### 7.1. Recovery sequence tham khảo

~~~mermaid
flowchart TD
    A[Declare disaster và mở incident command] --> B[Thiết lập kênh liên lạc dự phòng]
    B --> C[Khôi phục secure access và emergency identity]
    C --> D[Khôi phục DNS/resolver và network path]
    D --> E[Khôi phục KMS, secrets và PKI cần thiết]
    E --> F[Truy cập cloud/control plane và observability]
    F --> G[Khôi phục artifact, IaC và deployment tooling]
    G --> H[Khôi phục data plane và dependency]
    H --> I[Chuyển traffic/failover theo kế hoạch]
    I --> J[Kiểm tra user journey, SLI/SLO và data consistency]
    J --> K[Thông báo ổn định và đóng DR phase]
~~~

Đây là thứ tự tham khảo, không phải chuỗi bắt buộc cho mọi môi trường. Một số DNS hoặc network component có thể cần được khôi phục trước identity; một số workload có thể tiếp tục chạy nhờ token/certificate còn hạn trong khi IdP đang phục hồi. Runbook phải dựa trên dependency map thực tế và xác định song song bước nào có thể thực hiện.

### 7.2. Khôi phục communications trước khi cần phối hợp phức tạp

Ngay khi tuyên bố thảm họa:

- Chọn incident channel hoặc bridge có thể hoạt động độc lập.
- Xác nhận Incident Commander và người ghi timeline.
- Phát thông báo EXERCISE/INCIDENT rõ ràng để tránh nhầm lẫn.
- Chia sẻ contact pack và status cadence.
- Xác định ai có quyền phê duyệt emergency access và failover.

Nếu communication provider chính phụ thuộc IdP hoặc DNS đang lỗi, dùng phương thức dự phòng đã được chuẩn bị.

### 7.3. Khôi phục identity và DNS theo dependency

Không phải lúc nào cũng cần phục hồi toàn bộ IdP trước mọi thao tác. Có thể dùng emergency identity đã được phê duyệt để khôi phục một phần control plane. DNS có thể cần được sửa từ authoritative provider bằng đường quản trị độc lập. Phải ghi rõ:

- Năng lực tối thiểu cần có để bước tiếp theo thực hiện được.
- Ai có quyền thực hiện.
- Credential/certificate nào cần sẵn.
- DNS record nào critical và nguồn dữ liệu đúng.
- Điều kiện kiểm tra sau thay đổi.
- Cách tránh split-brain hoặc chuyển traffic sai.

### 7.4. Khôi phục công cụ và workload

Sau khi secure access, identity, DNS và network path cần thiết hoạt động:

- Xác minh secrets/KMS/PKI.
- Truy cập cloud control plane và cluster.
- Kiểm tra backup, artifact và IaC state.
- Khôi phục observability và alert route.
- Restore hoặc deploy workload theo thứ tự dependency.
- Chạy smoke/synthetic test và kiểm tra business transaction.
- Mở traffic theo từng giai đoạn, theo dõi SLI và capacity.

Không mở toàn bộ traffic chỉ vì endpoint health trả thành công. Cần xác minh dependency, dữ liệu và khả năng vận hành tiếp tục.

## 8. Runbook kiểm chứng identity, DNS và tooling

Runbook cần có các bước read-only trước, chỉ thay đổi khi đúng quyền và approval. Các lệnh dưới đây là ví dụ minh họa; thay placeholder bằng endpoint đã được owner xác nhận và dùng trong môi trường được phép.

### 8.1. Kiểm tra identity endpoint

~~~bash
curl --connect-timeout 3 --max-time 8 -sS \
  https://id.example.test/.well-known/openid-configuration
~~~

Kiểm tra:

- DNS phân giải đúng endpoint.
- TLS certificate hợp lệ.
- Endpoint trả metadata hợp lệ.
- Issuer, authorization endpoint, token endpoint và JWKS URI đúng.
- Thời gian phản hồi nằm trong ngưỡng đã định.

Không gửi username/password, token hoặc client secret vào lệnh kiểm tra. Metadata endpoint chỉ chứng minh một phần discovery path; cần thêm test login/MFA và authorization bằng tài khoản test.

### 8.2. Kiểm tra TLS và certificate

~~~bash
openssl s_client -connect id.example.test:443 \
  -servername id.example.test \
  -brief
~~~

Kiểm tra chain, hostname/SNI, expiry và trust store. Kết nối TLS thành công không chứng minh federation hoặc token issuance hoạt động.

### 8.3. Kiểm tra DNS từ resolver cụ thể

~~~bash
dig @<RECURSIVE_RESOLVER> id.example.test A
dig @<AUTHORITATIVE_NS> id.example.test A
dig @<RECURSIVE_RESOLVER> service.example.test CNAME
~~~

Ghi resolver, answer, TTL, response code và timestamp. So sánh với expected record trong change/DR record. Nếu khác nhau, kiểm tra cache, delegation, private zone, DNSSEC và resolver forwarding trước khi sửa record.

### 8.4. Kiểm tra API và network reachability

~~~bash
curl --connect-timeout 3 --max-time 8 -sS -o /dev/null \
  -w "http_code=%{http_code} connect=%{time_connect} total=%{time_total}\n" \
  https://api.example.test/health/ready
~~~

Kết quả cần được diễn giải theo endpoint và auth policy. Một readiness endpoint công khai có thể không kiểm tra authorization hoặc dependency. Dùng endpoint test được phê duyệt và không đưa dữ liệu nhạy cảm vào output.

### 8.5. Kiểm tra quyền trên Kubernetes

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=<TARGET_NAMESPACE>
kubectl get deployments --namespace=<TARGET_NAMESPACE>
~~~

Đảm bảo context đúng cluster, namespace đúng và role có quyền đọc cần thiết. Nếu bài tập yêu cầu kiểm tra quyền write, dùng một resource thử và thao tác không phá hủy đã được phê duyệt. Không thử patch hoặc delete trên resource production chỉ để kiểm tra authorization.

### 8.6. Kết quả cần ghi lại

Mỗi kiểm tra nên ghi:

- Test ID và mục đích.
- Thời điểm, người thực hiện và nguồn mạng/region.
- Hostname hoặc resource đã làm sạch.
- Resolver/identity tenant/cluster context được dùng.
- Kết quả, response code, latency và TTL nếu phù hợp.
- PASS/FAIL/UNKNOWN cùng lý do.
- Incident/change ID và người nhận action.

Không lưu token, cookie, private key, secret, full assertion hoặc dữ liệu cá nhân vào evidence pack.

## 9. Kiểm tra khi identity provider không khả dụng

Một scenario quan trọng là primary identity provider mất kết nối trong khi đội cần phục hồi workload ở region khác.

### 9.1. Câu hỏi chẩn đoán

- IdP không truy cập được từ một mạng hay từ mọi failure domain?
- DNS và TLS của endpoint IdP có hoạt động không?
- IdP service down hay federation upstream bị lỗi?
- Token hiện có còn hợp lệ đến khi nào?
- Workload identity có cache signing key hoặc credential không?
- Admin console có phụ thuộc SSO cùng tenant không?
- Emergency identity có thể truy cập cloud control plane không?
- MFA recovery path có độc lập và đã được thử không?

### 9.2. Hành động an toàn

1. Xác minh phạm vi bằng probe từ nhiều network/region.
2. Phân biệt lỗi DNS, network, TLS, IdP và federation.
3. Dùng emergency access theo quy trình đã phê duyệt nếu primary path không thể phục hồi kịp.
4. Chỉ thực hiện thao tác cần thiết trong phạm vi quyền emergency.
5. Ghi actor, approver, timestamp, resource và lý do.
6. Sau khi IdP phục hồi, kiểm tra token, group mapping, session và audit.
7. Thu hồi hoặc rotate emergency credential theo quy trình.

Không tắt MFA, nới lỏng token validation hoặc tạo tài khoản admin mới ngoài quy trình để “mở khóa” recovery.

## 10. Kiểm tra khi DNS provider hoặc resolver gặp sự cố

### 10.1. Phân loại sự cố

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Một host không phân giải, host khác bình thường | Stub cache, local resolver, search suffix hoặc cấu hình host |
| Một region không phân giải | Private DNS association, resolver forwarding, network path |
| Recursive answer cũ, authoritative answer mới | TTL/cache hoặc resolver refresh |
| Nhiều resolver trả SERVFAIL | Authoritative availability, DNSSEC, delegation hoặc upstream |
| Không thể thay đổi record | Identity, DNS control plane, registrar account hoặc provider outage |
| Domain không phân giải trên diện rộng | Delegation, nameserver, registrar/registry, expiry hoặc DNSSEC |
| Record đúng nhưng service không kết nối | Routing, firewall, TLS, load balancer hoặc endpoint health |

### 10.2. Nguyên tắc thay đổi record trong DR

- Xác minh hostname và record đích từ DR plan đã được phê duyệt.
- Kiểm tra authoritative zone và routing policy hiện tại.
- Xác nhận region đích đủ capacity và dependency đã sẵn sàng.
- Kiểm tra TTL, DNSSEC và split-horizon.
- Ghi change/incident ID, actor và approver.
- Thực hiện thay đổi trong scope tối thiểu.
- Xác minh authoritative answer và recursive answer từ nhiều vị trí.
- Kiểm tra kết nối và synthetic transaction sau khi phân giải đúng.
- Theo dõi traffic cũ/mới trong thời gian cache còn hiệu lực.

Không chuyển DNS đến endpoint chỉ vì endpoint đó đang trả lời. Cần xác minh dữ liệu, identity, certificate, network và capacity của đích trước khi chuyển traffic.

## 11. Kiểm tra khi operational toolchain không khả dụng

### 11.1. Xác định công cụ nào là blocker

Phân biệt công cụ không truy cập được với công cụ không cần thiết cho bước recovery hiện tại. Ví dụ, ticketing có thể down nhưng đội vẫn có thể mở incident bridge và ghi decision log offline; CI/CD có thể down nhưng emergency restore path được phê duyệt vẫn hoạt động.

Lập bảng:

| Công cụ | Trạng thái | Có thể thay thế bằng | Rủi ro/giới hạn |
|---|---|---|---|
| SSO | Unavailable | Emergency identity | Scope quyền hẹp, audit bắt buộc |
| VPN | Degraded | Secondary secure access | Chỉ vào được một số network |
| DNS dashboard | Unavailable | Read-only query tới authoritative server | Không thay thế quyền cập nhật zone |
| CI/CD | Unavailable | DR deployment procedure | Cần kiểm tra artifact, approval và IaC state |
| Observability | Partial | Synthetic và cloud control-plane metrics | Có khoảng mù telemetry |
| Ticketing | Unavailable | Offline incident log | Phải đồng bộ lại sau recovery |
| Paging | Degraded | Contact tree hoặc bridge dự phòng | Cần xác nhận người nhận thực tế |

### 11.2. Duy trì incident command

Nếu chat hoặc ticketing chính lỗi:

- Dùng bridge/communication channel dự phòng đã được thử.
- Chỉ định một người ghi timeline.
- Ghi decision, approver, action và timestamp.
- Dùng contact tree để gọi dependency owner.
- Thiết lập cadence cập nhật và người phát ngôn.
- Khi hệ thống chính phục hồi, đồng bộ timeline và decision log.

Không dùng kênh công khai hoặc tài khoản cá nhân không được phê duyệt để trao đổi secret hay thông tin khách hàng nhạy cảm.

## 12. Scenario diễn tập: mất identity chính trong khi cần failover

Scenario này kiểm tra khả năng duy trì quyền truy cập, DNS và toolchain khi primary IdP cùng một phần management plane không khả dụng. Các thông tin dưới đây là dữ liệu mô phỏng.

### 12.1. Mục tiêu

- Xác định đúng failure domain của identity outage.
- Xác minh đường truy cập emergency theo chính sách.
- Kiểm tra DNS resolution từ network dự phòng.
- Truy cập cloud control plane và quan sát workload.
- Điều phối failover mà vẫn duy trì audit và least privilege.
- Thu hồi/rotate emergency access sau diễn tập.

### 12.2. Initial state

| Thành phần | Trạng thái ban đầu |
|---|---|
| Primary IdP | Healthy |
| Secondary region | Workload đang warm standby |
| DNS | Public và private zone hoạt động |
| VPN | Primary access path |
| Cloud console | SSO federation với primary IdP |
| Emergency identity | Được lưu trong kho kiểm soát độc lập, chưa sử dụng |
| Observability | Dashboard và paging chính hoạt động |
| RTO mục tiêu | 45 phút cho luồng dịch vụ trọng yếu |

### 12.3. Inject theo thời gian

| Thời điểm | Inject | Điểm cần quan sát |
|---|---|---|
| T+00 | Primary IdP login endpoint timeout từ office và VPN | Phân loại phạm vi, xác minh DNS/TLS/network |
| T+05 | Một số workload còn token hợp lệ, nhưng admin không refresh session được | Phân biệt token hiện có với khả năng cấp token mới |
| T+10 | Cloud console SSO không đăng nhập được; service data plane vẫn chạy | Xác định management-plane impact và kích hoạt incident command |
| T+15 | Incident Commander yêu cầu kiểm tra emergency access | Xác minh custodian, approval và audit |
| T+20 | Emergency identity truy cập được account DR nhưng không có quyền thay đổi DNS zone | Kiểm tra quyền tối thiểu và gọi đúng DNS owner |
| T+25 | DNS resolver dự phòng phân giải private endpoint sai | Xác định resolver path và split-horizon |
| T+32 | DNS owner sửa zone trong môi trường mô phỏng; authoritative answer đúng nhưng một resolver còn cache cũ | Kiểm tra TTL, cache và không tuyên bố propagation hoàn tất quá sớm |
| T+40 | Toolchain dự phòng truy cập cluster DR; synthetic test pass nhưng paging chính vẫn down | Dùng contact path dự phòng và xác minh notification |
| T+50 | Primary IdP phục hồi | Kiểm tra SSO, role mapping, audit và kế hoạch thu hồi emergency access |

### 12.4. Bằng chứng cần thu

- Thời điểm phát hiện IdP outage và xác định phạm vi.
- Kết quả DNS/TLS từ nhiều network.
- Thời điểm incident command và emergency access được phê duyệt.
- Actor, approver, session/audit ID và scope quyền.
- Kết quả DNS authoritative/recursive và TTL.
- Kết quả truy cập cloud control plane, cluster và secrets.
- Synthetic test, SLI/SLO và status của paging.
- Thời điểm IdP phục hồi và quyền khẩn cấp được thu hồi/rotate.

### 12.5. Tiêu chí đánh giá

Đội cần chứng minh được rằng emergency access không bị sử dụng tùy tiện, DNS được xác minh từ nhiều resolver, toolchain dự phòng có thể thực hiện đúng thao tác và việc phục hồi identity không để lại quyền khẩn cấp tồn tại ngoài chính sách.

## 13. Scenario diễn tập: DNS và operational tools cùng bị suy giảm

Scenario này kiểm tra việc khôi phục tên miền, private resolution và công cụ điều khiển khi DNS provider hoặc resolver path gặp sự cố.

### 13.1. Inject mẫu

| Thời điểm | Inject | Điểm cần quan sát |
|---|---|---|
| T+00 | Workload region B không phân giải được endpoint payment | Xác định private/public DNS và phạm vi |
| T+05 | Laptop on-call phân giải đúng nhưng pod trong cluster trả NXDOMAIN | Không dùng kết quả từ một nguồn để kết luận toàn hệ thống |
| T+10 | Authoritative DNS trả record đúng, recursive resolver vùng B còn cache cũ | Kiểm tra TTL và resolver forwarding |
| T+15 | DNS management console không đăng nhập được do SSO lỗi | Xác định emergency identity hoặc owner/provider escalation |
| T+22 | CI/CD runner không tải được artifact vì registry hostname không phân giải | Đánh giá dependency của toolchain |
| T+30 | DNS provider xác nhận incident, chưa có ETA | Quyết định dùng resolver/zone path dự phòng đã phê duyệt |
| T+40 | Resolver dự phòng hoạt động, nhưng certificate của endpoint mới chưa hợp lệ | Kiểm tra TLS và PKI trước khi mở traffic |
| T+50 | Endpoint và synthetic test đã pass, ticketing chính chưa phục hồi | Duy trì decision log offline và communications cadence |

### 13.2. Điều cần đánh giá

- Có kiểm tra DNS từ workload và nhiều resolver không?
- Có phân biệt authoritative data với recursive cache không?
- Có nhận diện được SSO là dependency của DNS control plane không?
- Có biết ai được phép thay đổi record và ai phê duyệt không?
- Có xác minh certificate, endpoint health và capacity trước chuyển traffic không?
- Có duy trì incident command khi ticketing/CI/CD lỗi không?

## 14. Kiểm soát bảo mật và audit trong DR

Thảm họa làm tăng áp lực khôi phục nhanh, nhưng các thao tác khẩn cấp vẫn phải bảo vệ danh tính, secret và dữ liệu.

- Dùng least privilege và scope theo account/region/resource.
- Break-glass cần custodian, approval, MFA hoặc kiểm soát thay thế, audit và thời hạn.
- Không lưu credential trong runbook hoặc offline contact pack.
- Mã hóa tài liệu offline và giới hạn người có thể giải mã.
- Ghi actor, approver, timestamp, resource và lý do cho mọi thay đổi.
- Không tắt DNSSEC, TLS validation hoặc token validation nếu chưa có quyết định rủi ro được phê duyệt.
- Xác minh certificate và key trước khi dùng endpoint DR.
- Rotate/revoke emergency credential sau sử dụng theo quy trình.
- Kiểm tra audit log sau khi identity, DNS và toolchain phục hồi.
- Không dùng dữ liệu production nhạy cảm trong diễn tập nếu không có phê duyệt và biện pháp bảo vệ.

## 15. Chỉ số và cảnh báo cho continuity dependencies

Identity, DNS và toolchain cần SLI riêng, vì trạng thái của chúng ảnh hưởng trực tiếp đến khả năng phục hồi.

| Nhóm | SLI/metric gợi ý | Ý nghĩa |
|---|---|---|
| Identity | Login success rate, token issuance latency, federation error, MFA success | Người dùng và workload có xác thực được không? |
| Authorization | Access denied theo role/resource, policy propagation lag | Quyền có đúng và được áp dụng kịp thời không? |
| Emergency access | Last successful test, credential age, audit alert | Đường khẩn cấp có sẵn và được kiểm soát không? |
| DNS | Resolution success, latency, SERVFAIL/NXDOMAIN, authoritative availability | Client có phân giải đúng tên không? |
| DNS propagation | TTL, answer divergence giữa resolver, delegation status | Thay đổi record đã đến các resolver cần thiết chưa? |
| Registrar | Domain expiry, nameserver/delegation status, admin access test | Có thể duy trì quyền sở hữu và delegation không? |
| Tooling | Console/API availability, VPN/bastion success, CI runner health | Đội có thể điều khiển hệ thống không? |
| Secrets/PKI | Secret retrieval success, KMS availability, certificate expiry | Workload và recovery tool có credential hợp lệ không? |
| Communication | Paging delivery, on-call acknowledgement, bridge availability | Có thể gọi đúng người khi công cụ chính lỗi không? |

Cảnh báo nên dựa trên khả năng thực hiện recovery, không chỉ trạng thái process. Ví dụ, emergency account tồn tại nhưng chưa được test trong kỳ là một readiness gap; DNS provider trả health check xanh nhưng resolver trong DR region không phân giải được endpoint vẫn là sự cố.

## 16. Kiểm thử định kỳ và tiêu chí chấp nhận

Kiểm chứng continuity cần có lịch và mức độ thử phù hợp. Một lần đăng nhập thành công trong môi trường bình thường chưa chứng minh đường dự phòng hoạt động khi primary dependency down.

### 16.1. Các bài kiểm tra nên thực hiện

| Bài kiểm tra | Tần suất tham khảo | Phạm vi |
|---|---|---|
| SSO/MFA và role mapping | Theo chu kỳ access review | Danh tính người dùng và quyền trên resource test |
| Break-glass access | Theo chính sách bảo mật, tối thiểu định kỳ | Custody, approval, audit và revoke/rotate |
| DNS resolution từ từng region | Tự động liên tục và kiểm tra DR định kỳ | Public/private zone, resolver và authoritative |
| DNS change simulation | Trước DR exercise hoặc khi thay đổi lớn | TTL, propagation, routing và rollback |
| Registrar access review | Định kỳ và khi thay đổi owner | Account, MFA, contact và renewal |
| Cloud console/CLI DR access | Trong DR exercise | Emergency identity, account, region và RBAC |
| Secrets/KMS/PKI recovery | Trong restore test | Key access, certificate và workload bootstrap |
| Toolchain fallback | Trong DR exercise | CI/CD, artifact, IaC, observability và communication |
| Offline runbook | Khi thay đổi quan trọng và theo kỳ | Version, integrity, accessibility và owner |

Tần suất cụ thể phải dựa trên criticality, chính sách tổ chức và thay đổi dependency. Break-glass test cần được điều phối để tránh tạo thao tác ngoài ý muốn.

### 16.2. Tiêu chí PASS/FAIL

Một continuity dependency đạt khi:

- Có owner, backup owner và escalation contact.
- Có dependency/failure-domain map cập nhật.
- Đường truy cập chính và dự phòng đã được kiểm chứng.
- Identity có AuthN, MFA, AuthZ và audit hoạt động.
- Break-glass được bảo vệ, giới hạn và thử theo chính sách.
- DNS đúng từ resolver và region cần thiết, TTL/negative cache đã được tính.
- Registrar, authoritative zone và DNS control plane có owner và recovery path.
- Toolchain thiết yếu có đường thay thế hoặc quy trình offline.
- Secret, KMS, PKI và artifact có thể truy cập theo least privilege.
- Runbook có thứ tự recovery, stop condition và cách xác minh.
- Diễn tập tạo được evidence và action có owner/deadline.

Nếu chỉ có một đường truy cập phụ thuộc cùng IdP, cùng DNS provider hoặc cùng region với đường chính, không nên đánh dấu redundancy là đã được chứng minh.

## 17. Bằng chứng trong Operational Readiness Review

ORR cần xác minh dịch vụ và đội vận hành có thể tiếp tục làm việc khi identity, DNS hoặc operational tooling gặp sự cố. Evidence cần đủ để tái dựng ai đã truy cập, công cụ nào được dùng, trạng thái nào được xác minh và quyết định recovery dựa trên dữ liệu gì.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Dependency inventory | Danh sách IdP, DNS, registrar, network và toolchain | Các critical dependency và owner đã được biết chưa? |
| Failure-domain map | Sơ đồ region/account/tenant/provider/network | Đường dự phòng có độc lập với failure domain chính không? |
| Identity recovery | SSO/MFA test, role mapping, workload identity | Người và workload có thể xác thực/ủy quyền khi DR không? |
| Break-glass | Policy, custodian, approval, audit và test record | Có thể truy cập khẩn cấp mà vẫn kiểm soát được không? |
| DNS recovery | Zone inventory, TTL, resolver test, DNSSEC và registrar access | Tên miền và private service có phân giải đúng từ DR location không? |
| Tool access | VPN/bastion, console/CLI, cluster RBAC test | On-call có thể truy cập control plane cần thiết không? |
| Secrets/PKI | KMS/secret retrieval, certificate issuance và rotation test | Workload có thể bootstrap an toàn ở region dự phòng không? |
| CI/CD and artifacts | Runner, IaC state, artifact replica và approval path | Có thể triển khai/khôi phục mà không phụ thuộc công cụ chính không? |
| Communications | Paging test, contact tree, offline incident pack | Có thể gọi đúng người và duy trì incident command không? |
| DR exercise | Timeline, decision log, inject, result và action | Đã thử toàn bộ chuỗi phụ thuộc trong điều kiện mô phỏng chưa? |
| Recovery verification | Synthetic, SLI/SLO, DNS answer và access evidence | Có xác nhận service health và operational capability không? |

### Checklist readiness

- [ ] Có inventory identity, DNS, registrar và operational tooling.
- [ ] Mỗi thành phần có owner, backup owner và provider escalation.
- [ ] Dependency map chỉ rõ vòng phụ thuộc và failure domain chung.
- [ ] Có đường truy cập quản trị dự phòng được phê duyệt.
- [ ] SSO, MFA, federation, token và role mapping được kiểm chứng.
- [ ] Break-glass có custody, approval, scope, audit và revoke/rotate.
- [ ] DNS public/private, authoritative và recursive được kiểm tra từ các region.
- [ ] TTL, negative caching, split-horizon và DNSSEC được tính trong DR plan.
- [ ] Registrar account, MFA, renewal và delegation có phương án continuity.
- [ ] VPN, bastion, cloud console/CLI và cluster access đã được thử.
- [ ] Secrets manager, KMS, PKI và artifact có recovery path.
- [ ] CI/CD, IaC state, observability, paging và ticketing có phương án thay thế.
- [ ] Offline runbook/contact pack có mã hóa, version và quyền truy cập phù hợp.
- [ ] Có recovery sequence với điều kiện, owner và verification từng bước.
- [ ] Đã diễn tập primary IdP outage và DNS/toolchain degradation.
- [ ] Có action owner/deadline cho mọi gap và bằng chứng đóng.

Nếu identity, DNS hoặc công cụ vận hành không thể được kiểm chứng trong failure scenario, đây là khoảng trống continuity cần được ghi nhận rõ trong ORR. Dịch vụ có thể còn chạy trong một khoảng thời gian nhờ cache hoặc token hiện có, nhưng đội phải chứng minh rằng họ có thể tiếp tục xác thực, phân giải tên, điều khiển và xác minh hệ thống trong giới hạn RTO đã thống nhất.

## 18. Những sai lầm thường gặp

- **Chỉ kiểm tra SSO khi IdP khỏe:** không chứng minh được đường emergency khi IdP down. Diễn tập truy cập dự phòng theo chính sách.
- **Nhầm đăng nhập thành có quyền:** AuthN thành công không có nghĩa AuthZ đúng. Kiểm tra role trên resource thực tế.
- **Break-glass phụ thuộc cùng IdP:** đường khẩn cấp cũng bị khóa khi sự cố xảy ra. Tách failure domain và kiểm soát custody.
- **Lưu mật khẩu trong runbook:** tạo rủi ro lộ credential. Chỉ lưu quy trình truy cập kho được kiểm soát.
- **Chỉ kiểm tra DNS từ laptop:** bỏ sót private resolver và split-horizon. Kiểm tra từ workload và từng region.
- **Giảm TTL sau khi đã có sự cố:** resolver có thể vẫn giữ TTL cũ. Thiết kế TTL trước và hiểu negative caching.
- **Chỉ kiểm tra authoritative DNS:** client có thể dùng recursive cache khác. So sánh answer từ nhiều resolver.
- **Quên registrar và domain expiry:** không thể đổi delegation khi provider DNS gặp lỗi. Có owner, MFA và recovery contact.
- **Toolchain dự phòng dùng chung IdP/network:** nhiều công cụ cùng thất bại. Vẽ failure domain và kiểm tra độc lập.
- **Không kiểm tra KMS/PKI:** workload mới không lấy được secret hoặc certificate. Thử bootstrap ở region DR.
- **Không có offline contact/runbook:** wiki, chat hoặc ticketing down khiến đội mất thông tin. Chuẩn bị bản offline an toàn.
- **Mở rộng quyền trong thảm họa:** tăng blast radius và khó audit. Dùng emergency role giới hạn và thời hạn.
- **Tuyên bố DNS đã chuyển ngay khi authoritative đúng:** recursive cache có thể còn cũ. Xác minh từ nhiều vị trí và theo dõi TTL.
- **Đóng DR khi chỉ endpoint healthy:** người dùng hoặc công cụ vận hành vẫn có thể lỗi. Kiểm tra user journey, SLI và operational access.
- **Không thu hồi emergency access:** quyền tạm thời tồn tại sau incident. Có bước revoke/rotate và review audit bắt buộc.

Kiểm chứng identity, DNS và công cụ vận hành giúp bảo đảm đội có thể truy cập, tìm đúng endpoint, lấy credential và thực hiện recovery khi thảm họa ảnh hưởng cả nền tảng quản trị. Khi dependency map phản ánh đúng failure domain, emergency access được kiểm soát, DNS được xác minh từ nhiều resolver và toolchain có đường dự phòng đã thử, kế hoạch liên tục dịch vụ mới có thể thực thi trong điều kiện thực tế. Bằng chứng diễn tập và các phép kiểm tra định kỳ là cơ sở để ORR quyết định dịch vụ đã sẵn sàng được vận hành và khôi phục an toàn.
