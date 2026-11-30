# Thiết kế vai trò tải phụ thuộc, xuất bản và quản trị

> **Chương:** Phân quyền
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Thiết kế authorization cho Sonatype Nexus Repository theo vai trò consumer, publisher và administrator; áp dụng least privilege, tách quyền theo repository/action, kiểm thử quyền hiệu lực và kiểm toán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt authentication, authorization, user, role và privilege trong Nexus.
2. Chuyển yêu cầu công việc thành ma trận quyền tải dependency, publish artifact và quản trị repository.
3. Thiết kế role theo repository format, scope và hành động cần thiết.
4. Nhận diện quyền cộng dồn từ nhiều role và tránh cấp quyền rộng ngoài ý muốn.
5. Tách human user, CI consumer, publisher, deployer, auditor và administrator.
6. Dùng content selector hoặc cơ chế giới hạn nội dung khi phiên bản hỗ trợ.
7. Kiểm thử positive/negative authorization, điều tra 401/403 và review quyền định kỳ.
8. Xây dựng quy trình thay đổi quyền có approval, audit và rollback.

**Nguyên tắc chính:** cấp đúng hành động trên đúng repository cho đúng identity trong đúng khoảng thời gian. Consumer cần đọc; publisher cần ghi vào hosted cụ thể; administrator cần thay đổi cấu hình. Không gộp ba mục đích này vào một account có quyền toàn instance.

## 2. Authentication và authorization trong Nexus

Authentication xác minh danh tính qua credential/realm. Authorization đánh giá danh tính đó có được phép thực hiện hành động trên tài nguyên nào. Một login thành công không đồng nghĩa user có quyền đọc hay publish.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| User/service identity | Danh tính của người hoặc workload | developer, ci-reader, ci-publisher |
| Credential | Bí mật/chứng cứ xác thực | password, token hoặc cơ chế được cấu hình |
| Role | Tập hợp privilege | team-a-read, npm-publisher |
| Privilege | Quyền cho hành động/tài nguyên | browse, read, add, edit, delete |
| Repository | Hosted/proxy/group hoặc loại artifact | maven-releases, npm-group |
| Content selector | Bộ lọc nội dung nếu được hỗ trợ | Chỉ artifact theo path/pattern được duyệt |
| Realm/identity source | Nơi xác thực danh tính | local, LDAP hoặc SSO tích hợp |

Nexus có thể kết hợp role local với external identity/group mapping tùy cấu hình. Khi user có nhiều role, cần đánh giá toàn bộ privilege hiệu lực thay vì chỉ xem role được thêm gần nhất.

## 3. Bắt đầu từ công việc, không bắt đầu từ quyền

Trước khi tạo role, trả lời bốn câu hỏi:

1. **Ai?** Người thật, service account, CI job, deployment runner hay administrator?
2. **Làm gì?** Browse, download, publish, edit, delete, quản lý repository hay quản trị security?
3. **Ở đâu?** Một hosted repository, một group, một format hay toàn instance?
4. **Trong bao lâu?** Thường xuyên, theo release, tạm thời hay break-glass?

Không cấp quyền chỉ vì một tool báo lỗi. Xác định thao tác thực sự cần thiết và privilege tương ứng; tránh khắc phục lỗi read bằng quyền admin.

### 3.1. Nhóm năng lực

| Năng lực | Ví dụ | Mục tiêu quyền |
| --- | --- | --- |
| Dependency consumer | Maven/npm/Conda/Docker pull | Browse/read trên endpoint cần thiết |
| Artifact publisher | Maven deploy, npm publish, Docker push | Add/write vào hosted được chỉ định |
| Repository operator | Cấu hình proxy/group, remote URL, routing | Quản trị repository thuộc phạm vi |
| Security administrator | User, role, realm, privilege | Quản trị access control |
| Auditor | Xem cấu hình, log và evidence | Read/audit theo chính sách |
| Backup/restore operator | Thực hiện backup/restore | Quyền vận hành cần thiết, tách khỏi publisher |

