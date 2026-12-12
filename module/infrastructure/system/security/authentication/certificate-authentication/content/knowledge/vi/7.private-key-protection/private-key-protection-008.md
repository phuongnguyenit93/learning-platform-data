# Khác biệt giữa khóa riêng PKCS#8, PKCS#1 và tệp chứng chỉ X.509

Trong PKI, khóa riêng, khóa công khai và chứng chỉ số thường được lưu thành các tệp riêng. Các tệp có thể đều dùng định dạng PEM hoặc DER, nhưng nội dung và vai trò của chúng khác nhau. Đặc biệt, **PKCS#1** và **PKCS#8** là các cấu trúc biểu diễn khóa riêng, còn **chứng chỉ X.509** là một đối tượng chứng nhận danh tính gắn với khóa công khai. Nhầm lẫn các loại tệp này có thể dẫn đến phân phối nhầm bí mật, cấu hình sai hoặc không thể xác thực chứng chỉ.

Bài học tập trung vào bảo vệ khóa riêng trong xác thực bằng chứng chỉ số. Các khái niệm và nguyên tắc áp dụng cho PKI nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt vai trò trước khi xem định dạng

Một hệ thống chứng chỉ thường có ba thành phần cần phân biệt:

- **Khóa riêng (private key):** bí mật được chủ thể kiểm soát và sử dụng để tạo chữ ký số hoặc thực hiện thao tác mật mã phù hợp. Khóa riêng phải được bảo vệ khỏi truy cập trái phép.
- **Khóa công khai (public key):** có thể được chia sẻ để bên khác xác minh chữ ký hoặc thực hiện thao tác mật mã được thiết kế tương ứng.
- **Chứng chỉ X.509:** dữ liệu do tổ chức phát hành chứng chỉ ký, liên kết thông tin nhận diện chủ thể với khóa công khai và các thuộc tính như thời hạn, mục đích sử dụng và tổ chức phát hành.

PKCS#1 và PKCS#8 có thể chứa dữ liệu khóa riêng. Chứng chỉ X.509 chứa khóa công khai trong phần `SubjectPublicKeyInfo`, không chứa khóa riêng của chủ thể. Việc một tệp chứng chỉ và một tệp khóa riêng được lưu cạnh nhau không làm chúng trở thành cùng một loại dữ liệu.

## 2. PKCS#1: cấu trúc khóa riêng RSA

PKCS#1 là tiêu chuẩn dành cho mật mã RSA. Khi nói về tệp khóa riêng PKCS#1, ta thường nói đến cấu trúc ASN.1 `RSAPrivateKey`. Cấu trúc này biểu diễn trực tiếp các thành phần toán học của khóa RSA, gồm:

- `modulus` (n): mô-đun RSA.
- `publicExponent` (e): số mũ công khai.
- `privateExponent` (d): số mũ riêng.
- `prime1` (p) và `prime2` (q): hai thừa số nguyên tố bí mật.
- `exponent1`, `exponent2` và `coefficient`: các giá trị hỗ trợ tối ưu phép tính RSA bằng định lý số dư Trung Hoa (CRT).

Các trường bí mật như `privateExponent`, `prime1` và `prime2` phải được bảo vệ. Ai có thể lấy được đầy đủ khóa riêng RSA có thể tạo chữ ký hoặc thực hiện các thao tác riêng tư khác mà khóa cho phép.

Một tệp PEM chứa khóa riêng RSA theo cấu trúc PKCS#1 thường có nhãn PEM `RSA PRIVATE KEY`. Phần thân chứa dữ liệu khóa được biểu diễn bằng Base64.

Nhãn `RSA PRIVATE KEY` là dấu hiệu quen thuộc của cấu trúc `RSAPrivateKey`. PKCS#1 gắn với RSA; nó không phải định dạng bao bọc chung cho mọi thuật toán khóa công khai. Khóa EC hoặc EdDSA không trở thành khóa PKCS#1 chỉ vì được lưu trong tệp PEM.

