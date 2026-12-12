# Tiếp nhận và phân tích chứng chỉ từ nguồn chưa tin cậy

Một hệ thống có thể nhận chứng chỉ số từ máy chủ bên ngoài, thiết bị mới, người dùng, đối tác hoặc một kho lưu trữ chưa được xác minh. Chứng chỉ thường được xem là dữ liệu công khai, nhưng điều đó không có nghĩa nội dung của nó đáng tin hoặc có thể xử lý tùy ý. Một tệp chứng chỉ có thể bị hỏng, được tạo có chủ đích để khai thác lỗi bộ phân tích, chứa danh tính không đúng, hoặc tham chiếu đến tài nguyên mạng không an toàn.

Quy trình an toàn cần tách rõ các giai đoạn: tiếp nhận dữ liệu, nhận diện định dạng, giải mã, phân tích cấu trúc, kiểm tra nội dung, xác minh mật mã và cuối cùng là quyết định có tin cậy chứng chỉ hay không. **Phân tích thành công chỉ có nghĩa dữ liệu có thể được đọc theo cấu trúc dự kiến; nó không chứng minh chứng chỉ hợp lệ hoặc đáng tin.**

Bài học này trình bày cách tiếp nhận và phân tích chứng chỉ X.509 từ nguồn chưa tin cậy theo hướng tổng quát, độc lập với ngôn ngữ lập trình và nền tảng.

## 1. Vì sao phải coi chứng chỉ đầu vào là dữ liệu chưa tin cậy?

Chứng chỉ X.509 chứa các trường do bên phát hành cung cấp hoặc xác định theo quy trình cấp chứng chỉ. Khi nhận một chứng chỉ từ nguồn bên ngoài, hệ thống chưa biết:

- Dữ liệu có đúng định dạng chứng chỉ X.509 hay không.
- Các độ dài, kiểu dữ liệu, trường lồng nhau và extension có hợp lệ không.
- Tên subject, SAN hoặc thông tin tổ chức có phản ánh đúng danh tính thực tế không.
- Chứng chỉ có được phát hành bởi CA mà hệ thống tin cậy không.
- Chứng chỉ có còn trong thời hạn và chưa bị thu hồi không.
- Thuật toán, khóa và mục đích sử dụng có đáp ứng chính sách không.
- Các địa chỉ trong extension có dẫn đến tài nguyên an toàn nếu hệ thống truy cập chúng không.

Ngay cả khi chứng chỉ được lấy từ một máy chủ đang dùng TLS, không nên bỏ qua bước xử lý dữ liệu đầu vào. Máy chủ có thể bị cấu hình sai, bị chiếm quyền hoặc gửi dữ liệu không đúng định dạng. Một thiết bị được quản lý cũng có thể bị lỗi hoặc gửi dữ liệu không như mong đợi.

Chứng chỉ thường không chứa khóa riêng, nhưng có thể chứa thông tin nhận diện như tên cá nhân, tổ chức, tên miền, địa chỉ email hoặc định danh thiết bị. Các thông tin này vẫn có thể nhạy cảm về quyền riêng tư và cần được xử lý, ghi log, lưu trữ theo chính sách phù hợp.

## 2. Phân biệt tiếp nhận, phân tích và xác minh tin cậy

Ba giai đoạn thường bị nhầm lẫn:

| Giai đoạn | Câu hỏi | Kết quả |
|---|---|---|
| Tiếp nhận và giải mã | Dữ liệu đến từ đâu và được biểu diễn theo định dạng nào? | Một luồng byte hoặc cấu trúc đầu vào được nhận diện |
| Phân tích cấu trúc | Dữ liệu có tạo thành cấu trúc chứng chỉ X.509 hợp lệ về cú pháp không? | Các trường và extension được đọc theo cấu trúc |
| Xác minh và đánh giá tin cậy | Chữ ký, đường dẫn, danh tính, thời hạn, trạng thái và chính sách có đạt yêu cầu không? | Chứng chỉ được chấp nhận hoặc từ chối cho một mục đích cụ thể |

Ví dụ, một chứng chỉ có thể được giải mã và phân tích thành công nhưng:

- Chữ ký của issuer không xác minh được.
- Đường dẫn không kết thúc ở trust anchor được chấp nhận.
- SAN không khớp với tên máy chủ cần kết nối.
- Chứng chỉ đã hết hạn hoặc bị thu hồi.
- Extended Key Usage không cho phép mục đích sử dụng dự kiến.

Ngược lại, việc một chứng chỉ được gửi qua một kết nối đã mã hóa cũng không có nghĩa chứng chỉ đó tự động đáng tin. Kênh vận chuyển và danh tính được mô tả trong chứng chỉ là hai đối tượng cần đánh giá riêng.

## 3. Tiếp nhận dữ liệu và nhận diện định dạng

Chứng chỉ X.509 thường được trao đổi ở dạng DER hoặc PEM:

- **DER (Distinguished Encoding Rules):** biểu diễn nhị phân của cấu trúc ASN.1. Chứng chỉ X.509 được mã hóa theo DER.
- **PEM (Privacy-Enhanced Mail):** dạng văn bản bao quanh dữ liệu DER đã mã hóa Base64 bằng các dòng đánh dấu, thường có nhãn `BEGIN CERTIFICATE` và `END CERTIFICATE`.

Ví dụ hình thức PEM:

~~~text
-----BEGIN CERTIFICATE-----
... dữ liệu Base64 ...
-----END CERTIFICATE-----
~~~

Phần minh họa không phải một chứng chỉ thực. Khi xử lý dữ liệu thật, hệ thống cần xác định rõ đầu vào mong đợi là một chứng chỉ DER, một khối PEM hay một tập hợp nhiều khối PEM.

### Kiểm soát đầu vào ngay từ ranh giới tiếp nhận

Trước khi giải mã hoặc phân tích:

1. Xác định nguồn, kênh tiếp nhận, người gửi và mục đích nhận chứng chỉ.
2. Giới hạn kích thước đầu vào và số lượng chứng chỉ trong một yêu cầu.
3. Xác định định dạng được phép; không đoán định dạng chỉ từ phần mở rộng tên tệp.
4. Từ chối dữ liệu bị cắt cụt, vượt giới hạn hoặc có cấu trúc bao ngoài không được hỗ trợ.
5. Không đưa dữ liệu chứng chỉ vào trình phân tích đối tượng tổng quát có thể khởi tạo đối tượng hoặc thực thi nội dung tùy ý.
6. Giữ dữ liệu gốc trong vùng cách ly nếu cần phục vụ điều tra, với quyền truy cập và thời hạn lưu giữ phù hợp.

Nếu chấp nhận PEM, chỉ xử lý đúng loại khối chứng chỉ mà quy trình yêu cầu. Một tệp PEM có thể chứa nhiều khối với nhãn khác nhau, chẳng hạn chứng chỉ, khóa riêng hoặc loại dữ liệu khác. Không được coi mọi khối PEM là chứng chỉ và tuyệt đối không vô tình nhập hoặc ghi log một khối khóa riêng trong quy trình chỉ dành cho chứng chỉ công khai.

### Một tệp có thể chứa nhiều chứng chỉ

Một tệp PEM có thể chứa nhiều chứng chỉ, chẳng hạn chứng chỉ cuối và các chứng chỉ CA trung gian. Thứ tự trong tệp không nên được coi là bằng chứng về đường dẫn tin cậy. Hãy phân tích từng chứng chỉ, giữ riêng từng cấu trúc và để bước xây dựng đường dẫn xác định quan hệ issuer phù hợp.

Nếu quy trình chỉ chấp nhận một chứng chỉ, hãy từ chối hoặc xử lý rõ ràng trường hợp có nhiều khối thay vì âm thầm chọn khối đầu tiên. Nếu quy trình chấp nhận một tập chứng chỉ, hãy giới hạn số lượng và kích thước tổng thể.

## 4. Phân tích DER và cấu trúc ASN.1 một cách an toàn

X.509 sử dụng ASN.1 để mô tả cấu trúc dữ liệu. DER quy định cách mã hóa các cấu trúc này thành byte. Bộ phân tích cần đọc các tag, độ dài, kiểu dữ liệu và cấu trúc lồng nhau theo đúng quy tắc.

