# Realm signing keys và thuật toán token

## 1. Khóa ký tạo ra bằng chứng về nguồn phát hành token

Một API nhận JWT cần biết token có thật sự được nguồn tin cậy phát hành và nội dung có bị sửa hay không. Với chữ ký bất đối xứng, Keycloak dùng khóa riêng để ký; API dùng khóa công khai tương ứng để xác minh.

```mermaid
flowchart LR
    KC[Keycloak trong realm] --> PRIV[Khóa riêng dùng để ký]
    PRIV --> JWT[JWT có chữ ký]
    JWT --> API[API nhận token]
    PUB[Khóa công khai từ nguồn tin cậy] --> API
    API --> CHECK[Xác minh chữ ký và các claim bắt buộc]
```

Khóa công khai có thể được phân phối cho bên xác minh. Khóa riêng phải được bảo vệ khỏi những chủ thể không có thẩm quyền phát hành token.

Nếu khóa riêng bị lộ, attacker có thể tạo token giả có chữ ký phù hợp. Vì vậy, bảo vệ signing key là bảo vệ năng lực phát hành bằng chứng danh tính và quyền, không chỉ bảo vệ một file cấu hình.

Chữ ký không mã hóa nội dung token. Người có JWT thường có thể đọc header và payload của JWT ký, dù họ không thể sửa chúng mà vẫn giữ chữ ký hợp lệ.

## 2. Không nhầm khóa ký realm với những bí mật khác

| Thành phần | Mục đích |
| --- | --- |
| Realm signing key | Ký những token hoặc thông điệp theo cấu hình của realm và giao thức |
| Khóa TLS | Bảo vệ kết nối HTTPS tới server hoặc proxy |
| Client secret | Một phương thức xác thực confidential client |
| Khóa xác thực của client | Có thể dùng để chứng minh danh tính client theo phương thức được hỗ trợ |
| Khóa mã hóa | Bảo vệ nội dung khi có cơ chế mã hóa tương ứng |
| Dữ liệu mật khẩu người dùng | Phục vụ xác thực người dùng theo cơ chế lưu và kiểm tra mật khẩu |

Luân chuyển client secret không tự thay realm signing key. Thay chứng thư HTTPS cũng không tự thay khóa mà API dùng xác minh JWT.

Tương tự, một client assertion dùng để xác thực client tại token endpoint có nguồn khóa và mục đích khác với access token do realm ký.

Realm còn có thể phục vụ nhiều giao thức và nhiều loại thông điệp. Không mặc định mọi token, cookie, refresh token, ID token hoặc thông điệp SAML đều dùng cùng một khóa và cùng một thuật toán theo cùng một quy tắc.

## 3. Key provider, usage, thuật toán và ưu tiên

Keycloak quản lý khóa thông qua những key provider và cấu hình liên quan. Provider có thể cung cấp khóa được sinh hoặc lấy từ nguồn phù hợp với khả năng triển khai.

Những chiều cần phân biệt:

| Chiều | Câu hỏi |
| --- | --- |
| Trạng thái provider/key | Có được sử dụng trong cơ chế đang xét không? |
| Trạng thái ký chủ động | Khóa có được chọn để phát hành mới không? |
| Usage | Dùng cho chữ ký hay mục đích khác như mã hóa? |
| Thuật toán | Khóa phục vụ thuật toán nào? |
| Priority | Khi có nhiều ứng viên phù hợp, khóa nào được ưu tiên? |

Trong mô hình lựa chọn khóa phù hợp, priority cao hơn có thể làm provider trở thành ứng viên được chọn để ký cho usage và thuật toán tương ứng. Không hiểu priority là mức độ mạnh của mật mã.

Cũng không mặc định cả realm chỉ có một khóa ký chủ động cho mọi thuật toán. Có thể có những lựa chọn khác nhau theo thuật toán, usage và cấu hình của loại token.

Khi một khóa không còn ký token mới nhưng vẫn cần xác minh token cũ, cần giữ trạng thái và khả năng công bố khóa phù hợp. Các nhãn như active, passive, enabled hoặc disabled phải được hiểu theo provider và phiên bản đang dùng.

