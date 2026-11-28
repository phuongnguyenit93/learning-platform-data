# Mapping finding sang control

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích mục đích của việc ánh xạ security finding sang security control.
- Phân biệt finding, nguyên nhân gốc, control objective, control implementation và bằng chứng hiệu lực.
- Xác định các control phù hợp theo tài sản, điểm vào, dữ liệu, identity, trust boundary và attack path.
- Ánh xạ một finding tới nhiều control và nhiều finding tới một control dùng chung.
- Phân biệt preventive, detective, corrective và compensating control.
- Đánh giá control coverage, design gap, implementation gap, operating effectiveness và residual risk.
- Xây dựng mapping matrix có owner, evidence, trạng thái, tiêu chí kiểm thử và kế hoạch khắc phục.
- Dùng kết quả mapping để ưu tiên remediation và theo dõi hiệu quả giảm bề mặt tấn công.

## 1. Vì sao cần mapping finding sang control?

Security finding mô tả một điểm yếu, cấu hình sai, thiếu kiểm soát hoặc hành vi không an toàn được phát hiện trong quá trình review, scan, audit, penetration test hay vận hành. Finding thường chỉ ra một triệu chứng cụ thể: API cho phép truy cập object ngoài quyền, cổng quản trị bị công khai, secret xuất hiện trong repository, log không ghi nhận thay đổi quan trọng hoặc subdomain vẫn trỏ tới tài nguyên không còn được kiểm soát.

Security control là biện pháp quản lý, kỹ thuật hoặc vật lý được thiết kế để ngăn ngừa, phát hiện, hạn chế hoặc khắc phục rủi ro. Một control có thể là policy, quy trình phê duyệt, network segmentation, MFA, authorization check, secret management, logging, backup hoặc quy trình incident response.

**Mapping finding sang control** là quá trình nối từng finding với mục tiêu kiểm soát và các control cụ thể có khả năng xử lý nguyên nhân, điều kiện khai thác hoặc tác động của finding. Việc ánh xạ giúp:

- Chuyển phát hiện kỹ thuật thành hành động có owner và tiêu chí hoàn tất.
- Xác định control hiện có đã được thiết kế và triển khai đúng chưa.
- Phát hiện khoảng trống trong kiến trúc, cấu hình, quy trình hoặc vận hành.
- Tránh khắc phục triệu chứng mà bỏ sót nguyên nhân gốc.
- Tìm control dùng chung có thể giảm nhiều finding hoặc nhiều attack path.
- Đo mức bao phủ và hiệu lực kiểm soát bằng bằng chứng.
- Liên kết remediation với yêu cầu nội bộ hoặc framework phù hợp.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, mapping cần dựa trên asset inventory, điểm vào, luồng dữ liệu, trust boundary và attack path. Một finding chỉ được coi là xử lý tốt khi control được chọn thực sự tác động tới đường khai thác hoặc hậu quả đã xác định.

## 2. Phân biệt finding, weakness, control và evidence

Các khái niệm liên quan nhưng không đồng nhất:

- **Finding:** kết quả quan sát được, ví dụ endpoint trả dữ liệu của tenant khác.
- **Weakness/root cause:** nguyên nhân tạo ra finding, ví dụ server không kiểm tra object ownership.
- **Risk scenario:** tình huống có thể xảy ra, ví dụ user đã đăng nhập đọc hồ sơ khách hàng khác.
- **Control objective:** kết quả bảo vệ cần đạt, ví dụ mỗi request chỉ được truy cập object mà principal có quyền.
- **Control:** biện pháp cụ thể, ví dụ authorization middleware kiểm tra tenant và object ownership ở server.
- **Implementation:** cách control được cấu hình hoặc vận hành trong hệ thống cụ thể.
- **Evidence:** dữ liệu chứng minh control được thiết kế, triển khai và vận hành.
- **Residual risk:** rủi ro còn lại sau khi control hoạt động.

Ví dụ, finding “database port có thể truy cập từ user subnet” là quan sát. Nguyên nhân có thể là security group cho phép subnet quá rộng, host firewall không có rule tương ứng hoặc kiến trúc đặt database trong zone sai. Control objective là chỉ workload được ủy quyền mới kết nối database. Các control có thể gồm segmentation, security group, host firewall, workload identity, database authentication và monitoring.

Không ánh xạ trực tiếp chỉ dựa trên từ khóa trong tên finding. Cần xác minh nguyên nhân và attack path để chọn control có tác dụng.

## 3. Xác định phạm vi và bối cảnh finding

