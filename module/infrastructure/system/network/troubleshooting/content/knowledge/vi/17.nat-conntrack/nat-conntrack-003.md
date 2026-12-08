# Kiểm tra bảng theo dõi kết nối và dấu hiệu bảng bị đầy

Một hệ thống phía sau gateway NAT bỗng xuất hiện lỗi `connect timeout`: các phiên HTTPS đã mở vẫn truyền dữ liệu, nhưng nhiều kết nối TCP mới không hoàn tất bắt tay. Trên gateway, số bản ghi theo dõi kết nối tăng sát ngưỡng cho phép và log kernel có cảnh báo `nf_conntrack: table full, dropping packet`. Có thể nghi **bảng conntrack hết khả năng nhận flow mới**. Tuy nhiên, không nên vội tăng `nf_conntrack_max`: lỗi cũng có thể do cạn **cổng nguồn khi NAT**, SYN backlog, firewall policy, packet loss, route chiều về hoặc tải ứng dụng. Cần chứng minh bằng **số lượng bản ghi, thay đổi counters trong cửa sổ sự cố, packet capture và log đúng thiết bị**.

Bài thuộc chương **NAT và conntrack** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là thu thập bằng chứng theo lớp **DNS → IP/route → TCP/UDP → NAT/firewall → TLS/HTTP**, xác định bảng theo dõi kết nối có bị quá tải thật hay không, khoanh vùng gói bị mất và đưa ra phương án xử lý dựa trên quan sát thay vì sửa cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **connection tracking (conntrack)** hoạt động với TCP, UDP, ICMP và cách stateful firewall/NAT dùng bảng này; phân biệt socket của ứng dụng với bản ghi conntrack.
- Đọc `nf_conntrack_count`, `nf_conntrack_max`, thống kê `conntrack -S`, sự kiện/log và dấu vết gói bị drop.
- Phân biệt **bảng gần đầy**, **bảng thực sự gây thất bại cấp phát flow**, **NAT port exhaustion** và **lỗi handshake/app khác**.
- Đọc original/reply tuple, NAT mapping, `UNREPLIED`, `ASSURED`, TCP state và timeout còn lại mà không gán sai nghĩa.
- Xây dựng chuỗi bằng chứng ở LAN/WAN NAT, so counter trước/sau và tương quan với lỗi của client qua timestamp/4-tuple.
- Đề xuất giám sát, phân nhóm nguyên nhân và kiểm thử sau xử lý; **không xóa bảng, nâng ngưỡng hay đổi timeout trên production khi chưa có phê duyệt**.

## 2. Conntrack là gì? Tại sao bảng có thể đầy?

Linux Netfilter dùng **nf_conntrack** để ghi nhớ thông tin về các luồng qua network stack, hỗ trợ những quyết định như stateful filtering, NAT và trả gói chiều ngược. Với TCP, conntrack theo dõi thông tin của gói đã đi qua để nhận biết flow và pha giao tiếp. Với UDP, dù không có kết nối kiểu TCP, conntrack vẫn có thể tạo **bản ghi tạm** khi có datagram phù hợp.

Một bản ghi thông thường chứa:

| Thành phần | Ví dụ minh họa | Ý nghĩa chẩn đoán |
| --- | --- | --- |
| Protocol | `tcp`, `udp`, `icmp` | Có nhiều loại lưu lượng cùng tiêu thụ tài nguyên tracking |
| **Original tuple** | `10.30.1.25:52346 → 198.51.100.20:443` | Cặp endpoint của hướng gói đầu tiên mà conntrack quan sát |
| **Reply tuple** | `198.51.100.20:443 → 203.0.113.10:61001` | Hướng gói quay về; có thể phản ánh NAT |
| State/flags | `SYN_SENT`, `ESTABLISHED`, `UNREPLIED`, `ASSURED` | Dấu vết mức giao thức và việc thấy traffic hai chiều |
| Timeout còn lại | `110` giây | Thời gian ước lượng còn lại trước khi flow bị dọn nếu không được làm mới |
| Zone/mark/helper (nếu có) | Zone `1`, mark... | Những ngữ cảnh và chính sách có thể làm các tuple tương tự được xử lý khác nhau |

> **Điểm khác nhau căn bản:** socket `ESTABLISHED` trong `ss` là trạng thái TCP endpoint theo kernel của **host đó**; bản ghi conntrack là **state của bộ theo dõi gói** tại gateway/host đang quan sát. Hai đối tượng không phải một. Một TCP connection có thể tồn tại ở máy client trong khi gateway thiếu conntrack entry, hoặc có conntrack entry trong khi ứng dụng đã đóng socket.

### Đường đi qua NAT và hai chiều của một flow

~~~mermaid
sequenceDiagram
    participant C as Client 10.30.1.25:52346
    participant N as NAT gateway
    participant S as Server 198.51.100.20:443
    C->>N: TCP SYN từ 10.30.1.25:52346
    Note over N: Tạo conntrack entry<br/>và chọn SNAT tuple
    N->>S: SYN từ 203.0.113.10:61001
    S-->>N: SYN/ACK tới 203.0.113.10:61001
    Note over N: So reply tuple với entry
    N-->>C: SYN/ACK về 10.30.1.25:52346
    C->>N: ACK và sau đó dữ liệu
    N->>S: ACK và dữ liệu tương ứng
~~~

Ở đây `198.51.100.20` và `203.0.113.10` thuộc **dải IP tài liệu TEST-NET**, chỉ để minh họa; **không phải endpoint Internet thực** cho việc thử lệnh. IP/port nguồn public là ví dụ do NAT gán, không nhất thiết bằng cổng nguồn gốc.

### Conntrack có thể xuất hiện ở những đâu?

- Gateway Linux làm router/NAT/forwarder hoặc firewall stateful.
- Chính host Linux dùng firewall có state; **không cần SNAT** vẫn có thể có conntrack.
- Kubernetes node, container host, service mesh/overlay và một số datapath tích hợp Netfilter.
- Thiết bị firewall/NAT khác có bảng phiên tương tự nhưng **không sử dụng giao diện `nf_conntrack` của Linux**.

**Đo đúng thiết bị có trạng thái.** `conntrack -L` trên laptop client không mô tả bảng của cloud NAT gateway, router gia đình hay CGNAT ISP. Nếu flow đi qua nhiều lớp NAT/firewall, mỗi thiết bị có **bảng và hạn mức riêng**. Kiểm tra namespace/zone/VRF và network path thực trước khi kết luận.

## 3. Điều gì làm bảng theo dõi kết nối bị áp lực?

Trong các triển khai Linux Netfilter quen thuộc, hệ thống có thể áp dụng một giới hạn tối đa `nf_conntrack_max` cho số entry theo dõi. Nếu lưu lượng tạo bản ghi nhanh hơn tốc độ xóa/hết hạn, lượng entry tăng. Một số nguyên nhân:

1. **Tăng đột biến số flow mới**: traffic hợp lệ trong giờ cao điểm, ứng dụng mở TCP connection cho mỗi request thay vì reuse, autoscaling hoặc retry storm.
2. **Kết nối tồn tại lâu**: HTTP keep-alive, WebSocket, phiên TCP long-lived; một số timeout conntrack có thể lớn tùy trạng thái.
3. **UDP rất nhiều flow/peer**: DNS, media, gaming, QUIC, telemetry, các nguồn tạo tuple thay đổi nhanh.
4. **Timeout không phù hợp workload** hoặc bản ghi không được làm sạch theo tốc độ kỳ vọng.
5. **Lưu lượng bất thường**: scanning, lưu lượng giả mạo/không hợp lệ hoặc tấn công, nhưng phải có thống kê nguồn/flow mới được xác nhận.
6. **Conntrack của nhiều tenant/namespace cùng chịu tài nguyên giới hạn**, hoặc NAT/LB tập trung trên một nút.

