# Mô hình hóa User và Group trong Backstage Software Catalog

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Để Catalog thể hiện đúng ai đang phát triển, vận hành và chịu trách nhiệm cho phần mềm, cần mô hình hóa con người và nhóm làm việc bằng hai loại entity quan trọng: **User** và **Group**.

User và Group không chỉ phục vụ hiển thị tên người và tên team. Chúng là các entity có định danh, quan hệ thành viên và liên kết ownership với Component, API, Resource, System hoặc Domain. Dữ liệu này còn có thể được dùng trong quy trình đăng nhập và permission framework, nếu ứng dụng cấu hình các cơ chế tương ứng.

Sau bài học, người học có thể:

- Phân biệt Catalog User, Group, danh tính xác thực và quyền truy cập.
- Viết descriptor cho User và Group.
- Mô hình hóa thành viên, nhóm con và quan hệ owner.
- Đồng bộ tổ chức từ identity provider hoặc nguồn dữ liệu bên ngoài.
- Liên kết danh tính đăng nhập với User entity trong Catalog.
- Quản lý thay đổi tổ chức, người dùng rời công ty và dữ liệu danh tính an toàn.

## 2. Phân biệt User, Group và danh tính xác thực

### User entity

**User** đại diện cho một người trong tổ chức theo góc nhìn Software Catalog. User entity có thể chứa tên hiển thị, email công việc, ảnh đại diện và quan hệ thành viên Group. User được tham chiếu trong Catalog bằng entity reference, ví dụ `user:default/alice.nguyen`.

### Group entity

**Group** đại diện cho một đơn vị tổ chức hoặc nhóm cộng tác, ví dụ Platform Engineering, SRE, Payments Team hoặc Developer Experience. Group có thể có thành viên là User và các Group con, nhờ đó Catalog biểu diễn được cấu trúc tổ chức.

### Danh tính xác thực (authentication identity)

Danh tính xác thực được tạo bởi hệ thống đăng nhập, chẳng hạn Microsoft Entra ID, Okta, GitHub hoặc một identity provider khác. Provider xác minh người dùng và trả về thông tin danh tính/session cho Backstage. Backstage cần ánh xạ danh tính đó tới một User entity trong Catalog thông qua **sign-in resolver**.

### Quyền truy cập (authorization)

Quyền truy cập xác định người dùng được phép thực hiện hành động nào, ví dụ xem entity, tạo template, sửa catalog location hoặc quản trị plugin. Việc một User là thành viên của Group không tự động cấp mọi quyền cho Group đó. Quyền phải được cấu hình bằng permission framework, policy và quy tắc của ứng dụng.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| User entity | Người này là ai trong Catalog? | `user:default/alice.nguyen` |
| Group entity | Người này thuộc nhóm nào? | `group:default/platform-engineering` |
| Authentication identity | Người dùng đã chứng minh danh tính bằng cách nào? | Tài khoản Entra ID hoặc GitHub đã xác thực |
| Sign-in resolver | Danh tính bên ngoài tương ứng User entity nào? | Ánh xạ subject/email đã xác minh tới User entity |
| Authorization | Người dùng được phép làm gì? | Được phép tạo template hoặc xem một nhóm entity |

Một người có thể có nhiều thông tin hồ sơ hoặc tài khoản ở hệ thống bên ngoài, nhưng trong Catalog cần một định danh User ổn định theo quy ước tổ chức. Không dùng token đăng nhập, mật khẩu hoặc session ID làm `metadata.name`.

## 3. Mô hình User entity

User descriptor thường dùng `kind: User`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
  namespace: default
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
    picture: https://avatars.example.com/alice-nguyen.png
  memberOf:
    - group:default/platform-engineering
~~~

Giải thích:

- `kind: User` xác định entity là một người dùng.
- `metadata.name` là định danh ổn định trong Catalog.
- `metadata.namespace` phân vùng định danh; nếu bỏ qua, Catalog dùng namespace mặc định `default`.
- `spec.profile.displayName` là tên hiển thị.
- `spec.profile.email` là email hồ sơ.
- `spec.profile.picture` là URL ảnh đại diện nếu tổ chức cho phép sử dụng.
- `spec.memberOf` biểu diễn các Group mà User là thành viên theo descriptor.

Entity reference đầy đủ:

~~~text
user:default/alice.nguyen
~~~

### Quy ước đặt tên User

Tên User nên:

