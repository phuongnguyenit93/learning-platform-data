# Vì sao state, nonce và PKCE có vai trò khác nhau

Trong OAuth 2.0 và OpenID Connect (OIDC), `state`, `nonce` và Proof Key for Code Exchange (PKCE) đều tham gia bảo vệ luồng đăng nhập hoặc ủy quyền, nhưng chúng giải quyết những rủi ro khác nhau. `state` liên kết callback với giao dịch mà client đã khởi tạo; `nonce` liên kết ID token với yêu cầu xác thực OIDC cụ thể; PKCE ràng buộc authorization code với client đang giữ `code_verifier`.

Ba cơ chế thường được dùng cùng nhau trong Authorization Code Flow có OIDC. Chúng không thay thế lẫn nhau: một callback có `state` hợp lệ vẫn có thể chứa code bị đánh cắp; PKCE không xác minh ID token thuộc yêu cầu xác thực nào; `nonce` không chứng minh bên đổi authorization code nắm giữ verifier. Hiểu đúng từng vai trò giúp ứng dụng web, SPA, mobile và desktop phòng chống giả mạo callback, chặn code interception và phát hiện ID token bị phát lại.

## 1. Ba cơ chế bảo vệ ba ranh giới khác nhau

| Cơ chế | Giá trị được trao đổi | Client kiểm tra ở đâu? | Mục tiêu chính |
|---|---|---|---|
| `state` | Client gửi trong authorization request; authorization server trả lại trong callback thành công hoặc lỗi. | Callback endpoint, trước khi xử lý `code` hoặc `error`. | Liên kết phản hồi với giao dịch đang chờ, giúp chống giả mạo callback và login CSRF. |
| `nonce` | Client gửi trong Authentication Request OIDC; OP đưa lại vào claim của ID token. | Sau khi nhận token, trong bước xác minh ID token. | Liên kết ID token với yêu cầu xác thực cụ thể, giảm nguy cơ phát lại hoặc tráo ID token. |
| PKCE | Client tạo `code_verifier`, gửi `code_challenge` trong authorization request và gửi verifier tại token endpoint. | Authorization server kiểm tra khi đổi authorization code. | Chứng minh bên đổi code nắm giữ verifier gắn với yêu cầu ban đầu, chống code interception và code injection. |

Có thể nhớ ngắn gọn:

- `state`: “Phản hồi này có thuộc giao dịch mà trình duyệt/ứng dụng của tôi vừa khởi tạo không?”
- `nonce`: “ID token này có được phát hành cho đúng yêu cầu xác thực đang chờ không?”
- PKCE: “Bên đang đổi authorization code có giữ bí mật được tạo khi khởi tạo yêu cầu không?”

`state` và `nonce` là các giá trị ngẫu nhiên do client tạo. `code_verifier` là bí mật tạm thời của giao dịch; `code_challenge` là giá trị dẫn xuất được gửi cho authorization server. Những giá trị này cần được tạo bằng bộ sinh số ngẫu nhiên mật mã, gắn với đúng giao dịch và loại bỏ sau khi hoàn tất hoặc hết hạn.

## 2. State: liên kết callback với giao dịch đã khởi tạo

`state` là tham số do client tạo trước khi chuyển người dùng đến authorization endpoint. Client lưu giá trị đó trong giao dịch đang chờ, gửi nó trong authorization request và yêu cầu authorization server trả lại đúng giá trị trong callback. Khi callback đến, client tìm giao dịch tương ứng và so sánh `state` nhận được với giá trị đã lưu.

Ví dụ yêu cầu:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20orders.read&
  state=RANDOM_STATE_VALUE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Callback thành công hoặc lỗi có thể trả lại `state`:

```text
https://app.example.com/oauth/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE_VALUE
```

Hoặc khi người dùng từ chối:

```text
https://app.example.com/oauth/callback?error=access_denied&state=RANDOM_STATE_VALUE
```

Client cần kiểm tra state trong cả hai trường hợp. Nếu client đã gửi state mà callback thiếu, sai hoặc không tìm thấy giao dịch đang chờ, phải từ chối phản hồi. Không được tiếp tục đổi code chỉ vì callback có một `code` trông hợp lệ.

### State chống điều gì?

Một rủi ro phổ biến là login CSRF. Kẻ tấn công có thể khởi tạo đăng nhập bằng tài khoản của chính mình, lấy phản hồi OAuth rồi tìm cách khiến trình duyệt của nạn nhân gửi phản hồi đó đến ứng dụng. Nếu ứng dụng không ràng buộc callback với giao dịch do chính trình duyệt nạn nhân khởi tạo, nạn nhân có thể vô tình đăng nhập vào tài khoản của kẻ tấn công. State ngẫu nhiên và được gắn với phiên/giao dịch của trình duyệt giúp phát hiện callback không thuộc yêu cầu đang chờ.

