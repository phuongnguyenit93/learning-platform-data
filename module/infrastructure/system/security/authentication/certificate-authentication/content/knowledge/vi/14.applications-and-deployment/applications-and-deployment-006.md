# Chuyển tiếp danh tính qua hạ tầng tin cậy và ngăn giả mạo header

Trong nhiều kiến trúc, chứng chỉ máy khách được xác minh tại một điểm biên như load balancer, reverse proxy, API gateway hoặc ingress controller. Ứng dụng phía sau không trực tiếp kết thúc kết nối TLS ban đầu, nhưng vẫn cần biết danh tính đã được xác thực để áp dụng chính sách truy cập. Hạ tầng biên có thể chuyển tiếp thông tin danh tính qua HTTP header hoặc một assertion có cấu trúc.

Cách làm này tạo ra một ranh giới tin cậy mới. Header HTTP do máy khách gửi ban đầu là dữ liệu không đáng tin cậy; header do proxy xác thực và thiết lập sau khi kiểm tra chứng chỉ mới có thể được xem là bằng chứng từ hạ tầng tin cậy. Nếu proxy giữ nguyên header do máy khách tự gửi, hoặc backend cho phép kết nối trực tiếp bỏ qua proxy, kẻ tấn công có thể giả mạo danh tính bằng cách đặt các giá trị như `X-Authenticated-User`, `X-Client-Cert` hay `X-Forwarded-Client-Cert`.

Bài học trình bày cách chuyển tiếp danh tính qua hạ tầng tin cậy, thiết kế ranh giới proxy–backend và ngăn giả mạo header. Nội dung thuộc phạm vi bảo mật, xác thực bằng chứng chỉ và kiến trúc triển khai tổng quát, độc lập với ngôn ngữ lập trình và nền tảng cụ thể.

## 1. Vì sao cần chuyển tiếp danh tính?

Một hệ thống có thể gồm nhiều lớp:

- Client hoặc workload khởi tạo kết nối.
- Load balancer hoặc reverse proxy tiếp nhận TLS.
- API gateway hoặc ingress áp dụng chính sách ở lớp biên.
- Dịch vụ backend xử lý nghiệp vụ.
- Hệ thống định danh hoặc phân quyền cung cấp thông tin tài khoản và vai trò.

Nếu TLS kết thúc tại proxy, backend chỉ nhìn thấy kết nối từ proxy. Backend không tự động biết chứng chỉ máy khách ban đầu là gì hoặc đã được xác minh ra sao. Proxy cần truyền một biểu diễn danh tính để backend có thể gắn yêu cầu với chủ thể đã xác thực.

Ví dụ, proxy có thể chuyển tiếp:

- Định danh chủ thể đã được xác minh.
- Issuer và serial number của chứng chỉ.
- Fingerprint của chứng chỉ hoặc khóa công khai.
- Kết quả và ngữ cảnh xác thực.
- Danh sách nhóm hoặc thuộc tính đã được nguồn tin cậy xác nhận, nếu chính sách cho phép.

Mục tiêu là để backend nhận được thông tin đủ dùng cho phân quyền và kiểm toán, đồng thời biết rõ thông tin đó đến từ thành phần nào và được bảo vệ ra sao.

## 2. Mô hình TLS termination tại proxy

Trong mô hình TLS termination, client thiết lập TLS tới proxy. Proxy kiểm tra chứng chỉ máy khách nếu endpoint yêu cầu mutual TLS (mTLS), sau đó tạo một kết nối mới tới backend.

~~~text
Client                    Trusted Proxy / Gateway              Backend
  |                                  |                            |
  |--- TLS + client certificate --->|                            |
  |                                  |                            |
  |                         Validate certificate                  |
  |                         Verify proof of possession            |
  |                         Map certificate to identity           |
  |                                  |                            |
  |                                  |--- new protected channel -->|
  |                                  |    trusted identity metadata |
  |                                  |                            |
  |                                  |                    Apply authorization
  |                                  |                    Process request
  |                                  |                            |
~~~

Hai kết nối TLS là hai phiên riêng biệt. Chứng chỉ máy khách được xác minh ở kết nối client–proxy; backend không thể suy ra kết quả xác minh đó chỉ từ việc nó đang nhận kết nối TLS từ proxy.

Proxy cần chuyển tiếp thông tin xác thực theo một hợp đồng rõ ràng. Backend cần xác thực proxy và chỉ chấp nhận metadata danh tính từ đường đi đã được phê duyệt.

### TLS passthrough khác TLS termination

- **TLS passthrough:** proxy chuyển luồng TLS tới backend mà không giải mã. Backend trực tiếp thực hiện xác thực chứng chỉ máy khách.
- **TLS termination:** proxy kết thúc TLS, xác minh chứng chỉ và chuyển tiếp thông tin danh tính qua một kênh mới.
- **TLS re-encryption:** proxy kết thúc TLS từ client rồi thiết lập TLS mới tới backend. Đây là cách thường dùng để bảo vệ dữ liệu trên cả hai chặng.

Không nên gọi một header là bằng chứng xác thực chỉ vì nó được gửi qua kết nối TLS. Cần xác định ai tạo header, ai có thể sửa nó và backend xác thực nguồn gửi bằng cách nào.

## 3. Ranh giới tin cậy và các thành phần tham gia

Trong kiến trúc chuyển tiếp danh tính, proxy trở thành một thành phần xác thực có thẩm quyền. Backend tin kết quả do proxy cung cấp, vì vậy proxy cần được quản lý như một phần của hệ thống bảo mật.

| Thành phần | Trách nhiệm | Điều cần bảo vệ |
|---|---|---|
| Client | Cung cấp chứng chỉ và chứng minh quyền kiểm soát khóa riêng | Khóa riêng, danh tính và thiết bị |
| Proxy / gateway | Xác minh chứng chỉ, chuẩn hóa danh tính và tạo metadata chuyển tiếp | Cấu hình xác thực, trust store, quyền quản trị và kênh tới backend |
| Backend | Xác thực proxy, kiểm tra metadata và thực thi phân quyền | Không nhận danh tính từ nguồn không tin cậy |
| CA / PKI | Phát hành, gia hạn và thu hồi chứng chỉ | Khóa CA, chính sách cấp phát và trạng thái chứng chỉ |
| Identity provider / directory | Ánh xạ danh tính và cung cấp thuộc tính được phép | Nguồn dữ liệu, quyền thay đổi và tính chính xác |
| Hệ thống giám sát | Ghi nhận sự kiện và phát hiện bất thường | Tính toàn vẹn log và dữ liệu nhạy cảm |

