# Cấu hình proxy, chứng thư thử nghiệm và kết nối mạng nội bộ

## 1. Vì sao DAST thường gặp lỗi kết nối trước khi tìm thấy lỗ hổng?

Một nhóm muốn đánh giá API Java/Spring đang chạy trong mạng staging. Họ mở OWASP ZAP, đặt trình duyệt dùng proxy tại `127.0.0.1:8080`, rồi truy cập `https://staging.example.test`. Trình duyệt báo chứng thư không tin cậy; sau khi xử lý, ZAP lại gặp lỗi phân giải DNS với hostname nội bộ. Trong CI, container ZAP còn trả `Connection refused` khi truy cập `localhost:3000`, dù ứng dụng vẫn chạy trên máy host.

Không tình huống nào tự chứng minh ứng dụng có hay không có lỗ hổng. Chúng cho thấy **đường kết nối của scanner chưa đúng**. Khi một phiên DAST không có request/response hợp lệ, báo cáo “0 alerts” có thể chỉ có nghĩa là công cụ chưa chạm được tới ứng dụng.

Trong chương **Cấu hình DAST** của module **DEVSECOPS_SAST_DAST**, bài học này hướng dẫn thiết lập luồng mạng cho kiểm thử ứng dụng đang chạy: **proxy, chứng thư CA thử nghiệm, TLS, DNS/VPN, container và đường đi qua gateway**. Module giúp người học phân biệt **SAST** (phân tích mã nguồn với Semgrep, CodeQL) với **DAST** (kiểm thử runtime bằng công cụ như OWASP ZAP), đọc/xác minh kết quả, xử lý cảnh báo sai và đưa phép kiểm tra vào CI/CD.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ đường kết nối **browser hoặc API client → ZAP proxy → mạng/gateway → ứng dụng**, phân biệt proxy chặn HTTP(S) với reverse proxy và upstream proxy.
2. Cấu hình địa chỉ lắng nghe của ZAP, địa chỉ proxy trên client và kiểm tra request có thực sự xuất hiện trong HTTP history.
3. Giải thích vì sao ZAP cần một **CA thử nghiệm** khi giải mã HTTPS và phân biệt tin cậy TLS ở **client → ZAP** với **ZAP → server**.
4. Cấu hình môi trường thử nghiệm mà không dùng tùy chọn bỏ qua xác minh TLS, không cài CA thử nghiệm rộng rãi trên máy thật hoặc sản phẩm.
5. Chẩn đoán lỗi với `localhost` trong container, DNS nội bộ, VPN, firewall, proxy doanh nghiệp, mTLS, HSTS và certificate pinning.
6. Kiểm chứng scope, an toàn dữ liệu phiên và khả năng truy cập staging trước khi passive/active scan.
7. Lập checklist cấu hình kết nối có thể lặp lại trong CI/CD, tách lỗi kết nối khỏi finding bảo mật.

## 2. Phân biệt ba loại proxy dễ bị nhầm

Trong thực tế, từ “proxy” có thể nói đến nhiều thành phần khác nhau:

| Thành phần | Vị trí điển hình | Mục đích chính | Điều cần nhớ khi dùng DAST |
|---|---|---|---|
**Intercepting/forward proxy** | Giữa trình duyệt/API client và server; ví dụ ZAP | Quan sát, ghi và có thể biến đổi HTTP request/response theo phiên kiểm thử. | Client phải được cấu hình **gửi traffic qua proxy**; HTTPS interception cần tin cậy CA thử nghiệm phù hợp. |
**Upstream/corporate proxy** | Giữa ZAP và mạng đích hoặc Internet | Kiểm soát mạng đi ra, xác thực, logging, routing. | ZAP có thể phải **đi tiếp qua proxy doanh nghiệp**, không chỉ cấu hình proxy trên browser. |
**Reverse proxy/API gateway/WAF** | Trước ứng dụng đang chạy | Kết thúc TLS, route, xác thực, giới hạn tốc độ và lọc request. | Scanner có thể chỉ nhìn thấy phản hồi của gateway; không tự suy ra backend đã xử lý request. |

Một luồng có thể có **đủ cả ba**:

```mermaid
flowchart LR
    C["Browser / API client"] --> Z["ZAP intercepting proxy"]
    Z --> P["Upstream proxy nếu mạng yêu cầu"]
    P --> G["Reverse proxy / API gateway / WAF"]
    G --> A["Ứng dụng staging"]
    A --> D[("DB/queue test")]
```

Nếu client truy cập trực tiếp server mà không đi qua ZAP, HTTP history của ZAP có thể trống dù trang vẫn tải thành công. Nếu ZAP không có đường mạng ra staging, trình duyệt có thể liên lạc tới ZAP nhưng không tới được ứng dụng. Nếu gateway chặn một request, lỗi xuất hiện ở **lớp sau ZAP** và cần đối chiếu log.

## 3. Hiểu HTTPS interception: hai phiên TLS khác nhau

### 3.1. Chuyện gì xảy ra khi browser dùng proxy cho HTTPS?

Với một **HTTP proxy truyền thống**, client thường gửi yêu cầu `CONNECT staging.example.test:443` tới proxy. Khi ZAP được cấu hình chặn/giải mã HTTPS, nó đứng giữa hai kết nối:

1. **Client ↔ ZAP:** ZAP trình bày một chứng thư cho hostname mục tiêu, được ký bởi **Root CA dùng riêng cho ZAP**. Client phải tin cậy CA đó thì mới chấp nhận TLS.
2. **ZAP ↔ server:** ZAP mở kết nối TLS độc lập tới staging và xác minh chứng thư server theo kho CA/chính sách của chính nó.

```mermaid
flowchart LR
    B["Trình duyệt"] -- "TLS #1: leaf do ZAP CA ký" --> Z["OWASP ZAP"]
    Z -- "TLS #2: chứng thư server staging" --> S["Gateway / staging API"]
    B -. "Tin ZAP Root CA trong test profile" .-> CA1["CA thử nghiệm của ZAP"]
    Z -. "Tin CA server/corporate hợp lệ" .-> CA2["Trust store phía ZAP"]
```

**Đây không phải một phiên TLS end-to-end duy nhất** từ client tới ứng dụng. ZAP là điểm kết thúc TLS có chủ đích trong môi trường kiểm thử, vì vậy có thể xem request path, headers, body và response. Do đó phải kiểm soát ai vận hành ZAP, dữ liệu nào được ghi và nơi lưu session/report.

### 3.2. Hai lỗi chứng thư thuộc hai chặng khác nhau

