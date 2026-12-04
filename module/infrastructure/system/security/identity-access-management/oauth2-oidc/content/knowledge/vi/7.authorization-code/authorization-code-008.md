# Xử lý code hết hạn, code đã dùng và yêu cầu lặp

Trong Authorization Code Flow, authorization server cấp một **authorization code** sau khi người dùng hoàn tất bước xác thực và chấp thuận yêu cầu. Client gửi code đến token endpoint để đổi lấy access token và, nếu dùng OpenID Connect (OIDC), ID token. Authorization code là thông tin tạm thời, có thời hạn ngắn và chỉ được đổi **một lần**. Vì vậy, code hết hạn, code đã được sử dụng hoặc callback bị gửi lặp đều phải được xử lý như những tình huống bình thường trong vòng đời đăng nhập.

Các tình huống này dễ xảy ra khi người dùng tải lại trang callback, nhấn nút đăng nhập nhiều lần, mở nhiều tab, ứng dụng mobile nhận lại deep link, mạng bị timeout hoặc client tự động retry một yêu cầu HTTP. Nếu client gửi lại code đã đổi thành công, token endpoint phải từ chối lần dùng tiếp theo. Tùy triển khai và khả năng của authorization server, việc phát hiện code bị dùng lại còn có thể dẫn đến thu hồi token đã phát hành từ code đó. Do đó, retry mù quáng có thể làm hỏng cả phiên đăng nhập vừa tạo.

Bài học này thuộc module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, tập trung vào xử lý Authorization Code an toàn cho ứng dụng web, SPA, mobile và dịch vụ. Các nguyên tắc áp dụng ở mức giao thức và kiến trúc, độc lập với ngôn ngữ lập trình hoặc framework.

## Authorization code có thời hạn ngắn và chỉ dùng một lần

Authorization code là một credential dùng để hoàn tất giao dịch ủy quyền. Nó thường được gửi về `redirect_uri` qua trình duyệt, sau đó client gửi code cùng thông tin ràng buộc đến token endpoint. Code không phải access token và không được dùng để gọi API.

Theo OAuth 2.0 (RFC 6749), authorization code phải hết hạn sau một khoảng thời gian ngắn. Đặc tả khuyến nghị thời hạn tối đa 10 phút. Thời hạn thực tế do authorization server quyết định và có thể ngắn hơn. Client không nên giả định mọi provider đều dùng cùng một số phút hoặc tự tính thời điểm hết hạn bằng đồng hồ cục bộ; server là bên có thẩm quyền xác định code còn hợp lệ hay không.

Code cũng phải được ràng buộc với client đã yêu cầu nó. Khi đổi code, authorization server kiểm tra code được phát hành cho `client_id` nào, `redirect_uri` có khớp theo yêu cầu ban đầu hay không, và các điều kiện bảo vệ khác. Với PKCE, server còn kiểm tra `code_verifier` tương ứng với `code_challenge` đã nhận ở authorization request. Với confidential client, server xác thực client theo phương thức đã đăng ký.

| Thuộc tính | Ý nghĩa vận hành |
| --- | --- |
| Thời hạn ngắn | Giảm thời gian code bị lộ có thể bị sử dụng. Server quyết định thời hạn và kiểm tra khi đổi code. |
| Chỉ dùng một lần | Sau khi code đã được đổi thành công, lần đổi tiếp theo phải bị từ chối. |
| Gắn với client | Code không thể được một client khác tùy ý đổi. |
| Gắn với redirect URI | Nếu redirect URI được gửi trong yêu cầu ban đầu, client phải dùng cùng giá trị khi đổi code theo quy tắc OAuth. |
| Gắn với PKCE | Client phải chứng minh có `code_verifier` tương ứng, giúp giảm nguy cơ code bị đánh cắp và dùng bởi bên khác. |
| Truyền qua TLS | Authorization request, callback và token exchange cần được bảo vệ bằng HTTPS/TLS. |

## Luồng đổi code và trạng thái của một giao dịch

