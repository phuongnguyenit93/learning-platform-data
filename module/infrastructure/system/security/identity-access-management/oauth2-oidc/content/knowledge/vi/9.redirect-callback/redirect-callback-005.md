# Kiểm tra issuer và phòng chống authorization server mix-up

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, một client có thể kết nối với nhiều authorization server (AS) hoặc OpenID Provider (OP). Mỗi issuer đại diện cho một miền tin cậy, có endpoint, khóa ký, chính sách xác thực và người dùng riêng. Khi client không xác định chính xác authorization response đến từ issuer nào, nó có thể nhầm lẫn giữa các máy chủ, gửi authorization code đến sai token endpoint hoặc chấp nhận kết quả xác thực từ nhà cung cấp không mong muốn.

**Authorization server mix-up** là nhóm tấn công khai thác sự nhầm lẫn đó. Kẻ tấn công tìm cách khiến client gắn một authorization response với sai issuer hoặc dùng endpoint của một AS khác với AS đã xử lý request. Biện pháp phòng vệ cốt lõi là ràng buộc mỗi giao dịch với issuer dự kiến, xác minh issuer trong response theo cơ chế được hỗ trợ và chọn token endpoint từ cấu hình tin cậy tương ứng.

OAuth 2.0 cung cấp cơ chế ủy quyền; OpenID Connect (OIDC) bổ sung xác thực danh tính. Bài học này áp dụng cho web, SPA, mobile và dịch vụ nói chung, ở mức giao thức và kiến trúc bảo mật; không đi vào kiến thức riêng Java hoặc Spring Security.

## 1. Issuer là gốc của miền tin cậy

**Issuer** là định danh của authorization server hoặc OpenID Provider phát hành metadata, token và các tuyên bố liên quan. Trong OIDC, issuer thường là một URL HTTPS được công bố trong discovery metadata và xuất hiện trong claim **iss** của ID token.

Ví dụ minh họa hai issuer độc lập:

~~~text
https://login.corp.example
https://accounts.partner.example
~~~

Hai issuer có thể cùng hỗ trợ OAuth 2.0/OIDC nhưng vẫn là hai miền tin cậy khác nhau. Mỗi issuer có thể có:

- Authorization endpoint và token endpoint riêng.
- Bộ khóa ký riêng, thường được công bố qua JWKS URI.
- Client registration, redirect URI và policy consent riêng.
- Cơ sở dữ liệu người dùng, quy trình MFA và chính sách phiên riêng.
- Quy tắc cấp scope, audience và claim khác nhau.

Client không được xem các issuer là có thể thay thế cho nhau chỉ vì chúng dùng cùng giao thức. Một token do issuer A phát hành không tự động được tin tại issuer B hoặc tại API chỉ chấp nhận token của B.

Nếu ứng dụng chỉ kết nối một issuer được cấu hình cố định, việc chọn issuer tương đối đơn giản. Nếu ứng dụng hỗ trợ nhiều tổ chức, nhiều tenant hoặc đăng nhập bằng nhiều nhà cung cấp, client cần giữ rõ issuer dự kiến trong từng giao dịch.

## 2. Authorization server mix-up là gì?

Mix-up xảy ra khi client bắt đầu một authorization request với một AS nhưng sau đó xử lý response hoặc gửi code theo cách gắn nhầm với AS khác. Rủi ro tăng lên khi một client dùng chung callback cho nhiều issuer và không có cơ chế đáng tin cậy để nhận diện issuer của authorization response.

Một kịch bản khái quát:

1. Client hỗ trợ cả AS đáng tin cậy A và AS do kẻ tấn công kiểm soát hoặc có cấu hình không đáng tin cậy M.
2. Người dùng bắt đầu đăng nhập qua một giao dịch mà client dự định gửi đến A.
3. Do thiết kế lựa chọn issuer hoặc callback thiếu ràng buộc, client nhận authorization response nhưng không xác định chắc chắn response thuộc A hay M.
4. Client chọn token endpoint dựa trên issuer bị nhầm hoặc dùng một endpoint không khớp với giao dịch ban đầu.
5. Authorization code hoặc thông tin giao dịch có thể bị gửi đến sai máy chủ; kẻ tấn công có cơ hội lấy code, token hoặc gây nhầm lẫn danh tính tùy luồng và cấu hình.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant A as Authorization Server A
    participant M as Authorization Server M
    Note over C,A: Giao dịch dự kiến thuộc issuer A
    C->>U: Chuyển hướng qua authorization request
    U->>M: Bị dẫn đến issuer M trong tình huống bị thao túng
    M->>U: Authorization response về callback dùng chung
    U->>C: Callback chứa code
    Note over C: Nếu không xác định issuer đúng
    C->>M: Có thể gửi code đến token endpoint sai
    M->>C: Response do issuer không mong muốn kiểm soát
