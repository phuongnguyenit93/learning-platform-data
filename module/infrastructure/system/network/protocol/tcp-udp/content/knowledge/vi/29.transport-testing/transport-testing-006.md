# Kiểm thử gói UDP sát MTU và datagram vượt bộ đệm

UDP gửi mỗi lần gửi như một datagram độc lập. Datagram có thể bị phân mảnh ở tầng IP nếu packet lớn hơn MTU của một chặng, và có thể bị loại nếu receiver không có đủ chỗ trong hàng đợi socket. Một tình huống khác xảy ra khi ứng dụng cấp buffer nhận nhỏ hơn kích thước datagram: hệ điều hành có thể cắt phần dữ liệu vượt quá buffer, rồi loại phần còn lại. Ba hiện tượng này có biểu hiện khác nhau và cần được kiểm thử riêng.

**MTU (Maximum Transmission Unit)** giới hạn kích thước packet tầng mạng có thể đi qua một liên kết. **Path MTU (PMTU)** là MTU nhỏ nhất trên đường đi từ sender đến receiver. **Socket receive buffer** là bộ nhớ kernel dùng để xếp hàng datagram chờ ứng dụng đọc. **Application receive buffer** là vùng nhớ mà ứng dụng truyền vào lời gọi nhận dữ liệu. Không phân biệt bốn khái niệm này dễ dẫn đến chẩn đoán sai: tăng SO_RCVBUF không sửa được PMTU black hole, còn tăng MTU không làm ứng dụng đọc được datagram đã bị truncate.

Bài học này giải thích cách tính kích thước UDP an toàn theo MTU, tác động của IPv4/IPv6 fragmentation, cách phát hiện ICMP báo packet quá lớn, cách kiểm tra truncation và queue overflow, cùng các bài thử bằng ping, iperf3, tcpdump và Wireshark.

## 1. Phân biệt MTU, PMTU và buffer nhận

Các giới hạn nằm ở những tầng khác nhau:

| Khái niệm | Áp dụng ở đâu? | Giới hạn điều gì? |
|---|---|---|
| Interface MTU | Interface/link IP | Kích thước IP packet được gửi qua interface |
| Path MTU (PMTU) | Toàn bộ đường truyền | Kích thước IP packet lớn nhất có thể đi qua mọi chặng mà không cần xử lý phân mảnh |
| UDP datagram length | UDP/IP | Tổng kích thước UDP header và payload trong IP packet |
| Socket receive buffer | Kernel/socket | Lượng dữ liệu và metadata có thể chờ trong hàng đợi nhận |
| Application receive buffer | Lời gọi recv/recvfrom/recvmsg | Số byte ứng dụng có thể nhận trong một lần gọi |

MTU thường được cấu hình ở tầng IP, không phải kích thước payload UDP. UDP có header 8 byte; IP có header riêng. Vì vậy, payload ứng dụng phải nhỏ hơn MTU ít nhất bằng tổng kích thước các header liên quan.

Một packet có thể vừa với MTU của interface sender nhưng vượt PMTU ở một tunnel, VPN hoặc đường WAN phía sau. Sender chỉ nhìn MTU local có thể không biết chặng nhỏ hơn ở giữa nếu PMTUD không hoạt động.

## 2. Tính kích thước UDP payload theo MTU

Với Ethernet có IP MTU 1500 byte và không có IP options hoặc IPv6 extension headers:

| Trường hợp | IP header | UDP header | UDP payload tối đa trong một IP packet |
|---|---:|---:|---:|
| IPv4 cơ bản | 20 byte | 8 byte | 1472 byte |
| IPv6 cơ bản | 40 byte | 8 byte | 1452 byte |

Phép tính:

~~~text
IPv4 UDP payload = 1500 - 20 - 8 = 1472 bytes
IPv6 UDP payload = 1500 - 40 - 8 = 1452 bytes
~~~

Đây là giá trị minh họa khi IP MTU thực sự là 1500 trên toàn đường đi và không có header bổ sung. IP options, IPv6 extension headers, encapsulation và tunnel overhead làm giảm payload có thể gửi mà không phân mảnh.

Ví dụ với một đường có IP MTU 1492 byte:

~~~text
IPv4: 1492 - 20 - 8 = 1464 bytes
IPv6: 1492 - 40 - 8 = 1444 bytes
~~~

