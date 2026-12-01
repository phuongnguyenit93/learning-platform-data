# Đồng bộ thay đổi thành viên và thu hồi quyền khi rời tổ chức

Danh tính và quyền truy cập thay đổi liên tục khi một người gia nhập tổ chức, chuyển team, đổi vai trò, kết thúc hợp đồng hoặc rời công ty. Trong một Internal Developer Platform (IDP), một developer có thể được cấp quyền qua nhiều hệ thống: source control, CI/CD, cloud account, Kubernetes, service catalog, secret manager, database, observability, incident management và các công cụ nội bộ khác. Nếu thay đổi nhân sự chỉ được cập nhật trong một thư mục người dùng mà không đồng bộ tới các hệ thống này, quyền cũ có thể tiếp tục tồn tại sau khi người dùng không còn cần hoặc không còn được phép truy cập.

IDP cần phối hợp với hệ thống quản lý danh tính và nguồn dữ liệu nhân sự để phản ánh thay đổi thành viên xuyên suốt vòng đời truy cập. Khi một người gia nhập, nền tảng cấp quyền theo team, vai trò và phạm vi công việc. Khi họ chuyển team hoặc thay đổi nhiệm vụ, quyền cũ được đánh giá và thu hồi phù hợp trước hoặc đồng thời với việc cấp quyền mới. Khi họ rời tổ chức, các phiên đăng nhập, token, role binding, credential và quyền truy cập phải được vô hiệu hóa theo thời hạn và mức độ rủi ro; tài sản, dịch vụ và dữ liệu do họ sở hữu cần được chuyển giao để không làm gián đoạn hoạt động.

Bài viết trình bày mô hình Joiner-Mover-Leaver (JML), nguồn dữ liệu chuẩn, cơ chế đồng bộ identity và group, deprovisioning, thu hồi session/token, xử lý workload và tài sản do cá nhân sở hữu, quản lý ngoại lệ, kiểm tra tính nhất quán và đo lường hiệu quả. Mục tiêu là để quyền truy cập luôn phản ánh trách nhiệm hiện tại của mỗi principal, đồng thời giữ được tính liên tục của dịch vụ và khả năng kiểm toán.

## Joiner-Mover-Leaver là vòng đời quản lý danh tính

JML chia các thay đổi nhân sự thành ba nhóm sự kiện chính:

| Sự kiện | Ý nghĩa | Hành động chính |
| --- | --- | --- |
| Joiner | Một người bắt đầu làm việc hoặc được cấp quyền tham gia tổ chức | Tạo/activate identity, gán team, cấp quyền nền tảng theo vai trò và thời điểm hiệu lực |
| Mover | Một người đổi team, vai trò, đơn vị, địa điểm hoặc phạm vi trách nhiệm | Đánh giá lại entitlement, thêm quyền mới và thu hồi quyền không còn phù hợp |
| Leaver | Một người kết thúc quan hệ làm việc hoặc không còn được phép truy cập | Disable identity, revoke session/token/credential, thu hồi quyền và xử lý tài sản/ownership |

JML không chỉ áp dụng cho nhân viên toàn thời gian. Contractor, consultant, vendor support, intern, temporary worker và external collaborator cũng có vòng đời, sponsor, ngày hết hạn và quyền khác nhau. Một tài khoản không có ngày kết thúc hoặc sponsor rõ ràng dễ trở thành identity tồn tại lâu hơn nhu cầu.

### Phân biệt thay đổi nhân sự và thay đổi identity

Hệ thống nhân sự thường quản lý quan hệ làm việc; Identity Provider (IdP) quản lý xác thực; directory/group service quản lý membership; IAM hoặc authorization service quyết định quyền trên tài nguyên. Các hệ thống này liên kết nhưng không nhất thiết là một hệ thống duy nhất.

Ví dụ, khi nhân viên chuyển từ `payments-core` sang `payments-platform`:

- hệ thống nhân sự cập nhật đơn vị và ngày hiệu lực;
- IdP giữ identity cá nhân ổn định;
- group sync thay đổi membership;
- entitlement service đánh giá lại role và resource scope;
- source control, cloud IAM và Kubernetes nhận thay đổi quyền;
- service catalog cập nhật owner/contact nếu trách nhiệm service chuyển theo;
- các grant tạm thời hoặc quyền theo incident được rà soát riêng.

Không nên coi việc đổi `department` trong profile là bằng chứng mọi quyền cũ đã được thu hồi. Cần có trạng thái thực thi và đối soát tại từng hệ thống đích.

## Xác định nguồn dữ liệu chuẩn và định danh ổn định

Đồng bộ đúng bắt đầu từ việc biết hệ thống nào có thẩm quyền cho từng thuộc tính. Nếu nhiều hệ thống cùng tự sửa một trường, dữ liệu có thể dao động hoặc ghi đè lẫn nhau.

### Phân công authoritative source

