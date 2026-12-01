# Tổ chức organization, team và người dùng trong AWX / Automation Controller

## 1. Vì sao cấu trúc tổ chức quan trọng khi tự động hóa hạ tầng?

Ansible có thể quản lý inventory, kết nối SSH/WinRM, playbook, role, collection và biến Jinja2 để cấu hình nhiều máy nhất quán. Nhưng khi nhiều kỹ sư cùng sử dụng một nền tảng triển khai tự động hóa, vấn đề không chỉ là **playbook chạy đúng**: ai được xem inventory production, ai được sửa job template, ai có quyền chạy playbook với credential mạnh, ai có thể cấp thêm quyền và ai chịu trách nhiệm khi một job thất bại?

**AWX** là dự án upstream mã nguồn mở cung cấp giao diện web, REST API, bộ lập lịch và cơ chế phân quyền (RBAC) cho Ansible. **Automation Controller** là thành phần điều phối thực thi trong **Red Hat Ansible Automation Platform (AAP)**; cách quản lý danh tính và giao diện có thể khác theo phiên bản AAP. Bài này tập trung vào ba đối tượng nền tảng:

- **Organization:** ranh giới quản lý logic cho tập người dùng, team, project, inventory và tài nguyên automation.
- **Team:** một nhóm thành viên thuộc một organization, giúp cấp quyền cho cả nhóm thay vì gán lẻ từng người.
- **User:** danh tính đăng nhập (con người hoặc danh tính kỹ thuật theo chính sách) có quyền trực tiếp và/hoặc quyền kế thừa qua team.

Ba đối tượng kết hợp với **role-based access control (RBAC)** để biến chính sách “nhóm nào được làm gì với tài nguyên nào” thành cấu hình nền tảng có thể quản lý, kiểm toán và thu hồi. Mục tiêu là **least privilege**: chỉ cấp những quyền cần thiết, đúng phạm vi và đúng thời gian.

**Sau bài học, bạn có thể** thiết kế organization/team/user cho hai nhóm vận hành, giải thích khác biệt giữa membership và quyền trên resource, gán quyền Execute/Use/Read/Admin hợp lý, thao tác qua UI AWX hoặc AAP 2.6, hiểu những điều kiện khi tự động hóa qua API/collection, kiểm tra hiệu lực phân quyền và xây dựng quy trình onboarding/offboarding.

> **Phạm vi phiên bản:** Hướng dẫn về AWX dựa trên tài liệu AWX community 24.6.1; phần Red Hat AAP sử dụng tài liệu AAP **2.6**. Tên tab, API và vai trò có thể khác ở cài đặt khác hoặc khi hệ thống được nâng cấp. Luôn đối chiếu tài liệu đúng phiên bản đang chạy trước khi thay đổi quyền production.

## 2. Ba đối tượng và mối quan hệ của chúng

| Đối tượng | Mục đích | Quan hệ | Không nên hiểu nhầm |
| --- | --- | --- | --- |
| `Organization` | Phân chia quản trị tài nguyên và quyền theo đơn vị/ngữ cảnh hoạt động. | Chứa/định phạm vi team và nhiều đối tượng automation như project, inventory. | Không tự tạo vùng cách ly mạng/VM hoặc tách hoàn toàn hạ tầng thực thi. |
| `Team` | Gom các user có cùng nhiệm vụ để kế thừa phân quyền. | Mỗi team thuộc **một** organization; organization có nhiều team. | Chỉ là thành viên team **không tự động** đồng nghĩa được chạy mọi template. |
| `User` | Danh tính thực hiện hành động trong giao diện/API. | Có thể có membership và vai trò ở các phạm vi được hệ thống cho phép. | User tồn tại không đồng nghĩa có quyền đọc, chạy hoặc sửa resource. |
| `Resource` | Đối tượng được bảo vệ như project, inventory, job template, credential, workflow. | Có thể có role grant cho user/team. | “Có thể xem credential” hoặc “Use credential” không có nghĩa xem được giá trị secret. |
| `Role / assignment` | Một tập quyền áp trên phạm vi system/organization/team/resource. | Gán trực tiếp user hoặc gán cho team để thành viên kế thừa. | Role RBAC **không phải** Ansible role trong `roles/` của repository. |

Ví dụ cấu trúc cho một nhóm quản trị ứng dụng thanh toán:

```mermaid
flowchart TD
    P["AWX / Automation Platform"]
    P --> O1["Organization: payments"]
    P --> O2["Organization: analytics"]
    O1 --> T1["Team: payments-ops"]
    O1 --> T2["Team: payments-developers"]
    O1 --> T3["Team: payments-auditors"]
    O2 --> T4["Team: analytics-ops"]
    T1 --> U1["User: ops1"]
    T2 --> U2["User: dev1"]
    T3 --> U3["User: audit1"]
    O1 --> R["Projects / Inventories / Templates / Credentials"]
    T1 -. "Execute / Use / quản trị theo vai trò" .-> R
    T2 -. "Execute template lab" .-> R
    T3 -. "Read / Auditor" .-> R
```

Sơ đồ thể hiện **quan hệ logic**, không phải ràng buộc tự động về quyền. Tạo team `payments-ops` chưa cấp cho team quyền vào inventory `payments-prod`; người quản trị phải **gán resource role** phù hợp. Một user có thể được cấp role **trực tiếp** ngoài quyền nhận qua team, vì vậy muốn biết quyền hiệu lực phải kiểm tra cả hai nguồn.

Trong AAP 2.6 có một điểm rất quan trọng: **thêm một user vào team không tự động thêm user đó làm member của organization chứa team**. Một số thao tác ở mức organization (ví dụ tạo resource trong organization) còn yêu cầu membership organization riêng, dù user đã kế thừa role thông qua team. Hãy xác minh hai loại membership khi gặp lỗi “có team role nhưng vẫn bị từ chối tạo resource”.

## 3. Phân biệt RBAC với việc dùng Ansible role trong playbook

Các từ `role` xuất hiện ở hai chỗ hoàn toàn khác nhau:

**Ansible role (nội dung automation):** tập `tasks/`, `handlers/`, `templates/`, `defaults/` để triển khai logic cấu hình. Ví dụ role `nginx_baseline` dùng module `ansible.builtin.template` và `ansible.builtin.service` để đảm bảo Nginx ở trạng thái mong muốn.

**RBAC role (quyền trên platform):** mô tả người dùng hoặc team được phép đọc, chạy, sửa hoặc quản lý một đối tượng AWX/Controller. Ví dụ role `Execute` trên job template `Deploy Nginx - staging` cho phép người được cấp quyền khởi chạy template đó, không tự động cho phép sửa template hay đọc credential.

Ví dụ hai chiều:

```yaml
# Playbook trong Git: sử dụng Ansible role thực thi cấu hình.
---
- name: Cấu hình webservers
  hosts: webservers
  become: true
  roles:
    - nginx_baseline
```

Còn trong AWX/Controller, team `payments-developers` có thể được gán **Execute** cho job template chạy chính playbook này trên staging. Một thành viên team có thể bấm Launch trong phạm vi quyền nhưng không nhất thiết có quyền sửa playbook Git, sửa inventory production hoặc xem SSH private key.

