# Thời gian chờ đọc, thời gian không hoạt động và hạn hoàn tất toàn bộ

Một ứng dụng gọi API và nhận được `HTTP/1.1 200 OK` sau 200 ms. Nhưng body JSON dài 10 MB tiếp tục truyền rất chậm; cứ mỗi 900 ms lại có một ít byte. Nếu client chỉ đặt **thời gian chờ đọc 1 giây**, kết nối có thể không bao giờ bị coi là “im lặng”, dù người dùng đã chờ 30 giây mà vẫn chưa có dữ liệu hoàn chỉnh. Ngược lại, nếu client đặt **hạn hoàn tất 3 giây**, toàn thao tác phải dừng chờ khi hết ngân sách, kể cả luồng vẫn đang tiến triển.

Đây là khác biệt cốt lõi của bài **“Thời gian chờ đọc, thời gian không hoạt động và hạn hoàn tất toàn bộ”**, thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ URL, method, status, headers và body cho tới HTTP/1.1, HTTP/2, HTTP/3, kết nối và lỗi truyền tải, chúng ta sẽ phân biệt **read timeout**, **read idle timeout**, **response timeout** và **overall completion deadline**; hiểu cơ chế đọc stream, backpressure, kết nối chậm, retry và cancellation; thực hành đo bằng Java, JavaScript và `curl`.

## 1. Ba khái niệm thường bị gọi chung là “timeout”

Ba cấu hình dưới đây không tương đương:

| Khái niệm | Hỏi điều gì? | Thường đo từ đâu tới đâu? | Có thể bị luồng nhỏ giọt kéo dài? |
|---|---|---|---|
| **Read timeout** của một lệnh đọc | Lệnh `read()` đang chặn có nhận được dữ liệu trong khoảng cho phép không? | Từ lúc gọi một thao tác đọc chặn tới khi có dữ liệu, EOF hoặc lỗi, tùy API | **Có**, nếu mỗi lần đọc đều được thỏa mãn đúng hạn |
| **Read idle timeout** | Luồng nhận đã im lặng quá lâu chưa? | Khoảng không có **tiến triển đọc** được định nghĩa bởi thư viện/proxy | **Có**, khi byte vẫn đến đều |
| **Overall completion deadline** | Toàn thao tác đã hoàn tất đúng hạn chưa? | Từ khi bắt đầu công việc logic tới khi nhận/parse đủ kết quả cần dùng | **Không**, nếu deadline được thực thi đúng |

Ngoài ra còn những mốc khác:

- **Connect timeout:** giới hạn thiết lập kết nối mới; không thay thế read timeout.
- **TLS handshake timeout:** giới hạn việc thiết lập kênh bảo mật; không tự bao trùm body.
- **Response/header timeout:** chờ response status/headers hoặc first byte theo semantics của từng client.
- **Write/upload timeout:** giới hạn gửi request body hoặc tình trạng không thể ghi lên transport.
- **Connection idle/keep-alive timeout:** đóng kết nối không hoạt động *giữa các request*; khác read idle của một response đang truyền.
- **Application/session idle timeout:** giới hạn thời gian người dùng/phiên không hoạt động; không phải giới hạn byte trên HTTP stream.

**Không dựa vào tên setting đơn thuần.** Trong từng thư viện, “read timeout”, “socket timeout”, “request timeout”, “response timeout” và “idle timeout” có thể có mốc bắt đầu/kết thúc khác nhau. Luôn đọc tài liệu hoặc kiểm thử hành vi thực tế của client, gateway và server đang dùng.

## 2. Một vòng đời request: nhận header chưa có nghĩa nhận xong body

Ví dụ client thực hiện:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả response có body:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 36

{"id":42,"status":"READY","ok":true}
```

Trong ví dụ trên, `Content-Length: 36` tương ứng với 36 byte ASCII của JSON body minh họa. Nhưng ngay cả khi client đã đọc được status và `Content-Length`, nó vẫn phải **nhận đủ byte body** mới có thể parse và dùng JSON đáng tin cậy.

Sơ đồ:

```mermaid
flowchart TD
    A["Bắt đầu thao tác HTTP"] --> B["DNS / connect / TLS nếu cần"]
    B --> C["Gửi request headers và body"]
    C --> D["Chờ response status / headers"]
    D --> E{"Response có body?"}
    E -->|Không: HEAD / 204 / 304| F["Xử lý theo status, không parse body"]
    E -->|Có| G["Đọc từng phần dữ liệu / stream"]
    G --> H{"Đã hoàn tất body theo framing?"}
    H -->|Chưa| I{"Read idle hoặc total deadline hết?"}
    I -->|Không| G
    I -->|Có| J["Abort / báo lỗi / giải phóng tài nguyên"]
    H -->|Rồi| K["Decode, parse, validate"]
    K --> L{"Còn trong overall deadline?"}
    L -->|Có| M["Trả kết quả cho ứng dụng"]
    L -->|Không| J
```

Điểm kết thúc cần được **định nghĩa theo nghiệp vụ**. Với API trả JSON nhỏ, thường là **đã nhận đủ body, parse và validate**. Với download file, có thể là **đã lưu đủ file và xác minh integrity**. Với SSE liên tục, “đọc hết body” không phải tiêu chí phù hợp; xem phần streaming.

## 3. Read timeout của một thao tác đọc chặn

Trong mô hình I/O chặn (*blocking I/O*), chương trình có thể thực hiện:

```text
while true:
    n = input.read(buffer)   // Có thể đứng chờ byte tiếp theo.
    if n == EOF:
        break
    process(buffer[0:n])
