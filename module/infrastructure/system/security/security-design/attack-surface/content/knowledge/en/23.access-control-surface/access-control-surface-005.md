# Resource ownership

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích resource ownership và phân biệt owner với creator, administrator, operator, custodian và data subject.
- Lập inventory tài nguyên gắn với owner nghiệp vụ, owner kỹ thuật, steward, environment, classification và lifecycle.
- Xác định mối quan hệ giữa principal, resource, tenant, project, account và policy.
- Thiết kế quyền của owner theo least privilege, separation of duties và delegation có thời hạn.
- Kiểm soát ownership đối với cloud resource, database, storage, API object, repository, package, domain, certificate và service identity.
- Phát hiện orphan resource, shared ownership, stale owner và resource không còn người chịu trách nhiệm.
- Quản lý tạo mới, chuyển giao, thay đổi owner, thu hồi quyền và decommission có kiểm soát.
- Ngăn lỗi authorization như Broken Object Level Authorization (BOLA/IDOR) khi ứng dụng kiểm tra quyền sở hữu resource.
- Bảo vệ ownership metadata, audit trail và quy trình access review.
- Kiểm thử resource ownership trong phạm vi được phê duyệt bằng principal và fixture riêng.

## 1. Resource ownership là gì?

**Resource ownership (quyền sở hữu tài nguyên)** là mối quan hệ được quản lý giữa một tài nguyên, một chủ thể chịu trách nhiệm và tập quyền được phép thực hiện trên tài nguyên đó. Resource có thể là dữ liệu, cloud resource, API object, repository, package, domain, certificate, secret, service account hoặc một thành phần hạ tầng.

Trong hệ thống kỹ thuật, owner thường là một user, team, service identity hoặc organizational unit được chỉ định để chịu trách nhiệm về mục đích sử dụng, quyền truy cập, vận hành, bảo vệ và vòng đời của resource.

Ownership không chỉ là một trường metadata. Nó cần được liên kết với policy thực thi để trả lời:
- Ai chịu trách nhiệm nghiệp vụ và kỹ thuật?
- Ai có thể đọc, sửa, chia sẻ, chuyển giao hoặc xóa resource?
- Ai phê duyệt quyền truy cập của người khác?
- Ai xử lý cảnh báo và sự cố liên quan?
- Resource thuộc project, tenant, account hoặc environment nào?
- Khi owner rời tổ chức, ai tiếp nhận trách nhiệm?

### 1.1. Ownership không đồng nghĩa với quyền admin

Owner có thể được phép quản lý một số thuộc tính của resource nhưng không nhất thiết có toàn quyền trên nền tảng hoặc account chứa resource. Administrator có thể quản lý nền tảng mà không phải là business owner của dữ liệu. Operator có thể vận hành dịch vụ mà không được đọc nội dung dữ liệu.

Cần tách trách nhiệm và quyền thực tế:
- Business owner quyết định mục đích, mức độ quan trọng và người được phép sử dụng.
- Technical owner chịu trách nhiệm thiết kế, vận hành và xử lý lỗi kỹ thuật.
- Data owner hoặc data steward quản lý phân loại, chất lượng, retention và chia sẻ dữ liệu.
- Platform administrator quản lý nền tảng và policy ở phạm vi được giao.
- Operator thực hiện tác vụ vận hành theo runbook.
- Resource creator là principal tạo resource; creator không mặc nhiên là owner lâu dài.
- Resource custodian lưu trữ hoặc bảo quản resource theo chỉ thị của owner.

### 1.2. Ví dụ

Một bucket chứa báo cáo thanh toán có thể có:
- Business owner: nhóm Finance.
- Technical owner: nhóm Data Platform.
- Data steward: người phụ trách phân loại và retention.
- Runtime identity: workload đọc dữ liệu theo quyền giới hạn.
- Cloud administrator: quản trị account nhưng không dùng quyền đó để đọc dữ liệu nghiệp vụ thường xuyên.

Cách phân vai này giúp người chịu trách nhiệm rõ ràng và hạn chế quyền quá rộng.

## 2. Vì sao resource ownership thuộc access-control attack surface?

Một resource không có owner rõ ràng thường không có người rà soát quyền, xử lý cảnh báo hoặc quyết định khi cần thu hồi. Resource có owner sai hoặc metadata bị thao túng cũng có thể dẫn tới quyền truy cập sai.

Rủi ro thường gặp:
- Resource được tạo bởi nhân viên đã rời tổ chức.
- Owner là tài khoản cá nhân hoặc service account không còn hoạt động.
- Nhóm có quyền quản lý resource nhưng không chịu trách nhiệm dữ liệu.
- Người dùng sửa owner field để chiếm quyền quản lý object.
- API kiểm tra user đăng nhập nhưng không kiểm tra user có quyền trên resource cụ thể.
- Resource được chuyển project hoặc tenant nhưng ACL cũ vẫn còn.
- Shared resource được cấp quyền rộng cho nhiều team.
- Resource không có tag/label owner nên bị bỏ qua khi access review.
- Quyền kế thừa từ folder, project hoặc cloud account vượt nhu cầu.
- Quy trình offboarding thu hồi user nhưng quên token, key, repository và resource đã tạo.

Ownership là dữ liệu đầu vào cho authorization, governance và incident response. Nếu ownership sai, các kiểm soát dựa trên nó cũng có thể sai.

## 3. Các loại resource cần kiểm kê

Resource ownership cần bao phủ cả tài sản dữ liệu và tài sản kỹ thuật.

| Nhóm resource | Ví dụ | Ownership cần xác định |
|---|---|---|
| Application/API | Service, endpoint, API object | Business owner, service owner |
| Cloud compute | VM, function, container, cluster | Workload owner, platform owner |
| Data store | Database, bucket, table, cache | Data owner, custodian |
| Network | VPC/VNet, subnet, firewall, load balancer | Network owner, service consumer |
| Identity | User, group, role, service account | Identity owner, approver |
| Secret/key | API key, certificate, signing key | Secret owner, rotation owner |
| Source code | Repository, branch, package | Code owner, maintainer |
| Domain/DNS | Domain, zone, record | Domain owner, DNS operator |
| Messaging | Queue, topic, event stream | Producer/consumer owner |
| Artifact | Image, package, build output | Publisher, consuming service |
| SaaS | Workspace, integration, application | Business sponsor, technical admin |
| Backup | Snapshot, archive, recovery copy | Data owner, recovery owner |

