# Ánh xạ UDP có thời hạn dù giao thức không có kết nối

UDP không thiết lập kết nối như TCP. Mỗi datagram được gửi độc lập và header UDP không chứa handshake, trạng thái kết nối hay thông báo đóng phiên. Tuy vậy, NAT và firewall có trạng thái thường tạo một **mapping** hoặc **pinhole** tạm thời khi thấy lưu lượng UDP đi qua. Thiết bị giữ thông tin này để dịch địa chỉ/cổng và quyết định datagram chiều về có được phép đi vào hay không.

Mapping UDP thường được giữ trong một khoảng thời gian không có hoạt động. Khi timer hết hạn, thiết bị xóa trạng thái. Datagram gửi từ phía ngoài sau đó có thể không còn tìm được mapping để chuyển đến socket nội bộ, dù ứng dụng bên trong vẫn đang chạy và socket UDP vẫn mở. Đây là lý do ứng dụng realtime, game, thoại/video và các giao thức NAT traversal thường cần keepalive hoặc cơ chế phát hiện và khôi phục mapping.

Sau bài học, bạn có thể:

- Giải thích vì sao NAT giữ trạng thái cho UDP dù UDP là connectionless.
- Phân biệt NAT mapping với filtering state của firewall.
- Mô tả mapping được tạo, làm mới và hết hạn như thế nào.
- Phân biệt timeout của NAT với timeout của ứng dụng.
- Thiết kế UDP keepalive có chu kỳ, jitter và giới hạn tài nguyên phù hợp.
- Nhận biết endpoint thay đổi khi mapping hết hạn hoặc mạng chuyển đổi.
- Giải thích vai trò của STUN/ICE trong khám phá và duy trì đường truyền qua NAT.
- Chẩn đoán mapping expiry bằng packet capture, conntrack và log ứng dụng.

## 1. UDP không có kết nối, nhưng NAT vẫn cần trạng thái

UDP chỉ cung cấp dịch vụ datagram. Một socket UDP có thể gửi datagram đến nhiều peer và nhận datagram từ nhiều peer mà không cần TCP-style handshake. Header UDP không có SYN, FIN, sequence number hay connection ID.

NAT IPv4/PAT cần ghi nhớ phép dịch địa chỉ và cổng. Khi host nội bộ gửi một datagram, NAT có thể tạo trạng thái để thay địa chỉ/cổng nguồn riêng thành địa chỉ/cổng công cộng. Khi có datagram chiều về phù hợp, NAT tra mapping và chuyển packet đến host nội bộ.

Ví dụ host nội bộ `10.0.0.25:53000` gửi UDP đến server `198.51.100.40:9000`. NAT có địa chỉ công cộng `203.0.113.7` và chọn cổng ngoài `41000`:

```text
Host nội bộ                  NAT/PAT                       Server
10.0.0.25:53000  -- UDP -->  203.0.113.7:41000  -- UDP -->  198.51.100.40:9000
       |                         |
       |                         +-- lưu mapping tạm thời
       |                             10.0.0.25:53000
       |                             <-> 203.0.113.7:41000
       |                                  (và có thể gắn với remote endpoint)
       |                         |
       |<-- UDP response --------+<-------------------------|
```

Địa chỉ và cổng trong ví dụ chỉ để minh họa. NAT có thể chọn cổng ngoài khác, giữ nguyên cổng nếu có thể hoặc dùng thuật toán mapping phụ thuộc remote endpoint.

Mapping này là trạng thái của middlebox, không phải một kết nối UDP được giao thức UDP thiết lập. Ứng dụng có thể vẫn giữ socket mở trong khi NAT đã xóa mapping.

## 2. Mapping và filtering là hai khái niệm khác nhau

NAT mapping trả lời câu hỏi: địa chỉ/cổng nội bộ nào được dịch sang địa chỉ/cổng bên ngoài? Filtering trả lời câu hỏi: packet từ remote endpoint nào được phép đi qua mapping đó?

