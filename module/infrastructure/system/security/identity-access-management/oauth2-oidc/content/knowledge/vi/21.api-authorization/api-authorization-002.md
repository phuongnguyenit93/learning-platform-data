# Role, permission và claim trong mô hình nghiệp vụ

Trong API, role, permission và claim là ba khái niệm liên quan nhưng không đồng nghĩa. **Role** mô tả vai trò nghiệp vụ của một chủ thể trong một phạm vi tổ chức hoặc tài nguyên; **permission** mô tả hành động cụ thể mà chủ thể được phép thực hiện; **claim** là một phát biểu có cấu trúc về chủ thể, client hoặc ngữ cảnh được authorization server (AS) phát hành trong token. Một claim có thể mang role, tenant hoặc thuộc tính khác, nhưng việc claim xuất hiện trong token không tự động có nghĩa API phải cho phép mọi hành động tương ứng.

Trong OAuth 2.0 và OpenID Connect (OIDC), access token mang thông tin để resource server (RS) xác định caller và phạm vi quyền đã được cấp. RS cần ánh xạ thông tin đó vào mô hình nghiệp vụ của mình, sau đó đánh giá quyền trên từng API và tài nguyên. `scope` thường thể hiện quyền truy cập API ở mức tương đối tổng quát; role và permission biểu diễn chính sách nghiệp vụ chi tiết hơn; claim cung cấp dữ liệu đầu vào đã được xác thực cho quyết định authorization.

## 1. Phân biệt role, permission và claim

| Khái niệm | Câu hỏi trả lời | Ví dụ | Đặc điểm |
|---|---|---|---|
| Role | Chủ thể đang đảm nhiệm vai trò nào trong một phạm vi? | `order_manager`, `support_agent`, `tenant_admin` | Gom một tập permission theo trách nhiệm nghiệp vụ; có thể phụ thuộc tenant hoặc tổ chức. |
| Permission | Chủ thể được làm hành động cụ thể nào trên loại tài nguyên nào? | `order.read`, `order.cancel`, `invoice.approve` | Nên có ý nghĩa rõ, đủ nhỏ để gắn với hành động và policy. |
| Claim | Token khẳng định điều gì về chủ thể/client/ngữ cảnh? | `sub`, `iss`, `tenant_id`, `roles`, `department` | Là dữ liệu có nguồn phát hành; phải xác minh token và hiểu đúng ngữ nghĩa trước khi dùng. |
| Scope | Client được cấp phạm vi truy cập nào đối với API/resource? | `orders.read`, `payments.write` | Được yêu cầu và cấp trong OAuth grant; RS kiểm tra theo hợp đồng token. |

Ví dụ: claim `roles: ["order_manager"]` có thể cho biết AS đã phát hành thông tin rằng người dùng có role `order_manager`. Trong mô hình của ứng dụng, role này có thể ánh xạ tới permission `order.read`, `order.update` và `order.cancel`. Tuy nhiên, API vẫn cần kiểm tra tenant, trạng thái đơn hàng và điều kiện nghiệp vụ trước khi cho phép hủy một đơn cụ thể.

Không nên dùng role và permission như hai tên gọi thay thế nhau. Role thường là cách quản lý và gán quyền ở cấp con người/tổ chức; permission là đơn vị mà policy engine hoặc API dùng để quyết định một thao tác.

## 2. Role: vai trò trong bối cảnh nghiệp vụ

Role biểu diễn trách nhiệm hoặc vị trí của người dùng trong một miền nghiệp vụ. Ví dụ trong hệ thống quản lý đơn hàng:

- `customer`: khách hàng, có thể xem đơn của chính mình và yêu cầu hủy khi đơn còn ở trạng thái cho phép.
- `order_operator`: nhân viên vận hành, có thể xem và cập nhật một số trạng thái đơn trong phạm vi được phân công.
- `order_manager`: quản lý đơn hàng, có thể xử lý ngoại lệ hoặc phê duyệt thao tác vượt quyền của nhân viên.
- `support_agent`: nhân viên hỗ trợ, có thể xem thông tin cần thiết để xử lý yêu cầu hỗ trợ nhưng không mặc nhiên được thay đổi thanh toán.
- `tenant_admin`: quản trị viên của một tenant, có quyền quản lý thành viên và cấu hình trong tenant đó, không mặc nhiên có quyền quản trị tenant khác.

