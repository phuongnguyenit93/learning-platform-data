# Token JWT đã cấp và giới hạn kiểm tra ngoại tuyến

JWT thường được dùng làm access token vì resource server có thể xác minh chữ ký và đọc các claim ngay trong tiến trình của mình. Sau khi đã có khóa công khai đáng tin cậy, API không cần gọi authorization server ở mỗi request để xác định token có được phát hành bởi issuer đó và nội dung có bị sửa hay không. Cách kiểm tra này giảm độ trễ, giảm tải dịch vụ trung tâm và cho phép API tiếp tục xác minh khi kết nối đến authorization server bị gián đoạn.

Đổi lại, JWT là một bản ghi đã được ký tại thời điểm phát hành. Khi trạng thái người dùng, phiên, grant hoặc quyền thay đổi sau đó, chữ ký và các claim trong token không tự thay đổi. **Một JWT có thể vẫn hợp lệ về mặt mật mã nhưng không còn phản ánh trạng thái mới nhất của hệ thống.** Resource server cần hiểu giới hạn này trước khi quyết định chỉ dựa vào xác minh ngoại tuyến.

## 1. Điều gì xảy ra khi JWT được phát hành?

Trong OAuth 2.0, authorization server cấp access token sau khi xác thực client, đánh giá grant, consent và chính sách quyền. Với access token dạng JWT, issuer tạo một thông điệp gồm header và payload, sau đó ký bằng khóa riêng. Client nhận token và gửi nó đến resource server khi gọi API.

JWT có cấu trúc compact phổ biến gồm ba phần được mã hóa Base64URL:

```text
header.payload.signature
```

Header thường mô tả thuật toán và định danh khóa, ví dụ `alg` và `kid`. Payload chứa các claim như issuer, subject, audience, scope và thời hạn. Signature giúp verifier phát hiện token bị sửa đổi sau khi phát hành.

Ví dụ payload rút gọn:

```json
{
  "iss": "https://identity.example",
  "sub": "user-482",
  "aud": "orders-api",
  "client_id": "web-client",
  "scope": "orders:read orders:update",
  "iat": 1796407500,
  "exp": 1796408100,
  "jti": "b7f4c8d1"
}
```

Các claim trong ví dụ là dữ liệu minh họa; tập claim thực tế phụ thuộc profile access token và chính sách của issuer. Chữ ký xác nhận nội dung token không bị thay đổi và được tạo bằng khóa tương ứng. Nó không làm cho payload trở thành dữ liệu bí mật. JWT ký theo JWS thường chỉ dùng Base64URL để biểu diễn header và payload; ai có token đều có thể giải mã hai phần này. Không đặt mật khẩu, bí mật hoặc dữ liệu nhạy cảm không cần thiết vào claim.

Cần phân biệt JWT với access token nói chung. OAuth 2.0 không bắt buộc access token phải là JWT; issuer cũng có thể cấp token opaque. Resource server xác minh JWT cục bộ theo profile đã thống nhất, còn token opaque thường cần introspection hoặc một cơ chế tra cứu trạng thái khác.

## 2. Xác minh ngoại tuyến chứng minh điều gì?

Một verifier thực hiện các bước kiểm tra cục bộ trước khi chấp nhận JWT:

1. Đọc header và chọn khóa công khai phù hợp theo `kid` từ bộ JWKS tin cậy.
2. Chỉ chấp nhận thuật toán ký nằm trong allowlist cấu hình; không để token tự quyết định thuật toán được phép.
3. Xác minh chữ ký trên đúng dữ liệu JWT.
4. Kiểm tra `iss` khớp chính xác issuer được cấu hình.
5. Kiểm tra `aud` có chứa định danh của API đang nhận token.
6. Kiểm tra `exp`, `nbf` và các giới hạn thời gian theo chính sách.
7. Kiểm tra loại token và các claim bắt buộc theo profile đã chọn.
8. Kiểm tra scope hoặc quyền cần thiết cho endpoint.

