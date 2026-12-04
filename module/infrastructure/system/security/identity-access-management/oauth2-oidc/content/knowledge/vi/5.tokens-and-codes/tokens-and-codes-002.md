# Access token và quyền truy cập resource server

Trong OAuth 2.0, access token là credential mà client sử dụng để yêu cầu truy cập một tài nguyên được bảo vệ. Resource server nhận token, xác minh token theo hợp đồng tin cậy với authorization server, rồi kiểm tra quyền trên API và tài nguyên cụ thể. Access token vì vậy là mắt xích nối quyết định cấp quyền với việc thực thi quyền trong hệ thống.

Access token không phải mật khẩu của người dùng, authorization code, refresh token hay ID token. Mỗi loại có mục đích và nơi sử dụng riêng. Authorization code được đổi tại token endpoint; refresh token được gửi đến authorization server để xin token mới; ID token của OpenID Connect (OIDC) mang thông tin xác thực dành cho client; còn access token được gửi đến resource server để truy cập API. Dùng nhầm loại token có thể làm sai ranh giới bảo mật giữa xác thực và ủy quyền.

## Access token đại diện cho quyền nào?

Authorization server phát hành access token sau khi một grant được chấp thuận theo chính sách. Token có thể đại diện cho quyền mà resource owner ủy quyền cho client, hoặc quyền của chính client/workload. Nội dung quyền phụ thuộc grant type, client, người dùng (nếu có), resource server đích và chính sách của authorization server.

Ví dụ, một ứng dụng lịch yêu cầu quyền đọc sự kiện. Authorization server có thể cấp token cho client với scope `calendar.events.read`, giới hạn audience là Calendar API và thời hạn ngắn. Khi client gọi API, token cho biết yêu cầu đang trình bày credential nào và quyền nào đã được cấp theo mô hình của issuer. Resource server vẫn cần kiểm tra người gọi có quyền đọc lịch cụ thể được yêu cầu hay không.

Các bên chính trong luồng:

| Vai trò | Trách nhiệm liên quan đến access token |
|---|---|
| Resource owner | Có thể cho phép client truy cập dữ liệu hoặc chức năng của mình trong luồng có người dùng |
| Client | Nhận, bảo vệ và gửi access token đến đúng resource server |
| Authorization server | Xác định grant và chính sách, phát hành token cùng quyền tương ứng |
| Resource server | Xác minh token và thực thi scope, quyền đối tượng cùng chính sách API |

Không phải mọi access token đều gắn với một người dùng cuối. Trong Authorization Code Flow, token thường thể hiện quyền được người dùng ủy quyền cho client. Trong Client Credentials, token có thể đại diện cho client hoặc workload; không nên giả định luôn có người dùng tương tác, consent hay một phiên đăng nhập giao diện. Resource server phải hiểu ngữ nghĩa token theo grant và hợp đồng đã thống nhất với authorization server.

## Access token không có một định dạng bắt buộc

OAuth 2.0 không bắt buộc access token phải là JWT. Hai dạng thường gặp là:

| Dạng token | Đặc điểm | Cách resource server kiểm tra |
|---|---|---|
| Opaque token | Chuỗi khó đoán, không mang cấu trúc claim công khai mà client cần đọc | Gọi introspection endpoint hoặc dùng cơ chế tra cứu trạng thái được hai bên thống nhất |
| JWT access token | Token có cấu trúc claim và chữ ký; có thể được resource server xác minh cục bộ | Xác minh chữ ký bằng khóa tin cậy và kiểm tra issuer, audience, thời hạn cùng claim liên quan |

Client không nên dựa vào việc giải mã một chuỗi token để suy ra quyền. Nếu token là JWT, việc đọc payload chỉ cho biết dữ liệu được mã hóa trong cấu trúc; nó không chứng minh chữ ký hợp lệ hay token được phát hành bởi issuer đáng tin cậy. Nếu token opaque, client cũng không cần diễn giải nội dung. Trong cả hai trường hợp, access token là credential dành cho resource server.

Một JWT access token theo profile phổ biến có thể chứa các claim như `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, `client_id` và `scope`. Tập claim chính xác phụ thuộc profile và thỏa thuận giữa authorization server với resource server. Không được giả định mọi JWT đều có đủ các claim này hoặc mọi issuer dùng cùng tên claim cho scope.

Ví dụ payload minh họa, không phải token thực và không đại diện cho một chuẩn cấu hình duy nhất:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/calendar",
  "client_id": "calendar-mobile",
  "scope": "calendar.events.read",
  "iat": 1796400000,
  "exp": 1796400900
}
```

