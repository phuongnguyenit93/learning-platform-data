# Xác định quy trình xử lý lỗ hổng và thông tin xác thực bị lộ

Lỗ hổng bảo mật và thông tin xác thực bị lộ đều có thể tạo đường truy cập trái phép vào dịch vụ, dữ liệu hoặc hạ tầng. Tuy nhiên, cách xử lý hai loại sự cố có điểm khác nhau. Với lỗ hổng, nhóm cần xác định thành phần bị ảnh hưởng, khả năng khai thác, phạm vi phơi nhiễm, biện pháp giảm thiểu và bản sửa đã được xác minh. Với credential exposure, nhóm phải giả định thông tin xác thực có thể đã bị người khác sử dụng, thu hồi hoặc vô hiệu hóa quyền truy cập, thay thế credential, điều tra hoạt động liên quan và kiểm tra mọi nơi đang phụ thuộc vào credential đó.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, xử lý bảo mật là một năng lực vận hành cần có owner, mức độ ưu tiên, thời hạn, quyền khẩn cấp, bằng chứng và quy trình bàn giao. Một cảnh báo scanner chưa phải là remediation; một secret đã xóa khỏi file cũng chưa có nghĩa credential không còn bị lộ. Operational Readiness Review (ORR) cần xác minh rằng nhóm có thể tiếp nhận, phân loại, cô lập, khắc phục, kiểm chứng và đóng một security issue theo cách có thể truy vết.

## 1. Phạm vi và nguyên tắc xử lý

Quy trình trong bài áp dụng cho hai nhóm vấn đề:

- **Vulnerability:** Lỗi trong ứng dụng, thư viện, runtime, container image, hệ điều hành, cấu hình, dịch vụ nền tảng hoặc quy trình triển khai có thể bị lợi dụng để ảnh hưởng tính bảo mật, toàn vẹn hoặc khả dụng.
- **Credential exposure:** Password, API token, access key, private key, certificate, signing key, session token, database credential hoặc thông tin xác thực khác bị công khai, lưu sai nơi, gửi nhầm, ghi vào log hay có dấu hiệu bị truy cập trái phép.

Nguyên tắc vận hành:

1. **Ưu tiên giảm rủi ro đang tồn tại:** Nếu có khả năng khai thác hoặc credential còn hiệu lực, containment cần được xem xét ngay.
2. **Xác định phạm vi trước khi kết luận:** Một package dễ bị ảnh hưởng không đồng nghĩa mọi service đều có thể bị khai thác; một token xuất hiện trong repository không cho biết chính xác nó đã bị ai dùng.
3. **Không coi thiếu bằng chứng là bằng chứng an toàn:** Nếu chưa xác minh được credential đã bị sử dụng hay chưa, xử lý theo giả định thận trọng.
4. **Giữ khả năng hoạt động của dịch vụ:** Chọn biện pháp có thể giảm rủi ro mà không tạo outage mới; với key hoặc credential quan trọng, chuẩn bị rotation và chuyển đổi consumer.
5. **Bảo toàn bằng chứng:** Giữ audit log, timestamp, digest, finding và quyết định; không đưa secret nguyên văn vào ticket hoặc chat.
6. **Một owner chịu trách nhiệm đến khi đóng:** Security, service, platform, data và business có thể cùng tham gia nhưng phải có người điều phối và người chịu trách nhiệm cuối.
7. **Xác minh bằng kết quả:** Chỉ đóng khi đã chứng minh bản vá/biện pháp kiểm soát có hiệu lực và rủi ro còn lại được chấp nhận đúng thẩm quyền.

## 2. Vòng đời xử lý security issue

Một quy trình thống nhất giúp đội trực biết sự việc đang ở trạng thái nào và bước tiếp theo thuộc về ai.

~~~mermaid
flowchart TD
    A[Finding or exposure reported] --> B[Create security record]
    B --> C[Triage severity and scope]
    C --> D{Active or urgent risk?}
    D -->|Yes| E[Contain and escalate]
    D -->|No| F[Plan remediation]
    E --> F
    F --> G[Patch, rotate or mitigate]
    G --> H[Validate fix and access state]
    H --> I{Risk reduced and evidence complete?}
    I -->|No| F
    I -->|Yes| J[Close with owner approval]
    J --> K[Review and improve controls]
~~~

Các trạng thái nên được định nghĩa rõ:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| New | Finding hoặc exposure vừa được tiếp nhận | Có record và nguồn phát hiện |
| Triaging | Đang xác định mức độ, tài sản và phạm vi | Có owner điều tra |
| Containing | Đang hạn chế khả năng khai thác hoặc sử dụng credential | Biện pháp containment và người thực hiện được ghi nhận |
| Remediating | Đang vá, cấu hình lại, revoke hoặc rotate | Có kế hoạch và deadline |
| Validating | Đang kiểm tra bản sửa và trạng thái truy cập | Có test/evidence |
| Exception | Chưa thể khắc phục, đang chấp nhận rủi ro có thời hạn | Có approver, compensating control và ngày xem xét |
| Closed | Đã xử lý và xác minh | Evidence, owner sign-off và follow-up hoàn tất |

Không chuyển thẳng từ New sang Closed chỉ vì scanner không còn báo finding. Cần xác định nguyên nhân biến mất, phiên bản đã quét và phạm vi scan có đúng không.

## 3. Tiếp nhận phát hiện và tạo hồ sơ

Nguồn phát hiện có thể đến từ:

- SAST, DAST, SCA, container scan, infrastructure scan hoặc secret scanner.
- Advisory của nhà cung cấp, CVE feed hoặc thông báo từ cloud provider.
- Penetration test, security assessment hoặc audit.
- Monitoring, WAF, EDR, SIEM hoặc cảnh báo hành vi bất thường.
- Developer, operator, support hoặc người dùng báo cáo.
- Credential scanner phát hiện secret trong repository, artifact, log hoặc ticket.
- Incident response phát hiện dấu hiệu truy cập trái phép.

Mỗi finding cần một record duy nhất để liên kết điều tra, remediation, change và bằng chứng. Record tối thiểu gồm:

- Security issue ID và incident ID nếu đã kích hoạt incident.
- Loại issue: vulnerability, exposed credential, suspicious access hoặc policy violation.
- Nguồn phát hiện và thời điểm.
- Service, asset, environment, region và owner.
- Finding ID, CVE/advisory hoặc loại credential; không lưu giá trị secret.
- Phiên bản thành phần, image digest hoặc config revision có liên quan.
- Mô tả tác động và bằng chứng đã redaction.
- Mức độ ban đầu, trạng thái khai thác và phạm vi phơi nhiễm.
- Người triage, người phê duyệt, deadline và trạng thái.
- Liên kết tới ticket remediation, change record, deployment và validation.

Nếu finding chứa secret nguyên văn, hạn chế quyền truy cập record và thay nội dung bằng reference an toàn. Không sao chép token hoặc private key vào issue để “giúp nhóm dễ kiểm tra”.

