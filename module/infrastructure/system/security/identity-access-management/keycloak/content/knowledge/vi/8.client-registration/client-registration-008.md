# Bật đúng các khả năng và luồng ứng dụng cần

Mỗi khả năng được bật cho một client trong Keycloak cho phép thêm một cách tham gia giao thức hoặc nhận token. Một ứng dụng chỉ cần đăng nhập qua trình duyệt không nên đồng thời có đường nhận mật khẩu trực tiếp hoặc danh tính dịch vụ chỉ vì các tùy chọn đó có sẵn.

Thiết kế tốt bắt đầu từ loại ứng dụng, chủ thể cần xác thực và nơi có thể giữ credential. Sau đó mới bật những luồng cần thiết, cấu hình các điều kiện bảo vệ và kiểm tra rằng các luồng ngoài hợp đồng thực sự bị từ chối.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chọn capability của client theo nhu cầu thực tế thay vì bật tất cả.
- Phân biệt client authentication, luồng có người dùng và luồng service account.
- Thiết kế cấu hình cho ứng dụng web, SPA, native, dịch vụ nền và thiết bị hạn chế đầu vào.
- Nhận diện rủi ro của Implicit Flow và Direct Access Grants trong thiết kế mới.
- Phân biệt công tắc cho phép luồng với role, scope, audience và điều kiện xác thực.
- Xây dựng các trường hợp thử được phép, bị chặn và thu hồi khi thay đổi capability.

Bài học tập trung vào client OIDC của Keycloak. Các tích hợp SAML có tập cấu hình giao thức riêng; không áp dụng máy móc các công tắc grant của OIDC cho một SP SAML. Nội dung không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 2. Capability không phải quyền nghiệp vụ

Cần tách ít nhất ba câu hỏi:

```text
Client được phép dùng luồng nào?
    -> capability và chính sách giao thức

Chủ thể nhận token có quyền gì?
    -> role, group, service account roles và phạm vi token

Yêu cầu cụ thể có được phép không?
    -> API xác minh token và kiểm tra tài nguyên
```

Bật service account không tự cho ứng dụng quyền đọc đơn hàng. Bật Standard Flow không tự yêu cầu MFA cho mọi người dùng. Tắt Direct Access Grants không tự thu hồi những token đã phát hành trước đó.

Mỗi thay đổi cần được đặt đúng lớp để tránh một cấu hình có vẻ hoạt động nhưng mở nhiều đường nhận token hơn thiết kế.

## 3. Bốn câu hỏi trước khi tạo client

### 3.1. Ai là chủ thể của token?

Có hai trường hợp rất khác:

- Người dùng đang tương tác với ứng dụng.
- Một dịch vụ tự hoạt động bằng danh tính của chính dịch vụ đó.

Một hệ thống có thể có cả hai, nhưng nên xác định chúng thành những nhu cầu riêng. Không dùng một credential dịch vụ dùng chung để thay danh tính của mọi người dùng khi nghiệp vụ cần truy vết và kiểm tra quyền theo từng người.

### 3.2. Ứng dụng có giữ được bí mật không?

Backend do tổ chức kiểm soát có thể giữ credential trong hạ tầng phù hợp. Mã JavaScript trong trình duyệt và ứng dụng được phân phối tới thiết bị người dùng không nên được coi là nơi giữ bí mật dùng chung an toàn.

Public client không có nghĩa là ứng dụng không cần bảo vệ. Nó cần một luồng phù hợp, chẳng hạn Authorization Code với PKCE, callback được giới hạn và quản lý phiên đúng.

### 3.3. Có thể sử dụng trình duyệt cho người dùng không?

Ứng dụng web, SPA và native thường có thể đưa người dùng tới giao diện Keycloak. Một thiết bị không thuận tiện nhập liệu có thể cần một luồng tương tác khác, như Device Authorization Grant nếu được triển khai hỗ trợ.

Không nên chuyển sang nhận username/password trực tiếp chỉ vì không muốn mở trình duyệt hoặc muốn tự thiết kế một biểu mẫu giống trang đăng nhập.

### 3.4. Có những API và dữ liệu nào cần truy cập?

Liệt kê API đích, audience, quyền hành động và phạm vi tenant. Điều này giúp tránh giải quyết lỗi thiếu quyền bằng việc mở thêm grant hoặc bật Full Scope Allowed.

