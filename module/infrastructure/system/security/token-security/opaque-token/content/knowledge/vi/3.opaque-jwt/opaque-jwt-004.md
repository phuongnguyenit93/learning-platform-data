# Khác nhau về khả năng thu hồi giữa opaque token và JWT

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **hết hạn tự nhiên**, **thu hồi trước hạn** và **đăng xuất**; giải thích vì sao đây là ba sự kiện khác nhau.
- Nêu rõ cơ chế khiến **opaque access token** có thể phản ánh trạng thái thu hồi qua **OAuth 2.0 Token Introspection**.
- Giải thích vì sao **JWT access token** được Resource Server xác minh cục bộ thường tiếp tục được chấp nhận đến khi hết hạn, dù Authorization Server đã ghi nhận thu hồi.
- So sánh các chiến lược thu hồi JWT: token ngắn hạn, thu hồi refresh token, denylist, kiểm tra phiên/phiên bản quyền, introspection và đẩy sự kiện.
- Ước lượng **cửa sổ token vẫn được chấp nhận sau khi thu hồi**, kể cả khi có cache, độ trễ đồng bộ và sự cố của hệ thống.
- Chọn thiết kế phù hợp với mục tiêu bảo mật, hiệu năng và khả năng chịu lỗi của Resource Server.

## 1. Thu hồi token thực sự có nghĩa gì?

Trong OAuth 2.0, **access token** là bằng chứng ủy quyền mà Client trình cho **Resource Server (RS)** để gọi API. **Authorization Server (AS)** phát hành và quản lý vòng đời token. Với hệ thống dùng **opaque access token**, RS thường hỏi AS qua **introspection** để biết token còn hoạt động hay không. Với **JWT access token có chữ ký**, RS có thể kiểm tra một số điều kiện ngay tại chỗ.

Để so sánh khả năng thu hồi, cần phân biệt ba hành động:

| Khái niệm | Diễn giải | Ví dụ |
|---|---|---|
| **Hết hạn (expiration)** | Token không được dùng sau thời điểm hết hạn hoặc thời gian sống mà AS quy định. | Token cấp lúc 10:00, hết hạn lúc 10:10. |
| **Thu hồi (revocation)** | Hệ thống hủy hiệu lực của token trước thời điểm hết hạn dự kiến. | Người dùng phát hiện mất thiết bị và vô hiệu hóa phiên lúc 10:03. |
| **Đăng xuất (logout)** | Kết thúc phiên sử dụng ở một hoặc nhiều thành phần; có thể bao gồm xóa token trên Client, thu hồi ở AS và xóa session. | Client xóa token khỏi bộ nhớ khi người dùng nhấn Đăng xuất. |

**Xóa token khỏi trình duyệt hoặc điện thoại không đồng nghĩa đã thu hồi token trên máy chủ.** Nếu token từng bị đánh cắp, kẻ tấn công vẫn có thể dùng bản sao cho tới khi một Resource Server thực sự từ chối nó. Đăng xuất và thu hồi cần được thiết kế cùng nhau tùy yêu cầu sản phẩm.

Một nguyên tắc then chốt:

> **Thu hồi thành công ở Authorization Server chỉ có tác dụng với request nếu Resource Server nhận biết và thực thi trạng thái thu hồi đó.**

Điểm khác biệt quan trọng giữa opaque token và JWT vì thế nằm ở **kiến trúc kiểm tra trạng thái**, không nằm riêng ở hình thức chuỗi token. Một JWT cũng có thể được AS thu hồi; một opaque token cũng có thể tiếp tục được RS chấp nhận do cache hoặc đồng bộ chậm.

## 2. Hai mô hình xác minh tạo ra hành vi thu hồi khác nhau

### 2.1. Opaque access token: xác minh qua trạng thái phía máy chủ

Opaque access token thường là một chuỗi không có nội dung mà RS được phép tự diễn giải, ví dụ:

~~~text
opq_9fV5Q2hT7xR0mL3nA8
~~~

AS có thể lưu một bản ghi liên kết token với trạng thái, chủ thể, Client, scope, audience, thời hạn và phiên cấp quyền. Khi token bị thu hồi, AS cập nhật trạng thái đó. Nếu RS **gọi introspection cho mỗi request** và AS đã ghi nhận thu hồi, RS có thể nhận phản hồi **active: false** ngay ở lần xác minh tiếp theo.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Gọi API với opaque access token
    RS->>AS: Introspection token
    AS-->>RS: active: true
    RS-->>C: Trả kết quả nếu đủ quyền
    Note over AS: Token bị thu hồi
    C->>RS: Gọi API với cùng token
    RS->>AS: Introspection token
    AS-->>RS: active: false
    RS-->>C: 401 - token không hợp lệ
~~~

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), phản hồi introspection bắt buộc có trường **active**. Các thông tin như **scope**, **aud**, **exp**, **sub** là tùy chọn và chịu sự kiểm soát tiết lộ của AS. Ví dụ về trạng thái sau thu hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

