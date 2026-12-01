# Ủy quyền quản trị và ngăn truy cập chéo tenant

## 1. Quản trị tenant không đồng nghĩa quản trị realm

Một nền tảng B2B thường muốn khách hàng tự mời thành viên, gỡ quyền hoặc quản lý những vai trò trong tổ chức của mình. Nếu cấp cho người đó quyền quản trị người dùng toàn realm, họ có thể có năng lực rộng hơn nhu cầu của một tenant.

Trong Keycloak, cần phân biệt:

| Vai trò quản trị | Phạm vi dự kiến |
| --- | --- |
| Quản trị hạ tầng hoặc nền tảng | Vận hành hệ thống Keycloak và những cấu hình được giao |
| Quản trị realm | Quản lý các tài nguyên trong realm theo quyền được cấp |
| Quản trị tenant | Thực hiện một tập nghiệp vụ quản trị trong tổ chức cụ thể |
| Service account quản trị | Danh tính máy thực thi những lời gọi quản trị được cho phép |

Tên role `tenant-admin` do ứng dụng tạo không tự làm Admin REST API của Keycloak giới hạn dữ liệu theo tenant. Ngược lại, việc một người là thành viên organization cũng không tự trao cho họ quyền quản lý organization đó.

Mục tiêu của ủy quyền là để người quản trị Acme thực hiện đúng công việc tại Acme mà không xem, sửa hoặc gián tiếp chiếm quyền của Northwind hay nền tảng chung.

## 2. Bắt đầu bằng hợp đồng hành động và phạm vi ảnh hưởng

Không mô tả quyền bằng một câu chung như “quản lý người dùng”. Cần xác định từng thao tác và đối tượng bị ảnh hưởng.

| Thao tác | Có thể giao cho admin tenant? | Ràng buộc quan trọng |
| --- | --- | --- |
| Xem thành viên trong organization mình | Thường có | Không liệt kê người dùng ngoài phạm vi |
| Mời người dùng vào organization | Theo chính sách | Giới hạn đích mời, role ban đầu và luồng chấp nhận |
| Gỡ membership khỏi organization | Theo chính sách | Phải hiểu ảnh hưởng vòng đời tài khoản |
| Gán role nghiệp vụ của tenant | Theo allowlist | Không gán role nền tảng hoặc role của tenant khác |
| Chỉnh thuộc tính hồ sơ | Chỉ các trường và đối tượng được phép | Hồ sơ có thể là dữ liệu chung ở cấp realm |
| Đặt lại thông tin xác thực | Nhạy cảm, không cấp mặc định | Có thể ảnh hưởng mọi organization dùng chung tài khoản |
| Vô hiệu hóa hoặc xóa realm user | Không coi là thao tác tenant thông thường | Tác động có thể vượt organization hiện tại |
| Sửa client, mapper, khóa hoặc flow realm | Không thuộc quyền tenant mặc định | Có thể thay đổi token và xác thực của nhiều bên |
| Đổi domain hoặc IdP của organization | Cần chính sách riêng | Là thay đổi nguồn tin cậy đăng nhập |

Hợp đồng nên có cả các thao tác bị cấm. Những giới hạn như “chỉ Acme” phải được kiểm tra bằng hành vi API, không chỉ bằng tên menu hoặc màn hình quản trị.

## 3. Tài nguyên ở cấp realm có thể được nhiều tenant sử dụng

Trong mô hình nhiều organization trong một realm, người dùng và nhiều loại cấu hình vẫn có phạm vi realm. Một tài khoản có thể liên quan tới nhiều tổ chức theo mô hình membership được triển khai.

Ví dụ:

```text
User: consultant-01
Membership:
  Acme
  Northwind
```

Gỡ quyền làm việc tại Acme không nhất thiết có nghĩa phải khóa tài khoản đó tại Keycloak. Nếu đặt `enabled=false` cho realm user hoặc thay thông tin xác thực của tài khoản chung, người đó có thể bị ảnh hưởng ở Northwind.