Có thể hình dung theo cân bằng đơn giản:

\[
\text{Entry hiện tại} = \text{Entry trước đó}
+ \text{Entry tạo mới} - \text{Entry bị xóa/hết hạn}
\]

Đây là mô hình khái niệm, **không phải công thức dự báo chính xác** vì conntrack có offload, GC/early drop, cấu trúc theo version và các trạng thái thay đổi liên tục. Nếu entry được tạo nhanh trong một thời gian ngắn, snapshot mỗi phút có thể bỏ qua đỉnh và chỉ thấy số liệu sau khi đã xảy ra drop.

### Hai đại lượng chính: Count và Max

- `nf_conntrack_count`: lượng bản ghi conntrack hiện có theo ngữ cảnh kernel/cấu hình mà bạn đang truy vấn.
- `nf_conntrack_max`: giới hạn entry do kernel/cấu hình áp dụng theo ngữ cảnh đó.

Tỷ lệ lấp đầy tương đối:

\[
\mathrm{Occupancy} =
\frac{\mathrm{nf\_conntrack\_count}}
{\mathrm{nf\_conntrack\_max}}\times100\%
\]

Ví dụ: `64.900 / 65.536 × 100% ≈ 99,0%`. Đây là **dấu hiệu áp lực rất cao**, nhưng **không tự chứng minh** gói cụ thể bị drop do bảng đầy. Muốn kết luận phải bổ sung **thời điểm, thống kê thất bại khi chèn entry, kernel log và quan sát gói**.

Ngược lại, `count/max` chỉ 40% cũng **không loại trừ** thiếu tài nguyên khác, ví dụ cạn cổng NAT của một public IP, giới hạn policy/zone cụ thể hoặc sự cố phần mềm. “Bảng không đầy” không đồng nghĩa “NAT chắc chắn tốt”.

## 4. Triệu chứng thường gặp và dấu hiệu phân biệt

| Triệu chứng quan sát | Có thể liên quan bảng đầy? | Không thể bỏ qua khả năng khác |
| --- | --- | --- |
| Kết nối TCP **mới** timeout hàng loạt, phiên cũ còn hoạt động | **Có**: tạo entry mới thất bại nhưng flow đã có entry vẫn đi tiếp | SYN drop bởi ACL, SYN backlog/listener, hết NAT port, đường về |
| DNS/UDP thất bại chập chờn cùng lúc với TCP mới | **Có**: nhiều protocol cùng cần tracking | DNS resolver overload, UDP policy/rate limit |
| `count` gần `max` trong đúng cửa sổ lỗi | Dấu hiệu dung lượng đang căng | Đo sau lỗi, bảng khác, limit áp dụng sai namespace |
| `insert_failed`/`drop`/`early_drop` tăng cùng lúc | **Bằng chứng bổ sung quan trọng** | Counter có nghĩa/khả dụng tùy kernel; phải so delta, loại trừ lý do khác |
| Kernel ghi `nf_conntrack: table full, dropping packet` | **Bằng chứng mạnh** về áp lực bảng tại thiết bị ghi log | Log có thể bị rate-limit, không chỉ ra ngay flow nào hay hop nào |
| Capture LAN thấy SYN, WAN không thấy trong lúc log báo full | **Phù hợp mạnh** gói bị xử lý/drop tại gateway | Cần loại sai interface, routing, firewall rule và NAT datapath |
| Bảng còn rất nhiều chỗ, nhưng chỉ một đích/port timeout | Ít phù hợp giả thuyết bảng toàn cục đầy | NAT port collision, ACL, server down, DNS, MTU |
| HTTP 500/503 sau TLS thành công, các kết nối TCP vẫn tạo mới | Chưa có dấu hiệu trực tiếp bảng full | Backend, pool, upstream timeout, ứng dụng |

**Dấu hiệu mạnh nhất không phải một chỉ số đơn lẻ** mà là chuỗi: **thời điểm app fail → count gần/đạt giới hạn → insertion/drop counter tăng → kernel log tương ứng → thấy gói vào mà không ra tại cùng gateway**. Mỗi mắt xích làm giảm số giả thuyết cạnh tranh.

## 5. Trước khi chạy lệnh: xác định đúng flow và nơi đo

Nên ghi tối thiểu:

| Thông tin | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Nguồn thật | `10.30.1.25` trong pod/VM, cổng tạm thời `52346` | Tránh chạy phép thử từ laptop quản trị có đường khác |
| Đích thật | `api.example.test` → `198.51.100.20:443` | DNS có thể trả nhiều A/AAAA, client chọn IP khác |
| Đường/thiết bị | Client → LB/NAT Gateway G1 → Internet/server | Xác định G1 có thật là nơi conntrack đang xử lý không |
| Address family | IPv4 hay IPv6 | NAT44, NAT64, IPv6 firewall có thể khác nhau |
| Kiểu lỗi | `connect timeout`, `RST`, DNS timeout, TLS alert, HTTP 504 | Gợi ý giai đoạn cần capture |
| Thời gian | UTC ISO 8601, timezone, clock sync | Ghép counter, log firewall, pcap và request ID |
| Điều kiện tải | Flow mới/giây, concurrent connections, retries, traffic theo site | Đánh giá có tăng trưởng bất thường không |

**Kiểm tra source/route:** client có thể dùng proxy/VPN/VRF hoặc network namespace khác. Nếu kết nối thực được terminate tại LB, cần quan sát cả chặng **client → LB** và **LB → backend**: chúng có thể tạo conntrack state ở những thiết bị khác nhau.

~~~mermaid
flowchart LR
    C["Client/pod<br/>10.30.1.25"] --> LI["G1 LAN ingress<br/>SYN vào"]
    LI --> CT["G1 conntrack/NAT<br/>entry, limit, rules"]
    CT --> WO["G1 WAN egress<br/>SYN đã SNAT"]
    WO --> S["Đích TCP/443"]
    S -. "SYN/ACK chiều về" .-> WO
    WO -. "Kiểm tra reply tuple" .-> CT
    CT -. "Forward vào LAN" .-> C
~~~

Phân biệt **bảng conntrack trên G1** với bảng phiên của **thiết bị trước/sau G1**. Nếu G1 dùng offload hoặc datapath khác, các counter công cụ Netfilter có thể chỉ phản ánh một phần traffic; phải ghi rõ giới hạn quan sát.

## 6. Đọc số lượng và giới hạn trên Linux (chỉ đọc)

Những lệnh sau phù hợp khi **đúng Linux gateway đang dùng Netfilter conntrack**, công cụ tương ứng đã cài và bạn có quyền xem. Chúng không thay cấu hình:

~~~bash
# Số bản ghi hiện tại và trần do kernel công bố
sysctl -n net.netfilter.nf_conntrack_count
sysctl -n net.netfilter.nf_conntrack_max

# Số entry qua công cụ conntrack-tools
sudo conntrack -C

# Số liệu counters toàn cục theo CPU (format tùy kernel/version)
sudo conntrack -S

# Tình trạng các interface và route để xác nhận gateway thật
ip -br address
ip -4 route show
ip -6 route show
~~~

