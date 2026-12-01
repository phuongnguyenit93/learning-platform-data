# Giới hạn của group khi được dùng thay ranh giới tenant

## Mục tiêu và bối cảnh

Một cách bắt đầu đơn giản cho SaaS đa tenant là tạo cây group trong Keycloak:

```text
/tenants/acme/admins
/tenants/acme/viewers
/tenants/globex/admins
/tenants/globex/viewers
```

Cấu trúc này giúp quản lý thành viên và gán role. Tuy nhiên, tên group không tự tạo ranh giới dữ liệu, issuer, phiên, client hay cấu hình độc lập cho từng tenant. Nếu ứng dụng chỉ kiểm tra một role chung hoặc nhìn người dùng thuộc một group bất kỳ, dữ liệu vẫn có thể bị truy cập chéo tenant.

Sau bài này, người học có thể:

- Phân biệt công dụng của group với yêu cầu cách ly tenant.
- Nhận ra lỗi kế thừa role, mất ngữ cảnh tenant và diễn giải group path quá đơn giản.
- Dùng group làm đầu vào quyền theo một hợp đồng rõ ràng.
- Bảo vệ API, truy vấn, cache và tác vụ nền theo tenant.
- Chọn khi nào mô hình group còn phù hợp, khi nào cần Organizations hoặc realm riêng.

Các ví dụ áp dụng cho security và ứng dụng nói chung, không phụ thuộc ngôn ngữ hay framework.

## 1. Group quản lý tập người dùng và quyền được gán

Trong Keycloak, realm group tập hợp người dùng với attributes và role mappings chung. Group có thể có nhóm con; người dùng có thể thuộc nhiều nhóm và nhận các role/attributes theo quan hệ kế thừa. Xem [Groups trong hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_groups).

Điều đó rất hữu ích cho các trách nhiệm như nhóm kế toán, nhóm vận hành hoặc người xem báo cáo. Nhưng một tenant nghiệp vụ có nhiều chiều khác:

| Chiều cần quản lý | Group có tự giải quyết toàn bộ không? |
|---|---|
| Danh sách thành viên | Có thể biểu diễn membership theo thiết kế |
| Gán một số role/attributes | Có hỗ trợ, kèm kế thừa cần quản trị |
| Quyền trên từng hóa đơn hoặc file | Không tự áp dụng vào database của ứng dụng |
| Issuer và nguồn khóa riêng | Không, realm group vẫn ở trong cùng realm |
| Client/flow/session policy riêng cho mỗi tenant | Không tự được tạo chỉ bởi group |
| Cách ly cache, hàng đợi, object storage | Không |
| Quản trị giới hạn đúng tenant | Cần quyền quản trị và kiểm chứng riêng |
| Vòng đời tenant, mời thành viên, liên kết IdP | Cần mô hình/quy trình bổ sung hoặc tính năng phù hợp |

Có thể xây một hệ thống an toàn dùng group để biểu diễn tenant membership. Nhưng an toàn đến từ các kiểm soát được thiết kế xung quanh dữ liệu nhóm, không đến từ việc có một nhánh tên `/tenants`.

## 2. Ranh giới tenant phải tồn tại trên đường truy cập dữ liệu

Tenant thường là phạm vi tổ chức mà dữ liệu và quyền cần được cách ly. Với một request, hệ thống phải xác định:

```text
Principal nào đang gọi?
Muốn thao tác trong tenant nào?
Principal có quyền trong tenant đó không?
Tài nguyên thực sự thuộc tenant nào?
Hành động đang thực hiện có được cấp trong tenant đó không?
```

Ví dụ:

```http
GET /tenants/globex/invoices/INV-204
Authorization: Bearer <access-token>
```

`globex` trong route là tenant caller yêu cầu truy cập. Nó chưa phải tenant đã được cấp quyền. `INV-204` cũng cần được đối chiếu với tenant thật của bản ghi.

Ngay cả khi token đã có group Acme được phát hành hợp lệ, API vẫn phải chặn yêu cầu tới dữ liệu Globex nếu người dùng không có quyền tương ứng.

Đường đi bảo vệ:

```mermaid
flowchart LR
    T[Access token] --> V[Xác thực issuer, audience, thời hạn và profile]
    R[Route hoặc tenant selector] --> Q[Tenant được yêu cầu]
    V --> A[Đối chiếu membership và quyền trong tenant]
    Q --> A
    A --> D[Truy vấn có phạm vi tenant đã được cấp quyền]
    D --> O[Kiểm tra tài nguyên và hành động]
    O --> C[Trả dữ liệu hoặc thực hiện thay đổi]
```