Các nhóm là vai trò công việc, không phải tên role mặc định của Nexus. Mỗi tổ chức có thể chia nhỏ theo team, project, environment hoặc mức độ nhạy cảm.

## 4. Phân biệt consumer, publisher và administrator

Đây là ba persona cơ sở cho thiết kế authorization.

### 4.1. Consumer — tải dependency

Consumer chỉ cần tìm và tải artifact từ repository/group đã được phê duyệt. Thông thường:

- Browse/read trên group hoặc repository cần dùng;
- Không có add/edit/delete;
- Không cấu hình remote URL, member order, routing hay cleanup;
- Không quản trị user/role/realm;
- Không tự động có quyền truy cập mọi hosted repository chỉ vì chúng thuộc cùng một Nexus instance.

Ví dụ consumer trong CI resolve Maven dependencies từ group `maven-public-team-a`. Nếu build không cần truy cập hosted release nội bộ, không cấp read trên tất cả release repositories.

### 4.2. Publisher — xuất bản artifact

Publisher ghi artifact vào hosted repository được chỉ định. Tách publisher khỏi consumer nếu luồng release yêu cầu kiểm soát chặt:

- Add/publish vào đúng hosted format và project;
- Có read/browse nếu công cụ publish hoặc readback cần;
- Không có quyền delete trừ khi workflow được duyệt;
- Không sửa proxy remote, group membership hoặc security configuration;
- Không dùng chung credential giữa tất cả team/pipeline nếu có thể tách theo trust boundary.

Ví dụ npm release job chỉ publish vào `npm-internal`; Docker build job chỉ push vào `docker-hosted-platform`.

### 4.3. Administrator — vận hành Nexus

Administrator có thể thay đổi cấu hình repository, security và hệ thống tùy loại role được cấp. Quyền này có blast radius lớn:

- Repository administrator quản lý repository cụ thể theo phân công;
- Security administrator quản lý user/role/privilege/realm;
- Instance administrator thực hiện nhiệm vụ trên toàn instance.

Không cấp instance administrator cho pipeline build hoặc developer chỉ cần publish một package. Dùng account admin có owner, MFA nếu hỗ trợ, break-glass controls và audit.

### 4.4. Ma trận persona cơ sở

| Persona | Read/Browse | Publish/Add | Edit | Delete | Repository config | Security admin |
| --- | --- | --- | --- | --- | --- | --- |
| Consumer | Theo scope | Không | Không | Không | Không | Không |
| Publisher | Khi cần | Hosted cụ thể | Theo workflow | Mặc định không | Không | Không |
| Repository operator | Theo nhiệm vụ | Không mặc định | Cấu hình được giao | Không mặc định | Repository scope | Không mặc định |
| Security admin | Theo nhiệm vụ | Không mặc định | Role/security config | Theo nhiệm vụ | Không mặc định | Có |
| Instance admin | Theo nhiệm vụ | Theo nhiệm vụ | Có | Theo nhiệm vụ | Toàn instance | Có |

Bảng là định hướng chính sách. Cần ánh xạ sang privilege thực tế trong version/format đang chạy; không phải mọi thao tác có một privilege tên giống nhau.

## 5. Mô hình repository và phạm vi quyền

Nexus thường tổ chức artifact qua hosted, proxy và group:

| Repository type | Vai trò | Quyền consumer | Quyền publisher |
| --- | --- | --- | --- |
| Hosted | Lưu artifact do tổ chức phát hành | Read theo scope | Add vào hosted cụ thể |
| Proxy | Cache từ remote upstream | Read qua endpoint proxy/group | Không publish package vào proxy |
| Group | Hợp nhất nhiều member để consumer truy cập | Read group theo scope | Thường không publish trực tiếp nếu không có writable group được hỗ trợ |

