# App permission khác delegated permission

Trong OAuth 2.0, một ứng dụng có thể gọi API thay mặt người dùng đã đăng nhập hoặc gọi API bằng danh tính riêng của chính ứng dụng/workload. Hai mô hình này tạo ra hai loại quyền khác nhau: **delegated permission** cho phép ứng dụng hành động trong ngữ cảnh của người dùng; **app permission** cho phép ứng dụng hành động với tư cách workload, không cần người dùng đang đăng nhập. Phân biệt đúng hai loại quyền giúp API xác định ai đang yêu cầu hành động, consent được cấp bởi ai và phạm vi truy cập cần kiểm soát như thế nào.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Hai câu hỏi khác nhau: ứng dụng đang thay mặt ai?

Giả sử một dịch vụ quản lý hóa đơn có API `invoices.example.test`. Một ứng dụng web cho phép nhân viên xem hóa đơn của chính họ; một dịch vụ lập lịch chạy ban đêm cần đọc toàn bộ hóa đơn để tạo báo cáo kế toán.

- Khi nhân viên đăng nhập và ứng dụng đọc hóa đơn trong phạm vi người đó được phép, ứng dụng hoạt động **thay mặt người dùng**. Đây là delegated access.
- Khi dịch vụ lập lịch tự chạy lúc nửa đêm, không có người dùng tương tác, workload gọi API bằng danh tính của chính nó. Đây là app-only access.

Điểm phân biệt không nằm ở việc client là web app hay service. Một ứng dụng web có thể dùng delegated permission; một backend có thể dùng delegated token khi hành động thay mặt người dùng, hoặc app permission khi chạy tác vụ nền. Câu hỏi cốt lõi là API đang nhận yêu cầu trong ngữ cảnh người dùng hay trong ngữ cảnh workload.

| Thuộc tính | Delegated permission | App permission |
|---|---|---|
| Danh tính thực hiện | Ứng dụng/client cùng với người dùng | Ứng dụng/workload tự nó |
| Người dùng cần đăng nhập? | Thường có một người dùng đã xác thực trong luồng cấp quyền | Không cần người dùng tương tác tại thời điểm lấy token |
| Ngữ cảnh quyền | Quyền ứng dụng được ủy quyền kết hợp với quyền và chính sách của người dùng | Quyền được cấp trực tiếp cho workload theo chính sách tổ chức |
| Luồng thường gặp | Authorization Code + PKCE; có thể có refresh token theo chính sách | Client Credentials hoặc workload identity tương đương |
| Consent/phê duyệt | Người dùng có thể consent; một số scope yêu cầu admin consent | Thường cần quản trị viên hoặc quy trình cấp quyền ứng dụng phê duyệt |
| API cần kiểm tra | Client, người dùng, scope và quyền trên tài nguyên | Client/workload, app role/permission và chính sách tài nguyên |
| Ví dụ | Nhân viên đọc các hóa đơn họ được phép xem | Dịch vụ đối soát đọc tập hóa đơn được cấp cho workload |

## 2. Delegated permission: ứng dụng hành động thay mặt người dùng

Delegated permission cho phép client gọi API trong ngữ cảnh một người dùng đã xác thực. Người dùng là một phần của quyết định truy cập, cùng với ứng dụng và quyền được cấp.

Ví dụ: nhân viên đăng nhập vào ứng dụng quản lý hóa đơn. Ứng dụng yêu cầu scope `invoices.read`, người dùng hoặc quản trị viên chấp thuận theo chính sách. Access token được cấp để ứng dụng gọi API. API kiểm tra scope và tiếp tục xác định nhân viên có được xem hóa đơn cụ thể hay không.

Một luồng thường gặp:

1. Người dùng bắt đầu đăng nhập vào client.
2. Client gửi authorization request qua Authorization Code Flow, dùng PKCE cho public client và theo thực hành hiện đại cho confidential client.
3. Client yêu cầu scope delegated mà API công bố, ví dụ `invoices.read`.
4. Authorization Server xác thực người dùng và xử lý consent hoặc admin approval.
5. Client đổi authorization code lấy access token.
6. Client gửi access token đến API.
7. API xác minh token, xác định người dùng và client, kiểm tra delegated scope rồi áp dụng quyền trên tài nguyên.

Trong mô hình delegated, việc người dùng consent cho ứng dụng không đồng nghĩa ứng dụng được phép vượt quá quyền mà người dùng có. Nếu người dùng không được xem hóa đơn của phòng ban khác, một scope đọc hóa đơn không tự cấp quyền nghiệp vụ đó.

