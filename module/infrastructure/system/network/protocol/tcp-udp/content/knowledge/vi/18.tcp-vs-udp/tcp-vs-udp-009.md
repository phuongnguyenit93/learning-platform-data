# QUIC bổ sung những gì so với UDP thuần

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao QUIC chạy trên UDP nhưng cung cấp nhiều chức năng của một transport hiện đại.
- Phân biệt UDP datagram, QUIC packet, QUIC stream và QUIC DATAGRAM frame.
- Mô tả vai trò của TLS 1.3, ACK, loss recovery, flow control và congestion control trong QUIC.
- Giải thích multiplexing nhiều stream và giới hạn của việc tránh head-of-line blocking.
- Mô tả connection ID, path validation và khả năng thay đổi đường mạng khi kết nối vẫn hoạt động.
- So sánh QUIC với TCP và UDP thuần, đồng thời biết khi nào QUIC phù hợp.
- Đọc một phiên QUIC bằng Wireshark và nhận biết giới hạn của packet capture mã hóa.

## 1. UDP thuần cung cấp gì và còn thiếu gì?

UDP cung cấp cơ chế gửi và nhận datagram với header nhỏ. Ứng dụng có thể gửi một datagram đến địa chỉ IP và cổng UDP đích mà không cần thiết lập kết nối ở tầng UDP. Mỗi datagram độc lập; UDP không bảo đảm giao hàng, thứ tự, chống trùng lặp, truyền lại, flow control hay congestion control.

Sự đơn giản này hữu ích cho DNS, truy vấn ngắn, media thời gian thực và các giao thức cần tự kiểm soát hành vi truyền tải. Nhưng nếu ứng dụng muốn có luồng byte tin cậy, nhiều luồng dữ liệu độc lập, mã hóa và điều khiển tắc nghẽn, nó phải tự xây dựng các cơ chế đó hoặc dùng một giao thức tầng trên.

**QUIC** là một giao thức transport chạy trên UDP. QUIC dùng UDP làm lớp vận chuyển datagram bên dưới, sau đó bổ sung các chức năng như:

- Thiết lập kết nối và thương lượng bảo mật dựa trên TLS 1.3.
- Truyền dữ liệu tin cậy, có thứ tự trong các stream.
- ACK, phát hiện mất packet và phục hồi bằng retransmission dữ liệu cần thiết.
- Flow control theo stream và theo toàn kết nối.
- Congestion control và pacing để điều tiết tải đưa vào mạng.
- Multiplexing nhiều stream trên cùng một kết nối.
- Connection ID và cơ chế xác thực đường đi để hỗ trợ thay đổi địa chỉ mạng.
- Dữ liệu datagram không tin cậy thông qua phần mở rộng QUIC DATAGRAM khi được thương lượng.

~~~mermaid
flowchart TD
    A[Ứng dụng] --> Q[QUIC transport]
    Q --> T[TLS 1.3: xác thực và mã hóa]
    Q --> R[Streams: byte stream tin cậy]
    Q --> D[QUIC DATAGRAM: dữ liệu không retransmit]
    Q --> C[ACK, loss recovery, flow control, congestion control]
    R --> U[UDP]
    D --> U
    T --> U
    U --> I[IP network]
~~~

QUIC không làm UDP thuần tự trở nên tin cậy. Các chức năng bổ sung thuộc về QUIC và được triển khai ở tầng trên UDP. Một ứng dụng gửi raw UDP datagram không tự có ACK, stream, mã hóa hay congestion control chỉ vì mạng cũng hỗ trợ QUIC.

## 2. Phân biệt UDP datagram, QUIC packet và QUIC stream

Ba khái niệm này nằm ở các lớp khác nhau:

| Khái niệm | Ý nghĩa | Đặc điểm |
|---|---|---|
| UDP datagram | Đơn vị dữ liệu của UDP | Có địa chỉ/cổng UDP; UDP không bảo đảm giao hàng hoặc thứ tự. |
| QUIC packet | Đơn vị giao thức QUIC được mang trong UDP datagram | Có packet number, header và các frame; có thể được bảo vệ bằng mã hóa. |
| QUIC stream | Luồng byte logic bên trong một QUIC connection | Có thứ tự và tin cậy trong phạm vi stream; nhiều stream có thể chạy đồng thời. |

