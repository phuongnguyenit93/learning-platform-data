# Kiểm thử API dùng API key hoặc thông tin xác thực tùy chỉnh

## Mục tiêu bài học

Không phải API nào cũng đăng nhập bằng biểu mẫu, cookie phiên hay OAuth. Nhiều dịch vụ nội bộ, API cho đối tác và hệ thống máy-với-máy dùng **API key** trong HTTP header, khóa gửi theo quy ước riêng, chữ ký **HMAC**, chứng chỉ **mTLS** hoặc tổ hợp nhiều điều kiện. Khi thực hiện **DAST (Dynamic Application Security Testing)**, nếu scanner không đưa đúng thông tin xác thực vào mỗi request, báo cáo có thể chỉ bao phủ các phản hồi 401/403 và trang lỗi, trong khi những chức năng quan trọng phía sau vẫn chưa được kiểm thử.

Bài học thuộc chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là chuẩn bị danh tính thử nghiệm, kiểm tra xác thực và phân quyền trên API đang chạy, cấu hình luồng request cho **OWASP ZAP**, đọc và xác minh phát hiện, xử lý cảnh báo sai và tích hợp vào CI/CD. **Semgrep** và **CodeQL** được dùng bổ trợ để phân tích cách ứng dụng đọc, lưu và kiểm tra credential trong mã nguồn.

Sau bài học, bạn có thể:

- Phân biệt **xác thực (authentication)**, **phân quyền (authorization)** và quản lý phiên/credential.
- Nhận biết cách truyền API key thông dụng và rủi ro khi đưa khóa vào query string, log hoặc redirect.
- Thiết kế ma trận kiểm thử với khóa hợp lệ, thiếu, sai, hết hạn, bị thu hồi và khóa thuộc principal khác.
- Đảm bảo ZAP gửi đúng credential đến đúng target, không làm lộ khóa sang endpoint ngoài phạm vi.
- Hiểu vì sao HMAC, mTLS hoặc request signing tùy chỉnh cần cách kiểm thử khác việc đặt một header cố định.
- Phân tích phản hồi HTTP, xác minh kết quả DAST và phân biệt lỗi xác thực với lỗi phân quyền.
- Tổ chức dữ liệu thử, secret store, giám sát và cổng kiểm tra CI/CD an toàn.

## 1. API key là gì và khác phiên đăng nhập ở đâu?

**API key** là một giá trị bí mật hoặc mã định danh mà client trình bày để server nhận biết bên gọi và áp dụng chính sách tương ứng. Tùy thiết kế, khóa có thể đại diện cho **ứng dụng**, **service account**, **đối tác**, **tenant** hoặc **người dùng**. Một API key không mặc nhiên có danh tính người dùng cuối; server phải có ánh xạ cụ thể từ key đến principal và quyền.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai hoặc hệ thống nào đang gọi? | Khóa K-A được ánh xạ đến service account partner-a |
| **Authorization** | Principal đó được thao tác với tài nguyên nào? | partner-a chỉ đọc đơn hàng thuộc tenant A |
| **Credential lifecycle** | Khóa được cấp, lưu, xoay, hết hạn và thu hồi như thế nào? | Key mới thay key cũ sau một khoảng chuyển tiếp |
| **Session / request context** | Các request tiếp theo chứng minh danh tính bằng gì? | Mỗi request kèm key hoặc chữ ký; đôi khi kết hợp token phiên |
| **Transport security** | Bí mật được truyền qua kênh nào? | HTTPS, chứng chỉ client khi dùng mTLS |
| **Audit identity** | Ai thực hiện hành động trong log? | Principal ID, key ID đã rút gọn, request ID; không ghi secret |

API key truyền theo mỗi request thường là dạng **bearer credential**: ai có giá trị khóa và có thể gửi nó theo yêu cầu của server thì có khả năng sử dụng quyền của khóa. Vì vậy không được xem một chuỗi khó đoán là đủ bảo mật nếu khóa bị lộ, không có giới hạn quyền hoặc thiếu khả năng thu hồi.

### Xác thực thành công không bảo đảm phân quyền đúng

Giả sử partner A và partner B đều có API key hợp lệ. Cả hai được phép gọi GET /api/orders/{id}, nhưng phải chỉ đọc đơn của chính tenant mình. Một request của A có **khóa hợp lệ** vẫn phải bị từ chối khi yêu cầu đơn của B. Đây là lỗi **object-level authorization** nếu server chỉ kiểm tra key đúng mà không kiểm tra quyền trên đối tượng.

Khi lập kế hoạch DAST, phải tách **“có vào được API không?”** và **“đã vào được rồi có truy cập được tài nguyên sai quyền không?”**.

## 2. Các cơ chế xác thực cần nhận diện

### 2.1. API key trong header

Các ứng dụng có thể quy định một header riêng:

~~~http
GET /api/v1/catalog HTTP/1.1
Host: staging-api.example.test
X-API-Key: REDACTED_TEST_KEY
Accept: application/json
~~~

Hoặc một số hệ thống dùng Authorization với scheme do nhà cung cấp định nghĩa:

~~~http
GET /api/v1/catalog HTTP/1.1
Host: staging-api.example.test
Authorization: ApiKey REDACTED_TEST_KEY
Accept: application/json
~~~

Đây là **hai giao ước minh họa**, không phải cú pháp phổ quát. Hãy đối chiếu tài liệu API và code/gateway thực tế để biết tên header, scheme, định dạng khoảng trắng, tiền tố và cách server kiểm tra.

**Không được mặc định** rằng mọi API hiểu X-API-Key, Bearer hay ApiKey theo cùng một cách. Một hệ thống có thể chấp nhận khóa ở proxy, hệ thống khác kiểm tra ngay trong ứng dụng; có nơi còn yêu cầu ràng buộc IP, tenant header hoặc chữ ký bổ sung.

