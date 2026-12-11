# Conntrack theo dõi TCP và UDP khác nhau

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập, cùng những đánh đổi về thứ tự, độ tin cậy và độ trễ. Khi gói tin đi qua firewall có trạng thái hoặc thiết bị NAT, thiết bị trung gian thường cần ghi nhớ các luồng đã quan sát để quyết định gói nào thuộc một phiên đang tồn tại, gói nào mở luồng mới và gói nào là phản hồi hợp lệ.

Trên Linux, **connection tracking (conntrack)** là cơ chế theo dõi luồng mạng thường được Netfilter, nftables, iptables và NAT sử dụng. Tên gọi “connection” dễ gây nhầm rằng mọi giao thức đều có kết nối thực sự. TCP có handshake và trạng thái đóng kết nối ở tầng vận chuyển; UDP không có những trạng thái đó. Conntrack vẫn có thể tạo một mục theo dõi cho UDP bằng cách ghi nhớ các datagram đã đi qua và xem có lưu lượng phản hồi hay không. Bài học này giải thích cách conntrack nhận diện luồng, sự khác nhau giữa theo dõi TCP và UDP, timeout, NAT và cách chẩn đoán bảng conntrack.

## 1. Conntrack dùng để làm gì?

Conntrack ghi nhớ thông tin về các luồng gói tin mà kernel quan sát được. Một mục conntrack thường dựa trên địa chỉ IP nguồn/đích, cổng nguồn/đích và giao thức tầng vận chuyển. Có thể hình dung đây là bộ năm thành phần (5-tuple):

```text
source IP
destination IP
source port
destination port
transport protocol (TCP hoặc UDP)
```

Trong môi trường phức tạp, network namespace và conntrack zone cũng có thể tách biệt không gian theo dõi. Vì vậy, cùng một 5-tuple trong hai zone khác nhau không nhất thiết dùng chung một mục conntrack.

Conntrack giúp firewall hiểu quan hệ giữa gói đầu tiên và các gói tiếp theo, đồng thời cung cấp thông tin cho NAT. Ví dụ, khi máy trong LAN gửi UDP ra Internet qua NAT, thiết bị cần ghi nhớ phép ánh xạ địa chỉ/cổng để datagram phản hồi có thể được chuyển về đúng máy nội bộ.

Conntrack không phải ứng dụng và không bảo đảm dữ liệu đã được ứng dụng nhận hoặc xử lý. Nó chỉ theo dõi lưu lượng ở tầng mạng/vận chuyển theo những gì kernel quan sát được. Một mục conntrack tồn tại không chứng minh dịch vụ ở đầu kia đang hoạt động.

## 2. Original direction và reply direction

Một mục conntrack lưu hai hướng của luồng:

- **Original direction:** hướng của gói đầu tiên tạo mục theo dõi.
- **Reply direction:** hướng ngược lại được kỳ vọng là phản hồi của luồng đó.

Ví dụ, máy khách `192.168.1.20:53000` gửi UDP đến máy chủ `203.0.113.20:9000`:

```text
Original direction:
192.168.1.20:53000  --->  203.0.113.20:9000

Reply direction:
203.0.113.20:9000   --->  192.168.1.20:53000
```

Với TCP, hai hướng này thường tương ứng với dữ liệu từ client đến server và từ server về client trong cùng một kết nối. Với UDP, chúng chỉ là hai chiều của một luồng được conntrack nhận diện; UDP không có kết nối vận chuyển được thiết lập bằng handshake.

Nếu NAT thay đổi địa chỉ hoặc cổng, conntrack giữ thông tin về tuple ban đầu và tuple phản hồi sau ánh xạ để áp dụng phép biến đổi nhất quán cho các gói tiếp theo. Đây là lý do NAT thường phụ thuộc vào conntrack để quản lý trạng thái.

## 3. Các trạng thái conntrack ở firewall

Trong quy tắc firewall, Linux thường cung cấp các trạng thái conntrack tổng quát sau:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| `NEW` | Gói thuộc luồng mới hoặc luồng chưa được xác nhận đã có lưu lượng phản hồi theo cách phân loại của conntrack. |
| `ESTABLISHED` | Conntrack đã quan sát được lưu lượng theo chiều phản hồi của luồng; các gói tiếp theo được nhận diện là thuộc luồng đã có hoạt động hai chiều. |
| `RELATED` | Gói thuộc một luồng có liên hệ với luồng đã theo dõi, ví dụ một số thông báo ICMP lỗi liên quan hoặc luồng phụ được helper tạo kỳ vọng. |
| `INVALID` | Gói không khớp được với trạng thái theo dõi hợp lệ, chẳng hạn không phù hợp với trạng thái giao thức hoặc cấu trúc gói. |
| `UNTRACKED` | Gói được cấu hình đi qua mà không tạo trạng thái conntrack, ví dụ dùng cơ chế NOTRACK trong trường hợp phù hợp. |

