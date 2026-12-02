# state, nonce và liên kết với phiên ứng dụng

Một phản hồi đăng nhập hợp lệ cần thuộc về đúng giao dịch mà ứng dụng đã khởi tạo cho đúng trình duyệt. Chỉ có authorization code, hoặc chỉ có một ID token được Keycloak ký, chưa đủ để ứng dụng biết rằng phản hồi đó là kết quả đang được chờ trong phiên hiện tại.

`state` và `nonce` giúp tạo các liên kết khác nhau trong OIDC. Chúng cần được quản lý cùng phiên ứng dụng, PKCE và trạng thái giao dịch, thay vì chỉ được thêm vào URL cho đủ tham số.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt giao dịch đăng nhập, phiên ứng dụng và phiên SSO tại Keycloak.
- Giải thích vai trò của `state`, `nonce` và PKCE trong Authorization Code Flow.
- Thiết kế dữ liệu giao dịch gắn với trình duyệt, có thời hạn và chỉ được xử lý một lần.
- Xác định các bước kiểm tra callback trước khi tạo phiên đã xác thực.
- Xử lý nhiều tab, cookie bị chặn, timeout và triển khai nhiều instance.
- Nhận diện lỗi dùng state có chữ ký nhưng không ràng buộc phiên, nonce dùng lại hoặc callback không kiểm tra đầy đủ.

Bài học tập trung vào client OIDC tích hợp Keycloak, không phụ thuộc ngôn ngữ hay framework. Nên dùng thư viện OIDC tin cậy để thực hiện giao thức và các kiểm tra; ví dụ trong bài mô tả nguyên tắc, không phải một thư viện xác thực tự viết hoàn chỉnh.

## 2. Ba loại trạng thái cần tách biệt

```text
Phiên SSO Keycloak
  -> cho biết ngữ cảnh xác thực tại nhà cung cấp danh tính

Giao dịch đăng nhập của ứng dụng
  -> một lần ứng dụng yêu cầu xác thực và chờ phản hồi

Phiên ứng dụng đã xác thực
  -> trạng thái ứng dụng duy trì sau khi xác minh thành công
```

Một người đã có phiên SSO tại Keycloak vẫn có thể chưa có phiên trong ứng dụng. Ứng dụng sẽ khởi tạo một giao dịch OIDC mới; Keycloak có thể xử lý mà không yêu cầu nhập lại credential theo chính sách.

Mỗi giao dịch mới vẫn cần dữ liệu liên kết riêng. Không dùng lại state hoặc nonce cũ chỉ vì người dùng đang có SSO.

Trong một phiên ứng dụng, người dùng cũng có thể mở nhiều giao dịch: đăng nhập ở hai tab, xác thực lại cho thao tác nhạy cảm hoặc chuyển sang một nhà cung cấp được cho phép. Hệ thống phải biết phản hồi thuộc giao dịch nào.

## 3. State trả lời câu hỏi gì?

`state` được client đưa vào yêu cầu authorization và được trả lại trong phản hồi theo giao thức. Client dùng nó để liên kết phản hồi với giao dịch đã khởi tạo.

Một thiết kế phù hợp cần xác nhận:

```text
State được trả về
  -> khớp một giao dịch còn hiệu lực
  -> giao dịch do ứng dụng đã tạo
  -> giao dịch gắn với trình duyệt/phiên đang nhận callback
  -> chưa bị xử lý trước đó
```

State không nên chỉ là một chuỗi cố định, thời gian hiện tại hoặc mã người dùng dễ đoán.

### Bảo vệ khỏi ghép nhầm phiên đăng nhập

Một tình huống cần tránh là kẻ khác tạo giao dịch đăng nhập bằng tài khoản của họ rồi khiến nạn nhân xử lý kết quả đó trong trình duyệt của nạn nhân. Nếu ứng dụng chấp nhận phản hồi không thuộc giao dịch của trình duyệt hiện tại, nạn nhân có thể bị gắn vào nhầm tài khoản.

Hậu quả có thể là nạn nhân nhập dữ liệu nhạy cảm vào tài khoản mà kẻ tấn công kiểm soát. Đây là một lý do liên kết giao dịch và phiên quan trọng dù trang callback sử dụng HTTPS.

State cần được kiểm tra cùng ràng buộc trình duyệt, không chỉ xem có tồn tại trong một kho dùng chung hay không.