Một UDP datagram có thể mang một hoặc nhiều QUIC packet được coalesce theo quy tắc QUIC. Một QUIC packet có thể chứa nhiều frame, ví dụ STREAM, ACK, CRYPTO, MAX_DATA hoặc DATAGRAM. Vì vậy, không được xem ranh giới UDP datagram, QUIC packet và QUIC stream là một.

QUIC connection có thể chứa nhiều stream hai chiều (bidirectional) và một chiều (unidirectional). Mỗi stream có ID riêng. Ứng dụng có thể dùng stream riêng cho các phần dữ liệu độc lập, thay vì ghép mọi thứ vào một luồng byte duy nhất như TCP.

## 3. TLS 1.3 được tích hợp vào QUIC

TCP thường được kết hợp với TLS theo mô hình hai tầng: trước hết thiết lập TCP, sau đó thực hiện TLS handshake trên kết nối TCP. QUIC tích hợp TLS 1.3 vào quá trình thiết lập transport. TLS cung cấp xác thực, thương lượng khóa và mã hóa; QUIC dùng kết quả này để bảo vệ packet và dữ liệu transport.

Trong một kết nối QUIC thông thường:

1. Client gửi QUIC Initial packet chứa thông tin bắt đầu TLS handshake, thường gồm ClientHello.
2. Server phản hồi bằng các QUIC packet chứa thông tin TLS tiếp theo.
3. Hai bên xác thực và hoàn tất thương lượng khóa theo TLS 1.3.
4. Khi các khóa phù hợp sẵn sàng, dữ liệu ứng dụng được gửi trong các QUIC packet đã mã hóa.

QUIC không chạy một TLS record layer độc lập bên trong UDP giống cách TLS chạy trên TCP. TLS handshake được ánh xạ qua các QUIC CRYPTO frame; QUIC tự định dạng packet và bảo vệ dữ liệu transport theo quy tắc của giao thức.

Với HTTP/3, ALPN được dùng để thương lượng giao thức ứng dụng `h3`. HTTP/3 là giao thức HTTP chạy trên QUIC; QUIC không đồng nghĩa với HTTP/3 và có thể được dùng bởi các giao thức ứng dụng khác.

## 4. Thiết lập kết nối và giảm số lượt RTT

Với TCP cộng TLS 1.3, một client mới thường phải hoàn tất TCP handshake rồi thực hiện TLS handshake. QUIC kết hợp việc thiết lập transport và TLS, nên kết nối đầy đủ mới thường có thể sẵn sàng cho dữ liệu ứng dụng sau khoảng một RTT, tùy điều kiện mạng và quá trình xác thực.

QUIC còn hỗ trợ **0-RTT data** khi client nối lại một phiên trước đó và có thông tin resumption phù hợp. Client có thể gửi early data cùng Initial flight trước khi handshake mới hoàn tất. Server có thể chấp nhận hoặc từ chối early data theo chính sách và giới hạn giao thức.

0-RTT có rủi ro replay: một early-data request có thể bị phát lại trong một số điều kiện. Vì vậy, ứng dụng chỉ nên gửi dữ liệu 0-RTT khi thao tác an toàn nếu được xử lý lặp, hoặc có cơ chế idempotency/deduplication phù hợp. 0-RTT không có nghĩa là client đã xác thực xong server hay mọi thao tác ứng dụng đều an toàn để thực hiện ngay.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: QUIC Initial + TLS ClientHello
    S-->>C: QUIC Initial/Handshake + TLS response
    C->>S: QUIC Handshake/ACK
    Note over C,S: Khóa và handshake hoàn tất theo tiến trình TLS
    C->>S: Application data trong QUIC stream
~~~

Số packet và thời điểm chính xác phụ thuộc phiên bản QUIC, TLS, RTT, kích thước chứng thư, xác thực client, resumption và điều kiện đường truyền. Không nên coi một sơ đồ handshake khái quát là số packet cố định cho mọi kết nối.

## 5. Stream tin cậy và multiplexing

QUIC stream cung cấp luồng byte tin cậy, có thứ tự trong từng stream. Nếu một phần dữ liệu của stream bị mất, QUIC phục hồi dữ liệu đó; ứng dụng đọc stream theo thứ tự byte đã gửi.

Điểm khác biệt quan trọng so với nhiều stream chạy trên một kết nối TCP là **mất dữ liệu của một QUIC stream không buộc dữ liệu đã nhận đầy đủ ở stream khác phải chờ để được giao lên ứng dụng**. QUIC có thể tiếp tục xử lý và giao dữ liệu của các stream độc lập khi một stream đang chờ phục hồi.