**HTTP 200 của introspection không đồng nghĩa token hợp lệ**: đó là mã trạng thái cho biết endpoint đã xử lý truy vấn; RS phải đọc **active**. Khi **active: false**, RS không được tự suy luận token bị thu hồi, hết hạn hay không tồn tại, vì AS có thể cố ý không tiết lộ nguyên nhân.

Cơ chế này thuận lợi cho thu hồi vì AS là nơi kiểm soát trạng thái. Tuy nhiên, để thu hồi phản ánh nhanh tại RS, cần đồng thời đáp ứng: AS cập nhật/đồng bộ trạng thái kịp thời, RS thực sự tra cứu lại, cache không giữ kết quả cũ quá lâu và RS từ chối token khi không xác minh được.

### 2.2. JWT access token: xác minh cục bộ qua chữ ký và claim

JWT có chữ ký (thường là JWS) chứa các claim có thể đọc được, chẳng hạn:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893452400,
  "exp": 1893453000,
  "jti": "tok-724"
}
~~~

Đây chỉ là **payload minh họa**, chưa phải JWT hoàn chỉnh hoặc token có chữ ký hợp lệ. Một RS dùng xác minh cục bộ thường kiểm tra chữ ký bằng khóa công khai được tin cậy, thuật toán cho phép, **iss**, **aud**, **exp**, **nbf** nếu có và các quyền/claim cần thiết.

Nếu AS đánh dấu **jti = tok-724** là đã bị thu hồi sau khi phát hành, RS chỉ biết sự kiện đó khi **có thêm đường truyền trạng thái thu hồi**. Chữ ký JWT vẫn hợp lệ, **exp** vẫn chưa tới và nội dung đã ký không tự thay đổi. Bởi vậy, một RS chỉ kiểm tra JWT cục bộ có thể tiếp tục chấp nhận JWT cho đến khi nó hết hạn.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Gọi API bằng JWT
    RS->>RS: Xác minh chữ ký, iss, aud, exp và quyền
    RS-->>C: Trả kết quả nếu đủ quyền
    Note over AS: AS thu hồi JWT hoặc phiên liên quan
    C->>RS: Gọi lại API bằng cùng JWT
    RS->>RS: Vẫn chỉ xác minh chữ ký và claim cục bộ
    RS-->>C: Có thể tiếp tục chấp nhận trước exp
    Note over RS: Không biết sự kiện thu hồi nếu thiếu kiểm tra trạng thái
~~~

JWT **không phải token “không thể thu hồi”**. Nó có thể bị từ chối trước hạn nếu RS tra cứu denylist, kiểm tra phiên, dùng introspection hoặc nhận sự kiện thu hồi đáng tin cậy. Khi thêm kiểm tra trạng thái, thiết kế JWT không còn hoàn toàn độc lập với hệ thống quản lý trạng thái nữa.

## 3. Bảng so sánh khả năng thu hồi

| Tiêu chí | Opaque token + introspection | JWT + xác minh cục bộ thuần túy |
|---|---|---|
| Ai biết trạng thái thu hồi? | AS hoặc kho trạng thái tin cậy của hệ thống. | AS có thể biết, nhưng RS không tự biết nếu không có kênh bổ sung. |
| RS nhận biết thu hồi bằng cách nào? | Hỏi AS khi introspect lại; kết quả thường là **active: false**. | Không nhận biết qua kiểm tra chữ ký/claim; cần bổ sung kiểm tra trạng thái hoặc chờ hết hạn. |
| Thu hồi trước hạn | Thường dễ hiện thực với trạng thái tập trung. | Cần giải pháp như denylist, session version, introspection hoặc TTL ngắn. |
| Độ trễ phản ánh thu hồi | Phụ thuộc đồng bộ AS, kết quả introspection và cache RS. | Nếu không kiểm tra trạng thái: phụ thuộc thời gian còn lại đến **exp**. |
| Chi phí xác minh | Có thể thêm mạng/IO và tải cho AS; cache giảm chi phí nhưng tăng cửa sổ chấp nhận sau thu hồi. | Kiểm tra chữ ký cục bộ; ít lệ thuộc AS khi request chạy. |
| Khi AS/introspection lỗi | RS cần chính sách xử lý lỗi an toàn; có thể phải từ chối tạm thời. | RS có thể tiếp tục xác minh token còn hạn nếu đã có khóa và cấu hình tin cậy. |
| Kiểm tra scope, audience | RS cần kiểm tra sau introspection hoặc theo ràng buộc tin cậy. | RS cần kiểm tra từ claim đáng tin cậy cùng các chính sách khác. |

Bảng so sánh **hai cách triển khai phổ biến**, không khẳng định mọi opaque token luôn introspect hay mọi JWT luôn xác minh cục bộ. Một **JWT cũng có thể được introspect**, và một hệ thống opaque có thể dùng bộ đệm trạng thái tại gateway hoặc RS. Quyết định cuối cùng là cách các bên đồng bộ và thực thi quyền sử dụng token.

