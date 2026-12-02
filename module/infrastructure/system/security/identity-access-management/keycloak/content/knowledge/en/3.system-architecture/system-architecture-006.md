# Phụ thuộc vào DNS, TLS, SMTP và thời gian hệ thống

## 1. Keycloak hoạt động trong một chuỗi phụ thuộc

Một hệ thống Keycloak có thể đang chạy, trả lời health check và kết nối được cơ sở dữ liệu nhưng người dùng vẫn không đăng nhập được. Nguyên nhân có thể nằm ở tên miền không phân giải được, chứng chỉ TLS không hợp lệ, email đặt lại mật khẩu không đến hoặc đồng hồ của một thành phần bị lệch.

Bốn nhóm phụ thuộc này tham gia vào các phần khác nhau của hệ thống danh tính:

| Phụ thuộc | Câu hỏi mà nó giải quyết | Hậu quả điển hình khi có lỗi |
|---|---|---|
| DNS | Tên dịch vụ cần kết nối đang trỏ đến đâu? | Không đến được Keycloak, nhà cung cấp danh tính hoặc máy chủ thư |
| TLS | Đang kết nối đúng đầu bên kia và dữ liệu có được bảo vệ không? | Trình duyệt chặn truy cập, trao đổi code/token hoặc gửi thư thất bại |
| SMTP | Hệ thống chuyển email nghiệp vụ đến hạ tầng thư như thế nào? | Không nhận được email xác minh, đặt lại mật khẩu hoặc thông báo liên quan |
| Thời gian hệ thống | Một chứng chỉ, token hoặc hành động còn hợp lệ ở thời điểm nào? | Token bị từ chối, mã OTP sai, phiên và liên kết có hành vi bất thường |

Các phụ thuộc không độc lập hoàn toàn. Kết nối SMTP có thể cần DNS và TLS. Một kết nối TLS hợp lệ lại phụ thuộc vào thời gian đúng để kiểm tra hạn chứng chỉ. Khi Keycloak liên kết một nhà cung cấp danh tính bên ngoài, luồng đăng nhập có thêm các kết nối cần phân giải tên và xác minh TLS.

Trong thiết kế nền tảng danh tính tập trung, cần mô tả các phụ thuộc này thành một phần kiến trúc có chủ sở hữu, chính sách bảo mật, giám sát và phương án xử lý sự cố. Không nên chỉ ghi chúng như vài tham số cấu hình khi triển khai.

## 2. Lập bản đồ các đường kết nối

Xét một nền tảng học tập có Keycloak được công bố tại `https://sso.example.vn`. Keycloak gửi thư qua `smtp.example.vn` và có thể chuyển người dùng đến một nhà cung cấp danh tính của đối tác.

```mermaid
flowchart LR
    B[Trình duyệt người học] -->|DNS và HTTPS| P[Proxy hoặc load balancer]
    P -->|Kết nối theo mô hình TLS đã chọn| K[Keycloak]
    A[Backend ứng dụng] -->|DNS và HTTPS: token, metadata, khóa| P
    K -->|DNS và HTTPS| I[Nhà cung cấp danh tính]
    K -->|DNS và SMTP có TLS| M[Hạ tầng gửi thư]
    M -->|Chuyển phát email| U[Hộp thư người dùng]
    T[Nguồn thời gian tin cậy] -.-> K
    T -.-> A
    T -.-> P
```

Sơ đồ đã lược bỏ các phụ thuộc khác như cơ sở dữ liệu để tập trung vào chủ đề. Trình duyệt, backend ứng dụng và Keycloak có thể dùng các resolver, mạng và kho chứng chỉ tin cậy khác nhau. Vì vậy, việc mở được một URL từ máy quản trị không chứng minh mọi thành phần đều kết nối được.

Một bảng kiểm kê thực tế nên xác định:

| Kết nối | Bên khởi tạo | Điều cần xác định |
|---|---|---|
| Trình duyệt → Keycloak | Thiết bị người dùng | DNS công khai/nội bộ, chuỗi chứng chỉ, hostname công bố |
| Backend → Keycloak | Máy chủ ứng dụng | DNS, tuyến mạng, TLS trust, issuer và endpoint sử dụng |
| Proxy → Keycloak | Proxy/load balancer | HTTP hay HTTPS, kiểm tra chứng chỉ, mạng tin cậy |
| Keycloak → IdP bên ngoài | Node Keycloak | DNS, TLS trust, egress và thời gian chờ |
| Keycloak → SMTP | Node Keycloak | Host, port, TLS mode, tài khoản gửi và giới hạn nhà cung cấp |
| Node → nguồn thời gian | Hệ điều hành/nền tảng | Nguồn đồng bộ, độ lệch, trạng thái đồng bộ và giám sát |

