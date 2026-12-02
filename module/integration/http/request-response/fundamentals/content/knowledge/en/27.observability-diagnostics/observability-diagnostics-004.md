# Tách thời gian client, trung gian và máy chủ để tìm điểm chậm

Khi người dùng báo “API mất hơn một giây”, phép đo ở máy chủ có thể chỉ ghi nhận vài trăm mili giây. Hai con số không nhất thiết mâu thuẫn: HTTP request có thể đi qua trình duyệt, DNS, kết nối mạng, CDN, reverse proxy, API gateway, ứng dụng và các dịch vụ phụ thuộc trước khi response quay về. Mỗi nơi nhìn thấy một **khoảng thời gian khác nhau**.

Bài này thuộc phần **Quan sát và chẩn đoán** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là dùng đúng ngữ nghĩa HTTP request–response và các điểm đo để khoanh vùng nơi phát sinh độ trễ, thay vì mặc định mọi request chậm đều do code phía server.

## 1. Xác định chính xác “chậm” là khoảng thời gian nào

Một thao tác có thể có ba khoảng thời gian cần phân biệt:

1. **Trước HTTP request:** người dùng nhấn nút, JavaScript xử lý sự kiện, đợi tác vụ khác hoặc đợi đến lượt gửi request.
2. **Trong HTTP request–response:** phân giải tên miền, thiết lập hoặc tái sử dụng kết nối, gửi request, chờ byte đầu tiên của response, tải phần body.
3. **Sau HTTP response:** parse JSON, cập nhật trạng thái, render giao diện. Khoảng này ảnh hưởng trải nghiệm nhưng không phải thời gian truyền request–response.

Với một request tuần tự, không có pha chồng lấn, có thể lập ngân sách gần đúng:

```text
Thời gian người dùng cảm nhận
  ≈ chờ trước khi gửi HTTP
  + thời gian HTTP quan sát tại client
  + xử lý và hiển thị sau HTTP

Thời gian HTTP quan sát tại client
  ≈ DNS + thiết lập kết nối + gửi request
  + chờ byte đầu tiên + nhận phần body
```

Đây là **mô hình để chẩn đoán**, không phải công thức cộng cố định cho mọi giao thức. DNS, TCP/TLS có thể bằng 0 khi tái sử dụng kết nối; HTTP/2 ghép nhiều stream trên một kết nối; HTTP/3 dùng QUIC; proxy, cache, redirect và request song song làm các pha khác nhau hoặc chồng lấn.

### Hành trình nhiều chặng

```mermaid
flowchart LR
    C["Client / trình duyệt"] --> N["DNS, mạng, kết nối"]
    N --> E["CDN / reverse proxy / gateway"]
    E -->|"cache MISS / chuyển tiếp"| S["Ứng dụng máy chủ"]
    S --> D["CSDL / API phụ thuộc"]
    D --> S
    S --> E
    E --> N
    N --> C
    E -.->|"cache HIT: trả response ngay"| N
```

Client đo được thời gian toàn hành trình mà nó nhìn thấy. Gateway chỉ thấy request từ lúc đến gateway; ứng dụng chỉ thấy phần xử lý nằm trong phạm vi instrumentation của ứng dụng. Vì vậy **“server xử lý 150 ms” không chứng minh “client phải nhận response sau 150 ms”**.

## 2. Đọc waterfall từ phía client

Trong trình duyệt, mở **Developer Tools → Network**, chọn đúng request và xem tab **Timing**. Tên pha có thể khác giữa các trình duyệt hoặc công cụ, nhưng ý nghĩa thường là:

| Pha | Đang đo gì? | Chậm bất thường gợi ý điều gì? |
|---|---|---|
| Queueing / Stalled | Chờ trước khi được gửi hoặc trước khi có tài nguyên kết nối phù hợp | Giới hạn/kế hoạch ưu tiên request, main thread, connection pool, proxy của client |
| DNS lookup | Phân giải hostname thành địa chỉ IP | DNS resolver, cache DNS, mạng truy cập |
| Initial connection | Thiết lập kết nối, thường là TCP nếu dùng HTTP/1.1 hoặc HTTP/2 qua TLS/TCP | RTT lớn, mất gói, thiết lập kết nối mới liên tục |
| SSL / TLS | Đàm phán bảo mật; với HTTP/3 cơ chế vận hành khác TCP/TLS truyền thống | Handshake, RTT, việc không tái sử dụng kết nối |
| Request sent | Gửi header và body của request lên phía nhận | Upload lớn, băng thông uplink thấp, mạng không ổn định |
| Waiting (TTFB) | Chờ byte đầu tiên của response sau khi gửi request | Mạng, hàng đợi ở trung gian, cache MISS, thời gian ứng dụng, dịch vụ phụ thuộc |
| Content download | Nhận phần body của response | Body lớn, tốc độ download, streaming hoặc phía gửi phát dữ liệu chậm |

