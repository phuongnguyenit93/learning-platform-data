# Chọn cấu hình issuer tin cậy trước khi kiểm tra token

ID Token trong OpenID Connect (OIDC) là JWT do OpenID Provider (OP) phát hành để client xác minh kết quả xác thực người dùng. Trước khi kiểm tra chữ ký hoặc sử dụng claim, client phải xác định **issuer nào được tin cậy**, lấy cấu hình và khóa xác minh từ nguồn tin cậy đó, rồi đối chiếu token với cấu hình đã chọn.

Issuer là bên chịu trách nhiệm phát hành ID Token. Claim `iss` bên trong token chỉ là dữ liệu do token tự khai báo; nó không tự chứng minh rằng issuer đáng tin. Nếu client đọc `iss` từ một token chưa xác minh rồi truy cập URL discovery hoặc `jwks_uri` tương ứng, kẻ tấn công có thể khiến ứng dụng lấy khóa từ máy chủ do họ kiểm soát. Vì vậy, cấu hình issuer phải bắt đầu từ thiết lập đáng tin cậy của ứng dụng hoặc tổ chức.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, việc chọn issuer là bước nền tảng để xác minh ID Token an toàn, phân biệt các môi trường và tenant, quản lý khóa ký cũng như phòng tránh giả mạo issuer. Các nguyên tắc áp dụng cho ứng dụng web, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Issuer là ai và vì sao phải tin cậy trước?

Trong OIDC, issuer là OP phát hành ID Token. Giá trị định danh issuer được biểu diễn bằng URL, ví dụ:

```text
https://identity.example.com
```

OP công bố metadata OIDC Discovery tại endpoint thường có dạng:

```text
https://identity.example.com/.well-known/openid-configuration
```

Metadata mô tả issuer và các endpoint/khả năng liên quan, chẳng hạn `authorization_endpoint`, `token_endpoint`, `userinfo_endpoint` và `jwks_uri`. Client dùng metadata để biết lấy khóa công khai ở đâu và giao tiếp với OP như thế nào.

Trong ID Token, claim `iss` phải xác định đúng issuer đã phát hành token. Tuy nhiên, token có thể được tạo bởi bất kỳ ai trước khi chữ ký được xác minh. Do đó, client không được coi giá trị `iss` chưa xác minh là chỉ dẫn đáng tin cậy để tự tìm máy chủ xác thực.

Quy trình an toàn là:

1. Ứng dụng có sẵn issuer được cấu hình hoặc chọn issuer từ danh sách được quản trị phê duyệt.
2. Client truy cập metadata discovery của issuer đó qua HTTPS.
3. Client kiểm tra trường `issuer` trong metadata trùng khớp chính xác với issuer đã cấu hình.
4. Client lấy `jwks_uri` từ metadata đã được xác minh và tải khóa công khai từ endpoint đó qua kênh tin cậy.
5. Khi nhận ID Token, client xác minh chữ ký bằng khóa của issuer đã chọn và kiểm tra claim `iss` trùng khớp issuer đó.

Không bắt đầu bằng cách lấy `iss` từ JWT chưa xác minh rồi tải metadata hoặc JWKS từ URL đó. Cách làm này có thể tạo lỗ hổng SSRF, cho phép token không tin cậy điều khiển máy chủ mà backend truy cập hoặc làm client tin khóa của kẻ tấn công.

## 2. Nguồn cấu hình issuer tin cậy

Client có thể nhận cấu hình issuer từ một số nguồn đáng tin cậy:

| Nguồn | Cách sử dụng | Kiểm soát cần có |
| --- | --- | --- |
| Cấu hình triển khai của ứng dụng | Issuer được đặt trong cấu hình theo môi trường như development, staging và production. | Chỉ người/quy trình có thẩm quyền được thay đổi; bảo vệ cấu hình khỏi chỉnh sửa trái phép. |
| Danh sách issuer do tổ chức quản lý | Ứng dụng doanh nghiệp cho phép một tập OP đã được phê duyệt. | Allowlist rõ ràng; mỗi issuer gắn với tenant, chính sách và client phù hợp. |
| Quy trình onboarding nhà cung cấp danh tính | Quản trị viên thêm một OP mới sau khi xác minh domain, metadata và chính sách tin cậy. | Có phê duyệt, kiểm tra domain và ghi nhận thay đổi. |
| Cấu hình tĩnh trong ứng dụng native | Ứng dụng chỉ kết nối đến OP đã được nhà phát hành ứng dụng lựa chọn. | Không cho đầu vào không tin cậy ghi đè issuer hoặc discovery URL. |

Nếu sản phẩm hỗ trợ nhiều issuer, mỗi issuer cần một cấu hình tin cậy riêng. Không dùng một chuỗi con domain hoặc wildcard rộng để coi mọi host tương tự là tin cậy. Ví dụ, `identity.example.com.attacker.test` không phải là `identity.example.com`; so sánh chuỗi tùy tiện có thể dẫn đến kiểm tra domain sai.

Với ứng dụng có lựa chọn tổ chức/tenant, tenant phải được xác định qua quy trình onboarding, domain đã xác minh hoặc thông tin đăng nhập được kiểm soát. Không cho người dùng nhập một URL issuer tùy ý rồi backend truy cập URL đó mà không có kiểm tra và phê duyệt.

## 3. Đọc OIDC Discovery từ issuer đã cấu hình

Sau khi chọn issuer, client lấy tài liệu discovery theo quy tắc OIDC. Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256", "ES256"]
}
```

Ví dụ trên chỉ minh họa các trường quan trọng. Metadata thực tế có thể chứa nhiều trường khác và danh sách thuật toán phụ thuộc OP.

Client cần kiểm tra:

- **Issuer trùng khớp:** giá trị `issuer` trong metadata phải bằng chính xác issuer đã cấu hình, bao gồm scheme, host, path và quy tắc dấu `/` theo định danh mà OP công bố.
- **Kết nối an toàn:** truy cập metadata và JWKS qua HTTPS, kiểm tra chứng thư máy chủ và không tắt xác minh TLS khi có lỗi.
- **Nguồn endpoint:** `jwks_uri` phải đến từ metadata của issuer đã được xác minh, không lấy từ header hoặc claim tùy ý trong JWT.
- **Chính sách chuyển hướng:** hạn chế hoặc kiểm tra redirect HTTP; không để metadata dẫn client đến endpoint ngoài phạm vi tin cậy nếu chính sách không cho phép.
- **Phạm vi mạng:** dịch vụ backend cần giới hạn nơi được phép truy cập để metadata không thể điều khiển truy vấn đến địa chỉ nội bộ nhạy cảm hoặc metadata service của hạ tầng.

### Issuer identifier phải được so sánh chính xác

Trong OIDC, `iss` trong ID Token phải khớp với issuer identifier của OP. Không nên tự chuẩn hóa rồi coi các chuỗi khác nhau là một, chẳng hạn:

```text
https://identity.example.com
https://identity.example.com/
http://identity.example.com
https://login.identity.example.com
```

Đây là các identifier khác nhau. Client phải dùng đúng giá trị được cấu hình và công bố. Nếu OP thay đổi issuer, đó là thay đổi cấu hình tin cậy cần được triển khai và phê duyệt có chủ đích.

## 4. Lấy và quản lý khóa xác minh từ JWKS

`jwks_uri` trong metadata trỏ đến tài liệu JSON Web Key Set (JWKS), chứa các khóa công khai mà OP dùng để xác minh chữ ký token. Một JWKS rút gọn có thể trông như sau:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "key-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

Client chọn khóa phù hợp dựa trên `kid` trong JOSE header của ID Token, đồng thời kiểm tra loại khóa và mục đích sử dụng. `kid` chỉ là gợi ý để tìm khóa trong JWKS; nó không phải bằng chứng xác thực. Nếu không tìm được khóa phù hợp, client phải từ chối xác minh cho đến khi lấy được JWKS mới từ nguồn tin cậy.

Các nguyên tắc quản lý JWKS:

- Chỉ tải JWKS từ `jwks_uri` lấy được từ metadata đã xác minh của issuer.
- Chỉ chấp nhận khóa phù hợp với thuật toán và mục đích ký đã cấu hình.
- Không chấp nhận khóa đối xứng hoặc khóa do token tự nhúng trong header nếu giao thức không quy định và issuer không được cấu hình tin cậy theo cách đó.
- Cache JWKS để giảm độ trễ và tải cho OP, nhưng phải có chính sách làm mới phù hợp với cache header hoặc cấu hình của nhà cung cấp.
- Khi gặp `kid` chưa biết, có thể làm mới JWKS một lần có kiểm soát; giới hạn tần suất để tránh request storm hoặc DoS.
- Hỗ trợ luân chuyển khóa: OP có thể công bố đồng thời khóa cũ và mới trong giai đoạn chuyển tiếp. Client không nên ghim cứng một `kid` duy nhất nếu nhà cung cấp có quy trình rotation.

Không tải JWKS từ `jku`, `x5u` hoặc URL do token header không tin cậy cung cấp, trừ khi một profile cụ thể quy định rõ và nguồn đã được ràng buộc an toàn. Với OIDC thông thường, client dùng `jwks_uri` trong metadata của issuer tin cậy.

## 5. Nhiều issuer và mô hình đa tenant

Một ứng dụng có thể hỗ trợ nhiều OP, ví dụ một ứng dụng SaaS cho phép người dùng đăng nhập bằng tổ chức của họ. Trong trường hợp này, ứng dụng phải xác định issuer dự kiến trước khi xác minh token.

Một cấu hình tenant có thể lưu:

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| Tenant nội bộ | `tenant-north` | Định danh tổ chức trong hệ thống ứng dụng. |
| Issuer được tin cậy | `https://login.example-idp.com/tenant-north/v2.0` | Ràng buộc token với OP/tenant cụ thể. |
| Discovery URL | URL discovery được xây dựng hoặc cung cấp theo quy tắc của OP đã chọn | Lấy metadata cho issuer đã được phê duyệt. |
| Client ID | `app-portal-123` | Xác định ứng dụng được nhận ID Token. |
| Chính sách đăng nhập | MFA bắt buộc, domain đã xác minh hoặc nhóm được phép | Áp dụng yêu cầu truy cập của tổ chức. |

