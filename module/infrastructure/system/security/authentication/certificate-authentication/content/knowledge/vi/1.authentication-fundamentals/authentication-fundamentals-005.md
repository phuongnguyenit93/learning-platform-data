# So sánh chứng chỉ với mật khẩu, khóa công khai thuần và token

## Mục tiêu

Khi thiết kế xác thực, có nhiều loại thông tin xác thực cùng xuất hiện trong một hệ thống: mật khẩu người dùng, chứng chỉ số, khóa công khai và token truy cập. Chúng đều có thể tham gia vào một quy trình xác thực, nhưng chúng đại diện cho những điều khác nhau và có cách chứng minh quyền kiểm soát khác nhau.

Chẳng hạn, chứng chỉ X.509 có thể liên kết một khóa công khai với danh tính máy chủ hoặc thiết bị thông qua chữ ký của tổ chức phát hành. Mật khẩu dựa trên một bí mật mà người dùng biết. Khóa công khai thuần có thể xác minh chữ ký nhưng tự nó không nói khóa đó thuộc về ai. Token thường mang thông tin về một phiên hoặc quyền truy cập đã được cấp. Nếu xem các loại này là có thể thay thế trực tiếp cho nhau, hệ thống dễ xác thực sai danh tính, cấp quyền quá rộng hoặc chấp nhận thông tin xác thực đã bị đánh cắp.

Bài học này thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày các nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hay một nền tảng triển khai cụ thể. Sau bài học, bạn có thể:

- Giải thích chứng chỉ số liên kết danh tính với khóa công khai như thế nào.
- Phân biệt chứng chỉ, mật khẩu, khóa công khai thuần và token.
- Nhận biết điều kiện cần để chứng minh bên đang kết nối sở hữu khóa riêng tương ứng.
- Phân biệt xác thực danh tính với cấp quyền truy cập.
- Chọn loại thông tin xác thực phù hợp với người dùng, máy chủ, thiết bị hoặc dịch vụ.
- Đánh giá vòng đời, khả năng thu hồi, nguy cơ đánh cắp và giới hạn của từng loại.

## 1. Bốn loại thông tin xác thực giải quyết những bài toán khác nhau

Trước khi so sánh, cần xác định mỗi loại đại diện cho điều gì.

**Mật khẩu** là một bí mật mà người dùng biết. Trong quá trình đăng nhập, người dùng cung cấp mật khẩu để hệ thống kiểm tra thông tin xác thực có khớp với thông tin xác minh đã lưu hay không. Mật khẩu không tự mang theo bằng chứng được một bên thứ ba tin cậy xác nhận danh tính của người dùng.

**Chứng chỉ số** là một cấu trúc dữ liệu được ký số, thường theo định dạng X.509. Chứng chỉ chứa khóa công khai và các thông tin ràng buộc khóa đó với một danh tính hoặc phạm vi sử dụng. Chữ ký của tổ chức phát hành chứng chỉ (CA) cho phép bên kiểm tra xác minh nội dung chứng chỉ dựa trên một chuỗi tin cậy. Chứng chỉ là dữ liệu công khai; bí mật cần bảo vệ là khóa riêng tương ứng.

**Khóa công khai thuần** là phần công khai của một cặp khóa mật mã. Nó có thể xác minh chữ ký được tạo bằng khóa riêng tương ứng, nhưng bản thân khóa không chứa một ràng buộc danh tính được CA chứng thực. Bên xác thực phải biết khóa nào được tin cậy thông qua một cơ chế khác, chẳng hạn cấu hình trước, trao đổi ngoài băng hoặc ghim dấu vân tay khóa.

**Token** là một giá trị đại diện cho một phiên, một chủ thể hoặc một tập quyền được cấp. Token có thể là chuỗi ngẫu nhiên không có cấu trúc dễ đọc, hoặc một thông điệp có các claim được ký hay bảo vệ bằng mã xác thực thông điệp (MAC). Nhiều access token hoạt động theo mô hình bearer: bên nào sở hữu token hợp lệ đều có thể sử dụng nó theo phạm vi được cấp.

Các khái niệm này có thể cùng xuất hiện trong một hệ thống. Một người dùng có thể đăng nhập bằng mật khẩu và MFA, sau đó nhận access token. Một dịch vụ có thể xác thực máy chủ đối tác bằng chứng chỉ trong TLS rồi sử dụng token để gọi một API cụ thể. Chúng không nhất thiết là các lựa chọn loại trừ lẫn nhau.

## 2. Chứng chỉ số bổ sung điều gì cho khóa công khai?

Một cặp khóa bất đối xứng gồm khóa riêng và khóa công khai. Khóa riêng được giữ bí mật; khóa công khai có thể được chia sẻ. Một bên giữ khóa riêng có thể ký dữ liệu, còn bên khác dùng khóa công khai tương ứng để xác minh chữ ký.