## 4. Đánh giá lỗ hổng: không chỉ dựa vào điểm số

CVSS có thể giúp mô tả mức độ kỹ thuật của một lỗ hổng, nhưng không tự quyết định mức ưu tiên trong môi trường cụ thể. Nhóm cần kết hợp khả năng khai thác, mức phơi nhiễm, tầm quan trọng của tài sản, dữ liệu bị ảnh hưởng và biện pháp kiểm soát hiện có.

Các câu hỏi triage:

- Thành phần hoặc phiên bản nào bị ảnh hưởng?
- Thành phần đó có thực sự được triển khai hoặc được nạp khi chạy không?
- Code path bị ảnh hưởng có được kích hoạt trong cấu hình hiện tại không?
- Service có public exposure hay chỉ nằm trong mạng nội bộ?
- Kẻ tấn công cần quyền hoặc điều kiện nào?
- Có bằng chứng khai thác đang diễn ra hoặc dấu hiệu xâm nhập không?
- Có dữ liệu nhạy cảm, quyền quản trị hoặc luồng nghiệp vụ quan trọng liên quan không?
- Có biện pháp giảm thiểu đang hoạt động và đã được kiểm chứng không?
- Có bản vá chính thức, workaround hoặc cấu hình giảm rủi ro không?

### Ma trận ưu tiên minh họa

| Mức | Dấu hiệu | Hành động vận hành |
|---|---|---|
| Critical | Đang bị khai thác hoặc có nguy cơ rất cao; ảnh hưởng tài sản public/quan trọng, dữ liệu hoặc quyền đặc biệt | Kích hoạt security incident, containment ngay, remediation khẩn cấp và cập nhật liên tục |
| High | Có thể khai thác trong điều kiện thực tế, phạm vi ảnh hưởng lớn hoặc có đường truy cập đáng kể | Ưu tiên cao, owner rõ, deadline ngắn theo policy và theo dõi tiến độ |
| Medium | Có điều kiện khai thác hạn chế hoặc ảnh hưởng có phạm vi | Lập kế hoạch remediation trong chu kỳ được quy định |
| Low | Khả năng khai thác thấp, tác động hạn chế hoặc có kiểm soát hiệu quả | Đưa vào backlog có owner, deadline và kiểm tra định kỳ |
| Informational | Khuyến nghị hardening hoặc finding chưa chứng minh rủi ro thực tế | Ghi nhận, đánh giá và cải thiện theo kế hoạch |

Các mức và thời hạn cụ thể phải theo chính sách tổ chức. Bảng này là khung tham khảo; không dùng như SLA mặc định cho mọi môi trường.

### Kết hợp exploitability và business impact

Một lỗ hổng có điểm kỹ thuật cao nhưng chỉ tồn tại trong image không được triển khai có thể có mức ưu tiên khác với một lỗ hổng có điểm thấp hơn nhưng đang được khai thác trên endpoint public. Ngược lại, thành phần nội bộ có thể trở thành đường lateral movement nếu kẻ tấn công đã có foothold.

Đánh giá cần xem cả:

- Exploit maturity và dấu hiệu khai thác thực tế.
- Asset criticality và exposure.
- Data classification và privilege boundary.
- Blast radius nếu bị khai thác.
- Khả năng phát hiện và containment.
- Thời gian cần để vá và rủi ro do bản vá gây ra.

Không hạ severity chỉ vì chưa có log cho thấy bị khai thác. Log có thể thiếu hoặc đã bị ảnh hưởng.

## 5. Xác định phạm vi tài sản bị ảnh hưởng

Trước khi vá, cần biết finding nằm ở đâu và còn tồn tại ở đâu. Một thư viện có thể xuất hiện trong nhiều image, service, function, worker hoặc build artifact.

Nguồn xác định phạm vi:

- SBOM và dependency graph.
- Container registry và image digest.
- Runtime inventory hoặc deployment inventory.
- Package manager, lockfile và build manifest.
- CMDB/service catalog và owner mapping.
- IaC repository và configuration inventory.
- Cloud asset inventory và identity inventory.
- Endpoint, hostname, region, account và network exposure.

### Phân biệt dependency trực tiếp và gián tiếp

Dependency trực tiếp được khai báo bởi ứng dụng. Dependency gián tiếp được kéo vào bởi một package khác. Một scanner có thể báo package bị ảnh hưởng dù ứng dụng không gọi code path liên quan; cần xác minh khả năng sử dụng nhưng không bỏ qua chỉ vì dependency là gián tiếp.

### Kiểm tra artifact đang chạy

Không chỉ quét repository hiện tại. Một image cũ có thể vẫn chạy trong production, một worker ít được deploy có thể chưa nhận bản vá, hoặc một region có rollout chưa hoàn tất.

Đối chiếu:

- Source revision và dependency version.
- Artifact digest đã build.
- Digest thực tế trên runtime.
- Environment/region/instance đang chạy.
- Rollout status và instance còn version cũ.
- Artifact trong registry hoặc cache có thể được deploy lại.

Finding chỉ được coi là remediation đầy đủ khi mọi bản triển khai thuộc phạm vi đã được vá, loại bỏ hoặc có exception được phê duyệt.

## 6. Đánh giá credential exposure

Credential exposure xảy ra khi thông tin xác thực xuất hiện ở nơi người không được phép có thể truy cập hoặc khi có dấu hiệu credential đã bị sử dụng trái phép. Không cần chứng minh đã có người tải secret thì mới xử lý.

### Phân loại credential

| Loại | Ví dụ | Rủi ro chính |
|---|---|---|
| User password | Tài khoản quản trị hoặc tài khoản dịch vụ | Đăng nhập trái phép, reuse trên hệ thống khác |
| API token | Token truy cập SaaS hoặc service API | Gọi API theo quyền được cấp |
| Cloud access key | Access key/service account credential | Truy cập tài nguyên cloud và tạo tài nguyên trái phép |
| Database credential | Password hoặc connection credential | Đọc/sửa/xóa dữ liệu |
| SSH/private key | Khóa truy cập host hoặc automation | Truy cập máy và hệ thống phụ thuộc |
| TLS private key | Khóa của certificate server/client | Mạo danh endpoint hoặc giải mạo tùy loại khóa |
| Code-signing key | Khóa ký package/image/release | Ký artifact giả mạo có vẻ đáng tin |
| Session/refresh token | Cookie hoặc token phiên | Chiếm phiên người dùng hoặc workload |
| Encryption key | Khóa mã hóa dữ liệu | Ảnh hưởng tính bí mật và khả năng truy cập dữ liệu |
| Recovery/bootstrap secret | Secret dùng khi khôi phục hoặc khởi tạo | Mở đường truy cập rộng trong tình huống khẩn cấp |

### Xác định phạm vi quyền