Một chứng chỉ X.509 có cấu trúc khái quát:

~~~text
Certificate
    |
    +-- tbsCertificate
    |      +-- version
    |      +-- serialNumber
    |      +-- signature
    |      +-- issuer
    |      +-- validity
    |      +-- subject
    |      +-- subjectPublicKeyInfo
    |      +-- extensions (nếu có)
    |
    +-- signatureAlgorithm
    |
    +-- signatureValue
~~~

Đây là cấu trúc dữ liệu cần phân tích, chưa phải kết luận về độ tin cậy. Các trường bên trong có thể hợp lệ về cú pháp nhưng chứa giá trị không phù hợp với danh tính hoặc chính sách của hệ thống.

### Các kiểm tra cấu trúc cơ bản

- **Tag và kiểu dữ liệu:** trường phải có kiểu ASN.1 phù hợp với định nghĩa.
- **Độ dài:** giá trị độ dài phải nằm trong dữ liệu có sẵn, không vượt giới hạn và không gây tràn khi tính toán.
- **Cấu trúc lồng nhau:** độ sâu và số phần tử phải được giới hạn để tránh tiêu thụ tài nguyên quá mức.
- **DER canonical:** các trường phải tuân theo quy tắc biểu diễn DER, tránh cách mã hóa không chuẩn hoặc mơ hồ.
- **Trường bắt buộc:** cấu trúc phải có các thành phần bắt buộc theo phiên bản và hồ sơ chứng chỉ.
- **Trường không được phép lặp:** các cấu trúc và extension phải tuân theo quy tắc về số lần xuất hiện.
- **Tham số thuật toán:** định danh và tham số phải được diễn giải theo định nghĩa thuật toán tương ứng.
- **Dữ liệu thừa:** không âm thầm bỏ qua byte phía sau cấu trúc chứng chỉ nếu giao thức hoặc định dạng đầu vào không cho phép.

Một bộ phân tích tốt cần từ chối cấu trúc sai một cách có kiểm soát. Không nên cố “sửa” dữ liệu đầu vào rồi tiếp tục như thể chứng chỉ ban đầu hợp lệ. Nếu cần hỗ trợ định dạng tương thích, hãy xác định rõ phạm vi và chính sách thay vì nới lỏng bộ phân tích không giới hạn.

### Giới hạn tài nguyên

Dữ liệu được tạo có chủ đích có thể làm bộ phân tích tiêu thụ nhiều bộ nhớ hoặc thời gian. Cần đặt giới hạn:

- Kích thước tối đa của tệp hoặc thông điệp.
- Số chứng chỉ được nhận trong một lần.
- Độ sâu cấu trúc ASN.1.
- Số lượng và kích thước extension.
- Kích thước chuỗi, tên và giá trị dữ liệu.
- Thời gian xử lý hoặc ngân sách tài nguyên cho một yêu cầu.

Giới hạn phải phù hợp với hồ sơ chứng chỉ thực tế. Quá thấp có thể từ chối chứng chỉ hợp lệ; quá cao có thể tạo điều kiện cho tấn công từ chối dịch vụ.

## 5. Dùng bộ phân tích X.509 đã được kiểm chứng

Tự viết bộ giải mã ASN.1 hoặc bộ phân tích X.509 trong hệ thống sản xuất làm tăng đáng kể rủi ro. Một lỗi nhỏ trong xử lý độ dài, kiểu dữ liệu, tham số thuật toán hoặc extension có thể dẫn đến đọc sai dữ liệu, lỗi bộ nhớ hoặc hành vi không nhất quán giữa các thành phần.

Nên ưu tiên thư viện mật mã và X.509 được duy trì, có lịch sử sử dụng rộng rãi, có cập nhật bảo mật và có tài liệu rõ ràng về cách xử lý đầu vào không hợp lệ.

Khi lựa chọn và vận hành thư viện:

- Dùng phiên bản còn được hỗ trợ và cập nhật bản vá bảo mật.
- Bật chế độ phân tích nghiêm ngặt theo chuẩn và cấu hình phù hợp.
- Không bỏ qua lỗi parse hoặc chuyển lỗi thành cảnh báo rồi tiếp tục.
- Kiểm tra hành vi khi gặp trường không hỗ trợ, extension lỗi hoặc dữ liệu không chuẩn.
- Không cho phép thư viện tự động truy cập mạng khi chỉ cần phân tích dữ liệu.
- Đặt giới hạn kích thước và thời gian ở lớp tiếp nhận bên ngoài thư viện.
- Tách phiên bản thư viện và cấu hình phân tích khỏi chính sách quyết định tin cậy.

Không nên dùng một thông báo “parse thành công” của thư viện làm kết luận duy nhất. Ứng dụng vẫn phải thực hiện các bước kiểm tra danh tính, đường dẫn, thời hạn, mục đích và trạng thái theo yêu cầu nghiệp vụ.

## 6. Phân tích các trường chính của chứng chỉ

Sau khi cấu trúc được phân tích, hệ thống có thể đọc các trường để phục vụ bước xác minh và hiển thị. Mỗi trường vẫn là dữ liệu đến từ chứng chỉ chưa tin cậy.

| Trường | Nội dung cần đọc | Lưu ý khi xử lý |
|---|---|---|
| Version | Phiên bản cấu trúc chứng chỉ | Xác định trường và extension nào được phép |
| Serial Number | Số định danh do issuer cấp | Không dùng riêng serial làm bằng chứng tin cậy |
| Signature Algorithm | Thuật toán chữ ký issuer khai báo | Kiểm tra định danh và tham số theo chính sách |
| Issuer | Danh tính issuer được khai báo | Chưa chứng minh issuer thực sự đáng tin |
| Validity | Not Before và Not After | Diễn giải thời gian và múi giờ chính xác |
| Subject | Danh tính subject được khai báo | Có thể chứa tên không được xác minh hoặc dữ liệu gây nhầm lẫn |
| Subject Public Key Info | Thuật toán và khóa công khai của subject | Đánh giá loại khóa và tham số |
| Extensions | SAN, Key Usage, EKU, Basic Constraints, SKI, AKI và các trường khác | Xử lý theo loại, mức critical và chính sách |
| Signature Value | Chữ ký trên TBSCertificate | Cần khóa issuer phù hợp để xác minh |

### Subject và Issuer

Subject mô tả chủ thể mà chứng chỉ đại diện; Issuer mô tả tổ chức hoặc CA được khai báo là bên phát hành. Các tên này có thể được biểu diễn bằng nhiều loại thuộc tính và thứ tự khác nhau.

Không nên so sánh tên bằng cách lấy chuỗi hiển thị rồi kiểm tra bằng phép so sánh văn bản đơn giản. Cần dùng quy tắc so sánh tên phù hợp với X.509 và ngữ cảnh. Khi hiển thị cho người dùng, hãy giữ dạng biểu diễn an toàn và tránh coi chuỗi hiển thị là định danh đã được xác minh.

### Validity

Validity chứa thời điểm bắt đầu và kết thúc hiệu lực. Khi phân tích, cần xác nhận giá trị thời gian đúng định dạng, có thể biểu diễn và không bị cắt cụt. Bước xác minh sau đó so sánh với thời gian hiện tại theo chính sách và xử lý sai lệch đồng hồ.

Chỉ đọc được Not After không có nghĩa chứng chỉ còn hiệu lực. Hệ thống phải kiểm tra cả Not Before, Not After và trạng thái thu hồi.

### Subject Public Key Info

SPKI chứa định danh thuật toán và khóa công khai của chủ thể. Khi phân tích, cần kiểm tra cấu trúc, loại khóa, tham số và kích thước có nằm trong giới hạn hỗ trợ không. Một khóa có thể đúng cấu trúc nhưng quá yếu hoặc không được phép theo chính sách hiện tại.

Khóa công khai không phải khóa riêng. Quy trình chỉ tiếp nhận chứng chỉ không nên tìm, tạo hoặc xuất khóa riêng từ dữ liệu chứng chỉ.

## 7. Phân tích extension một cách thận trọng

Extension X.509 bổ sung thông tin về danh tính, mục đích sử dụng, giới hạn CA và các tham chiếu khác. Một extension thường có:

- OID xác định loại extension.
- Cờ critical cho biết extension có bắt buộc phải được hiểu để chấp nhận chứng chỉ hay không.
- Giá trị extension được mã hóa trong một OCTET STRING; nội dung bên trong thường có cấu trúc ASN.1 riêng theo định nghĩa extension.

Một số extension thường gặp:

| Extension | Vai trò | Lưu ý |
|---|---|---|
| Subject Alternative Name (SAN) | Chứa tên DNS, địa chỉ IP, email hoặc định danh khác | Dữ liệu cần được chuẩn hóa và so khớp theo loại tên |
| Key Usage | Giới hạn loại thao tác khóa | Không suy ra quyền chỉ từ tên subject |
| Extended Key Usage (EKU) | Chỉ định mục đích sử dụng rộng hơn | Phải phù hợp với ngữ cảnh xác thực |
| Basic Constraints | Xác định chứng chỉ có đại diện CA hay không và giới hạn đường dẫn | Quan trọng khi đánh giá CA trung gian |
| Subject Key Identifier (SKI) | Nhận diện khóa công khai của subject | Là định danh, không phải bằng chứng tin cậy |
| Authority Key Identifier (AKI) | Hỗ trợ nhận diện khóa của issuer | Không thay thế xác minh chữ ký |
| Authority Information Access (AIA) | Có thể chứa thông tin truy cập dịch vụ issuer hoặc trạng thái | URI bên trong là dữ liệu chưa tin cậy |
| CRL Distribution Points | Có thể chứa vị trí lấy thông tin thu hồi | Không tự động truy cập URI tùy ý |

### Extension critical và non-critical

Cờ critical ảnh hưởng đến quyết định xử lý. Nếu một extension được đánh dấu critical mà bên xác thực không hiểu hoặc không thể xử lý theo chuẩn, chứng chỉ phải bị từ chối cho mục đích xác minh tương ứng. Bỏ qua extension critical có thể khiến hệ thống bỏ qua một ràng buộc quan trọng.

Extension non-critical không nhất thiết phải được mọi ứng dụng sử dụng, nhưng vẫn cần phân tích an toàn nếu ứng dụng đọc hoặc hiển thị nó. Không nên giả định giá trị extension non-critical là đáng tin hoặc vô hại.

Nếu extension bị lỗi cấu trúc, xuất hiện lặp trái quy tắc hoặc có giá trị không thể diễn giải theo định nghĩa, hãy từ chối theo chính sách. Không âm thầm bỏ qua lỗi rồi tiếp tục như thể chứng chỉ không có extension đó.

## 8. Xử lý SAN và dữ liệu văn bản không an toàn

SAN có thể chứa nhiều loại định danh. Một chứng chỉ có thể chứa tên DNS, địa chỉ IP, địa chỉ email hoặc các dạng tên khác. Hệ thống cần đọc đúng kiểu và so khớp theo quy tắc dành cho từng loại.

Các lỗi thường gặp:

- Coi mọi giá trị SAN là tên DNS.
- So sánh tên miền không theo quy tắc chuẩn hóa phù hợp.
- Hiển thị ký tự điều khiển hoặc chuỗi Unicode gây nhầm lẫn.
- Dùng chuỗi subject/SAN làm đường dẫn tệp, tên lệnh hoặc truy vấn mà không kiểm tra.
- Ghi toàn bộ danh tính vào log dù không cần thiết.

Khi hiển thị dữ liệu chứng chỉ:

- Mã hóa đầu ra theo ngữ cảnh giao diện để ký tự đặc biệt không trở thành nội dung thực thi.
- Hiển thị loại tên bên cạnh giá trị để tránh nhầm DNS với email hoặc URI.
- Có cách biểu diễn rõ ràng cho tên Unicode và dạng chuẩn hóa được sử dụng khi so khớp.
- Không nối trực tiếp giá trị chứng chỉ vào lệnh, truy vấn hoặc đường dẫn.
- Giới hạn độ dài hiển thị và cho phép xem chi tiết theo quyền phù hợp.

Chứng chỉ có thể chứa tên hợp lệ về cú pháp nhưng không thuộc đối tượng mà ứng dụng đang cần xác thực. Bước so khớp danh tính phải so sánh với tên hoặc định danh dự kiến từ một nguồn độc lập, không lấy chính giá trị trong chứng chỉ làm chuẩn so sánh.

