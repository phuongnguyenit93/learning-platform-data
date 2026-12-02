# Sai cấu hình mapper hoặc role gây cấp quyền quá mức

Một người dùng chỉ được xem báo cáo nhưng token lại có quyền xuất toàn bộ dữ liệu. Nguyên nhân có thể là role bị gán sai, composite chứa thêm role đặc quyền, client nhận quá nhiều quyền hoặc mapper tạo ra claim mà ứng dụng diễn giải thành quyền quản trị. Đây là sự cố phân quyền, kể cả khi đăng nhập, chữ ký token và MFA đều hoạt động đúng.

Trong chương **Ứng phó sự cố** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này trình bày cách chặn việc tiếp tục cấp quyền sai, xác định phạm vi ảnh hưởng và sửa đúng nguồn cấu hình. Nội dung bao quát OIDC, SAML, service account, role/group và nguồn danh tính liên kết, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt role lưu trong dữ liệu IAM với role/claim được đưa vào token.
- Truy ngược một quyền vượt mức qua mapper, client scope, group và composite.
- Khoanh vùng các user, client, tenant và token có khả năng bị ảnh hưởng.
- Sửa cấu hình và ngăn automation tái tạo lại lỗi.
- Xử lý token hoặc phiên ứng dụng đã nhận quyền sai trước khi thay đổi.
- Kiểm chứng quyền hợp lệ vẫn hoạt động và quyền vượt mức đã bị chặn.

Các tên giao diện và cơ chế Keycloak trong bài tham chiếu tài liệu 26.8.1. Phải đối chiếu cấu hình thực tế vì mapper, policy và cách ứng dụng đọc quyền có thể đã được tùy biến.

## 2. Xác nhận sự cố bằng một hợp đồng quyền cụ thể

Đừng bắt đầu bằng nhận định “token có nhiều role quá”. Một token có thể chứa nhiều role nhưng chưa chắc tất cả đều dùng được ở mọi API. Ngược lại, chỉ một claim sai cũng đủ làm ứng dụng cho phép thao tác nhạy cảm.

Viết rõ quyền mong đợi và quyền quan sát được:

```text
Realm: workforce
Client nhận token: portal-web
API: reports-api
Danh tính thử: linh
Quyền được phê duyệt: xem báo cáo của tenant A
Quyền phát hiện ngoài ý định: export-all
Claim ứng dụng đọc: resource_access.reports-api.roles
Hành vi sai đã kiểm chứng: user thường xuất được dữ liệu ngoài phạm vi cho phép
```

Đây là ví dụ giả. Khi điều tra thật, chỉ thực hiện phép thử đủ để xác nhận bằng dữ liệu/phạm vi được kiểm soát; không cần xuất dữ liệu nhạy cảm hàng loạt để chứng minh một đường truy cập vượt quyền.

Tách ba mức kết luận:

| Mức bằng chứng | Điều đã biết |
| --- | --- |
| Cấu hình có khả năng nguy hiểm | Có đường cấu hình có thể tạo quyền ngoài ý định |
| Token/assertion có quyền sai | Đã nhận một đầu ra chứa claim/attribute không phù hợp |
| Tài nguyên đã cho phép truy cập sai | Có bằng chứng tại bên thực thi quyền hoặc log nghiệp vụ |

Một JWT được ký hợp lệ chỉ chứng minh nội dung đến từ nguồn ký được tin cậy theo bộ xác minh. Nó không chứng minh nội dung quyền đó đúng với quyết định nghiệp vụ đã được phê duyệt.

## 3. Hai nơi khác nhau có thể chứa quyền sai

### 3.1. Quyền của danh tính trong dữ liệu IAM

User hoặc service account có thể nhận role trực tiếp, qua group hoặc qua composite. Một thay đổi vào role dùng chung có thể làm quyền hiệu lực của nhiều danh tính thay đổi dù không có thao tác cập nhật riêng từng user.

Ví dụ:

```mermaid
flowchart LR
    A[User linh] --> B[Group nhân viên]
    B --> C[Composite employee]
    C --> D[reports-api / report-read]
    C --> E[reports-api / export-all được thêm nhầm]
```

Nếu chỉ tìm `export-all` trong danh sách role gán trực tiếp cho `linh`, bạn có thể bỏ sót nguồn cấp quyền ở composite. Composite của Keycloak có quan hệ kế thừa đệ quy; group và composite đều cần được xem xét khi xác định quyền hiệu lực. Xem [role mappings, groups và composite roles](https://www.keycloak.org/docs/26.8.1/server_admin/#_roles).

### 3.2. Quyền được biểu diễn trong token hoặc assertion

Protocol mapper quyết định dữ liệu nào đi tới bên tiêu thụ. Một mapper có thể xuất role hiệu lực, đổi tên/vị trí role hoặc tạo claim cố định. Ứng dụng có thể xem claim đó là quyền dù không có role tương ứng được gán trong hồ sơ user.

Phân biệt rõ các loại mapper:

| Vị trí/loại mapper | Điều cần điều tra |
| --- | --- |
| Protocol mapper OIDC/SAML | Nó tạo claim/attribute gì cho client và bên nhận hiểu gì? |
| Mapper ở identity broker | Dữ liệu hoặc role nào được nhập/cập nhật từ IdP? |
| Mapper ở nguồn người dùng như LDAP | Có ánh xạ hoặc cấp role/group rộng hơn dự kiến không? |

Hai mapper cùng có chữ “role” trong tên chưa chắc có cùng tác dụng. Protocol mapper Hardcoded Role có thể thêm role vào dữ liệu role dùng tạo token; mapper cấp role từ nguồn ngoài có thể tác động đến quyền của danh tính theo cơ chế lưu/đồng bộ khác.

Vì vậy, không thể xử lý mọi sự cố bằng cách xóa một role mapping trực tiếp ở user. Cũng không thể kết luận chỉ xóa mapper là đã loại được các role từng được nguồn ngoài gán vào dữ liệu.

## 4. Các mẫu sai cấu hình thường gây cấp quyền quá mức

| Mẫu sai | Cách quyền có thể lan |
| --- | --- |
| Thêm role đặc quyền vào composite phổ biến | Mọi danh tính kế thừa composite có thể có quyền hiệu lực mới |
| Gán role cho group cha hoặc group dùng chung | Nhiều thành viên hoặc nhánh tổ chức bị ảnh hưởng |
| Đưa đặc quyền vào default role/default group | Tài khoản được tạo hoặc nhập theo đường đó có thể nhận quyền sai |
| Bật phạm vi role quá rộng cho client | Token của client nhận cả những role không cần cho nhiệm vụ |
| Hardcoded Role trong client scope dùng chung | Nhiều client áp dụng mapper có thể phát token chứa role cố định |
| Đổi role thường thành tên/vị trí role đặc quyền | Ứng dụng đọc claim đầu ra như một quyền mạnh hơn |
| Dùng thuộc tính người dùng tự sửa làm nguồn quyền | User có thể thay input để tác động tới quyết định phân quyền |
| Mapper IdP/LDAP hoặc automation gán role sai | Quyền có thể được nhập lại ở lần login/sync tiếp theo |
| API đọc role không phân biệt client/tenant | Một tên role hợp lệ ở phạm vi này bị dùng cho phạm vi khác |

Trong cấu hình xuất role thông thường, token role là kết quả của quyền danh tính và role scope mappings của client, sau đó được các mapper biểu diễn. Nhưng không dùng mô hình giao hai tập đó để bỏ qua mapper tạo role cố định hoặc đổi tên role. Hành vi của Hardcoded Role và Role Name Mapper có thể được đối chiếu trong [mã nguồn chính thức của Hardcoded Role](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/protocol/oidc/mappers/HardcodedRole.java) và [Role Name Mapper](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/protocol/oidc/mappers/RoleNameMapper.java).

Audience đúng cũng chưa đủ để ngăn quyền quá mức trong đúng API đó. Ngược lại, thêm audience không tự gán quyền nghiệp vụ; sự cố phải được đánh giá theo cả đối tượng nhận token và điều kiện quyền mà API sử dụng.

## 5. Chặn việc tiếp tục cấp quyền sai

Khi có lạm dụng hoặc nguy cơ rõ ràng, chọn biện pháp đủ để cắt đường cấp quyền sai trong phạm vi cần thiết:

1. Ghi lại cấu hình và đầu ra đại diện trước thay đổi, ở mức đủ phục vụ điều tra.
2. Chặn đường truy cập nhạy cảm tại API/gateway bằng cơ chế đã được hệ thống hỗ trợ nếu cần containment ngay.
3. Gỡ nguồn cấu hình gây quyền sai hoặc tạm ngăn client/luồng liên quan tiếp tục nhận token khi chưa thể sửa hẹp.
4. Dừng hoặc điều chỉnh automation đang có khả năng áp lại cấu hình đó.
5. Ghi mốc thay đổi và kiểm tra một token mới để xác nhận quyền sai không tiếp tục được phát hành.

Không xóa role toàn cục chỉ vì muốn nó biến mất khỏi một token. Role đó có thể vẫn là quyền hợp lệ của một nhóm người dùng khác. Khi nguồn sai là một cạnh composite hoặc một mapper, sửa đúng cạnh hoặc mapper thường giúp giữ quyền hợp lệ ngoài phạm vi sự cố.

Nếu client scope dùng chung chứa nhiều mapper hợp lệ, việc unlink toàn bộ scope khỏi mọi client có thể gây thêm gián đoạn. Hãy xác định thành phần gây lỗi và chọn mức thay đổi đủ để containment. Trường hợp chưa thể phân tách an toàn cần ghi rõ giới hạn và tác động của biện pháp tạm thời.

## 6. Bảo toàn bằng chứng và tìm thời điểm bắt đầu

Thu thập những dữ liệu có liên quan:

- Realm, client ID/UUID, scope ID, mapper ID và cấu hình trước/sau nếu có.
- User/service account đại diện, group membership và đường composite liên quan.
- Mốc phát hiện, lần thay đổi cấu hình và thời điểm token mẫu được cấp.
- Grant, scope request, audience và API/SP đã tiêu thụ đầu ra đó.
- Danh tính quản trị hoặc automation thực hiện thay đổi và nguồn triển khai.
- Kết quả truy cập thực tế, gồm tài nguyên/tenant và quyết định cho phép.

Admin events có thể giúp xác định các thao tác Console/Admin API nếu việc ghi sự kiện đã được bật và dữ liệu còn được giữ. Tùy chọn Include Representation liên quan nội dung request quản trị, nên cần kiểm soát quyền đọc và dữ liệu nhạy cảm. Xem [auditing admin events](https://www.keycloak.org/docs/26.8.1/server_admin/#_admin_events).

Nếu trước sự cố chưa ghi sự kiện, bật logging bây giờ không tạo lại lịch sử đã mất. Đối chiếu thêm lịch sử cấu hình, pipeline, hệ thống đồng bộ và log ứng dụng. Không có event riêng ở từng user cũng không loại trừ thay đổi quyền qua một composite dùng chung.

Giữ mẫu claim cần thiết đã được bảo vệ phù hợp thay vì đính kèm bearer token còn hiệu lực. Không để việc thu thập dữ liệu trì hoãn containment đang cần thiết.

## 7. Truy ngược từ quyền quan sát được đến nguồn cấu hình

### 7.1. Bắt đầu ở nơi ra quyết định

Xác nhận API hoặc SP đang đọc gì. Ví dụ:

```text
resource_access.reports-api.roles có export-all
```

Hay ứng dụng thực tế đọc:

```text
permissions = ["admin"]
```

Hai trường hợp có thể cần hai đường điều tra khác nhau. Nếu API tự gom mọi role tên `admin` từ mọi client thành quyền quản trị toàn ứng dụng, chỉ sửa mapper ở một client có thể chưa loại được lỗi phân quyền phía ứng dụng.

### 7.2. Xác định các mapper hiệu lực

Ở client nhận token, kiểm tra:

- Mapper gắn riêng với client, được Console trình bày qua dedicated scope.
- Default client scopes đã liên kết với client.
- Optional client scopes thực sự được request.
- Mapper và role scope mappings trong từng scope đang áp dụng.
- Loại đầu ra: access token, ID token, UserInfo, introspection, lightweight token hoặc SAML assertion theo cấu hình.

Nếu nhiều mapper cùng ghi một claim, kiểm chứng đầu ra thật và thứ tự/cơ chế thực thi của phiên bản đang dùng; không đoán mapper nhìn thấy cuối trong giao diện chắc chắn là mapper quyết định cuối cùng.

`Include in token scope` tắt có thể làm tên scope không xuất hiện trong chuỗi `scope` dù mapper được áp dụng. Vì vậy, chỉ xem chuỗi scope của token có thể không tìm hết nguồn claim. Xem [client scopes và protocol mappers](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_scopes).

### 7.3. Truy quyền danh tính và phạm vi role

Nếu role đến từ quyền hiệu lực, kiểm tra cả:

1. Role gán trực tiếp cho user hoặc service account.
2. Role qua group và các quan hệ nhóm liên quan.
3. Composite cùng toàn bộ các role con có thể đạt tới.
4. Default role/group và các đường provisioning.
5. Mapper IdP/LDAP hoặc automation có thể cấp lại role.
6. Role scope mappings của client và client scopes.

Role scope mappings cho phép xuất role trong token; chúng không tự gán role đó cho user. Ngược lại, thu hẹp phạm vi token của một client có thể ngăn quyền lan qua client đó nhưng vẫn để quyền hiệu lực sai tồn tại và được sử dụng qua client khác.

`Full Scope Allowed` mở rộng phạm vi role có thể xuất cho client; nó không tự giải quyết nguồn gán role. Tài liệu 26.8.1 đã đánh dấu tùy chọn này deprecated. Khi sửa client ứng dụng, hướng đến phạm vi role rõ ràng theo nhu cầu, tránh một thay đổi toàn realm làm ảnh hưởng cả client quản trị built-in.

## 8. Xác định phạm vi ảnh hưởng theo quan hệ dùng chung

Đừng chỉ lấy user đầu tiên báo lỗi làm danh sách ảnh hưởng. Xây dựng đường phụ thuộc từ đối tượng cấu hình đã sai:

```mermaid
flowchart TD
    A[Mapper hoặc role graph thay đổi] --> B[Client scope hoặc group/composite dùng chung]
    B --> C[Client và danh tính có thể áp dụng]
    C --> D[Token/assertion phát hành trong khoảng ảnh hưởng]
    D --> E[API/SP và tài nguyên có thể được truy cập]
```

| Nguồn sai | Tập cần kiểm kê |
| --- | --- |
| Mapper riêng của một client | Các grant/danh tính/đầu ra mà mapper đó áp dụng |
| Mapper trong shared client scope | Mọi client có liên kết phù hợp và request có thể áp dụng scope |
| Role trong composite | Các danh tính kế thừa composite qua gán trực tiếp, group hoặc composite khác |
| Group role/membership | Thành viên và quan hệ kế thừa nhóm có liên quan |
| Default role | Tài khoản đã nhận và tài khoản có thể tiếp tục nhận qua provisioning |
| Broker/LDAP mapper | Các danh tính được nhập hoặc đồng bộ theo cấu hình đó |

Trong điều tra, phân biệt ba tập:

- **Có thể chịu tác động:** thỏa điều kiện cấu hình trong khoảng thời gian liên quan.
- **Đã nhận đầu ra sai:** có bằng chứng token/assertion hoặc phiên ứng dụng nhận quyền sai.
- **Đã sử dụng quyền:** có bằng chứng gọi API hoặc thao tác nghiệp vụ.

Không có log token issuance đầy đủ thì chưa thể đếm chính xác tập thứ hai. Không có log truy cập dữ liệu đầy đủ thì chưa thể khẳng định không ai đã sử dụng quyền. Báo cáo phải tách phần đã chứng minh khỏi phần còn phải đánh giá.

Với nhiều tenant, kiểm kê quyền trên tài nguyên thật. Một claim role chung có thể có tác động nhỏ ở ứng dụng luôn kiểm tra tenant chặt chẽ, nhưng nguy hiểm hơn ở ứng dụng suy ra quyền toàn cục từ cùng tên role.

## 9. Kiểm kê cấu hình bằng công cụ quản trị

Admin Console giúp xem quan hệ và dùng **Client scopes → Evaluate** để mô phỏng token của đúng client/user/optional scopes. So sánh mô phỏng với token thật lấy bằng đúng grant.

Một số endpoint đọc hữu ích khi xây hồ sơ:

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings
GET /admin/realms/{realm}/users/{user-id}/groups
GET /admin/realms/{realm}/clients/{client-uuid}/default-client-scopes
GET /admin/realms/{realm}/clients/{client-uuid}/optional-client-scopes
GET /admin/realms/{realm}/clients/{client-uuid}/protocol-mappers/models
GET /admin/realms/{realm}/client-scopes/{scope-id}/protocol-mappers/models
```

Các đường dẫn là mẫu; dùng realm và ID nội bộ phù hợp. Kết quả từng endpoint không tự đại diện toàn bộ quyền hiệu lực: cần ghép role mappings, group, composite và phạm vi client. Với danh sách có phân trang, phải đọc đầy đủ trước khi kết luận phạm vi.

Tham chiếu [Admin REST API của phiên bản](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html) để lấy schema và các endpoint kiểm tra group/composite liên quan. Chỉ dùng quyền quản trị cần thiết cho bước điều tra; không cấp đặc quyền rộng cho tài khoản nghi bị ảnh hưởng để tiện kiểm tra.

## 10. Sửa nguồn cấu hình và ngăn quyền sai tái xuất hiện

### 10.1. Chọn thay đổi hẹp nhưng xử lý đúng nguồn

| Nguyên nhân | Hướng sửa |
| --- | --- |
| Hardcoded Role ngoài ý định | Loại mapper hoặc role cố định sai khỏi đúng client/scope |
| Role Name Mapper đổi thành đặc quyền | Khôi phục hợp đồng tên/vị trí role đúng |
| Composite chứa role con sai | Gỡ đúng quan hệ giữa role cha và role con |
| Group được gán quyền quá rộng | Sửa role mapping hoặc membership theo quyết định nghiệp vụ |
| Role scope của client quá rộng | Chỉ cho phép role cần thiết trong token của client đó |
| Thuộc tính tự sửa được dùng làm quyền | Đổi nguồn cấp quyền và quyền ghi thuộc tính theo ranh giới tin cậy |
| Broker/LDAP/automation gán lại quyền | Sửa mapping/quy trình ở nguồn rồi đối soát dữ liệu đã bị tác động |
| Ứng dụng diễn giải claim quá rộng | Sửa policy phía ứng dụng cùng hợp đồng token |

Không xóa tất cả role của những user có liên quan rồi gán lại bằng trí nhớ. Cần biết quyền nào hợp lệ để không biến sự cố vượt quyền thành sự cố gián đoạn hoặc mất quyền hợp lệ trên diện rộng.

### 10.2. Kiểm tra automation và đồng bộ

Một hotfix bằng Console có thể bị pipeline, GitOps hoặc provisioning job ghi đè. Đối chiếu nguồn cấu hình có thẩm quyền, cập nhật bản sửa tại đó và quan sát ít nhất một chu kỳ áp dụng liên quan.

Nếu lỗi bắt nguồn từ một claim IdP được mapper chuyển thành role, xóa role ở user có thể chỉ có tác dụng đến lần đăng nhập kế tiếp. Nếu quyền được import và lưu từ trước, gỡ mapper chưa chắc tự xóa các grant đã có. Phải kiểm tra cả cấu hình cấp lại lẫn dữ liệu đã cấp.

### 10.3. Phân biệt phân quyền nghiệp vụ và quản trị Keycloak

Một claim `admin` trong token ứng dụng không tự chứng minh user đã có mọi đặc quyền quản trị Keycloak; quản trị realm có mô hình kiểm tra riêng. Ngược lại, nếu sự cố chạm role quản trị hoặc policy quản trị, cần đánh giá control plane như một phạm vi riêng, gồm user/service account quản trị, client, mapper và những thay đổi có thể đã được thực hiện.

Không thu hẹp điều tra thành “chỉ mapper hiển thị sai” khi API hoặc thao tác quản trị thực tế đã chấp nhận quyền đó.

## 11. Xử lý token và phiên đã nhận quyền sai

Sau khi sửa cấu hình, token mới có thể đã đúng trong khi token cũ vẫn chứa `export-all`. JWT đã phát hành không tự sửa nội dung. SAML SP hoặc ứng dụng cũng có thể giữ một phiên riêng với quyền đã được chụp ở thời điểm đăng nhập.

Kế hoạch containment phải bao gồm:

- Chặn tái cấp quyền sai ở login, refresh, client credentials hoặc exchange có liên quan.
- Xử lý session/grant/online và offline access theo phạm vi đã xác định.
- Áp dụng cơ chế thu hồi hoặc hạn chế truy cập mà gateway/API thực sự hỗ trợ.
- Kết thúc hoặc làm mới phiên ứng dụng/SP theo khả năng tích hợp.
- Đo thời điểm token/phiên cũ không còn thực hiện được thao tác nhạy cảm.

Logout ở Keycloak không tự chứng minh mọi access token cũ bị API xác minh cục bộ từ chối. Tài liệu nêu giới hạn của sign out và revocation ở các tích hợp; xem [quản lý phiên](https://www.keycloak.org/docs/26.8.1/server_admin/#_user_session_management).

Một lỗi mapper không tự có nghĩa private key ký realm bị lộ. Chỉ đổi khóa ký để “xóa quyền cũ” có thể tạo ảnh hưởng rộng và vẫn cần xử lý cache/trust ở bên nhận. Chọn biện pháp dựa trên đường cấp và sử dụng quyền thực tế.

## 12. Ca ứng phó: shared client scope thêm role xuất dữ liệu

Giả sử scope dùng chung `portal-common` được liên kết với `portal-web`, `support-portal` và một client tự động hóa. Một thay đổi thêm Hardcoded Role `reports-api / export-all` vào scope này. Các mapper xuất role phù hợp đang hoạt động, nên user thường bắt đầu nhận token có quyền xuất dữ liệu.

Payload giả trước khi sửa:

```json
{
  "azp": "portal-web",
  "aud": ["reports-api"],
  "resource_access": {
    "reports-api": {
      "roles": ["report-read", "export-all"]
    }
  }
}
```

Kiểm tra hồ sơ user không thấy `export-all` được gán trực tiếp. Điều đó không phủ định sự cố: role sai đang được đưa vào đường tạo token qua mapper.

Trình tự xử lý:

1. Xác nhận một ca vượt quyền trên dữ liệu thử và giữ phần claim cần thiết làm bằng chứng.
2. Hạn chế chức năng xuất dữ liệu tại bên thực thi nếu cần chặn ngay.
3. Xác định mapper ID và shared scope, tìm mọi client đang dùng scope đó.
4. Loại mapper gây lỗi ở nguồn cấu hình có thẩm quyền, đồng thời ngăn pipeline áp lại bản sai.
5. Nhận token mới bằng từng grant liên quan của các client bị ảnh hưởng; xác nhận user thường không còn `export-all`.
6. Giữ quyền `export-all` cho nhóm đã được phê duyệt bằng nguồn gán role và scope mappings đúng.
7. Xử lý token/phiên cũ, rồi thử lại thao tác xuất dữ liệu tại API.
8. Kiểm tra một chu kỳ triển khai/đồng bộ liên quan và các ca ngoài tenant để xác nhận lỗi không quay lại.

Nếu chỉ xóa role trực tiếp ở user, bản sửa không chạm nguồn sự cố. Nếu chỉ unlink toàn bộ `portal-common`, bạn có thể làm mất thêm nhiều claim hợp lệ. Nếu chỉ sửa mapper rồi nhận token mới, bạn vẫn chưa xử lý token cũ đang nằm ở phía client.

## 13. Kiểm chứng bản sửa bằng ca cho phép và ca từ chối

| Ca kiểm chứng | Kết quả cần đạt |
| --- | --- |
| User thường, token mới | Không còn role/claim đặc quyền ngoài phê duyệt |
| User đặc quyền hợp lệ, token mới | Vẫn thực hiện đúng nghiệp vụ được cấp |
| User thường, token cũ | Không còn vượt qua containment ở thao tác nhạy cảm |
| Service account liên quan | Chỉ nhận quyền trong phạm vi công việc |
| Client không liên quan | Giữ hành vi hợp lệ theo hợp đồng |
| Optional scope không được cấp | Không trở thành đường tự yêu cầu đặc quyền |
| Đăng nhập hoặc sync lại | Không bị gán lại quyền sai |
| Tenant khác | Không đọc/ghi tài nguyên ngoài phạm vi |
| Phiên ứng dụng/SAML SP cũ | Không giữ quyền vượt mức ngoài quyết định xử lý |
| Automation chạy lại | Không tái tạo mapper, composite hoặc mapping sai |

Evaluate giúp thu hẹp lỗi nhưng không thay thế việc cấp token thật và gọi tài nguyên. Kết quả cần chứng minh cả cấu hình, đầu ra IAM và quyết định cuối ở API/SP.

Không kết luận “không có truy cập trái phép” chỉ vì token mới đã đúng. Việc đánh giá hành vi trong khoảng ảnh hưởng cần dựa trên log truy cập, sự kiện nghiệp vụ và mức bao phủ bằng chứng riêng.

## 14. Điều kiện kết thúc ứng phó và phòng ngừa tái diễn

Chỉ đóng phần containment khi nguồn cấp sai đã được sửa, đường cấp lại đã được kiểm tra và token/phiên cũ đã được xử lý theo mức rủi ro yêu cầu. Báo cáo cần nêu:

```text
Nguồn sai: mapper / scope / group / composite / nguồn đồng bộ / policy ứng dụng
Quyền bị mở rộng: loại role, client, claim và nghiệp vụ liên quan
Khoảng ảnh hưởng và bằng chứng về thời điểm bắt đầu
Đối tượng có thể bị tác động / đã nhận quyền / đã sử dụng quyền
Biện pháp chặn, bản sửa và nguồn cấu hình đã cập nhật
Kết quả token mới, token cũ và các ca ngoài phạm vi
Giới hạn quan sát và phần đánh giá còn tiếp tục
```

Phòng ngừa nên tập trung vào đúng nguyên nhân: rà soát thay đổi mapper và composite dùng chung, giới hạn quyền quản trị cấu hình, quản lý default roles rõ ràng, kiểm tra nguồn dữ liệu dùng làm quyền và giữ các ca kiểm thử từ chối trong quy trình triển khai.

Với client scope dùng chung, một thay đổi nhỏ có thể có phạm vi ảnh hưởng lớn. Mỗi thay đổi nên thể hiện ai có thể nhận claim mới, client nào áp dụng và API/SP nào xem claim đó là đặc quyền. Khi quyền được truy vết rõ từ nguồn đến nơi thực thi, việc ứng phó có thể sửa đúng điểm gây lỗi mà vẫn giữ các quyền hợp lệ của hệ thống.