Các trạng thái trên là nhãn phân loại mà firewall dùng trong rule. Chúng không phải toàn bộ state machine nội bộ của TCP. Đặc biệt, `ESTABLISHED` trong rule conntrack không đồng nghĩa ứng dụng đã hoàn tất đăng nhập, xác thực hay xử lý một yêu cầu.

Một rule thường gặp trong firewall stateful là cho phép lưu lượng `ESTABLISHED,RELATED`, sau đó cho phép những luồng `NEW` được chính sách dịch vụ chấp nhận. Với UDP, phản hồi thường được nhận diện nhờ tuple đảo chiều đã có trong conntrack, dù UDP không có SYN/ACK.

## 4. TCP: conntrack quan sát handshake và quá trình đóng

TCP có trạng thái vận chuyển thực sự. Conntrack theo dõi cờ TCP và tiến trình của kết nối để phân loại gói, cập nhật timeout và nhận biết các giai đoạn thiết lập, truyền dữ liệu và đóng kết nối.

### 4.1. Bắt đầu một luồng TCP

Khi client gửi SYN đầu tiên đến server, conntrack tạo mục theo dõi cho luồng mới. Gói SYN đầu thường được phân loại là `NEW` trong firewall. Sau đó, các gói SYN-ACK và ACK tiếp theo làm trạng thái theo dõi TCP tiến triển.

```text
Client                                      Server
  |                                            |
  |---------- SYN ---------------------------->|
  |             conntrack tạo mục NEW          |
  |<--------- SYN, ACK ------------------------|
  |             đã thấy chiều phản hồi         |
  |---------- ACK ---------------------------->|
  |             TCP tiến đến trạng thái mở     |
  |                                            |
  |<========== dữ liệu hai chiều =============>|
```

