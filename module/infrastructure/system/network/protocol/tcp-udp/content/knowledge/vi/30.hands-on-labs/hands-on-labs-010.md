# So sánh TCP, UDP thuần và yêu cầu dùng QUIC cho một tình huống

TCP, UDP và QUIC đều có thể mang dữ liệu ứng dụng qua mạng IP, nhưng cung cấp những bảo đảm và chi phí rất khác nhau. TCP truyền một luồng byte tin cậy, có thứ tự. UDP chuyển từng datagram mà không tự bảo đảm giao hàng, thứ tự hay chống trùng lặp. QUIC chạy trên UDP nhưng tự xây dựng cơ chế xác nhận, retransmission, flow control, congestion control, bảo mật TLS 1.3 và nhiều luồng độc lập.

Bài thực hành này đặt ba lựa chọn vào cùng một tình huống: một ứng dụng cộng tác trên thiết bị di động có các luồng dữ liệu điều khiển, tin nhắn và cập nhật trạng thái. Người dùng có thể chuyển giữa Wi-Fi và mạng di động trong khi phiên đang hoạt động. Nhóm cần chọn transport đáp ứng độ tin cậy, độ trễ, khả năng ghép nhiều luồng và khả năng duy trì phiên khi đường mạng thay đổi.

Mục tiêu không phải tìm một giao thức “nhanh nhất” trong mọi trường hợp. Bạn sẽ tạo workload, đo các chỉ số giống nhau, quan sát packet và đưa ra quyết định dựa trên yêu cầu ứng dụng.

## 1. Kịch bản và yêu cầu

Một ứng dụng cộng tác thời gian thực có ba loại dữ liệu:

1. **Điều khiển phiên:** đăng nhập, tham gia phòng, thay đổi quyền và xác nhận thao tác. Dữ liệu cần tin cậy, đúng thứ tự theo phiên và không được mất âm thầm.
2. **Tin nhắn và tệp nhỏ:** cần giao hàng tin cậy. Nhiều cuộc trao đổi độc lập diễn ra đồng thời.
3. **Trạng thái trực tiếp:** vị trí con trỏ, trạng thái hiện diện hoặc telemetry được cập nhật liên tục. Một mẫu cũ có thể bỏ nếu mẫu mới hơn đã đến; độ trễ thấp quan trọng hơn việc phát lại mọi mẫu cũ.

Thiết bị có thể chuyển từ Wi-Fi sang mạng di động. Người dùng không muốn phải đăng nhập lại hoặc khởi động lại toàn bộ phiên chỉ vì địa chỉ IP hoặc đường đi thay đổi.

### Yêu cầu kỹ thuật

| Yêu cầu | Mức quan trọng | Cách kiểm tra |
|---|---|---|
| Điều khiển và tin nhắn tin cậy | Bắt buộc | Không mất message đã được ứng dụng xác nhận |
| Nhiều luồng độc lập | Cao | Một luồng bị mất packet không chặn dữ liệu của luồng khác ở tầng transport |
| Độ trễ tương tác thấp | Cao | Đo p50/p95/p99 và thời gian đến byte đầu tiên |
| Chuyển mạng khi phiên đang chạy | Cao | Đánh giá khả năng tiếp tục connection sau khi đổi đường/IP |
| Dữ liệu trạng thái có thể bỏ mẫu cũ | Bắt buộc | Không để queue phát lại trạng thái đã lỗi thời |
| Kiểm soát congestion | Bắt buộc trên mạng dùng chung | Sender thích ứng khi có loss/RTT tăng |
| Bảo mật và xác thực peer | Bắt buộc | Mã hóa và xác minh danh tính endpoint |

## 2. Ba lựa chọn transport cung cấp điều gì?

### TCP: luồng byte tin cậy, có thứ tự

TCP cung cấp một luồng byte hai chiều. Nó xác nhận dữ liệu, retransmit khi cần, sắp xếp lại byte và dùng flow control cùng congestion control. Ứng dụng không nhận ranh giới message tự nhiên: một lần send() không tương ứng chắc chắn với một lần recv().

Ưu điểm:

- Có độ tin cậy và thứ tự byte ở transport.
- Được hỗ trợ rộng rãi bởi hệ điều hành, firewall, load balancer và thư viện.
- Có hệ sinh thái TLS phổ biến để bảo vệ dữ liệu ứng dụng.
- Phù hợp với API, tải tệp, database protocol và nhiều dịch vụ client-server.

Giới hạn liên quan đến kịch bản:

- Nếu một segment bị mất, byte phía sau trong cùng TCP stream chưa được giao lên ứng dụng cho đến khi khoảng trống được phục hồi. Đây là head-of-line blocking ở tầng TCP.
- Nếu ghép nhiều request qua một TCP connection, ứng dụng hoặc giao thức phía trên phải tự multiplex. Với HTTP/2, nhiều stream dùng chung một TCP connection nên mất packet ở TCP có thể làm chậm tất cả stream đang chia sẻ connection.
- Connection TCP thông thường gắn với bộ địa chỉ/port của hai đầu. Khi thiết bị đổi IP hoặc đường mạng, connection thường phải thiết lập lại; ứng dụng cần reconnect và khôi phục phiên.

### UDP thuần: datagram gọn nhẹ

UDP giữ ranh giới datagram: một lần gửi tương ứng một datagram ở tầng UDP, miễn là datagram được nhận đầy đủ. UDP không tự thiết lập connection, không xác nhận giao hàng, không retransmit, không sắp xếp lại và không loại trùng cho ứng dụng.

Ưu điểm:

- Header transport nhỏ và thao tác gửi/nhận datagram đơn giản.
- Ứng dụng có thể quyết định bỏ dữ liệu cũ, xử lý dữ liệu đến sai thứ tự hoặc gửi mẫu mới nhất.
- Không có cơ chế retransmission ở transport khiến dữ liệu cũ tự động được phát lại.
- Phù hợp với DNS, telemetry, voice/video thời gian thực và giao thức ứng dụng tự định nghĩa.

Giới hạn:

- Nếu cần tin cậy, ứng dụng phải tự thiết kế ACK, sequence number, timeout, retry, chống trùng và xử lý reorder.
- Nếu cần bảo mật, ứng dụng cần giao thức bảo mật phù hợp.
- UDP không tự cung cấp congestion control. Ứng dụng chạy trên Internet phải kiểm soát tốc độ và phản ứng với congestion; gửi vô hạn ở tốc độ cố định có thể gây hại cho mạng và các flow khác.
- Một datagram lớn có thể bị phân mảnh ở IP hoặc bị drop nếu vượt PMTU; nên tránh payload UDP lớn không cần thiết.

### QUIC: transport tin cậy trên UDP

QUIC là transport chạy trên UDP. Nó bổ sung các cơ chế mà UDP thuần không có:

- ACK và loss detection.
- Retransmission dữ liệu stream bị mất.
- Congestion control.
- Flow control ở connection và stream.
- TLS 1.3 được tích hợp trong handshake để xác thực và mã hóa.
- Nhiều stream độc lập trong một connection.
- Connection ID và cơ chế path validation hỗ trợ thay đổi đường mạng.

QUIC không biến UDP thành một datagram tin cậy theo cách đơn giản. Nó định nghĩa một transport hoàn chỉnh ở tầng trên UDP. Dữ liệu stream của QUIC có thứ tự trong từng stream; các stream khác có thể tiếp tục tiến triển khi một stream bị mất dữ liệu, miễn là congestion và các giới hạn connection cho phép.

QUIC cũng có QUIC DATAGRAM extension trong các triển khai hỗ trợ, cho phép gửi datagram không tin cậy bên cạnh stream tin cậy. Không nên giả định mọi thư viện hoặc server đều hỗ trợ extension này.

## 3. Bảng so sánh trước khi thử nghiệm

