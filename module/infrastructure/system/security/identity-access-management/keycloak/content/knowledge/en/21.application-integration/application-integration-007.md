# Discovery, JWKS và xoay khóa xác minh

Ứng dụng tích hợp Keycloak cần biết các endpoint OIDC và cách lấy khóa công khai để xác minh token. Khi Keycloak đổi khóa ký, ứng dụng phải nhận được khóa mới mà vẫn xử lý đúng những token cũ còn hợp lệ theo chính sách.

Ba cơ chế liên quan là **Discovery**, cung cấp metadata của nhà phát hành; **JWKS**, công bố tập khóa công khai; và **key rotation**, chuyển việc ký sang khóa mới với kế hoạch duy trì hoặc thu hồi sự tin cậy đối với khóa cũ.

Bài học sử dụng realm `platform-prod` tại `https://identity.example.org` và API `learning-api`. Nội dung áp dụng cho nhiều ngôn ngữ và nền tảng, không phụ thuộc Java hoặc Spring.

## 1. Chuỗi tin cậy bắt đầu từ issuer được cấu hình

Một cách tiếp cận an toàn là xác định trước issuer mà ứng dụng tin cậy:

```text
https://identity.example.org/realms/platform-prod
```

Từ issuer này, ứng dụng lấy metadata, đối chiếu trường `issuer` rồi dùng `jwks_uri` phù hợp để lấy tập khóa. Sau đó ứng dụng xác minh token theo hợp đồng bảo mật của mình.

```mermaid
flowchart LR
    C[Issuer đã cấu hình tin cậy] --> D[Discovery metadata]
    D --> I[Đối chiếu issuer và endpoint]
    I --> J[JWKS từ jwks_uri được chấp nhận]
    J --> K[Chọn khóa phù hợp kid, alg và mục đích]
    K --> V[Xác minh chữ ký và claim]
    V --> P[Kiểm tra quyền tại API]
```

Không đảo ngược chuỗi này thành: đọc `iss` từ một token chưa xác minh, truy cập bất kỳ địa chỉ nào nó chỉ ra rồi tin khóa nhận được. Nếu một dịch vụ hỗ trợ nhiều issuer, cần allowlist hoặc cơ chế onboarding tenant có kiểm soát, sau đó ánh xạ token vào cấu hình tin cậy tương ứng.

`iss` chưa xác minh có thể là gợi ý định tuyến trong tập issuer đã được cho phép. Nó chưa phải bằng chứng rằng token thật sự được issuer đó phát hành.

## 2. Discovery cung cấp endpoint và khả năng giao thức

Với realm trong ví dụ, endpoint Keycloak là:

```text
https://identity.example.org/realms/platform-prod/.well-known/openid-configuration
```