- Ổn định và duy nhất trong namespace.
- Dựa trên định danh tổ chức có kiểm soát, chẳng hạn username/employee handle được đồng bộ từ identity source.
- Không phụ thuộc tên hiển thị có thể thay đổi khi người dùng đổi tên.
- Không chứa email/token hoặc dữ liệu cá nhân không cần thiết.

Ví dụ `alice.nguyen` có thể là username chuẩn nếu identity provider bảo đảm duy nhất và ổn định. Nếu username có thể đổi hoặc tái sử dụng, cần chọn immutable identifier từ nguồn danh tính và xây dựng quy tắc ánh xạ phù hợp.

## 4. Mô hình Group entity

Group descriptor dùng `kind: Group`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform-engineering@example.com
    picture: https://avatars.example.com/platform-team.png
  members:
    - user:default/alice.nguyen
    - user:default/bob.tran
~~~

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `metadata.name` | Định danh Group |
| `metadata.namespace` | Namespace của Group |
| `spec.type` | Phân loại Group theo taxonomy tổ chức, ví dụ `team`, `department`, `business-unit` |
| `spec.profile.displayName` | Tên hiển thị |
| `spec.profile.email` | Email liên hệ chung nếu có |
| `spec.profile.picture` | Ảnh đại diện nếu có |
| `spec.members` | User hoặc Group con là thành viên theo mô hình descriptor |

Entity reference:

~~~text
group:default/platform-engineering
~~~

### Group không đồng nghĩa với System hoặc Domain

- **Group** mô tả tổ chức con người và trách nhiệm.
- **Domain** mô tả phạm vi nghiệp vụ.
- **System** mô tả một tập hợp phần mềm phối hợp trong một năng lực/sản phẩm.

Ví dụ Platform Engineering Group có thể sở hữu Backstage Portal System; Group là đơn vị chịu trách nhiệm, còn System là sản phẩm phần mềm mà nhóm duy trì.

## 5. Thành viên và cấu trúc nhóm

### 5.1. User thuộc Group

Membership có thể được khai báo từ phía Group bằng `spec.members`, hoặc từ phía User bằng `spec.memberOf` tùy cách tổ chức nguồn dữ liệu và API Catalog sử dụng. Hai cách biểu diễn mô tả cùng quan hệ thành viên theo hai góc nhìn:

~~~yaml
# Cách nhìn từ Group
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: sre
spec:
  type: team
  profile:
    displayName: Site Reliability Engineering
  members:
    - user:default/alice.nguyen
~~~

~~~yaml
# Cách nhìn từ User
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
  memberOf:
    - group:default/sre
~~~

Trong một tổ chức, hãy chọn nguồn sự thật cho membership và cách đồng bộ rõ ràng. Tránh để hai nguồn độc lập cùng ghi membership mà không có quy tắc ưu tiên, vì dữ liệu có thể mâu thuẫn. Khi provider quản lý Group/User, hãy theo contract của provider và phiên bản Catalog thay vì chỉnh entity đồng bộ bằng tay.

### 5.2. Group lồng nhau (nested groups)

Tổ chức có thể có Group cha và Group con. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: department
  profile:
    displayName: Engineering
  children:
    - group:default/platform-engineering
    - group:default/product-engineering
~~~

Group con có thể được khai báo với quan hệ cha tương ứng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
  parent: group:default/engineering
  members:
    - user:default/alice.nguyen
~~~

Trong Catalog, các quan hệ như `parentOf`/`childOf` và `hasMember`/`memberOf` giúp thể hiện cấu trúc. Nên duy trì một cách khai báo có thẩm quyền cho từng nguồn và bảo đảm dữ liệu cha/con nhất quán. Không tạo vòng lặp Group, ví dụ Engineering là cha của Platform Engineering nhưng Platform Engineering lại là cha của Engineering.

### 5.3. Group type là taxonomy của tổ chức

Giá trị `spec.type` không phải danh sách enum cố định cho mọi tổ chức. Nhóm có thể định nghĩa `team`, `department`, `business-unit`, `chapter` hoặc loại phù hợp với mô hình quản trị. Mỗi giá trị cần có định nghĩa rõ để tránh các biến thể đồng nghĩa như `squad`, `team`, `dev-team` được dùng tùy tiện.

## 6. Quan hệ User/Group với Software Catalog

User và Group tạo nền tảng cho ownership của các entity phần mềm. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-portal
  namespace: default
  title: Backstage Portal
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
  system: system:default/developer-platform
~~~

