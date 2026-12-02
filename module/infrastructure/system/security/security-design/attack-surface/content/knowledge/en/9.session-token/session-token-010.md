# Token revocation

Token giúp ứng dụng và dịch vụ chứng minh một quyền truy cập đã được cấp mà không phải yêu cầu người dùng gửi lại mật khẩu ở mỗi request. Tuy nhiên, quyền truy cập không nên tồn tại mãi chỉ vì token đã được phát hành hợp lệ. Khi người dùng đăng xuất, nhân viên rời tổ chức, thiết bị bị mất, refresh token bị đánh cắp hoặc một ứng dụng bị xâm phạm, tổ chức cần có cách làm cho credential không còn được chấp nhận.

**Token revocation (thu hồi token)** là quá trình vô hiệu hóa một token hoặc phạm vi credential liên quan trước thời điểm hết hạn tự nhiên, để resource server và các thành phần xác thực ngừng chấp nhận quyền truy cập đó. Thu hồi có thể áp dụng cho một token, một nhóm token thuộc cùng phiên, toàn bộ phiên của một người dùng, một client, một thiết bị, một tenant hoặc một trust relationship.

Thu hồi token là một phần quan trọng của quản lý session và identity attack surface. Nếu token bị đánh cắp vẫn được chấp nhận sau khi người dùng đã đăng xuất hoặc tài khoản bị khóa, kẻ tấn công có thể tiếp tục truy cập API mà không cần biết mật khẩu. Vì vậy, hệ thống cần xác định rõ token nào được phát hành, ai sở hữu, quyền gì được cấp, thời hạn bao lâu, nơi nào xác minh và cách thu hồi được lan truyền.

## 1. Token và trạng thái truy cập

Token là dữ liệu có cấu trúc hoặc chuỗi định danh được dùng để thể hiện một quyền, một danh tính hoặc một trạng thái xác thực. Token có thể được phát hành bởi authorization server, identity provider hoặc một dịch vụ nội bộ.

Các loại token thường gặp:

| Loại | Mục đích | Điều cần lưu ý |
|---|---|---|
| Access token | Cho phép client gọi resource server trong phạm vi được cấp | Phải giới hạn audience, scope, thời hạn và cách xác minh |
| Refresh token | Xin access token mới mà không cần người dùng xác thực lại ngay | Có vòng đời dài hơn và cần lưu trữ, rotation, thu hồi chặt chẽ |
| ID Token | Cung cấp thông tin xác thực cho client trong OIDC | Dành cho client xác minh đăng nhập; không mặc định dùng để gọi API |
| Session cookie | Tham chiếu phiên đăng nhập do ứng dụng quản lý | Thu hồi session phía ứng dụng là bước riêng với thu hồi OAuth token |
| API key | Credential nhận diện ứng dụng hoặc consumer | Cần quản lý owner, scope, rotation và thu hồi tương tự credential |
| Workload token | Cấp quyền cho service, job hoặc workload | Cần ràng buộc subject, audience, thời hạn và quyền của workload |

Không phải mọi token đều có cùng ngữ nghĩa. Thu hồi access token không nhất thiết thu hồi refresh token đã tạo ra nó; thu hồi refresh token cũng không tự động làm một access token đã phát hành mất hiệu lực ngay lập tức nếu resource server không kiểm tra trạng thái tập trung hoặc danh sách thu hồi.

### 1.1. Access token và refresh token

Access token thường có thời hạn ngắn hơn và được gửi tới API hoặc resource server. Nó có thể là chuỗi opaque hoặc JWT có chữ ký. Resource server cần xác minh token đúng loại, issuer, audience, thời hạn và quyền cần thiết.

Refresh token được gửi tới authorization server để xin access token mới. Vì refresh token có thể tạo ra nhiều access token trong thời gian dài, nó thường có giá trị cao hơn và cần bảo vệ nghiêm ngặt. Nếu refresh token bị lộ, kẻ tấn công có thể tiếp tục xin token mới cho đến khi token bị thu hồi, hết hạn hoặc bị vô hiệu hóa theo chính sách.

### 1.2. Opaque token và JWT

**Opaque token** là giá trị không mang thông tin có thể tự xác minh ở phía resource server. Server thường cần tra cứu trạng thái hoặc gọi token introspection tới authorization server.

**JWT** là token có cấu trúc được ký hoặc bảo vệ bằng cơ chế mật mã. Resource server có thể kiểm tra chữ ký và claims mà không cần truy vấn trạng thái cho mỗi request. Tuy nhiên, chữ ký hợp lệ chỉ chứng minh token được phát hành và chưa bị thay đổi; nó không chứng minh token chưa bị thu hồi.

Sự khác biệt này ảnh hưởng trực tiếp đến chiến lược revocation:

- Opaque token có thể bị vô hiệu ở kho trạng thái trung tâm và được phát hiện qua introspection.
- JWT tự xác minh thường tiếp tục hợp lệ đến khi hết hạn nếu resource server không có cơ chế kiểm tra trạng thái bổ sung.
- JWT có thể được kết hợp với denylist, token version, introspection hoặc access token lifetime ngắn để giảm thời gian token bị đánh cắp còn sử dụng được.

## 2. Vì sao cần thu hồi token?

