# Chứng chỉ số giải quyết bài toán xác thực như thế nào?

Khi một thiết bị, máy chủ hoặc người dùng kết nối qua mạng, bên nhận cần biết mình đang giao tiếp với đúng đối tượng dự kiến. Một tên máy chủ, địa chỉ email hoặc tên tài khoản chỉ là thông tin được khai báo; bất kỳ ai cũng có thể tự nhận mình là đối tượng đó. Xác thực bằng chứng chỉ số giải quyết vấn đề này bằng cách liên kết một danh tính với khóa công khai và cung cấp cách kiểm tra liên kết đó.

Chứng chỉ số không tự chứng minh mọi điều về một cá nhân hay tổ chức. Nó là một bằng chứng mật mã được phát hành theo chính sách của một tổ chức cấp chứng chỉ. Bên xác thực phải kiểm tra chứng chỉ, xác minh bên đang kết nối thực sự sở hữu khóa riêng tương ứng và quyết định có tin cậy danh tính đó trong ngữ cảnh hiện tại hay không.

Bài học này trình bày nền tảng xác thực bằng chứng chỉ số, vai trò của hạ tầng khóa công khai (PKI), quy trình kiểm tra chứng chỉ, cách TLS sử dụng chứng chỉ và những lỗi thường gặp khi triển khai.

## 1. Bài toán xác thực trên môi trường mạng

Giả sử một ứng dụng cần kết nối đến máy chủ `portal.example.com`. Ứng dụng phải trả lời được câu hỏi: máy chủ ở đầu bên kia có thực sự là máy chủ mà ứng dụng định kết nối không?

Nếu chỉ dựa vào tên máy chủ hoặc thông điệp tự khai báo, kẻ tấn công có thể giả mạo máy chủ và trả lời rằng mình là `portal.example.com`. Nếu ứng dụng gửi mật khẩu hoặc dữ liệu nhạy cảm cho máy chủ giả mạo, thông tin có thể bị đánh cắp dù kết nối vẫn được mã hóa.

Xác thực cần có bằng chứng mà bên kia khó có thể giả mạo. Mật mã khóa công khai cung cấp một cơ chế như vậy:

- Một cặp khóa gồm **khóa công khai** và **khóa riêng** có quan hệ toán học với nhau.
- Khóa công khai có thể được chia sẻ. Khóa riêng phải được giữ bí mật bởi chủ thể sở hữu.
- Một chữ ký số tạo bằng khóa riêng có thể được kiểm tra bằng khóa công khai tương ứng.
- Một bên có thể gửi thử thách ngẫu nhiên hoặc thực hiện bước bắt tay mật mã để bên kia chứng minh đang kiểm soát khóa riêng.

Tuy nhiên, chỉ có khóa công khai vẫn chưa trả lời được khóa đó thuộc về ai. Chứng chỉ số bổ sung phần liên kết giữa khóa công khai và danh tính.

## 2. Chứng chỉ số là gì?

Chứng chỉ số là một cấu trúc dữ liệu điện tử, thường theo chuẩn X.509, chứa khóa công khai cùng thông tin nhận diện và các thuộc tính sử dụng khóa. Tổ chức cấp chứng chỉ (Certificate Authority, viết tắt CA) ký số lên nội dung chứng chỉ để bên nhận có thể kiểm tra chứng chỉ có được phát hành bởi một CA mà mình tin cậy hay không.

Một chứng chỉ X.509 thường chứa các thông tin:

| Trường | Ý nghĩa |
|---|---|
| Subject | Chủ thể hoặc danh tính được chứng chỉ mô tả |
| Subject Public Key Info | Khóa công khai và thuật toán khóa |
| Issuer | Tổ chức hoặc CA đã phát hành chứng chỉ |
| Serial Number | Số định danh chứng chỉ do issuer cấp |
| Validity | Khoảng thời gian chứng chỉ có hiệu lực |
| Signature Algorithm | Thuật toán được dùng để ký chứng chỉ |
| Signature Value | Chữ ký số của issuer trên dữ liệu chứng chỉ |
| Subject Alternative Name (SAN) | Các tên miền, địa chỉ hoặc danh tính thay thế được chứng chỉ đại diện |
| Key Usage và Extended Key Usage | Những mục đích sử dụng khóa được phép |
| Basic Constraints | Cho biết chứng chỉ có thể đại diện cho CA hay không |

