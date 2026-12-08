# Nhận diện bản ghi lặp khi bắt trên nhiều giao diện hoặc đường ảo hóa

## 1. Bối cảnh: một TCP segment, ba dòng capture

Một ứng dụng qua Kubernetes CNI gọi `https://api.example.test/orders`. Trên node, người vận hành chạy:

~~~bash
sudo tcpdump -ni any -tttt 'host 10.40.2.21 and tcp port 8443'
~~~

Cùng một TCP segment có `seq=9001`, `len=1448` xuất hiện ba lần trong vài chục microsecond. Dashboard tính từ file capture báo 30.000 packets/s, nhưng NIC egress chỉ khoảng 10.000 packets/s. Wireshark thậm chí gắn nhãn `TCP Retransmission` cho một vài bản ghi. Nhóm ứng dụng lo “API đã xử lý ba lần”; nhóm mạng muốn tăng băng thông.

**Chưa có dữ kiện nào đủ để khẳng định sender gửi ba lần.** Cùng packet có thể được **bắt ở veth, bridge và NIC** khi đi qua một datapath ảo hóa; mỗi điểm tạo một bản ghi. Nhưng cũng có khả năng TCP sender thực sự retransmit, SPAN mirror lặp hoặc data plane tạo duplicate frames. Muốn phân biệt, phải xác định **điểm quan sát, interface, hướng, timestamp, flow, TCP sequence, packet transformation và chứng cứ wire-side**.

Bài này thuộc chương **Bắt gói tin**, module **NETWORK_TROUBLESHOOTING**. Mục tiêu của module là rèn quy trình chẩn đoán theo triệu chứng/phạm vi, kiểm tra DNS/IP/routing/TCP/TLS/HTTP, dùng packet capture và log để khoanh vùng thay vì thay cấu hình theo phỏng đoán. Chủ đề trực tiếp là **nhận diện bản ghi lặp khi bắt trên nhiều giao diện hoặc đường ảo hóa**, không phải cách khắc phục mọi lỗi network bằng một công cụ.

### Sau bài này, bạn có thể

1. Phân biệt **capture-record duplicate** với **TCP retransmission**, **wire packet duplication**, **SPAN mirror duplicate** và **application/proxy retry**.
2. Vẽ đường đi qua veth, bridge, VLAN, VPN, tunnel, Kubernetes CNI, service mesh và NIC.
3. Giải thích hành vi của `tcpdump -i any`, Linux cooked SLL/SLL2, interface index và metadata pcapng.
4. Ghép các bản ghi theo **5-tuple, TCP seq/ack/len, timing, interface/direction** nhưng không lạm dụng hash.
5. Phân tích giới hạn của NAT, full proxy, tunnel encapsulation, offload, SPAN/TAP và capture drops.
6. Dùng `tcpdump`, `dumpcap`, `tshark` và Wireshark để xác minh tại một wire-side point.
7. Tính packet rate/throughput/retransmission một cách không đếm đôi và lập báo cáo có bằng chứng.