Có thể đọc metadata công khai bằng request không cần bearer token:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/.well-known/openid-configuration'
```

Một phần phản hồi minh họa:

```json
{
  "issuer": "https://identity.example.org/realms/platform-prod",
  "authorization_endpoint": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/auth",
  "token_endpoint": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/token",
  "jwks_uri": "https://identity.example.org/realms/platform-prod/protocol/openid-connect/certs"
}
```

Đây là đoạn trích minh họa cấu trúc; metadata thật còn có các khả năng giao thức khác. Discovery giúp thư viện tìm endpoint theo cấu hình nhà phát hành thay vì tự ghép tất cả đường dẫn. Keycloak mô tả các endpoint trong [hướng dẫn OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

### 2.1. Đối chiếu issuer chính xác

Metadata nhận được phải có issuer đúng với issuer ứng dụng tin cậy; token cũng phải được kiểm tra theo issuer đó. Quy tắc đối chiếu được nêu trong [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfig).

Các khác biệt về scheme, hostname, port, path hoặc dấu gạch cuối có thể làm đối chiếu thất bại. Không tự sửa chuỗi issuer để làm token được chấp nhận mà chưa hiểu nguyên nhân.

Một trường hợp thực tế là Keycloak chạy sau reverse proxy nhưng metadata quảng bá hostname nội bộ, trong khi token dùng hostname công khai. Cần sửa cấu hình hostname/proxy và đường truy cập để hệ thống thống nhất, không tắt kiểm tra issuer.

### 2.2. Discovery không cấp thêm sự tin cậy tùy ý

Ứng dụng cần chính sách cho endpoint được lấy từ metadata: HTTPS, xác minh chứng chỉ, giới hạn redirect và mạng đích phù hợp. Không dùng endpoint do caller gửi trực tiếp làm nơi chuyển client credential, code hoặc token.

`jwks_uri` không nhất thiết phải được suy ra bằng một đường dẫn cố định trong mọi nhà cung cấp OIDC. Tuy nhiên nó phải đến từ metadata của issuer đã được xác thực và thỏa chính sách tích hợp; một cấu hình đa tenant không nên cho phép tùy ý truy cập địa chỉ nội bộ hoặc metadata service của hạ tầng.

## 3. JWKS là tập khóa công khai, không phải một khóa duy nhất

**JSON Web Key — JWK** biểu diễn một khóa ở dạng JSON. **JSON Web Key Set — JWKS** chứa một mảng `keys`. Trong Keycloak, endpoint `certs` công bố những khóa công khai được bật của realm theo cấu hình.

Ví dụ request:

```bash
curl --silent --show-error --fail-with-body \
  'https://identity.example.org/realms/platform-prod/protocol/openid-connect/certs'
