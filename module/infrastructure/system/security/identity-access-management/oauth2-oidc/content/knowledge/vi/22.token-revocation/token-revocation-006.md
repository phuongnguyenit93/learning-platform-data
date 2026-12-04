# Thu hồi theo phiên, grant hoặc token family

Trong OAuth 2.0 và OpenID Connect (OIDC), đăng xuất và thu hồi quyền có thể diễn ra ở nhiều phạm vi. Một access token có thể bị thu hồi riêng; toàn bộ authorization grant của một client có thể bị vô hiệu hóa; một token family có thể bị chấm dứt khi phát hiện refresh token bị dùng lại; hoặc phiên đăng nhập của người dùng tại ứng dụng/OpenID Provider có thể được kết thúc. Các phạm vi này liên quan nhưng không đồng nhất.

**Token** là credential được dùng để truy cập hoặc tiếp tục phiên cấp quyền. **Grant** là sự cho phép mà authorization server đã cấp cho client trong một ngữ cảnh người dùng/client/resource/scope. **Token family** là nhóm refresh token có quan hệ kế thừa qua quá trình rotation. **Session** là trạng thái đăng nhập tương tác của người dùng tại ứng dụng hoặc OpenID Provider. Chọn đúng phạm vi thu hồi giúp chặn credential bị lộ mà không vô tình làm gián đoạn các ứng dụng hoặc phiên khác.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào quản trị vòng đời quyền truy cập, từ một token đơn lẻ đến grant, token family và phiên. Các nguyên tắc áp dụng cho web, mobile, CLI, workload và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## Bốn phạm vi cần phân biệt

Một hệ thống có thể lưu nhiều access token và refresh token cho cùng một người dùng, client hoặc resource. Trước khi thu hồi, cần xác định credential nào bị ảnh hưởng và mối quan hệ giữa chúng.

| Phạm vi | Đối tượng bị thu hồi | Ví dụ | Tác động dự kiến |
| --- | --- | --- | --- |
| Token đơn lẻ | Một access token hoặc refresh token cụ thể. | Thu hồi một refresh token đã bị sao chép. | Credential được chỉ định không còn được chấp nhận; token liên quan có thể bị ảnh hưởng theo policy của server. |
| Authorization grant | Quyền cấp phát gắn với một lần chấp thuận/ủy quyền cho client. | Người dùng ngắt kết nối ứng dụng Lịch X. | Ngăn cấp token mới từ grant đó; server có thể thu hồi các token dựa trên grant. |
| Token family | Chuỗi refresh token được tạo qua rotation từ một gốc/family. | Phát hiện refresh token cũ đã bị dùng lại sau khi rotation. | Chấm dứt family và các refresh token hậu duệ; access token liên quan cần được xử lý theo policy. |
| Session | Phiên đăng nhập tương tác tại ứng dụng hoặc OP. | Người dùng đăng xuất khỏi tài khoản trên thiết bị bị mất. | Kết thúc phiên tương tác; không tự động bảo đảm mọi grant/token đã phát hành đều bị thu hồi. |

Một phiên có thể tạo ra nhiều grant cho nhiều client; một grant có thể phát hành nhiều access token theo resource hoặc nhiều refresh token family tùy thiết kế; một token family có thể có nhiều thế hệ refresh token nhưng chỉ một thế hệ hiện hành khi rotation hoạt động đúng. Vì vậy, không thể suy ra phạm vi thu hồi chỉ từ việc người dùng nhấn nút Logout.

## Token đơn lẻ: thu hồi credential cụ thể

Thu hồi token đơn lẻ phù hợp khi cần vô hiệu hóa một credential xác định mà không nhất thiết chấm dứt toàn bộ quyền của client. Ví dụ, một refresh token trên máy tính cũ bị lộ nhưng người dùng vẫn muốn giữ ứng dụng trên điện thoại hoạt động. Authorization server có thể thu hồi token bị ảnh hưởng theo định danh của nó.

OAuth Token Revocation được mô tả trong RFC 7009. Client gửi token đến revocation endpoint qua HTTPS. Request thường gồm:

- **token:** giá trị token cần thu hồi.
- **token_type_hint:** gợi ý loại token, ví dụ refresh_token hoặc access_token.
- Thông tin xác thực client nếu phương thức đăng ký yêu cầu.

Ví dụ:

~~~http
POST /revoke HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTHENTICATION

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
~~~

Token là dữ liệu nhạy cảm. Không đặt token trong URL, query string, log, telemetry hoặc thông báo lỗi. Client phải gọi endpoint qua TLS và xác thực đúng theo client registration. Public client không có client secret dùng chung; confidential client phải dùng phương thức xác thực đã đăng ký như private_key_jwt, mTLS hoặc phương thức phù hợp khác.