Trước khi mapping, chuẩn hóa thông tin của finding:

| Trường | Nội dung cần có |
|---|---|
| Finding ID | Mã định danh duy nhất và trạng thái. |
| Title/category | Mô tả ngắn và loại weakness. |
| Asset | Asset ID, host, application, API, cloud resource hoặc identity. |
| Environment | Production, staging, development hoặc môi trường khác. |
| Entry point | Internet, partner, user zone, management, CI/CD hoặc internal workload. |
| Evidence | Request/response, config, log, scan result hoặc test record. |
| Preconditions | Quyền, trạng thái, phiên bản và điều kiện khai thác. |
| Impact | Confidentiality, integrity, availability và business impact. |
| Attack path | Các bước và trust boundary dẫn tới tài sản hoặc dữ liệu đích. |
| Owner | Technical owner, business owner và risk owner. |
| Confidence | Confirmed, likely, potential hoặc chưa xác minh. |

Một finding thiếu asset hoặc evidence có thể chưa đủ cơ sở để ánh xạ chính xác. Đánh dấu phần chưa biết và yêu cầu owner cung cấp thông tin; không tự suy diễn control đang tồn tại.

## 4. Phân tích nguyên nhân gốc trước khi chọn control

Một finding có thể xuất phát từ nhiều lớp nguyên nhân:

- **Design gap:** kiến trúc hoặc yêu cầu không đặt ra control cần thiết.
- **Implementation gap:** control có trong thiết kế nhưng code hoặc cấu hình triển khai sai.
- **Configuration drift:** cấu hình runtime khác baseline hoặc IaC.
- **Operational gap:** quy trình không được thực hiện đúng hoặc không có owner.
- **Coverage gap:** control không bao phủ một số account, host, route, tenant hoặc environment.
- **Monitoring gap:** control có thể ngăn chặn nhưng không có telemetry để phát hiện lỗi.
- **Lifecycle gap:** tài sản, quyền, certificate, DNS record hoặc exception không được thu hồi đúng lúc.
- **Dependency gap:** control ở một thành phần nhưng không bảo vệ đường đi qua service hoặc vendor khác.

### Câu hỏi phân tích nguyên nhân

1. Điều gì quan sát được và bằng chứng nào xác nhận?
2. Điều kiện nào cho phép hành vi đó xảy ra?
3. Thành phần nào chịu trách nhiệm kiểm tra hoặc ngăn hành vi?
4. Control có thiếu trong thiết kế, chưa triển khai, cấu hình sai hay không vận hành?
5. Control có bao phủ toàn bộ asset, endpoint, identity và environment không?
6. Có bypass hoặc đường thay thế nào trong attack path không?
7. Nếu sửa finding này, nguyên nhân có thể tái xuất hiện ở nơi khác không?

Ví dụ, một API bị BOLA không chỉ là “thiếu kiểm tra ID”. Nguyên nhân có thể gồm authorization chỉ thực hiện ở frontend, backend tin tenant ID do client gửi, service identity có quyền đọc mọi tenant hoặc test suite không có negative authorization case. Mapping phải xử lý đúng các lớp này.

## 5. Control objective và loại control

### 5.1 Control objective

Control objective mô tả kết quả cần đạt, không phụ thuộc một sản phẩm cụ thể. Ví dụ:

- Chỉ principal được xác thực và được cấp quyền mới truy cập resource.
- Chỉ nguồn mạng và workload cần thiết mới kết nối tới service.
- Secret được lưu, cấp, sử dụng, luân chuyển và thu hồi an toàn.
- Thay đổi domain, DNS và cloud exposure được phê duyệt, ghi log và phát hiện.
- Tài sản và endpoint mới được inventory trước hoặc ngay khi công bố.
- Finding được gán owner, xử lý theo mức rủi ro và retest.

Một objective có thể được hỗ trợ bởi nhiều control ở các lớp khác nhau. Nhiều objective cũng có thể được một control nền tảng hỗ trợ.

### 5.2 Phân loại theo chức năng

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Preventive | Ngăn hành vi hoặc điều kiện rủi ro xảy ra. | MFA, authorization check, firewall deny, branch protection. |
| Detective | Phát hiện hành vi hoặc trạng thái bất thường. | Audit log, alert, drift detection, EDR. |
| Corrective | Khôi phục trạng thái an toàn hoặc xử lý sau khi xảy ra. | Revoke token, rollback DNS, patch, restore backup. |
| Deterrent | Làm giảm khả năng hoặc ý định vi phạm. | Warning banner, policy enforcement, disciplinary process. |
| Compensating | Giảm rủi ro khi control chính chưa thể triển khai. | Segmentation tạm thời, WAF rule, allowlist có thời hạn. |
| Recovery | Khôi phục dịch vụ và dữ liệu sau sự cố. | Backup, disaster recovery, failover và restore exercise. |

