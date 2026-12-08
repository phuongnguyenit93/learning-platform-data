# Đo tốc độ tạo kết nối và phân bố cổng trước khi đề xuất điều chỉnh

## 1. Tình huống mở đầu: “NAT hết cổng” có phải kết luận đúng?

Một cụm ứng dụng ở mạng nội bộ gọi API bên ngoài qua một egress NAT chung. Trong giờ cao điểm, các request mới đôi lúc bị timeout, nhưng các kết nối TCP đã thiết lập vẫn trao đổi dữ liệu. Dashboard cho biết **số kết nối mới tăng mạnh** sau một đợt retry, đồng thời bảng conntrack trên firewall có hàng chục nghìn entry.

Hai đề xuất thường xuất hiện:

- Tăng ngay `nf_conntrack_max` hoặc timeout trên thiết bị.
- Mở rộng dải ephemeral port của các máy ứng dụng hoặc bổ sung IP NAT.

**Chưa có phép đo nào ở trên đủ để chọn một trong hai.** Có thể bảng conntrack đã đạt giới hạn toàn cục; có thể chỉ một **đích IP:port** tiêu thụ quá nhiều cổng NAT trên một IP egress; có thể một ứng dụng cạn **cổng nguồn cục bộ**; hoặc lỗi thực ở TCP SYN, firewall policy, server accept queue, DNS hay TLS. Thậm chí hàng chục nghìn entry là mức bình thường nếu chúng còn hoạt động và hạn mức hệ thống đủ lớn.

Bài thuộc chương **NAT và conntrack** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn chẩn đoán từ triệu chứng, phạm vi ảnh hưởng và số đo DNS/IP/routing/TCP/TLS/HTTP; dùng công cụ, log và flow counters để **xác minh trước khi thay đổi cấu hình theo phỏng đoán**.

### Sau bài học, bạn sẽ làm được gì?

1. Phân biệt **connection attempt rate**, **new conntrack flow rate**, **concurrent entries**, **connection lifetime** và **NAT port occupancy**.
2. Giải thích NAT mapping theo **5-tuple** và vì sao giới hạn cổng phụ thuộc địa chỉ IP egress, protocol, đích, triển khai và chính sách.
3. Thu và đọc số liệu Linux `ss`, `conntrack`, `nf_conntrack_count/max`, thống kê `insert_failed/drop`, log firewall/NAT và packet capture.
4. Tính tốc độ tạo kết nối bằng **hiệu số đếm trên cửa sổ thời gian**, tránh nhầm TCP SYN retransmission với kết nối mới.
5. Phân bố mức sử dụng cổng theo **egress IP, destination IP:port, protocol, thời gian và nhóm client**, không chỉ nhìn một tổng.
6. Đề xuất các giải pháp **giảm connection churn, reuse/pooling, chỉnh traffic/retry, tăng NAT capacity hoặc thay policy** dựa trên bằng chứng và giới hạn rủi ro.
7. Lập một báo cáo có thể bàn giao cho nhóm mạng/ứng dụng mà không làm nhiễu hệ thống sản xuất.

> **Dữ liệu minh họa:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các dải dành cho tài liệu. Những lệnh bên dưới chỉ được dùng tại thiết bị bạn có quyền quản trị. Không chạy stress test, xóa bảng conntrack, đổi timeout hoặc mở thêm SNAT ngẫu nhiên trên production chỉ để kiểm tra giả thuyết.

## 2. Năm thước đo phải tách riêng

| Đại lượng | Đơn vị | Nó trả lời điều gì? | Nó **không** trả lời điều gì? |
| --- | --- | --- | --- |
| **Connection attempt rate** | Lần thử/s | Ứng dụng cố mở bao nhiêu kết nối mới? | Bao nhiêu lần thật sự hoàn tất TCP/được NAT cấp mapping |
| **New tracked-flow rate** | Flow/s | Thiết bị quan sát tạo bao nhiêu entry conntrack mới? | Bao nhiêu HTTP request được xử lý; mỗi entry có được NAT translation không |
| **Conntrack occupancy** | Entry tại thời điểm đo | Có bao nhiêu flow đang được stateful tracking ghi nhận? | Số cổng SNAT riêng đang bận; số TCP socket `ESTABLISHED` |
| **NAT mapped-port occupancy** | Cổng/tuple đang dùng | Egress IP và tập đích cụ thể đang dùng bao nhiêu source port chuyển đổi? | Bảng conntrack đã đầy toàn cục hay chưa |
| **Connection/entry lifetime** | Giây | Mỗi connection/mapping chiếm tài nguyên bao lâu? | Nguyên nhân chính xác một lần SYN timeout |

Một chỉ số bổ sung là **TCP established rate**: số kết nối đã hoàn thành bắt tay TCP mỗi giây. Nó khác **attempt rate** (client thử mở) và khác **tracked-flow creation rate** (thiết bị tạo state khi thấy lưu lượng đầu). Các gói SYN bị retransmit có thể làm số packet SYN tăng nhưng không tương ứng số flow mới.

### 2.1. Ba câu hỏi khác nhau khi cùng thấy timeout

1. **Client có cổng nguồn cục bộ để mở socket không?** Nếu không, lỗi có thể xảy ra trước khi SYN rời host.
2. **Egress NAT có thể tạo translation phù hợp cho flow mới không?** Nếu không, có thể SYN đến NAT nhưng không có SYN sau NAT hoặc có drop/reject theo nền tảng.
3. **Mạng và đích có hoàn thành TCP handshake/TLS/HTTP không?** Nếu conntrack/NAT mapping được tạo thành công nhưng SYN-ACK không về, lỗi có thể nằm **sau NAT hoặc trên đường trả về**, không phải hết cổng.

Ghi nhận đúng một tầng giúp tránh chữa timeout bằng cách tăng kích thước bảng state khi vấn đề thực sự là IP routing hoặc ứng dụng.

### 2.2. Số HTTP request không bằng số TCP connection

Một ứng dụng có thể gửi **1.000 HTTP/1.1 request trên vài kết nối keep-alive**, hoặc nhiều HTTP/2/gRPC request đồng thời trên một TCP connection. Ngược lại, ứng dụng cấu hình sai pool có thể tạo **một TCP connection mới cho mỗi request**. Nếu server dùng HTTP/3/QUIC trên UDP, khái niệm connection ở tầng transport/conntrack còn khác.

Vì vậy số access-log request/s **không dùng thay** tốc độ tạo connection/s, dù có thể giúp giải thích tại sao connection churn tăng.

## 3. Conntrack và NAT mapping thực sự ghi nhận gì?

### 3.1. Flow và 5-tuple

Một TCP/UDP flow thường được phân biệt bởi:

\[
(\text{protocol},\ \text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port})
\]

Ngoài 5-tuple, hệ thống thực tế có thể dùng thêm **network namespace, conntrack zone, VRF/interface, policy context** hoặc metadata khác. Đừng mô hình hóa mọi sản phẩm NAT như một bảng duy nhất có quy tắc giống nhau.

Ví dụ máy trong LAN mở TCP:

~~~text
Original:
  TCP 10.20.1.12:55012 -> 203.0.113.30:443

Egress SNAT:
  TCP 198.51.100.20:41880 -> 203.0.113.30:443

Reply:
  TCP 203.0.113.30:443 -> 198.51.100.20:41880

Sau reverse NAT, về client:
  TCP 203.0.113.30:443 -> 10.20.1.12:55012
~~~

Ở đây **source port 55012** của socket client không nhất thiết được giữ nguyên ở Internet; thiết bị NAT đã gán **mapped source port 41880** cho chặng egress. Khi điều tra “hết cổng”, cần phân biệt hai tập cổng này.

### 3.2. Sơ đồ hai không gian cổng

~~~mermaid
flowchart LR
    A["Client A<br/>10.20.1.12:55012"] --> N["NAT egress<br/>198.51.100.20"]
    B["Client B<br/>10.20.1.13:55012"] --> N
    N -->|"mapped sport=41880"| S["API<br/>203.0.113.30:443"]
    N -->|"mapped sport=41881"| S
    S -.->|"reply tới mapped sport"| N
    N -.->|"reverse NAT theo state"| A
    N -.->|"reverse NAT theo state"| B
~~~

Hai máy nội bộ có thể cùng dùng source port `55012`. NAT phải tạo translation không nhập nhằng trên đường ra/về; nó có thể chọn các mapped port khác nhau khi hai flow cùng đích. **Một con số “cổng đang sử dụng” không có nghĩa nếu không nêu egress IP, đích, giao thức và thời điểm.**

### 3.3. Tại sao một port có thể dùng lại cho các đích khác nhau?

