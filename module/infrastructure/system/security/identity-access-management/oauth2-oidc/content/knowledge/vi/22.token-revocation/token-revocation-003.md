# Token introspection và trạng thái active

Resource server cần biết access token mà client gửi đến còn được authorization server chấp nhận hay không. Việc kiểm tra chữ ký và thời hạn có thể đủ với một số JWT, nhưng không phải lúc nào cũng phản ánh được trạng thái thu hồi mới nhất. Token introspection cung cấp một cách để resource server hỏi authorization server về trạng thái hiện tại của token.

Trong OAuth 2.0, introspection đặc biệt hữu ích với token opaque vì resource server không thể tự đọc và xác minh token. Nó cũng có thể được dùng với JWT khi hệ thống cần kiểm tra trạng thái tập trung, chẳng hạn sau khi người dùng đăng xuất hoặc token bị thu hồi. Bài này tập trung vào giao thức introspection theo RFC 7662 và ý nghĩa của trường `active` trong phản hồi.

## 1. Token introspection giải quyết vấn đề gì?

Access token là thông tin xác thực mà client gửi cho resource server để truy cập tài nguyên. Resource server cần xác định token có được phát hành bởi issuer đáng tin, còn hiệu lực, dành cho API hiện tại và có đủ quyền cho thao tác hay không.

Với JWT được ký, resource server có thể xác minh chữ ký và các claim như `iss`, `aud`, `exp` bằng khóa công khai đã tin cậy. Cách này giảm số lần gọi mạng và vẫn hoạt động khi authorization server tạm thời không truy cập được. Tuy nhiên, một JWT đã ký vẫn có thể còn nằm trong thời hạn `exp` sau khi người dùng đăng xuất, quản trị viên khóa tài khoản hoặc authorization server thu hồi token. Nếu resource server chỉ xác minh cục bộ, thay đổi trạng thái đó có thể chưa được phản ánh.

Với token opaque, resource server không có cấu trúc claim để tự xác minh. Nó cần hỏi authorization server hoặc một dịch vụ trạng thái tin cậy. Introspection chuẩn hóa cách gửi token và nhận phản hồi về trạng thái của token. Authorization server có thể kiểm tra kho token, trạng thái thu hồi, thời hạn và chính sách phát hành trước khi trả lời.

Introspection không thay thế việc kiểm tra quyền của API. Trạng thái `active: true` cho biết authorization server hiện xem token là đang hoạt động theo chính sách của mình. Resource server vẫn phải xác định token có dành cho API đó, có scope phù hợp và có đáp ứng các quy tắc nghiệp vụ hay không.

## 2. Endpoint introspection theo RFC 7662

Authorization server công bố một introspection endpoint. Resource server được cấp quyền gọi endpoint này và xác thực chính nó theo phương thức mà authorization server hỗ trợ, chẳng hạn client authentication bằng thông tin bí mật hoặc cơ chế khóa/chứng thư đã cấu hình. Endpoint phải được bảo vệ bằng TLS và không nên mở cho mọi client tùy ý truy vấn trạng thái token.

Theo RFC 7662, resource server gửi yêu cầu HTTP POST với nội dung `application/x-www-form-urlencoded`. Tham số `token` là bắt buộc; `token_type_hint` là tùy chọn và chỉ gợi ý loại token để authorization server tra cứu nhanh hơn.