### Ví dụ access token delegated

Payload minh họa sau khi token đã được xác minh; tên và cách biểu diễn claim phụ thuộc Authorization Server:

```json
{
  "iss": "https://login.example.test",
  "aud": "https://invoices.example.test",
  "sub": "user-4821",
  "client_id": "invoice-web",
  "scope": "invoices.read",
  "exp": 1893456000
}
```

Trong một số nền tảng, delegated scope được thể hiện bằng claim `scp`; ở nền tảng khác, tên claim hoặc cách mã hóa có thể khác. OAuth 2.0 không quy định một claim JWT chung bắt buộc tên `scp`. API phải tuân theo access-token profile và hợp đồng đã thống nhất với Authorization Server.

## 3. App permission: workload hành động bằng danh tính riêng

App permission cấp quyền trực tiếp cho một client/workload. API không dựa vào một người dùng đang đăng nhập để quyết định yêu cầu. Quyền thường được phê duyệt bởi quản trị viên, chủ sở hữu tài nguyên hoặc quy trình quản trị ứng dụng của tổ chức.

Ví dụ: dịch vụ `invoice-reconciliation-worker` chạy theo lịch cần đọc các hóa đơn thuộc phạm vi tổ chức để đối chiếu. Dịch vụ xác thực bằng credential của workload, lấy access token theo Client Credentials Grant hoặc cơ chế workload identity được Authorization Server hỗ trợ, rồi gọi API.

Luồng thường gặp:

1. Quản trị viên đăng ký workload và phê duyệt các app permission cần thiết.
2. Workload có danh tính máy được quản lý, chẳng hạn service principal, workload identity hoặc client registration.
3. Workload xác thực với Authorization Server bằng phương thức phù hợp: private key assertion, mTLS, client secret được bảo vệ hoặc cơ chế identity federation.
4. Workload gửi token request bằng Client Credentials Grant.
5. Authorization Server kiểm tra client, grant, scope/resource và chính sách cấp quyền.
6. Authorization Server cấp access token app-only.
7. Workload gọi API; API xác minh token và kiểm tra quyền được cấp cho workload.

Không có bước đăng nhập người dùng hoặc consent tương tác trong Client Credentials. Việc phê duyệt app permission thường diễn ra trước, trong quá trình cấu hình/quản trị client. Nếu workload cần quyền mới, phải cập nhật quy trình cấp quyền tương ứng; không tự thêm scope vào request để vượt qua phê duyệt.

### Ví dụ token app-only

```json
{
  "iss": "https://login.example.test",
  "aud": "https://invoices.example.test",
  "sub": "workload-9931",
  "client_id": "invoice-reconciliation-worker",
  "roles": ["Invoices.Read.All"],
  "exp": 1893456000
}
```

Ví dụ dùng `roles` để minh họa app permission. Đây là quy ước của một số hệ sinh thái/Authorization Server, không phải claim OAuth 2.0 phổ quát. Nền tảng khác có thể dùng claim khác hoặc introspection. API phải biết rõ profile token app-only được phát hành cho mình.

Trong token app-only, `sub` có thể đại diện cho client/workload thay vì người dùng. Không suy luận rằng có `sub` thì luôn có user session. API cần xác định token thuộc loại delegated hay app-only theo profile tin cậy, không chỉ dựa vào việc payload có hoặc không có một claim đơn lẻ.

## 4. So sánh luồng cấp token

```mermaid
flowchart TD
    A[Ứng dụng cần gọi API] --> B{Có hành động thay mặt người dùng?}
    B -- Có --> C[Authorization Code + PKCE]
    C --> D[Người dùng xác thực và consent theo chính sách]
    D --> E[Access token delegated]
    E --> F[API kiểm tra client + user + delegated scope]
    B -- Không --> G[Workload identity / Client Credentials]
    G --> H[Quản trị viên đã phê duyệt app permission]
    H --> I[Access token app-only]
    I --> J[API kiểm tra workload + app permission]
```

Hai luồng có thể cùng truy cập một API, nhưng API phải phân biệt ngữ cảnh quyền. Không dùng access token delegated như app-only token hoặc ngược lại chỉ vì cả hai có cùng audience.

### Ví dụ token request delegated

Yêu cầu dưới đây minh họa Authorization Code Flow; người dùng được chuyển đến authorization endpoint trước, sau đó client đổi code tại token endpoint:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization_code>&redirect_uri=https%3A%2F%2Finvoice.example.test%2Fcallback&client_id=invoice-web&code_verifier=<pkce_verifier>
```

Scope được yêu cầu trong authorization request và phải theo tên scope mà API công bố. Confidential client còn xác thực client bằng phương thức đã đăng ký.

### Ví dụ token request app-only

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=invoice-reconciliation-worker&scope=https%3A%2F%2Finvoices.example.test%2F.default
```

