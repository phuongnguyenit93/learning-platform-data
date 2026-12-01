# Discovery và xác định issuer đáng tin cậy

OIDC Discovery cho phép ứng dụng lấy metadata của nhà cung cấp danh tính: nơi bắt đầu đăng nhập, nơi đổi code lấy token, nơi lấy public key và những khả năng giao thức được công bố. Nó giúp ứng dụng tránh ghi cứng từng endpoint riêng lẻ.

Nhưng discovery không tự quyết định một nhà cung cấp có đáng tin hay không. **Ứng dụng phải có cơ sở tin cậy issuer trước khi dùng metadata của issuer đó.** Một máy chủ do kẻ tấn công vận hành cũng có thể có HTTPS hợp lệ, trả metadata đúng cấu trúc và ký token hoàn toàn hợp lệ bằng khóa của chính nó.

Bài này xây dựng chuỗi tin cậy từ cấu hình issuer đến discovery, JWKS và token trong Keycloak, đồng thời giải thích ảnh hưởng của reverse proxy, nhiều realm và nhiều tenant.

## 1. Issuer là danh tính của bên phát hành

Issuer là định danh của bên phát hành token trong ngữ cảnh giao thức. Với một realm Keycloak, issuer thường có dạng:

```text
https://identity.example.test/realms/workforce
```

Nó khác với:

```text
https://identity.example.test
https://identity.example.test/realms/workforce/protocol/openid-connect/token
https://identity.example.test/realms/master
```

Dòng đầu là gốc hostname, dòng thứ hai là token endpoint, dòng thứ ba là realm khác. Không xem chúng là các cách viết thay thế cho cùng issuer.

Một deployment có thể có context path hoặc cấu hình hostname khác. Không mặc định mọi Keycloak đều có hoặc đều không có tiền tố `/auth`; lấy issuer công khai đúng của deployment và đối chiếu với metadata/token thực tế.

### So khớp issuer cần chính xác

Issuer trong cấu hình tin cậy, field `issuer` của metadata và claim `iss` của token phải đáp ứng phép so khớp chính xác theo giao thức.

Không tự bỏ path, bỏ dấu gạch chéo cuối, chuyển sang một realm gần giống hoặc chỉ so sánh hostname để làm token được chấp nhận. Những cách chuẩn hóa tiện lợi có thể xóa ranh giới giữa các bên phát hành.

OIDC issuer là URL có những ràng buộc giao thức, trong triển khai thông thường dùng HTTPS và không mang query/fragment. Cần cấu hình dạng chuẩn đã được thống nhất thay vì sửa chuỗi ở runtime theo token nhận được.

## 2. Discovery endpoint của một realm

Với issuer ví dụ:

```text
https://identity.example.test/realms/workforce
```

OIDC discovery endpoint tương ứng thường là:

```text
https://identity.example.test/realms/workforce/.well-known/openid-configuration
```

Ví dụ truy vấn để quan sát metadata:

```bash
curl --fail --silent --show-error \
  'https://identity.example.test/realms/workforce/.well-known/openid-configuration'
```

Đây là ví dụ với domain minh họa. Công cụ phải kiểm tra TLS bình thường; bỏ xác minh chứng thư không phải cách khắc phục cấu hình tin cậy.

Đối với issuer có path, sử dụng quy tắc OIDC Discovery và thư viện phù hợp. Không lấy cách xây dựng URL của một chuẩn metadata OAuth khác rồi áp dụng tùy ý cho OpenID configuration.

Discovery thường là metadata công khai. Không cần gửi mật khẩu người dùng, client secret hoặc admin token chỉ để đọc metadata công bố.

### Một response minh họa