## 9. Không tự động truy cập URL trong chứng chỉ

Một số extension như AIA và CRL Distribution Points có thể chứa URI tham chiếu đến dịch vụ issuer hoặc nơi công bố thông tin thu hồi. URI đó do bên phát hành chứng chỉ cung cấp và phải được coi là dữ liệu chưa tin cậy.

Nếu hệ thống tự động truy cập mọi URI trong chứng chỉ, nó có thể trở thành một điểm truy cập mạng ngoài ý muốn. Một chứng chỉ độc hại có thể đưa vào địa chỉ nội bộ, địa chỉ loopback, địa chỉ link-local hoặc một máy chủ không được phép. Việc tự động tải tài nguyên có thể gây rủi ro SSRF, truy cập mạng nội bộ hoặc tiêu thụ tài nguyên.

Nếu cần tải AIA hoặc CRL:

1. Chỉ bật chức năng tải khi quy trình xác minh thực sự cần.
2. Áp dụng chính sách outbound riêng cho dịch vụ xác minh.
3. Giới hạn giao thức, đích đến, chuyển hướng, kích thước phản hồi và thời gian chờ.
4. Chặn truy cập đến các dải địa chỉ nội bộ hoặc đích không được phép theo chính sách.
5. Không gửi thông tin xác thực của người dùng hoặc dịch vụ tới URI lấy từ chứng chỉ.
6. Kiểm tra dữ liệu nhận được bằng bộ phân tích phù hợp trước khi sử dụng.
7. Ghi nhận nguồn và kết quả tải mà không để URI điều khiển hành vi mạng ngoài phạm vi.

Không nên tải URI chỉ để “xem chứng chỉ nói gì”. Phân tích cấu trúc có thể được thực hiện ngoại tuyến; việc truy cập mạng là một quyết định riêng có kiểm soát.

## 10. Phân tích chứng chỉ không phải xây dựng đường dẫn tin cậy

Sau khi phân tích, hệ thống có thể đọc Issuer, Subject, AKI, SKI và chữ ký. Những thông tin này hỗ trợ xây dựng đường dẫn, nhưng chưa chứng minh đường dẫn hợp lệ.

Một bước xác minh đường dẫn cần:

- Tìm chứng chỉ issuer phù hợp dựa trên thông tin tên và định danh khóa.
- Xác minh chữ ký của từng chứng chỉ bằng khóa công khai issuer tương ứng.
- Kiểm tra Basic Constraints và quyền phát hành của CA trung gian.
- Kiểm tra giới hạn đường dẫn, Name Constraints và Certificate Policies nếu áp dụng.
- Kiểm tra thời hạn và trạng thái thu hồi của các chứng chỉ trong đường dẫn theo chính sách.
- Kết thúc ở trust anchor đã được cấu hình và chấp nhận độc lập.

Không nên tin một chứng chỉ chỉ vì nó tự ký, vì subject và issuer giống nhau hoặc vì AKI khớp SKI của một chứng chỉ khác. Đường dẫn cần được đánh giá như một chuỗi bằng chứng và chính sách hoàn chỉnh.

## 11. Kiểm tra chữ ký và thuật toán sau khi phân tích

Khi cấu trúc đã được phân tích, bước xác minh chữ ký kiểm tra chữ ký trên TBSCertificate bằng khóa công khai của issuer phù hợp. Cần phân biệt:

- Chữ ký issuer trên chứng chỉ: bảo vệ nội dung chứng chỉ do issuer ký.
- Chữ ký hoặc bằng chứng của chủ thể trong giao thức xác thực: chứng minh phía kết nối kiểm soát khóa riêng tương ứng.

Một chữ ký chứng chỉ có thể xác minh đúng về mặt toán học nhưng vẫn không tạo ra niềm tin nếu khóa issuer không thuộc đường dẫn được chấp nhận. Ngoài ra, thuật toán chữ ký và tham số phải đáp ứng chính sách; chữ ký đúng với thuật toán yếu hoặc không được phép vẫn có thể bị từ chối.

