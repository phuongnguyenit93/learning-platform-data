# Timeout theo giai đoạn, hạn chót tổng thể và hủy tác vụ

Một request mạng có thể đi qua nhiều bước: chờ connection pool, phân giải DNS, thiết lập TCP, thương lượng TLS, gửi request, chờ server xử lý, nhận response header và đọc response body. Mỗi bước có thể bị chậm hoặc mắc kẹt vì một nguyên nhân khác nhau. Nếu chỉ đặt một timeout chung chung hoặc chỉ dựa vào timeout mặc định của socket, ứng dụng có thể chờ quá lâu, cắt một request hợp lệ hoặc tiếp tục làm việc sau khi người gọi đã bỏ cuộc.

Thiết kế timeout tốt cần phân biệt **timeout theo giai đoạn** (phase timeout), **timeout do không có tiến triển** (inactivity timeout) và **hạn chót tổng thể** (overall deadline). Deadline tổng thể giới hạn thời gian của toàn bộ thao tác; mỗi giai đoạn được cấp một phần ngân sách nằm trong giới hạn đó. Khi deadline hết hạn hoặc người dùng hủy, tín hiệu hủy cần được truyền xuống các thao tác mạng và tác vụ phụ thuộc, đồng thời tài nguyên phải được giải phóng đúng cách.

## 1. Một request mạng gồm nhiều giai đoạn

Một thao tác HTTP tới dịch vụ từ xa có thể gồm các bước sau:

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Connection pool
    participant D as DNS resolver
    participant S as TCP/TLS socket
    participant R as Remote service
    A->>P: Acquire connection
    P-->>A: Connection hoặc yêu cầu tạo mới
    A->>D: Resolve hostname (nếu cần)
    D-->>A: IP address
    A->>S: TCP connect
    S->>R: SYN / SYN-ACK / ACK
    A->>S: TLS handshake
    S->>R: Encrypted request
    R-->>S: Response headers
    R-->>S: Response body
    S-->>A: Data / EOF
```

Các giai đoạn thường được quan sát riêng:

| Giai đoạn | Công việc | Ví dụ nguyên nhân chậm |
| --- | --- | --- |
| Pool acquisition | Chờ connection hoặc slot trong pool | Pool cạn, request đồng thời tăng cao |
| DNS | Đổi hostname thành địa chỉ IP | Resolver chậm, timeout, retry DNS |
| TCP connect | Thiết lập kết nối tới IP/port | Packet loss, firewall drop SYN, server quá tải |
| TLS handshake | Thương lượng phiên mã hóa và xác thực peer | RTT cao, proxy, certificate validation, server chậm |
| Request write | Gửi header và body | Socket backpressure, peer đọc chậm |
| Server processing | Server xử lý request | Queue nội bộ, database hoặc dependency chậm |
| Response headers | Chờ byte đầu tiên/response header | Server chưa hoàn tất xử lý, upstream bị treo |
| Response body | Đọc toàn bộ hoặc stream dữ liệu | Server gửi từng phần chậm, kết nối gián đoạn |

Không phải mọi request đều chạy đủ các bước. Kết nối keep-alive đã có thể bỏ qua DNS, TCP connect và TLS handshake; cache DNS có thể làm giảm thời gian phân giải; proxy có thể thêm một hoặc nhiều chặng khác.

## 2. Phân biệt phase timeout, inactivity timeout và deadline

Ba loại giới hạn thời gian có mục đích khác nhau.

### Timeout theo giai đoạn

Phase timeout giới hạn thời gian cho một bước cụ thể, ví dụ:

- DNS phải hoàn tất trong tối đa 300 ms.
- TCP connect phải hoàn tất trong tối đa 500 ms.
- TLS handshake phải hoàn tất trong tối đa 700 ms.
- Server phải gửi response header trong tối đa 2 giây sau khi request được gửi xong.

Phase timeout giúp xác định request bị chậm ở đâu và tránh một giai đoạn chiếm toàn bộ thời gian chờ. Tuy nhiên, nếu mỗi giai đoạn có timeout riêng mà không có deadline tổng thể, tổng thời gian vẫn có thể vượt xa mục tiêu của ứng dụng.

### Inactivity timeout

Inactivity timeout giới hạn khoảng thời gian không có tiến triển hoặc không nhận được byte mới. Ví dụ, response body được stream liên tục; ứng dụng có thể hủy nếu 15 giây không nhận thêm dữ liệu.

Inactivity timeout phù hợp để phát hiện kết nối bị treo giữa chừng, nhưng một stream hợp lệ có thể im lặng lâu hơn khoảng đó. Nếu ứng dụng xử lý tác vụ lâu mà không gửi dữ liệu thường xuyên, inactivity timeout quá ngắn có thể cắt nhầm request hợp lệ.

### Overall deadline

Overall deadline là thời điểm tuyệt đối mà toàn bộ thao tác phải kết thúc. Nó bao gồm thời gian chờ pool, DNS, connect, TLS, gửi request, server xử lý, đọc response và các lần retry được phép.

Ví dụ, một request có deadline 2 giây. Dù TCP connect chỉ dùng 100 ms, ứng dụng vẫn không được dành thêm 2 giây cho từng giai đoạn tiếp theo. Mỗi bước phải dùng phần thời gian còn lại của cùng deadline.

| Cơ chế | Giới hạn điều gì? | Có bảo đảm tổng thời gian không vượt mục tiêu? |
| --- | --- | --- |
| Connect timeout | Một lần thiết lập kết nối | Không |
| Read/inactivity timeout | Khoảng chờ giữa các lần nhận dữ liệu hoặc một lần đọc | Không |
| Response-header timeout | Chờ response header | Không, nếu các bước khác không bị giới hạn |
| Overall deadline | Toàn bộ thao tác và các bước con | Có, nếu mọi bước đều tuân thủ và hủy được khi hết hạn |

## 3. Dùng một deadline chung thay vì cộng các timeout độc lập

Giả sử API gateway cần trả response trong tối đa 2.000 ms. Một request có thể được chia ngân sách minh họa như sau:

| Giai đoạn | Ngân sách tối đa dự kiến |
| --- | ---: |
| Chờ connection pool | 100 ms |
| DNS | 200 ms |
| TCP connect | 300 ms |
| TLS handshake | 300 ms |
| Gửi request và chờ response header | 700 ms |
| Đọc response body | 250 ms |
| Dự phòng xử lý và cleanup | 150 ms |
| **Tổng** | **2.000 ms** |

Đây là ngân sách thiết kế, không phải các giá trị phù hợp cho mọi hệ thống. Trong thực tế, nhiều bước có thể dùng chung một pool hoặc connection đã mở; ngân sách phải dựa trên latency đo được và SLO của dịch vụ.

Điểm quan trọng là mỗi phase timeout phải được giới hạn bởi thời gian còn lại:

```text
remaining = deadline - monotonic_now()
phase_limit = min(configured_phase_timeout, remaining)