| Lỗi | Chặng nghi vấn | Kiểm tra ưu tiên |
|---|---|---|
Browser hiển thị “CA không đáng tin” khi đi qua ZAP | **Client → ZAP** | Root CA của đúng instance ZAP đã được cài/trust trong browser profile thử nghiệm chưa? |
ZAP báo không tin chứng thư của staging | **ZAP → server** | CA ký chứng thư server có được trust trong runtime của ZAP không? Chuỗi CA/SAN/hostname có hợp lệ không? |
Browser tin ZAP CA nhưng vẫn lỗi hostname | Có thể **Client → ZAP** hoặc cấu hình proxy/target | Đúng hostname, chứng thư leaf động, proxy và hệ thống thời gian? |
Client bắt đầu lỗi sau khi bật kiểm tra certificate pinning | **Ứng dụng client → ZAP** | App có pin public key/cert của server thật, không chấp nhận CA test? |
Server yêu cầu chứng thư client (mTLS) | **ZAP → server** | ZAP có client certificate phù hợp và được phép sử dụng không? |

Không giải quyết tất cả bằng `--insecure`, `-k`, `verify=false` hoặc tắt certificate validation. Những tùy chọn này làm mất bằng chứng rằng đường TLS được kiểm tra đúng và có thể che lỗi cấu hình thật.

### 3.3. Khi không chặn TLS thì ZAP thấy gì?

Nếu ZAP chỉ **tunnel HTTPS qua CONNECT** mà không giải mã, công cụ có thể quan sát metadata kết nối nhưng **không đọc được toàn bộ HTTP request/response đã mã hóa** để phân tích nội dung. Tùy phiên bản/cấu hình, một số traffic có thể bị xử lý khác nhau; cần xem **HTTP history thực tế** trước khi kết luận passive scanning đã có dữ liệu.

Đối với các API chứa bí mật, việc giải mã TLS phải có phê duyệt trong môi trường staging và chính sách xử lý dữ liệu kiểm thử tương ứng.

## 4. Bước 0 — Kiểm tra phạm vi và điều kiện vận hành

Trước khi thiết lập proxy, xác định:

| Hạng mục | Ví dụ minh họa | Tiêu chí xác minh |
|---|---|---|
`target_host` | `staging.example.test` | Thuộc danh sách host được phê duyệt, không phải production. |
`target_scheme` | `https` | TLS hợp lệ theo chính sách môi trường. |
`target_port` | `443` | Có route từ nơi scanner chạy tới gateway. |
`proxy_listener` | `127.0.0.1:8080` | Browser/client tiếp cận được ZAP. |
`test_accounts` | Viewer/Editor test | Có phiên/role để kiểm tra API, không dùng account thật. |
`internal_network` | VPN hoặc mạng staging dành riêng | Quyền kết nối đã cấp; DNS và firewall được cấu hình đúng. |
`upstream_proxy` | Proxy doanh nghiệp, nếu bắt buộc | ZAP có cấu hình route và xác thực riêng. |
`certificate_policy` | CA ZAP cho test browser; CA nội bộ cho upstream | Không tắt xác minh TLS; không làm thay đổi trust của production. |
`scope` | `https://staging.example.test/api/` | Chỉ host, đường dẫn và thao tác được cho phép. |
`stop_conditions` | 5xx, latency, queue, lỗi auth bất thường | Dừng kiểm tra khi vượt ngưỡng đã thỏa thuận. |

**Quyền truy cập được cấp không có nghĩa quyền quét chủ động mọi endpoint.** Ngay cả request GET từ crawler cũng có thể tạo tác dụng phụ nếu ứng dụng thiết kế không đúng; bước active scan cần phê duyệt riêng, giới hạn tải và xử lý side effect.

## 5. Bước 1 — Cấu hình địa chỉ lắng nghe của OWASP ZAP

ZAP chạy như proxy mà browser hoặc API client phải kết nối vào. Trên máy phát triển, một listener ví dụ có thể là:

```text
Client (cùng máy): 127.0.0.1:8080
ZAP proxy listener: 127.0.0.1:8080
Đích thực: https://staging.example.test
```

**`127.0.0.1` luôn chỉ về máy hoặc network namespace đang chạy client**, không tự chỉ về mọi container/VM khác. Nếu browser và ZAP nằm cùng hệ điều hành desktop, loopback thường phù hợp. Nếu browser chạy trong container/VM khác, phải thiết kế địa chỉ mạng và firewall riêng.

### 5.1. Trình tự thiết lập ZAP Desktop

1. Mở ZAP trong profile thử nghiệm, kiểm tra **Local Servers / Proxies** hoặc mục listener tương đương trong **Options/Network** của phiên bản đang dùng.
2. Chọn host `127.0.0.1` để chỉ nhận kết nối local khi browser cùng máy; chọn cổng chưa bị ứng dụng khác sử dụng, ví dụ `8080`.
3. Xác nhận listener đã khởi động và không có lỗi **address already in use**.
4. Trong browser profile thử nghiệm, cấu hình **HTTP proxy và HTTPS proxy** trỏ đúng `127.0.0.1:8080`.
5. Kiểm tra danh sách bypass/no-proxy của client: đừng để hostname staging được bypass ngoài ý muốn.
6. Truy cập một URL thử nghiệm **an toàn/được phép** rồi quan sát ZAP **Sites** và **History**.
7. Chỉ sau khi thấy request/response đúng host mới tiếp tục cấu hình HTTPS trust và auth.

Tên các menu/options của ZAP và browser có thể khác giữa phiên bản, OS và add-on. **Mục tiêu kiểm chứng là quan sát traffic thật**, không phải chỉ thấy checkbox đã bật.

### 5.2. Browser proxy và application proxy khác nhau

Một trang web mở trong browser có thể dùng proxy theo profile, nhưng một script cURL, Java HTTP client hoặc test framework có thể dùng cấu hình proxy **riêng**. Tương tự, chỉ đặt `HTTP_PROXY` trong shell chưa chắc browser/JVM sẽ tuân theo, vì cách đọc biến môi trường và ngoại lệ tùy client.

| Loại client | Nơi cấu hình | Dấu hiệu thường gặp khi sai |
|---|---|---|
Browser dùng ZAP | Proxy settings của browser/system/profile được sử dụng. | Trang mở được nhưng ZAP history trống. |
cURL | `--proxy` hoặc môi trường proxy tương ứng. | Lệnh đi thẳng tới target, ZAP không thấy request. |
Java HTTP client | Cấu hình proxy của JVM/thư viện HTTP client cụ thể. | Browser đi qua ZAP nhưng ứng dụng Java test không đi qua. |
Container/browser test | Địa chỉ của ZAP **từ namespace container**, không phải host loopback. | `Connection refused` tại `127.0.0.1` trong container. |
CI runner | Environment/network policy + nơi proxy chạy. | Job khởi động nhưng không kết nối được hoặc chạy sai host. |

### 5.3. Thử bằng cURL qua proxy