State cũng giúp phân biệt nhiều lần đăng nhập đồng thời, nhiều tab hoặc nhiều cửa sổ. Mỗi giao dịch nên có state riêng; không dùng một state toàn cục có thể bị lần đăng nhập khác ghi đè.

### Lưu và kiểm tra state

- Tạo state đủ dài và khó đoán bằng bộ sinh số ngẫu nhiên mật mã.
- Gắn state với phiên trình duyệt hoặc transaction ID phía máy chủ; không chỉ dựa vào giá trị do callback gửi đến.
- Lưu thời hạn, issuer dự kiến, redirect URI và trạng thái đã sử dụng cùng giao dịch.
- So sánh chính xác giá trị nhận được; từ chối khi thiếu, sai, hết hạn hoặc đã dùng.
- Tiêu thụ giao dịch một lần theo cách nguyên tử để hai callback đồng thời không cùng được xử lý.
- Không dùng state như một URL chuyển hướng tùy ý. Nếu cần lưu trang đích sau đăng nhập, lưu đích trong dữ liệu giao dịch phía máy chủ hoặc chỉ chấp nhận đường dẫn nội bộ theo allowlist.

State thường xuất hiện trong callback URL, do đó không nên coi nó là bí mật có thể thay thế session credential. Nó cần khó đoán và được ràng buộc với giao dịch, nhưng không phải access token hay bằng chứng xác thực người dùng. Tránh ghi state vào log cùng các dữ liệu nhạy cảm khác.

## 3. Nonce: liên kết ID token với yêu cầu xác thực OIDC

`nonce` là giá trị client tạo và gửi trong Authentication Request của OIDC. Nếu yêu cầu có nonce, OP phải đưa đúng giá trị đó vào claim `nonce` của ID token được phát hành cho yêu cầu. Sau khi nhận ID token, client xác minh chữ ký và các claim chuẩn, đồng thời so sánh claim `nonce` với giá trị đã lưu cho giao dịch.

Ví dụ yêu cầu OIDC:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_STATE_VALUE&
  nonce=RANDOM_NONCE_VALUE&
  code_challenge=BASE64URL_SHA256_VERIFIER&
  code_challenge_method=S256
```

Sau khi đổi code, ID token có thể chứa:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "orders-web",
  "exp": 1796400000,
  "iat": 1796396400,
  "nonce": "RANDOM_NONCE_VALUE"
}
```

Các giá trị trên chỉ là dữ liệu minh họa. Client phải kiểm tra nonce trong ID token khớp chính xác với nonce của giao dịch đang chờ. Nếu không khớp, thiếu trong trường hợp yêu cầu đã gửi nonce, hoặc giao dịch đã hết hạn/được sử dụng, client phải từ chối ID token và không tạo phiên đăng nhập.

### Nonce chống điều gì?

Nonce ràng buộc ID token với một Authentication Request cụ thể. Nếu kẻ tấn công cố đưa một ID token cũ hoặc token được phát hành cho giao dịch khác vào callback hiện tại, nonce không khớp sẽ giúp client phát hiện việc tráo hoặc phát lại token.

Nonce không thay thế xác minh chữ ký, issuer, audience hay thời hạn. Một ID token có nonce đúng nhưng chữ ký không hợp lệ vẫn phải bị từ chối. Ngược lại, chữ ký hợp lệ không chứng minh ID token thuộc giao dịch đang chờ nếu nonce không được kiểm tra.

Nonce là cơ chế của OIDC vì nó ràng buộc ID token. Một luồng OAuth 2.0 thuần túy không phát hành ID token thì không dùng nonce theo mục đích này. Quy tắc bắt buộc của claim nonce phụ thuộc yêu cầu và luồng OIDC: khi client gửi nonce, ID token phải chứa và khớp giá trị đó; client nên tạo nonce mới cho từng yêu cầu xác thực.

## 4. PKCE: ràng buộc authorization code với người khởi tạo

PKCE được định nghĩa trong RFC 7636. Client tạo một chuỗi bí mật tạm thời gọi là `code_verifier`, sau đó dẫn xuất `code_challenge` và gửi challenge trong authorization request. Khi nhận authorization code, client gửi code cùng verifier đến token endpoint. Authorization server tính lại challenge từ verifier và chỉ đổi code nếu kết quả khớp với challenge đã lưu cho code đó.