Conntrack có state machine TCP nội bộ để theo dõi các giai đoạn như SYN gửi đi, SYN nhận lại, kết nối đã thiết lập và các trạng thái đóng. Tên trạng thái hiển thị trong công cụ có thể gồm `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `FIN_WAIT`, `CLOSE_WAIT`, `LAST_ACK`, `TIME_WAIT` hoặc `CLOSE`, tùy phiên bản kernel và cách công cụ trình bày.

Các tên này cần được phân biệt với nhãn firewall `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`. Ví dụ, `ct state established` trong nftables là phân loại của conntrack cho rule; nó không phải cách diễn đạt đầy đủ mọi trạng thái TCP như `FIN_WAIT` hay `TIME_WAIT`.

### 4.2. Theo dõi gói dữ liệu và ACK

Sau khi kết nối TCP hoạt động, conntrack tiếp tục kiểm tra gói theo hướng và trạng thái giao thức. TCP có sequence number, acknowledgment number, cờ điều khiển và quy tắc chuyển trạng thái. Thông tin này giúp conntrack nhận biết gói thuộc kết nối đang theo dõi và xử lý các tình huống như retransmission hoặc đóng một chiều.

Conntrack không thay thế TCP stack ở endpoint. Việc truyền lại byte, sắp xếp dữ liệu và giao luồng byte cho ứng dụng vẫn do TCP stack ở hai đầu thực hiện. Conntrack là cơ chế theo dõi ở thiết bị trung gian hoặc trong kernel để phục vụ firewall/NAT.

### 4.3. Theo dõi đóng TCP

TCP đóng kết nối bằng FIN/ACK theo từng chiều hoặc có thể kết thúc bất thường bằng RST. Conntrack giữ mục theo dõi trong khoảng thời gian phù hợp để xử lý các gói cuối, gói đến trễ và trạng thái đóng. Mục không nhất thiết biến mất ngay khi ứng dụng gọi `close()` hoặc khi một FIN xuất hiện.

Timeout cho từng trạng thái TCP có thể cấu hình và khác nhau giữa kernel, bản phân phối và môi trường. Một kết nối ở trạng thái đã thiết lập thường có timeout khác với kết nối đang đóng hoặc kết nối chưa hoàn tất handshake. Không nên giả định một giá trị timeout TCP cố định cho mọi máy Linux.

## 5. UDP: theo dõi luồng mà không có handshake

UDP không có SYN, SYN-ACK, FIN hay state machine kết nối tương tự TCP. Tuy nhiên, khi datagram UDP đầu tiên đi qua một hook có bật conntrack, kernel có thể tạo một mục theo dõi dựa trên tuple IP/port/giao thức.

Giả sử client gửi một datagram:

```text
192.168.1.20:53000  --->  203.0.113.20:9000
```

Conntrack ghi nhận hướng ban đầu và tuple phản hồi dự kiến. Nếu chưa thấy datagram đi ngược lại, mục thường được đánh dấu `UNREPLIED` trong output conntrack. Đây là trạng thái cho biết chưa quan sát được phản hồi; nó không chứng minh datagram yêu cầu đã mất hay server không hoạt động.

Khi server gửi datagram phản hồi:

```text
203.0.113.20:9000  --->  192.168.1.20:53000
```

Conntrack nhận diện tuple đảo chiều là reply direction. Từ đó, các gói tiếp theo có thể được phân loại `ESTABLISHED` trong rule firewall. Mục UDP cũng có thể mang cờ `ASSURED` trong output conntrack sau khi đã thấy phản hồi, tùy trạng thái và phiên bản triển khai.

Điều quan trọng: UDP `ESTABLISHED` trong firewall chỉ nói conntrack đã thấy lưu lượng theo chiều phản hồi. Nó không có nghĩa UDP đã thực hiện handshake, có kết nối tin cậy hoặc có ACK cho từng datagram. Mỗi datagram vẫn có thể bị mất, trùng hoặc đến sai thứ tự.

## 6. `UNREPLIED` và `ASSURED` trong mục UDP

Output của công cụ `conntrack` có thể hiển thị các trạng thái/cờ như `UNREPLIED` hoặc `ASSURED`:

| Cờ hiển thị | Cách hiểu thực tế |
|---|---|
| `UNREPLIED` | Conntrack đã thấy gói theo hướng ban đầu nhưng chưa quan sát được gói khớp chiều phản hồi. |
| `ASSURED` | Luồng đã có trao đổi hai chiều và được đánh dấu đủ điều kiện để giữ trạng thái theo chính sách conntrack; đây không phải cam kết giao hàng của UDP. |

Ví dụ minh họa output có thể có dạng:

```text
udp  17  25 src=192.168.1.20 dst=203.0.113.20 sport=53000 dport=9000 [UNREPLIED] \
     src=203.0.113.20 dst=192.168.1.20 sport=9000 dport=53000
```

Output thực tế thay đổi theo phiên bản công cụ, kernel, NAT và tùy chọn hiển thị. Các số như timeout còn lại không phải giá trị cố định; chúng phản ánh trạng thái hiện tại của entry và cấu hình trên máy.

Một luồng UDP chỉ gửi một chiều có thể ở trạng thái chưa thấy phản hồi cho đến khi hết timeout. Nếu ứng dụng là telemetry một chiều, đây có thể là hành vi bình thường. Không nên coi mọi mục `UNREPLIED` là lỗi.

## 7. Timeout: TCP và UDP được giữ trong bảng bao lâu?

Conntrack cần timeout để giải phóng mục theo dõi khi luồng không còn hoạt động. Nếu giữ mọi entry vô thời hạn, bảng conntrack sẽ tăng không giới hạn. Nhưng timeout quá ngắn có thể xóa trạng thái khi ứng dụng vẫn đang trao đổi dữ liệu.

### TCP timeout

TCP có nhiều trạng thái nên timeout thường được cấu hình riêng cho các giai đoạn khác nhau, chẳng hạn kết nối đã thiết lập, handshake chưa hoàn tất hoặc đang đóng. Một kết nối nhàn rỗi nhưng vẫn hợp lệ có thể hết hạn nếu không có traffic hoặc keepalive trong thời gian cấu hình.

### UDP timeout

UDP không có FIN để báo kết thúc luồng. Conntrack thường giữ entry theo thời gian không hoạt động kể từ datagram gần nhất. Một timeout có thể áp dụng cho luồng chưa thấy phản hồi; một timeout khác có thể áp dụng cho luồng đã có trao đổi hai chiều hoặc được đánh dấu assured.

Vì vậy, UDP NAT mapping có thể hết hạn khi không có datagram trong một khoảng thời gian. Ứng dụng gửi định kỳ hoặc cơ chế keepalive có thể duy trì mapping, nhưng cần cân nhắc chi phí lưu lượng, pin năng lượng và chính sách của NAT/firewall. Keepalive không bảo đảm endpoint từ xa vẫn sẵn sàng xử lý yêu cầu.

### Không hard-code giá trị timeout từ ví dụ

Trên Linux, một số tham số thường gặp gồm:

```text
net.netfilter.nf_conntrack_tcp_timeout_established
net.netfilter.nf_conntrack_udp_timeout
net.netfilter.nf_conntrack_udp_timeout_stream
```

Giá trị mặc định có thể thay đổi theo kernel, bản phân phối, cấu hình quản trị hoặc hệ thống appliance. Hãy đọc giá trị trên máy đang chẩn đoán thay vì dựa vào con số trong một tài liệu hoặc máy khác.

## 8. Conntrack kết hợp với NAT như thế nào?

NAT thay đổi địa chỉ IP, cổng hoặc cả hai. Conntrack ghi nhớ ánh xạ để những gói tiếp theo thuộc cùng luồng được biến đổi nhất quán theo cả hai chiều.

Ví dụ, máy nội bộ gửi UDP ra ngoài:

```text
Trước NAT (LAN):
192.168.1.20:53000  --->  203.0.113.20:9000

