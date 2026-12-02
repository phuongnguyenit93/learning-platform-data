# Dữ liệu đi qua CDN và dịch vụ trung gian

## 1. Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Vẽ được đường đi của request/response từ **trình duyệt hoặc ứng dụng di động** qua DNS, CDN, reverse proxy, WAF, API gateway, load balancer, service mesh và hệ thống gốc.
2. Nhận diện **dữ liệu cá nhân** có thể xuất hiện trong IP, cookie, URL, header, body, log, edge cache, nội dung HTML, file và tín hiệu chống gian lận, kể cả khi người dùng không chủ động nhập chúng.
3. Phân biệt **trung chuyển gói tin qua mạng**, **cung cấp dữ liệu cho một bên nhận ở nước khác** và **xử lý/lưu trữ/truy cập xuyên biên giới**, mà không tự kết luận mọi tuyến mạng quốc tế đều là một “chuyển dữ liệu” theo cùng một định nghĩa pháp lý.
4. Giải thích vì sao chọn **origin ở Việt Nam hoặc một khu vực được chỉ định** không tự bảo đảm mọi edge node, log, support, backup và bên xử lý tiếp đều ở cùng khu vực.
5. Phân tích các cơ chế **TLS termination, cache key, cache-control, signed URLs, query strings, cookies, edge functions, geo-routing, failover và bot management** theo góc độ quyền riêng tư.
6. Áp dụng **Privacy by Design**, tối thiểu hóa dữ liệu, giới hạn mục đích, phân quyền, thời hạn lưu, quyền chủ thể và kiểm soát nhà cung cấp cho các điểm trung gian.
7. Xây dựng **data-flow inventory**, ma trận trách nhiệm, cách đánh giá khu vực xử lý và điều kiện chuyển dữ liệu cho từng hoạt động.
8. Kiểm thử luồng thật bằng **dữ liệu giả**, phân biệt tín hiệu từ mạng với dữ liệu ứng dụng đã gửi và kiểm tra cache/log/vendor/subprocessor khi thay đổi cấu hình.
9. Đánh giá các tình huống CDN công khai, trang cá nhân hóa, upload tài liệu, API mobile, WAF, analytics, edge AI, sự cố và chuyển vùng dự phòng.

> **Ý chính:** “Dữ liệu nằm trong database ở Việt Nam” không trả lời đầy đủ **dữ liệu đã đi qua đâu, ai có thể xử lý, giữ log hoặc truy cập và trong phạm vi mục đích nào**. CDN và dịch vụ trung gian có thể chỉ chuyển yêu cầu, cũng có thể **giải mã HTTPS, cache nội dung, gắn cookie, xử lý tại edge, lưu telemetry và gửi dữ liệu cho nhiều nhà cung cấp tiếp theo**. Cần phân tích từng đường xử lý thay vì dựa vào tên sản phẩm hoặc nhãn vùng lưu trữ.

**Phạm vi và lưu ý pháp lý:** Bài thuộc chương *Chuyển dữ liệu xuyên biên giới* trong mô-đun `SECURITY_DATA_PROTECTION_PRIVACY`, gắn với bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân, từ mục đích thu thập, giảm dữ liệu đến minh bạch, quyền chủ thể, chia sẻ, lưu giữ, xóa và PIA/DPIA. Định nghĩa “chuyển dữ liệu xuyên biên giới”, phạm vi lãnh thổ, vai trò controller/processor, yêu cầu đánh giá, hồ sơ, cơ chế bảo đảm và ngoại lệ **khác nhau theo luật, thời điểm và hoạt động**. Những mô tả về GDPR và ví dụ kỹ thuật dùng để học cách phân tích, **không phải kết luận tuân thủ cho một dịch vụ hoặc quốc gia cụ thể**.

## 2. CDN là gì và làm gì với dữ liệu?

**Content Delivery Network (CDN)** là mạng máy chủ phân tán nhằm đưa nội dung hoặc xử lý lưu lượng đến gần người dùng hơn, giảm độ trễ và tăng khả năng chịu tải. Trong nhiều kiến trúc, CDN nằm **giữa thiết bị người dùng và origin** — máy chủ nguồn của ứng dụng.

CDN có thể cung cấp:
- **Static content caching:** ảnh, CSS, JavaScript, video, font, tài liệu công khai.
- **Reverse proxy:** nhận request ở edge rồi chuyển tiếp tới origin.
- **TLS termination:** tiếp nhận, giải mã và có thể mã hóa lại kết nối HTTPS.
- **WAF/bot protection:** kiểm tra request, rate limit, chặn tấn công và đánh giá rủi ro.
- **Edge compute/functions:** chạy code, xác thực, biến đổi request/response và cá nhân hóa.
- **Routing/failover:** chọn origin, vùng hoặc đường dự phòng.
- **Compression/optimization:** thay đổi định dạng hoặc kích thước tài nguyên.
- **Observability/analytics:** tạo log, metrics, security events và thống kê request.

**Không phải mọi CDN đều bật tất cả những tính năng này**, và khả năng xem dữ liệu phụ thuộc cấu hình, giao thức, hợp đồng, sản phẩm và vị trí thực thi.

### 2.1. Ví dụ request tải ảnh công khai

Trình duyệt yêu cầu `https://static.example.test/assets/logo.webp`. Nếu CDN đã cache ảnh công khai, edge có thể trả ảnh ngay mà không gọi origin.

Dù file công khai, edge vẫn có thể nhận **IP kết nối, thời điểm, user agent, URL, cookie phù hợp và tín hiệu mạng**. Những dữ liệu này có thể liên quan tới cá nhân tùy bối cảnh và khả năng liên kết.

### 2.2. Ví dụ request hồ sơ riêng tư

Trình duyệt yêu cầu `https://app.example.test/api/learning-progress` với session cookie. Nếu CDN nhận HTTPS, request đi qua edge; tùy cách triển khai, edge có thể đọc header và body, ghi log, kiểm tra WAF hoặc cache nhầm response.

**Cùng tên “CDN” nhưng rủi ro khác nhau** giữa ảnh công khai và dữ liệu tiến độ học theo tài khoản.

## 3. Các dịch vụ trung gian khác thường xuất hiện

| Thành phần | Nhiệm vụ thường gặp | Dữ liệu có thể xử lý | Điểm cần đánh giá |
| --- | --- | --- | --- |
| **DNS resolver/authoritative DNS** | Phân giải tên miền | Tên miền truy vấn, IP hoặc thông tin mạng tùy hệ thống | Bên nhận metadata, vị trí, log, chính sách DNS |
| **CDN edge** | Cache và chuyển request | IP, URL, headers, cookie, response body khi proxy | Cache, TLS, khu vực xử lý, log |
| **Reverse proxy** | Định tuyến, cân bằng, lọc request | Header, body nếu giải mã, danh tính/tenant | Logging, auth và phạm vi data |
| **WAF/bot service** | Kiểm tra/chặn lưu lượng | Payload kiểm tra, IP, fingerprint hoặc security signals | Mục đích chống lạm dụng, profiling, retention |
| **Load balancer** | Chọn backend | IP, port, kết nối, header nếu layer 7 | TLS termination, access log |
| **API gateway** | Auth, rate limit, schema, routing | Token, request/response metadata, đôi khi body | Không log bí mật; scope theo mục đích |
| **Service mesh/sidecar** | Giao tiếp dịch vụ | Service identity, mTLS, traffic metadata | Tracing, egress, certificate/logs |
| **Cloud ingress/egress proxy** | Kiểm soát kết nối vào/ra | Destination, request metadata, dữ liệu nếu inspect | Bên nhận, log và khu vực |
| **Object-store front end** | Phục vụ/download file | Object key, metadata, URL và file | Signed URL, ACL, cache, retention |
| **Message broker/queue** | Lưu và chuyển sự kiện | Event payload, metadata, retry/DLQ | Nơi lưu, nhân bản và xử lý trễ |
| **Observability/SIEM** | Log, traces và security telemetry | IP, user ID, stack trace, payload lỗi | Dữ liệu thứ cấp và nhà cung cấp |
| **Edge function/worker** | Xử lý tại vùng biên | Bất kỳ field nào code được phép truy cập | Mục đích, code, region và outbound |
| **Third-party script/SDK** | Analytics, chat, quảng cáo | Browser/app events, identifiers, IP | Gửi trực tiếp, mục đích riêng, bên nhận |

### 3.1. “Dịch vụ trung gian” không phải một vai trò pháp lý chung

Một DNS service, CDN vendor, WAF provider hoặc dịch vụ log có thể giữ vai trò khác nhau đối với **những hoạt động riêng biệt**. Tên loại dịch vụ không tự xác định họ là processor, independent controller hoặc recipient theo một khung luật.

### 3.2. Có trung gian không có nghĩa vendor đã lưu nội dung

Một thiết bị định tuyến ở tầng mạng có thể chỉ chuyển packet mà không có ứng dụng/khả năng đọc nội dung. Ngược lại, reverse proxy giải mã TLS có thể đọc request rõ. Cần tách **đường truyền vật lý**, **khả năng truy cập** và **hoạt động xử lý thực tế**.

## 4. Sơ đồ luồng tổng thể: từ thiết bị đến origin

```mermaid
flowchart TD
    U["Người dùng web/mobile"] --> DNS["DNS và định tuyến mạng"]
    U --> EDGE["CDN edge / reverse proxy"]
    DNS -. "Thông tin định tuyến / truy vấn" .-> EDGE
    EDGE --> WAF["WAF, bot rules, edge function"]
    WAF --> GATE["API gateway / load balancer"]
    GATE --> ORIGIN["Origin / ứng dụng nghiệp vụ"]
    ORIGIN --> DB["Database / object storage"]
    EDGE --> ECACHE["Edge cache / temporary store"]
    EDGE --> ELOG["CDN access + security logs"]
    WAF --> TLOG["WAF events / bot telemetry"]
    GATE --> ALOG["Gateway/trace logs"]
    ELOG --> OBS["Monitoring / SIEM / subprocessor"]
    TLOG --> OBS
    ALOG --> OBS
    ORIGIN --> THIRD["Email / analytics / AI / vendor khác"]
    P["Mục đích, điều kiện xử lý và data flow"] -.-> EDGE
    P -.-> WAF
    P -.-> ORIGIN
    P -.-> OBS
```

**Chú ý:** DNS không nhất thiết gửi dữ liệu qua chính node CDN trong cách sơ đồ vẽ; đường nét đứt minh họa quan hệ tra cứu/định tuyến. Sơ đồ chủ ý tách **data plane** (request/response), **cache**, và **telemetry/log** vì mỗi đường có thể có **bên nhận, vùng xử lý, retention và quyền truy cập khác nhau**.

## 5. Những dữ liệu gì có thể đi qua CDN?

### 5.1. Đầu vào HTTP(S)

Một request có thể mang:

| Vị trí | Ví dụ | Nguy cơ quyền riêng tư |
| --- | --- | --- |
| **IP kết nối** | Địa chỉ từ thiết bị hoặc mạng NAT | Có thể liên hệ tới cá nhân hoặc vị trí tương đối |
| **URL path** | `/users/USER-42/progress` | Định danh trong đường dẫn |
| **Query string** | `?email=student@example.test` | Dễ lọt vào log, cache key, referrer, analytics |
| **Request headers** | User-Agent, Accept-Language, Authorization | Metadata định danh, token/bí mật |
| **Cookie** | Session cookie, preference ID | Có thể liên kết phiên và hành vi |
| **Request body** | Hồ sơ, bài làm, file upload | Dữ liệu có thể nhạy cảm, có người thứ ba |
| **TLS connection info** | SNI khi hiện hữu, phiên TLS, certificate | Metadata dịch vụ/kết nối, khả năng thấy khác nhau |
| **Signals do WAF tạo** | Rule match, bot score, fingerprint | Có thể liên hệ và đánh giá hành vi người dùng |

**Không nên khẳng định tất cả các trường trên luôn được ghi hoặc luôn được thấy rõ**. Cần xác minh theo cách termination TLS, giao thức, cấu hình và chính sách logging.

### 5.2. Đầu ra HTTP

Response có thể chứa:
- HTML hồ sơ người dùng.
- JSON tiến độ học hoặc kết quả bài kiểm tra.
- PDF, ảnh hoặc video cá nhân.
- `Set-Cookie` và token phiên.
- Header CORS, cache, auth và routing.
- Thông báo lỗi có vô tình tiết lộ PII.
- Nội dung cá nhân hóa theo ngôn ngữ, tài khoản, nhóm hoặc tenant.

Một CDN cache **response** thì rủi ro không chỉ ở việc tiếp nhận request mà còn ở **bản sao dữ liệu trả về** tại edge.

### 5.3. Dữ liệu phát sinh tại trung gian

CDN/WAF có thể tạo **thêm dữ liệu**:
- Request ID, edge location code.
- Bot/risk score, threat signature.
- Timestamps, byte count, latency.
- Client IP đã chuẩn hóa, thông tin địa lý suy luận.
- Event truy cập, lỗi, retry, blocked action.
- Thống kê hoặc phân nhóm theo cookie/thiết bị.

Đây không đơn giản là “dữ liệu hạ tầng vô hại”: nếu liên kết được với một người, chúng có thể là **dữ liệu cá nhân/dữ liệu dẫn xuất** cần quản trị.

## 6. Phân biệt chuyển qua mạng, lưu ở nước ngoài và “transfer” theo luật

Có ba tầng cần xem **độc lập**:

1. **Network transit:** Packet đi qua đường mạng, có thể qua các quốc gia, router hoặc nhà mạng trung gian.
2. **Processing/storage/access:** Tổ chức/nhà cung cấp ở một khu vực nhận, đọc, ghi, cache, phân tích hoặc được phép truy cập dữ liệu.
3. **Legal cross-border transfer:** Hoạt động đáp ứng định nghĩa/tiêu chí chuyển dữ liệu ra ngoài phạm vi theo **luật cụ thể**.

### 6.1. Không biến tuyến packet thành kết luận pháp lý tự động

Internet định tuyến động; một số packet có thể đi qua hệ thống đặt tại quốc gia khác mà người dùng không nhìn thấy. Việc đó **không tự động đủ để kết luận** có “chuyển dữ liệu quốc tế” theo mọi cơ chế pháp luật.

Ví dụ trong hệ thống GDPR, hướng dẫn của cơ quan châu Âu xem xét **những tiêu chí nhất định** về exporter thuộc phạm vi GDPR, việc một bên khác được làm cho dữ liệu sẵn có/tiếp nhận, và importer ở nước thứ ba/tổ chức quốc tế. Chỉ việc packet đi qua router ở nước khác **không thể dùng thay phân tích đó**.

### 6.2. Nhưng cũng không được coi CDN ở nước ngoài là “chỉ transit” nếu thực tế xử lý dữ liệu

Khi CDN termination TLS, log IP, giữ cache hoặc để nhân viên ngoài nước truy cập, đã xuất hiện **các hoạt động xử lý và các điểm nhận dữ liệu thực tế**. Cần đánh giá chúng theo luật áp dụng; không dùng nhãn “transit” để che chúng.

### 6.3. Một nhà cung cấp có thể vừa có data flow trong nước vừa có luồng quốc tế

Ví dụ origin ở Việt Nam nhưng:
- Người dùng đang ở nước khác và truy cập edge gần họ.
- Log bảo mật được tập trung ở một trung tâm ngoài nước.
- Nhà thầu support có quyền xem request metadata từ xa.
- Backup/DR ở vùng khác.
- Một subprocessor phân tích bot score.
- Hệ thống failover chuyển sang origin thứ hai.

**Vị trí origin chỉ là một tham số**, không phải bản đồ hoàn chỉnh.