## 4. Cửa sổ chấp nhận sau thu hồi: yếu tố quyết định mức độ an toàn

Gọi **cửa sổ chấp nhận sau thu hồi** là khoảng thời gian sau khi có quyết định thu hồi mà RS vẫn có thể chấp nhận token, nếu request khác được gửi đến.

Giả sử lúc **10:00:00** AS cấp token có thời hạn **10 phút**. Đến **10:02:00**, người dùng yêu cầu thu hồi vì mất thiết bị.

### Trường hợp A — Opaque token, không cache introspection

Nếu trạng thái thu hồi đã sẵn sàng tại AS ngay lúc 10:02:00 và RS gọi introspection trên request kế tiếp, request đó nhận **active: false**. Khoảng trễ có thể rất nhỏ, nhưng vẫn chịu thời gian xử lý, truyền thông và nhân bản dữ liệu giữa các nút AS.

### Trường hợp B — Opaque token, RS cache **active: true** 60 giây

Giả sử RS vừa cache kết quả hợp lệ lúc **10:01:50**. Sau khi AS thu hồi lúc **10:02:00**, RS có thể dùng kết quả cũ tới **10:02:50**. Đây là **50 giây** mà token đã thu hồi vẫn có thể được chấp nhận ở RS đó, nếu các kiểm tra khác đều đạt. Một request sau khi cache hết hạn cần lấy trạng thái mới và sẽ bị từ chối khi AS đã cập nhật.

### Trường hợp C — JWT, chỉ kiểm tra chữ ký/claim cục bộ

Token có **exp = 10:10:00**. Sau khi thu hồi lúc 10:02:00, RS chưa biết sự kiện thu hồi, nên JWT có thể được chấp nhận đến **10:10:00**, tức **8 phút** nữa nếu không có điều kiện từ chối nào khác và bỏ qua sai số đồng hồ cho phép.

~~~mermaid
gantt
    title Minh họa thời gian còn có thể chấp nhận token sau thu hồi
    dateFormat HH:mm:ss
    axisFormat %H:%M:%S
    section Sự kiện
    Thu hồi token                    :milestone, m1, 10:02:00, 0s
    section Opaque + cache 60 giây
    Cache cũ có thể còn được dùng    :crit, o1, 10:02:00, 50s
    section JWT kiểm tra cục bộ
    JWT chưa hết hạn                 :crit, j1, 10:02:00, 480s
~~~

*Sơ đồ chỉ minh họa một tình huống. Thời điểm cập nhật cache, truyền sự kiện, đồng hồ và kiến trúc của từng hệ thống có thể làm kết quả khác đi.*

### Công thức ước lượng rủi ro

Với một thiết kế đơn giản, có thể hình dung:

~~~text
R  = thời gian còn lại tới lúc access token hết hạn ở thời điểm thu hồi
P  = độ trễ tối đa để trạng thái thu hồi trở nên nhìn thấy tại AS/nguồn kiểm tra
C  = TTL tối đa của kết quả introspection active:true được RS lưu

JWT chỉ tự xác minh cục bộ:
    cửa_sổ_tối_đa ≈ R

Opaque + AS kiểm tra trạng thái + RS cache theo TTL:
    cửa_sổ_tối_đa ≤ min(R, P + C)
~~~

Biểu thức thứ hai là **ước lượng bảo thủ**, chỉ có ý nghĩa khi mọi RS luôn kiểm tra lại khi cache hết hạn, các giới hạn P/C thực sự được bảo đảm và RS không tự chấp nhận kết quả cũ sau thời hạn. Nếu có nhiều tầng cache, gateway, sự kiện bất đồng bộ, gia hạn cache hoặc độ lệch đồng hồ, phải xét các giới hạn đó trong mô hình thực tế. Với JWT, sai số đồng hồ cho phép khi kiểm tra **exp** cũng có thể kéo dài cửa sổ một khoảng nhỏ.

**Một thiết kế có introspection nhưng cache hàng giờ có thể thu hồi chậm hơn một JWT sống vài phút.** Vì vậy nên so sánh **thời gian chấp nhận thực tế**, thay vì chỉ so sánh tên định dạng token.

## 5. OAuth 2.0 Token Revocation có thể làm gì?

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) định nghĩa **Token Revocation Endpoint**, cho phép một Client thông báo với AS rằng token không còn được sử dụng. Ví dụ mang tính minh họa:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client-hop-le>
Content-Type: application/x-www-form-urlencoded

token=TOKEN_CAN_THU_HOI&token_type_hint=access_token
~~~

AS xác thực Client khi áp dụng và thực hiện thu hồi phù hợp với chính sách. Tham số **token_type_hint** là gợi ý tra cứu, không phải bằng chứng token hợp lệ. Theo RFC 7009, phản hồi thành công thường là **HTTP 200** kể cả khi token đưa vào không hợp lệ; vì vậy Client không được xem mã 200 là bằng chứng rằng token trước đó còn hiệu lực hay đã được toàn bộ RS ngừng chấp nhận ngay lập tức.

