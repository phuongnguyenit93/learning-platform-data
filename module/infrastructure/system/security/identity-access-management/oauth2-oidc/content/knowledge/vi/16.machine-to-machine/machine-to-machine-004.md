# Không suy diễn danh tính người dùng từ token ứng dụng

Trong OAuth 2.0 và OpenID Connect (OIDC), một ứng dụng hoặc dịch vụ có thể gọi API thay mặt chính nó mà không có người dùng đang đăng nhập. Đây là mô hình machine-to-machine (M2M), thường dùng cho tác vụ nền, dịch vụ nội bộ, bộ lập lịch, pipeline xử lý dữ liệu hoặc các workload giao tiếp với nhau. Khi đó, access token thể hiện quyền của client/workload theo cơ chế cấp quyền đã thỏa thuận; nó không tự chứng minh có một người dùng cụ thể đang thực hiện yêu cầu.

Phạm vi của bài là bảo mật danh tính và ủy quyền trong tích hợp M2M nói chung: phân biệt danh tính ứng dụng với danh tính con người, hiểu token được cấp theo grant nào và giữ đúng ngữ cảnh khi API xử lý yêu cầu. Nguyên tắc quan trọng nhất là **không suy diễn người dùng từ token ứng dụng**. Nếu token đại diện cho một service principal, API phải xử lý yêu cầu như hành động của service đó. Muốn hành động thay mặt người dùng, hệ thống phải có một luồng delegation rõ ràng và token phải mang ngữ cảnh người dùng được xác thực.

## 1. Hai loại danh tính khác nhau

Một hệ thống M2M thường có ít nhất hai loại chủ thể:

- **Client/workload identity:** danh tính của ứng dụng, dịch vụ, job hoặc workload đang gọi API. Ví dụ **billing-worker**, **report-generator** hoặc một workload chạy trong cluster.
- **Human user identity:** danh tính của người dùng đã xác thực, chẳng hạn nhân viên đang mở ứng dụng và yêu cầu xem báo cáo.

Hai danh tính có thể cùng xuất hiện trong một yêu cầu được ủy quyền, nhưng không đồng nghĩa. Dịch vụ **report-generator** có thể chạy lúc 02:00 và gọi API tạo báo cáo mà không có ai đăng nhập. Token của dịch vụ chứng minh workload được phép gọi chức năng đó; token không cho biết một nhân viên nào đã yêu cầu thao tác.

| Câu hỏi | M2M app-only | User-delegated |
|---|---|---|
| Ai được xác thực? | Client hoặc workload. | Người dùng và client đang đại diện cho người dùng. |
| Có người dùng tương tác trong giao dịch không? | Không nhất thiết; thường không có. | Có một ngữ cảnh người dùng đã được xác thực trước đó hoặc trong flow. |
| Quyền đại diện cho ai? | Ứng dụng/workload theo quyền ứng dụng. | Người dùng trong phạm vi quyền được ủy quyền cho client. |
| Ví dụ | Dịch vụ sao lưu đọc các bản ghi được cấp phép. | Nhân viên xem những bản ghi mà chính họ được phép xem. |
| API nên ghi nhận | Client/workload là actor hoặc caller. | User là subject; client/service là actor nếu giao thức cung cấp ngữ cảnh đó. |

Không nên đặt tên biến hoặc log chung chung như currentUser cho cả hai loại. Hãy biểu diễn rõ client_id, workload identity, subject người dùng và actor/delegating client theo mô hình mà Authorization Server phát hành.

## 2. Client Credentials đại diện cho ứng dụng

OAuth 2.0 Client Credentials Grant được thiết kế cho confidential client truy cập tài nguyên dưới danh nghĩa chính client. Client xác thực với Authorization Server bằng phương thức đã đăng ký, chẳng hạn client secret, private key JWT hoặc mutual TLS, rồi yêu cầu access token với scope phù hợp.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>AS: Token request, grant_type=client_credentials
    W->>AS: Client authentication
    AS->>AS: Xác minh client và chính sách app permission
    AS-->>W: Access token cho resource và scope được cấp
    W->>API: API request với access token
    API->>API: Xác minh token và quyền của workload
    API-->>W: Kết quả trong phạm vi được phép