Nếu `conntrack` chưa được cài, có thể `sysctl` vẫn đọc được các tham số nhưng **không nên tự cài công cụ lên production ngoài quy trình**. Nếu sysctl không tồn tại, chưa được kết luận “không có stateful firewall”: thiết bị có thể không dùng nf_conntrack, không nạp module, khác network namespace hoặc dùng datapath riêng.

### Đọc `nf_conntrack_count/max` có kỷ luật

Giả định **một snapshot**:

~~~text
$ sysctl -n net.netfilter.nf_conntrack_count
64900
$ sysctl -n net.netfilter.nf_conntrack_max
65536
~~~

Diễn giải đúng:

- Ở thời điểm đó có khoảng **64.900 entry** trên mức tối đa **65.536** được báo trong ngữ cảnh đo.
- Mức lấp đầy khoảng **99,0%**.
- **Chưa biết** bao nhiêu flow mới đang thất bại, chúng thuộc client/đích nào, khi nào đạt đỉnh hoặc chính sách nào gây ảnh hưởng.
- Cần thêm chuỗi thời gian, `conntrack -S`, log và capture. Snapshot sau incident có thể đã giảm nhanh vì entry hết hạn.

**Đo theo chuỗi**, ví dụ so các snapshot cách nhau vài giây trong thời gian tái hiện mà không tạo tải lớn. Lưu mốc thời gian chuẩn để liên kết với log; đừng chạy dump toàn bảng liên tục.

### Đừng nhầm table occupancy với giới hạn cổng NAT

Một gateway có thể có bảng conntrack chỉ lấp 40% nhưng không còn cổng SNAT khả dụng **cho cùng IP public, protocol và tập endpoint cần dùng**. Khi đó lỗi có thể là **NAT source port exhaustion / allocation collision**, không phải đạt `nf_conntrack_max`. Chỉ số count/max không đủ mô tả năng lực phân bổ port.

## 7. Đọc counters conntrack và tính delta

`conntrack -S` cung cấp các bộ đếm trạng thái do kernel báo, thường theo từng CPU. Tùy kernel, có thể thấy những tên như `found`, `insert`, `insert_failed`, `drop`, `early_drop`, `invalid` hoặc `search_restart`. **Tên, phạm vi và ý nghĩa chính xác phụ thuộc phiên bản Linux/conntrack-tools**; không giả định mọi bản đều có đủ.

Ví dụ **tóm tắt giả định đã cộng counters từ các CPU**:

| Mốc UTC | Count / Max | insert_failed (cộng dồn) | drop (cộng dồn) | early_drop (cộng dồn) |
| --- | --- | ---: | ---: | ---: |
| 03:00:00 | 12.400 / 65.536 | 42 | 5 | 2 |
| 03:07:00 | 64.900 / 65.536 | 412 | 312 | 77 |
| 03:08:00 | 65.200 / 65.536 | 610 | 499 | 112 |
| 03:10:00 | 28.000 / 65.536 | 615 | 500 | 113 |

**Chỉ lấy số cuối không đủ**: counter thường cộng dồn từ lúc khởi động hoặc reset của subsystem. Giữa `03:00` và `03:07`:

\[
\Delta\mathrm{insert\_failed}=412-42=370
\]

\[
\Delta\mathrm{drop}=312-5=307,\qquad
\Delta\mathrm{early\_drop}=77-2=75
\]

Trong khoảng 7 phút đó có **mức tăng** các chỉ số thất bại/drop đi cùng occupancy tăng tới khoảng 99%. Đây là bằng chứng tốt để **điều tra áp lực bảng**; vẫn phải kiểm tra log nguyên nhân, định nghĩa counter và dòng gói bị ảnh hưởng. Ở mốc `03:10` count đã giảm không có nghĩa incident lúc `03:07` chưa từng xảy ra.

### Các counter thường dùng và giới hạn suy luận

| Counter/dấu hiệu | Ý nghĩa vận hành thường gặp | Cần tránh kết luận |
| --- | --- | --- |
| `insert_failed` | Kernel không chèn được entry mới trong những điều kiện nhất định | Không mặc định mọi thất bại đều do `nf_conntrack_max`; so với log/khả năng allocation |
| `drop` | Bộ theo dõi đã drop gói vì lý do thuộc đường xử lý conntrack trên bản kernel đó | Không đồng nghĩa tất cả drop mạng; ACL/NIC/app có counters riêng |
| `early_drop` | Một số triển khai loại entry sớm khi có áp lực cấp phát | Không đồng nghĩa kernel dọn mọi phiên cũ, không cho biết chính xác ứng dụng nào mất |
| `invalid` | Packet bị phân loại invalid trong logic tracking | Có thể do sequence, path, offload, timeout, policy; không tự chứng minh attack |
| `search_restart`/`clash_resolve` (nếu có) | Dấu hiệu hoạt động bảng/hash và tranh chấp tùy phiên bản | Không biến thành cảnh báo table full nếu thiếu dẫn chứng |
| Kernel message `table full, dropping packet` | Cảnh báo trực tiếp của kernel về bảng đầy tại nơi phát log | Có thể bị rate-limit; vắng message không chứng minh không xảy ra |

Lưu ý **per-CPU counters**: muốn tổng hợp, cần cộng các trường tương ứng từ **cùng hệ thống và cùng thời điểm**. Nếu hệ thống reboot, module reset hoặc bộ đếm overflow, một delta âm có thể do reset chứ không phải “drop âm”. Ghi boot ID/reboot thời điểm nếu có trong telemetry; không cộng các cửa sổ trước và sau reset như thể là một chuỗi liên tục.

### Mẫu quan sát không thay đổi trạng thái

~~~bash
# Tại gateway: ba snapshot ngắn cách nhau 5 giây, mỗi lần có UTC timestamp
for i in 1 2 3; do
  date -u '+snapshot=%Y-%m-%dT%H:%M:%SZ'
  printf 'count='
  sysctl -n net.netfilter.nf_conntrack_count
  printf 'max='
  sysctl -n net.netfilter.nf_conntrack_max
  sudo conntrack -S
  sleep 5
done
~~~

Đây chỉ là **ví dụ thu mẫu ngắn**, không phải hệ thống giám sát đầy đủ. Công cụ và quyền khác nhau; nếu command đọc quá tốn chi phí trên gateway bận, ưu tiên metrics exporter/telemetry có sẵn thay vì tăng chu kỳ đo. Ghi kết quả snapshot gần thời điểm kết nối lỗi, đừng giả định counter tăng từ giờ trước có liên quan incident hiện tại.

## 8. Xem bảng cụ thể nhưng hạn chế tác động và lộ dữ liệu

Khi cần biết **flow nào đang giữ entry**, dùng conntrack-tools nếu có quyền:

~~~bash
# Có thể tốn tài nguyên trên bảng lớn: chỉ chạy khi thật sự cần
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Lọc theo IP nguồn và đích của flow đang điều tra nếu tool hỗ trợ
sudo conntrack -L -p tcp -s 10.30.1.25 -d 198.51.100.20

# Xem các sự kiện conntrack trong cửa sổ ngắn (Ctrl+C để dừng)
# Chú ý event delivery có thể mất sự kiện khi tải lớn.
sudo conntrack -E -p tcp -o timestamp
~~~

