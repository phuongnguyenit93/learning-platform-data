# Redirect endpoint: kiểm kê và bảo vệ điểm chuyển hướng

**Redirect endpoint** là URL hoặc chức năng khiến trình duyệt hay ứng dụng khách chuyển từ một địa chỉ hiện tại sang địa chỉ khác. Chuyển hướng có thể được thực hiện bởi máy chủ thông qua phản hồi HTTP 3xx và header `Location`, bởi mã JavaScript, thẻ meta refresh hoặc cơ chế điều hướng của framework phía trình duyệt. Endpoint chuyển hướng thường xuất hiện trong đăng nhập, đăng xuất, xác minh email, khôi phục tài khoản, thanh toán, liên kết chiến dịch và điều hướng sau khi hoàn tất một thao tác.

Chuyển hướng là chức năng bình thường của ứng dụng web, nhưng nó tạo ra một ranh giới tin cậy: ứng dụng quyết định người dùng sẽ đi đến đâu tiếp theo. Nếu đích đến được lấy từ dữ liệu người dùng mà không được kiểm tra đúng cách, kẻ tấn công có thể lợi dụng website đáng tin cậy để đưa người dùng đến trang không mong muốn. Lỗi này thường được gọi là **open redirect**. Trong một số luồng xác thực, chuyển hướng không được ràng buộc đúng còn có thể làm lộ mã ủy quyền, token hoặc dữ liệu phiên.

**Redirect endpoint inventory** là danh mục ghi nhận các endpoint và chức năng có thể điều hướng người dùng, nguồn tạo đích đến, điều kiện kích hoạt, đích hợp lệ, cơ chế xác thực và kiểm soát, dịch vụ phụ thuộc cùng chủ sở hữu. Mục tiêu là hiểu mọi đường chuyển hướng quan trọng, xác minh đích đến được giới hạn phù hợp và theo dõi thay đổi trong suốt vòng đời ứng dụng.

## 1. Vì sao cần kiểm kê redirect endpoint?

Một ứng dụng có thể có nhiều loại chuyển hướng ở nhiều lớp khác nhau. Backend có thể trả `302` sau khi đăng nhập; reverse proxy có thể chuyển HTTP sang HTTPS; frontend có thể điều hướng sau khi gửi biểu mẫu; nhà cung cấp danh tính có thể gọi callback; hệ thống thanh toán có thể quay lại trang kết quả. Nếu chỉ kiểm kê URL trang hiển thị, những luồng này dễ bị bỏ sót.

Kiểm kê redirect endpoint giúp tổ chức:

- Nhận diện mọi điểm nhận tham số hoặc trạng thái dùng để quyết định đích chuyển hướng.
- Phân biệt chuyển hướng nội bộ với chuyển hướng sang domain bên ngoài hoặc nhà cung cấp.
- Phát hiện endpoint chấp nhận đích đến tùy ý hoặc kiểm tra domain không chặt.
- Bảo vệ luồng đăng nhập, đăng xuất, OAuth/OIDC, SAML và callback giao dịch.
- Tránh rò rỉ mã ủy quyền, token, dữ liệu cá nhân hoặc thông tin phiên qua URL và header.
- Xác định chuỗi chuyển hướng, vòng lặp và endpoint cũ còn hoạt động.
- Liên kết redirect với owner, API, nhà cung cấp danh tính, CDN và dịch vụ nghiệp vụ.
- Ưu tiên sửa lỗi theo mức độ tiếp cận, dữ liệu và quyền liên quan.

Không phải mọi chuyển hướng đến domain khác đều là lỗi. Một luồng thanh toán hoặc đăng nhập liên kết có thể cần điều hướng ra ngoài. Điều quan trọng là đích đến phải được xác định bởi cấu hình tin cậy, ràng buộc với đúng giao dịch hoặc danh tính và được kiểm tra ở phía máy chủ.

## 2. Các loại chuyển hướng cần đưa vào inventory

