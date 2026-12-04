# Quyền tối thiểu theo tính năng ứng dụng

Trong OAuth 2.0, **scope** mô tả phạm vi quyền mà client yêu cầu và Authorization Server có thể cấp cho access token. Nguyên tắc quyền tối thiểu (least privilege) yêu cầu ứng dụng chỉ xin những quyền cần thiết để hoàn thành tính năng người dùng đang sử dụng, trong đúng phạm vi tài nguyên và khoảng thời gian cần thiết. Khi tính năng thay đổi, ứng dụng cần rà soát lại quyền đã xin, cách sử dụng token và chính sách tại Resource Server.

Một ứng dụng có thể có nhiều tính năng với mức độ nhạy cảm khác nhau: xem hồ sơ, đọc tài liệu, chỉnh sửa lịch, gửi thư hoặc quản trị thành viên. Nếu ứng dụng luôn xin quyền rộng nhất ngay khi người dùng đăng nhập, người dùng có thể cấp nhiều quyền hơn nhu cầu hiện tại và token bị lộ sẽ gây hậu quả lớn hơn. Thiết kế tốt gắn từng tính năng với scope tối thiểu, đúng API nhận token, consent rõ ràng và kiểm tra phân quyền ở từng tài nguyên.

Chủ đề này nằm trong phạm vi bảo mật danh tính và truy cập OAuth 2.0/OIDC tổng quát. Các nguyên tắc áp dụng cho ứng dụng web, SPA, native app, API và workload tự động, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Least privilege trong OAuth/OIDC

Least privilege nghĩa là mỗi client, người dùng hoặc workload chỉ được cấp tập quyền đủ để thực hiện nhiệm vụ đã xác định. Trong OAuth 2.0, scope là một trong các công cụ mô tả quyền được cấp. Tuy nhiên, scope không tự mình quyết định mọi khía cạnh phân quyền.

Một quyết định truy cập an toàn thường cần kết hợp nhiều lớp:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
| --- | --- | --- |
| Client | Ứng dụng nào đang yêu cầu quyền? | `client_id`, loại client, grant được đăng ký và xác thực client. |
| Chủ thể | Quyền được cấp cho ai hoặc cho workload nào? | Danh tính người dùng, service principal, chính sách tenant. |
| Scope | Client/token được phép thực hiện loại thao tác nào? | `documents.read`, `calendar.events.write`. |
| Resource/Audience | Token được gửi đến API hoặc tài nguyên nào? | Resource indicator `https://api.example.com/documents` hoặc audience theo profile token. |
| Thời gian | Quyền có hiệu lực đến khi nào? | Access token ngắn hạn, `exp`, refresh và thu hồi. |
| Chính sách tài nguyên | Chủ thể có được thao tác trên đối tượng cụ thể không? | Chỉ đọc tài liệu thuộc workspace người dùng được phép truy cập. |

Scope nên được hiểu là một phần của quyết định cấp quyền. Resource Server vẫn phải xác minh token, audience, thời hạn, scope và chính sách nghiệp vụ của tài nguyên trước khi thực hiện thao tác.

## 2. Tách tính năng thành các quyền có mục đích rõ ràng

Trước khi định nghĩa scope, hãy liệt kê tính năng của ứng dụng và xác định hành động tối thiểu mà mỗi tính năng cần. Tránh thiết kế một scope duy nhất có quyền đọc, ghi, xóa và quản trị mọi loại dữ liệu nếu các tính năng có thể tách riêng.

Ví dụ với ứng dụng cộng tác:

| Tính năng | Hành động cần thiết | Scope gợi ý | Quyền không nên xin nếu không cần |
| --- | --- | --- | --- |
| Hiển thị hồ sơ | Đọc thông tin cơ bản của người dùng | `profile.read` | Sửa hồ sơ, quản lý tài khoản |
| Xem tài liệu | Đọc tài liệu đã được chia sẻ với người dùng | `documents.read` | Tạo, sửa, xóa hoặc chia sẻ tài liệu |
| Chỉnh sửa tài liệu | Cập nhật nội dung tài liệu được phép sửa | `documents.write` | Quản trị workspace, xóa hàng loạt |
| Xem lịch | Đọc sự kiện lịch | `calendar.events.read` | Tạo, sửa hoặc xóa sự kiện |
| Tạo lịch hẹn | Tạo sự kiện lịch | `calendar.events.create` | Quản lý toàn bộ lịch của tổ chức |
| Gửi thông báo | Gửi thông báo theo chức năng được giao | `notifications.send` | Đọc toàn bộ hộp thư hoặc dữ liệu người dùng |
| Quản trị thành viên | Mời hoặc loại thành viên khỏi workspace | `workspace.members.manage` | Quyền quản trị toàn hệ thống nếu không cần |

Tên scope trong bảng là ví dụ do hệ thống tự định nghĩa, không phải scope chuẩn dùng chung của OAuth. Authorization Server và Resource Server phải thống nhất chính xác ý nghĩa của từng scope.

### 2.1. Tách quyền đọc và quyền ghi

Tách quyền đọc và ghi giúp người dùng chỉ cấp quyền cần thiết. Một tính năng xem báo cáo chỉ cần `reports.read`; tính năng cập nhật báo cáo mới cần `reports.write`. Nếu ứng dụng dùng một scope `reports.manage` cho cả đọc, ghi, xóa và xuất dữ liệu, người dùng khó hiểu phạm vi quyền và API khó áp dụng chính sách hẹp.

Không cần tạo một scope riêng cho mọi nút bấm hoặc mọi URL. Scope nên phản ánh một nhóm hành động có ý nghĩa bảo mật và ổn định. Các quy tắc chi tiết như ai được sửa bản ghi nào, có được xóa dữ liệu của người khác hay không nên được kiểm tra ở tầng phân quyền tài nguyên.

### 2.2. Đặt tên scope nhất quán

Một quy ước đặt tên tốt giúp quản trị viên và nhà phát triển hiểu quyền được cấp. Có thể dùng cấu trúc `resource.action`, ví dụ `invoices.read`, `invoices.approve`, `members.invite`. Khi đặt tên:

- Dùng từ ngữ mô tả tài nguyên và hành động, tránh tên mơ hồ như `full_access` hoặc `all`.
- Duy trì quy ước nhất quán giữa API và tài liệu consent.
- Phân biệt quyền của người dùng với quyền của workload khi chính sách khác nhau.
- Không đưa dữ liệu cá nhân, mã người dùng hoặc giá trị động vào tên scope.
- Tránh đổi nghĩa của scope cũ; nếu cần thay đổi phạm vi, tạo scope mới và có kế hoạch chuyển đổi.

## 3. Lập bản đồ tính năng – scope – tài nguyên

Một cách thực tế để áp dụng least privilege là xây dựng ma trận ánh xạ trước khi cấu hình client. Ma trận này giúp nhóm sản phẩm, nhóm bảo mật và nhóm API cùng thống nhất tính năng nào cần quyền gì, quyền được thực thi ở đâu và dữ liệu nào có thể bị tác động.

Ví dụ:

| Tính năng ứng dụng | API đích | Scope tối thiểu | Phạm vi tài nguyên | Thời điểm cần quyền |
| --- | --- | --- | --- | --- |
| Đăng nhập và hiển thị tên | UserInfo/profile service | `openid profile` hoặc scope hồ sơ theo hợp đồng | Thông tin định danh cần hiển thị | Khi đăng nhập |
| Mở danh sách tài liệu | Documents API | `documents.read` | Tài liệu người dùng được phép xem | Khi người dùng mở mục tài liệu |
| Sửa một tài liệu | Documents API | `documents.write` | Một tài liệu cụ thể mà người dùng có quyền sửa | Khi người dùng chọn sửa |
| Tạo sự kiện lịch | Calendar API | `calendar.events.create` | Lịch được chọn hoặc lịch cá nhân | Khi người dùng tạo lịch hẹn |
| Mời thành viên | Workspace API | `workspace.members.invite` | Workspace mà người dùng có quyền quản trị | Khi người dùng mở chức năng mời |
| Đồng bộ nền | API tương ứng | Scope tối thiểu cho đồng bộ; có thể cần `offline_access` theo OIDC | Tài nguyên được đồng bộ | Khi người dùng bật đồng bộ và duy trì theo consent |

`openid` là scope bắt buộc để yêu cầu xác thực OIDC. Các scope `profile`, `documents.read` hoặc `calendar.events.create` trong ví dụ có ý nghĩa theo giao thức hoặc theo hợp đồng riêng của API. `offline_access` là scope OIDC liên quan yêu cầu quyền truy cập ngoại tuyến và việc cấp refresh token, nhưng OP vẫn áp dụng chính sách và điều kiện riêng.

### 3.1. Một client có thể cần nhiều API

Một ứng dụng có thể gọi nhiều API, nhưng không nên mặc định một access token dùng được ở mọi API. Mỗi token cần có audience phù hợp với Resource Server nhận nó. Scope cho API tài liệu không nên được xem là quyền cho API lịch.

Nếu Authorization Server hỗ trợ Resource Indicators (tham số `resource` theo RFC 8707), client có thể chỉ rõ tài nguyên đích trong authorization request hoặc token request theo cách nhà cung cấp hỗ trợ. Authorization Server sẽ quyết định có cấp token cho tài nguyên đó hay không. Resource indicator giúp giới hạn nơi token được sử dụng; nó không tự cấp quyền và không thay thế scope.

Ví dụ yêu cầu khái niệm cho API tài liệu:

```http
GET /authorize?
  response_type=code&
  client_id=collaboration-app&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20documents.read&
  resource=https%3A%2F%2Fapi.example.com%2Fdocuments&
  state=...&
  code_challenge=...&
  code_challenge_method=S256
```

Đây là ví dụ minh họa các tham số, không phải URL hoàn chỉnh để chạy. Client phải tạo `state`, PKCE challenge và các tham số giao dịch theo đúng quy trình; Authorization Server phải xác thực client và kiểm tra resource cùng scope được yêu cầu.

## 4. Xin quyền đúng thời điểm: incremental authorization

Ứng dụng thường không cần mọi quyền ngay khi người dùng đăng nhập. **Incremental authorization** là cách xin thêm quyền khi người dùng sử dụng một tính năng thực sự cần quyền đó. Cách này làm consent dễ hiểu hơn, giảm quyền cấp từ đầu và hạn chế tác động nếu token ban đầu bị lộ.

Ví dụ:

1. Khi đăng nhập, ứng dụng chỉ yêu cầu `openid profile` để xác nhận danh tính và hiển thị tên.
2. Khi người dùng mở mục tài liệu, ứng dụng yêu cầu `documents.read` và resource tương ứng.
3. Khi người dùng chọn chỉnh sửa, ứng dụng xin `documents.write` nếu quyền đó chưa được cấp.
4. Khi người dùng bật đồng bộ nền, ứng dụng giải thích nhu cầu truy cập ngoại tuyến rồi yêu cầu quyền phù hợp, ví dụ `offline_access` cùng scope tài nguyên cần thiết.
5. Nếu người dùng từ chối một quyền tùy chọn, ứng dụng vẫn cung cấp các tính năng không cần quyền đó và giải thích chức năng nào chưa khả dụng.

Luồng minh họa:

```mermaid
flowchart TD
    A[Người dùng mở ứng dụng] --> B[Đăng nhập với scope cơ bản]
    B --> C[Phiên ứng dụng được tạo]
    C --> D{Người dùng mở tính năng nào?}
    D --> E[Xem tài liệu]
    D --> F[Sửa tài liệu]
    D --> G[Bật đồng bộ nền]
    E --> H{Đã có documents.read?}
    F --> I{Đã có documents.write?}
    G --> J{Đã có quyền cần cho đồng bộ?}
    H -- Chưa --> K[Yêu cầu thêm scope đọc]
    I -- Chưa --> L[Yêu cầu thêm scope ghi]
    J -- Chưa --> M[Giải thích và yêu cầu consent phù hợp]
    H -- Có --> N[Gọi Documents API]
    I -- Có --> N
    J -- Có --> O[Thực hiện đồng bộ theo chính sách]
    K --> P[Authorization Server đánh giá và consent]
    L --> P
    M --> P
    P --> Q{Quyền được cấp?}
    Q -- Có --> R[Nhận token phù hợp và tiếp tục]
    Q -- Không --> S[Thông báo tính năng cần quyền]
    R --> N
```

Việc xin thêm scope có thể yêu cầu người dùng quay lại OP hoặc thực hiện một authorization request mới. Ứng dụng phải giữ liên kết an toàn với phiên và giao dịch hiện tại, kiểm tra `state`, nonce nếu dùng OIDC, PKCE và kết quả trả về. Không được tự nâng quyền chỉ bằng cách thêm chuỗi scope vào request API sau khi đã có token.

### 4.1. Consent phải mô tả hành động dễ hiểu

Người dùng cần hiểu ứng dụng muốn làm gì với dữ liệu của họ. Một màn hình consent tốt mô tả hành động và loại dữ liệu, ví dụ:

- “Xem tài liệu trong workspace bạn có quyền truy cập” thay vì chỉ hiển thị `documents.read`.
- “Tạo sự kiện trên lịch bạn chọn” thay vì “Quản lý lịch”.
- “Đồng bộ tài liệu khi bạn không mở ứng dụng” khi xin quyền ngoại tuyến.

Consent do OP/Authorization Server trình bày theo chính sách. Ứng dụng cần khai báo mục đích quyền trung thực, không gây hiểu lầm hoặc gộp quyền nhạy cảm vào một mô tả chung. Consent không thay thế kiểm tra quyền tại API và không đảm bảo mọi quyền yêu cầu đều được cấp.

### 4.2. Không dùng incremental authorization để gây áp lực

Chỉ xin thêm quyền khi người dùng chọn tính năng cần quyền đó. Nếu người dùng từ chối, cần giải thích hậu quả cụ thể và cho phép họ tiếp tục sử dụng phần ứng dụng không cần quyền. Không lặp lại yêu cầu consent vô hạn hoặc chặn tính năng không liên quan để ép người dùng cấp quyền.

## 5. Scope được cấp không thay thế phân quyền theo tài nguyên

Scope thường có độ hạt đủ để mô tả loại hành động, nhưng không phải lúc nào cũng mô tả được mọi điều kiện nghiệp vụ. Ví dụ `documents.read` cho phép gọi chức năng đọc tài liệu, nhưng không có nghĩa người dùng được đọc mọi tài liệu trong hệ thống.

Resource Server cần áp dụng **object-level authorization** sau khi xác minh access token:

- Người dùng có thuộc workspace chứa tài liệu không?
- Tài liệu có được chia sẻ với người dùng hoặc nhóm của họ không?
- Người dùng có phải chủ sở hữu hoặc có quyền chỉnh sửa không?
- Tài nguyên có đang ở trạng thái được phép thao tác không?
- Quyền có bị giới hạn theo tenant, dự án, phân loại dữ liệu hoặc thời gian không?

Ví dụ, API nhận token có `documents.read` và audience đúng. Người dùng yêu cầu `GET /documents/123`. API vẫn phải kiểm tra tài liệu `123` có nằm trong phạm vi người dùng được đọc hay không. Nếu không, API từ chối dù token hợp lệ.