## 3. PKCS#8: cấu trúc bao bọc khóa riêng tổng quát

PKCS#8 được thiết kế để biểu diễn khóa riêng theo cách không phụ thuộc một thuật toán cụ thể. Cấu trúc `PrivateKeyInfo` (được định nghĩa trong RFC 5208) chứa:

- Phiên bản cấu trúc.
- `privateKeyAlgorithm`: định danh thuật toán và các tham số liên quan.
- `privateKey`: một trường OCTET STRING chứa dữ liệu khóa riêng được mã hóa theo thuật toán tương ứng.
- Các thuộc tính tùy chọn nếu có.

Nhờ có `privateKeyAlgorithm`, PKCS#8 có thể bao bọc dữ liệu khóa riêng RSA, EC hoặc các thuật toán khóa công khai khác được định nghĩa theo quy tắc tương ứng. Ví dụ, phần dữ liệu khóa RSA bên trong PKCS#8 vẫn có thể mang cấu trúc PKCS#1 `RSAPrivateKey`; PKCS#8 cung cấp lớp bao bọc tổng quát để nhận diện thuật toán.

Một cấu trúc mở rộng kế tiếp được mô tả trong RFC 5958 với tên `OneAsymmetricKey`. Cấu trúc này kế thừa mô hình bao bọc khóa và có thể mang thêm khóa công khai tương ứng. Vì vậy, khi đọc tài liệu hoặc công cụ, có thể gặp thuật ngữ `PrivateKeyInfo` và `OneAsymmetricKey` trong các phiên bản định dạng liên quan.

Tệp PEM chứa PKCS#8 không mã hóa thường có nhãn PEM `PRIVATE KEY`. Phần thân chứa cấu trúc PKCS#8 được biểu diễn bằng Base64.

Nhãn `PRIVATE KEY` thường chỉ cấu trúc PKCS#8 không mã hóa. Từ “không mã hóa” ở đây nói về lớp lưu trữ của cấu trúc PKCS#8: nội dung khóa riêng có thể được giải mã trực tiếp từ tệp mà không cần mật khẩu. Base64 trong PEM chỉ là cách biểu diễn dữ liệu nhị phân thành văn bản; nó không bảo vệ bí mật.

## 4. PKCS#8 mã hóa: bảo vệ khóa riêng khi lưu trữ

PKCS#8 cũng định nghĩa cách bao bọc khóa riêng đã được mã hóa, thường được gọi là `EncryptedPrivateKeyInfo`. Cấu trúc này chứa thuật toán mã hóa và dữ liệu khóa đã mã hóa. Khi mở tệp, bên sử dụng cần cung cấp mật khẩu hoặc bí mật phù hợp để dẫn xuất khóa giải mã theo cơ chế được cấu hình.

Tệp PEM PKCS#8 mã hóa thường có nhãn PEM `ENCRYPTED PRIVATE KEY`. Phần thân chứa dữ liệu khóa đã mã hóa, được biểu diễn bằng Base64.

Việc mã hóa tệp khóa riêng giúp giảm rủi ro nếu bản sao tệp bị lấy cắp. Tuy nhiên, hiệu quả bảo vệ phụ thuộc vào nhiều yếu tố:

- Mật khẩu đủ mạnh và khó đoán.
- Cơ chế dẫn xuất khóa từ mật khẩu có tham số phù hợp, làm tăng chi phí thử đoán mật khẩu.
- Thuật toán mã hóa và chế độ bảo vệ đáp ứng yêu cầu an toàn hiện hành.
- Mật khẩu được lưu trữ và phân phối an toàn, tách khỏi tệp khóa được bảo vệ.
- Quy trình mở khóa, sử dụng, sao lưu và thu hồi có kiểm soát.

