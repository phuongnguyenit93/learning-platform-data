# Replay surface

Replay là kiểu tấn công trong đó một thông điệp, credential hoặc yêu cầu hợp lệ đã được ghi nhận trước đó bị gửi lại để lặp lại quyền truy cập hay tác động. Ví dụ, kẻ tấn công lấy được session cookie rồi gửi lại trong một request mới; một mã OTP đã được sử dụng bị gửi lần nữa; một webhook hợp lệ được phát lại để tạo lại giao dịch; hoặc một authorization code đã hoàn tất luồng đăng nhập bị dùng lại.

Trong quản lý session và token, replay surface là tập hợp những điểm mà hệ thống chấp nhận lại một bằng chứng xác thực hoặc một yêu cầu đã từng được phát ra. Bề mặt này có thể xuất hiện ở cookie phiên, access token, refresh token, mã MFA, liên kết khôi phục tài khoản, OAuth/OIDC callback, API request được ký, webhook và hàng đợi sự kiện. Mỗi loại có vòng đời, cách xác minh và cửa sổ replay khác nhau.

Mã hóa đường truyền giúp bảo vệ dữ liệu khi truyền, nhưng không tự ngăn việc phát lại một credential đã bị đánh cắp từ browser, log, thiết bị hoặc hệ thống trung gian. Token có thời hạn ngắn cũng vẫn có thể bị dùng lại trong thời hạn đó nếu hệ thống không có cơ chế ràng buộc người gửi, tiêu thụ một lần hoặc phát hiện replay. Vì vậy, cần thiết kế bảo vệ theo từng loại thông điệp và từng hành động.

Bài học này hướng dẫn cách nhận diện replay surface, xác định điều gì có thể bị phát lại, thiết kế nonce và timestamp, kiểm soát token một lần, xoay vòng refresh token, dùng sender-constrained token, bảo vệ webhook và API, xử lý retry an toàn, giám sát và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích replay attack và phân biệt replay với retry hợp lệ, credential stuffing hoặc CSRF.
- Lập danh sách session, token, challenge, code và request có thể bị phát lại.
- Xác định cửa sổ thời gian, phạm vi quyền và tác động của từng loại replay.
- Thiết kế one-time use, nonce, timestamp, jti, sequence number và replay cache.
- Bảo vệ refresh token bằng rotation và phát hiện reuse.
- Áp dụng sender-constrained token như DPoP hoặc mutual TLS khi phù hợp.
- Bảo vệ OTP, WebAuthn challenge, OAuth/OIDC và liên kết khôi phục.
- Thiết kế xác minh chữ ký và chống replay cho webhook cùng API request.
- Phân biệt idempotency với xác thực và chống replay.
- Xây dựng log, cảnh báo và kịch bản kiểm thử có thể truy vết.

## 1. Replay attack là gì?

Replay attack xảy ra khi một tác nhân thu thập được một thông điệp hoặc bằng chứng từng được hệ thống chấp nhận rồi gửi lại nó trong một ngữ cảnh khác hoặc tại thời điểm khác. Nếu server chỉ xác minh rằng chữ ký, token hoặc mã xác thực hợp lệ mà không kiểm tra tính mới, trạng thái sử dụng hay người gửi, thông điệp cũ có thể được chấp nhận lần nữa.

Ví dụ:

- Người dùng đăng nhập trên máy công cộng. Session cookie bị sao chép và được gửi lại từ một thiết bị khác.
- Mã OTP hợp lệ được quan sát trong thời gian còn hiệu lực và được gửi lại sau khi người dùng đã xác minh.
- Refresh token cũ được dùng lại sau khi đã đổi sang refresh token mới.
- Một webhook thanh toán hợp lệ bị phát lại để kích hoạt xử lý trùng.
- Một API request ký số có timestamp cũ được gửi lại để lặp lại thao tác.
- Một liên kết reset mật khẩu đã sử dụng vẫn được server chấp nhận.

Replay không nhất thiết cần phá mật mã. Nếu một bearer token là hợp lệ, người có token có thể sử dụng nó như người sở hữu ban đầu cho tới khi token hết hạn hoặc bị thu hồi. Điểm yếu thường nằm ở vòng đời và ngữ cảnh chấp nhận thông điệp.

### 1.1. Phân biệt replay với các tình huống gần giống

| Tình huống | Bản chất | Câu hỏi kiểm soát |
|---|---|---|
| Replay attack | Gửi lại thông điệp hoặc credential đã được chấp nhận | Server có nhận ra thông điệp đã dùng hoặc đã cũ không? |
| Retry hợp lệ | Client gửi lại do timeout hoặc không nhận được phản hồi | Thao tác có an toàn khi được thực hiện nhiều lần không? |
| Credential stuffing | Thử cặp username/password bị lộ từ nơi khác | Có phát hiện đăng nhập tự động và credential tái sử dụng không? |
| Brute force | Thử nhiều giá trị credential để đoán đúng | Có rate limit và kiểm soát thử sai không? |
| CSRF | Trình duyệt gửi request ngoài ý muốn nhưng mang cookie hợp lệ | Request có được ràng buộc với ý định của người dùng không? |
| Duplicate delivery | Hệ thống hàng đợi hoặc webhook gửi cùng event nhiều lần | Consumer có xử lý idempotent không? |

Một retry có thể trông giống replay ở tầng mạng. Hệ thống cần phân biệt bằng request ID, idempotency key, trạng thái giao dịch và chính sách cho phép gửi lại. Không nên chặn mọi request trùng một cách mù quáng vì có thể làm hỏng retry hợp lệ hoặc tạo kết quả không nhất quán.

## 2. Xác định replay surface

Hãy kiểm kê mọi loại dữ liệu có thể chứng minh danh tính, cấp quyền hoặc kích hoạt hành động. Với mỗi loại, ghi nhận nguồn phát hành, nơi lưu, nơi xác minh, thời hạn và cách tiêu thụ.

