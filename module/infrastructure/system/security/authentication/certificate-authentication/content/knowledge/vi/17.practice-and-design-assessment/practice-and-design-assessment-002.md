# Thực hành tạo CSR, cấp chứng chỉ và cài đặt đầy đủ chuỗi bằng công cụ độc lập ngôn ngữ

Quy trình cấp chứng chỉ số bắt đầu từ một cặp khóa, tiếp tục bằng yêu cầu ký chứng chỉ (Certificate Signing Request, CSR), được CA thẩm tra và phát hành, rồi triển khai chứng chỉ cùng chuỗi CA tại dịch vụ cần xác thực. Có thể thực hiện các bước này bằng công cụ PKI dòng lệnh như OpenSSL hoặc giao diện quản trị của CA. Quy trình không phụ thuộc vào ngôn ngữ lập trình của ứng dụng; điều quan trọng là quản lý khóa, kiểm tra nội dung yêu cầu, xác minh chứng chỉ được cấp và cài đặt đúng chuỗi tin cậy.

Trong bài thực hành này, OpenSSL được dùng làm ví dụ về công cụ độc lập ngôn ngữ. Các lệnh minh họa dùng tên tệp và tên miền giả định; hãy thay bằng giá trị trong môi trường thử nghiệm được phê duyệt. Không dùng khóa, CA hoặc chứng chỉ mẫu cho hệ thống sản xuất. Với môi trường thực tế, ưu tiên tạo khóa trong thiết bị bảo vệ hoặc kho khóa được quản lý, và thực hiện phê duyệt qua quy trình CA chính thức.

Bài học thuộc phạm vi bảo mật chứng chỉ số tổng quát, độc lập với ngôn ngữ lập trình, framework, hệ điều hành và nền tảng ứng dụng.

## Mục tiêu và đầu ra của bài thực hành

Sau khi hoàn thành, người học có thể:

- Phân biệt khóa riêng, khóa công khai, CSR, chứng chỉ đầu cuối, chứng chỉ CA trung gian và trust anchor.
- Tạo cặp khóa cho một dịch vụ thử nghiệm và giữ khóa riêng tách biệt.
- Tạo CSR có Subject và Subject Alternative Name (SAN) phù hợp.
- Kiểm tra chữ ký của CSR và rà soát các định danh được yêu cầu.
- Gửi CSR đến CA, hoàn tất thẩm tra và nhận chứng chỉ được phát hành.
- Kiểm tra nội dung chứng chỉ, mục đích sử dụng và sự tương ứng với khóa riêng.
- Xây dựng chuỗi gồm chứng chỉ đầu cuối và CA trung gian theo đúng thứ tự.
- Cài đặt chứng chỉ cùng full chain tại điểm kết thúc TLS và xác minh từ phía client.
- Nhận biết các lỗi phổ biến như thiếu intermediate, sai SAN, sai EKU, khóa không khớp và chứng chỉ hết hạn.

Đầu ra trong môi trường lab có thể gồm:

| Tệp hoặc thông tin | Nội dung | Có phải bí mật không? |
|---|---|---|
| `server.key` | Khóa riêng của dịch vụ | Có, phải bảo vệ nghiêm ngặt |
| `server.csr` | Yêu cầu chứa khóa công khai và thông tin định danh đề nghị | Không chứa khóa riêng; vẫn cần kiểm soát tính toàn vẹn và quyền yêu cầu |
| `server.crt` | Chứng chỉ đầu cuối do CA phát hành | Thông thường không |
| `intermediate-ca.crt` | Chứng chỉ CA trung gian phát hành chứng chỉ đầu cuối | Thông thường không |
| `root-ca.crt` | Chứng chỉ trust anchor được phân phối qua kênh tin cậy | Công khai, nhưng nguồn và tính toàn vẹn rất quan trọng |
| `fullchain.pem` | Chứng chỉ đầu cuối và các CA trung gian cần gửi cho peer | Không chứa khóa riêng |
| Hồ sơ phê duyệt | Bằng chứng thẩm tra, owner, phạm vi và thời hạn cấp | Có thể chứa thông tin nhạy cảm, cần kiểm soát truy cập |

