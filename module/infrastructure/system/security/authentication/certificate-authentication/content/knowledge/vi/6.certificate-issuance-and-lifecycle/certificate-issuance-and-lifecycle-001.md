# Tạo yêu cầu CSR và kiểm tra bằng chứng sở hữu khóa yêu cầu

## Mục tiêu

Khi một tổ chức cấp chứng chỉ số, người yêu cầu cần cung cấp khóa công khai và thông tin định danh để CA xem xét. Một cách phổ biến là gửi **Certificate Signing Request (CSR)**. CSR mang khóa công khai, Subject và các thuộc tính hoặc extension được đề nghị; nó thường được ký bằng khóa riêng tương ứng để chứng minh người tạo kiểm soát khóa đó.

Tuy nhiên, chữ ký CSR chỉ giải quyết một phần của quy trình. Nó không tự chứng minh người gửi là ai, có quyền yêu cầu chứng chỉ cho tên miền hoặc tổ chức được ghi trong yêu cầu hay được phép nhận loại chứng chỉ đó. CA phải xác minh riêng bằng chứng sở hữu khóa, danh tính tài khoản hoặc thực thể yêu cầu, quyền đối với từng định danh và chính sách phát hành.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Giải thích CSR là gì và các thành phần chính của một yêu cầu PKCS#10.
- Mô tả cách chữ ký CSR chứng minh quyền kiểm soát khóa riêng tương ứng.
- Phân biệt proof of possession với xác minh danh tính và quyền kiểm soát định danh.
- Mô tả các bước CA cần thực hiện trước khi phát hành chứng chỉ.
- Nhận biết lỗi về chữ ký, thuật toán, khóa, Subject, SAN và extension được yêu cầu.
- Bảo vệ khóa riêng trong quá trình tạo, gửi, lưu trữ và gia hạn chứng chỉ.
- Thiết kế quy trình xử lý yêu cầu, từ chối, cấp lại, thay khóa và thu hồi.

## 1. CSR giải quyết vấn đề gì?

CSR là một thông điệp mà bên yêu cầu gửi cho CA hoặc hệ thống đăng ký để xin cấp chứng chỉ. Nó cho phép bên yêu cầu đưa ra khóa công khai và thông tin định danh mong muốn, đồng thời cung cấp bằng chứng mật mã cho thấy người tạo yêu cầu kiểm soát khóa riêng tương ứng.

Một CSR thường chứa:

- **Subject:** tên hoặc Distinguished Name được yêu cầu đưa vào chứng chỉ.
- **Subject Public Key Info:** khóa công khai cùng thông tin thuật toán.
- **Attributes:** các thuộc tính của yêu cầu; có thể chứa extension được đề nghị như Subject Alternative Name (SAN).
- **Chữ ký CSR:** chữ ký trên phần thông tin yêu cầu, được tạo bằng khóa riêng tương ứng với khóa công khai trong CSR.

CSR không phải chứng chỉ. Nó chưa được CA ký và chưa tạo ra niềm tin đối với Subject hoặc SAN được yêu cầu. Nó là đầu vào cho quy trình xác minh và phát hành.

### CSR không chứa khóa riêng

Khóa riêng không được gửi cùng CSR. Bên yêu cầu giữ khóa riêng trong thiết bị, kho khóa hoặc phần cứng bảo mật; CSR chỉ chứa khóa công khai và chữ ký. CA nhận CSR có thể xác minh chữ ký bằng khóa công khai được nhúng trong yêu cầu.

Nếu khóa riêng bị gửi cho CA hoặc đi qua một kênh không an toàn, ranh giới bảo mật đã bị phá vỡ. CA chỉ cần khóa công khai và bằng chứng phù hợp; không có lý do thông thường nào để nhận khóa riêng của bên yêu cầu.

### CSR không tự cấp quyền

Người yêu cầu có thể ghi bất kỳ tên nào vào Subject hoặc SAN, tùy công cụ tạo yêu cầu. Điều đó không chứng minh họ có quyền sử dụng tên đó.

Ví dụ, một người có thể tạo khóa riêng của mình, tạo CSR có SAN là **payments.example.test** và ký CSR thành công. Chữ ký hợp lệ chỉ cho biết người đó kiểm soát khóa riêng tương ứng. CA vẫn phải xác minh người yêu cầu có quyền yêu cầu chứng chỉ cho **payments.example.test**.