PPPoE thường có thể làm IP MTU thấp hơn 1500. VPN, GRE, VXLAN, WireGuard hoặc các tunnel khác thêm header encapsulation nên PMTU bên trong tunnel có thể thấp hơn MTU của interface vật lý.

Không lấy 1472 hoặc 1452 làm kích thước payload đúng cho mọi mạng. Hãy xác định PMTU của đường thực tế và trừ mọi header mà packet phải mang.

## 3. UDP datagram tối đa theo giao thức không phải kích thước nên dùng

Trường Length trong UDP dài 16 bit và bao gồm cả UDP header lẫn payload. Với IPv4 không có IP options, giới hạn IP packet 65.535 byte trừ IP header tối thiểu 20 byte và UDP header 8 byte, nên payload UDP tối đa lý thuyết là 65.507 byte.

Với IPv6 thông thường, Payload Length của IPv6 giới hạn phần payload IPv6 ở 65.535 byte. Nếu không có extension header, phần đó chứa UDP header 8 byte và UDP payload tối đa 65.527 byte. IPv6 jumbograms có cơ chế riêng nhưng hiếm gặp và không phải mục tiêu của ứng dụng UDP thông thường.

Các giới hạn lý thuyết này không có nghĩa nên gửi một datagram lớn như vậy. Datagram lớn có thể cần phân mảnh IP, làm tăng xác suất mất toàn bộ message, tiêu tốn tài nguyên reassembly và dễ gặp vấn đề khi đi qua firewall hoặc tunnel.

Với ứng dụng cần độ tin cậy và khả năng tương thích cao, thường nên giữ datagram nhỏ hơn PMTU để tránh phân mảnh IP. Nếu message nghiệp vụ lớn, chia thành các chunk ở tầng ứng dụng với message ID, sequence, length, integrity check và cơ chế timeout/reassembly được thiết kế rõ ràng.

## 4. Điều gì xảy ra khi UDP datagram vượt MTU?

Khi IP packet chứa UDP datagram lớn hơn MTU của chặng kế tiếp, cách xử lý phụ thuộc phiên bản IP và các cờ/chính sách phân mảnh:

- IPv4 có thể phân mảnh packet nếu không bật Don't Fragment và router/interface cho phép fragmentation.
- IPv4 packet có DF được bật sẽ bị drop tại chặng không thể chuyển packet; router có thể gửi ICMP Destination Unreachable, Fragmentation Needed.
- IPv6 router không phân mảnh packet thay cho sender. Router loại packet quá lớn và gửi ICMPv6 Packet Too Big để sender điều chỉnh.
- Sender có thể chủ động tạo IPv6 Fragment header, nhưng ứng dụng nên tránh phụ thuộc vào fragmentation trên đường truyền.

UDP không tự biết một datagram đã bị phân mảnh ở IP. Receiver chỉ có thể giao datagram lên socket sau khi IP stack thu thập và reassemble đầy đủ các fragment.

## 5. Vì sao fragmentation làm tăng nguy cơ mất cả datagram?

Giả sử một UDP datagram được chia thành bốn IP fragments. Chỉ cần một fragment bị mất hoặc bị lọc, receiver không thể tái lắp hoàn chỉnh datagram đó. Sau thời gian chờ reassembly, IP stack loại các fragment còn lại; ứng dụng không nhận được một datagram một phần.

~~~text
UDP datagram lớn
        |
        v
IP fragmentation
   |       |       |       |
  F1      F2      F3      F4
   |       |       X       |
   +-------+       |       +
                   |
            Một fragment mất
                   |
                   v
        Không reassemble được
                   |
                   v
          UDP không nhận datagram
~~~

Nếu xác suất mất độc lập của mỗi fragment là p và datagram có n fragments, xác suất toàn bộ fragments đến đủ xấp xỉ (1-p)^n. Khi p nhỏ, xác suất datagram bị mất do ít nhất một fragment mất xấp xỉ 1-(1-p)^n. Mô hình này chỉ minh họa; loss thực tế thường có tương quan và không độc lập.

Fragmentation còn có các chi phí:

- Nhiều packet IP hơn cho cùng một datagram.
- Tăng metadata và công việc reassembly.
- Reassembly queue tiêu thụ bộ nhớ ở receiver.
- Firewall/NAT có thể xử lý non-initial fragments khác packet bình thường.
- Một fragment bị mất làm hỏng toàn bộ datagram.
- Fragmentation có thể làm khó packet capture và chẩn đoán.