Không đưa `server.key`, PIN, mật khẩu kho khóa hoặc bí mật CA vào CSR, `fullchain.pem`, ticket hay log. CSR chỉ chứa khóa công khai và dữ liệu yêu cầu; khóa riêng phải ở lại nơi được tạo và bảo vệ.

## Mô hình quy trình và các vai trò

```mermaid
flowchart TD
    A[Chủ sở hữu xác định danh tính và mục đích] --> B[Tạo khóa riêng và khóa công khai]
    B --> C[Tạo CSR và ký bằng khóa riêng]
    C --> D[Kiểm tra CSR và SAN]
    D --> E[Gửi CSR đến RA/CA]
    E --> F[Thẩm tra danh tính và quyền yêu cầu]
    F --> G[CA phát hành chứng chỉ]
    G --> H[Kiểm tra chứng chỉ và chuỗi CA]
    H --> I[Tạo full chain và triển khai]
    I --> J[Kiểm tra TLS từ phía client]
    J --> K[Cập nhật inventory và theo dõi vòng đời]
```

Các vai trò thường gặp:

- **Chủ sở hữu dịch vụ:** xác định dịch vụ, tên DNS, môi trường, mục đích và mức độ quan trọng.
- **Người yêu cầu (Requester):** tạo khóa/CSR hoặc gửi yêu cầu qua quy trình đã được cấp quyền.
- **Registration Authority (RA):** kiểm tra danh tính, quyền yêu cầu và bằng chứng liên quan theo chính sách.
- **Certificate Authority (CA):** quyết định phát hành và ký chứng chỉ theo profile được phê duyệt.
- **Người triển khai:** cài chứng chỉ, chuỗi trung gian và cấu hình TLS tại endpoint.
- **Relying party hoặc người kiểm thử:** xác minh chuỗi, tên, mục đích, thời hạn và trạng thái từ góc nhìn của bên kết nối.

Trong môi trường nhỏ, một nhóm có thể đảm nhiệm nhiều vai trò. Với chứng chỉ có quyền cao hoặc ảnh hưởng rộng, nên phân tách người yêu cầu, người phê duyệt và người vận hành CA để giảm nguy cơ tự cấp chứng chỉ cho chính mình.

## Bước 1: Chuẩn bị thông tin trước khi tạo CSR

Trước khi tạo khóa, xác định chính xác chứng chỉ sẽ đại diện cho chủ thể nào và được dùng ở đâu. Không nên bắt đầu bằng cách chọn một Subject tùy ý rồi hy vọng CA sẽ phát hành.

Thông tin cần chuẩn bị:

| Thuộc tính | Ví dụ giả định | Cách kiểm tra |
|---|---|---|
| Chủ thể | Dịch vụ API của tổ chức Example | Owner dịch vụ xác nhận |
| Môi trường | Lab hoặc staging | Đối chiếu danh mục môi trường |
| DNS SAN | `api.example.test` | Xác nhận quyền kiểm soát tên DNS |
| DNS SAN bổ sung | `api-internal.example.test` | Chỉ thêm nếu endpoint thực sự cần tên này |
| Mục đích | TLS server authentication | Chọn profile và EKU phù hợp |
| CA phát hành | CA thử nghiệm được phê duyệt | Kiểm tra trust anchor và chính sách CA |
| Thời hạn | Theo profile của CA | Không tự đặt dài hơn chính sách |
| Owner | Nhóm vận hành API | Ghi vào inventory và hồ sơ yêu cầu |

Với chứng chỉ máy chủ, SAN là nơi quan trọng để xác định tên dịch vụ. Không dựa vào Common Name (CN) như một thay thế chung cho SAN. Tên được yêu cầu phải thuộc phạm vi tổ chức có quyền kiểm soát và được CA thẩm tra theo phương thức phù hợp.

Không đưa hostname, địa chỉ IP hoặc email không cần thiết vào SAN. Mỗi định danh bổ sung làm rộng phạm vi chứng chỉ và có thể khiến một khóa bị sử dụng cho nhiều endpoint hơn dự kiến.

## Bước 2: Tạo cặp khóa