Với TCP, tính duy nhất của một connection thường được xác định bằng **5-tuple**, không chỉ source port đơn lẻ. Tùy implementation và policy, NAT có thể sử dụng cùng mapped source port cho các flow có **destination IP:port khác nhau** mà return traffic vẫn phân biệt được.

Ví dụ mang tính khả năng:

~~~text
198.51.100.20:41001 -> 203.0.113.30:443   (TCP)
198.51.100.20:41001 -> 203.0.113.40:443   (TCP)
~~~

Hai flow có đích khác nhau, nên không nhất thiết xung đột trên 5-tuple. **Không phải mọi NAT đều cho phép reuse như vậy**: port allocation policy, endpoint-independent mapping, port preservation, filtering, port blocks và hạn mức riêng có thể thay đổi hành vi. Do đó tổng số connection ở mọi đích **không thể tự chia cho “65 nghìn cổng” rồi kết luận NAT đã đầy**.

### 3.4. Conntrack không phải đồng nghĩa NAT

Linux conntrack có thể theo dõi **cả traffic không cần NAT** để phục vụ firewall stateful. Bảng có entry TCP, UDP và nhiều protocol khác; các flow có thể ở các trạng thái khác nhau. `nf_conntrack_count` tính **số entry được tracking** trong phạm vi kernel/netns tương ứng, **không phải** số mapped source port SNAT còn được dùng.

Một firewall có thể gặp **conntrack table full** dù nhiều connection đi đến các đích khác nhau và chưa hề hết cổng của một đích cụ thể. Ngược lại, một NAT có thể cạn khả năng cấp port cho một target dù bảng tracking toàn cục còn rất nhiều chỗ.

## 4. Tốc độ mở kết nối, số entry và thời gian tồn tại liên hệ thế nào?

### 4.1. Số flow đồng thời phụ thuộc rate và lifetime

Khi lưu lượng tương đối ổn định và việc đo cùng một tập flow, quy tắc gần đúng theo Little's Law:

\[
N \approx \lambda \times W
\]

Trong đó:

- \(N\): số flow/entry hiện tồn tại trung bình trong tập đang xét.
- \(\lambda\): tốc độ flow mới trung bình (flow/giây).
- \(W\): thời gian mỗi flow chiếm state trung bình (giây).

Ví dụ, nếu một nhóm client tạo **400 flow/s** và mỗi entry còn tồn tại trung bình **100 giây**, số entry trung bình do nhóm này tạo ra khoảng:

\[
400 \times 100 = 40\,000\ \text{entry}
\]

Đây là phép **ước lượng công suất**, không phải công thức chính xác cho mọi đợt burst. Nó đòi giả định tương đối ổn định, population nhất quán, không bị rơi sự kiện và hiểu đúng lúc entry được tạo/xóa. Mỗi protocol/TCP state có timeout khác; NAT có thể giữ mapping sau khi socket client đã đóng.

### 4.2. Peak rate mới là nơi nguy cơ xuất hiện

Giả sử:

| Khoảng thời gian | New flow/s | Lifetime trung bình | Ước tính entry |
| --- | ---: | ---: | ---: |
| Giờ thấp điểm | 120 | 80 s | 9.600 |
| Thời gian bình thường | 400 | 80 s | 32.000 |
| Retry storm | 800 | 80 s | 64.000 |

Chỉ nhìn trung bình ngày 400/s dễ bỏ lỡ cửa sổ **800/s**. Mặt khác, các entry đang có trước burst chưa biến mất ngay, nên đỉnh thực tế có thể khác \(800 \times 80\). Phải thu **chuỗi theo thời gian**, không thay thế peak bằng một phép nhân.

### 4.3. Phân biệt tạo mới với retransmission

Một SYN mất phản hồi có thể được TCP stack gửi lại nhiều lần nhưng vẫn là **một connection attempt** nếu giữ cùng local socket/5-tuple. Một ứng dụng retry bằng cách tạo socket mới có thể tăng **new connection attempts**. Nếu chỉ đếm packet `SYN=1, ACK=0`, không loại SYN retransmission, bạn có thể **thổi phồng tốc độ tạo connection**.

Để đo chính xác hơn, kết hợp:

- Sự kiện tạo state `NEW` ở NAT/conntrack khi có;
- Client socket/connect telemetry và logs về lần mở mới;
- Flow logs có **unique flow identity / 5-tuple và timestamp**;
- Packet trace có sequence/timing để phân biệt SYN retransmit với attempt mới;
- Tỷ lệ SYN được trả lời và connections đã established.

### 4.4. TIME_WAIT không phải conntrack occupancy

Trên host TCP, `TIME_WAIT` giúp xử lý giai đoạn kết thúc connection. Trên NAT/firewall, conntrack có **state/timeouts riêng** và có thể giữ entry theo chính sách sau khi client process đã đóng socket. `ss` đếm socket trong network namespace của host, còn `conntrack` đọc bảng state tại thiết bị có netfilter tracking.

Vì vậy:

~~~text
Host client TIME_WAIT = 20.000
NAT conntrack total = 90.000
NAT tracked TCP entries = 60.000
Active mapping tới API target X = 28.000
~~~

là bốn số **khác tập đếm**. Không lấy một số để chứng minh ba số kia.

## 5. Hạn mức cổng NAT: phải định nghĩa nhóm đích và loại NAT

### 5.1. Vì sao không có “một IP NAT = 65.535 kết nối” áp dụng mọi nơi?

Cổng TCP/UDP là giá trị 16-bit, nhưng số mapped source port có thể dùng được phụ thuộc:

- Cổng hợp lệ/được cấp phát; port dành riêng hoặc port block policy.
- Địa chỉ **egress IP** và protocol.
- Đích `destination IP:port` và khả năng reuse source port cho đích khác.
- Kiểu NAT, port-preservation, endpoint-independent mapping và collision rules.
- Hạn mức của cloud NAT gateway, firewall vendor, interface hoặc tenant.
- Số mapped port còn được giữ bởi flow chưa hết hạn, kể cả trạng thái đóng/chờ.
- Port allocation theo từng VM/subnet/host, quotas hay reserved blocks.

Không gán ngay mức 64k hay 65k cho một IP egress nếu không có **dải cấp phát và quota thực**. Một số sản phẩm cloud NAT chỉ cấp port blocks với giới hạn riêng theo instance/destination; có thể cần kiểm tra tài liệu sản phẩm và metrics tương ứng.

### 5.2. Nhóm cần đo cho nguy cơ collision

Một cách thiết kế nhóm quan sát có ích là:

\[
G=(\text{egress IP},\ \text{protocol},\ \text{destination IP},\ \text{destination port})
\]

Với từng nhóm \(G\) và thời điểm \(t\), đo:

- \(P_G(t)\): số **mapped source port khác nhau** đang hoạt động trong nhóm theo bản ghi translation đúng thời điểm.
- \(C_G(t)\): số flow/translation đang chiếm tài nguyên trong nhóm.
- \(B_G\): **ngân sách port hiệu dụng** cho nhóm theo thiết kế/giới hạn sản phẩm.
- \(H_G(t)=B_G-P_G(t)\): headroom minh họa nếu ngân sách áp theo cách đo này.

**Chú ý:** mỗi nền tảng có mô hình phân bổ khác. \(B_G\) không tự là một hằng số cho mọi nhóm; số cổng unique trong nhóm không thay được mọi quota khác như port blocks, flow tables hay CPS limit. Hãy đọc số liệu vendor để biết đơn vị quota.

### 5.3. Ví dụ tính toán có điều kiện

Giả sử **chính thiết bị thử nghiệm** có quota hiệu dụng được xác nhận là **50.000 mapped source port** cho một egress IP tới một destination IP:port qua TCP. Nhóm đang dùng 42.000 mapped port:

\[
\text{Utilization} = \frac{42\,000}{50\,000}\times100=84\%
\]

Headroom còn lại theo mô hình này là **8.000 port**, không phải 50.000. Nếu hệ thống có thêm burst 10.000 connection phải đồng thời giữ mapping cùng nhóm, bạn có **nguy cơ vượt budget**, nhưng chưa được kết luận “đã rơi 2.000 connection” nếu không có số liệu từ allocator và chính sách.

Một ví dụ khác:

~~~text
Egress IP: 198.51.100.20, TCP
Target 203.0.113.30:443 => 42.000 mapped ports
Target 203.0.113.40:443 => 20.000 mapped ports
~~~

**Không cộng 42.000 + 20.000 rồi bảo “62.000 port của egress IP đã dùng”** nếu NAT cho phép reuse cùng port giữa hai đích. Ngược lại, một nhà cung cấp cấp port blocks theo IP nguồn có thể có quota toàn cục theo allocation khác; kiểm tra cơ chế thật.

