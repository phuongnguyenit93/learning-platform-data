# Configuration drift: phát hiện và kiểm soát sai lệch cấu hình

**Configuration drift** là tình trạng cấu hình thực tế của một hệ thống khác với cấu hình chuẩn hoặc trạng thái mong muốn đã được phê duyệt. Sai lệch có thể xuất hiện khi một người sửa trực tiếp trên cloud console, một pipeline khác thay đổi resource, hệ điều hành tự cập nhật, workload tự sinh tài nguyên, một bản vá đổi giá trị mặc định hoặc một thao tác khẩn cấp không được đưa ngược lại vào nguồn quản lý cấu hình.

Drift không phải lúc nào cũng là sự cố. Một thay đổi có thể hợp lệ nếu được phê duyệt và có chủ sở hữu, nhưng vẫn tạo drift khi baseline chưa được cập nhật. Ngược lại, một thay đổi nhỏ không có ticket vẫn có thể mở public endpoint, cấp quyền rộng hoặc tắt audit. Vì vậy, phát hiện drift cần kết hợp so sánh kỹ thuật với ngữ cảnh thay đổi, danh tính thực hiện, phạm vi ảnh hưởng và chính sách bảo mật.

Trong quản lý configuration attack surface, drift là dấu hiệu cho thấy ranh giới tin cậy, quyền truy cập hoặc trạng thái bảo vệ có thể đã thay đổi ngoài quy trình. Một security group mở rộng nguồn truy cập, role IAM được thêm quyền, bucket bị bật public access, Kubernetes RoleBinding mới hoặc logging bị tắt đều có thể tạo đường tấn công mà tài liệu kiến trúc và IaC không còn phản ánh. Mục tiêu là biết cấu hình nào đang có hiệu lực, phát hiện sai lệch đủ sớm, xác định nguyên nhân và đưa hệ thống về trạng thái được chấp thuận mà không làm mất bằng chứng hoặc phá vỡ hoạt động hợp lệ.

## Configuration drift nằm ở đâu trong attack surface?

Cấu hình quyết định cách tài sản được phơi bày, ai có thể truy cập, dữ liệu được bảo vệ thế nào và sự kiện nào được ghi nhận. Drift có thể xuất hiện ở cloud, mạng, danh tính, hệ điều hành, container, Kubernetes, ứng dụng, database, endpoint, SaaS và công cụ CI/CD.

~~~mermaid
flowchart TD
    BASE[Approved baseline<br/>IaC / policy / versioned config] --> COMPARE[Drift detection]
    ACTUAL[Actual effective configuration<br/>Cloud APIs / OS / network / runtime] --> COMPARE
    CHANGE[Change events<br/>Audit logs / deployment / operator] --> TRIAGE[Context and ownership]
    COMPARE --> DIFF[Observed differences]
    DIFF --> TRIAGE
    TRIAGE --> CLASSIFY{Authorized and expected?}
    CLASSIFY -->|Yes| UPDATE[Update baseline and evidence]
    CLASSIFY -->|No / unknown| RISK[Assess security impact]
    RISK --> DECIDE{Remediation decision}
    DECIDE -->|Safe and approved| REMEDIATE[Restore or correct configuration]
    DECIDE -->|Needs investigation| INVESTIGATE[Preserve evidence and investigate]
    REMEDIATE --> VERIFY[Verify effective state]
    INVESTIGATE --> VERIFY
    VERIFY --> BASELINE[Record outcome and improve controls]
    UPDATE --> BASELINE
~~~

Sơ đồ thể hiện vòng đời tổng quát. Baseline có thể nằm trong repository IaC, hệ thống policy, cấu hình chuẩn của endpoint hoặc catalog dịch vụ. Actual state phải được lấy từ nguồn có thẩm quyền của nền tảng; một file state cũ hoặc manifest mong muốn không tự chứng minh resource đang chạy đúng.

### Các vùng cấu hình thường có drift

| Vùng | Ví dụ cấu hình | Tác động khi drift |
|---|---|---|
| Cloud IAM | Role policy, trust relationship, service account, key permission | Privilege escalation, truy cập cross-account hoặc chiếm danh tính workload |
| Network | Security group, firewall, route, peering, DNS, load balancer | Public exposure, bypass segmentation hoặc truy cập lateral |
| Storage | Bucket ACL, public access, encryption, retention, lifecycle | Rò rỉ dữ liệu, mất bản sao hoặc xóa dữ liệu |
| Compute/OS | SSH, package, service, local account, kernel setting | Tăng bề mặt dịch vụ, persistence hoặc mất hardening |
| Kubernetes | RBAC, admission policy, NetworkPolicy, Pod Security, Secret mount | Pod privilege, service account abuse hoặc truy cập ngang |
| Application | Feature flag, CORS, auth setting, debug mode, rate limit | Bypass kiểm soát, lộ endpoint hoặc lạm dụng nghiệp vụ |
| Database | Network allowlist, role grants, audit, encryption, backup | Truy cập dữ liệu ngoài phạm vi hoặc mất khả năng điều tra |
| CI/CD | Runner permission, workflow, deploy key, environment approval | Build/deploy trái phép và compromise supply chain |
| SaaS/admin | Sharing, SSO, MFA, retention, external integration | Lộ dữ liệu hoặc mất kiểm soát tài khoản |
| Endpoint | EDR, firewall, disk encryption, local admin, patch level | Thiết bị không còn đáp ứng posture bảo mật |