~~~mermaid
flowchart TD
    A[QUIC connection] --> B[Stream 0: request]
    A --> C[Stream 4: response metadata]
    A --> D[Stream 8: nội dung]
    B --> E[Byte có thứ tự trong stream 0]
    C --> F[Byte có thứ tự trong stream 4]
    D --> G[Byte có thứ tự trong stream 8]
    H[Mất packet mang dữ liệu stream 0] -.-> B
    H -.->|Không chặn transport delivery của stream độc lập| C
    H -.->|Không chặn transport delivery của stream độc lập| D
~~~

Điều này giảm **transport-level head-of-line blocking giữa các stream**. Tuy nhiên:

- Dữ liệu bên trong cùng một stream vẫn phải được giao theo thứ tự; mất một đoạn có thể làm ứng dụng chờ đoạn đó.
- Các stream vẫn chia sẻ congestion control và tài nguyên của cùng connection. Tắc nghẽn trên đường truyền có thể làm chậm tất cả stream.
- Ứng dụng có thể tạo phụ thuộc logic giữa các stream; khi đó stream sau vẫn phải chờ kết quả stream trước theo thiết kế ứng dụng.
- Nếu nhiều kết nối QUIC dùng cùng một bottleneck, chúng vẫn cạnh tranh tài nguyên mạng.

Vì vậy, QUIC giảm một dạng head-of-line blocking quan trọng so với TCP multiplexing, nhưng không loại bỏ mọi nguyên nhân gây chờ.

## 6. ACK, phát hiện mất và retransmission

UDP thuần không có ACK hoặc retransmission tích hợp. QUIC bổ sung ACK frame để endpoint báo các packet number đã nhận. ACK có thể mô tả các khoảng packet number, giúp bên gửi biết packet nào đã đến và packet nào có khả năng bị mất.

QUIC có cơ chế phát hiện mất dựa trên packet threshold, time threshold và bộ định thời phục hồi. Khi dữ liệu tin cậy bị mất, QUIC gửi lại **thông tin cần phục hồi** trong packet mới. Packet number mới được dùng; QUIC không gửi lại cùng packet number như một bản sao TCP segment.

Điều này quan trọng vì một QUIC packet có thể chứa nhiều loại frame. Nếu packet bị mất, một số frame có thể cần được gửi lại, trong khi frame ACK hoặc frame điều khiển không cần retransmit theo cùng cách. Việc phục hồi tập trung vào thông tin cần thiết để đảm bảo stream tin cậy và trạng thái transport.

QUIC không bảo đảm mọi packet đều đến nơi. Nó cung cấp cơ chế phục hồi cho dữ liệu tin cậy; nếu kết nối bị đóng hoặc thời gian chờ hết, ứng dụng vẫn có thể gặp lỗi truyền tải.

## 7. Flow control và congestion control trong QUIC

QUIC có hai lớp điều tiết khác nhau:

### Flow control

Flow control bảo vệ khả năng nhận dữ liệu của endpoint. QUIC hỗ trợ giới hạn ở hai mức:

- **Per-stream flow control:** giới hạn lượng dữ liệu có thể gửi trên từng stream, thông qua các frame như `MAX_STREAM_DATA`.
- **Connection-level flow control:** giới hạn tổng dữ liệu stream mà peer có thể gửi trong connection, thông qua `MAX_DATA`.

Receiver có thể cập nhật giới hạn khi ứng dụng đọc dữ liệu và giải phóng buffer. Điều này tạo backpressure để sender không làm tràn bộ nhớ nhận.

### Congestion control

Congestion control bảo vệ đường truyền khỏi tải quá mức. QUIC có congestion controller và loss recovery tương tự về mục tiêu với TCP, nhưng được định nghĩa và thực hiện trong QUIC stack. Controller theo dõi ACK, loss, RTT và các tín hiệu phù hợp để điều chỉnh congestion window/pacing.

~~~mermaid
flowchart TD
    A[QUIC sender] --> B{Còn flow-control credit?}
    B -->|Không| C[Chờ MAX_STREAM_DATA / MAX_DATA]
    B -->|Có| D{Còn congestion allowance?}
    D -->|Không| E[Chờ ACK / congestion controller]
    D -->|Có| F[Phát QUIC packet qua UDP]
    C --> B
    E --> D
    F --> G[Receiver đọc stream, gửi ACK và cập nhật credit]