```json
{
  "issuer": "https://identity.example.test/realms/workforce",
  "authorization_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/auth",
  "token_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/token",
  "userinfo_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/userinfo",
  "jwks_uri": "https://identity.example.test/realms/workforce/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "code_challenge_methods_supported": ["S256"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

Response đã rút gọn để minh họa, không phải danh sách đầy đủ hoặc cam kết mọi realm đều chỉ hỗ trợ những giá trị này.

## 3. Đọc metadata theo đúng ý nghĩa

| Field | Mục đích |
|---|---|
| `issuer` | Xác nhận định danh bên phát hành theo cấu hình mong đợi |
| `authorization_endpoint` | Bắt đầu luồng cấp phép/đăng nhập phù hợp |
| `token_endpoint` | Đổi code hoặc sử dụng grant được phép |
| `userinfo_endpoint` | Lấy thông tin user theo token, scope và mapper |
| `jwks_uri` | Nguồn public key được công bố để xác minh dữ liệu ký phù hợp |
| `response_types_supported` | Khả năng response type của server |
| `grant_types_supported` | Khả năng grant được công bố |
| `code_challenge_methods_supported` | Khả năng PKCE được công bố |
| `token_endpoint_auth_methods_supported` khi có | Những phương thức xác thực client server công bố |
| Endpoint logout/revocation/introspection khi có | Chức năng bổ sung theo metadata và giao thức tương ứng |

Các trường khả năng của server không tự cấp quyền cho một client cụ thể. Server công bố client credentials không có nghĩa mọi public client được dùng grant đó. Một thuật toán được công bố cũng không có nghĩa consumer nên chấp nhận mọi thuật toán server có khả năng xử lý.

Trường thuật toán ID token mô tả phạm vi của loại token đó. Không mặc định nó là toàn bộ hợp đồng xác minh mọi access token hoặc token tùy biến trong hệ thống.

Metadata cần được dùng cùng cấu hình client, Client Policies và hồ sơ bảo mật của tổ chức.

## 4. Chuỗi tin cậy phải bắt đầu ngoài token chưa xác minh

Một chuỗi tin cậy phù hợp:

```mermaid
flowchart LR
    R[Cấu hình hoặc registry issuer đã được quản trị] --> I[Chọn expected issuer]
    I --> D[Lấy discovery qua kênh tin cậy]
    D --> M[Kiểm tra metadata issuer và endpoint]
    M --> J[Lấy JWKS từ nguồn đã xác nhận]
    J --> S[Xác minh chữ ký và thuật toán]
    S --> C[Kiểm tra iss, aud, thời hạn và điều kiện giao thức]
    C --> A[Áp dụng quyền và phạm vi dữ liệu]
```

Điểm bắt đầu không phải là “đọc `iss` từ một JWT bất kỳ rồi tải URL đó”. Payload chưa xác minh là dữ liệu do bên gửi cung cấp, chưa phải chỉ dẫn đáng tin cho server thực hiện request mạng.

### Một thiết kế nguy hiểm

```text
nhận JWT từ request
đọc iss mà chưa xác minh
fetch iss + đường discovery
lấy khóa từ metadata đó
nếu chữ ký đúng thì chấp nhận
```

Kẻ tấn công có thể tự phát hành token với issuer của họ. Chữ ký sẽ xác minh thành công bằng khóa mà họ công bố, nhưng ứng dụng chưa từng có lý do tin danh tính đó.

Cách làm này còn có thể tạo SSRF khi server bị hướng tới địa chỉ nội bộ hoặc đích mạng không được phép.

### Cách chọn issuer có kiểm soát

Với nhiều issuer, có thể đọc một giá trị chưa xác minh để tìm trong registry đã được quản trị, nhưng chỉ chấp nhận nếu nó khớp chính xác một mục được phép. Không fetch URL tùy ý từ token.

```text
issuer_hint = đọc để phân loại, chưa tin
entry = trusted_registry.lookup_exact(issuer_hint)
if entry không tồn tại:
    reject

xác minh token bằng chính sách và nguồn khóa của entry
kiểm tra iss đã được xác minh vẫn khớp expected issuer
```

Việc đọc để phân loại khác với việc tin claim. Quyết định cuối chỉ được đưa ra sau xác minh đầy đủ.

## 5. HTTPS là cần thiết nhưng không đủ để quyết định tin cậy

TLS giúp xác minh máy chủ theo chứng thư và bảo vệ đường truyền theo cấu hình tin cậy. Nó không chứng minh domain đó được tổ chức cho phép làm nhà cung cấp danh tính của ứng dụng.

Ví dụ `https://login.attacker.example` có thể có chứng thư hợp lệ. Điều đó không làm token của nó trở thành hợp lệ cho `billing-api`.

