# Phân biệt quyền browse, read, add, edit và delete

> **Chương:** Phân quyền  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Thiết kế quyền truy cập trong Sonatype Nexus Repository 3; phân biệt repository privileges, gán role, giới hạn theo repository/path, kiểm thử quyền cho developer/CI/admin và xử lý lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt authentication (xác thực danh tính) và authorization (kiểm soát hành động).
2. Giải thích năm privilege phổ biến: browse, read, add, edit và delete.
3. Nhận biết repository view privilege khác repository administration privilege.
4. Thiết kế role theo nhiệm vụ thay vì cấp quyền rời rạc cho từng user.
5. Hiểu quyền hiệu lực khi user có nhiều role hoặc membership group.
6. Giới hạn quyền theo repository, format và path bằng content selector.
7. Kiểm thử quyền bằng đúng giao thức Maven, npm, Docker, Helm, Raw hoặc REST.
8. Điều tra 401, 403, 404, quyền group và anonymous access.
9. Thiết kế service account, token, audit và access review.

**Nguyên tắc:** cấp đúng quyền tối thiểu mà user hoặc service account cần. Account tải artifact không mặc nhiên cần upload; publisher không mặc nhiên cần xóa; repository administrator không nên được dùng làm credential CI hằng ngày.

## 2. Authentication và authorization

Hai bước trả lời hai câu hỏi khác nhau:

- **Authentication (AuthN):** request đến từ ai? Ví dụ username/password, LDAP/SSO, token hoặc anonymous identity.
- **Authorization (AuthZ):** danh tính đó được phép làm gì trên repository/resource nào? Ví dụ đọc Maven package, publish npm package hoặc xóa Raw file.

```mermaid
flowchart LR
  C["Client / CI job"] --> A["Authentication\nUser, group, token, realm"]
  A --> I["Identity + assigned roles"]
  I --> P["Privilege evaluation"]
  P --> R{"Action allowed?"}
  R -->|Yes| S["Nexus serves request"]
  R -->|No| D["401 / 403 response"]
```

Đăng nhập thành công chỉ chứng minh client đã xác thực; không chứng minh user có quyền add hoặc delete. Ngược lại, role có privilege đúng cũng không tác dụng nếu credential sai, token hết hạn hoặc realm không hỗ trợ flow đang dùng.

| Thành phần | Vai trò |
|---|---|
| User | Danh tính người hoặc service account |
| Group | Tập user để quản lý membership |
| Role | Bộ privilege và có thể bao gồm role khác |
| Privilege | Quyền thực hiện hành động trên tài nguyên |
| Content Selector | Điều kiện lọc nội dung, thường theo format/path |
| Realm | Cơ chế xác thực Nexus chấp nhận |
| Anonymous access | Cho request không credential dùng danh tính anonymous nếu bật |

Nên quản lý quyền qua role/group để review và thay đổi dễ hơn theo vòng đời nhân sự, pipeline và repository.

## 3. Năm repository privilege phổ biến

Privilege repository thường có dạng:

```text
nx-repository-view-<format>-<repository>-<action>
```

Ví dụ với Maven hosted tên maven-releases:

```text
nx-repository-view-maven2-maven-releases-browse
nx-repository-view-maven2-maven-releases-read
nx-repository-view-maven2-maven-releases-add
nx-repository-view-maven2-maven-releases-edit
nx-repository-view-maven2-maven-releases-delete
```

Format ID phụ thuộc recipe; Maven thường dùng maven2, npm dùng npm, Raw dùng raw. Xác nhận privilege ID thực tế tại Security → Privileges của instance.

### 3.1. Browse — xem và duyệt nội dung

Browse cho phép xem/duyệt nội dung repository trong giao diện hoặc endpoint browse/search được Nexus bảo vệ. Ví dụ:
- Xem component và asset trong Browse.
- Tìm package, version, path hoặc metadata.
- Tra cứu inventory để hỗ trợ vận hành.

Browse không đồng nghĩa quyền tải bytes. Một user có thể được xem component trong UI nhưng download bị từ chối nếu thiếu read, tùy endpoint và client.

### 3.2. Read — tải và đọc artifact

Read cho phép truy xuất nội dung artifact qua endpoint repository khi request được authorize. Ví dụ:
- Maven resolve dependency.
- npm install/ci.
- Docker pull.
- Helm pull/install.
- GET file Raw.