Inventory cần bao gồm resource đang chạy, resource tạm thời, resource được chia sẻ và bản sao dữ liệu. Chỉ kiểm kê cloud VM hoặc repository chính sẽ bỏ sót các quyền và dữ liệu tồn tại ở những nơi khác.

## 4. Ownership model và vai trò

Một ownership model tốt xác định vai trò, trách nhiệm và quyền phê duyệt cho từng loại resource.

### 4.1. Business owner

Business owner chịu trách nhiệm về mục đích nghiệp vụ, mức độ quan trọng, nhóm người dùng và quyết định chia sẻ. Họ thường phê duyệt ai được sử dụng dữ liệu hoặc dịch vụ, nhưng không nhất thiết trực tiếp vận hành hạ tầng.

### 4.2. Technical owner

Technical owner chịu trách nhiệm thiết kế, cấu hình, availability, patching, backup, monitoring và xử lý lỗi. Technical owner cần hiểu dependency và đường truy cập của resource.

### 4.3. Data owner và data steward

Data owner quyết định mục đích sử dụng và quyền truy cập dữ liệu theo chính sách tổ chức. Data steward duy trì metadata, classification, quality, lineage, retention và quy tắc chia sẻ.

### 4.4. Platform owner

Platform owner quản lý nền tảng dùng chung như cloud account, cluster, database service, identity platform hoặc artifact registry. Họ chịu trách nhiệm guardrail và control plane.

### 4.5. Custodian và operator

Custodian bảo quản dữ liệu hoặc tài sản. Operator thực hiện backup, restore, deployment, patch hoặc vận hành theo quyền được giao. Không mặc nhiên cấp quyền đọc nội dung chỉ vì phải vận hành storage.

### 4.6. Security owner

Security owner tư vấn policy, review rủi ro, theo dõi exception và xác minh control. Vai trò này không thay thế trách nhiệm của business hoặc technical owner.

### 4.7. Một người có thể giữ nhiều vai trò

Trong nhóm nhỏ, một người có thể vừa là business owner vừa là technical owner. Tuy vậy, các quyết định nhạy cảm như tự phê duyệt quyền admin, tự thay đổi audit hoặc tự xóa evidence vẫn cần separation of duties phù hợp.

## 5. Ownership metadata và inventory

Ownership metadata là thông tin mô tả ai chịu trách nhiệm về resource. Metadata cần nhất quán, có nguồn tin cậy và được cập nhật theo lifecycle.

### 5.1. Trường metadata đề xuất

| Trường | Mục đích |
|---|---|
| Resource ID | Định danh ổn định |
| Resource type | Loại tài nguyên |
| Resource name | Tên hiển thị |
| Business owner | Team hoặc role chịu trách nhiệm nghiệp vụ |
| Technical owner | Team hoặc role chịu trách nhiệm kỹ thuật |
| Data steward | Người quản lý metadata dữ liệu |
| Tenant/project | Phạm vi tổ chức |
| Environment | Development, test, staging hoặc production |
| Classification | Mức nhạy cảm |
| Criticality | Mức quan trọng |
| Lifecycle state | Active, temporary, deprecated hoặc retired |
| Created by | Principal tạo resource |
| Created at | Thời điểm tạo |
| Access policy | Policy/ACL/RBAC reference |
| Dependencies | Resource liên quan |
| Review date | Ngày access review gần nhất |
| Expiry/retention | Thời hạn hoặc retention |
| Evidence | Ticket, approval hoặc IaC reference |

### 5.2. Metadata không chứa secret

Inventory có thể ghi secret reference, key identifier hoặc vault path nhưng không ghi secret value. Không đưa private key, token hoặc password vào tag, label, annotation hay ticket.

### 5.3. Nguồn metadata có thẩm quyền

Xác định source of truth cho owner: service catalog, CMDB, resource registry, IaC repository hoặc ownership database. Nếu nhiều nguồn có thể ghi cùng trường, định nghĩa precedence và quy trình reconcile.

### 5.4. Metadata phải có validation

Owner field cần trỏ tới team hoặc identity hợp lệ. Từ chối email cá nhân tùy ý, team không tồn tại hoặc service account đã bị decommission. Với resource production, yêu cầu owner và backup owner.

### 5.5. Ownership freshness

Owner có thể thay đổi khi tái cơ cấu, chuyển dịch vụ hoặc kết thúc dự án. Đặt lịch xác nhận định kỳ và cập nhật metadata khi có thay đổi tổ chức.

## 6. Principal, resource và quan hệ sở hữu

Authorization thường quyết định một principal có thể thực hiện action trên resource trong context cụ thể hay không.

Một quyết định có thể được biểu diễn bằng các thành phần:
- Subject/principal: user, group, service account hoặc workload identity.
- Action: read, write, update, share, approve, transfer hoặc delete.
- Resource: object hoặc tài sản được truy cập.
- Relationship: owner, member, editor, viewer, custodian hoặc delegate.
- Context: tenant, project, environment, device, risk và thời gian.
- Policy: rule cho phép hoặc từ chối hành động.

### 6.1. Ownership relationship

Không chỉ lưu owner ID trên resource; cần xác định relationship có ý nghĩa gì và policy sử dụng relationship đó như thế nào. Ví dụ, owner có thể quản lý collaborator nhưng không được tự cấp quyền đọc dữ liệu nhạy cảm nếu policy yêu cầu data owner phê duyệt.

### 6.2. Stable identity

Dùng immutable ID hoặc principal identifier ổn định thay vì display name hoặc email có thể thay đổi. Khi user đổi tên hoặc email, relationship không được trỏ nhầm sang người khác.

### 6.3. Deleted identity

Nếu principal bị xóa hoặc vô hiệu hóa, resource không được tự động trở nên public hoặc mất kiểm soát. Cần chuyển ownership sang team/role được phê duyệt.

### 6.4. Group ownership

Team/group thường phù hợp hơn user cá nhân cho resource dài hạn. Tuy nhiên, membership group phải được rà soát và có owner của chính group.

## 7. Ownership và access-control model

Ownership có thể được triển khai bằng nhiều mô hình. Không mô hình nào tự động giải quyết mọi trường hợp.

### 7.1. ACL (Access Control List)

ACL liệt kê principal và quyền trên từng resource. ACL linh hoạt nhưng có thể phát triển phức tạp, chứa entry cũ hoặc tạo quyền trùng lặp.

### 7.2. RBAC (Role-Based Access Control)