| Thuộc tính | TCP | UDP thuần | QUIC |
|---|---|---|---|
| Kiểu dữ liệu | Byte stream | Datagram | Stream độc lập; có thể có DATAGRAM extension |
| Bảo đảm giao hàng | Có, trong connection còn hoạt động | Không | Có cho dữ liệu stream |
| Thứ tự | Một thứ tự byte cho toàn stream | Không | Theo từng stream |
| Ranh giới message | Không | Có | Stream không giữ message boundary; DATAGRAM giữ datagram |
| ACK/retransmission | Có | Không ở transport | Có cho stream |
| Flow control | Receive window theo connection | Không ở transport | Connection và stream flow control |
| Congestion control | Có | Ứng dụng tự chịu trách nhiệm | Có |
| Mã hóa tích hợp | Không; thường dùng TLS riêng | Không | TLS 1.3 tích hợp |
| Multiplex nhiều luồng | Cần giao thức tầng trên | Ứng dụng tự thiết kế | Có |
| Thay đổi địa chỉ mạng | Thường cần reconnect | Có thể tiếp tục gửi datagram đến peer mới nếu ứng dụng quản lý | Connection ID và path validation hỗ trợ migration |
| Hệ sinh thái | Rất rộng | Rất rộng | Phụ thuộc thư viện, server, client và middlebox |

## 4. Chuẩn bị phòng lab

Thực hiện trong môi trường thử nghiệm mà bạn có quyền kiểm soát. Dùng hai máy, hai VM hoặc hai container có thể trao đổi packet. Ghi lại:

- Địa chỉ IP và interface của client/server.
- MTU và RTT cơ bản.
- Phiên bản hệ điều hành.
- Phiên bản iperf3, curl và Wireshark/tcpdump.
- Firewall rule và port thử nghiệm.
- Thời điểm bắt đầu/kết thúc mỗi lượt đo.

Trên máy Linux, có thể kiểm tra công cụ:

~~~bash
iperf3 --version
curl -V
tcpdump --version
~~~

Trong kết quả curl -V, kiểm tra phần Features có hỗ trợ HTTP/3 hay không. curl --http3-only chỉ hoạt động nếu binary curl được build với backend HTTP/3 phù hợp và server đích hỗ trợ HTTP/3.

### Chọn endpoint QUIC

Để thử HTTP/3, cần một server HTTPS đã bật HTTP/3/QUIC và có chứng chỉ TLS hợp lệ. Ưu tiên endpoint lab do nhóm quản lý để có thể capture ở cả client và server. Ghi rõ:

- Hostname và port UDP của HTTP/3 endpoint.
- Chứng chỉ và hostname verification.
- Phiên bản server và thư viện QUIC.
- Có bật HTTP/3 trên cùng hostname với HTTP/2/HTTP/1.1 hay không.

Không dùng --insecure để bỏ qua xác minh chứng chỉ trong bài đo. Nếu chứng chỉ không hợp lệ, sửa cấu hình lab trước khi đánh giá bảo mật.

## 5. Thí nghiệm A — đo TCP cơ bản

iperf3 giúp tạo workload TCP có thể lặp lại. Trên server:

~~~bash
iperf3 -s
~~~

Trên client, chạy một luồng TCP trong 30 giây:

~~~bash
iperf3 -c <SERVER_IP> -t 30 -P 1
~~~

Chạy lại với nhiều luồng song song:

~~~bash
iperf3 -c <SERVER_IP> -t 30 -P 4
~~~

Ghi throughput sender/receiver, retransmission nếu được báo, CPU và thời gian chạy. Nhiều stream iperf3 song song tạo nhiều TCP connection; chúng không giống nhiều stream multiplex trong một connection HTTP/2 hoặc QUIC.

### Điều cần quan sát

- TCP handshake có hoàn tất không?
- Throughput ổn định hay dao động?
- Khi có loss, retransmission và RTT thay đổi thế nào?
- Với một TCP connection, byte được giao theo thứ tự ra sao?
- Nhiều connection có chia sẻ công bằng băng thông trong môi trường lab không?

iperf3 đo năng lực truyền tải theo workload của nó. Kết quả không đại diện hoàn toàn cho độ trễ request/response, TLS handshake hoặc logic ứng dụng.

## 6. Thí nghiệm B — UDP thuần

Vẫn dùng iperf3 server ở bước trước. Trên client, gửi UDP với bitrate mục tiêu:

~~~bash
iperf3 -c <SERVER_IP> -u -b 10M -t 30
~~~