Giả sử ZAP đang nghe trên máy hiện tại và root CA được xuất ở định dạng PEM hợp lệ:

```bash
# Chỉ gọi endpoint đọc an toàn thuộc staging đã được cho phép.
# File ./zap-root-ca.pem do người kiểm thử xuất từ ZAP instance hiện tại.
curl --show-error --silent \
  --proxy http://127.0.0.1:8080 \
  --cacert ./zap-root-ca.pem \
  --header "Accept: application/json" \
  https://staging.example.test/api/health
```

`--cacert` chỉ định CA để **cURL tin chứng thư phía client nhận khi đi qua ZAP**. Nó không tự nhập CA nội bộ vào kho tin cậy **của ZAP** cho kết nối ZAP → server. Cú pháp và cách xử lý trust store của cURL có thể khác theo TLS backend; cần xác nhận CLI đang dùng nhận file đúng định dạng.

Sau lệnh, kiểm tra ZAP History có request `GET /api/health`, hostname và status như mong đợi. Nếu không có history, ưu tiên xử lý cấu hình proxy/bypass trước khi suy luận về bảo mật API.

## 6. Bước 2 — Tạo, xuất và tin cậy Root CA thử nghiệm của ZAP

### 6.1. Tại sao browser cần root CA do ZAP quản lý?

Browser mặc định tin những CA trong kho hệ thống/browser của mình. Khi ZAP chặn HTTPS, nó thường tạo một **chứng thư leaf theo hostname** và ký bằng CA dành cho phiên ZAP. Nếu root CA đó không được trust, browser báo lỗi chứng thư.

Để kiểm thử có ý nghĩa, cần:

1. Dùng **instance ZAP do nhóm kiểm soát**.
2. Xuất **chứng thư root CA công khai** từ phần cấu hình chứng thư động/HTTPS của ZAP; tên mục UI thay đổi theo phiên bản.
3. Kiểm tra fingerprint/nguồn của chứng thư và nhập vào **browser profile hoặc trust store tách biệt dành riêng cho kiểm thử**.
4. Chỉ cho phép sử dụng trong thời gian kiểm thử đã phê duyệt, rồi loại bỏ sau khi kết thúc.
5. **Không xuất hoặc chia sẻ private key của CA**, không commit chứng thư/khóa vào repository nếu chính sách không cho phép.

Một root CA được tin cậy có khả năng khiến client chấp nhận các chứng thư do nó ký cho nhiều hostname. Vì vậy **không cài CA test vào trust store hệ thống một cách rộng rãi** trên máy dùng cho email, ngân hàng hoặc công việc sản xuất; nên dùng browser profile/VM/container riêng.

### 6.2. Quy trình kiểm chứng trust trong browser

Thực hành trên **browser test profile**:

1. Khi chưa import CA, ghi lại lỗi chứng thư khi truy cập staging qua ZAP; đây là lỗi dự kiến của test setup.
2. Import **đúng root CA của instance ZAP hiện tại** vào kho CA được browser profile sử dụng.
3. Khởi động lại browser nếu cơ chế trust yêu cầu.
4. Mở lại hostname staging qua ZAP, kiểm tra chứng thư hiển thị có **hostname phù hợp** và chuỗi ký bởi CA ZAP vừa trust.
5. Xác nhận ZAP thấy request/response HTTPS thực tế, không chỉ tunnel CONNECT.
6. Sau khi xong, gỡ CA test khỏi profile; không dùng lại profile này cho hoạt động nhạy cảm khác.

Không dùng nút **bỏ qua cảnh báo chứng thư** như phương án cấu hình lâu dài. Hãy sửa nguồn tin cậy và hostname đúng thay vì chấp nhận chứng thư không xác định.

### 6.3. Phân biệt CA root và chứng thư leaf

| Thành phần | Nội dung | Có nên chia sẻ? |
|---|---|---|
Root CA certificate (public) của ZAP | Khóa công khai, subject/issuer và chữ ký CA. | Chỉ cho môi trường/client thử nghiệm, sau khi xác nhận nguồn; vẫn cần kiểm soát. |
Root CA private key của ZAP | Khóa cho phép ký chứng thư mới. | **Không chia sẻ, không commit, không đưa vào artifact.** |
Leaf certificate động | Chứng thư ZAP tạo cho `staging.example.test`. | Không phải CA root; thường không nên pin/cài thủ công từng leaf. |
Chứng thư thật của staging/gateway | Được server trình bày cho ZAP. | Phải được ZAP xác minh theo PKI/chính sách TLS của môi trường. |

Nếu thay instance ZAP hoặc tạo mới root CA, client có thể cần cập nhật **CA tương ứng**. Tránh cố định và phân phối key/cert CA dùng chung vô thời hạn cho nhiều máy và môi trường.

### 6.4. Với cURL và Java, trust không luôn giống browser

cURL có thể nhận một file PEM theo cơ chế TLS backend; JVM thường dựa vào trust store khác và thư viện HTTP cũng có thể tùy chỉnh xác thực TLS. Nếu một bài kiểm thử Java phải giao tiếp HTTPS **qua ZAP**, có thể tạo **trust store dành riêng cho test** chứa CA ZAP:

```bash
# Ví dụ minh họa cho môi trường test được phép.
# zap-root-ca.pem là chứng thư CA công khai; mật khẩu truststore
# được quản lý qua secret của runner, không đặt trực tiếp vào command.
keytool -importcert -noprompt \
  -alias zap-test-root \
  -file zap-root-ca.pem \
  -keystore ./zap-test-truststore.p12 \
  -storetype PKCS12
```

Lệnh trên có thể yêu cầu nhập mật khẩu tương tác tùy môi trường; nó chỉ mô tả cách **tạo trust store tách biệt**, không tự cấu hình mọi Java HTTP client sử dụng file đó. Trong test JVM có thể sử dụng các tùy chọn như `javax.net.ssl.trustStore` và `javax.net.ssl.trustStoreType` nếu thư viện hỗ trợ cấu hình trust bằng JVM; không sửa `cacerts` hệ thống cho toàn bộ ứng dụng và không bật chế độ **trust-all**.

File `zap-test-truststore.p12` và `zap-root-ca.pem` chỉ là **đường dẫn ví dụ**, bài học không tạo chúng. Khi kết thúc kiểm thử, xóa credential/CA thử nghiệm và kiểm soát backup/artifact theo quy trình.

## 7. Bước 3 — Xác minh kết nối TLS từ ZAP tới staging

Một lỗi rất thường gặp: browser tin CA ZAP và mở được các trang HTTP, nhưng HTTPS tới staging vẫn thất bại vì **ZAP không tin CA nội bộ ký chứng thư server**.

### 7.1. Chuỗi CA riêng của doanh nghiệp

