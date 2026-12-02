# Thời gian chờ phân giải tên, kết nối, bắt tay TLS và phản hồi

Khi client gọi `https://api.example.test/orders/42`, việc server xử lý nghiệp vụ nhanh **không đảm bảo** người dùng nhận kết quả nhanh. Client có thể bị chặn từ lúc chưa biết địa chỉ IP của host, chưa mở được kết nối, chưa hoàn tất bắt tay TLS, hoặc đã gửi request nhưng vẫn chưa nhận được response. Các giai đoạn này tạo ra **những loại thời gian chờ khác nhau**. Nếu gom tất cả vào một thông báo “Request timeout”, kỹ sư dễ chẩn đoán sai và điều chỉnh nhầm cấu hình.

Bài thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là hiểu hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; đo được thời gian **DNS**, **TCP/QUIC**, **TLS** và **phản hồi**, phân biệt timeout với lỗi ngay lập tức, triển khai giới hạn phù hợp và xử lý retry, redirect, cache và kết nối tái sử dụng. Ví dụ dùng Java HttpClient, JavaScript và `curl`.

## 1. Trước khi server xử lý, client đã phải chờ những gì?

Với một yêu cầu HTTPS qua HTTP/1.1 trên TCP, một hành trình điển hình khi **chưa có kết nối tái sử dụng** là:

```text
Ứng dụng bắt đầu gọi HTTP
    │
    ├─ Chờ slot/connection pool (nếu có)
    ├─ Phân giải DNS: api.example.test → địa chỉ IP
    ├─ TCP handshake: thiết lập kết nối tới địa chỉ/port
    ├─ TLS handshake: xác thực máy chủ, thỏa thuận bảo vệ kênh
    ├─ Gửi HTTP request line/headers/body
    ├─ Chờ proxy/server xử lý và response headers
    ├─ Đọc response body
    └─ Giải nén/giải mã/parse → dữ liệu ứng dụng
```

Không phải mọi request đều đi đủ các bước: DNS có thể đã cache, TCP/TLS có thể được tái sử dụng, HTTP/2 cho phép nhiều stream trên một connection, còn HTTP/3 dùng QUIC với TLS 1.3 tích hợp thay cho trình tự TCP rồi TLS độc lập.

| Giai đoạn | Câu hỏi cần trả lời | Khi lỗi có thể nhìn thấy |
|---|---|---|
| **DNS lookup** | Hostname có được phân giải ra địa chỉ để kết nối? | Không phân giải được tên, DNS quá chậm |
| **Connect** | Có thiết lập được transport connection tới đích? | Connection refused, không route, connect timeout |
| **TLS handshake** | Có thiết lập kênh mã hóa và xác minh danh tính máy chủ? | Chứng chỉ không tin cậy, hostname mismatch, handshake timeout |
| **Request send** | Headers/body có tới được bên nhận? | Upload stall, socket reset |
| **Response wait** | Sau khi gửi, có nhận được response headers/first byte? | Server/proxy/DB chậm, response timeout |
| **Response body read** | Có nhận đủ body để dùng được? | Read idle timeout, stream bị cắt, tải rất chậm |

**Điểm mấu chốt:** một `connect timeout` không nhất thiết giới hạn thời gian chờ response, và một `read timeout` không nhất thiết giới hạn thời gian DNS. Cần xác định **phạm vi đo của từng timeout trong thư viện thực tế**.

## 2. Sơ đồ giai đoạn và những điểm có thể timeout

```mermaid
flowchart TD
    A["Bắt đầu HTTP operation"] --> B{"Có connection tái sử dụng?"}
    B -->|Có| F["Gửi request trên connection/stream sẵn có"]
    B -->|Không| C["DNS lookup (nếu cần)"]
    C --> D["TCP connect hoặc QUIC establishment"]
    D --> E["TLS handshake / security establishment"]
    E --> F
    F --> G["Chờ response headers / first byte"]
    G --> H["Đọc đủ response body"]
    H --> I["Decode, parse và hoàn tất thao tác"]
    C -.->|lỗi DNS| X["Lỗi trước HTTP response"]
    D -.->|lỗi connect| X
    E -.->|lỗi TLS| X
    G -.->|timeout| Y["Có thể chưa có status HTTP"]
    H -.->|body bị cắt| Z["Có thể đã có status nhưng không đủ body"]
```

Sơ đồ này **không phải giao thức trên wire**. Với HTTP/3/QUIC, việc thiết lập transport và TLS có thể chồng lắp; với HTTP/2, client có thể mở stream mới trên connection sẵn có. Ở một số HTTP client, request body còn được truyền đồng thời với việc server bắt đầu xử lý, nên thời gian “gửi request” và “chờ response” có thể chồng lên nhau.

### Cần phân biệt mốc thời gian và khoảng thời gian

Trong một phép đo, ta có thể ghi các **mốc kể từ lúc bắt đầu**:

```text
t0 = 0 ms        bắt đầu thao tác
t1 = 40 ms       phân giải tên xong
t2 = 135 ms      kết nối TCP hoàn tất
t3 = 245 ms      TLS handshake hoàn tất
t4 = 265 ms      gửi request xong
t5 = 790 ms      nhận response byte/headers đầu tiên
t6 = 990 ms      tải body xong
t7 = 1030 ms     parse/validation xong
```

Trong mô hình tuần tự minh họa:

- DNS: `40 - 0 = 40 ms`.
- TCP: `135 - 40 = 95 ms`.
- TLS: `245 - 135 = 110 ms`.
- Gửi request: `265 - 245 = 20 ms`.
- Chờ tới first byte: `790 - 265 = 525 ms`.
- Đọc body: `990 - 790 = 200 ms`.
- Parse: `1030 - 990 = 40 ms`.
- **End-to-end: 1.030 ms**.

Trên hệ thống thật, mốc đo phụ thuộc công cụ và có thể **không phân tách hoàn toàn** từng giai đoạn. Không cộng nhiều con số vốn đã đo **tích lũy từ thời điểm bắt đầu**, và không cộng thêm server duration vào TTFB nếu TTFB đã bao gồm việc chờ server.

## 3. Thời gian chờ DNS: từ hostname tới địa chỉ IP

Khi URL là `https://api.example.test/orders/42`, client phải biết cách liên hệ tới máy chủ cho `api.example.test`. Thông thường, nó sử dụng DNS hoặc bộ nhớ đệm/kết quả có sẵn để tìm địa chỉ IP phù hợp.

### Các bước có thể xảy ra

1. HTTP client kiểm tra connection pool: nếu connection đang dùng lại được thì có thể không cần lookup mới.
2. Resolver kiểm tra cache ở trình duyệt, hệ điều hành, runtime hoặc tầng DNS theo cấu hình.
3. Nếu cache miss, resolver truy vấn DNS (có thể thông qua stub resolver, recursive resolver, DoH/DoT hoặc cơ chế khác).
4. Có thể nhận một hay nhiều địa chỉ IPv4/IPv6.
5. Client chọn/thử địa chỉ và bắt đầu thiết lập kết nối.