Sau source NAT (WAN):
198.51.100.25:62001  --->  203.0.113.20:9000

Phản hồi từ Internet:
203.0.113.20:9000  --->  198.51.100.25:62001

Sau khi reverse NAT:
203.0.113.20:9000  --->  192.168.1.20:53000
```

Conntrack lưu thông tin original và reply tuple để nhận diện phản hồi đến địa chỉ/cổng đã được NAT ánh xạ và chuyển nó về endpoint nội bộ. Cơ chế này áp dụng cho cả TCP và UDP, nhưng vòng đời mapping chịu ảnh hưởng bởi trạng thái giao thức và timeout tương ứng.

Với TCP, handshake và FIN/RST cung cấp tín hiệu trạng thái vận chuyển. Với UDP, NAT thường dựa trên datagram đã quan sát, chiều phản hồi và timeout không hoạt động. Vì vậy, UDP mapping có thể biến mất sau một thời gian idle dù ứng dụng vẫn nghĩ phiên logic của mình còn mở.

## 9. `ct state` trong nftables

Trong nftables, có thể dùng conntrack state để xây dựng firewall stateful. Ví dụ sau minh họa chính sách cho phép loopback, loại bỏ gói invalid, cho phép lưu lượng đã theo dõi và cho phép kết nối mới đến một dịch vụ UDP cụ thể:

```nft
table inet filter {
    chain input {
        type filter hook input priority filter;
        policy drop;

        iifname "lo" accept
        ct state invalid drop
        ct state established,related accept
        udp dport 9000 ct state new accept
    }
}
```

Đây là ví dụ minh họa rule trong chain `input`; cần điều chỉnh theo chính sách thực tế, interface, dịch vụ và các lưu lượng quản trị cần thiết trước khi áp dụng. Không nạp nguyên mẫu vào máy đang quản lý từ xa nếu chưa có phương án giữ quyền truy cập.

Rule `ct state established,related accept` không chỉ dành cho TCP. Một datagram UDP phản hồi có thể được phân loại là `ESTABLISHED` khi conntrack đã nhận diện chiều phản hồi của entry. Rule `udp dport 9000 ct state new accept` cho phép datagram mở luồng mới đến port 9000; firewall vẫn cần chính sách về nguồn, interface, rate limit và xác thực ở tầng ứng dụng nếu dịch vụ cần.

Nếu dùng iptables, cú pháp thường gặp là:

```bash
sudo iptables -A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
sudo iptables -A INPUT -p udp --dport 9000 -m conntrack --ctstate NEW -j ACCEPT
```

Thứ tự rule, chain, policy và các rule hiện có quyết định hành vi thực tế. Không nên thêm rule vào một firewall đang chạy mà chưa hiểu thứ tự đánh giá và chính sách tổng thể.

## 10. Quan sát conntrack trên Linux

Gói công cụ `conntrack` (thường thuộc `conntrack-tools`) cho phép xem bảng theo dõi và nhận sự kiện conntrack. Các lệnh dưới đây chỉ đọc hoặc theo dõi trạng thái:

```bash
# Liệt kê các entry TCP
sudo conntrack -L -p tcp

# Liệt kê các entry UDP
sudo conntrack -L -p udp

# Hiển thị thêm thông tin về entry
sudo conntrack -L -o extended