## 4. Nonce trả lời câu hỏi gì?

`nonce` được client gửi trong yêu cầu OIDC để ràng buộc kết quả ID token với giao dịch xác thực mong đợi. Khi nonce đã được gửi và được áp dụng theo luồng, client phải kiểm tra giá trị tương ứng trong ID token theo quy tắc giao thức.

Mô hình:

```text
Giao dịch tạo nonce N
  -> yêu cầu authorization gửi N
  -> ID token chứa nonce theo giao thức
  -> client xác minh ID token rồi so sánh với N đã lưu
```

Không lấy nonce từ ID token vừa nhận rồi lưu nó làm giá trị mong đợi. Giá trị mong đợi phải bắt nguồn từ giao dịch đã được client khởi tạo.

### Nonce không phải thuộc tính người dùng

Nonce không cần được lưu như một thuộc tính hồ sơ lâu dài trong Keycloak. Không tạo protocol mapper phát một nonce cố định cho mọi token và không tái sử dụng nó qua nhiều lần đăng nhập.

Trong Authorization Code Flow, yêu cầu nonce và kiểm tra nó phụ thuộc hồ sơ giao thức cùng thư viện được dùng; một thiết kế có nonce phải xử lý đầy đủ chứ không chỉ thêm tham số. Bài học sử dụng nonce như một phần bảo vệ của giao dịch minh họa.

Nonce chủ yếu được kiểm tra trong ID token theo OIDC. Không suy rằng access token của API phải có cùng nonce để API mới được xác minh.

## 5. State, nonce và PKCE khác nhau thế nào?

| Thành phần | Liên kết chính | Giá trị mong đợi được giữ ở đâu? |
|---|---|---|
| `state` | Phản hồi authorization với giao dịch và trình duyệt khởi tạo | Trạng thái giao dịch do client quản lý |
| `nonce` | ID token với giao dịch xác thực mong đợi | Trạng thái giao dịch do client quản lý |
| PKCE | Việc đổi authorization code với bên giữ verifier phù hợp | Thành phần thực hiện đổi code theo kiến trúc |
| Redirect URI | Nơi được phép nhận kết quả | Đăng ký client và cấu hình giao dịch |
| Xác thực confidential client | Danh tính client tại bước giao thức yêu cầu | Backend và hệ thống quản lý credential |

Các cơ chế có thể cùng góp phần chống một số kiểu tấn công, nhưng không nên bỏ kiểm tra liên kết giao dịch một cách tùy tiện chỉ vì đã bật PKCE hoặc có client secret.

PKCE không xác nhận rằng callback thuộc đúng phiên trình duyệt nếu ứng dụng tự làm sai toàn bộ quản lý giao dịch. Client secret cũng không thay thế state. Nonce không phải cookie phiên và không tự xử lý return URL.

Trong một thiết kế code flow có các giá trị này, dùng các giá trị ngẫu nhiên độc lập cho từng mục đích thay vì dùng chung một chuỗi để giảm số trường.

## 6. Dữ liệu của một giao dịch đăng nhập

Một bản ghi khái niệm phía ứng dụng có thể như sau:

```json
{
  "transactionId": "<id-noi-bo>",
  "stateReference": "<gia-tri-hoac-tham-chieu-an-toan>",
  "browserBinding": "<rang-buoc-phien-tien-xac-thuc>",
  "expectedIssuer": "https://sso.example.internal/realms/company",
  "clientId": "employee-portal",
  "redirectUri": "https://portal.example.internal/oidc/callback",
  "expectedNonce": "<nonce-ngau-nhien>",
  "pkceVerifierReference": "<tham-chieu-verifier-duoc-bao-ve>",
  "returnPath": "/orders/123",
  "createdAt": "<thoi-diem-tao>",
  "expiresAt": "<han-giao-dich>",
  "status": "PENDING"
}
```

Đây không phải representation của Keycloak. Nó minh họa trách nhiệm của client khi quản lý giao dịch.

Một thư viện có thể lưu một phần dữ liệu trong kho phía máy chủ, cookie được bảo vệ hoặc cơ chế lưu trữ trình duyệt phù hợp. Không cần sao chép đúng tên trường trên; cần giữ đủ các ràng buộc tương đương.

### Tạo giá trị ngẫu nhiên