Một control có thể đảm nhiệm nhiều vai trò. Ví dụ, WAF có thể chặn một số request (preventive) và ghi nhận request bất thường (detective), nhưng không thay thế authorization đúng trong ứng dụng.

### 5.3 Phân loại theo lớp quản lý

- **Governance/administrative:** policy, standard, approval, training, ownership và review.
- **Technical:** IAM, network, application code, encryption, endpoint protection, logging và automation.
- **Physical:** kiểm soát truy cập phòng máy, thiết bị và phương tiện lưu trữ.

Mapping nên xem xét cả ba lớp khi phù hợp. Một control kỹ thuật có thể thất bại nếu thiếu owner, quy trình thay đổi hoặc quyền quản trị được bảo vệ.

## 6. Chọn framework và control catalog

Tổ chức có thể sử dụng control catalog nội bộ hoặc đối chiếu framework như NIST Cybersecurity Framework, NIST SP 800-53, ISO/IEC 27001 Annex A, CIS Controls, OWASP ASVS hoặc yêu cầu ngành. Các framework có mục đích, cấu trúc và phiên bản khác nhau.

Nguyên tắc khi mapping:

- Dùng framework được tổ chức chọn làm baseline hoặc nguồn tham chiếu.
- Ghi phiên bản, tên control và phạm vi áp dụng.
- Không coi tên control tương tự là bằng chứng hai control tương đương hoàn toàn.
- Phân biệt control requirement với cách triển khai thực tế.
- Giữ mapping nội bộ ổn định để theo dõi thay đổi khi framework cập nhật.
- Nếu một finding không khớp control catalog hiện tại, ghi gap hoặc đề xuất control mới.

Framework giúp chuẩn hóa ngôn ngữ và phạm vi; nó không tự chứng minh control đang hoạt động. Một dòng mapping trong spreadsheet không thay thế evidence hoặc kiểm thử hiệu lực.

## 7. Nguyên tắc mapping finding sang control

### 7.1 Mapping nhiều-nhiều

Một finding có thể cần nhiều control để xử lý các điều kiện khác nhau. Ngược lại, một control nền tảng có thể giảm nhiều finding.

Ví dụ:

- Finding BOLA có thể cần object-level authorization, tenant isolation, negative test, logging và review service identity.
- Finding exposed admin port có thể cần network segmentation, identity-aware access, MFA, host firewall và monitoring.
- Một control inventory/drift detection có thể hỗ trợ phát hiện domain mới, API mới, listener mới và cloud resource ngoài baseline.

Không ép mỗi finding vào đúng một control nếu rủi ro có nhiều nguyên nhân hoặc nhiều lớp bảo vệ.

### 7.2 Mapping theo nguyên nhân và attack path

Với mỗi finding:

1. Xác định điểm vào và điều kiện khai thác.
2. Xác định asset, identity, data flow và trust boundary.
3. Xác định control cần ngăn từng bước hoặc giới hạn tác động.
4. Xác định control phát hiện khi preventive control thất bại.
5. Xác định control corrective/recovery nếu sự cố xảy ra.
6. Xác minh control có bao phủ toàn bộ đường đi không.

### 7.3 Ưu tiên control xử lý nguyên nhân gốc

Ưu tiên sửa control ở nơi tạo ra weakness. Ví dụ, lỗi authorization nên được sửa ở server-side policy hoặc service layer. WAF rule có thể là mitigation tạm thời nhưng không giải quyết đầy đủ việc server không kiểm tra quyền.

### 7.4 Đánh giá control theo evidence

Mỗi control được map phải có:

- Control objective và mô tả cụ thể.
- Owner và phạm vi tài sản.
- Cách triển khai và vị trí thực thi.
- Evidence về cấu hình hoặc quy trình.
- Cách kiểm tra design và operating effectiveness.
- Kết quả, ngày kiểm tra và ngoại lệ.

Không đánh dấu “implemented” chỉ vì có policy hoặc sản phẩm được mua. Cần bằng chứng cấu hình và hành vi thực tế.

## 8. Mapping matrix và cấu trúc dữ liệu

Một mapping matrix có thể gồm các trường:

| Trường | Ý nghĩa |
|---|---|
| Finding ID | Mã finding gốc. |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết. |
| Asset/attack path | Tài sản, entry point, data flow và trust boundary. |
| Risk scenario | Kịch bản rủi ro nếu không xử lý. |
| Control objective | Kết quả bảo vệ cần đạt. |
| Control ID/name | Mã và tên control trong catalog. |
| Control type | Preventive, detective, corrective, compensating hoặc recovery. |
| Control owner | Người/nhóm chịu trách nhiệm. |
| Implementation | Cách control được triển khai. |
| Coverage | Asset, environment, endpoint, identity và dependency được bảo vệ. |
| Evidence | Config, log, test, approval hoặc tài liệu. |
| Effectiveness | Design adequacy và operating effectiveness. |
| Gap | Thiếu, sai, không bao phủ hoặc chưa được kiểm chứng. |
| Residual risk | Rủi ro còn lại sau control. |
| Action/owner/due date | Hành động, người phụ trách và thời hạn. |
| Retest criteria | Điều kiện cụ thể để xác minh hoàn tất. |

### Mức độ mapping

- **Direct:** control xử lý trực tiếp nguyên nhân hoặc điều kiện khai thác.
- **Supporting:** control hỗ trợ giảm khả năng, phát hiện hoặc giới hạn tác động.
- **Compensating:** control tạm thời giảm rủi ro khi control chính chưa thể triển khai.
- **Not applicable:** control không liên quan trong bối cảnh đã xác minh; cần ghi lý do.
- **Candidate:** control có vẻ phù hợp nhưng cần owner xác nhận hoặc evidence.

Trạng thái này giúp phân biệt control thực sự xử lý finding với control chỉ có liên quan chung.

## 9. Đánh giá design adequacy và operating effectiveness

Hai câu hỏi phải được trả lời riêng:

- **Design adequacy:** nếu control được triển khai và vận hành đúng, nó có đủ để xử lý risk scenario không?
- **Operating effectiveness:** control có thực sự được triển khai đúng và hoạt động ổn định trong phạm vi cần bảo vệ không?

Ví dụ, policy yêu cầu chỉ API service identity được kết nối database có thể có design phù hợp. Nhưng nếu security group vẫn cho phép toàn bộ subnet hoặc có credential dùng chung, operating effectiveness không đạt.

### Các trạng thái control

| Trạng thái | Ý nghĩa |
|---|---|
| Designed | Có control design hoặc policy được phê duyệt. |
| Implemented | Control đã được triển khai trong phạm vi xác định. |
| Operating | Có bằng chứng control đang hoạt động trong thời gian review. |
| Partially effective | Chỉ bao phủ một phần asset, flow hoặc điều kiện. |
| Ineffective | Control không đạt objective hoặc có bypass đã xác minh. |
| Not tested | Chưa có đủ evidence để kết luận. |
| Exception | Có ngoại lệ được phê duyệt, scope và expiry rõ ràng. |

Không gộp “designed”, “implemented” và “operating” thành một trạng thái chung. Một control có thể được thiết kế tốt nhưng chưa triển khai; hoặc đã triển khai nhưng không hoạt động đúng.

## 10. Mapping theo các nhóm finding thường gặp

| Finding | Control objective | Control có thể áp dụng | Evidence/validation |
|---|---|---|---|
| API BOLA/IDOR | Chỉ truy cập object được phép. | Server-side object authorization, tenant isolation, negative test. | Policy, code review, test A/B trên fixture. |
| Admin endpoint public | Chỉ principal và network zone được phép truy cập. | Private ingress, segmentation, MFA, identity-aware proxy. | Gateway/firewall config, test từ nguồn hợp lệ/không hợp lệ. |
| Secret trong repository | Secret không bị công bố và có thể thu hồi. | Secret manager, secret scanning, short-lived credential, rotation. | Scan result, secret inventory, revoke/rotation evidence. |
| TLS yếu | Kết nối bảo vệ tính bí mật và toàn vẹn. | TLS baseline, certificate lifecycle, secure cipher policy. | Config scan và handshake test. |
| Thiếu audit log | Hoạt động quan trọng có thể truy vết. | Centralized logging, audit policy, alert và retention. | Log event, pipeline health, alert test. |
| Dangling CNAME | Hostname chỉ trỏ tới target được kiểm soát. | DNS lifecycle review, ownership validation, decommission checklist. | Zone snapshot, provider/account evidence, retest resolution. |
| Dependency dễ bị khai thác | Component được inventory và cập nhật. | Dependency scanning, SBOM, patch process, signed artifact. | SBOM, scan, release record và version verification. |
| Cloud storage public ngoài ý muốn | Chỉ principal được phép truy cập dữ liệu. | Block public access, IAM policy, encryption, access logging. | Cloud config, policy evaluation, access test. |
| Listener không rõ owner | Chỉ dịch vụ cần thiết được công bố. | Asset/service inventory, host firewall, network policy, drift alert. | Socket inventory, firewall config, reachability test. |
| MFA thiếu trên quản trị | Quyền cao được bảo vệ bằng xác thực mạnh. | Phishing-resistant MFA, conditional access, privileged access management. | IAM policy và test sign-in. |

