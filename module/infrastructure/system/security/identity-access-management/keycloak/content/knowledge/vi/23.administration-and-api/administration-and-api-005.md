# Bảo vệ chức năng impersonation và quản lý role

Impersonation cho phép quản trị viên sử dụng một phiên dưới danh tính người dùng để hỗ trợ hoặc tái hiện lỗi. Quản lý role cho phép thay đổi những khả năng mà một danh tính có thể sử dụng. Cả hai đều có thể ảnh hưởng trực tiếp đến quyền truy cập dữ liệu và khả năng quy trách nhiệm.

Một thiết kế chỉ kiểm tra “đã là admin chưa” thường quá rộng. Cần xác định ai được impersonate ai, được gán role nào cho đối tượng nào, những đường thừa kế nào có thể tạo thêm đặc quyền và bằng chứng nào được ghi lại khi thao tác xảy ra.

Bài học tham chiếu Keycloak 26.8.2, tập trung vào quản trị chung qua Admin Console và API, không phụ thuộc Java hoặc Spring.

## 1. Hiểu đúng impersonation

Một quản trị viên có quyền phù hợp có thể bắt đầu impersonation để điều tra vấn đề của người dùng. Trong mô hình Keycloak, role quản trị `impersonation` là một khả năng mạnh; ngoài role rộng, các cơ chế phân quyền quản trị chi tiết có thể giới hạn đối tượng theo khả năng phiên bản. Xem [Impersonating a user](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_impersonation).

Impersonation không phải lấy mật khẩu của người dùng. Nó cũng không chứng minh người dùng thật đang có mặt hoặc vừa hoàn tất MFA cho thao tác được thực hiện.

| Khái niệm | Ý nghĩa |
|---|---|
| Actor quản trị | Người hoặc danh tính máy khởi tạo hỗ trợ |
| Target user | Người dùng được chọn làm danh tính đích |
| Phiên impersonation | Phiên dùng danh tính đích theo cơ chế tích hợp |
| Kết quả nghiệp vụ | Những gì ứng dụng thực sự đã đọc hoặc thay đổi trong phiên đó |

Nếu ứng dụng chỉ thấy subject của target, hành động của quản trị viên có thể trông giống hành động của người dùng thật. Vì vậy khả năng quan sát actor gốc là một yêu cầu thiết kế quan trọng.

### 1.1. Impersonation không tự là chế độ chỉ đọc

Nếu target có quyền sửa hồ sơ, duyệt tài liệu hoặc quản lý tenant, phiên hoạt động dưới danh tính đó có thể có khả năng tương ứng theo cách ứng dụng xác thực và phân quyền.

Không coi thao tác “mở xem như người dùng” là một chế độ read-only mặc định. Muốn hạn chế thao tác trong phiên hỗ trợ, ứng dụng và điểm thực thi phải có bằng chứng đáng tin về loại phiên và kiểm tra giới hạn đó. Một banner hoặc nút bị ẩn ở frontend không đủ chặn request trực tiếp.

### 1.2. Không trộn với mọi cơ chế token delegation

Admin impersonation, token exchange và một luồng hỗ trợ do sản phẩm tự xây không phải cùng API hay cùng ngữ nghĩa audit. Không suy ra một endpoint quản trị sẽ trả access token dùng được cho mọi ứng dụng hoặc có sẵn mọi claim về actor gốc.

Khi tích hợp, đối chiếu loại phiên, cookie, response và quyền đúng endpoint trong phiên bản đang vận hành.

## 2. Đánh giá nhu cầu trước khi cấp khả năng impersonate

Không phải mọi tình huống hỗ trợ đều cần dùng danh tính thật của người dùng. Nhiều lỗi có thể được điều tra bằng log có mã tương quan, dữ liệu chẩn đoán đã giới hạn hoặc tài khoản thử có cấu hình tương đương.

Khi impersonation thật sự cần thiết, yêu cầu nên có phạm vi cụ thể:

```text
Actor: nhân viên hỗ trợ đã được phân công
Target: user thuộc tập khách hàng được giao
Mục đích: tái hiện lỗi đã xác định
Phạm vi ứng dụng: các chức năng hỗ trợ được phép
Thời gian: trong cửa sổ hỗ trợ đã được quản lý
Audit: nối được actor gốc, target và hành động
```

