# Chuyển đổi hệ cũ mà không làm rộng quyền hoặc lộ token

Nhiều tổ chức đã có hệ thống đăng nhập, API và tích hợp hoạt động ổn định trước khi áp dụng OAuth 2.0 hoặc OpenID Connect (OIDC). Hệ cũ có thể dùng session cookie riêng, API key, HTTP Basic, token tự tạo, SAML, hoặc cơ chế phân quyền dựa trên vai trò nội bộ. Khi chuyển sang OAuth/OIDC, rủi ro lớn thường xuất hiện ở bước kết nối hai mô hình: quyền cũ bị ánh xạ quá rộng, token được chuyển tiếp đến sai API, credential xuất hiện trong log, hoặc cơ chế cũ vẫn được chấp nhận vô thời hạn.

Mục tiêu chuyển đổi là đưa xác thực và ủy quyền về một mô hình có hợp đồng rõ ràng, đồng thời giữ nguyên hoặc thu hẹp quyền đã được phê duyệt. Không được xem việc đổi API key thành access token là tự động an toàn hơn; token mới phải có issuer, audience, scope, thời hạn và chủ thể đúng với mục đích. Trong giai đoạn chuyển tiếp, cần biết request nào dùng cơ chế mới, request nào còn phụ thuộc hệ cũ và cách thu hồi từng credential.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào lộ trình chuyển đổi hệ cũ mà không làm rộng quyền hoặc lộ token. Phạm vi bao gồm inventory, ánh xạ danh tính/quyền, gateway và adapter, token exchange khi phù hợp, chạy song song có kiểm soát, kiểm thử, rollback và ngừng cơ chế cũ. Các nguyên tắc áp dụng cho web, mobile, API, service-to-service và hệ thống tích hợp; không phụ thuộc Java, Spring hoặc Spring Security.

## Vì sao chuyển đổi hệ cũ dễ tạo thêm rủi ro?

Một hệ thống cũ có thể đã tích lũy nhiều quy tắc ngầm:

- Một API key dùng chung cho nhiều ứng dụng hoặc nhiều môi trường.
- Một session cookie đại diện cho cả người dùng và quyền truy cập vào nhiều hệ thống.
- Một token nội bộ không có audience hoặc không giới hạn scope.
- Một gateway xác thực request nhưng các API phía sau lại tin mọi header do gateway chuyển tiếp.
- Vai trò nội bộ như ADMIN được ánh xạ thẳng thành một scope rất rộng.
- Các job nền dùng credential của tài khoản quản trị thay vì danh tính workload riêng.
- Token hoặc API key được lưu trong file cấu hình, URL, log, script triển khai hoặc kho mã nguồn.

Khi thêm authorization server, các vấn đề cũ có thể bị khuếch đại. Ví dụ, nếu API key dùng chung có quyền đọc và ghi trên toàn bộ hệ thống, việc đổi key đó thành access token với scope admin không tạo ra least privilege. Nếu gateway đổi session cookie thành access token mà không xác định đúng người dùng và tài nguyên, token mới có thể đại diện cho quyền rộng hơn session ban đầu.

Chuyển đổi an toàn phải trả lời được bốn câu hỏi:

1. Ai hoặc workload nào đang gọi API?
2. Request được phép thực hiện hành động gì, trên resource nào?
3. Token được phát hành cho API nào và được xác minh ở đâu?
4. Khi credential bị lộ hoặc quyền bị thay đổi, có thể thu hồi và xác minh hiệu lực ở mọi thành phần không?

## Lập inventory trước khi thay đổi

Không bắt đầu bằng việc tạo token cho tất cả hệ thống. Trước tiên, lập inventory các client, API, credential, luồng xác thực và quy tắc phân quyền hiện có.