| Dữ liệu | Nguồn chuẩn thường gặp | Ghi chú |
| --- | --- | --- |
| Employment status | HRIS hoặc hệ thống quản lý hợp đồng | Xác định active, leave, suspended, terminated và effective date |
| Manager / sponsor | HRIS hoặc vendor management | Dùng cho approval, escalation và external identity review |
| Department / cost center | HRIS hoặc finance master data | Có thể ảnh hưởng group và cost attribution |
| Team membership | Directory/group management hoặc team registry | Nên có owner và quy tắc membership |
| Authentication state | Identity Provider | Disable login, MFA, federation và session policy |
| Application entitlement | IAM/authorization service hoặc application owner | Ánh xạ role tới resource/action |
| Resource ownership | Service catalog / asset registry | Có thể khác với manager hoặc department |
| Device posture | Endpoint management / device trust service | Bổ sung điều kiện truy cập theo thiết bị |
| External contract expiry | Vendor management hoặc sponsor workflow | Cần tự động hết hạn và review |

Không có một authoritative source duy nhất cho mọi thuộc tính. Cần lập bản đồ rõ: trường nào được lấy từ đâu, hệ thống nào được phép thay đổi, độ trễ chấp nhận được và cách xử lý khi dữ liệu mâu thuẫn.

### Dùng định danh ổn định

Email, display name và username có thể thay đổi. Không nên dùng email làm khóa chính cho identity mapping vì địa chỉ có thể đổi tên, được tái sử dụng hoặc thay đổi theo tổ chức. Nên dùng immutable subject/employee ID do nguồn có thẩm quyền cấp và lưu mapping tới principal ở từng hệ thống.

Các thuộc tính thường cần:

- `person_id` hoặc employee/contractor identifier ổn định;
- `identity_id` và issuer/tenant của IdP;
- `principal_id` trong từng hệ thống đích;
- `employment_status` và `effective_at`;
- `manager_id` hoặc sponsor;
- `department`, `team` và `cost_center`;
- `worker_type` như employee, contractor hoặc vendor;
- `start_date`, `end_date` và `identity_expiry`;
- `source_version` hoặc event sequence để phát hiện cập nhật cũ.

Không nên tái sử dụng identity đã bị disable cho một người mới. Nếu một người quay lại tổ chức, quy trình rehire cần xác minh identity, khôi phục hoặc tạo identity theo policy và đánh giá lại toàn bộ entitlement; không mặc định khôi phục mọi quyền cũ.

## Kiến trúc đồng bộ identity và quyền

Một kiến trúc JML có thể gồm HRIS/vendor system, identity governance, IdP, directory/group service, provisioning connector và các ứng dụng hoặc control plane. IDP sử dụng group/role và resource metadata để ánh xạ quyền trên dịch vụ nền tảng.

```mermaid
flowchart LR
    HR[HRIS / Vendor system] --> EVT[Lifecycle event]
    EVT --> GOV[Identity governance and policy]
    GOV --> IDP[Identity Provider]
    IDP --> DIR[Directory / Groups]
    DIR --> CONN[Provisioning connectors]
    CONN --> SCM[Source control]
    CONN --> CI[CI/CD]
    CONN --> CLOUD[Cloud IAM / Kubernetes]
    CONN --> OBS[Observability]
    CONN --> SECRET[Secret manager]
    GOV --> CAT[IDP service catalog and ownership]
    CONN --> AUDIT[Audit and reconciliation]
    GOV --> AUDIT
```

Các thành phần có thể được tích hợp qua SCIM, API, event bus, directory sync hoặc connector riêng. Dù dùng công nghệ nào, cần bảo đảm event được xác thực, có định danh duy nhất, có thể retry và có trạng thái kết quả.

### SCIM và provisioning connector

System for Cross-domain Identity Management (SCIM) là một chuẩn phổ biến để trao đổi user/group provisioning giữa identity system và ứng dụng. SCIM có thể hỗ trợ tạo, cập nhật, disable user và đồng bộ group membership theo schema/operation được hỗ trợ.

SCIM không tự giải quyết toàn bộ authorization. Ứng dụng vẫn cần ánh xạ user/group sang role và resource scope đúng. Một ứng dụng có thể nhận được user disabled nhưng vẫn cần cơ chế revoke session, token hoặc credential đang tồn tại. Cần kiểm tra capability thực tế của từng connector thay vì giả định mọi hệ thống hỗ trợ cùng một thao tác.

### Event-driven và reconciliation

Event-driven provisioning giúp phản ứng nhanh khi có thay đổi, nhưng event có thể bị trễ, gửi trùng hoặc đến sai thứ tự. Vì vậy, cần kết hợp:

- **Lifecycle event:** thông báo thay đổi nhân sự hoặc membership;
- **Provisioning action:** cập nhật identity, group, role hoặc credential ở hệ thống đích;
- **Acknowledgement:** xác nhận kết quả hoặc trả lỗi;
- **Retry:** thử lại lỗi tạm thời theo backoff;
- **Dead-letter handling:** giữ event không xử lý được để điều tra;
- **Reconciliation:** so sánh desired state với actual state theo lịch hoặc khi có drift.