| Loại | Cách hoạt động | Ví dụ mục đích |
|---|---|---|
| HTTP redirect | Máy chủ trả mã 3xx và header `Location` | HTTP sang HTTPS, chuyển URL cũ sang URL mới |
| Redirect sau đăng nhập | Ứng dụng chuyển người dùng về trang ban đầu hoặc trang mặc định | Hoàn tất đăng nhập và quay lại trang được yêu cầu |
| Redirect sau đăng xuất | Chuyển người dùng đến trang thông báo hoặc trang chủ | Hoàn tất logout và xóa trạng thái phiên |
| OAuth/OIDC callback | Nhà cung cấp danh tính trả kết quả đến URI đã đăng ký | Nhận authorization code hoặc kết quả xác thực |
| SAML assertion consumer endpoint | Nhà cung cấp danh tính gửi phản hồi đến ACS URL | Hoàn tất đăng nhập liên kết SAML |
| Email action link | Liên kết xác minh, đặt lại mật khẩu hoặc mời người dùng | Xác nhận email hoặc hoàn tất khôi phục tài khoản |
| Payment return endpoint | Nhà cung cấp thanh toán điều hướng về ứng dụng | Hiển thị trạng thái thanh toán hoặc đơn hàng |
| Redirect theo tham số | Đích được cung cấp qua query, form hoặc header | `next`, `returnUrl`, `continue`, `destination` |
| Client-side navigation | JavaScript hoặc router điều hướng trong trình duyệt | Chuyển trang sau khi hoàn tất thao tác |
| Meta refresh | Trình duyệt chuyển sau khoảng thời gian định trước | Trang thông báo chuyển sang nội dung mới |
| Canonical / legacy redirect | Điều hướng từ hostname hoặc path cũ | Chuẩn hóa domain, phiên bản hoặc đường dẫn |

Một endpoint có thể thuộc nhiều loại. Ví dụ `/auth/callback` vừa là endpoint xác thực vừa là điểm nhận phản hồi từ nhà cung cấp. Nên ghi nhận chức năng, chủ thể khởi tạo và dữ liệu trao đổi thay vì chỉ phân loại theo tên path.

## 3. Nhận diện endpoint và tham số điều hướng

Redirect endpoint có thể không có từ `redirect` trong URL. Cần tìm theo hành vi và nguồn dữ liệu được sử dụng để xây dựng đích đến.

### 3.1. Các tham số thường gặp

Những tên tham số sau thường được dùng để chỉ định trang tiếp theo hoặc địa chỉ đích:

- `next`, `next_url`, `return`, `returnUrl`, `return_to`.
- `redirect`, `redirect_url`, `redirect_uri`, `destination`, `target`.
- `continue`, `callback`, `callback_url`, `success_url`, `failure_url`.
- `post_logout_redirect_uri`, `RelayState` hoặc tham số riêng của nhà cung cấp.

Tên tham số chỉ là dấu hiệu tìm kiếm. Một tham số `url` có thể dùng để hiển thị liên kết, còn một trường có tên khác có thể quyết định chuyển hướng. Cần theo dõi dữ liệu từ đầu vào đến lệnh điều hướng thực tế.

### 3.2. Nguồn dữ liệu tạo đích chuyển hướng

Đích có thể đến từ query string, form body, cookie, session, header, cấu hình tenant, bản ghi trong cơ sở dữ liệu hoặc phản hồi từ nhà cung cấp. Cần xác định nguồn nào do người dùng kiểm soát, nguồn nào được cấu hình nội bộ và cách dữ liệu được lưu giữa các bước.

Đặc biệt chú ý trường hợp ứng dụng nhận URL ban đầu, lưu vào session rồi dùng lại sau khi đăng nhập. Dữ liệu có thể đã đi qua nhiều bước trước khi được dùng trong `Location` hoặc router. Việc kiểm tra ở một màn hình đầu vào không đủ nếu dữ liệu có thể bị thay đổi hoặc được lấy từ nguồn khác trước khi chuyển hướng.

