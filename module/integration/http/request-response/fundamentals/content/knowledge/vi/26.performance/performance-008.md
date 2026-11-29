# Tác động của khoảng cách mạng, mất gói và các chặng trung gian

Trong chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, chúng ta theo dõi trọn hành trình HTTP request–response: từ URL và DNS đến kết nối, method, status code, header, body và cách client nhận phản hồi. Một API có thể xử lý trong 15 ms ở server nhưng người dùng vẫn đợi hàng trăm mili-giây. Nguyên nhân có thể nằm ở **khoảng cách truyền tín hiệu**, **mất gói** hoặc **các chặng trung gian** trên đường đi và về. Hiểu các yếu tố đó còn giúp đọc đúng cache, redirect, content negotiation và lỗi truyền tải trong hệ thống client–server.

Bài này tập trung vào câu hỏi: **Vì sao cùng một endpoint trả về cùng nội dung nhưng thời gian hoàn tất khác nhau rất nhiều theo vị trí người dùng, chất lượng mạng và đường đi?**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt RTT, băng thông, độ trễ lan truyền, thời gian xếp hàng và thời gian xử lý.
2. Giải thích khoảng cách ảnh hưởng thế nào đến DNS, thiết lập TCP/TLS/QUIC, TTFB và thời gian truyền dữ liệu.
3. Phân tích mất gói ảnh hưởng đến TCP, HTTP/1.1, HTTP/2 và HTTP/3, đặc biệt với request đồng thời và độ trễ p95/p99.
4. Phân biệt router, NAT, firewall, proxy, load balancer và CDN; nhận ra chặng nào có thể thêm độ trễ hoặc giảm độ trễ.
5. Dùng Network DevTools, `curl`, `ping` và `traceroute`/`tracert` để điều tra có cơ sở, tránh kết luận sai từ một phép đo.

## 1. Bản đồ hành trình: request không đi thẳng từ client đến ứng dụng

Một giao dịch HTTPS có thể đi qua nhiều lớp và nhiều vị trí:

```mermaid
flowchart LR
    C[Client / trình duyệt] --> N[DNS và mạng truy cập]
    N --> R[Router / ISP / peering]
    R --> E[CDN / WAF / reverse proxy]
    E --> L[Load balancer]
    L --> A[Ứng dụng HTTP]
    A --> D[Cơ sở dữ liệu / dịch vụ nội bộ]
    D --> A
    A --> L
    L --> E
    E --> R
    R --> C
```

Đây chỉ là **một cấu trúc minh họa**. Đường request và response thực tế có thể khác nhau; CDN có thể trả kết quả ngay tại edge mà không liên lạc với origin; TLS có thể kết thúc tại proxy hoặc load balancer; DNS thường là một giao dịch riêng và có thể đã được cache trước đó. Các router trung gian chuyển tiếp gói IP, không nhất thiết đọc được nội dung HTTP bên trong TLS.

Khi nhìn thời gian ở client, cần tách ít nhất bốn thành phần:

| Thành phần | Bản chất | Ví dụ nguồn gây chậm |
| --- | --- | --- |
| **Propagation delay** (lan truyền) | Tín hiệu cần thời gian vật lý để đi qua cáp hoặc sóng | Client cách vùng máy chủ hàng nghìn km |
| **Transmission/serialization delay** | Thời gian đưa số bit lên đường truyền ở một liên kết | Đường lên 10 Mb/s phải gửi body lớn |
| **Queueing delay** (xếp hàng) | Gói chờ tại router, thiết bị mạng hoặc ứng dụng | Wi-Fi/4G đông người, nghẽn uplink, hàng đợi proxy |
| **Processing delay** | Thiết bị hoặc ứng dụng xử lý trước khi chuyển tiếp/trả lời | TLS termination, WAF kiểm tra, truy vấn database |

Các thành phần trên cùng ảnh hưởng đến thời gian tổng, nhưng cách xử lý khác nhau. **Tăng băng thông không làm tín hiệu đi nhanh hơn tốc độ lan truyền**, còn đặt ứng dụng gần người dùng có thể không giải quyết một truy vấn database quá chậm.

## 2. Khoảng cách mạng: mỗi lượt đi-về đều có giá

### 2.1. RTT là gì và vì sao không thể bằng 0?

**RTT (round-trip time)** là thời gian để tín hiệu đi từ đầu gửi đến đầu nhận và nhận lại một tín hiệu phản hồi. RTT đo được phụ thuộc điểm đo, giao thức và thời điểm đo: RTT của `ping`, thời gian bắt tay TCP và thời gian HTTP không nhất thiết bằng nhau.

Trong cáp quang, tín hiệu thường truyền với tốc độ xấp xỉ **200.000 km/s**, thấp hơn tốc độ ánh sáng trong chân không. Nếu hai đầu cách nhau **1.000 km theo chiều dài sợi quang giả định**, chỉ riêng lan truyền đã cần khoảng:

```text
Một chiều: 1.000 km / 200.000 km/s = 0,005 s = 5 ms
Khứ hồi:  2 × 5 ms = 10 ms
```

**10 ms là cận dưới gần đúng do vật lý**, chưa gồm đường vòng cáp, router, thiết bị truyền dẫn, xếp hàng hay thời gian đối tác xử lý. Không được dùng khoảng cách đường chim bay để suy ra chính xác RTT: tuyến cáp có thể vòng qua các điểm nối, biên giới hoặc trung tâm trao đổi lưu lượng. Kết nối vô tuyến, vệ tinh và các loại đường truyền khác có đặc tính riêng.

### 2.2. RTT cộng dồn trong các bước giao tiếp

Với một kết nối HTTPS **mới** qua TCP, thời gian trước khi nhận dữ liệu ứng dụng có thể bao gồm:

1. Phân giải DNS nếu chưa có kết quả cache.
2. Bắt tay TCP, thường cần khoảng **1 RTT**.
3. Bắt tay TLS; với TLS 1.3 đầy đủ thường cần thêm **1 RTT** trước dữ liệu ứng dụng thông thường, ngoài một số cơ chế tối ưu hoặc trường hợp tái sử dụng.
4. Gửi HTTP request và đợi byte phản hồi đầu tiên, tối thiểu bị chi phối bởi đường đi mạng và thời gian ứng dụng xử lý.

Đó là lý do request JSON vài trăm byte vẫn có thể chậm khi server ở xa. Nếu **kết nối đã mở và được tái sử dụng** thì không cần trả lại toàn bộ chi phí TCP/TLS mỗi lần; nếu DNS đã cache cũng không cần đo lại truy vấn DNS. HTTP/2 cho phép nhiều stream trên một kết nối TCP, còn HTTP/3 dùng QUIC tích hợp TLS 1.3, thường hoàn tất thiết lập lần đầu với **1 RTT** trong điều kiện bình thường; một số kết nối được nối lại có thể dùng 0-RTT khi được hỗ trợ và an toàn trước replay. Không nên biến các con số này thành công thức cứng cho mọi mạng.

Ví dụ giả định, request trả về JSON 1 KiB và server xử lý 20 ms:

| Thành phần gần đúng | Mạng A: RTT 20 ms | Mạng B: RTT 120 ms |
| --- | ---: | ---: |
| TCP handshake, nếu kết nối mới | ~20 ms | ~120 ms |
| TLS 1.3 full handshake qua TCP | ~20 ms | ~120 ms |
| Request → response bắt đầu, chưa kể xử lý | ~20 ms | ~120 ms |
| Server xử lý | 20 ms | 20 ms |
| **Tổng minh họa trước khi có byte đầu** | **~80 ms** | **~380 ms** |

Ví dụ bỏ qua DNS, truyền body, xếp hàng, overhead và các cách tối ưu thiết lập kết nối. Nó chỉ cho thấy **ba lượt RTT** có thể làm chênh lệch rất lớn dù CPU server và payload giống nhau. Với kết nối ấm, chênh lệch do handshake giảm, nhưng phần RTT của request vẫn còn.

### 2.3. Băng thông không đồng nghĩa với độ trễ

Xét hai đường truyền đều có băng thông 100 Mb/s: một đường RTT 10 ms, đường kia 100 ms. Một response nhỏ sau khi kết nối ấm thường nhạy với RTT hơn. Một body lớn lại chịu thêm ảnh hưởng của thông lượng hữu ích, cửa sổ truyền và cơ chế tắc nghẽn.

Khái niệm quan trọng là **bandwidth-delay product (BDP)**:

```text
BDP = băng thông × RTT
100 Mb/s × 0,08 s = 8 Mb ≈ 1 MB dữ liệu đang trên đường truyền
```

Ở mức lý tưởng, đường 100 Mb/s với RTT 80 ms cần xấp xỉ 1 MB dữ liệu đang được truyền nhưng chưa xác nhận để sử dụng hết dung lượng. Nếu cửa sổ gửi/nhận hiệu dụng quá nhỏ hoặc thuật toán mới bắt đầu tăng tốc, ứng dụng có thể không đạt 100 Mb/s dù liên kết ghi “100 Mb/s”. BDP **không phải** kích thước body tối thiểu và không dự đoán chính xác tốc độ khi có mất gói.

### 2.4. Chuyển hướng cũng làm tăng lượt khứ hồi

Với mỗi redirect như `301`, `302`, `307` hoặc `308`, client phải nhận phản hồi trước khi quyết định gửi request tới URL mới. Nếu mục tiêu nằm ở host khác, có thể phát sinh thêm DNS, TCP/TLS hoặc QUIC handshake. Một chuỗi `http://` → `https://` → host mới → đường dẫn cuối có thể khiến người dùng chờ lâu hơn nhiều so với gọi thẳng URL đích.

Khi đo, cần ghi rõ **chuỗi `Location`**, số redirect, status code và thời gian từng hop ở mức HTTP. Đừng nhầm “hop” của redirect với **hop IP/router** trên đường truyền: đây là hai khái niệm khác nhau.