Không chỉ tài nguyên production mới cần kiểm soát drift. Một runner build, máy quản trị, registry, backup account hoặc môi trường staging có quyền kết nối production cũng có thể là đường vào hệ thống quan trọng.

## Desired state, actual state và baseline

Để xác định drift, cần biết cấu hình mong muốn là gì và lấy cấu hình thực tế từ đâu. Ba khái niệm cần được phân biệt:

- **Desired state:** trạng thái được khai báo hoặc phê duyệt mà hệ thống cần đạt.
- **Actual/effective state:** cấu hình thực tế mà control plane, hệ điều hành hoặc ứng dụng đang áp dụng.
- **Baseline:** tập quy tắc và giá trị chuẩn được version hóa, có owner, phạm vi, thời điểm hiệu lực và quy trình exception.

Baseline có thể đến từ IaC, configuration management, policy-as-code, security standard hoặc catalog đã phê duyệt. Một hệ thống có thể có nhiều lớp baseline: chuẩn toàn tổ chức, chuẩn theo môi trường, chuẩn theo workload và exception riêng cho một resource.

### Baseline cần có ngữ cảnh

Một giá trị cấu hình không thể được đánh giá tách khỏi vai trò tài sản. Ví dụ, port 443 mở ra Internet có thể phù hợp với public web gateway nhưng không phù hợp với database nội bộ. Quyền đọc log có thể cần cho SIEM collector nhưng không cần cho ứng dụng nghiệp vụ.

Baseline nên xác định:

- Resource hoặc nhóm tài sản áp dụng.
- Môi trường, account/project, region và owner.
- Giá trị mong muốn hoặc điều kiện policy.
- Mức độ quan trọng và dữ liệu được xử lý.
- Nguồn sự thật và phiên bản baseline.
- Thời điểm bắt đầu/kết thúc hiệu lực.
- Exception được phê duyệt, lý do và expiry.
- Cách phát hiện và xử lý sai lệch.

Không nên dùng một cấu hình duy nhất cho mọi môi trường nếu yêu cầu khác nhau. Production, development, sandbox và disaster recovery có thể có giá trị hợp lệ khác nhau, nhưng các khác biệt đó cần được mô tả và phê duyệt rõ.

## Phân biệt drift với các loại thay đổi khác

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Configuration drift | Actual state khác baseline được duyệt | Firewall rule bị thêm nguồn 0.0.0.0/0 |
| Planned change | Thay đổi đã được phê duyệt và cập nhật baseline | PR IaC thay đổi instance size |
| Configuration sprawl | Cấu hình phân tán, thiếu chuẩn hoặc khó kiểm soát | Nhiều file config khác nhau cho cùng một dịch vụ |
| State drift | State của công cụ IaC không còn khớp resource thực tế | Terraform state cũ sau thao tác console |
| Policy drift | Policy đang áp dụng khác policy chuẩn hoặc version được duyệt | Admission policy bị tắt ở một cluster |
| Runtime variance | Khác biệt tạm thời do autoscaling hoặc hoạt động bình thường | Replica count tăng theo tải |
| Configuration debt | Cấu hình cũ hoặc exception tích lũy chưa được dọn | TLS version cũ được giữ lại vì tương thích |

State drift là một trường hợp liên quan nhưng không đồng nghĩa với mọi configuration drift. Terraform state có thể được refresh để phản ánh resource đã thay đổi, nhưng điều đó không tự làm resource quay về cấu hình mong muốn. Tương tự, một controller có thể tự reconcile Kubernetes resource nhưng không phát hiện thay đổi ngoài phạm vi mà controller quản lý.

## Nguồn gây configuration drift

Drift có thể phát sinh từ thao tác con người, tự động hóa, nền tảng hoặc thay đổi không được dự kiến:

- **Manual console change:** operator sửa IAM, firewall, bucket hoặc database trực tiếp trên giao diện cloud.
- **Out-of-band API call:** script, CLI, vendor tool hoặc integration thay resource ngoài pipeline chuẩn.
- **Emergency response:** đội incident tạm thời mở network, tăng quyền hoặc tắt một control để khôi phục dịch vụ.
- **Compromised identity:** attacker dùng credential hợp lệ để thay đổi cấu hình và duy trì truy cập.
- **Pipeline divergence:** nhiều pipeline hoặc tool cùng quản lý một resource, ghi đè lẫn nhau.
- **Autoscaling/runtime controller:** hệ thống tự tạo hoặc thay resource theo tải, lịch hoặc health.
- **Platform default change:** cloud provider, OS package hoặc managed service thay đổi default.
- **Patch and upgrade:** cập nhật phần mềm làm đổi config file, service behavior hoặc permission.
- **Secret/certificate rotation:** version hoặc reference thay đổi mà baseline chưa cập nhật.
- **Restore and recovery:** resource được khôi phục từ snapshot hoặc backup có cấu hình cũ.
- **Partial deployment:** pipeline chỉ áp dụng một phần thay đổi trước khi lỗi.
- **Human error:** sửa nhầm account, region, environment, role hoặc resource.

Một drift có thể do nguyên nhân hợp lệ nhưng vẫn làm giảm bảo mật. Ví dụ, tạm mở port để xử lý sự cố có thể cần thiết trong vài phút; nếu rule không được đóng và exception không có expiry, thay đổi khẩn cấp trở thành cấu hình rủi ro lâu dài.

## Đường tấn công hình thành từ drift

Drift có thể tạo ra điều kiện cho attacker đi qua một ranh giới trước đây đã được bảo vệ:

| Drift | Đường tấn công có thể mở ra | Dấu hiệu cần theo dõi |
|---|---|---|
| IAM role được thêm wildcard permission | Workload bị chiếm có thể đọc secret hoặc quản trị resource | Policy diff, role update và API call bất thường |
| Trust policy cho phép principal ngoài dự kiến | Attacker assume role từ account/identity khác | Trust relationship change và assume-role event |
| Security group mở management port công khai | Quét và khai thác SSH/RDP/service admin | Ingress rule change và network flow |
| Bucket chuyển sang public | Truy cập dữ liệu không cần xác thực | ACL/policy/public access change |
| Audit log bị tắt hoặc retention giảm | Mất bằng chứng và giảm khả năng phát hiện | Logging configuration change |
| Kubernetes RoleBinding cấp cluster-admin | Pod/service account có quyền điều khiển cluster | RBAC object change và subject mapping |
| NetworkPolicy bị xóa | Workload có thể giao tiếp ngang ngoài dự kiến | Policy deletion và network flow mới |
| Database allowlist mở rộng | Kết nối từ mạng không được duyệt | Firewall/DB access rule change |
| MFA/conditional access bị nới | Tài khoản nội bộ dễ bị chiếm hơn | Identity policy update và sign-in risk |
| Debug mode hoặc admin endpoint bật | Lộ stack trace, secret hoặc thao tác quản trị | Application config/version change |

Ưu tiên drift theo tác động của cấu hình và khả năng bị khai thác. Một thay đổi nhỏ ở trust policy có thể nguy hiểm hơn một thay đổi lớn ở nhãn hoặc giới hạn tài nguyên. Không đánh giá chỉ bằng số lượng dòng diff.

## Phương pháp phát hiện drift

Không có một phương pháp duy nhất phù hợp cho mọi tài sản. Nên kết hợp đối chiếu định kỳ, event-driven monitoring và kiểm tra tại runtime.

### Scheduled comparison

Một job theo lịch đọc actual state từ API hoặc agent, chuẩn hóa dữ liệu rồi so với baseline. Phù hợp để kiểm tra định kỳ cloud resource, OS configuration, database setting và SaaS policy.

Ưu điểm:

- Có thể áp dụng rộng và tạo báo cáo coverage.
- Phát hiện sai lệch tồn tại dù không có event log đầy đủ.
- Dễ tổng hợp xu hướng theo thời gian.

Hạn chế:

- Có độ trễ giữa lúc thay đổi và lúc phát hiện.
- API rate limit hoặc lỗi collector có thể tạo blind spot.
- Resource ngắn hạn có thể xuất hiện rồi biến mất giữa hai lần scan.
- Cần xử lý default, field động và eventual consistency để tránh false positive.

### Event-driven detection

Hệ thống nhận event từ cloud audit, control plane, Kubernetes audit, configuration management hoặc endpoint telemetry rồi kiểm tra thay đổi ngay khi xảy ra.

Ưu điểm:

- Phát hiện nhanh thay đổi IAM, network, storage và logging.
- Có thể gắn actor, API action, request ID và thời gian.
- Hỗ trợ phản ứng sớm với thay đổi nhạy cảm.

Hạn chế:

- Event có thể bị trễ, mất, lọc hoặc không bao phủ mọi loại thay đổi.
- Một số event chỉ ghi request, không phản ánh trạng thái cuối cùng.
- Cần xử lý event trùng, sai thứ tự và thay đổi nhiều bước.
- Cần đối chiếu lại actual state để xác minh kết quả.

### Agent-based configuration monitoring