Không nên tự viết thuật toán mật mã hoặc tự diễn giải tham số chữ ký nếu đã có thư viện chuẩn được duy trì. Hãy dùng cơ chế xác minh đã được kiểm chứng và áp dụng chính sách thuật toán nhất quán.

## 12. Lỗi thường gặp khi tiếp nhận và phân tích chứng chỉ

| Anti-pattern | Rủi ro | Cách xử lý |
|---|---|---|
| Tin chứng chỉ vì nó đến từ một máy chủ có TLS | Kênh truyền không chứng minh danh tính trong chứng chỉ đầu vào | Xác minh chứng chỉ theo mục đích và trust store riêng |
| Coi parse thành công là chứng chỉ đáng tin | Bỏ qua chữ ký, danh tính, thời hạn và thu hồi | Tách parse khỏi validation và trust decision |
| Phân tích ASN.1 bằng mã tự viết chưa kiểm chứng | Lỗi độ dài, tràn, đệ quy hoặc diễn giải sai | Dùng thư viện X.509 được duy trì và giới hạn tài nguyên |
| Không giới hạn kích thước hoặc số chứng chỉ | Tấn công từ chối dịch vụ | Giới hạn đầu vào, số lượng, độ sâu và thời gian |
| Chấp nhận dữ liệu DER sai chuẩn rồi chuẩn hóa âm thầm | Có thể tạo cách diễn giải khác nhau giữa các thành phần | Dùng chế độ phân tích nghiêm ngặt và từ chối dữ liệu không hợp lệ |
| Chọn khối PEM đầu tiên mà không kiểm tra nhãn | Có thể đọc sai loại dữ liệu hoặc bỏ qua chứng chỉ cần thiết | Chỉ chấp nhận loại khối và số lượng theo hợp đồng |
| Coi thứ tự chứng chỉ trong tệp là chuỗi tin cậy | Chọn sai issuer hoặc bỏ qua chứng chỉ cần kiểm tra | Xây dựng đường dẫn theo quy tắc PKI |
| Hiển thị trực tiếp tên hoặc extension | Ký tự đặc biệt có thể gây giả mạo giao diện hoặc log | Escape theo ngữ cảnh và giới hạn đầu ra |
| Tự động tải mọi URI trong AIA/CDP | SSRF và truy cập mạng ngoài ý muốn | Tách tải mạng thành chức năng có kiểm soát |
| Bỏ qua extension critical không hiểu | Bỏ qua ràng buộc bắt buộc | Từ chối nếu không thể xử lý extension critical |
| Ghi toàn bộ dữ liệu thô vào log | Tăng rủi ro lộ thông tin và làm log khó kiểm soát | Ghi fingerprint, serial, nguồn và lỗi cần thiết |
| Tiếp tục sau lỗi parse | Dữ liệu không xác định có thể đi vào bước tin cậy | Dừng quy trình và ghi nhận lỗi rõ ràng |

## 13. Quy trình xử lý mẫu từ đầu đến cuối

Một quy trình tham khảo có thể được tổ chức như sau:

~~~text
Nhận dữ liệu từ nguồn bên ngoài
             |
             v
Kiểm tra nguồn, kích thước, số lượng
             |
             v
Nhận diện PEM hoặc DER được phép
             |
             v
Giải mã và phân tích ASN.1/X.509
             |
       +-----+------+
       |            |
     Lỗi            Thành công
       |            |
       v            v
Từ chối và ghi    Đọc trường và
lỗi an toàn       extension cần thiết
                    |
                    v
              Kiểm tra cú pháp,
              giới hạn và critical
                    |
                    v
              Xây dựng đường dẫn
              và xác minh chữ ký
                    |
                    v
              Kiểm tra danh tính,
              thời hạn, thu hồi,
              mục đích và chính sách
                    |
              +-----+------+
              |            |
            Từ chối       Chấp nhận
              |            |
              v            v
          Ghi lý do      Sử dụng chứng chỉ
          và kết quả     cho đúng mục đích
~~~