Chứng chỉ chứa **khóa công khai**, không chứa khóa riêng. Khóa riêng được tạo và lưu giữ ở phía chủ thể, chẳng hạn trong hệ điều hành, kho khóa được bảo vệ, thiết bị phần cứng hoặc dịch vụ quản lý khóa.

Một chứng chỉ máy chủ có thể liên kết tên DNS với khóa công khai. Một chứng chỉ người dùng hoặc thiết bị có thể liên kết định danh của họ với khóa công khai theo chính sách xác minh danh tính của CA. Loại danh tính được chứng chỉ thể hiện và mức độ tin cậy của nó phụ thuộc vào quy trình cấp phát.

### Chứng chỉ không phải là gì?

- **Không phải mật khẩu:** chứng chỉ có thể được công khai; bí mật cần bảo vệ là khóa riêng.
- **Không phải khóa riêng:** gửi chứng chỉ cho bên kết nối không làm lộ khóa riêng.
- **Không phải bằng chứng tự động về quyền truy cập:** chứng chỉ xác thực danh tính hoặc khóa; hệ thống vẫn phải áp dụng chính sách phân quyền.
- **Không phải bảo đảm rằng chủ thể luôn an toàn:** khóa riêng có thể bị đánh cắp, chứng chỉ có thể hết hạn hoặc bị thu hồi.
- **Không phải dữ liệu được mã hóa:** chữ ký CA xác nhận tính toàn vẹn và nguồn phát hành theo chuỗi tin cậy; nó không che giấu nội dung chứng chỉ.

## 3. Cặp khóa công khai và khóa riêng hỗ trợ xác thực

Để hiểu cách chứng chỉ hoạt động, cần phân biệt hai vai trò của cặp khóa:

1. **Khóa riêng** được chủ thể giữ bí mật và dùng để tạo chữ ký số hoặc thực hiện thao tác mật mã chứng minh quyền kiểm soát khóa.
2. **Khóa công khai** được đưa vào chứng chỉ để bên khác kiểm tra chữ ký hoặc sử dụng trong giao thức mật mã phù hợp.

Ví dụ, một máy chủ muốn chứng minh mình kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ. Máy chủ có thể ký một dữ liệu thử thách được tạo riêng cho phiên kết nối. Bên xác thực dùng khóa công khai trong chứng chỉ để kiểm tra chữ ký. Nếu chữ ký hợp lệ, bên xác thực có bằng chứng rằng phía kết nối đã thực hiện thao tác cần khóa riêng tương ứng.

Thử thách phải được thiết kế để chống phát lại. Nếu chỉ gửi một chữ ký cố định cho mọi kết nối, kẻ tấn công có thể ghi lại chữ ký hợp lệ rồi phát lại. Các giao thức xác thực hiện đại gắn bằng chứng vào phiên hoặc dữ liệu bắt tay cụ thể, thường sử dụng dữ liệu ngẫu nhiên và thông tin phiên.

Việc chứng minh quyền kiểm soát khóa riêng không đồng nghĩa chứng minh danh tính ngoài đời thực. Ý nghĩa của danh tính trong chứng chỉ phụ thuộc vào CA đã kiểm tra thông tin gì trước khi cấp chứng chỉ.

## 4. CA và hạ tầng khóa công khai (PKI)

PKI là tập hợp chính sách, vai trò, quy trình và công nghệ dùng để tạo, cấp phát, quản lý, xác minh, gia hạn và thu hồi chứng chỉ số. PKI giúp nhiều bên không cần trao đổi bí mật trực tiếp với nhau vẫn có thể xây dựng niềm tin dựa trên các CA được cấu hình tin cậy.

Các thành phần thường gặp:

- **Root CA:** CA gốc đóng vai trò điểm tin cậy. Chứng chỉ gốc thường được cài đặt sẵn trong kho tin cậy của hệ điều hành, trình duyệt hoặc tổ chức.
- **Intermediate CA:** CA trung gian được CA cấp cao hơn ký và thường dùng để phát hành chứng chỉ cho máy chủ, người dùng hoặc thiết bị. Việc tách CA gốc khỏi hoạt động cấp phát thường ngày giúp bảo vệ khóa gốc.
- **End-entity certificate:** chứng chỉ cuối cùng được cấp cho máy chủ, người dùng, thiết bị hoặc dịch vụ. Nó thường không có quyền phát hành chứng chỉ khác.
- **Registration Authority (RA):** thành phần tiếp nhận, kiểm tra hoặc xác minh yêu cầu cấp chứng chỉ theo chính sách của PKI. RA có thể là một vai trò riêng hoặc được tích hợp với CA.
- **Kho chứng chỉ và kho tin cậy:** nơi lưu chứng chỉ, khóa hoặc danh sách CA được chấp nhận. Kho tin cậy phải được quản lý cẩn thận vì nó xác định CA nào có thể tạo ra danh tính được hệ thống chấp nhận.
- **Dịch vụ trạng thái chứng chỉ:** cơ chế cung cấp thông tin về chứng chỉ còn hiệu lực hay đã bị thu hồi, ví dụ CRL hoặc OCSP.

Một chuỗi chứng chỉ phổ biến:

~~~text
Kho tin cậy của bên xác thực
          |
          v
       Root CA
          |
          | ký
          v
    Intermediate CA
          |
          | ký
          v
   Chứng chỉ máy chủ
   (tên DNS + khóa công khai)
          |
          v
  Máy chủ chứng minh quyền
  kiểm soát khóa riêng tương ứng
~~~

Bên xác thực thường đã có root CA làm trust anchor. Máy chủ gửi chứng chỉ của mình và các chứng chỉ trung gian cần thiết để bên nhận xây dựng đường dẫn tin cậy. Chứng chỉ gốc thường không cần được gửi vì bên nhận đã có nó trong kho tin cậy.

Chữ ký của mỗi CA trung gian được kiểm tra bằng khóa công khai của CA cấp trên. Quá trình tiếp tục cho đến khi đường dẫn kết thúc ở một trust anchor được bên xác thực chấp nhận.

### Trust anchor là điểm bắt đầu của niềm tin

Một chứng chỉ tự ký không tự nhiên trở nên đáng tin chỉ vì chữ ký của nó kiểm tra được bằng khóa công khai nằm trong chính chứng chỉ đó. Bên xác thực cần có một lý do độc lập để tin khóa công khai này, chẳng hạn được cài đặt qua quy trình quản trị nội bộ hoặc được xác nhận qua một kênh tin cậy.

Trong PKI công khai, trust anchor thường đến từ kho CA tin cậy do hệ điều hành hoặc phần mềm quản lý. Trong PKI riêng, tổ chức có thể tự vận hành CA và phân phối root certificate tới các thiết bị được quản lý. Việc cài đặt root certificate là một quyết định bảo mật quan trọng: nếu tin một CA không phù hợp, hệ thống có thể chấp nhận chứng chỉ giả mạo do CA đó phát hành.

## 5. Quy trình xác thực bằng chứng chỉ

Một quy trình xác thực hoàn chỉnh thường có hai phần riêng: kiểm tra chứng chỉ để xác định khóa công khai có được liên kết đáng tin cậy với danh tính hay không, và kiểm tra bằng chứng để xác định phía kết nối có thực sự kiểm soát khóa riêng tương ứng hay không.

### Bước 1: Nhận chứng chỉ và chuỗi chứng chỉ

Bên kết nối gửi chứng chỉ của mình, đôi khi kèm các chứng chỉ CA trung gian. Chứng chỉ có thể được truyền ở định dạng nhị phân hoặc biểu diễn văn bản như PEM. Định dạng chỉ ảnh hưởng cách biểu diễn dữ liệu, không thay đổi quy tắc tin cậy.

### Bước 2: Xây dựng và xác minh đường dẫn tin cậy

Bên xác thực tìm chuỗi từ chứng chỉ cuối đến một CA gốc được tin cậy. Nó kiểm tra chữ ký của từng chứng chỉ trong chuỗi và các ràng buộc của CA trung gian.

### Bước 3: Kiểm tra danh tính và mục đích sử dụng

