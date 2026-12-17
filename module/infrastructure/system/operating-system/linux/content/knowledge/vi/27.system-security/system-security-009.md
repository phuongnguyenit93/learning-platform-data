# Kiểm tra chứng chỉ TLS, trust store và thời hạn chứng chỉ

## Mục tiêu và phạm vi

Sau bài này, bạn có thể đọc chứng chỉ X.509, kiểm tra chứng chỉ mà máy chủ thực sự cung cấp, phân biệt lỗi chuỗi tin cậy với lỗi tên miền hoặc thời gian, quản lý CA nội bộ trên Ubuntu và đặt ngưỡng cảnh báo hết hạn.

Bài thuộc chương **Bảo mật hệ thống** của module **OPERATING_SYSTEM_LINUX**. Môi trường thực hành là máy trạm hoặc máy chủ Ubuntu LTS với OpenSSL 3.x. Chỉ kiểm tra dịch vụ do bạn sở hữu hoặc được giao quản trị. Các tên miền, địa chỉ và tên tổ chức trong ví dụ là dữ liệu minh họa, không phải đích kiểm tra thật.

## 1. Bốn câu hỏi khác nhau khi kiểm tra TLS

Một kết nối có mã hóa vẫn cần xác thực đúng đối tác. Khi chẩn đoán, tách bốn câu hỏi:

1. **Đọc được không?** Tệp có đúng định dạng chứng chỉ và có những trường gì?
2. **Đúng dịch vụ không?** Tên truy cập có khớp danh tính trong chứng chỉ không?
3. **Được tin cậy không?** Có xây dựng được chuỗi tới CA được phía khách tin cậy không?
4. **Còn hiệu lực không?** Thời điểm kiểm tra có nằm trong thời gian hiệu lực của các chứng chỉ trong chuỗi không?

Một lệnh chỉ in ngày hết hạn chưa trả lời ba câu đầu. Tương tự, có tệp chứng chỉ mới trên đĩa chưa chứng minh dịch vụ đã nạp tệp ấy.

### Mô hình chuỗi chứng chỉ

~~~text
Trust store trên máy khách
└── Root CA đã được tổ chức chấp thuận
    └── Intermediate CA
        └── Leaf certificate của api.lab.example.test
~~~

- **Leaf**: chứng chỉ của dịch vụ đang truy cập.
- **Intermediate CA**: CA trung gian tham gia xây dựng chuỗi.
- **Trust anchor**: điểm neo tin cậy được phía khách cấu hình, thường là root CA.

Chữ ký tự ký của một root không tự tạo ra niềm tin. Niềm tin bắt đầu từ quyết định chấp thuận điểm neo của phía khách. Chuỗi còn phải đáp ứng các ràng buộc như CA, mục đích sử dụng và chữ ký, không chỉ nối tên issuer với subject. Xem [mô hình xác thực trong RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html).

### Tên DNS và SAN