**Kết luận:** Ansible role làm việc *trên máy được quản lý*; RBAC role điều khiển *ai được yêu cầu controller chạy automation và thao tác với tài nguyên quản trị*.

## 4. Vì sao phải phân biệt AWX với AAP Automation Controller 2.6?

Mặc dù khái niệm chung tương tự nhau, **vị trí quản lý user/team/organization khác nhau theo sản phẩm và phiên bản**:

| Nội dung | AWX community (tham chiếu user guide 24.6.1) | Red Hat AAP 2.6 |
| --- | --- | --- |
| Giao diện để quản lý | Menu Organizations, Teams, Users trong giao diện AWX. | **Unified UI → Access Management → Organizations / Teams / Users**. |
| Identity/membership | AWX quản lý các đối tượng và role trong hệ thống AWX. | **Platform gateway** là nơi quản lý danh tính/quyền chung giữa nhiều thành phần. |
| Gán quyền lên resource | RBAC của AWX, Team Access/User Access hoặc các màn hình quyền tương ứng. | Chọn role đúng **component context** (ví dụ Automation Execution vs Automation Decisions). |
| API cho user/team/organization | AWX/controller API, thường dưới `/api/v2/` cho cài đặt AWX. | Ưu tiên **platform gateway API** hoặc Unified UI để đồng bộ các thành phần. |
| Trường hợp nâng cấp | Có thể thay đổi RBAC/API giữa bản phát hành AWX. | IAM được di chuyển về platform gateway; dùng legacy controller API có thể gây chậm đồng bộ với thành phần như Event-Driven Ansible. |

Tài liệu AAP 2.6 khuyến cáo quản lý **users, teams, organizations qua Unified UI hoặc platform gateway API** để thay đổi được đồng bộ đúng thời điểm. Nếu dùng legacy automation controller API, dữ liệu có thể mất thời gian để lan truyền tới Event-Driven Ansible controller và khiến user/team mới gặp lỗi xác thực tạm thời. Không lấy ví dụ API AWX `/api/v2/users/` rồi mặc định rằng đó là API IAM chính nên dùng trên mọi bản AAP 2.6.

Đối với môi trường AAP 2.6 có nhiều thành phần, một role mang cùng tên `Read` hoặc `Admin` có thể tồn tại ở nhiều resource/component khác nhau. **Phải chọn đúng resource và component** khi cấp quyền; không dựa hoàn toàn vào tên role ngắn.

## 5. Thiết kế ranh giới organization trước khi tạo team

Một organization nên đại diện cho **phạm vi quản trị cần tách quyền và trách nhiệm**, không phải luôn đồng nghĩa với một business unit hoặc một môi trường. Ví dụ:

- Tách `payments` và `analytics` khi hai nhóm có vòng đời, owner, inventory và credential độc lập.
- Giữ staging và production trong **một organization**, nhưng tách inventory/job template/credential và role, khi cùng một nhóm platform chịu trách nhiệm và chỉ cần quyền chi tiết theo resource.
- Chỉ tách staging/prod thành các organization riêng nếu có lý do quản trị, tenant boundary hoặc yêu cầu audit rõ ràng. Việc tách theo organization **không tự cô lập instance group, network hoặc cloud IAM**.

Một cấu trúc nên mô tả ít nhất:

| Thông tin organization | Ví dụ cho `payments` | Lý do |
| --- | --- | --- |
| Tên ổn định | `payments` | Dễ tìm trong UI/API và tránh mơ hồ. |
| Mô tả | “Automation for payment services; owner: platform-payments” | Phục vụ onboarding và audit. |
| Owner/nhóm quản trị | `payments-platform-owners` | Chỉ rõ ai được phê duyệt quyền và thay đổi. |
| Phạm vi inventory | `payments-staging`, `payments-production` | Tách mục tiêu trước khi chạy job. |
| Tài khoản dùng chung | Có quy trình service account và token riêng | Tránh dùng chung mật khẩu administrator cho CI. |
| Execution environment | Image được kiểm soát phiên bản | Bảo đảm collection/module phụ thuộc nhất quán. |
| Instance group/scheduling | Nhóm thực thi được phép | Phân bố capacity không đồng nghĩa RBAC. |

**Quy tắc đặt tên:** dùng tên cụ thể và nhất quán để dễ tìm/mapping với nhóm IdP, ví dụ `org-payments`, `team-payments-ops`, `jt-payments-staging-deploy`. AWX cho phép tên tùy theo phiên bản, nhưng một quy tắc nội bộ ngăn cấp nhầm quyền khi có template trùng tên ở những organization khác nhau.

Trong một organization, dự án có thể có cùng một user thuộc nhiều team nếu người đó có nhiều chức trách. Điều này làm quyền trở thành **hợp** của các grants hiệu lực. Vì vậy tránh tạo quá nhiều team chồng chéo, nhất là team có quyền `Admin` hoặc `Use` trên credential mạnh.

## 6. Thiết kế team theo năng lực vận hành, không theo danh sách người

Một team tốt mô tả **nhiệm vụ được phép thực hiện**, thay vì tên người hoặc danh sách nhân sự ngắn hạn.

| Team mẫu | Nhiệm vụ | Cấp quyền gợi ý | Không nên cấp mặc định |
| --- | --- | --- | --- |
| `payments-owners` | Thiết kế, phê duyệt, quản lý resource trong phạm vi organization. | Organization Admin cho số ít người chịu trách nhiệm; review định kỳ. | System Administrator cho toàn platform. |
| `payments-operators` | Chạy các job bảo trì và theo dõi lỗi. | Execute trên job template được duyệt; Read trên các resource phù hợp. | Admin mọi project/inventory/credential. |
| `payments-developers` | Chạy deploy staging và kiểm tra kết quả. | Execute staging template, Read project cần thiết. | Execute production template nếu chưa được phê duyệt. |
| `payments-auditors` | Đối chiếu lịch sử, quyền và thay đổi. | Read/Auditor theo phạm vi cần kiểm toán. | Execute hoặc Use credential trừ khi có lý do riêng. |
| `payments-ci` (danh tính automation) | Pipeline khởi chạy template định danh. | Token/service identity với quyền Execute trên template cần thiết. | Admin toàn system hoặc token của một kỹ sư đã nghỉ việc. |

Team thuộc một organization, nhưng **role được gán cho team theo resource cụ thể**. Thêm `dev1` vào `payments-developers` chưa khiến `dev1` được chạy `jt-payments-staging-deploy` nếu team đó chưa được gán `Execute` cho template.

**Không dùng team làm thay nhóm kiểm soát nguồn Git.** Người có Execute quyền chạy template không tự nhiên có quyền merge playbook; quyền Git, AWX/Controller và cloud/SSH là các tầng độc lập, cần cấu hình nhất quán với quy trình duyệt thay đổi.

## 7. Các vai trò thường gặp và phạm vi đúng của chúng

Tên role bên dưới mô tả khái niệm thông dụng của AWX/Controller; role hiển thị chính xác thay đổi theo resource và phiên bản, nên phải chọn từ danh sách thực tế trong UI/API.