```

Một **socket read timeout** thường đặt giới hạn cho **mỗi lần gọi đọc bị chặn**, chứ không phải đồng hồ đếm từ lúc bắt đầu tải đến lúc nhận hết file.

Ví dụ:

```text
t = 0.0s: gọi read(), chờ
t = 0.9s: đọc được 1 byte → thành công
t = 0.9s: gọi read() tiếp
t = 1.8s: đọc được 1 byte → thành công
t = 1.8s: gọi read() tiếp
t = 2.7s: đọc được 1 byte → thành công
...
```

Nếu mỗi lần đọc cho phép chờ tối đa 1 giây, các thao tác trên đều thành công mặc dù quá trình nhận body đã kéo dài **nhiều giây**.

Trong Java socket cổ điển, `Socket.setSoTimeout(milliseconds)` thiết lập giới hạn cho **blocking read trên input stream của socket**; khi hết hạn có thể ném `SocketTimeoutException`, và việc timeout này không mặc nhiên đóng socket. Nhưng không nên suy ra HTTP client/framework hiện đại cung cấp một setter y hệt hoặc quản lý kết nối sau timeout giống nhau.

### Read timeout không bảo đảm tiến độ tối thiểu

Một read trả về **1 byte** có thể được coi là đã có tiến triển, dù API đang chờ 5 MB. Vì vậy chỉ có `read timeout = 1s` không tạo ra cam kết “tải xong trong 1s” hoặc “tốc độ ít nhất 5 MB/s”.

Một số thư viện hỗ trợ **minimum transfer rate / low-speed limit** để phát hiện tiến độ quá chậm; cơ chế này khác timeout thuần theo khoảng im lặng.

### Timeout khi đọc không có nghĩa HTTP status 408

Nếu **client** đợi byte response và hết read timeout, nó thường nhận **exception ở client**. Mã `408 Request Timeout` là một **HTTP response do server tạo** trong những điều kiện nhất định khi chưa nhận được request đầy đủ. Hai tín hiệu thuộc những tầng khác nhau.

## 4. Read idle timeout: đếm khoảng không có tiến triển

**Read idle timeout** đo **khoảng thời gian luồng đầu vào không có hoạt động được coi là tiến triển**. Khái niệm này phổ biến ở HTTP client bất đồng bộ, reverse proxy, gateway và streaming.

Ví dụ thiết lập **read idle = 2 giây**:

```text
t = 0.0s: nhận được 4 KB
t = 1.0s: nhận được 4 KB → reset idle timer
t = 2.7s: nhận được 4 KB → reset idle timer
t = 4.8s: chưa có byte mới trong 2.1s → idle timeout
```

Ở ví dụ trên, total elapsed hơn 4 giây nhưng lý do abort không phải “total quá 4 giây”; là **khoảng im lặng 2,1 giây** tính từ lần nhận dữ liệu gần nhất.

### “Hoạt động” nghĩa là gì?

Phải đọc đúng định nghĩa của từng công cụ:

- Có hệ thống reset timer khi **đọc được byte từ socket**.
- Có hệ thống reset timer khi **nhận một data frame**, **message hoàn chỉnh**, hoặc event của luồng.
- Có proxy đo khoảng **giữa hai thao tác đọc/ghi** tới upstream/downstream.
- Có ứng dụng đặt idle timer theo **message nghiệp vụ**, bỏ qua heartbeat/ping.

Nếu hệ thống chỉ nhận **heartbeat** mỗi 10 giây, connection-level idle có thể luôn được reset; nhưng điều đó **không chứng minh** ứng dụng đã nhận dữ liệu nghiệp vụ mới.

### Read idle khác keep-alive idle

| Loại idle | Đang có response body? | Vai trò |
|---|---|---|
| **Read idle khi response đang truyền** | Có | Phát hiện luồng response không còn byte/tiến triển |
| **Write idle khi upload/response đang gửi** | Có thể | Phát hiện không thể ghi ra mạng đủ lâu |
| **HTTP keep-alive/connection idle** | Thường không có request đang active trên connection | Quản lý vòng đời kết nối nhàn rỗi giữa các request |
| **Session inactivity timeout** | Không bắt buộc liên quan response stream | Quản lý phiên người dùng |
| **Application event idle timeout** | Có thể là stream dài hạn | Phát hiện thiếu event hữu ích theo SLA |

**Không dùng keep-alive timeout 60 giây làm bằng chứng** rằng một response chậm sẽ tự kết thúc sau 60 giây. Ngược lại, đóng connection nhàn rỗi không đồng nghĩa thao tác ứng dụng nhận `504`.

## 5. Overall completion deadline: một mốc không reset vì có byte mới

**Overall deadline** giới hạn thời gian từ lúc bắt đầu **thao tác logic** tới lúc có **kết quả hoàn chỉnh theo hợp đồng**, bao gồm những bước cần thiết:

```text
start operation
  ├─ đợi connection pool
  ├─ DNS, TCP/QUIC, TLS nếu cần
  ├─ upload request
  ├─ chờ response
  ├─ đọc toàn bộ response body cần thiết
  ├─ giải Content-Encoding nếu có
  ├─ parse JSON/XML/byte và validate
  └─ trả dữ liệu cho caller
deadline: operationStart + totalBudget
```

Công thức:

```text
elapsed = monotonicNow - startedAt
remaining = totalBudget - elapsed

if remaining <= 0:
    stop waiting; cancel work if possible
else:
    nextLocalTimeout = min(phaseTimeout, remaining - reserve)
```

**Deadline không được tự reset** khi server vừa gửi một byte mới, một redirect mới xuất hiện hoặc retry bắt đầu.

### Ví dụ ngân sách 5 giây

```text
t=0.0s  bắt đầu GET
t=0.6s  DNS/TLS xong
t=1.0s  nhận headers 200
t=1.8s  nhận chunk A
t=2.6s  nhận chunk B
t=3.4s  nhận chunk C
t=4.2s  nhận chunk D
t=5.0s  body chưa hoàn chỉnh → overall deadline reached
```

Nếu idle timeout là **1,5 giây**, luồng không vi phạm idle: cứ mỗi 0,8 giây có dữ liệu. Nhưng overall deadline **5 giây** vẫn buộc kết thúc chờ.

### Monotonic clock và wall clock

Trong **cùng tiến trình**, dùng clock đo elapsed không bị thay đổi do chỉnh giờ hệ thống:

- Java: `System.nanoTime()` để so sánh khoảng thời gian.
- Trình duyệt: `performance.now()` khi phù hợp runtime.
- Không mặc định `System.currentTimeMillis()` hoặc `Date.now()` là đồng hồ monotonic.

**Không gửi `System.nanoTime()` như một deadline tuyệt đối sang server khác**: mốc monotonic của hai tiến trình/máy không có quy ước chung. Khi truyền deadline liên dịch vụ, dùng hợp đồng **remaining duration** hoặc absolute timestamp có chính sách đồng bộ đồng hồ/clock skew và giới hạn cục bộ.

## 6. Ba kịch bản để phân biệt rõ ba loại timeout

Giả sử response body còn chưa hoàn tất. Client cấu hình:

```text
read idle timeout = 1000 ms
overall deadline  = 3000 ms
```

| Kịch bản | Dòng thời gian nhận byte | Kết quả |
|---|---|---|
| **A. Im lặng ngay sau headers** | `t=0` nhận headers; đến `t=1,1s` vẫn 0 body byte | Idle timeout khoảng 1s nếu timer bắt đầu khi chờ body |
| **B. Nhỏ giọt liên tục** | Body byte ở `0,8s`, `1,6s`, `2,4s`; chưa kết thúc tại `3,0s` | Idle không bị vi phạm; **overall deadline** kết thúc thao tác ở 3s |
| **C. Nhận một burst rồi im lặng** | Nhận 64 KB ở `0,3s`; sau đó không có byte tới `1,4s` | Idle timeout khoảng 1,3s trước deadline tổng |

Cần xác định **timer idle bắt đầu lúc nào**: từ khi gửi request, từ lúc nhận response headers, từ lần đọc body đầu tiên, hay từ lúc một stream handler được đăng ký? Các thư viện và proxy có thể khác nhau; bảng giả sử **read idle của response body bắt đầu sau headers**.

### Vì sao chỉ đặt một loại timeout dễ thất bại?

- Chỉ có overall deadline: có thể chờ một kết nối **đứng im** cho tới sát hạn chung dù nên báo lỗi sớm.
- Chỉ có idle timeout: server gửi từng byte đều đặn thì **người dùng vẫn chờ rất lâu**.
- Chỉ có connect timeout: TCP/TLS có thể thành công rồi response **không đến bao giờ** nếu thiếu giới hạn đọc/chờ kết quả.
- Chỉ có response-header timeout: server gửi headers đúng hạn nhưng **body treo mãi**.

Đối với API trả dữ liệu hữu hạn, thường nên có **cả deadline tổng và giới hạn tình trạng không tiến triển**, phù hợp loại dữ liệu và trải nghiệm người dùng.

## 7. Read timeout khác response/header timeout

Một số client chia hành trình thành:

```text
POST request
  ├─ connect/TLS
  ├─ gửi request body
  ├─ chờ HTTP status + headers    ← response/header timeout
  └─ đọc body từng byte/chunk     ← read idle/stream timeout