Tuy nhiên, chữ ký hợp lệ chỉ cho biết dữ liệu được ký bằng khóa riêng tương ứng với khóa công khai đang kiểm tra. Nó không tự trả lời câu hỏi: khóa công khai này thuộc về máy chủ nào, tổ chức nào hay thiết bị nào?

Chứng chỉ số giải quyết phần liên kết danh tính bằng cách đưa khóa công khai cùng các thông tin nhận dạng và chính sách sử dụng vào một cấu trúc được CA ký. Với chứng chỉ X.509, các trường và phần mở rộng thường quan trọng gồm:

- **Subject:** chủ thể được mô tả trong chứng chỉ. Cách biểu diễn có thể khác nhau theo loại chứng chỉ và chính sách phát hành.
- **Subject Alternative Name (SAN):** các định danh thay thế, thường được dùng để xác định tên DNS, địa chỉ IP, địa chỉ email hoặc định danh URI tùy mục đích.
- **Subject Public Key Info:** thuật toán và khóa công khai được chứng chỉ chứa.
- **Issuer:** tổ chức hoặc CA phát hành chứng chỉ.
- **Validity:** thời điểm bắt đầu và kết thúc hiệu lực.
- **Key Usage và Extended Key Usage (EKU):** giới hạn mục đích sử dụng khóa, chẳng hạn xác thực máy chủ TLS hoặc xác thực máy khách TLS.
- **Basic Constraints:** cho biết chứng chỉ có đại diện cho CA hay không và các giới hạn liên quan.
- **Chữ ký của issuer:** bảo vệ tính toàn vẹn của các trường được ký và cho phép kiểm tra chứng chỉ theo khóa công khai của issuer.

Một chứng chỉ hợp lệ về mặt chữ ký chưa chắc được chấp nhận cho mọi mục đích. Bên xác thực còn phải kiểm tra danh tính mong đợi, thời hạn, mục đích sử dụng, chính sách tin cậy và trạng thái thu hồi theo yêu cầu của hệ thống.

### Chuỗi tin cậy

Trong PKI, bên kiểm tra thường có sẵn một hoặc nhiều trust anchor, thường là chứng chỉ gốc được tin cậy. Chứng chỉ của máy chủ hoặc thiết bị có thể được CA trung gian ký; chứng chỉ trung gian lại được CA cấp cao hơn ký. Bên kiểm tra xác minh chuỗi chữ ký đến một trust anchor mà chính sách của mình chấp nhận.

~~~mermaid
flowchart TD
    Root["Trust anchor / CA gốc được tin cậy"]
    Intermediate["Chứng chỉ CA trung gian"]
    Leaf["Chứng chỉ máy chủ hoặc thiết bị"]
    Client["Bên xác thực"]

    Root -->|"ký chứng chỉ"| Intermediate
    Intermediate -->|"ký chứng chỉ"| Leaf
    Client -->|"xây dựng và xác minh chuỗi"| Leaf
    Client -->|"đối chiếu trust anchor"| Root
~~~

Sơ đồ minh họa một chuỗi đơn giản. Thực tế có thể có nhiều CA trung gian, nhiều đường dẫn chứng chỉ hoặc chính sách tin cậy riêng. Bên xác thực phải kiểm tra chuỗi phù hợp với trust store và chính sách của mình; chỉ nhìn thấy một chứng chỉ được CA nào đó ký chưa đủ để kết luận chứng chỉ được tin cậy.

### Chứng chỉ không phải khóa riêng

Chứng chỉ thường được gửi cho bên khác và có thể được công bố. Không cần giữ bí mật chứng chỉ để bảo vệ danh tính. Điều phải bảo vệ là khóa riêng tương ứng.

Nếu một kẻ tấn công chỉ sao chép được chứng chỉ công khai, họ chưa thể chứng minh quyền kiểm soát khóa riêng. Nếu họ lấy được khóa riêng, họ có thể giả mạo bằng chứng sở hữu khóa trong những giao thức chấp nhận chứng chỉ đó cho đến khi khóa bị thu hồi, hết hiệu lực hoặc bị loại khỏi chính sách tin cậy.

Vì vậy, xác thực bằng chứng chỉ có hai phần riêng biệt:

1. Xác minh chứng chỉ và mối liên kết giữa khóa công khai với danh tính được chấp nhận.
2. Xác minh bên đang kết nối thực sự kiểm soát khóa riêng tương ứng.

Bỏ qua một trong hai phần sẽ tạo ra lỗ hổng trong kết luận xác thực.

## 3. So sánh chứng chỉ, mật khẩu, khóa công khai thuần và token