Với từng credential, cần xác định:

- Identity hoặc principal sở hữu credential.
- Issuer/provider và account/tenant.
- Scope, role, permission và resource có thể truy cập.
- Thời hạn, trạng thái và cơ chế revoke.
- Những service, job, pipeline hoặc người dùng đang phụ thuộc.
- Nơi credential được lưu hoặc sử dụng.
- Thời điểm credential có thể đã bị lộ.
- Log/audit nào có thể xác minh hoạt động.

Không ghi giá trị secret vào hồ sơ. Dùng fingerprint, key ID, credential ID hoặc reference do hệ thống cấp để nhận diện.

### Xử lý theo giả định thận trọng

Nếu credential đã xuất hiện trong public repository, log chia sẻ rộng, artifact hoặc thiết bị không được kiểm soát, hãy coi credential có khả năng bị lộ cho đến khi đã revoke/rotate và xác minh. Việc xóa file hoặc thu hồi quyền truy cập vào nơi chứa secret không làm mất các bản sao đã được tải xuống.

## 7. Quy trình xử lý vulnerability từ triage đến đóng

### Bước 1: Xác nhận finding

- Kiểm tra finding ID, package/component và version.
- Xác định source/artifact/runtime có thực sự chứa thành phần đó.
- Xác nhận advisory, affected range và fixed version từ nguồn đáng tin cậy.
- Kiểm tra false positive, nhưng lưu bằng chứng nếu loại trừ.
- Ghi nhận exploit status và exposure.

Không tắt finding chỉ vì scanner không tái hiện được trong một lần chạy. Xác định scanner version, database freshness, target và cấu hình scan.

### Bước 2: Đánh giá tác động và ưu tiên

- Xác định service owner và asset criticality.
- Đánh giá public/internal exposure và trust boundary.
- Xác định dữ liệu, quyền và hành trình bị ảnh hưởng.
- Kiểm tra dấu hiệu khai thác và telemetry liên quan.
- Đặt severity, response deadline và escalation.

### Bước 3: Containment

Nếu rủi ro đang hoạt động, chọn biện pháp tạm thời:

- Tắt feature hoặc endpoint bị ảnh hưởng.
- Chặn route hoặc giới hạn access tại gateway/WAF.
- Cô lập workload hoặc segment mạng theo runbook.
- Hạ quyền, revoke token hoặc chặn principal.
- Tăng logging/monitoring phù hợp để phát hiện hành vi liên quan.
- Chuyển traffic sang thành phần đã vá nếu có phương án an toàn.

Containment phải có phạm vi, owner, thời hạn và điều kiện gỡ bỏ. Tránh rule chặn quá rộng làm mất dịch vụ mà không giảm đáng kể rủi ro.

### Bước 4: Chọn remediation

Các phương án có thể gồm:

- Nâng package/runtime lên phiên bản đã vá.
- Áp dụng vendor patch hoặc hotfix đã xác minh.
- Thay cấu hình không an toàn.
- Tắt hoặc loại bỏ thành phần không cần thiết.
- Thêm kiểm tra đầu vào hoặc policy phù hợp.
- Thay dependency bằng thành phần được hỗ trợ.
- Thực hiện migration hoặc rebuild artifact.

Ưu tiên bản vá chính thức và quy trình build có thể truy vết. Không tải binary không rõ nguồn hoặc tự sửa package production bằng thao tác thủ công không được kiểm soát.

### Bước 5: Kiểm tra và triển khai

- Review diff và dependency changes.
- Chạy unit/integration/regression test theo ảnh hưởng.
- Chạy scan lại trên artifact mới.
- Kiểm tra compatibility, performance và data migration.
- Lưu source SHA, build run, artifact digest và approval.
- Rollout có guardrail, canary hoặc batch khi phù hợp.

### Bước 6: Xác minh remediation

- Xác minh runtime đang chạy artifact/config đã sửa.
- Quét lại đúng môi trường và phạm vi.
- Kiểm tra finding không còn trong các asset thuộc scope.
- Xác minh biện pháp containment không còn cần thiết hoặc được chuyển thành control chính thức.
- Kiểm tra SLI, error rate và hành trình nghiệp vụ sau thay đổi.
- Theo dõi dấu hiệu khai thác hoặc truy cập bất thường.

### Bước 7: Đóng và cải thiện

Ghi remediation evidence, owner sign-off, risk residual, exception đã đóng và hành động ngăn tái diễn. Nếu lỗ hổng xuất phát từ dependency cũ hoặc thiếu patch process, cập nhật pipeline, inventory và lịch scanning.

## 8. Quy trình xử lý credential bị lộ

Credential exposure cần phản ứng nhanh vì credential có thể còn hiệu lực ngay cả khi file đã bị xóa. Trình tự phụ thuộc loại credential và khả năng chuyển đổi consumer, nhưng cần bao phủ các bước sau.

### Bước 1: Tạo incident và hạn chế lan truyền

- Tạo security incident hoặc credential exposure record.
- Hạn chế quyền truy cập vào nơi đang chứa secret.
- Không chia sẻ thêm giá trị credential qua chat, ticket hoặc email.
- Ghi nhận vị trí, thời điểm phát hiện, credential ID/fingerprint và người phát hiện.
- Bảo toàn log/audit và bản tham chiếu đã redaction.
- Xác định owner, issuer, scope và consumer phụ thuộc.

Nếu credential có quyền cao, public exposure hoặc dấu hiệu sử dụng trái phép, escalate ngay theo security incident process. Không chờ hoàn tất toàn bộ điều tra mới bắt đầu containment.

### Bước 2: Revoke hoặc vô hiệu hóa credential cũ

Nếu credential có thể bị sử dụng trái phép, thu hồi hoặc disable credential cũ theo quy trình của issuer. Với token có session hoặc refresh token, xem xét revoke cả session/token family liên quan. Với access key, disable key và kiểm tra role/session đã phát sinh.

Một số hệ thống cần overlap ngắn để tránh outage khi chuyển đổi. Nếu phải duy trì credential cũ trong khoảng chuyển tiếp, cần đánh giá rủi ro, giới hạn thời gian và giám sát chặt. Không để overlap trở thành trạng thái lâu dài.

### Bước 3: Tạo credential thay thế an toàn

- Tạo credential mới qua secret manager, KMS hoặc identity provider được quản lý.
- Cấp đúng scope và quyền tối thiểu.
- Ưu tiên credential ngắn hạn/workload identity nếu kiến trúc hỗ trợ.
- Không tái sử dụng secret cũ hoặc dùng chung credential giữa service.
- Ghi credential ID/version, không ghi giá trị.

### Bước 4: Chuyển đổi consumer

Lập danh sách workload, job, pipeline, service và operator đang dùng credential. Cập nhật secret reference, triển khai hoặc reload theo runbook. Xác minh từng consumer sử dụng credential mới và không còn gọi bằng credential cũ.