Cần phân biệt:

```text
Gỡ hoặc hạn chế quyền trong Acme
        khác với
Vô hiệu hóa, xóa hoặc thay thông tin xác thực của realm user
```

Không chỉ kiểm tra “user này có là thành viên Acme không?” rồi cho phép mọi thao tác trên user. Điều kiện đó chưa chứng minh thao tác chỉ ảnh hưởng Acme.

Keycloak có thể phân biệt các loại user được organization quản lý và những membership khác; hành vi khi gỡ thành viên hoặc xóa organization có thể phụ thuộc loại user và phiên bản. Phải kiểm chứng vòng đời cụ thể. Không hứa rằng mọi thao tác remove member luôn chỉ xóa một liên kết, cũng không mặc định nó luôn phải xóa tài khoản.

Nếu cần một hành vi giới hạn tenant mà nền tảng không biểu diễn trực tiếp, thiết kế trạng thái quyền ở tầng ứng dụng hoặc chọn mô hình tài khoản phù hợp. Không dùng thao tác toàn realm để giả lập một thao tác tenant mà không đánh giá hậu quả.

## 4. Các mô hình ủy quyền có thể lựa chọn

### Mỗi tenant một realm

Tenant có realm riêng sẽ có một ranh giới cấu hình và danh tính khác so với nhiều organization cùng realm. Việc giao quyền quản trị một realm cần được giới hạn đúng realm, không dùng danh tính quản trị xuyên realm nếu không cần.

Mô hình này có chi phí quản lý nhiều realm, client, cấu hình và tích hợp. Nó cũng không tự tách mọi tài nguyên hạ tầng hoặc dịch vụ bên ngoài dùng chung. Cần đánh giá yêu cầu vận hành cùng yêu cầu cách ly.

### Dùng quyền quản trị chi tiết trong realm chung

Nếu phiên bản và cấu hình Keycloak hỗ trợ giới hạn phù hợp, có thể dùng cơ chế quản trị chi tiết để cấp quyền trên tài nguyên và thao tác được hỗ trợ.

Trước khi chọn, cần xác minh:

- Organization, membership và các thao tác liên quan có được kiểm soát ở độ chi tiết cần thiết không?
- Quyền có áp dụng cho người dùng, service account hoặc cả hai theo thiết kế không?
- Endpoint danh sách có lọc dữ liệu đúng không?
- Endpoint theo ID có chặn đối tượng ngoài phạm vi không?
- Có kiểm soát được role mapping, group, thông tin xác thực và thuộc tính cần bảo vệ không?

Không suy rằng mọi phiên bản hoặc mọi thế hệ tính năng quản trị chi tiết đều có cùng phạm vi hỗ trợ.

### Portal quản trị và dịch vụ trung gian

Một lựa chọn khác là xây dựng portal quản trị tenant với API nghiệp vụ hẹp. Dịch vụ trung gian kiểm tra actor, tenant, hành động và dữ liệu trước khi gọi Admin REST API bằng service account được quản lý.

```mermaid
flowchart LR
    A[Admin tenant] --> P[Portal và API quản trị tenant]
    P --> CHECK[Kiểm tra delegation, tenant, target và dữ liệu]
    CHECK --> S[Service account quản trị]
    S --> KC[Keycloak Admin REST API]
    P --> AUDIT[Audit actor và hành động]
```

Dịch vụ trung gian trở thành một thành phần có đặc quyền. Nếu nó dùng token rộng nhưng kiểm tra request yếu, nó có thể bị lợi dụng để thực hiện quyền thay caller.

Có thể phối hợp các mô hình: vừa hạn chế quyền service account ở Keycloak, vừa kiểm tra nghiệp vụ tại portal. Hai lớp cần cùng phục vụ một hợp đồng rõ ràng.

## 5. Các role quản trị rộng không tự mang chiều tenant