Hai cơ chế có thể có hành vi và timer riêng:

| Thành phần | Chức năng | Hết hạn có thể gây ra |
|---|---|---|
| NAT mapping | Dịch tuple địa chỉ/cổng giữa hai phía | NAT không còn biết chuyển packet ngoài vào socket nội bộ nào |
| Filtering/pinhole state | Quy định remote endpoint nào được phép gửi vào | Mapping có thể còn nhưng packet từ peer không được phép |
| Firewall conntrack state | Theo dõi lưu lượng để áp dụng rule/stateful inspection | Firewall có thể drop packet dù NAT translation vẫn còn |
| UDP socket state trong ứng dụng | Socket local bind và buffer của tiến trình | Ứng dụng không còn nhận được hoặc không còn xử lý datagram |

Vì vậy, thấy mapping trong bảng NAT chưa chắc mọi peer đều gửi vào được. Ngược lại, ứng dụng thấy socket vẫn bind cổng cũng không chứng minh NAT/firewall bên ngoài còn giữ trạng thái.

## 3. Mapping được tạo khi nào?

Trong mô hình NAT thông dụng, datagram đầu tiên đi từ mạng nội bộ ra ngoài tạo mapping động. NAT ghi lại địa chỉ/cổng nguồn bên trong và địa chỉ/cổng được dùng ở phía ngoài. Sau đó packet chiều về có thể được tra cứu qua bảng trạng thái.

Mapping động thường được tạo hoặc làm mới khi có packet outbound từ socket nội bộ. Một số NAT có mapping tĩnh hoặc cấu hình port forwarding, trong đó mapping tồn tại theo cấu hình thay vì chỉ dựa vào lưu lượng gần đây.

Các bước khái quát:

1. Ứng dụng bind UDP socket vào địa chỉ/cổng cục bộ.
2. Ứng dụng gửi datagram đến một remote endpoint.
3. NAT tạo hoặc tìm mapping cho tuple phù hợp.
4. NAT thay địa chỉ/cổng nguồn và chuyển datagram ra ngoài.
5. Remote server trả datagram đến địa chỉ/cổng công cộng.
6. NAT kiểm tra mapping và filtering state, rồi chuyển packet đến socket nội bộ nếu hợp lệ.
7. Khi không còn hoạt động trong thời gian quy định, timer có thể hết hạn và mapping bị xóa.

Không phải mọi thiết bị đều dùng cùng một kiểu mapping. Hành vi phụ thuộc NAT implementation, firewall, router gia đình, CGNAT của nhà mạng và chính sách mạng doanh nghiệp.

## 4. Mapping phụ thuộc endpoint như thế nào?

NAT có thể tạo mapping theo các mức phụ thuộc remote endpoint khác nhau. Điều này ảnh hưởng việc một keepalive gửi đến server A có duy trì mapping dùng cho peer B hay không.

| Kiểu mapping | Cách ánh xạ | Hệ quả thực tế |
|---|---|---|
| Endpoint-independent mapping | Cùng internal IP:port thường dùng cùng external IP:port cho nhiều remote endpoint | Một mapping có thể được dùng với nhiều peer, tùy filtering policy |
| Address-dependent mapping | Mapping phụ thuộc địa chỉ IP remote | Gửi đến IP khác có thể tạo mapping khác |
| Address-and-port-dependent mapping | Mapping phụ thuộc cả IP và port remote | Gửi keepalive đến một endpoint khác có thể không làm mới mapping của endpoint đang cần |

Đây là các kiểu hành vi NAT được dùng để mô tả mapping. Không thể kết luận loại NAT chỉ từ việc một lần gửi UDP thành công; cần kiểm tra hành vi với nhiều remote endpoint hoặc dùng công cụ NAT traversal.

