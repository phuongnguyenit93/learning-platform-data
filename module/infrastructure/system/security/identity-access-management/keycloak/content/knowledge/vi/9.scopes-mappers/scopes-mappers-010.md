# Evaluate client scopes để kiểm tra token dự kiến

Một token thiếu role hoặc thừa dữ liệu có thể do nhiều lớp cấu hình: client scope chưa được gắn, optional scope chưa được yêu cầu, mapper không bật vào đúng loại token, role scope mapping quá rộng hoặc dữ liệu nguồn không tồn tại. Đọc riêng từng màn hình thường khó thấy được kết quả kết hợp.

Chức năng **Evaluate client scopes** của Keycloak giúp quan sát cấu hình hiệu lực và dữ liệu token dự kiến cho một client, tập scope và người dùng được chọn. Đây là công cụ chẩn đoán có giá trị trước khi thay đổi ứng dụng hoặc mở rộng cấu hình ra nhiều client.

Tuy nhiên, kết quả dự kiến không thay thế một lần đăng nhập thật, một token request thật và quyết định của API. Bài này hướng dẫn cách sử dụng Evaluate để tìm nguyên nhân, xây dựng ma trận kiểm chứng và nối kết quả dự kiến với hành vi thực tế.

## 1. Evaluate trả lời được những câu hỏi nào?

Tùy phiên bản và giao diện, khu vực đánh giá có thể cho xem:

- Các protocol mapper hiệu lực sau khi kết hợp scope.
- Các role scope mappings hiệu lực.
- Nội dung access token dự kiến.
- Nội dung ID token dự kiến.
- Nội dung UserInfo dự kiến.

Các nhãn có thể gần với Effective protocol mappers, Effective role scope mappings, Generated access token, Generated ID token và Generated user info.

| Câu hỏi | Giá trị của Evaluate |
|---|---|
| Client đang dùng những mapper nào? | Giúp nhìn kết quả kết hợp từ cấu hình riêng và scope áp dụng |
| Optional scope có làm thay đổi tập mapper không? | So sánh cùng client/user với các giá trị scope khác nhau |
| Role nào được phép tham gia phát hành? | Quan sát role scope mapping hiệu lực |
| Một user có thể xuất hiện với role/claim nào? | Xem ví dụ được tạo từ dữ liệu và ngữ cảnh đánh giá |
| Claim nằm trong access token hay ID token? | So sánh từng đầu ra được hỗ trợ |

Công cụ không tự trả lời đầy đủ các câu hỏi như “người dùng có hoàn thành MFA không?”, “ứng dụng có gửi đúng PKCE không?” hoặc “API có kiểm tra audience không?”. Những điều đó cần luồng và kiểm chứng khác.

## 2. Mô hình đầu vào của phép đánh giá

Một lần đánh giá có ý nghĩa khi ghi rõ ít nhất:

```text
realm
client
người dùng/chủ thể được chọn nếu đầu ra yêu cầu
giá trị scope được yêu cầu
trạng thái cấu hình đang đánh giá
loại đầu ra đang xem
```

Kết quả phụ thuộc nhiều yếu tố:

```mermaid
flowchart TD
    C[Client và cấu hình riêng] --> E[Evaluate]
    D[Default client scopes] --> E
    O[Optional scopes được yêu cầu và đủ điều kiện] --> E
    U[User: role, group, thuộc tính] --> E
    M[Protocol mappers và role scope mappings] --> E
    E --> P[Cấu hình hiệu lực]
    E --> T[Token/UserInfo dự kiến]
    T --> V[Đối chiếu với luồng và API thật]
```

Không đổi đồng thời nhiều đầu vào khi đang tìm nguyên nhân. Nếu vừa thay user, vừa thêm scope và vừa sửa mapper, rất khó biết yếu tố nào làm kết quả thay đổi.

### Cùng user, khác client có thể cho kết quả khác

Lan có thể có nhiều role trong realm nhưng token dự kiến của `finance-web` chỉ chứa một phần phù hợp client. Một client khác có scope hoặc mapper khác sẽ tạo kết quả khác.

Không dùng kết quả của một client “gần giống” để kết luận client đang gặp lỗi đã được cấu hình đúng.