## 4. Các capability OIDC thường gặp

Tên và vị trí tùy chọn có thể thay đổi theo phiên bản Keycloak, feature được bật và giao diện. Bảng dưới đây mô tả ý nghĩa cần kiểm tra, không khẳng định mọi bản triển khai đều có cùng tập công tắc.

| Khả năng | Mục đích chính | Câu hỏi trước khi bật |
|---|---|---|
| Client authentication | Client chứng minh danh tính bằng credential hoặc cơ chế đã cấu hình | Ứng dụng có nơi giữ credential an toàn không? |
| Standard Flow | Cho phép Authorization Code Flow | Có đăng nhập người dùng qua luồng trình duyệt phù hợp không? |
| Implicit Flow | Cho phép các response type thuộc luồng implicit theo hỗ trợ | Vì sao không dùng Authorization Code với PKCE? |
| Direct Access Grants | Cho phép luồng nhận credential người dùng trực tiếp theo cơ chế tương ứng | Có tích hợp cũ nào thực sự cần, và kế hoạch thay thế là gì? |
| Service accounts | Cho phép danh tính dịch vụ và luồng client credentials tương ứng | Ứng dụng có công việc nền bằng danh tính riêng không? |
| Device Authorization Grant | Luồng người dùng xác nhận trên thiết bị khác | Thiết bị có hạn chế nhập liệu và có trải nghiệm ghép giao dịch phù hợp không? |
| CIBA | Xác thực người dùng qua kênh tách biệt theo khả năng hỗ trợ | Hệ thống có đầy đủ thành phần, chính sách và cơ chế liên kết giao dịch không? |
| Authorization Services | Khả năng quản lý tài nguyên, scope và chính sách theo mô hình được cấu hình | Có chủ ý sử dụng cơ chế này hay chỉ cần API tự kiểm tra token? |

Một số tính năng nâng cao như token exchange có điều kiện hỗ trợ, chính sách và cấu hình riêng. Không giả định rằng bật một capability thông thường sẽ tự cho phép mọi cách trao đổi hoặc chuyển đổi token.

## 5. Standard Flow cho ứng dụng có người dùng

Standard Flow gắn với Authorization Code Flow. Ứng dụng đưa người dùng tới Keycloak, nhận code tại callback rồi trao đổi code lấy token theo điều kiện giao thức.

```text
Ứng dụng
  -> trình duyệt tới Keycloak
  -> người dùng xác thực
  -> callback nhận code
  -> token endpoint
  -> token và phiên ứng dụng theo cấu hình
```

Đây là hướng thiết kế phù hợp cho nhiều ứng dụng web, SPA và native khi được cấu hình với các biện pháp cần thiết.

### Bật Standard Flow chưa phải cấu hình hoàn chỉnh

Cần xác định thêm:

- Callback chính xác và những URI không được phép.
- PKCE theo loại client và chính sách, thường dùng phương thức S256 trong thiết kế hỗ trợ.
- Cách client xác thực nếu đó là confidential client.
- `state`, `nonce` khi áp dụng và liên kết giao dịch.
- Client scope, role scope mappings, mapper và audience.
- Cách ứng dụng giữ trạng thái phiên và token.
- Chính sách xác thực của realm, MFA và các bước bắt buộc.

Không cho rằng Standard Flow tự bật mọi bảo vệ. Một số điều kiện cần được cấu hình bằng tham số client, chính sách client hoặc thư viện giao thức thích hợp.

## 6. Client authentication: điều kiện về danh tính client

Client authentication khác với việc xác thực người dùng. Nó cho phép một client chứng minh danh tính ở những bước giao thức có yêu cầu, bằng secret, khóa hoặc cơ chế được triển khai hỗ trợ và cấu hình.

### Web có backend

Backend có thể giữ credential trong nơi quản lý bí mật. Nó thực hiện các lời gọi giao thức ở phía máy chủ theo thiết kế và không gửi secret tới trình duyệt.

Có thể sử dụng Standard Flow với client authentication, cùng PKCE theo chính sách. Việc giữ secret không loại bỏ nhu cầu kiểm tra callback, state hoặc token.

### SPA và native

Một secret nằm trong gói JavaScript hoặc ứng dụng được phân phối có thể bị trích xuất. Không cấu hình chúng như confidential client chỉ để điền được trường secret.