## 6. Path MTU Discovery cho IPv4 và IPv6

**Path MTU Discovery (PMTUD)** giúp sender tìm kích thước IP packet có thể đi qua đường truyền.

### IPv4

PMTUD truyền thống dùng bit DF để yêu cầu không phân mảnh packet trên đường. Nếu router gặp packet lớn hơn MTU của next hop, nó drop packet và gửi ICMP Destination Unreachable, code Fragmentation Needed (Type 3, Code 4) kèm thông tin MTU next-hop nếu có.

Sender giảm kích thước packet theo thông tin nhận được và thử lại. Nếu ICMP bị firewall lọc, sender có thể tiếp tục gửi packet quá lớn mà không nhận được chỉ dẫn, tạo ra PMTU black hole.

### IPv6

Router IPv6 không phân mảnh packet đang forward. Nếu packet vượt MTU của link kế tiếp, router drop packet và gửi ICMPv6 Packet Too Big (Type 2). Sender có thể giảm kích thước packet hoặc chủ động tạo fragment nếu giao thức cho phép.

ICMPv6 là một phần cần thiết cho hoạt động IPv6, không nên chặn tùy tiện toàn bộ ICMPv6. Các thông điệp như Packet Too Big hỗ trợ PMTUD; Neighbor Discovery cũng dựa trên ICMPv6.

## 7. PMTU black hole

PMTU black hole xảy ra khi packet lớn bị drop vì vượt MTU, nhưng thông điệp ICMP cần thiết để báo sender không đến được sender. Các packet nhỏ vẫn đi qua nên ứng dụng có thể kết nối hoặc trao đổi request ngắn thành công, trong khi response lớn hoặc datagram lớn bị treo/mất.

Dấu hiệu có thể gặp:

- Ping nhỏ thành công nhưng ping với payload lớn thất bại.
- UDP message nhỏ đến được receiver, message lớn biến mất.
- TCP handshake thành công nhưng truyền dữ liệu lớn bị đứng hoặc retransmit.
- Kết nối qua VPN/tunnel lỗi với payload lớn nhưng chạy được trên LAN.
- Thử nghiệm IPv4 thành công nhưng IPv6 gặp lỗi do khác biệt PMTUD hoặc policy ICMP.

Không kết luận ngay rằng UDP socket hoặc firewall ứng dụng bị lỗi. So sánh packet size, capture ICMP, route/tunnel và PMTU.

## 8. Datagram vượt application receive buffer

Một tình huống khác với MTU là receiver cấp vùng nhớ quá nhỏ cho lời gọi nhận dữ liệu.

Ví dụ sender gửi một UDP datagram 1200 byte, nhưng receiver gọi recvfrom() với buffer chỉ 512 byte. Trên nhiều API socket datagram, ứng dụng chỉ nhận phần dữ liệu vừa buffer; phần còn lại của datagram bị loại. Ứng dụng không thể gọi recvfrom() lần sau để lấy phần còn lại như đọc một TCP stream.

Điểm cần nhớ:

- UDP giữ ranh giới datagram.
- Một lần nhận tương ứng tối đa một datagram.
- Buffer ứng dụng nhỏ có thể làm datagram bị truncate.
- Phần bị cắt không trở thành một datagram tiếp theo.
- Cách báo truncation khác nhau theo API và hệ điều hành; phải kiểm tra cờ/trạng thái lỗi được cung cấp.

Trên Linux/POSIX, recvmsg() cho phép kiểm tra msg_flags, trong đó MSG_TRUNC có thể báo dữ liệu datagram bị cắt. Linux còn hỗ trợ truyền MSG_TRUNC làm input flag để lấy độ dài datagram thực tế trong một số trường hợp; hành vi này không portable tuyệt đối. Trên Windows, WSARecvFrom/recvfrom có thể báo WSAEMSGSIZE khi message lớn hơn buffer.

## 9. Truncation khác với socket receive queue overflow

Hai lỗi này thường bị nhầm lẫn:

| Hiện tượng | Nguyên nhân | Hậu quả |
|---|---|---|
| Application buffer quá nhỏ | Buffer truyền cho recvfrom/recvmsg nhỏ hơn datagram | Một datagram được nhận nhưng payload bị truncate; phần dư bị bỏ |
| Socket receive queue đầy | Ứng dụng đọc chậm hoặc datagram đến quá nhanh; SO_RCVBUF/queue không đủ | Kernel drop toàn bộ datagram mới hoặc datagram không được xếp hàng |
| IP reassembly thất bại | Thiếu fragment, timeout hoặc giới hạn reassembly | Không có datagram hoàn chỉnh để giao cho UDP |
| Packet vượt PMTU | Packet bị drop hoặc phân mảnh trên đường đi | Receiver có thể không nhận datagram |

Tăng SO_RCVBUF có thể giúp hấp thụ burst khi queue đầy. Nó không làm buffer của recvfrom lớn hơn và không ngăn IP fragmentation. Tăng kích thước buffer ứng dụng có thể ngăn truncation nhưng không sửa packet đã bị drop trên đường truyền.

## 10. Dùng recvmsg() để phát hiện datagram bị truncate

Ví dụ C trên hệ thống POSIX dùng recvmsg() và kiểm tra MSG_TRUNC:

~~~c
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/uio.h>

int receive_one_datagram(int fd) {
    char payload[2048];
    struct iovec iov;
    struct msghdr msg;

    memset(&msg, 0, sizeof(msg));
    iov.iov_base = payload;
    iov.iov_len = sizeof(payload);
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram was truncated\n");
        return 1; /* discard this datagram */
    }

    printf("received %zd bytes\n", n);
    /* Validate the complete message before processing it. */
    return 0;
}
~~~

Trong code thật, cần xử lý địa chỉ peer, ancillary data, lỗi EINTR/EAGAIN, giới hạn kích thước và kiểm tra protocol framing. Không xử lý payload bị truncate như một message hoàn chỉnh.

Với API không cung cấp MSG_TRUNC theo cùng cách, dùng cơ chế báo lỗi tương ứng của nền tảng. Trên Windows, kiểm tra WSAEMSGSIZE và xử lý datagram đó như một message không đầy đủ.

Một UDP datagram có payload dài 0 byte là hợp lệ. recvfrom()/recvmsg() trả về 0 không có nghĩa peer đã đóng kết nối như EOF trên TCP; nó có thể là datagram rỗng.

## 11. Chọn kích thước buffer nhận hợp lý

Application receive buffer nên đủ lớn cho datagram tối đa mà protocol của ứng dụng cho phép. Nếu datagram có thể thay đổi kích thước, ứng dụng cần:

1. Định nghĩa maximum datagram size rõ ràng.
2. Cấp buffer ít nhất bằng giới hạn đó, có tính đến header ứng dụng.
3. Kiểm tra truncation ở mọi lần nhận.
4. Từ chối message vượt giới hạn thay vì parse một phần.
5. Ghi metric số lần truncation và kích thước quan sát được nếu API cung cấp.

Đừng cấp một buffer cực lớn cho mọi socket nếu không cần. Nhiều socket cùng tồn tại có thể làm bộ nhớ tăng đáng kể. Chọn giới hạn dựa trên protocol, PMTU và tải thực tế.

Với datagram có kích thước tối đa cố định, có thể cấp một buffer vừa đủ lớn cộng phần header. Với protocol cho phép message lớn hơn PMTU, nên chia message thành nhiều datagram nhỏ ở tầng ứng dụng và có logic reassembly riêng.

## 12. SO_RCVBUF và queue overflow

SO_RCVBUF điều chỉnh giới hạn receive buffer của socket theo quy tắc hệ điều hành. Nếu ứng dụng không đọc đủ nhanh, queue có thể đầy và datagram mới bị drop.

Trên Linux, có thể đọc giới hạn buffer và quan sát socket:

~~~bash
ss -u -a -m
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.udp_mem
~~~

Ứng dụng có thể dùng setsockopt(SOL_SOCKET, SO_RCVBUF, ...) để yêu cầu buffer lớn hơn, sau đó dùng getsockopt() để đọc giá trị kernel thực sự áp dụng. Linux thường áp dụng quy tắc accounting riêng, bao gồm việc nhân đôi giá trị được yêu cầu; không nên giả định giá trị trả về là payload byte có thể xếp hàng chính xác.

