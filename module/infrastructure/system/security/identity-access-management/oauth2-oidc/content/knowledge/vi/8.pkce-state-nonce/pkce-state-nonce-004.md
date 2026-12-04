# Ràng buộc verifier với đúng giao dịch

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, PKCE (Proof Key for Code Exchange) bảo vệ authorization code bằng cách ràng buộc code với một bí mật tạm thời do client tạo trước khi chuyển người dùng đến authorization server. Bí mật đó là **code_verifier**. Client chỉ có thể đổi authorization code lấy token nếu gửi đúng verifier đã tạo cho giao dịch tương ứng.

Ràng buộc này chỉ có ý nghĩa khi client quản lý verifier đúng cách: tạo giá trị mới cho mỗi authorization request, lưu nó cùng đúng giao dịch, giữ bí mật trong suốt quá trình chuyển hướng và chỉ dùng một lần khi đổi code. Nếu verifier bị dùng nhầm giữa các tab, bị ghi vào log, bị thay thế hoặc không còn gắn với phiên đã khởi tạo, PKCE có thể mất tác dụng hoặc làm hỏng luồng đăng nhập.

Bài học đặt PKCE trong Authorization Code Flow và OIDC, phân biệt verifier với state và nonce, giải thích cách lưu trạng thái giao dịch trên web, SPA và mobile, cùng cách xử lý callback, đa tab, timeout và replay. Nội dung áp dụng cho bảo mật ứng dụng và dịch vụ nói chung, không phụ thuộc Java hoặc Spring Security.

## 1. Vì sao verifier phải gắn với đúng giao dịch?

Authorization Code Flow có hai chặng chính. Đầu tiên, client chuyển user agent đến authorization server để người dùng xác thực và cấp quyền. Sau đó, authorization server chuyển user agent về redirect URI với authorization code. Client gửi code đến token endpoint để đổi lấy token.

Authorization code đi qua front-channel và có thể bị lộ nếu trình duyệt, thiết bị, callback hoặc một thành phần trung gian bị xâm nhập. Nếu authorization server chỉ cần code để cấp token, kẻ lấy được code có thể thử đổi code đó bằng client của mình hoặc trong ngữ cảnh khác.

PKCE thêm một điều kiện: client tạo verifier ngẫu nhiên, gửi challenge được tính từ verifier trong authorization request, rồi giữ verifier ở phía client. Authorization server lưu challenge cùng authorization code. Khi client đổi code, server tính challenge từ verifier nhận được và so sánh với challenge đã lưu. Kẻ chỉ lấy được code mà không có verifier không thể hoàn tất việc đổi code.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant U as User Agent
    participant AS as Authorization Server
    C->>C: Tạo verifier V cho giao dịch T
    C->>C: Tính challenge = BASE64URL(SHA256(V))
    C->>U: Authorization request kèm challenge
    U->>AS: Chuyển request
    AS->>AS: Lưu challenge cùng authorization code
    AS->>U: Redirect về callback với code
    U->>C: Callback với code và state
    C->>C: Tìm giao dịch T và lấy đúng verifier V
    C->>AS: Token request với code và verifier V
    AS->>AS: Tính challenge từ V và so sánh
    AS->>C: Cấp token nếu verifier khớp
~~~

Điểm cốt lõi là verifier không phải một secret dùng chung cho ứng dụng. Nó là bí mật ngắn hạn của một giao dịch cụ thể. Giao dịch A phải có verifier A; giao dịch B phải có verifier B. Dùng một verifier toàn cục cho nhiều lần đăng nhập làm mất khả năng cô lập các giao dịch và tăng hậu quả nếu verifier bị lộ.

## 2. Tạo code_verifier và code_challenge đúng chuẩn

Client tạo một chuỗi ngẫu nhiên có độ khó đoán cao cho mỗi authorization request. Theo PKCE, code_verifier có độ dài từ 43 đến 128 ký tự và dùng các ký tự unreserved được cho phép. Một cách tạo phổ biến là sinh ít nhất 32 byte ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã, rồi mã hóa Base64URL không có dấu padding.