Ví dụ: ứng dụng đang trao đổi UDP với peer B nhưng chỉ gửi keepalive đến server A. Nếu NAT dùng endpoint-dependent mapping, packet đến A có thể làm mới mapping của A trong khi mapping dành cho B vẫn hết hạn. Thiết kế keepalive phải tính đến peer và hành vi NAT thực tế.

## 5. Vì sao mapping UDP hết hạn?

NAT và firewall có giới hạn bộ nhớ. Nếu giữ mọi mapping UDP mãi mãi, thiết bị có thể tích lũy quá nhiều trạng thái từ socket không còn hoạt động. Timer giúp giải phóng entry không được sử dụng.

Mapping thường có idle timer. Khi thiết bị quan sát hoạt động phù hợp, timer có thể được làm mới. Khi không có packet trong thời gian timeout, entry bị xóa.

Khi mapping hết hạn:

- NAT có thể giải phóng cổng công cộng đã cấp.
- Packet mới từ bên trong có thể tạo mapping mới.
- Mapping mới có thể dùng lại cổng cũ hoặc được cấp cổng ngoài khác.
- Datagram từ remote peer đến mapping cũ có thể bị drop vì không còn entry để dịch.
- Firewall có thể có filtering/conntrack timeout riêng, nên mapping NAT còn tồn tại cũng chưa chắc packet được phép đi qua.

Việc hết hạn mapping không đóng socket nội bộ, không gửi FIN và không thông báo cho ứng dụng. Ứng dụng chỉ phát hiện gián tiếp qua việc không nhận được datagram, timeout của giao thức hoặc thông tin endpoint mới khi trao đổi lại.

## 6. Timer UDP có giá trị cố định không?

Không có một thời gian hết hạn duy nhất áp dụng cho mọi NAT. Timer phụ thuộc loại thiết bị, cấu hình, firmware, nhà mạng, tải, loại lưu lượng và chính sách firewall. Mạng di động, Wi-Fi công cộng, router gia đình và CGNAT có thể có hành vi khác nhau.

RFC 4787 đưa ra hướng dẫn cho NAT UDP: giá trị mặc định của UDP mapping timer không nên ngắn hơn 2 phút và khuyến nghị 5 phút hoặc hơn; thiết bị có thể áp dụng timeout ngắn hơn cho một số cổng cụ thể theo chính sách. Đây là hướng dẫn thiết kế cho NAT, không phải bảo đảm rằng mọi router/CGNAT đang sử dụng đều giữ mapping lâu như vậy.

Không nên mã hóa cứng một giả định như “UDP mapping luôn tồn tại 2 phút” hoặc “mọi NAT xóa mapping sau 30 giây”. Hãy đo trên đường mạng mục tiêu, chọn khoảng keepalive có biên an toàn và chuẩn bị xử lý việc mapping thay đổi.

## 7. Packet nào làm mới timer?

Thông thường, packet outbound từ host nội bộ là cách đáng tin cậy nhất để làm mới mapping động vì nó đi qua NAT theo đúng socket và remote endpoint đang dùng. Tuy nhiên, chi tiết refresh timer có thể khác giữa thiết bị và giữa mapping/filtering state.

Không nên giả định một datagram inbound bất kỳ sẽ làm mới mapping. Một số thiết bị có thể cập nhật một phần state khi nhận packet phù hợp; thiết bị khác chỉ refresh mapping khi thấy outbound packet hoặc có quy tắc riêng. Firewall conntrack cũng có thể có timeout và cách refresh riêng.

Khi thiết kế ứng dụng:

- Gửi keepalive từ đúng socket/port cần duy trì.
- Nếu NAT mapping phụ thuộc remote endpoint, gửi đến endpoint có liên quan đến mapping cần giữ.
- Không dựa vào traffic một chiều từ server để chắc chắn mapping còn sống.
- Nếu cần xác nhận hai chiều, dùng request/response ở tầng ứng dụng thay vì chỉ gửi packet một chiều.
- Kiểm tra mapping sau khi mạng đổi, socket được tạo lại hoặc thiết bị chuyển từ Wi-Fi sang mobile data.