### 3.3. Cách triển khai chuyển hướng

Rà soát các vị trí có thể tạo điều hướng:

- Backend framework và helper như `redirect()`, `sendRedirect()` hoặc phản hồi 3xx.
- Header `Location` được thiết lập trực tiếp.
- JavaScript dùng `window.location`, `location.assign()` hoặc `location.replace()`.
- Router phía client và callback sau khi hoàn thành form.
- Thẻ meta refresh trong HTML.
- Reverse proxy, web server, CDN, WAF và cấu hình rewrite.
- Cấu hình redirect tại DNS, hosting platform hoặc dịch vụ quản lý domain.

Không chỉ tìm mã nguồn. Một số chuyển hướng được cấu hình tại hạ tầng hoặc nhà cung cấp mà repository ứng dụng không thể hiện.

## 4. Nguồn phát hiện và quy trình kiểm kê

Kết hợp nguồn mã nguồn, cấu hình, quan sát runtime và hồ sơ tích hợp để tránh bỏ sót redirect endpoint.

### 4.1. Nguồn mã và cấu hình

Các nguồn hữu ích gồm repository frontend/backend, router, middleware, API specification, IaC, cấu hình reverse proxy, CDN, API gateway, OAuth/OIDC client registration, SAML metadata và cấu hình nhà cung cấp thanh toán. Khi tìm kiếm mã, hãy tìm cả tên tham số lẫn lệnh điều hướng và vị trí gán `Location`.

### 4.2. Quan sát HTTP và trình duyệt

Trong phạm vi được phê duyệt, quan sát URL và phản hồi HTTP của các luồng hợp lệ. Ghi lại mã trạng thái, header `Location`, redirect chain, thời điểm và điều kiện kích hoạt. Với chuyển hướng phía client, theo dõi URL trước và sau thao tác cùng các request phát sinh.

Không đưa token, mã xác thực hoặc dữ liệu cá nhân đầy đủ vào bằng chứng. Nếu URL chứa giá trị nhạy cảm, che giá trị và chỉ giữ cấu trúc tham số cần thiết.

### 4.3. Hồ sơ xác thực và tích hợp

Đối chiếu redirect URI trong cấu hình OAuth/OIDC, ACS URL trong SAML, post-logout URI, callback thanh toán, webhook và email action link. Xác định owner nội bộ, tenant hoặc client ID liên quan, môi trường và cách thay đổi danh sách URI được phép.

### 4.4. Các bước thực hiện

1. Xác nhận domain, ứng dụng, môi trường và luồng tích hợp thuộc phạm vi.
2. Thu thập URL, route, tham số, lệnh redirect và cấu hình callback từ các nguồn được phép.
3. Chuẩn hóa endpoint và nhóm các biến thể theo chức năng.
4. Mô tả nguồn dữ liệu tạo đích, điều kiện kích hoạt và chủ thể nhận chuyển hướng.
5. Ghi lại domain/path đích hợp lệ và cơ chế xác minh.
6. Đối chiếu với luồng xác thực, thanh toán, email và dịch vụ bên thứ ba.
7. Đánh giá khả năng chuyển hướng ngoài dự kiến và nguy cơ lộ dữ liệu.
8. Giao owner xác minh, ưu tiên sửa và cập nhật inventory.
9. Theo dõi thay đổi trong mã, cấu hình, đăng ký callback và hạ tầng.

```mermaid
flowchart TD
    A[Phạm vi ứng dụng và domain đã xác nhận] --> B[Thu thập mã, cấu hình và endpoint]
    B --> C[Tìm lệnh redirect và tham số đích]
    C --> D[Liên kết nguồn dữ liệu với hành vi điều hướng]
    D --> E[Đối chiếu allowlist và callback đã đăng ký]
    E --> F{Đích được ràng buộc và có owner?}
    F -->|Có| G[Đánh giá dữ liệu, quyền và redirect chain]
    F -->|Chưa| H[Đánh dấu pending validation]
    H --> I[Owner xác minh và bổ sung bằng chứng]
    I --> G
    G --> J[Ưu tiên xử lý và cập nhật inventory]
```