Token cần có khả năng thu hồi khi quyền truy cập không còn phù hợp hoặc credential có nguy cơ bị lộ.

Các tình huống thường gặp:

1. Người dùng đăng xuất khỏi ứng dụng hoặc kết thúc một phiên trên thiết bị.
2. Nhân viên rời tổ chức, chuyển bộ phận hoặc bị khóa tài khoản.
3. Thiết bị bị mất, bị đánh cắp hoặc không còn đáp ứng chính sách bảo mật.
4. Access token, refresh token, API key hoặc secret bị lộ.
5. Có dấu hiệu đăng nhập bất thường, chiếm tài khoản hoặc sử dụng token trái phép.
6. Client hoặc ứng dụng tích hợp bị xâm phạm.
7. Quyền của người dùng, workload hoặc đối tác bị thay đổi.
8. Một phiên bản ứng dụng hoặc quan hệ federation bị ngừng hỗ trợ.
9. Khóa ký, chứng thư hoặc trust configuration cần thay đổi khẩn cấp.
10. Tenant hoặc tổ chức bị đình chỉ hoặc chấm dứt dịch vụ.

Thu hồi giúp giảm thời gian credential bị lạm dụng và giới hạn tác động của sự cố. Nếu không có quy trình rõ ràng, tổ chức có thể khóa tài khoản ở IdP nhưng token đã phát hành vẫn được API chấp nhận.

## 3. Phạm vi thu hồi

Trước khi thu hồi, cần xác định phạm vi cần vô hiệu hóa. Thu hồi quá hẹp có thể để sót credential bị lộ; thu hồi quá rộng có thể làm gián đoạn nhiều người dùng hoặc dịch vụ.

| Phạm vi | Ví dụ | Khi nào phù hợp |
|---|---|---|
| Một access token | Một token cụ thể bị lộ | Có thể định danh chính xác token và resource server hỗ trợ kiểm tra trạng thái |
| Một refresh token | Token dùng để xin access token bị lộ | Ngăn cấp thêm access token từ credential đó |
| Token family | Một chuỗi refresh token được rotation | Phát hiện reuse hoặc compromise trong cùng family |
| Một session | Người dùng đăng xuất khỏi một trình duyệt | Kết thúc phiên trên một thiết bị |
| Tất cả session của user | Tài khoản bị chiếm hoặc nhân viên rời tổ chức | Thu hồi mọi phiên của subject |
| Một client / application | Secret hoặc credential của client bị lộ | Chặn client tiếp tục xin token |
| Một device | Thiết bị bị mất hoặc không còn tuân thủ | Thu hồi quyền gắn với thiết bị |
| Một workload | Job hoặc service account bị xâm phạm | Chặn workload cụ thể nhận hoặc dùng credential |
| Một tenant | Tenant bị đình chỉ hoặc chấm dứt | Ngăn truy cập trong phạm vi tổ chức đó |
| Một issuer / signing key | IdP hoặc khóa ký bị xâm phạm | Biện pháp khẩn cấp có phạm vi ảnh hưởng lớn |

Mỗi cơ chế cần xác định chính xác đối tượng bị thu hồi, hệ thống có trách nhiệm thực hiện và thời gian để trạng thái mới có hiệu lực ở mọi nơi.

## 4. Các cơ chế thu hồi token

Không có một cơ chế duy nhất phù hợp cho mọi kiến trúc. Hệ thống có thể kết hợp nhiều cách để cân bằng giữa độ trễ thu hồi, hiệu năng, khả năng sẵn sàng và độ phức tạp.

### 4.1. OAuth token revocation endpoint

OAuth 2.0 Token Revocation theo RFC 7009 định nghĩa endpoint để client yêu cầu authorization server thu hồi token. Client gửi token và có thể kèm token type hint để chỉ rõ loại token.

Các điểm cần quản lý:

- Endpoint chỉ được gọi qua kênh bảo vệ phù hợp, thường là HTTPS.
- Client phải được xác thực theo chính sách của authorization server.
- Authorization server cần kiểm tra token thuộc phạm vi mà client được phép thu hồi.
- Refresh token cần được hỗ trợ thu hồi; hỗ trợ thu hồi access token phụ thuộc khả năng và chính sách của authorization server.
- Khi refresh token thuộc một family, hệ thống nên xác định có cần thu hồi cả family hay các credential liên quan không.
- Client không nên giả định token đã bị vô hiệu ở mọi resource server ngay khi endpoint trả kết quả.

Theo RFC 7009, phản hồi thành công có thể được trả cả khi token đã không còn hợp lệ hoặc không được nhận diện, nhằm tránh biến endpoint thành oracle tiết lộ trạng thái token. Client vẫn cần xử lý lỗi xác thực client, lỗi request và lỗi máy chủ theo hợp đồng.

### 4.2. Token introspection

OAuth Token Introspection theo RFC 7662 cho phép resource server hỏi authorization server về trạng thái token. Kết quả thường có thuộc tính active cùng thông tin như scope, client, subject, audience và thời hạn theo chính sách.

Nếu token bị thu hồi, authorization server có thể trả trạng thái inactive. Resource server cần:

- Gọi introspection tới endpoint tin cậy.
- Xác thực resource server với authorization server.
- Kiểm tra audience, scope và subject phù hợp với API.
- Xử lý lỗi hoặc timeout theo chính sách fail-closed/fail-open đã đánh giá.
- Cân nhắc cache kết quả nhưng giới hạn thời gian cache để tránh chấp nhận token đã bị thu hồi quá lâu.

Introspection phù hợp với opaque token và cũng có thể được dùng trong kiến trúc có JWT nếu muốn kiểm tra trạng thái tập trung. Đổi lại, nó tạo thêm phụ thuộc mạng và tải cho authorization server.

### 4.3. Denylist / revocation list

Với JWT tự xác minh, resource server có thể kiểm tra token ID hoặc dấu vân tay của token trong danh sách thu hồi trước khi chấp nhận.

Một thiết kế thường dùng:

- Mỗi JWT có claim định danh duy nhất như jti.
- Khi thu hồi, hệ thống ghi jti hoặc hash token vào kho denylist.
- Resource server kiểm tra denylist sau khi xác minh chữ ký và claims.
- Bản ghi denylist chỉ cần tồn tại đến khi token hết hạn cộng khoảng clock skew được chấp nhận.
- Các dịch vụ dùng cùng nguồn trạng thái hoặc cơ chế đồng bộ đáng tin cậy.

Không nên lưu raw bearer token trong denylist hoặc log. Nếu dùng hash, cần thống nhất cách chuẩn hóa và thuật toán băm; nếu dùng jti, cần bảo đảm jti duy nhất và không thể bị client tự ý lựa chọn trong token được chấp nhận.

### 4.4. Token version hoặc security stamp

Một hệ thống có thể lưu token version hoặc security stamp ở hồ sơ người dùng. Token chứa phiên bản được phát hành; khi cần thu hồi tất cả token của user, hệ thống tăng phiên bản hoặc đổi stamp. Resource server so sánh claim trong token với giá trị hiện tại.

Cách này hữu ích cho thu hồi theo subject nhưng yêu cầu resource server truy cập trạng thái hiện tại hoặc cache có thời hạn ngắn. Nếu chỉ kiểm tra JWT cục bộ mà không so sánh phiên bản, việc tăng version trong database không có tác dụng với token đã phát hành.

### 4.5. Session registry

Ứng dụng có thể quản lý session ở server-side với session ID hoặc session record. Khi logout, quản trị viên thu hồi hoặc tài khoản bị khóa, ứng dụng đánh dấu session không còn hoạt động.

Session registry giúp thu hồi theo thiết bị hoặc phiên cụ thể, nhưng cần bảo vệ kho session, đồng bộ giữa nhiều node và xử lý cache. Nếu cookie chỉ chứa JWT tự xác minh mà không tham chiếu trạng thái server, xóa một session record không tự động vô hiệu JWT đó.

### 4.6. Access token lifetime ngắn

Một cách giảm rủi ro là phát hành access token có thời hạn ngắn và dùng refresh token được bảo vệ để xin token mới. Khi refresh token bị thu hồi, kẻ tấn công không thể tiếp tục nhận access token mới.

Biện pháp này không làm token hiện tại mất hiệu lực ngay. Nếu access token còn hạn, resource server có thể tiếp tục chấp nhận nó cho tới khi hết hạn, trừ khi có cơ chế thu hồi bổ sung.

### 4.7. Key rotation và key revocation

Thay khóa ký có thể cần thiết khi khóa bị lộ hoặc đến chu kỳ rotation. Tuy nhiên, chỉ phát hành token bằng khóa mới không tự động vô hiệu JWT đã ký bằng khóa cũ nếu resource server vẫn tin khóa cũ.

Khi phải thu hồi khóa khẩn cấp, cần xác định:

- Key ID hoặc chứng thư bị ảnh hưởng.
- Những issuer, audience, ứng dụng và token được ký bằng khóa đó.
- Resource server nào đang cache JWKS hoặc metadata.
- Thời gian xóa khóa cũ khỏi trust store.
- Cách xử lý token hợp lệ còn lại được ký bằng khóa cũ.
- Tác động đến các client và workload không liên quan.

Thu hồi khóa có thể ảnh hưởng hàng loạt token, vì vậy cần dùng khi phù hợp với phạm vi compromise và có kế hoạch truyền trạng thái mới tới tất cả verifier.

## 5. Thu hồi refresh token và token family

Refresh token thường có vòng đời dài và có thể tạo ra nhiều access token. Nếu chỉ thu hồi access token hiện tại, một refresh token còn hiệu lực có thể xin token mới ngay sau đó.

### 5.1. Refresh token rotation

Với refresh token rotation, mỗi lần refresh thành công, authorization server phát hành refresh token mới và vô hiệu token cũ. Client phải thay token cũ bằng token mới một cách an toàn.

Luồng khái quát:

~~~mermaid
sequenceDiagram
  participant C as Client
  participant AS as Authorization Server
  participant RS as Resource Server
  C->>AS: Refresh token R1
  AS->>AS: Xác minh R1 và trạng thái family
  AS-->>C: Access token A2 + refresh token R2
  Note over AS: R1 được đánh dấu đã sử dụng
  C->>RS: API request với A2
  RS->>RS: Xác minh token và quyền
  RS-->>C: API response