```

Nếu server chưa gửi bất kỳ response header nào, một **body read idle timer chỉ chạy sau headers** có thể **không phát hiện giai đoạn chờ đầu tiên**. Khi đó cần response timeout, first-byte timeout hoặc overall deadline.

Ngược lại, nếu server trả headers rất nhanh:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

... body chưa kết thúc ...
```

Response/header timeout đã được thỏa mãn, **không đồng nghĩa** phần đọc body có thể chờ vô hạn. Cần kiểm soát tiến độ đọc.

### TTFB có phải thời gian phản hồi toàn bộ không?

Không. **TTFB** (*time to first byte*) là mốc đến lúc bắt đầu nhận phản hồi theo định nghĩa công cụ đo, thường bao gồm thời gian upload, network, server/proxy queue và xử lý trước response. Nó không phải thời gian tải xong body, càng không phải lúc JSON đã parse xong.

Khi debug, hãy đọc **thời gian đến first byte** và **thời gian đọc body** riêng, nhưng nhớ một số metric là **mốc tích lũy từ đầu**. Đừng cộng các mốc tích lũy như thể chúng là duration độc lập.

## 8. HTTP framing: thế nào là “đã đọc xong body”?

Client không thể tự cho rằng body hoàn tất chỉ vì vừa đọc được một chunk. Nó phải tuân theo quy tắc framing của phiên bản HTTP.

### HTTP/1.1 có `Content-Length`

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 12

hello world!
```

Body `hello world!` có 12 byte ASCII. Nếu kết nối bị đóng sau 6 byte trong khi framing hợp lệ yêu cầu 12 byte, body **chưa hoàn chỉnh**; ứng dụng phải xử lý lỗi truyền tải, không xem dữ liệu một nửa là kết quả thành công.

### HTTP/1.1 với chunked transfer coding

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Đây là biểu diễn để đọc dễ dàng: trên wire, các dòng chunk có dấu kết thúc **CRLF** theo cú pháp HTTP/1.1. Hai chunk dữ liệu lần lượt có 5 và 6 byte; chunk kích thước `0` báo kết thúc. Chỉ nhận chunk đầu `hello` **không** có nghĩa body hoàn tất.

**`Transfer-Encoding: chunked` không phải thuật toán nén** và chỉ thuộc cách framing HTTP/1.1. Trong HTTP/2 và HTTP/3, body được vận chuyển qua frame/stream theo giao thức tương ứng; không sử dụng chunked transfer coding của HTTP/1.1.

### HTTP/2/3: DATA frame không phải JSON document

HTTP/2 và HTTP/3 có cơ chế frame/stream. Một JSON token hoặc ký tự UTF-8 có thể bị chia qua nhiều ranh giới DATA frame; không được parse từng frame như một JSON hoàn chỉnh trừ khi **hợp đồng streaming** có framing dữ liệu riêng.

Kết thúc body phải dựa trên **end-of-stream / framing của HTTP**, không phải kích thước của một lần `read()`. Nếu stream bị reset giữa chừng, client có thể đã nhận status `200` nhưng **không thể coi response content đầy đủ**.

### Trường hợp không có body

Các response như `204 No Content`, `304 Not Modified` và response của method `HEAD` không có message body theo ngữ nghĩa HTTP. Ở đó **không phải** “read timeout chờ JSON tiếp theo”: client cần xử lý status/method, không cố gọi JSON parser để đọc body không tồn tại.

## 9. Content coding và giải nén: nhận đủ byte chưa chắc hoàn tất xử lý

Nếu server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

[byte gzip của JSON]
```

Client cần giải `gzip` (nếu thư viện chưa làm), rồi giải mã JSON và validate dữ liệu. Ngân sách **completion** có thể bao gồm cả **giải nén và parse**, vì chúng tiêu thụ thời gian sau khi body được nhận.

Phân biệt các giới hạn:

| Giới hạn | Bảo vệ điều gì? |
|---|---|
| Transport/read idle timeout | Không có byte/tiến triển trong một khoảng |
| Overall network transfer deadline | Kéo dài toàn quá trình nhận byte |
| Application completion deadline | Kết thúc cả xử lý decode/parse/validate cần thiết |
| Compressed byte limit | Body nén quá lớn |
| Decompressed byte limit | Ngăn dữ liệu nén khuếch đại |
| Parser depth/complexity limit | Ngăn tiêu tốn CPU/RAM ở tầng cú pháp |

Một request nén nhỏ có thể giải ra nhiều gigabyte. Chỉ đặt idle timeout không bảo vệ được trường hợp này; cần **giới hạn byte sau giải nén, độ sâu, thời gian CPU** và chiến lược streaming phù hợp.

`Content-Length`, nếu có và áp dụng trên representation được content-encode, phản ánh byte nội dung ở dạng đã encode; nó **không phải** số byte JSON sau giải nén hoặc số ký tự trong Java `String`.

## 10. Streaming dài hạn: không áp dụng “đọc hết body” theo máy móc

Một số HTTP endpoint được thiết kế **truyền dữ liệu liên tục**: Server-Sent Events (SSE), long-lived event stream, download lớn hoặc video stream. Ở đây cần định nghĩa **thành công theo từng giai đoạn**, thay vì bắt mọi stream kết thúc trong 3 giây.

### SSE và heartbeat

Ví dụ SSE body:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: heartbeat

event: status
data: {"orderId":"O-42","state":"PROCESSING"}

: heartbeat