**DNS thành công chỉ nói rằng có địa chỉ**, không xác nhận service đang nhận kết nối, chứng chỉ TLS hợp lệ hay endpoint trả JSON đúng schema.

### Lỗi DNS thường thấy

| Hiện tượng | Ý nghĩa có thể | Phân biệt với |
|---|---|---|
| Tên không tồn tại (NXDOMAIN) | DNS xác nhận không tìm thấy tên | Server trả HTTP `404`; đây là hai tầng khác nhau |
| Resolver không phản hồi đúng hạn | DNS timeout | Connect timeout tới IP đã biết |
| Lỗi DNS tạm thời / SERVFAIL | Resolver/hệ thống DNS không cung cấp kết quả | API trả `503` |
| Trả địa chỉ IP cũ/sai | Cache, TTL, cấu hình hay thay đổi hạ tầng | Lỗi JSON parser |
| IPv6 thất bại, IPv4 hoạt động | Định tuyến/chọn địa chỉ | DNS “không hoạt động” hoàn toàn |

Không phải mọi DNS lookup đều phát ra gói DNS ra mạng. **Cache hit** có thể khiến pha DNS gần như bằng 0, và một số công cụ chỉ báo thời gian DNS theo cách riêng cho request mới.

### DNS timeout có tách riêng không?

Tùy HTTP client: có thư viện cung cấp hạn mức lookup riêng, có thư viện chỉ có **connect timeout bao gồm các công việc thiết lập** trong cách triển khai của nó. Với Java `java.net.http.HttpClient`, API chuẩn không có một setter riêng mang tên `dnsTimeout`. Do đó **không thể khẳng định** chỉ đặt `connectTimeout` là mọi độ trễ DNS đều bị cắt chính xác theo cùng hạn mức trên mọi runtime.

Để giới hạn tổng thời gian, vẫn cần **deadline toàn thao tác** bao trùm DNS cùng các pha khác. Với DNS resolver tùy biến, đặt giới hạn thích hợp theo chính thư viện resolver.

## 4. Kết nối: TCP handshake, IP và port

Sau khi có địa chỉ, HTTP/1.1 và HTTP/2 thường chạy trên TCP. Client cần thiết lập kết nối đến địa chỉ đích và port, ví dụ `443` cho HTTPS.

Mô hình TCP bắt tay ba bước:

```text
Client                       Server
  │ -------- SYN ----------> │
  │ <----- SYN + ACK ------- │
  │ -------- ACK ----------> │
  └──── TCP connection ──────┘
```

**Thời gian TCP connect** phụ thuộc RTT, khả năng kết nối tới port, mạng và chính sách retry ở tầng TCP. Trong thực tế:

- **Connection refused:** có phản hồi từ chối kết nối, thường diễn ra tương đối nhanh; không giống chờ tới hết connect timeout.
- **Connection timed out:** không thiết lập được kết nối trước hạn, ví dụ do packet bị drop hoặc thiết bị không phản hồi.
- **Network unreachable / no route:** lỗi định tuyến hoặc mạng, có thể được báo ngay.
- **Firewall/proxy:** có thể drop packet hoặc chặn kết nối; thông tin lỗi phụ thuộc điểm chặn.

Nếu kết nối TCP đã thành công, **không có nghĩa TLS cũng thành công** và càng không có nghĩa API đã nhận request.

### IPv4/IPv6 và Happy Eyeballs

Một hostname có thể có cả record `AAAA` (IPv6) lẫn `A` (IPv4). Nhiều client áp dụng chiến lược kiểu **Happy Eyeballs**: thử các địa chỉ/transport theo một lịch có độ trễ được kiểm soát để tránh bị kẹt quá lâu ở một họ địa chỉ không hoạt động.

Điều này có nghĩa:

- Một thao tác logic có thể liên quan **nhiều kết nối thử** trước khi có kết nối được dùng.
- `time_connect` hoặc log connect có thể đại diện attempt được chọn hoặc giai đoạn tổng theo công cụ.
- Timeout nên áp dụng cho **toàn pha kết nối theo hợp đồng client**, không vô hạn cho từng IP rồi cộng dồn.
- Với mô hình đa địa chỉ, không nên đọc `DNS success` là “đã biết đúng một IP”.

### HTTP/3 dùng QUIC

HTTP/3 sử dụng **QUIC qua UDP** và tích hợp TLS 1.3 trong quá trình thiết lập bảo mật của QUIC; không thực hiện TCP three-way handshake riêng như HTTP/1.1/2. Vì vậy biểu đồ “DNS → TCP → TLS → HTTP” là **hình dung phù hợp nhất với HTTPS trên TCP**, không phải chuỗi bắt buộc của mọi phiên bản HTTP.

Khi đo latency cho HTTP/3, cần công cụ hiểu QUIC và semantics của metric; đừng suy rằng `TCP connect timeout` có thể áp dụng y nguyên cho một kết nối UDP/QUIC.

## 5. Bắt tay TLS: kết nối được rồi vẫn có thể thất bại

Với HTTPS trên TCP, sau khi thiết lập transport, client và server thỏa thuận TLS. Một phiên TLS hiện đại thường cần:

- Thỏa thuận phiên bản TLS và bộ thuật toán phù hợp.
- Xác thực danh tính máy chủ qua chuỗi chứng chỉ/tên hostname theo chính sách client.
- Thiết lập khóa phiên để bảo vệ dữ liệu.
- Thỏa thuận giao thức ứng dụng, thường thông qua **ALPN** cho HTTP/1.1 hoặc HTTP/2 trên TLS.

Không phải mọi quá trình TLS đều tốn cùng số lượt đi–về mạng. TLS 1.3, resumption và những điều kiện kết nối khác có thể thay đổi độ trễ; mTLS có thể cần xác thực thêm phía client.

### Phân biệt TLS error và TLS timeout

| Lỗi | Ví dụ nguyên nhân | Có nên tăng timeout? |
|---|---|---|
| **Handshake timeout** | Server/mạng không hoàn tất handshake đúng hạn | Chỉ sau khi điều tra RTT, packet loss, tài nguyên và server |
| **Certificate validation failed** | CA không tin cậy, chuỗi chứng chỉ lỗi | **Không**; sửa trust chain/chứng chỉ |
| **Hostname mismatch** | Certificate không hợp tên host đang gọi | **Không**; sửa URL/chứng chỉ/cấu hình SNI |
| **Certificate expired / not yet valid** | Thời hạn chứng chỉ hoặc đồng hồ hệ thống | **Không**; sửa chứng chỉ/thời gian |
| **TLS protocol/cipher mismatch** | Client/server không thỏa thuận được | **Không**; cấu hình TLS tương thích, an toàn |
| **Handshake alert từ server** | Chính sách/mTLS/thiết lập không phù hợp | Đọc TLS diagnostic, không mặc định là chậm |