| Thành phần | Ví dụ thông điệp có thể bị phát lại | Hậu quả có thể xảy ra |
|---|---|---|
| Session cookie | Cookie chứa session ID | Chiếm phiên và truy cập như người dùng |
| Access token | Bearer token gửi tới API | Gọi API trong scope và thời hạn của token |
| Refresh token | Token dùng để lấy access token mới | Duy trì hoặc mở rộng khả năng truy cập |
| Remember-me token | Token duy trì đăng nhập | Tạo phiên mới mà không cần nhập lại mật khẩu |
| OTP/TOTP | Mã xác minh một lần hoặc theo thời gian | Xác minh lại MFA trong cửa sổ hợp lệ |
| WebAuthn challenge | Challenge đã được ký | Replay nếu challenge không được ràng buộc và tiêu thụ đúng cách |
| OAuth authorization code | Code từ authorization server | Hoàn tất lại luồng cấp token nếu code không được dùng một lần |
| OIDC ID token | Token xác nhận đăng nhập | Gắn lại phiên nếu nonce, issuer hoặc audience không được kiểm tra |
| Password reset/magic link | Token trong liên kết email | Đổi mật khẩu hoặc đăng nhập lại |
| Signed API request | Request body, timestamp và chữ ký | Lặp lại thao tác đã ký |
| Webhook | Event payload cùng chữ ký | Xử lý lại sự kiện hoặc giao dịch |
| Queue/event message | Message ID và payload | Thực hiện lại tác động ở consumer |
| TLS 1.3 early data | Request gửi trong 0-RTT | Một số request có thể bị replay ở tầng transport |

Không phải mọi thành phần đều cần cùng một giải pháp. Session cookie cần bảo vệ bearer credential và thu hồi phiên; OTP cần kiểm soát sử dụng một lần; signed request cần timestamp, nonce và xác minh chữ ký; webhook cần event identity và xử lý trùng; queue consumer cần tính idempotent.

### 2.1. Các trường cần ghi trong inventory

Với mỗi replay surface, nên ghi:

- Asset ID, endpoint hoặc dịch vụ liên quan.
- Loại credential hoặc thông điệp.
- Issuer hoặc hệ thống tạo thông điệp.
- Principal, client, tenant và audience.
- Nơi lưu trữ hoặc nơi thông điệp có thể xuất hiện.
- Thời hạn và cửa sổ chấp nhận.
- Có yêu cầu one-time use hay không.
- Cơ chế phát hiện replay và phạm vi replay cache.
- Cơ chế thu hồi, xoay vòng hoặc vô hiệu hóa.
- Hành động có thể được kích hoạt.
- Owner, nhóm vận hành và ngày rà soát.

Không đưa token, OTP, session ID, private key hoặc URL chứa chữ ký thật vào inventory. Chỉ ghi loại, định danh an toàn, tham chiếu tới kho quản lý bí mật và metadata cần thiết.

## 3. Mô hình đe dọa và tác động

Đánh giá replay cần trả lời bốn câu hỏi: thông điệp nào có thể bị lấy, ai có thể gửi lại, server kiểm tra điều gì và tác động xảy ra nếu thông điệp được chấp nhận lần nữa.

### 3.1. Nguồn lộ thông điệp

- Thiết bị hoặc browser bị xâm nhập.
- Cookie, token hoặc URL xuất hiện trong log, trace, analytics hay crash report.
- Clipboard, email, chat, ticket hỗ trợ hoặc ảnh chụp màn hình.
- Proxy, gateway hoặc hệ thống giám sát ghi lại request.
- Secret bị lộ trong repository, artifact hoặc cấu hình.
- Webhook endpoint hoặc queue consumer có quyền truy cập quá rộng.
- Một dịch vụ nội bộ bị xâm nhập và có thể đọc message hoặc credential.

### 3.2. Tác động

Replay có thể gây:

- Truy cập dữ liệu hoặc API bằng phiên của người khác.
- Thực hiện lại thanh toán, hoàn tiền, tạo đơn hoặc thay đổi trạng thái.
- Vượt qua bước xác minh MFA trong cửa sổ mã còn hiệu lực.
- Tạo session mới từ refresh hoặc remember-me token bị đánh cắp.
- Thực hiện lại yêu cầu quản trị đã ký.
- Ghi nhận event trùng và làm sai lệch trạng thái nghiệp vụ.
- Gây tải hoặc tiêu thụ tài nguyên bằng request hợp lệ bị phát lại.

Tác động phụ thuộc vào quyền gắn với thông điệp. Một request đọc dữ liệu có thể gây lộ thông tin; một request chuyển tiền hoặc thay đổi quyền có thể gây tác động không thể đảo ngược. Do đó, cần ưu tiên replay surface có quyền cao, dữ liệu nhạy cảm hoặc thao tác thay đổi trạng thái.

## 4. Nguyên tắc chống replay

Một thiết kế chống replay thường kết hợp nhiều lớp. Không có một trường nonce hoặc một thời hạn ngắn nào tự giải quyết toàn bộ vấn đề.

### 4.1. Tính mới (freshness)

Thông điệp phải gắn với thời điểm hoặc trạng thái hiện tại. Có thể dùng timestamp, challenge, sequence number hoặc version. Server cần xác minh thông điệp nằm trong cửa sổ được chấp nhận.

### 4.2. Tính duy nhất (uniqueness)

Mỗi thông điệp hoặc challenge có định danh duy nhất trong phạm vi phù hợp. Server ghi nhận định danh đã sử dụng và từ chối lần sử dụng tiếp theo.

### 4.3. Ràng buộc người gửi (sender binding)

Thông điệp cần được ràng buộc với thiết bị, khóa hoặc client dự kiến khi mô hình hỗ trợ. DPoP và mutual TLS là những cách có thể ràng buộc token với bằng chứng sở hữu khóa hoặc chứng thư.

### 4.4. Giới hạn quyền (least privilege)

Ngay cả khi credential bị phát lại, quyền và thời hạn của nó cần đủ hẹp để giới hạn tác động. Giới hạn audience, scope, resource, method và tenant.

### 4.5. Thu hồi và xoay vòng

Có cơ chế vô hiệu hóa token hoặc session khi phát hiện reuse, mất thiết bị, thay đổi quyền hoặc sự cố bảo mật. Rotation cần cập nhật trạng thái phía server và phát hiện việc sử dụng lại credential cũ.

### 4.6. Xử lý lặp an toàn

Với thao tác nghiệp vụ, dùng idempotency và kiểm tra trạng thái để retry không tạo tác động trùng. Idempotency không thay thế xác thực hoặc chống replay của credential, nhưng giảm hậu quả khi cùng một yêu cầu được xử lý nhiều lần.

## 5. Nonce, timestamp, jti và sequence number

Các giá trị này giúp server xác định một thông điệp có mới và chưa từng được sử dụng hay không. Cần hiểu vai trò riêng của từng loại.