| Tiêu chí | Mật khẩu | Chứng chỉ số | Khóa công khai thuần | Token |
|---|---|---|---|---|
| Đại diện cho | Bí mật người dùng biết | Khóa công khai được ràng buộc với danh tính/phạm vi bởi CA | Một khóa công khai | Phiên, chủ thể hoặc quyền được cấp |
| Bằng chứng thường dùng | Người dùng cung cấp bí mật đúng | Chữ ký thử thách bằng khóa riêng, kèm xác minh chứng chỉ | Chữ ký thử thách bằng khóa riêng, kèm tra cứu khóa tin cậy | Trình token hợp lệ; token có thể được ký, MAC hoặc là giá trị ngẫu nhiên |
| Ràng buộc danh tính | Dựa vào tài khoản và quy trình quản lý mật khẩu | Có thể được CA xác nhận theo chính sách cấp phát | Không có sẵn; phải cấu hình hoặc xác minh riêng | Phụ thuộc issuer và các claim hoặc bản ghi phía máy chủ |
| Hệ thống tin cậy | Cơ sở dữ liệu tài khoản và quy trình xác minh | PKI, trust anchor, chuỗi chứng chỉ và chính sách | Danh sách khóa tin cậy, fingerprint hoặc kênh phân phối khóa | Issuer, khóa ký/MAC hoặc kho token phía máy chủ |
| Nguy cơ nổi bật | Phishing, tái sử dụng, đoán mật khẩu, rò rỉ verifier | Mất hoặc lộ khóa riêng, cấp sai danh tính, xác minh chuỗi sai | Gắn nhầm khóa với danh tính, phân phối khóa không an toàn | Đánh cắp và phát lại bearer token, token có phạm vi quá rộng |
| Vòng đời | Tạo, đặt lại, đổi, khóa tài khoản | Đăng ký, cấp, gia hạn, thu hồi, thay khóa | Sinh, phân phối, ghim, xoay vòng và loại bỏ khóa | Phát hành, gia hạn, hết hạn, thu hồi hoặc vô hiệu hóa theo cơ chế |
| Phù hợp với | Đăng nhập tương tác khi được bảo vệ tốt | Máy chủ, thiết bị, người dùng hoặc workload cần danh tính dựa trên PKI | Quan hệ tin cậy hẹp, khóa được phân phối ngoài băng hoặc ghim trước | Ủy quyền truy cập, phiên làm việc và truyền quyền giữa các dịch vụ |

Bảng này mô tả các mô hình phổ biến. Một hệ thống có thể bổ sung challenge-response, phần cứng bảo mật, MFA, ràng buộc token với thiết bị hoặc cơ chế quản lý khóa để giảm rủi ro.

## 4. So sánh chứng chỉ với mật khẩu

### Cách chứng minh khác nhau

Với mật khẩu, người dùng thường nhập bí mật vào một giao diện đăng nhập. Máy chủ kiểm tra mật khẩu dựa trên một password verifier được lưu, thường là kết quả của hàm băm chuyên dụng cho mật khẩu với salt riêng và tham số chi phí phù hợp. Mật khẩu gốc không nên được lưu ở dạng rõ.

Với chứng chỉ, bên kết nối trình chứng chỉ công khai và chứng minh quyền kiểm soát khóa riêng bằng một thao tác mật mã theo giao thức. Trong TLS, phần chứng minh này được gắn với phiên bắt tay để bên kia có thể xác minh bằng chứng thuộc về phiên hiện tại, giảm nguy cơ lấy một chữ ký cũ phát lại trong phiên khác.

Chứng chỉ công khai không phải thứ người dùng nhập như mật khẩu. Việc xác thực dựa trên khóa riêng được giữ trong thiết bị, kho khóa hoặc phần cứng bảo mật.

### Điểm mạnh và giới hạn

**Mật khẩu** dễ triển khai cho người dùng phổ thông và có thể thay đổi khi nghi ngờ bị lộ. Tuy nhiên, người dùng có thể bị lừa nhập mật khẩu vào trang giả mạo, dùng lại mật khẩu trên nhiều dịch vụ hoặc chọn mật khẩu yếu. Nếu máy chủ lưu verifier không an toàn, kẻ tấn công có thể thử bẻ khóa ngoại tuyến sau khi đánh cắp cơ sở dữ liệu.

**Chứng chỉ** có thể hỗ trợ xác thực máy tự động và giảm việc gửi bí mật dùng chung trong mỗi lần đăng nhập. Khóa riêng có thể được lưu trong phần cứng hoặc vùng bảo vệ để khó trích xuất. Tuy nhiên, chứng chỉ không tự bảo đảm người dùng là người thật, không tự chống việc thiết bị bị chiếm quyền và không loại bỏ nhu cầu quản lý danh tính, cấp phát, gia hạn, thu hồi và bảo vệ khóa riêng.

