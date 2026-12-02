# Người dùng thuộc nhiều tổ chức và ngữ cảnh đang hoạt động

Trong nền tảng B2B, một người có thể đồng thời làm việc cho nhiều tổ chức. Lan có thể là quản trị viên tại Acme nhưng chỉ là người học tại Globex. Dùng chung một tài khoản giúp trải nghiệm thuận tiện hơn, nhưng cũng tạo ra một câu hỏi bắt buộc cho mỗi thao tác: **request hiện tại đang hành động trong tổ chức nào và theo quyền nào của tổ chức đó?**

Danh sách membership và ngữ cảnh đang hoạt động không phải cùng một dữ liệu. Membership mô tả quan hệ của người dùng với các tổ chức; ngữ cảnh hoạt động xác định phạm vi mà một request hoặc một phiên làm việc của ứng dụng đang sử dụng.

Bài học tham chiếu Organizations trong Keycloak 26.8.2. Những khả năng scope, mapper và quản lý membership cần đối chiếu đúng phiên bản triển khai. Các ví dụ áp dụng đa nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Một danh tính, nhiều quan hệ và nhiều tập quyền

Giả sử Lan là một user trong realm `learning-b2b`:

| Organization | Quan hệ | Quyền trong sản phẩm |
|---|---|---|
| Acme | Thành viên | Quản lý lớp học và mời người học |
| Globex | Thành viên | Xem khóa học được cấp |
| Initech | Không phải thành viên | Không có quyền truy cập theo membership |

Cặp issuer/subject xác định Lan trong không gian danh tính của realm. Cặp đó không tự xác định tenant đang được dùng hoặc quyền ở tenant nào.

Theo mô hình Organizations, user realm có thể liên kết với nhiều tổ chức; quản lý membership không yêu cầu tạo một user local mới cho mỗi tổ chức. Xem [Managing members của Keycloak 26.8.2](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_members).

Cần phân biệt ít nhất ba dữ liệu:

```text
Danh tính: Lan là ai trong realm?
Membership: Lan thuộc những tổ chức nào?
Ngữ cảnh request: Lan đang làm gì trong tổ chức nào?
```

Không đặt một thuộc tính user toàn cục như `currentOrganization=acme` rồi dùng nó cho mọi ứng dụng và mọi tab. Người dùng có thể đang mở Acme ở tab này và Globex ở tab khác. Một trường toàn cục thay đổi âm thầm có thể làm request được xử lý sai ngữ cảnh.

## 2. Ngữ cảnh đang hoạt động thuộc về đường xử lý cụ thể

Một active context có thể được ứng dụng biểu diễn bằng route, session phía máy chủ hoặc một trạng thái request được thiết kế rõ ràng. Dù chọn cách nào, phía máy chủ vẫn phải kiểm tra nó với bằng chứng danh tính và quyền.

Ví dụ các route:

```text
/tenants/acme/courses
/tenants/globex/courses
```

Tên `acme` trong URL là một lựa chọn tenant. Nó chưa phải bằng chứng Lan thuộc Acme. API cần ánh xạ route vào tenant đã biết, sau đó kiểm tra membership và hành động được yêu cầu.

Một context được xác nhận ở máy chủ có thể gồm:

```text
issuer
subject
active_tenant_id
organization_id hoặc mapping phù hợp
nguồn quyền dùng để đánh giá
thời điểm/phiên bản bằng chứng nếu được quản lý
```

Đây là cấu trúc khái niệm của ứng dụng, không phải tập claim bắt buộc hoặc một trường active-organization chuẩn của Keycloak.

Nếu tenant xuất hiện đồng thời ở path, header và request body, phải có một nguồn có thẩm quyền hoặc quy tắc từ chối mâu thuẫn. Không kiểm tra quyền theo header Acme rồi dùng `tenantId=globex` từ body để ghi dữ liệu.