Bên xác thực kiểm tra danh tính trong chứng chỉ có khớp với đối tượng dự kiến hay không. Với máy chủ HTTPS, tên máy chủ cần khớp với một tên phù hợp trong SAN. Đồng thời phải kiểm tra Key Usage, Extended Key Usage và các ràng buộc khác để chắc chắn chứng chỉ được dùng đúng mục đích.

### Bước 4: Kiểm tra thời hạn và trạng thái

Bên xác thực kiểm tra thời điểm hiện tại nằm trong khoảng hiệu lực của chứng chỉ, đánh giá thông tin thu hồi theo chính sách và từ chối chứng chỉ không đáp ứng yêu cầu.

### Bước 5: Xác minh quyền kiểm soát khóa riêng

Bên kết nối thực hiện thao tác ký hoặc bước bắt tay mật mã bằng khóa riêng tương ứng. Bên xác thực kiểm tra bằng khóa công khai trong chứng chỉ. Bằng chứng phải gắn với phiên hiện tại để ngăn việc phát lại.

### Bước 6: Áp dụng chính sách truy cập

Sau khi xác thực thành công, hệ thống ánh xạ danh tính đã xác minh vào tài khoản, vai trò, thiết bị hoặc chính sách truy cập. Việc xác thực không tự cấp mọi quyền cho chủ thể.

## 6. Kiểm tra một chứng chỉ có đáng tin hay không

Không nên chỉ kiểm tra xem chữ ký CA có hợp lệ rồi chấp nhận chứng chỉ. Một chứng chỉ chỉ được chấp nhận khi đáp ứng toàn bộ các điều kiện phù hợp với ngữ cảnh xác thực.

| Kiểm tra | Câu hỏi cần trả lời | Rủi ro nếu bỏ qua |
|---|---|---|
| Đường dẫn chứng chỉ | Chuỗi chữ ký có kết thúc ở trust anchor được chấp nhận không? | Chấp nhận CA không đáng tin hoặc chuỗi không hợp lệ |
| Chữ ký từng chứng chỉ | Nội dung chứng chỉ có bị sửa sau khi CA ký không? | Chấp nhận dữ liệu chứng chỉ bị thay đổi |
| Thời hạn | Chứng chỉ đã bắt đầu có hiệu lực và chưa hết hạn chưa? | Chấp nhận chứng chỉ ngoài thời gian được cấp |
| Danh tính | SAN hoặc định danh phù hợp có khớp đối tượng cần xác thực không? | Chấp nhận chứng chỉ của máy chủ hoặc người dùng khác |
| Key Usage | Khóa được phép dùng cho thao tác đang thực hiện không? | Dùng khóa sai mục đích |
| Extended Key Usage | Chứng chỉ có mục đích phù hợp, ví dụ xác thực máy chủ hoặc máy khách, không? | Dùng chứng chỉ cho vai trò không được cấp |
| Basic Constraints | CA trung gian có quyền phát hành chứng chỉ không? | Chấp nhận đường dẫn CA sai quy tắc |
| Thu hồi | Chứng chỉ có bị thu hồi theo thông tin và chính sách hiện tại không? | Tiếp tục tin một chứng chỉ đã bị vô hiệu hóa |
| Thuật toán và kích thước khóa | Các thuật toán có đáp ứng chính sách bảo mật không? | Chấp nhận thuật toán yếu hoặc đã lỗi thời |
| Bằng chứng sở hữu khóa | Phía kết nối có chứng minh được quyền kiểm soát khóa riêng không? | Kẻ khác có thể phát lại chứng chỉ công khai mà không sở hữu khóa |

### Danh tính máy chủ và SAN

Với chứng chỉ máy chủ, bên xác thực phải so sánh tên mà người dùng hoặc ứng dụng định kết nối với danh tính được chứng chỉ cho phép. Trong X.509 hiện đại, Subject Alternative Name (SAN) là nơi chứa tên DNS hoặc địa chỉ IP cần kiểm tra. Không nên bỏ qua bước kiểm tra tên hoặc chỉ dựa vào việc chứng chỉ được một CA tin cậy ký.