Một authorization code nên được xem như một giao dịch có trạng thái. Ở phía authorization server, code có thể chuyển từ `ISSUED` sang `REDEEMED` hoặc `EXPIRED`. Ở phía client, giao dịch có thể chuyển từ chờ callback sang đang đổi code, hoàn tất hoặc thất bại.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization server
    U->>C: Bắt đầu đăng nhập
    C->>C: Tạo state, nonce và PKCE verifier
    C->>AS: Authorization request
    AS->>U: Xác thực và xử lý consent
    U->>AS: Hoàn tất
    AS-->>C: Callback với code và state
    C->>C: Kiểm tra state, nhận diện giao dịch
    C->>AS: Token request với code và code_verifier
    AS->>AS: Kiểm tra client, redirect URI, PKCE, hạn và trạng thái code
    AS-->>C: Token response hoặc lỗi
    C->>C: Lưu kết quả một lần và tạo phiên
```

Trạng thái phía client có thể được mô hình hóa như sau:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| `PENDING` | Đã tạo authorization request, đang chờ callback. | Chấp nhận callback có `state` khớp và giao dịch chưa dùng. |
| `CALLBACK_RECEIVED` | Đã nhận callback và xác minh `state`. | Ghi nhận code cho đúng giao dịch; không xử lý callback lặp như giao dịch mới. |
| `EXCHANGING` | Một tiến trình đang gửi token request. | Ngăn các callback hoặc luồng xử lý khác đổi cùng code đồng thời. |
| `COMPLETED` | Đã nhận token response hợp lệ và hoàn tất xử lý phiên. | Callback lặp chỉ đưa người dùng về trạng thái hoàn tất; không gửi lại code. |
| `FAILED` | Giao dịch không thể hoàn tất. | Phân loại lỗi, dọn dữ liệu tạm và bắt đầu giao dịch mới khi cần. |
| `EXPIRED` | Giao dịch hoặc code đã quá hạn. | Không dùng lại code; bắt đầu authorization request mới. |

Tên trạng thái trên chỉ là mô hình triển khai gợi ý. OAuth không bắt buộc client phải dùng đúng các tên này. Điều quan trọng là mỗi giao dịch có định danh riêng, chỉ một tiến trình được đổi code, và kết quả đã hoàn tất không bị thực hiện lại khi callback xuất hiện lần nữa.

## Code hết hạn: nhận biết và phục hồi

Code có thể hết hạn khi callback bị trì hoãn, ứng dụng tạm ngừng, thiết bị mất mạng, người dùng quay lại trang cũ hoặc client xử lý callback quá chậm. Authorization server thường trả lỗi `invalid_grant` khi code không còn hợp lệ. Tuy nhiên, `invalid_grant` có thể bao gồm nhiều nguyên nhân khác nhau như code hết hạn, code đã dùng, code không hợp lệ, redirect URI không khớp hoặc điều kiện grant không còn thỏa mãn. Client không nên giả định lỗi này chỉ có một nguyên nhân.

Quy trình phục hồi an toàn:

1. Xác minh callback thuộc giao dịch hiện tại bằng `state` và giao dịch chưa được đánh dấu hoàn tất.
2. Gửi token request một lần với code, `redirect_uri` phù hợp và `code_verifier` tương ứng; confidential client xác thực theo phương thức đã đăng ký.
3. Nếu token endpoint trả `invalid_grant`, đánh dấu giao dịch thất bại hoặc hết hạn. Không gửi lại cùng code trong vòng lặp.
4. Xóa code, verifier và dữ liệu giao dịch tạm sau khi không còn cần thiết; không ghi chúng vào log.
5. Nếu người dùng vẫn muốn đăng nhập, khởi tạo authorization request mới với `state`, `nonce` và `code_verifier` mới. Authorization server sẽ cấp code mới sau khi quy trình xác thực/consent hoàn tất.

Không cần hiển thị chi tiết kỹ thuật như “authorization code đã hết hạn” nếu client không thể xác định chắc chắn nguyên nhân. Thông báo thân thiện có thể là “Phiên đăng nhập đã hết hiệu lực. Vui lòng thử đăng nhập lại.” Log nội bộ có thể ghi loại lỗi chuẩn, issuer, client và correlation ID nhưng không ghi giá trị code hay token.

Client không nên tự quyết định code hết hạn dựa trên thời gian nhận callback hoặc đồng hồ thiết bị. Code là giá trị opaque và thời hạn thuộc quyền kiểm tra của authorization server. Nếu hệ thống cần giới hạn thời gian giao dịch phía client, hãy dùng TTL riêng cho transaction state; TTL đó không thay thế thời hạn code do server quy định.

## Code đã dùng: chống replay và xử lý callback cũ

Một authorization code chỉ được đổi thành công một lần. Nếu client gửi cùng code lần thứ hai, token endpoint phải từ chối yêu cầu. Theo RFC 6749, nếu authorization code được sử dụng nhiều hơn một lần, authorization server phải từ chối yêu cầu và nên thu hồi, nếu có thể, các token đã cấp trước đó dựa trên code đó. Quy tắc này giúp phát hiện replay, nhưng cũng có nghĩa một lần retry vô tình có thể khiến token response đầu tiên mất hiệu lực.

Các nguyên nhân thường gặp khiến code bị gửi lại:

- Người dùng tải lại trang callback sau khi đã đăng nhập.
- Người dùng nhấn Back rồi Forward, hoặc mở lại URL callback từ lịch sử.
- Trình duyệt gửi callback hai lần do thao tác, tab trùng hoặc điều hướng bất thường.
- SPA gắn nhiều handler cho cùng sự kiện và cả hai cùng xử lý callback.
- Ứng dụng mobile nhận lại deep link hoặc universal link do hệ điều hành chuyển tiếp nhiều lần.
- Hai worker/process của backend cùng nhận một callback hoặc cùng xử lý một transaction.
- Client hoặc proxy tự động retry POST đến token endpoint sau timeout.

Client cần nhận diện callback lặp theo giao dịch, không chỉ dựa vào việc URL có tham số `code`. Nếu giao dịch đã ở trạng thái `COMPLETED`, callback đến sau đó không được kích hoạt token exchange lần nữa. Có thể chuyển người dùng về trang ứng dụng đã đăng nhập hoặc hiển thị trạng thái giao dịch đã hoàn tất.

Ở phía authorization server, việc đánh dấu code đã sử dụng phải được thực hiện nguyên tử. Hai token request đồng thời cho cùng code không được cùng vượt qua bước kiểm tra. Một tiến trình phải thắng và chuyển code sang trạng thái đã đổi; tiến trình còn lại phải bị từ chối. Việc chỉ đọc trạng thái rồi cập nhật sau bằng hai thao tác tách rời có thể tạo race condition khiến code được đổi nhiều lần.

## Yêu cầu lặp và timeout không rõ kết quả

Tình huống khó xử lý nhất xảy ra khi client gửi token request nhưng không nhận được phản hồi. Có thể request chưa đến authorization server; cũng có thể server đã đổi code và phát hành token, nhưng response bị mất trên đường truyền hoặc client bị ngắt kết nối trước khi lưu kết quả.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Token endpoint
    C->>AS: POST /token với authorization code
    AS->>AS: Đổi code và phát hành token
    AS--xC: Token response bị mất / timeout
    Note over C,AS: Client không biết server đã xử lý hay chưa
    C->>AS: Retry cùng code
    AS-->>C: invalid_grant vì code đã được dùng
```