Khóa riêng cần được tạo trong môi trường an toàn. Với lab, có thể tạo khóa bằng OpenSSL để hiểu quy trình. Trong sản xuất, cân nhắc tạo khóa trực tiếp trong HSM, smart card hoặc dịch vụ quản lý khóa để hạn chế việc xuất vật liệu khóa.

Ví dụ tạo khóa RSA cho môi trường thử nghiệm:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out server.key
```

Đây là ví dụ về một lựa chọn thuật toán và kích thước khóa, không phải cấu hình bắt buộc cho mọi tổ chức. Hãy chọn thuật toán, tham số và thời hạn theo chính sách mật mã hiện hành của CA và relying party. Nếu dùng khóa được bảo vệ bằng mật khẩu, công cụ có thể yêu cầu nhập passphrase; không đặt bí mật trực tiếp trong lịch sử lệnh hoặc script dùng chung.

Sau khi tạo khóa:

- Xác nhận tệp khóa được tạo đúng nơi và không bị ghi đè bởi một khóa khác.
- Giới hạn quyền đọc/ghi chỉ cho tài khoản hoặc dịch vụ cần sử dụng khóa.
- Không gửi khóa riêng cho CA; CA chỉ cần CSR chứa khóa công khai.
- Không đính kèm khóa vào email, ticket, kho mã nguồn hoặc gói triển khai.
- Sao lưu chỉ khi chính sách cho phép và có cơ chế bảo vệ, phê duyệt, kiểm tra khôi phục.
- Nếu khóa được tạo trong HSM hoặc thẻ, giữ khóa trong thiết bị và dùng cơ chế tham chiếu/handle được hỗ trợ.

Có thể xem thông tin khóa công khai mà không công bố khóa riêng bằng lệnh:

```bash
openssl pkey -in server.key -pubout
```

Không chia sẻ đầu ra chứa dữ liệu nhạy cảm nếu công cụ hoặc định dạng được dùng có thêm thông tin bí mật. Với khóa riêng được bảo vệ trong phần cứng, dùng chức năng kiểm tra tương ứng của thiết bị thay vì cố xuất khóa ra tệp.

## Bước 3: Tạo cấu hình CSR với Subject và SAN

CSR chứa thông tin chủ thể đề nghị, khóa công khai và chữ ký tạo bằng khóa riêng tương ứng. Chữ ký này chứng minh người tạo yêu cầu có khả năng sử dụng khóa riêng tại thời điểm tạo CSR (proof of possession). Nó không tự chứng minh người yêu cầu sở hữu tên DNS, đại diện hợp pháp cho tổ chức hoặc được quyền yêu cầu CA phát hành.

Ví dụ tệp cấu hình CSR `request.cnf`:

```ini
[ req ]
prompt = no
distinguished_name = subject_dn
req_extensions = request_extensions

[ subject_dn ]
C = VN
O = Example Organization
CN = api.example.test

[ request_extensions ]
subjectAltName = @requested_names

