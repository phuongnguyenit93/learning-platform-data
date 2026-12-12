# Kiểm tra bắt tay bằng openssl s_client và curl

Khi một kết nối HTTPS hoặc mTLS gặp lỗi, cần xác định lỗi xảy ra ở bước nào: phân giải tên, kết nối TCP, thương lượng TLS, lựa chọn chứng chỉ, xác minh chuỗi và danh tính, xác thực máy khách hay xử lý HTTP sau khi bắt tay. Hai công cụ dòng lệnh hữu ích cho việc này là `openssl s_client` và `curl`.

`openssl s_client` cho phép quan sát trực tiếp nhiều chi tiết của quá trình bắt tay TLS, chứng chỉ được máy chủ gửi, thông tin xác minh và một số tham số thương lượng. `curl` kiểm tra kết nối từ góc nhìn của một client HTTP thực tế, bao gồm TLS, xác minh tên máy chủ, chứng chỉ máy khách nếu có và phản hồi HTTP. Kết hợp hai công cụ giúp khoanh vùng lỗi mà không cần thay đổi chính sách bảo mật để làm kết nối thành công.

Bài học thuộc phạm vi xác thực chứng chỉ và bảo mật TLS nói chung, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Chuẩn bị trước khi kiểm tra

Trước tiên, xác định chính xác đích kết nối và điều kiện mong đợi:

- Tên DNS hoặc địa chỉ IP của dịch vụ.
- Cổng TCP, thường là `443` cho HTTPS.
- Tên máy chủ cần gửi trong SNI.
- Tên DNS hoặc IP cần được xác minh trong chứng chỉ.
- Phiên bản TLS được phép.
- CA gốc hoặc CA nội bộ cần tin cậy, nếu không dùng trust store mặc định.
- Kết nối có yêu cầu chứng chỉ máy khách (mTLS) hay không.
- Có yêu cầu ALPN, chẳng hạn HTTP/2 (`h2`), hay không.
- Máy khách đang chạy trong mạng nào, có proxy hoặc thiết bị kiểm tra TLS ở giữa hay không.

Kiểm tra phiên bản công cụ và backend TLS trước khi so sánh kết quả giữa các máy:

```sh
openssl version -a
curl -V
```

`curl -V` hiển thị phiên bản curl, thư viện TLS/backend được sử dụng và các tính năng được biên dịch. Hai máy có cùng phiên bản curl nhưng dùng backend TLS khác nhau có thể có khác biệt về trust store, thuật toán được hỗ trợ và cách hiển thị lỗi.

Đảm bảo đồng hồ hệ thống chính xác. Thời gian sai có thể khiến chứng chỉ bị đánh giá là chưa có hiệu lực hoặc hết hạn, đồng thời làm sai đánh giá freshness của dữ liệu trạng thái thu hồi.

## 2. Kiểm tra bắt tay cơ bản bằng openssl s_client

Lệnh cơ bản:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -showcerts \
  -verify_return_error \
  -verify_hostname service.example
```

Ý nghĩa các tùy chọn:

- `-connect`: địa chỉ và cổng TCP cần kết nối.
- `-servername`: tên SNI gửi trong ClientHello. Tùy chọn này quan trọng khi máy chủ phục vụ nhiều tên miền trên cùng địa chỉ IP.
- `-showcerts`: hiển thị các chứng chỉ máy chủ gửi trong handshake.
- `-verify_return_error`: yêu cầu s_client dừng khi gặp lỗi xác minh chứng chỉ, thay vì chỉ hiển thị lỗi rồi tiếp tục.
- `-verify_hostname`: xác minh tên DNS mong đợi với chứng chỉ máy chủ.

Khi kiểm tra một địa chỉ IP, dùng tùy chọn xác minh IP tương ứng, ví dụ `-verify_ip 192.0.2.10`, và bảo đảm chứng chỉ có SAN dạng IP phù hợp. Không thay việc xác minh IP bằng so khớp chuỗi Common Name.

Nếu cần dùng CA riêng, thêm đường dẫn CA bundle đã được xác minh:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -CAfile /path/to/approved-ca-bundle.pem \
  -verify_return_error \
  -verify_hostname service.example
```