## 3. Mất gói: một ít phần trăm có thể gây chậm rất nhiều

### 3.1. Mất gói là gì?

**Packet loss** xảy ra khi gói không đến đích hoặc không được nhận đúng lúc để tiếp tục xử lý. Nguyên nhân có thể gồm nhiễu vô tuyến, buffer router đầy, nghẽn mạng, lỗi đường truyền hoặc chính sách thiết bị trung gian. Việc một gói ICMP không được trả lời **không đủ** chứng minh gói TCP/QUIC ứng dụng bị mất; thiết bị có thể ưu tiên hoặc hạn chế ICMP.

Không phải mọi trường hợp kết nối chậm đều có mất gói. **Jitter** (biến động độ trễ), hàng đợi dài (*bufferbloat*), băng thông thấp hoặc server xử lý không ổn định cũng có thể tạo ra thời gian phản hồi rất khác nhau.

### 3.2. TCP truyền lại, giảm tốc và head-of-line blocking

TCP cung cấp luồng byte có thứ tự và độ tin cậy. Nếu một đoạn dữ liệu mất, TCP có thể phát hiện qua ACK/SACK và truyền lại; khi nghi ngờ nghẽn mạng, thuật toán điều khiển tắc nghẽn thường giảm tốc độ gửi. Nếu không có đủ tín hiệu để phát hiện nhanh, phải đợi bộ hẹn giờ truyền lại, khiến độ trễ tăng thêm đáng kể.

Giả sử response HTTP/2 chứa frame của hai request A và B trên **một kết nối TCP**. Một đoạn TCP bị thiếu dù chứa byte của A vẫn có thể khiến B chưa được chuyển đầy đủ đến tầng HTTP dù các gói tới sau đã đến. Đây là **TCP-level head-of-line blocking (HOL)**:

```text
Dòng byte TCP nhận: [A1][B1][MẤT A2][B2][A3]...
                              ↑
Ứng dụng phải đợi đoạn byte bị thiếu trước khi có thể
đọc tiếp các byte đến sau trên cùng kết nối TCP.
```

Điều này khác vấn đề xếp hàng response ở HTTP/1.1: một kết nối HTTP/1.1 được dùng theo cách thông thường cũng thường phải hoàn thành response trước rồi mới tiến tới response tiếp theo. HTTP/2 multiplex nhiều stream và tránh kiểu xếp hàng HTTP đó, nhưng các stream vẫn dùng chung luồng byte TCP. HTTP/1.1 có thể mở nhiều TCP connection, nên mức ảnh hưởng cũng tùy số kết nối đang dùng.

### 3.3. HTTP/3 dùng QUIC: giảm ảnh hưởng mất gói giữa các stream

HTTP/3 vận hành trên QUIC, truyền qua UDP nhưng **QUIC tự thực hiện** đảm bảo tin cậy, thứ tự byte **trong từng stream**, phát hiện mất gói và điều khiển tắc nghẽn. Nếu một gói mang dữ liệu stream A bị mất, dữ liệu stream B trên cùng kết nối có thể tiếp tục đến ứng dụng mà không phải đợi phần thiếu của A. Đây là một lợi thế quan trọng khi nhiều request/response chạy đồng thời trên mạng có loss.

Tuy nhiên:

- Dữ liệu **bên trong chính stream A** vẫn phải được khôi phục đúng thứ tự; tải một tệp qua một stream không miễn nhiễm với mất gói.
- Các stream QUIC vẫn chia sẻ đường truyền, giới hạn flow control và congestion control; mất gói có thể khiến tốc độ tổng thể giảm.
- HTTP/3 có chi phí xử lý và đặc điểm triển khai khác TCP, nên không có bảo đảm nhanh hơn HTTP/2 trên mọi mạng.
- UDP/QUIC đôi khi bị thiết bị trung gian chặn hoặc giới hạn; client cần quan sát việc lựa chọn giao thức hoặc fallback thực tế.

### 3.4. Ảnh hưởng lên p95/p99 và trải nghiệm người dùng

Nếu chỉ nhìn **trung bình**, một kết nối có mất gói ngẫu nhiên có thể trông “vẫn ổn”. Nhưng chỉ một đợt truyền lại đúng lúc tải font, CSS, dữ liệu bắt buộc cho giao diện hoặc request thanh toán có thể đẩy người dùng vào nhóm phản hồi chậm nhất. Vì vậy cần đọc **p50**, **p95**, đôi khi **p99** và tỉ lệ lỗi/time-out, bên cạnh thông lượng.

Ví dụ minh họa (không phải kết quả benchmark): 100 lần gọi API có 95 lần hoàn thành trong 90–130 ms, nhưng 5 lần phải truyền lại và mất 450–900 ms. Trung bình tăng vừa phải, còn p95/p99 thể hiện rõ trải nghiệm không ổn định. Nếu server có nhiều lần retry ở tầng ứng dụng, thời gian cuối cùng còn có thể tăng nữa.