## 2. Cấu trúc cơ bản của yêu cầu PKCS#10

PKCS#10 là định dạng CSR phổ biến. Ở mức khái quát, yêu cầu có cấu trúc ASN.1 như sau:

~~~text
CertificationRequest ::= SEQUENCE {
    certificationRequestInfo  CertificationRequestInfo,
    signatureAlgorithm        AlgorithmIdentifier,
    signature                 BIT STRING
}

CertificationRequestInfo ::= SEQUENCE {
    version                   INTEGER,
    subject                   Name,
    subjectPKInfo             SubjectPublicKeyInfo,
    attributes                [0] Attributes
}
~~~

Các thành phần có vai trò riêng:

- **certificationRequestInfo** chứa nội dung mà người yêu cầu muốn CA xem xét.
- **version** xác định phiên bản cấu trúc.
- **subject** chứa DN được yêu cầu.
- **subjectPKInfo** chứa khóa công khai và thuật toán khóa.
- **attributes** chứa các thuộc tính bổ sung, trong đó có thể có yêu cầu extension.
- **signatureAlgorithm** cho biết thuật toán dùng để ký CSR.
- **signature** là chữ ký trên phần certificationRequestInfo được mã hóa theo quy tắc DER.

Chữ ký được tạo trên nội dung yêu cầu, không phải chỉ trên một tên Subject riêng lẻ. Nếu bất kỳ byte nào trong phần thông tin được ký thay đổi, chữ ký sẽ không còn xác minh hợp lệ theo thuật toán và cách mã hóa tương ứng.

### Extension được đề nghị

Trong PKCS#10, extension thường được đề nghị thông qua thuộc tính extensionRequest. Ví dụ, CSR có thể đề nghị:

- SAN chứa một hoặc nhiều DNS name.
- Key Usage phù hợp với vai trò dự kiến.
- Extended Key Usage như server authentication hoặc client authentication.
- Các extension khác được profile cấp chứng chỉ cho phép.

Các extension trong CSR chỉ là yêu cầu. CA có thể chấp nhận, loại bỏ hoặc thay thế chúng theo chính sách. Không được xem một extension do người yêu cầu gửi là đã được CA phê duyệt.

### Subject và SAN trong CSR

Subject có thể chứa tên tổ chức, đơn vị hoặc Common Name. SAN có thể chứa định danh DNS, IP, email, URI hoặc loại định danh khác theo profile. CA cần kiểm tra từng giá trị được yêu cầu và chỉ phát hành các định danh đã được xác minh.

Một CSR có thể hợp lệ về cú pháp nhưng yêu cầu SAN sai kiểu, trùng lặp, ngoài namespace hoặc vượt quyền của tài khoản gửi. Kiểm tra cấu trúc không thay thế kiểm tra chính sách.

## 3. Quyền kiểm soát khóa riêng và proof of possession

**Proof of Possession (PoP)** là bằng chứng cho thấy bên yêu cầu có khả năng sử dụng khóa riêng tương ứng với khóa công khai được đưa vào CSR hoặc yêu cầu cấp chứng chỉ.

Với CSR PKCS#10 dùng khóa có khả năng ký, PoP thường được thể hiện bằng chữ ký CSR:

1. Bên yêu cầu tạo cặp khóa.
2. Bên yêu cầu đặt khóa công khai vào CSR.
3. Bên yêu cầu ký phần thông tin yêu cầu bằng khóa riêng.
4. CA lấy khóa công khai từ CSR.
5. CA xác minh chữ ký theo thuật toán và tham số được chấp nhận.
6. Nếu chữ ký hợp lệ, CA có bằng chứng rằng người tạo yêu cầu đã có khả năng sử dụng khóa riêng tương ứng tại thời điểm ký.

~~~mermaid
sequenceDiagram
    participant R as Bên yêu cầu
    participant K as Khóa riêng
    participant CA as CA

    R->>K: Yêu cầu ký nội dung CSR
    K-->>R: Chữ ký CSR
    R->>CA: Gửi CSR và chữ ký
    CA->>CA: Đọc khóa công khai trong CSR
    CA->>CA: Xác minh chữ ký trên nội dung yêu cầu
    CA-->>R: Kết quả PoP và xử lý yêu cầu
~~~