Các control trên là ví dụ. Chọn control cuối cùng theo kiến trúc, policy, threat model và evidence của hệ thống cụ thể.

## 11. Case study: mapping finding API authorization sang control

### 11.1 Bối cảnh

Một ứng dụng quản lý đơn hàng có API public. Pentest trên staging dùng hai tài khoản customer test phát hiện user A có thể đọc order test của user B bằng cách thay order ID. Finding đã được xác nhận bằng dữ liệu giả.

Thông tin ban đầu:

- Finding: API-SEC-014, object-level authorization missing.
- Asset: Order API, staging; API production dùng chung code path.
- Entry point: Internet qua API gateway.
- Identity: OAuth access token của customer.
- Data: order detail, địa chỉ giao hàng và trạng thái thanh toán.
- Root cause: service kiểm tra token hợp lệ nhưng không xác minh ownership của order ở server.
- Attack path: customer token → Order API → Order Service → Orders database.
- Impact: có thể truy cập dữ liệu đơn hàng ngoài quyền nếu điều kiện tương tự tồn tại ở production.

### 11.2 Xác định control objective

Control objective là: mỗi request đọc hoặc thay đổi order phải được kiểm tra quyền dựa trên principal, tenant, object ownership và trạng thái nghiệp vụ tại server. Client không được tự quyết định tenant hoặc owner chỉ bằng cách gửi ID.

### 11.3 Mapping control

| Control ID mẫu | Control | Vai trò | Mapping | Bằng chứng cần có |
|---|---|---|---|---|
| APP-AUTH-01 | Server-side object authorization | Preventive | Direct | Policy và test truy cập object của A/B. |
| APP-TENANT-02 | Tenant context isolation | Preventive | Direct | Tenant context từ identity đã xác thực; không tin header do client tự đặt. |
| SDLC-TEST-04 | Negative authorization test suite | Detective/Preventive | Direct | Automated test cho user khác tenant và role khác. |
| IAM-SVC-03 | Least privilege cho Order Service identity | Preventive | Supporting | Role database và quyền service được review. |
| LOG-API-02 | Audit access tới dữ liệu nhạy cảm | Detective | Supporting | Log principal, object reference, decision và request ID đã khử nhạy cảm. |
| IR-APP-01 | Quy trình điều tra truy cập trái phép | Corrective | Supporting | Playbook, owner và kiểm tra khả năng truy vết. |

### 11.4 Đánh giá gap

- APP-AUTH-01 chưa được triển khai nhất quán trên mọi route.
- APP-TENANT-02 có ở gateway nhưng Order Service vẫn nhận một số tenant context từ request.
- SDLC-TEST-04 chưa có negative test cho object của user khác.
- IAM-SVC-03 có quyền đọc nhiều bảng hơn mức cần thiết; cần review riêng để giảm blast radius.
- LOG-API-02 ghi request nhưng chưa ghi quyết định authorization theo cách có thể truy vết.

### 11.5 Kế hoạch remediation

1. Sửa authorization trong Order Service và dùng principal/tenant context đã xác thực.
2. Thêm test positive và negative cho mọi operation đọc/sửa order.
3. Kiểm tra route khác sử dụng chung repository hoặc service method.
4. Thu hẹp database role của Order Service theo chức năng.
5. Bổ sung audit event tối thiểu để điều tra truy cập object bất thường.
6. Retest trên staging bằng hai tài khoản và tài nguyên giả.
7. Xác minh production deployment version và theo dõi alert sau release.

### 11.6 Tiêu chí đóng finding

- User A đọc được order của A theo policy.
- User A không đọc hoặc sửa được order của B.
- Thay đổi tenant ID hoặc object ID từ client không vượt quyền.
- Support role chỉ truy cập object theo case assignment và policy.
- Negative test chạy trong pipeline và có kết quả lưu.
- Database role không còn quyền thừa được xác định.
- Log đủ thông tin điều tra nhưng không chứa token hoặc dữ liệu nhạy cảm thừa.
- Owner và reviewer xác nhận bằng chứng retest.