Với phương thức `S256`:

```text
code_verifier  = RANDOM_HIGH_ENTROPY_STRING
code_challenge = BASE64URL_WITHOUT_PADDING(SHA256(code_verifier))
code_challenge_method = S256
```

`code_verifier` cần được tạo ngẫu nhiên bằng bộ sinh mật mã; theo RFC 7636, chuỗi verifier có độ dài từ 43 đến 128 ký tự và sử dụng tập ký tự unreserved được quy định. `code_challenge` không phải bí mật; nó được gửi trong authorization request. Verifier phải được giữ lại để dùng tại token endpoint và không được gửi qua trình duyệt trong callback.

Ví dụ đổi code:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
client_id=orders-web&
code_verifier=ORIGINAL_CODE_VERIFIER
```

Confidential client còn xác thực chính nó theo phương thức đã đăng ký; public client không gửi client secret nhúng trong ứng dụng. PKCE được khuyến nghị cho cả public và confidential client khi dùng Authorization Code Flow. Nên sử dụng `S256`; không chọn `plain` khi có thể dùng `S256`.

### PKCE chống điều gì?

Giả sử kẻ tấn công chặn được authorization code trong redirect, chẳng hạn một ứng dụng khác chiếm custom URI scheme trên thiết bị mobile. Nếu không có PKCE, kẻ tấn công có thể thử đổi code tại token endpoint. Với PKCE, authorization server yêu cầu verifier tương ứng. Ứng dụng chặn code không có verifier nên không thể đổi code thành token.

PKCE cũng giúp chống code injection: code bị đưa vào giao dịch khác không đổi được nếu không có verifier đã tạo cho giao dịch đó. Mỗi authorization code phải được gắn với challenge của chính yêu cầu ban đầu.

PKCE không bảo vệ token sau khi token đã được phát hành và không ngăn mã độc chạy bên trong chính client lấy được verifier hoặc token. Vì vậy vẫn cần chống XSS, bảo vệ bộ nhớ/kho lưu trữ, bảo vệ callback và hạn chế quyền token.

## 5. Vì sao không thể dùng một cơ chế thay cho hai cơ chế còn lại?

Ba cơ chế kiểm tra các đối tượng khác nhau và ở các thời điểm khác nhau:

| Tình huống | `state` | `nonce` | PKCE |
|---|---|---|---|
| Callback giả mạo không thuộc giao dịch đang chờ | Kiểm tra và từ chối khi state không khớp. | Không phải cơ chế chính để kiểm tra callback. | Có thể ngăn đổi code nếu không có verifier, nhưng không thay thế việc liên kết callback với phiên/giao dịch. |
| Authorization code bị chặn trên redirect | Không chứng minh bên đổi code có verifier. | Không bảo vệ việc đổi code. | Ngăn bên chặn code đổi code nếu không có verifier. |
| ID token cũ bị đưa vào giao dịch OIDC mới | Không kiểm tra claim nonce trong ID token. | Phát hiện khi nonce không khớp giao dịch hiện tại. | Không xác minh ID token thuộc yêu cầu nào. |
| Client có nhiều tab đăng nhập đồng thời | Phân biệt từng callback bằng transaction state. | Phân biệt từng ID token nếu nonce riêng cho từng giao dịch. | Mỗi code gắn với verifier riêng. |
| Access token bị đánh cắp sau khi phát hành | Không ngăn sử dụng token. | Không ngăn sử dụng token. | Không ngăn sử dụng token. Cần bảo vệ token, giới hạn quyền và cơ chế thu hồi. |

Trong một số profile OAuth hiện đại, PKCE có thể góp phần bảo vệ khỏi CSRF nếu client triển khai và kiểm tra đúng ràng buộc giao dịch. Tuy vậy, state vẫn hữu ích để liên kết callback với trạng thái ứng dụng, quản lý nhiều giao dịch và hỗ trợ các kiểm tra bổ sung. Client không nên bỏ state chỉ vì đã bật PKCE nếu chưa có thiết kế bảo vệ CSRF và transaction correlation tương đương được xác định rõ.

## 6. Kết hợp state, nonce và PKCE trong Authorization Code Flow với OIDC

Một giao dịch đăng nhập có thể diễn ra theo trình tự sau:

1. Client tạo `state`, `nonce` và `code_verifier` bằng bộ sinh số ngẫu nhiên mật mã; dẫn xuất `code_challenge` bằng `S256`.
2. Client lưu state, nonce, verifier, issuer dự kiến, redirect URI và thời hạn trong transaction riêng.
3. Client chuyển user-agent đến authorization endpoint với `response_type=code`, `scope` chứa `openid`, `state`, `nonce`, `code_challenge` và `code_challenge_method=S256`.
4. OP xác thực người dùng, xử lý consent và trả callback chứa `code` hoặc `error`, cùng `state` và có thể có `iss`.
5. Client kiểm tra callback thuộc đúng giao dịch: state phải khớp, giao dịch chưa hết hạn/chưa dùng và issuer phải khớp khi được hỗ trợ hoặc yêu cầu.
6. Nếu có lỗi, client kết thúc giao dịch, xóa verifier/nonce và không gọi token endpoint.
7. Nếu thành công, client gửi code và verifier đến token endpoint, dùng đúng redirect URI; confidential client xác thực theo phương thức đã đăng ký.
8. OP xác minh PKCE và các ràng buộc code rồi phát hành token.
9. Client xác minh chữ ký, issuer, audience, thời hạn và nonce trong ID token. Chỉ sau khi xác minh thành công mới tạo phiên đăng nhập.
10. Client xóa dữ liệu giao dịch đã dùng và không chấp nhận callback hoặc token được phát lại.

```mermaid
sequenceDiagram
    participant C as Client
    participant U as Browser / User-Agent
    participant OP as Authorization Server / OP
    C->>C: Tạo state, nonce, code_verifier
    C->>C: Tính code_challenge = S256(verifier)
    C->>C: Lưu transaction đang chờ
    C->>U: Redirect đến authorization endpoint
    U->>OP: Authorization request + state/nonce/challenge
    OP-->>U: Xác thực và consent
    OP->>U: Redirect callback với code hoặc error + state
    U->>C: Callback
    C->>C: Kiểm tra state và issuer
    alt Có error
        C->>C: Kết thúc transaction, xóa verifier/nonce
    else Có code
        C->>OP: Token request + code_verifier
        OP->>OP: Kiểm tra PKCE và authorization code
        OP-->>C: Access token + ID token
        C->>C: Xác minh ID token và nonce
        C->>C: Tạo phiên ứng dụng
    end
