# Phân biệt metadata sở hữu với chính sách cấp quyền thực thi

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tổ chức và danh tính  
> **Mục tiêu:** Xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Bài học giúp thiết kế mô hình User/Group rõ ràng và áp dụng chính sách authorization đúng tại các thao tác đọc, tạo, thay đổi hoặc thực thi trong portal.

## 1. Vì sao owner không đồng nghĩa với quyền truy cập?

Trong Backstage, entity thường có trường owner để chỉ ra cá nhân hoặc nhóm chịu trách nhiệm cho một component, API, resource hay system. Trường này giúp người dùng biết cần liên hệ ai khi có câu hỏi, ai phụ trách cập nhật metadata và đội nào cần phản hồi khi dịch vụ gặp sự cố.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Định nghĩa trên nói rằng Group Payments là owner của component payments-api. Nó **không tự động có nghĩa** tất cả thành viên của Group Payments được quyền triển khai production, xem secret, xóa repository hoặc thay đổi cấu hình của component.

Đây là hai khái niệm riêng:

- **Ownership metadata:** thông tin trách nhiệm được mô hình hóa trong Software Catalog.
- **Authorization policy:** quy tắc quyết định một principal được phép thực hiện hành động nào trên tài nguyên nào.

Nếu dùng owner như một cơ chế cấp quyền ngầm, portal có thể cấp quá nhiều quyền cho người chỉ cần biết ai chịu trách nhiệm. Ngược lại, nếu bỏ qua ownership, người dùng có thể không biết phải liên hệ đội nào để yêu cầu quyền hoặc xử lý sự cố.

## 2. Bốn lớp cần phân biệt

Để hiểu một yêu cầu truy cập trong Backstage, hãy tách bốn câu hỏi:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Người đang truy cập là ai? | Đăng nhập qua SSO và xác thực thành công |
| Identity resolution | Danh tính bên ngoài tương ứng với User nào trong Backstage? | Tài khoản IdP được ánh xạ thành user:default/linh.nguyen |
| Ownership | Ai chịu trách nhiệm với entity? | payments-api có owner là group:default/payments |
| Authorization | Người này có được thực hiện hành động cụ thể không? | Được đọc entity nhưng không được xóa hoặc chạy template production |

~~~mermaid
flowchart TD
  Person["Người dùng"] --> Auth["Authentication<br/>Xác thực danh tính"]
  Auth --> Resolve["Identity resolution<br/>Ánh xạ User / Group"]
  Resolve --> Principal["Principal và credentials"]
  Catalog["Software Catalog<br/>owner, memberOf, relations"] --> Context["Resource context"]
  Principal --> Policy["Authorization policy"]
  Context --> Policy
  Request["Action + resource<br/>read / create / delete / deploy"] --> Policy
  Policy --> Decision["ALLOW / DENY / CONDITIONAL"]
  Decision --> Backend["Backend thực thi hoặc từ chối"]
~~~

Các lớp có liên hệ với nhau nhưng không thể thay thế nhau. Authentication thành công không có nghĩa người dùng được phép làm mọi việc. User là owner của một component không có nghĩa họ đã đăng nhập đúng danh tính. Group được ghi trong Catalog không tự tạo ra permission cho plugin.

## 3. Ownership metadata trong Software Catalog

### 3.1. Trường spec.owner

Trong descriptor format của Catalog, trường spec.owner thường tham chiếu đến một User hoặc Group chịu trách nhiệm với entity.

Ví dụ một component thuộc Group Payments:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Một API có thể có owner riêng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
~~~

Catalog có thể tạo các relation tương ứng:

- ownedBy: entity hiện tại thuộc trách nhiệm của User hoặc Group.
- ownerOf: User hoặc Group sở hữu entity.

Những relation này hỗ trợ khám phá, hiển thị owner, lọc danh sách và điều hướng giữa entity với nhóm phụ trách.

### 3.2. Entity User và Group

Group có thể được mô tả bằng descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Đội phát triển nền tảng thanh toán
spec:
  type: team
  profile:
    displayName: Payments
    email: payments@example.internal
  children: []
~~~

User có thể tham chiếu tới Group mà họ là thành viên:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
    email: linh.nguyen@example.internal
  memberOf:
    - group:default/payments
~~~

Các quan hệ tổ chức thường có:

| Field | Ý nghĩa |
| --- | --- |
| Group spec.children | Các nhóm con trực tiếp |
| User/Group spec.memberOf | Nhóm mà user hoặc group là thành viên |
| Entity spec.owner | User hoặc Group chịu trách nhiệm cho entity |

Mô hình tổ chức giúp portal biết user thuộc nhóm nào và component thuộc nhóm nào. Tuy nhiên, dữ liệu membership phải được đồng bộ và kiểm soát từ nguồn đáng tin cậy. Nếu ai cũng có thể tự khai báo mình là thành viên của Group Payments trong một file YAML không được review, mọi policy dựa trên membership có thể bị thao túng.

### 3.3. Owner không nhất thiết là một người trực tiếp thao tác

Một component thường được sở hữu bởi Group để trách nhiệm không phụ thuộc vào một cá nhân. Nhóm có thể thay đổi thành viên theo thời gian trong khi owner của component vẫn ổn định.

Trong các trường hợp khác, một entity có thể thuộc về một User cụ thể. Lựa chọn User hay Group cần phản ánh mô hình vận hành của tổ chức:

- Dùng Group khi trách nhiệm thuộc về một đội.
- Dùng User khi trách nhiệm thật sự gắn với một cá nhân.
- Dùng owner nhất quán cho các entity cùng thuộc một service/system.
- Có quy trình review khi chuyển owner, đặc biệt với entity production hoặc tích hợp nhạy cảm.

Không gán một nhóm rộng như platform-admins làm owner mặc định cho mọi component chỉ để tránh entity thiếu owner. Điều đó làm mất giá trị thông tin trách nhiệm.

## 4. Authentication và identity resolution

### 4.1. Authentication xác minh người dùng

Authentication xác định người dùng đã chứng minh danh tính với hệ thống hay chưa. Backstage có thể tích hợp với các nhà cung cấp đăng nhập và hệ thống SSO của tổ chức.

Luồng khái quát:

1. Người dùng mở portal.
2. Backstage chuyển người dùng tới identity provider hoặc cơ chế đăng nhập được cấu hình.
3. Identity provider xác thực thông tin đăng nhập và trả kết quả.
4. Backstage thiết lập danh tính/credentials cho phiên làm việc.
5. Request tiếp theo có thể được xác định là đến từ principal đã đăng nhập.

Cần phân biệt token đăng nhập của người dùng với token tích hợp máy chủ. Token người dùng đại diện cho danh tính và quyền của người dùng trong một ngữ cảnh; Git provider token hoặc service credential có thể đại diện cho workload. Không sử dụng một loại token thay cho loại còn lại.

### 4.2. Identity resolution ánh xạ danh tính sang entity User

Sau khi xác thực, Backstage cần biết principal tương ứng với entity User nào. Sign-in resolver thực hiện việc ánh xạ này theo cấu hình của provider.

Ví dụ danh tính bên ngoài:

~~~text
IdP subject: 00u12345
Email: linh.nguyen@example.internal
Username: linh.nguyen
~~~

Có thể được ánh xạ tới:

~~~text
user:default/linh.nguyen
~~~

Định danh bên ngoài và entity reference trong Catalog không nhất thiết giống nhau. Resolver phải dùng thuộc tính ổn định và quy tắc được tổ chức phê duyệt; không nên chỉ tin một trường email do người dùng tự khai báo nếu email đó không được xác minh.

Các nguyên tắc:

- Ưu tiên subject hoặc identifier ổn định do IdP cấp.
- Kiểm tra domain/email đã xác minh khi dùng làm điều kiện ánh xạ.
- Không để một người tự chọn một User entity khác bằng cách sửa dữ liệu client.
- Tránh ánh xạ nhiều tài khoản khác nhau vào cùng một principal nếu không có chủ đích.
- Có quy trình xử lý đổi username, đổi email, nhân sự nghỉ việc và tài khoản bị khóa.

### 4.3. Đồng bộ User/Group không phải là đăng nhập

Catalog provider có thể nhập User và Group từ LDAP, Microsoft Entra ID, GitHub organization hoặc nguồn danh tính khác. Provider chịu trách nhiệm cập nhật các entity tổ chức theo chu kỳ hoặc theo sự kiện mà tích hợp hỗ trợ.

Đây là một luồng khác với sign-in resolver:

| Thành phần | Trách nhiệm |
| --- | --- |
| Sign-in provider/resolver | Xác thực và ánh xạ người dùng đang đăng nhập thành principal/User |
| Organization entity provider | Đồng bộ User, Group và membership vào Catalog |
| Software Catalog | Lưu entity và quan hệ tổ chức để các plugin có thể tra cứu |
| Permission policy | Quyết định principal được làm gì với tài nguyên nào |

Nếu user đăng nhập thành công nhưng User entity không được đồng bộ, các policy cần thông tin Catalog có thể không đánh giá được điều kiện owner/membership như dự kiến. Nếu Group đã tồn tại trong Catalog nhưng sign-in resolver ánh xạ sai User, membership đúng vẫn không giúp policy nhận diện principal chính xác.

## 5. Authorization và Permission Framework

Authorization trả lời câu hỏi một principal có được phép thực hiện một hành động cụ thể hay không. Backstage cung cấp Permission Framework để plugin khai báo permission và backend đánh giá quyết định.

Một quyết định truy cập nên xét tối thiểu:

- Principal: ai đang yêu cầu?
- Permission/action: muốn đọc, tạo, cập nhật, xóa hay thực thi?
- Resource: thao tác trên entity, template, task hoặc tài nguyên nào?
- Context: trạng thái, môi trường, owner, membership hoặc điều kiện bổ sung nào liên quan?

~~~mermaid
flowchart LR
  Principal["Principal<br/>user:default/linh.nguyen"]
  Permission["Permission<br/>catalog.entity.delete"]
  Resource["Resource<br/>component:default/payments-api"]
  Context["Context<br/>environment, owner, membership"]
  Eval["Permission policy / evaluator"]
  Result{"Decision"}
  Principal --> Eval
  Permission --> Eval
  Resource --> Eval
  Context --> Eval
  Eval --> Result
  Result -->|"ALLOW"| Allow["Cho phép"]
  Result -->|"DENY"| Deny["Từ chối"]
  Result -->|"CONDITIONAL"| Cond["Áp dụng điều kiện<br/>trên resource"]
~~~

Permission Framework cho phép plugin khai báo permission, permission policy quyết định kết quả và plugin/backend tích hợp enforcement tại điểm thực thi. Một permission có thể áp dụng cho một hành động cụ thể hoặc cho một resource type.

### 5.1. Permission không chỉ là tên role

Tên role như developer, maintainer, platform-admin là cách tổ chức nhóm quyền ở tầng policy/RBAC. Permission Framework cần biết hành động cụ thể đang được yêu cầu.

Ví dụ ma trận:

| Permission | Resource | Ý nghĩa |
| --- | --- | --- |
| Catalog entity read | Component hoặc API | Xem metadata entity |
| Catalog entity create | Catalog entity | Đăng ký/tạo entity theo quyền được cấp |
| Catalog entity delete | Catalog entity | Xóa entity khỏi Catalog |
| Scaffolder task create | Template/task | Bắt đầu một lần chạy template |
| Scaffolder action execute | Action | Cho phép thực thi action được bảo vệ |
| Custom deploy permission | Service/environment | Yêu cầu triển khai tới môi trường cụ thể |

Không phải tất cả plugin đều dùng chung một permission. Plugin phải khai báo và kiểm tra quyền mà hành động của nó yêu cầu. Quyền đọc một entity không tự cấp quyền chạy template hoặc deploy service đó.

### 5.2. Allow, deny và conditional

Permission policy có thể đưa ra các kiểu quyết định:

- **ALLOW:** cho phép request theo permission được hỏi.
- **DENY:** từ chối request.
- **CONDITIONAL:** cho phép khi một điều kiện trên resource được thỏa mãn; plugin cần hỗ trợ và áp dụng điều kiện đó.

Conditional authorization hữu ích khi policy phụ thuộc vào thuộc tính của entity. Ví dụ, một user có thể đọc component nếu thuộc Group owner của component, hoặc một maintainer chỉ được deploy service do đội mình sở hữu vào môi trường staging.

Một điều kiện không được thực thi ở backend thì không tạo ra bảo vệ thực tế. Nếu plugin chỉ nhận conditional decision mà vẫn trả toàn bộ dữ liệu, policy đó đã bị bỏ qua. Vì vậy, cần xác minh resource permission integration của plugin có thực sự áp dụng rule trước khi trả dữ liệu hoặc thực thi hành động.