Client không thể suy ra rằng timeout đồng nghĩa server chưa xử lý request. Token endpoint không cung cấp cơ chế idempotency chung được OAuth 2.0 đảm bảo cho việc đổi authorization code. Vì vậy, client không nên tự động retry cùng code theo chính sách retry HTTP thông thường.

Hướng xử lý an toàn:

1. Thiết lập timeout hợp lý và giới hạn số lần gửi token request cho mỗi transaction.
2. Không bật retry tự động cho POST token exchange ở HTTP client, proxy hoặc service mesh nếu cơ chế đó có thể gửi lại cùng body khi kết quả không rõ.
3. Nếu chắc chắn request chưa được gửi khỏi client, có thể xử lý theo trạng thái vận chuyển đã xác định. Nếu không chứng minh được, coi kết quả là không xác định và không gửi lại code một cách mù quáng.
4. Đánh dấu transaction là `OUTCOME_UNKNOWN` hoặc trạng thái tương đương để ngăn callback lặp tự động tiếp tục đổi code.
5. Khởi tạo authorization flow mới khi không thể xác nhận token response đầu tiên. Code mới, state mới, nonce mới và PKCE verifier mới tạo một giao dịch sạch.
6. Nếu nhận được token response thành công, lưu kết quả và đánh dấu transaction hoàn tất theo một thao tác bền vững nhất quán trước khi điều hướng sang trang ứng dụng.