### 5.4. Đo một target hot hơn đo tổng kết nối

Nếu hàng nghìn pod gọi **cùng một IP:443** của một payment API, nhóm \(G\) rất tập trung. Nếu chúng gọi nhiều destination IP:443 phân tán, cùng số connection toàn hệ thống có thể có phân bố port khác. CDN DNS hoặc load balancing có thể thay IP đích, nên cần lấy **địa chỉ IP thật**, không chỉ hostname.

Đích sau proxy cũng có thể khác: nếu mọi client HTTP gọi qua một forward proxy, NAT có thể thấy **chỉ một proxy IP:port**, không thấy các origin cuối. Hãy đo trên chặng NAT thực tế.

## 6. Đặt điểm đo ở đúng ba ranh giới

~~~mermaid
flowchart LR
    C["Client / Pod<br/>socket & connect attempts"] -->|"A: trước SNAT"| N["NAT / stateful firewall<br/>conntrack & port allocator"]
    N -->|"B: sau SNAT"| S["Server / Edge<br/>accept & SYN-ACK"]
    N -.->|"C: NAT/flow counters"| M["Monitoring"]
    S -.->|"D: server logs"| M
    C -.->|"E: application logs"| M
~~~

| Điểm đo | Nhìn được gì | Không tự chứng minh gì |
| --- | --- | --- |
| **Client/Pod** | Socket, `SYN-SENT`, `TIME_WAIT`, lỗi `connect()`, retry và pool | Cổng egress NAT còn hay hết |
| **Ngay trước NAT** | Original source IP:port → destination, SYN/UDP packets | NAT đã cấp mapping hay packet đã ra Internet |
| **NAT/firewall** | Conntrack entries, table utilization, new/failed allocations, translated tuples, policy drops | HTTP/TLS/ứng dụng cuối đã khỏe |
| **Ngay sau NAT** | Mapped source IP:port, đích thực, gói rời NAT | SYN-ACK có quay lại và tới client không |
| **Server/edge** | TCP accept, HTTP status, TLS errors, request ID | Mọi packet trên đường client → NAT đã đi như thế nào |

Điểm đo quan trọng để phân biệt “NAT hết cổng” với “server không trả SYN-ACK” là **NAT đã tạo outbound translation cho SYN của flow lỗi hay chưa**. Nếu một SYN sau NAT vẫn rời thiết bị, một giả thuyết “không cấp được cổng cho SYN đó” trở nên kém phù hợp; cần kiểm tra return path hoặc server.

## 7. Đọc dữ liệu Linux conntrack một cách an toàn

### 7.1. Xác minh đúng network namespace và thiết bị

Các lệnh ví dụ bên dưới áp dụng khi **Linux netfilter conntrack** là thành phần thực sự theo dõi flow. Nếu NAT nằm trên firewall chuyên dụng, appliance, cloud NAT gateway, hypervisor, eBPF dataplane hoặc thiết bị hardware offload, các lệnh Linux chạy trên pod **có thể không phản ánh NAT egress thật**.

Trong container, network namespace có thể khác host. Một số hệ thống dùng conntrack zones, flowtable/offload hoặc không track một số flow; thống kê tại một namespace hay một CPU không tự đại diện toàn hạ tầng. Ghi rõ **hostname/role, namespace, zone và chiều flow** khi có thể.

### 7.2. Đọc số entry và giới hạn của bảng

~~~bash
# Chỉ đọc; tùy kernel/netns và quyền
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Công cụ conntrack-tools nếu đã được cài
sudo conntrack -C

# Thống kê conntrack của kernel nếu được hỗ trợ
sudo conntrack -S
~~~

- `nf_conntrack_count`: số entry đang tracked trong phạm vi thực hiện lệnh.
- `nf_conntrack_max`: mức tối đa cấu hình cho bảng conntrack theo implementation.
- `conntrack -C`: truy vấn số entry tại thời điểm quan sát.
- `conntrack -S`: các bộ đếm thống kê, tùy version kernel/conntrack-tools có thể hiển thị theo CPU và có tên `insert`, `insert_failed`, `drop`, `early_drop`, `search_restart` hoặc trường khác.

**Không phải tất cả hệ thống đều cho phép hoặc có cùng counter.** Một số counter chỉ có giá trị tích lũy từ lúc boot/reset, không phải “lỗi mỗi giây”. Cần lấy **delta giữa hai thời điểm**, ghi xem counter có reset/reboot/rollover không.

### 7.3. Ví dụ phân biệt table occupancy và table failure

~~~text
NAT node X:
  nf_conntrack_count = 180000
  nf_conntrack_max   = 262144
  insert_failed delta trong 60s = 0
  early_drop delta trong 60s     = 0

NAT node Y:
  nf_conntrack_count = 261800
  nf_conntrack_max   = 262144
  insert_failed delta trong 60s = 1800
  early_drop delta trong 60s     = 500
~~~

Ở node X, bảng khá lớn nhưng **chưa có bằng chứng trực tiếp từ counters nêu trên về việc cấp entry thất bại** trong cửa sổ. Node Y có **dấu hiệu mạnh về áp lực state table** cùng thời điểm, nhưng vẫn phải kiểm tra flow bị ảnh hưởng và semantics của counters theo kernel.

Không tự kết luận node Y thiếu cổng SNAT; **entry table pressure** và **NAT port allocation failure** là hai vấn đề khác.

### 7.4. Xem entry theo nhóm nhỏ, không dump toàn hệ thống

Ví dụ trên **NAT node được phép**:

~~~bash
# Xem vài entry TCP có original source cụ thể;
# không dùng trên thiết bị nhiều triệu entry nếu chưa đánh giá chi phí
sudo conntrack -L -p tcp -s 10.20.1.12 -o extended
~~~

Đầu ra minh họa giản lược:

~~~text
tcp 6 431999 ESTABLISHED
  src=10.20.1.12 dst=203.0.113.30 sport=55012 dport=443
  src=203.0.113.30 dst=198.51.100.20 sport=443 dport=41880
  [ASSURED]
~~~

Trong output conntrack thường có **original tuple** và **reply tuple**. Với SNAT, reply tuple có destination là egress IP:port; nhìn `dst=198.51.100.20 dport=41880` trên chiều reply để suy mapped source của chiều outbound. Không nhầm `sport=55012` trong original tuple với translated sport.

**Giới hạn:** tùy kernel/output format/NAT implementation, nhãn và thứ tự trường có thể khác. `-L` có thể duyệt bảng lớn, gây tải và tạo output nhạy cảm; hãy dùng filter, hệ thống quan sát/exporter hoặc sampling có kiểm soát, không dump toàn bộ bảng ra chat/ticket.

### 7.5. `ss` ở host ứng dụng là phép đo khác

~~~bash
# Tổng quan socket trên Linux host hiện tại
ss -s

# TCP đang established trên host (snapshot)
ss -Htan state established

# TCP SYN-SENT đang chờ bắt tay (snapshot)
ss -Htan state syn-sent

# TIME_WAIT tại host (snapshot), không phải cổng NAT
ss -Htan state time-wait
~~~

`ss` giúp biết **host đang giữ những socket nào**, nhưng không cho biết SNAT mapped port ở firewall bên ngoài. Một host `TIME_WAIT` cao chưa chứng minh port exhaustion; cần biết cổng local bind, số remote target, lỗi thực, kernel handling và liệu các kết nối mới có bị từ chối không.

### 7.6. Đọc dải ephemeral port của host để tránh nhầm

~~~bash
# Cổng nguồn ephemeral mặc định để hệ điều hành chọn cho socket cục bộ
cat /proc/sys/net/ipv4/ip_local_port_range

# Các cổng được dành riêng ở lớp local socket nếu cấu hình
cat /proc/sys/net/ipv4/ip_local_reserved_ports
~~~

Các tham số này **không phải bảng xác nhận “dải cổng NAT có thể cấp”**. SNAT allocator có quy tắc riêng; cloud NAT/thiết bị firewall thường có allocation khác dải ephemeral của pod/VM. Việc tăng `ip_local_port_range` trên app host không tự sửa cạn cổng ở NAT gateway.

## 8. Đo new-flow rate bằng delta đúng cửa sổ

### 8.1. Cách lấy mẫu từ counter cộng dồn

Nếu công cụ cung cấp bộ đếm `new_events_total` (hoặc bộ đếm flow create tương đương đã hiểu ngữ nghĩa), với hai điểm đo \(t_0\), \(t_1\):

\[
\mathrm{NewFlowRate}
=\frac{\mathrm{NewTotal}(t_1)-\mathrm{NewTotal}(t_0)}
{t_1-t_0}
\]