Trong ví dụ, `iss` xác định issuer; `sub` xác định chủ thể trong phạm vi issuer; `aud` xác định API dự kiến nhận token; `client_id` xác định client; `scope` mô tả nhóm quyền; `iat` và `exp` biểu diễn thời điểm phát hành và hết hạn. Với token từ Client Credentials, ý nghĩa `sub` có thể đại diện cho client hoặc workload thay vì một người dùng. Resource server phải diễn giải claim theo profile và hợp đồng của issuer.

## Gửi access token đến resource server

Với bearer access token, client thường gửi token trong header HTTP `Authorization` theo scheme `Bearer` qua TLS:

```http
GET /v1/calendars/me/events HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Bearer token có đặc tính quan trọng: bên nào nắm giữ token có thể thử sử dụng nó mà không cần chứng minh sở hữu một khóa riêng bổ sung. Vì vậy, nếu token bị sao chép từ log, URL, bộ nhớ hoặc thiết bị, kẻ tấn công có thể sử dụng token trong giới hạn hiệu lực và chính sách của nó. Client không nên đặt token trong query string, fragment, URL, nội dung lỗi, log hoặc telemetry; các nơi này dễ bị lưu lại và lan truyền ngoài dự kiến.

Token phải được truyền qua TLS và lưu trữ theo khả năng bảo vệ của nền tảng. Backend có thể giữ token ở phía máy chủ; ứng dụng mobile nên dùng vùng lưu trữ bảo mật do hệ điều hành cung cấp; SPA cần hạn chế token có thể bị JavaScript đọc và có thể cân nhắc backend-for-frontend. Lựa chọn kiến trúc khác nhau nhưng mục tiêu giống nhau: giảm khả năng token bị đánh cắp và giới hạn hậu quả nếu credential bị lộ.

Trong các hệ thống cần giảm rủi ro phát lại bearer token, có thể dùng access token ràng buộc với người giữ (sender-constrained) nếu authorization server và resource server hỗ trợ. Ví dụ, mutual TLS ràng buộc token với chứng thư client; Demonstrating Proof of Possession (DPoP) yêu cầu client tạo proof bằng khóa riêng tương ứng. Các cơ chế này bổ sung bằng chứng sở hữu khóa, nhưng không loại bỏ yêu cầu xác minh token, scope và quyền trên tài nguyên.

## Resource server xác minh token như thế nào?

Resource server cần xác minh token theo đúng loại token và metadata của issuer đã được tin cậy. Không được chấp nhận token chỉ vì token có vẻ đúng định dạng, có claim mong muốn hoặc do client tự gửi kèm scope.

**Với JWT access token**, quy trình xác minh thường gồm:

1. Chỉ chấp nhận định dạng và loại token mà API dự kiến nhận; không nhầm ID token với access token.
2. Xác minh chữ ký bằng khóa công khai lấy từ JWKS của issuer đã cấu hình tin cậy. Chỉ cho phép thuật toán ký nằm trong danh sách an toàn đã cấu hình; không chọn thuật toán chỉ dựa trên header của token.
3. Kiểm tra `iss` khớp chính xác với issuer tin cậy và `aud` chứa định danh resource server hiện tại.
4. Kiểm tra `exp`, `nbf` nếu có, và áp dụng dung sai đồng hồ nhỏ, có giới hạn. Không chấp nhận token đã hết hạn hoặc chưa đến thời điểm có hiệu lực.
5. Kiểm tra claim cần thiết theo profile và chính sách, chẳng hạn client, subject, scope, token type hoặc thông tin ràng buộc người giữ như `cnf` khi áp dụng.
6. Sau khi token hợp lệ, kiểm tra quyền trên endpoint, hành động và đối tượng cụ thể trước khi thực hiện thao tác.

Resource server nên xử lý key rotation bằng cách cập nhật JWKS theo metadata đáng tin cậy, nhận diện `kid` trong tập khóa hợp lệ và có chính sách cache phù hợp. Nếu không tìm thấy khóa hoặc chữ ký không hợp lệ, phải từ chối token. Không được bỏ qua xác minh chữ ký khi máy chủ khóa tạm thời không truy cập được.

**Với opaque access token**, resource server có thể gọi introspection endpoint của authorization server qua kênh server-to-server được bảo vệ. Yêu cầu introspection thường được xác thực bằng thông tin của resource server. Phản hồi có thể chứa `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` và các thông tin khác tùy chính sách. Resource server chỉ sử dụng phản hồi từ authorization server tin cậy, kiểm tra token đang active và áp dụng các ràng buộc audience, scope, thời hạn cùng quyền trên tài nguyên. Cần cân nhắc cache introspection để cân bằng hiệu năng với độ trễ thu hồi token.

Sơ đồ tổng quát:

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token
    alt JWT access token
        RS->>RS: Kiểm tra chữ ký, iss, aud, exp và claim
    else Opaque access token
        RS->>AS: Introspection qua kênh bảo vệ
        AS-->>RS: active và thông tin quyền
    end
    RS->>RS: Kiểm tra scope và quyền trên tài nguyên
    alt Đủ điều kiện
        RS-->>C: Trả dữ liệu
    else Không hợp lệ hoặc không đủ quyền
        RS-->>C: 401 hoặc 403 phù hợp
    end
```