Dùng bộ sinh số ngẫu nhiên mật mã của nền tảng hoặc thư viện. Ví dụ, một thiết kế có thể dùng 32 byte ngẫu nhiên rồi biểu diễn base64url cho một giá trị giao dịch, nhưng độ dài và cách mã hóa phải phù hợp thư viện và giao thức đang dùng.

Không dùng bộ đếm, username, mã nhân viên hoặc một phép băm của dữ liệu dễ đoán như nguồn ngẫu nhiên.

## 7. Gắn giao dịch với trình duyệt khởi tạo

Chỉ lưu giao dịch theo state chưa đủ nếu bất kỳ trình duyệt nào có URL callback đều có thể sử dụng bản ghi đó.

Một mô hình backend có thể dùng:

```text
Cookie phiên tiền xác thực của trình duyệt
    -> ràng buộc bản ghi giao dịch

State trong phản hồi
    -> tìm bản ghi giao dịch

Callback phải thỏa cả hai
```

Cookie không nên là một session ID do người gọi tùy ý lựa chọn rồi được ứng dụng chấp nhận nguyên vẹn. Cơ chế tạo và quản lý session cần chống việc cố định phiên.

### State có chữ ký chưa tự ràng buộc phiên

Một state đã ký có thể giúp phát hiện nội dung bị sửa. Nhưng nếu một state hợp lệ được tạo ở trình duyệt A rồi vẫn được chấp nhận ở trình duyệt B, chữ ký không giải quyết việc ghép nhầm phiên.

Cũng không tự có tính dùng một lần chỉ vì state có chữ ký hoặc mã hóa. Cần cơ chế chống xử lý lại, thời hạn và ràng buộc với trình duyệt theo thiết kế.

Không nên tự xây một định dạng state phức tạp để thay thế chức năng của thư viện mà chưa có đầy đủ các điều kiện này.

## 8. Chuỗi xử lý Authorization Code Flow

```text
Ứng dụng tạo giao dịch:
  state S, nonce N, PKCE verifier V
        |
        v
Authorization request:
  state=S, nonce=N, code_challenge=tinh-tu-V
        |
        v
Keycloak xác thực và trả phản hồi
        |
        v
Callback:
  kiểm tra S + phiên trình duyệt + thời hạn + trạng thái giao dịch
        |
        v
Đổi code:
  dùng đúng V, client và redirect URI đã lưu
        |
        v
Xác minh kết quả:
  issuer, chữ ký, audience, thời gian, nonce N và quy tắc OIDC
        |
        v
Hoàn tất giao dịch và tạo phiên ứng dụng đã xác thực
```

Ứng dụng không nên lấy `redirect_uri`, token endpoint hoặc issuer tùy ý từ callback rồi tin chúng. Những thông tin mong đợi phải được xác định từ cấu hình và giao dịch đã lưu.

Với nhiều issuer được hỗ trợ, giao dịch phải ghi nguồn nào đang được chờ. Những cơ chế nhận diện issuer trong phản hồi khi được hỗ trợ cần được kiểm tra theo thư viện và hồ sơ giao thức, tránh ghép kết quả từ nhà cung cấp này vào giao dịch của nhà cung cấp khác.

## 9. Kiểm tra callback trước khi tạo phiên đăng nhập

Một quy trình khái quát:

1. Đọc phản hồi theo response mode đã được thiết kế.
2. Kiểm tra state có mặt và có định dạng hợp đồng chấp nhận.
3. Tìm giao dịch còn hiệu lực do ứng dụng đã tạo.
4. Kiểm tra liên kết với phiên hoặc trình duyệt hiện tại.
5. Kiểm tra giao dịch chưa hoàn tất hoặc bị một xử lý khác chiếm.
6. Xác nhận các ràng buộc nguồn và ngữ cảnh cần thiết.
7. Nếu là phản hồi lỗi, xử lý trong đúng giao dịch, không tạo phiên đã xác thực.
8. Nếu là code, thực hiện trao đổi theo cấu hình đã lưu.
9. Xác minh kết quả token theo thư viện, gồm nonce đã gửi khi áp dụng.
10. Chỉ sau thành công mới tạo phiên ứng dụng và điều hướng tới đích nội bộ đã kiểm tra.

Không dùng ID token chưa xác minh để chọn người dùng, cấp quyền hoặc tạo session trước rồi mới kiểm tra chữ ký ở bước sau.

### Không bỏ state khi xử lý lỗi