Chữ ký CSR là một cách chứng minh PoP phổ biến, nhưng không phải mọi loại khóa đều có thể dùng trực tiếp để ký. Nếu khóa công khai được yêu cầu chỉ hỗ trợ thao tác mã hóa hoặc một loại phép toán khác, quy trình cần cơ chế PoP phù hợp với thuật toán và profile. Không được giả định mọi khóa đều có thể tạo chữ ký PKCS#10 theo cùng cách.

### PoP chứng minh điều gì?

Khi chữ ký CSR xác minh thành công, CA có bằng chứng rằng chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai trong CSR, dựa trên giả định thuật toán và khóa được chọn an toàn.

PoP không tự chứng minh:

- Danh tính pháp lý của người gửi.
- Người gửi có quyền đại diện cho tổ chức ghi trong Subject.
- Người gửi kiểm soát tên DNS, hộp thư hoặc namespace URI trong SAN.
- Khóa riêng được lưu trữ an toàn.
- Người gửi là người duy nhất có thể sử dụng khóa riêng.
- Khóa riêng vẫn chưa bị lộ sau khi CSR được tạo.
- Yêu cầu hiện tại là yêu cầu mới, không phải một yêu cầu cũ bị phát lại.

Do đó, CA cần nhiều lớp xác minh. PoP trả lời câu hỏi về khả năng sử dụng khóa riêng; các bước xác minh tài khoản, tổ chức và định danh trả lời những câu hỏi khác.

## 4. Phân biệt ba loại bằng chứng

Ba khái niệm sau thường bị nhầm lẫn:

| Loại bằng chứng | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Xác thực người yêu cầu | Ai đang gửi yêu cầu? | Tài khoản đã đăng nhập, danh tính dịch vụ hoặc quy trình phê duyệt |
| Xác minh quyền kiểm soát định danh | Người yêu cầu có quyền yêu cầu chứng chỉ cho tên này không? | DNS challenge, email challenge, xác minh tổ chức hoặc đăng ký thiết bị |
| Proof of possession | Người yêu cầu có kiểm soát khóa riêng tương ứng với khóa công khai trong CSR không? | Chữ ký CSR hợp lệ hoặc challenge mật mã phù hợp |

Một quy trình cấp chứng chỉ đúng phải xác định cả ba yêu cầu ở mức phù hợp với loại chứng chỉ.

Ví dụ:

- Một người có tài khoản hợp lệ trong cổng CA có thể đăng nhập thành công nhưng không có quyền yêu cầu chứng chỉ cho mọi tên miền.
- Một quản trị viên DNS có thể hoàn thành thử thách cho tên miền nhưng cần bảo đảm khóa riêng được tạo và lưu giữ bởi đúng máy chủ.
- Một CSR có chữ ký hợp lệ chứng minh PoP nhưng không xác minh người gửi có quyền đại diện cho tổ chức.

### Ví dụ về hai yêu cầu khác nhau

**Yêu cầu A:** một tài khoản được phê duyệt gửi CSR có chữ ký hợp lệ, SAN nằm trong namespace mà tài khoản được quản lý và các bằng chứng định danh còn hiệu lực. CA có thể tiếp tục đánh giá profile và phát hành nếu mọi chính sách khác đều đạt.

**Yêu cầu B:** một tài khoản gửi CSR có chữ ký hợp lệ nhưng SAN yêu cầu thuộc tên miền của tổ chức khác. PoP thành công không khắc phục được việc thiếu quyền đối với tên miền; CA phải từ chối hoặc yêu cầu bằng chứng bổ sung.

## 5. Quy trình tạo và gửi CSR an toàn

Một quy trình tổng quát có thể chia thành các bước sau:

### Bước 1: Xác định mục đích chứng chỉ

Trước khi tạo khóa, cần xác định chứng chỉ dùng cho máy chủ, client, thiết bị, người dùng hay workload. Mục đích ảnh hưởng đến:

- Thuật toán và độ mạnh khóa được chấp nhận.
- Subject và loại SAN cần có.
- Key Usage và Extended Key Usage.
- Thời hạn chứng chỉ.
- Mức độ xác minh danh tính.
- Yêu cầu bảo vệ khóa riêng và khả năng thay khóa.

Không nên tạo một CSR chung rồi dùng cho nhiều mục đích có chính sách khác nhau mà không xem xét rủi ro.