**TTFB (Time to First Byte)** là tín hiệu quan trọng nhưng không thể tự nó định vị lỗi. Ở client, TTFB thường bao gồm đường đi request, thời gian tại các proxy/gateway, xử lý server và đường về của byte phản hồi đầu tiên. Nói “TTFB 800 ms nghĩa là code server chạy 800 ms” là kết luận sai.

Một số tình huống phải đọc thêm trước khi so sánh:

- **Redirect (301/302/307/308):** một thao tác có thể gồm nhiều HTTP request; mỗi chặng phát sinh thời gian riêng.
- **Cache:** response từ memory cache, disk cache, service worker, CDN hoặc `304 Not Modified` có hành trình khác với response tạo mới từ ứng dụng. `304` vẫn có thể cần vòng trao đổi với server.
- **CORS preflight:** request `OPTIONS` có thể chạy trước request chính và làm chậm thao tác; cần xem cả hai request.
- **Keep-alive, HTTP/2, HTTP/3:** kết nối tái sử dụng không phải thiết lập lại DNS/TCP/TLS trên mọi request; một số thông số kết nối bằng 0 là bình thường.
- **Truyền tải dạng stream:** byte đầu tiên có thể đến sớm trong khi response body tiếp tục được gửi lâu; cần xem cả TTFB lẫn tổng thời gian.

## 3. Đo thực nghiệm bằng `curl`

Lệnh dưới đây ghi các mốc tích lũy từ đầu một lần transfer. Thay URL bằng endpoint mà bạn được phép kiểm thử; chạy nhiều lần trong cùng điều kiện để quan sát biến động.

```bash
curl -sS -o /dev/null -w \
'status=%{http_code}\nremote_ip=%{remote_ip}\ndns=%{time_namelookup}\ntcp=%{time_connect}\ntls=%{time_appconnect}\nready=%{time_pretransfer}\nfirst_byte=%{time_starttransfer}\ntotal=%{time_total}\nsize_bytes=%{size_download}\n' \
https://api.example.com/products
```

Ví dụ kết quả (đơn vị thời gian: **giây**, số liệu giả định):

```text
status=200
remote_ip=203.0.113.10
dns=0.040000
tcp=0.120000
tls=0.220000
ready=0.220000
first_byte=1.000000
total=1.080000
size_bytes=8192
```

Các mốc `time_*` của `curl` tính từ đầu transfer; **không cộng trực tiếp** chúng với nhau. Trong ví dụ:

| Phần thời gian | Phép tính | Kết quả |
|---|---|---:|
| DNS | `time_namelookup` | 40 ms |
| Kết nối TCP sau DNS | `time_connect - time_namelookup` | 80 ms |
| TLS sau TCP | `time_appconnect - time_connect` | 100 ms |
| Từ lúc sẵn sàng truyền đến byte đầu | `time_starttransfer - time_pretransfer` | 780 ms |
| Tải body sau byte đầu | `time_total - time_starttransfer` | 80 ms |
| **Tổng thời gian** | `time_total` | **1.080 ms** |

Khoảng **780 ms** từ `ready` đến `first_byte` bao gồm cả việc gửi request và chờ response. Từ riêng các mốc này, chưa thể khẳng định mất bao nhiêu mili giây cho upload, proxy hay ứng dụng. Nếu kết nối đã được tái sử dụng, các mốc DNS/kết nối có thể trùng nhau; nếu đi qua proxy hoặc có redirect, cách diễn giải cần tính đến các chặng bổ sung. `time_appconnect` có thể bằng 0 khi không có handshake bảo mật phù hợp.

Để giảm nhiễu, ghi lại cùng lúc phương thức (`GET`, `POST`...), URL/path, status code, protocol, kích thước body, thời điểm thử, vùng mạng, trạng thái cache, có bật redirect (`-L`) hay không và request có dùng connection mới hay không. Chỉ so sánh các lần đo tương đương.

## 4. Tách ba lớp quan sát