| Hạng mục | Cần thu thập | Rủi ro cần tìm |
|---|---|---|
| Client/ứng dụng | Chủ sở hữu, loại ứng dụng, môi trường, redirect/callback, luồng gọi API | Client không còn chủ sở hữu, secret dùng chung, redirect không kiểm soát |
| API/resource server | Resource identifier, endpoint, dữ liệu, hành động, người gọi | API không xác minh caller, audience dùng chung, quyền quá rộng |
| Credential | API key, password, session cookie, token tự tạo, certificate | Credential hard-code, không có hạn dùng, không thể thu hồi riêng |
| Danh tính | User ID, service account, tenant, nhóm và nguồn danh tính | ID trùng lặp, mapping sai tenant, tài khoản dùng chung |
| Quyền | Role, permission, ACL, policy theo đối tượng | Vai trò quá rộng, quyền kế thừa không rõ, quyền cũ không có chủ sở hữu |
| Token/session | Nơi lưu, nơi truyền, TTL, refresh, logout, cache | Token trong log/URL, session không hết hạn, cache giữ quyền cũ |
| Tích hợp | Gateway, message broker, batch job, webhook, hệ thống đối tác | Token bị forward sai audience, header giả mạo, secret nằm trong payload |
| Vận hành | Log, audit, rotation, incident response, rollback | Không biết credential nào bị ảnh hưởng, không thể tắt cơ chế cũ |

Mỗi credential cần có owner, mục đích, quyền, phạm vi sử dụng, nơi lưu, thời hạn, quy trình xoay vòng và cách thu hồi. Nếu không xác định được owner hoặc mục đích, không tự động chuyển credential đó sang mô hình mới; cần cô lập và điều tra trước.

## Xác định mô hình đích theo loại caller

Không phải mọi thành phần đều cần cùng một OAuth flow. Chọn client type theo cách thành phần hoạt động:

| Caller | Mô hình phù hợp thường gặp | Điểm cần bảo vệ |
|---|---|---|
| Web có backend/BFF | Authorization Code Flow; backend giữ token | Session cookie, CSRF, client authentication, refresh token server-side |
| SPA | Public client với Authorization Code + PKCE | Không có client secret, token exposure, XSS, refresh rotation hoặc sender constraint |
| Mobile/native app | Public client với Authorization Code + PKCE qua system browser | Redirect URI, deep link, secure storage, khóa thiết bị và token lifecycle |
| Service-to-service | Client Credentials hoặc cơ chế workload identity phù hợp | Danh tính workload riêng, private key/certificate, scope và audience hẹp |
| Batch job/scheduler | Workload identity hoặc confidential client | Credential không gắn với tài khoản người dùng, quyền chỉ đủ cho job |
| Đối tác bên ngoài | Client registration riêng và flow theo loại đối tác | Phân tách tenant/client, consent, redirect và thu hồi độc lập |

Không biến một service account dùng chung thành client đại diện cho mọi ứng dụng. Mỗi workload hoặc đối tác nên có danh tính và credential riêng để có thể giới hạn quyền, audit và thu hồi độc lập.

## Ánh xạ quyền cũ sang scope và policy mới

Ánh xạ quyền là phần dễ làm rộng quyền nhất. Role cũ thường là nhãn nghiệp vụ, còn scope thường mô tả quyền client được cấp đối với API/resource. Hai khái niệm không tương đương.

Ví dụ, hệ cũ có các role:

~~~text
CUSTOMER_VIEWER
CUSTOMER_SUPPORT
CUSTOMER_ADMIN
~~~

Không nên ánh xạ trực tiếp thành:

~~~text
scope=customers.admin
~~~

cho mọi người có role CUSTOMER_SUPPORT. Thay vào đó, phân rã quyền theo hành động và resource:

| Quyền cũ | Hành động thực tế | Scope/API permission có thể dùng |
|---|---|---|
| CUSTOMER_VIEWER | Đọc hồ sơ khách hàng thuộc phạm vi được phép | customers.read |
| CUSTOMER_SUPPORT | Đọc hồ sơ và cập nhật một số trường hỗ trợ | customers.read, customers.support.update |
| CUSTOMER_ADMIN | Quản trị người dùng trong tenant được giao | customers.admin trong resource/tenant được giới hạn |