### 2.2. API key trong query hoặc body

Một số API cũ nhận key qua URL query hoặc form body. Tuy có thể hoạt động về kỹ thuật, **query string làm tăng nguy cơ lộ khóa** qua browser history, log, metric, referrer, reverse proxy và công cụ giám sát. Với thiết kế mới, nên ưu tiên header phù hợp qua HTTPS.

Nếu buộc kiểm thử hệ thống cũ có key trong query:

- Chỉ dùng khóa test có quyền tối thiểu và tuổi thọ ngắn.
- Đảm bảo báo cáo, HAR, log và ảnh chụp đã che hoặc loại giá trị key.
- Không gửi URL chứa key vào ticket, chat, trang tài liệu hoặc redirect ngoài phạm vi.
- Kiểm tra quy trình làm sạch log và khả năng chuyển sang cơ chế an toàn hơn.

### 2.3. Chữ ký HMAC trên từng request

Trong cơ chế ký yêu cầu, client có **secret** và sinh chữ ký từ một biểu diễn xác định của request, ví dụ HTTP method, path, timestamp, nonce và digest body. Server tính hoặc xác minh chữ ký theo giao ước rồi kiểm tra thời gian, tính duy nhất của nonce và danh tính khóa.

~~~text
key_id: xác định credential dùng để xác minh
timestamp: thời điểm request được tạo
nonce: giá trị duy nhất cho request
body_digest: mã băm của body theo quy ước
signature: HMAC(secret, canonical_request)
~~~

Mẫu trên chỉ diễn giải khái niệm; **không phải chuẩn wire format có thể dùng ngay**. Việc canonicalize path, query, header, encoding, body và thuật toán phải tuân thủ đúng đặc tả từng API. HMAC có thể bảo vệ tính toàn vẹn và xác thực nguồn request trong những điều kiện thích hợp, nhưng vẫn cần HTTPS, phân quyền, bảo vệ secret và kiểm soát replay.

### 2.4. Xác thực dựa trên chứng chỉ hoặc nhiều lớp

**mTLS** yêu cầu client xuất trình chứng chỉ TLS phù hợp. Điều này xảy ra ở tầng TLS trước khi nhiều thành phần ứng dụng xử lý HTTP, vì vậy thêm một HTTP header trong ZAP **không thể thay thế chứng chỉ client**.

Một API có thể đồng thời yêu cầu mTLS, API key và kiểm tra role. Kiểm thử phải mô tả đầy đủ các lớp:

| Cơ chế | Scanner/client phải chuẩn bị | Điều không thể suy ra |
| --- | --- | --- |
| Header API key cố định | Key test, tên header và giới hạn host/path | Header có mặt không chứng minh key hợp lệ hoặc đủ quyền |
| Token có hạn dùng | Cách cấp/làm mới token, kiểm tra trạng thái login | Dùng token hết hạn không kiểm thử được nghiệp vụ |
| Request signing / HMAC | Hàm ký lại request theo canonical format, clock/nonce | Sao chép chữ ký cũ sang request khác thường không hợp lệ |
| mTLS | Client certificate/key test và cấu hình TLS/proxy được hỗ trợ | HTTP header tùy ý không thay chứng chỉ |
| Khóa + IP allowlist | Môi trường scanner có địa chỉ mạng được cấp phép | 403 từ IP sai chưa chứng minh lỗi quyền ứng dụng |
| Khóa + tenant/scope | Key thuộc principal cụ thể, dữ liệu tenant thử | Key được chấp nhận chưa chứng minh object-level authorization |

## 3. Thiết lập ranh giới an toàn trước khi thử

DAST gửi request đến **hệ thống đang chạy**, vì vậy người kiểm thử phải có quyền và giới hạn rõ ràng. Với API key, nguy cơ lớn là dùng nhầm credential production hoặc để scanner gửi bí mật tới domain khác.

### Chính sách tối thiểu

1. **Target:** scheme HTTPS, host, port, path và phương thức được phê duyệt.
2. **Danh tính:** ít nhất một API key test hợp lệ, một key khác tenant nếu cần kiểm tra phân quyền, cùng principal tương ứng.
3. **Quyền của khóa:** read-only cho discovery; cấp quyền ghi riêng chỉ khi có kế hoạch và dữ liệu tổng hợp.
4. **Vòng đời credential:** ngày hết hạn, nguồn secret store, người cấp và người có thể thu hồi.
5. **Ngân sách:** RPS, số request đồng thời, timeout, retry, tổng request và thời lượng.
6. **Tác động bị cấm:** không gửi giao dịch thật, email/SMS tới người thật, xóa tài nguyên thực hoặc gọi đối tác ngoài phạm vi.
7. **Quan sát:** log đã khử secret, mã 401/403/429, độ trễ, trạng thái server và người trực vận hành.
8. **Điều kiện dừng:** vượt phạm vi, lỗi hệ thống kéo dài, khóa bị khóa ngoài dự kiến, thay đổi dữ liệu thật hoặc hết ngân sách.

**Không lưu giá trị API key trực tiếp trong repository, YAML ví dụ, ảnh chụp màn hình, lệnh CI được in ra log hoặc báo cáo DAST.** Sử dụng secret store của hệ thống CI và giới hạn quyền truy cập artifact.

### Tách mục tiêu xác thực và mục tiêu quét lỗ hổng

Nên chia thành hai lượt logic:

- **Authentication smoke test:** request rất nhỏ đến endpoint ít tác động để xác nhận key test được chấp nhận và server trả đúng danh tính/quyền.
- **Security scan trong phiên hợp lệ:** chỉ sau khi smoke test đạt mới thực hiện khám phá, passive scan và các phép chủ động được duyệt.

