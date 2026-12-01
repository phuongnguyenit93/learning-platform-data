# Xoay khóa với thời gian sống của token đã cấp

## Mục tiêu và phạm vi

Trong chương **Khóa và bí mật**, bài học này giải quyết một quyết định vận hành quan trọng: sau khi Keycloak bắt đầu ký bằng khóa mới, phải giữ khóa cũ đến khi nào để người dùng và dịch vụ tiếp tục hoạt động?

Sau bài học, bạn có thể:

- Phân biệt thời điểm dừng dùng khóa cũ để ký với thời điểm dừng chấp nhận chữ ký của khóa đó.
- Tính khoảng chuyển tiếp từ thời hạn của các hiện vật đã cấp, thay vì chỉ nhìn cấu hình access token hiện tại.
- Lập quy trình chuyển khóa cho realm, các API xác minh JWT và những ứng dụng giữ refresh token hoặc offline token.
- Chọn cách xử lý khác nhau cho xoay khóa định kỳ và sự cố lộ khóa riêng.

Ví dụ sử dụng Keycloak như nền tảng quản lý danh tính tập trung cho cổng học tập, API khóa học và tác vụ báo cáo. Nguyên tắc áp dụng cho nhiều ngôn ngữ, gateway và thư viện OIDC; không phụ thuộc một framework ứng dụng cụ thể. Phạm vi chính là **khóa ký bất đối xứng của realm cho OIDC**. Đổi chứng thư HTTPS, đổi client secret, đổi khóa mã hóa và chuyển thuật toán ký cần kế hoạch tương ứng, không dùng chung một thao tác.

## 1. Token đã ký không tự đổi khi khóa thay đổi

Giả sử realm đang dùng cặp khóa `K1`:

- Khóa riêng ký token và phải được bảo vệ trong hạ tầng quản lý khóa của Keycloak.
- Khóa công khai giúp bên nhận kiểm tra chữ ký.
- Token đã cấp là một chuỗi dữ liệu cố định. Thay cấu hình realm không sửa chữ ký hay các mốc thời gian nằm trong chuỗi đó.

Lúc 10:00, đội vận hành chuyển sang `K2`. Token mới dùng `K2`, nhưng một access token được cấp lúc 09:59 vẫn mang chữ ký `K1`. Nếu API còn tin khóa công khai `K1` và token vượt qua các kiểm tra còn lại, token có thể tiếp tục được chấp nhận cho đến hết thời gian hiệu lực.

Điều này tạo ra hai quyết định độc lập:

| Quyết định | Ý nghĩa | Điều cần chứng minh |
|---|---|---|
| Ngừng ký bằng `K1` | Không tạo thêm hiện vật mới phụ thuộc khóa cũ | Mọi node và luồng phát hành liên quan đã chuyển khóa |
| Ngừng tin `K1` | Không cho hiện vật mang chữ ký cũ tiếp tục được xác minh theo chính sách | Các hiện vật hợp lệ cần bảo toàn đã hết hạn, đã được thay thế, hoặc đã được chủ động vô hiệu hóa |