| Cơ chế | Vai trò | Yêu cầu triển khai |
|---|---|---|
| Nonce | Giá trị dùng một lần, thường được tạo ngẫu nhiên | Khó đoán, gắn với phiên hoặc request, được tiêu thụ một lần |
| Timestamp | Thời điểm tạo thông điệp | Có cửa sổ chấp nhận, kiểm soát clock skew |
| jti | JWT ID, định danh token | Cần lưu hoặc đối chiếu trạng thái nếu muốn phát hiện token đã dùng |
| Sequence number | Số thứ tự trong một luồng | Server kiểm tra thứ tự, chống lặp và xử lý mất gói |
| Challenge | Giá trị server phát ra cho một lần xác minh | Gắn với principal, mục đích, phiên và thời hạn |
| Event ID | Định danh sự kiện nghiệp vụ | Consumer lưu trạng thái xử lý để chống tác động trùng |

### 5.1. Nonce

Nonce (number used once) là giá trị duy nhất được tạo cho một request hoặc challenge. Server cần ghi nhận nonce đã chấp nhận trong phạm vi và thời hạn cần thiết. Nếu cùng nonce xuất hiện lần nữa, request phải bị từ chối hoặc được xử lý theo chính sách retry đã định nghĩa.

Nonce chỉ hiệu quả khi được ràng buộc với dữ liệu cần bảo vệ. Ví dụ, chữ ký cần bao phủ nonce cùng method, URL, body hoặc hash body; nếu nonce đứng riêng ngoài chữ ký, kẻ tấn công có thể thay đổi hoặc tách nó khỏi request.

### 5.2. Timestamp và clock skew

Timestamp giúp loại bỏ request quá cũ hoặc đến quá xa trong tương lai. Server thường chấp nhận một cửa sổ thời gian giới hạn quanh thời điểm hiện tại. Cửa sổ phải cân bằng độ trễ mạng và sai lệch đồng hồ.

Cần:

- Đồng bộ đồng hồ máy chủ bằng nguồn thời gian đáng tin cậy.
- Ghi rõ đơn vị và định dạng timestamp.
- Giới hạn clock skew được chấp nhận.
- Từ chối timestamp quá cũ hoặc quá xa trong tương lai.
- Kết hợp timestamp với nonce hoặc request ID để ngăn lặp trong cùng cửa sổ.
- Không chỉ dựa vào timestamp vì một request vẫn có thể bị phát lại nhiều lần trong khoảng thời gian hợp lệ.

### 5.3. JWT ID (jti)

Claim jti cung cấp định danh duy nhất cho JWT. Nó hữu ích để ghi nhận, thu hồi hoặc phát hiện việc một token bị sử dụng lại trong các luồng cần one-time use. Tuy nhiên, sự hiện diện của jti tự nó không ngăn replay. Server phải lưu hoặc tra cứu trạng thái liên quan và quyết định cách xử lý khi jti đã xuất hiện.

Với access token bearer dùng cho nhiều API request, việc đánh dấu jti đã dùng ngay ở request đầu tiên thường không phù hợp vì token được thiết kế để sử dụng nhiều lần trong thời hạn. Khi đó, dùng thời hạn ngắn, scope hẹp, sender constraint, introspection hoặc denylist theo yêu cầu. Chỉ áp dụng one-time semantics cho loại token được thiết kế dùng một lần.

### 5.4. Sequence number

Sequence number hữu ích trong giao thức có thứ tự hoặc luồng sự kiện. Server hoặc consumer lưu số gần nhất đã xử lý và từ chối số cũ hoặc trùng. Cần xử lý trường hợp message đến không đúng thứ tự, mất message, reset counter và nhiều producer cùng phát sự kiện.

## 6. Bảo vệ session cookie khỏi replay

Session cookie là bearer credential. Nếu kẻ tấn công lấy được cookie, họ có thể gửi lại cookie từ một client khác cho tới khi server thu hồi hoặc phiên hết hạn.

Các biện pháp chính:

- Dùng HTTPS và cookie Secure, HttpOnly, SameSite phù hợp.
- Không ghi cookie hoặc session ID vào log, URL, analytics hay telemetry.
- Dùng session ID ngẫu nhiên có entropy cao.
- Xoay vòng session ID sau đăng nhập, hoàn tất MFA và nâng quyền.
- Áp dụng idle timeout và absolute timeout phía server.
- Thu hồi session khi logout, reset mật khẩu, vô hiệu hóa tài khoản hoặc có dấu hiệu compromise.
- Theo dõi phiên bất thường theo thiết bị, vị trí, mạng và hành vi ở mức phù hợp.
- Yêu cầu xác thực lại cho hành động có tác động cao.
- Cân nhắc ràng buộc phiên với thiết bị hoặc khóa khi mô hình ứng dụng hỗ trợ mà không gây rủi ro khóa nhầm người dùng.

IP hoặc user agent không phải bằng chứng mạnh để ràng buộc session vì chúng có thể thay đổi hoặc bị chia sẻ. Không nên tự động khóa tài khoản chỉ vì địa chỉ IP thay đổi. Dùng tín hiệu rủi ro tổng hợp và cơ chế step-up phù hợp.

### 6.1. Phát hiện session bị phát lại

Có thể theo dõi:

- Cùng session fingerprint xuất hiện đồng thời ở các ngữ cảnh không hợp lý.
- Phiên hoạt động từ thiết bị hoặc khu vực mới kết hợp hành vi nhạy cảm.
- Session tiếp tục hoạt động sau khi người dùng logout hoặc sau sự kiện thu hồi.
- Session ID cũ được dùng sau khi rotation.
- Tăng đột biến request đọc dữ liệu hoặc thao tác quản trị.

Khi phát hiện dấu hiệu, hệ thống có thể yêu cầu xác thực lại, thu hồi phiên hoặc chuyển cảnh báo cho SOC. Cần tránh coi mọi thay đổi mạng là replay; lưu bằng chứng và đánh giá theo mức độ tin cậy.

## 7. Access token và sender-constrained token

Access token dạng bearer có thể được sử dụng bởi bất kỳ bên nào sở hữu token hợp lệ. Nếu token bị lộ, thời hạn ngắn và scope hẹp sẽ giảm cửa sổ cùng phạm vi tác động, nhưng không ngăn người khác sử dụng token trong khoảng còn hiệu lực.

### 7.1. Giảm tác động của bearer token

- Giới hạn aud đúng API hoặc resource server.
- Giới hạn scope và quyền theo nhu cầu.
- Dùng thời hạn phù hợp với rủi ro.
- Không đưa token vào URL hoặc log.
- Bảo vệ nơi lưu token ở client và server.
- Thu hồi hoặc introspect token khi kiến trúc cần kiểm soát trạng thái tức thời.
- Xoay vòng khóa ký và bảo vệ khóa ở issuer.