Các điểm cần phân biệt:

1. **Thu hồi refresh token** ngăn việc sử dụng refresh token đó để lấy access token mới. Nó **không đương nhiên vô hiệu hóa mọi access token đã cấp trước đó**; hành vi liên quan phụ thuộc AS và quan hệ giữa các token.
2. **Thu hồi access token** nhằm dừng sử dụng token hiện có. Hiệu lực với RS vẫn phụ thuộc cách RS kiểm tra và đồng bộ trạng thái.
3. **Xử lý thu hồi ở AS** có thể nhanh, nhưng **lan truyền trạng thái** sang các RS, node AS hoặc cache là một bài toán riêng.
4. **Đăng xuất tại Client** có thể yêu cầu xóa session, xóa local token và gọi revocation endpoint theo quy trình; đây không phải một lệnh bảo đảm xóa mọi bản sao đã bị rò rỉ.
5. Không nên giả định mọi AS đều hỗ trợ thu hồi **access token** theo cùng cách, hoặc mọi token có định dạng JWT đều tự liên kết với một bản ghi trạng thái riêng.

Việc sử dụng endpoint cũng phải theo quyền, cơ chế xác thực và chính sách của AS. Không gửi token vào URL hoặc ghi token thô vào log.

## 6. Các chiến lược thu hồi JWT trước thời điểm hết hạn

JWT tự xác minh cục bộ giúp giảm độ trễ và tránh gọi AS theo từng request. Khi nghiệp vụ yêu cầu thu hồi sớm, có thể chọn một hoặc kết hợp nhiều phương án dưới đây.

### 6.1. Access token ngắn hạn + thu hồi refresh token

AS cấp JWT access token chỉ sống vài phút. Client dùng refresh token hoặc luồng xin token thích hợp để lấy token mới. Khi phát hiện sự cố, AS thu hồi refresh token, chặn các lần cấp tiếp theo. Access token đã cấp **vẫn có thể được RS chấp nhận đến hết hạn** nếu RS chỉ xác minh cục bộ.

**Ưu điểm:** Đơn giản, RS vẫn hoạt động khi AS tạm gián đoạn với token/khóa còn hiệu lực; không bắt buộc có kho trạng thái online trên mỗi request.

**Giới hạn:** Có cửa sổ rủi ro lớn nhất tương ứng thời gian access token còn sống. TTL càng ngắn, Client phải cấp/làm mới token thường xuyên hơn; AS, lưu trữ refresh token và mạng cần chịu tải phù hợp.

**Ví dụ:** JWT sống 5 phút, token bị thu hồi sau khi phát hành 1 phút thì có thể còn được chấp nhận gần 4 phút nếu không có kiểm tra trạng thái bổ sung.

### 6.2. Denylist theo định danh token

AS hoặc dịch vụ quản lý phiên lưu các token đã thu hồi vào kho tra cứu (ví dụ Redis). RS kiểm tra định danh token trên danh sách thu hồi **trước khi cho phép request**.

Khi JWT chứa một **jti** duy nhất, jti có thể được dùng làm khóa tra cứu trong phạm vi **issuer** phù hợp. Nếu không có jti đáng tin cậy, hệ thống có thể dùng giá trị băm mật mã của token như một định danh, nhưng cần thiết kế bảo vệ dữ liệu, tránh lộ token và va chạm ngữ cảnh.

~~~text
JWT đến RS
  |
  +--> Xác minh chữ ký, issuer, audience, thời hạn, scope
  |
  +--> Tạo khóa thu hồi tin cậy (ví dụ iss + jti)
  |
  +--> Hỏi kho denylist
        |-- Có trong danh sách  --> từ chối
        |-- Không có            --> tiếp tục kiểm tra quyền nghiệp vụ
        |-- Kho lỗi             --> xử lý theo chính sách fail-closed
~~~

**Ưu điểm:** Có thể thu hồi từng token gần thời gian thực khi kho dữ liệu và đồng bộ đủ nhanh.

**Giới hạn:** Mỗi request hoặc lần cache miss phát sinh kiểm tra trạng thái; độ trễ, tính sẵn sàng và cache lại trở thành vấn đề. Kho denylist phải bao phủ **mọi RS liên quan**, có quy tắc TTL không xóa bản ghi quá sớm và đảm bảo định danh không bị tái sử dụng. Cách này giảm ưu thế tự xác minh hoàn toàn của JWT.

### 6.3. Kiểm tra phiên hoặc phiên bản quyền

JWT mang **session_id**, **session_version** hoặc **authz_version** do AS tin cậy phát hành. RS xác minh JWT, sau đó so sánh với phiên/trạng thái quyền hiện hành trong kho dữ liệu được quản lý.

Ví dụ:

~~~text
JWT:   sub=user-42, session_id=sess-9, session_version=4
Store: sess-9 hiện tại là version=5 hoặc đã bị vô hiệu hóa
=> RS từ chối JWT phiên bản cũ dù chữ ký và exp hợp lệ
~~~