### Bước 2: Tạo cặp khóa

Khóa phải được tạo bằng nguồn ngẫu nhiên đủ mạnh và thuật toán được chính sách chấp nhận. Bên yêu cầu cần xác định nơi lưu khóa riêng:

- Kho khóa được kiểm soát quyền truy cập.
- Thiết bị hoặc phần cứng bảo mật.
- Môi trường thực thi được bảo vệ.
- Hệ thống quản lý khóa tập trung phù hợp với mô hình tin cậy.

Nếu có thể, tạo khóa ngay trong thiết bị sẽ sử dụng chứng chỉ và hạn chế khả năng xuất khóa riêng. Không gửi khóa riêng qua email, ticket, chat, CSR hoặc kênh hỗ trợ.

### Bước 3: Xây dựng nội dung yêu cầu

Bên yêu cầu tạo CSR với:

- Subject được phép theo profile.
- Khóa công khai đúng của cặp khóa vừa tạo.
- SAN cần thiết và đã được xác định.
- Các thuộc tính hoặc extension được đề nghị nếu profile cho phép.

Chỉ đưa vào các định danh cần thiết. Mỗi SAN bổ sung mở rộng phạm vi mà chứng chỉ đại diện; không thêm hostname, IP hoặc URI chỉ để thuận tiện nếu chủ thể không cần sử dụng chúng.

### Bước 4: Ký CSR

CSR được ký bằng khóa riêng tương ứng với khóa công khai trong yêu cầu, theo thuật toán và tham số phù hợp. Chữ ký gắn với nội dung yêu cầu giúp phát hiện việc thay đổi Subject, khóa công khai hoặc các thuộc tính được ký.

### Bước 5: Gửi yêu cầu qua kênh được bảo vệ

CSR không chứa khóa riêng nhưng vẫn có thể chứa thông tin định danh và dữ liệu vận hành. Gửi yêu cầu qua kênh xác thực và bảo mật phù hợp. Gắn CSR với tài khoản hoặc giao dịch yêu cầu cụ thể để CA biết ai đang yêu cầu và yêu cầu thuộc quy trình nào.

Không gửi khóa riêng cùng CSR. Không đặt khóa riêng trong log, tệp đính kèm hoặc bản ghi hỗ trợ.

### Bước 6: Lưu dấu vết yêu cầu

Bên yêu cầu nên giữ mã giao dịch, dấu vân tay CSR hoặc thông tin nhận diện yêu cầu để đối chiếu kết quả. Việc lưu dấu vết cần tránh ghi dữ liệu bí mật. Nếu CSR có thể được gửi lại, quy trình cần xác định đó là lần gửi lại cùng giao dịch hay một yêu cầu mới.

## 6. CA kiểm tra CSR như thế nào?

CA không nên phát hành chứng chỉ ngay khi nhận được một tệp CSR có vẻ hợp lệ. Quy trình kiểm tra nên bao gồm nhiều lớp.

### Kiểm tra cấu trúc và khả năng phân tích

CA cần xác nhận:

- CSR có đúng định dạng được hỗ trợ không.
- Cấu trúc ASN.1 và mã hóa có hợp lệ không.
- Các trường bắt buộc có mặt và có kiểu dữ liệu phù hợp không.
- Không có cấu trúc dư thừa hoặc mơ hồ khiến các bộ phân tích khác nhau hiểu khác nhau.
- Các extension được đề nghị có thể được đọc và xử lý theo profile không.

Nếu CSR không thể phân tích một cách rõ ràng, CA nên từ chối thay vì cố gắng diễn giải theo cách không nhất quán.

### Xác minh chữ ký CSR

CA lấy khóa công khai và thuật toán từ yêu cầu, sau đó xác minh chữ ký trên phần CertificationRequestInfo. CA cần kiểm tra:

- Chữ ký có hợp lệ trên đúng nội dung yêu cầu không.
- Thuật toán chữ ký có nằm trong danh sách cho phép không.
- Kích thước khóa, đường cong hoặc tham số có đạt yêu cầu không.
- Thuật toán băm và tham số chữ ký có phù hợp với chính sách không.
- Khóa có bị cấm hoặc yếu theo chính sách hiện hành không.

Chữ ký sai, khóa không được hỗ trợ hoặc thuật toán yếu là lý do để từ chối yêu cầu. Không được tự bỏ qua lỗi chữ ký rồi phát hành chứng chỉ dựa trên Subject hoặc SAN đã đọc được.

