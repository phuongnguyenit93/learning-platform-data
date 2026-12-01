# JWT authorization grant và điều kiện thiết lập tin cậy

## Mục tiêu và phạm vi

Một dịch vụ đã có JWT do hệ thống danh tính A phát hành và cần gọi API thuộc miền B. Chép JWT đó sang B chưa chắc hợp lệ: B có issuer, audience, người dùng và chính sách quyền riêng. **JWT Authorization Grant** cho phép một client trình JWT assertion tới authorization server để xin access token, nhưng chỉ hoạt động an toàn khi các bên đã thiết lập quan hệ tin cậy rõ ràng.

Điều cần chứng minh không chỉ là “chữ ký đúng”. B còn phải biết ai được phép phát biểu về subject, assertion có dành cho B không, client nào được sử dụng quan hệ đó và token đầu ra được mang quyền gì.

Sau bài này, bạn có thể:

- Giải thích vai trò của JWT assertion trong authorization grant.
- Phân biệt grant assertion với JWT dùng để xác thực client.
- Xác định các điều kiện về issuer, khóa, audience, subject, thời gian và replay.
- Thiết kế trust theo client, IdP và realm thay vì chấp nhận mọi JWT có chữ ký.
- Kiểm soát scope, audience và quyền ở token đầu ra.
- Kiểm chứng các trường hợp từ chối trước khi sử dụng xuyên miền hoặc xuyên tenant.

Nội dung thuộc chương **Tính năng nâng cao**, áp dụng cho Keycloak làm nền tảng danh tính tập trung với OIDC, federation, người dùng, role/group, phân quyền và nhiều tenant. Ví dụ độc lập ngôn ngữ/framework ứng dụng. Cấu hình và trạng thái tính năng phải được đối chiếu đúng release đang dùng.

## 1. JWT Authorization Grant giải quyết điều gì?

### 1.1. Một assertion là đầu vào cho quyết định cấp token

