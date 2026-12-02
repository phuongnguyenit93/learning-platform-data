# Thu hồi phiên, vô hiệu hóa client và xoay vật liệu bí mật

Khi một tài khoản, token hoặc credential bị lộ, mục tiêu đầu tiên là chặn khả năng tiếp tục truy cập và ngăn tạo thêm quyền truy cập mới. Trong Keycloak, thu hồi phiên, vô hiệu hóa client và thay vật liệu bí mật tác động đến những phần khác nhau của hệ thống. Chỉ làm một thao tác rồi thấy Console báo thành công chưa đủ để kết luận sự cố đã được ngăn chặn.

Trong chương **Ứng phó sự cố** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này trình bày cách chọn biện pháp theo loại vật liệu bị lộ, thực hiện đúng phạm vi và kiểm chứng kết quả ở cả Keycloak lẫn bên tiêu thụ token. Nội dung áp dụng cho hệ thống IAM chung, gồm OIDC, SAML, service account và identity broker, không phụ thuộc ngôn ngữ hoặc framework.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt kết thúc phiên, chặn cấp token mới và ngăn sử dụng token đã phát hành.
- Chọn phạm vi xử lý theo một session, user, client hoặc realm.
- Kiểm kê và thu hồi cả đường online lẫn offline có liên quan.
- Xoay client secret mà không bỏ sót secret cũ còn được chấp nhận.
- Phân biệt lộ token với lộ private key ký token và chọn cách kết thúc tin cậy phù hợp.
- Xác nhận đường truy cập bị lạm dụng đã bị chặn trước khi mở lại dịch vụ.

Các ví dụ API và cấu hình tham chiếu Keycloak 26.8.1. Cần đối chiếu phiên bản, feature và các thành phần tích hợp đang sử dụng trước khi đưa vào runbook.

## 2. Ba lớp cần được kiểm soát

```mermaid
flowchart LR
    A[Credential hoặc vật liệu bí mật] --> B[Xác thực và cấp token mới]
    B --> C[Phiên và quyền refresh]
    B --> D[Access token đã cấp]
    C --> D
    D --> E[Gateway, API hoặc phiên ứng dụng]
```

Trong một sự cố, phải trả lời ba câu hỏi độc lập:

| Lớp | Câu hỏi | Ví dụ biện pháp |
| --- | --- | --- |
| Nguồn tạo truy cập | Kẻ tấn công còn xác thực hoặc nhận token mới được không? | Khóa tài khoản, disable client, thay credential bị lộ |
| Phiên và grant | Còn quyền dùng phiên, refresh hoặc offline access không? | Kết thúc phiên, thu hồi grant hoặc offline session liên quan |
| Bên nhận | Token hoặc phiên ứng dụng đã có còn truy cập được tài nguyên không? | Áp dụng kiểm soát thu hồi mà API hỗ trợ, kết thúc phiên ứng dụng, chặn phạm vi liên quan |

Ví dụ, đổi client secret có thể ngăn dùng secret cũ để xin token mới, nhưng một access token đã cấp bằng secret đó vẫn có thể được API xác minh cục bộ chấp nhận đến khi hết hạn. Kết thúc phiên cũng không tự thông báo cho mọi API trên thế giới rằng một JWT không còn được dùng.

Runbook phải ghi hiệu lực mong đợi và độ trễ của từng lớp. Không dùng cùng từ “revoke” cho mọi thao tác rồi bỏ qua khác biệt này.

## 3. Phân loại vật liệu bị lộ trước khi chọn biện pháp