Chứng chỉ cũng không mặc nhiên chống phishing trong mọi quy trình. Xác thực chứng chỉ máy chủ trong TLS giúp client xác minh đúng máy chủ theo tên và chuỗi tin cậy, nhưng một quy trình cấp chứng chỉ client yếu hoặc một thiết bị bị kiểm soát vẫn có thể dẫn đến xác thực sai.

### Khi nào dùng từng loại?

Mật khẩu phù hợp khi người dùng cần đăng nhập tương tác và hệ thống có thể áp dụng chính sách mật khẩu, lưu verifier đúng cách, giới hạn thử sai, chống phishing ở tầng giao diện và bổ sung MFA.

Chứng chỉ phù hợp khi cần xác thực máy chủ, thiết bị, người dùng được quản lý hoặc workload trong một môi trường có PKI và khả năng quản lý vòng đời khóa. Xác thực bằng chứng chỉ thường hữu ích cho kết nối máy-máy, nơi việc nhập mật khẩu thủ công không phù hợp.

Hai loại có thể phối hợp. Ví dụ, người dùng đăng nhập bằng mật khẩu cùng yếu tố thứ hai, sau đó hệ thống cấp token cho phiên làm việc; hoặc thiết bị sử dụng chứng chỉ để chứng minh danh tính thiết bị trước khi cho phép người dùng đăng nhập.

## 5. So sánh chứng chỉ với khóa công khai thuần

### Khóa công khai xác minh chữ ký, nhưng không tự xác nhận danh tính

Giả sử một client nhận được khóa công khai K. Client có thể dùng K để xác minh chữ ký. Nếu chữ ký hợp lệ, client biết người tạo chữ ký kiểm soát khóa riêng tương ứng. Nhưng nếu client không có cơ chế liên kết K với một danh tính, nó chưa biết người ký là dịch vụ nào.

Đây là khác biệt chính giữa khóa công khai thuần và chứng chỉ:

- Khóa công khai cung cấp vật liệu mật mã để xác minh.
- Chứng chỉ bổ sung một liên kết danh tính và các thuộc tính được issuer ký xác nhận.
- Cả hai đều cần bên xác thực có một cơ sở để tin khóa công khai.

Một khóa công khai có thể được tin cậy thông qua một kênh phân phối an toàn, cấu hình trước, fingerprint được xác nhận ngoài băng hoặc cơ chế ghim khóa. Ví dụ, một hệ thống nội bộ có thể cài sẵn fingerprint của khóa thiết bị trong quá trình triển khai thiết bị. Trong phạm vi hẹp và có kiểm soát, cách này có thể đơn giản hơn việc vận hành một PKI đầy đủ.

### Đánh đổi giữa PKI và ghim khóa

| Khía cạnh | Chứng chỉ và PKI | Khóa công khai ghim trước |
|---|---|---|
| Gắn danh tính | CA phát hành theo chính sách và kiểm tra danh tính | Hệ thống tự gắn fingerprint/khóa với đối tượng |
| Mở rộng quy mô | Có thể quản lý nhiều danh tính qua CA và quy trình cấp phát | Phải phân phối và cập nhật khóa cho các bên liên quan |
| Tin cậy | Dựa trên trust anchor, chuỗi chứng chỉ và chính sách | Dựa trên độ an toàn của kênh phân phối khóa ban đầu |
| Gia hạn | Có thể cấp chứng chỉ mới và duy trì chuỗi tin cậy | Cần kế hoạch thay khóa và cập nhật mọi nơi đã ghim |
| Thu hồi | Có thể dùng CRL, OCSP, thời hạn ngắn và chính sách CA | Thường cần danh sách khóa bị loại bỏ hoặc cập nhật cấu hình |
| Rủi ro vận hành | Sai cấu hình CA, trust store hoặc kiểm tra chứng chỉ | Mất khả năng kết nối khi xoay khóa không đồng bộ; ghim sai khóa |

Ghim khóa không phải cách bỏ qua xác minh danh tính. Nó chuyển trách nhiệm liên kết danh tính sang một quy trình khác: ai cài khóa, fingerprint được xác nhận thế nào, và cách cập nhật khóa khi thay thiết bị hoặc khi khóa bị lộ.

### Tránh tin khóa chỉ vì nó đến từ kết nối hiện tại

Nếu một client lần đầu nhận khóa công khai qua chính kết nối chưa được xác thực rồi tự động tin khóa đó, kẻ tấn công đứng giữa có thể cung cấp khóa của họ. Sau đó, client sẽ tin nhầm khóa trong các lần kết nối tiếp theo. Cơ chế trust-on-first-use có thể hữu ích trong một số môi trường, nhưng cần cảnh báo khi khóa thay đổi và quy trình xác minh thay đổi ngoài băng. Nó không tương đương với xác thực danh tính được CA kiểm chứng.

## 6. So sánh chứng chỉ với token