Có thể thu hồi toàn bộ token thuộc một phiên, người dùng hoặc phạm vi quyền tùy khóa kiểm tra được thiết kế. Nhưng khi cần tra cứu trạng thái cập nhật trên mỗi request, mô hình lại phụ thuộc kho dữ liệu online. Cache phiên cũng tạo cửa sổ hiệu lực sau khi thu hồi.

**Lưu ý:** Trường tự đặt như **session_version** là thỏa thuận giữa các hệ thống; không phải claim mặc định bắt buộc trong mọi JWT. Đổi mật khẩu hoặc giảm quyền không tự làm JWT cũ mất hiệu lực nếu RS chưa có cơ chế biết và thực thi thay đổi đó.

### 6.4. Dùng introspection cho JWT

Một JWT có thể được RS gửi tới endpoint introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). AS kiểm tra trạng thái thu hồi và trả **active** cùng metadata được phép. Khi đó, khả năng thu hồi của JWT gần với opaque token dùng introspection, tùy cache và cách AS lưu trạng thái.

**Đổi lại**, RS không còn xác minh hoàn toàn ngoại tuyến; phải tính chi phí introspection, chính sách lỗi, độ trễ và ranh giới tin cậy. Tên gọi JWT không đảm bảo tốc độ thu hồi trong mọi kiến trúc.

### 6.5. Đẩy sự kiện thu hồi đến RS hoặc API gateway

AS phát sự kiện khi token/phiên bị thu hồi; gateway và RS cập nhật tập trạng thái chặn tại chỗ. Request bình thường có thể kiểm tra bộ nhớ nội bộ và tránh gọi AS mỗi lần.

**Ưu điểm:** Có thể có độ trễ thấp và giảm tải tra cứu tập trung.

**Giới hạn:** Cần cơ chế xử lý mất sự kiện, gửi lại, thay đổi thứ tự, khởi động lại nút, đồng bộ vùng, và thời điểm một nút được coi là đã cập nhật đầy đủ. Nếu sự kiện bị lỡ, RS vẫn có thể chấp nhận token đã thu hồi. Thiết kế cần snapshot/reconciliation đáng tin cậy và chính sách từ chối khi trạng thái không đủ chắc chắn.

### 6.6. Đổi khóa ký: biện pháp diện rộng, không phải thu hồi riêng lẻ

Khi khóa ký bị lộ, AS có thể loại bỏ khóa cũ khỏi tập khóa được tin cậy hoặc thực hiện quy trình thay khóa. Nhưng việc ngừng tin một khóa có thể ảnh hưởng **rất nhiều JWT cùng ký bằng khóa đó**, gây lỗi trên diện rộng. Ngoài ra RS thường **cache JWKS**, vì vậy thay khóa ở AS cũng không có tác dụng tức thời nếu RS chưa cập nhật cấu hình khóa.

**Không dùng xoay khóa ký như cơ chế thu hồi riêng một người dùng**. Đây là biện pháp quản lý khóa hoặc ứng phó sự cố đặc biệt, có kế hoạch triển khai và phục hồi riêng.

### Tóm tắt các chiến lược JWT

| Chiến lược | Đơn vị thu hồi | Có phụ thuộc trạng thái runtime tại RS? | Rủi ro/đánh đổi |
|---|---|---|---|
| JWT sống ngắn + thu hồi refresh | Giảm thời gian còn hiệu lực của access token; chặn cấp mới | Không nhất thiết | Access token cũ vẫn có thể dùng đến hết hạn. |
| Denylist jti/token hash | Một access token cụ thể | Có, qua lookup hoặc state được đồng bộ | Tải kiểm tra, độ trễ, kho dữ liệu, mất đồng bộ. |
| Session/token version | Một phiên hoặc nhóm token | Có | Cần đọc trạng thái cập nhật và kiểm soát cache. |
| Introspection cho JWT | Token/phiên theo trạng thái AS | Có | Phụ thuộc AS, timeout, cache introspection. |
| Sự kiện thu hồi | Token/phiên theo nội dung sự kiện | Có, ở state được đẩy đến RS | Mất sự kiện hoặc đồng bộ chậm. |
| Loại bỏ khóa ký cũ | Toàn bộ token dùng khóa bị từ chối | Phụ thuộc cập nhật tập khóa tin cậy | Ảnh hưởng diện rộng; khó thu hồi chọn lọc. |

## 7. Opaque token không mặc nhiên thu hồi tức thời

### 7.1. Cache introspection

Giảm tải cho AS bằng cách cache phản hồi **active: true** là lựa chọn thường gặp. Nhưng càng giữ lâu, RS càng có thể sử dụng thông tin hiệu lực cũ. Nếu access token còn 20 giây trước khi hết hạn, cache **không được kéo dài nó thêm 60 giây**.

Một quy tắc nền:

~~~text
TTL_cho_phep = min(TTL_cache_theo_chinh_sach, max(0, exp - now))
~~~