| Role/quyền | Phạm vi ví dụ | Cho phép gì? | Rủi ro khi cấp quá rộng |
| --- | --- | --- | --- |
| **System Administrator** | Toàn nền tảng | Quản lý rộng các đối tượng/cấu hình hệ thống. | Có thể ảnh hưởng mọi organization và hệ thống. |
| **Organization Admin** | Một organization | Quản lý thành viên, team và tài nguyên trong phạm vi cho phép. | Có thể cấp quyền rộng cho nhiều đối tượng cùng organization. |
| **Team Admin** | Một team | Quản lý thông tin, membership/team theo quyền. | Sai membership gây kế thừa quyền ngoài dự kiến. |
| **Member** | Organization hoặc team | Ghi nhận tư cách thành viên; là tiền đề cho một số thao tác. | *Không* đồng nghĩa được Launch mọi job. |
| **Read** | Project, Inventory, Template... | Xem metadata/đối tượng theo phạm vi. | Có thể lộ hostnames, mô tả hệ thống hoặc kết quả job chứa dữ liệu nhạy cảm. |
| **Execute** | Job Template/Workflow | Khởi chạy automation được định nghĩa. | Job có thể sử dụng credential mạnh hoặc thay đổi production. |
| **Use** | Inventory/Credential hoặc resource có hỗ trợ | Dùng resource vào một job theo cơ chế controller. | Có thể tác động hệ thống nhờ credential mà không cần đọc secret. |
| **Update** | Project/inventory source có hỗ trợ | Đồng bộ SCM hoặc nguồn inventory theo quyền. | Có thể kéo thay đổi ngoài ý muốn nếu source không được kiểm soát. |
| **Admin** | Một Project/Inventory/Template/... | Sửa và quản lý resource cụ thể. | Người dùng có thể thay mục tiêu, tham số hoặc hành vi automation. |
| **Auditor** | Hệ thống hoặc organization tùy bản | Xem thông tin theo phạm vi audit, thông thường không sửa. | Vẫn có thể truy cập thông tin cần bảo mật trong logs/metadata. |

**Ví dụ tối thiểu:** team `payments-operators` chỉ cần `Execute` trên `jt-payments-prod-restart` để chạy đúng quy trình restart đã phê duyệt; không cần `Admin` trên job template, `Admin` trên inventory hay `Use` trên mọi credential production. Quyền Execute trên một template đã cấu hình sẵn có thể đủ để khởi chạy với credential được template liên kết, tùy cấu hình template và RBAC phiên bản đang dùng.

**Tình huống đặc biệt:** nếu template cho phép nhập thêm extra variables, limit, inventory hoặc credential tại thời điểm launch, người được Execute có thể thay đổi phạm vi tác vụ trong những giới hạn cho phép. Với job template production, kiểm soát prompt-on-launch, survey, allowed variable, inventory limit và approval để không vô tình tạo một đường leo thang quyền.

## 8. Membership và quyền kế thừa: tính quyền hiệu lực thế nào?

Quyền hiệu lực của một user có thể đến từ nhiều con đường:

```mermaid
flowchart LR
    U["User: dev1"] --> M1["Member của org payments"]
    U --> M2["Member của team payments-developers"]
    U --> D["Role được gán trực tiếp"]
    M2 --> TR["Role gán cho team"]
    TR --> JT["Execute template staging"]
    D --> R["Read project"]
    M1 --> O["Có tư cách organization"]
    JT --> EF["Effective permissions"]
    R --> EF
    O --> EF
```

Điểm cần kiểm chứng khi một user không thực hiện được thao tác mong muốn:

1. **Identity:** user đã tồn tại, không bị vô hiệu hóa, đăng nhập bằng đúng nhà cung cấp danh tính?
2. **Organization membership:** user đã là thành viên organization phù hợp chưa, đặc biệt trên AAP 2.6?
3. **Team membership:** user thuộc đúng team, và team thực sự thuộc organization được thiết kế?
4. **Role assignment:** team hoặc user có role trên **resource đúng ID** chưa?
5. **Component context:** với AAP, đã chọn role thuộc Automation Execution nếu đây là job template Controller chưa?
6. **Resource readiness:** project đã sync, inventory có host, credential và execution environment tồn tại?
7. **Launch-time constraints:** template có survey, biến bắt buộc, inventory limit, approval/workflow gate không?

**Tư cách thành viên không phải toàn bộ quyền.** Một người là member `payments` vẫn có thể không thấy project private hoặc không Launch template nếu không được cấp quyền. Ngược lại, khi user bị xóa khỏi team, họ mất những quyền kế thừa **từ team đó**, nhưng có thể vẫn có **role gán trực tiếp** hoặc quyền từ team khác. Vì vậy offboarding phải kiểm tra toàn bộ assignments chứ không chỉ một danh sách thành viên.

## 9. Quy trình bằng giao diện AWX community

Phần này dành cho **AWX community** với cấu trúc điều hướng gần tài liệu AWX 24.6.1. Một số nhãn nút/tab thay đổi theo bản phát hành; trọng tâm là *thứ tự thao tác và bằng chứng quyền*, không phải học thuộc vị trí nút.

### 9.1. Chuẩn bị trước khi tạo quyền

Trên một AWX lab được cấp phép quản trị, cần có:

- Danh sách người dùng thật hoặc tài khoản thử nghiệm đã được phê duyệt (ví dụ `dev1`, `ops1`, `audit1`).
- Organization mong muốn (`payments`) và mô tả owner.
- Những resource đã có: project `payments-playbooks`, inventory `payments-staging`, job template `jt-payments-staging-deploy`. Nếu chưa có, tạo chúng theo bài quản lý Project/Inventory/Template tương ứng.
- Danh sách vai trò yêu cầu: team `payments-developers` cần Execute trên staging template, team `payments-operators` cần Execute một template vận hành khác, auditor chỉ đọc.
- Quyền admin đủ để tạo organization/team và cấp role, **không** dùng tài khoản quản trị hệ thống chung cho công việc thường ngày.

### 9.2. Tạo organization

1. Đăng nhập AWX bằng user có quyền tạo organization.
2. Mở **Organizations**, chọn chức năng tạo organization.
3. Nhập `Name: payments` và `Description` mô tả phạm vi, owner.
4. Nếu màn hình có các trường execution environment/instance groups/Galaxy credentials, chỉ chọn các resource đã được đội platform kiểm chứng; những thiết lập này liên quan thực thi, không phải membership.
5. Lưu rồi kiểm tra organization xuất hiện trong danh sách.

AWX có thể tạo organization mặc định khi cài đặt. **Không xóa hoặc dùng làm bãi thử** một organization mặc định đang chứa tài nguyên production. Đổi tên hoặc xóa organization có thể ảnh hưởng project/inventory/role liên quan; cần quy trình thay đổi riêng.

### 9.3. Tạo hoặc xác nhận user

1. Mở **Users**, tìm người dùng theo username/email.
2. Nếu hệ thống quản lý user nội bộ và được phép tạo local account, tạo user với thông tin cần thiết và kiểu user **Normal** khi không có nhu cầu quản trị hệ thống.
3. Nếu tổ chức dùng SSO/LDAP/OIDC/SAML, xác minh danh tính từ IdP theo cơ chế được tích hợp; không tự tạo user trùng hoặc gán password nội bộ làm lệch nguồn danh tính.
4. Kiểm tra user tồn tại trước khi thêm vào team hoặc gán role.