~~~

Rotation làm giảm giá trị của token cũ sau khi đã sử dụng. Nếu một refresh token đã bị thay thế lại xuất hiện, đó có thể là dấu hiệu token bị sao chép hoặc client bị lỗi.

### 5.2. Reuse detection

Authorization server có thể phát hiện refresh token cũ được sử dụng lại sau khi rotation. Tùy thiết kế, server có thể thu hồi toàn bộ token family để chặn cả client hợp lệ và kẻ tấn công đang dùng bản sao.

Cần cân nhắc trường hợp request đồng thời hoặc retry mạng khiến client gửi lại token đã dùng. Client nên cập nhật token nguyên tử, xử lý lỗi refresh rõ ràng và tránh nhiều tiến trình cùng refresh một family mà không có phối hợp.

### 5.3. Thu hồi token family

Token family liên kết refresh token hiện tại với các token trước đó trong cùng chuỗi. Khi phát hiện compromise, thu hồi family giúp ngăn mọi token refresh tiếp theo từ chuỗi đó.

Inventory hoặc kho trạng thái cần lưu quan hệ family, subject, client, session/device, thời điểm phát hành, trạng thái và lý do thu hồi. Không lưu giá trị token thô.

## 6. Thu hồi theo người dùng, phiên, thiết bị và client

Một quy trình quản lý tốt cần hỗ trợ nhiều phạm vi:

### 6.1. Logout một phiên

Khi người dùng chọn đăng xuất trên một thiết bị:

1. Xác định session hoặc token family gắn với thiết bị đó.
2. Vô hiệu session ở ứng dụng.
3. Thu hồi refresh token hoặc family tương ứng.
4. Xóa cookie hoặc credential phía client.
5. Nếu access token còn hạn và không có kiểm tra trạng thái, ghi rõ thời gian còn có thể sử dụng.
6. Ghi nhận sự kiện logout mà không lưu token.

Logout trên một ứng dụng không nhất thiết đăng xuất người dùng khỏi IdP hoặc mọi ứng dụng khác. SSO logout và API token revocation là các luồng có liên quan nhưng khác nhau.

### 6.2. Thu hồi tất cả phiên của user

Khi tài khoản bị xâm phạm hoặc nhân viên rời tổ chức, hệ thống có thể:

- Đánh dấu user không hoạt động hoặc không còn được phép đăng nhập.
- Tăng security stamp/token version hoặc đặt trạng thái revoke-all.
- Thu hồi refresh token và session registry của user.
- Vô hiệu hóa session federation hoặc yêu cầu reauthentication.
- Thu hồi credential bổ sung do user sở hữu.
- Yêu cầu resource server kiểm tra trạng thái user hoặc session khi xử lý token.

Nếu access token không có kiểm tra trạng thái, cần đợi hết hạn hoặc có biện pháp bổ sung như denylist hoặc introspection.

### 6.3. Thu hồi theo thiết bị

Thiết bị có thể có nhiều session hoặc token. Cần có định danh thiết bị được quản lý, trạng thái tuân thủ và quan hệ giữa device, user, client và token family. Khi thiết bị bị mất, thu hồi mọi session liên kết và yêu cầu xác thực lại trên thiết bị còn hợp lệ.

Không nên chỉ dựa vào User-Agent hoặc địa chỉ IP để xác định duy nhất một thiết bị; chúng có thể thay đổi hoặc được chia sẻ.

### 6.4. Thu hồi client hoặc workload

Nếu client secret, API key hoặc workload credential bị lộ, cần thu hồi credential tương ứng, dừng cấp token mới và đánh giá các access token đã phát hành. Với workload, kiểm tra role, service account, trust policy và tài nguyên mà workload đã truy cập.

## 7. Luồng thu hồi từ yêu cầu đến resource server

Một kiến trúc thu hồi nên xác định thành phần nào giữ trạng thái và cách trạng thái được truyền tới mọi nơi xác minh token.

~~~mermaid
flowchart LR
  actor["User / Admin / Incident response"] --> request["Yêu cầu thu hồi"]
  request --> authz["Authorization server"]
  authz --> state["Revocation state / token family"]
  state --> event["Revocation event"]
  event --> api1["Resource server A"]
  event --> api2["Resource server B"]
  event --> session["Session service"]
  api1 --> decision["Từ chối token đã thu hồi"]
  api2 --> decision
  session --> decision
~~~

Luồng cần có correlation ID và bằng chứng để xác nhận việc thu hồi đã lan tới các thành phần quan trọng. Một phản hồi thành công từ authorization server chỉ chứng minh yêu cầu đã được xử lý ở nơi đó; nó không tự chứng minh mọi cache, gateway và resource server đã nhận trạng thái mới.

## 8. Độ trễ thu hồi và tính nhất quán phân tán

Trong hệ thống nhiều region hoặc nhiều resource server, trạng thái thu hồi có thể không xuất hiện đồng thời ở mọi nơi.

Các nguồn gây độ trễ:

- Event hoặc message bị trễ, mất hoặc xử lý lặp.
- Cache introspection hoặc denylist chưa hết TTL.
- JWKS hoặc metadata cũ còn được cache.
- Replica database chưa đồng bộ.
- Resource server đang offline hoặc không kết nối được authorization server.
- Token được xác minh cục bộ mà không tra cứu trạng thái.