Nếu tất cả điều kiện đều đạt, API có thể kết luận rằng token được ký bởi một khóa mà nó đang tin cậy, các claim được kiểm tra phù hợp với ngữ cảnh và token chưa hết hạn theo đồng hồ của verifier.

Những kiểm tra này **không chứng minh** rằng người dùng vẫn đang đăng nhập, tài khoản chưa bị khóa, consent chưa bị thu hồi, grant chưa bị hủy hoặc quyền chưa bị thay đổi kể từ lúc token được phát hành. Đó là trạng thái động nằm ngoài nội dung đã ký. Nếu API không truy cập nguồn trạng thái hiện tại, API không thể tự suy ra những thay đổi này chỉ từ JWT.

Vì vậy, cần tách hai câu hỏi:

- **Token có hợp lệ theo dữ liệu và khóa hiện có không?** Đây là phần xác minh chữ ký và claim.
- **Request này còn được phép tại thời điểm hiện tại không?** Câu hỏi này có thể cần trạng thái phiên, quyền, chính sách hoặc dữ liệu thu hồi mới nhất.

Xác minh token là điều kiện cần để xử lý request được bảo vệ; nó không thay thế toàn bộ quyết định phân quyền.

## 3. Vì sao thay đổi sau phát hành không sửa được JWT?

JWT đã ký là một thông điệp bất biến. Issuer không thể chỉnh sửa claim `scope`, `exp` hay `sub` trong token đã phát hành mà vẫn giữ nguyên chữ ký hợp lệ. Nếu cần thay đổi nội dung, issuer phải phát hành token mới với claim mới và chữ ký mới.

Hãy xét một tình huống:

- Lúc 09:00, người dùng có quyền `orders:read` và nhận access token có thời hạn đến 09:15.
- Lúc 09:06, quản trị viên gỡ quyền đọc đơn hàng của người dùng.
- Lúc 09:08, người dùng gửi JWT cũ đến API.
- API chỉ xác minh chữ ký, `iss`, `aud`, `exp` và scope nằm trong token.

Token cũ vẫn mang claim `orders:read`, chữ ký vẫn hợp lệ và `exp` vẫn ở tương lai. Nếu API không kiểm tra trạng thái quyền mới, nó có thể tiếp tục cho phép request đến khi token hết hạn. Việc cập nhật vai trò trong cơ sở dữ liệu hoặc giao diện quản trị không thể sửa claim đã ký.

Các thay đổi thường gặp sau khi cấp token gồm:

| Thay đổi trong hệ thống | Điều JWT cũ thể hiện | Rủi ro nếu API chỉ xác minh ngoại tuyến |
|---|---|---|
| Khóa tài khoản | Claim và chữ ký tại thời điểm cấp vẫn còn | Token có thể tiếp tục được chấp nhận đến khi hết hạn |
| Gỡ một role hoặc scope | Scope trong token không tự giảm | API có thể áp dụng quyền cũ |
| Thu hồi consent hoặc grant | JWT không tự biết trạng thái grant mới | Token có thể còn được dùng cho phạm vi đã cấp |
| Người dùng logout hoặc phiên bị kết thúc | Token không tự biến mất khỏi client | Bearer token bị sao chép vẫn có thể được gửi |
| Thu hồi refresh token | Access token hiện tại không tự đổi | Token hiện tại có thể còn hiệu lực, dù không thể làm mới |
| Phát hiện token bị lộ | Nội dung JWT vẫn có chữ ký hợp lệ | Người giữ token có thể sử dụng trong cửa sổ còn hiệu lực |

Bảng này mô tả giới hạn của xác minh ngoại tuyến thuần túy. Hệ thống có thể áp dụng thêm cơ chế kiểm tra trạng thái để API từ chối token sớm hơn.

## 4. Thời hạn token tạo ra giới hạn tự nhiên