Chứng chỉ và token thường được sử dụng trong các giai đoạn khác nhau của một hệ thống.

Chứng chỉ thường giúp trả lời: “Bên đang kết nối có kiểm soát khóa riêng gắn với danh tính được tin cậy này không?”

Token thường giúp trả lời: “Yêu cầu này có mang thông tin xác thực hoặc quyền truy cập được issuer chấp nhận không?”

### Token bearer

Một bearer token hợp lệ thường có thể được sử dụng bởi bất kỳ bên nào sở hữu nó. Nếu token bị sao chép từ log, bộ nhớ, URL, trình duyệt hoặc một máy bị xâm nhập, kẻ tấn công có thể phát lại token trong thời gian token còn hiệu lực và trong phạm vi mà token cho phép.

Vì vậy, bearer token phải được bảo vệ như một bí mật. Không ghi token vào log, URL hoặc thông báo lỗi; truyền qua kênh bảo mật; giới hạn thời hạn, audience và scope; và có cơ chế thu hồi hoặc giảm thiểu tác động khi token bị lộ.

### Token có chữ ký không đồng nghĩa token được mã hóa

Một JWT có chữ ký có thể bảo vệ tính toàn vẹn của header và payload: bên nhận phát hiện được nội dung bị sửa nếu chữ ký không còn hợp lệ. Chữ ký không làm payload trở thành bí mật. Với JWS dạng compact thông thường, header và payload được mã hóa Base64url để biểu diễn; người có token vẫn có thể giải mã phần payload và đọc các claim.

Nếu dữ liệu trong token nhạy cảm, không nên đặt dữ liệu đó vào payload chỉ vì token có chữ ký. Mã hóa là một thuộc tính khác với chữ ký. Hơn nữa, token ký số không tự chứng minh người trình token đang kiểm soát khóa riêng của chủ thể được nêu trong claim; với bearer token, quyền sử dụng chủ yếu đến từ việc sở hữu chuỗi token.

### Ràng buộc token với khóa hoặc chứng chỉ

Có thể giảm nguy cơ phát lại bearer token bằng cách ràng buộc token với một khóa mà client phải chứng minh đang kiểm soát. Một số cơ chế sử dụng chứng chỉ client hoặc bằng chứng sở hữu khóa cho từng yêu cầu. Khi đó, kẻ đánh cắp chỉ có token sẽ khó sử dụng nó nếu không có khóa tương ứng.

Cần phân biệt:

- **Bearer token:** quyền sử dụng dựa trên việc sở hữu token.
- **Proof-of-possession token:** bên gọi phải chứng minh kiểm soát khóa được ràng buộc với token.
- **Token gắn với chứng chỉ:** token được ràng buộc với một chứng chỉ client theo chính sách; bên gọi phải sử dụng khóa riêng tương ứng trong kết nối được xác thực.

Các cơ chế ràng buộc làm tăng độ phức tạp triển khai và vận hành. Chúng cần kiểm tra đúng khóa, đúng audience, đúng yêu cầu và chống phát lại theo đặc tả. Chỉ thêm một trường fingerprint vào token mà không bắt buộc bằng chứng sở hữu khóa thì chưa tạo ra proof-of-possession.

### Xác thực và ủy quyền

Chứng chỉ thường giúp xác thực một danh tính hoặc một thiết bị. Token thường mang quyền truy cập đã được cấp cho một chủ thể và một tài nguyên. Đây là hai mục tiêu liên quan nhưng không giống nhau.

Ví dụ, một dịch vụ có thể:

1. Xác thực một workload đối tác bằng chứng chỉ client trong kết nối TLS hai chiều (mTLS).
2. Ánh xạ danh tính workload đã xác thực vào một chính sách.
3. Cấp hoặc chấp nhận access token có audience và scope giới hạn.
4. Kiểm tra token trên từng yêu cầu API để quyết định quyền truy cập.

Chứng chỉ hợp lệ không có nghĩa chủ thể được phép gọi mọi API. Token hợp lệ cũng không có nghĩa danh tính trong token được chấp nhận cho mọi hệ thống. Bên nhận cần kiểm tra issuer, audience, thời hạn, chữ ký hoặc trạng thái token, scope và chính sách ủy quyền.

## 7. Chứng chỉ trong xác thực TLS

TLS là một ví dụ phổ biến cho thấy chứng chỉ và bằng chứng sở hữu khóa kết hợp với nhau.

Trong xác thực máy chủ TLS, client nhận chứng chỉ máy chủ và kiểm tra:

- Chuỗi chứng chỉ dẫn đến trust anchor mà client tin cậy.
- Thời gian hiện tại nằm trong thời hạn hiệu lực.
- Tên máy chủ client định truy cập khớp với định danh thích hợp trong SAN.
- Key Usage, EKU và chính sách thuật toán phù hợp với mục đích xác thực máy chủ.
- Trạng thái thu hồi theo chính sách và khả năng kiểm tra của client.
- Bằng chứng mật mã trong handshake chứng minh máy chủ kiểm soát khóa riêng tương ứng.