## 7. “Chuyển dữ liệu” dưới GDPR: khung phân tích khái niệm

GDPR có quy định về **chuyển dữ liệu cá nhân sang nước thứ ba hoặc tổ chức quốc tế**, thường được xem ở Chương V khi đủ điều kiện. Để học đúng, nên tách:

- **Đối tượng xử lý:** có dữ liệu cá nhân theo ngữ cảnh và phạm vi áp dụng hay không?
- **Vai trò exporter/importer:** bên nào làm dữ liệu sẵn có cho bên khác?
- **Quan hệ và vị trí pháp lý:** có hai chủ thể tách biệt hay chỉ lưu/chuyển trong nội bộ một chủ thể?
- **Cơ chế chuyển:** nếu Chương V áp dụng, phải có cơ sở/cơ chế phù hợp.
- **Những nghĩa vụ khác:** bảo mật, minh bạch, căn cứ xử lý, hợp đồng processor, quyền của chủ thể và trách nhiệm giải trình.

### 7.1. Bộ câu hỏi sàng lọc theo hướng dẫn EU

Trong những hướng dẫn có liên quan, người ta thường phân tích liệu:
1. **Exporter** là controller/processor đối với hoạt động chịu GDPR.
2. Exporter **tiết lộ hoặc làm dữ liệu sẵn có** cho controller/processor khác.
3. **Importer** nằm ở nước thứ ba hoặc là tổ chức quốc tế theo tiêu chí liên quan.

Đây là **công cụ khởi đầu**, không phải phép xác nhận pháp lý tự động, đặc biệt khi có các hiện tượng như nhân viên làm việc từ xa, công ty cùng tập đoàn, truy cập vào hệ thống ở nhiều khu vực hoặc dịch vụ được cung cấp trực tiếp cho cá nhân.

### 7.2. Những công cụ thường gặp khi Chương V áp dụng

Các khái niệm có thể bao gồm:
- **Adequacy decision** khi áp dụng cho nước/đối tượng và phạm vi cụ thể.
- **Appropriate safeguards** như một số loại **Standard Contractual Clauses (SCCs)** hoặc **Binding Corporate Rules (BCRs)** khi điều kiện tương ứng được đáp ứng.
- **Đánh giá hoàn cảnh chuyển giao**, bao gồm pháp luật/thực tiễn nước nhận và biện pháp bổ sung khi cần theo khung áp dụng.
- **Derogations** trong trường hợp và điều kiện hạn chế theo quy định.

**Quan trọng:** Ký SCC không tự chứng minh mọi rủi ro đã được giải quyết; phải xem đúng module, bên tham gia, dữ liệu, luật nước nhận, biện pháp thực tế và các yêu cầu khác. Không mặc định SCC là công cụ áp dụng cho mọi chế độ luật ngoài EU.

### 7.3. Vị trí trong EU chưa tự trả lời câu hỏi một bên nhận ở đâu

Một dịch vụ có server ở EU nhưng nhân sự hoặc vendor khác được tiếp cận từ ngoài EU có thể phát sinh các câu hỏi riêng về disclosure, access và biện pháp bảo vệ. Cần xem **đối tượng nhận và cơ chế truy cập** theo hoạt động cụ thể, không chỉ xem địa chỉ datacenter.

## 8. Đối với Việt Nam và các khu vực khác: cần xác minh chế độ hiện hành

Dịch vụ tại Việt Nam hoặc phục vụ người dùng Việt Nam cần xem các quy định **có hiệu lực tại thời điểm xử lý** về:
- Phạm vi điều chỉnh và thuật ngữ dữ liệu cá nhân.
- Phân loại bên kiểm soát/bên xử lý hoặc các vai trò tương ứng.
- Điều kiện/thủ tục chuyển dữ liệu cá nhân qua biên giới khi áp dụng.
- Trách nhiệm thông báo, lưu giữ hồ sơ, đánh giá tác động hoặc thủ tục với cơ quan có thẩm quyền khi được yêu cầu.
- Dữ liệu nhạy cảm, trẻ em hoặc nhóm có quy định riêng.
- Các yêu cầu liên quan an ninh, lưu trữ, dữ liệu ngành và hợp đồng.
- Cơ chế quyền của cá nhân, xử lý sự cố và giới hạn bên nhận.

### 8.1. Không dùng một câu để kết luận mọi CDN đều “được” hoặc “không được” xử lý quốc tế

Luật có thể xem:
- **Bên nào** chuyển dữ liệu.
- **Chủ thể nào** nhận hoặc truy cập.
- **Loại dữ liệu** và mức nhạy cảm.
- **Hoạt động xử lý** diễn ra ở đâu.
- **Mục đích, bằng chứng và thủ tục**.
- **Ngoại lệ/điều kiện đặc thù** nếu có.

Bởi vậy không có một cấu hình `region=VN` hay `CDN=global` nào tự chứng minh toàn bộ nghĩa vụ. **Không suy luật hiện hành chỉ từ kiến thức cũ, tên nghị định hoặc câu trả lời của vendor**; phải xác minh văn bản có hiệu lực và phạm vi áp dụng trước khi ký kết/triển khai.

### 8.2. Nhiều luật có thể cùng liên quan

Một ứng dụng có người dùng, tổ chức thuê xử lý và nhà cung cấp ở nhiều nước có thể chịu **nhiều chế độ pháp lý đồng thời**. Không nhất thiết “chọn luật nơi đặt origin” rồi bỏ qua tất cả nơi khác.

## 9. Bảng đối chiếu ba loại luồng

| Tình huống | Dữ liệu/cách đi | Câu hỏi pháp lý-kỹ thuật |
| --- | --- | --- |
| Packet đi qua router quốc tế | Transit ở mạng trung gian, không nhất thiết có bên nhận ứng dụng mới | Có phát sinh transfer theo định nghĩa đang áp dụng hay chỉ là định tuyến? |
| CDN ở nước khác termination TLS | Nhận request rõ, có thể tạo log/cache | Vai trò, nơi xử lý, điều kiện chuyển, dữ liệu trong log, subprocessor? |
| Dữ liệu ở CDN trong nước, log tập trung quốc tế | Hai đường xử lý khác vùng | Luồng log là xử lý/chuyển giao riêng nào? |
| CDN trong nước, nhân viên support ở nước khác xem log | Remote access vào dữ liệu/metadata | Ai nhận, có quyền gì, hợp đồng và đánh giá chuyển dữ liệu? |
| Static asset công khai qua CDN toàn cầu | Nội dung public nhưng request metadata liên quan người | Có IP/cookie/analytics/bot telemetry và giữ ở đâu? |
| API dữ liệu tài khoản qua reverse proxy ngoài nước | Cookie, token, header, payload cá nhân | Có thể giảm trường, giữ origin trong vùng, giới hạn proxy features? |
| Failover sang vùng quốc tế | Dữ liệu/traffic được định tuyến khi sự cố | Có đánh giá trước và cơ chế chặn khi không đủ điều kiện? |
| Ứng dụng mobile gọi API qua VPN/proxy | Điểm trung gian có thể thấy metadata hoặc nội dung tùy TLS | Bên quản lý proxy, mục đích, logs và quyền? |

### 9.1. Vì sao “chưa lưu gì” không tự là kết luận không xử lý?

Một dịch vụ có thể **nhận, đọc, phân tích request hoặc truyền onward** mà không ghi vào database lâu dài. Trong một số khung pháp lý, “xử lý” rộng hơn việc lưu trữ. Nhưng việc này cũng **không tự là một legal cross-border transfer**; vẫn cần phân tích điều kiện cụ thể.

## 10. TLS termination: ai có thể thấy nội dung?

### 10.1. Mô hình cơ bản

```mermaid
flowchart LR
    A["Browser / mobile"] -->|"HTTPS #1"| B["CDN edge / TLS termination"]
    B -->|"HTTPS #2 hoặc mTLS"| C["Origin / backend"]
    B -. "Có thể xử lý request ở dạng rõ" .-> D["WAF / routing / edge code"]
    D -.-> E["Logging / telemetry"]
```

Trong mô hình CDN termination TLS, hai phiên TLS có thể được bảo vệ riêng. Nội dung **có thể ở dạng rõ trong một thời điểm xử lý tại edge**, tùy tính năng/cấu hình.

### 10.2. HTTPS không có nghĩa “chỉ origin mới đọc được”

Browser hiển thị biểu tượng kết nối an toàn chứng minh một số thuộc tính của kênh, không chứng minh không có reverse proxy/CDN termination. Cần xem **điểm kết thúc TLS, quyền vendor, nơi xử lý và logging**.

### 10.3. End-to-end encryption là một thuộc tính riêng

Nếu ứng dụng **mã hóa payload trước khi gửi** bằng cách mà CDN không có khóa giải, edge có thể chỉ nhìn thấy ciphertext cho phần nội dung đó. Tuy nhiên:
- IP, URL/host, thời gian, độ dài, một số header và traffic metadata vẫn có thể lộ.
- Một số chức năng WAF/caching/optimization có thể không hoạt động trên ciphertext.
- Quản lý khóa và endpoint giải mã cần được đánh giá.
- Mã hóa không tự xóa nghĩa vụ về dữ liệu cá nhân hoặc chuyển giao.

### 10.4. Kết nối tới origin phải được bảo vệ

Nếu browser→CDN dùng HTTPS nhưng CDN→origin dùng giao thức không được bảo vệ phù hợp, dữ liệu có thể lộ trên chặng sau. Cần xác minh **chính sách TLS tới origin, xác thực chứng thư, mTLS khi phù hợp, và cấu hình lỗi**.

### 10.5. Ai quản lý khóa và chứng thư?

Một CDN có chứng thư phục vụ domain của doanh nghiệp không tự chứng minh mọi bí mật, private key hoặc quyền truy cập là an toàn. Cần kiểm tra:
- Cách phát hành/luân chuyển chứng thư.
- Quyền thay đổi domain/TLS config.
- Key management và HSM/cơ chế được hỗ trợ.
- Nhật ký và thao tác của admin vendor.
- Quy trình thu hồi khi rời CDN.

## 11. Cache: rủi ro lộ dữ liệu cá nhân qua bản sao ở edge

CDN lưu bản sao để tăng tốc, nhưng **caching sai** có thể tiết lộ dữ liệu giữa người dùng hoặc tenant.

### 11.1. Ví dụ lỗi rất nghiêm trọng

- Người A gọi `GET /api/my-progress` với cookie xác thực.
- Origin trả JSON tiến độ của A.
- CDN cache response theo **chỉ URL**, bỏ qua danh tính.
- Người B gọi cùng đường dẫn.
- Edge trả **bản cache của A** cho B.

Đây không chỉ là vấn đề performance mà có thể gây **tiết lộ dữ liệu cá nhân**.

### 11.2. Cache key là một chính sách dữ liệu

Một cache key có thể dựa vào:
- Host/path/query.
- Header nhất định.
- Cookie/authorization context.
- Phân vùng tenant hoặc vùng địa lý.
- Vary rules của response.
- Cấu hình caching từng route.

Nếu **bỏ yếu tố phân biệt người dùng cần thiết**, có thể lộ chéo. Nếu **đưa token/cookie đầy đủ vào cache key/log**, có thể tạo dữ liệu nhạy cảm thứ cấp. Cần thiết kế theo chức năng và khả năng sản phẩm.

### 11.3. Header không tự bảo đảm toàn bộ hệ thống

`Cache-Control: private, no-store` ở nội dung cá nhân hóa là tín hiệu quan trọng, nhưng phải **kiểm thử cấu hình CDN và các proxy**. Một cấu hình “cache everything” hoặc rule override có thể tạo kết quả khác dự định.

### 11.4. Phân loại loại nội dung

| Loại nội dung | Khuyến nghị thiết kế tham khảo |
| --- | --- |
| CSS/JS/ảnh công khai không chứa định danh | Có thể cache khi đã kiểm tra nguồn và metadata |
| Trang marketing công khai | Cache có kiểm soát; không đưa session personalization không cần |
| Trang khóa học cá nhân hóa | Cân nhắc không cache shared hoặc thiết kế scope chặt |
| API hồ sơ/tiến độ/điểm | Thường tránh shared edge cache; dùng no-store và test |
| HTML chứa CSRF token hoặc bí mật phiên | Không được dùng cache công khai chia sẻ |
| PDF học viên/biên lai | Authorization và thời hạn; không cache public |
| Avatar/ảnh riêng tư | Không suy từ đuôi file là công khai; có owner/scope |
| Nội dung có dữ liệu trẻ em/nhạy cảm | Áp dụng biện pháp nghiêm ngặt, cân nhắc chặn cache |

**Quy tắc thực tế:** Chỉ cache công khai những nội dung được xác định **công khai cho mọi người** và đã kiểm chứng không bị trộn dữ liệu cá nhân theo ngữ cảnh.

## 12. TTL, purge và vòng đời bản sao CDN

### 12.1. TTL không phải thời hạn lưu duy nhất

`Time to Live (TTL)` của edge cache điều khiển thời gian bản cache có thể được phục vụ theo quy tắc, nhưng:
- Có thể có **stale-while-revalidate** hoặc stale-if-error.
- Có bản cache tại nhiều edge/region.
- Có tiered cache hoặc origin shield.
- Có cache ở browser hoặc service worker ngoài CDN.
- Có file download ở người dùng và vendor khác.
- Có logs/observability giữ dài hơn TTL.

Không thể lấy “cache TTL = 300 giây” làm tuyên bố rằng **mọi dữ liệu cá nhân sẽ bị xóa sau 300 giây**.

### 12.2. Purge không đồng nghĩa xóa mọi loại dữ liệu

CDN có thể hỗ trợ purge theo URL, tag, prefix hoặc key, nhưng lệnh purge:
- Cần được gửi đúng tất cả object/variant.
- Có thể có độ trễ phân phối.
- Không tự xóa request logs.
- Không nhất thiết xóa backup, support export hoặc bản người dùng đã tải.
- Có thể không thu hồi được nội dung ở browser cache ngoài quyền kiểm soát trực tiếp.

### 12.3. Phân biệt năm trạng thái

1. Yêu cầu purge đã tạo.
2. Vendor nhận yêu cầu.
3. Purge được thực thi trên phạm vi dự kiến.
4. Đã **kiểm tra không còn phục vụ object sai** từ edge.
5. Những lớp bản sao khác được đánh giá/xử lý theo retention và quyền.

Đừng đánh dấu “đã xóa hoàn toàn” chỉ vì API purge trả mã thành công.

### 12.4. Cache invalidation khi quyền thay đổi

Một tài nguyên trước đây được phép truy cập nay bị hạn chế/xóa:
- Ngừng cấp URL/token mới.
- Cập nhật origin permissions.
- Purge các bản cache phù hợp.
- Kiểm tra old signed URLs và CDN token còn hiệu lực.
- Đối chiếu browser/proxy cache khi liên quan.
- Xử lý backup/log/vendor theo chính sách.

**Không dùng purge làm thay thế authorization** ở các request kế tiếp.

## 13. URL và query string là nơi dễ lộ dữ liệu

### 13.1. Ví dụ không nên dùng

```http
GET /download?email=student@example.test&diagnosis=private-note
Host: app.example.test
```

URL có thể xuất hiện ở:
- Browser history.
- CDN/WAF/reverse proxy logs.
- Origin access logs.
- Analytics và monitoring.
- Referer trong những tình huống trình duyệt/chính sách cho phép.
- Screenshot, chat hoặc email khi chia sẻ link.

**HTTPS mã hóa trên đường truyền không có nghĩa URL không được nhìn thấy bởi các endpoint và log có quyền.**