Group read có thể mở đường tới nhiều member. Vì vậy cần xem xét group membership và repository content thực tế; không cấp quyền đọc group rộng hơn nhu cầu.

### 5.1. Tách repository theo trust boundary

Mẫu phân tách có thể là:

```text
maven-public-team-a       (group, consumer read)
maven-releases-team-a     (hosted, release publisher write)
maven-snapshots-team-a    (hosted, CI snapshot publisher write)
npm-group                 (group, developer/CI read)
npm-internal              (hosted, npm release publisher write)
docker-public             (group, pull)
docker-hosted-platform    (hosted, platform image publisher write)
```

Tên repository ví dụ, không phải tên mặc định. Tổ chức có thể tách further theo môi trường hoặc sensitivity. Tránh tạo quá nhiều repository khiến policy và vận hành khó quản lý; chỉ tách khi có ranh giới quyền, lifecycle hoặc retention khác nhau.

### 5.2. Repository scope quan trọng hơn vai trò chung chung

Role `publisher` không nên có nghĩa “được ghi vào mọi hosted repository”. Nên đặt tên và nội dung role thể hiện scope, ví dụ:

- `role-maven-team-a-release-publish`;
- `role-npm-design-system-publish`;
- `role-docker-platform-push`;
- `role-maven-public-team-a-read`.

Các role như `developer`, `admin` hoặc `write-all` khó review vì không cho thấy repository scope và hành động.

## 6. Thiết kế privilege theo format và hành động

Privilege chính xác phụ thuộc Nexus version, repository format và cấu hình. Thay vì sao chép tên privilege từ một ví dụ cũ, hãy lấy danh sách hiện có từ instance và kiểm tra tài liệu tương ứng.

### 6.1. Ma trận hành động tham khảo

| Hành động | Consumer | Publisher | Repository operator |
| --- | --- | --- | --- |
| Browse/list | Có trong scope | Nếu cần | Theo nhiệm vụ |
| Read/download | Có trong scope | Nếu cần readback | Theo nhiệm vụ |
| Add/upload | Không | Hosted cụ thể | Không mặc định |
| Edit component/metadata | Không | Chỉ nếu workflow yêu cầu | Theo nhiệm vụ |
| Delete component | Không | Mặc định không | Có thể được giao riêng |
| Change remote URL | Không | Không | Có nếu quản lý proxy |
| Change group members | Không | Không | Có nếu quản lý group |
| Change repository config | Không | Không | Có theo scope |
| Manage users/roles | Không | Không | Security admin riêng |

Không suy luận add/edit/delete giống nhau giữa Maven, npm, Docker và raw. Một format có thể cần quyền khác nhau cho upload, component edit hoặc metadata operations.

### 6.2. Quyền đọc dependency

Để CI chỉ tải dependency từ một group:

1. Chọn group chứa đúng hosted/proxy members cần thiết.
2. Gán browse/read cho identity CI trên group đó.
3. Không cấp write trên group hoặc member nếu job không publish.
4. Kiểm tra quyền truy cập trực tiếp vào member; tránh đường vòng qua endpoint khác.
5. Chạy install từ cache sạch bằng chính CI identity.

Ví dụ:

```text
Identity: svc-ci-team-a-deps
Endpoint: maven-public-team-a
Allowed: browse + read
Not granted: add, edit, delete, repository admin
```

### 6.3. Quyền publish

Publisher thường cần quyền upload/add trên hosted cụ thể và có thể cần read/browse để client kiểm tra kết quả. Xác định yêu cầu dựa trên workflow client:

- Maven deploy có thể cần quyền deploy vào release/snapshot repository riêng;
- npm publish cần publish vào npm hosted và đọc metadata tùy quy trình;
- Docker push cần thao tác ghi trên Docker hosted connector;
- Generic upload cần quyền phù hợp endpoint/API thực tế.

Kiểm thử publish bằng một package/version lab, sau đó kiểm tra readback. Không thử upload vào proxy hoặc repository production chỉ để khám phá quyền.