Ví dụ yêu cầu minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-or-jwt-token-value&token_type_hint=access_token
```

`token_type_hint` không phải bằng chứng về loại token và không được dùng để bỏ qua việc xác minh. Authorization server có thể dùng gợi ý này để chọn nơi tra cứu; nếu không tìm thấy theo gợi ý, nó vẫn phải xử lý theo cách phù hợp với các loại token được hỗ trợ. Không gửi access token trong query string vì URL thường xuất hiện trong log, lịch sử trình duyệt và hệ thống giám sát.

Resource server phải được authorization server nhận diện và cho phép introspect. Việc xác thực client của resource server khác với việc xác thực người dùng cuối: resource server đang chứng minh danh tính dịch vụ được phép hỏi trạng thái token. Thông tin xác thực này phải được quản lý như bí mật hoặc khóa dịch vụ và không được chia sẻ cho ứng dụng client thông thường.

## 3. Đọc trường `active`

Phản hồi introspection là một đối tượng JSON. Trường `active` là trường bắt buộc và có kiểu boolean:

```json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "client_id": "web-storefront",
  "token_type": "Bearer",
  "exp": 1796386600,
  "iat": 1796383000,
  "sub": "user-8f31a2",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://identity.example.com/",
  "jti": "9b2b1f7d-2b8d-4a36-a0c7-5d37b49f19a2"
}
```

Trong ví dụ, `active: true` có nghĩa authorization server hiện xem token là đang hoạt động. Các trường còn lại là thông tin bổ sung có thể được trả về khi token hoạt động và chính sách của authorization server cho phép tiết lộ. Chúng có thể gồm:

| Trường | Ý nghĩa | Cách resource server sử dụng |
|---|---|---|
| `scope` | Các scope được cấp, thường là chuỗi phân tách bằng dấu cách | Kiểm tra quyền cần thiết cho thao tác |
| `client_id` | OAuth client đã yêu cầu token | Áp dụng chính sách theo ứng dụng gọi |
| `token_type` | Loại token, ví dụ `Bearer` | Xác định cách token được sử dụng |
| `exp` | Thời điểm hết hạn theo Unix time, tính bằng giây | Giới hạn thời gian chấp nhận token |
| `iat` | Thời điểm phát hành theo Unix time, tính bằng giây | Kiểm tra độ mới và hỗ trợ truy vết |
| `nbf` | Thời điểm token bắt đầu có hiệu lực, nếu được trả về | Không chấp nhận token trước thời điểm này |
| `sub` | Chủ thể mà token đại diện | Xác định principal và kiểm tra quyền sở hữu tài nguyên |
| `aud` | Resource server hoặc các audience được cấp token | Xác nhận token dành cho API hiện tại |
| `iss` | Authorization server phát hành token | Xác nhận nguồn phát hành mong đợi |
| `jti` | Định danh token | Hỗ trợ đối soát hoặc kiểm tra trạng thái theo chính sách |

Các trường bổ sung không thay thế `active`. Ví dụ, việc phản hồi có `exp` ở tương lai không đủ để kết luận token đang hoạt động nếu `active` là `false`. Ngược lại, `active: true` cũng không tự cấp quyền truy cập vào mọi API. Resource server cần kiểm tra audience, scope và chính sách riêng sau khi xác nhận trạng thái.

Nếu token không hoạt động, không được biết đến, đã hết hạn hoặc đã bị thu hồi, phản hồi thường có dạng tối giản:

```json
{
  "active": false
}
```

Authorization server không cần tiết lộ lý do cụ thể vì thông tin như token có tồn tại hay đã bị thu hồi có thể hữu ích cho kẻ tấn công. Resource server thường chỉ cần biết rằng token không được chấp nhận.

## 4. `active` có nghĩa chính xác là gì?

RFC 7662 yêu cầu authorization server trả lời liệu token hiện có đang hoạt động hay không. Cách xác định trạng thái cụ thể phụ thuộc vào cách triển khai và dữ liệu mà authorization server quản lý. Một cách hiểu hợp lý là token đã được authorization server phát hành, chưa bị thu hồi và vẫn nằm trong khoảng thời gian hiệu lực.

Authorization server có thể trả `active: false` trong các trường hợp như:

- Không tìm thấy token hoặc token không được issuer này phát hành.
- Token đã hết hạn hoặc chưa đến thời điểm bắt đầu hiệu lực.
- Token đã bị thu hồi theo yêu cầu của người dùng, client hoặc quản trị viên.
- Phiên, grant hoặc trạng thái liên quan đã bị vô hiệu hóa theo chính sách của authorization server.
- Token không còn đáp ứng điều kiện để được sử dụng trong ngữ cảnh introspection hiện tại.

Trạng thái active là đánh giá của authorization server tại thời điểm xử lý yêu cầu. Nó không nhất thiết có nghĩa người dùng đang tương tác trên ứng dụng, trình duyệt vẫn mở hoặc tài khoản luôn ở trạng thái đăng nhập. Ví dụ, một access token có thể còn active dù người dùng đã đóng trình duyệt, nếu việc đóng trình duyệt không làm thay đổi trạng thái token ở authorization server.

Một số hệ thống có thể áp dụng chính sách theo resource server đang gọi. Vì vậy, resource server phải được xác thực đúng danh tính và authorization server cần biết dịch vụ nào đang yêu cầu introspection. Nếu cùng một token không được phép dùng cho API hiện tại, authorization server có thể trả inactive theo chính sách hoặc trả thông tin audience để resource server tự kiểm tra. Hai phía cần thống nhất hành vi này trong hợp đồng tích hợp.

## 5. Resource server sử dụng kết quả như thế nào?

Một luồng xử lý điển hình có thể diễn ra như sau:

1. Client gửi access token đến API qua HTTPS, thường trong header `Authorization: Bearer`.
2. API lấy token từ request và gọi introspection endpoint bằng danh tính dịch vụ đã được cấp quyền.
3. Authorization server xác thực resource server, tra cứu token và trả phản hồi JSON.
4. API yêu cầu `active` phải là boolean `true`. Nếu `false`, API từ chối yêu cầu như một thông tin xác thực không hợp lệ.
5. Nếu token active, API kiểm tra audience, scope, subject, tenant và các claim cần thiết theo hợp đồng.
6. API tiếp tục kiểm tra quyền ở cấp tài nguyên và nghiệp vụ trước khi thực hiện thao tác.

Ví dụ, một API đơn hàng cần scope `orders:cancel` để hủy đơn. Nếu introspection trả `active: true` nhưng `scope` chỉ có `orders:read`, token vẫn không đủ quyền. API nên trả 403 cho yêu cầu bị từ chối vì thiếu quyền. Nếu `active: false`, token không được chấp nhận và API thường trả 401.

Không nên chỉ kiểm tra `active` rồi bỏ qua các claim khác. Khi phản hồi có `aud`, resource server phải xác nhận audience chứa API của mình. Nếu hệ thống yêu cầu issuer cụ thể, hãy kiểm tra `iss`. Scope phải được phân tích theo đúng định dạng đã thỏa thuận; claim tenant và subject phải được dùng nhất quán khi truy cập dữ liệu. Việc kiểm tra trạng thái token và việc quyết định quyền là hai phần liên tiếp của quá trình bảo vệ API.

Phản hồi thành công của endpoint introspection thường là HTTP 200 với JSON chứa `active`. `active: false` là một kết quả hợp lệ của truy vấn, không phải lỗi xác thực resource server. Nếu resource server không xác thực được với endpoint hoặc không được phép introspect, authorization server có thể trả lỗi HTTP như 401 hoặc 403. Nếu endpoint không truy cập được do lỗi mạng hoặc timeout, resource server không có kết quả trạng thái và phải xử lý theo chính sách sẵn sàng đã định trước.

## 6. Introspection với JWT và token opaque

Introspection có thể áp dụng cho cả token opaque và JWT, nhưng lợi ích và chi phí khác nhau:

| Tiêu chí | Xác minh JWT cục bộ | Introspection |
|---|---|---|
| Dữ liệu token | Resource server đọc claim sau khi xác minh chữ ký | Authorization server tra cứu và trả trạng thái cùng metadata được phép |
| Token opaque | Không thể tự xác minh nếu không có cơ chế tra cứu khác | Phù hợp vì resource server không cần biết cấu trúc token |
| Độ trễ mỗi request | Thấp hơn, không cần gọi issuer ở mỗi request | Có thêm một lượt gọi mạng, trừ khi dùng cache |
| Trạng thái thu hồi | Thường chỉ phản ánh sau khi token hết hạn, trừ khi có denylist hoặc cơ chế bổ sung | Có thể phản ánh trạng thái mới nhất mà authorization server quản lý |
| Phụ thuộc dịch vụ | Có thể hoạt động khi issuer tạm thời không truy cập được nếu đã có khóa hợp lệ | Phụ thuộc khả năng truy cập introspection endpoint hoặc cache còn hiệu lực |

Với JWT, introspection hữu ích khi hệ thống cần trạng thái thu hồi tập trung hoặc muốn áp dụng cùng một giao diện kiểm tra cho nhiều định dạng token. Nếu resource server chỉ xác minh JWT cục bộ, việc thu hồi token thường cần TTL ngắn, denylist theo `jti`, kiểm tra trạng thái phiên hoặc cơ chế khác. Chữ ký JWT không tự cập nhật khi authorization server thu hồi token.

Với token opaque, introspection là cách phổ biến để resource server xác định token còn hiệu lực và lấy thông tin cần thiết cho việc cấp quyền. Token opaque không có nghĩa là token kém an toàn; nó chỉ không công khai cấu trúc mà resource server có thể tự giải mã.

## 7. Cache kết quả và độ trễ thu hồi

Gọi introspection cho mọi request giúp resource server nhận trạng thái mới nhất mà authorization server có thể cung cấp, nhưng làm tăng độ trễ và tải cho endpoint. Nhiều hệ thống cache kết quả trong một khoảng thời gian ngắn. Cache giúp giảm số lượt gọi nhưng tạo ra một khoảng trễ giữa thời điểm token bị thu hồi và thời điểm mọi resource server ngừng chấp nhận token đó.

Ví dụ, nếu API cache kết quả `active: true` trong 60 giây, token bị thu hồi ngay sau lần introspection thành công vẫn có thể được API chấp nhận trong phần thời gian cache còn lại. Vì vậy, TTL cache phải dựa trên mức độ rủi ro và thời gian thu hồi tối đa mà hệ thống cam kết.

Các nguyên tắc triển khai thường dùng:

- Giới hạn thời gian cache kết quả active theo cửa sổ thu hồi cho phép; không cache lâu hơn thời gian còn lại đến `exp` nếu phản hồi cung cấp thời hạn này.
- Cân nhắc không cache hoặc chỉ cache rất ngắn với thao tác nhạy cảm như thay đổi thông tin xác thực, thanh toán hoặc quản trị quyền.
- Nếu cache kết quả inactive, dùng TTL phù hợp để tránh giữ một trạng thái cũ quá lâu sau khi có token mới hoặc một tình huống khôi phục hợp lệ.
- Dùng hash của token làm khóa cache thay vì lưu token thô. Không ghi token vào log, metric label hoặc trace.
- Xóa hoặc vô hiệu hóa cache liên quan khi nhận được sự kiện thu hồi đáng tin cậy nếu hệ thống có cơ chế push trạng thái.
- Theo dõi tỷ lệ cache hit, độ trễ introspection, timeout, lỗi xác thực resource server và số lượng token inactive mà không ghi lộ giá trị token.

Cache không nên biến một kết quả cũ thành quyết định có hiệu lực vô thời hạn. Nếu hệ thống cần thu hồi gần như tức thời, hãy giảm TTL cache hoặc dùng cơ chế truyền sự kiện thu hồi đến resource server. Cần xác định rõ giới hạn thời gian chấp nhận token sau khi thu hồi trong thiết kế vận hành.

## 8. Tính sẵn sàng và cách xử lý khi introspection lỗi

Introspection tạo thêm một phụ thuộc mạng giữa resource server và authorization server. Khi endpoint bị lỗi, API phải quyết định có tiếp tục xử lý yêu cầu hay không. Quyết định này cần dựa trên mức độ nhạy cảm của tài nguyên và cam kết về thu hồi token.

Với API nhạy cảm, chính sách fail closed thường phù hợp: nếu không thể xác nhận trạng thái token và không có kết quả cache còn hiệu lực, API từ chối yêu cầu tạm thời. Cách này có thể làm giảm tính sẵn sàng khi authorization server gặp sự cố nhưng tránh chấp nhận token mà trạng thái hiện tại chưa xác minh được.

Fail open cho phép API tiếp tục dựa vào kết quả cũ hoặc một cơ chế xác minh khác khi introspection lỗi. Cách này tăng khả năng phục vụ nhưng có thể chấp nhận token đã bị thu hồi. Nếu cân nhắc fail open, cần giới hạn thời gian, giới hạn loại thao tác và ghi nhận rõ rủi ro; không dùng nó như một fallback mặc định cho mọi API.

Để giảm ảnh hưởng của sự cố, có thể dùng timeout ngắn, connection pooling, circuit breaker, giới hạn tốc độ gọi và cache có TTL. Các biện pháp này phải tránh tạo ra một tình huống mà lỗi endpoint khiến API chấp nhận token không có trạng thái đáng tin cậy. Khi circuit breaker mở, hệ thống vẫn phải tuân theo chính sách fail closed hoặc fallback đã được phê duyệt.

## 9. Bảo vệ introspection endpoint

Introspection endpoint là một giao diện nhạy cảm vì người gọi có thể gửi token để tìm hiểu trạng thái và nhận metadata liên quan. Nếu endpoint bị lộ cho đối tượng không được phép, kẻ tấn công có thể dùng nó để kiểm tra token bị đánh cắp hoặc thu thập thông tin về người dùng và client.

Các biện pháp cần có:

- Chỉ cho phép resource server đã đăng ký và được cấp quyền gọi endpoint; dùng phương thức client authentication mạnh theo khả năng của hệ thống.
- Bắt buộc HTTPS, xác minh chứng thư máy chủ và không chuyển token qua URL hoặc kênh không mã hóa.
- Áp dụng quyền tối thiểu: mỗi resource server chỉ được introspect những token hoặc audience mà nó cần xử lý.
- Giới hạn tốc độ và giám sát hành vi bất thường để giảm dò đoán token và lạm dụng endpoint.
- Trả về ít metadata nhất cần thiết. Với token inactive, tránh tiết lộ lý do chi tiết hoặc thông tin chủ thể.
- Bảo vệ thông tin xác thực của resource server, luân chuyển bí mật/khóa theo quy trình và không chia sẻ credential giữa môi trường.
- Không ghi token hoặc toàn bộ phản hồi chứa dữ liệu cá nhân vào log. Nếu cần đối soát, dùng mã tương quan hoặc hash phù hợp.

## 10. Phân biệt introspection với revocation

Introspection và revocation có liên quan nhưng thực hiện hai việc khác nhau:

| Cơ chế | Câu hỏi được trả lời | Hành động chính |
|---|---|---|
| Introspection (RFC 7662) | Token hiện có active hay không? | Đọc trạng thái và metadata của token |
| Revocation (RFC 7009) | Có thể vô hiệu hóa token này không? | Gửi yêu cầu thu hồi token đến authorization server |

Resource server thường gọi introspection để quyết định có chấp nhận token cho request hiện tại hay không. Client hoặc thành phần được cấp quyền gọi revocation endpoint để yêu cầu authorization server thu hồi token. Gọi introspection không làm token bị thu hồi; gửi yêu cầu revocation cũng không tự động xóa cache trạng thái đang có ở mọi resource server. Hệ thống cần phối hợp TTL cache, trạng thái tại authorization server và cơ chế cập nhật cache để đạt thời gian thu hồi mong muốn.

## 11. Checklist tích hợp

Trước khi đưa introspection vào vận hành, hãy xác nhận:

- [ ] Introspection endpoint đến từ issuer đáng tin và chỉ truy cập qua HTTPS.
- [ ] Resource server có danh tính riêng, được authorization server xác thực và cấp quyền introspect.
- [ ] Request dùng POST với `application/x-www-form-urlencoded`; token không xuất hiện trong URL hoặc log.
- [ ] `token` được gửi đúng; `token_type_hint` chỉ là gợi ý, không được xem là bằng chứng.
- [ ] Resource server yêu cầu `active` là boolean `true` trước khi sử dụng metadata.
- [ ] Audience, scope, issuer, subject và chính sách nghiệp vụ được kiểm tra sau khi token active.
- [ ] Phản hồi inactive được xử lý như token không hợp lệ; lỗi endpoint và lỗi xác thực resource server được phân biệt.
- [ ] TTL cache phản ánh thời gian thu hồi cho phép và không vượt quá thời hạn token.
- [ ] Chính sách fail closed/fail open, timeout, circuit breaker và hành vi khi endpoint gián đoạn đã được xác định.
- [ ] Log, metric và trace không làm lộ token hoặc metadata nhạy cảm.

Introspection tạo ra một điểm kiểm tra trạng thái tập trung giữa authorization server và resource server. Khi `active` được hiểu đúng, kết quả được kiểm tra cùng audience và quyền, đồng thời cache và lỗi mạng được xử lý theo chính sách rõ ràng, hệ thống có thể phản ánh việc thu hồi token với độ trễ phù hợp yêu cầu bảo mật.