**Không tắt kiểm tra chứng chỉ TLS** (ví dụ tùy chọn `-k`/`--insecure` của `curl`) chỉ để request “vượt qua lỗi”. Làm vậy có thể khiến client giao tiếp nhầm máy chủ và mất thuộc tính xác thực của HTTPS.

### SNI, hostname và proxy

Khi kết nối HTTPS, client có thể gửi **SNI** để server chọn cấu hình chứng chỉ cho hostname. Khi đi qua forward proxy, client có thể phải thiết lập **CONNECT tunnel** trước TLS tới origin. Vì vậy:

- Có thể tồn tại **thời gian kết nối proxy** và **thời gian TLS tới origin**.
- Nếu proxy trả `407 Proxy Authentication Required`, đó là **HTTP response của proxy**, không phải JSON lỗi của origin API.
- Khi TLS được termination tại reverse proxy/load balancer, một hop khác từ proxy tới backend có timing và bảo mật riêng.

**TLS thành công không đồng nghĩa API xử lý đúng**: server còn có thể trả `401`, `404`, `500` hoặc body không hợp contract.

## 6. Phản hồi: chờ response headers khác chờ hết body

Sau khi client bắt đầu gửi HTTP request, có nhiều mốc cần phân biệt:

| Mốc | Ý nghĩa | Có đủ cho ứng dụng chưa? |
|---|---|---|
| Gửi request headers xong | Server có thể đã biết method/URL/headers | Chưa chắc body request đã gửi xong |
| Gửi request body xong | Upload hoàn tất ở phía client | Chưa chứng minh server đã xử lý |
| Nhận response status/headers | Biết HTTP status và metadata | Thường chưa có đủ body |
| Nhận byte body đầu tiên | Có tín hiệu nội dung bắt đầu đến | Chưa có JSON/file hoàn chỉnh |
| Đọc body xong | Đã nhận byte response theo HTTP framing | Còn có thể cần giải nén/parse/validate |
| Xử lý body xong | Có kết quả sử dụng được | Điểm kết thúc của nhiều thao tác ứng dụng |

**TTFB** (*time to first byte*) thường được công cụ định nghĩa là thời gian tới lúc bắt đầu nhận response từ server; không phải mọi công cụ đều tách được byte đầu tiên của headers và byte đầu tiên của body theo cùng cách.

Một response có status `200 OK` và `Content-Type: application/json` có thể gửi headers sau 200 ms rồi mất 8 giây để tải hết file/JSON. Nếu giao diện cần nội dung đầy đủ, thời gian hữu ích là **tới khi tải và parse xong**, không chỉ tới status.

### First-byte timeout, response timeout, read idle timeout

- **Response/header timeout:** giới hạn thời gian chờ nhận status/headers theo semantics thư viện.
- **First-byte timeout:** trong một số thư viện là thời gian chờ byte phản hồi đầu tiên, nhưng mốc cụ thể có thể khác.
- **Read idle timeout:** giới hạn khoảng **không nhận được dữ liệu** trên stream. Nếu server gửi đều đặn một byte trước hạn, body vẫn có thể mất rất lâu mà không bị idle timeout.
- **Total request/operation deadline:** giới hạn thời gian từ điểm bắt đầu tới điểm kết thúc đã chọn, kể cả khi stream vẫn có tiến triển.

Không nên sử dụng duy nhất `read idle timeout` để bảo đảm file tải xong trong 3 giây; một stream chậm liên tục có thể vượt mục tiêu.

## 7. Ví dụ: kết nối nhanh nhưng response chậm

Giả sử client đo:

```text
DNS resolved:             25 ms
TCP connected:            85 ms
TLS handshake completed: 160 ms
Request uploaded:        180 ms
Response headers:       2,800 ms
Response body complete: 2,950 ms
JSON parsed:            2,970 ms
```

Các mốc đều tính từ khi bắt đầu. Giai đoạn **DNS + TCP + TLS** hoàn tất trong 160 ms, trong khi phần lớn thời gian nằm giữa **gửi request** và **nhận response**. Các nguyên nhân khả dĩ gồm:

- Request đang xếp hàng ở gateway/server.
- Server chờ connection pool/lock hoặc truy vấn DB.
- Downstream service chậm hoặc retry.
- Proxy áp dụng xử lý thêm trước khi trả headers.
- Request body chưa được server đọc hết hoặc client chưa gửi hết nếu measurement sai mốc.

**Tăng `connect timeout` không cải thiện trường hợp này**, vì kết nối đã thành công. Phải điều tra server-side trace, gateway queue, upstream call và response timing.

Ngược lại, nếu `DNS = 2,5 giây` và sau đó TCP/TLS/server đều nhanh, tối ưu DB sẽ không giải quyết nguyên nhân gốc. Cần nhìn vào resolver/cache, network path và cách thiết lập thời gian chờ lookup.

## 8. Đặt giới hạn theo pha nhưng vẫn có deadline tổng

Một chính sách minh họa cho **thao tác logic GET** có ngân sách **3 giây**:

| Pha | Giới hạn cục bộ ví dụ | Lưu ý |
|---|---:|---|
| Pool acquisition | 200 ms | Không phải tất cả client đều có setter riêng |
| DNS resolution | 400 ms | Chỉ nếu resolver/client hỗ trợ |
| Connect + TLS | 700 ms | Một số client gom toàn bộ “connection phase” |
| Chờ response headers | 1.500 ms | Phải xét thời gian đã tiêu thụ trước đó |
| Read idle | 500 ms giữa các đợt dữ liệu | **Không** phải hạn hoàn tất body |
| **Overall operation deadline** | **3.000 ms** | Tính qua mọi pha, retry, redirect và parse |

Đừng cộng các hạn mức thành 200 + 400 + 700 + 1.500 + ... rồi coi tổng là deadline: timeout từng pha chỉ là **trần tối đa nếu pha xuất hiện**; có pha không xảy ra hoặc chồng nhau. Cách chắc chắn hơn là dùng **deadline chung** làm giới hạn cao nhất.

### Ngân sách giảm dần

```text
remaining = overallBudget - elapsedSinceStart
phaseTimeout = min(phaseCap, remaining - safetyMargin)
```

Nếu phần còn lại không đủ, không nên khởi động pha mới với timeout đầy đủ. Chẳng hạn sau một redirect, 2.600 ms đã trôi qua trong budget 3.000 ms thì **không được lại cấp connect timeout 700 ms cộng response timeout 1.500 ms**.

Trong cùng tiến trình, dùng **monotonic clock** để đo elapsed: Java `System.nanoTime()` hoặc JavaScript `performance.now()`. Tránh dùng đồng hồ tường cho elapsed vì đồng hồ hệ thống có thể bị điều chỉnh.

## 9. Kết nối tái sử dụng làm thay đổi timeline

Ở một lần gọi GET đầu tiên, client có thể tốn thời gian DNS/TCP/TLS. Với một lần gọi GET thứ hai tới cùng origin, nếu client có kết nối phù hợp chưa bị đóng:

```text
Request A (cold):
  DNS → TCP → TLS → GET → response

Request B (warm):
  reuse established connection → GET → response
```