## 3. Yêu cầu organization scope để lấy ngữ cảnh token phù hợp

Keycloak có cơ chế đưa thông tin organization vào token thông qua scope và mapper. Theo tài liệu 26.8.2, những dạng yêu cầu chính gồm:

| Dạng scope | Mục đích |
|---|---|
| `organization` | Chọn ngữ cảnh một tổ chức; nếu có nhiều membership, có thể cần bước chọn tổ chức trong luồng xác thực |
| `organization:acme` | Yêu cầu tổ chức có alias `acme` |
| `organization:*` | Yêu cầu thông tin các tổ chức mà user là thành viên |
| Nhiều scope cụ thể | Ví dụ `organization:acme organization:globex`, theo khả năng phiên bản |

Không trộn tùy ý các dạng scope khác nhau trong cùng request. Tài liệu phiên bản này nêu rằng request alias không tồn tại hoặc không phù hợp membership sẽ bị từ chối. Xem [Mapping organization claims](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_mapping_organization_claims).

Một phần authorization request minh họa:

```text
client_id=learning-portal
response_type=code
scope=openid organization:acme
```

Đây chỉ là phần liên quan organization. Giao dịch đăng nhập thật vẫn phải có redirect URI, state, PKCE và các ràng buộc OIDC tương ứng với loại client.

### 3.1. Mapper quyết định dữ liệu được xuất

Không giả định ID, group, role hoặc mọi thuộc tính tổ chức đều có trong token theo mặc định. Cần cấu hình mapper và loại token đích theo hợp đồng ứng dụng. Chẳng hạn tùy chọn đưa organization ID vào claim cần được bật nếu API dựa trên ID đó.

Thông tin hiển thị trong ID Token ở frontend không tự đồng nghĩa access token gửi API có cùng dữ liệu. Phải kiểm tra token và mapper đúng cho resource server.

### 3.2. Refresh không phải lệnh đổi tổ chức mặc định

Không giả định gọi `updateToken()` hoặc refresh token hiện có sẽ chuyển từ Acme sang Globex. Token refresh và thay đổi scope/ngữ cảnh có những ràng buộc giao thức riêng.

Ứng dụng cần bắt đầu authorization request với tổ chức mong muốn hoặc dùng cơ chế đổi ngữ cảnh được phiên bản và thư viện hỗ trợ rõ ràng. SSO có thể giúp người dùng không phải nhập lại mật khẩu, nhưng ứng dụng vẫn phải nhận và kiểm tra kết quả giao dịch mới.

## 4. Hai mô hình token cần lựa chọn có chủ đích

### 4.1. Token chứa một organization context

Ví dụ phần payload sau khi mapper phù hợp đã được cấu hình:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    }
  }
}
```

Token này có thông tin Acme trong claim tổ chức. API có thể yêu cầu tổ chức tương ứng với tenant của request phải hiện diện theo hợp đồng đã chọn.

Ưu điểm là phạm vi sử dụng dễ giải thích hơn. Khi chuyển tổ chức, ứng dụng cần nhận bằng chứng mới phù hợp; không chỉ sửa tên organization trên giao diện rồi tiếp tục gửi token cũ.

Tuy nhiên, chỉ chọn một organization scope không tự chứng minh mọi role ở các claim khác đã được giới hạn vào tổ chức đó. Cần xem mapper và nguồn quyền thực tế.

### 4.2. Token chứa nhiều organization

Ví dụ minh họa:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    },
    "globex": {
      "id": "organization-id-globex"
    }
  }
}
```

Token thể hiện nhiều quan hệ; nó không tự chọn một tổ chức đang hoạt động cho mọi request. API vẫn nhận một lựa chọn tenant cụ thể và kiểm tra request trong phạm vi đó.

Không chọn phần tử đầu tiên của object để làm tenant mặc định. Thứ tự serialization không phải lựa chọn của người dùng hoặc quy tắc phân quyền. Nếu không thể xác định một ngữ cảnh duy nhất theo hợp đồng, ứng dụng cần yêu cầu lựa chọn rõ ràng hoặc từ chối thao tác.