> **An toàn:** `api.example.test`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` cùng các IP `10.40.0.0/16` chỉ là ví dụ. Chỉ bắt trên tài nguyên bạn có quyền. Pcap có thể chứa IP nội bộ, token, cookie hoặc dữ liệu riêng tư; phải giảm phạm vi, giới hạn thời gian/dung lượng, phân quyền và giữ bản gốc theo quy trình.

## 2. Ba khái niệm phải tách rõ: packet, transmission và observation

**Packet được gửi trên một liên kết** là đơn vị dữ liệu hiện diện trên một chặng mạng xác định. **Transmission attempt** là một lần endpoint hoặc thiết bị forward thực sự phát packet/segment ra một chặng. **Capture record** là một quan sát do công cụ/hook/driver/monitor port ghi lại.

Một packet có thể **tạo nhiều capture records** khi được nhìn tại nhiều điểm, không nhất thiết tạo nhiều transmissions ở một link.

~~~mermaid
flowchart LR
    P["Pod sender<br/>TCP segment S"] --> V["Pod eth0/veth<br/>Observation 1"]
    V --> B["Node bridge/CNI<br/>Observation 2"]
    B --> T["Tunnel/overlay<br/>Observation 3"]
    T --> N["NIC egress<br/>Observation 4"]
    N --> D["Destination"]
~~~

Với đường trên, một segment có thể để lại bốn records khi bạn bắt tất cả các lớp, trong khi NIC wire-side chỉ phát **một** outer frame/packet tương ứng, hoặc một tập frames tương ứng nếu encapsulation/segmentation biến đổi. **Không được suy tỷ lệ duplication bằng cách chia số dòng của file cho số packet kỳ vọng.**

### 2.1. Phân loại năm tình huống

| Hiện tượng | Cái gì lặp? | Quan sát phân biệt | Có cần sửa mạng? |
| --- | --- | --- | --- |
| **Nhiều điểm nhìn cùng packet** | Record tại veth, bridge, NIC, tunnel | Interface/direction khác, timestamp gần, topology giải thích được | Không nếu forwarding bình thường |
| **SPAN/TAP mirror trùng** | Bản copy giám sát ingress và egress hoặc source port/VLAN chồng nhau | Mirror config, physical port counters, packet metadata | Chỉ sửa monitoring design nếu ảnh hưởng |
| **TCP retransmission thật** | Sender phát lại bytes của TCP sequence space | Hai lần TX ở cùng sender/wire-side, ACK/SACK/timer có thể giải thích | Cần tìm nguyên nhân loss/reordering hoặc bình thường theo TCP |
| **Duplication thật trong mạng** | Một packet/frame được nhân trên data plane một cách không dự kiến | Wire-side thấy lặp, switch counters, loop/STP/MAC flap | Có thể cần can thiệp hạ tầng |
| **Proxy/app retry** | Một HTTP request/RPC attempt được phát lại ở tầng trên | Request ID, idempotency key, proxy logs, TCP streams có thể mới | Cần kiểm tra ứng dụng/chính sách retry |

Hai records có cùng payload length hoặc seq **không đủ** để phân loại. Hai HTTP requests dùng body giống nhau có thể là **hai giao dịch thật**, trong khi một TCP retransmission chỉ đưa lại những bytes trước đó chưa được xác nhận.

### 2.2. TCP retransmission không tự nhân đôi request

TCP sử dụng sequence numbers để loại bỏ byte trùng và đưa dữ liệu theo thứ tự cho tầng ứng dụng. Nếu retransmission gửi lại cùng dải byte, receiver bình thường không chuyển cùng bytes đó hai lần lên HTTP parser. Do đó báo cáo “Wireshark ghi retransmission nên giao dịch bị tính tiền hai lần” là bước suy luận thiếu cơ sở.

Ngược lại, HTTP client, gateway hay gRPC client **có thể retry một request nghiệp vụ**, tạo một TCP stream hoặc HTTP/2 stream khác. Để xác minh xử lý lặp, phải đọc **trace/request ID, retry attempt, idempotency key và application logs**, không thay bằng packet count.

## 3. Vì sao veth, bridge và network namespace tạo record lặp?

### 3.1. Veth pair

Một pod Linux có `eth0` nối với một đầu `veth` ở node. Packet rời pod tại `eth0` được quan sát tiếp ở veth peer. Trong cùng node namespace, packet có thể được chuyển qua Linux bridge hoặc eBPF/CNI path rồi tới interface khác.

~~~text
Pod network namespace:
  eth0        TX   packet S

Host network namespace:
  vethXYZ     RX   packet S
  cni0/br0    forwarding observation of S
  eth0        TX   packet S hoặc outer encapsulated representation
~~~

Một capture ở pod và một capture tại node không đo cùng ranh giới. Nếu pcap gộp cả hai mà bỏ nguồn giao diện, bạn có thể tưởng pod “gửi trùng”. Phải lưu **capture host, network namespace, interface name, ifindex và chiều**.

### 3.2. Bridge, OVS, VLAN và bonding

Bridge nhận một frame ở port A và chuyển ra port B. Bắt cả port A, bridge master và port B có thể ghi ba records. Tag 802.1Q có thể được thêm/bỏ hoặc được NIC offload xử lý giữa các điểm, nên **hash của toàn frame không nhất thiết khớp**.

Với bond/LACP, bắt trên **bond master** và **slave vật lý** có thể nhìn cùng packet hai lần qua hai lớp hook. Điều này **không chứng minh bond gửi hai bản trên wire**. Để tính packets trên link, xem đúng slave egress, switch port counters và cấu hình bonding.

### 3.3. Tunnel: outer packet và inner packet

Ví dụ inner TCP packet được gói trong VXLAN:

~~~text
Inner:
  10.40.1.10:51024 -> 10.40.2.21:8443 TCP

Outer:
  192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP
  VXLAN header + inner Ethernet/IP/TCP
~~~

Capture trên interface tunnel logic có thể hiển thị inner TCP, trong khi capture NIC underlay hiển thị outer UDP. Wireshark có thể decode inner layers trong một record outer packet. **Một inner TCP packet và một outer UDP packet tương ứng không phải hai application requests.**

Tùy overlay/offload, một điểm có thể thấy thông tin trước hoặc sau encapsulation; phải xác định **điểm xử lý thực** trước khi so hash, packet length và 5-tuple.

### 3.4. Service mesh và loopback: coi chừng kết nối mới thật

Một sidecar có thể nhận mTLS và tạo HTTP/TCP connection mới tới app `127.0.0.1:8080`. Hai chặng:

~~~text
Inbound mTLS: client -> sidecar
Local HTTP:   sidecar -> app
~~~

là **hai connections thật**, thường có 5-tuple và sequence space riêng. Không được gọi chúng là duplicate packets rồi xóa một stream. Nếu cần ghép request, dùng **trace ID, method/path, proxy access log và application handler log**. Trong từng chặng, bản thân một packet vẫn có thể bị ghi nhiều lần khi đi qua lo, veth hoặc bridge.

## 4. `tcpdump -i any`: tiện khám phá nhưng không phải bộ đếm NIC

Trên Linux, `-i any` bắt traffic ở nhiều interface trong **network namespace hiện tại**. Nó có thể ghi cùng packet khi packet đi qua các hook trên veth/bridge/tunnel/loopback. Nhưng `any` **không có nghĩa** bắt tất cả network namespaces của Kubernetes, mọi VM, mọi hardware offload hoặc mọi đường ECMP.

### 4.1. Một ví dụ ba record

~~~text
14:00:00.100001  if=vethA  OUT  TCP seq=9001 len=1448
14:00:00.100016  if=br0    IN   TCP seq=9001 len=1448
14:00:00.100027  if=vethB  OUT  TCP seq=9001 len=1448
~~~

Các nhãn interface/direction là **minh họa**, không phải output cố định của mọi bản tcpdump. Nếu chúng phù hợp datapath và capture NIC/wire-side đầy đủ chỉ thấy một transmission, bằng chứng ủng hộ **lặp quan sát**.

### 4.2. Linux cooked capture SLL/SLL2

Capture qua `any` thường dùng **Linux cooked link-layer headers** thay Ethernet header thô:

- **SLL v1** có một số metadata như packet type, hardware address type và address, nhưng không có mô hình interface ID phong phú.
- **SLL2** bổ sung thông tin như **interface index** và packet type, giúp phân biệt điểm quan sát trong một số công cụ/phiên bản.
- `ifindex` là index trong **network namespace cụ thể**; khi interface bị tạo/xóa, giá trị có thể đổi hoặc reuse.
- Packet type/direction phản ánh **hook capture**, không tự là hai lần truyền vật lý.
- MAC/VLAN fields của cooked capture có thể không tương đương Ethernet frame ở wire-side.

Không mặc định một field Wireshark phải có trong mọi file. Cần kiểm tra **link-layer type, libpcap/tcpdump version, interface metadata và captured header bytes**.

### 4.3. Không lấy tổng record của `any` làm packet rate

Nếu file có 30.000 records trong 1 giây nhưng mỗi segment được quan sát trên ba interface, **không thể tuyên bố NIC phát 30.000 packets/s**. Muốn số NIC egress, dùng **counter của đúng NIC, wire-side SPAN/TAP đáng tin hoặc capture một interface phù hợp**, rồi so cùng thời gian và hướng.

## 5. Pcapng, pcap, ifindex và interface metadata

### 5.1. Vì sao giữ metadata là điều kiện của phân loại?

Nếu hai file bị gộp nhưng không còn biết mỗi packet tới từ đâu, rất khó xác minh những bản ghi gần giống là **hai observation hooks** hay **hai transmissions thật**. Trước khi phân tích, ghi:

| Trường | Công dụng | Rủi ro nếu thiếu |
| --- | --- | --- |
| Capture host/VM/node | Xác định điểm thu | Nhầm traffic ở hai máy |
| Network namespace/pod UID | Xác định điểm nhìn ảo hóa | Trùng tên eth0 giữa các namespace |
| Interface name + ifindex | Liên kết với topology | Không rõ veth/bridge/tunnel |
| File interface ID | Gắn record với interface trong pcapng | Không chia theo điểm quan sát |
| Direction RX/TX | Phân biệt forwarding path | Nhầm ingress và egress |
| Timestamp/timezone/clock offset | Ghép nhiều capture theo thời gian | Nhầm packet đến trước/sau |
| Link type: Ethernet/SLL/SLL2/802.11 | Xác định field được decoder nhận | So bytes không đồng nhất |
| Snaplen/captured length | Biết packet có bị cắt | Hash trùng giả do cùng prefix |
| Capture drop counters | Đánh giá dữ liệu đầy đủ | Vắng packet bị hiểu thành network loss |
| Capture filter | Biết scope đã chọn từ đầu | Không thể phục hồi packet bị lọc |

### 5.2. Interface ID trong pcapng không phải Linux ifindex

**pcapng** có Interface Description Blocks, và Enhanced Packet Blocks có thể tham chiếu **interface ID cục bộ trong file**. ID 0,1,2... chỉ là index theo định nghĩa file; không phải `ifindex` mà Linux kernel gán.

**pcap cổ điển** thường có một kiểu encapsulation chung và thiếu cấu trúc multi-interface metadata như pcapng. Dù cooked SLL2 ở một packet có thể chứa Linux ifindex, điều đó không đồng nghĩa file pcap có đầy đủ interface names/descriptions.

Ví dụ:

~~~text
pcapng interface_id=0  -> Linux vethXYZ, ifindex=104
pcapng interface_id=1  -> Linux br0,     ifindex=7
pcapng interface_id=2  -> Linux eth0,    ifindex=2
~~~

Không so `interface_id=1` với Linux `ifindex=1`. Lưu bảng mapping theo **đúng host/namespace/time**, nhất là khi pod restart làm ifindex và veth name thay đổi.

### 5.3. Capture nhiều interface khi được phép

Với `dumpcap`/Wireshark đã có quyền:

~~~bash
# Lab: multi-interface capture thời gian ngắn, file pcapng
dumpcap -i eth0 -i vethXYZ \
  -f 'tcp port 8443' \
  -s 160 -a duration:30 \
  -w /tmp/lab-multi-interface.pcapng
~~~

Trong cấu hình thông thường, dumpcap có thể lưu **pcapng** với danh mục interfaces, nhưng cần **xác nhận định dạng thực**. Capture filter áp lên interface khác nhau không nhất thiết match cùng nội dung khi một bên outer UDP VXLAN và bên kia inner TCP. Không tự gán “không thấy” là drop nếu filter sai lớp.

### 5.4. Vì sao không xóa duplicate ngay?

Các công cụ có chế độ deduplicate exact bytes hoặc time windows, nhưng “record giống byte” có thể là:

- Một lần quan sát cùng packet ở hai interfaces;
- **Hai transmissions thật** của TCP retransmission;
- Hai frames thật do L2 loop;
- Hai requests hợp lệ có payload trùng;
- Hai snapshots có snaplen ngắn và cùng prefix.

**Giữ file gốc chỉ đọc**, ghi hash/checksum của file, thực hiện mọi phép loại trùng trên **bản sao** với tiêu chí và điểm đo được nêu rõ. Xóa trước khi phân loại có thể phá bằng chứng sự cố.

## 6. Dấu hiệu kỹ thuật: giống TCP seq không chứng minh một packet

| Dấu hiệu | Hỗ trợ ra sao | Vì sao không phải tiêu chí tuyệt đối? |
| --- | --- | --- |
| 5-tuple TCP/UDP | Gom flow ở một chặng | NAT thay IP/port; source port có thể reuse |
| TCP sequence range | So byte TCP tương ứng | Retransmission cũng dùng cùng seq; có thể resegment |
| TCP ACK/flags/window | So trạng thái TCP | Window/ACK/options có thể đổi khi retransmit |
| TCP timestamp TSval/TSecr | Gợi ý thời điểm phát/hook | TCP retransmission có thể có TSval mới |
| IPv4 ID | Có ích trong một số capture | Có thể đổi/tái sử dụng/bằng 0; IPv6 base không có IP ID |
| TTL/Hop Limit | Quan sát forwarding hop | Decrement qua router, không qua mọi bridge |
| MAC/VLAN | Xem L2 forwarding | Router/bridge/driver offload có thể thay |
| TCP/IP checksum | Có thể góp phần so packet | NAT và checksum offload làm khác |
| Packet hash | So exact content trên cùng representation | NAT/tunnel/snaplen biến đổi bytes, hai transmissions thật cũng có thể giống |
| Timestamp delta | So gần nhau hay sau retransmission timer | Batch/hardware timestamp và mirror delay |
| Interface/direction | Gắn bản ghi với topology | Có thể không được lưu hoặc không rõ |
| Capture drops | Đánh giá độ đầy đủ | Đây là drop **trong capture**, không phải loss của mạng |

### 6.1. Hai records cách nhau 15 µs, qua veth và bridge

~~~text
14:00:00.100001  veth0 OUT  seq=8001 len=1448
14:00:00.100016  br0   IN   seq=8001 len=1448
~~~

Đây là **ứng viên quan sát lặp**, nhất là khi topology mô tả veth→bridge và wire-side chỉ ghi một transmission. Nhưng chỉ khoảng cách 15 µs không đủ loại trừ những packet khác trong burst.

### 6.2. Hai records ở cùng NIC TX cách nhau 210 ms

~~~text
14:00:00.100001  eth0 OUT  seq=8001 len=1448
14:00:00.310401  eth0 OUT  seq=8001 len=1448
~~~

Có thể là **TCP retransmission thật**, nhất là nếu ACK/SACK tương ứng cho thấy thiếu byte và NIC/wire-side xác nhận hai lần phát. Không lấy 210 ms làm timer chuẩn chung cho mọi TCP stack; phải xem RTO, fast retransmit, reordering và capture quality.

### 6.3. TCP resegmentation

~~~text
Ban đầu: seq=8001..9449   len=1448
Retry A: seq=8001..8725  len=724
Retry B: seq=8725..9449  len=724
~~~

Cùng dải bytes có thể được retransmit thành **hai segments khác kích thước**. Exact packet hash không tìm được quan hệ nếu bạn chỉ so toàn packet. Cần phân tích **sequence ranges và sender-side transmissions**.

### 6.4. Hash giống không chứng minh chỉ một lần phát

Ngay cả hai frames trên cùng physical link có header/payload giống nhau vẫn có thể là hai transmissions thật. Ngược lại, cùng packet qua NAT, router hoặc tunnel có bytes khác. **Hash chỉ là một dấu hiệu phụ khi đã chuẩn hóa representation và xác định điểm quan sát**.

## 7. Wireshark “TCP Retransmission” là heuristic, không phải TCP flag

Wireshark gắn nhãn `TCP Retransmission`, `Fast Retransmission`, `Out-Of-Order` hoặc `Duplicate ACK` bằng cách suy từ sequence/ACK, thời gian và ngữ cảnh file. **Không có bit “Retransmission=1” trong TCP header.**

Khi file `-i any` chứa ba records cùng segment, TCP analysis có thể coi những records bổ sung là retransmission/out-of-order nếu không hiểu chúng là nhiều điểm quan sát. Cũng có thể một file bị packet drops tại capture hook làm heuristic sai. Trước khi kết luận:

1. Cả hai records có ở **cùng interface và cùng hướng** hay không?
2. Có hai lần **sender TX thật trên wire-side** không?
3. TCP ACK/SACK/timer có củng cố retransmission không?
4. Có capture drop, snapshot không đầy đủ hoặc packet reorder trong tool không?
5. Có NAT/proxy/tunnel làm representation thay đổi không?

**Duplicate ACK không đồng nghĩa duplicate HTTP request.** TCP receiver có thể phát nhiều ACK cùng số vì out-of-order/window update hoặc cơ chế loss recovery. Muốn chứng minh ứng dụng gửi hai request phải đối chiếu request IDs, handler logs và retry attempts.

### 7.1. Không đếm retransmissions bằng số nhãn đỏ

Một trace có 20% frame mang nhãn retransmission **không tương đương** 20% packets lost. Các nhãn có thể sai vì multi-interface, thiếu packet hoặc timing. Ngay cả retransmission thật cũng không cho phép suy một-một số packet mất tại một link: packet có thể bị reorder, ACK bị mất hoặc bên nhận đã có dữ liệu.

### 7.2. TCP sequence reuse giữa connections

Hai connections khác nhau có thể tình cờ chứa cùng sequence values tại một thời điểm, đặc biệt khi data set dài. Phải theo **5-tuple, SYN lifecycle, thời gian, TCP stream identity và NAT mappings**; không ghép mọi seq=8001 thành cùng một flow.

## 8. SPAN, TAP và mirror source trùng

### 8.1. Mirror ingress và egress của cùng flow

~~~mermaid
flowchart LR
    A["Client port A"] --> SW["Switch"]
    SW --> B["Server port B"]
    SW -. "SPAN ingress A" .-> M["Monitor"]
    SW -. "SPAN egress B" .-> M
~~~

Switch có thể copy một frame lúc **vào port A** và lúc **ra port B**, tạo hai capture records trên monitor port. Nó **không có nghĩa** server port B phát/nhận hai frames thật. Kiểm tra SPAN source configuration, direction, VLAN/port combinations và per-port counters.

Tùy switch, mirror theo cả **VLAN và physical port** có thể chồng lấp và tạo duplicates, hoặc platform có cơ chế dedup/collapse riêng. Không áp quy tắc của một model switch cho tất cả.

### 8.2. Oversubscription của monitor port

Mirror nhiều cổng 10/25/100 Gb/s vào một monitor port tốc độ thấp có thể **drop mirror copies**. Một file pcap có thể vừa có duplicated observations vừa thiếu nhiều packet. Không dùng nó để tính packet loss chính xác khi chưa biết mirror traffic volume, analyzer capacity và capture drop counters.

### 8.3. TAP và port aggregation

TAP có thể có cổng riêng cho mỗi hướng hoặc aggregate. Nếu ghi hai outputs mà không nhãn chiều, việc diễn giải và gộp file rất dễ sai. Cần document tap point và **traffic direction**. TAP không tự thay việc kiểm capture quality và clock.

## 9. Offload: packet size, checksum và bản ghi “lạ”

### 9.1. Host capture không nhất thiết là on-wire frames

NIC và Linux TCP stack có thể dùng:

- **TSO/GSO**: host thấy segment/large skb **trước khi được chia** ra các packets trên wire.
- **GRO/LRO**: host receive path có thể gom các packets thành đơn vị lớn.
- **Checksum offload**: captured packet có thể mang giá trị checksum chưa được NIC hoàn thiện, khiến Wireshark báo bad checksum.
- **Tunnel/VLAN offload**: làm encapsulation/tagging hiển thị khác nhau giữa host hook và NIC/wire-side.

Nếu pcap ở veth có TCP length rất lớn, còn NIC physical/Switch SPAN thấy các frames ~MTU, không được kết luận virtual switch tự gửi giant frames ngoài mạng.

### 9.2. Một payload 16 KiB qua hai hình thức

~~~text
Pod-side host capture:
  GSO skb TCP payload ~16 KiB, một record

Wire-side physical capture:
  Nhiều TCP segments ~MSS, nhiều records
~~~

Đây là **segmentation transformation**, không phải một record bị “nhân lên” hay 16 KiB được gửi trong một frame Ethernet. Không dùng thuật toán dedup 1:1 trên số records qua hai điểm đó.

### 9.3. Không tắt offload tùy tiện

Tắt TSO/GSO/GRO để “pcap giống nhau” có thể tăng CPU, thay throughput, latency và **làm biến mất điều kiện lỗi đang điều tra**. Với production, ưu tiên quan sát wire-side hoặc dùng telemetry của kernel/NIC; chỉ thay offload trong lab/canary có phê duyệt và rollback.

## 10. Duplicate thật trên mạng vẫn cần phát hiện

### 10.1. Loop L2 / broadcast storm

Nếu switch forwarding bị loop vì topology/STP bất thường, cùng frame hoặc nhiều copies có thể quay lại một ingress wire-side. Các dấu hiệu:

- MAC address flapping trong switch logs;
- STP topology changes hoặc port state đổi bất thường;
- Broadcast/multicast packets/s tăng đột ngột;
- Interface drop/error counters và tải link tăng;
- Nhiều hosts bị ảnh hưởng đồng thời;
- Bản lặp tồn tại **trên cùng một physical capture point đúng hướng**, không chỉ khi gộp veth/bridge/port mirrors.

Đây có thể là **real data-plane duplication**, cần xử lý theo chính sách mạng, **không gạt đi** là “tcpdump -i any giả”. Không tự tắt STP để sửa mà không có kiểm chứng và phê duyệt.

### 10.2. Replication theo thiết kế

Multicast, broadcast, active-active redundancy hoặc một số kiến trúc HA có thể phát nhiều copies có chủ ý. Phải biết **recipient/receiver interface và mục tiêu thiết kế**, không coi mọi bản trùng trên nhiều links là lỗi.

### 10.3. Wi-Fi L2 retries

802.11 có thể retransmit **MAC frames** khi không nhận link-layer ACK. Muốn xem đầy đủ cần AP radio counters hoặc monitor-mode capture đúng channel có radiotap/802.11 Retry bit; managed-mode capture kiểu Ethernet trên laptop có thể **không hiển thị** mọi MAC-level attempts.

Một 802.11 retry là một lần phát L2 thật nhưng không tự là **TCP retransmission** hoặc HTTP request lặp. Đừng đánh đồng các tầng.

### 10.4. Nhiều nguyên nhân có thể cùng tồn tại

Một flow TCP có thể retransmit một lần thật, và **mỗi transmission** lại bị ghi ba lần khi qua veth, bridge và NIC. Trong file xuất hiện sáu records; đúng kết luận là **hai transmissions, ba observations mỗi transmission**, chứ không phải sáu retransmissions hoặc “chỉ một packet, không có lỗi”.

## 11. Thực hành Linux: quan sát từng interface thay vì tổng hợp

### 11.1. Tìm interface, namespace và route

~~~bash
# Chỉ đọc: interface, ifindex, IP và route
ip -br link show
ip -br addr show
ip -o link show
ip route get 10.40.2.21
tcpdump -D
~~~

`vethXYZ@ifN` có thể biểu diễn ifindex peer theo ngữ cảnh, nhưng peer có thể ở namespace khác. Cần thông tin pod/node/CNI đúng thời điểm. `ip route get` ở host namespace không tự mô tả route của ứng dụng trong pod, socket mark hoặc proxy.

### 11.2. `-i any` để phát hiện ứng viên lặp

~~~bash
sudo tcpdump -ni any -tttt -e -vv -c 180 \
  'host 10.40.2.21 and tcp port 8443'
~~~

`-e` in link-layer metadata theo link type đang capture; **không bảo đảm MAC Ethernet gốc** trong cooked capture. Output phụ thuộc Linux/tcpdump/libpcap versions. Với `any`, packet có thể xuất hiện nhiều lần; không dùng tổng records làm NIC pps.

### 11.3. Chỉ bắt một interface

~~~bash
# Ví dụ một điểm node-facing veth
sudo tcpdump -ni vethXYZ -tttt -vv -c 180 \
  'tcp port 8443'

# Ví dụ NIC wire-facing; nếu outer VXLAN phải dùng đúng filter underlay
sudo tcpdump -ni eth0 -tttt -vv -c 180 \
  'tcp port 8443'
~~~

Nếu node egress mang VXLAN UDP/4789, filter `tcp port 8443` trên NIC underlay có thể **không match inner TCP**. Hãy xem tunnel endpoints/encapsulation rồi dùng filter phù hợp; không kết luận packet không rời node từ một BPF sai.

### 11.4. Bắt hữu hạn để lưu và đối chiếu

~~~bash
# Chỉ phục vụ lab/hạ tầng được phép, có giới hạn
sudo tcpdump -ni vethXYZ -s 160 -c 250 \
  -w /tmp/lab-veth.pcap 'tcp port 8443'

sudo tcpdump -ni eth0 -s 160 -c 250 \
  -w /tmp/lab-egress.pcap 'tcp port 8443'
~~~

Hai capture chạy nối tiếp **không chụp cùng một lưu lượng** nếu request xảy ra giữa hai lần. Muốn đồng thời, dùng hai terminal hoặc công cụ multi-interface được phép; ghi start/stop và clocks. `-w` ghi file binary thay vì in packet lines; đọc bằng `tcpdump -r` hoặc Wireshark.

### 11.5. Quality gate

Khi dừng, đọc số packet captured, received by filter và dropped by kernel (nếu công cụ cung cấp). **Dropped by kernel ở capture** là mất packet trong đường thu, không tự là packet loss trên data plane. Nếu drop cao, giảm scope hoặc dùng nguồn đo khác trước khi dùng “không thấy record” như bằng chứng.

## 12. Wireshark và TShark: xem interface thay vì chỉ xem frame number

### 12.1. Đọc file metadata trước khi xem “TCP Retransmission”

Khi có một file pcapng từ nhiều interface, thực hiện:

1. Mở **Capture File Properties**: xác định pcap hay pcapng, link-layer types, danh sách interface và thời điểm capture.
2. Xác minh **interface names/IDs** đã được lưu hay chỉ có cooked link-layer metadata.
3. Xác định snaplen, captured length và **capture drops** nếu thông tin có sẵn.
4. Chọn một **TCP/UDP flow thật**, không phân tích toàn bộ traffic hỗn tạp.
5. Hiển thị interface ID/name, timestamp độ phân giải cao, IP/port, TCP seq/ack/len, link-layer direction nếu có.
6. So các record gần giống theo **đúng path và đúng direction**.
7. Mở capture riêng của một interface hoặc wire-side; **sau đó** mới đánh giá heuristic retransmission.

Ví dụ Wireshark display filters:

~~~text
frame.interface_id == 0
frame.interface_id == 1
tcp.stream == 3
ip.addr == 10.40.2.21
tcp.analysis.retransmission
tcp.analysis.out_of_order
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Những filter trên **chỉ lọc hiển thị** packet đã có. Packet bị loại bởi **BPF capture filter** lúc thu không thể phục hồi từ file.

### 12.2. Liệt kê các trường bằng TShark

Ví dụ khi file có pcapng interface metadata:

~~~bash
tshark -r /tmp/lab-multi-interface.pcapng \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e frame.interface_id \
  -e frame.interface_name \
  -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.flags
~~~

Một số trường có thể **trống** vì file không chứa metadata hoặc decoder không hỗ trợ link-layer type ấy. `frame.interface_id` thuộc file pcapng, **không phải ifindex Linux**. Khi cần kiểm tra field definitions của bản TShark hiện có:

~~~bash
# In danh sách fields; output lớn, có thể lọc trên hệ thống được phép
tshark -G fields
~~~

Tên field và khả năng decode có thể thay giữa phiên bản công cụ. Không biến một trường không xuất hiện thành kết luận “packet không đi qua interface”.

### 12.3. Frame number là số bản ghi trong file

`frame.number=120` và `frame.number=121` chỉ là hai **record indices**, không nhất thiết hai wire packets. Khi file được merge hoặc sort, frame numbers có thể thay. Không dùng chúng làm packet identity xuyên nhiều capture files.

### 12.4. Cẩn thận với TCP stream index

`tcp.stream` là ID mà Wireshark gán khi phân tích **nội dung file**, không phải connection ID do sender tạo. Qua NAT, file có thể thấy two variants của cùng connection và Wireshark gom/tách khác kỳ vọng. Qua full proxy, two TCP streams là **hai connections thật**. Dùng stream index như công cụ duyệt và kết hợp 5-tuple/handshake/NAT maps, không coi số index là định danh global.

### 12.5. Không dựa riêng vào tô màu Wireshark

Tô đỏ `tcp.analysis.retransmission` chỉ là dấu hiệu cần điều tra. Sau khi tách interface, kiểm tra có **hai transmissions trên một capture point đáng tin** và ACK/SACK/timer phù hợp không. Nếu nhãn biến mất khi chỉ xem một interface, đây là bằng chứng đáng chú ý về artefact đa giao diện nhưng chưa phải chứng minh tuyệt đối cho mọi packet trong trace.

## 13. So fingerprint có thứ tự: từ flow đến một packet

### 13.1. Quy trình sáu bước

Để nhóm những records nghi lặp:

1. **Định nghĩa tầng** đang so: inner IP packet, outer encapsulated packet, Ethernet frame hay TCP byte range. Đừng so lẫn các tầng.
2. **Giới hạn một flow** tại một chặng bằng protocol, source/destination IP:port, timestamp và connection lifecycle.
3. Với TCP, ghi **seq start/end, ACK, flags, payload len, options**. Với UDP, ghi 5-tuple, length và metadata giao thức nếu cần/được phép.
4. Tập hợp **interface, direction, timestamp delta, link type, captured/original length** của mỗi record.
5. Đối chiếu topology và mọi transformation: **NAT, VLAN, TTL change, tunnel, GSO/GRO, full proxy**.
6. Dùng capture **wire-side một hướng** và counters/log để xác minh có bao nhiêu transmissions thật.

Không coi packet hash giống nhau là đủ: hai transmissions thật có thể chứa bytes giống; hai observation copies có thể có bytes khác do header được sửa.

### 13.2. Bảng suy luận nhanh

| Quan sát | Ưu tiên giả thuyết | Phép thử phân biệt |
| --- | --- | --- |
| Cùng seq/len, veth RX và bridge TX, timestamp sát | Multi-point observation | Bắt một wire-side interface và xem topology |
| Cùng seq, NIC TX hai lần cách thời gian phù hợp TCP loss recovery | TCP retransmission thật | ACK/SACK/timer, server RX và NIC counters |
| Cùng frames trên SPAN ingress/egress, source switch port khác | Mirror duplicate | SPAN config, egress port counter |
| Cùng seq nhưng IP/port đổi đúng NAT mapping | Một flow qua NAT | Original/translated tuple, conntrack log |
| Cùng HTTP request ID, TCP seq/5-tuple khác qua L7 proxy | Connection mới do proxy | Proxy request/upstream logs |
| Cùng data frame về một physical port nhiều lần, STP/MAC flap | Data-plane loop/replication | Switch topology/storm counters, TAP đúng hướng |
| `any` nhiều bản ghi nhưng wire-side chỉ một, capture drop thấp | Quan sát trùng | Giữ file gốc, dùng chỉ một interface cho pps |
| `any` nhiều bản ghi, wire-side cũng hai lần TX với ACK thiếu | Có cả observation duplicate lẫn retransmission | Phân thành nhóm transmission, không dedup tất cả |
| Đọc file A/B thấy lệch thứ tự vài ms | Clock/buffer khác | NTP/PTP offset, timestamp source và độ phân giải |

### 13.3. Một thuật toán phân loại để dùng khi phân tích thủ công

~~~text
input: candidate records with similar TCP sequence/data
group by flow identity at the relevant observation boundary
for each group:
    check capture source, interface, direction, link type, time
    map path through veth, bridge, tunnel, NAT, proxy
    if successive hooks + one credible wire-side TX:
        classify as "multiple observations of one transmission"
    else if two genuine sender-side/wire TX + TCP ACK/timer evidence:
        classify as "real TCP retransmission"
    else if same wire-side ingress receives repeated frames
            + independent switch/loop/replication evidence:
        classify as "possible real network duplication"
    else if proxy has created a new TCP connection or app retried:
        classify as "separate transport/application attempt"
    else:
        classify as "unresolved; collect targeted evidence"
retain raw records, interface metadata, scope and confidence
~~~

Đây **không phải** script tự động xóa trùng. Nếu không có wire-side capture hoặc capture ở điểm ấy bị drop, kết luận “chỉ có một TX” phải để mức **chưa xác minh**.

### 13.4. Đừng dùng một ngưỡng millisecond cố định

Cùng packet đi qua hai hooks có thể cách nhau vài microseconds đến nhiều milliseconds nếu có queue/virtual switch scheduling. TCP fast retransmission cũng có thể xảy ra rất nhanh trong môi trường có duplicate ACKs. Vì thế quy tắc “hai packets cùng seq trong dưới 1 ms đều là duplicate capture” là **không an toàn**. Thời gian chỉ có ích khi đi cùng topology, ACK/SACK và điểm quan sát.

## 14. NAT, proxy và tunnel: ba kiểu biến đổi khác nhau

### 14.1. NAT: vẫn một transport flow, 5-tuple thay

~~~text
Original:
  TCP 10.40.1.10:51024 -> 203.0.113.30:443
Translated:
  TCP 198.51.100.20:42011 -> 203.0.113.30:443
~~~

Nếu NAT log chứng minh mapping và timestamp khớp, hai record có thể biểu diễn **một packet qua hai điểm**. IP source, source port, checksum và MAC sẽ đổi; exact byte hashing sẽ không match.

**Không dùng** “5-tuple khác nhau” như bằng chứng kết nối mới khi biết có translation. Ngược lại, đừng ghép hai flows khác nhau chỉ vì có cùng TCP seq: hàng nghìn clients có thể cùng gọi `203.0.113.30:443`.

### 14.2. Full proxy: hai TCP connections thật

~~~text
Client -> Proxy:
  198.51.100.25:53111 -> 203.0.113.30:443 TCP A

Proxy -> Backend:
  10.40.1.10:46000 -> 10.40.2.21:8443 TCP B
~~~

TCP A và TCP B có handshake, sequence/ACK space, TLS session, buffering và lifetime **riêng**. Không được dedup packet của hai streams theo payload length hoặc HTTP path. Để ghép một **logical HTTP request** qua proxy, dùng request/trace ID, proxy upstream log và application handler logs.

Một proxy còn có thể **retry upstream**, khiến **một downstream request thành hai upstream requests thật**. Đây là vấn đề ứng dụng/retry/idempotency, khác multi-interface duplicate.

### 14.3. Tunnel: inner/outer, một datagram đóng gói

~~~text
Inner:
  10.40.1.10:51024 -> 10.40.2.21:8443 TCP seq=8001

Outer:
  192.0.2.10:53421 -> 192.0.2.11:4789 UDP VXLAN
  Inner frame/IP/TCP carried inside
~~~

Một frame outer chứa inner frame **không phải hai packets ứng dụng**. Nếu underlay sử dụng offload hoặc IP fragmentation, quan hệ records có thể **không 1:1**. Ghép bằng tunnel context, packet timing, inner payload khi decoder/điểm capture cho phép.

### 14.4. TCP over TLS và QUIC làm fingerprint khó hơn

TLS mã hóa HTTP contents; packet ciphertext ở client→proxy và proxy→backend có thể khác hoàn toàn vì proxy re-encrypt. QUIC dùng UDP, có packet numbers và connection IDs với các mức mã hóa/rotation khác TCP; không được nhóm bằng TCP sequence. Muốn xác minh **request lặp qua HTTPS/gRPC/QUIC**, dùng **endpoint logs, trace ID, gRPC status và QUIC qlog/connection metadata** theo quyền.

## 15. Kubernetes CNI/eBPF: đặt đúng điểm nhìn

### 15.1. Pod-to-pod cùng node

Một flow giữa hai pods trên cùng node có thể được chuyển trong veth/bridge/eBPF datapath mà **không đi ra NIC vật lý**. Nếu capture tại pod A, pod B và bridge có ba record nhưng NIC không thấy, điều này có thể đúng thiết kế. Không tuyên bố “NIC mất packets”.

### 15.2. Cross-node overlay

~~~mermaid
flowchart LR
    P1["Pod A eth0<br/>inner TCP"] --> V1["Node A veth/CNI"]
    V1 --> O1["Node A NIC<br/>outer VXLAN UDP"]
    O1 --> O2["Node B NIC<br/>outer VXLAN UDP"]
    O2 --> V2["Node B veth/CNI"]
    V2 --> P2["Pod B eth0<br/>inner TCP"]
~~~

Các điểm có thể cùng ghi một logical packet qua các representations khác nhau. Filter `tcp port 8443` ở pod có thể match inner; ở NIC underlay chỉ có outer `udp port 4789`. Để tránh false negative, chọn filter theo **outer/inner** ở từng interface.

### 15.3. eBPF and offload làm thiếu hoặc lặp record

Một số CNI dùng eBPF/XDP/TC redirects hoặc NIC hardware offload; packet có thể đi qua các hooks khác với Linux bridge mặc định. `tcpdump` ở một interface có thể không thấy toàn bộ traffic offload hoặc thấy record trước/after translation khác nhau. Đối chứng với **CNI flow telemetry, counters, pod ingress logs và đúng hook** theo cấu hình thực tế.

Không suy “packet bị drop” khi packet không xuất hiện ở một hook mà datapath có thể bypass. Cũng không mặc định một CNI nhất định **luôn** ghi duplicate; chỉ kết luận từ topology thực.

### 15.4. Pod restart làm ifindex và veth thay đổi

`eth0` trong hai namespaces khác nhau không phải cùng interface. Veth name và ifindex có thể đổi sau pod restart hoặc redeploy. Ghi **node, namespace, pod UID, container ID theo quyền, veth mapping và capture timestamp**. Một capture hôm trước không tự cùng interface với hôm nay chỉ vì tên hiển thị giống nhau.

### 15.5. Sidecar, loopback và request-level retry

Service mesh có thể terminate mTLS ở sidecar, rồi kết nối app qua loopback. Hai streams TCP là **hai connections thật**; mỗi stream lại có thể bị nhìn nhiều lần qua hooks. Khi ứng dụng báo “gửi hai lần”, cần **tách hiện tượng packet-record duplicate khỏi upstream RPC retry**. Không dùng phép dedup pcap để che một retry thực làm thay đổi nghiệp vụ.

## 16. Windows, Hyper-V, WSL2 và multi-adapter capture

Hiện tượng nhiều điểm quan sát cũng có trên Windows:

- Hyper-V vSwitch và `vEthernet` adapters;
- VM virtual NIC và physical NIC;
- Windows NAT/host networking, WSL2 theo chế độ mạng đang dùng;
- VPN virtual adapter (inner IP) và physical NIC (outer tunnel);
- Npcap/driver hook cùng traffic được trình bày qua nhiều adapters;
- Một proxy hoặc NAT thật làm IP/port đổi giữa hai điểm.

### 16.1. Xem adapter trước khi capture

PowerShell chỉ đọc:

~~~powershell
Get-NetAdapter |
  Select-Object Name, InterfaceDescription, InterfaceIndex, Status

Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, InterfaceIndex

Get-NetRoute |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric
~~~

Những lệnh này giúp lập bản đồ adapter **trong OS hiện tại**, không tự mô tả toàn bộ đường của VM hoặc mọi network compartment. Khi cần Hyper-V/WSL2 topology, xem cấu hình và logs bằng quyền quản trị phù hợp.

### 16.2. Một client VPN nhìn hai representations

~~~text
VPN adapter:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP inner

Physical Wi-Fi:
  198.51.100.25:61000 -> 192.0.2.100:51820 UDP tunnel outer
~~~

Đó là **inner TCP và outer UDP**, không phải hai TCP requests hay duplicate network packets. Nếu Npcap ghi cả hai adapters vào một pcapng, interface IDs và link types giúp nhận đúng tầng.

### 16.3. Kiểm tra capture correctness

Npcap/WinPcap, VPN drivers hoặc vSwitch có thể khác nhau về metadata, direction, offload và dropped packet counters. Không mặc định mọi adapter cho cùng một record format; xem Capture File Properties, adapter identity và source of timestamps. Không capture tất cả adapters không giới hạn trên máy người dùng.

## 17. Chất lượng dữ liệu, clock, SPAN bandwidth và snaplen

### 17.1. Timestamp gần nhau không tự là một packet

Cùng một burst TCP có thể phát nhiều segments trong vài microseconds. Ngược lại, cùng packet được mirror qua ERSPAN/remote analyzer có thể có record timestamp cách nhau vài milliseconds vì buffering/transport. Timestamp của capture host và timestamp phần cứng có thể có nguồn khác nhau.

Khi ghép captures từ hai máy, ghi **timezone, NTP/PTP status, clock offset, timestamp resolution và capture start/stop**. Không nói packet đi ngược thời gian chỉ vì đồng hồ A nhanh hơn B.

### 17.2. Capture loss khác network loss

Cuối capture có thể xuất hiện:

~~~text
15400 packets captured
15800 packets received by filter
400 packets dropped by kernel
~~~

Con số và định nghĩa cụ thể phụ thuộc OS/libpcap/kernel. **Dropped by kernel** nói về sự thiếu trong **đường capture**, không chứng minh 400 packets rơi trên production network. Nếu capture drop đáng kể, không dùng “B không thấy packet” làm bằng chứng firewall chặn.

SPAN mirror oversubscription, analyzer CPU/disk chậm, filter quá rộng hoặc driver drops đều gây các khoảng trống giả.

### 17.3. Snaplen không đồng nhất

~~~text
Capture A: snaplen 96 B, captured 96 B, original packet 1514 B
Capture B: snaplen 256 B, captured 256 B, original packet 1514 B
Capture C: full-length capture
~~~

Cùng packet qua nhiều points có thể tạo hashes khác nhau. Ngược lại, hai packets khác nhau nhưng 96 byte đầu giống nhau có thể có hash prefix giống. Khi so, kiểm tra **captured length vs original/on-wire length**, link-layer type và padding.

### 17.4. Mirror/capture direction ảnh hưởng kết luận

Nếu SPAN chỉ mirror **ingress**, nó không bảo đảm bạn thấy packet egress; nếu mirror cả hai hướng, có thể trùng records. Với một TAP hai outputs, phải biết output nào thuộc chiều nào. **Không thấy packet ở monitor chưa chắc switch không forward** nếu mirror không bao phủ cổng/chiều đó.

### 17.5. Kích thước packet qua offload

Một record GSO lớn ở host có thể tương ứng nhiều frames ở NIC. Nếu đối chiếu chỉ theo packet count, bạn có thể thấy nhiều records wire-side hơn host-side và gọi “duplication” sai. Chuẩn hóa **TCP byte ranges và actual wire packets** thay vì đòi quan hệ 1:1 khi segmentation diễn ra giữa hai points.

## 18. Tám tình huống phân tích có đối chứng

### Tình huống A — `-i any` đếm ba lần

**Triệu chứng:** Node có 30.000 records/s trên `any`, NIC egress chỉ 10.000 packet/s.

**Bằng chứng:** records cùng TCP seq range lần lượt ở `vethXYZ`, `br0`, `eth0` trong vài chục microseconds; NIC wire-side chỉ thấy một frame/segment tương ứng mỗi nhóm, không có TCP retry evidence.

**Kết luận:** **multi-interface observation duplicate**. Để báo packet rate trên NIC, dùng `eth0`/port counters, không tổng `any`. Không tăng bandwidth vì số đếm không đúng ranh giới.

### Tình huống B — Wireshark tô đỏ retransmission ảo

**Triệu chứng:** Trong file pcapng đa giao diện có hàng trăm nhãn `TCP Retransmission`, nhưng RTT/throughput và TCP sender retransmission telemetry bình thường.

**Bằng chứng:** mỗi cặp records cùng seq ở `veth RX` và `bridge TX` cách nhau ~20 µs; bản capture một interface không có hai TX tương ứng.

**Kết luận:** heuristic có thể bị **multi-hook observations** làm sai. Không báo loss rate dựa trên tỉ lệ frames tô đỏ. Giữ file raw và phân tích lại theo interface.

### Tình huống C — Một retransmission thật, mỗi lần được ghi ba bản

**Triệu chứng:** Có sáu records cùng seq/len.

**Bằng chứng:** ba records xuất hiện tại veth/bridge/NIC lúc 14:00:00.100; ba records tương tự lúc 14:00:00.350; NIC TX kiểm chứng **hai transmissions** và TCP ACK/SACK phù hợp retransmission.

**Kết luận:** một bản gốc + một retransmission thật, **mỗi lần đi qua ba điểm quan sát**. Không nói năm retransmissions, cũng không xóa cả nhóm thành một packet.

### Tình huống D — SPAN mirror hai phía switch

**Triệu chứng:** Analyzer thấy hai Ethernet frames giống nhau dù client/server không có duplicate responses.

**Bằng chứng:** SPAN mirror **ingress port A** và **egress port B**, cả hai cùng một forwarding path; port B counter chỉ một egress frame.

**Kết luận:** duplicate **bản sao giám sát**, không phải L2 duplication trên port B. Sửa labeling/config của capture nếu cần bằng change control, không can thiệp traffic data plane.

### Tình huống E — NAT đổi 5-tuple, bị coi là connection mới

**Triệu chứng:** Pod pcap ghi `10.40.1.10:51024`; WAN pcap ghi `198.51.100.20:42011` cùng đích/seq/time; báo cáo gọi hai TCP connections.

**Bằng chứng:** NAT mapping log ghép hai tuples vào cùng flow.

**Kết luận:** một TCP connection **được quan sát trước/sau SNAT**. Không cộng hai flows thành gấp đôi connection count của client, nhưng bytes trên hai links thực sự là traffic của từng link, phải báo rõ phạm vi.

### Tình huống F — Full proxy tạo hai connections thật

**Triệu chứng:** Cùng logical request có client→proxy TCP A và proxy→backend TCP B.

**Bằng chứng:** hai handshakes, sequence spaces và TLS sessions khác; proxy log nối chúng bằng request ID.

**Kết luận:** không được dedup TCP A và B như một packet. Nếu backend xử lý hai lần, điều tra **proxy upstream retries hoặc application retries** bằng request/idempotency IDs.

### Tình huống G — Wi-Fi retransmission không hiện ở TCP capture

**Triệu chứng:** RTT/latency trên Wi-Fi dao động, TCP pcap ít retransmission, nhưng AP báo retries cao.

**Bằng chứng:** monitor-mode capture đúng radio channel có `802.11 Retry` và sequence control lặp, IP-layer receiver chỉ nhìn dữ liệu sau link retries.

**Kết luận:** **L2 retransmissions thật**, không tương đương duplicate HTTP request hay TCP retransmission. Kiểm tra RF/interference/AP metrics đúng phạm vi.

### Tình huống H — Loop L2 thật, không được gạt đi là artefact

**Triệu chứng:** nhiều hosts cùng lỗi, broadcast packets/s tăng, switch ghi MAC flapping và STP changes.

**Bằng chứng:** một wire-side ingress nhận nhiều frames giống từ cùng hướng; repeated frames vẫn tồn tại khi không gộp multi-interface captures.

**Kết luận:** nghi **real network replication/loop**. Escalate theo quy trình vận hành switch; không coi mọi duplicate là vô hại và không tự tắt STP.

## 19. Tám bài tập có hướng giải

### Bài tập 1 — Một lần phát, ba records?

~~~text
14:00:00.100001  veth0 OUT  seq=5001 len=1400
14:00:00.100012  br0   IN   seq=5001 len=1400
14:00:00.100024  eth0  OUT  seq=5001 len=1400
Wire-side eth0: one corresponding transmission
~~~

**Yêu cầu:** phân loại và nêu hạn chế.

**Gợi ý:** có bằng chứng phù hợp **một transmission được ghi ba lần ở nhiều interface**. Nếu wire-side capture có drops hoặc không đúng flow, mức chắc chắn giảm. Timestamp một mình không đủ; phải có topology và capture quality.

### Bài tập 2 — Sáu records, hai transmissions

~~~text
t=0.100: veth0, br0, eth0, seq=9001 len=1460
t=0.380: veth0, br0, eth0, seq=9001 len=1460
NIC TX confirms two transmissions and ACK had not arrived
~~~

**Yêu cầu:** xác định số transmissions và số retries.

**Gợi ý:** có **hai TX thật** qua NIC; đây là ứng viên **một original và một TCP retransmission** nếu ACK/timer phù hợp. Mỗi lần phát được ghi tại ba hooks. Không báo “5 retransmissions”.

### Bài tập 3 — pcapng interface ID không phải ifindex

Trong file: `interface_id=0` là veth, `interface_id=1` là bridge. Linux hiện có `ifindex=102` cho veth và `ifindex=7` cho bridge.

**Hỏi:** vì sao không khớp? Cần lưu gì?

**Gợi ý:** pcapng ID là index cục bộ **trong file**, ifindex là index kernel **theo namespace**. Ghi capture host, namespace/pod UID, interface name, ifindex, file interface ID, link type và thời điểm.

### Bài tập 4 — Hash khác qua NAT

~~~text
Inside:  10.40.1.10:51024 -> 203.0.113.30:443 TCP seq 8001
Outside: 198.51.100.20:42011 -> 203.0.113.30:443 TCP seq 8001
NAT logs map inside to outside
~~~

**Hỏi:** exact hashes khác có loại trừ cùng packet không?

**Gợi ý:** **không**: NAT sửa IP/port/checksum. Dùng mapping, timestamp/flow và sender-side evidence. Không lấy seq giống làm bằng chứng duy nhất nếu thiếu NAT mapping.

### Bài tập 5 — Bắt sai layer VXLAN

Pod gửi inner TCP đến `10.40.2.21:8443` qua VXLAN. Node physical NIC thấy outer UDP/4789 đến VTEP.

**Hỏi:** filter `tcp port 8443` ở NIC có thể cho kết quả gì? Nên bắt ở đâu?

**Gợi ý:** có thể không match vì NIC thấy **outer UDP**. Bắt inner ở pod/veth/VXLAN logic interface, bắt outer ở NIC bằng tunnel endpoints/UDP port, rồi nối bằng encapsulation context và timestamp.

### Bài tập 6 — SPAN double bytes

Switch mirror ingress A và egress B vào một monitor, với một frame khoảng 1.500 byte đi A→B một lần. Analyzer thu hai copies.

**Hỏi:** egress B truyền 3.000 byte hay ~1.500 byte?

**Gợi ý:** **~1.500 byte trên B** cho một frame; monitor thu hai observation copies ~3.000 byte tổng. Chọn đơn vị/điểm đo đúng, so port counters và SPAN source settings.

### Bài tập 7 — Có nên lọc bỏ toàn bộ `tcp.analysis.retransmission`?

Trace đa giao diện có 30% frames mang nhãn retransmission.

**Hỏi:** nêu ba rủi ro và bước tiếp theo.

**Gợi ý:** (1) xóa retransmission thật; (2) vẫn giữ duplicate records không được gắn nhãn; (3) nhãn có thể lệch vì missing packets/offload/reorder. Trước hết tách interface, kiểm sender wire-side TX và TCP ACK/SACK, đo capture drops, rồi mới tính metric.

### Bài tập 8 — “Ứng dụng gửi gấp đôi request” sau đổi CNI

Ticket: Product team thấy hai order IDs trong một số phiên; file `-i any` có 3 records/packet sau khi đổi CNI.

**Yêu cầu:** thiết kế kế hoạch ít nhất tám bước, chưa thay cấu hình.

**Hướng giải:**

1. Ghi timestamp, source, destination, request/order IDs và mức ảnh hưởng.
2. Xác minh **hai transactions nghiệp vụ thực** hay chỉ ba records trong pcap qua app/DB audit theo quyền.
3. Đọc file metadata: pcapng, interface IDs, link type, snaplen, drops.
4. Vẽ path pod→veth→CNI/bridge/eBPF→NIC→ingress/backend, gồm sidecar/proxy.
5. Chọn một flow, so seq/ack/len và timing trên các interfaces.
6. Bắt giới hạn tại **một egress wire-side** để biết số transmissions thật.
7. Đối chiếu NAT maps, proxy upstream retry, gRPC/HTTP retry attempts và idempotency keys.
8. Phân biệt H1 observation duplicate với H2 application/proxy retry hoặc data-plane duplicate.
9. Kiểm tra capture completeness, offload, clock, switch counters.
10. Chỉ đề xuất sửa tầng đã được chứng minh, có approval, rollback và đo lại transaction outcomes.

## 20. Mẫu báo cáo xác minh bản ghi lặp

~~~text
Mã sự cố, thời điểm, timezone, mức ảnh hưởng:
URL/hostname, DNS A/AAAA, protocol, actual destination:
Client source IP:port, network/VPN/proxy, request ID:
Capture host/node/VM/pod namespace và OS/kernel:
Capture tools/versions; pcap hay pcapng, link-layer type:
Interface names, ifindex, pcapng interface_ids, direction:
Topology veth/bridge/CNI/bond/VLAN/tunnel/NAT/SPAN:
Original 5-tuple, translated tuple, tunnel outer tuple:
Capture BPF/display filters, snaplen, duration, packet cap:
Capture received/dropped, mirror bandwidth, clock offset:
Record numbers, timestamps và seq ranges nghi duplicate:
TCP ACK/SACK/flags, payload lengths, IP ID/TTL khi hữu ích:
Link-layer MAC/VLAN và các transformations mong đợi:
GSO/TSO/GRO/LRO/checksum offload có ảnh hưởng không?:
Per-interface records count và direction:
Một wire-side capture cho thấy bao nhiêu TX/RX thật?:
NIC/switch counters, STP/MAC logs, retry/loss telemetry:
Proxy/application logs, trace IDs, retry attempts:
Quan sát đã xác minh:
H1 multi-interface/mirror duplicate: bằng chứng:
H2 TCP retransmission/real packet duplication: bằng chứng:
H3 proxy/app retry: bằng chứng:
Những field thiếu và giới hạn kết luận:
Packet/bytes/request metrics trước/sau chọn điểm chuẩn:
Phép thử tiếp theo, người có quyền, rollback:
Nơi lưu raw captures, retention, privacy/access controls:
~~~

Không viết “50% duplicate” mà không định nghĩa **50% của gì**: toàn bộ frame records trong pcapng, packet records của một interface, actual on-wire transmissions, TCP retransmitted segments hay application requests. Mẫu số và điểm quan sát là một phần của kết luận.

## 21. Những ngộ nhận dễ dẫn đến sửa sai

| Ngộ nhận | Vì sao sai | Cách kiểm chứng |
| --- | --- | --- |
| “Cùng TCP seq nghĩa packet bị gửi hai lần.” | Có thể cùng packet qua hai hooks | Interface/direction, wire-side TX |
| “Hai dòng sát nhau dưới 1 ms luôn là duplicate capture.” | Packet burst và mirror delay cũng gần nhau | Topology, ACK/timer, capture quality |
| “`-i any` là tất cả packet phát ra NIC.” | Tổng hợp nhiều interfaces trong một namespace | NIC egress counter/capture |
| “pcapng interface ID là Linux ifindex.” | Hai không gian ID khác nhau | File interface mapping + `ip link` |
| “Exact hash khác thì chắc chắn khác packet.” | NAT/TTL/VLAN/encapsulation đổi bytes | Translation mapping và path |
| “Exact hash giống thì chắc chắn cùng observation.” | Hai transmissions thật có thể giống bytes | Một wire-side direction, timestamps/ACK |
| “Wireshark red Retransmission là packet loss.” | Chỉ là heuristic, multi-interface gây nhiễu | Phân tích một interface, TCP telemetry |
| “Three records là three HTTP requests.” | Packet hook count không bằng request count | Access logs, trace/attempt IDs |
| “Gộp pcap rồi tự động xóa trùng sẽ an toàn.” | Có thể xóa evidence retransmissions/loops | Giữ raw, phân loại trước |
| “SPAN cho hai copies nghĩa switch gửi hai lần.” | Mirror ingress+egress | SPAN settings và port counters |
| “Promiscuous mode nhìn hết traffic switch.” | Switch forward theo port/VLAN | SPAN/TAP hợp lệ |
| “Không thấy packet ở NIC là CNI drop.” | Same-node forwarding có thể không qua NIC | Topology pod/veth/bridge/eBPF |
| “Hai TCP streams qua full proxy là duplicated packet.” | Proxy tạo connection mới thật | Upstream logs/request ID |
| “Outer UDP tunnel và inner TCP là hai requests.” | Encapsulation của cùng dữ liệu | Inner/outer decode, endpoints |
| “Checksum bad trong host pcap là data corruption.” | Checksum offload | Wire-side capture/NIC counters |
| “GSO record 16 KiB nghĩa giant frame được phát trên wire.” | NIC segmentation sau hook | SPAN/TAP và MTU |
| “Capture dropped by kernel là network packet loss.” | Drop trong pipeline thu gói | Capture capacity vs network counters |
| “Một capture không thấy packet nghĩa firewall drop.” | Filter/interface/clock/mirror/namespace có thể sai | Hai điểm + drop counters + logs |
| “Bật nhiều interfaces càng có dữ liệu chính xác.” | Có thể tạo duplicate/overhead/lost metadata | Chọn points theo giả thuyết |
| “Một lần dedup giải quyết cả retransmission và app retries.” | Ba tầng khác nhau | TCP telemetry và application traces |

## 22. Tổng kết và checklist vận hành

Trước khi kết luận bản ghi lặp là lỗi mạng, tự trả lời:

- Bạn đang đếm **capture records**, **on-wire transmissions**, **TCP retransmissions** hay **logical application requests**?
- Mỗi record đến từ interface/namespace/capture hook nào? Có pcapng interface ID, SLL2 ifindex hoặc mapping đáng tin không?
- Đường thực của packet có đi qua **veth, bridge, VLAN, bond, tunnel, CNI, NAT, proxy** và các SPAN/TAP sources đã cấu hình không?
- Có transformation khiến **5-tuple, MAC/VLAN, TTL, checksum, encapsulation, packet size** đổi không?
- TCP sequence range giống nhau xảy ra tại **hai interfaces kế tiếp** hay **hai lần TX thật trên một wire-side egress**?
- Có ACK/SACK/timer, switch counters/STP logs hoặc application retry metadata xác minh nguyên nhân không?
- Capture có đủ độ tin cậy về filter, snaplen, clock, dropped packets, mirror bandwidth và offload không?
- Raw capture đã được giữ nguyên và có thể kiểm chứng lại không?
- Có thể thiết kế một phép thử **một interface + một đối chứng độc lập** trước khi chạm cấu hình không?

**Nguyên tắc cuối:** *một packet có thể tạo nhiều bản ghi chỉ vì được quan sát nhiều lần*, trong khi *một TCP retransmission thật có thể lại tạo nhiều bản ghi ở nhiều hooks*. Phân biệt **số lần quan sát** với **số lần truyền** bằng đúng điểm capture, metadata, TCP sequence/ACK, topology và counters/log, rồi mới khoanh vùng nguyên nhân và đề xuất thay đổi.