Consumer CI thường cần read trên group/endpoint mà pipeline thực sự dùng. Nếu consumer gọi trực tiếp URL của member, quyền truy cập member cần được kiểm tra riêng.

### 3.3. Add — thêm artifact

Add cho phép thêm/deploy nội dung theo endpoint/protocol được hỗ trợ. Ví dụ:
- Maven deploy artifact mới.
- npm publish package mới.
- Docker push image.
- HTTP PUT file vào Raw hosted.
- Upload chart/asset qua cơ chế format hỗ trợ.

Chỉ gán add cho publisher account. Giới hạn repository, namespace, pipeline và secret; không dùng một credential publisher chung cho mọi job nếu có thể tách.

### 3.4. Edit — cập nhật nội dung hoặc metadata

Edit cho phép các thao tác cập nhật mà Nexus bảo vệ bằng edit privilege. Phạm vi phụ thuộc format, endpoint và version; có thể liên quan sửa metadata hoặc cập nhật artifact. Không giả định mọi format/client dùng edit theo cùng cách.

Khi thiết kế:
- Xác minh endpoint nào yêu cầu edit.
- Thử hành vi bằng account riêng trên repository lab.
- Không cấp edit chỉ vì lần upload đầu trả 403; trước hết kiểm tra add, content selector, write policy và giao thức.
- Với release immutable, ưu tiên version/path mới và policy chống redeploy thay vì edit rộng.

### 3.5. Delete — xóa artifact

Delete cho phép xóa component/asset trong phạm vi repository và endpoint được hỗ trợ. Quyền này có thể:
- Làm build mới không resolve được dependency.
- Khiến deployment hoặc rollback không pull được image.
- Phá release bundle nhiều file.
- Ảnh hưởng audit và khả năng tái lập build.

Chỉ cấp delete cho vai trò vận hành/cleanup thực sự cần. Không cấp delete cho publisher chỉ để pipeline có thể dọn khi upload nhầm.

### 3.6. So sánh

| Privilege | Hành động chính | Ví dụ |
|---|---|---|
| Browse | Xem/duyệt inventory | Tra cứu component |
| Read | Tải artifact | Cài dependency, pull image |
| Add | Đưa artifact mới vào | Publish/deploy/push |
| Edit | Cập nhật thao tác được bảo vệ | Sửa metadata khi format hỗ trợ |
| Delete | Xóa component/asset | Cleanup có phê duyệt |

Browse và read không giống nhau. Account chỉ browse có thể thấy package nhưng không download; service account có read qua URL cụ thể có thể không cần browse nếu pipeline không cần UI search. Hành vi tùy endpoint, cần test trên version đang chạy.

## 4. Repository view khác administration privilege

| Nhóm | Mẫu | Phạm vi |
|---|---|---|
| Repository view | nx-repository-view-... | Đọc/ghi/xóa nội dung repository |
| Repository administration | nx-repository-admin-... | Tạo hoặc quản lý cấu hình repository |
| System administration | Quyền nx-admin/system tương ứng | Cấu hình security/system rộng hơn |

Ví dụ:
- Consumer cần read/browse trên maven-public group.
- Maven publisher cần add trên maven-releases hosted.
- Repository administrator cần privilege quản trị để tạo/sửa repository.
- Security administrator cần quyền quản lý user, role, realm và security configuration.

Một account admin thường vượt xa nhu cầu publish artifact. Tách security admin, repository admin, publisher, consumer và cleanup operator.

## 5. Thiết kế role theo nhiệm vụ

Đặt tên role thể hiện nhiệm vụ và phạm vi:

| Role đề xuất | Nhiệm vụ | Privilege mẫu |
|---|---|---|
| ROLE_MAVEN_CONSUMER | Resolve dependency | browse/read trên maven-public |
| ROLE_MAVEN_PUBLISHER | Deploy release Maven | add/read trên maven-releases |
| ROLE_NPM_CONSUMER | Cài package npm | browse/read trên npm-group |
| ROLE_NPM_PUBLISHER | Publish package private | add/read trên npm-hosted |
| ROLE_DOCKER_PULLER | Pull container image | read/browse trên docker-group |
| ROLE_DOCKER_PUSHER | Push image | add/read trên docker-hosted |
| ROLE_RAW_PUBLISHER | Upload file Raw | add/read trên raw-releases |
| ROLE_REPOSITORY_ADMIN | Quản lý repository | repository admin privileges cần thiết |
| ROLE_SECURITY_ADMIN | Quản trị danh tính và quyền | user/role/realm/system security privileges |