### Kiểm tra khóa công khai

CA cần đánh giá khóa công khai trước khi ký chứng chỉ:

- Thuật toán có được chấp nhận cho mục đích dự kiến không.
- Kích thước khóa hoặc tham số có đủ mạnh không.
- Khóa có thuộc loại bị cấm theo chính sách không.
- Các giá trị tham số có hợp lệ và an toàn không.
- Khóa có dấu hiệu bất thường hoặc trùng với khóa bị thu hồi trong phạm vi hệ thống quản lý không.

Một CSR có chữ ký hợp lệ vẫn có thể yêu cầu khóa yếu hoặc không phù hợp với mục đích. PoP không thay thế kiểm tra chất lượng khóa.

### Kiểm tra Subject và SAN

CA cần đối chiếu từng định danh với bằng chứng xác minh và quyền của tài khoản:

- Subject có thuộc phạm vi người yêu cầu được đại diện không.
- Mỗi DNS SAN đã được xác minh theo phương thức được chấp nhận chưa.
- IP SAN có thuộc tài nguyên hoặc dải địa chỉ được quản lý không.
- Email SAN có được xác minh theo chính sách không.
- URI SAN có thuộc namespace mà tổ chức kiểm soát không.
- Wildcard có được cho phép và giới hạn đúng không.
- Các tên có vi phạm Name Constraints hoặc profile không.

Nếu một CSR chứa nhiều SAN, không nên suy ra rằng xác minh một tên chứng minh quyền đối với tất cả tên còn lại.

### Kiểm tra extension và profile

CA quyết định nội dung cuối cùng của chứng chỉ theo profile được quản lý. CA cần kiểm tra hoặc thiết lập:

- Basic Constraints.
- Key Usage.
- Extended Key Usage.
- Subject Alternative Name.
- Thời hạn hiệu lực.
- Chính sách chứng chỉ.
- Các giới hạn về tên hoặc phạm vi phát hành.
- Các extension critical cần thiết.

Không được tin mọi giá trị extension chỉ vì chúng xuất hiện trong CSR. Một CSR do người yêu cầu kiểm soát không thể tự cấp cho họ quyền CA, quyền ký chứng chỉ hoặc mục đích sử dụng ngoài chính sách.

## 7. PoP và các loại khóa khác nhau

Chữ ký CSR PKCS#10 là cách phổ biến để chứng minh quyền kiểm soát khóa riêng khi khóa có thể tạo chữ ký. Tuy nhiên, không phải mọi cặp khóa đều được thiết kế để ký dữ liệu.

Ví dụ, một số khóa được sử dụng chủ yếu cho thao tác mã hóa hoặc thỏa thuận khóa. Nếu khóa riêng không hỗ trợ chữ ký, CA cần dùng phương pháp PoP phù hợp với loại khóa và giao thức cấp phát. Phương pháp đó phải chứng minh bên yêu cầu kiểm soát đúng khóa tương ứng mà không tiết lộ khóa riêng.

Các phương pháp PoP có thể dựa trên:

- Thử thách mật mã do CA tạo, gắn với giao dịch yêu cầu.
- Bằng chứng từ thiết bị hoặc phần cứng bảo mật.
- Giao thức đăng ký chứng chỉ có cơ chế chứng minh khóa phù hợp.
- Cơ chế xác minh theo profile riêng của thiết bị hoặc hệ thống quản lý khóa.

Không nên thay PoP bằng việc người yêu cầu tuyên bố rằng họ sở hữu khóa. Bằng chứng cần có tính mật mã hoặc được gắn với một nguồn tin cậy phù hợp.

### Attestation và PoP

Trong một số môi trường, thiết bị có thể cung cấp attestation để chứng minh khóa được tạo trong phần cứng hoặc môi trường được quản lý. Attestation có thể cung cấp thêm thông tin về nguồn gốc khóa, trạng thái thiết bị hoặc môi trường tạo khóa.

Attestation và PoP trả lời các câu hỏi liên quan nhưng khác nhau:

- PoP cho biết bên yêu cầu có thể sử dụng khóa riêng tương ứng.
- Attestation có thể cung cấp bằng chứng về nơi hoặc cách khóa được tạo, và thuộc tính của thiết bị hoặc môi trường.

