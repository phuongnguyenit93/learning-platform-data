# Kiểm thử callback không mong đợi và giao dịch bị tráo

Trong Authorization Code Flow của OAuth 2.0 và OpenID Connect (OIDC), callback là điểm client nhận phản hồi từ Authorization Server sau khi người dùng hoàn tất hoặc từ chối yêu cầu. Client phải xác định phản hồi đó thuộc đúng giao dịch mà chính nó đã khởi tạo. Nếu chấp nhận callback không mong đợi, ghép code của giao dịch này với trạng thái của giao dịch khác hoặc tạo phiên từ kết quả xác thực không tương ứng, ứng dụng có thể gặp CSRF, login CSRF, account swapping, code injection hoặc nhầm lẫn issuer.

Ba cơ chế thường phối hợp để bảo vệ giao dịch là **`state`**, **PKCE** và **`nonce`**. `state` liên kết authorization response với yêu cầu đang chờ của client; PKCE liên kết authorization code với client giữ `code_verifier`; `nonce` liên kết ID token với yêu cầu xác thực OIDC. Chúng có mục đích khác nhau và không thay thế cho nhau. Bài học này tập trung cách thiết kế và kiểm thử các tình huống callback bất thường, giao dịch song song và phản hồi bị tráo trên web server, SPA, native app và các hệ thống dùng OAuth/OIDC.

## 1. Callback phải thuộc đúng giao dịch

Một client có thể có nhiều giao dịch đăng nhập đang diễn ra cùng lúc: người dùng mở nhiều tab, đăng nhập nhiều tài khoản, đổi OP, bắt đầu lại sau lỗi mạng hoặc dùng nhiều cửa sổ trình duyệt. Vì vậy, không thể lưu một biến `current_state` hoặc một `code_verifier` dùng chung cho toàn ứng dụng. Mỗi authorization request phải có trạng thái giao dịch độc lập và callback phải khớp đúng giao dịch đó.

Ví dụ, người dùng mở hai tab:

- Tab A bắt đầu đăng nhập với tài khoản cá nhân, tạo `state_A`, `nonce_A` và `verifier_A`.
- Tab B bắt đầu đăng nhập với tài khoản công việc, tạo `state_B`, `nonce_B` và `verifier_B`.
- Authorization Server trả code cho mỗi giao dịch.
- Callback của A phải được ghép với state, nonce và verifier của A; callback của B phải được ghép với bộ giá trị của B.

Nếu ứng dụng ghi đè dữ liệu giao dịch của A bằng dữ liệu B, callback có thể đổi code bằng verifier sai, xác minh ID token với nonce sai hoặc đăng nhập người dùng vào nhầm tài khoản. Đây là lỗi liên kết giao dịch dù từng token riêng lẻ có thể có chữ ký hợp lệ.

## 2. Phân biệt vai trò của state, PKCE và nonce

| Cơ chế | Liên kết điều gì? | Kiểm tra ở đâu? | Rủi ro chính được giảm thiểu |
| --- | --- | --- | --- |
| `state` | Authorization response với authorization request và phiên/giao dịch phía client đã khởi tạo. | Callback endpoint so sánh với giao dịch đang chờ. | CSRF, callback không mong đợi, nhầm lẫn hoặc tráo phản hồi giữa các giao dịch. |
| PKCE | Authorization code với `code_verifier` do client tạo trước khi chuyển hướng. | Token endpoint kiểm tra verifier tương ứng với challenge. | Kẻ chặn được authorization code không thể tự đổi code nếu không có verifier. |
| `nonce` | ID token với yêu cầu xác thực OIDC cụ thể. | RP so sánh claim `nonce` trong ID token với giá trị đã lưu của giao dịch. | ID token bị phát lại hoặc đưa vào nhầm giao dịch xác thực. |

Các cơ chế này bổ sung cho nhau:

- `state` hợp lệ không chứng minh code được đổi bằng đúng PKCE verifier.
- PKCE hợp lệ không tự chứng minh callback thuộc đúng phiên trình duyệt hoặc đúng yêu cầu đăng nhập của người dùng.
- `nonce` đúng không thay thế kiểm tra `state`, chữ ký, issuer, audience hoặc thời hạn của ID token.
- Xác minh chữ ký ID token không phát hiện mọi trường hợp tráo giao dịch nếu RP không đối chiếu nonce và ngữ cảnh yêu cầu.

