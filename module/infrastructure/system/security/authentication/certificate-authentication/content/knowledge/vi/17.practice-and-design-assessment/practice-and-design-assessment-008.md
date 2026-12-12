# Đọc CSR, chứng chỉ và chuỗi CA bằng OpenSSL

Trong quy trình xác thực bằng chứng chỉ, người vận hành thường cần kiểm tra một yêu cầu ký chứng chỉ (CSR), chứng chỉ CA đã phát hành và chuỗi chứng chỉ đi kèm. Việc đọc đúng các trường giúp xác định danh tính được yêu cầu, khóa công khai, mục đích sử dụng, thời hạn, issuer và các ràng buộc của CA. Việc xác minh chuỗi giúp xác định chứng chỉ đầu cuối có thể được tin cậy theo một trust anchor và chính sách cụ thể hay không.

OpenSSL cung cấp các lệnh dòng lệnh để giải mã cấu trúc CSR, chứng chỉ X.509, CA bundle và để xác minh chữ ký, đường dẫn chứng chỉ, mục đích cũng như hostname. Cần phân biệt lệnh hiển thị thông tin với lệnh xác minh: đọc được Subject hoặc Issuer không chứng minh chứng chỉ hợp lệ; nhìn thấy một chuỗi CA trong file cũng không chứng minh chuỗi đó được tin cậy.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Thực hành và đánh giá thiết kế`. Nội dung tập trung vào cách đọc CSR, chứng chỉ và chuỗi CA bằng OpenSSL trong hoạt động PKI/TLS, theo nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt CSR, chứng chỉ đầu cuối, chứng chỉ CA trung gian và trust anchor.
- Nhận biết PEM, DER và các dạng bundle phổ biến.
- Đọc Subject, SAN, public key, chữ ký, thời hạn, Key Usage và EKU.
- Kiểm tra chữ ký CSR và đối chiếu public key trong CSR với chứng chỉ được cấp.
- Đọc thông tin CA, Basic Constraints, Name Constraints, SKI và AKI.
- Dùng `openssl verify` để xác minh đường dẫn, hostname và mục đích chứng chỉ.
- Diễn giải các lỗi thường gặp mà không mở rộng trust store tùy tiện.
- Thu thập kết quả kiểm tra an toàn, không làm lộ khóa riêng hoặc bí mật xác thực.

## 1. Phân biệt CSR, chứng chỉ và chuỗi CA

Các tệp trong quy trình PKI có vai trò khác nhau:

| Thành phần | Nội dung chính | Vai trò |
|---|---|---|
| CSR (Certificate Signing Request) | Subject, public key, thuộc tính và extension được yêu cầu, chữ ký của người tạo CSR | Gửi yêu cầu để CA xem xét cấp chứng chỉ |
| Chứng chỉ đầu cuối (leaf certificate) | Danh tính, public key, issuer, thời hạn, extensions và chữ ký CA | Đại diện cho người dùng, thiết bị, workload hoặc máy chủ |
| Chứng chỉ CA trung gian | Danh tính CA, public key, quyền phát hành và chữ ký của CA cấp trên | Nối chứng chỉ đầu cuối với CA cấp cao hơn |
| Chứng chỉ CA gốc (root certificate) | Chứng chỉ của CA gốc, thường tự ký | Có thể được cấu hình làm trust anchor |
| CRL hoặc phản hồi OCSP | Trạng thái thu hồi chứng chỉ | Cung cấp thông tin chứng chỉ còn được chấp nhận hay đã bị thu hồi |
| CA bundle | Một hoặc nhiều chứng chỉ CA được đóng gói cùng file | Cung cấp các chứng chỉ cần thiết cho việc xây dựng đường dẫn hoặc cấu hình |

CSR chưa phải chứng chỉ và chưa được CA xác nhận. Chữ ký trong CSR chứng minh người tạo có khả năng sử dụng khóa riêng tương ứng với public key được nhúng trong yêu cầu. Nó không tự chứng minh người yêu cầu có quyền đại diện cho tên DNS, tổ chức, người dùng hoặc workload được ghi trong Subject/SAN.

Chứng chỉ đầu cuối được CA phát hành sau khi CA áp dụng quy trình xác minh danh tính và profile. CA có thể chấp nhận, loại bỏ hoặc điều chỉnh các extension được yêu cầu trong CSR. Vì vậy, phải kiểm tra chứng chỉ đã phát hành, không suy ra nội dung cuối cùng chỉ từ CSR.

Chuỗi CA là đường dẫn xác minh từ chứng chỉ đầu cuối qua các CA trung gian tới một trust anchor mà bên xác thực đã cấu hình. Việc có một root certificate trong cùng thư mục hoặc cùng bundle không tự làm root đó đáng tin. Trust anchor phải được phân phối và chấp nhận qua quy trình quản trị độc lập.

## 2. Chuẩn bị môi trường OpenSSL và nhận diện định dạng

Các lệnh trong bài dùng OpenSSL CLI. Có thể thực hiện trong shell có cài OpenSSL; cú pháp lệnh OpenSSL giống nhau trên các nền tảng được hỗ trợ, còn cách đặt đường dẫn file và so sánh file có thể khác theo shell.

Kiểm tra phiên bản:

~~~bash
openssl version -a
~~~

Kết quả giúp xác định phiên bản, cấu hình build và thư mục cấu hình mà lệnh đang sử dụng. Khi hai máy cho kết quả xác minh khác nhau, cần so sánh phiên bản OpenSSL, provider, trust store, cấu hình và thời gian hệ thống.

### PEM và DER

PEM là dạng biểu diễn văn bản Base64 có dòng đánh dấu, ví dụ:

~~~text
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
~~~

CSR PEM thường có marker `BEGIN CERTIFICATE REQUEST` hoặc `BEGIN NEW CERTIFICATE REQUEST`. DER là dạng nhị phân, không có marker văn bản. Phần mở rộng file như `.pem`, `.crt`, `.cer` hoặc `.der` không đủ để xác định chắc chắn nội dung; cần biết định dạng thực tế hoặc thử đọc với đúng tham số.

Với CSR PEM:

~~~bash
openssl req -in service.csr.pem -noout -text
~~~

Với CSR DER:

~~~bash
openssl req -inform DER -in service.csr.der -noout -text
~~~

Với chứng chỉ PEM:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

Với chứng chỉ DER:

~~~bash
openssl x509 -inform DER -in service.crt.der -noout -text
~~~

Nếu OpenSSL báo không đọc được file, hãy kiểm tra định dạng, loại đối tượng và encoding trước khi kết luận dữ liệu bị hỏng. Lệnh `openssl req` dùng để đọc CSR; lệnh `openssl x509` dùng để đọc chứng chỉ X.509. Dùng sai subcommand có thể tạo ra lỗi parse không liên quan tới tính hợp lệ mật mã.

### Kiểm tra bundle chứa nhiều chứng chỉ

Một file PEM có thể nối nhiều chứng chỉ liên tiếp. Lệnh `openssl x509` thông thường đọc một chứng chỉ đầu tiên; nó không tự chứng minh mọi chứng chỉ còn lại trong bundle đều hợp lệ.

Để liệt kê Subject và Issuer của các chứng chỉ trong một bundle PEM:

~~~bash
openssl crl2pkcs7 -nocrl -certfile intermediates.pem | openssl pkcs7 -print_certs -noout
~~~

Nếu đầu vào là PKCS#7 dạng PEM hoặc DER, có thể xuất các chứng chỉ chứa trong đó:

~~~bash
openssl pkcs7 -in chain.p7b -print_certs -out chain.pem
openssl pkcs7 -inform DER -in chain.der -print_certs -out chain.pem
~~~

PKCS#7 là container chứa chứng chỉ; nó không tự xác định trust anchor. Sau khi trích xuất, vẫn cần xác minh từng chứng chỉ và đường dẫn theo trust store được phê duyệt.

## 3. Đọc CSR bằng `openssl req`

CSR thường chứa:

- Subject được yêu cầu.
- Public key và loại khóa.
- Các extension hoặc thuộc tính được yêu cầu, ví dụ SAN.
- Thuật toán chữ ký CSR.
- Chữ ký được tạo bằng khóa riêng tương ứng.

Lệnh đọc CSR:

~~~bash
openssl req -in service.csr.pem -noout -text
~~~

Các phần cần xem:

| Trường | Ý nghĩa | Câu hỏi cần kiểm tra |
|---|---|---|
| Subject | Danh tính được yêu cầu trong CSR | Có đúng tổ chức, đơn vị hoặc quy ước định danh không? |
| Public Key Algorithm | Loại khóa công khai | Có nằm trong chính sách thuật toán không? |
| Public-Key | Tham số hoặc kích thước khóa | Có đáp ứng profile hiện hành không? |
| Attributes | Thuộc tính đi kèm yêu cầu | Có thông tin hoặc yêu cầu không cần thiết không? |
| Requested Extensions | Extension đề nghị CA đưa vào chứng chỉ | SAN, Key Usage, EKU có đúng yêu cầu không? |
| Signature Algorithm | Thuật toán dùng ký CSR | Có được chấp nhận không? |
| Signature | Chữ ký CSR | Có xác minh được không? |

### Xác minh chữ ký của CSR

Dùng:

~~~bash
openssl req -in service.csr.pem -noout -verify
~~~

Khi chữ ký hợp lệ, OpenSSL thường báo `Certificate request self-signature verify OK`. Nếu không hợp lệ, cần kiểm tra file có bị hỏng, bị thay đổi, sai định dạng hoặc chữ ký được tạo bằng khóa không tương ứng hay không.

Kết quả này chỉ xác minh chữ ký CSR. Nó không xác minh rằng Subject hoặc SAN là đúng, không xác minh quyền kiểm soát tên DNS và không chứng minh CA đã chấp thuận yêu cầu. CA vẫn phải thực hiện xác minh danh tính và chính sách cấp phát.

### Đọc SAN được yêu cầu

Nếu CSR có yêu cầu Subject Alternative Name, phần `Requested Extensions` sẽ thể hiện các loại định danh như DNS hoặc URI. Ví dụ:

~~~text
Requested Extensions:
    X509v3 Subject Alternative Name:
        DNS:api.example.test, DNS:api-internal.example.test
~~~

Đối chiếu các giá trị với hồ sơ yêu cầu và nguồn xác minh có thẩm quyền. Không cấp chứng chỉ cho mọi tên chỉ vì chúng xuất hiện trong CSR. Một người yêu cầu có thể tự đưa tên không thuộc quyền kiểm soát của mình vào CSR.

### Kiểm tra public key trong CSR

Xuất public key ra file:

~~~bash
openssl req -in service.csr.pem -pubkey -noout -out csr-public.pem
~~~

Đọc thông tin public key:

~~~bash
openssl pkey -pubin -in csr-public.pem -text -noout
~~~

Kiểm tra loại khóa, tham số và kích thước theo profile được áp dụng. Không cần và không nên yêu cầu khóa riêng để đọc CSR.

## 4. Đối chiếu public key giữa CSR và chứng chỉ được cấp

Sau khi CA phát hành chứng chỉ, cần xác minh chứng chỉ chứa đúng public key được yêu cầu hoặc đúng khóa đã được phê duyệt. Đây là bước hữu ích để phát hiện nhầm file, nhầm yêu cầu hoặc nhầm chứng chỉ.

Xuất public key từ CSR:

~~~bash
openssl req -in service.csr.pem -pubkey -noout -out csr-public.pem
~~~

Xuất public key từ chứng chỉ:

~~~bash
openssl x509 -in service.crt.pem -pubkey -noout -out cert-public.pem
~~~

Chuẩn hóa public key về DER và tính fingerprint SHA-256:

~~~bash
openssl pkey -pubin -in csr-public.pem -outform DER | openssl dgst -sha256
openssl pkey -pubin -in cert-public.pem -outform DER | openssl dgst -sha256
~~~

Hai giá trị digest cần giống nhau nếu chứng chỉ được cấp cho đúng public key trong CSR. Nếu khác, dừng triển khai và kiểm tra lại mối liên hệ giữa CSR, hồ sơ yêu cầu và chứng chỉ.

Việc hai public key giống nhau không chứng minh chứng chỉ được cấp đúng danh tính hoặc mục đích. Vẫn phải kiểm tra SAN, issuer, thời hạn, extensions, chain và trạng thái thu hồi.

## 5. Đọc chứng chỉ X.509 bằng `openssl x509`

Lệnh hiển thị đầy đủ:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

Lệnh này giải mã cấu trúc chứng chỉ để người vận hành xem các trường. Nó không tự xác minh trust chain hoặc hostname.

Có thể xem nhanh các trường chính:

~~~bash
openssl x509 -in service.crt.pem -noout -subject -issuer -serial -dates -fingerprint -sha256
~~~

| Trường | Ý nghĩa | Cách đánh giá |
|---|---|---|
| Version | Phiên bản cấu trúc X.509 | Kiểm tra chứng chỉ theo profile mong đợi |
| Serial Number | Số sê-ri do issuer cấp | Dùng nhận diện và tra cứu trạng thái |
| Signature Algorithm | Thuật toán chữ ký CA dùng phát hành | So với chính sách thuật toán |
| Issuer | CA phát hành trực tiếp | Đối chiếu với đường dẫn và issuer mong đợi |
| Validity | notBefore và notAfter | Kiểm tra hiệu lực theo thời gian đáng tin |
| Subject | Tên chủ thể | Đối chiếu profile; không mặc định là định danh duy nhất |
| Subject Public Key Info | Thuật toán và public key | Kiểm tra loại khóa, tham số và độ mạnh |
| Extensions | SAN, KU, EKU, constraints, policies... | Đánh giá theo mục đích và chính sách |
| Fingerprint | Digest của toàn bộ chứng chỉ | Dùng đối chiếu bản chứng chỉ và kiểm toán |

### Subject và Issuer

Subject mô tả chủ thể được chứng chỉ đại diện. Issuer mô tả CA ký phát hành chứng chỉ đó. Với chứng chỉ CA trung gian, Subject của CA con thường tương ứng với Issuer trong chứng chỉ được CA đó phát hành. Tuy nhiên, chỉ so sánh tên Subject/Issuer không xác minh chữ ký hoặc quyền phát hành; cần xác minh đường dẫn.

### Serial Number và fingerprint

Serial number có ý nghĩa trong phạm vi issuer và được dùng để tra cứu chứng chỉ, CRL hoặc trạng thái. Fingerprint nhận diện chính xác một bản chứng chỉ theo digest. Hai giá trị này hữu ích trong kiểm toán, điều tra và đối chiếu bản triển khai.

Fingerprint thay đổi khi chứng chỉ được cấp lại, ngay cả khi danh tính và public key giữ nguyên. Không dùng fingerprint làm principal lâu dài nếu mục tiêu là duy trì danh tính qua nhiều lần gia hạn.

### Thời hạn

Chứng chỉ có khoảng hiệu lực được ghi trong notBefore và notAfter. Kiểm tra nhanh:

~~~bash
openssl x509 -in service.crt.pem -noout -dates
~~~

Có thể kiểm tra chứng chỉ có hết hạn trong 30 ngày tới hay không:

~~~bash
openssl x509 -in service.crt.pem -noout -checkend 2592000
~~~

Lệnh `-checkend` trả mã thoát khác nhau tùy kết quả; cần kiểm tra exit status trong quy trình tự động. Lệnh này tập trung vào thời điểm hết hạn, không thay thế việc xác minh toàn bộ đường dẫn, notBefore hoặc trạng thái thu hồi.

## 6. Đọc SAN, Key Usage và Extended Key Usage

Extensions thường quyết định chứng chỉ được dùng cho mục đích nào và đại diện cho định danh nào.

### Subject Alternative Name (SAN)

SAN có thể chứa nhiều kiểu GeneralName:

- DNS name cho máy chủ hoặc dịch vụ.
- IP address cho endpoint được định danh bằng địa chỉ IP.
- URI cho workload hoặc định danh theo profile.
- Email address trong một số profile.
- Các loại định danh khác theo quy ước PKI.

Client xác thực máy chủ cần so khớp tên đích với loại SAN tương ứng. Với hostname, kiểm tra DNS SAN; với địa chỉ IP, cần kiểm tra IP SAN. Không so khớp chuỗi một cách tùy tiện giữa các loại định danh khác nhau.

### Key Usage

Key Usage giới hạn các thao tác mật mã mà khóa được phép thực hiện. Các bit thường gặp gồm:

| Bit | Ý nghĩa khái quát |
|---|---|
| digitalSignature | Tạo chữ ký số |
| keyEncipherment | Mã hóa khóa trong các cơ chế được profile cho phép |
| keyAgreement | Thỏa thuận khóa |
| keyCertSign | Ký chứng chỉ CA |
| cRLSign | Ký CRL |
| contentCommitment | Một số mục đích ký có yêu cầu đặc thù |

Không suy ra rằng có `digitalSignature` thì chứng chỉ được phép cho mọi giao thức hoặc mọi loại chữ ký. Phải đối chiếu cả profile và mục đích sử dụng.

### Extended Key Usage (EKU)

EKU giới hạn mục đích ứng dụng, ví dụ:

| EKU | Mục đích |
|---|---|
| serverAuth | Xác thực máy chủ TLS |
| clientAuth | Xác thực máy khách TLS |
| codeSigning | Ký mã |
| emailProtection | Bảo vệ thư điện tử |
| timeStamping | Dịch vụ đóng dấu thời gian |
| OCSPSigning | Ký phản hồi OCSP |

Chứng chỉ chỉ có clientAuth không mặc nhiên phù hợp làm chứng chỉ serverAuth. Khi cả Key Usage và EKU xuất hiện, mục đích sử dụng phải đáp ứng các ràng buộc tương ứng.

### Kiểm tra extensions

Dùng `-text` để đọc toàn bộ extensions:

~~~bash
openssl x509 -in service.crt.pem -noout -text
~~~

Chú ý:
- Basic Constraints: chứng chỉ có phải CA không.
- Name Constraints: namespace mà CA được phép chứng nhận.
- Key Usage và EKU: mục đích.
- Certificate Policies: profile hoặc chính sách phát hành.
- Subject Key Identifier (SKI): định danh khóa của chứng chỉ.
- Authority Key Identifier (AKI): thông tin liên kết tới khóa issuer.
- Extension critical: bên xác minh phải hiểu và xử lý extension critical theo chuẩn.

Không xem một extension có mặt là bằng chứng đủ. Cần xác định profile có yêu cầu giá trị cụ thể nào và CA có thẩm quyền cấp thuộc tính đó không.

## 7. Đọc chứng chỉ CA và CA bundle

Chứng chỉ CA cần được kiểm tra kỹ vì nó xác định quyền phát hành trong đường dẫn.

Đọc chứng chỉ CA:

~~~bash
openssl x509 -in intermediate-ca.pem -noout -text
~~~

Các trường quan trọng:

- Subject và Issuer để hiểu vị trí của CA trong đường dẫn.
- Basic Constraints với `CA:TRUE` để xác định chứng chỉ CA.
- Path Length Constraint nếu có để giới hạn số cấp CA bên dưới.
- Key Usage thường cần `keyCertSign`; nếu ký CRL, có thể có `cRLSign`.
- Name Constraints để giới hạn namespace.
- SKI và AKI để hỗ trợ xây dựng đường dẫn.
- Thời hạn và thuật toán chữ ký.

Một chứng chỉ có tên chứa “Root CA” hoặc “Intermediate CA” không tự chứng minh nó có quyền CA. Cần kiểm tra Basic Constraints, Key Usage, đường dẫn và trust policy.

### Root CA và trust anchor

Root certificate thường là chứng chỉ tự ký, nhưng chữ ký tự xác minh được không làm nó tự động đáng tin. Bên xác thực phải nhận root CA qua kênh quản trị được phê duyệt và cấu hình làm trust anchor.

Không lấy root certificate từ một bundle không rõ nguồn rồi thêm trực tiếp vào trust store. Việc thay đổi trust anchor làm thay đổi miền tin cậy và cần được kiểm soát.

### Intermediate CA

CA trung gian nối chứng chỉ đầu cuối với CA cấp trên. Máy chủ thường gửi leaf certificate và các intermediate cần thiết; root thường không cần được gửi vì client đã có trust anchor riêng.

Trong kiểm tra bằng OpenSSL, file chứa intermediate được đưa vào tham số `-untrusted`. Intermediate được dùng để xây dựng đường dẫn, nhưng không tự trở thành trust anchor chỉ vì có trong file đó.

### Liệt kê CA bundle

Với bundle PEM chứa nhiều chứng chỉ:

~~~bash
openssl crl2pkcs7 -nocrl -certfile ca-bundle.pem | openssl pkcs7 -print_certs -noout
~~~

Đối chiếu Subject và Issuer để hiểu các chứng chỉ có thể liên kết thế nào. Sau đó vẫn phải xác minh chữ ký và đường dẫn. Thứ tự trong bundle hoặc tên file không đủ chứng minh mối quan hệ phát hành.

## 8. Xác minh đường dẫn bằng `openssl verify`

Đây là bước quan trọng để kiểm tra chứng chỉ đầu cuối có xây dựng được đường dẫn tới trust anchor được chỉ định hay không.

Giả sử có:
- `server.crt.pem`: chứng chỉ máy chủ.
- `intermediates.pem`: một hoặc nhiều CA trung gian.
- `root-ca.pem`: root CA được phê duyệt làm trust anchor.

Lệnh xác minh:

~~~bash
openssl verify -verbose -show_chain -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslserver -verify_hostname api.example.test server.crt.pem
~~~

Ý nghĩa các tham số:

| Tham số | Vai trò |
|---|---|
| verify | Chạy xác minh chứng chỉ |
| verbose | Hiển thị thêm thông tin |
| show_chain | Hiển thị đường dẫn đã xây dựng nếu phiên bản hỗ trợ |
| CAfile | Cung cấp trust anchor hoặc chứng chỉ tin cậy được chỉ định |
| untrusted | Cung cấp intermediate để xây dựng đường dẫn |
| purpose sslserver | Kiểm tra mục đích phù hợp xác thực máy chủ |
| verify_hostname | Kiểm tra tên DNS dự kiến |
| server.crt.pem | Chứng chỉ đầu cuối cần xác minh |

Kết quả thành công thường có dạng:

~~~text
server.crt.pem: OK
~~~

Nếu phiên bản OpenSSL không hỗ trợ `-show_chain`, có thể bỏ tham số này và vẫn thực hiện xác minh. Không bỏ `-verify_hostname` hoặc `-purpose` chỉ để làm lệnh trả về OK.

### Xác minh chứng chỉ client

Đối với chứng chỉ client trong mTLS:

~~~bash
openssl verify -verbose -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslclient client.crt.pem
~~~

Lệnh kiểm tra đường dẫn và mục đích client. Ánh xạ chứng chỉ client tới người dùng hoặc workload vẫn là bước riêng của ứng dụng; `openssl verify` không xác định principal nội bộ hay quyền truy cập.

### Xác minh hostname IP

Nếu endpoint được định danh bằng địa chỉ IP, dùng `-verify_ip` thay cho `-verify_hostname`:

~~~bash
openssl verify -CAfile root-ca.pem -untrusted intermediates.pem -purpose sslserver -verify_ip 192.0.2.10 server.crt.pem
~~~

Chứng chỉ cần chứa IP SAN phù hợp. DNS SAN chứa chuỗi trông giống địa chỉ IP không tương đương IP SAN.

## 9. Hiểu đường dẫn và vai trò của từng chứng chỉ

Ví dụ một đường dẫn:

~~~text
Server certificate
       |
       | signed by
       v
Intermediate CA 2
       |
       | signed by
       v
Intermediate CA 1
       |
       | signed by
       v
Root CA (configured trust anchor)
~~~

Mỗi chứng chỉ trong đường dẫn cần đáp ứng các điều kiện phù hợp:

- Chữ ký của chứng chỉ con được xác minh bằng public key của issuer tương ứng.
- Chứng chỉ CA trung gian có quyền phát hành theo Basic Constraints và Key Usage.
- Name Constraints và path length không bị vi phạm.
- Thời hạn và trạng thái thu hồi đáp ứng chính sách.
- Thuật toán và khóa đáp ứng chính sách.
- Đường dẫn kết thúc tại trust anchor mà bên xác thực thực sự chấp nhận.

### Issuer và Subject

Trong một đường dẫn thông thường, Issuer của chứng chỉ con liên quan tới Subject của chứng chỉ CA ký nó. Tuy nhiên, tên trùng không chứng minh cùng một khóa hoặc cùng một CA. Cần xem AKI/SKI, chữ ký và xác minh đường dẫn.

### Cross-signed CA

Một CA trung gian có thể có nhiều chứng chỉ được ký bởi các CA cấp trên khác nhau. Do đó, có thể tồn tại nhiều đường dẫn ứng viên. OpenSSL có thể chọn đường dẫn tùy trust store và các chứng chỉ được cung cấp.

Dùng `-show_chain` khi khả dụng để xem đường dẫn được xây dựng. Nếu đường dẫn kết thúc ở trust anchor không phù hợp, hãy điều chỉnh nguồn trust và chứng chỉ intermediate theo chính sách được phê duyệt. Không thêm CA rộng hơn chỉ để ép xác minh thành công.

### Root không có trong chain gửi từ server

Việc server không gửi root thường là bình thường. Client cần có trust anchor độc lập. Nếu thiếu intermediate, client có thể không xây dựng được đường dẫn; cần cung cấp intermediate đúng, không nhất thiết phải gửi root.

## 10. Kiểm tra CRL và trạng thái thu hồi

Đọc CRL:

~~~bash
openssl crl -in issuer.crl.pem -noout -text
~~~

Kiểm tra:
- Issuer của CRL.
- This Update và Next Update.
- Chữ ký CRL.
- Serial number bị thu hồi.
- Lý do thu hồi nếu có.
- CRL có đúng CA phát hành chứng chỉ cần kiểm tra không.

Có thể yêu cầu OpenSSL kiểm tra CRL trong quá trình xác minh:

~~~bash
openssl verify -crl_check -CRLfile issuer.crl.pem -CAfile root-ca.pem -untrusted intermediates.pem server.crt.pem
~~~

Lệnh này cần CRL phù hợp với issuer của chứng chỉ được kiểm tra. Với đường dẫn nhiều cấp, chính sách và dữ liệu CRL cần đủ cho các CA liên quan; `-crl_check_all` có thể yêu cầu CRL cho mọi chứng chỉ trong đường dẫn. Không bật kiểm tra CRL mà không cung cấp nguồn CRL đúng và mới.

OpenSSL CLI không tự giải quyết mọi yêu cầu vận hành OCSP hoặc chính sách trạng thái. Nếu hệ thống dùng OCSP, cần kiểm tra responder, chữ ký phản hồi, CertID, thời hạn và trạng thái unknown theo chính sách riêng. Không coi lỗi truy cập responder hoặc trạng thái unknown là good.

## 11. Diễn giải lỗi thường gặp của OpenSSL

| Thông báo hoặc dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| unable to get local issuer certificate | Thiếu intermediate hoặc thiếu trust anchor phù hợp | Kiểm tra issuer, file intermediate và CAfile |
| unable to verify the first certificate | Không xây dựng được đường dẫn từ leaf | Kiểm tra chain, intermediate và trust anchor |
| self-signed certificate in certificate chain | Đường dẫn chứa CA tự ký không được tin hoặc cấu hình chain sai | Xác minh root được phê duyệt và CAfile |
| certificate has expired | Một chứng chỉ trong đường dẫn hết hạn | Kiểm tra notAfter và đồng hồ |
| certificate is not yet valid | notBefore ở tương lai hoặc đồng hồ sai | Đối chiếu thời gian hệ thống và chứng chỉ |
| hostname mismatch | SAN không khớp hostname yêu cầu | Kiểm tra tên đích và cấp/chọn chứng chỉ đúng |
| unsuitable certificate purpose | EKU hoặc profile không phù hợp | Kiểm tra purpose, KU và EKU |
| certificate signature failure | Chữ ký không xác minh được hoặc sai chứng chỉ/issuer | Kiểm tra chain, file và public key issuer |
| invalid CA certificate | Chứng chỉ CA không đáp ứng ràng buộc CA | Kiểm tra Basic Constraints, Key Usage và path |
| path length constraint exceeded | Đường dẫn vượt giới hạn CA con | Kiểm tra pathlen và cấu trúc PKI |
| name constraint violation | Tên trong chứng chỉ nằm ngoài namespace CA được phép | Kiểm tra Name Constraints và profile cấp phát |
| certificate revoked | Trạng thái thu hồi xác nhận chứng chỉ bị thu hồi | Dừng chấp nhận và xử lý cấp mới theo quy trình |
| unable to get certificate CRL | Không có CRL cần thiết hoặc không đọc được | Kiểm tra CRL issuer, định dạng và cấu hình |

Thông báo có thể thay đổi theo phiên bản OpenSSL và ngữ cảnh xác minh. Hãy dùng toàn bộ output, độ sâu lỗi (depth), chứng chỉ liên quan và cấu hình lệnh để chẩn đoán. Không sửa bằng cách thêm mọi CA vào trust store hoặc bỏ qua xác minh.

### Đọc depth trong lỗi chain

Depth thường chỉ vị trí chứng chỉ trong quá trình xây dựng đường dẫn, với leaf ở depth 0 và các CA phía trên ở các depth tiếp theo. Lỗi ở depth 0 có thể liên quan trực tiếp tới leaf; lỗi ở depth cao hơn có thể liên quan CA trung gian hoặc trust anchor. Cần đối chiếu issuer và chain thực tế, không chỉ dựa vào số depth.

## 12. Quy trình kiểm tra một bộ hồ sơ cấp chứng chỉ

Giả sử nhận được ba tệp: CSR từ đơn vị yêu cầu, chứng chỉ do CA phát hành và bundle CA. Có thể tiến hành theo thứ tự:

1. **Xác nhận đúng file và định dạng.** Xác định CSR PEM/DER, chứng chỉ PEM/DER và bundle chứa loại chứng chỉ nào.
2. **Đọc CSR.** Xem Subject, public key, SAN và extension được yêu cầu.
3. **Xác minh chữ ký CSR.** Dùng `openssl req -verify`; nếu lỗi, không tiếp tục cấp phát trước khi xử lý.
4. **Đối chiếu yêu cầu.** Kiểm tra tên, namespace, loại chủ thể và mục đích có được phê duyệt không.
5. **Đọc chứng chỉ đã cấp.** Kiểm tra Subject, Issuer, SAN, serial, validity, public key, KU, EKU và policy.
6. **Đối chiếu public key.** So sánh digest public key của CSR và chứng chỉ.
7. **Đọc CA bundle.** Liệt kê Subject/Issuer, xác định intermediate và root theo nguồn tin cậy.
8. **Xác minh chain.** Dùng trust anchor đã phê duyệt và intermediate đúng.
9. **Xác minh mục đích và hostname.** Dùng `-purpose` cùng `-verify_hostname` hoặc `-verify_ip` theo vai trò.
10. **Kiểm tra trạng thái.** Xem CRL/OCSP và thời hạn theo chính sách.
11. **Ghi kết quả.** Lưu lệnh, phiên bản OpenSSL, fingerprint, thời điểm, trust source và kết luận.
12. **Phê duyệt triển khai.** Chỉ triển khai khi danh tính, mục đích, chain và trạng thái đạt yêu cầu.

Luồng:

~~~text
CSR
 |-- đọc Subject / SAN / public key
 |-- xác minh chữ ký CSR
 |-- kiểm tra quyền yêu cầu
 |
 v
Chứng chỉ CA đã phát hành
 |-- đọc extensions / validity / issuer
 |-- so public key với CSR
 |
 v
CA bundle và trust anchor
 |-- nhận diện intermediate/root
 |-- xác minh chain + purpose + hostname
 |
 v
Kiểm tra trạng thái và chính sách
 |
 v
Kết luận: chấp nhận / từ chối / cần bổ sung bằng chứng
~~~

## 13. Tình huống thực tế

### Tình huống A: CSR có SAN đúng nhưng chứng chỉ thiếu SAN

CSR yêu cầu `api.example.test`, nhưng chứng chỉ CA phát hành không có SAN tương ứng. Việc đọc CSR cho thấy yêu cầu ban đầu, còn đọc chứng chỉ cho thấy kết quả thực tế khác.

Kết luận: không dùng CSR để khẳng định chứng chỉ đã cấp có SAN đó. Kiểm tra profile CA, hồ sơ yêu cầu và chứng chỉ cuối; yêu cầu CA cấp lại đúng nếu thiếu sót được xác nhận.

### Tình huống B: chữ ký CSR hợp lệ nhưng tên không được phép

Lệnh `openssl req -verify` thành công, nhưng CSR yêu cầu một hostname không thuộc quyền quản lý của bên yêu cầu.

Kết luận: chữ ký chỉ chứng minh khả năng sử dụng khóa riêng. CA phải xác minh quyền kiểm soát tên và danh tính theo chính sách trước khi phát hành.

### Tình huống C: chain thiếu intermediate

Chứng chỉ leaf có Issuer phù hợp với CA trung gian nhưng lệnh verify báo không lấy được issuer cục bộ.

Kết luận: kiểm tra xem intermediate có được cung cấp trong `-untrusted` hoặc trong cấu hình server không. Không thêm leaf hoặc intermediate bất kỳ vào trust store như một cách thay thế việc xây dựng đường dẫn.

### Tình huống D: chain hợp lệ nhưng hostname sai

`openssl verify` có thể xác minh đường dẫn nếu chỉ kiểm tra trust mà không yêu cầu hostname. Khi thêm `-verify_hostname api.example.test`, lệnh thất bại.

Kết luận: chữ ký và chain không đủ để xác thực endpoint. Phải xác minh danh tính đích; sửa hostname hoặc cấp chứng chỉ có SAN phù hợp.

### Tình huống E: chứng chỉ đúng chain nhưng sai EKU

Chứng chỉ được CA tin cậy phát hành nhưng EKU chỉ có clientAuth trong khi hệ thống yêu cầu serverAuth.

Kết luận: xác minh theo `-purpose sslserver` sẽ phát hiện mục đích không phù hợp. Yêu cầu cấp chứng chỉ theo đúng profile; không bỏ kiểm tra purpose.

### Tình huống F: root certificate có trong bundle nhưng không được phê duyệt

Một bundle nhận từ nguồn không xác định chứa root tự ký. Chữ ký root có thể tự xác minh, nhưng tổ chức chưa phê duyệt root đó làm trust anchor.

Kết luận: không dùng bundle không rõ nguồn làm CAfile tin cậy. Lấy trust anchor từ nguồn quản trị đã xác minh và xác minh chain theo nguồn đó.

## 14. Checklist đánh giá CSR, chứng chỉ và CA chain

Trước khi chấp nhận bộ hồ sơ, hãy trả lời:

1. File là CSR, chứng chỉ X.509, CA bundle hay container PKCS#7?
2. Định dạng thực tế là PEM hay DER?
3. CSR có Subject và SAN đúng với hồ sơ yêu cầu không?
4. Chữ ký CSR có xác minh được không?
5. Người yêu cầu có quyền đại diện cho các định danh trong CSR không?
6. Public key trong chứng chỉ có khớp public key trong CSR không?
7. Issuer và serial number có phù hợp hồ sơ phát hành không?
8. notBefore/notAfter có hợp lệ theo thời gian đáng tin không?
9. SAN có khớp hostname hoặc định danh được yêu cầu không?
10. Key Usage và EKU có đúng mục đích không?
11. CA intermediate có Basic Constraints, Key Usage và constraints phù hợp không?
12. Root được dùng có phải trust anchor đã phê duyệt không?
13. Chain có xây dựng được tới trust anchor đó không?
14. Name Constraints và path length có được tuân thủ không?
15. Trạng thái thu hồi có được kiểm tra theo chính sách không?
16. Phiên bản OpenSSL và cấu hình trust có được ghi nhận không?
17. Kết quả có được lưu bằng fingerprint và log an toàn không?
18. Có tránh xuất khóa riêng hoặc ghi bí mật vào log không?

## 15. Kiểm thử thực hành

Có thể dùng ma trận sau để đánh giá khả năng đọc và xác minh:

| Ca kiểm thử | Đầu vào hoặc thay đổi | Kết quả mong đợi |
|---|---|---|
| CSR PEM hợp lệ | CSR có chữ ký đúng | `req -verify` xác minh thành công |
| CSR bị thay đổi | Thay nội dung CSR nhưng giữ chữ ký cũ | Xác minh chữ ký thất bại |
| CSR DER | CSR nhị phân được đọc với `-inform DER` | Parse đúng khi định dạng thực sự là DER |
| CSR yêu cầu tên ngoài quyền | SAN không được xác minh quyền sở hữu | Chữ ký có thể hợp lệ nhưng yêu cầu không được CA chấp thuận |
| Chứng chỉ PEM | File X.509 PEM hợp lệ | `x509 -text` hiển thị trường |
| Chứng chỉ DER | File X.509 DER hợp lệ | Đọc thành công với `-inform DER` |
| Public key khớp | Chứng chỉ được cấp cho khóa trong CSR | Digest public key giống nhau |
| Public key khác | Chứng chỉ không thuộc CSR đang xét | Digest khác; dừng triển khai và điều tra |
| SAN đúng | DNS SAN khớp tên đích | Hostname verification thành công nếu các kiểm tra khác đạt |
| SAN sai | DNS SAN không khớp | `-verify_hostname` thất bại |
| IP SAN đúng | Có iPAddress SAN đúng | `-verify_ip` thành công nếu chain và policy đạt |
| EKU sai | Chứng chỉ client dùng cho server | Purpose verification từ chối |
| Thiếu intermediate | Không cung cấp CA trung gian cần thiết | Chain verification thất bại |
| Root không được tin | Root không nằm trong trust source đã phê duyệt | Xác minh thất bại |
| Name Constraints vi phạm | Leaf nằm ngoài namespace được phép | Xác minh đường dẫn thất bại |
| Chứng chỉ hết hạn | notAfter đã qua | Xác minh thất bại |
| Chứng chỉ revoked | CRL hợp lệ liệt kê serial | Kiểm tra thu hồi từ chối |
| CRL cũ | CRL đã quá Next Update | Không dùng như trạng thái mới; xử lý theo policy |
| Bundle nhiều chứng chỉ | File chứa nhiều PEM certificate | Liệt kê và nhận diện từng chứng chỉ |
| Cross-signed CA | Có nhiều đường dẫn ứng viên | Xác minh đường dẫn theo trust anchor đã chọn |
| File sai loại | Dùng `x509` để đọc CSR | Parse thất bại; dùng đúng subcommand |
| OpenSSL khác phiên bản | Một tùy chọn không được hỗ trợ | Ghi nhận version và dùng cú pháp tương thích mà vẫn giữ kiểm tra bắt buộc |

Kết quả kiểm thử cần ghi rõ file đầu vào, fingerprint chứng chỉ, phiên bản OpenSSL, lệnh đã chạy, trust anchor sử dụng và kết quả. Không lưu private key hoặc bí mật xác thực trong báo cáo.

## Kết luận

OpenSSL giúp đọc và kiểm tra CSR, chứng chỉ X.509 và CA bundle, nhưng mỗi lệnh trả lời một câu hỏi khác nhau. `openssl req` đọc CSR và có thể xác minh chữ ký yêu cầu; `openssl x509` giải mã các trường chứng chỉ; `openssl crl2pkcs7` và `openssl pkcs7` hỗ trợ liệt kê hoặc trích xuất chứng chỉ trong bundle; `openssl verify` kiểm tra đường dẫn, mục đích và danh tính theo các tham số được chỉ định.

Một quy trình đúng cần xác minh chữ ký CSR, kiểm tra danh tính và extension được yêu cầu, đọc chứng chỉ đã phát hành, so khớp public key, nhận diện intermediate và trust anchor, rồi xác minh chain với hostname hoặc purpose phù hợp. Việc đọc được Subject/Issuer hoặc nhìn thấy root trong bundle không tự tạo niềm tin. Trust anchor phải đến từ nguồn được phê duyệt, trạng thái thu hồi phải được đánh giá theo chính sách và mọi thao tác cần tránh làm lộ khóa riêng.