Ranh giới tin cậy phải được mô tả bằng các điều kiện có thể kiểm chứng: danh tính proxy, kênh truyền, nguồn header được chấp nhận, quy tắc chuẩn hóa và hành vi khi xác minh thất bại.

## 4. Header HTTP không tự chứng minh danh tính

HTTP header là dữ liệu do bên gửi thông điệp cung cấp. Máy khách có thể tự đặt tên và giá trị header tùy ý, trừ những giới hạn do giao thức hoặc hạ tầng áp dụng.

Ví dụ, client có thể gửi:

~~~http
GET /admin/reports HTTP/1.1
Host: service.example.invalid
X-Authenticated-User: admin
X-Client-Cert-Verified: SUCCESS
X-Forwarded-Client-Cert: Subject="CN=security-admin"
~~~

Các giá trị này chỉ là dữ liệu do client khai báo. Chúng không chứng minh client đã trình bày chứng chỉ hợp lệ, sở hữu khóa riêng hay được cấp quyền quản trị.

Một header chỉ có thể được tin khi backend biết rằng:
1. Header được tạo hoặc ghi đè bởi proxy có thẩm quyền.
2. Proxy đã thực hiện các bước xác minh bắt buộc.
3. Client không thể gửi trực tiếp một giá trị tương đương tới backend.
4. Kênh proxy–backend bảo vệ nguồn gửi và tính toàn vẹn.
5. Backend kiểm tra đúng định dạng và ngữ cảnh của metadata.

Không được dùng sự hiện diện của một header làm điều kiện duy nhất để kết luận danh tính đã được xác thực.

## 5. Ngăn client tự giả mạo header danh tính

Quy tắc cốt lõi là proxy phải loại bỏ header danh tính do client cung cấp trước khi tạo header tin cậy của riêng nó. Việc chỉ thêm một header mới mà vẫn giữ giá trị cũ có thể tạo ra xung đột hoặc cho phép backend đọc nhầm nguồn.

Quy trình ở proxy:

1. Nhận yêu cầu từ client.
2. Xác định và loại bỏ mọi header danh tính thuộc danh sách được bảo vệ, bất kể cách viết hoa/thường.
3. Xác minh chứng chỉ máy khách nếu endpoint yêu cầu mTLS.
4. Kiểm tra đường dẫn chứng thực, thời hạn, trạng thái thu hồi, mục đích và danh tính tham chiếu theo chính sách.
5. Ánh xạ chứng chỉ đã xác minh sang định danh nội bộ.
6. Tạo header hoặc assertion mới từ kết quả xác minh.
7. Gửi yêu cầu tới backend qua kênh chỉ dành cho proxy tin cậy.

Ví dụ logic:

~~~text
incoming request
      |
      v
Remove client-supplied identity headers
      |
      v
Validate client certificate and proof of possession
      |
      v
Resolve verified identity
      |
      v
Create trusted identity metadata
      |
      v
Forward over authenticated proxy-to-backend channel
~~~

Danh sách header cần xóa phải bao phủ tất cả tên mà proxy, framework và backend có thể dùng để nhận diện người dùng. Không nên chỉ xóa một biến thể viết hoa/thường hoặc một tên header duy nhất nếu các thành phần có alias khác.

## 6. Quy tắc ghi đè thay vì nối thêm

Một số proxy có thể nối giá trị header mới vào giá trị đã nhận, hoặc giữ nhiều giá trị cùng tên. Điều này nguy hiểm với header danh tính vì các thành phần phía sau có thể diễn giải danh sách theo cách khác nhau.

Ví dụ:

~~~http
X-Authenticated-User: attacker
X-Authenticated-User: verified-user
~~~

Một lớp có thể chọn giá trị đầu tiên, lớp khác chọn giá trị cuối cùng, còn lớp khác ghép hai giá trị bằng dấu phẩy. Nếu proxy chỉ append danh tính đã xác minh, backend có thể đọc nhầm giá trị do client gửi.

Đối với header danh tính được proxy quản lý:
- Xóa toàn bộ giá trị đầu vào có cùng tên hoặc alias được bảo vệ.
- Thiết lập một giá trị chuẩn mới sau khi xác minh thành công.
- Từ chối hoặc chuẩn hóa có kiểm soát các trường hợp trùng lặp.
- Không dựa vào thứ tự header để phân biệt giá trị đáng tin.
- Định nghĩa một nguồn dữ liệu có thẩm quyền duy nhất cho mỗi thuộc tính.

Quy tắc này cần được kiểm thử qua toàn bộ chuỗi proxy, gateway, web server và framework ứng dụng.

## 7. Header danh tính thường gặp và giới hạn của chúng

Một số hệ thống sử dụng header để truyền danh tính hoặc chứng chỉ:

| Header ví dụ | Mục đích thường gặp | Rủi ro nếu tin trực tiếp |
|---|---|---|
| `X-Authenticated-User` | Tên tài khoản đã xác thực | Client tự khai tên tài khoản |
| `X-Remote-User` | Danh tính được proxy chuyển tiếp | Backend không xác minh nguồn header |
| `X-Client-Cert` | Thông tin chứng chỉ máy khách | Chứng chỉ có thể do client tự gửi trong header |
| `X-Forwarded-Client-Cert` | Thông tin chứng chỉ qua proxy | Chuỗi có thể bị giả mạo hoặc nối từ hop không tin cậy |
| `X-SSL-Client-Verify` | Kết quả xác minh TLS ở một số proxy | Chuỗi SUCCESS do client tự đặt nếu proxy không ghi đè |
| `X-Forwarded-For` | Địa chỉ IP client qua proxy | Không phải bằng chứng danh tính người dùng hoặc chứng chỉ |

Tên header không tạo ra bảo đảm mật mã. Cùng một header có thể được sử dụng an toàn trong một kiến trúc đóng và bị giả mạo trong kiến trúc khác.

`Forwarded` và `X-Forwarded-For` chủ yếu mô tả thông tin định tuyến hoặc địa chỉ ở các hop. Chúng không thay thế xác thực chứng chỉ, cũng không chứng minh một tài khoản đã đăng nhập.

## 8. Chỉ tin header từ proxy đã xác thực

