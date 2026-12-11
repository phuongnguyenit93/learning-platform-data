# HTTP/1.1, HTTP/2 dùng TCP và HTTP/3 dùng QUIC trên UDP

HTTP là giao thức ứng dụng dùng để trao đổi request và response trên Web. HTTP/1.1 và HTTP/2 thường chạy trên TCP; HTTP/3 chạy trên QUIC, một giao thức vận chuyển được triển khai trên UDP. Sự thay đổi này ảnh hưởng cách dữ liệu được chia luồng, phục hồi khi mất packet, mã hóa và xử lý độ trễ.

Điều cần phân biệt là **HTTP định nghĩa ngữ nghĩa request/response**, còn TCP hoặc QUIC cung cấp cách vận chuyển dữ liệu. HTTP/3 dùng UDP không có nghĩa mỗi HTTP request là một UDP datagram best-effort. QUIC xây dựng kết nối, stream tin cậy, ACK, retransmission, flow control và congestion control ở phía trên UDP.

## 1. Nhìn tổng thể ba phiên bản

| Phiên bản | Giao thức vận chuyển phổ biến | Cách tổ chức dữ liệu | Mã hóa thường dùng |
| --- | --- | --- | --- |
| HTTP/1.1 | TCP | Văn bản theo message; thường một request/response tại một thời điểm trên mỗi kết nối, có persistent connection | TLS khi dùng HTTPS |
| HTTP/2 | TCP | Binary framing, nhiều HTTP stream multiplex trên một TCP connection | TLS với ALPN `h2` trong triển khai trình duyệt phổ biến; cũng có thể chạy cleartext trong một số môi trường |
| HTTP/3 | QUIC trên UDP | Nhiều HTTP stream trên một QUIC connection; mỗi stream có thứ tự và phục hồi độc lập | TLS 1.3 được tích hợp vào QUIC; ALPN `h3` |

```mermaid
flowchart TB
    A[HTTP/1.1] --> B[TCP connection]
    C[HTTP/2] --> D[TCP connection]
    E[HTTP/3] --> F[QUIC connection]
    F --> G[UDP datagrams]
    B --> H[IP network]
    D --> H
    G --> H
```

HTTP/1.1 và HTTP/2 dùng TCP để có byte stream tin cậy, có thứ tự. HTTP/3 dùng QUIC để có nhiều stream độc lập và tích hợp bảo mật, phục hồi mất packet ở tầng vận chuyển. Cả ba vẫn dùng các khái niệm HTTP như method, status code, header và body.

## 2. HTTP/1.1 trên TCP

HTTP/1.1 thường gửi request và response dưới dạng văn bản có cấu trúc. Header và body được truyền trên TCP connection. Persistent connection (`keep-alive`) cho phép tái sử dụng cùng một TCP connection cho nhiều request tuần tự thay vì thiết lập kết nối mới cho từng request.

Một kết nối HTTP/1.1 điển hình:

```text
Client                         Server
  |---- GET /index.html --------->|
  |<--- 200 OK + HTML -------------|
  |---- GET /style.css ----------->|
  |<--- 200 OK + CSS --------------|
```

HTTP/1.1 có hỗ trợ pipelining: client có thể gửi nhiều request mà chưa chờ response trước. Tuy nhiên, response phải được trả theo thứ tự request trên cùng connection. Một response chậm ở đầu hàng có thể khiến response phía sau phải chờ, nên pipelining ít được triển khai rộng trong trình duyệt. Trên thực tế, trình duyệt thường mở nhiều TCP connections để tải tài nguyên song song.

HTTP/1.1 không có multiplexing nhiều stream độc lập trên cùng connection như HTTP/2. Việc mở nhiều TCP connections giúp tăng song song nhưng làm phát sinh thêm chi phí handshake, TLS, socket và tài nguyên máy chủ.

## 3. HTTP/2 multiplexing trên TCP

HTTP/2 thay cách biểu diễn message bằng binary framing. Một connection có thể chứa nhiều HTTP stream; frame của các stream được xen kẽ trên cùng một TCP connection. Nhờ đó, nhiều request/response có thể tiến hành đồng thời mà không cần mở một TCP connection cho mỗi request.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    par Stream 1
        C->>S: HEADERS stream 1
        S-->>C: DATA stream 1
    and Stream 3
        C->>S: HEADERS stream 3
        S-->>C: DATA stream 3
    and Stream 5
        C->>S: HEADERS stream 5
        S-->>C: DATA stream 5
    end