## 3. Tạo một bộ trạng thái riêng cho từng giao dịch

Trước khi chuyển người dùng đến authorization endpoint, client tạo các giá trị ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã an toàn (CSPRNG). Một bản ghi giao dịch có thể chứa:

| Trường | Nội dung cần lưu | Mục đích |
| --- | --- | --- |
| `state` | Giá trị ngẫu nhiên khó đoán, duy nhất trong giao dịch. | Tìm và xác thực callback. |
| `nonce` | Giá trị ngẫu nhiên riêng cho yêu cầu OIDC. | Đối chiếu ID token. |
| `code_verifier` | Bí mật PKCE của giao dịch. | Đổi authorization code. |
| `code_challenge` | Giá trị dẫn xuất từ verifier bằng SHA-256 với phương thức `S256`. | Gửi trong authorization request. |
| `client_id` | Client đã khởi tạo yêu cầu. | Ngăn dùng nhầm giao dịch giữa các client. |
| `issuer` | OP/Authorization Server dự kiến xử lý giao dịch. | Ràng buộc phản hồi với đúng máy chủ. |
| `redirect_uri` | Callback đã đăng ký và dùng trong yêu cầu. | Dùng nhất quán khi đổi code. |
| `browser_session` | Tham chiếu đến phiên trình duyệt hoặc ngữ cảnh khởi tạo. | Ngăn callback từ trình duyệt khác chiếm giao dịch. |
| `created_at`, `expires_at` | Thời điểm tạo và hết hạn. | Giới hạn thời gian giao dịch. |
| `status` | `PENDING`, `PROCESSING`, `SUCCEEDED` hoặc `FAILED`. | Ngăn xử lý đồng thời và phát lại. |
| `return_path` | Đường dẫn nội bộ đã được kiểm tra, nếu cần. | Điều hướng sau đăng nhập mà không dùng open redirect. |

Không bắt buộc mọi triển khai phải dùng đúng tên trường trên. Điều quan trọng là mọi dữ liệu cần thiết để xác minh và đổi code phải được gắn với cùng một giao dịch, không dùng biến toàn cục hoặc giá trị “mới nhất” dùng chung.

### 3.1. Yêu cầu đối với giá trị ngẫu nhiên

- `state` và `nonce` phải khó đoán, không tái sử dụng và đủ độ dài ngẫu nhiên theo hướng dẫn của thư viện/giao thức.
- PKCE `code_verifier` phải tuân thủ định dạng và độ dài quy định; dùng `S256`, tránh `plain` trong triển khai mới.
- Không tạo giá trị bằng timestamp, bộ đếm, tên người dùng, email hoặc PRNG không an toàn.
- Không nhúng thông tin nhạy cảm, token hoặc URL ngoài vào `state`. Dùng state như một mã tương quan ngẫu nhiên; lưu dữ liệu giao dịch ở nơi phù hợp.
- Không tái sử dụng cùng `state`, `nonce` hoặc verifier giữa nhiều tab, người dùng hay lần thử đăng nhập.

### 3.2. Ràng buộc với trình duyệt

Đối với web server, có thể lưu giao dịch phía server và liên kết nó với cookie phiên trình duyệt đã khởi tạo yêu cầu. Callback chỉ được chấp nhận khi state khớp và cookie/phiên phù hợp. Cookie cần cấu hình `Secure`, `HttpOnly` và `SameSite` theo response mode và kiến trúc.

Đối với SPA, lưu từng giao dịch trong bộ nhớ hoặc cơ chế lưu trữ phù hợp với thiết kế; không dùng một biến toàn cục bị ghi đè khi mở tab mới. Cần bảo vệ dữ liệu khỏi XSS và giới hạn vòng đời. Với native app, liên kết callback với giao dịch đang chờ trên thiết bị và kiểm tra state cùng verifier tương ứng; dùng external user-agent và redirect URI đã xác minh khi nền tảng hỗ trợ.

## 4. Quy trình xử lý callback có kiểm soát

Một callback an toàn cần đi qua các bước theo thứ tự rõ ràng:

1. Nhận phản hồi tại redirect URI đã đăng ký qua HTTPS và xác định đúng response mode (`query` hoặc `form_post`) mà client đã yêu cầu.
2. Kiểm tra cấu trúc phản hồi: có đúng một trong `code` hoặc `error`; có `state` nếu client đã gửi state; không chấp nhận tham số trùng lặp hoặc cấu trúc mơ hồ.
3. Tìm giao dịch theo state và xác nhận giao dịch tồn tại, chưa hết hạn, chưa được dùng và thuộc đúng client/issuer/redirect URI.
4. Xác nhận callback gắn với phiên trình duyệt hoặc ngữ cảnh thiết bị đã khởi tạo giao dịch.
5. Chuyển trạng thái giao dịch một cách nguyên tử từ `PENDING` sang `PROCESSING`, để callback lặp hoặc đồng thời không xử lý lần thứ hai.
6. Nếu phản hồi có `error`, ghi nhận kết quả lỗi an toàn và kết thúc giao dịch; không hiển thị hoặc log nguyên văn dữ liệu không tin cậy.
7. Nếu có `code`, đổi code tại token endpoint đã xác định, dùng `code_verifier`, `redirect_uri` và client authentication phù hợp.
8. Nếu dùng OIDC, xác minh chữ ký ID token, issuer, audience, thời hạn, nonce và các điều kiện OIDC khác trước khi tạo phiên.
9. Đánh dấu giao dịch hoàn tất, xoay vòng session identifier và chuyển người dùng đến đường dẫn nội bộ đã kiểm tra.

```mermaid
flowchart TD
    A[Nhận callback] --> B{Cấu trúc phản hồi hợp lệ?}
    B -- Không --> X[Từ chối và ghi sự kiện an toàn]
    B -- Có --> C{Có state hợp lệ?}
    C -- Không --> X
    C -- Có --> D[Tìm giao dịch đang chờ]
    D --> E{Đúng client, issuer, phiên và chưa hết hạn?}
    E -- Không --> X
    E -- Có --> F{Chuyển PENDING sang PROCESSING thành công?}
    F -- Không --> X
    F -- Có --> G{Phản hồi chứa error?}
    G -- Có --> H[Kết thúc giao dịch với lỗi]
    G -- Không --> I[Đổi code bằng verifier của giao dịch]
    I --> J{Token response hợp lệ?}
    J -- Không --> K[Đánh dấu FAILED]
    J -- Có --> L{OIDC: ID token hợp lệ và nonce khớp?}
    L -- Không --> K
    L -- Có --> M[Tạo phiên mới và đánh dấu SUCCEEDED]
```

### 4.1. Dùng state một lần và xử lý đồng thời

Không chỉ kiểm tra state rồi để nguyên giao dịch ở trạng thái chờ. Hai callback giống nhau có thể đến gần như đồng thời. Nếu cả hai request đều đọc được `PENDING` trước khi một request cập nhật trạng thái, cả hai có thể cùng cố đổi code.

Dùng thao tác nguyên tử (transaction trong kho dữ liệu, compare-and-set hoặc cơ chế khóa phù hợp) để chỉ một request chuyển được giao dịch từ `PENDING` sang `PROCESSING`. Callback thứ hai phải bị từ chối hoặc xử lý như duplicate mà không thực hiện token exchange lần nữa.

Khi token endpoint timeout sau khi client đã gửi code, kết quả có thể không xác định: Authorization Server có thể đã tiêu thụ code nhưng phản hồi không đến được client. Không ghi lại code để retry thủ công và không mặc định có thể gửi lại. Đánh dấu giao dịch thất bại/không xác định theo chính sách, yêu cầu người dùng bắt đầu giao dịch mới nếu cần.

## 5. Callback không mong đợi cần bị từ chối

Callback không mong đợi là phản hồi không thể liên kết với một yêu cầu đang chờ hợp lệ. Ví dụ gồm:

- Không có state trong callback dù client đã gửi state.
- State không tồn tại, sai định dạng hoặc không khớp giao dịch đang chờ.
- State đã hết hạn hoặc đã được sử dụng.
- Callback đến từ phiên trình duyệt khác với phiên khởi tạo giao dịch.
- Callback có `code` và `error` cùng lúc, hoặc không có cả hai.
- Callback có nhiều tham số `state`, `code` hoặc `error` gây cách diễn giải mơ hồ.
- Callback dùng response mode khác với mode client đã yêu cầu.
- Code đến từ client, issuer hoặc redirect URI không đúng giao dịch.
- Callback được gửi lại sau khi người dùng đã đăng nhập hoặc đã hủy giao dịch.

Client không nên tự tạo giao dịch mới chỉ vì nhận callback không rõ nguồn. Hãy từ chối phản hồi, ghi nhận loại sự kiện không chứa bí mật và đưa người dùng về luồng bắt đầu đăng nhập an toàn nếu phù hợp.