Trường `spec.owner` tham chiếu tới Group. Catalog có thể tạo relation ownership như `ownedBy` và quan hệ ngược `ownerOf`. Nhờ đó, người dùng có thể từ Group xem những Component mà nhóm chịu trách nhiệm.

Một Component cũng có thể được sở hữu trực tiếp bởi User nếu mô hình và chính sách tổ chức cho phép:

~~~yaml
spec:
  owner: user:default/alice.nguyen
~~~

Trong thực tế, nên ưu tiên Group làm owner cho dịch vụ được vận hành bởi team. User owner phù hợp với tài sản cá nhân hoặc trường hợp đặc biệt có người chịu trách nhiệm trực tiếp; cần quy định rõ cách chuyển giao khi người đó rời tổ chức.

### Các relation phổ biến

| Relation | Ý nghĩa |
| --- | --- |
| `memberOf` | User/Group là thành viên của Group |
| `hasMember` | Group có thành viên là User hoặc Group |
| `parentOf` | Group là cha của Group khác |
| `childOf` | Group là con của Group khác |
| `ownedBy` | Entity được sở hữu bởi User/Group |
| `ownerOf` | User/Group sở hữu entity |

Relation là kết quả Catalog suy ra từ các field/entity reference theo mô hình chuẩn. Không nên tự tạo annotation hoặc label để thay thế relation nếu đã có trường chuẩn.

## 7. Đồng bộ User và Group từ Identity Provider

Trong tổ chức thực tế, danh sách nhân viên và cấu trúc team thường được quản lý ở một hệ thống khác. Backstage có thể đồng bộ dữ liệu tổ chức vào Catalog bằng provider hoặc tích hợp phù hợp.

Nguồn dữ liệu có thể là:

- LDAP hoặc Active Directory.
- Microsoft Entra ID / Microsoft Graph.
- Okta hoặc hệ thống Identity Governance.
- SCM organization như GitHub/GitLab nếu tổ chức dùng nhóm ở đó làm nguồn quản lý.
- HRIS hoặc CMDB thông qua integration/provider nội bộ.

Không phải mọi nguồn đều có provider phù hợp sẵn trong mọi phiên bản Backstage. Cần kiểm tra plugin/provider tương thích, phạm vi dữ liệu hỗ trợ và cách nó quản lý entity.

### 7.1. Chọn nguồn sự thật

Trước khi cấu hình provider, thống nhất:

1. Hệ thống nào là nguồn chính thức cho User?
2. Hệ thống nào quản lý Group và cấu trúc cha/con?
3. Thuộc tính nào được đồng bộ: username, email, display name, picture, membership?
4. Bao lâu đồng bộ một lần và xử lý thay đổi theo cơ chế nào?
5. Ai có quyền sửa dữ liệu nguồn?
6. Điều gì xảy ra khi User bị vô hiệu hóa hoặc Group bị giải thể?

Nếu IdP quản lý danh tính và HRIS quản lý cơ cấu tổ chức, có thể cần hợp nhất dữ liệu qua provider riêng. Không để hai provider cùng sở hữu một User/Group mà không có quy tắc rõ.

### 7.2. Static YAML và provider

| Cách quản lý | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| YAML descriptor tĩnh | Nhóm nhỏ, dữ liệu ít thay đổi, cần review bằng Git | Phải cập nhật thủ công; dễ stale khi tổ chức thay đổi |
| Identity/SCM provider | Nhiều User/Group, cần đồng bộ tự động | Cần credential, quyền truy cập, mapping và giám sát provider |
| Provider nội bộ | Dữ liệu đến từ HRIS/CMDB hoặc hệ thống đặc thù | Cần phát triển và vận hành integration |

Với YAML tĩnh, cần đăng ký location chứa User/Group descriptors và bảo đảm Catalog cho phép các kind tương ứng. Với provider, cấu hình thường nằm trong backend config và phải bảo vệ credential. Không đặt token provider trong descriptor.

### 7.3. Mapping thuộc tính

Ví dụ mapping ở mức khái niệm:

| Identity source | Catalog User |
| --- | --- |
| Immutable subject/employee handle | `metadata.name` theo quy ước |
| Preferred display name | `spec.profile.displayName` |
| Verified work email | `spec.profile.email` |
| Avatar URL được phép chia sẻ | `spec.profile.picture` |
| Team membership | `spec.memberOf` hoặc Group `spec.members` theo nguồn sự thật |