Chạy lại ở bitrate thấp hơn và cao hơn trong giới hạn an toàn của lab. Ví dụ, so sánh 2 Mbit/s, 10 Mbit/s và 20 Mbit/s nếu đường thử nghiệm có đủ năng lực. Không tăng tốc độ đột ngột trên mạng dùng chung.

Ghi các kết quả:

- Bitrate sender yêu cầu.
- Bitrate receiver đo được.
- Datagram loss và jitter mà iperf3 báo.
- CPU, packet rate và counter drop ở interface.

UDP không retransmit datagram bị mất. Nếu sender yêu cầu 10 Mbit/s nhưng receiver chỉ nhận được 8 Mbit/s, phần chênh lệch không tự được UDP gửi lại. Ứng dụng phải quyết định liệu mất dữ liệu có chấp nhận được hay cần xây dựng cơ chế riêng.

### Quan sát ranh giới datagram

Với một công cụ gửi/nhận UDP, gửi nhiều message có kích thước khác nhau và quan sát mỗi datagram riêng biệt trong packet capture. Một datagram UDP có độ dài được xác định trong header UDP; receiver không ghép hai datagram thành một luồng byte như TCP.

Nếu dùng netcat để thử nhanh, cú pháp listen UDP có thể khác giữa các bản triển khai:

~~~bash
# Ví dụ với netcat hỗ trợ cú pháp này
nc -u -l 9001

# Client gửi một dòng đến UDP server
echo "sample-datagram" | nc -u <SERVER_IP> 9001
~~~

Netcat không tự thêm sequence number, ACK, retry hoặc congestion control cho ứng dụng. Vì vậy, việc server hiển thị được một dòng chỉ chứng minh datagram đã được nhận trong lần thử đó; nó không chứng minh UDP tin cậy.

## 7. Thí nghiệm C — quan sát QUIC/HTTP/3

QUIC không được đo bằng cách gửi UDP tùy ý đến port HTTP/3. Client phải thực hiện QUIC handshake và nói giao thức ứng dụng tương thích, ví dụ HTTP/3.

Kiểm tra curl có hỗ trợ HTTP/3:

~~~bash
curl -V
~~~

Nếu có hỗ trợ, gửi request chỉ dùng HTTP/3 đến endpoint lab:

~~~bash
curl --http3-only --verbose https://<QUIC_HOST>/resource
~~~

Dùng --http3-only để không âm thầm fallback sang HTTP/2 hoặc HTTP/1.1. Xác nhận trong verbose output rằng kết nối thực sự dùng HTTP/3. Nếu lệnh báo không hỗ trợ HTTP/3, dùng một binary curl có backend HTTP/3 hoặc client QUIC khác được nhóm chuẩn hóa.

Để so sánh cùng endpoint khi server cũng bật HTTP/2:

~~~bash
curl --http2 --verbose https://<QUIC_HOST>/resource
curl --http3-only --verbose https://<QUIC_HOST>/resource
~~~

Giữ hostname, nội dung, kích thước response, client và điều kiện mạng giống nhau. Ghi thời gian kết nối, thời gian đến byte đầu tiên, tổng thời gian và giao thức được thương lượng.

### Điều cần quan sát

- QUIC handshake có hoàn tất không?
- TLS 1.3 được thương lượng và chứng chỉ có được xác minh không?
- Packet QUIC chạy trên UDP port nào?
- Có fallback không? Với --http3-only, request phải thất bại nếu không thiết lập được HTTP/3.
- Thời gian đến byte đầu tiên khác HTTP/2/TCP ra sao trong cùng điều kiện?
- Khi mất packet, các stream QUIC có biểu hiện khác một TCP stream duy nhất không?

Wireshark có thể nhận diện QUIC packet, nhưng payload ứng dụng thường được mã hóa. Để quan sát sâu hơn, cần key log phù hợp từ client trong lab hoặc log/qlog của triển khai QUIC. Không tắt TLS để làm packet dễ đọc hơn.

## 8. Thí nghiệm D — tạo điều kiện RTT và loss có kiểm soát

Để so sánh transport, hãy chạy lại cùng workload trong nhiều điều kiện:

| Profile | RTT mục tiêu | Loss mục tiêu | Mục đích |
|---|---:|---:|---|
| A — LAN | Thấp | 0% | Baseline |
| B — WAN | 80 ms | 0% | Xem chi phí RTT và handshake |
| C — Loss nhẹ | 80 ms | 1% | Quan sát recovery |
| D — Loss cao hơn | 80 ms | 3% | Xem tác động khi mạng kém ổn định |
| E — Jitter | 80 ms, jitter 20 ms | 0% | Đánh giá độ ổn định latency |

Đây là profile thử nghiệm gợi ý, không phải dự đoán hiệu năng. Chỉ tạo impairment trong network namespace, VM hoặc link lab cô lập. Không thêm netem lên interface production hoặc interface đang mang traffic thật.

Nếu nhóm đã có network emulator, dùng nó để áp dụng delay/loss/jitter đối xứng hoặc ghi rõ impairment chỉ ở một chiều. Nếu dùng Linux tc netem, xác nhận đúng interface test trước, ghi lại qdisc hiện tại và có kế hoạch khôi phục ngay sau bài đo. Một qdisc gắn nhầm interface có thể ảnh hưởng mọi traffic đi qua interface đó.

Mỗi profile cần chạy ít nhất ba lần. Đảo thứ tự giao thức giữa các lượt nếu có thể để giảm ảnh hưởng của tải nền và biến động môi trường.

## 9. Thí nghiệm E — kiểm tra multiplexing và head-of-line blocking

Thiết kế một workload có:

- Stream A tải một response lớn.
- Stream B gửi một message điều khiển nhỏ lặp lại.
- Stream C nhận một message chat nhỏ.

Với TCP đơn, ứng dụng có thể ghép logic các loại message trên cùng byte stream. Nếu một segment chứa byte bị mất, TCP không giao byte phía sau khoảng trống lên ứng dụng. Điều này có thể làm message điều khiển hoặc chat nằm sau dữ liệu lớn phải chờ.

Với HTTP/2, các request được multiplex thành nhiều stream ở tầng HTTP nhưng vẫn dùng chung một TCP connection. Mất packet TCP có thể chặn việc giao dữ liệu của tất cả HTTP/2 stream cho đến khi byte bị mất được phục hồi.

Với QUIC, HTTP/3 đặt các request trên các QUIC stream độc lập. Mất dữ liệu của stream A có thể làm stream A chờ retransmission, trong khi dữ liệu stream B hoặc C vẫn có thể được giao nếu không bị chặn bởi congestion, flow control hoặc các giới hạn chung khác.

~~~text
TCP / HTTP/2 trên một TCP connection
  byte stream: [A][A][A][B][C][A][A]
                    ^
                 segment mất
  Dữ liệu phía sau khoảng trống chờ TCP phục hồi

QUIC / HTTP/3
  Stream A: [A1] [A2 mất] [A3 chờ phục hồi]
  Stream B: [B1] [B2] [B3]  có thể tiếp tục
  Stream C: [C1] [C2]      có thể tiếp tục
~~~

QUIC không loại bỏ mọi tác động của loss. Các stream vẫn chia sẻ congestion control của connection; loss có thể làm giảm tốc độ gửi chung. Nếu nhiều stream frame nằm trong cùng packet bị mất, dữ liệu thuộc các stream đó đều cần được phục hồi. Điểm khác biệt là thứ tự byte của một stream không bắt buộc chặn việc giao dữ liệu của stream độc lập khác.

### Cách thực hiện

1. Tạo một response lớn và nhiều request nhỏ độc lập.
2. Chạy HTTP/2 trên TCP với nhiều request đồng thời.
3. Chạy HTTP/3 trên QUIC với cùng endpoint và nội dung tương đương.
4. Trong profile có loss, đo p95/p99 của request nhỏ trong khi response lớn đang chạy.
5. So sánh thời gian hoàn tất response lớn và độ trễ của request nhỏ.
6. Lặp lại và ghi rõ mức concurrency, loss, RTT và số connection.

Không dùng nhiều TCP connection riêng để kết luận về head-of-line blocking trong cùng connection. Nhiều connection có thể cô lập loss giữa các connection và làm sai câu hỏi đang kiểm tra.

## 10. Thí nghiệm F — yêu cầu thay đổi mạng