Với phương thức S256:

\[
\text{code\_challenge} =
\text{BASE64URL}(\text{SHA256}(\text{ASCII}(\text{code\_verifier})))
\]

Ví dụ minh họa quy trình:

~~~text
1. Sinh 32 byte ngẫu nhiên bằng CSPRNG.
2. Mã hóa Base64URL không padding thành code_verifier.
3. Băm ASCII(code_verifier) bằng SHA-256.
4. Mã hóa kết quả Base64URL không padding thành code_challenge.
5. Gửi code_challenge và code_challenge_method=S256 trong authorization request.
6. Giữ code_verifier ở client để dùng tại token endpoint.
~~~

Ví dụ dưới đây dùng các chuỗi giả để minh họa cấu trúc, không phải giá trị ngẫu nhiên an toàn để dùng trong hệ thống thật:

~~~text
code_verifier = <RANDOM_43_TO_128_CHARACTERS>
code_challenge = <BASE64URL_SHA256_OF_VERIFIER>
code_challenge_method = S256
~~~

Không tự tạo verifier bằng timestamp, số tăng dần, email, user ID, session ID hoặc dữ liệu có thể đoán được. Không dùng bộ sinh số ngẫu nhiên thông thường không có bảo đảm mật mã. Không tự cắt ngắn verifier hoặc challenge theo ý muốn. Client và authorization server phải tính toán theo cùng quy tắc chuẩn hóa.

Nên sử dụng S256. Phương thức plain gửi nguyên verifier làm challenge, vì vậy không bảo vệ verifier nếu authorization request bị quan sát. Không dùng plain trong triển khai mới khi S256 được hỗ trợ.

## 3. Authorization server ràng buộc code với challenge

Khi nhận authorization request có PKCE, authorization server kiểm tra challenge và phương thức challenge hợp lệ. Sau khi người dùng xác thực và authorization request được chấp thuận, server tạo authorization code và liên kết code với thông tin giao dịch, bao gồm client, redirect URI và PKCE challenge.

Khi client gửi token request, authorization server kiểm tra code có tồn tại, còn hiệu lực, chưa được sử dụng, thuộc đúng client và redirect URI, đồng thời xác minh PKCE. Với phương thức S256, server băm verifier nhận được theo đúng quy tắc rồi so sánh kết quả với challenge đã lưu. Chỉ khi tất cả điều kiện hợp lệ, server mới cấp token.

| Thời điểm | Client thực hiện | Authorization server thực hiện |
|---|---|---|
| Trước redirect | Tạo verifier và challenge | Nhận challenge và phương thức |
| Khi cấp code | Không gửi verifier | Lưu challenge cùng code |
| Khi đổi code | Gửi code và verifier | Tính challenge từ verifier và so sánh |
| Sau khi đổi thành công | Xóa dữ liệu giao dịch và verifier | Đánh dấu code đã sử dụng |

Authorization code phải ngắn hạn và chỉ sử dụng một lần. PKCE không cho phép client đổi một code đã sử dụng lần nữa. Authorization server cần từ chối verifier không khớp, thiếu verifier khi code đã gắn challenge, phương thức không được hỗ trợ hoặc code được gửi trong ngữ cảnh không đúng.

Với confidential client, xác thực client tại token endpoint vẫn cần được thực hiện theo phương thức đã đăng ký. PKCE không thay thế client authentication. Với public client, PKCE đặc biệt quan trọng vì client không thể giữ client secret bí mật trong ứng dụng phân phối cho người dùng.

## 4. Transaction record: lưu verifier cùng trạng thái giao dịch

Client cần một bản ghi giao dịch tạm thời (transaction record) để nối authorization request với callback và token exchange. Bản ghi này có thể gồm:

| Trường | Mục đích |
|---|---|
| transaction_id | Định danh nội bộ của giao dịch |
| state | Giá trị đối chiếu callback |
| code_verifier | Bí mật dùng để đổi code |
| nonce | Giá trị OIDC dùng để đối chiếu ID token, nếu có |
| client_id | Xác định client đã khởi tạo request |
| redirect_uri | Callback đã dùng trong request |
| issuer | Authorization server dự kiến |
| created_at / expires_at | Thời điểm tạo và hạn giao dịch |
| browser/session binding | Liên kết giao dịch với phiên hoặc ngữ cảnh khởi tạo |
| status | Trạng thái pending, processing, completed hoặc failed |

Không nhất thiết mọi client đều cần lưu đủ các trường trên theo đúng tên này. Đây là mô hình khái niệm để tránh mất mối liên hệ giữa các tham số. Dữ liệu cần lưu phụ thuộc loại ứng dụng, nhưng client phải có đủ thông tin để xác định callback thuộc giao dịch nào và lấy đúng verifier.

Transaction record nên có thời hạn ngắn, chỉ dùng một lần và được xóa sau khi giao dịch kết thúc hoặc hết hạn. Không lưu verifier trong log, URL, analytics, crash report hoặc nơi nhiều tiến trình không liên quan có thể đọc. Nếu phải lưu trên đĩa, cần áp dụng kiểm soát truy cập và bảo vệ dữ liệu phù hợp.

Sơ đồ quan hệ:

~~~text
Transaction T-101
  state          -> st_random_A
  code_verifier  -> verifier_A
  nonce          -> nonce_A
  client_id      -> calendar-web-prod
  redirect_uri   -> https://app.example.com/oidc/callback
  issuer         -> https://identity.example.com
  status         -> pending

Transaction T-102
  state          -> st_random_B
  code_verifier  -> verifier_B
  nonce          -> nonce_B
  client_id      -> calendar-web-prod
  redirect_uri   -> https://app.example.com/oidc/callback
  issuer         -> https://identity.example.com
  status         -> pending
~~~

Hai giao dịch cùng client và cùng callback vẫn phải có state, verifier và nonce riêng. Không dùng một biến global chứa verifier mới nhất vì callback có thể đến không theo thứ tự khởi tạo.

## 5. Ghép callback với đúng verifier

Khi authorization server redirect về callback, client nhận authorization response có code và state hoặc thông tin lỗi. Client dùng state để tìm transaction record đang chờ, xác minh giao dịch còn hiệu lực và thuộc đúng phiên hoặc ngữ cảnh đã khởi tạo.

Sau khi tìm được bản ghi, client lấy code_verifier từ chính bản ghi đó và gửi token request. Không lấy verifier từ một giao dịch khác, không dùng giá trị mới tạo ở callback và không suy ra verifier từ code hoặc state.

~~~mermaid
flowchart TD
    A[Nhận callback] --> B{Có state hợp lệ?}
    B -- Không --> X[Từ chối response]
    B -- Có --> C[Tìm transaction record theo state]
    C --> D{Bản ghi tồn tại, pending và chưa hết hạn?}
    D -- Không --> X
    D -- Có --> E{Phiên hoặc browser binding khớp?}
    E -- Không --> X
    E -- Có --> F[Đánh dấu processing và lấy verifier của giao dịch]
    F --> G[Gửi code và verifier đến token endpoint]
    G --> H{Đổi code thành công?}
    H -- Không --> I[Đánh dấu failed và kết thúc giao dịch]
    H -- Có --> J[Xác minh token và đánh dấu completed]
    J --> K[Xóa verifier và dữ liệu tạm]
~~~

Callback phải được xử lý an toàn khi có nhiều request đồng thời. Việc lấy transaction record và chuyển trạng thái sang processing nên được thực hiện nguyên tử hoặc có cơ chế khóa phù hợp. Nếu hai callback cùng dùng một state đến gần như đồng thời, chỉ một request được phép tiêu thụ giao dịch. Request còn lại phải bị từ chối.