Giả sử staging dùng chứng thư được ký bởi **Internal Staging CA**:

```text
Browser (tin ZAP Test Root)
  --TLS #1--> ZAP
  --TLS #2--> API Gateway (cert ký bởi Internal Staging CA)
```

Phải cấu hình để **process/runtime ZAP** tin Internal Staging CA trong phạm vi được phép, đồng thời giữ xác minh hostname và thời hạn chứng thư. Nhập CA nội bộ vào browser **không tự giải quyết** trust ở ZAP; nhập CA ZAP vào browser **không giải quyết** trust ở staging.

Nếu ZAP chạy trong container hoặc JVM riêng, kho CA/Java trust store trong container/JVM đó có thể khác máy host. Việc browser trên host tin Internal CA không chứng minh container cũng tin.

### 7.2. Những thông tin cần kiểm tra khi TLS handshake lỗi

| Dấu hiệu | Kiểm tra |
|---|---|
`certificate verify failed` / `PKIX path building failed` | Root/intermediate CA đã có trong trust store của **process lỗi** chưa? |
`hostname mismatch` | URL host có khớp SAN của server certificate không? |
`certificate expired` / `not yet valid` | Thời hạn chứng thư và đồng hồ hệ thống. |
`unknown_ca` | Chặng TLS nào không tin CA ký chứng thư? |
`handshake_failure` | Protocol/cipher policy, mTLS, proxy TLS interception, kết nối tầng trung gian. |
Chỉ lỗi qua proxy doanh nghiệp | Có thêm lớp giải mã TLS/upstream proxy và CA doanh nghiệp không? |
Lỗi khi đổi giữa hostname DNS và IP | Chứng thư thường cấp cho **hostname**; gọi trực tiếp IP có thể sai SAN/SNI. |

Khi kiểm tra, ghi rõ **bên nào tạo lỗi**: browser, ZAP, upstream proxy hay server. Chỉ một chuỗi log “SSL error” không đủ để xác định nên tin CA nào.

### 7.3. Chứng thư hai chiều (mTLS)

Với **mutual TLS**, server yêu cầu client trình bày chứng thư định danh. Nếu ZAP đứng giữa, trong nhiều kiến trúc:

- Browser xác thực với ZAP trên chặng **Client → ZAP**.
- ZAP mới là TLS client đối với staging trên chặng **ZAP → server**, nên **có thể phải trình bày client certificate được cấp phép** cho server.
- Chứng thư client/private key phải được giữ bí mật và cấu hình theo tính năng mà phiên bản công cụ thực sự hỗ trợ.
- Việc mang chứng thư qua proxy không tương đương **chuyển tiếp nguyên vẹn danh tính TLS của browser** trong mọi trường hợp.

Nếu không thể thiết lập mTLS interception theo chính sách, hãy dùng **test client được cấp chứng thư**, security tests tại tầng ứng dụng hoặc phương án giám sát phù hợp. Không tắt mTLS ở production để scanner truy cập.

### 7.4. HSTS và certificate pinning

- **HSTS** yêu cầu browser chỉ dùng HTTPS cho host, không phải nguyên nhân duy nhất của lỗi MITM. Browser vẫn có thể chấp nhận kết nối TLS được xác minh bằng CA mà profile thử nghiệm đã trust, tùy chính sách.
- **Certificate/public-key pinning** trong ứng dụng client có thể từ chối chứng thư leaf do ZAP tạo dù root CA ZAP đã được nhập. Đây là đặc tính bảo vệ theo thiết kế.
- Nếu cần kiểm thử ứng dụng có pinning, dùng **test build được chủ sở hữu phê duyệt**, trong đó cấu hình pin/trust được thiết kế cho môi trường thử nghiệm. **Không đề xuất xóa pinning khỏi bản production** hoặc cài CA không tin cậy để ép vượt.

## 8. Bước 4 — Kết nối tới mạng nội bộ: DNS, VPN và firewall

DAST có thể chạy trên desktop, VM, container hoặc CI runner. Đường kết nối tới staging phụ thuộc **vị trí chạy thực tế của ZAP**, không chỉ vị trí của người dùng.

### 8.1. Phân biệt có DNS với có đường mạng

Một hostname `orders.staging.internal` có thể chỉ phân giải được khi máy thuộc VPN doanh nghiệp. Ngay cả khi DNS trả IP, firewall/network policy có thể chưa cho phép kết nối TCP tới cổng dịch vụ.

Các lớp cần lần lượt xác minh:

1. **Name resolution:** ZAP/runtime có tra được đúng địa chỉ staging qua DNS đã cấp không?
2. **Routing:** địa chỉ đó có đường đi qua VPN, subnet, VPC hoặc mạng Docker phù hợp không?
3. **Network ACL/firewall:** nguồn scanner có được phép kết nối đến port đích không?
4. **TLS:** server certificate, SNI, CA, mTLS có phù hợp không?
5. **HTTP routing:** Host header, base path và reverse proxy có đưa request đúng service không?
6. **Auth/application:** session, role, rate limit và dữ liệu fixture có hợp lệ không?

Đừng bắt đầu bằng active scan khi còn lỗi **DNS/TCP/TLS** cơ bản; ở giai đoạn này cần smoke test và log kết nối.

### 8.2. VPN và DNS split-horizon

Với split-horizon DNS, cùng hostname có thể trả địa chỉ khác nhau trong/ngoài VPN. Một container CI không nằm trong VPN của host có thể phân giải khác dù chạy trên cùng máy phát triển.

| Quan sát | Khả năng | Cách khắc phục được phép |
|---|---|---|
Host laptop truy cập staging, container ZAP không được | Container không có đường VPN/DNS giống host. | Thiết kế network/runner phù hợp, kiểm tra resolver và route của container. |
DNS phân giải ra IP công khai thay vì IP staging nội bộ | Split DNS chưa áp cho runtime. | Dùng resolver được IT cấp, không tự ghi đè DNS để trỏ vào hệ thống không được phép. |
TCP timeout | Firewall, routing hoặc proxy bắt buộc. | Xác minh allowlist nguồn và rule mạng với người quản trị. |
TLS lỗi sau khi VPN kết nối | CA nội bộ hoặc SNI/hostname khác. | Cập nhật trust store đúng chặng, không tắt TLS validation. |
HTTP 403 sau khi TCP/TLS hoạt động | WAF/gateway/auth/access policy. | Đối chiếu log và test account trước khi kết luận. |

**Không sử dụng scanner để vượt kiểm soát mạng** hoặc thử dò các host/port nội bộ ngoài danh sách được cấp phép. Việc có VPN không đồng nghĩa toàn bộ mạng là phạm vi kiểm thử.

### 8.3. Trường hợp đi qua upstream corporate proxy