Không nên lấy email làm định danh duy nhất nếu email có thể thay đổi hoặc tái sử dụng. Email vẫn hữu ích để hiển thị hoặc mapping nếu đã xác minh và duy nhất, nhưng một identifier bất biến từ nguồn danh tính thường ổn định hơn.

## 8. Liên kết đăng nhập với User entity

### 8.1. Authentication không tự tạo quyền Catalog

Luồng đăng nhập có thể tóm tắt:

~~~mermaid
sequenceDiagram
  actor User as Người dùng
  participant Portal as Backstage
  participant IdP as Identity Provider
  participant Resolver as Sign-in Resolver
  participant Catalog as Software Catalog
  User->>Portal: Bắt đầu đăng nhập
  Portal->>IdP: Chuyển sang xác thực
  IdP-->>Portal: Trả thông tin danh tính đã xác thực
  Portal->>Resolver: Ánh xạ danh tính sang Catalog User
  Resolver->>Catalog: Tìm/kiểm tra User entity
  Catalog-->>Resolver: User entity reference
  Resolver-->>Portal: Sign-in identity
  Portal-->>User: Phiên đăng nhập
~~~

**Sign-in resolver** quyết định danh tính từ provider tương ứng với User entity nào. Ví dụ, resolver có thể dùng immutable subject hoặc email công việc đã xác minh để tìm User. Resolver phải tránh ánh xạ mơ hồ; nếu không tìm thấy User hoặc có nhiều kết quả, nên từ chối đăng nhập hoặc xử lý theo quy trình provisioning đã được phê duyệt.

### 8.2. Quy tắc resolver an toàn

- Ưu tiên identifier ổn định, duy nhất do IdP cung cấp.
- Nếu dùng email, chỉ dùng email đã xác minh và có quy tắc uniqueness rõ.
- Không cho phép người dùng tự chọn bất kỳ User entity nào để gắn vào phiên đăng nhập.
- Không dùng display name làm khóa định danh.
- Không bật cơ chế cho phép đăng nhập khi User không tồn tại trong Catalog nếu chưa có lý do và kiểm soát phù hợp.
- Kiểm tra người dùng đã bị disable ở IdP; việc xóa User entity khỏi Catalog không thay thế việc thu hồi quyền đăng nhập.

Tên và API cụ thể của resolver phụ thuộc auth provider và phiên bản Backstage. Khi triển khai, dùng resolver được provider hỗ trợ và cấu hình theo tài liệu phiên bản hiện hành.

### 8.3. User entity không lưu thông tin xác thực

Catalog User mô tả hồ sơ và quan hệ tổ chức. Mật khẩu, refresh token, access token, MFA secret và session credential thuộc hệ thống xác thực/secret management, không được lưu trong User descriptor hoặc Catalog metadata.

## 9. Ownership, membership và permission

Ba khái niệm này có liên quan nhưng không thay thế nhau:

- **Membership:** Alice là thành viên của Platform Engineering.
- **Ownership:** Platform Engineering chịu trách nhiệm cho Backstage Portal.
- **Permission:** Alice hoặc nhóm được phép tạo Software Template, sửa location hoặc thực hiện hành động nào đó.

Một Group membership có thể là đầu vào để permission policy xác định quyền. Tuy nhiên, Backstage cần cấu hình permission framework và policy tương ứng. Không nên giả định chỉ cần thêm User vào Group là người đó tự động có quyền quản trị Catalog hoặc đọc mọi dữ liệu.

### Ví dụ quyền theo vai trò

| Nhóm | Trách nhiệm | Quyền có thể được cấp |
| --- | --- | --- |
| Platform Engineering | Vận hành Backstage và Catalog | Quản lý plugin/config hoặc location theo policy |
| Service Owners | Chịu trách nhiệm Component | Cập nhật metadata và tài liệu của dịch vụ |
| Developers | Tạo và sử dụng dịch vụ | Xem Catalog, chạy template được phép |
| Security | Quản trị tiêu chuẩn bảo mật | Review policy và metadata classification |

Đây là mô hình tham khảo. Quyền thực tế cần được xác định theo nguyên tắc least privilege, cấu hình permission framework và khả năng của từng plugin.

## 10. Quản lý thay đổi User và Group

### 10.1. Người dùng đổi tên hoặc email

Nếu display name hoặc email thay đổi, cập nhật profile từ nguồn sự thật. Giữ nguyên `metadata.name` nếu định danh Catalog vẫn đại diện cùng một người. Nếu buộc phải đổi identifier, cần migration các reference, resolver và dữ liệu ownership liên quan.