~~~

Sơ đồ chỉ mô tả rủi ro ở mức khái niệm, không phải chuỗi bước bắt buộc của mọi biến thể tấn công. Điểm yếu chung là client không duy trì được mối liên hệ đáng tin cậy giữa issuer đã chọn, authorization request, callback và token endpoint.

Mix-up không chỉ là lỗi giao diện đăng nhập. Nó là lỗi quản lý ranh giới tin cậy và lựa chọn endpoint. Một ứng dụng có thể xác minh chữ ký token đúng cách nhưng vẫn gửi code đến sai token endpoint trước khi có token để xác minh.

## 3. Vì sao state và PKCE chưa đủ để nhận diện issuer?

**state** liên kết callback với giao dịch do client khởi tạo và giúp phòng chống CSRF. **PKCE** ràng buộc authorization code với code_verifier của client. Cả hai rất quan trọng, nhưng không tự xác định response thuộc issuer nào.

- State có thể khớp với giao dịch đang chờ nhưng response vẫn đến từ issuer không đúng nếu client không kiểm tra issuer.
- PKCE có thể ngăn bên khác đổi code nếu họ không có verifier, nhưng không cho client biết authorization server nào đã phát hành response.
- Nonce liên kết ID token với yêu cầu OIDC và giúp phát hiện token bị phát lại hoặc tráo, nhưng việc kiểm tra ID token diễn ra sau khi client đã đổi code lấy token.
- Kiểm tra chữ ký ID token theo khóa của một issuer là cần thiết, nhưng nếu client đã gửi code đến sai token endpoint thì việc lựa chọn endpoint sai đã xảy ra trước bước đó.

Vì vậy, client cần một cơ chế issuer binding có thể kiểm tra ngay ở authorization response hoặc một redirect URI riêng để phân biệt issuer. PKCE, state, nonce và issuer validation bổ sung cho nhau, mỗi cơ chế xử lý một rủi ro khác nhau.

## 4. Ràng buộc issuer trong transaction record

Trước khi chuyển user agent đến authorization endpoint, client nên tạo transaction record chứa issuer dự kiến và các dữ liệu của giao dịch. Không suy ra issuer từ callback hoặc một tham số không đáng tin cậy sau khi response đến.

Một bản ghi giao dịch có thể chứa:

| Trường | Mục đích |
|---|---|
| transaction_id | Định danh nội bộ của lần đăng nhập |
| state | Giá trị liên kết authorization response với giao dịch |
| issuer | Issuer đã được chọn và tin cậy khi bắt đầu giao dịch |
| authorization_endpoint | Endpoint lấy từ metadata của issuer đã xác minh |
| token_endpoint | Endpoint tương ứng với issuer dự kiến |
| client_id | Client registration dùng cho issuer đó |
| redirect_uri | Callback đã gửi trong authorization request |
| code_verifier | PKCE verifier của giao dịch |
| nonce | Nonce OIDC, nếu yêu cầu xác thực |
| created_at / expires_at | Thời hạn giao dịch |
| browser/session binding | Liên kết giao dịch với phiên hoặc ngữ cảnh khởi tạo |
| status | pending, processing, completed hoặc failed |

Các trường cụ thể phụ thuộc kiến trúc, nhưng client phải lưu đủ thông tin để khôi phục chính xác cấu hình issuer và endpoint khi callback quay lại.

Ví dụ hai giao dịch đồng thời:

~~~text
Transaction A
  state: state-A
  issuer: https://login.corp.example
  token_endpoint: https://login.corp.example/oauth2/token
  client_id: portal-corp
  redirect_uri: https://app.example.com/callback/corp

Transaction B
  state: state-B
  issuer: https://accounts.partner.example
  token_endpoint: https://accounts.partner.example/connect/token
  client_id: portal-partner
  redirect_uri: https://app.example.com/callback/partner
~~~