Nếu mạng yêu cầu proxy ra ngoài, ZAP cần được cấu hình **upstream proxy** phù hợp:

```mermaid
flowchart LR
    B["Browser: proxy ZAP local"] --> Z["ZAP"]
    Z --> U["Upstream proxy doanh nghiệp"]
    U --> G["Gateway staging"]
    G --> A["App staging"]
```

Cần phân biệt **cấu hình proxy browser** với **cấu hình upstream của ZAP**. Browser chỉ biết ZAP; nếu ZAP không biết đi qua corporate proxy, request có thể thất bại sau bước CONNECT/TLS.

Ngoài ra:

- Upstream proxy có thể yêu cầu **Proxy-Authorization**, khác với header `Authorization` dành cho API.
- Một upstream có thể có chính sách **không proxy các host nội bộ**, hoặc dùng PAC/no-proxy; phải làm theo đường mạng đã được duyệt.
- Corporate TLS interception có thể trình bày chứng thư ký bởi CA doanh nghiệp trên chặng upstream; **ZAP phải tin CA này** nếu nó là TLS peer thực tế.
- Khi nhận `407 Proxy Authentication Required`, kiểm tra upstream proxy credentials, không nhầm với `401` của API.

Không hardcode thông tin xác thực proxy vào lệnh shell, URL hay artifact CI.

## 9. Bước 5 — Container, máy host và `localhost`

Một lỗi phổ biến trong CI và Docker:

```text
Laptop host:
  127.0.0.1:3000  -> app chạy trên host

Container ZAP:
  127.0.0.1:3000  -> CHÍNH container ZAP

Browser host:
  127.0.0.1:8080  -> listener ZAP, nếu cổng đã publish/bind đúng
```

Địa chỉ loopback **không đi xuyên qua ranh giới container**. Khi scanner nằm trong container, `localhost` của nó không chỉ tới ứng dụng trên máy host hoặc container khác.

### 9.1. Các mô hình mạng Docker thường gặp

| Target | Cách kết nối về mặt kiến trúc | Cần xác minh |
|---|---|---|
App chạy trên máy host, ZAP trong container | Dùng hostname/địa chỉ host **được Docker platform hỗ trợ**. | Hostname phân giải đúng và app bind cổng có thể truy cập từ container. |
App và ZAP là hai container cùng user-defined network | Kết nối bằng **service/container DNS name** trên mạng đó. | Network membership, port bên trong container, route và TLS hostname. |
App nằm sau staging gateway | Container cần route/DNS qua gateway. | Chọn public staging URL được phép thay vì dò IP service. |
Browser trên host, ZAP trong container | Publish listener ZAP **chỉ tới loopback host nếu phù hợp**, rồi cấu hình browser đúng cổng. | Host bind, container listener, firewall và bảo vệ ZAP API. |
ZAP chạy trên CI runner ở VPC | Runner cần network policy và resolver được cấp. | Không giả định runner có cùng VPN/session với laptop. |

Trên một số môi trường Docker Desktop, hostname `host.docker.internal` được hỗ trợ để container liên lạc với máy host; trên các môi trường Linux khác có thể cần cấu hình mạng riêng. **Không coi `host.docker.internal` là hostname được bảo đảm trên mọi nền tảng hoặc là giải pháp cho mọi kiểu VPN.**

### 9.2. Ví dụ cách suy luận đường dẫn (không phải cấu hình quét tự động)

```text
Case A: ZAP Desktop + browser cùng máy
  Browser proxy = 127.0.0.1:8080
  ZAP target    = https://staging.example.test

Case B: ZAP container + app container cùng network
  ZAP target    = http://orders-app:8080
  Lưu ý: URL này là service nội bộ, có thể khác public gateway
  và phải nằm trong phạm vi thử nghiệm được cấp phép.

Case C: ZAP trên CI runner + staging qua VPN/VPC
  ZAP target    = https://staging.example.test
  Runner phải có DNS/route/firewall/trust phù hợp.
```

Case B có thể hữu ích cho **smoke scan kỹ thuật nội bộ**, nhưng kết quả không thay thế DAST tại **public entry point** nếu thực tế người dùng đi qua gateway/WAF/TLS termination. Đối chiếu cả hai đường theo kế hoạch đã phê duyệt và không tự bypass gateway sản xuất.

### 9.3. Giới hạn exposure của proxy listener

Trên máy phát triển, ưu tiên bind listener vào **loopback** nếu chỉ client cùng máy cần dùng. Trong Docker/CI, nếu bắt buộc expose port, giới hạn publish/firewall/namespace và bảo vệ **ZAP API**; đừng làm cho proxy/API điều khiển scanner có thể truy cập công khai.

Một proxy mở ra mạng rộng có thể bị người khác sử dụng để chuyển traffic hoặc điều khiển quá trình scan. Không tắt xác thực API hay bind `0.0.0.0` rộng chỉ để “giải quyết nhanh” lỗi kết nối.

## 10. Bước 6 — Những giao thức và lớp bảo vệ có thể làm khác kết quả

### 10.1. WebSocket

Một ứng dụng có thể bắt đầu bằng HTTP Upgrade rồi dùng WebSocket cho thông điệp thời gian thực. Cần xác minh **ZAP phiên bản/add-on hiện tại có bắt và phân tích các frame quan tâm không**. HTTP history chỉ có handshake chưa chứng minh nội dung WebSocket đã được quan sát hoặc kiểm thử đầy đủ.

### 10.2. HTTP/2, HTTP/3 và gRPC

Không mặc định mọi proxy kiểm thử hỗ trợ tất cả protocol hoặc hiển thị mọi frame giống browser:

- HTTP/2 dùng cơ chế framing/multiplexing khác HTTP/1.1.
- HTTP/3 dùng QUIC/UDP và có thể không đi qua cùng đường proxy theo cách mong đợi.
- gRPC thường dùng HTTP/2 và payload Protobuf; công cụ HTTP chung có thể không hiểu đầy đủ semantic method/message.

Nếu công cụ không quan sát được traffic, dùng **test client/gateway/test harness có hỗ trợ giao thức**; ghi rõ scope/coverage thay vì kết luận endpoint không tồn tại. Việc thay protocol trong một test profile phải được ghi lại để kết quả còn so sánh được.

### 10.3. Certificate pinning và các client không phải browser

Mobile app, SDK hoặc service client có thể pin chứng thư, dùng trust store riêng hoặc bỏ qua proxy của OS. Nếu ứng dụng client không dùng ZAP proxy, HTTP history trống dù API đang được gọi; đừng cố chặn traffic bằng cách làm yếu bảo vệ production. Nên phối hợp với chủ sở hữu để có **test build** hoặc kiểm thử API từ một client được thiết kế cho staging.