Với nhiều môi trường, hãy lập bảng riêng cho development, kiểm thử và vận hành. Không mặc định các tên miền, CA nội bộ và cổng mạng của một môi trường có thể dùng nguyên trạng ở môi trường khác.

## 3. DNS: tên miền là một phần của danh tính dịch vụ

### 3.1. Tên miền công bố và issuer

Trong OIDC, issuer là định danh của bên phát hành token. Ví dụ:

```text
https://sso.example.vn/realms/learning
```

Issuer gắn với scheme, hostname, port nếu có và đường dẫn. Nó không chỉ là một địa chỉ IP có thể thay thế tùy ý. Một ứng dụng được cấu hình tin issuer công khai không nên tự đổi sang URL nội bộ khác rồi bỏ kiểm tra issuer để “chạy được”.

DNS cho phép đổi hạ tầng phía sau một hostname ổn định mà không bắt người dùng và client biết từng địa chỉ node. Đây là lý do nên chọn hostname công bố ổn định ngay từ đầu. Thay hostname của nền tảng danh tính có thể tác động đến redirect, cookie, metadata OIDC/SAML, cấu hình client và các liên kết đã gửi qua email.

Đổi bản ghi DNS trong khi vẫn giữ nguyên hostname thường có phạm vi ảnh hưởng khác với đổi chính hostname. Hai thao tác này cần kế hoạch khác nhau.

### 3.2. Phân giải tên từ đúng nơi

Các bên có thể nhìn thấy các kết quả khác nhau:

- Thiết bị người dùng dùng DNS công cộng hoặc DNS doanh nghiệp.
- Backend và Keycloak dùng DNS của mạng máy chủ hoặc nền tảng container.
- Proxy có thể dùng resolver và bộ nhớ đệm riêng.
- Một hệ thống thư của bên nhận dùng DNS để đánh giá và chuyển phát thư theo cơ chế riêng.

Với split-horizon DNS, `sso.example.vn` có thể trỏ đến địa chỉ ngoài từ Internet và địa chỉ riêng từ mạng nội bộ. Điều này có thể phù hợp nếu cả hai đường đều cung cấp cùng dịch vụ và chứng chỉ phù hợp hostname. Tuy nhiên, nếu một đường đưa đến proxy mới còn đường kia đến cụm cũ, lỗi có thể chỉ xuất hiện ở một nhóm client.

Khi kiểm tra, cần hỏi “tên này phân giải ra gì từ node đang thất bại?”, thay vì chỉ hỏi “DNS có hoạt động không?”.

### 3.3. TTL không phải cam kết chuyển đổi tức thì

TTL hướng dẫn thời gian giữ bản ghi trong bộ nhớ đệm. Trong thực tế, resolver, client và hạ tầng có thể có chính sách cache riêng. Kết nối TCP đang tồn tại cũng không lập tức chuyển sang một địa chỉ khác chỉ vì DNS vừa đổi.

Do đó:

- Hạ TTL sát thời điểm chuyển đổi không làm các bản ghi đã cache từ trước tự biến mất.
- Đổi DNS không tự di chuyển các kết nối đã thiết lập.
- DNS không tự biết một node còn phục vụ đăng nhập tốt hay không nếu không có cơ chế kiểm tra và điều phối tương ứng.
- Một bản ghi sai có thể gây gián đoạn kéo dài đến khi cache cũ hết hiệu lực hoặc được xử lý theo đúng phạm vi.

Khi chuyển hạ tầng, cần chuẩn bị TTL từ trước, giữ đường cũ hoạt động trong khoảng chuyển tiếp phù hợp và kiểm tra cả những bên gọi từ mạng nội bộ.

### 3.4. Lỗi DNS có nhiều hình thức

| Hiện tượng | Cách hiểu ban đầu |
|---|---|
| Không có bản ghi tên cần tìm | Tên sai, bản ghi thiếu hoặc đang truy vấn nhầm vùng DNS |
| Truy vấn timeout | Resolver hoặc đường mạng đến resolver gặp vấn đề |
| Có địa chỉ nhưng kết nối thất bại | DNS đã trả lời; cần xét tuyến mạng, cổng, listener hoặc dịch vụ đích |
| Một số lần kết nối được, một số lần lỗi | Có thể có nhiều địa chỉ với mức hoạt động khác nhau hoặc cache không đồng nhất |
| Chỉ lỗi với IPv6 hoặc IPv4 | Bản ghi và khả năng kết nối của hai họ địa chỉ không tương đương |

Việc tên phân giải được là điều kiện cần, chưa phải bằng chứng dịch vụ khả dụng. Ngược lại, kết nối trực tiếp bằng IP có thể không phù hợp để kiểm chứng một dịch vụ HTTPS cần hostname cho SNI và xác minh chứng chỉ.

## 4. TLS: bảo vệ từng chặng có chủ đích

### 4.1. TLS bảo vệ cả bí mật và danh tính đầu bên kia