Giá trị scope trong ví dụ là quy ước của một số nhà cung cấp để yêu cầu tập app permission đã được cấu hình trước. Không phải mọi Authorization Server đều hỗ trợ cú pháp `/.default`; cần dùng đúng tài liệu và profile của nhà cung cấp. Client cũng phải xác thực bằng credential hoặc cơ chế workload identity đã đăng ký.

Theo RFC 6749, Client Credentials Grant dành cho confidential client. Token response của grant này không được chứa refresh token theo đặc tả; workload thường yêu cầu access token mới khi cần bằng cách xác thực client lại.

## 5. Consent và phê duyệt quyền

Consent là một phần của việc cấp quyền, nhưng cách consent khác nhau giữa delegated permission và app permission.

### Delegated consent

Người dùng có thể được yêu cầu chấp thuận để ứng dụng hành động thay mặt họ. Tùy chính sách Authorization Server, một số scope có thể được người dùng tự consent; scope nhạy cảm hoặc bị quản trị viên giới hạn có thể cần admin consent.

Khi thiết kế delegated permission:

- Giải thích dữ liệu ứng dụng sẽ truy cập và hành động có thể thực hiện.
- Chỉ yêu cầu scope cần cho tính năng đang dùng.
- Tôn trọng việc người dùng từ chối; không bật tính năng khi scope chưa được cấp.
- Không coi consent là quyền sở hữu tài nguyên. API vẫn phải kiểm tra user authorization.
- Khi yêu cầu scope mới, dùng quy trình authorization phù hợp; refresh token không tự mở rộng quyền đã cấp.

### App permission approval

App permission thường có thể cho workload quyền rộng hơn quyền của một người dùng đơn lẻ, ví dụ đọc dữ liệu của toàn tổ chức. Vì vậy, việc cấp quyền thường cần quản trị viên hoặc chủ sở hữu tài nguyên phê duyệt. Một số nền tảng gọi quy trình này là admin consent, application permission grant hoặc app-role assignment.

Quy trình quản trị nên ghi nhận:

- Workload/client nào được cấp quyền.
- API/resource nào là đích.
- App permission cụ thể và lý do nghiệp vụ.
- Người hoặc vai trò đã phê duyệt.
- Thời điểm cấp, phạm vi tenant/tổ chức và thời hạn rà soát.
- Quy trình thu hồi khi workload không còn cần quyền.

Không nhầm admin consent cho delegated scope với app permission grant. Một quyền delegated được admin consent vẫn có thể yêu cầu người dùng trong token; app permission cho phép workload hoạt động không có user context. Cần đọc loại quyền trong API registration và token profile, không chỉ dựa vào người phê duyệt.

## 6. API xác định token delegated hay app-only như thế nào?

Resource Server không được quyết định chỉ bằng tên client gửi trong request hoặc một header tùy ý. Nó phải xác minh access token theo profile đã thống nhất, sau đó áp dụng chính sách cho đúng loại token.

Các bước cơ bản:

1. Xác minh token: chữ ký hoặc introspection, issuer, audience/resource, thời hạn và các claim bắt buộc.
2. Xác định loại quyền theo profile token của Authorization Server: delegated hay app-only.
3. Kiểm tra client/workload được phép gọi API và đúng tenant/tổ chức.
4. Với delegated token, xác định user subject và kiểm tra delegated scope cùng quyền trên tài nguyên.
5. Với app-only token, kiểm tra app permission/role đã được cấp cho workload và giới hạn tài nguyên tương ứng.
6. Áp dụng chính sách nghiệp vụ bổ sung: trạng thái dữ liệu, ownership, tenant isolation, phân loại dữ liệu và điều kiện vận hành.
7. Từ chối nếu token hợp lệ về mật mã nhưng sai loại quyền, thiếu permission hoặc không đúng resource.

Ví dụ ma trận quyết định:

| API operation | Delegated token | App-only token |
|---|---|---|
| Xem hóa đơn của chính người dùng | Cho phép nếu scope đọc được cấp và user có quyền với hóa đơn | Không cho phép nếu app permission không được thiết kế cho thao tác người dùng; không giả lập user owner. |
| Đối soát tất cả hóa đơn theo lịch | Có thể không phù hợp vì cần user session/consent và quyền của user | Cho phép nếu workload có app permission cần thiết và nằm trong phạm vi phê duyệt. |
| Xóa hóa đơn | Cần scope thích hợp và kiểm tra quyền người dùng/tài nguyên | Cần app permission xóa riêng, phê duyệt mạnh và kiểm soát bổ sung. |