Không cấp **System Administrator** để khắc phục nhanh một lỗi “permission denied” ở resource. Hãy chẩn đoán membership và role cụ thể trước.

### 9.4. Tạo team và thêm thành viên

1. Mở **Teams**, chọn tạo team `payments-developers`.
2. Chọn **Organization: payments**, thêm mô tả.
3. Tạo các team còn lại theo thiết kế, ví dụ `payments-operators` và `payments-auditors`.
4. Trong team, dùng mục **Users/Access** phù hợp phiên bản để thêm `dev1` vào `payments-developers` và `ops1` vào `payments-operators`.
5. Xem lại danh sách: một user được thêm đúng team chưa, người khác có bị thêm nhầm không?

Việc thêm thành viên chỉ tạo quan hệ membership. Người vận hành chưa chắc chạy được job template nếu team chưa được gán quyền thực thi.

### 9.5. Gán quyền cho team trên resource

Trong AWX 24.6.1, quyền trên project, inventory, template và các resource khác có thể được quản lý từ chính resource hoặc từ team thông qua các màn hình **Team Access/Roles/Permissions** tùy phiên bản UI.

Ví dụ:

1. Mở `jt-payments-staging-deploy`.
2. Chọn phần **Team Access**, thêm team `payments-developers`.
3. Chọn role **Execute** cho **đúng job template**.
4. Lưu và xác minh permission hiển thị trên resource.
5. Lặp lại với `payments-operators` trên template vận hành được phép.
6. Cấp `Read`/`Auditor` cho `payments-auditors` theo phạm vi cần thiết, không cấp Execute chỉ để họ xem log.

Cuối cùng, đăng nhập hoặc kiểm tra dưới danh tính `dev1`: **Launch staging** phải được phép, còn quyền thay job template hoặc Launch production (nếu không được cấp) phải bị từ chối. Chỉ nhìn màn hình quản trị chưa đủ để kết luận cấu hình RBAC hiệu lực.

## 10. Quy trình trên Red Hat Ansible Automation Platform 2.6

Với **AAP 2.6**, dùng **Unified UI** hoặc **platform gateway API** làm nguồn quản lý users, teams, organizations. Các lệnh/API AWX được dùng cho AWX community không nên mặc định áp dụng trực tiếp để ghi IAM vào legacy automation controller của AAP 2.6.

### 10.1. Tạo organization và team

1. Đăng nhập AAP với vai trò được phép quản trị.
2. Mở **Access Management → Organizations** và tạo organization `payments` với tên/mô tả/thiết lập phù hợp.
3. Mở **Access Management → Teams**, tạo `payments-developers`, chọn organization `payments`.
4. Tạo thêm `payments-operators`, `payments-auditors` nếu quy trình cần.
5. Kiểm tra team xuất hiện đúng organization, tránh trùng tên với team thuộc tenant khác.

Tùy nền tảng, màn hình organization có thể yêu cầu hoặc cho phép gán execution environment, instance group, Galaxy credentials và giới hạn host. Những thiết lập này ảnh hưởng khả năng thực thi hoặc quota, không đồng nghĩa cấp quyền cho người dùng.

### 10.2. Tạo và thêm user vào organization

1. Mở **Access Management → Users**, tạo user khi nguồn danh tính là local theo chính sách; nếu dùng IdP, làm theo quy trình provision/mapping đã được cấu hình.
2. Mở **Access Management → Organizations → payments → Users**, thêm `dev1` và `ops1` làm **member organization**.
3. Chỉ cấp **organization admin** cho những người thực sự cần quản lý phạm vi organization.
4. Kiểm tra role component được gán (ví dụ Automation Execution), tránh cấp nhầm role ở Automation Decisions.
5. Xác nhận trạng thái membership đã được lưu.

**Điểm đặc thù AAP 2.6:** đưa user vào một team **không tự động** thêm họ vào organization của team. Với thao tác tạo resource trong organization, AAP có thể yêu cầu membership tường minh. Do đó phải kiểm tra cả **organization membership** lẫn **team membership**, không chỉ team list.

### 10.3. Thêm user vào team và cấp quyền resource

1. Mở **Access Management → Teams → payments-developers → Users**, thêm `dev1`.
2. Trong **Teams → Roles**, cấp những resource roles cần thiết trên inventory/project/template; role cấp cho team sẽ được thành viên kế thừa.
3. Hoặc mở **Automation Execution → Templates → jt-payments-staging-deploy → Team Access**, thêm team `payments-developers` rồi cấp **Execute**.
4. Tại **Organizations → payments**, nếu gán **organization-level role** cho team, dùng tab **Teams** của organization theo hướng dẫn AAP 2.6; không giả định chỉ chọn team role trong màn hình team là đủ để gắn team vào một organization.
5. Kiểm tra lại từ người dùng và resource, đặc biệt khi đã gán nhiều role qua team khác nhau.

Trên AAP có nhiều thành phần, nhãn role có thể giống nhau nhưng tác dụng lên **Automation Execution** hoặc **Automation Decisions** khác nhau. Xác minh đúng component context khi chọn role.

**Cảnh báo về đồng bộ:** AAP 2.6 khuyến nghị Unified UI/platform gateway API để thay đổi user/team/organization lan truyền đồng bộ đến các thành phần. Legacy controller API có thể tạo độ trễ đồng bộ và lỗi xác thực tạm thời với Event-Driven Ansible. Tránh chạy tự động hóa IAM đời cũ trên AAP 2.6 mà không đánh giá khả năng tương thích.

## 11. Ma trận quyền cho môi trường staging và production

Một tổ chức có thể yêu cầu hai nhóm kỹ sư dùng chung một repository playbook nhưng khác phạm vi chạy. Ma trận sau là **thiết kế đề xuất**, không phải quyền AWX tự gán:

| Danh tính/team | Job template staging | Job template production | Inventory production | Credential production | Organization administration |
| --- | --- | --- | --- | --- | --- |
| `payments-developers` | Execute | Không | Không | Không | Không |
| `payments-operators` | Execute theo nghiệp vụ | Execute template bảo trì được duyệt | Read khi cần | Không cấp Admin; Use chỉ khi quy trình cần và được duyệt | Không |
| `payments-platform-owners` | Admin trong phạm vi được ủy quyền | Quản trị theo chính sách | Admin theo phạm vi | Admin/Use chỉ cho người được chỉ định | Organization Admin cho số ít |
| `payments-auditors` | Read/khả năng audit | Read/khả năng audit | Read khi cần | Không | Auditor/Read |
| `payments-ci` | Execute template pipeline | Không mặc định | Không | Không mặc định | Không |

Ví dụ quyền production:
- `jt-payments-prod-patch` chạy một playbook patch đã có trong project được review, inventory cố định `payments-production`, credential chọn từ controller và có quy trình phê duyệt.
- Team vận hành được **Execute** template đó, không có **Admin** trên template để thay playbook path hoặc inventory.
- Không bật prompt-on-launch không giới hạn cho extra vars hoặc inventory nếu một user được Execute có thể dùng biến đó để mở rộng hành vi ngoài chính sách.
- Tài khoản pipeline chỉ có quyền gọi job template cụ thể. Không dùng token System Administrator trong CI “cho tiện”.