### 8.1. Xác định mục tiêu thu hồi

Nên định nghĩa mục tiêu rõ ràng, ví dụ:

- Thời gian tối đa để một token bị thu hồi không còn được chấp nhận.
- Thời gian tối đa để session của user bị khóa trên các ứng dụng.
- Thời gian lan truyền revoke event tới mọi region.
- Hành vi khi dịch vụ kiểm tra trạng thái không sẵn sàng.

Mục tiêu phụ thuộc độ nhạy của dữ liệu và mức tác động nếu token tiếp tục được sử dụng.

### 8.2. Cache và thời gian hiệu lực

Cache kết quả introspection giúp giảm tải và độ trễ request, nhưng cache càng lâu thì trạng thái thu hồi càng chậm có hiệu lực. Cần đặt TTL phù hợp với mức rủi ro, giới hạn cache cho token nhạy cảm và có cơ chế invalidate khi nhận revoke event.

Với denylist, resource server phải kiểm tra đủ mới và không bỏ qua lỗi kết nối theo cách vô tình cho phép token đã thu hồi. Có thể dùng cache cục bộ với TTL ngắn nếu chấp nhận được và có đồng bộ sự kiện.

### 8.3. Fail-open và fail-closed

Nếu resource server không thể kiểm tra trạng thái:

- **Fail-closed:** từ chối request khi không xác minh được trạng thái. Bảo mật cao hơn nhưng có thể gây gián đoạn khi authorization server hoặc kho trạng thái gặp sự cố.
- **Fail-open:** tiếp tục chấp nhận token nếu chữ ký và claims hợp lệ. Tăng khả năng sẵn sàng nhưng có thể cho phép token đã thu hồi tiếp tục hoạt động.

Quyết định cần dựa trên mức nhạy cảm của API, loại dữ liệu và khả năng chịu gián đoạn. Một số hệ thống có thể áp dụng khác nhau theo route hoặc scope, thay vì dùng một lựa chọn cho toàn bộ API.

### 8.4. Clock skew và thời hạn

JWT thường có exp và có thể có nbf. Các verifier có thể chấp nhận một khoảng clock skew nhỏ để xử lý lệch đồng hồ. Khoảng này cần được giới hạn, vì nó ảnh hưởng đến thời gian token còn được chấp nhận và thời hạn lưu denylist.

## 9. Quy trình xử lý sự kiện thu hồi

Một quy trình thu hồi nên nhất quán từ khi nhận yêu cầu đến khi xác nhận kết quả.

### Bước 1: Xác định lý do và người yêu cầu

Phân biệt logout bình thường, thay đổi quyền, tài khoản bị khóa, thiết bị mất, credential bị lộ hoặc sự cố bảo mật. Xác minh người yêu cầu có quyền thực hiện hành động.

### Bước 2: Xác định phạm vi credential

Tìm user, session, token family, client, device, tenant, issuer và resource server liên quan. Ưu tiên các định danh nội bộ; không yêu cầu người dùng gửi token thô qua email hoặc ticket.

### Bước 3: Ngăn cấp credential mới

Thu hồi refresh token, vô hiệu hóa client hoặc workload, khóa tài khoản hoặc thay đổi trust policy khi cần. Nếu chỉ thu hồi access token mà refresh token còn hoạt động, token mới có thể được cấp ngay.

### Bước 4: Ghi trạng thái thu hồi

Ghi token ID, token family, session ID hoặc subject version vào kho trạng thái phù hợp. Lưu lý do, actor, thời điểm và correlation ID. Không lưu raw bearer token.

### Bước 5: Phân phối trạng thái

Phát sự kiện tới resource server, gateway, session service, cache và các region. Sự kiện cần có định danh, version hoặc sequence để consumer xử lý lặp an toàn và không áp dụng trạng thái cũ đè lên trạng thái mới.

### Bước 6: Xác minh hiệu lực

Kiểm tra trạng thái tại các resource server quan trọng, thử request bằng credential thử nghiệm đã thu hồi trong môi trường được phép và xác nhận hệ thống từ chối theo chính sách.

### Bước 7: Xử lý client và người dùng

Xóa credential khỏi thiết bị hoặc ứng dụng, yêu cầu đăng nhập lại nếu cần, thông báo cho owner và hỗ trợ khôi phục phiên hợp lệ.

### Bước 8: Lưu bằng chứng và đóng yêu cầu

Ghi thời điểm yêu cầu, thời điểm hoàn tất ở từng thành phần, phạm vi ảnh hưởng, ngoại lệ và người xác nhận. Nếu có độ trễ vượt mục tiêu, mở finding để khắc phục.

## 10. Bảo vệ token ở phía client

Thu hồi là biện pháp giảm thiệt hại sau khi credential bị lộ. Cần giảm khả năng token bị lấy cắp ngay từ đầu.

### 10.1. Ứng dụng web