Callback A phải được xử lý bằng transaction A và token endpoint của issuer A. Callback B phải dùng transaction B. Không lấy token endpoint từ một biến toàn cục hoặc từ issuer mà trình duyệt tự gửi về nếu giá trị đó chưa được đối chiếu với giao dịch đã lưu.

## 5. Biện pháp thứ nhất: dùng redirect URI riêng cho từng issuer

Một cách phòng vệ rõ ràng là đăng ký redirect URI khác nhau cho từng authorization server. Callback cho issuer A và issuer B có path hoặc URI riêng; client có thể xác định issuer dự kiến từ route callback đã đăng ký và transaction record tương ứng.

Ví dụ:

| Issuer | Redirect URI |
|---|---|
| Corp IdP | https://app.example.com/oidc/callback/corp |
| Partner IdP | https://app.example.com/oidc/callback/partner |

Khi callback đến đường dẫn /oidc/callback/corp, client chỉ tìm giao dịch đã khởi tạo với issuer Corp. Nếu state không tồn tại, issuer không khớp hoặc callback đến route không thuộc giao dịch, client từ chối response.

Các nguyên tắc triển khai:

- Đăng ký URI cụ thể ở từng issuer; không dùng wildcard để gom mọi callback.
- Gắn route callback với một issuer đã cấu hình, không nhận issuer tùy ý từ query để quyết định token endpoint.
- Khi nhận callback, vẫn kiểm tra state, transaction status, redirect URI và issuer dự kiến.
- Không cho phép open redirect sau callback hoặc chuyển tiếp code đến URL do người dùng điều khiển.
- Nếu callback route được dùng chung bởi nhiều tenant, cần một cơ chế issuer binding bổ sung và transaction lookup an toàn.

Redirect URI riêng giúp phân biệt issuer trước khi đổi code. Nó không thay thế kiểm tra state, PKCE hoặc xác minh token. Nếu server cấu hình redirect URI lỏng hoặc client dùng route chung ở một lớp proxy không đáng tin cậy, lợi ích phân tách có thể bị mất.

## 6. Biện pháp thứ hai: authorization response issuer parameter (RFC 9207)

RFC 9207 định nghĩa tham số **iss** trong authorization response để authorization server chỉ ra issuer đã phát hành response. Khi client hỗ trợ cơ chế này, authorization response có thể chứa tham số issuer cùng code và state.

Ví dụ response minh họa:

~~~text
https://app.example.com/oidc/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE&iss=https%3A%2F%2Flogin.corp.example
~~~

Client phải:

1. Tìm transaction record theo state.
2. Lấy issuer dự kiến đã lưu trong record.
3. Đọc tham số iss trong authorization response.
4. So sánh chính xác iss nhận được với issuer dự kiến.
5. Từ chối response nếu iss thiếu trong trường hợp client yêu cầu cơ chế này, không hợp lệ hoặc không khớp.
6. Chỉ sau khi issuer được xác nhận, mới dùng token endpoint đã gắn với issuer đó để đổi code.

Giá trị iss phải được so sánh với issuer đã cấu hình theo quy tắc chính xác của giao thức. Không tự chuẩn hóa tùy tiện, bỏ path, đổi scheme hoặc so sánh chỉ hostname vì điều đó có thể làm hai issuer khác nhau bị coi là một. Cần dùng issuer identifier đã được xác minh trong metadata.

RFC 9207 bổ sung tín hiệu issuer trong authorization response. Client chỉ nên dựa vào nó khi authorization server và client đều hỗ trợ, và phải thực thi kiểm tra thay vì chỉ ghi log. Nếu response không có iss trong một triển khai yêu cầu tham số này, client cần từ chối hoặc dùng một phương án phân biệt issuer khác đã được thiết kế rõ ràng.

## 7. Xác minh issuer trong OIDC ID token

Với OIDC, ID token chứa claim **iss** để xác định OP phát hành token. Client phải xác minh chữ ký ID token bằng khóa tin cậy của issuer tương ứng và kiểm tra claim iss khớp chính xác với issuer dự kiến.

Các kiểm tra ID token thường gồm:

- Chữ ký hợp lệ theo thuật toán được cho phép và khóa thuộc JWKS của issuer tin cậy.
- iss khớp issuer đã lưu trong transaction record.
- aud chứa client_id của ứng dụng; nếu có nhiều audience, kiểm tra azp theo quy tắc OIDC.
- exp chưa hết hạn; iat và các thời điểm liên quan hợp lệ.
- nonce khớp nonce đã lưu nếu authorization request có gửi nonce.
- Các claim bổ sung như auth_time hoặc acr được kiểm tra khi policy yêu cầu.