Ngay cả khi proxy đã xóa và thiết lập lại header, backend vẫn cần biết yêu cầu thực sự đến từ proxy đó. Nếu backend có thể truy cập trực tiếp từ Internet hoặc mạng không tin cậy, client có thể bỏ qua proxy và tự gửi header giả.

Các biện pháp cần kết hợp:

- Chỉ mở endpoint backend trên mạng nội bộ hoặc segment dành riêng cho proxy.
- Dùng firewall, security group hoặc policy mạng để giới hạn nguồn kết nối.
- Bật mTLS giữa proxy và backend khi phù hợp.
- Backend xác minh chứng chỉ máy khách của proxy theo trust store riêng.
- Có thể dùng danh tính workload hoặc cơ chế xác thực dịch vụ tương đương.
- Tắt listener công khai hoặc đường truy cập thay thế không có xác thực.
- Không dùng riêng địa chỉ IP nguồn làm bằng chứng danh tính nếu có thể xác thực mật mã.

Kênh TLS proxy–backend bảo vệ tính toàn vẹn dữ liệu trên chặng đó và xác thực đầu cuối của kênh theo cấu hình. Tuy nhiên, TLS không tự xác nhận rằng một header cụ thể đã được tạo sau khi xác minh chứng chỉ client; điều này vẫn phụ thuộc cấu hình proxy và hợp đồng giữa các thành phần.

## 9. Mô hình nhiều proxy và chuỗi chuyển tiếp

Một yêu cầu có thể đi qua CDN, load balancer, ingress, API gateway và reverse proxy trước khi tới backend. Mỗi hop có thể thêm, xóa hoặc biến đổi header.

~~~text
Client
  |
  v
Edge Proxy
  |
  v
Load Balancer
  |
  v
API Gateway
  |
  v
Internal Service
~~~

Không nên tin mọi giá trị được thêm bởi bất kỳ hop nào chỉ vì nó có tên `X-Forwarded-*`. Cần xác định rõ:
- Những proxy nào thuộc miền tin cậy.
- Proxy nào thực hiện xác thực chứng chỉ.
- Proxy nào được phép ghi nhận hoặc thay đổi danh tính.
- Mỗi hop có xóa giá trị do nguồn không tin cậy gửi vào không.
- Backend xác thực hop cuối bằng cách nào.
- Có giới hạn số hop và quy tắc chọn nguồn metadata không.

Một mô hình an toàn thường để một điểm xác thực có thẩm quyền tạo ra identity assertion chuẩn. Các proxy trung gian chỉ chuyển tiếp assertion đó qua các kênh đã xác thực, hoặc phải xác thực lại và ký/đóng gói thông tin theo một hợp đồng rõ ràng. Không nên ghép các mảnh danh tính từ nhiều nguồn không có thứ tự tin cậy xác định.

## 10. Xác minh chứng chỉ trước khi tạo metadata

Proxy chỉ được tạo header danh tính sau khi hoàn tất kiểm tra chứng chỉ theo chính sách. Các bước có thể gồm:

1. Xây dựng đường dẫn chứng chỉ đến trust anchor được chấp nhận.
2. Xác minh chữ ký trên các chứng chỉ con.
3. Kiểm tra thời hạn `notBefore` và `notAfter`.
4. Kiểm tra trạng thái thu hồi bằng CRL, OCSP hoặc cơ chế được phê duyệt.
5. Kiểm tra Key Usage và Extended Key Usage phù hợp với xác thực máy khách.
6. Kiểm tra Subject Alternative Name hoặc định danh tham chiếu theo profile.
7. Kiểm tra thuật toán, kích thước khóa và chính sách CA.
8. Xác minh bằng chứng quyền kiểm soát khóa riêng trong handshake.
9. Áp dụng chính sách ánh xạ danh tính và điều kiện tài khoản.
10. Chỉ sau khi tất cả điều kiện bắt buộc đạt mới tạo metadata tin cậy.

Nếu chứng chỉ không hợp lệ, hết hạn, bị thu hồi hoặc sai mục đích, proxy phải từ chối xác thực hoặc áp dụng chính sách lỗi đã được phê duyệt. Không được đặt `X-Client-Cert-Verified: SUCCESS` chỉ vì client đã gửi một chứng chỉ có thể phân tích cú pháp.

## 11. Ánh xạ chứng chỉ sang danh tính nội bộ

Chứng chỉ có thể chứa Subject DN, SAN, URI, email hoặc định danh khác. Proxy cần quy tắc ánh xạ ổn định và tránh lấy trực tiếp một chuỗi do requester tự khai làm tên tài khoản.

Một quy trình ánh xạ có thể:
- Chọn trường định danh được phép theo certificate profile.
- Kiểm tra CA/Issuer thuộc danh sách được chấp nhận.
- Đối chiếu SAN với bản ghi người dùng, thiết bị hoặc workload.
- Kiểm tra trạng thái tài khoản và quan hệ sở hữu.
- Chuẩn hóa định dạng định danh theo quy tắc duy nhất.
- Từ chối nếu có nhiều kết quả hoặc ánh xạ mơ hồ.
- Lưu lại issuer, serial và fingerprint để truy vết credential cụ thể.

Không nên chỉ dựa vào Common Name nếu có thể có tên trùng, tên thay đổi hoặc Subject do nhiều CA cấp. SAN thường là nơi chứa định danh máy chủ hoặc các loại định danh khác theo profile, nhưng cần chọn đúng loại SAN và đúng chính sách cho chủ thể đang xác thực.

### Danh tính và quyền truy cập

Proxy có thể chuyển tiếp danh tính đã xác minh, nhưng backend vẫn phải thực hiện authorization. Ví dụ, `user-482` được xác thực không đồng nghĩa người đó có quyền đọc mọi báo cáo hoặc gọi mọi API quản trị.

Nếu proxy chuyển tiếp nhóm hoặc vai trò, các thuộc tính đó phải đến từ nguồn có thẩm quyền và có quy tắc cập nhật, thời hạn và thu hồi rõ ràng. Không nên coi mọi extension hoặc chuỗi Subject là quyền truy cập tự động.

## 12. Chọn thông tin nào để chuyển tiếp?

Không phải backend nào cũng cần toàn bộ chứng chỉ. Chuyển tiếp càng nhiều dữ liệu càng làm tăng kích thước header, rủi ro rò rỉ và độ phức tạp phân tích.