```

SSE có thể không gửi chunk kết thúc trong thời gian dài vì nó được thiết kế để tiếp tục truyền event. Dòng bắt đầu bằng dấu `:` là comment và có thể dùng như **heartbeat**.

Cần tách:

- **Deadline thiết lập stream:** thời gian tối đa tới khi có kết nối/headers phù hợp.
- **Read idle timeout:** bao lâu không nhận byte/event/heartbeat thì xem stream mất liên lạc.
- **Application progress timeout:** bao lâu không có **event nghiệp vụ hữu ích** thì báo ứng dụng có vấn đề; heartbeat không nhất thiết reset loại timer này.
- **Stream lifetime / renewal policy:** giới hạn tuổi thọ một kết nối streaming nếu cần, khác deadline “phải nhận hết body”.

Ví dụ stream vẫn gửi heartbeat mỗi 10 giây trong 30 phút nhưng trạng thái đơn hàng không thay đổi. **Connection có thể còn sống**, song nghiệp vụ “đơn phải xử lý xong trong 5 phút” có thể đã timeout. Đó là hai cấp giới hạn khác nhau.

### Long polling khác streaming vô tận

Long polling thường giữ request chờ sự kiện trong một khoảng định trước, rồi trả response hoặc chỉ dẫn client gửi request mới. Giới hạn server-held-request, network idle và thời gian toàn **chuỗi polling** cần được thiết kế rõ.

### File download lớn

Với file hàng gigabyte, có thể dùng tổng deadline phù hợp thực tế mạng, **minimum throughput**, read idle, hỗ trợ `Range`/`206 Partial Content` và xác minh `ETag`/`If-Range` trước khi resume. Không nên áp timeout 3 giây vốn dành cho JSON nhỏ lên toàn bộ download lớn.

## 11. Backpressure và flow control: không có byte không phải lúc nào cũng là lỗi

Khi truyền một response lớn, server có thể gửi nhanh hơn tốc độ client xử lý. Cơ chế **backpressure** giúp bên tiêu thụ báo hoặc tạo áp lực để bên sản xuất giảm tốc độ, tránh phải giữ vô hạn dữ liệu trong RAM.

Những tầng tham gia có thể gồm:

- **TCP receive window:** hạn chế lượng byte chưa được bên nhận tiêu thụ.
- **HTTP/2/HTTP/3 stream flow control:** điều tiết lượng dữ liệu được phép truyền trên từng stream và/hoặc connection.
- **HTTP client stream API:** chương trình đọc chậm hoặc tạm dừng tiêu thụ response.
- **Application queue:** parser, bộ giải nén, database hoặc người dùng cuối chưa xử lý kịp.

Một luồng không có byte mới có thể là do **server bị treo**, **mạng gián đoạn**, **flow control/backpressure hợp lệ**, hoặc **client chưa tiếp tục đọc**. Vì thế timeout cần được đặt đúng tầng:

| Hiện tượng | Cách tiếp cận |
|---|---|
| Server ngừng gửi dù client sẵn sàng nhận | Kiểm tra response/read idle timeout |
| Client cố tình tạm dừng stream để xử lý | Không tự kết luận server hỏng |
| Downstream chậm, gateway không đọc được upstream | Kiểm tra gateway buffer, stream timeout và memory limit |
| Client đọc byte nhưng parse/DB quá chậm | Đo application processing, không chỉ network idle |
| Stream liên tục nhưng không có event nghiệp vụ | Dùng **application progress deadline** riêng |

### Timeout không phải phương án thay thế backpressure

Nếu server tạo response nhanh hơn khả năng đọc và chỉ dựa vào timeout để ngắt kết nối, ứng dụng có thể tiêu thụ rất nhiều bộ nhớ trước khi timeout. Với tải lớn, hãy dùng **bounded queue, streaming parser, giới hạn byte, flow control, concurrency limit** và thời gian chờ phù hợp.

Ngược lại, nếu client chủ động tạm ngừng đọc vài giây vì xử lý một batch, một cấu hình idle quá ngắn ở proxy có thể khiến stream bị hủy ngoài mong muốn. Thiết kế timeout phải cân bằng **liveness**, **tiến độ** và hành vi backpressure hợp lệ.

## 12. Slowloris, slow upload và trickle response

Không chỉ response từ server mới có thể nhỏ giọt. Một client cũng có thể gửi request rất chậm, ví dụ một byte request body sau mỗi 900 ms. Nếu server chỉ có **read idle = 1s** nhưng không có **tổng thời gian nhận request**, client có thể giữ slot/kết nối lâu mà không gửi đủ một yêu cầu hoàn chỉnh.

### Slow headers và slow body

Có hai nhóm vấn đề:

1. **Slow headers:** bên gửi cung cấp request headers rất chậm. HTTP server nên giới hạn kích thước header và thời gian nhận headers.
2. **Slow body:** request body hoặc multipart upload kéo dài với tốc độ thấp. Server cần giới hạn byte, idle timeout, minimum rate hoặc deadline tổng phù hợp loại upload.

Một request upload file hợp lệ trên mạng di động cũng có thể chậm. **Không đặt deadline tổng quá ngắn** cho mọi upload rồi coi người dùng mạng yếu là tấn công. Phân loại endpoint:

- JSON/form nhỏ: giới hạn tổng thời gian tương đối ngắn, byte limit chặt.
- File upload lớn: giới hạn kích thước, thời gian/idle theo băng thông dự kiến, số kết nối đồng thời và chính sách resume khi hỗ trợ.
- Streaming/live events: quy tắc heartbeat và số stream dài hạn riêng.

### Response trickle

Ở chiều ngược lại, một upstream có thể gửi byte nhỏ giọt để không vi phạm read idle của gateway. Đây có thể là hành vi streaming hợp lệ hoặc biểu hiện quá tải/lạm dụng. **Overall deadline hoặc minimum progress/throughput policy** giúp ngăn việc giữ tài nguyên quá lâu với một response hữu hạn.

Ví dụ:

```text
Gateway read idle timeout: 2s
Upstream cứ 1,5s gửi 1 byte
    → Idle timeout không kích hoạt
    → 10 KB cần hàng giờ nếu không có limit khác
```

Do đó **liveness** (có byte thỉnh thoảng) và **useful completion** (nhận đủ kết quả đúng hạn) là hai tiêu chí riêng.

## 13. Timeout ở server, reverse proxy và client không phải một

Một đường đi thực tế:

```text
Browser
   │ HTTPS
   ▼
API Gateway / Reverse Proxy
   │ HTTP/1.1, HTTP/2 hoặc HTTP/3 tới upstream tùy cấu hình
   ▼
Application Server
   │
   ▼
Database hoặc downstream service
```

Từng bên có thể áp **timeout riêng**:

| Bên | Ví dụ loại giới hạn | Khi hết hạn |
|---|---|---|
| Browser/client | Body read idle / total operation deadline | Có thể abort và ném exception; chưa chắc có HTTP status |
| Gateway đọc response upstream | Khoảng chờ byte giữa các lần đọc upstream | Có thể đóng upstream, trả `504` nếu vẫn gửi được response lỗi |
| Gateway gửi response downstream | Khoảng chờ khả năng ghi đến client | Có thể cắt stream khi client nhận quá chậm |
| App server đọc request body | Read idle / header timeout / request body deadline | Có thể trả `408` hoặc đóng kết nối tùy tình trạng |
| App server xử lý nghiệp vụ | Handler/transaction/DB timeout | Có thể trả response lỗi hoặc hủy việc |
| Database | Query/statement timeout | Thường có lỗi DB, không tự thành HTTP `504` |

### Ví dụ thường gặp ở NGINX

Một số reverse proxy như NGINX có setting `proxy_read_timeout`. Theo semantics thường gặp, nó giới hạn **khoảng thời gian giữa hai lần đọc liên tiếp từ upstream**, **không phải** tổng thời gian tải toàn bộ response. Tương tự, `proxy_send_timeout` hoặc `send_timeout` có phạm vi riêng ở chiều ghi.

Tên cấu hình không hoàn toàn giống nhau giữa NGINX, Envoy, Apache, Spring, Netty và từng phiên bản. **Không sao chép một cấu hình “read timeout 60s” rồi tin nó có nghĩa end-to-end deadline 60s**. Hãy đọc tài liệu chính thức của đúng proxy và kiểm tra trên môi trường thử nghiệm.

### Khi gateway đã gửi response headers

Nếu gateway đã chuyển `HTTP/1.1 200 OK` và một phần body tới browser, sau đó upstream bị timeout, gateway **thường không thể đổi status đã gửi thành `504`** trong cùng response. Nó có thể ngắt connection/stream, khiến client thấy:

- Status ban đầu `200`;
- Lỗi stream/framing khi nhận body;
- JSON parse error vì nội dung bị cắt.

Vì vậy **mã status ban đầu không đủ để chứng minh dữ liệu hoàn chỉnh**. Tracing gateway và kiểm tra framing là cần thiết.

### Khi nào có `408`, `504`?

- `408 Request Timeout`: server không nhận đầy đủ request đúng hạn theo ngữ nghĩa HTTP. Nó **không** tự động là phản hồi cho client đã chờ response quá lâu.
- `504 Gateway Timeout`: gateway/proxy không nhận phản hồi từ upstream đúng hạn trong quá trình thực hiện vai trò gateway.
- `502 Bad Gateway`: upstream trả phản hồi không hợp lệ hoặc xảy ra tình huống được gateway phân loại tương ứng; không phải từ đồng nghĩa với timeout.
- `503 Service Unavailable`: thường diễn tả quá tải/bảo trì hoặc tạm không phục vụ; không tự đồng nghĩa mất byte do idle.
- `499` trong một số log proxy: **mã phi chuẩn** gợi ý client đóng kết nối; không phải HTTP status chuẩn.

Nên ghi cả **nơi timeout xảy ra** và **loại timeout** khi điều tra, thay vì chỉ lưu một mã HTTP chung.

## 14. Java: đọc body có `read timeout` bằng `HttpURLConnection`

Java cung cấp `HttpURLConnection.setReadTimeout(milliseconds)` để đặt timeout khi **đọc dữ liệu qua input stream** sau khi đã kết nối. Đây là ví dụ Java 11+ minh họa **read timeout cục bộ**, không phải giải pháp tổng deadline.

```java
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;