Một attestation hợp lệ vẫn cần được xác minh theo gốc tin cậy, chính sách, thời hạn và trạng thái của hệ thống attestation. Không được tin attestation chỉ vì nó được gửi cùng CSR.

## 8. Rủi ro phát lại và liên kết yêu cầu

Một CSR đã ký có thể được lưu và gửi lại. Chữ ký CSR thường không tự bảo đảm tính mới của giao dịch. Nếu CA chỉ xác minh chữ ký mà không liên kết yêu cầu với tài khoản, giao dịch và chính sách hiện tại, một CSR cũ có thể bị sử dụng lại ngoài ngữ cảnh ban đầu.

Để giảm rủi ro:

- Gắn CSR với một tài khoản hoặc thực thể đã xác thực.
- Gắn yêu cầu với một mã giao dịch hoặc phiên đăng ký cụ thể.
- Đặt thời hạn cho yêu cầu và bằng chứng xác minh.
- Ghi nhận trạng thái đã xử lý để ngăn phát hành lặp ngoài ý muốn.
- Kiểm tra lại quyền đối với Subject và SAN khi yêu cầu được gửi lại.
- Không xem việc CSR từng hợp lệ là bằng chứng quyền định danh còn hiệu lực mãi mãi.

Trong các giao thức PoP dạng challenge-response, thử thách nên đủ ngẫu nhiên, có thời hạn ngắn, gắn với khóa và giao dịch cụ thể, đồng thời chỉ được chấp nhận một lần. Nếu thử thách có thể bị phát lại hoặc chuyển sang một yêu cầu khác, nó không còn chứng minh đúng giao dịch dự kiến.

## 9. Xử lý kết quả cấp phát

Sau khi kiểm tra, CA có thể:

- **Chấp nhận:** mọi kiểm tra cấu trúc, PoP, danh tính, định danh và profile đều đạt.
- **Từ chối:** chữ ký sai, khóa yếu, định danh không được xác minh, tài khoản thiếu quyền hoặc yêu cầu vi phạm chính sách.
- **Yêu cầu bổ sung:** cần thêm bằng chứng về tổ chức, tên miền, thiết bị hoặc phê duyệt.
- **Tạm giữ:** quy trình cần xác minh thủ công hoặc chờ hệ thống quản trị xác nhận.

Khi phát hành, CA tạo chứng chỉ mới chứa khóa công khai và các định danh được chấp thuận, ký chứng chỉ bằng khóa CA và trả chứng chỉ cùng thông tin cần thiết để bên yêu cầu cài đặt hoặc xây dựng đường dẫn.

Bên yêu cầu cần kiểm tra chứng chỉ được cấp có khớp với CSR và giao dịch mong đợi:

- Khóa công khai trong chứng chỉ có đúng là khóa đã gửi không.
- Subject và SAN có đúng các định danh được phê duyệt không.
- Key Usage, EKU, thời hạn và profile có đúng không.
- Issuer và chuỗi chứng chỉ có phù hợp với hệ thống sử dụng không.
- Chứng chỉ có được trả về qua đúng kênh và gắn với đúng yêu cầu không.

Nếu CA phát hành sai khóa hoặc sai định danh, không nên âm thầm sử dụng chứng chỉ. Cần dừng triển khai, báo lỗi theo quy trình và yêu cầu cấp lại hoặc thu hồi.

## 10. Bảo vệ khóa riêng sau khi tạo CSR

Việc tạo CSR an toàn không đủ nếu khóa riêng bị lộ sau đó. Khóa riêng cần được bảo vệ trong toàn bộ vòng đời.

### Lưu trữ và quyền truy cập

- Giới hạn quyền đọc và sử dụng khóa theo chủ thể hoặc dịch vụ cần thiết.
- Tránh lưu khóa riêng ở nơi chia sẻ rộng, thư mục tạm hoặc kho mã nguồn.
- Dùng cơ chế bảo vệ khóa phù hợp với mức độ nhạy cảm.
- Mã hóa bản sao lưu và quản lý khóa mã hóa riêng biệt.
- Ghi nhận việc sử dụng khóa mà không ghi nội dung khóa.
- Xóa bản sao tạm và vật liệu trung gian sau khi hoàn tất quy trình theo chính sách.

### Phần cứng bảo mật