Cần đồng thời có:

- Issuer được phê duyệt trong cấu hình/registry.
- TLS được xác minh bình thường.
- Metadata có `issuer` khớp mong đợi.
- Endpoint và nguồn khóa phù hợp chính sách.
- Token có chữ ký và claim đáp ứng hợp đồng.

Nếu có bước onboard một issuer mới, đó là thao tác quản trị tin cậy: xác nhận chủ sở hữu, tenant, client, audience, nguồn khóa và yêu cầu vận hành. Không coi một form nhập URL discovery là đủ để mở quyền truy cập dữ liệu.

## 6. Kiểm tra endpoint trong metadata

Sau khi tin issuer, vẫn phải xử lý metadata đúng và bảo vệ việc sử dụng các URL trong đó.

Cần kiểm tra:

```text
issuer trả về có khớp chính xác không?
URL endpoint có hợp lệ và dùng scheme được phép không?
đích mạng có nằm trong thiết kế triển khai không?
redirect khi tải metadata/JWKS được xử lý thế nào?
response có đúng cấu trúc và đủ field bắt buộc không?
```

Không bắt buộc mọi endpoint phải cùng một hostname trong mọi kiến trúc. Một deployment có thể dùng đường backchannel hoặc endpoint được thiết kế khác. Nhưng những khác biệt đó phải được cấu hình và quản trị rõ ràng, không được chấp nhận tùy ý từ đầu vào chưa tin cậy.

Nếu cho phép endpoint nội bộ, đó phải là đích được phép theo chính sách mạng. Nếu không cho phép, cần kiểm soát các request tải metadata/JWKS để tránh đi vào vùng mạng ngoài phạm vi.

Không tin một `jku`, `x5u` hoặc URL khóa tùy ý trong header JWT chỉ vì token đề nghị dùng nó. Nguồn khóa cần gắn với issuer đã được xác nhận và cơ chế thư viện được cấu hình an toàn.

## 7. JWKS: tin nguồn khóa, không chỉ tin `kid`

JWKS là tập public key ở dạng JSON theo hợp đồng tương ứng. Trong Keycloak, discovery thường trỏ `jwks_uri` tới endpoint certs của realm.

Một JWT có thể mang `kid` để giúp chọn khóa. `kid` chỉ là định danh khóa trong một ngữ cảnh, không phải bằng chứng khóa đáng tin và không phải định danh duy nhất toàn hệ thống.

Cần:

- Lấy khóa từ JWKS của issuer được tin cậy.
- Chọn đúng loại khóa và mục đích sử dụng theo hồ sơ.
- Kiểm tra thuật toán được phép ở cả cấu hình và dữ liệu.
- Gắn cache khóa với issuer/nguồn JWKS phù hợp, không chỉ với `kid`.
- Không chấp nhận thuật toán ngoài chính sách hoặc bỏ chữ ký khi không tìm được khóa.

Hai issuer có thể có cùng một `kid`. Nếu cache chỉ dùng `kid` làm khóa toàn cục, consumer có thể lấy nhầm public key hoặc xử lý sai ranh giới tin cậy.

Không dùng public key RSA như một shared secret HMAC vì JWT tự chọn thuật toán khác. Thư viện cần được cấu hình theo loại khóa và thuật toán được phép.

### JWKS không được chứa private key để consumer sử dụng

Bên xác minh cần public key, không cần private key ký của Keycloak. Nếu một hệ thống yêu cầu tải private key realm về từng API để kiểm JWT, đó là mô hình cần xem lại.

Private key của client dùng cho private_key_jwt cũng là một đối tượng khác với private key realm dùng ký token phát hành.

## 8. Xác minh token sau discovery

Discovery cung cấp thông tin để cấu hình việc xác minh; nó không tự thực hiện xác minh mọi token.

### Với ID token

Client phải kiểm tra các yêu cầu OIDC tương ứng, bao gồm chữ ký theo phương thức/luồng, issuer, audience của client, thời hạn, nonce khi được dùng và điều kiện authorized party khi áp dụng.