```mermaid
flowchart TD
    A[Request đến API] --> B[Xác minh access token]
    B --> C{Issuer, chữ ký, audience, thời hạn hợp lệ?}
    C -- Không --> X[Từ chối]
    C -- Có --> D{Scope đủ cho endpoint?}
    D -- Không --> X
    D -- Có --> E[Lấy tài nguyên cụ thể]
    E --> F{Chủ thể được phép trên tài nguyên?}
    F -- Không --> X
    F -- Có --> G[Thực hiện thao tác]
```

Kiểm tra theo tài nguyên giúp ngăn lỗi IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization), trong đó người dùng thay mã định danh đối tượng trên URL hoặc request để truy cập dữ liệu của người khác. Scope tổng quát không thể tự ngăn kiểu lỗi này.

## 6. Quyền delegated và quyền của workload

OAuth 2.0 có thể cấp token cho client thực hiện hành động thay mặt người dùng hoặc bằng danh tính của chính client. Hai trường hợp này cần được phân biệt vì phạm vi quyền và cách kiểm tra khác nhau.

| Loại quyền | Ngữ cảnh | Ví dụ | Cách giới hạn |
| --- | --- | --- | --- |
| Delegated access | Client gọi API trong ngữ cảnh người dùng đã cấp quyền | Ứng dụng lịch tạo sự kiện theo quyền người dùng | Giới hạn scope, consent, audience và quyền của người dùng trên lịch cụ thể. |
| Application/workload access | Dịch vụ gọi API bằng danh tính của chính nó | Job tổng hợp số liệu theo lịch | Cấp danh tính workload riêng, scope hẹp, audience cụ thể và credential an toàn. |

Với delegated access, scope không làm người dùng có thêm quyền nghiệp vụ mà họ vốn không có. Nếu người dùng chỉ được đọc tài liệu, client có scope ghi cũng không nên vượt qua chính sách của Resource Server. Với workload, không có consent tương tác của người dùng tại mỗi lần gọi; quyền cần được quản trị viên hoặc chính sách tổ chức cấp rõ ràng và giám sát.

Không dùng Client Credentials để giả danh người dùng. Nếu một dịch vụ cần thực hiện hành động thay mặt người dùng, hãy dùng luồng delegated authorization phù hợp và bảo toàn ngữ cảnh chủ thể theo hợp đồng của Authorization Server.

## 7. Giảm phạm vi token và thời gian sử dụng

Least privilege không chỉ là chọn scope. Một token có thể bị sử dụng sai mục đích nếu có quyền quá rộng, audience quá lớn hoặc thời hạn quá dài.

Các biện pháp cần kết hợp:

- **Scope tối thiểu:** chỉ yêu cầu các thao tác cần thiết cho tính năng.
- **Audience/resource tối thiểu:** phát hành token cho đúng API hoặc tài nguyên đích; không dùng một token đa audience nếu kiến trúc có thể tách theo API.
- **Access token ngắn hạn:** giảm khoảng thời gian token bị đánh cắp có thể được sử dụng.
- **Refresh token có kiểm soát:** chỉ xin quyền ngoại tuyến khi thực sự cần; áp dụng rotation hoặc sender constraint nếu phù hợp với loại client và OP.
- **Sender-constrained token:** khi hệ thống hỗ trợ DPoP hoặc mTLS, ràng buộc token với khóa/chứng thư của client để giảm nguy cơ token bị dùng lại bởi bên đánh cắp.
- **Bảo vệ token:** không ghi token vào log, URL hoặc telemetry; lưu trữ phù hợp với nền tảng và giới hạn tiến trình có thể đọc.
- **Thu hồi và rà soát:** thu hồi consent/token khi ứng dụng không còn cần quyền, client bị xâm nhập hoặc người dùng/quản trị viên yêu cầu.