## 6. Giao dịch bị tráo và các kiểu tấn công liên quan

### 6.1. Tráo state giữa hai giao dịch

Giả sử hai giao dịch A và B cùng tồn tại. Nếu callback chứa `code_A` nhưng `state_B`, client không được lấy verifier hoặc nonce của B để xử lý code A. Nếu ứng dụng chỉ kiểm tra “state có tồn tại” mà không ràng buộc code với cùng một giao dịch, callback có thể bị ghép sai.

**Kỳ vọng:** state phải tra ra duy nhất bản ghi giao dịch. Code, verifier, nonce, issuer, client và browser session phải thuộc bản ghi đó. Không ghép các giá trị từ những giao dịch khác nhau.

### 6.2. Login CSRF và account swapping

Trong login CSRF, kẻ tấn công có thể tìm cách khiến trình duyệt nạn nhân hoàn tất một luồng đăng nhập được khởi tạo trong ngữ cảnh của kẻ tấn công. Nếu ứng dụng không ràng buộc callback với giao dịch và phiên trình duyệt đã bắt đầu, nạn nhân có thể bị đăng nhập vào tài khoản của kẻ tấn công. Khi đó, nạn nhân có thể vô tình tải lên dữ liệu hoặc thực hiện thao tác trong tài khoản sai.

**Kỳ vọng:** callback phải khớp state của giao dịch do chính phiên trình duyệt hiện tại khởi tạo. Không chấp nhận state hợp lệ nhưng thuộc phiên khác. Sau khi đăng nhập, hiển thị danh tính đã xác thực để người dùng nhận biết tài khoản đang hoạt động.

### 6.3. Code injection hoặc code substitution

Code bị thay bằng code của một giao dịch khác có thể khiến client nhận danh tính hoặc quyền không như dự kiến. PKCE làm cho code chỉ đổi được khi có verifier của giao dịch đã tạo challenge tương ứng. Tuy nhiên, ứng dụng vẫn phải kiểm tra state, nonce và mọi claim token.

**Kỳ vọng:** code A chỉ được đổi với verifier A; ID token trả về phải có nonce A. Nếu một thành phần thay code hoặc tráo verifier giữa hai giao dịch, token exchange hoặc bước xác minh OIDC phải thất bại.

### 6.4. ID token replay hoặc nonce mismatch

Nếu ID token của một lần đăng nhập bị phát lại trong giao dịch khác, chữ ký có thể vẫn hợp lệ và thời hạn có thể chưa hết. RP phải đối chiếu claim `nonce` với nonce của giao dịch đang xử lý. Token không có nonce khi RP đã gửi nonce, hoặc nonce không khớp, phải bị từ chối theo quy tắc OIDC.

**Kỳ vọng:** nonce được tạo riêng cho từng yêu cầu; không dùng một nonce tĩnh cho nhiều lần đăng nhập. Không tạo phiên trước khi kiểm tra nonce.

### 6.5. Authorization Server mix-up

Ứng dụng hỗ trợ nhiều OP có nguy cơ nhầm lẫn phản hồi đến từ Authorization Server nào. Nếu client gửi code đến token endpoint của issuer sai hoặc xác minh token bằng khóa của issuer khác, có thể làm lộ code hoặc chấp nhận kết quả từ nguồn không dự kiến.

**Kỳ vọng:** giao dịch lưu issuer và endpoint đã xác định từ đầu. Nếu Authorization Server hỗ trợ authorization response issuer identification (`iss`, theo RFC 9207), kiểm tra giá trị này khớp issuer của giao dịch. Với triển khai nhiều issuer, có thể dùng redirect URI riêng cho từng issuer và luôn xác minh `iss` trong ID token. Không lấy token endpoint hoặc JWKS URI tùy ý từ callback.

## 7. Kiểm tra OIDC sau khi đổi code

Token exchange thành công chỉ chứng minh Authorization Server đã trả token. RP chưa được tạo phiên OIDC cho đến khi xác minh ID token. Các kiểm tra quan trọng gồm:

- Chữ ký hợp lệ bằng khóa lấy từ JWKS của issuer đã cấu hình.
- Thuật toán thuộc allowlist và phù hợp với loại khóa.
- `iss` khớp chính xác issuer của giao dịch.
- `aud` bao gồm `client_id` của RP; kiểm tra `azp` theo quy tắc OIDC khi áp dụng.
- `exp` chưa qua và các điều kiện thời gian khác hợp lệ.
- `nonce` trùng với nonce đã lưu trong đúng giao dịch.
- Nếu gọi UserInfo, `sub` trả về phải khớp `sub` trong ID token.

Không dùng access token thay cho ID token để xác nhận đăng nhập. Resource Server có bộ kiểm tra riêng cho access token: issuer, audience của API, thời hạn, scope/permission và chính sách tài nguyên.

## 8. Kiểm thử các tình huống callback bất thường

Kiểm thử cần bao gồm cả luồng thành công và các trường hợp âm tính. Dùng OP giả lập hoặc môi trường kiểm thử được kiểm soát để có thể tạo phản hồi sai, trùng, chậm và tráo mà không tác động tài khoản thật.

| # | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Callback hợp lệ có state, code và giao dịch đang chờ. | Đổi code bằng verifier đúng; xác minh ID token; tạo một phiên. |
| 2 | Thiếu state trong callback khi request đã gửi state. | Từ chối; không gọi token endpoint. |
| 3 | State ngẫu nhiên không có trong kho giao dịch. | Từ chối; không tạo phiên và không đổi code. |
| 4 | State thuộc giao dịch đã hết hạn. | Từ chối; yêu cầu bắt đầu giao dịch mới. |
| 5 | Callback được gửi lại sau khi giao dịch đã thành công. | Từ chối duplicate; không đổi code lần hai. |
| 6 | Hai callback giống nhau đến đồng thời. | Chỉ một request chuyển sang `PROCESSING` và thực hiện token exchange. |
| 7 | Code A đi kèm state B. | Không dùng verifier B để đổi code A; từ chối giao dịch. |
| 8 | Code A đi kèm verifier B. | Token endpoint từ chối do PKCE mismatch; client không tạo phiên. |
| 9 | ID token A trả về trong giao dịch B, nonce không khớp. | RP từ chối ID token và không tạo phiên. |
| 10 | Callback của trình duyệt A được gửi trong phiên trình duyệt B. | Từ chối vì không khớp browser session/giao dịch. |
| 11 | Phản hồi có cả `code` và `error`. | Từ chối cấu trúc phản hồi mơ hồ. |
| 12 | Phản hồi thiếu cả `code` và `error`. | Từ chối; ghi nhận lỗi định dạng. |
| 13 | Có nhiều tham số `state` hoặc `code`. | Từ chối tham số trùng lặp, không chọn tùy tiện giá trị đầu/cuối. |
| 14 | Người dùng từ chối consent và OP trả `error` cùng state hợp lệ. | Kết thúc đúng giao dịch với trạng thái từ chối; không đổi code. |
| 15 | Callback trả issuer `iss` không khớp giao dịch. | Từ chối trước khi gửi code đến token endpoint. |
| 16 | Token endpoint timeout sau khi gửi code. | Không log code hoặc retry mù; đánh dấu giao dịch không xác định/thất bại và khởi tạo lại khi cần. |
| 17 | Callback đến sau khi người dùng hủy đăng nhập. | Từ chối vì giao dịch không còn ở trạng thái chờ. |
| 18 | Hai tab đăng nhập hai tài khoản khác nhau hoàn tất đảo thứ tự. | Mỗi callback hoàn tất đúng giao dịch và đúng tài khoản của tab tương ứng. |

### 8.1. Kiểm thử hai giao dịch song song

Đây là ca kiểm thử quan trọng vì lỗi ghi đè state/verifier thường không xuất hiện khi chỉ thử một lần đăng nhập:

1. Mở hai browser context độc lập hoặc hai tab theo thiết kế ứng dụng.
2. Khởi tạo giao dịch A và B; ghi nhận state, nonce, verifier ở phía test harness, không ghi bí mật vào log sản phẩm.
3. Trả callback B trước callback A để đảo thứ tự hoàn tất.
4. Xác nhận callback B chỉ dùng verifier/nonce B và callback A chỉ dùng verifier/nonce A.
5. Lặp lại bằng cách tráo state, code hoặc ID token giữa A và B.
6. Xác nhận mọi trường hợp tráo đều bị từ chối và không tạo phiên sai tài khoản.

### 8.2. Kiểm thử callback lặp và cạnh tranh