Ví dụ:

~~~text
10:00:00  new_flow_total = 20,000,000
10:01:00  new_flow_total = 20,036,000
delta = 36,000 event / 60s = 600 new flows/s
~~~

**Không được tự lấy `nf_conntrack_count` lúc sau trừ lúc trước để tính new flow rate.** `count` là occupancy đang tồn tại, nên:

\[
\Delta\mathrm{Count}
=\mathrm{Created}-\mathrm{Removed}
\]

Một bảng có số entry không đổi vẫn có thể tạo/xóa **hàng chục nghìn flow mỗi phút**.

### 8.2. Bộ đếm insert không phải lúc nào cũng là CPS chính xác

Trên một số kernel, `conntrack -S` cung cấp counters về insert, insert_failed, drop, v.v. Tên/định nghĩa và phạm vi **phụ thuộc phiên bản kernel và netfilter**. `insert` hoặc new event có thể bao gồm những loại protocol/state ngoài TCP, còn entry bị replace hoặc hoạt động offload có thể ảnh hưởng số liệu.

Muốn tính **TCP new-flow/s**, ưu tiên metric đã ghi rõ định nghĩa và filter TCP; nếu chỉ có counter toàn bảng, **đặt tên nó là conntrack insert-rate, không gọi TCP CPS**. Đối chiếu client connect attempts và logs để biết số flow có thực sự đạt ESTABLISHED hay không.

### 8.3. Event stream conntrack -E: hữu ích nhưng có rủi ro

Trong **lab hoặc cửa sổ được phê duyệt**, có thể xem event:

~~~bash
# Ví dụ theo dõi sự kiện, dừng thủ công sau cửa sổ nhỏ;
# không chạy trên NAT traffic lớn khi chưa đánh giá tải
sudo conntrack -E -p tcp -e NEW,DESTROY
~~~

Một số bản conntrack-tools có cú pháp event mask/output khác; kiểm tra `conntrack --help` tại hệ thống. Sự kiện netlink có thể bị **drop khi consumer không theo kịp**, hoặc thiếu do kernel config/namespace/offload, nên số record nhận được không tự bằng toàn bộ số connection phát sinh.

Tránh ghi log từng flow không giới hạn trên production: khối lượng rất lớn, gây CPU/IO tăng và chứa IP/port nhạy cảm. Ưu tiên exporter/counter đã có hoặc giới hạn **thời gian, loại protocol, nguồn/đích và số sự kiện** theo quyền. Không gửi lưu lượng stress để kích hoạt một ngưỡng chưa đo.

### 8.4. Phân biệt new, established và failed

Một bảng quan sát 60 giây có thể gồm:

| Metric | Ví dụ | Ý nghĩa |
| --- | ---: | --- |
| App connect attempts | 36.500 | Số lần ứng dụng thử mở TCP; có thể gồm retries |
| New tracked TCP flows | 36.000 | Entry mới được tracking tại NAT node nếu telemetry chính xác |
| TCP handshake completed | 35.500 | Kết nối thực sự established được đo tại điểm xác định |
| App HTTP requests | 500.000 | HTTP requests có thể multiplex/reuse kết nối |
| NAT allocation failures | 400 | Port allocator báo không cấp mapping cho flow theo metric vendor |
| Conntrack insert failures | 0 | Không có bằng chứng table insert failure từ counter này |

Mẫu giả định cho thấy **có thể NAT allocation fail dù insert_failed bằng 0**. Nếu thiếu metric allocation, không được suy allocation failures bằng phép trừ tùy tiện giữa các bộ đếm thuộc những tầng khác nhau; chúng có thể khác scope và thời điểm.

## 9. Đo phân bố mapped source port đúng cách

### 9.1. Ghi từng bản ghi translation tại một thời điểm

Một bản ghi tối thiểu cần:

~~~text
timestamp
protocol
orig_src_ip:orig_src_port
dest_ip:dest_port
egress_ip:mapped_src_port
conntrack_zone / NAT_node / VRF (nếu có)
state
created_at
last_seen_at
expires_at hoặc lifetime (nếu có)
allocation_result: success / fail / unknown
~~~

Không nhất thiết mọi firewall xuất được toàn bộ. Ghi trường thiếu là **unknown** thay vì tự suy. Cần **độ chính xác theo thời điểm** vì một port có thể được tái sử dụng sau khi flow cũ hết hạn; thống kê distinct trên cả ngày không bằng số port đồng thời.

### 9.2. Phân nhóm theo egress, đích và protocol

Ví dụ snapshot lúc 10:15:

| Egress IP | Protocol | Destination | Active mappings | Unique mapped ports | Ghi chú |
| --- | --- | --- | ---: | ---: | --- |
| `198.51.100.20` | TCP | `203.0.113.30:443` | 44.000 | 44.000 | API tập trung lưu lượng |
| `198.51.100.20` | TCP | `203.0.113.40:443` | 18.000 | 18.000 | Đích độc lập |
| `198.51.100.21` | TCP | `203.0.113.30:443` | 12.000 | 12.000 | Egress IP thứ hai |
| `198.51.100.20` | UDP | `203.0.113.50:443` | 9.000 | 9.000 | QUIC/UDP mapping |

**Không cộng unique mapped ports ở các hàng khác đích/protocol rồi xem là số port duy nhất toàn IP.** Một port số học có thể xuất hiện trong nhiều 5-tuple, tùy NAT policy. Nếu hệ thống quota theo port block toàn IP, cần thêm bộ đếm **block allocation** thay vì suy từ bảng này.

### 9.3. Ví dụ SQL phân tích một snapshot có cấu trúc

Nếu telemetry đã được đưa vào bảng `nat_flow_snapshot` với một bản ghi trên mỗi mapping active tại timestamp cụ thể, có thể phân nhóm bằng truy vấn minh họa:

~~~sql
SELECT
    nat_node,
    egress_ip,
    protocol,
    dest_ip,
    dest_port,
    COUNT(*) AS active_mappings,
    COUNT(DISTINCT mapped_src_port) AS distinct_mapped_ports
FROM nat_flow_snapshot
WHERE snapshot_id = '2026-12-08T10:15:00+07:00'
  AND is_active = TRUE
GROUP BY
    nat_node, egress_ip, protocol, dest_ip, dest_port
ORDER BY active_mappings DESC;
~~~

Câu SQL giả định **schema có sẵn**; nó không phải lệnh truy vấn conntrack trực tiếp. Nếu dữ liệu chỉ có flow events, phải tái dựng **trạng thái đang active** theo create/delete và timeout, tránh đếm các port đã được dùng ở những thời điểm khác nhau như đang đồng thời chiếm dụng.

Một điều kiện bổ sung: **một mapping cho mỗi row**. Nếu exporter duplicate entries giữa CPU/nodes hoặc fan-out mirror, `COUNT(*)` có thể tăng sai; cần deduplicate theo mapping identity và zone.

### 9.4. Phân tích độ phân tán, không chỉ top 1

Các câu hỏi hữu ích:

- Bao nhiêu % mappings thuộc **top 1, top 5 và top 10 destination IP:port**?
- Có một egress IP nóng hơn nhiều IP khác không?
- Một hoặc một nhóm pod tạo ra đa số `NEW` flow không?
- Mức mapped-port occupancy cao xảy ra trong **bao lâu**: 1 giây, 30 giây hay 10 phút?
- Port allocation failure có đi cùng đúng **egress/destination group** đang nóng không?
- Khi DNS đổi A/AAAA/CDN target, phân bố port có thay cùng thời gian không?
- Có port block/tenant quota riêng dù bảng NAT còn headroom không?

Histogram/heatmap theo **time bucket × egress IP × destination** thường hữu ích hơn một số “port utilization trung bình 40%” toàn thiết bị.

## 10. Ghép các dấu hiệu để phân biệt bốn kiểu cạn tài nguyên

### 10.1. Cạn cổng nguồn cục bộ trên host

**Dấu hiệu có thể có:**

- Ứng dụng báo lỗi `EADDRNOTAVAIL`, bind/connect failure hoặc mã tương đương, phụ thuộc OS và cách gọi socket.
- `ss` trên chính host cho thấy rất nhiều local source port đang sử dụng đối với cùng đích hoặc nhiều flow theo mô hình triển khai.
- SYN **không rời host** cho attempt thất bại, vì socket không lấy được địa chỉ/cổng phù hợp.
- NAT node không ghi event mới cho các attempt ấy.

**Không kết luận chỉ từ `TIME_WAIT` cao.** Cần so local ephemeral range, local bind strategy, destinations và lỗi socket chính xác. Trên hệ có nhiều IP source, phạm vi available local tuples có thể khác mô hình một IP.