Trong một số hệ thống, backend có thể lưu token response và trạng thái transaction trong cùng một kho dữ liệu an toàn để giảm cửa sổ lỗi giữa việc nhận token và tạo phiên. Tuy nhiên, không được lưu access token hoặc refresh token vào nơi không bảo vệ, không log response nhạy cảm và không giả định có thể khôi phục token từ authorization code đã đổi.

## Ngăn nhiều tiến trình đổi cùng một code

Ở phía client, việc chống callback lặp phải hoạt động cả khi có nhiều tab, nhiều process hoặc nhiều request đồng thời. Một cờ boolean trong bộ nhớ của một trang có thể không đủ nếu ứng dụng chạy trên nhiều instance hoặc có nhiều worker.

Một số biện pháp thường dùng:

- **Transaction ID riêng:** mỗi authorization request có một `state` khó đoán và bản ghi giao dịch riêng. Không dùng chung một state cố định cho mọi lần đăng nhập.
- **One-time consume ở callback:** sau khi xác minh state, client chuyển transaction khỏi trạng thái chờ một cách nguyên tử. Callback thứ hai cho cùng transaction không được tiếp tục.
- **Distributed lock hoặc compare-and-set:** nếu backend có nhiều instance, dùng cơ chế cập nhật có điều kiện để chỉ một instance chuyển transaction từ `CALLBACK_RECEIVED` sang `EXCHANGING`.
- **Idempotent xử lý kết quả nội bộ:** nếu transaction đã `COMPLETED`, thao tác điều hướng hoặc hiển thị kết quả có thể lặp mà không thực hiện token exchange mới.
- **Không retry ở tầng mạng:** cấu hình thư viện HTTP, gateway và proxy để tránh retry tự động token request có body chứa authorization code.
- **Ràng buộc giao dịch với trình duyệt/thiết bị:** lưu state và PKCE verifier trong ngữ cảnh phù hợp với transaction; không để một callback từ tab khác sử dụng verifier hoặc state của giao dịch không liên quan.

Đối với SPA, cần tránh để hai callback handler cùng đọc và đổi một code. Với ứng dụng mobile, cần deduplicate deep link theo transaction và xác minh state trước khi gọi token endpoint. Với backend, transaction store phải dùng thao tác nguyên tử hoặc cơ chế khóa có thời hạn, không chỉ dựa vào session variable trong một process.

## Vai trò của state, nonce và PKCE khi xử lý code

Ba cơ chế này giải quyết những rủi ro liên quan nhưng khác nhau:

| Cơ chế | Mục đích | Điều nó không thay thế |
| --- | --- | --- |
| `state` | Liên kết callback với authorization request đã khởi tạo, giúp phòng chống CSRF và nhầm lẫn transaction. | Không chứng minh code chưa bị dùng và không thay thế PKCE. |
| `nonce` | Liên kết ID token với yêu cầu OIDC cụ thể, hỗ trợ phát hiện token bị phát lại hoặc gắn nhầm transaction. | Không khóa việc đổi authorization code tại token endpoint. |
| PKCE | Ràng buộc authorization code với `code_verifier` do client tạo, giảm nguy cơ bên đánh cắp code đổi được token. | Không ngăn client tự gửi cùng code hai lần hoặc callback handler bị chạy lặp. |