Nếu smoke test thất bại, phải **dừng hoặc đánh dấu thiếu độ phủ**. Không chạy toàn bộ spider rồi diễn giải 100 phản hồi 401 là ứng dụng không có lỗ hổng.

## 4. Mô hình hóa ma trận kiểm thử API key

Một bộ kiểm thử tốt không chỉ có “key đúng” và “key sai”. Cần kiểm tra điều kiện danh tính, quyền, tài nguyên và thời điểm.

| Tình huống | Credential | Tài nguyên / thao tác | Kỳ vọng chính |
| --- | --- | --- | --- |
| Hợp lệ, đúng phạm vi | Key A hợp lệ | Đọc tài nguyên của A | Thành công theo hợp đồng API |
| Thiếu key | Không có | Endpoint bắt buộc xác thực | Bị từ chối, không lộ dữ liệu nhạy cảm |
| Key sai | Giá trị test không hợp lệ | Endpoint bảo vệ | Bị từ chối; không diễn giải như anonymous có quyền |
| Key hết hạn | Key test đã hết hạn | Endpoint bảo vệ | Bị từ chối theo chính sách |
| Key bị thu hồi | Key đã revoke | Endpoint bảo vệ | Không tiếp tục sử dụng được sau khi chính sách thu hồi có hiệu lực |
| Key thiếu scope | Key read-only | Thao tác ghi trên dữ liệu thử | Bị từ chối, không thay đổi dữ liệu |
| Sai tenant | Key A hợp lệ | Tài nguyên thuộc tenant B | Bị từ chối hoặc ẩn theo thiết kế, không lộ nội dung B |
| Key rotate | Key mới và key cũ | Endpoint đã duyệt | Hành vi theo lịch chuyển tiếp đã công bố |
| Header trùng/mâu thuẫn | Hai giá trị ở cùng/khác vị trí | Endpoint bảo vệ | Xử lý nhất quán, không nhầm principal; thử theo hợp đồng |
| Chữ ký không hợp lệ | Key ID hợp lệ, signature sai | Endpoint ký request | Từ chối, không thực hiện thao tác |
| Nonce/timestamp không hợp lệ | Request ký theo fixture | Endpoint ký request | Từ chối replay hoặc request ngoài cửa sổ thời gian |

**Lưu ý:** Không phải API nào cũng trả đúng 401 cho mọi tình huống. Thông thường, **401** mô tả thiếu hoặc thất bại xác thực và **403** mô tả quyền không đủ; một số API dùng **404** để không tiết lộ sự tồn tại của tài nguyên. Cần so sánh với hợp đồng đã phê duyệt, kiểm tra phản hồi và **tác động thực tế**, không đóng lỗi chỉ dựa vào số status.

### Mức kiểm tra cần thiết

Với mỗi dòng trong ma trận, ghi:

- **Precondition:** principal, scope, tenant, trạng thái khóa và tài nguyên thử.
- **Request:** method, route, header liên quan; body đã khử dữ liệu nhạy cảm.
- **Expected:** mã/kiểu lỗi, không lộ dữ liệu, không ghi thay đổi, audit phù hợp.
- **Observed:** response status, body đã redacted, request ID và trạng thái tài nguyên sau kiểm tra.
- **Decision:** pass/fail/inconclusive, bằng chứng và người xác minh.

Một lần nhận HTTP 403 khi dùng key sai chưa đủ để xác nhận bảo vệ đúng nếu response vẫn chứa nội dung bí mật hoặc tác vụ ghi đã xảy ra.

## 5. Ví dụ request hợp lệ và không hợp lệ

Giả sử một API staging có endpoint **GET /api/v1/profile** và yêu cầu header X-API-Key. Khóa thử được cấp từ secret store; mọi giá trị dưới đây đều **giả định**, không phải key thật.

~~~http
GET /api/v1/profile HTTP/1.1
Host: staging-api.example.test
X-API-Key: REDACTED_KEY_A
Accept: application/json
~~~

Phản hồi thành công mẫu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"principal":"service-a","tenant":"tenant-a","role":"reader"}
~~~

Thử thiếu key trên cùng endpoint:

~~~http
GET /api/v1/profile HTTP/1.1
Host: staging-api.example.test
Accept: application/json
~~~

Phản hồi ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

**Điều cần quan sát:** không chỉ status mà còn body, header cache, định danh principal và việc ứng dụng không tiết lộ cấu hình, stack trace hoặc khóa trong lỗi. Không dùng ID của người thật để thử.

### Một lệnh thử bằng client, không chứa secret trong mã nguồn

~~~bash
# DAST_TEST_API_KEY phải do secret store cấp cho môi trường chạy.
# Đây là ví dụ dùng curl trên staging có quyền kiểm thử.
# Không bật verbose/trace hoặc shell xtrace khi gửi secret.
curl --silent --show-error \
  --header "X-API-Key: $DAST_TEST_API_KEY" \
  --header "Accept: application/json" \
  "https://staging-api.example.test/api/v1/profile"
~~~

Lệnh minh họa không ghi khóa vào file. Tuy vậy, **credential đưa vào argument của tiến trình hoặc cấu hình shell vẫn có thể bị công cụ/log hệ thống ghi lại**; cần tuân thủ quy định CI runner và chỉ dùng môi trường kiểm thử bảo vệ được secret. Khi ghi lại request mẫu hoặc lưu HAR, phải xóa header nhạy cảm.

## 6. Cấu hình ZAP cho API key

**OWASP ZAP** chủ yếu tương tác với HTTP request/response. Để quét API yêu cầu key, ZAP phải biết **operation cần gọi**, gửi credential đúng chỗ và duy trì ngữ cảnh liên quan.