TPM, HSM, secure element hoặc kho khóa được bảo vệ có thể giúp hạn chế khả năng xuất khóa riêng. Một số thiết bị cho phép tạo khóa bên trong phần cứng và chỉ trả về khóa công khai hoặc CSR đã ký.

Các biện pháp này giảm nguy cơ trích xuất khóa, nhưng không loại bỏ mọi rủi ro. Một tiến trình được cấp quyền có thể vẫn yêu cầu phần cứng ký dữ liệu. Cần kiểm soát quyền sử dụng khóa, xác thực quản trị, giám sát hoạt động và chính sách thu hồi.

### Sao lưu

Không phải mọi khóa riêng đều nên được sao lưu. Với một số khóa thiết bị hoặc khóa gắn với phần cứng, quy trình an toàn hơn có thể là tạo khóa mới và cấp chứng chỉ mới khi thiết bị thay thế.

Nếu cần sao lưu, phải xác định ai có quyền khôi phục, cách bảo vệ bản sao và cách ngăn việc khôi phục làm phát sinh thêm bản sao khóa ngoài dự kiến. Sao lưu khóa riêng là một phần của ranh giới tin cậy và cần được kiểm soát như khóa đang hoạt động.

## 11. Gia hạn, thay khóa và cấp lại

Khi chứng chỉ sắp hết hạn, bên yêu cầu có thể gửi CSR mới. Có hai tình huống khác nhau:

**Gia hạn với cùng khóa:** tạo CSR mới sử dụng khóa hiện tại. Cách này giảm công việc thay khóa ở các hệ thống phụ thuộc, nhưng kéo dài thời gian sử dụng cùng một khóa. Chỉ nên dùng nếu chính sách cho phép, khóa vẫn an toàn và chưa có dấu hiệu bị lộ.

**Gia hạn với khóa mới:** tạo cặp khóa mới và CSR mới. Cách này hỗ trợ xoay khóa định kỳ và giảm rủi ro tích lũy khi một khóa được sử dụng lâu. Cần cập nhật hệ thống sử dụng chứng chỉ và quản lý chuyển đổi để tránh gián đoạn.

Trong cả hai trường hợp, CA cần kiểm tra PoP cho khóa được yêu cầu và xác minh lại định danh theo chính sách. Không nên mặc định chứng chỉ cũ từng được cấp là đủ để tự động chấp nhận mọi CSR mới.

Nếu khóa cũ bị lộ, cần xử lý như sự cố: dừng sử dụng khóa, thu hồi chứng chỉ liên quan theo chính sách, cấp khóa mới và đánh giá những hệ thống có thể đã tin chứng chỉ cũ.

## 12. Những lỗi thường gặp khi xử lý CSR

**Chỉ kiểm tra CSR có thể phân tích được.** Một CSR đúng cú pháp vẫn có thể có chữ ký sai, khóa yếu hoặc Subject/SAN ngoài phạm vi.

**Nhầm chữ ký CSR với xác minh danh tính.** Chữ ký chỉ chứng minh khả năng sử dụng khóa riêng tương ứng, không xác minh người gửi hoặc quyền đối với định danh.

**Gửi khóa riêng cùng CSR.** Đây là lỗi nghiêm trọng. CA cần khóa công khai và bằng chứng phù hợp, không cần khóa riêng.

**Tin tất cả extension trong CSR.** CA phải áp dụng profile và chỉ phát hành các extension được phép.

**Bỏ qua thuật toán yếu.** PoP thành công không làm một thuật toán hoặc khóa yếu trở nên an toàn.

**Dùng lại challenge cũ.** Thử thách phải gắn với giao dịch cụ thể và có thời hạn; nếu không, nó có thể bị phát lại.

**Không kiểm tra lại quyền khi gia hạn.** Quyền kiểm soát tên miền, tài khoản hoặc thiết bị có thể thay đổi sau lần cấp trước.

**Không xác minh chứng chỉ trả về.** Bên yêu cầu cần kiểm tra khóa công khai, Subject, SAN, mục đích và issuer trước khi triển khai.

**Dùng một khóa cho quá nhiều mục đích.** Chia tách khóa theo vai trò và phạm vi giúp giảm tác động nếu một khóa bị lộ hoặc bị sử dụng sai.

## 13. Bài tập phân tích