Không chỉ nhìn nhãn trong giao diện; kiểm tra token mới thực sự có `kid` nào và JWKS thực sự công bố khóa nào.

## 4. Thuật toán chữ ký không phải tên khóa

JWT header có thể có dạng:

```json
{
  "alg": "RS256",
  "kid": "<realm-key-id>",
  "typ": "JWT"
}
```

- `alg` mô tả thuật toán chữ ký của token.
- `kid` giúp bên xác minh chọn khóa phù hợp trong tập khóa tin cậy.
- `typ` không tự thay thế kiểm tra loại token theo profile của API.

Một số họ thuật toán cần hiểu:

| Ví dụ | Ý nghĩa khái quát | Điều cần xem xét |
| --- | --- | --- |
| `RS256` | Chữ ký RSA với SHA-256 theo cơ chế tương ứng của chuẩn |
| `PS256` | Chữ ký RSA-PSS với SHA-256 | Hỗ trợ của provider và thư viện nhận token |
| `ES256` | Chữ ký ECDSA theo bộ tham số của thuật toán | Khóa phù hợp và khả năng tích hợp của các bên |
| HMAC như `HS256` | Dùng một bí mật chung để tạo và kiểm tra mã xác thực | Bên giữ bí mật xác minh cũng có khả năng tạo bằng chứng tương ứng |

Danh sách trên giải thích khái niệm, không cam kết mọi provider hoặc mọi loại token trong Keycloak hỗ trợ tất cả lựa chọn đó.

Với `RS256`, số 256 liên quan tới hàm băm, không có nghĩa khóa RSA dài 256 bit. Kích thước khóa và thuật toán ký là những cấu hình liên quan nhưng khác nhau.

Không chọn thuật toán chỉ vì token ngắn hơn hoặc tên có số lớn hơn. Xem khả năng tương thích, tiêu chí mật mã của tổ chức, hiệu năng đã đo và hỗ trợ của toàn bộ bên xác minh.

Không chấp nhận token không ký trong một hợp đồng yêu cầu chữ ký. Cũng không mở mọi thuật toán ở API chỉ để token bất kỳ có thể được kiểm tra.

## 5. Thuật toán mặc định và cấu hình theo client cần được kiểm tra cùng nhau

Realm có thể có cấu hình thuật toán mặc định, trong khi một số loại token hoặc client có lựa chọn ghi đè theo khả năng hỗ trợ.

Do đó, đổi mặc định không tự chứng minh mọi token mới đã chuyển sang thuật toán mới. Cần kiểm tra những client quan trọng và từng loại token mà bên nhận sử dụng.

Ví dụ cần phân biệt:

```text
Access token cho invoice-api
ID token cho portal-web
UserInfo response có chữ ký nếu được cấu hình
Những thông điệp giao thức khác có cấu hình riêng
```

Thông tin discovery cũng có phạm vi. Một trường liệt kê thuật toán ký ID token không tự là hợp đồng đầy đủ về thuật toán access token của mọi client.

Sau thay đổi, lấy token mới qua các luồng thực tế và kiểm tra header cùng hành vi xác minh. Đừng chỉ xem một giá trị trong Admin Console rồi kết luận toàn hệ thống đã thống nhất.

## 6. JWKS: công bố khóa xác minh, không công bố quyền tin cậy tùy ý

Metadata OIDC của realm cung cấp `jwks_uri`. Ví dụ cấu trúc thường gặp:

```text
Issuer:
https://sso.example.com/realms/company

Discovery:
https://sso.example.com/realms/company/.well-known/openid-configuration

JWKS thường gặp:
https://sso.example.com/realms/company/protocol/openid-connect/certs
```

Địa chỉ bên ngoài có thể khác theo hostname và proxy. Bên nhận phải bắt đầu từ issuer được cấu hình tin cậy.

Một JWK công khai RSA có thể có dạng rút gọn:

```json
{
  "kty": "RSA",
  "use": "sig",
  "kid": "<realm-key-id>",
  "alg": "RS256",
  "n": "<public-modulus>",
  "e": "AQAB"
}
```