**Quan trọng:** trên một số phiên bản, tùy chọn lọc của `conntrack -L` có thể vẫn cần duyệt lượng lớn entry ở kernel/userspace. **Không** lặp lệnh dump toàn bảng mỗi giây trên thiết bị đang căng, và không lưu hàng triệu bản ghi nhạy cảm chỉ để tính tỷ lệ lấp đầy. Ưu tiên:

- Metric `count/max` + delta counters để phát hiện áp lực.
- Telemetry phân nhóm flow theo IP/protocol/zone/timeout do hệ thống đã triển khai, nếu có.
- Lọc **đúng nguồn/đích** và đọc một vài entry mẫu để xác minh loại state.
- Capture theo 4-tuple tại ranh giới bị ảnh hưởng, không capture toàn mạng kéo dài.

### Một entry NAT minh họa

~~~text
tcp 6 110 ESTABLISHED \
src=10.30.1.25 dst=198.51.100.20 sport=52346 dport=443 \
src=198.51.100.20 dst=203.0.113.10 sport=443 dport=61001 \
[ASSURED] mark=0 use=1
~~~

Đây là **mẫu khái niệm rút gọn**; output có thể khác theo kernel, phiên bản, flags, zone, NAT và format:

1. `tcp 6`: TCP có IP protocol number 6.
2. `110`: số giây timeout còn lại theo logic của entry tại thời điểm đọc; không phải tuổi đời từ lúc tạo.
3. `ESTABLISHED`: trạng thái TCP trong bộ theo dõi; **không tự chứng minh TLS hay HTTP khỏe**.
4. Tuple đầu cho biết `10.30.1.25:52346 → 198.51.100.20:443`.
5. Tuple thứ hai cho biết **reply direction** tương ứng `198.51.100.20:443 → 203.0.113.10:61001`; ở ví dụ SNAT, gateway sẽ chuyển gói reply về private tuple.
6. `[ASSURED]` có thể chỉ flow đã đủ bằng chứng hai chiều theo logic conntrack để có chính sách lưu giữ khác; **không có nghĩa bất tử**.

### UNREPLIED không phải kết luận server hỏng

~~~text
udp 17 24 src=10.30.1.25 dst=198.51.100.53 sport=54000 dport=53 \
src=198.51.100.53 dst=203.0.113.10 sport=53 dport=61002 [UNREPLIED]
~~~

`UNREPLIED` nghĩa là **conntrack tại thiết bị đó chưa quan sát reply phù hợp** tại thời điểm đọc. Chưa thể xác định server không gửi trả: reply có thể đi đường khác, bị drop upstream, đến gateway sai interface, timeout trước khi quan sát hoặc bị NAT/filter khác chặn. Chỉ từ `UNREPLIED` cũng không đủ gọi đó là “UDP SYN-SENT”: UDP **không** có TCP handshake.

### Nhìn timeout cho đúng

- UDP có các timeout khác nhau tùy logic/hướng flow, một số Linux thường có `nf_conntrack_udp_timeout` và `nf_conntrack_udp_timeout_stream`. Chữ “stream” trong tên tham số **không** biến UDP thành TCP.
- TCP conntrack có timeout phụ thuộc state, ví dụ `nf_conntrack_tcp_timeout_established`, `nf_conntrack_tcp_timeout_time_wait`; tên/giá trị cụ thể có thể thay đổi theo phiên bản/cấu hình.
- Timeout còn lại có thể **được refresh** bởi gói hợp lệ; một entry giữ ở mức cao có thể là **traffic đang hoạt động bình thường**, không phải “không bao giờ hết hạn”.
- Nếu flow có offload/zone/timeout object đặc biệt, đừng giả định mọi entry tuân một sysctl mặc định.

~~~bash
# ĐỌC các timeout phổ biến nếu kernel có hỗ trợ; không dùng sysctl -w
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_timeout_time_wait
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
~~~

Chỉ cân nhắc tuning timeout sau khi phân loại được flow, nhu cầu ứng dụng (WebSocket, media, VPN, QUIC), thông số NAT/keepalive và rủi ro xóa state hợp lệ. **Giảm timeout quá thấp có thể làm gián đoạn kết nối đang hoạt động ít traffic**; nâng quá cao có thể giữ entry không cần thiết và làm áp lực nặng hơn.

## 9. Kernel logs, firewall và thời điểm thực sự xảy ra drop

Khi nghi bảng đầy, cần xem **log và counters trong cùng khoảng thời gian**, tốt nhất ở đúng gateway:

~~~bash
# Lọc kernel logs trong cửa sổ sự cố, thời gian theo timezone của host
sudo journalctl -k \
  --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' \
  --no-pager | grep -iE 'nf_conntrack|table full|dropping packet'

# Chỉ xem rule/counter; có thể chứa cấu hình nhạy cảm
sudo nft list ruleset

# Link/NIC counters liên quan điểm capture
ip -s link show dev eth0
~~~

Không thấy dòng `table full` **không đủ bác bỏ**: thông báo có thể bị rate-limit, logs không còn trong retention, container không nhìn thấy kernel host hoặc thiết bị sử dụng datapath khác. Ngược lại, thấy log full tại `10:00` **không đủ giải thích** lỗi HTTP xảy ra `10:30` nếu bảng đã ổn định từ `10:05`.

**Cần tách các loại drop:**

| Điểm drop | Bằng chứng phù hợp | Khác với table full ở chỗ nào? |
| --- | --- | --- |
| Netfilter conntrack | `insert_failed`/`drop`, kernel log, ingress có packet nhưng không đi tiếp | Không cấp/giữ được state theo cơ chế tracking |
| Firewall ACL/policy | Rule counter/log theo source/dst/port/proto | Có thể chủ ý reject/drop dù conntrack còn chỗ |
| NAT port allocation | NAT allocation logs, public tuple/port utilization, translation failure | Có thể cạn cổng SNAT dù count còn thấp |
| NIC/queue congestion | Link drops, errors, qdisc stats, packet capture | Packet có thể mất trước/sau conntrack |
| Server/listener | SYN tới server, RST hoặc SYN backlog pressure | Gateway chuyển được gói nhưng endpoint chưa xử lý |
| DNS/resolver | Lookup timeout trước khi có TCP SYN | Chưa có flow TCP/443 để kiểm chứng |

Trong môi trường dùng `iptables` thay `nftables`, có thể đọc counters qua công cụ phù hợp nếu được phê duyệt. **Không chỉnh rule, reset counters, xóa tracking state hoặc thay NAT policy** trong pha thu chứng cứ; làm vậy có thể che nguyên nhân và làm gián đoạn người dùng.

## 10. Đặt packet capture tại hai phía để chứng minh ranh giới lỗi

Giả sử gateway G1 chạy Linux NAT44, client `10.30.1.25:52346` kết nối server `198.51.100.20:443`. Khi có quyền và đã biết đúng interface, đặt capture đồng thời:

~~~bash
# LAN ingress của NAT: flow private từ client
sudo tcpdump -i lan0 -nn -tttt -c 100 \
  'tcp and host 10.30.1.25 and host 198.51.100.20 and port 443'

# WAN egress của NAT: flow public sau khi SNAT
sudo tcpdump -i wan0 -nn -tttt -c 100 \
  'tcp and host 198.51.100.20 and port 443'

# Client hoặc server: kiểm tra riêng TCP state/handshake nếu cần
ss -tan state syn-sent
~~~