if remaining <= 0:
    cancel_operation(DEADLINE_EXCEEDED)
else:
    run_phase(timeout=phase_limit)
```

Không nên tính thời gian còn lại bằng đồng hồ lịch có thể nhảy do NTP hoặc người quản trị chỉnh giờ. Dùng **monotonic clock** để đo khoảng thời gian vì nó không lùi/nhảy theo điều chỉnh wall clock.

### Deadline tuyệt đối và duration

Trong một tiến trình, lưu deadline dưới dạng thời điểm monotonic tuyệt đối rồi tính `remaining` trước mỗi lần chờ. Cách này tránh cộng dồn sai số khi mỗi giai đoạn bắt đầu một bộ đếm timeout mới.

Khi gửi ngân sách sang máy khác, không gửi trực tiếp giá trị monotonic clock của máy hiện tại vì clock domain của hai máy không giống nhau. Có thể truyền thời lượng còn lại hoặc dùng deadline protocol có quy tắc chuyển đổi rõ ràng. Nếu truyền wall-clock timestamp, phải cân nhắc clock skew; các RPC framework như gRPC có cơ chế biểu diễn deadline/timeout khi truyền qua wire.

## 4. Chọn giá trị timeout từ SLO và latency thực tế

Timeout không nên chọn chỉ vì một con số tròn dễ nhớ. Cần xem:

- SLO/latency objective của request từ góc nhìn người dùng.
- Phân phối latency của dependency, đặc biệt p95, p99 và tail latency.
- RTT giữa các vùng mạng và thời gian TLS/DNS trong môi trường thật.
- Request có kích thước lớn, stream dài hay xử lý đồng bộ không.
- Mức thời gian dành cho retry và cleanup.
- Mức tải đồng thời, giới hạn pool và khả năng phục hồi của dependency.

Nếu SLO của API là 1 giây, đặt connect timeout 3 giây đã không phù hợp vì một lần connect có thể vượt toàn bộ ngân sách. Ngược lại, đặt read timeout 100 ms cho dịch vụ có p99 300 ms sẽ tạo timeout giả và làm tăng tải retry.

### Timeout quá ngắn và quá dài

| Cấu hình | Hậu quả thường gặp |
| --- | --- |
| Quá ngắn | Cắt request hợp lệ, retry storm, tăng tải khi hệ thống đang chậm |
| Quá dài | Giữ socket/thread/connection pool lâu, tăng queueing và làm người dùng chờ |
| Chỉ có phase timeout | Tổng thời gian không có giới hạn rõ ràng |
| Chỉ có inactivity timeout | Stream có tiến triển nhỏ giọt có thể sống lâu vô hạn |
| Không truyền deadline xuống dependency | Request cha hết hạn nhưng request con vẫn tiếp tục chiếm tài nguyên |

Timeout nên là một phần của thiết kế tải và SLO, không chỉ là tham số kỹ thuật của thư viện HTTP.

## 5. Timeout khi chờ connection pool

Nhiều HTTP client tái sử dụng kết nối để giảm chi phí TCP/TLS. Trước khi gửi request, client có thể phải chờ một connection rảnh hoặc chờ được cấp slot trong pool.

Nếu pool acquisition không có timeout, request có thể chờ vô hạn dù connect/read timeout đã được cấu hình. Đây là nguyên nhân thường bị bỏ sót khi dịch vụ tăng tải.

Ví dụ, pool cho phép tối đa 50 kết nối nhưng 50 request trước đó đang bị giữ bởi response body chưa được đóng. Request thứ 51 có thể nằm trong hàng đợi chờ connection.

Biện pháp:

- Đặt giới hạn thời gian chờ pool nằm trong overall deadline.
- Đóng/consume response body theo hợp đồng của HTTP client để trả connection về pool.
- Đặt giới hạn concurrency và backpressure ở caller.
- Theo dõi pool leased/idle/pending và thời gian chờ pool.
- Không tăng pool vô hạn để che một dependency đang xử lý chậm.

Pool timeout khác connect timeout: pool timeout xảy ra trước khi có connection để thử kết nối; connect timeout chỉ bắt đầu khi client thực sự thiết lập kết nối mới.

## 6. DNS timeout

DNS lookup có thể gồm nhiều bước: chọn resolver, gửi truy vấn, chờ response, thử resolver khác hoặc thử địa chỉ/record khác. Một hostname có thể trả nhiều A/AAAA record; client có thể thử nhiều địa chỉ theo chiến lược riêng.

Timeout của socket ứng dụng không nhất thiết giới hạn thời gian DNS. Ví dụ, một API gọi resolver đồng bộ trong thư viện hệ thống có thể chờ resolver lâu hơn connect timeout của socket HTTP.

Khi chẩn đoán DNS:

```bash
getent ahosts api.example.test
resolvectl query api.example.test
dig +time=1 +tries=1 api.example.test
```

Các lệnh dùng resolver path khác nhau; `dig` truy vấn DNS trực tiếp theo cấu hình của nó và không nhất thiết mô phỏng đầy đủ NSS lookup mà ứng dụng dùng. `resolvectl` chỉ có trên hệ thống dùng systemd-resolved.

Nếu cần timeout/hủy DNS có kiểm soát, dùng resolver bất đồng bộ hoặc API cho phép đặt deadline. Bọc một lời gọi `getaddrinfo()` blocking trong future rồi hủy future không chắc dừng được thao tác resolver đang chạy ở thread nền; nó có thể tiếp tục tiêu thụ tài nguyên sau khi caller timeout.

## 7. TCP connect timeout

Thiết lập TCP cần hoàn tất handshake. Nếu SYN bị drop hoặc không có phản hồi, kernel có thể retransmit nhiều lần theo TCP retry policy. Thời gian chờ mặc định có thể dài hơn nhiều so với SLO của ứng dụng.

Connect timeout giới hạn thời gian client chờ kết nối mới. Với socket blocking, API hoặc thư viện có thể cung cấp timeout riêng. Với socket non-blocking trên POSIX, mô hình thường là:

1. Đặt socket ở chế độ non-blocking.
2. Gọi `connect()`; kết quả có thể báo `EINPROGRESS`.
3. Chờ socket writable bằng `poll()`/`select()` với thời gian còn lại của deadline.
4. Khi socket báo writable, kiểm tra `SO_ERROR` để xác định connect thực sự thành công hay thất bại.
5. Nếu deadline hết hạn, đóng socket và trả lỗi timeout.

Socket writable không tự động có nghĩa kết nối thành công; phải kiểm tra `SO_ERROR`. Nếu chờ nhiều địa chỉ IP, mỗi lần thử cần dùng phần ngân sách còn lại thay vì cấp lại toàn bộ timeout.

### Connect timeout không phải request timeout

Connect hoàn tất chỉ chứng minh TCP connection đã thiết lập. TLS handshake, gửi request, server xử lý và đọc response vẫn có thể bị treo. Vì vậy, connect timeout cần đi cùng deadline tổng thể và các giới hạn phase phù hợp.

## 8. TLS handshake timeout

Sau TCP connect, HTTPS cần TLS handshake trước khi trao đổi HTTP application data. Handshake có thể cần nhiều round trip và công việc CPU để xác thực certificate, chọn cipher suite hoặc thực hiện key exchange.

TLS handshake timeout giới hạn thời gian hoàn tất bước này. Nó nên nằm trong overall deadline và thường tách khỏi connect timeout để quan sát chính xác giai đoạn nào chậm.

Timeout TLS không đồng nghĩa certificate không hợp lệ. Các lỗi cần phân biệt:

- Timeout: handshake không hoàn tất trong thời gian cho phép.
- Certificate verification error: certificate hết hạn, hostname không khớp hoặc trust chain không hợp lệ.
- Protocol/cipher error: hai phía không thống nhất được phiên bản hoặc bộ mã hóa.
- Connection reset: peer hoặc thiết bị trung gian đóng kết nối.

Không tắt certificate verification để “sửa” timeout. Xác thực TLS là kiểm tra bảo mật; cần điều tra nguyên nhân riêng.

## 9. Request write timeout và backpressure

Sau handshake, client ghi HTTP headers và request body vào socket. Nếu server/proxy không đọc đủ nhanh, send buffer có thể đầy và thao tác ghi bị chặn hoặc trả trạng thái chưa thể ghi.

Write timeout giới hạn thời gian chờ để dữ liệu được chuyển xuống socket theo semantics của API. Nó không chứng minh server đã nhận, parse hoặc commit request.

Với request body lớn hoặc streaming upload:

- Giới hạn thời gian không có tiến triển khi ghi.
- Dùng overall deadline để giới hạn tổng upload.
- Theo dõi bytes đã gửi và tốc độ gửi.
- Hủy producer/body stream khi caller hủy hoặc deadline hết.
- Không retry upload từ đầu nếu chưa biết server đã nhận/commit tới đâu và request không idempotent.

Một write thành công ở client thường chỉ cho biết dữ liệu đã được chấp nhận vào buffer của hệ điều hành hoặc transport layer theo API; server có thể chưa xử lý dữ liệu đó.

## 10. Response-header timeout

Sau khi gửi request, client thường chờ byte đầu tiên hoặc response headers. **Response-header timeout** giới hạn khoảng chờ cho tới khi header bắt đầu/hoàn tất theo semantics thư viện.

Đây là khoảng quan trọng để phát hiện server xử lý quá lâu trước khi phản hồi. Nó không nhất thiết giới hạn thời gian đọc toàn bộ body.

Ví dụ, server trả header sau 100 ms rồi stream body trong 10 phút. Response-header timeout 2 giây vẫn có thể thành công; muốn giới hạn toàn bộ request, cần overall deadline. Nếu muốn stream có thể tiếp tục lâu nhưng không được im lặng quá lâu, thêm inactivity timeout cho body.

## 11. Read timeout và streaming response

Read timeout có nhiều cách hiểu tùy API:

- Timeout cho một lần đọc socket.
- Timeout giữa hai lần nhận byte.
- Timeout chờ response header.
- Timeout cho toàn bộ việc đọc body.

Tên gọi giống nhau không bảo đảm semantics giống nhau. Phải đọc hợp đồng của thư viện đang dùng.

Với streaming response, inactivity timeout có thể được reset sau mỗi lần nhận dữ liệu. Nếu server gửi một byte mỗi 10 giây và read timeout là 15 giây, stream có thể tồn tại rất lâu. Overall deadline vẫn cần thiết nếu ứng dụng có giới hạn tổng thời gian.

Với download lớn, có thể đặt:

- Deadline tổng theo thời gian tải cho phép.
- Inactivity timeout để phát hiện kết nối không tiến triển.
- Giới hạn kích thước dữ liệu và tốc độ tối thiểu nếu nghiệp vụ yêu cầu.

Không nên đặt một timeout ngắn cố định cho mọi body nếu có endpoint trả dữ liệu lớn hoặc stream dài hợp lệ.

## 12. Socket timeout như SO_RCVTIMEO và SO_SNDTIMEO

Trên nhiều hệ Unix, `SO_RCVTIMEO` và `SO_SNDTIMEO` cấu hình giới hạn chờ cho các thao tác nhận/gửi blocking trên socket.

- `SO_RCVTIMEO` áp dụng cho thao tác nhận dữ liệu.
- `SO_SNDTIMEO` áp dụng cho thao tác gửi dữ liệu.

Đây không phải overall deadline của một request. Một vòng lặp gọi `recv()` nhiều lần có thể kéo dài hơn timeout cấu hình nếu mỗi lần đều nhận được một ít dữ liệu trước khi hết thời gian chờ. Một thao tác có thể trả về một phần dữ liệu thay vì đủ số byte mong muốn.

Ngoài ra:

- Semantics và kiểu lỗi timeout phụ thuộc OS.
- Socket non-blocking thường dùng readiness API và deadline do ứng dụng quản lý.
- DNS lookup và một số bước TLS/runtime không nhất thiết bị giới hạn bởi socket options này.
- Một thư viện HTTP có thể dùng event loop hoặc nhiều socket nội bộ, nên cài đặt `SO_RCVTIMEO` trực tiếp không thay thế cấu hình timeout của client.

Hãy dùng socket timeout cho mục đích mà API định nghĩa và duy trì deadline ở tầng request.

## 13. Overall deadline bằng monotonic clock

Một cách triển khai đơn giản là tạo deadline một lần khi nhận request, sau đó mọi thao tác con lấy thời gian còn lại.

Pseudocode:

```text
function handle_request(request, total_budget):
    deadline = monotonic_now() + total_budget

    connection = acquire_connection(timeout=remaining(deadline))
    address = resolve(request.host, timeout=remaining(deadline))
    socket = connect(address, timeout=min(connect_cap, remaining(deadline)))
    tls = handshake(socket, timeout=min(tls_cap, remaining(deadline)))
    send_request(tls, request, timeout=remaining(deadline))
    response = read_headers(tls, timeout=min(header_cap, remaining(deadline)))
    body = read_body(tls, deadline=deadline, idle_timeout=body_idle_cap)

    return response.with_body(body)