Khi thiết kế chứng chỉ mới, khai báo tên dịch vụ trong **Subject Alternative Name (SAN)**. RFC 9525 không dùng Common Name (CN) để xác định danh tính dịch vụ. Một số công cụ cũ vẫn có hành vi tương thích CN, vì vậy kết quả của chúng không thay thế yêu cầu SAN trong cấu hình hiện đại. Với URL dùng địa chỉ IP, cần SAN kiểu IP phù hợp, không chỉ một SAN kiểu DNS trông giống IP. Xem [RFC 9525 về danh tính dịch vụ TLS](https://www.rfc-editor.org/rfc/rfc9525.html).

## 2. Chuẩn bị một phiên kiểm tra có thể đối chiếu

Trên Ubuntu, cài công cụ nếu chưa có:

~~~bash
sudo apt update
sudo apt install openssl ca-certificates curl
openssl version
curl --version
date -u
timedatectl status
~~~

Kiểm tra đồng hồ trước khi kết luận “chứng chỉ hết hạn” hoặc “chưa có hiệu lực”. Lệnh `timedatectl status` cho biết cấu hình đồng hồ và trạng thái đồng bộ thời gian; việc bật một dịch vụ đồng bộ không tự bảo đảm đồng hồ đã chính xác. Không chỉnh lùi giờ chỉ để làm chứng chỉ hết báo lỗi. Tham khảo [tài liệu timedatectl của systemd](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

Ghi lại tối thiểu: thời điểm UTC, máy khách, phiên bản công cụ, hostname, cổng, IP thực tế nếu biết, CA bundle sử dụng và nguyên văn lỗi. Kết quả cần gắn với **một đường truy cập cụ thể**, chẳng hạn từ container ứng dụng tới load balancer, thay vì ghi chung “TLS hoạt động”.

Dùng một thư mục thực hành riêng. Không đưa private key, token, cookie hoặc toàn bộ cấu hình chứa bí mật vào báo cáo. Những thao tác dưới đây chỉ cần chứng chỉ công khai và CA đã được xác minh.

## 3. Đọc chứng chỉ trên đĩa

Giả sử bạn có `server-leaf.pem`, chỉ chứa chứng chỉ leaf:

~~~bash
openssl x509 -in server-leaf.pem -noout -subject -issuer -serial -dates
openssl x509 -in server-leaf.pem -noout -ext subjectAltName
openssl x509 -in server-leaf.pem -noout -fingerprint -sha256
openssl x509 -in server-leaf.pem -noout -text
~~~

| Trường | Cách dùng khi quản trị |
|---|---|
| Subject | Mô tả chủ thể; không thay SAN khi đối chiếu tên dịch vụ |
| Issuer | Dấu vết CA phát hành; tên giống nhau chưa đủ chứng minh chữ ký hợp lệ |
| Serial number | Đối chiếu phiên bản chứng chỉ trong cùng CA |
| SAN | Kiểm tra danh tính DNS/IP cần phục vụ |
| notBefore, notAfter | Mốc bắt đầu và kết thúc hiệu lực |
| SHA-256 fingerprint | Đối chiếu chính xác tệp chứng chỉ qua kênh độc lập |

`-noout` không xuất khối PEM; `-text` cho bản giải mã chi tiết. Các lệnh này **đọc thông tin**, không xác minh toàn bộ chuỗi. Xem [các tùy chọn của openssl x509](https://docs.openssl.org/3.0/man1/openssl-x509/).

PEM chứa khối `-----BEGIN CERTIFICATE-----`; DER là dạng nhị phân. Đuôi tệp không đủ để xác định định dạng. Với tệp DER đã biết nguồn:

~~~bash
openssl x509 -inform DER -in server-leaf.der -out server-leaf.pem
~~~

Nếu một tệp chứa nhiều chứng chỉ, không dùng kết quả đọc một chứng chỉ đầu tiên để kết luận tất cả đều còn hạn. Tách và kiểm tra từng thành phần cần thiết.

## 4. Kiểm tra chứng chỉ đang được phục vụ

### 4.1 SNI khác với kiểm tra hostname

Ba giá trị cần phân biệt:

| Giá trị | Vai trò |
|---|---|
| `-connect` | Chọn địa chỉ và cổng để mở kết nối |
| `-servername` | Gửi SNI để máy chủ chọn cấu hình TLS tương ứng |
| `-verify_hostname` | Kiểm tra danh tính chứng chỉ theo tên mong đợi |

Ví dụ: cùng một IP phục vụ nhiều website. Nếu thiếu SNI, bạn có thể nhận chứng chỉ mặc định và chẩn đoán nhầm. Gửi đúng SNI cũng không tự chứng minh chứng chỉ khớp hostname.

Thay hostname minh họa bằng dịch vụ **của bạn**. Với CA công khai, có thể bắt đầu từ bundle hệ thống. Với PKI nội bộ, dùng bundle CA đã được tổ chức xác minh, không lấy chứng chỉ vừa tải từ endpoint làm nguồn tin cậy.

~~~bash
HOST=api.lab.example.test
PORT=443
CAFILE=/etc/ssl/certs/ca-certificates.crt
WORK=$(mktemp -d)
LOG="$WORK/tls-session.txt"

if timeout -k 2s 15s openssl s_client -connect "$HOST:$PORT" -servername "$HOST" -verify_hostname "$HOST" -verify_return_error -CAfile "$CAFILE" -no-CApath -no-CAstore -showcerts </dev/null >"$LOG" 2>&1; then
    echo "Lệnh kiểm tra kết thúc thành công; đọc kết quả trong $LOG"
else
    RC=$?
    echo "Kiểm tra chưa đạt hoặc chưa hoàn tất, mã thoát: $RC"
fi
cat "$LOG"
~~~

`-verify_return_error` khiến lỗi xác minh làm thất bại quá trình thay vì chỉ in lỗi rồi tiếp tục. `-showcerts` hiển thị danh sách do server gửi, **không phải** chứng nhận rằng danh sách ấy là chuỗi hợp lệ. Cần đọc kết quả xác minh, không chỉ thấy `CONNECTED` hoặc tên bộ mã. Tham khảo [openssl s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/).

`timeout` giới hạn thời gian chạy; mã 124 thường là hết thời gian, không phải kết luận chứng chỉ sai. Mã khác cũng có thể do DNS, TCP hoặc tiến trình, nên giữ log. Xem [mã nguồn và mô tả timeout của GNU Coreutils](https://github.com/coreutils/coreutils/blob/master/src/timeout.c).

Khi dùng OpenSSL 3.x, `-no-CApath -no-CAstore` giúp phiên kiểm tra không bổ sung các nguồn mặc định ấy vào CA file bạn đã chọn. Điều này làm kết quả dễ tái lập hơn. Xem [các tùy chọn nguồn tin cậy của OpenSSL](https://docs.openssl.org/3.0/man1/openssl-verification-options/).

### 4.2 Lấy leaf ra để đọc riêng

Sau khi xem log, có thể trích khối chứng chỉ đầu tiên để kiểm tra thông tin:

~~~bash
awk '/-----BEGIN CERTIFICATE-----/ {copy=1} copy {print} /-----END CERTIFICATE-----/ {exit}' "$LOG" >"$WORK/served-leaf.pem"
openssl x509 -in "$WORK/served-leaf.pem" -noout -subject -issuer -dates -fingerprint -sha256
~~~

Đây chỉ là trích xuất bằng chứng. Nếu phiên kết nối thất bại hoặc chứng chỉ chưa được xác thực, tệp trích ra vẫn **chưa được tin cậy**. Nếu không có PEM, lệnh đọc phải báo lỗi; không dùng tệp cũ từ lần chạy trước.

Tránh chỉ ghép `s_client | openssl x509` rồi dựa vào mã thoát lệnh cuối. Parser có thể đọc được một chứng chỉ dù bước xác minh trước đó không đạt.

### 4.3 Kiểm tra một node cụ thể

Khi chẩn đoán load balancer hoặc triển khai mới, giữ hostname mong đợi nhưng chỉ định IP của node được giao kiểm tra:

~~~bash
IP=192.0.2.10
timeout -k 2s 15s openssl s_client -connect "$IP:$PORT" -servername "$HOST" -verify_hostname "$HOST" -verify_return_error -CAfile "$CAFILE" -no-CApath -no-CAstore </dev/null
~~~

`192.0.2.10` là địa chỉ tài liệu, phải thay bằng IP thật thuộc phạm vi quản trị. Kết quả từ một node không đại diện cho mọi node hoặc mọi vùng mạng.

Với HTTPS, thử thêm bằng curl:

~~~bash
curl --verbose --connect-timeout 5 --max-time 15 --cacert "$CAFILE" --resolve "$HOST:$PORT:$IP" --output /dev/null "https://$HOST:$PORT/"
~~~

`--resolve` thay địa chỉ kết nối mà vẫn giữ hostname trong URL. Không dùng URL chứa IP rồi chỉ thêm HTTP Host header để thay cho hostname TLS. `--connect-timeout` và `--max-time` đặt giới hạn chờ. Xem [curl manpage](https://curl.se/docs/manpage.html).

HTTP 401, 403 hoặc 404 sau khi TLS thành công là vấn đề ở tầng HTTP, không tự chỉ ra lỗi chứng chỉ. Ngược lại, HTTP chưa được trao đổi nếu xác minh TLS đã bị từ chối.

## 5. Xác minh chuỗi từ các tệp có sẵn

Dùng khi đội triển khai cung cấp:

- `server-leaf.pem`: chứng chỉ dịch vụ.
- `intermediates.pem`: các CA trung gian cần để xây chuỗi.
- `approved-root.pem`: CA gốc đã được tổ chức chấp thuận độc lập.

~~~bash
openssl verify -show_chain -purpose sslserver -verify_hostname api.lab.example.test -CAfile approved-root.pem -no-CApath -no-CAstore -untrusted intermediates.pem server-leaf.pem
~~~

Kết quả mong đợi có `server-leaf.pem: OK` và chuỗi đã dựng. `-untrusted` cung cấp ứng viên trung gian, không tự biến chúng thành điểm neo. Nếu không có intermediate thì bỏ tùy chọn ấy. Đừng trộn mọi chứng chỉ vào CA file chỉ để lệnh trả về OK. Tham khảo [openssl verify](https://docs.openssl.org/3.0/man1/openssl-verify/).

**Đối chiếu hữu ích:** xác minh offline đạt, nhưng endpoint không đạt vì không tìm được issuer. Nếu server chỉ gửi leaf, hãy kiểm tra cấu hình chuỗi intermediate của server. Không vội cài thêm root lên mọi máy khách.

OpenSSL kiểm tra hiệu lực theo đồng hồ hiện tại đối với chuỗi được xây dựng, gồm cả root. Một leaf còn hạn vẫn có thể nằm trong chuỗi không hợp lệ do intermediate hết hạn. Các lựa chọn `-purpose sslserver` và `-verify_hostname` nêu rõ mục tiêu kiểm tra thay vì chỉ xác minh chữ ký. Xem [quy trình xác minh của OpenSSL](https://docs.openssl.org/3.0/man1/openssl-verification-options/).

Xác minh offline không chứng minh dịch vụ đang phục vụ đúng tệp đó. Nó cũng không mặc nhiên kiểm tra thu hồi qua CRL/OCSP; nếu chính sách yêu cầu, phải có cấu hình và dữ liệu thu hồi tương ứng. Không diễn giải `OK` thành “an toàn trong mọi điều kiện”.

## 6. Trust store trên Ubuntu

### 6.1 Những vị trí cần hiểu

| Vị trí | Ý nghĩa |
|---|---|
| `/usr/local/share/ca-certificates/` | Nơi quản trị viên đưa CA bổ sung cục bộ |
| `/etc/ssl/certs/ca-certificates.crt` | Bundle PEM được sinh cho các chương trình sử dụng nó |
| `/etc/ssl/certs/` | Thư mục chứng chỉ tương thích OpenSSL |
| `/etc/ca-certificates.conf` | Danh sách lựa chọn CA do cơ chế gói quản lý |

Không sửa trực tiếp bundle sinh ra. `update-ca-certificates` tổng hợp CA và cập nhật thư mục đích. Tệp CA bổ sung cần định dạng PEM, đuôi `.crt`; đặt **mỗi chứng chỉ trong một tệp riêng**. Xem [hướng dẫn Ubuntu về root CA](https://ubuntu.com/server/docs/how-to/security/install-a-root-ca-certificate-in-the-trust-store/) và [manual update-ca-certificates](https://manpages.debian.org/bookworm/ca-certificates/update-ca-certificates.8.en.html).

### 6.2 Ưu tiên phạm vi tin cậy nhỏ

Nếu chỉ một tiến trình cần CA nội bộ, thử cấu hình riêng trước:

~~~bash
curl --cacert approved-root.pem --connect-timeout 5 --max-time 15 --output /dev/null "https://api.lab.example.test/"
~~~

CA tùy chỉnh cho lần gọi curl không đòi hỏi thay đổi trust store toàn máy. curl mặc định xác minh chứng chỉ; `--insecure`/`-k` bỏ qua xác minh nên không phải cách sửa lỗi hoặc cách kiểm tra nghiệm thu. Xem [tài liệu chứng chỉ của curl](https://curl.se/docs/sslcerts.html).

Thêm một root toàn hệ thống mở rộng phạm vi tổ chức phát hành mà nhiều ứng dụng có thể tin cậy. Chỉ thực hiện nếu chính sách thực sự yêu cầu, có chủ sở hữu CA và có cách gỡ bỏ sau này.

### 6.3 Thêm CA nội bộ đã được duyệt

Trước khi dùng sudo:

1. Nhận CA qua kênh quản lý tin cậy.
2. Đối chiếu fingerprint SHA-256 với giá trị do người quản lý PKI cung cấp qua kênh độc lập.
3. Kiểm tra `Basic Constraints` có `CA:TRUE`, mục đích và thời hạn theo chính sách.
4. Bảo đảm tệp chỉ chứa chứng chỉ CA cần thiết, không chứa private key.

~~~bash
openssl x509 -in approved-root.pem -noout -subject -issuer -dates -fingerprint -sha256
openssl x509 -in approved-root.pem -noout -ext basicConstraints
sudo install -m 0644 approved-root.pem /usr/local/share/ca-certificates/lab-approved-root.crt
sudo update-ca-certificates
~~~

Kiểm tra lại endpoint bằng bundle hệ thống và từ ứng dụng thực tế. Thông báo “added” của công cụ chỉ xác nhận cập nhật kho, chưa chứng minh mọi ứng dụng đã dùng CA đó.

Muốn gỡ CA thử nghiệm, xác nhận đúng tệp và phạm vi ảnh hưởng trước, rồi:

~~~bash
sudo rm -- /usr/local/share/ca-certificates/lab-approved-root.crt
sudo update-ca-certificates --fresh
~~~

Kiểm tra lại cả các dịch vụ bị ảnh hưởng. Không xóa cả thư mục chứng chỉ để “làm sạch”. Quy trình cài và gỡ trên được mô tả trong [hướng dẫn Ubuntu](https://ubuntu.com/server/docs/how-to/security/install-a-root-ca-certificate-in-the-trust-store/).

### 6.4 Vì sao curl đạt nhưng ứng dụng vẫn lỗi?

Đừng giả định mọi ứng dụng dùng cùng một kho. Một runtime có thể có CA bundle riêng; container có hệ thống tệp riêng; các bản đóng gói Snap có thể không tự dùng CA vừa thêm trên host. Ubuntu lưu ý rõ giới hạn với ứng dụng Snap trong [tài liệu trust store](https://ubuntu.com/server/docs/how-to/security/install-a-root-ca-certificate-in-the-trust-store/).

Trong vận hành, kiểm tra từ **đúng môi trường của tiến trình lỗi**:

- Nó chạy trên host, trong container hay trong Snap?
- Nó dùng thư viện TLS và đường dẫn CA nào?
- Có biến môi trường hoặc cấu hình ghi đè CA không?
- Có cần nạp lại tiến trình theo tài liệu ứng dụng không?

Với curl, xem `curl --version` và đầu ra verbose để biết backend, CA file/path thực tế. Các biến `CURL_CA_BUNDLE`, `SSL_CERT_FILE`, `SSL_CERT_DIR` có thể ảnh hưởng tùy backend. Tham khảo [cách curl chọn CA store](https://curl.se/docs/sslcerts.html). Không in toàn bộ biến môi trường vào ticket vì có thể chứa bí mật.

## 7. Kiểm tra thời hạn và thiết kế cảnh báo

### 7.1 Kiểm tra một mốc tương lai

~~~bash
openssl x509 -in server-leaf.pem -noout -enddate
openssl x509 -in server-leaf.pem -noout -checkend 2592000
echo "$?"
~~~

`2592000 = 30 × 24 × 60 × 60` giây. `-checkend` trả 0 nếu chứng chỉ không hết hạn trong khoảng đó; trả khác 0 khi có nguy cơ hết hạn hoặc không thể thực hiện kiểm tra. Nó không kiểm tra hostname, chuỗi tin cậy hoặc mốc notBefore. Vì vậy, lỗi đọc tệp không được báo thành “còn hạn”. Xem [tùy chọn kiểm tra của openssl x509](https://docs.openssl.org/3.0/man1/openssl-x509/).

Ví dụ script Bash tự thiết kế để giám sát **một tệp leaf**:

~~~bash
#!/usr/bin/env bash
set -u
CERT=$1
DAYS=30
SECONDS_LEFT=$((DAYS * 24 * 60 * 60))

if ! openssl x509 -in "$CERT" -noout >/dev/null 2>&1; then
    echo "UNKNOWN: không đọc được chứng chỉ: $CERT" >&2
    exit 2
fi

if openssl x509 -in "$CERT" -noout -checkend "$SECONDS_LEFT"; then
    echo "OK: không hết hạn trong $DAYS ngày tới"
    exit 0
else
    echo "ALERT: hết hạn trong ngưỡng hoặc kiểm tra gặp lỗi, cần xem log" >&2
    exit 1
fi
~~~

Chạy với đường dẫn tệp, ví dụ `bash check-cert-expiry.sh server-leaf.pem`. Script cần được truyền đúng một đối số; đây không phải trình giám sát endpoint đầy đủ. Bổ sung xử lý đối số, log và tích hợp cảnh báo theo hệ thống thực tế trước khi triển khai.

### 7.2 Cảnh báo hữu ích phải gắn với hành động

Đề xuất vận hành cho phòng lab, **không phải chuẩn bắt buộc**:

| Ngưỡng | Việc cần làm |
|---|---|
| 30 ngày | Xác nhận chủ sở hữu và lịch gia hạn |
| 14 ngày | Kiểm tra job gia hạn, quyền truy cập và bước triển khai |
| 7 ngày | Ưu tiên xử lý và kiểm tra toàn bộ endpoint liên quan |
| Không truy vấn/không phân tích được | Báo lỗi quan sát, không coi là đạt |

Chọn ngưỡng ngắn hơn hoặc dài hơn theo vòng đời chứng chỉ và thời gian xử lý của đội. Theo dõi tối thiểu hai loại tín hiệu: **còn bao lâu hết hạn** và **xác minh endpoint có đạt không**.

Một quy trình nên kiểm tra:

- Chứng chỉ leaf trên từng endpoint được giao.
- Intermediate trong chuỗi đang dùng.
- Kết quả xác minh từ môi trường máy khách đại diện.
- Lần gia hạn gần nhất, lần triển khai và lần reload thành công.

Không chỉ theo dõi tệp trên đĩa. Một job có thể gia hạn thành công nhưng dịch vụ vẫn phục vụ chứng chỉ cũ do reload lỗi, trỏ sai đường dẫn hoặc một node chưa cập nhật.

## 8. Chẩn đoán theo bằng chứng

Bảng dưới là các **hướng điều tra**, không phải ánh xạ một lỗi thành một nguyên nhân duy nhất.

| Dấu hiệu | Kiểm tra tiếp | Hướng sửa đúng |
|---|---|---|
| Certificate has expired | Đồng hồ, notAfter và chứng chỉ ở depth bị báo lỗi | Gia hạn/thay chứng chỉ tương ứng, triển khai lại |
| Certificate is not yet valid | UTC hiện tại và notBefore | Sửa đồng hồ hoặc đợt cấp chứng chỉ sai thời điểm |
| Hostname mismatch | URL, SNI, SAN, cấu hình virtual host | Dùng đúng tên hoặc cấp chứng chỉ đúng SAN |
| Unable to get local issuer certificate | Server gửi intermediate chưa; CA bundle có đúng không | Hoàn thiện chuỗi server hoặc cấu hình đúng CA đã duyệt |
| Self-signed certificate | Đây là leaf thử nghiệm hay CA nội bộ đã duyệt? | Thiết lập PKI đúng chính sách, không tin tự động |
| curl đạt nhưng ứng dụng lỗi | Backend TLS, kho CA, container/Snap, proxy | Sửa đúng cấu hình của ứng dụng lỗi |
| Tệp mới nhưng endpoint vẫn cũ | Fingerprint local/remote, node, SNI, đường dẫn, reload | Sửa bước triển khai hoặc nạp lại phù hợp |

Đọc cả `depth` và thông báo trong log. Khi leaf ở depth 0 còn hạn nhưng lỗi trỏ tới depth cao hơn, đừng chỉ gia hạn leaf rồi kết thúc.

Không giảm mức bảo mật, tắt hostname verification hay cài một CA không rõ nguồn để làm mất lỗi. Những thay đổi đó che mất tín hiệu mà bạn đang cần chẩn đoán.

## 9. Thực hành có hướng dẫn

### Đề bài

Bạn quản trị dịch vụ nội bộ `api.lab.example.test`. Đội PKI đã cung cấp ba tệp chứng chỉ dùng ở mục 5 và fingerprint root qua kênh được duyệt. DNS hoặc ánh xạ lab do bạn quản lý đã sẵn sàng.

Thực hiện:

1. Ghi UTC và phiên bản công cụ.
2. Đọc SAN, issuer, thời hạn và fingerprint leaf.
3. Xác minh offline với root và intermediate riêng.
4. Kiểm tra endpoint với đúng SNI, hostname và CA file.
5. So sánh fingerprint tệp triển khai với leaf đang phục vụ.
6. Kiểm tra ngưỡng 30 ngày cho leaf; đọc hạn của intermediate.
7. Chỉ thử trust store toàn hệ thống trên VM lab nếu được giao; gỡ CA sau bài tập.

Tự tạo báo cáo ngắn gồm “bằng chứng”, “kết luận có giới hạn” và “bước tiếp theo”. Không gửi private key.

### Tình huống tự phân tích

Các tình huống sau là giả định độc lập:

- **A:** Tệp leaf trên đĩa còn 45 ngày, endpoint còn 3 ngày. SAN và CA đều đúng.
- **B:** Leaf còn 45 ngày, intermediate hết hạn. Lệnh kiểm tra chỉ leaf báo qua ngưỡng 30 ngày.
- **C:** curl với CA file riêng thành công; cùng URL trong ứng dụng Snap báo không tin cậy.
- **D:** Kết nối tới IP trả chứng chỉ mặc định; thêm SNI đúng thì nhận chứng chỉ mong đợi.

### Tự đối chiếu

- **A:** Điều tra triển khai/reload và từng node. Chưa thể kết luận gia hạn thất bại chỉ từ endpoint cũ.
- **B:** Cảnh báo chỉ leaf đã bỏ sót thành phần chuỗi. Xác minh toàn chuỗi và thay intermediate/chuỗi theo PKI.
- **C:** Kiểm tra kho CA của ứng dụng Snap. Thành công của curl không chứng minh ứng dụng khác dùng cùng trust store.
- **D:** Có khác biệt chọn virtual host. Sau khi thêm SNI vẫn phải xác minh hostname và chuỗi, không dừng ở việc thấy đúng subject.

## 10. Checklist kết thúc công việc

- [ ] Đích kiểm tra thuộc phạm vi quản trị được giao.
- [ ] Đồng hồ đã được kiểm tra; thời điểm ghi theo UTC.
- [ ] SAN phù hợp tên dịch vụ, không chỉ nhìn CN.
- [ ] Chuỗi xác minh tới CA được chấp thuận với mục đích server.
- [ ] Leaf và các thành phần chuỗi liên quan còn hiệu lực.
- [ ] Endpoint thực tế phục vụ phiên bản chứng chỉ mong đợi.
- [ ] Kiểm tra từ môi trường ứng dụng thực tế, không chỉ từ shell quản trị.
- [ ] Không tắt xác minh hoặc thêm CA không rõ nguồn.
- [ ] Cảnh báo có chủ sở hữu, ngưỡng và bước xử lý.
- [ ] CA thử nghiệm được gỡ khỏi VM lab sau khi hoàn thành.

Kết quả tốt nhất không phải là một dòng “còn hạn”, mà là bằng chứng rằng **đúng dịch vụ, đúng danh tính, đúng chuỗi tin cậy và đúng thời điểm** trên đường truy cập cần bảo vệ.