Agent trên endpoint hoặc máy chủ thu thập package, service, file permission, registry, policy và setting. Một số công cụ dùng file integrity monitoring hoặc configuration compliance agent.

Phù hợp với OS, server, endpoint và workload tự quản lý. Cần bảo vệ agent, credential, kênh truyền, cấu hình collector và quyền quản trị. Nếu agent bị attacker vô hiệu hóa hoặc máy chủ bị xâm nhập, dữ liệu báo cáo có thể không còn đáng tin.

### IaC/GitOps comparison

IaC tool hoặc GitOps controller so sánh desired state với resource đang chạy. Cách này giúp xác định thay đổi ngoài repository và hỗ trợ reconcile.

Không nên coi plan hoặc diff là bằng chứng duy nhất. Cần xác minh provider/API có đọc đủ thuộc tính, state có mới, field nào bị bỏ qua và controller có thực sự quản lý resource đó hay không.

### Runtime policy evaluation

Policy engine hoặc admission control đánh giá cấu hình khi resource được tạo/sửa, giúp ngăn drift mới. Ví dụ, admission policy chặn workload privileged hoặc storage public ngay tại thời điểm request.

Runtime policy không nhất thiết sửa được drift đã tồn tại. Cần kết hợp detection để tìm resource cũ và remediation để đưa chúng về chuẩn.

## Chuẩn hóa dữ liệu trước khi so sánh

So sánh raw JSON hoặc YAML thường tạo nhiều diff không có ý nghĩa. Một số trường được nền tảng tự sinh, thay đổi theo thời gian hoặc không ảnh hưởng bảo mật. Trước khi so sánh, cần chuẩn hóa cấu hình theo semantics của resource.

Các bước:

1. Lấy actual state từ API/agent có thẩm quyền.
2. Xác định resource identity và version/etag nếu có.
3. Chuyển dữ liệu về schema chuẩn.
4. Bỏ hoặc chuẩn hóa trường động không thuộc baseline.
5. Chuẩn hóa thứ tự list/set khi thứ tự không có ý nghĩa.
6. Chuẩn hóa default value chỉ khi đã xác minh semantics.
7. Giữ lại trường nhạy cảm về bảo mật như principal, port, source CIDR, public access, encryption và logging.
8. So sánh theo policy, không chỉ so sánh chuỗi.
9. Gắn diff với owner, environment và thời điểm lấy dữ liệu.

Không được loại bỏ trường chỉ vì nó thường xuyên thay đổi. Một field có thể vừa động vừa nhạy cảm; ví dụ trust relationship hoặc source range có thể thay đổi thường xuyên nhưng vẫn cần kiểm soát.

### Secret và dữ liệu nhạy cảm

Không cần lấy plaintext secret để phát hiện drift. Thay vào đó, so sánh:

- Secret identifier và version reference.
- Rotation timestamp và trạng thái active/revoked.
- Key policy, principal được phép đọc và encryption setting.
- Certificate issuer, subject, expiry và fingerprint theo policy.
- Metadata hoặc digest được thiết kế để không tiết lộ secret.

Không hash password yếu hoặc secret có entropy thấp để so sánh; hash đó có thể tạo điều kiện dò ngược. Nếu cần xác minh giá trị bí mật, dùng cơ chế chuyên biệt của secret manager hoặc control plane, không đưa plaintext/hash vào log drift.

## Đánh giá mức độ nghiêm trọng

Drift nên được ưu tiên theo tác động bảo mật và khả năng bị khai thác, không chỉ theo thời gian tồn tại. Các yếu tố:

- Resource có Internet exposure hay chỉ nằm trong private network?
- Dữ liệu có nhạy cảm, thuộc nhiều tenant hoặc có yêu cầu pháp lý không?
- Principal có thể truy cập secret, database hoặc control plane không?
- Thay đổi có làm suy yếu MFA, encryption, audit hoặc segmentation không?
- Attacker có thể khai thác ngay hay cần thêm điều kiện?
- Có bằng chứng actor hoặc change ticket hợp lệ không?
- Drift ảnh hưởng một resource hay nhiều account/region/cluster?
- Có thể khôi phục an toàn và nhanh chóng không?
- Control khác có giảm tác động không?

| Mức ưu tiên | Ví dụ | Hành động |
|---|---|---|
| Khẩn cấp | Public exposure dữ liệu nhạy cảm, quyền admin ngoài dự kiến, logging bị tắt trong môi trường trọng yếu | Xác minh ngay, cô lập hoặc khôi phục control theo incident process, bảo toàn evidence |
| Cao | Firewall mở management port, trust policy mở rộng, RBAC đặc quyền hoặc encryption bị giảm | Triage trong thời gian ngắn, xác định actor/change và remediation có approval |
| Trung bình | Baseline không khớp do thay đổi hợp lệ chưa cập nhật, setting hardening lệch nhưng có compensating control | Xác minh owner, ticket và thời hạn; cập nhật baseline hoặc khôi phục |
| Thấp | Field không nhạy cảm, nhãn hoặc metadata không ảnh hưởng policy | Ghi nhận, gom nhóm và xử lý theo lịch |