```

Trong code thực tế, cần kiểm tra `remaining(deadline)` trước từng thao tác; nếu bằng hoặc nhỏ hơn 0 thì hủy ngay. Không truyền timeout âm hoặc vô tình biến giá trị âm thành “vô hạn” theo quy ước của thư viện.

### Ví dụ với Go context

Go `context.Context` có thể mang deadline/cancellation xuyên qua call graph:

```go
import (
    "context"
    "io"
    "net"
    "net/http"
    "time"
)

func fetch(ctx context.Context, client *http.Client, url string) error {
    ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
    defer cancel()

    req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
    if err != nil {
        return err
    }

    resp, err := client.Do(req)
    if err != nil {
        return err
    }
    defer resp.Body.Close()

    _, err = io.Copy(io.Discard, resp.Body)
    return err
}
```

`NewRequestWithContext` gắn context vào request; deadline hoặc cancel sẽ hủy request theo semantics của `net/http`. Đọc body cũng nằm trong vòng đời request, vì vậy cần đóng body. `http.Client.Timeout` là một lựa chọn giới hạn toàn bộ request, bao gồm connection, redirect và đọc response body; khi dùng đồng thời, cần hiểu timeout nào ngắn hơn sẽ chi phối. Các timeout trong `http.Transport` như `TLSHandshakeTimeout` và `ResponseHeaderTimeout` vẫn hữu ích để tách từng giai đoạn.

### Ví dụ với Python asyncio

Ví dụ dưới đây giả định `client` là một `aiohttp.ClientSession` và dùng `asyncio.timeout()` có từ Python 3.11:

```python
import asyncio