Event giúp cập nhật nhanh; reconciliation phát hiện những thay đổi bị bỏ lỡ hoặc hệ thống đích không áp dụng thành công. Không nên chỉ dựa vào một webhook rồi coi vòng đời đã hoàn tất.

## Quản lý Joiner: cấp quyền đúng khi gia nhập

Joiner workflow cần tạo identity đúng thời điểm, gán thuộc tính chuẩn và cấp quyền nền tảng theo vai trò. Mục tiêu là developer có thể bắt đầu làm việc mà không được cấp quyền rộng hơn nhiệm vụ.

### Các bước joiner

1. Nhận thông tin người mới từ nguồn chuẩn, bao gồm loại quan hệ làm việc và ngày bắt đầu.
2. Xác minh identity chưa tồn tại hoặc xử lý trường hợp rehire theo policy.
3. Tạo/activate account trong IdP và thiết lập MFA hoặc phương thức xác thực được yêu cầu.
4. Gán team, manager/sponsor, worker type và cost center.
5. Tính entitlement theo job function, team, project và environment.
6. Đồng bộ group membership tới directory và ứng dụng đích.
7. Cấp quyền repository, CI/CD, development workspace, service catalog và tài liệu phù hợp.
8. Chỉ cấp quyền production hoặc quyền nhạy cảm khi có yêu cầu và approval riêng.
9. Ghi audit và xác nhận các hệ thống đích đã provision thành công.

### Role baseline và quyền theo yêu cầu

Có thể tách quyền thành hai lớp:

- **Baseline access:** quyền tối thiểu cần cho vai trò, ví dụ đọc tài liệu kỹ thuật, truy cập developer portal và repository của team.
- **Request-based access:** quyền đặc biệt như deploy production, đọc dữ liệu restricted, quản trị IAM hoặc truy cập cloud account nhạy cảm.

Không nên cấp quyền production chỉ vì một người thuộc nhóm `engineer`. Role cần gắn với service, environment, action và approval policy. Các group mặc định nên có owner, mục đích, tiêu chí membership và quy trình review.

### Ví dụ joiner entitlement

Một developer mới vào `payments-platform` có thể nhận:

| Tài nguyên | Quyền khởi tạo | Điều kiện |
| --- | --- | --- |
| Developer portal | Read/self-service trong project được gán | Team membership |
| Repository của team | Read hoặc write theo CODEOWNERS | Repo owner policy |
| CI/CD | Xem pipeline, chạy job non-production | Project role |
| Development workspace | Tạo workspace trong quota | Owner và budget hợp lệ |
| Observability development | Đọc log/trace của service thuộc team | Resource scope |
| Production deployment | Chưa cấp mặc định | Request và approval riêng |
| Production secret | Không cấp mặc định | JIT hoặc workload identity theo policy |

Quyền baseline cần được rà soát định kỳ. Nếu vai trò thực tế thay đổi, mover workflow phải cập nhật entitlement chứ không tích lũy quyền qua nhiều lần điều chuyển.

## Quản lý Mover: thay đổi team và trách nhiệm

Mover thường khó hơn joiner vì người dùng có thể cần quyền mới ngay trong khi quyền cũ cần được thu hồi. Nếu chỉ thêm group mới mà không xóa group cũ, quyền tích lũy sẽ vượt quá trách nhiệm hiện tại.

### Những thay đổi cần xử lý

- chuyển team hoặc department;
- thay manager hoặc sponsor;
- đổi job function hoặc cấp bậc;
- chuyển project/service ownership;
- chuyển từ employee sang contractor hoặc ngược lại;
- thay đổi location hoặc jurisdiction;
- chuyển sang leave/suspension hoặc quay lại làm việc;
- đổi cost center hoặc đơn vị chịu ngân sách.

Không phải mọi thay đổi profile đều cần thu hồi toàn bộ quyền. Policy cần phân biệt thay đổi có ảnh hưởng tới authorization và thay đổi chỉ mang tính thông tin. Ví dụ đổi display name không nên làm mất quyền; chuyển từ team quản trị cloud sang nhóm phát triển ứng dụng cần đánh giá lại các role đặc quyền.

### Quy trình mover an toàn

1. Nhận sự kiện thay đổi với effective date và nguồn chuẩn.
2. Tính entitlement mong muốn dựa trên vai trò/team mới.
3. So sánh với entitlement hiện tại để tạo diff: giữ, thêm, thu hồi hoặc cần review.
4. Xác định quyền cũ có cần giữ trong thời gian overlap hay không.
5. Yêu cầu approval nếu có quyền nhạy cảm hoặc ownership chuyển giao.
6. Cấp quyền mới và xác minh khả năng làm việc cần thiết.
7. Thu hồi quyền cũ tại thời điểm hiệu lực theo policy.
8. Cập nhật service/resource owner và cost center nếu có thay đổi.
9. Reconcile các hệ thống đích và ghi audit.