## 3. Chuẩn bị một tình huống có thể giải thích

Giả sử realm `workforce` có:

```text
Client đăng nhập:
  finance-web

API nhận token:
  billing-api

Role của billing-api:
  invoice.read
  invoice.approve
  invoice.export
```

Cấu hình phạm vi dự kiến:

```text
Default client scope billing-read:
  cho phép invoice.read trong role scope mapping

Optional client scope billing-review:
  cho phép invoice.approve trong role scope mapping

Full Scope Allowed:
  tắt theo thiết kế giới hạn tường minh
```

Giả định các mapper role chuẩn được cấu hình phù hợp, không có mapper gán cứng quyền, và audience Billing được cấu hình theo hợp đồng riêng.

Chuẩn bị các tài khoản thử nghiệm:

| Tài khoản | Role hiệu lực | Mục đích |
|---|---|---|
| `viewer-a` | `invoice.read` | Người đọc, không có quyền duyệt |
| `reviewer-a` | `invoice.read`, `invoice.approve` | Người duyệt hợp lệ |
| `exporter-a` | `invoice.read`, `invoice.export` | Người có thêm quyền nhưng scope đọc không cần xuất |
| `unprivileged-a` | Không có role Billing | Chứng minh scope không tự cấp quyền |

Nếu hệ thống nhiều tenant, cần thêm tài khoản có cùng role nhưng thuộc tenant khác. Điều này giúp tách lỗi role khỏi lỗi dữ liệu tenant.

Các tên tài khoản và scope trong ví dụ là cấu hình minh họa, không phải đối tượng được Keycloak tự tạo mặc định.

## 4. Mở Evaluate và chọn đúng ngữ cảnh

Tên mục có thể khác theo phiên bản. Luồng thao tác thường bắt đầu từ realm, chọn client rồi mở phần Client scopes và tab Evaluate tương ứng.

### Bước 1: Xác nhận realm và client

Ghi rõ `workforce` và `finance-web`. Kiểm tra môi trường và hostname đang mở để tránh đánh giá staging trong khi lỗi xảy ra ở production.

Client ID giống nhau ở hai realm không phải cùng đối tượng. Nếu dùng API, còn cần phân biệt Client ID với ID nội bộ của client.

### Bước 2: Chọn user khi xem đầu ra theo user

Chọn đúng tài khoản thử nghiệm. Không chỉ nhìn tên hiển thị nếu có người trùng tên; sử dụng định danh ổn định khi đối chiếu.

Một phần màn hình cấu hình hiệu lực có thể được xem theo scope mà không mang cùng ý nghĩa với đầu ra đã tính cho user. Cần biết đang đọc cấu hình cho client hay dữ liệu của một chủ thể cụ thể.

### Bước 3: Đặt giá trị Scope parameter

Bắt đầu từ phạm vi tối thiểu mà ứng dụng thực sự yêu cầu, ví dụ:

```text
openid
```

Sau đó đánh giá lại cùng user với:

```text
openid billing-review
```

Default client scopes được xét theo cấu hình; optional scope cần được yêu cầu hợp lệ và đáp ứng điều kiện áp dụng. Không gửi tên role như `invoice.approve` rồi coi nó đương nhiên là một client scope.

### Bước 4: Xem từng loại đầu ra

Đọc lần lượt mapper hiệu lực, role scope mappings và ví dụ token. Đừng chỉ nhảy đến token rồi đoán ngược mọi nguyên nhân từ một claim thiếu.

Giữ nguyên đầu vào trong lúc chuyển giữa access token, ID token và UserInfo để so sánh đúng cùng tình huống.

## 5. Đọc Effective protocol mappers

Danh sách mapper hiệu lực giúp xác định những cấu hình có thể tham gia phát hành trong ngữ cảnh đánh giá.

Với mỗi mapper liên quan, cần kiểm tra:

- Nó đến từ dedicated scope/cấu hình riêng hay client scope dùng chung nào?
- Client scope đó đang là default hay optional?
- Mapper lấy dữ liệu từ nguồn nào?
- Claim name và đường dẫn có đúng không?
- JSON type và multivalued có phù hợp không?
- Nó bật ở access token, ID token, UserInfo hoặc vị trí hỗ trợ nào?
- Có mapper khác ghi cùng claim không?