WAF rule có thể được dùng tạm thời nếu có pattern phù hợp, nhưng không thay thế authorization server-side. Nếu remediation chưa hoàn tất, ghi rõ compensating control, phạm vi, owner, expiry và residual risk.

## 12. Case study: mapping finding exposed management port

Một host chạy giao diện quản trị trên cổng riêng. Review phát hiện cổng có thể truy cập từ user subnet ngoài nhu cầu vận hành.

### Finding và root cause

- Asset: management service trên VM.
- Entry point: user network.
- Root cause: firewall rule cho phép subnet quá rộng; service bind trên interface không cần thiết.
- Impact: tăng khả năng dò tìm và truy cập giao diện quản trị.

### Control mapping

| Control objective | Control | Evidence |
|---|---|---|
| Chỉ management network được kết nối | Network segmentation và firewall allowlist | Rule và test reachability từ hai zone. |
| Quản trị cần danh tính mạnh | MFA và privileged access management | IAM policy và sign-in test. |
| Giảm bề mặt listener | Bind address và host firewall baseline | Socket inventory và host config. |
| Phát hiện thay đổi | Firewall/DNS/configuration audit | Audit event và alert test. |
| Quản lý ngoại lệ | Change approval và expiry | Ticket, approver và review date. |

Sau remediation, kiểm tra đường quản trị hợp lệ vẫn hoạt động qua bastion hoặc proxy được phê duyệt; user subnet không còn truy cập trực tiếp. Ghi bằng chứng trước/sau và cập nhật inventory.

## 13. Compensating control và residual risk

Compensating control là biện pháp thay thế hoặc bổ sung được dùng khi control chính chưa thể triển khai đầy đủ. Nó cần có:

- Lý do control chính chưa khả thi.
- Risk scenario và phạm vi cần bù đắp.
- Cơ chế giảm rủi ro và giới hạn.
- Asset, endpoint, identity hoặc dữ liệu được bao phủ.
- Owner, approver và ngày hết hạn.
- Evidence về cấu hình và kiểm thử.
- Kế hoạch triển khai control chính hoặc đánh giá lại.

Ví dụ, trong lúc chờ sửa code authorization, có thể giới hạn API route qua gateway và giảm quyền truy cập. Tuy nhiên, gateway không luôn có đủ ngữ cảnh object ownership nên không được tuyên bố đã loại bỏ hoàn toàn BOLA nếu chưa kiểm chứng.

Residual risk là phần rủi ro còn lại sau khi control hoạt động. Ghi rõ khả năng khai thác, impact, coverage gap, dependency và giới hạn evidence. Risk acceptance cần người có thẩm quyền phê duyệt, scope và expiry; mapping control không tự động đồng nghĩa rủi ro đã được chấp nhận.

## 14. Đánh giá coverage và control gap

Các loại gap thường gặp:

- **Missing control:** chưa có control cho objective cần thiết.
- **Design gap:** control hiện có không đủ để xử lý risk scenario.
- **Implementation gap:** control chưa được triển khai trên một phần tài sản.
- **Configuration gap:** cấu hình sai hoặc drift khỏi baseline.
- **Operating gap:** control không được thực hiện đúng chu kỳ hoặc không có bằng chứng.
- **Monitoring gap:** không phát hiện được khi control thất bại.
- **Ownership gap:** không có người chịu trách nhiệm hoặc escalation.
- **Evidence gap:** chưa đủ bằng chứng để kết luận control hiệu lực.
- **Exception gap:** ngoại lệ không có expiry, approver hoặc review.

### Đo coverage

Coverage phải có mẫu số rõ ràng. Ví dụ:

~~~text
Control coverage =
Số asset/operation được control bảo vệ và xác minh
------------------------------------------------- x 100%
Tổng số asset/operation thuộc scope cần bảo vệ
~~~

Giả sử có 80 API operation trong scope, 68 operation có authorization policy được xác minh. Coverage theo tiêu chí này là 85%. Con số không chứng minh policy đúng; cần kiểm tra design và operating effectiveness bằng test case.

Có thể đo riêng:

- Asset coverage.
- Endpoint/operation coverage.
- Identity/role coverage.
- Environment coverage.
- Logging/alert coverage.
- Evidence freshness.

Không cộng các tỷ lệ khác nhau thành một con số tổng nếu chưa có phương pháp weighting rõ ràng.

## 15. Kiểm tra hiệu lực control