Kịch bản cuối mô phỏng thiết bị chuyển từ Wi-Fi sang mạng di động trong khi ứng dụng đang hoạt động. Trong lab, có thể mô phỏng bằng cách đổi route hoặc địa chỉ nguồn giữa hai mạng thử nghiệm, hoặc dùng thiết bị di động có hai đường mạng.

Kiểm tra riêng:

**TCP:** connection hiện tại thường gắn với tuple IP/port. Khi IP nguồn thay đổi, connection TCP cũ thường không tiếp tục được trên tuple mới. Ứng dụng reconnect, xác thực lại nếu cần và khôi phục session ở tầng ứng dụng.

**UDP thuần:** mỗi datagram độc lập, nên ứng dụng có thể gửi từ địa chỉ mới. Tuy nhiên, server có thể xem tuple mới là peer khác; ứng dụng phải xác thực lại, cập nhật mapping/session và xử lý datagram cũ đến muộn. UDP không tự bảo đảm phiên ứng dụng được giữ nguyên.

**QUIC:** connection ID cho phép QUIC nhận diện connection qua thay đổi địa chỉ/port trong những điều kiện hỗ trợ. Endpoint thực hiện path validation trước khi tin cậy đường mới. Migration không phải bảo đảm tuyệt đối: NAT, firewall, load balancer, policy mạng hoặc triển khai có thể chặn hoặc giới hạn nó.

Ghi:

- Có cần tạo connection mới không?
- Thời gian gián đoạn ứng dụng là bao lâu?
- Session và trạng thái đăng nhập có được giữ không?
- Có packet bị drop trong thời gian chuyển đường không?
- Server có xác thực path mới không?
- Ứng dụng có retry message đang chờ không và có tránh xử lý trùng không?

Không giả định QUIC migration tự động hoạt động trên mọi mạng. Phải thử với client, server, NAT và middlebox gần với môi trường triển khai.

## 11. Bảng ghi kết quả

Điền bảng sau cho mỗi profile mạng. Không điền số ước lượng; ghi số đo thực tế hoặc N/A nếu không đo được.

| Chỉ số | TCP | UDP thuần | QUIC |
|---|---:|---:|---:|
| Thời gian thiết lập phiên | | | |
| Time to first byte | | | |
| Throughput receiver | | | |
| p50 latency | | | |
| p95 latency | | | |
| p99 latency | | | |
| Packet/datagram loss | | | |
| Retransmission | | | |
| CPU client/server | | | |
| Bộ nhớ/queue | | | |
| Thời gian phục hồi sau đổi mạng | | | |
| Giữ phiên ứng dụng sau đổi mạng | | | |

Ghi chú về cách diễn giải:

- UDP thuần có thể có latency thấp trong một phép đo datagram, nhưng cần tính cả message bị mất và công việc ứng dụng phải tự xây dựng.
- TCP có thể cho throughput cao và ổn định trong mạng tốt; retransmission và ordered stream có chi phí khi loss xảy ra.
- QUIC có chi phí xử lý và trạng thái transport riêng; hiệu năng phụ thuộc thư viện, server, hardware, cấu hình và middlebox.
- Một phép đo HTTP/2 so với HTTP/3 cũng bao gồm khác biệt triển khai ứng dụng và server. Cố định càng nhiều biến càng tốt.

## 12. Chọn transport cho tình huống đã cho

Với ứng dụng cộng tác di động trong đề bài, lựa chọn chính phù hợp là **QUIC**, thường thông qua HTTP/3 hoặc một giao thức ứng dụng xây dựng trên QUIC.

Lý do:

1. Điều khiển, tin nhắn và nội dung có thể chạy trên các stream độc lập.
2. Mất dữ liệu ở một stream không buộc mọi stream khác chờ cùng thứ tự byte TCP.
3. QUIC cung cấp reliability, flow control và congestion control cho stream.
4. TLS 1.3 được tích hợp trong handshake.
5. Connection ID và path validation hỗ trợ tiếp tục connection khi thiết bị đổi địa chỉ mạng, nếu cả endpoint và mạng cho phép.