Chỉ dùng CA bundle từ nguồn quản trị đáng tin cậy. Không thêm một CA lạ vào trust store chỉ để làm lệnh kiểm tra vượt qua.

### Đọc kết quả chính

Tùy phiên bản OpenSSL, đầu ra có thể chứa các trường tương tự:

```text
Protocol  : TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: ...
Verification: OK
Verify return code: 0 (ok)
```

Đây là ví dụ minh họa; tên trường và định dạng có thể khác theo phiên bản. Cần kiểm tra:

- Phiên bản TLS được thương lượng.
- Cipher suite được chọn.
- Chứng chỉ peer và chuỗi được gửi.
- Kết quả xác minh đường dẫn và tên máy chủ.
- Cảnh báo hoặc lỗi handshake.
- ALPN được chọn, nếu có.

`Verify return code: 0 (ok)` cho biết phép xác minh được thực hiện bởi lệnh đó đã thành công theo trust configuration đang dùng. Nó không chứng minh ứng dụng có quyền truy cập tài nguyên, cũng không thay thế việc kiểm tra cấu hình và chính sách ở các thành phần khác.

## 3. Hiểu đúng tùy chọn -showcerts

`-showcerts` hiển thị danh sách chứng chỉ mà peer gửi trong handshake. Danh sách này hữu ích để xem server có gửi chứng chỉ đầu cuối và các CA trung gian cần thiết hay không.

Tuy nhiên, danh sách được gửi không đồng nghĩa với đường dẫn tin cậy cuối cùng mà OpenSSL đã xây dựng. Trust anchor thường được lấy từ trust store cục bộ và thường không được gửi bởi server. Vì vậy:

- Thấy chứng chỉ trung gian trong đầu ra không tự chứng minh nó được tin cậy.
- Không thấy CA gốc trong danh sách server gửi không nhất thiết là lỗi; thông thường server không cần gửi root CA.
- Một chuỗi có thể được xây dựng nhờ chứng chỉ trung gian đã có trong trust store hoặc nguồn khác.
- Cần đọc kết quả verify cùng với danh sách chứng chỉ, không kết luận chỉ từ số lượng chứng chỉ được in ra.

Nếu chuỗi không hợp lệ, kiểm tra issuer/subject, chữ ký, thời hạn, Basic Constraints, Key Usage, Name Constraints và trust anchor. Với CA nội bộ, xác nhận CA bundle được sử dụng là đúng phiên bản và đến từ kênh được phê duyệt.

## 4. Kiểm tra SNI và danh tính máy chủ

Một địa chỉ IP có thể phục vụ nhiều máy chủ ảo. SNI cho phép client cho biết tên dịch vụ mong muốn trong ClientHello để server chọn chứng chỉ phù hợp.

Ví dụ, khi kiểm tra `service.example` trên một IP cụ thể, vẫn gửi tên dịch vụ làm SNI:

```sh
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername service.example \
  -verify_return_error \
  -verify_hostname service.example
```

Nếu bỏ `-servername`, server có thể trả chứng chỉ mặc định của listener. Chứng chỉ mặc định có thể không khớp tên dịch vụ, dù server có chứng chỉ đúng cho virtual host khác.

Kiểm tra các điểm sau:

1. Tên SNI client gửi có đúng với hostname dự kiến không?
2. Chứng chỉ server trả về có SAN DNS chứa tên đích hoặc wildcard hợp lệ không?
3. Nếu kết nối bằng IP, chứng chỉ có SAN IP tương ứng không?
4. Listener hoặc virtual host có được cấu hình đúng chứng chỉ không?
5. Có proxy hoặc gateway nào thay đổi SNI hoặc kết thúc TLS ở giữa không?

SNI chỉ giúp server chọn chứng chỉ; nó không thay thế việc client xác minh tên đích. Client vẫn phải kiểm tra chứng chỉ có đại diện đúng hostname hoặc IP mong đợi hay không.

## 5. Giới hạn kiểm tra theo phiên bản TLS

