# Admin roles và nguyên tắc quyền tối thiểu

Quyền quản trị Keycloak có thể thay đổi cách người dùng đăng nhập, quyền mà ứng dụng nhận được và những nguồn danh tính được tin cậy. Vì vậy, một tài khoản chỉ cần hỗ trợ người dùng không nên được cấp quyền sửa toàn bộ realm; một job đồng bộ một client không nên trở thành quản trị viên của cả hệ thống.

**Nguyên tắc quyền tối thiểu** yêu cầu chỉ cấp những khả năng cần cho nhiệm vụ, trên đúng tài nguyên, trong đúng phạm vi và khoảng thời gian cần thiết. Để áp dụng nguyên tắc này trong Keycloak, cần hiểu cả admin role rộng, quyền được thừa kế và cơ chế phân quyền quản trị chi tiết.

Bài học tham chiếu Keycloak 26.8.2, áp dụng cho Admin Console, Admin REST API, CLI và automation đa nền tảng. Nội dung không phụ thuộc Java hoặc Spring.

## 1. Quyền quản trị khác quyền sử dụng ứng dụng

Một role nghiệp vụ như `course-manager` có thể cho phép quản lý khóa học trong sản phẩm. Nó không tự cho phép sửa user, client hoặc cấu hình Keycloak.

Ngược lại, một admin role Keycloak có thể tác động đến nền tảng danh tính dù người đó không có quyền nghiệp vụ trong ứng dụng. Ví dụ sửa client mapper hoặc identity provider có thể làm thay đổi token hoặc nguồn xác thực mà ứng dụng tin.

| Loại quyền | Tài nguyên được tác động | Ví dụ |
|---|---|---|
| Role ứng dụng | Chức năng hoặc dữ liệu sản phẩm | Duyệt nội dung khóa học |
| Admin role Keycloak | Tài nguyên quản trị danh tính | Xem user, sửa client, cấu hình realm |
| Fine-grained admin permission | Phạm vi tài nguyên/thao tác quản trị đã được giới hạn | Chỉ quản lý một client hoặc một nhóm user |
| Quyền hạ tầng | Máy chủ, database, secret, deployment | Đổi cấu hình chạy hoặc đọc dữ liệu nền |

Tên role `admin` trong một ứng dụng không đồng nghĩa với `admin` ở master realm. Khi ghi tài liệu cấp quyền, phải nêu rõ realm, client chứa role và đối tượng nhận quyền.

## 2. Ba mức quản trị cần phân biệt

Theo tài liệu Keycloak, các mức quan trọng gồm:

| Mức | Quyền tiêu biểu | Phạm vi |
|---|---|---|
| Server administrator | `admin` ở master realm | Quản trị nhiều realm trên server theo quyền cấp này |
| Realm administrator | `realm-admin` của realm đích | Quản trị đầy đủ tài nguyên và thao tác của realm đó |
| Delegated administrator | Quyền quản trị chi tiết phù hợp | Chỉ những tài nguyên và thao tác được cho phép |

Server administrator và realm administrator không bị thu hẹp bởi những fine-grained permission được tạo cho delegated admin. Mô hình được mô tả trong [Managing access to realm resources](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_realm_management).

### 2.1. Master realm là phạm vi cần giữ chặt

Master realm có các khả năng quản trị cấp server và cơ chế cấp quyền quản trị tới các realm cụ thể. Không dùng tài khoản quản trị toàn server làm tài khoản automation mặc định chỉ vì nó đã hoạt động trong thử nghiệm ban đầu.

Một tác vụ chỉ phục vụ `learning-prod` cần quyền được xác định cho realm đó. Chạy API với đường dẫn realm đích không tự làm giảm quyền của một token có đặc quyền rộng hơn.

### 2.2. Realm riêng không loại bỏ mọi rủi ro dùng chung

Quyền quản trị realm A không nên tự trở thành quyền realm B theo cấu hình thông thường. Nhưng nếu hai realm cùng một deployment, quyền hạ tầng hoặc đặc quyền server vẫn là ranh giới khác cần quản lý.

