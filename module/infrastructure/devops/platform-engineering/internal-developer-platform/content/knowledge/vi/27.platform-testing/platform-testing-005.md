# Kiểm thử phân quyền giữa người dùng, đội ngũ và môi trường

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Developer portal, self-service API, service catalog, template, workflow và runtime controller đều xử lý các thao tác có phạm vi khác nhau. Một developer có thể tạo tài nguyên cho service của team trong development, service owner có thể quản lý metadata của service, còn production deployer cần quyền triển khai trong môi trường được giao và có thể phải qua approval.

Phân quyền chỉ đáng tin cậy khi hệ thống vừa cho phép đúng người thực hiện đúng hành động trên đúng tài nguyên, vừa từ chối các trường hợp vượt phạm vi. Vì vậy, kiểm thử authorization phải bao gồm cả đường đi hợp lệ và các đường đi bị cấm: người dùng thuộc team khác, service không thuộc ownership, environment production, role hết hạn, token cũ, workload identity sai audience và request gọi thẳng API dù giao diện đã ẩn nút.

Mục tiêu của bài là xây dựng cách kiểm thử phân quyền giữa user, team và environment trong IDP, từ mô hình quyền và access matrix đến policy tests, API integration tests, end-to-end tests và các gate trong CI/CD.

## 1. Phân biệt authentication và authorization

Hai khái niệm này giải quyết hai câu hỏi khác nhau:

- **Authentication:** principal là ai và bằng chứng danh tính có hợp lệ không?
- **Authorization:** principal đó được phép thực hiện action nào trên resource nào trong context hiện tại?

Một user có thể đăng nhập thành công nhưng không được deploy vào production. Một pipeline có thể lấy được workload token hợp lệ nhưng token đó không có quyền sửa namespace của team khác. Kiểm thử chỉ xác nhận login thành công không chứng minh hệ thống phân quyền đúng.

### Những thành phần cần được kiểm tra

| Thành phần | Câu hỏi kiểm thử |
|---|---|
| Principal | User, group, service account hay workload identity nào đang gọi? |
| Role | Principal có role nào và role được cấp trực tiếp hay qua group? |
| Permission | Action cụ thể như `service.read`, `logs.read` hay `deployment.execute` có được phép không? |
| Resource | Đối tượng nào đang được truy cập: service, template, namespace, cluster hay environment? |
| Scope | Quyền áp dụng cho team, service, resource hoặc environment nào? |
| Context | Trạng thái employment, approval, incident, thời gian, MFA hoặc risk condition có đáp ứng không? |
| Policy version | Phiên bản policy nào đã quyết định allow hoặc deny? |

Authorization cần được thực thi ở backend hoặc control plane. Portal có thể ẩn action không được phép để cải thiện trải nghiệm, nhưng API vẫn phải từ chối request trực tiếp. Mỗi endpoint nhạy cảm cần kiểm tra cả action lẫn resource scope.

## 2. Mô hình hóa user, team, role, resource và environment

Trước khi viết test, cần xác định mô hình quyền và quan hệ giữa các đối tượng. Một mô hình phổ biến gồm:

- **User/principal:** người dùng được nhận diện bởi identity provider.
- **Team/group:** tập hợp người có quan hệ tổ chức hoặc trách nhiệm chung.
- **Role:** tập permission được gán cho principal hoặc group.
- **Resource:** service, template, workflow, namespace, cluster hoặc shared service.
- **Environment:** development, test, staging hoặc production.
- **Ownership:** team hoặc service owner chịu trách nhiệm về resource.
- **Binding:** liên kết role với principal/group trong một scope.

Ví dụ, `alice` thuộc `team-commerce`, có role `service-developer` trên các service do team sở hữu. Alice được tạo request và deploy vào development hoặc staging của `orders-api`; cô ấy không mặc nhiên được deploy `payments-api` hoặc thay đổi production.

### RBAC, ABAC và quan hệ ownership

RBAC (Role-Based Access Control) xác định quyền qua role. ABAC (Attribute-Based Access Control) xét thuộc tính của principal, resource, action và context. Một số nền tảng còn dùng quan hệ ownership hoặc relationship-based access để kiểm tra ai quản lý service hay resource.

Ví dụ quyết định có thể yêu cầu đồng thời:

1. Principal có role `service-developer`.
2. `resource.ownerTeam` nằm trong team membership đã xác minh của principal.
3. `resource.environment` thuộc danh sách môi trường role được phép.
4. Action nằm trong permission set của role.
5. Không có deny rule hoặc điều kiện bắt buộc nào chưa đạt.

Không nên dùng group name hoặc `teamId` do client gửi lên làm bằng chứng quyền. Group membership cần lấy từ claim đã xác minh hoặc directory có thẩm quyền; ownership cần lấy từ service catalog/resource registry.

### Default-deny và deny precedence

Policy nên có hành vi rõ khi thiếu thuộc tính hoặc không tìm được binding. Với action nhạy cảm, mặc định nên deny nếu không có bằng chứng đủ để allow. Nếu policy có explicit deny, cần xác định deny có ưu tiên hơn allow hay không và kiểm thử quy tắc đó.

Các trường hợp cần có test riêng:

- Principal không có role.
- Resource không có owner hoặc owner không hợp lệ.
- Environment không được khai báo.
- Group membership không tải được hoặc đã stale.
- Policy evaluation timeout.
- Có cả allow binding và explicit deny.
- Resource ID tồn tại nhưng principal không có quyền xem.

## 3. Xây dựng access matrix làm nguồn cho test

Access matrix mô tả kỳ vọng giữa role, action, resource và environment. Nó giúp nhóm nền tảng thống nhất behavior trước khi viết test và phát hiện quyền bị mở rộng ngoài ý muốn.

Ví dụ ma trận đơn giản:

| Principal/role | Service thuộc team | Development | Staging | Production |
|---|---|---:|---:|---:|
| Developer của team | Đọc, tạo request, deploy theo policy | Allow | Allow theo policy | Deny mặc định |
| Developer team khác | Deny hoặc chỉ metadata công khai | Deny | Deny | Deny |
| Service owner | Quản lý service được giao | Allow | Allow | Request/approve theo policy |
| Production deployer | Service được phân công | Theo role riêng | Theo role riêng | Allow khi artifact và approval hợp lệ |
| Production approver | Request thuộc scope duyệt | Không cần | Không cần | Approve/reject, không tự deploy mặc định |
| Platform operator | Platform scope được giao | Theo scope | Theo scope | Theo break-glass/change policy |

Ma trận chỉ là ví dụ. Tổ chức cần xác định permission chính xác cho từng action. `Allow` ở một ô vẫn phải chịu điều kiện bổ sung như MFA, approval, artifact verification, change window hoặc incident scope.

### Ma trận cần kiểm tra theo từng action

Không nên gom tất cả thao tác thành quyền `service.manage`. Tách các action để tránh một quyền đọc metadata vô tình mở quyền thay đổi:

- `service.read`, `service.metadata.update`.
- `request.create`, `request.cancel`, `request.read`.
- `template.read`, `template.publish`.
- `workflow.execute`, `workflow.update`.
- `logs.read`, `diagnostics.run`.
- `deployment.request`, `deployment.execute`, `release.approve`.
- `secret.reference.read`, `secret.value.read`, `secret.rotate`.
- `runtime.scale`, `runtime.restart`, `policy.update`.

Secret value, policy update và production execution cần scope và kiểm soát riêng. Không nên suy ra quyền nhạy cảm từ quyền xem service.

## 4. Kiểm thử theo ranh giới team và ownership

Ranh giới team giúp ngăn người dùng truy cập hoặc thay đổi service không thuộc phạm vi trách nhiệm. Test cần bao phủ cả resource được sở hữu trực tiếp và resource được chia sẻ.

### Các tình huống bắt buộc

| Tình huống | Kết quả mong đợi |
|---|---|
| User thuộc team Commerce đọc `orders-api` của Commerce | Allow nếu role có `service.read` |
| User Commerce đọc private metadata của `payments-api` | Deny |
| User Commerce gửi `teamId=team-payments` trong request | Backend bỏ qua hoặc đối chiếu với membership; không cấp quyền giả |
| User thay service ID trên URL sang service của team khác | Deny dù request hợp lệ về cú pháp |
| Service chuyển ownership sang team mới | Quyền cũ được cập nhật theo policy và cache invalidation |
| User thuộc nhiều team | Chỉ dùng membership phù hợp với resource/action đang truy cập |
| Shared service có nhiều consumer | Quyền consumer không tự trở thành quyền owner hoặc admin |
| Resource thiếu owner hoặc owner đã bị xóa | Deny hoặc chuyển trạng thái cần xử lý; không mặc định allow |