## 5. Open redirect và các tình huống rủi ro

Open redirect xảy ra khi ứng dụng cho phép người gọi kiểm soát đích chuyển hướng mà không giới hạn hoặc xác minh phù hợp. Người dùng có thể thấy URL bắt đầu từ domain hợp lệ, nhưng sau đó bị đưa đến một website khác do đối tượng không tin cậy kiểm soát.

### 5.1. Chuyển hướng đến domain ngoài không được kiểm soát

Một endpoint như `/redirect?url=...` có thể nhận địa chỉ tùy ý rồi trả về `Location` tương ứng. Nếu không có kiểm tra, website đáng tin cậy có thể bị dùng làm bước trung gian trong email lừa đảo, tin nhắn hoặc liên kết giả mạo. Người nhận nhìn thấy domain quen thuộc ở đầu URL và có thể ít nghi ngờ hơn.

### 5.2. Lợi dụng chuyển hướng trong luồng xác thực

OAuth/OIDC sử dụng redirect URI để gửi kết quả xác thực về ứng dụng. Nếu URI được đăng ký quá rộng hoặc so khớp không chính xác, kết quả có thể bị chuyển đến client hoặc endpoint không mong muốn. Trong một số tình huống, mã ủy quyền hoặc token có thể bị lộ, đặc biệt khi kết hợp với lỗi khác trong luồng xác thực.

Đăng ký callback cần khớp chính xác với URI đã được phê duyệt, bao gồm scheme, hostname, port và path theo quy tắc của nhà cung cấp. Tránh wildcard hoặc so khớp tiền tố rộng. Với OAuth authorization code flow, dùng PKCE và kiểm tra `state`; với OpenID Connect, xác minh `nonce` theo luồng đã triển khai. Các cơ chế này bổ sung cho việc kiểm soát redirect URI, không thay thế nó.

### 5.3. Rò rỉ dữ liệu qua URL và redirect chain

Query string hoặc fragment có thể chứa authorization code, token, email, mã giao dịch hoặc thông tin định danh. URL có thể xuất hiện trong browser history, access log, hệ thống analytics, ảnh chụp màn hình hoặc header `Referer` tùy chính sách trình duyệt và cấu hình trang.

Kiểm kê cần xác định dữ liệu nào đi qua từng bước, có được xóa sau khi xử lý hay không và đích tiếp theo có nhận dữ liệu không cần thiết không. Không đưa access token hoặc secret vào tham số điều hướng. Với trang xử lý dữ liệu nhạy cảm, xem xét chính sách `Referrer-Policy`, cache và log để giảm nguy cơ lộ lọt.

### 5.4. Chuỗi chuyển hướng và vòng lặp

Một URL có thể chuyển qua nhiều domain hoặc endpoint trước khi đến trang cuối. Mỗi bước có thể thêm tham số, thay đổi scheme hoặc gửi dữ liệu sang hệ thống khác. Chuỗi dài làm khó xác minh đích cuối và có thể tạo cơ hội cho việc lạm dụng một endpoint yếu.

Ghi nhận toàn bộ redirect chain, giới hạn số bước hợp lý ở client khi phù hợp và tránh chuyển tiếp thông tin nhạy cảm qua các domain không cần thiết. Phát hiện vòng lặp hoặc redirect chain bất thường cần được xử lý như vấn đề độ tin cậy và vận hành.

## 6. Kiểm soát đích chuyển hướng an toàn

Biện pháp tốt nhất phụ thuộc vào mục đích của luồng. Nếu ứng dụng chỉ cần quay lại một trang trong cùng website, ưu tiên dùng đường dẫn tương đối nội bộ hoặc một mã trạng thái được lưu phía máy chủ. Nếu cần điều hướng sang domain ngoài, dùng danh sách đích được phê duyệt và gắn với đúng tích hợp.