Thiết kế public client với luồng phù hợp, PKCE và callback tương ứng. Nếu dùng kiến trúc có backend giữ token thay cho trình duyệt, đánh giá client theo vai trò của backend đó thay vì theo giao diện bên ngoài.

### Dịch vụ nền

Dịch vụ dùng client credentials cần cơ chế xác thực client phù hợp và quản lý credential như một bí mật vận hành. Cấp credential không tự tạo quyền nghiệp vụ; còn phải cấu hình service account roles và phạm vi token.

## 7. Implicit Flow: không bật theo thói quen

Implicit Flow đưa token qua kênh trình duyệt theo đặc điểm của luồng, thay vì chỉ trả code để trao đổi ở token endpoint. Nó xuất hiện trong nhiều tích hợp cũ, nhưng không nên được chọn cho một thiết kế mới chỉ vì ứng dụng chạy trong trình duyệt.

Authorization Code với PKCE cung cấp một hướng thiết kế phù hợp hơn cho nhiều ứng dụng hiện đại, bao gồm public client.

Khi gặp một ứng dụng cũ sử dụng implicit:

1. Xác định thư viện và response type thực tế.
2. Kiểm tra khả năng chuyển sang code với PKCE.
3. Lập kế hoạch chuyển đổi callback, trạng thái phiên và cách xử lý token.
4. Kiểm tra trước khi tắt capability cũ.
5. Xác nhận client không còn chấp nhận luồng ngoài hợp đồng.

Không bật cả implicit và code chỉ để dự phòng nếu ứng dụng không có một nhu cầu được xác định. Một đường đăng nhập dự phòng vẫn là một đường phải bảo vệ và kiểm tra.

## 8. Direct Access Grants và việc nhận mật khẩu trực tiếp

Direct Access Grants cho phép một kiểu tích hợp trong đó client chuyển credential người dùng trực tiếp tới endpoint tương ứng, thay vì người dùng hoàn tất luồng xác thực qua giao diện Keycloak.

Trong thiết kế mới, không chọn hướng này chỉ để giữ mọi màn hình đăng nhập trong ứng dụng. Các hệ quả gồm:

- Ứng dụng phải tiếp xúc với mật khẩu người dùng.
- Ranh giới trách nhiệm xác thực bị mở rộng ra nhiều ứng dụng.
- Khó hoặc không đáp ứng đầy đủ các bước tương tác như required actions và những phương thức xác thực dựa trên trình duyệt.
- Các thay đổi chính sách xác thực có thể cần thay đổi ở client.
- Một đường nhận credential bổ sung làm tăng phạm vi cần bảo vệ và theo dõi.

Nếu một tích hợp cũ đang dùng, cần ghi nhận chủ sở hữu, phạm vi cần thiết và kế hoạch thay thế. Không mở cho tất cả client để thuận tiện viết script hoặc thử nghiệm token.

### Không dùng grant như cách bỏ qua MFA

Nếu một luồng không đáp ứng được bước xác thực mà chính sách yêu cầu, cách giải quyết là chọn luồng đáp ứng được chính sách. Không hạ mức xác thực của người dùng chỉ để một lời gọi token đơn giản hoạt động.

Một script quản trị hoặc công việc nền không nhất thiết phải mượn username/password của một nhân viên. Nếu công việc có danh tính riêng, hãy đánh giá service account với quyền tối thiểu.

## 9. Service accounts và client credentials

Service account phù hợp khi dịch vụ hoạt động bằng danh tính của chính nó, chẳng hạn tiến trình đồng bộ kho hoặc tác vụ định kỳ.

```text
stock-sync-service
  -> xác thực client tại token endpoint
  -> grant_type=client_credentials
  -> nhận access token của danh tính dịch vụ
  -> gọi orders-api trong phạm vi được cấp
```

Một yêu cầu khái niệm:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <co-che-xac-thuc-client-da-cau-hinh>