| Vật liệu hoặc đối tượng bị ảnh hưởng | Rủi ro chính | Nhóm xử lý cần xem xét |
| --- | --- | --- |
| Access token | Dùng quyền trong thời gian token còn được bên nhận chấp nhận | Chặn token/phạm vi tại bên nhận, đánh giá nguồn làm lộ và khả năng cấp lại |
| Refresh hoặc offline token | Tiếp tục nhận access token mới | Thu hồi phiên/grant liên quan, xử lý access token đã cấp |
| Password, yếu tố xác thực hoặc recovery credential của user | Đăng nhập lại và tạo phiên mới | Cô lập tài khoản, thay yếu tố bị lộ, xử lý phiên và đường khôi phục |
| Client secret của confidential client | Giả mạo client trong các luồng được cho phép | Disable client khi cần, thay secret, loại secret cũ, rà soát token đã cấp |
| Private key dùng cho client authentication | Tạo assertion xác thực client | Thay khóa và trust của đúng client, kiểm chứng khóa cũ bị loại |
| Private key ký realm | Giả mạo token/thông điệp trong phạm vi tin cậy của khóa | Thay khóa khẩn cấp, chấm dứt tin khóa cũ ở các bên xác minh, đánh giá phạm vi realm |
| Credential database, IdP, email hoặc hạ tầng | Truy cập thành phần phụ thuộc hoặc tiếp tục lấy bí mật mới | Xoay tại hệ thống có thẩm quyền và cập nhật mọi bên sử dụng |

Public key và certificate công khai không phải secret. Ngược lại, một private key dùng để ký token có phạm vi ảnh hưởng khác hẳn một bearer token đơn lẻ. Không xoay khóa ký toàn realm chỉ vì phát hiện một access token bị ghi vào log nếu chưa có bằng chứng hoặc lý do phù hợp về việc khóa bị lộ.

Với public client như ứng dụng trình duyệt, một chuỗi đặt trong mã frontend không thể được xem là client secret được giữ bí mật. Khi frontend hoặc thiết bị bị xâm nhập, cần xử lý mã triển khai, token, phiên và nguồn lấy lại token; tạo thêm một secret rồi đưa vào frontend không giải quyết nguyên nhân.

## 4. Xác định phạm vi và ghi mốc containment

Trong giai đoạn đầu, xác định tối thiểu:

- Realm, user ID, session ID hoặc client liên quan.
- Credential/token loại gì, thời điểm nghi bị lộ và quyền có thể sử dụng.
- Client phát hành token, audience và API/SP hoặc ứng dụng bị tác động.
- Có online session, offline access, service account hoặc token exchange liên quan không?
- Có một hay nhiều workload dùng chung credential không?
- Kênh quản trị sự cố có độc lập với client hoặc tài khoản sắp bị vô hiệu hóa không?

Giữ bằng chứng cần thiết như timestamp, định danh phiên, `kid`, client ID, sự kiện quản trị và request ID. Không đưa secret mới, private key hoặc bearer token còn hiệu lực vào biên bản chung.

Khi đang có lạm dụng, việc thu thập thông tin cần hỗ trợ containment, không trì hoãn hành động chặn đã đủ căn cứ chỉ để có một hồ sơ hoàn hảo. Ghi mốc từng thao tác để sau đó đối chiếu xem token hoặc request xuất hiện trước hay sau khi biện pháp có hiệu lực.

Phạm vi hẹp thường giúp giảm tác động, nhưng phải đủ để chặn đường tấn công. Nếu credential bị dùng chung bởi nhiều client hoặc nhiều môi trường, chỉ xử lý một client có thể không đủ. Ngược lại, logout toàn realm tạo ảnh hưởng rộng nếu sự cố chỉ giới hạn ở một tài khoản.

## 5. Thu hồi phiên: chọn đúng đối tượng và kiểm tra lại

### 5.1. Một session, một user và toàn realm

Keycloak có công cụ Console và Admin REST API để xử lý phiên. Một số endpoint cần đối chiếu trong runbook:

| Mục tiêu | Endpoint minh họa |
| --- | --- |
| Đọc phiên của user | `GET /admin/realms/{realm}/users/{user-id}/sessions` |
| Kết thúc một session | `DELETE /admin/realms/{realm}/sessions/{session}` |
| Logout các phiên của user qua thao tác quản trị | `POST /admin/realms/{realm}/users/{user-id}/logout` |
| Logout toàn realm | `POST /admin/realms/{realm}/logout-all` |