| Thông tin | Khi nào hữu ích | Lưu ý |
|---|---|---|
| Định danh nội bộ ổn định | Ánh xạ tài khoản và phân quyền | Chỉ tạo từ danh tính đã xác minh |
| Issuer + serial | Nhận diện một chứng chỉ cụ thể | Serial chỉ duy nhất trong phạm vi issuer |
| Fingerprint chứng chỉ | Truy vết một bản chứng chỉ cụ thể | Cần xác định thuật toán fingerprint |
| Fingerprint SPKI | Liên kết với khóa công khai | Có thể giữ nguyên qua lần cấp lại chứng chỉ dùng cùng khóa |
| Subject/SAN đã chuẩn hóa | Kiểm tra thuộc tính danh tính | Chọn đúng trường và tránh parse mơ hồ |
| Trạng thái xác minh | Cho biết bước PKI đã đạt | Phải do proxy tạo, không lấy từ client |
| Authentication context | Cho biết phương thức và mức bảo đảm | Cần định nghĩa giá trị, nguồn và thời hạn |
| Toàn bộ chứng chỉ hoặc chuỗi | Chỉ khi backend thực sự cần tự kiểm tra | Tăng kích thước, lộ metadata và rủi ro parse |

Ưu tiên chuyển tiếp định danh tối thiểu và thông tin truy vết cần thiết. Nếu backend cần xác minh chứng chỉ độc lập, hãy dùng định dạng và giao thức đã được chuẩn hóa, giới hạn kích thước và kiểm tra dữ liệu nghiêm ngặt.

## 13. Dùng assertion có chữ ký thay cho header rời rạc

Với hệ thống phân tán hoặc nhiều miền tin cậy, một assertion có chữ ký có thể cung cấp bảo đảm rõ hơn một tập header văn bản. Proxy hoặc dịch vụ xác thực tạo một token/assertion có chữ ký, chứa các claim cần thiết.

Các claim có thể gồm:
- `iss`: bên phát hành assertion.
- `sub`: định danh chủ thể đã xác minh.
- `aud`: backend hoặc dịch vụ đích được phép nhận assertion.
- `iat` và `exp`: thời điểm phát hành và hết hạn.
- `jti`: định danh duy nhất để hỗ trợ chống replay.
- `auth_time`: thời điểm xác thực.
- `amr` hoặc `acr`: phương thức hoặc mức bảo đảm xác thực nếu được định nghĩa.
- Fingerprint chứng chỉ hoặc định danh credential khi cần liên kết.

Backend phải xác minh chữ ký, issuer, audience, thời hạn, thuật toán, trạng thái khóa ký và các claim bắt buộc. Nếu assertion có thể dùng lại, cần thời hạn ngắn, ràng buộc giao dịch hoặc cơ chế phát hiện replay phù hợp.

Assertion có chữ ký không loại bỏ nhu cầu bảo vệ kênh truyền và cấu hình proxy. Nó giúp backend phát hiện việc sửa claim sau khi phát hành, nhưng không thể bảo vệ nếu khóa ký của proxy bị lộ hoặc backend tin sai issuer.

## 14. Phân biệt header metadata với assertion mật mã

| Tiêu chí | Header do proxy tạo | Assertion có chữ ký |
|---|---|---|
| Bảo vệ tính toàn vẹn | Dựa vào kênh proxy–backend và ranh giới mạng | Chữ ký bảo vệ nội dung assertion; thường vẫn cần kênh bảo vệ |
| Xác thực nguồn | Backend xác thực kết nối proxy | Backend xác minh issuer và khóa ký |
| Chống sửa claim | Phụ thuộc việc header không bị thay đổi trên đường truyền | Chữ ký phát hiện thay đổi nội dung |
| Audience | Cần quy ước hoặc cấu hình riêng | Có thể thể hiện trực tiếp trong claim |
| Thời hạn | Thường phụ thuộc phiên/kết nối và chính sách ứng dụng | Có thể đặt `iat`, `exp` rõ ràng |
| Chống replay | Cần nonce hoặc session binding riêng | Có thể dùng `jti`, nonce và kho trạng thái |
| Độ phức tạp | Đơn giản hơn trong một miền tin cậy nhỏ | Cần quản lý khóa ký, vòng đời token và xác minh claim |

Trong mạng nội bộ có một proxy được kiểm soát và backend chỉ chấp nhận mTLS từ proxy đó, header có thể đủ nếu thiết kế và vận hành đúng. Với hệ thống nhiều miền, nhiều hop hoặc yêu cầu xác minh độc lập, assertion có chữ ký có thể phù hợp hơn.

## 15. Chuẩn hóa header và chống parser confusion

Tên header HTTP không phân biệt chữ hoa/thường theo quy tắc giao thức. Một số thành phần có thể chuẩn hóa tên, ghép nhiều giá trị hoặc xử lý dấu phân cách khác nhau. Sự không nhất quán này tạo ra rủi ro parser confusion.

Các trường hợp cần xử lý:
- Header lặp lại với cùng tên.
- Biến thể chữ hoa/thường của header được bảo vệ.
- Giá trị rỗng hoặc chỉ chứa khoảng trắng.
- Nhiều giá trị phân tách bằng dấu phẩy.
- Dấu ngoặc kép hoặc ký tự escape trong giá trị.
- Giá trị chứa CR/LF hoặc ký tự điều khiển.
- Header quá dài hoặc có quá nhiều trường.
- Khác biệt giữa proxy, server HTTP và framework ứng dụng.

Chính sách an toàn:
1. Xác định một biểu diễn chuẩn cho mỗi thuộc tính danh tính.
2. Loại bỏ mọi bản sao do client cung cấp trước khi thiết lập giá trị tin cậy.
3. Từ chối giá trị trùng lặp hoặc mơ hồ nếu không có quy tắc chuẩn hóa được kiểm chứng.
4. Giới hạn độ dài và số lượng header.
5. Từ chối ký tự điều khiển và xử lý encoding theo một quy tắc duy nhất.
6. Kiểm thử cách mọi hop phân tích cùng một thông điệp.
7. Không để backend tự chọn giá trị đầu tiên hoặc cuối cùng theo hành vi mặc định không được tài liệu hóa.

Không nên tự viết parser chứng chỉ hoặc parser assertion bằng cách tách chuỗi header đơn giản. Dùng thư viện tuân thủ định dạng và áp dụng giới hạn tài nguyên.