Đây chỉ là ví dụ. Phải kiểm tra permission thực tế của hệ cũ trước khi ánh xạ. Nếu role cũ cho phép truy cập mọi tenant, không được mặc định giữ quyền đó trong token mới. Cần xác định tenant, resource ownership, điều kiện nghiệp vụ và quyền theo từng đối tượng ở resource server.

### Phân biệt scope, role và policy

- **Scope** mô tả quyền mà client được cấp để gọi resource/API trong một grant.
- **Role** thường mô tả nhóm trách nhiệm của người dùng hoặc workload trong một miền nghiệp vụ.
- **Permission/policy** quyết định hành động cụ thể có được phép trên resource cụ thể trong ngữ cảnh hiện tại hay không.

Resource server có thể dùng scope làm điều kiện đầu vào rồi kiểm tra tiếp subject, tenant, ownership, trạng thái tài nguyên và policy nghiệp vụ. Không đưa toàn bộ ACL lớn vào access token nếu dữ liệu thay đổi thường xuyên hoặc token có thể tồn tại lâu; claim trong token là snapshot tại thời điểm phát hành.

### Nguyên tắc không làm rộng quyền

1. Bắt đầu bằng quyền nhỏ nhất cần cho từng API và từng client.
2. Tách quyền đọc, tạo, cập nhật, xóa và quyền quản trị.
3. Giới hạn audience theo từng resource server, không dùng một audience tổng quát cho mọi API.
4. Giữ ràng buộc tenant và resource ownership ở phía server.
5. Không nâng quyền chỉ vì một request cũ từng được gateway chấp nhận.
6. Không chuyển role không rõ nghĩa thành scope rộng.
7. Quyền chưa xác định được phải bị từ chối hoặc đưa vào quy trình rà soát.
8. Ghi nhận các trường hợp bị từ chối trong giai đoạn shadow để phát hiện mapping thiếu, không tự động cấp quyền rộng để làm request chạy lại.

## Thiết kế adapter hoặc gateway trong giai đoạn chuyển tiếp

Hệ cũ có thể chưa hỗ trợ OAuth/OIDC. Một adapter hoặc gateway có thể giúp chuyển tiếp theo từng phần, nhưng đây là trust boundary nhạy cảm.

Luồng minh họa:

~~~mermaid
flowchart LR
    C[Client mới] -->|Access token| G[API gateway / adapter]
    G --> V[Xác minh issuer, audience, scope]
    V --> P[Policy theo subject, tenant, resource]
    P -->|Request được phép| A[Legacy adapter]
    A --> L[Legacy API]
    L --> A
    A --> G
    G --> C
~~~

Gateway phải xác minh token trước khi chuyển request. Adapter chỉ chuyển danh tính và quyền tối thiểu mà hệ cũ cần, thông qua một kênh nội bộ được bảo vệ. Không forward nguyên bearer token đến API cũ nếu API đó không được đăng ký làm audience và không có cơ chế xác minh token phù hợp.

Nếu hệ cũ chỉ hiểu một header như X-User hoặc X-Role, gateway phải xóa mọi header cùng tên do caller gửi vào rồi tự tạo giá trị đã xác minh. Kênh từ gateway đến adapter cần xác thực service-to-service, giới hạn mạng và chống giả mạo header. Nếu API cũ có thể được truy cập trực tiếp từ mạng bên ngoài gateway, attacker có thể bỏ qua lớp xác minh mới.

Adapter không được tự nâng quyền. Ví dụ, access token có customers.read thì adapter không được chuyển request thành tài khoản legacy admin chỉ vì hệ cũ chỉ hỗ trợ một credential quản trị. Nếu hệ cũ không thể biểu diễn quyền hẹp, cần thêm lớp kiểm soát ở adapter, tách credential hoặc giới hạn endpoint trước khi cho phép migration.