**Credential Use không đồng nghĩa đọc được giá trị secret.** Controller có thể thực thi job với credential gắn vào template mà không hiển thị password/SSH private key cho người bấm Launch. Tuy vậy, quyền chạy một job được phép có thể tạo ảnh hưởng mạnh lên máy đích. Bảo vệ template và biến cho phép người dùng nhập quan trọng không kém việc mã hóa secret bằng Vault.

## 12. Tự động hóa cấu hình tổ chức bằng collection `awx.awx`: giới hạn cần hiểu

AWX có REST API và collection `awx.awx` hỗ trợ quản lý nhiều đối tượng. Các module như `awx.awx.organization`, `awx.awx.team` và `awx.awx.role` hữu ích để định nghĩa cấu hình **một AWX/controller tương thích** bằng Ansible.

**Không dùng ví dụ dưới đây làm mã quản trị IAM AAP 2.6 mặc định:** collection `awx.awx` chủ yếu dùng controller API đời cũ; trên AAP 2.6 cần ưu tiên Unified UI hoặc platform gateway API theo tài liệu của bản đang chạy. Ngay cả trong AWX, RBAC có API thế hệ mới, vì vậy cần kiểm tra khả năng hỗ trợ của collection và endpoint khi nâng cấp.

Kiểm tra trên máy điều khiển:

```bash
ansible-galaxy collection list awx.awx
ansible-doc awx.awx.organization
ansible-doc awx.awx.team
ansible-doc awx.awx.role

# Nếu thiếu collection trên controller học tập:
ansible-galaxy collection install awx.awx
```

Tài liệu Ansible ghi rõ collection `awx.awx` **không nằm trong ansible-core** và được dự kiến bỏ khỏi gói meta-package `ansible` từ Ansible 14, nhưng vẫn có thể cài thủ công bằng Galaxy khi phù hợp. Phải quản lý phiên bản collection độc lập và đánh giá tương thích với server.

### 12.1. Chuẩn bị một controller lab và identity

Giả sử có hệ thống AWX lab `https://awx-lab.example.test` được cấp quyền; có sẵn user `dev1` và job template `jt-payments-staging-deploy`. Người vận hành có API token **đủ quyền** tạo organization, team và gán vai trò trên các resource thử nghiệm.

Lưu thông tin kết nối/tokens trong secret store hoặc Ansible Vault. Ví dụ bên dưới lấy `awx_lab_token` từ biến đã được cấp an toàn; **không** đưa token thực vào playbook, command line hoặc inventory Git công khai.

### 12.2. Ví dụ tạo organization và team

```yaml
---
- name: Quản trị organization/team của AWX lab tương thích
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    controller_url: https://awx-lab.example.test

  tasks:
    - name: Bảo đảm có organization payments
      awx.awx.organization:
        name: payments
        description: "Payments automation - lab"
        state: present
        controller_host: "{{ controller_url }}"
        controller_oauthtoken: "{{ awx_lab_token }}"
        validate_certs: true
      no_log: true

    - name: Bảo đảm có team payments-developers
      awx.awx.team:
        name: payments-developers
        description: "Staging deploy operators"
        organization: payments
        state: present
        controller_host: "{{ controller_url }}"
        controller_oauthtoken: "{{ awx_lab_token }}"
        validate_certs: true
      no_log: true
```

Đây là mã **minh họa cho AWX lab đã được phép thay đổi**, không phải hướng dẫn tự động chạy trên production. `state: present` mô tả desired state và tránh tạo lặp resource đã có khi plugin/server hoạt động như mong đợi. `validate_certs: true` giữ xác minh TLS; nếu dùng CA nội bộ, controller phải tin cậy CA thay vì tắt certificate validation. `no_log: true` bảo vệ dữ liệu có thể xuất hiện trong log của các task quản trị.

### 12.3. Gán team membership và quyền trên job template

Tài liệu `awx.awx.role` 24.6.1 hỗ trợ `users`, `target_teams`, `teams`, `job_templates` và `lookup_organization`. Tiếp tục với hai task **sau khi user và template đã tồn tại**:

```yaml
- name: Đưa dev1 vào team payments-developers
  awx.awx.role:
    users:
      - dev1
    target_teams:
      - payments-developers
    role: member
    state: present
    controller_host: "{{ controller_url }}"
    controller_oauthtoken: "{{ awx_lab_token }}"
    validate_certs: true
  no_log: true

- name: Cho team chạy job template staging
  awx.awx.role:
    teams:
      - payments-developers
    job_templates:
      - jt-payments-staging-deploy
    lookup_organization: payments
    role: execute
    state: present
    controller_host: "{{ controller_url }}"
    controller_oauthtoken: "{{ awx_lab_token }}"
    validate_certs: true
  no_log: true
```

Những task `awx.awx.role` ở trên là ví dụ API/collection của AWX/controller tương thích. Trong môi trường có tên team trùng giữa các organization, tên đơn có thể không đủ để xác định resource; dùng ID/named URL hoặc cơ chế lookup đúng phiên bản thay cho việc gán nhầm role. **Trước khi chạy thật**, xác minh các trường và API trên phiên bản AWX cụ thể qua `ansible-doc` và canary organization. Đừng giả định chúng phù hợp với platform gateway IAM của AAP 2.6.

**Lưu ý phân quyền:** thêm user vào team không tự thay vai trò tổ chức trong AAP 2.6; đây là một lý do bổ sung để **không** bê nguyên cách gọi AWX legacy vào một platform AAP nhiều thành phần.

## 13. API AWX: đọc cấu hình trước khi thay đổi

AWX cung cấp REST API cho quản lý các resource. Trên các bản AWX có các endpoint RBAC dạng mới, việc gán quyền dùng `role_definitions` và `role_team_assignments`/`role_user_assignments` thay vì luôn đi qua endpoint role legacy.

Các ví dụ **đường dẫn API chỉ đọc** đối với AWX (không áp dụng như API platform gateway của AAP 2.6):

```http
GET /api/v2/organizations/
GET /api/v2/teams/
GET /api/v2/users/
GET /api/v2/job_templates/
GET /api/v2/role_definitions/?content_type__model=jobtemplate
GET /api/v2/role_team_assignments/?object_id=<template_id>&content_type__model=jobtemplate
GET /api/v2/role_user_assignments/?object_id=<template_id>&content_type__model=jobtemplate
```

Trong một số phiên bản AWX có model RBAC mới, gán role cho team dùng body chứa ID team, role definition và object ID. Ví dụ **payload dạng dữ liệu**:

```json
{
  "team": 25,
  "role_definition": 4,
  "object_id": "10"
}
```

Các ID `25`, `4` và `10` chỉ minh họa, **không được gọi nguyên trạng**. Trước khi POST phải tra ID resource/role definition thực và kiểm tra loại resource khớp. API create role assignment có thể khác giữa AWX, Controller legacy và platform gateway. Không thử POST/DELETE trên môi trường thật khi chưa xác minh endpoint và quyền.