| Tiêu chí | Một organization trong ngữ cảnh token | Nhiều organization trong token |
|---|---|---|
| Chuyển ngữ cảnh | Thường cần lấy token/ngữ cảnh mới phù hợp | Có thể dùng lựa chọn request nếu hợp đồng cho phép |
| Trách nhiệm API | Khớp tenant với context token và quyền tương ứng | Chọn đúng organization trong bằng chứng nhiều tổ chức |
| Rủi ro cần tránh | Token cũ bị dùng sau khi UI đã chuyển | Ghép membership/quyền nhiều tổ chức thành quyền chung |
| Dữ liệu được phát hành | Có thể hạn chế thông tin tổ chức không cần thiết | Có thể lộ nhiều metadata hơn nếu mapper xuất rộng |

## 5. Quyền phải được đọc trong đúng tổ chức

Một lỗi đặc biệt nguy hiểm là gom role từ các organization thành một tập chung rồi kiểm tra `admin` mà không giữ nguồn của role.

Giả sử dữ liệu quyền có ý nghĩa:

```text
Acme:   course-manager
Globex: learner
```

Nếu backend biến nó thành:

```text
Lan có các role: course-manager, learner
```

rồi áp dụng `course-manager` cho Globex, ranh giới tenant đã bị mất.

### 5.1. Cẩn trọng với các claim role chung

Tài liệu Keycloak 26.8.2 mô tả mapper đưa group role mappings vào bên trong `organization` claim theo từng tổ chức. Đồng thời, các claim role chuẩn ở cấp chung có thể chứa role từ các group, bao gồm organization groups, theo cơ chế mapping hiện hành. Vì vậy không suy ra rằng role ở cấp chung luôn có cùng phạm vi với active organization. Xem [Organization groups và token mapping](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_groups_).

Ứng dụng cần một hợp đồng nguồn quyền rõ ràng, chẳng hạn:

- Đọc các role theo organization context đã được ánh xạ phù hợp.
- Hoặc tra entitlement trong hệ thống quyền có khóa gồm subject và tenant.
- Hoặc hỏi PDP với tenant/resource context đáng tin theo thiết kế.

Không lấy role có phạm vi không rõ để suy luận quyền tenant. Một role quản trị toàn nền tảng, nếu sản phẩm có, cũng phải được thiết kế riêng và kiểm soát rõ, không phát sinh do làm mất chiều organization.

### 5.2. Membership không tự là quyền quản trị

Một user được mời vào tổ chức hoặc được thêm qua IdP có thể chỉ cần quyền cơ bản. Quyền mời người khác, cấp role hoặc quản lý thanh toán là các quyền khác.

Không biến mọi member của tổ chức thành admin trong ứng dụng chỉ vì danh tính đã được xác thực bởi IdP doanh nghiệp.

## 6. API phải tạo tenant context đã được xác nhận

Luồng xử lý khái niệm:

```text
handleRequest(request):
    identity = verifyAccessToken(request.token)
    tenant = resolveKnownTenant(request.route)

    requireTenantIsActive(tenant)
    requireOrganizationEvidenceMatches(identity, tenant)

    permissions = resolvePermissionsFor(identity, tenant)
    requirePermission(permissions, request.action, request.resource)

    return executeWithinTenant(tenant, request.resource)
```

`verifyAccessToken` bao gồm kiểm tra issuer, audience, tính toàn vẹn và thời hạn theo hợp đồng token. Không đọc một payload chưa xác minh rồi coi organization claim là bằng chứng. Những yêu cầu kiểm tra issuer/audience được nhấn mạnh trong [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.9).