Với PKCE, client tạo `code_verifier` ngẫu nhiên đủ mạnh, tính `code_challenge` bằng SHA-256 với phương thức `S256` và gửi challenge trong authorization request. Khi đổi code, client gửi verifier; authorization server xác minh verifier khớp challenge. Verifier phải được lưu gắn với transaction, không dùng chung giữa các lần đăng nhập và không ghi vào log.

`state` cần được kiểm tra trước khi xử lý code. Nếu callback có `error` thay vì `code`, client vẫn phải đối chiếu state để bảo đảm phản hồi thuộc giao dịch đã bắt đầu. Với OIDC, client xác minh `nonce` trong ID token sau khi nhận token response. Việc kiểm tra thành công state/nonce/PKCE không làm cho authorization code trở thành code có thể dùng nhiều lần.

## Các lỗi token endpoint và cách phân loại

Token endpoint thường trả lỗi OAuth theo định dạng JSON. Một số lỗi phổ biến:

| Lỗi | Ý nghĩa tổng quát | Hướng xử lý ở client |
| --- | --- | --- |
| `invalid_grant` | Grant hoặc authorization code không hợp lệ, hết hạn, đã dùng hoặc không thỏa điều kiện. | Không retry cùng code vô hạn; kiểm tra transaction và bắt đầu flow mới khi cần. |
| `invalid_client` | Xác thực client thất bại hoặc client không hợp lệ. | Kiểm tra client authentication, credential và cấu hình registration; không yêu cầu người dùng đăng nhập lại một cách máy móc. |
| `unauthorized_client` | Client không được phép dùng grant type đang yêu cầu. | Kiểm tra client registration và grant được bật. |
| `invalid_request` | Thiếu tham số, tham số trùng hoặc request không hợp lệ. | Kiểm tra định dạng token request và cấu hình redirect URI/PKCE. |
| `unsupported_grant_type` | Token endpoint không hỗ trợ grant type được gửi. | Kiểm tra `grant_type` và capability của provider. |

Không phải mọi provider đều trả thông tin chi tiết để phân biệt code hết hạn với code đã dùng. Điều này có thể giúp tránh tiết lộ thông tin nhạy cảm. Client nên xử lý `invalid_grant` theo cách an toàn, ghi nhận correlation ID và chỉ dựa vào chi tiết bổ sung khi tài liệu provider mô tả rõ.

Khi resource server trả lỗi cho access token, đó là một tầng khác. Không nhầm lỗi token exchange `invalid_grant` với lỗi API `401` hoặc `403`. Nếu token response đã thành công và access token hết hạn sau đó, client xử lý refresh token hoặc khởi tạo authorization flow mới theo chính sách; không quay lại dùng authorization code cũ.

## Bảo vệ authorization code trong callback

Authorization code thường xuất hiện trong query string của callback URL. Dù có thời hạn ngắn và dùng một lần, code vẫn là credential cần bảo vệ.

- Chỉ dùng HTTPS cho redirect URI production; không chấp nhận callback URL tùy ý hoặc wildcard quá rộng.
- Không ghi query string callback chứa `code` và `state` vào access log, analytics, crash report hoặc telemetry.
- Trang callback nên tối giản, tránh tải script, ảnh hoặc tài nguyên từ bên thứ ba trước khi xử lý xong code.
- Áp dụng `Referrer-Policy: no-referrer` phù hợp và không để URL callback bị chia sẻ qua liên kết hoặc nội dung ngoài ứng dụng.
- Sau khi đọc và xử lý tham số callback, điều hướng đến URL sạch không còn `code`/`state` trong thanh địa chỉ và lịch sử hiện tại khi nền tảng cho phép.
- Giữ code và verifier trong bộ nhớ hoặc transaction store bảo vệ, chỉ trong thời gian cần thiết; xóa sau khi hoàn tất hoặc thất bại.
- Không gửi code đến API nghiệp vụ; code chỉ được gửi đến token endpoint đúng issuer.