Đây là quy ước tên role; privilege ID thật phải lấy từ Nexus instance. Không copy mù danh sách mẫu vào production.

### 5.1. Developer, CI và administrator

**Developer/consumer**
- Read trên group endpoint cần dùng.
- Browse nếu cần tra cứu UI.
- Không add/edit/delete trên release repository.

**CI publisher**
- Add vào hosted repository được chỉ định.
- Read nếu pipeline cần kiểm tra readback.
- Không delete/admin.
- Credential riêng theo pipeline hoặc trust boundary.

**CI consumer**
- Read trên group/repository dùng để resolve artifact.
- Dùng token reader riêng nếu nhiệm vụ tách được.

**Repository administrator**
- Quản lý cấu hình repository, blob store mapping, proxy URL và group member.
- Không dùng account này trong build job thường ngày.

**Security administrator**
- Quản lý user/group/role/realm và policy.
- Tài khoản đặc quyền cần được bảo vệ và audit.

## 6. Gán privilege vào role và user/group

Tên menu có thể thay đổi theo Nexus One UI/Classic UI và version:

1. Mở **Security → Roles**.
2. Tạo role mới theo nhiệm vụ.
3. Chọn privilege cần thiết.
4. Lưu role và mở lại để xác nhận.
5. Mở **Security → Users** hoặc **Groups**.
6. Gán role cho user/service account hoặc group.
7. Kiểm tra group mapping sau khi đồng bộ identity provider.
8. Đăng nhập bằng danh tính test và thử đúng thao tác.

```mermaid
flowchart TD
  U["User / service account"] --> G["Group (optional)"]
  G --> R["Role by job"]
  U --> R
  R --> P1["browse/read"]
  R --> P2["add/edit/delete if needed"]
  P1 --> REPO["Repository scope"]
  P2 --> REPO
```

Với LDAP/SSO, Nexus có thể nhận membership từ identity provider. Không giả định group đã đồng bộ/mapping đúng chỉ vì user đăng nhập được. Kiểm tra group/role mapping và session sau khi đổi membership.

### 6.1. Quyền hiệu lực

Một user có thể có nhiều role trực tiếp và thông qua group. Quyền hiệu lực là tập privilege mà các role của user cung cấp:
- Thêm role có thể mở thêm quyền dù role cũ không đổi.
- Xóa một role không loại bỏ privilege nếu role khác vẫn cấp quyền đó.
- Role lồng nhau cần review cả chuỗi.
- Nhiều LDAP group có thể tạo tổng quyền rộng hơn dự kiến.

Kiểm tra toàn bộ role assignment, không chỉ role vừa tạo.

## 7. Giới hạn theo repository và Content Selector

### 7.1. Repository-scoped privilege

Privilege theo repository có phạm vi rõ hơn privilege toàn format/all repositories. Ví dụ:

```text
nx-repository-view-maven2-maven-public-read
nx-repository-view-npm-npm-group-read
nx-repository-view-docker-docker-group-read
nx-repository-view-raw-raw-releases-add
```

Tên repository/format phải đúng với instance. Tránh wildcard hoặc privilege all-repositories cho CI nếu pipeline chỉ cần một endpoint.

### 7.2. Content Selectors

Content Selector giới hạn nội dung theo điều kiện dựa trên format/path và metadata mà format hỗ trợ. Ví dụ Raw namespace engineering:

```text
format == "raw" and path =^ "/engineering/"
```

Có thể gắn selector vào custom repository view privilege, rồi gán privilege vào role. Cú pháp selector và trường hỗ trợ phụ thuộc Nexus version/format. Raw selector chủ yếu dựa path; Maven có thể lọc metadata như groupId trong selector phù hợp.

Selector không thay authentication hoặc repository privilege; không lọc được field format không expose; cần test browse/read/write. Không dùng selector chưa kiểm chứng làm ranh giới duy nhất cho dữ liệu nhạy cảm.

### 7.3. Group và direct member

Consumer dùng group URL có thể được authorize qua group privilege và cơ chế transitive member của Nexus. Direct gọi hosted/proxy member có thể cần privilege riêng cho member. Hành vi phụ thuộc loại format, endpoint và version.

Ví dụ:
- https://nexus.example/repository/maven-public/ — consumer endpoint.
- https://nexus.example/repository/maven-releases/ — hosted endpoint cho publisher/admin.

Không cấp read cho mọi member chỉ vì consumer cần cài qua group. Test group read và direct member access riêng để tránh lộ hosted nội bộ.

