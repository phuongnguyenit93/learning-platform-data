# Issuer và việc ràng buộc cấu hình với provider tin cậy

## Mục tiêu bài học

Sau bài học, người học có thể giải thích `issuer` là định danh của nhà cung cấp xác thực hoặc authorization server; tìm và đọc metadata của provider; ràng buộc các endpoint và khóa xác minh với đúng issuer đã tin cậy; kiểm tra claim `iss` trong token và phản hồi ủy quyền; đồng thời nhận diện rủi ro khi ứng dụng tự động tin một issuer hoặc metadata không được kiểm soát.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module tập trung vào bảo mật định danh và quản lý quyền truy cập: phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, cũng như phòng vệ cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## Issuer là gì?

**Issuer** là định danh của thực thể phát hành token hoặc cung cấp dịch vụ xác thực/ủy quyền. Trong OIDC, issuer thường là OpenID Provider (OP). Trong OAuth 2.0, issuer định danh authorization server. Một issuer thường được biểu diễn bằng một URL, ví dụ:

```text
https://identity.example.com/tenant-a
```

Issuer giúp client trả lời câu hỏi: “Token hoặc phản hồi này được phát hành bởi nhà cung cấp nào?” Nó cũng là điểm neo để tìm metadata, xác định endpoint và khóa công khai mà client sẽ tin cậy.

Issuer không phải là tên hiển thị của nhà cung cấp, không phải `client_id`, cũng không nhất thiết trùng với domain của ứng dụng khách. Một tổ chức có thể vận hành nhiều issuer cho các tenant, môi trường hoặc miền danh tính khác nhau. Hai issuer có thể thuộc cùng một nhà cung cấp nhưng đại diện cho hai không gian tin cậy riêng.

Trong OIDC, ID token chứa claim `iss` cho biết issuer đã phát hành token. Client phải so sánh giá trị này với issuer mà client đã cấu hình và tin cậy. Nếu token tự khai báo một issuer khác, client phải từ chối token, kể cả khi chữ ký của token có vẻ hợp lệ.

## Vì sao issuer là ranh giới tin cậy?

Khi một ứng dụng tin cậy một issuer, ứng dụng thường gián tiếp tin một tập hợp thông tin liên quan:

- Authorization endpoint để chuyển người dùng đến đăng nhập và consent.
- Token endpoint để đổi authorization code hoặc refresh token lấy token.
- JWKS URI để lấy khóa công khai dùng xác minh chữ ký token.
- UserInfo endpoint để lấy claim người dùng trong OIDC.
- Các endpoint như introspection và revocation nếu provider công bố và hệ thống sử dụng.
- Những chính sách, thuật toán và khả năng giao thức được mô tả trong metadata.

Nếu ứng dụng chọn nhầm issuer hoặc lấy metadata từ nguồn không đáng tin, toàn bộ các endpoint và khóa được lấy theo có thể bị điều khiển bởi kẻ tấn công. Khi đó, ứng dụng có thể chuyển người dùng đến trang đăng nhập giả, gửi authorization code đến máy chủ sai, hoặc chấp nhận token được ký bằng khóa của bên không được phép.

Vì vậy, kiểm tra issuer không chỉ là kiểm tra một chuỗi trong token. Đây là cách liên kết danh tính của provider với cấu hình giao thức mà ứng dụng sử dụng.

## Metadata của provider giúp ích như thế nào?

Provider thường công bố tài liệu metadata để client biết các endpoint và khả năng mà server hỗ trợ. Với OIDC Discovery, tài liệu thường được gọi là OpenID Provider Configuration. Với OAuth 2.0, Authorization Server Metadata được mô tả trong RFC 8414. Tên tài liệu và đường dẫn discovery có thể khác nhau theo giao thức, nhưng ý tưởng chung là provider công bố một cấu hình máy đọc được.

Ví dụ metadata OIDC rút gọn:

```json
{
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "userinfo_endpoint": "https://identity.example.com/tenant-a/userinfo",
  "jwks_uri": "https://identity.example.com/tenant-a/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

Đây là dữ liệu minh họa, không phải cấu hình của một provider thực. Trong metadata đầy đủ có thể có nhiều trường hơn, chẳng hạn grant type được hỗ trợ, phương thức xác thực tại token endpoint, scope, claim, thuật toán ký, endpoint revocation hoặc introspection.

Các trường quan trọng:

| Trường | Ý nghĩa | Cách client sử dụng |
|---|---|---|
| `issuer` | Định danh chính thức của provider. | So khớp chính xác với issuer đã cấu hình và với claim `iss` trong ID token. |
| `authorization_endpoint` | Nơi nhận yêu cầu authorize. | Chuyển user agent đến đúng provider để đăng nhập và consent. |
| `token_endpoint` | Nơi đổi code hoặc làm mới token. | Gửi yêu cầu token qua kênh phù hợp, thường là back-channel với web có backend. |
| `jwks_uri` | Nơi công bố bộ khóa công khai (JWKS). | Lấy khóa phù hợp để xác minh chữ ký token do issuer phát hành. |
| `userinfo_endpoint` | Nơi trả claim về người dùng trong OIDC. | Gọi bằng access token có quyền phù hợp và kiểm tra phản hồi theo quy tắc OIDC. |
| `token_endpoint_auth_methods_supported` | Các phương thức xác thực client mà token endpoint hỗ trợ. | Chọn phương thức phù hợp với loại client và cấu hình đăng ký. |
| `id_token_signing_alg_values_supported` | Thuật toán ký ID token được provider hỗ trợ. | Đối chiếu với chính sách thuật toán được client cho phép. |

Metadata giúp giảm việc cấu hình endpoint thủ công và cung cấp thông tin nhất quán. Tuy nhiên, metadata không tự chứng minh rằng provider đáng tin. Client chỉ nên tải metadata từ issuer đã được chọn qua một cơ chế tin cậy, thường là cấu hình được quản trị hoặc danh sách provider được phép.

## Quy trình ràng buộc cấu hình với provider tin cậy

Một quy trình an toàn thường có các bước sau:

1. **Chọn issuer từ nguồn đáng tin.** Issuer có thể được cấu hình sẵn bởi tổ chức, lấy từ danh sách nhà cung cấp đã được phê duyệt hoặc được quản trị viên thiết lập. Không tự tin một URL issuer chỉ vì người dùng nhập vào.
2. **Kiểm tra định dạng và chính sách issuer.** Xác định scheme, host và path được phép. Trong hệ thống production, thường yêu cầu HTTPS và giới hạn host/domain theo chính sách. Nếu hỗ trợ nhiều tenant, mỗi tenant phải được ánh xạ đến issuer hợp lệ.
3. **Lấy metadata từ discovery endpoint đúng chuẩn.** Tạo URL discovery theo quy tắc của giao thức hoặc dùng discovery URL do provider tin cậy cung cấp. Gửi request qua HTTPS và xác minh chứng thư TLS.
4. **So khớp issuer trong metadata.** Giá trị `issuer` trong tài liệu phải khớp chính xác với issuer ban đầu mà client muốn tin cậy. Nếu khác, dừng quá trình cấu hình và từ chối metadata.
5. **Kiểm tra endpoint và khả năng được công bố.** Xác nhận các endpoint cần dùng tồn tại, có scheme và host phù hợp chính sách. Kiểm tra phương thức xác thực client, response type, grant type và thuật toán được hỗ trợ trước khi sử dụng.
6. **Lưu cấu hình đã xác minh.** Gắn metadata, endpoint và JWKS URI với đúng issuer. Không để dữ liệu do request hoặc token không tin cậy cung cấp ghi đè cấu hình provider.
7. **Xác minh mọi token theo issuer đó.** Khi nhận ID token, kiểm tra chữ ký bằng khóa thuộc JWKS URI đã ràng buộc, rồi so khớp claim `iss` với issuer đã cấu hình. Kiểm tra thêm audience, thời hạn, nonce và các claim bắt buộc theo OIDC.

```mermaid
flowchart TD
    A[Issuer từ cấu hình được tin cậy] --> B[Kiểm tra URL và chính sách HTTPS]
    B --> C[Tải metadata từ discovery endpoint]
    C --> D{Metadata issuer khớp chính xác?}
    D -- Không --> X[Từ chối provider]
    D -- Có --> E[Kiểm tra endpoint và khả năng]
    E --> F[Ràng buộc metadata và JWKS với issuer]
    F --> G[Nhận token]
    G --> H[Xác minh chữ ký bằng khóa tin cậy]
    H --> I{Claim iss khớp issuer?}
    I -- Không --> X
    I -- Có --> J[Kiểm tra aud, exp, nonce và claim khác]
    J --> K[Chấp nhận token nếu mọi kiểm tra hợp lệ]