### 6.4. Quyền delete và edit

Delete có thể ảnh hưởng dependency đang dùng, rollback và khả năng tái lập build. Tách quyền xóa khỏi publisher thông thường; yêu cầu approval/incident record hoặc cleanup automation có policy rõ.

Edit cũng cần xem xét vì thay metadata/component có thể ảnh hưởng nội dung được consumer resolve. Nếu repository áp dụng immutable release, cấu hình permission và release policy nhất quán để publisher không âm thầm thay artifact đã phát hành.

## 7. Role composition và quyền cộng dồn

Role là tập hợp privilege; user có thể nhận nhiều role trực tiếp hoặc thông qua group/role mapping tùy cấu hình. Cần đánh giá hiệu lực từ toàn bộ nguồn cấp quyền.

Ví dụ:

```text
User: dev-lan
Role A: maven-team-a-read   -> read maven-public-team-a
Role B: legacy-developer    -> browse + read + add on all maven hosted
Expected policy: read-only
Actual risk: Role B vẫn cho phép publish
```

Role read-only không triệt tiêu privilege write từ role khác. Khi review:

1. Liệt kê role gán trực tiếp.
2. Liệt kê role lồng nhau hoặc role từ external group mapping.
3. Kiểm tra privilege theo repository/content selector.
4. Tính tổng quyền hiệu lực.
5. Thực hiện test deny để xác minh.

### 7.1. Tránh role bùng nổ

Không tạo một role cho từng user nếu nhiều user có cùng công việc/scope. Tạo role theo persona, team, repository và lifecycle; đặt owner, purpose và naming convention. Khi thay policy, cập nhật role dùng chung rồi test representative accounts.

Ngược lại, đừng gom mọi quyền vào một role lớn duy nhất. Tách consumer, publisher và admin để dễ review, thu hồi và điều tra.

### 7.2. Naming convention

Mẫu:

```text
role-<format>-<team>-<repository-scope>-<action>
role-maven-team-a-public-read
role-maven-team-a-release-publish
role-npm-design-system-internal-publish
role-docker-platform-hosted-push
```

Không đưa username hoặc secret vào role name. Mô tả role nên ghi purpose, owner, approval, privilege và review date.

## 8. Content selector và giới hạn nội dung

Trong phiên bản/edition hỗ trợ Content Selectors, có thể giới hạn quyền theo nội dung hoặc đường dẫn trong repository. Đây là lớp bổ sung để tách artifact khi repository scope chung chưa đủ.

Ví dụ khái niệm:

- Consumer team A chỉ đọc group hoặc path thuộc namespace/team A;
- Publisher chỉ được ghi nội dung theo component path được phép nếu format và privilege hỗ trợ;
- Auditor đọc metadata thuộc dự án được kiểm toán.

Content selector không thay thế kiểm tra repository-level privilege. Cần xác nhận:

1. Feature có được edition hỗ trợ không.
2. Selector match metadata/path thực tế của format nào.
3. Privilege nào có thể gắn selector.
4. Selector áp dụng cho browse/read hay cả write/delete.
5. API/UI có cùng semantics không.
6. Có test case match và non-match trên artifact lab.

Không sao chép regex selector từ repository Maven sang npm/Docker mà không kiểm tra cấu trúc path/metadata khác nhau.

### 8.1. Khi nên tách repository thay vì selector?

Tách repository khi team cần lifecycle, retention, remote, group membership hoặc trust boundary khác nhau. Selector hữu ích khi nhiều nhóm chia sẻ repository nhưng cần giới hạn nội dung và feature hỗ trợ. Đừng biến selector phức tạp thành policy duy nhất mà không có owner và test.

## 9. Thiết kế role theo workload

### 9.1. Developer workstation

Developer thường cần read dependencies qua group và có thể publish snapshot vào repository riêng theo quy trình. Không mặc định cấp publish release hoặc admin trên laptop cá nhân.