Tăng receive queue chỉ hấp thụ burst lâu hơn. Nếu tốc độ datagram trung bình lớn hơn tốc độ ứng dụng xử lý, queue vẫn sẽ đầy. Cần đo packet rate, thời gian xử lý, queue drops và CPU thay vì chỉ tăng buffer.

## 13. Ví dụ đặt socket receive buffer

~~~c
int requested = 512 * 1024;
if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &requested, sizeof(requested)) == -1) {
    perror("setsockopt SO_RCVBUF");
}

int actual = 0;
socklen_t actual_len = sizeof(actual);
if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
               &actual, &actual_len) == -1) {
    perror("getsockopt SO_RCVBUF");
} else {
    printf("kernel receive buffer: %d bytes\n", actual);
}
~~~

Ví dụ chỉ minh họa cách yêu cầu và đọc lại giá trị. Giới hạn hệ thống có thể clamp yêu cầu. Tùy nền tảng, thời điểm gọi setsockopt và cách accounting, giá trị thực tế có thể khác. Luôn kiểm tra lỗi và đọc lại cấu hình.

## 14. Chia message lớn thành datagram nhỏ

Nếu message ứng dụng lớn hơn payload an toàn theo PMTU, hãy chia message thành nhiều datagram nhỏ thay vì phụ thuộc vào IP fragmentation.

Một framing tầng ứng dụng có thể gồm:

~~~text
protocol_version
message_id
chunk_index
chunk_count
total_length
payload_length
payload
integrity_tag
~~~

Receiver cần kiểm tra:

- message_id có hợp lệ và chưa hết hạn không?
- chunk_index nằm trong khoảng 0 đến chunk_count - 1 không?
- chunk_count và total_length có nằm trong giới hạn không?
- Các chunk có cùng message_id có cùng metadata không?
- Chunk trùng được xử lý idempotent thế nào?
- Message có đủ chunk trước deadline không?
- Tổng bộ nhớ reassembly theo sender và toàn hệ thống có bị giới hạn không?
- Message có được xác thực/toàn vẹn trước khi xử lý không?

Đặt timeout cho message reassembly và giới hạn số message đang chờ. Nếu không, sender có thể gửi nhiều message không hoàn chỉnh để giữ bộ nhớ receiver. Khi thiếu chunk, ứng dụng có thể bỏ message hoặc yêu cầu gửi lại theo protocol.

## 15. PMTU Discovery và cách kiểm tra bằng ping

Trên Linux, ping IPv4 có thể đặt bit Don't Fragment để thử kích thước packet:

~~~bash
ping -M do -s 1472 -c 3 192.0.2.2
~~~

Với IPv4 header 20 byte và ICMP header 8 byte, payload ping 1472 byte tạo IP packet 1500 byte. Nếu đường đi có PMTU thấp hơn, packet có thể thất bại và hệ thống có thể nhận ICMP Fragmentation Needed.

Để thử nhỏ dần, giảm payload theo từng bước cho đến khi packet đi được. Cần phân biệt kích thước payload ping với UDP payload: ICMP header và UDP header có độ dài khác nhau.

Với IPv6, ví dụ:

~~~bash
ping -6 -s 1452 -c 3 2001:db8::2
~~~

Với IPv6 MTU 1500, 40 byte IPv6 header và 8 byte ICMPv6 header để lại 1452 byte echo payload. Cú pháp và cách áp dụng PMTU control phụ thuộc phiên bản ping/iputils; đọc man page của hệ thống.

Ping chỉ là phép thử ICMP. Một số mạng lọc ICMP hoặc áp dụng policy khác nhau cho ICMP và UDP. Dùng kết quả ping làm manh mối, sau đó xác nhận bằng datagram UDP có kích thước tương ứng và packet capture.

## 16. Kiểm thử UDP bằng iperf3

Chạy server:

~~~bash
iperf3 -s
~~~

Chạy client UDP với bitrate và datagram size cụ thể:

~~~bash
iperf3 -c 192.0.2.2 -u -b 5M -l 1200 -t 20
~~~

Trong ví dụ, 1200 byte là độ dài buffer/datagram mà phiên bản iperf3 dùng cho phép thử UDP. Tên tùy chọn và cách diễn giải có thể khác theo phiên bản; xác nhận bằng iperf3 --help.

Lặp lại với các kích thước tăng dần nhưng nằm trong giới hạn an toàn của lab. Quan sát:

- Datagram loss và jitter ở phía receiver.
- Throughput gửi/nhận.
- Kích thước packet trong capture.
- ICMP Packet Too Big hoặc Fragmentation Needed nếu có.
- Counter drop ở qdisc, interface và socket.

Không chỉ tăng datagram size đến mức tối đa giao thức. Mục tiêu là xác định kích thước nào đi qua PMTU thực tế và khi nào ứng dụng bắt đầu thấy mất hoặc truncate.

## 17. Bắt packet để tìm fragmentation và ICMP báo MTU

Bắt UDP, fragment và ICMP:

~~~bash
sudo tcpdump -ni any -nn -vv 'udp or icmp or icmp6'
~~~

Một số filter Wireshark hữu ích:

~~~text
ip.flags.mf == 1 || ip.frag_offset > 0
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp
~~~

- IPv4 fragment đầu tiên thường có UDP header; các fragment sau không có UDP header ở đầu fragment.
- IPv4 MF (More Fragments) và fragment offset giúp nhận diện các mảnh.
- ICMP Type 3 Code 4 là Fragmentation Needed.
- ICMPv6 Type 2 là Packet Too Big.
- IPv6 fragmentation do sender tạo có Fragment extension header.

Nếu capture chỉ lọc UDP, các IPv4 fragments không phải fragment đầu tiên có thể không khớp filter UDP vì chúng không bắt đầu bằng UDP header. Khi nghi ngờ fragmentation, bắt cả IP fragments và ICMP, hoặc capture không lọc quá chặt.

## 18. Phân biệt network drop với application truncation

Một quy trình phân biệt:

1. Capture tại sender xác nhận datagram có được gửi với kích thước mong đợi không.
2. Capture tại receiver xem có packet/fragment đến interface không.
3. Kiểm tra IP reassembly và ICMP Packet Too Big/Fragmentation Needed.
4. Kiểm tra số byte mà recvmsg/recvfrom trả về và cờ truncation.
5. Kiểm tra socket receive queue drops và SO_RCVBUF.
6. So sánh message ID/sequence ở sender và receiver.

| Sender capture | Receiver capture | Ứng dụng nhận | Khả năng cần kiểm tra |
|---|---|---|---|
| Có datagram | Không có packet tương ứng | Không nhận | Mất trên đường đi, PMTU, firewall hoặc route |
| Có fragments | Thiếu một/một số fragments | Không có datagram UDP hoàn chỉnh | Fragment loss, reassembly timeout hoặc fragment filtering |
| Có datagram đầy đủ | Có datagram đầy đủ | Payload ngắn hơn, MSG_TRUNC/WSAEMSGSIZE | Application receive buffer quá nhỏ |
| Có nhiều datagram đến | Có packet đến nhưng queue drops tăng | Thiếu cả datagram | Socket receive queue overflow hoặc ứng dụng đọc chậm |
| Có datagram đầy đủ | Có datagram đầy đủ | Payload đủ nhưng parse lỗi | Framing, byte order, version hoặc validation ứng dụng |

Capture ở interface không chứng minh datagram đã được giao đến socket. Packet có thể bị drop sau capture bởi firewall local, IP reassembly, socket queue hoặc kiểm tra protocol.

## 19. UDP GRO/GSO và packet capture

Một số kernel/NIC hỗ trợ offload để giảm chi phí xử lý packet:

- **UDP GSO/UDP_SEGMENT:** ứng dụng/kernel có thể gửi một buffer lớn hơn một packet wire thông thường; kernel/NIC chia thành các UDP datagrams theo segment size đã cấu hình.
- **UDP GRO:** receiver có thể gom nhiều datagram cùng flow vào một buffer lớn hơn để giảm chi phí xử lý; ancillary data có thể cung cấp kích thước segment.

Vì vậy, kích thước buffer mà ứng dụng quan sát hoặc packet hiển thị ở một điểm capture trên host có thể không giống từng frame đã đi trên dây. Không mặc định một buffer lớn trong ứng dụng có nghĩa một UDP datagram wire lớn vượt MTU.

Khi phân tích, kiểm tra socket options, cmsg/ancillary data, driver/NIC offload và vị trí capture. Có thể thử tắt offload trong lab để so sánh, nhưng không thay đổi cấu hình NIC production nếu chưa đánh giá ảnh hưởng.

## 20. Thiết kế bài test có thể lặp lại