Không dùng kiểm soát role trong Admin Console như bằng chứng rằng người có quyền đọc database hoặc quản lý toàn bộ secret đã bị giới hạn tương tự.

## 3. Những role quản trị thường gặp

Mỗi realm có client tích hợp `realm-management`, chứa các client role phục vụ quản trị realm. Danh sách và cách dùng được trình bày trong [Dedicated realm admin consoles](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_per_realm_admin_permissions).

| Nhóm role | Mục đích tổng quát | Điều cần xem trước khi cấp |
|---|---|---|
| `query-users`, `query-groups`, `query-clients`, `query-organizations` | Khả năng truy vấn/khu vực tương ứng trong giao diện quản trị | Không đồng nhất với quyền xem mọi dữ liệu; kết quả còn phụ thuộc cơ chế quyền và phiên bản |
| `view-users`, `view-clients`, `view-realm` | Khả năng xem tài nguyên tương ứng | Phạm vi xem có thể rộng hơn một nhóm hoặc một tenant |
| `manage-users` | Quản lý user | Có thể vượt xa một nhu cầu đọc hoặc hỗ trợ hẹp |
| `manage-clients` | Quản lý client | Cấu hình client có thể tác động redirect, token, credential và tích hợp |
| `manage-identity-providers` | Quản lý nguồn danh tính ngoài | Tác động tới trust, broker và mapping danh tính |
| `manage-organizations` | Quản lý tổ chức theo phạm vi role | Không mặc định chỉ organization mà admin đang là thành viên |
| `manage-realm` | Quản lý cấu hình realm | Cần rà tác động đến xác thực và chính sách dùng chung |
| `view-events`, `manage-events` | Xem/quản lý sự kiện theo khả năng tương ứng | Audit có dữ liệu nhạy cảm và cần được bảo toàn |
| `impersonation` | Khả năng hoạt động dưới danh tính người dùng theo cơ chế sản phẩm | Phạm vi và truy vết cần được xác định riêng |
| `realm-admin` | Tập quyền quản trị realm rất rộng | Không phải lựa chọn mặc định để sửa lỗi thiếu quyền |

Bảng mô tả mục đích, không phải danh sách quyền tối thiểu cho mọi endpoint. Một thao tác cụ thể có thể yêu cầu kết hợp quyền và điều kiện; cần đối chiếu API cùng phiên bản đang dùng.

`view` cũng không đồng nghĩa không có rủi ro. Xem user hoặc event có thể làm lộ thuộc tính cá nhân, liên kết danh tính hoặc dữ liệu hoạt động mà một vai trò hỗ trợ không cần đọc trên toàn realm.

## 4. Quyền thực tế có thể đến từ nhiều đường

Một user hoặc service account có thể nhận quyền qua:

```text
Role gán trực tiếp
    + Role từ group và quan hệ group được áp dụng
    + Role được bao hàm qua composite role
    + Mapping từ nguồn danh tính theo cấu hình
    -> Tập quyền cần được đánh giá cùng client/token và endpoint
```

Đây là sơ đồ đường cấp quyền, không phải công thức thay thế toàn bộ cơ chế kiểm tra của Keycloak.

### 4.1. Composite role làm gọn cấu hình nhưng có thể giấu đặc quyền

Một composite tên `support-team` có thể chứa `view-users`, nhưng cũng có thể vô tình chứa `manage-users` hoặc một composite quản trị khác. Đánh giá theo tên hiển thị của composite là chưa đủ; cần mở rộng các role con.

Khi thay đổi một composite dùng chung, mọi đối tượng nhận composite có thể bị ảnh hưởng. Việc thêm một role mạnh vào composite để hỗ trợ một người có thể mở rộng quyền cho cả nhóm.

### 4.2. Gỡ một role trực tiếp chưa chắc đã thu hồi được quyền

Nếu user vẫn nhận role đó qua group hoặc composite, quyền còn tồn tại. Quy trình thu hồi cần tìm nguồn gán thực sự và kiểm chứng bằng khả năng API sau khi xử lý token/session phù hợp.

