# Thông số TCP theo kết nối qua TCP_INFO

Trên Linux, `TCP_INFO` là socket option cho phép ứng dụng đọc một snapshot các thông số TCP của một socket cụ thể bằng `getsockopt()`. Dữ liệu có thể cho biết RTT ước lượng, biến thiên RTT, retransmission, số segment chưa được ACK, congestion window, MSS và một số chỉ số delivery/pacing rate tùy phiên bản kernel.

`TCP_INFO` hữu ích khi cần quan sát từng connection ngay trong ứng dụng hoặc thu thập metric theo socket. Nó bổ sung cho `ss -ti`, packet capture và counter tổng của hệ thống. Các giá trị là trạng thái tại thời điểm đọc, có thể thay đổi ngay sau đó; chúng không tự giải thích nguyên nhân mạng chậm và cũng không cho biết ứng dụng đã xử lý message hay chưa.

Sau bài học, bạn có thể:

- Đọc `TCP_INFO` bằng `getsockopt()` trên socket TCP Linux.
- Diễn giải RTT, RTT variation, RTO, MSS, unacked và retransmission.
- Phân biệt congestion window với receive window.
- Hiểu các trường delivery rate, pacing rate và bytes acknowledged trên kernel hỗ trợ.
- Kiểm tra độ dài struct để tương thích giữa phiên bản kernel/header.
- Thu thập thông số bằng C và quan sát tương đương qua `ss -ti`.
- Kết hợp `TCP_INFO` với packet capture, application metrics và counter hệ thống.
- Tránh kết luận sai từ một snapshot hoặc một counter đơn lẻ.

## 1. TCP_INFO là gì?

`TCP_INFO` là tùy chọn của socket TCP trên Linux. Ứng dụng gọi `getsockopt()` với:

- `level`: `IPPROTO_TCP`.
- `optname`: `TCP_INFO`.
- `optval`: buffer nhận cấu trúc `struct tcp_info`.
- `optlen`: kích thước buffer; kernel cập nhật độ dài dữ liệu trả về.

Ví dụ về ý nghĩa:

- Một client có RTT tăng đột ngột có thể đang đi qua đường truyền có độ trễ cao hơn hoặc queueing tăng.
- `tcpi_total_retrans` tăng trong một khoảng quan sát cho thấy TCP đã retransmit segment; cần packet capture để tìm thời điểm và pattern.
- `tcpi_snd_cwnd` thấp có thể phản ánh congestion control đang giới hạn lượng dữ liệu in-flight.
- `tcpi_unacked` cao cho biết có nhiều segment đang chờ xác nhận tại snapshot đó.

Đây là thông tin của một socket TCP cụ thể, không phải counter toàn máy. Nếu server có hàng nghìn connection, cần đọc từng socket được chọn hoặc lấy mẫu theo policy; không thể gọi một lần trên listener để đại diện cho mọi connection đã accept.

`TCP_INFO` là API đặc thù Linux. Một số hệ điều hành khác có tùy chọn mang tên tương tự nhưng cấu trúc, field và đơn vị có thể khác. Không sao chép layout `struct tcp_info` giữa Linux, BSD và macOS rồi giả định tương thích.

## 2. Đọc TCP_INFO bằng getsockopt()

Đoạn C sau minh họa cách lấy một số field phổ biến. Hàm nhận file descriptor của một TCP socket, thường là socket đã connect ở client hoặc socket đã được `accept()` ở server.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>