Không giả định JWT đã ký là không thể bị replay. Chữ ký xác minh nguồn phát hành và tính toàn vẹn; nó không chứng minh người gửi hiện tại chính là client được cấp token.

### 7.2. DPoP

Demonstrating Proof of Possession (DPoP) ràng buộc token với khóa công khai của client. Client tạo proof có chữ ký cho request, bao gồm thông tin như method, URI, thời điểm, jti và có thể cả nonce từ server. Resource server xác minh proof và liên kết khóa với token.

Các kiểm tra thường cần:

- Chữ ký proof hợp lệ và khóa phù hợp với token.
- Method và URI khớp request thực tế.
- Timestamp nằm trong cửa sổ được chấp nhận.
- jti hoặc proof ID chưa được sử dụng trong cửa sổ chống replay.
- Nonce của server hợp lệ khi cơ chế nonce được yêu cầu.
- Token được ràng buộc với đúng thumbprint của khóa.

DPoP giảm khả năng dùng token bị đánh cắp độc lập với khóa riêng, nhưng không bảo vệ hoàn toàn khi thiết bị hoặc tiến trình giữ khóa bị xâm nhập.

### 7.3. Mutual TLS

Mutual TLS (mTLS) xác thực cả server và client bằng chứng thư. Token có thể được ràng buộc với chứng thư client, khiến bên chỉ có token nhưng không có private key tương ứng không thể sử dụng token theo cách dự kiến.

Cần quản lý cấp phát, gia hạn, thu hồi chứng thư và private key; xác minh certificate binding tại resource server; bảo vệ đường truyền qua proxy; và xác định cách xử lý khi chứng thư hết hạn hoặc bị thu hồi.

## 8. Refresh token rotation và phát hiện reuse

Refresh token thường có tuổi thọ dài hơn access token và có thể tạo access token mới. Vì vậy, nó là mục tiêu có giá trị cao nếu bị đánh cắp.

Với refresh token rotation, mỗi lần sử dụng thành công, authorization server cấp refresh token mới và vô hiệu hóa token cũ. Nếu token cũ được sử dụng lại, đây có thể là dấu hiệu token đã bị sao chép.

Luồng tham chiếu:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant D as Token Store
    C->>A: Gửi refresh token R1
    A->>D: Kiểm tra trạng thái R1
    D-->>A: R1 còn hiệu lực
    A->>D: Đánh dấu R1 đã dùng, tạo R2
    A-->>C: Access token mới và refresh token R2
    C->>A: Sau đó gửi lại R1
    A->>D: Kiểm tra R1
    D-->>A: R1 đã được sử dụng
    A->>D: Thu hồi token family theo chính sách
    A-->>C: Từ chối và yêu cầu xác thực lại
~~~

Các yêu cầu triển khai:

- Lưu trạng thái token hoặc token family phía server.
- Thực hiện tiêu thụ token cũ và tạo token mới theo thao tác nguyên tử.
- Gắn token với client, grant, principal và phiên phù hợp.
- Phát hiện reuse của token đã bị thay thế.
- Có chính sách thu hồi token family khi reuse được xác nhận.
- Không ghi refresh token thô vào log.
- Bảo vệ token ở client và cung cấp cơ chế logout/revoke.

Cần xử lý race condition khi client gửi hai refresh request gần như đồng thời. Nếu cả hai request cùng dùng R1, hệ thống phải có quy tắc rõ ràng để không cấp hai nhánh token hợp lệ ngoài ý muốn. Có thể tuần tự hóa theo token family, dùng version hoặc cơ chế transaction/compare-and-swap.

Reuse detection có thể tạo false positive nếu client retry sau timeout và server đã xử lý request đầu tiên. Thiết kế cần phân biệt retry hợp lệ với việc token cũ bị dùng lại từ một client khác, ghi log đủ ngữ cảnh và áp dụng chính sách phù hợp.

## 9. OTP, TOTP và mã xác minh một lần

OTP thường được dùng cho MFA, xác minh giao dịch hoặc khôi phục tài khoản. Mã có thời hạn không đồng nghĩa mã chỉ được sử dụng một lần.

### 9.1. TOTP

TOTP tạo mã dựa trên secret và time step. Trong một cửa sổ thời gian, cùng một mã có thể còn hợp lệ. Nếu server chấp nhận mã đó nhiều lần, một người quan sát được mã có thể gửi lại trong cùng cửa sổ.

Biện pháp:

- Giới hạn cửa sổ time step chấp nhận.
- Lưu time step đã chấp nhận gần nhất cho từng credential.
- Từ chối sử dụng lại cùng time step theo chính sách.
- Cập nhật trạng thái chấp nhận một cách nguyên tử.
- Giới hạn số lần thử và ghi nhận bất thường.
- Bảo vệ TOTP secret trong kho bí mật.

### 9.2. HOTP

HOTP dựa trên counter. Server cần kiểm tra counter trong cửa sổ cho phép và cập nhật counter đã tiêu thụ một cách nguyên tử. Không chấp nhận cùng counter lần nữa sau khi đã xác minh thành công.

### 9.3. OTP gửi qua SMS hoặc email

Mã cần gắn với principal, mục đích và challenge cụ thể. Khi xác minh thành công, đánh dấu đã sử dụng và từ chối mọi lần dùng lại. Giới hạn thời hạn, số lần thử và tần suất gửi mã. Không ghi OTP vào log hoặc hiển thị lại sau khi phát hành.

### 9.4. Recovery code

Recovery code nên có entropy cao, lưu dạng hash, chỉ dùng một lần và được đánh dấu tiêu thụ nguyên tử. Sau khi dùng, hiển thị trạng thái còn lại cho người dùng theo cách an toàn và cung cấp khả năng tạo lại bộ mã mới.

## 10. WebAuthn và challenge-response

WebAuthn dùng challenge do server tạo, được authenticator ký. Challenge giúp ràng buộc assertion với một lần xác minh cụ thể.

Server cần:

- Tạo challenge ngẫu nhiên có entropy cao.
- Gắn challenge với principal, phiên, RP ID và mục đích.
- Đặt thời hạn ngắn.
- Lưu trạng thái pending và tiêu thụ challenge một lần.
- Xác minh origin, RP ID hash, chữ ký, user presence và user verification theo chính sách.
- Từ chối challenge đã dùng, hết hạn hoặc thuộc phiên khác.
- Cập nhật trạng thái tiêu thụ theo cách nguyên tử.