Role có thể được gán theo nhiều phạm vi:

- **Global role:** áp dụng trên toàn hệ thống, ví dụ một vai trò vận hành nền tảng có phạm vi đặc biệt.
- **Tenant role:** áp dụng trong một tenant/tổ chức cụ thể.
- **Resource role:** áp dụng trên một dự án, hồ sơ, đơn hàng hoặc tài nguyên cụ thể, ví dụ chủ sở hữu hoặc người được ủy quyền.
- **Temporary role:** chỉ có hiệu lực trong một khoảng thời gian hoặc một quy trình phê duyệt.

Không nên mặc định role có cùng ý nghĩa ở mọi tenant. Một người có thể là `tenant_admin` ở tổ chức A nhưng chỉ là `viewer` ở tổ chức B. Vì vậy, nếu role được đưa vào token, claim cần thể hiện hoặc liên kết được phạm vi áp dụng; RS không được coi `tenant_admin` là quyền quản trị toàn cục khi chưa xác định tenant.

## 3. Permission: hành động cụ thể trên tài nguyên

Permission mô tả một thao tác mà chủ thể có thể thực hiện trên một loại tài nguyên hoặc phạm vi dữ liệu. Một quy ước dễ đọc là `resource.action`, ví dụ:

| Permission | Ý nghĩa |
|---|---|
| `order.read` | Đọc thông tin đơn hàng theo phạm vi được phép. |
| `order.create` | Tạo đơn hàng. |
| `order.update` | Cập nhật trường được phép của đơn hàng. |
| `order.cancel` | Hủy đơn khi điều kiện nghiệp vụ cho phép. |
| `invoice.approve` | Phê duyệt hóa đơn theo giới hạn và quy trình. |
| `member.invite` | Mời thành viên vào một tenant. |
| `role.assign` | Gán role cho thành viên nếu người thực hiện có thẩm quyền. |

Permission nên đủ cụ thể để phân biệt các hành động có mức rủi ro khác nhau. Quyền `order.update` có thể quá rộng nếu nó cho phép sửa cả địa chỉ giao hàng, tổng tiền và trạng thái thanh toán. Có thể tách thành `order.change_address`, `order.adjust_total` và `order.transition_status`, sau đó áp dụng điều kiện bổ sung cho các hành động nhạy cảm.

Một permission không nhất thiết có nghĩa thao tác luôn được phép. Ví dụ, `order.cancel` có thể chỉ cho phép hủy khi đơn ở trạng thái `pending`, người gọi thuộc đúng tenant và chưa vượt thời hạn hủy. Permission là một điều kiện trong quyết định; policy nghiệp vụ có thể yêu cầu thêm nhiều điều kiện khác.

## 4. Claim: dữ liệu đầu vào cho quyết định authorization

Claim là một cặp tên/giá trị trong token hoặc một phát biểu do nguồn tin cậy cung cấp. Trong OIDC/OAuth, một số claim thường gặp:

| Claim | Ngữ nghĩa thường gặp | Cách sử dụng cần thận trọng |
|---|---|---|
| `iss` | Issuer phát hành token. | Xác định nguồn tin cậy; phải khớp issuer đã cấu hình. |
| `sub` | Chủ thể trong phạm vi issuer. | Dùng cùng `iss` làm định danh ngoài; không giả định luôn là người dùng cuối. |
| `aud` | Audience/resource nhận token. | RS chỉ chấp nhận token dành cho API của mình. |
| `client_id` | Client đã yêu cầu token trong profile phù hợp. | Có thể dùng cho policy theo ứng dụng; không đồng nghĩa người dùng. |
| `scope` | Phạm vi quyền được cấp. | Kiểm tra theo hợp đồng API; không thay thế permission nghiệp vụ. |
| `roles` hoặc `groups` | Claim tùy chỉnh hoặc theo quy ước provider về vai trò/nhóm. | Chỉ tin khi issuer, định dạng, phạm vi và nguồn gán role đã được thống nhất. |
| `tenant_id` | Tenant hoặc tổ chức liên quan đến token. | Xác minh nguồn và ràng buộc tenant với tài nguyên; không lấy tenant từ request làm dữ liệu tin cậy. |
| `acr`, `amr`, `auth_time` | Ngữ cảnh, phương thức hoặc thời điểm xác thực theo OIDC/provider. | Dùng cho policy yêu cầu mức xác thực hoặc độ mới của đăng nhập. |