`requireOrganizationEvidenceMatches` không nhất thiết chỉ đọc một claim. Nguồn membership và độ mới phụ thuộc yêu cầu sản phẩm. Nhưng kết quả phải gắn với tenant của request, không chỉ xác nhận user thuộc ít nhất một organization bất kỳ.

Với dữ liệu cơ sở dữ liệu, điều kiện tenant vẫn cần đi cùng thao tác:

```sql
SELECT id, title
FROM courses
WHERE tenant_id = :authorized_tenant_id
  AND id = :course_id;
```

Việc token chứa Globex không tự làm query bỏ qua điều kiện tenant trở nên an toàn. Job nền, kho tệp, search index và cache cũng phải giữ phạm vi tương ứng.

### 6.1. Nếu không có ngữ cảnh phù hợp

Không tự chuyển sang tenant đầu tiên tìm thấy chỉ để request thành công. Điều này có thể làm thao tác ghi xảy ra ở một tổ chức khác với điều người dùng đang thấy.

Với một hành động nhạy cảm, cần trả lỗi hoặc yêu cầu chọn ngữ cảnh; khi membership đã bị thu hồi, ứng dụng phải bỏ lựa chọn không còn hợp lệ và hướng dẫn chọn tổ chức khác theo khả năng hiện có.

## 7. Chuyển tổ chức là một giao dịch của ứng dụng

Một thao tác chuyển từ Acme sang Globex nên có các trạng thái rõ ràng:

```text
Đang dùng Acme
    -> Người dùng chọn Globex
    -> Đang xác nhận/lấy ngữ cảnh Globex
    -> Nhận và kiểm tra bằng chứng phù hợp
    -> Kích hoạt Globex và tải dữ liệu Globex
```

Nếu bước lấy ngữ cảnh thất bại, giao diện phải biết đang ở trạng thái nào. Không hiển thị tiêu đề Globex nhưng tiếp tục thực hiện thao tác bằng quyền/ngữ cảnh Acme mà không cho người dùng biết.

Một trình tự thực tế gồm:

1. Ghi nhận tổ chức đích và giao dịch chuyển trong phạm vi phiên/tab phù hợp.
2. Tạm dừng các thao tác ghi đang phụ thuộc ngữ cảnh chưa xác định.
3. Lấy hoặc xác nhận token/context mới theo mô hình chọn.
4. Kiểm tra tổ chức nhận được đúng với tổ chức đích và danh tính dự kiến.
5. Thay bộ quyền hiển thị và dữ liệu gắn với tổ chức.
6. Xử lý cache và các request cũ theo quy tắc rõ ràng.

### 7.1. Request đã gửi trước khi chuyển vẫn có ngữ cảnh riêng

Một request Acme có thể hoàn tất sau khi người dùng đã chuyển giao diện sang Globex. Điều đó không tự có nghĩa server xử lý sai: request có thể đã được gửi hợp lệ cho Acme trước đó.

Vấn đề là frontend không được đưa response Acme vào màn hình Globex. Có thể gắn mỗi lần chuyển một mã phiên bản context của tab, rồi chỉ áp dụng response khi tenant và phiên bản còn khớp với request đã tạo.

Hủy request phía browser giúp giảm xử lý không cần thiết, nhưng không bảo đảm server chưa thực hiện tác động. Với thao tác ghi, vẫn cần tenant tường minh, kết quả giao dịch rõ ràng và cơ chế idempotency/đối soát nếu nghiệp vụ yêu cầu.

### 7.2. Return URL và state cũng phải giữ đúng đích

Nếu chuyển tổ chức dẫn đến một vòng authorization, liên kết giao dịch với tổ chức mong muốn bằng trạng thái được kiểm soát. Không tin một `organization` hoặc `returnTo` tùy ý trong callback để tự quyết định quyền hoặc điều hướng đến bất kỳ URL nào.

Khi callback hoàn tất, kiểm tra kết quả rồi mới cập nhật active context. Một giao dịch cũ đến muộn không được tự ghi đè lựa chọn mới hơn của người dùng.