### 6.1. Quy trình thực hành ở mức kiến trúc

~~~mermaid
flowchart TD
    A["Xác nhận target, role và approval"] --> B["Lấy key test từ secret store"]
    B --> C["Tạo request xác thực mẫu"]
    C --> D{"Key đúng, session/role đúng?"}
    D -->|Không| E["Dừng: lỗi cấu hình xác thực"]
    D -->|Có| F["Khám phá endpoint theo OpenAPI / request mẫu"]
    F --> G["Bổ sung auth header cho request trong phạm vi"]
    G --> H["Passive scan và active scan nếu được duyệt"]
    H --> I["Giám sát 401/403/429, độ phủ và tải"]
    I --> J["Redact bằng chứng, triage và xuất báo cáo"]
~~~

Trình tự:

1. **Giới hạn context/URL** chỉ ở scheme, host, port, path được phép.
2. **Nhập OpenAPI** hoặc đưa request mẫu đã quan sát vào ZAP; xác minh server URL trong spec trỏ tới staging.
3. **Cấp credential bằng cách an toàn** (qua cơ chế secret store và cấu hình tạm không bị commit).
4. **Áp dụng header** vào đúng request được phép. Tùy phiên bản, môi trường và addon ZAP có thể dùng tính năng như **Replacer**, HTTP Sender script hoặc client/proxy được cấu hình phù hợp.
5. **Thử một endpoint ít tác động** và xem HTTP history để chắc chắn request đến đúng host, key được chấp nhận và role/tenant phù hợp.
6. **Kiểm tra phiên/độ phủ** trước khi spider hoặc active scan; nếu 401/403 hàng loạt, sửa cấu hình thay vì kết luận bảo mật.
7. **Giới hạn tốc độ, concurrency, tổng request, loại endpoint và thời lượng**; chỉ chạy active scan theo phê duyệt.
8. **Xuất kết quả có redaction**; giữ liên kết đến secret store, không giữ giá trị key.

### 6.2. Lưu ý khi dùng Header Replacer hoặc script

Tính năng thêm/sửa header rất hữu ích cho **static API key** nhưng dễ dùng sai:

- Không thêm key toàn cục cho mọi host mà proxy nhìn thấy: có thể lộ credential cho login redirect, CDN hoặc dịch vụ đối tác.
- Cần biết header đang được thêm **trước khi request được gửi** hay chỉ sửa trên bản ghi quan sát.
- Đừng ghi đè Authorization của những luồng xác thực khác.
- Nếu request dùng nhiều role, cần **tách các lượt scan hoặc context/định danh**, không đặt key admin cho mọi request.
- Nếu ZAP được cấu hình tự theo redirect, ràng buộc đích và đảm bảo credential không đi theo redirect ngoài phạm vi.
- Chức năng xác thực tùy chỉnh có thể yêu cầu script ký lại mỗi request; **header tĩnh không thay được chữ ký theo nonce/timestamp**.

Không có một mẫu cấu hình ZAP cố định cho mọi phiên bản, addon và giao ước API. Trước khi coi cấu hình đã đúng, hãy **xác minh request thực tế ở đầu ra** trong môi trường thử, cả hostname lẫn header và response.

### 6.3. Proxy ghi lưu lượng từ client hợp lệ

Nếu API sử dụng SDK riêng, một cách khám phá hữu ích là cho **client thử được phê duyệt** gửi lưu lượng qua ZAP proxy rồi xem các request/response. Điều này cho thấy:

- Endpoint và method thực tế được sử dụng.
- Các header và tham số cần cho chức năng.
- Phản hồi ứng dụng trong phiên hợp lệ.
- Những bước cần data fixture hoặc token mới.

Nhưng việc **ghi được request đã ký** không có nghĩa scanner có thể sửa request rồi phát lại: sau khi thay path/body, chữ ký cũ có thể không còn hợp lệ. Với signed API cần tích hợp lại bộ ký hoặc dùng cách kiểm thử đã được thiết kế riêng.

## 7. Kiểm thử HMAC và thông tin xác thực tùy chỉnh

Với request signing, mỗi request có thể phụ thuộc vào **method, path, canonical query, body digest, timestamp và nonce**. Cần xác nhận đặc tả canonicalization và cách server phát hiện request trùng.

### Dấu vết logic minh họa

~~~text
Client:
  1. Lấy key ID và secret từ nơi lưu an toàn
  2. Chuẩn hóa request theo giao ước của API
  3. Tạo timestamp + nonce cho request này
  4. Tính body digest nếu giao ước yêu cầu
  5. Tạo HMAC trên canonical request
  6. Gửi request qua HTTPS với headers chữ ký

Server:
  1. Tra key ID và kiểm tra trạng thái key
  2. Kiểm tra timestamp theo cửa sổ thời gian cho phép
  3. Kiểm tra nonce/replay theo chính sách
  4. Tái tạo canonical request và xác minh signature
  5. Ánh xạ principal, scope, tenant và kiểm tra authorization
  6. Chỉ sau đó xử lý hành động nghiệp vụ
~~~

Đây là **pseudocode giải thích**, không phải implementation HMAC. Một thiết kế chuẩn cần dùng thuật toán và thư viện mật mã đáng tin cậy, so sánh chữ ký theo cách tránh timing leak khi phù hợp, kiểm soát clock skew và bảo vệ secret; không tự phát minh scheme khi có thể dùng chuẩn phù hợp.

### Ma trận kiểm thử riêng cho request signing