~~~

Ví dụ token request:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=reports.read
~~~

Client gửi thông tin xác thực theo phương thức đã đăng ký. Không đưa client secret vào URL, log, source code, image container hoặc repository. Với workload có khả năng giữ khóa riêng, private_key_jwt hoặc mTLS thường giúp tránh dùng một shared secret dài hạn ở nhiều nơi. Trong môi trường cloud hoặc orchestration, workload identity/federation có thể cấp danh tính ngắn hạn dựa trên môi trường thực thi thay vì nhúng credential tĩnh.

Phản hồi token có thể gồm access token, token type và thời hạn. Client Credentials không phải OIDC user login flow: thông thường không có ID token, không có UserInfo của người dùng và không có human subject được xác thực trong giao dịch. Theo OAuth 2.0, Authorization Server không nên phát hành refresh token cho Client Credentials Grant; client thường lấy access token mới bằng cách xác thực lại khi token hiện tại hết hạn.

## 3. Scope và quyền ứng dụng không phải quyền người dùng

Trong M2M, scope như reports.read, inventory.sync hoặc billing.export thường biểu diễn quyền ứng dụng được phép thực hiện. Scope được cấp phụ thuộc client registration, consent/quản trị của tổ chức và policy Authorization Server.

Scope không chứng minh:

- Một người dùng cụ thể đã đăng nhập.
- Người dùng đó đã yêu cầu tác vụ.
- Người dùng có quyền trên mọi đối tượng mà API quản lý.
- Client được phép tự chọn user ID rồi yêu cầu API hành động như người đó.

Ví dụ, **billing-worker** có scope invoices.read có thể được phép đọc hóa đơn trong tập dữ liệu phục vụ đối soát. Scope đó không tự biến request thành hành động của nhân viên kế toán Alice. Nếu API cần giới hạn theo tenant, tài khoản khách hàng hoặc loại hóa đơn, API phải kiểm tra thêm resource policy.

Authorization Server và Resource Server cần phân biệt app permission với delegated permission. Có thể dùng quy ước scope hoặc claim riêng, nhưng ngữ nghĩa phải được định nghĩa trong hợp đồng giữa các hệ thống; không suy diễn chỉ từ tên scope.

## 4. Đọc token theo ngữ cảnh cấp quyền

JWT access token có thể chứa các claim như iss, sub, aud, exp, client_id, scope hoặc claim tùy chỉnh. Opaque token có thể được Resource Server kiểm tra bằng introspection. Tên và ngữ nghĩa claim phụ thuộc profile token mà Authorization Server cam kết; API phải dựa trên cấu hình và hợp đồng tin cậy, không đoán ý nghĩa từ một payload bất kỳ.

Một số điểm cần kiểm tra:

| Trường/claim | Câu hỏi cần trả lời |
|---|---|
| iss | Token do Authorization Server nào phát hành? Có đúng issuer tin cậy không? |
| aud | Token dành cho API/resource nào? Có bao gồm API đang nhận request không? |
| exp, nbf, iat | Token có đang nằm trong khoảng thời gian được chấp nhận không? |
| client_id | Client nào đã yêu cầu hoặc được gắn với token? |
| sub | Subject được định nghĩa là ai theo profile token này: người dùng hay client/workload? |
| scope hoặc roles | Những quyền nào được cấp và các giá trị có ý nghĩa gì trong API này? |
| act hoặc actor-related claims | Có actor đang hành động thay mặt subject khác không, và profile nào định nghĩa điều đó? |
| jti | Có định danh token để audit hoặc hỗ trợ kiểm soát replay không? |

**Không có quy tắc an toàn nào cho phép kết luận sub luôn là con người.** Với token M2M, subject có thể biểu diễn client hoặc service principal theo profile của Authorization Server. Với token delegated, subject có thể là người dùng và client/actor được thể hiện riêng. API phải hiểu profile token đã thỏa thuận, kiểm tra client_id/actor và subject theo đúng ngữ cảnh.