Biểu thức giả định AS cung cấp **exp** và RS có đồng hồ tin cậy. Nếu thiếu **exp**, RS phải dựa vào chính sách cache hữu hạn đã thỏa thuận với AS và không mặc định coi token còn hiệu lực mãi mãi. Với API yêu cầu thu hồi gần như ngay lập tức, có thể không cache kết quả active hoặc dùng TTL rất ngắn.

**Cache active: false** cũng cần thận trọng: kết quả có thể do token hết hiệu lực, chưa tồn tại hoặc RS không được tiết lộ thông tin. Nếu cache âm được dùng, cần TTL có giới hạn và khóa cache phản ánh đúng ngữ cảnh.

### 7.2. Đa vùng và nhiều Resource Server

Một request có thể đi qua API gateway, các instance RS, nhiều vùng dữ liệu và AS replica. Mỗi tầng có thể có cache hoặc cơ chế truyền trạng thái khác nhau.

~~~mermaid
flowchart TD
    A["AS ghi nhận thu hồi"] --> B["AS replica / kho trạng thái"]
    B --> C["Gateway cache trạng thái"]
    B --> D["RS A: cache introspection"]
    B --> E["RS B: cache introspection"]
    C --> F["Request qua gateway"]
    D --> G["Quyết định cho phép / từ chối"]
    E --> H["Quyết định cho phép / từ chối"]
~~~

Nếu RS A vừa refresh trạng thái nhưng RS B vẫn có cache cũ, cùng một token có thể bị từ chối ở RS A nhưng tạm thời được chấp nhận ở RS B. Vì vậy khi nêu cam kết “thu hồi trong 5 giây”, phải xét **nút chậm nhất** và đường đi của request, không chỉ thời gian cập nhật bản ghi AS.

### 7.3. Introspection timeout hoặc AS tạm gián đoạn

Khi introspection không thể xác minh:

- **Không được tự coi token còn hiệu lực** chỉ vì token có hình thức đúng.
- **Fail closed** là mặc định an toàn khi không có kết quả kiểm tra tin cậy: RS từ chối xử lý request được bảo vệ, thường có thể dùng **503 Service Unavailable** cho lỗi phụ thuộc thay vì diễn giải thành token sai.
- Có thể áp dụng timeout hữu hạn, retry có giới hạn, backoff, circuit breaker và giám sát chất lượng AS.
- Nếu nghiệp vụ chọn chấp nhận dữ liệu cache đã quá hạn trong thời gian AS lỗi, đó là **ngoại lệ bảo mật** cần đánh giá cụ thể; không được gọi đây là khả năng thu hồi tức thời.

JWT tự xác minh cục bộ có thể tiếp tục phục vụ request khi AS lỗi, miễn RS vẫn có khóa và cấu hình tin cậy. Nhưng nó cũng không nhận biết một sự kiện thu hồi mới nếu không có đường cập nhật trạng thái độc lập.

## 8. Scope, audience và phân quyền thay đổi thì sao?

**Thu hồi** khác với **không đủ quyền**:

- **scope** là quyền được cấp cho token, ví dụ **orders:read**.
- **audience** xác định Resource Server hoặc tài nguyên đích, ví dụ **orders-api**.
- **phân quyền nghiệp vụ** quyết định chủ thể có được xem đơn hàng cụ thể hay không.

Một token có thể còn **active: true** nhưng bị RS từ chối vì thiếu scope, sai audience hoặc không có quyền xem tài nguyên. Nếu người dùng bị loại khỏi nhóm quản trị, JWT cũ có thể vẫn chứa scope/role từng được cấp. Với opaque token, AS có thể thay đổi metadata hoặc trả active false, nhưng điều đó cũng **phụ thuộc thiết kế và hợp đồng của AS**.

Không giả định rằng thay đổi role trong cơ sở dữ liệu sẽ tự sửa claim của JWT đã phát hành. Để phản ánh thay đổi quyền sớm, có thể cần **thu hồi token**, kiểm tra quyền ở RS theo trạng thái mới, rút ngắn TTL hoặc dùng **phiên bản quyền**. Kiểm tra trạng thái phải nhất quán trên mọi API liên quan.

Ví dụ: user-42 có JWT hợp lệ với scope **orders:read** cho audience **orders-api**, nhưng cố truy cập đơn hàng của user-99. RS vẫn phải kiểm tra quyền trên đơn hàng cụ thể và có thể từ chối mà không cần token bị thu hồi.

## 9. Luồng xử lý mẫu tại Resource Server

### 9.1. RS với opaque token

~~~text
handleOpaqueRequest(request):
    token = extractBearer(request)
    if token missing:
        return 401

    metadata = getValidCachedIntrospection(token) if cache hit else null

    if metadata is null:
        try:
            metadata = introspectWithTrustedAS(token)
            cacheForAtMostApprovedTTL(metadata)
        catch network_or_AS_failure:
            return 503  # không xác minh được: không cấp quyền

    if metadata.active != true:
        return 401

    if not audienceIsAllowed(metadata, "orders-api"):
        return 401

    if not hasScope(metadata, "orders:read"):
        return 403

    if not isOwnerOrAuthorizedUser(metadata.sub, request.orderId):
        return 403

    return processOrderRequest()