grant_type=client_credentials
```

Đây là thông điệp minh họa, không phải một header xác thực có thể sử dụng trực tiếp. Dùng thư viện và cơ chế quản lý credential phù hợp; không ghi secret vào tài liệu, repository hoặc log.

### Ba lớp cần cấu hình

| Lớp | Nội dung |
|---|---|
| Cho phép luồng | Khả năng service account/client credentials được bật theo điều kiện của client |
| Danh tính và quyền | Credential của client, role của service account và phạm vi role được phép đưa vào token |
| API đích | Audience, quyền hành động, tenant hoặc phạm vi dữ liệu và kiểm tra token |

Bật service account không tự cho phép `orders-api:order-editor`. Gán role nhưng không có scope hoặc mapper phù hợp cũng có thể khiến token thiếu claim mà API cần.

### Không giả danh người dùng một cách ngầm định

Token dịch vụ thường biểu diễn danh tính dịch vụ, không phải một nhân viên đang có mặt và vừa thực hiện MFA.

Nếu nghiệp vụ cần hành động thay mặt người dùng, phải thiết kế cơ chế ủy quyền, trao đổi token hoặc mô hình khác được hệ thống hỗ trợ một cách rõ ràng. Không thêm một header `userId` do dịch vụ tùy ý chọn rồi coi đó là bằng chứng người dùng đã xác thực.

### Tách client khi nhu cầu có ranh giới khác nhau

Một ứng dụng web vừa có người dùng vừa có tác vụ nền có thể được thiết kế với nhiều client: một cho đăng nhập tương tác, một cho công việc nền. Cách này giúp tách credential, role, scope, người sở hữu và vòng đời.

Không bắt buộc phải tách trong mọi hệ thống, nhưng phải đánh giá phạm vi ảnh hưởng nếu dùng chung. Lộ credential công việc nền không nên mở ra mọi đường truy cập của ứng dụng chỉ vì tiện quản lý một client.

## 10. Device Authorization Grant cho thiết bị hạn chế đầu vào

Một thiết bị có màn hình nhỏ hoặc không thuận tiện nhập credential có thể dùng luồng trong đó người dùng xác nhận trên một thiết bị khác.

```text
1. Thiết bị yêu cầu một giao dịch đăng nhập.
2. Thiết bị hiển thị mã và địa chỉ xác nhận theo giao thức.
3. Người dùng mở địa chỉ trên trình duyệt của thiết bị khác.
4. Người dùng đăng nhập và xác nhận giao dịch phù hợp.
5. Thiết bị lấy kết quả bằng cách thăm dò theo điều kiện giao thức.
```

Chỉ bật khi ứng dụng thực sự triển khai luồng này và Keycloak đang sử dụng hỗ trợ nó.

Cần kiểm tra:

- Thời hạn giao dịch và mã xác nhận.
- Khoảng thăm dò, giới hạn và các phản hồi điều tiết tương ứng.
- Cách người dùng nhận diện ứng dụng hoặc thiết bị đang được cấp quyền.
- Cách giảm nhầm lẫn và lừa người dùng xác nhận một giao dịch của kẻ khác.
- Scope, audience và quyền token sau khi hoàn tất.

Không coi mã ngắn hiển thị trên thiết bị là một mật khẩu dài hạn. Thiết bị cần quản lý token và các bí mật vận hành theo chính sách riêng sau khi đăng nhập.

## 11. CIBA và các khả năng nâng cao

CIBA hướng tới những kịch bản xác thực qua kênh tách biệt, trong đó client không đơn giản chuyển trình duyệt tới một callback theo mô hình code flow thông thường.

Khả năng này cần hệ thống xác nhận, chính sách liên kết chủ thể với giao dịch, trải nghiệm người dùng và cơ chế vận hành tương ứng. Một công tắc được bật không tự tạo đầy đủ giải pháp xác thực ngoài băng.

Tương tự, token exchange hoặc khả năng nâng cao khác cần được đánh giá theo:

- Phiên bản và feature được triển khai.
- Loại client và cơ chế xác thực.
- Chủ thể đầu vào, đối tượng nhận và phạm vi token đầu ra.
- Quyền được phép chuyển đổi hoặc ủy quyền.
- Những đường phát hành token cần bị chặn.

Nếu ứng dụng không có nhu cầu được xác định, giữ khả năng đó ngoài cấu hình mục tiêu. Không dùng tính năng nâng cao để tránh phải mô tả rõ ai được hành động thay ai.

## 12. Authorization Services không phải điều kiện bắt buộc cho mọi API

Keycloak có khả năng quản lý tài nguyên, scope và chính sách ủy quyền theo mô hình Authorization Services khi được sử dụng phù hợp. Đây là một lựa chọn kiến trúc, không phải công tắc cần bật trên mọi client có API.

Một API có thể xác minh access token, kiểm tra role và điều kiện tài nguyên bằng chính sách của nó mà không sử dụng đầy đủ cơ chế này.

Trước khi bật, cần trả lời:

- Tài nguyên và scope được quản lý ở đâu.
- Bên nào ra quyết định và bên nào thực thi.
- Ứng dụng có tích hợp để hỏi hoặc áp dụng quyết định đó không.
- Chính sách tenant, quyền sở hữu và dữ liệu động được giải quyết thế nào.
- Hành vi khi dịch vụ quyết định quyền không khả dụng là gì.

Bật capability mà ứng dụng không sử dụng không làm API tự được bảo vệ. Nó có thể tạo thêm cấu hình, endpoint hoặc danh tính cần quản trị mà chưa mang lại chức năng mong muốn.

## 13. Ma trận cấu hình theo loại ứng dụng

Bảng sau là điểm bắt đầu thiết kế; còn cần kiểm tra khả năng phiên bản, thư viện và chính sách tổ chức.

| Loại ứng dụng | Luồng mục tiêu thường phù hợp | Khả năng nên đánh giá bật | Khả năng thường không cần |
|---|---|---|---|
| Web có backend giữ credential | Authorization Code, PKCE theo chính sách | Standard Flow, client authentication | Implicit, Direct Access Grants, service account nếu không có tác vụ nền |
| SPA thuần trình duyệt | Authorization Code với PKCE | Standard Flow cho public client | Secret dùng chung, implicit theo thói quen, service account trong trình duyệt |
| Native application | Authorization Code với PKCE | Standard Flow và callback phù hợp nền tảng | Secret nhúng, Direct Access Grants chỉ để tránh trình duyệt |
| Dịch vụ nền | Client credentials | Client authentication, service account | Đăng nhập tương tác nếu không có nhu cầu riêng |
| Thiết bị hạn chế đầu vào | Device Authorization Grant khi phù hợp | Capability thiết bị và điều kiện giao thức | Mở mọi grant để thử khả năng |
| API chỉ nhận token | Xác minh token từ client gọi | Cấu hình audience/role nếu kiến trúc cần | Tự mở luồng đăng nhập chỉ vì API kiểm tra JWT |

Không dùng bảng như một tập giá trị mặc định cứng. Ví dụ một ứng dụng có backend-for-frontend cần được đánh giá theo vị trí xử lý token và credential thực tế, không theo tên “SPA” trên bản thiết kế giao diện.

## 14. Bật đúng luồng vẫn cần cấu hình đúng token

Một client nhận được token thành công chưa chắc đã nhận đúng token cho API cần gọi.

Cần kiểm tra:

- Issuer đúng realm.
- Audience phù hợp resource server.
- Scope và client scopes được áp dụng như thiết kế.
- Full Scope Allowed và role scope mappings không làm token mang quá nhiều quyền.
- Mapper đưa đúng claim và không lấy quyền từ thuộc tính người dùng tự sửa.
- Chủ thể đúng là người dùng hay service account.
- Thời hạn, refresh, offline access nếu có phù hợp với nhu cầu.

Ví dụ lỗi thường gặp:

```text
Client credentials hoạt động
  -> token được phát hành
  -> API từ chối vì không có invoice-reader