Framework assertion của OAuth phân biệt việc dùng assertion làm authorization grant với dùng assertion để xác thực client. JWT profile mô tả cách mang dữ liệu đó trong JWT; xem [RFC 7521](https://www.rfc-editor.org/rfc/rfc7521) và [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523).

Trong grant đang học, client gửi:

```text
grant_type = urn:ietf:params:oauth:grant-type:jwt-bearer
assertion  = <JWT assertion>
scope      = <scope yeu cau, neu co>
```

Assertion là bằng chứng theo trust đã thỏa thuận, không phải lệnh bắt authorization server phải cấp mọi quyền ghi trong payload.

### 1.2. Các bên tham gia

| Bên | Trách nhiệm |
|---|---|
| Issuer A | Phát hành và ký assertion đúng subject, đích nhận và policy |
| Requester client | Lấy assertion hợp lệ, bảo vệ nó và gửi yêu cầu bằng danh tính client được phép |
| Keycloak B | Kiểm tra client, trust, assertion, liên kết danh tính và policy cấp token |
| API thuộc B | Kiểm tra access token đầu ra và thực thi quyền trên tài nguyên |
| Người vận hành trust | Quản lý issuer, khóa, liên kết, giới hạn và thu hồi quan hệ |

Client có thể là thành phần nhận assertion từ một quy trình hợp lệ khác; không mặc định nó sở hữu khóa ký của issuer. Cách lấy assertion tại A phải được thiết kế và kiểm chứng riêng.

```mermaid
sequenceDiagram
    participant A as Issuer A
    participant C as Requester client
    participant B as Keycloak B
    participant API as API thuộc B
    A-->>C: Assertion ký cho B theo trust
    C->>B: Xác thực client + JWT authorization grant
    B->>B: Kiểm tra assertion, subject link và policy
    B-->>C: Access token của B nếu đạt
    C->>API: Access token của B
    API->>API: Kiểm tra token và quyền tài nguyên
```

Không có bước browser consent/MFA tại B trong sơ đồ này. Điều kiện nghiệp vụ nào cần sự tham gia trực tiếp của người dùng phải được giải quyết bằng luồng phù hợp, hoặc bằng chính sách tin cậy assurance được thiết kế rõ.

## 2. Phân biệt với các cơ chế tên gần nhau

### 2.1. Grant assertion và client assertion

| Cơ chế | Câu hỏi trả lời | Tham số chính |
|---|---|---|
| JWT Authorization Grant | Dựa trên bằng chứng nào để cấp access token cho subject theo trust? | `grant_type=...jwt-bearer`, `assertion` |
| JWT client authentication | Client gọi token endpoint là ai? | `client_assertion_type`, `client_assertion` |
| Client credentials grant | Client xin token theo danh tính/quyền của chính nó | `grant_type=client_credentials` |
| Token exchange | Chuyển một token đầu vào sang token khác theo cơ chế exchange | `grant_type=...token-exchange`, `subject_token` |

RFC 7523 định nghĩa cả hai vai trò của JWT. Chúng có thể xuất hiện trong cùng một yêu cầu nếu cơ chế xác thực client được cấu hình dùng JWT, nhưng đó vẫn là hai mục đích và hai tập kiểm tra khác nhau.

Không đặt assertion về người dùng vào `client_assertion` rồi kỳ vọng nó tự trở thành grant. Không coi việc client đã xác thực thành công là bằng chứng subject đã được chấp nhận.

### 2.2. Một token có định dạng JWT chưa chắc dùng được

Access token, ID token và một assertion chuyên dụng có thể đều là JWT, nhưng khác recipient và ý nghĩa. Một token cho ứng dụng X không tự trở thành bằng chứng cấp token tại B.

Hướng dẫn JWT BCP yêu cầu tránh nhầm mục đích giữa các loại JWT và kiểm tra issuer, subject, audience, thuật toán theo ngữ cảnh; xem [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725).

Không lấy một ID token từ browser rồi thử vào mọi authorization server. Nếu một provider có cách tích hợp đặc thù, phải đánh giá và cấu hình đúng profile của provider đó, không suy thành quy tắc chung.

### 2.3. Không đồng nhất với mọi loại token exchange

Keycloak có tài liệu riêng cho Standard Token Exchange và các giới hạn theo release; xem [Configuring and using token exchange](https://www.keycloak.org/securing-apps/token-exchange). Không mặc định đổi từ `subject_token` sang `assertion` là giữ nguyên mọi hành vi của một đường exchange cũ.

Tương tự, các cơ chế identity assertion/identity chaining mở rộng có đặc tả và tính năng riêng. Tên gần giống không chứng minh cùng trạng thái hỗ trợ, request parameters hoặc mô hình quyền.

## 3. Trust là một chính sách có phạm vi

### 3.1. “Tin issuer” phải nói rõ tin điều gì

Một trust agreement nên trả lời:

```text
Issuer chính xác nào được chấp nhận?
Ai kiểm soát khóa và cơ chế phát hành assertion?
Client nào được trình assertion từ issuer đó?
Subject nào có thể được đại diện và ánh xạ thế nào?
Assertion phải dành cho authorization server nào?
Thời hạn, clock skew và chống replay ra sao?
Scope/audience/quyền đầu ra tối đa là gì?
Ai có thể sửa hoặc thu hồi trust?
Làm sao kiểm chứng khi khóa xoay hoặc nguồn gặp sự cố?
```

Một issuer hợp lệ về chữ ký vẫn có thể ngoài phạm vi trust của client hoặc tenant đang gọi. Ví dụ, issuer dành cho đối tác A không được tự tạo quyền cho người dùng thuộc đối tác B chỉ bằng việc đặt một claim tenant khác.

### 3.2. Mẫu ma trận thiết kế

| Thành phần | Ví dụ chính sách giả định |
|---|---|
| Issuer | `https://issuer-a.example.test` |
| Realm nhận | `resource-domain` trên Keycloak B |
| Requester | Backend confidential `orders-bridge` |
| Subject | ID bất biến ở A đã được liên kết tới user đúng ở B |
| Audience assertion | Issuer identifier của realm B đã chốt |
| Quyền tối đa | Chỉ luồng đọc đơn hàng được duyệt |
| Thời gian | Cửa sổ ngắn đã chọn và kiểm chứng |
| Replay | Assertion ID duy nhất và cơ chế one-time phù hợp |
| Quản trị | Chủ trust ở hai bên, revision và quy trình thu hồi |

Đây là mẫu quyết định, không phải schema cấu hình Keycloak. Mọi giá trị nhạy cảm như private key/client secret phải được quản lý trong nguồn riêng có quyền phù hợp.

## 4. Các điều kiện cấu hình đặc thù ở Keycloak

Theo hướng dẫn hiện hành, requester là confidential client; phải bật JWT Authorization Grant ở client và IdP, cùng allowlist IdP cho client. `sub` là ID bên ngoài, user local cần liên kết IdP từ trước. Trust dùng OIDC IdP hoặc loại JWT Authorization Grant. Xem [Keycloak JWT Authorization Grant](https://www.keycloak.org/securing-apps/jwt-authorization-grant).

Tài liệu phát hành ghi JWT Authorization Grant được chuyển từ preview sang supported ở Keycloak 26.6; xem [Keycloak 26.6.0 released](https://www.keycloak.org/2026/04/keycloak-2660-released). Điều này là mốc lịch sử, không thay việc đối chiếu release, provider và cấu hình mà tổ chức thực sự dùng.

### 4.1. Phía client

Đối chiếu capability và allowlist của client bằng hướng dẫn đúng release.

Chỉ cấp cho client cần sử dụng. Nếu backend phục vụ nhiều tenant, không gom mọi IdP vào allowlist rồi chỉ dựa vào một trường tenant do request tự khai để phân cách.

Confidential client phải bảo vệ credential/khóa xác thực của nó. Không đưa secret của client vào SPA/mobile app như một cách làm ứng dụng trở thành confidential. Nếu kiến trúc cần backend trung gian, backend phải có trách nhiệm bảo vệ cả danh tính client và assertion.

### 4.2. Phía IdP/trust

Xác định issuer và nguồn public key/JWKS được quản lý; chọn thuật toán, thời gian, skew và reuse theo thiết kế. Giá trị hiệu lực phải được kiểm tra ở đúng release.

Không bật grant chỉ vì đã có IdP dùng cho browser login. Đây là thêm một đường cấp token không tương tác và cần một quyết định quyền riêng.

Hãy kiểm tra từng cặp client–IdP được phép, thay vì chỉ thử một request hợp lệ rồi kết luận toàn realm an toàn.

### 4.3. Phía user link

Một liên kết cần nối đúng danh tính ngoài với user local có thẩm quyền. Không thay nó bằng so sánh email hoặc username tùy tiện.

Hai issuer có thể dùng cùng chuỗi `sub` cho hai người khác nhau. Một email có thể đổi, tái cấp hoặc chưa được kiểm chứng theo mức tổ chức yêu cầu. Vì vậy, quản lý liên kết phải giữ cả nguồn issuer/provider và định danh subject đúng ngữ nghĩa.

Nếu chưa có link, cần hoàn thành quy trình provisioning/linking đã thiết kế. Không tự cấp user mới hoặc tự nối tới một tài khoản quyền cao chỉ để request grant thành công.

## 5. Kiểm tra assertion theo từng lớp

### 5.1. Issuer và khóa

`iss` phải khớp nguồn tin cậy đã cấu hình. Public key chỉ có ý nghĩa khi biết nó thuộc issuer nào và được lấy từ đâu.

Với JWKS, bảo vệ đường lấy khóa: endpoint được quản lý, TLS/trust đúng và policy cập nhật phù hợp. Không nhận một URL khóa tùy ý trong request rồi coi khóa tại URL đó là bằng chứng tin cậy.

`kid` giúp chọn khóa trong nguồn đã tin cậy; nó không tự xác nhận issuer. Việc decode JWT thấy `alg`/`kid` chưa phải xác minh chữ ký.

Chọn tập thuật toán phù hợp policy và khả năng hỗ trợ, kiểm tra tính nhất quán với loại khóa. Không nhận `alg=none` cho đường assertion có yêu cầu chữ ký này. Không mở rộng thuật toán chỉ để làm một request thử hết lỗi.

### 5.2. Audience và địa chỉ đích

Audience xác định nơi assertion được phép sử dụng. Nó khác audience của access token cuối cùng dành cho API.

RFC 10070, công bố tháng 11/2026, cập nhật RFC 7523: authorization grant có thể nhận diện authorization server bằng issuer identifier hoặc token endpoint URL; client authentication có yêu cầu audience riêng chặt hơn. Xem [RFC 10070, phần cập nhật RFC 7523](https://datatracker.ietf.org/doc/html/rfc10070#section-4).

Keycloak hiện yêu cầu audience assertion chỉ có một giá trị cho grant này. Ví dụ trong bài chọn issuer identifier của realm B. Không dùng URL nội bộ của một pod chỉ vì request đi qua pod đó; giá trị phải đúng định danh đã chốt giữa các bên.

Đối chiếu hostname/proxy và metadata của môi trường. Một assertion dành cho staging hoặc realm khác phải bị từ chối ở production/realm hiện tại.

### 5.3. Subject và trạng thái danh tính

Kiểm tra subject theo trust, liên kết và policy local. “Issuer nói user là U” chưa đồng nghĩa user đó được làm mọi việc ở B.

Cần thử tình huống user bị vô hiệu hóa, liên kết bị xóa hoặc quyền local đã bị thu hồi. Đừng giả định trạng thái ở A và B luôn đồng bộ tức thời; phải biết nguồn nào là thẩm quyền cho từng quyết định.

Nếu nghiệp vụ yêu cầu MFA hoặc mức assurance nhất định ở A, xác định claim/profile và chính sách kiểm tra tương ứng. Grant không tự chạy lại flow browser MFA ở B. Việc tin một claim assurance còn đòi hỏi biết issuer đã tạo nó theo quy tắc nào.

### 5.4. Thời gian và replay

Các claim `exp`, cùng `nbf`/`iat` khi được dùng, xác định cửa sổ chấp nhận theo profile/policy. Thời gian ngắn giúp giảm cửa sổ lộ assertion nhưng không thay kiểm soát truy cập và chống replay.

Nếu chọn policy assertion dùng một lần, phải xác định assertion ID, cơ chế phát hiện sử dụng lại và cửa sổ cần giữ trạng thái. Đừng coi sự có mặt của `jti` tự làm token one-time: cần cơ chế ghi nhận/kiểm tra và phạm vi hoạt động phù hợp.

Thử replay trên các node và sau các tình huống chuyển trạng thái mà topology cần hỗ trợ. Không tự hứa bảo vệ còn giữ nguyên qua restart/failover khi chưa có căn cứ và kết quả kiểm chứng.

## 6. Ví dụ request và claims

### 6.1. Claims minh họa

```json
{
  "iss": "https://issuer-a.example.test",
  "sub": "external-user-742",
  "aud": "https://sso-b.example.test/realms/resource-domain",
  "iat": 1796025600,
  "exp": 1796025720,
  "jti": "assertion-example-unique-742",
  "scope": "orders.read"
}
```

Các giá trị thời gian/ID là dữ liệu giả để đọc cấu trúc, không dùng nguyên vào request thật. Issuer phải tạo thời gian và ID mới theo policy; một assertion đã hết hạn hoặc đã sử dụng không được tái chế chỉ để lặp bài thử.

Header minh họa:

```json
{
  "alg": "ES256",
  "kid": "issuer-a-signing-example"
}
```

Thuật toán và khóa phải được hai bên hỗ trợ và phê duyệt. JSON chưa ký không phải assertion. Client không được tự sửa `aud`, `sub` hay scope rồi coi chữ ký cũ còn giá trị; cũng không ký lại bằng khóa client và nhận mình là issuer A nếu trust không cho phép.

### 6.2. Yêu cầu tới token endpoint

```http
POST /realms/resource-domain/protocol/openid-connect/token HTTP/1.1
Host: sso-b.example.test
Authorization: Basic <base64-client-id-va-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=<JWT-da-ky-va-url-encode>&scope=orders.read
```

Đây là mẫu request trên HTTPS với placeholder, không phải credential chạy được. Basic ở ví dụ là một lựa chọn xác thực client theo cấu hình; base64 của Basic không phải mã hóa bảo mật và TLS vẫn cần thiết. Không ghi Authorization header hoặc assertion thật vào log/chia sẻ.

Nếu client dùng phương thức khác được hỗ trợ, thay phần xác thực đúng theo cấu hình. Phần `assertion` của authorization grant vẫn có vai trò riêng.

### 6.3. Kết quả cần kiểm tra

Khi được chấp nhận, Keycloak cấp access token theo policy ở B. Hướng dẫn hiện hành nêu grant này không cấp refresh token và tạo transient session.

Không viết client dựa trên kỳ vọng sẽ có refresh token để dùng lâu dài. Muốn xin token sau này phải có cơ chế lấy assertion mới hợp lệ và được phép, hoặc chọn luồng khác phù hợp nghiệp vụ.

Kiểm tra token đầu ra về issuer, subject local, audience, scope/role và thời hạn. Sau đó thử API đích. Token được cấp thành công chưa chứng minh API đã thực thi đúng tenant hoặc quyền trên từng đối tượng.

## 7. Chặn việc mở rộng quyền ngoài ý định

### 7.1. Xác thực assertion khác quyết định quyền

Một issuer có thể xác nhận subject đúng nhưng không được phép quyết định mọi role tại B. Thiết kế phải chỉ rõ claim nào dùng cho danh tính, claim nào dùng để giới hạn quyền và claim nào không được tin làm nguồn quyền.

Ví dụ assertion chỉ phục vụ đọc đơn hàng. Nếu default client scopes/mappers hoặc role mappings tại B làm token có thêm quyền ghi, việc JWT hợp lệ không khiến kết quả đó phù hợp thiết kế.

Cần đối chiếu các nguồn có thể ảnh hưởng token: quyền local, client scope, mapper, default scope, requested scope, audience và policy liên quan. Không mặc định external `scope` tự động là trần quyền nếu chưa có cơ chế enforcement.

### 7.2. Policy cần được cấu hình và kiểm chứng

Khi dùng policy để giới hạn scope hoặc kiểm tra claim, xác minh các điều kiện nào thực sự áp dụng cho client/IdP/request của bạn.

Không chỉ thấy tên một policy tồn tại rồi kết luận mọi request đều bị giới hạn. Thử một requested scope ngoài tập được phép và một claim bắt buộc bị thiếu; kết quả phải là từ chối theo thiết kế.

Với audience đầu ra, bảo đảm token chỉ dành cho API được phê duyệt. Assertion `aud=B` không tự có nghĩa access token đầu ra phải được tất cả API trong B chấp nhận.

### 7.3. Mẫu ràng buộc tư duy

Có thể mô tả ý định bằng:

```text
Quyền được cấp
không vượt phạm vi mà trust cho issuer/client/subject
và policy local cho phép
và tài nguyên đích chấp nhận theo thiết kế.
```

Đây là yêu cầu kiến trúc, không phải công thức Keycloak tự áp cho mọi claim. Phải chuyển ý định thành cấu hình, mapper/policy phù hợp và các phép thử quyền cụ thể.

## 8. Ngoại lệ tương thích cần đánh giá riêng

### 8.1. Custom audience không phải cách sửa mặc định

Một số tích hợp đòi audience khác profile trong ví dụ. Nếu thiết kế cần ngoại lệ, phải đánh giá đó là một thay đổi phạm vi tin cậy.

Trước khi dùng ngoại lệ, ghi vì sao token đó không thể được phát hành cho audience chuẩn, client/IdP nào được phép, và điều gì ngăn token dùng cho một ứng dụng khác bị chuyển sang cấp quyền tại B.

Không thêm mọi audience đang thấy vào danh sách hợp lệ. Đó là mở rộng trust, không chỉ là đổi một chuỗi để request thành công.

### 8.2. Reuse là thay đổi cửa sổ rủi ro

Cho phép cùng assertion được dùng lại có thể đáp ứng một giới hạn provider nhưng làm thay đổi khả năng replay. Phải xét lifetime, client authentication, bảo vệ vận chuyển/lưu trữ và khả năng thu hồi.

Không tắt chống reuse chỉ để client retry không cần quản lý assertion mới. Khi request timeout, cần xử lý kết quả bất định theo cơ chế đã thiết kế; retry vô hạn cùng bearer assertion không phải quy tắc an toàn chung.

### 8.3. Không suy từ một provider ra mọi provider

Một ID token từ provider có profile riêng không tạo ra quyền nhận mọi ID token làm assertion. Mỗi trust phải chỉ rõ issuer, audience, subject-link, lifetime và giới hạn tương thích.

Nếu provider không cung cấp claim hoặc hành vi mà policy bắt buộc yêu cầu, cần đổi thiết kế, bổ sung cơ chế phù hợp hoặc không chấp nhận trust đó. Không tự điền giá trị claim ở phía requester sau khi token đã được ký.

## 9. Vận hành khóa, trust và thu hồi

### 9.1. Rotation cần thử trước

Kế hoạch đổi khóa cần biết thời điểm issuer bắt đầu ký bằng khóa mới, thời gian key distribution/cache và thời gian assertion cũ còn được chấp nhận theo policy.

Thử các trường hợp `kid` chưa thấy, JWKS không truy cập được, khóa không còn tin cậy và nhiều node xử lý request. Không dùng lỗi lấy JWKS làm lý do chấp nhận assertion chưa xác minh.

Khóa ký assertion của A và credential xác thực client ở B có vòng đời khác nhau. Đổi một bên không tự thay toàn bộ quan hệ tin cậy.

### 9.2. Thu hồi trust và access token đầu ra

Tắt một client/IdP hoặc gỡ quan hệ trust có thể ngăn những lần cấp token tiếp theo theo cơ chế cấu hình. Nó không tự sửa token đã gửi tới API.

Nếu cần ngăn token đầu ra đã phát hành, phải xét nơi API kiểm tra token, lifetime, cơ chế revoke/trạng thái và cache/trust của bên nhận. Không hứa một thao tác tắt grant làm mọi API xác minh JWT cục bộ thu hồi tức thời.

Quy trình xâm phạm cần xét khóa issuer, client credential, subject-link, quyền local và access token đã cấp trong cửa sổ ảnh hưởng.

### 9.3. Quan sát đủ để điều tra

Giữ metadata phù hợp: thời gian, realm/client/IdP, kết quả, mã lỗi được chuẩn hóa và tham chiếu liên kết khi được phép. Theo dõi lỗi signature, audience, subject-link, thời gian và replay theo khả năng nguồn dữ liệu.

Không log assertion/access token nguyên vẹn, private key hoặc secret. Cũng không coi mọi mô tả lỗi là hợp đồng ổn định; kiểm tra schema/event của release và giảm dữ liệu nhạy cảm trước khi chuyển tới SIEM.

Admin changes với trust, key source, allowlist và policy cần có chủ sở hữu/audit phù hợp. Một thay đổi nhỏ ở audience hoặc mapper có thể mở rộng phạm vi quyền đáng kể.

## 10. Ma trận kiểm thử điều kiện tin cậy

| Tình huống | Kỳ vọng theo thiết kế |
|---|---|
| Client, issuer, subject-link và assertion đúng | Chỉ cấp token trong phạm vi đã chọn |
| Client không được phép dùng IdP đó | Từ chối |
| Chữ ký sai hoặc khóa ngoài nguồn tin cậy | Từ chối |
| Issuer khác dù dùng tên subject giống nhau | Từ chối nếu không có trust riêng |
| Audience sai realm/môi trường | Từ chối |
| Nhiều audience ngoài profile Keycloak chấp nhận | Từ chối |
| Hết hạn, chưa có hiệu lực hoặc lệch thời gian ngoài policy | Từ chối |
| Thiếu ID hoặc replay khi yêu cầu one-time | Từ chối theo policy |
| Subject chưa liên kết hoặc link bị thay trái policy | Không ánh xạ sang tài khoản khác để cấp quyền |
| Scope yêu cầu vượt trần đã thiết kế | Từ chối hoặc giới hạn đúng cơ chế đã chọn |
| User/quyền local đã bị thu hồi | Không tiếp tục cấp khả năng ngoài policy |
| Key rotation/JWKS lỗi | Hành vi đúng policy, không bỏ xác minh |
| Token được cấp tới API sai audience/tenant | API từ chối |

Dùng dữ liệu thử do issuer thử phát hành và môi trường có quyền kiểm tra. Một token chỉnh payload bằng tay không còn chữ ký hợp lệ; nó chỉ kiểm tra lỗi chữ ký, chưa đủ kiểm tra một claim sai nhưng được issuer ký hợp lệ.

Cần tạo các assertion thử sai điều kiện qua issuer/khóa thử được kiểm soát để tách đúng từng lớp kiểm tra. Không thử bằng cách làm suy yếu cấu hình production.

## 11. Bài tập thiết kế

Một backend muốn trình JWT bất kỳ từ đối tác để xin token đọc/ghi dữ liệu mọi tenant. Đề xuất ban đầu là kiểm tra chữ ký bằng JWKS URL lấy từ request, ghép user bằng email, chấp nhận nhiều audience và bật reuse để retry dễ hơn.

**Yêu cầu:** chỉ ra các ranh giới tin cậy còn thiếu và thiết kế lại phạm vi tối thiểu.

**Hướng phân tích:**

1. Chốt issuer và nguồn khóa từ cấu hình quản trị; không để request tự chọn nơi tạo trust.
2. Chỉ cho confidential client được duyệt dùng IdP/trust tương ứng.
3. Chốt subject-link đúng nguồn, không tự ghép email tới user quyền cao.
4. Chọn audience dành cho đúng authorization server và từ chối môi trường/realm khác.
5. Đặt lifetime/skew/replay theo khả năng provider và yêu cầu, không bỏ bảo vệ để che lỗi retry.
6. Hạn chế scope/audience/role local theo tenant và nghiệp vụ; kiểm chứng cả default scopes/mappers.
7. Thử token đầu ra tại API và các trường hợp đọc/ghi, quyền thiếu và chéo tenant.
8. Chuẩn bị rotation, thu hồi trust, audit và runbook khi issuer/client credential bị lộ.

Một quan hệ JWT authorization grant đủ điều kiện sử dụng phải nêu rõ ai được phát hành assertion, ai được trình nó, subject nào được ánh xạ, đích nhận nào hợp lệ và quyền đầu ra bị giới hạn thế nào. Chữ ký là một bằng chứng trong chuỗi đó; sự tin cậy chỉ hoàn chỉnh khi các ràng buộc và phép thử còn lại cũng được xác nhận.