Tuy nhiên, claim iss trong ID token chỉ xuất hiện sau khi client đổi authorization code. Nó là một lớp xác minh quan trọng cho kết quả OIDC nhưng không phải lúc nào cũng đủ để ngăn việc gửi code đến sai token endpoint. Để ngăn mix-up trước token exchange, client cần redirect URI riêng theo issuer hoặc kiểm tra authorization response iss theo RFC 9207, cùng transaction binding.

Không dùng ID token như access token để gọi API. API cần xác minh access token theo audience và profile dành cho resource server. Xác minh ID token giúp client xác nhận sự kiện đăng nhập; nó không thay thế việc xác minh quyền truy cập tài nguyên.

## 8. Lấy metadata và endpoint từ issuer đáng tin cậy

Client thường dùng OpenID Connect Discovery hoặc metadata của authorization server để lấy authorization endpoint, token endpoint, JWKS URI và các khả năng được hỗ trợ. Metadata chỉ đáng tin khi gắn với issuer đã được client tin cậy và kiểm tra đúng.

Quy trình an toàn:

1. Xác định issuer từ cấu hình đáng tin cậy, danh sách nhà cung cấp đã được quản trị hoặc lựa chọn tenant đã được kiểm tra.
2. Lấy metadata từ discovery location được xác định theo issuer và quy tắc chuẩn tương ứng.
3. Xác minh trường issuer trong metadata khớp chính xác issuer đã chọn.
4. Lưu authorization endpoint, token endpoint, JWKS URI và các capability gắn với issuer đó.
5. Khi bắt đầu giao dịch, lưu tham chiếu issuer và cấu hình endpoint tương ứng vào transaction record.
6. Khi callback đến, lấy lại endpoint từ cấu hình đã lưu hoặc cache tin cậy của issuer đó; không chọn endpoint mới dựa trên dữ liệu tùy ý từ callback.

Không thực hiện discovery từ URL do người dùng nhập mà không có kiểm soát. Nếu ứng dụng cho phép thêm issuer tùy ý, cần quy trình phê duyệt hoặc allowlist, kiểm tra HTTPS, chống SSRF và giới hạn nơi server được phép kết nối. Discovery metadata không phải bằng chứng rằng một issuer bất kỳ được tổ chức tin cậy.

Ví dụ metadata có thể chứa:

~~~json
{
  "issuer": "https://login.corp.example",
  "authorization_endpoint": "https://login.corp.example/oauth2/authorize",
  "token_endpoint": "https://login.corp.example/oauth2/token",
  "jwks_uri": "https://login.corp.example/.well-known/jwks.json"
}
~~~

Đây là metadata minh họa. Client phải xác minh issuer và nguồn metadata trước khi sử dụng endpoint. Không ghép authorization endpoint của issuer A với token endpoint của issuer B chỉ vì hai endpoint có cùng định dạng hoặc cùng nhà cung cấp phần mềm.

## 9. Xử lý callback an toàn trong hệ thống nhiều issuer

Một callback handler hỗ trợ nhiều issuer cần thực hiện các kiểm tra theo thứ tự. Không đổi code trước khi đã xác định callback thuộc transaction và issuer nào.

~~~mermaid
flowchart TD
    A[Nhận authorization response] --> B{Có state hợp lệ?}
    B -- Không --> X[Từ chối response]
    B -- Có --> C[Tìm transaction record]
    C --> D{Transaction tồn tại, pending và chưa hết hạn?}
    D -- Không --> X
    D -- Có --> E{Callback route khớp redirect_uri đã lưu?}
    E -- Không --> X
    E -- Có --> F{Issuer response khớp issuer dự kiến?}
    F -- Không --> X
    F -- Có --> G[Lấy token endpoint từ cấu hình issuer đã lưu]
    G --> H[Gửi code và PKCE verifier]
    H --> I{Token response hợp lệ?}
    I -- Không --> J[Đánh dấu failed và xử lý lỗi]
    I -- Có --> K[Xác minh token và ID token nếu dùng OIDC]
    K --> L[Đánh dấu completed và tạo phiên]
~~~

Một trình tự xử lý nên gồm:

1. Nhận callback tại redirect URI đã đăng ký.
2. Xác minh state và tìm transaction record tương ứng.
3. Kiểm tra giao dịch chưa hết hạn, chưa bị tiêu thụ và thuộc đúng browser/session.
4. Kiểm tra callback route hoặc redirect URI khớp giao dịch.
5. Kiểm tra authorization response iss theo RFC 9207 nếu được sử dụng; nếu dùng redirect URI riêng, xác nhận route gắn với issuer dự kiến.
6. Chỉ lấy token endpoint từ cấu hình issuer đã xác minh.
7. Gửi authorization code, redirect_uri và code_verifier đến token endpoint đúng.
8. Xác minh token response; với OIDC, xác minh chữ ký và claim ID token, bao gồm iss, aud, exp và nonce.
9. Tạo phiên ứng dụng theo policy và đánh dấu giao dịch hoàn tất.
10. Xóa code, verifier và dữ liệu giao dịch nhạy cảm khỏi nơi lưu tạm.

Nếu response chứa error như access_denied, client vẫn phải kiểm tra state và issuer trước khi gắn lỗi với giao dịch. Không để một callback lỗi từ issuer M hủy giao dịch hợp lệ của issuer A hoặc thay đổi trạng thái tài khoản đang đăng nhập.

## 10. Kết hợp issuer binding với state, PKCE và nonce

Mỗi cơ chế có mục tiêu riêng:

| Cơ chế | Bảo vệ điều gì? | Điều nó không tự giải quyết |
|---|---|---|
| state | Liên kết callback với giao dịch client đã khởi tạo; giảm CSRF | Không tự xác định issuer nếu response không được ràng buộc |
| PKCE | Ràng buộc code với verifier của client | Không tự xác nhận authorization server nào đã phát hành response |
| OIDC nonce | Liên kết ID token với Authentication Request | Không nhất thiết ngăn code bị gửi đến sai token endpoint trước khi nhận ID token |
| Authorization response iss | Cho client biết issuer của response để đối chiếu giao dịch | Chỉ có tác dụng nếu client xác minh và provider hỗ trợ đúng chuẩn |
| Redirect URI riêng theo issuer | Phân biệt callback theo AS ngay ở front-channel | Không thay thế state, PKCE hoặc xác minh ID token |
| ID token iss | Xác minh OP phát hành ID token | Có thể được kiểm tra sau token exchange |

Client nên tạo state, code_verifier và nonce độc lập cho từng giao dịch. Transaction record phải chứa issuer dự kiến, client_id, redirect_uri, token endpoint tin cậy và các giá trị bảo vệ liên quan. Không dùng một biến toàn cục cho issuer hoặc token endpoint nếu nhiều lần đăng nhập có thể chạy đồng thời.

## 11. Các lỗi cấu hình thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
|---|---|---|
| Dùng callback chung nhưng không kiểm tra issuer | Response từ AS khác có thể bị nhầm với giao dịch dự kiến | Dùng redirect URI riêng hoặc RFC 9207 iss |
| Chọn token endpoint từ query tùy ý | Code có thể bị gửi đến endpoint do kẻ tấn công chọn | Lấy endpoint từ transaction record và metadata tin cậy |
| Tin issuer chỉ theo hostname | Hai issuer khác path hoặc tenant có thể bị coi là một | So sánh issuer identifier chính xác |
| Dùng state như bằng chứng issuer | State hợp lệ không chứng minh response đến từ AS dự kiến | Kết hợp state với issuer binding |
| Chỉ kiểm tra ID token iss sau token exchange | Việc gửi code sai endpoint có thể đã xảy ra | Kiểm tra response iss hoặc dùng redirect URI riêng trước khi đổi code |
| Dùng metadata từ URL không tin cậy | Có thể kết nối nhầm AS hoặc tạo SSRF | Allowlist issuer, kiểm tra nguồn và HTTPS |
| Dùng chung client registration cho mọi issuer | Khó phân biệt policy, redirect và credential | Tách registration hoặc cấu hình rõ theo issuer |
| Không kiểm tra issuer trong ID token | Có thể chấp nhận danh tính từ OP không mong muốn | Xác minh chữ ký, iss và các claim OIDC |
| Dùng chung transaction state giữa nhiều issuer | Callback có thể bị ghép nhầm | Lưu issuer và state riêng cho từng giao dịch |

## 12. Ví dụ: cổng nhân viên hỗ trợ đăng nhập bằng hai nhà cung cấp