Đây chỉ là cấu trúc minh họa. JWKS công khai không được chứa các tham số khóa riêng. Bí mật HMAC cũng không được biến thành dữ liệu công khai để API tùy ý tải về.

`kid` là định danh chọn khóa, không phải secret và không tự làm một khóa đáng tin. Một khóa từ máy chủ khác có cùng `kid` không trở thành khóa của realm này.

API không nên tin một URL khóa tùy ý do token khai trong header. Khóa phải được phân giải từ nguồn đã được cấu hình và kiểm tra bằng thư viện phù hợp.

## 7. Khóa đúng chưa đủ: vẫn cần issuer, audience và thời gian

Sau xác minh chữ ký, API còn phải kiểm tra:

- Issuer được chấp nhận.
- Audience đúng với API.
- Thời hạn và các claim thời gian theo hợp đồng.
- Đúng profile access token.
- Role, scope hoặc permission cần cho thao tác.

Không dùng `kid` hoặc chữ ký hợp lệ để bỏ qua issuer. Trong hệ thống nhiều realm, cache khóa cần giữ ngữ cảnh nguồn phát hành, không chỉ khóa theo `kid` trên toàn hệ thống.

Tương tự, token được realm ký cho API hồ sơ không tự có giá trị tại API thanh toán.

Nếu API giới hạn thuật toán, allowlist là cấu hình của API. Header `alg` do token cung cấp chỉ được chấp nhận khi phù hợp allowlist và loại khóa; nó không có quyền tự chọn mọi phương pháp xác minh.

## 8. Bảo vệ nơi lưu khóa riêng

Khóa riêng có thể được lưu hoặc tham chiếu theo provider và cấu hình triển khai. Cần xác định material thật nằm ở đâu và ai có quyền truy cập.

Những vùng phải xem xét gồm:

| Vùng | Rủi ro |
| --- | --- |
| Cơ sở dữ liệu và cấu hình liên quan | Có thể chứa dữ liệu hoặc tham chiếu bảo mật theo provider |
| Tệp hoặc volume | Quyền đọc, sao chép, backup và phân phối tới node |
| Kho khóa hoặc dịch vụ bên ngoài nếu dùng | Quyền truy cập, khả dụng và audit |
| Backup và export | Có thể mở lại khả năng ký hoặc tiết lộ cấu hình nhạy cảm |
| Công cụ quản trị | Người có quyền thay provider có thể thay nguồn phát hành token |

Không mặc định private key trong mọi provider luôn được mã hóa theo cùng một cách. Kiểm tra cơ chế lưu trữ, bảo vệ at rest, quản lý khóa bảo vệ và quyền của tiến trình thực tế.

Một HSM, KMS hoặc kho secret chỉ có ích khi provider và quy trình triển khai thực sự hỗ trợ mô hình cần dùng. Không giả định một tích hợp bên ngoài có sẵn hoặc loại bỏ mọi rủi ro vận hành.

Không ghi private key vào log, file kiểm thử, ticket hỗ trợ hoặc source code. Quyền truy cập backup cũng phải tương xứng với độ nhạy của dữ liệu khóa.

## 9. Cluster phải nhìn thấy trạng thái khóa nhất quán

Trong môi trường nhiều node, các instance phải sử dụng cấu hình và nguồn khóa phù hợp với cùng một realm.

Một lỗi có thể xảy ra khi một node ký bằng khóa mà các node hoặc bên xác minh khác không lấy được từ nguồn công bố mong đợi. Kết quả là request chỉ thất bại với một số token hoặc một số tuyến.

Cần kiểm tra:

```text
Token mới qua các node có dùng những kid dự kiến không?
JWKS qua địa chỉ công khai có công bố đủ khóa cần thiết không?
Những file hoặc tham chiếu khóa bên ngoài có nhất quán không?
Cache đã nhận thay đổi trong khoảng thời gian dự kiến chưa?
```

Không sinh một bộ khóa độc lập trên từng container rồi coi đó là cùng trạng thái realm nếu thiết kế không hỗ trợ cách đó.