Những client role quản trị như `manage-users`, `manage-clients` hoặc composite `realm-admin` phục vụ các năng lực quản trị trong mô hình Keycloak. Không xem chúng là role quản trị riêng của một organization chỉ vì gán cho một người có claim organization.

Một role rộng có thể tạo nhiều khả năng gián tiếp:

- Sửa thông tin hoặc thông tin xác thực của tài khoản khác.
- Thay membership, group hoặc role mapping theo các kiểm tra đang áp dụng.
- Thay cấu hình client hoặc nội dung token.
- Tác động tới nguồn đăng nhập hoặc những tài nguyên dùng chung.

Phải kiểm tra quyền thực tế, kể cả role qua composite hoặc kế thừa. “Không có `realm-admin`” chưa chứng minh một danh tính không thể gây ảnh hưởng lớn.

Nếu dùng policy quản trị chi tiết, không cấp một role quản trị rộng song song rồi kỳ vọng policy hẹp tự tước mọi năng lực do role đó cấp. Đường đánh giá và phạm vi tác động phải được kiểm chứng trên hệ thống thực tế.

Một client riêng cho Acme cũng chưa tự giới hạn Admin REST API theo Acme. Tách client giúp quản lý danh tính và secret; ràng buộc tenant vẫn phải được thực thi bằng quyền và logic phù hợp.

## 6. Mô hình delegation ở tầng ứng dụng

Có thể biểu diễn quyền quản trị tenant bằng những permission nghiệp vụ như:

```text
tenant.member.list
tenant.member.invite
tenant.member.remove
tenant.role.assign
```

Đây là tên minh họa do ứng dụng thiết kế, không phải role quản trị dựng sẵn của Keycloak.

Một bản ghi delegation cần giữ đủ ngữ cảnh:

```text
Actor: người dùng hoặc workload đã xác thực
Tenant: organization ID hoặc tenant ID đã ánh xạ
Actions: những nghiệp vụ được phép
Constraints: giới hạn role, target, trường dữ liệu và thời hạn
Status: đang hoạt động hoặc đã thu hồi
```

Không tự ghép mọi role với mọi membership. Nếu một người là admin Acme và reader Northwind, membership ở cả hai không làm họ thành admin cả hai.

Quyền cấp tiếp cũng phải có giới hạn. Một admin được gán role nghiệp vụ không tự có quyền tạo admin nền tảng, đổi nguồn cấp quyền hoặc sửa chính delegation của mình.

Nếu mô hình có owner hoặc admin cuối cùng của tenant, định nghĩa hành vi khi họ tự gỡ quyền hoặc gỡ người cuối cùng. Không để một endpoint thông thường vô tình làm organization không còn người chịu trách nhiệm.

## 7. Kiểm tra request quản trị bằng dữ liệu phía server

Ví dụ một API nghiệp vụ:

```http
POST /tenants/tenant-acme/members/<user-id>/roles HTTP/1.1
Host: admin.platform.example
Authorization: Bearer <actor-access-token>
Content-Type: application/json

{
  "roles": ["invoice-reader"]
}
```

Caller có thể sửa tenant, user ID và role trong request. Mọi giá trị đều cần được đối chiếu.

Mẫu xử lý:

```text
function assignTenantRoles(request):
    actor = verifyAccessToken(request)
    tenant = resolveKnownActiveTenant(request.tenantId)

    require actor has delegation for tenant.role.assign in tenant

    membership = resolveMembership(tenant, request.targetUserId)
    require membership is within the allowed target set
    require target is not a protected identity for this operation

    allowedRoles = loadAssignableRolesFor(actor, tenant)
    require every requested role is in allowedRoles
    require roles and their effective composites stay within policy

    command = buildFixedAllowedKeycloakOperation(
        tenant, membership, validatedRoles
    )

    execute with managed service identity
    verify relevant result and record audit
```