Không chỉ kiểm `sub` tồn tại hoặc token giải mã được. Một ID token từ issuer tin cậy nhưng cấp cho client khác không tự là kết quả đăng nhập hợp lệ cho ứng dụng hiện tại.

### Với access token tại API

API kiểm tra theo hợp đồng access token:

```text
issuer được phép
chữ ký và thuật toán đúng nếu token là JWT được xác minh cục bộ
audience dành cho API
thời hạn và những điều kiện hồ sơ liên quan
role/scope đúng namespace
phạm vi tenant và tài nguyên
```

Không dùng riêng `azp` thay cho audience. Client đã yêu cầu token và API được phép nhận token là hai khái niệm khác nhau.

Không dùng ID token thay access token chỉ vì cả hai có `iss` giống nhau. Nếu hệ thống dùng token opaque hoặc một cơ chế introspection, phải theo đúng hợp đồng đó thay vì cố giải mã như JWT.

### Danh tính cần gắn với issuer

Một subject nên được hiểu trong ngữ cảnh issuer:

```text
(issuer, subject)
```

Hai realm có cùng chuỗi `sub` không có nghĩa đó là cùng một người. Tự gộp tài khoản theo email hoặc tên hiển thị có thể nối nhầm danh tính giữa các nguồn.

## 9. Keycloak sau reverse proxy

Sai cấu hình hostname/proxy thường gây metadata trả endpoint hoặc issuer không giống URL mà ứng dụng sử dụng.

Ví dụ ứng dụng mong:

```text
https://identity.example.test/realms/workforce
```

nhưng metadata hoặc token lại liên quan tới:

```text
http://keycloak-node:8080/realms/workforce
```

Không chữa bằng cách bỏ kiểm issuer hoặc chấp nhận mọi chuỗi có đuôi `/realms/workforce`.

Cần kiểm tra:

- URL công khai mà người dùng/client được thiết kế sử dụng.
- Cấu hình hostname và context path của Keycloak.
- Scheme/host/port được reverse proxy chuyển tiếp.
- Những proxy header nào được tin và chỉ được tin từ đâu.
- TLS termination và đường backchannel nếu có.

Không để request ngoài tùy ý ảnh hưởng hostname thông qua header mà backend tin mù quáng. URL phát hành metadata và token phải có nền tảng cấu hình tin cậy.

### Issuer công khai và kết nối nội bộ

Backend có thể cần kết nối một endpoint nội bộ vì yêu cầu mạng. Điều này không tự làm issuer của token đổi thành hostname nội bộ.

Nếu kiến trúc hỗ trợ endpoint backchannel riêng, cấu hình theo cơ chế được hỗ trợ và vẫn giữ xác minh issuer đúng. Đừng sửa claim `iss` hoặc tạo danh sách chấp nhận rộng chỉ để né vấn đề định tuyến.

## 10. Nhiều realm, nhiều tenant và liên kết IdP

### Nhiều realm

Mỗi realm có issuer riêng trong mô hình thông thường. Tin realm `workforce` không có nghĩa tự động tin `master`, `tenant-a` hay realm vừa được tạo trên cùng Keycloak.

Registry có thể có dạng đặc tả nội bộ:

```yaml
trusted_identity_sources:
  tenant_a:
    issuer: https://identity.example.test/realms/tenant-a
    client_id: portal
    api_audiences:
      - billing-api
  tenant_b:
    issuer: https://identity.example.test/realms/tenant-b
    client_id: portal
    api_audiences:
      - billing-api
```

Đây là cấu hình minh họa của ứng dụng, không phải schema bắt buộc của Keycloak. Mỗi entry cần được onboard và quản trị rõ ràng.

### Một realm phục vụ nhiều tenant

Tin issuer của realm không tự cho mọi user trong realm truy cập mọi tenant. API vẫn cần kiểm tra membership/phạm vi dữ liệu và tài nguyên.

Discovery không trả một quyết định rằng user được phép vào tenant nào. Thông tin tenant phải đến từ nguồn được thiết kế và xác minh riêng.