### 13.2. Đừng biến signed URL thành URL công khai vô hạn

Signed URL có thể cấp quyền tải một file trong thời hạn/phạm vi nhất định. Nhưng:
- URL là **bearer capability** nếu ai có link đều dùng được trong phạm vi token.
- Nếu lộ trong log hoặc referrer, người khác có thể tải trong thời hạn.
- Link có thể bị chia sẻ ngoài phạm vi người nhận.
- Expiry không tự xóa file đã tải.
- Phải đánh giá cache và ký/ủy quyền theo tài nguyên.

**Không ghi full signed URL hoặc secret signature vào log mặc định** nếu không cần.

### 13.3. Giải pháp giảm rủi ro

- Không đặt dữ liệu nhạy cảm trong path/query.
- Sử dụng request body phù hợp với API, nhưng vẫn kiểm soát log/body và bên nhận.
- Với download riêng tư, dùng quyền server-side, token ngắn hạn theo phạm vi và cache policy phù hợp.
- Giới hạn referrer policy khi áp dụng.
- Làm sạch query params trước analytics/observability.
- Chỉ log route template hoặc query field name thay giá trị, nếu đủ mục đích.

## 14. Cookies, headers và client metadata tại edge

### 14.1. Cookie có thể tiết lộ nhiều hơn kỳ vọng

Khi người dùng gọi domain đặt phía sau CDN, cookie phù hợp có thể được gửi tới edge. Nếu CDN cần cookie để route hoặc auth, cần biết **những cookie nào cần thiết, có được log không và có forward tới origin không**.

### 14.2. Một số header rủi ro cao

| Header/metadata | Rủi ro | Kiểm soát |
| --- | --- | --- |
| `Authorization` | Credential hoặc bearer token | Không log/không expose ngoài mục đích; bảo vệ đường truyền |
| `Cookie` | Session, ID theo dõi | Chỉ forward cần thiết, không log raw values |
| `X-Forwarded-For` / client IP | IP gốc, chuỗi proxy | Trust proxy chain; giảm log khi phù hợp |
| `Referer` | Có thể chứa URL nhạy cảm | Hạn chế chia sẻ, làm sạch URL |
| `User-Agent` | Device/browser metadata | Chỉ giữ cho vận hành cần thiết |
| `Accept-Language` | Ngôn ngữ ưu tiên | Không tự dùng profiling quá mục đích |
| Custom identity headers | Tenant ID, subject ID, role | Không tin header tự khai, tránh chuyển cho bên không cần |

### 14.3. Trusted proxy chain

Origin có thể thấy `X-Forwarded-For` hoặc các header tương đương để biết IP client khi qua proxy. Nhưng **client có thể tự gửi header giả** nếu không có trust boundary. Backend chỉ nên tin thông tin client-IP/identity do **proxy đáng tin xác thực và chuẩn hóa**.

### 14.4. CORS không phải authorization

CORS là cơ chế trình duyệt áp dụng cho truy cập tài nguyên giữa các origin; nó **không phải bằng chứng API được bảo vệ khỏi mọi người gọi**. CDN phải được kết hợp với authn/authz thực sự.

## 15. WAF, bot management và profiling tại biên

WAF và bot protection có thể tạo thêm:
- Rule match của request.
- Điểm rủi ro, fingerprint, device/browser attributes.
- IP reputation hoặc geo signal.
- Tần suất truy cập, mẫu hành vi.
- Captcha/challenge events.
- Security telemetry được chia sẻ giữa các hệ thống/vendor theo điều kiện dịch vụ.

### 15.1. Mục đích bảo mật cần được giới hạn

Một tổ chức có thể cần các tín hiệu chống lạm dụng, nhưng **không tự suy mọi hình thức fingerprinting, liên kết hành vi hoặc dùng lại dữ liệu cho quảng cáo** đều được phép chỉ vì tính năng có chữ “security”.

Cần xác định:
- Chính xác loại tín hiệu nào được tạo.
- Ai có thể liên kết về cá nhân.
- Mục đích chống tấn công cụ thể.
- Có lưu hoặc chia sẻ cho subprocessor nào.
- Thời hạn và khả năng giảm/ẩn danh thực sự.
- Hậu quả đối với người dùng bị gắn nhầm bot.
- Cách khiếu nại/khôi phục truy cập hợp lý.

### 15.2. Challenge có thể dùng nhà cung cấp khác

Một WAF bật challenge/CAPTCHA có thể tải script/tài nguyên từ một bên thứ ba, phát sinh **thêm request và bên nhận**. Kiểm thử network cả đường bình thường và **đường bị challenge**.

### 15.3. Dữ liệu bảo mật có thể chứa dữ liệu nhạy cảm

Nếu WAF log nguyên request body của form sức khỏe hoặc file upload, pipeline security đã trở thành **nơi nhận dữ liệu nhạy cảm** ngoài hệ thống nghiệp vụ. Giảm dữ liệu tại nguồn và policy redaction phù hợp là quan trọng.

## 16. Edge functions và xử lý dữ liệu tại vùng biên

### 16.1. Edge compute không còn là “chỉ phân phát ảnh”

Edge function có thể:
- Đọc cookie/JWT.
- Phân nhánh theo tenant, quốc gia hoặc feature.
- Chỉnh/ghi response HTML.
- Gọi API ngoài.
- Thực hiện auth/authorization.
- Tạo và lưu event.
- Truy cập key-value store, object storage hoặc database phân tán.
- Chạy mã phân tích hoặc AI inference.

Điều này làm phát sinh câu hỏi **code thực thi ở đâu**, dữ liệu nào đi vào runtime, log và network egress đến đâu.

### 16.2. Cẩn trọng với geolocation và personalization

Nếu edge phân loại vị trí từ IP để chọn ngôn ngữ, có thể chỉ cần một giá trị coarse. Không mặc định lưu **tọa độ chính xác, lịch sử truy cập và ID bền vững** để thực hiện chọn ngôn ngữ.

### 16.3. Quyền service token của edge

Edge code có thể có token gọi origin hoặc vendor. Nếu token cho phép đọc toàn bộ data lake, một lỗi tại edge có thể mở đường vượt giới hạn ứng dụng. Cần:
- Token scope theo chức năng, môi trường và khu vực.
- Không hardcode secret vào JS client.
- Không log token hoặc header auth.
- Rotation, TTL và quy trình thu hồi.
- Giới hạn outbound destinations.
- Tách quyền quản lý CDN rule khỏi quyền dữ liệu gốc.

### 16.4. Edge AI/RAG

Nếu edge gọi AI API với nội dung hồ sơ học viên, đã thêm **một bên xử lý/luồng dữ liệu** có thể ở vùng khác. Prompt, output, logs, model reuse và dữ liệu dẫn xuất cần được đánh giá, không chỉ tốc độ inference.

## 17. DNS, anycast và geolocation: vì sao sơ đồ quốc gia không đơn giản?

### 17.1. DNS trả lời tên miền, không tự mô tả toàn bộ đường dữ liệu

DNS resolver có thể nhận tên miền truy vấn và metadata kết nối. Authoritative DNS có thể thấy các truy vấn từ recursive resolver và một số tín hiệu theo cấu hình; **không mặc định thấy chính xác IP người dùng cuối trong mọi trường hợp**.

### 17.2. Anycast có thể đưa IP dịch vụ tới nhiều điểm

Với anycast, cùng một địa chỉ IP dịch vụ có thể được quảng bá từ nhiều địa điểm và mạng sẽ chọn đường theo điều kiện routing. Vì vậy:
- Một IP cố định **không chứng minh** request luôn tới một quốc gia.
- Vị trí địa lý IP không nhất thiết là vị trí xử lý thật.
- Edge được chọn có thể thay đổi khi mạng hoặc cấu hình khác.
- Origin vẫn có thể ở một vùng khác edge.

### 17.3. Không suy vị trí luật chỉ từ traceroute

Traceroute và phép đo mạng giúp hiểu một số chặng, nhưng:
- Nút mạng có thể không trả lời.
- IP geolocation có thể sai.
- Đường đi có thể bất đối xứng.
- TLS content handling không hiện trong traceroute.
- Routing thay đổi theo thời gian.
- Một dịch vụ có thể xử lý log/backup ở nơi không nằm trên đường đo.

**Đo mạng là một bằng chứng kỹ thuật giới hạn**, không thay bản đồ xử lý theo bên nhận, hợp đồng và cấu hình.

## 18. Regional edge, origin và data residency

### 18.1. Ba khái niệm

- **Origin region:** nơi backend/db hoặc object storage chính chạy.
- **Edge serving region:** nơi CDN trực tiếp nhận/phục vụ request.
- **Data processing footprint:** mọi nơi dữ liệu được nhận, xử lý, log, lưu, backup hoặc có quyền truy cập.

### 18.2. Lựa chọn regional service cần được kiểm chứng

Một dịch vụ có thể quảng bá hỗ trợ regional CDN, nhưng cần xem:
- Loại request nào thực sự bị giới hạn vùng?
- Có bao gồm **WAF, bot, edge functions** không?
- Có bao gồm **logs, analytics, support access và subprocessors**?
- Dữ liệu được xử lý khác đi khi region không khả dụng?
- Lúc lỗi có fail-open ra global edge hay fail-closed?
- Có hạn chế theo hợp đồng/config được áp dụng trên mọi tài khoản/env?
- Có bằng chứng traffic và region trong test thực tế không?

### 18.3. Nhiều vấn đề privacy không biến mất khi xử lý trong nước

Một CDN hoạt động hoàn toàn trong cùng quốc gia vẫn có thể:
- Cache nhầm dữ liệu người A cho B.
- Ghi nguyên token/PII.
- Cho nhân viên support xem dữ liệu sai mục đích.
- Giữ logs quá hạn.
- Gửi dữ liệu cho vendor marketing không phù hợp.

**Data residency là một chiều của privacy, không phải privacy hoàn chỉnh.**

## 19. Bản đồ dữ liệu theo hoạt động, không chỉ theo hạ tầng

Một data map hữu ích cho CDN nên có **các dòng xử lý tách biệt**:

| Hoạt động | Dữ liệu vào | Bên xử lý/bên nhận | Vị trí/cách truy cập | Bằng chứng cần |
| --- | --- | --- | --- | --- |
| Phục vụ ảnh công khai | Asset và request metadata | CDN edge | Edge phục vụ + log | Config cache/region, request sample |
| Proxy API đăng nhập | IP, cookie, auth metadata | CDN/reverse proxy và origin | TLS termination/route | TLS config, header logging policy |
| WAF bot screening | IP, pattern, security signals | WAF provider, subprocessors | Edge + telemetry | Purpose/retention/roles |
| Cache response | HTTP response/headers | Edge cache, tiered cache | Vùng cache có thể nhiều lớp | Cache key/rules, purge test |
| Edge personalization | Cookie, locale, account context | Edge runtime/API | Execution region và egress | Code, secret, outbound mapping |
| Access logging | Request metadata, lỗi | CDN logs/observability | Log storage và support | Schema, access, retention |
| Failover | Request và có thể dữ liệu phục hồi | Secondary origin/vendor | Vùng dự phòng | DR plan và legal assessment |
| Support investigation | Log, snapshot, configuration | Nhân viên vendor | Remote access location | JIT, ticket, audit, contract |

### 19.1. Nên có data lineage

```mermaid
flowchart LR
    A["Browser / mobile"] --> B["CDN / WAF"]
    B --> C["Origin API"]
    C --> D["Database"]
    B --> E["Cache"]
    B --> F["Edge / WAF logs"]
    F --> G["SIEM / analytics"]
    G --> H["Vendor support / subprocessor"]
    C --> I["Queue / external processor"]
    P["Data lineage + purpose + region"] -.-> B
    P -.-> E
    P -.-> G
    P -.-> I
```

### 19.2. Một URL tạo nhiều bản sao khác nhau

Trường hợp `/api/profile` có thể tạo:
- Request được edge nhận.
- Event WAF.
- Reverse proxy/access log.
- Response tại edge.
- Application trace.
- API analytics.
- Error dump.
- Browser/service worker cache.
- Biên bản ticket nếu có sự cố.

Không được ghi “dữ liệu chỉ ở database nguồn” khi những lớp này còn hoạt động.

## 20. Thiết kế theo nguyên tắc Privacy by Design ở lớp trung gian

Tại thời điểm thiết kế CDN hoặc reverse proxy, hãy bắt đầu bằng câu hỏi **“điểm trung gian này thật sự cần nhìn thấy và giữ lại những gì?”** thay vì mặc định bật toàn bộ khả năng sẵn có.

### 20.1. Các lớp giảm dữ liệu

1. **Không truyền nếu không cần:** Với ảnh tĩnh công khai, tránh gắn cookie tài khoản hoặc thông tin học viên vào request nếu kiến trúc cho phép.
2. **Giảm đầu vào:** Tránh đưa email, số giấy tờ, nội dung sức khỏe, token vào URL.
3. **Giảm khả năng đọc:** Cân nhắc passthrough/mã hóa ứng dụng hoặc tách luồng nhạy cảm khỏi edge processing khi chức năng cho phép.
4. **Giảm dữ liệu tại edge:** Không log body, cookie/Authorization hoặc query values ngoài nhu cầu.
5. **Giảm lưu trữ:** Chỉ cache những nội dung được phép, giới hạn TTL và kiểm soát purge.
6. **Giảm bên nhận:** Tắt feature/SDK/vendor phụ trợ chưa cần, giới hạn egress và subprocessor.
7. **Giảm liên kết:** Không dùng ID ổn định hoặc fingerprint chéo mục đích nếu không cần/không đủ điều kiện.
8. **Giảm thời gian:** Retention riêng cho cache, access logs, bot events, WAF samples, backup và ticket.
9. **Giảm phạm vi truy cập:** PAM/JIT, RBAC, tenant isolation cho admin/support.
10. **Đặt kiểm chứng:** Kiểm thử request/response và cấu hình thực tế trước phát hành.

### 20.2. Bốn câu hỏi cần đưa vào thiết kế

- **Nội dung nào cần tốc độ CDN, và nội dung nào có thể để origin xử lý?**
- **Có thể tách domain/route công khai khỏi domain/route dữ liệu tài khoản không?**
- **Một security feature cần thông tin nào để bảo vệ, và nó đang thu nhiều hơn thế nào?**
- **Tại sao dữ liệu/log phải đi tới vùng hoặc vendor này thay vì một phương án ít xâm lấn hơn?**

### 20.3. Privacy by Default không có nghĩa tắt an ninh mạng

Không nên loại bỏ WAF, rate limiting hoặc TLS chỉ vì chúng có xử lý dữ liệu. Thay vào đó hãy **chọn tín hiệu đủ cho mục đích bảo vệ**, thời hạn, chính sách truy cập và cơ chế quản lý bên nhận phù hợp.

## 21. Lựa chọn kiến trúc tách tài nguyên công khai và dữ liệu cá nhân

Một cách giảm bề mặt rủi ro là **tách luồng theo loại dữ liệu**.

### 21.1. Kiến trúc minh họa

```mermaid
flowchart TD
    U["Web/mobile"] --> R{"Loại tài nguyên?"}
    R -- "Asset công khai" --> STATIC["static.example.test"]
    R -- "API/HTML riêng tư" --> PRIVATE["api.example.test"]
    STATIC --> C1["CDN cache được kiểm soát"]
    C1 --> O1["Object origin công khai"]
    PRIVATE --> P1["Reverse proxy/WAF theo scope"]
    P1 --> O2["App origin: auth + policy"]
    O2 --> DB["Dữ liệu cá nhân"]
    C1 --> L1["CDN metadata logging tối thiểu"]
    P1 --> L2["Private API telemetry tối thiểu"]
    C["Data categories + approved regions"] -.-> C1
    C -.-> P1
```