```

Sơ đồ thể hiện chức năng của từng giá trị: state được kiểm tra ở callback; PKCE được kiểm tra tại token endpoint; nonce được kiểm tra trong ID token sau khi nhận token. Đây là lý do chúng bổ sung cho nhau.

## 7. Áp dụng cho web, SPA và ứng dụng native

### Website có backend

Backend thường là confidential client. Nó tạo state, nonce và verifier phía máy chủ, lưu transaction gắn với phiên trình duyệt rồi chuyển hướng trình duyệt đến OP. Khi callback về backend, máy chủ kiểm tra state và issuer, đổi code bằng verifier, xác minh ID token và tạo phiên ứng dụng. Trình duyệt thường chỉ giữ cookie phiên có `Secure`, `HttpOnly` và `SameSite` phù hợp; token và verifier được giữ phía máy chủ.

Cookie phiên cần được thiết kế phù hợp với callback cross-site. Nếu cookie không được gửi trong callback do chính sách SameSite, ứng dụng phải chọn cơ chế tương quan giao dịch an toàn tương thích với response mode và kiến trúc. Không tắt các thuộc tính bảo vệ cookie một cách rộng rãi chỉ để callback hoạt động.

### SPA chạy trong trình duyệt

SPA là public client. Mã JavaScript có thể bị người dùng kiểm tra và có thể bị ảnh hưởng bởi XSS, vì vậy không nhúng client secret. SPA dùng Authorization Code Flow với PKCE; lưu transaction state, nonce và verifier theo từng lần đăng nhập; kiểm tra state trước khi đổi code và nonce khi xác minh ID token.

Không lưu verifier hoặc token ở nơi script không tin cậy có thể đọc. Dùng bộ nhớ tạm theo vòng đời giao dịch có thể giảm thời gian tồn tại, nhưng không chống được mã độc đang chạy trong cùng origin. BFF là lựa chọn kiến trúc để giữ token phía máy chủ và chỉ dùng cookie phiên ở trình duyệt.

### Ứng dụng mobile và desktop

Ứng dụng native là public client và nên mở trang xác thực bằng trình duyệt hệ thống hoặc external user-agent. Ứng dụng tạo verifier và challenge trước khi chuyển sang trình duyệt, sau đó nhận callback qua redirect URI đã đăng ký. PKCE đặc biệt quan trọng nếu ứng dụng khác có thể chặn custom URI scheme. Ưu tiên claimed HTTPS link/app link được hệ điều hành xác nhận quyền sở hữu khi nền tảng hỗ trợ.

Ứng dụng phải gắn callback với transaction đang chờ, kiểm tra state, đổi code bằng verifier và xác minh nonce nếu dùng OIDC. Không nhúng client secret trong gói cài đặt; không dùng embedded webview do ứng dụng tự kiểm soát để thu thập thông tin đăng nhập.

## 8. Các lỗi triển khai thường gặp

- **Dùng chung một giá trị cho state, nonce và verifier:** làm mất ranh giới giữa ba cơ chế và có thể khiến một lỗi triển khai vô hiệu hóa nhiều lớp bảo vệ. Tạo giá trị độc lập cho từng mục đích và giao dịch.
- **State cố định hoặc dễ đoán:** kẻ tấn công có thể tạo callback giả phù hợp. Dùng bộ sinh ngẫu nhiên mật mã và state riêng từng transaction.
- **Không kiểm tra state trong callback lỗi:** phản hồi từ chối giả mạo có thể làm thay đổi trạng thái đăng nhập hoặc gây gián đoạn. Kiểm tra state cả với `code` và `error`.
- **Không kiểm tra nonce trong ID token:** token từ giao dịch cũ hoặc giao dịch khác có thể bị chấp nhận. So khớp nonce trước khi tạo phiên.
- **Để lộ code_verifier:** kẻ tấn công có thể đổi authorization code bị chặn. Giữ verifier phía client, không gửi qua URL, callback hoặc log.
- **Dùng PKCE `plain` không cần thiết:** challenge bằng verifier làm lộ verifier ngay trong authorization request. Dùng `S256`.
- **Không ràng buộc verifier với đúng code:** verifier từ một transaction không được dùng để đổi code của transaction khác. Lưu transaction độc lập và để authorization server kiểm tra challenge.
- **Bỏ qua kiểm tra issuer khi hỗ trợ nhiều OP:** client có thể gửi code đến token endpoint sai. Lưu issuer dự kiến và kiểm tra `iss` phản hồi theo RFC 9207 hoặc dùng redirect URI riêng cho từng issuer.
- **Tin rằng PKCE chống mọi XSS:** mã độc trong cùng client có thể lấy verifier hoặc token. Vẫn phải phòng XSS, bảo vệ token và giới hạn quyền.
- **Không xóa transaction sau khi xử lý:** callback có thể được phát lại hoặc dữ liệu tạm bị sử dụng nhầm. Tiêu thụ transaction một lần, áp dụng TTL và xóa dữ liệu sau thành công/lỗi.

## 9. Checklist triển khai

Trước khi đưa Authorization Code Flow vào môi trường thật, hãy xác nhận:

1. `state`, `nonce` và `code_verifier` được tạo bằng bộ sinh số ngẫu nhiên mật mã và độc lập với nhau.
2. Mỗi lần đăng nhập có transaction riêng, lưu state, nonce, verifier, issuer dự kiến, redirect URI và thời hạn.
3. `state` được gửi trong authorization request và kiểm tra chính xác ở mọi callback, kể cả callback chứa `error`.
4. `nonce` được gửi trong OIDC Authentication Request và được so khớp với claim `nonce` trong ID token khi đã yêu cầu.
5. PKCE dùng `S256`; verifier chỉ được gửi đến token endpoint cùng authorization code tương ứng.
6. Authorization server bắt buộc kiểm tra PKCE và từ chối code khi challenge/verifier không khớp.
7. Callback xác minh issuer khi hỗ trợ hoặc yêu cầu, kiểm tra redirect URI và từ chối tham số trùng lặp/malformed.
8. Authorization code chỉ được đổi một lần; transaction được tiêu thụ nguyên tử và có thời hạn ngắn.
9. ID token được xác minh chữ ký, issuer, audience, thời hạn và nonce trước khi tạo phiên.
10. Không ghi state, nonce, verifier, authorization code hoặc token vào log; có biện pháp chống XSS và bảo vệ kho lưu trữ.
11. Kiểm thử state sai/thiếu, nonce sai, PKCE mismatch, code bị phát lại, callback lỗi, nhiều tab và issuer không khớp.

`state`, `nonce` và PKCE bảo vệ ba mắt xích khác nhau của quy trình: callback, ID token và việc đổi authorization code. Khi tạo và kiểm tra từng giá trị đúng thời điểm, client có thể liên kết phản hồi với giao dịch của mình, xác minh ID token thuộc yêu cầu xác thực đang chờ và ngăn bên chặn code đổi code thành token. Các cơ chế này cần đi cùng xác minh token, bảo vệ phiên và phòng chống XSS để tạo thành một luồng OAuth 2.0/OIDC an toàn.