## 8. Nhiều tab, nhiều ứng dụng và session dùng chung

Một người có thể mở:

```text
Tab 1: Acme / quản lý lớp học
Tab 2: Globex / học khóa được cấp
Ứng dụng khác: Acme / báo cáo
```

SSO session chung không buộc ba cửa sổ cùng có một active organization. Cần quyết định sản phẩm có cho phép ngữ cảnh độc lập hay muốn đồng bộ lựa chọn; sau đó triển khai có chủ đích.

Nếu dùng `localStorage` cho một `activeTenant` chung mọi tab, thay đổi ở tab 2 có thể tác động tab 1. Không chỉ xem đây là vấn đề hiển thị: một callback hoặc một hàm API đọc biến global tại thời điểm gửi có thể chọn sai tenant cho thao tác người dùng vừa chuẩn bị.

Một cách tiếp cận là giữ ngữ cảnh theo tab/route và truyền tenant tường minh vào các thao tác cần nó. Nếu muốn đồng bộ giữa tab, cần xử lý sự kiện thay đổi và dừng hoặc tái xác nhận những hành động đang chuẩn bị theo context cũ.

Các ứng dụng khác nhau cũng không được tự suy ra active context chỉ từ việc user đã có SSO. Mỗi ứng dụng cần hợp đồng scope, callback và xử lý lựa chọn phù hợp.

## 9. Cache, job nền và nhật ký phải mang chiều tenant

### 9.1. Cache dữ liệu và quyết định

Những cache sau thường cần tenant context trong key hoặc cơ chế phân vùng tương đương:

- Danh sách khóa học và chi tiết đối tượng.
- Bộ quyền của user.
- Quyết định resource/scope.
- Kết quả tra cứu membership.
- Trạng thái giao diện có dữ liệu riêng của tổ chức.

Key chỉ gồm subject có thể làm kết quả Acme được dùng cho Globex. Key chỉ gồm resource ID cũng chưa đủ nếu ID nghiệp vụ chỉ duy nhất trong từng tenant.

Khi đổi context, không nhất thiết xóa mọi dữ liệu toàn ứng dụng, nhưng phải ngăn dữ liệu và quyền cũ được dùng sai phạm vi. Thời hạn cache vẫn cần phù hợp yêu cầu thu hồi quyền.

### 9.2. Job nền và message

Khi một request tạo công việc bất đồng bộ, message cần mang tenant đã được xác nhận và những thông tin actor cần cho audit theo thiết kế. Worker không được lấy tenant từ một biến “đang hoạt động” toàn cục ở thời điểm thực thi.

Phải xác định công việc dùng quyền ở thời điểm tạo hay cần đánh giá lại trước khi chạy. Với job chạy sau nhiều giờ, membership hoặc quyền có thể đã thay đổi. Một token bearer lưu lâu trong message không tự giải quyết vấn đề này.

Nếu dùng connection pool hoặc cơ chế session dữ liệu có tenant context, cần đảm bảo context được gán và dọn đúng cho mỗi đơn vị xử lý; không để request tiếp theo kế thừa trạng thái của tenant trước.

### 9.3. Audit theo hành động thật

Nhật ký nên ghi subject/issuer, tenant đích đã được xác nhận, hành động, tài nguyên và kết quả. Có thể bổ sung organization ID cùng mã tương quan, nhưng không cần lưu mọi membership hoặc token đầy đủ.

Ghi cả tenant được yêu cầu và tenant đã giải khi cần điều tra lỗi mapping, với phân quyền dữ liệu phù hợp. Một bản ghi chỉ có tên user và route chung khó giải thích sự cố giữa hai organization.

## 10. Membership bị thay đổi trong lúc người dùng đang làm việc

Gỡ Lan khỏi Acme không nhất thiết phải khóa toàn bộ tài khoản nếu Lan còn quan hệ hợp lệ với Globex. Cần phân biệt quyền của tổ chức với trạng thái global của user.