RBAC gán role cho user/group và role được gắn quyền. Ví dụ resource-owner, editor, viewer hoặc auditor. Cần giới hạn scope role theo project, tenant hoặc resource.

### 7.3. ABAC (Attribute-Based Access Control)

ABAC quyết định dựa trên thuộc tính của subject, resource và context. Ví dụ chỉ cho phép team sở hữu project truy cập resource có classification phù hợp trong environment được phép.

### 7.4. ReBAC (Relationship-Based Access Control)

ReBAC dựa trên quan hệ giữa principal và resource, chẳng hạn owner, member, parent, delegate hoặc collaborator. Mô hình này hữu ích cho cấu trúc folder, organization, project và tài liệu chia sẻ.

### 7.5. Hybrid model

Một hệ thống có thể dùng RBAC cho vai trò nền tảng, ReBAC cho quan hệ ownership và ABAC cho điều kiện context. Cần xác định thứ tự deny/allow và tránh policy mâu thuẫn.

## 8. Quyền của owner và least privilege

Owner cần đủ quyền để thực hiện trách nhiệm nhưng không nên có mọi quyền trên hệ thống chứa resource.

Một ma trận quyền tham khảo:

| Hành động | Owner | Editor | Viewer | Custodian |
|---|---:|---:|---:|---:|
| Xem metadata | Có | Có | Có | Có |
| Đọc nội dung | Theo policy | Theo grant | Theo grant | Khi cần |
| Sửa nội dung | Theo policy | Có | Không | Không |
| Quản lý collaborator | Có giới hạn | Không mặc định | Không | Không |
| Chuyển ownership | Có approval | Không | Không | Không |
| Xóa resource | Có approval | Không mặc định | Không | Theo runbook |
| Sửa audit policy | Không mặc định | Không | Không | Không |
| Quản trị platform | Không mặc định | Không | Không | Không |

Ma trận là ví dụ. Quyền thực tế phụ thuộc classification, loại resource và policy của tổ chức.

### 8.1. Owner không mặc nhiên được đọc mọi dữ liệu

Một owner kỹ thuật có thể quản lý lifecycle mà không được đọc nội dung dữ liệu cá nhân hoặc bí mật nghiệp vụ. Tách metadata administration khỏi data access.

### 8.2. Quyền quản lý collaborator

Nếu owner được phép mời người khác, giới hạn role có thể cấp, domain được mời và thời hạn grant. Với dữ liệu nhạy cảm, yêu cầu approval riêng.

### 8.3. Quyền xóa và chuyển giao

Delete và transfer có thể làm mất dữ liệu hoặc thay đổi trách nhiệm. Yêu cầu confirmation, approval, retention check và audit.

## 9. Delegation và temporary ownership

Delegation cho phép một principal thay mặt owner thực hiện một số hành động trong thời gian hoặc phạm vi cụ thể.

### 9.1. Delegation scope

Ghi rõ resource, action, tenant, thời hạn và điều kiện. Tránh delegate toàn bộ quyền admin nếu chỉ cần vận hành một tác vụ.

### 9.2. Delegation không chuyển trách nhiệm vô hạn

Owner vẫn chịu trách nhiệm về việc chọn delegate và rà soát grant theo policy. Delegate cần biết giới hạn quyền và cách kết thúc nhiệm vụ.

### 9.3. Temporary ownership

Có thể dùng temporary owner khi owner nghỉ phép hoặc chuyển dự án. Phải có start/end time, approver, audit và cơ chế tự thu hồi.

### 9.4. Break-glass

Quyền khẩn cấp cần justification, MFA, approval hoặc hậu kiểm, thời hạn ngắn và audit độc lập. Không biến break-glass thành đường vận hành thường xuyên.

### 9.5. Delegation chain

Giới hạn delegate có thể tiếp tục cấp quyền cho người khác. Nếu không kiểm soát, quyền có thể lan rộng qua nhiều cấp và khó thu hồi.

## 10. Ownership lifecycle

Ownership cần được quản lý xuyên suốt từ lúc tạo tới khi resource bị retire.

~~~mermaid
flowchart TD
    A[Request resource] --> B[Assign accountable owner]
    B --> C[Provision with metadata and policy]
    C --> D[Operate and review access]
    D --> E{Ownership change?}
    E -- No --> D
    E -- Yes --> F[Approve transfer]
    F --> G[Reconcile access and dependencies]
    G --> D
    D --> H[Retire resource]
    H --> I[Archive or delete under retention policy]
    I --> J[Revoke identities and close inventory]
~~~

### 10.1. Create

Resource request cần purpose, owner, classification, environment, data source và retention. Provisioning chỉ thành công khi metadata bắt buộc và policy được gắn.

### 10.2. Assign

Chỉ định business owner và technical owner. Resource quan trọng cần backup owner hoặc team chịu trách nhiệm thay thế.

### 10.3. Operate

Theo dõi access, dependency, cost, patching, backup và alert. Owner cần biết cách nhận thông báo và xử lý sự cố.

### 10.4. Review

Rà soát quyền, owner, collaborator, service identity và exception theo lịch hoặc sự kiện.

### 10.5. Transfer

Chuyển ownership phải có approval, xác nhận người nhận và reconcile quyền, secret, automation, billing và dependency.

### 10.6. Retire

Decommission cần xác định retention, legal hold, backup, downstream consumer và quyền còn lại. Thu hồi identity và cập nhật inventory.

## 11. Orphan resource và stale ownership

**Orphan resource** là tài nguyên không còn owner có trách nhiệm hoặc không còn liên kết với project/service đang hoạt động. **Stale ownership** xảy ra khi owner metadata không còn đúng.

Ví dụ:
- Bucket được tạo bởi contractor đã rời tổ chức.
- DNS record trỏ tới service đã decommission.
- Service account thuộc project cũ.
- Snapshot không có owner hoặc retention.
- Repository không có maintainer đang hoạt động.
- Cloud resource có tag owner là email cá nhân không còn tồn tại.

### 11.1. Tín hiệu phát hiện

- Owner identity không còn active.
- Team/group đã bị xóa hoặc đổi tên.
- Resource không có activity nhưng vẫn có quyền truy cập.
- Không có ticket hoặc service catalog entry.
- Resource không được quản lý bởi IaC.
- Resource có tag/label thiếu hoặc sai.
- Certificate, key hoặc token không có rotation owner.
- Cost hoặc network traffic tiếp tục phát sinh sau decommission.

### 11.2. Không tự động xóa ngay