## 8. Keepalive UDP là gì?

Keepalive là một datagram nhỏ được gửi định kỳ nhằm tạo hoạt động để middlebox tiếp tục giữ mapping hoặc trạng thái filtering. Payload có thể là một thông điệp rỗng nếu giao thức cho phép, một heartbeat riêng hoặc một thông điệp thuộc giao thức đang sử dụng.

Keepalive cần có định dạng được peer hiểu hoặc được middlebox chấp nhận. Không phải mọi NAT đều yêu cầu payload cụ thể; điều quan trọng thường là packet đi qua mapping đúng hướng và đúng tuple. Tuy nhiên, một firewall ứng dụng có thể lọc theo nội dung hoặc policy, vì vậy packet rỗng không phải lúc nào cũng phù hợp.

Keepalive không đồng nghĩa với:

- ACK của UDP.
- Bảo đảm packet tiếp theo sẽ đến.
- Xác nhận ứng dụng peer còn hoạt động.
- Bảo đảm NAT mapping sẽ không bao giờ hết hạn.
- Bảo đảm public IP/port không thay đổi khi mạng chuyển đổi.

Nếu ứng dụng cần biết peer có còn hoạt động, cần heartbeat hai chiều và timeout ở tầng ứng dụng. Nếu chỉ cần giữ mapping, một datagram outbound định kỳ có thể đủ trên nhiều mạng, nhưng vẫn cần xử lý trường hợp không có response hoặc mapping bị thay đổi.

## 9. Chọn chu kỳ keepalive

Chu kỳ keepalive cần ngắn hơn idle timeout dự kiến với một khoảng an toàn. Vì timer thực tế có thể không biết trước, hãy đo timeout trên các mạng mục tiêu và chọn giá trị thận trọng. Có thể dùng jitter để nhiều client không gửi đồng loạt cùng thời điểm.

Ví dụ, nếu thử nghiệm trên một loại mạng cho thấy mapping thường hết hạn sau khoảng 60 giây, ứng dụng có thể bắt đầu thử chu kỳ 20 giây rồi đo lại. Đây chỉ là ví dụ về cách tạo biên an toàn, không phải khuyến nghị cố định cho mọi NAT.

Các yếu tố cần cân bằng:

- **Idle timeout:** mapping có thể bị xóa trước lần keepalive tiếp theo.
- **Packet overhead:** chu kỳ quá ngắn làm tăng packet rate và chi phí xử lý.
- **Battery:** trên thiết bị di động, wakeup radio thường xuyên làm tăng tiêu thụ năng lượng.
- **Data usage:** keepalive nhỏ nhưng gửi đến nhiều server/peer có thể cộng thành lưu lượng đáng kể.
- **Server load:** hàng triệu client gửi heartbeat quá thường xuyên tạo tải lớn cho server.
- **Timer jitter:** scheduler của hệ điều hành có thể trì hoãn tác vụ, nhất là khi ứng dụng chạy nền.
- **Network transition:** đổi IP, interface hoặc NAT có thể làm mapping cũ mất hiệu lực dù keepalive vừa gửi.

Nên chọn chu kỳ theo latency/reliability budget và chính sách nền tảng. Ứng dụng di động có thể cần chu kỳ dài hơn hoặc dùng cơ chế push/relay phù hợp thay vì duy trì UDP mapping liên tục khi không cần realtime.

## 10. Ví dụ Python gửi keepalive định kỳ

Ví dụ sau gửi một heartbeat nhỏ đến server UDP từ cùng socket đã bind. Nó dùng monotonic clock để lập lịch và thêm jitter ngẫu nhiên nhỏ để tránh nhiều client đồng bộ.