### Response của revocation endpoint

Theo RFC 7009, authorization server thường trả HTTP 200 khi token đã được thu hồi thành công hoặc khi token gửi lên vốn không hợp lệ/không được nhận diện. Cách phản hồi chung này giúp client không dò được trạng thái token bằng endpoint revocation. Nếu server không thể xử lý vì lỗi tạm thời, nó có thể trả lỗi dịch vụ như HTTP 503.

Do đó, HTTP 200 có nghĩa yêu cầu đã được endpoint xử lý theo giao thức; không chứng minh token chắc chắn còn active trước khi request, cũng không chứng minh mọi access token đã phát hành lập tức mất hiệu lực. Client không nên hiển thị thông báo quá mức như “mọi phiên trên mọi thiết bị đã bị chấm dứt” chỉ dựa trên một response 200.

token_type_hint chỉ là gợi ý. Authorization server vẫn phải xác định token thực tế theo cách triển khai và không được tin hint như bằng chứng loại token.

### Thu hồi một refresh token có thể ảnh hưởng token khác

RFC 7009 cho phép authorization server thu hồi các token khác liên quan đến cùng authorization grant. Khi token bị thu hồi là refresh token, authorization server SHOULD thu hồi các access token dựa trên cùng grant nếu có thể. Hành vi cụ thể phụ thuộc khả năng và chính sách của server.

Một refresh token thường có khả năng tạo access token mới; vì vậy, chỉ thu hồi access token hiện tại có thể chưa đủ nếu refresh token vẫn còn hiệu lực. Khi cần chặn khả năng cấp token mới, hãy ưu tiên thu hồi refresh token hoặc grant tương ứng.

## Authorization grant: đơn vị quyền được cấp

Authorization grant biểu diễn quyền mà authorization server đã cấp cho một client theo một ngữ cảnh cụ thể. Tùy loại grant và provider, ngữ cảnh có thể gắn với:

- Người dùng hoặc subject đã xác thực.
- Client ID và loại client.
- Resource/audience được phép truy cập.
- Scope hoặc permission đã chấp thuận.
- Tenant/tổ chức.
- Phương thức xác thực, thời điểm cấp và policy áp dụng.
- Trạng thái grant và thời hạn nếu provider hỗ trợ.

Ví dụ, người dùng A chấp thuận ứng dụng Calendar X đọc lịch trong tenant T. Authorization server có thể quản lý grant tương ứng với subject A, client X, resource Calendar API và scope calendar.read. Nếu người dùng ngắt kết nối Calendar X, thu hồi grant là cách thể hiện rõ rằng ứng dụng X không còn được cấp token dựa trên quyết định đó.

Grant không phải là một access token cụ thể. Một grant có thể làm cơ sở cho nhiều access token, chẳng hạn token mới sau refresh, token cho nhiều resource hoặc các token có thời hạn khác nhau. Thu hồi một token đơn lẻ không nhất thiết thu hồi grant; thu hồi grant thường có phạm vi rộng hơn và ngăn các lần cấp token tiếp theo dựa trên grant đó.

### Khi nào nên thu hồi grant?

Một số tình huống thường yêu cầu thu hồi grant:

- Người dùng chọn Disconnect/Remove access cho một ứng dụng.
- Quản trị viên thu hồi quyền của client tại một tenant.
- Ứng dụng bị gỡ khỏi tổ chức hoặc không còn đáp ứng policy bảo mật.
- Người dùng thay đổi mật khẩu hoặc phương thức xác thực và policy yêu cầu thu hồi grant liên quan.
- Phát hiện client bị xâm nhập hoặc có hành vi truy cập vượt mục đích.
- Quyền đã cấp không còn cần thiết hoặc consent đã hết hiệu lực.
- Tổ chức chấm dứt hợp đồng hoặc thay đổi chính sách tích hợp.

Cần xác định chính xác grant nào bị ảnh hưởng. Nếu người dùng có nhiều tenant, không nên thu hồi grant ở tenant A khi họ chỉ ngắt kết nối ứng dụng tại tenant B. Nếu cùng một client có grant cho hai resource với policy độc lập, có thể cần thu hồi cả hai hoặc chỉ một grant tùy yêu cầu và mô hình lưu trữ.

### Tác động của grant revocation

Khi grant bị thu hồi, authorization server cần ngăn các lần cấp token mới dựa trên grant đó. Các refresh token và access token đã phát hành có thể được xử lý theo một trong các cách:

- Thu hồi toàn bộ token liên quan ngay tại authorization server và resource server có khả năng kiểm tra trạng thái.
- Thu hồi refresh token, đồng thời để access token tự hết hạn trong TTL ngắn.
- Phát sự kiện thu hồi để resource server xóa cache hoặc cập nhật denylist.
- Dùng introspection để resource server kiểm tra token còn active hay không.
- Đánh dấu grant revoked và từ chối refresh/token exchange trong các request tiếp theo.

Không phải mọi JWT access token đều có thể bị vô hiệu hóa tức thời chỉ bằng cách đánh dấu grant ở authorization server. Nếu resource server chỉ xác minh chữ ký và claim ngoại tuyến, nó có thể tiếp tục chấp nhận JWT đến exp. Kiến trúc phải nêu rõ độ trễ thu hồi tối đa được chấp nhận.

## Token family và refresh token rotation

Refresh token family là nhóm refresh token có quan hệ kế thừa trong một chuỗi rotation. Khi client dùng refresh token hiện tại để xin token mới, authorization server có thể phát hành refresh token mới và vô hiệu hóa token cũ. Token mới thuộc cùng family với token trước đó.

Ví dụ:

~~~text
Family F-123:
RT-1  --refresh-->  RT-2  --refresh-->  RT-3
(revoked)           (revoked)            (current)
~~~

Khi rotation được áp dụng, chỉ refresh token mới nhất được chấp nhận. Nếu một token cũ đã bị vô hiệu hóa lại xuất hiện, authorization server có thể coi đó là dấu hiệu credential bị sao chép và phát lại. Vì không thể luôn biết request nào là chủ hợp lệ, server có thể thu hồi toàn bộ token family để chặn cả kẻ tấn công lẫn client đang giữ trạng thái không nhất quán.

RFC 9700 (OAuth 2.0 Security Best Current Practice) khuyến nghị dùng refresh token rotation hoặc sender-constrained refresh token cho public clients để phát hiện hoặc giảm nguy cơ replay, tùy khả năng triển khai. Chi tiết quản lý family, reuse detection và thời gian grace là quyết định của authorization server; không có một schema token-family bắt buộc cho mọi provider.

### Phát hiện refresh token reuse

Một chuỗi sự kiện minh họa:

1. Client nhận RT-1.
2. Client dùng RT-1 để refresh; server phát RT-2 và đánh dấu RT-1 đã dùng/không còn active.
3. Kẻ tấn công hoặc một tiến trình cũ gửi lại RT-1.
4. Server phát hiện token đã dùng lại.
5. Server xác định family của RT-1 và áp dụng policy, thường là thu hồi family.
6. Client hợp lệ phải xác thực lại và lấy grant/token mới theo quy trình.
7. Sự kiện reuse được ghi audit và có thể kích hoạt cảnh báo.

~~~mermaid
sequenceDiagram
    participant C as Client hợp lệ
    participant AS as Authorization server
    participant A as Tiến trình/attacker giữ token cũ
    C->>AS: Refresh bằng RT-1
    AS->>AS: Đánh dấu RT-1 đã dùng
    AS-->>C: Access token mới + RT-2
    A->>AS: Gửi lại RT-1
    AS->>AS: Phát hiện reuse trong family F
    AS->>AS: Thu hồi family F theo policy
    AS-->>A: Từ chối refresh
    C->>AS: Thử refresh bằng RT-2
    AS-->>C: Từ chối vì family đã bị thu hồi
~~~

Khi reuse detection xảy ra, không nên chỉ từ chối token cũ rồi tiếp tục chấp nhận token mới trong cùng family mà không đánh giá rủi ro. Nếu kẻ tấn công đã lấy được một token cũ, server không biết họ có giữ token hiện tại hay không. Thu hồi cả family là cách chặn chuỗi credential liên quan; client hợp lệ sẽ phải đăng nhập lại.

### Xử lý race condition khi refresh đồng thời

Một ứng dụng có thể có nhiều tiến trình cùng dùng một refresh token: CLI command, background task, tab trình duyệt hoặc nhiều instance service. Nếu hai request gửi cùng RT-1 gần như đồng thời, một request có thể thành công và request kia bị coi là reuse. Nếu client tự retry mù quáng, nó có thể kích hoạt thu hồi family.

Client cần điều phối refresh:

- Chỉ một request refresh cho mỗi account/client/resource hoặc token family tại một thời điểm (single-flight).
- Lưu refresh token mới một cách nguyên tử trước khi cho phép tiến trình khác đọc.
- Khi refresh thành công, xóa token cũ khỏi mọi cache mà client kiểm soát.
- Nếu request timeout và không biết server đã xử lý hay chưa, không tự động gửi lại token cũ nhiều lần.
- Xử lý lỗi reuse theo policy provider; có thể yêu cầu đăng nhập lại và thông báo phiên đã bị thu hồi.
- Không chia sẻ cùng một refresh token giữa các workload độc lập nếu kiến trúc không có cơ chế phối hợp và quản lý family rõ ràng.

Authorization server cũng cần cập nhật trạng thái token theo thao tác nguyên tử hoặc cơ chế tương đương. Việc kiểm tra “token chưa dùng” rồi ghi “đã dùng” bằng hai thao tác không đồng bộ có thể cho phép hai request đồng thời cùng thành công.

## Session revocation: kết thúc phiên đăng nhập

Session là trạng thái đăng nhập của người dùng ở ứng dụng hoặc OpenID Provider. Session có thể chứa cookie, session ID, trạng thái SSO hoặc tham chiếu đến các grant. Session không phải access token và cũng không phải authorization grant.

Ví dụ, người dùng đăng nhập vào OP qua trình duyệt, sau đó mở hai ứng dụng OIDC. Hai ứng dụng có thể có session cục bộ riêng, trong khi OP duy trì một SSO session dùng chung. Đăng xuất khỏi ứng dụng A có thể chỉ xóa session của A; người dùng vẫn đăng nhập ở ứng dụng B và OP. Ngược lại, kết thúc SSO session ở OP có thể ảnh hưởng các lần xác thực tiếp theo nhưng không nhất thiết xóa token cache của A và B.

### Các cách kết thúc session

- **Local application logout:** ứng dụng xóa session cookie/record của chính nó và ngừng sử dụng token cục bộ.
- **OIDC RP-Initiated Logout:** client chuyển người dùng đến end_session_endpoint của OP theo cấu hình và URI đã đăng ký để yêu cầu kết thúc phiên OP.
- **OIDC Back-Channel Logout:** OP gửi logout token đến RP qua kênh backend để thông báo session cần kết thúc, nếu hai bên hỗ trợ.
- **Session administration:** quản trị viên hoặc hệ thống identity có thể kết thúc session theo account/device/risk policy.
- **Token/grant revocation:** thao tác riêng để chặn credential hoặc quyền đã cấp; cần kết hợp với session logout khi mục tiêu là chấm dứt cả hai.

Kết thúc session không tự động thu hồi mọi grant hoặc token. Tương tự, thu hồi grant không nhất thiết xóa cookie SSO của người dùng tại OP. Nếu yêu cầu bảo mật là “người dùng bị mất thiết bị và không được tiếp tục truy cập”, quy trình cần xác định cả session, grant, token family và credential lưu trên thiết bị.

## Quan hệ giữa session, grant, family và token

Một mô hình tham khảo:

~~~mermaid
flowchart TD
    S[SSO session tại OP] --> G1[Grant: Calendar X]
    S --> G2[Grant: Mail Y]
    G1 --> F1[Refresh token family F1]
    G1 --> A1[Access token cho Calendar API]
    F1 --> R1[RT-1]
    F1 --> R2[RT-2]
    F1 --> R3[RT-3 hiện tại]
    G2 --> F2[Refresh token family F2]
    F2 --> R4[RT-1 của Mail Y]
    G2 --> A2[Access token cho Mail API]
~~~

Sơ đồ chỉ minh họa một cách tổ chức. Provider có thể có nhiều family cho một grant, một grant cho nhiều resource hoặc quan hệ session/grant khác. Điều quan trọng là lưu đủ liên kết để thực thi thu hồi theo phạm vi đã định.

| Sự kiện | Đối tượng chính | Các đối tượng có thể bị ảnh hưởng |
| --- | --- | --- |
| Thu hồi access token | Token cụ thể | Cache/trạng thái token tại resource server; có thể không ảnh hưởng refresh token. |
| Thu hồi refresh token | Refresh token cụ thể | Có thể ảnh hưởng access token cùng grant theo policy/RFC 7009. |
| Thu hồi grant | Authorization grant | Các refresh token và access token phát sinh từ grant; các family liên quan theo policy. |
| Thu hồi token family | Family refresh token | Tất cả thế hệ refresh token trong family và quyền refresh tiếp theo; access token cần xử lý riêng theo policy. |
| Kết thúc app session | Session tại một client | Cookie/session của ứng dụng; grant/token có thể vẫn tồn tại. |
| Kết thúc OP SSO session | Phiên đăng nhập tại OP | Các lần xác thực/SSO tiếp theo; token/grant hiện có không nhất thiết tự bị thu hồi. |
| Thu hồi toàn bộ account | Nhiều grant/session/family của subject | Có thể ảnh hưởng nhiều client, thiết bị và resource; cần xác nhận phạm vi và audit. |