Group có thể tham gia bước đối chiếu membership và quyền. Nó không tự thêm điều kiện tenant vào mọi truy vấn phía sau.

## 3. Lỗi nguy hiểm: làm phẳng role rồi quên tenant của role

Giả sử Minh thuộc:

```text
/tenants/acme/admins
/tenants/globex/viewers
```

Hai group được gán role:

```text
acme/admins   → tenant-admin
globex/viewers → tenant-viewer
```

Một payload minh họa có thể chứa:

```json
{
  "sub": "user-minh",
  "groups": [
    "/tenants/acme/admins",
    "/tenants/globex/viewers"
  ],
  "realm_access": {
    "roles": ["tenant-admin", "tenant-viewer"]
  }
}
```

Đây là ví dụ về một cấu hình mapper/role dự kiến, không phải tập claim bắt buộc của mọi token Keycloak.

Logic sai:

```text
isMemberOfRequestedTenant(principal, "globex")
AND hasRole(principal, "tenant-admin")
→ Cho phép quản trị Globex
```

Minh có membership Globex nhưng chỉ là viewer. Role admin đến từ Acme. Hai điều kiện đều đúng nhưng bị kết hợp sai ngữ cảnh, khiến quyền quản trị Acme rò sang Globex.

Điều cần diễn đạt là:

```text
hasPermissionInTenant(principal, "globex", "tenant:admin")
```

Một mô hình quyền khái niệm phải giữ được cặp tenant–quyền:

```text
acme   → admin
globex → viewer
```

Đây có thể là quan hệ trong kho phân quyền ứng dụng hoặc dữ liệu token được thiết kế có ngữ cảnh. Không được suy ra cặp đó chỉ từ hai tập độc lập gồm “các tenant” và “các role”.

Tách role theo tên tenant có thể giải quyết một số trường hợp nhỏ, nhưng khi tenant và quyền tăng, số role và cấu hình cũng tăng theo. Cần đánh giá chi phí quản trị thay vì tiếp tục ghép tên vào role vô hạn.

## 4. Kế thừa trong cây nhóm có thể mở rộng phạm vi ngoài dự kiến

Cây nhóm không chỉ là cách sắp xếp giao diện. Gán role ở nhóm cha có thể làm role đó được kế thừa xuống nhiều nhánh.

Ví dụ:

```text
/tenants                  role: tenant-admin
  /acme
    /viewers
  /globex
    /viewers
```

Nếu thiết kế gán role như trên, người ở nhóm viewer có thể nhận quyền rộng từ nhóm cha. Nhãn cuối đường dẫn là `viewers` không loại bỏ role kế thừa.

Một lỗi khác là policy bảo vệ tài nguyên Acme nhưng chọn group `/tenants` và mở rộng sang nhóm con. Khi đó cả nhánh Globex có thể đáp ứng điều kiện membership.