Nếu callback chứa error như access_denied, client vẫn phải xác minh state trước khi gắn lỗi đó với giao dịch của người dùng. Không hiển thị thông tin lỗi tùy ý từ query string mà chưa lọc; không coi một callback không có state là kết quả của giao dịch hợp lệ.

## 6. Phân biệt verifier, state và nonce

Ba giá trị này thường xuất hiện trong cùng authorization request nhưng giải quyết những vấn đề khác nhau. Cần sinh và lưu độc lập:

| Giá trị | Ai tạo? | Được gửi ở đâu? | Được kiểm tra ở đâu? | Mục đích |
|---|---|---|---|---|
| code_verifier | Client | Token request | Authorization server | Chứng minh client giữ bí mật gắn với authorization code |
| code_challenge | Client tính từ verifier | Authorization request | Authorization server lưu cùng code | Ràng buộc code với verifier |
| state | Client | Authorization request và authorization response | Client tại callback | Liên kết callback với giao dịch, phòng chống CSRF và tráo response |
| nonce | Client trong OIDC | Authentication request và ID token | Client khi xác minh ID token | Liên kết ID token với yêu cầu xác thực |

Không dùng state làm code_verifier. State đi qua front-channel để callback có thể trả về cho client; verifier phải được giữ bí mật và chỉ gửi tại token endpoint. Không dùng nonce làm verifier; nonce được kiểm tra trong ID token sau khi token response được nhận.

PKCE giúp bảo vệ authorization code khỏi bị đánh cắp và đổi ở nơi khác. State giúp client biết response có thuộc giao dịch do chính client khởi tạo hay không. Nonce bảo vệ liên kết giữa yêu cầu OIDC và ID token. Kết hợp các cơ chế đúng vai trò giúp tránh một lỗi đơn lẻ làm mất toàn bộ khả năng đối chiếu giao dịch.

## 7. Nhiều tab và nhiều giao dịch đồng thời

Một người dùng có thể mở hai tab và bắt đầu hai lần đăng nhập hoặc hai lần liên kết tài khoản. Callback của tab thứ hai có thể đến trước tab thứ nhất. Client phải hỗ trợ nhiều transaction record đang pending cùng lúc.

Ví dụ:

| Tab | Giao dịch | state | verifier | Callback |
|---|---|---|---|---|
| Tab A | Đăng nhập tài khoản cá nhân | state-A | verifier-A | Đến sau |
| Tab B | Kết nối tài khoản công việc | state-B | verifier-B | Đến trước |

Nếu client chỉ lưu verifier mới nhất trong một biến duy nhất, thao tác ở Tab B có thể ghi đè verifier của Tab A. Khi callback A đến, client gửi verifier-B cùng code-A; authorization server từ chối vì challenge không khớp. Tình huống nghiêm trọng hơn xảy ra nếu client không kiểm tra state đúng cách và gắn kết quả đăng nhập sai với phiên hoặc tài khoản.

Thiết kế phù hợp là lưu nhiều giao dịch độc lập, khóa theo state hoặc transaction ID ngẫu nhiên, có TTL và trạng thái riêng. Mỗi callback phải tìm đúng bản ghi. Không dùng một cặp state/verifier chung cho toàn bộ cửa sổ trình duyệt.

Với SPA, sessionStorage có phạm vi theo tab và có thể phù hợp cho dữ liệu giao dịch ngắn hạn, nhưng cần hiểu hành vi khi mở tab mới, duplicate tab, khôi phục phiên và XSS. Dữ liệu trong sessionStorage vẫn có thể bị JavaScript cùng origin đọc. Có thể cân nhắc BFF để lưu transaction record phía máy chủ và giữ verifier ngoài vùng JavaScript của trình duyệt.

## 8. Lưu verifier theo loại ứng dụng

Cách lưu phụ thuộc nơi ứng dụng chạy và khả năng bảo vệ trạng thái:

| Loại client | Cách lưu phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Web backend / BFF | Session hoặc kho giao dịch phía server | Gắn transaction với cookie phiên; cookie Secure, HttpOnly, SameSite phù hợp |
| SPA | Bộ nhớ ứng dụng hoặc sessionStorage theo giao dịch | Giảm thời gian lưu, chống XSS, không dùng một biến global |
| Mobile | Bộ nhớ ứng dụng hoặc secure storage ngắn hạn khi cần phục hồi giao dịch | Ràng buộc với lần cài đặt/phiên phù hợp; xóa khi hoàn tất hoặc hết hạn |
| Desktop native | Kho lưu trữ an toàn của nền tảng hoặc bộ nhớ tiến trình | Kiểm soát quyền truy cập và callback custom URI/app link |
| Service-to-service | Thường không dùng Authorization Code Flow nếu không có user-agent | Chọn grant phù hợp; không tạo verifier chỉ để bắt chước luồng tương tác |

Với web backend, transaction record có thể được lưu server-side và gắn với session cookie. Cookie cần được bảo vệ khỏi truy cập JavaScript bằng HttpOnly, chỉ gửi qua HTTPS bằng Secure và có SameSite phù hợp với cách callback hoạt động. Cần có CSRF protection phù hợp cho các endpoint thay đổi trạng thái.

Với SPA, verifier cần tồn tại qua chuyển hướng rời khỏi ứng dụng rồi quay lại. Nếu dùng sessionStorage, mỗi giao dịch phải có khóa riêng và state phải được kiểm tra. LocalStorage tồn tại lâu hơn và chia sẻ giữa các tab cùng origin, do đó tăng nguy cơ ghi đè hoặc bị XSS đọc. Không lưu verifier trong URL hoặc cookie không có bảo vệ thích hợp.

Với mobile, authorization request thường mở trình duyệt hệ thống rồi quay về ứng dụng qua app link hoặc custom URI scheme. Ứng dụng phải giữ verifier đủ lâu để xử lý callback nhưng không để ứng dụng khác đọc được. Nếu tiến trình bị hệ điều hành dừng, client cần khôi phục transaction record an toàn hoặc hủy giao dịch và bắt đầu lại; không đoán verifier.

## 9. Liên kết giao dịch với browser, session và issuer

Chỉ tìm verifier theo state là chưa đủ nếu client không kiểm tra ngữ cảnh. Client cần bảo đảm giao dịch được khởi tạo bởi đúng ứng dụng và phiên đang nhận callback.

Các liên kết thường cần xem xét:

- **Client ID:** giao dịch thuộc registration nào.
- **Redirect URI:** callback phải dùng đúng URI đã khởi tạo.
- **Issuer:** response phải đến từ authorization server dự kiến, đặc biệt khi client hỗ trợ nhiều issuer.
- **Browser/session:** callback phải gắn với phiên hoặc ngữ cảnh đã bắt đầu giao dịch.
- **Transaction status:** giao dịch phải đang pending, chưa hết hạn và chưa bị tiêu thụ.
- **PKCE verifier:** verifier lấy từ bản ghi của đúng giao dịch.

Với ứng dụng web, session cookie giúp client tìm transaction record phía server. Với SPA, state có thể được dùng làm khóa tra cứu dữ liệu trong sessionStorage, đồng thời ứng dụng cần kiểm tra ngữ cảnh browser phù hợp. Với mobile, callback cần được gắn với transaction record do ứng dụng tạo và issuer dự kiến; không tin callback chỉ vì custom URI scheme được gọi.

Nếu client hỗ trợ nhiều authorization server, lưu issuer dự kiến trong transaction record và kiểm tra issuer của authorization response theo cơ chế được giao thức hỗ trợ. Không để một response từ issuer khác được dùng cùng verifier của giao dịch hiện tại.

## 10. Thời hạn, tiêu thụ một lần và dọn dẹp

Verifier chỉ cần tồn tại trong thời gian từ lúc tạo authorization request đến khi hoàn tất token exchange. Client nên đặt TTL ngắn cho transaction record. Thời hạn cụ thể phụ thuộc thời gian đăng nhập và trải nghiệm sản phẩm, nhưng không nên giữ pending transaction vô thời hạn.