| Lớp đo | Bắt đầu/kết thúc thường gặp | Nên ghi lại | Không thể tự kết luận |
|---|---|---|---|
| **Client** | Từ lúc client bắt đầu request đến lúc nhận đủ response; có thể đo thêm render | URL, method, status, protocol, DNS/connect, TTFB, download, retry, tổng thời gian | Mỗi proxy và server đã dùng chính xác bao lâu |
| **Trung gian** (CDN, ingress, gateway, load balancer) | Từ lúc hop nhận request đến lúc chuyển/trả response | Thời gian tại hop, cache HIT/MISS, hàng đợi, thời gian gọi upstream, status upstream, retry | Logic bên trong ứng dụng/DB nếu không có trace từ upstream |
| **Máy chủ** | Từ điểm instrumentation nhận request đến khi hoàn thành công việc đã đo | Thời gian handler, middleware, hàng đợi, DB, API phụ thuộc, serialize, status, trace ID | DNS phía client, toàn bộ đường mạng và thời gian browser render |

Một hệ thống có thể có **nhiều lớp trung gian**. Response `200 OK` chỉ cho biết kết quả HTTP tại nơi nhận; nó không nói request đã được xử lý bởi origin hay được trả ngay từ cache. Header `Age` có thể cho biết tuổi response từ cache; `Via` có thể tiết lộ một số proxy. Các header như `X-Cache` là quy ước riêng của từng hệ thống, có thể không tồn tại hoặc có ý nghĩa khác nhau.

### Dùng ID để nối cùng một request

Gắn một **correlation ID** hoặc sử dụng ngữ cảnh distributed tracing qua `traceparent` (W3C Trace Context). Ghi ID vào log của gateway, service và các service phụ thuộc để nối đúng các bản ghi. Với retry, mỗi lần thử nên có span/request ID riêng và liên hệ với cùng thao tác người dùng để không bị bỏ sót thời gian tích lũy.

Ví dụ các mốc và trường log có ích:

```text
client:  trace_id=7a... method=GET path=/products status=200 total_ms=1080
edge:    trace_id=7a... cache=MISS duration_ms=650 upstream_ms=590
service: trace_id=7a... route=/products status=200 duration_ms=540
db:      trace_id=7a... operation=SELECT duration_ms=390
```

Đây chỉ là các số đo **tại những phạm vi khác nhau**. `edge.duration_ms` không nhất thiết cộng được vào `service.duration_ms`, vì thời gian ở edge đã có thể bao gồm thời gian chờ service. Cần xem quan hệ cha–con của span và đường găng (**critical path**) để tránh cộng trùng.

### Đo trong ứng dụng bằng đồng hồ đơn điệu

Đo duration bên trong mỗi tiến trình bằng đồng hồ **monotonic** (ví dụ `System.nanoTime()` trong Java), không trừ hai giá trị đồng hồ hệ thống có thể bị chỉnh giờ:

```java
long started = System.nanoTime();
try {
    // Xử lý HTTP request và gọi các thành phần phụ thuộc.
    handleRequest();
} finally {
    long elapsedMs = java.util.concurrent.TimeUnit.NANOSECONDS
            .toMillis(System.nanoTime() - started);
    // Ghi route, method, status, traceId, elapsedMs vào telemetry.
}
```

Đo riêng các thao tác lớn như chờ connection pool, query database, gọi API khác, encode/serialize body. Đặt tên metric rõ phạm vi: `handler_ms`, `db_ms`, `upstream_ms`, `response_write_ms`; “server time” chung chung dễ gây nhầm. Khi truyền stream, cần xác định duration của server kết thúc lúc **phát header**, **phát byte cuối**, hay **đóng stream**.

### Đưa một phần số đo server về client

Server có thể trả header chuẩn `Server-Timing`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Server-Timing: app;dur=540, db;dur=390
```

`dur` tính bằng mili giây, giúp trình duyệt hiển thị một phần thời gian xử lý ứng dụng và cơ sở dữ liệu. Trong ví dụ, `db` nằm **bên trong** `app`, nên không cộng `540 + 390`. Chỉ công bố thông tin an toàn; cấu hình proxy/CDN có thể thay đổi hoặc loại bỏ header. Với tài nguyên khác origin, API Performance/Resource Timing chỉ lộ đầy đủ các trường khi chính sách như `Timing-Allow-Origin` cho phép; nếu không, nhiều trường có thể bị ẩn hoặc bằng 0.

Có thể kiểm tra nhanh một resource cùng origin trong browser:

```javascript
const entry = performance.getEntriesByType('resource')
  .find((r) => r.name.includes('/products'));