## 7. Không nhầm app permission với role nghiệp vụ của người dùng

Một ứng dụng có thể có các vai trò nội bộ như `BillingAdmin`, `InvoiceApprover` hoặc `ReadOnlyUser`. Đây là các role nghiệp vụ của người dùng trong hệ thống. App permission lại là quyền mà tổ chức cấp cho chính workload/client để gọi API.

Ví dụ:

- `InvoiceApprover` có thể là vai trò của nhân viên được phép duyệt hóa đơn.
- `Invoices.Read.All` có thể là app permission cho phép một workload đọc toàn bộ hóa đơn trong phạm vi tenant.

Hai tên có thể đều được biểu diễn bằng claim hoặc cấu hình role, nhưng ý nghĩa và chủ thể khác nhau. API phải biết role thuộc user hay workload. Không gán app permission vào user session như thể đó là vai trò của người dùng; cũng không suy ra một workload được phép hành động vì người dùng nào đó có role quản trị.

## 8. Nguyên tắc least privilege cho app permission

App permission có thể tạo blast radius lớn vì workload không bị giới hạn bởi quyền của một người dùng đang đăng nhập. Khi credential của workload bị lộ, kẻ tấn công có thể dùng toàn bộ app permission đã cấp cho đến khi bị phát hiện hoặc thu hồi.

Các biện pháp cần áp dụng:

1. Tạo danh tính riêng cho từng workload và môi trường; không dùng chung một client identity cho mọi dịch vụ.
2. Chỉ cấp app permission tối thiểu cho API và thao tác cần thiết.
3. Tách quyền đọc, tạo, cập nhật và xóa; tránh cấp quyền toàn tổ chức nếu chỉ cần một tập dữ liệu.
4. Ưu tiên workload identity federation, chứng thư hoặc private-key assertion khi phù hợp; nếu dùng secret, lưu trong secret manager và xoay vòng.
5. Giới hạn nơi workload có thể chạy và ai có thể thay đổi cấu hình/credential.
6. Rà soát app permission định kỳ, ghi lại chủ sở hữu và lý do cấp.
7. Theo dõi hoạt động app-only riêng với hoạt động người dùng.
8. Thu hồi grant hoặc vô hiệu hóa workload khi không còn nhu cầu hoặc nghi ngờ credential bị lộ.
9. Resource Server tiếp tục giới hạn theo tenant, resource và nghiệp vụ; app permission rộng không có nghĩa bỏ qua mọi kiểm tra dữ liệu.

## 9. Bảo vệ delegated permission

Delegated access cũng cần giới hạn quyền. Việc có người dùng trong token không khiến mọi hành động trở nên an toàn.

- Yêu cầu scope tối thiểu và dùng incremental authorization khi tính năng cần thêm quyền.
- Dùng Authorization Code + PKCE, bảo vệ `state` và callback.
- Xác minh access token tại API, kiểm tra issuer, audience, thời hạn và scope.
- Kiểm tra quyền của user trên từng tài nguyên, không chỉ dựa vào scope.
- Bảo vệ refresh token và hỗ trợ rotation/thu hồi theo chính sách.
- Không dùng email hoặc tên hiển thị làm khóa định danh; liên kết người dùng theo issuer/subject phù hợp.
- Khi người dùng bị khóa hoặc rời tổ chức, xử lý phiên và grant theo chính sách; không giả định token đã phát hành lập tức biến mất.

## 10. Các tình huống cần phân biệt

### Tác vụ nền do người dùng khởi chạy

Một nhân viên bấm “Xuất báo cáo của tôi”, sau đó backend xử lý bất đồng bộ. Nếu báo cáo chỉ được phép chứa dữ liệu mà nhân viên đó có thể xem, backend nên duy trì ngữ cảnh delegated an toàn hoặc tạo tác vụ gắn với user/tenant đã xác minh. Không đổi sang app-only token có quyền đọc toàn tổ chức rồi quên giới hạn dữ liệu theo người dùng.

### Tác vụ nền của tổ chức

Một workload chạy mỗi đêm để đối soát toàn bộ dữ liệu được quản trị viên phê duyệt. App-only access phù hợp hơn vì không phụ thuộc người dùng đang đăng nhập. Quyền phải được phê duyệt, gắn với workload cụ thể và giới hạn theo nhiệm vụ.