```

Đây có thể là lỗi cấp role, scope hoặc mapper. Bật thêm Standard Flow hay Direct Access Grants không giải quyết đúng nguyên nhân.

Ngược lại, token có role nhưng sai audience phải bị API từ chối. Bật nhiều capability không thay thế kiểm tra đối tượng nhận token.

## 15. Chính sách xác thực và capability là hai lớp

Standard Flow cho phép một đường tương tác. Những yếu tố như mật khẩu, OTP, passkey, liên kết IdP và yêu cầu xác thực mạnh được quyết định bởi chính sách và luồng xác thực liên quan.

Nếu dùng authentication flow override cho client, cần hiểu rằng đang thay đổi chính sách xác thực của đường đó, không chỉ lựa chọn một grant.

Cần kiểm tra:

- Những người nào bắt buộc MFA và ở thời điểm nào.
- Các required actions có được hoàn tất đúng không.
- Đăng nhập qua IdP bên ngoài có đáp ứng mức tin cậy cần thiết không.
- Một luồng khác đang bật có làm điều kiện đó bị bỏ qua không.
- Có yêu cầu xác thực lại cho thao tác nhạy cảm không.

Không suy rằng người dùng có phiên SSO là mọi nghiệp vụ đều đã được xác thực ở mức đủ mạnh. Capability của client, mức xác thực và quyền nghiệp vụ phải được nối với nhau bằng chính sách rõ ràng.

## 16. Kiểm tra các luồng phải bị chặn

Một bộ kiểm tra chỉ có đường thành công chưa chứng minh cấu hình tối thiểu.

Ví dụ hợp đồng cho `employee-portal`:

```text
Cho phép:
  Authorization Code với điều kiện PKCE và xác thực client đã thống nhất.