Ví dụ, chứng chỉ hợp lệ cho `api.example.com` không tự động hợp lệ cho `login.example.com`. Cả hai tên có thể thuộc cùng một tổ chức, nhưng nếu chứng chỉ không bao gồm tên đích theo quy tắc khớp tên, bên xác thực phải từ chối.

### Thời hạn và đồng hồ hệ thống

Chứng chỉ có trường `Not Before` và `Not After`. Đồng hồ của thiết bị sai có thể làm chứng chỉ hợp lệ bị coi là chưa có hiệu lực hoặc đã hết hạn. Hệ thống cần đồng bộ thời gian đáng tin cậy và có quy trình xử lý khi đồng hồ sai.

### Thu hồi: CRL và OCSP

Chứng chỉ có thể cần bị thu hồi trước ngày hết hạn, chẳng hạn khi khóa riêng bị lộ, thiết bị bị mất, nhân viên rời tổ chức hoặc chứng chỉ được cấp nhầm.

- **CRL (Certificate Revocation List):** danh sách chứng chỉ đã bị thu hồi do CA công bố. Bên xác thực tải hoặc nhận danh sách rồi kiểm tra số serial của chứng chỉ.
- **OCSP (Online Certificate Status Protocol):** cơ chế hỏi dịch vụ trạng thái về một chứng chỉ cụ thể.

Việc không truy cập được dịch vụ trạng thái đặt ra quyết định chính sách. Nếu hệ thống luôn chấp nhận khi không kiểm tra được trạng thái (soft fail), một chứng chỉ đã bị thu hồi có thể vẫn được chấp nhận trong lúc dịch vụ gặp sự cố. Nếu luôn từ chối (hard fail), một sự cố dịch vụ trạng thái có thể làm gián đoạn kết nối hợp lệ. Chính sách phải cân bằng mức độ rủi ro, tính sẵn sàng và khả năng hoạt động khi ngoại tuyến; không nên âm thầm bỏ qua kiểm tra.

## 7. Chứng chỉ được sử dụng trong TLS như thế nào?

TLS bảo vệ kết nối mạng bằng cách xác thực một hoặc hai phía, thiết lập bí mật phiên và bảo vệ tính bí mật cùng tính toàn vẹn của dữ liệu. Trong xác thực máy chủ thông thường, máy chủ gửi chứng chỉ để máy khách kiểm tra danh tính. Sau đó, máy chủ chứng minh quyền kiểm soát khóa riêng trong quá trình bắt tay.

Luồng khái quát:

~~~text
Máy khách                              Máy chủ
    |                                    |
    | -------- ClientHello ------------> |
    |                                    |
    | <------- ServerHello ------------- |
    | <------- Certificate chain ------- |
    | <------- CertificateVerify ------- |
    | <------- Finished ---------------- |
    |                                    |
    | Kiểm tra chuỗi, tên máy chủ,       |
    | thời hạn, mục đích và chính sách   |
    |                                    |
    | -------- Finished ---------------> |
    |                                    |
    | ===== Kết nối TLS được thiết lập == |
~~~

Trong TLS 1.3, thông điệp CertificateVerify chứng minh máy chủ sở hữu khóa riêng tương ứng bằng cách ký dữ liệu bắt tay. Việc xác minh chứng chỉ và chữ ký bắt tay là hai phép kiểm tra khác nhau nhưng phối hợp với nhau:

- Chứng chỉ giúp liên kết khóa công khai với danh tính được tin cậy.
- CertificateVerify chứng minh phía máy chủ kiểm soát khóa riêng tương ứng trong phiên hiện tại.
- Các bước bắt tay còn lại thiết lập khóa phiên và xác nhận tính toàn vẹn của quá trình thương lượng.

Chứng chỉ không trực tiếp mã hóa toàn bộ dữ liệu ứng dụng. Sau khi bắt tay, TLS dùng khóa phiên để bảo vệ dữ liệu truyền đi. Việc tách xác thực danh tính khỏi thiết lập khóa phiên giúp hệ thống vừa xác minh đối tượng giao tiếp vừa tạo kênh truyền an toàn.

### Mutual TLS (mTLS)