Đối với JWT, decode payload chỉ cho biết dữ liệu được mã hóa Base64URL; nó không xác minh chữ ký. Resource Server phải xác minh chữ ký bằng khóa tin cậy, thuật toán được cho phép, issuer, audience, thời hạn và các claim cần thiết. Với opaque token, API gọi introspection qua kênh xác thực để kiểm tra token active và metadata quyền. Không dùng ID token thay cho access token.

## 5. Không biến client identity thành human identity

Một lỗi thiết kế nguy hiểm là lấy client_id hoặc sub của workload rồi gán vào trường user_id trong hệ thống nghiệp vụ. Sau đó API ghi nhận mọi thao tác của workload như thể một người dùng cụ thể đã thực hiện. Điều này làm sai audit trail, có thể bỏ qua kiểm tra quyền cá nhân và tạo điều kiện cho confused deputy.

Ví dụ sai:

~~~text
access_token:
  client_id = invoice-worker
  sub = invoice-worker
  scope = invoices.write

API:
  current_user = token.sub
  update_invoice(owner_user_id = current_user)
~~~

Ở đây token chỉ chứng minh invoice-worker là client được cấp quyền invoices.write. Nó không chứng minh invoice-worker là một nhân viên hay chủ sở hữu hóa đơn. Không được lưu invoice-worker vào cột created_by_user_id hoặc approved_by_user_id như thể đó là con người.

Thiết kế đúng nên giữ rõ ngữ cảnh:

~~~text
authorization_context:
  actor_type = "workload"
  client_id = "invoice-worker"
  subject_type = "service_principal"
  subject_id = "invoice-worker"
  granted_scopes = ["invoices.write"]
  human_user_id = null

audit_event:
  actor = "invoice-worker"
  actor_type = "workload"
  delegated_user = null
  action = "invoice.update"
~~~

Tên trường cụ thể tùy mô hình dữ liệu, nhưng không được điền một user ID giả để tránh giá trị null. Khi không có người dùng, biểu diễn rõ rằng thao tác là app-only.

## 6. Khi cần hành động thay mặt người dùng

Nếu một dịch vụ cần gọi API với quyền của người dùng, Client Credentials không đáp ứng yêu cầu đó. Hệ thống phải sử dụng một mô hình delegation được Authorization Server hỗ trợ, ví dụ:

- Authorization Code Flow để người dùng đăng nhập và cấp quyền cho client.
- Token Exchange theo RFC 8693 để đổi một token đầu vào thành token phù hợp cho dịch vụ đích, nếu Authorization Server hỗ trợ.
- On-behalf-of flow do nền tảng/nhà cung cấp định nghĩa, với quy tắc rõ về subject, actor và audience.

Trong mô hình delegated, token phải giữ được ngữ cảnh người dùng đã được xác thực và client đang hành động thay mặt họ. API cần phân biệt:

- **Subject:** người dùng mà quyền truy cập được ủy quyền gắn với.
- **Actor/client:** ứng dụng hoặc dịch vụ thực hiện lời gọi thay mặt subject.
- **Audience:** API cụ thể được phép nhận token.
- **Scope/permission:** hành động được ủy quyền trong phạm vi đã cấp.

Ví dụ: Alice đăng nhập vào ứng dụng báo cáo và cho phép ứng dụng đọc báo cáo của cô ấy. Backend gọi dịch vụ Reports API theo mô hình on-behalf-of. API có thể ghi nhận Alice là subject và reporting-backend là actor. Nếu backend thay vào đó dùng Client Credentials, API chỉ biết backend có quyền ứng dụng; không thể suy ra Alice là người yêu cầu.

Không được tự thêm user_id vào request header để giả lập delegation. User context phải được phát hành hoặc xác nhận bằng cơ chế tin cậy và được API kiểm tra; header do client tùy ý gửi như X-User-Id không phải bằng chứng danh tính.

## 7. Phân biệt app-only và delegated token