## Xử lý các credential cũ

### API key dùng chung

API key cũ thường không có subject, audience, scope hoặc thời hạn rõ ràng. Hãy tạo client identity riêng cho từng consumer, cấp quyền theo API/resource và đặt hạn dùng. Không đổi một API key dùng chung thành một refresh token dùng chung.

Nếu cần duy trì API key tạm thời:

- Lưu hash hoặc giá trị trong secret manager; không ghi vào source control.
- Gắn key với một consumer và tập endpoint cụ thể.
- Đặt thời hạn, quota và kế hoạch thay thế.
- Hỗ trợ hai key trong giai đoạn rotation có kiểm soát nếu cần.
- Ghi audit theo key ID, không ghi secret.
- Có thể vô hiệu hóa key riêng mà không ảnh hưởng consumer khác.

### Session cookie cũ

Session cookie đại diện cho phiên ứng dụng, không phải access token OAuth. Nếu cần chuyển session sang token, backend phải xác định session hợp lệ, subject, client, audience và quyền được phép. Không đưa session cookie cũ vào Authorization header hoặc gửi cookie đến resource server khác.

Một BFF có thể giữ session cũ ở phía server và gọi API mới bằng access token được cấp cho backend. Cần bảo vệ session cookie, chống CSRF, xoay session ID sau đăng nhập và hủy session server-side khi logout.

### HTTP Basic hoặc password trong tích hợp

HTTP Basic và mật khẩu dùng trực tiếp giữa các service thường tạo credential khó quản lý và dễ bị tái sử dụng. Chuyển sang workload identity hoặc client authentication phù hợp. Không đưa password cũ vào custom claim hoặc access token. Nếu cần bridge tạm thời, adapter giữ credential cũ trong secret manager và chỉ cho phép một tập request đã định nghĩa; credential cũ phải có thời hạn ngắn và kế hoạch loại bỏ.

### Token tự tạo hoặc token legacy

Không chấp nhận một JWT chỉ vì có thể parse được. Token legacy có thể dùng thuật toán, issuer, claim hoặc key management khác. Resource server cần phân biệt rõ issuer và token profile; không để cùng một endpoint tự động chấp nhận cả token mới và token cũ theo chế độ “thử lần lượt” không giới hạn.

Nếu cần hỗ trợ song song, định nghĩa trust configuration tách biệt cho từng loại token, với issuer, audience, thuật toán, khóa và thời hạn riêng. Có ngày kết thúc hỗ trợ và metric theo từng loại token.

## Token exchange và cầu nối giữa hai miền

OAuth 2.0 Token Exchange (RFC 8693) có thể được dùng khi một service cần đổi security token hiện tại lấy token mới dành cho một resource hoặc actor khác. Đây là cơ chế có thể hỗ trợ kiến trúc gateway/service trung gian, nhưng chỉ dùng khi authorization server hỗ trợ và trust relationship được thiết kế rõ.

Ví dụ, một backend nhận access token dành cho API gateway và cần token mới dành riêng cho Orders API. Thay vì forward token cũ sang API không nằm trong audience, backend có thể yêu cầu token exchange theo chính sách:

~~~text
subject_token = access token hiện tại
subject_token_type = access token type
requested_token_type = access token type
audience = Orders API
scope = orders.read
~~~

Authorization server phải xác minh subject token, client thực hiện exchange, actor nếu có, resource/audience và quyền được phép chuyển tiếp. Token mới chỉ được cấp trong phạm vi mà policy cho phép.