### Dịch vụ nhận request từ người dùng rồi gọi dịch vụ khác

Nếu dịch vụ cần gọi API thứ hai thay mặt người dùng, có thể cần token exchange hoặc On-Behalf-Of flow theo nền tảng. Đây vẫn là delegated context và cần chính sách riêng. Không tự chuyển một token delegated thành app-only token bằng cách thay claim hoặc đổi client ID. Token exchange không tự cấp thêm quyền vượt quá chính sách và grant được cho phép.

## 11. Những lỗi triển khai thường gặp

- **Dùng app permission cho tính năng cá nhân:** workload có thể đọc dữ liệu vượt quyền của người dùng; giữ delegated context và kiểm tra ownership.
- **Dùng delegated permission cho tác vụ không có người dùng:** phụ thuộc phiên người dùng, consent và refresh token; dùng workload identity nếu nhiệm vụ thực sự do service thực hiện.
- **Coi admin consent là delegated permission:** người phê duyệt không quyết định loại token; phân biệt loại grant và ngữ cảnh user/app.
- **Coi `roles` hoặc `scp` là claim OAuth phổ quát:** đây là quy ước của một số provider; tuân theo profile token cụ thể.
- **Chỉ kiểm tra token có chữ ký hợp lệ:** vẫn phải xác minh issuer, audience, thời hạn, loại token và quyền.
- **Dùng ID token để gọi API:** ID token dành cho OIDC client; API cần access token đúng audience/resource.
- **Coi app permission là role của người dùng:** chủ thể được cấp quyền khác nhau; không trộn quyền workload vào user context.
- **Cấp quyền toàn tổ chức cho tiện:** tăng blast radius; giới hạn resource và thao tác.
- **Dùng chung credential giữa nhiều workload:** khó quy trách nhiệm và thu hồi riêng; tạo danh tính riêng.
- **Không rà soát app permission cũ:** quyền tích lũy theo thời gian; cần owner, expiry/review và quy trình revoke.

## 12. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| User đăng nhập, token có delegated scope hợp lệ | API xác định đúng user/client, kiểm tra scope và quyền trên tài nguyên. |
| Delegated token thiếu scope cần thiết | API từ chối với lỗi quyền phù hợp. |
| Delegated token hợp lệ nhưng user không sở hữu tài nguyên | API từ chối theo chính sách tài nguyên. |
| Client Credentials token có app permission được phê duyệt | API cho phép đúng thao tác và phạm vi đã cấp. |
| App-only token không có app permission cần thiết | API từ chối. |
| App-only token bị gửi đến endpoint chỉ hỗ trợ delegated | API từ chối; không giả lập user context. |
| Delegated token bị gửi đến endpoint chỉ hỗ trợ workload | API từ chối. |
| Token có audience sai | API từ chối trước khi xử lý nghiệp vụ. |
| Token hợp lệ nhưng tenant không được phép | API từ chối theo tenant policy. |
| App permission bị thu hồi | Token/grant được xử lý theo cơ chế thu hồi và cache; workload không tiếp tục được cấp quyền mới. |
| Credential workload bị xoay vòng | Chỉ credential đã đăng ký và còn hiệu lực được chấp nhận. |
| Workload A thử dùng credential của Workload B | Bị từ chối hoặc bị phát hiện qua identity binding. |
| Tác vụ nền thay mặt user chạy sau khi user logout | Hành vi tuân theo chính sách tác vụ; không âm thầm nâng thành app-only. |

## 13. Ghi nhớ

Delegated permission cho phép ứng dụng gọi API thay mặt người dùng; quyền thực tế phụ thuộc grant, scope, danh tính người dùng và chính sách trên tài nguyên. App permission cho phép workload gọi API bằng danh tính riêng, thường qua Client Credentials hoặc workload identity, sau khi quyền ứng dụng được quản trị viên/quy trình tổ chức phê duyệt. Delegated token mang ngữ cảnh user; app-only token không đại diện cho người dùng đang đăng nhập. Claim như `scp` và `roles` là quy ước của một số nền tảng, không phải định dạng bắt buộc chung của OAuth. API phải xác minh token, phân biệt đúng loại quyền và kiểm tra tenant/tài nguyên. Chọn delegated cho hành động thay mặt người dùng, app-only cho tác vụ workload độc lập; luôn áp dụng least privilege, bảo vệ credential và rà soát/thu hồi quyền theo vòng đời dịch vụ.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 4.1 Authorization Code Grant và 4.4 Client Credentials Grant.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- OpenID Connect Core 1.0 — phân biệt xác thực OIDC với quyền truy cập API OAuth.