[ requested_names ]
DNS.1 = api.example.test
DNS.2 = api-internal.example.test
```

Các giá trị trong ví dụ chỉ dành cho tên miền thử nghiệm. Không dùng thông tin tổ chức hoặc tên miền giả định trong yêu cầu sản xuất. Một số profile CA chỉ nhận các trường nhất định; CA có thể bỏ qua, thay thế hoặc từ chối thuộc tính không được phép.

Tạo CSR:

```bash
openssl req -new -key server.key -out server.csr -config request.cnf
```

Nếu khóa nằm trong HSM hoặc thiết bị bảo vệ, sử dụng cơ chế tạo CSR được thiết bị hoặc dịch vụ quản lý khóa hỗ trợ. Không xuất khóa riêng chỉ để chạy một lệnh CSR thông thường.

## Bước 4: Kiểm tra CSR trước khi gửi

Trước khi gửi, kiểm tra chữ ký CSR và nội dung được yêu cầu:

```bash
openssl req -in server.csr -noout -verify -text
```

Rà soát các mục sau:

- Chữ ký CSR hợp lệ.
- Subject đúng với hồ sơ và mục đích yêu cầu.
- SAN chỉ chứa các DNS/IP/URI/email được phê duyệt và cần thiết.
- Khóa công khai và thuật toán đáp ứng profile của CA.
- Không có thuộc tính hoặc extension ngoài dự kiến.
- CSR không chứa khóa riêng hoặc bí mật.

Chữ ký CSR hợp lệ chỉ xác nhận yêu cầu được ký bằng khóa riêng tương ứng với khóa công khai bên trong. Nó không phải là quyết định phát hành và không thay thế thẩm tra của RA/CA.

Nếu CSR có SAN sai, không nên sửa văn bản CSR bằng trình soạn thảo. Hãy sửa cấu hình nguồn, tạo lại CSR và kiểm tra lại. Không được tự thêm SAN sau khi CA đã phát hành chứng chỉ; nội dung chứng chỉ phải do CA ký và quản lý.

## Bước 5: Gửi CSR và hoàn tất thẩm tra tại CA

Gửi CSR qua cổng đăng ký, giao diện quản trị hoặc quy trình được tổ chức phê duyệt. Kèm thông tin nghiệp vụ cần thiết như:

- Chủ sở hữu và nhóm chịu trách nhiệm.
- Dịch vụ, môi trường và endpoint sử dụng.
- Mục đích chứng chỉ và profile đề nghị.
- SAN được yêu cầu và bằng chứng quyền kiểm soát tên.
- Thời hạn hoặc chu kỳ theo chính sách.
- Thay đổi liên quan, ticket phê duyệt và kế hoạch triển khai.

RA/CA cần xác minh requester có quyền yêu cầu cho chủ thể và định danh đó. Việc CA có thể xác minh chữ ký CSR không chứng minh requester có quyền với mọi SAN trong CSR. CA không nên sao chép mù quáng mọi extension từ CSR sang chứng chỉ. Các thuộc tính như SAN, Key Usage, EKU, Basic Constraints, thời hạn và policy phải được tạo theo profile được kiểm soát.

Kết quả có thể là:

| Kết quả | Ý nghĩa | Việc tiếp theo |
|---|---|---|
| Approved/Issued | Yêu cầu được phê duyệt và chứng chỉ đã được ký | Nhận chứng chỉ, kiểm tra nội dung và chuỗi |
| Pending | Cần thêm bằng chứng hoặc phê duyệt | Bổ sung qua kênh chính thức và theo dõi owner |
| Rejected | Yêu cầu không đáp ứng chính sách hoặc quyền | Xác định nguyên nhân, sửa hồ sơ/CSR nếu hợp lệ rồi gửi lại |
| Issued with changes | CA cấp theo profile khác với yêu cầu ban đầu | So sánh từng thuộc tính; chỉ triển khai nếu kết quả vẫn đúng mục đích và được phê duyệt |

Không triển khai chứng chỉ có SAN, EKU, thời hạn hoặc chủ thể khác với yêu cầu đã phê duyệt mà chưa đánh giá tác động. Một chứng chỉ được CA ký hợp lệ vẫn có thể sai đối với dịch vụ dự kiến.

## Bước 6: Nhận và kiểm tra chứng chỉ được cấp

Sau khi CA phát hành, lưu chứng chỉ đầu cuối vào tệp riêng, ví dụ `server.crt`. Kiểm tra nội dung:

```bash
openssl x509 -in server.crt -noout -text
```

Đối chiếu ít nhất:

- Subject và SAN đúng với dịch vụ.
- Issuer là CA đã được phê duyệt.
- Serial number và fingerprint được ghi vào inventory.
- `Not Before` và `Not After` nằm trong thời hạn được duyệt.
- Key Usage và Extended Key Usage phù hợp với mục đích.
- Basic Constraints thể hiện đây là chứng chỉ đầu cuối, không phải CA.
- Thuật toán chữ ký, khóa công khai và tham số đáp ứng chính sách.
- Các extension và policy khác đúng profile.

Với chứng chỉ TLS máy chủ, SAN cần khớp tên mà client sử dụng. EKU thường phải cho phép server authentication theo profile; chứng chỉ dùng cho client authentication cần mục đích tương ứng. Không nên suy luận mục đích chỉ từ tên tệp hoặc Subject CN.

### Kiểm tra khóa riêng khớp với chứng chỉ

Chứng chỉ phải chứa khóa công khai tương ứng với khóa riêng đang được dịch vụ sử dụng. Có thể so sánh fingerprint của biểu diễn DER của khóa công khai:

```bash
openssl pkey -in server.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in server.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
```

Hai giá trị digest cần giống nhau. Nếu khác, có thể CSR được tạo từ khóa khác, chứng chỉ được cấp từ CSR khác hoặc tệp khóa/chứng chỉ bị nhầm. Không cố cài cặp không khớp; hãy xác định đúng CSR và yêu cầu CA xử lý theo quy trình.

Với khóa không thể xuất, thực hiện phép kiểm tra tương ứng bằng HSM hoặc thiết bị giữ khóa, hoặc dùng thao tác ký thử thách được phê duyệt để xác nhận chứng chỉ và khóa liên kết đúng. Không phá cơ chế bảo vệ bằng cách xuất khóa chỉ để so sánh.

## Bước 7: Xác định và cài đặt đầy đủ chuỗi chứng chỉ

Một chứng chỉ đầu cuối thường được CA trung gian ký; CA trung gian lại có thể được một CA khác ký cho đến trust anchor mà client đã cấu hình tin cậy. Chuỗi cần được sắp xếp theo đường dẫn từ chứng chỉ đầu cuối đi lên các CA trung gian.

Ví dụ cấu trúc:

```text
Trust store của client
└── Root CA (trust anchor)
    └── Intermediate CA 1
        └── Intermediate CA 2
            └── Server certificate