| Biến thể an toàn trên staging | Điều cần xác minh |
| --- | --- |
| Chữ ký hợp lệ cho request read-only | Server chấp nhận đúng principal/scope |
| Body được sửa nhưng chữ ký không đổi | Server từ chối trước khi thực hiện thao tác |
| Method hoặc path thay đổi nhưng chữ ký cũ | Server từ chối nếu thành phần đó thuộc nội dung ký |
| Timestamp nằm ngoài cửa sổ | Server từ chối theo chính sách thời gian |
| Nonce được sử dụng lại theo cơ chế anti-replay | Server xử lý theo chính sách chống phát lại |
| Key ID có thật nhưng signature không đúng | Không lộ secret hoặc chi tiết kiểm tra không cần thiết |
| Key đã bị thu hồi | Không tiếp tục được xác thực |
| Signature đúng nhưng scope không đủ | Authn thành công nhưng authorization vẫn từ chối |

Với phép thử replay hoặc mutation, **chỉ dùng request ít tác động trong môi trường thử**, không phát lại giao dịch hoặc lệnh ghi dữ liệu thật. Không dùng brute force key, không thử khóa của tổ chức khác và không yêu cầu scanner tạo lưu lượng vượt phạm vi.

### Vì sao ZAP cần lớp tích hợp?

Giả sử client ký:

~~~text
SIGN_INPUT = METHOD + PATH + TIMESTAMP + NONCE + BODY_DIGEST
~~~

Khi scanner thay đổi query/body để thử đầu vào, nếu giao ước thực tế bao gồm các trường đó thì chữ ký phải được tính lại. Chỉ chép một Authorization header từ request mẫu sẽ dẫn đến **401 do sai signature**, khiến tất cả phép kiểm tra sau đó không đi đến ứng dụng.

Giải pháp kỹ thuật có thể là **HTTP Sender script được giới hạn phạm vi**, wrapper client tạo chữ ký trên request cuối cùng hoặc bộ kiểm thử tích hợp sử dụng SDK của nhà cung cấp. Phải đánh giá hành vi proxy và cách canonicalization khi query/body bị viết lại. Không ghi secret vào source/script được commit; không dùng script signer để vô tình ký request sang host khác.

## 8. mTLS: ranh giới ở tầng TLS

Nếu API yêu cầu chứng chỉ client, handshake TLS diễn ra trước khi request HTTP tới logic ứng dụng. Khi đi qua proxy như ZAP, cần phân biệt:

- **TLS từ client thử tới proxy**.
- **TLS từ proxy tới API server**.
- Chứng chỉ client nào được trình bày **trên kết nối mà server thực sự xác minh**.

Một trình duyệt hoặc SDK đã có chứng chỉ client không đảm bảo server vẫn nhìn thấy chứng chỉ đó nếu proxy kết thúc TLS và thiết lập kết nối mới. Cấu hình mTLS phụ thuộc sự hỗ trợ của client, proxy, gateway và phiên bản ZAP.

Do đó, nếu không thể tạo một luồng mTLS hợp lệ qua cấu hình hiện có:

1. Không vô hiệu hóa kiểm tra TLS hoặc mTLS chỉ để “để scanner qua”.
2. Dùng client thử có chứng chỉ hợp lệ và công cụ hỗ trợ được phê duyệt.
3. Nếu chỉ quan sát traffic ở lớp sau gateway, **ghi rõ lớp đã được kiểm thử** và phần xác thực chứng chỉ chưa được kiểm chứng.
4. Kiểm thử negative case riêng ở gateway/test environment thích hợp.
5. Không dùng chứng chỉ production trên máy quét không được kiểm soát.

**Một finding 403 khi thiếu chứng chỉ có thể chỉ chứng minh gateway từ chối request**, chưa có nghĩa các endpoint nghiệp vụ đã được DAST kiểm tra.

## 9. Phân biệt lỗi xác thực, phân quyền và cấu hình môi trường

### Tín hiệu HTTP thường gặp

| Tín hiệu | Cách diễn giải sơ bộ | Việc cần làm |
| --- | --- | --- |
| 200/201 với key test đúng | Request thành công trong ngữ cảnh hiện tại | Kiểm tra nội dung và principal/tài nguyên thực |
| 401 khi thiếu/sai key | Authentication có thể hoạt động đúng | Xác minh không có dữ liệu rò rỉ hay tác dụng phụ |
| 403 với key hợp lệ thiếu scope | Authorization có thể hoạt động đúng | Xác minh cùng resource với key được phép và không bị sửa dữ liệu |
| 404 khi truy cập ID của tenant khác | Có thể là chiến lược che thông tin tài nguyên | So sánh với policy và quyền sở hữu thực |
| 429 | Rate limit/quota, không phải lỗi xác thực đơn thuần | Giảm tốc, tôn trọng Retry-After, kiểm tra giới hạn |
| 302 tới trang login | Gateway/web middleware có thể chặn API | Kiểm tra route, content negotiation và cấu hình auth |
| 5xx | Lỗi server hoặc trung gian cần điều tra | Dừng nếu sức khỏe suy giảm; xem log đã khử secret |
| TLS handshake failure | Có thể thiếu chứng chỉ, CA hoặc cài đặt TLS | Xác minh mTLS/trust chain trước khi quét |

**Không suy từ 401 rằng có lỗ hổng**, và cũng không coi 200 là bằng chứng phân quyền đúng. Với một thao tác bị từ chối, nên kiểm tra rằng **không có thay đổi trạng thái** và không trả nội dung nhạy cảm, trong phạm vi dữ liệu thử.

### Ma trận hai key, hai tenant

Giả sử key A thuộc tenant A, key B thuộc tenant B. Cả hai có quyền đọc đơn hàng của tenant mình; chỉ key B có quyền tạo báo cáo thử.