### Keycloak liên kết nhà cung cấp danh tính bên ngoài

Nếu Keycloak làm broker đến một IdP khác, token mà ứng dụng nhận từ Keycloak thường được phát hành theo issuer của realm Keycloak trong luồng đó. Issuer của upstream IdP là một ngữ cảnh tin cậy khác do Keycloak quản lý.

Không thay expected issuer của ứng dụng bằng alias IdP hoặc giá trị gợi ý đăng nhập. Một tham số chọn nhà cung cấp không tự trở thành bằng chứng về nguồn phát hành token đã được xác minh.

## 11. Gắn issuer với giao dịch đăng nhập

Ứng dụng hỗ trợ nhiều issuer cần giữ sự liên kết giữa giao dịch đăng nhập và issuer được chọn lúc bắt đầu.

Một transaction có thể lưu:

```text
expected issuer
client ID
redirect URI
state
nonce nếu luồng dùng
PKCE verifier nếu luồng dùng
thời hạn của transaction
```

Khi callback trở lại, ứng dụng kiểm tra giao dịch và tiếp tục dùng issuer/endpoint thuộc ngữ cảnh đã lưu. Không để một tham số chưa xác minh trong callback tự đổi token endpoint sang nhà cung cấp khác.

Điều này giúp tránh nhầm lẫn giữa nhiều nhà cung cấp và các dạng tấn công trộn ngữ cảnh. Nếu thư viện/hồ sơ hỗ trợ thông tin issuer trong authorization response, phải kiểm tra nó theo giao thức và expected issuer, không dùng nó để tự mở rộng registry.

State, nonce và PKCE có vai trò khác nhau. Discovery không thay thế chúng; chúng cũng không thay việc xác minh chữ ký, issuer và audience cuối cùng.

## 12. Cache metadata và rotation khóa

Không cần tải discovery và JWKS lại cho mọi request. Cache giúp giảm độ trễ và phụ thuộc vào hệ thống danh tính, nhưng phải có chính sách cập nhật và xử lý lỗi rõ ràng.

### Nguyên tắc cache

- Gắn metadata và key set với issuer đúng.
- Có thời hạn, cơ chế làm mới và giám sát phù hợp.
- Xử lý thay đổi metadata theo chính sách, không âm thầm chấp nhận một issuer khác.
- Khi gặp unknown `kid`, có thể cần làm mới JWKS có kiểm soát.
- Giới hạn tần suất làm mới để header tùy ý không gây bão request đến Keycloak.

Không bỏ xác minh nếu tải khóa thất bại. Không coi việc không tìm được `kid` là lý do thử một khóa ngoài nguồn tin cậy.

### Rotation bình thường

Một quá trình rotation cần tính đến token đã phát hành còn hạn, khoảng chuyển tiếp khóa và cache của consumer. Việc loại public key cũ quá sớm có thể khiến token hợp lệ đang lưu hành không được xác minh.

Ở phía consumer, không pin một khóa duy nhất rồi bỏ qua vòng đời JWKS nếu hồ sơ yêu cầu hỗ trợ rotation. Ngược lại, không giữ khóa cũ vô hạn khi chính sách yêu cầu ngừng chấp nhận.

### Khi discovery/JWKS tạm không sẵn sàng

Hệ thống có thể tiếp tục dùng metadata/khóa đã tin cậy trong giới hạn cache và chính sách của mình. Điều đó phải được thiết kế, quan sát và có thời hạn, không là cơ chế tin vô hạn.