Keycloak xử lý mật khẩu, authorization code, token, cookie phiên và các hành động quản trị. TLS giúp bảo vệ dữ liệu trên đường truyền và cho phép bên gọi xác minh mình đang giao tiếp với đúng dịch vụ.

Một kết nối TLS đúng cần quan tâm ít nhất:

- Hostname bên gọi sử dụng phải phù hợp với tên trong chứng chỉ.
- Chứng chỉ phải còn trong khoảng hiệu lực.
- Chuỗi chứng chỉ phải dẫn đến một CA được bên gọi tin cậy.
- Dịch vụ phải gửi đủ phần chuỗi cần thiết để client dựng đường tin cậy.
- Thuật toán và giao thức phải phù hợp chính sách bảo mật của tổ chức.
- Bên gọi phải thực sự thực hiện kiểm tra chứng chỉ và hostname.

“Đã mã hóa” không đủ nếu client chấp nhận mọi chứng chỉ hoặc không kiểm tra hostname. Khi đó dữ liệu có thể được mã hóa với một đầu bên kia chưa được xác minh.

### 4.2. Chọn mô hình TLS tại proxy

Ba mô hình thường gặp có ranh giới khác nhau:

| Mô hình | Trình duyệt → proxy | Proxy → Keycloak | Hệ quả kiến trúc |
|---|---|---|---|
| Kết thúc TLS tại proxy | TLS | HTTP | Chặng nội bộ cần được bảo vệ bằng mạng, kiểm soát truy cập và chính sách đã chấp nhận |
| TLS kết thúc rồi mã hóa lại | TLS | TLS mới | Proxy cần xác minh chứng chỉ của Keycloak và quản lý trust phù hợp |
| TLS passthrough | Luồng TLS đi qua proxy | TLS kết thúc tại Keycloak | Keycloak giữ chứng chỉ phía dịch vụ; khả năng xử lý HTTP ở proxy khác mô hình terminate |

Không có một lựa chọn đúng cho mọi triển khai. Quyết định phải dựa trên ranh giới mạng, yêu cầu bảo mật, khả năng quản trị chứng chỉ và năng lực vận hành.

Nếu dùng HTTP trên chặng proxy → Keycloak, không được đồng thời xem mạng nội bộ là nơi mọi nguồn đều được phép truy cập. Cổng dịch vụ cần giới hạn cho các nguồn dự kiến. Nếu mã hóa lại, việc bỏ xác minh chứng chỉ ở proxy làm mất một phần quan trọng của thiết kế.

### 4.3. URL công khai và header chuyển tiếp

Một proxy có thể nhận HTTPS từ người dùng rồi gọi HTTP đến Keycloak. Keycloak vẫn cần hiểu URL mà bên ngoài dùng để tạo redirect, công bố metadata và xây dựng liên kết phù hợp.

Sai cấu hình có thể dẫn đến:

```text
Người dùng mở: https://sso.example.vn
Liên kết được tạo ra: http://keycloak-internal:8080/...
```

Hậu quả không chỉ là giao diện sai địa chỉ. Client có thể không chấp nhận issuer, trình duyệt không truy cập được hostname nội bộ hoặc email chứa liên kết không sử dụng được.

Cần cấu hình hostname công khai và cơ chế xử lý proxy theo phiên bản triển khai. Header như `Forwarded` hoặc các biến thể `X-Forwarded-*` chỉ được tin khi đến qua proxy đã xác định và được xử lý đúng. Không cho phép một yêu cầu bên ngoài tự giả mạo hostname rồi làm Keycloak sinh liên kết xác minh hoặc đặt lại mật khẩu đến một miền tùy ý.

### 4.4. TLS đầu vào và TLS đầu ra là hai hướng độc lập

Cài chứng chỉ hợp lệ cho `sso.example.vn` không tự làm Keycloak tin chứng chỉ của mọi IdP hoặc SMTP server phía ngoài. Cần phân biệt:

- **Chứng chỉ phục vụ:** chứng minh danh tính của endpoint Keycloak hoặc proxy cho bên gọi.
- **Kho tin cậy:** tập CA hoặc chính sách mà một thành phần dùng để xác minh dịch vụ nó kết nối đến.

Tương tự, trình duyệt có thể tin một CA nội bộ nhưng backend ứng dụng chưa được cấu hình tin CA đó. Khi ấy giao diện đăng nhập vẫn mở được còn yêu cầu đổi code từ backend lại thất bại.

Khi thay CA, cần triển khai chuỗi tin cậy mới cho các bên gọi liên quan trước hoặc theo lộ trình có khoảng chuyển tiếp. Không chữa lỗi bằng cách tắt xác minh TLS trên toàn hệ thống.

### 4.5. Gia hạn chứng chỉ là một quy trình vận hành

Theo dõi ngày hết hạn là cần thiết nhưng chưa đủ. Một lần gia hạn chỉ hoàn thành khi chứng chỉ mới thực sự được endpoint phục vụ và được các client chấp nhận.