- Gửi cùng một callback hai lần liên tiếp.
- Gửi cùng một callback đồng thời qua hai request.
- Gửi callback sau khi giao dịch chuyển sang `PROCESSING`, `SUCCEEDED`, `FAILED` hoặc đã hết hạn.
- Mô phỏng timeout ở token endpoint rồi gửi lại callback cũ.

Kết quả cần bảo đảm mỗi giao dịch chỉ được xử lý một lần. Không có trường hợp hai request cùng tạo hai session hoặc dùng cùng code để đổi token.

## 9. Kiểm thử tự động và tiêu chí quan sát

Có thể chia kiểm thử thành ba lớp:

| Lớp kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra bộ phân tích callback và quản lý trạng thái giao dịch. | Thiếu state, state trùng, hết hạn, status không phải `PENDING`, response có cả code và error. |
| Integration test | Kiểm tra client trao đổi với OP giả lập và token endpoint. | PKCE mismatch, nonce mismatch, issuer sai, token endpoint timeout, code đã dùng. |
| End-to-end test | Kiểm tra browser session và luồng người dùng thực tế. | Hai tab, hai tài khoản, callback đảo thứ tự, cookie SameSite, hủy đăng nhập rồi nhận callback muộn. |

Các tiêu chí quan sát quan trọng:

- Mỗi giao dịch có định danh riêng và trạng thái chuyển đổi có kiểm soát.
- Chỉ callback gắn với giao dịch `PENDING` và browser session đúng mới được xử lý.
- Token endpoint không được gọi khi state, issuer hoặc cấu trúc callback sai.
- PKCE verifier và nonce được lấy từ cùng bản ghi giao dịch với state đã xác minh.
- Không tạo phiên nếu bất kỳ bước xác minh nào thất bại.
- Log chỉ chứa transaction ID, loại lỗi và kết quả; không chứa code, verifier, token hoặc cookie.
- Callback trùng hoặc đến muộn không tạo side effect lần hai.

### 9.1. Giả mã xử lý callback

```text
function handleCallback(request, browserSession):
    response = parseExpectedResponseMode(request)
    require response.hasExactlyOneOf("code", "error")
    require response.hasExactlyOne("state")

    transaction = findTransaction(response.state)
    require transaction exists
    require transaction.status == PENDING
    require transaction.notExpired()
    require transaction.clientId == configuredClientId
    require transaction.browserSession == browserSession.id
    require responseIssuerMatches(transaction, response.iss)

    require atomicallyTransition(transaction, PENDING, PROCESSING)

    if response.error exists:
        markFailed(transaction, safeErrorCategory(response.error))
        return showSafeLoginError()

    tokenResponse = exchangeCode(
        code = response.code,
        verifier = transaction.codeVerifier,
        redirectUri = transaction.redirectUri,
        issuer = transaction.issuer
    )

    if transaction.usesOidc:
        claims = verifyIdToken(tokenResponse.idToken, transaction.issuer)
        require claims.nonce == transaction.nonce
        require claims.audience includes transaction.clientId

    createNewApplicationSession()
    markSucceeded(transaction)
    return redirectToValidatedInternalPath(transaction.returnPath)
```

Đây là giả mã để mô tả các điều kiện cần kiểm tra. Triển khai thực tế phải dùng thư viện OAuth/OIDC đã được kiểm chứng, xử lý lỗi và trạng thái nguyên tử trong kho dữ liệu phù hợp, xác minh chữ ký/issuer/audience/thời hạn đầy đủ và không tự viết thuật toán mật mã.

## 10. Xử lý lỗi mà không làm lộ dữ liệu

Callback có thể trả `error`, ví dụ người dùng từ chối consent hoặc yêu cầu không hợp lệ. Client cần xác minh state trước khi gắn lỗi với một giao dịch đang chờ. Không phản chiếu nguyên văn `error_description` vào HTML hoặc log nếu chưa lọc; dữ liệu đó đến từ bên ngoài và có thể chứa nội dung không an toàn.

Log nên ghi:

```json
{
  "event": "oauth_callback_rejected",
  "transaction_id": "txn-91bd",
  "reason": "state_mismatch",
  "issuer_id": "corporate-idp",
  "timestamp": "2026-12-04T10:30:00Z"
}
```

Không ghi authorization code, state đầy đủ, nonce, verifier, access token, refresh token, ID token hoặc cookie phiên. Nếu cần đối chiếu state trong vận hành, chỉ dùng mã tương quan riêng hoặc giá trị băm có kiểm soát, không lưu giá trị bí mật gốc.