```

Điểm quyết định là nguồn gốc của issuer được xác lập trước khi dùng metadata. Nếu ứng dụng để token hoặc URL do người dùng cung cấp quyết định nơi tải khóa xác minh, kẻ tấn công có thể tự tạo một hệ thống giả và khiến ứng dụng tin token của nó.

## So khớp `issuer` phải chính xác

Trong OIDC, giá trị `iss` trong ID token phải khớp chính xác với issuer của provider mà client tin cậy. Không nên tự chuẩn hóa URL theo cách làm thay đổi định danh, ví dụ tự ý bỏ path, thêm/bớt dấu `/` cuối, đổi chữ hoa/thường ở phần path hoặc thay một hostname bằng hostname được cho là tương đương.

Ví dụ, nếu client được cấu hình với:

```text
https://identity.example.com/tenant-a
```

thì token có `iss` là:

```text
https://identity.example.com/tenant-b
```

phải bị từ chối, dù hai tenant được vận hành bởi cùng một nhà cung cấp. Tương tự, không coi một issuer HTTP và issuer HTTPS là cùng một giá trị. Hãy dùng phép so sánh theo quy tắc của đặc tả, không tự viết logic “gần giống URL” để bỏ qua khác biệt.

Với OAuth Authorization Server Metadata theo RFC 8414, trường `issuer` trong metadata cũng phải khớp issuer identifier được dùng để lấy metadata. Quy tắc này giúp ngăn client vô tình gắn metadata của authorization server khác vào cấu hình hiện tại.

## Xác minh token gắn với issuer

Đối với ID token OIDC, xác minh chữ ký chỉ là một phần của quá trình. Client cần xác minh token theo ngữ cảnh của giao dịch và provider đã tin cậy:

- **Chữ ký:** dùng khóa công khai lấy từ JWKS URI đã được metadata tin cậy công bố. Chỉ cho phép thuật toán ký nằm trong chính sách đã cấu hình; không tin thuật toán chỉ vì token tự khai báo trong header.
- **Issuer (`iss`):** so khớp chính xác với issuer đã cấu hình. Đây là kiểm tra bắt buộc để xác nhận token thuộc đúng provider.
- **Audience (`aud`):** phải bao gồm Client ID của ứng dụng nhận ID token. Token phát hành cho client khác không được chấp nhận.
- **Thời hạn (`exp`, `iat` và các claim thời gian cần thiết):** từ chối token hết hạn hoặc có giá trị thời gian không hợp lệ theo chính sách và độ lệch đồng hồ được cho phép.
- **Nonce:** nếu client gửi nonce trong yêu cầu OIDC, phải kiểm tra nonce trong ID token khớp với giao dịch đang chờ.
- **Các claim và ngữ cảnh khác:** kiểm tra `azp` khi áp dụng, trạng thái xác thực hoặc `auth_time` nếu yêu cầu có `max_age`, và các quy tắc bổ sung của ứng dụng.

Access token cũng cần được resource server xác minh đúng ngữ cảnh. Nếu access token là JWT, resource server phải kiểm tra issuer, audience, chữ ký và quyền theo chính sách API. Nếu access token là opaque token, resource server có thể dùng introspection hoặc cơ chế xác minh được provider hỗ trợ. Không được mặc định mọi access token đều là JWT hoặc dùng ID token thay cho access token.

## Ràng buộc JWKS và quản lý luân chuyển khóa

JWKS là tập hợp khóa công khai mà provider công bố tại `jwks_uri`. Khi xác minh chữ ký JWT, client hoặc resource server chọn khóa phù hợp, thường dựa trên `kid` trong header JWT. `kid` chỉ là gợi ý để chọn khóa trong tập khóa đã tin cậy; nó không phải bằng chứng rằng khóa đó đáng tin.

Một số nguyên tắc:

- Chỉ tải JWKS từ URI gắn với issuer đã xác minh qua metadata đáng tin cậy.
- Không lấy URL khóa từ header JWT hoặc tham số do bên gửi token kiểm soát rồi tải tùy ý.
- Kiểm tra khóa phù hợp với thuật toán và mục đích sử dụng; không dùng một khóa bất kỳ trong JWKS cho mọi thuật toán.
- Cache JWKS theo chính sách hợp lý để giảm tải, nhưng phải hỗ trợ cập nhật khi provider luân chuyển khóa.
- Nếu JWT có `kid` chưa biết, có thể làm mới JWKS một cách có kiểm soát rồi thử xác minh lại. Nếu vẫn không tìm thấy khóa phù hợp hoặc chữ ký sai, từ chối token.
- Khi provider bỏ khóa cũ, cần tôn trọng thời gian chuyển tiếp và thời hạn token theo chính sách; không giữ khóa đã bị thu hồi vô thời hạn.

Luân chuyển khóa có thể khiến provider ký token bằng khóa mới trong khi client vẫn đang cache JWKS cũ. Cơ chế làm mới cache cần cân bằng giữa tính sẵn sàng và khả năng phản ứng khi khóa bị thu hồi. Không được bỏ qua xác minh chữ ký chỉ vì endpoint JWKS tạm thời không truy cập được.

## Rủi ro khi tin issuer hoặc metadata không đúng cách

### Chấp nhận issuer do người dùng tùy ý nhập

Một ứng dụng cho phép người dùng nhập URL issuer rồi tự động tải discovery metadata có thể trở thành điểm truy cập đến máy chủ không đáng tin. Trong môi trường máy chủ, URL do người dùng kiểm soát còn có thể tạo rủi ro SSRF nếu ứng dụng truy cập địa chỉ nội bộ, localhost hoặc endpoint quản trị.

Biện pháp giảm thiểu là dùng danh sách issuer được phép, quy trình onboarding provider có kiểm soát, kiểm tra host và địa chỉ đích theo chính sách mạng, giới hạn redirect khi tải metadata và không cho phép truy cập các vùng mạng nội bộ không cần thiết. Nếu sản phẩm thật sự cần hỗ trợ tenant tự cấu hình, phải thiết kế một quy trình xác minh và phê duyệt riêng.

### Metadata bị thay thế hoặc lấy từ nguồn sai

Nếu kết nối TLS không được xác minh, DNS hoặc proxy bị điều khiển, hay ứng dụng tải metadata từ URL sai, attacker có thể thay endpoint và JWKS URI. Client có thể bị chuyển hướng đến authorization server giả hoặc chấp nhận khóa của attacker.

Chỉ dùng metadata tải qua HTTPS từ issuer đã được tin cậy, xác minh chứng thư máy chủ, kiểm tra trường issuer khớp chính xác và ràng buộc kết quả với cấu hình provider đã chọn.

### Nhầm lẫn giữa nhiều authorization server

Ứng dụng có thể kết nối nhiều provider, ví dụ tài khoản doanh nghiệp và tài khoản cá nhân. Nếu client không biết phản hồi authorization đến từ server nào, kẻ tấn công có thể khai thác luồng xử lý nhầm provider (authorization server mix-up). Điều này đặc biệt nguy hiểm khi các callback hoặc token endpoint được dùng chung nhưng client không ràng buộc phản hồi với issuer ban đầu.

Khi hỗ trợ nhiều issuer, lưu issuer và cấu hình provider trong trạng thái giao dịch đăng nhập. Dùng redirect URI hoặc callback phân biệt nếu kiến trúc yêu cầu; kiểm tra tham số `iss` trong authorization response khi provider hỗ trợ cơ chế nhận diện issuer theo RFC 9207; và luôn xác minh issuer của ID token trước khi tạo phiên. Không để phản hồi từ provider A được gửi đến token endpoint của provider B.

### Tin nhầm `jwks_uri` hoặc khóa từ token

Nếu client tải khóa từ một URL do token cung cấp, attacker có thể tự xuất bản khóa của họ và ký token giả. Client phải lấy `jwks_uri` từ metadata đã ràng buộc với issuer tin cậy và chỉ xác minh token bằng khóa từ nguồn đó.

## Quản lý cấu hình nhiều provider

Một ứng dụng có thể hỗ trợ nhiều issuer. Khi đó, mỗi provider cần một bản cấu hình riêng, tối thiểu gồm:

| Thuộc tính cấu hình | Mục đích |
|---|---|
| Issuer identifier | Định danh chính xác của provider được tin cậy. |
| Discovery/metadata URI | Nguồn lấy metadata, được xác lập theo chính sách provider. |
| Authorization endpoint | Nơi chuyển user agent đến đăng nhập và consent. |
| Token endpoint | Nơi đổi code hoặc refresh token. |
| JWKS URI | Nguồn khóa công khai để xác minh chữ ký. |
| Client ID và phương thức xác thực | Xác định ứng dụng tại provider và cách client chứng minh quyền kiểm soát nếu cần. |
| Redirect URI và scope được phép | Giới hạn nơi nhận phản hồi và quyền ứng dụng được yêu cầu. |
| Chính sách thuật toán và thời hạn | Giới hạn loại token/chữ ký được chấp nhận và cách xử lý vòng đời. |

Không nên chỉ dùng tên hiển thị như “Đăng nhập công ty” làm khóa cấu hình. Tên hiển thị có thể trùng hoặc thay đổi; issuer mới là định danh giao thức cần dùng để ràng buộc. Với mỗi giao dịch đăng nhập, client cần lưu provider đã chọn cùng `state`, `nonce`, PKCE verifier và redirect URI tương ứng. Khi callback quay lại, client đối chiếu toàn bộ giao dịch trước khi đổi code hoặc tạo phiên.

## Ví dụ: kết nối hai provider khác nhau

Giả sử một cổng làm việc hỗ trợ đăng nhập qua provider doanh nghiệp và provider đối tác:

```text
Provider doanh nghiệp:
  issuer = https://login.corp.example/tenant-main
  client_id = work-portal
  jwks_uri = https://login.corp.example/tenant-main/keys