### Tránh privilege accumulation

Một người chuyển qua nhiều team có thể tích lũy group membership nếu mover workflow chỉ thêm quyền. Nên tính desired state từ nguồn chuẩn và policy, sau đó đối chiếu actual state. Không nên coi danh sách group hiện tại là danh sách quyền cần giữ.

Với quyền được cấp trực tiếp (direct grant) ngoài group, cần có inventory và owner. Mỗi direct grant nên có lý do, approver, scope và expiry. Quyền không còn được giải thích phải được review hoặc thu hồi theo quy trình.

### Overlap có thời hạn

Trong một số trường hợp, người chuyển team cần hỗ trợ bàn giao service cũ. Có thể giữ một số quyền trong thời gian overlap, nhưng cần:

- service/resource scope cụ thể;
- action được phép;
- lý do và ticket/transfer reference;
- approver;
- thời điểm bắt đầu và hết hạn;
- audit và auto-revoke.

Overlap không được biến thành cách giữ toàn bộ quyền cũ vô thời hạn. Nếu người dùng cần tiếp tục hỗ trợ team cũ sau ngày hiệu lực, hãy tạo support grant riêng có thời hạn và owner.

## Quản lý Leaver: thu hồi quyền khi rời tổ chức

Leaver workflow cần phối hợp giữa thời điểm hiệu lực, mức độ rủi ro và tính liên tục của dịch vụ. Khi quan hệ làm việc kết thúc, mục tiêu là ngăn truy cập trái phép càng sớm càng tốt, đồng thời không làm mất dữ liệu, service hoặc quyền sở hữu tài sản cần chuyển giao.

### Phân biệt các trạng thái leaver

| Trạng thái | Ý nghĩa | Hành vi gợi ý |
| --- | --- | --- |
| Planned termination | Ngày rời tổ chức đã được xác định trước | Lập transfer plan, lên lịch disable/revoke theo effective date |
| Immediate termination | Quyền cần bị thu hồi ngay theo quyết định có thẩm quyền | Disable identity và revoke session/credential khẩn cấp; audit đầy đủ |
| Leave of absence | Tạm nghỉ, có thể quay lại | Suspend hoặc hạn chế quyền theo policy; giữ identity và dữ liệu theo quy định |
| Contract expiry | Hợp đồng vendor/contractor hết hạn | Disable external identity, thu hồi grants và xác nhận sponsor/resource |
| Suspension / investigation | Tạm dừng truy cập trong khi xử lý tình huống | Hạn chế identity và quyền theo chỉ đạo có thẩm quyền; bảo toàn evidence |
| Rehire | Người từng rời tổ chức quay lại | Xác minh lại identity, sponsor/team và tính entitlement từ đầu |

Không nên dùng một thao tác delete account cho mọi tình huống. Disable, suspend, revoke session, archive và delete có semantics khác nhau. Một số dữ liệu cần được giữ theo retention hoặc legal hold; việc giữ hồ sơ không có nghĩa người đã rời tổ chức tiếp tục có quyền đăng nhập.

### Trình tự offboarding

Một workflow leaver có thể gồm:

1. **Nhận sự kiện:** xác thực nguồn, person ID, trạng thái và effective date.
2. **Đánh giá rủi ro:** xác định immediate hay planned, external identity, quyền đặc biệt và service đang sở hữu.
3. **Disable authentication:** chặn login/federation và các phương thức xác thực theo policy.
4. **Revoke active sessions:** thu hồi refresh token, session, remembered device và session cookie nếu hệ thống hỗ trợ.
5. **Revoke credentials:** personal access token, API key, SSH key, certificate, app password và credential cá nhân.
6. **Remove entitlements:** xóa group membership, role binding, cloud IAM assignment, repository permission và application grant.
7. **Review workload/resource:** tìm service account hoặc automation bị gắn với cá nhân; chuyển sang owner/workload identity phù hợp.
8. **Transfer ownership:** chuyển repository, service, dashboard, alert, workspace, data asset, scheduled job và billing responsibility.
9. **Secure data and devices:** xử lý thiết bị, file, mailbox, export và dữ liệu theo policy/retention.
10. **Reconcile:** kiểm tra các hệ thống đích đã vô hiệu hóa quyền và không còn grant không mong muốn.
11. **Close:** lưu audit evidence, trạng thái hoàn tất và các ngoại lệ còn hiệu lực.

Với immediate termination, disable identity và revoke active session cần được ưu tiên theo quy trình khẩn cấp. Các bước chuyển ownership có thể tiếp tục sau đó nhưng phải có owner thay thế để dịch vụ không bị bỏ trống.

### Thu hồi session và token