Orphan resource có thể vẫn phục vụ hệ thống quan trọng hoặc là evidence. Trước khi xóa:
1. Xác minh resource ID, dependency và data classification.
2. Tìm owner qua service catalog, audit và deployment metadata.
3. Liên hệ team có trách nhiệm theo quy trình.
4. Kiểm tra backup, retention và legal hold.
5. Chuyển ownership hoặc decommission có approval.
6. Lưu evidence và cập nhật inventory.

### 11.3. Quarantine

Khi không xác định owner và resource có rủi ro, có thể hạn chế quyền hoặc network theo quy trình incident/change management. Không thay đổi resource đang phục vụ production chỉ dựa trên tag thiếu.

## 12. Ownership trong cloud account và project

Cloud resource có thể thuộc account, subscription, project, folder hoặc organization. Ownership cần phản ánh cả phạm vi quản lý nền tảng và trách nhiệm workload.

### 12.1. Account ownership

Mỗi cloud account/subscription cần business sponsor, platform owner, security contact và billing owner. Tránh account không có owner hoặc chỉ gắn với tài khoản cá nhân.

### 12.2. Resource tags và labels

Tag/label có thể lưu owner team, service, environment, cost center, data classification và expiry. Tag hỗ trợ inventory và automation nhưng không phải bằng chứng authorization nếu người dùng có thể tự sửa.

### 12.3. IAM boundary

Tách quyền quản lý account, project, resource group và workload. Owner của một workload không cần quyền quản trị organization hoặc billing toàn cục.

### 12.4. Cross-account resource

Khi resource được chia sẻ qua account, xác định provider owner, consumer owner, permission, data flow và thời hạn. Review trust policy và resource policy ở cả hai phía.

### 12.5. Resource hierarchy

Quyền có thể kế thừa từ organization, folder, project hoặc resource group. Kiểm tra effective permission thay vì chỉ xem ACL trực tiếp trên resource.

## 13. Ownership trong database và data store

Data store thường chứa dữ liệu nhạy cảm và có nhiều lớp quyền: platform, database, schema, table, row và object.

### 13.1. Data owner và database administrator

Data owner quyết định mục đích và nhóm được truy cập. Database administrator vận hành engine, backup và performance. DBA không mặc nhiên có business need để đọc mọi dữ liệu.

### 13.2. Schema và table ownership

Đặt owner cho schema, table, view và stored procedure. Review quyền ALTER, DROP, GRANT và ownership transfer. Tránh object được sở hữu bởi user cá nhân không còn active.

### 13.3. Row-level ownership

Trong multi-tenant system, row có thể thuộc tenant hoặc account. Server phải xác minh relationship từ authenticated principal; không tin owner_id do client gửi.

### 13.4. Backup và replica

Snapshot, export, replica và warehouse copy cũng cần owner, classification, retention và access policy. Resource gốc có owner không tự động bảo vệ mọi bản sao.

### 13.5. Data lineage

Ghi nguồn dữ liệu, consumer, transformation và destination. Khi ownership hoặc classification thay đổi, xác định các bản sao downstream cần cập nhật.

## 14. Ownership trong object storage và file resource

Object storage và file share có thể hỗ trợ ACL, bucket policy, folder permission, signed URL hoặc share link.

Cần kiểm tra:
- Bucket/container owner và data owner.
- Object-level ACL nếu nền tảng hỗ trợ.
- Public access và anonymous read.
- Cross-account policy.
- Presigned URL và expiry.
- Shared folder và inherited permission.
- Versioning, retention và legal hold.
- Backup/replication target.
- File upload và temporary object.
- Object tag và classification.

### 14.1. Owner metadata không tự cấp quyền

Một trường metadata owner_id do client ghi không được dùng trực tiếp để cho phép đọc/ghi. Server phải xác minh resource relationship từ nguồn tin cậy.

### 14.2. Share link

Share link có thể tạo quyền truy cập ngoài membership. Ghi owner, scope, expiry, recipient và audit. Hạn chế link public cho dữ liệu nhạy cảm.

### 14.3. Temporary upload

File tạm cần owner của upload session, TTL và cleanup. Kiểm tra object không bị chuyển sang public hoặc bucket dùng chung do policy mặc định.

## 15. Ownership trong API và ứng dụng

API thường thao tác trên resource ID do client gửi. Đây là nơi ownership check cần được thực thi ở mỗi request.

### 15.1. BOLA/IDOR

Broken Object Level Authorization xảy ra khi ứng dụng xác thực user nhưng không xác minh user có quyền trên object cụ thể. Attacker có thể thay ID trong URL/body để truy cập object của người khác.

### 15.2. Server-side ownership check

Mỗi thao tác read/update/delete/share cần:
- Xác thực principal.
- Tải resource từ data store đáng tin cậy.
- Xác định tenant/project/owner relationship từ server-side record.
- Đánh giá action theo policy.
- Từ chối mặc định khi relationship không tồn tại hoặc không rõ.
- Ghi audit cho hành động nhạy cảm.

### 15.3. Không tin owner_id từ client

Client có thể gửi owner_id, tenant_id, project_id hoặc role. Các giá trị này chỉ là input; server phải đối chiếu với identity và authorization context đã xác minh.

### 15.4. Create operation

Khi tạo resource, server nên gán owner/tenant từ principal hoặc workflow đã được xác thực. Không cho client tạo object thuộc tenant khác chỉ bằng cách truyền owner ID.

### 15.5. Transfer operation

Ownership transfer là action riêng, cần policy, approval và audit. Không cho phép cập nhật trực tiếp owner field qua endpoint update thông thường.

### 15.6. Nested resource

Nếu resource nằm trong project/folder/organization, kiểm tra quyền trên cả parent relationship và child. Tránh ID hợp lệ nhưng parent không thuộc tenant của caller.

## 16. Ownership trong repository, package và artifact

Source repository, package và artifact cần owner để xử lý vulnerability, secret, release và deprecation.

### 16.1. Repository owner

Gắn team owner, backup maintainer, CODEOWNERS và escalation contact. Quyền admin repository cần giới hạn và rà soát.

### 16.2. Package namespace

Package có thể được publish bởi bot hoặc service account. Xác định owner của namespace, publisher identity, consumer và quy trình transfer/deprecate.

### 16.3. Artifact provenance

Lưu source commit, builder identity, artifact digest và release owner. Không chỉ dựa vào tên file hoặc tag mutable để xác định nguồn.

### 16.4. Repository transfer

Khi chuyển repository giữa organization, kiểm tra collaborator, deploy key, webhook, app installation, package, secrets, CI environment và release permission.