Quy trình nên bao gồm:

1. Cấp chứng chỉ mới đúng tên dịch vụ và chính sách khóa.
2. Triển khai đầy đủ chuỗi chứng chỉ, bảo vệ khóa riêng.
3. Áp dụng cơ chế nạp lại hoặc triển khai lại phù hợp với thành phần đang giữ TLS.
4. Kiểm tra endpoint từ mạng người dùng và mạng ứng dụng.
5. Kiểm tra tất cả các node/proxy có thể nhận kết nối.
6. Duy trì khả năng quay về cấu hình còn hợp lệ nếu quá trình triển khai có lỗi.

Không mặc định một file chứng chỉ đã được thay trên đĩa đồng nghĩa mọi tiến trình và mọi node đã dùng nó. Khi có nhiều địa chỉ DNS hoặc nhiều điểm ingress, cần kiểm tra tính đồng nhất của toàn bộ đường phục vụ.

## 5. SMTP: phụ thuộc của các hành trình nhận dạng qua email

### 5.1. SMTP tham gia những chức năng nào?

Keycloak có thể sử dụng cấu hình email của realm để phục vụ các hành động như xác minh địa chỉ email và đặt lại mật khẩu. Tác động chính xác phụ thuộc authentication flow, required action và chính sách đang áp dụng.

Nếu ứng dụng yêu cầu người dùng mới xác minh email trước khi vào hệ thống, sự cố gửi thư có thể ngăn toàn bộ nhóm đăng ký mới hoàn tất đăng nhập. Nếu chỉ dùng email cho đặt lại mật khẩu, người dùng đang có mật khẩu và MFA hoạt động có thể vẫn đăng nhập được, nhưng những người cần khôi phục tài khoản sẽ bị chặn.

Vì vậy, mức quan trọng của SMTP phải được đánh giá theo hành trình người dùng, không chỉ theo việc “màn hình login vẫn hiện”.

### 5.2. Các thông số cần thống nhất

| Nhóm | Nội dung cần quyết định |
|---|---|
| Kết nối | Hostname, port, timeout và tuyến egress |
| Bảo mật | TLS ngầm định hoặc STARTTLS, xác minh chứng chỉ |
| Xác thực | Tài khoản hoặc phương thức được dịch vụ SMTP hỗ trợ, cách giữ bí mật |
| Danh tính người gửi | Địa chỉ From, tên hiển thị, địa chỉ phản hồi nếu dùng |
| Chính sách gửi | Hạn mức, người nhận được phép, môi trường sandbox, chống lạm dụng |
| Khả năng chuyển phát | Cấu hình miền gửi, SPF/DKIM/DMARC theo hạ tầng thư và theo dõi kết quả |

Port 587 thường được dùng cho message submission với STARTTLS; port 465 thường được dùng với TLS ngay khi kết nối. Đây là các quy ước phổ biến, không thay thế tài liệu cấu hình của dịch vụ thư cụ thể. Không chọn mode chỉ bằng cách đoán từ số port.

STARTTLS bắt đầu từ kết nối SMTP rồi nâng cấp lên TLS. Khi chính sách yêu cầu TLS, hệ thống phải thất bại nếu không thể thiết lập bảo vệ cần thiết, thay vì âm thầm gửi thông tin nhạy cảm qua kết nối không được bảo vệ. Với TLS ngầm định, quá trình TLS diễn ra trước trao đổi SMTP thông thường; chọn nhầm hai mode thường làm kết nối thất bại ngay đầu.

### 5.3. SMTP chấp nhận không có nghĩa người dùng đã nhận

Có thể tách hành trình email thành các mốc:

```text
Keycloak tạo email
    → kết nối và xác thực với SMTP
    → SMTP chấp nhận thư
    → hạ tầng thư chuyển phát
    → máy chủ người nhận chấp nhận
    → thư xuất hiện ở Inbox hoặc thư mục khác
    → người dùng đọc và bấm liên kết
```

Một thông báo gửi thành công tại Keycloak thường chỉ xác nhận một phần hành trình. Email vẫn có thể bị trì hoãn, bị từ chối ở chặng sau, vào thư rác hoặc bị chính sách tổ chức giữ lại.

SPF, DKIM và DMARC giúp hệ thống nhận đánh giá quyền gửi và tính phù hợp của danh tính miền. Chúng không đảm bảo mọi email đều vào Inbox và không thay cho TLS trên đường Keycloak kết nối SMTP. Các cấu hình này thường nằm ở DNS và hạ tầng thư; cần phối hợp với chủ sở hữu miền gửi.

Đừng mặc định Keycloak cung cấp một hàng đợi gửi email bền vững với chính sách retry theo mọi nhu cầu nghiệp vụ. Nếu độ tin cậy email là yêu cầu quan trọng, cần xác nhận rõ hành vi của triển khai đang dùng và khả năng tiếp nhận, lưu đệm, retry, giới hạn tải của hạ tầng thư.