Nếu callback URL bị mở lại từ lịch sử, client phải nhận ra transaction đã dùng hoặc hết hạn. Không dựa vào việc người dùng có thể nhìn thấy code trong thanh địa chỉ để quyết định code còn hợp lệ.

## Khác biệt theo loại ứng dụng

| Loại ứng dụng | Tình huống lặp thường gặp | Cách bảo vệ phù hợp |
| --- | --- | --- |
| **Web có backend** | Người dùng refresh callback; reverse proxy chuyển tiếp request lặp; nhiều instance backend xử lý cùng session. | Lưu transaction server-side; dùng cập nhật nguyên tử/lock; tắt retry token exchange; sau khi hoàn tất chuyển sang URL sạch. |
| **SPA** | Nhiều callback handler, reload trang, router xử lý URL nhiều lần hoặc nhiều tab dùng chung state. | Dùng Authorization Code + PKCE; transaction state gắn với tab/giao dịch; chỉ một handler consume state; dọn query URL sau xử lý. |
| **Ứng dụng mobile native** | Hệ điều hành chuyển tiếp deep link lặp, ứng dụng được khôi phục từ background hoặc hai instance callback. | Dùng trình duyệt hệ thống, PKCE, claimed HTTPS link/app link khi phù hợp; deduplicate theo transaction và lưu trạng thái an toàn. |
| **Dịch vụ/backend trung gian** | Queue redelivery, worker retry, gateway retry hoặc timeout khi token endpoint đã xử lý. | Đánh dấu giao dịch một lần trước khi gửi; không retry mù quáng; dùng trạng thái `OUTCOME_UNKNOWN` và flow mới khi không xác định được kết quả. |

Public client như SPA và mobile không thể giữ client secret dùng chung. PKCE là cơ chế ràng buộc code quan trọng với các client này. Confidential client vẫn nên dùng PKCE; client authentication bổ sung một lớp bảo vệ, không loại bỏ nguy cơ callback lặp hoặc code replay.

## Tình huống thực tế: callback bị tải lại sau đăng nhập

Một nhân viên đăng nhập vào cổng quản lý đơn hàng. Trình duyệt được chuyển về `https://app.example.com/callback?code=...&state=...`. Client kiểm tra state, gửi code cùng verifier đến token endpoint và nhận token response thành công. Client lưu phiên rồi điều hướng sang trang đơn hàng.

Sau đó người dùng nhấn nút Reload khi trình duyệt vẫn còn hiển thị URL callback do ứng dụng chưa xóa query string. Nếu callback handler chạy lại và gửi cùng code, authorization server sẽ từ chối vì code đã được đổi. Nếu server phát hiện code được dùng lại, nó có thể thu hồi token đã phát hành trước đó theo cơ chế được mô tả trong RFC 6749.

Thiết kế đúng là client đánh dấu transaction đã hoàn tất trước khi chuyển trang, xóa tham số callback khỏi URL, và khi callback cũ xuất hiện lại thì chỉ đưa người dùng về phiên đã tạo hoặc bắt đầu đăng nhập mới nếu phiên không còn hợp lệ. Client không gửi lại code cũ.

## Tình huống thực tế: timeout khi đổi code

Một ứng dụng mobile gửi token request qua mạng di động. Authorization server đã xử lý code và phát hành token nhưng response không đến thiết bị do mạng mất kết nối. Ứng dụng không biết code đã được đổi hay chưa.

Nếu ứng dụng retry cùng code, token endpoint có thể trả `invalid_grant`; tùy khả năng phát hiện replay, token đã phát hành ở lần đầu có thể bị thu hồi. Ứng dụng nên đánh dấu giao dịch có kết quả không xác định, không retry tự động, rồi khởi tạo authorization request mới bằng trình duyệt hệ thống với state, nonce và verifier mới. Người dùng có thể được xác thực lại hoặc provider có thể dùng phiên SSO hiện có để hoàn tất nhanh hơn.

## Bảng kiểm kiểm thử