~~~

Đây là **mã giả mô tả thứ tự quyết định**, không phải triển khai production. Cache phải bảo đảm không kéo dài hiệu lực qua **exp** và đúng ngữ cảnh Resource Server; một AS có thể giới hạn thông tin introspection theo bên hỏi. Chính sách xử lý field thiếu, issuer, audit và ánh xạ mã lỗi cần được xác định rõ.

### 9.2. RS với JWT và denylist

~~~text
handleJwtRequest(request):
    token = extractBearer(request)
    if token missing:
        return 401

    claims = verifySignatureAndAllowedAlgorithm(token, trustedKeys)
    if claims invalid or badIssuerAudienceOrTime(claims):
        return 401

    if not hasScope(claims, "orders:read"):
        return 403

    try:
        if denylistContains(trustedIssuerAndTokenId(claims)):
            return 401
    catch denylist_unavailable:
        return 503  # chính sách fail-closed khi cần thu hồi sớm

    if not isOwnerOrAuthorizedUser(claims.sub, request.orderId):
        return 403

    return processOrderRequest()
~~~

RS chỉ tra cứu **jti** sau khi JWT đã được xác minh tin cậy, tránh dựa trên claim giả mạo. Đối với các thiết kế không sử dụng denylist, bước tra cứu có thể bị bỏ và RS chấp nhận đánh đổi rằng token đã phát hành tiếp tục có hiệu lực tới **exp**. Trường hợp denylist cache cục bộ cũng cần tính TTL, đồng bộ và sự cố, tương tự introspection.

**Lưu ý về Bearer:** bất kỳ ai nắm được Bearer access token hợp lệ đều có thể thử sử dụng nó trước khi bị từ chối. Sender-constrained token (ví dụ mTLS hoặc DPoP khi áp dụng đúng) giảm rủi ro phát lại token bị lộ, nhưng không thay thế quản lý thu hồi và quyền truy cập.

## 10. Chọn thiết kế thu hồi theo yêu cầu nghiệp vụ

Không có một kiểu token phù hợp với mọi hệ thống. Trước khi chọn, hãy xác định **thời gian tối đa có thể chấp nhận token sau quyết định thu hồi**, độ sẵn sàng yêu cầu và mức độ nhạy cảm của API.

| Bối cảnh | Thiết kế tham khảo | Câu hỏi cần xác nhận |
|---|---|---|
| API tài chính hoặc nghiệp vụ rủi ro cao, cần khóa quyền nhanh | Opaque + introspection với cache rất ngắn/không cache; hoặc JWT + kiểm tra trạng thái mạnh | Khi AS/state store lỗi có phải từ chối tất cả request được bảo vệ không? |
| API đọc dữ liệu phổ thông, lượng truy cập rất lớn | JWT ngắn hạn xác minh cục bộ + thu hồi refresh token; bổ sung tra cứu cho hành động nhạy cảm | Có chấp nhận cửa sổ thu hồi bằng thời gian JWT còn lại không? |
| Nhiều API chia sẻ phiên đăng nhập, cần logout từ xa | Opaque + trạng thái tập trung; hoặc JWT có session id/version được đồng bộ | Mất bao lâu để mọi RS biết phiên đã vô hiệu hóa? |
| Đa vùng, cần độ sẵn sàng cao | TTL ngắn kết hợp trạng thái phân tán, giám sát độ trễ đồng bộ; có thể phân loại endpoint | Khi mất kết nối mạng giữa các vùng, ưu tiên từ chối hay chấp nhận rủi ro có giới hạn? |
| Phải hủy phiên sau lộ token hoặc mất thiết bị | Thu hồi token/refresh token, vô hiệu hóa phiên, kiểm tra RS; có thể dùng sender constraint | Những token nào đã phát hành vẫn được dùng và trên RS nào? |

Một ví dụ về yêu cầu có thể kiểm chứng:

> “Sau khi người dùng chọn **Thu hồi mọi phiên**, mọi Resource Server phải từ chối các access token gắn với phiên bị thu hồi trong tối đa 10 giây, trừ khi request đã được ủy quyền trước thời điểm thu hồi.”

Yêu cầu như vậy buộc nhóm kỹ thuật quy định rõ độ trễ đồng bộ, TTL cache, thứ tự xử lý request đang chạy, đồng hồ, hành vi khi kho trạng thái lỗi và cách đo/kiểm thử. Chỉ nói “chọn opaque vì dễ thu hồi” là chưa đủ để tạo ra bảo đảm này.

### Ví dụ triển khai: xử lý thiết bị bị mất

Giả sử người dùng mất điện thoại có access token và refresh token.