### Cross-tenant và IDOR tests

IDOR (Insecure Direct Object Reference) xảy ra khi API tin resource ID do client cung cấp mà không kiểm tra quyền. Test nên tạo hai team với service riêng, sau đó thay ID trong path, query, body và nested object.

Ví dụ:

```http
GET /v1/services/svc-payments/deployments
Authorization: Bearer <token-cua-team-commerce>
```

Nếu token chỉ có scope trên `orders-api`, API phải deny hoặc trả response không tiết lộ thông tin về resource không được phép xem. Không chỉ kiểm tra portal đã ẩn `payments-api`; phải gọi trực tiếp API với token của team Commerce.

### Kiểm tra ownership propagation

Ownership thường được lưu trong catalog và được dùng bởi policy. Khi ownership thay đổi, test cần xác minh:

- Binding kế thừa từ team cũ bị thu hồi theo thời gian cam kết.
- Team mới chỉ nhận quyền được định nghĩa, không tự động nhận quyền rộng hơn.
- Cache authorization được invalidated hoặc hết hạn đúng hạn.
- Workflow đang chạy xử lý theo chính sách ownership tại thời điểm phù hợp.
- Audit ghi được owner trước/sau và actor thực hiện thay đổi.

## 5. Kiểm thử ranh giới giữa các môi trường

Environment là một chiều scope độc lập. Quyền deploy development không được tự động áp dụng cho staging hoặc production; quyền đọc log staging không đồng nghĩa được xem log production.

### Environment escalation

Các test cần xác minh:

- Developer chỉ có development không thể đổi request payload thành `production`.
- Role staging không thể gọi deployment endpoint của production.
- Thay `environmentId` trên URL không vượt được authorization.
- Resource selector hoặc label không thể làm policy đánh giá nhầm environment.
- Production approval phải gắn với đúng service, environment, artifact và revision.
- Token dành cho staging không thể được tái sử dụng ở production API.
- Quyền temporary production access hết hiệu lực sau TTL.

### Quyền khác nhau theo action và môi trường

Ví dụ:

| Action | Development | Staging | Production |
|---|---|---|---|
| Xem service metadata | Theo team/service scope | Theo team/service scope | Theo team/service scope |
| Xem log | Theo data policy | Theo data policy | Có thể yêu cầu role on-call hoặc redaction tăng cường |
| Chạy diagnostic read-only | Allowlist | Allowlist | Allowlist và giới hạn tải chặt hơn |
| Deploy | Có thể tự động | Theo policy | Approval/artifact/change policy |
| Đọc secret value | Deny mặc định | Deny mặc định | Deny mặc định, ngoại lệ rất hạn chế |
| Thay đổi IAM/network | Hạn chế | Approval theo scope | Approval và audit tăng cường |

Các giá trị phải được điều chỉnh theo policy thực tế. Test nên đọc policy fixture hoặc test specification được version hóa, không sao chép một ma trận cứng vào nhiều nơi khiến expected behavior lệch khỏi chính sách.

## 6. Kiểm thử group mapping, role inheritance và nested groups

Quyền có thể được gán trực tiếp cho user hoặc thông qua group. Nếu IDP hỗ trợ nested groups hay kế thừa role từ team xuống service, cần kiểm tra đầy đủ các đường cấp quyền.

### Group membership

Test cần bao gồm:

- User có direct membership.
- User được thừa hưởng membership qua nested group.
- User bị xóa khỏi group.
- Group bị disable hoặc đổi owner.
- Token chứa group claim vượt giới hạn hoặc thiếu group claim.
- Group ID không tồn tại hoặc đến từ issuer không tin cậy.
- Hai group cùng cấp role và một group có deny binding.

Không nên chỉ test theo tên group hiển thị. Sử dụng group ID ổn định và xác minh issuer/tenant của claim.

### Role inheritance

Nếu role ở cấp team được kế thừa xuống service, test cần kiểm tra ranh giới inheritance:

- Chỉ resource có `ownerTeam` phù hợp mới nhận quyền.
- Dependency relationship không tự cấp quyền quản trị cho consumer team.
- Role team không tự mở rộng sang cluster hoặc shared resource.
- Environment-specific restriction vẫn được áp dụng sau inheritance.
- Chuyển owner hoặc xóa team làm quyền được tính lại.

### Conflict và precedence

Nếu user có nhiều role, cần xác định cách hợp nhất permission. Một role allow có ghi đè explicit deny không? Role tạm thời có thể vượt qua role cơ bản không? Group bị disable có thu hồi role kế thừa ngay không? Những quy tắc này phải được viết thành policy và test case rõ ràng, không phụ thuộc thứ tự ngẫu nhiên của claim.

## 7. Kiểm thử human identity và workload identity

IDP không chỉ phục vụ con người. Pipeline, controller, service account và diagnostic runner cũng là principal cần được kiểm thử.

### Human identity

Các test thường gặp:

- Issuer, audience, signature và expiry của token hợp lệ.
- User bị disable hoặc rời tổ chức.
- MFA hoặc authentication context bắt buộc cho action nhạy cảm.
- Group membership thay đổi nhưng access token cũ còn hiệu lực.
- Session hoặc refresh token bị revoke.
- User thuộc nhiều team và truy cập resource đúng scope.

### Workload identity

Các test cần bao gồm:

- Issuer/audience và subject claim đúng.
- Trust condition giới hạn đúng repository, branch, pipeline hoặc service account.
- Token staging không được chấp nhận bởi production trust.
- Pipeline từ fork hoặc pull request không tin cậy không lấy được production credential.
- Workload identity chỉ có permission cần cho namespace/resource được giao.
- Xóa service account hoặc environment làm trust binding và role assignment được thu hồi.
- Token đã cấp có TTL và revocation behavior được kiểm chứng.

Không nên dùng token quản trị chung trong test automation. Tạo principal test riêng với quyền nhỏ và dữ liệu giả lập để có thể kiểm soát, thu hồi và audit.

## 8. Joiner, mover, leaver và quyền hết hạn

Quyền cần phản ánh vòng đời người dùng. Một test suite tốt phải kiểm tra cả thời điểm cấp và thời điểm thu hồi.

| Sự kiện | Điều cần xác minh |
|---|---|
| Joiner | User active được cấp group/role cơ bản theo policy, không nhận quyền production ngoài ý muốn |
| Mover | Role cũ và scope cũ được thu hồi; quyền mới chỉ áp dụng cho team/service mới |
| Leaver | Account/session bị disable, group membership và role binding bị thu hồi |
| Temporary access expiry | Role binding tự hết hạn và cache/token không giữ quyền vượt quá giới hạn |
| Ownership transfer | Team cũ mất quyền quản lý; team mới nhận đúng quyền được giao |
| Group sync delay | Hành vi trong thời gian dữ liệu stale tuân theo fail policy |

Một lỗi thường gặp là chỉ kiểm tra directory đã xóa user khỏi group, nhưng không kiểm tra authorization cache hoặc token cũ. Test phải gọi lại API sau khi revoke và xác minh cửa sổ quyền tồn dư nằm trong SLA đã công bố.

## 9. Các lớp kiểm thử authorization

Không một loại test nào đủ bao phủ mọi lỗi phân quyền. Nên phân lớp theo tốc độ, phạm vi và thành phần cần kiểm chứng.

| Lớp test | Kiểm tra | Ví dụ |
|---|---|---|
| Unit/policy test | Logic policy độc lập | Role, scope, environment và deny precedence |
| Mapping test | Ánh xạ identity/group/role | Nested group, disabled user, unknown group |
| Component test | Middleware hoặc authorization adapter | API nhận claims và resource metadata |
| Integration test | Kết nối với identity provider, directory và policy engine | Token exchange, group sync, role binding |
| API security test | Endpoint và resource-level enforcement | IDOR, environment escalation, direct API call |
| End-to-end test | Hành trình portal/CLI tới workflow và controller | Developer tạo staging; production bị từ chối nếu thiếu approval |
| Regression test | Không tái xuất hiện lỗi đã sửa | Cross-team access bug, stale role cache |
| Resilience test | Behavior khi policy/identity dependency lỗi | Timeout, cache stale, fail-closed |