Một ma trận kiểm thử nên tách các giới hạn:

| Test | Thay đổi | Quan sát chính |
|---|---|---|
| Baseline | Datagram nhỏ, buffer đủ | Throughput/loss bình thường |
| Sát PMTU IPv4 | Payload gần MTU trừ IPv4 + UDP header | Có đi qua mà không fragment không? |
| Sát PMTU IPv6 | Payload gần MTU trừ IPv6 + UDP header | Có Packet Too Big hoặc drop không? |
| Vượt PMTU | Tăng payload vượt ngưỡng | Fragmentation hoặc ICMP phản hồi ra sao? |
| Buffer ứng dụng nhỏ | Giảm iovec/recv buffer | MSG_TRUNC hoặc WSAEMSGSIZE có xuất hiện không? |
| Queue nhỏ/tốc độ cao | Giảm SO_RCVBUF hoặc tăng bitrate | Socket drops có tăng không? |
| Ứng dụng đọc chậm | Thêm xử lý trước lần recv kế tiếp | Queue occupancy và drops thay đổi thế nào? |
| Tunnel/VPN | Thêm encapsulation hoặc dùng route qua tunnel | PMTU có giảm và datagram lớn có thất bại không? |

Với mỗi lần chạy, ghi:

- IPv4/IPv6, interface và route.
- Interface MTU và PMTU quan sát được.
- UDP payload size, application buffer size và SO_RCVBUF.
- Bitrate, packet rate và thời gian test.
- Số datagram gửi/nhận, sequence gap và duplicate.
- Fragment count, ICMP PTB/Fragmentation Needed.
- Truncation count và socket queue drops.
- Kernel, iproute2, iperf3 và driver/offload nếu có liên quan.

Giữ một biến thay đổi mỗi lần giúp phân biệt MTU, truncation và queue overflow. Sau đó mới kết hợp nhiều điều kiện để kiểm thử tải thực tế.

## 21. Ví dụ: một datagram 2000 byte trên Ethernet MTU 1500

Giả sử sender gửi một UDP payload 2000 byte qua IPv4 với header IP 20 byte và UDP 8 byte:

~~~text
IP packet length = 20 + 8 + 2000 = 2028 bytes
Ethernet IP MTU  = 1500 bytes
~~~

Packet vượt MTU 528 byte. Nếu IPv4 cho phép fragmentation, sender hoặc router có thể chia IP packet thành nhiều fragments. Receiver cần nhận đủ tất cả fragments mới reassemble thành một UDP datagram 2000 byte.

Nếu DF được bật hoặc fragment bị lọc, datagram có thể không đến ứng dụng. Nếu packet đến đầy đủ nhưng ứng dụng chỉ cấp buffer 1024 byte, lời gọi nhận có thể báo truncation và phần payload còn lại bị bỏ. Nếu application buffer đủ 2048 byte nhưng socket queue đầy trước khi ứng dụng đọc, kernel có thể drop toàn bộ datagram.

Ba kết quả này đều có thể khiến ứng dụng “thiếu dữ liệu”, nhưng cách sửa hoàn toàn khác nhau:

- Vượt PMTU: giảm datagram size, sửa PMTUD/ICMP hoặc thiết kế chunking.
- Application truncation: tăng buffer nhận cho mỗi datagram và kiểm tra cờ truncation.
- Socket queue overflow: tăng khả năng đọc, điều chỉnh SO_RCVBUF có đo lường, giảm burst hoặc rate-limit sender.

## 22. Các giới hạn và lưu ý khi kiểm thử

- MTU 1500 không phải giá trị chung cho mọi interface, tunnel hoặc đường WAN.
- VLAN tag làm tăng kích thước frame Ethernet; không tự động có nghĩa IP MTU giảm, tùy thiết kế link và thiết bị.
- Fragmentation có thể bị firewall/NAT lọc hoặc xử lý không nhất quán.
- ICMP Packet Too Big/Fragmentation Needed có thể bị lọc, gây PMTU black hole.
- Ping ICMP không thay thế test UDP thực tế.
- Một packet capture trên host có thể chịu ảnh hưởng của GRO/GSO và offload.
- Buffer ứng dụng, socket queue và IP reassembly queue là các vùng giới hạn khác nhau.
- UDP datagram bị truncate không thể đọc phần còn lại bằng một lần recv tiếp theo.
- Tăng SO_RCVBUF không khắc phục datagram lớn hơn PMTU hoặc application buffer quá nhỏ.
- Tăng application buffer không khắc phục queue overflow hay packet mất trên mạng.
- Datagram rỗng là hợp lệ; recv trả về 0 trên UDP không tương đương EOF của TCP.