Nếu dùng API browser hoặc client cho các lệnh GET, hãy đăng nhập qua TLS đúng chuẩn, dùng OAuth token/service identity phạm vi nhỏ, không in header Authorization ra log và không để token trong shell history. Có thể định kỳ xuất kết quả audit **chỉ gồm metadata không nhạy cảm** để so sánh owner, membership và quyền hiệu lực.

## 14. SSO, LDAP, OIDC và vòng đời danh tính

Khi tổ chức có hàng trăm người dùng, tạo từng local account và chỉnh thành viên thủ công gây lệch quyền. Có thể kết nối nền tảng với nguồn danh tính trung tâm như LDAP, SAML hoặc OIDC theo những cơ chế mà phiên bản AWX/AAP hỗ trợ; sau đó mapping nhóm IdP vào organization/team/roles theo chính sách.

Luồng mong muốn:

```mermaid
flowchart LR
    I["Identity Provider (IdP)"] -->|SSO / group membership| A["AWX hoặc AAP Gateway"]
    A --> O["Organization membership"]
    A --> T["Team membership"]
    T --> R["Resource roles"]
    R --> J["Projects, Inventories, Templates"]
    A --> L["Audit logs / job history"]
```

Điểm cần thiết kế và thử nghiệm:

- **Nguồn sự thật của user:** ai cấp/thu hồi tài khoản? AWX local account hay IdP? Tránh duy trì mật khẩu ở hai nơi không đồng bộ.
- **Mapping nhóm:** group IdP nào cấp member organization, group nào cấp quyền team? Quy tắc cập nhật có thể chạy khi đăng nhập, khi sync hoặc qua tác vụ quản trị.
- **Đổi vai trò và nghỉ việc:** khi xóa user khỏi group IdP, quyền AWX/AAP có bị thu hồi đúng cách không? Token/session hiện có có còn hiệu lực tới lúc hết hạn không?
- **Dùng SSO và tài khoản khẩn cấp:** định nghĩa quyền cấp cứu với kiểm toán, credential rotation và chính sách không dùng tài khoản khẩn cấp cho công việc thường ngày.
- **Quyền trực tiếp:** nếu user có role trực tiếp ngoài team, xóa membership IdP chưa chắc thu hồi được tất cả role. Kiểm tra các grants còn lại.
- **Migration:** khi chuyển sang AAP 2.6, kiểm tra user/team/organization và role assignments đã được đồng bộ về gateway, không cho rằng dữ liệu từ Controller cũ lập tức thống nhất trên mọi thành phần.

Không đặt tên group IdP một cách mơ hồ để tự động cấp `System Administrator` hoặc Organization Admin. Mọi mapping đặc quyền cần owner, quy trình phê duyệt và kiểm thử bằng tài khoản thử nghiệm.

## 15. Onboarding, thay đổi vị trí và offboarding

Một hệ thống RBAC đáng tin cậy không dừng ở thao tác “Add user”. Nó cần quy trình nhất quán cho ba trường hợp.

### 15.1. Onboarding một kỹ sư mới

1. Xác minh yêu cầu từ chủ sở hữu dịch vụ, nhóm làm việc, môi trường được phép và thời hạn quyền.
2. Kiểm tra user trong IdP/AWX/AAP; tạo local user chỉ khi đó là nguồn danh tính được phép.
3. Thêm **organization membership** ở platform khi cần.
4. Thêm user vào team chức năng phù hợp; tránh gán nhiều direct role nếu team đã đáp ứng.
5. Đối chiếu team roles với resource ID cụ thể, không cấp quyền bằng cách đoán tên.
6. Thử bằng user: được xem/chạy resource đã duyệt, bị từ chối các hành động còn lại.
7. Lưu ticket phê duyệt, nhóm quyền và người duyệt để audit.

### 15.2. Chuyển đội hoặc đổi phạm vi nhiệm vụ

1. Xác định team/role cũ và team/role mới trước khi sửa.
2. Thêm quyền mới được phê duyệt theo đúng phạm vi.
3. Thu hồi team membership, quyền trực tiếp và credential access không còn phù hợp.
4. Kiểm tra quyền kế thừa từ các team khác, nhất là Organization Admin và credential Use.
5. Xác nhận người dùng vẫn thực hiện được tác vụ được phép và không còn thao tác được trên scope cũ.

### 15.3. Offboarding hoặc tài khoản bị thu hồi

1. Vô hiệu hóa/thu hồi quyền đăng nhập theo nguồn danh tính trung tâm.
2. Thu hồi OAuth/API tokens hoặc service credentials thuộc user, theo quy trình tổ chức.
3. Gỡ team memberships và role assignments trực tiếp không còn cần thiết; đánh giá cả membership organization.
4. Rà soát job schedules, webhook, pipeline hoặc integration đang dùng token của người đó; chuyển sang service identity được quản lý trước khi thu hồi nếu cần duy trì dịch vụ.
5. Kiểm tra audit/job history và cảnh báo bảo mật theo chính sách lưu giữ.
6. Nếu user từng biết secret dùng chung, đánh giá việc **xoay secret thực** (SSH key, cloud token, Vault password), không coi xóa user khỏi AWX là đủ.

Không nên xóa bừa tài khoản system administrator mặc định của AAP. Tài liệu AAP 2.6 nêu có tài khoản quản trị mặc định phục vụ việc thiết lập/vận hành; thao tác với account này phải theo quy trình hỗ trợ sản phẩm. Bảo vệ và quản trị tài khoản khẩn cấp khác với xóa một user thông thường.

## 16. Kiểm thử hiệu lực RBAC bằng tài khoản thực

Không nên kết luận quyền đã đúng chỉ vì nút **Save** báo thành công. Một ma trận kiểm thử cần có cả **thao tác được phép** lẫn **thao tác phải bị từ chối**:

| Nhân vật | Tình huống kiểm thử | Kỳ vọng |
| --- | --- | --- |
| `dev1` thuộc `payments-developers` | Mở `jt-payments-staging-deploy` và Launch với giá trị được phép. | **Allow**, tạo job trong scope staging; không lộ private key. |
| `dev1` | Sửa inventory `payments-production`. | **Deny**, không có role Admin phù hợp. |
| `dev1` | Launch template production chưa cấp. | **Deny**, không được bypass bằng cách đổi URL/API resource ID. |
| `ops1` thuộc `payments-operators` | Launch template bảo trì production đã duyệt. | **Allow** theo chính sách; cần kiểm tra quyền và approval của workflow. |
| `ops1` | Sửa credential chứa SSH private key production. | **Deny** nếu không được cấp quyền Admin credential. |
| `audit1` thuộc `payments-auditors` | Xem lịch sử job và role assignments thuộc phạm vi audit. | **Allow** theo role Read/Auditor được cấp. |
| `audit1` | Launch deployment hoặc sửa team membership. | **Deny**. |
| User đã chuyển team | Truy cập template thuộc team cũ. | **Deny** nếu không còn direct grant hoặc team khác cấp quyền. |
| User chỉ có team membership nhưng thiếu organization membership (AAP 2.6) | Tạo resource mới trong organization. | Có thể bị **Deny**; bổ sung membership organization nếu quy trình yêu cầu. |

Cách thực hiện có kiểm soát:

1. Dùng tài khoản thử nghiệm riêng hoặc user được chủ sở hữu ủy quyền, không mạo danh user thật.
2. Trên hệ thống lab, dùng một job template **chỉ đọc** hoặc chạy playbook `ansible.builtin.debug`/`ansible.builtin.assert` để kiểm tra quyền Launch mà không sửa hạ tầng.
3. Ghi lại resource ID, user/team, role được gán, thao tác, kết quả HTTP/UI và thời gian.
4. Kiểm tra quyền từ **giao diện người dùng** và, khi được phép, từ **API** bằng tài khoản chỉ đọc.
5. Nếu gặp quyền ngoài dự kiến, truy vết grants trực tiếp, team membership, organization-level roles, SSO group mapping và system-level roles.
6. Lưu kết quả audit đã lọc thông tin nhạy cảm. Không đưa access token, SSH password, kết quả job chứa secret hoặc dữ liệu người dùng không cần thiết vào báo cáo.

Một job có thể báo `failed` vì SSH timeout, role lỗi hoặc inventory không có host, dù RBAC đã cho phép Launch. Ngược lại HTTP 403/không thấy nút Launch có thể do **thiếu quyền**, không phải do playbook lỗi. Cần phân biệt **Authorization** với **kết quả thực thi**.

### Vì sao phải thử quyền bị từ chối?

Chỉ kiểm tra tài khoản operator có thể Launch staging là chưa đủ: nếu user đó đồng thời Launch được production hoặc sửa credential, chính sách phân quyền đã thất bại. Negative test xác nhận việc cô lập phạm vi và giảm khả năng sử dụng nhầm quyền cao hơn.

## 17. Kiểm toán tổ chức và kiểm soát quyền theo chu kỳ

AWX/Automation Controller có lịch sử thao tác và thực thi job; tùy phiên bản còn có audit/activity stream. Tuy nhiên log có ích chỉ khi phân quyền người đọc, bảo toàn và lưu giữ theo chính sách.

Một quy trình rà soát hằng tháng hoặc mỗi chu kỳ thay đổi quyền có thể gồm:

| Nội dung cần rà soát | Câu hỏi kiểm tra | Bằng chứng |
| --- | --- | --- |
| Organization ownership | Mỗi organization có owner đang hoạt động và người thay thế không? | Mô tả organization, danh sách Admin và ticket phê duyệt. |
| Team membership | Thành viên có khớp với nhóm chức năng hiện tại không? | Danh sách team/User, kết quả IdP sync và phê duyệt. |
| Direct roles | User có grant trực tiếp không còn cần thiết không? | Danh sách role assignments trực tiếp và lý do tồn tại. |
| Privileged roles | Có quá nhiều System Administrator hoặc Organization Admin không? | Báo cáo role toàn hệ thống/theo org. |
| Template Execute | User/team chỉ Launch đúng job đã được duyệt không? | Resource-level permissions, RBAC negative tests. |
| Credential access | Ai có quyền Use/Admin với SSH/cloud/Vault credential nhạy cảm? | Credential permissions, rotation log và kết quả review. |
| Service accounts/tokens | Token có owner, mục đích, scope, ngày rà soát/thu hồi không? | Quản lý token, secrets, hệ thống cấp quyền. |
| Thay đổi đội/nghỉ việc | Direct role và quyền team/SSO của người cũ đã được thu hồi chưa? | Ticket offboarding, xác minh quyền hiệu lực. |
| Automation changes | Job nào sửa production, dùng phiên bản project nào, chạy dưới danh tính nào? | Job history, SCM revision, approval/audit logs. |
| Tách môi trường | Có role nào vô tình vượt qua staging/production không? | Ma trận resource roles, inventory/job template settings. |

Quy tắc giảm drift phân quyền: xem cấu hình RBAC như **desired state**; thay đổi quyền theo ticket và quy trình review, theo dõi sai lệch giữa thực tế và ma trận được duyệt. Nếu có cơ chế đồng bộ SSO/LDAP và tự động hóa API, cần xác định nguồn sự thật nào được phép ghi, tránh hai automation cùng sửa một membership theo hướng đối nghịch.

### Bảo vệ dữ liệu kiểm toán

Tài khoản audit có thể nhìn thấy tên host, biến, lệnh, thông tin project hoặc output của job. Dù user không có Execute quyền, job output vẫn có thể chứa dữ liệu cần bảo vệ nếu playbook thiếu `no_log`. Quy trình quản lý secret cần phối hợp Ansible Vault, controller credentials, phân quyền đọc log và chính sách retention.

## 18. Xử lý các lỗi tổ chức và phân quyền thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| User đăng nhập nhưng không thấy organization | Chưa có organization membership hoặc role đọc; SSO mapping chưa cập nhật. | Kiểm tra user, membership, nguồn IdP và role thực tế. |
| User đã vào team nhưng không Launch được job | Team chưa được gán Execute trên đúng template; resource ID/scope sai. | Kiểm tra Team Access của template và team roles. |
| User thuộc team trên AAP 2.6 nhưng không tạo được resource trong org | Thiếu organization membership riêng. | Thêm member organization theo UI/gateway; không chỉ thêm team. |
| User vẫn có quyền sau khi bị xóa khỏi team | Còn direct role hoặc quyền từ team khác/organization/system role. | Kiểm tra toàn bộ effective assignments và thu hồi đúng nguồn. |
| Team không thể được chuyển giữa organization như dự định | Mỗi team chỉ thuộc một organization; thao tác di chuyển có thể bị giới hạn. | Thiết kế team trong org đích rồi chuyển thành viên/quyền có kiểm soát. |
| User có Execute nhưng template vẫn fail | Playbook, credential, inventory, execution environment hoặc kết nối host lỗi. | Phân biệt 403 Authorization với job failed; kiểm tra Job Events. |
| Operator có thể dùng credential mạnh ngoài dự kiến | Credential role, template Admin, prompt-on-launch hoặc workflow không được giới hạn. | Xem role Use/Admin, quyền sửa template và biến đầu vào. |
| Sau nâng AAP, role chưa đồng bộ giữa thành phần | Quản trị IAM qua legacy Controller API, chưa dùng platform gateway. | Sử dụng Unified UI/gateway API theo bản cài đặt, kiểm tra đồng bộ. |
| `awx.awx.role` báo lỗi hoặc role grant không xuất hiện | Collection/API không tương thích phiên bản AWX RBAC mới hoặc AAP gateway. | Đối chiếu docs/module version và dùng API/UI được hỗ trợ; không đoán endpoint. |
| Team hoặc template có tên trùng gây grant nhầm | Lookup chỉ dựa vào tên thay vì organization/resource ID. | Dùng resource ID/named URL hoặc lookup organization được hỗ trợ. |
| Người dùng được gán System Administrator để chữa 403 | Chẩn đoán sai hoặc quy trình cấp quyền không rõ. | Thu hồi quyền rộng, xác định action/resource thiếu role nào. |
| User nghỉ việc vẫn kích hoạt pipeline | CI còn dùng token cá nhân hoặc credential được sao chép. | Chuyển sang service identity, thu hồi token, rà soát lịch chạy và secret rotation. |
| Không thấy menu/quyền giống ảnh hướng dẫn | AWX vs AAP hoặc phiên bản giao diện khác nhau. | Đối chiếu đúng tài liệu sản phẩm và phiên bản; chọn màn hình Access Management/AWX tương ứng. |