Disable account ở IdP không nhất thiết kết thúc mọi session đã được cấp. Access token có thể còn hiệu lực tới khi hết hạn; ứng dụng có thể duy trì session riêng; CLI hoặc IDE có thể lưu refresh token; cloud STS credential có thể tồn tại tới expiration.

Các biện pháp gồm:

- revoke refresh token và session tại IdP;
- invalidate session phía ứng dụng nếu có API hoặc back-channel logout;
- thu hồi OAuth grant và personal access token;
- disable API key và app password;
- revoke SSH certificate hoặc xóa public key khỏi authorized principal;
- disable client certificate hoặc rotate CA/credential khi cần;
- thu hồi cloud role/session theo capability của provider;
- xóa device trust hoặc remembered-device grant;
- kiểm tra token cache, CLI credential và integration connection.

Nếu một hệ thống không hỗ trợ revoke ngay, cần đánh giá thời hạn token, giảm thời gian sống, chặn refresh, disable principal và ghi nhận residual access cho tới khi credential hết hiệu lực. Không được báo offboarding hoàn tất nếu còn đường truy cập đáng kể chưa được xử lý hoặc chấp nhận rõ ràng.

### Thu hồi quyền trong IDP và các hệ thống đích

Một developer có thể có quyền qua nhiều đường:

| Hệ thống | Quyền cần thu hồi hoặc cập nhật |
| --- | --- |
| IdP / directory | Login, MFA methods theo policy, group membership, federation session |
| Developer portal | Project role, self-service grant và personal access |
| Source control | Repository/team membership, PAT, deploy key và review assignment |
| CI/CD | Pipeline role, runner token, environment approval và secret access |
| Cloud IAM | User/group role, access key, console session và temporary grant |
| Kubernetes | Group mapping, RoleBinding/ClusterRoleBinding, client certificate |
| Secret manager | Human policy, secret lease, token và credential rotation |
| Database/cache/queue/storage | User, role, ACL, key, bucket policy hoặc connection credential |
| Observability | Query scope, saved query ownership, dashboard share và export grant |
| Incident management | On-call membership, escalation schedule và responder role |
| Collaboration tools | Workspace membership, integration token và shared link |

Không phải mọi hệ thống đều nhận được một lệnh SCIM disable. Một số cần API riêng, connector hoặc workflow do platform team quản lý. Inventory integration phải chỉ rõ cơ chế và thời gian thu hồi dự kiến.

## Chuyển giao tài sản và ownership trước khi đóng tài khoản

Một leaver có thể là owner duy nhất của repository, service, database, dashboard, alert, workspace hoặc scheduled job. Nếu chỉ disable identity mà không chuyển ownership, tổ chức có thể mất khả năng phát hành, xử lý incident hoặc gia hạn tài nguyên.

### Tài sản cần rà soát

- repository, branch protection, CODEOWNERS và pull request đang mở;
- service catalog entry, service owner và technical contact;
- pipeline, deployment environment và release approval;
- cloud project/account, resource, IaC state và automation job;
- database, bucket, queue, cache và data pipeline;
- secret, certificate, signing key và integration;
- dashboard, alert, saved query và report;
- incident, on-call schedule, runbook và support contract;
- workspace, license, reservation và cost center;
- domain, DNS, certificate renewal và external vendor account.

### Nguyên tắc chuyển ownership

Ownership cần chuyển sang team hoặc principal có trách nhiệm lâu dài, không đơn giản chuyển sang manager hoặc một đồng nghiệp bất kỳ. Team nhận cần xác nhận khả năng vận hành, quyền và support model. Nếu chưa có owner mới, cần tạo trạng thái orphan/needs-assignment và escalation; không để tài sản tiếp tục mang tên người đã rời tổ chức.

Không chuyển personal credential cho người khác. Thay vào đó:

- chuyển quyền sở hữu repository/service qua team group;
- tạo workload identity cho automation;
- rotate credential có liên quan;
- cập nhật secret reference và owner;
- chuyển alert/on-call và dashboard;
- gán lại cost center và budget;
- lưu audit về người bàn giao và người tiếp nhận.

### Không nhầm human identity với workload identity

Một lỗi nghiêm trọng là ứng dụng hoặc pipeline dùng personal access token của developer để chạy tự động. Khi người đó rời tổ chức, revoke token có thể làm build/deploy dừng; giữ token lại thì tạo rủi ro truy cập dưới danh tính đã chấm dứt.

Automation nên dùng workload identity hoặc service principal có owner, purpose, scope và rotation policy riêng. Khi phát hiện service account được tạo bởi một leaver, không nên xóa ngay trước khi tìm consumer. Hãy xác định dependency, tạo identity thay thế, cập nhật workload, kiểm tra hoạt động rồi revoke identity cũ.

## Đồng bộ group và entitlement

Group là cách phổ biến để quản lý quyền theo team và vai trò. Nhưng group membership cần có owner, nguồn chuẩn và quy tắc đồng bộ. Group lồng nhau, direct grant và mapping giữa nhiều directory có thể tạo ra quyền khó nhìn thấy.