### 6.1. Ưu tiên đường dẫn nội bộ

Với điều hướng sau đăng nhập hoặc sau thao tác, ưu tiên lưu route nội bộ đã chuẩn hóa, chẳng hạn `/account/orders`, thay vì chấp nhận URL tuyệt đối do người dùng cung cấp. Kiểm tra route phải bảo đảm không cho phép dạng protocol-relative như `//other.example`, scheme ngoài dự kiến hoặc đường dẫn bị diễn giải thành host khác.

Không ghép chuỗi URL bằng cách nối hostname và dữ liệu đầu vào. Hãy dùng parser URL phù hợp với nền tảng, sau đó kiểm tra scheme, host, port, path và các thành phần liên quan theo chính sách. Xử lý canonicalization nhất quán để tránh khác biệt giữa bước kiểm tra và bước trình duyệt diễn giải.

### 6.2. Dùng allowlist cho domain ngoài

Nếu nghiệp vụ cần chuyển hướng sang domain khác, xác định trước danh sách hostname hợp lệ. So sánh hostname đã parse với giá trị allowlist chính xác; kiểm tra scheme HTTPS khi yêu cầu; giới hạn port và path nếu cần. Không dùng phép so khớp chuỗi kiểu `endsWith("example.com")` nếu chưa xử lý ranh giới hostname, vì tên như `notexample.com` hoặc `example.com.attacker.invalid` có thể gây nhầm lẫn.

Allowlist nên gắn với mục đích và môi trường. Ví dụ callback staging không nên tự động được chấp nhận trong production. Owner cần quản lý thay đổi danh sách, có phê duyệt và lưu lịch sử.

### 6.3. Xử lý URL và mã hóa nhất quán

Các biểu diễn URL có thể phức tạp do percent-encoding, ký tự Unicode/IDN, dấu chấm cuối hostname, userinfo, port, dấu gạch chéo ngược và URL lồng nhau. Kiểm tra phải dựa trên một cách parse chuẩn và cùng cách diễn giải với thành phần thực hiện redirect. Không giải mã hoặc chuẩn hóa theo nhiều bước khác nhau khiến dữ liệu sau kiểm tra có ý nghĩa khác.

Nếu không thể xác minh đích an toàn, từ chối chuyển hướng hoặc dùng trang trung gian hiển thị domain đích để người dùng xác nhận. Không tự động chuyển tiếp giá trị chưa rõ nguồn gốc.

### 6.4. Ràng buộc callback xác thực

Với OAuth/OIDC:

- Đăng ký redirect URI chính xác cho từng client và môi trường.
- Không chấp nhận URI do người dùng gửi nếu không khớp cấu hình đã đăng ký.
- Tránh wildcard và quy tắc so khớp tiền tố rộng.
- Kiểm tra `state` để liên kết phản hồi với yêu cầu bắt đầu đăng nhập.
- Dùng PKCE cho authorization code flow theo khuyến nghị của giao thức.
- Xác minh `nonce` trong OIDC khi áp dụng.
- Không đưa access token hoặc secret vào URL đích.
- Giới hạn post-logout redirect URI tương tự callback đăng nhập.

Với SAML, xác minh ACS URL và cấu hình audience/recipient theo metadata tin cậy. Với thanh toán, dùng callback đã đăng ký và xác minh trạng thái giao dịch từ server-to-server hoặc chữ ký của nhà cung cấp; không coi việc trình duyệt quay lại trang “success” là bằng chứng giao dịch đã thanh toán.

### 6.5. Giảm thiểu dữ liệu và kiểm soát trình duyệt

Không truyền thông tin xác thực hoặc dữ liệu cá nhân không cần thiết qua URL. Xóa tham số tạm sau khi xử lý nếu phù hợp, đặt chính sách cache thích hợp và cấu hình `Referrer-Policy` để hạn chế chia sẻ URL nguồn. Tránh để redirect endpoint trả nội dung có thể cache nhầm hoặc lưu dữ liệu nhạy cảm trong log.