## Scope và quyền trên tài nguyên

Scope biểu diễn nhóm thao tác mà client được phép yêu cầu hoặc đã được cấp, theo quy ước của API. Ví dụ:

- `calendar.events.read`: đọc sự kiện lịch.
- `calendar.events.write`: tạo hoặc cập nhật sự kiện.
- `files.upload`: tải tệp lên kho lưu trữ.
- `reports.read`: đọc báo cáo.

Tên scope và ý nghĩa cụ thể do authorization server và resource server thống nhất. Client có thể yêu cầu nhiều scope, nhưng authorization server có thể cấp ít hơn theo consent, chính sách, loại client hoặc quyền của resource owner. Resource server phải dựa trên scope thực tế của token đã xác minh, không dựa vào tham số scope do client gửi trong API request.

Scope thường mô tả quyền ở mức chức năng, không nhất thiết xác định đối tượng nào có thể truy cập. Một token có `calendar.events.read` không tự động cho phép đọc mọi lịch trong hệ thống. API còn cần kiểm tra quyền của chủ thể đối với lịch cụ thể, tenant hoặc workspace, quan hệ chia sẻ, trạng thái tài khoản và các điều kiện nghiệp vụ. Bỏ qua bước này có thể dẫn đến lỗi Broken Object Level Authorization (BOLA), còn thường được gọi là IDOR.

Scope cũng không đồng nghĩa với role. Role là khái niệm phân quyền trong ứng dụng hoặc tổ chức, ví dụ `workspace-admin`; scope là quyền được gắn với access token theo giao thức và hợp đồng API. Hệ thống có thể ánh xạ scope sang quyền ứng dụng, nhưng resource server phải thực thi chính sách một cách rõ ràng và không suy ra quyền quản trị chỉ từ một scope có tên gần giống.

## Phản hồi khi token không hợp lệ hoặc thiếu quyền

Resource server cần phân biệt lỗi xác thực credential với việc credential hợp lệ nhưng không đủ quyền:

| Tình huống | Phản hồi thường dùng | Ý nghĩa |
|---|---|---|
| Thiếu token, token sai, hết hạn hoặc không thể xác minh | `401 Unauthorized` | Request chưa có credential hợp lệ cho resource server |
| Token hợp lệ nhưng thiếu scope hoặc quyền cần thiết | `403 Forbidden` | Chủ thể đã được nhận diện bằng credential nhưng không được phép thực hiện thao tác |

Với Bearer token, challenge có thể mô tả lỗi như `invalid_token`; trường hợp thiếu quyền có thể trả `insufficient_scope` theo quy tắc áp dụng. Response không nên tiết lộ token, khóa, chi tiết xác minh nội bộ hoặc thông tin nhạy cảm. Client có thể cần yêu cầu token mới khi phù hợp, nhưng không nên lặp vô hạn request với cùng token hoặc tự nâng scope mà không có quy trình cấp quyền hợp lệ.

## Thời hạn, refresh và thu hồi

Access token thường có thời hạn ngắn để giới hạn thời gian kẻ tấn công có thể sử dụng token bị lộ. Khi token hết hạn, client có thể dùng refresh token tại token endpoint nếu authorization server đã cấp và chính sách cho phép. Refresh token không được gửi đến resource server. API chỉ nhận access token dành cho resource server đó.