Một phản hồi có `error` vẫn cần được liên kết đúng giao dịch nếu giao thức và luồng có state. Nếu không, người khác có thể đưa một lỗi không thuộc giao dịch hiện tại để làm rối trạng thái phiên hoặc trải nghiệm.

Với phản hồi không hợp lệ, hiển thị lỗi chung và cho phép bắt đầu giao dịch mới theo thiết kế. Không cố khôi phục bằng cách chấp nhận callback thiếu các ràng buộc.

## 10. Nonce được kiểm tra cùng toàn bộ ID token

Kiểm tra nonce là một phần, không phải toàn bộ xác minh ID token.

Những điều kiện cần được thư viện xử lý theo hồ sơ OIDC gồm:

- Nguồn phát hành đúng issuer được tin cậy.
- Chữ ký và thuật toán được chấp nhận.
- Audience của ID token phù hợp với client.
- Những điều kiện liên quan đến authorized party khi áp dụng.
- Thời gian và các điều kiện hợp lệ khác.
- Nonce khớp giá trị của giao dịch nếu nonce đã được yêu cầu.

Một nonce đúng trong token do nguồn không tin cậy tạo vẫn không phải bằng chứng đăng nhập hợp lệ. Tương tự, một ID token ký đúng nhưng nonce không thuộc giao dịch đang chờ phải bị từ chối theo hợp đồng đó.

Không thay nonce mong đợi bằng giá trị vừa nhận để làm cho phép so sánh thành công. Không bỏ kiểm tra khi token thiếu nonce nếu giao dịch đang yêu cầu nó.

## 11. Xử lý một lần và chống callback đồng thời

Authorization code và giao dịch đăng nhập không nên được xử lý như dữ liệu có thể dùng lặp lại tùy ý.

Hai request callback có thể tới gần như đồng thời do người dùng tải lại trang, trình duyệt gửi lại hoặc một tác nhân cố phát lại. Nếu cả hai cùng thấy giao dịch `PENDING`, ứng dụng có thể thực hiện hai lần đổi code hoặc tạo session không nhất quán.

Một mô hình trạng thái có thể là:

```text
PENDING
  -> PROCESSING
  -> COMPLETED

hoặc

PENDING/PROCESSING
  -> FAILED hoặc EXPIRED
```

Việc chuyển từ `PENDING` sang `PROCESSING` cần có tính nguyên tử theo cơ chế lưu trữ đang dùng. Một callback khác không được tự chạy song song với cùng giao dịch.

### Timeout không có nghĩa code chưa được dùng

Nếu lời gọi token endpoint bị timeout, có thể Keycloak đã xử lý code nhưng phản hồi không đến client. Không mở lại giao dịch vô điều kiện rồi lặp vô hạn.

Cần tuân theo hành vi thư viện và thiết kế phục hồi. Một phương án an toàn thường là kết thúc giao dịch không rõ kết quả và bắt đầu một giao dịch mới, thay vì dùng lại state, nonce và code cũ một cách tùy tiện.

Không tạo phiên đã xác thực từ một phản hồi chưa xác minh chỉ để tránh bắt người dùng đăng nhập lại.

## 12. Nhiều tab và nhiều giao dịch

Một lỗi phổ biến là chỉ có một ô lưu trữ:

```text
session.currentState = state_moi_nhat
session.currentNonce = nonce_moi_nhat
```

Nếu tab A bắt đầu trước, rồi tab B ghi đè, callback của A có thể bị so với dữ liệu của B. Hệ thống sẽ báo lỗi hoặc người phát triển có thể bị cám dỗ bỏ kiểm tra để làm nhiều tab hoạt động.

### Thiết kế theo từng giao dịch

Dùng bản ghi theo transaction hoặc cơ chế thư viện tương đương:

```text
Phiên trình duyệt
  +-- giao dịch A: state-A, nonce-A, verifier-A
  +-- giao dịch B: state-B, nonce-B, verifier-B
```

Mỗi callback chỉ được khớp và xử lý đúng bản ghi của mình. Giới hạn số giao dịch chờ và thời hạn để tránh tích lũy dữ liệu không cần thiết.

Với SPA, một thư viện có thể sử dụng nơi lưu trữ theo tab hoặc cơ chế khác. Không chuyển sang một kho dùng chung rồi tự xử lý nếu chưa đánh giá việc đụng giao dịch, XSS và vòng đời dữ liệu.