Không nhận một URL Admin REST hoặc một JSON quản trị tùy ý từ caller rồi chuyển nguyên trạng bằng token service account. API trung gian phải dịch một lệnh nghiệp vụ hẹp thành thao tác đã được phép.

Kiểm tra target là thành viên tenant vẫn chưa đủ với những thao tác toàn cục như reset credential hoặc disable user. Phải kiểm tra phạm vi ảnh hưởng của chính loại hành động đó.

## 8. Role, group và những đường nâng quyền gián tiếp

Một danh sách role được phép phải kiểm tra hiệu lực thực tế, không chỉ tên hiển thị.

Ví dụ, `acme-basic` có thể được sửa thành composite chứa một role đặc quyền. Nếu portal chỉ allowlist tên `acme-basic`, quyền thực tế có thể đã thay đổi mà bộ lọc không nhận ra.

Cần quản lý:

| Đối tượng | Điều phải kiểm soát |
| --- | --- |
| Role nghiệp vụ | Danh sách được gán và phạm vi tenant |
| Composite role | Toàn bộ role hiệu lực ở bên trong |
| Group | Organization hoặc miền dữ liệu mà group thuộc về theo mô hình |
| Group cha hoặc con | Ảnh hưởng kế thừa membership và role |
| Role mapping | Actor được gán role nào cho target nào |
| Attribute dùng trong mapper/policy | Ai được sửa và có thể tự tăng quyền không |

Tên group bắt đầu bằng `Acme-` không phải ranh giới bảo mật. Nếu dùng registry ánh xạ group hoặc role với tenant, phải tra theo ID và bảo vệ registry đó.

Không cho admin tenant sửa một attribute người dùng rồi để mapper biến attribute đó thành role quản trị hoặc tenant mới. Chữ ký token không sửa được nguồn dữ liệu cấp quyền đã bị mở sai.

Kiểm thử cả việc thêm thành viên vào group có role đặc quyền, đổi composite và thao tác trên chính tài khoản admin. Đây là những đường nâng quyền có thể không xuất hiện trong màn hình “gán role” chính.

## 9. Bảo vệ những danh tính và cấu hình đặc biệt

Cần xác định những target không thuộc phạm vi quản trị thông thường của tenant:

- Tài khoản quản trị nền tảng hoặc vận hành.
- Service account và thông tin xác thực của tích hợp có đặc quyền.
- Tài khoản dùng chung hoặc tài khoản có ảnh hưởng vượt tenant.
- Client, mapper, flow, khóa và cấu hình realm.
- IdP hoặc domain dùng chung nhiều organization.

Không dựa duy nhất vào username đặc biệt để bảo vệ chúng. Dùng định danh, phân loại và policy được quản trị phù hợp.

Thay đổi domain hoặc IdP của một organization cũng là thay đổi nguồn tin cậy, không chỉ thay nhãn hiển thị. Nếu giao quyền đó cho khách hàng, cần quy trình xác minh và giới hạn rõ; không cho họ sửa một IdP đang được tenant khác sử dụng.

Reset thông tin xác thực, bỏ MFA hoặc gửi một hành động thay đổi tài khoản có thể ảnh hưởng toàn bộ danh tính. Chỉ cung cấp khi mô hình tài khoản, cơ chế bảo vệ và phạm vi quyền đã được kiểm chứng.

## 10. Danh sách và tìm kiếm không được thành công cụ dò tenant khác

Một portal chỉ cho xem thành viên Acme không nên gọi danh sách toàn realm rồi trả nguyên dữ liệu về trình duyệt để lọc.

Cần kiểm tra:

- API danh sách có đúng phạm vi organization không?
- Search theo email hoặc username có tiết lộ người dùng ngoài tenant không?
- Count, phân trang và thông báo lỗi có làm lộ dữ liệu không?
- Endpoint theo ID có cùng giới hạn với endpoint danh sách không?