### 16.5. Orphan package

Package không có maintainer có thể tiếp tục được consumer dùng. Gắn owner mới, cảnh báo consumer và có kế hoạch patch hoặc deprecate.

## 17. Ownership của service identity và automation

Service account, API token, workload identity và bot thường tồn tại lâu hơn người tạo ra chúng.

Cần xác định:
- Business purpose.
- Technical owner và backup owner.
- Runtime consumer.
- Resource scope.
- Credential source và rotation owner.
- Expiry hoặc review date.
- Permission và trust relationship.
- Monitoring và incident contact.
- Decommission dependency.

### 17.1. Không dùng user cá nhân làm owner duy nhất

Automation cần team owner và service identity chuyên biệt. Khi nhân viên rời tổ chức, pipeline không được mất khả năng vận hành hoặc giữ credential cá nhân không kiểm soát.

### 17.2. Service identity ownership

Owner chịu trách nhiệm phê duyệt scope và rotation. Không phải owner nào cũng được xem secret value; quyền đọc secret cần tách riêng.

### 17.3. Token và key

Gắn key với workload và resource cụ thể. Theo dõi last-used, expiry, scope và owner. Thu hồi token không còn consumer hoặc không xác định owner.

### 17.4. Automation transfer

Khi chuyển service, cập nhật identity, secret, webhook, schedule, runner và alert destination. Xác minh consumer đã dùng identity mới trước khi revoke identity cũ.

## 18. Ownership của domain, DNS và certificate

Domain, DNS zone, record và certificate có thể ảnh hưởng trực tiếp tới routing, trust và khả năng giả mạo dịch vụ.

### 18.1. Domain ownership

Ghi legal/organizational owner, registrar account owner, renewal contact và technical DNS owner. Dùng account tổ chức và MFA; không để domain quan trọng thuộc email cá nhân.

### 18.2. DNS ownership

Mỗi zone và record quan trọng cần owner, purpose, target service và expiry. Xóa record cũ theo quy trình để giảm dangling DNS và subdomain takeover risk.

### 18.3. Certificate ownership

Gắn certificate với service owner, issuer, SAN, expiry, renewal automation và private key custodian. Private key cần quyền truy cập riêng và audit.

### 18.4. Transfer và decommission

Khi chuyển domain hoặc service, kiểm tra DNS, certificate, CAA, validation record, renewal job, secret và dependency. Không bỏ domain hết hạn khi còn consumer hoặc identity link.

## 19. Ownership trong message broker và integration

Queue, topic, event stream, webhook và integration có thể chứa dữ liệu nhạy cảm hoặc kích hoạt hành động downstream.

Cần xác định:
- Producer owner và consumer owner.
- Data classification và schema owner.
- Topic/queue permission.
- Retention và replay policy.
- Dead-letter queue owner.
- Encryption và key owner.
- Webhook endpoint owner.
- Retry, delivery và incident contact.
- Decommission dependency.

### 19.1. Producer và consumer

Producer chịu trách nhiệm nội dung và schema event; consumer chịu trách nhiệm xử lý và quyền truy cập. Platform owner quản lý broker nhưng không thay thế owner dữ liệu.

### 19.2. Shared topic

Shared topic cần contract, owner, tenant boundary, ACL và quota. Không để consumer mới tự động nhận toàn bộ event chỉ vì có quyền kết nối broker.

### 19.3. Webhook ownership

Webhook cần owner của cả sender và receiver, endpoint verification, signing secret, expiry và quy trình rotation. Endpoint không còn owner phải được rà soát và thu hồi.

## 20. Shared resource và ownership chung

Shared resource phục vụ nhiều team, service hoặc tenant. Ownership cần chỉ rõ một accountable owner và các consumer.

### 20.1. Single accountable owner

Một resource có thể có nhiều stakeholder nhưng cần một role/team chịu trách nhiệm cuối cùng. Tránh tình trạng “mọi người cùng sở hữu” nhưng không ai xử lý.

### 20.2. Consumer agreement

Ghi consumer, use case, data scope, quota, permission và SLA. Consumer chỉ được nhận quyền cần thiết cho integration.

### 20.3. Change coordination

Thay đổi schema, policy, endpoint hoặc retention cần thông báo consumer. Có compatibility window và owner xử lý breaking change.

### 20.4. Shared administrator

Quyền quản trị shared platform cần tách khỏi quyền đọc dữ liệu tenant. Dùng just-in-time access và audit cho tác vụ hỗ trợ.

### 20.5. Cost và quota owner

Xác định ai chịu trách nhiệm chi phí, quota và capacity. Resource không có cost owner có thể tồn tại lâu và gây lãng phí hoặc mở rộng attack surface.

## 21. Multi-tenant ownership và tenant isolation

Trong hệ thống multi-tenant, resource thuộc tenant, organization, workspace hoặc customer account. Tenant ownership phải được xác định từ identity và server-side relationship.

### 21.1. Tenant context

Lấy tenant từ authenticated session, token claim đã xác minh hoặc mapping server-side. Không tin tenant ID từ query/body nếu chưa được kiểm tra.

### 21.2. Data isolation

Mỗi truy vấn cần áp dụng tenant boundary. Có thể dùng database row-level security, schema/database riêng, partition hoặc service-level authorization tùy kiến trúc.

### 21.3. Cross-tenant sharing

Chia sẻ giữa tenant là hành động riêng, có approval, scope, recipient, expiry và audit. Không cho owner một tenant tự thêm principal thuộc tenant khác nếu policy cấm.

### 21.4. Tenant migration

Khi chuyển resource sang tenant mới, reconcile ACL, encryption key, backup, audit, billing và downstream integration. Xác minh resource không còn accessible qua tenant cũ ngoài retention policy.

### 21.5. Tenant deletion

Xóa tenant cần xử lý resource con, shared resource, backup, legal hold, token, webhook và domain. Không chỉ xóa record tenant chính.

## 22. Ownership transfer và change of control

Transfer là thay đổi quan trọng vì nó có thể chuyển quyền quản lý, dữ liệu, billing và trách nhiệm sự cố.

### 22.1. Điều kiện trước transfer

- Xác định resource ID và loại resource.
- Xác minh current owner và quyền yêu cầu.
- Xác minh receiving owner/team.
- Kiểm tra classification và policy.
- Xác định dependency và consumer.
- Kiểm tra retention/legal hold.
- Lập danh sách ACL, role, secret và automation liên quan.
- Có approval theo mức độ nhạy cảm.