UDP thuần phù hợp với luồng trạng thái có thể bỏ mẫu cũ khi ứng dụng ưu tiên latency và tự kiểm soát tốc độ. Tuy nhiên, nếu dùng UDP thuần cho điều khiển và tin nhắn tin cậy, nhóm phải tự xây dựng nhiều cơ chế transport phức tạp, bao gồm congestion control và bảo mật. Điều đó làm tăng rủi ro triển khai.

TCP vẫn là lựa chọn hợp lý nếu môi trường cần tương thích rộng, không yêu cầu migration trong cùng connection và workload không bị ảnh hưởng đáng kể bởi head-of-line blocking. Một giải pháp TCP có thể dùng nhiều connection hoặc thiết kế lại protocol, nhưng cần cân nhắc chi phí kết nối, quản lý session và multiplexing.

### Quyết định theo từng loại dữ liệu

| Loại dữ liệu | Lựa chọn gợi ý | Lý do |
|---|---|---|
| Điều khiển phiên | QUIC reliable stream | Cần tin cậy, xác thực và thứ tự |
| Tin nhắn/tệp nhỏ | QUIC reliable stream | Nhiều trao đổi độc lập, cần tránh chặn chéo giữa stream |
| Trạng thái liên tục, mẫu cũ có thể bỏ | QUIC DATAGRAM nếu được hỗ trợ, hoặc UDP thuần với rate control | Không cần retransmit dữ liệu đã lỗi thời |
| API đơn giản, tương thích tối đa | TCP + TLS/HTTP/2 | Hệ sinh thái phổ biến, vận hành dễ |

QUIC không bắt buộc phải dùng cho mọi ứng dụng. Chỉ chọn nó khi yêu cầu về multiplexing, handshake, bảo mật hoặc migration có giá trị đủ lớn để chấp nhận chi phí triển khai và vận hành.

## 13. Các câu hỏi thiết kế cần trả lời trước khi chọn QUIC

- Client và server có thư viện QUIC được duy trì và hỗ trợ production không?
- Load balancer, firewall, NAT và observability stack có xử lý UDP/QUIC phù hợp không?
- Có cần HTTP/3 hay một giao thức ứng dụng tùy chỉnh trên QUIC?
- Có cần QUIC DATAGRAM không, và thư viện hai đầu có hỗ trợ extension đó không?
- Chính sách mạng có cho phép UDP trên port cần dùng không?
- Cần quản lý certificate, TLS version, key rotation và log/qlog như thế nào?
- Connection migration có được bật và kiểm thử với NAT/middlebox thực tế không?
- 0-RTT có thực sự cần không? Những request nào an toàn trước nguy cơ replay?
- Hệ thống có metric cho handshake, loss recovery, congestion, stream reset và migration không?

0-RTT trong QUIC resumption có thể giảm thời gian gửi dữ liệu ban đầu, nhưng dữ liệu 0-RTT có thể bị replay. Chỉ dùng cho thao tác an toàn khi replay, thường là thao tác idempotent hoặc không tạo tác dụng phụ. Không bật 0-RTT cho mọi request chỉ để giảm một vòng RTT.

## 14. Những lỗi dễ mắc trong bài lab

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| So sánh TCP một connection với UDP ở bitrate khác | Offered load không giống nhau | Cố định payload, thời lượng, tốc độ và concurrency |
| Cho rằng UDP nhanh hơn vì không retransmit | Có thể chỉ là mất dữ liệu mà không được báo | Ghi receiver bitrate, loss và jitter |
| Dùng nhiều TCP connection để kết luận TCP HOL không tồn tại | Mỗi connection có sequence space riêng | Kiểm tra nhiều stream trên cùng một TCP connection |
| Gọi UDP port HTTP/3 bằng netcat rồi kết luận QUIC lỗi | QUIC cần handshake và frame hợp lệ | Dùng client HTTP/3 hoặc QUIC tương thích |
| Dùng curl fallback rồi ghi kết quả là HTTP/3 | Request có thể đã dùng HTTP/2 hoặc HTTP/1.1 | Dùng --http3-only và xác minh verbose output |
| Bỏ qua certificate verification | Kết quả không còn kiểm tra xác thực server | Dùng chứng chỉ hợp lệ và hostname đúng |
| Giả định QUIC migration luôn thành công | Middlebox và path validation có thể ngăn migration | Thử trên mạng thực tế và ghi rõ điều kiện |
| Bật UDP bitrate quá cao trên mạng dùng chung | Có thể gây congestion cho flow khác | Chỉ thử trong lab cô lập, tăng tải từ từ |
| Diễn giải mọi chênh lệch là do giao thức | Server, runtime, TLS, CPU và cấu hình cũng ảnh hưởng | Cố định môi trường và lặp nhiều lần |