### 5.4. Liên kết trong email cũng là một mặt bảo mật

Email xác minh hoặc đặt lại mật khẩu có thể chứa liên kết mang token cho một hành động cụ thể. Cần bảo đảm:

- Liên kết dùng hostname công khai đúng và HTTPS.
- Thời hạn đủ cho trải nghiệm thực tế nhưng không dài hơn nhu cầu.
- Nội dung email không hướng người dùng đến hostname nội bộ hoặc môi trường khác.
- Log, hệ thống phân tích và hỗ trợ không thu thập toàn bộ liên kết chứa token.
- Tài khoản SMTP và hộp thư hỗ trợ không bị dùng như kho chia sẻ thông tin khôi phục.

Không tăng thời hạn liên kết rất dài chỉ để che việc email thường xuyên đến chậm. Cần xử lý nguyên nhân chuyển phát và thiết kế cách gửi lại có kiểm soát.

Nếu hệ thống quét email tự động mở liên kết trước người dùng, hành vi thực tế cần được kiểm tra với loại hành động và cơ chế xác nhận đang dùng. Không quy mọi lỗi “liên kết không còn hợp lệ” cho đồng hồ hay cho người dùng bấm quá chậm.

### 5.5. Tránh biến gửi thư thành điểm lạm dụng

Chức năng gửi lại email xác minh và đặt lại mật khẩu cần có giới hạn phù hợp để giảm spam, quấy rối người dùng và vượt hạn mức dịch vụ SMTP. Phản hồi trên giao diện cũng cần được thiết kế để không dễ dàng tiết lộ danh sách tài khoản.

Đổi mật khẩu SMTP hoặc thu hồi quyền gửi có thể làm nhiều realm cùng lỗi nếu cùng dùng một tài khoản. Cần kiểm kê phạm vi chia sẻ, có lịch luân chuyển bí mật và kiểm tra hành trình gửi thư sau khi thay đổi.

## 6. Thời gian hệ thống: nền tảng của các quyết định có hạn dùng

### 6.1. Những nơi sử dụng thời gian

Danh tính số có nhiều điều kiện chỉ hợp lệ trong một khoảng thời gian:

| Cơ chế | Vai trò của đồng hồ |
|---|---|
| TLS | Xét chứng chỉ đã bắt đầu hiệu lực và đã hết hạn hay chưa |
| Token | Xét hạn dùng và thời điểm bắt đầu hiệu lực nếu có |
| Authorization code và giao dịch đăng nhập | Giới hạn khoảng thời gian được phép hoàn thành |
| Phiên và hành động tài khoản | Áp dụng timeout và tuổi thọ theo chính sách |
| TOTP | Tính mã theo các bước thời gian |
| Log và điều tra sự cố | Ghép các sự kiện giữa proxy, Keycloak, ứng dụng và hạ tầng thư |

Trong JWT, `exp` thể hiện thời điểm hết hạn và `nbf`, nếu có, thể hiện thời điểm chưa được phép sử dụng trước đó. `iat` thể hiện thời điểm phát hành; cách kiểm tra tuổi token hoặc thời điểm phát hành trong tương lai còn phụ thuộc giao thức, thư viện và chính sách. Không nên đồng nhất mọi claim thời gian thành cùng một kiểm tra.

### 6.2. UTC không đồng nghĩa đồng hồ chính xác

UTC là một cách biểu diễn và quy chiếu thời gian. Một máy được đặt múi giờ UTC vẫn có thể chậm hoặc nhanh nhiều phút so với thời gian thực.

Ngược lại, một máy hiển thị múi giờ Việt Nam vẫn có thể có thời gian tuyệt đối đúng nếu hệ điều hành được đồng bộ chính xác. Khi vận hành nhiều thành phần, cần thống nhất cách hiển thị trong log và công cụ, đồng thời giám sát độ lệch thực tế của đồng hồ.

Các timestamp dạng Unix được dùng trong nhiều giao thức không phụ thuộc cách người vận hành hiển thị múi giờ. Thay timezone không phải cách sửa lỗi token do đồng hồ lệch.

### 6.3. Lệch đồng hồ ảnh hưởng hai chiều

Giả sử token được phát hành đúng lúc và hết hạn sau một khoảng ngắn:

- API chạy nhanh hơn thời gian thực có thể xem token đã hết hạn sớm.
- API chạy chậm có thể chấp nhận token quá thời điểm mà thiết kế mong muốn.
- Máy kiểm tra chứng chỉ chạy sai có thể báo chứng chỉ chưa có hiệu lực hoặc đã hết hạn.
- Thiết bị tạo TOTP lệch với phía kiểm tra có thể tạo mã không được chấp nhận.