Không chỉ xác minh chữ ký mà bỏ qua challenge. Một assertion có chữ ký hợp lệ từ lần trước không được chấp nhận cho một lần đăng nhập mới.

## 11. OAuth và OpenID Connect

Các luồng OAuth/OIDC có nhiều giá trị cần chống replay. Mỗi giá trị có chức năng khác nhau.

### 11.1. Authorization code

Authorization code cần có thời hạn ngắn, gắn với client và redirect URI, đồng thời chỉ được đổi một lần. Authorization server phải đánh dấu code đã sử dụng theo thao tác nguyên tử để hai request đồng thời không thể đổi cùng code thành hai bộ token.

PKCE ràng buộc code với verifier của client và giảm nguy cơ code interception. PKCE không thay thế yêu cầu authorization code dùng một lần.

### 11.2. State và nonce

- state liên kết authorization response với yêu cầu đăng nhập đã khởi tạo và giúp chống CSRF.
- nonce trong OIDC liên kết ID token với yêu cầu xác thực ban đầu và giúp phát hiện token bị phát lại hoặc gắn nhầm luồng.

Server cần lưu state/nonce trong ngữ cảnh phù hợp, kiểm tra giá trị callback và tiêu thụ trạng thái sau khi hoàn tất. Không chấp nhận state tùy ý từ client hoặc tái sử dụng state đã hoàn tất.

### 11.3. ID token và access token

Khi xác minh ID token, kiểm tra chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc. ID token dùng để xác nhận kết quả đăng nhập; không dùng nó thay access token để gọi API.

Access token bearer có thể được dùng nhiều lần theo thiết kế. Cần giới hạn audience, scope và thời hạn; áp dụng sender constraint hoặc introspection khi rủi ro yêu cầu.

## 12. Password reset, magic link và liên kết khôi phục

Token trong email hoặc SMS có thể cho phép đổi mật khẩu hoặc đăng nhập. Nếu token bị lộ và còn hiệu lực, nó có thể bị phát lại.

Thiết kế an toàn cần:

- Token ngẫu nhiên đủ mạnh, gắn với một principal và một mục đích.
- Thời hạn ngắn phù hợp với luồng sử dụng.
- Lưu hash của token khi phù hợp.
- Tiêu thụ một lần sau khi thao tác thành công.
- Cập nhật trạng thái token nguyên tử để chống hai request đồng thời.
- Không ghi token đầy đủ vào log, analytics hoặc referrer.
- Thu hồi các token cũ khi phát hành token mới theo chính sách.
- Thu hồi hoặc đánh giá lại session sau khi reset mật khẩu.
- Thông báo cho người dùng về thay đổi đã hoàn tất.

Magic link đăng nhập cần được ràng buộc với tài khoản, client và mục đích. Tránh tự động hoàn tất đăng nhập chỉ vì một hệ thống email security scanner mở URL trước người dùng. Có thể yêu cầu bước xác nhận trong browser hoặc cơ chế phù hợp để tránh scanner vô tình tiêu thụ liên kết.

## 13. Chống replay cho API request được ký

Một số API yêu cầu client ký request bằng khóa riêng hoặc shared secret. Chữ ký bảo vệ tính toàn vẹn và xác thực nguồn, nhưng request hợp lệ vẫn có thể bị phát lại nếu server không kiểm tra tính mới.

Một mẫu thiết kế có thể bao gồm:

- HTTP method.
- Canonical URI và query theo quy tắc thống nhất.
- Hash của body.
- Timestamp.
- Nonce hoặc request ID duy nhất.
- Key ID xác định khóa được phép.
- Chữ ký bao phủ toàn bộ các trường trên.

Server xác minh chữ ký, timestamp, nonce và nội dung thực tế của request. Không được ký một cách mơ hồ khiến cùng một nội dung có thể được diễn giải thành nhiều request khác nhau.

### 13.1. Quy trình xác minh

1. Xác định client và khóa theo key ID đã đăng ký.
2. Chuẩn hóa method, URI, header và body theo đặc tả.
3. Tính hash body và tái tạo chuỗi cần ký.
4. Xác minh chữ ký.
5. Kiểm tra timestamp nằm trong cửa sổ được chấp nhận.
6. Kiểm tra nonce hoặc request ID chưa từng được chấp nhận trong phạm vi liên quan.
7. Ghi nhận nonce đã sử dụng bằng thao tác nguyên tử.
8. Kiểm tra quyền trên resource và thực hiện nghiệp vụ.
9. Ghi audit event không chứa secret hoặc private key.

Nonce phải được ràng buộc với client/key ID và endpoint hoặc resource khi cần. Nếu toàn hệ thống dùng một namespace nonce chung không kiểm soát, có thể tạo va chạm hoặc gây từ chối dịch vụ giữa các client.

## 14. Webhook và event delivery

Webhook thường được gửi lại khi bên nhận không trả phản hồi thành công hoặc khi nhà cung cấp retry. Điều này có thể là retry hợp lệ, nhưng cũng có thể bị lợi dụng nếu chữ ký không ràng buộc payload hoặc event ID không được theo dõi.

### 14.1. Xác minh chữ ký webhook

- Dùng HMAC hoặc chữ ký bất đối xứng theo cơ chế nhà cung cấp hỗ trợ.
- Xác minh trên raw request body hoặc canonical representation được đặc tả.
- So sánh chữ ký theo cách constant-time khi phù hợp.
- Xác minh timestamp và cửa sổ thời gian.
- Kiểm tra secret hoặc key ID thuộc đúng nhà cung cấp và endpoint.
- Xoay vòng secret và hỗ trợ giai đoạn chuyển tiếp có kiểm soát.

Không xác minh chữ ký trên JSON đã parse rồi serialize lại nếu đặc tả yêu cầu raw body; khác biệt khoảng trắng, thứ tự trường hoặc encoding có thể làm sai chữ ký.

### 14.2. Event ID và chống xử lý trùng

Mỗi webhook nên có event ID ổn định. Consumer lưu event ID cùng trạng thái xử lý và từ chối hoặc trả kết quả đã xử lý khi nhận event trùng.