**Không dùng quyền admin như biện pháp chữa lỗi tạm thời.** Cách đó có thể khiến demo chạy được nhưng biến một lỗi cấu hình membership nhỏ thành rủi ro bảo mật toàn nền tảng. Hãy xác định đúng resource và role được phép.

## 19. Bài tập thực hành

### Bài 1 — Thiết kế cấu trúc organization và team

Một công ty có hai sản phẩm `payments` và `analytics`. Mỗi sản phẩm có developer, operator và auditor. Hãy vẽ cây organization/team, mô tả owner và quyết định staging/production nên tách theo inventory/template hay organization. Trình bày lý do thay vì mặc định tạo một organization cho mỗi môi trường.

**Kết quả mong đợi:** Cấu trúc có ranh giới trách nhiệm, ít team trùng lặp, resource được định danh và ma trận quyền có thể review.

### Bài 2 — Onboarding tối thiểu trong AWX lab

Trên AWX lab được phép thay đổi, tạo organization `payments`, team `payments-developers` và user `dev1` (hoặc dùng user thử nghiệm có sẵn). Thêm user vào team, gán Execute cho template staging chỉ đọc. Xác minh user có thể Launch template nhưng không có Admin/Execute trên production template.

**Kết quả mong đợi:** Có bằng chứng cả positive và negative permission test. Không sử dụng tài khoản system admin làm danh tính test.

### Bài 3 — Phân biệt membership với role assignment

Bỏ role Execute khỏi team nhưng giữ `dev1` là team member. Quan sát người dùng còn Launch được template không; nếu vẫn được, tìm role trực tiếp hoặc một team khác cấp quyền. Sau đó khôi phục đúng ma trận được duyệt.

**Kết quả mong đợi:** Giải thích được quyền kế thừa, quyền trực tiếp và cách kiểm tra effective permissions.

### Bài 4 — AAP 2.6 và platform gateway

Trên một môi trường AAP 2.6 lab, tạo team `payments-operators` dưới organization `payments`; thêm user vào team. Kiểm tra organization membership riêng cho user. Gán resource role đúng **Automation Execution** component và thử Launch một template được duyệt. Không dùng legacy controller API để tạo user/team trong bài này.

**Kết quả mong đợi:** Phân biệt đúng team membership với organization membership và lựa chọn đúng API/UI IAM của AAP 2.6.

### Bài 5 — Kiểm tra cấp quyền tự động trong AWX community

Nếu AWX lab và collection `awx.awx` tương thích, sử dụng `awx.awx.organization`/`awx.awx.team` với `state: present` trong phần 12. Chạy lại để xem hành vi idempotent; chỉ dùng role assignment sau khi user/resource tồn tại và được phép thay đổi. Kiểm tra tài khoản không được phép không thể mở rộng quyền tự ý.

**Kết quả mong đợi:** Có log không chứa secret, resource tồn tại đúng tên và quyền không bị cấp ngoài ma trận.

### Bài 6 — Offboarding an toàn

Giả sử `ops1` chuyển sang đội khác, từng có quyền Execute template bảo trì và token API gắn với pipeline. Lập checklist thu hồi team/direct roles, chuyển token cá nhân sang service identity, đảm bảo pipeline vẫn hoạt động và xác nhận user không còn quyền production.

**Kết quả mong đợi:** Không chỉ xóa membership mà còn rà soát token, direct roles, các team khác và điều kiện vận hành sau thu hồi.

### Câu hỏi tự đánh giá

1. Organization, team và user khác nhau ở phạm vi trách nhiệm và quan hệ như thế nào?
2. Vì sao Ansible role trong `roles/` khác RBAC role trên job template?
3. User là team member có tự động được Execute tất cả job template trong organization không?
4. Một user bị gỡ khỏi team nhưng còn Execute được template: cần kiểm tra những nguồn cấp quyền nào?
5. Trên AAP 2.6, vì sao dùng legacy controller API để quản lý IAM có thể gây vấn đề?
6. Vì sao một team chỉ nên thuộc một organization, và một user cần organization membership riêng trong một số thao tác AAP 2.6?
7. `Execute` khác `Admin` trên job template ở điểm nào? Tại sao prompt-on-launch có thể thay đổi rủi ro?
8. Credential `Use` có đồng nghĩa người dùng đọc được password/private key không? Vì sao quyền này vẫn nhạy cảm?
9. Negative RBAC test đem lại bằng chứng gì mà chỉ test thao tác được phép không có?
10. Cần thực hiện những bước gì khi một kỹ sư hoặc tài khoản CI không còn được phép truy cập production?

## 20. Tài liệu tham khảo

Các đường dẫn sau giúp đối chiếu chính xác đặc điểm theo **sản phẩm/phiên bản**. Phần quản lý RBAC trên AAP 2.6 nên ưu tiên tài liệu Red Hat cùng phiên bản hơn các ví dụ legacy Controller.

- [AWX Community Documentation — Organizations](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/organizations.html): vai trò của organization, tạo organization và quản lý quyền.
- [AWX Community Documentation — Teams](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/teams.html): team, membership và quyền trên resource.
- [AWX Community Documentation — Users](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/users.html): vòng đời user, các tab organization/team/roles.
- [AWX Community Documentation — RBAC](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/rbac.html): phân biệt RBAC legacy và các endpoint role assignment mới.
- [AWX OpenAPI Reference](https://docs.ansible.com/projects/awx/en/latest/open_api/explorer.html): kiểm tra resource ID, role definitions và endpoint theo API.
- [Red Hat AAP 2.6 — Access management and authentication](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-assembly_gw_managing_access): quản lý organization, team, user và quyền qua platform gateway.
- [Red Hat AAP 2.6 — Manage access to organizations](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-con_controller_access_organizations): membership organization và quyền kế thừa qua team.
- [Red Hat AAP 2.6 — Get started as a platform administrator](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/get_started-assembly_gs_platform_admin): cách dùng Unified UI/gateway khi quản lý IAM.
- [Ansible — `awx.awx.organization`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/organization_module.html): cấu hình organization bằng collection với Controller API tương thích.
- [Ansible — `awx.awx.team`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/team_module.html): tạo team và gán organization.
- [Ansible — `awx.awx.role`](https://docs.ansible.com/projects/ansible/13/collections/awx/awx/role_module.html): gán/thu hồi role AWX/controller theo phiên bản collection.

**Ghi nhớ:** `Organization` xác định phạm vi quản trị logic, `Team` gom người dùng để thừa kế quyền và `User` là danh tính thực hiện hành động; **RBAC resource role** mới quyết định ai được xem, chạy hoặc sửa tài nguyên. Tạo team không tự cấp Execute, xóa team membership không đảm bảo thu hồi mọi direct grants, và AAP 2.6 cần quản trị danh tính qua Unified UI/platform gateway. Một thiết kế tốt phải có ma trận quyền tối thiểu, phép thử Allow/Deny, rà soát định kỳ và quy trình thu hồi quyền có bằng chứng.