`lan0`/`wan0` là **tên giả định**. Phải dùng interface thực tế. Khi WAN có nhiều flow, lọc thêm **public IP/port đã thấy**, đồng thời ghi NAT mapping để ghép được private 4-tuple với public 4-tuple. Nếu lưu lượng chạy **container, VRF, bridge, overlay, NAT64 hoặc hardware offload**, điểm capture/địa chỉ nhìn thấy sẽ khác; **không thấy packet** có thể chỉ vì filter/interface sai.

### Ma trận suy luận ingress/egress

| Client capture | NAT LAN ingress | NAT WAN egress | Server ingress | Kết luận có thể bảo vệ |
| --- | --- | --- | --- | --- |
| SYN được phát | Không thấy SYN | Không thấy | Không thấy | Kiểm tra link/client route/firewall trước G1 và điểm capture |
| SYN được phát | Có SYN | Không thấy SYN sau SNAT | Không thấy | Vùng nghi vấn ở G1: conntrack, NAT, firewall, route, offload hoặc capture |
| SYN được phát | Có SYN | Có SYN | Không thấy SYN | Điều tra WAN/upstream/route và capture phía server |
| SYN được phát | Có SYN | Có SYN | Có SYN, server phát SYN/ACK | Xem **chiều về**, listener, NAT reply tuple; chưa kết luận client đã nhận |
| SYN và SYN/ACK về client | Có handshake hai chiều | Có handshake hai chiều | Server đã nhận ACK | TCP thiết lập xong; nếu HTTP lỗi, chuyển sang TLS/HTTP/upstream |

Trong dòng “LAN có SYN, WAN không có”, kết luận table full chỉ mạnh nếu **cùng lúc** `count/max` cao, insert/drop counter tăng, có log/counter liên quan và không tìm thấy lý do firewall/route khác. Không được dùng một màn hình `tcpdump` trống làm nguyên nhân kết luận.

### NAT thay đổi tuple: tránh ghép nhầm

~~~text
LAN trước SNAT:
  10.30.1.25:52346      -> 198.51.100.20:443 SYN

WAN sau SNAT:
  203.0.113.10:61001   -> 198.51.100.20:443 SYN

WAN chiều trả về:
  198.51.100.20:443    -> 203.0.113.10:61001 SYN/ACK

LAN sau reverse translation:
  198.51.100.20:443    -> 10.30.1.25:52346 SYN/ACK
~~~

Nếu chỉ lọc `10.30.1.25` ở WAN, bạn sẽ không thấy packet sau SNAT, rồi dễ kết luận sai “G1 làm rơi SYN”. Tương tự, flow qua **proxy/LB** có thể mở một kết nối TCP thứ hai với source IP/port mới; không thể ghép nó chỉ bằng cổng 443 mà bỏ qua request ID hoặc mapping.

## 11. Phân biệt ba dạng “hết tài nguyên kết nối”

| Hiện tượng | Tài nguyên đang giới hạn | Dấu hiệu mạnh | Điều không nên sửa nhầm |
| --- | --- | --- | --- |
| **Conntrack table exhaustion** | Entry/state của Netfilter conntrack | Count gần max + insertion/drop tăng + log đầy + gói mới bị mất ở gateway | Không chỉ tăng SYN backlog trên server |
| **SNAT port exhaustion** | Public source IP:port khả dụng theo chính sách NAT và peer/protocol | NAT allocation failure/port utilization, một số đích/tuple bị ảnh hưởng dù count không cao | Không mặc định tăng `nf_conntrack_max` |
| **Server accept/SYN backlog pressure** | Hàng đợi phía listener/kernel TCP server | SYN tới server, SYN/ACK retransmit, accept queue/ListenDrops tăng | Không tăng NAT table khi gateway vẫn chuyển SYN bình thường |

Ngoài ra còn **client ephemeral port exhaustion**, giới hạn file descriptors/process, conntrack ở upstream ISP, số connection tối đa của LB, firewall rule drop hoặc application connection pool. Một thông báo “too many connections” từ database/proxy không tự nói về `nf_conntrack` của gateway.

### Cạn cổng nguồn NAT (SNAT) không có một con số tuyệt đối chung

Số port sử dụng được phụ thuộc giao thức, public IP pool, nguồn/đích và thuật toán của NAT, cổng đã giữ, port ranges, endpoint-dependent mapping, policy/collision. Không thể đơn giản nhân “65.535 × số IP” để khẳng định năng lực thực cho mọi workload. Muốn chẩn đoán phải đọc telemetry NAT port utilization/translation failures và bản đồ tuple của thiết bị thực.

## 12. Từ quan sát đến nguyên nhân: quy trình 8 bước

~~~mermaid
flowchart TD
    A["Kết nối mới bị timeout hoặc UDP lỗi"] --> B["Xác định flow, nguồn/đích, IP thực và giờ"]
    B --> C["Tìm gateway/namespace thực dùng conntrack"]
    C --> D["Đọc count/max và counter snapshot trước/sau"]
    D --> E{"Count sát max hoặc insertion/drop tăng?"}
    E -->|"Có"| F["Tìm kernel log, top flow/timeout, áp lực conntrack"]
    E -->|"Không"| G["Kiểm tra NAT port, ACL, route, server, app"]
    F --> H["Capture LAN/WAN và đối chiếu tuple cùng thời điểm"]
    G --> H
    H --> I{"Packet vào G1 nhưng không ra vì tracking?"}
    I -->|"Bằng chứng mạnh"| J["Điều tra nguồn tạo entry, timeout, dung lượng và cách giảm áp lực"]
    I -->|"Chưa rõ"| K["Mở rộng capture/log để loại giả thuyết khác"]
    J --> L["Phương án thay đổi có phê duyệt, đo lại và giám sát"]
    K --> L
~~~

**Bước 1 — Chốt triệu chứng thực.** Một API từ pod A báo `connect timeout` hay `HTTP 504`? DNS/TCP/TLS đã tới đâu? Ghi source IP:port, IP đích, port, IP family, request ID và timestamp UTC.

**Bước 2 — Xác định đường mạng.** Route, LB/proxy/NAT nào thực sự xử lý luồng, có SNAT/DNAT, nhiều NAT tầng, VRF/netns, offload hay Kubernetes node? Đừng nhầm máy quản trị với thiết bị tracking.

**Bước 3 — Đo count/max có thời gian.** Ưu tiên telemetry liên tục hoặc vài snapshot ngắn đúng cửa sổ lỗi; lưu các mốc UTC. So baseline theo giờ cao điểm trước khi kết luận “bất thường”.

**Bước 4 — Tính delta counters.** Thu `conntrack -S` cùng thời điểm. Ghi counter reset/reboot, CPU và tên counter có thực trong kernel. Nếu `insert_failed/drop/early_drop` tăng cùng incident, ưu tiên nhánh conntrack.

**Bước 5 — Đọc kernel/firewall logs.** Tìm `table full`, allocation failure, rule drops và sự kiện thay cấu hình; log không có không đủ phủ định.

**Bước 6 — Khoanh chặng bằng capture.** SYN vào LAN, SYN ra WAN? SYN/ACK trả lại? Dùng mapping trước/sau NAT; đồng bộ đồng hồ và ghi uncertainty.

**Bước 7 — Giải thích vì sao lượng entry cao.** Phân loại protocol, top talkers, destinations, thời hạn entry, retry burst, connection reuse, bot/scanning hay thay đổi sau deploy. Cần chứng cứ để tránh gọi lưu lượng hợp lệ là tấn công.