### 3.5. Mất gói không đồng nghĩa được phép gửi lặp request tùy ý

TCP/QUIC truyền lại **gói dữ liệu giao thức** là cơ chế bên dưới; nó không tự đồng nghĩa với việc thực thi lại `POST` ở server. Ngược lại, một HTTP client/gateway tự retry khi timeout có thể phát lại **cả HTTP request**, và server có thể đã xử lý request đầu tiên nhưng response bị mất.

Với hoạt động thay đổi trạng thái, hãy phân biệt `GET`/`HEAD` (được định nghĩa an toàn), các method idempotent theo ngữ nghĩa HTTP như `PUT`/`DELETE` và các thao tác `POST` có thể tạo hiệu ứng lặp. Cần thiết kế idempotency key hoặc cơ chế chống trùng khi nghiệp vụ yêu cầu; timeout không chứng minh server chưa xử lý. Một phản hồi `504 Gateway Timeout` cũng có thể do gateway chờ upstream quá lâu, không đủ để kết luận request chưa được backend thực thi.

## 4. Các chặng trung gian: vừa là nguồn trễ, vừa là cách tối ưu

### 4.1. “Hop” IP khác “hop” ứng dụng

**Hop IP** thường chỉ bước chuyển qua router giữa client và đích. `traceroute`/`tracert` cố gắng quan sát các bước này bằng cách thay đổi TTL/hop limit. **Hop ứng dụng** là một nơi thực sự tiếp nhận/đọc/chuyển tiếp giao dịch HTTP, ví dụ reverse proxy, API gateway hoặc CDN. Không phải router IP nào cũng giải mã HTTPS; ngược lại, một reverse proxy có thể nằm sau nhiều router.

**Số hop thấp không tự động nhanh hơn.** Một tuyến 12 hop đường dài có thể có RTT tốt hơn tuyến 6 hop bị nghẽn. Một thiết bị không trả lời traceroute không có nghĩa request HTTP bị mất ở đó.

### 4.2. Vai trò và tác động của từng thành phần

| Chặng | Vai trò | Có thể thêm độ trễ | Có thể giúp hiệu năng |
| --- | --- | --- | --- |
| Router, ISP, peering | Định tuyến và chuyển tiếp IP | Đường vòng, nghẽn, hàng đợi | Chọn tuyến gần và ít nghẽn |
| NAT/firewall | Chuyển địa chỉ, quản lý phiên, lọc lưu lượng | Kiểm tra trạng thái, giới hạn phiên, timeout | Bảo vệ và duy trì tuyến truy cập hợp lệ |
| WAF/API gateway | Kiểm tra, xác thực, hạn chế yêu cầu | Phân tích rule, gọi auth, rate limit | Chặn traffic xấu trước khi vào ứng dụng |
| Reverse proxy/load balancer | Kết thúc TLS, chuyển tiếp và phân phối request | Thêm hàng đợi hoặc hop tới upstream | Connection pooling, chọn backend khỏe, offload TLS |
| CDN/edge cache | Phục vụ nội dung từ điểm gần người dùng | Cache miss khiến edge phải gọi origin | Cache hit tránh đường dài đến origin |
| Proxy doanh nghiệp/VPN | Định tuyến qua hệ thống trung gian | Đường vòng, kiểm tra, đóng gói thêm | Có thể tối ưu chính sách/tuyến trong mạng cụ thể |

Một hệ thống có thể gộp nhiều vai trò trong cùng thiết bị hoặc dịch vụ. Không thể quy một con số trễ cố định cho “mỗi proxy”: proxy gần, cache hit có thể giảm thời gian hàng trăm mili-giây; proxy xa, cache miss hoặc bị quá tải có thể làm chậm hơn.

### 4.3. CDN: đưa dữ liệu lại gần, nhưng cần hiểu cache hit/miss

Giả sử người dùng ở vùng A, origin ở vùng B rất xa. Với ảnh tĩnh có thể cache, request tới CDN edge gần A có thể nhận `200 OK` (hoặc phản hồi phù hợp cache) trực tiếp từ edge. Client không cần đợi vòng mạng đến B trên mỗi lần tải. Nhưng khi **cache miss**, edge phải lấy nội dung từ origin; lần đầu vẫn chịu độ trễ đường dài. Đối với dữ liệu cá nhân hóa hoặc không thể cache, CDN vẫn có thể giúp đường truyền và TLS, song không thể tự tạo ra phản hồi ứng dụng mà nó chưa có.

Khi phân tích, cần quan sát `Cache-Control`, `ETag`, `Last-Modified`, `Age`, `Vary` và các header cache riêng của CDN **nếu có**. Không nên suy luận cache hit chỉ từ mã `200`. Một `304 Not Modified` giúp tránh tải lại body lớn nhưng client vẫn có thể phải đi một lượt mạng tới nơi xử lý revalidation. Với fresh cache, browser hoặc edge có thể không phải gọi origin.

### 4.4. Content negotiation làm thay đổi byte và cách cache