| Thuộc tính | App-only / Client Credentials | Delegated / On-behalf-of |
|---|---|---|
| Nguồn quyền | App permission được cấp cho client/workload. | Quyền người dùng đã cấp cho client, kết hợp policy của tổ chức. |
| Human user | Không cần có. | Có subject người dùng trong ngữ cảnh delegation. |
| Actor | Workload/client. | Workload/client đang hành động thay mặt subject. |
| sub | Theo profile có thể là client/service principal; không giả định là người. | Thường định danh người dùng được ủy quyền theo profile token. |
| Audit | Ghi app/workload là actor; human user để trống. | Ghi cả subject người dùng và actor/client. |
| Quyền trên dữ liệu | Giới hạn theo app permission và policy tài nguyên. | Phải thỏa cả quyền được ủy quyền và policy tài nguyên của người dùng. |
| Token acquisition | Client xác thực trực tiếp với token endpoint bằng Client Credentials. | Có bước xác thực/cấp quyền người dùng hoặc token exchange được tin cậy. |

Tên grant không phải thông tin duy nhất cần kiểm tra. Một số hệ thống dùng token exchange hoặc profile riêng để tạo token cho service. API cần biết hợp đồng token của issuer và không dựa vào phỏng đoán rằng mọi token của một client đều app-only hoặc delegated.

## 8. Kiểm tra quyền ở Resource Server

Resource Server phải tự đưa ra quyết định authorization cho mỗi request. Một access token hợp lệ chỉ chứng minh token được phát hành và còn hiệu lực theo các kiểm tra; nó không mặc nhiên cho phép mọi hành động trên mọi tài nguyên.

Quy trình tổng quát:

1. Nhận bearer access token qua header Authorization.
2. Xác minh token bằng JWT validation hoặc introspection theo loại token.
3. Kiểm tra issuer, audience, thời hạn, token type và client/workload identity.
4. Xác định token là app-only hay delegated theo profile đã cấu hình.
5. Kiểm tra scope/permission cần cho endpoint.
6. Kiểm tra tenant, resource ownership, relationship, trạng thái tài nguyên và policy hiện tại.
7. Nếu là delegated request, kiểm tra thêm quyền của subject và actor có được phép thực hiện hành động đó không.
8. Ghi audit với actor, subject, client, resource và kết quả quyết định theo dữ liệu thực có.

Không cho client tự chọn subject bằng query parameter hoặc header rồi coi đó là danh tính đã xác thực. Nếu API hỗ trợ thao tác quản trị trên nhiều người dùng, quyền đó phải được định nghĩa rõ trong app permission và policy; audit vẫn phải ghi workload là actor.

## 9. Nguy cơ confused deputy

Confused deputy xảy ra khi một dịch vụ có quyền rộng bị client hoặc caller lợi dụng để thực hiện hành động ngoài ý định. Trong M2M, một backend có thể có quyền đọc nhiều tenant, còn caller chỉ được truy cập tenant của mình. Nếu backend nhận tenant_id hoặc user_id từ request rồi dùng quyền rộng của chính nó mà không kiểm tra quan hệ, backend trở thành confused deputy.

Ví dụ:

1. data-exporter có app permission đọc dữ liệu của nhiều tenant để chạy tác vụ định kỳ.
2. Một client bên ngoài gọi endpoint export và gửi tenant_id=tenant-B.
3. Backend dùng access token M2M của chính nó để đọc dữ liệu tenant-B.
4. Backend không kiểm tra caller có quyền yêu cầu tenant-B.
5. Dữ liệu tenant-B bị xuất trái phép dù token của workload hoàn toàn hợp lệ.

Các kiểm soát:

- Giới hạn audience và scope theo từng API/chức năng.
- Dùng workload identity riêng cho từng dịch vụ và môi trường.
- Không dùng credential của service có quyền rộng cho mọi caller.
- Nếu service nhận yêu cầu thay mặt người dùng, truyền delegation context có thể xác minh được.
- Kiểm tra tenant/resource policy tại service có quyền truy cập dữ liệu.
- Không tin user_id, tenant_id, role hoặc X-Forwarded-User do caller tùy ý cung cấp.
- Ghi audit cả caller ban đầu, workload actor và subject delegated nếu có.

## 10. Bảo vệ credential của workload

Client Credentials cần một cơ chế xác thực client mạnh. Rủi ro lớn nhất là credential bị lộ qua repository, biến môi trường bị thu thập, image/container, log, bản dump, pipeline CI/CD hoặc máy chủ bị xâm nhập.