- Với session cookie, đặt Secure, HttpOnly và SameSite phù hợp.
- Nếu cookie được trình duyệt tự gửi, đánh giá và triển khai CSRF protection cho thao tác thay đổi trạng thái.
- Tránh lưu refresh token dài hạn trong nơi JavaScript có thể đọc nếu kiến trúc có lựa chọn an toàn hơn.
- Cân nhắc Backend for Frontend (BFF) để giữ token phía server và cấp cookie session cho trình duyệt.
- Hạn chế token trong URL, vì URL có thể xuất hiện trong history, log và referrer.
- Không ghi token vào console, analytics hoặc crash report.

### 10.2. Ứng dụng di động và desktop

- Dùng kho lưu trữ credential an toàn của nền tảng.
- Hạn chế token trong bộ nhớ và tránh ghi vào file/log không được bảo vệ.
- Dùng PKCE cho luồng authorization code phù hợp.
- Xử lý logout và thu hồi khi thiết bị bị mất hoặc tài khoản bị khóa.
- Có thể gắn phiên với thiết bị hoặc yêu cầu xác thực lại cho hành động nhạy cảm.

### 10.3. Workload và service-to-service

- Ưu tiên credential ngắn hạn và workload identity thay cho secret dài hạn.
- Giới hạn audience, scope và quyền của token.
- Không nhúng token vào image, source code hoặc cấu hình được commit.
- Dùng secret manager và cơ chế rotation.
- Thu hồi token, service account hoặc trust khi workload ngừng hoạt động.

## 11. Ràng buộc token với người nhận hoặc client

Bearer token có thể được sử dụng bởi bất kỳ ai sở hữu token. Vì vậy, nếu token bị sao chép, kẻ tấn công có thể dùng lại trong thời hạn hiệu lực.

Một số cơ chế ràng buộc token với client hoặc khóa:

- **Mutual TLS (mTLS):** resource server xác minh client certificate và có thể ràng buộc access token với chứng thư tương ứng.
- **DPoP:** client chứng minh sở hữu khóa riêng khi sử dụng token trong các request được hỗ trợ.
- **Sender-constrained token:** token chỉ được chấp nhận khi request có bằng chứng sở hữu khóa hoặc chứng thư đã ràng buộc.

Các cơ chế này làm giảm giá trị của token bị đánh cắp riêng lẻ, nhưng không thay thế revocation. Nếu thiết bị hoặc khóa riêng bị xâm phạm, cần thu hồi binding, credential và các token liên quan.

## 12. Session logout và token revocation

Người dùng thường hiểu nút Logout là đã kết thúc mọi quyền truy cập. Trên thực tế, cần phân biệt:

- Logout ở ứng dụng: xóa hoặc vô hiệu session của ứng dụng đó.
- Logout ở IdP: kết thúc phiên đăng nhập tại nhà cung cấp danh tính.
- OAuth token revocation: yêu cầu authorization server thu hồi token.
- OIDC logout: thông báo hoặc kết thúc phiên RP/OP theo cơ chế được hỗ trợ.
- Thu hồi refresh token: ngăn xin access token mới.
- Thu hồi access token: làm resource server ngừng chấp nhận token hiện tại nếu cơ chế hỗ trợ.

Một nút logout có thể cần thực hiện nhiều bước theo kiến trúc. Nếu access token dạng JWT còn hiệu lực và API không kiểm tra trạng thái, logout ở trình duyệt chỉ xóa token phía client; bản sao token bị đánh cắp vẫn có thể dùng đến khi hết hạn.

## 13. Inventory cho token và cơ chế thu hồi

Tổ chức cần biết loại token nào tồn tại, ai phát hành, ai sử dụng, nơi xác minh và cách thu hồi.

### 13.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Token class | Access, refresh, ID, session, workload hoặc API key |
| Issuer | Hệ thống phát hành |
| Subject / owner | Người dùng, client hoặc workload |
| Client ID | Ứng dụng được cấp token |
| Audience | Resource server được phép nhận |
| Scope / permissions | Quyền được cấp |
| Token format | Opaque hoặc JWT |
| Token identifier | jti, token handle hoặc hash tham chiếu; không lưu raw token |
| Session / family ID | Liên kết token với phiên hoặc chuỗi refresh |
| Issued at / expiry | Thời điểm phát hành và hết hạn |
| Storage location | Hệ thống giữ token hoặc trạng thái tham chiếu |
| Validation method | Local JWT validation, introspection hoặc session lookup |
| Revocation method | RFC 7009, denylist, family revoke, version hoặc session registry |
| Propagation target | Gateway, API, region, cache và session service |
| Owner | Nhóm chịu trách nhiệm |
| Review / evidence | Ngày rà soát và kết quả kiểm thử |

### 13.2. Ví dụ bản ghi token policy

Ví dụ YAML minh họa chính sách, không chứa giá trị token:

~~~yaml
token_class: refresh_token
issuer: authorization-service
client_id: customer-portal
subject_type: user
storage: server_side_token_store
rotation: enabled
reuse_detection: enabled
revocation:
  scope: token_family
  endpoint: oauth_revocation
  on_reuse: revoke_family
access_token:
  format: jwt
  lifetime_minutes: 10
  validation: signature_and_claims
  revocation_check: denylist
owner: identity-platform-team
status: active
~~~