async def fetch_with_deadline(client, url):
    try:
        async with asyncio.timeout(2.0):
            async with client.get(url) as response:
                response.raise_for_status()
                return await response.read()
    except TimeoutError:
        # Deadline tổng thể đã hết.
        raise
```

`asyncio.timeout()` đặt deadline cho khối async trong event loop và hủy task khi hết hạn; context manager chuyển cancellation do timeout thành `TimeoutError` khi thoát khối. Client HTTP cụ thể vẫn có thể có connect/read timeout riêng. Với thư viện blocking hoặc DNS blocking, hủy coroutine không nhất thiết dừng ngay công việc đang chạy trong thread/native resolver.

## 14. Deadline propagation qua nhiều dịch vụ

Trong hệ phân tán, một request thường gọi nhiều dependency:

```mermaid
flowchart LR
    U[User request: 2.0 s] --> G[API gateway]
    G --> O[Order service]
    O --> P[Payment service]
    O --> I[Inventory service]
    O --> D[Database]
```

Nếu gateway có deadline 2 giây nhưng order service gọi payment service với timeout 5 giây, request con có thể tiếp tục sau khi caller đã bỏ cuộc. Tài nguyên vẫn bị chiếm và kết quả có thể không còn được sử dụng.

Nguyên tắc:

1. Tạo deadline tại biên request hoặc lấy deadline từ caller.
2. Trước mỗi lời gọi downstream, tính ngân sách còn lại.
3. Truyền deadline/remaining budget cho dependency.
4. Deadline con không được dài hơn deadline cha.
5. Giữ một phần ngân sách cho serialize response, cleanup và trả lỗi.
6. Khi deadline cha hết, hủy các lời gọi con còn đang chạy.

Không nên truyền timestamp monotonic của máy A sang máy B. Dùng protocol deadline có quy ước rõ hoặc truyền remaining duration, đồng thời trừ thời gian đã tiêu tốn trước khi dispatch. Với gRPC, client API nhận deadline; runtime truyền timeout budget tới server và server có thể quan sát deadline/cancellation qua context.

### Fan-out và ngân sách chung

Nếu một request gọi đồng thời 5 dịch vụ, tổng latency không nhất thiết là tổng 5 timeout. Nhưng tất cả nhánh phải dùng chung deadline của request cha. Khi một nhánh không còn cần thiết hoặc caller hủy, các nhánh phụ cũng nên được cancel.

Nếu ứng dụng đợi tất cả nhánh, latency bị chi phối bởi nhánh chậm nhất. Nếu chỉ cần 3/5 kết quả, cần quy tắc quorum/partial response rõ ràng và hủy các nhánh dư sau khi đủ kết quả.

## 15. Hủy tác vụ (cancellation) là gì?

Cancellation là tín hiệu yêu cầu một thao tác đang chạy dừng càng sớm càng tốt. Nó có thể đến từ:

- Người dùng nhấn Cancel hoặc đóng trang.
- HTTP client đóng kết nối hoặc hủy request.
- Deadline tổng thể hết hạn.
- Request cha bị hủy.
- Hệ thống shutdown hoặc thu hồi worker.
- Một nhánh khác đã có kết quả nên nhánh còn lại không cần chạy nữa.

Cancellation thường là **cooperative**: mỗi thành phần phải quan sát tín hiệu hủy, dừng chờ, ngừng tạo công việc mới và giải phóng tài nguyên. Không phải mọi lời gọi hệ điều hành hoặc thư viện blocking đều có thể bị ngắt ngay lập tức.

### Cancellation khác timeout

- Timeout là một điều kiện thời gian: thời gian cho phép đã hết.
- Cancellation là một tín hiệu điều khiển: có yêu cầu dừng.
- Deadline expiration thường kích hoạt cancellation, nhưng cancellation cũng có thể xảy ra trước deadline do người dùng hoặc logic nghiệp vụ.

Nên giữ lý do hủy riêng biệt như `DEADLINE_EXCEEDED`, `USER_CANCELLED`, `PARENT_CANCELLED` hoặc `SHUTDOWN`, thay vì gộp mọi trường hợp thành một lỗi timeout.

## 16. Hủy phải truyền xuống toàn bộ call tree

Một handler có thể gọi HTTP client, database, worker pool và stream. Khi handler bị hủy, các tác vụ con cần nhận tín hiệu tương ứng.

```mermaid
flowchart TD
    A[Incoming request] --> B[Request context]
    B --> C[HTTP downstream call]
    B --> D[Database query]
    B --> E[Background computation]
    F[Deadline / user cancel / shutdown] --> B
    B -. cancel .-> C
    B -. cancel .-> D
    B -. cancel .-> E
    C --> G[Close socket / response body]
    D --> H[Cancel query / release connection]
    E --> I[Stop worker / discard result]
