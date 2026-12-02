# Đánh giá token còn được API chấp nhận sau thu hồi

## 1. Vấn đề cần chứng minh

Một quản trị viên đã logout user, thu hồi token hoặc vô hiệu hóa client trong Keycloak, nhưng request tới API vẫn trả kết quả thành công. Đây có thể là giới hạn đã biết của kiến trúc, cache chưa cập nhật, thao tác thu hồi chưa đúng phạm vi hoặc lỗi thực thi tại API. Chỉ nhìn trạng thái trong Admin Console không đủ để phân biệt.

Mục tiêu của bài học là đánh giá bằng chứng: token nào đã được xử lý, API nào còn chấp nhận, trong khoảng thời gian nào và vì sao. Nội dung áp dụng cho Keycloak cùng các API ở bất kỳ ngôn ngữ/framework nào; trọng tâm là giao thức, trạng thái và đường xác minh thực tế.

Sau bài học, người học có thể:

- Phân biệt logout, token revocation, session revocation, disable user/client và thay credentials.
- Xác định API kiểm tra JWT cục bộ, gọi introspection hay dùng một cơ chế trạng thái khác.
- Thiết kế thí nghiệm thu hồi có baseline, token đối chứng và mốc thời gian rõ ràng.
- Đọc đúng kết quả introspection, HTTP status và log quyết định truy cập.
- Đo cửa sổ API còn chấp nhận token và đề xuất biện pháp thu hẹp theo rủi ro.

Ví dụ dùng realm `workforce`, client ứng dụng `portal` và resource server `orders-api`. Đây là cấu hình minh họa. Các hành vi cụ thể cần được kiểm chứng ở đúng phiên bản Keycloak, thư viện xác minh, gateway và topology đang triển khai.

## 2. “Thu hồi” có thể là nhiều thao tác khác nhau

| Thao tác | Mục tiêu trực tiếp | Điều không nên mặc định |
| --- | --- | --- |
| Xóa cookie/phiên ở ứng dụng | Kết thúc đăng nhập cục bộ | Token đã phát hành tại Keycloak đều mất hiệu lực ở mọi API |
| Logout phiên SSO | Kết thúc phiên đăng nhập liên quan | Mọi JWT access token đã phát hành bị API cục bộ từ chối ngay |
| Gọi token revocation endpoint | Thu hồi token/grant theo khả năng và chính sách server | HTTP thành công chứng minh mọi resource server đã cập nhật |
| Thu hồi phiên của user | Ngăn tiếp tục dùng phiên theo trạng thái mới | Mọi API đều tra cứu trạng thái phiên ở mỗi request |
| Disable user | Chặn khả năng theo trạng thái user | Token cũ tự thay đổi nội dung hoặc chữ ký |
| Disable client | Ngăn/giới hạn hoạt động client theo cấu hình | Mọi token cũ của client tự biến mất khỏi các API |
| Đổi client secret hoặc khóa client | Ngăn xác thực client bằng credentials cũ | Access token đã cấp tự mất hiệu lực |
| Gỡ role | Thay đổi quyền nguồn của user | Claim role trong JWT cũ được sửa lại |
| Cập nhật not-before policy | Đặt mốc thu hồi theo phạm vi hỗ trợ | Thư viện JWT bất kỳ tự biết mốc mới |