Ví dụ chỉ nhằm minh họa cách mô tả policy. Thời hạn và cơ chế thực tế cần dựa trên threat model, khả năng vận hành và yêu cầu nghiệp vụ.

## 14. Kiểm thử token revocation

Kiểm thử cần chứng minh token bị thu hồi không còn được chấp nhận trong thời gian mục tiêu và refresh token không thể cấp credential mới.

### 14.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Single token | Thu hồi một token cụ thể | Token đó bị từ chối theo chính sách |
| Refresh token | Thu hồi refresh token | Không thể xin access token mới |
| Token family | Thu hồi family | Token thuộc family không thể tiếp tục refresh |
| Reuse detection | Dùng lại refresh token đã rotation | Phát hiện reuse và xử lý family theo policy |
| User-wide | Thu hồi mọi phiên của user | Các session và refresh token liên quan bị vô hiệu |
| Client-wide | Credential của client bị lộ | Client không thể tiếp tục xin token theo credential cũ |
| Device | Thu hồi thiết bị | Token/session gắn với thiết bị bị vô hiệu |
| JWT denylist | Dùng JWT có jti đã thu hồi | Resource server từ chối |
| Introspection | Token đã thu hồi được introspect | Trạng thái inactive |
| Cache | Revoke event được phát khi cache còn hiệu lực | Cache được invalidate hoặc hết hạn trong mục tiêu |
| Multi-region | Thu hồi từ một region | Các region khác nhận trạng thái trong SLA |
| Logout | Người dùng logout | Session và token được xử lý theo hợp đồng logout |
| Failure mode | Introspection hoặc revoke store không sẵn sàng | Hành vi fail-open/closed đúng policy |
| Expiry | Token đã hết hạn | Từ chối dù không có bản ghi revoke |

### 14.2. Đo thời gian thu hồi

Ghi ít nhất các mốc:

- Thời điểm nhận yêu cầu thu hồi.
- Thời điểm authorization server cập nhật trạng thái.
- Thời điểm event được phát.
- Thời điểm từng resource server nhận event.
- Thời điểm token bắt đầu bị từ chối ở từng vùng.

Từ đó tính thời gian thu hồi thực tế và so sánh với SLA. Chỉ kiểm tra rằng endpoint revocation trả HTTP success là chưa đủ.

### 14.3. Kiểm thử không gây ảnh hưởng

Thực hiện với token, user, client và tenant thử nghiệm. Không dùng token production hoặc thu hồi credential thật nếu không có phê duyệt và kế hoạch khôi phục phù hợp.

## 15. Giám sát và ứng phó khi token bị lộ

Khi token có dấu hiệu bị lộ, cần hành động nhanh nhưng có phạm vi:

1. Xác định loại token, issuer, subject, client, audience, scope và thời hạn.
2. Tìm session hoặc token family liên quan.
3. Thu hồi refresh token và credential có thể tạo token mới.
4. Thu hồi access token hoặc đưa token ID vào denylist nếu cơ chế hỗ trợ.
5. Thu hồi session và credential ở client hoặc thiết bị liên quan.
6. Kiểm tra log resource server để xác định hoạt động sau thời điểm nghi lộ.
7. Đánh giá dữ liệu và hành động mà token có thể truy cập.
8. Nếu secret client hoặc khóa ký bị lộ, đánh giá phạm vi ảnh hưởng rộng hơn và thực hiện rotation/revocation.
9. Phát hiện các token hoặc phiên mới được tạo từ credential bị xâm phạm.
10. Xác nhận trạng thái thu hồi ở các region và lưu bằng chứng.

### 15.1. Log và dữ liệu cần giữ

Nên ghi:

- Token ID hoặc hash tham chiếu.
- Subject, client ID, issuer và audience.
- Scope hoặc nhóm quyền ở dạng phù hợp.
- Thời điểm phát hành, hết hạn và thu hồi.
- Actor yêu cầu thu hồi và lý do.
- Token family/session/device liên quan.
- Trạng thái phân phối tới resource server.
- Kết quả request bị từ chối sau thu hồi.

Không ghi raw bearer token, refresh token, authorization code, private key hoặc client secret. Nếu cần điều tra token bị lộ, dùng định danh hoặc hash được tạo theo quy trình an toàn.

### 15.2. Chỉ số theo dõi

- Thời gian trung vị và phân vị cao để thu hồi token trên mọi region.
- Tỷ lệ revoke event được xử lý thành công.
- Số token hoặc session còn hoạt động sau khi user bị khóa.
- Số refresh token reuse được phát hiện.
- Số client credential hoặc signing key cần thu hồi khẩn cấp.
- Tỷ lệ resource server có kiểm tra trạng thái phù hợp.
- Số lỗi introspection và denylist lookup.
- Số ngoại lệ fail-open và thời gian tồn tại.

## 16. Những sai lầm thường gặp