```

Nếu một thành phần bỏ qua context, nó có thể tiếp tục chạy sau khi request cha kết thúc. Đây là dạng **orphan work**: công việc không còn caller chờ kết quả nhưng vẫn tiêu thụ CPU, socket, connection pool hoặc quota downstream.

Các quy tắc:

- Truyền cancellation token/context qua mọi API có hỗ trợ.
- Kiểm tra cancellation tại các điểm chờ và giữa các bước xử lý dài.
- Không bắt rồi nuốt lỗi cancellation như một lỗi nghiệp vụ bình thường.
- Khi hủy, đóng response body/socket hoặc giải phóng tài nguyên theo đúng ownership.
- Hủy tác vụ con khi parent kết thúc, kể cả khi parent kết thúc thành công sớm.
- Không khởi tạo retry mới khi deadline đã hết hoặc token đã bị hủy.

## 17. Cancellation không có nghĩa server đã dừng xử lý

Đây là một điểm rất quan trọng trong lập trình mạng. Khi client timeout hoặc đóng socket, client chỉ biết nó không còn chờ kết quả. Server có thể:

- Chưa nhận request.
- Đã nhận một phần request body.
- Đã nhận đầy đủ request và đang xử lý.
- Đã commit transaction nhưng response chưa về client.
- Đã hoàn tất và gửi response nhưng packet bị mất trên đường về.

TCP connection đóng không tự động rollback transaction của server. Vì vậy, sau timeout client không thể kết luận thao tác nghiệp vụ chưa xảy ra.

Với thao tác thay đổi trạng thái như tạo đơn hàng hoặc thanh toán:

- Dùng idempotency key hoặc request ID ổn định.
- Có API truy vấn trạng thái operation nếu cần xác minh kết quả.
- Thiết kế server kiểm tra cancellation ở các ranh giới an toàn.
- Không retry một thao tác không idempotent chỉ vì client không nhận response.

Cancellation mạng là yêu cầu dừng truyền/đợi; rollback nghiệp vụ cần transaction hoặc giao thức riêng.

## 18. Cleanup khi timeout hoặc cancellation

Khi timeout xảy ra, ứng dụng cần đóng hoặc trả lại tài nguyên:

- Đóng socket mới tạo nếu connect/TLS thất bại.
- Đóng response body để HTTP client có cơ hội trả connection về pool hoặc loại bỏ connection không còn dùng được.
- Hủy timer, callback, resolver task và worker task.
- Trả semaphore/connection slot đúng một lần.
- Ngừng producer đang ghi request body.
- Ghi nhận phase và nguyên nhân timeout trước khi dọn context.

Không phải connection nào cũng có thể tái sử dụng sau timeout. Nếu protocol framing bị mất đồng bộ hoặc body chưa được consume theo semantics client, thư viện có thể phải đóng connection thay vì trả về pool.

Cleanup cũng cần giới hạn thời gian. Có thể dành một phần nhỏ của ngân sách cho đóng stream, ghi log hoặc hoàn tất transaction cleanup. Không nên bắt đầu cleanup dài hơn deadline mà không có chính sách shutdown rõ ràng.

## 19. Race giữa completion và cancellation

Completion và cancellation có thể xảy ra gần như đồng thời. Ví dụ response đến đúng lúc timer deadline hết hạn. Hệ thống cần quy tắc xác định kết quả cuối cùng:

- Nếu response đã hoàn tất và được commit vào trạng thái request trước khi cancellation thắng, trả kết quả.
- Nếu cancellation đã thắng, bỏ kết quả đến muộn và bảo đảm callback/resource không được hoàn tất hai lần.
- Nếu kết quả nghiệp vụ có thể đã commit ở server nhưng response bị bỏ, cung cấp idempotency/status query để caller xác minh.

Một task có thể nhận nhiều tín hiệu cancel; thao tác cancel nên idempotent. Chỉ một nơi chịu trách nhiệm đóng tài nguyên hoặc ownership phải được chuyển giao rõ ràng để tránh double-close và race tái sử dụng socket.

Không nên dùng một thread tùy ý đóng file descriptor đang được thread khác dùng nếu không có giao thức ownership; số descriptor có thể được tái sử dụng cho socket khác. Ưu tiên cancellation API của event loop/client hoặc cơ chế `shutdown`/close được tài liệu thư viện bảo đảm.

## 20. Retry phải nằm trong deadline tổng thể

Retry có thể giúp vượt qua lỗi transient như connection reset hoặc timeout ngắn do mạng dao động. Nhưng retry làm tăng số request và có thể khiến dependency quá tải hơn.

Một retry policy cần xác định:

- Lỗi nào được retry: timeout, reset, một số mã HTTP như 429/503 theo hợp đồng.
- Thao tác có idempotent không.
- Số lần retry tối đa.
- Backoff và jitter.
- Deadline còn lại tối thiểu để thử lại.
- Có tuân thủ `Retry-After` không.
- Có retry budget ở cấp service không.

Ví dụ, deadline còn 100 ms nhưng backoff dự kiến 500 ms thì không nên chờ retry. Nếu mỗi attempt được cấp lại 2 giây, một request có thể kéo dài 6 giây dù SLO chỉ là 2 giây.

### Exponential backoff và jitter

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Jitter tránh nhiều client retry cùng thời điểm sau một outage. Tuy nhiên, backoff vẫn phải bị giới hạn bởi remaining deadline và retry budget.

### Phân biệt lỗi retryable

| Lỗi | Có nên retry? | Điều kiện |
| --- | --- | --- |
| DNS timeout tạm thời | Có thể | Còn deadline; resolver/dependency có khả năng phục hồi |
| TCP connection refused | Có thể | Service có thể vừa restart; dùng backoff và giới hạn |
| Connect/read timeout | Có thể | Request idempotent hoặc có idempotency key; không retry mù |
| TLS certificate invalid | Thường không | Đây thường là lỗi cấu hình/bảo mật, không phải lỗi transient |
| HTTP 400/401/403 | Thường không | Sửa request/credentials/authorization |
| HTTP 429/503 | Có thể | Tuân thủ Retry-After, retry budget và deadline |
| User cancellation | Không | Caller đã yêu cầu dừng |
| Deadline exceeded | Không | Không còn ngân sách để thực hiện attempt mới |

Retry ở nhiều tầng cùng lúc có thể nhân số request. Nếu client retry 3 lần, gateway retry 3 lần và service retry 3 lần, một request ban đầu có thể tạo tới 27 attempt ở dependency cuối. Chọn một tầng chịu trách nhiệm retry hoặc phối hợp retry budget toàn call tree.

## 21. Timeout, circuit breaker và bulkhead

Timeout giới hạn thời gian chờ của một request. Nó không giới hạn tổng số request đang chạy hoặc ngăn caller mới tiếp tục gọi dependency đang lỗi.

Các cơ chế bổ trợ:

- **Circuit breaker:** tạm ngừng gọi dependency khi tỷ lệ lỗi cao, sau đó thử lại có kiểm soát.
- **Bulkhead:** giới hạn concurrency hoặc pool riêng để lỗi một dependency không chiếm hết tài nguyên của service.
- **Rate limit:** giới hạn tốc độ request.
- **Backpressure:** làm chậm hoặc từ chối công việc mới khi hệ thống không còn khả năng xử lý.
- **Retry budget:** giới hạn phần traffic bổ sung dành cho retry.

Khi timeout tăng, thường cần xem cả pool wait, queue length và concurrency. Nếu chỉ tăng timeout, hệ thống có thể giữ nhiều request treo hơn và làm cạn worker/socket.

## 22. Timeout trong các thư viện HTTP phổ biến

Tên tùy chọn khác nhau giữa thư viện; cần đọc semantics thay vì suy luận chỉ từ tên.

| Nền tảng/API | Cấu hình thường gặp | Ý nghĩa cần chú ý |
| --- | --- | --- |
| Go `net/http` | `http.Client.Timeout` | Giới hạn tổng thời gian request, gồm redirects và đọc response body; context có thể hủy sớm hơn. |
| Go `http.Transport` | `DialContext`, `TLSHandshakeTimeout`, `ResponseHeaderTimeout`, `IdleConnTimeout` | Các giới hạn theo giai đoạn hoặc vòng đời idle connection; `IdleConnTimeout` không phải request deadline. |
| Python Requests | `timeout=(connect, read)` | Connect timeout và read inactivity timeout; tuple này không phải deadline tổng cho toàn bộ download. |
| Python asyncio | `asyncio.timeout()` / `wait_for()` | Hủy task coroutine khi hết thời gian; blocking native/thread work có thể tiếp tục. |
| Java HTTP Client | `HttpRequest.timeout()` | Giới hạn thời gian request theo API; kết quả và cancellation phụ thuộc client implementation. |
| Node.js | `AbortSignal.timeout()` | Tạo signal hủy sau duration; client/operation phải hỗ trợ signal đó để dừng. |
| gRPC | Deadline trong client call/context | Deadline được truyền xuống server; server có thể quan sát cancellation qua context. |

### Python Requests: connect/read không phải total deadline

```python
import requests