### 10.2. Cạn port allocation trên egress NAT

**Dấu hiệu có thể có:**

- Thiết bị NAT có **allocation failure/drop metrics** liên quan mapping/SNAT port.
- Mapped-port occupancy hoặc port-block quota cao ở **egress IP và target cụ thể**.
- SYN trước NAT xuất hiện nhưng **không có translated SYN tương ứng** sau NAT cho những flow lỗi, kết hợp log allocate fail.
- Conntrack table tổng thể có thể chưa đầy.

Trường hợp này cần xem thuật toán port allocation, hot destination, số IP SNAT, port blocks và connection lifetime. Không phải cứ tăng `nf_conntrack_max` là sẽ tạo ra nhiều mapped source port hơn.

### 10.3. Conntrack table full

**Dấu hiệu:**

- `nf_conntrack_count` tiến sát `nf_conntrack_max` tại node có liên quan.
- Counter như `insert_failed`, `drop`, `early_drop` hoặc kernel log “table full” tăng trùng sự cố, theo ngữ nghĩa platform.
- Nhiều destination/protocol bị ảnh hưởng, không nhất thiết một target duy nhất.
- Các flow cũ có thể vẫn tiếp tục chạy khi entry mới khó được tạo.

Cần phân tích composition của bảng: TCP/UDP/ICMP, states, timeouts, unconfirmed/unreplied entries, zombie flows, attack/spike, conntrack zones và rule NOTRACK/offload nếu có. **Không tăng max ngay** khi không biết bộ nhớ, hash buckets, CPU và nguyên nhân entry tăng.

### 10.4. Đường mạng hoặc backend không trả lời

**Dấu hiệu:**

- NAT đã cấp translation thành công; outbound SYN xuất hiện ở egress.
- Không có SYN-ACK về, hoặc SYN-ACK bị ACL/route/return-path làm mất.
- Server backlog, firewall, overload hoặc upstream có log phù hợp.
- Không có allocation/table failure đúng thời điểm.

Với dữ liệu này, thay NAT port range thường **không có cơ sở**. Cần đối chiếu packet/counters ở hai bên, tìm đúng ranh giới SYN/SYN-ACK thất bại.

## 11. Packet capture: chứng minh flow lỗi dừng ở đâu

### 11.1. TCP SYN trước và sau NAT

Trên thiết bị Linux được quyền, trong thời gian ngắn và filter một client/destination:

~~~bash
# A: trước NAT, interface LAN, chỉ 300 gói
sudo tcpdump -ni lan0 -tttt -c 300 \
  'host 10.20.1.12 and host 203.0.113.30 and tcp port 443'

# B: sau NAT, interface WAN, chỉ 300 gói
sudo tcpdump -ni wan0 -tttt -c 300 \
  'host 203.0.113.30 and tcp port 443'
~~~

**Đây là ví dụ**: tên interface phải xác minh tại chỗ, các filter có thể cần thêm điều kiện source/port để giới hạn dữ liệu và không bắt nhầm traffic khác. Capture có thể tạo overhead và lưu thông tin nhạy cảm; trên thiết bị tải lớn ưu tiên mirror/telemetry được phê duyệt.

Đối chiếu:

~~~text
10:00:01.000 LAN  10.20.1.12:55012 -> 203.0.113.30:443 SYN
10:00:01.002 WAN  198.51.100.20:41880 -> 203.0.113.30:443 SYN
10:00:01.030 WAN  203.0.113.30:443 -> 198.51.100.20:41880 SYN,ACK
10:00:01.032 LAN  203.0.113.30:443 -> 10.20.1.12:55012 SYN,ACK
~~~

Mẫu trên cho thấy translation đã được tạo, SYN ra và SYN-ACK quay về. Nếu ứng dụng vẫn timeout TLS/HTTP, cần điều tra **sau TCP handshake**. Nếu WAN không thấy SYN, kết hợp conntrack/NAT failure logs và rule counters; **không chỉ vì không thấy ở một capture mà chắc chắn allocator hết port**—có thể filter sai, đường ECMP/interface khác hoặc ACL drop trước SNAT.

### 11.2. NAT mapping thay đổi source port

Lấy original tuple từ client, translated tuple từ WAN và mapping ID/conntrack entry tương ứng. Cần ghi **timestamp, source/destination IP:port và protocol**, vì hàng trăm client có thể cùng gọi một destination:443. Nếu có NAT log, dùng mapping thay vì ghép hai packet chỉ theo thời gian gần nhau.

### 11.3. SYN retransmission không tự là new connection

~~~text
10:00:00.000  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
10:00:01.040  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
10:00:03.100  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
~~~

Ba dòng **có thể** là retransmission cho **một attempt**, không phải ba kết nối mới. Xem cùng 5-tuple, sequence number, timing và socket lifecycle. Nếu app đóng socket rồi retry với port mới, đó là attempt khác; không đếm chỉ trên số SYN để suy CPS.

## 12. UDP/QUIC, DNS và timeout: state tồn tại theo quy tắc khác TCP

### 12.1. UDP conntrack không có TCP handshake

UDP là datagram transport; conntrack có thể theo dõi flow UDP dạng pseudo-session theo 5-tuple và các timeout như `nf_conntrack_udp_timeout` hoặc `nf_conntrack_udp_timeout_stream` trên một số Linux kernel, tùy version/hành vi.

QUIC/HTTP/3 dùng UDP nhưng có **QUIC connection ID, TLS handshake và idle timeout riêng**. NAT thường quan sát 5-tuple và state UDP; QUIC connection có thể migration/rebinding khiến 5-tuple thay đổi dù ứng dụng coi đó là cùng một QUIC connection. Không đếm một QUIC connection từ conntrack entry theo giả định một-một.

### 12.2. UDP amplification hoặc DNS burst làm đầy conntrack

Một DNS resolver hoặc service UDP bị burst có thể tạo nhiều entry chưa có phản hồi; nếu timeouts giữ chúng khá lâu, bảng conntrack occupancy tăng dù số TCP established không đổi. Để điều tra:

- Chia count theo **protocol**, source, destination và state khi telemetry cho phép.
- Xem UDP request/reply ratio và các entry unreplied.
- So DNS timeout/retry, client behavior và firewall policies.
- Kiểm tra new flow rate, conntrack failures và timeouts **của UDP**, không chỉ TCP.

Không giảm toàn bộ UDP timeout bừa bãi: có thể phá ứng dụng dùng UDP lâu, QUIC qua NAT hoặc giao thức realtime. Phải hiểu đường dữ liệu và thiết kế timeout của firewall/vendor.

### 12.3. IPv6 không mặc nhiên đồng nghĩa NAT66

Nhiều mạng IPv6 định tuyến end-to-end không dùng NAT như IPv4; một số hệ thống dùng NAT64 hoặc NAT66 theo thiết kế. Phải xác định **có translation thật trên flow hay không** trước khi suy “hết cổng NAT” từ một lỗi IPv6. Mô hình địa chỉ và port budget khác khi NAT64 chuyển IPv6↔IPv4.

## 13. Từ kết quả đo đến đề xuất capacity: tính đủ tải đỉnh và headroom

### 13.1. Ví dụ rate × lifetime cho một đích nóng

Một cụm worker kết nối tới `203.0.113.30:443` thông qua một egress IPv4:

~~~text
Normal new connections: 450 /s
Burst new connections: 750 /s
Average translation lifetime: 75 s
Verified effective port budget for this group: 50,000
~~~

Ước lượng theo mô hình ổn định:

- Normal occupancy xấp xỉ \(450 \times 75 = 33\,750\), tức **67,5%** budget giả định.
- Nếu burst 750/s **duy trì đủ lâu** với lifetime tương tự, steady-state occupancy xấp xỉ \(750 \times 75 = 56\,250\), **vượt 50.000**.
- Burst chỉ kéo dài 2 giây **không** làm occupancy lập tức lên 56.250; phải phân tích trạng thái đang tồn tại, số flow mới và số flow hết hạn trong cửa sổ.

**Đây chỉ là phép đánh giá nguy cơ.** Quyết định tăng IP/port capacity cần metric mapped-port occupancy thật, allocator failures, quota theo vendor, phân bố theo target và việc new flow có thực sự cần thiết hay không.

### 13.2. Không lấy tỷ lệ sử dụng hiện tại thay cho dự phòng

Nếu đo được peak utilization 87% trong 1 phút, cần trả lời:

- Có **allocation failure** đã quan sát hay chỉ peak cao?
- Có còn đủ budget cho retry burst, failover hoặc deploy rolling?
- Mất một egress IP có làm các IP còn lại vượt quota không?
- Tổng port quota có được chia **đều giữa instance/tenant** không?
- Có policy chống abuse, TCP CPS/second limit hay connection rate limit độc lập?
- Mức dự phòng được yêu cầu theo SLO và thử failover là bao nhiêu?