### Bước 5: Xác minh và thu hồi hoàn toàn

- Kiểm tra issuer xác nhận credential cũ đã revoked/disabled.
- Thử truy cập có kiểm soát để xác minh credential cũ không còn được chấp nhận, nếu policy cho phép.
- Xác minh consumer hoạt động với credential mới.
- Kiểm tra log/audit sau thời điểm revoke để phát hiện lần dùng tiếp theo.
- Thu hồi quyền tạm thời và xóa bản sao secret khỏi nơi không cần thiết.
- Cập nhật inventory, owner và rotation metadata.

### Bước 6: Điều tra việc sử dụng credential

Tìm kiếm hoạt động theo identity, key ID, principal, source IP, device, region, API action và thời gian. So sánh với baseline hợp lệ; xác định tài nguyên, dữ liệu hoặc quyền đã bị truy cập. Nếu có dấu hiệu compromise, mở rộng thành security incident theo quy trình ứng phó xâm nhập.

Không chỉ kiểm tra log từ thời điểm phát hiện. Xác định earliest known exposure và thời gian credential có thể đã tồn tại ở nơi công khai.

## 9. Thứ tự rotation để giảm downtime

Rotation không chỉ là tạo secret mới. Cần chuyển tất cả consumer và xác nhận không còn phụ thuộc vào credential cũ.

Một trình tự thường dùng khi hệ thống hỗ trợ hai credential đồng thời:

1. Xác nhận owner, consumer inventory và rollback/contingency.
2. Tạo credential mới với scope tối thiểu.
3. Lưu credential mới vào secret manager.
4. Cập nhật một consumer thử nghiệm hoặc canary.
5. Xác minh authentication, authorization và hành vi nghiệp vụ.
6. Chuyển các consumer còn lại theo batch.
7. Theo dõi lỗi xác thực và audit event.
8. Xác nhận không còn consumer sử dụng credential cũ.
9. Revoke credential cũ.
10. Kiểm tra lại consumer và audit sau revoke.

Nếu credential cũ đã bị lộ và nguy cơ sử dụng đang cao, việc duy trì overlap có thể không chấp nhận được. Khi đó cần ưu tiên revoke nhanh, dùng phương án tạm thời đã được phê duyệt hoặc chấp nhận gián đoạn có kiểm soát. Quyết định phải do incident/security owner có thẩm quyền đưa ra.

### Các phụ thuộc cần tính đến

- Secret cache hoặc environment variable chỉ cập nhật sau restart.
- Connection pool giữ connection đã xác thực bằng credential cũ.
- Long-running worker chưa reload secret.
- CI/CD variable hoặc scheduled job giữ bản sao cũ.
- External provider cần thời gian propagation.
- Certificate trust chain có overlap/expiry riêng.
- Credential được nhúng trong backup, image hoặc snapshot.

Đừng kết luận rotation hoàn tất chỉ vì secret manager đã có version mới. Cần xác minh runtime consumer thực tế đã dùng version đó.

## 10. Xử lý theo loại credential

### Password người dùng hoặc tài khoản dịch vụ

- Reset password qua identity provider.
- Revoke session và refresh token nếu có thể.
- Kiểm tra password reuse và các hệ thống dùng chung credential.
- Xác minh MFA, recovery method và thiết bị tin cậy.
- Với service account, cập nhật toàn bộ workload và job.
- Kiểm tra login history, failed attempts và thay đổi quyền.

Không gửi password mới qua kênh chat thông thường. Dùng cơ chế cấp/reset an toàn của tổ chức.

### API token và SaaS token

- Xác định token ID, issuer, scope, expiry và owner.
- Revoke token cũ; nếu cần, revoke cả token family hoặc session liên quan.
- Tạo token mới với scope tối thiểu và expiry phù hợp.
- Cập nhật consumer, webhook, integration và scheduled job.
- Kiểm tra audit log theo API action và resource.
- Xác minh token cũ không còn hoạt động.

Nếu token thuộc ứng dụng bên thứ ba, cần kiểm tra khả năng revoke, thời gian hiệu lực và quy trình liên hệ provider.

### Cloud access key và workload identity

- Xác định principal, account/project/subscription và quyền.
- Disable/revoke access key bị lộ.
- Xem xét session, role assumption hoặc token được tạo từ key đó.
- Kiểm tra audit log của control plane và data plane.
- Tìm tài nguyên mới, policy thay đổi, key mới hoặc role binding bất thường.
- Chuyển workload sang identity ngắn hạn hoặc federation nếu có thể.
- Xác minh quyền mới và workload hoạt động.

Disable một access key không nhất thiết thu hồi ngay mọi session đã được tạo từ key đó. Cần theo dõi cơ chế session của provider và thực hiện revoke/expire theo quy trình phù hợp.

### Database credential

- Xác định database, schema, role và quyền đọc/ghi/DDL.
- Revoke hoặc đổi password/credential.
- Cập nhật secret reference và connection pool.
- Kiểm tra connection còn mở bằng credential cũ.
- Kiểm tra query/audit log trong khoảng exposure.
- Xác minh quyền không vượt quá nhu cầu service.
- Đối soát dữ liệu nếu có dấu hiệu truy cập hoặc thay đổi trái phép.

Không chỉ đổi password ở một nơi nếu credential còn được lưu trong worker, migration job, backup tool hoặc BI connector.

### SSH/private key

- Xác định public key fingerprint, account và host được phép truy cập.
- Gỡ public key khỏi authorized key/identity inventory.
- Thu hồi certificate hoặc key authorization nếu dùng SSH CA.
- Thay credential của automation và deploy system.
- Kiểm tra login/audit trên host liên quan.
- Xác minh không còn key cũ trong image, config hoặc bootstrap script.

### TLS certificate và private key

- Xác định certificate serial, subject/SAN, issuer, expiry và consumer.
- Revoke certificate nếu private key có khả năng bị lộ và quy trình PKI hỗ trợ.
- Tạo key pair mới và cấp certificate mới qua CA.
- Cập nhật server, client, load balancer, service mesh và trust configuration.
- Kiểm tra certificate chain và client compatibility.
- Xác minh certificate cũ không còn được chấp nhận theo policy.

Với mTLS, cần kiểm tra cả client certificate và server trust store. Thay server certificate mà quên consumer trust bundle có thể gây outage.

### Code-signing key và artifact-signing identity

Đây là credential có tác động đặc biệt lớn vì có thể cho phép ký artifact hoặc release giả mạo.

- Tạm dừng signing pipeline nếu nghi ngờ key bị compromise.
- Xác định thời điểm và artifact digest đã được ký bằng key liên quan.
- Revoke hoặc thay signer identity/certificate theo quy trình.
- Kiểm tra audit log của KMS/HSM và signing service.
- Xác định artifact nào cần re-sign hoặc phát hành lại.
- Cập nhật trust policy để từ chối signer bị thu hồi.
- Xác minh downstream verifier đã nhận trust update.