Unit test nhanh nên chạy thường xuyên. Integration và end-to-end test có thể chạy trong pipeline theo mức độ rủi ro, nhưng các negative authorization test quan trọng cần là gate trước khi phát hành.

### Điểm kiểm tra trong request path

Một API request có thể đi qua:

1. Gateway xác minh token và audience.
2. Middleware xác định principal và claims tin cậy.
3. API tải resource metadata từ catalog/registry.
4. Policy engine đánh giá action, scope và context.
5. Handler thực thi action nếu được allow.
6. Downstream provider hoặc controller kiểm tra quyền riêng khi cần.
7. Audit ghi kết quả và reason code.

Test nên xác định policy được thực thi ở đâu và có đường gọi nào bỏ qua bước đó không. Nếu gateway allow nhưng downstream service không kiểm tra resource scope, lỗi có thể nằm sâu trong service chứ không phải ở portal.

## 10. Thiết kế test fixture và dữ liệu an toàn

Test cần dữ liệu đủ phong phú để tạo ra ranh giới quyền nhưng không sử dụng thông tin production thật.

### Fixture tối thiểu

Một bộ fixture có thể tạo:

- Hai hoặc ba team độc lập, ví dụ Commerce, Payments và Platform.
- User có direct membership, nested membership và user không thuộc team.
- Role developer, service owner, approver, operator và policy admin.
- Service thuộc từng team.
- Development, staging và production cho mỗi service.
- Shared service có nhiều consumer.
- Workload identity cho pipeline staging và production.
- Role binding trực tiếp, qua group và binding có TTL.
- Một số resource thiếu owner hoặc có metadata stale.

Fixture nên có ID cố định trong test để kết quả dễ tái lập, nhưng không dùng email, group ID hay token của nhân viên thật. Secret test chỉ dùng giá trị giả lập.

### Test isolation và cleanup

Test cần tạo resource trong tenant/project riêng hoặc namespace ephemeral. Sau test phải thu hồi role binding, token, test certificate và tài nguyên đã tạo. Cleanup cần chạy kể cả khi assertion thất bại để không để lại principal có quyền.

Test chạy song song phải tránh dùng chung user hoặc resource có state mutable nếu điều đó gây race. Có thể namespace fixture theo test run ID và dùng setup/teardown idempotent.

### Không dùng production để kiểm thử negative access

Không nên thử token sai hoặc lệnh revoke trên tài nguyên production chỉ để chứng minh policy. Dùng environment kiểm thử tương đương, synthetic identity và provider sandbox. Nếu cần xác minh policy production, ưu tiên policy simulation, shadow evaluation hoặc test không tạo side effect.

## 11. Policy-as-code và kiểm thử tự động

Policy nên được version hóa như code để có thể review, test và truy vết. Mỗi thay đổi policy cần chạy bộ test positive/negative trước khi publish.

### Table-driven tests

Một test matrix có thể biểu diễn theo dạng dữ liệu:

```yaml
tests:
  - name: developer-can-deploy-own-staging-service
    principal:
      user: alice
      groups: [team-commerce]
      roles: [service-developer]
    resource:
      serviceId: orders-api
      ownerTeam: team-commerce
      environment: staging
    action: deployment.request
    expected: allow

  - name: developer-cannot-deploy-other-team-service
    principal:
      user: alice
      groups: [team-commerce]
      roles: [service-developer]
    resource:
      serviceId: payments-api
      ownerTeam: team-payments
      environment: staging
    action: deployment.request
    expected: deny

  - name: staging-role-cannot-deploy-production
    principal:
      user: alice
      groups: [team-commerce]
      roles: [staging-deployer]
    resource:
      serviceId: orders-api
      ownerTeam: team-commerce
      environment: production
    action: deployment.execute
    expected: deny
```

Đây là test data minh họa. Runner cần nạp policy version thực tế, kiểm tra reason code và xác minh test không vô tình dùng quyền admin trong fixture.

### Property-based testing

Property-based test có thể sinh nhiều tổ hợp principal, group, resource, action và environment để kiểm tra invariant. Ví dụ:

- Principal không có binding phù hợp không được truy cập resource private.
- Thay owner team sang team khác không được giữ quyền cũ ngoài thời hạn cache cho phép.
- Role chỉ có staging không được allow production dù các thuộc tính khác giống nhau.
- Thêm một permission không liên quan không được làm mở rộng quyền trên resource khác.
- Resource không có environment hợp lệ không được coi là development mặc định.