Claim `exp` xác định thời điểm sau đó token không được chấp nhận. Khi không có kiểm tra trạng thái trực tuyến hoặc denylist, thời hạn là một trong các giới hạn chính cho thời gian token đã cấp còn có thể được sử dụng.

Nếu token có thời gian sống tối đa `T`, một token được phát hành ngay trước khi trạng thái bị thu hồi có thể còn được chấp nhận gần `T` nữa. Nếu thu hồi xảy ra sau khi token đã tồn tại một phần thời gian, phần TTL còn lại là cửa sổ rủi ro của token đó.

`Thời gian còn lại = max(0, exp - thời điểm thu hồi) + độ dung sai đồng hồ`

Đây là ước lượng theo thời gian và cấu hình verifier. Cần tính cả clock skew, cache quyết định xác thực và cách các API đồng bộ đồng hồ. Một verifier cho phép leeway quá lớn có thể tiếp tục chấp nhận token lâu hơn chính sách dự định.

TTL ngắn giảm thời gian token cũ còn có thể được dùng, nhưng có các chi phí:

- Client phải xin access token mới thường xuyên hơn.
- Authorization server nhận nhiều request cấp hoặc làm mới token hơn.
- Khi mạng hoặc authorization server gián đoạn, client có thể không lấy được token mới.
- Các client mobile và dịch vụ nền cần xử lý refresh, retry và lỗi hết hạn cẩn thận.

TTL phải phù hợp với độ nhạy cảm của tài nguyên, khả năng chịu tải và yêu cầu thu hồi. Không nên chọn TTL chỉ vì một con số phổ biến; cần xác định thời gian chấp nhận rủi ro mà nghiệp vụ cho phép.

## 5. Các giới hạn cần đánh giá riêng

### 5.1. Trạng thái tài khoản, phiên và grant

JWT không tự cập nhật khi tài khoản bị khóa, người dùng logout, phiên bị thu hồi hoặc consent thay đổi. Nếu các hành động này phải có hiệu lực gần như tức thời, API cần kiểm tra trạng thái liên quan hoặc nhận tín hiệu thu hồi đáng tin cậy.

Có thể dùng định danh phiên trong claim để gắn token với một phiên cụ thể, hoặc dùng phiên bản trạng thái của người dùng. Tuy nhiên, claim chỉ mang ý nghĩa khi API có nguồn dữ liệu hiện tại để so sánh. Nếu phiên bản được cache quá lâu, độ trễ vẫn tồn tại.

### 5.2. Thay đổi quyền

Scope trong access token thường là tập quyền được cấp tại thời điểm phát hành. Khi quyền thay đổi, token hiện tại vẫn giữ scope cũ. API cần quyết định scope là giới hạn quyền tối đa trong token hay chỉ là một đầu vào cho chính sách phân quyền.

Với tài nguyên nhạy cảm, API có thể kết hợp scope trong token với trạng thái quyền hiện tại của tài nguyên hoặc người dùng. Điều này giúp áp dụng thay đổi quyền sớm hơn nhưng làm tăng phụ thuộc vào nguồn dữ liệu phân quyền. Cần xác định cache quyền và cơ chế invalidation để tránh quyết định cũ tồn tại quá lâu.

### 5.3. Khóa ký bị xâm phạm

Verifier ngoại tuyến thường cache JWKS. Nếu khóa riêng của issuer bị lộ, kẻ tấn công có thể tạo JWT giả có chữ ký hợp lệ theo khóa công khai mà verifier đang tin cậy. Xóa khóa khỏi JWKS không lập tức xóa bản sao đã cache ở mọi API.

Ứng phó sự cố cần phối hợp ngừng ký bằng khóa bị ảnh hưởng, phát hành hoặc chuyển sang khóa mới, làm mới cache verifier và có cơ chế chặn khẩn cấp cho `kid` bị xâm phạm. Việc xoay vòng khóa bình thường cần bảo đảm token hợp lệ cũ còn đủ thời gian xác minh; quy trình khẩn cấp phải ưu tiên loại bỏ niềm tin vào khóa đã lộ.