Khi khôi phục hoặc thay node, bảo đảm nguồn khóa vẫn phù hợp. Mất khả năng truy cập private key có thể làm không phát hành được token mới; mất public key cần thiết có thể làm các bên không xác minh được token cũ.

## 10. Rotation thông thường: đổi bên ký mà giữ thời gian chồng lấn

Một quy trình có thể gồm:

1. Kiểm kê bên xác minh, thuật toán và vòng đời token liên quan.
2. Chuẩn bị khóa mới bằng provider và nguồn lưu được hỗ trợ.
3. Nếu cơ chế cho phép, công bố khóa xác minh mới trước khi chuyển ký.
4. Kiểm tra JWKS và khả năng làm mới cache của bên nhận.
5. Chuyển lựa chọn ký mới bằng trạng thái hoặc priority phù hợp.
6. Lấy token mới và xác nhận `kid` cùng `alg` dự kiến.
7. Giữ khóa cũ để xác minh những token cũ còn được chấp nhận.
8. Chỉ loại khóa cũ sau khi đạt điều kiện kết thúc đã xác định.

Khóa cũ không ký mới nhưng còn dùng xác minh là một trạng thái khác với bị vô hiệu hóa hoặc bị xóa. Phải dùng đúng cơ chế và kiểm tra việc công bố thực tế.

Không bỏ khóa công khai cũ ngay sau khi token mới đầu tiên được cấp bằng khóa mới. Những token đã tồn tại có thể còn hiệu lực.

## 11. Tính thời điểm kết thúc chồng lấn

Về mặt kế hoạch, thời điểm loại khóa cũ cần xét:

```text
Lần phát hành cuối thực sự bằng khóa cũ
+ vòng đời tối đa của các token/thông điệp liên quan cần chấp nhận
+ dung sai thời gian
+ biên vận hành và lan truyền phù hợp
```

Ví dụ thuần minh họa:

```text
10:00:00 -> lần ký cuối bằng K0
15 phút -> vòng đời tối đa liên quan theo hợp đồng
30 giây -> dung sai
2 phút  -> biên vận hành đã chọn

Mốc kế hoạch sớm nhất theo các giả định này: 10:17:30
```

Không dùng các con số trên như mặc định của Keycloak. Phải tính từ cấu hình và token thật.

Nếu một client vẫn ghi đè dùng thuật toán hoặc khóa cũ và tiếp tục phát hành, mốc “lần ký cuối” chưa đạt. Cũng cần xét những bên xác minh ngoài API access token, nếu họ sử dụng thông điệp được ký bởi khóa đó.

JWKS cache không tự kéo dài `exp` của token. Tuy nhiên, loại khóa khỏi JWKS cũng không bảo đảm mọi bên nhận lập tức xóa khóa đã cache. Hai thời gian này cần được quản lý riêng.

## 12. Đổi thuật toán khó hơn đổi khóa cùng thuật toán

Chuyển từ một khóa RSA sang khóa RSA khác cùng thuật toán chủ yếu thay material và `kid`. Chuyển sang một họ thuật toán khác còn cần chuẩn bị bên nhận.

Một kế hoạch đổi thuật toán có thể cần:

- Kiểm tra mọi thư viện và API hỗ trợ thuật toán đích.
- Cấu hình allowlist chấp nhận tập chuyển tiếp có chủ đích.
- Chuẩn bị provider cùng khóa phù hợp.
- Xử lý realm default và những client override.
- Kiểm thử token cũ và mới trong thời gian chồng lấn.
- Thu hẹp lại cấu hình khi điều kiện kết thúc đạt.

Không cho token tự quyết định một thuật toán ngoài kế hoạch chuyển tiếp. Tập được chấp nhận phải là cấu hình rõ của bên nhận.

Nếu cùng khóa hoặc provider liên quan tới giao thức khác như SAML, kiểm tra metadata, chứng thư và cache của những bên đó theo giao thức riêng. Không mặc định quy trình JWT/JWKS tự cập nhật mọi service provider SAML.

## 13. Lộ khóa riêng là tình huống khác rotation định kỳ