TLS 1.3 sử dụng thông điệp CertificateVerify để chứng minh quyền kiểm soát khóa riêng bằng chữ ký trên dữ liệu handshake. Chữ ký gắn với phiên bắt tay giúp ngăn việc dùng lại một chữ ký độc lập từ một phiên khác làm bằng chứng cho phiên hiện tại.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello
    S->>C: ServerHello và thông số phiên
    S->>C: Certificate và chuỗi chứng chỉ
    S->>C: CertificateVerify
    S->>C: Finished
    Note over C: Kiểm tra chuỗi, tên máy chủ, thời hạn, chính sách và chữ ký
    C->>S: Finished
    Note over C,S: Kênh TLS được thiết lập nếu các kiểm tra cần thiết thành công
~~~

Sơ đồ chỉ thể hiện các bước chính có liên quan đến xác thực chứng chỉ trong TLS 1.3; thông điệp và chi tiết có thể khác theo phiên bản TLS, chế độ bắt tay và việc sử dụng PSK.

### Xác thực máy chủ và xác thực máy khách

Trong TLS thông thường, máy chủ trình chứng chỉ để client xác minh máy chủ. Điều đó không tự xác thực người dùng hoặc thiết bị ở phía client.

Trong mutual TLS (mTLS), máy chủ yêu cầu client trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng tương ứng. Máy chủ phải kiểm tra chuỗi tin cậy, danh tính, mục đích sử dụng, trạng thái và chính sách cấp quyền cho client. mTLS xác thực client ở tầng kết nối; nó không tự quyết định mọi hành động nghiệp vụ mà client được phép thực hiện.

### Chứng chỉ hợp lệ không đồng nghĩa kết nối luôn an toàn

Ngay cả khi chứng chỉ được xác minh đúng, hệ thống vẫn có thể gặp rủi ro nếu:

- Client bỏ qua lỗi tên máy chủ hoặc bỏ qua xác minh chuỗi.
- Trust store chứa CA không phù hợp hoặc quá rộng.
- Chứng chỉ được cấp cho danh tính sai hoặc có SAN không đúng phạm vi.
- Khóa riêng bị sao chép hoặc bị sử dụng bởi phần mềm độc hại.
- Ứng dụng cấp quyền quá rộng chỉ dựa trên việc chứng chỉ hợp lệ.
- Thu hồi không được kiểm tra theo chính sách hoặc client tiếp tục chấp nhận chứng chỉ đã hết hiệu lực.

Xác thực chứng chỉ là một thành phần của bảo mật kết nối. Hệ thống còn cần cấu hình TLS phù hợp, kiểm soát quyền, bảo vệ endpoint, ghi nhận sự kiện và quy trình xử lý sự cố.

## 8. Vòng đời chứng chỉ và quản lý khóa

Một chứng chỉ chỉ an toàn khi toàn bộ vòng đời được quản lý. Vòng đời thường gồm các giai đoạn:

1. **Đăng ký danh tính:** xác định chủ thể, mục đích sử dụng, đơn vị chịu trách nhiệm và bằng chứng xác minh danh tính.
2. **Tạo cặp khóa:** tạo khóa theo thuật toán và mức bảo vệ phù hợp. Khi có thể, tạo khóa riêng ngay trong thiết bị hoặc phần cứng bảo mật để tránh xuất khóa.
3. **Yêu cầu cấp chứng chỉ:** gửi yêu cầu ký chứng chỉ (CSR) hoặc quy trình đăng ký tương đương đến CA.
4. **Xác minh và phát hành:** CA kiểm tra danh tính, quyền yêu cầu, mục đích và chính sách trước khi ký chứng chỉ.
5. **Cài đặt và sử dụng:** triển khai chứng chỉ cùng khóa riêng ở đúng endpoint; giới hạn quyền đọc và sử dụng khóa.
6. **Giám sát và gia hạn:** theo dõi thời hạn, cảnh báo trước khi hết hạn và thay chứng chỉ theo lịch.
7. **Thu hồi hoặc loại bỏ:** xử lý khi khóa bị lộ, thiết bị mất, danh tính thay đổi, chứng chỉ cấp sai hoặc không còn cần thiết.
8. **Xoay khóa:** tạo cặp khóa mới và chuyển dịch tin cậy có kiểm soát, sau đó loại bỏ khóa cũ theo chính sách.

### Thời hạn và thu hồi

Chứng chỉ X.509 có thời điểm bắt đầu và kết thúc hiệu lực. Kiểm tra thời hạn là điều kiện cần, nhưng chưa đủ để biết chứng chỉ có còn được chấp nhận hay không. Một chứng chỉ có thể bị thu hồi trước ngày hết hạn.