Do đó **latency cold request** và **warm request** có thể khác đáng kể, dù server xử lý cả hai giống nhau.

Những điều cần nhớ:

- HTTP/1.1 có persistent connections; nhiều HTTP client dùng connection pool.
- HTTP/2 thường multiplex nhiều request/response stream trên một connection.
- HTTP/3 cũng có multiplexing stream trên QUIC.
- Connection reuse chịu giới hạn idle timeout, connection lifetime, keepalive, server `GOAWAY` hoặc thay đổi mạng.
- Connection tưởng còn sống có thể bị server/proxy đóng. Client sẽ phát hiện lỗi khi thử sử dụng; retry có an toàn hay không phụ thuộc request semantics.
- Client có thể cần DNS/connect/TLS mới sau redirect tới origin khác hoặc khi pool không có connection phù hợp.

**Metric gần 0 cho DNS/TCP/TLS không nhất thiết là hệ thống đo lỗi**; nó có thể là kết quả cache/reuse. Khi đo performance, hãy phân biệt cold start, warm call, proxy và HTTP version.

## 10. So sánh timeout với HTTP status

Đây là ranh giới then chốt: **timeout trước khi nhận response không tự sinh ra HTTP status code**.

| Tình huống | Client có HTTP status từ origin không? | Tín hiệu thường thấy |
|---|---|---|
| DNS không phân giải được host | Không | DNS exception / name resolution error |
| TCP connect thất bại | Không | Connection refused, unreachable hoặc connect timeout |
| TLS handshake thất bại | Không | TLS/certificate exception |
| Client hết hạn khi chờ response | Có thể chưa | Local timeout exception/abort |
| Proxy hết hạn chờ upstream | Có thể có response từ proxy | `504 Gateway Timeout` |
| Server không nhận đủ request đúng hạn | Có thể nhận response từ server | `408 Request Timeout` |
| Server quá tải/tạm không phục vụ | Có thể | `503 Service Unavailable` |
| Gateway nhận response upstream không hợp lệ | Có thể | `502 Bad Gateway` |
| Response headers đã nhận nhưng body bị cắt | Có status nhưng body không trọn vẹn | I/O stream/framing error |
| API xử lý thành công | Có | `2xx` theo hợp đồng, nếu response tới client |

### `408 Request Timeout`

`408` thường do **server chưa nhận được request đầy đủ** trong thời gian nó sẵn sàng chờ; không phải status được Java HttpClient tự thêm vào khi DNS hoặc connect timeout.

### `504 Gateway Timeout`

`504` là response của gateway/proxy khi nó không nhận được phản hồi từ upstream đúng hạn. Lỗi này **không chứng minh** ứng dụng upstream chưa hoàn tất tác dụng phụ; với POST, request có thể đã được xử lý nhưng response không tới kịp.

### `503` và `502`

`503 Service Unavailable` thường thể hiện tình trạng không sẵn sàng tạm thời, ví dụ quá tải/bảo trì, **không tự đồng nghĩa timeout**. `502 Bad Gateway` là gateway nhận phản hồi không hợp lệ từ upstream; không phải tên gọi chung cho mọi connect/TLS timeout.

HTTP status `2xx` cũng không bảo đảm body đã tải hoàn chỉnh: kết nối có thể đứt sau headers. Cần kiểm tra đầy đủ byte/body trước khi deserialize và sử dụng.

## 11. Đo thực tế bằng `curl`: các mốc DNS, connect, TLS và response

`curl` cung cấp nhóm metric timing phù hợp để **phân tách hiện tượng** trước khi đi sâu vào tracing server. Ví dụ cho một URL minh họa:

```bash
curl --silent --show-error \
  --connect-timeout 1.5 \
  --max-time 4 \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s first_byte=%{time_starttransfer}s total=%{time_total}s status=%{http_code}\n' \
  'https://api.example.test/orders/42'
```

Host `api.example.test` không phải endpoint thật để gọi trong ví dụ; thay bằng máy chủ bạn có quyền kiểm thử. Cú pháp `/dev/null` phù hợp môi trường Unix/Bash; trong Windows có thể đổi đích xuất phù hợp (như `NUL`).

### Những metric này có nghĩa gì?

| Biến `curl --write-out` | Nội dung đo chủ yếu |
|---|---|
| `time_namelookup` | Từ đầu tới lúc hoàn thành bước phân giải tên |
| `time_connect` | Từ đầu tới lúc hoàn thành thiết lập kết nối transport theo cách curl đo |
| `time_appconnect` | Từ đầu tới lúc hoàn thành TLS/SSH handshake hoặc kết nối ứng dụng tương ứng; với HTTPS thường dùng để quan sát TLS |
| `time_pretransfer` | Từ đầu tới thời điểm sắp bắt đầu transfer theo semantics curl |
| `time_starttransfer` | Từ đầu tới byte phản hồi đầu tiên theo semantics curl (thường gọi TTFB) |
| `time_total` | Tổng thời gian của transfer mà curl đo |
| `http_code` | HTTP response code nếu có; không tự hiện status hợp lệ khi DNS/TLS lỗi trước response |

**Các số `time_*` là mốc tích lũy từ đầu**, không phải duration của từng pha riêng để đem cộng tất cả. Khi một kết nối HTTPS mới điển hình không qua proxy và các giai đoạn tuần tự:

```text
dnsDuration       ≈ time_namelookup
connectDuration   ≈ time_connect - time_namelookup
tlsDuration       ≈ time_appconnect - time_connect
pretransferGap    ≈ time_pretransfer - time_appconnect
waitToFirstByte   ≈ time_starttransfer - time_pretransfer
downloadDuration  ≈ time_total - time_starttransfer
```

Đây chỉ là **xấp xỉ khi mốc đo có ý nghĩa theo cấu hình đó**. Với proxy, DNS cache, HTTPS tunnel, QUIC, connection reuse, redirect hay HTTP/2 multiplexing, các phép trừ có thể không phản ánh một pha vật lý tách biệt.

### `--connect-timeout` và `--max-time` khác nhau

```bash
curl --connect-timeout 1 --max-time 3 \
  'https://api.example.test/orders/42'
```

- `--connect-timeout 1` giới hạn **connection phase** theo semantics curl; với HTTPS pha đó thường bao gồm DNS, thiết lập transport và handshake bảo mật cần thiết.
- `--max-time 3` giới hạn thời gian của **transfer**. Nó rộng hơn connect timeout và bao gồm việc chờ response/tải body trong phạm vi transfer.
- `curl` thường trả exit code **28** khi chạm timeout; đó là **mã lỗi công cụ**, **không phải HTTP status 28**.
- Khi dùng `--retry`, phải xem semantics của `--max-time` theo từng attempt/transfer và cơ chế `--retry-max-time`; đừng tự suy rằng tổng nhiều retry chắc chắn dừng trong đúng 3 giây.

Chỉ tăng `--connect-timeout` không giúp response chậm nếu connect đã thành công. Ngược lại, nếu DNS/chặng TLS chậm hơn một giây, `--connect-timeout 1` có thể cắt request trước khi server nhận HTTP request.