Trong cụm nhiều node, lệch giữa các node có thể làm lỗi xuất hiện không ổn định theo nơi xử lý yêu cầu. Một node sai giờ đủ để tạo các triệu chứng “lúc được lúc không” dù phần lớn cụm vẫn bình thường.

Đặt đồng hồ lùi cũng có thể làm một số dữ liệu có hạn dùng bị đánh giá theo thời điểm cũ. Do đó, không thay đổi thời gian bằng tay như một biện pháp thử nhanh trên hệ thống đang phục vụ người dùng.

### 6.4. Clock skew là dung sai, không phải phương án đồng bộ

Một số thư viện cho phép dung sai nhỏ khi kiểm tra thời gian token để chịu được độ lệch vận hành hữu hạn. Dung sai này làm thay đổi ranh giới chấp nhận thực tế và phải nằm trong chính sách chung.

Nếu tăng dung sai quá lớn, token có thể được chấp nhận lâu hơn dự kiến hoặc quá sớm so với điều kiện hiệu lực. Nó cũng không sửa được mọi vấn đề, chẳng hạn TOTP, chứng chỉ TLS hoặc log không ghép được giữa các hệ thống.

Cần có nguồn thời gian đáng tin cậy, cơ chế đồng bộ của hệ điều hành/nền tảng và cảnh báo mất đồng bộ. Với máy ảo hoặc container, phải hiểu đồng hồ thực tế do lớp nào quản lý; container thường sử dụng thời gian của host nên sửa trong một thành phần riêng lẻ không phải phương án vận hành chuẩn.

## 7. Thiết kế khả dụng theo từng hành trình người dùng

Không phải mọi phụ thuộc lỗi đều làm mọi thao tác thất bại ngay lập tức. Cần phân tích theo hoạt động:

| Hoạt động | DNS/TLS liên quan | SMTP | Thời gian |
|---|---|---|---|
| Mở màn hình đăng nhập | Đường đến Keycloak và các dịch vụ cần tải | Thường chưa cần | TLS và các trạng thái đăng nhập vẫn cần đúng |
| Đăng nhập bằng mật khẩu và TOTP | Đường đến Keycloak, có thể thêm hệ thống liên kết | Tùy flow/required action | Đặc biệt quan trọng với TOTP và token |
| Đăng nhập qua IdP bên ngoài | Cả Keycloak lẫn IdP và các kết nối trao đổi | Tùy chính sách | Cần cho chứng chỉ và thông điệp xác thực |
| Đặt lại mật khẩu qua email | Keycloak, SMTP và đường mở liên kết | Bắt buộc cho hành trình này | Hạn dùng liên kết và chứng chỉ |
| API kiểm tra access token tại chỗ | Có thể dùng khóa/metadata đã cache | Không thuộc đường gọi thông thường | Cần kiểm tra hạn token |
| Làm mới token | Đường đến token endpoint | Thường không cần | Phiên và token phải phù hợp thời gian |

API đang có khóa công khai trong cache và đủ thông tin xác minh có thể tiếp tục kiểm tra một số token đã phát hành dù Keycloak tạm thời không truy cập được. Điều này không có nghĩa đăng nhập mới và làm mới token vẫn hoạt động. Nếu phải tải khóa mới do luân chuyển khóa hoặc dùng introspection, hành vi cũng khác.

Tương tự, SMTP lỗi không nhất thiết làm phiên hiện có biến mất. Nhưng nếu email là bước bắt buộc trong flow, người dùng liên quan vẫn bị chặn. Các tuyên bố khả dụng cần chỉ rõ “hoạt động nào vẫn làm được” thay vì chỉ nói dịch vụ còn sống.

### Đặt timeout và retry có giới hạn

Mọi kết nối ra ngoài cần timeout phù hợp để một phụ thuộc chậm không giữ tài nguyên vô hạn. Retry phải xét tính an toàn và khả năng lặp của thao tác:

- Không lặp mù quáng một hành động gửi email khiến người dùng nhận nhiều thư và tăng tải.
- Không cho rằng mọi giao dịch đổi authorization code có thể retry vô hạn; code có tính chất một lần và kết quả timeout có thể không rõ đã được tiêu thụ hay chưa.
- Không để tất cả node cùng retry với nhịp giống nhau tạo đợt tải lớn khi dịch vụ vừa phục hồi.

Giới hạn tốc độ, backoff và quan sát số lần thất bại giúp tránh biến một sự cố nhỏ ở phụ thuộc thành cạn tài nguyên của Keycloak hoặc ứng dụng.

## 8. Giám sát phải kiểm chứng từ đúng góc nhìn

### 8.1. Các tín hiệu cần theo dõi