~~~

UDP bên dưới không tự cung cấp các giới hạn này. Chúng là chức năng của QUIC. Nếu ứng dụng gửi raw UDP, nó cần một cơ chế điều tiết riêng hoặc dùng một transport đã có congestion control.

## 8. QUIC DATAGRAM: dữ liệu không tin cậy trong QUIC

QUIC không chỉ có stream tin cậy. Phần mở rộng **QUIC DATAGRAM** cho phép ứng dụng gửi datagram frame không được retransmit. Đây là lựa chọn cho dữ liệu mà ứng dụng chấp nhận mất hoặc đã có cơ chế xử lý riêng, ví dụ cập nhật trạng thái thời gian thực.

QUIC DATAGRAM khác QUIC stream:

| Đặc điểm | QUIC stream | QUIC DATAGRAM |
|---|---|---|
| Giao dữ liệu | Tin cậy, có thứ tự trong stream | Không tin cậy; có thể mất và không được retransmit bởi QUIC |
| Flow control theo stream | Có | DATAGRAM frame không dùng stream flow control như dữ liệu STREAM |
| Congestion control | Có | Vẫn chịu congestion control của QUIC connection |
| Ranh giới dữ liệu | Luồng byte; ứng dụng tự định nghĩa framing | Giữ ranh giới datagram của frame |
| Trường hợp dùng | Nội dung cần đầy đủ và đúng thứ tự | Cập nhật có hạn dùng, media/game state hoặc dữ liệu best-effort |

QUIC DATAGRAM vẫn được bảo vệ bởi cơ chế packet protection của QUIC và chia sẻ connection congestion control. Nó không phải raw UDP độc lập, cũng không phải cách gửi dữ liệu không giới hạn qua mạng.

Để dùng QUIC DATAGRAM, hai đầu cần thương lượng khả năng hỗ trợ theo phần mở rộng tương ứng. Ứng dụng phải kiểm tra kích thước datagram phù hợp với giới hạn transport/path và tự xử lý loss nếu dữ liệu cần cơ chế phục hồi.

## 9. Connection ID và thay đổi đường mạng

TCP thường nhận diện một kết nối bằng bộ địa chỉ/cổng của hai đầu. Nếu client đổi từ Wi-Fi sang mạng di động và địa chỉ IP/cổng nguồn thay đổi, kết nối TCP thông thường không thể tiếp tục nguyên trạng bằng tuple cũ.

QUIC dùng **Connection ID (CID)** để định danh connection ở tầng QUIC, tách khỏi một tuple IP/port cụ thể. Điều này cho phép QUIC có thể duy trì connection khi địa chỉ mạng của endpoint thay đổi, nếu hai đầu hỗ trợ và chính sách cho phép.

Khi phát hiện đường đi mới, endpoint cần xác thực path mới trước khi sử dụng đầy đủ. QUIC dùng PATH_CHALLENGE và PATH_RESPONSE để kiểm tra khả năng gửi/nhận trên đường mới. Connection ID không có nghĩa mọi thay đổi mạng đều thành công: NAT, firewall, load balancer, CID rotation, timeout hoặc policy có thể ảnh hưởng khả năng migration.

~~~mermaid
flowchart LR
    A[Client trên Wi-Fi<br/>IP/port cũ] --> Q[QUIC connection ID]
    Q --> S[Server]
    B[Client chuyển sang mạng di động<br/>IP/port mới] --> V[Path validation]
    V --> Q
    Q --> S
~~~

Connection ID cũng giúp server định tuyến packet đến đúng connection khi tuple thay đổi hoặc khi có nhiều địa chỉ mạng. CID không phải mật khẩu; QUIC có các quy tắc về độ dài, tính không thể đoán và việc thay đổi CID để giảm khả năng theo dõi endpoint.

## 10. So sánh TCP, UDP thuần và QUIC