### 9.2. CI dependency reader

Build/test job chỉ resolve package. Dùng read-only service identity; endpoint là group đã phê duyệt; không cấp write. Nếu một job vừa build vừa publish, tách job/token khi có thể để giảm blast radius.

### 9.3. CI publisher

Publisher dùng identity riêng theo workload/team. Token chỉ có write trên hosted cần thiết, có owner team và rotation/revoke process. Job không được đổi repository configuration hoặc security.

### 9.4. Deployment runner

CD runner chỉ pull artifact/image đã duyệt. Với Docker, có thể deploy theo digest; với package manager, dùng lockfile/version đã khóa. Không cấp quyền publish cho runner production chỉ vì cần pull.

### 9.5. Auditor và scanner

Auditor/scanner thường cần read metadata/artifact hoặc log theo phân công. Scanner không cần quyền thay repository content để phân tích; ghi kết quả ở hệ thống scan/report. Nếu tích hợp scan có callback, tách quyền ghi evidence khỏi quyền ghi artifact.

### 9.6. Backup operator

Backup/restore identity có thể cần quyền hệ thống hoặc storage riêng. Không dùng publisher credential cho backup. Thiết kế theo hướng dẫn backup của Nexus và storage platform; kiểm tra riêng quyền filesystem/database/object store.

## 10. Thay đổi quyền theo vòng đời

Authorization là trạng thái cần duy trì khi team, pipeline và repository thay đổi.

| Sự kiện | Hành động quyền | Kiểm tra |
| --- | --- | --- |
| Nhân viên mới | Cấp role read theo team | Không có quyền publish ngoài scope |
| Đổi team | Thu role cũ, cấp role mới | Repo cũ bị từ chối nếu không còn cần |
| Release job mới | Tạo service identity/publisher role riêng | Chỉ hosted được chỉ định cho phép |
| Repo ngừng dùng | Thu quyền/đóng endpoint theo migration | Consumer không còn gọi repo cũ |
| Token nghi lộ | Revoke/rotate và review activity | Credential cũ không còn sử dụng được |
| Offboarding | Disable identity, thu role và token | Session/credential được xử lý theo phiên bản |
| Thay đổi policy | Cập nhật role và test | Positive/negative tests đạt |

Không chỉ thêm role mới mà để lại quyền cũ. Quyền dư tích lũy là nguồn phổ biến gây over-permission.

## 11. Quy trình thay đổi access control

Quy trình change có thể gồm:

1. Mở ticket nêu identity, purpose, repository và actions.
2. Owner repository xác nhận scope và nhu cầu.
3. Security/platform review nếu quyền publish/delete/admin hoặc cross-team.
4. Tái sử dụng role đã duyệt hoặc tạo role nhỏ mới.
5. Áp dụng thay đổi qua UI/API được hỗ trợ.
6. Read back cấu hình role/user để xác nhận.
7. Chạy positive và negative authorization tests.
8. Ghi audit evidence và ngày review.
9. Có rollback plan nếu consumer/publisher hợp lệ bị gián đoạn.

Thay đổi privilege admin, realm, repository access diện rộng hoặc production publisher nên có approval/change window phù hợp mức rủi ro.

### 11.1. Change record tối thiểu

| Trường | Giá trị |
| --- | --- |
| Request ID | Ticket/change number |
| Identity | Username/service account/group |
| Repository scope | Hosted/proxy/group |
| Requested actions | Browse/read/add/edit/delete/admin |
| Existing roles | Role hiện có và quyền hiệu lực |
| Proposed roles | Role thêm/thu |
| Approver | Repository/security owner |
| Test evidence | Allow/deny kết quả |
| Rollback | Cách trả cấu hình trước |
| Review date | Ngày xem lại quyền |

## 12. Kiểm thử authorization

Không được kết luận policy đúng chỉ vì user login thành công. Cần test cả hành động hợp lệ và hành động phải bị từ chối.

