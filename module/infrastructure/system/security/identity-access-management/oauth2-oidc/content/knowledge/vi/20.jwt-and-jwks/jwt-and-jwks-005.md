# Cache JWKS và luân chuyển khóa ký

Trong OAuth 2.0 và OpenID Connect (OIDC), Authorization Server (AS) thường ký JWT bằng khóa riêng và công bố khóa công khai tương ứng qua JSON Web Key Set (JWKS). Resource Server (RS) lấy JWKS để xác minh chữ ký của access token; OIDC client cũng có thể dùng JWKS để xác minh ID token. Vì khóa được dùng trên đường đi của nhiều request, tải JWKS ở mỗi request vừa tốn tài nguyên vừa tạo phụ thuộc mạng không cần thiết. Ngược lại, cache quá lâu hoặc luân chuyển khóa sai thời điểm có thể khiến token hợp lệ bị từ chối hoặc token ký bằng khóa đã bị lộ vẫn được chấp nhận.

Thiết kế đúng cần cân bằng ba yêu cầu: xác minh token bằng khóa thuộc đúng issuer, cập nhật khóa đủ nhanh khi AS luân chuyển hoặc thu hồi khóa, và duy trì hoạt động khi JWKS endpoint tạm thời không truy cập được. Cache JWKS phải có giới hạn thời gian và cơ chế làm mới có kiểm soát; quy trình rotation phải cho RS thời gian nhận khóa mới trước khi AS bắt đầu ký bằng khóa đó.

## 1. JWKS và quan hệ giữa khóa ký với JWT

JWT thường được ký bằng khóa riêng của AS. AS giữ khóa riêng trong hệ thống bảo vệ khóa và công bố khóa công khai tương ứng trong JWKS. RS dùng khóa công khai để xác minh chữ ký; RS không cần và không được nhận khóa riêng.

JWKS là một JSON object chứa mảng keys. Mỗi phần tử là một JSON Web Key (JWK), thường có các thuộc tính như:

| Thuộc tính | Ý nghĩa |
|---|---|
| kty | Loại khóa, ví dụ RSA hoặc EC. |
| kid | Key ID để chọn khóa phù hợp với JWT header. |
| use | Mục đích khóa, thường là sig cho ký/xác minh. |
| key_ops | Các thao tác được phép, nếu được công bố. |
| alg | Thuật toán gắn với khóa, nếu có. |
| n, e | Thành phần công khai của khóa RSA. |
| crv, x, y | Đường cong và tọa độ công khai của khóa EC. |

Ví dụ JWKS rút gọn:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

JWT header có thể chứa kid để chỉ ra khóa ký:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-01",
  "typ": "at+jwt"
}
~~~

RS dùng kid để tìm JWK phù hợp trong JWKS đã lấy từ issuer tin cậy. kid chỉ là nhãn lựa chọn khóa, không phải bằng chứng khóa đáng tin. RS vẫn phải xác minh chữ ký, thuật toán, issuer, audience, thời hạn và các claim theo profile access token hoặc ID token đang áp dụng.

## 2. Lấy JWKS từ issuer tin cậy

Với OIDC, client thường khám phá cấu hình provider qua OpenID Provider Configuration. Với OAuth resource server, AS có thể công bố metadata Authorization Server. Metadata tin cậy chỉ ra issuer và jwks_uri; RS phải lấy các giá trị này từ cấu hình/metadata đã xác minh, qua HTTPS và theo chính sách tin cậy đã thiết lập.

Không lấy URL khóa từ một JWT chưa xác minh rồi tải trực tiếp. Một số JWT header có thể chứa jku hoặc x5u; nếu RS tùy tiện truy cập URL do token chỉ định, kẻ tấn công có thể điều hướng RS đến khóa do chúng kiểm soát, hoặc gây SSRF và truy cập mạng nội bộ. Nguồn JWKS phải được ràng buộc với issuer tin cậy, không được quyết định bởi token chưa xác minh.

Quy trình khởi tạo nên:

1. Xác định issuer được tin cậy từ cấu hình ứng dụng hoặc metadata discovery đã xác minh.
2. Kiểm tra issuer trong metadata khớp chính xác issuer mong đợi.
3. Lấy jwks_uri từ metadata đó và chỉ cho phép scheme/host theo policy.
4. Gọi endpoint qua HTTPS, xác minh chứng thư TLS và giới hạn redirect.
5. Phân tích JWKS, chỉ chấp nhận loại khóa và thuật toán phù hợp với profile token.
6. Lưu cache theo issuer và jwks_uri; không trộn khóa của các issuer khác nhau.

Nếu hệ thống hỗ trợ nhiều issuer hoặc nhiều tenant, mỗi issuer cần một không gian cache riêng. Không được tìm kid toàn cục rồi dùng khóa tìm thấy từ issuer khác.

## 3. Vì sao phải cache JWKS?

Một API có thể nhận hàng trăm hoặc hàng nghìn request mỗi giây. Nếu mỗi request đều tải JWKS, hệ thống tạo tải lớn lên AS, tăng độ trễ, phụ thuộc vào mạng và dễ bị gián đoạn khi endpoint khóa gặp sự cố.

Cache JWKS mang lại:

- Giảm số lần gọi mạng và độ trễ xác minh token.
- Giảm tải cho AS và JWKS endpoint.
- Cho phép RS tiếp tục xác minh token bằng khóa đã biết trong một khoảng thời gian khi endpoint tạm thời không khả dụng.
- Tạo cơ hội kiểm soát việc refresh, chống nhiều request đồng thời cùng tải một JWKS.

Tuy nhiên, cache tạo ra độ trễ cập nhật khóa. Nếu AS thay khóa hoặc loại bỏ khóa cũ, RS chưa refresh có thể vẫn giữ bộ khóa cũ. Vì vậy, TTL và quy tắc refresh phải phù hợp với tần suất rotation, tuổi thọ token và yêu cầu phản ứng khi khóa bị xâm phạm.

## 4. Cache JWKS nên hoạt động thế nào?

RS nên cache toàn bộ JWKS hoặc tập khóa đã phân tích theo issuer, không tải lại cho từng token. Cache cần lưu thời điểm lấy, thời hạn hiệu lực, ETag/Last-Modified nếu endpoint hỗ trợ và trạng thái refresh.

Một chính sách cache có thể gồm:

| Thành phần | Hành vi khuyến nghị |
|---|---|
| TTL | Tôn trọng Cache-Control/max-age của endpoint trong giới hạn policy cục bộ. |
| Conditional request | Dùng ETag/If-None-Match hoặc Last-Modified để giảm dữ liệu truyền khi JWKS không đổi. |
| Refresh định kỳ | Làm mới khi cache gần hết hạn hoặc hết hạn theo policy. |
| Unknown kid | Thử refresh có kiểm soát vì có thể AS vừa công bố khóa mới. |
| Single-flight | Gộp nhiều yêu cầu refresh đồng thời thành một lần tải. |
| Negative cache | Ghi nhớ ngắn hạn kid không tồn tại để tránh bị buộc refresh liên tục. |
| Stale policy | Quy định rõ có tiếp tục dùng cache cũ khi endpoint lỗi hay không và tối đa bao lâu. |
| Giới hạn kích thước | Giới hạn số JWK, kích thước response và thời gian tải/phân tích. |

Không đặt TTL vô hạn. Không tự refresh cho từng request khi kid lạ xuất hiện, vì kẻ tấn công có thể gửi nhiều JWT giả với kid ngẫu nhiên để tạo một đợt request đến JWKS endpoint.

### Cache theo issuer

Khóa cache phải gắn với issuer đã xác minh, ví dụ:

~~~text
cache_key = (issuer, jwks_uri)
~~~

Nếu hai tenant dùng các issuer khác nhau nhưng tình cờ có cùng kid, không được dùng chung JWK. kid không có tính duy nhất toàn cục; nó chỉ có ý nghĩa trong tập khóa của issuer tương ứng.

### Cache-Control và conditional request

JWKS endpoint có thể trả header HTTP như:

~~~http
Cache-Control: public, max-age=3600
ETag: "jwks-v42"
~~~

Khi cache gần hết hạn, RS có thể gửi:

~~~http
GET /.well-known/jwks.json HTTP/1.1
If-None-Match: "jwks-v42"
~~~

Nếu nội dung chưa đổi, endpoint có thể trả 304 Not Modified; RS gia hạn thời gian cache theo header phản hồi. Nếu nội dung đã đổi, endpoint trả JWKS mới và ETag mới. RS cần tôn trọng header cache nhưng vẫn có thể áp dụng giới hạn cục bộ chặt hơn cho yêu cầu bảo mật.

## 5. Xử lý token có kid chưa biết

Khi JWT đến với kid chưa có trong cache, có hai khả năng phổ biến:

- AS vừa công bố khóa mới và RS chưa refresh.
- Token giả dùng một kid tùy ý để buộc RS tải JWKS hoặc tìm cách làm RS chấp nhận khóa không tin cậy.

RS nên xử lý theo trình tự:

1. Kiểm tra token có issuer nằm trong danh sách tin cậy và định tuyến đến cache JWKS đúng issuer.
2. Tìm JWK theo kid trong cache hiện tại.
3. Nếu không tìm thấy, yêu cầu refresh JWKS một lần theo cơ chế single-flight và rate limit.
4. Sau refresh, tìm lại kid.
5. Nếu vẫn không có khóa phù hợp, từ chối token.
6. Nếu có khóa, kiểm tra loại khóa, use, key_ops, alg theo policy rồi mới xác minh chữ ký.

Không được chọn một khóa “gần giống”, dùng khóa đầu tiên trong JWKS hoặc bỏ qua chữ ký chỉ vì kid không tồn tại. Không được chấp nhận token chỉ vì endpoint JWKS đang lỗi.

### Chống refresh storm và DoS

Nếu mỗi kid lạ đều gây một request JWKS, kẻ tấn công có thể gửi nhiều token giả với các giá trị kid khác nhau để làm quá tải RS hoặc AS. Cần:

- Single-flight để nhiều request cùng issuer chỉ tạo một lần refresh đang chạy.
- Rate limit refresh theo issuer và khoảng thời gian.
- Negative cache ngắn cho kid không tồn tại sau khi đã refresh thành công.
- Giới hạn số lần refresh do unknown kid kích hoạt.
- Timeout, giới hạn kích thước response và số lượng JWK.
- Theo dõi tỷ lệ unknown kid, refresh thất bại và chữ ký không hợp lệ.

Negative cache phải có thời hạn ngắn để khóa mới vừa được công bố không bị từ chối quá lâu. Khi refresh thành công và JWKS version thay đổi, xóa hoặc làm mới các kết quả unknown-kid cũ.

## 6. Khi JWKS endpoint tạm thời không khả dụng

Không có một chính sách stale-cache phù hợp cho mọi hệ thống. Quyết định phụ thuộc mức độ nhạy cảm của API, tuổi thọ token, khả năng kiểm soát issuer và yêu cầu sẵn sàng.

Một cách tiếp cận thường dùng:

- Nếu kid đã có trong cache còn được phép sử dụng theo stale policy, RS có thể tiếp tục xác minh bằng khóa đã biết trong một khoảng thời gian giới hạn.
- Nếu kid chưa từng thấy và không thể tải JWKS mới, RS không thể xác minh chữ ký bằng khóa tin cậy; nên từ chối token.
- Nếu cache đã vượt quá giới hạn stale tối đa, RS dừng dùng khóa cũ và từ chối token cho đến khi có thể cập nhật khóa.
- Nếu có tín hiệu khóa bị xâm phạm, không tiếp tục dùng stale key chỉ để duy trì availability; phải ưu tiên thu hồi và chặn khóa đó.

Không được biến “JWKS endpoint lỗi” thành lý do bỏ qua xác minh chữ ký. Có thể dùng cache cũ theo policy có giới hạn, nhưng không chấp nhận khóa chưa biết hoặc token không xác minh được.

## 7. Luân chuyển khóa ký định kỳ

AS cần luân chuyển khóa để giảm thời gian sử dụng một private key, đáp ứng chính sách mật mã và hỗ trợ thay đổi thuật toán hoặc hạ tầng. Một quy trình rotation thông thường có giai đoạn chồng lấn giữa khóa cũ và khóa mới.