## 7. Các kiểm tra cần ghi nhận trong inventory

Mỗi endpoint nên được đánh giá theo các chiều sau:

| Hạng mục | Câu hỏi xác minh | Bằng chứng cần lưu |
|---|---|---|
| Nguồn đích | Đích lấy từ query, body, session, cookie hay cấu hình? | Tên tham số và luồng dữ liệu, không lưu giá trị bí mật |
| Phạm vi domain | Có thể chuyển đến domain ngoài không? | Allowlist và kết quả kiểm tra hostname |
| Scheme và port | Có giới hạn HTTPS và port hợp lệ không? | Cấu hình và kiểm tra parser URL |
| Path | Có giới hạn path hoặc callback cụ thể không? | Route pattern và đăng ký callback |
| Canonicalization | Cách parse và giải mã có nhất quán không? | Quy tắc xử lý URL và kiểm thử biên |
| Authentication | Endpoint có yêu cầu session hoặc trạng thái giao dịch hợp lệ không? | Cấu hình xác thực và luồng nghiệp vụ |
| Authorization | Ai được phép khởi tạo hoặc thay đổi đích? | Role, scope và kiểm tra quyền |
| State binding | Callback có gắn với phiên hoặc yêu cầu ban đầu không? | Kiểm tra `state`, PKCE, nonce hoặc mã giao dịch |
| Data exposure | URL, query, fragment hoặc Referer có mang dữ liệu nhạy cảm không? | Mẫu đã che dữ liệu và chính sách log/header |
| Redirect chain | Có bao nhiêu bước và domain nào được đi qua? | Chuỗi URL đã làm sạch và trạng thái HTTP |
| Ownership | Ai quản lý endpoint và allowlist? | Service catalog, owner và lịch rà soát |
| Lifecycle | Endpoint còn cần thiết không? | Trạng thái và ngày xác nhận gần nhất |

## 8. Ưu tiên phát hiện và xử lý

Không phải mọi endpoint redirect đều có cùng mức độ rủi ro. Ưu tiên dựa trên khả năng bị người ngoài gọi, mức độ kiểm soát đích, dữ liệu được truyền và vai trò trong xác thực hoặc giao dịch.

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Endpoint chuyển hướng đến URL tùy ý | Có thể bị dùng trong phishing hoặc điều hướng ngoài ý muốn | Thay bằng route nội bộ hoặc allowlist chính xác |
| So khớp domain bằng chuỗi rộng | Có thể chấp nhận hostname giả mạo hoặc tên gần giống | Parse URL và so sánh hostname chính xác |
| OAuth redirect URI wildcard | Có thể gửi kết quả xác thực đến endpoint ngoài dự kiến | Thu hẹp đăng ký callback theo client và môi trường |
| Callback không kiểm tra state hoặc PKCE phù hợp | Có thể làm yếu liên kết giữa yêu cầu và phản hồi xác thực | Bổ sung kiểm tra theo giao thức và luồng đã triển khai |
| URL chứa token hoặc mã nhạy cảm | Có thể lộ qua history, log hoặc Referer | Loại dữ liệu khỏi URL, giảm thiểu và che log |
| CNAME hoặc redirect đến dịch vụ cũ | Có thể đưa người dùng đến tài sản không còn được quản lý | Owner xác minh và cập nhật hoặc ngừng endpoint |
| Chuỗi chuyển hướng dài hoặc không rõ owner | Khó xác minh đích cuối và nơi dữ liệu được chuyển | Rút gọn chuỗi và xác định trách nhiệm từng bước |
| Redirect sau logout không giới hạn | Có thể đưa người dùng đến domain không mong muốn | Dùng allowlist riêng cho post-logout URI |

Một open redirect không tự động đồng nghĩa tài khoản đã bị chiếm hoặc token đã bị lộ. Báo cáo cần phân biệt điều kiện có thể bị lạm dụng với tác động đã được chứng minh, đồng thời nêu các điều kiện bổ sung nếu có.