## Thiết kế dữ liệu để thu hồi đúng phạm vi

Authorization server cần mô hình dữ liệu hoặc cơ chế trạng thái cho phép tìm các credential liên quan. Đây là mô hình tham khảo, không phải schema OAuth chuẩn.

| Bản ghi | Thuộc tính gợi ý | Mục đích |
| --- | --- | --- |
| Session | session_id, subject_id, issuer, client_id, device_id, created_at, last_seen_at, status | Kết thúc phiên đăng nhập theo thiết bị/client hoặc theo account. |
| Grant | grant_id, subject_id, client_id, tenant_id, resources, scopes, created_at, status, revoked_at | Thu hồi toàn bộ quyền cấp cho client trong một ngữ cảnh. |
| Token | token_id/hash, grant_id, family_id, token_type, issued_at, expires_at, status | Theo dõi token cụ thể và quan hệ với grant/family. |
| Token family | family_id, grant_id, current_token_id, generation, status, reuse_detected_at | Phát hiện token cũ được dùng lại và chấm dứt family. |
| Audit event | event_id, actor, subject_id, client_id, grant_id, family_id, action, reason, timestamp, correlation_id | Điều tra và chứng minh ai đã thu hồi đối tượng nào. |

Không lưu raw refresh token trong bảng trạng thái nếu có thể dùng hash hoặc định danh nội bộ. Nếu token cần được so khớp, dùng hash an toàn theo thiết kế và bảo vệ secret/pepper nếu áp dụng. Không ghi access token, refresh token, ID token hoặc logout token vào audit event.

Mỗi thao tác thu hồi cần xác định actor và scope: người dùng tự thu hồi, quản trị viên tenant, hệ thống phát hiện rủi ro hay quy trình decommission. Một thao tác “revoke all” cần được định nghĩa rõ là tất cả session, grant, family hay token của subject trong issuer/tenant cụ thể.

## Lan truyền trạng thái thu hồi đến resource server

Thu hồi ở authorization server chỉ có ý nghĩa thực tế khi resource server biết token không còn được chấp nhận. Có nhiều cách, mỗi cách có trade-off.

| Cơ chế | Cách hoạt động | Độ trễ/đánh đổi |
| --- | --- | --- |
| JWT ngắn hạn | Resource server xác minh chữ ký/claim ngoại tuyến; token tự hết hạn nhanh. | Đơn giản, ít phụ thuộc mạng nhưng token có thể còn dùng được đến exp. |
| Introspection (RFC 7662) | Resource server hỏi authorization server token còn active không. | Thu hồi nhanh hơn; thêm độ trễ và phụ thuộc availability; cache làm tăng độ trễ thu hồi. |
| Denylist | Resource server tra token ID/hash hoặc grant/family bị thu hồi. | Có thể chặn nhanh; cần đồng bộ và quản lý dung lượng/TTL. |
| Revocation event | Authorization server phát sự kiện grant/family/session bị thu hồi; resource server cập nhật cache. | Nhanh nếu event được phân phối đáng tin cậy; cần xử lý mất event, thứ tự và replay. |
| Version/epoch | Token chứa hoặc tham chiếu version; resource server so với version hiện tại của subject/grant/client. | Có thể thu hồi theo nhóm; cần kho trạng thái hoặc cache nhất quán. |
| Sender-constrained token | Token gắn với khóa client hoặc chứng thư, ví dụ DPoP/mTLS. | Giảm khả năng dùng token bị đánh cắp; không thay thế hoàn toàn thu hồi. |

### JWT và giới hạn thu hồi tức thời

JWT access token thường được xác minh ngoại tuyến. Nếu resource server chỉ kiểm tra chữ ký, iss, aud, exp và scope, nó không biết grant vừa bị thu hồi trừ khi có thêm trạng thái kiểm tra. Vì vậy:

- Đặt access token TTL phù hợp với mức rủi ro.
- Dùng introspection hoặc denylist cho tài nguyên nhạy cảm cần thu hồi nhanh.
- Phát sự kiện thu hồi đến API và xóa cache liên quan.
- Định nghĩa thời gian tối đa token còn được chấp nhận sau khi revoke.
- Kiểm thử cả trường hợp resource server mất kết nối với authorization server hoặc event bus.