| Nhóm | Tín hiệu hữu ích | Giới hạn của tín hiệu |
|---|---|---|
| DNS | Thời gian phân giải, lỗi resolver, kết quả từ các vùng mạng | Có địa chỉ không chứng minh dịch vụ đích khỏe |
| TLS | Hạn chứng chỉ, hostname/chain, lỗi handshake từ từng bên gọi | Chứng chỉ còn hạn có thể vẫn sai tên hoặc thiếu chuỗi |
| SMTP | Kết nối, xác thực, tỷ lệ chấp nhận, độ trễ và phản hồi chuyển phát | SMTP chấp nhận chưa chứng minh đến Inbox |
| Thời gian | Trạng thái đồng bộ, độ lệch, nguồn đang dùng và thay đổi bất thường | Nhìn timestamp đẹp không chứng minh đồng hồ đúng |
| Hành trình | Đăng nhập, MFA, email và callback tổng hợp | Một tài khoản tổng hợp không bao phủ mọi tenant/flow |

Theo dõi endpoint Keycloak từ bên ngoài giúp thấy những lỗi mà health check nội bộ có thể bỏ sót: DNS công khai, chứng chỉ của ingress hoặc tuyến mạng từ người dùng. Đồng thời cần kiểm tra từ mạng ứng dụng để thấy lỗi trust hoặc DNS chỉ có ở backend.

### 8.2. Kiểm tra tổng hợp có kiểm soát

Một hành trình kiểm tra định kỳ có thể gồm:

1. Phân giải hostname và kết nối HTTPS đến metadata OIDC của realm kiểm thử.
2. Kiểm tra issuer và endpoint công bố phù hợp URL mong đợi.
3. Thực hiện một luồng đăng nhập kiểm thử được phép và xác nhận callback.
4. Gửi email đến hộp thư kiểm thử rồi đo độ trễ đến nơi nhận nếu hạ tầng cho phép.
5. Theo dõi trạng thái đồng bộ thời gian ở các lớp hạ tầng liên quan.

Không dùng tài khoản quản trị realm cho phép thử đăng nhập thông thường. Tài khoản kiểm thử cần quyền tối thiểu, không chứa dữ liệu người học và có giới hạn tần suất. Nếu hành trình cần MFA, thiết kế phép kiểm tra riêng phù hợp thay vì vô hiệu hóa MFA cho người dùng thật.

### 8.3. Ví dụ công cụ chẩn đoán

Các lệnh sau là ví dụ cho người vận hành chạy từ môi trường thích hợp. Chúng không thay đổi cấu hình hệ thống.

```powershell
# Xem phân giải tên từ một máy Windows
Resolve-DnsName sso.example.vn

# Xem trạng thái dịch vụ đồng bộ thời gian Windows
w32tm /query /status

# Xem thời gian hiển thị kèm múi giờ
Get-Date -Format o
```

Nếu đã cài OpenSSL, có thể quan sát TLS của một endpoint bằng hostname đúng:

```text
openssl s_client -connect sso.example.vn:443 -servername sso.example.vn -verify_hostname sso.example.vn -verify_return_error
```

Để thử bắt tay STARTTLS với SMTP theo cấu hình của nhà cung cấp:

```text
openssl s_client -starttls smtp -connect smtp.example.vn:587 -servername smtp.example.vn -verify_hostname smtp.example.vn -verify_return_error
```

Một công cụ chẩn đoán có kho CA riêng có thể cho kết quả khác tiến trình thực tế. Vì vậy cần xác nhận cả ứng dụng thực có tin chuỗi chứng chỉ đó không. Không đưa mật khẩu SMTP, token hay liên kết hành động vào lịch sử lệnh hoặc đầu ra hỗ trợ.

## 9. Khoanh vùng sự cố theo bằng chứng

### Tình huống 1: trình duyệt vào được, ứng dụng không đổi được code

Quan sát: trang đăng nhập Keycloak mở bình thường, người dùng nhập thông tin thành công nhưng callback của ứng dụng báo lỗi kết nối token endpoint.

Cách phân tích:

1. Trình duyệt và backend là hai bên gọi khác nhau.
2. Kiểm tra backend phân giải hostname thành địa chỉ nào và có tuyến đến đó không.
3. Kiểm tra backend có tin CA đang phục vụ Keycloak không.
4. Kiểm tra hostname, chuỗi chứng chỉ, thời gian của máy backend và URL token endpoint từ metadata.
5. Chỉ khi kết nối TLS thành công mới tiếp tục phân tích lỗi giao thức ở bước đổi code.

Không cần đổi redirect URI hoặc bỏ xác minh issuer chỉ vì lỗi thực tế là trust TLS của backend.

### Tình huống 2: email test gửi thành công nhưng người dùng không nhận

Quan sát: Keycloak không báo lỗi SMTP, nhưng email đặt lại mật khẩu đến rất chậm hoặc vào thư rác.

Cách phân tích:

- Kiểm tra SMTP đã chấp nhận hay chỉ kết nối thành công.
- Dùng mã tương quan/message identifier phù hợp để tra cứu ở hạ tầng thư, tránh lưu toàn bộ liên kết nhạy cảm.
- Kiểm tra chính sách sandbox, hạn mức, domain người nhận và phản hồi chuyển phát.
- Kiểm tra cấu hình miền gửi và phân loại thư phía người nhận.
- Đo độ trễ toàn hành trình trước khi xem xét điều chỉnh thời hạn liên kết.

Một phép thử kết nối SMTP không thay thế phép thử chuyển phát đến hộp thư.

### Tình huống 3: TOTP và token chỉ lỗi trên một phần yêu cầu

Quan sát: cùng người dùng và cùng ứng dụng, có lần đăng nhập thành công, có lần báo mã OTP sai hoặc token chưa hợp lệ/hết hạn.

Cách phân tích:

1. Gắn mã tương quan với node xử lý và thời điểm sự kiện.
2. Kiểm tra độ lệch đồng hồ từng node Keycloak, API và hạ tầng liên quan.
3. Xem node nào mất nguồn đồng bộ hoặc vừa khởi động lại sau thời gian dài.
4. Kiểm tra thiết bị tạo TOTP nếu lỗi tập trung vào một người dùng.
5. Sửa đồng bộ rồi quan sát lại trước khi mở rộng dung sai xác thực.

Không tăng cửa sổ chấp nhận TOTP hoặc clock skew trên toàn hệ thống khi chưa biết nguồn lệch.

### Tình huống 4: gia hạn chứng chỉ xong nhưng vẫn có báo hết hạn

Khả năng thường gặp gồm một proxy chưa cập nhật, một địa chỉ IPv6 vẫn trỏ đến điểm phục vụ cũ, node giữ chứng chỉ cũ trong tiến trình hoặc client đi qua một đường mạng khác.

Cần kiểm tra từng điểm có thể kết thúc TLS, các bản ghi DNS và đường đi thực tế của bên báo lỗi. Không kết luận người dùng nhìn nhầm chỉ vì một lần truy cập từ máy quản trị thấy chứng chỉ mới.

## 10. Kiểm soát thay đổi và trách nhiệm vận hành

Bốn nhóm phụ thuộc thường do nhiều nhóm quản lý. Sự cố kéo dài khi không rõ ai có quyền thay bản ghi DNS, ai giữ khóa chứng chỉ, ai quản lý tài khoản SMTP và ai chịu trách nhiệm đồng bộ thời gian của host.

Mỗi phụ thuộc nên có thông tin tối thiểu:

```text
Tên dịch vụ và môi trường
Chủ sở hữu kỹ thuật, cách liên hệ nội bộ
Các bên sử dụng và hành trình bị ảnh hưởng
Hostname, port và vùng mạng được phép
Cách xác minh TLS và nguồn tin cậy
Chính sách bí mật, gia hạn và luân chuyển
Tín hiệu cảnh báo và cách kiểm tra từ bên gọi
Quy trình thay đổi, kiểm chứng và quay lại
```

Một kế hoạch thay đổi hợp lý luôn nối thao tác hạ tầng với kiểm chứng nghiệp vụ. Sau khi đổi DNS hoặc chứng chỉ, cần thử đăng nhập và trao đổi token. Sau khi đổi SMTP, cần thử nhận email và mở liên kết đúng môi trường. Sau khi xử lý đồng bộ thời gian, cần kiểm tra token, MFA và dữ liệu quan sát giữa các node.

Cũng cần tách môi trường thử nghiệm với vận hành. Email kiểm thử không được gửi nhầm tới người dùng thật; hostname kiểm thử không nên xuất hiện trong email vận hành; CA hoặc thông tin SMTP thử nghiệm không được vô tình thay thế cấu hình đang phục vụ.

## 11. Những bất biến cần giữ trong kiến trúc

Một triển khai Keycloak đáng tin cậy duy trì các điều kiện sau:

- Mọi bên gọi dùng hostname và issuer đã được xác định, không sửa tùy ý để vượt qua lỗi kết nối.
- Từng chặng kết nối có quyết định rõ về TLS, xác minh danh tính và ranh giới tin cậy.
- Email được đánh giá bằng hành trình chuyển phát thực tế và tính an toàn của liên kết hành động.
- Thời gian được đồng bộ, giám sát và duy trì trong giới hạn mà các cơ chế xác thực yêu cầu.
- Sự cố được khoanh vùng theo bên gọi và bước thất bại, thay vì tắt kiểm tra bảo mật để che triệu chứng.

DNS đưa các thành phần đến đúng địa chỉ, TLS xác minh và bảo vệ đường kết nối, SMTP hỗ trợ các hành trình dựa trên email, còn thời gian quyết định các bằng chứng có còn hiệu lực. Đưa cả bốn vào thiết kế và vận hành giúp Keycloak đáp ứng vai trò nền tảng danh tính tập trung cho toàn hệ thống.