Các bước trong sơ đồ có thể được thực hiện bởi nhiều thành phần, nhưng ranh giới giữa phân tích và quyết định tin cậy cần rõ ràng. Nếu bước nào thất bại, hệ thống phải dừng hoặc chuyển sang trạng thái xử lý lỗi đã được định nghĩa; không tự động bỏ qua kiểm tra để tiếp tục.

## 14. Thông tin cần lưu và cách ghi log an toàn

Để điều tra và quản lý vòng đời, hệ thống có thể lưu metadata của chứng chỉ:

| Thông tin | Mục đích |
|---|---|
| Fingerprint của chứng chỉ | Nhận diện chính xác một bản chứng chỉ |
| Serial và Issuer | Hỗ trợ đối chiếu với CA và trạng thái thu hồi |
| Subject và SAN cần thiết | Xác định danh tính được khai báo |
| Thời hạn | Theo dõi ngày bắt đầu và kết thúc hiệu lực |
| Thuật toán và loại khóa | Đánh giá theo chính sách mật mã |
| Nguồn tiếp nhận | Biết chứng chỉ đến từ đâu và trong ngữ cảnh nào |
| Kết quả parse và validation | Phân biệt lỗi cấu trúc với lỗi tin cậy |
| Lý do từ chối | Hỗ trợ xử lý và kiểm toán |

Không cần ghi toàn bộ nội dung chứng chỉ trong mọi log. Nếu cần lưu bản gốc để phục vụ điều tra, hãy lưu ở kho có quyền truy cập, thời hạn lưu giữ và kiểm soát toàn vẹn phù hợp. Không ghi khóa riêng, bí mật xác thực hoặc dữ liệu không liên quan vào log.

Lý do từ chối nên đủ cụ thể để hỗ trợ vận hành, chẳng hạn “không khớp tên máy chủ”, “chữ ký issuer không hợp lệ” hoặc “extension critical không được hỗ trợ”. Tránh ghi thông tin nhạy cảm hoặc dữ liệu đầu vào dài không giới hạn vào thông báo lỗi.

## 15. Checklist tiếp nhận chứng chỉ từ nguồn chưa tin cậy

- [ ] Xác định nguồn, mục đích và định dạng đầu vào được phép.
- [ ] Giới hạn kích thước, số lượng chứng chỉ, độ sâu và thời gian phân tích.
- [ ] Chỉ giải mã các loại khối PEM hoặc DER được quy trình chấp nhận.
- [ ] Không coi khối khóa riêng hoặc loại dữ liệu khác là chứng chỉ.
- [ ] Dùng bộ phân tích X.509 được duy trì và cấu hình nghiêm ngặt.
- [ ] Kiểm tra cấu trúc ASN.1, độ dài, kiểu dữ liệu và DER canonical.
- [ ] Từ chối dữ liệu bị cắt cụt, sai cấu trúc hoặc có byte thừa ngoài hợp đồng.
- [ ] Đọc Subject, Issuer, Validity, SPKI và extension theo đúng kiểu.
- [ ] Xử lý extension critical theo yêu cầu; không bỏ qua extension không hiểu.
- [ ] Escape dữ liệu tên và extension khi hiển thị hoặc ghi log.
- [ ] Không tự động truy cập URI AIA/CDP nếu chưa có chính sách mạng riêng.
- [ ] Tách kết quả parse khỏi xác minh chữ ký và quyết định tin cậy.
- [ ] Xây dựng đường dẫn tới trust anchor được chấp nhận.
- [ ] Kiểm tra danh tính, thời hạn, trạng thái thu hồi, thuật toán và mục đích sử dụng.
- [ ] Ghi nhận nguồn, fingerprint, kết quả và lý do từ chối một cách an toàn.

Tiếp nhận và phân tích chứng chỉ từ nguồn chưa tin cậy là bước đầu của quá trình xác minh, không phải bước xác nhận niềm tin. Một quy trình vững chắc giới hạn dữ liệu đầu vào, phân tích theo chuẩn bằng thành phần được duy trì, xử lý mọi trường và extension như dữ liệu chưa tin cậy, rồi mới chuyển sang xác minh chữ ký, đường dẫn, danh tính và chính sách. Cách tách lớp này giúp tránh việc một chứng chỉ có cấu trúc đọc được bị nhầm thành chứng chỉ đã được xác thực.