### 22.2. Thực hiện transfer

Dùng workflow có audit. Cập nhật owner metadata, policy, billing, alert và service catalog theo thứ tự được thiết kế. Tránh trạng thái tạm thời resource không có owner hoặc có hai owner admin không cần thiết.

### 22.3. Reconcile access

Sau transfer:
- Thu hồi quyền cũ không còn cần.
- Cấp quyền cho team nhận theo least privilege.
- Cập nhật service account và deployment.
- Xác minh data access và network path.
- Kiểm tra backup và recovery owner.
- Xác minh audit ghi actor và thời điểm.

### 22.4. Transfer thất bại

Có quy trình rollback hoặc trạng thái pending có owner. Không để transfer một phần mà metadata và permission không nhất quán.

## 23. Decommission và quyền còn sót

Khi resource không còn sử dụng, ownership lifecycle phải kết thúc an toàn.

### 23.1. Pre-decommission review

Xác minh:
- Consumer và dependency.
- Data retention và legal hold.
- Backup, replica và archive.
- DNS, certificate và endpoint.
- Service account, token, key và webhook.
- Billing và license.
- Monitoring và alert.
- Resource owner và approver.

### 23.2. Revoke access

Thu hồi ACL, role, share link, API key, deploy key, service identity và cross-account trust không còn cần. Kiểm tra quyền inherited hoặc policy ở parent.

### 23.3. Data disposition

Archive, delete hoặc anonymize theo policy. Xác minh bản sao và backup được xử lý đúng retention; không xóa evidence đang cần cho incident hoặc legal hold.

### 23.4. Close inventory

Đánh dấu retired/decommissioned, lưu ngày, approver, evidence và dependency closure. Không tái sử dụng resource name hoặc identifier theo cách gây nhầm lẫn với resource cũ.

## 24. Ownership metadata integrity

Metadata owner có thể bị sửa bởi API, IaC, console hoặc automation. Nếu authorization tin metadata không được bảo vệ, attacker có thể chiếm ownership.

### 24.1. Chỉ server-side hoặc control plane được phép cập nhật

Không cho client tự đặt owner field trong request thông thường. Tạo resource thì server gán owner từ principal đã xác thực hoặc provisioning workflow.

### 24.2. Protect owner field

Dùng policy riêng cho update owner, transfer và reassignment. Yêu cầu approval, re-authentication hoặc dual control với resource nhạy cảm.

### 24.3. Immutable audit

Ghi old owner, new owner, actor, reason, approval, timestamp và source. Audit cần được bảo vệ khỏi người thực hiện transfer.

### 24.4. Metadata drift

Đối chiếu owner tag/label với service catalog và identity directory. Cảnh báo owner không tồn tại hoặc thay đổi ngoài workflow.

### 24.5. Conflicting source

Nếu tag nói team A nhưng CMDB nói team B, không tự chọn giá trị có vẻ hợp lý. Đánh dấu conflict, tìm source of truth và yêu cầu owner có thẩm quyền xác nhận.

## 25. Access review và recertification

Access review xác minh principal còn cần quyền và owner còn chịu trách nhiệm.

### 25.1. Review theo lịch

Tần suất phụ thuộc classification, criticality, regulation và threat model. Resource production, dữ liệu nhạy cảm, admin role và shared platform cần review thường xuyên hơn.

### 25.2. Review theo sự kiện

Rà soát khi:
- Nhân viên rời tổ chức hoặc đổi team.
- Contractor kết thúc hợp đồng.
- Resource chuyển owner/project/tenant.
- Service account rotate hoặc decommission.
- Resource chuyển public/private.
- Có incident hoặc access anomaly.
- Thay đổi classification hoặc data purpose.

### 25.3. Review nội dung

Owner xác nhận business need, principal, role, scope, expiry, last-used, delegation và inherited permission. Không chỉ gửi danh sách rồi tự động giữ toàn bộ quyền.

### 25.4. Remediation

Thu hồi quyền dư, thay owner stale, cập nhật metadata, xử lý orphan resource và ghi evidence. Với quyền production quan trọng, xác minh sau remediation.

### 25.5. Reviewer independence

Người yêu cầu quyền không nên tự phê duyệt quyền của mình khi policy yêu cầu independent approval. Tách reviewer và resource owner theo mức rủi ro.

## 26. Monitoring và audit ownership

Ownership event có thể là tín hiệu quan trọng của privilege escalation hoặc thay đổi trách nhiệm.

### 26.1. Sự kiện cần ghi nhận

- Resource create/delete/transfer.
- Owner hoặc backup owner change.
- Team/group membership change.
- ACL, role và policy update.
- Delegate grant/revoke.
- Resource share/public exposure.
- Cross-account hoặc cross-tenant grant.
- Secret/key/certificate ownership change.
- Service identity create/disable/rotate.
- Resource tag/label change.
- Access review decision.
- Decommission và restore.

### 26.2. Tín hiệu bất thường

- User tự gán mình làm owner.
- Owner chuyển sang email cá nhân hoặc identity lạ.
- Resource production mất owner.
- Owner change không có approval.
- ACL rộng hơn sau transfer.
- Resource được chia sẻ cross-tenant ngoài policy.
- Orphan resource có network/public exposure.
- Service account không owner nhưng vẫn hoạt động.
- Audit log bị tắt hoặc retention giảm.
- Resource được tạo hàng loạt bởi principal không thường lệ.

### 26.3. Log an toàn

Ghi resource ID, old/new owner identifier, actor, action, approval reference và timestamp. Không ghi secret value hoặc nội dung dữ liệu không cần thiết.

### 26.4. Correlation

Liên kết event với ticket, deployment, identity event và cloud audit. Dùng stable resource ID để truy vết xuyên hệ thống.

## 27. Risk prioritization cho resource ownership

Không phải mọi resource thiếu metadata có cùng mức rủi ro. Ưu tiên dựa trên tác động và khả năng bị lạm dụng.

Một cách chấm điểm định tính:

| Yếu tố | Rủi ro cao khi |
|---|---|
| Data sensitivity | Chứa dữ liệu cá nhân, tài chính hoặc bí mật |
| Privilege | Owner có quyền admin hoặc transfer |
| Exposure | Public hoặc cross-tenant |
| Criticality | Phục vụ production hoặc recovery |
| Orphan state | Không có owner active |
| Dependency | Nhiều service hoặc consumer phụ thuộc |
| Credential | Có key/token dài hạn |
| Audit | Không ghi ownership/access change |
| Lifecycle | Không có expiry hoặc decommission |
| Inheritance | Quyền kế thừa rộng và khó nhìn thấy |