1. **Tiếp nhận yêu cầu:** AS xác định phiên thiết bị và thu hồi refresh token, ngăn tiếp tục xin access token mới.
2. **Vô hiệu hóa truy cập đang tồn tại:** Nếu dùng opaque, AS đánh dấu access token/phiên không hoạt động; nếu dùng JWT, hệ thống cập nhật denylist hoặc trạng thái phiên, hoặc dựa vào thời hạn ngắn đã công bố.
3. **Thông báo cho RS:** Thực hiện qua introspection, đồng bộ trạng thái hoặc sự kiện, tùy kiến trúc.
4. **Thực thi:** RS từ chối token bị thu hồi hoặc phiên không hợp lệ; vẫn kiểm tra scope, audience và quyền dữ liệu cho token còn hoạt động.
5. **Kiểm chứng:** Kiểm thử token cũ trên nhiều RS, nhiều vùng, trước/sau TTL cache, khi AS lỗi và khi token sắp hết hạn.

Nếu yêu cầu chỉ là “không cho thiết bị bị mất xin token mới”, thu hồi refresh token có thể đủ. Nếu yêu cầu là “token đã lộ không được gọi API nữa gần như ngay lập tức”, thiết kế **phải xử lý access token đã cấp** tại RS.

## 11. Các lỗi tư duy thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Opaque token luôn thu hồi tức thì.” | Chỉ có thể phản ánh nhanh khi RS kiểm tra trạng thái mới và không giữ cache cũ quá lâu. |
| “JWT không bao giờ thu hồi được.” | JWT có thể bị từ chối sớm qua denylist, trạng thái phiên, introspection hoặc sự kiện thu hồi. |
| “RFC 7009 trả 200 nghĩa là tất cả API đã chặn token.” | HTTP 200 xác nhận xử lý yêu cầu revocation; khả năng nhận biết ở RS phụ thuộc kiến trúc. |
| “Thu hồi refresh token sẽ lập tức vô hiệu mọi access token cũ.” | Không bảo đảm; phụ thuộc chính sách AS và cơ chế RS kiểm tra. |
| “JWT có chữ ký thì không thể bị lạm dụng nếu đánh cắp.” | Bearer JWT hợp lệ có thể bị phát lại; chữ ký không chống sử dụng trái phép bởi bên giữ token. |
| “Xóa token khỏi local storage là đủ để logout an toàn.” | Bản sao token ở thiết bị khác vẫn có thể tồn tại và được chấp nhận. |
| “active true nghĩa là có quyền truy cập mọi tài nguyên.” | RS còn phải kiểm tra scope, audience và quyền trên đối tượng thực tế. |
| “AS tạm lỗi thì RS cho phép token cũ để giữ uptime.” | Đây là lựa chọn có rủi ro; mặc định cần xử lý lỗi xác minh an toàn và có giới hạn rõ ràng. |

## 12. Bài tập tự kiểm tra

1. Một opaque token có TTL còn 15 phút và RS cache introspection 2 phút. Nếu token bị thu hồi sau một giây kể từ lần cache thành công, nó có thể tiếp tục được chấp nhận trong bao lâu? Những yếu tố nào làm con số thay đổi?
2. Một JWT sống 10 phút bị đánh dấu thu hồi ở AS sau 3 phút. RS chỉ kiểm tra chữ ký, **exp**, **aud** và **scope**. Điều gì xảy ra nếu Client tiếp tục gửi JWT đó?
3. Có thể biến JWT thành token có khả năng thu hồi gần thời gian thực mà vẫn giữ nguyên mọi lợi thế xác minh ngoại tuyến không? Vì sao?
4. Vì sao thu hồi refresh token chưa chắc chặn được request hiện tại dùng access token đã phát hành?
5. Trong hệ thống ba vùng, hai vùng biết token đã bị thu hồi nhưng vùng còn lại mất thông điệp đồng bộ. Cần thiết kế và kiểm thử điều gì để cam kết được thời hạn thu hồi?
6. API ghi giao dịch phải từ chối token trong vòng 5 giây sau khi thu hồi, nhưng AS có lúc không phản hồi. Bạn chọn cách kiểm tra trạng thái, TTL cache và xử lý lỗi thế nào?
7. Khi người dùng bị xóa quyền xem đơn hàng, tại sao kiểm tra phân quyền nghiệp vụ ở RS vẫn cần thiết kể cả khi token chưa bị thu hồi?

**Ghi nhớ:** Opaque token thường dễ quản lý thu hồi tập trung qua **introspection**, còn JWT xác minh cục bộ thường ưu tiên **tốc độ và tính độc lập của Resource Server**. Khả năng thu hồi thực tế được quyết định bởi **cơ chế kiểm tra trạng thái, thời gian sống token, cache, đồng bộ, chính sách khi có lỗi và thời điểm RS thực thi từ chối**. Khi thêm kiểm tra trạng thái cho JWT, thiết kế có thể đạt mức thu hồi tương tự opaque nhưng phải trả chi phí vận hành tương ứng.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