### Nếu mapper mong muốn không xuất hiện

Tìm lỗi liên kết trước:

```text
scope chưa gắn cho client?
gắn optional nhưng request chưa yêu cầu?
sai tên scope hoặc protocol?
scope không đủ điều kiện áp dụng cho chủ thể/ngữ cảnh?
đang xem sai client?
```

Không thêm bản sao mapper vào client ngay khi chưa biết vì sao mapper gốc không hiệu lực. Bản sao có thể sửa tình huống hiện tại nhưng tạo xung đột hoặc phát hành dữ liệu ngoài dự kiến về sau.

### Mapper xuất hiện không bảo đảm claim có dữ liệu

Nguồn thuộc tính có thể thiếu hoặc mapper chỉ phát hành ở loại token khác. Một mapper dùng session note hoặc dữ liệu từ luồng đăng nhập thật cũng có thể không có cùng ngữ cảnh trong ví dụ đánh giá.

Vì vậy cần tách:

```text
mapper được chọn
    khác với
mapper có nguồn dữ liệu phù hợp
    khác với
claim xuất hiện tại đầu ra đang xem
```

## 6. Đọc Effective role scope mappings

Phần này giúp hiểu phạm vi role mà client được phép trình bày theo cấu hình. Không nhầm nó với danh sách mọi role mà user đang sở hữu hoặc mọi quyền API sẽ cho phép.

Mô hình giải thích với mapper role chuẩn và phạm vi giới hạn:

```text
U = role hiệu lực của user
S = role được phép trong scope của client

role ứng viên ≈ U ∩ S
```

Cả hai tập có thể mở rộng qua composite. Role của user còn có thể đến từ group và ancestor.

Những nhãn như granted ở phần scope cần được hiểu theo ngữ cảnh role scope mapping. Không tự suy ra một role trong tập scope đã được gán cho mọi user.

### Ví dụ

`reviewer-a` có read và approve, nhưng chỉ yêu cầu luồng mặc định. Nếu S chỉ cho read, token dự kiến không cần mang approve.

`viewer-a` yêu cầu `billing-review` nhưng không có approve. Scope không tự cấp quyền approve còn thiếu.

`exporter-a` có export nhưng phạm vi đang xét không cho export. Đây là tài khoản hữu ích để chứng minh việc giới hạn scope thực sự có tác dụng.

### Kiểm tra Full Scope Allowed

Nếu token dự kiến có nhiều role hơn mong muốn, kiểm tra trạng thái Full Scope Allowed. Khi cấu hình này mở rộng phạm vi, một role scope mapping hẹp vừa thêm có thể không tạo ra giới hạn mà đội vận hành nghĩ nó tạo ra.

Cũng xem default client scopes, composite và mapper gán cứng. Mô hình phép giao không bao quát mọi đường mà một extension hoặc hardcoded role mapper có thể ghi claim.

## 7. Đọc access token dự kiến