### 12.1. Test matrix

| Identity | Browse/read | Publish/add | Delete | Manage users/repository |
| --- | --- | --- | --- | --- |
| Consumer | Allow trong scope | Deny | Deny | Deny |
| Publisher | Allow nếu workflow cần | Allow hosted cụ thể | Deny mặc định | Deny |
| Repository operator | Theo nhiệm vụ | Không mặc định | Theo approval | Allow repo scope |
| Security admin | Theo nhiệm vụ | Không mặc định | Theo nhiệm vụ | Allow security scope |
| Instance admin | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Allow toàn instance |

### 12.2. Positive tests

- Consumer browse và download package được cấp;
- Publisher upload package test vào hosted được cấp;
- Operator thực hiện thay đổi cấu hình trong repository scope;
- Auditor đọc được bằng chứng cần cho nhiệm vụ.

### 12.3. Negative tests

- Consumer không thể upload hoặc delete;
- Publisher không thể ghi vào hosted repository khác;
- Publisher không thể thay remote URL/member order;
- Repository operator không thể tạo instance admin;
- User không có role không thể truy cập resource được bảo vệ;
- Credential đã revoke không thể xác thực lại.

Test trên lab hoặc artifact an toàn. Không thử delete/overwrite artifact production để chứng minh deny.

### 12.4. Test qua đúng client

Quyền UI và quyền package client có thể đi qua endpoint/auth flow khác nhau. Dùng Maven, npm, Docker hoặc client tương ứng bằng chính credential/endpoint của workload. Một lần login UI thành công không chứng minh deploy/pull API hoạt động.

Ví dụ read test:

```bash
# Maven consumer: chạy trong project có dependency test
mvn -U -s settings.xml dependency:resolve

# npm consumer
npm view @acme/example version --registry=https://nexus.example.internal/repository/npm-group/
npm ci

# Docker consumer
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/example:1.0.0
```

Địa chỉ là placeholder; dùng endpoint/token từ môi trường lab. Không in credential khi debug.

## 13. Điều tra lỗi 401, 403 và truy cập ngoài ý muốn

| Triệu chứng | Lớp thường liên quan | Hướng điều tra |
| --- | --- | --- |
| HTTP 401/Unauthorized | Authentication | Credential, realm, token expiry, endpoint, reverse proxy auth |
| HTTP 403/Forbidden | Authorization | Role, privilege, repository scope, content selector |
| Login được nhưng browse 404/không thấy nội dung | Authorization hoặc resource lookup | Read/browse, group membership, repository path và behavior che nội dung |
| Consumer publish được | Over-permission | Role cộng dồn, nested role, external group mapping |
| Publisher không upload được | Thiếu write privilege hoặc sai endpoint | Hosted target, format privilege, token identity |
| User đọc được repo ngoài team | Scope/role quá rộng | Group membership, role inheritance, selector |
| Disable user nhưng token còn chạy | Credential/session lifecycle | Revoke token/session riêng và kiểm tra client |
| Chỉ CI lỗi, UI chạy | Client auth/config khác | CI secret, endpoint, credential helper, effective identity |

### 13.1. Quy trình xử lý

1. Ghi request time, identity, endpoint, repository và thao tác.
2. Xác định lỗi ở Nexus hay reverse proxy/identity provider.
3. Kiểm tra credential/realm trước khi thay privilege.
4. Liệt kê role và privilege hiệu lực.
5. Kiểm tra repository/group/member/content selector.
6. Tái hiện bằng đúng client và identity trong lab.
7. Sửa quyền tối thiểu, rồi chạy lại positive/negative tests.
8. Ghi audit/change record.

Không cấp admin tạm thời để “xem có hết lỗi không” trên production. Nếu cần chẩn đoán, dùng lab hoặc một phép thử được giới hạn và có phê duyệt.

## 14. Audit và review quyền định kỳ