Không chỉ xoay key rồi tiếp tục pipeline mà không đánh giá artifact đã ký trong khoảng exposure.

### Encryption key

Encryption key exposure có thể ảnh hưởng tính bí mật dữ liệu ngay cả khi không có dấu hiệu truy cập bất thường. Cần đánh giá loại key, dữ liệu được bảo vệ, khả năng decrypt, key version và quy trình re-encryption. Rotation key mã hóa có thể cần giữ key cũ ở trạng thái decrypt-only cho dữ liệu lịch sử; đây là quyết định khác với credential authentication. Phải có owner dữ liệu và security approver.

## 11. Secret trong Git, log, artifact và công cụ cộng tác

Credential có thể xuất hiện ở nhiều bản sao:

- Git commit, branch, tag, fork và pull request.
- CI log, build argument, test report hoặc cache.
- Container layer, package, binary hoặc source map.
- Shell history, debug output và crash dump.
- Chat, ticket, email hoặc tài liệu chia sẻ.
- Backup, snapshot, artifact retention và developer workstation.
- Monitoring label, trace attribute hoặc structured log.

### Xử lý secret đã commit

1. Revoke/rotate credential trước hoặc đồng thời với containment.
2. Xác định repository, commit, branch, tag và fork có thể chứa secret.
3. Kiểm tra credential có được dùng trong CI hoặc production không.
4. Loại secret khỏi source hiện tại và chuyển sang secret manager.
5. Làm sạch Git history nếu policy yêu cầu và có thể thực hiện an toàn.
6. Thông báo contributor/consumer cần đồng bộ repository mới.
7. Kiểm tra clone, cache, artifact và log liên quan.
8. Thêm secret scanning và policy ngăn commit mới.

Xóa secret khỏi Git history không làm credential cũ mất hiệu lực. Rewriting history có thể ảnh hưởng branch, tag và clone; cần phối hợp trước khi thực hiện. Rotation vẫn là biện pháp bắt buộc nếu credential có khả năng bị lộ.

### Secret trong log hoặc telemetry

Không chỉ xóa log rồi coi sự cố đã kết thúc. Xác định ai có quyền đọc log, retention, export destination và bản sao đã gửi. Dùng redaction/filter để ngăn tái xuất hiện, đồng thời kiểm tra credential có bị truy cập hay không.

Nếu secret đã được gửi tới hệ thống log bên ngoài, cần đánh giá retention và quy trình xóa của nhà cung cấp. Không thể giả định xóa bản ghi ở nguồn sẽ xóa mọi bản sao downstream.

## 12. Điều tra dấu hiệu credential đã bị sử dụng

Rotation làm credential cũ không còn được dùng cho truy cập mới, nhưng không tự giải quyết mọi hậu quả của việc compromise. Cần xác định hoạt động nào đã xảy ra trong khoảng exposure.

### Nguồn bằng chứng

- Identity provider sign-in và token issuance logs.
- Cloud audit/control-plane logs.
- Database authentication, query và audit logs.
- API gateway, application access log và provider audit.
- SSH authentication và host security logs.
- KMS/HSM key usage và signing audit.
- CI/CD pipeline, runner, deployment và artifact registry logs.
- Network flow, DNS và endpoint telemetry.

### Dấu hiệu cần kiểm tra

- Đăng nhập từ source IP, region, device hoặc thời gian bất thường.
- Tạo access key, token, user, role hoặc policy mới.
- Thay đổi IAM, firewall, network route hoặc security group.
- Truy cập dữ liệu ngoài pattern thông thường.
- Tạo tài nguyên, snapshot, export hoặc workload không rõ owner.
- Thay đổi pipeline, signing identity hoặc artifact.
- Tắt logging, alert hoặc security control.
- Xóa log hoặc thay đổi retention.

Không kết luận compromise chỉ từ một IP lạ; cũng không loại trừ compromise chỉ vì không có alert. Đối chiếu với baseline, change record, owner và nhiều nguồn log. Nếu có dấu hiệu truy cập trái phép, mở rộng phạm vi thành incident response theo chính sách.

### Bảo toàn bằng chứng

- Ghi thời gian phát hiện và earliest known exposure.
- Lưu log theo quy trình có integrity và access control.
- Ghi query, time range, identity và người thực hiện.
- Không chỉnh sửa bản log gốc.
- Redact secret khi tạo bản chia sẻ.
- Ghi chain of custody nếu tổ chức yêu cầu điều tra pháp lý.

## 13. Emergency change và triển khai remediation

Lỗ hổng đang bị khai thác hoặc credential có quyền cao bị lộ có thể cần emergency change. Tuy nhiên, khẩn cấp không có nghĩa là bỏ mọi kiểm soát.

Emergency change record nên có:

- Incident/security ID và lý do khẩn cấp.
- Severity, asset và impact.
- Containment đã thực hiện.
- Source/config revision và phạm vi thay đổi.
- Reviewer/approver theo quyền được ủy quyền.
- Test/scan đã chạy và kiểm tra bị hoãn.
- Artifact digest hoặc config revision.
- Rollout strategy, stop condition và rollback/roll-forward.
- Người theo dõi, dashboard và cửa sổ quan sát.
- Post-deploy validation và ngoại lệ cần đóng.

### Rollout và guardrail

Chọn canary, rolling hoặc targeted rollout nếu có thể giới hạn blast radius. Với credential rotation, có thể chuyển consumer theo batch. Với security block đang ngăn khai thác, cần theo dõi cả tỷ lệ request hợp lệ bị chặn.

Guardrail có thể gồm:

- Error rate và latency.
- Authentication failure và authorization denial.
- Database connection failure.
- Service availability và business transaction success.
- Data integrity/reconciliation.
- Unexpected access attempt sau revoke.
- Runtime version và policy compliance.

Nếu guardrail xấu đi, pause rollout hoặc chuyển sang contingency đã duyệt. Không tự động rollback một security control nếu điều đó làm hệ thống quay lại trạng thái dễ bị khai thác; có thể cần roll-forward hoặc mitigation thay thế.

## 14. Kiểm chứng sau khi vá hoặc rotate

Một issue chỉ được coi là đã xử lý khi có bằng chứng từ đúng tài sản và đúng phạm vi.

### Với vulnerability

- Build/artifact mới có version và digest xác định.
- Runtime inventory xác nhận các instance đã nhận bản sửa.
- Scanner quét đúng image/package/config mới và không còn finding trong phạm vi.
- Regression/security test xác nhận hành vi được sửa.
- Biện pháp containment được gỡ hoặc chuyển thành policy lâu dài có kiểm soát.
- SLI và hành trình nghiệp vụ không bị suy giảm.
- Không còn instance cũ hoặc artifact dễ bị deploy lại ngoài kế hoạch.

### Với credential exposure