| Test | Key | Target | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | A | GET /api/orders/A-100 | Cho phép đọc dữ liệu tổng hợp của A |
| T2 | A | GET /api/orders/B-200 | Từ chối hoặc không tiết lộ theo chính sách |
| T3 | B | GET /api/orders/B-200 | Cho phép đọc dữ liệu tổng hợp của B |
| T4 | A | POST /api/reports/test | Không cho tạo báo cáo; không phát sinh job |
| T5 | B | POST /api/reports/test | Cho phép trên fixture thử, nếu action được phê duyệt |
| T6 | Không có | GET /api/orders/A-100 | Từ chối và không tiết lộ nội dung đơn |

Đây là ví dụ về **authentication + tenant authorization**. Nếu T2 trả 200 kèm đơn của B, đó là bằng chứng mạnh về thiếu kiểm tra quyền sở hữu, dù key A hoàn toàn hợp lệ. Ngược lại, nếu T2 trả 403, vẫn cần xem body và tác dụng phụ để kết luận test đạt.

## 10. Đọc finding DAST và tránh false positive

Giả sử ZAP hoặc bộ kiểm thử tích hợp báo:

~~~text
Environment : isolated staging
Endpoint    : GET /api/v1/orders/B-200
Credential  : key A, tenant A (giá trị đã che)
Observed    : HTTP 200
Claim       : possible broken object-level authorization
Evidence   : response body + resource owner ở dữ liệu thử
Status     : needs verification
~~~

Quy trình kiểm chứng:

1. **Đúng môi trường/phiên bản?** Đối chiếu host, bản deploy, rule/tool version, thời điểm.
2. **Đúng principal?** Key A thực sự ánh xạ tenant A hay scanner đã vô tình sử dụng key B/khóa admin?
3. **Đúng tài nguyên?** ID B-200 thuộc tenant B theo fixture đáng tin cậy?
4. **Đúng request?** Header, path, method có bị proxy, redirect hoặc gateway sửa không?
5. **Đúng phản hồi?** HTTP 200 có trả dữ liệu đơn B hay chỉ là trang HTML chung hoặc lỗi đóng gói trong JSON?
6. **Quyền theo policy?** API có tính năng cross-tenant được phê duyệt hay không?
7. **Tái hiện và thu thập bằng chứng:** Thử lại hạn chế với tài nguyên giả, kiểm tra log và dữ liệu.
8. **Giao xử lý:** Nếu lỗi thật, kiểm tra authorization tại API/service/database, không chỉ đổi status code ở gateway.

### Các kết luận cần phân biệt

| Trạng thái | Tình huống |
| --- | --- |
| **True positive** | Key A xem được nội dung chỉ thuộc B, trái chính sách quyền |
| **False positive** | Scanner hiểu nhầm response HTML lỗi có status 200 là nội dung tài nguyên |
| **Needs information** | Chưa xác minh owner của tài nguyên hoặc principal thực sự |
| **Duplicate** | ZAP và kiểm thử API báo cùng đường thiếu quyền và cùng nguyên nhân |
| **Risk accepted** | Chủ sở hữu được ủy quyền ghi nhận một rủi ro đã xác minh với phạm vi, lý do và hạn rà soát |

**False positive không đồng nghĩa với rủi ro thấp.** Một điểm yếu có thật nhưng chỉ tác động tài khoản ít quyền vẫn là finding thật, dù mức ưu tiên khắc phục có thể khác với truy cập công khai.

### Những cảnh báo sai thường do cấu hình scanner

- Scanner thiếu key hoặc key hết hạn nên tất cả request trả 401.
- Nhầm key A/key B vì Header Replacer dùng chung toàn chiến dịch.
- Token bị gửi đến host login hoặc IdP ngoài phạm vi, rồi session không còn hợp lệ.
- Mã lỗi 200 chứa trang đăng nhập, không phải response nghiệp vụ.
- Signature HMAC không được tính lại sau khi scanner thay tham số.
- Request không có chứng chỉ client nên bị gateway từ chối.
- CORS/CSRF/feature flag hoặc IP allowlist khiến đường chạy khác với client hợp lệ.
- Rate limit hoặc WAF từ chối khi scanner gửi quá nhanh.

Đầu tiên hãy **sửa độ phủ và cấu hình xác thực**, sau đó mới đánh giá finding trên chức năng thực tế.

## 11. Kết hợp Semgrep, CodeQL và DAST

SAST giúp xác định **mã xác minh API key** đang đặt ở đâu và có những dấu hiệu rủi ro nào. DAST kiểm tra xem bảo vệ đó hoạt động thế nào trên bản đang triển khai.

| Chủ đề | SAST Semgrep / CodeQL | DAST ZAP / API tests |
| --- | --- | --- |
| API key hard-code | Tìm literal và pattern lưu secret trong source nếu rule có hỗ trợ | Không nhất thiết thấy secret trong source; có thể quan sát key rò trong response |
| Thiếu xác thực ở route | Xem filter, middleware, controller, policy và luồng gọi | Gửi request thiếu key tới endpoint được phê duyệt |
| Thiếu kiểm tra scope/tenant | Theo đường kiểm tra quyền, query/database và caller | Dùng key A/B trên dữ liệu thử của từng tenant |
| Bỏ qua xác minh chữ ký | Review logic HMAC, canonicalization, kiểm tra timestamp/nonce | Kiểm thử request có chữ ký không hợp lệ trong staging |
| Ghi log secret | Tìm điểm logging các header/credential | Kiểm tra log/telemetry được cấp quyền; không cố tạo rò rỉ |
| Thu hồi key | Review nơi tra trạng thái credential và cache | Kiểm tra key test đã revoke theo thời gian hiệu lực policy |
| Cấu hình gateway/mTLS | Phân tích IaC/cấu hình nếu nằm trong phạm vi | Quan sát TLS handshake và hành vi trên đường phục vụ |