### Đo first byte so với tải hết body

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' \
  'https://api.example.test/export/large'
```

Nếu TTFB ~0,2 giây nhưng total ~8 giây, phần chậm có thể là **download/body streaming**. Nếu TTFB ~7,8 giây và total ~8 giây, hãy ưu tiên điều tra **xử lý trước khi gửi response** (gateway queue, upstream, DB), nhưng vẫn kiểm tra upload và transport.

### Giới hạn tốc độ/idle khác total timeout

`curl` hỗ trợ các tùy chọn low-speed như `--speed-limit` và `--speed-time` để phát hiện transfer quá chậm trong một khoảng thời gian, khác **`--max-time`**. Một stream có dữ liệu nhỏ xuất hiện định kỳ vẫn có thể kéo dài lâu nếu không có total deadline.

## 12. Thực hành quan sát với HTTP/1.1, HTTP/2 và proxy

Dùng hai lần gọi nối tiếp có thể giúp so sánh, nhưng cần diễn giải kết quả cẩn thận:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP1 total=%{time_total}s\n' \
  'https://api.example.test/orders/42'

curl --http2 --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP2 total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

Hai lệnh trên **không phải phép thử kiểm soát hoàn hảo**: DNS cache, TLS resumption, thay đổi tải server và khác biệt connection reuse có thể khiến lần thứ hai nhanh hơn hoặc chậm hơn. `--http2` còn phụ thuộc build curl, ALPN và khả năng server; hãy kiểm tra giao thức **thực sự được thương lượng**, không chỉ cờ đã yêu cầu.

Để log giao thức và chi tiết kết nối có thể dùng:

```bash
curl --verbose \
  'https://api.example.test/orders/42'
```

Verbose có thể ghi hostname, proxy, kết nối, chứng chỉ, ALPN và response headers tùy phiên bản/cấu hình. Tránh đưa trace chứa `Authorization`, cookie, token URL hoặc dữ liệu cá nhân vào báo cáo công khai.

### HTTP/2 có thể tái sử dụng một kết nối

Một client HTTP/2 gửi nhiều request đồng thời trên một connection có thể không xuất hiện một TLS handshake riêng cho từng request. Điều này không có nghĩa “TLS không được sử dụng”: connection đã được bảo vệ từ trước.

### Khi có proxy, đo lại theo topology

Nếu sử dụng forward proxy, một phép đo có thể gồm:

```text
Client
  ├─ DNS/Connect tới proxy (tùy cấu hình)
  ├─ CONNECT tunnel tới origin
  ├─ TLS tới origin qua tunnel
  └─ HTTP request/response
```

Có proxy thực hiện DNS cho origin, có cấu hình client tự phân giải; cách đo và các mã lỗi thay đổi. Với reverse proxy/API gateway, người dùng có thể đã kết nối tốt tới gateway nhưng gateway gặp DNS/connect/TLS timeout khi gọi backend. Khi đó người dùng có thể nhận **`502` hoặc `504`** từ gateway dù pha connect ở client rất nhanh.

## 13. Trình duyệt: dùng Network và Resource Timing

Trong Chrome/Edge/Firefox, **Developer Tools → Network** thường hiển thị một waterfall gồm các khoảng như Queueing/Stalled, DNS, Initial connection, SSL, Request sent, Waiting (TTFB), Content Download. Tên metric và cách tính có thể khác nhau giữa trình duyệt và phiên bản.

Khi điều tra:

1. Xác định **URL thật**, method, status cuối và có redirect không.
2. Xem request có bị **blocked/queued** trước DNS không.
3. Kiểm tra có phát sinh **DNS lookup** và **connection** mới không; nếu không, có thể cache/reuse.
4. Nếu TLS chậm/lỗi, kiểm tra chứng chỉ, SNI, proxy, ALPN, handshake và network.
5. Xem **Waiting/TTFB** so với **Content Download** để tách server wait và tải body.
6. Xem response `Content-Type` trước khi parse JSON; nếu redirect tới trang đăng nhập HTML, lỗi JSON parser không chứng minh mạng bị timeout.

### PerformanceResourceTiming

JavaScript trong trình duyệt có thể truy vấn các mốc thời gian (khi trình duyệt cung cấp đủ quyền quan sát):

```javascript
const url = "/api/orders/42";
const response = await fetch(url);
const body = await response.text();

const entries = performance.getEntriesByName(
  new URL(url, location.href).href,
  "resource"
);
const timing = entries.at(-1);

if (timing) {
  console.log({
    durationMs: timing.duration,
    dnsMs: timing.domainLookupEnd - timing.domainLookupStart,
    connectMs: timing.connectEnd - timing.connectStart,
    responseWaitMs: timing.responseStart - timing.requestStart,
    downloadMs: timing.responseEnd - timing.responseStart,
    nextHopProtocol: timing.nextHopProtocol
  });
}

console.log(response.status, body.length);
```

**Các mốc này không phải lúc nào cũng có đầy đủ hoặc diễn giải như một lần DNS/TCP/TLS mới**:

- Kết nối tái sử dụng, bộ nhớ cache, service worker hoặc cơ chế preload có thể khiến một số khoảng bằng 0 hoặc không hiện ra.
- Với tài nguyên **cross-origin**, trình duyệt có thể hạn chế timing chi tiết trừ khi server cung cấp `Timing-Allow-Origin` phù hợp.
- Quyền riêng tư, độ chính xác timer và policy của browser có thể làm tròn/che metric.
- `body.length` đếm UTF-16 code unit của JavaScript string, không phải số byte của response trên mạng.
- `responseStart - requestStart` không chỉ là CPU time của server: nó có thể gồm thời gian truyền request, mạng, proxy, queue và xử lý.

### Header `Server-Timing` hỗ trợ phân tích

Một server có thể gửi:

```http
Server-Timing: app;dur=120, db;dur=45
```

Đây là telemetry tùy chọn **do server công bố**, không phải các giai đoạn DNS/TCP/TLS được browser tự tính từ header. Nếu có thể truy cập theo policy, nó giúp phân tích latency phía server. Không mặc định mọi server đều trả `Server-Timing`, và không đưa chi tiết nội bộ nhạy cảm không cần thiết vào header công khai.

## 14. Java 11 HttpClient: timeout nào thực sự có sẵn?

Java `java.net.http.HttpClient` là ví dụ tốt để thấy **sự khác nhau giữa API timeout của thư viện và mọi pha mạng**.

| API Java | Phạm vi liên quan | Điều không nên giả định |
|---|---|---|
| `HttpClient.Builder.connectTimeout(Duration)` | Timeout để thiết lập **kết nối mới** theo semantics của Java HttpClient | Không phải giới hạn toàn request, không áp dụng y nguyên cho connection reused |
| `HttpRequest.Builder.timeout(Duration)` | Giới hạn thời gian xử lý **một HTTP request** theo semantics của API | Không phải deadline chung cho nhiều retry/redirect ở tầng ứng dụng |
| `HttpConnectTimeoutException` | Timeout khi thiết lập kết nối | Không phải DNS-specific exception phổ quát |
| `HttpTimeoutException` | Request timeout theo Java HttpClient | Không bảo đảm server đã hủy tác dụng phụ |
| `SSLHandshakeException` | TLS handshake thất bại | Không phải mọi handshake failure đều là timeout |
| `IOException`/cause chain | Kết nối bị đóng, DNS/network hoặc stream lỗi | Không được ép mọi IOException thành HTTP `504` |

API Java 11 chuẩn **không có các builder setter công khai riêng** cho tất cả pha: `dnsTimeout`, `tlsHandshakeTimeout`, `firstByteTimeout`, `readIdleTimeout`. Một số pha được giám sát bởi timeout chung/connection timeout theo cách triển khai, nhưng ứng dụng **không nên tự gán semantics mà API không công bố**.

### Ví dụ gọi GET với giới hạn connect và request

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class HttpTimeoutPhasesExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            System.out.println(
                "HTTP status = " + response.statusCode()
            );
            System.out.println(
                "Response bytes = " + response.body().length
            );
        } catch (HttpConnectTimeoutException e) {
            System.err.println(
                "Connection establishment timed out: " +
                e.getMessage()
            );
        } catch (HttpTimeoutException e) {
            System.err.println(
                "HTTP request timed out: " + e.getMessage()
            );
        } catch (SSLHandshakeException e) {
            System.err.println(
                "TLS handshake failed: " + e.getMessage()
            );
        } catch (IOException e) {
            System.err.println(
                "I/O/DNS/connection error: " + e.getMessage()
            );
        }
    }
}
```