Nếu mật khẩu được lưu ngay cạnh tệp khóa hoặc được ghi vào log, việc mã hóa tệp có thể không mang lại mức bảo vệ mong muốn. Mật khẩu yếu cũng khiến kẻ tấn công có thể thử đoán ngoại tuyến sau khi lấy được tệp. Do đó, mã hóa PKCS#8 là một lớp bảo vệ khi lưu trữ, không thay thế quản lý quyền truy cập và bảo vệ khóa trong quá trình sử dụng.

## 5. Chứng chỉ X.509: dữ liệu chứng nhận khóa công khai

Chứng chỉ X.509 có cấu trúc ASN.1 `Certificate`, gồm phần nội dung được ký (`tbsCertificate`), thuật toán chữ ký và giá trị chữ ký. Trong phần nội dung được ký có các trường như:

- `Issuer`: tổ chức hoặc chủ thể phát hành chứng chỉ.
- `Subject`: chủ thể mà chứng chỉ mô tả.
- `Validity`: thời điểm bắt đầu và kết thúc hiệu lực.
- `SubjectPublicKeyInfo`: thuật toán và khóa công khai của chủ thể.
- Các phần mở rộng như Subject Alternative Name, Key Usage, Extended Key Usage và Basic Constraints khi được sử dụng.

Chữ ký của CA bảo vệ tính toàn vẹn của thông tin chứng chỉ và thể hiện việc CA đã phát hành chứng chỉ theo chính sách của mình. Chứng chỉ không mang khóa riêng của subject. Khóa riêng tương ứng được chủ thể giữ và dùng để chứng minh quyền kiểm soát khóa, chẳng hạn ký dữ liệu bắt tay trong một giao thức xác thực.

Tệp PEM chứa chứng chỉ X.509 thường có nhãn:

```text
-----BEGIN CERTIFICATE-----
... dữ liệu chứng chỉ X.509 được mã hóa Base64 ...
-----END CERTIFICATE-----
```

Chứng chỉ X.509 thường được chia sẻ cho bên cần xác minh. Việc chia sẻ chứng chỉ công khai không làm lộ khóa riêng, miễn là khóa riêng được lưu và quản lý riêng. Tuy vậy, chứng chỉ có thể chứa thông tin nhận diện hoặc cấu trúc nội bộ mà tổ chức cần cân nhắc khi công bố rộng rãi.

## 6. So sánh PKCS#1, PKCS#8 và X.509

| Tiêu chí | PKCS#1 | PKCS#8 | Chứng chỉ X.509 |
| --- | --- | --- | --- |
| Vai trò | Biểu diễn khóa RSA | Bao bọc khóa riêng theo cách tổng quát | Chứng nhận danh tính gắn với khóa công khai |
| Dữ liệu khóa riêng | Có, trong cấu trúc `RSAPrivateKey` | Có, trong trường `privateKey` | Không |
| Dữ liệu khóa công khai | Có thể suy ra từ các thành phần RSA; cấu trúc khóa riêng cũng chứa số mũ công khai | Có thuật toán và dữ liệu khóa riêng; phiên bản mở rộng có thể chứa khóa công khai | Có trong `SubjectPublicKeyInfo` |
| Phạm vi thuật toán | RSA | Tổng quát, tùy định danh thuật toán và cấu trúc khóa bên trong | Thuật toán khóa công khai được chứng chỉ hỗ trợ |
| Có thể mã hóa khi lưu? | Có thể được bảo vệ bằng cơ chế bao bọc bên ngoài hoặc định dạng mã hóa tương thích | Có cấu trúc `EncryptedPrivateKeyInfo` dành cho khóa riêng mã hóa | Chứng chỉ không cần giữ bí mật khóa riêng; có thể được đóng gói trong container bảo vệ vì lý do phân phối |
| Nhãn PEM thường gặp | `RSA PRIVATE KEY` | `PRIVATE KEY` hoặc `ENCRYPTED PRIVATE KEY` | `CERTIFICATE` |
| Mức độ bí mật | Bí mật cao | Bí mật cao nếu chứa khóa riêng | Thông thường là dữ liệu công khai |