Không dùng “luôn giữ dưới 80%” như chuẩn kỹ thuật bất biến; headroom mục tiêu phải dựa trên biến động tải, failover, chính sách và độ tin cậy mong muốn.

### 13.3. Bảng lựa chọn biện pháp theo nguồn gây áp lực

| Phát hiện có bằng chứng | Hướng xử lý khả dĩ | Rủi ro/phải xác minh |
| --- | --- | --- |
| New connections rất cao vì HTTP client không reuse | Connection pooling, HTTP keep-alive, HTTP/2 multiplexing, gRPC channel reuse | Connection idle timeout LB, stale pool, per-connection fairness |
| Retry storm làm new rate tăng gấp nhiều lần | Exponential backoff có jitter, circuit breaker, rate limiting phía client | Tránh retry mọi POST không idempotent; tránh làm chậm phục hồi |
| Một destination IP:443 nóng, mapped ports gần quota và allocator fail | Thêm egress IP, chia nguồn/đích có kiểm soát, tăng quota, giảm lifetime/churn | DNS/anycast, NAT port block policy, source IP allowlist phía đối tác |
| Conntrack table full do quá nhiều flow toàn bộ | Giảm flow churn, loại traffic không cần track theo chính sách, cân nhắc capacity/memory/hash | Security policy, observability, ảnh hưởng firewall stateful |
| Local source port exhaustion trên client | Pool/reuse, đa local IP, điều chỉnh phạm vi bind/ephemeral theo OS khi phù hợp | Không nhầm với NAT translated pool; thay đổi toàn host |
| UDP/QUIC state sống quá lâu hoặc churn lớn | Điều chỉnh ứng dụng/idle strategy, xem UDP timeout/QUIC migration | Có thể phá flows đang hoạt động; vendor-specific |
| Không thấy port/table failures, SYN-ACK mất | Điều tra return routing, ACL, server overload, TCP backlog | Không tăng NAT quota vô ích |

### 13.4. Tại sao “tăng timeout” có thể làm vấn đề tệ hơn?

Kéo dài timeout của các entry nhàn rỗi có thể **tăng \(W\)** trong \(N \approx \lambda W\), khiến conntrack occupancy và số mapping còn giữ **tăng**, không giảm. Rút ngắn timeout quá mạnh có thể xóa mapping đang cần, tạo timeouts/stale connections, làm ứng dụng retry nhiều hơn—và cuối cùng **tăng new connection rate**.

Cần đo từng nhóm TCP state và UDP flow trước khi thay timeout. Ví dụ Linux có nhiều tham số như `nf_conntrack_tcp_timeout_established`, nhưng **không có một giá trị chung an toàn cho mọi workload**. Khi egress qua thiết bị/cloud NAT khác, sysctl trên app node **không điều khiển** timeout của NAT gateway.

### 13.5. Các yếu tố ngoài port count

Tăng `nf_conntrack_max` có thể tăng yêu cầu bộ nhớ và chi phí tra cứu/thu gom entry; còn hash bucket sizing, CPU softirq, allocation, offload và firewall rule complexity ảnh hưởng hiệu năng. Trên cloud NAT có thể có **connection rate quota**, port allocation per instance, available SNAT ports, throughput và IP quotas độc lập.

Đề xuất capacity phải nói rõ **metric nào đã chạm ngưỡng** và phần cứng/sản phẩm chịu tải, không chỉ gửi một con số “tăng max gấp đôi”.

## 14. Tám tình huống phân tích có đủ bằng chứng

### Ca A — Một payment API làm hết mapped ports theo đích

**Bối cảnh:** một egress IP gọi `203.0.113.30:443` với connection pool bị tắt, retry liên tục khi backend tăng latency.

**Dữ liệu:** app new attempts tăng 200/s → 1.000/s, NAT port utilization ở **egress IP + target ấy** đạt quota thực, allocation failures tăng đúng cửa sổ. Các destination khác không lỗi; `nf_conntrack_count/max` còn headroom.

**Suy luận:** bằng chứng ủng hộ **hot destination SNAT port pressure**, không phải conntrack table full toàn cục. Hướng tiếp theo: sửa reuse/backoff, xác minh idle timeout và nếu cần thêm egress capacity/port quota. Không chỉ tăng `nf_conntrack_max`.

### Ca B — Conntrack table full do lưu lượng UDP burst

**Bối cảnh:** dịch vụ DNS/UDP bất thường tạo nhiều flow chưa có reply; các TCP connection mới bắt đầu fail.

**Dữ liệu:** bảng `nf_conntrack_count` tiến sát `nf_conntrack_max`, insert_failed/early_drop tăng theo giây; chiếm dụng UDP/unreplied tăng mạnh; NAT mapped-port usage cho payment target thấp.

**Suy luận:** **table occupancy pressure** chứ không phải hết port của target payment. Cần giảm nguồn tạo flow, xem firewall/rate-limit policy và capacity table có quyền; không rút UDP timeout tùy tiện khi chưa hiểu luồng hợp lệ.

### Ca C — Client cạn ephemeral source ports, NAT vẫn còn chỗ

**Bối cảnh:** một máy tạo nhiều kết nối tới cùng API đích, không có pooling.

**Dữ liệu:** ứng dụng báo `EADDRNOTAVAIL` ở lời gọi bind/connect; không có SYN rời client cho attempt thất bại; NAT allocation failures = 0, conntrack còn headroom.

**Suy luận:** vấn đề **local source tuple/ephemeral allocation** trên host, không phải NAT egress. Xem local IPs, port range, socket states, pool/reuse và lỗi process; chỉ đổi OS port range khi có phân tích rủi ro.

### Ca D — TCP SYN đến Internet nhưng không có SYN-ACK

**Bối cảnh:** người vận hành nghi NAT vì client connect timeout.

**Dữ liệu:** capture trước NAT và sau NAT xác nhận SYN đã được dịch sang mapped source port; allocation log thành công. Server edge không gửi SYN-ACK do ingress ACL ở phía đích.

**Suy luận:** đã loại bớt giả thuyết “NAT không cấp được cổng” cho flow cụ thể. Ưu tiên kiểm tra ACL/route/return path trên chặng sau NAT; không tăng SNAT IP trước.

### Ca E — HTTP/2 giảm connection churn nhưng tăng stream concurrency

**Bối cảnh:** chuyển HTTP/1.1 connection-per-request sang HTTP/2 persistent.

**Dữ liệu:** request/s gần như không đổi, new TCP connections/s giảm mạnh, egress mapped-port occupancy giảm. Một số RPC lại có latency cao do HTTP/2 stream limit/flow control.

**Suy luận:** reuse giúp giảm áp lực NAT; **không chứng minh** mọi vấn đề hiệu năng đã hết. Cần theo dõi request/stream concurrency, backpressure, gRPC deadline và LB connection handling.

### Ca F — UDP/QUIC gặp timeout sau idle, TCP fallback tốt

**Bối cảnh:** HTTP/3 qua NAT gặp lỗi ở request đầu sau vài phút idle, nhưng HTTP/2/TCP hoạt động.

**Dữ liệu:** NAT UDP mapping hết hạn theo chính sách; client QUIC connection còn nhận biết ID cũ; request gửi qua 5-tuple trước đó không nhận reply. Một kết nối QUIC mới thành công.

**Suy luận:** giả thuyết **UDP state idle/QUIC path validation/rebinding** được củng cố. Cần log QUIC và NAT flow theo timestamp; không suy rằng port TCP cũng cạn hoặc bật keepalive UDP cực dày mà chưa đo.

### Ca G — NAT fail chỉ trong đợt failover IP egress

**Bối cảnh:** ba IP egress cân tải bình thường, một node mất route khiến lưu lượng dồn sang một IP.

**Dữ liệu:** tổng số flow không tăng nhiều nhưng port usage ở một egress IP và hot target tăng vọt; allocation failures xuất hiện. Dashboard tổng tất cả egress vẫn chỉ báo 50% utilization.

**Suy luận:** **mất cân bằng theo IP egress và failover capacity**; số trung bình toàn cụm che ngưỡng cục bộ. Cần theo dõi per-egress/per-destination utilization, policy phân phối và khả năng chịu mất một node.

### Ca H — Firewall đếm SYN rất cao nhưng số flow NEW không tăng tương ứng

**Bối cảnh:** monitoring báo “100 nghìn kết nối/s” sau một đợt lỗi tuyến.