Khi refresh token rotation được hỗ trợ, authorization server cấp refresh token mới và vô hiệu hóa token cũ; việc phát hiện refresh token cũ bị sử dụng lại có thể giúp phát hiện credential bị sao chép. Khi người dùng thu hồi consent hoặc hệ thống phát hiện rủi ro, authorization server có thể thu hồi refresh token và/hoặc access token qua revocation endpoint nếu hỗ trợ. Với JWT tự chứa, resource server có thể tiếp tục chấp nhận token đến `exp` nếu không có cơ chế kiểm tra trạng thái hoặc danh sách thu hồi bổ sung. Do đó, thời hạn ngắn, introspection hoặc cơ chế kiểm tra trạng thái, cùng quy trình xử lý sự cố cần được thiết kế theo mức rủi ro.

Việc xóa cookie phiên ứng dụng không tự thu hồi access token đã bị sao chép. Tương tự, thu hồi refresh token không nhất thiết lập tức vô hiệu hóa mọi access token đã phát hành. Hệ thống cần xác định lớp trạng thái cần kết thúc và hiểu độ trễ thu hồi của từng loại token.

## Ví dụ: API lịch kiểm tra quyền đọc sự kiện

An kết nối ứng dụng lịch trên điện thoại với tài khoản của mình và chỉ cho phép đọc sự kiện:

1. Ứng dụng hoàn tất Authorization Code Flow với PKCE. Authorization server cấp access token có scope đọc sự kiện và audience dành cho Calendar API.
2. Ứng dụng gửi access token đến Calendar API qua HTTPS trong header `Authorization: Bearer`.
3. Calendar API xác minh chữ ký JWT hoặc introspect opaque token theo cấu hình tin cậy. API kiểm tra issuer, audience, thời hạn và scope.
4. API kiểm tra An có quyền xem lịch được yêu cầu hay không. Nếu token hợp lệ nhưng lịch thuộc workspace khác mà An không được truy cập, API từ chối request.
5. Nếu token hết hạn, ứng dụng có thể refresh ở authorization server theo chính sách. Sau khi nhận access token mới, ứng dụng gọi lại API; API vẫn thực hiện đầy đủ các bước xác minh và kiểm tra quyền.

Trong ví dụ này, token là bằng chứng về quyền đã được cấp cho client trong một ngữ cảnh cụ thể. Nó không thay thế kiểm tra quyền đối với từng lịch, sự kiện hoặc workspace.

## Nguyên tắc bảo vệ access token

- Chỉ gửi access token đến resource server đúng audience và qua TLS.
- Không đặt token trong URL, log, analytics, thông báo lỗi hoặc kho lưu trữ không bảo vệ.
- Cấp scope tối thiểu và thời hạn phù hợp với chức năng cần dùng.
- Xác minh chữ ký, issuer, audience, thời hạn và claim theo profile; không chỉ giải mã JWT rồi tin payload.
- Dùng introspection an toàn với opaque token và cân nhắc độ trễ thu hồi khi cache kết quả.
- Kiểm tra quyền trên đối tượng, tenant và hành động tại resource server cho từng request.
- Cân nhắc DPoP hoặc mutual TLS khi cần ràng buộc token với client giữ khóa.
- Bảo vệ refresh token riêng biệt; không gửi refresh token đến API.

Các nguyên tắc này áp dụng cho web, SPA, mobile và service. Cách lưu trữ token và cách client xác thực khác nhau theo loại ứng dụng, nhưng resource server vẫn phải xác minh credential và thực thi quyền trước khi truy cập dữ liệu.

## Tự kiểm tra

1. Vì sao OAuth 2.0 không yêu cầu access token phải là JWT?
2. Resource server cần kiểm tra những gì ngoài chữ ký khi nhận JWT access token?
3. Vì sao scope `calendar.events.read` chưa đủ để cho phép đọc mọi lịch?
4. Khác biệt giữa `401 Unauthorized` và `403 Forbidden` trong xử lý access token là gì?
5. Vì sao refresh token không được gửi đến resource server?

Người học nắm vững chủ đề khi có thể giải thích access token đại diện cho quyền nào, chọn cách xác minh phù hợp với JWT hoặc opaque token, và mô tả cách resource server kiểm tra cả quyền ở mức API lẫn quyền trên tài nguyên cụ thể.