Token exchange không phải công cụ để biến credential không đáng tin cậy thành token đáng tin cậy. Không exchange một API key hoặc session ID tùy ý nếu không có cơ chế xác minh nguồn, chủ thể và quyền được định nghĩa. Không dùng exchange để mở rộng scope hoặc audience vượt quyền gốc. Cần tránh confused deputy: service trung gian không được dùng quyền rộng của chính nó để thực hiện yêu cầu vượt quyền của caller.

## Không forward token đến sai audience

Access token được phát hành cho một resource server hoặc tập resource cụ thể. Nếu token có audience là Legacy Gateway, không được tự động forward đến Billing API hoặc Customer API.

Các nguyên tắc:

- Mỗi resource server xác minh audience của chính nó.
- Gateway chỉ forward token khi API đích là audience hợp lệ và token profile cho phép.
- Nếu cần token khác cho API đích, dùng token exchange hoặc luồng cấp token được hỗ trợ.
- Không dùng một access token tổng quát cho toàn bộ microservice.
- Không gửi access token đến hệ thống legacy qua header tùy ý nếu hệ thống đó không xác minh được token.
- Không chuyển token qua message queue hoặc webhook payload nếu chưa có mô hình credential propagation rõ ràng.

Một service có thể nhận token của caller rồi gọi API khác bằng token riêng. Khi đó cần quyết định API đích nên thấy danh tính caller, workload hay cả hai; dùng actor/subject theo hợp đồng và giới hạn quyền. Không âm thầm thay caller bằng service admin.

## Ngăn token bị lộ trong quá trình chuyển đổi

Giai đoạn migration thường tạo thêm log, proxy, adapter và script. Mỗi thành phần mới đều có thể trở thành nơi rò rỉ token.

| Vị trí | Cách token có thể bị lộ | Biện pháp |
|---|---|---|
| URL/query string | Token bị lưu trong browser history, proxy log, referrer hoặc analytics | Chỉ truyền bearer token qua Authorization header hoặc cơ chế được profile quy định |
| Access log/reverse proxy | Header Authorization bị ghi nguyên văn | Redact Authorization, cookie, token và client assertion |
| Application log | Debug request/response hoặc exception in toàn bộ header | Dùng allowlist field log, che credential và review log format |
| Trace/APM | Header hoặc body được capture tự động | Tắt capture token, áp dụng attribute filtering và kiểm soát quyền truy cập trace |
| Message queue | Token được nhúng vào event payload và lưu lâu | Tránh gửi token; dùng workload identity hoặc credential propagation có kiểm soát |
| File cấu hình/CI | Secret nằm trong repository, artifact hoặc build log | Dùng secret manager, short-lived credential và secret scanning |
| Support dump/crash report | Bộ nhớ hoặc header xuất hiện trong dump | Hạn chế dump nhạy cảm, lọc dữ liệu và kiểm soát retention |
| Browser storage | XSS đọc token trong localStorage/IndexedDB | Ưu tiên BFF khi phù hợp; giảm token lifetime và bảo vệ XSS |

Không dùng access token như correlation ID. Nếu cần theo dõi request, tạo request ID ngẫu nhiên riêng và ghi ID đó vào log. Không ghi token thô để thuận tiện điều tra.

## Chiến lược migration từng giai đoạn

### Giai đoạn 1: khảo sát và phân loại

Thu thập inventory, xác định owner và lập bản đồ caller/API/credential/quyền. Phân loại dữ liệu và hành động theo mức nhạy cảm. Xác định hệ thống nào có thể chuyển trực tiếp, hệ thống nào cần adapter và hệ thống nào phải giữ nguyên tạm thời vì phụ thuộc đối tác.

### Giai đoạn 2: xác định mô hình đích

Chọn authorization server, issuer, client type, redirect URI, resource identifier, token profile, scope, audience, TTL, refresh policy và cơ chế thu hồi. Định nghĩa policy mapping từ role/ACL cũ sang quyền mới. Viết rõ các quyền không được phép chuyển tiếp.

### Giai đoạn 3: dựng nền tảng và kiểm thử cô lập