Khi mời một tài khoản có thể đã tồn tại, ứng dụng cần quy trình không tùy tiện công bố dữ liệu tài khoản toàn realm. Tìm kiếm chính xác một email cũng có thể là một kênh dò thông tin nếu phản hồi khác biệt quá chi tiết.

Nếu nền tảng không cung cấp truy vấn đã giới hạn phù hợp, dịch vụ trung gian phải thiết kế cách truy xuất và phản hồi đúng. Không xem việc lọc sau khi đã gửi dữ liệu xuống frontend là kiểm soát truy cập.

## 11. Bulk, import và job nền cũng phải giữ tenant

Một endpoint import thành viên có thể chứa hàng trăm dòng. Kiểm tra dòng đầu hoặc chỉ kiểm tra tenant trong URL chưa đủ nếu mỗi dòng còn có role, group hoặc user ID riêng.

Với mỗi đối tượng cần xác minh:

```text
Actor có quyền thao tác trong tenant
Target thuộc phạm vi được phép
Role hoặc group nằm trong allowlist
Trường thay đổi nằm trong hợp đồng
Không có tác động toàn cục ngoài chính sách
```

Định nghĩa rõ xử lý toàn bộ hoặc từng phần khi một dòng không hợp lệ. Không để trạng thái nửa chừng bị báo như thành công hoàn toàn.

Job nền cần giữ ngữ cảnh actor, tenant và hành động được yêu cầu. Khi job chạy hoặc khi tải kết quả, kiểm tra quyền theo chính sách thời điểm đánh giá đã thống nhất.

Một worker có service account rộng không được thực thi mọi tenant ID do hàng đợi chứa. Nguồn tạo job và dữ liệu job phải nằm trong chuỗi tin cậy, và worker vẫn cần giới hạn nghiệp vụ phù hợp.

## 12. Thu hồi delegation, cache và thay đổi đồng thời

Khi admin Acme bị gỡ quyền, token hoặc cache có thể vẫn phản ánh trạng thái trước đó. Cần xác định mức trễ thu hồi chấp nhận được và cơ chế áp dụng.

Các lựa chọn thiết kế có thể gồm thời hạn token, thời hạn cache, kiểm tra delegation trực tuyến hoặc phiên bản quyền. Không mặc định xóa một role sẽ lập tức làm mọi JWT đã cấp mất hiệu lực tại API tự xác minh.

Cũng cần xét cuộc đua:

```text
1. Actor được kiểm tra có delegation
2. Membership hoặc quyền actor thay đổi
3. Request quản trị tiếp tục gọi Keycloak
```

Nếu nghiệp vụ đòi hỏi trạng thái mới nhất tại lúc ghi, cần cơ chế điều phối hoặc kiểm tra bổ sung phù hợp. Đánh giá ở portal và lời gọi Admin REST không tự là một giao dịch nguyên tử xuyên hệ thống.

Nếu Admin REST xử lý thành công nhưng phản hồi bị mất, không retry mọi thao tác một cách mù quáng. Đối chiếu trạng thái hoặc dùng ngữ nghĩa idempotency phù hợp với loại thao tác. Không thực hiện bù trừ nguy hiểm mà chưa biết trạng thái cuối cùng.

## 13. Audit phải giữ cả actor lẫn danh tính thực thi

Khi portal dùng service account để gọi Keycloak, sự kiện quản trị phía Keycloak có thể chủ yếu nhận diện danh tính dịch vụ. Cần giữ thêm dấu vết người hoặc workload đã yêu cầu hành động.

Một bản ghi audit có thể gồm:

| Trường | Mục đích |
| --- | --- |
| Actor đã xác thực | Ai khởi tạo thao tác |
| Execution identity | Service account hoặc thành phần thực thi |
| Tenant và organization ID | Phạm vi được yêu cầu và kiểm tra |
| Target và action | Đối tượng, hành động cụ thể |
| Kết quả và lý do | Cho phép, từ chối hoặc lỗi |
| Dữ liệu thay đổi tối thiểu phù hợp | Điều tra trước/sau mà không lộ bí mật |
| Correlation ID | Nối portal, job và sự kiện Keycloak |