Không tuyên bố “revoke tức thời” nếu resource server vẫn có thể chấp nhận JWT đến khi hết hạn. Nên mô tả SLA rõ, ví dụ thời gian lan truyền tối đa hoặc TTL access token tối đa, theo thiết kế thực tế của hệ thống.

## Quy trình thu hồi theo từng tình huống

### Người dùng ngắt kết nối một ứng dụng

1. Xác định đúng subject, client ID, tenant và grant cần ngắt.
2. Hiển thị ứng dụng, quyền và tài nguyên bị ảnh hưởng để người dùng xác nhận.
3. Đánh dấu grant revoked ở authorization server.
4. Thu hồi refresh token/family liên quan và ngăn refresh/token exchange mới.
5. Gửi revocation event hoặc cập nhật introspection/denylist để resource server ngừng chấp nhận token liên quan theo SLA.
6. Kết thúc session cục bộ của ứng dụng nếu sản phẩm yêu cầu.
7. Ghi audit và hiển thị kết quả; không tuyên bố các client khác bị đăng xuất nếu không nằm trong phạm vi.

### Quản trị viên thu hồi quyền tại tenant

1. Xác thực vai trò và tenant context của quản trị viên.
2. Xác định client, application permissions/delegated permissions và resource bị ảnh hưởng.
3. Đánh giá tác động đến workload đang chạy và các ứng dụng thành viên.
4. Đánh dấu grant tổ chức hoặc quyền tenant bị thu hồi.
5. Chấm dứt refresh token family và token liên quan theo policy.
6. Đồng bộ thay đổi đến API gateway/resource server.
7. Ghi người phê duyệt, lý do, thời điểm và phạm vi; thông báo theo quy trình tổ chức.

### Phát hiện refresh token bị dùng lại

1. Xác minh token cũ thực sự thuộc family đã rotation; không chỉ dựa vào chuỗi token chưa xác minh.
2. Đánh dấu sự kiện reuse và xác định family/grant/client/subject.
3. Thu hồi family ngay theo policy, ngăn tất cả refresh token hậu duệ.
4. Xử lý access token đã phát hành từ family theo cơ chế trạng thái hiện có.
5. Thông báo cho client hợp lệ rằng cần xác thực lại; không gửi token hoặc chi tiết nhạy cảm trong thông báo.
6. Ghi audit, cảnh báo và điều tra nguồn request bất thường.
7. Kiểm tra client có refresh đồng thời, cache stale hoặc retry tự động gây false positive hay không.

### Thu hồi toàn bộ phiên/tài khoản

Thu hồi toàn bộ account có phạm vi rất rộng. Cần xác định rõ có bao gồm mọi issuer, tenant, client, session, grant, family và token hay chỉ một tổ chức. Với tài khoản bị xâm nhập, quy trình có thể kết hợp:

- Kết thúc các session đang hoạt động.
- Thu hồi các grant theo policy.
- Thu hồi mọi token family và refresh token.
- Chặn access token hiện có qua introspection, denylist hoặc TTL ngắn.
- Thu hồi hoặc xoay vòng credential của workload nếu có dấu hiệu lộ.
- Buộc người dùng xác thực lại và kiểm tra lại phương thức xác thực.
- Ghi audit và thông báo các bên liên quan.

Không xóa credential của các dịch vụ dùng chung hoặc workload khác chỉ vì người dùng bị đăng xuất, trừ khi credential đó thực sự thuộc phạm vi bị xâm nhập hoặc policy yêu cầu.

## Đồng bộ và tính nhất quán trong hệ thống phân tán

Một hệ thống nhiều region hoặc nhiều resource server có thể nhận sự kiện thu hồi trễ hoặc sai thứ tự. Ví dụ, event grant_revoked đến trước event token_issued bị trễ; nếu consumer chỉ xử lý theo thứ tự đến, cache có thể vô tình đánh dấu token mới là active sau khi grant đã revoked.

Một số biện pháp:

- Gắn phiên bản tăng dần hoặc timestamp có độ tin cậy vào trạng thái grant/family.
- Consumer phải xử lý idempotent; nhận cùng event nhiều lần không tạo trạng thái sai.
- Từ chối sự kiện cũ hơn trạng thái đã áp dụng.
- Có cơ chế replay/reconciliation từ nguồn trạng thái chuẩn khi event bị mất.
- Đặt TTL cache phù hợp với SLA thu hồi.
- Khi không thể xác định trạng thái grant/family cho tài nguyên nhạy cảm, chọn hành vi fail closed hoặc yêu cầu introspection.
- Không coi event bus là nguồn duy nhất nếu không có lưu trữ bền vững và khả năng phát lại.