Đăng ký client riêng, cấu hình khóa và secret management, triển khai validator ở resource server, adapter/gateway nếu cần và audit. Kiểm thử token hợp lệ, sai issuer/audience, thiếu scope, token hết hạn, token bị thu hồi và request truy cập trực tiếp bỏ qua gateway.

### Giai đoạn 4: chạy song song có giới hạn

Chọn một nhóm consumer hoặc API ít rủi ro trước. Chỉ cho phép cơ chế cũ ở những client đã được phê duyệt. Đo tỷ lệ request theo cơ chế mới/cũ, quyền bị từ chối, token validation error và lỗi adapter. Không bật chế độ fallback từ OAuth sang legacy credential cho mọi lỗi; fallback rộng có thể tạo downgrade path.

### Giai đoạn 5: chuyển dần và thu hẹp quyền cũ

Di chuyển từng consumer/API, thu hẹp scope và credential legacy theo từng đợt. Sau mỗi đợt, xác minh request thành công, quyền thực tế, audit và khả năng rollback. Loại bỏ credential dùng chung trước khi mở rộng sang hệ thống nhạy cảm.

### Giai đoạn 6: tắt cơ chế cũ

Đặt thời hạn kết thúc, thông báo consumer, thu hồi API key/password/token cũ, đóng endpoint cũ và loại bỏ adapter không còn cần. Theo dõi request đến credential đã tắt để phát hiện consumer bị bỏ sót. Không để legacy authentication tồn tại như một đường truy cập dự phòng vĩnh viễn.

~~~mermaid
flowchart TD
    A[Inventory client, API, credential, quyền] --> B[Threat model và phân loại rủi ro]
    B --> C[Thiết kế issuer, client, audience, scope]
    C --> D[Triển khai validator và adapter]
    D --> E[Kiểm thử negative cases]
    E --> F[Chạy song song có giới hạn]
    F --> G{Metric và policy đạt?}
    G -- Chưa --> H[Điều chỉnh mapping hoặc rollback đợt]
    H --> F
    G -- Đạt --> I[Chuyển consumer tiếp theo]
    I --> J[Thu hẹp credential legacy]
    J --> K[Thu hồi và tắt đường cũ]
    K --> L[Giám sát sau migration]
~~~

## Chạy song song mà không tạo downgrade path

Trong giai đoạn dual-run, hệ thống có thể nhận request theo cả cơ chế cũ và mới. Cần phân biệt rõ:

- Client nào được phép dùng legacy credential.
- Endpoint nào còn chấp nhận cơ chế cũ.
- Credential nào đang hoạt động và ngày hết hạn.
- Policy nào được áp dụng cho mỗi loại request.
- Cách xử lý khi token mới không hợp lệ.

Không nên triển khai logic kiểu “nếu OAuth token lỗi thì thử API key cũ”. Attacker có thể cố tình làm token validation thất bại để ép hệ thống đi vào đường cũ. Nếu cần fallback vì khả năng tương thích, phải xác định caller/endpoint được phép trước khi nhận request, dùng credential riêng và audit riêng; không fallback dựa trên lỗi xác thực của token.

Một request không hợp lệ theo cơ chế mới phải bị từ chối. Client đã được chuyển đổi không được phép quay lại cơ chế cũ chỉ vì token hết hạn, thiếu scope hoặc issuer không khớp. Những lỗi đó cần được xử lý bằng cấp token đúng, sửa policy hoặc yêu cầu quyền phù hợp.

## Kiểm thử quyền và token trước khi cutover