## 16. Header injection và CRLF

Header injection xảy ra khi dữ liệu không được kiểm soát có thể tạo thêm header hoặc thay đổi cấu trúc thông điệp. Nếu proxy lấy Subject, SAN hoặc một thuộc tính khác rồi ghép trực tiếp vào header, ký tự điều khiển hoặc dữ liệu được mã hóa không đúng có thể làm sai cách phân tích.

Ví dụ dữ liệu nguy hiểm về mặt cấu trúc:

~~~text
verified-user
X-Authenticated-User: admin
~~~

Đây chỉ là ví dụ minh họa về việc dữ liệu có thể chứa nội dung giống header khác. Không được cho phép CR hoặc LF trong giá trị header do ứng dụng tạo. Cần:
- Dùng API header an toàn của proxy/framework thay vì ghép chuỗi thô.
- Kiểm tra và mã hóa giá trị theo định dạng được chọn.
- Không đưa toàn bộ Subject DN chưa chuẩn hóa vào header nếu backend không cần.
- Giới hạn độ dài và từ chối ký tự điều khiển.
- Kiểm thử các giá trị có dấu phẩy, dấu nháy, dấu gạch chéo và ký tự Unicode.
- Đảm bảo log và header không diễn giải dữ liệu theo hai cách khác nhau.

## 17. Chuyển tiếp chứng chỉ dạng PEM hoặc chuỗi mã hóa

Một số kiến trúc chuyển tiếp cả chứng chỉ hoặc chuỗi chứng chỉ trong header. Cách này giúp backend có thể tự kiểm tra, nhưng tạo thêm yêu cầu về encoding, kích thước và quyền riêng tư.

Rủi ro:
- Header có thể vượt giới hạn kích thước của proxy hoặc server.
- Chuỗi PEM có thể chứa xuống dòng và cần encoding chính xác.
- Một số hop có thể giải mã hoặc chuẩn hóa không nhất quán.
- Chứng chỉ có thể chứa thông tin cá nhân hoặc metadata nội bộ.
- Backend có thể parse chứng chỉ nhưng không xác minh chữ ký, đường dẫn hoặc trạng thái.
- Chuỗi chứng chỉ có thể bị cắt cụt hoặc sắp xếp sai.

Nếu cần chuyển tiếp chứng chỉ:
1. Dùng định dạng chuẩn được xác định rõ.
2. Áp dụng encoding không gây nhập nhằng.
3. Giới hạn số chứng chỉ và tổng kích thước.
4. Xác minh nguồn gửi qua mTLS hoặc assertion có chữ ký.
5. Backend vẫn phải xác minh chứng chỉ theo chính sách nếu nó tự chịu trách nhiệm xác thực.
6. Không coi dữ liệu PEM trong header là bằng chứng đã được proxy xác minh trừ khi có assertion đáng tin xác nhận kết quả đó.

Trong nhiều hệ thống, chuyển tiếp một định danh ổn định, issuer/serial và fingerprint là đủ. Chỉ chuyển toàn bộ chứng chỉ khi có nhu cầu cụ thể.

## 18. Không nhầm danh tính client với địa chỉ IP

Các header như `X-Forwarded-For` và `Forwarded` thường mang thông tin địa chỉ hoặc hop của yêu cầu. Chúng không phải bằng chứng xác thực người dùng.

Một địa chỉ IP có thể:
- Được chia sẻ bởi nhiều người dùng qua NAT.
- Thay đổi trong quá trình di chuyển mạng.
- Được proxy ghi lại theo nhiều hop.
- Bị giả mạo nếu backend tin header từ nguồn không đáng tin.
- Chỉ đại diện cho một gateway hoặc proxy trung gian.

Không ánh xạ IP thành danh tính chứng chỉ nếu không có một cơ chế định danh độc lập và có thẩm quyền. Khi cần ghi nhận cả IP và danh tính, lưu chúng thành các thuộc tính riêng với nguồn gốc và độ tin cậy riêng.

## 19. Xử lý xác thực thất bại và header bị thiếu

Backend cần hành vi xác định khi header danh tính không có, không hợp lệ hoặc không khớp ngữ cảnh.

| Tình huống | Hành vi nên áp dụng |
|---|---|
| Không có header danh tính ở endpoint yêu cầu xác thực | Từ chối hoặc yêu cầu xác thực theo luồng được định nghĩa |
| Header có giá trị nhưng proxy không xác thực client certificate | Không chấp nhận danh tính đó |
| Header do client tự gửi và proxy không ghi đè | Cấu hình proxy sai; từ chối và xử lý như sự cố |
| Header trùng lặp hoặc mơ hồ | Từ chối thay vì chọn ngẫu nhiên một giá trị |
| Chứng chỉ hết hạn hoặc bị thu hồi | Proxy từ chối xác thực theo chính sách |
| Proxy–backend mTLS thất bại | Backend không nhận yêu cầu như một yêu cầu từ proxy tin cậy |
| Assertion sai chữ ký hoặc audience | Từ chối assertion |
| Assertion hết hạn hoặc đã dùng lại | Từ chối theo chính sách chống replay |
| Danh tính không ánh xạ được | Từ chối hoặc đưa vào quy trình xử lý danh tính chưa đăng ký |
| Backend nhận yêu cầu trực tiếp ngoài proxy | Từ chối ở lớp mạng hoặc lớp xác thực dịch vụ |

Không được chuyển sang danh tính mặc định như `anonymous-admin` hoặc tiếp tục dùng giá trị header cũ khi xác minh thất bại. Nếu endpoint cho phép truy cập ẩn danh, đó phải là chính sách riêng, không phải fallback ngầm của xác thực chứng chỉ.

## 20. Phân quyền ở backend và nguyên tắc quyền tối thiểu

Proxy thường xác minh danh tính, còn backend quyết định quyền cho từng tài nguyên. Phân tách này giúp mỗi dịch vụ áp dụng chính sách nghiệp vụ mà không phải tự kết thúc TLS client ban đầu.

Backend cần:
- Xác minh nguồn metadata là proxy hoặc issuer được tin cậy.
- Ánh xạ subject sang tài khoản hoặc workload nội bộ.
- Kiểm tra trạng thái tài khoản, nhóm và quyền hiện tại.
- Áp dụng quyền tối thiểu cho từng endpoint và hành động.
- Không dùng một header role duy nhất để cấp quyền rộng nếu nguồn role chưa được xác thực.
- Kiểm tra lại quyền cho thao tác nhạy cảm.
- Xử lý việc thay đổi hoặc thu hồi danh tính trong phiên đang tồn tại.