Một vòng đời giao dịch có thể là:

~~~text
created -> pending -> processing -> completed
                          |
                          +-------> failed

pending -> expired
~~~

Quy tắc vận hành:

- Chỉ transaction pending mới được callback tiêu thụ.
- Khi callback hợp lệ bắt đầu xử lý, chuyển trạng thái sang processing một cách nguyên tử.
- Sau khi token exchange thành công, đánh dấu completed và xóa verifier.
- Khi authorization bị từ chối hoặc đổi code thất bại, đánh dấu failed và xóa dữ liệu nhạy cảm theo policy.
- Khi hết TTL, xóa transaction record và từ chối callback đến muộn.
- Không cho phép callback thứ hai dùng lại state hoặc verifier đã tiêu thụ.

Nếu token endpoint timeout, client có thể không biết authorization code đã được sử dụng hay chưa. Vì code thường chỉ dùng một lần, không nên tự động lặp token request vô hạn với cùng code. Cần xử lý lỗi theo trạng thái và khả năng của provider; khi không thể xác định kết quả, kết thúc giao dịch và khởi tạo authorization request mới thường an toàn hơn việc đoán.

## 11. Các tình huống tấn công và lỗi thường gặp

| Tình huống | Vì sao nguy hiểm | Phòng vệ |
|---|---|---|
| Dùng verifier chung cho mọi request | Một verifier bị lộ ảnh hưởng nhiều giao dịch | Sinh verifier mới cho mỗi giao dịch |
| Lưu verifier trong URL hoặc log | Người khác có thể lấy và dùng verifier | Chỉ lưu ở vùng client tin cậy; lọc log và telemetry |
| Ghi đè verifier giữa nhiều tab | Callback nhận nhầm verifier và có thể gây lỗi liên kết phiên | Transaction record riêng, khóa theo state |
| Không kiểm tra state | Callback giả hoặc bị tráo có thể được gắn vào phiên hiện tại | State ngẫu nhiên, đối chiếu chính xác và dùng một lần |
| Dùng verifier của giao dịch khác | Authorization server từ chối hoặc client ghép nhầm response | Tra cứu verifier theo transaction record của state |
| Cho phép callback xử lý nhiều lần | Race condition và replay response | Atomic consume, trạng thái processing/completed |
| TTL quá dài hoặc không dọn dẹp | Giao dịch cũ có thể bị sử dụng lại; dữ liệu nhạy cảm tồn tại lâu | TTL ngắn và cleanup |
| Dùng plain thay S256 | Challenge để lộ verifier | Sử dụng S256 |
| Không gắn giao dịch với issuer | Có thể bị nhầm lẫn giữa nhiều authorization server | Lưu issuer dự kiến và kiểm tra response |
| Chỉ kiểm tra code mà bỏ qua client/redirect | Code có thể bị dùng trong ngữ cảnh khác nếu server cấu hình sai | Authorization server ràng buộc code với client và redirect URI |

PKCE không bảo vệ verifier nếu kẻ tấn công có thể đọc vùng lưu trữ của client hoặc thực thi mã độc trong cùng ngữ cảnh. Đối với SPA, XSS có thể đọc verifier trong sessionStorage hoặc thao tác với giao dịch. Đối với mobile, thiết bị bị kiểm soát có thể truy cập bộ nhớ hoặc gọi thao tác của ứng dụng. Vì vậy, cần bảo vệ môi trường chạy, giảm bề mặt XSS, quản lý phiên và xử lý thiết bị mất.

## 12. Ví dụ tổng hợp: hai lần đăng nhập trong cùng trình duyệt