Không nên cấu hình một issuer đa tenant quá rộng rồi chấp nhận bất kỳ tenant nào chỉ vì chữ ký hợp lệ. Nếu OP hỗ trợ issuer dạng template hoặc endpoint chung, client phải áp dụng quy tắc xác định tenant và issuer cụ thể theo tài liệu của nhà cung cấp, sau đó kiểm tra `iss` và các claim định danh tenant theo đúng hợp đồng.

Các lỗi thường gặp trong hệ thống đa tenant:

- Lấy `tenant_id` từ token chưa xác minh để chọn JWKS hoặc issuer.
- Chỉ kiểm tra hậu tố domain bằng phép so sánh chuỗi không an toàn.
- Dùng chung cache khóa giữa các issuer mà không phân vùng theo issuer.
- Chấp nhận ID Token được phát hành cho tenant khác hoặc client khác.
- Không ràng buộc phiên ứng dụng với tenant mà người dùng đã chọn lúc đăng nhập.

Cache metadata và JWKS nên được phân vùng theo issuer đã chuẩn hóa theo đúng định danh được cấu hình. Không dùng `kid` đơn lẻ làm khóa cache toàn cục vì nhiều issuer có thể dùng cùng một giá trị `kid` cho các khóa khác nhau.

## 6. Thứ tự kiểm tra ID Token sau khi đã chọn issuer

Chọn issuer tin cậy và lấy khóa xác minh là bước thiết lập trust. Sau đó client mới kiểm tra ID Token. Một quy trình tổng quát:

1. Lấy cấu hình issuer đã được ứng dụng chọn từ danh sách tin cậy.
2. Tải hoặc sử dụng metadata đã cache, xác nhận `metadata.issuer` khớp chính xác cấu hình.
3. Lấy JWKS từ `jwks_uri` đã xác minh và chọn khóa phù hợp với `kid`.
4. Kiểm tra thuật toán ký nằm trong allowlist mà ứng dụng chấp nhận và phù hợp với khóa.
5. Xác minh chữ ký JWT bằng khóa công khai của issuer.
6. Kiểm tra `iss` trong payload khớp chính xác issuer đã chọn.
7. Kiểm tra `aud` chứa `client_id` của ứng dụng; kiểm tra `azp` khi OIDC yêu cầu, đặc biệt khi có nhiều audience.
8. Kiểm tra `exp`, `iat` và các điều kiện thời gian liên quan; áp dụng clock skew nhỏ, có giới hạn.
9. Kiểm tra `nonce` khớp yêu cầu đang chờ nếu authorization request đã gửi nonce.
10. Chỉ sau khi mọi kiểm tra thành công mới sử dụng `sub` và các claim danh tính để tạo hoặc cập nhật phiên ứng dụng.

Thứ tự triển khai nội bộ có thể tối ưu, nhưng không được dùng claim chưa xác minh để quyết định tin issuer hoặc lấy khóa. Không chỉ giải mã JWT rồi coi nội dung payload là đáng tin; chữ ký và toàn bộ điều kiện OIDC phải được xác minh.

### Thuật toán ký phải được giới hạn

Client nên cấu hình allowlist thuật toán ID Token được phép, dựa trên metadata, chính sách bảo mật và khả năng thư viện. Không chấp nhận thuật toán chỉ vì token header yêu cầu. Từ chối `alg=none` và các kiểu nhầm lẫn thuật toán, chẳng hạn dùng public key như HMAC secret. Khóa và thuật toán phải tương thích; `kid` không được phép khiến client chọn khóa ngoài issuer đang xác minh.

## 7. Không nhầm ID Token với access token

ID Token chứng minh kết quả xác thực cho client; access token cho phép truy cập resource server. Hai loại token có thể được cùng issuer phát hành nhưng có audience và mục đích khác nhau.

| Kiểm tra | ID Token | Access token |
| --- | --- | --- |
| Bên sử dụng chính | OIDC client / relying party | Resource server / API |
| Audience | Phải bao gồm `client_id` của client | Phải dành cho API/resource server theo hợp đồng token |
| Issuer | Phải khớp OP đã chọn | Phải khớp issuer được API tin cậy |
| Claim đặc thù | Có thể chứa `nonce`, `auth_time`, `acr` và claim danh tính | Có thể chứa scope, role hoặc quyền truy cập API |
| Mục đích | Xác minh phiên xác thực người dùng cho client | Quyết định quyền truy cập tài nguyên |

Không gửi ID Token đến API để thay access token. Cũng không dùng access token làm bằng chứng đăng nhập nếu không có giao thức riêng quy định cách diễn giải. Resource server cần cấu hình issuer và audience riêng theo API mà nó bảo vệ.

## 8. Xử lý lỗi và thay đổi cấu hình issuer

| Tình huống | Cách xử lý an toàn |
| --- | --- |
| Issuer trong metadata không khớp cấu hình | Từ chối metadata, không dùng JWKS hoặc endpoint từ tài liệu đó. |
| Không tải được metadata/JWKS | Dùng cache còn hiệu lực theo chính sách hoặc tạm từ chối xác minh; không chuyển sang issuer không rõ nguồn. |
| `kid` không tồn tại trong JWKS cache | Làm mới JWKS một lần có giới hạn; nếu vẫn không có khóa phù hợp, từ chối token. |
| Chữ ký không hợp lệ | Từ chối ID Token; không thử tải khóa từ URL do token cung cấp. |
| `iss` không khớp | Từ chối token, kể cả chữ ký có thể xác minh bằng một khóa nào đó. |
| Issuer thay đổi domain hoặc đường dẫn | Cập nhật cấu hình qua quy trình phê duyệt và xác minh metadata mới; không tự chuyển theo redirect tùy ý. |
| OP luân chuyển khóa | Tải JWKS mới theo chính sách cache; hỗ trợ thời gian chuyển tiếp với khóa cũ/mới nếu OP công bố. |
| Người dùng chọn tenant chưa được phê duyệt | Không tạo phiên; yêu cầu onboarding hoặc chọn issuer thuộc allowlist. |