Trong Keycloak, khóa thụ động vẫn phục vụ xác minh; khóa được chọn chủ động phục vụ việc ký. Việc chọn còn phụ thuộc provider phù hợp với thuật toán và mục đích sử dụng. Có thể thêm provider mới với ưu tiên cao hơn rồi giữ provider cũ ở trạng thái thụ động. **Tắt `Active` khác với tắt `Enabled` hoặc xóa provider**: phải giữ khả năng xác minh trong giai đoạn chuyển tiếp. Tham khảo các mục về khóa và xoay khóa trong [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

```mermaid
flowchart LR
    A[Trước chuyển đổi: ký bằng K1] --> B[Chuyển đổi: ký bằng K2]
    B --> C[Giữ K1 để xác minh hiện vật cũ]
    C --> D[Đủ điều kiện kết thúc chuyển tiếp]
    D --> E[Ngừng tin K1 và gỡ theo quy trình]
```

Một API đã lưu khóa công khai `K1` có thể vẫn xác minh được token sau khi provider bị xóa khỏi Keycloak. Vì vậy, trạng thái tại máy chủ phát hành và trạng thái tin cậy tại tất cả bên xác minh phải được xem xét riêng.

## 2. Các mốc thời gian phải đọc đúng

### 2.1. Tuổi token, thời hạn token và thời hạn phiên

Ví dụ payload đã rút gọn:

```json
{
  "iss": "https://sso.example.org/realms/learning",
  "aud": "course-api",
  "iat": 1796007600,
  "exp": 1796007900
}
```

Đây là dữ liệu minh họa, chưa phải một token có chữ ký hợp lệ. Chênh lệch `exp - iat` bằng 300 giây. Những mốc NumericDate này tính theo giây từ Unix epoch, không phải mili giây.

- `iat` mô tả thời điểm phát hành.
- `exp` đặt giới hạn hết hạn cho lần chấp nhận token.
- `nbf`, nếu có, đặt giới hạn token chưa được chấp nhận trước thời điểm nào.
- Clock skew hoặc leeway là dung sai nhỏ do bên xác minh cấu hình để xử lý sai lệch đồng hồ; nó cần có giới hạn rõ ràng.

Định nghĩa các claim và dung sai thời gian nằm trong [RFC 7519, phần 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Thời hạn access token không đồng nhất với thời hạn phiên SSO. Phiên còn hiệu lực có thể cho phép lấy token mới, nhưng không làm `exp` của access token cũ dịch chuyển. Ngược lại, access token chưa hết hạn không chứng minh phiên tại Keycloak vẫn còn hoạt động. Bên xác minh JWT cục bộ cần một cơ chế bổ sung nếu phải biết sự thay đổi trạng thái phiên ngay lập tức.

### 2.2. Giảm cấu hình lifespan không rút ngắn token cũ

Tình huống:

1. Thứ Hai, một client được cấp access token có thời hạn 60 phút.
2. Thứ Ba lúc 10:00, quản trị viên giảm lifespan xuống 5 phút và chuyển khóa ký.
3. Một token đã được cấp lúc 09:59 với `exp` là 10:59 vẫn mang mốc hết hạn đó.

Không được kết luận rằng 10:05 có thể xóa khóa cũ. Phải xét những token thực tế đã cấp trước thay đổi, gồm cả cấu hình ghi đè theo client và những luồng có thời hạn khác.

Nếu mục tiêu là rút ngắn cửa sổ tồn tại trước một lần xoay định kỳ, hãy giảm lifespan đủ sớm, đợi các token có thời hạn dài cũ thoát hết, rồi mới dùng thời hạn mới trong phép tính. Ghi lại cả thời điểm thay đổi lẫn thời điểm cửa sổ cũ kết thúc.

### 2.3. Không có một con số lifespan đại diện cho mọi hiện vật

Một realm quản lý nhiều loại hiện vật có chữ ký và nhiều bên tiêu thụ. Bảng kiểm kê dưới đây giúp đặt đúng câu hỏi trước khi chọn mốc gỡ khóa.

| Hiện vật hoặc luồng | Cần kiểm tra điều gì? | Hệ quả với việc gỡ khóa |
|---|---|---|
| Access token cho người dùng | Thời hạn thực tế theo client, flow, cấu hình và thế hệ token đã cấp | Giữ xác minh đến khi các token cần bảo toàn hết hiệu lực |
| Access token của service account | Có client riêng với lifespan dài hơn không? | Không dùng riêng số liệu của ứng dụng web để tính |
| ID token | Ứng dụng kiểm tra token lúc nào, có giữ lại để dùng cho luồng hợp lệ nào khác không? | Tính theo cách sử dụng giao thức, không dùng ID token làm bearer token cho API |
| Refresh token | Token cũ còn được gửi đến Keycloak đến khi nào, token trả về mới có được lưu đúng không? | Chỉ chờ access token hết hạn có thể làm hỏng lần refresh kế tiếp |
| Offline token | Có ứng dụng nhiều ngày hoặc nhiều tuần mới refresh một lần không? | Phải có kế hoạch cập nhật, hết hạn hoặc thu hồi riêng |
| Cookie và trạng thái đăng nhập liên quan | Người dùng ít hoạt động có thể quay lại sau bao lâu? | Có thể phải đăng nhập lại nếu bỏ khóa cũ trước khi hiện vật được cập nhật |
| Action token, liên kết gửi qua email hoặc luồng mở rộng | Hiện vật nào thực sự phụ thuộc provider đang xoay và có thời hạn bao lâu? | Lập danh sách theo cấu hình triển khai; không tự giả định mọi liên kết dùng cùng khóa |
| Tích hợp SAML dùng cùng hạ tầng khóa | SP lấy chứng thư tin cậy và cập nhật metadata bằng cách nào? | Cần kế hoạch tin cậy SAML riêng, không suy từ kết quả thử OIDC |

Bảng này là khung kiểm kê cho hệ thống của bạn. Không phải mọi loại hiện vật đều sử dụng cùng thuật toán hay cùng provider trong mọi cấu hình.

## 3. Tính khoảng chuyển tiếp từ lần ký cuối cùng

### 3.1. Công thức cơ sở cho tập token có thời hạn hữu hạn

Đặt:

- `T_last_old`: thời điểm cuối cùng một thành phần hợp lệ còn phát hành token bằng khóa cũ.
- `L_max`: thời hạn lớn nhất của tập token cũ mà bạn cam kết tiếp tục phục vụ.
- `S_max`: dung sai hết hạn lớn nhất được phép ở các bên xác minh trong phạm vi đó.
- `M`: biên vận hành có giải thích, dành cho độ không chắc chắn của việc chuyển đổi và đo lường.

Một cận bảo thủ để lập kế hoạch là:

```text
T_retire >= T_last_old + L_max + S_max + M
```

Nếu có thể xác định đầy đủ các mốc hết hạn thực tế, điều kiện sát hơn là:

```text
T_retire > max(exp của các token K1 cần bảo toàn) + S_max + M
```

Đây là **mô hình lập kế hoạch**, không phải công thức cấu hình tự động của Keycloak. Nó chỉ áp dụng cho tập hiện vật đã được xác định và có giới hạn thời gian phù hợp. Nếu chưa bao phủ refresh token, offline token, cookie hoặc tích hợp khác, kết quả chưa phải mốc xóa provider toàn realm.

`M` không thay thế việc xác minh đồng bộ cluster. Nếu một node vẫn ký bằng `K1` sau mốc dự kiến, cần cập nhật `T_last_old` và tìm nguyên nhân; tăng một khoảng đợi tùy ý không giải quyết lỗi đó.

### 3.2. Ví dụ có nhiều client

Giả sử các giá trị dưới đây đã được kiểm kê, không phải giá trị mặc định của sản phẩm:

| Thành phần | Thời hạn access token lớn nhất |
|---|---:|
| Cổng học viên | 5 phút |
| Ứng dụng quản trị | 10 phút |
| Dịch vụ xuất báo cáo | 20 phút |

Thực hiện chuyển khóa lúc 10:00. Qua quan sát các luồng phát hành qua load balancer, token cuối cùng dùng `K1` xuất hiện lúc 10:02. Dung sai hết hạn lớn nhất của API là 60 giây. Đội vận hành dành thêm 2 phút biên để thực hiện và đối chiếu phép đo.

```text
T_last_old = 10:02
L_max      = 20 phút
S_max      = 1 phút
M          = 2 phút
T_retire   = sau 10:25, đối với tập access token đã kiểm kê
```

Nếu refresh token của một ứng dụng còn có thể được gửi lại vào ngày hôm sau, **10:25 chỉ kết thúc cửa sổ access token**, chưa đủ để kết luận có thể xóa khóa cũ. Runbook phải ghi rõ phạm vi của mỗi mốc thời gian.

### 3.3. Không cộng cache JWKS vào thời hạn token một cách máy móc

Giả sử một API cache JWKS trong 30 phút và access token sống 5 phút. Không thể từ đó kết luận phải giữ token hợp lệ 35 phút. Cache lưu **khóa**, còn `exp` giới hạn **token**. Một bộ xác minh đúng vẫn từ chối token đã hết hạn dù khóa còn nằm trong cache.

Cache tác động theo hai hướng khác:

1. **Khi đưa khóa mới vào:** API chưa có `K2` có thể từ chối token mới cho đến khi lấy được JWKS cập nhật.
2. **Khi rút khóa cũ:** API còn cache `K1` có thể vẫn tin chữ ký cũ, dù nguồn JWKS không còn công bố khóa đó.

Vì vậy, cần quản lý hai ngân sách riêng: thời gian phổ biến khóa mới để bảo đảm sẵn sàng và thời gian rút sự tin cậy để đáp ứng mục tiêu an ninh. Không dùng phép cộng TTL đơn giản để thay thế hai mục tiêu này.

Tương tự, token bị giữ trong hàng đợi không được cộng thêm hạn dùng chỉ vì đến bên nhận muộn. Nếu công việc được xác thực sau khi token hết hạn, thiết kế tác vụ phải có cơ chế lấy chứng thực mới hoặc mô hình ủy quyền thích hợp. Không giải quyết bằng cách nới clock skew thành hàng giờ.

## 4. Refresh token và offline token là điểm dễ bỏ sót

Một ứng dụng có thể ngừng gọi API vài ngày rồi mới quay lại token endpoint. Không còn access token cũ nào hoạt động không đồng nghĩa không còn phụ thuộc vào khóa cũ.

Trong quá trình xoay, các lần refresh tạo ra token mới bằng khóa đang được chọn. Với offline token, ứng dụng cần refresh trước khi bỏ khóa cũ để cập nhật hiện vật. Tài liệu Keycloak cũng lưu ý người dùng ít hoạt động có thể phải xác thực lại sau khi khóa cũ bị loại bỏ. Xem [Keycloak: Rotating keys](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

Đối với một ứng dụng được giữ đăng nhập lâu, hãy kiểm tra toàn bộ đường đi của token:

```text
Token cũ trong kho bí mật
    -> gửi tới token endpoint
    -> nhận token mới
    -> lưu thay thế an toàn
    -> lần gọi sau đọc đúng phiên bản đã cập nhật
```

Thành công ở bước gọi token endpoint chưa đủ nếu ứng dụng quên lưu refresh token mới. Trường hợp có nhiều worker cùng dùng một bộ token cũng cần cơ chế cập nhật nhất quán; worker chậm không được ghi đè token mới bằng bản cũ. Chính sách tái sử dụng refresh token là một vấn đề riêng, cần được thử cùng quy trình này.

Có ba hướng chọn cho nhóm ứng dụng có thể ngủ rất lâu:

| Hướng xử lý | Điều kiện phù hợp | Điều cần ghi rõ |
|---|---|---|
| Giữ khóa cũ lâu hơn | Chính sách an ninh cho phép, cần bảo toàn đăng nhập | Hạn cuối cụ thể và người chịu trách nhiệm theo dõi |
| Chủ động cập nhật token trong cửa sổ chuyển tiếp | Ứng dụng có thể chạy tác vụ refresh và lưu kết quả an toàn | Bằng chứng thành công cho từng ứng dụng, cả trường hợp khởi động lại |
| Kết thúc phiên hoặc thu hồi theo kế hoạch | Chấp nhận người dùng hoặc dịch vụ phải xác thực lại | Phạm vi gián đoạn và cách cấp lại quyền truy cập |

Không nên lập một tác vụ refresh vô hạn chỉ để kéo dài mọi phiên. Tác vụ cập nhật phải phù hợp chính sách phiên, quyền của người dùng và mục đích offline access. Nếu không thể chứng minh một nhóm token đã được thay thế, phải giữ nó trong danh sách phụ thuộc chưa giải quyết.

## 5. JWKS, `kid` và kiểm tra tại bên nhận

### 5.1. Chọn khóa đúng trước khi xác minh

Ví dụ header JWT:

```json
{
  "alg": "RS256",
  "kid": "realm-signing-k2",
  "typ": "JWT"
}
```

`kid` giúp đối chiếu khóa trong một JWK Set. Nó không phải chứng cứ rằng token đáng tin; header vẫn là dữ liệu chưa được xác minh ở bước lựa chọn khóa. JWK Set có thể chứa nhiều khóa cùng lúc để phục vụ chuyển đổi. Định nghĩa `kid` và định dạng tập khóa nằm trong [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5).

Một quy tắc thiết kế cho API có thể diễn đạt bằng mã giả:

```text
verify_request(token):
    issuer_config = trusted_configuration_for_this_route()
    header = parse_bounded_header(token)

    require header.alg is allowed by issuer_config
    key = find_compatible_key(issuer_config.jwks_cache, header.kid, header.alg)

    if key is missing:
        refresh_jwks_with_timeout_and_rate_limit(issuer_config)
        key = find_compatible_key(issuer_config.jwks_cache, header.kid, header.alg)

    require key exists
    claims = verify_signature_with_library(token, key, issuer_config.allowed_algorithms)
    validate_issuer_audience_time_and_token_purpose(claims, issuer_config)
    apply_authorization_policy(claims)
```

Đây là mô hình kiểm soát, không phải mã thay thế thư viện mật mã. Phải ràng buộc thuật toán, issuer, audience và loại token đúng ngữ cảnh; một chữ ký hợp lệ chưa đủ để cấp quyền. Các kiểm tra này được nhấn mạnh trong [RFC 8725, phần 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Trong hệ thống đa tenant, `kid` không được dùng như định danh khóa toàn cục. Cache cần được phân vùng theo issuer đã cấu hình tin cậy. Hai realm có thể dùng giá trị `kid` giống nhau mà không có cùng quyền phát hành token cho một API.

### 5.2. Khóa mới phải tới được bên xác minh

Một bộ xác minh có thể tải lại JWKS khi gặp `kid` chưa biết; bộ khác chỉ cập nhật định kỳ hoặc đọc khóa cố định từ cấu hình. Không mặc định rằng mọi gateway và thư viện đều có cùng hành vi. Cơ chế phổ biến khóa mới qua `jwks_uri` và duy trì khóa chuyển tiếp được mô tả trong [OpenID Connect Core, phần 10.1.1](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

Cần xác nhận trên từng nhóm bên nhận:

- `jwks_uri` lấy từ cấu hình discovery của issuer tin cậy hay được quản lý bằng cấu hình tương đương.
- TLS được xác minh; không tải URL do token tự chỉ định một cách tùy tiện.
- Khi gặp khóa chưa biết, hệ thống tải lại có timeout, giới hạn tần suất và tránh nhiều request đồng thời tải lặp lại.
- Lỗi mạng không dẫn tới bỏ qua chữ ký hoặc chấp nhận token chỉ dựa trên payload.
- Nếu chỉ cấu hình một PEM cố định, có quy trình phát hành cấu hình hỗ trợ chuyển tiếp trước khi đổi khóa.

Có thể chuẩn bị khóa mới trước thời điểm ký nếu provider và quy trình triển khai cho phép công bố nó để xác minh mà chưa được chọn để ký. Phải nhìn thấy `kid` mới trong JWKS thực tế và xác nhận bên nhận đã tải được; chỉ tạo một bản ghi provider trong giao diện chưa phải bằng chứng hoàn thành chuẩn bị.

### 5.3. Quan sát endpoint mà không thu thập token nhạy cảm

Ví dụ Bash dùng công cụ phổ biến, với issuer được người vận hành xác định trước:

```bash
ISSUER='https://sso.example.org/realms/learning'

curl --fail --silent --show-error \
  "$ISSUER/.well-known/openid-configuration" \
  | jq '{issuer, jwks_uri}'

curl --fail --silent --show-error \
  "$ISSUER/protocol/openid-connect/certs" \
  | jq '.keys[] | {kid, kty, use, alg}'
```

Trong ví dụ, `/certs` là endpoint OIDC của realm minh họa. Với client thực, dùng `jwks_uri` lấy từ discovery đã kiểm tra issuer. Kết quả chỉ liệt kê thông tin khóa công khai. Không đưa khóa riêng, client secret, refresh token hoặc access token đầy đủ vào log để chứng minh lần xoay.

Các lệnh này kiểm tra được nguồn công bố khóa; chúng chưa chứng minh toàn bộ API đã cập nhật cache hay đã áp dụng đúng audience. Cần kết hợp với thử nghiệm yêu cầu thực qua các đường truy cập được hỗ trợ.

## 6. Runbook xoay khóa định kỳ

Các tên màn hình và khả năng provider cần đối chiếu với phiên bản Keycloak đang triển khai. Quy trình sau mô tả tiêu chí đầu ra, không coi một lần nhấn nút là đã xoay xong toàn hệ thống.

### Bước 1: Chốt phạm vi và cửa sổ

1. Xác định realm, thuật toán ký hiện tại và các client chịu ảnh hưởng.
2. Kiểm kê lifespan đã cấp, ghi đè theo client, refresh/offline access và nhóm người dùng ít hoạt động.
3. Liệt kê API, gateway, ứng dụng OIDC và tích hợp SAML liên quan; ghi cách mỗi thành phần cập nhật tin cậy.
4. Xác định `T_last_old` sẽ được quan sát bằng cách nào, ai chấp nhận mốc gỡ và ai xử lý lỗi xác thực.
5. Thử toàn bộ chu trình trong môi trường có cấu hình đại diện, gồm một client có token sống lâu nhất.

Đối với nhiều realm, lập cửa sổ theo từng issuer. Hoàn thành realm A không chứng minh realm B đã đổi khóa hoặc cache của B đã được cập nhật.

### Bước 2: Chuẩn bị khóa mới và bên nhận

Trong **Realm settings → Keys → Providers**, tạo hoặc nạp provider mới phù hợp chính sách. Với lần xoay định kỳ thông thường, giữ cùng thuật toán để tách biến số tương thích ra khỏi biến số vòng đời khóa.

Nếu có giai đoạn công bố trước, xác nhận khóa mới xuất hiện đúng mục đích sử dụng tại JWKS và các bên nhận tải được. Với bên nhận khóa cố định, triển khai cấu hình tin cả khóa cũ lẫn khóa mới trước. Không gửi khóa riêng cho API; API chỉ cần vật liệu công khai để xác minh.

Kiểm tra hạ tầng lưu khóa, quyền truy cập, sao lưu và khả năng dùng lại cấu hình hợp lệ nếu thao tác bị lỗi. Không xuất khóa riêng thành file tạm chỉ để tiện thao tác chuyển đổi.

### Bước 3: Chuyển việc ký sang khóa mới

Điều chỉnh provider để khóa mới được chọn cho thuật toán và mục đích cần xoay. Đưa provider cũ về trạng thái không được dùng để ký nhưng vẫn cho xác minh trong cửa sổ chuyển tiếp.

Sau chuyển đổi, lấy token qua những luồng đại diện và chỉ ghi nhận các dữ kiện cần thiết như issuer, `kid`, loại luồng, thời điểm và kết quả. Đối với cụm nhiều node, xác minh các đường qua load balancer và vùng triển khai liên quan. Một token mới mang `K2` chỉ chứng minh một lần phát hành đã chuyển thành công.

Nếu còn phát hành bằng `K1`, chưa chốt được `T_last_old`. Tìm cấu hình hoặc trạng thái phân phối gây chậm, dừng việc chuẩn bị gỡ khóa và tính lại lịch từ bằng chứng thực tế.

### Bước 4: Duy trì giai đoạn song song

Trong giai đoạn này:

- Token hợp lệ đã cấp bằng `K1` tiếp tục hoạt động trong phạm vi đã cam kết.
- Token mới dùng `K2` được các bên nhận chấp nhận.
- Ứng dụng refresh thành công và lưu đúng token trả về.
- Nhóm offline access hoàn thành kế hoạch cập nhật hoặc được đưa vào diện kết thúc quyền truy cập theo lịch.
- Các chỉ số lỗi không xuất hiện đột biến theo issuer, client hoặc `kid`.

Không yêu cầu mọi người đăng xuất chỉ để một lần xoay định kỳ dễ theo dõi hơn, trừ khi đó là quyết định đã được chấp nhận trong kế hoạch. Ngược lại, không giữ khóa cũ vô thời hạn chỉ vì thiếu số liệu về một ứng dụng.

### Bước 5: Gỡ khóa cũ khi đủ bằng chứng

Chỉ chuyển sang tắt hoặc xóa provider cũ khi đã xác nhận:

1. Không còn phát hành mới bằng khóa cũ.
2. Cửa sổ hết hạn của các token cần bảo toàn đã qua, kể cả dung sai đã cho phép.
3. Phụ thuộc dài hạn đã được cập nhật, hết hạn hoặc thu hồi; tác động đăng nhập lại đã được chấp nhận.
4. Những bên nhận khóa cố định và tích hợp khác đã hoàn tất cập nhật tin cậy.
5. Có bằng chứng quan sát kết quả sau gỡ và phương án phục hồi phù hợp.

Tắt rồi xóa theo các giai đoạn có thể hữu ích cho quản lý thay đổi nếu môi trường cho phép. Dù dùng cách nào, phải hiểu việc loại khỏi JWKS và việc loại khỏi cache của bên nhận là hai việc khác nhau.

Sau khi gỡ, cập nhật tồn kho khóa và chính sách lưu bản sao lưu. Một bản sao chứa khóa riêng cũ vẫn là vật liệu nhạy cảm, kể cả khi provider không còn hiện diện trong realm đang chạy.

## 7. Ma trận xác minh cho một lần xoay

Chuẩn bị dữ liệu thử có giới hạn trong môi trường kiểm soát. Dữ liệu ghi nhận dùng định danh thử và `kid`; không lưu nguyên bearer token vào hệ thống quan sát chung.

| Phép thử | Trong cửa sổ chuyển tiếp | Sau khi kết thúc đúng kế hoạch |
|---|---|---|
| Access token `K1` còn hạn | API đích chấp nhận nếu mọi điều kiện khác đúng | Không còn token `K1` hợp lệ thuộc phạm vi cần bảo toàn |
| Access token `K2` còn hạn | API đích chấp nhận | Tiếp tục chấp nhận |
| Token đã hết hạn | Bị từ chối ngoài dung sai cho phép | Bị từ chối |
| Token đúng chữ ký nhưng sai audience | Bị từ chối | Bị từ chối |
| Token từ realm khác | Bị từ chối nếu issuer đó không được tin cậy cho API | Bị từ chối theo cùng chính sách |
| Token có `kid` không tồn tại | Tải lại có giới hạn nếu được thiết kế, sau đó từ chối | Không gây vòng tải JWKS không giới hạn |
| Refresh bằng token cũ hợp lệ | Thành công theo chính sách phiên và nhận token mới | Chỉ tiếp tục thành công nếu kế hoạch giữ hoặc cập nhật đã bảo đảm |
| Offline token của ứng dụng ít hoạt động | Thử refresh và lưu lại, rồi khởi động lại ứng dụng để thử tiếp | Hoạt động bằng hiện vật đã cập nhật hoặc xác thực lại theo kế hoạch |
| Một API tạm mất kết nối JWKS | Hành vi đúng chính sách cache và vẫn kiểm tra mật mã | Không âm thầm chấp nhận chữ ký không xác minh được |

Phân biệt lỗi `unknown kid`, chữ ký sai, token hết hạn, sai issuer/audience và lỗi quyền nghiệp vụ. Gom tất cả thành một chỉ số 401 sẽ che khuất nguyên nhân. Trong log vận hành, có thể ghi fingerprint hoặc mã tham chiếu an toàn để đối chiếu; tránh ghi các claim cá nhân không cần thiết.

## 8. Khi khóa riêng bị lộ: mục tiêu chuyển sang rút sự tin cậy

Xoay định kỳ ưu tiên bảo toàn hiện vật hợp lệ trong một cửa sổ có kiểm soát. Nếu khóa riêng `K1` đã bị lộ, tiếp tục tin chữ ký `K1` cho phép kẻ tấn công tạo token giả. Chờ token hợp lệ cũ hết hạn không giải quyết được khả năng giả mạo: kẻ tấn công có thể tự đặt claim và thời gian trên token được ký bằng khóa đã đánh cắp.

Quy trình ứng cứu cần phối hợp:

1. Ngăn việc phát hành mới bằng khóa bị lộ, đưa khóa mới an toàn vào sử dụng và xử lý đường gây lộ.
2. Loại vật liệu bị xâm phạm khỏi nguồn tin cậy, đồng thời chủ động khiến API/gateway ngừng tin `kid` đó theo issuer phù hợp hoặc làm mới cache với cơ chế đã được kiểm chứng.
3. Áp dụng các biện pháp thu hồi phiên/token tại Keycloak theo phạm vi sự cố; xác nhận những bên xác minh nào thực sự thực thi chính sách thu hồi hoặc not-before.
4. Chấp nhận gián đoạn hoặc yêu cầu xác thực lại khi cần để chấm dứt việc dùng khóa bị lộ.
5. Xác minh cả đường phát hành, đường refresh và đường truy cập API trước khi kết thúc ứng cứu.

Một API xác minh JWT hoàn toàn cục bộ không tự biết quản trị viên vừa đăng xuất người dùng hoặc vừa thay đổi chính sách tại Keycloak. Tương tự, xóa `K1` khỏi JWKS không xóa bản sao của nó khỏi cache mọi nơi. Tác dụng thu hồi phải được thử đến đúng nơi quyết định chấp nhận yêu cầu.

Nếu một thư viện tiếp tục dùng khóa đã cache khi gặp lỗi mạng, chính sách đó phải được đánh giá trong ngữ cảnh sự cố. Khi cần rút tin cậy khẩn cấp, cơ chế chặn khóa bị lộ phải thắng cơ chế duy trì sẵn sàng bằng cache cũ.

Không rollback về khóa đã bị lộ để khôi phục đăng nhập. Nếu thao tác định kỳ chỉ gặp vấn đề tương thích mà khóa cũ còn an toàn, có thể cân nhắc quay lại ký bằng khóa cũ theo kế hoạch. Khi đó phải giữ `K2` để xác minh các token đã cấp bằng `K2`, rồi tính lại cả hai cửa sổ. Rollback việc ký không làm các token `K2` đã phát hành biến mất.

## 9. Lỗi thiết kế thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đổi khóa rồi xóa khóa cũ ngay | Token còn hạn bị lỗi và refresh có thể gián đoạn | Tách mốc chuyển ký khỏi mốc rút tin cậy |
| Chỉ đọc Access Token Lifespan của realm | Bỏ sót cấu hình client và hiện vật dài hạn | Kiểm kê theo luồng, client và thời hạn thực tế đã cấp |
| Dùng thời điểm bấm Save làm lần ký cuối | Một node hoặc vùng vẫn tạo token khóa cũ | Quan sát phát hành ở các đường triển khai rồi chốt mốc |
| Cho rằng giảm lifespan có hiệu lực hồi tố | Gỡ khóa sớm so với `exp` cũ | Chờ thế hệ token trước thay đổi hết hiệu lực |
| Pin duy nhất một public key trong API | Token mới bị từ chối sau xoay | Dùng JWKS có chuyển tiếp hoặc quản lý tập khóa tin cậy |
| Cộng TTL JWKS vào TTL token để kéo dài hạn | Nhầm thời gian cache với quyền sử dụng token | Kiểm tra `exp` độc lập và quản lý cache như một ràng buộc phân phối tin cậy |
| Tắt kiểm tra chữ ký khi gặp `kid` mới | Cho phép token không được xác thực | Tải lại có giới hạn; nếu vẫn thiếu khóa thì từ chối |
| Xóa provider rồi coi là thu hồi toàn hệ thống | API có cache vẫn tin khóa cũ | Xác minh cập nhật hoặc chặn tin cậy tại bên nhận |
| Giữ khóa cũ mãi vì offline token | Tăng thời gian tồn tại vật liệu nhạy cảm, mất khả năng đóng thay đổi | Đặt hạn chuyển tiếp và xử lý từng nhóm phụ thuộc |
| Xoay khóa đồng thời đổi thuật toán trên diện rộng | Khó phân biệt lỗi vòng đời với lỗi tương thích | Thử và điều phối chuyển thuật toán như một thay đổi riêng |

## 10. Bài tập áp dụng

Một realm có ba nhóm client:

- Portal: access token 5 phút, người dùng hoạt động hằng ngày.
- Batch: access token 30 phút, chạy mỗi giờ.
- Archive: dùng offline token, có thể 21 ngày mới hoạt động.

Đội vận hành chuyển sang `K2` lúc 14:00. Lần cuối ghi nhận `K1` là 14:03. Dung sai hết hạn của API lớn nhất là 90 giây; biên vận hành đã thống nhất là 2 phút.

**Yêu cầu:** xác định mốc kết thúc cửa sổ access token, chỉ ra vì sao chưa đủ để gỡ provider, và đề xuất cách giải quyết nhóm Archive.

**Hướng phân tích:**

```text
Cửa sổ access token:
14:03 + 30 phút + 1 phút 30 giây + 2 phút
= sau 14:36:30
```

Mốc này chỉ bao phủ các access token trong giả thiết. Cần xác định vòng đời refresh của Portal và Batch cùng những hiện vật khác của realm. Với Archive, có thể chạy cập nhật offline token có kiểm chứng trước hạn gỡ, giữ khóa cũ đến hạn đã được chấp nhận, hoặc thu hồi quyền cũ và cấp lại khi tác vụ hoạt động. Kết quả phải nêu ai chịu trách nhiệm cho Archive và bằng chứng nào cho phép đóng lần xoay.

Một bản ghi hoàn thành hữu ích có thể viết như sau:

```text
Realm/issuer: learning / issuer đã cấu hình
Khóa cũ -> mới: fingerprint K1 -> fingerprint K2
Lần phát hành cuối bằng khóa cũ: thời điểm đã xác minh
Cửa sổ access token kết thúc: thời điểm và giả thiết tính
Refresh/offline/cookie/tích hợp khác: trạng thái từng phụ thuộc
Bên nhận đã cập nhật tin cậy: danh sách và bằng chứng
Thời điểm gỡ khóa cũ: thực tế
Kết quả sau gỡ: phát hành, refresh, truy cập API, lỗi theo kid
Người chịu trách nhiệm và tham chiếu thay đổi: theo quy trình tổ chức
```

Năng lực cần đạt là giải thích được **vì sao khóa cũ còn phải tồn tại** và **bằng chứng nào cho phép ngừng tin nó**. Một lịch xoay có ngày giờ nhưng thiếu kiểm kê token, cơ chế cache và phụ thuộc phiên vẫn chưa đủ để bảo đảm tính liên tục của đăng nhập và truy cập.