# Theo dõi sự kiện UDP mới, cập nhật hoặc hết hạn
sudo conntrack -E -p udp

# Theo dõi sự kiện TCP
sudo conntrack -E -p tcp
```

Lệnh `conntrack -L` cho biết các tuple và trạng thái đang được kernel theo dõi. `conntrack -E` đăng ký luồng sự kiện để quan sát entry được tạo, cập nhật hoặc hủy. Output phụ thuộc phiên bản công cụ và quyền truy cập.

Có thể kiểm tra số lượng entry và giới hạn bảng trên Linux:

```bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Giá trị đầu là số entry hiện tại; giá trị sau là giới hạn cấu hình. Nếu số entry tiến gần giới hạn, kernel có thể không tạo được entry mới và firewall/NAT có thể làm rơi lưu lượng mới. Cần tìm nguyên nhân tăng entry và đánh giá sizing; không chỉ tăng giới hạn mà bỏ qua mức sử dụng bộ nhớ.

Để xem cấu hình sysctl liên quan:

```bash
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

Một số hệ thống không có module hoặc tham số tương ứng được nạp; khi đó đường dẫn có thể không tồn tại. Hãy xem kernel, module và cấu hình thực tế của thiết bị.

## 11. Phân biệt conntrack với `ss` và packet capture

Các công cụ này quan sát những lớp khác nhau:

| Công cụ | Quan sát chính | Giới hạn |
|---|---|---|
| `conntrack` | Entry theo dõi luồng, original/reply tuple, trạng thái và timeout | Không cho biết ứng dụng đã xử lý payload hay chưa. |
| `ss` | Socket endpoint và trạng thái socket trong kernel, đặc biệt hữu ích với TCP | Không thay thế bảng conntrack; UDP socket không có TCP state machine. |
| `tcpdump` / Wireshark | Gói thực sự xuất hiện tại điểm capture, cờ TCP, tuple UDP/TCP và thời điểm | Không trực tiếp cho biết rule firewall nào đã quyết định cho phép/chặn nếu không kết hợp log/tracing. |
| nftables counters/log | Rule nào khớp và số gói/byte đi qua rule | Cần bật counter/log phù hợp; log có thể bị giới hạn tốc độ. |

Ví dụ, `ss -tn` có thể cho thấy một TCP socket đang `ESTAB`, nhưng điều đó không tự chứng minh NAT mapping còn tồn tại trên router trung gian. Ngược lại, `conntrack -L` có thể cho thấy một UDP entry `ASSURED`, nhưng không có nghĩa ứng dụng UDP đang duy trì một kết nối logic hoặc đã xác nhận mọi datagram.

## 12. Chẩn đoán các tình huống thường gặp

### 12.1. UDP request đi được nhưng response không về

Kiểm tra theo thứ tự:

1. Bắt gói ở phía gửi để xác nhận datagram có rời máy và tuple nguồn/đích có đúng không.
2. Bắt gói ở phía nhận để xác nhận request đã đến dịch vụ.
3. Kiểm tra conntrack trên thiết bị trung gian: entry có được tạo không, có cờ `UNREPLIED` không, reply tuple có đúng không.
4. Xác nhận server có thực sự gửi response và response có dùng đúng địa chỉ/cổng peer mà nó nhận được không.
5. Bắt gói ở chiều về và kiểm tra NAT mapping, firewall rule, route bất đối xứng hoặc timeout.

Nếu entry vẫn `UNREPLIED`, có thể chưa có phản hồi được quan sát qua điểm conntrack đó. Điều này không xác định duy nhất nguyên nhân: server có thể chưa trả lời, phản hồi đi đường khác, bị firewall chặn hoặc bị mất trước khi đến thiết bị theo dõi.

### 12.2. UDP hoạt động lúc đầu rồi ngừng sau thời gian idle

Một nguyên nhân có thể là UDP conntrack/NAT entry đã hết timeout. Khi client gửi datagram tiếp theo, mapping có thể được tạo lại, nhưng gói phản hồi đầu tiên sau khoảng idle có thể không đi qua như ứng dụng mong đợi nếu trạng thái trung gian đã mất.

Để điều tra, ghi thời gian datagram cuối cùng, đọc timeout đang cấu hình và theo dõi event conntrack. Nếu giao thức cần giữ mapping, cân nhắc heartbeat có chu kỳ phù hợp và giới hạn tài nguyên; không gửi keepalive quá thường xuyên hoặc giả định một giá trị timeout giống nhau trên mọi NAT.

### 12.3. TCP handshake thất bại hoặc kết nối bị reset

Kiểm tra SYN, SYN-ACK, ACK và RST ở packet capture. Sau đó đối chiếu conntrack entry để xem handshake có tiến triển hay entry hết hạn. Xem rule `ct state new`, giới hạn bảng conntrack, timeout và các thông báo kernel. Nếu packet capture thấy SYN đến server nhưng không có SYN-ACK, cần kiểm tra listener, firewall local và đường phản hồi.

### 12.4. Conntrack table gần đầy

Khi `nf_conntrack_count` gần `nf_conntrack_max`, thiết bị có thể không còn chỗ cho entry mới. Những nguyên nhân thường gặp gồm số lượng client tăng, nhiều luồng ngắn, timeout quá dài, UDP traffic tạo nhiều tuple khác nhau, hoặc ứng dụng tạo nhiều kết nối mà không tái sử dụng.

Hãy xem phân bố protocol, địa chỉ/cổng, tuổi entry và log kernel. Giảm entry không cần thiết bằng cách sửa hành vi ứng dụng hoặc timeout theo yêu cầu; chỉ điều chỉnh giới hạn sau khi đánh giá bộ nhớ và năng lực thiết bị.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| UDP không có kết nối nên conntrack không theo dõi UDP. | Conntrack có thể tạo pseudo-flow cho UDP dựa trên tuple và chiều phản hồi. |
| UDP `ESTABLISHED` nghĩa là có handshake UDP. | Nó chỉ cho biết conntrack đã thấy lưu lượng phản hồi theo entry; UDP vẫn không có handshake. |
| `UNREPLIED` chắc chắn có nghĩa server không chạy. | Nó chỉ cho biết chưa quan sát được gói chiều phản hồi tại điểm theo dõi. |
| `ASSURED` bảo đảm ứng dụng đã nhận dữ liệu. | Đây là cờ trạng thái conntrack, không phải ACK hoặc cam kết nghiệp vụ. |
| `ct state established` chính là TCP state `ESTABLISHED`. | Một bên là phân loại conntrack cho firewall; bên kia là trạng thái trong state machine TCP. |
| NAT chỉ sửa địa chỉ IP và không cần nhớ luồng. | NAT stateful thường dựa vào conntrack để duy trì ánh xạ và xử lý gói chiều về. |
| Mục conntrack biến mất ngay khi ứng dụng gọi `close()`. | Entry có thể còn tồn tại theo trạng thái và timeout để xử lý gói cuối hoặc gói đến trễ. |
| Tăng `nf_conntrack_max` luôn giải quyết được lỗi. | Cần xác định nguyên nhân tăng entry và kiểm tra bộ nhớ; tăng giới hạn có thể làm tăng tiêu thụ tài nguyên. |

## 14. Ghi nhớ

- Conntrack theo dõi luồng dựa trên tuple IP/port/giao thức và thông tin hướng ban đầu/phản hồi.
- TCP có handshake và state machine; conntrack quan sát cờ và trạng thái TCP để quản lý entry.
- UDP không có handshake hay FIN, nhưng conntrack vẫn tạo pseudo-flow khi thấy datagram.
- UDP entry chưa thấy phản hồi thường có cờ `UNREPLIED`; sau khi thấy chiều phản hồi có thể được đánh dấu `ASSURED`.
- `ct state established` là phân loại firewall, không phải bằng chứng UDP có kết nối tin cậy hay ứng dụng đã xử lý yêu cầu.
- Timeout TCP phụ thuộc trạng thái; timeout UDP thường dựa trên thời gian không hoạt động và có thể ảnh hưởng NAT mapping.
- NAT dùng thông tin conntrack để ánh xạ gói chiều về đến endpoint nội bộ.
- `conntrack`, `ss`, nftables counters và Wireshark quan sát các lớp khác nhau; cần kết hợp để tìm nguyên nhân.
- Theo dõi `nf_conntrack_count` và `nf_conntrack_max` để phát hiện bảng gần đầy.

Khi chẩn đoán firewall hoặc NAT, hãy phân biệt trạng thái TCP thực với trạng thái conntrack và nhớ rằng UDP cũng có entry theo dõi dù không có kết nối vận chuyển. Kiểm tra tuple hai chiều, cờ `UNREPLIED`/`ASSURED`, timeout và packet capture giúp xác định liệu vấn đề nằm ở ứng dụng, đường truyền, NAT hay bảng theo dõi của kernel.