**Bước 8 — Đề xuất và xác nhận có kiểm soát.** Chỉ cân nhắc điều chỉnh nguồn tạo connection, pool/reuse, phân tải gateway, policy hợp lệ, timeout hay sức chứa bảng khi đã định lượng tác động; đo lại error rate, insertion/drop, CPU/RAM, NAT port và khả năng end-to-end TCP/TLS/HTTP.

## 13. Theo dõi và xử lý an toàn

### 13.1. Theo dõi có giá trị hơn một snapshot

Một dashboard đáng tin cậy nên có:

- `nf_conntrack_count`, `nf_conntrack_max` và **occupancy %** theo đúng gateway/namespace.
- Tốc độ **entry mới/giây** và **entry bị xóa/hết hạn/giây** nếu telemetry có, phân nhóm TCP/UDP/ICMP.
- **Tốc độ tăng counters** `insert_failed`, `drop`, `early_drop` và số lần log `table full`.
- TCP connect success/timeout, SYN retransmission, DNS/UDP success, HTTP 5xx và p95/p99 (nếu đủ mẫu).
- NAT port utilization/translation failures, CPU, RAM/slab, NIC/link drops, firewall rule counters.
- Mốc deploy/app retries, autoscaling, thay đổi NAT/firewall/route, reboot và clock offset.

Một alert ví dụ có thể kích hoạt khi **occupancy duy trì trên ngưỡng vận hành đã thẩm định** *và/hoặc* **rate của insertion failure/drop tăng**. Không có ngưỡng 80% hay 90% phù hợp mọi hệ thống: cần phụ thuộc tốc độ tạo flow, biến động tải và khả năng mở rộng. Dùng điều kiện thời gian/hysteresis để tránh một spike một giây gây báo động giả.

### 13.2. Các thay đổi chỉ làm sau khi xác định nguyên nhân

| Phương án | Khi nào có thể cân nhắc | Rủi ro nếu làm theo phỏng đoán |
| --- | --- | --- |
| Giảm connection churn/retry storm, dùng connection reuse/pooling | App đang mở quá nhiều flow mới không cần thiết | Thay app sai có thể tăng lỗi hoặc kéo dài phiên |
| Dàn tải qua gateway hoặc public NAT IP pool | Một nút/địa chỉ đang quá tải hoặc cạn port | Phức tạp route/return path, stateful failover |
| Điều chỉnh timeout conntrack theo workload | Có bằng chứng entry giữ quá lâu so nhu cầu | Quá ngắn ngắt phiên idle hợp lệ; quá dài giữ state gây full |
| Nâng `nf_conntrack_max` sau capacity planning | Có memory/headroom phù hợp và bottleneck là giới hạn entry | Tăng memory/CPU/hash pressure; không sửa NAT port exhaustion |
| Thay policy theo nguyên tắc tối thiểu | Rule đang drop traffic hợp lệ đã xác định | Mở rộng ACL làm tăng bề mặt tấn công, không giải quyết full |
| Scale/hạn chế nguồn tạo connection bất thường | Có bằng chứng client/retry/deploy tạo bùng nổ flow | Chặn nhầm traffic hợp lệ hoặc che lỗi upstream |

**Không thực hiện trong pha đọc chứng cứ:** `conntrack -F` (flush), `conntrack -D` (delete), `sysctl -w ...nf_conntrack_max=...`, thay timeout/rule hoặc restart network/firewall. Đây là những thao tác **có thể làm mất state của các luồng đang hoạt động**. Nếu một thay đổi được phê duyệt, cần kế hoạch rollback và so số liệu trước/sau, không chỉ một phép ping thành công.

### 13.3. Memory/headroom không suy từ count đơn giản

Mỗi conntrack entry có bộ nhớ/overhead thay đổi theo kernel build, extensions/NAT/helper/labels, slab allocation và workload. Không sử dụng một phép nhân “count × 320 byte” như định mức chắc chắn. Theo dõi memory/slab, packet processing CPU và khả năng chịu tải thực trước khi thay giới hạn. Một max lớn nhưng không đủ RAM/CPU có thể khiến sự cố chuyển từ “table full” sang memory pressure hoặc latency.

## 14. Các bối cảnh có thể đánh lừa kết luận

### 14.1. Kubernetes, container và network namespace

Pod, node, CNI, kube-proxy, eBPF datapath, service mesh và egress gateway có thể dùng conntrack tại các điểm khác nhau. Lệnh `conntrack -C` chạy trong container hoặc node **không tự đại diện** cho mọi luồng trong cluster. Cần biết:

- Pod dùng IP nào, SNAT ở node hay egress gateway?
- Luồng có qua iptables/nftables conntrack hay datapath eBPF/offload khác?
- Namespace/zone nào chứa entry? Bản ghi nhìn từ host tương ứng nguồn/đích sau NAT nào?
- Retry từ nhiều replicas có làm flow creation rate tăng bất ngờ?

Không chạy dump hoặc thay sysctl trên toàn cluster nếu chỉ một pod báo lỗi. Thu scope từ pod/site/zone bị ảnh hưởng và đối chiếu node gateway cụ thể.

### 14.2. Windows client và NAT không phải Linux

Windows có thể dùng `Get-NetTCPConnection` và `Test-NetConnection` để xác minh **client TCP**, nhưng **không đọc được nf_conntrack của một Linux gateway từ đó**:

~~~powershell
# Trên client Windows; chỉ đọc hoặc gửi một TCP probe
Get-NetTCPConnection -State SynSent,Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State

Test-NetConnection -ComputerName 10.60.20.15 -Port 443 -InformationLevel Detailed
route print
~~~

Nếu NAT là firewall appliance/cloud gateway hoặc Windows NAT service, phải dùng **session table/counter của chính nền tảng đó**; tên counter, timeout và thuật toán NAT có thể khác Linux Netfilter. Không khẳng định `nf_conntrack_count/max` tồn tại trên mọi thiết bị.

### 14.3. BGP/ECMP hoặc route bất đối xứng

Một flow có thể rời qua gateway A và trả về gateway B, trong khi tracking state chỉ được giữ ở A. Gateway B drop reply do **thiếu state** dù bảng cả hai **chưa đầy**. Dấu hiệu là SYN đi và SYN/ACK về khác path, firewall log `INVALID`/policy drop hoặc conntrack entry chỉ ở một bên. Cần đối chiếu route hai chiều, NAT mapping và thiết kế state synchronization; nâng `nf_conntrack_max` ở A không sửa lỗi bất đối xứng.

### 14.4. QUIC/UDP ngắn hạn và session idle

UDP traffic có thể tạo nhiều entry khi ứng dụng gửi tới nhiều server IP:port; không có TCP handshake để xác nhận ứng dụng còn sống. Một client gửi UDP mới sau timeout có thể **tạo lại mapping**. Kết quả “UDP hoạt động sau khi gửi lại” không chứng minh state cũ tồn tại. Nếu nghi idle timeout, dùng server-side probe đến mapping cũ trong lab có kiểm soát; nếu nghi table full, xem **count/counters + thất bại khi tạo flow mới**.

## 15. Tình huống phân tích theo chứng cứ

### Tình huống A — Conntrack gần đầy và kết nối mới timeout

**Dữ kiện:** Trong 3 phút sau deploy, lượng TCP flow mới/giây tăng gấp 8; `nf_conntrack_count` từ 25.000 lên 65.000 trên max 65.536. `insert_failed` tăng 700, kernel log nhiều cảnh báo `table full`. Capture tại G1 thấy SYN từ client tới LAN ingress; trong các lần lỗi, không thấy SYN ra WAN, và firewall policy không có rule DROP tương ứng. Các TCP connection cũ tiếp tục truyền.