Chữ ký JWT hợp lệ bảo vệ tính toàn vẹn của claim, nhưng RS vẫn phải kiểm tra issuer, audience, thời hạn, token type và các điều kiện khác. Claim tùy chỉnh chỉ có giá trị khi AS và RS thống nhất ngữ nghĩa, nguồn dữ liệu, cách cập nhật và phạm vi áp dụng.

Không đưa toàn bộ hồ sơ người dùng vào access token chỉ để thuận tiện. Chỉ phát hành claim cần thiết cho API; hạn chế dữ liệu cá nhân, dữ liệu nhạy cảm và danh sách nhóm quá lớn. Nếu policy cần dữ liệu thay đổi nhanh, có thể truy vấn hệ thống quyền hoặc policy service thay vì dựa vào claim dài hạn trong token.

## 5. Scope OAuth không đồng nghĩa role hoặc permission

Scope được client yêu cầu trong authorization request và được AS cấp theo grant, consent và policy. Scope thường xác định API có thể thực hiện nhóm thao tác nào ở mức tích hợp, ví dụ `orders.read` hoặc `orders.write`. Tuy nhiên, scope không nhất thiết phản ánh vai trò tổ chức của người dùng.

Một người dùng có thể có role `order_manager` trong tenant A, nhưng client chỉ được cấp scope `orders.read`. Khi đó, access token không cho phép client ghi đơn hàng dù role nghiệp vụ có thể bao gồm permission cập nhật. Ngược lại, token có scope `orders.write` không có nghĩa mọi người dùng hoặc workload được phép sửa mọi đơn hàng; RS vẫn kiểm tra principal, tenant và resource policy.

| Thông tin | Chủ yếu trả lời | Ví dụ |
|---|---|---|
| OAuth scope | Client được gọi nhóm API nào? | `orders.read` |
| Business role | Chủ thể giữ vai trò gì trong tổ chức? | `order_manager` |
| Permission | Hành động nghiệp vụ nào có thể được xem xét cho phép? | `order.cancel` |
| Claim | Token cung cấp dữ liệu nào về caller/ngữ cảnh? | `tenant_id=tenant-a` |

Có thể dùng cùng chuỗi cho scope và permission nếu hợp đồng định nghĩa rõ, nhưng không nên giả định chúng tự động đồng nhất. Scope là một phần của giao thức OAuth; permission thuộc mô hình ủy quyền của ứng dụng. Một API có thể yêu cầu cả scope `orders.write` và permission `order.update` cùng các điều kiện nghiệp vụ khác.

## 6. Mô hình RBAC: ánh xạ role sang permission

Role-Based Access Control (RBAC) gán role cho subject và ánh xạ role sang permission. Người dùng nhận permission thông qua role thay vì gán từng quyền rời rạc trong mọi trường hợp.

Ví dụ ma trận role-permission:

| Role | `order.read` | `order.create` | `order.update` | `order.cancel` | `invoice.approve` |
|---|:---:|:---:|:---:|:---:|:---:|
| `customer` | Có, đơn của mình | Có | Theo trạng thái | Theo trạng thái | Không |
| `order_operator` | Có, đơn được phân công | Không | Có, trường cho phép | Không | Không |
| `order_manager` | Có, trong tenant | Theo policy | Có | Có, theo policy | Không |
| `finance_approver` | Có, dữ liệu tài chính cần thiết | Không | Không | Không | Có, theo hạn mức |
| `support_agent` | Có, dữ liệu tối thiểu | Không | Một số trường hỗ trợ | Không | Không |

Một mô hình dữ liệu đơn giản:

```text
user_role
---------
subject_issuer
subject_id
tenant_id
role_id
valid_from
valid_until

role_permission
---------------
role_id
permission_id

permission
----------
permission_id
resource_type
action
```