```

Multiplexing giảm tình trạng một response HTTP chậm chặn các response khác ở tầng HTTP. Tuy nhiên, các frame của mọi stream vẫn được truyền trong một TCP byte stream duy nhất. Nếu một TCP segment bị mất, TCP phải phục hồi khoảng byte bị thiếu trước khi giao tiếp phần byte phía sau theo thứ tự lên HTTP/2 parser. Vì vậy, dữ liệu của nhiều HTTP streams có thể cùng bị chậm bởi một lần mất packet ở tầng TCP. Đây là **transport-level head-of-line (HOL) blocking**.

HTTP/2 vẫn hưởng lợi từ TCP retransmission, sequencing, flow control và congestion control. Nhưng multiplexing không xóa được HOL blocking ở tầng TCP.

HTTP/2 còn dùng HPACK để nén header và có flow control ở cả cấp connection lẫn stream. Cửa sổ flow control giúp receiver kiểm soát lượng DATA được gửi, nhưng không thay đổi việc tất cả frame cuối cùng đi qua một TCP stream.

## 4. HTTP/3 trên QUIC và UDP

HTTP/3 giữ ngữ nghĩa HTTP nhưng dùng QUIC thay TCP. QUIC chạy trên UDP và tự cung cấp các chức năng vận chuyển cần thiết:

- Connection establishment và quản lý connection ID.
- Stream tin cậy, có thứ tự trong phạm vi từng stream.
- ACK ranges và phục hồi dữ liệu bị mất.
- Flow control theo connection và stream.
- Congestion control và pacing.
- Mã hóa, xác thực và tích hợp TLS 1.3.

Một QUIC connection có thể chứa nhiều stream. HTTP/3 thường dùng các bidirectional streams để trao đổi request/response; các unidirectional streams được dùng cho control stream, QPACK và các mục đích giao thức khác.

```mermaid
flowchart TB
    A[HTTP/3] --> B[QUIC connection]
    B --> C[HTTP request stream 0]
    B --> D[HTTP request stream 4]
    B --> E[HTTP request stream 8]
    B --> F[Control / QPACK streams]
    B --> G[QUIC packets]
    G --> H[UDP]
    H --> I[IP network]