Ví dụ event nội bộ:

~~~json
{
  "event_type": "grant.revoked",
  "event_id": "evt-7a12",
  "grant_id": "grant-42",
  "subject_id": "user-17",
  "client_id": "calendar-app",
  "tenant_id": "tenant-a",
  "version": 8,
  "occurred_at": "2026-12-04T10:30:00Z",
  "reason": "user_disconnected_application"
}
~~~

Đây là event nội bộ minh họa, không phải message format OAuth/OIDC chuẩn. Không đưa access token, refresh token hoặc secret vào payload sự kiện. Resource server có thể dùng grant_id, family_id, token ID/hash hoặc subject/client/version để cập nhật trạng thái theo hợp đồng đã thống nhất.

## Xử lý retry, timeout và kết quả không xác định

Khi client gửi revocation request nhưng bị timeout, không thể biết server đã xử lý request trước khi kết nối đứt hay chưa. RFC 7009 được thiết kế để request thu hồi có thể gửi lại an toàn ở mức giao thức: token đã không còn hợp lệ vẫn có thể nhận response thành công chung. Tuy vậy, client cần tránh log token và quản lý retry có giới hạn.

| Tình huống | Xử lý |
| --- | --- |
| Revocation endpoint trả 200 | Ghi nhận endpoint đã phản hồi; không suy luận token trước đó active hoặc mọi token liên quan đã bị chặn ngay. |
| Timeout/mất kết nối | Trạng thái remote là unknown; có thể retry có backoff theo policy, không hiển thị “đã thu hồi chắc chắn”. |
| HTTP 503 | Xem là lỗi tạm thời; retry có giới hạn và jitter, hoặc chuyển sang quy trình quản trị. |
| Token không hợp lệ/đã revoke | Response chung vẫn có thể là 200; tiếp tục dọn credential cục bộ. |
| Grant đã bị revoke nhưng client vẫn refresh | Authorization server từ chối refresh dựa trên grant đã bị thu hồi. |
| Resource server chưa nhận event | Áp dụng introspection/TTL/denylist theo SLA; không báo thu hồi tức thời nếu chưa lan truyền. |
| Hai thao tác revoke đồng thời | Thực thi idempotent và giữ trạng thái revoked; không khôi phục active do request đến trễ. |

Không retry vô hạn hoặc dùng refresh token cũ để “kiểm tra” trạng thái. Một request refresh có thể tạo token mới hoặc kích hoạt reuse detection. Dùng endpoint và trạng thái phù hợp cho mục đích xác minh.

## Audit và bằng chứng thu hồi

Thu hồi là sự kiện quản trị và bảo mật quan trọng. Audit cần cho biết ai thực hiện, đối tượng nào bị ảnh hưởng và hệ thống đã lan truyền trạng thái đến đâu.

Nên ghi:

- Actor: người dùng, quản trị viên, hệ thống phát hiện rủi ro hoặc service operator.
- Subject, client ID, tenant, issuer và resource trong phạm vi cần thiết.
- Loại đối tượng: token, grant, token family, app session hoặc OP session.
- ID nội bộ hoặc hash/identifier an toàn, không ghi raw token.
- Lý do: user disconnect, admin policy, suspected compromise, device lost hoặc decommission.
- Thời điểm yêu cầu, thời điểm authorization server xác nhận và thời điểm resource server áp dụng.
- Kết quả theo từng thành phần: completed, pending, failed, unknown.
- Correlation ID, policy version và phiên bản trạng thái.

Audit không nên chứa token, cookie, authorization code, client secret, private key hoặc logout token. Nếu cần liên kết sự kiện với token, dùng định danh nội bộ hoặc hash được thiết kế phù hợp, không lưu nguyên credential.

## Ví dụ tổng hợp: thu hồi Calendar X mà không đăng xuất Mail Y

Người dùng A đăng nhập tại OP và kết nối hai ứng dụng: Calendar X và Mail Y. Hai ứng dụng có grant riêng; Calendar X có refresh token family F-C, Mail Y có family F-M.

1. Người dùng chọn Disconnect Calendar X.
2. Authorization server xác định grant Calendar X của subject A trong tenant T.
3. Server đánh dấu grant Calendar X revoked.
4. Server thu hồi family F-C và ngăn refresh mới từ grant đó.
5. Sự kiện thu hồi được gửi đến Calendar API để chặn access token liên quan theo cơ chế đã thiết kế.
6. Ứng dụng Calendar X xóa token cache và session cục bộ của nó.
7. Grant Mail Y và family F-M vẫn active vì không nằm trong phạm vi yêu cầu.
8. SSO session tại OP có thể vẫn còn; người dùng vẫn đăng nhập Mail Y và có thể tiếp tục sử dụng ứng dụng đó.