Điểm cần nhớ là PEM và DER mô tả cách mã hóa/đóng gói dữ liệu, không tự xác định vai trò bảo mật của nội dung. PKCS#1, PKCS#8 và X.509 mô tả các cấu trúc dữ liệu khác nhau. Một tệp có phần mở rộng `.pem` có thể chứa chứng chỉ, khóa riêng, khóa công khai hoặc một chuỗi chứng chỉ; cần nhận diện cấu trúc thực tế.

## 7. Nhận diện tệp qua nhãn PEM và nội dung

Các nhãn PEM thường giúp nhận biết loại dữ liệu:

| Nhãn bắt đầu | Cấu trúc thường gặp | Cách hiểu |
| --- | --- | --- |
| `BEGIN RSA PRIVATE KEY` | PKCS#1 `RSAPrivateKey` | Khóa riêng RSA; xem là bí mật |
| `BEGIN PRIVATE KEY` | PKCS#8 `PrivateKeyInfo` | Khóa riêng tổng quát không mã hóa; xem là bí mật |
| `BEGIN ENCRYPTED PRIVATE KEY` | PKCS#8 `EncryptedPrivateKeyInfo` | Khóa riêng được mã hóa; vẫn là dữ liệu bí mật cần bảo vệ |
| `BEGIN CERTIFICATE` | Chứng chỉ X.509 | Dữ liệu chứng chỉ và khóa công khai; thông thường có thể chia sẻ |
| `BEGIN PUBLIC KEY` | Cấu trúc khóa công khai tổng quát, thường là SubjectPublicKeyInfo | Khóa công khai; không phải khóa riêng |

Nhãn là dấu hiệu hữu ích, nhưng không nên chỉ dựa vào tên tệp hoặc phần mở rộng. Có thể gặp tệp có đuôi `.key`, `.pem`, `.der`, `.crt` hoặc `.cer` với quy ước khác nhau giữa tổ chức và công cụ. DER là mã hóa nhị phân; PEM thường là dữ liệu DER được Base64 và đặt giữa các dòng đánh dấu. Muốn biết chính xác, cần dùng công cụ phân tích định dạng chứng chỉ/khóa đáng tin cậy và kiểm tra kiểu cấu trúc, thuật toán cùng nội dung.

Ví dụ, hai tệp đều có đuôi `.pem` có thể có vai trò hoàn toàn khác nhau:

```text
service-key.pem       -> có thể chứa khóa riêng PKCS#8
service-cert.pem      -> có thể chứa chứng chỉ X.509
```

Tên tệp trong ví dụ chỉ là quy ước đặt tên, không phải bằng chứng về nội dung. Cần kiểm tra nhãn PEM hoặc phân tích cấu trúc thực tế trước khi sử dụng.

## 8. Cách xác nhận chứng chỉ khớp với khóa riêng

Một chứng chỉ và một khóa riêng thường được phân phối thành hai tệp. Để xác nhận chúng thuộc cùng một cặp khóa, hãy so sánh khóa công khai tương ứng:

1. Đọc khóa công khai từ `SubjectPublicKeyInfo` trong chứng chỉ.
2. Từ khóa riêng, tính hoặc trích xuất khóa công khai tương ứng theo thuật toán.
3. So sánh biểu diễn khóa công khai theo cách chuẩn hóa phù hợp, hoặc so sánh dấu vân tay của dữ liệu khóa công khai.
4. Chỉ kết luận khớp khi các giá trị khóa công khai tương ứng giống nhau.

Một phép thử ký và xác minh bằng dữ liệu thử nghiệm cũng có thể xác nhận khả năng sử dụng cặp khóa: tạo chữ ký bằng khóa riêng rồi xác minh bằng khóa công khai trong chứng chỉ. Dữ liệu thử nghiệm phải không nhạy cảm và quy trình cần tránh ghi lộ khóa riêng hoặc thông tin bí mật.