```

UDP cơ bản không bảo đảm giao nhận, thứ tự hoặc retransmission. QUIC xây các bảo đảm này ở tầng trên UDP. Do đó, một HTTP/3 request trên QUIC stream vẫn có thể được truyền lại và nhận đúng thứ tự trong stream, dù UDP datagram mang packet QUIC có thể bị mất hoặc đến sai thứ tự.

QUIC phục hồi dữ liệu/frame cần thiết chứ không nhất thiết gửi lại nguyên packet UDP cũ. Một packet QUIC mới có thể mang frame chứa dữ liệu stream đã mất cùng dữ liệu mới khác.

## 5. Vì sao HTTP/3 giảm transport-level head-of-line blocking?

Trong HTTP/2 trên TCP, mọi byte của connection phải được giao lên theo thứ tự TCP. Nếu segment chứa byte của stream 1 bị mất, TCP không thể giao các byte phía sau cho HTTP/2 parser dù chúng có thể chứa frame của stream 3 hoặc stream 5 đã đến máy.

QUIC quản lý sequence space riêng cho từng stream. Nếu dữ liệu của stream A bị mất, QUIC có thể giữ stream A chờ phục hồi nhưng vẫn giao dữ liệu đã đủ của stream B cho ứng dụng. Điều này loại bỏ kiểu HOL blocking do thứ tự byte toàn connection của TCP.

| Tình huống mất packet | HTTP/2 trên TCP | HTTP/3 trên QUIC |
| --- | --- | --- |
| Một segment/packet mang dữ liệu stream A bị mất | TCP byte stream có khoảng trống; dữ liệu sau khoảng trống trên connection bị giữ lại | Stream A chờ dữ liệu thiếu; dữ liệu đã đủ của stream B có thể tiếp tục được giao |
| Một stream nhận dữ liệu chậm | Có thể ảnh hưởng các stream khác nếu TCP chưa giao byte phía sau | Thường giới hạn trong stream bị thiếu, tùy frame và tài nguyên chung |
| Congestion trên đường truyền | Ảnh hưởng connection TCP | Congestion control QUIC vẫn chia sẻ giữa các stream trong connection |

QUIC không loại bỏ mọi dạng chờ. Các stream vẫn chia sẻ congestion window, đường truyền, connection-level flow control và tài nguyên endpoint. Nếu connection bị nghẽn hoặc connection-level flow control hết cửa sổ, nhiều stream vẫn có thể chậm cùng lúc. Một HTTP/3 stream cũng cần chờ nếu chính dữ liệu trước đó của stream đó bị mất.

## 6. QUIC vẫn cung cấp độ tin cậy dù chạy trên UDP

Đây là nhầm lẫn phổ biến: “HTTP/3 chạy UDP nên không tin cậy”. Thực tế, UDP chỉ là lớp datagram tối giản mà QUIC sử dụng để gửi packet. QUIC tự thực hiện:

1. Đánh số packet và nhận ACK ranges.
2. Phát hiện mất packet theo ACK và timer.
3. Truyền lại thông tin stream/frame cần thiết trong packet mới.
4. Giữ thứ tự byte trong từng stream tin cậy.
5. Điều khiển flow và congestion để bảo vệ receiver và mạng.

QUIC cũng có thể mang dữ liệu datagram không tin cậy thông qua phần mở rộng QUIC DATAGRAM nếu ứng dụng thương lượng và sử dụng tính năng đó. Nhưng HTTP/3 request/response thông thường dùng QUIC streams tin cậy, không phải QUIC DATAGRAM best-effort.

## 7. Thiết lập kết nối và TLS

HTTP/1.1 và HTTP/2 trên HTTPS thường cần thiết lập TCP connection rồi thực hiện TLS handshake. HTTP/2 thường được chọn qua ALPN với mã giao thức `h2`; HTTP/1.1 dùng `http/1.1`.

QUIC tích hợp TLS 1.3 vào quá trình thiết lập kết nối. QUIC handshake trao đổi thông tin transport parameters và TLS handshake trong cùng quá trình, giảm số vòng trao đổi so với cách thiết lập TCP rồi TLS riêng biệt. HTTP/3 được nhận diện qua ALPN `h3`.

| Giai đoạn | HTTPS HTTP/1.1 hoặc HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Transport setup | TCP handshake | QUIC handshake trên UDP |
| TLS | TLS handshake chạy trên TCP sau khi TCP kết nối | TLS 1.3 tích hợp trong QUIC handshake |
| ALPN | `http/1.1` hoặc `h2` | `h3` |
| Dữ liệu ứng dụng | HTTP messages/frames trên TCP byte stream | HTTP/3 frames trên QUIC streams |

QUIC có thể hỗ trợ 0-RTT khi kết nối được nối lại với thông tin phiên trước. 0-RTT cho phép gửi dữ liệu sớm hơn nhưng dữ liệu early data có nguy cơ bị replay. Server và ứng dụng phải giới hạn 0-RTT cho thao tác an toàn khi bị phát lại; không nên gửi thao tác không idempotent chỉ vì muốn giảm độ trễ.

## 8. HTTP/3 discovery và fallback

Client và server cần thống nhất phiên bản HTTP. HTTP/3 thường được quảng bá qua DNS HTTPS/SVCB records hoặc HTTP `Alt-Svc`, tùy cách triển khai. Sau khi biết endpoint hỗ trợ HTTP/3, client có thể thử QUIC qua UDP, thường trên cổng 443.

Nếu UDP bị firewall hoặc mạng trung gian chặn, QUIC connection có thể không thiết lập được. Client có thể tiếp tục dùng HTTP/2 hoặc HTTP/1.1 qua TCP nếu endpoint cung cấp và client hỗ trợ fallback. Cách phát hiện, thời gian chờ và fallback phụ thuộc browser, client, server và môi trường mạng.

Vì vậy, một website hỗ trợ HTTP/3 vẫn thường duy trì khả năng phục vụ qua TCP. Khi chẩn đoán lỗi, cần kiểm tra cả UDP/QUIC lẫn TCP chứ không chỉ nhìn trạng thái HTTP ở ứng dụng.

## 9. Header compression: HPACK và QPACK

HTTP/2 dùng HPACK để nén header. HTTP/3 dùng QPACK, được thiết kế để hoạt động với QUIC streams độc lập. QPACK tránh phụ thuộc vào một thứ tự byte duy nhất như HPACK qua TCP, nhưng vẫn có thể có blocking nếu một stream tham chiếu dynamic table entry chưa được encoder stream chuyển đến hoặc chưa được decoder xác nhận.

Điều này có nghĩa HTTP/3 giảm transport-level HOL blocking, nhưng không bảo đảm tuyệt đối mọi stream luôn tiến triển độc lập. Cơ chế nén header và giới hạn tài nguyên vẫn có thể tạo phụ thuộc giữa các stream.

## 10. Khi nào HTTP/3 có lợi thế?

HTTP/3 có thể đặc biệt hữu ích khi:

- Người dùng truy cập qua mạng di động hoặc mạng có packet loss/reordering.
- Một connection có nhiều request đồng thời và muốn tránh TCP-level HOL blocking.
- Client thường xuyên chuyển mạng, chẳng hạn Wi-Fi sang mạng di động; QUIC connection ID và path validation hỗ trợ connection migration trong các điều kiện phù hợp.
- Việc giảm độ trễ thiết lập kết nối có ý nghĩa với ứng dụng.

HTTP/2 vẫn có thể hoạt động rất tốt trên mạng ổn định, TCP được tối ưu và server triển khai hiệu quả. HTTP/3 cũng có chi phí UDP/QUIC, mã hóa, xử lý packet và triển khai firewall/load balancer. Không có phiên bản nào luôn nhanh hơn trong mọi mạng hoặc mọi workload.

## 11. Bảng so sánh tổng hợp

| Thuộc tính | HTTP/1.1 + TCP | HTTP/2 + TCP | HTTP/3 + QUIC/UDP |
| --- | --- | --- | --- |
| Multiplex nhiều request trên một connection | Không theo mô hình stream HTTP/2; thường tuần tự hoặc nhiều connections | Có | Có |
| Transport-level HOL do mất packet | Có trong TCP connection | Có, ảnh hưởng byte stream chung | Không theo kiểu byte stream chung giữa các QUIC streams |
| Phục hồi mất dữ liệu | TCP retransmission | TCP retransmission | QUIC loss detection và retransmission frame/data |
| Thứ tự dữ liệu | TCP byte stream có thứ tự | TCP byte stream có thứ tự; HTTP streams được multiplex trong đó | Có thứ tự trong từng QUIC stream |
| Congestion control | TCP | TCP | QUIC |
| Mã hóa thường dùng | TLS | TLS | TLS 1.3 tích hợp trong QUIC |
| Header compression | Không có HPACK/QPACK | HPACK | QPACK |
| UDP cần được cho phép | Không | Không | Có |
| Connection migration | Phụ thuộc thiết lập lại TCP connection | Phụ thuộc TCP connection | QUIC hỗ trợ qua connection ID/path validation |

## 12. Chẩn đoán HTTP/1.1, HTTP/2 và HTTP/3

Khi người dùng báo trang tải chậm hoặc một số request bị treo, hãy xác định phiên bản HTTP thực tế trước khi suy luận:

1. Trong browser developer tools, xem protocol của request nếu cột Protocol được bật; các giá trị có thể hiện `http/1.1`, `h2` hoặc `h3`.
2. Kiểm tra server access log và load balancer log để biết phiên bản được thương lượng.
3. Với HTTP/1.1/HTTP/2, capture TCP để xem handshake, retransmission, RTT, duplicate ACK và cửa sổ TCP.
4. Với HTTP/3, capture UDP (thường cổng 443) và dùng Wireshark có hỗ trợ QUIC; payload được mã hóa nên cần TLS key log phù hợp để giải mã khi được phép.
5. Kiểm tra firewall/NAT có cho UDP đi qua không và có fallback sang TCP không.
6. Đối chiếu thời gian request ở browser, proxy, server và backend để phân biệt transport delay với thời gian xử lý ứng dụng.

Filter Wireshark hữu ích:

```text
# TCP HTTPS thường dùng cho HTTP/1.1 và HTTP/2
tcp.port == 443