```python
import random
import socket
import time

SERVER = ("198.51.100.40", 9000)
INTERVAL_SECONDS = 20.0  # ví dụ cho lab; cần đo theo NAT thực tế
JITTER_SECONDS = 2.0

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 0))  # để OS chọn local ephemeral port

try:
    next_send = time.monotonic()
    while service_is_running():
        now = time.monotonic()
        if now < next_send:
            time.sleep(next_send - now)

        payload = b"APP_KEEPALIVE_V1"
        try:
            sock.sendto(payload, SERVER)
        except OSError as exc:
            record_keepalive_send_error(exc)

        interval = INTERVAL_SECONDS + random.uniform(
            -JITTER_SECONDS, JITTER_SECONDS
        )
        next_send = time.monotonic() + interval
finally:
    sock.close()
```

Các hàm `service_is_running()` và `record_keepalive_send_error()` là placeholder. Ví dụ chỉ minh họa lịch gửi; nó không nhận phản hồi, không xác nhận peer còn sống và không biết NAT đã giữ mapping thành công hay chưa. Nếu cần xác minh hai chiều, bổ sung response có request ID/nonce và deadline.

Trong production, tránh `time.sleep()` trong thread xử lý nhiều socket. Dùng scheduler/event loop phù hợp, giới hạn số lần retry và ghi metric. Khi socket hoặc network interface được tạo lại, cần xác định liệu local port có còn như cũ hay không.

## 11. Heartbeat hai chiều và phát hiện peer mất liên lạc

Nếu ứng dụng cần biết peer có còn hoạt động, dùng thông điệp request/response:

1. Client gửi heartbeat có sequence hoặc nonce.
2. Server trả response chứa cùng ID.
3. Client ghi nhận RTT nếu response đến trước deadline.
4. Nếu không có response, client đánh dấu trạng thái nghi ngờ và thử lại theo backoff.
5. Sau ngưỡng thất bại, ứng dụng chuyển session sang trạng thái disconnected/reconnecting.

Một timeout không chứng minh peer đã tắt. Datagram request hoặc response có thể bị mất, bị trễ hoặc bị lọc. Cần nhiều lần thất bại, backoff và deadline tổng thể để tránh false positive.

Heartbeat hai chiều vừa tạo outbound traffic từ client vừa kiểm tra đường về, nhưng có chi phí lớn hơn keepalive một chiều. Tách hai mục tiêu trong thiết kế: giữ mapping và kiểm tra liveness. Có hệ thống chỉ cần mục tiêu thứ nhất; hệ thống điều khiển hoặc phiên realtime thường cần cả hai.

## 12. NAT rebinding và thay đổi endpoint

Khi mapping hết hạn rồi được tạo lại, NAT có thể cấp cùng cổng ngoài hoặc một cổng khác. Khi thiết bị chuyển Wi-Fi sang mạng di động, thay đổi địa chỉ IP, đổi router hoặc chuyển sang CGNAT khác, public endpoint có thể thay đổi hoàn toàn.

Hiện tượng peer quan sát thấy địa chỉ/cổng nguồn mới thường được gọi là **NAT rebinding** hoặc endpoint rebinding. Ứng dụng không nên giả định public IP/port đã khám phá trước đó tồn tại suốt phiên.

Hệ quả:

- Peer có thể tiếp tục gửi đến endpoint cũ và không nhận được response.
- Server có thể thấy datagram mới đến từ source port khác.
- Firewall/filtering state cũ có thể không còn áp dụng.
- Session logic cần nhận diện client bằng session ID hoặc credential, không chỉ bằng IP/port.
- Ứng dụng cần xác minh endpoint mới trước khi chuyển luồng dữ liệu sang endpoint đó.

Không tự động tin mọi datagram từ source port mới là cùng một client. Dùng authentication, nonce/challenge hoặc cơ chế session an toàn để chống giả mạo và hijacking.

## 13. STUN, ICE và keepalive trong NAT traversal