static void print_tcp_info(int fd) {
    struct tcp_info info;
    memset(&info, 0, sizeof(info));

    socklen_t len = sizeof(info);
    if (getsockopt(fd, IPPROTO_TCP, TCP_INFO, &info, &len) == -1) {
        perror("getsockopt(TCP_INFO)");
        return;
    }

    printf("TCP_INFO returned %u bytes\n", (unsigned)len);

    if (len >= offsetof(struct tcp_info, tcpi_rtt) + sizeof(info.tcpi_rtt)) {
        printf("rtt_us=%u\n", info.tcpi_rtt);
    }
    if (len >= offsetof(struct tcp_info, tcpi_rttvar) + sizeof(info.tcpi_rttvar)) {
        printf("rttvar_us=%u\n", info.tcpi_rttvar);
    }
    if (len >= offsetof(struct tcp_info, tcpi_rto) + sizeof(info.tcpi_rto)) {
        printf("rto_us=%u\n", info.tcpi_rto);
    }
    if (len >= offsetof(struct tcp_info, tcpi_snd_cwnd) + sizeof(info.tcpi_snd_cwnd)) {
        printf("snd_cwnd_segments=%u\n", info.tcpi_snd_cwnd);
    }
    if (len >= offsetof(struct tcp_info, tcpi_unacked) + sizeof(info.tcpi_unacked)) {
        printf("unacked_segments=%u\n", info.tcpi_unacked);
    }
    if (len >= offsetof(struct tcp_info, tcpi_total_retrans) + sizeof(info.tcpi_total_retrans)) {
        printf("total_retrans_segments=%u\n", info.tcpi_total_retrans);
    }
}
```

Ví dụ dùng `offsetof()` để chỉ đọc field nếu kernel trả đủ byte cho field đó. Các field trong ví dụ là những field có trong các Linux header phổ biến; khi biên dịch trên hệ thống cũ, tên field cũng phải có trong header đang dùng. `TCP_INFO` cần một TCP socket hợp lệ; nếu gọi với socket không phải TCP hoặc trạng thái không phù hợp, `getsockopt()` có thể trả lỗi.

Trong chương trình thực tế, gọi hàm sau khi connection đã được thiết lập và ở thời điểm cần quan sát. Có thể lấy snapshot định kỳ, nhưng không nên gọi quá thường xuyên đến mức tạo overhead đáng kể hoặc ghi log cho mỗi lần đọc.

## 3. Độ dài struct và tương thích phiên bản

Linux kernel có bổ sung field vào `struct tcp_info` theo thời gian. Header dùng khi biên dịch và kernel đang chạy có thể không cùng phiên bản. Vì vậy, không nên giả định kernel luôn trả đủ toàn bộ struct mà chương trình biên dịch biết.

Các nguyên tắc:

- Khởi tạo struct về 0 trước khi gọi `getsockopt()` để phần chưa được kernel ghi không chứa dữ liệu rác.
- Truyền `sizeof(info)` qua `optlen` làm kích thước buffer nhận tối đa.
- Đọc lại `optlen` sau lời gọi; kernel có thể trả độ dài thực tế.
- Chỉ truy cập field nằm hoàn toàn trong phần dữ liệu được trả về.
- Không parse raw bytes bằng offset tự đặt hoặc hard-code kích thước struct.
- Khi cần field mới, kiểm tra Linux UAPI header và kernel tối thiểu mà ứng dụng hỗ trợ.

Kiểm tra `len` bảo vệ chương trình khỏi đọc field chưa được trả. Nó không giúp mã nguồn biên dịch nếu header cũ hoàn toàn không định nghĩa tên field đó; muốn hỗ trợ header cũ, cần conditional compilation theo header/build configuration hoặc chỉ dùng nhóm field chung.

Không gửi nguyên struct qua mạng hoặc lưu binary layout làm format telemetry ổn định. Hãy chuyển các field cần thiết thành schema ứng dụng có version, tên và đơn vị rõ ràng.

## 4. Các field thường gặp và đơn vị

Các field có sẵn phụ thuộc kernel và header. Bảng sau mô tả những field Linux thường gặp; hãy kiểm tra header của nền tảng mục tiêu trước khi dựa vào chúng.

| Field | Ý nghĩa | Đơn vị/diễn giải |
|---|---|---|
| `tcpi_state` | Trạng thái TCP hiện tại | Giá trị enum TCP state của Linux |
| `tcpi_rto` | Retransmission timeout hiện tại | Microsecond |
| `tcpi_rtt` | RTT ước lượng đã làm mượt | Microsecond |
| `tcpi_rttvar` | Độ biến thiên RTT ước lượng | Microsecond |
| `tcpi_snd_mss` | MSS dùng cho chiều gửi | Byte payload mỗi segment theo TCP state |
| `tcpi_rcv_mss` | MSS nhận được/ước lượng cho chiều nhận | Byte |
| `tcpi_unacked` | Số segment đang chưa được ACK | Segment, không phải byte |
| `tcpi_sacked` | Số segment được SACK ghi nhận trong state TCP | Segment |
| `tcpi_lost` | Số segment đang được TCP xem là lost | Segment tại snapshot |
| `tcpi_total_retrans` | Tổng số segment retransmit được ghi nhận cho connection | Counter tích lũy theo connection |
| `tcpi_snd_ssthresh` | Slow-start threshold | Segment theo cách biểu diễn của Linux |
| `tcpi_snd_cwnd` | Congestion window | Segment; nhân gần đúng với MSS để ước lượng byte |
| `tcpi_bytes_acked` | Số byte đã được ACK theo counter của connection | Byte; có trên kernel mới hơn |
| `tcpi_bytes_received` | Số byte nhận được theo counter của connection | Byte; có trên kernel mới hơn |
| `tcpi_delivery_rate` | Ước lượng tốc độ giao dữ liệu | Byte/second; có trên kernel mới hơn |
| `tcpi_pacing_rate` | Tốc độ pacing do TCP stack đặt | Byte/second; có trên kernel mới hơn |
| `tcpi_min_rtt` | RTT nhỏ nhất được ghi nhận trong state | Microsecond; có trên kernel mới hơn |

Không phải field nào cũng có trên mọi kernel. Một số field mới còn phụ thuộc congestion control algorithm hoặc trạng thái connection. Nếu field không được hỗ trợ, không diễn giải giá trị 0 là phép đo thực tế bằng 0.

## 5. RTT, RTT variation và RTO

Ba thông số thường được xem cùng nhau:

- **RTT (`tcpi_rtt`):** ước lượng round-trip time mà TCP duy trì, thường được biểu diễn bằng microsecond.
- **RTT variation (`tcpi_rttvar`):** độ biến thiên của các mẫu RTT; giá trị lớn cho thấy RTT dao động nhiều.
- **RTO (`tcpi_rto`):** thời gian chờ trước khi TCP retransmit do timeout nếu chưa nhận được xác nhận phù hợp.

Ví dụ snapshot:

```text
rtt_us=24000
rttvar_us=5000
rto_us=200000
```

Diễn giải: RTT ước lượng khoảng 24 ms, variation khoảng 5 ms và RTO hiện tại khoảng 200 ms. Đây là ví dụ minh họa, không phải ngưỡng tốt/xấu phổ quát. TCP dùng thuật toán ước lượng và backoff RTO theo chuẩn cùng implementation; RTO không đơn giản là `RTT + một hằng số`.

Khi RTT tăng, hãy so sánh với baseline của cùng đường truyền, thời điểm và workload. RTT có thể tăng do route thay đổi, queueing, wireless retransmission ở tầng thấp, congestion hoặc receiver ACK chậm. `TCP_INFO` cho biết ước lượng của TCP stack; packet capture và telemetry mạng giúp xác định bối cảnh.

## 6. Congestion window và receive window

Hai giới hạn thường bị nhầm:

- **Congestion window (`cwnd`):** giới hạn lượng dữ liệu sender có thể đưa vào mạng mà chưa được ACK, do congestion control của sender quản lý.
- **Receive window (`rwnd`):** giới hạn do receiver quảng bá để cho biết lượng dữ liệu nó có thể tiếp nhận trong buffer.

Lượng dữ liệu in-flight thường bị giới hạn bởi giá trị nhỏ hơn giữa congestion window và receive window, cùng các giới hạn protocol khác.

`tcpi_snd_cwnd` là congestion window, thường biểu diễn theo số segment. Nó không phải dung lượng receive buffer và không phải số byte có thể gửi ngay. Để ước lượng byte trong cwnd, có thể nhân số segment với MSS hiện tại, nhưng đây chỉ là ước lượng vì segment thực tế, options và trạng thái gửi có thể khác.

Ví dụ:

```text
snd_cwnd = 20 segments
snd_mss  = 1448 bytes
ước lượng cwnd bytes ≈ 20 * 1448 = 28,960 bytes
```

Nếu `cwnd` nhỏ, sender có thể đang ở slow start, congestion avoidance hoặc đã giảm window sau dấu hiệu congestion/loss. Cần xem `ssthresh`, RTT, retransmission và delivery rate theo thời gian; một snapshot không cho biết thuật toán congestion control đã đi qua trạng thái nào.

Không dùng `tcpi_snd_cwnd` để kết luận receiver hết buffer. Khi cần điều tra receive-window limitation, xem advertised window trong packet capture hoặc các field/window tương ứng mà kernel và công cụ cung cấp.

## 7. Unacked, lost và retransmission

Các field liên quan loss cho biết TCP stack đang theo dõi segment chưa được xác nhận hoặc đã phải gửi lại:

- `tcpi_unacked`: số segment đang outstanding và chưa được ACK.
- `tcpi_lost`: số segment đang được TCP xem là lost tại snapshot.
- `tcpi_retrans`: thông tin retransmission hiện thời theo định nghĩa kernel.
- `tcpi_total_retrans`: counter tổng retransmitted segment trong connection.

Nếu `tcpi_total_retrans` tăng giữa hai lần lấy mẫu, connection đã retransmit thêm segment. Tuy nhiên, retransmission không phải lúc nào cũng chứng minh packet bị drop trên đường truyền. Reordering, ACK bị mất, capture không đầy đủ hoặc spurious retransmission có thể ảnh hưởng diễn giải.

Để tính delta counter:

\[
\Delta retrans = retrans_{sample\ 2} - retrans_{sample\ 1}
\]

Ghi kèm khoảng thời gian giữa hai sample và lượng byte/segment truyền trong cùng khoảng. Một connection truyền 10 GB có vài retransmission có ý nghĩa khác connection chỉ truyền 1 KB nhưng có cùng số retransmission.

Không cộng `tcpi_total_retrans` của nhiều snapshot như thể mỗi snapshot là một event mới; đây là counter tích lũy. Hãy lấy hiệu giữa các snapshot liên tiếp của cùng connection và xử lý trường hợp connection mới hoặc counter reset.

## 8. Delivery rate, pacing rate và bytes acknowledged

Một số kernel mới cung cấp các field hỗ trợ quan sát throughput của TCP:

- `tcpi_bytes_acked`: byte đã được ACK theo counter connection.
- `tcpi_bytes_received`: byte nhận theo counter connection.
- `tcpi_delivery_rate`: ước lượng tốc độ dữ liệu được TCP giao.
- `tcpi_pacing_rate`: tốc độ pacing mà TCP stack dự định dùng để điều tiết packet.
- `tcpi_min_rtt`: RTT nhỏ nhất được ghi nhận.

`delivery_rate` và `pacing_rate` thường tính bằng byte/second. Chúng là ước lượng ở transport stack, không nhất thiết bằng goodput ứng dụng. Payload có thể chứa header ứng dụng, compression, framing hoặc dữ liệu được gửi lại; ứng dụng cũng có thể chưa đọc hết byte đã đến kernel.

Một số thuật toán congestion control như BBR sử dụng delivery rate và RTT để ước lượng đặc tính đường truyền. Khi so sánh các connection dùng thuật toán khác nhau, cần biết congestion control algorithm đang chạy và không giả định mọi field có cùng ý nghĩa vận hành trong mọi phiên bản.

Nếu `tcpi_delivery_rate_app_limited` được kernel hỗ trợ và bật, nó cho biết mẫu delivery rate có thể bị giới hạn bởi ứng dụng vì sender không có đủ dữ liệu để gửi. Khi đó, delivery rate thấp không nhất thiết là network bottleneck.

## 9. Lấy thông số bằng ss -ti

Trên Linux, `ss` là công cụ nhanh để xem TCP socket và thông tin nội bộ tương tự một phần của `TCP_INFO`.

```bash
# Liệt kê TCP socket cùng thông tin nội bộ
ss -tin