Token ngắn hạn giảm rủi ro nhưng không thay thế kiểm soát quyền. Resource Server vẫn phải kiểm tra scope và quyền tài nguyên ở mỗi request được bảo vệ.

## 8. Xử lý khi người dùng từ chối hoặc thu hồi quyền

Ứng dụng cần thiết kế trải nghiệm cho trường hợp người dùng không cấp đủ scope:

1. Authorization Server trả lỗi hoặc chỉ cấp tập quyền nhỏ hơn theo chính sách.
2. Client ghi nhận quyền thực tế được cấp và không giả định quyền còn thiếu.
3. Khi người dùng gọi tính năng cần quyền chưa có, ứng dụng giải thích tính năng đó cần quyền gì và chỉ yêu cầu thêm nếu người dùng muốn tiếp tục.
4. Nếu người dùng từ chối, ứng dụng hiển thị trạng thái phù hợp và cho phép họ tiếp tục các tính năng khác.
5. Nếu quyền bị thu hồi, ứng dụng dừng sử dụng token/refresh token liên quan theo cơ chế của OP, cập nhật phiên và yêu cầu consent lại khi có nhu cầu hợp lệ.

Thu hồi consent không nhất thiết làm một JWT access token đã phát hành mất hiệu lực tức thời nếu Resource Server chỉ xác minh chữ ký và claim cục bộ. Hệ thống cần chọn cơ chế phù hợp như access token ngắn hạn, introspection, danh sách thu hồi, sự kiện thay đổi quyền hoặc kiểm tra phiên tập trung để đáp ứng yêu cầu thu hồi nhanh.

## 9. Ví dụ: ứng dụng quản lý dự án

Một ứng dụng quản lý dự án có các tính năng xem dự án, cập nhật nhiệm vụ, mời thành viên và xuất báo cáo. Ứng dụng dùng OIDC để đăng nhập, sau đó xin quyền API theo nhu cầu.

| Thời điểm | Tính năng | Scope được yêu cầu | API kiểm tra thêm |
| --- | --- | --- | --- |
| Đăng nhập | Xác nhận danh tính và tên hiển thị | `openid profile` | ID token dành cho client; kiểm tra chữ ký, issuer, audience, nonce và thời hạn. |
| Mở danh sách dự án | Đọc dự án | `projects.read` | Người dùng có thuộc tổ chức/workspace và được phép xem dự án. |
| Cập nhật nhiệm vụ | Sửa nhiệm vụ | `tasks.write` | Người dùng có quyền sửa nhiệm vụ cụ thể; dự án chưa khóa. |
| Mời thành viên | Mời người dùng vào workspace | `workspace.members.invite` | Người dùng có vai trò quản trị phù hợp trong workspace đích. |
| Xuất báo cáo | Đọc dữ liệu báo cáo | `reports.read` | Chỉ dữ liệu thuộc tenant/phạm vi người dùng được xem. |

Khi đăng nhập, ứng dụng không cần xin `workspace.members.invite` hoặc `tasks.write` nếu người dùng chưa mở các chức năng tương ứng. Khi người dùng chọn mời thành viên, ứng dụng có thể xin thêm quyền; Authorization Server đánh giá client, người dùng và chính sách quản trị. API vẫn kiểm tra vai trò quản trị trên workspace cụ thể trước khi gửi lời mời.