Sau khi tạo phiên đã xác thực hoặc đổi session ID, cần có hành vi rõ ràng cho những giao dịch còn chờ. Không đánh đổi ràng buộc phiên để giữ mọi tab luôn thành công.

## 13. Cookie và response mode

Ứng dụng có thể quản lý ràng buộc trình duyệt bằng cookie. Cần cấu hình các thuộc tính bảo vệ như Secure, HttpOnly khi phù hợp và SameSite theo luồng thực tế.

Không có một giá trị SameSite đúng cho mọi response mode. Một callback điều hướng GET và một callback nhận POST từ nguồn khác có thể có hành vi gửi cookie khác nhau theo trình duyệt và chính sách cookie.

### Khi cookie không quay lại

Các nguyên nhân cần kiểm tra gồm:

- SameSite không phù hợp với luồng.
- Domain hoặc path của cookie sai.
- Dùng Secure nhưng callback bị sinh thành HTTP.
- Hostname khác nhau giữa lúc bắt đầu và lúc quay lại.
- Chính sách trình duyệt hoặc môi trường nhúng chặn cookie.
- Reverse proxy làm ứng dụng hiểu sai URL công khai.

Không giải quyết bằng cách bỏ kiểm tra state hoặc chấp nhận giao dịch của bất kỳ trình duyệt nào. Hãy sửa cấu hình và dùng luồng mà môi trường hỗ trợ.

### Callback không cần phụ thuộc iframe bằng mọi giá

Những luồng trong iframe hoặc ngữ cảnh bên thứ ba có thể bị ảnh hưởng bởi chính sách trình duyệt. Sử dụng cách tương tác và SDK phù hợp; không hạ các ràng buộc phiên chỉ để duy trì một trải nghiệm ngầm không còn được môi trường hỗ trợ.

## 14. State và đích điều hướng sau đăng nhập

Ứng dụng thường cần nhớ trang người dùng muốn mở trước khi đăng nhập:

```text
/orders/123
```

Có thể lưu đường dẫn đó trong bản ghi giao dịch, còn state chỉ là giá trị liên kết ngẫu nhiên. Cách này tránh đưa nhiều dữ liệu vào URL và dễ kiểm soát đích sau khi đăng nhập.

Không dùng:

```text
state=https://outside.example/receive
```

rồi chuyển hướng tới giá trị đó mà không có kiểm tra đầy đủ.

### State bảo vệ tính toàn vẹn không thay thế chính sách return URL

Ngay cả một return URL được ký cũng cần có nguồn tạo và quy tắc chấp nhận rõ ràng. Nếu hệ thống sẵn sàng ký mọi URL do người gọi đưa vào, chữ ký không biến URL bên ngoài thành đích an toàn.

Ưu tiên đích nội bộ đã được chuẩn hóa và cho phép theo chính sách. Không chuyển code, token hoặc toàn bộ query callback sang đích tiếp theo.

Sau khi điều hướng, ứng dụng vẫn kiểm tra quyền của trang và API. Lưu được đường dẫn `/admin` không tự cấp quyền quản trị.

## 15. Tạo phiên ứng dụng sau xác minh

Chỉ tạo hoặc nâng phiên thành đã xác thực sau khi hoàn tất các kiểm tra giao thức và chính sách cần thiết.

Thông tin phiên có thể gồm:

```text
Định danh người dùng theo issuer và subject
Thời điểm và ngữ cảnh xác thực cần cho chính sách
Tham chiếu token ở nơi lưu trữ phù hợp
Dữ liệu ứng dụng thực sự cần
```

Không dùng tên hiển thị hoặc email như khóa bất biến chỉ vì chúng có trong ID token. Quy tắc liên kết tài khoản cần tính đến việc email đổi, tái sử dụng hoặc có nguồn xác minh khác nhau.

### Chống cố định phiên

Sau đăng nhập thành công, thực hiện cơ chế thay mới hoặc nâng cấp định danh phiên theo thực hành của nền tảng để tránh giữ một session ID do bên khác đã biết hoặc cố định.

Việc đổi phiên phải được thiết kế cùng quản lý giao dịch còn chờ và nhiều tab. Sử dụng cơ chế được thư viện hoặc framework hỗ trợ, không tự bỏ ràng buộc browserBinding khi gặp lỗi.

### CSRF của nghiệp vụ là vấn đề riêng