Semgrep/CodeQL **không thể mặc định suy ra tất cả quyền thực tế** khi quyền nằm ở gateway hoặc hệ thống dữ liệu ngoài repository. ZAP cũng không tự đọc hết mã để biết nhánh authorization nội bộ. Hai hướng nên được liên kết bằng **commit/bản deploy, route, principal, bằng chứng và ticket nguyên nhân gốc**.

## 12. Tích hợp trong CI/CD

Một pipeline có thể chia các lớp kiểm tra:

~~~mermaid
flowchart LR
    PR["Commit / pull request"] --> SAST["Semgrep + CodeQL"]
    SAST --> BUILD["Build và triển khai staging"]
    BUILD --> READY["Health + test fixtures + secret store"]
    READY --> SMOKE["Auth smoke: valid / missing / invalid"]
    SMOKE --> GATE{"Auth profile đúng?"}
    GATE -->|Không| STOP["Scan incomplete: sửa cấu hình"]
    GATE -->|Có| TEST["API matrix theo role/scope/tenant"]
    TEST --> DAST["ZAP passive + active nếu duyệt"]
    DAST --> REPORT["Finding + coverage + secret-redacted report"]
~~~

### Phân tầng kiểm tra

| Tầng | Khi nào | Nội dung |
| --- | --- | --- |
| Static check | Pull request | Secret lint, rule kiểm tra mã xác thực/phân quyền, CodeQL/Semgrep |
| Authentication smoke | Sau deploy staging | Key đúng, thiếu và sai trên endpoint ít tác động |
| Authorization matrix | Sau smoke | Key khác scope, tenant, role và tài nguyên giả |
| DAST crawl/passive | Khi API đã có phiên và request hợp lệ | Thu thập operation, kiểm tra response/cookie/header |
| Active scan có kiểm soát | Theo lịch/phê duyệt | Chỉ trên endpoint, method, mức tải và dữ liệu đã duyệt |
| Retest | Sau sửa | Chạy lại test fail và SAST/DAST liên quan trên bản mới |

### Các điều kiện gate quan trọng

- **Không được pass** nếu scanner không thể xác thực và toàn bộ request trả 401/403 ngoài dự kiến.
- **Không được pass** nếu job bị timeout, thiếu API spec, thiếu role hoặc vượt ngân sách trước khi bao phủ target.
- **Không tự động chặn mọi finding** mà không có mức ưu tiên và quy trình xác minh/ngoại lệ.
- **Nên chặn** khi test authorization quan trọng xác minh được key không đúng scope/tenant vẫn truy cập dữ liệu, theo chính sách phát hành.
- **Phải báo riêng** trạng thái tool failure, scan incomplete, findings detected, policy violation và scan completed.
- **Luôn dọn/thu hồi** credential test ngắn hạn, fixture và artifact nhạy cảm theo chính sách.

### Mẫu policy mô tả ở mức tổ chức

~~~yaml
api_auth_test_plan:
  target: "https://staging-api.example.test"
  owner: platform-api
  approval: SEC-TEST-EXAMPLE
  credentials:
    key_a_ref: "secret-store://test/api-key-tenant-a"
    key_b_ref: "secret-store://test/api-key-tenant-b"
    missing_key_case: true
    revoked_key_fixture: true
  allowed_operations:
    - "GET /api/v1/profile"
    - "GET /api/v1/orders/{orderId}"
  excluded_operations:
    - "POST /api/v1/payments/live"
    - "DELETE /api/v1/accounts/{id}"
  constraints:
    rps: 2
    max_in_flight: 2
    max_total_requests: 300
    max_duration_minutes: 15
  controls:
    block_external_redirects: true
    redact_auth_headers: true
    stop_on_unexpected_state_change: true
  evidence:
    record_role_and_tenant: true
    record_auth_coverage: true
    never_store_secret_values: true
~~~

**Đây chỉ là một manifest minh họa**, không phải YAML chính thức được ZAP tự động áp dụng. Hệ thống điều phối phải chuyển các mục thành cấu hình thực thi và kiểm chứng rằng key không rò sang host khác. Giá trị secret-store URI trong ví dụ chỉ là tên tham chiếu giả định.

## 13. Bài tập tình huống

Một dịch vụ đơn hàng trên staging dùng X-API-Key. Có hai principal:

- **Key A:** tenant-a, scope orders:read.
- **Key B:** tenant-b, scope orders:read và reports:write trong sandbox.
- Tài nguyên giả **A-101** thuộc tenant-a và **B-202** thuộc tenant-b.

Nhóm dùng ZAP import OpenAPI nhưng quên cấp key. Scanner thấy GET /api/orders/A-101 trả 401 và báo cáo không có vấn đề bảo mật.

**Câu hỏi 1:** Có thể nói endpoint đã được kiểm thử DAST đầy đủ chưa?

**Trả lời:** Chưa. Scanner chỉ thấy lớp từ chối request không có key. Phải tạo authenticated profile với khóa test đúng, xác nhận principal và chạy lại trong phạm vi.

**Câu hỏi 2:** Cần thêm test nào để kiểm tra phân quyền theo tenant?

**Trả lời:** Thử key A đọc A-101 (kỳ vọng cho phép), key A đọc B-202 (kỳ vọng từ chối và không lộ dữ liệu), key B đọc B-202 (cho phép). Dùng dữ liệu tổng hợp và đọc body/tác động thực tế thay vì chỉ status.

**Câu hỏi 3:** Có nên dùng key B có quyền ghi cho spider trên mọi URL không?

**Trả lời:** Không. Dùng khóa đọc cho khám phá khi có thể; chỉ cấp quyền ghi tới operation/test riêng được phê duyệt. Tránh gửi key B đến host ngoài phạm vi hoặc route không cần quyền đó.