Nếu proxy chuyển tiếp claim vai trò, backend cần xác định claim đó được lấy từ đâu, thời điểm cập nhật và có bị giới hạn theo audience hay không. Một chứng chỉ xác thực danh tính không tự động là quyết định ủy quyền.

## 21. Bảo vệ proxy như một thành phần xác thực

Proxy nắm trust store, cấu hình TLS, logic xóa/ghi đè header và có thể cả khóa ký assertion. Nếu proxy bị xâm nhập, kẻ tấn công có thể tạo metadata danh tính giả cho nhiều backend.

Các kiểm soát cần có:
- Giới hạn quyền quản trị và thay đổi cấu hình proxy.
- Bảo vệ khóa riêng dùng cho mTLS hoặc ký assertion.
- Quản lý trust store và cập nhật CA được chấp nhận.
- Tách môi trường thử nghiệm và sản xuất.
- Ghi audit cho thay đổi cấu hình và thao tác quản trị.
- Cập nhật phần mềm, vá lỗi và theo dõi lỗ hổng.
- Giám sát tỷ lệ xác thực thất bại, thay đổi header và hành vi bất thường.
- Có quy trình xoay vòng khóa, thay chứng chỉ proxy và thu hồi credential.
- Hạn chế quyền truy cập mạng của proxy tới backend.
- Kiểm thử cấu hình sau mỗi thay đổi liên quan đến xác thực.

Proxy cần được xem là một phần của trust boundary, không chỉ là thành phần định tuyến hiệu năng.

## 22. Quyền riêng tư và dữ liệu nhạy cảm trong header

Subject DN, SAN, email, tổ chức, serial number và fingerprint có thể là dữ liệu nhạy cảm hoặc có thể liên kết với một cá nhân hay thiết bị. Chuyển tiếp toàn bộ chứng chỉ qua nhiều dịch vụ có thể làm tăng phạm vi lộ thông tin.

Nguyên tắc giảm thiểu:
- Chỉ chuyển thuộc tính backend thực sự cần.
- Ưu tiên định danh nội bộ thay vì toàn bộ Subject.
- Tránh đưa chứng chỉ hoặc token vào URL và query string.
- Không ghi toàn bộ header danh tính vào log nếu không cần.
- Giới hạn quyền đọc log và thời gian lưu trữ.
- Che hoặc băm định danh khi phân tích không cần giá trị gốc.
- Không gửi metadata danh tính tới dịch vụ bên ngoài không có thẩm quyền.
- Có quy tắc xóa dữ liệu khi hết mục đích sử dụng.

Fingerprint vẫn có thể là dữ liệu liên kết và không nên mặc định là dữ liệu vô hại. Cần bảo vệ cả header, assertion và log theo phân loại dữ liệu của tổ chức.

## 23. Kiểm thử ngăn giả mạo header

Kiểm thử phải chứng minh client không thể tự quyết định danh tính mà backend chấp nhận.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Client gửi `X-Authenticated-User: admin` | Proxy xóa giá trị đầu vào; backend chỉ nhận danh tính do proxy thiết lập |
| Client gửi `X-Client-Cert-Verified: SUCCESS` | Giá trị bị loại bỏ; chỉ proxy có thể tạo trạng thái xác minh |
| Client gửi header danh tính trùng lặp | Proxy chuẩn hóa hoặc từ chối; backend không chọn tùy tiện |
| Client dùng biến thể chữ hoa/thường | Quy tắc xóa vẫn áp dụng |
| Client gửi nhiều giá trị phân tách bằng dấu phẩy | Không được hiểu nhầm thành danh tính đã xác minh |
| Client gửi header rỗng hoặc khoảng trắng | Xử lý theo quy tắc chuẩn; không fallback sang giá trị cũ |
| Client gửi CR/LF hoặc ký tự điều khiển | Từ chối hoặc loại bỏ theo chính sách an toàn |
| Client gửi chứng chỉ giả trong header | Không chấp nhận nếu chưa được proxy xác minh |
| Chứng chỉ thật nhưng hết hạn/bị thu hồi | Proxy không tạo danh tính tin cậy |
| Backend được gọi trực tiếp từ mạng không tin cậy | Kết nối bị chặn hoặc xác thực proxy thất bại |
| Kết nối proxy–backend dùng sai chứng chỉ | Backend từ chối |
| Proxy không thiết lập header sau xác minh | Backend từ chối endpoint yêu cầu danh tính |
| Assertion sai chữ ký hoặc sai audience | Backend từ chối |
| Assertion hết hạn hoặc replay | Backend từ chối |
| Proxy nhiều hop có một hop không tin cậy | Metadata từ hop đó không được chấp nhận |
| Người dùng bị thu hồi quyền sau khi phiên tạo | Backend áp dụng chính sách cập nhật hoặc thu hồi phiên |

Nên thực hiện kiểm thử tích hợp qua đúng chuỗi proxy và backend đang triển khai. Kiểm tra riêng từng thành phần có thể bỏ sót khác biệt parser hoặc cấu hình giữa các hop.

## 24. Quan sát, log và điều tra sự cố

Log cần giúp xác định danh tính đến từ đâu và proxy đã thực hiện bước nào. Không nên chỉ ghi một dòng “authenticated=true”.

Thông tin hữu ích:
- Request ID hoặc correlation ID.
- Danh tính nội bộ đã ánh xạ.
- Issuer, serial hoặc fingerprint credential khi cần truy vết.
- Danh tính proxy đã xác thực với backend.
- Kết quả xác minh chứng chỉ và chính sách được áp dụng.
- Nguồn metadata: header proxy, assertion hoặc cơ chế khác.
- Thời điểm xác thực và thời hạn assertion.
- Kết quả phân quyền ở backend.
- Lý do từ chối, header trùng lặp hoặc metadata sai định dạng.
- Hop hoặc thành phần tạo ra assertion nếu có nhiều proxy.

Không ghi khóa riêng, PIN, mật khẩu hoặc toàn bộ chứng chỉ vào log theo mặc định. Log phải có kiểm soát truy cập, bảo vệ tính toàn vẹn và đồng bộ thời gian. Nếu có sự cố giả mạo header, cần giữ lại bằng chứng đủ để xác định header ban đầu đến từ client hay được proxy tạo.