Ưu tiên xử lý resource production có dữ liệu nhạy cảm, quyền admin, public exposure hoặc owner không còn active. Ghi rationale và evidence để tránh remediation tùy tiện.

## 28. Quy trình kiểm thử resource ownership có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi application, tenant/project, resource type, resource ID, principal test, action được phép và môi trường. Không kiểm tra tài nguyên của khách hàng hoặc team khác ngoài scope.

### Bước 2: Thu thập inventory read-only

Lấy owner metadata, resource hierarchy, ACL, role, group membership, lifecycle và dependency. Không xuất nội dung dữ liệu hoặc secret nếu không cần.

### Bước 3: Xác minh identity

Dùng principal test được cấp riêng. Xác nhận stable ID, tenant context, group membership và trạng thái active.

### Bước 4: Kiểm tra positive authorization

Principal owner được thực hiện đúng action được policy cho phép. Ghi lại action, resource, role và evidence.

### Bước 5: Kiểm tra negative authorization

Principal khác tenant hoặc không có relationship không được đọc/sửa resource. Dùng fixture A/B trong môi trường test; không thử bằng cách truy cập dữ liệu thật của người khác.

### Bước 6: Kiểm tra owner field integrity

Xác minh client không thể tự sửa owner_id qua update thông thường. Transfer phải dùng workflow riêng có approval và audit.

### Bước 7: Kiểm tra delegation

Xác minh delegate chỉ có action/scope/thời hạn được cấp và không thể mở rộng delegation ngoài policy.

### Bước 8: Kiểm tra lifecycle

Dùng resource fixture để thử transfer, owner inactive và decommission flow. Không xóa resource production để kiểm tra.

### Bước 9: Kiểm tra inherited permission

Đánh giá quyền từ organization, folder, project, bucket hoặc group. Xác minh effective permission và deny behavior.

### Bước 10: Kiểm tra audit

Tạo event test được phê duyệt để xác minh old/new owner, actor, reason và approval reference được ghi.

### Bước 11: Ghi bằng chứng

Ghi resource ID giả lập, principal test, policy version, kết quả và thời điểm. Mask dữ liệu nhạy cảm.

## 29. Ví dụ lệnh kiểm tra read-only

Các lệnh sau minh họa kiểm tra metadata hoặc quyền trong môi trường được phê duyệt. Tên resource và cú pháp cần thay bằng giá trị hợp lệ trong lab; không đọc secret hoặc thay đổi quyền production.

Xem metadata Kubernetes resource theo namespace:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o wide
~~~

Xem label và annotation để kiểm tra owner metadata:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o jsonpath='{.metadata.labels}'
~~~

Kiểm tra principal hiện tại có thể đọc resource loại Pod trong namespace:

~~~bash
kubectl auth can-i get pods -n NAMESPACE
~~~

Kiểm tra quyền update một resource trong namespace:

~~~bash
kubectl auth can-i update deployments -n NAMESPACE
~~~

Lệnh can-i kiểm tra quyền của credential hiện tại; nó không chứng minh mọi policy ở application layer đều đúng.

Xem trạng thái Git của repository inventory:

~~~bash
git status --short --branch
~~~

Với cloud provider, dùng API/CLI ở chế độ read-only để lấy resource ID, tag/label, account, policy và owner metadata. Tránh lệnh grant/revoke, transfer, delete hoặc resource mutation trong bước inventory.

## 30. Ví dụ thực tế: chuyển ownership của dữ liệu báo cáo

Một nhóm Analytics quản lý bucket chứa báo cáo vận hành. Nhóm cũ giải thể và resource cần chuyển cho Data Platform. Bucket có dữ liệu confidential, lifecycle rule, backup, service account và nhiều consumer.

Quy trình:

1. **Inventory:** xác định bucket ID, region, classification, owner hiện tại, consumer, ACL, policy và backup.
2. **Current owner:** xác minh nhóm cũ và approver có thẩm quyền.
3. **Receiving owner:** xác nhận Data Platform có trách nhiệm vận hành và backup owner.
4. **Data approval:** business data owner xác nhận mục đích và nhóm được đọc.
5. **Access map:** liệt kê user, service account, cross-account grant, signed URL và inherited policy.
6. **Transfer plan:** xác định metadata, IAM, alert, billing, encryption key và runbook cần đổi.
7. **Approval:** ghi ticket và phê duyệt cho transfer.
8. **Transfer:** cập nhật ownership metadata và policy theo workflow.
9. **Reconcile:** thu hồi quyền cũ không còn cần; cấp quyền tối thiểu cho consumer đã xác minh.
10. **Verify:** test principal hợp lệ đọc được; principal fixture ngoài scope bị từ chối.
11. **Continuity:** xác minh backup, lifecycle, monitoring và incident contact.
12. **Close:** cập nhật service catalog, access review date và evidence.

Kết quả mong muốn là trách nhiệm được chuyển rõ ràng, consumer hợp lệ không bị gián đoạn và quyền cũ được thu hồi.

## 31. Mẫu inventory cho resource ownership

Ví dụ metadata minh họa, không chứa secret:

~~~yaml
resource_id: REPORTING-BUCKET-001
resource_type: object_storage_bucket
name: operations-reports
environment: production
tenant_or_project: analytics-platform
classification: confidential
criticality: high
ownership:
  business_owner: finance-operations
  technical_owner: data-platform
  data_steward: analytics-governance
  backup_owner: platform-oncall
  custodian: cloud-storage-team
created_by: provisioning-service
lifecycle:
  state: active
  created_at: "2027-05-01"
  review_due: "2027-08-01"
  retention_policy: approved-records-policy
access:
  model: rbac_and_resource_policy
  public_access: denied
  cross_account: approved_consumers_only
  owner_transfer: approval_required
identities:
  workload_identity: reporting-exporter
  secret_reference: vault://production/reporting/exporter
dependencies:
  - reporting-api
  - analytics-warehouse
controls:
  encryption: required
  audit: enabled
  backup: enabled
  access_review: scheduled
monitoring:
  owner_change: alerted
  public_policy_change: alerted
  orphan_detection: enabled
evidence:
  service_catalog: SC-REPORTING-001
  approval_ticket: CHG-EXAMPLE-001
~~~