Một cổng nhân viên cho phép đăng nhập bằng IdP nội bộ hoặc tài khoản đối tác. Hai issuer đã được quản trị và đăng ký riêng. Khi người dùng chọn IdP nội bộ, client tạo transaction với issuer nội bộ, client_id và redirect URI nội bộ. Khi người dùng chọn IdP đối tác, client tạo transaction khác với issuer đối tác và callback tương ứng.

Khi callback nội bộ đến, client tìm transaction bằng state, kiểm tra callback route, đối chiếu issuer response nếu provider hỗ trợ RFC 9207 và lấy token endpoint nội bộ từ transaction record. Sau khi đổi code, client xác minh ID token có iss đúng issuer nội bộ, aud đúng client và nonce khớp. Callback đối tác được xử lý độc lập theo cấu hình của đối tác.

Nếu callback nội bộ lại mang issuer đối tác hoặc đến route đối tác, client từ chối response và ghi nhận sự kiện bảo mật. Client không thử gửi code đến token endpoint còn lại để xem endpoint nào chấp nhận. Việc lựa chọn endpoint phải được quyết định trước khi redirect và được giữ nguyên trong suốt giao dịch.

Sau khi xác thực thành công, ứng dụng ánh xạ danh tính theo cặp issuer và subject đã xác minh. Không tự động gộp hai tài khoản chỉ vì email giống nhau; hai issuer có thể cấp cùng email cho các chủ thể khác nhau hoặc có chính sách xác minh email khác nhau.

## 13. Checklist triển khai

Trước khi bật đăng nhập nhiều issuer, cần xác nhận:

- [ ] Issuer được chọn từ cấu hình hoặc danh sách nhà cung cấp đáng tin cậy.
- [ ] Metadata discovery được lấy từ nguồn phù hợp và trường issuer khớp chính xác issuer đã cấu hình.
- [ ] Authorization endpoint, token endpoint và JWKS URI được gắn với cùng issuer.
- [ ] Transaction record lưu issuer dự kiến, client_id, redirect_uri, state, PKCE verifier và nonce nếu dùng OIDC.
- [ ] Có redirect URI riêng cho từng issuer hoặc kiểm tra authorization response iss theo RFC 9207.
- [ ] Response thiếu hoặc sai issuer bị từ chối theo policy; không tự đoán issuer.
- [ ] Token endpoint được chọn từ transaction record/cấu hình đã xác minh, không từ URL hoặc tham số không tin cậy.
- [ ] State được kiểm tra, transaction chỉ được tiêu thụ một lần và có TTL.
- [ ] PKCE S256 được áp dụng cho Authorization Code Flow.
- [ ] ID token được xác minh chữ ký, iss, aud, exp và nonce theo OIDC.
- [ ] Không ghi authorization code, token, verifier hoặc dữ liệu nhạy cảm vào log.
- [ ] Có kiểm thử cho callback sai issuer, issuer thiếu, state sai, callback route sai, token endpoint sai và nhiều giao dịch đồng thời.

## 14. Những điểm cần ghi nhớ

- Issuer xác định miền tin cậy của authorization server hoặc OpenID Provider.
- Authorization server mix-up xảy ra khi client nhầm issuer hoặc dùng response/endpoint của sai AS.
- State, PKCE và nonce giải quyết các rủi ro khác nhau; không cơ chế nào tự thay thế issuer binding.
- Có thể dùng redirect URI riêng theo issuer hoặc authorization response iss theo RFC 9207 để phân biệt issuer trước token exchange.
- Discovery metadata phải gắn với issuer đã được tin cậy; authorization endpoint, token endpoint và JWKS URI phải thuộc cùng cấu hình issuer.
- Client cần lưu issuer và endpoint dự kiến trong transaction record, rồi chọn token endpoint từ bản ghi đã xác minh.
- Với OIDC, ID token phải được xác minh chữ ký và claim iss, aud, exp, nonce; kiểm tra này bổ sung cho issuer binding ở authorization response.
- Không tự động gộp tài khoản giữa nhiều issuer chỉ dựa trên email.

Khi một client hỗ trợ nhiều authorization server, hãy luôn xác định issuer nào đã khởi tạo giao dịch, response có chứng minh đúng issuer đó hay không và token endpoint nào đã được gắn với giao dịch. Giữ nhất quán ba thông tin này giúp ngăn authorization code và kết quả xác thực bị xử lý trong sai miền tin cậy.