- Issuer xác nhận credential cũ revoked/disabled.
- Consumer đã chuyển sang credential mới.
- Runtime và pipeline không còn dùng credential cũ.
- Log/audit không còn hoạt động thành công bằng credential cũ sau thời điểm revoke, hoặc mọi trường hợp còn lại đã được điều tra.
- Credential mới có scope tối thiểu và expiry phù hợp.
- Secret đã được chuyển khỏi vị trí lưu sai và có secret scanning.
- Các session/token phụ thuộc đã được revoke hoặc hết hiệu lực theo policy.
- Dấu hiệu compromise đã được đánh giá và follow-up được giao owner.

Không dùng “secret scan clean” làm bằng chứng duy nhất cho credential rotation. Scanner chỉ có thể cho biết nơi quét hiện tại không còn phát hiện pattern; nó không chứng minh credential cũ đã bị vô hiệu hóa.

## 15. Exception và chấp nhận rủi ro có thời hạn

Đôi khi không thể vá ngay vì thiếu vendor fix, compatibility, maintenance window hoặc nguy cơ gây mất dữ liệu. Khi đó cần một exception được quản lý, không phải trạng thái backlog không thời hạn.

Exception cần:

- Finding ID và tài sản bị ảnh hưởng.
- Lý do chưa thể remediation.
- Severity và business impact.
- Threat/exploitability assessment.
- Compensating control đã triển khai.
- Owner kỹ thuật và risk owner.
- Người phê duyệt đúng thẩm quyền.
- Ngày hết hạn và ngày review lại.
- Điều kiện hủy exception sớm.
- Kế hoạch remediation cuối cùng.

Compensating control có thể là giới hạn network, tắt feature, giảm quyền, WAF rule, tăng monitoring hoặc cô lập thành phần. Cần chứng minh control đang hoạt động và không bị bypass dễ dàng.

Không dùng exception để duy trì credential đã lộ nếu credential còn hiệu lực và có thể revoke/rotate. Với trường hợp không thể revoke ngay do phụ thuộc, phải có containment, thời gian chuyển đổi ngắn, người chấp nhận rủi ro và giám sát tăng cường.

### Theo dõi exception

Dashboard security cần hiển thị exception sắp hết hạn, quá hạn, không có owner hoặc compensating control chưa được kiểm tra. Khi hết hạn, issue tự chuyển escalation theo policy; không tự động gia hạn.

## 16. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Security team / security incident lead | Triage, severity, threat assessment, containment guidance và xác minh security |
| Service owner | Xác định phạm vi runtime, lập kế hoạch remediation, kiểm thử và xác nhận dịch vụ |
| Platform/cloud owner | IAM, network, runtime, secret manager, KMS và audit |
| Developer/repository owner | Sửa code/dependency, review và regression test |
| Data owner | Đánh giá dữ liệu, database credential, integrity và reconciliation |
| Release/change approver | Phê duyệt thay đổi production và ngoại lệ theo thẩm quyền |
| On-call/operations | Thực thi runbook, quan sát, ghi timeline và bàn giao |
| Risk/business owner | Chấp nhận residual risk và tác động nghiệp vụ khi cần |

Với mỗi issue, chỉ định một accountable owner chịu trách nhiệm điều phối đến khi đóng. Nhiều nhóm cùng tham gia không được làm mất trách nhiệm cuối.

## 17. Quan sát, metric và báo cáo security operations

Quy trình chỉ hoạt động khi nhóm nhìn thấy backlog, thời gian xử lý và những issue đang vượt hạn.

| Metric | Ý nghĩa |
|---|---|
| Open vulnerabilities by severity | Số finding đang mở theo mức độ |
| Time to triage | Thời gian từ phát hiện đến phân loại |
| Time to contain | Thời gian từ phát hiện đến containment |
| Time to remediate | Thời gian từ phát hiện đến remediation được xác minh |
| SLA breach count | Số finding quá hạn theo policy |
| Assets affected | Số service/artifact/runtime còn trong phạm vi |
| Credential rotation completion | Tỷ lệ consumer đã chuyển sang credential mới |
| Revocation verification | Số credential đã được issuer xác nhận vô hiệu |
| Secret recurrence | Số lần secret tiếp tục xuất hiện sau remediation |
| Exceptions expiring/overdue | Ngoại lệ sắp hết hạn hoặc quá hạn |
| Reopen rate | Finding bị mở lại sau khi đóng |
| Unowned findings | Finding chưa có accountable owner |

Không tối ưu chỉ số bằng cách đóng finding sớm khi chưa xác minh. Cần theo dõi reopen rate, phạm vi runtime và chất lượng evidence để tránh “đẹp dashboard” nhưng rủi ro còn nguyên.

### Security SLI/SLO nội bộ

Tổ chức có thể đặt mục tiêu về thời gian triage, containment, remediation và rotation theo severity. Các con số phải được phê duyệt theo risk appetite, nghĩa vụ pháp lý và năng lực vận hành. Báo cáo nên tách:

- Finding mới và finding đã xác nhận.
- Finding đang được containment.
- Finding đã vá nhưng chưa rollout hết.
- Credential đã rotate nhưng chưa xác minh toàn bộ consumer.
- Exception có thời hạn.
- Finding đã đóng với bằng chứng đầy đủ.

## 18. Runbook xử lý vulnerability

### Khi tiếp nhận

1. Tạo security issue và gắn nguồn phát hiện.
2. Xác định service, asset, owner và environment.
3. Xác minh component/version và affected range.
4. Đánh giá exploitability, exposure, business impact và dấu hiệu khai thác.
5. Đặt severity, deadline và escalation.

### Khi containment/remediation

1. Chọn biện pháp giảm rủi ro tức thời nếu cần.
2. Xác định toàn bộ artifact/runtime bị ảnh hưởng.
3. Chọn bản vá hoặc workaround đã được xác minh.
4. Tạo change record, review và test theo rủi ro.
5. Build artifact mới, lưu digest và scan evidence.
6. Rollout theo guardrail và theo dõi.

### Khi đóng

1. Xác minh runtime version/config đã sửa.
2. Scan lại đúng scope và kiểm tra regression.
3. Kiểm tra instance cũ, image cũ và deployment chưa hoàn tất.
4. Xác minh containment có thể gỡ hoặc đã thành control lâu dài.
5. Ghi residual risk, owner sign-off và evidence.
6. Cập nhật backlog, policy hoặc pipeline để ngăn tái diễn.

## 19. Runbook xử lý credential exposure

### Khi phát hiện

1. Không sao chép hoặc phát tán secret thêm.
2. Tạo security incident, ghi credential ID/fingerprint và vị trí exposure.
3. Xác định issuer, owner, scope, expiry và consumer.
4. Đánh giá public exposure, privilege và dấu hiệu sử dụng.
5. Escalate nếu credential có quyền cao hoặc có hoạt động bất thường.