### Quy trình rotation có kế hoạch

1. **Tạo khóa mới:** sinh cặp khóa trong hệ thống quản lý khóa an toàn; private key chỉ nằm ở nơi AS được phép ký.
2. **Công bố khóa công khai mới:** thêm JWK mới vào JWKS với kid mới trước khi bắt đầu ký token bằng khóa đó.
3. **Chờ phân phối:** cho RS đủ thời gian refresh JWKS và cache khóa mới. Khoảng chờ phải tính đến TTL cache, lịch refresh và độ trễ triển khai.
4. **Bắt đầu ký bằng khóa mới:** AS đặt kid mới trong JWT header và ký token bằng private key mới.
5. **Giữ khóa công khai cũ:** tiếp tục công bố JWK cũ trong JWKS để RS xác minh các token cũ còn hạn.
6. **Ngừng phát hành token mới bằng khóa cũ:** chỉ dùng khóa mới cho chữ ký mới.
7. **Gỡ khóa cũ:** sau khi token ký bằng khóa cũ đã hết hạn cộng clock skew và khoảng đệm vận hành, loại JWK cũ khỏi JWKS.
8. **Hủy hoặc lưu trữ private key cũ:** theo chính sách quản lý khóa, audit và yêu cầu khôi phục; không để khóa cũ tiếp tục được dùng ký.

~~~mermaid
flowchart TD
    A["Tạo key pair mới"] --> B["Thêm public key mới vào JWKS"]
    B --> C["Chờ RS refresh/cache key mới"]
    C --> D["AS bắt đầu ký bằng private key mới"]
    D --> E["Giữ public key cũ để xác minh token cũ"]
    E --> F["Token cũ hết hạn + clock skew + buffer"]
    F --> G["Gỡ public key cũ khỏi JWKS"]
    G --> H["Ngừng lưu/ủy quyền private key cũ theo key policy"]
~~~

### Vì sao cần giai đoạn overlap?

Nếu AS bắt đầu ký bằng khóa mới trước khi công bố public key và cho RS cập nhật JWKS, RS có thể nhận token mới nhưng không tìm thấy khóa xác minh. Nếu AS xóa khóa cũ ngay khi bắt đầu ký bằng khóa mới, RS sẽ không thể xác minh token cũ còn hạn.

Giai đoạn overlap bảo đảm:

- Khóa mới đã có mặt trong JWKS trước khi được dùng ký.
- Khóa cũ còn trong JWKS đủ lâu để xác minh token được ký trước đó.
- RS có thời gian cập nhật cache mà không phải tải JWKS ở mọi request.

## 8. Tính thời gian giữ khóa cũ

Thời điểm gỡ public key cũ cần tính theo token cuối cùng được ký bằng khóa đó, không chỉ theo ngày bắt đầu rotation.

Ví dụ:

- AS ngừng ký bằng khóa cũ tại 10:00 ngày 1.
- Access token cuối cùng ký bằng khóa cũ có thời hạn tối đa 30 phút.
- Hệ thống cho phép clock skew 2 phút.
- Có thêm buffer 5 phút cho xử lý lệch thời gian hoặc queue.

Trong trường hợp này, không nên gỡ public key cũ trước ít nhất 37 phút kể từ thời điểm phát hành token cuối cùng bằng khóa cũ, trừ khi có cơ chế thu hồi hoặc chặn token khác. Nếu ID token có tuổi thọ khác access token, cần tính cả loại token dài hạn nhất mà khóa đó đã ký.

Với token có thể tồn tại lâu hơn như refresh token dạng JWT hoặc assertion khác, phải tính vòng đời thực tế của chúng. Không suy ra thời điểm gỡ khóa chỉ từ thời hạn access token nếu cùng khóa còn ký loại token khác.

RS cũng cần tính cache: nếu AS gỡ khóa cũ khỏi JWKS, RS có thể vẫn giữ khóa trong cache cho đến lần refresh tiếp theo. Do đó, rotation thông thường phải phối hợp TTL và lịch refresh; còn khi cần chặn khóa ngay lập tức, cần cơ chế khẩn cấp ngoài rotation thông thường.