### 14.1. Những gì cần review

- User/service identities không có owner hoặc purpose;
- Role có privilege rộng hoặc wildcard không cần thiết;
- Publisher có quyền delete/admin;
- Consumer có write privilege;
- External group mapping cấp quyền vượt team scope;
- Role cũ sau khi nhân viên chuyển nhóm;
- Account tạm thời đã quá hạn;
- Token/session còn tồn tại sau rotation/offboarding;
- Repository/group đã đổi member nhưng role không còn phù hợp.

### 14.2. Sự kiện nên audit

| Sự kiện | Giá trị điều tra |
| --- | --- |
| User/role created/deleted | Ai cấp danh tính/quyền |
| Privilege/role assignment changed | Quyền trước/sau và blast radius |
| Repository/group config changed | Endpoint và nội dung có thể truy cập |
| Login success/failure | Dấu hiệu truy cập bất thường |
| Artifact uploaded/deleted | Actor và artifact/version/digest |
| Token created/revoked | Credential lifecycle |

Đẩy log tới hệ thống tập trung nếu hỗ trợ; đồng bộ thời gian và bảo vệ log khỏi sửa/xóa trái phép. Không ghi password/token trong audit note.

### 14.3. Chu kỳ review tham khảo

| Role/account | Chu kỳ gợi ý | Reviewer |
| --- | --- | --- |
| Instance admin | Hàng quý và sau biến động nhân sự | Platform/security owner |
| Repository operator | Hàng quý | Repository owner |
| CI publisher | Hàng quý hoặc sau thay đổi pipeline | Service owner + repository owner |
| Consumer | Mỗi 6 tháng hoặc khi đổi team | Team owner |
| Temporary access | Tại ngày hết hạn | Sponsor/manager |

Chu kỳ là gợi ý quản trị, không phải mặc định của Nexus. Điều chỉnh theo risk/compliance.

## 15. Bài thực hành: thiết kế role consumer, publisher và admin

### Điều kiện lab

- Một Nexus Repository lab có Maven hosted và Maven group;
- Một user consumer, một user publisher và một admin do instructor cấp;
- Artifact test không chứa dữ liệu thật;
- Quyền quản trị security/repository trong lab;
- Endpoint HTTPS và credential được cung cấp an toàn.

### Bước A — Ghi nhu cầu

Consumer cần tải dependency từ `maven-public-lab`. Publisher cần deploy release vào `maven-releases-lab`. Repository operator cần thay member/config của group lab. Instance admin quản lý toàn instance.

### Bước B — Tạo role

| Role | Scope | Privilege mong muốn |
| --- | --- | --- |
| lab-consumer-read | maven-public-lab | Browse + Read |
| lab-publisher-release | maven-releases-lab | Add/Publish và Read nếu workflow cần |
| lab-group-operator | Group lab | Repository config/group membership theo bản cài |
| lab-instance-admin | Instance lab | Admin theo nhiệm vụ thực hành |

Ánh xạ sang privilege thực tế của Nexus lab; không giả định tên privilege trong bảng là tên API.

### Bước C — Gán role và kiểm tra

1. Gán role consumer cho consumer identity.
2. Gán role publisher cho publisher identity.
3. Gán operator/admin riêng cho người chịu trách nhiệm trong lab.
4. Read back role assignments.
5. Không dùng một user chung cho cả ba persona.

### Bước D — Thực hiện test matrix

| Test | Consumer | Publisher | Operator |
| --- | --- | --- | --- |
| Browse group | Allow | Allow nếu cần | Allow theo nhiệm vụ |
| Download test dependency | Allow | Allow nếu workflow cần | Theo nhiệm vụ |
| Upload vào release hosted | Deny | Allow | Không mặc định |
| Delete artifact | Deny | Deny mặc định | Chỉ nếu được giao |
| Thay group member | Deny | Deny | Allow trong scope |
| Tạo user/role instance | Deny | Deny | Deny nếu không phải security admin |