Với `reviewer-a` yêu cầu optional scope hợp lệ, payload dự kiến có thể giống:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-reviewer-a",
  "azp": "finance-web",
  "aud": "billing-api",
  "scope": "openid billing-read billing-review",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read", "invoice.approve"]
    }
  },
  "platform": {
    "tenant_ids": ["tenant-a"]
  }
}
```

Đây là payload minh họa đã lược bỏ nhiều claim. Scope string, audience và claim tenant cần có cấu hình tương ứng; không phải chỉ tạo scope cùng tên là nhận được payload này.

Đọc theo thứ tự:

1. **Issuer:** đúng realm và môi trường chưa?
2. **Subject:** đúng user đã chọn chưa?
3. **Client/ngữ cảnh:** `azp` và cấu hình có khớp client đang đánh giá không?
4. **Audience:** có đúng API dự kiến không?
5. **Role namespace:** đang đọc role của đúng client `billing-api` không?
6. **Claim bổ sung:** tên, kiểu, số lượng giá trị và nguồn có đúng không?
7. **Dữ liệu không cần thiết:** có role, group hoặc thông tin cá nhân ngoài hợp đồng không?

Không chỉ kiểm tra claim phải có. Phải kiểm tra cả claim/quyền không được xuất hiện, chẳng hạn `invoice.export` trong luồng chỉ đọc.

### Claim scope không phải toàn bộ bằng chứng

Tên client scope có thể được cấu hình không đưa vào scope string trong khi mapper vẫn áp dụng. Ngược lại, thấy tên scope không chứng minh user có role tương ứng.

Cần đối chiếu mapper, role scope mapping và claim quyền thực tế, không suy luận từ một chuỗi scope duy nhất.

## 8. So sánh ID token và UserInfo

Nếu một claim có trong ID token nhưng không có trong access token, hãy xem cờ phát hành của mapper trước khi sửa role.

| Đầu ra | Câu hỏi cần kiểm tra |
|---|---|
| Access token | API nhận có đúng audience và những claim cần cho quyền không? |
| ID token | Client có những thông tin cần cho kết quả đăng nhập không? |
| UserInfo | Endpoint dự kiến trả những claim nào theo scope/mapper? |

Không dùng ID token thay access token gọi API chỉ vì preview ID token có đủ thông tin. Mục đích, audience và cách xác minh của hai loại khác nhau.

Ví dụ UserInfo dự kiến cũng không chứng minh request UserInfo thật sẽ thành công. Luồng thật còn cần access token hợp lệ, cách gọi endpoint đúng và xử lý CORS khi gọi từ browser cross-origin.

Nếu deployment có introspection hoặc biến thể token giảm claim, cần kiểm chứng bằng công cụ/endpoint tương ứng. Không suy kết quả đó từ một tab access token thông thường.

## 9. Ma trận đánh giá có giá trị hơn một ảnh chụp token

Với tình huống Billing ở trên:

| User | Scope yêu cầu | Kỳ vọng về role Billing |
|---|---|---|
| `viewer-a` | `openid` | Read |
| `viewer-a` | `openid billing-review` | Không tự nhận approve |
| `reviewer-a` | `openid` | Read, không approve theo phạm vi ví dụ |
| `reviewer-a` | `openid billing-review` | Read và approve |
| `exporter-a` | `openid` | Read, không export |
| `unprivileged-a` | `openid billing-review` | Không tự nhận role Billing còn thiếu |

Thêm các chiều dữ liệu khi có liên quan:

- User thuộc một hoặc nhiều group.
- Role gán trực tiếp so với role kế thừa.
- User thuộc nhiều tenant.
- Thuộc tính rỗng, thiếu hoặc sai kiểu.
- Composite chứa quyền ngoài tên gọi gợi ý.
- Scope mới gắn default hoặc optional.

Không cần thử mọi tổ hợp không có ý nghĩa. Chọn các trường hợp giúp phân biệt một giả thuyết cấu hình với giả thuyết khác, nhất là đường làm quyền rộng hơn ngoài dự kiến.

## 10. Đánh giá bằng Admin REST API

Một số phiên bản cung cấp tài nguyên quản trị tạo ví dụ access token với dạng:

```http
GET /admin/realms/{realm}/clients/{client-internal-id}/evaluate-scopes/generate-example-access-token?userId={user-id}&scope=openid%20billing-review
Authorization: Bearer <admin-access-token>
```

Kiểm tra endpoint, tham số và kiểu response của phiên bản triển khai trước khi tự động hóa. Đường dẫn dùng ID nội bộ của client; user cũng cần định danh phù hợp, không chỉ tên hiển thị.

Đây là thao tác quản trị đánh giá, không phải token endpoint cho ứng dụng và không phải cách để lấy quyền của user mà bỏ qua luồng đăng nhập.

Công cụ tự động hóa nên:

```text
xác định realm và client chính xác
phân giải user thử nghiệm
đặt scope theo từng trường hợp
lấy kết quả đánh giá
kiểm tra những điều kiện hợp đồng
ghi kết quả đã lọc dữ liệu nhạy cảm
```

Quyền gọi API đánh giá cũng cần phù hợp với nhiệm vụ. Người đọc preview có thể nhìn thấy thuộc tính của user được chọn; không cấp quyền quản trị rộng chỉ để lấy một payload mẫu.

Không đưa admin access token hoặc dữ liệu cá nhân thật vào kho snapshot công khai. Ưu tiên tài khoản thử nghiệm và lưu những field cần cho bằng chứng.

## 11. So sánh kết quả theo ngữ nghĩa

Hai payload có thể khác timestamp hoặc định danh phiên nhưng vẫn cùng hợp đồng. Ngược lại, chúng có cùng tên claim nhưng khác kiểu và tạo hành vi bảo mật khác nhau.

Một phép so sánh cần kiểm tra:

```text
claim bắt buộc tồn tại
kiểu JSON đúng
giá trị hoặc tập giá trị đúng phạm vi
role thuộc đúng namespace
audience phù hợp
quyền/claim bị cấm không xuất hiện
```

Với các field biến đổi theo lần phát hành như `iat`, `exp`, `jti`, `sid` hoặc `nonce`, không dùng phép bằng tuyệt đối để so hai ảnh chụp. Điều này chỉ nói về phép so sánh dữ liệu; token thật vẫn phải được xác minh thời hạn và điều kiện giao thức đầy đủ.

Danh sách role thường có ý nghĩa như tập, nên thứ tự có thể không quan trọng. Không áp dụng quy tắc đó cho mọi mảng nếu hợp đồng của mảng có thứ tự.

Ví dụ kiểm tra hợp đồng bằng mã giả:

```text
assert issuer đúng môi trường
assert audience bao gồm billing-api theo hợp đồng
assert billing roles có invoice.read
assert billing roles không có invoice.export
assert platform.tenant_ids là danh sách chuỗi
assert không có tenant ngoài tập thử nghiệm được cấp
```

Không ép mọi giá trị sang chuỗi để diff cho dễ. Cách đó che mất lỗi boolean thành chuỗi hoặc mảng thành một chuỗi có dấu phẩy.

## 12. Những gì Evaluate không mô phỏng đầy đủ

### Luồng đăng nhập và MFA

Chọn user trong Evaluate không chứng minh user có thể đăng nhập, đã hoàn thành MFA, required actions hoặc điều kiện của authentication flow.

Một preview có dữ liệu đúng không chứng minh code challenge, state, nonce và callback trong ứng dụng thật được tạo hoặc kiểm tra đúng.

### Ngữ cảnh IdP và phiên thật

Một mapper phụ thuộc thông tin từ IdP liên kết, session note hoặc ngữ cảnh runtime có thể cần một lần đăng nhập thật mới có nguồn dữ liệu đầy đủ.

Không sửa dữ liệu user chỉ để làm preview giống điều kỳ vọng nếu nguồn thực phải đến từ luồng liên kết danh tính. Cần kiểm tra đúng đường dữ liệu.

### Consent

Preview không phải bằng chứng người dùng đã nhìn và đồng ý đúng nội dung consent trong luồng thực. Nếu thiết kế yêu cầu consent, kiểm tra bước đó riêng.

### Service account và luồng máy–máy

Kết quả chọn một user bình thường không đại diện tự động cho client credentials. Service account có role và ngữ cảnh khác; phải xin token bằng luồng máy–máy thật để kiểm tra.

### Client authentication và Client Policies

Ví dụ token không chứng minh secret/private key/chứng thư của consumer đang đúng. Những policy kiểm tra ở các sự kiện giao thức cũng cần request thật để chứng minh được thực thi.

### API authorization

Payload có đúng role không chứng minh API đọc đúng claim, xác minh audience hoặc lọc tenant. Đây là một lớp kiểm chứng độc lập.

## 13. Nối preview với token phát hành thật

Sau khi kết quả dự kiến đúng:

1. Dùng cùng realm, client và user trong luồng thực tế.
2. Ghi rõ scope ứng dụng thật sự gửi, không chỉ scope đã nhập trong Evaluate.
3. Hoàn thành xác thực và các điều kiện giao thức.
4. Lấy token mới bằng cơ chế ứng dụng được thiết kế.
5. So sánh những claim hợp đồng với preview.
6. Gọi API cho cả hành động được phép và phải bị từ chối.

Nếu đang bổ sung optional scope, đừng chỉ dùng refresh của một lần cấp phép cũ rồi kết luận cấu hình không có tác dụng. Scope đã được cấp cho luồng, session và request làm mới có quy tắc riêng; dùng authorization request phù hợp để kiểm chứng yêu cầu mới.

Nếu khác nhau, kiểm tra từng lớp:

```text
có đúng client và issuer không?
request scope có giống không?
user và nguồn role/thuộc tính có giống không?
đang xem access token hay ID token?
token thật có được phát hành trước thay đổi không?
mapper có phụ thuộc session hoặc IdP không?
có policy hay extension chỉ chạy trong luồng thật không?
```

Trong cụm, cũng cần xét thời điểm cấu hình, cache và đường định tuyến nếu kết quả không nhất quán. Không kết luận lỗi đồng bộ chỉ từ một khác biệt mà chưa loại trừ token cũ hoặc input khác nhau.

## 14. Dùng Evaluate để rà soát thay đổi mapper/scope

Trước khi sửa một scope dùng chung, chọn những client và user đại diện đang phụ thuộc nó. Lưu kỳ vọng cần thiết, thay đổi trong phạm vi phù hợp rồi đánh giá lại cùng bộ đầu vào.

Các loại sai lệch cần tìm:

| Sai lệch | Ví dụ |
|---|---|
| Mất dữ liệu bắt buộc | `tenant_ids` biến mất khỏi access token |
| Đổi kiểu | Danh sách thành chuỗi |
| Mở rộng quyền | Role export xuất hiện ngoài yêu cầu |
| Mở rộng dữ liệu | Toàn bộ group tổ chức được phát hành |
| Mở rộng bên nhận | Audience khác được thêm ngoài kế hoạch |
| Xung đột mapper | Claim bị ghi đè bởi nguồn khác |

Không chỉ thử client yêu cầu thay đổi. Một shared scope có thể dùng default ở ứng dụng khác và optional ở ứng dụng đang sửa.

Khi thay đổi đã được triển khai, tiếp tục kiểm chứng luồng thật và hành vi API. Preview đúng trước triển khai là một phần bằng chứng, không phải chứng nhận hoàn tất mọi lớp kiểm soát.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra đầu tiên |
|---|---|
| Mapper không có trong danh sách hiệu lực | Liên kết default/optional, tên scope, điều kiện áp dụng |
| Mapper có nhưng claim vắng | Nguồn dữ liệu, cờ loại token, ngữ cảnh runtime |
| Claim có ở ID token nhưng không ở access token | Vị trí phát hành của mapper |
| Role có trong scope nhưng không trong token | Role hiệu lực của user và mapper role |
| Nhiều role ngoài kỳ vọng | Full Scope Allowed, default scopes, composite, hardcoded mapper |
| Không thấy tên scope nhưng mapper vẫn chạy | Cấu hình đưa tên scope vào scope string |
| Preview đúng, đăng nhập thật lỗi | Luồng, PKCE, callback, MFA, client authentication, policy |
| Token thật đúng, API từ chối | Xác minh token, namespace, tenant và điều kiện nghiệp vụ |
| API cho phép quá rộng dù preview hẹp | Logic API, nguồn token khác, cache/quyền ngoài hợp đồng |

Thay đổi một yếu tố rồi đánh giá lại cùng đầu vào giúp tìm nguyên nhân nhanh hơn việc bật mọi scope hoặc Full Scope Allowed. Những cấu hình rộng có thể làm token “đủ dữ liệu” nhưng che mất lỗi thiết kế ban đầu.

## 16. Bằng chứng hoàn thành một lần đánh giá

Một báo cáo ngắn có thể ghi:

```text
realm và môi trường
client được đánh giá
user thử nghiệm và nguồn quyền liên quan
giá trị scope
phiên bản/tham chiếu cấu hình
claim và role mong đợi
claim và role không được có
kết quả preview
kết quả token thật và API
khoảng trống còn lại nếu có
```

Không cần lưu toàn bộ token hay dữ liệu cá nhân vào ticket. Ghi các kết quả đã lọc và tham chiếu bằng chứng trong hệ thống được kiểm soát.

Evaluate client scopes có hiệu quả khi được dùng để kiểm tra một giả thuyết cụ thể: cấu hình nào được áp dụng, role nào đủ điều kiện và mapper nào tạo dữ liệu. Kết luận cuối cùng cần nối được dự kiến đó với request thực tế và cách API thực thi quyền.