```

Một JWKS minh họa trong giai đoạn chuyển khóa:

```json
{
  "keys": [
    {
      "kid": "signing-key-old",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS_OLD>",
      "e": "AQAB"
    },
    {
      "kid": "signing-key-new",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS_NEW>",
      "e": "AQAB"
    }
  ]
}
```

Các giá trị trong dấu `<...>` là placeholder, không phải khóa có thể dùng để kiểm tra token.

| Trường | Ý nghĩa |
|---|---|
| `kid` | Gợi ý định danh khóa để bên xác minh chọn ứng viên phù hợp |
| `kty` | Loại khóa, chẳng hạn RSA hoặc EC |
| `use` | Mục đích sử dụng khi được khai báo, ví dụ `sig` cho chữ ký |
| `key_ops` | Các thao tác được phép với khóa khi được khai báo |
| `alg` | Thuật toán liên quan đến khóa khi được khai báo |
| `n`, `e` | Các tham số công khai của khóa RSA |

Một số trường metadata là tùy chọn theo đặc tả và loại khóa; cần xử lý bằng thư viện JOSE phù hợp thay vì tự buộc mọi JWK có cùng hình dạng. Định dạng được quy định trong [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html).

JWKS công khai không chứa khóa riêng để ký token. Với khóa RSA công khai, những tham số riêng như `d`, `p`, `q` không phải dữ liệu cần phân phối cho API xác minh.

Không chọn `keys[0]` vì cho rằng đó luôn là khóa hiện tại. Tập có thể chứa nhiều khóa ký, nhiều thuật toán hoặc khóa có mục đích khác nhau; thứ tự mảng không phải chính sách tin cậy.

## 4. Kid chọn ứng viên, chữ ký mới chứng minh tính toàn vẹn

Một JWS có protected header minh họa:

```json
{
  "alg": "RS256",
  "kid": "signing-key-new",
  "typ": "JWT"
}
```

Trước khi chữ ký được kiểm tra, những giá trị đọc từ token đều chưa đủ để tin payload. `kid` giúp tìm ứng viên trong tập khóa đã tin cậy; nó không tự làm token hợp lệ.

Bên xác minh cần:

1. Chọn cấu hình issuer từ nguồn tin cậy.
2. Áp dụng allowlist thuật toán của tích hợp, không chấp nhận mọi `alg` mà token đưa ra.
3. Chọn khóa phù hợp với `kid`, loại khóa, thuật toán và mục đích sử dụng theo hợp đồng.
4. Xác minh chữ ký bằng thư viện JOSE.
5. Kiểm tra các claim và điều kiện còn lại của loại token.

Không dùng khóa RSA công khai như một secret HMAC chỉ vì token khai `HS256`. Không chấp nhận `alg=none` trong một API yêu cầu token có chữ ký. Các nguyên tắc xác minh thuật toán và khóa được nêu trong [JWT Best Current Practices — RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.1).

Không truy cập URL từ `jku`, `x5u` hoặc tin khóa nhúng do caller đưa vào token nếu tích hợp không có một cơ chế cho phép và xác thực riêng. Một header chỉ đến khóa của kẻ tạo token không thể thay thế JWKS của issuer đã tin cậy.

`kid` cũng không nên được ghép vào đường dẫn tệp hoặc câu truy vấn mà không xử lý như dữ liệu không đáng tin. Trong thiết kế thông thường, nó được dùng để tra cứu có giới hạn trong tập khóa đã lấy từ nguồn hợp lệ.

## 5. Xác minh chữ ký chưa phải toàn bộ kiểm tra token

Một token có chữ ký đúng vẫn có thể không phù hợp request hiện tại:

- Được phát hành cho API khác.
- Đã hết hạn hoặc chưa đến thời điểm được phép dùng.
- Thuộc issuer khác với cấu hình của dịch vụ.
- Là loại token khác, chẳng hạn ID Token được gửi nhầm thay access token.
- Có danh tính hợp lệ nhưng không có quyền trên đối tượng nghiệp vụ.

`learning-api` cần kiểm tra issuer, audience, thời hạn, loại token và các yêu cầu theo hợp đồng phát hành; sau đó mới áp dụng phân quyền theo resource, hành động và tenant.

Một realm có thể phát token cho nhiều ứng dụng. Dùng chung khóa realm không khiến token của mọi ứng dụng đều được chấp nhận bởi mọi API. Vì vậy JWKS đúng và chữ ký đúng không thay thế audience validation.

Nếu hỗ trợ nhiều issuer, cache khóa phải được phân vùng theo issuer hoặc nguồn JWKS đã được ràng buộc với issuer. Cùng một `kid` có thể xuất hiện ở hai nhà phát hành; `kid` không phải khóa toàn cục giữa mọi hệ thống.

## 6. Cache JWKS để cân bằng độ trễ và cập nhật

Không cần tải lại toàn bộ metadata và JWKS cho mỗi request API. Nhưng hard-code một khóa công khai vào bundle hoặc cấu hình không có cơ chế cập nhật sẽ khiến lần rotation tiếp theo dễ gây gián đoạn.

Một thiết kế cache cần có:

| Thành phần | Yêu cầu |
|---|---|
| Phân vùng | Theo issuer/nguồn JWKS đáng tin |
| Thời hạn làm mới | Có giới hạn, phù hợp HTTP caching và chính sách hệ thống |
| Timeout và kích thước | Tránh để request xác minh chờ vô hạn hoặc tải dữ liệu quá lớn |
| Unknown `kid` | Có cơ chế làm mới có kiểm soát rồi thử lại trong giới hạn |
| Lỗi endpoint | Hành vi đối với khóa đã biết và khóa chưa có được mô tả rõ |
| Quan sát | Biết thời điểm tải thành công, tuổi cache và số lần refresh thất bại |

Nếu endpoint hỗ trợ `ETag`, `Last-Modified` hoặc chỉ dẫn cache phù hợp, client có thể sử dụng conditional request theo thư viện và chính sách. Không giả định mọi proxy hoặc mọi phiên bản Keycloak đều trả cùng bộ header.

### 6.1. Unknown kid không có nghĩa phải tin token

Khi token có `kid` chưa nằm trong cache, có thể Keycloak vừa đổi khóa. Client tải JWKS lại từ nguồn đã tin cậy, tìm khóa rồi xác minh lại. Nếu vẫn không có khóa phù hợp, token không được chấp nhận.

Không làm mới vô hạn cho cùng một request. Kẻ gửi nhiều token với `kid` ngẫu nhiên có thể gây bão gọi JWKS nếu mỗi miss đều tạo request mạng độc lập. Cần giới hạn theo issuer, gộp các lần refresh đồng thời, đặt cooldown hoặc negative cache ngắn theo thiết kế.

Negative cache quá lâu cũng có thể làm khóa mới hợp lệ bị từ chối lâu sau rotation. Giá trị giới hạn phải được lựa chọn cùng kế hoạch công bố khóa mới.

Nếu `kid` đã tồn tại nhưng chữ ký sai, mặc định phải coi token chưa được xác minh. Một số thư viện có thể refresh giới hạn để xử lý thay đổi khóa; hành vi này phải được biết và kiểm soát, không được biến lỗi chữ ký thành lý do bỏ qua kiểm tra.

### 6.2. Khi JWKS endpoint tạm thời không truy cập được

Nếu ứng dụng đã có khóa công khai còn được chính sách cho phép sử dụng, nó có thể tiếp tục xác minh các token tương ứng theo hợp đồng cache đã thiết kế. Token vẫn phải vượt qua mọi kiểm tra, bao gồm thời hạn.

Nếu không có khóa cần thiết, không thể chấp nhận token chỉ vì Keycloak đang mất kết nối. Trường hợp này cần thất bại an toàn và được phân loại là không có khả năng xác minh hoặc lỗi phụ thuộc theo cách triển khai.

Việc cho phép dùng cache quá thời hạn cần được cân nhắc riêng: nó cải thiện khả năng phục vụ nhưng có thể kéo dài sự tin cậy với một khóa vừa bị thu hồi. Không dùng một cơ chế stale cache vô hạn mà không có kế hoạch xử lý sự cố khóa.

## 7. Xoay khóa định kỳ: ký mới và xác minh cũ có giai đoạn chồng lấn

Trong Keycloak, key provider có trạng thái và priority ảnh hưởng việc lựa chọn khóa ký theo cấu hình thuật toán. Khóa passive có thể tiếp tục phục vụ xác minh các chữ ký trước đó; nó khác với việc tắt hoặc xóa provider. Tài liệu [quản lý realm keys](https://www.keycloak.org/docs/26.2.5/server_admin/index.html#_realm_keys) mô tả Active, Passive và quy trình rotation.

Một kế hoạch chuyển khóa nên được mô tả bằng trạng thái thực tế:

| Giai đoạn | Khóa ký token mới | Khóa công khai phục vụ xác minh |
|---|---|---|
| Trước rotation | `K-old` | `K-old` |
| Chuẩn bị, nếu triển khai hỗ trợ công bố trước | Vẫn `K-old` | `K-old` và `K-new` |
| Sau chuyển khóa | `K-new` | Cả hai trong thời gian chồng lấn |
| Kết thúc chồng lấn | `K-new` | `K-new`, sau khi đủ điều kiện ngừng tin khóa cũ |

Mục tiêu là API có thể xác minh token mới, đồng thời token cũ hợp lệ chưa bị làm hỏng ngoài ý định. Việc công bố trước khóa mới cần được kiểm chứng bằng endpoint JWKS thật và hành vi cache của thư viện, không chỉ nhìn thấy provider trong Admin Console.

Không tái dùng cùng `kid` cho một cặp khóa khác để giữ cấu hình “đẹp”. Client có thể tiếp tục dùng khóa cũ được cache dưới cùng định danh, gây lỗi khó phân biệt với token giả.

### 7.1. Chọn thời gian chồng lấn theo dữ liệu thật

Giả sử chỉ xét access token mà `learning-api` chấp nhận:

```text
Thời điểm cuối phát token bằng K-old: 10:00:00
Thời hạn tối đa của những token đó: 10 phút
Khoảng dung sai thời gian được cho phép: 1 phút
```

Chỉ với các giả định này, API còn có thể cần khóa cũ đến khoảng 10:11:00. Cần bổ sung thời gian và điều kiện vận hành phù hợp cho sự phân phối, cache và dữ liệu thực tế; không xem con số minh họa là lịch xóa khóa production.

Nếu tính thời điểm xóa provider khỏi Keycloak, phải xem thêm những artifact khác có thể còn cần khóa đó: ID Token theo tích hợp, cookie, refresh/offline token hoặc những token chức năng khác. Thời hạn access token của một API không đại diện cho toàn bộ vòng đời khóa trong realm.

Ghi nhận thời điểm thật sự ngừng ký bằng khóa cũ trên các đường phát hành liên quan. Nếu một đường vẫn phát token cũ muộn hơn dự kiến, mốc chồng lấn phải được tính lại.

### 7.2. Không đổi thuật toán một cách vô tình

Thay khóa RSA mới dùng cùng thuật toán khác với chuyển từ RSA sang EC hoặc thay đổi chính sách thuật toán. Chuyển thuật toán đòi hỏi kiểm tra khả năng hỗ trợ của mọi thư viện, cấu hình allowlist và key selection.

Nếu allowlist chỉ chấp nhận `RS256`, token mới dùng `ES256` sẽ bị từ chối dù JWKS đã công bố khóa EC. Đó có thể là hành vi đúng theo cấu hình, không phải lý do cho phép mọi thuật toán để nhanh chóng khắc phục.

## 8. Rotation định kỳ khác với ứng phó khóa bị lộ

Khi xoay định kỳ, giai đoạn chồng lấn giúp tránh gián đoạn. Khi khóa riêng có thể bị lộ, tiếp tục tin khóa cũ cũng có nghĩa tiếp tục chấp nhận chữ ký mà kẻ nắm khóa có thể tạo.

Kế hoạch ứng phó cần bao phủ:

1. Ngừng phát hành bằng khóa bị ảnh hưởng và chuyển sang khóa mới.
2. Loại khóa bị lộ khỏi phạm vi tin cậy theo quy trình khẩn cấp.
3. Làm mới hoặc vô hiệu hóa cache tương ứng ở mọi resource server và gateway liên quan.
4. Xem xét trạng thái phiên, token và các biện pháp ngăn chặn bổ sung của kiến trúc.
5. Xác nhận từng điểm thực thi thật sự từ chối token ký bởi khóa bị ảnh hưởng.

Xóa khóa khỏi JWKS không tự đẩy lệnh đến mọi thư viện đang giữ bản sao. Với `kid` đã biết, API có thể không có lý do tải lại ngay; chỉ cơ chế “refresh khi gặp kid mới” chưa đủ cho trường hợp thu hồi một khóa cũ đã cache.

Tương tự, một chính sách not-before hoặc cơ chế push của sản phẩm chỉ có tác dụng ở thành phần thực sự hỗ trợ và thực thi nó. Không mặc định mọi thư viện JWT đa nền tảng tự nhận cấu hình thu hồi của Keycloak.

Cần chấp nhận rằng xử lý khẩn cấp có thể làm token đang dùng bị từ chối và buộc xác thực lại. Mục tiêu là giới hạn sự tin cậy đối với khóa bị lộ theo phạm vi đã xác định, thay vì kéo dài thời gian chồng lấn như một rotation thông thường.

## 9. Quy trình triển khai rotation có thể kiểm tra được

Một quy trình vận hành tham khảo:

1. **Lập danh sách bên xác minh.** Gồm API, gateway, job, đối tác tích hợp và các môi trường có thể nhận token liên quan.
2. **Ghi cấu hình hiện tại.** Issuer, thuật toán được phép, `kid` đang ký, thời hạn token và chính sách JWKS cache của từng nhóm client.
3. **Chuẩn bị khóa mới.** Giữ khóa riêng trong phạm vi quản lý phù hợp; xác nhận khóa công khai xuất hiện đúng như kế hoạch.
4. **Kiểm tra khả năng cập nhật.** Bao gồm cache nóng, cache lạnh, giới hạn unknown kid và proxy/CDN nếu có.
5. **Chuyển khóa ký.** Xác nhận token mới có `kid` và thuật toán dự kiến trên những luồng cấp token cần thiết.
6. **Theo dõi giai đoạn chồng lấn.** Kiểm tra token cũ còn hợp lệ và token mới đều được xử lý đúng, đồng thời theo dõi lỗi chữ ký.
7. **Ngừng khóa cũ khi đủ điều kiện.** Dựa trên artifact thực tế và kế hoạch thu hồi, không dựa riêng vào số ngày lịch cố định.
8. **Xác minh sau thay đổi.** Mọi replica dùng trạng thái tin cậy mong muốn; không còn bên xác minh phụ thuộc một khóa hard-code cũ.

Không ghi private key hoặc token nguyên vẹn vào báo cáo rotation. Các định danh công khai như issuer, `kid`, thuật toán, thời điểm và kết quả kiểm tra thường đã đủ cho theo dõi kỹ thuật.

## 10. Chẩn đoán lỗi theo đúng lớp

| Dấu hiệu | Nguyên nhân có thể kiểm tra |
|---|---|
| Discovery trả issuer không khớp | Sai realm, hostname công khai, proxy hoặc issuer cấu hình |
| JWKS truy cập được nhưng không có kid | Token cũ/giả, cache/proxy cũ, sai issuer, khóa đã bị loại hoặc chưa công bố |
| Có kid nhưng chữ ký sai | Token bị sửa, nhầm khóa, tái dùng kid, thuật toán hoặc xử lý JOSE không đúng |
| Chỉ một số replica lỗi sau rotation | Cache cục bộ khác tuổi, egress/DNS khác nhau, thư viện hoặc cấu hình không đồng nhất |
| Chữ ký đúng nhưng API vẫn từ chối | Audience, thời hạn, loại token, tenant hoặc quyền không phù hợp |
| Keycloak không khỏe khi nhiều token lạ đến | Refresh JWKS không có giới hạn hoặc không gộp request đồng thời |
| Khóa đã xóa nhưng token vẫn được nhận | Bên xác minh còn cache khóa và chưa thực thi thu hồi tương ứng |

Log nên phân biệt issuer không được tin, key không tìm thấy, chữ ký sai và claim không hợp lệ. Tránh trả quá nhiều chi tiết nội bộ cho caller, đồng thời giữ dữ liệu chẩn đoán phù hợp ở hệ thống quan sát.

Các chỉ số hữu ích gồm tuổi cache, thời điểm refresh thành công gần nhất, lỗi tải metadata/JWKS, unknown kid và lỗi xác minh theo nhóm nguyên nhân. Không dùng token hoặc giá trị không giới hạn từ caller làm nhãn metrics có cardinality cao.

## 11. Các tình huống kiểm chứng quan trọng

- Token cũ còn hạn và token mới sau chuyển khóa đều được xác minh trong khoảng chồng lấn dự kiến.
- Token mới đến khi API chỉ có cache cũ: cơ chế làm mới tìm khóa đúng và không thử vô hạn.
- Token có issuer ngoài danh sách, audience sai, thuật toán không được phép hoặc chữ ký bị sửa đều không được chấp nhận.
- Nhiều token có kid ngẫu nhiên không làm hệ thống tạo request JWKS không giới hạn.
- Keycloak hoặc JWKS tạm thời không truy cập được: hành vi với khóa đã biết và chưa biết đúng theo hợp đồng.
- Khóa bị thu hồi đã không còn được dùng ở mọi replica sau quy trình invalidation khẩn cấp.
- Không có đường lấy khóa từ `jku`/`x5u` tùy ý hoặc khám phá issuer không được phép.

Discovery và JWKS giúp tự động hóa thông tin tích hợp, nhưng nguồn tin cậy vẫn phải được cấu hình và kiểm tra rõ ràng. Rotation thành công khi khóa mới được sử dụng đúng, khóa cũ chỉ còn được tin trong phạm vi chủ đích và mọi điểm xác minh cùng tuân theo thời hạn, issuer, audience cùng chính sách thuật toán của hệ thống.