Một nhóm vận hành gửi CSR để xin chứng chỉ cho **api.example.test**. CSR có Subject phù hợp, SAN DNS đúng, khóa công khai đạt yêu cầu và chữ ký CSR xác minh thành công. Tuy nhiên, tài khoản gửi yêu cầu chưa được phê duyệt quản lý tên miền đó.

Hãy trả lời:

1. CA đã có bằng chứng gì từ chữ ký CSR?
2. CA còn thiếu bằng chứng gì để cấp chứng chỉ cho SAN được yêu cầu?
3. Nếu người gửi hoàn thành thử thách DNS nhưng khóa riêng được tạo và lưu trên một máy khác, cần kiểm tra thêm điều gì?
4. Nếu CSR được gửi lại sau nhiều ngày, CA có nên dùng lại bằng chứng cũ không?
5. Nếu khóa trong CSR chỉ hỗ trợ mã hóa và không thể tạo chữ ký, cần chọn cách PoP nào?
6. Nếu CSR yêu cầu EKU hoặc Basic Constraints ngoài profile, CA nên xử lý thế nào?
7. Nếu chứng chỉ phát hành có khóa công khai khác CSR, bên yêu cầu cần làm gì?
8. Nếu khóa riêng bị lộ sau khi chứng chỉ được cấp, quy trình nào cần được kích hoạt?

**Gợi ý tự kiểm tra:**

- Chữ ký CSR hợp lệ cung cấp bằng chứng PoP cho khóa công khai trong yêu cầu, theo thuật toán được sử dụng.
- Quyền kiểm soát tên DNS và quyền của tài khoản cần được xác minh riêng.
- Khóa phải được gắn với đúng thiết bị hoặc chủ thể sẽ sử dụng chứng chỉ; không chỉ dựa trên tuyên bố.
- Bằng chứng cũ có thể hết hiệu lực hoặc không còn gắn với giao dịch hiện tại; áp dụng chính sách thời hạn và xác minh lại.
- Khóa không hỗ trợ chữ ký cần cơ chế PoP phù hợp với thuật toán và profile.
- CA áp dụng profile riêng và bỏ qua hoặc từ chối extension không được phép.
- Chứng chỉ không khớp khóa CSR phải được xem là sai kết quả phát hành; không triển khai trước khi xử lý.
- Lộ khóa cần kích hoạt ứng phó sự cố, thu hồi hoặc vô hiệu hóa theo chính sách, xoay khóa và cấp chứng chỉ mới.

## 14. Checklist review CSR và proof of possession

Trước khi CA phát hành chứng chỉ, hãy kiểm tra:

- [ ] CSR đúng định dạng và được phân tích không mơ hồ?
- [ ] Chữ ký CSR xác minh thành công trên đúng nội dung yêu cầu?
- [ ] Thuật toán, tham số và kích thước khóa được chính sách chấp nhận?
- [ ] Khóa công khai phù hợp với mục đích và profile chứng chỉ?
- [ ] Subject và từng SAN đã được xác minh và nằm trong phạm vi người yêu cầu được phép?
- [ ] Tài khoản hoặc thực thể gửi yêu cầu đã được xác thực và có quyền yêu cầu loại chứng chỉ này?
- [ ] PoP được kiểm tra bằng phương pháp phù hợp với loại khóa?
- [ ] Các extension được đề nghị đã được CA đối chiếu với profile, không sao chép mù quáng?
- [ ] Yêu cầu được liên kết với giao dịch cụ thể và có biện pháp chống phát lại?
- [ ] Khóa riêng không bị gửi cùng CSR và có nơi lưu trữ được bảo vệ?
- [ ] Kết quả phát hành được đối chiếu với CSR và các định danh đã phê duyệt?
- [ ] Có quy trình gia hạn, thay khóa, cấp lại và thu hồi khi cần?

CSR là một yêu cầu có chữ ký, không phải chứng chỉ đã được tin cậy. Chữ ký CSR giúp CA kiểm tra proof of possession của khóa riêng tương ứng với khóa công khai trong yêu cầu. CA vẫn phải xác thực người gửi, xác minh quyền đối với Subject và SAN, đánh giá chất lượng khóa và áp dụng profile phát hành. Khi các bước này được tách bạch, chứng chỉ được cấp sẽ liên kết đúng khóa với đúng định danh và mục đích sử dụng mà chính sách cho phép.