Trong TLS thông thường, máy khách xác thực máy chủ. Trong mutual TLS, máy chủ cũng yêu cầu máy khách trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng. Nhờ vậy, cả hai phía đều xác thực lẫn nhau.

mTLS thường được sử dụng trong:

- Giao tiếp giữa các dịch vụ nội bộ.
- Thiết bị IoT kết nối đến nền tảng quản lý.
- Kết nối giữa đối tác và hệ thống doanh nghiệp.
- API chỉ dành cho các máy khách hoặc workload đã được cấp chứng chỉ.

Ví dụ, dịch vụ thanh toán chỉ chấp nhận kết nối từ dịch vụ đặt hàng có chứng chỉ được CA nội bộ phát hành. Sau khi xác thực chứng chỉ và danh tính dịch vụ, hệ thống vẫn cần kiểm tra dịch vụ đó có được phép gọi API thanh toán cụ thể hay không.

## 8. Xác thực bằng chứng chỉ khác mã hóa và phân quyền

Ba khái niệm này thường xuất hiện cùng nhau nhưng giải quyết các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Cơ chế ví dụ |
|---|---|---|
| Xác thực (Authentication) | Bạn là ai hoặc đang đại diện cho hệ thống nào? | Chứng chỉ và bằng chứng sở hữu khóa riêng |
| Mã hóa (Encryption) | Làm sao để người ngoài không đọc được dữ liệu? | Khóa phiên và thuật toán mã hóa đối xứng trong TLS |
| Phân quyền (Authorization) | Danh tính này được phép làm gì? | Vai trò, chính sách truy cập, ACL hoặc quyền theo tài nguyên |

Một kết nối có thể được mã hóa nhưng xác thực sai danh tính, ví dụ ứng dụng chấp nhận chứng chỉ của máy chủ giả mạo. Một chứng chỉ có thể xác thực đúng danh tính nhưng danh tính đó không có quyền truy cập tài nguyên được yêu cầu. Hệ thống an toàn cần thực hiện cả ba phần đúng cách.

## 9. Các loại chứng chỉ và mục đích sử dụng

Chứng chỉ số không chỉ dùng cho website. Một số nhóm thường gặp:

| Loại chứng chỉ | Mục đích điển hình | Điều cần kiểm tra |
|---|---|---|
| TLS server certificate | Xác thực máy chủ hoặc tên dịch vụ | SAN, server authentication EKU, chuỗi CA |
| TLS client certificate | Xác thực máy khách hoặc workload | client authentication EKU, danh tính được ánh xạ |
| User certificate | Xác thực người dùng hoặc ký dữ liệu | Quy trình xác minh danh tính, chính sách cấp phát |
| Device certificate | Nhận diện thiết bị trong mạng hoặc hệ thống quản lý | Danh tính thiết bị, trạng thái vòng đời và thu hồi |
| Code-signing certificate | Xác minh nhà phát hành và tính toàn vẹn phần mềm | Code-signing EKU, trạng thái chứng chỉ, chính sách phát hành |
| Email certificate | Ký hoặc mã hóa email theo cơ chế phù hợp | Danh tính email, mục đích sử dụng và quản lý khóa |

Không nên suy ra mục đích chỉ từ tên chủ thể hoặc CA phát hành. Key Usage và Extended Key Usage cùng chính sách của hệ thống xác định chứng chỉ có thể được sử dụng cho mục đích nào.

## 10. Quản lý vòng đời chứng chỉ

Chứng chỉ chỉ hữu ích nếu được quản lý từ lúc tạo đến lúc thu hồi. Một quy trình quản lý thường gồm:

1. **Xác định danh tính và mục đích:** máy chủ, người dùng hay thiết bị cần được xác thực? Chứng chỉ sẽ được dùng cho TLS server, TLS client hay mục đích khác?
2. **Tạo cặp khóa:** tạo khóa theo thuật toán và kích thước được chính sách cho phép. Khóa riêng nên được tạo và giữ trong môi trường kiểm soát phù hợp.
3. **Gửi yêu cầu cấp chứng chỉ:** chủ thể gửi yêu cầu ký chứng chỉ (CSR) chứa khóa công khai và thông tin cần thiết. CSR được ký bằng khóa riêng tương ứng để chứng minh quyền kiểm soát khóa tại thời điểm yêu cầu.
4. **Xác minh danh tính:** CA hoặc RA kiểm tra quyền sở hữu tên miền, danh tính người dùng, quyền quản lý thiết bị hoặc thông tin theo chính sách cấp phát.
5. **Phát hành và phân phối:** CA ký chứng chỉ. Chứng chỉ và chuỗi trung gian được phân phối tới thành phần cần sử dụng; khóa riêng không được gửi kèm chứng chỉ.
6. **Lưu trữ và sử dụng:** giới hạn quyền truy cập khóa riêng, ghi nhận nơi sử dụng và giám sát dấu hiệu lộ khóa.
7. **Gia hạn hoặc thay khóa:** gia hạn trước khi hết hạn, đánh giá lại danh tính và thay khóa theo chính sách. Không nên mặc định tái sử dụng khóa riêng vô thời hạn.
8. **Thu hồi và loại bỏ:** thu hồi khi chứng chỉ không còn đáng tin, cập nhật trạng thái đến các bên xác thực và xóa khóa khi không còn cần thiết theo quy trình an toàn.

### Bảo vệ khóa riêng

Khóa riêng là tài sản nhạy cảm nhất trong quy trình. Nếu khóa riêng bị sao chép, kẻ tấn công có thể giả mạo chủ thể cho đến khi sự cố được phát hiện và chứng chỉ bị thu hồi hoặc các biện pháp khắc phục khác được triển khai.

Biện pháp bảo vệ có thể gồm:

- Giới hạn người và dịch vụ có quyền sử dụng khóa.
- Mã hóa kho khóa và bảo vệ khóa bằng cơ chế quản lý bí mật phù hợp.
- Dùng Hardware Security Module (HSM), Trusted Platform Module (TPM) hoặc phần cứng bảo vệ khóa khi mức rủi ro yêu cầu.
- Ghi log thao tác sử dụng khóa và cảnh báo hành vi bất thường.
- Có quy trình xoay vòng khóa, thu hồi chứng chỉ và xử lý sự cố lộ khóa.

Không gửi khóa riêng qua email, kho mã nguồn, hệ thống ticket hoặc kênh trao đổi thông thường. Chứng chỉ công khai có thể được chia sẻ rộng rãi; khóa riêng không được đối xử như một tệp cấu hình thông thường.

## 11. Lỗi triển khai và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra chứng chỉ được ký bởi một CA bất kỳ | Kẻ tấn công có thể dùng chứng chỉ hợp lệ cho một danh tính khác | Xây dựng đường dẫn tới trust anchor được cấu hình và kiểm tra danh tính đích |
| Bỏ qua kiểm tra tên máy chủ | Chấp nhận chứng chỉ của máy chủ khác | Kiểm tra SAN khớp chính xác với tên đích theo quy tắc phù hợp |
| Chấp nhận mọi chứng chỉ hoặc tắt xác minh TLS | Mất xác thực, dễ bị giả mạo trung gian | Bật xác minh chuỗi, tên và chính sách trong môi trường thực |
| Bỏ qua thời hạn | Chấp nhận chứng chỉ hết hạn hoặc chưa có hiệu lực | Kiểm tra thời gian và đồng bộ đồng hồ hệ thống |
| Không kiểm tra Key Usage/EKU | Chứng chỉ bị dùng sai mục đích | Xác minh mục đích sử dụng trước khi chấp nhận |
| Bỏ qua trạng thái thu hồi | Tiếp tục tin chứng chỉ có thể đã bị lộ khóa | Có chính sách CRL/OCSP, cache và xử lý khi dịch vụ trạng thái không sẵn sàng |
| Lưu khóa riêng ở nơi nhiều người truy cập | Tăng nguy cơ giả mạo danh tính | Phân quyền tối thiểu và dùng kho khóa bảo vệ |
| Dùng một chứng chỉ cho quá nhiều hệ thống | Sự cố một khóa ảnh hưởng nhiều dịch vụ | Phân tách danh tính và khóa theo hệ thống hoặc workload |
| Không theo dõi ngày hết hạn | Dịch vụ gián đoạn khi chứng chỉ hết hạn | Theo dõi tồn kho, cảnh báo và gia hạn chủ động |
| Tin rằng xác thực đồng nghĩa phân quyền | Danh tính hợp lệ có thể có quyền quá rộng | Ánh xạ danh tính sang chính sách truy cập riêng |