Không nên chỉ so sánh tên tệp, tên chủ thể hoặc tên miền để kết luận chứng chỉ khớp với khóa riêng. Một chủ thể có thể có nhiều cặp khóa và nhiều chứng chỉ theo thời gian; tên giống nhau không chứng minh chúng dùng cùng một khóa.

## 9. Các container có thể chứa nhiều loại dữ liệu

Ngoài các cấu trúc trên, có thể gặp định dạng container như PKCS#12. Container này có thể đóng gói chứng chỉ, khóa riêng và chuỗi chứng chỉ liên quan trong cùng một gói, thường có cơ chế bảo vệ bằng mật khẩu. Vì vậy, một tệp PKCS#12 không đồng nghĩa với một chứng chỉ X.509 đơn lẻ hoặc một tệp PKCS#8 đơn lẻ.

Khi nhập hoặc xuất container, cần xác định rõ thành phần nào được chứa trong đó, khóa riêng có được mã hóa hay không, mật khẩu được quản lý ra sao và ai có quyền trích xuất. Sau khi giải nén, khóa riêng vẫn phải được bảo vệ như một bí mật có giá trị cao.

## 10. Bảo vệ khóa riêng trong lưu trữ và sử dụng

Dù khóa riêng được lưu theo PKCS#1 hay PKCS#8, nguyên tắc bảo vệ vẫn tương tự:

- **Giới hạn quyền truy cập:** chỉ chủ thể và thành phần thực sự cần sử dụng khóa mới được quyền truy cập. Quyền đọc tệp khóa riêng cần được giới hạn chặt.
- **Mã hóa khi lưu trữ:** sử dụng PKCS#8 mã hóa hoặc cơ chế bảo vệ tương đương khi phù hợp; quản lý mật khẩu hoặc khóa bảo vệ tách biệt.
- **Ưu tiên vùng bảo vệ khóa:** với khóa có mức độ quan trọng cao, cân nhắc thiết bị bảo vệ khóa hoặc môi trường thực thi có kiểm soát, nơi thao tác ký có thể diễn ra mà khóa riêng không cần xuất ra dạng tệp thông thường.
- **Không đưa khóa vào nơi công khai:** không lưu khóa riêng trong kho mã nguồn, thư mục chia sẻ rộng, vé hỗ trợ, log, email hoặc tài liệu hướng dẫn.
- **Sao lưu có kiểm soát:** mã hóa bản sao, giới hạn người khôi phục, kiểm tra khả năng phục hồi và lưu vết truy cập.
- **Quản lý vòng đời:** ghi nhận chủ sở hữu, mục đích, thời điểm tạo, thời điểm thay khóa, nơi lưu và quy trình thu hồi chứng chỉ khi khóa bị lộ.
- **Không chia sẻ khóa riêng để phân phối chứng chỉ:** bên khác thường chỉ cần chứng chỉ và chuỗi công khai; không cần nhận khóa riêng của chủ thể.

Mã hóa tệp không bảo vệ khóa khi một thành phần đã mở khóa và sử dụng nó. Vì vậy, cần kiểm soát cả môi trường chạy, quyền của tiến trình, bộ nhớ, thiết bị đầu cuối và quy trình xử lý sau khi sử dụng.