Đồng thời, tài khoản managed có ràng buộc vòng đời riêng; thao tác gỡ có thể ảnh hưởng sự tồn tại của user theo cấu hình. Người vận hành phải hiểu loại membership trước khi dùng thao tác xóa như một biện pháp thu hồi phạm vi hẹp.

Token đã cấp và quyết định đã cache có thể tiếp tục mang trạng thái cũ. Với yêu cầu chặn nhanh, cần một cơ chế kiểm tra hoặc invalidation phù hợp tại nơi thực thi; không chỉ chờ giao diện tải lại danh sách tổ chức.

Nếu Acme bị vô hiệu hóa trong sản phẩm, API phải kiểm tra trạng thái tenant theo hợp đồng. Đừng mặc định sự thay đổi đã đồng bộ đến mọi token, gateway và cache trong cùng một thời điểm.

Ứng dụng cũng cần cập nhật lựa chọn của người dùng: không hiển thị Acme như context dùng được nếu bằng chứng hiện tại không còn cho phép. Tuy nhiên một lỗi làm mới danh sách không được tự chọn Globex cho một thao tác ghi đang nhắm Acme.

## 11. Tình huống kiểm chứng có ý nghĩa

Một bộ tình huống tốt cần cùng một user với quyền khác nhau giữa các tổ chức, thay vì chỉ dùng hai user hoàn toàn độc lập.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Lan quản trị Acme, chỉ học ở Globex | Quyền quản trị Acme không dùng được tại Globex |
| Token một context được gửi cho tenant khác | API từ chối theo hợp đồng, không tự đổi tenant |
| Token nhiều organization, request chọn Acme | API chỉ dùng quyền phù hợp Acme |
| Organization claim vắng hoặc thiếu dữ liệu bắt buộc | Không tự suy ra membership từ email hoặc tên hiển thị |
| Hai tab dùng hai tổ chức | Request và response không lẫn ngữ cảnh |
| Đổi context khi request cũ còn đang chạy | Response cũ không cập nhật màn hình tenant mới |
| Cache đã nóng ở Acme rồi chuyển Globex | Dữ liệu/quyết định cũ không bị dùng sai |
| Scope cụ thể yêu cầu organization ngoài membership | Không có token/ngữ cảnh được chấp nhận trái hợp đồng |
| Thu hồi membership Acme | Quyền Acme bị chặn theo giới hạn đã thiết kế; quan hệ khác được xử lý đúng |
| Job Acme chạy sau khi tab đã chuyển Globex | Worker vẫn dùng tenant của công việc và quy tắc quyền đã xác định |

Cần kiểm tra cả bearer API, cookie session, gateway và luồng bất đồng bộ nếu chúng là các đường truy cập thật. Một bộ chọn organization đúng trên giao diện chưa chứng minh toàn bộ các lớp phía sau giữ đúng context.

## 12. Hợp đồng ngữ cảnh cần được ghi rõ

Tài liệu tích hợp nên xác định nguồn membership, dạng organization scope được dùng, dữ liệu mapper xuất vào access token, cách chọn active tenant và nguồn quyền có thẩm quyền trong tenant đó.

Nó cũng cần mô tả hành vi nhiều tab, thay đổi membership, TTL token/cache và xử lý khi không xác định được context. Khi có nhiều nguồn tenant trong request, phải có quy tắc đối chiếu thay vì để mỗi tầng tự chọn một nguồn.

Mô hình nhiều tổ chức hoạt động an toàn khi cùng một danh tính có thể mang nhiều quan hệ mà mỗi hành động vẫn chỉ sử dụng đúng quyền của phạm vi đã xác nhận. Active context là ràng buộc của request và phiên ứng dụng cần được kiểm chứng, không chỉ là tên tổ chức đang được hiển thị trên màn hình.