**Kết luận tạm:** Bằng chứng **mạnh** cho thấy khả năng cấp conntrack entry mới của G1 bị căng/thất bại trong đúng cửa sổ, dẫn tới một phần kết nối mới không được chuyển tiếp. **Chưa biết** phần tăng đến từ app retry, client thực hay traffic không hợp lệ.

**Bước tiếp:** phân loại nguồn tạo flow theo 4-tuple/protocol và deploy diff, đo retry rate, conntrack timeout distribution, CPU/memory và NAT port. Nếu app tạo hàng loạt TCP mới hợp lệ do pool disabled, khắc phục ở nguồn tạo churn có thể phù hợp hơn chỉ tăng max.

### Tình huống B — Count thấp nhưng NAT translation thất bại

**Dữ kiện:** Count 18.000/65.536, `insert_failed` không tăng; client kết nối tới một đối tác cụ thể bắt đầu timeout. NAT gateway báo cạn public source ports trong nhóm mapping được cấu hình cho IP/protocol/đích đó.

**Kết luận:** Không có bằng chứng bảng conntrack toàn cục đầy; triệu chứng phù hợp **SNAT port exhaustion** ở phạm vi đích/public IP. **Bước tiếp:** kiểm tra port pool, mapping collision, connection reuse, khả năng thêm egress IP theo chính sách và tác động NAT. Không sửa bằng cách tăng `nf_conntrack_max`.

### Tình huống C — Bảng không đầy, SYN/ACK quay về gateway khác

**Dữ kiện:** SYN rời G1 sau SNAT, server phát SYN/ACK. Route về đi G2; G2 log packet thiếu state, drop. Cả G1/G2 có count dưới 50% max.

**Kết luận:** Vấn đề ở **đường về bất đối xứng/state sharing**, không phải full table. **Bước tiếp:** so ECMP/policy routing/NAT mapping, state synchronization và path design; lấy capture ở G1/G2 trong cùng 4-tuple.

### Tình huống D — HTTP 504 dù TCP/TLS kết nối mới bình thường

**Dữ kiện:** Trên VIP proxy, TCP handshakes đến proxy và TLS verify PASS; HTTP 504 tăng, upstream/backend latency p95 tăng. Gateway conntrack count ổn và insertion counters không tăng.

**Kết luận:** Chưa có bằng chứng conntrack table exhaustion. Nên ưu tiên upstream queue, application logs, backend network và HTTP retries. Một số lỗi dữ liệu sau kết nối vẫn có thể liên quan packet loss, nhưng phải xác minh bằng capture/retransmission, không quy hết cho bảng conntrack.

## 16. Bài lab đọc dữ liệu giả lập

Đọc bộ số liệu **giả định** của G1 bên dưới. Không cần thay cấu hình hoặc tạo tải lên hệ thống thật.

~~~text
Gateway G1, IPv4 SNAT; nf_conntrack_max = 65536
App client 10.30.1.25 → API 198.51.100.20:443
Tất cả timestamp UTC; counters cộng dồn từ cùng một boot

03:00:00 count=12400 insert_failed=42  drop=5   early_drop=2
03:06:50 count=63500 insert_failed=80  drop=37  early_drop=12
03:07:00 count=64900 insert_failed=412 drop=312 early_drop=77
03:07:10 count=65150 insert_failed=532 drop=419 early_drop=96
03:10:00 count=28000 insert_failed=615 drop=500 early_drop=113

03:07:01 APP: connect timeout, 10.30.1.25:52346 -> 198.51.100.20:443
03:07:01 G1_LAN: SYN ingress, orig tuple 10.30.1.25:52346 -> 198.51.100.20:443
03:07:01 G1_WAN: no matching SYN observed in capture window
03:07:01 KERNEL: nf_conntrack: table full, dropping packet
03:07:02 APP: existing TCP connection 10.30.1.25:52201 still exchanges data
03:07:12 APP: TCP new connection from same client succeeds
~~~

### Câu hỏi

**Câu 1.** Tại `03:07:00`, bảng lấp đầy khoảng bao nhiêu phần trăm? Có thể kết luận mọi gói đều bị drop không?

*Đáp án:* `64.900/65.536 ≈ 99,0%`. Không. Table occupancy không phải tỷ lệ mất gói; một số entry cũ vẫn chuyển traffic và gói khác có thể hoạt động.

**Câu 2.** Từ `03:06:50` đến `03:07:10`, `insert_failed`, `drop` và `early_drop` tăng bao nhiêu?

*Đáp án:* `insert_failed = 532−80 = 452`; `drop = 419−37 = 382`; `early_drop = 96−12 = 84`. Đây là **delta của counters** trong 20 giây, không phải 452 TCP connection của ứng dụng đã fail một cách chắc chắn.

**Câu 3.** Vì sao câu “G1 bị đầy tại `03:07:01`” có bằng chứng mạnh hơn câu “count cao nên chắc lỗi G1”?

*Đáp án:* Có **nhiều nguồn khớp thời gian**: gần max, insertion/drop tăng, kernel thông báo table full, SYN đến G1 LAN nhưng không thấy SYN ra G1 WAN; còn phải kiểm tra đúng điểm capture, NAT mapping và policy để củng cố nguyên nhân riêng cho flow đó.

**Câu 4.** TCP connection cũ vẫn trao đổi dữ liệu có phủ định table full không?

*Đáp án:* Không. Các flow đã có entry có thể tiếp tục xử lý trong khi tạo entry mới thất bại. Ngược lại, không phải tất cả flow cũ đều được đảm bảo khi áp lực cao hoặc thiết bị có cơ chế dọn sớm.

**Câu 5.** Nếu tại `03:10:00` count giảm còn 28.000, có được xóa kết luận về incident trước đó không?

*Đáp án:* Không. Metrics và log theo thời gian cho thấy tại cửa sổ `03:07` đã có áp lực/thất bại. Điểm đo sau khi tải giảm không phản ánh trạng thái trước.

**Câu 6.** Đề xuất “tăng ngay `nf_conntrack_max` gấp 4 lần” đã đủ căn cứ chưa?

*Đáp án:* Chưa. Phải định danh nguồn tăng flow, memory/slab/CPU, NAT port pool, offload, khả năng phân tải và rủi ro tăng max; thực hiện change có phê duyệt cùng tiêu chí kiểm tra/rollback.

**Câu 7.** Nếu capture WAN không có SYN vì bộ lọc vẫn tìm IP private `10.30.1.25`, kết luận table full từ capture có còn tin cậy không?

*Đáp án:* Không. SNAT đổi source thành public IP:port. Phải sửa điểm lọc, đối chiếu mapping/tuple và kiểm tra SYN thực ở WAN.

**Câu 8.** Nếu một flow mới đã TCP established nhưng TLS báo `certificate verify failed`, có nên tiếp tục ưu tiên table full cho riêng flow này không?

*Đáp án:* Không có bằng chứng bảng đầy là nguyên nhân trực tiếp của lỗi certificate validation. Với flow đã TCP established, phân tích SAN/SNI, chain, trust store và clock; vẫn có thể giám sát conntrack như điều kiện hạ tầng chung.

### Mẫu báo cáo kết luận từ lab