## 23. Những hiểu lầm thường gặp

- **MTU 1500 nghĩa UDP payload tối đa 1500 byte:** không đúng. Cần trừ IP header và UDP header.
- **Payload 1472 luôn an toàn:** chỉ đúng với IPv4 cơ bản trên đường PMTU 1500, không có header bổ sung.
- **Datagram nhỏ hơn MTU local chắc chắn không fragment:** không đúng nếu PMTU trên đường thấp hơn do tunnel hoặc chặng khác.
- **IPv6 router tự fragment packet lớn:** không đúng. Router IPv6 gửi Packet Too Big; sender chịu trách nhiệm điều chỉnh hoặc fragment.
- **Một fragment mất chỉ làm mất một phần payload:** không đúng. IP không giao một UDP datagram thiếu fragment lên socket.
- **SO_RCVBUF lớn ngăn truncation:** không đúng. Truncation do application receive buffer nhỏ; SO_RCVBUF điều khiển queue kernel.
- **recvfrom có thể đọc phần còn lại của UDP datagram ở lần gọi sau:** không đúng. Phần dư bị loại sau lần nhận bị truncate.
- **Queue overflow giống MSG_TRUNC:** không đúng. Queue overflow làm kernel drop datagram; MSG_TRUNC cho biết datagram đã bị cắt khi copy vào application buffer.
- **Ping thành công chứng minh UDP payload lớn sẽ đi qua:** không đúng. ICMP và UDP có thể chịu policy khác nhau.
- **Một buffer lớn trong capture luôn là một UDP datagram lớn trên dây:** không đúng khi GRO/GSO đang hoạt động.
- **recv() trả 0 nghĩa UDP peer đã đóng:** không đúng. UDP có thể mang datagram rỗng.

## 24. Ghi nhớ

- MTU giới hạn IP packet trên một interface; PMTU là giới hạn nhỏ nhất trên toàn đường đi.
- Với IP MTU 1500 và header cơ bản, UDP payload không phân mảnh tối đa là 1472 byte cho IPv4 và 1452 byte cho IPv6.
- Tính toán phải trừ IP options, IPv6 extension headers và tunnel overhead nếu có.
- Giới hạn UDP protocol rất lớn không đồng nghĩa datagram lớn phù hợp với mạng thực.
- IPv4 có thể fragment tùy DF; IPv6 router không fragment và dùng ICMPv6 Packet Too Big.
- Thiếu một IP fragment làm toàn UDP datagram không thể reassemble.
- PMTU black hole có thể khiến packet nhỏ hoạt động nhưng packet lớn bị drop khi ICMP cần thiết bị lọc.
- Application buffer quá nhỏ gây truncation; phần dư của datagram bị loại.
- SO_RCVBUF quá nhỏ hoặc ứng dụng đọc chậm có thể làm socket receive queue overflow và drop toàn datagram.
- Dùng recvmsg()/MSG_TRUNC hoặc lỗi nền tảng như WSAEMSGSIZE để phát hiện truncation.
- Dùng ping với kích thước có kiểm soát, iperf3 UDP, tcpdump và Wireshark để đối chiếu PMTU, fragment và packet loss.
- GRO/GSO có thể làm buffer/capture không phản ánh trực tiếp từng datagram wire.
- Chia message lớn thành chunk tầng ứng dụng có giới hạn, sequence, timeout, integrity và reassembly budget.
- Không xử lý datagram bị truncate như message hoàn chỉnh; không coi UDP receive trả 0 là EOF.

Khi UDP message bị thiếu hoặc không đến, hãy xác định trước packet có vượt PMTU hay không, sau đó kiểm tra IP fragmentation và ICMP. Nếu datagram đã tới host, kiểm tra application buffer và MSG_TRUNC; nếu không có truncation nhưng vẫn mất message, đo socket queue drops và tốc độ đọc. Tách các lớp này giúp chọn đúng cách khắc phục thay vì chỉ tăng một loại buffer hoặc giảm kích thước packet một cách phỏng đoán.