Hai cơ chế thường gặp:

- **CRL (Certificate Revocation List):** danh sách chứng chỉ bị thu hồi do CA phát hành. Client tải và kiểm tra danh sách theo chính sách.
- **OCSP (Online Certificate Status Protocol):** client truy vấn dịch vụ trạng thái chứng chỉ để biết trạng thái được phản hồi.

Khả năng kiểm tra thu hồi phụ thuộc hệ thống, chính sách, khả năng kết nối và cách xử lý khi không truy vấn được trạng thái. Một số hệ thống dùng chứng chỉ ngắn hạn để giảm khoảng thời gian rủi ro. Không nên mặc định mọi client đều kiểm tra thu hồi theo cùng một cách hoặc rằng một chứng chỉ bị thu hồi sẽ bị mọi nơi từ chối ngay lập tức.

### Bảo vệ khóa riêng

Khóa riêng là tài sản nhạy cảm nhất trong xác thực bằng chứng chỉ. Các biện pháp bảo vệ thường gồm:

- Giới hạn quyền truy cập theo tài khoản dịch vụ và vai trò quản trị.
- Mã hóa dữ liệu khóa khi lưu trữ, quản lý khóa mã hóa riêng biệt.
- Ưu tiên kho khóa của hệ điều hành, TPM, HSM hoặc phần cứng bảo mật khi phù hợp.
- Hạn chế xuất khóa riêng và tránh sao chép khóa sang nhiều máy không cần thiết.
- Theo dõi việc sử dụng khóa và phát hiện hành vi bất thường.
- Có quy trình thay khóa và thu hồi khi nghi ngờ bị lộ.
- Bảo vệ bản sao lưu và quy trình khôi phục tương đương với mức bảo vệ của khóa đang sử dụng.

Việc dùng HSM hoặc TPM có thể giảm khả năng trích xuất khóa, nhưng không tự ngăn một tiến trình đã được cấp quyền hợp lệ sử dụng khóa sai mục đích. Cần kết hợp kiểm soát quyền, xác thực người quản trị, giám sát và chính sách vận hành.

## 9. Chọn loại thông tin xác thực theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| Người dùng đăng nhập vào ứng dụng phổ thông | Mật khẩu kết hợp MFA hoặc phương thức chống phishing phù hợp | Dễ sử dụng; cần bảo vệ verifier, chống thử sai và quản lý tài khoản |
| Trình duyệt xác minh máy chủ website | Chứng chỉ máy chủ TLS | Liên kết tên máy chủ với khóa công khai qua chuỗi tin cậy |
| Thiết bị doanh nghiệp xác thực với cổng quản lý | Chứng chỉ client hoặc khóa thiết bị được đăng ký | Có thể cấp phát, gia hạn và thu hồi theo danh tính thiết bị |
| Dịch vụ nội bộ gọi dịch vụ khác | mTLS, token hoặc kết hợp cả hai | Chứng chỉ xác thực workload; token giới hạn quyền API |
| Hai hệ thống nhỏ có khóa được cài đặt trước | Khóa công khai ghim trước | Có thể tránh vận hành PKI đầy đủ nếu phân phối và xoay khóa được kiểm soát |
| Ứng dụng cần quyền truy cập ngắn hạn vào API | Access token giới hạn audience, scope và thời hạn | Tách xác thực ban đầu khỏi quyết định cấp quyền cho từng tài nguyên |
| Thiết bị hoặc tài khoản có nguy cơ bị chiếm quyền | Chứng chỉ/khóa được bảo vệ, token ràng buộc khóa và cơ chế thu hồi | Giảm khả năng sử dụng lại bí mật bị đánh cắp; vẫn cần kiểm soát endpoint |

Không có một loại thông tin xác thực tốt nhất cho mọi trường hợp. Quyết định phụ thuộc vào danh tính cần xác thực, mức độ tin cậy, số lượng thiết bị, tần suất thay đổi, khả năng quản lý vòng đời, trải nghiệm người dùng và hậu quả nếu thông tin xác thực bị lộ.

## 10. Các hiểu lầm cần tránh

**“Có chứng chỉ là đã chứng minh danh tính.”** Chứng chỉ chỉ được chấp nhận sau khi bên kiểm tra xác minh chuỗi tin cậy, tên hoặc định danh, thời hạn, mục đích và chính sách. Bên kết nối còn phải chứng minh kiểm soát khóa riêng tương ứng.

**“Chứng chỉ là bí mật.”** Chứng chỉ thường là dữ liệu công khai. Khóa riêng mới là bí mật cần bảo vệ.