# Xem TCP socket đến endpoint cụ thể
ss -tin dst 198.51.100.20

# Xem socket đang lắng nghe
ss -ltn
```

Tùy phiên bản iproute2 và kernel, `ss -ti` có thể hiển thị các trường như:

```text
rtt:24.0/5.0
rto:200
mss:1448
cwnd:20
bytes_acked:123456
delivery_rate:8.5Mbps
retrans:1/4
```

Đây là ví dụ định dạng minh họa; field, đơn vị hiển thị và cách viết có thể khác theo phiên bản. Đọc chú giải trong man page `ss(8)` và tài liệu iproute2 của hệ thống đang dùng.

`ss -ti` tiện cho điều tra thủ công. `TCP_INFO` phù hợp hơn khi ứng dụng cần thu thập snapshot theo connection, gắn với request/session ID hoặc xuất metric có cấu trúc.

## 10. Đọc TCP_INFO theo thời gian thay vì một snapshot

Các field TCP thay đổi nhanh. Một snapshot đơn lẻ có thể chụp đúng lúc sender vừa retransmit, vừa giảm cwnd hoặc vừa nhận ACK. Để hiểu xu hướng, lấy mẫu ở chu kỳ phù hợp và lưu timestamp monotonic cùng connection identity.

Ví dụ bảng quan sát:

| Thời điểm | RTT | cwnd | unacked | total retrans | delivery rate |
|---|---:|---:|---:|---:|---:|
| t0 | 18 ms | 32 | 4 | 0 | 12 MB/s |
| t1 | 21 ms | 32 | 7 | 0 | 11 MB/s |
| t2 | 85 ms | 12 | 10 | 2 | 3 MB/s |
| t3 | 72 ms | 14 | 6 | 2 | 4 MB/s |

Ví dụ cho thấy RTT tăng, cwnd giảm, unacked tăng và retransmission counter tăng trong cùng giai đoạn; đây là dấu hiệu cần điều tra congestion/loss hoặc thay đổi đường truyền. Không thể chỉ từ bảng này xác định chính xác packet bị drop ở đâu hay nguyên nhân gốc là gì.

Metric nên lưu:

- Timestamp và connection lifetime.
- Local/remote IP, port và address family (theo chính sách bảo vệ dữ liệu).
- RTT, RTT variation và RTO.
- MSS, cwnd, ssthresh và unacked.
- Delta retransmission counter.
- Delivery/pacing rate nếu có.
- Application bytes/messages và request latency để đối chiếu.

Tránh label metric bằng full 5-tuple cho mọi connection trong hệ thống lớn vì cardinality có thể tăng rất nhanh. Có thể lấy sample theo connection, tổng hợp theo service/route hoặc dùng connection ID nội bộ có thời hạn.

## 11. Kết hợp TCP_INFO với packet capture

`TCP_INFO` cho biết kernel đang ước lượng và quản lý connection như thế nào. Packet capture cho biết packet quan sát được tại điểm bắt. Hai nguồn bổ sung nhau:

| Quan sát TCP_INFO | Tìm gì trong capture? | Hướng điều tra |
|---|---|---|
| RTT tăng | Khoảng cách thời gian giữa data và ACK; retransmission; packet đi đường khác | Queueing, route, loss hoặc receiver ACK delay |
| `total_retrans` tăng | Sequence range được gửi lại, duplicate ACK, SACK và RTO | Packet loss, reordering hoặc ACK loss |
| cwnd giảm | Loss indication, ECN nếu có, ACK pattern | Congestion control phản ứng với network signals |
| unacked tăng | Data đã gửi nhưng ACK chưa về | Đường về, receiver, packet drop hoặc capture thiếu chiều |
| delivery rate thấp | Payload/ACK rate và ứng dụng có đang cấp dữ liệu không | Network-limited hay app-limited |
| RTO lớn | Khoảng chờ trước retransmission và RTT variation | Đường truyền dao động hoặc thiếu ACK |

Packet capture có thể bị ảnh hưởng bởi TSO/GSO/GRO, checksum offload và capture drop. Nếu `TCP_INFO` báo retransmission nhưng capture không thấy segment gửi lại, có thể capture không ở đúng interface/chiều hoặc packet bị bỏ tại công cụ.

## 12. Phân biệt counter theo connection và counter toàn hệ thống

`TCP_INFO` là thông tin cho một socket. Linux cũng có các counter TCP tổng hợp, thường quan sát qua `nstat`, `/proc/net/snmp` hoặc hệ thống monitoring.

Ví dụ:

```bash
# Counter TCP tổng của host
nstat -az | grep '^Tcp'