Provider đối tác:
  issuer = https://id.partner.example
  client_id = partner-portal
  jwks_uri = https://id.partner.example/keys
```

Khi người dùng chọn đăng nhập doanh nghiệp, ứng dụng tạo giao dịch gắn với issuer `https://login.corp.example/tenant-main`, chuyển trình duyệt đến authorization endpoint lấy từ metadata của issuer đó, rồi nhận callback. Sau khi đổi code, ứng dụng chỉ xác minh ID token bằng JWKS của provider doanh nghiệp và yêu cầu `iss` khớp đúng issuer doanh nghiệp.

Nếu callback chứa token có `iss=https://id.partner.example`, ứng dụng phải từ chối token trong giao dịch doanh nghiệp, kể cả khi token được ký đúng bằng khóa hợp lệ của provider đối tác. Token hợp lệ về mặt chữ ký nhưng thuộc sai issuer vẫn không hợp lệ đối với giao dịch hiện tại.

## Checklist khi tích hợp provider

- Issuer có đến từ nguồn cấu hình hoặc quy trình phê duyệt đáng tin cậy không?
- Kết nối discovery có dùng HTTPS và xác minh chứng thư không?
- `issuer` trong metadata có khớp chính xác issuer đã chọn không?
- Các endpoint có được lấy từ metadata đã xác minh và kiểm tra theo chính sách không?
- JWKS có được gắn với issuer cụ thể và cache/refresh an toàn không?
- ID token có được xác minh chữ ký, `iss`, `aud`, thời hạn, nonce và claim cần thiết không?
- Nếu có nhiều provider, giao dịch đăng nhập có được ràng buộc với đúng issuer từ đầu đến callback không?
- Có giới hạn issuer được phép, kiểm soát redirect và phòng SSRF khi hỗ trợ cấu hình provider động không?
- Khi metadata hoặc khóa thay đổi, hệ thống có quy trình cập nhật, giám sát và xử lý lỗi rõ ràng không?

## Tự kiểm tra

1. Issuer khác Client ID ở điểm nào? Vì sao một provider có thể có nhiều issuer?
2. Vì sao client cần so khớp chính xác `issuer` trong metadata và claim `iss` trong ID token?
3. Metadata giúp client tìm authorization endpoint, token endpoint và JWKS URI như thế nào? Vì sao metadata vẫn cần được lấy từ nguồn tin cậy?
4. Vì sao không được tải khóa xác minh từ URL tùy ý do JWT header cung cấp?
5. Khi một ứng dụng hỗ trợ nhiều provider, làm thế nào để tránh gửi authorization code hoặc token đến nhầm issuer?
6. Vì sao chữ ký ID token hợp lệ chưa đủ để chấp nhận token?

Khi tích hợp OAuth/OIDC, hãy xác lập issuer đáng tin trước, lấy metadata từ đúng nguồn, ràng buộc endpoint và JWKS với issuer đó, rồi kiểm tra issuer cùng các claim còn lại trên từng token. Nếu bất kỳ mắt xích nào không khớp, hãy dừng luồng và từ chối phản hồi thay vì tự suy đoán provider mà token thuộc về.