Mã dùng Java 11+ và endpoint minh họa `api.example.test`, không phải dịch vụ thực tế. Để thử trong mạng của bạn, thay URI bằng host hợp lệ. Việc `send` ném exception cũng có thể xảy ra do nguyên nhân mạng mà lớp/cause bên dưới cần được log an toàn.

**Lưu ý quan trọng:**

- `HttpConnectTimeoutException` là **subclass** của `HttpTimeoutException`, nên đặt `catch` cụ thể trước.
- `BodyHandlers.ofByteArray()` thu body vào bộ nhớ và phù hợp response nhỏ; với file lớn nên dùng streaming và giới hạn tài nguyên.
- Thông số `timeout(Duration.ofSeconds(3))` dành cho **request này**, không tự đếm thời gian một chuỗi retry do ứng dụng tự viết.
- Nếu dùng `BodyHandlers.ofInputStream()`, phương thức `send` có thể trả về khi input stream còn phải đọc; **deadline đọc stream bên ngoài** vẫn cần được quản lý.
- `SSLHandshakeException` có thể phản ánh certificate/trust/protocol mismatch; tăng thời gian chờ thường **không sửa được** các lỗi cấu hình này.
- Trên request tái dùng connection, `connectTimeout` không có lý do phải chạy như khi mở connection mới.
- Để biết **DNS, TCP, TLS, response** mỗi pha mất bao nhiêu, cần phép đo bổ sung ở tầng client/network/proxy; `HttpClient` không trả sẵn toàn bộ breakdown đó.

### Chặn kết quả muộn bằng deadline tổng

Nếu ứng dụng có cả thao tác A rồi B, mỗi request 3 giây, tổng có thể vượt 3 giây. Cách tiếp cận:

```java
import java.time.Duration;

long started = System.nanoTime();
long budgetNanos = Duration.ofSeconds(3).toNanos();

// Trước mỗi request tiếp theo:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new IllegalStateException("Deadline exceeded");
}

Duration nextRequestTimeout = Duration.ofNanos(remaining);
// Đặt request.timeout(nextRequestTimeout) trong builder của attempt sau.
```

Cách này minh họa **deadline chia sẻ**. Để bảo vệ thêm, mỗi pha vẫn cần giới hạn cục bộ và margin; không để phần đọc body bằng stream, parse nặng, backoff hoặc công việc downstream chạy vượt tổng ngân sách.

## 15. TLS và DNS lỗi không phải HTTP response: cách log và xử lý

Nên ghi **loại thất bại** thay vì gom tất cả thành chuỗi “HTTP 500”. Một cấu trúc log/metric hữu ích:

```text
operation=loadOrder
url_path=/orders/{id}
attempt=1
http_version=HTTP_2
stage=tls_handshake
error_kind=certificate_validation_failed
elapsed_ms=182
http_status=none
request_id=...
```

Ở đây `http_status=none` là **giá trị minh họa của hệ thống logging**, không phải header/status HTTP thực. Nếu lỗi diễn ra trước khi nhận response, có thể **không có status code nào** để ghi.

### Tách timeout, failure nhanh và lỗi nghiệp vụ

| Lỗi | Hướng chẩn đoán | Có nên retry nguyên request? |
|---|---|---|
| DNS timeout tạm | Resolver, network, DNS cache, giới hạn lookup | Có thể khi còn budget và theo chính sách |
| NXDOMAIN do hostname sai | URL/cấu hình DNS | Thường không; sửa hostname |
| Connection refused | Service/port/firewall hoặc readiness | Retry giới hạn có thể hữu ích nếu tạm |
| Connect timeout | IP/route/firewall/packet loss | Có thể thử địa chỉ khác/retry có kiểm soát |
| Certificate hostname mismatch | URL/certificate/SNI | Không; sửa cấu hình |
| TLS handshake timeout | RTT/packet loss/proxy/server TLS | Có thể sau khi xác định tính tạm thời |
| HTTP `401`/`403` | Authentication/authorization | Không retry mù |
| HTTP `429` | Rate limit | Tôn trọng `Retry-After` và quota |
| HTTP `504` | Gateway không nhận upstream đúng hạn | Tính idempotency/ambiguous outcome |
| HTTP `400` | Input sai cú pháp | Không tự retry body y nguyên |

**Không retry vô hạn** chỉ vì lỗi không có HTTP status. Retry có thể gây tải thêm đúng lúc hệ thống đang bão hòa. Ưu tiên **bounded attempts**, backoff có jitter, remaining deadline và chính sách idempotency.

### Đừng log bí mật khi debug

Để chẩn đoán timing, thường chỉ cần hostname được phép log, route template, attempt, phase, elapsed, response status và exception class/cause đã lọc. Không cần ghi đầy đủ token trong query, `Authorization`, cookie, response body nhạy cảm hoặc private key.

## 16. Retry và redirect: pha kết nối có thể xuất hiện nhiều lần

Ví dụ một request được redirect:

```http
GET /downloads/report-42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/reports/42
```

Client có thể phải:

```text
api.example.test:
    DNS → connect → TLS → GET → 302

files.example.test:
    DNS → connect → TLS → GET → 200 + download
```