## 9. Kiểm thử có phạm vi

Việc kiểm thử redirect endpoint phải giới hạn trong domain, ứng dụng, môi trường và luồng đã được phê duyệt. Xác định người phê duyệt, thời gian, phương pháp, dữ liệu thử nghiệm và cách xử lý nếu luồng xác thực hoặc giao dịch bị ảnh hưởng.

Các bước xác minh phù hợp có thể gồm:

1. Kiểm tra mã nguồn và cấu hình để tìm nguồn dữ liệu, nơi tạo redirect và chính sách đích.
2. Quan sát phản hồi 3xx và header `Location` trong luồng hợp lệ.
3. Kiểm tra điều hướng phía client và redirect chain trong trình duyệt thử nghiệm.
4. Dùng domain thử nghiệm do tổ chức kiểm soát để xác minh allowlist từ chối đích ngoài danh sách.
5. Kiểm tra các trường hợp URL tương đương sau parse, mã hóa và chuẩn hóa.
6. Xác minh callback OAuth/OIDC/SAML và post-logout URI với cấu hình được phê duyệt.
7. Xác nhận dữ liệu nhạy cảm không xuất hiện trong URL, log, history hoặc Referer ngoài dự kiến.
8. Ghi lại bằng chứng đã che dữ liệu và thời điểm kiểm tra.

Không dùng domain của bên thứ ba hoặc trang thu thập thông tin đăng nhập để chứng minh open redirect. Không phát tán liên kết thử nghiệm đến người dùng thật, không sử dụng token thật và không làm thay đổi callback production nếu chưa có phê duyệt riêng. Ưu tiên môi trường thử nghiệm và tài khoản kiểm thử.

## 10. Vòng đời và theo dõi thay đổi

Redirect endpoint thường thay đổi khi thêm nhà cung cấp danh tính, đổi domain, triển khai chiến dịch, di chuyển ứng dụng hoặc cập nhật quy trình đăng nhập. Danh mục cần được cập nhật cùng quy trình thay đổi ứng dụng và cấu hình tích hợp.

Một vòng đời tham khảo gồm:

1. **Đăng ký:** owner khai báo mục đích, nguồn đích, domain hợp lệ và luồng nghiệp vụ.
2. **Thiết kế:** xác định allowlist, quy tắc parse URL, ràng buộc callback và dữ liệu được phép truyền.
3. **Phê duyệt:** rà soát bảo mật cho luồng xác thực, thanh toán hoặc chuyển hướng ra domain ngoài.
4. **Triển khai:** áp dụng cấu hình, kiểm tra và lưu lịch sử thay đổi.
5. **Vận hành:** theo dõi redirect bất thường, callback lỗi, domain mới và dữ liệu nhạy cảm trong URL.
6. **Rà soát:** xác nhận endpoint, domain, owner và tích hợp còn cần thiết.
7. **Ngừng sử dụng:** gỡ route, callback URI, allowlist và cấu hình proxy liên quan; thu hồi token hoặc secret nếu có liên quan.

Các thay đổi cần theo dõi gồm tham số redirect mới, domain mới trong allowlist, callback URI được thêm hoặc sửa, scheme/port thay đổi, thay đổi cấu hình logout, endpoint không còn owner và redirect chain phát sinh qua nhà cung cấp mới.

Chỉ số theo dõi có thể gồm:

- Tỷ lệ redirect endpoint có owner và mục đích được xác nhận.
- Tỷ lệ endpoint dùng route nội bộ hoặc allowlist được rà soát.
- Số callback OAuth/OIDC/SAML chưa được đối chiếu với đăng ký chính thức.
- Số endpoint có thể nhận URL ngoài danh sách được phê duyệt.
- Số redirect chain có domain không rõ owner.
- Thời gian xử lý endpoint redirect mới hoặc cấu hình callback ngoài quy trình.
- Tỷ lệ endpoint quan trọng được kiểm thử theo chu kỳ.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Ví dụ, tỷ lệ callback được rà soát chỉ có ý nghĩa khi danh sách client, tenant và nhà cung cấp nằm trong phạm vi đã được xác định đầy đủ.