## 11. Lỗi thường gặp và cách xử lý

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gửi tệp `PRIVATE KEY` cho đối tác thay vì chứng chỉ | Làm lộ bí mật có thể dùng để giả mạo chủ thể | Chỉ phân phối chứng chỉ và chuỗi công khai; giữ khóa riêng tại chủ thể |
| Coi `BEGIN PRIVATE KEY` là chứng chỉ | Chọn sai loại dữ liệu khi cấu hình xác thực | Nhận diện nhãn và cấu trúc: PKCS#8 là khóa riêng, X.509 là chứng chỉ |
| Coi mọi tệp PEM đều là văn bản công khai | Có thể công bố khóa riêng qua kho lưu trữ hoặc log | Kiểm tra nhãn và nội dung trước khi chia sẻ |
| Cho rằng Base64 bảo vệ khóa | Base64 chỉ chuyển dữ liệu nhị phân thành văn bản | Dùng mã hóa thực sự và kiểm soát quyền truy cập |
| Cho rằng PKCS#1 dùng được cho mọi thuật toán | PKCS#1 tập trung vào RSA | Dùng cấu trúc tổng quát như PKCS#8 khi cần hỗ trợ thuật toán khác |
| Gia hạn chứng chỉ nhưng không thay khóa bị lộ | Khóa cũ vẫn có thể bị lạm dụng | Tạo cặp khóa mới, cấp chứng chỉ mới và thu hồi chứng chỉ cũ theo chính sách |
| Ghép chứng chỉ với khóa chỉ dựa trên tên | Có thể chọn nhầm cặp khóa | So sánh khóa công khai tương ứng hoặc kiểm tra ký/xác minh |
| Lưu mật khẩu cạnh tệp khóa mã hóa | Kẻ lấy được cả hai có thể mở khóa | Tách biệt và kiểm soát nơi lưu bí mật bảo vệ |

## 12. Các trường hợp kiểm thử và rà soát nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Tệp có nhãn `RSA PRIVATE KEY` | Được nhận diện là khóa riêng RSA theo cấu trúc PKCS#1 |
| Tệp có nhãn `PRIVATE KEY` | Được nhận diện là khóa riêng PKCS#8 không mã hóa |
| Tệp có nhãn `ENCRYPTED PRIVATE KEY` | Được nhận diện là khóa riêng PKCS#8 mã hóa và cần bí mật giải mã |
| Tệp có nhãn `CERTIFICATE` | Được phân tích như chứng chỉ X.509, không phải khóa riêng |
| Khóa riêng và chứng chỉ thuộc cùng cặp khóa | Khóa công khai trích xuất được từ hai nguồn khớp nhau |
| Khóa riêng không tương ứng với khóa công khai trong chứng chỉ | Phát hiện không khớp và không dùng cặp dữ liệu đó |
| Mật khẩu mở khóa sai | Không giải mã được khóa riêng; không ghi bí mật vào log |
| Tệp khóa riêng có quyền đọc quá rộng | Phát hiện vi phạm chính sách quyền truy cập |
| Tệp khóa riêng xuất hiện trong kho mã nguồn hoặc log | Phát hiện sự cố lộ bí mật và kích hoạt quy trình ứng phó |
| Container chứa chứng chỉ và khóa riêng | Xác định được từng thành phần và kiểm tra cách bảo vệ khóa riêng |

Kiểm thử cần sử dụng khóa thử nghiệm được tạo riêng cho môi trường kiểm tra. Không đưa khóa riêng sản xuất vào ví dụ, bài kiểm thử hoặc công cụ chia sẻ. Khi phát hiện khóa riêng bị công bố, cần xem đó là sự cố bảo mật: đánh giá phạm vi lộ, thay khóa, thu hồi chứng chỉ liên quan và kiểm tra các bên xác minh đã cập nhật trạng thái.

## Ghi nhớ

- **PKCS#1** biểu diễn khóa riêng RSA theo cấu trúc `RSAPrivateKey`.
- **PKCS#8** bao bọc khóa riêng theo cách tổng quát và có dạng mã hóa để bảo vệ khi lưu trữ.
- **X.509** là chứng chỉ chứa khóa công khai và thông tin danh tính được CA ký; nó không chứa khóa riêng của chủ thể.
- PEM và DER là cách biểu diễn dữ liệu; phần mở rộng tên tệp không đủ để xác định nội dung.
- Base64 không phải mã hóa bí mật. Khóa riêng vẫn cần kiểm soát quyền, mã hóa khi lưu và quản lý vòng đời.
- Xác nhận chứng chỉ khớp khóa riêng bằng cách so sánh khóa công khai tương ứng, không dựa vào tên tệp hoặc tên chủ thể.