### 10.2. Người dùng chuyển team

1. Cập nhật membership trong nguồn tổ chức.
2. Đồng bộ provider hoặc cập nhật descriptor.
3. Kiểm tra relation `memberOf`/`hasMember` đã thay đổi.
4. Xác minh permission policy phản ánh membership mới.
5. Kiểm tra các Component do User sở hữu trực tiếp và chuyển owner sang Group/người thay thế nếu cần.

### 10.3. Người dùng rời tổ chức

- Vô hiệu hóa tài khoản và thu hồi session/credential tại IdP theo quy trình offboarding.
- Chuyển giao các entity do User sở hữu trực tiếp.
- Gỡ membership trong Group.
- Đồng bộ hoặc loại bỏ User entity theo chính sách lưu giữ và nguồn quản lý.
- Kiểm tra các quyền được cấp qua membership không còn hiệu lực.

Không chỉ xóa User khỏi Catalog mà bỏ qua IdP; điều đó không đảm bảo người dùng mất khả năng đăng nhập. Ngược lại, không xóa entity ngay khi tài khoản bị disable nếu tổ chức cần lưu dấu vết ownership/audit hoặc còn reference cần chuyển giao.

### 10.4. Group đổi tên, tách hoặc hợp nhất

Group name là một phần entity reference. Đổi tên Group có thể ảnh hưởng tới:

- `spec.owner` của Component, API, Resource và System.
- Membership của User.
- Group cha/con.
- Permission policy tham chiếu Group.
- Template hoặc automation dùng entity reference.

Hãy ưu tiên giữ định danh ổn định khi chỉ đổi display name. Nếu tách/hợp nhất Group, lập kế hoạch chuyển membership, owner reference và policy trước khi xóa Group cũ.

## 11. Ví dụ mô hình tổ chức cho DEVOPS_BACKSTAGE

Giả sử Developer Platform có một department và hai team:

~~~mermaid
flowchart TD
  Eng["Group: engineering"]
  Platform["Group: platform-engineering"]
  SRE["Group: sre"]
  Alice["User: alice.nguyen"]
  Bob["User: bob.tran"]
  Portal["Component: backstage-portal"]
  Eng -->|"parentOf"| Platform
  Eng -->|"parentOf"| SRE
  Platform -->|"hasMember"| Alice
  SRE -->|"hasMember"| Bob
  Portal -->|"ownedBy"| Platform
~~~

Các entity có thể được khai báo bằng các descriptor riêng. Ví dụ Group cấp cao:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: department
  profile:
    displayName: Engineering
  children:
    - group:default/platform-engineering
    - group:default/sre
~~~

Group Platform Engineering:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
  parent: group:default/engineering
  members:
    - user:default/alice.nguyen
~~~

User Alice:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
~~~

Component Backstage Portal:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
~~~

Khi các entity được ingest và reference resolve thành công, Catalog có thể hiển thị Alice là thành viên của Platform Engineering và Platform Engineering là owner của Backstage Portal.

## 12. Bảo mật và quyền riêng tư

User và Group metadata thường được nhiều người dùng portal truy cập. Chỉ lưu thông tin cần thiết cho khám phá và trách nhiệm:

- Dùng email công việc nếu được tổ chức cho phép; tránh đồng bộ số điện thoại cá nhân, địa chỉ nhà hoặc dữ liệu HR nhạy cảm.
- Chỉ dùng ảnh đại diện từ nguồn tin cậy và được phép chia sẻ.
- Không đưa password, token, MFA secret, private key hoặc session credential vào descriptor.
- Bảo vệ credential của provider bằng secret manager/environment của backend.
- Giới hạn quyền đọc/sửa location và provider config theo permission.
- Không coi Group membership là ranh giới bảo mật duy nhất; xác thực và phân quyền phải được thiết kế riêng.
- Khi offboarding, thu hồi quyền ở IdP và các hệ thống ngoài Backstage.

Nếu Catalog hiển thị email hoặc ảnh đại diện, cần xem xét đối tượng người xem và chính sách dữ liệu nội bộ. Không phải mọi thuộc tính có sẵn từ IdP đều nên được đồng bộ sang developer portal.