Đây là mẫu yêu cầu vận hành, không phải một object cấu hình mặc định của Keycloak.

Nên tách khả năng impersonation khỏi quyền xem user thông thường. Đọc hồ sơ để hỗ trợ không mặc nhiên cần quyền hoạt động dưới danh tính đó.

## 3. Giới hạn cả actor lẫn target

Một policy impersonation cần trả lời hai câu hỏi:

1. Actor có được dùng khả năng này trong hoàn cảnh hiện tại không?
2. Target có thuộc tập danh tính được phép impersonate không?

Những target cần được đánh giá riêng thường gồm quản trị viên nền tảng, tài khoản khẩn cấp, người có quyền tài chính hoặc tài khoản dùng ở nhiều tenant nhạy cảm. Quy tắc cụ thể phụ thuộc sản phẩm, nhưng không nên vô tình cho impersonate mọi user chỉ vì actor thuộc nhóm helpdesk.

### 3.1. FGAP phải thực sự là đường kiểm soát

Keycloak có các scope quản trị như `impersonate` đối với user và `impersonate-members` đối với group theo phiên bản tham chiếu. Các scope group có thể áp dụng qua cấu trúc nhóm, nên phải kiểm tra cả thành viên nhóm con và các ngoại lệ. Xem [fine-grained admin permissions](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Nếu actor vẫn giữ role quản trị rộng có thể bỏ qua kiểm soát chi tiết, một policy hẹp không tự làm role đó yếu đi. Không cấp role `impersonation` hoặc `realm-admin` rộng rồi kỳ vọng một permission cho nhóm nhỏ tự chặn mọi target khác.

Cần kiểm tra quyền nhận trực tiếp, qua group, composite và mapper. Một actor không có role mạnh trực tiếp vẫn có thể thừa kế nó.

### 3.2. Tách danh tính người hỗ trợ với quyền khẩn cấp

Tài khoản quản trị cần xác thực phù hợp, như MFA theo chính sách, và có khả năng quy trách nhiệm cho từng người. Không dùng một tài khoản helpdesk chung nếu cần biết ai bắt đầu phiên hỗ trợ.

Nếu yêu cầu step-up hoặc ghi lý do trước mỗi lần impersonate, phải có luồng hoặc thành phần điều phối thực thi thật. Không giả định nút Impersonate mặc định đã yêu cầu một lần MFA mới, một ticket hay xác nhận của target.

Quyền tạm thời cũng cần cơ chế hết hạn/thu hồi. Một dòng ghi chú “chỉ dùng hôm nay” không tự làm admin role hết hiệu lực vào cuối ngày.

## 4. Giữ rõ actor gốc trong suốt phiên hỗ trợ

```mermaid
flowchart LR
    A[Actor quản trị đã xác thực] --> G[Kiểm tra quyền và phạm vi hỗ trợ]
    G --> I[Khởi tạo impersonation cho target]
    I --> S[Phiên hỗ trợ có liên kết audit]
    S --> P[Ứng dụng thực thi quyền]
    P --> L[Audit actor gốc + target + hành động]
```

Ứng dụng cần biết nguồn bằng chứng nào cho phép liên kết actor và target. Không tin một query parameter như `impersonation=true` hoặc header do browser tự gửi để thay thế thông tin được kiểm chứng.

Cũng không giả định token của mọi phiên impersonation luôn có sẵn một claim actor chuẩn. Phải kiểm tra phiên bản, dữ liệu thực tế và hợp đồng tích hợp. Nếu ứng dụng cần phân biệt phiên hỗ trợ để chặn tác động nhạy cảm, phải có một cơ chế được hỗ trợ và đáng tin cho việc đó.

### 4.1. Dấu hiệu giao diện có ích nhưng không thay kiểm soát máy chủ

Banner nên cho người hỗ trợ biết đang sử dụng danh tính target nào và tenant nào. Nó giúp giảm lỗi thao tác, nhất là khi nhiều tab hoặc ứng dụng dùng chung SSO.

Mọi giới hạn như “không đổi email”, “không duyệt chi” hoặc “chỉ xem dữ liệu” cần được áp dụng ở API hoặc điểm thực thi. Nếu không có khả năng phân biệt đáng tin ở backend, không được báo rằng phiên đã được giới hạn chỉ đọc chỉ vì UI đã ẩn nút.

Nên dùng môi trường phiên trình duyệt tách biệt cho công việc hỗ trợ khi cần tránh nhầm cookie/session. Hành vi thay đổi phiên quản trị và phiên đích phụ thuộc topology realm và cách triển khai; cần kiểm chứng thay vì mặc định đóng tab sẽ quay lại trạng thái trước đó.

### 4.2. Kết thúc phiên có chủ đích

Khi hoàn thành hỗ trợ, cần kết thúc đúng phiên và dọn trạng thái liên quan. Không mặc định gỡ role impersonation sẽ làm mọi token hoặc session đã tạo biến mất ngay ở tất cả ứng dụng.

Nếu cần thu hồi phiên khẩn cấp, xác định đúng phiên hỗ trợ để tránh vô tình ngắt toàn bộ công việc hợp lệ của người dùng thật. Đồng thời xem thời hạn token và cache của resource server.

## 5. Quản lý role gồm nhiều khả năng khác nhau

“Được quản lý role” là yêu cầu chưa đủ cụ thể. Cần tách:

| Khả năng | Tác động |
|---|---|
| Tạo/sửa/xóa định nghĩa role | Thay mô hình quyền và các tham chiếu |
| Gán hoặc gỡ role cho user | Thay quyền của danh tính cụ thể |
| Gán role cho group | Thay quyền của các thành viên liên quan |
| Thay composite role | Làm những người nhận composite thừa kế thêm hoặc mất quyền |
| Thay group membership | Có thể cấp quyền gián tiếp qua role của group |
| Thay role scope mapping của client | Thay phạm vi role có thể được phát hành/sử dụng qua client theo cấu hình |

Một người được cấp khả năng gán role nghiệp vụ cơ bản không nên vì thế được sửa nội dung một composite quản trị hoặc gán role quản trị cho chính mình.

Cần phân biệt role realm với client role. Role tên `manager` của hai client khác nhau không tự là cùng một quyền. Trong tài liệu và allowlist, ghi rõ namespace client/realm cùng định danh đối tượng.

## 6. Role mapping phải kiểm tra cả role và người nhận

Một yêu cầu gán role có hai đầu:

```text
Role nào được gán?
Gán cho user hoặc group nào?
```

Chỉ cho phép actor quản lý user A chưa có nghĩa actor được gán mọi role cho A. Ngược lại, cho phép actor gán role `course-viewer` chưa có nghĩa actor được sửa role mapping của mọi user trong realm.

Trong FGAP của phiên bản tham chiếu, các khả năng như `map-role`, `map-role-composite`, `map-role-client-scope` và quyền role mapping trên đối tượng nhận có mục đích khác nhau. Xem [Roles resource type và scopes](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Một yêu cầu cấp quyền tốt có thể là:

```text
Actor: tenant-support-acme
Tập người nhận: user thuộc phạm vi Acme được giao
Tập role được gán: role học tập cơ bản đã xác định
Loại thao tác: gán/gỡ mapping tương ứng
Quyền sửa role definition/composite: không thuộc nhiệm vụ này
```

Các giới hạn phải được thực thi ở Admin API hoặc lớp điều phối đáng tin theo kiến trúc. Một dropdown chỉ hiện role cơ bản không chặn được caller tự gọi API với role ID khác.

### 6.1. Không kiểm soát chỉ bằng tên role

Tên có thể không phản ánh toàn bộ quyền. Một role được phép gán có thể là composite chứa quyền mạnh hoặc có thể được sửa sau thời điểm đưa vào allowlist.

Quy trình cần đánh giá nội dung role và đường thừa kế. Nếu dùng allowlist, cần biết role thuộc realm/client nào, ID nào và thay đổi định nghĩa được quản lý như thế nào.

Không coi mọi role có prefix `business-` là an toàn để gán nếu hệ thống vẫn cho phép thêm composite quản trị vào những role đó.

### 6.2. Group membership cũng là đường cấp quyền

Nếu group `tenant-admins` có role mạnh, thêm chính mình vào group đó có thể tương đương tự cấp đặc quyền. Cần kiểm tra cả quyền quản lý thành viên group và role mà group mang.

Tương tự, di chuyển group trong hierarchy hoặc sửa role mapping của group có thể làm nhiều user nhận quyền khác. Đừng chỉ audit endpoint gán role trực tiếp mà bỏ qua những thay đổi quan hệ này.

## 7. Hai chức năng có thể kết hợp thành chuỗi leo thang

Xem ví dụ khái niệm:

```text
Actor được sửa quyền của một user thử nghiệm
    -> gán thêm quyền mạnh cho user đó
    -> actor được impersonate user đó
    -> thực hiện chức năng mạnh trong ứng dụng
```

Hoặc:

```text
Actor được sửa composite đang gán cho nhóm hỗ trợ
    -> thêm role mạnh vào composite
    -> mọi thành viên nhóm nhận thêm khả năng
```

Các kiểm soát cụ thể của Keycloak có thể từ chối những bước ngoài quyền hoặc các thao tác được bảo vệ trong phiên bản đang dùng. Bài học từ các chuỗi này là phải kiểm chứng **tổ hợp quyền hiệu lực**, không đánh giá từng nhãn quyền riêng lẻ rồi kết luận chúng an toàn.

Rà những đường gián tiếp như role mapping, group membership, mapper IdP và policy quản trị. Nếu actor có thể sửa chính policy đang giới hạn mình hoặc tự chọn nguồn cấp role mạnh, ranh giới ban đầu có thể không còn ý nghĩa.

Một thiết kế hữu ích thường tách khả năng duyệt thay đổi quyền, khả năng áp dụng mapping và khả năng dùng danh tính đích theo nhu cầu tổ chức. Cơ chế tách trách nhiệm cần được triển khai thật, không chỉ ghi trong tài liệu.

## 8. API và công cụ quản trị phải giữ cùng kiểm soát

Admin API có thao tác impersonation, biểu diễn khái quát:

```http
POST /admin/realms/{realm}/users/{user-id}/impersonation
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
```

Đối chiếu response, cookie và quyền đúng phiên bản trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.0/rest-api/#_users). Đây không phải endpoint “trả mật khẩu của user” hay một API token exchange chung.

Không bảo vệ chỉ bằng cách bỏ nút Impersonate trên Admin Console. Quyền phải được kiểm tra ở đường API và mọi portal hỗ trợ gọi thay.

Nếu backend portal dùng service account quản trị, nó phải kiểm tra actor thật, target, tenant và role được yêu cầu trước khi dùng quyền của mình. Không nhận user ID hoặc role ID tùy ý rồi chuyển tiếp nguyên request với token quản trị mạnh.

### 8.1. Xem quyền hiệu lực trước thay đổi

Một ví dụ đọc bằng Admin CLI sau khi đã có phiên được cấp quyền phù hợp:

```powershell
kcadm.bat get-roles -r learning-prod --uusername helpdesk-lan --cclientid realm-management --effective
```

Lệnh minh họa cách xem role hiệu lực của client quản trị trong realm đích, không phải thao tác cấp quyền. Cần kết hợp với việc kiểm tra nguồn gán, group/composite và quyền FGAP; một danh sách role không mô tả mọi điều kiện policy.

Cú pháp được mô tả trong [Admin CLI — role operations](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_admin_cli).

### 8.2. Đọc lại sau thay đổi

Khi áp dụng role mapping, đọc lại đúng user/group và namespace role để xác nhận kết quả. Không coi HTTP thành công là bằng chứng rằng quyền hiệu lực đúng ý định: một mapping khác có thể vẫn cấp role đã muốn thu hồi.

Với thao tác hàng loạt, ghi rõ target realm, tập target, diff trước/sau và kết quả từng mục. Xử lý retry theo trạng thái hiện có thay vì gán/xóa lặp một cách mù quáng.

## 9. Audit cần nối được actor, target và quyền thay đổi

Đối với impersonation, dữ liệu điều tra nên cho phép xác định:

- Actor gốc và realm/danh tính quản trị.
- Target user, tenant và mục đích hỗ trợ theo quy trình.
- Thời điểm bắt đầu, kết thúc và mã tương quan/phiên nếu có.
- Những hành động nghiệp vụ thực tế và kết quả.

Đối với quản lý role, cần biết actor, đối tượng nhận, namespace/ID role, mapping trực tiếp hay gián tiếp và thay đổi composite/group liên quan.

Không giả định một event Keycloak tự chứa toàn bộ ticket hỗ trợ và audit nghiệp vụ. Kiểm chứng loại event, nội dung và liên kết phiên thực tế; bổ sung audit của portal/ứng dụng nếu cần.

Không ghi token, session cookie, client secret hoặc dữ liệu nhạy cảm không cần thiết vào log. Nếu lưu representation của admin event, đánh giá dữ liệu nó chứa và quyền được đọc.

### 9.1. Phát hiện hành vi ngoài thông lệ

Những tín hiệu có thể cần điều tra gồm impersonate tài khoản nhạy cảm, tần suất impersonation tăng, tự gán role, sửa composite đặc quyền hoặc thêm user vào group mạnh ngoài quy trình.

Một cảnh báo tốt cần bối cảnh: actor có được giao nhiệm vụ đó không, target có nằm trong phạm vi không và hành động sau impersonation là đọc hay thay đổi. Số lượng event đơn lẻ chưa giải thích được toàn bộ ý nghĩa.

## 10. Thu hồi và xử lý khi phát hiện lạm dụng

Nếu quyền hỗ trợ bị dùng sai, cần tách các việc:

1. Chặn khả năng tiếp tục khởi tạo impersonation hoặc thay role.
2. Xác định phiên/token đã tạo và phạm vi còn có thể sử dụng.
3. Khôi phục những mapping/group/composite bị thay đổi theo trạng thái mong muốn.
4. Kiểm tra nguồn đồng bộ hoặc mapper có thể cấp lại quyền.
5. Đối chiếu hành động nghiệp vụ đã xảy ra dưới danh tính target.

Gỡ role trực tiếp của actor chưa chắc đủ nếu role vẫn được thừa kế. Gỡ một quyền mới gán cho target cũng chưa chứng minh mọi token hoặc cache của ứng dụng đã cập nhật ngay.

Không xóa actor hoặc target quá sớm nếu điều đó làm mất liên kết điều tra mà quy trình cần giữ. Lựa chọn hành động cụ thể phải theo phạm vi và kế hoạch ứng phó của hệ thống, với quyền truy cập bằng chứng phù hợp.

## 11. Ma trận kiểm chứng cho một thiết kế được giới hạn

| Tình huống | Điều cần xác nhận |
|---|---|
| Helpdesk impersonate user trong phạm vi | Được phép theo quy trình và có liên kết audit |
| Helpdesk impersonate user ngoài phạm vi | Bị từ chối qua cả UI và API |
| Target có role quản trị hoặc thuộc nhóm bị loại | Giới hạn target vẫn có hiệu lực |
| User ở nhóm con hoặc nhiều group | Quy tắc hierarchy và quyền hiệu lực đúng dự kiến |
| Actor thử gán role mạnh ngoài allowlist | Bị từ chối, kể cả gọi API trực tiếp |
| Actor gán role cơ bản cho user ngoài phạm vi | Bị từ chối |
| Actor thêm mình vào group đặc quyền | Không tạo đường nhận quyền ngoài nhiệm vụ |
| Actor sửa composite có quyền thừa kế | Không mở rộng đặc quyền ngoài phạm vi được giao |
| Có role rộng đồng thời với FGAP hẹp | Phát hiện và loại đường bypass ngoài ý định |
| Kết thúc phiên hỗ trợ hoặc thu hồi quyền | Không còn khả năng tiếp tục ngoài thời hạn đã thiết kế |
| Ứng dụng tuyên bố hỗ trợ chỉ đọc | API thật sự chặn thao tác ghi bằng bằng chứng đáng tin |

Nên thử bằng chính danh tính được giới hạn, đúng client và luồng cấp token. Token của tài khoản toàn quyền không thể dùng để chứng minh policy delegated hoạt động đúng.

## 12. Nguyên tắc thiết kế cần giữ

Impersonation cần giới hạn nguồn khởi tạo, target và tác động, đồng thời giữ khả năng phân biệt actor thật với danh tính đích. Quản lý role cần giới hạn cả role được gán, người nhận và những đường thừa kế tạo quyền gián tiếp.

Một hệ thống bảo vệ tốt không chỉ ghi rằng “helpdesk có quyền hạn chế”. Nó chứng minh được giới hạn đó qua API, composite, group, session và audit nghiệp vụ, kể cả khi nhiều quyền được kết hợp hoặc khi quyền vừa bị thu hồi.