### Desired state và actual state

Một mô hình hiệu quả là tính desired state từ nguồn chuẩn và policy, sau đó so sánh với actual state ở từng hệ thống.

| Thành phần | Câu hỏi |
| --- | --- |
| Source attributes | Người dùng hiện thuộc team/role nào theo nguồn chuẩn? |
| Group rules | Điều kiện nào đưa principal vào hoặc ra khỏi group? |
| Entitlement mapping | Group/attribute được ánh xạ tới role/action/resource nào? |
| Direct grants | Có quyền cấp trực tiếp ngoài group không? Ai sở hữu và vì sao? |
| Target state | Hệ thống đích đang có group/role/permission nào? |
| Reconciliation | Khác biệt nào được tự sửa, cần approval hay cần điều tra? |

Group membership không nên trở thành nguồn chuẩn duy nhất nếu nó được đồng bộ một chiều từ HRIS hoặc team registry. Nếu người dùng tự thêm mình vào group đặc quyền trong hệ thống đích, reconciliation cần phát hiện và xử lý theo policy.

### Quy tắc group cần có owner

Mỗi group quan trọng nên có:

- mục đích và resource scope;
- owner/approver;
- nguồn membership chuẩn;
- điều kiện join/leave;
- expiry hoặc review cadence;
- quyền được cấp qua group;
- quy trình xử lý member ngoại lệ;
- audit cho thay đổi membership.

Group đặc quyền không nên có membership tự do. Cần approval, JIT hoặc access review theo mức rủi ro. Group không có owner hoặc không còn được dùng cần được review và decommission.

## Xử lý event trễ, trùng và lỗi đồng bộ

Lifecycle automation thường chạy bất đồng bộ qua nhiều hệ thống. Một event có thể tới hai lần, tới sai thứ tự hoặc bị connector đích từ chối. Cần thiết kế để kết quả cuối cùng vẫn hội tụ về desired state.

### Idempotency và event ordering

Mỗi event nên có:

- event ID duy nhất;
- person/identity ID ổn định;
- event type và effective timestamp;
- source version hoặc sequence number;
- correlation ID;
- actor/source system;
- dữ liệu thay đổi hoặc reference tới snapshot chuẩn.

Provisioning action cần idempotent: disable một account đã disable không gây lỗi trạng thái; xóa một group membership đã bị xóa vẫn có kết quả xác định; retry không tạo thêm credential hoặc duplicate principal.

Nếu event `Mover` cũ đến sau `Leaver`, hệ thống không được vô tình kích hoạt lại identity. Có thể dùng source version, effective time và trạng thái authoritative để từ chối event cũ. Đối với leaver, policy có thể ưu tiên trạng thái disable cho tới khi có sự kiện rehire được xác minh rõ.

### Eventual consistency và trạng thái offboarding

Không phải mọi hệ thống đích cập nhật cùng lúc. Một connector có thể hoàn tất trong vài giây, hệ thống khác cần vài phút hoặc phải chờ API. Nên biểu diễn trạng thái theo từng target:

| Target | Trạng thái ví dụ |
| --- | --- |
| IdP login | `DISABLED` |
| Refresh sessions | `REVOKED` |
| Source control | `REVOKED` |
| Cloud IAM | `PENDING_RECONCILIATION` |
| Kubernetes | `REVOKED` |
| Secret manager | `ROTATION_REQUIRED` |
| Service ownership | `TRANSFER_PENDING` |

Tổng trạng thái không nên là `COMPLETED` nếu một target quan trọng vẫn `PENDING` hoặc thất bại mà không có risk acceptance. Dashboard cần cho biết target nào lỗi, thời gian từ event, retry count và owner xử lý.

### Retry, dead letter và reconciliation

- retry lỗi tạm thời như timeout, rate limit hoặc service unavailable;
- dùng exponential backoff và jitter để tránh tạo tải đồng loạt;
- phân loại lỗi vĩnh viễn như invalid principal hoặc permission denied;
- đưa event không xử lý được vào dead-letter queue;
- cảnh báo owner và tạo action item;
- reconciliation định kỳ so sánh group, role, session và target account;
- lưu evidence trước/sau khi sửa drift.

Không nên tự retry vô hạn hoặc bỏ qua lỗi connector. Một leaver event bị kẹt có thể để lại quyền tồn tại lâu hơn dự kiến; cần SLA và escalation rõ.

## Ngoại lệ, break-glass và bảo toàn bằng chứng

Một số trường hợp cần ngoại lệ: người rời tổ chức tiếp tục hỗ trợ trong thời hạn hợp đồng; legal hold cần bảo toàn mailbox/file; incident cần giữ quyền tạm thời cho một external responder; hoặc một hệ thống legacy chưa hỗ trợ revoke tự động.

Mỗi ngoại lệ cần có:

- principal và sponsor;
- service/resource/action scope;
- lý do và ticket/contract/incident reference;
- approver có thẩm quyền;
- thời hạn bắt đầu/kết thúc;
- biện pháp bù trừ như read-only, network restriction hoặc session recording;
- owner theo dõi và điều kiện thu hồi;
- audit và review sau khi hết hạn.

Break-glass phải tách khỏi quyền thường trực và có auto-expiry. Việc giữ dữ liệu để điều tra hoặc tuân thủ không đồng nghĩa giữ quyền truy cập của người đã rời tổ chức. Nếu cần preservation, hãy chuyển custody sang legal/compliance hoặc owner phù hợp và ghi rõ quyền được phép.

Với immediate termination hoặc investigation, cần phối hợp quy trình bảo toàn evidence với security/legal theo policy. Không xóa log, thiết bị hoặc dữ liệu có thể là bằng chứng; đồng thời không duy trì quyền đăng nhập chỉ để bảo toàn dữ liệu.

## Audit và bằng chứng tuân thủ

JML cần audit từ nguồn sự kiện tới trạng thái cuối ở các hệ thống đích. Audit giúp chứng minh ai yêu cầu, ai phê duyệt, quyền nào được thêm/xóa và khi nào việc thu hồi hoàn tất.

Các event quan trọng:

- `identity.lifecycle.received`;
- `identity.created` / `identity.activated` / `identity.disabled`;
- `identity.group.added` / `identity.group.removed`;
- `identity.entitlement.granted` / `identity.entitlement.revoked`;
- `identity.session.revoked`;
- `identity.credential.revoked` / `identity.credential.rotated`;
- `identity.resource_owner.transferred`;
- `identity.provisioning.failed` / `identity.reconciled`;
- `identity.exception.approved` / `identity.exception.expired`.

Audit record nên có event ID, person/identity reference, source system, actor, target system, resource scope, action, policy version, approval reference, timestamp, outcome và correlation ID. Tránh ghi credential value, token hoặc dữ liệu cá nhân không cần thiết vào log audit.

Quyền đọc audit cần được tách khỏi quyền quản trị identity. Người có quyền thay đổi group không nhất thiết được phép xóa hoặc sửa audit record. Audit store nên có integrity protection, retention và access review phù hợp.

## Ví dụ end-to-end: developer rời payments-platform

Một developer thuộc team `payments-platform` sẽ rời tổ chức vào cuối ngày làm việc. Người này đang sở hữu một repository, hai dashboard, một personal development workspace và một số pipeline token cũ.

1. **Nguồn nhân sự:** HRIS phát sự kiện `Leaver` với person ID ổn định và effective time.
2. **Xác thực event:** lifecycle service kiểm tra chữ ký/source, version và trạng thái hiện tại.
3. **Inventory:** IDP tìm repository, service catalog entry, dashboard, workspace, group membership, cloud role và token liên quan.
4. **Ownership transfer:** repository được chuyển về team group; service owner và dashboard owner được cập nhật; workspace được bàn giao hoặc cleanup theo policy.
5. **Disable login:** IdP disable identity tại effective time và chặn federation login.
6. **Session/token revoke:** refresh token, application session và personal access token bị thu hồi; deploy token cũ được thay bằng workload identity.
7. **Entitlement removal:** group, cloud role, Kubernetes binding, observability grant và secret manager policy được gỡ.
8. **Credential rotation:** credential có nguy cơ bị biết hoặc gắn với cá nhân được rotate; automation được xác minh hoạt động bằng identity mới.
9. **Target reconciliation:** source control và Kubernetes xác nhận revoke; cloud IAM connector timeout nên trạng thái vẫn `PENDING_RECONCILIATION` và phát cảnh báo.
10. **Retry:** connector retry theo backoff, xác minh actual state và hoàn tất revoke.
11. **Closeout:** audit lưu thời điểm disable, session revoke, target outcome, ownership transfer và ngoại lệ còn hiệu lực.

Nếu cloud IAM chưa xác nhận revoke, quy trình không báo hoàn tất tuyệt đối. Owner/security thấy target còn pending, risk và thời gian tồn tại; có thể áp dụng biện pháp bù trừ như chặn federation hoặc disable principal ở lớp cloud cho tới khi reconciliation xong.

## Đo lường chất lượng đồng bộ và thu hồi quyền