# QUIC/HTTP/3 thường dùng UDP 443
udp.port == 443

# Chỉ các TCP retransmission được Wireshark nhận diện
tcp.analysis.retransmission
```

Các filter chỉ khoanh vùng traffic; chúng không tự xác định HTTP version nếu payload đã mã hóa. Hãy kết hợp ALPN, browser protocol column, server logs và QUIC dissector.

Trên Linux, có thể bắt cả TCP và UDP 443:

```bash
sudo tcpdump -nn -i any '(tcp port 443) or (udp port 443)' -w web-transport.pcap
```

## 13. Những điểm cần nhớ

- HTTP/1.1 và HTTP/2 thường dùng TCP; HTTP/3 dùng QUIC trên UDP.
- HTTP/2 multiplex nhiều stream nhưng vẫn chịu transport-level HOL blocking do TCP byte stream có thứ tự.
- QUIC cung cấp stream tin cậy, ACK, retransmission, flow control và congestion control trên UDP.
- HTTP/3 phục hồi mất dữ liệu theo từng stream, giảm việc một stream bị mất dữ liệu chặn các stream khác.
- Các QUIC streams vẫn chia sẻ congestion control và tài nguyên connection; HTTP/3 không loại bỏ mọi dạng chờ.
- HTTP/3 dùng TLS 1.3 tích hợp trong QUIC và ALPN `h3`; HTTP/2 thường dùng ALPN `h2`.
- QUIC 0-RTT có nguy cơ replay; chỉ dùng cho dữ liệu phù hợp với chính sách an toàn của ứng dụng.
- UDP bị chặn có thể khiến client fallback sang HTTP/2 hoặc HTTP/1.1 qua TCP.
- Khi chẩn đoán, xác định HTTP version, transport, ALPN, packet loss, firewall và thời gian xử lý ở server.