### 10.4. HTTP cache, WAF và header gốc

Khi proxy thay đổi kết nối, các lớp trung gian có thể:

- Tạo/cập nhật `Via`, `Forwarded`, `X-Forwarded-For` hoặc header tracing.
- Trả response cache, redirect, challenge, 403/429 thay backend.
- Xử lý path rewrite và Host/SNI routing.
- Áp rate limit theo IP của ZAP/runner thay IP người dùng thực.

**Không tin giá trị `X-Forwarded-For` do client tự gửi làm chứng cứ nhận dạng** khi không có boundary of trust phù hợp. Khi review log, cần biết gateway nào được phép tạo/sửa những header này.

## 11. Quy trình kiểm tra kết nối theo tầng

Để chẩn đoán có hệ thống, hãy kiểm tra từ gần client tới gần server. Một lỗi ở tầng trước phải được sửa trước khi diễn giải tầng sau.

```mermaid
flowchart TD
    A["Bắt đầu: URL staging được phê duyệt"] --> B{"Client có kết nối ZAP listener?"}
    B -- "Không" --> C["Sửa host/port/proxy/bypass"]
    B -- "Có" --> D{"ZAP History có request?"}
    D -- "Không" --> E["Kiểm tra proxy client, CONNECT, TLS và loại traffic"]
    D -- "Có" --> F{"ZAP phân giải DNS/route tới target?"}
    F -- "Không" --> G["Kiểm tra VPN, container DNS, firewall, upstream proxy"]
    F -- "Có" --> H{"TLS chặng ZAP → server hợp lệ?"}
    H -- "Không" --> I["CA server, hostname, mTLS, certificate policy"]
    H -- "Có" --> J{"Response đúng service/role?"}
    J -- "Không" --> K["Đối chiếu gateway/WAF/auth, proxy 401/403/407/429"]
    J -- "Có" --> L["Smoke test đạt; xác nhận scope và tiến hành DAST có kiểm soát"]
```

### 11.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân phổ biến | Phép kiểm chứng trước khi sửa |
|---|---|---|
Trang mở được, ZAP History trống | Browser/API client không đi qua proxy hoặc bypass hostname. | So client proxy config và một request test an toàn. |
ZAP có `CONNECT` nhưng không thấy HTTP body | HTTPS chưa được intercept/CA chưa được trust hoặc traffic tunnel. | Kiểm tra chứng thư browser và khả năng HTTP decoding. |
Browser cảnh báo CA | Root CA ZAP chưa được tin cậy trong test profile. | Xem issuer/fingerprint của leaf và CA đã export. |
ZAP báo `PKIX path building failed` | CA staging/corporate thiếu trong trust store phía ZAP. | Kiểm tra chặng lỗi và chain của target. |
`Connection refused` tới `127.0.0.1` từ container | Dùng loopback của container thay host. | Xem nơi process app chạy và địa chỉ từ namespace ZAP. |
`Name or service not known` | DNS không phân giải từ môi trường ZAP. | Resolver/VPN/split DNS của runner hoặc container. |
TCP timeout | Firewall, route, VPN hoặc proxy doanh nghiệp. | Đường mạng được cấp phép và port đích. |
`407 Proxy Authentication Required` | Upstream proxy cần auth. | Proxy settings của ZAP và policy credential riêng. |
`401` từ API | Token thiếu/hết hạn/sai audience, auth config. | Phiên user test, header và auth/gateway logs. |
`403` từ gateway/WAF | Policy hoặc rule chặn traffic scan. | Log nguồn tạo response, request ID. |
`429` khi spider/active scan | Rate limit, bot protection hoặc tải lớn. | Dừng/giảm tải theo guardrails, đánh dấu thiếu coverage. |
`502/503/504` | Upstream không khỏe, timeout hoặc gateway routing. | App health, upstream logs và tình trạng hệ thống. |
Chỉ lỗi một API path | Host/SNI/base path, session, route rewrite, method. | So request thành công qua gateway với request ZAP. |

Không tự coi `403` nghĩa là ứng dụng “đã chống được injection”: nếu WAF chặn trước backend, code phía sau **chưa được quan sát** trong request đó.

### 11.2. Ghi bằng chứng để không suy đoán

Một bản ghi chẩn đoán kết nối nên có:

```text
Environment: staging
Public target: https://staging.example.test/api/health
Browser/client proxy: 127.0.0.1:8080
ZAP runtime: desktop / container / CI runner
Target DNS from ZAP: RESOLVED / FAILED
Route from ZAP: REACHABLE / BLOCKED
TLS client->ZAP: TRUSTED / FAILED
TLS ZAP->target: TRUSTED / FAILED
Auth context: guest / test-customer / test-admin
Result: HTTP status, Content-Type, request ID (if any)
Response origin: gateway / WAF / app / unknown
Data handling: redacted, test-only
Coverage: REACHED / NOT_REACHED / NEEDS_REVIEW
```

Các trạng thái là **schema minh họa cho hồ sơ kiểm thử**, không phải output chuẩn của ZAP. Một phép thử có thể đạt kết nối nhưng vẫn bị thiếu scope/auth; cần ghi tách biệt.

## 12. Thực hành hoàn chỉnh: ZAP Desktop và API staging HTTPS

### 12.1. Bối cảnh

Giả sử:

- Browser thử nghiệm và ZAP Desktop chạy trên cùng một máy.
- API staging có domain `staging.example.test`, chỉ dùng dữ liệu giả.
- ZAP listener tại `127.0.0.1:8080`.
- Staging dùng chứng thư server hợp lệ theo PKI nội bộ; nơi chạy ZAP được cấp quyền truy cập qua VPN.
- Team chỉ được phép quan sát một endpoint đọc `GET /api/health` và một endpoint cần login ở giai đoạn đầu.

### 12.2. Các bước thực hiện

1. **Xác nhận authorization/scope:** host, cổng, URL, thời điểm quét, người chịu trách nhiệm và dữ liệu giả.
2. **Kiểm tra kết nối trực tiếp qua đường mạng được duyệt:** DNS/VPN/gateway có hoạt động, đúng hostname, không cần đổi target sang upstream nội bộ.
3. **Bật ZAP listener local** và cấu hình browser test profile dùng proxy đó cho HTTP và HTTPS.
4. **Xuất ZAP Root CA public**, xác minh fingerprint, nhập vào test profile; không đưa private key vào nơi khác.
5. **Kiểm tra TLS tới staging từ ZAP:** nếu staging có internal CA, cấu hình trust đúng trong ZAP runtime theo quy trình môi trường; không tắt verification.
6. **Gọi `GET /api/health` qua browser hoặc cURL đã cấu hình proxy.**
7. **Xem History và response:** xác minh host, path, status, Content-Type và service trả về đúng; đối chiếu request ID/log nếu có.
8. **Thiết lập Context và scope:** chỉ cho phép những URL được duyệt; đánh dấu login/IdP bên ngoài phạm vi active scan.
9. **Thử một tài khoản test** qua login hợp lệ; xác nhận request API có thể truy cập trong đúng phiên, không lưu cookie/token trong report.
10. **Chạy passive analysis** trên traffic đã quan sát, đánh giá cảnh báo và độ bao phủ trước khi đề nghị active scan.
11. **Dọn dẹp:** gỡ CA khỏi browser profile, thu hồi credential test khi cần, xóa artifacts tạm theo chính sách.