Không lấy trường `actorId` do caller tự gửi làm nguồn audit đáng tin cậy. Gắn actor từ token đã xác minh và ngữ cảnh được kiểm soát.

Không ghi mật khẩu, token, secret, nội dung xác thực hoặc toàn bộ hồ sơ không cần thiết vào log. Phân quyền truy cập audit và quản lý thời hạn lưu theo yêu cầu của hệ thống.

## 14. Ma trận kiểm thử ngăn truy cập chéo tenant

Chuẩn bị ít nhất admin Acme, admin Northwind, một người thường, một tài khoản chung và một danh tính được bảo vệ.

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Admin Acme xem thành viên Acme | Thành công đúng phạm vi |
| Admin Acme sửa tenant ID sang Northwind | Bị từ chối |
| Admin Acme dùng user ID chỉ thuộc Northwind | Không xem hoặc thay đổi trái phép |
| Target thuộc cả Acme và Northwind | Thao tác được giới hạn đúng phạm vi; không dùng membership Acme để mở hành động toàn cục |
| Người thường tự gửi role `tenant-admin` trong body | Không làm tăng quyền |
| Gán role nền tảng hoặc composite đặc quyền | Bị chặn ngoài allowlist |
| Thêm target vào group của tenant khác | Bị từ chối |
| Sửa attribute có thể tạo claim đặc quyền | Không tự nâng quyền |
| Gọi endpoint credentials, disable hoặc delete user | Bị chặn nếu ngoài hợp đồng tenant |
| Admin tenant tác động danh tính được bảo vệ | Bị từ chối theo chính sách |
| Search, count và phân trang | Không lộ dữ liệu ngoài phạm vi |
| Import có một dòng ngoài tenant | Xử lý đúng hợp đồng, không tạo thay đổi trái phép |
| Delegation bị thu hồi | Hiệu lực thực tế đúng chính sách thời hạn |
| Service account hoặc portal bị gọi trực tiếp | Không bỏ kiểm tra actor và tenant |
| UI ẩn nút nhưng caller gọi HTTP trực tiếp | API vẫn từ chối |
| Thao tác lỗi sau khi đã gửi tới Keycloak | Không báo sai trạng thái hoặc tạo tác dụng phụ lặp ngoài hợp đồng |

Kiểm tra dữ liệu và tác dụng phụ trước/sau, không chỉ mã HTTP. Sử dụng tài nguyên thử nghiệm riêng cho thao tác ghi và vòng đời tài khoản.

## 15. Tiêu chí hoàn thành thiết kế ủy quyền

Một mô hình có cơ sở để vận hành khi:

1. Quyền admin tenant được mô tả thành những hành động hẹp và có giới hạn dữ liệu.
2. Các thao tác ảnh hưởng realm user hoặc cấu hình chung được nhận diện rõ.
3. Cơ chế Keycloak được dùng thật sự hỗ trợ phạm vi cần thiết, hoặc có dịch vụ trung gian kiểm soát phần còn thiếu.
4. Không tồn tại role rộng hoặc đường cấp quyền song song làm mất giới hạn tenant.
5. Role, group, attribute, danh sách và job nền đều giữ cùng ranh giới.
6. Thu hồi quyền, cache và audit có hành vi đã được kiểm chứng.
7. Kiểm thử trực tiếp bằng HTTP chứng minh admin của một tenant không tác động ngoài phạm vi.

Ủy quyền quản trị an toàn là cấp đúng năng lực cho đúng phạm vi, đồng thời kiểm soát cả tác động gián tiếp. Organization cung cấp ngữ cảnh tổ chức; ranh giới quản trị chỉ hình thành khi từng thao tác và mọi đường gọi đều thực thi ngữ cảnh đó.