Group-based policy của Authorization Services có tùy chọn `Extend to Children` và nguồn `Groups Claim`; phạm vi được chọn phải được hiểu đúng. Xem [Group-based policy](https://www.keycloak.org/docs/latest/authorization_services/index.html#_policy_group).

Các thay đổi cần xem như thay đổi quyền:

- Thêm role vào nhóm cha.
- Di chuyển một nhóm sang cha khác.
- Thêm subgroup dưới một policy đã mở rộng phạm vi.
- Thay mapper nhóm hoặc role.
- Thay default group cho tài khoản mới.
- Thay mapping từ nhóm bên ngoài qua identity broker/federation.

Không nên coi những thao tác này chỉ là chỉnh cơ cấu tổ chức không ảnh hưởng bảo mật.

## 5. Group path là dữ liệu cần quản trị, không phải tenant ID bền vững tự nhiên

Một ứng dụng có thể tách tenant bằng cách đọc đoạn thứ hai trong `/tenants/acme/admins`. Cách đó tạo phụ thuộc chặt giữa tên hiển thị/cây nhóm và hợp đồng quyền của API.

Các tình huống gây lỗi:

| Thay đổi hoặc dữ liệu | Hậu quả có thể gặp |
|---|---|
| Đổi tên acme | Ứng dụng không tìm thấy membership hoặc ánh xạ sai tenant |
| Di chuyển group | Đường dẫn đổi dù thành viên vẫn là những người cũ |
| Tên nhóm giống nhau ở nhiều nhánh | Chỉ đọc tên ngắn làm mất phạm vi |
| Kiểm tra prefix quá rộng | `/tenants/acme2` có thể bị hiểu như Acme |
| Tên chứa ký tự phân tách | Tự split path có thể diễn giải sai cấu trúc |
| Mapper không phát full path | API nhận ít ngữ cảnh hơn thiết kế |

Nếu dùng group để biểu diễn tenant, nên có danh mục ánh xạ được quản trị giữa group cụ thể và tenant ID. Khi cần dùng group ID, phải thiết kế cách có được ID đó từ nguồn tin cậy; không giả định group ID luôn được phát hành mặc định trong token.

Full group path giúp phân biệt các nhóm trùng tên, nhưng vẫn là một biểu diễn cần quản trị khi đổi cây nhóm. Không sửa chuỗi trên frontend để tự tạo một tenant membership mới.

Đặc biệt, việc một claim có chữ ký bảo vệ nguyên vẹn giá trị path không giải quyết việc API đang diễn giải sai ý nghĩa path đó.

## 6. Membership trong token có giới hạn về phạm vi và độ mới

Token không phải bản sao trực tiếp, tức thời của toàn bộ cấu hình nhóm. Mapper, client scope, role scope và loại token quyết định dữ liệu có mặt.

Không nên suy luận:

```text
Không thấy groups → người dùng chắc chắn không thuộc tenant nào.
Có group Acme → có mọi quyền trên Acme.
Có tenant-admin → là admin của mọi tenant đã tham gia.
Vừa gỡ group → mọi token cũ đã mất hiệu lực.
```

Cần có hợp đồng rõ:

- API đọc membership từ access token hay tra nguồn hiện hành?
- Claim nào, kiểu dữ liệu nào và mapper nào tạo nó?
- Độ cũ tối đa được chấp nhận sau khi membership thay đổi?
- Nếu claim thiếu hoặc nguồn membership lỗi thì xử lý thế nào?
- Token dành cho API nào và đại diện người dùng hay service account?

Không dùng một header tự khai như `X-Groups` hoặc `X-Tenant-Id` làm bằng chứng được cấp quyền. Những trường đó có thể biểu diễn yêu cầu truy cập, nhưng phải được kiểm tra với ngữ cảnh đã xác thực.

Khi gỡ membership, cần tính đến token còn hiệu lực, phiên BFF, cache quyền, nhóm được đồng bộ lại từ IdP và tác vụ đã xếp hàng. Nếu nguồn đồng bộ tự thêm người trở lại, việc Leave Group trên giao diện có thể không hoàn thành mục tiêu offboarding.

## 7. Quản trị group cần được giới hạn giống một quyền quản trị đặc quyền

Nếu group quyết định quyền tenant, người có khả năng thêm thành viên hoặc sửa role của group có thể cấp quyền cho chính mình hoặc người khác.

Một quản trị viên Acme không nên tự động có quyền:

- Thêm mình vào nhóm Globex.
- Gán realm role rộng cho nhóm mình quản lý.
- Di chuyển nhóm Acme dưới một nhóm cha đặc quyền.
- Xem hoặc chỉnh tài khoản ngoài phạm vi được giao.
- Thay mapper/IdP mapping làm tăng quyền toàn realm.

Keycloak có các cơ chế phân quyền quản trị, nhưng phạm vi và semantics khác nhau theo phiên bản. Tạo group tên Acme không tự tạo một tài khoản quản trị chỉ có quyền trên Acme.

Cần kiểm chứng bằng giao diện và Admin API thật với tài khoản được ủy quyền. Tài khoản toàn quyền realm không phải tài khoản phù hợp để chứng minh giới hạn quản trị của khách hàng.

Với người dùng thuộc nhiều tenant, việc được quản lý membership Acme không có nghĩa người quản trị Acme phải được xem toàn bộ hồ sơ hoặc membership Globex của người đó. Phạm vi dữ liệu quản trị cũng cần được xác định riêng.

## 8. Cách ly phải tiếp tục tại database, cache, file và hàng đợi

### 8.1. Truy vấn dữ liệu cần tenant đã được cấp quyền

Pseudocode:

```text
principal = verifyExpectedAccessToken(request.authorization)
requestedTenant = resolveRequestedTenant(request.route)

access = authorizeInTenant(principal, requestedTenant, "invoice:read")
require(access.permitted)

invoice = repository.findInvoice(
    tenantId = access.authorizedTenantId,
    invoiceId = validateInvoiceId(request.route.invoiceId)
)

return mapAllowedFields(invoice)
```

`authorizeInTenant` là logic khái niệm của ứng dụng. Nó có thể sử dụng group làm một nguồn dữ kiện, nhưng phải trả về kết quả gắn với đúng tenant và hành động.

Ví dụ truy vấn có tham số:

```sql
SELECT id, number, total_amount
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND id = :invoice_id;
```

`authorized_tenant_id` đến từ kết quả kiểm tra quyền, không lấy nguyên từ body request. Tham số hóa SQL giúp xử lý giá trị an toàn; bản thân nó không chứng minh tenant đã được cấp quyền.

Nếu dùng row-level security hoặc schema/database riêng, cần cấu hình và kiểm chứng tương ứng, bao gồm kết nối được tái sử dụng. Không để context tenant của request trước tồn tại trên một connection phục vụ request sau.

### 8.2. Cache phải giữ ngữ cảnh tenant và quyền

Một cache key như:

```text
invoice:INV-204
```

có thể không đủ nếu ID chỉ duy nhất trong mỗi tenant hoặc giá trị phụ thuộc tenant. Một mẫu khái niệm rõ hơn là:

```text
tenant:{authorizedTenantId}:invoice:{invoiceId}:view:{permissionVersion}
```

Nếu dữ liệu khác nhau theo người dùng, cần thêm phạm vi subject/quyền phù hợp. Dù key đã tách tenant, phải kiểm tra quyền trước khi trả dữ liệu cache.

OWASP nhấn mạnh việc tenant context phải được thực thi tại dữ liệu, cache và các thành phần dùng chung. Xem [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

### 8.3. File và tác vụ nền cũng cần ràng buộc tenant

Đường dẫn object có prefix tenant hỗ trợ tổ chức dữ liệu nhưng không tự là phân quyền. API tải file, signed URL, quyền kho đối tượng và quy trình export phải được giới hạn tương ứng.

Worker không có cây group của browser theo một cách tự nhiên. Job cần tenant và phạm vi xử lý được server tạo hoặc xác minh, gắn với yêu cầu đã được cấp quyền. Không cho caller đưa một tenant ID vào hàng đợi rồi để worker đặc quyền tin ngay.

Tương tự, API tìm kiếm và xuất danh sách không được bảo vệ chỉ vì API chi tiết đã kiểm tra group. Mọi đường trả dữ liệu đều cần cùng nguyên tắc tenant.

## 9. Organization groups giải quyết thêm cấu trúc, nhưng vẫn cần kiểm soát dữ liệu

Organizations cung cấp mô hình tổ chức và membership rõ hơn cho một số trường hợp B2B. Từ Keycloak 26.6, organization groups có cây nhóm riêng theo organization; hai tổ chức có thể có cùng đường dẫn nhóm mà không phải cùng một nhóm. Xem [Keycloak 26.6 release](https://www.keycloak.org/2026/04/keycloak-2660-released).

Điều này giảm phụ thuộc vào một cây realm group dùng chung cho mọi khách hàng. Nhưng organization group không tự thêm tenant filter vào API hoặc tạo issuer riêng.

Từ mốc 26.7, khả năng gán realm/client role cho organization groups được mở rộng; mapper có thể đưa thông tin role theo ngữ cảnh organization. Cần đối chiếu cấu trúc token thực tế trước khi diễn giải quyền, theo [Keycloak 26.7 release](https://www.keycloak.org/2026/07/keycloak-2670-released).

Đừng làm phẳng mọi role từ các organization rồi quay lại lỗi “admin ở một nơi là admin ở mọi nơi”. Ngữ cảnh cần được giữ tới điểm thực thi.

Organization groups cũng có giới hạn tích hợp riêng; tài liệu phiên bản hiện hành không coi chúng là thay thế trực tiếp cho realm group trong Authorization Services group policies. Vì vậy, lựa chọn Organizations cần được kiểm chứng theo các chức năng mà ứng dụng thực sự dùng.

## 10. Chọn mô hình theo mức cách ly cần thiết

| Mô hình | Có thể phù hợp khi | Trách nhiệm còn lại |
|---|---|---|
| Một realm, dùng group làm dữ kiện membership | Mô hình đơn giản, cùng chính sách danh tính, ứng dụng kiểm soát tenant đầy đủ | Quyền theo tenant, quản trị group, mapping, dữ liệu và cache |
| Một realm, dùng Organizations | Cần mô hình tổ chức, onboarding và IdP/membership B2B theo khả năng phiên bản | Phân quyền nghiệp vụ và cách ly dữ liệu vẫn tại ứng dụng |
| Realm riêng theo tenant | Cần miền issuer, người dùng, client và cấu hình danh tính tách rõ hơn | Vận hành nhiều realm và cấu hình API chấp nhận đúng issuer |
| Deployment/hạ tầng riêng theo tenant | Yêu cầu cách ly tài nguyên hoặc phạm vi sự cố mạnh hơn | Chi phí vận hành, đồng bộ chính sách và tích hợp ứng dụng |

Realm riêng cũng không tự làm database SaaS được cách ly nếu API vẫn truy vấn sai phạm vi. Ngược lại, nhiều tenant dùng chung realm có thể được bảo vệ nếu mọi kiểm soát ứng dụng phù hợp và yêu cầu cách ly cho phép mô hình đó.

Nếu nhận token từ nhiều realm, API cần danh mục issuer được phép và quy tắc ánh xạ issuer–tenant. Không tin một issuer bất kỳ chỉ vì nó xuất hiện trong token rồi tự tải khóa từ URL tương ứng.

Mục tiêu là chọn ranh giới đáp ứng yêu cầu cụ thể, không dùng nhiều group hơn để mô phỏng những đặc tính mà group không cung cấp.

## 11. Dấu hiệu cần xem lại mô hình group hiện tại

Những dấu hiệu thường gặp:

- Số group/role tăng theo mọi tổ hợp tenant, dự án và hành động.
- API phải tự parse nhiều quy ước tên group khác nhau.
- Một user có nhiều tenant khiến quyền bắt đầu bị gộp sai.
- Đổi cây nhóm làm client mất quyền hoặc mở quyền ngoài dự kiến.
- Quản trị viên tenant cần thao tác ngày càng rộng trong realm.
- Chính sách đăng nhập, IdP hoặc vòng đời tài khoản giữa khách hàng khác nhau rõ rệt.
- Các lỗi cách ly chỉ được phát hiện ở export, cache hoặc worker sau khi UI đã có kiểm tra group.

Khi chuyển mô hình, cần duy trì mapping giữa danh tính, tenant và quyền; không tạo các group mới rồi gán chồng trong thời gian dài mà chưa xác định nhánh nào là nguồn quyền chính.

Một kế hoạch chuyển đổi có thể bắt đầu bằng danh mục group hiện tại, quyền kế thừa, mapper, các API tiêu thụ claim và nguồn đồng bộ membership. Sau đó xác định hợp đồng tenant mới và chạy đối chiếu các ca cho phép/từ chối trước khi bỏ cơ chế cũ.

## 12. Ma trận kiểm chứng ranh giới tenant

Bảng này là tiêu chí kiểm chứng, chưa phải kết quả chạy thử một deployment cụ thể.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Admin Acme, viewer Globex yêu cầu quản trị Globex | Từ chối; không dùng role admin Acme để vượt quyền |
| Thành viên Acme sửa tenant ID trên route | Không truy cập dữ liệu tenant khác |
| Role được thêm vào nhóm cha | Phạm vi kế thừa được phát hiện và rà soát |
| Policy mở Extend to Children ở nhóm rộng | Không cấp quyền các nhánh tenant ngoài mục tiêu |
| Group đổi tên hoặc di chuyển | Mapping được cập nhật có kiểm soát, không diễn giải sai tenant |
| Token không có claim nhóm theo mapper hiện tại | Không fallback thành truy cập toàn bộ tenant |
| Token cũ sau khi rời group | Quyền bị thu hồi trong giới hạn thời gian đã định nghĩa |
| Quản trị viên Acme gọi Admin API sửa Globex | Bị từ chối theo cơ chế quản trị được cấu hình |
| Cache đã có dữ liệu cùng ID từ tenant khác | Không trả nhầm dữ liệu |
| Connection/job được tái sử dụng | Không giữ context tenant của công việc trước |
| Export hoặc tìm kiếm nhiều bản ghi | Chỉ trả dữ liệu thuộc phạm vi đã được cấp quyền |
| Nâng cấp Organization groups/role mapper | Cấu trúc và semantics quyền theo tenant vẫn đúng |

Một ranh giới tenant có hiệu lực khi principal chỉ dùng được quyền đã cấp trong đúng phạm vi dữ liệu, kể cả khi đổi ID, chuyển client, dùng token cũ hoặc đi qua tác vụ nền. Group hỗ trợ quản lý người dùng và truyền dữ kiện quyền; ứng dụng phải giữ ngữ cảnh tenant và thực thi ranh giới đó ở mọi đường truy cập.