public class HttpUrlConnectionReadTimeout {
    public static void main(String[] args) throws Exception {
        HttpURLConnection conn = (HttpURLConnection)
            new URL("https://api.example.test/reports/42")
                .openConnection();

        // Hạn kết nối mới, không phải hạn tải toàn bộ response.
        conn.setConnectTimeout(800);

        // Hạn chờ của thao tác đọc chặn, không phải total duration.
        conn.setReadTimeout(1000);
        conn.setRequestProperty("Accept", "application/json");

        long started = System.nanoTime();
        long byteCount = 0;

        try {
            int status = conn.getResponseCode();
            if (status != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + status
                );
            }

            try (InputStream input = conn.getInputStream()) {
                byte[] buffer = new byte[8192];
                int n;

                while ((n = input.read(buffer)) != -1) {
                    byteCount += n;
                    // Ứng dụng thật: giới hạn byte và xử lý body đúng type.
                    if (byteCount > 1_048_576) {
                        throw new IllegalStateException(
                            "Body exceeds 1 MiB"
                        );
                    }
                }
            }

            double elapsedMs =
                (System.nanoTime() - started) / 1_000_000.0;

            System.out.println(
                "Bytes=" + byteCount + ", elapsed=" + elapsedMs
            );
        } catch (SocketTimeoutException timeout) {
            System.err.println(
                "Read/connect activity timed out: " +
                timeout.getMessage()
            );
        } finally {
            conn.disconnect();
        }
    }
}
```

**Cách đọc ví dụ:**

- `setConnectTimeout(800)` nhằm giới hạn kết nối mới theo API.
- `setReadTimeout(1000)` được dùng khi thực hiện những lần đọc chặn, bao gồm việc chờ phản hồi trong các thao tác đọc liên quan; không tự bảo đảm toàn bộ body xong trong một giây.
- Nếu server gửi đều đặn một ít dữ liệu trước mỗi read timeout, vòng lặp có thể kéo dài.
- `SocketTimeoutException` có thể xảy ra trong các thao tác I/O liên quan; cần xem **stack trace/cause và stage log** để kết luận thời gian chờ pha nào.
- `disconnect()` trong `finally` giúp giải phóng connection khi code kết thúc, nhưng không thay thế deadline đang có khả năng cắt một lệnh đọc mắc kẹt.
- Mã chỉ đếm byte, không parse JSON; endpoint là địa chỉ minh họa.

Đây là API kiểu cũ nhưng giúp thấy rõ **per-read timeout ≠ overall completion deadline**.

## 15. Java HttpClient 11+: timeout request và đọc `InputStream`

Với `java.net.http.HttpClient`, hai API quan trọng là:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(java.time.Duration.ofMillis(800))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(java.net.URI.create(
        "https://api.example.test/reports/42"
    ))
    .timeout(java.time.Duration.ofSeconds(3))
    .GET()
    .build();
```

- `connectTimeout` liên quan tới **thiết lập kết nối mới**.
- `HttpRequest.timeout` đặt timeout **của request** theo semantics Java HttpClient.
- Thư viện chuẩn không cung cấp một builder setter riêng tên `readIdleTimeout` hay `totalLogicalOperationDeadline` cho chuỗi nhiều request/retry của ứng dụng.
- Nếu kết nối đã được tái sử dụng, `connectTimeout` không đóng vai trò như trên kết nối mới.

### Response body handler ảnh hưởng thời điểm caller nhận kết quả

```java
HttpResponse<byte[]> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofByteArray()
);
```

Với `ofByteArray()`, handler thu nhận body vào bộ nhớ trước khi trả dữ liệu `byte[]` cho caller. Điều này phù hợp response **nhỏ và hữu hạn**, nhưng không hợp với file rất lớn nếu không có size limit.

Ngược lại:

```java
HttpResponse<java.io.InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream body = response.body()) {
    // Body vẫn cần được đọc đầy đủ theo hợp đồng.
    // Mỗi body.read() có thể chờ.
    byte[] buffer = new byte[8192];
    while (body.read(buffer) != -1) {
        // Xử lý streaming; đừng giả định đã xong khi send() trả.
    }
}
```

Với `BodyHandlers.ofInputStream()`, `send()` có thể trả về khi stream còn phải được đọc **sau đó**. **Không nên coi `HttpRequest.timeout` là overall application deadline chắc chắn cho cả vòng đọc stream do ứng dụng thực hiện sau khi `send()` trả về.** Phải có chiến lược time budget và cancellation ngoài phù hợp với công cụ/handler.

### Tính remaining deadline trong Java

```java
import java.time.Duration;

long startedNanos = System.nanoTime();
long budgetNanos = Duration.ofSeconds(5).toNanos();

// Trước mỗi attempt/phase tiếp theo:
long elapsed = System.nanoTime() - startedNanos;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new java.net.http.HttpTimeoutException(
        "Overall operation deadline exceeded"
    );
}

Duration attemptTimeout = Duration.ofNanos(remaining);
// Đặt attemptTimeout cho request mới nếu còn đủ margin xử lý.
```

**Bẫy quan trọng:** việc tự kiểm tra `remaining` **sau mỗi lần `InputStream.read()` không thể tự ngắt một lệnh `read()` đang chặn mãi**. Khi cần ngắt chờ đúng hạn, phải phối hợp timeout I/O của thư viện, **cancellation/hủy stream** có khả năng giải phóng read, hoặc watchdog trong một luồng/scheduler riêng. Trong hệ thống thông thường, việc hủy I/O và thread scheduling đều có tính **best effort**; không được hứa chính xác tuyệt đối từng mili giây.

### Cách chọn strategy cho Java service

| Nhu cầu | Hướng thiết kế |
|---|---|
| JSON nhỏ, một request | `HttpClient` request timeout, size limit, tổng elapsed check |
| Body lớn có streaming | Stream theo thư viện có idle timeout/cancellation và byte limit |
| Nhiều request/retry trong cùng thao tác | Một monotonic deadline chung, re-evaluate remaining trước mỗi attempt |
| Proxy/server có idle timeout riêng | Đồng bộ chính sách và đo từng hop |
| Muốn giới hạn tuyệt đối cả parse/CPU | Deadline và cơ chế dừng/giới hạn công việc ở tầng ứng dụng |