Các chỉ số nên đo cả tốc độ, độ đầy đủ và chất lượng dữ liệu:

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
| --- | --- | --- |
| Joiner provisioning lead time | Thời gian từ effective start tới baseline access sẵn sàng | Người mới có thể bắt đầu làm việc đúng lúc không? |
| Mover entitlement accuracy | Tỷ lệ mover event phản ánh đúng desired state | Quyền cũ có bị giữ lại hoặc quyền mới bị thiếu không? |
| Leaver disable latency | Thời gian từ effective event tới disable identity | Truy cập đăng nhập bị chặn nhanh tới mức nào? |
| Session/token revocation latency | Thời gian thu hồi session và credential | Còn token/session nào có thể tiếp tục hoạt động không? |
| Target revocation coverage | Tỷ lệ hệ thống đích xác nhận revoke | Có connector nào thường xuyên bỏ sót không? |
| Reconciliation drift | Số entitlement khác desired state | Quyền ngoài quy trình có còn tồn tại không? |
| Orphaned ownership count | Số service/resource không có owner hợp lệ | Tài sản nào có nguy cơ bị bỏ trống? |
| Exception overdue rate | Tỷ lệ ngoại lệ quá hạn | Quyền tạm thời có được thu hồi đúng lúc không? |
| Failed provisioning rate | Tỷ lệ event/action thất bại | Hệ thống đích hoặc mapping nào cần cải thiện? |
| Audit completeness | Tỷ lệ action có evidence và correlation ID | Có thể chứng minh quy trình đã chạy không? |

Metric cần định nghĩa rõ mốc thời gian và mẫu số. Ví dụ, `leaver disable latency` có thể đo từ effective timestamp chứ không phải thời điểm HR nhập thông tin. Với planned termination, sự kiện có thể đến trước nhiều ngày; cần báo cáo cả thời gian chuẩn bị và thời điểm revoke thực tế. Không nên gộp lỗi connector tạm thời với trường hợp ngoại lệ được phê duyệt.

## Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ disable IdP account | Session, token hoặc quyền ở ứng dụng đích vẫn còn | Revoke session/credential và reconcile mọi target |
| Chỉ thêm group khi mover | Privilege accumulation | Tính desired state và diff cả quyền cần thu hồi |
| Dùng email làm identity key | Đổi email hoặc tái sử dụng địa chỉ gây mapping sai | Dùng immutable identifier và mapping có kiểm soát |
| Tin một webhook là hoàn tất | Event có thể trễ, trùng hoặc bị connector từ chối | Acknowledgement, retry, dead letter và reconciliation |
| Delete account ngay lập tức | Mất audit context, ownership và khả năng xử lý tài sản | Disable/revoke trước; archive/delete theo retention |
| Chuyển personal token cho đồng nghiệp | Không truy vết được và credential gắn với người cũ | Dùng workload identity, rotate và cập nhật consumer |
| Không chuyển service/resource ownership | Repository, alert hoặc workspace bị orphan | Inventory và acceptance của owner mới |
| Cấp lại mọi quyền khi rehire | Quyền cũ có thể không còn phù hợp | Tính entitlement mới từ role/team hiện tại |
| External identity không có expiry | Vendor/contractor account tồn tại lâu hơn hợp đồng | Sponsor, end date, periodic review và auto-disable |
| Báo leaver completed khi target còn pending | Quyền thực tế chưa bị thu hồi | Trạng thái theo target và risk acceptance rõ |
| Không xử lý break-glass/exception | Quyền tạm thời trở thành quyền thường trực | TTL, owner, auto-revoke và review |
| Không bảo toàn evidence đúng cách | Khó điều tra hoặc vi phạm retention | Phối hợp legal/security và tách data preservation khỏi access |

## Checklist triển khai JML trong IDP

Trước khi đưa workflow JML vào vận hành, cần xác nhận:

- authoritative source cho employment, team, manager, sponsor và end date được định nghĩa;
- identity dùng immutable identifier và có mapping tới từng hệ thống đích;
- joiner baseline access dựa trên role/team và least privilege;
- mover workflow tính cả quyền cần thêm lẫn quyền cần thu hồi;
- leaver workflow phân biệt planned, immediate, leave, suspension và contract expiry;
- disable identity được kết hợp với revoke session, token, credential và federation;
- tất cả target quan trọng có connector/API và trạng thái xác nhận;
- service/resource ownership được inventory và chuyển giao;
- workload identity được tách khỏi human identity;
- external identity có sponsor, scope và expiry;
- event có ID/version, idempotency, retry, dead-letter và reconciliation;
- exception/break-glass có approval, scope, expiry và auto-revoke;
- audit ghi nhận source, actor, action, target, outcome và correlation ID;
- dashboard đo latency, coverage, drift, orphaned ownership và exception overdue;
- quy trình rehire không tự động khôi phục entitlement cũ;
- retention và evidence preservation được xử lý theo policy.

Đồng bộ thay đổi thành viên và thu hồi quyền là một vòng đời liên tục, không phải một thao tác disable tài khoản đơn lẻ. Khi IDP kết hợp nguồn dữ liệu chuẩn, định danh ổn định, desired-state reconciliation, thu hồi session/credential, chuyển ownership và audit theo từng hệ thống đích, tổ chức có thể cấp quyền đúng lúc, loại bỏ quyền không còn cần và giữ cho dịch vụ tiếp tục được vận hành an toàn khi con người thay đổi vai trò hoặc rời tổ chức.