Thực hành tốt:

- Ưu tiên workload identity hoặc federation khi nền tảng hỗ trợ để giảm credential tĩnh.
- Với private_key_jwt hoặc mTLS, bảo vệ private key/chứng thư trong secret manager hoặc hardware-backed key store phù hợp.
- Nếu phải dùng client secret, sinh ngẫu nhiên đủ mạnh, lưu trong secret manager, phân phối có kiểm soát và không dùng chung giữa môi trường.
- Rotate credential theo lịch và khi có dấu hiệu lộ; hỗ trợ giai đoạn overlap ngắn để chuyển đổi không gián đoạn.
- Thu hồi credential cũ sau khi xác nhận workload đã dùng credential mới.
- Cấp một client identity riêng cho mỗi workload, môi trường và ranh giới tin cậy.
- Hạn chế quyền đọc secret; audit truy cập và cảnh báo khi có hành vi bất thường.
- Không ghi credential, token hoặc private key vào log.

Không nhúng client secret vào SPA, ứng dụng mobile hoặc binary phân phối cho người dùng cuối. Các ứng dụng đó không thể giữ bí mật lâu dài; dùng Authorization Code + PKCE cho đăng nhập người dùng hoặc mô hình workload/native identity phù hợp với môi trường.

## 11. Vòng đời access token M2M

Access token M2M nên có thời hạn phù hợp với thời gian tác vụ và mức độ rủi ro. Token quá dài làm tăng thời gian sử dụng được nếu bị đánh cắp; token quá ngắn có thể làm hệ thống gọi token endpoint quá thường xuyên. Client nên cache token theo issuer, client identity, audience/resource và scope; chỉ lấy token mới khi token cũ sắp hết hạn hoặc không còn phù hợp.

Với Client Credentials, client thường xác thực lại để lấy access token mới khi token hết hạn. Không tự lưu một refresh token dài hạn như thể đó là yêu cầu mặc định của grant này. Nếu provider có extension riêng, phải hiểu rõ vòng đời, ràng buộc và cơ chế thu hồi của extension.

Khi workload bị decommission hoặc credential bị lộ:

1. Vô hiệu hóa workload identity hoặc client credential tại hệ thống cấp phát.
2. Thu hồi token/consent theo cơ chế Authorization Server hỗ trợ.
3. Resource Server kiểm tra trạng thái token bằng introspection, denylist hoặc cơ chế policy phù hợp nếu cần thu hồi tức thời.
4. Hủy job, pod, runner hoặc workload instance không còn tin cậy.
5. Xoay khóa/secret và cập nhật các dịch vụ phụ thuộc.
6. Kiểm tra audit log để xác định API, scope và dữ liệu đã bị truy cập.

JWT access token tự chứa có thể tiếp tục được chấp nhận đến exp nếu Resource Server chỉ kiểm tra chữ ký và không có kiểm tra trạng thái bổ sung. Vì vậy, thời hạn ngắn và chiến lược revocation phải phù hợp với mục tiêu thời gian phản ứng của hệ thống.

## 12. Audit: ghi ai đã làm gì?

Audit trail cần phản ánh danh tính thật sự của actor và subject. Với app-only request, actor_type có thể là workload và subject_user_id phải rỗng/không áp dụng. Với delegated request, ghi cả người dùng được ủy quyền và client/service thực hiện.

Ví dụ hai bản ghi:

~~~json
{
  "event": "report.generated",
  "actor": {
    "type": "workload",
    "client_id": "report-generator"
  },
  "subject": null,
  "authorization": {
    "mode": "app_only",
    "scopes": ["reports.create"]
  }
}
~~~

~~~json
{
  "event": "report.viewed",
  "actor": {
    "type": "client",
    "client_id": "reporting-backend"
  },
  "subject": {
    "type": "user",
    "issuer": "https://identity.example.net",
    "sub": "user-784"
  },
  "authorization": {
    "mode": "delegated",
    "scopes": ["reports.read"]
  }
}
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của OAuth/OIDC. Không ghi access token, client secret hoặc thông tin xác thực đầy đủ vào audit. Dùng ID giao dịch và token identifier nếu cần liên kết sự kiện, đồng thời bảo vệ log khỏi sửa đổi và giới hạn quyền truy cập.