```

Máy chủ thường cần trình bày:

1. Chứng chỉ đầu cuối của máy chủ.
2. CA trung gian trực tiếp đã phát hành chứng chỉ đầu cuối.
3. Các CA trung gian tiếp theo nếu cần để nối đến trust anchor.

Thông thường, máy chủ không gửi root CA trong chuỗi TLS vì client cần có trust anchor được cài đặt hoặc phân phối qua kênh tin cậy riêng. Một số thiết bị hoặc sản phẩm có yêu cầu đóng gói riêng; cần tuân theo tài liệu và chính sách của endpoint, nhưng không được coi việc gửi root trong handshake là cách tạo trust an toàn.

### Tạo tệp full chain

Ví dụ, nếu có một CA trung gian:

```bash
cat server.crt intermediate-ca.crt > fullchain.pem
```

Nếu có nhiều CA trung gian, nối theo thứ tự: chứng chỉ đầu cuối trước, sau đó CA trung gian gần nhất, rồi các CA trung gian cấp trên. Không đưa khóa riêng vào `fullchain.pem`. Không thêm root CA trừ khi định dạng triển khai cụ thể yêu cầu và đã được phê duyệt; trust anchor phải được phân phối và xác minh riêng.

Để xem các chứng chỉ trong bundle:

```bash
openssl crl2pkcs7 -nocrl -certfile fullchain.pem | openssl pkcs7 -print_certs -noout
```

Lệnh này giúp đọc các chứng chỉ có trong bundle. Nó không tự chứng minh chuỗi được tin cậy; vẫn cần kiểm tra xác minh với root CA được phê duyệt.

### Xác minh đường dẫn chứng chỉ

Giả sử `root-ca.crt` là trust anchor đã được xác minh qua kênh quản trị tin cậy và `intermediate-ca.crt` chứa CA trung gian. Có thể kiểm tra chứng chỉ máy chủ như sau:

```bash
openssl verify -CAfile root-ca.crt -untrusted intermediate-ca.crt -purpose sslserver -verify_hostname api.example.test server.crt
```

Kết quả mong đợi là `server.crt: OK`. Nếu chuỗi có nhiều intermediate, cung cấp tất cả CA trung gian cần thiết trong tệp untrusted chain theo định dạng PEM. Lệnh xác minh cần dùng đúng trust anchor, hostname và mục đích thực tế.

Nếu xác minh thất bại, kiểm tra:

- Root CA có đúng fingerprint và nguồn tin cậy không.
- Có thiếu intermediate hoặc sắp xếp sai chain không.
- Chứng chỉ intermediate có còn hiệu lực và có quyền CA phù hợp không.
- SAN có khớp hostname client sử dụng không.
- EKU và Key Usage có phù hợp với server authentication không.
- Đồng hồ của máy kiểm tra có chính xác không.
- Chứng chỉ hoặc CA có bị thu hồi hoặc bị chính sách từ chối không.

Không giải quyết lỗi bằng cách thêm một root CA không rõ nguồn vào trust store hoặc tắt xác minh hostname/chữ ký.

## Bước 8: Cài chứng chỉ và chuỗi tại endpoint TLS

Mỗi máy chủ, gateway hoặc thiết bị có cách cấu hình riêng, nhưng nguyên tắc chung là cung cấp đúng ba thành phần logic:

- Chứng chỉ đầu cuối.
- Chuỗi CA trung gian mà endpoint cần trình bày.
- Khóa riêng tương ứng, được giữ và truy cập theo chính sách.

Một số endpoint nhận riêng đường dẫn `certificate` và `private key`; một số nhận `fullchain` và key riêng; một số dùng kho chứng chỉ hoặc thiết bị phần cứng. Cần xác định định dạng, thứ tự chain và cơ chế reload của sản phẩm. Không giả định mọi endpoint đều đọc cùng một tên tệp hoặc cấu trúc PEM.

Trước khi thay cấu hình:

1. Xác nhận endpoint và môi trường đích.
2. Sao lưu cấu hình hiện tại theo quy trình, bảo vệ bản sao có chứa đường dẫn hoặc bí mật.
3. Kiểm tra chứng chỉ, chain và khóa đã được xác minh.
4. Giới hạn quyền truy cập khóa riêng; chỉ tiến trình cần thiết mới đọc hoặc sử dụng được.
5. Cài bundle theo định dạng mà endpoint yêu cầu.
6. Reload/restart theo quy trình vận hành được phê duyệt.
7. Kiểm tra trạng thái dịch vụ và log khởi động.
8. Xác minh kết nối từ một client độc lập.

Không đặt khóa riêng trong thư mục công khai, kho mã nguồn, thư mục log hoặc bundle chứng chỉ. Với thiết bị phần cứng, cấu hình endpoint tham chiếu đúng key handle và kiểm tra quyền sử dụng thay vì sao chép khóa ra ngoài.

## Bước 9: Kiểm tra chuỗi được trình bày từ phía client

Sau khi cài đặt, kiểm tra endpoint thực sự gửi chứng chỉ và intermediate mong đợi. Một cấu hình cục bộ đúng không bảo đảm mọi node trong cụm đã được cập nhật.

Ví dụ dùng OpenSSL kiểm tra một endpoint TLS:

```bash
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts -verify_return_error -verify_hostname api.example.test -CAfile root-ca.crt
```

Rà soát kết quả:

- Chứng chỉ đầu tiên là chứng chỉ đầu cuối đúng.
- Các intermediate cần thiết được trình bày theo thứ tự phù hợp.
- Client xây dựng được đường dẫn đến root CA được tin cậy.
- Hostname khớp SAN.
- Xác minh không báo lỗi thời hạn, chữ ký, mục đích hoặc trạng thái theo cấu hình kiểm tra.
- Endpoint không còn trình bày chứng chỉ cũ ở một node hoặc vùng khác.

Nếu có load balancer, nhiều node hoặc nhiều vùng, kiểm tra từng điểm hoặc dùng hệ thống giám sát có thể chứng minh toàn bộ điểm sử dụng đã cập nhật. Kiểm tra một địa chỉ cân bằng tải duy nhất có thể chỉ chạm một node.

Sau xác minh TLS, thực hiện một kiểm tra nghiệp vụ an toàn để xác nhận ứng dụng vẫn hoạt động. TLS handshake thành công chỉ xác nhận kênh và chứng chỉ theo chính sách; nó không chứng minh authorization hoặc nghiệp vụ ứng dụng đúng.

## Bước 10: Ghi nhận và quản lý vòng đời

Sau khi cài đặt thành công, cập nhật inventory và hồ sơ thay đổi. Tối thiểu cần ghi:

- Subject, SAN, issuer, serial number và fingerprint.
- `Not Before`, `Not After`, Key Usage và EKU.
- CA trung gian và trust anchor liên quan.
- Dịch vụ, endpoint, môi trường và vị trí triển khai.
- Owner nghiệp vụ, owner kỹ thuật và nhóm hỗ trợ PKI.
- Vị trí tham chiếu khóa được bảo vệ, không ghi nội dung khóa riêng.
- Ngày cấp, ngày triển khai, người phê duyệt và quy trình gia hạn.
- Kết quả xác minh chain và endpoint sau triển khai.

Thiết lập cảnh báo trước hạn theo thời gian chuẩn và mức độ quan trọng. Gia hạn cần bắt đầu đủ sớm để có thời gian thẩm tra, phát hành, cài đặt và kiểm tra. Khi thay chứng chỉ, giữ lịch sử phiên bản và chỉ đánh dấu chứng chỉ cũ nghỉ sử dụng sau khi xác minh mọi điểm đã chuyển đổi.

## Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `CSR signature failure` hoặc CSR không xác minh được | CSR bị hỏng, tạo sai hoặc dữ liệu thay đổi sau khi ký | Tạo lại CSR từ cấu hình và khóa được kiểm soát; không sửa CSR thủ công |
| CA từ chối SAN | Không chứng minh được quyền kiểm soát tên hoặc tên ngoài phạm vi | Xác nhận owner, quyền DNS và profile; chỉ yêu cầu tên cần thiết |
| Chứng chỉ được cấp nhưng sai hostname | SAN trong CSR hoặc profile CA không đúng | Không triển khai; yêu cầu CA cấp lại theo quy trình |
| `unable to get local issuer certificate` | Thiếu intermediate hoặc trust store không có root phù hợp | Lấy intermediate từ nguồn CA tin cậy, xây dựng chain và xác minh lại |
| `self-signed certificate in certificate chain` | Client không tin root hoặc trust anchor sai | Xác minh fingerprint root qua kênh tin cậy và cấu hình trust đúng |
| `certificate has expired` hoặc `not yet valid` | Chứng chỉ thực sự hết hạn/chưa hiệu lực hoặc đồng hồ sai | Kiểm tra UTC, `Not Before`, `Not After` và nguồn thời gian |
| `hostname mismatch` | SAN không khớp tên client sử dụng | Cấp chứng chỉ có SAN đúng; không tắt hostname verification |
| `unsupported certificate purpose` | EKU/Key Usage không phù hợp | Yêu cầu CA cấp theo profile và mục đích đúng |
| Khóa không khớp chứng chỉ | Dùng nhầm private key hoặc CSR khác | So sánh public key; xác định đúng cặp và yêu cầu cấp lại nếu cần |
| Endpoint trình bày chain không đầy đủ | Cài chỉ leaf hoặc sai thứ tự intermediate | Cài full chain theo yêu cầu endpoint và kiểm tra từ client |
| Một số node vẫn dùng chứng chỉ cũ | Triển khai chưa đồng bộ hoặc reload thất bại | Kiểm tra từng node, trạng thái cấu hình và kết quả reload |
| TLS hoạt động nhưng ứng dụng từ chối | Lỗi authorization, principal mapping hoặc chính sách ứng dụng | Kiểm tra danh tính được ánh xạ và quyền; không quy lỗi cho chain nếu TLS đã xác minh |

## Bài thực hành tổng hợp trong môi trường lab

Thực hiện theo checklist sau với CA thử nghiệm và tên miền giả định được kiểm soát:

1. Xác định một hostname lab, owner, mục đích và CA thử nghiệm được tin cậy.
2. Tạo khóa riêng cho dịch vụ theo thuật toán và tham số được lab cho phép.
3. Tạo CSR chứa Subject và SAN đúng hostname.
4. Xác minh chữ ký CSR và đọc lại toàn bộ thuộc tính yêu cầu.
5. Gửi CSR đến CA lab; hoàn tất bước thẩm tra và phê duyệt.
6. Nhận chứng chỉ đầu cuối và CA trung gian từ nguồn được xác thực.
7. Kiểm tra SAN, issuer, serial, thời hạn, Key Usage, EKU và Basic Constraints.
8. Xác nhận public key trong chứng chỉ khớp với khóa riêng.
9. Xây dựng `fullchain.pem` theo thứ tự leaf trước, intermediate sau; giữ root trong trust store riêng.
10. Xác minh đường dẫn bằng trust anchor và hostname chính xác.
11. Cài chứng chỉ, chain và khóa riêng tại endpoint lab.
12. Kiểm tra từ client bằng SNI, hostname verification và trust store đã phê duyệt.
13. Thử một trường hợp âm trong lab, chẳng hạn hostname không khớp hoặc thiếu intermediate, và xác nhận client từ chối.
14. Ghi inventory, owner, fingerprint, serial, thời hạn và kết quả kiểm tra.
15. Lập kế hoạch gia hạn, thay khóa và thu hồi cho chứng chỉ lab.

### Câu hỏi tự đánh giá

- Vì sao CSR không chứa khóa riêng?
- Chữ ký CSR chứng minh điều gì và không chứng minh điều gì?
- Vì sao CA phải kiểm tra quyền đối với SAN thay vì sao chép toàn bộ extension từ CSR?
- Tại sao chứng chỉ đầu cuối cần đi kèm intermediate khi endpoint trình bày chuỗi?
- Vì sao root CA thường được giữ trong trust store của client thay vì gửi như một phần của TLS chain?
- Nếu `openssl verify` thành công nhưng client vẫn báo hostname mismatch, cần kiểm tra thuộc tính nào?
- Vì sao không được giải quyết lỗi chain bằng cách tắt xác minh chứng chỉ?
- Những thông tin nào cần lưu vào inventory và những bí mật nào tuyệt đối không được lưu?

## Tiêu chí hoàn thành và review thiết kế

Chỉ xem bài thực hành hoàn tất khi có thể xác nhận tất cả các điểm sau:

- Khóa riêng được tạo và bảo vệ theo chính sách; không bị gửi cho CA hoặc lưu trong kho không an toàn.
- CSR có chữ ký hợp lệ, Subject/SAN chính xác và không chứa thuộc tính ngoài phạm vi.
- CA đã thẩm tra requester, quyền đối với định danh và phát hành theo profile phù hợp.
- Chứng chỉ được cấp có issuer, thời hạn, SAN, Key Usage, EKU và Basic Constraints đúng.
- Public key trong chứng chỉ tương ứng với khóa riêng được triển khai.
- Full chain chứa leaf và các intermediate cần thiết theo đúng thứ tự.
- Trust anchor được xác minh độc lập và cài trong trust store phù hợp.
- Endpoint trình bày đúng chứng chỉ và chain; client xác minh hostname và mục đích thành công.
- Trường hợp sai chain hoặc sai hostname bị từ chối trong kiểm thử âm.
- Inventory có owner, vị trí, fingerprint/serial, thời hạn và kế hoạch gia hạn.
- Có quy trình thay thế, thu hồi và xác nhận các endpoint không còn dùng chứng chỉ cũ.

## Kết luận

Quy trình tạo CSR, cấp chứng chỉ và cài đặt chuỗi cần được thực hiện như một chuỗi kiểm soát liên tục: tạo và bảo vệ khóa, tạo CSR có proof of possession, kiểm tra nội dung, thẩm tra tại RA/CA, xác minh chứng chỉ được cấp, ghép leaf với các intermediate, cài đặt tại endpoint và kiểm tra từ phía client. OpenSSL là ví dụ về công cụ độc lập ngôn ngữ giúp đọc, kiểm tra và xác minh các cấu trúc PKI; quyết định phát hành và trust vẫn phải tuân theo chính sách của tổ chức. Một chứng chỉ chỉ sẵn sàng sử dụng khi danh tính, mục đích, khóa tương ứng, chuỗi tin cậy và endpoint đều được xác minh, đồng thời khóa riêng được bảo vệ trong suốt vòng đời.