Mức ưu tiên phải dựa trên bối cảnh thực tế. Một drift có compensating control vẫn cần owner và expiry; không nên tự động hạ mức chỉ vì chưa quan sát thấy khai thác.

## Quy trình xử lý drift

Một phát hiện drift cần đi qua triage, xác minh, quyết định và kiểm tra sau remediation.

### 1. Xác nhận phát hiện

Kiểm tra thời điểm, nguồn dữ liệu, resource ID, environment, baseline version và actual state. Nếu collector báo lỗi hoặc API trả dữ liệu thiếu, không kết luận resource đã bị thay đổi. Lấy snapshot/đọc lại từ nguồn có thẩm quyền.

### 2. Phân loại thay đổi

Xác định drift là planned change, emergency change, runtime variance, platform default change, pipeline conflict hay unauthorized change. Đối chiếu ticket, PR, deployment record, approval, audit log và actor identity.

### 3. Đánh giá tác động

Lần theo resource liên quan, dữ liệu, principal, network path và workload. Xác định thay đổi mở rộng quyền, public exposure, tắt control hay làm mất audit. Xem xét liệu attacker có thể đã sử dụng cấu hình trong khoảng thời gian drift tồn tại.

### 4. Bảo toàn bằng chứng

Ghi lại cấu hình hiện tại, diff, API event, actor, request ID, thời gian, log và ticket. Với dấu hiệu compromise, tránh apply ngay nếu hành động có thể ghi đè bằng chứng hoặc làm mất trạng thái cần điều tra.

### 5. Chọn cách xử lý

- Khôi phục về baseline đã duyệt.
- Cập nhật baseline nếu thay đổi hợp lệ và đã được phê duyệt.
- Giữ tạm thời bằng exception có phạm vi và expiry.
- Cô lập resource hoặc credential nếu có dấu hiệu compromise.
- Chuyển cho incident response nếu có nguy cơ truy cập trái phép.

### 6. Remediate có kiểm soát

Chọn công cụ và owner phù hợp; kiểm tra dependency, maintenance window, tác động dịch vụ và rollback/forward-fix. Với thay đổi nguy hiểm, yêu cầu approval hoặc dual control. Không chạy auto-remediation trên resource trọng yếu nếu chưa hiểu tác động.

### 7. Xác minh actual state

Đọc lại từ API/agent/runtime sau remediation. Kiểm tra policy, network reachability, permission và audit. Không chỉ dựa vào exit code của pipeline hoặc trạng thái "success" trong công cụ.

### 8. Cập nhật baseline và ngăn tái diễn

Nếu thay đổi được chấp thuận, cập nhật IaC/config/policy và evidence. Nếu thay đổi trái phép, xác định lỗ hổng quy trình: quyền console quá rộng, pipeline song song, credential dùng chung, thiếu policy guardrail hoặc thiếu alert. Ghi owner và deadline cho corrective action.

## Khi nào nên tự động sửa drift?

Auto-remediation có thể rút ngắn thời gian phơi nhiễm nhưng cũng có thể gây outage, phá vỡ điều tra hoặc ghi đè thay đổi khẩn cấp.

### Phù hợp để tự động hóa khi

- Policy và desired state rõ, có owner.
- Remediation idempotent và đã được kiểm thử.
- Tài nguyên ít rủi ro hoặc thay đổi có phạm vi nhỏ.
- Có thể xác minh trước/sau và có rollback.
- Không có incident/maintenance exception đang hoạt động.
- Hành động không xóa dữ liệu hoặc làm mất bằng chứng.
- Có audit và alert cho hành động tự động.

Ví dụ có thể cân nhắc: khôi phục một tag bắt buộc, đóng một rule test đã được định danh rõ hoặc sửa một setting endpoint theo baseline đã được phê duyệt.

### Cần người xem xét trước khi sửa khi

- Drift liên quan IAM admin, trust policy, KMS key, logging hoặc network core.
- Resource có thể đang phục vụ incident response.
- Thay đổi có thể là emergency change được phê duyệt nhưng chưa đồng bộ baseline.
- Remediation có nguy cơ khóa người vận hành hoặc làm gián đoạn dịch vụ.
- Actual state không đầy đủ hoặc collector không đáng tin.
- Không rõ ai là owner hoặc có nhiều controller cùng quản lý.

Không nên tự động xóa mọi resource không có trong IaC. Resource có thể được tạo bởi autoscaling, managed service, controller hoặc incident process. Cần xác định ownership và lifecycle trước khi xóa.

## IaC và GitOps trong quản lý drift

### Terraform và state refresh