# Thống kê socket TCP
ss -s

# Chi tiết các TCP socket
ss -tin
```

Counter toàn hệ thống giúp nhận ra xu hướng chung như retransmission tăng, failed connection hoặc reset tăng. Nhưng chúng không chỉ ra connection cụ thể nào gây ra sự kiện. `TCP_INFO` giúp khoanh vùng connection; packet capture và log ứng dụng giúp tìm nguyên nhân.

Đừng cộng counter toàn hệ thống với counter theo socket như thể cùng một phạm vi. Cũng không so sánh raw counter giữa hai host nếu thời gian uptime, traffic volume và sampling interval khác nhau.

## 13. UDP không có TCP_INFO

`TCP_INFO` chỉ dành cho TCP. UDP không có congestion window, sequence-based ACK hay retransmission state ở transport layer như TCP, nên không thể dùng cùng struct để đánh giá một UDP socket.

Với UDP, các nguồn quan sát thường gồm:

- `ss -u -a -m` để xem UDP socket, receive/send queue và memory.
- `nstat -az` hoặc `/proc/net/snmp` để xem UDP datagram, error và receive-buffer drop counters.
- `SO_RXQ_OVFL` trên Linux để nhận ancillary data về số packet bị drop do socket receive queue overflow, nếu ứng dụng hỗ trợ `recvmsg()` và xử lý cmsg đúng cách.
- Packet capture để xem datagram đến interface, kích thước, fragmentation và khoảng thời gian.
- Application sequence number, request ID, timeout và custom ACK nếu protocol cần theo dõi loss/reordering.

Không suy ra UDP packet loss chỉ từ một timeout. Cần đối chiếu sender counter, capture ở các điểm khác nhau, socket drop counter và sequence number ứng dụng.

## 14. Chẩn đoán theo mẫu triệu chứng

| Triệu chứng | Field/công cụ cần xem | Diễn giải có thể |
|---|---|---|
| Ứng dụng chậm, RTT tăng | `tcpi_rtt`, `tcpi_rttvar`, `tcpi_rto`, capture data/ACK | Đường truyền hoặc queueing tăng độ trễ |
| Retransmission tăng | `tcpi_total_retrans`, `tcpi_lost`, duplicate ACK/SACK | Loss, reordering hoặc ACK bị mất |
| Throughput thấp, cwnd nhỏ | `tcpi_snd_cwnd`, `tcpi_snd_ssthresh`, MSS, delivery rate | Congestion window giới hạn sender hoặc vừa giảm sau congestion |
| Unacked cao kéo dài | `tcpi_unacked`, receive window trong capture, ACK timeline | Receiver/đường về chậm hoặc sender đang có nhiều dữ liệu in-flight |
| Delivery rate thấp nhưng không có retransmission | `tcpi_delivery_rate`, app-limited flag, application queue | Ứng dụng có thể không cung cấp đủ dữ liệu để gửi |
| RTO lớn và RTT dao động | `tcpi_rto`, `tcpi_rttvar`, packet timeline | RTT variation hoặc thiếu ACK làm TCP tăng timeout |
| TCP_INFO không có field mới | `optlen`, kernel/header version | Field không được kernel hỗ trợ hoặc header/struct cũ |
| UDP app timeout | UDP socket queue, `UdpRcvbufErrors`, capture và sequence ID | Datagram chưa đến, bị drop hoặc app xử lý chậm |

Một field bất thường chỉ tạo giả thuyết. Xác minh bằng ít nhất một nguồn độc lập: packet capture, application timing, socket queue, route/firewall counter hoặc phép đo từ peer.

## 15. Quy trình thu thập an toàn trong production

1. Chọn connection cần điều tra theo service, thời gian hoặc request/session ID.
2. Lấy TCP_INFO sau khi socket đã established; không giả định listener đại diện cho connection con.
3. Thu thập ở chu kỳ vừa đủ để thấy xu hướng; tránh polling mỗi vài microsecond.
4. Ghi timestamp monotonic và wall-clock để liên hệ với log/capture.
5. Gắn rõ đơn vị cho từng field: microsecond, byte, byte/second hoặc segment.
6. Tính delta cho counter tích lũy như total retrans và bytes acked.
7. Bảo vệ thông tin địa chỉ/port và connection metadata theo chính sách dữ liệu.
8. Giới hạn cardinality, sampling và retention của metric.
9. Khi phát hiện bất thường, capture một khoảng ngắn có filter hẹp và kiểm tra ở cả hai đầu nếu cần.
10. So sánh trước/sau thay đổi trong cùng workload và cùng khoảng thời gian.

Không bật debug hoặc capture payload rộng trên toàn bộ traffic chỉ để đọc TCP_INFO. Snapshot TCP_INFO không cần lưu nội dung ứng dụng; giữ telemetry ở mức cần thiết sẽ giảm rủi ro dữ liệu nhạy cảm và overhead.

## 16. Những nhầm lẫn thường gặp

- **“TCP_INFO là counter toàn máy.”** Nó mô tả một TCP socket cụ thể.
- **“RTT bằng latency xử lý ứng dụng.”** RTT là ước lượng round-trip ở TCP; application latency còn gồm queue, parse, database và xử lý.
- **“RTO là RTT.”** RTO là timeout retransmission được tính từ RTT và variation cùng thuật toán TCP.
- **“cwnd là receive window.”** cwnd do sender congestion control quản lý; receive window do receiver quảng bá.
- **“unacked đếm byte.”** `tcpi_unacked` là số segment outstanding theo cách biểu diễn của Linux.
- **“total_retrans tăng chứng minh packet bị drop.”** Có thể có reordering, ACK loss hoặc spurious retransmission; cần capture để xác minh.
- **“delivery_rate là goodput ứng dụng.”** Đây là ước lượng ở TCP stack, có thể khác payload hữu ích mà ứng dụng xử lý.
- **“Field không có nghĩa giá trị bằng 0.”** Kernel cũ có thể không trả field; phải kiểm tra `optlen` và khả năng hỗ trợ.
- **“Có thể lưu raw struct làm format telemetry.”** Layout thay đổi theo kernel/header; xuất schema có version và đơn vị.
- **“TCP_INFO dùng được cho UDP.”** UDP cần socket counters, packet capture và telemetry ứng dụng riêng.

## 17. Ghi nhớ

Trên Linux, `getsockopt(fd, IPPROTO_TCP, TCP_INFO, ...)` cung cấp snapshot trạng thái TCP theo từng socket. Những field thường hữu ích gồm RTT/RTT variation/RTO (microsecond), MSS (byte), unacked (segment), congestion window (segment) và total retransmission (counter). Kernel mới có thể cung cấp thêm bytes acknowledged, delivery rate, pacing rate và minimum RTT.

Luôn kiểm tra độ dài dữ liệu trả về và khả năng hỗ trợ của kernel/header; không hard-code layout hoặc lưu raw struct như schema ổn định. Đọc xu hướng qua nhiều snapshot, tính delta cho counter và phân biệt cwnd với receive window. Kết hợp `TCP_INFO` với `ss -ti`, packet capture, application latency và system counters để xác định bottleneck. UDP không có TCP_INFO; hãy dùng UDP socket queue/drop counters, packet capture và sequence/ACK ở tầng ứng dụng khi cần.