Property test giúp phát hiện tổ hợp chưa được nghĩ tới, nhưng cần giới hạn domain và lưu seed để tái lập lỗi.

### Mutation testing cho policy

Mutation testing cố ý thay đổi policy để xem test có phát hiện không, ví dụ:

- Bỏ điều kiện `ownerTeam`.
- Đổi `environment != production` thành allow mọi environment.
- Xóa kiểm tra `approval.status`.
- Thay explicit deny bằng allow.
- Bỏ điều kiện principal active.

Nếu suite vẫn pass sau mutation nguy hiểm, test coverage chưa đủ. Không nhất thiết phải đạt một mutation score tuyệt đối; ưu tiên mutation có thể dẫn đến privilege escalation hoặc cross-team access.

## 12. Kiểm thử lỗi thường gặp và đường tấn công

Các test cần tập trung vào cách kẻ gọi có thể thay đổi input, token hoặc thứ tự request để vượt authorization.

### IDOR và mass assignment

- Thay resource ID trong path, query hoặc body.
- Gửi thêm field `ownerTeam`, `environment` hoặc `role` mà client không được phép sửa.
- Thử cập nhật owner hoặc binding qua endpoint metadata thông thường.
- Thử truy cập child resource qua parent ID hợp lệ nhưng child thuộc team khác.

### Privilege escalation

- User developer tự thêm role vào request payload.
- Token có group claim giả hoặc issuer không tin cậy.
- Group name giống nhóm admin nhưng group ID không được allowlist.
- Role hết hạn nhưng authorization cache chưa invalidated.
- User chuyển team nhưng giữ token cũ.
- Approval của người tạo được dùng như approval độc lập.

### Confused deputy và delegation

Một service có quyền cao có thể bị lợi dụng để thực hiện request thay cho principal yếu hơn. Test cần xác minh service không tin `onBehalfOf`, `teamId` hoặc resource reference do caller tự khai báo nếu chưa được kiểm tra. Delegation phải có audience, scope và subject rõ ràng.

### TOCTOU và race condition

Time-of-check-to-time-of-use xảy ra khi quyền được kiểm tra, sau đó trạng thái thay đổi trước lúc action thực thi. Ví dụ, user được phép deploy staging, nhưng service ownership hoặc role bị thu hồi trước khi controller áp dụng deployment.

Với action nhạy cảm, cần kiểm tra lại policy hoặc xác minh authorization context tại thời điểm thực thi. Test có thể mô phỏng:

1. Tạo request khi user còn quyền.
2. Thu hồi role hoặc đổi owner.
3. Cho workflow tiếp tục tới bước side effect.
4. Xác minh action được xử lý theo policy đã định, không dùng quyền cũ vô thời hạn.

### Cache và token confusion

- Token audience sai được chấp nhận.
- Token của staging được dùng tại production API.
- Cache key không chứa tenant/resource scope dẫn tới dùng nhầm decision.
- Cache authorization không invalidated khi role bị revoke.
- Header do client tự đặt ghi đè identity đã xác minh từ gateway.
- Policy timeout nhưng hệ thống mặc định allow ngoài ý muốn.

## 13. Kiểm thử audit và khả năng giải thích quyết định

Authorization không chỉ cần trả allow/deny mà còn cần bằng chứng để điều tra. Test cần xác minh audit event được ghi cho cả thành công lẫn từ chối.

Một audit event có thể gồm:

- Principal ID và issuer.
- Group/role binding liên quan.
- Action và resource scope.
- Environment và policy version.
- Kết quả allow/deny cùng reason code.
- Request/correlation ID và timestamp.
- Workload identity thực thi nếu có.

Không ghi access token, password hoặc secret thô vào audit. Developer có thể nhận reason code an toàn như `ENVIRONMENT_SCOPE_DENIED`; operator được phép xem chi tiết policy evaluation theo quyền riêng.

### Những assertion cần có

- Mọi request bị deny có audit record theo policy.
- Không có secret hoặc token trong log/audit.
- Reason code không tiết lộ thông tin nhạy cảm về resource của team khác.
- Policy version trong audit đúng với version được thực thi.
- Approval reference và artifact digest được liên kết với production action.
- Trace/correlation ID nối được gateway, API, workflow và controller.