if (entry) {
  console.table({
    dnsMs: entry.domainLookupEnd - entry.domainLookupStart,
    connectMs: entry.connectEnd - entry.connectStart,
    requestToFirstByteMs: entry.responseStart - entry.requestStart,
    downloadMs: entry.responseEnd - entry.responseStart,
    totalMs: entry.responseEnd - entry.startTime,
  });
}
```

`requestToFirstByteMs` ở đây **bao gồm thời gian gửi request**, vì mốc bắt đầu là `requestStart`; không được đánh đồng tuyệt đối với pha “Waiting (TTFB)” trên giao diện DevTools. API này không đo trực tiếp thời gian render sau response.

## 5. Ví dụ điều tra: response 1.080 ms, service 540 ms

Giả sử một request `GET /products` có tổng thời gian tại client là **1.080 ms**. Waterfall và trace cho thấy:

| Vùng quan sát | Thành phần | Thời gian |
|---|---|---:|
| Client | DNS | 40 ms |
| Client | TCP | 80 ms |
| Client | TLS | 100 ms |
| Client | Gửi request | 20 ms |
| Client | Chờ byte đầu tiên sau khi đã gửi | 760 ms |
| Client | Tải response body | 80 ms |
| **Client** | **Tổng** | **1.080 ms** |
| Server trace | Thời gian toàn handler | 540 ms |
| Bên trong handler | Truy vấn database | 390 ms |
| Bên trong handler | API phụ thuộc | 70 ms |
| Bên trong handler | Logic khác (minh họa không chồng lấn) | 80 ms |

Với giả định ba công việc bên trong handler chạy tuần tự, `390 + 70 + 80 = 540 ms`. Trong khi đó, **760 ms chờ byte đầu tại client** còn bao gồm việc request đi qua mạng/trung gian và response header quay về. Phần chênh lệch không thể gắn nhãn “mạng = 220 ms” nếu chưa có điểm đo trung gian tương ứng.

Các phép đo đủ để ưu tiên điều tra database, vì truy vấn chiếm phần lớn duration của handler. Tiếp theo, xem trace truy vấn, thời gian chờ connection pool, execution plan và phân bố p95 của truy vấn. Nếu tối ưu được query từ 390 ms xuống 90 ms trong cùng điều kiện và các phần khác không đổi, thời gian handler có thể giảm xấp xỉ **300 ms**; cần đo lại từ client để xác minh tác động thực tế. Đồng thời, kiểm tra hop trung gian để giải thích phần thời gian ngoài handler.

## 6. Nhận diện điểm chậm từ tổ hợp tín hiệu

| Tín hiệu đo được | Giả thuyết ưu tiên | Cách xác minh tiếp |
|---|---|---|
| DNS/connect/TLS tăng, handler vẫn nhanh | Đường mạng hoặc thiết lập kết nối | So sánh theo mạng/vùng địa lý, kết nối mới so với tái sử dụng, RTT và lỗi handshake |
| TTFB cao; gateway cũng ghi upstream cao | Service chậm hoặc chờ phụ thuộc | Trace handler, DB, API khác, queue và connection pool |
| TTFB cao; service nhanh nhưng gateway mất nhiều thời gian | Queue, retry, proxy, đường đi upstream hoặc phản hồi về client | Đọc log từng hop, cache status, số lần retry và thời gian chuyển tiếp |
| TTFB nhanh; content download lâu | Body lớn, mạng download chậm hoặc streaming | Kiểm tra `Content-Length`/kích thước thực, nén, băng thông và thời gian server ghi dữ liệu |
| Network kết thúc nhanh; giao diện vẫn hiện chậm | Parse, JavaScript hoặc render | Performance profiler của browser, Long Tasks, thời gian xử lý sau response |
| Chỉ p95/p99 tăng, median ổn | Sự cố theo tải, tài nguyên tranh chấp, retry hoặc một số vùng mạng | Phân nhóm theo instance, route, vùng, tải, cache HIT/MISS, status và retry |

**Status code** là một chiều bổ sung của chẩn đoán: `429` có thể đi cùng rate limiting; `502/503/504` có thể đi cùng lỗi/timeout ở gateway hoặc upstream; `408` phản ánh timeout ở tầng HTTP. Không suy nguyên nhân chỉ từ mã, và không bỏ request lỗi hoặc timeout khỏi thống kê độ trễ.

## 7. Quy trình điều tra có thể lặp lại

1. **Định nghĩa triệu chứng:** thao tác nào chậm, từ điểm bắt đầu nào đến điểm kết thúc nào, ở route/method/status nào, bao nhiêu lần; xem cả p50, p95, p99 và tỷ lệ lỗi.
2. **Đo tại client:** lấy một waterfall hoặc Resource Timing đáng tin cậy; ghi TTFB, tổng request, body size, redirect, cache, CORS preflight, số lần retry và thời gian render sau response.
3. **Lấy request/trace ID:** dùng ID để tra đúng lượt request ở CDN, gateway, ứng dụng và phụ thuộc. Với retry, tra từng attempt.
4. **Đo từng hop:** kiểm tra thời gian toàn hop và thời gian gọi upstream; tách cache HIT với MISS, xem queue và timeout. Không trừ timestamps tuyệt đối giữa các máy nếu chưa đồng bộ đồng hồ.
5. **Đi sâu vào server:** quan sát span của handler, DB, API phụ thuộc và chờ tài nguyên; đối chiếu đường găng để không cộng trùng các span chạy song song.
6. **Thay đổi một nguyên nhân và đo lại:** so sánh trên cùng method, kích thước body, route, tình trạng kết nối/cache và điều kiện tải; xác nhận cả latency tại client lẫn telemetry phía server.

### Những bẫy thường gặp

- **Lấy `client_total - server_duration` làm “network latency”:** phần dư còn gồm DNS/kết nối, proxy, cache, hàng đợi, transfer và các khoảng đo khác nhau. Chỉ suy luận chắc chắn khi ranh giới và span đã khớp.
- **Trừ thời gian từ hai đồng hồ khác máy:** clock skew, NTP điều chỉnh giờ hoặc múi giờ có thể làm mốc thời gian lệch nhau. Dùng đồng hồ monotonic để đo duration trong một tiến trình; distributed trace cần ngữ cảnh chung và xử lý sai lệch đồng hồ.
- **Cộng toàn bộ span hoặc Server-Timing:** span cha có thể bao các span con; các lời gọi song song cũng có thể chồng lấn. So sánh đường găng thay vì tổng thô.
- **Chỉ lấy request thành công:** timeout, cancel, retry hoặc response lỗi có thể chính là nhóm chậm nhất và phải được phân tích riêng.
- **So sánh cache HIT với MISS hoặc cold với warm connection:** hai trường hợp đi qua các chặng khác nhau; cần phân nhóm trước khi kết luận.
- **Chỉ tối ưu p50:** người dùng thường phàn nàn về đuôi phân bố p95/p99; phải kiểm tra theo route, region, client network, instance và thời điểm tải cao.

## 8. Tự kiểm tra kiến thức

**Tình huống A.** Client báo TTFB 900 ms, ứng dụng ghi handler 120 ms. Có thể kết luận mạng mất 780 ms không?

Không. Phần còn lại có thể gồm đường mạng, thời gian proxy/gateway, queue, retry, chênh lệch phạm vi của phép đo và thời gian gửi request. Cần thêm telemetry của các hop và trace cho cùng một attempt.

**Tình huống B.** `curl` trả `time_namelookup=0.030`, `time_connect=0.100`, `time_appconnect=0.190`, `time_starttransfer=0.680`, `time_total=0.730`. TCP và TLS tốn bao nhiêu?

Trong phép đo giả định không có chặng đặc biệt: TCP sau DNS xấp xỉ `0.100 - 0.030 = 0.070 s` (70 ms), TLS sau TCP xấp xỉ `0.190 - 0.100 = 0.090 s` (90 ms); phần tải body sau byte đầu xấp xỉ 50 ms. Không cộng trực tiếp các mốc tích lũy.

**Tình huống C.** Header `Server-Timing: app;dur=400, db;dur=300` cho biết tổng server là 700 ms?

Không. Nếu truy vấn database diễn ra bên trong phạm vi `app`, 300 ms đã nằm trong 400 ms; phải hiểu quan hệ giữa các span trước khi cộng thời gian.

**Ghi nhớ:** Muốn xác định chỗ chậm của một HTTP request–response, hãy luôn nêu rõ **ai đo, đo từ mốc nào đến mốc nào, cùng request nào và có bước trung gian nào**. Waterfall chỉ điểm nghi vấn; trace và metric tại từng hop mới giúp xác minh nguyên nhân.