Một người dùng mở ứng dụng lịch ở Tab A và bắt đầu đăng nhập bằng tài khoản cá nhân. Client tạo transaction A với state-A, nonce-A và verifier-A, tính challenge-A rồi lưu bản ghi A. Người dùng mở Tab B và bắt đầu kết nối tài khoản công việc. Client tạo transaction B với state-B, nonce-B và verifier-B rồi lưu bản ghi B riêng.

Tab B hoàn tất trước. Callback B mang state-B và code-B. Client tìm bản ghi B, xác minh state và phiên, lấy verifier-B rồi đổi code-B. Khi thành công, client đánh dấu B completed và xóa verifier-B.

Sau đó callback A đến. Client tìm state-A, lấy verifier-A và đổi code-A. Giao dịch A không bị ảnh hưởng bởi việc B hoàn tất trước. Nếu client chỉ giữ verifier mới nhất, callback A sẽ lấy nhầm verifier-B và việc đổi code thất bại. Nếu client bỏ qua state, nguy cơ ghép nhầm kết quả xác thực vào sai tài khoản sẽ nghiêm trọng hơn.

Ví dụ này cho thấy transaction record không chỉ là nơi lưu một chuỗi verifier. Nó là liên kết có thời hạn giữa authorization request, callback, client, redirect URI, issuer, browser/session và token exchange.

## 13. Checklist triển khai

Trước khi chuyển người dùng đến authorization endpoint, client nên xác nhận:

- [ ] Tạo code_verifier mới bằng CSPRNG cho mỗi authorization request.
- [ ] Verifier có độ dài và tập ký tự hợp lệ theo PKCE.
- [ ] Tính code_challenge bằng SHA-256 và Base64URL không padding.
- [ ] Gửi code_challenge_method=S256.
- [ ] Sinh state độc lập và nonce riêng nếu dùng OIDC.
- [ ] Lưu transaction record trước khi redirect; record chứa đúng verifier, state, client, redirect URI và issuer.
- [ ] Transaction record gắn với browser/session hoặc ngữ cảnh ứng dụng phù hợp.
- [ ] Mỗi tab hoặc lần đăng nhập có transaction record riêng.
- [ ] Callback tìm bản ghi theo state, kiểm tra TTL, issuer, session binding và trạng thái pending.
- [ ] Token request dùng đúng verifier của callback và đúng redirect URI.
- [ ] Chỉ một callback được phép tiêu thụ giao dịch; xử lý atomic và chống replay.
- [ ] Xóa verifier sau khi giao dịch thành công, thất bại hoặc hết hạn.
- [ ] Không ghi verifier, code hoặc token vào URL, log, analytics hay crash report.

## 14. Những điểm cần ghi nhớ

- code_verifier là bí mật ngẫu nhiên ngắn hạn do client tạo; mỗi authorization request phải có verifier riêng.
- code_challenge được gửi ở authorization request; authorization server lưu challenge cùng authorization code.
- Với S256, client gửi SHA-256 của ASCII verifier được mã hóa Base64URL không padding.
- Client phải lấy verifier từ transaction record của đúng callback; không dùng biến global hoặc verifier mới nhất.
- state liên kết callback với giao dịch; nonce liên kết ID token với OIDC Authentication Request; verifier chứng minh quyền đổi authorization code.
- Transaction record cần gắn với client, redirect URI, issuer, browser/session và thời hạn.
- Nhiều tab phải có nhiều giao dịch độc lập; callback được tiêu thụ một lần bằng xử lý nguyên tử.
- PKCE không thay thế client authentication, state, nonce, TLS, bảo vệ phiên hay kiểm soát XSS.
- Khi giao dịch hoàn tất hoặc hết hạn, xóa verifier và từ chối callback đến muộn.

Khi triển khai PKCE, hãy luôn tự hỏi callback này thuộc giao dịch nào, verifier được lấy từ đâu, phiên hoặc ứng dụng nào đã khởi tạo nó và giao dịch đã được tiêu thụ hay chưa. Trả lời chính xác các câu hỏi đó giúp client đổi authorization code bằng đúng verifier và tránh nhầm lẫn giữa các lần đăng nhập đồng thời.