Trong Keycloak, tài liệu phân biệt việc sign out sessions với xử lý access token còn lưu hành; cơ chế đẩy revocation policy cũng phụ thuộc client tích hợp có hỗ trợ. [Session revocation và giới hạn tại client](https://www.keycloak.org/docs/latest/server_admin/index.html#_sessions)

Trước khi điều tra, viết chính xác thao tác đã thực hiện, đối tượng đích, realm, thời điểm và kết quả. Câu “đã revoke user” không cho biết đang nói về phiên, consent, offline access hay một token cụ thể.

## 3. Vì sao token đã thu hồi vẫn có thể qua API?

### 3.1. JWT cục bộ không tự hỏi trạng thái hiện tại

Một API có thể xác minh JWT theo các bước:

```text
Chữ ký hợp lệ theo khóa tin cậy
    + issuer đúng
    + audience đúng
    + thời hạn và các ràng buộc token hợp lệ
    + scope/role và quyền nghiệp vụ đủ
        -> chấp nhận request
```

Nếu đường xử lý không hỏi Keycloak hoặc một kho trạng thái thu hồi, API chỉ biết thông tin trong token và cấu hình cục bộ. Một thao tác thay đổi trạng thái ở Keycloak không làm thay đổi chuỗi JWT đã phát hành.

Các claim `exp`, `nbf`, `iat` có ngữ nghĩa khác nhau. `exp` là thời điểm hết hạn; `nbf` là thời điểm chưa được dùng trước đó; `iat` mô tả thời điểm phát hành. Chúng không tự mang một danh sách thu hồi cập nhật theo thời gian. [Các registered claims của JWT, RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)

Không nhầm claim `nbf` bên trong token với một not-before/revocation policy mới được đặt ở Keycloak. Token cũ không tự được viết lại để chứa mốc chính sách vừa thay đổi.

### 3.2. Introspection cung cấp trạng thái nhưng có độ trễ

Một đường kiểm tra khác:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API/Gateway
    participant S as Cache kiểm tra token
    participant K as Keycloak
    C->>A: Bearer access token
    A->>S: Có kết quả còn được dùng theo policy?
    alt Cache miss hoặc cần kiểm tra mới
        A->>K: Introspection có xác thực client
        K-->>A: active và metadata được phép trả
        A->>S: Lưu kết quả theo TTL/policy
    else Có kết quả cache hợp lệ
        S-->>A: Kết quả đã lưu
    end
    A->>A: Kiểm tra audience/scope và quyền nghiệp vụ
    A-->>C: Chấp nhận hoặc từ chối
```

Nếu cache còn lưu `active=true`, API có thể chưa nhìn thấy trạng thái mới. RFC 7662 nêu rõ đánh đổi giữa độ mới và tải truy vấn; kết quả có `exp` không được cache quá thời điểm hết hạn đó. [Token introspection và caching](https://www.rfc-editor.org/rfc/rfc7662.html)

Cần hỏi API thực sự có gọi introspection hay chỉ có khả năng gọi trong cấu hình. Một số hệ thống chỉ introspect khi thiếu claim hoặc theo một đường request riêng; không suy toàn bộ API đang được kiểm tra online.

### 3.3. Phiên ứng dụng có thể thay thế token ở chặng sau

Gateway có thể nhận token một lần rồi tạo phiên cục bộ hoặc truyền danh tính qua header nội bộ. Backend lúc đó có thể không nhìn lại token gốc. Token bị chặn ở một chặng chưa chứng minh phiên được tạo từ nó đã bị kết thúc.

Vì vậy, phải theo dấu từ request ngoài tới quyết định cuối cùng: bên nào xác minh, bên nào cache, bên nào tạo session và bên nào thực thi quyền.

## 4. Ba câu hỏi độc lập

Một đánh giá đầy đủ cần trả lời:

1. **Trạng thái tại Keycloak:** token/phiên/grant đích đã được xử lý theo thao tác thu hồi chưa?
2. **Khả năng phát hành tiếp:** client còn đổi refresh/offline token hoặc xác thực lại để nhận token mới được không?
3. **Khả năng truy cập bằng token cũ:** API cụ thể còn chấp nhận cùng token đã phát hành trước đó không?

Kết quả có thể là:

```text
Phiên đã kết thúc
Refresh không còn thành công
Access token cũ vẫn được API kiểm tra JWT cục bộ chấp nhận tới exp
```

Ba dòng trên không tự mâu thuẫn. Vấn đề là hành vi đó có đáp ứng cam kết thu hồi của hệ thống hay không.

Ngược lại, một API từ chối token cũ nhưng client vẫn lấy token mới bằng credentials bị lộ chưa đạt mục tiêu ngăn chủ thể tiếp tục truy cập. Ứng phó cần xử lý cả nguồn phát hành và nơi sử dụng.

## 5. Chuẩn bị thí nghiệm đúng phạm vi

### 5.1. Chốt yêu cầu thu hồi

| Yêu cầu mẫu | Ý nghĩa cần kiểm chứng |
| --- | --- |
| Token cũ được dùng tới khi hết hạn | API từ chối sau hạn và clock leeway đã cho phép |
| Chặn trong một khoảng thời gian mục tiêu | Đo toàn bộ đường phân phối/cache và các replica |
| Chặn ngay đối với thao tác nhạy cảm | Cần cơ chế kiểm tra phù hợp tại điểm hành động, không chỉ TTL |
| Chỉ chặn một token | Token hoặc phiên khác ngoài phạm vi vẫn đúng theo hợp đồng |
| Chặn mọi truy cập của user | Xét nhiều client, phiên, offline access và khả năng phát hành mới |
| Chặn client bị lộ secret | Xét credentials, service account và token đã phát hành |

Không dùng con số mặc định của Keycloak làm yêu cầu nghiệp vụ. Mục tiêu phải phản ánh độ nhạy của API và cơ chế thực thi đã chọn.

### 5.2. Tạo bộ đối chứng

Trong môi trường thử nghiệm hoặc phạm vi sự cố đã được cho phép, chuẩn bị:

| Tham chiếu | Mục đích |
| --- | --- |
| `AT-old` | Access token hợp lệ sẽ bị tác động bởi thao tác đang thử |
| `RT-old` | Refresh token cùng nhánh nếu cần kiểm tra khả năng tiếp tục phát hành |
| `AT-control` | Token của một chủ thể/phiên ngoài phạm vi thu hồi đã định |
| `AT-new` | Token mới sau thao tác nếu chính sách cho phép cấp lại |
| Request không có token | Kiểm tra route thực sự được bảo vệ |
| Request bằng token không phù hợp | Kiểm tra API không vô tình chấp nhận mọi request |

Không lưu chuỗi token vào bảng báo cáo. Giữ token ở nơi thử nghiệm được bảo vệ; dùng tham chiếu nội bộ để liên kết kết quả.

Mỗi lần thử một thao tác thu hồi cần điều kiện ban đầu riêng. Không logout, disable user, xóa consent và đổi secret cùng lúc rồi kết luận thao tác nào đã làm API từ chối.

### 5.3. Chọn request chỉ đọc nhưng có bảo vệ thật

Ví dụ một endpoint thử nghiệm trả ngữ cảnh danh tính tối thiểu:

```http
GET /test/whoami HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <AT_OLD>
Cache-Control: no-cache
```

Đây là request minh họa, không phải endpoint mặc định của Keycloak. Endpoint thử nghiệm phải nằm trong cơ chế bảo vệ tương ứng với API cần đánh giá, không tự trả thành công cho mọi request.

Kiểm tra response có thực sự đến từ backend và danh tính có đúng không. Header `Cache-Control` của request không thay thế cấu hình cache an toàn ở proxy/server; không để response cache tạo ra kết quả giả rằng token vẫn được API chấp nhận.

Không dùng thao tác ghi dữ liệu hoặc giao dịch tài chính chỉ để kiểm tra một token còn sống hay không nếu có cách đọc được bảo vệ tương đương.

## 6. Xác nhận baseline trước thu hồi

Trước thời điểm thu hồi, chứng minh:

- `AT-old` gọi được đúng endpoint và đúng danh tính.
- Request không có token hoặc token không hợp lệ bị từ chối tại lớp mong đợi.
- `AT-control` có kết quả phù hợp baseline.
- Thời hạn token còn đủ để quan sát tác động thu hồi trước `exp` nếu đó là mục tiêu.
- Nếu dùng introspection để đối chiếu, cùng token và cùng introspection client trả trạng thái hợp lệ trước thao tác.
- Đường request, instance và chế độ xác minh đã được nhận diện.

Nếu token vốn không gọi API được trước thu hồi, việc nó bị từ chối sau thu hồi không chứng minh cơ chế hoạt động.

Nếu introspection vốn trả `active=false` trước thu hồi, không dùng nó làm bằng chứng rằng thao tác sau đó đã làm token inactive. Cần xử lý client authorization, audience hoặc endpoint sai trước.

Đồng bộ thời gian và ghi timestamp có timezone. `iat` và `exp` của JWT thường là NumericDate; không nhầm giây với mili giây khi tính khoảng thời gian còn lại.

## 7. Thực hiện thu hồi và ghi mốc thời gian

### 7.1. Đọc đúng kết quả revocation endpoint

Keycloak cung cấp token revocation endpoint theo realm và hỗ trợ access/refresh token theo tài liệu. [Các endpoint revoke và introspect của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

Khung request minh họa cho client có phương thức xác thực phù hợp:

```http
POST /realms/workforce/protocol/openid-connect/revoke HTTP/1.1
Host: sso.example.com
Authorization: Basic <CLIENT_CREDENTIALS_ENCODED>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_FORM_ENCODED>&token_type_hint=refresh_token
```

Các placeholder phải được thư viện thay và encode đúng. Client phải được xác thực/nhận diện theo mô hình đã đăng ký và token phải thuộc phạm vi nó được phép thu hồi. Không gửi token trong query string hoặc log toàn bộ body.

Theo RFC 7009, HTTP `200` được dùng cả khi token được thu hồi thành công lẫn khi token được gửi vốn không hợp lệ. Vì vậy, `200` không tự chứng minh đã chọn đúng token, đúng realm và đúng đối tượng cần xử lý. Cần baseline và phép kiểm tra sau thao tác. [Revocation response, RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html)

Với lỗi hoặc timeout, không ghi “đã thu hồi” chỉ vì đã gửi request. Phân biệt request chưa tới server, phản hồi lỗi và trường hợp không biết kết quả sau khi gửi.

### 7.2. Timeline quan sát

```text
T_base: chứng minh AT-old đang được API chấp nhận
T_req: gửi thao tác thu hồi
T_ack: nhận phản hồi xác nhận thao tác
T_last_accept: lần cuối quan sát API chấp nhận AT-old
T_first_reject: lần đầu quan sát API từ chối AT-old
T_exp: thời điểm exp của token
T_verify: xác minh kết quả trên phạm vi replica/route đã chọn
```

Đừng lấy `T_req` hoặc `T_ack` làm bằng chứng API đã dừng chấp nhận. Đó là mốc của control plane; `T_first_reject` là mốc quan sát trên data plane.

Một lần lấy mẫu chỉ cho biết hành vi tại thời điểm đó. Nếu lần cuối chấp nhận ở 10:00:20 và lần đầu từ chối ở 10:00:25, thời điểm chuyển trạng thái nằm trong khoảng quan sát đó, chưa biết chính xác từng mili giây.

### 7.3. Gửi lại cùng token, không để SDK tự thay

Nhiều HTTP client hoặc thư viện ứng dụng tự refresh khi token cũ hết hạn hoặc bị từ chối. Nếu request sau thu hồi tự dùng token mới, kết quả thành công không chứng minh `AT-old` còn hợp lệ.

Trong thí nghiệm, cố định tham chiếu token đang thử và theo dõi metadata phù hợp. Không in token vào log để so sánh. Đảm bảo không có cookie ứng dụng hoặc cơ chế xác thực dự phòng khiến request được chấp nhận mà không dựa vào Bearer token đang đánh giá.

## 8. Dùng introspection làm phép đối chiếu

### 8.1. Cấu trúc yêu cầu

```http
POST /realms/workforce/protocol/openid-connect/token/introspect HTTP/1.1
Host: sso.example.com
Authorization: Basic <RESOURCE_SERVER_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<AT_OLD_FORM_ENCODED>&token_type_hint=access_token
```

Phản hồi tối giản có thể là:

```json
{
  "active": false
}
```

Hoặc một phản hồi active với metadata được phép cung cấp. HTTP `200` ở introspection có nghĩa request được xử lý theo giao thức; phải đọc boolean `active`. Không coi `active` là chuỗi và không dùng phép kiểm tra truthy khiến chuỗi `"false"` bị hiểu thành true.

### 8.2. Client introspection và audience

Endpoint introspection của Keycloak dành cho confidential client theo tài liệu. Chính sách phiên bản còn có thể kiểm tra audience hoặc giới hạn client nào được xem trạng thái token. Refresh/offline token có quan hệ với client phát hành riêng; không suy một service account quản trị bất kỳ được introspect mọi token. [Introspection và audience validation](https://www.keycloak.org/docs/latest/server_admin/index.html#_audience)

Cần xác minh cùng cấu hình đã trả `active=true` cho `AT-old` trước thao tác. Một `active=false` do client không được phép hoặc token không thuộc phạm vi nhìn thấy không chứng minh token đã bị thu hồi toàn cục.

Không tắt audience validation chỉ để có một kết quả thuận tiện cho thí nghiệm. Chọn đúng client được phép kiểm tra resource và đối chiếu chính sách phiên bản.

### 8.3. `active=true` không tự cho phép mọi hành động

Ngay cả token active, API vẫn cần kiểm tra audience, scope, tenant và quyền đối với đối tượng cụ thể. Introspection không biến một token dành cho API A thành credentials hợp lệ ở API B.

Ngược lại, một request trả `403` vì thiếu quyền nghiệp vụ có thể đã chấp nhận danh tính token ở bước xác thực. Không dùng một `403` bất kỳ để kết luận token bị thu hồi.

## 9. Diễn giải các tổ hợp kết quả

Giả sử đã có baseline hợp lệ và đã loại trừ nhầm introspection client:

| Trạng thái đối chiếu | API với cùng token cũ | Hướng diễn giải |
| --- | --- | --- |
| Introspection inactive | API vẫn cho truy cập | API có thể xác minh cục bộ, giữ cache active, dùng phiên cục bộ hoặc có lỗi thực thi |
| Introspection inactive | API từ chối vì token không hợp lệ | Phù hợp với đường kiểm tra trạng thái mới; cần đo độ trễ/phạm vi |
| Introspection active | API vẫn cho truy cập | Có thể chưa thu hồi đúng phạm vi hoặc thao tác không làm token inactive theo thiết kế |
| Introspection active | API từ chối | Có thể do audience/scope, quyền dữ liệu, chính sách riêng hoặc lỗi khác |
| Refresh bị từ chối | API vẫn cho truy cập | Có thể đã ngăn phát hành tiếp nhưng access token cũ vẫn còn hiệu lực cục bộ |
| API lúc cho lúc chặn | Cùng token, cùng route logic | Kiểm tra khác biệt replica, cache, route hoặc cơ chế xác thực |

Bảng là hướng điều tra, không phải kết luận chỉ từ một cặp response. Cần log quyết định, timestamp, node và chế độ xác minh để xác nhận.

Bearer token không hợp lệ thường được xử lý bằng `401` và challenge phù hợp; thiếu scope thường liên quan `403`. Mã lỗi và cách ứng dụng biểu diễn vẫn cần được đối chiếu với hợp đồng của nó. [Bearer token error handling, RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html)

## 10. Đo cửa sổ còn chấp nhận token

### 10.1. Với xác minh JWT hoàn toàn cục bộ

Nếu API kiểm tra thời hạn đúng ở mỗi request và không có trạng thái thu hồi, cửa sổ chấp nhận còn lại chủ yếu phụ thuộc:

```text
thời gian còn lại tới exp
+ leeway được cấu hình
+ sai lệch đồng hồ thực tế trong giới hạn quan sát
```

Đây là cách ước lượng cho đường xác minh token đó, không phải bảo đảm cho toàn bộ ứng dụng. Nếu token đã tạo một phiên cục bộ sống lâu hơn mà không kiểm tra lại, hành vi của phiên có thể vượt khỏi khoảng này.

Thay Access Token Lifespan trong Keycloak chỉ ảnh hưởng token cấp theo cấu hình mới; token đã phát hành vẫn có `exp` cũ. Không báo cửa sổ đã giảm chỉ vì vừa sửa TTL.

### 10.2. Với introspection hoặc kho trạng thái

Các yếu tố cần đo gồm:

- Thời gian trạng thái mới có hiệu lực tại nguồn xác minh.
- TTL cache active ở gateway, API hoặc thư viện.
- Thời gian phân phối invalidation/event nếu có.
- Sai lệch giữa replica hoặc vùng triển khai.
- Request đang xử lý tại thời điểm trạng thái thay đổi.

Không cộng máy móc mọi TTL để tạo một “thời gian chắc chắn”. Có đường chạy song song, có cache lồng nhau và có nhánh không sử dụng một cache nào đó. Đo timeline ở từng chặng và lấy phạm vi quan sát thực tế.

### 10.3. Phạm vi replica và độ chắc chắn

Một request bị chặn không chứng minh mọi replica đã cập nhật. Theo dõi instance ID bằng log nội bộ hoặc cơ chế quan sát được kiểm soát, rồi lấy mẫu trên đường cân bằng tải thực tế.

Có thể ghi:

```text
Replica A: từ chối trước mốc quan sát X
Replica B: còn chấp nhận tại mốc Y, từ chối tại mốc Z
Chưa kiểm chứng replica C do không có mẫu tương ứng
```

Không thay thế giới hạn cần bảo đảm bằng một giá trị trung bình hoặc p95. Nếu yêu cầu mọi request phải bị chặn sau một mốc, một replica còn stale vẫn là khoảng trống dù hầu hết request đã bị từ chối.

### 10.4. Request đã được nhận trước thu hồi

Một request được xác thực trước khi thu hồi có thể hoàn tất sau thời điểm thu hồi. Cần phân biệt với request mới bắt đầu sau đó.

Nếu thao tác nhạy cảm cần bị chặn cả ở thời điểm cam kết thay đổi dữ liệu, kiến trúc có thể cần kiểm tra lại tại điểm nghiệp vụ phù hợp. Cơ chế xác thực ở đầu request không tự bảo đảm mọi tác vụ dài sẽ bị hủy khi trạng thái đổi giữa chừng.

## 11. Những nguyên nhân làm đánh giá sai

| Sai sót | Vì sao dẫn tới kết luận sai? |
| --- | --- |
| SDK tự refresh token | Request thành công có thể dùng token mới |
| Gửi cả cookie và Bearer token | Server có thể dùng phiên cookie thay token đang thử |
| Response do cache trả | Backend không thực sự quyết định lại quyền truy cập |
| Endpoint vốn công khai | Token sai vẫn nhận thành công |
| Chỉ thử route không đủ scope | `403` có thể là thiếu quyền, chưa phải thu hồi |
| Introspection client sai quyền/audience | `active=false` không phản ánh tác động của thao tác đang thử |
| Token tự hết hạn trong lúc thử | Từ chối có thể do `exp`, không do thu hồi |
| Nhầm giây và mili giây | Sai ước lượng thời hạn |
| Thay nhiều chính sách cùng lúc | Không biết biện pháp nào tạo kết quả |
| Chỉ thử một node | Bỏ sót cache/config lệch |
| Xóa cache trước khi đo baseline | Không quan sát được hành vi bình thường cần đánh giá |
| Dùng ID token để gọi API | Đang thử sai loại token |

Không sửa `exp` trong payload để tạo “token thử hết hạn” rồi bỏ kiểm tra chữ ký. Hãy cấp token thử với thời hạn phù hợp hoặc chờ tới mốc trong một bài test có kiểm soát. Việc bỏ kiểm tra chữ ký làm thay đổi hoàn toàn đối tượng đang đánh giá.

## 12. Biện pháp giảm cửa sổ rủi ro

### 12.1. Access token ngắn hạn

Ưu điểm là giới hạn thời gian một token tự chứa còn có thể được chấp nhận mà không cần kiểm tra trạng thái mỗi request. Đổi lại, tăng tần suất làm mới và phụ thuộc khả năng giữ an toàn refresh token.

Biện pháp này không thay thế thu hồi credentials hoặc phiên khi attacker còn khả năng lấy token mới. Cần kiểm tra cả nguồn phát hành và API.

### 12.2. Introspection với cache có giới hạn

Phù hợp khi API cần trạng thái hiện hành hơn. Xác định TTL active, hành vi cache miss, timeout và lỗi nguồn. Với thao tác nhạy cảm, không coi việc introspection lỗi là bằng chứng token active.

Quyết định khi nguồn trạng thái không khả dụng phải được thiết kế theo rủi ro và khả năng vận hành. Một fallback chấp nhận JWT vô điều kiện có thể làm mất chính cam kết thu hồi nhanh mà hệ thống đang dựa vào.

### 12.3. Danh sách chặn hoặc mốc thu hồi ở resource server

Một hệ thống có thể bổ sung kho chặn token/phiên hoặc mốc thu hồi theo user/client. Khi thiết kế, cần xét:

- Định danh token hoặc phiên phải lấy từ dữ liệu đã được xác minh.
- Khóa lookup cần phân biệt issuer và ngữ cảnh; không giả định một giá trị `jti` hay `sid` đủ duy nhất toàn hệ thống.
- Mục chặn phải được lưu đủ tới khi mọi token liên quan không còn được chấp nhận theo thời hạn/leeway.
- Thời điểm phát hành có độ phân giải và race condition cần kiểm thử nếu dùng cutoff.
- Mọi replica phải nhận/truy vấn trạng thái phù hợp.
- Cache của chính kho chặn cũng tạo ra một cửa sổ cần đo.

Đây là cơ chế bổ sung do kiến trúc thiết kế, không phải một toggle Keycloak tự được mọi API hiểu. Dùng thư viện và giao thức được duy trì, không tự thay thế bộ xác minh JWT bằng một phép tìm kiếm danh sách đơn giản.

### 12.4. Kết thúc phiên ứng dụng

Nếu ứng dụng đã tạo phiên từ token, cần back-channel logout hoặc cơ chế vô hiệu hóa phiên phù hợp mô hình. Kiểm tra kho phiên thực sự thay đổi và các replica chặn request mới, không chỉ kiểm tra HTTP thông báo logout được nhận.

### 12.5. Cô lập tạm thời trong sự cố

Khi token quản trị hoặc quyền nhạy cảm còn có thể được dùng và chưa kiểm chứng được thu hồi, hạn chế đường mạng/gateway hoặc vô hiệu hóa chức năng trong phạm vi ảnh hưởng có thể là biện pháp containment phù hợp.

Cần ghi tác động và điều kiện gỡ bỏ. Không xem việc chặn tạm ở ingress là bằng chứng cơ chế token revocation phía sau đã được sửa; sau cô lập vẫn phải kiểm chứng nguyên nhân.

## 13. Các trường hợp cần kiểm thử riêng

### Service account

Service account thường lấy token bằng client credentials hoặc cơ chế tương ứng. Logout một người dùng không xử lý credentials của service account. Đổi secret ngăn dùng secret cũ để xin token mới theo chính sách, nhưng API cục bộ vẫn cần cách xử lý token đã cấp.

### Offline access

Offline token có vòng đời và phạm vi khác phiên SSO online. Thu hồi phiên online không được dùng làm bằng chứng tất cả offline access đã mất. Kiểm tra đúng client và thao tác offline/consent của phiên bản đang chạy.

### Token exchange

Nếu token đã được đổi thành token khác cho một API đích, cần xác định quan hệ thu hồi thực tế. Không suy thu hồi token đầu nguồn tự động làm mọi token hạ nguồn inactive. Đưa các token/issuer/audience liên quan vào ma trận thử.

### Nhiều issuer hoặc tenant

Một cơ chế chặn theo user ID nhưng không có issuer/tenant context có thể chặn nhầm hoặc bỏ sót. Baseline và đối chứng phải bao gồm một token khác realm/tenant để kiểm tra ranh giới.

### Kết nối dài và tác vụ nền

WebSocket, stream hoặc job đã được chấp nhận có thể không chạy lại middleware token cho mỗi thông điệp/hành động. Viết tiêu chí về thời điểm kiểm tra lại và hủy tác vụ; không dùng kết quả một request HTTP ngắn để đại diện mọi loại kết nối.

## 14. Báo cáo kết quả có thể kiểm chứng

Một bản ghi thử nghiệm nên gồm:

```text
Test/Incident ID:
Phiên bản Keycloak và API/gateway:
Issuer, client và resource:
Cơ chế xác minh thực tế:
Cache và chính sách khi nguồn trạng thái lỗi:

Token reference: AT-old (không chứa chuỗi token)
Baseline trước thao tác:
Thao tác thu hồi chính xác và phạm vi:
T_req / T_ack:
T_last_accept / T_first_reject:
exp và leeway được cấu hình:
Replica/route đã lấy mẫu:
Introspection và refresh đối chiếu:
Token đối chứng:

Kết luận so với yêu cầu:
Giới hạn bằng chứng:
Biện pháp containment còn giữ:
Hành động sửa và kiểm thử lại:
```

Ví dụ kết luận rõ ràng:

> Refresh của phiên thử bị từ chối sau logout. API dùng JWT cục bộ vẫn chấp nhận access token cũ tới gần thời điểm exp và từ chối ở mẫu sau đó. Chưa có cơ chế thu hồi trạng thái tại API, nên thiết kế hiện tại không đáp ứng yêu cầu chặn trong khoảng mục tiêu ngắn hơn thời hạn token.

Không ghi “revoke thất bại” chỉ vì token cũ còn dùng được mà chưa phân biệt thao tác và nơi thực thi. Cũng không ghi “đã an toàn” chỉ vì Keycloak trả `200` hoặc một replica từ chối.

## 15. Bài thực hành

Trong môi trường thử nghiệm, dựng hai đường API có thể quan sát: một đường xác minh JWT cục bộ và một đường dùng introspection với cache được cấu hình rõ ràng. Nếu không có cả hai, ghi chính xác đường thực tế và giới hạn của bài thử.

Thực hiện:

1. Cấp token thử và chứng minh baseline của endpoint được bảo vệ.
2. Ghi metadata cần thiết và tham chiếu token mà không log credentials.
3. Chọn một thao tác, chẳng hạn logout phiên hoặc revocation, với phạm vi đã xác định.
4. Giữ nguyên `AT-old`, lấy mẫu request sau thao tác và xác nhận client không tự refresh.
5. Đối chiếu introspection, khả năng refresh và token đối chứng.
6. Đo khoảng chuyển từ chấp nhận sang từ chối trên các replica quan sát được.
7. Thay một yếu tố như TTL cache trong môi trường thử rồi lặp lại bằng bộ token/giao dịch mới.
8. Viết kết luận so với yêu cầu nghiệp vụ và nêu phần chưa kiểm chứng.

Bài thực hành đạt yêu cầu khi người học giải thích được tại sao API chấp nhận hoặc từ chối token cũ, sự khác nhau giữa trạng thái Keycloak và quyết định API, cùng cửa sổ rủi ro đã đo. Đây là bằng chứng cần có trước khi dựa vào “thu hồi token” như một biện pháp containment trong sự cố thực tế.