Client có thể gửi `Accept-Encoding: br, gzip`, `Accept-Language: vi` hoặc header `Accept` để thương lượng representation. Server/CDN có thể trả các body khác nhau và dùng `Vary` để chỉ ra trường request ảnh hưởng đến lựa chọn response. Hai request tới cùng URL có thể có **kích thước body, cache key và TTFB khác nhau**.

Ví dụ:

```http
GET /docs HTTP/1.1
Host: example.test
Accept-Encoding: gzip
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding, Accept-Language
Cache-Control: public, max-age=300

...body HTML đã nén...
```

Nếu phép đo A nhận HTML gzip từ CDN cache, còn phép đo B nhận HTML chưa nén từ origin, không thể kết luận chênh lệch chỉ do khoảng cách. `Content-Encoding` tác động body; HPACK/QPACK của HTTP/2/HTTP/3 nén header và là cơ chế khác.

### 4.5. Chặng trung gian có thể trả status code thay origin

Một `301` có thể đến từ reverse proxy; `403` có thể do WAF; `429 Too Many Requests` có thể do rate limit tại gateway; `502 Bad Gateway`/`504 Gateway Timeout` thường xuất hiện khi proxy gặp lỗi hoặc không nhận response upstream kịp. Cùng status code không luôn xác định được thành phần nào tạo ra lỗi nếu không có log và tracing.

Để khoanh vùng, cần đối chiếu **request ID/correlation ID**, log CDN/gateway, access log ứng dụng, thời gian kết nối upstream và phân phối lỗi theo vùng người dùng. Không nên tắt bảo vệ gateway chỉ để thử “xem có nhanh hơn không” trên hệ thống thực tế; dùng môi trường kiểm thử và kiểm soát thay đổi.

## 5. Tương tác giữa khoảng cách, loss và kích thước workload

Ba yếu tố này thường kết hợp thay vì tác động độc lập:

| Tình huống | Triệu chứng dễ thấy | Cơ chế đáng kiểm tra |
| --- | --- | --- |
| API JSON nhỏ, client xa server | TTFB cao ngay cả khi CPU server thấp | RTT, cold handshake, DNS, redirect |
| Ảnh/video lớn qua đường chậm | Body download kéo dài, TTFB có thể bình thường | Băng thông, BDP, congestion, cache/CDN |
| Nhiều API request nhỏ trên mạng có loss | Waterfall có đuôi dài, p95 tăng | Chờ stream, retransmission, HOL, giới hạn concurrency |
| CDN edge có cache hit | TTFB thấp và ít traffic về origin | Khoảng cách ngắn, cache key, TTL |
| CDN edge cache miss hoặc proxy gọi backend xa | Có request nhanh, có request rất chậm | Origin fetch, upstream connection, cache miss |
| VPN hoặc proxy đặt ở vùng khác | Một nhóm người dùng chậm bất thường | Đường vòng mạng, gateway, DNS, policy routing |
| Một địa phương gặp `502/504` | Lỗi khu vực dù ứng dụng vẫn khỏe ở nơi khác | Edge, kết nối tới origin, timeout upstream |

**Ví dụ so sánh có điều kiện:** Một cửa hàng điện tử phục vụ người dùng từ hai vùng. Cùng `GET /products/123`, server log ghi xử lý 12 ms. Vùng gần có RTT tới endpoint 18 ms; vùng xa có RTT 140 ms và đôi lúc mất gói. Nếu ở vùng xa có thêm redirect qua host trung gian, việc người dùng chờ lâu hơn là hợp lý ngay cả khi logic API giống hệt. Thay đổi ưu tiên điều tra sẽ là giảm redirect, kiểm tra định tuyến và cache hợp lệ, đặt edge phù hợp, xem retransmission; tối ưu 2 ms ở query database có thể không phải vấn đề lớn nhất.

## 6. Thực hành điều tra với công cụ phổ biến

### 6.1. Xác minh giao dịch HTTP trước khi đo mạng

Chọn một endpoint thuộc hệ thống thử nghiệm mà bạn kiểm soát. Ghi lại URL cuối, method, status, protocol thực tế, kích thước body, nội dung `Cache-Control`, `Content-Encoding`, `Location` và các header proxy/CDN nếu được cung cấp. Với request có dữ liệu riêng tư hoặc side effect, chỉ dùng test data. Nếu cùng URL trả hai representation khác nhau thì phải chuẩn hóa `Accept*`/cookie trước khi so sánh.

Trong Chrome/Edge/Firefox DevTools → **Network**, quan sát **Timing** và **Waterfall**:

- **DNS**: nếu có lookup chưa được cache.
- **Connection / SSL**: thời gian tạo kết nối mới; có thể vắng trong request dùng kết nối sẵn.
- **Waiting / TTFB**: khoảng chờ trước byte đầu, bao gồm transit mạng và thời gian ở server/proxy, không chỉ mã nguồn backend.
- **Content download**: thời gian nhận body; dài có thể do body lớn, liên kết chậm, loss hoặc client xử lý/giới hạn nhận.
- **Protocol, Status, Remote Address** nếu công cụ cung cấp: giúp xác thực route và giao thức thực tế.