## 14. Tích hợp authorization tests vào CI/CD

Test phân quyền nên chạy ở nhiều thời điểm để ngăn policy sai được publish hoặc deploy.

```mermaid
flowchart TD
    CHANGE["Policy / role mapping / API change"] --> STATIC["Lint + schema validation"]
    STATIC --> UNIT["Policy unit + table-driven tests"]
    UNIT --> MUTATION["Critical policy mutation tests"]
    MUTATION --> INTEGRATION["Identity / directory / API integration"]
    INTEGRATION --> NEGATIVE["Cross-team + cross-environment tests"]
    NEGATIVE --> AUDIT["Audit + denial behavior tests"]
    AUDIT --> GATE{"All security gates pass?"}
    GATE -->|No| BLOCK["Block release + report findings"]
    GATE -->|Yes| STAGE["Deploy to test / staging"]
    STAGE --> E2E["End-to-end authorization tests"]
    E2E -->|Pass| PROMOTE["Promote policy / platform release"]
    E2E -->|Fail| BLOCK
```

### Pipeline stages

1. **Static validation:** kiểm tra schema, policy syntax, naming và forbidden wildcard.
2. **Unit/policy tests:** chạy access matrix và negative tests.
3. **Mutation tests:** xác minh suite bắt được thay đổi nguy hiểm trong policy.
4. **Integration tests:** kiểm tra token, group mapping, directory sync và API enforcement.
5. **Cross-boundary tests:** thử đổi team, service ID, environment và resource scope.
6. **Audit tests:** xác minh decision, reason code và log privacy.
7. **Staging E2E:** chạy hành trình user thực tế qua portal/CLI, API và workflow.
8. **Promotion gate:** chỉ phát hành khi test đạt và có approval nếu policy yêu cầu.

Với policy thay đổi có blast radius lớn, có thể chạy shadow evaluation hoặc canary trước khi enforce rộng. Shadow mode chỉ quan sát quyết định dự kiến; nó không thay thế enforcement và không nên được dùng để cho phép request nhạy cảm trong khi policy mới chưa được xác minh.

## 15. Test policy rollout và thay đổi membership

Policy hoặc group mapping có thể được rollout theo cohort. Cần xác minh cả trạng thái trước, trong và sau rollout.

### Shadow evaluation

Hệ thống đánh giá policy mới song song với policy hiện tại và ghi khác biệt. Các câu hỏi cần trả lời:

- Có request hợp lệ nào bị policy mới deny không?
- Có request không hợp lệ nào policy mới vẫn allow không?
- Khác biệt có tập trung ở team, environment hoặc role cụ thể không?
- Attribute nào bị thiếu hoặc stale?
- Có consumer automation nào dựa vào behavior cũ không?

Không ghi dữ liệu nhạy cảm không cần thiết vào shadow log. Kết quả cần được phân tích trước khi bật enforcement.

### Canary policy rollout

Có thể bật policy mới cho một nhóm service hoặc team đại diện, theo dõi denial rate, access request, incident và task completion. Cần có rollback plan và giữ audit của policy revision. Không nên rollout canary chỉ theo tỷ lệ user ngẫu nhiên nếu quyền phụ thuộc ownership/team; chọn cohort cần giữ được quan hệ scope.

### Group synchronization test

Khi directory sync chạy bất đồng bộ, test cần kiểm tra:

- Event add/remove membership được áp dụng đúng một lần dù delivery lặp.
- Out-of-order event không khôi phục membership cũ.
- Full sync sửa được drift so với delta sync.
- Directory unavailable không tạo allow ngoài ý muốn.
- Deprovisioning có SLA và cảnh báo khi vượt hạn.
- Cache và token behavior khớp với chính sách thu hồi.

## 16. Đo lường chất lượng kiểm thử phân quyền

Chỉ số cần cho biết test suite phát hiện được lỗi quan trọng và quyền thực tế có tuân thủ mô hình hay không.