Việc ghi event ID và cập nhật tác động nghiệp vụ cần được phối hợp bằng transaction hoặc mô hình inbox/outbox phù hợp. Nếu đánh dấu event đã xử lý trước khi nghiệp vụ hoàn tất, hệ thống có thể mất event khi lỗi giữa chừng. Nếu thực hiện nghiệp vụ trước rồi mới đánh dấu, retry có thể tạo tác động trùng. Cần thiết kế transaction hoặc thao tác idempotent để xử lý khoảng trống này.

### 14.3. Retry hợp lệ

Một nhà cung cấp có thể gửi lại webhook khi timeout dù consumer đã xử lý xong. Phản hồi cho event trùng cần nhất quán để nhà cung cấp ngừng retry. Không coi mọi event trùng là tấn công; kiểm tra chữ ký, event ID, timestamp và lịch sử xử lý trước khi phân loại.

## 15. Idempotency và chống tác động lặp

Idempotency bảo đảm nhiều lần thực hiện cùng một yêu cầu logic tạo ra kết quả tương đương một lần thực hiện. Nó đặc biệt hữu ích cho thanh toán, tạo đơn, gửi lệnh và webhook.

Ví dụ, client gửi yêu cầu tạo thanh toán nhưng timeout trước khi nhận response. Client retry với cùng idempotency key. Server trả lại kết quả đã ghi nhận thay vì tạo giao dịch mới.

Một idempotency record thường gắn với:

- Principal hoặc client.
- Endpoint và loại thao tác.
- Idempotency key.
- Hash của request payload.
- Trạng thái xử lý.
- Kết quả hoặc tham chiếu kết quả.
- Thời điểm tạo và thời điểm hết hạn.

Nếu cùng key được dùng với payload khác, server nên từ chối hoặc yêu cầu client tạo key mới. Idempotency key không phải credential và không chứng minh người gửi có quyền. Mọi request vẫn phải xác thực, phân quyền và kiểm tra tính toàn vẹn.

### 15.1. Phân biệt hai lớp bảo vệ

| Kiểm soát | Câu hỏi được trả lời |
|---|---|
| Authentication | Ai đang gửi request? |
| Authorization | Người gửi có quyền thực hiện hành động không? |
| Signature/MAC | Request có bị thay đổi và có nguồn hợp lệ không? |
| Anti-replay | Request hoặc proof này đã được dùng trước đó chưa, còn mới không? |
| Idempotency | Nếu cùng thao tác được gửi lại, tác động nghiệp vụ có bị lặp không? |
| Audit | Có thể truy vết quyết định và kết quả không? |

Một hệ thống có thể cần tất cả các lớp này cho cùng một endpoint có tác động cao.

## 16. TLS 1.3 0-RTT và nguy cơ replay ở tầng transport

TLS 1.3 hỗ trợ early data (0-RTT) trong một số lần kết nối lại để giảm độ trễ. Dữ liệu 0-RTT có thể bị replay trong một số mô hình triển khai và không có cùng đặc tính chống replay như dữ liệu sau khi handshake hoàn tất.

Với endpoint có tác động thay đổi trạng thái, thao tác thanh toán, thay đổi quyền, đăng nhập hoặc phát hành credential, cần đánh giá chính sách 0-RTT. Có thể tắt early data cho các endpoint đó hoặc chỉ cho phép các request được thiết kế an toàn khi replay.

Không mặc định mọi GET đều an toàn: một số hệ thống triển khai GET nhưng vẫn kích hoạt tác động phụ. Phân loại theo hành vi thực tế của endpoint, không chỉ HTTP method.

## 17. Replay cache và lưu trạng thái đã sử dụng

Khi cần bảo đảm nonce, challenge, code hoặc event ID chỉ được dùng một lần, server thường cần một kho trạng thái đã sử dụng.

Replay cache cần xác định:

- Key gồm loại thông điệp, issuer/client, principal và nonce hoặc ID.
- Phạm vi namespace để tránh va chạm giữa tenant hoặc hệ thống.
- Thời gian lưu ít nhất bằng cửa sổ chấp nhận cộng clock skew và biên vận hành.
- Tính nguyên tử khi kiểm tra và ghi nhận lần đầu.
- Khả năng hoạt động qua nhiều instance và region.
- Hành vi khi cache hoặc store không sẵn sàng.
- Giới hạn dung lượng và chống làm đầy cache bằng ID giả.

Một thao tác kiểu kiểm tra chưa tồn tại rồi mới ghi phải được thực hiện nguyên tử. Nếu hai request đồng thời cùng kiểm tra một nonce trước khi một request ghi, cả hai có thể được chấp nhận. Dùng unique constraint, atomic set-if-absent, transaction hoặc cơ chế tương đương.

### 17.1. Hành vi khi replay store lỗi

Đối với thao tác nhạy cảm, nếu không thể xác minh nonce hoặc trạng thái đã dùng, thường cần từ chối tạm thời hoặc yêu cầu retry theo cách an toàn. Không bỏ qua anti-replay chỉ để giữ tính sẵn sàng nếu điều đó làm mất kiểm soát cho giao dịch hoặc xác thực quan trọng.

Cần có kế hoạch failover, replication và quan sát độ trễ. Với hệ thống nhiều region, xác định rõ phạm vi uniqueness: toàn cầu, theo tenant, theo issuer hay theo client. Thiết kế nhất quán phải bảo đảm cùng một nonce không được chấp nhận đồng thời ở hai region.

## 18. Logging và phát hiện replay

Log cần giúp xác định request đã được sử dụng, phát lại hoặc gây tác động trùng mà không lưu credential.

Các trường có thể ghi:

- Event ID hoặc request ID an toàn.
- Principal/client, tenant và key ID.
- Endpoint, method và resource ID.
- Timestamp của request và thời điểm server nhận.
- Kết quả xác minh chữ ký, nonce, jti hoặc challenge.
- Lý do từ chối: expired, duplicate, wrong audience, invalid binding hoặc reused token.
- Idempotency key dạng fingerprint nếu cần.
- Correlation ID giữa gateway, API và consumer.
- Kết quả nghiệp vụ và trạng thái xử lý.

Không ghi session cookie, access token, refresh token, OTP, authorization code, signed URL, secret hoặc private key. Dùng fingerprint có khóa hoặc mã tham chiếu không thể dùng lại làm credential.

### 18.1. Dấu hiệu cần cảnh báo