Có thể ép s_client thử một phiên bản cụ thể để khoanh vùng khả năng tương thích:

```sh
openssl s_client -connect service.example:443 -servername service.example -tls1_2 -verify_return_error -verify_hostname service.example
openssl s_client -connect service.example:443 -servername service.example -tls1_3 -verify_return_error -verify_hostname service.example
```

Nếu một phiên bản thành công và phiên bản kia thất bại, so sánh chính sách và khả năng hỗ trợ của hai phía. Không kết luận rằng phiên bản thành công là phiên bản nên dùng nếu nó thấp hơn mức an toàn mà tổ chức yêu cầu.

Các nhóm tham số cần kiểm tra riêng:

- Cipher suites được cho phép.
- Signature schemes được hỗ trợ cho chữ ký handshake.
- Thuật toán ký trên chứng chỉ trong chuỗi.
- Supported groups và đường cong.
- Loại khóa, kích thước khóa và tham số của chứng chỉ.
- Chính sách của provider hoặc thiết bị bảo vệ khóa.

Với TLS 1.3, cipher suite không xác định loại khóa chứng chỉ hoặc signature scheme. Vì vậy, không nên chỉ thay cipher suite khi lỗi thực tế nằm ở danh sách chữ ký hoặc chứng chỉ được chọn.

## 6. Kiểm tra ALPN

ALPN (Application-Layer Protocol Negotiation) cho phép hai bên thống nhất giao thức ứng dụng trên kênh TLS, ví dụ HTTP/2 hoặc HTTP/1.1.

Có thể yêu cầu s_client đề xuất một số giao thức:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -alpn h2,http/1.1 \
  -verify_return_error \
  -verify_hostname service.example
```

Đầu ra có thể cho biết ALPN protocol được chọn. Nếu TLS handshake thành công nhưng không có giao thức ứng dụng chung, lỗi có thể xuất hiện ở bước xử lý giao thức sau handshake hoặc client có thể không hoạt động như mong đợi. Phân biệt lỗi ALPN với lỗi xác minh chứng chỉ.

## 7. Yêu cầu và kiểm tra OCSP stapling

Tùy chọn `-status` yêu cầu server gửi OCSP stapling nếu hỗ trợ:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -status \
  -verify_return_error \
  -verify_hostname service.example
```

Quan sát xem server có gửi OCSP response hay không và phản hồi có thể được phân tích hay không. “Không có OCSP response” không tự động chứng minh chứng chỉ đã bị thu hồi; có thể server không bật stapling hoặc đường dẫn triển khai không cung cấp phản hồi. Nếu chính sách yêu cầu stapling, cần kiểm tra yêu cầu đó riêng.

Một OCSP response được gửi kèm cũng cần được kiểm tra về chữ ký, responder, chứng chỉ liên quan và thời gian `thisUpdate`/`nextUpdate`. Stapling không thay thế xác minh chuỗi, danh tính hoặc thời hạn chứng chỉ.

## 8. Kiểm tra xác thực máy khách (mTLS)

Khi server yêu cầu chứng chỉ máy khách, có thể cung cấp chứng chỉ và khóa tương ứng cho s_client:

```sh
openssl s_client \
  -connect mtls.example:443 \
  -servername mtls.example \
  -cert /path/to/client-cert.pem \
  -key /path/to/client-key.pem \
  -CAfile /path/to/approved-server-ca.pem \
  -verify_return_error \
  -verify_hostname mtls.example
```

Các điểm cần xác nhận:

- Chứng chỉ máy khách được chọn và gửi trong handshake.
- Chứng chỉ có chuỗi tin cậy mà server chấp nhận.
- EKU phù hợp với xác thực máy khách theo hồ sơ, thường là `clientAuth` nếu được yêu cầu.
- KU cho phép thao tác mật mã thực tế; cơ chế chữ ký thường cần `digitalSignature` khi KU hiện diện và chính sách áp dụng.
- Khóa riêng tương ứng truy cập được và tạo được chữ ký CertificateVerify.
- Server xác minh được danh tính máy khách và ánh xạ sang principal đúng.
- Chính sách phân quyền của ứng dụng cho phép hành động được thử.