**Dữ liệu:** gói SYN/s tăng gấp năm, nhưng conntrack NEW event/s gần như không đổi; pcap thấy cùng 5-tuple/sequence SYN retransmit nhiều lần, SYN-ACK không quay lại.

**Suy luận:** “kết nối/s” dashboard thực chất là **SYN packet rate**, không phải new flow rate. Điều tra packet loss/return path và phương pháp đặt tên metric. Không tăng NAT capacity dựa trên đơn vị bị diễn giải sai.

## 15. Quy trình quyết định: có thật sự cần chỉnh NAT/conntrack?

~~~mermaid
flowchart TD
    A["Chốt lỗi người dùng, nguồn/đích, thời điểm, protocol"] --> B["Đo app connect attempts, errors, TCP/HTTP outcome"]
    B --> C["Đo conntrack count/max + delta insert/drop/fail"]
    C --> D["Đo new flow/s và mapping theo egress IP/destination"]
    D --> E{"Flow lỗi có SYN trước NAT?"}
    E -->|Không| F["Kiểm tra app socket/local ephemeral/routes"]
    E -->|Có| G{"Translated SYN rời NAT?"}
    G -->|Không| H["So allocation fail, firewall drop, table pressure"]
    G -->|Có| I["Kiểm tra SYN-ACK/return path/server"]
    H --> J{"Table full hay mapped-port quota?"}
    J -->|Table full| K["Phân tích composition, memory/capacity, nguồn churn"]
    J -->|Port quota| L["Hot destination, port blocks, SNAT IP, reuse"]
    F --> M["Đối chứng và đo lại, chưa chỉnh theo phỏng đoán"]
    I --> M
    K --> M
    L --> M
~~~

### Bước 1 — Tạo một phiếu quan sát theo cùng cửa sổ

Ghi chính xác **client source IP:port, destination IP:port, protocol, NAT node/zone, egress IP:port, timestamp, TLS/HTTP status** và lỗi ứng dụng. Nếu hệ thống gọi DNS tên có nhiều A/AAAA, phải ghi IP thực từng flow; không chỉ dùng FQDN.

### Bước 2 — Thu hai chuỗi số liệu đồng thời

- **Connection rate**: app connect attempts/s, conntrack new/s, established/s, retry/s; đo theo cùng nhịp.
- **Capacity/occupancy**: count/max, port utilization theo egress-target, port allocation failures, drops và timeout lifetime.

Nên có các bucket ngắn **1–10 giây** nếu hạ tầng cho phép, thêm tổng hợp 1 phút và theo giờ. Counter tích lũy phải chuyển thành **delta/rate**; nhãn trên biểu đồ phải ghi đúng nguồn và định nghĩa. Không suy p99 từ vài mẫu.

### Bước 3 — Thu bằng chứng thất bại ở ranh giới

Với ít nhất một attempt lỗi có request ID/timestamp:

- Client: có `connect()` error nào? Có SYN gửi ra?
- NAT LAN: original tuple có tới không?
- NAT state/counters: có mapping/translation hay allocation failure?
- NAT WAN: mapped SYN có rời không?
- Destination: SYN có tới? Có SYN-ACK hoặc reject? Đường về qua đâu?

Kết nối mới không tạo ra do **local EADDRNOTAVAIL** và kết nối ra NAT nhưng bị **egress allocation fail** yêu cầu hai cách xử lý khác nhau.

### Bước 4 — Thử một biện pháp thấp rủi ro trước khi mở capacity

Nếu log chỉ ra lỗi churn do ứng dụng, giảm mở mới bằng **reuse/pooling, backoff có jitter và circuit breaker** khi phù hợp, kiểm tra trên lab/canary và giữ chính sách retry an toàn với idempotency. Nếu conntrack table thật sự đầy, kiểm tra nguyên nhân và khả năng memory/CPU trước khi tăng giới hạn. Nếu port allocation fail do target hot, cân nhắc thêm egress IP/quota và phân phối flow với đánh giá source allowlist đối tác.

Mọi thay đổi cần **phương án rollback và số đo trước/sau**. Việc “timeout không còn sau khi tăng conntrack_max” chưa chứng minh capacity là root cause lâu dài nếu retry storm vẫn còn.

## 16. Những kết luận sai phổ biến

| Kết luận vội | Vì sao không đủ cơ sở | Đo bổ sung |
| --- | --- | --- |
| “nf_conntrack_count 90.000 nghĩa là hết 90.000 cổng.” | Count là tổng entry tracking, không phải unique mapped ports | Translation snapshot theo egress/dest |
| “Một IP NAT có đúng 65.535 connection.” | Quota, port pool, endpoint reuse và vendor policy khác | Ngân sách hiệu dụng & metrics NAT |
| “SYN/s = connections/s.” | SYN retransmits làm đếm trùng | Unique attempts/NEW events |
| “Count ổn định nghĩa không có kết nối mới.” | Created và removed có thể cân bằng | Delta event/counter |
| “TIME_WAIT host cao chứng minh NAT hết cổng.” | Socket TIME_WAIT khác NAT mapping | Local bind errors và translated ports |
| “Tăng nf_conntrack_max sẽ hết lỗi SNAT port exhaustion.” | Table quota khác port allocator | Allocation failures vs insert_failed |
| “Tăng ip_local_port_range trên pod chữa cloud NAT.” | Local source pool khác SNAT gateway | Egress quota/port allocations |
| “Thấy nhiều connection nên phải giảm timeout tối đa.” | Timeout thấp có thể cắt flow và tăng retry | Lifetime, app idle, flow drops |
| “Chỉ cần số trung bình toàn NAT cluster.” | Một egress IP/target có thể đầy dù tổng thấp | Per-egress/per-target peak |
| “Đếm unique port cả ngày ra occupancy.” | Port được recycle theo thời gian | Snapshot cùng mốc active |
| “Tất cả conntrack entries đều là TCP established.” | Có UDP/unreplied/half-open và protocol khác | Phân nhóm protocol/state |
| “NAT đã translate SYN thì NAT chắc chắn không còn lỗi.” | Reply mapping/return path hoặc lifecycle vẫn có thể lỗi | Capture hai chiều, state và logs |
| “HTTP requests/s chính là TCP connect rate.” | Keep-alive, HTTP/2 multiplex, gRPC reuse | Socket/conntrack new rate |
| “UDP/QUIC có TCP TIME_WAIT giống nhau.” | UDP state dựa theo quy tắc khác | NAT UDP timeout/QUIC logs |
| “Không có conntrack event là flow không tồn tại.” | Event drop/offload/namespace khác có thể ẩn | Counter/pcap/telemetry cross-check |
| “Sửa xong không còn timeouts trong 5 giây là đủ.” | Tải không còn ở đỉnh hoặc state chưa tích lũy lại | So cửa sổ cao điểm và failover |

## 17. Bài tập có hướng giải

### Bài tập 1 — Tính rate từ counter

~~~text
10:20:00  tracked_new_total = 1,250,000
10:20:30  tracked_new_total = 1,265,600
10:21:00  tracked_new_total = 1,280,000
~~~

**Yêu cầu:** tính rate hai cửa sổ 30 giây, rate trung bình một phút; nêu một giới hạn của kết quả.

**Gợi ý:** cửa sổ 1: \(15\,600/30=520\) flow/s; cửa sổ 2: \(14\,400/30=480\) flow/s; trung bình \(30\,000/60=500\) flow/s. Chỉ đúng cho **định nghĩa tracked_new_total và phạm vi counter**; không tự suy 500 HTTP request/s hay 500 TCP established/s.

### Bài tập 2 — Little's Law khi retry tăng

Một nhóm ứng dụng tạo 300 new flow/s, lifetime trung bình 100 s. Khi lỗi, nó tạo 900 new flow/s nhưng lifetime giữ gần 100 s nếu tình trạng kéo dài.

**Yêu cầu:** ước lượng occupancy trung bình mỗi trường hợp; lưu ý khi burst chỉ kéo dài vài giây.

**Gợi ý:** lần lượt **30.000** và **90.000** entry theo mô hình ổn định. Burst ngắn không lập tức đạt 90.000; phải tính dòng flow tạo/xóa theo thời gian và state đã tồn tại.

### Bài tập 3 — Vì sao không cộng port ở hai đích?

~~~text
Egress 198.51.100.20 TCP:
203.0.113.30:443 -> 40,000 mapped ports
203.0.113.40:443 -> 30,000 mapped ports
~~~

**Hỏi:** có thể kết luận “70.000 ports đang bận, vượt giới hạn một IP” không?

**Gợi ý:** không; nhóm đích khác nhau có thể cho phép reuse mapped source port theo 5-tuple. Cần biết NAT allocation policy và quota thật; nếu thiết bị có port-block quota chung thì phải đo **block usage** theo metric nhà cung cấp, không cộng hai số theo suy đoán.