- Nonce, jti, challenge hoặc event ID bị sử dụng lại.
- Refresh token cũ được dùng sau rotation.
- Authorization code hoặc reset token đã tiêu thụ xuất hiện lần nữa.
- Cùng session fingerprint xuất hiện trong các ngữ cảnh bất thường.
- Timestamp request lệch quá xa hoặc tăng bất thường.
- Một client tạo số lượng nonce hoặc request ID bất thường.
- Webhook event trùng tăng đột biến.
- Nhiều request có chữ ký hợp lệ nhưng payload hoặc sequence bất thường.
- Consumer xử lý lại cùng event hoặc phát sinh side effect trùng.

Một sự kiện duplicate không nhất thiết là tấn công. Retry, queue redelivery và timeout là hành vi vận hành bình thường. Cần đối chiếu event ID, chữ ký, thời điểm, client và trạng thái nghiệp vụ trước khi kết luận.

## 19. Kiểm thử replay surface trong phạm vi được duyệt

Kiểm thử chỉ sử dụng tài khoản, token, challenge, webhook secret và dữ liệu thử nghiệm được cấp. Không sao chép cookie hoặc token của người dùng thật; không phát lại request tới production hoặc hệ thống bên thứ ba khi chưa có ủy quyền riêng.

### 19.1. Session và access token

- Gửi lại session cookie thử nghiệm sau logout và xác minh server từ chối.
- Dùng session ID cũ sau rotation và xác minh không còn hiệu lực.
- Kiểm tra token hết hạn hoặc sai audience bị từ chối.
- Xác minh bearer token bị thu hồi không còn được chấp nhận theo cơ chế đã thiết kế.
- Nếu dùng DPoP/mTLS, kiểm tra proof không khớp khóa hoặc certificate bị từ chối.

### 19.2. Refresh token

- Sử dụng refresh token thử nghiệm lần đầu và xác minh token mới được cấp.
- Gửi lại token cũ sau rotation và kiểm tra reuse detection.
- Gửi hai refresh request đồng thời để xác minh xử lý race condition.
- Kiểm tra token family bị thu hồi theo chính sách sau reuse được xác nhận.
- Kiểm tra log không chứa refresh token thô.

### 19.3. OTP và challenge

- Gửi lại OTP đã được chấp nhận trong cùng time step.
- Gửi challenge đã tiêu thụ hoặc hết hạn.
- Dùng challenge của principal hoặc phiên khác.
- Gửi hai request đồng thời với cùng challenge để kiểm tra tính nguyên tử.
- Xác minh số lần thử và thời hạn được áp dụng.

### 19.4. OAuth/OIDC và reset token

- Đổi authorization code lần thứ hai.
- Gửi callback với state hoặc nonce không khớp.
- Dùng lại password reset token hoặc magic link đã tiêu thụ.
- Kiểm tra code, state và token hết hạn bị từ chối.
- Xác minh callback không chấp nhận issuer hoặc audience sai.

### 19.5. Signed request, webhook và idempotency

- Gửi lại signed request với cùng nonce và timestamp.
- Gửi request có timestamp ngoài cửa sổ cho phép.
- Sửa body sau khi ký và xác minh chữ ký thất bại.
- Gửi lại webhook có event ID đã xử lý.
- Gửi cùng idempotency key với payload khác và xác minh server từ chối.
- Kiểm tra hai consumer xử lý cùng event đồng thời không tạo side effect trùng.

### 19.6. Điều kiện dừng

Dừng kiểm thử nếu request chạm tới dữ liệu thật, token của người dùng thật, endpoint ngoài scope, hệ thống tăng lỗi hoặc có tác động nghiệp vụ ngoài dự kiến. Lưu request ID an toàn, thời điểm, môi trường và kết quả; không lưu credential. Báo đầu mối theo Rules of Engagement.

## 20. Ví dụ: webhook cập nhật trạng thái thanh toán

Một nhà cung cấp thanh toán gửi webhook khi giao dịch hoàn tất. Payload có event ID, transaction ID, trạng thái, timestamp và chữ ký. Hệ thống nhận webhook rồi cập nhật đơn hàng.

Một thiết kế có kiểm soát:

1. Nhận raw request body qua HTTPS.
2. Xác định key/secret của nhà cung cấp theo endpoint.
3. Xác minh chữ ký trên dữ liệu đúng theo đặc tả.
4. Kiểm tra timestamp nằm trong cửa sổ cho phép.
5. Xác định event ID và transaction ID.
6. Kiểm tra event ID đã được xử lý chưa.
7. Trong transaction phù hợp, ghi nhận event ID và cập nhật trạng thái đơn hàng theo quy tắc chuyển trạng thái hợp lệ.
8. Nếu event đã xử lý, trả phản hồi thành công hoặc kết quả duplicate theo hợp đồng tích hợp, không lặp tác động.
9. Ghi audit event với event ID, transaction reference và kết quả; không ghi secret hoặc chữ ký thô.
10. Đưa event lỗi vào cơ chế retry hoặc dead-letter queue theo chính sách.

Nếu cùng event ID được gửi lại với payload khác, không coi đó là retry bình thường. Ghi nhận sai lệch, từ chối xử lý và chuyển điều tra vì event identity đang được sử dụng không nhất quán.

## 21. Mẫu hồ sơ kiểm soát replay

YAML sau minh họa cách mô tả một API nhận signed request. Giá trị cần được điều chỉnh theo giao thức, hệ thống lưu trạng thái và chính sách thực tế.

~~~yaml
replay_control:
  id: signed-payment-api-v1
  endpoint:
    method: POST
    path: /api/v1/payments/confirm
    environment: production
    owner: payment_platform_team
  authentication:
    client_identity: registered_service_client
    token_audience: payment_api
    scope:
      - payment.confirm
  request_integrity:
    signature_required: true
    signed_fields:
      - method
      - canonical_uri
      - body_hash
      - timestamp
      - nonce
  freshness:
    timestamp_required: true
    accepted_clock_skew_seconds: policy_defined
    nonce_required: true
    nonce_single_use: true
  replay_detection:
    store: distributed_replay_store
    atomic_consume: true
    namespace:
      - client_id
      - endpoint_id
    retention: accepted_window_plus_clock_skew
    fail_behavior: reject_sensitive_operation
  idempotency:
    required: true
    key_scope:
      - principal
      - endpoint
    payload_hash_match_required: true
  audit:
    log_request_reference: true
    log_client_id: true
    log_nonce_value: false
    log_signature: false
    log_secret: false
  review:
    last_verified: "2026-11-28"
    test_suite: replay-control-regression
~~~

Các trường policy_defined và accepted_window_plus_clock_skew là giá trị cần xác định trong thiết kế thực tế. Không sao chép cửa sổ thời gian hoặc retention từ ví dụ mà chưa đánh giá độ trễ, đồng hồ, số lượng request và yêu cầu nghiệp vụ.