### 5.4. Token bị sao chép hoặc phát lại

JWT access token dạng bearer cho phép bất kỳ bên nào sở hữu chuỗi token sử dụng nó, miễn là token còn được chấp nhận. Xác minh chữ ký ngoại tuyến không xác định ai đang gửi token. Nếu token bị lấy từ log, bộ nhớ trình duyệt, thiết bị hoặc proxy, kẻ khác có thể phát lại token.

Giảm rủi ro bằng cách bảo vệ token khi lưu trữ và truyền tải, tránh ghi token vào log, dùng TTL phù hợp, giới hạn audience và scope, phát hiện hành vi bất thường và cân nhắc sender-constrained token như mTLS hoặc DPoP khi phù hợp. Ràng buộc người gửi làm giảm khả năng dùng token bị đánh cắp đơn lẻ, nhưng verifier vẫn phải xác minh proof theo giao thức và xử lý chống replay cho proof.

### 5.5. Sai lệch giữa các resource server

Một hệ thống có nhiều API có thể không dùng cùng cấu hình issuer, audience, leeway, TTL hoặc phiên bản JWKS. Một API có thể từ chối token trong khi API khác vẫn chấp nhận. Nếu mỗi API có denylist hoặc cache cục bộ, dữ liệu thu hồi có thể được phân phối không đồng đều.

Cần quản lý cấu hình xác minh tập trung, theo dõi tuổi JWKS cache, đo độ trễ phân phối sự kiện và kiểm thử cùng một token trên toàn bộ resource server. Mục tiêu thu hồi phải được định nghĩa ở cấp hệ thống, không chỉ tại một instance.

## 6. Cơ chế bổ sung cho xác minh ngoại tuyến

Không phải mọi request đều cần gọi authorization server. Có thể kết hợp xác minh cục bộ với các cơ chế bổ sung theo mức rủi ro.

| Cơ chế | Cách áp dụng | Giới hạn còn lại |
|---|---|---|
| Access token TTL ngắn | API kiểm tra `exp`; token cũ tự hết hạn nhanh | Không chặn ngay trước thời điểm hết hạn |
| Introspection | API hỏi trạng thái token từ authorization server | Phụ thuộc mạng; cache introspection tạo độ trễ |
| Denylist theo `jti` | API từ chối token có định danh bị thu hồi | Cần phân phối trạng thái và dọn dữ liệu |
| Sự kiện thu hồi | API cập nhật cache cục bộ khi nhận sự kiện | Sự kiện có thể trễ, lặp hoặc thất lạc |
| Phiên bản phiên hoặc quyền | So sánh claim với phiên bản hiện tại | Cần đọc trạng thái mới; cache có thể cũ |
| Kiểm tra quyền trực tuyến | Đánh giá quyền hiện tại ở thao tác nhạy cảm | Tăng độ trễ và phụ thuộc dịch vụ quyền |

Các cơ chế có thể kết hợp. Ví dụ, API xác minh JWT ngoại tuyến cho phần lớn request đọc, nhưng yêu cầu kiểm tra phiên trực tuyến trước thao tác quản trị. Sự kiện thu hồi giúp cập nhật cache tại các API, trong khi TTL ngắn giới hạn rủi ro nếu sự kiện bị bỏ lỡ.

Nếu dùng `jti` để nhận diện token, nên gắn định danh với issuer khi tra cứu, chẳng hạn cặp `(iss, jti)`, để tránh trùng định danh giữa các issuer. Bản ghi denylist có thể được giữ đến khi token hết hạn cộng dung sai đồng hồ. Không cần lưu bearer token nguyên văn trong denylist.

## 7. Xây dựng pipeline xác minh an toàn

Một pipeline xác minh JWT nên có thứ tự rõ ràng và từ chối sớm khi có điều kiện không đạt:

```text
Nhận Authorization: Bearer
          |
          v
Phân tích cấu trúc JWT an toàn
          |
          v
Chọn issuer và khóa từ cấu hình tin cậy
          |
          v
Kiểm tra thuật toán allowlist và xác minh chữ ký
          |
          v
Kiểm tra iss, aud, exp, nbf và profile token
          |
          v
Kiểm tra scope / quyền của endpoint
          |
          v
Kiểm tra trạng thái động nếu rủi ro yêu cầu
          |
          v
Cho phép xử lý request
```

Các nguyên tắc cần giữ:

- Không lấy URL JWKS tùy ý từ claim hoặc header của token để tải khóa. Nguồn issuer và JWKS phải được cấu hình hoặc được khám phá từ metadata tin cậy theo quy trình có kiểm soát.
- Không chấp nhận thuật toán `none` hoặc thuật toán ngoài allowlist. Cấu hình khóa và thuật toán phải khớp với profile issuer đã thống nhất.
- So khớp `iss` chính xác; không chỉ kiểm tra chuỗi có chứa domain mong muốn.
- Kiểm tra `aud` để bảo đảm token được phát hành cho đúng API. Token hợp lệ cho API khác không tự động hợp lệ ở API hiện tại.
- Kiểm tra `exp` và `nbf` với clock skew nhỏ, có giới hạn. Claim `iat` có thể được dùng để phát hiện token quá cũ theo chính sách.
- Kiểm tra loại token và profile. Không dùng ID token làm access token chỉ vì cả hai đều là JWT.
- Chỉ sử dụng claim quyền sau khi chữ ký và ngữ cảnh token đã được xác minh.
- Áp dụng kiểm tra trạng thái động ở những thao tác cần hiệu lực thu hồi nhanh.

Khi xác minh thất bại, API trả lỗi phù hợp và không tiết lộ chi tiết nội bộ có thể hỗ trợ kẻ tấn công. Log nên ghi loại lỗi và mã tương quan, tránh ghi toàn bộ token.

## 8. Quyết định fail-open hay fail-closed

Nếu API bổ sung introspection, denylist hoặc kiểm tra phiên trực tuyến, các dịch vụ trạng thái có thể tạm thời không khả dụng. Hệ thống cần định nghĩa trước hành vi khi không thể lấy trạng thái mới.

- **Fail-closed:** từ chối request nếu không thể xác nhận trạng thái cần thiết. Cách này hạn chế nguy cơ chấp nhận token đã thu hồi nhưng có thể làm giảm tính sẵn sàng.
- **Fail-open có giới hạn:** dùng dữ liệu đã cache trong một khoảng stale tối đa được xác định. Cách này duy trì một phần khả năng phục vụ nhưng kéo dài cửa sổ chấp nhận trạng thái cũ.
- **Chính sách theo endpoint:** thao tác nhạy cảm yêu cầu trạng thái mới; thao tác ít rủi ro có thể dùng cache trong giới hạn đã phê duyệt.

Không nên để lỗi kết nối tự động biến thành chấp nhận mọi JWT. Nếu fail-open được cho phép, phải có giới hạn stale, telemetry và điều kiện dừng rõ ràng. Nếu fail-closed được áp dụng, cần dự phòng năng lực và kiểm soát lỗi để một sự cố trạng thái không gây gián đoạn ngoài dự kiến.

## 9. Ví dụ thiết kế theo mức độ nhạy cảm

Một nền tảng quản lý đơn hàng dùng JWT access token TTL 8 phút. API đọc danh sách đơn hàng xác minh JWT ngoại tuyến, kiểm tra audience và scope. Khi người dùng bị khóa, token hiện tại có thể vẫn được chấp nhận cho đến khi hết hạn nếu API không kiểm tra trạng thái tài khoản.

Với thao tác hoàn tiền, hệ thống yêu cầu thêm trạng thái phiên và quyền hiện tại trước khi xử lý. Khi quản trị viên thu hồi phiên:

1. Authorization server đánh dấu phiên và refresh token liên quan không còn hoạt động.
2. Hệ thống phát sự kiện chứa định danh phiên đã được kiểm soát.
3. Các API cập nhật cache trạng thái phiên và từ chối token gắn với phiên đó.
4. Endpoint hoàn tiền kiểm tra trạng thái hiện tại trước khi thực hiện thao tác.
5. Nếu một API bỏ lỡ sự kiện, TTL access token và chính sách kiểm tra trực tuyến tạo lớp giới hạn bổ sung.

Trong thiết kế này, xác minh ngoại tuyến vẫn có ích cho request thông thường. Thao tác có rủi ro cao nhận thêm kiểm tra trạng thái vì hậu quả của việc dùng quyền cũ lớn hơn chi phí của một lượt kiểm tra bổ sung. Mục tiêu thu hồi phải được đo từ thời điểm hệ thống ghi nhận thu hồi đến lúc từng API từ chối request.

## 10. Kiểm thử giới hạn của token đã cấp

Nên kiểm thử các tình huống sau trước khi đưa chính sách vào vận hành:

- Cấp JWT rồi gỡ scope; xác nhận API phản ứng đúng với quyền đã thay đổi.
- Cấp JWT rồi khóa tài khoản hoặc kết thúc phiên; đo thời gian API ngừng chấp nhận token.
- Thu hồi refresh token; xác nhận client không thể làm mới và kiểm tra riêng access token đang còn hạn.
- Dùng token đúng chữ ký nhưng sai issuer hoặc audience; xác nhận API từ chối.
- Dùng token hết hạn, chưa đến `nbf` hoặc có clock skew; xác nhận leeway đúng cấu hình.
- Xoay vòng khóa và mô phỏng khóa bị xâm phạm; xác nhận verifier cập nhật JWKS và có đường chặn khẩn cấp.
- Gửi token bị sao chép từ client khác; xác nhận giới hạn của bearer token và cơ chế sender constraint nếu được dùng.
- Làm gián đoạn introspection hoặc kênh sự kiện; xác nhận fail-open/fail-closed và giới hạn stale.
- Kiểm tra cùng token trên tất cả resource server để phát hiện cấu hình xác minh không đồng nhất.

Theo dõi số token bị từ chối theo nguyên nhân, tuổi JWKS cache, tỷ lệ introspection, số entry denylist, độ trễ phân phối sự kiện và thời gian từ thu hồi đến từ chối ở từng API. Dữ liệu giám sát phải tránh chứa bearer token hoặc refresh token.

## 11. Nguyên tắc cần nhớ

- JWT đã ký phản ánh các claim tại thời điểm phát hành; thay đổi tài khoản, phiên, consent hoặc quyền không tự sửa token cũ.
- Xác minh ngoại tuyến chứng minh chữ ký và các claim được kiểm tra phù hợp với cấu hình hiện tại; nó không tự chứng minh trạng thái động vẫn còn hiệu lực.
- `exp` đặt giới hạn tự nhiên cho token, nhưng TTL và clock skew phải được chọn có chủ đích.
- Scope trong token là dữ liệu đã cấp; API có thể cần kiểm tra thêm quyền hiện tại cho thao tác nhạy cảm.
- JWKS cache, denylist và sự kiện thu hồi đều có độ trễ phân phối cần được tính vào chính sách.
- Bearer JWT bị sao chép có thể bị phát lại khi còn hiệu lực; cần bảo vệ token và cân nhắc sender constraint.
- Kết hợp xác minh ngoại tuyến với kiểm tra trạng thái theo rủi ro, đặt giới hạn thời gian rõ ràng và đo thời điểm mọi API thực sự từ chối token.

Một hệ thống an toàn phải trả lời được hai điều: API đang xác minh điều gì từ JWT, và API lấy thông tin ở đâu để biết trạng thái nào đã thay đổi kể từ khi JWT được cấp.