Kết quả mong đợi không phải “ZAP chạy nhưng không có alert”, mà là **có request/response thực sự đi qua proxy, TLS ở cả hai chặng tin cậy đúng cách và scope được xác nhận**.

### 12.3. Điều không nên làm khi thử

- Chấp nhận cảnh báo cert không rõ nguồn trong browser chính.
- Import private key ZAP CA vào runner hoặc hệ thống người dùng thật.
- Vô hiệu hóa validation TLS để vượt qua lỗi self-signed certificate.
- Gửi request đến production hoặc IdP bên thứ ba chỉ vì redirect tự động.
- Bật active scan trên API tạo/xóa dữ liệu ngay khi vừa sửa xong mạng.
- In `Authorization`, session cookie hoặc response chứa dữ liệu nhạy cảm vào log và report.

## 13. Thực hành thứ hai: ZAP trong CI container

### 13.1. Những điều kiện cần kiểm tra riêng

Một CI job chạy container ZAP cần xác minh:

| Chủ đề | Desktop và browser cùng máy | CI container |
|---|---|---|
Proxy listener | `127.0.0.1` của host. | `127.0.0.1` của container; publish/bind chỉ khi có client khác cần kết nối. |
DNS | Resolver của desktop/VPN. | Resolver của runner/container, có thể khác. |
Trust CA | Browser profile hoặc app trust store. | Trust store của image/JVM/tool trong container. |
Mạng nội bộ | VPN người dùng. | VPC/runner/VPN tunnel đã cấp cho CI, không mặc định có. |
Auth | Browser login thủ công/test. | Test credential, token/session automation và secret store. |
Logs | Local ZAP history. | Console, artifacts, lưu trữ tập trung; phải redaction. |
Scope | Context được review. | Configuration-as-code, allowlist và approval cho active scan. |

Không dùng lại một file cấu hình máy cá nhân và giả định nó sẽ hoạt động trong một runner khác. Nên thiết kế một **smoke preflight job** kiểm tra reachability và TLS trước khi chạy DAST, báo kết quả rõ.

### 13.2. Ví dụ ZAP Baseline dành cho môi trường được phép

Một lệnh Baseline có thể minh họa cách CI thu passive alerts từ endpoint staging:

```bash
# Chỉ chạy sau khi runner/container đã có DNS, route và CA phù hợp.
# Baseline có thể crawl/gửi request; đây không phải hoạt động zero-impact.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r baseline-report.html \
  -J baseline-report.json
```

Đây chỉ là **ví dụ workflow**, không bao gồm toàn bộ security context, authentication, CA, secret management, throttle hoặc monitoring. Trong pipeline thật cần **pin image digest/tag phiên bản đã kiểm thử**, giới hạn host/URL và scan policy, xác định nơi đặt artifacts không chứa bí mật, và chạy thử trên staging an toàn.

**ZAP Baseline** có thể thực hiện khám phá request rồi phân tích thụ động; nó **không đồng nghĩa “không gửi request”**. Không suy ra “0 alert” nghĩa backend an toàn nếu runner không kết nối đúng hoặc request nhận toàn `401/403`.

### 13.3. Gate nên phân biệt lỗi mạng và kết quả bảo mật

Ví dụ các trạng thái:

```text
NETWORK_DNS_ERROR      Runner/ZAP không phân giải được staging
NETWORK_ROUTE_ERROR    Không có đường TCP đến target được cấp phép
PROXY_CONFIG_ERROR     Browser/client không đi qua ZAP dự kiến
TLS_CLIENT_TRUST_ERROR Client không tin ZAP Test CA
TLS_UPSTREAM_ERROR     ZAP không xác minh được TLS với server
AUTH_NOT_READY         Session/token/role test chưa hợp lệ
SCAN_ABORTED_SAFETY    Dừng do 429, tải hoặc tác dụng phụ vượt guardrail
SCAN_NOT_COVERED       Route/method/role quan trọng chưa được kiểm tra
FINDING_NEEDS_TRIAGE   Có cảnh báo chưa xác minh
VERIFIED_ISSUE         Đã xác minh lỗi theo chính sách
TESTED_NO_FINDING      Phép thử chỉ định đã chạy và chưa phát hiện lỗi tương ứng
```

Các nhãn trên là **mẫu quản trị của nhóm**, không phải enum ZAP chuẩn. Với lỗi DNS/TLS/route, pipeline không nên phát hành báo cáo “security PASS” chỉ vì không có finding.

## 14. Đọc kết quả ZAP cùng với SAST

Proxy/TLS/mạng là điều kiện để **DAST quan sát runtime**, không phải phép sửa lỗi bảo mật trong code.

| Vấn đề | SAST: Semgrep/CodeQL | DAST: ZAP |
|---|---|---|
SQL query động với input HTTP | Có thể tìm đường source → sink trong code. | Cần endpoint, auth và input đến đúng service để quan sát phản hồi. |
Cookie thiếu `Secure`/`HttpOnly` | Có thể review cấu hình framework. | Xem `Set-Cookie` thực tại public gateway/browser. |
API trả stack trace | Tìm handler trả `ex.getMessage()`. | Quan sát response lỗi trong điều kiện được phép. |
WAF chặn payload | Không tự xác định toàn bộ runtime WAF từ source ứng dụng. | Nhìn thấy block, cần gateway log để biết backend có nhận request. |
Lỗi certificate chain staging | Có thể xem code/config TLS, chưa chắc đúng deploy. | Phát hiện handshake/trust problem, nhưng đó là **lỗi setup/hạ tầng**, không mặc nhiên finding ứng dụng. |
Role/tenant authorization | Có thể xem code kiểm tra quyền theo model. | Cần tài khoản A/B và resource fixtures để xác minh hành vi. |

Ví dụ, CodeQL chỉ ra một đường SQL injection ở code. DAST qua ZAP nhận `403` vì WAF chặn request trước backend. Kết luận đúng là: **SAST phát hiện nguy cơ tại code; DAST chưa xác minh được hành vi backend trên request này**. Không đóng finding là false positive chỉ vì gặp WAF.

## 15. Tình huống xử lý sự cố: browser vào được nhưng ZAP container báo 502