## 9. Luân chuyển khóa khẩn cấp khi private key bị lộ

Nếu private signing key bị nghi ngờ hoặc xác nhận bị xâm phạm, rotation định kỳ là không đủ. Kẻ tấn công có thể ký JWT giả trông hợp lệ bằng private key bị lộ. Cần quy trình ứng phó:

1. Xác định kid, issuer, thuật toán và hệ thống dùng khóa bị ảnh hưởng.
2. Ngừng ký token mới bằng private key đó ngay lập tức.
3. Tạo khóa thay thế trong môi trường an toàn và công bố public key mới.
4. Phát tín hiệu cho RS refresh JWKS và loại khóa bị xâm phạm khỏi tập khóa được chấp nhận.
5. Không dùng stale-cache policy để tiếp tục chấp nhận khóa đã bị xác nhận xâm phạm.
6. Thu hồi hoặc vô hiệu hóa token liên quan theo khả năng AS/RS: introspection, denylist, token status, session revocation hoặc policy chặn theo kid/jti.
7. Xem audit log và điều tra token được ký trong khoảng thời gian có thể bị ảnh hưởng.
8. Thay credential phụ thuộc, bảo vệ lại key store và ghi nhận nguyên nhân/sự kiện.

Gỡ JWK khỏi JWKS không bảo đảm mọi RS ngừng chấp nhận khóa ngay lập tức vì các RS có thể đang cache. Cần có kênh thông báo khẩn, cơ chế denylist hoặc cấu hình chặn kid ở RS và thời hạn phản ứng được xác định trước.

## 10. Chọn khóa đúng và thuật toán đúng

RS không nên chỉ tìm kid rồi sử dụng JWK bất kể thuộc tính. Cần kiểm tra các điều kiện phù hợp:

- kty thuộc loại khóa mà profile token hỗ trợ.
- use nếu có phải phù hợp mục đích ký (sig).
- key_ops nếu có phải cho phép verify.
- alg nếu có phải khớp thuật toán được cấu hình.
- Kích thước khóa/đường cong đáp ứng chính sách mật mã.
- Khóa thuộc JWKS của issuer đang xác minh.
- Thuật toán JWT nằm trong allowlist của RS; không tin alg do token tự chọn.

Nếu có nhiều JWK cùng kid, không tùy tiện chọn khóa đầu tiên. Đây có thể là lỗi cấu hình hoặc dữ liệu không hợp lệ; xử lý theo profile và từ chối nếu không thể chọn duy nhất một khóa hợp lệ.

Nếu token không có kid, RS chỉ được xử lý theo quy tắc rõ ràng của issuer/profile. Không thử mọi khóa và chấp nhận khóa đầu tiên xác minh được nếu điều đó làm mơ hồ issuer, thuật toán hoặc mục đích token. Hợp đồng token nên quy định cách chọn khóa không có kid nếu trường hợp đó được hỗ trợ.

## 11. Quản lý private key ở Authorization Server

JWKS chỉ công bố khóa công khai. Private key dùng để ký JWT phải được bảo vệ ở nơi có kiểm soát truy cập, audit và vòng đời rõ ràng.

Thực hành tốt:

- Lưu private key trong KMS/HSM hoặc dịch vụ quản lý khóa phù hợp.
- Giới hạn workload nào được phép yêu cầu ký; ứng dụng không cần đọc private key thô.
- Tách khóa giữa môi trường development, staging và production.
- Không đưa private key vào source code, image, log, file cấu hình công khai hoặc backup không mã hóa.
- Ghi audit hoạt động tạo, sử dụng, rotate, disable và hủy khóa.
- Có quy trình backup/restore phù hợp nhưng không làm tăng số bản sao khóa ngoài kiểm soát.
- Định kỳ đánh giá thuật toán, kích thước khóa và chính sách mật mã.
- Tách quyền quản trị key store khỏi quyền triển khai ứng dụng nếu có thể.