| Chỉ số | Ý nghĩa |
|---|---|
| Critical permission path coverage | Tỷ lệ action/resource/environment nhạy cảm có test |
| Negative test coverage | Tỷ lệ ranh giới deny quan trọng được kiểm tra |
| Cross-team isolation pass rate | Tỷ lệ test ngăn truy cập chéo team thành công |
| Environment escalation test pass rate | Tỷ lệ test ngăn staging/development lên production thành công |
| Policy mutation detection rate | Tỷ lệ mutation nguy hiểm bị suite phát hiện |
| Authorization regression count | Số lỗi phân quyền tái xuất hiện sau thay đổi |
| Revocation propagation time | Thời gian từ lúc thay đổi membership tới lúc quyền cũ mất hiệu lực |
| Stale authorization decision count | Số decision dùng cache/claim quá hạn policy |
| Audit completeness | Tỷ lệ decision có audit record đủ trường |
| False denial rate | Tỷ lệ request hợp lệ bị deny ngoài dự kiến |
| Authorization test duration | Thời gian chạy test theo từng lớp |

Không nên tối ưu coverage bằng cách tạo nhiều test trùng nhau. Ưu tiên các đường quyền có blast radius lớn: production deploy, secret access, policy update, cross-team resource access và workload identity.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ test login, không test authorization | User đăng nhập được nhưng có thể truy cập sai resource | Test action, resource, scope và context |
| Chỉ test allow case | Không phát hiện quyền vượt team hoặc environment | Negative, boundary và cross-tenant tests |
| Chỉ ẩn nút trên portal | API trực tiếp vẫn có thể bị gọi | Backend authorization trên mọi endpoint nhạy cảm |
| Dùng team ID do client gửi | Caller có thể giả mạo ownership | Lấy membership từ identity source và owner từ catalog |
| Gộp quyền service với quyền cluster | Developer có thể vượt scope tài nguyên | Tách role và binding theo resource hierarchy |
| Không test role inheritance | Quyền kế thừa mở rộng ngoài dự kiến | Test parent/child scope và ownership transfer |
| Bỏ qua token/cache sau revoke | Quyền cũ tồn tại lâu hơn policy | Test revocation propagation và TTL |
| Dùng admin token trong automation test | Test pass nhưng che lỗi permission thực tế | Principal test riêng với least privilege |
| Không test workload identity | Pipeline có thể lấy credential production ngoài ý muốn | Test issuer, audience, subject và trust condition |
| Không kiểm thử TOCTOU | Quyền bị thu hồi nhưng workflow vẫn thực hiện side effect | Re-check authorization tại execution boundary |
| Audit không ghi deny hoặc ghi cả secret | Khó điều tra hoặc tạo thêm rò rỉ | Audit allow/deny và kiểm tra redaction |
| Policy change không có gate | Sai sót lan ra nhiều team/environment | Policy-as-code, mutation test và staged rollout |

## Câu hỏi tự kiểm tra

1. Authentication và authorization khác nhau như thế nào trong IDP?
2. Principal, group, role, permission, resource và scope liên kết với nhau ra sao?
3. Access matrix giúp thiết kế test giữa user, team và environment như thế nào?
4. Vì sao cần test trực tiếp API thay vì chỉ kiểm tra nút trên developer portal?
5. IDOR và mass assignment có thể làm vượt ranh giới team như thế nào?
6. Ownership transfer cần kiểm thử những thay đổi role binding và cache nào?
7. Vì sao quyền development hoặc staging không được tự động mở rộng sang production?
8. Nested group và role inheritance có thể tạo lỗi phân quyền nào?
9. Human identity và workload identity cần các nhóm test khác nhau nào?
10. Joiner, mover, leaver và temporary access expiry cần được xác minh ra sao?
11. Policy-as-code, table-driven test, property-based test và mutation test bổ sung cho nhau như thế nào?
12. TOCTOU, stale token và cache key sai có thể gây privilege escalation ra sao?
13. CI/CD nên chặn release ở những authorization gate nào?
14. Metric nào phản ánh chất lượng kiểm thử phân quyền thay vì chỉ số lượng test?

Kiểm thử phân quyền giữa người dùng, đội ngũ và môi trường cần dựa trên access matrix rõ ràng và kiểm tra ở đúng nơi hệ thống thực thi quyền. Khi test bao phủ cả allow/deny, ownership, environment boundary, group lifecycle, workload identity, API trực tiếp và thời điểm thực thi workflow, IDP có thể trao quyền self-service cho developer mà vẫn ngăn truy cập chéo team và leo thang quyền production ngoài ý muốn.