Nếu người dùng không cấp quyền mời thành viên, ứng dụng vẫn có thể cho họ xem dự án hoặc cập nhật nhiệm vụ nếu các quyền đó đã được cấp. Điều này vừa giảm quyền được giữ trong token, vừa giúp ứng dụng xử lý từ chối consent một cách rõ ràng.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Xin mọi scope ngay khi đăng nhập | Người dùng cấp quyền rộng dù chưa sử dụng tính năng; token bị lộ có tác động lớn. | Xin scope cơ bản khi đăng nhập và xin thêm theo tính năng. |
| Dùng scope `admin` hoặc `full_access` cho nhiều chức năng | Khó hiểu consent và khó giới hạn quyền theo nhu cầu. | Tách scope theo tài nguyên và hành động có ý nghĩa bảo mật. |
| Dùng một access token cho mọi API | Token có thể bị dùng sai audience và tăng phạm vi tác động. | Giới hạn token theo resource/audience; dùng token riêng khi cần. |
| Coi scope là quyền truy cập mọi đối tượng | Có thể phát sinh IDOR/BOLA dù scope hợp lệ. | Kiểm tra quyền trên từng tài nguyên tại API. |
| Coi scope yêu cầu là scope được cấp | Ứng dụng có thể gọi chức năng khi người dùng chưa đồng ý. | Ghi nhận quyền thực tế và xử lý trường hợp thiếu quyền. |
| Không tách quyền đọc và ghi | Tính năng đọc có thể giữ quyền sửa/xóa không cần thiết. | Tách hành động và yêu cầu quyền ghi chỉ khi cần. |
| Xin `offline_access` cho mọi client | Refresh token dài hạn tăng rủi ro nếu bị đánh cắp. | Chỉ xin quyền ngoại tuyến khi tính năng thực sự cần chạy ngoài phiên tương tác. |
| Không xử lý thu hồi consent | Ứng dụng tiếp tục dùng token hoặc refresh token không còn được phép. | Theo dõi trạng thái quyền, xử lý lỗi refresh và thu hồi theo chính sách. |
| Gộp quyền delegated và workload | API khó phân biệt hành động thay mặt người dùng với hành động của dịch vụ. | Dùng client/grant và chính sách riêng cho workload. |

## 11. Checklist áp dụng least privilege

**Thiết kế quyền**

- [ ] Liệt kê tính năng và hành động cần thiết của từng tính năng.
- [ ] Định nghĩa scope theo tài nguyên và hành động rõ ràng; tránh quyền tổng quát không cần thiết.
- [ ] Phân biệt delegated access với application/workload access.
- [ ] Xác định API/resource đích cho từng nhóm scope.
- [ ] Tách quyền đọc, ghi, xóa và quản trị khi có ý nghĩa bảo mật.

**Xin quyền và consent**

- [ ] Chỉ yêu cầu scope cơ bản tại đăng nhập.
- [ ] Xin thêm scope khi người dùng mở tính năng cần quyền đó.
- [ ] Mô tả consent bằng hành động và loại dữ liệu dễ hiểu.
- [ ] Cho phép người dùng từ chối quyền tùy chọn mà vẫn dùng được phần ứng dụng không phụ thuộc quyền đó.
- [ ] Chỉ yêu cầu `offline_access` hoặc quyền dài hạn khi có nhu cầu thực tế.

**Thực thi và vòng đời**

- [ ] Resource Server kiểm tra chữ ký/trạng thái token, issuer, audience, thời hạn và scope.
- [ ] API kiểm tra quyền trên đối tượng cụ thể, tenant và ngữ cảnh nghiệp vụ.
- [ ] Token có thời hạn phù hợp, được bảo vệ và không xuất hiện trong log/URL.
- [ ] Có cơ chế refresh, rotation, sender constraint hoặc thu hồi phù hợp với loại client.
- [ ] Rà soát và thu hồi scope/consent không còn cần thiết.

Khi thiết kế quyền cho một tính năng, hãy lần lượt trả lời: **Tính năng thực hiện hành động nào? Hành động đó tác động đến API/tài nguyên nào? Scope tối thiểu nào mô tả hành động? Người dùng hoặc workload có quyền trên đối tượng cụ thể không? Quyền cần tồn tại trong bao lâu?** Các câu trả lời này giúp tạo ra access token hẹp, consent dễ hiểu và chính sách phân quyền có thể kiểm soát.