- **Cho rằng JWT có thể thu hồi tự động:** chữ ký hợp lệ vẫn có thể được chấp nhận đến khi hết hạn nếu không có kiểm tra trạng thái.
- **Chỉ thu hồi access token:** refresh token còn hiệu lực có thể tạo token mới.
- **Chỉ xóa token phía client:** bản sao token bị đánh cắp vẫn có thể được sử dụng.
- **Nhầm logout với revoke toàn hệ thống:** session IdP, session ứng dụng và API token có vòng đời riêng.
- **Cache trạng thái quá lâu:** resource server tiếp tục chấp nhận token đã bị thu hồi.
- **Không đồng bộ giữa các region:** một API đã từ chối nhưng API khác vẫn chấp nhận.
- **Không xử lý refresh token reuse:** token cũ bị dùng lại nhưng family vẫn hoạt động.
- **Lưu raw token trong log hoặc ticket:** tạo thêm nơi có thể làm lộ credential.
- **Dùng key rotation như biện pháp thu hồi từng token:** thay khóa có thể ảnh hưởng diện rộng nhưng không nhất thiết vô hiệu token nếu khóa cũ còn được tin.
- **Không kiểm tra kết quả ở resource server:** chỉ dựa vào phản hồi của authorization server.
- **Không xác định fail-open/fail-closed:** khi kho revoke không sẵn sàng, hành vi thực tế có thể khác mong đợi.
- **Không có owner cho revocation:** không rõ ai chịu trách nhiệm khi cần thu hồi khẩn cấp.

## 17. Checklist thiết kế và vận hành

Trước khi đưa cơ chế token vào production, hãy kiểm tra:

- [ ] Loại token, issuer, audience, subject và quyền được định nghĩa rõ.
- [ ] Access token và refresh token có vòng đời riêng.
- [ ] Có cơ chế thu hồi phù hợp với opaque token hoặc JWT.
- [ ] Refresh token được lưu an toàn và rotation được cân nhắc.
- [ ] Có phát hiện reuse và chính sách thu hồi token family.
- [ ] Có thể thu hồi theo token, session, user, client, device hoặc workload khi cần.
- [ ] Resource server biết cách kiểm tra trạng thái và xử lý cache.
- [ ] Mục tiêu thời gian thu hồi được định nghĩa và đo lường.
- [ ] Revoke event được phân phối đáng tin cậy tới mọi region.
- [ ] Fail-open/fail-closed được quyết định theo rủi ro.
- [ ] Logout xử lý session và credential theo đúng hợp đồng.
- [ ] Token không xuất hiện trong URL, log, analytics hoặc ticket.
- [ ] Client và workload lưu credential trong nơi phù hợp.
- [ ] Có quy trình ứng phó token, client secret hoặc signing key bị lộ.
- [ ] Có kiểm thử thu hồi thực tế tại resource server.
- [ ] Inventory có owner, phương thức revoke, bằng chứng và ngày review.

## 18. Ví dụ thực hành: thu hồi refresh token bị nghi lộ

Giả sử hệ thống phát hiện refresh token của một tài khoản được sử dụng từ một client hoặc vị trí bất thường. Quy trình có thể gồm:

1. Xác định subject, client ID, session ID và token family bằng metadata an toàn.
2. Đối chiếu log để xác nhận token có dấu hiệu bị sao chép hoặc sử dụng đồng thời.
3. Thu hồi refresh token hiện tại hoặc toàn bộ family theo mức độ tin cậy của sự cố.
4. Ngăn client dùng credential cũ để xin token mới.
5. Đưa access token liên quan vào denylist hoặc kiểm tra trạng thái tập trung nếu hệ thống hỗ trợ.
6. Phát revoke event tới gateway và resource server.
7. Thu hồi session của thiết bị liên quan và yêu cầu người dùng xác thực lại trên thiết bị hợp lệ.
8. Kiểm tra các request đã được thực hiện bằng token sau thời điểm nghi lộ.
9. Xác nhận token bị từ chối ở mọi region trong thời gian mục tiêu.
10. Ghi lại nguyên nhân, phạm vi, hành động, owner và bằng chứng hoàn tất.

Nếu hệ thống chỉ dùng JWT tự xác minh với thời hạn dài, refresh token bị thu hồi không đủ để chặn access token đã phát hành. Khi đó cần dùng cơ chế kiểm tra trạng thái bổ sung hoặc chờ access token hết hạn trong khi áp dụng các biện pháp giảm thiểu khác.

## 19. Tự kiểm tra

1. Token revocation khác token expiration ở điểm nào?
2. Vì sao thu hồi refresh token không nhất thiết làm access token JWT hiện tại mất hiệu lực ngay?
3. Opaque token và JWT có những lựa chọn revocation khác nhau như thế nào?
4. Token family và refresh token rotation giúp phát hiện reuse ra sao?
5. Vì sao cache introspection có thể làm chậm hiệu lực thu hồi?
6. Khi một user bị khóa, cần xử lý những session và credential nào?
7. Vì sao phải xác minh trạng thái thu hồi trực tiếp ở resource server?

Token revocation giúp kết thúc quyền truy cập trước khi token hết hạn, nhưng hiệu quả phụ thuộc vào cách token được xác minh và trạng thái thu hồi được phân phối. Một thiết kế tốt quản lý riêng access token, refresh token và session; hỗ trợ thu hồi theo phạm vi; bảo vệ token ở client; đo độ trễ ở mọi resource server; và có quy trình ứng phó khi credential bị lộ. Khi inventory, owner và bằng chứng được duy trì, tổ chức có thể giới hạn thời gian và phạm vi lạm dụng token.