Khi ký token bằng dịch vụ KMS/HSM, AS chỉ cần quyền gọi thao tác ký. Việc private key không rời khỏi thiết bị bảo vệ giúp giảm nguy cơ lộ khóa qua bộ nhớ tiến trình hoặc file hệ thống.

## 12. Vận hành JWKS cache trong hệ thống phân tán

Một hệ thống có nhiều pod, máy chủ hoặc region cần tránh tình trạng mỗi instance có cache khác nhau quá lâu. Nếu một instance đã nhận khóa mới nhưng instance khác chưa refresh, cùng một token có thể được chấp nhận ở node này nhưng bị từ chối ở node khác.

Các biện pháp:

- Dùng TTL nhất quán hoặc cấu hình policy đồng nhất trên các instance.
- Làm mới chủ động trước khi bắt đầu rotation đã lên lịch.
- Có cơ chế invalidation/refresh notification nếu nền tảng hỗ trợ.
- Dùng single-flight trong từng instance; có thể dùng coordination ở cấp cluster nếu tải refresh lớn.
- Theo dõi JWKS version/ETag và thời điểm cập nhật cuối.
- Đặt timeout và retry có backoff; không retry liên tục khi endpoint lỗi.
- Cảnh báo khi các instance có phiên bản JWKS khác nhau quá lâu.
- Kiểm tra toàn bộ region trước và trong giai đoạn rotation.

Không nhất thiết mọi hệ thống cần một cache phân tán trung tâm. Cache cục bộ trong từng RS có thể giảm phụ thuộc và độ trễ. Điều quan trọng là có TTL, refresh, giới hạn stale và cách phối hợp rotation rõ ràng.

## 13. Quan sát và cảnh báo

RS và AS nên theo dõi các chỉ số không chứa bí mật:

| Chỉ số/sự kiện | Ý nghĩa |
|---|---|
| Thời điểm JWKS refresh thành công gần nhất | Phát hiện cache quá cũ. |
| Refresh latency và lỗi HTTP | Theo dõi tình trạng endpoint. |
| Số lần unknown kid | Phát hiện rotation hoặc hoạt động dò khóa. |
| Tỷ lệ chữ ký không hợp lệ | Phát hiện token giả, lỗi key hoặc cấu hình sai. |
| Số JWK theo issuer | Phát hiện JWKS tăng bất thường hoặc cấu hình sai. |
| Cache age theo instance/region | Phát hiện node chưa nhận khóa mới. |
| Rotation event và kid hiện hành | Đối chiếu AS với RS. |
| Token validation failure theo issuer/audience | Phát hiện sai cấu hình hoặc tấn công. |

Không ghi nguyên access token, ID token hoặc private key vào log. Có thể ghi kid, issuer đã cấu hình, mã lỗi, thời gian và correlation ID theo policy. kid thường không phải bí mật nhưng vẫn nên tránh ghi toàn bộ token header/payload nếu có claim nhạy cảm.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tải JWKS ở mọi request | Tăng độ trễ, tải AS và nguy cơ gián đoạn. | Cache theo issuer với TTL và refresh có kiểm soát. |
| Cache JWKS vô thời hạn | RS không nhận khóa mới hoặc không loại khóa cũ. | Tôn trọng Cache-Control và đặt giới hạn TTL/stale. |
| Tin jku/x5u từ JWT chưa xác minh | Có thể tải khóa do attacker kiểm soát hoặc gây SSRF. | Lấy jwks_uri từ issuer metadata tin cậy. |
| Dùng chung cache giữa issuer | Token của issuer này có thể được xác minh bằng khóa issuer khác. | Cache key gồm issuer và jwks_uri. |
| Mỗi unknown kid đều kích hoạt refresh | Có thể bị refresh storm/DoS. | Single-flight, rate limit và negative cache ngắn. |
| Không refresh khi kid lạ | Token ký bằng khóa mới bị từ chối dù hợp lệ. | Refresh có kiểm soát một lần rồi tìm lại khóa. |
| Chọn khóa chỉ theo kid | Có thể dùng sai loại khóa hoặc thuật toán. | Kiểm tra kty, use, key_ops, alg và allowlist. |
| Bỏ qua audience/issuer sau khi xác minh chữ ký | Token đúng chữ ký nhưng sai resource/issuer vẫn được chấp nhận. | Kiểm tra toàn bộ claim theo profile. |
| Xóa khóa cũ ngay khi bắt đầu rotation | RS không xác minh được token cũ còn hạn. | Giữ overlap đến khi token cũ hết hạn cộng buffer. |
| Dùng khóa mới trước khi công bố JWKS | RS chưa có public key để xác minh token mới. | Publish public key, chờ phân phối rồi mới ký. |
| Giữ stale key đã bị xâm phạm | Token giả ký bằng private key bị lộ vẫn có thể được chấp nhận. | Emergency block/refresh và thu hồi theo policy. |
| Không phối hợp các region | Một số node chấp nhận token, node khác từ chối. | Đồng bộ TTL, chủ động refresh và quan sát cache age. |