## 11. Ví dụ bản ghi redirect endpoint

Ví dụ dưới đây mô tả chức năng quay lại trang sau khi đăng nhập. Giá trị chỉ nhằm minh họa cấu trúc inventory.

```yaml
redirect_endpoint:
  id: REDIR-AUTH-001
  name: Post-login return
  route: /auth/complete
  service: customer-portal
  environment: production
  purpose: Return the user to an approved internal route after login
  ownership:
    owner_team: identity-platform
    technical_contact: portal-oncall
  redirect:
    mechanism: server-side-http-302
    input_parameter: return_to
    input_source: session-bound-request
    destination_policy: same-origin-relative-path-only
    external_domains: []
    allowed_schemes:
      - https
  authentication:
    required_session: true
    state_validation: enabled
  data_handling:
    sensitive_values_in_url: prohibited
    referrer_policy: strict-origin-when-cross-origin
    logging: redact-query-values
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: application-router-and-auth-flow
    validation_status: owner-confirmed
```

Khi xác minh bản ghi, cần kiểm tra route thực sự chỉ chấp nhận đường dẫn nội bộ, dữ liệu trong session được gắn với đúng yêu cầu đăng nhập và endpoint không dùng một giá trị query khác để ghi đè đích. Nếu luồng cần domain ngoài, danh sách domain phải được khai báo riêng và xác minh theo từng tích hợp.

## 12. Checklist kiểm kê redirect endpoint

- [ ] Domain, ứng dụng, môi trường và luồng xác thực/giao dịch thuộc phạm vi đã được xác nhận.
- [ ] Đã tìm redirect phía máy chủ, JavaScript, router, meta refresh, proxy và cấu hình nhà cung cấp.
- [ ] Các tham số `next`, `returnUrl`, `redirect_uri`, `continue` và biến thể đã được rà soát.
- [ ] Nguồn dữ liệu tạo đích và điều kiện kích hoạt được ghi nhận.
- [ ] Mỗi endpoint có owner, mục đích, tài sản đích và trạng thái vòng đời.
- [ ] Đích nội bộ được giới hạn bằng route tương đối hoặc cơ chế tương đương.
- [ ] Domain ngoài được kiểm soát bằng allowlist chính xác và có owner.
- [ ] URL được parse và chuẩn hóa nhất quán trước khi kiểm tra.
- [ ] Scheme, hostname, port và path được ràng buộc theo yêu cầu.
- [ ] OAuth/OIDC redirect URI và post-logout URI khớp cấu hình đã đăng ký.
- [ ] State, PKCE và nonce được xác minh theo luồng áp dụng.
- [ ] SAML ACS và callback thanh toán được đối chiếu với cấu hình tin cậy.
- [ ] Token, mã xác thực và dữ liệu cá nhân không bị đưa vào URL không cần thiết.
- [ ] Redirect chain, cache, log và Referrer-Policy được xem xét.
- [ ] Kiểm thử dùng domain và tài khoản thử nghiệm thuộc phạm vi được duyệt.
- [ ] Thay đổi endpoint, allowlist và callback được ghi nhận và rà soát định kỳ.

## Kết luận

Redirect endpoint là điểm điều khiển nơi ứng dụng quyết định người dùng hoặc trình duyệt sẽ đi đến đâu tiếp theo. Kiểm kê đầy đủ cần bao gồm chuyển hướng HTTP, điều hướng phía client, luồng xác thực, callback và cấu hình hạ tầng. Bằng cách truy vết nguồn đích, dùng route nội bộ hoặc allowlist chính xác, ràng buộc callback với đúng yêu cầu, giảm dữ liệu nhạy cảm trong URL và theo dõi thay đổi, tổ chức có thể hạn chế open redirect, bảo vệ luồng xác thực và duy trì các đường điều hướng web trong phạm vi tin cậy.