Nếu hai host không chia sẻ connection phù hợp, phần DNS/connect/TLS **có thể lặp lại**. Vì vậy tổng thời gian của thao tác không chỉ là “thời gian server cuối xử lý”. Retry cũng có thể phát sinh kết nối mới, nhất là khi connection cũ đã lỗi.

### Retry phải nằm trong ngân sách chung

Ví dụ:

```text
Total budget: 3000 ms
Attempt 1:
  DNS/TCP/TLS = 600 ms
  response wait timeout = 1400 ms
  elapsed = 2000 ms
Backoff: 300 ms
Remaining = 700 ms
Attempt 2:
  chỉ được dùng <=700 ms, trừ margin xử lý cuối
```

Không cấp lại “DNS 500 ms + connect 1 s + response 2 s” cho attempt hai khi tổng deadline chỉ còn 700 ms.

### Timeout POST có thể để lại kết quả không xác định

Nếu `POST /payments` bị timeout khi chờ response, server có thể đã ghi nhận khoản thanh toán. Không tự coi local timeout là thất bại nghiệp vụ để gửi lại. Cần **idempotency key được server hỗ trợ, truy vấn trạng thái hoặc cơ chế đối soát** theo contract.

Đối với `GET`/`HEAD` có ngữ nghĩa idempotent, retry có thể hợp lý hơn khi lỗi tạm và còn ngân sách. Nhưng vẫn cần kiểm soát rate, jitter và status; **idempotence không có nghĩa retry vô hạn là tốt**.

## 17. Timeout và lỗi ở gateway khác lỗi ở client

Một hệ thống nhiều hop có thể là:

```text
Browser --HTTPS--> API Gateway --HTTPS--> Orders service --TCP--> DB
  │                  │                 │
  │                  ├─ DNS/backend connect timeout
  │                  ├─ TLS to upstream timeout
  │                  └─ response upstream timeout
  │
  └─ Chỉ thấy response `502`/`504` hoặc lỗi kết nối tới gateway
```

Nếu browser nhận `504 Gateway Timeout`:

- DNS/connect/TLS từ browser tới gateway **có thể hoàn toàn bình thường**.
- Gateway có thể gặp DNS/connect/TLS timeout khi gọi upstream.
- Hoặc gateway kết nối tới upstream thành công nhưng chờ **response headers/body** quá lâu.
- Không thể suy chính xác pha bị lỗi chỉ từ `504`. Cần log/tracing **ở gateway**.

### Deadline giữa các hop

Nếu browser có deadline 3 giây, gateway nhận request sau 400 ms và tốn 200 ms để xác thực/route, budget còn ~2.400 ms trước khi trừ margin. Gateway không nên cho Orders timeout 10 giây rồi giữ công việc sau khi caller đã bỏ chờ.

HTTP không có một **header deadline phổ quát bắt buộc** cho mọi REST API. Nội bộ có thể thỏa thuận một header remaining-budget, ví dụ `X-Request-Timeout-Ms: 2400`, nhưng phải **thực thi theo code/policy**, không chỉ truyền qua header. Service phải đặt giới hạn cục bộ và không tin thời gian tùy ý do client Internet khai báo.

### Cancellation là best effort

Khi client hủy request, việc hủy có thể lan đến gateway, HTTP stream, server và downstream tùy công nghệ. **Không có bảo đảm** server đã dừng DB query hoặc rollback transaction. Khi thiết kế thao tác có tác dụng phụ, phải giữ idempotency và khả năng đối chiếu kết quả.

## 18. Kiểm thử và tìm nguyên nhân theo từng pha

Để phân biệt lỗi, thực hiện có kiểm soát trên môi trường test:

| Kịch bản kiểm thử | Cần kiểm chứng |
|---|---|
| Hostname không tồn tại | Phân loại lỗi DNS, không gán thành HTTP `404` |
| DNS resolver chậm | Lookup timeout/overall deadline và log pha DNS |
| TCP port từ chối | Connect failure nhanh khác connect timeout |
| TCP packet bị drop | Hành vi connect timeout theo cấu hình |
| Certificate hostname sai | TLS validation failure, không retry liên tục |
| TLS endpoint không hoàn thành handshake | TLS/connection phase timeout |
| Server chờ 2 giây trước headers | Response wait/TTFB metric tăng |
| Server gửi headers sớm nhưng stream body chậm | Body read/idle/total timeout, không chỉ header timeout |
| Response JSON được gzip | Body đọc/giải nén đúng, giới hạn byte sau giải nén |
| Redirect sang host mới | DNS/TCP/TLS phát sinh lại, dùng cùng deadline |
| Retry một lần sau timeout | Backoff và attempt sau dùng remaining budget |
| Proxy/gateway upstream timeout | Browser nhận status `504` nhưng client connect có thể nhanh |

**Không cố tình gây mất mạng, drop packet hoặc bắn nhiều request tới dịch vụ production** nếu không được phép. Dùng môi trường phát triển/test, fake server, proxy thử nghiệm hoặc network emulation được kiểm soát.

### Quy trình debug theo thứ tự

1. **Có HTTP response thật không?** Nếu không, đọc exception DNS/connect/TLS/timeout trước khi phân tích status.
2. **Thao tác nào chậm nhất?** Dùng `curl -w`/DevTools/trace để phân biệt DNS, connect, TLS, TTFB và body download.
3. **Có kết nối mới không?** Kiểm tra reuse, pool wait, HTTP version, proxy và redirect.
4. **Chậm ở hop nào?** Nếu có gateway, so sánh client timing với gateway/upstream timing.
5. **Có request body lớn không?** Kiểm tra upload time, `Expect: 100-continue`, flow control và backpressure.
6. **Response có được nhận đủ không?** Một status `200` sớm không đảm bảo body hoàn chỉnh.
7. **Timeout nào thực sự kích hoạt?** Phân biệt connect timeout, request timeout, read idle, gateway timeout và overall deadline.
8. **Retry có an toàn và còn thời gian không?** Dựa vào method, idempotency semantics, quota, `Retry-After` và remaining budget.
9. **Sửa đúng nguyên nhân:** DNS/resolver, network/firewall, certificate/proxy, server queue/DB hoặc kích thước response — không tăng mọi timeout cùng lúc.

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Gọi mọi lỗi mạng là “HTTP 504” | Nhiều lỗi xảy ra trước HTTP response | Ghi exception stage và có/không có status |
| Dùng connect timeout để giới hạn TTFB | Connect đã xong trước khi chờ response | Có deadline request/response phù hợp |
| Cộng `time_namelookup + time_connect + time_total` | Metric tích lũy, đếm nhiều lần | Dùng chênh lệch mốc đúng ngữ cảnh |
| Cho rằng 0 ms DNS nghĩa DNS hỏng | Cache/reuse có thể bỏ lookup | Xác nhận connection reuse và cache |
| Cho rằng TLS thất bại là do chờ ngắn | Certificate/hostname/cipher có thể sai | Kiểm tra nguyên nhân TLS |
| Tắt certificate verification để “sửa timeout” | Mất xác thực máy chủ | Sửa chứng chỉ, trust store hoặc URL |
| Gửi lại POST sau timeout không kiểm tra | Server có thể đã commit | Idempotency/tra cứu kết quả |
| Chỉ đo tới response headers | Bỏ qua body download và parse | Đo tới kết quả ứng dụng sử dụng được |
| Đặt per-hop timeout 3 giây ở mỗi service | Tổng có thể vượt deadline người dùng | Truyền remaining deadline có giới hạn |
| Cấp lại nguyên timeout sau redirect/retry | Tổng thời gian vượt budget | Một deadline chung |
| Tăng timeout mà không đo các pha | Che lỗi DNS/network/DB/queue | Dùng timing và tracing |
| Coi HTTP/3 cũng có TCP handshake | HTTP/3 chạy trên QUIC | Đo theo protocol thực |
| Đánh đồng `408` và `504` | Server chưa nhận request vs gateway chờ upstream | Đọc semantics từng status |
| Coi read idle timeout là total timeout | Stream vẫn có thể gửi một ít byte mãi | Kết hợp overall deadline |