## 25. Ví dụ thiết kế an toàn

Giả sử một tổ chức dùng mTLS tại edge proxy. Proxy xác minh chứng chỉ máy khách, ánh xạ SAN đã được phê duyệt sang định danh workload và chuyển tiếp yêu cầu tới dịch vụ nội bộ.

Thiết kế:

1. Client chỉ kết nối tới edge proxy qua TLS.
2. Edge proxy yêu cầu client certificate.
3. Proxy xác minh chuỗi chứng thực, thời hạn, thu hồi, EKU và proof of possession.
4. Proxy loại bỏ mọi header danh tính do client gửi, bao gồm các alias đã quy định.
5. Proxy ánh xạ chứng chỉ sang định danh workload từ nguồn quản lý có thẩm quyền.
6. Proxy tạo assertion có chữ ký với issuer, subject, audience, thời hạn ngắn và credential fingerprint.
7. Proxy kết nối tới backend qua mTLS bằng chứng chỉ dịch vụ của proxy.
8. Backend xác minh chứng chỉ proxy và chữ ký assertion.
9. Backend kiểm tra audience, thời hạn, subject, trạng thái tài khoản và quyền endpoint.
10. Backend ghi log kết quả cùng request ID, không ghi bí mật.

~~~text
Client
  | TLS + client certificate
  v
Edge Proxy
  | Validate certificate + proof of possession
  | Strip all client-supplied identity headers
  | Map verified identity
  | Sign short-lived assertion
  |
  | mTLS + assertion
  v
Backend
  | Verify proxy identity
  | Verify assertion signature, issuer, audience, expiry
  | Apply authorization
  v
Application response
~~~

Nếu assertion có thể bị phát lại, cần ràng buộc với request hoặc phiên và có cơ chế chống replay phù hợp. Nếu backend chỉ tin header, kênh mTLS và giới hạn truy cập trực tiếp phải được triển khai đầy đủ. Mọi thành phần phải có cấu hình nhất quán về tên header, định dạng, nguồn tin cậy và hành vi khi lỗi.

## 26. Những lỗi kiến trúc thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Backend tin header do client gửi | Client tự giả mạo danh tính | Proxy xóa và ghi đè header; backend chỉ nhận từ proxy xác thực |
| Proxy append header thay vì replace | Giá trị giả và thật cùng tồn tại | Xóa mọi giá trị đầu vào rồi thiết lập một giá trị chuẩn |
| Backend có endpoint công khai bỏ qua proxy | Kẻ tấn công gửi trực tiếp header giả | Giới hạn mạng và yêu cầu mTLS từ proxy |
| Tin `X-Forwarded-For` như danh tính | IP bị nhầm với tài khoản | Tách thông tin mạng khỏi danh tính đã xác thực |
| Chỉ kiểm tra chuỗi header chứng chỉ | Chứng chỉ chưa được xác minh | Kiểm tra PKI và proof of possession tại điểm xác thực |
| Không kiểm tra SAN hoặc ánh xạ mơ hồ | Gán sai tài khoản | Dùng định danh chuẩn và nguồn ánh xạ có thẩm quyền |
| Tin mọi proxy trong chuỗi | Hop không tin cậy có thể chèn metadata | Xác định trust chain và xác thực từng hop |
| Parser khác nhau giữa các thành phần | Chọn nhầm giá trị header | Chuẩn hóa và kiểm thử duplicate/casing/encoding |
| Chuyển toàn bộ chứng chỉ không giới hạn | Header quá lớn hoặc lộ dữ liệu | Chuyển tối thiểu claim cần thiết và giới hạn kích thước |
| Không xác thực proxy–backend | Client giả mạo proxy | mTLS hoặc cơ chế xác thực workload |
| Assertion không có audience/thời hạn | Token bị dùng sai dịch vụ hoặc kéo dài | Kiểm tra issuer, audience, iat, exp và chống replay |
| Cấp quyền chỉ dựa trên danh tính | Danh tính hợp lệ có quyền quá rộng | Backend thực hiện authorization theo tài nguyên |
| Không giám sát thay đổi cấu hình proxy | Kẻ tấn công thay đổi logic tin cậy | Audit cấu hình, phân quyền quản trị và cảnh báo |

## 27. Checklist triển khai

Trước khi đưa chuyển tiếp danh tính vào sản xuất, hãy kiểm tra:

- Điểm nào kết thúc TLS và xác minh chứng chỉ máy khách?
- Proxy có kiểm tra proof of possession, đường dẫn, thời hạn, thu hồi và mục đích chứng chỉ không?
- Proxy có xóa mọi header danh tính do client cung cấp trước khi thiết lập giá trị mới không?
- Danh sách header được bảo vệ có bao gồm alias và biến thể chữ hoa/thường không?
- Header được ghi đè hay append?
- Có quy tắc xử lý header lặp, nhiều giá trị, CR/LF và giá trị quá dài không?
- Backend có thể truy cập trực tiếp từ nguồn không tin cậy không?
- Backend có xác thực proxy bằng mTLS hoặc cơ chế tương đương không?
- Mỗi hop trong chuỗi proxy có vai trò và mức tin cậy được xác định không?
- Danh tính được ánh xạ từ SAN hoặc thuộc tính có thẩm quyền nào?
- Backend có kiểm tra trạng thái tài khoản và quyền hiện tại không?
- Header metadata hay assertion có chữ ký phù hợp với mô hình tin cậy?
- Assertion có issuer, audience, thời hạn và chống replay không?
- Chỉ chuyển tiếp dữ liệu tối thiểu cần thiết không?
- Log có truy vết nguồn danh tính mà không làm lộ bí mật không?
- Có kiểm thử giả mạo header, bypass proxy, duplicate header và lỗi parser không?
- Có quy trình xoay vòng khóa, thay chứng chỉ proxy và ứng cứu khi proxy bị xâm nhập không?

## 28. Tình huống luyện tập

**Tình huống 1: Client gửi header quản trị**

Một client không có chứng chỉ hợp lệ gửi `X-Authenticated-User: admin`. Proxy chuyển tiếp nguyên header tới backend. Backend cấp quyền quản trị dựa trên giá trị đó. Lỗi nằm ở đâu?