State của lần đăng nhập không tự bảo vệ các request đổi email, chuyển tiền hoặc cập nhật dữ liệu sau khi đã có phiên ứng dụng.

Những endpoint nghiệp vụ dùng cookie vẫn cần cơ chế chống CSRF và kiểm tra quyền phù hợp. Không dùng lại state đăng nhập như một CSRF token chung cho toàn bộ thời gian sử dụng tài khoản.

## 16. Triển khai nhiều instance và tính sẵn sàng cao

Nếu giao dịch được giữ trong bộ nhớ của một instance, callback đến instance khác có thể không tìm thấy state. Tình huống tương tự xảy ra khi instance khởi động lại giữa hai bước.

Các lựa chọn cần đánh giá gồm:

- Kho giao dịch hoặc phiên dùng chung phù hợp kiến trúc.
- Cơ chế lưu trạng thái được bảo vệ của thư viện.
- Định tuyến phiên nhất quán khi đây là một phần thiết kế.
- Cách xử lý failover, hết hạn và dọn giao dịch.

Định tuyến sticky có thể giảm một loại lỗi nhưng không tự giải quyết mất instance hoặc xử lý một lần. Kho dùng chung vẫn cần thao tác nguyên tử để tránh hai callback cùng được nhận.

### Đồng hồ và thời hạn

Thời hạn giao dịch, thời hạn token và thời gian phiên có mục đích khác nhau. Không kéo thời hạn giao dịch lên rất dài chỉ vì người dùng có phiên ứng dụng dài.

Đồng bộ thời gian hạ tầng và giới hạn độ lệch theo cơ chế xác minh phù hợp. Khi giao dịch hết hạn, bắt đầu giao dịch mới thay vì chấp nhận mọi giá trị cũ.

## 17. Quan sát mà không làm lộ dữ liệu giao thức

Những thông tin vận hành hữu ích:

- Mã tương quan nội bộ không chứa bí mật.
- Client, realm hoặc issuer dự kiến theo phạm vi phù hợp.
- Giai đoạn lỗi: không tìm thấy giao dịch, sai browser binding, hết hạn, sai nonce hoặc lỗi đổi code.
- Instance xử lý và thời gian giữa bắt đầu với callback.
- Trạng thái giao dịch và kết quả cuối.

Không ghi toàn bộ callback URL, authorization code, token, PKCE verifier hoặc dữ liệu bí mật trong giao dịch vào log. State và nonce cũng nên được hạn chế ghi nguyên văn vì chúng có thể hỗ trợ tương quan hoặc lạm dụng giao dịch còn hiệu lực.

Nếu cần đối chiếu, dùng tham chiếu hoặc giá trị được xử lý theo chính sách vận hành, không biến kho log thành nơi giữ lại toàn bộ credential giao thức.

Thông báo cho người dùng nên rõ rằng giao dịch không còn hợp lệ và có thể bắt đầu lại, nhưng không cần tiết lộ chi tiết cấu trúc session hoặc dữ liệu nội bộ.

## 18. Ma trận kiểm tra

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Giao dịch hợp lệ, đúng trình duyệt | Xác minh đầy đủ rồi tạo phiên |
| State thiếu | Không hoàn tất đăng nhập theo hợp đồng có state |
| State sai hoặc không tồn tại | Từ chối, không suy ra giao dịch gần nhất |
| State hợp lệ nhưng từ trình duyệt khác | Từ chối do không đúng ràng buộc phiên |
| State hết hạn | Không dùng lại; cho phép bắt đầu giao dịch mới |
| Callback bị phát lại | Không xử lý cùng giao dịch lần nữa |
| Hai callback đồng thời | Chỉ một xử lý được nhận giao dịch |
| Nonce sai | Không tạo phiên dù token có chữ ký hợp lệ |
| ID token thiếu nonce khi giao dịch yêu cầu | Từ chối theo quy tắc xác minh |
| Đúng nonce nhưng sai issuer/audience | Từ chối |
| Hai tab đăng nhập | Mỗi phản hồi chỉ khớp giao dịch tương ứng |
| Cookie bị chặn hoặc sai path | Thất bại có kiểm soát, không bỏ browser binding |
| Callback đến instance khác | Hoạt động theo thiết kế chia sẻ trạng thái hoặc phục hồi |
| Token endpoint timeout | Không mở lại giao dịch và lặp mù quáng |
| Return URL bên ngoài không được phép | Không chuyển hướng tới đó |
| Phản hồi lỗi từ Keycloak | Chỉ gắn với đúng giao dịch, không tạo session |