## 22. Chỉ số vận hành

Có thể theo dõi các chỉ số sau để đánh giá khả năng chống replay:

| Chỉ số | Ý nghĩa |
|---|---|
| Duplicate nonce rejection | Số request bị từ chối do nonce đã dùng |
| Reused jti count | Số JWT ID hoặc proof ID bị phát hiện sử dụng lại |
| Refresh token reuse events | Số lần token cũ bị dùng sau rotation |
| OTP replay rejection | Số mã đã chấp nhận nhưng được gửi lại |
| Challenge replay rejection | Số challenge đã dùng hoặc hết hạn bị gửi lại |
| Authorization code reuse | Số lần code đã đổi token xuất hiện lần nữa |
| Webhook duplicate rate | Tỷ lệ event trùng được nhận |
| Idempotency conflict rate | Số key được dùng với payload khác |
| Replay store availability | Khả năng sẵn sàng và độ trễ của kho chống replay |
| Clock skew rejection | Số request bị từ chối do timestamp ngoài cửa sổ |
| Duplicate side-effect incidents | Số tác động nghiệp vụ bị thực hiện lặp |

Cần phân loại theo endpoint, client, issuer, tenant và môi trường. Tăng duplicate rate có thể do nhà cung cấp retry, timeout hoặc queue redelivery; cần đối chiếu trạng thái xử lý trước khi kết luận có tấn công.

## 23. Sai lầm thường gặp

**Cho rằng HTTPS ngăn mọi replay.** TLS bảo vệ dữ liệu trên đường truyền nhưng token bị lấy từ endpoint, log hoặc thiết bị vẫn có thể bị sử dụng lại. Bảo vệ vòng đời credential và ngữ cảnh chấp nhận.

**Cho rằng token có thời hạn ngắn là đủ.** Token vẫn có thể bị phát lại trong cửa sổ hiệu lực. Kết hợp sender binding, thu hồi hoặc phát hiện reuse khi cần.

**Thêm jti nhưng không lưu trạng thái.** Claim chỉ cung cấp định danh. Nếu không có logic kiểm tra reuse, nó không tự ngăn replay.

**Dùng timestamp mà không có nonce.** Request có thể được phát lại nhiều lần trong cửa sổ thời gian hợp lệ. Kết hợp timestamp với định danh duy nhất.

**Kiểm tra nonce rồi ghi sau bằng hai thao tác riêng.** Request đồng thời có thể cùng vượt qua bước kiểm tra. Dùng thao tác nguyên tử hoặc unique constraint.

**Đánh dấu mọi access token đã dùng sau request đầu tiên.** Access token bearer thường được thiết kế dùng nhiều lần. Chỉ áp dụng one-time semantics cho credential được thiết kế một lần.

**Rotation refresh token không có reuse detection.** Token cũ có thể tiếp tục được chấp nhận. Lưu trạng thái token family và phát hiện token đã thay thế được dùng lại.

**Xử lý OTP chỉ theo thời hạn.** TOTP có thể hợp lệ nhiều lần trong cùng time step. Theo dõi time step đã chấp nhận và tiêu thụ nguyên tử.

**Xem webhook duplicate luôn là tấn công.** Nhà cung cấp thường retry khi timeout. Xác minh chữ ký, event ID và trạng thái xử lý; thiết kế consumer idempotent.

**Nhầm idempotency với authorization.** Idempotency key chỉ kiểm soát tác động lặp. Mỗi request vẫn cần xác thực, phân quyền và kiểm tra toàn vẹn.

**Không tính clock skew và retry.** Cửa sổ quá hẹp gây lỗi hợp lệ; quá rộng tăng thời gian replay. Đồng bộ thời gian và đo dữ liệu vận hành trước khi chọn tham số.

**Ghi token hoặc nonce nhạy cảm vào log.** Log có thể trở thành nguồn credential mới. Ghi fingerprint hoặc tham chiếu an toàn thay cho giá trị có thể sử dụng lại.

## 24. Quy trình rà soát replay surface

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê session cookie, access/refresh token, OTP, challenge, OAuth code, reset link, signed request, webhook và message queue.
2. Xác định issuer, principal, client, audience, endpoint, resource và quyền được cấp.
3. Vẽ luồng phát hành, truyền, lưu trữ, xác minh, tiêu thụ và thu hồi.
4. Xác định cửa sổ replay, thời hạn credential và tác động nếu được chấp nhận lần nữa.
5. Kiểm tra nonce, timestamp, jti, sequence number hoặc event ID có được xác minh và lưu trạng thái không.
6. Xác minh thao tác kiểm tra và tiêu thụ được thực hiện nguyên tử trên nhiều instance.
7. Rà soát refresh token rotation, sender constraint, one-time code và session revocation.
8. Kiểm tra webhook, signed request, idempotency và retry của queue consumer.
9. Kiểm tra TLS 1.3 early data đối với endpoint thay đổi trạng thái.
10. Rà soát log, alert, replay cache, clock synchronization và hành vi khi store lỗi.
11. Kiểm thử bằng credential và dữ liệu thử nghiệm trong scope được duyệt.
12. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục; cập nhật attack surface inventory.

Mỗi replay surface cần có chủ sở hữu, cơ chế chống replay, cửa sổ chấp nhận, trạng thái lưu, chính sách thu hồi, hành vi retry và bằng chứng kiểm thử. Khi các thông tin này được duy trì cùng inventory, nhóm bảo mật có thể xác định credential nào vẫn có thể được phát lại và nơi cần tăng cường kiểm soát.

## Kết luận

Replay surface xuất hiện ở mọi nơi hệ thống chấp nhận lại session, token, challenge hoặc request có giá trị xác thực hay kích hoạt hành động. Bảo vệ hiệu quả cần xác định chính xác thông điệp nào có thể bị phát lại, ràng buộc nó với thời gian, nonce, người gửi và phạm vi quyền, đồng thời ghi nhận trạng thái đã sử dụng bằng thao tác nguyên tử. Refresh token rotation, OTP one-time use, OAuth state/nonce, signed request, webhook event ID và idempotency giải quyết những phần khác nhau của vấn đề. Khi các cơ chế được thiết kế theo đúng loại thông điệp, có log an toàn và được kiểm thử trong phạm vi cho phép, tổ chức có thể giảm nguy cơ chiếm phiên, lặp giao dịch và tái sử dụng credential.