## 15. Checklist cho cache JWKS và rotation

Trước khi vận hành, xác nhận:

- JWKS được lấy từ jwks_uri gắn với issuer tin cậy và qua HTTPS.
- RS không tải URL khóa tùy ý từ JWT header chưa xác minh.
- Cache được tách theo issuer và có TTL tối đa.
- Có xử lý Cache-Control, ETag/conditional request nếu endpoint hỗ trợ.
- Unknown kid kích hoạt refresh có giới hạn, có single-flight và rate limit.
- Có negative cache ngắn nhưng được xóa/làm mới khi JWKS thay đổi.
- Nếu endpoint lỗi, RS áp dụng stale policy có giới hạn và từ chối khóa chưa biết.
- RS kiểm tra kty, use, key_ops, alg, kích thước khóa và allowlist thuật toán.
- Rotation công bố public key mới trước khi bắt đầu ký bằng private key mới.
- Khóa công khai cũ được giữ đến khi token cuối cùng hết hạn cộng clock skew và buffer.
- Emergency rotation có quy trình chặn kid, refresh và thu hồi token rõ ràng.
- Private key được bảo vệ trong KMS/HSM hoặc kho khóa phù hợp; chỉ AS có quyền ký.
- Các instance/region có thể nhận khóa mới trong thời gian đã xác định.
- Có metric/cảnh báo cho cache age, refresh lỗi, unknown kid và signature failure.
- Log không chứa token hoặc private key.

## 16. Nguyên tắc cần ghi nhớ

1. JWKS công bố khóa công khai; private signing key chỉ được giữ trong hệ thống bảo vệ khóa của AS.
2. Lấy jwks_uri từ metadata của issuer tin cậy; không tin URL khóa do JWT chưa xác minh chỉ định.
3. Cache theo issuer, có TTL, conditional request và refresh có kiểm soát.
4. Unknown kid có thể báo hiệu khóa mới; refresh một lần có giới hạn rồi từ chối nếu không tìm thấy khóa phù hợp.
5. Single-flight, rate limit và negative cache giúp chống refresh storm do token giả.
6. Khi JWKS endpoint lỗi, chỉ dùng khóa đã cache trong giới hạn stale policy; không chấp nhận khóa chưa biết hoặc bỏ qua chữ ký.
7. Rotation định kỳ phải công bố khóa mới trước khi ký bằng khóa mới và giữ khóa cũ cho token còn hạn.
8. Thời điểm gỡ khóa cũ phải tính token cuối cùng, tuổi thọ mọi loại JWT, clock skew và buffer vận hành.
9. Khi private key bị lộ, phải chặn khóa khẩn cấp và xử lý token liên quan; rotation bình thường không đủ.
10. RS phải kiểm tra đúng khóa, thuật toán, issuer, audience và claim theo profile token; chữ ký hợp lệ không thay thế authorization.

Cache JWKS là một phần của quá trình xác minh token, còn rotation là quy trình phối hợp giữa AS và tất cả RS đang tin cậy issuer đó. Khi khóa mới được phân phối trước khi sử dụng, khóa cũ được giữ đúng thời hạn và sự cố khóa có đường xử lý khẩn cấp, hệ thống vừa duy trì khả năng xác minh vừa giới hạn thời gian một khóa có thể gây ảnh hưởng.