response = requests.get(
    "https://api.example.test/items",
    timeout=(0.5, 2.0),  # connect timeout, read inactivity timeout
)
```

Read timeout thường giới hạn khoảng chờ giữa các byte, không giới hạn tổng thời gian tải body nếu dữ liệu vẫn tiếp tục đến. Với request cần deadline tổng thể, phải quản lý deadline ở tầng ứng dụng, kiểm tra thời gian còn lại và hủy/đóng response phù hợp; một lệnh blocking đơn giản không phải lúc nào cũng có thể bị ngắt tức thời.

### Go: tách transport timeout và request deadline

```go
transport := &http.Transport{
    DialContext: (&net.Dialer{
        Timeout: 400 * time.Millisecond,
    }).DialContext,
    TLSHandshakeTimeout:   500 * time.Millisecond,
    ResponseHeaderTimeout: 800 * time.Millisecond,
    IdleConnTimeout:       90 * time.Second,
}

client := &http.Client{
    Transport: transport,
    Timeout:   2 * time.Second,
}
```

Trong ví dụ này, `Client.Timeout` là giới hạn tổng request. `TLSHandshakeTimeout` và `ResponseHeaderTimeout` giới hạn giai đoạn tương ứng. `IdleConnTimeout` chỉ kiểm soát thời gian giữ connection idle trong pool; không phải timeout của request đang chạy.

Không nên cấu hình nhiều timeout mà không biết thứ tự áp dụng. Khi timeout tổng ngắn hơn phase timeout, deadline tổng sẽ kết thúc request trước.

## 23. Quan sát và ghi log timeout

Một log chỉ ghi `request timeout` thường không đủ để tìm nguyên nhân. Nên ghi các trường không nhạy cảm:

- Request/trace ID.
- Dependency hoặc hostname logic.
- Phase bị timeout: pool, DNS, connect, TLS, write, response headers, body.
- Timeout cấu hình và remaining deadline khi phase bắt đầu.
- Duration thực tế của phase.
- Số attempt/retry và backoff đã dùng.
- Cancellation reason: deadline, user, parent hoặc shutdown.
- Connection reuse hay connection mới.
- Protocol/address family khi hữu ích.

Metric nên có:

| Metric | Mục đích |
| --- | --- |
| `request_duration` | Tổng latency so với SLO |
| `phase_duration{phase}` | Xác định giai đoạn chậm |
| `timeout_total{phase}` | Theo dõi timeout theo giai đoạn |
| `pool_wait_duration` | Phát hiện cạn connection pool |
| `inflight_requests` | Theo dõi số request đang chạy |
| `retry_attempts` | Phát hiện retry amplification |
| `cancel_total{reason}` | Phân biệt timeout với user/parent cancellation |
| `deadline_remaining_at_dispatch` | Xem dependency nhận được bao nhiêu ngân sách |

Tránh đưa URL chứa token, authorization header, cookie hoặc payload nhạy cảm vào log/metric label. Label có cardinality cao như full URL hoặc request ID cũng có thể làm hệ thống metric quá tải.

## 24. Kiểm thử timeout và cancellation

Không nên chỉ kiểm thử đường thành công. Hãy mô phỏng lỗi ở từng phase:

1. DNS không trả lời hoặc resolver trả lời chậm.
2. TCP SYN bị drop hoặc server không lắng nghe.
3. TCP connect thành công nhưng TLS handshake bị treo.
4. Server nhận request nhưng trì hoãn response header.
5. Server gửi header rồi dừng giữa response body.
6. Server gửi dữ liệu nhỏ giọt để kiểm tra inactivity timeout.
7. Pool bị giữ hết connection để kiểm tra acquisition timeout.
8. Caller hủy trước deadline và kiểm tra task con có dừng không.
9. Deadline hết trong lúc retry backoff.
10. Response hoàn tất cùng thời điểm cancellation để kiểm tra race.

Sau mỗi thử nghiệm, xác minh socket/connection pool/worker count được thu hồi, không có task mồ côi và retry không vượt ngân sách.

## 25. Quy trình chẩn đoán request timeout

Khi client báo timeout, đi theo thứ tự:

1. Xác định deadline tổng và timeout phase được cấu hình.
2. Đo pool wait; kiểm tra connection leased/idle/pending.
3. Đo DNS lookup; phân biệt resolver API của ứng dụng với lệnh DNS kiểm tra thủ công.
4. Đo TCP connect; kiểm tra route, firewall, SYN retransmission và server listener.
5. Đo TLS handshake; kiểm tra certificate, proxy và TLS log.
6. Đo thời gian gửi request; xem body size và backpressure.
7. Đo time-to-first-byte/response-header; đối chiếu server trace và dependency.
8. Đo tốc độ đọc body và khoảng im lặng giữa các chunk.
9. Kiểm tra request con có nhận deadline/cancellation từ request cha không.
10. Kiểm tra retry count, backoff, idempotency và cleanup sau timeout.

Đối chiếu timestamp/trace ID giữa client, gateway và server để phân biệt request chưa tới server với request đã được xử lý nhưng response không về kịp.

## 26. Các lỗi thiết kế thường gặp

- **Đặt connect timeout nhưng không đặt overall deadline:** request vẫn có thể treo ở TLS, response hoặc body.
- **Mỗi retry nhận timeout mới đầy đủ:** tổng thời gian vượt SLO và caller phải chờ lâu.
- **Dùng read timeout làm total timeout:** stream nhỏ giọt có thể sống vô hạn.
- **Không giới hạn pool wait:** request xếp hàng trước cả khi bắt đầu connect.
- **Dùng wall clock để đo duration:** NTP hoặc chỉnh giờ có thể làm phép tính thời gian sai.
- **Hủy future nhưng blocking work vẫn chạy:** task nền tiếp tục chiếm thread/socket.
- **Không propagate deadline xuống downstream:** orphan work sau khi caller đã timeout.
- **Coi client timeout là server rollback:** server có thể đã commit thao tác.
- **Retry non-idempotent request:** có thể tạo side effect lặp.
- **Nuốt cancellation exception:** chương trình tiếp tục làm việc dù caller đã yêu cầu dừng.
- **Không đóng response body:** connection không được trả về pool hoặc resource bị giữ.
- **Tăng timeout để che pool exhaustion:** request treo lâu hơn và giữ tài nguyên nhiều hơn.

## 27. Bài tập tự kiểm tra

### Bài 1: Phase timeout hay deadline?

Một HTTP client có connect timeout 500 ms và read timeout 2 giây. Có thể kết luận request chắc chắn kết thúc trong 2,5 giây không?

**Lời giải:** Không. DNS, pool wait, TLS, write và nhiều lần đọc body có thể làm tổng thời gian dài hơn. Cần overall deadline và kiểm soát từng phase theo remaining budget.

### Bài 2: Stream nhỏ giọt

Server gửi một byte mỗi 8 giây. Read inactivity timeout là 10 giây. Request có thể chạy bao lâu?

**Lời giải:** Có thể chạy rất lâu vì mỗi byte đến trước khi inactivity timeout hết và timer đọc được reset theo semantics thư viện. Overall deadline mới giới hạn tổng thời gian.

### Bài 3: Chọn clock

Vì sao nên dùng monotonic clock để tính remaining deadline trong một tiến trình?

**Lời giải:** Wall clock có thể nhảy do NTP hoặc chỉnh giờ; monotonic clock phù hợp để đo khoảng thời gian và không bị lùi theo điều chỉnh lịch.

### Bài 4: Client timeout sau khi gửi POST

Client gửi POST tạo đơn hàng rồi timeout khi chờ response. Có thể gửi lại POST ngay không?

**Lời giải:** Không nên retry mù. Server có thể đã tạo đơn và commit nhưng response bị mất. Cần idempotency key hoặc truy vấn trạng thái operation trước khi quyết định retry.

### Bài 5: Hủy coroutine

Một coroutine gọi thư viện resolver blocking trong thread pool. `asyncio` timeout hủy coroutine. Công việc resolver chắc chắn dừng ngay không?

**Lời giải:** Không. Coroutine bị hủy nhưng lời gọi blocking trong thread/native resolver có thể tiếp tục. Cần API resolver bất đồng bộ/có cancellation hoặc giới hạn tài nguyên và chấp nhận semantics của thư viện.

### Bài 6: Deadline propagation

Gateway còn 300 ms nhưng gọi service con với timeout cố định 2 giây. Lỗi thiết kế là gì?

**Lời giải:** Timeout con vượt deadline cha, tạo orphan work sau khi gateway đã bỏ request. Cần truyền remaining budget/deadline và hủy lời gọi con khi parent hết hạn.

### Bài 7: Retry budget

Request còn 120 ms, backoff lần retry tiếp theo là 200 ms. Có nên chờ và retry không?

**Lời giải:** Không. Backoff đã dài hơn remaining deadline; attempt mới không thể hoàn tất trong ngân sách. Trả lỗi deadline thay vì tạo thêm tải.

### Bài 8: Phân loại lỗi TLS

Client nhận lỗi certificate hostname mismatch. Có nên retry nhiều lần với backoff như lỗi mạng không?

**Lời giải:** Thường không. Đây là lỗi xác thực/cấu hình certificate, không phải lỗi transient. Cần sửa hostname hoặc certificate chain; không tắt xác thực để bỏ qua.

## Ghi nhớ

- Một request mạng có nhiều phase: pool, DNS, TCP connect, TLS, write, server processing, response header và body.
- Phase timeout giới hạn một bước; inactivity timeout giới hạn khoảng không có tiến triển; overall deadline giới hạn toàn bộ thao tác.
- Mọi phase và retry phải dùng chung deadline, lấy `remaining = deadline - monotonic_now()`.
- Dùng monotonic clock cho duration trong một process; không truyền raw monotonic timestamp sang máy khác.
- DNS và pool wait có thể nằm ngoài connect timeout; cần đo và giới hạn riêng.
- Connect thành công không có nghĩa TLS, HTTP request hoặc response đã thành công.
- Socket `SO_RCVTIMEO`/`SO_SNDTIMEO` không thay thế overall deadline; nhiều lần đọc nhỏ có thể kéo dài tổng thời gian.
- Deadline phải được truyền xuống dependency và các tác vụ con; ngân sách con không được vượt ngân sách cha.
- Cancellation khác timeout và có thể đến từ user, parent, deadline hoặc shutdown; cần propagate và cleanup đúng cách.
- Client timeout không chứng minh server chưa commit; thao tác không idempotent cần idempotency key hoặc status query.
- Retry chỉ dành cho lỗi phù hợp, phải có backoff/jitter, retry budget và remaining deadline đủ lớn.
- Theo dõi timeout theo phase, pool wait, deadline còn lại, retry và cancellation reason để tìm nguyên nhân thay vì chỉ ghi “request timeout”.