Các mốc browser có thể thay đổi theo browser, cache, service worker và việc connection được tái sử dụng. `Server-Timing` (nếu server thiết lập) hữu ích để đối chiếu một phần thời gian backend, nhưng header này chỉ phản ánh các thành phần mà server/proxy chọn công bố.

### 6.2. Đo DNS, kết nối, TLS, TTFB và total với curl

Thay `https://your-test-host.example/api/ping` bằng endpoint thử nghiệm thực tế:

```bash
curl -sS -o /dev/null \
  -w 'ip=%{remote_ip} protocol=%{http_version} status=%{http_code}\nDNS=%{time_namelookup}s TCP=%{time_connect}s TLS=%{time_appconnect}s TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' \
  'https://your-test-host.example/api/ping'
```

Trong PowerShell, dùng `curl.exe` và thay `/dev/null` bằng `NUL`. Các mốc `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **thời điểm cộng dồn từ lúc bắt đầu transfer**, không phải 5 khoảng thời gian độc lập để cộng lại. Với kết nối được tái sử dụng hoặc không dùng TLS/TCP theo cách tương ứng, một số mốc có thể bằng 0 hoặc không áp dụng. Muốn suy ra chênh lệch giai đoạn thì lấy **hiệu giữa các mốc thích hợp**, luôn xét protocol và trạng thái connection.

Để thấy toàn bộ redirect từ góc nhìn HTTP:

```bash
curl -sS -L -o /dev/null \
  -w 'redirects=%{num_redirects} protocol=%{http_version} total=%{time_total}s\n' \
  'https://your-test-host.example/start'
```

`-L` cho phép client theo redirect; tổng thời gian bao gồm chuỗi redirect. Để xem từng `Location`/status, dùng `curl -I` với các URL thích hợp hoặc xem DevTools/verbose trace; chú ý `HEAD` đôi khi được server xử lý khác `GET`, nên tốt nhất quan sát đúng method ứng dụng dùng.

Không kết luận “server chậm” chỉ vì `time_starttransfer` cao. TTFB từ client có thể bao gồm DNS, handshake, đi/về trên mạng, proxy/CDN và thời gian backend. Đối chiếu server log, gateway tracing hoặc `Server-Timing` khi có.

### 6.3. Quan sát RTT và tuyến mạng

Các lệnh sau giúp **khảo sát** kết nối đến host được phép đo:

```text
Windows:
  ping your-test-host.example
  tracert your-test-host.example

Linux/macOS:
  ping your-test-host.example
  traceroute your-test-host.example