### 5.3. Owner có thể là đầu vào của policy, nhưng không phải policy

Một tổ chức có thể chọn quy tắc:

- Thành viên của Group owner được đọc chi tiết component.
- Chỉ maintainer của Group owner được sửa metadata.
- Chỉ platform team được thay đổi cấu hình tích hợp.
- Chỉ nhóm release được deploy production.
- Security team có quyền audit metadata nhưng không nhất thiết được sửa cấu hình service.

Đây là các quy tắc do tổ chức định nghĩa trong permission policy hoặc hệ thống RBAC. Owner relation cung cấp dữ liệu để policy đánh giá; nó không tự sinh ra các quy tắc trên.

Ví dụ cùng một owner:

~~~yaml
spec:
  owner: group:default/payments
~~~

Có thể áp dụng chính sách như sau:

| Người yêu cầu | Hành động | Kết quả theo policy ví dụ |
| --- | --- | --- |
| Thành viên Payments | Đọc metadata | ALLOW |
| Thành viên Payments | Sửa metadata | ALLOW nếu có role maintainer |
| Thành viên Payments | Deploy production | Chỉ ALLOW nếu có role release |
| Thành viên nhóm khác | Đọc metadata công khai | ALLOW |
| Thành viên nhóm khác | Xóa entity | DENY |
| Platform administrator | Thay đổi cấu hình tích hợp | ALLOW theo quyền quản trị riêng |

Bảng này là một policy ví dụ, không phải hành vi mặc định được Backstage tự áp dụng.

## 6. Permission Policy và backend enforcement

### 6.1. Permission được khai báo bởi plugin

Plugin có thể khai báo permission để mô tả các hành động được bảo vệ. Ví dụ minh họa dưới đây thể hiện ý tưởng khai báo permission đọc trạng thái triển khai:

~~~typescript
const deploymentReadPermission = createPermission({
  name: 'platform.deployment.read',
  attributes: {
    action: 'read',
  },
});
~~~

Đây là ví dụ cấu trúc khái niệm; import, đăng ký permission và kiểu dữ liệu cụ thể cần theo package/API của phiên bản Backstage đang dùng.

Permission cần có tên ổn định, mô tả rõ hành động và resource type nếu plugin hỗ trợ resource-based permission. Tránh tạo một permission chung chung như platform.admin cho nhiều thao tác không liên quan.

### 6.2. Policy đánh giá request

Permission policy nhận permission được hỏi và thông tin principal, sau đó đưa ra decision. Ví dụ giả mã:

~~~typescript
async function evaluate(request, principal) {
  if (request.permission.name === 'platform.deployment.read') {
    if (principal.groups.includes('group:default/platform')) {
      return { result: 'ALLOW' };
    }
    return { result: 'DENY' };
  }

  return { result: 'DENY' };
}
~~~

Đây là giả mã để giải thích logic, không phải implementation có thể copy nguyên vào Backstage. Trong ứng dụng thực tế, policy cần dùng principal/credentials do Backstage cung cấp, chuẩn hóa entity reference và xử lý lỗi khi dữ liệu identity hoặc group membership không sẵn sàng.

Một policy production cần trả lời:

- Ai có thể thay đổi policy và review thay đổi đó?
- Nguồn nào xác nhận membership của Group?
- Điều gì xảy ra khi principal không có User entity?
- Có quyền nào áp dụng theo environment hoặc resource type không?
- Làm sao audit quyết định ALLOW/DENY?
- Làm sao kiểm thử trường hợp bị từ chối?

### 6.3. Backend phải kiểm tra quyền tại điểm thực thi

Frontend có thể ẩn nút hoặc menu nếu người dùng không có quyền. Điều đó cải thiện trải nghiệm, nhưng không phải ranh giới bảo mật. Người dùng vẫn có thể gọi API trực tiếp bằng curl, script hoặc DevTools.

Backend cần thực hiện authorization trước khi:

- trả dữ liệu nhạy cảm;
- sửa entity hoặc metadata;
- khởi tạo Scaffolder task;
- chạy action có side effect;
- truy cập secret hoặc gọi hệ thống ngoài;
- thực hiện deployment hoặc thay đổi hạ tầng.

Ví dụ luồng xử lý:

~~~text
HTTP request
   |
   v
Authenticate request
   |
   v
Resolve principal
   |
   v
Load resource context
   |
   v
Authorize permission
   |
   +---- DENY ------> Return forbidden
   |
   +---- ALLOW -----> Execute operation
   |
   +---- CONDITIONAL -> Evaluate resource rule
                         |
                         +-- pass --> Execute
                         +-- fail --> Return forbidden
~~~

Không chỉ kiểm tra permission ở một route UI rồi giả định các endpoint backend khác được bảo vệ. Mọi entry point có thể thực hiện cùng một hành động phải được kiểm tra theo chính sách nhất quán.

## 7. Áp dụng vào Catalog, Software Templates và DevOps integrations

### 7.1. Đọc entity Catalog

Một tổ chức có thể cho mọi nhân viên đọc tên, mô tả và owner của component, nhưng chỉ cho thành viên đội sở hữu xem một số metadata vận hành.

Ví dụ:

- Metadata công khai nội bộ: name, description, lifecycle, owner.
- Metadata giới hạn: annotation nội bộ, thông tin vận hành hoặc liên kết tới hệ thống hạn chế.
- Thao tác quản trị: đăng ký, thay đổi hoặc xóa entity.

Cần phân biệt permission đọc entity với quyền truy cập hệ thống đích mà entity liên kết tới. Catalog hiển thị URL tới dashboard không tự cấp quyền vào dashboard đó.

### 7.2. Software Templates

Template tạo repository hoặc tài nguyên hạ tầng có thể gây side effect. Không dùng owner của entity template làm điều kiện duy nhất để quyết định ai được chạy template.

Có thể thiết kế các mức quyền:

| Hành động | Kiểm soát nên có |
| --- | --- |
| Xem template | Permission đọc template |
| Tạo repository thử nghiệm | Permission tạo task và giới hạn tổ chức/repository |
| Chạy action tạo hạ tầng | Permission action, allowlist và credential scope |
| Tạo production resource | Role riêng, approval hoặc workflow có kiểm soát |
| Xem log task | Permission đọc task và kiểm soát dữ liệu nhạy cảm |

Một người có thể đọc template nhưng không được chạy template. Một người có thể chạy template tạo repository nhưng không được thực thi action cấp quyền quản trị cloud. Mỗi hành động nhạy cảm cần kiểm soát riêng.

### 7.3. Tích hợp CI/CD và Kubernetes

Giả sử component payments-api thuộc Group Payments. Plugin triển khai có thể dùng owner làm một thuộc tính để xác định đội chịu trách nhiệm, nhưng vẫn cần policy riêng:

- Developer có thể xem trạng thái pipeline.
- Maintainer có thể khởi động deployment staging.
- Release manager có thể yêu cầu deployment production.
- Platform administrator có thể thay đổi cấu hình cluster.
- Security auditor có thể xem audit record.

Backend phải xác định target environment và resource chính xác, rồi đánh giá permission tương ứng. Không tin environment, entity reference hoặc role do frontend gửi lên nếu backend chưa xác thực và kiểm tra.

## 8. Thiết kế mô hình User/Group đáng tin cậy

Permission policy dựa trên owner hoặc membership chỉ chính xác khi dữ liệu tổ chức được quản trị tốt.

### 8.1. Chọn nguồn sự thật cho tổ chức

Nguồn danh tính thường gồm:

- Identity provider/SSO: xác thực người dùng và cung cấp subject.
- HR directory hoặc directory service: thông tin nhân sự và nhóm.
- LDAP/SCIM: đồng bộ User, Group và membership.
- Git provider organization: nhóm phát triển hoặc team theo repository.
- Catalog descriptors: metadata được khai báo và review trong Git.

Không để nhiều nguồn cùng ghi đè một trường owner hoặc membership mà không có quy tắc ưu tiên. Cần xác định ai sở hữu dữ liệu User/Group và cách xử lý khi nguồn không đồng bộ.

### 8.2. Quản lý membership

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
  members:
    - linh.nguyen
    - minh.tran
~~~

Cấu trúc field chính xác cho Group/User và cách provider tạo membership cần tuân theo descriptor format hoặc provider tương ứng. Khi dùng organization provider, membership có thể được tạo từ nguồn ngoài thay vì duy trì bằng tay trong YAML.

Cần có quy trình:

1. Khi nhân sự gia nhập đội, cập nhật membership ở nguồn có thẩm quyền.
2. Đồng bộ thay đổi vào Catalog.
3. Xác minh user được ánh xạ đúng principal.
4. Kiểm tra permission policy sử dụng membership mới.
5. Khi nhân sự chuyển đội hoặc nghỉ việc, thu hồi membership và session/token theo quy trình IdP.
6. Kiểm tra quyền cũ không còn được cấp sau khi đồng bộ.

### 8.3. Tránh stale ownership và stale membership

Một entity có owner không tồn tại, Group không còn thành viên hoặc User không còn hoạt động sẽ làm giảm chất lượng dữ liệu và có thể ảnh hưởng quyết định authorization.

Các kiểm tra nên có:

- Owner reference phải trỏ tới entity User/Group tồn tại.
- Group owner phải có ít nhất một người hoặc quy trình chịu trách nhiệm.
- Membership phải được đồng bộ định kỳ.
- Tài khoản bị disable ở IdP phải bị xử lý trong Backstage.
- Chuyển owner cần review và ghi lại lịch sử.
- Permission policy không được coi dữ liệu thiếu là quyền mặc định.

## 9. Ví dụ thiết kế policy cho một portal

Giả sử tổ chức có ba nhóm:

- Payments: phát triển dịch vụ thanh toán.
- Platform: vận hành portal và nền tảng triển khai.
- Security: kiểm soát chính sách và audit.

Một ma trận quyền đơn giản:

| Principal/Role | Đọc Catalog | Sửa metadata owner | Chạy template dev | Deploy staging | Deploy production |
| --- | --- | --- | --- | --- | --- |
| Nhân viên nội bộ | Có | Không | Có, theo allowlist | Không | Không |
| Payments maintainer | Có | Có với component Payments | Có | Có với service Payments | Không |
| Platform operator | Có | Có theo phạm vi hỗ trợ | Có | Có | Có theo quy trình release |
| Security auditor | Có | Không | Không | Không | Không |
| External guest | Theo allowlist | Không | Không | Không | Không |

Ma trận là ví dụ để thảo luận; chính sách thật cần dựa trên phân loại dữ liệu, yêu cầu kiểm soát và quy trình phê duyệt của tổ chức.

### 9.1. Ví dụ quyết định theo owner và action

Một policy có thể sử dụng các yếu tố:

~~~text
ALLOW catalog.entity.read
  WHEN entity.visibility = internal

ALLOW catalog.entity.update
  WHEN principal is maintainer of entity.owner

ALLOW deployment.staging
  WHEN principal is release-member of entity.owner

ALLOW deployment.production
  WHEN principal has production-release role
   AND approval is valid

DENY all unmatched sensitive actions
~~~

Đây là policy minh họa, không phải cú pháp cấu hình Backstage. Nó cho thấy owner là một đầu vào để xác định phạm vi tài nguyên; quyền thực thi còn phụ thuộc role, action, environment và approval.

### 9.2. Quyền theo entity và permission conditions

Với resource-based permission, plugin có thể cần đánh giá điều kiện trên entity thay vì chỉ quyết định ALLOW/DENY cho toàn bộ loại tài nguyên. Ví dụ, policy có thể cho phép đọc entity nếu người yêu cầu thuộc Group owner.

Để làm được điều đó:

1. Plugin khai báo permission và resource type.
2. Backend tích hợp permission framework với resource authorization.
3. Policy trả decision phù hợp, có thể là conditional.
4. Plugin cung cấp resource data và áp dụng condition trước khi trả kết quả.
5. Kiểm thử cả entity có owner phù hợp, owner khác, owner thiếu và principal chưa được ánh xạ.

Không phải mọi plugin đều hỗ trợ conditional permission. Nếu plugin chỉ hỗ trợ permission mức action, cần thiết kế enforcement phù hợp hoặc mở rộng integration thay vì giả định condition tự được áp dụng.

## 10. Kiểm thử và audit quyết định authorization

Một policy tốt phải được kiểm tra cả trường hợp cho phép và từ chối. Chỉ test một user admin có thể tạo cảm giác mọi thứ hoạt động trong khi policy vô tình cấp quyền quá rộng.