**Câu hỏi 4:** Hệ thống chuyển sang HMAC có timestamp và nonce. Vì sao chép header từ request mẫu không đủ?

**Trả lời:** Chữ ký phụ thuộc nội dung và thời điểm request theo quy ước. Khi scanner thay method/path/body hoặc gửi lại với nonce đã dùng, server có thể từ chối. Cần bộ ký lại request thử một cách hợp lệ, trong môi trường và phạm vi được phép.

**Câu hỏi 5:** ZAP thấy 403 khi thử một API yêu cầu mTLS. Có thể kết luận đó là lỗi phân quyền không?

**Trả lời:** Chưa. Có thể client/proxy chưa trình bày chứng chỉ đúng tại TLS endpoint. Phải kiểm tra handshake và từng lớp xác thực trước khi đánh giá authorization.

**Câu hỏi 6:** Test thiếu key trả 401 nhưng vẫn tạo một job nền trong database thử. Test đạt hay thất bại?

**Trả lời:** Thất bại. Việc từ chối phải xảy ra trước khi thao tác nghiệp vụ bị thực hiện. Trạng thái phản hồi đúng mà vẫn có side effect là dấu hiệu bảo vệ không đúng.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đưa key vào URL query | Lộ credential qua history, log hoặc referrer | Ưu tiên header qua HTTPS; redact khi buộc dùng hệ thống cũ |
| Thêm Authorization global trong proxy | Gửi credential sang miền khác hoặc ghi đè auth khác | Giới hạn host/path, kiểm tra redirect, tách phiên |
| Dùng key admin cho mọi scan | Che lỗi phân quyền theo scope/tenant | Dùng nhiều key tối thiểu quyền và ma trận vai trò |
| Coi 401 hàng loạt là scan thành công | Chỉ quét được lớp authentication | Smoke test, kiểm tra principal và độ phủ thực |
| Nhầm 401/403/404 là lỗi tự thân | False positive hoặc kết luận quá mức | Đối chiếu hợp đồng và hành vi thật |
| Chép signature HMAC tĩnh cho request bị thay đổi | Request bị từ chối, không vào nghiệp vụ | Ký lại theo giao ước với mỗi request hợp lệ |
| Cố thay mTLS bằng header HTTP | Không thỏa xác thực tầng TLS | Cấu hình chứng chỉ/client/proxy theo hệ thống |
| Không kiểm tra trạng thái sau request bị từ chối | Bỏ sót side effect dù trả lỗi | Kiểm tra dữ liệu thử và audit theo policy |
| Lưu raw HAR kèm key | Rò rỉ bí mật vào artifact | Redact header, lọc log và giới hạn retention |
| Active scan không giới hạn | Tăng 429, khóa key hoặc gây tải quá mức | Rate limiter, concurrency, tổng budget và stop rule |
| Chỉ so status để kết luận IDOR/BOLA | Bỏ sót nội dung/tenant mismatch | Xác minh principal, owner resource và dữ liệu trả |

## 15. Checklist thực hành

**Chuẩn bị**

- [ ] Có phê duyệt host, port, path, method, thời gian và kiểu phép thử.
- [ ] Có key test tối thiểu quyền; secret lưu ngoài repository, có thể thu hồi.
- [ ] Đã xác định cơ chế: static key, header tùy chỉnh, HMAC, mTLS hoặc kết hợp.
- [ ] Có principal, scope, tenant, tài nguyên tổng hợp và ma trận expected behavior.
- [ ] Có RPS, concurrency, tổng request, timeout và điều kiện dừng.

**Cấu hình và chạy**

- [ ] Smoke test xác thực thành công trước khi quét chức năng.
- [ ] ZAP chỉ gắn credential vào request đúng phạm vi; không leak qua redirect.
- [ ] Nếu dùng HMAC, signer tính đúng theo request sau khi biến đổi.
- [ ] Nếu dùng mTLS, đã xác minh chứng chỉ trình bày ở kết nối TLS đúng.
- [ ] Đã thử key thiếu/sai/thu hồi và key thiếu scope trên fixture an toàn.
- [ ] Đã kiểm tra status, body, dữ liệu và side effect; không chỉ status.
- [ ] Không chạy active test có khả năng ghi/xóa khi chưa phê duyệt.

**Báo cáo và kết thúc**

- [ ] Ghi tool version, deployment revision, role/tenant, route và độ phủ.
- [ ] Phân loại đúng authentication failure, authorization failure và lỗi cấu hình scanner.
- [ ] Triage finding bằng request/response và dữ liệu thử đã khử bí mật.
- [ ] Có owner, kết luận, bằng chứng và kiểm thử hồi quy cho finding thật.
- [ ] Credential test được xử lý/thu hồi theo chính sách; báo cáo không chứa secret.
- [ ] Job thiếu phiên, thiếu role hoặc lỗi công cụ không bị coi là pass bảo mật.

## Ghi nhớ

Với API dùng **API key hoặc thông tin xác thực tùy chỉnh**, điều đầu tiên cần chứng minh là **scanner đang gửi request bằng đúng credential tới đúng hệ thống và đúng principal**. Sau đó phải kiểm thử riêng **phân quyền theo scope/tenant/tài nguyên**, thử các trường hợp khóa thiếu, sai, hết hạn hoặc thu hồi và kiểm tra cả tác dụng phụ sau request bị từ chối. ZAP có thể hỗ trợ thu thập và gửi lưu lượng HTTP, nhưng signed request hoặc mTLS đòi hỏi tích hợp phù hợp; không thể thay bằng một header tĩnh bất kỳ. Kết hợp DAST với Semgrep/CodeQL, dữ liệu tổng hợp, giới hạn tải và báo cáo đã che bí mật giúp đánh giá bảo vệ API đáng tin cậy trong CI/CD.