Terraform thường refresh thông tin resource từ provider khi lập plan, sau đó so sánh actual state với configuration. Plan có thể cho thấy thay đổi ngoài dự kiến. Lệnh plan ở chế độ refresh-only được dùng để đề xuất cập nhật state phản ánh thay đổi ngoài Terraform; nếu áp dụng, nó cập nhật state chứ không tự đưa resource về cấu hình trong code.

Ví dụ lệnh tham khảo:

~~~bash
terraform plan
terraform plan -refresh-only
~~~

Đọc kỹ plan trước khi apply. Nếu mục tiêu là khôi phục resource về configuration đã khai báo, cần hiểu diff và tạo plan thay đổi phù hợp; không apply refresh-only với giả định nó sẽ sửa resource. Bảo vệ state backend và plan artifact vì chúng có thể chứa thông tin nhạy cảm.

### Kubernetes và GitOps

Kubernetes controller liên tục reconcile một số resource về desired state. GitOps controller có thể so sánh manifest trong Git với cluster và tùy cấu hình cảnh báo hoặc tự sửa drift.

Lệnh diff minh họa:

~~~bash
kubectl diff -f ./manifests/
~~~

Diff giúp xem thay đổi dự kiến giữa manifest và resource hiện tại; nó không phải kiểm tra toàn bộ cluster security posture. Defaulting, admission mutation, controller-managed field và server-side apply ownership có thể tạo khác biệt cần diễn giải theo ngữ cảnh.

### Một resource nên có một nguồn quản lý rõ

Nếu Terraform, GitOps controller, console automation và operator cùng quản lý một field, các hệ thống có thể ghi đè lẫn nhau. Nên xác định ownership theo resource hoặc field, quy định nguồn sự thật và cách phối hợp emergency change. Không dùng drift auto-remediation để chống lại controller khác đang hoạt động.

## Ví dụ: drift mở public access cho storage bucket

Một bucket production được khai báo private trong IaC. Một operator hoặc attacker dùng credential có quyền sửa bucket policy để cho phép truy cập công khai. Cloud audit log ghi lại API update; configuration monitoring phát hiện public access khác baseline.

~~~mermaid
sequenceDiagram
    participant A as Actor
    participant C as Cloud control plane
    participant L as Audit log
    participant D as Drift detector
    participant S as Security responder
    participant B as Bucket
    A->>C: Update bucket policy
    C->>B: Apply public access change
    C->>L: Record actor and API event
    L->>D: Change event
    D->>B: Read effective policy
    D->>D: Compare with approved baseline
    D->>S: High severity drift alert
    S->>S: Preserve evidence and assess exposure
    S->>C: Approved remediation
    C->>B: Restore private policy
    D->>B: Verify actual state
    D->>S: Confirm remediation
~~~

Quy trình xử lý:

1. Xác minh đúng bucket, account và policy thực tế; tránh nhầm giữa bucket public được thiết kế và bucket private bị drift.
2. Lưu bản policy hiện tại, actor, API request ID, thời điểm và log truy cập.
3. Kiểm tra change ticket, PR, approval và lịch triển khai.
4. Nếu không có thay đổi được duyệt, xác định đây là drift trái phép và đánh giá dữ liệu có thể bị truy cập.
5. Khôi phục policy private hoặc áp dụng biện pháp cô lập theo incident process.
6. Kiểm tra ACL, access point, organization policy, IAM permission và các đường truy cập khác.
7. Xác minh lại bằng API/read-only query và thử truy cập theo cách được phê duyệt.
8. Đưa thay đổi về IaC, bổ sung policy guardrail và theo dõi actor/permission gây ra drift.

Không xóa audit log hoặc chỉ đóng alert sau khi sửa policy. Cần xác định thời gian bucket public, dữ liệu nào có thể đã bị truy cập và liệu credential thực hiện thay đổi có bị compromise hay không.

## Thiết kế Configuration drift inventory

Mỗi tài sản hoặc nhóm cấu hình cần bản ghi để xác định baseline, nguồn actual state, owner và cách xử lý.

| Trường | Nội dung cần ghi |
|---|---|
| Asset/config ID | Định danh tài sản hoặc nhóm cấu hình |
| Resource scope | Account/project, region, cluster, host, app hoặc tenant |
| Owner | Nhóm kỹ thuật và người chịu trách nhiệm |
| Environment | Production, staging, development hoặc DR |
| Config domain | IAM, network, storage, OS, Kubernetes, app, database hoặc SaaS |
| Baseline source | IaC repository, policy, config management hoặc approved standard |
| Baseline version | Commit, release, policy version và effective time |
| Actual-state source | Cloud API, agent, control plane, runtime hoặc SaaS API |
| Detection method | Scheduled scan, event-driven, agent, IaC/GitOps hoặc runtime policy |
| Normalization rules | Field dynamic, default, ignored field và semantic comparison |
| Security controls | Encryption, logging, MFA, network, IAM và data protection |
| Drift record | Field thay đổi, before/after reference, detected time và duration |
| Change context | Actor, API event, ticket, PR, approval và request ID |
| Exception | Reason, approver, scope, compensating control và expiry |
| Severity | Impact, exposure, privilege, data sensitivity và exploitability |
| Remediation | Owner, action, deadline, rollback và verification |
| Evidence | Snapshot, audit reference, scan result và post-check |
| Lifecycle | Active, exception, remediating, resolved hoặc retired |