## 8. Quyền theo workflow từng format

| Format/workflow | Consumer thường cần | Publisher thường cần |
|---|---|---|
| Maven | Browse/read trên group | Add/read trên hosted |
| npm | Browse/read trên npm group | Add/read trên npm hosted |
| Docker | Read trên Docker group | Add/read trên Docker hosted |
| Helm truyền thống | Read/browse trên Helm group | Add/read/upload theo Helm hosted |
| Helm OCI | Registry pull/read | Registry push/add theo OCI hosted |
| Raw | GET/read; browse nếu dùng UI | PUT/add và UI/API privilege cần thiết |

Đây là baseline, không phải role export hoàn chỉnh. Một số workflow cần thêm:
- Upload Components UI có thể cần nx-component-upload cùng repository privilege cần thiết.
- npm/Docker realm và token flow ảnh hưởng authentication.
- REST API tạo repository cần repository administration privilege, không chỉ repository view add.
- Cleanup task có quyền task/admin riêng.
- Group writable hoặc staging có thể phụ thuộc edition, entitlement và endpoint.

Không cấp thêm privilege chỉ dựa vào status code. Xem response, endpoint và log để biết action nào bị từ chối.

## 9. Realm, anonymous và service account

### 9.1. Realm

Realm xác định cơ chế authentication Nexus chấp nhận. Tùy tích hợp, có thể có Nexus realm, LDAP realm, Docker Bearer Token Realm, npm Bearer Token Realm hoặc realm khác được version/edition hỗ trợ.

- Docker client dùng Bearer challenge/token flow; self-hosted Nexus thường cần Docker Bearer Token Realm theo hướng dẫn.
- npm client có thể cần npm Bearer Token Realm tùy version/client/auth.
- LDAP realm xác thực user qua directory; role mapping và group membership vẫn phải kiểm tra.

Realm giải quyết AuthN; role/privilege giải quyết AuthZ. Bật realm không tự cấp quyền tải/publish.

### 9.2. Anonymous access

Nếu anonymous access bật, request không credential có thể được ánh xạ vào user anonymous. Nếu anonymous có browse/read, repository có thể được tải công khai theo phạm vi đó.

1. Xác định repository thực sự public.
2. Chỉ gán quyền anonymous cho endpoint public.
3. Không cấp add/edit/delete cho anonymous.
4. Kiểm tra direct member và group URL.
5. Dùng request không Authorization header để test.
6. Xác minh group không expose hosted nội bộ.

Tắt anonymous nếu không có nhu cầu public rõ ràng; trước khi thay đổi, kiểm tra pipeline có đang dựa vào pull anonymous không.

### 9.3. Service account và token

Mỗi CI job nên có danh tính theo nhiệm vụ:
- Reader token chỉ read.
- Publisher token add vào hosted cụ thể.
- Admin token không đưa vào pipeline build.

Lưu token trong CI secret manager; giới hạn scope/audience/expiration nếu loại token hỗ trợ; rotate và revoke khi account/pipeline nghỉ. Không đặt token trong source, Dockerfile, chart values, artifact hoặc log.

Không giả định mọi Nexus edition/version có cùng Service Account Token feature. Xác minh token type, realm, endpoint và client config.

## 10. Kiểm thử quyền có hệ thống

Tạo test matrix theo principal, repository và action:

| Principal | Browse group | Read group | Add hosted | Edit/delete hosted | Admin repo |
|---|---:|---:|---:|---:|---:|
| Developer reader | Có nếu cần UI | Có | Không | Không | Không |
| CI consumer | Không bắt buộc | Có | Không | Không | Không |
| CI publisher | Có thể cần | Có thể cần readback | Có | Không mặc định | Không |
| Repo admin | Có | Có | Theo nhiệm vụ | Theo nhiệm vụ | Có |
| Anonymous | Chỉ nếu public | Chỉ public | Không | Không | Không |

Bảng là policy mẫu; kết quả thực tế phải được test trên Nexus instance.

### Consumer test

1. Dùng reader account GET/download artifact qua group.
2. Kiểm tra Browse UI nếu role cần browse.
3. Thử direct hosted URL theo policy.
4. Thử upload và xác nhận bị từ chối.
5. Thử edit/delete trong lab và xác nhận bị từ chối.

### Publisher test