### Khi containment/rotation

1. Hạn chế quyền truy cập nơi chứa secret.
2. Revoke/disable credential cũ theo mức khẩn cấp.
3. Tạo credential mới trong hệ thống quản lý phù hợp.
4. Cập nhật consumer theo inventory và kiểm tra từng nhóm.
5. Revoke session/token liên quan khi cần.
6. Xác minh credential cũ không còn được chấp nhận.
7. Theo dõi authentication/audit log và điều tra hoạt động.

### Khi đóng

1. Kiểm tra toàn bộ consumer đã chuyển sang credential mới.
2. Xác nhận secret không còn ở source/log/artifact đang sử dụng.
3. Ghi khoảng thời gian exposure và phạm vi audit.
4. Đối soát tài nguyên/dữ liệu nếu có dấu hiệu compromise.
5. Thu hồi quyền khẩn cấp và cập nhật inventory.
6. Ghi evidence, owner sign-off và follow-up.

## 20. Ví dụ: lỗ hổng thư viện trong API public

Scanner phát hiện một thư viện xử lý request trong catalog-api thuộc phiên bản có lỗ hổng. Service đang public, có thể nhận input từ người dùng và được triển khai ở hai region.

**Triage:** Service owner xác nhận dependency có trong image đang chạy. Security team kiểm tra affected range và điều kiện khai thác; không chỉ dựa trên lockfile. Inventory cho thấy một region còn instance cũ sau lần rollout trước. Finding được xếp mức ưu tiên cao theo policy vì endpoint public và service xử lý dữ liệu khách hàng.

**Containment:** Nhóm giới hạn một route có rủi ro bằng gateway policy đã được kiểm thử, đồng thời tăng giám sát request lỗi. Rule có owner và thời hạn để tránh trở thành cấu hình tạm không được quản lý.

**Remediation:** Developer nâng dependency lên fixed version, review diff và chạy unit, integration, regression cùng security scan. Pipeline tạo image mới, lưu commit SHA, build run và digest. Staging test xác nhận hành vi tương thích.

**Rollout:** Production triển khai theo region và batch. Dashboard theo dõi error rate, latency, request rejection và runtime digest. Nhóm xác minh tất cả instance đã chạy image mới, bao gồm worker và replica ít hoạt động.

**Closure:** Scanner quét lại image/runtime inventory, finding không còn trong scope. Gateway mitigation được gỡ sau khi xác nhận bản vá. Security issue đóng kèm scan report, deployment record, test evidence và owner sign-off.

## 21. Ví dụ: cloud access key bị commit vào repository

Một developer phát hiện access key của service account xuất hiện trong commit của repository nội bộ. Repository có nhiều contributor và được mirror sang hệ thống CI. Chưa có bằng chứng chắc chắn key bị sử dụng trái phép.

**Containment:** Nhóm tạo security incident, hạn chế quyền truy cập repository và thông báo qua kênh bảo mật. Credential được coi là có khả năng bị lộ; cloud owner disable key cũ theo quy trình. Không chờ hoàn tất việc rewrite Git history.

**Rotation:** Tạo identity/credential mới với scope hẹp hơn, lưu trong secret manager và cập nhật CI/workload consumer. Các pipeline chạy thử bằng identity mới. Nhóm xác minh không còn job nào dùng key cũ, sau đó revoke hoàn toàn và kiểm tra audit.

**Investigation:** Cloud audit log được truy vấn theo principal/key ID trong khoảng thời gian từ commit đầu tiên đến lúc revoke. Nhóm tìm các hoạt động tạo key, thay đổi role, truy cập storage và tạo resource bất thường. Không tìm thấy dấu hiệu sử dụng trái phép trong dữ liệu log hiện có; khoảng trống log được ghi rõ.

**Cleanup:** Secret bị loại khỏi source hiện tại, Git history được làm sạch theo quy trình repository. CI log, mirror, artifact và cache liên quan được kiểm tra. Secret scanning được bật ở pre-commit/CI và policy ngăn commit credential được củng cố.

**Closure:** Record lưu credential ID, thời gian disable/revoke, consumer migration evidence, audit query reference, kết quả scan và follow-up. Không ghi giá trị key vào ticket. Việc không phát hiện hoạt động bất thường không được diễn giải thành bằng chứng key chưa từng bị truy cập.

## 22. Mẫu hồ sơ xử lý vulnerability

~~~yaml
security_vulnerability:
  id: "VULN-2026-042"
  incident_id: "[incident reference if applicable]"
  source: "container-scan"
  finding:
    advisory: "[CVE or vendor advisory]"
    component: "example-library"
    affected_version: "[detected version]"
    fixed_version: "[verified fixed version]"
    artifact_digest: "[affected digest]"
  asset:
    service: "catalog-api"
    environments:
      - "production"
    owner: "Catalog Platform"
    exposure: "public"
  assessment:
    severity: "high"
    exploit_status: "not_confirmed"
    business_impact: "[impact assessment]"
    evidence: "[restricted evidence reference]"
  response:
    containment: "[control and timestamp]"
    remediation_change: "[change ID]"
    source_revision: "[commit SHA]"
    build_run: "[pipeline run]"
    fixed_artifact_digest: "[new digest]"
    rollout_status: "verified"
  validation:
    rescan: "passed"
    runtime_inventory: "all affected instances updated"
    regression_tests: "passed"
  closure:
    owner: "[accountable owner]"
    approved_by: "[security approver]"
    closed_at: "[timestamp]"
~~~

## 23. Mẫu hồ sơ credential exposure

~~~yaml
credential_exposure:
  id: "CRED-2026-018"
  incident_id: "[security incident]"
  credential:
    type: "cloud-access-key"
    credential_id: "[provider key ID or fingerprint]"
    principal: "catalog-deployer"
    issuer: "[cloud account reference]"
    scope: "[permission summary]"
    secret_value_stored: false
  exposure:
    location: "source-control"
    repository: "[repository reference]"
    first_known_at: "[timestamp]"
    detected_at: "[timestamp]"
    access_scope: "[who could read it]"
  response:
    old_credential_disabled_at: "[timestamp]"
    new_credential_reference: "[secret manager reference]"
    consumers_migrated: "[inventory/report reference]"
    sessions_revoked: "[result]"
    old_credential_revoked: true
  investigation:
    audit_window: "[start/end]"
    suspicious_activity: "under_review"
    evidence_reference: "[restricted log reference]"
  validation:
    old_credential_rejected: true
    new_consumers_verified: true
    secret_scan: "passed"
  closure:
    owner: "[accountable owner]"
    security_approver: "[approver]"
    follow_up: "[actions and due dates]"
~~~

Hai mẫu trên chỉ mô tả cấu trúc hồ sơ. Dùng reference có kiểm soát quyền cho log, report và secret manager; không đưa password, token, private key hoặc dữ liệu khai thác nhạy cảm vào YAML.