Nếu người dùng chọn “Sign out all sessions and revoke all access”, phạm vi phải rộng hơn: kết thúc các session, thu hồi các grant/family liên quan và xử lý access token đã phát hành theo policy. Giao diện phải nêu rõ tác động trước khi thực hiện.

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Phạm vi | Thao tác nhắm đến token, grant, token family, session hay toàn bộ account? |
| Liên kết | Có thể tìm tất cả token/family thuộc grant và tất cả grant thuộc session/subject không? |
| Client/tenant | Có ràng buộc đúng issuer, client ID, subject, resource và tenant không? |
| Refresh rotation | Token cũ có bị vô hiệu hóa sau refresh? Reuse detection có thu hồi đúng family không? |
| Race condition | Refresh đồng thời có được single-flight/atomic handling không? |
| Revocation endpoint | Có dùng HTTPS, client authentication và không đưa token vào URL/log không? |
| Access token | JWT/opaque token được chặn sau revoke bằng TTL, introspection, denylist hay event nào? |
| Session | Local logout, OP logout và token revocation có được mô tả riêng không? |
| Propagation | Có SLA lan truyền thu hồi đến tất cả resource server/region không? |
| Consistency | Event có version, idempotency, replay và reconciliation không? |
| Retry | Timeout/503 có backoff và trạng thái unknown rõ ràng không? |
| Audit | Có ghi actor, lý do, phạm vi, thời điểm và kết quả mà không lưu raw token không? |
| User experience | Giao diện có giải thích ứng dụng/thiết bị/phiên nào bị ảnh hưởng không? |
| Recovery | Người dùng hợp lệ có thể xác thực lại và tạo grant/family mới an toàn không? |

## Những lỗi thiết kế thường gặp

- **Coi logout là revoke tất cả token.** Local logout chỉ kết thúc trạng thái ứng dụng; cần xác định rõ grant, family và session nào cần thu hồi.
- **Thu hồi một access token nhưng để refresh token tiếp tục hoạt động.** Nếu mục tiêu là ngăn cấp token mới, thu hồi refresh token hoặc grant phù hợp.
- **Thu hồi grant nhưng bỏ qua access token đã phát hành.** Thiết kế introspection, denylist, event hoặc TTL để resource server ngừng chấp nhận token theo SLA.
- **Coi token family là thuật ngữ/định dạng bắt buộc của OAuth.** Family là mô hình quản lý refresh token thường do provider triển khai; xác nhận semantics của provider.
- **Chỉ từ chối refresh token cũ khi phát hiện reuse.** Đánh giá và thường thu hồi toàn bộ family để chặn token hậu duệ.
- **Không xử lý refresh race.** Dùng single-flight, ghi token mới nguyên tử và tránh retry mù quáng.
- **Thu hồi session rồi cho rằng grant đã mất.** Session và grant độc lập; xử lý cả hai nếu yêu cầu bảo mật cần.
- **Thu hồi mọi grant khi người dùng chỉ ngắt kết nối một client.** Ràng buộc theo client, tenant, resource và subject để tránh ảnh hưởng ứng dụng khác.
- **Coi HTTP 200 là bằng chứng mọi token đã vô hiệu hóa tức thời.** RFC 7009 dùng response chung; đánh giá trạng thái resource server riêng.
- **Không đồng bộ event thu hồi.** Dùng version, idempotency, replay và reconciliation để tránh cache phục hồi trạng thái active cũ.
- **Ghi raw token trong audit.** Chỉ lưu ID/hash an toàn và metadata cần thiết.
- **Không định nghĩa SLA thu hồi.** Nêu rõ thời gian tối đa token có thể còn được chấp nhận sau khi revoke.

Thu hồi hiệu quả bắt đầu bằng việc chọn đúng phạm vi. Token đơn lẻ xử lý một credential; grant thu hồi quyền đã cấp cho một client trong một ngữ cảnh; token family chặn chuỗi refresh token liên quan khi có reuse hoặc compromise; session logout kết thúc trạng thái đăng nhập tương tác. Các lớp này cần được liên kết nhưng không được đánh đồng. Khi authorization server cập nhật trạng thái, resource server phải nhận biết thay đổi qua introspection, denylist, event hoặc TTL đã thiết kế. Nhờ vậy, hệ thống có thể chặn credential bị lộ, giữ nguyên các ứng dụng không liên quan và cung cấp bằng chứng rõ ràng về kết quả thu hồi.