> **Triệu chứng:** Kết nối TCP mới tới API từ client `10.30.1.25` chập chờn timeout vào khoảng `03:07 UTC`, trong khi một số phiên đã thiết lập vẫn hoạt động.
>
> **Đã quan sát:** Trên G1, `count/max≈99%`; `insert_failed/drop/early_drop` tăng mạnh giữa `03:06:50–03:07:10`; kernel có log `table full`. Capture LAN thấy SYN của luồng lỗi, WAN chưa quan sát được SYN tương ứng. Cần xác nhận WAN filter đã tính SNAT và clock các nguồn khớp.
>
> **Kết luận tạm:** Bằng chứng **phù hợp mạnh** với conntrack G1 chịu áp lực/cấp phát entry thất bại gây mất một số kết nối mới trong cửa sổ incident. Chưa biết nguyên nhân gốc tạo flow đột biến và chưa loại trừ toàn bộ giới hạn NAT port, firewall khác hoặc lỗi capture cho từng flow.
>
> **Hành động tiếp:** Phân loại nguồn tạo flow, so deploy/retry, log/metrics NAT port và CPU/RAM; kiểm chứng tại hai phía G1. Sau khắc phục được phê duyệt, đo lại tỷ lệ TCP connect, lỗi HTTP, count/max và counter delta trong điều kiện tải tương đương.

## 17. Các lỗi suy luận cần tránh

| Sai lầm | Vì sao sai | Hành động đúng |
| --- | --- | --- |
| “Count gần max nên mọi kết nối đã chết” | Bảng occupancy không phải tỷ lệ drop | Xem delta counters, log, success rate và capture |
| “Có counter drop = 10.000 tức là 10.000 request hiện tại lỗi” | Counter cộng dồn, không nhất thiết ánh xạ 1:1 request | So delta theo cửa sổ, loại reboot/reset và ghép flow |
| “Một ảnh chụp count thấp chứng minh chưa từng full” | Spike có thể xuất hiện trước snapshot | Telemetry liên tục và log timestamp |
| “Không thấy `table full` trong journal nên không full” | Log rate-limited, retention hoặc khác node | Counters/pcap ở đúng thiết bị |
| “NAT không ra WAN nên chắc conntrack đầy” | ACL, route, NAT port, sai filter/capture cũng gây ra | Kiểm tra mapping, state, logs và packet ở cả hai phía |
| “`UNREPLIED` = server down” | Reply có thể không đi qua device đó | So chiều về, route/ECMP, capture server |
| “`[ASSURED]` nghĩa là UDP chắc chắn khỏe” | Tracking thấy hai chiều không chứng minh app nhận | Xem client socket và ứng dụng |
| “Tăng max luôn giải quyết được” | Có thể là port exhaustion, server backlog, thiếu RAM | Capacity plan và điều tra đúng bottleneck |
| “Giảm timeout cho tất cả flow là an toàn” | Hỏng các phiên idle hợp lệ, QUIC/media/VPN | Định lượng workload và thử có phê duyệt |
| “Flush conntrack cho bảng trống là sửa xong” | Có thể phá session hiện tại, che triệu chứng và tái phát | Không flush theo phỏng đoán; xử lý nguyên nhân tạo flow |
| “IP private phải thấy trên WAN sau SNAT” | NAT có thể đổi địa chỉ/cổng | Ghép original/reply tuple và public mapping |
| “Đếm conntrack trên container = bảng cloud NAT” | Bảng ở thiết bị/namespace khác | Đo đúng egress gateway/NAT/zone thực |

## 18. Checklist và mẫu biên bản incident

### Checklist vận hành

1. **Xác nhận flow:** app/host/pod/namespace, hostname, IP thực, port, IPv4/IPv6, request ID và thời gian UTC.
2. **Xác nhận đường:** route/VPN/LB/NAT/firewall, IP egress, SNAT/DNAT, point of observation ở G1 và có NAT upstream không.
3. **Count/max:** thu chuỗi trạng thái trong cửa sổ lỗi, occupancy %, số mẫu và baseline theo giờ/tải.
4. **Counter delta:** `insert_failed`, `drop`, `early_drop`, nguồn per-CPU và reset/reboot.
5. **Kernel/policy log:** tìm `table full`, rule DROP/REJECT, NAT allocation failure và các thay đổi gần đó.
6. **Entry samples:** original/reply tuple, TCP/UDP state, flags, timeout; không dump toàn bảng kéo dài.
7. **Packet trace:** cùng flow tại LAN/WAN/server, ghép public/private tuple và SYN/SYN-ACK/ACK; kiểm tra capture interface/filter.
8. **Nguyên nhân cạnh tranh:** NAT port, TCP SYN backlog, client ephemeral ports, ACL, asymmetric route, DNS, TLS, HTTP/backend.
9. **Biện pháp và xác nhận:** giải pháp có phê duyệt, theo dõi RAM/CPU, kiểm tra lại khả năng tạo flow mới và end-to-end API; có rollback.

### Mẫu ghi sự cố có thể tái sử dụng

~~~text
Incident ID, ngày/giờ ISO 8601 UTC và timezone:
Triệu chứng app: connect timeout / RST / DNS / UDP / HTTP:
Nguồn thực (host/pod/namespace) và src IP:port:
Đích hostname, IP thật, port, protocol, SNI:
Route / VRF / proxy / NAT gateways / public egress tuple:
Thiết bị/zone/ns conntrack được đo và phiên bản nếu biết:
Baseline count, max, occupancy, create/delete rate:
Incident count/max, timeline peak, cỡ mẫu, time window:
Conntrack counters trước/sau, delta và counter reset:
Kernel logs: table full? thời gian? rate limit/retention?:
Firewall/NAT port allocation logs và rule counters:
Entry mẫu: original tuple, reply tuple, state, timeout:
Capture LAN/WAN/server: gói nào thấy ở đâu, clock offset:
NAT translation: private → public tuple và đường về:
CPU/RAM/slab, NIC drops, load, recent deploy/retries:
Giả thuyết cạnh tranh và bằng chứng ủng hộ/bác bỏ:
Nguyên nhân tạm/chắc chắn, mức độ tin cậy:
Thay đổi có phê duyệt, tác động, rollback:
Kết quả sau xử lý: errors, count/max, delta, TCP/TLS/HTTP:
Người xác nhận, mốc theo dõi và tồn đọng:
~~~

## 19. Ghi nhớ

**Bảng conntrack gần đầy là một dấu hiệu cần điều tra, không phải bản án cho từng packet.** Muốn chứng minh bảng thiếu khả năng xử lý flow mới, cần kết hợp **`count/max` theo thời gian, delta `insert_failed/drop/early_drop`, kernel log, entry/timeout và gói tin tại cả hai phía gateway**, gắn với đúng client/destination và thời điểm ứng dụng lỗi. Hãy phân biệt **conntrack table exhaustion** với **SNAT port exhaustion**, giới hạn TCP listener, firewall ACL, route bất đối xứng và lỗi TLS/HTTP.

Quy trình ngắn: **chốt flow → tìm đúng gateway/namespace → đo occupancy và counter delta → đọc log/state → capture LAN/WAN đối chiếu original/reply tuple → loại trừ NAT port/ACL/server → xác định nguồn tăng entry → xử lý có phê duyệt và đo lại end-to-end**. Kết quả tốt nhất là một kết luận có bằng chứng, có giới hạn và có cách kiểm tra lại, thay vì tăng bảng hoặc flush state theo phỏng đoán.