Khóa chủ thể bên ngoài nên dựa trên cặp `(iss, sub)` sau khi token đã được xác minh, không chỉ `sub`. Quan hệ role có thể gắn với `tenant_id`, thời hạn và người phê duyệt để tránh quyền vô thời hạn hoặc áp dụng nhầm tenant.

RBAC dễ quản trị khi số role và quy tắc tương đối ổn định. Tuy nhiên, nếu tạo role cho mọi tổ hợp tenant, trạng thái đơn hàng, khu vực và hạn mức, số lượng role sẽ tăng nhanh. Khi đó nên dùng role làm nền tảng và bổ sung điều kiện ABAC/ReBAC cho ngữ cảnh cụ thể.

## 7. Kết hợp RBAC, ABAC và ReBAC

Không phải mọi quyết định authorization đều có thể giải quyết chỉ bằng role.

- **RBAC (Role-Based Access Control):** quyền được suy ra từ role đã gán cho subject. Ví dụ `finance_approver` có thể phê duyệt hóa đơn.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của subject, resource, action và environment. Ví dụ người phê duyệt chỉ được duyệt hóa đơn có giá trị dưới hạn mức và trong giờ làm việc.
- **ReBAC (Relationship-Based Access Control):** quyết định dựa trên quan hệ giữa subject và resource. Ví dụ khách hàng chỉ xem đơn do mình tạo; trưởng nhóm xem hồ sơ của thành viên thuộc nhóm mình.

Ví dụ policy kết hợp:

```text
allow invoice.approve when:
    subject has role "finance_approver" in resource.tenant
    AND subject.tenant_id == resource.tenant_id
    AND resource.status == "pending_approval"
    AND resource.amount <= subject.approval_limit
    AND subject is not resource.requested_by
```

Trong ví dụ, role là điều kiện nền; tenant, trạng thái, hạn mức và separation of duties là các điều kiện bổ sung. Một claim `roles=["finance_approver"]` không đủ để cho phép phê duyệt nếu hóa đơn thuộc tenant khác hoặc chính người phê duyệt là người tạo yêu cầu.

Claim trong token có thể cung cấp thuộc tính subject hoặc context. Thuộc tính của resource thường phải lấy từ dữ liệu phía server vì client không được quyền tự khai trạng thái tài nguyên. Thuộc tính môi trường như thời gian, mức rủi ro hoặc thiết bị cũng cần đến từ nguồn đáng tin cậy.

## 8. Đưa role và claim vào access token một cách có kiểm soát

AS có thể phát hành role hoặc claim tùy chỉnh trong access token khi RS cần chúng và hai bên có hợp đồng rõ ràng. Trước khi thêm claim, cần trả lời:

1. Claim do hệ thống nào quản lý và ai có quyền thay đổi?
2. Claim áp dụng toàn cục, theo tenant hay theo resource?
3. Claim có thể thay đổi nhanh đến mức nào?
4. Token sống bao lâu và mức trễ chấp nhận được khi role bị gỡ là bao nhiêu?
5. RS xác minh issuer, audience, token type và định dạng claim thế nào?
6. Có cần tra cứu quyền trực tuyến cho thao tác nhạy cảm không?