Proxy không loại bỏ header do client cung cấp và backend tin dữ liệu không có nguồn xác thực. Proxy phải xóa giá trị đầu vào, chỉ tạo danh tính sau khi xác minh chứng chỉ; backend phải chỉ nhận metadata từ proxy đã xác thực.

**Tình huống 2: Proxy thêm giá trị sau header giả**

Client gửi `X-Remote-User: guest`. Proxy append `X-Remote-User: employee-17`. Backend đọc giá trị đầu tiên và nhận guest. Có thể giải quyết bằng cách yêu cầu backend đọc giá trị cuối không?

Không nên dựa vào thứ tự. Proxy cần xóa tất cả giá trị đầu vào và thiết lập một giá trị duy nhất. Backend nên từ chối header trùng lặp hoặc mơ hồ.

**Tình huống 3: Backend có đường truy cập trực tiếp**

Proxy đã cấu hình ghi đè header đúng, nhưng backend vẫn mở cổng công khai. Kẻ tấn công gọi backend trực tiếp và gửi header `X-Authenticated-User: administrator`. Cần kiểm soát nào?

Giới hạn backend chỉ nhận lưu lượng từ proxy tin cậy, dùng mTLS hoặc xác thực workload giữa hai thành phần và từ chối đường truy cập không có danh tính proxy hợp lệ.

**Tình huống 4: Chứng chỉ trong header chưa được xác minh**

Client gửi một chuỗi PEM trong `X-Client-Cert`. Backend parse được chứng chỉ và lấy Subject để làm tài khoản. Cách làm này có an toàn không?

Không. Parse thành công chỉ cho biết dữ liệu có cấu trúc chứng chỉ. Backend chưa chứng minh CA phát hành đáng tin, chữ ký hợp lệ, chứng chỉ còn hạn, chưa bị thu hồi hoặc người gửi kiểm soát khóa riêng. Chỉ chấp nhận chứng chỉ sau khi xác minh theo PKI và ràng buộc với phiên.

**Tình huống 5: Nhiều proxy nối tiếp**

Edge proxy xác minh client certificate và thêm header danh tính. Một proxy trung gian không thuộc miền tin cậy có thể sửa header trước khi yêu cầu tới backend. Backend nên làm gì?

Backend cần xác thực hop cuối và bảo đảm assertion hoặc metadata không thể bị sửa bởi hop không tin cậy. Có thể dùng assertion có chữ ký, mTLS giữa các hop được quản lý hoặc thiết kế lại đường truyền để chỉ các proxy được phê duyệt có thể chuyển tiếp danh tính.

**Tình huống 6: Assertion có chữ ký nhưng sai audience**

Proxy phát hành assertion hợp lệ cho dịch vụ A. Client chuyển assertion đó tới dịch vụ B, và dịch vụ B chỉ kiểm tra chữ ký. Có nên chấp nhận không?

Không. Backend phải kiểm tra audience. Chữ ký hợp lệ chứng minh assertion do issuer ký và chưa bị sửa, nhưng không chứng minh assertion dành cho dịch vụ B.

**Tình huống 7: Chứng chỉ hợp lệ nhưng tài khoản đã bị khóa**

Proxy xác minh chứng chỉ thành công và chuyển tiếp subject. Backend phát hiện tài khoản tương ứng đã bị khóa. Có thể tiếp tục vì PKI đã xác minh không?

Không. Xác thực chứng chỉ và trạng thái tài khoản là hai kiểm tra khác nhau. Backend phải áp dụng trạng thái danh tính và chính sách hiện tại; chứng chỉ hợp lệ không tự khôi phục quyền của tài khoản đã bị khóa.

**Tình huống 8: Header có CR/LF trong thuộc tính danh tính**

Một thuộc tính lấy từ chứng chỉ được ghép trực tiếp vào header. Dữ liệu chứa ký tự xuống dòng và làm xuất hiện header thứ hai trong thông điệp được chuyển tiếp. Cần xử lý thế nào?

Không ghép chuỗi thô. Proxy phải dùng API tạo header an toàn, từ chối ký tự điều khiển, chuẩn hóa giá trị theo định dạng đã chọn và kiểm thử toàn bộ chuỗi parser.

## 29. Quy trình ra quyết định

Khi thiết kế chuyển tiếp danh tính qua proxy hoặc gateway, hãy thực hiện theo trình tự:

1. **Xác định điểm xác thực:** chọn thành phần kết thúc TLS và chịu trách nhiệm xác minh client certificate.
2. **Xác định ranh giới tin cậy:** liệt kê proxy, gateway, backend và các hop được phép tạo hoặc chuyển tiếp danh tính.
3. **Xác minh chứng chỉ:** kiểm tra proof of possession, đường dẫn, thời hạn, thu hồi, mục đích và định danh.
4. **Ánh xạ danh tính:** dùng thuộc tính có thẩm quyền, từ chối trường hợp mơ hồ và liên kết với tài khoản hoặc workload.
5. **Loại bỏ đầu vào không tin cậy:** xóa mọi header danh tính do client gửi, bao gồm alias và bản sao.
6. **Tạo metadata chuẩn:** thiết lập một giá trị header duy nhất hoặc assertion có chữ ký với claim tối thiểu.
7. **Bảo vệ chặng backend:** dùng mTLS hoặc cơ chế xác thực workload và giới hạn đường truy cập trực tiếp.
8. **Xác minh tại backend:** kiểm tra proxy, issuer, audience, chữ ký, thời hạn, định dạng và ngữ cảnh.
9. **Phân quyền:** kiểm tra quyền hiện tại theo tài nguyên và hành động, không suy ra quyền chỉ từ chứng chỉ.
10. **Giám sát và kiểm thử:** ghi nguồn danh tính, phát hiện header bất thường, thử bypass proxy và kiểm tra replay.
11. **Quản lý vòng đời:** xoay vòng khóa proxy, cập nhật trust store, thu hồi credential và xử lý phiên khi có sự cố.

Chuyển tiếp danh tính chỉ an toàn khi backend tin đúng nguồn tạo metadata và proxy không để client kiểm soát các header mang ý nghĩa xác thực. Việc xác minh chứng chỉ tại edge phải được ràng buộc với một kênh proxy–backend đã xác thực, quy tắc xóa/ghi đè header rõ ràng và chính sách phân quyền độc lập. Khi các điều kiện này được kiểm soát, nhiều lớp hạ tầng có thể chia sẻ kết quả xác thực mà không biến header HTTP thành một lối giả mạo danh tính.