## 15. Báo cáo kết quả thực hành

Một báo cáo ngắn nên có:

1. Sơ đồ client/server và điểm capture.
2. Yêu cầu ứng dụng và tiêu chí chọn transport.
3. Phiên bản công cụ, server, client và thư viện.
4. Cấu hình workload: payload, concurrency, thời lượng, RTT, loss và jitter.
5. Bảng số đo cho TCP, UDP thuần và QUIC.
6. Packet capture hoặc log chứng minh giao thức thực sự được dùng.
7. Quan sát về retransmission, datagram loss, HOL blocking và migration.
8. Lựa chọn transport cho từng loại dữ liệu cùng lý do.
9. Giới hạn của thí nghiệm và điều cần xác minh trong production.

Nếu một tính năng không được công cụ hoặc endpoint hỗ trợ, ghi NOT TESTED thay vì suy luận kết quả. Ví dụ, nếu endpoint QUIC không hỗ trợ connection migration, bài lab không thể kết luận migration của QUIC thất bại về mặt giao thức.

## 16. Ghi nhớ

- TCP là byte stream tin cậy, có thứ tự; mất một segment có thể chặn byte phía sau trong cùng stream.
- UDP thuần giữ ranh giới datagram nhưng không tự bảo đảm giao hàng, thứ tự, chống trùng hoặc congestion control.
- QUIC chạy trên UDP và bổ sung ACK, loss recovery, congestion/flow control, TLS 1.3 và multiplexed streams.
- QUIC reliable stream có thứ tự trong từng stream; loss ở một stream không nhất thiết chặn stream khác, nhưng congestion control vẫn được chia sẻ.
- QUIC DATAGRAM extension có thể mang dữ liệu không tin cậy nếu triển khai hỗ trợ.
- Connection ID và path validation hỗ trợ migration khi địa chỉ/đường mạng thay đổi; middlebox vẫn có thể cản trở.
- UDP thuần phù hợp với dữ liệu mới nhất quan trọng hơn dữ liệu cũ, nhưng ứng dụng phải điều tiết tốc độ và thiết kế bảo mật.
- Đo cùng workload, RTT, loss, payload và concurrency; không suy ra hiệu năng chỉ từ tên giao thức.
- HTTP/3 cần client/server QUIC thực sự; xác minh giao thức bằng --http3-only và packet/log.
- Với kịch bản cộng tác di động nhiều luồng, QUIC là lựa chọn chính phù hợp; UDP thuần có thể dành cho telemetry không tin cậy và TCP vẫn hữu ích khi cần tương thích rộng.

### Tự kiểm tra

1. Vì sao TCP là stream còn UDP là datagram? Hệ quả với framing của ứng dụng là gì?
2. UDP thuần cần bổ sung những cơ chế nào nếu ứng dụng muốn tin cậy và thân thiện với mạng?
3. QUIC chạy trên UDP nhưng vì sao không thể xem nó là UDP thuần?
4. Head-of-line blocking của TCP ảnh hưởng thế nào đến nhiều HTTP/2 stream trên một connection?
5. QUIC stream độc lập giảm loại blocking nào và vẫn chia sẻ giới hạn nào?
6. Vì sao QUIC connection migration hữu ích cho thiết bị chuyển từ Wi-Fi sang mạng di động?
7. Tại sao migration vẫn cần path validation và có thể thất bại trong một số mạng?
8. Khi nào UDP DATAGRAM phù hợp hơn reliable stream?
9. Vì sao curl --http3-only phù hợp để xác minh HTTP/3 hơn một lệnh curl có fallback?
10. Với kịch bản trong bài, hãy nêu lý do chọn QUIC cho điều khiển/tin nhắn và lựa chọn cho telemetry có thể bỏ mẫu cũ.