| Tiêu chí | TCP | UDP thuần | QUIC |
|---|---|---|---|
| Kiểu dữ liệu | Byte stream tin cậy, có thứ tự | Datagram độc lập, không bảo đảm | Stream tin cậy; có thể có DATAGRAM không tin cậy |
| Thiết lập kết nối | TCP handshake | Không có handshake ở tầng UDP | QUIC handshake kết hợp TLS 1.3 |
| Mã hóa | Không có sẵn; thường dùng TLS riêng | Không có sẵn | TLS 1.3 tích hợp trong transport |
| ACK và loss recovery | Có | Không | Có cho dữ liệu tin cậy; DATAGRAM không retransmit |
| Flow control | Receive Window | Không có tích hợp | Theo stream và toàn connection |
| Congestion control | Có | Không có tích hợp | Có trong QUIC stack |
| Multiplexing | Một byte stream trên mỗi TCP connection; giao thức trên TCP có thể multiplex nhưng gặp HOL ở transport | Ứng dụng tự thiết kế | Nhiều stream độc lập trên một connection |
| Migration khi IP/port đổi | Kết nối TCP thông thường không duy trì tuple cũ | Mỗi datagram có thể gửi từ endpoint mới, nhưng không có connection migration chuẩn | Connection ID và path validation hỗ trợ migration |
| Triển khai | Được hỗ trợ rộng rãi | Được hỗ trợ rộng rãi | Cần QUIC stack ở cả hai đầu và hạ tầng UDP phù hợp |

QUIC kết hợp các thuộc tính của transport tin cậy với khả năng triển khai trên UDP. Nó không thay thế mọi trường hợp TCP hoặc UDP: lựa chọn phụ thuộc yêu cầu ứng dụng, khả năng triển khai ở hai đầu, môi trường mạng và chi phí vận hành.

## 11. Khi nào nên chọn QUIC?

QUIC phù hợp khi ứng dụng cần một hoặc nhiều đặc điểm sau:

- Nhiều luồng dữ liệu độc lập trên cùng một kết nối và muốn tránh transport-level head-of-line blocking giữa các stream.
- Bảo mật TLS 1.3 được tích hợp cùng quá trình thiết lập transport.
- Khả năng 0-RTT cho request an toàn khi replay trong kết nối resumption.
- Khả năng duy trì kết nối qua một số thay đổi địa chỉ mạng, chẳng hạn chuyển Wi-Fi sang mạng di động.
- Flow control, congestion control và loss recovery được cung cấp bởi transport.
- Kết hợp stream tin cậy và datagram không tin cậy trong cùng một connection khi phần mở rộng được hỗ trợ.

TCP vẫn là lựa chọn phù hợp cho nhiều dịch vụ, đặc biệt khi hạ tầng và thư viện hiện tại đã tối ưu cho TCP, hoặc khi ứng dụng chỉ cần một byte stream tin cậy. UDP thuần phù hợp khi ứng dụng cần datagram đơn giản và có thể tự quản lý độ tin cậy, điều tiết tốc độ, bảo mật và framing.

QUIC cũng có chi phí: triển khai transport phức tạp hơn UDP thuần, mã hóa làm packet capture khó đọc hơn, xử lý ở user space có thể tiêu tốn CPU, và một số mạng chặn hoặc hạn chế UDP. Ứng dụng cần fallback phù hợp nếu QUIC không thể thiết lập.

## 12. HTTP/3 và QUIC không phải một khái niệm

HTTP/3 là phiên bản HTTP sử dụng QUIC làm transport. HTTP/3 ánh xạ request/response vào các QUIC stream và dùng QPACK để nén header. QUIC bản thân là transport; nó không bắt buộc chỉ chở HTTP.

Trong một trình duyệt, một origin có thể được phục vụ bằng HTTP/3 qua QUIC nếu client và server thương lượng thành công, thường qua ALPN `h3`. Nếu QUIC không khả dụng do UDP bị chặn hoặc server không hỗ trợ, client có thể dùng HTTP/2 trên TCP tùy khả năng và chính sách.

Không nên nói “HTTP/3 là UDP”. HTTP/3 chạy trên QUIC; QUIC chạy trên UDP; UDP là lớp datagram bên dưới.

## 13. Quan sát QUIC trong Wireshark

QUIC packet thường được nhận diện qua UDP và các trường header/version của QUIC. Wireshark có thể phân tích QUIC handshake, packet number và frame ở mức độ tùy phiên bản, nhưng phần lớn nội dung transport/application được mã hóa.

Các bước kiểm tra:

1. Lọc UDP và xác định flow có khả năng là QUIC; UDP port 443 thường gặp nhưng QUIC có thể dùng port khác.
2. Xem QUIC Initial packet để kiểm tra version, Destination Connection ID và các thông tin handshake có thể phân tích.
3. Theo dõi Version Negotiation, Retry hoặc các packet Handshake nếu xuất hiện.
4. Quan sát thời gian giữa packet, kích thước UDP datagram, loss, retransmission suy luận và thay đổi đường truyền.
5. Nếu cần giải mã frame, cấu hình TLS key log phù hợp từ ứng dụng hỗ trợ và nạp secrets vào Wireshark theo quy trình bảo mật của môi trường thử nghiệm.
6. Khi phân tích stream, xem STREAM frame, ACK range, flow-control frame hoặc DATAGRAM frame nếu dữ liệu đã được giải mã.

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `quic` | Hiển thị packet được Wireshark nhận diện là QUIC. |
| `udp.port == 443` | Tìm UDP có cổng nguồn hoặc đích 443; không phải mọi packet khớp đều chắc chắn là QUIC. |
| `quic.long.packet_type` | Lọc/kiểm tra loại long-header packet nếu trường được phiên bản Wireshark hỗ trợ. |
| `udp` | Xem toàn bộ UDP để tìm QUIC trên port không mặc định. |

Tên trường QUIC display filter có thể thay đổi theo phiên bản Wireshark. Nếu filter cụ thể không được nhận diện, mở packet details và chọn trường trực tiếp. Nếu không có TLS secrets, không thể đọc toàn bộ frame đã mã hóa chỉ từ packet capture.

### Lệnh kiểm tra hỗ trợ HTTP/3

Nếu bản `curl` được cài đặt có hỗ trợ HTTP/3, có thể thử:

~~~bash
curl --http3-only -I https://example.com
~~~

Lệnh này yêu cầu kết nối HTTP/3 và không tự fallback sang HTTP khác. Nếu báo không hỗ trợ HTTP/3, bản curl có thể không được build với backend QUIC; nếu kết nối thất bại, nguyên nhân cũng có thể là server, DNS, firewall hoặc UDP path. Đây là phép thử có kiểm soát, không chứng minh mọi ứng dụng trên máy đang dùng QUIC.

## 14. Những nhầm lẫn thường gặp

- **“QUIC chỉ là UDP có thêm mã hóa.”** QUIC còn có stream, ACK, loss recovery, flow control, congestion control, pacing và connection migration.
- **“UDP bên dưới QUIC đã bảo đảm tin cậy.”** UDP vẫn không tin cậy; QUIC tự triển khai cơ chế tin cậy cho stream.
- **“Mọi dữ liệu QUIC đều được retransmit.”** Stream data tin cậy được phục hồi; QUIC DATAGRAM frame không được retransmit.
- **“Mất một packet QUIC sẽ chặn mọi stream.”** Mất dữ liệu một stream không nhất thiết chặn delivery của stream độc lập, nhưng congestion và phụ thuộc ứng dụng vẫn có thể ảnh hưởng nhiều stream.
- **“QUIC bỏ congestion control vì chạy trên UDP.”** QUIC có congestion control; raw UDP thì không có tích hợp.
- **“Connection ID làm QUIC luôn sống sót khi đổi mạng.”** Migration cần path validation và có thể bị giới hạn bởi NAT, firewall, timeout hoặc policy.
- **“QUIC và HTTP/3 là một.”** QUIC là transport; HTTP/3 là giao thức HTTP chạy trên QUIC.
- **“Bắt gói UDP/443 là đọc được toàn bộ HTTP/3.”** QUIC mã hóa phần lớn nội dung; cần TLS secrets phù hợp để giải mã trong Wireshark.
- **“0-RTT an toàn cho mọi request.”** Early data có rủi ro replay; chỉ dùng cho thao tác an toàn khi xử lý lặp hoặc có cơ chế chống trùng.

## Ghi nhớ

UDP thuần chỉ cung cấp datagram và không có độ tin cậy, flow control hay congestion control tích hợp. QUIC chạy trên UDP nhưng bổ sung TLS 1.3, stream tin cậy, ACK/loss recovery, flow control, congestion control, multiplexing và connection migration. Mỗi stream có thứ tự riêng, giúp tránh head-of-line blocking giữa các stream độc lập; congestion vẫn được chia sẻ ở cấp connection và dữ liệu trong cùng stream vẫn cần đúng thứ tự. QUIC DATAGRAM cung cấp dữ liệu không retransmit nhưng vẫn chịu congestion control. Khi chọn transport, hãy cân nhắc yêu cầu độ tin cậy, độ trễ, bảo mật, khả năng triển khai và giới hạn UDP của mạng.