**Một domain riêng không bảo đảm không có dữ liệu cá nhân**: các request tĩnh vẫn có IP, UA và có thể mang cookie nếu cấu hình domain/path không tốt. Tách domain chỉ giúp giảm **khả năng mang credential và nhầm cache** khi thực hiện đúng.

### 21.2. Những quyết định nên ghi rõ

| Quyết định | Điều kiện kiểm tra |
| --- | --- |
| `static.example.test` không cần session cookie | Cookie scope được xem, kiểm thử request thực |
| Asset công khai mới được shared cache | Có inventory/tiêu chí xuất bản rõ |
| API riêng tư không cache public | Rule CDN và headers được test qua nhiều edge |
| WAF log không chứa body form nhạy cảm | Feature config và test log |
| Không bật edge AI trên luồng riêng tư mặc định | Allowlist workload và mục đích |
| CDN không định tuyến tới region chưa đánh giá | Routing rules, failover test |
| Đường telemetry có retention riêng | Contract, log config, evidence |

## 22. Quy tắc cache cho trang cá nhân hóa

### 22.1. Mặc định thận trọng với response cá nhân

Với HTML/JSON có hồ sơ, điểm số, trạng thái hỗ trợ hoặc data nhạy cảm, có thể dùng chính sách phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization, Cookie
```

**Giới hạn:** Đây là **ví dụ header**, không phải bảo đảm an toàn cho mọi CDN. `Vary` có thể không được edge/CDN tôn trọng như mong đợi nếu rule override hoặc cấu hình cache key khác. Header `no-store` thể hiện yêu cầu không lưu trong cache phù hợp, nhưng cần **kiểm tra thực tế**, kể cả browser, CDN và các reverse proxies.

### 22.2. Không dùng `Vary: Cookie` như thay thế kiểm soát quyền

Dùng full cookie làm cache key có thể tạo nhiều bản sao và metadata nhạy cảm, nhưng nếu cache key thiếu trường khác hoặc cookie bị dùng sai, vẫn có nguy cơ lộ. Với API nhạy cảm, **không shared cache** thường đơn giản hơn khi chưa có cơ sở thiết kế an toàn cụ thể.

### 22.3. Cẩn trọng với lỗi cấu hình

- Một rule `cache everything` áp dụng nhầm cho `/api/*`.
- CDN ignore `Cache-Control` từ origin.
- Response `Set-Cookie` bị cache/cấp cho người khác.
- Cùng URL trả dữ liệu theo header `Authorization` nhưng cache key không phân biệt.
- Bypass cache khi chưa auth, nhưng có đường khác phục vụ từ cache trước khi auth.
- Page 302/redirect hoặc trang lỗi chứa định danh được cache.
- Tiered cache tồn tại ngoài vùng dự kiến.

### 22.4. Test cross-user là bắt buộc cho nội dung cá nhân

Dùng **hai tài khoản giả A/B và hai tenant giả**, đọc cùng route, đổi trạng thái cache hit/miss, đăng xuất và lặp lại. Mọi response phải được lọc đúng **người, tenant, quan hệ, mục đích**, dù edge hit hay origin fetch.

## 23. Ví dụ JavaScript: API trả đúng trường và không cho shared cache

Đoạn mã minh họa cho Express-style server:

```javascript
function sendLearnerProgress(req, res, progressStore) {
  const actor = req.trustedIdentity; // từ middleware xác thực đáng tin
  const resource = req.trustedResource; // đối tượng đã kiểm tra scope

  // Không dùng user_id, role hoặc tenant từ query làm bằng chứng thẩm quyền.
  if (!actor?.authenticated || !resource?.subjectRef) {
    return res.status(401).json({ error: "UNAUTHORIZED" });
  }

  if (!actor.allowedSubjectRefs?.includes(resource.subjectRef) ||
      actor.tenantRef !== resource.tenantRef) {
    return res.status(403).json({ error: "OUT_OF_SCOPE" });
  }

  res.setHeader("Cache-Control", "private, no-store");
  res.setHeader("Pragma", "no-cache"); // hỗ trợ client cũ, không thay no-store
  res.setHeader("Vary", "Authorization, Cookie");

  const record = progressStore.readScoped({
    tenantRef: resource.tenantRef,
    subjectRef: resource.subjectRef
  });

  if (!record) return res.status(404).json({ error: "NOT_FOUND" });

  // DTO chỉ gồm các trường nhiệm vụ cần.
  return res.json({
    course_ref: record.courseRef,
    completed_lessons: record.completedLessons,
    updated_at: record.updatedAt
  });
}
```

### 23.1. Những gì mã không tự giải quyết

- Middleware phải kiểm tra **điều kiện xử lý/privacy restrictions** khi áp dụng.
- Cần role/relation/purpose checks thực sự, không lấy từ client.
- `allowedSubjectRefs` ở bộ nhớ có thể stale; kiểm soát cache và thời điểm sử dụng.
- `progressStore` phải bảo vệ dữ liệu và chống SQL injection/IDOR.
- Response không chứa email không nghĩa IP/log đã ẩn danh.
- Phải kiểm tra CDN có **tôn trọng no-store** và không có rule override.
- Cần giới hạn đo lưu lượng, rate limit, audit và đường export khác.
- Code không phải khuyến nghị triển khai trực tiếp không qua thử nghiệm bảo mật.

### 23.2. Đừng tạo log debug nguyên response

Nếu `res.json` có dữ liệu cá nhân, một middleware ghi raw response body cho observability có thể tạo **bản sao ở vùng log khác** dù CDN không cache.

## 24. Quy tắc allowlist đường đi và vùng xử lý

Một bản mô tả chính sách vận hành có thể dùng để trao đổi giữa product, privacy, security, networking và data engineering.

```yaml
data_route_id: LEARNER_ACCOUNT_PRIVATE_API
version: 3
owner: learning_platform_team
purpose_ref: ACCOUNT_AND_PROGRESS_DELIVERY
data_classification: personal_data
client_route: "/api/private/*"
origin_ref: learning_api_origin
controls:
  require_https: true
  origin_tls_validation: required
  public_edge_cache: disabled
  edge_request_body_logging: disabled
  edge_response_body_logging: disabled
  raw_cookie_logging: disabled
  authorization_header_logging: disabled
  request_query_value_logging: disabled
  waf_enabled: true
  sensitive_form_sampling: disabled
  edge_ai_processing: disabled
routing:
  allowed_edge_regions:
    - region_subject_to_review
  failover_action_if_unapproved_region: block_affected_flow
  allowed_origin_refs:
    - learning_api_origin
telemetry:
  fields:
    - request_ref
    - route_template
    - action_result
    - response_status
    - latency_bucket
  retention_ref: APPROVED_EDGE_LOG_RETENTION
governance:
  vendor_role_assessment_ref: CDN_ROLE_ASSESSMENT_V3
  transfer_assessment_ref: TRANSFER_ASSESSMENT_V3
  subprocessor_review_ref: EDGE_SUBPROCESSOR_REVIEW
  privacy_notice_ref: PRIVACY_NOTICE_REVIEW
  tested_with_synthetic_data: false
  approved_for_live_data: false
```

**Đây là YAML giải thích khái niệm**, không phải cú pháp cấu hình thực của một CDN. `allowed_edge_regions` có tên placeholder, `tested_with_synthetic_data: false` và `approved_for_live_data: false` thể hiện **chưa đủ điều kiện bật luồng dữ liệu thật**. Việc ghi `disabled` không có nghĩa sản phẩm CDN đang thực sự tắt feature — phải có cấu hình, tài liệu vendor và test xác minh.

### 24.1. Vì sao tách privacy policy khỏi engine config?

- Một số CDN không có tùy chọn tương đương tất cả trường YAML.
- Điều kiện pháp lý có thể không mã hóa được vào một rule duy nhất.
- Nhà cung cấp có tính năng mặc định ngoài endpoint.
- Quyền truy cập support hoặc subprocessor thường nằm ngoài file ingress.
- Phải xác định **owner chịu trách nhiệm và bằng chứng kiểm chứng**, không chỉ một file mô tả.

## 25. Request/response logs và dữ liệu cá nhân thứ cấp

### 25.1. “Chỉ log HTTP” không có nghĩa không có dữ liệu cá nhân

Log có thể chứa:
- Client IP, timestamp, user agent.
- Path/query có account ID hoặc nội dung nhạy cảm.
- Cookie hoặc token nếu cấu hình sai.
- WAF request samples, payload bị chặn.
- `Set-Cookie`/response headers.
- Referrer và URL nguồn.
- Mã device/session, correlation ID nối được với tài khoản.
- Sự kiện rủi ro/fingerprint.
- Metadata nhân sự hỗ trợ hoặc truy cập quản trị.

### 25.2. Mẫu log nên ưu tiên metadata

Thay vì:

```json
{
  "url": "/api/lesson?email=person@example.test&health=private",
  "authorization": "Bearer secret-example",
  "cookie": "session=secret-example",
  "request_body": {"health_notes": "private"},
  "response_body": {"score": 100}
}
```

Có thể dùng sự kiện giảm dữ liệu:

```json
{
  "event_name": "edge_request_result",
  "request_ref": "REQ-TEST-042",
  "route_template": "/api/lesson",
  "processing_activity_ref": "LEARNING_PROGRESS_READ",
  "edge_region_ref": "REGION-EXAMPLE-A",
  "cache_outcome": "BYPASS",
  "waf_action": "ALLOW",
  "http_status": 200,
  "latency_bucket_ms": "100-250",
  "policy_version": "edge-privacy-v3"
}
```

Các bản ghi là giả. `request_ref` có thể liên kết với hồ sơ tại hệ thống khác, nên log này **không được tự coi đã ẩn danh**.

### 25.3. Redaction cần trước khi log được chuyển

Xóa token khỏi dashboard sau khi dữ liệu đã đến nhà cung cấp logging **không tự xóa** các bản sao ở ingest, queue, backup hoặc support tools. Kiểm soát sớm hơn là:
- Không tạo log raw không cần.
- Tách route template khỏi query values.
- Dùng allowlist thuộc tính.
- Che/loại credentials và nội dung form.
- Giới hạn sampling raw requests.
- Kiểm tra log ở hệ thống đích bằng dữ liệu giả.

## 26. Hạn lưu cho CDN, WAF và observability

**Retention** không chỉ dành cho database origin. Một data map phải xác định tiêu chí giữ cho:

| Hạng mục | Vì sao tồn tại | Cần giới hạn |
| --- | --- | --- |
| Public edge cache | Tăng tốc tài nguyên công khai | TTL, purge, variant, tiered cache |
| Private temporary buffer | Điều phối response/stream | Thời gian và đường truy cập |
| Access logs | Vận hành, điều tra | Trường, vùng lưu, quyền đọc, thời hạn |
| WAF raw samples | Điều tra tấn công | Sampling, content, phụ thuộc vendor |
| Bot fingerprints | Phòng chống lạm dụng | ID ổn định, liên kết mục đích, giữ bao lâu |
| Analytics metrics | Thống kê hiệu năng | Có đủ dùng tổng hợp hoặc buckets không? |
| Support tickets | Điều tra config/sự cố | Ai thấy, có ảnh/chụp log, hạn xóa? |
| Backup/log archive | Khôi phục hoặc nghĩa vụ giữ | Restore procedure, isolation và expiry |
| Edge function state | State cá nhân hóa tại edge | Key/TTL, khu vực và xóa |
| Vendor subprocessor copies | Dịch vụ phụ | Flow-down controls và xác minh |

### 26.1. Một con số retention không áp cho mọi lớp

Mốc `30 days` có thể hợp lý hoặc không đối với **một loại log theo mục đích cụ thể**. Không lấy nó làm quy tắc chung cho nội dung hồ sơ, bot telemetry, backups và chuyển dữ liệu. Phải xem **mục đích, yêu cầu luật, rủi ro và khả năng thực thi**.

### 26.2. Tối thiểu hóa cả tần suất

Không nhất thiết ghi từng request ở mức cá nhân để biết tỷ lệ lỗi. Với một số chỉ số, có thể dùng **aggregate counters hoặc sampling được thiết kế hợp lý**, nhưng vẫn cần quản trị dữ liệu trong quá trình tổng hợp.

## 27. Quyền của chủ thể dữ liệu khi có CDN và trung gian

Khi cá nhân thực hiện quyền theo luật áp dụng — ví dụ truy cập, sửa, xóa, hạn chế, phản đối hoặc rút sự đồng ý trong phạm vi liên quan — cần biết dữ liệu của họ đi qua những bản sao và đối tượng nào.

### 27.1. Nhiều lớp quyền khác nhau

- **Dữ liệu nghiệp vụ:** Hồ sơ, điểm, file tại origin.
- **CDN cached object:** Bản sao response/file ở edge.
- **Metadata request:** IP, request ID, URL, bot scores, logs.
- **Dữ liệu nhà cung cấp:** Support ticket, analytics, security telemetry.
- **Dữ liệu dẫn xuất:** Risk score, phân loại, AI inference.
- **Subprocessor:** Bản sao hoặc quyền truy cập tại bên tiếp.

### 27.2. Không hứa xóa tuyệt đối không điều kiện

Một yêu cầu xóa hợp lệ phải được đánh giá theo **điều kiện, ngoại lệ và nghĩa vụ giữ cụ thể**. Có thể cần hạn chế một số loại xử lý trong khi tiếp tục giữ loại dữ liệu có căn cứ. Hãy ghi **đã nhận, đã quyết định phạm vi, đã chuyển xuống, đã thực thi, đã xác minh**.

### 27.3. Xóa khỏi origin chưa phải kết thúc

Nếu origin xóa tài liệu nhạy cảm nhưng CDN vẫn phục vụ bản cached file theo signed URL cũ, quyền/biện pháp chưa được thực thi trên toàn đường. Cần:
1. Chặn/thu hồi ở origin và auth layer.
2. Purge cache đúng key/variant.
3. Kiểm tra signed URLs còn hiệu lực.
4. Đối soát log, vendor và các bản sao khác theo chính sách.
5. Ghi bằng chứng và xử lý lỗi còn mở.

### 27.4. Truy cập dữ liệu qua log cần tránh tiết lộ người khác

Một log có thể chứa IP mạng dùng chung hoặc các request của nhiều người. Khi trả lời quyền truy cập, phải xác minh danh tính/phạm vi và tránh tiết lộ dữ liệu của người khác hoặc thông tin an ninh nhạy cảm trái nghĩa vụ áp dụng.

## 28. Kiểm soát nhà cung cấp và subprocessor của CDN

### 28.1. CDN vendor có thể làm nhiều việc

Cùng nhà cung cấp có thể cung cấp:
- CDN caching cho nội dung.
- DNS.
- WAF/bot management.
- Edge compute.
- Analytics.
- Logging và SIEM integrations.
- Remote support và incident response.

**Vai trò, mục đích và bên nhận của mỗi tính năng có thể khác**, không chỉ một dòng “CDN processor” cho toàn bộ hoạt động.

### 28.2. Danh mục cần có

| Mục | Ví dụ trường |
| --- | --- |
| Đơn vị pháp lý | Vendor legal entity, product/service |
| Activity | CDN static serving, WAF screening, log ingestion |
| Dữ liệu | IP, URL, cookies, request body, content |
| Vai trò | Đánh giá controller/processor/recipient theo hoạt động |
| Bên nhận tiếp | Subprocessor, region, access |
| Hợp đồng | DPA/instructions, version |
| Điều kiện chuyển | Legal assessment, mechanism khi áp dụng |
| Quyền truy cập | Admin, support, API tokens, JIT/PAM |
| Retention | Cache, logs, support, backup |
| Quyền | DSAR channel, purge/delete API và verification |
| Change control | SDK/CDN feature, region, subprocessor, terms |
| Exit | Dừng lưu lượng, thu hồi secret, purge, export và xóa |

### 28.3. Điều khoản “global service” cần đọc kỹ

Một dịch vụ toàn cầu có thể dùng nhiều vùng xử lý và support. Nếu doanh nghiệp có ràng buộc pháp lý/khách hàng cụ thể, cần **xác minh sản phẩm/gói có hỗ trợ giới hạn phù hợp**, phạm vi nào không nằm trong giới hạn và hành vi failover.

### 28.4. DPA không thay đánh giá chuyển dữ liệu

Một DPA có thể giúp điều chỉnh quan hệ controller–processor nhưng **không tự giải quyết mọi điều kiện chuyển dữ liệu qua biên giới** hoặc cho phép tiếp thị/training mới. Cần tách role assessment, transfer assessment và data use restrictions.

## 29. Ghi “điều kiện chuyển dữ liệu” thành câu hỏi có thể kiểm chứng

Một bảng đánh giá theo luồng nên nêu:

1. **Luật và lãnh thổ áp dụng** cho hoạt động nào?
2. **Dữ liệu cá nhân** theo luật đó là gì? Có dữ liệu trẻ em/nhạy cảm?
3. **Exporter** và **importer/bên nhận** cụ thể là ai?
4. Họ ở **pháp nhân/khu vực** nào, có khác nhau?
5. Có **disclosure/making available** cho bên khác không?
6. Dữ liệu được **chỉ truyền, đọc rõ, log, cache, xử lý tại edge hoặc truy cập từ xa**?
7. Trường hợp này **có đáp ứng định nghĩa chuyển dữ liệu của chế độ luật** không?
8. Nếu có, **cơ chế và các điều kiện cần** là gì?
9. Luật nước nhận, quyền truy cập và **biện pháp bổ sung** có cần đánh giá không?
10. Có **subprocessor, failover, support hoặc telemetry** phát sinh luồng riêng không?
11. Cần thông báo/minh bạch hoặc lựa chọn của cá nhân như thế nào?
12. Đã có **bằng chứng cấu hình, test và người có thẩm quyền phê duyệt** chưa?

### 29.1. Một đáp án không thể chỉ là “CDN có máy chủ ở Mỹ”

Vị trí một POP không đủ. Tổ chức cần biết **data items, recipient, activity, processing location, legal regime và conditions**. Tương tự, “CDN ở Việt Nam” chưa giải quyết log gửi sang bên ngoài.

### 29.2. Phân biệt “người dùng ở nước ngoài” với “vendor importer”

Khi một cá nhân trực tiếp truy cập dịch vụ từ nước ngoài, điều này có thể tạo lưu lượng quốc tế nhưng **không tự trùng cấu trúc một controller/processor gửi dữ liệu cho importer** trong mọi khung luật. Cần đánh giá đúng quan hệ thực tế, thay vì suy từ tọa độ IP.

## 30. Tính liên tục dịch vụ và failover không nên làm mất kiểm soát

Một CDN có thể tự chuyển route hoặc origin khi điểm đang dùng lỗi.

### 30.1. Hai thiết kế thường gặp

- **Fail-open (về ràng buộc vùng):** Chuyển request đến bất kỳ vùng khả dụng nào.
- **Fail-closed cho luồng bị ràng buộc:** Không xử lý qua vùng chưa được phép/đánh giá; trả lỗi hoặc đường thay thế đã phê duyệt.

Lựa chọn thực tế phải cân nhắc **nghĩa vụ pháp luật, tính sống còn của dịch vụ, tác động người dùng và các ngoại lệ hợp pháp**. Không thể dùng một lựa chọn duy nhất cho mọi dịch vụ.

### 30.2. Thiết kế fallback theo nhóm dữ liệu

| Tài nguyên | Fallback có thể xem xét |
| --- | --- |
| Asset công khai | CDN rộng hơn nếu đánh giá metadata phù hợp |
| Trang công khai không định danh | Vùng edge thay thế có điều kiện |
| API tài khoản | Vùng đã đánh giá hoặc tạm dừng tính năng nhạy cảm |
| File/điểm cá nhân | Không tự chuyển qua vùng chưa đủ điều kiện |
| Hệ thống ứng cứu thiết yếu | Đánh giá phương án liên tục và điều kiện ngoại lệ trước sự cố |
| Logs an ninh | Hạn chế nội dung/region hoặc phương án ghi sự kiện tối thiểu |

### 30.3. DR drill phải kiểm tra dữ liệu, không chỉ uptime

Một buổi diễn tập khôi phục nên kiểm tra:
- Edge/origin region mới thật sự được dùng.
- Log/WAF/analytics tiếp tục xử lý ở đâu.
- Quyền hạn chế, lựa chọn và retention có được bảo toàn.
- Không hồi sinh cache/object đã purge.
- Các quyền admin/service token/backup thay đổi thế nào.
- Thông báo/chứng cứ/cơ chế chuyển có còn phù hợp không.

## 31. Kiểm soát truy cập của nhân viên CDN và dịch vụ trung gian

### 31.1. Người vận hành có thể tiếp cận dữ liệu theo nhiều đường

- Dashboard cấu hình CDN/cache.
- WAF event viewer.
- Log analytics/search.
- Support console và incident system.
- Object store chứa log hoặc cache artifacts.
- Cloud IAM và quyền đọc backup.
- Edge function deployment/secret store.
- Token để thay đổi origin routing.

### 31.2. Quyền quản trị không tự đồng nghĩa quyền đọc nội dung

Một kỹ sư chỉnh TTL/cache rule có thể chỉ cần **cấu hình**, không cần đọc hồ sơ người học. Cần tách **control plane** và **data plane**, áp dụng least privilege, tách nhiệm vụ, JIT/PAM khi phù hợp.

### 31.3. Support từ nước khác

Đối với quyền truy cập từ xa:
- Xác định vị trí và chủ thể truy cập.
- Tách truy cập metadata với raw body/log.
- Ràng buộc ticket/case và thời hạn.
- Xác minh điều kiện chuyển/xử lý nếu luật áp dụng.
- Ghi audit actor thực.
- Thu hồi sau xử lý và kiểm chứng quyền ở log/backup.
- Không mặc định “remote access chỉ là xem trên màn hình nên không có xử lý”.

### 31.4. Trường hợp xử lý nội bộ cùng pháp nhân cần đánh giá riêng

Không thể suy mọi quyền nhân viên ở nước khác tự là “transfer” theo đúng cùng một tiêu chí áp cho hai pháp nhân tách biệt, nhưng **truy cập, bảo mật, trách nhiệm và pháp luật khác vẫn có thể áp dụng**. Cần xét chế độ luật và mô hình pháp nhân thực tế.

## 32. Theo dõi, điều tra sự cố và bằng chứng quyền riêng tư

### 32.1. Những sự cố có thể liên quan CDN

- Edge trả nhầm response cá nhân giữa người dùng.
- Token lọt vào log/WAF sample.
- File riêng tư bị cache hoặc công khai do origin ACL.
- CDN rule chuyển API sang vùng khác ngoài thiết kế.
- Nhân viên vendor xem log ngoài ticket.
- Session replay hoặc analytics tự gửi dữ liệu.
- Bot management tạo liên kết định danh không được đánh giá.
- Subprocessor mới nhận dữ liệu không qua change control.
- Signed URLs bị lộ, tải trái phép.
- Restore khôi phục file hoặc rule đã bị thu hồi.

### 32.2. Thông tin cần thu thập

- Request/route, thời điểm và edge/origin configuration version.
- Dữ liệu/nhóm chủ thể nào bị ảnh hưởng.
- Có cache hit và cross-user response không?
- Đường log, vendor và subprocessor nào đã nhận?
- Có truy cập, export, retry hoặc bản sao nữa không?
- Quyền, điều kiện xử lý hoặc phạm vi hợp đồng nào liên quan?
- Đã khoanh vùng và sửa rule/purge/thay secret chưa?
- Có yêu cầu đánh giá thông báo sự cố theo luật áp dụng không?
- Đã kiểm chứng không còn tái diễn qua các edge/region?
- Có bằng chứng và owner theo dõi rủi ro còn lại?

### 32.3. Không lấy “đã purge cache” làm bằng chứng kết thúc mọi hậu quả

Một cache leak đã phục vụ dữ liệu của A cho B có thể tạo hậu quả ngoài CDN. Purge giúp ngăn tiếp diễn, nhưng cần đánh giá **người đã nhận, file đã tải và nghĩa vụ phản hồi/khắc phục**.

### 32.4. Bảo toàn bằng chứng nhưng không tạo bản sao nhạy cảm vô hạn

Chỉ thu thông tin cần điều tra; hạn chế người xem, nơi lưu, retention và kiểm soát integrity. Nếu cần lưu bản sao liên quan sự cố, phải có mục đích/thẩm quyền và quy trình rõ.

## 33. Kết nối CDN với bên xử lý và nhà cung cấp khác

Một ứng dụng có thể dùng:
- CDN A.
- WAF B.
- Logging C.
- Analytics SDK D.
- Cloud origin E.
- AI provider F.
- DR vendor G.

Các bên này có thể là **những bên nhận/processor hoặc vai trò khác nhau**. Một hợp đồng với CDN A **không tự quản trị** toàn bộ dữ liệu đi qua B–G.

### 33.1. Bản đồ chuỗi xử lý

```mermaid
flowchart TD
    U["Web/mobile"] --> CDN["CDN A"]
    CDN --> WAF["WAF B"]
    WAF --> CLOUD["Cloud origin E"]
    CDN --> LOG["Log provider C"]
    WAF --> LOG
    U --> SDK["Analytics SDK D"]
    CLOUD --> AI["AI provider F"]
    CLOUD --> DR["DR / backup G"]
    P["Vai trò, mục đích, region, quyền, retention"] -.-> CDN
    P -.-> WAF
    P -.-> LOG
    P -.-> SDK
    P -.-> CLOUD
    P -.-> AI
    P -.-> DR
```

### 33.2. Mỗi bên nhận cần định danh cụ thể

Danh mục nên ghi:
- Pháp nhân và dịch vụ/gói sản phẩm.
- Hoạt động và mục đích.
- Vai trò thực tế theo luồng.
- Dữ liệu đi tới.
- Đường xử lý và subprocessors.
- Khu vực và truy cập từ xa.
- Điều kiện chuyển theo luật.
- Hợp đồng và owner.
- Retention/deletion/rights.
- Cơ chế thay đổi và bằng chứng.

### 33.3. Khi không rõ bên nhận, không nên gửi dữ liệu thật để “xem thử”

Có thể dùng dữ liệu giả và môi trường đánh giá, hoặc giữ tính năng không kích hoạt, thay vì thử nghiệm với hồ sơ học viên thật trước khi xác nhận phạm vi.

## 34. Kết nối với minh bạch và lựa chọn của cá nhân

### 34.1. Người dùng cần hiểu hoạt động xử lý phù hợp nghĩa vụ công bố

Một thông báo quyền riêng tư theo luật áp dụng có thể cần mô tả:
- Loại dữ liệu nhận trong quá trình truy cập.
- Các mục đích như phân phối nội dung, bảo vệ an ninh, analytics.
- Bên nhận/loại bên nhận và hoạt động xử lý.
- Thông tin về xử lý/chuyển quốc tế khi áp dụng.
- Retention hoặc tiêu chí tương ứng.
- Quyền của cá nhân và đầu mối liên hệ.
- Cơ chế lựa chọn/đồng ý ở những trường hợp có yêu cầu.

### 34.2. Không gộp security logs và marketing tracking

Cùng CDN provider có thể cung cấp WAF và analytics marketing. Hai mục đích này không đồng nhất:
- Security events có tiêu chí cần thiết và rủi ro riêng.
- Analytics phụ trợ có trường, ID, thời hạn và điều kiện riêng.
- Dữ liệu bảo mật không tự được dùng cho hồ sơ quảng cáo.
- Không dùng một checkbox `allow_all` làm điều kiện pháp lý chung cho mọi xử lý.

### 34.3. Consent theo mục đích khi áp dụng

Nếu hoạt động thực sự dựa vào đồng ý theo luật, phải kiểm tra **đã đáp ứng đúng điều kiện và mục đích trước khi thu/chia sẻ**, cùng trạng thái rút lại và ảnh hưởng ở vendor. Việc người dùng chấp nhận điều khoản chung hoặc browser cho phép cookie không tự có cùng ý nghĩa pháp lý trong mọi trường hợp.

### 34.4. Thay đổi CDN có cần đổi notice?

Không thể trả lời chỉ dựa trên “đổi nhà cung cấp”. Cần xem dữ liệu, mục đích, bên nhận, vùng xử lý, tác động và nghĩa vụ minh bạch. Với thay đổi trọng yếu, có thể phải cập nhật thông tin/lựa chọn theo yêu cầu cụ thể; **không sửa notice để hợp thức hóa hoạt động đã diễn ra trái điều kiện trong quá khứ**.

## 35. Dữ liệu của trẻ em, nhóm dễ bị tổn thương và dữ liệu nhạy cảm

### 35.1. Những đường dữ liệu ít ngờ tới

- URL đến chương trình hỗ trợ tâm lý.
- Trang bài học riêng về sức khỏe.
- File bài làm có thông tin cá nhân.
- Chat hỗ trợ phụ huynh.
- Sự kiện “nguy cơ bỏ học” từ edge analytics.
- Địa chỉ IP của học viên truy cập từ khu vực cụ thể.
- Captcha/bot signal gán nhầm nhóm người dùng.

### 35.2. Giảm rủi ro thực tế

1. Không đặt nội dung nhạy cảm trong URL.
2. Tránh cache public response riêng tư.
3. Không đưa raw body/file vào WAF logging nếu không cần.
4. Tách domain/route riêng cho API dữ liệu nhạy cảm khi hữu ích.
5. Rà quyền support/admin vendor, đặc biệt khi có nhiều khu vực.
6. Không phát event theo dõi chi tiết cho mục đích khác nếu chưa đánh giá.
7. Giảm retention và subprocessor access.
8. Đánh giá tác động với trẻ em/nhóm dễ bị tổn thương theo luật áp dụng.
9. Xác minh thông báo và quyền đại diện khi liên quan.
10. Test bằng **dữ liệu giả**, tránh gửi bệnh án/tài liệu thật vào công cụ kiểm thử.

### 35.3. Không kết luận “ẩn danh” từ việc bỏ tên

IP, mã thiết bị, URL và chuỗi tương tác có thể liên kết ngược đến cá nhân. **Bút danh hóa không tự đồng nghĩa ẩn danh** và không làm biến mất mọi nghĩa vụ.

## 36. Sàng lọc PIA/DPIA cho CDN và dịch vụ trung gian

Một số thay đổi nên kích hoạt đánh giá tác động hoặc xem nghĩa vụ thực hiện **PIA/DPIA/transfer assessment** tương ứng:
- Dữ liệu nhạy cảm/trẻ em đi qua edge ngoài nước.
- Cache nội dung cá nhân hóa tại nhiều region.
- Edge AI phân tích dữ liệu học viên.
- WAF tạo fingerprint/behavior profiling quy mô lớn.
- Kết hợp CDN logs và analytics để tạo hồ sơ người dùng.
- Nhiều subprocessor và chuỗi chuyển vùng.
- Không xác minh được xóa/retention ở các edge/log.
- Quyền support rộng hoặc truy cập từ xa nhạy cảm.
- Failover có thể chuyển dữ liệu sang khu vực chưa đánh giá.
- Dữ liệu dùng để ra quyết định tác động đáng kể.

### 36.1. Những câu hỏi phải có trong đánh giá

1. Mục đích và **tính cần thiết** của từng tính năng CDN/WAF.
2. Dữ liệu và chủ thể liên quan.
3. Khả năng **không thu/giảm dữ liệu**.
4. Bên nhận, roles và đường xử lý.
5. Lãnh thổ và luật áp dụng, điều kiện transfer.
6. TLS termination, log, cache và edge compute.
7. Nhân sự support/subprocessors và quyền.
8. Retention, purge, xóa, backup.
9. Quyền và lựa chọn của cá nhân.
10. Hậu quả của cross-user leak, profiling và thông tin nhạy cảm.
11. Biện pháp, kiểm thử và rủi ro còn lại.
12. Người quyết định, bằng chứng và trigger đánh giá lại.

### 36.2. PIA/DPIA không phải một form cho đủ số điểm

Một đánh giá có nhiều ô tick nhưng không biết **edge ở đâu, log gửi ai và cache route nào** thì chưa giải quyết câu hỏi rủi ro thực tế. Cần bằng chứng kiến trúc và runtime.

### 36.3. Bài học từ tính năng tưởng như chỉ tăng tốc

Cấu hình “cache all” hoặc “enable edge AI” có thể biến một luồng request từng chỉ qua origin trong vùng thành **xử lý dữ liệu cá nhân tại edge nhiều khu vực**. Đó là thay đổi có thể tác động lớn đến quyền riêng tư dù đội sản phẩm gọi là “tối ưu performance”.

## 37. Kiểm thử luồng CDN bằng dữ liệu giả

### 37.1. Chuẩn bị môi trường

- Hai tài khoản giả ở hai tenant/lớp.
- Tài nguyên công khai và riêng tư giả.
- Signed URL giả có thời hạn ngắn.
- API route dữ liệu nhạy cảm giả.
- Chế độ lựa chọn/consent giả lập theo mục đích.
- Tài khoản support test với quyền giới hạn.
- Vùng/edge được phép và mô phỏng failover khi hệ thống hỗ trợ.
- Công cụ quan sát request và log trong môi trường kiểm thử.

### 37.2. Ma trận test khái quát

| Trường hợp | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Asset công khai | Tải ảnh tĩnh nhiều lần | Cache theo policy, không mang cookie thừa nếu thiết kế |
| API riêng tư | Hai tài khoản gọi cùng URL | Không có cross-user/cross-tenant cache leak |
| Cache override | Bật rule thay origin headers trong test | Phát hiện cấu hình có thể vi phạm no-store |
| Signed URL hết hạn | Gọi lại link cũ | Không truy cập ngoài thời hạn/chính sách |
| Link bị share | Dùng URL từ client khác | Chính sách scope được thực thi theo thiết kế |
| WAF debug | Gửi payload giả chứa token | Token không xuất hiện ở log/vendor |
| IP/header spoof | Gửi fake X-Forwarded-For | Origin không tin header từ nguồn không đáng tin |
| Query PII | Gửi trường giả trong URL | Không xuất hiện trong logs/analytics theo chuẩn kiểm tra |
| Edge function | Gọi route không có thẩm quyền | Không có dữ liệu cá nhân trả về |
| Analytics trước điều kiện | Mở trang chưa đáp ứng điều kiện | Không gọi công cụ thuộc luồng phải gating |
| Change choice | Rút lựa chọn rồi retry | Không gửi hoạt động không còn đủ điều kiện |
| Purge | Xóa file giả, kiểm tra nhiều edge | Không còn phục vụ bản sai sau khi thực thi |
| DR failover | Chuyển qua origin/edge dự phòng | Chỉ dùng vùng đã được đánh giá/được phép |
| CDN support | Đọc log ngoài ticket | Deny, có audit hợp lý |
| Subprocessor mới | Đổi đích log giả | Phát hiện change, chặn nếu thiếu điều kiện |
| CDN disable | Bỏ route/tắt tính năng | Không còn gửi dữ liệu qua endpoint cũ |
| Restore | Khôi phục config cũ | Không hồi sinh rule sai hoặc quyền đã thu hồi |
| Tracing | Tạo lỗi app có dữ liệu giả | Không export raw body nhạy cảm |

### 37.3. Kiểm tra cả cache hit và cache miss

Một route có thể đúng khi gọi origin (cache miss), nhưng sai khi trả từ edge (cache hit). Test cả:
- First request.
- Repeat request.
- User/tenant khác.
- Header/cookie thay đổi.
- Đăng xuất và hết phiên.
- Sau purge hoặc rule update.
- Nhiều vùng/POP khi có khả năng.
- Khi origin trả lỗi/redirect.

### 37.4. Đừng gửi dữ liệu thật tới region chưa duyệt để test

Đo bằng **synthetic profiles và môi trường được phép**. Nếu muốn xác minh cơ chế transfer, có thể dùng cấu hình/log/trace đã giảm dữ liệu, tài liệu vendor và test an toàn theo thẩm quyền.

## 38. Quan sát hiệu quả của kiểm soát CDN

### 38.1. KPI gợi ý

| KPI | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| % data routes có owner và purpose | Độ bao phủ kiểm kê | Route còn thiếu không được coi “không có dữ liệu” |
| % route cá nhân có chính sách cache được kiểm chứng | Giảm nguy cơ lộ chéo | Chỉ có header chưa đủ |
| Số cache leak/cross-tenant test failures | Hiệu quả cách ly | Không lấy “0 incident” thay test |
| % fields log theo allowlist | Giảm dữ liệu telemetry | Đừng đưa PII thừa vào kiểm tra |
| Số endpoint/vendor chưa được đánh giá | Shadow processing | Kiểm tra cả client-side |
| % regional constraints được xác minh | Khả năng giải trình vị trí | Runtime region có thể thay theo thời gian |
| % purge/DSAR downstream được xác minh | Hiệu quả thực hiện quyền | ACK chưa phải xong |
| Số raw request samples ngoài quy định | Nguy cơ lộ qua WAF | Có thể chứa bí mật/PII |
| % JIT vendor support hết hạn đúng scope | Kiểm soát quyền | Xem token/cache thực tế |
| Số failover vượt vùng được đánh giá | Drift nghiêm trọng | Cần có alert/giảm quyền |
| % thay đổi CDN được privacy review | Change governance | Review phải có nội dung thực |
| Số finding quan trọng quá hạn | Rủi ro chưa xử lý | Không đóng với lý do “đã ghi nhận” |

### 38.2. KPI “100% TLS” không đồng nghĩa privacy tốt

TLS là nền tảng bảo mật đường truyền, không chứng minh:
- Cache không lộ dữ liệu.
- Vendor không giữ log thừa.
- Không có subprocessor chưa đánh giá.
- Dữ liệu không đi sai khu vực.
- Mục đích xử lý và rights đúng.
- Không có người được quyền support truy cập sai.

### 38.3. Monitoring cũng phải tôn trọng privacy

Không tạo một kho fingerprint/geo-history theo từng người **chỉ để kiểm tra CDN** nếu thống kê tổng hợp và audit metadata đã đủ. Việc kiểm tra quyền riêng tư cũng cần giới hạn dữ liệu.

## 39. Quản trị thay đổi CDN, WAF và proxy

### 39.1. Những thay đổi nên tạo trigger

- Thêm domain/route chạy qua CDN.
- Đổi chế độ TLS termination/origin TLS.
- Bật `cache everything`, tăng TTL, tiered cache.
- Thêm WAF rule có request-body capture.
- Bật bot fingerprint hoặc challenge vendor mới.
- Thêm edge function/AI/inference.
- Bật logging/tracing/analytics mới.
- Thay log storage region hoặc subprocessor.
- Bật geo routing hoặc failover.
- Đổi caching của API/HTML cá nhân.
- Cập nhật SDK, JS tags hoặc API gateway.
- Thay support/admin IAM hoặc incident export.
- Chuyển origin/database hoặc thêm replica.
- Sửa notice, mục đích hoặc điều kiện xử lý có tác động kỹ thuật.

### 39.2. Quy trình thay đổi

```mermaid
flowchart TD
    A["Đề xuất thay CDN/proxy/edge"] --> B["Xác định data categories và purpose"]
    B --> C["Đánh giá region, vendor, transfer, subprocessors"]
    C --> D["Kiểm tra cache/TLS/log/rights/retention"]
    D --> E["Review legal/privacy/security theo rủi ro"]
    E --> F{"Điều kiện triển khai đã đáp ứng?"}
    F -- "Chưa" --> G["Giữ luồng ảnh hưởng ở trạng thái an toàn"]
    F -- "Có" --> H["Triển khai bằng test dữ liệu giả"]
    H --> I["Verify các đường edge/origin/telemetry"]
    I --> J{"Đúng scope và policy?"}
    J -- "Không" --> K["Rollback/disable và điều tra"]
    K --> C
    J -- "Có" --> L["Ghi bằng chứng, giám sát và kỳ đánh giá lại"]
    G --> C
```

### 39.3. Không đánh giá theo tên “thay đổi hạ tầng nhỏ”

Một vài dòng rule có thể biến response riêng tư thành public cache hoặc đổi toàn bộ đường xử lý quốc tế. Change control nên phân loại theo **tác động dữ liệu**, không chỉ số dòng cấu hình.

### 39.4. Rollback có thể khôi phục lỗi cũ

Nếu rollback trở lại chính sách đã từng cho cache sai hoặc xử lý vùng không còn phù hợp, rollback **không phải phương án an toàn**. Phải có baseline đã kiểm chứng và test lại quyền/retention sau rollback.

## 40. Phân công trách nhiệm và RACI

CDN có thể được cấu hình trong ít phút nhưng tác động đến **product, data, security, privacy, legal, procurement và vendor management**. Không nên để tình trạng đội kỹ thuật tưởng rằng hợp đồng đã được xem, còn đội hợp đồng tưởng vùng xử lý đã được kiểm tra kỹ thuật.

**RACI**: **R** là người thực hiện, **A** chịu trách nhiệm cuối theo quy trình nội bộ, **C** được tham vấn, **I** được thông tin. RACI không chuyển hay xóa nghĩa vụ pháp lý của những chủ thể theo luật áp dụng.

| Hoạt động | Product/Data owner | Platform/SRE | Security | Privacy/Legal | Vendor owner |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và tính cần thiết | A/R | C | C | C | I |
| Lập data map từ client đến edge, log và origin | C | A/R | R | C | C |
| Phân loại vai trò, transfer và luật liên quan | C | C | C | A/R | C |
| Hợp đồng/CDN processor và subprocessor | C | C | C | R | A/R |
| Thiết kế TLS/cache/routing | C | A/R | R/C | C | I |
| Giảm log, IP, header và WAF telemetry | R/C | R | A/R | C | C |
| Test nhiều user/tenant và nhiều edge | R | A/R | R | C | C |
| Phê duyệt đưa dữ liệu thật vào luồng | A theo thẩm quyền | R/C | C | C | C |
| Rà quyền support và edge secrets | C | R | A/R | C | R/C |
| Phối hợp purge, rights và deletion | A/R | R | C | C | R |
| Ứng cứu lộ dữ liệu/đi sai vùng | C | R | R | R | C |
| Đánh giá thay đổi và chấm dứt CDN | A/R | R | R | C | R |

### 40.1. Không chỉ có một người “sở hữu CDN”

Product/data owner giải thích **dữ liệu và mục đích**; platform xác định **route, cache, termination, vùng**; security xác định **nguy cơ và kiểm soát**; privacy/legal xác định **điều kiện và trách nhiệm**; vendor owner xác minh **hợp đồng, subprocessor và exit**.

### 40.2. Vai trò DPO khi có

DPO có thể tư vấn và giám sát theo chức năng/luật áp dụng, nhưng **không tự thay người quyết định mục đích hoặc trách nhiệm của controller**. Phân công cụ thể phải giữ tính độc lập phù hợp.

## 41. Tình huống 1: CDN chỉ phục vụ ảnh và CSS công khai

### 41.1. Bối cảnh

Website học tập đưa logo, CSS, JavaScript và ảnh trang giới thiệu lên CDN toàn cầu. API tài khoản vẫn chạy ở origin đã chọn. Đội dự án kết luận: “Chỉ phân phát file công khai nên không có dữ liệu cá nhân.”

### 41.2. Vấn đề cần phân biệt

File **có thể công khai**, nhưng yêu cầu tải file vẫn có thể mang IP, thời điểm, đường dẫn, user agent, cookie hoặc referrer theo cấu hình. CDN còn có thể tạo access logs, bot scores và security telemetry.

### 41.3. Thiết kế phù hợp hơn

1. Giữ asset công khai tách khỏi API hồ sơ.
2. Tránh đưa email/ID học viên vào đường dẫn asset.
3. Không gửi session cookie cùng request tĩnh khi kiến trúc cho phép.
4. Chỉ cache những file đã xác định công khai.
5. Kiểm tra CDN logs và WAF/challenge có tạo bên nhận mới không.
6. Xác định vùng xử lý metadata, retention, vendor và subprocessors.
7. Đánh giá điều kiện xử lý và chuyển dữ liệu theo luật áp dụng.
8. Test request bằng dữ liệu giả khi bật tính năng mới.

**Bài học:** Public content không tự biến **request metadata** thành dữ liệu vô danh; nhưng cũng không tự suy một file public trên CDN toàn cầu là việc chuyển toàn bộ hồ sơ người học ra ngoài nước.

## 42. Tình huống 2: Lộ tiến độ học do cache key không đúng

### 42.1. Bối cảnh

CDN có rule `cache all GET responses`. API `GET /api/progress` trả JSON theo session cookie. Học viên A gửi request trước; học viên B gọi đúng URL và nhận dữ liệu của A từ edge cache.

### 42.2. Phân tích nguyên nhân

- Cache key chỉ phụ thuộc URL.
- Response cá nhân hóa không bị bypass.
- CDN override chính sách `no-store`.
- Test chỉ kiểm tra đường cache miss.
- Authorization ở origin **không được chạy** khi edge trả cached object.

### 42.3. Xử lý và ngăn tái diễn

1. Ngừng shared cache trên route riêng tư.
2. Purge object và các variant liên quan.
3. Khoanh thời điểm, edge, người nhận nhầm bằng bằng chứng phù hợp.
4. Đánh giá tác động và nghĩa vụ sự cố; không chỉ sửa performance.
5. Sửa policy: response riêng tư không public cache hoặc dùng kiến trúc scope được chứng minh.
6. Test account giả A/B ở hai tenant, hit/miss, cookie khác, signed URL và redirect.
7. Đối soát log, vùng xử lý, vendor/subprocessor và bản sao đã sinh.
8. Kiểm chứng quyền sau release/rollback.

**Bài học:** Cache là một phần của hệ thống **phân quyền và bảo vệ quyền riêng tư**, không chỉ công cụ tăng tốc.

## 43. Tình huống 3: WAF log nguyên form tư vấn nhạy cảm

### 43.1. Bối cảnh

Một form hỗ trợ học viên cho phép nhập ghi chú về hoàn cảnh cá nhân, sức khỏe hoặc gia đình. Để điều tra bot, WAF bật request-body logging và tự gửi log sang công cụ monitoring ngoài vùng origin.

### 43.2. Những câu hỏi bắt buộc

- Cần ghi raw body hay chỉ route, rule match, timestamp, kích thước và kết quả?
- Dữ liệu có trẻ em hoặc người thứ ba?
- Vendor logging và subprocessor nào nhận bản sao?
- Nhân viên support từ xa có quyền xem?
- Retention và xử lý dữ liệu đã nhận ngoài phạm vi?
- Có điều kiện pháp lý cho xử lý/chuyển dữ liệu theo hoạt động này không?
- Có biện pháp bảo vệ an ninh ít xâm lấn hơn?

### 43.3. Khắc phục

Giảm hoặc tắt body logging không cần; dùng allowlist và redaction ở nguồn; kiểm tra WAF samples, queue, log vendor và quyền hỗ trợ; chỉ dùng dữ liệu giả khi test; xử lý dữ liệu đã phát sinh theo đánh giá chuyên môn, ghi finding và evidence.

**Bài học:** Mục đích an ninh có thể chính đáng nhưng **không mặc định cần sao chép toàn bộ nội dung form nhạy cảm**.

## 44. Tình huống 4: Origin nội địa, failover quốc tế

### 44.1. Bối cảnh

Hệ thống học tập lưu hồ sơ ở origin trong khu vực được chọn. CDN có failover sang một origin ở nước khác để duy trì uptime. Chỉ tới lúc diễn tập, đội vận hành mới phát hiện API học viên cũng được chuyển đi.

### 44.2. Hai nhóm đánh giá

**Kỹ thuật:** Request có gửi nội dung hồ sơ không? Có replica/backup ngoài vùng? WAF, logs, edge region, quyền support và secret có thay đổi? Dữ liệu có tồn tại sau khi failback?

**Pháp lý/privacy:** Có bên nhận nào khác, hoạt động nào đáp ứng định nghĩa chuyển dữ liệu, điều kiện/cơ chế nào cần áp dụng, có trẻ em/dữ liệu nhạy cảm, minh bạch và quyền nào bị ảnh hưởng?

### 44.3. Hướng kiểm soát

- Phân loại **public** và **private** routes trước khi định tuyến dự phòng.
- Đánh giá vùng dự phòng và bên nhận **trước khi sự cố xảy ra**.
- Với luồng chưa đủ điều kiện, dùng fail-closed hoặc phương án thay thế đã xem xét.
- Kiểm thử bằng dữ liệu giả cả API, log, WAF, queue và backup.
- Kiểm tra đồng bộ trạng thái quyền, retention và dữ liệu đã xóa khi restore.
- Lưu dấu lần failover và người chịu trách nhiệm.
- Đánh giá lại khi luật hoặc dịch vụ thay đổi.

**Bài học:** Disaster recovery là một quyết định **vòng đời dữ liệu**, không chỉ quyết định SLA/uptime.

## 45. Tình huống 5: Signed URL cho PDF riêng tư

### 45.1. Bối cảnh

Nền tảng tạo link có chữ ký để phụ huynh tải phiếu kết quả học tập. Link có hạn 24 giờ và đi qua CDN; edge cache PDF trong 12 giờ. Link bị chuyển tiếp cho người khác.

### 45.2. Rủi ro

Một signed URL có thể là **bearer capability**: bất kỳ ai có URL đúng có thể được tải trong phạm vi/token còn hiệu lực. Hết hạn không tự xóa file đã tải; cache và log còn tạo bản sao.

### 45.3. Thiết kế giảm rủi ro

1. Xem có cần ràng buộc link với session/identity và phạm vi hồ sơ không.
2. Dùng token ngắn, scope rõ, khả năng revoke/one-time khi phù hợp.
3. Tránh đưa tên, số định danh hoặc ghi chú nhạy cảm vào path/query.
4. Không log nguyên URL có signature.
5. Cân nhắc chặn shared cache đối với PDF cá nhân.
6. Xác minh quyền và purge khi người dùng đổi trạng thái.
7. Kiểm tra nhiều user, thời điểm hết hạn, cache hit/miss và nơi xử lý.
8. Đánh giá hậu quả nếu file đã được tải và chia sẻ.

**Bài học:** Signed URL hỗ trợ kiểm soát truy cập nhưng **không tự bảo đảm người nhận cuối đúng thẩm quyền hoặc mọi bản sao biến mất**.

## 46. Tình huống 6: Mobile app, CDN, SDK và offline queue

### 46.1. Bối cảnh

Ứng dụng học ngoại ngữ dùng CDN cho ảnh, API gateway toàn cầu cho tiến độ, SDK crash reporting, WAF/challenge và offline queue đồng bộ sự kiện. Đội sản phẩm chỉ kiểm kê database origin.

### 46.2. Sơ đồ cần vẽ

```mermaid
flowchart TD
    M["Mobile app"] --> CDN["CDN assets"]
    M --> API["Global API edge / WAF"]
    M --> SDK["Crash reporting SDK"]
    M --> Q["Offline queue trên thiết bị"]
    Q --> API
    CDN --> CLOG["CDN logs"]
    API --> ORIGIN["Origin / database"]
    API --> WLOG["WAF / API telemetry"]
    SDK --> SLOG["Vendor crash logs"]
    CLOG --> OBS["Observability subprocessor"]
    WLOG --> OBS
    P["Purpose + scope + approved regions"] -.-> CDN
    P -.-> API
    P -.-> SDK
    P -.-> OBS
```

### 46.3. Những điểm dễ bỏ sót

- Crash report có thể chứa token, URL hoặc nội dung màn hình nếu cấu hình sai.
- SDK gửi trực tiếp tới vendor mà origin không nhìn thấy.
- Offline event có thể được gửi khi trạng thái lựa chọn đã thay đổi.
- Bot protection có thể tạo ID/fingerprint hoặc gọi nhà cung cấp challenge.
- Log và support từ xa có vùng khác origin.
- Cache video và các URL khóa học có thể tiết lộ chủ đề nhạy cảm.

### 46.4. Kế hoạch xử lý

Kiểm tra network tại thời điểm app khởi động, lỗi/crash, offline→online và sau rút lựa chọn; tắt SDK events không cần; tối thiểu hóa log; tách static/private; quản lý queue và retention; phân loại vai trò vendor theo hoạt động; đánh giá vùng xử lý; kiểm thử mỗi bản nâng cấp.

**Bài học:** Bản đồ chỉ có backend và database **không phản ánh đầy đủ thu thập, chia sẻ hoặc xử lý quốc tế** của ứng dụng mobile.

## 47. Tình huống 7: Edge function gọi AI provider

### 47.1. Bối cảnh

Một edge function nhận phản hồi học viên, gọi AI API để tóm tắt và cache kết quả. Hàm gửi cả `account_id` lẫn nội dung tự do tới provider.

### 47.2. Những câu hỏi quan trọng

- Có thật cần `account_id` ở model?
- Prompt có chứa dữ liệu trẻ em, sức khỏe hoặc người thứ ba?
- Edge function chạy ở region nào, AI nhận và lưu ở đâu?
- Provider có logging, retention, training/model reuse hay subprocessor khác không?
- Kết quả có tạo inference/embedding liên quan một người không?
- Đầu ra cache theo tenant/user hay có thể trả chéo?
- Token edge có quyền gọi API khác hoặc export rộng không?
- Có prompt injection trong dữ liệu học viên không?

### 47.3. Thiết kế thay thế

Giảm input và ID, xem xử lý tại nguồn/môi trường đáng tin khi khả thi; tách đánh giá inference với training; giới hạn edge egress và token; phân quyền ở backend trước prompt/retrieval; không shared cache đầu ra cá nhân; quản trị log/embedding/output; kiểm thử injection bằng dữ liệu giả; sẵn có kill switch.

**Bài học:** Tối ưu độ trễ bằng edge AI **có thể tạo thêm bên nhận, khu vực xử lý và dữ liệu dẫn xuất**, không chỉ thay vị trí chạy code.

## 48. Tình huống 8: CDN support truy cập log từ khu vực khác

### 48.1. Bối cảnh

Vendor CDN quảng bá lưu dữ liệu trong vùng chỉ định. Nhưng nhân viên support ở một khu vực khác có quyền xem raw access logs cho ticket lỗi mạng.

### 48.2. Điều cần xác minh

| Câu hỏi | Bằng chứng có thể dùng |
| --- | --- |
| Ai truy cập từ đâu? | Legal entity, IAM, support locations và audit |
| Log chứa gì? | Schema, sample bằng dữ liệu giả, redaction policy |
| Có thật cần raw log? | Ticket, lý do, mức dữ liệu tối thiểu |
| Vai trò và hoạt động? | Role assessment theo tính năng |
| Có legal transfer theo luật áp dụng? | Đánh giá bên nhận, điều kiện và lãnh thổ |
| Có subprocessor/backup? | Data flow và vendor disclosure |
| Quyền hết khi nào? | JIT/TTL, actor, verification |
| Log được giữ bao lâu? | Retention và deletion evidence |

### 48.3. Phương án

Ưu tiên summary giảm dữ liệu; nếu cần raw data, thu hẹp theo case và thời gian, có điều kiện, thẩm quyền và audit; bảo vệ token/body trước khi xuất; đối soát sao chép và vendor subprocessor; xử lý legal transfer theo chế độ tương ứng.

**Bài học:** “Lưu ở vùng A” không mặc định có nghĩa **không thể truy cập hoặc xử lý từ vùng B**, nhưng phải tránh tự gán kết luận pháp lý khi chưa xác định hoạt động và quan hệ.

## 49. Quy trình từ ý tưởng dùng CDN tới vận hành có bằng chứng

Một quy trình **10 bước**:

1. **Mục tiêu:** Định nghĩa lợi ích cụ thể: tăng tốc asset công khai, bảo vệ login, giảm độ trễ API, thay vì “bật CDN toàn bộ”.
2. **Phân loại:** Public/static, private account, sensitive records, logs, security, AI và data dẫn xuất.
3. **Data map:** Client → DNS/CDN/WAF/edge → origin → log/queue/vendor → backup/DR; xem cả request và response.
4. **Vai trò & luật:** Xác định tổ chức, mục đích, khu vực, legal transfer, nghĩa vụ và cơ chế khi áp dụng.
5. **Giảm dữ liệu:** Tối thiểu hóa cookie, URL, body, cache, log, tracking, fingerprint, edge output.
6. **Kiểm soát:** TLS termination, origin TLS, cache key, no-store, IAM, egress, regions, retention, vendor/subprocessors.
7. **Kiểm thử:** Synthetic A/B tenants, cache hit/miss, WAF, signed URLs, log samples, failover, purge, SDK updates.
8. **Phê duyệt:** Chỉ đưa dữ liệu thật vào luồng khi điều kiện bắt buộc đã được xác định/đáp ứng; tìm và xử lý findings.
9. **Vận hành:** Audit, monitoring, incident response, DSAR/deletion, change control và owner rõ.
10. **Rà soát/exit:** Khi đổi vùng, tính năng, subprocessor hoặc ngừng CDN, thu hồi keys, dừng traffic, purge và đối soát bản sao.

### 49.1. Mẫu record phê duyệt dùng để thảo luận

```json
{
  "change_ref": "CDN-CHANGE-EXAMPLE-042",
  "purpose_ref": "PUBLIC_STATIC_CONTENT_DELIVERY",
  "data_categories": [
    "public_assets",
    "connection_metadata"
  ],
  "data_flow_ref": "FLOW-PUBLIC-ASSET-v3",
  "processor_assessment_ref": "VENDOR-CDN-ASSESSMENT-v3",
  "transfer_assessment_ref": "REGION-REVIEW-v3",
  "cache_policy_ref": "CACHE-PUBLIC-v3",
  "log_policy_ref": "MINIMAL-EDGE-LOG-v3",
  "subprocessor_review_ref": "SUBPROCESSOR-REVIEW-v3",
  "synthetic_test_refs": [
    "NETWORK-TEST-042",
    "EDGE-LOG-TEST-042",
    "CACHE-TEST-042"
  ],
  "open_findings": ["VERIFY-FAILOVER-REGION"],
  "approved_for_live_data": false
}
```

Đây là dữ liệu giả. `approved_for_live_data: false` nghĩa là **không được tự bật luồng dữ liệu thật** chỉ vì đã có record; phải giải quyết điều kiện còn thiếu và có quyền quyết định phù hợp.

### 49.2. Phân biệt review, approve và verify

- **Reviewed:** Có người phân tích dữ liệu/điều kiện.
- **Approved:** Có quyết định trong phạm vi thẩm quyền.
- **Deployed:** Cấu hình đã có trên môi trường.
- **Verified:** Request/response, region/log/cache và quyền hoạt động như phạm vi được duyệt.

Một trạng thái không tự chứng minh các trạng thái còn lại.

## 50. Checklist triển khai CDN và dịch vụ trung gian

- [ ] Có mục đích cụ thể cho CDN, WAF, bot, logging và edge functions.
- [ ] Đã phân loại public, private, sensitive, children và data dẫn xuất.
- [ ] Không mặc định mọi packet qua router quốc tế là legal transfer trong mọi luật.
- [ ] Không gọi CDN termination/cache/logging là “chỉ transit” để bỏ qua xử lý thực tế.
- [ ] Data map gồm DNS, CDN, proxy, WAF, edge, gateway, origin, logging, queue, DR.
- [ ] Đã xác định bên nhận, vai trò, khu vực xử lý và subprocessors theo hoạt động.
- [ ] Đã xác minh quy định hiện hành và điều kiện/cơ chế transfer nếu áp dụng.
- [ ] Không suy SCC/DPA là giải pháp đủ cho mọi luồng/khu vực/mục đích.
- [ ] Có documented instructions và vendor/role assessment phù hợp.
- [ ] Đã kiểm tra origin region khác edge/log/support/backup regions thế nào.
- [ ] Failover sang vùng chưa đánh giá không tự bật cho dữ liệu nhạy cảm.
- [ ] TLS được bảo vệ cả client→edge và edge→origin.
- [ ] Biết điểm TLS termination và khả năng đọc dữ liệu tại edge.
- [ ] Không coi E2EE là phép xóa mọi nghĩa vụ về metadata.
- [ ] Tách static assets khỏi private APIs khi giúp giảm rủi ro.
- [ ] Không gửi cookie/định danh không cần cùng asset tĩnh nếu tránh được.
- [ ] Route chứa dữ liệu cá nhân có cache policy và test hit/miss.
- [ ] Không shared-cache trang/API riêng tư theo rule chung.
- [ ] Cache key không thiếu user/tenant scope và không lộ secret.
- [ ] Kiểm tra rule override `Cache-Control`, tiered/stale cache.
- [ ] Signed URLs có phạm vi, expiry, revoke phù hợp; không log nguyên signature.
- [ ] URL/query không chứa email, token, dữ liệu sức khỏe hoặc ID thừa.
- [ ] Header `Authorization`, cookie và request body không bị log ngoài mục đích.
- [ ] Proxy chain và client identity headers được xác thực đúng nguồn.
- [ ] WAF raw samples, fingerprint và bot telemetry có mức thu/retention cần thiết.
- [ ] CAPTCHA/challenge và external scripts được kiểm kê.
- [ ] Edge functions có code review, token nhỏ, egress allowlist và owner.
- [ ] AI/analytics tại edge có mục đích, vendor, inference/training review riêng.
- [ ] Có allowlist trường cho request/response logs/telemetry.
- [ ] Logs và monitoring vendors có access restrictions và retention riêng.
- [ ] Không dùng browser/operator dashboard làm bằng chứng duy nhất về vùng dữ liệu.
- [ ] Có data lineage cho cache, log, queue, backup, download và subprocessors.
- [ ] Quyền xóa/hạn chế được nối với purge, origin, vendor và bản sao liên quan.
- [ ] Đã phân biệt purge ACK với thực thi và xác minh.
- [ ] Các hoạt động dựa trên consent có đúng mục đích/trạng thái khi áp dụng.
- [ ] Có transparency/notice và quyền chủ thể theo yêu cầu luật tương ứng.
- [ ] Đã sàng lọc PIA/DPIA/transfer assessment ở tình huống cần.
- [ ] Test A/B và cross-tenant với dữ liệu giả ở edge cache hit/miss.
- [ ] Đã test failover, signed URL, WAF logs, SDK và restore.
- [ ] Vendor support truy cập theo ticket/scope/TTL, actor có audit.
- [ ] Có runbook cache leak, log leak, wrong-region processing.
- [ ] Change control cho cache, TLS, WAF, analytics, edge AI, regions, subprocessor.
- [ ] Rollback không khôi phục policy cũ sai hoặc quyền đã bị thu hồi.
- [ ] Đã xác định người chịu trách nhiệm, remediation và deadline theo rủi ro.
- [ ] Có exit plan: dừng traffic, thu hồi secrets, purge, vendor retention/xóa.
- [ ] Những finding chưa xong được báo cáo rõ, không đánh dấu hoàn thành giả.
- [ ] Chỉ tuyên bố an toàn/phù hợp phạm vi khi có bằng chứng runtime thực.

## 51. Những hiểu nhầm thường gặp

**“Origin nằm trong nước thì không có luồng dữ liệu ra nước ngoài.”** Không chắc. Edge, WAF logs, support, subprocessor và DR có thể tạo luồng khác.

**“Packet đi qua router nước khác là legal transfer theo mọi luật.”** Không đúng. Tiêu chí pháp lý và hoạt động thực tế phải được phân tích.

**“CDN chỉ phục vụ ảnh nên không xử lý dữ liệu cá nhân.”** CDN có thể nhận IP, URL, cookies, logs hoặc security signals.

**“HTTPS nghĩa chỉ origin đọc được request.”** Không luôn đúng khi CDN termination TLS.

**“E2EE nghĩa không còn metadata liên quan cá nhân.”** Không đúng; địa chỉ, thời điểm, độ dài và các tín hiệu khác có thể liên kết.

**“CDN region trên dashboard bảo đảm logs/support ở cùng đó.”** Phải kiểm tra phạm vi tính năng, subprocessors và quyền.

**“Không lưu nội dung ở edge thì không có xử lý.”** Nhận, đọc, phân tích hoặc ghi telemetry cũng là các hoạt động cần xét.

**“Một header `no-store` luôn thắng mọi cache rule.”** Không tự bảo đảm; cần kiểm thử.

**“`Vary: Cookie` luôn giải quyết lộ chéo người.”** Không chắc; cache key và auth must be verified.

**“Authorization của origin đủ dù edge cache hit.”** Không đúng nếu edge trả response trước khi origin kiểm tra.

**“Purge CDN xóa mọi dữ liệu.”** Không; logs, backup, browser cache, export hoặc vendor khác có thể còn.

**“Signed URL không thể bị dùng sai khi chưa hết hạn.”** Link có thể bị chuyển tiếp cho người khác.

**“URL HTTPS không thể vào log.”** Endpoint/CDN/gateway có thể log path và query.

**“`X-Forwarded-For` luôn là IP thật.”** Không nếu header bị giả và proxy chain không được tin cậy đúng cách.

**“WAF dùng cho an ninh nên mọi fingerprinting đều được phép.”** Cần xem tính cần thiết, mục đích, retention và điều kiện xử lý.

**“DPA ký xong thì xử lý toàn cầu tự phù hợp.”** Không; transfer, region và subprocessor có điều kiện riêng.

**“SCC giải quyết mọi luật chuyển dữ liệu.”** Không; đây là công cụ trong những chế độ cụ thể và có điều kiện.

**“Một địa chỉ IP của CDN chỉ có một POP cố định.”** Anycast và routing có thể thay đổi điểm xử lý.

**“Traceroute cho biết đầy đủ mọi nơi dữ liệu lưu/được xem.”** Không phản ánh logs, backup, support và nhiều xử lý ứng dụng.

**“Failover không phải câu chuyện privacy.”** Nó có thể đổi bên nhận, khu vực và bản sao.

**“Support ở nước ngoài chỉ xem trên màn hình nên không cần đánh giá.”** Hoạt động remote access có thể liên quan xử lý/quy định cần xem.

**“CDN ngừng dùng tức các bản sao tự xóa.”** Phải quản lý exit, log, retention, purge và subprocessors.

**“Edge AI không chuyển dữ liệu vì code chạy tại edge.”** Edge có thể gửi prompt/output đến provider khác.

**“Mọi CDN đều đòi cùng một checkbox consent.”** Không có quy tắc chung; luật và mục đích khác nhau.

**“Có consent marketing chung thì WAF/bot/analytics đều hợp lệ.”** Không; phải phân biệt mục đích và điều kiện.

**“Xóa ở origin hoàn tất quyền xóa trong mọi tình huống.”** Cần xem cache, link, log, vendor và nghĩa vụ riêng.

**“Một WAF được chứng nhận bảo mật thì retention và mục đích đã phù hợp.”** Chứng nhận không thay việc xem dữ liệu và hợp đồng.

**“Bỏ tên khỏi CDN logs là ẩn danh.”** IP, request ID, hành vi và kết hợp dữ liệu có thể nhận diện.

**“Đã có PIA một lần thì không cần xem lại khi bật edge AI.”** Mục đích/luồng thay đổi có thể buộc đánh giá lại.

## 52. Câu hỏi tự kiểm tra

1. CDN khác origin thế nào?
2. Kể sáu dịch vụ trung gian có thể nằm trên đường request.
3. Phân biệt data plane, cache và telemetry.
4. Vì sao IP và URL có thể liên quan cá nhân?
5. Network transit, processing và legal transfer có giống nhau không?
6. Vì sao không được coi mọi router nước ngoài là một legal transfer theo cùng luật?
7. CDN termination TLS có thể đọc những gì?
8. E2EE có khiến toàn bộ metadata trở nên vô danh không?
9. Query string có thể lộ dữ liệu ở đâu?
10. Signed URL là bearer capability nghĩa là gì?
11. Cache key thiếu tenant/user scope gây rủi ro gì?
12. Vì sao `Cache-Control: no-store` chưa đủ khi chưa kiểm thử?
13. Vì sao phải test cache hit lẫn miss?
14. TTL cache khác retention của access logs ở điểm nào?
15. Purge thành công có nghĩa mọi bản sao biến mất không?
16. WAF có thể tạo dữ liệu dẫn xuất gì?
17. Vì sao bot fingerprint cần đánh giá mục đích và thời hạn?
18. Edge function có thể tạo thêm bên nhận bằng cách nào?
19. Phân biệt origin, edge và processing footprint.
20. Vì sao một IP anycast không xác định chắc một quốc gia xử lý?
21. DNS resolver và authoritative DNS không nhất thiết nhìn cùng dữ liệu nào?
22. Nêu năm đường dữ liệu có thể nằm ngoài origin region.
23. Khi dùng hướng dẫn GDPR, cần xem quan hệ exporter/importer nào?
24. SCC có tự làm mọi chuyển dữ liệu phù hợp không?
25. Vì sao không áp SCC như công cụ chung cho mọi luật?
26. Với Việt Nam, cần kiểm tra gì trước khi kết luận về CDN quốc tế?
27. Data map CDN ngoài cache cần chứa những đường nào?
28. Tách static/public và private API giảm rủi ro gì?
29. Có nên log raw Authorization, cookie và signed URL không?
30. Vì sao phải thiết lập trusted proxy chain?
31. CDN/WAF vendor có thể có nhiều vai trò theo hoạt động không?
32. Vì sao DPA không thay transfer assessment?
33. Khi failover tới vùng chưa đánh giá, có thể thiết kế thế nào?
34. WAF challenge có thể tạo bên nhận mới ra sao?
35. Làm sao test cross-user cache leak không dùng hồ sơ thật?
36. Khi xóa file cá nhân, phải kiểm tra những lớp nào?
37. Remote support từ nước khác cần xem những chiều gì?
38. Liệt kê những trigger phải đánh giá lại cấu hình CDN.
39. Sau cache leak, ngoài purge cần xử lý gì?
40. KPI “100% HTTPS” có chứng minh dữ liệu không được dùng sai mục đích?
41. Edge AI có thể tạo dữ liệu dẫn xuất cá nhân nào?
42. RACI có thay nghĩa vụ pháp lý của controller/processor không?
43. Vì sao raw WAF body logging có thể ảnh hưởng trẻ em?
44. Hết hạn signed URL có tự xóa PDF người khác đã tải không?
45. Khi rời CDN provider, cần làm gì với secret, log và cache?
46. Nêu ba lý do `region=VN` không đủ kết luận mọi dữ liệu ở trong nước.
47. Phân biệt reviewed, approved, deployed và verified.
48. Điều kiện nào cần xác minh trước khi đưa dữ liệu thật sang vùng mới?
49. Vì sao log không chứa tên vẫn có thể là dữ liệu cá nhân?
50. Nêu năm loại bằng chứng để trả lời dữ liệu qua CDN tới đâu.

**Gợi ý trả lời:**

1. CDN là lớp phân phối/xử lý tại edge, origin là hệ thống nguồn.
2. DNS, CDN, WAF, reverse proxy, API gateway, load balancer; cũng có service mesh/observability.
3. Data plane nhận/chuyển request; cache giữ bản sao; telemetry tạo log/metrics.
4. Có thể liên hệ tài khoản, thiết bị, vị trí hoặc chuỗi hành vi.
5. Không; đường mạng, hoạt động xử lý và khái niệm pháp lý khác nhau.
6. Phải xét bên nhận, disclosure, quốc gia, luật và hoạt động thực tế.
7. Header, URL, cookie, body, response tùy cấu hình/chặng TLS.
8. Không; metadata và khả năng liên kết còn.
9. Browser history, CDN/WAF, origin logs, analytics, referrer theo cấu hình.
10. Ai có link có thể được truy cập trong phạm vi và hạn token.
11. Trả dữ liệu A cho B/tenant khác.
12. CDN rule override hoặc tiered cache có thể xử lý khác mong đợi.
13. Origin auth có thể đúng nhưng edge hit vẫn sai.
14. Cache TTL điều khiển bản cache; log có mục đích/retention riêng.
15. Không; log, backup, browser cache, export, file tải có thể còn.
16. Bot score, fingerprint, geo inference, threat classification.
17. Có thể định danh/profiling, phải có mục đích và giới hạn.
18. Gọi vendor AI, analytics, data store hoặc ghi log tại edge.
19. Origin là nơi backend, edge là điểm phục vụ, footprint là tất cả nơi xử lý/truy cập.
20. Routing tới POP có thể đổi, IP geolocation không phản ánh mọi điểm xử lý.
21. Resolver có thể thấy truy vấn từ client; authoritative thường thấy resolver thay vì luôn IP cuối.
22. Edge, WAF logs, telemetry provider, remote support, DR, AI/subprocessors.
23. Bên exporter, bên nhận khác, phạm vi GDPR và quốc gia/tổ chức importer.
24. Không; còn module, luật nước nhận, biện pháp và điều kiện khác.
25. SCC thuộc một chế độ cụ thể, luật khác có yêu cầu khác.
26. Văn bản có hiệu lực, hoạt động, dữ liệu, bên nhận, nơi xử lý, hồ sơ và điều kiện bắt buộc.
27. Request/response, log, WAF, edge code, vendor, queue, support, backup/DR.
28. Giảm credential đi qua asset và nguy cơ cache nhầm hồ sơ.
29. Không log raw nếu không có nhu cầu được đánh giá; tránh tiết lộ secret/PII.
30. Client có thể giả `X-Forwarded-For` nếu không tin đúng proxy.
31. Có, cần phân loại theo tính năng và luồng.
32. DPA điều chỉnh quan hệ; chuyển xuyên biên giới có cơ chế riêng.
33. Pre-approve vùng, route phân loại hoặc fail-closed cho luồng chưa đủ điều kiện.
34. Tải script hoặc gửi telemetry tới captcha/challenge vendor.
35. Hai account/tenant giả, cùng route, test hit/miss, cookie/authorization khác.
36. Origin, CDN variants, signed URL, logs, vendor, backup, file đã tải.
37. Ai truy cập, ở đâu, dữ liệu gì, quyền/ticket/TTL, luật và bằng chứng.
38. Đổi region, TLS/cache, WAF logging, SDK, subprocessor, AI, failover, mục đích.
39. Khoanh tác động, điều tra dữ liệu/người nhận, nghĩa vụ sự cố và test lại.
40. Không; TLS không đánh giá mục đích, bên nhận, retention.
41. Tóm tắt, embedding, risk score, label hoặc output gắn người.
42. Không; RACI chỉ phân công nội bộ.
43. Body có thể chứa thông tin sức khỏe, gia đình, trẻ em hoặc người thứ ba.
44. Không; bản tải vẫn có thể còn ở thiết bị/bên nhận.
45. Dừng traffic, thu hồi keys, purge, xử lý log/backup/retention, xác minh exit.
46. Edge, logs, support, subprocessors, DR có thể ở nơi khác.
47. Đã xem, đã quyết định, đã triển khai và đã kiểm chứng là bốn bước khác.
48. Điều kiện/cơ chế luật và phê duyệt phạm vi bắt buộc, kiểm thử runtime an toàn.
49. IP, request ID, cookie hoặc hành vi có thể liên kết về một cá nhân.
50. Data map, role/hợp đồng, config phiên bản, synthetic network/cache/log tests, audit/purge/rights evidence.

## 53. Ghi nhớ

- **CDN và lớp trung gian có thể xử lý dữ liệu cá nhân** từ IP, URL, cookie, request body đến cache, log, WAF và edge compute.
- **Transit mạng, processing và legal transfer khác nhau.** Không tự xem mọi router quốc tế là chuyển giao pháp lý, cũng không coi CDN giải mã/cache dữ liệu là “chỉ chuyển gói tin”.
- **Origin region không phản ánh toàn bộ nơi xử lý.** Phải xem edge, WAF, telemetry, support, backup, AI, subprocessor và failover.
- **TLS bảo vệ đường truyền nhưng có thể termination tại edge**; bảo vệ nội dung, header, token và metadata cần thiết kế nhiều lớp.
- **Cache là một phần của kiểm soát dữ liệu.** Test cache key, no-store, signed URL, purge và nhiều user/tenant thay vì chỉ dựa vào cấu hình.
- **Privacy by Design bắt đầu với giảm dữ liệu và giảm bên nhận.** Giới hạn URL, cookies, logging, bot signals, retention và edge functions.
- **Điều kiện chuyển dữ liệu phải được xác định theo luật hiện hành**, bên nhận, hoạt động và khu vực thực tế; không suy từ một hợp đồng DPA/SCC hoặc dòng `region`.
- **Quyền chủ thể, lưu giữ và xóa phải xét toàn chuỗi**, gồm cache, queue, log, backup, bản sao vendor và file đã tải.
- **PIA/DPIA, change control, incident response và kiểm thử synthetic** cần được gắn với mỗi thay đổi lớn về TLS/cache/region/WAF/AI hoặc subprocessor.
- **Bằng chứng tốt phân biệt thiết kế, phê duyệt, triển khai và xác minh**, cùng những rủi ro và finding chưa được giải quyết.

Câu hỏi kết thúc: **“Nếu một học viên muốn biết dữ liệu của họ đã đi qua CDN, WAF, proxy và các dịch vụ trung gian nào, ở đâu, ai có thể xem, được cache/log bao lâu và việc hạn chế hoặc xóa được kiểm chứng thế nào — tổ chức có thể trả lời bằng luồng dữ liệu thực tế, chứ không chỉ bằng vị trí origin hoặc lời hứa của nhà cung cấp hay không?”**