### 15.1. Bối cảnh mô phỏng

Team có:

- Ứng dụng Orders staging chạy trên host ở cổng `3000`.
- Browser trên host gọi `http://127.0.0.1:3000/api/health` và nhận 200.
- ZAP chạy trong container riêng; scan target được cấu hình nhầm thành `http://127.0.0.1:3000`.
- Một upstream proxy nội bộ cũng có thể được cấu hình trong runtime của runner.

Các quan sát:

```text
Host browser -> http://127.0.0.1:3000/api/health  -> 200
ZAP container -> http://127.0.0.1:3000/api/health -> Connection refused
CI report -> no alerts / scan error
```

Đây là **kịch bản giả định**, không phải kết quả đã chạy trên máy hiện tại.

### 15.2. Chẩn đoán từng bước

1. `127.0.0.1` trong ZAP container trỏ về **container**, không phải máy host.
2. Xác định app có lắng nghe trên interface mà container được cấp phép truy cập không.
3. Chọn cơ chế mạng Docker được hỗ trợ (service name trong user-defined network hoặc host gateway của nền tảng) và kiểm tra DNS/route.
4. Nếu dùng hostname mới với HTTPS, xác minh **SAN/SNI và trust store** thay vì đổi sang IP bỏ qua xác minh.
5. Nếu có upstream proxy, kiểm tra request nội bộ đi theo route đúng chính sách; không để proxy sai đưa localhost ra Internet.
6. Chỉ sau khi kết nối và kiểm tra `GET /api/health` đạt mới chạy discovery/passive scan có giới hạn.
7. Ghi `NETWORK_ROUTE_ERROR` cho lượt scan ban đầu; **không ghi “0 lỗ hổng”**.

### 15.3. Bài tập

1. Vì sao browser trên host nhận 200 nhưng container nhận `Connection refused`?
2. Nếu ứng dụng và ZAP ở hai container cùng network, nên dùng địa chỉ nào thay cho `localhost`?
3. Nếu ZAP đi qua HTTPS và browser báo certificate error, lỗi thuộc chặng TLS nào?
4. Nếu browser tin CA ZAP nhưng ZAP không tin chứng thư CA nội bộ của staging, phải điều chỉnh trust ở đâu?
5. Khi ZAP đứng giữa kết nối mTLS, vì sao browser client certificate không tự động đủ cho chặng ZAP → server?
6. Tại sao không nên thêm `--insecure` vào mọi request để bỏ qua lỗi chứng thư?
7. Vì sao một báo cáo ZAP không có findings sau khi scan thất bại do DNS không đủ để chấp nhận release?
8. Nếu gateway trả 403, cần log/request ID nào để xác minh backend đã nhận request chưa?

### 15.4. Hướng trả lời ngắn

- `localhost` phụ thuộc **network namespace**; container không nhìn thấy loopback host theo mặc định.
- Với hai container cùng mạng, thường dùng **service name và port nội bộ**; với host dùng cơ chế Docker được nền tảng hỗ trợ và phê duyệt.
- Tin CA ZAP là cho **client → ZAP**; tin CA server nội bộ là cho **ZAP → staging**.
- mTLS đòi TLS client trên chặng upstream có danh tính được server chấp nhận.
- Bỏ qua TLS validation che lỗi trust/hostname và làm yếu phép kiểm thử.
- Scan không kết nối được phải ghi **NOT_COVERED/SCAN_ERROR**, không phải PASS.

## 16. Checklist trước và sau khi chạy DAST qua proxy

| Trước kiểm thử | Trong kiểm thử | Sau kiểm thử |
|---|---|---|
Xác nhận target, host, scope được phép và loại scan. | Xác nhận ZAP History thấy request của đúng target. | Ghi tool version, target, build ID, scan ID. |
Chọn nơi ZAP chạy: host, VM, container, runner. | Theo dõi DNS, TLS và lỗi route từ runtime ZAP. | Phân loại network/auth/coverage lỗi riêng khỏi findings. |
Đặt proxy listener ở interface/cổng tối thiểu cần thiết. | Kiểm tra CONNECT và nội dung HTTPS có được quan sát đúng. | Gỡ CA ZAP khỏi test browser/profile nếu không còn dùng. |
Chuẩn bị root CA ZAP và CA staging đúng trust store. | Không tắt TLS verification hoặc vượt mTLS/pinning. | Xóa/truy cập hạn chế các file CA/truststore/test token tạm. |
Xác minh VPN, DNS, upstream proxy, firewall có quyền. | Đối chiếu WAF, gateway, 401/403/407/429, rate limit. | Redact request/response/token khỏi HTML/JSON reports. |
Chuẩn bị account test, fixture và chỉ các endpoint an toàn. | Dừng nếu có tác dụng phụ, tăng 5xx hoặc tải bất thường. | Triage từng finding và lưu bằng chứng đúng tầng. |
Thiết lập timeout, request budget và emergency stop. | Không mở rộng sang host/IdP ngoài scope. | Xác minh không còn job/request và side effect tồn đọng. |

## 17. Tổng kết

Thiết lập DAST qua proxy thành công đòi hỏi **ba điều kiện đồng thời**: client thực sự gửi traffic qua ZAP; ZAP có đường kết nối đúng tới staging qua DNS/VPN/firewall/upstream proxy; và **cả hai chặng TLS** đều được xác minh theo chính sách. Root CA thử nghiệm của ZAP phục vụ chặng **client → proxy**, trong khi CA của staging hoặc corporate proxy phục vụ chặng **proxy → server**. Đừng giải quyết lỗi bằng cách tắt kiểm tra chứng thư hoặc cài CA thử nghiệm toàn hệ thống.

Trong môi trường container và CI, luôn nhớ **`localhost` thuộc namespace đang chạy**. Phải xác minh đúng DNS, host gateway/service name, public base URL, gateway routing và quyền mạng. Sau khi traffic hợp lệ xuất hiện trong ZAP History mới có cơ sở đánh giá passive/active scan, authentication và security findings. Nếu scanner chỉ gặp `401`, `403`, `407`, lỗi TLS hoặc timeout, hãy ghi **lỗi kết nối/thiếu coverage** thay vì gọi đó là hệ thống an toàn.

Kết hợp **OWASP ZAP** ở runtime với **Semgrep/CodeQL** ở source giúp nhóm **DEVSECOPS_SAST_DAST** đối chiếu vấn đề bảo mật giữa code, mạng và bản triển khai. Một cấu hình proxy và chứng thư đúng không chỉ làm scanner chạy được: nó tạo điều kiện để các kết luận về lỗ hổng có **đường request/response, quyền kiểm thử, tính toàn vẹn TLS và phạm vi quan sát có thể kiểm chứng**.