Kiểm thử phải xác minh cả hành vi được phép và bị từ chối:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Token đúng issuer, audience, thời hạn và scope | Chỉ thực hiện hành động trong policy được cấp |
| Token có scope đúng nhưng subject thuộc tenant khác | Từ chối theo tenant/object policy |
| Token dành cho API A gửi đến API B | Từ chối do audience không khớp |
| Token hết hạn hoặc bị thu hồi | Từ chối theo cơ chế trạng thái/TTL đã thiết kế |
| Token thiếu scope | Từ chối 403 theo hợp đồng API |
| Token sai chữ ký/issuer | Từ chối 401 |
| Legacy API key đã hết hạn | Từ chối; không tự chuyển sang quyền khác |
| Caller giả mạo header X-User/X-Role | Gateway xóa header đầu vào và chỉ chuyển danh tính đã xác minh |
| Request gọi trực tiếp API sau gateway | API vẫn thực thi xác minh hoặc mạng chặn truy cập trực tiếp |
| OAuth token sai và client gửi kèm legacy key | Không fallback nếu caller không thuộc diện dual-run được phê duyệt |
| Token bị ghi vào log/trace | Kiểm thử phải chứng minh credential được redact |
| Thu hồi credential của một client | Client khác không bị ảnh hưởng nếu có identity riêng |

Nên dùng test account và dữ liệu tổng hợp. Không dùng token production hoặc thông tin cá nhân thật trong bộ test, fixture, screenshot và báo cáo lỗi.

## Rollback mà không mở rộng quyền

Rollback là đưa một đợt migration về trạng thái ổn định trước đó. Nó không có nghĩa khôi phục mọi credential cũ hoặc mở lại quyền admin dùng chung.

Trước cutover, xác định:

- Phiên bản adapter/gateway có thể quay lại.
- Client nào được phép tạm quay về legacy mode.
- Credential legacy nào còn hiệu lực và quyền của chúng.
- Điều kiện kích hoạt rollback và người phê duyệt.
- Thời hạn tối đa cho rollback và cách thu hồi sau đó.
- Cách xử lý token đã phát hành trong đợt migration.

Nếu rollback cần bật lại legacy credential, chỉ bật cho đúng client, endpoint và thời gian đã phê duyệt. Không tái sử dụng secret đã nghi bị lộ. Nếu có sự cố credential, tạo credential mới với quyền tối thiểu và thu hồi credential cũ.

Không rollback bằng cách tắt toàn bộ token validation hoặc chấp nhận mọi issuer/audience. Khi hệ thống mới lỗi, ưu tiên fail closed cho thao tác nhạy cảm; cung cấp quy trình khôi phục có kiểm soát.

## Ví dụ: chuyển API quản lý khách hàng

Một hệ thống CRM cũ có API key dùng chung cho ba ứng dụng: portal, công cụ hỗ trợ và batch export. API key cho phép đọc/ghi trên mọi khách hàng. Hệ thống mới cần OAuth/OIDC:

1. Inventory xác định ba consumer, các endpoint và hành động thực tế mỗi consumer cần.
2. Đăng ký ba client riêng. Portal dùng Authorization Code + PKCE hoặc BFF; công cụ hỗ trợ dùng mô hình web phù hợp; batch export dùng workload identity/client credentials.
3. Tạo resource audience cho Customer API và scope riêng như customers.read, customers.support.update, customers.export.
4. Resource server kiểm tra scope, subject, tenant và quyền trên từng khách hàng.
5. Adapter legacy chỉ chuyển request đã được policy cho phép. Nó không dùng API key quản trị chung để bỏ qua quyền của caller.
6. Chạy song song với một nhóm user/client thử nghiệm; log chỉ ghi client ID, scope, audience và request ID, không ghi token.
7. Khi metric ổn định, chuyển từng consumer và thu hồi key dùng chung.
8. Sau cutover, đóng endpoint legacy hoặc giới hạn mạng đến adapter trong thời gian dọn dẹp; theo dõi mọi request còn dùng key cũ.

Kết quả là mỗi consumer có danh tính và quyền riêng. Nếu batch export bị xâm phạm, có thể thu hồi credential của batch mà không cần tắt portal hoặc công cụ hỗ trợ.