Nếu khóa riêng được mã hóa, OpenSSL có thể yêu cầu passphrase tương tác. Không đưa passphrase vào dòng lệnh, script, log hoặc lịch sử shell. Không sao chép khóa riêng sản xuất sang máy chẩn đoán chỉ để thử kết nối; ưu tiên khóa thử nghiệm hoặc cơ chế ký được quản lý an toàn.

## 9. Kiểm tra HTTPS bằng curl

Lệnh cơ bản:

```sh
curl -v --connect-timeout 5 --max-time 20 https://service.example/
```

`-v` hiển thị thông tin kết nối và quá trình TLS ở mức verbose. `--connect-timeout` giới hạn thời gian thiết lập kết nối và `--max-time` giới hạn tổng thời gian thao tác.

Quan sát:

- Địa chỉ IP mà curl kết nối tới.
- SNI hoặc hostname được dùng theo URL.
- Backend TLS và kết quả xác minh chứng chỉ.
- Phiên bản TLS, cipher và ALPN nếu backend hiển thị.
- Phản hồi HTTP sau khi TLS hoàn tất.

Một lệnh curl có thể thất bại trước TLS vì DNS hoặc TCP; cũng có thể bắt tay TLS thành công nhưng nhận HTTP 401, 403 hoặc 404. Đây là các lớp lỗi khác nhau.

### Dùng CA nội bộ được phê duyệt

```sh
curl -v --cacert /path/to/approved-ca-bundle.pem https://service.internal.example/
```

`--cacert` chỉ định CA bundle dùng để xác minh peer. Xác nhận file CA đúng nguồn và đúng phạm vi. Nếu curl dùng backend TLS với trust store riêng, kết quả có thể khác công cụ hoặc ứng dụng khác.

### Kiểm tra một IP cụ thể nhưng giữ hostname

```sh
curl -v --resolve service.example:443:203.0.113.10 https://service.example/
```

`--resolve` ánh xạ hostname và cổng tới IP được chỉ định trong lần chạy đó. URL vẫn giữ hostname, do đó curl có thể gửi SNI và xác minh danh tính theo hostname. Cách này hữu ích để kiểm tra một node hoặc địa chỉ cụ thể mà không thay đổi cấu hình DNS.

Không thay URL bằng địa chỉ IP nếu mục tiêu là kiểm tra chứng chỉ theo hostname, trừ khi đang cố ý kiểm tra SAN IP.

## 10. Kiểm tra mTLS bằng curl

Nếu dịch vụ yêu cầu chứng chỉ máy khách:

```sh
curl -v \
  --cert /path/to/client-cert.pem \
  --key /path/to/client-key.pem \
  --cacert /path/to/approved-server-ca.pem \
  https://mtls.example/
```

Nếu chứng chỉ và khóa được đóng gói theo định dạng được curl hỗ trợ, có thể cần chỉ định loại chứng chỉ phù hợp. Kiểm tra `curl -V` và tài liệu của backend TLS để biết định dạng được hỗ trợ.

Phân biệt các lỗi:

- Không cung cấp chứng chỉ khi server yêu cầu: server có thể từ chối bắt tay.
- Chứng chỉ không được CA của server tin cậy: xác minh phía server thất bại.
- Chứng chỉ sai EKU/KU hoặc sai danh tính: server từ chối theo chính sách.
- Khóa riêng không đọc được hoặc không khớp: curl có thể báo lỗi chứng chỉ máy khách cục bộ trước hoặc trong handshake.
- Chứng chỉ được chấp nhận nhưng principal không có quyền: TLS có thể thành công, sau đó ứng dụng trả lỗi phân quyền.

Không chia sẻ file khóa riêng hoặc passphrase trong báo cáo lỗi. Khi cần tái hiện, dùng chứng chỉ và khóa thử nghiệm có phạm vi quyền hạn hẹp.

## 11. Giới hạn phiên bản TLS với curl

Có thể giới hạn phiên bản TLS để so sánh:

```sh
curl -v --tlsv1.2 --tls-max 1.2 https://service.example/
curl -v --tlsv1.3 --tls-max 1.3 https://service.example/
```

Tùy phiên bản curl và backend TLS, khả năng hỗ trợ có thể khác nhau. `--tlsv1.2` đặt mức tối thiểu là TLS 1.2 trong nhiều phiên bản curl; kết hợp `--tls-max 1.2` để giới hạn tối đa ở TLS 1.2 khi cần kiểm tra chính xác phiên bản đó. Tương tự với TLS 1.3 nếu bản curl/backend hỗ trợ.

Nếu chỉ một phiên bản thất bại, kiểm tra chính sách và khả năng tương thích của peer. Không bật lại TLS hoặc thuật toán đã lỗi thời chỉ để làm cho phép thử thành công.

## 12. Kiểm tra trạng thái OCSP stapling bằng curl

Một số backend curl hỗ trợ `--cert-status` để yêu cầu và xác minh OCSP stapling:

```sh
curl -v --cert-status https://service.example/
```

Tùy backend, lệnh có thể báo lỗi nếu server không gửi phản hồi stapling hoặc phản hồi không hợp lệ. Nếu tính năng không được hỗ trợ, curl có thể báo tùy chọn không khả dụng hoặc không thực hiện kiểm tra như mong đợi. Luôn kiểm tra `curl -V` và tài liệu của backend trước khi diễn giải kết quả.

`--cert-status` kiểm tra OCSP stapling, không đồng nghĩa curl đã truy vấn mọi nguồn CRL/OCSP theo chính sách nội bộ. Không có stapling cũng không tự chứng minh chứng chỉ bị thu hồi; cần phân biệt “không có dữ liệu”, “không xác minh được” và “đã thu hồi”.

## 13. Phân biệt lỗi TLS và lỗi HTTP

curl trả mã thoát cho lỗi truyền tải hoặc TLS, đồng thời hiển thị mã trạng thái HTTP nếu nhận được phản hồi. Mã HTTP không phải mã thoát của curl.

| Kết quả quan sát | Lớp có thể liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Không phân giải được hostname | DNS | Kiểm tra tên, resolver và cấu hình mạng |
| Không mở được kết nối TCP | Mạng, firewall hoặc listener | Kiểm tra IP, cổng, route và trạng thái dịch vụ |
| Lỗi xác minh chứng chỉ, thường là curl error 60 | Trust chain, thời hạn hoặc hostname | Kiểm tra CA bundle, chuỗi và SAN |
| Lỗi kết nối SSL/TLS, thường là curl error 35 | Thương lượng TLS hoặc handshake | Kiểm tra phiên bản, cipher, signature schemes và log hai phía |
| Lỗi chứng chỉ máy khách cục bộ, có thể là error 58 | File chứng chỉ/khóa hoặc cấu hình client cert | Kiểm tra định dạng, quyền đọc, cặp khóa và passphrase |
| HTTP 401 | Xác thực ở tầng ứng dụng | Kiểm tra token, danh tính hoặc yêu cầu đăng nhập sau TLS |
| HTTP 403 | Phân quyền ở tầng ứng dụng | Kiểm tra principal, vai trò và chính sách tài nguyên |
| HTTP 404 | Định tuyến hoặc tài nguyên | Kiểm tra path, host và cấu hình ứng dụng |
| HTTP 5xx | Lỗi xử lý phía server hoặc upstream | Kiểm tra log ứng dụng và dịch vụ phụ thuộc |

Các mã lỗi cụ thể có thể khác theo phiên bản curl và backend. Dùng thông báo đầy đủ cùng log phía server thay vì chỉ dựa vào một con số.

## 14. So sánh kết quả openssl s_client và curl

Hai công cụ có mục tiêu khác nhau nên kết quả không nhất thiết giống hệt nhau:

| Khía cạnh | openssl s_client | curl |
| --- | --- | --- |
| Mục tiêu chính | Quan sát và thử nghiệm TLS handshake | Thực hiện yêu cầu HTTP/HTTPS thực tế |
| SNI | Có thể đặt trực tiếp bằng `-servername` | Thường lấy từ hostname trong URL; có thể dùng `--resolve` để thử IP cụ thể |
| Xác minh hostname | Dùng `-verify_hostname` hoặc `-verify_ip` | Thực hiện theo URL và cấu hình xác minh mặc định |
| Trust store | Có thể chỉ định `-CAfile` | Có thể dùng trust store backend hoặc `--cacert` |
| Chứng chỉ máy khách | `-cert` và `-key` | `--cert` và `--key` |
| HTTP | Không phải client HTTP đầy đủ; dữ liệu gửi sau handshake cần thao tác riêng | Gửi HTTP và hiển thị phản hồi |
| ALPN | Có thể đề xuất bằng `-alpn` | Backend và URL quyết định khả năng HTTP/2, HTTP/1.1 hoặc giao thức khác |
| OCSP stapling | `-status` yêu cầu hiển thị phản hồi | `--cert-status` kiểm tra nếu backend hỗ trợ |

Nếu s_client thành công nhưng curl thất bại, hãy kiểm tra khác biệt về trust store, backend TLS, proxy, ALPN, client certificate và xác minh hostname. Nếu curl thành công nhưng s_client thất bại, có thể s_client đang dùng CA bundle hoặc tham số kiểm tra khác với curl.

Đảm bảo hai phép thử dùng cùng hostname, IP, SNI, CA, phiên bản TLS và yêu cầu chứng chỉ trước khi so sánh.

## 15. Các lỗi thường gặp khi chẩn đoán

| Lỗi | Vì sao gây hiểu nhầm | Cách làm đúng |
| --- | --- | --- |
| Bỏ `-servername` khi kiểm tra server nhiều virtual host | Server có thể trả chứng chỉ mặc định khác tên | Gửi SNI đúng với hostname cần kiểm tra |
| Dùng `-showcerts` rồi kết luận chuỗi đã tin cậy | Đây là danh sách server gửi, không phải trust path cuối cùng | Đọc kết quả verify và kiểm tra trust store |
| Không dùng `-verify_return_error` | s_client có thể tiếp tục sau khi hiển thị lỗi xác minh | Bật tùy chọn này khi cần phép thử xác minh nghiêm ngặt |
| Dùng curl `-k`/`--insecure` để kết luận kết nối an toàn | Tùy chọn này bỏ qua xác minh peer | Giữ xác minh bật; chỉ dùng trong thử nghiệm cô lập để chẩn đoán một giả thuyết và không coi kết quả là thành công bảo mật |
| Chỉ kiểm tra cipher suite | Bỏ sót signature schemes, nhóm, loại khóa hoặc thuật toán chuỗi | Kiểm tra từng nhóm tham số và phiên bản TLS |
| Dùng IP trong URL khi cần kiểm tra hostname | SNI và xác minh danh tính có thể thay đổi | Dùng hostname trong URL và `--resolve` để ghim IP |
| Cho rằng HTTP 403 là lỗi TLS | TLS có thể đã thành công; ứng dụng từ chối quyền | Kiểm tra principal và chính sách phân quyền |
| Cho rằng curl exit code 0 nghĩa HTTP thành công | curl có thể nhận HTTP 4xx/5xx mà không coi là lỗi truyền tải | Đọc mã HTTP; dùng tùy chọn phù hợp nếu cần coi HTTP error là thất bại |
| Đưa passphrase vào command line | Có thể lộ qua lịch sử shell hoặc danh sách tiến trình | Dùng prompt tương tác hoặc cơ chế quản lý bí mật an toàn |
| Chia sẻ verbose log không rà soát | Có thể lộ URL nội bộ, header, cookie hoặc dữ liệu nhạy cảm | Khử dữ liệu nhạy cảm trước khi chia sẻ |

## 16. Quy trình thực hành theo từng bước

Một quy trình chẩn đoán tham khảo:

1. Ghi lại hostname, IP, cổng, thời điểm và mạng nguồn.
2. Chạy `openssl s_client` với SNI, `-showcerts`, `-verify_return_error` và xác minh hostname.
3. Kiểm tra phiên bản TLS, cipher suite, chuỗi được gửi, verify result và cảnh báo.
4. Nếu cần, lặp lại với CA bundle đã được phê duyệt hoặc giới hạn phiên bản TLS để khoanh vùng.
5. Nếu dùng mTLS, thêm chứng chỉ và khóa máy khách thử nghiệm; kiểm tra EKU/KU và quyền kiểm soát khóa.
6. Chạy curl tới cùng hostname với xác minh mặc định, sau đó dùng `--cacert` nếu dịch vụ dùng CA nội bộ.
7. Nếu cần thử một node cụ thể, dùng `--resolve` để giữ hostname và SNI.
8. So sánh TLS handshake với kết quả HTTP; xác định lỗi thuộc mạng, TLS, xác thực ứng dụng hay phân quyền.
9. Đối chiếu log phía server bằng thời điểm và mã tương quan nếu có.
10. Chỉ thay đổi một yếu tố đã xác định; chạy lại cả phép thử thành công và phép thử âm tính.
11. Ghi kết quả, phiên bản công cụ, backend TLS, lệnh đã dùng và lý do kết luận; loại bỏ bí mật trước khi lưu hoặc chia sẻ log.

## 17. Bài tập thực hành

Thực hiện các phép thử trên một dịch vụ thử nghiệm mà bạn được phép kiểm tra. Không thực hiện quét hoặc thử xác thực với hệ thống không thuộc phạm vi được ủy quyền.

### Bài tập A: kiểm tra chứng chỉ máy chủ

- Dùng s_client kết nối tới hostname với SNI và xác minh hostname.
- Ghi phiên bản TLS, cipher suite, issuer, serial và kết quả verify.
- Kiểm tra SAN của chứng chỉ có chứa hostname mong đợi không.
- Dùng curl gửi một yêu cầu HTTPS tới cùng hostname và so sánh kết quả.

Kết quả cần đạt: phân biệt được bắt tay TLS thành công với phản hồi HTTP thành công; giải thích được chứng chỉ có được xác minh đúng danh tính hay không.

### Bài tập B: kiểm tra lỗi tên máy chủ

- Kết nối tới một endpoint thử nghiệm có chứng chỉ không chứa hostname được yêu cầu.
- Chạy s_client với `-verify_hostname` và quan sát lỗi.
- Chạy curl với xác minh mặc định và quan sát lỗi tương ứng.
- Giải thích vì sao không được bỏ qua hostname verification để “sửa” lỗi.

Kết quả cần đạt: xác định lỗi danh tính độc lập với việc chuỗi CA có thể hợp lệ.

### Bài tập C: kiểm tra CA nội bộ

- Thử kết nối bằng trust store mặc định.
- Nếu dịch vụ sử dụng CA nội bộ, lặp lại với CA bundle đã được quản trị viên cung cấp và xác minh nguồn.
- So sánh kết quả và giải thích sự khác biệt.

Kết quả cần đạt: hiểu sự khác nhau giữa CA chưa được cấu hình tin cậy và chứng chỉ không hợp lệ; không tự thêm CA không rõ nguồn.

### Bài tập D: kiểm tra mTLS

- Dùng chứng chỉ và khóa máy khách dành riêng cho môi trường thử nghiệm.
- Kết nối tới endpoint mTLS bằng s_client và curl.
- Thử không cung cấp chứng chỉ để xác nhận server từ chối theo chính sách bắt buộc.
- Thử chứng chỉ sai mục đích trong môi trường kiểm thử để quan sát quyết định từ chối.

Kết quả cần đạt: phân biệt lỗi không có chứng chỉ, lỗi xác minh chứng chỉ và lỗi phân quyền sau khi TLS thành công.

## 18. Ma trận kiểm thử nên có