Không lưu plaintext secret hoặc dữ liệu cá nhân không cần thiết trong drift record. Dùng reference đến log/snapshot có kiểm soát và redaction. Với trường secret, ghi version/reference và trạng thái rotation thay vì giá trị.

## Quy trình khám phá và đánh giá Configuration drift

### 1. Xác định phạm vi tài sản

Liệt kê cloud account/project, network, identity, storage, database, host, cluster, application, SaaS, endpoint và pipeline. Xác định owner, mức dữ liệu, environment và những tài sản có thể ảnh hưởng production.

### 2. Xác định baseline có thẩm quyền

Tìm nguồn cấu hình được phê duyệt: IaC, GitOps, configuration management, policy-as-code, OS hardening standard hoặc service catalog. Ghi version, scope, exception và thời điểm hiệu lực. Không tự suy baseline từ trạng thái hiện tại nếu chưa có owner xác nhận.

### 3. Chọn nguồn actual state

Xác định API, agent, audit event hoặc runtime control plane có thể trả trạng thái hiệu lực. Kiểm tra quyền collector, freshness, API coverage, eventual consistency và cách xử lý lỗi đọc.

### 4. Chuẩn hóa và so sánh

Chuẩn hóa field, default, ordering và resource identity. Giữ các thuộc tính bảo mật; loại bỏ chỉ những trường động đã xác minh. So sánh theo semantics của resource và policy, không chỉ raw text.

### 5. Phân loại và ưu tiên drift

Đối chiếu change ticket, PR, actor, deployment, autoscaling và exception. Đánh giá public exposure, privilege, dữ liệu, khả năng khai thác, thời gian tồn tại và blast radius.

### 6. Điều tra và chọn remediation

Bảo toàn evidence, xác định nguyên nhân, kiểm tra dấu hiệu compromise và quyết định restore, update baseline, exception hoặc incident response. Xác định tác động dịch vụ và dependency trước khi thay đổi.

### 7. Khắc phục và xác minh

Thực hiện bằng owner/tool được phê duyệt. Đọc lại actual state, kiểm tra quyền, network path, logging và data protection. Đóng finding chỉ khi có bằng chứng trạng thái sau sửa.

### 8. Cập nhật inventory và ngăn tái diễn

Ghi drift, actor, root cause, remediation, baseline version và evidence. Bổ sung guardrail, giảm quyền manual, tách ownership hoặc cải thiện event/scan coverage.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh detector nhận diện đúng thay đổi và workflow xử lý không gây hại:

- Thay đổi một field bảo mật trong sandbox tạo finding đúng resource và field.
- Thay đổi được phê duyệt được đối chiếu với ticket/PR và có thể cập nhật baseline.
- Thay đổi không có approval được phân loại là unauthorized hoặc unknown.
- Event detector và scheduled scan không bỏ sót thay đổi kéo dài.
- Event trùng hoặc sai thứ tự không tạo remediation lặp nguy hiểm.
- Collector lỗi hoặc stale data được báo là coverage gap, không báo PASS giả.
- Dynamic field và default không tạo false positive không kiểm soát.
- Secret value không xuất hiện trong log hoặc diff.
- Drift severity phản ánh exposure, privilege, data sensitivity và blast radius.
- Auto-remediation chỉ chạy trên nhóm resource được allowlist và có post-check.
- Emergency exception có owner, expiry và compensating control.
- Remediation được xác minh từ actual state sau khi áp dụng.
- Cloud audit log, Kubernetes audit và endpoint evidence được giữ theo retention.
- Controller/IaC ownership không xung đột khi reconcile.

Thực hiện trong sandbox hoặc resource thử nghiệm. Không cố tình mở public database, cấp admin role hoặc tắt logging trên production để kiểm tra detector. Với hệ thống production, dùng change có phê duyệt và một setting an toàn có thể đảo ngược.

## Duy trì baseline và drift detection theo vòng đời

Configuration drift cần được quản lý liên tục vì tài sản, nền tảng và yêu cầu bảo mật thay đổi. Cần review khi:

- Thêm cloud account, project, region, cluster, host hoặc SaaS tenant.
- Thay baseline, IaC module, policy hoặc configuration management.
- Thay cloud provider API, OS version, Kubernetes version hoặc managed service default.
- Thay IAM role, trust policy, network route, firewall hoặc public endpoint.
- Thay encryption, key policy, backup, logging hoặc retention.
- Thay autoscaling, controller, GitOps ownership hoặc deployment pipeline.
- Thay secret/certificate version, rotation process hoặc access policy.
- Có emergency change, incident response hoặc disaster recovery.
- Có drift lặp lại, false positive hoặc collector mất coverage.