Ghi status thực nghiệm, HTTP response, identity và thời điểm. Nếu kết quả khác mong đợi, kiểm tra quyền cộng dồn trước khi thay role.

### Bước E — Mô phỏng over-permission

Trong lab, thêm một role rộng vào consumer. Chạy lại upload test và quan sát consumer có thể được cấp quyền write từ role mới dù role read vẫn tồn tại. Thu role rộng, chạy lại test để xác minh deny. Đây là minh họa quyền cộng dồn; không thực hiện trên user production.

### Bước F — Review và rollback

1. Lưu snapshot role assignments trước thay đổi.
2. Xác định role/privilege dư.
3. Thu quyền không còn cần.
4. Chạy lại positive/negative tests.
5. Nếu consumer/publisher hợp lệ bị gián đoạn, rollback role assignment theo change record.
6. Lưu evidence và ngày review tiếp theo.

**Tiêu chí đạt:** consumer chỉ đọc group; publisher chỉ publish vào hosted được giao; operator chỉ sửa repository scope; admin quyền toàn instance được tách riêng; negative tests xác nhận deny.

## 16. Checklist thiết kế authorization production

- [ ] Mỗi identity có owner, purpose và loại account rõ.
- [ ] Authentication source/realm được xác định.
- [ ] Consumer, publisher, operator và admin được tách.
- [ ] Role đặt tên theo format/team/repository/action.
- [ ] Browse/read chỉ áp dụng cho repository/group cần thiết.
- [ ] Add/publish giới hạn vào hosted cụ thể.
- [ ] Delete/edit/admin không cấp mặc định cho publisher.
- [ ] Quyền cộng dồn từ role/nested role/external mapping được kiểm tra.
- [ ] Content selector chỉ dùng khi edition/version hỗ trợ và có test.
- [ ] Group members không mở đường truy cập ngoài policy.
- [ ] CI/CD dùng service identity riêng và secret manager.
- [ ] Positive/negative tests chạy bằng đúng client.
- [ ] 401 được điều tra ở authentication; 403 ở authorization trước khi thay quyền.
- [ ] Change record có approver, role diff, test evidence và rollback.
- [ ] Audit log tập trung và có retention.
- [ ] Review định kỳ account/role/privilege.
- [ ] Có quy trình revoke token/session khi incident/offboarding.
- [ ] Tài khoản admin/break-glass giới hạn và được giám sát.

## 17. Tài liệu tham khảo

Đối chiếu theo đúng Nexus Repository version/edition đang chạy:

1. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): mô hình role/privilege và quyền repository.
2. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): user và gán role.
3. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): giới hạn nội dung theo selector nếu được hỗ trợ.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): nguồn authentication và realm.
5. [Sonatype — REST APIs](https://help.sonatype.com/en/rest-apis.html): API management theo phiên bản.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege và kiểm tra quyền.
7. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý credential trong workload.

Tên trang/tính năng Sonatype có thể thay đổi. Xác nhận privilege, selector, API và edition trong tài liệu chính thức của bản cài trước khi áp dụng production.

## 18. Tổng kết

Thiết kế authorization trong Nexus cần bắt đầu từ persona và hành động: consumer tải dependency, publisher xuất bản artifact vào hosted cụ thể, operator quản lý repository trong phạm vi được giao và administrator quản trị hệ thống. Role phải gắn với repository scope và privilege thực tế; không nên dùng một role developer/admin rộng để giải quyết mọi yêu cầu.

Quyền hiệu lực có thể cộng dồn từ nhiều role, nested role hoặc external mapping. Do đó, review cấu hình thôi chưa đủ: cần test allow và deny bằng đúng identity/client. Kết hợp least privilege, service identity riêng, content selector khi phù hợp, approval cho thay đổi, audit trail và review định kỳ sẽ giảm blast radius khi credential bị lộ hoặc pipeline bị xâm phạm.