Ví dụ payload minh họa:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["orders-api"],
  "client_id": "orders-web",
  "scope": "orders.read orders.write",
  "https://claims.example.com/tenant_id": "tenant-a",
  "https://claims.example.com/roles": ["order_manager"],
  "exp": 1796400000
}
```

Tên claim dạng URI giúp giảm nguy cơ trùng tên với claim chuẩn hoặc claim do nhà cung cấp khác định nghĩa. Đây là ví dụ quy ước riêng; AS và RS phải thống nhất chính xác tên, kiểu dữ liệu, ngữ nghĩa và phạm vi. Không dựa vào một claim `roles` chung chung nếu nhiều issuer có thể phát hành nó với ý nghĩa khác nhau.

RS chỉ dùng claim từ access token đã xác minh theo hợp đồng. Không lấy role từ query parameter, request body, cookie tùy ý hoặc header do client tự gửi. Không dùng role trong ID token để cấp quyền API; ID token dành cho client xác thực, còn RS đánh giá access token theo audience của mình.

### Khi nào không nên nhúng role vào token?

Không nên đưa role/permission đầy đủ vào token khi:

- Người dùng có số lượng quyền rất lớn hoặc danh sách nhóm làm token quá lớn.
- Role thay đổi thường xuyên và việc chấp nhận quyền cũ đến hết hạn token là không phù hợp.
- Quyền phụ thuộc mạnh vào trạng thái tài nguyên hoặc quan hệ động.
- Claim tiết lộ cấu trúc tổ chức hoặc dữ liệu cá nhân không cần thiết cho RS.
- Nhiều RS có cách diễn giải role khác nhau.

Trong các trường hợp này, token có thể chỉ chứa định danh và scope tối thiểu; RS tra cứu policy/permission từ nguồn quản trị quyền có kiểm soát.

## 9. Thay đổi quyền, token cũ và thu hồi

Claim trong access token là ảnh chụp dữ liệu tại thời điểm token được phát hành. Nếu người dùng bị gỡ role sau đó, JWT đã phát hành có thể vẫn chứa role cũ cho đến khi hết hạn, trừ khi RS có cơ chế nhận biết thay đổi hoặc thu hồi.

Các chiến lược phổ biến:

- **Access token lifetime ngắn:** giảm khoảng thời gian role cũ còn xuất hiện trong token.
- **Introspection:** RS hỏi AS token còn active và các thuộc tính liên quan có còn hợp lệ không, theo hợp đồng triển khai.
- **Denylist hoặc token/session version:** chặn token cụ thể hoặc token phát hành trước một mốc thay đổi.
- **Policy lookup trực tuyến:** truy vấn nguồn quyền hiện tại cho thao tác nhạy cảm.
- **Sự kiện thay đổi quyền:** hệ thống quản trị quyền phát sự kiện để RS xóa cache hoặc cập nhật policy state.

Không phải mọi hệ thống đều cần truy vấn quyền trực tuyến cho mọi request. Cần chọn dựa trên mức độ nhạy cảm, tốc độ thay đổi quyền, quy mô và yêu cầu khả dụng. Với thao tác tài chính hoặc quản trị rủi ro cao, có thể yêu cầu trạng thái quyền mới nhất; với dữ liệu ít nhạy cảm, token ngắn hạn và cache có thể phù hợp.

Khi cache role/permission, cần có TTL, cơ chế invalidation và xử lý khi nguồn policy không sẵn sàng. Không cache quyền vô thời hạn. Nếu không thể xác định quyền cho thao tác nhạy cảm theo chính sách fail-closed, từ chối thao tác thay vì mặc định cho phép.

## 10. Nguyên tắc an toàn khi thiết kế role và permission

### Least privilege và deny by default

Chỉ cấp role và permission cần thiết cho công việc. Mọi thao tác không có rule cho phép rõ ràng phải bị từ chối. Không dùng role `admin` làm giải pháp mặc định cho lỗi thiếu quyền.

### Separation of duties

Tách các trách nhiệm có xung đột. Ví dụ người tạo lệnh thanh toán không được tự phê duyệt lệnh đó; người quản trị role không nhất thiết được đọc dữ liệu nghiệp vụ nhạy cảm. Có thể dùng policy kiểm tra `requested_by`, `approved_by` và trạng thái quy trình.

### Phạm vi tenant và resource

Mỗi quyết định cần xác định tenant/resource từ dữ liệu đáng tin cậy phía server. Không chỉ kiểm tra role `tenant_admin`; cần xác nhận role thuộc đúng tenant của tài nguyên. Không tin `tenant_id` do client gửi nếu không đối chiếu với principal và resource.

### Tránh role explosion và privilege creep

Không tạo role riêng cho mọi trường hợp nhỏ; dùng permission và điều kiện policy. Định kỳ rà soát quyền được cấp, quyền tạm thời và role không còn sử dụng. Ghi audit cho việc gán/gỡ role, thay đổi permission và hành động đặc quyền.

### Kiểm tra từng request và từng resource

Không chỉ kiểm tra quyền ở giao diện. API phải xác minh access token và kiểm tra permission tại server cho từng endpoint, method và tài nguyên. Tránh IDOR bằng cách xác minh caller có quan hệ hoặc quyền trên đúng resource ID được yêu cầu.

## 11. Ví dụ quyết định authorization cho API

Giả sử API `POST /tenants/{tenantId}/orders/{orderId}/cancel` cho phép hủy đơn. Một quyết định có thể gồm:

1. Xác minh access token: chữ ký/opaque status, issuer, audience, thời hạn và token type.
2. Kiểm tra token có scope `orders.write` theo hợp đồng.
3. Xác định principal bằng issuer và subject/client phù hợp với grant.
4. Đọc tenant và order từ hệ thống dữ liệu phía server.
5. Kiểm tra principal có role/permission phù hợp trong tenant đó, ví dụ `order_manager` ánh xạ tới `order.cancel`.
6. Kiểm tra đơn đang ở trạng thái cho phép hủy, chưa bàn giao và không vi phạm quy trình thanh toán.
7. Ghi audit về chủ thể, tài nguyên, hành động, kết quả và policy version.

Giả mã:

```text
authorize_cancel_order(request, token):
    principal = validate_access_token(token, audience="orders-api")
    require_scope(principal, "orders.write")

    order = load_order_from_server(request.order_id)
    require order.tenant_id == request.tenant_id

    permissions = resolve_permissions(
        principal.subject,
        tenant = order.tenant_id,
        resource = order
    )

    require "order.cancel" in permissions
    require order.status in ["pending", "confirmed"]
    require separation_of_duties_allows(principal, order)

    record_authorization_audit(principal, order, "order.cancel", "allow")
    perform_cancellation(order)