Nếu K0 bị nghi lộ, attacker có thể tạo token mới bằng K0. Khi đó không thể chỉ đợi những token hợp lệ đã phát hành hết hạn rồi cho rằng rủi ro kết thúc.

Cần có kế hoạch ứng phó phù hợp:

```text
Ngăn tiếp tục ký bằng khóa bị ảnh hưởng
Thiết lập nguồn ký an toàn
Loại hoặc vô hiệu hóa niềm tin vào khóa bị lộ theo phạm vi
Cập nhật hoặc làm mất hiệu lực cache ở bên xác minh
Đánh giá token, phiên và quyền có thể đã bị giả mạo
Bảo toàn audit và điều tra nguồn lộ
```

Loại K0 khỏi JWKS chưa chắc khiến một API đang giữ public key K0 trong cache ngừng tin ngay. Cần phối hợp với bên xác minh và kiểm thử hành vi chặn thực tế.

Một attacker giữ khóa riêng có thể tự đặt claim thời gian trong token giả. Vì vậy, kế hoạch sự cố không được chỉ dựa vào thời hạn của những token mà Keycloak đã phát hành hợp lệ.

Việc chặn khẩn cấp có thể làm một số token thật cũng bị từ chối. Cần quản lý ảnh hưởng khả dụng như một phần của quyết định ứng phó, không âm thầm giữ niềm tin vào khóa bị lộ để tránh lỗi.

## 14. Ma trận kiểm thử khóa và thuật toán

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Token ký bằng khóa hiện tại | Các bên nhận xác minh thành công theo hợp đồng |
| Token có payload bị sửa | Bị từ chối |
| Token có thuật toán ngoài allowlist | Bị từ chối |
| Khóa của issuer khác có cùng `kid` | Không được tin chỉ vì trùng ID |
| Thêm khóa mới trước khi chuyển ký | JWKS và bên nhận xử lý được theo kế hoạch |
| Token trước và sau chuyển khóa | Đều xử lý đúng trong giai đoạn chồng lấn |
| Một client còn override thuật toán cũ | Được phát hiện, không kết thúc chồng lấn quá sớm |
| Unknown `kid` | Làm mới có giới hạn rồi từ chối nếu không có khóa phù hợp |
| JWKS tạm lỗi | Chỉ dùng cache theo chính sách, không bỏ chữ ký |
| Node mới hoặc node phục hồi | Có trạng thái khóa và khả năng ký/xác minh đúng |
| Khóa cũ được loại theo kế hoạch | Không còn phụ thuộc hợp lệ chưa xử lý |
| Giả lập sự cố lộ khóa trong lab | Bên nhận ngừng tin khóa cũ theo thời gian mục tiêu |

Dùng môi trường và token kiểm thử phù hợp. Không phát tán private key sản xuất để tạo token âm hoặc đưa token thật lên website giải mã công cộng.

## 15. Theo dõi và ghi nhận vòng đời khóa

Một registry vận hành có thể ghi:

| Thông tin | Mục đích |
| --- | --- |
| Realm, provider, usage và thuật toán | Xác định phạm vi |
| `kid` hoặc tham chiếu khóa phù hợp | Đối chiếu token và JWKS |
| Trạng thái cùng priority | Hiểu lựa chọn ký hiện tại |
| Nguồn lưu và chủ sở hữu | Quản lý truy cập và khả dụng |
| Thời điểm kích hoạt, ngừng ký và loại bỏ | Theo dõi rotation |
| Bên nhận và chính sách cache | Ước lượng lan truyền |
| Kết quả kiểm thử và kế hoạch sự cố | Chứng minh khả năng vận hành |

Theo dõi tăng lỗi unknown key, signature validation hoặc algorithm mismatch sau thay đổi. Dùng `kid` và issuer đã được xử lý an toàn để tương quan; không ghi raw JWT hoặc private material.

Realm signing keys tạo ra niềm tin mật mã, còn thuật toán xác định cách niềm tin đó được kiểm tra. Vận hành đúng cần giữ đồng bộ nguồn khóa, cấu hình phát hành, JWKS và bên xác minh, đồng thời phân biệt rõ rotation định kỳ với việc thu hồi niềm tin khi khóa bị lộ.