Nếu OP ngừng hoạt động, client cần quyết định rõ có thể tiếp tục dùng metadata/JWKS cache trong thời gian bao lâu. Cache giúp chịu lỗi ngắn hạn, nhưng dùng khóa quá cũ có thể khiến client không nhận biết khóa đã bị thu hồi hoặc thay thế. Chính sách cache cần cân bằng khả năng sẵn sàng và tốc độ cập nhật trust.

## 9. Ví dụ: ứng dụng doanh nghiệp hỗ trợ hai issuer

Một cổng thông tin doanh nghiệp hỗ trợ hai tổ chức: North và South. Mỗi tổ chức có OP riêng.

1. Quản trị viên onboarding hai issuer và lưu chính xác issuer identifier cùng discovery URL đã phê duyệt.
2. Người dùng chọn tổ chức North. Ứng dụng lấy cấu hình issuer North từ allowlist, không lấy URL từ tham số tùy ý.
3. Client lấy OIDC metadata của North qua HTTPS và kiểm tra `issuer` khớp cấu hình.
4. Client lấy JWKS từ `jwks_uri` của North và cache theo issuer North.
5. Sau authorization flow, client nhận ID Token. Client dùng khóa từ JWKS North, xác minh chữ ký và kiểm tra `iss`, `aud`, `exp`, `iat` cùng nonce của giao dịch.
6. Nếu token có `iss` của South hoặc audience của một ứng dụng khác, client từ chối và không tạo phiên North.
7. Khi OP North luân chuyển khóa, client làm mới JWKS theo chính sách và tiếp tục xác minh token bằng khóa hợp lệ được công bố.

Nếu ứng dụng lấy `iss` chưa xác minh từ ID Token rồi tải JWKS tương ứng, người dùng có thể bị dẫn đến một issuer giả do kẻ tấn công kiểm soát. Việc chọn issuer từ allowlist trước khi xử lý token ngăn token tự quyết định nguồn khóa.

## 10. Checklist thiết lập issuer tin cậy

- [ ] Issuer được chọn từ cấu hình hoặc danh sách đã được quản trị phê duyệt.
- [ ] Không dùng `iss` chưa xác minh để tự động tải discovery metadata hoặc JWKS.
- [ ] Discovery metadata được tải qua HTTPS và trường `issuer` khớp chính xác cấu hình.
- [ ] `jwks_uri` chỉ được lấy từ metadata đã xác minh của issuer đó.
- [ ] JWKS cache được phân vùng theo issuer; có chính sách refresh và giới hạn request khi `kid` lạ.
- [ ] Khóa được chọn theo `kid`, loại khóa, mục đích và thuật toán được allowlist.
- [ ] ID Token được xác minh chữ ký và kiểm tra `iss`, `aud`, `azp` khi cần, `exp`, `iat` và `nonce`.
- [ ] Hệ thống đa tenant kiểm soát issuer/tenant cụ thể, không chấp nhận wildcard rộng.
- [ ] Thay đổi issuer, domain, discovery URL hoặc khóa được quản lý qua quy trình tin cậy.
- [ ] ID Token không được gửi đến API thay cho access token.

Xác minh ID Token bắt đầu từ việc chọn đúng issuer. Khi issuer được cấu hình trước, metadata được kiểm tra, JWKS được lấy từ nguồn tin cậy và token được đối chiếu với issuer/audience/nonce phù hợp, client tránh được việc token không tin cậy điều khiển nguồn khóa hoặc tạo phiên từ một danh tính giả.