Khi kiểm thử Authorization Code Flow, cần xác nhận ít nhất các trường hợp sau:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Code hợp lệ được đổi lần đầu | Token endpoint trả token theo grant được cấp; client xác minh ID token nếu dùng OIDC. |
| Code đã quá hạn | Token endpoint từ chối; client không retry code và khởi tạo flow mới nếu cần. |
| Code đã đổi thành công rồi gửi lại | Lần thứ hai bị từ chối; client không tạo phiên mới từ callback lặp. |
| Hai request đổi cùng code đến đồng thời | Chỉ một request được xử lý thành công; request còn lại bị từ chối. |
| `state` không khớp hoặc không tồn tại | Client từ chối callback và không gửi code đến token endpoint. |
| `code_verifier` sai | Authorization server từ chối việc đổi code. |
| `redirect_uri` không khớp | Authorization server từ chối token request theo quy tắc OAuth. |
| Token request timeout, kết quả không rõ | Client không retry mù quáng cùng code; transaction được đánh dấu không xác định và xử lý phục hồi an toàn. |
| Callback lặp sau khi transaction hoàn tất | Client không gọi token endpoint lần nữa; chuyển đến trạng thái ứng dụng đã hoàn tất. |
| Client authentication sai | Client phân loại lỗi cấu hình, không nhầm thành lỗi thông tin đăng nhập người dùng. |
| Người dùng từ chối consent | Client xác minh state của callback lỗi và hiển thị trạng thái phù hợp; không cố đổi code không tồn tại. |

Kiểm thử race condition cần tạo hai yêu cầu đổi code đồng thời và xác minh chỉ một yêu cầu có thể tiêu thụ code. Kiểm thử timeout nên mô phỏng trường hợp server đã xử lý request nhưng response bị bỏ, vì đây là trường hợp dễ dẫn đến retry nguy hiểm nhất.

## Những lỗi triển khai thường gặp

- **Retry cùng authorization code khi gặp timeout.** Client không biết server đã xử lý hay chưa; retry có thể kích hoạt phát hiện replay và làm token đầu tiên bị thu hồi. Dùng flow mới nếu kết quả không thể xác định.
- **Cho phép callback handler chạy nhiều lần.** Dùng transaction state one-time và khóa/cập nhật nguyên tử để chỉ một tiến trình đổi code.
- **Coi `invalid_grant` luôn có nghĩa code hết hạn.** Lỗi có thể do code đã dùng, sai client, sai redirect URI hoặc grant không hợp lệ. Phân loại theo hợp đồng nhưng không suy đoán từ mã lỗi chung.
- **Không ràng buộc code với PKCE.** Dùng Authorization Code + PKCE với `S256`, kể cả khi client có khả năng xác thực riêng.
- **Bỏ qua `state` vì đã có PKCE.** State vẫn cần để liên kết callback với giao dịch và phòng chống CSRF/login mix-up.
- **Dùng lại state, nonce hoặc verifier cho nhiều lần đăng nhập.** Mỗi authorization request cần bộ giá trị mới, ngẫu nhiên và gắn với transaction tương ứng.
- **Ghi code hoặc token vào log.** Che dữ liệu nhạy cảm và giới hạn log callback/query string.
- **Cho rằng callback lặp chỉ là lỗi giao diện.** Nó có thể dẫn đến code replay và thu hồi token đã phát hành; phải xử lý ở cả client và authorization server.
- **Để proxy hoặc thư viện HTTP tự retry token POST.** Kiểm tra cấu hình retry xuyên suốt client, gateway và service mesh.

Khi code hết hạn hoặc đã được dùng, client nên kết thúc transaction hiện tại và tạo một authorization request mới nếu người dùng vẫn cần đăng nhập. Khi kết quả token exchange không rõ do timeout, hãy coi đó là trạng thái không xác định, tránh gửi lại code cũ và khôi phục bằng flow mới. Authorization server phải thực thi tính dùng một lần một cách nguyên tử; client phải xác minh state, dùng PKCE và chống callback lặp. Các biện pháp này giữ cho Authorization Code Flow an toàn và ổn định trên web, mobile lẫn dịch vụ.