## 11. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
| --- | --- | --- |
| Dùng một state/verifier toàn cục cho mọi tab | Giao dịch có thể ghi đè và ghép code sai. | Lưu trạng thái riêng cho từng giao dịch. |
| Chỉ kiểm tra state có tồn tại | State của phiên khác hoặc giao dịch khác có thể bị chấp nhận. | Ràng buộc state với client, issuer, redirect URI và browser session. |
| Không đánh dấu state đã dùng | Callback phát lại có thể tạo side effect hoặc session lần nữa. | Chuyển trạng thái nguyên tử và chỉ xử lý một lần. |
| PKCE verifier dùng chung | Code của giao dịch khác có thể được đổi nếu verifier bị tái sử dụng. | Tạo verifier riêng cho mỗi authorization request. |
| Dùng nonce tĩnh | ID token cũ có thể được đưa vào giao dịch mới. | Tạo nonce mới cho mỗi yêu cầu OIDC và đối chiếu chính xác. |
| Tạo phiên trước khi xác minh ID token | Người dùng có thể được đăng nhập bằng kết quả xác thực không hợp lệ. | Chỉ tạo phiên sau toàn bộ kiểm tra OIDC. |
| Chấp nhận callback không có state | Mất khả năng liên kết phản hồi với yêu cầu đã khởi tạo. | Từ chối callback khi state đã được gửi nhưng bị thiếu hoặc sai. |
| Tin issuer/endpoint lấy từ callback | Có thể gửi code đến token endpoint sai hoặc chấp nhận OP giả. | Lưu issuer và endpoint từ cấu hình tin cậy trong giao dịch. |
| Retry code sau timeout không kiểm soát | Code có thể đã bị tiêu thụ; kết quả khó xác định. | Đánh dấu giao dịch không xác định/thất bại và bắt đầu giao dịch mới khi cần. |
| Chọn tùy tiện tham số trùng lặp | Parser và proxy có thể hiểu khác nhau, dẫn đến parameter pollution. | Từ chối tham số nhạy cảm xuất hiện nhiều lần. |

## 12. Checklist kiểm thử callback và giao dịch

**Tạo giao dịch**

- [ ] Mỗi authorization request có `state`, `nonce` và PKCE verifier riêng.
- [ ] Dùng CSPRNG và PKCE `S256`; không dùng giá trị tĩnh hoặc dễ đoán.
- [ ] Lưu issuer, client, redirect URI, browser session và thời hạn cùng giao dịch.
- [ ] Lưu trạng thái giao dịch độc lập giữa các tab, thiết bị và người dùng.

**Xử lý callback**

- [ ] Từ chối callback thiếu state, state sai, hết hạn hoặc đã sử dụng.
- [ ] Kiểm tra callback thuộc đúng browser session/giao dịch.
- [ ] Từ chối tham số trùng lặp hoặc phản hồi có cấu trúc mơ hồ.
- [ ] Dùng đúng verifier của giao dịch để đổi code.
- [ ] Kiểm tra issuer phản hồi và chỉ dùng token endpoint đã cấu hình.
- [ ] Xác minh ID token, bao gồm nonce, trước khi tạo phiên.
- [ ] Dùng chuyển trạng thái nguyên tử để ngăn callback lặp/đồng thời.

**Bộ kiểm thử**

- [ ] Có test callback hợp lệ, callback muộn, callback lặp và callback không có giao dịch.
- [ ] Có test hai tab hoàn tất đảo thứ tự.
- [ ] Có test tráo state, code, verifier và ID token giữa hai giao dịch.
- [ ] Có test callback từ browser session khác và issuer khác.
- [ ] Có test lỗi consent, token endpoint timeout và code đã sử dụng.
- [ ] Xác nhận không tạo session hoặc gọi API khi callback không hợp lệ.
- [ ] Xác nhận log không chứa code, verifier, token, nonce hoặc cookie.

Một callback chỉ được chấp nhận khi nó khớp chính xác với giao dịch đang chờ do client khởi tạo. Khi kiểm thử, hãy cố tình đảo thứ tự hai giao dịch, tráo từng giá trị liên kết và gửi lại callback nhiều lần. Ứng dụng phải từ chối mọi phản hồi không khớp, không tạo phiên sai người dùng và không để việc xử lý đồng thời làm một giao dịch được sử dụng hơn một lần.