### Bài tập 4 — Bảng conntrack đầy hay port mapping đầy?

~~~text
nf_conntrack_count = 150,000
nf_conntrack_max = 500,000
insert_failed delta=0
NAT mapped-port utilization for egress X -> target Y = 99%
NAT allocation failure delta=800/60s
Only target Y experiences new connection failure.
~~~

**Hỏi:** giả thuyết nào mạnh hơn?

**Gợi ý:** **mapped-port allocation pressure ở egress-target** mạnh hơn table full. Kiểm tra quota thực, port blocks/allocator, retry/churn, lifetime và NAT logs; không tăng `nf_conntrack_max` như phản xạ.

### Bài tập 5 — Client local port hay NAT?

~~~text
Client connect(): EADDRNOTAVAIL
No SYN observed leaving client for failing attempts
NAT port utilization: 40%
NAT allocation failures: 0
Client repeatedly opens new sockets to the same destination
~~~

**Hỏi:** đo gì tiếp?

**Gợi ý:** xem source IP/port bind của client, ephemeral port range, TIME_WAIT/ESTABLISHED, connection pooling và process errors. NAT metrics hiện không chỉ ra exhaustion; không đổi SNAT capacity trước khi kiểm chứng lỗi local.

### Bài tập 6 — SYN retransmission làm méo CPS

~~~text
Packet capture: 10,000 SYN packets/10s
Unique tracked NEW flows: 2,000/10s
Most SYNs repeat same 5-tuple and sequence after timeout
TCP handshake completion: 1,200/10s
~~~

**Hỏi:** ba số đo khác nhau nói gì?

**Gợi ý:** SYN packet rate **1.000 packet/s** không bằng new flow rate **200 flow/s**; established rate theo phép đo là **120 connection/s**. Retransmission/return-path loss có thể là vấn đề; cần xác minh scope và counter fidelity trước khi sửa NAT port quota.

### Bài tập 7 — Phân tích port budget và burst

Một NAT có ngân sách hiệu dụng **50.000 mapped ports** cho một egress-target được xác nhận bởi tài liệu thiết bị. New flow rate bình thường 450/s, trung bình giữ 75 s; cao điểm 750/s kéo dài lâu với lifetime tương tự.

**Hỏi:** ước lượng occupancy, headroom và rủi ro.

**Gợi ý:** bình thường **33.750** (~67,5%), headroom **16.250**. Nếu cao điểm đạt điều kiện ổn định: **56.250** (~112,5% budget), rủi ro không cấp được mapping. Nhưng phải xác minh peak active mappings, quota, failures và phân phối trên nhiều egress IP; không suy số fail chính xác từ mô hình.

### Bài tập 8 — Lập kế hoạch điều tra một NAT gateway sản xuất

Ticket: “Từ 17:00–17:10, API khách hàng thỉnh thoảng timeout. Có 120.000 conntrack entry, không biết số cổng NAT hay flow/s.”

**Yêu cầu:** đề xuất kế hoạch an toàn ít nhất sáu bước, không chỉnh hệ thống trước khi có phép đo.

**Hướng giải:**

1. Ghi thời điểm/múi giờ, client group, DNS hostname, IP/port đích thực, protocol và triệu chứng TCP/TLS/HTTP.
2. Xác định NAT node/zone, egress IP, route và các điểm capture/flow-log khả dụng.
3. Thu count/max và delta counter insert/drop/failure trong cùng cửa sổ 1–10 giây.
4. Đo new tracked-flow rate, app connect attempts, retries, established success và kết nối reuse.
5. Thu mapped-port distribution theo egress IP/destination IP:port/protocol, peak/hotspots và quota thực.
6. Chọn flow lỗi có timestamp, tìm SYN trước/sau NAT và SYN-ACK/return path; đối chiếu client error với NAT failure log.
7. Viết ít nhất hai giả thuyết cạnh tranh: table pressure, port allocation, local ephemeral hoặc server/return path; nêu phép thử loại trừ.
8. Chỉ đề xuất pooling/backoff/port capacity/timeout khi chứng minh nguyên nhân và có rollback; đo lại vào cùng mức tải.

## 18. Mẫu phiếu điều tra và đề xuất thay đổi

~~~text
Mã sự cố, triệu chứng, tác động người dùng, SLA:
Thời điểm bắt đầu/kết thúc, múi giờ và cửa sổ sampling:
Nguồn client, pod/VM, network namespace, VPN/VPC/subnet:
Dest hostname, DNS A/AAAA, actual IP:port, protocol:
Original 5-tuple, NAT node/zone/VRF/interface:
Egress IP:mapped source port, translated destination:
App connect attempts/s, failures/s, retries/s:
Tracked flow NEW/s, established/s, SYN packets/s:
Conntrack count/max theo từng node và thời điểm:
Conntrack insert/insert_failed/drop/early_drop delta:
NAT allocator: available ports, allocated ports/blocks, failures:
Port utilization nhóm egress/protocol/destination IP:port:
Top hot targets và source workloads, histogram theo thời gian:
Conntrack entry lifetime, state/protocol mix và timeouts:
Client socket state, local ephemeral range, bind/connect errors:
Packet before NAT, after NAT, server/return path:
TCP SYN/SYN-ACK, TLS errors, HTTP status, gRPC status:
Cloud/firewall vendor quota/metrics và định nghĩa đơn vị:
Mức peak, failover condition, headroom yêu cầu:
Quan sát đã xác minh, số mẫu, nguồn metric:
Giả thuyết chính và bằng chứng:
Giả thuyết khác, dữ liệu còn thiếu:
Biện pháp lựa chọn, tác động dự kiến và rủi ro bảo mật:
Phạm vi thay đổi được phê duyệt, rollback và người chịu trách nhiệm:
Kết quả đo trước/sau trên cùng tải và cửa sổ:
Kết luận root cause với mức chắc chắn và monitoring tiếp theo:
~~~

Giá trị “120.000 conntrack entries” **không phải một kết luận nguyên nhân**. Một báo cáo chỉ có con số đó mà không có `count/max`, new-flow/s, allocation failures, phân bố mapped ports và packet path vẫn thiếu nền tảng để đề xuất tăng capacity.

## 19. Ghi nhớ trước khi chạm vào cấu hình

- **New connection rate**, **concurrent conntrack entries**, **mapped source port occupancy** và **TCP socket states** là những số đo khác nhau. Không thay thế chúng cho nhau.
- Conntrack theo dõi **nhiều loại traffic** và có thể không thực hiện NAT. `nf_conntrack_count/max` nói về **bảng tracking**, không tự đo còn bao nhiêu cổng SNAT.
- Để phân tích áp lực mapped port, nhóm theo **egress IP × protocol × destination IP:port × thời điểm**, đồng thời tôn trọng quota/port block và khả năng reuse theo 5-tuple của từng nền tảng.
- Tốc độ new-flow/s phải đến từ **delta counters/events đã hiểu định nghĩa**. Đếm số SYN mà không loại retransmission thường thổi phồng số attempt mới.
- **TIME_WAIT trên client**, **cloud NAT allocated ports**, **conntrack insert_failed** và **HTTP requests/s** không có quan hệ một-một. Hãy kết hợp logs/counters từ đúng thiết bị và packet capture trước/sau NAT.
- Dùng \(N \approx \lambda W\) để **ước lượng nhu cầu**, nhưng luôn xác minh peak thực, lifetime, burst, failover và số mapping đang active. Không dựa vào trung bình ngày để đảm bảo cao điểm.
- Nếu cạn port vì ứng dụng mở connection quá nhiều, **connection reuse/pooling và retry backoff** thường đáng thử có kiểm soát trước khi chỉ mua thêm quota. Nếu table full thật, phải xem nguồn tạo entry và giới hạn bộ nhớ/CPU. Nếu SYN đã rời NAT, hãy kiểm tra đường về/server.
- **Không chỉnh conntrack_max, TCP/UDP timeout, dải ephemeral, NAT pool hoặc firewall rule theo phỏng đoán.** Mọi đề xuất cần bằng chứng, quyền thay đổi, đánh giá tác động và phép đo trước/sau.

**Nguyên tắc cuối:** trước câu hỏi “có nên tăng cổng NAT hoặc giới hạn conntrack?”, hãy trả lời được **mỗi giây thực sự tạo bao nhiêu flow mới, mỗi flow giữ state bao lâu, cổng nào đang bận cho egress-target nào, có allocation/table failure nào trùng thời điểm, và gói lỗi dừng ở ranh giới nào**. Nếu chưa có những bằng chứng đó, bước tiếp theo là **đo**, không phải **chỉnh**.