Cũng cần rà role mặc định hoặc các mapper có thể cấp lại quyền ở lần đăng nhập/sync tiếp theo. Một thao tác xóa role hôm nay không có tác dụng lâu dài nếu nguồn có thẩm quyền vẫn tái gán nó ngày mai.

### 4.3. Client scope và loại token cũng liên quan

Role được gán cho user/service account chưa tự chứng minh mọi token xin từ mọi client đều được dùng để thực hiện quyền đó. Client scope, role scope mapping và cơ chế đánh giá tương ứng có thể giới hạn ngữ cảnh sử dụng.

Ngược lại, đừng kết luận không có quyền chỉ vì một token không hiện claim theo hình dạng quen thuộc; phiên bản hoặc client có thể dùng loại token và cơ chế tra quyền khác. Token là dữ liệu chẩn đoán trong đúng hợp đồng; phép kiểm tra quyết định vẫn là hành vi của endpoint theo cấu hình thực tế.

Không sửa payload JWT hoặc thêm chuỗi role vào request để cấp quyền. Role mapping và policy phải được thay đổi bằng giao diện quản trị được phép.

## 5. Fine-grained admin permissions giúp giới hạn tài nguyên

Admin role rộng thuận tiện cho phân công theo loại công việc nhưng thường chưa đủ khi cần “chỉ quản lý user của nhóm A” hoặc “chỉ cập nhật client X”. Fine-grained admin permissions — FGAP — cho phép biểu diễn điều kiện theo tài nguyên và thao tác mà phiên bản hỗ trợ.

FGAP phục vụ thao tác quản trị Keycloak qua Admin Console và Admin API. Nó không tự tạo quyền trên khóa học, hóa đơn hoặc dữ liệu riêng của ứng dụng.

### 5.1. Không cấp role rộng rồi kỳ vọng FGAP thu hẹp nó

Một lỗi thiết kế thường gặp:

```text
Mục tiêu: chỉ quản lý client learning-portal
Cấu hình:
    - cấp manage-clients trên realm
    - thêm permission chỉ cho learning-portal
Kỳ vọng sai: permission chi tiết sẽ tự chặn mọi client khác
```