Không có một setting Java duy nhất vừa kiểm soát DNS/connect/TLS, đọc mọi stream, parser, retry và mọi downstream call **theo một deadline duy nhất** mà không cần phối hợp ở tầng ứng dụng.

## 16. JavaScript Fetch: thực thi read idle và overall timeout cùng nhau

Trong browser, `fetch()` nhận `AbortSignal` để hủy request/stream. API Fetch **không có một option tên `readTimeout` phổ quát**; ta có thể tự xây cơ chế đo idle trên stream nếu cần.

Ví dụ nhận body **không quá 1 MiB**, giới hạn **toàn thao tác 5 giây** và **im lặng khi đọc body quá 1 giây**:

```javascript
async function downloadWithLimits(
  url,
  { totalMs = 5000, idleMs = 1000, maxBytes = 1_048_576 } = {}
) {
  const controller = new AbortController();
  let idleTimer;

  // Tính từ đầu toàn thao tác, bao gồm fetch + đọc body.
  const totalTimer = setTimeout(() => {
    controller.abort(new Error("overall timeout"));
  }, totalMs);

  function resetBodyIdle() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      controller.abort(new Error("response body idle timeout"));
    }, idleMs);
  }

  try {
    const response = await fetch(url, {
      headers: { Accept: "application/octet-stream" },
      signal: controller.signal
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    // 204 không có body theo ngữ nghĩa HTTP.
    if (response.status === 204) {
      return { bytes: 0, noContent: true };
    }

    if (!response.body) {
      throw new Error("Response has no readable body stream");
    }

    const reader = response.body.getReader();
    let received = 0;

    // Idle được đo từ lúc bắt đầu đọc body sau response headers.
    resetBodyIdle();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      received += value.byteLength;
      if (received > maxBytes) {
        controller.abort(new Error("response too large"));
        throw new Error("Body exceeds " + maxBytes + " bytes");
      }

      // Mỗi chunk có tiến triển sẽ reset read idle.
      resetBodyIdle();
    }

    return { bytes: received, noContent: false };
  } finally {
    clearTimeout(idleTimer);
    clearTimeout(totalTimer);
  }
}
```

Ví dụ dùng để minh họa hai đồng hồ:

- **Total timer** bắt đầu trước `fetch()` nên bao gồm thời gian DNS/connect/TLS, chờ headers và đọc body trong phạm vi event loop.
- **Idle timer** chỉ bắt đầu sau khi có response body stream và reset khi `reader.read()` trả chunk.
- Một upstream gửi vài byte đều đặn có thể qua idle, nhưng **không vượt qua total timer** nếu việc hủy được thực thi đúng.
- `response.ok` có thể đúng khi status `200`, nhưng body vẫn chưa hoàn tất. Promise chỉ trả kết quả sau khi vòng đọc kết thúc.
- `204` được xử lý riêng; đây không phải JSON `null` hoặc một body trống do lỗi.

Giới hạn của ví dụ:

1. Timer JavaScript và `AbortController` không phải bộ hẹn giờ **real-time**; khi tab/worker bị tạm dừng hoặc main thread bị chặn bởi xử lý đồng bộ, việc thực thi có thể trễ.
2. Abort **không chứng minh server đã ngừng làm việc** hoặc transaction đã rollback.
3. Đo idle theo **chunk từ Fetch**, không nhất thiết theo từng TCP packet/HTTP frame.
4. Khi chuyển từ byte stream sang JSON hoặc giải nén ở ứng dụng, cần tính thêm thời gian parse, độ dài sau giải nén và xác minh schema theo hợp đồng.
5. Ví dụ không hiện thị progress UI; tùy ứng dụng có thể thêm callback, nhưng không nên log nội dung nhạy cảm.

### Nếu chỉ cần một deadline mà không cần idle tùy biến

Ở môi trường hỗ trợ, có thể viết:

```javascript
const signal = AbortSignal.timeout(5000);

const response = await fetch("/api/orders/42", { signal });
if (!response.ok) throw new Error("HTTP " + response.status);

const data = await response.json();
```

`AbortSignal.timeout` thường có thể hủy cả việc đọc body được gắn với request, nhưng **không phải bộ timeout cho tính toán đồng bộ kéo dài** sau khi body đã đọc. Nó cũng không thay thế yêu cầu đọc đúng response `204`/`304`, kiểm tra `Content-Type` hoặc chuẩn bị retry theo deadline.

## 17. `curl`: phân biệt total transfer time và tốc độ quá thấp

`curl` có các tùy chọn hữu ích:

- `--connect-timeout`: giới hạn pha thiết lập kết nối theo semantics curl.
- `--max-time`: giới hạn thời gian **một transfer**.
- `--speed-limit` và `--speed-time`: phát hiện **tốc độ truyền quá thấp trong khoảng thời gian quy định**, không phải một “per-read socket idle timeout” chính xác.
- `-w/--write-out`: xuất các mốc đo timing, status và số byte.
- `--retry`: tạo thêm attempt/backoff; cần xem tổng ngân sách ngoài những transfer riêng.

Ví dụ:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --speed-limit 100 \
  --speed-time 2 \
  --output /dev/null \
  --write-out 'first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download} code=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

Ý nghĩa minh họa:

- Nếu không thể connect trong phạm vi 1 giây theo semantics curl, kết nối có thể bị timeout.
- Nếu transfer kéo dài quá 5 giây, `--max-time` dừng nó, **kể cả vẫn đang nhận byte**.
- Nếu tốc độ truyền thấp hơn 100 byte/giây trong khoảng thời gian được `--speed-time` áp dụng, curl có thể dừng transfer sớm.
- `time_starttransfer` và `time_total` đo **mốc tích lũy từ đầu**; chênh lệch có thể gợi ý thời gian tải body, không phải hai duration độc lập để cộng.
- Khi curl trả exit code **28**, đó là **lỗi timeout của curl**, không phải HTTP status `28`.

**Cảnh báo:** các giới hạn low-speed không tương đương với “không có byte trong đúng 2 giây”. Ví dụ server truyền 1 byte mỗi giây có thể chưa vi phạm idle 2 giây nhưng vẫn bị đánh giá **quá chậm** theo ngưỡng 100 byte/giây. Với API có pha chờ server lâu nhưng không chuyển dữ liệu, các setting low-speed cần được cân nhắc để tránh cắt nhầm request hợp lệ.

### Redirect và retry làm tổng thời gian thay đổi

```bash
curl --location \
  --max-redirs 3 \
  --connect-timeout 1 \
  --max-time 5 \
  --output /dev/null \
  'https://api.example.test/reports/42'
```

Đây là một transfer có thể gồm redirect; hãy quan sát số lần chuyển hướng và total timing của công cụ. Khi dùng `--retry`, `--max-time` không nên được hiểu là **deadline end-to-end của mọi attempt cộng backoff**. Curl còn có `--retry-max-time` với semantics riêng, nhưng để bảo đảm một deadline của thao tác logic nhiều retry, lớp gọi phải tự kiểm soát toàn bộ quá trình.

Host `api.example.test` chỉ là địa chỉ minh họa. Không dùng bài thử luồng chậm để gây tải lên dịch vụ thật khi không được phép.

## 18. Retry, deadline và kết quả không chắc chắn

Nếu response body bị timeout sau khi server đã nhận request, client có thể biết:

- Đã nhận response headers `200` nhưng body thiếu;
- Hoặc chưa từng nhận response nào;
- Hoặc gateway gửi `504` thay vì response upstream.