## 13. Chẩn đoán lỗi User/Group

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| User không xuất hiện | Descriptor chưa được đăng ký hoặc provider không đồng bộ | Kiểm tra location/provider, filter và processing status |
| Group không xuất hiện | Sai kind/schema hoặc nguồn identity không phát hiện Group | Kiểm tra Group descriptor/provider mapping |
| User không có Group | Membership không được khai báo hoặc sync lỗi | Kiểm tra `spec.members`/`spec.memberOf` theo nguồn sự thật |
| Group không hiển thị nhóm con | Reference parent/children sai namespace hoặc entity đích thiếu | Kiểm tra Group references và relations |
| Component báo owner không tồn tại | Owner reference sai hoặc Group/User chưa được ingest | Kiểm tra kind, namespace, name và Catalog entity |
| Đăng nhập thành công nhưng không map User | Sign-in resolver không tìm thấy entity hoặc mapping mơ hồ | Kiểm tra provider identity, resolver và User entity |
| User bị từ chối quyền | Permission policy chưa cấp hoặc membership chưa đồng bộ | Kiểm tra permission framework, ownership refs và policy |
| User đã nghỉ vẫn truy cập portal | Tài khoản/session chưa bị thu hồi tại IdP | Kiểm tra offboarding, session revocation và auth provider |
| Một người có hai User entity | Quy tắc định danh không ổn định hoặc provider trùng nguồn | Kiểm tra immutable ID, namespace và provider ownership |

Khi điều tra, ghi lại entity reference đầy đủ, nguồn quản lý, thời điểm sync gần nhất, lỗi processing và trạng thái danh tính ở IdP. Không giải quyết bằng cách thêm quyền rộng cho cả Group để che lỗi mapping.

## 14. Bài tập thực hành

**Tình huống:** Công ty có bộ phận Engineering gồm ba team: Platform Engineering, SRE và Payments. Alice thuộc Platform Engineering; Bob thuộc SRE; Carol thuộc Payments. Backstage Portal do Platform Engineering sở hữu, còn Payments API do Payments Team sở hữu.

**Yêu cầu:**

1. Tạo descriptor User cho Alice, Bob và Carol.
2. Tạo Group Engineering với ba Group con tương ứng.
3. Khai báo membership theo một nguồn sự thật thống nhất.
4. Tạo Component Backstage Portal và Payments API với owner reference chính xác.
5. Thiết kế mapping từ identity provider sang Catalog User.
6. Mô tả sign-in resolver ánh xạ danh tính đã xác thực tới User entity.
7. Phân biệt quyền xem Catalog, quyền chạy template và quyền sửa entity.
8. Mô tả quy trình khi Alice chuyển sang SRE hoặc khi Bob rời công ty.

**Tiêu chí hoàn thành:** Các User/Group có entity reference duy nhất; membership và group hierarchy resolve được; Component owner trỏ tới Group đúng; luồng đăng nhập ánh xạ đúng User; permission được thiết kế riêng và offboarding thu hồi quyền ở IdP.

## 15. Checklist triển khai

- [ ] User và Group có định danh ổn định, namespace nhất quán.
- [ ] Profile chỉ chứa thuộc tính được phép chia sẻ.
- [ ] Group type theo taxonomy đã thống nhất.
- [ ] Membership và nested groups có nguồn sự thật rõ.
- [ ] Component/API/Resource/System owner dùng entity reference hợp lệ.
- [ ] Identity provider mapping không tạo User trùng hoặc mơ hồ.
- [ ] Sign-in resolver dùng identifier ổn định và đã xác minh.
- [ ] Authentication identity được phân biệt với Catalog User.
- [ ] Permission framework được cấu hình riêng theo least privilege.
- [ ] Provider credential được bảo vệ; không lưu secret trong entity.
- [ ] Có quy trình đổi team, đổi tên, tách/hợp nhất Group và offboarding.
- [ ] Có giám sát lỗi đồng bộ và membership stale.

## 16. Ghi nhớ

**User** đại diện cho một người trong Software Catalog; **Group** biểu diễn nhóm và cấu trúc tổ chức. User/Group liên kết với nhau qua membership, còn Component và các entity khác tham chiếu owner qua entity reference. Identity provider xác thực người dùng; sign-in resolver ánh xạ danh tính bên ngoài tới User entity; permission framework quyết định hành động được phép. Khi các lớp này được thiết kế tách bạch và đồng bộ từ nguồn sự thật, Backstage có thể hiển thị ownership đáng tin cậy và hỗ trợ trải nghiệm tự phục vụ an toàn.

## Tài liệu tham khảo

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Resolver](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