Các giá trị chỉ mang tính minh họa. Inventory thực tế cần dùng ID ổn định, team/role tồn tại, policy và reference đã xác minh. Không lưu token, password hoặc private key.

## 32. Những sai lầm thường gặp

**Coi creator là owner vĩnh viễn:** người tạo resource có thể rời tổ chức hoặc không chịu trách nhiệm vận hành.

**Chỉ gắn email cá nhân:** ownership dài hạn nên thuộc team/role có lifecycle và backup owner.

**Owner đồng nghĩa admin:** owner không cần quyền quản trị toàn bộ account hoặc đọc mọi dữ liệu.

**Chỉ có owner metadata, không có policy:** tag owner không tự enforce authorization.

**Tin owner_id từ client:** attacker có thể sửa field để chiếm quyền hoặc truy cập object của người khác.

**Kiểm tra authentication nhưng bỏ qua object authorization:** user đã đăng nhập vẫn có thể không có quyền trên resource cụ thể.

**Không kiểm tra quyền kế thừa:** ACL trực tiếp có vẻ hẹp nhưng parent policy có thể cấp quyền rộng.

**Chia sẻ resource mà không có consumer inventory:** không biết ai bị ảnh hưởng khi policy thay đổi.

**Transfer chỉ đổi tag:** IAM, secret, backup, alert và automation có thể vẫn thuộc owner cũ.

**Không có backup owner:** khi owner nghỉ phép hoặc rời tổ chức, resource bị bỏ trống.

**Xóa orphan resource ngay:** có thể làm gián đoạn production hoặc phá hủy evidence.

**Quên bản sao và backup:** dữ liệu downstream vẫn tồn tại sau khi resource gốc đổi owner hoặc bị xóa.

**Delegation không có expiry:** quyền tạm thời có thể trở thành quyền vĩnh viễn.

**Không audit owner change:** khó điều tra khi resource bị chuyển sang principal lạ.

**Không rà soát service identity:** bot và token vẫn hoạt động sau khi người tạo rời tổ chức.

## 33. Checklist rà soát resource ownership

- [ ] Mọi resource quan trọng có Resource ID ổn định và owner rõ ràng.
- [ ] Business owner, technical owner và data steward được phân biệt.
- [ ] Có backup owner hoặc team chịu trách nhiệm thay thế.
- [ ] Owner là team/role hợp lệ, không chỉ email cá nhân.
- [ ] Metadata có source of truth, validation và review date.
- [ ] Resource được gắn tenant, project, environment và classification.
- [ ] Creator không mặc nhiên giữ ownership vĩnh viễn.
- [ ] Quyền owner được giới hạn theo least privilege.
- [ ] Admin, operator, custodian và data reader có quyền tách biệt.
- [ ] Delegation có scope, approver, expiry và audit.
- [ ] Owner field không thể bị client sửa qua endpoint thông thường.
- [ ] API kiểm tra object-level authorization cho read/write/delete/share.
- [ ] Tenant context lấy từ identity đã xác minh.
- [ ] Inherited permission và cross-account access được kiểm tra.
- [ ] Cloud resource, data store, repository, artifact và identity đều có owner.
- [ ] Backup, replica, snapshot và export có ownership riêng.
- [ ] Shared resource có accountable owner và consumer inventory.
- [ ] Ownership transfer có approval và access reconciliation.
- [ ] Orphan resource được phát hiện và xử lý theo quy trình.
- [ ] Decommission thu hồi ACL, token, key, webhook và dependency.
- [ ] Domain, DNS và certificate có owner cùng renewal contact.
- [ ] Service account và automation có owner, purpose và rotation plan.
- [ ] Access review xác nhận business need và effective permission.
- [ ] Audit ghi old/new owner, actor, reason và approval reference.
- [ ] Có alert cho self-assignment, owner removal và public exposure.
- [ ] Có incident response cho ownership takeover hoặc stale ownership.
- [ ] Inventory và evidence được cập nhật sau mỗi transfer/decommission.

## 34. Kết luận

Resource ownership là nền tảng để biết ai chịu trách nhiệm và ai được phép quản lý một tài nguyên. Attack surface xuất hiện khi owner không rõ, metadata không đáng tin, quyền kế thừa quá rộng, resource bị bỏ quên hoặc ứng dụng tin owner identifier do client cung cấp.

Thiết kế an toàn cần một accountable owner, vai trò kỹ thuật và dữ liệu rõ ràng, metadata có source of truth, policy least privilege và lifecycle từ provisioning tới decommission. Owner không mặc nhiên là administrator hoặc data reader. API phải kiểm tra quyền trên từng object và tenant từ dữ liệu server-side. Transfer, delegation và deletion cần approval, audit và reconcile quyền. Access review cùng orphan detection giúp duy trì ownership chính xác khi tổ chức, dịch vụ và dependency thay đổi.

## Thuật ngữ cần nhớ

- **Resource ownership:** quan hệ trách nhiệm và quyền quản lý đối với tài nguyên.
- **Business owner:** người hoặc nhóm chịu trách nhiệm về mục đích nghiệp vụ.
- **Technical owner:** người hoặc nhóm chịu trách nhiệm thiết kế và vận hành kỹ thuật.
- **Data owner:** vai trò quyết định mục đích và quyền sử dụng dữ liệu.
- **Data steward:** vai trò duy trì metadata, quality, lineage và retention.
- **Custodian:** bên bảo quản hoặc lưu trữ tài nguyên theo chỉ thị.
- **Resource creator:** principal tạo ra resource.
- **Orphan resource:** tài nguyên không còn owner có trách nhiệm rõ ràng.
- **Stale ownership:** metadata owner đã cũ hoặc không còn đúng.
- **Ownership transfer:** quy trình chuyển trách nhiệm và quyền quản lý.
- **Delegation:** ủy quyền có scope cho principal khác.
- **ACL:** Access Control List, danh sách principal và quyền trên resource.
- **RBAC:** Role-Based Access Control, kiểm soát truy cập dựa trên vai trò.
- **ABAC:** Attribute-Based Access Control, kiểm soát dựa trên thuộc tính.
- **ReBAC:** Relationship-Based Access Control, kiểm soát dựa trên quan hệ.
- **BOLA/IDOR:** lỗi thiếu kiểm tra quyền truy cập ở cấp object.
- **Tenant isolation:** cô lập dữ liệu và resource giữa các tenant.
- **Effective permission:** quyền thực tế sau khi hợp nhất ACL, role và inheritance.
- **Access recertification:** quy trình xác nhận lại quyền truy cập.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