Trong các tình huống đó, **không thể tự suy luận rằng server chưa xử lý nghiệp vụ**.

Ví dụ client gửi:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amountMinor":1999,"currency":"USD"}
```

Server commit giao dịch rồi response bị mất hoặc stream response bị timeout. Nếu client retry `POST` một cách mù quáng, có thể tạo giao dịch trùng.

### Checklist trước khi retry

1. **Method có semantics idempotent không?** `GET` và `HEAD` thường an toàn hơn để retry trong ngữ cảnh này; `POST` tạo mới cần hợp đồng rõ.
2. **Server có hỗ trợ idempotency key hoặc tra cứu trạng thái không?** Chỉ thêm header mà server không thực thi không bảo đảm chống lặp.
3. **Lỗi có thể chỉ là tạm thời không?** Parse/schema error thường không được sửa bằng retry body y nguyên.
4. **Còn bao nhiêu ngân sách toàn thao tác?** Retry + backoff không được tự reset tổng deadline.
5. **Retry có làm quá tải thêm không?** Giới hạn số lần thử, backoff có jitter, rate/concurrency limit.
6. **Đã có một phần body chưa?** Không được ghép tùy tiện hai JSON partial response từ các attempt khác nhau.

### Một timeline retry đúng budget

```text
Tổng ngân sách: 5.000 ms

Attempt 1:
  nhận headers:        t=500 ms
  đọc một phần body:   t=1.200 ms
  read idle timeout:   t=2.200 ms