## Những lỗi thường gặp

- Đổi API key dùng chung thành access token có scope admin mà không phân rã quyền.
- Ánh xạ role cũ trực tiếp thành scope rộng.
- Dùng một audience chung cho nhiều API.
- Forward bearer token đến API legacy không thể xác minh token.
- Để API phía sau gateway tin header X-User/X-Role do caller gửi.
- Dùng tài khoản admin legacy cho mọi adapter hoặc workload.
- Tự động fallback sang API key khi OAuth validation thất bại.
- Giữ cơ chế cũ hoạt động vô thời hạn sau khi cutover.
- Ghi token vào URL, access log, trace, analytics hoặc message payload.
- Chạy song song nhưng không đo request theo client/credential.
- Thu hồi API key dùng chung mà không biết consumer nào bị ảnh hưởng.
- Rollback bằng cách tắt token validation hoặc mở quyền rộng.
- Dùng token exchange để mở rộng quyền vượt quyền của subject ban đầu.
- Chỉ kiểm thử happy path mà không kiểm thử tenant, audience, scope và thu hồi.

## Checklist chuyển đổi

- [ ] Lập inventory client, API, credential, owner, quyền và nơi lưu trữ.
- [ ] Phân loại dữ liệu, hành động và mức độ rủi ro của từng API.
- [ ] Chọn OAuth/OIDC flow phù hợp với browser, native app, workload và đối tác.
- [ ] Đăng ký client riêng; không dùng client secret chung trong public client.
- [ ] Xác định issuer, audience/resource, scope, TTL, refresh và revocation policy.
- [ ] Ánh xạ quyền cũ theo hành động/resource/tenant; không ánh xạ role rộng một-một thành scope admin.
- [ ] Giữ authorization nghiệp vụ và ownership check ở resource server.
- [ ] Dùng gateway/adapter như trust boundary được bảo vệ; xóa header caller tự gửi.
- [ ] Không forward token đến sai audience; dùng token exchange chỉ khi policy và provider hỗ trợ.
- [ ] Redact token khỏi log, trace, URL, analytics, backup và message payload.
- [ ] Chạy dual-run theo danh sách client/endpoint được phê duyệt, không fallback theo lỗi xác thực.
- [ ] Kiểm thử negative cases, thu hồi, tenant isolation và truy cập trực tiếp.
- [ ] Đặt metric và ngưỡng cutover/rollback rõ ràng.
- [ ] Thu hồi credential cũ và đóng đường truy cập legacy đúng thời hạn.
- [ ] Có audit, owner và quy trình ứng cứu cho từng client/credential mới.

## Tự kiểm tra

1. Vì sao inventory credential và quyền phải thực hiện trước khi tạo token mới?
2. Scope, role và policy khác nhau như thế nào khi ánh xạ từ hệ thống cũ?
3. Vì sao không nên forward access token đến API có audience khác?
4. Adapter/gateway cần làm gì để ngăn caller giả mạo header danh tính?
5. Token exchange theo RFC 8693 có thể hỗ trợ migration trong trường hợp nào và giới hạn ra sao?
6. Vì sao fallback từ OAuth sang API key khi token validation thất bại tạo downgrade path?
7. Làm thế nào để chạy song song mà không vô tình cấp quyền rộng hơn?
8. Khi rollback, vì sao không được tắt token validation hoặc khôi phục secret dùng chung đã nghi bị lộ?
9. Cần kiểm thử những trường hợp nào trước khi thu hồi credential legacy?
10. Vì sao mỗi client/workload nên có credential riêng để thu hồi độc lập?

Người học nắm vững bài này khi có thể lập inventory hệ cũ, thiết kế mapping least privilege, chọn adapter/token exchange đúng chỗ, tổ chức dual-run có giới hạn và hoàn tất cutover/rollback mà không tạo đường truy cập yếu hơn hoặc làm lộ token.