Chọn phương pháp kiểm tra phù hợp với control:

| Control | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Authorization | Positive/negative test bằng user và object giả. | Chỉ thao tác được object thuộc quyền. |
| Network segmentation | Test từ source zone hợp lệ và không hợp lệ. | Luồng cần thiết hoạt động; luồng khác bị chặn. |
| MFA | Review policy và test sign-in theo role. | Quyền cao yêu cầu MFA phù hợp. |
| Secret management | Review secret inventory, access policy và rotation evidence. | Secret không hardcode và có thể revoke/rotate. |
| Logging | Tạo event test và truy vết end-to-end. | Event đến đúng nơi, có actor/time và alert khi cần. |
| DNS lifecycle | Đối chiếu zone, target ownership và decommission record test. | Không còn dangling record trong scope. |
| Patch management | Đối chiếu asset version, deployment và scan retest. | Phiên bản được sửa đúng trên toàn bộ scope. |
| Backup/recovery | Restore exercise theo kế hoạch. | RTO/RPO đạt mục tiêu và dữ liệu khôi phục hợp lệ. |

Kiểm thử phải được phê duyệt, dùng dữ liệu giả khi có thể và tuân thủ giới hạn tác động. Một screenshot cấu hình không thay thế kiểm tra hành vi; một lần test thành công cũng không chứng minh mọi asset đều được bao phủ.

## 16. Ưu tiên mapping và remediation

Ưu tiên dựa trên:

- Mức độ nghiêm trọng và độ tin cậy của finding.
- Exploitability, exposure và dấu hiệu khai thác thực tế.
- Business criticality và data classification.
- Attack path, privilege và blast radius.
- Control gap và mức độ bao phủ.
- Khả năng triển khai, dependency và thời gian khắc phục.
- Residual risk trong thời gian chờ.

Một control dùng chung có thể giảm nhiều finding. Ví dụ, quản lý service identity và least privilege có thể giảm rủi ro ở API, database, storage và cloud control plane. Tuy nhiên, cần xác định từng đường đi được bảo vệ và kiểm thử riêng, không coi việc triển khai một nền tảng IAM là giải pháp tự động cho mọi lỗi authorization.

### Kế hoạch hành động

Mỗi action nên có:

1. Finding và control gap liên quan.
2. Hành động xử lý nguyên nhân gốc.
3. Owner kỹ thuật và approver khi cần.
4. Asset/environment được bao phủ.
5. Deadline và milestone.
6. Dependency hoặc change window.
7. Compensating control trong thời gian chờ.
8. Retest criteria và evidence cần lưu.

## 17. Quản lý mapping theo vòng đời

Mapping phải được cập nhật khi bối cảnh thay đổi:

- Finding được xác nhận, gộp, phân loại lại hoặc đóng.
- Asset, endpoint, domain hoặc cloud resource được thêm/xóa.
- API authorization, IAM role, network policy hoặc DNS target thay đổi.
- Control được thay thế, nâng cấp hoặc chuyển owner.
- Framework hoặc control catalog đổi phiên bản.
- Exception hết hạn hoặc risk acceptance được review.
- Retest cho thấy control không còn hiệu lực hoặc có bypass mới.

Giữ lịch sử mapping và evidence. Không ghi đè kết quả kiểm thử cũ vì nó giúp chứng minh control đã thay đổi như thế nào theo thời gian.

### Chỉ số theo dõi

- Finding-to-control mapping coverage.
- Tỷ lệ finding có root cause được xác minh.
- Tỷ lệ control có owner và evidence hiện hành.
- Tỷ lệ control được test theo chu kỳ.
- Số design gap và implementation gap còn mở.
- Số asset/endpoint chưa được control bao phủ.
- Số compensating control hoặc exception quá hạn.
- Tỷ lệ remediation retest thành công.
- Residual risk theo business service và attack path.

Chỉ số cần scope, mẫu số, thời điểm và phương pháp tính. Mapping coverage cao không đồng nghĩa rủi ro thấp nếu control được map nhưng chưa hoạt động.