Nếu không có khóa tin cậy để xác minh token mới hoặc điều kiện không đáp ứng, phải xử lý thất bại phù hợp. Không chuyển sang chỉ đọc payload hoặc chấp nhận unsigned token để giữ dịch vụ hoạt động.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Discovery trả 404 | Sai realm, context path, hostname hoặc đường well-known |
| Field `issuer` không khớp cấu hình | Expected issuer, hostname/proxy và cấu hình deployment |
| Trình duyệt truy cập được nhưng backend không tải được | DNS, TLS trust, proxy mạng và đường endpoint |
| Chữ ký đúng nhưng bị từ chối issuer | Sai realm/URL hoặc token thuộc nguồn khác; không tắt kiểm tra |
| Token từ cùng realm nhưng API từ chối audience | Hợp đồng audience/mapper và token dùng đúng mục đích chưa |
| Unknown `kid` sau rotation | JWKS/cache và phạm vi issuer của cache |
| Có lúc xác minh được, có lúc không | Token/khóa/cache/node khác nhau; cần đối chiếu có dữ liệu |
| Metadata có endpoint HTTP/nội bộ ngoài dự kiến | Hostname, proxy headers và backchannel configuration |
| Token của issuer lạ có chữ ký xác minh được bằng khóa của nó | Bootstrap tin cậy đang sai; không phải bằng chứng issuer được phép |

Không thêm một issuer mới chỉ để thông báo lỗi biến mất. Trước hết xác định token đó có thuộc nguồn mà ứng dụng thực sự được phép tin hay không.

Khi ghi log, dùng issuer, realm, `kid`, mã lỗi và tham chiếu request ở mức cần thiết. Không ghi token, authorization code, client assertion hoặc secret đầy đủ vào log chẩn đoán.

## 14. Quy trình đưa một issuer vào sử dụng

1. Xác nhận chủ sở hữu và mục đích của realm/issuer.
2. Cấu hình expected issuer từ nguồn quản trị tin cậy.
3. Tải discovery bằng TLS được xác minh.
4. Kiểm tra field `issuer`, những endpoint cần dùng và chính sách đích mạng.
5. Cấu hình phương thức client, thuật toán và nguồn khóa phù hợp hồ sơ.
6. Thực hiện một luồng đăng nhập/token request thật.
7. Xác minh token với issuer, audience, thời hạn và điều kiện giao thức.
8. Kiểm tra một token từ realm khác, audience khác và issuer không nằm trong registry đều bị từ chối đúng phạm vi.
9. Kiểm tra làm mới JWKS/rotation và hành vi khi nguồn metadata gặp lỗi.
10. Ghi nhận chủ sở hữu, cấu hình, yêu cầu vận hành và kế hoạch thay đổi.

Discovery thành công chỉ là bước kết nối và đọc metadata. Bằng chứng hoàn tất cần bao gồm xác minh token và hành vi từ chối những nguồn ngoài ranh giới được phép.

## 15. Ma trận kiểm chứng ranh giới tin cậy

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Issuer đã duyệt, metadata khớp, token đúng audience | Luồng hợp lệ hoạt động |
| Metadata trả issuer khác dù cùng hostname | Không âm thầm đổi expected issuer |
| Token của realm khác trên cùng Keycloak | Không được tin nếu chưa được phép riêng |
| Token có issuer ngoài registry | Bị từ chối trước khi tải URL tùy ý |
| JWT tự đưa URL khóa không được đăng ký | Không được dùng như nguồn khóa tin cậy |
| Hai issuer có cùng `kid` | Cache và lựa chọn khóa không bị trộn |
| Chữ ký đúng nhưng sai audience | Bị bên nhận từ chối |
| Token hết hạn hoặc không đúng mục đích | Không được chấp nhận chỉ vì issuer đúng |
| Proxy tạo URL công khai sai | Phát hiện và sửa cấu hình, không bỏ xác minh |
| JWKS rotation | Khóa mới được nhận theo chính sách; khóa cũ có vòng đời rõ |
| Unknown `kid` liên tục | Làm mới có giới hạn, không gây bão tải hoặc bỏ xác minh |
| Metadata/JWKS lỗi tạm thời | Hành vi cache và thất bại đúng chính sách |
| Callback nhiều issuer | Transaction vẫn gắn với expected issuer ban đầu |
| Nhiều tenant cùng issuer | API tiếp tục kiểm tra phạm vi tenant của tài nguyên |

Một hệ thống tin cậy không chỉ biết tìm endpoint của Keycloak. Nó biết issuer nào được phép đại diện cho danh tính nào, lấy khóa từ đâu và từ chối mọi sự thay đổi ranh giới chưa được quản trị. Discovery phục vụ chuỗi tin cậy đó, chứ không phải tự tạo ra nó.