1. Publish package/file test vào đúng hosted.
2. Đọc lại để xác minh.
3. Thử publish sang hosted khác và xác nhận bị từ chối.
4. Thử delete nếu role không có delete.
5. Thử API quản trị repository và xác nhận không có quyền.

### Admin test

1. Xem repository settings cần quản lý.
2. Thử tạo/sửa repository trong lab hoặc change window.
3. Xác nhận account không dùng làm credential CI.
4. Review audit log cho thay đổi role/privilege/repository.

### HTTP status trong đúng ngữ cảnh

- **401 Unauthorized:** thường liên quan credential thiếu/sai, token hết hạn hoặc auth challenge/realm không phù hợp.
- **403 Forbidden:** identity được nhận diện nhưng hành động không được phép, hoặc selector/policy/endpoint chặn.
- **404 Not Found:** resource/path không tồn tại; cũng có thể endpoint/format/path sai hoặc hệ thống hạn chế tiết lộ resource.
- **409 Conflict:** có thể là xung đột trạng thái/nội dung, ví dụ version tồn tại hoặc policy không cho redeploy; đọc response body và log.

Không chữa 403 bằng cách cấp admin. Kiểm tra method, path, realm, principal, role, privilege và selector.

## 11. Ví dụ theo tình huống

### A. Developer chỉ cài Maven dependency

Repositories:
- maven-public (group).
- maven-releases (hosted).
- maven-snapshots (hosted).

Role consumer có browse/read trên maven-public, không add/edit/delete trên hosted. Test Maven resolve thành công và deploy vào releases bị từ chối.

### B. CI phát hành npm package

Publisher có add vào npm-hosted, read nếu cần readback, không delete/admin. Consumer có browse/read trên npm-group và không add vào npm-hosted. Pipeline publish dùng publisher token; build/test thông thường dùng reader token riêng. Nếu dùng writable group, xác minh entitlement/configuration trước khi gán role.

### C. CI push Docker image

Puller có read trên docker-group. Pusher có add vào docker-hosted và read nếu cần inspect/readback; không xóa image, không sửa proxy/group routing. Kiểm thử Docker login/Bearer realm và push trên lab trước production.

### D. Nhà thầu chỉ đọc tài liệu Raw

Dùng selector cho prefix /engineering/public/ nếu phù hợp; gán read/browse giới hạn cho contractor role; không cấp raw-releases hoặc hosted nội bộ khác. Kiểm tra direct URL, group URL và encoded path.

## 12. Audit, review và thu hồi quyền

Review quyền theo vòng đời:
- Onboarding: cấp role theo team/job và project scope.
- Đổi team: bỏ quyền cũ, cấp quyền mới.
- Pipeline nghỉ: revoke token/service account.
- Repository đổi owner: review publisher/consumer roles.
- Định kỳ: kiểm tra account không hoạt động, role rộng, delete/admin và anonymous exposure.
- Incident: xem audit/request logs, token rotation và thay đổi role/realm.

Lưu evidence:
- Người phê duyệt role/privilege.
- User/group/service account được gán.
- Repository/path/format thuộc scope.
- Ngày cấp, hạn hoặc ngày review.
- Test matrix và negative test.
- Thay đổi role/selector/realm và lý do.

Audit logging, SSO và token features có thể khác theo edition/version. Bảo đảm log được bật và gửi tới hệ thống tập trung theo yêu cầu vận hành.

## 13. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Login được nhưng download 403 | Thiếu read hoặc selector không match | Kiểm tra repository view read, role/group/path |
| Thấy component nhưng không tải | Có browse nhưng thiếu read | Bổ sung read nếu đúng nhiệm vụ |
| Maven resolve 401 | settings.xml/server ID hoặc realm | Credential, token, auth challenge |
| Maven deploy 403 | Thiếu add hoặc endpoint sai | Privilege hosted và repository URL |
| npm install được, publish 403 | Consumer chỉ read; thiếu add | Publisher role đúng hosted |
| Docker pull 401 | Bearer realm/token/login host sai | Docker Bearer Token Realm, cert, host:port |
| Docker push 403 | Thiếu add hoặc sai hosted | Role, routing, target |
| Raw PUT 403 | Thiếu quyền ghi hoặc selector | Add/edit cần thiết và path |
| UI upload bị từ chối | Thiếu nx-component-upload/edit privilege | UI privilege và repository privilege |
| Group đọc được, direct member 403 | Chưa cấp quyền direct member | Xác minh policy; không cấp rộng nếu không cần |
| User còn quyền sau khi gỡ role | Role/group khác vẫn cấp privilege | Tính lại toàn bộ membership và session |
| Anonymous tải file nội bộ | Anonymous read hoặc group expose member | Review anonymous và group membership |
| Upload cùng version bị từ chối | Write/deployment policy | Phát hành version mới |
| REST tạo repository 403 | Thiếu repository-admin privilege | Dùng admin workflow đúng phạm vi |