Dùng tài khoản và môi trường thử nghiệm. Không cần phát tán token thật để kiểm tra nonce; có thể dùng bộ kiểm tra giao thức và dữ liệu được tạo trong hệ thống thử nghiệm có kiểm soát.

## 19. Chẩn đoán lỗi state hoặc nonce

### State không khớp

Kiểm tra:

1. Cookie trước khi chuyển hướng có được tạo đúng không.
2. Cookie có quay lại callback không.
3. Giao dịch có bị ghi đè bởi một tab khác không.
4. Kho giao dịch có được chia sẻ giữa những instance cần thiết không.
5. Hostname, scheme và path trước/sau proxy có nhất quán không.
6. Giao dịch có hết hạn hoặc đã được dùng không.
7. Thư viện có đang khởi tạo hai luồng chồng nhau ngoài ý định không.

Không khôi phục bằng cách lấy state cuối cùng trong phiên rồi chấp nhận mọi callback.

### Nonce không khớp

Kiểm tra đúng ID token của giao dịch, nonce đã gửi và giá trị mong đợi đã lưu. Tìm việc dùng lại nonce, ghép giao dịch nhiều tab, xử lý token cũ hoặc chọn sai issuer/client.

Không sửa bằng cách chấp nhận nonce của bất kỳ giao dịch còn chờ nào. Phản hồi phải khớp đúng giao dịch, không chỉ có một giá trị từng được ứng dụng tạo.

## 20. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| State là một chuỗi cố định | Tạo giá trị khó đoán theo từng giao dịch |
| State có chữ ký nên không cần gắn phiên | Kiểm tra cả tính toàn vẹn, browser binding, thời hạn và dùng một lần |
| Lấy nonce trong token làm nonce mong đợi | Lưu giá trị từ lúc khởi tạo và so sánh sau xác minh |
| Client secret thay state và nonce | Giữ các kiểm tra đúng mục đích |
| Dùng một ô state cho mọi tab | Quản lý theo từng giao dịch hoặc cơ chế thư viện tương đương |
| Không thấy cookie thì bỏ kiểm tra | Sửa cookie, proxy và luồng phù hợp |
| Có code là đã đăng nhập | Hoàn tất trao đổi và xác minh trước tạo phiên |
| Token ký đúng thì bỏ kiểm tra nonce | Áp dụng toàn bộ hồ sơ OIDC của giao dịch |
| Chấp nhận callback lặp để người dùng tải lại | Đảm bảo xử lý một lần và thiết kế trải nghiệm sau hoàn tất |
| Dùng state làm URL chuyển tiếp tùy ý | Lưu và kiểm tra đích nội bộ riêng |
| State đăng nhập bảo vệ mọi request sau đó | Thiết kế CSRF và quyền cho nghiệp vụ riêng |

## 21. Câu hỏi tự đánh giá

1. State gắn phản hồi với những yếu tố nào ngoài việc có một giá trị trong URL?
2. Nonce khác PKCE verifier về nơi và thời điểm kiểm tra như thế nào?
3. Vì sao một state đã ký vẫn có thể chưa đủ bảo vệ khỏi ghép nhầm phiên?
4. Khi nào ứng dụng được phép tạo phiên đã xác thực?
5. ID token đúng nonce nhưng sai issuer có được chấp nhận không?
6. Một ô lưu state dùng chung cho cả phiên gây vấn đề gì khi mở nhiều tab?
7. Cookie không quay lại callback cần được điều tra ở những lớp nào?
8. Khi token endpoint timeout, vì sao không nên tự coi code chắc chắn chưa được dùng?
9. Tại sao callback đến instance khác có thể thất bại dù Keycloak đang hoạt động tốt?
10. State và nonce có thay thế cơ chế CSRF của các thao tác nghiệp vụ không?

State, nonce và PKCE có giá trị khi chúng thuộc một giao dịch được quản lý đầy đủ. Hãy tạo dữ liệu mới cho từng lần yêu cầu, gắn với trình duyệt khởi tạo, xác minh kết quả theo nguồn mong đợi và chỉ xử lý một lần. Phiên ứng dụng được tạo sau những kiểm tra đó mới có cơ sở rõ ràng để đại diện cho người dùng đã xác thực.