```

Đây là logic khái niệm, không phải một triển khai cụ thể. Trong hệ thống thật, việc tải tài nguyên, kiểm tra tenant và thực hiện thay đổi cần nằm trong giao dịch hoặc cơ chế bảo đảm nhất quán phù hợp để tránh race condition giữa lúc kiểm tra và lúc cập nhật.

## 12. Checklist thiết kế

Trước khi đưa mô hình role, permission và claim vào môi trường thật, hãy xác nhận:

1. Role, permission, scope và claim được định nghĩa riêng với ngữ nghĩa rõ ràng.
2. Role có phạm vi global, tenant, resource hoặc thời hạn được mô hình hóa rõ.
3. Permission mô tả hành động cụ thể và được kiểm tra tại API, không chỉ tại giao diện.
4. Claim chỉ được tin sau khi token được xác minh; issuer, audience, token type và thời hạn đều hợp lệ.
5. Claim tùy chỉnh có namespace/quy ước, kiểu dữ liệu, nguồn quản lý và phạm vi được thống nhất giữa AS và RS.
6. Không dùng ID token làm access token; không lấy role/tenant từ request do client tự khai làm dữ liệu tin cậy.
7. OAuth scope được kiểm tra riêng với permission nghiệp vụ; token có scope không mặc nhiên cho phép mọi tài nguyên.
8. Policy kết hợp RBAC với ABAC/ReBAC khi cần tenant, ownership, trạng thái, hạn mức hoặc quan hệ.
9. Có deny-by-default, least privilege và separation of duties cho hành động nhạy cảm.
10. Có chiến lược cập nhật/thu hồi role và permission, TTL cache và xử lý token cũ.
11. Không đưa quá nhiều role/claim hoặc dữ liệu nhạy cảm vào access token.
12. Ghi audit cho việc thay đổi role/permission và quyết định authorization quan trọng; không ghi token hoặc secret.
13. Kiểm thử truy cập chéo tenant, IDOR, role bị gỡ, token cũ, scope thiếu, quyền tạm thời hết hạn và hành động xung đột trách nhiệm.

Role mô tả trách nhiệm, permission mô tả hành động được phép xem xét, còn claim cung cấp dữ liệu có nguồn phát hành để policy đánh giá. OAuth scope xác định phạm vi quyền của client đối với API và cần được kiểm tra độc lập. Khi kết hợp các khái niệm này với tenant/resource context, điều kiện nghiệp vụ và cơ chế cập nhật quyền, resource server có thể đưa ra quyết định chính xác cho từng request thay vì cấp quyền chỉ dựa trên một nhãn role trong token.