**“Khóa công khai xác minh được chữ ký thì đã biết người ký là ai.”** Chữ ký hợp lệ chỉ liên kết với khóa công khai. Danh tính cần được xác minh qua chứng chỉ hoặc một cơ chế tin cậy khác.

**“Token có chữ ký là token bí mật.”** Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành theo khóa được tin cậy; nó không tự mã hóa nội dung token.

**“Token chưa được tin cậy chỉ cần kiểm tra thời hạn.”** Bên nhận còn phải kiểm tra chữ ký hoặc cơ chế xác minh, issuer, audience, scope, loại token và chính sách áp dụng. Không dùng token hợp lệ cho một audience ở một dịch vụ khác.

**“Fail-fast bảo đảm an toàn luồng.”** ConcurrentModificationException chỉ hỗ trợ phát hiện một số sửa đổi không phù hợp. Nó không thay thế khóa hoặc cơ chế đồng bộ.

**“Thu hồi chứng chỉ sẽ có hiệu lực tức thì ở mọi nơi.”** Client có thể có chính sách và khả năng truy vấn khác nhau; CRL, OCSP, cache và thời hạn chứng chỉ ảnh hưởng thời điểm thay đổi được áp dụng.

**“mTLS tự cấp quyền cho mọi API.”** mTLS xác thực bên kết nối. Quyền thực hiện từng hành động vẫn cần chính sách ủy quyền.

## 11. Bài tập phân tích

Một tổ chức có ba nhu cầu:

- Nhân viên đăng nhập vào cổng nội bộ.
- Máy chủ ứng dụng gọi một dịch vụ dữ liệu nội bộ.
- Một thiết bị chuyên dụng kết nối định kỳ đến hệ thống quản lý.

Hãy đề xuất cách xác thực cho từng nhu cầu và giải thích:

1. Danh tính nào cần được xác minh: người dùng, máy chủ, workload hay thiết bị?
2. Nên dùng mật khẩu, chứng chỉ, khóa công khai ghim trước hay token?
3. Bên xác thực dựa vào trust anchor, danh sách khóa, tài khoản hay issuer nào?
4. Bằng chứng nào cho thấy bên kết nối thực sự kiểm soát thông tin xác thực?
5. Nếu khóa riêng, mật khẩu hoặc token bị lộ, cách giới hạn và thu hồi quyền là gì?
6. Nếu chứng chỉ hết hạn hoặc dịch vụ kiểm tra trạng thái không truy cập được, hệ thống nên xử lý thế nào?
7. Token được cấp có audience, scope và thời hạn phù hợp với tài nguyên cần truy cập không?

Sau đó, đánh giá một thiết kế có sử dụng chứng chỉ client và access token cùng lúc. Xác định chứng chỉ đang xác thực danh tính nào, token đang cấp quyền gì và nơi nào thực hiện kiểm tra từng điều kiện.

## 12. Checklist review thiết kế xác thực

Trước khi đưa một cơ chế xác thực vào vận hành, hãy kiểm tra:

- [ ] Danh tính được xác thực đã được định nghĩa rõ và có quy trình cấp phát tương ứng.
- [ ] Bên xác thực có trust anchor hoặc danh sách khóa được phân phối qua kênh tin cậy.
- [ ] Chứng chỉ được kiểm tra chuỗi, định danh mong đợi, thời hạn và mục đích sử dụng.
- [ ] Giao thức chứng minh quyền kiểm soát khóa riêng, không chỉ nhận chứng chỉ công khai.
- [ ] Khóa riêng được bảo vệ, giới hạn quyền sử dụng và có kế hoạch thay khóa.
- [ ] Chính sách thu hồi hoặc loại bỏ thông tin xác thực đã được xác định.
- [ ] Token được kiểm tra issuer, audience, thời hạn, chữ ký/trạng thái và scope.
- [ ] Token bearer được bảo vệ khỏi rò rỉ và phát lại; nếu cần, có cơ chế ràng buộc token với khóa.
- [ ] Xác thực và ủy quyền được tách bạch trong thiết kế.
- [ ] Các tình huống hết hạn, mất thiết bị, lộ khóa, CA lỗi và dịch vụ trạng thái không khả dụng đã được xử lý.
- [ ] Nhật ký ghi đủ sự kiện cần thiết nhưng không làm lộ mật khẩu, khóa riêng hoặc token.

Chứng chỉ số, mật khẩu, khóa công khai thuần và token là các thành phần có vai trò khác nhau trong một hệ thống xác thực. Chứng chỉ bổ sung mối liên kết được CA xác nhận giữa danh tính và khóa công khai; khóa riêng cung cấp bằng chứng kiểm soát; mật khẩu chứng minh người dùng biết một bí mật; token biểu diễn phiên hoặc quyền được cấp. Thiết kế tốt xác định rõ điều cần chứng minh, nguồn tin cậy, phạm vi quyền và vòng đời của từng thông tin xác thực.