Các giá trị trong `{...}` là định danh phải được lấy và xác nhận ở đúng realm. Không dùng username thay cho user ID hoặc xóa một session chỉ vì nó có thông tin hiển thị gần giống với session cần xử lý.

Sau thao tác, đọc lại trạng thái phiên và thử đường refresh/SSO tương ứng bằng công cụ được kiểm soát. Với tác động toàn realm, xem cả kết quả gửi thông báo tới các client và hành vi thực tế tại các ứng dụng. Tài liệu phiên bản nêu giới hạn của việc sign out đối với access token đã cấp; xem [quản lý phiên và revocation](https://www.keycloak.org/docs/26.8.1/server_admin/#_user_session_management).

### 5.2. Không bỏ qua offline access

Offline access được thiết kế để hoạt động ngoài vòng đời phiên trình duyệt thông thường. Không suy ra rằng người dùng đã logout ở trình duyệt thì mọi offline token cũng mất hiệu lực.

Kiểm kê offline sessions/grants của đúng user và client. Admin API có endpoint đọc:

```http
GET /admin/realms/{realm}/users/{user-id}/offline-sessions/{clientUuid}
```

Endpoint xóa một session có tham số `isOffline`; với phiên bản hỗ trợ, phải chỉ định đúng loại session khi xử lý offline session. Console cũng có đường quản lý consent/offline access tương ứng. Hãy đối chiếu tác dụng của đúng thao tác quản trị trong bản sử dụng và kiểm chứng việc dùng offline token cũ để refresh đã bị chặn.

Không khẳng định mọi đường logout có cùng hiệu lực lên offline tokens. Phiên bản, thao tác cụ thể và revocation policy có thể tạo khác biệt. Mục tiêu là chứng minh offline grant trong phạm vi sự cố đã không còn dùng được, không chỉ làm danh sách online session trống.

### 5.3. Khi thu hồi token qua endpoint OAuth

Keycloak cung cấp revocation endpoint trong nhóm endpoint OIDC. Khi ứng dụng dùng endpoint này, phải tuân theo xác thực client và những token type được phiên bản hỗ trợ; xem [các endpoint OIDC](https://www.keycloak.org/securing-apps/oidc-layers).

Theo RFC 7009, response thành công không nhất thiết phân biệt token hợp lệ đã bị thu hồi với một token không hợp lệ được gửi tới. Vì vậy, HTTP 200 không phải bằng chứng duy nhất rằng bạn đã nhắm đúng token hoặc chặn được truy cập. Cần kiểm tra refresh và bên nhận tài nguyên; xem [OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2).

## 6. Chặn khả năng sử dụng access token đã phát hành

### 6.1. Hiểu bộ xác minh của từng bên nhận

| Cách bên nhận hoạt động | Điều cần kiểm chứng khi ứng phó |
| --- | --- |
| Xác minh JWT cục bộ | Có kiểm tra trạng thái thu hồi ngoài chữ ký/thời hạn không? |
| Dùng introspection hoặc kiểm tra trạng thái backend | Dữ liệu thu hồi được phản ánh sau bao lâu, có cache không? |
| Gateway áp dụng policy tập trung | Tất cả đường vào tài nguyên có đi qua gateway đó không? |
| Ứng dụng giữ phiên riêng | Có kết thúc hoặc đánh dấu phiên ứng dụng không còn hiệu lực không? |
| SAML SP giữ session | Logout/thao tác kết thúc phiên thực sự được SP hỗ trợ và xử lý thế nào? |

Với API chỉ kiểm tra JWT cục bộ, một access token đúng chữ ký và còn hạn có thể tiếp tục được chấp nhận dù session ở Keycloak đã kết thúc. Nếu phải chặn trước thời điểm hết hạn, cần cơ chế mà chính đường truy cập hỗ trợ: deny policy theo đối tượng phù hợp, trạng thái thu hồi được tra cứu, hoặc chặn tài nguyên/nguồn truy cập trong phạm vi sự cố.

Không tự giả định claim `sid`, `jti` hoặc một mốc thời gian sẽ được API đọc. Chính sách thu hồi phải được triển khai, phân phối và kiểm thử ở bên thực thi. Nếu không có cơ chế chặn sớm, ghi rõ cửa sổ tồn tại còn lại của token và biện pháp bù phù hợp với mức nghiêm trọng.

### 6.2. Not-before và push revocation có giới hạn tích hợp

Keycloak có revocation policy theo mốc thời gian cho các phạm vi được hỗ trợ. Nhưng một API chỉ đọc JWT bằng thư viện chung không tự biết mốc not-before được lưu trong Keycloak.

Tương tự, thao tác Push chỉ có hiệu lực với tích hợp hiểu và xử lý cơ chế đó. Không lấy response thành công từ Console làm bằng chứng mọi API OIDC/SAML đã nhận và áp dụng một lệnh thu hồi.

Đo hiệu lực từ góc nhìn truy cập:

```text
T0: phát hiện sự cố
T1: chặn nguồn nhận token mới
T2: phiên/grant liên quan đã được xử lý
T3: token cũ không còn truy cập được API trong phạm vi yêu cầu
```

Containment chưa hoàn tất nếu đã đạt T1/T2 nhưng API quan trọng vẫn chấp nhận token bị lộ ngoài cửa sổ rủi ro được chấp nhận.

## 7. Vô hiệu hóa client đúng mục đích

### 7.1. Disable khác delete

Khi một confidential client hoặc workload bị xâm nhập, có thể cần tạm disable client để ngăn tiếp tục dùng các luồng của nó trong lúc sửa. Giữ cấu hình và bằng chứng để điều tra; xóa client không phải cách thay thế mặc định cho containment.

Ví dụ cấu trúc cập nhật một client trong môi trường đã chọn:

```http
PUT /admin/realms/{realm}/clients/{client-uuid}
Authorization: Bearer <incident-admin-token>
Content-Type: application/json

{"enabled": false}
```

Đây là thao tác thay đổi cấu hình, cần dùng với đúng quyền và định danh đã xác nhận trong phạm vi sự cố. `client-uuid` ở đường dẫn là ID nội bộ, không phải chuỗi Client ID hiển thị. Dùng [Admin REST API đúng phiên bản](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_clients) để xác nhận schema và tác dụng.

Đọc lại client sau cập nhật và thử các luồng liên quan: authorization, client credentials, refresh hoặc exchange theo khả năng của client. Không dừng ở HTTP 204 của thao tác quản trị.

### 7.2. Disable client không thay thế thu hồi tại API

Phân biệt client nhận token với resource server được biểu diễn bằng một client khác:

```text
portal-web nhận access token để gọi orders-api.
```

Disable `portal-web` không tự làm mọi API quên token cũ đã cấp cho nó. Disable client biểu diễn `orders-api` cũng không tự tắt tiến trình API hoặc mọi đường mạng vào API đó.

Nếu token đã lan sang nhiều hệ thống, phối hợp chặn tại những bên nhận có liên quan. Nếu một ứng dụng dùng SSO qua nhiều client, đánh giá các đường khác vẫn có thể tạo truy cập mới cho cùng danh tính.

Trong mô hình nhiều tenant, một client dùng chung có thể phục vụ nhiều tổ chức. Ghi rõ tác động khi disable và chọn phạm vi containment đủ mạnh mà không nhầm tenant nghiệp vụ với ranh giới client.

## 8. Xoay client secret trong tình huống bị lộ

### 8.1. Loại bỏ nguồn tiếp tục lấy secret

Trước khi mở lại client với secret mới, xác định nơi secret bị lấy: repository, CI log, artifact, file cấu hình, secret store hoặc máy chạy ứng dụng. Nếu workload vẫn bị kiểm soát, nó có thể đọc cả secret mới.

Triển khai credential mới qua kênh phân phối bí mật phù hợp, cập nhật các workload và kiểm tra quyền đọc. Ghi phiên bản secret hoặc định danh thay đổi vào hồ sơ, không ghi giá trị secret.

### 8.2. Chú ý cửa sổ hai secret

Keycloak hỗ trợ chính sách client secret rotation có thể cho hai secret cùng được chấp nhận trong một khoảng chuyển tiếp. Rotation được kích hoạt qua thao tác cập nhật/regenerate theo cấu hình, không phải chỉ đợi một lịch nền tự chạy. Xem [Client Secret Rotation](https://www.keycloak.org/docs/26.8.1/server_admin/#_client_secret_rotation).

Trong triển khai bình thường, khoảng chồng lấp giúp chuyển workload mà giảm gián đoạn. Trong sự cố lộ secret, chính khoảng này có thể tiếp tục cho kẻ tấn công xác thực bằng secret cũ.

Runbook cần xác định:

1. Tạo secret mới cho đúng client.
2. Cập nhật workload đã được xử lý và xác nhận secret mới hoạt động.
3. Vô hiệu hóa secret cũ, kể cả rotated/secondary secret nếu nó vẫn tồn tại.
4. Kiểm thử riêng secret cũ và mới từ một môi trường kiểm soát.
5. Xử lý token/phiên đã được tạo trước containment.

Trong ứng phó khẩn cấp, có thể cần loại secret cũ ngay và chấp nhận gián đoạn trong khi cập nhật workload. Thứ tự cụ thể phụ thuộc mức lạm dụng và kiến trúc; điều bắt buộc là không để secret đã xác định bị lộ còn dùng được ngoài quyết định containment.

Nếu client đang disable, phép thử secret mới thành công phải chờ giai đoạn bật lại có kiểm soát. Khi client còn tắt, cả secret cũ và mới đều bị từ chối chưa chứng minh riêng secret cũ đã bị loại khỏi cấu hình xác thực.

### 8.3. Các thao tác API cần phân biệt

| Thao tác | Endpoint |
| --- | --- |
| Tạo secret mới | `POST /admin/realms/{realm}/clients/{client-uuid}/client-secret` |
| Vô hiệu hóa rotated secret | `DELETE /admin/realms/{realm}/clients/{client-uuid}/client-secret/rotated` |

Endpoint tạo secret trả về dữ liệu nhạy cảm. Không bật log response hoặc để công cụ triển khai in nguyên giá trị vào lịch sử công việc. Nếu phải kiểm thử secret cũ còn bị chấp nhận không, thực hiện trong kênh hạn chế và không lưu credential trong câu lệnh lịch sử hay báo cáo.

Đổi client secret không xoay khóa ký realm. Token Keycloak đã cấp được ký bởi vật liệu ký của realm theo cấu hình, không bởi chính client secret vừa thay.

## 9. Những loại vật liệu khác cần quy trình riêng

### 9.1. Credential người dùng và danh tính liên kết

Với tài khoản bị chiếm, đánh giá password, MFA, passkey, recovery codes, email khôi phục và liên kết IdP. Reset password không tự chứng minh mọi phiên/token đã bị loại hoặc yếu tố khôi phục còn an toàn.

Nếu credential thuộc LDAP hoặc IdP bên ngoài, thay nó tại nguồn có thẩm quyền. Logout tại Keycloak không tự bảo đảm phiên upstream đã kết thúc; người dùng hoặc kẻ tấn công có thể quay lại qua broker nếu nguồn đó vẫn chấp nhận danh tính.

Không xóa liên kết broker chỉ để người dùng buộc nhập mật khẩu mới khi chưa có kế hoạch khôi phục và xác minh sở hữu. Có thể đó là phương thức đăng nhập duy nhất của tài khoản hợp lệ.

### 9.2. Khóa xác thực client

Nếu client dùng signed assertion hoặc một cơ chế xác thực bằng khóa, regenerate client secret không chặn được private key đó. Cần tạo cặp khóa mới, cập nhật nguồn public key/trust mà Keycloak sử dụng và ngừng chấp nhận khóa cũ theo cơ chế của client.

Kiểm tra cache khóa và khả năng xác thực bằng assertion ký với khóa cũ. Đổi một file JWKS ở nơi nguồn chưa chứng minh mọi bên xác minh đã nạp lại.

### 9.3. Khóa ký realm bị lộ

Đây là sự cố ở ranh giới tin cậy của token/thông điệp, có thể vượt xa một user hoặc client. Kẻ có private key có thể tạo nội dung giả; không thể chỉ dựa vào `sub`, `iat` hoặc `jti` trong token đó để tin rằng chúng phản ánh dữ liệu do Keycloak phát hành hợp lệ.

Tạo khóa mới trong môi trường tin cậy và chấm dứt sử dụng/tin cậy khóa bị lộ theo quy trình khẩn cấp. Không giữ khóa bị lộ ở trạng thái passive chỉ vì đó là bước quen thuộc của rotation định kỳ. Tham chiếu [Compromised keys](https://www.keycloak.org/docs/26.8.1/server_admin/#_compromised_keys).

Đồng thời xử lý phía bên nhận: API có cache public key cũ, SP ghim certificate và những tích hợp khác. Gỡ khóa khỏi JWKS không tự xóa public key đã cache. Not-before đơn thuần cũng không giải quyết đầy đủ khả năng giả mạo nội dung bằng private key còn được tin.

Phải kiểm chứng token ký bằng khóa bị lộ bị từ chối ở các đường quan trọng, khóa mới hoạt động và credential/phiên liên quan được xử lý theo phạm vi sự cố. Đây là quy trình khác với rotation êm thuận để token cũ tiếp tục sống trong giai đoạn chuyển tiếp.

## 10. Phối hợp với ứng dụng và hạ tầng

Một containment plan đầy đủ cần chỉ ra ai thực hiện từng kiểm soát, không chỉ liệt kê thao tác trong Keycloak:

| Bên thực thi | Công việc có thể cần |
| --- | --- |
| Keycloak | Phiên, grant, client, credential và cấu hình trust |
| Gateway/API | Chặn truy cập đã cấp, kiểm tra trạng thái, policy và cache |
| Ứng dụng web/SP | Kết thúc phiên riêng và xử lý đăng nhập lại |
| IdP/LDAP | Credential và phiên thuộc nguồn ngoài |
| Secret store/CI/workload | Phân phối bí mật mới và loại đường làm lộ |
| Hạ tầng mạng | Hạn chế đường lạm dụng trong phạm vi cần thiết |

Thông báo logout gửi được chưa chứng minh ứng dụng đã xóa phiên. Cần kiểm tra việc dùng cookie hoặc phiên ứng dụng cũ để truy cập lại. Với SAML và các cơ chế logout khác nhau, kiểm thử đúng khả năng của SP đang dùng.

Trong cluster hoặc nhiều vùng, quan sát mọi đường routing quan trọng. Một node đã nhận thay đổi nhưng gateway ở vùng khác vẫn dùng cache policy cũ có thể làm containment không đồng đều.

Nếu có thao tác restore dữ liệu trong quá trình phục hồi, đối soát để không đưa lại secret, khóa ký, quyền hoặc phiên đã bị loại vì sự cố. Backup sạch về tính toàn vẹn chưa chắc sạch về trạng thái an toàn hiện tại.

## 11. Ca ứng phó: client secret của dịch vụ xuất báo cáo bị lộ

Giả sử `report-exporter` dùng client credentials, secret xuất hiện trong artifact công khai và đã có dấu hiệu gọi API ngoài dự kiến. Kịch bản xử lý có thể gồm:

1. Ghi realm, client UUID, service account, API audience và mốc lộ; giữ bằng chứng đủ điều tra.
2. Disable đúng client để chặn tiếp tục dùng các luồng của nó trong lúc khắc phục.
3. Hạn chế truy cập tại API/gateway đối với phạm vi bị lạm dụng bằng cơ chế được hệ thống hỗ trợ.
4. Kiểm kê token, grant và offline access nếu cấu hình có cho phép; xử lý các trạng thái liên quan.
5. Loại artifact/cấu hình làm lộ và xử lý workload trước khi cấp bí mật mới.
6. Tạo secret mới, phân phối tới workload tin cậy và vô hiệu hóa secret cũ/rotated secret.
7. Khi nguồn lộ đã được xử lý và credential cũ đã được loại, bật lại client dưới giới hạn truy cập thử đã thiết kế; xác nhận secret cũ bị từ chối, secret mới hoạt động và token cũ vẫn bị chặn tại API.
8. Chỉ gỡ dần các giới hạn containment sau khi đạt tiêu chí, rồi theo dõi hành vi cấp token và sử dụng API.

Nếu chỉ tạo secret mới nhưng bỏ qua secondary secret còn hiệu lực, kẻ tấn công có thể tiếp tục xin token. Nếu chỉ disable client mà bỏ qua access token đã cấp, API xác minh cục bộ có thể tiếp tục nhận truy cập. Kịch bản cần kiểm chứng cả hai phía.

## 12. Ma trận kiểm chứng trước khi kết thúc containment

| Phép kiểm tra | Kết quả cần đạt |
| --- | --- |
| Credential cũ | Không còn xác thực được ở các đường liên quan |
| Client bị disable | Các luồng nằm trong phạm vi không còn cấp token thành công |
| Refresh token cũ | Không còn nhận access token theo quyết định thu hồi |
| Offline token trong phạm vi | Không còn dùng được hoặc được xử lý theo chính sách cụ thể đã xác nhận |
| Access token bị lộ | Bị từ chối tại API quan trọng trong thời hạn containment yêu cầu |
| Phiên ứng dụng cũ | Không còn truy cập được ngoài quyết định ứng phó |
| Secret/key mới | Chỉ workload hoặc danh tính hợp lệ dùng được |
| Khóa ký bị lộ nếu có | Không còn được bên xác minh tin cậy |
| User/client không liên quan | Không bị ảnh hưởng ngoài phạm vi đã đánh giá |
| Các vùng/node/route | Kết quả containment nhất quán theo kiến trúc |

Nếu một phép kiểm tra không thể thực hiện, ghi giới hạn đó cùng biện pháp bù và thời điểm đánh giá lại. Không đổi trạng thái sự cố thành “đã thu hồi toàn bộ” chỉ vì thao tác quản trị trả về 2xx.

## 13. Phục hồi có kiểm soát và hồ sơ sau hành động

Chỉ mở lại đường truy cập sau khi nguồn tiếp tục xâm nhập đã được xử lý, bí mật mới được phân phối đúng và đường cũ đã bị chặn. Việc khôi phục một ứng dụng không bao gồm việc chấp nhận lại credential đã xác định bị lộ để giảm lỗi tạm thời.

Hồ sơ nên ghi:

```text
Sự cố và phạm vi: realm / user / client / session / API
Vật liệu bị ảnh hưởng: loại và định danh, không ghi giá trị bí mật
Mốc phát hiện và các mốc containment
Thao tác: ai thực hiện, mục tiêu nào, kết quả và request/event liên quan
Kiểm chứng: cấp token mới / refresh / offline / truy cập API / phiên ứng dụng
Vật liệu mới: phiên bản hoặc định danh đã triển khai
Điều kiện mở lại và giới hạn còn tồn tại
```

Sau phục hồi, rà soát vì sao vật liệu bị lộ, quyền của danh tính liên quan có rộng hơn nhu cầu không và cách giảm cửa sổ lạm dụng cho lần sau. Các cải tiến có thể là quyền client hẹp hơn, quản lý bí mật tốt hơn, vòng đời token phù hợp và cơ chế thu hồi tại API được kiểm thử sẵn.

Một quy trình ứng phó hoàn chỉnh phải chặn được nguồn tạo truy cập, xử lý phiên/grant liên quan và chứng minh bên nhận không còn chấp nhận đường truy cập bị lạm dụng. Thu hồi, disable và rotation chỉ có ý nghĩa khi hiệu lực của chúng được xác nhận trên toàn đường đi thực tế.