Không cho phép:
  Luồng implicit.
  Nhận password trực tiếp.
  Client credentials khi ứng dụng không có danh tính nền.
  Các grant nâng cao ngoài hợp đồng.
```

Ma trận kiểm tra:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Code flow hợp lệ | Đăng nhập thành công theo chính sách |
| Thiếu hoặc sai PKCE khi bắt buộc | Giao dịch bị từ chối ở bước tương ứng |
| Sai credential của confidential client | Không đổi code hoặc nhận token bằng danh tính client đó |
| Redirect URI ngoài danh sách | Không gửi kết quả tới đích đó |
| Yêu cầu response type thuộc implicit khi đã tắt | Không phát hành kết quả theo luồng bị cấm |
| Yêu cầu password grant khi đã tắt | Không phát hành token theo grant đó |
| Yêu cầu client credentials khi không cho phép | Không nhận token dịch vụ |
| Service account có token nhưng thiếu role | API từ chối nghiệp vụ |
| Token đúng role nhưng sai audience | API từ chối theo hợp đồng xác minh |
| Người dùng có role nhưng khác tenant | API từ chối tài nguyên ngoài phạm vi |

Tên lỗi và HTTP status cụ thể phụ thuộc bước giao thức cùng cấu hình. Tiêu chí cốt lõi là không có token hoặc truy cập ngoài hợp đồng, đồng thời thông báo không làm lộ credential hay dữ liệu nhạy cảm.

## 17. Giảm capability trên client đang hoạt động

Tắt một capability không được ứng dụng dùng là thay đổi có thể giảm phạm vi tấn công, nhưng cần xác định đúng các phụ thuộc trước khi áp dụng.

### Bước 1: kiểm kê luồng thực tế

Đọc cấu hình ứng dụng và dữ liệu vận hành phù hợp để xác định grant, response type, chủ thể và API đích. Không thu thập mật khẩu hoặc token đầy đủ chỉ để thống kê luồng.

### Bước 2: xác định cấu hình mục tiêu

Ghi rõ mỗi capability bật vì nhu cầu gì, ai sở hữu nhu cầu đó và điều kiện bảo vệ tương ứng.

### Bước 3: chuyển đổi tích hợp cũ nếu cần

Ví dụ chuyển implicit sang code với PKCE hoặc thay script dùng mật khẩu nhân viên bằng một service account được cấp quyền hẹp. Việc chuyển đổi cần kiểm tra danh tính và quyền, không chỉ đổi tham số grant.

### Bước 4: kiểm tra cả hai chiều

Luồng mục tiêu phải thành công; luồng bị loại phải thất bại. Kiểm tra người dùng thông thường, nhóm đặc quyền, dịch vụ nền và các client scopes liên quan.

### Bước 5: áp dụng và theo dõi

Theo dõi lỗi xác thực client, grant không được phép, lỗi thiếu quyền ở API và sự khác biệt giữa người dùng với service account. Không bật lại mọi khả năng khi chưa xác định nguyên nhân lỗi.

### Bước 6: cập nhật nguồn cấu hình

Sửa template, cấu hình tự động, import và tài liệu vận hành để capability không bị bật trở lại ở lần triển khai tiếp theo.

## 18. Token, phiên và credential sau thay đổi

Tắt một đường cấp token không đồng nghĩa mọi token hoặc phiên được tạo trước đó đã mất hiệu lực.

Cần kiểm tra riêng:

- Access token cũ được API chấp nhận đến khi nào.
- Refresh token còn có thể được sử dụng thế nào theo cấu hình và trạng thái phiên.
- Offline access nếu triển khai cho phép.
- Phiên Keycloak và phiên do ứng dụng tự quản.
- Credential client có cần luân chuyển hoặc thu hồi không.
- API key hoặc bí mật khác nằm ngoài Keycloak.

Nếu phát hiện một capability đã bị lạm dụng, kế hoạch xử lý cần dựa trên đường truy cập thực tế và bằng chứng. Không kết luận hoàn tất chỉ vì công tắc hiện tại đã tắt.

Ngược lại, không cần xóa mọi tài khoản người dùng để bỏ một grant không cần thiết. Hãy xử lý đúng client, credential, phiên và quyền bị ảnh hưởng.

## 19. Một bản hợp đồng capability có thể review

Ví dụ cho một ứng dụng web có backend:

```text
Client: employee-portal
Realm: company
Chủ thể: người dùng tương tác
Nơi giữ credential: backend và hệ thống quản lý bí mật