## 14. Lab: xây role matrix và kiểm thử least privilege

**Bối cảnh:** Nexus có Maven, npm, Docker và Raw. Team cần reader, publisher và administrator.

### Phần A — test identities

Tạo ba account lab: lab-reader, lab-publisher, lab-repo-admin. Không dùng user production hoặc token thật.

### Phần B — roles

1. Tạo ROLE_LAB_READER.
2. Gán browse/read trên group Maven/npm/Docker và Raw public theo nhu cầu.
3. Tạo ROLE_LAB_PUBLISHER.
4. Gán add trên đúng hosted repository test; thêm read nếu cần readback.
5. Không gán delete/edit/admin nếu chưa chứng minh endpoint cần.
6. Tạo role repository admin riêng, không gán cho pipeline.

### Phần C — ma trận thử nghiệm

- Reader: read được, upload/delete bị từ chối.
- Publisher: publish đúng hosted, không publish sang hosted khác.
- Repo admin: quản lý repository theo phạm vi.
- Anonymous: chỉ đọc phần public nếu policy cho phép.

Ghi HTTP status, client command, request URL, principal và log reference.

### Phần D — group và selector

1. Thử đọc qua group URL.
2. Thử direct member URL.
3. Thử path nằm trong selector.
4. Thử path ngoài selector.
5. Thử path có encoded characters.
6. Xác nhận không thể dùng endpoint khác để vượt phạm vi.

Bảng kết quả:

```text
Nexus version / edition: _________________________________
Identity provider / realm: _______________________________
Repository under test: ___________________________________
Principal / group: _______________________________________
Assigned roles: __________________________________________
Expected browse/read/add/edit/delete: ____________________
Observed browse/read/add/edit/delete: ____________________
Group URL test: __________________________________________
Direct member test: ______________________________________
Content selector / path test: _____________________________
HTTP status + client log: _________________________________
Unauthorized actions rejected? ___________________________
Approver / date / next review: ____________________________
```

## 15. Câu hỏi tự kiểm tra

1. Authentication khác authorization ở điểm nào?
2. Browse và read khác nhau ra sao?
3. Add thường dùng cho hành động nào trong Maven/npm/Docker/Raw?
4. Vì sao không mặc định cấp edit cùng add?
5. Delete ảnh hưởng rollback và build reproducibility thế nào?
6. Repository view privilege khác repository admin privilege ở đâu?
7. Vì sao role theo nhiệm vụ dễ quản trị hơn gán privilege riêng cho user?
8. Quyền hiệu lực của user được tính khi có nhiều role/group như thế nào?
9. Content Selector giới hạn quyền theo path ra sao?
10. Khi nào group URL và direct member URL cần test riêng?
11. Vì sao npm/Docker cần kiểm tra auth realm?
12. Anonymous access có thể expose hosted repository thế nào?
13. CI reader và CI publisher có thể tách token ra sao?
14. Upload Components UI có thể cần privilege bổ sung nào?
15. 401, 403, 404 và 409 khác nhau thế nào?
16. Vì sao không chữa mọi lỗi 403 bằng quyền admin?
17. Khi nào cần repository-admin privilege thay vì repository-view add?
18. Evidence nào cần lưu cho access review?

## 16. Tài liệu tham khảo chính thức

1. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — privilege có sẵn và giới hạn hành động.
2. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — tạo role và gắn privilege.
3. [Sonatype — Users](https://help.sonatype.com/en/users.html) — quản lý user và role assignment.
4. [Sonatype — LDAP Authentication](https://help.sonatype.com/en/ldap.html) — identity provider và LDAP realm.
5. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — giới hạn nội dung theo format/path.
6. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, member order và group permissions.
7. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — quyền Upload Components UI.
8. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm và login.
9. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — token automation theo version/edition.

> **Tiêu chí hoàn thành:** người học phân biệt browse/read/add/edit/delete; tạo role theo nhiệm vụ; giới hạn quyền repository/path; kiểm thử positive và negative actions bằng reader/publisher/admin/anonymous; lưu evidence để audit, rotate token và thu hồi quyền.