Backoff:               200 ms
Attempt 2 bắt đầu:     t=2.400 ms
Remaining:             2.600 ms (trước margin)
Deadline chung:        t=5.000 ms
```

Attempt 2 **không có thêm 5 giây mới**. Nếu chưa tải được body hoàn chỉnh tới t=5.000ms, thao tác vẫn vượt deadline tổng dù attempt 2 chưa chạm idle timeout.

## 19. Cache, content negotiation và body hoàn chỉnh

Những cơ chế HTTP khác cũng ảnh hưởng tới cách xác định việc “đọc xong”:

### Cache và `304 Not Modified`

Client thực hiện conditional GET:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"
Accept: application/json
```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
```

`304` **không có body mới** để tải. Nếu cache có representation hợp lệ, client dùng representation đã lưu theo quy tắc HTTP caching. Không nên chờ body JSON của `304` đến hết read timeout.

### `Accept-Encoding` và content coding

Client gửi `Accept-Encoding: gzip`; server trả `Content-Encoding: gzip`. Bộ giải nén có thể xử lý byte sau khi network read hoàn tất hoặc theo streaming. **Mạng còn tiến triển không đồng nghĩa parser đã hoàn tất**; ngược lại, mạng có thể ngừng nhận byte vì đủ body nhưng CPU vẫn đang giải nén/validate.

### Redirect

Sau response `302`, client có thể kết nối tới URL khác, lại trải qua DNS/TLS và tải body mới. Nếu deadline tổng là 5 giây, toàn chuỗi redirect phải cùng chia ngân sách; không cấp lại **full completion budget** cho host đích.

### Range download

Với response `206 Partial Content`, chỉ một **byte range** được gửi. “Đọc hoàn tất” là hoàn tất range mà client yêu cầu và kiểm tra metadata phù hợp, không phải toàn bộ file gốc. Khi ghép range/resume, cần `Content-Range`, validator như `ETag`/`If-Range` và chính sách kiểm tra dữ liệu nhất quán.

## 20. Quy trình quan sát và chẩn đoán

Khi người dùng báo “API đứng ở bước đọc”, hãy xác định tuần tự:

1. **Có HTTP response chưa?** Nếu chưa có headers, xét DNS/connect/TLS, response wait và overall deadline. Nếu đã có headers, xét body read và parse.
2. **Status và method có cho phép body không?** `HEAD`, `204` và `304` không yêu cầu đọc body.
3. **Body đã được framing hoàn chỉnh chưa?** So sánh `Content-Length`, chunked terminator, end-of-stream hoặc stream reset theo phiên bản HTTP.
4. **Lần cuối có byte tiến triển là khi nào?** Đó là dấu hiệu read idle. Cần phân biệt với progress event ở tầng ứng dụng.
5. **Thời gian tổng đã dùng bao nhiêu?** Tính từ cùng một operation start bằng monotonic clock, bao gồm retry, redirect, download và parse.
6. **Có backpressure hoặc flow control không?** Có thể client/proxy chưa sẵn sàng đọc/ghi chứ server không thực sự treo.
7. **Có body compression không?** Byte được đo đang ở dạng trước hay sau giải nén? Có giới hạn dữ liệu khuếch đại không?
8. **Chậm ở hop nào?** Đối chiếu client timing, gateway logs, server spans và downstream traces; không cộng duration lồng nhau.
9. **Timeout nào thật sự kích hoạt?** Read socket, read idle, response headers, upstream gateway hay overall operation?
10. **Có tác dụng phụ đã commit không?** Trước retry POST/payment cần idempotency hoặc đối soát.

### Gợi ý log/metric

```text
operation=downloadReport
request_method=GET
route=/reports/{id}
http_status=200
content_type=application/pdf
bytes_received=65536
body_complete=false
stage=response_body_read
elapsed_ms=3000
time_since_last_byte_ms=400
limit_kind=overall_deadline
attempt=1
trace_id=...
```

Các field trên là **schema log minh họa**, không phải HTTP headers. Ví dụ cho thấy **overall deadline** hết trong khi lần nhận byte cuối mới cách 400 ms: đây **không phải idle timeout**.

Theo dõi cả:

- `time_to_first_byte`, `body_download_duration`, `time_to_full_parse`;
- `bytes_received`, throughput và phần trăm body nếu biết độ dài;
- `read_idle_timeouts` tách khỏi `overall_deadline_exceeded`;
- `http_408`, `http_504`, `client_abort`, stream reset, EOF thiếu;
- `p50/p95/p99` theo route, kích thước body, protocol, network và client version;
- connection reuse, HTTP/2/3 stream count, gateway buffering và downstream duration.

Không log raw cookie/token, body nhạy cảm hay URL có secret. Metric đủ chi tiết theo pha thường hữu ích hơn việc ghi toàn bộ payload.

## 21. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao gây lỗi | Cách làm đúng |
|---|---|---|
| Chỉ đặt socket read timeout 1 giây | Mỗi lần read có thể nhận 1 byte trước hạn | Thêm overall deadline và progress limit |
| Coi heartbeat SSE là hoàn tất nghiệp vụ | Kênh còn sống nhưng không có event hữu ích | Application progress deadline riêng |
| Cho rằng `200 OK` nghĩa body hoàn chỉnh | Headers có thể tới trước body hoặc stream bị cắt | Xác minh framing và parse đủ |
| Dùng keep-alive timeout làm body timeout | Keep-alive thường áp dụng giữa request | Cấu hình active stream/read idle riêng |
| Tắt TLS verification để “sửa read timeout” | Sai lớp, mất xác thực | Chẩn đoán TLS riêng |
| Dùng read idle làm giới hạn tải file 5 giây | Trickle response có thể kéo dài | Tổng completion deadline/throughput policy |
| Chỉ tính deadline từ khi nhận headers | Bỏ qua DNS/TLS/upload/server wait | Bắt đầu đo từ operation start |
| Reset deadline sau redirect/retry | Tổng chờ vượt SLA | Một deadline chung |
| Tăng timeout mọi nơi vì `504` | Không biết gateway timeout ở hop nào | Tracing upstream/downstream |
| Coi hủy request là rollback | Backend có thể đã commit | Idempotency/đối soát trạng thái |
| Parse JSON bị cắt như response thành công | Dữ liệu không hợp lệ hoặc thiếu | Kiểm tra stream completeness |
| Chỉ giới hạn compressed byte | Giải nén thành khối dữ liệu cực lớn | Limit sau giải nén và parser |
| Nhầm backpressure hợp lệ với server treo | Hủy stream không cần thiết | Đo consumer readiness và flow control |
| Đọc `Response.json()` sau `204` | Không có body để parse | Xử lý status trước |
| Gắn timeout cho mỗi hop mà không truyền budget | Nhiều hop giữ tài nguyên sau khi caller bỏ chờ | Propagate remaining budget + local max |

## 22. Bài tập tự kiểm tra

**Câu 1.** Server gửi 1 byte mỗi 900 ms. Client đặt read idle timeout 1 giây nhưng không có deadline tổng. Response có chắc kết thúc trong 1 giây không?

**Đáp án:** Không. Nếu mỗi lần có dữ liệu trước idle limit, timer có thể reset và response kéo dài tùy ý. Cần overall deadline hoặc minimum throughput nếu nghiệp vụ yêu cầu.

**Câu 2.** Một response `200 OK` gửi headers ở t=200ms, gửi đủ body ở t=6s. UI cần JSON trước 3s có đáp ứng deadline không?

**Đáp án:** Không. UI cần body đầy đủ để parse; nhận headers sớm không đủ.

**Câu 3.** `Socket.setSoTimeout(1000)` trong Java có giới hạn tổng thời gian tải 1 MB trong một giây không?

**Đáp án:** Không. Nó giới hạn thao tác đọc chặn theo API, không phải toàn thời gian tải body. Các lần đọc thành công có thể nối tiếp lâu hơn.

**Câu 4.** Phân biệt read idle timeout với HTTP keep-alive idle timeout.

**Đáp án:** Read idle theo dõi tình trạng không có dữ liệu khi đang đọc một response/request active. Keep-alive idle thường quản lý kết nối nhàn rỗi giữa các request.

**Câu 5.** Response dùng `Content-Length: 1000` nhưng kết nối đóng sau 400 byte. Có được coi đã đọc xong không?

**Đáp án:** Không. Body không hoàn chỉnh theo framing; cần xử lý lỗi truyền tải, không parse/lưu như dữ liệu hoàn chỉnh.

**Câu 6.** Trong HTTP/2, nhận một DATA frame có chắc JSON document hoàn tất chưa?

**Đáp án:** Không. DATA frame là đơn vị transport; kết thúc body phụ thuộc end-of-stream/framing, và JSON có thể bị chia qua nhiều frame.

**Câu 7.** SSE cứ gửi heartbeat mỗi 10 giây nhưng không có event kết quả trong 10 phút. Idle kết nối và deadline nghiệp vụ có thể khác nhau không?

**Đáp án:** Có. Heartbeat giúp phát hiện kênh còn sống; nghiệp vụ có thể có progress deadline riêng cho kết quả hữu ích.

**Câu 8.** `HttpClient.send(...BodyHandlers.ofInputStream())` trả về thì có chắc caller đã đọc hết body không?

**Đáp án:** Không. Caller còn phải đọc `InputStream` và quản lý deadline/cancellation phù hợp.

**Câu 9.** `curl --speed-limit 100 --speed-time 2` có giống read idle timeout 2 giây tuyệt đối không?

**Đáp án:** Không. Nó giám sát tốc độ truyền thấp dưới ngưỡng, không chỉ khoảng hoàn toàn không có byte. Cần dùng đúng semantics công cụ.

**Câu 10.** Client thấy `504 Gateway Timeout` nhưng đã nhận HTTPS response từ gateway. Lỗi có nhất thiết nằm ở read idle của client không?

**Đáp án:** Không. Gateway có thể bị timeout chờ upstream; client cần log/trace gateway để xác định chính xác pha.

**Câu 11.** Sau timeout của `POST /payments`, có thể gửi lại cùng body ngay và coi an toàn không?

**Đáp án:** Không tự động. Server có thể đã commit; cần idempotency semantics hoặc đối soát trạng thái trước retry.

**Câu 12.** Nếu body đã nhận đủ tại t=2.8s nhưng parse JSON và validation xong tại t=3.2s, thao tác có đạt overall deadline 3s không?

**Đáp án:** Không, nếu **điểm kết thúc nghiệp vụ** được định nghĩa là parse/validation xong. Deadline phải bao trùm tới kết quả dùng được.

**Câu 13.** `304 Not Modified` có cần chờ body JSON không?

**Đáp án:** Không. `304` không có body mới; cache/client sử dụng representation đã lưu nếu hợp lệ theo quy tắc HTTP caching.

**Câu 14.** Byte không tới vì client đang tạm dừng đọc để xử lý batch. Có thể kết luận server bị lỗi không?

**Đáp án:** Không. Backpressure/flow control có thể làm luồng ngừng tiến triển một cách hợp lệ; cần phân tích cả bên nhận, không chỉ bên gửi.

**Câu 15.** Trong log có `time_since_last_byte=400ms`, `elapsed=3000ms` và lỗi `overall_deadline`. Đây có phải read idle timeout 1 giây không?

**Đáp án:** Không. Lần nhận byte cuối mới cách 400ms nên idle 1s chưa hết. Lỗi là **hạn hoàn tất tổng** 3 giây đã đến.

## Ghi nhớ

- **Read timeout** thường giới hạn **một thao tác đọc chặn**; **read idle timeout** giới hạn **khoảng không có tiến triển**, còn **overall completion deadline** giới hạn **toàn thao tác tới kết quả dùng được**.
- Luồng gửi **một ít byte đều đặn** có thể vượt qua read idle liên tục, nhưng **không được vượt deadline tổng** của một response hữu hạn.
- Response headers hoặc `200 OK` đến sớm không chứng minh body đã nhận đủ. Cần tôn trọng `Content-Length`, chunked/end-of-stream và lỗi truyền tải của HTTP version đang dùng.
- Với **SSE/stream dài hạn**, tách **connection liveness**, **heartbeat**, **business progress** và **stream lifetime**. Không bắt một luồng thiết kế vô tận phải “đọc xong” như JSON thông thường.
- **Client, proxy và backend có thể có timeout khác nhau**. `408`, `504` và exception local là những tín hiệu riêng; cancellation không bảo đảm rollback.
- Đo bằng **monotonic clock**, dùng deadline chung qua DNS/TLS, retry, redirect, đọc body và parse. Kết hợp **byte/throughput limit, backpressure, tracing và idempotency** theo nghiệp vụ.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: message content, 408, 504, idempotency và status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching và 304 Not Modified](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing và chunked transfer coding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams và flow control](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [Java SE 17 — Socket.setSoTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Socket.html#setSoTimeout(int))
- [Java SE 17 — HttpURLConnection.setReadTimeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLConnection.html#setReadTimeout(int))
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [curl — manpage: --max-time, --speed-limit, --speed-time](https://curl.se/docs/manpage.html)
- [NGINX — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