Luồng cho phép:
  Authorization Code
  PKCE theo chính sách đã cấu hình
  Xác thực client theo cơ chế được chọn

Luồng không sử dụng:
  Implicit
  Direct Access Grants
  Client credentials
  Device Grant và CIBA

API đích:
  profile-api

Quyền token:
  Chỉ những role và claim cần thiết cho profile-api

Kiểm tra bắt buộc:
  Callback chính xác
  Liên kết giao dịch
  Token đúng issuer/audience
  MFA theo chính sách
  Các grant ngoài hợp đồng bị từ chối
```

Nếu sau này cần tác vụ nền, review nhu cầu đó như một thay đổi danh tính và quyền mới. Có thể tạo client riêng thay vì mở rộng hợp đồng ban đầu mà không đánh giá credential và phạm vi ảnh hưởng.

## 20. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Bật tất cả capability để tích hợp dễ hơn | Chọn từ loại ứng dụng và chủ thể, kiểm tra luồng bị chặn |
| SPA có một secret nên là confidential client | Đánh giá nơi giữ bí mật thực tế; không nhúng secret dùng chung |
| Có backend thì phải bật service account | Chỉ bật khi có nhu cầu danh tính dịch vụ riêng |
| Standard Flow tự bảo đảm MFA và PKCE | Cấu hình và kiểm tra từng điều kiện bảo vệ |
| Dùng Direct Access Grants để tránh giao diện Keycloak | Chọn luồng phù hợp chính sách và khả năng xác thực |
| Client credentials biểu diễn người dùng đang thao tác | Phân biệt danh tính dịch vụ với danh tính người dùng |
| API nhận JWT thì phải bật mọi luồng trên client API | Xác định API là resource server và mô hình audience/role thực tế |
| Authorization Services tự bảo vệ mọi endpoint | Cần mô hình chính sách và tích hợp thực thi rõ ràng |
| Bật thêm grant để sửa lỗi thiếu role | Kiểm tra nguồn role, scope, mapper và audience |
| Tắt capability là thu hồi mọi token cũ | Kiểm tra token, phiên, refresh và credential riêng |

## 21. Câu hỏi tự đánh giá

1. Những thông tin nào quyết định một ứng dụng nên là public hay confidential client?
2. Vì sao Standard Flow và client authentication là hai cấu hình khác nhau?
3. Một ứng dụng web không có công việc nền có cần service account không?
4. Khi nào token phải biểu diễn người dùng, và khi nào nên biểu diễn một dịch vụ?
5. Tại sao Direct Access Grants không nên là cách giải quyết việc một luồng yêu cầu MFA?
6. Device Grant cần những cơ chế nào ngoài một mã ngắn hiển thị trên màn hình?
7. Nếu client nhận được token nhưng API báo thiếu quyền, cần kiểm tra gì trước khi thay đổi capability?
8. Vì sao phải thử yêu cầu các grant đã bị tắt?
9. Sau khi tắt một capability, những dạng truy cập đã tồn tại nào cần được xem xét riêng?
10. Những nguồn cấu hình nào cần cập nhật để lần triển khai sau không mở lại luồng ngoài hợp đồng?

Cấu hình capability tốt mô tả rõ client được làm gì, bằng danh tính nào và qua đường giao thức nào. Bật ít nhưng đủ cho nhu cầu đã xác định, bảo vệ từng luồng và kiểm tra những đường phải bị chặn. Khi kết hợp với role, scope, audience và chính sách tài nguyên đúng, cấu hình client trở thành một hợp đồng dễ vận hành và dễ đánh giá hơn.