| Trường hợp | Công cụ gợi ý | Kết quả cần xác nhận |
| --- | --- | --- |
| Chứng chỉ đúng, chuỗi tin cậy và hostname khớp | s_client và curl | Xác minh thành công |
| Thiếu CA nội bộ trong trust store | Cả hai | Xác minh thất bại; thành công sau khi dùng CA bundle được phê duyệt |
| Hostname không khớp SAN | Cả hai | Từ chối xác minh danh tính |
| Không gửi SNI tới server nhiều virtual host | s_client | Có thể nhận chứng chỉ mặc định; xác định khác biệt với SNI đúng |
| Không có phiên bản TLS chung | s_client và curl | Handshake thất bại ở thương lượng phiên bản |
| Không có signature scheme chung | s_client và curl | Handshake hoặc lựa chọn chứng chỉ thất bại với nguyên nhân tương ứng |
| Chứng chỉ máy khách thiếu hoặc sai EKU | s_client và curl | Server từ chối xác thực máy khách theo chính sách |
| Khóa riêng máy khách không truy cập được | Cả hai | Lỗi phía client khi sử dụng chứng chỉ/khóa |
| OCSP stapling không có hoặc quá cũ | s_client `-status`, curl `--cert-status` nếu hỗ trợ | Phân biệt không có phản hồi với trạng thái revoked |
| TLS thành công nhưng HTTP 403 | curl | Xác thực TLS thành công; phân quyền ứng dụng từ chối |
| Một node có chứng chỉ khác dự kiến | curl `--resolve`, s_client `-connect` + `-servername` | Xác định node, SNI và chứng chỉ thực tế |
| Proxy hoặc backend TLS khác nhau | Cả hai | Phát hiện khác biệt backend, trust store hoặc điểm kết thúc TLS |

## 19. An toàn khi thu thập và chia sẻ kết quả

Đầu ra verbose có thể chứa tên nội bộ, địa chỉ IP, issuer, serial, SAN, thông tin proxy và header HTTP. Một số tùy chọn debug sâu hoặc trace của curl có thể ghi nội dung request/response. Trước khi chia sẻ log:

- Xóa hoặc che cookie, Authorization header, token và dữ liệu cá nhân.
- Không ghi hoặc gửi khóa riêng, passphrase, PSK, TLS traffic secret hay session ticket.
- Không bật chế độ ghi bí mật phiên để debug trong môi trường sản xuất.
- Thay hostname, IP và định danh nội bộ bằng giá trị giả nếu không cần thông tin thật để điều tra.
- Giữ nguyên thông báo lỗi, phiên bản TLS, thuật toán và reason code cần thiết để người khác có thể phân tích.
- Lưu log trong hệ thống có kiểm soát truy cập và thời hạn lưu phù hợp.

Không dùng `-k` hoặc `--insecure` để chứng minh dịch vụ an toàn. Các tùy chọn này bỏ qua xác minh chứng chỉ của peer. Nếu buộc phải dùng trong một phép thử cô lập để xác định riêng vấn đề kết nối, phải ghi rõ xác minh đã bị bỏ qua và thực hiện lại phép thử cuối cùng với xác minh đầy đủ.

## Ghi nhớ

- `openssl s_client` quan sát chi tiết TLS handshake; `curl` kiểm tra TLS cùng hành vi HTTP thực tế.
- Luôn gửi SNI đúng và xác minh hostname/IP; kết nối tới đúng IP không chứng minh đã xác minh đúng danh tính dịch vụ.
- `-showcerts` hiển thị chứng chỉ peer gửi, không tự chứng minh đường dẫn tin cậy đã hợp lệ.
- Dùng `-verify_return_error` khi cần s_client dừng vì lỗi xác minh; dùng CA bundle chỉ từ nguồn được phê duyệt.
- Khi kiểm tra mTLS, phân biệt chứng chỉ không được gửi, chứng chỉ bị từ chối và principal đã xác thực nhưng không có quyền.
- TLS 1.3 cần kiểm tra signature schemes và supported groups riêng; không chỉ nhìn cipher suite.
- Phân biệt lỗi mạng, TLS, xác thực ứng dụng và mã trạng thái HTTP.
- Không tắt xác minh bằng `-k`/`--insecure` để kết luận kết nối an toàn và không để lộ khóa hoặc bí mật trong log.