### 10.1. Ma trận test

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User đăng nhập hợp lệ, thuộc Group owner | Quyền theo role và action được cấp |
| User đăng nhập hợp lệ, không thuộc Group owner | Chỉ có quyền chung được policy cho phép |
| User không có User entity trong Catalog | Không được mặc định nhận quyền owner |
| Entity thiếu owner | Không cấp quyền owner-based |
| Owner reference sai hoặc Group không tồn tại | Báo lỗi dữ liệu; không suy đoán owner |
| User đã rời Group | Quyền dựa trên membership cũ bị thu hồi sau khi đồng bộ theo policy |
| User gọi API trực tiếp dù UI ẩn nút | Backend vẫn từ chối nếu thiếu permission |
| Template có action nhạy cảm | Action được kiểm tra quyền riêng |
| User có quyền staging nhưng không có production | Deployment production bị từ chối |
| Permission service không sẵn sàng | Xử lý theo chính sách fail-safe của tổ chức, không bypass kiểm tra |

### 10.2. Audit log

Khi ghi nhận một quyết định authorization, nên lưu đủ ngữ cảnh để điều tra:

- principal hoặc subject đã được xác thực;
- permission/action được yêu cầu;
- resource reference và environment;
- decision ALLOW/DENY/CONDITIONAL;
- policy version hoặc rule identifier nếu có;
- request/correlation ID;
- thời điểm và kết quả thực thi.

Không ghi access token, refresh token, password, cookie hoặc secret vào audit log. Cần giới hạn người có quyền đọc log và có chính sách lưu giữ phù hợp.

### 10.3. Theo dõi thay đổi ownership

Khi owner thay đổi từ Group A sang Group B, cần biết:

- Ai đề xuất và ai review thay đổi?
- Source of truth đã được cập nhật ở đâu?
- Catalog đã ingest owner mới chưa?
- Policy có dùng owner mới ngay sau refresh không?
- Nhóm cũ có còn quyền từ role hoặc membership độc lập không?
- Nhóm mới đã có người chịu trách nhiệm chưa?

Việc đổi owner metadata không tự thu hồi credential hoặc quyền ở Git provider, Kubernetes, cloud IAM và CI/CD. Các hệ thống đó có thể cần cập nhật riêng.

## 11. Bài thực hành: owner không cấp quyền deploy production

### Mục tiêu

Mô hình hóa một component thuộc Group Payments và thiết kế policy sao cho thành viên nhóm có thể xem thông tin, nhưng chỉ người có vai trò release mới được deploy production.

### Bước 1 — Tạo entity và tổ chức

Tạo Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
~~~

Tạo Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Tạo User entity và membership từ nguồn tổ chức đáng tin cậy. Không cho người dùng tự sửa membership để nhận quyền.

### Bước 2 — Xác thực và ánh xạ identity

- Cấu hình sign-in provider theo môi trường lab.
- Xác định resolver ánh xạ danh tính đã xác thực sang user:default/...
- Kiểm tra user đăng nhập được ánh xạ tới đúng User entity.
- Đồng bộ Group Payments và membership vào Catalog.
- Kiểm tra relation membership và owner.

### Bước 3 — Định nghĩa quyền

Tạo các quyền minh họa:

- Đọc metadata component.
- Sửa metadata component.
- Tạo Scaffolder task.
- Deploy staging.
- Deploy production.

Xây dựng policy sử dụng principal, role và owner relation theo ma trận đã chọn. Quyền deploy production yêu cầu role release và approval hợp lệ; owner metadata một mình không đủ.

### Bước 4 — Enforcement ở backend

- Đặt permission check tại endpoint thực thi deployment.
- Xác định entity và environment từ dữ liệu đã xác thực/kiểm soát.
- Không tin role hoặc owner do frontend gửi.
- Trả lỗi từ chối phù hợp khi user thiếu permission.
- Chỉ gọi CI/CD hoặc Kubernetes sau khi authorization thành công.

### Bước 5 — Kiểm thử

Thử tối thiểu bốn trường hợp:

1. Thành viên Payments có quyền đọc nhưng không có role release: đọc được metadata, deploy production bị từ chối.
2. Payments release member: được phép deploy theo điều kiện policy.
3. User ngoài Payments: không được sửa metadata hoặc deploy service nếu policy không cấp quyền.
4. User đã rời Payments: sau khi membership đồng bộ, quyền dựa trên membership cũ không còn hiệu lực.

### Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Owner đúng | Catalog entity hiển thị owner Group Payments |
| Identity đúng | Principal đăng nhập ánh xạ đúng User entity |
| Membership đáng tin cậy | Group membership đến từ nguồn được quản trị |
| Policy phân biệt action | Read, update, staging và production có decision riêng |
| Backend enforcement | Gọi API trực tiếp vẫn bị từ chối khi thiếu permission |
| Owner không cấp quyền ngầm | Thành viên owner group không tự động có quyền deploy production |
| Audit hữu ích | Log có principal, permission, resource và decision, không có secret |

## 12. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| Có spec.owner nghĩa là có toàn quyền | Thành viên owner group có thể được cấp quá nhiều quyền | Owner chỉ mô tả trách nhiệm |
| Đăng nhập thành công nghĩa là được dùng mọi plugin | Authentication bị nhầm với authorization | Mỗi hành động cần permission phù hợp |
| User/Group trong Catalog tự tạo role | Membership và role bị đồng nhất | Role/policy là cấu hình quản trị quyền riêng |
| Ẩn nút trên frontend là đủ | API vẫn có thể bị gọi trực tiếp | Backend phải kiểm tra quyền |
| Tin group do client gửi lên | Người dùng có thể giả mạo membership | Lấy principal từ credentials đã xác thực và dữ liệu tổ chức đáng tin |
| Cho phép mọi request khi không tìm thấy owner | Thiếu metadata trở thành đường cấp quyền | Xử lý thiếu dữ liệu theo policy fail-safe |
| Owner đổi thì quyền cloud tự đổi | Quyền ở hệ thống ngoài vẫn có thể còn | Đồng bộ riêng Git, CI/CD, cloud và Kubernetes IAM |
| Dùng một permission cho mọi hành động | Khó kiểm soát và audit | Phân tách read, update, delete, execute, deploy |
| Conditional decision không được áp dụng | Plugin có thể trả dữ liệu bất kể điều kiện | Resource permission integration phải thực thi condition |
| Group membership không được đồng bộ | Policy đánh giá dựa trên dữ liệu cũ | Xác định nguồn sự thật và chu kỳ sync |

## 13. Checklist thiết kế ownership và authorization

- [ ] Mỗi entity quan trọng có owner là User hoặc Group hợp lệ.
- [ ] Owner phản ánh đội chịu trách nhiệm thực tế.
- [ ] User và Group được đồng bộ từ nguồn danh tính có thẩm quyền.
- [ ] Sign-in resolver ánh xạ đúng principal sang User entity.
- [ ] Không coi ownership relation là permission.
- [ ] Plugin khai báo permission cho từng hành động cần bảo vệ.
- [ ] Policy phân biệt read, create, update, delete, execute và deploy.
- [ ] Backend kiểm tra permission tại mọi endpoint có side effect hoặc dữ liệu hạn chế.
- [ ] Frontend permission check chỉ dùng để điều chỉnh trải nghiệm.
- [ ] Conditional permission chỉ dùng khi plugin thực sự áp dụng resource condition.
- [ ] Không cấp quyền mặc định khi thiếu principal, owner hoặc membership.
- [ ] Quyền production có điều kiện và approval riêng.
- [ ] Có test cho user ngoài nhóm, membership stale, owner thiếu và gọi API trực tiếp.
- [ ] Audit log không ghi token hoặc secret.
- [ ] Quy trình đổi owner và rời nhóm bao gồm cả Catalog, IdP và hệ thống DevOps liên quan.

## Tài liệu tham khảo

- [Backstage — Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc User, Group, Component và trường owner.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): quan hệ ownedBy, ownerOf và membership.
- [Backstage — Authentication](https://backstage.io/docs/auth/): xác thực, sign-in provider và identity resolver.
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/): permission, policy và cách tích hợp authorization.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): cách xây dựng policy đánh giá request.
- [Backstage — Permission Integration](https://backstage.io/docs/permissions/plugin-authors/01-setup/): khai báo permission và tích hợp enforcement trong plugin.

> **Lưu ý phiên bản:** API authentication, permission policy và plugin integration có thể thay đổi theo phiên bản Backstage. Ví dụ policy trong bài có phần giả mã để diễn tả nguyên tắc; hãy dùng package và API của phiên bản được repository khóa khi triển khai thực tế.