## 13. Những dấu hiệu nhận biết token bị diễn giải sai

Một số dấu hiệu cho thấy API hoặc hệ thống audit đang trộn lẫn workload với người dùng:

- Token Client Credentials được lưu vào cột user_id hoặc created_by_user_id.
- API chấp nhận X-User-Id do client gửi mà không có delegation proof.
- Mọi request từ một service account đều được ghi nhận là một nhân viên cụ thể.
- API suy ra quyền người dùng từ client_id, tên service hoặc scope ứng dụng.
- Client Credentials token được dùng để gọi UserInfo hoặc tạo phiên đăng nhập người dùng.
- API chấp nhận ID token làm bearer token cho endpoint nghiệp vụ.
- Một service có quyền đa tenant dùng quyền đó mà không kiểm tra tenant của caller.
- Audit chỉ ghi service hoặc chỉ ghi user mà không phân biệt actor và subject trong delegated flow.

Khi phát hiện, cần xác định grant type, issuer, audience, client identity, token profile và policy API trước khi sửa. Không nên giải quyết bằng cách đổi tên claim hoặc gán thêm một user ID giả.

## 14. Ví dụ tổng hợp

Một nền tảng có **nightly-reconciliation**, một workload chạy mỗi đêm để đối soát hóa đơn. Workload xác thực với Authorization Server bằng workload identity và nhận access token cho Billing API với scope invoices.read và invoices.reconcile. Không có nhân viên nào cần đăng nhập để tác vụ chạy.

Billing API xác minh chữ ký hoặc introspection, issuer, audience, thời hạn, client identity và scope. API kiểm tra workload có được phép chạy đối soát trên tenant được chỉ định hay không. Audit ghi nightly-reconciliation là actor và không gán một human user.

Ở một luồng khác, Alice đăng nhập vào giao diện quản trị và chọn xem hóa đơn của mình. Backend dùng token delegated được cấp theo flow người dùng hoặc token exchange được tin cậy. Billing API xác minh subject Alice và actor admin-portal-backend, rồi kiểm tra Alice có quyền xem hóa đơn cụ thể không. Nếu backend chỉ dùng Client Credentials, API không thể kết luận Alice là người đang yêu cầu.

Hai luồng có thể cùng gọi một API nhưng có ngữ cảnh authorization khác nhau. Resource Server phải duy trì sự khác biệt đó trong policy và audit.

## 15. Nguyên tắc cần ghi nhớ

1. Client Credentials xác thực client/workload và cấp quyền ứng dụng; nó không tự xác thực một người dùng.
2. Token M2M không mặc nhiên chứa human identity; sub phải được diễn giải theo profile token của issuer.
3. App permission và delegated permission có ngữ nghĩa khác nhau; scope không tự chứng minh một người dùng đã yêu cầu hành động.
4. Nếu cần hành động thay mặt người dùng, dùng flow delegation/token exchange được tin cậy và giữ rõ subject cùng actor.
5. API không được suy diễn user ID từ client ID, service name, scope hoặc header do caller tự khai.
6. Resource Server phải tự xác minh access token, audience, issuer, thời hạn, client/workload và scope.
7. Kiểm tra quyền trên tenant và tài nguyên cụ thể, kể cả khi token M2M hợp lệ.
8. Bảo vệ workload credential bằng identity federation, secret manager, key rotation và least privilege.
9. Quản lý vòng đời token, credential và workload khi hết hạn, decommission hoặc có sự cố.
10. Audit app-only như hành động của workload; audit delegated bằng cả subject người dùng và actor/client.

Trong tích hợp M2M, hãy xác định token đang đại diện cho workload hay một người dùng được ủy quyền trước khi áp dụng policy. Khi không có human subject, giữ trường người dùng ở trạng thái không áp dụng và ghi đúng workload actor. Khi có delegation, xác minh nguồn cấp quyền và giữ riêng subject với actor. Cách làm này tránh giả mạo danh tính, giảm confused deputy và giúp audit phản ánh đúng ai hoặc thành phần nào đã thực hiện hành động.