Theo tài liệu Keycloak, các admin role rộng liên quan có thể bỏ qua cơ chế FGAP đối với tài nguyên đó. Vì vậy phải rà và loại những đường cấp quyền rộng không cần thiết trước khi dựa vào permission chi tiết. Xem [Delegating realm administration using permissions](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Không mặc định có một quy tắc “deny chi tiết luôn thắng mọi admin role”. Server/realm admin đặc quyền không phải đối tượng mà các giới hạn delegated permission sẽ tự thu hẹp.

### 5.2. View, manage và các scope chuyên biệt không đồng nghĩa nhau

Trong mô hình FGAP hiện hành được tham chiếu, các scope quản trị có tính độc lập; `manage` không tự kéo theo `view` theo một quan hệ bắc cầu chung. Một số loại tài nguyên còn có scope riêng cho role mapping, group membership, reset password hoặc impersonation.

Cần chọn đúng khả năng cho nhu cầu thực tế và kiểm tra các quan hệ giữa hai đầu của thao tác. Chẳng hạn thay đổi group membership có thể liên quan cả user lẫn group đích. Không sửa bằng cách cấp thêm toàn bộ quyền quản trị chỉ vì UI chưa hiện đủ mục.

Các phiên bản FGAP có khác biệt đáng kể. Cấu hình phải được đối chiếu với bản Keycloak đang chạy, không lấy một ví dụ FGAP cũ rồi giả định policy và scope còn nguyên ngữ nghĩa.

## 6. Bắt đầu từ nhiệm vụ, không bắt đầu từ danh sách role

Một yêu cầu cấp quyền nên có dạng:

```text
Chủ thể: helpdesk-lan
Nhiệm vụ: xem thông tin hỗ trợ và xử lý mật khẩu cho user thuộc nhóm được giao
Tài nguyên: tập user đã xác định trong learning-prod
Không gian: realm learning-prod
Nguồn quyền: role/FGAP đã thiết kế
Thời hạn và chủ sở hữu: được ghi nhận trong quy trình quản trị
```

Các giới hạn là một phần của nhiệm vụ, không phải phần bổ sung sau khi đã cấp quyền mạnh.

### 6.1. Helpdesk

Nếu nhu cầu chỉ là hỗ trợ một tập user, cần đánh giá quyền xem phù hợp và khả năng reset tương ứng, giới hạn theo tài nguyên nếu có yêu cầu. Không tự thêm impersonation, quản lý client hoặc sửa realm.

Reset credential là thao tác mạnh vì có thể ảnh hưởng khả năng truy cập tài khoản. Phải xác định user nhạy cảm nào không thuộc phạm vi hỗ trợ thường ngày và cách kiểm chứng chính sách đó.

### 6.2. Automation deployment

Nếu pipeline chỉ cần cập nhật một client đã được giao, dùng danh tính máy riêng và phạm vi phù hợp client đó. Không cho pipeline quản lý user hoặc identity provider nếu nhiệm vụ không yêu cầu.

Việc sửa redirect URI, mapper hoặc client scope có thể làm thay đổi ranh giới bảo mật của ứng dụng. “Chỉ sửa client” vẫn là một quyền quản trị cần được đánh giá, không phải thao tác cấu hình ít ảnh hưởng mặc định.

### 6.3. Audit và quan sát

Một danh tính đọc sự kiện cần phạm vi và dữ liệu phù hợp, không cần quyền xóa sự kiện hoặc thay đổi cấu hình logging chỉ để xuất báo cáo.

Nếu cần dữ liệu đã lọc theo tenant, phải xác nhận API/quyền thực tế có cung cấp đúng giới hạn đó. Không cấp đọc toàn realm rồi trông cậy vào giao diện báo cáo để che dữ liệu không thuộc phạm vi.

## 7. Những đường leo thang quyền cần xem khi phân công

Đánh giá khả năng theo kết quả cuối cùng, không chỉ tên endpoint.

| Khả năng được cấp | Điều cần phân tích |
|---|---|
| Gán role cho user hoặc group | Có thể gán role mạnh hơn nhu cầu hoặc gán cho chính mình không? |
| Sửa composite role | Có thể làm nhiều tài khoản nhận thêm quyền qua composite không? |
| Quản lý group membership | Group đích có chứa quyền quản trị hoặc quyền nhạy cảm không? |
| Reset credential/impersonation | Có thể kiểm soát hoặc truy cập danh tính ngoài phạm vi không? |
| Sửa client/mapper | Có thể thay đổi nơi trả token hoặc claim quyền không? |
| Sửa IdP | Có thể thay nguồn danh tính, mapping hoặc đích nhận credential không? |
| Sửa chính sách quản trị | Có thể tự mở rộng tập tài nguyên được phép không? |

Các bản Keycloak có những kiểm soát bảo vệ riêng cho thao tác nhạy cảm. Tuy nhiên, đội triển khai vẫn cần kiểm chứng phạm vi được cấp trên đúng phiên bản và không bỏ qua một đường gián tiếp chỉ vì quyền ban đầu nghe có vẻ hẹp.

Nếu một delegated admin được quản lý thành viên group, nhưng group đó mang role quản trị mạnh, thao tác thêm thành viên có thể trở thành thao tác cấp đặc quyền. Quyền ở hai lớp phải được thiết kế cùng nhau.

Không cấp khả năng sửa chính policy đang dùng để giới hạn chính chủ thể đó nếu chưa có mô hình kiểm soát riêng. Việc tách người quản lý policy khỏi người thực hiện công việc thường giúp ranh giới dễ kiểm tra hơn.

## 8. Danh tính con người và automation cần cách quản lý khác nhau

### 8.1. Người quản trị

Dùng tài khoản có thể quy trách nhiệm cho từng người và bảo vệ xác thực phù hợp, như MFA theo chính sách. Không dùng chung một tài khoản quản trị giữa cả đội nếu cần biết ai đã thay đổi cấu hình.

Tách công việc thường ngày khỏi quyền khẩn cấp khi yêu cầu vận hành cần điều đó. Một tài khoản break-glass cần được bảo vệ, giám sát và chỉ dùng theo quy trình đã xác định; nó không nên trở thành lựa chọn tiện lợi hằng ngày.

Quyền tạm thời cần một cơ chế nâng/hạ quyền thật sự. Không giả định role Keycloak tự hết hạn chỉ vì tài liệu yêu cầu ghi “cấp trong hai giờ” mà chưa có cơ chế thực thi hoặc quy trình thu hồi.

### 8.2. Service account

Mỗi nhóm automation có phạm vi khác nhau nên có danh tính phù hợp để cấp quyền, rotation và audit độc lập. Không dùng tài khoản admin cá nhân cùng mật khẩu để chạy cron hoặc pipeline.

Khi dùng service account gọi Admin REST API, role quản trị được gán cho service-account user theo cơ chế của client. Client credential và quyền quản trị là hai phần cần quản lý: có credential hợp lệ chưa có nghĩa được phép quản trị, còn credential lộ của client có quyền rộng có thể gây ảnh hưởng lớn.

Không đưa token quản trị hoặc credential của service account vào frontend. Backend đại diện nhiều tenant cũng phải kiểm tra quyền caller trước khi dùng danh tính quản trị mạnh của mình để thao tác thay.

## 9. Quy trình cấp và rà quyền có thể kiểm chứng

Một quy trình tham khảo:

1. Liệt kê những thao tác cần thực hiện cùng tài nguyên đích.
2. Chọn danh tính người hoặc service account phù hợp.
3. Kiểm tra quyền đã có qua mọi nguồn trước khi thêm quyền mới.
4. Chọn role/FGAP đúng phiên bản và đúng phạm vi; tránh role rộng không cần thiết.
5. Rà client, token scope và cách truy cập UI/API tương ứng.
6. Kiểm chứng các thao tác được phép và những thao tác bắt buộc bị từ chối.
7. Ghi chủ sở hữu, lý do, thời hạn rà soát và cách thu hồi.
8. Theo dõi audit sau khi quyền được dùng thật.

Khi UI báo thiếu quyền, đừng lặp theo vòng “thêm role cho đến khi hết lỗi”. Xác định request bị từ chối và capability cụ thể còn thiếu. Một role query để hiển thị khu vực, quyền view để thấy tài nguyên và quyền thay đổi tài nguyên có thể là những lớp khác nhau.

### 9.1. Ghi quyết định bằng capability

Một bản ghi cấu hình khái niệm có thể là:

```json
{
  "principal": "client-sync-learning-portal",
  "realm": "learning-prod",
  "purpose": "dong-bo-cau-hinh-client-duoc-giao",
  "target_clients": ["learning-portal"],
  "approved_capabilities": ["view-target-client", "update-approved-settings"],
  "owner": "identity-platform-team",
  "review_policy": "theo-chu-ky-cua-to-chuc"
}
```

Các capability trong ví dụ là ngôn ngữ thiết kế, không phải role hoặc scope Keycloak có thể tạo bằng cách gửi nguyên JSON này. Khi triển khai, chúng phải được ánh xạ sang quyền thật và kiểm chứng endpoint.

## 10. Kiểm chứng cả trường hợp cho phép và từ chối

Không chỉ đăng nhập được Admin Console rồi coi việc cấp quyền đã đúng. Cần gọi đường thao tác thực tế bằng chính danh tính đã được giới hạn và token được cấp theo luồng dự kiến.

Ví dụ một yêu cầu đọc minh họa:

```http
GET /admin/realms/learning-prod/users/{user-id}
Authorization: Bearer <ACCESS_TOKEN_CUA_DANH_TINH_DUOC_KIEM_TRA>
```

Đối chiếu hợp đồng endpoint và quyền với [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/). Không dùng token của tài khoản toàn quyền để thử thay cho tài khoản delegated.

Một ma trận kiểm chứng cho helpdesk có thể gồm:

| Trường hợp | Kết quả mong muốn theo thiết kế |
|---|---|
| Xem user thuộc phạm vi hỗ trợ | Được phép với đúng dữ liệu cần thiết |
| Xem user ngoài phạm vi | Không lộ dữ liệu ngoài hợp đồng |
| Reset credential trong phạm vi và điều kiện được giao | Được phép |
| Gán role quản trị cho chính mình | Bị từ chối |
| Thêm mình vào group có đặc quyền | Bị từ chối nếu ngoài nhiệm vụ |
| Sửa client hoặc authentication flow | Bị từ chối |
| Đổi target realm trên request | Không trở thành quyền ở realm khác |
| Gọi API trực tiếp thay vì bấm UI | Vẫn giữ đúng kiểm soát |

Cần kiểm tra API search/list cùng dữ liệu chi tiết. Một màn hình không hiển thị user chưa chứng minh endpoint tìm kiếm hoặc endpoint khác không thể trả thông tin đó.

Nếu quyền phụ thuộc group/composite, thử cả thay đổi các quan hệ thừa kế. Nếu có nhiều client dùng để lấy token quản trị, thử đúng client có scope hạn chế và client của luồng vận hành thực tế.

## 11. Thu hồi quyền và quan sát sau thay đổi

Thu hồi cần xử lý nguồn gán thực sự: role trực tiếp, group, composite, mapper hoặc nguồn đồng bộ. Sau đó xem cơ chế token/session và thời gian phản ánh thay đổi của tích hợp.

Không mặc định thao tác gỡ role làm mọi token đã cấp và mọi kết quả cache của thành phần khác thay đổi ngay. Với nhu cầu khóa khẩn cấp, cần quy trình được thiết kế và kiểm chứng ở những điểm thực thi liên quan.

Bật audit phù hợp để theo dõi actor, tài nguyên, thao tác, thời gian và kết quả. Thay đổi role mapping, membership group đặc quyền, client, IdP hoặc policy quản trị là những sự kiện cần khả năng điều tra.

Không ghi bearer token, client secret hoặc credential vào log. Nếu lưu representation của admin operation, đánh giá dữ liệu nhạy cảm có thể đi kèm và giới hạn quyền xem.

Rà định kỳ những danh tính không còn chủ sở hữu, service account không còn dùng, role tạm chưa thu hồi và composite đã thay đổi nội dung. Một cấu hình quyền tối thiểu tại thời điểm tạo có thể trở nên quá rộng sau nhiều lần chỉnh sửa.

## 12. Các sai lầm cần tránh

| Sai lầm | Hệ quả |
|---|---|
| Dùng master admin cho mọi script | Một credential bị lộ có thể ảnh hưởng nhiều realm |
| Cấp realm-admin để sửa nhanh lỗi 403 | Mở rộng quyền vượt nhiệm vụ và làm mất ý nghĩa giới hạn delegated |
| Cấp role rộng rồi thêm FGAP hẹp | Có thể giữ đường bypass qua role rộng |
| Chỉ xem role gán trực tiếp | Bỏ sót group, composite hoặc mapper cấp lại quyền |
| Đồng nhất read-only với không nhạy cảm | Dữ liệu user/audit bị đọc ngoài nhu cầu |
| Chỉ thử bằng UI | Bỏ sót API hoặc đường tìm kiếm trực tiếp |
| Bỏ qua group đích khi cấp quyền membership | Có thể mở đường nhận đặc quyền qua group |
| Dùng một service account cho nhiều nhiệm vụ | Khó giới hạn, luân chuyển và quy trách nhiệm |

Quyền tối thiểu đạt được khi đội vận hành giải thích được chủ thể nào được làm thao tác nào, trên tài nguyên nào, vì nhiệm vụ gì và thu hồi bằng cách nào. Trong Keycloak, điều đó đòi hỏi hiểu đúng phạm vi admin role, các đường thừa kế và FGAP, rồi kiểm chứng bằng hành vi thật của API và giao diện quản trị.