Đặt cadence theo rủi ro: event-driven cho IAM, network, public access, key và logging; scheduled scan thường xuyên cho cấu hình trọng yếu; chu kỳ dài hơn cho metadata ít nhạy cảm. Cadence không nên chỉ dựa trên khả năng của công cụ mà cần dựa trên thời gian attacker có thể khai thác và khả năng khôi phục.

Các chỉ số hữu ích:

- Tỷ lệ tài sản có owner và baseline được phê duyệt.
- Tỷ lệ tài sản có actual-state coverage mới nhất.
- Thời gian từ thay đổi đến phát hiện (MTTD).
- Thời gian từ phát hiện đến xác minh và remediation.
- Số drift trái phép theo domain/environment.
- Số exception quá hạn.
- Tỷ lệ finding được đóng kèm post-verification evidence.
- Tỷ lệ false positive và finding bị mở lại.
- Số lần drift tái diễn theo root cause.
- Số tài sản có collector lỗi hoặc coverage gap.

Không tối ưu chỉ số bằng cách tự động đóng finding hoặc nới baseline. Chỉ số cần phản ánh rủi ro thực tế và chất lượng bằng chứng.

## Những nhầm lẫn thường gặp

- **Mọi drift đều là tấn công.** Drift có thể là thay đổi hợp lệ, runtime variance hoặc default change; cần xác minh actor và ngữ cảnh.
- **Mọi thay đổi được phê duyệt đều an toàn.** Approval có thể sai hoặc thiếu đánh giá; baseline vẫn cần policy và kiểm thử.
- **IaC state là actual state.** State có thể stale hoặc không bao phủ resource ngoài phạm vi quản lý.
- **Plan refresh-only sẽ sửa drift.** Nó chủ yếu cập nhật state theo resource thực tế, không tự đưa resource về desired configuration.
- **Diff bằng raw JSON là đủ.** Field động/default có thể gây nhiễu và semantic change có thể bị bỏ qua.
- **Không cần kiểm tra event nếu có scheduled scan.** Thay đổi nguy hiểm có thể tồn tại lâu trước lần scan tiếp theo.
- **Event log là trạng thái cuối cùng.** Event cho biết request/thao tác; cần đọc lại resource để xác minh actual state.
- **Auto-remediation luôn giảm rủi ro.** Nó có thể xóa resource hợp lệ, ghi đè emergency change hoặc làm gián đoạn dịch vụ.
- **Secret có thể hash để so sánh tùy ý.** Hash secret yếu có thể bị dò; nên so sánh reference/version và metadata an toàn.
- **Một baseline áp dụng cho mọi môi trường.** Vai trò, exposure và yêu cầu vận hành khác nhau theo resource/environment.
- **Khi hết alert là đã khắc phục.** Finding chỉ được đóng sau khi actual state và control liên quan được xác minh.
- **Drift chỉ liên quan cloud.** OS, Kubernetes, application, SaaS, endpoint và CI/CD cũng có drift.

## Tự kiểm tra

1. Configuration drift là gì và khác planned change như thế nào?
2. Phân biệt desired state, actual/effective state và baseline.
3. Những nguyên nhân nào có thể tạo drift mà không phải tấn công?
4. Drift ở IAM, network, storage hoặc logging có thể mở đường tấn công nào?
5. Scheduled comparison và event-driven detection có ưu/nhược điểm gì?
6. Vì sao cần chuẩn hóa cấu hình trước khi so sánh?
7. Khi nào nên dùng auto-remediation và khi nào cần người phê duyệt?
8. Terraform refresh-only khác với việc khôi phục resource về cấu hình mong muốn như thế nào?
9. Những trường nào cần có trong Configuration drift inventory?
10. Bằng chứng nào cần có trước khi đóng một finding drift?

## Kết luận

Configuration drift là khoảng cách giữa trạng thái thực tế và baseline được phê duyệt. Nó có thể xuất phát từ thao tác thủ công, pipeline khác, thay đổi nền tảng, autoscaling, sự cố hoặc hành vi trái phép; tác động có thể là mở rộng quyền, public exposure, mất logging hoặc phá vỡ segmentation. Kiểm soát hiệu quả cần baseline có owner và version, nguồn actual state đáng tin, so sánh theo semantics, phát hiện kết hợp event và scan định kỳ, triage theo rủi ro, remediation có kiểm soát và xác minh sau sửa. Khi mỗi drift được gắn với actor, change context, evidence và corrective action, tổ chức có thể giảm thời gian phơi nhiễm và ngăn sai lệch lặp lại.