```

`ping` dùng ICMP và đo RTT của echo request/reply, **không** đo trực tiếp một lần HTTP/TLS. `traceroute`/`tracert` cho biết một cách nhìn không đầy đủ về router trung gian; đường đi có thể bất đối xứng, có load balancing hoặc thiết bị không trả lời. Việc một hop hiển thị `*` hay loss cao trên kết quả traceroute nhưng hop cuối vẫn ổn **không đủ chứng minh** có mất gói end-to-end tại hop đó. Một số mạng chặn ICMP hoàn toàn nhưng HTTPS vẫn hoạt động.

Để đánh giá packet loss thực sự ảnh hưởng đến request, kết hợp **tỉ lệ lỗi/timeout HTTP, thống kê retransmission TCP hoặc QUIC trên client/server, p95/p99** và phép thử trong mạng có điều kiện kiểm soát. Không dùng riêng một ảnh chụp traceroute để quy lỗi cho ISP hay một router.

### 6.4. Thiết kế phép đo có đối chứng

Hãy khảo sát cùng một endpoint trong các điều kiện sau:

| Bài thử | Thay đổi có chủ đích | Giữ cố định | Kết luận có thể kiểm tra |
| --- | --- | --- | --- |
| **Khoảng cách/đường đi** | Client từ vùng gần và xa, hoặc điểm đo được phép | URL, payload, cache, backend version | RTT, TTFB và cold handshake khác nhau bao nhiêu? |
| **Loss/jitter** | Profile mạng ít mất gói và profile có loss/jitter trong phòng lab | Server, request, số kết nối | p95/p99 và retransmission tăng thế nào? |
| **CDN/cache** | Cache hit so với cache miss có kiểm soát | Representation và encoding | RTT đến origin, TTFB và bytes thay đổi ra sao? |
| **Redirect** | URL đích trực tiếp so với URL có chuỗi redirect | Payload cuối, client | Mỗi redirect thêm bao nhiêu độ trễ? |
| **Proxy/gateway** | Hai đường đi đã cấu hình thử nghiệm | Backend, auth rule, tải thử nghiệm | Hop trung gian nào thêm queueing hoặc giảm RTT? |

Đo cả **cold** và **warm connection**, lặp nhiều lần, ghi p50/p95, số request lỗi, byte nhận và băng thông nếu có tải lớn. Với cache hit, cần ghi rõ đang đo hiệu năng phục vụ từ edge thay vì hiệu năng lấy dữ liệu từ origin. Tránh so sánh Wi-Fi đang đông với cáp quang lúc rảnh rồi kết luận do phiên bản HTTP.

### 6.5. Mẫu bảng kết quả và cách suy luận

Bảng dưới đây là **số liệu giả định** để luyện đọc, không phải kết quả đo từ mạng thực tế:

| Điều kiện | RTT khảo sát | TTFB p50 | TTFB p95 | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Vùng gần, kết nối ấm, cache miss | 20 ms | 55 ms | 90 ms | Backend xử lý ổn định |
| Vùng xa, kết nối ấm, cache miss | 130 ms | 180 ms | 320 ms | RTT lớn hơn |
| Vùng xa, có loss, cache miss | 130 ms khi mạng ổn | 195 ms | 850 ms | Đuôi latency có thể do truyền lại |
| Vùng xa, CDN cache hit gần client | 18 ms đến edge | 35 ms | 60 ms | Không phải đợi origin mỗi lần |

Ở hàng thứ ba, RTT khảo sát khi mạng ổn không tự mô tả toàn bộ loss/jitter theo thời gian. Cần quan sát log, retransmission và kết quả nhiều lần. Ở hàng thứ tư, CDN chỉ cải thiện nếu nội dung đủ điều kiện cache và response được phục vụ từ edge gần client.

## 7. Cách xử lý theo nguyên nhân đã xác định

**Nếu khoảng cách hoặc handshake chi phối:** triển khai endpoint/edge gần tập người dùng thích hợp, giảm redirect, cấu hình keep-alive/connection pooling, sử dụng DNS và TLS hợp lý, tận dụng HTTP/2 hoặc HTTP/3 khi phù hợp. Hạn chế đưa request qua gateway/VPN ở vùng xa nếu không cần thiết về kiến trúc.

**Nếu mất gói hoặc jitter chi phối:** khảo sát Wi-Fi/radio, router/ISP, congestion, MTU và policy trên mạng; giảm traffic đồng thời gây nghẽn; tối ưu retry có backoff và jitter ở tầng ứng dụng. Với nhiều stream HTTP, đo HTTP/3 trong điều kiện thực tế nhưng xác minh đúng protocol và fallback; không giả định QUIC luôn tốt hơn TCP.

**Nếu body và thông lượng chi phối:** giảm dung lượng truyền bằng nén nội dung đúng loại, định dạng ảnh/video phù hợp, phân trang hoặc truyền theo nhu cầu; sử dụng cache, CDN và `Range`/`206 Partial Content` khi nghiệp vụ cần. Giảm RTT có thể giúp thiết lập và tăng tốc ban đầu nhưng không thay thế việc giảm số byte.

**Nếu proxy/CDN/gateway chi phối:** xem cache hit/miss, trạng thái kết nối upstream, queueing, WAF/rate limit, TTL và đường đi đến origin. Kiểm tra `Vary` và phân quyền tránh cache sai dữ liệu cá nhân. Theo dõi mã `502`, `503`, `504` cùng request ID để xác định nơi tạo lỗi. Giữ bảo đảm an toàn và tính đúng ngữ nghĩa HTTP khi tối ưu.

**Nếu timeout hoặc retry chi phối:** định nghĩa timeout theo từng chặng, đo request timeout ở client, proxy và upstream; tránh đặt timeout gateway ngắn hơn nhu cầu hợp lệ mà không có chiến lược xử lý. Đối với `POST` có tác dụng tạo đơn hàng/thanh toán, dùng cơ chế idempotency và kiểm tra trạng thái kết quả trước khi retry để tránh trùng lặp.

## 8. Những suy luận sai thường gặp

| Nhận định vội vàng | Vì sao có thể sai | Cách kiểm chứng |
| --- | --- | --- |
| “Băng thông 1 Gb/s nên API phải trả lời tức thì.” | RTT, handshake và backend vẫn tốn thời gian | Đo RTT, cold/warm và TTFB |
| “Có 15 hop nghĩa là chậm hơn 8 hop.” | Hop count không mô tả đầy đủ khoảng cách, queueing hay peering | So end-to-end RTT, HTTP timing ở cùng điều kiện |
| “Một hop traceroute hiện 70% loss nên lỗi ở đó.” | Router có thể hạn chế phản hồi ICMP | Kiểm tra hop cuối, timeout HTTP và retransmission |
| “TTFB 500 ms tức server chạy code 500 ms.” | TTFB client gồm mạng, TLS, proxy và xử lý | Đối chiếu server timing/tracing |
| “CDN lúc nào cũng nhanh hơn origin.” | Cache miss, cấu hình kém hoặc định tuyến edge sai | Đo hit/miss, edge/origin timing |
| “HTTP/3 sẽ chữa mọi loại packet loss.” | Một stream vẫn cần truyền lại, congestion vẫn tồn tại | Đo throughput, p95 và HTTP protocol thực tế |
| “Timeout nghĩa là `POST` chắc chắn chưa chạy.” | Response có thể thất lạc sau khi server đã xử lý | Xem request ID và dùng idempotency key |

## 9. Tình huống áp dụng

### Tình huống A: API đọc dữ liệu ở vùng xa

Một khách hàng ở vùng A truy cập API đặt tại vùng B. Server log cho thấy xử lý `GET /catalog` 18 ms, nhưng browser đo TTFB khoảng 250 ms và có một redirect từ domain cũ sang domain mới. Các bước hợp lý: kiểm tra chuỗi redirect, DNS và connection timing; so sánh RTT từ hai vùng; đánh giá API có thể cache hoặc đưa read replica/edge gần người dùng không. Chỉ sau khi xác nhận backend là bottleneck mới tối ưu query 18 ms.

### Tình huống B: Mạng di động chập chờn

Ứng dụng gọi nhiều API song song; p50 gần như không đổi nhưng p95 tăng mạnh khi người dùng chuyển giữa Wi-Fi và mạng di động. Cần kiểm tra timeout, retransmission, mức concurrency, và đánh giá HTTP/2/HTTP/3 với cùng workload. Đồng thời xác định những request có thể tránh hoặc gộp hợp lý; QUIC stream isolation không loại bỏ độ trễ do băng thông và CPU.

### Tình huống C: Gateway trả 504 theo khu vực

Một số người dùng nhận `504 Gateway Timeout`; các khu vực khác nhận `200`. Cần lấy request ID và log edge/gateway, xem thời gian chờ upstream, cache miss, peering và sự cố route. Không kết luận database hỏng chỉ từ mã `504`. Nếu thao tác tạo dữ liệu có thể đã thành công trước khi gateway timeout, client cần tra cứu kết quả hoặc retry có bảo vệ chống trùng.

## 10. Câu hỏi tự kiểm tra

**1.** Vì sao một API chỉ trả 500 byte có thể chậm trên mạng xa dù băng thông cao?

*Đáp án gợi ý:* Body nhỏ nên thời gian truyền byte không đáng kể; RTT, DNS, TCP/TLS/QUIC handshake, redirect và thời gian xử lý quyết định nhiều hơn. Kết nối ấm có thể loại bớt chi phí bắt tay.

**2.** Cáp quang dài 2.000 km có cận dưới thời gian lan truyền khứ hồi khoảng bao nhiêu, nếu bỏ qua mọi độ trễ khác?

*Đáp án gợi ý:* Một chiều khoảng `2.000 / 200.000 = 0,01 s = 10 ms`; khứ hồi khoảng `20 ms`. Đây là cận dưới theo chiều dài cáp giả định, không phải RTT đo được thực tế.

**3.** Vì sao trên HTTP/2, mất dữ liệu của một response có thể làm response khác chậm dù hai request ở hai stream?

*Đáp án gợi ý:* Cả hai stream nằm trong cùng kết nối TCP. Nếu byte TCP bị thiếu, TCP không chuyển tiếp luồng byte đến sau theo đúng thứ tự cho HTTP/2. HTTP/3/QUIC có thứ tự byte theo từng stream nên giảm HOL giữa stream.

**4.** `traceroute` hiện `* * *` tại hop số 5 nhưng browser vẫn tải bình thường. Có thể khẳng định hop 5 đang làm mất request không?

*Đáp án gợi ý:* Không. Router có thể không gửi ICMP TTL-exceeded hoặc hạn chế phản hồi. Cần đối chiếu đo end-to-end, request timeout, đường truyền và log thực tế.

**5.** CDN giúp TTFB giảm mạnh khi nào? Vì sao một `304` vẫn có thể gây chờ mạng?

*Đáp án gợi ý:* Khi cache hit tại edge gần client hoặc giảm chi phí tới origin. `304` không cần gửi lại body nhưng conditional request vẫn tốn lượt request–response nếu phải revalidate qua mạng.

**6.** Một client `POST /orders` bị timeout và tự gửi lại. Những điều gì cần kiểm tra trước khi cho retry tự động?

*Đáp án gợi ý:* Server có thể đã tạo đơn nhưng response thất lạc; cần idempotency key, request ID hoặc API tra cứu trạng thái, quy tắc retry/backoff và phân biệt lỗi vận chuyển với kết quả nghiệp vụ.

---

**Ghi nhớ:** Khoảng cách quyết định cận dưới của RTT; mất gói làm tăng truyền lại, biến động độ trễ và có thể kích hoạt head-of-line blocking; các chặng trung gian có thể làm tăng queueing nhưng CDN/cache tốt cũng có thể rút ngắn hành trình. Để tối ưu HTTP request–response đúng ngữ nghĩa, hãy **đo trên đúng workload, đúng đường mạng, đúng trạng thái cache và đúng phiên bản giao thức**, sau đó xử lý thành phần thực sự gây chậm.