Một cấu hình thử nghiệm có thể bỏ qua một số kiểm tra để phục vụ việc phát triển cục bộ, nhưng không nên đưa cách cấu hình đó vào môi trường thật. Các tùy chọn như trust-all, bỏ qua xác minh hostname hoặc chấp nhận chứng chỉ tự ký mà không có kênh xác minh độc lập đều làm suy yếu mục tiêu xác thực.

## 12. Tình huống thực tế: xác thực hai dịch vụ nội bộ

Giả sử hệ thống có hai thành phần: `order-service` và `inventory-service`. Chúng cần trao đổi dữ liệu tồn kho. Tổ chức vận hành một CA nội bộ để cấp chứng chỉ cho workload.

Quy trình có thể diễn ra như sau:

1. `inventory-service` có chứng chỉ chứa danh tính dịch vụ và khóa công khai.
2. `order-service` được cấu hình tin cậy CA nội bộ và yêu cầu xác thực máy chủ khi kết nối.
3. `inventory-service` gửi chứng chỉ cùng chuỗi trung gian trong TLS handshake.
4. `order-service` kiểm tra chữ ký chuỗi, thời hạn, mục đích sử dụng và danh tính dịch vụ.
5. `inventory-service` chứng minh quyền kiểm soát khóa riêng trong phiên bắt tay.
6. Nếu dùng mTLS, `order-service` cũng gửi chứng chỉ của nó để `inventory-service` xác thực ngược lại.
7. Sau khi kết nối được xác thực, từng dịch vụ áp dụng chính sách phân quyền cho API và dữ liệu.

Nếu khóa riêng của `order-service` bị lộ, nhóm vận hành cần xác định phạm vi ảnh hưởng, thu hồi chứng chỉ, phát hành chứng chỉ và khóa mới, cập nhật trạng thái tin cậy và điều tra các kết nối đáng ngờ. Chỉ xóa tệp chứng chỉ khỏi một máy không đủ nếu chứng chỉ cũ vẫn còn được bên khác chấp nhận.

## 13. Checklist khi đánh giá một hệ thống xác thực bằng chứng chỉ

- [ ] Danh tính được chứng chỉ đại diện đã được xác định rõ.
- [ ] Có quy trình xác minh danh tính trước khi CA cấp chứng chỉ.
- [ ] Khóa riêng được tạo, lưu trữ và sử dụng trong môi trường có kiểm soát.
- [ ] Bên xác thực chỉ tin các CA được cấu hình có chủ đích.
- [ ] Chuỗi chứng chỉ và chữ ký của từng issuer được kiểm tra.
- [ ] Danh tính trong SAN hoặc trường định danh phù hợp với đối tượng cần xác thực.
- [ ] Thời hạn, Key Usage, Extended Key Usage và ràng buộc CA được kiểm tra.
- [ ] Có chính sách xử lý chứng chỉ bị thu hồi và dịch vụ trạng thái không sẵn sàng.
- [ ] Giao thức xác thực chứng minh quyền kiểm soát khóa riêng trong phiên hiện tại.
- [ ] Danh tính đã xác thực được ánh xạ sang quyền truy cập tối thiểu cần thiết.
- [ ] Có theo dõi ngày hết hạn, gia hạn, xoay vòng và thu hồi chứng chỉ.
- [ ] Có quy trình phản ứng khi khóa riêng bị lộ hoặc chứng chỉ được cấp sai.

Chứng chỉ số giải quyết bài toán xác thực bằng cách gắn khóa công khai với một danh tính theo chính sách của CA, rồi cho phép bên nhận kiểm tra chuỗi tin cậy và bằng chứng sở hữu khóa riêng. Khi kiểm tra danh tính, mục đích sử dụng, thời hạn, trạng thái thu hồi và quyền truy cập được thực hiện đúng, chứng chỉ trở thành nền tảng đáng tin cậy cho xác thực máy chủ, người dùng, thiết bị và dịch vụ.