STUN cho phép endpoint khám phá địa chỉ/cổng mà server quan sát được từ phía ngoài. Kết quả cho biết mapping tại thời điểm truy vấn và trên đường đến STUN server đó; nó không bảo đảm mọi peer khác sẽ quan sát cùng mapping nếu NAT dùng endpoint-dependent mapping.

ICE sử dụng candidate gathering và connectivity checks để tìm đường truyền giữa các peer, thường kết hợp host, server-reflexive và relay candidates. Connectivity check/consent freshness có thể tạo lưu lượng định kỳ giúp duy trì trạng thái cần thiết, nhưng chu kỳ và semantics thuộc giao thức ICE cụ thể.

TURN relay chuyển datagram qua server trung gian khi kết nối trực tiếp không khả thi. Relay làm tăng đường đi và độ trễ nhưng thường ổn định hơn trong mạng NAT/firewall khó đi xuyên.

Không nhầm lẫn:

- **STUN:** khám phá mapping/địa chỉ quan sát từ server và hỗ trợ NAT traversal.
- **ICE:** chọn đường truyền bằng kiểm tra connectivity giữa các candidate.
- **TURN:** relay traffic khi đường trực tiếp không thành công.
- **Application keepalive:** thông điệp do ứng dụng định nghĩa để duy trì mapping hoặc kiểm tra liveness.

STUN response thành công một lần không chứng minh mapping sẽ tồn tại mãi. ICE/relay cũng cần xử lý network change, consent failure và session restart theo giao thức.

## 14. Khi nào keepalive không phải giải pháp tốt?

Keepalive có chi phí và không phải lúc nào cũng nên duy trì mapping:

- Ứng dụng chạy nền trên mobile có thể bị hệ điều hành suspend, khiến timer không chạy đúng lịch.
- NAT hoặc firewall có thể xóa state theo chính sách khác dù vẫn có packet nhỏ.
- Endpoint-dependent mapping yêu cầu packet đến đúng remote tuple.
- CGNAT hoặc mạng doanh nghiệp có thể áp dụng policy mà ứng dụng không kiểm soát.
- Gửi keepalive quá thường xuyên làm tăng pin, data usage và tải server.
- Nếu peer đã offline, keepalive một chiều chỉ tạo traffic mà không khôi phục session.

Nếu ứng dụng không cần nhận traffic unsolicited khi idle, có thể chấp nhận mapping hết hạn và tạo lại khi người dùng hoạt động. Nếu cần realtime liên tục, cân nhắc ICE/TURN hoặc transport/service được thiết kế cho NAT traversal thay vì tự giả định timer của NAT.

## 15. Chẩn đoán mapping expiry

Để xác định mapping có hết hạn hay packet bị mất ở nơi khác, cần quan sát cả phía trong và ngoài NAT nếu có thể.

Quy trình:

1. Ghi local IP/port và remote IP/port mà ứng dụng đang dùng.
2. Capture datagram outbound ở phía LAN và ghi public source IP/port ở phía WAN hoặc tại server.
3. Gửi một packet, sau đó để idle theo các khoảng thời gian tăng dần.
4. Sau mỗi khoảng, gửi datagram mới từ cùng socket và kiểm tra mapping còn giữ hay đã đổi.
5. Gửi response từ server đến endpoint công cộng vừa quan sát; xác nhận packet có đến LAN không.
6. Lặp lại với keepalive ở chu kỳ khác nhau.
7. So sánh mapping timer, firewall filtering và ứng dụng timeout.
8. Thử trên Wi-Fi, mobile data, VPN hoặc CGNAT nếu đó là môi trường triển khai.

Không kết luận mapping hết hạn chỉ vì không nhận response. Server, route, firewall, packet loss hoặc ứng dụng peer cũng có thể là nguyên nhân. Cần xác minh datagram outbound đã rời host, server đã nhận và response đã được phát.

## 16. Công cụ trên Linux và packet capture

### 16.1. Xem conntrack