## 20. Bài tập tự kiểm tra

**Câu 1.** DNS lookup mất 2 giây, TCP/TLS/server mỗi bước đều nhanh. Cấu hình `read timeout=500ms` có nhất thiết cắt được lookup chậm không?

**Đáp án:** Không. Read timeout có semantics riêng và không mặc định bao trùm DNS. Cần giới hạn pha lookup/kết nối theo thư viện và **overall deadline**.

**Câu 2.** Server trả `404 Not Found` có nghĩa DNS không tìm thấy hostname?

**Đáp án:** Không. `404` là HTTP response từ server sau khi đã giao tiếp ở tầng HTTP; lỗi DNS xảy ra trước đó và thường không có HTTP status.

**Câu 3.** TCP kết nối thành công nhưng HTTPS báo certificate hostname mismatch. Tăng connect timeout có giải quyết không?

**Đáp án:** Không. Đây là lỗi xác minh danh tính trong TLS. Cần sửa hostname/certificate/SNI hoặc cấu hình trust hợp lệ.

**Câu 4.** `curl` báo `time_namelookup=0.04`, `time_connect=0.13`, `time_appconnect=0.25` giây. Có nên cộng ra tổng 0,42 giây không?

**Đáp án:** Không. Đây là mốc tích lũy. Với kết nối HTTPS mới điển hình, ước tính DNS ~0,04s, TCP ~0,09s, TLS ~0,12s; kết thúc TLS ở ~0,25s.

**Câu 5.** TTFB = 0,2 giây, tổng thời gian tải response = 8 giây. Phần nào cần điều tra?

**Đáp án:** Chủ yếu là **đọc response body/streaming**, băng thông, flow control, body size và network; không mặc định kết luận server xử lý 8 giây.

**Câu 6.** Client timeout khi chờ response của `POST /orders`. Có chứng minh server không tạo đơn không?

**Đáp án:** Không. Server có thể đã commit nhưng response bị mất. Cần idempotency/tra cứu trạng thái trước khi retry tác dụng phụ.

**Câu 7.** Vì sao `HttpClient.connectTimeout` không giúp khi connection HTTP/2 đã được tái sử dụng?

**Đáp án:** Không có lần thiết lập kết nối mới cho stream ấy; cần request/response timeout hoặc deadline chung để giới hạn thời gian chờ kết quả.

**Câu 8.** HTTP/3 có sử dụng TCP handshake rồi TLS handshake độc lập như HTTP/1.1 không?

**Đáp án:** Không. HTTP/3 chạy trên QUIC/UDP với TLS 1.3 tích hợp vào quá trình thiết lập kết nối.

**Câu 9.** Browser nhận `504` nhưng DevTools cho thấy TCP/TLS rất nhanh. Có mâu thuẫn không?

**Đáp án:** Không. Browser có thể kết nối nhanh tới **gateway**, còn gateway bị timeout khi gọi upstream.

**Câu 10.** Client có overall budget 3 giây. Sau redirect đã dùng 2,8 giây. Có được cấp connect timeout 1 giây cho host mới không?

**Đáp án:** Không nếu muốn giữ deadline 3 giây. Chỉ còn khoảng 200 ms trước margin; thường nên dừng nếu không đủ ngân sách.

**Câu 11.** Read idle timeout 1 giây có bảo đảm download hoàn tất sau tối đa 1 giây không?

**Đáp án:** Không. Server có thể đều đặn gửi dữ liệu trước mỗi lần hết 1 giây mà tổng download kéo dài rất lâu. Cần thêm deadline khi nghiệp vụ yêu cầu hoàn tất.

**Câu 12.** `curl` exit code 28 có phải HTTP status code không?

**Đáp án:** Không. Đây là mã lỗi timeout của curl, có thể xảy ra trước khi có HTTP response.

**Câu 13.** Vì sao không thể lấy `responseStart - requestStart` trong trình duyệt làm thời gian DB query chính xác?

**Đáp án:** Khoảng đó còn bao gồm network, proxy, upload/queue và những phần xử lý khác. Cần server-side metrics/tracing để biết DB query duration.

**Câu 14.** TLS thành công có nghĩa response chắc chắn là JSON đúng schema?

**Đáp án:** Không. TLS bảo vệ kênh, không đảm bảo status, media type hoặc nghiệp vụ. Vẫn phải kiểm tra status, `Content-Type` và parse/validate body.

## Ghi nhớ

- **DNS lookup** trả lời câu hỏi hostname được phân giải chưa; **connect** thiết lập transport; **TLS handshake** thiết lập kênh bảo mật/xác thực; **response wait** chờ phản hồi HTTP. Đây là các giai đoạn **khác nhau**.
- Một lỗi trước HTTP response thường **không có status code**. `408` và `504` là những response cụ thể của server/gateway, không phải tên chung cho mọi timeout.
- `curl`, DevTools và Java HttpClient đo/cấu hình theo **semantics riêng**. Đặc biệt các mốc `time_*` của curl là **tích lũy**, không cộng thẳng.
- Connection reuse, HTTP/2 multiplexing và HTTP/3 QUIC làm timeline thay đổi. DNS/TCP/TLS có thể không xuất hiện với mỗi request.
- **Connect timeout**, **TLS/response timeout**, **read idle timeout** và **overall deadline** không thay thế nhau. Dùng deadline chung qua retry/redirect/nhiều hop.
- Timeout hoặc hủy request **không chứng minh server chưa xử lý**. Retry có giới hạn và phải xét idempotency.
- Debug đúng tầng: **DNS/resolver → transport → TLS → gateway/server wait → body download/parse**, kết hợp client timing và tracing server.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: 408, 502, 503, 504, request/response](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 8305 — Happy Eyeballs Version 2](https://www.rfc-editor.org/rfc/rfc8305.html)
- [curl — Everything curl: timeouts](https://everything.curl.dev/usingcurl/timeouts.html)
- [curl — manpage: --connect-timeout, --max-time và --write-out](https://curl.se/docs/manpage.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Server-Timing header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Server-Timing)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