## 18. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chọn control theo từ khóa finding | Có thể không xử lý nguyên nhân gốc. | Phân tích weakness, precondition và attack path trước. |
| Một finding chỉ map một control | Bỏ sót lớp preventive, detective và corrective. | Dùng mapping nhiều-nhiều theo objective. |
| Gắn framework ID để chứng minh compliance | Mapping không chứng minh triển khai hoặc hiệu lực. | Thu thập evidence và test operating effectiveness. |
| Coi sản phẩm đã mua là control đã hoạt động | Có thể chưa cấu hình hoặc không bao phủ tài sản. | Xác minh deployment, scope và hành vi runtime. |
| Dùng compensating control vĩnh viễn | Rủi ro tạm thời có thể bị quên. | Owner, expiry, approver và kế hoạch control chính. |
| Bỏ qua residual risk | Người ra quyết định không biết phần rủi ro còn lại. | Ghi impact, likelihood, gap và giới hạn evidence. |
| Dùng coverage không có mẫu số | Tỷ lệ không thể diễn giải hoặc so sánh. | Công bố scope, population và tiêu chí đạt. |
| Không retest sau remediation | Control có thể chưa giải quyết root cause hoặc có bypass. | Retest positive/negative và cập nhật evidence. |
| Không cập nhật mapping khi hệ thống đổi | Mapping trở nên lỗi thời. | Đồng bộ với change, release và asset lifecycle. |

## 19. Checklist mapping finding sang control

- [ ] Finding có ID, asset, owner, evidence, impact và confidence.
- [ ] Root cause, precondition và attack path đã được phân tích.
- [ ] Control objective mô tả rõ kết quả bảo vệ cần đạt.
- [ ] Control được chọn xử lý nguyên nhân hoặc giới hạn tác động có căn cứ.
- [ ] Preventive, detective, corrective và recovery control được xem xét.
- [ ] Mapping nhiều-nhiều được dùng khi finding hoặc control có nhiều lớp.
- [ ] Control ID, framework/version và phạm vi áp dụng được ghi.
- [ ] Owner, implementation, asset coverage và evidence được xác định.
- [ ] Design adequacy và operating effectiveness được đánh giá riêng.
- [ ] Missing/design/implementation/operating/monitoring/evidence gap được phân loại.
- [ ] Compensating control có scope, approver, expiry và kế hoạch thay thế.
- [ ] Residual risk được ghi và chấp nhận theo thẩm quyền.
- [ ] Remediation có owner, due date, dependency và retest criteria.
- [ ] Mapping được cập nhật theo release, change và retest.

## 20. Tự kiểm tra

**Tình huống 1:** Một API có lỗi BOLA. Nhóm đề xuất thêm WAF rule và đánh dấu finding đã được control bao phủ. Cách đánh giá này đã đủ chưa?

**Gợi ý trả lời:** Chưa. WAF có thể giảm một số request nhưng không bảo đảm server kiểm tra object ownership. Cần mapping direct control là server-side authorization, tenant isolation và negative test; WAF chỉ là compensating/supporting control nếu được xác minh.

**Tình huống 2:** Tổ chức đã mua SIEM và có dashboard. Có thể đánh dấu control logging/monitoring là operating không?

**Gợi ý trả lời:** Không chỉ dựa vào việc mua sản phẩm hoặc có dashboard. Cần xác minh nguồn log, coverage, actor/timestamp, pipeline health, retention, alert rule và kiểm thử event end-to-end.

**Tình huống 3:** Một control được triển khai trên 90% server trong scope. Có thể kết luận control coverage là 90% không?

**Gợi ý trả lời:** Chỉ khi mẫu số là toàn bộ server cần bảo vệ và tiêu chí “được triển khai” đã được xác minh. Cần tách coverage theo asset, environment và service; đồng thời kiểm tra control có hoạt động hiệu quả trên 90% đó hay không.

**Bài tập áp dụng:** Chọn ba finding đã xác minh trong một ứng dụng hoặc môi trường cloud: một lỗi authorization, một cấu hình exposure và một thiếu sót logging. Với từng finding, ghi asset, root cause, entry point, attack path, impact và evidence. Xác định control objective; map ít nhất một direct control, một supporting/detective control và một corrective action. Lập mapping matrix với owner, coverage, evidence, design/operating status, gap, residual risk và retest criteria. Dùng dữ liệu test và phạm vi được phê duyệt khi kiểm tra hiệu lực.

## Kết luận

Mapping finding sang control biến phát hiện bảo mật thành kế hoạch kiểm soát có thể đo lường. Cần hiểu nguyên nhân gốc và attack path, xác định control objective, chọn control theo đúng vai trò, ghi rõ owner và phạm vi, rồi kiểm chứng bằng evidence. Mapping có thể là nhiều-nhiều; một control được khai báo hoặc một framework ID được gắn vào finding chưa chứng minh rủi ro đã giảm. Design adequacy, implementation, operating effectiveness, control gap và residual risk phải được đánh giá riêng và cập nhật theo vòng đời tài sản.