Trên Linux dùng Netfilter conntrack, có thể kiểm tra UDP entries bằng:

```bash
sudo conntrack -L -p udp
```

Theo dõi event conntrack trong lúc tạo mapping, làm mới và chờ hết hạn:

```bash
sudo conntrack -E -p udp
```

Các entry thường thể hiện tuple gốc và tuple reply. Định dạng cụ thể phụ thuộc phiên bản conntrack/kernel. Nếu không có lệnh `conntrack`, có thể cần cài công cụ `conntrack-tools` theo quy trình quản trị của hệ thống.

### 16.2. Đọc timeout cấu hình

Một số Linux kernel expose timeout UDP conntrack qua sysctl:

```bash
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

Tên và khả năng tồn tại của tham số phụ thuộc kernel/module. Đây là cấu hình conntrack của host Linux đang kiểm tra, không nhất thiết là timer của router/NAT bên ngoài. Không thay đổi timeout hệ thống chỉ để sửa một ứng dụng trước khi hiểu tác động lên toàn bộ host.

### 16.3. Bắt gói bằng tcpdump

```bash
# Bắt UDP trên host nội bộ
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-lan.pcap

# Bắt trên giao diện WAN của NAT nếu có quyền
sudo tcpdump -nn -i eth0 'udp port 9000' -s 0 -w udp-wan.pcap
```

Thay `eth0` bằng giao diện WAN thực tế. So sánh source port trước và sau NAT để thấy translation. Nếu chỉ có capture ở LAN, dùng log server phía ngoài để xác định public tuple.

## 17. Phân tích bằng Wireshark

Các display filter cơ bản:

```text
udp.port == 9000
udp.srcport == 41000
udp.dstport == 9000
```

Quan sát:

- Source port bên trong và bên ngoài có thay đổi không.
- Sau một khoảng idle, packet outbound tạo mapping mới có dùng external port khác không.
- Server có gửi response đến public endpoint cũ hay endpoint mới.
- Response có xuất hiện ở WAN nhưng không xuất hiện ở LAN không.
- Có ICMP error hoặc firewall drop event liên quan không.
- Thời điểm packet cuối cùng trước idle và packet đầu tiên sau idle.

Wireshark chỉ hiển thị packet tại điểm capture. Nếu capture phía trong NAT không thấy packet inbound, chưa thể kết luận NAT drop nếu chưa biết packet có đến WAN interface hay không. Capture hai phía và log conntrack giúp khoanh vùng chính xác hơn.

## 18. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| UDP hoạt động lúc đầu, ngừng sau một thời gian idle | NAT mapping hoặc firewall state hết hạn | Đo idle interval, xem conntrack và capture hai phía |
| Gửi outbound lại thì traffic hoạt động | Outbound packet đã tạo/làm mới mapping | So sánh public tuple trước và sau idle |
| Keepalive đến server A nhưng peer B vẫn không nhận được | Endpoint-dependent mapping hoặc filtering | Kiểm tra tuple remote của mapping và gửi keepalive đúng peer |
| Public source port đổi sau idle | Mapping cũ hết hạn và NAT cấp mapping mới | Cập nhật endpoint qua STUN/ICE hoặc protocol signaling |
| Mapping còn nhưng inbound packet bị drop | Filtering state hoặc firewall policy hết hạn | Kiểm tra filtering/conntrack và remote endpoint |
| App timeout dù packet đã đến host | Socket bind sai, receive queue đầy hoặc app xử lý chậm | Kiểm tra `ss`, UDP counters và log receive loop |
| Chỉ lỗi trên mobile data hoặc CGNAT | Timer/policy hoặc network transition khác | Đo riêng từng mạng, kiểm tra endpoint rebinding |
| Keepalive làm tăng pin hoặc tải server | Chu kỳ quá ngắn hoặc số client lớn | Đo chi phí, tăng interval an toàn hoặc dùng relay/push phù hợp |

## 19. Checklist thiết kế keepalive

1. **Xác định mục tiêu:** chỉ duy trì NAT mapping hay còn cần kiểm tra peer liveness?
2. **Xác định tuple:** socket local port, remote IP/port và loại mapping/filtering có thể ảnh hưởng.
3. **Đo idle timeout:** kiểm tra trên các mạng mục tiêu thay vì dùng một giá trị giả định.
4. **Chọn chu kỳ có margin:** nhỏ hơn timeout quan sát được và tính đến scheduler jitter.
5. **Thêm jitter:** tránh hàng loạt client gửi đồng thời.
6. **Giới hạn tài nguyên:** tính packet rate tổng, server load, battery và data usage.
7. **Xử lý lỗi:** retry có backoff, deadline và giới hạn số lần thử.
8. **Phát hiện rebinding:** không giả định public IP/port không đổi.
9. **Xác thực endpoint mới:** dùng session credential, challenge hoặc cơ chế an toàn.
10. **Có phương án dự phòng:** signaling, ICE/TURN hoặc tạo lại session khi mapping không thể duy trì.

## 20. Những nhầm lẫn thường gặp

- **“UDP không có kết nối nên NAT không giữ trạng thái.”** NAT cần mapping để dịch địa chỉ/cổng và thường giữ entry tạm thời.
- **“Socket UDP còn mở nghĩa mapping vẫn còn.”** Socket thuộc host; mapping thuộc NAT/firewall và có timer riêng.
- **“NAT mapping và firewall filtering là một.”** Mapping dịch tuple; filtering quyết định remote endpoint được phép đi vào.
- **“Mọi NAT có cùng UDP timeout.”** Timer phụ thuộc thiết bị, cấu hình, mạng và policy.
- **“Một packet inbound bất kỳ luôn refresh mapping.”** Refresh behavior khác nhau; outbound packet từ đúng socket/tuple là cách chủ động phổ biến hơn.
- **“Keepalive là ACK của UDP.”** Keepalive không xác nhận delivery hoặc peer đã xử lý dữ liệu.
- **“Keepalive đến một server sẽ giữ mọi mapping.”** Endpoint-dependent mapping có thể cần traffic đến đúng remote endpoint.
- **“STUN tìm được public port thì port sẽ cố định.”** Mapping có thể hết hạn hoặc thay đổi khi peer, NAT hay network path thay đổi.
- **“Timeout ứng dụng chính là NAT timeout.”** Hai timer thuộc hai lớp khác nhau và có thể hết hạn độc lập.
- **“Không thấy packet ở LAN chứng minh NAT đã drop.”** Packet có thể chưa đến WAN hoặc đã bị thiết bị khác loại bỏ; cần capture ở nhiều điểm.

## 21. Ghi nhớ

UDP không có connection state ở transport, nhưng NAT/firewall thường tạo mapping và filtering state tạm thời khi thấy datagram. Mapping có idle timer; khi hết hạn, packet chiều về có thể không còn được chuyển đến socket nội bộ dù socket vẫn mở. RFC 4787 khuyến nghị UDP mapping timer mặc định ít nhất 2 phút và khuyến nghị 5 phút hoặc hơn, nhưng timer thực tế của router, firewall và CGNAT có thể khác.

Keepalive outbound từ đúng socket và remote tuple có thể làm mới mapping; không nên giả định inbound traffic hoặc packet gửi đến một server khác sẽ duy trì mọi mapping. Chọn chu kỳ có margin, jitter và tính đến pin, data usage cùng server load. Keepalive không phải ACK và không chứng minh peer còn sống. Khi mapping hết hạn hoặc endpoint rebinding xảy ra, ứng dụng cần phát hiện public IP/port mới, xác thực endpoint và khôi phục session. Dùng conntrack, packet capture hai phía và log ứng dụng để phân biệt mapping expiry với packet loss, filtering hoặc lỗi xử lý ở host.