## 24. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh nhóm có thể xử lý vulnerability và credential exposure từ lúc phát hiện đến khi xác minh đóng.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Ownership | Service catalog, security contact và escalation roster | Ai chịu trách nhiệm cuối khi có finding? |
| Intake | Finding record, nguồn scan/advisory và incident linkage | Có tiếp nhận và truy vết được vấn đề không? |
| Triage | Severity, exploitability, exposure và asset impact | Có ưu tiên theo rủi ro thực tế không? |
| Asset scope | SBOM, runtime inventory, registry và dependency graph | Có tìm được mọi artifact/instance bị ảnh hưởng không? |
| Containment | WAF/network/feature/IAM change và audit | Có giảm rủi ro tức thời và kiểm soát blast radius không? |
| Remediation | PR, fixed version, test, scan và change record | Bản sửa đã được review và kiểm tra phù hợp chưa? |
| Credential inventory | Credential ID, owner, scope, issuer và consumer mapping | Có biết credential đang được dùng ở đâu không? |
| Revocation/rotation | Issuer confirmation, secret version và consumer migration report | Credential cũ đã vô hiệu và consumer đã chuyển chưa? |
| Investigation | Identity/cloud/database/API audit log và time window | Có đánh giá việc sử dụng credential hoặc khai thác không? |
| Release evidence | Build run, artifact digest, deployment và runtime verification | Production có chạy đúng bản đã được xác minh không? |
| Exception | Risk acceptance, compensating control, approver và expiry | Rủi ro còn lại có owner và thời hạn không? |
| Runbook/testing | Vulnerability/credential drill và kết quả diễn tập | Người trực có thể thực hiện quy trình dưới áp lực không? |
| Metrics | Triage/remediation/rotation time, overdue và reopen rate | Nhóm có nhìn thấy backlog và điểm nghẽn không? |
| Closure | Validation report, owner sign-off và follow-up | Issue chỉ đóng sau khi có bằng chứng chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Có service owner, security contact và escalation path.
- Finding có ID, asset, severity, deadline và accountable owner.
- Triage xem xét exploitability, exposure, business impact và dấu hiệu compromise.
- Có inventory để tìm component, artifact, runtime và consumer bị ảnh hưởng.
- Có containment và emergency change path với quyền được kiểm soát.
- Vulnerability remediation được review, test, scan và xác minh trên runtime.
- Credential được nhận diện bằng ID/reference, không lưu secret nguyên văn trong record.
- Có quy trình revoke/rotate, chuyển consumer và xác minh credential cũ không còn hiệu lực.
- Có khả năng truy vấn audit log và bảo toàn evidence.
- Exception có approver, compensating control, expiry và review.
- Runbook được thử nghiệm và có dashboard/alert theo dõi.
- Closure yêu cầu evidence và owner sign-off.

Nếu nhóm không biết credential đang được dùng ở đâu hoặc không thể xác minh credential cũ đã bị revoke, chưa thể kết luận exposure đã được xử lý hoàn tất. Ghi nhận khoảng trống readiness và giao owner xử lý.

## 25. Những sai lầm thường gặp

**Chỉ dựa vào CVSS.** Điểm số không phản ánh đầy đủ exposure, asset criticality và dấu hiệu khai thác. Kết hợp threat context và business impact.

**Chỉ quét source hiện tại.** Image cũ hoặc instance chưa rollout vẫn có thể chứa lỗ hổng. Đối chiếu registry và runtime inventory.

**Xóa secret khỏi Git nhưng không rotate.** Bản sao lịch sử, fork và clone vẫn có thể tồn tại. Revoke/rotate credential trước hoặc đồng thời với cleanup.

**Chờ điều tra xong mới containment.** Credential có thể tiếp tục bị dùng. Với rủi ro cao, containment và điều tra cần chạy song song.

**Tạo credential mới nhưng không tìm consumer.** Job hoặc worker cũ có thể tiếp tục dùng key bị lộ. Duy trì consumer inventory và xác minh runtime.

**Chỉ đổi secret manager version.** Process, connection pool hoặc CI job có thể chưa reload. Kiểm tra từng consumer.

**Không revoke session/token liên quan.** Một access key bị disable có thể đã tạo session còn hiệu lực. Kiểm tra semantics của issuer.

**Không điều tra hoạt động trong thời gian exposure.** Rotation không xóa dấu vết truy cập trước đó. Truy vấn audit theo identity và time window.

**Đóng finding khi scanner không còn báo.** Scanner có thể không quét đúng asset hoặc runtime vẫn còn bản cũ. Xác minh scope và digest.

**Exception không có hạn.** Rủi ro tạm thời trở thành vĩnh viễn. Bắt buộc owner, approver, compensating control và expiry.

**Gỡ containment quá sớm.** Bản vá có thể chưa rollout hết hoặc chưa xác minh. Chỉ gỡ khi điều kiện thoát đã đạt.

## 26. Checklist kết thúc đánh giá

Trước khi ORR xác nhận quy trình xử lý lỗ hổng và credential exposure đã sẵn sàng, hãy kiểm tra:

- Có kênh tiếp nhận, incident linkage và security owner.
- Vulnerability được đánh giá theo exploitability, exposure, asset criticality và business impact.
- Credential được phân loại theo issuer, principal, scope, expiry và consumer.
- Runtime/artifact/dependency inventory có thể xác định phạm vi bị ảnh hưởng.
- Severity, deadline, escalation và decision authority được định nghĩa.
- Containment có thể thực hiện nhanh và có audit.
- Patch/remediation có review, test, scan và artifact digest.
- Credential exposure có quy trình revoke/rotate và consumer migration.
- Session, token family, certificate hoặc signing identity liên quan được xem xét.
- Audit log và evidence được bảo toàn trong time window phù hợp.
- Secret không xuất hiện trong ticket, chat, log hoặc artifact sau remediation.
- Runtime và consumer thực tế được xác minh sau thay đổi.
- Exception có owner, approver, compensating control và expiry.
- Runbook vulnerability và credential exposure đã được diễn tập.
- Dashboard theo dõi backlog, SLA, rotation và issue quá hạn.
- Closure yêu cầu evidence, residual risk và owner sign-off.

Quy trình bảo mật vận hành tốt giúp nhóm biết vấn đề nằm ở đâu, cần ưu tiên điều gì, ai có quyền hành động và bằng chứng nào chứng minh rủi ro đã giảm. Với vulnerability, phải xác minh bản sửa trên toàn bộ phạm vi runtime. Với credential exposure, phải vô hiệu hóa credential cũ, chuyển mọi consumer, điều tra hoạt động có thể đã xảy ra và kiểm tra trạng thái sau rotation. Khi các bước đó có owner, thời hạn và hồ sơ truy vết, dịch vụ có thể xử lý sự cố bảo mật nhanh hơn mà vẫn duy trì khả năng vận hành và kiểm toán.
