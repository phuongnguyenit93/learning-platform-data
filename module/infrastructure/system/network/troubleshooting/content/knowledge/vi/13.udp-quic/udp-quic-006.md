# Kiểm tra thời hạn ánh xạ NAT đối với luồng UDP

Một ứng dụng gọi thoại hoặc kết nối QUIC hoạt động tốt ngay sau khi khởi tạo, nhưng sau một khoảng **không có lưu lượng** thì phía bên ngoài không gửi dữ liệu về được nữa. Khi ứng dụng phát một gói UDP mới, kết nối lại hoạt động. Triệu chứng này thường khiến người vận hành nghi **ánh xạ NAT (NAT mapping) hết hạn do idle**, nhưng cũng có thể là **UDP firewall state**, chính sách lọc theo endpoint, timeout ứng dụng, thay đổi đường VPN, packet loss hoặc kết nối QUIC bị đóng. Muốn phân biệt, phải đo thời điểm gói cuối cùng, phiên/ánh xạ ở thiết bị NAT và gói ở **cả hai phía**.

Bài thuộc chương **UDP và QUIC** của module `NETWORK_TROUBLESHOOTING`. Trọng tâm là xây dựng **phép thử có thể lặp lại** cho *thời hạn ánh xạ NAT đối với UDP*, không lấy một phép ping hay một lần ứng dụng timeout làm bằng chứng NAT hỏng. Phương pháp liên kết địa chỉ IP/port, định tuyến, capture, conntrack và log ứng dụng giúp khoanh vùng nguyên nhân trước khi đề xuất thay đổi chính sách mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ánh xạ UDP qua NAT, bộ định danh luồng và vai trò của địa chỉ/cổng bên trong – bên ngoài.
- Phân biệt **thời gian sống do không hoạt động của ánh xạ NAT**, **trạng thái firewall**, **timeout của ứng dụng** và **QUIC idle timeout**.
- Thiết kế phép thử gửi **một gói từ client**, sau đó để luồng im lặng và **cho server chủ động gửi lại** từ cùng IP/port để dò thời điểm ánh xạ mất khả năng nhận dữ liệu.
- Đọc `conntrack`, NAT/firewall log, packet capture ingress/egress; nhận diện `UNREPLIED`, `ASSURED` và các bộ đếm timeout mà không suy diễn quá mức.
- Nhận biết NAT rebinding, thay đổi port bên ngoài, CGNAT, NAT nhiều tầng và lý do QUIC có thể cần path validation/keepalive.
- Viết kết luận rõ mức độ chắc chắn và đề xuất phép thử xác nhận thay vì tăng timer hoặc mở UDP tràn lan.

## 2. UDP không có bắt tay TCP, nhưng NAT vẫn phải nhớ đường về

UDP truyền **datagram** mà không có ba bước SYN → SYN/ACK → ACK như TCP. Một socket UDP có thể gửi và nhận nhiều datagram mà không tạo kết nối TCP. Tuy nhiên, một router NAT/firewall có trạng thái vẫn cần **bản ghi tạm** để biết gói trả lời từ mạng ngoài sẽ được chuyển về thiết bị nội bộ nào.

Ví dụ (toàn bộ IP public bên dưới nằm trong **dải tài liệu**, không phải endpoint Internet để thử thật):

| Vị trí | Địa chỉ và cổng | Ý nghĩa |
| --- | --- | --- |
| Client trong LAN | `10.10.1.25:54000` | Socket nội bộ gửi UDP |
| Server bên ngoài | `198.51.100.20:41000` | Đích UDP minh họa trong tài liệu |
| Gateway NAT – phía WAN | `203.0.113.45:62000` | Địa chỉ/cổng nguồn bên ngoài do NAT cấp trong ví dụ |
| Mapping nội bộ ↔ bên ngoài | `10.10.1.25:54000 ↔ 203.0.113.45:62000` | Liên hệ dùng để trả gói về đúng client; điều kiện sử dụng còn tùy endpoint/filter policy |

~~~mermaid
sequenceDiagram
    participant C as Client 10.10.1.25:54000
    participant N as NAT 203.0.113.45:62000
    participant S as Server 198.51.100.20:41000
    C->>N: UDP INIT đến server:41000
    Note over N: Tạo/đổi mapping và state
    N->>S: UDP từ 203.0.113.45:62000
    S-->>N: UDP READY đến 203.0.113.45:62000
    N-->>C: UDP READY đến 10.10.1.25:54000
    Note over C,N: Không gửi gói trong khoảng Δt
    S-->>N: UDP PROBE từ cùng IP:port server
    alt Mapping/filter state còn hợp lệ
        N-->>C: Chuyển PROBE tới 10.10.1.25:54000
    else Mapping đã hết hạn hoặc policy chặn
        Note over N: PROBE có thể bị drop / reject
    end
~~~

**Điểm cốt lõi:** gói UDP đầu tiên **từ trong ra ngoài** thường tạo hoặc làm mới trạng thái NAT. Nếu lâu không có traffic thỏa điều kiện gia hạn, bản ghi có thể bị xóa. Gói **từ ngoài gửi vào tuple bên ngoài cũ** lúc này không còn được NAT chuyển vào đúng socket nội bộ.

Nhưng nếu client lại gửi một datagram mới, NAT có thể **tạo một ánh xạ mới** và kết nối có vẻ đã hồi phục. Vì vậy, chỉ chạy một lệnh “gửi UDP sau 60 giây rồi thấy có phản hồi” **không đo được** ánh xạ cũ có tồn tại suốt 60 giây hay không; chính datagram mới đã có thể tạo trạng thái mới.

## 3. Phân biệt mapping, filtering và nhiều loại timeout

### 3.1. Mapping không đồng nghĩa cho phép mọi peer gửi vào

NAT có hai khía cạnh cần xét riêng:

1. **Mapping (ánh xạ):** chuyển địa chỉ/cổng của một endpoint nội bộ sang địa chỉ/cổng bên ngoài. Thuật toán ánh xạ có thể phụ thuộc **chỉ endpoint bên trong** hoặc cả **địa chỉ/cổng đích bên ngoài**, tùy thiết bị và cấu hình.
2. **Filtering (lọc inbound):** quyết định nguồn bên ngoài nào được phép dùng mapping để gửi về. Thiết bị có thể cho phép mọi địa chỉ nguồn phù hợp mapping hoặc chỉ những **peer IP/port** mà client từng liên lạc.

Đừng thử từ **một server B khác** rồi kết luận mapping đã hết hạn: server B có thể bị **endpoint-dependent filtering** chặn trong khi mapping cho server A vẫn còn. Phép thử lifetime đáng tin cậy nên dùng server gửi PROBE **từ đúng IP và UDP source port** mà client đã liên hệ lúc tạo mapping.

### 3.2. Bốn đồng hồ có thể cùng chạy

| Đồng hồ / trạng thái | Được quản lý bởi | Khi hết hạn có thể xảy ra | Quan sát phù hợp |
| --- | --- | --- | --- |
| **UDP NAT mapping idle timeout** | NAT gateway, router, firewall, CGNAT của ISP | Gói từ bên ngoài tới public tuple cũ không được chuyển về client; gói mới từ client có thể tạo mapping mới | NAT session/mapping log, capture WAN/LAN, thay đổi external tuple |
| **Firewall UDP flow/state timeout** | Stateful firewall hoặc policy engine | Mapping có thể vẫn còn nhưng UDP inbound vẫn bị drop | Firewall session/counter/log, capture trước/sau firewall |
| **Timeout phía ứng dụng** | Game, voice, DNS client, RPC protocol, service | Client/server ngừng chờ phản hồi hoặc bỏ phiên dù NAT vẫn tồn tại | Application logs, request ID, config timers |
| **QUIC idle timeout** | Hai QUIC endpoints theo transport parameters | QUIC đóng connection do không có hoạt động xác nhận trong giới hạn của giao thức | QUIC logs/qlog, kết quả handshake và idle timer |

**Không có một giá trị timeout UDP duy nhất** cho mọi NAT. Một số Linux conntrack thường có các tham số timeout UDP khoảng hàng chục giây đến vài phút, nhưng giá trị **phụ thuộc kernel, cấu hình, trạng thái flow và nhà sản xuất**. CGNAT, thiết bị doanh nghiệp, firewall và gateway nhà mạng có thể áp dụng policy theo port, direction, mức tải hoặc endpoint. Phải **đọc cấu hình thực và đo trên đúng đường đi**; không nên suy từ một con số tìm thấy trên Internet.

### 3.3. “Không hoạt động” nghĩa là gì?

Một NAT có thể gia hạn mapping khi có **packet outbound** từ client; một số thiết bị cũng gia hạn khi có **inbound hợp lệ**, trong khi số khác chỉ cập nhật theo một hướng hoặc loại traffic nhất định. Ngoài ra, có thiết bị sử dụng **thời hạn tối đa tuyệt đối**, không chỉ idle timeout. Vì vậy:

- Ghi **gói cuối cùng đi qua NAT** của chính 4/5-tuple đang thử.
- Phân biệt thời điểm **client gửi gói** với thời điểm **server nhận**, vì đồng hồ khác nhau.
- Không lén gửi “heartbeat” hay gói giám sát từ client trong **cửa sổ im lặng**: chúng có thể làm mới mapping và phá phép đo.
- Không giả định một ICMP ping tới server sẽ gia hạn UDP mapping: ping thuộc giao thức/flow khác.
- Nếu traffic inbound cũng gia hạn mapping, một gói ACK/READY ban đầu từ server có thể **đặt lại mốc idle**; đo từ sau trao đổi khởi tạo cuối cùng.

## 4. Dấu hiệu nhận diện trước khi kết luận NAT hết hạn

| Triệu chứng | Có thể phù hợp NAT idle timeout? | Các nguyên nhân cạnh tranh |
| --- | --- | --- |
| Client chủ động gửi UDP thì nhận được phản hồi; sau im lặng server không chủ động gửi về được | **Có**, đặc biệt khi inbound phụ thuộc mapping cũ | Firewall inbound timeout, application socket đã đóng, route/IP public đổi |
| Server gửi đến public IP:port cũ nhưng WAN NAT thấy gói, LAN không thấy | **Có khả năng**, nếu state đã biến mất | NAT lọc peer khác, ACL, policy, thiết bị NAT khác đang xử lý, capture sai điểm |
| NAT/conntrack entry biến mất đúng trước khi server PROBE tới | **Bằng chứng mạnh** về state hết hạn tại thiết bị đang đo | Có thể có NAT nhiều tầng; mất state ở một tầng không chứng minh tất cả |
| External source port đổi sau khi client phát lại UDP | Có thể là **NAT rebinding** | Nhiều NAT, đường VPN đổi, CGNAT cân bằng tải hoặc mapping phụ thuộc đích |
| QUIC mất kết nối đúng lúc ứng dụng đóng idle session | Không nhất thiết | QUIC idle timeout hoặc server application timeout ngắn hơn NAT |
| Ping/HTTPS vẫn hoạt động trong lúc UDP server-initiated thất bại | Có thể | ICMP/TCP là các flow và policy khác; không chứng minh UDP state tồn tại |
| UDP outbound sau 2 phút vẫn hoạt động | **Không đủ chứng minh** mapping cũ tồn tại | Gói outbound mới đã tạo mapping lại |

Đối với UDP, đôi khi server vẫn gửi được nhưng **client không nhận** vì socket không còn bind vào port nội bộ cũ, hoặc ứng dụng bỏ qua datagram vì session/token không khớp. Vì vậy, hãy xác minh cả **datagram trên NIC**, **socket còn mở** và **log ứng dụng đã nhận dữ liệu**.

## 5. Sơ đồ đo và nguyên tắc đặt điểm bắt gói

Giả sử client `10.10.1.25` nằm sau NAT do tổ chức quản lý, server kiểm thử UDP ở **một máy có IP public thật được phép sử dụng**. Trong bài, các địa chỉ `198.51.100.x` và `203.0.113.x` là **TEST-NET**, chỉ minh họa, tuyệt đối không dùng làm endpoint Internet thực.

~~~mermaid
flowchart LR
    C["(A) Client<br/>10.10.1.25:54000"] --> L["(B) NAT phía LAN<br/>10.10.1.1"]
    L --> W["(C) NAT phía WAN<br/>203.0.113.45:62000"]
    W --> S["(D) Test server<br/>198.51.100.20:41000"]
    S -. "Server-initiated PROBE sau idle" .-> W
    W -. "Chuyển tiếp chỉ khi state/policy cho phép" .-> L
~~~

**Bốn điểm quan sát** (khi có quyền):

1. **Client socket/NIC (A):** có thật đã gửi INIT và còn lắng nghe port nguồn? Có nhận PROBE sau im lặng không?
2. **LAN ingress của NAT (B):** request từ client có tới NAT và response có được NAT chuyển về LAN không?
3. **WAN egress/ingress của NAT (C):** địa chỉ/cổng public được cấp là gì, server PROBE có tới NAT sau khoảng idle không?
4. **Server kiểm thử (D):** server đã nhận INIT đến từ **public tuple** nào, có gửi READY và PROBE **từ cùng source IP:port** lúc nào?

Nếu có **hai NAT** (router gia đình + CGNAT ISP, hoặc VPC NAT + firewall), phải tách state từng hop. Chỉ đọc conntrack trên router tổ chức có thể bỏ sót thời hạn của CGNAT hoặc một firewall khác nằm sau WAN.

### Những trường thông tin cần ghi cho từng gói

| Trường | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Timestamp có timezone | `2026-12-08T09:00:00.250+07:00` | Ghép log NAT, client và server; phát hiện sai lệch đồng hồ |
| Source/destination IP:port | `10.10.1.25:54000 → server:41000` | Định danh flow; tránh ghép nhầm lưu lượng từ socket khác |
| UDP payload ID / nonce | `INIT-001`, `PROBE-001` | So đúng datagram ở nhiều capture khi UDP không có sequence number sẵn |
| Public mapping | `203.0.113.45:62000` | Server phải nhắm **tuple bên ngoài đã được quan sát** |
| Chặng capture | client, NAT LAN/WAN, server | Phân biệt gói đã vào NAT nhưng không ra LAN |
| Hướng và sự kiện | INIT, READY, PROBE, DROP, EXPIRE | Xác định gói nào có thể làm mới state |
| Cửa sổ idle | 10, 30, 60, 120 giây (ví dụ) | Đo khoảng thời gian trước khi gói chủ động từ server thất bại |

Đừng dùng mỗi một phép thử với một khoảng chờ. Lưu lượng nền, keepalive của ứng dụng, thay đổi NAT mapping policy và packet loss có thể làm một mẫu đánh lừa. Cần **lặp lại từng khoảng** với các flow thử nghiệm độc lập.

## 6. Kiểm tra NAT/conntrack trên Linux — chỉ đọc

Nếu bạn quản lý Linux gateway dùng **netfilter conntrack**, có thể xem thời hạn và state của UDP flow. Các lệnh dưới đây không thay cấu hình; cần đủ quyền và công cụ đã cài.

~~~bash
# Tham số timeout UDP hiện được kernel sử dụng, nếu kernel/module có hỗ trợ
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# Xem UDP conntrack entries hiện tại
sudo conntrack -L -p udp -o extended

# Theo dõi sự kiện flow UDP khi thiết bị hỗ trợ event delivery
sudo conntrack -E -p udp -o timestamp

# Bộ đếm toàn cục (đọc trạng thái, không reset)
sudo conntrack -S
~~~

Các tên `nf_conntrack_udp_timeout` và `nf_conntrack_udp_timeout_stream` thường thấy trên nhiều hệ thống Linux. **Không có sysctl đó** không tự động nghĩa thiết bị không NAT: máy có thể dùng datapath khác, kernel khác, chỉ dùng firewall, hoặc không nạp conntrack. Hai giá trị không đại diện cho mọi NAT/CGNAT trên hành trình.

Một bản ghi **minh họa đã lược bỏ các chi tiết phụ** (format thật phụ thuộc phiên bản conntrack và loại NAT):

~~~text
udp 17 25 src=10.10.1.25 dst=198.51.100.20 sport=54000 dport=41000 \
    src=198.51.100.20 dst=203.0.113.45 sport=41000 dport=62000 [ASSURED]
~~~

Đọc từ trái sang phải:

- `udp 17` là protocol UDP (`IP protocol number 17`).
- `25` thường là **số giây timeout còn lại** tại thời điểm snapshot, không phải lifetime cố định từ lúc tạo flow.
- Tuple đầu cho biết **hướng ban đầu** từ client nội bộ tới đích.
- Tuple thứ hai thể hiện **hướng reply** và có thể chứa địa chỉ/cổng bên ngoài được NAT biến đổi.
- `[ASSURED]` trong trường hợp conntrack UDP có thể cho biết đã thấy traffic hai chiều và flow có thể được giữ theo chính sách timeout khác `UNREPLIED`. **Không đồng nghĩa** NAT pinhole tồn tại vĩnh viễn hoặc UDP được “kết nối” như TCP.

### Đọc đúng UNREPLIED, ASSURED và thời gian sống

| Hiện tượng | Điều có thể nói | Không được kết luận |
| --- | --- | --- |
| `[UNREPLIED]` | Thiết bị conntrack này chưa quan sát reply khớp flow | Server không gửi gì; reply có thể đi đường khác hoặc bị filter trước conntrack |
| `[ASSURED]` | Thiết bị thấy flow hai chiều theo logic conntrack | Socket ứng dụng còn nhận, NAT khác còn mapping, QUIC connection sống |
| Timeout còn lại giảm khi im lặng | Entry trên **thiết bị đó** đang tiến gần tới lúc được dọn | Toàn bộ Internet path sẽ hỏng chính xác khi số đếm về 0 |
| Timeout tăng/được làm mới | Có sự kiện refresh phù hợp với conntrack | Chưa biết chính xác gói nào nếu không kèm capture/event |
| Entry biến mất sau khoảng im lặng | Có bằng chứng state đã bị xóa tại thiết bị đó | Luôn do “timer hết hạn”; có thể do restart, flush, memory pressure, thay route/NAT policy |

Lưu ý tên tham số `udp_timeout_stream` chỉ là **tên kỹ thuật trong conntrack**, **không** có nghĩa UDP đã trở thành TCP stream. Giá trị timeout thực được chọn có thể thay đổi theo trạng thái, timeout object/zone, offload hoặc chính sách device.

**Giới hạn của công cụ:** nếu NAT chạy trên router riêng, cloud NAT, ISP CGNAT, thiết bị thương mại, eBPF/DPDK datapath hoặc khác namespace, `conntrack` trên **máy client** sẽ không thấy state tương ứng. Hãy lấy bằng chứng từ **thiết bị thật sự NAT** hoặc telemetry/log của nhà cung cấp; không mặc định các lệnh Linux phản ánh toàn đường.

### Quan sát rule và counters nhưng không thay đổi

~~~bash
# Chỉ dùng nếu thiết bị thực sự quản lý NAT/firewall bằng nftables và được phép xem
sudo nft list ruleset

# Địa chỉ/đường đi được kernel chọn tới server (thực hiện tại đúng namespace)
ip -4 route get 198.51.100.20
ip -br address
~~~

`198.51.100.20` là địa chỉ **minh họa**; muốn dùng `ip route get` cho thử nghiệm thật phải thay bằng IP test server thực tế. Rule-set có thể chứa thông tin cấu hình nhạy cảm; chỉ thu phần liên quan và không đưa nguyên bản vào báo cáo công khai. Không chạy `conntrack -D`, flush tables, đổi `sysctl -w` hoặc restart NAT để “thử xem có hết lỗi” trên hệ thống đang phục vụ người dùng.

## 7. Bắt gói đồng thời ở hai phía NAT

Sau khi xác nhận tên NIC/interface và điểm đặt NAT, dùng capture đủ hẹp để phân biệt **mapping mất** với **server không gửi**.

~~~bash
# Client LAN: capture datagram tới/từ server, thay IP và interface đúng môi trường
sudo tcpdump -nni eth0 -tttt 'udp and host 198.51.100.20 and port 41000'

# NAT LAN ingress/egress: sẽ thấy private tuple
sudo tcpdump -nni lan0 -tttt 'udp and host 10.10.1.25 and port 41000'

# NAT WAN: sẽ thấy public tuple, nguồn client đã được dịch
sudo tcpdump -nni wan0 -tttt 'udp and host 198.51.100.20 and port 41000'
~~~

Những IP trên chỉ để **đọc cú pháp**; không capture nhầm thiết bị hoặc dùng packet ngoài phạm vi được phép. NAT sau SNAT có thể có source port khác ban đầu; khi cần chính xác hơn, bắt cả IP nguồn/đích và UDP port đã quan sát ở server, sau đó thu hẹp filter. Nếu đi qua IPv6/NAT64, VPN tunnel hoặc encapsulation, IP ở mỗi điểm đo có thể thuộc họ khác nhau hoặc gói bị mã hóa trên đoạn trung gian.

| Server thấy | WAN NAT thấy | LAN NAT thấy | Client thấy | Giả thuyết |
| --- | --- | --- | --- | --- |
| Có PROBE được phát | Không thấy gói | Không thấy | Không thấy | Phải kiểm tra route/server egress, uplink, NAT/ISP upstream và capture interface |
| Có PROBE | Có UDP tới public tuple cũ | Không có UDP vào LAN | Không có | Mapping expired hoặc inbound filtering/ACL tại NAT, cần state/log để phân biệt |
| Có PROBE | Có UDP WAN | Có UDP LAN tới private tuple | Không thấy tại socket/app | Client firewall, bind port, namespace hoặc ứng dụng bỏ gói |
| Có PROBE | Có UDP WAN | Có UDP LAN | Có PROBE ở client socket | NAT chuyển tiếp được; kiểm tra cách ứng dụng xử lý session/token |
| Không thấy PROBE phát | Không thấy | Không thấy | Không thấy | Không thể quy cho NAT; server chưa thực sự gửi hoặc log/capture sai |

**Cảnh báo phương pháp:** `tcpdump` trên interface ảo, bridge, NAT hook hoặc NIC offload có thể thấy các biểu diễn khác nhau; capture sai point/namespace cũng tạo “khoảng trống” giả. NAT/firewall counter và log có cùng timestamp giúp tăng độ tin cậy. Một gói **không thấy ở LAN** chỉ có ý nghĩa mạnh khi xác nhận nó **đã tới đúng WAN** và capture LAN đúng vị trí.

## 8. Lab kiểm soát: đo khi nào gói UDP từ server không còn quay về

Lab này thiết kế để **chạy trên hạ tầng test do bạn quản lý**:

- Có một **client nằm sau NAT** muốn kiểm tra.
- Có một **server với IPv4 thật có thể truy cập được từ client**, cổng UDP `41000` được phép gửi/nhận trong môi trường lab.
- Có quyền đọc NAT state/log hoặc capture WAN/LAN nếu cần kết luận chắc hơn.
- Hai máy có đồng hồ tương đối đồng bộ; không có ứng dụng khác dùng cùng UDP port lab.

**Không chạy trên hệ thống production** nếu chưa được phê duyệt: dù lưu lượng nhỏ, lab có thể đụng firewall policy hoặc hệ thống giám sát. Mã dưới đây chỉ dùng **Python standard library** để mô phỏng một lần UDP exchange; không tạo keepalive và không thay cấu hình NAT.

### 8.1. Server: nhớ đúng external tuple và chủ động gửi PROBE sau im lặng

Trên **test server** ngoài NAT, lưu đoạn sau thành `udp_nat_server.py` trong thư mục thử nghiệm riêng (không liên quan các file bài học):

~~~python
import socket
import sys
import time

if len(sys.argv) != 2:
    raise SystemExit("Usage: python3 udp_nat_server.py <idle_seconds>")

idle_seconds = float(sys.argv[1])
if idle_seconds <= 0 or idle_seconds > 600:
    raise SystemExit("Use 0 < idle_seconds <= 600 in this lab")

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 41000))
    print("listening UDP/41000; wait for one INIT", flush=True)
    packet, external_tuple = sock.recvfrom(2048)
    if packet != b"INIT":
        raise SystemExit("unexpected INIT payload")
    print("INIT from NAT-facing tuple:", external_tuple, flush=True)

    # READY là gói cuối của bước khởi tạo; sau đó server không
    # nhận/sử dụng traffic client để làm mới NAT trong thời gian idle.
    sock.sendto(b"READY", external_tuple)
    print("READY sent; silence starts", time.time(), flush=True)
    time.sleep(idle_seconds)

    # Chủ động gửi về tuple cũ TỪ CÙNG UDP socket/IP/source port.
    sent = sock.sendto(b"PROBE", external_tuple)
    print("PROBE sent", time.time(), "bytes:", sent, flush=True)
~~~

Server chỉ chấp nhận một lượt test rồi kết thúc; mỗi lần đổi thời gian chờ hãy khởi chạy lại. Lệnh `sendto` thành công **chỉ có nghĩa hệ điều hành server chấp nhận datagram để gửi**, không chứng minh client nhận được; cần capture/log từ các điểm quan sát.

**Nếu server có nhiều NIC/IP hoặc nằm sau cloud NAT:** lệnh `bind(("0.0.0.0", 41000))` mở socket trên các địa chỉ IPv4 cục bộ nhưng **không bảo đảm** kernel chọn cùng IP nguồn cho mọi gói outbound. Hãy xác nhận READY và PROBE thực sự xuất phát từ **cùng IP:41000** mà client đã gửi INIT tới; khi cần, bind socket vào IP cục bộ cụ thể và đối chiếu địa chỉ sau NAT bằng packet capture. Nếu peer/source IP khác, phép thử có thể thất bại vì policy lọc inbound chứ không phải mapping hết hạn.

### 8.2. Client: giữ socket nhận mở, hoàn toàn im lặng sau READY

Trên **client sau NAT**, lưu thành `udp_nat_client.py`:

~~~python
import socket
import sys
import time

if len(sys.argv) != 3:
    raise SystemExit("Usage: python3 udp_nat_client.py <server_ipv4> <idle_seconds>")

server_ip = sys.argv[1]
idle_seconds = float(sys.argv[2])
if idle_seconds <= 0 or idle_seconds > 600:
    raise SystemExit("Use 0 < idle_seconds <= 600 in this lab")

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 0))  # Port nguồn mới cho từng lượt
    sock.settimeout(5)
    print("client local UDP tuple:", sock.getsockname(), flush=True)
    sock.sendto(b"INIT", (server_ip, 41000))

    ready, peer = sock.recvfrom(2048)
    if ready != b"READY" or peer != (server_ip, 41000):
        raise SystemExit("READY mismatch; abort experiment")
    print("READY received:", time.time(), flush=True)

    # KHÔNG gửi packet nào nữa; giữ nguyên socket, chỉ đợi.
    sock.settimeout(idle_seconds + 10)
    try:
        message, peer = sock.recvfrom(2048)
        print("received:", message, "from:", peer, "at:", time.time(), flush=True)
    except socket.timeout:
        print("PROBE not observed before timeout", flush=True)
~~~

Các lệnh chạy (từ hai terminal/máy riêng), **thay `<IP_SERVER_THUC_TE>` bằng IPv4 public thật của test server do bạn quản lý**:

~~~bash
# Terminal trên server: mỗi lượt chờ một INIT rồi gửi PROBE sau 30 giây
python3 udp_nat_server.py 30

# Terminal trên client: bắt đầu ngay sau khi server đã listening
python3 udp_nat_client.py <IP_SERVER_THUC_TE> 30
~~~

Sau khi client nhận `READY`, **client không gửi thêm gói**; server dùng **cùng socket/cổng 41000** để gửi `PROBE` sau thời gian chờ. Client giữ socket ở cổng nguồn cũ mở trong suốt phép thử; nếu nó bị đóng do timeout hoặc thay network namespace thì không thể phân biệt được tình huống NAT mapping đã hết hạn.

**Giới hạn quan trọng của lab:** nếu QUIC/ứng dụng thật sử dụng UDP/443 hoặc một port đặc biệt, chính sách NAT/firewall cho port `41000` có thể **khác**. Bài test đo **flow lab này**, không tự suy rộng giá trị lifetime sang mọi traffic của tổ chức. Nếu NAT không tồn tại trên đường (client có public IP trực tiếp), lab sẽ đo firewall/route chứ không phải NAT mapping.

### 8.3. Lặp lại và khoanh khoảng thời hạn

Với **mỗi lượt**: chạy lại server, dùng **client socket/cổng nguồn mới**, giữ nguyên server IP/port, kiểm tra INIT và READY thành công, rồi đo PROBE. Ví dụ **kết quả giả định**:

| Idle sau READY | Server thực sự phát PROBE? | Client nhận PROBE? | Quan sát NAT | Diễn giải |
| ---: | --- | --- | --- | --- |
| 10 giây | Có | Có | Entry còn | Mapping/policy đã cho qua lần test 10 giây |
| 20 giây | Có | Có | Entry còn | Cho qua lần 20 giây |
| 40 giây | Có | Không | Entry đã biến mất trước PROBE | Phù hợp mapping bị dọn trong khoảng **20–40 giây**, tại NAT đo |
| 60 giây | Có | Không | Entry không có | Phù hợp, nhưng cần kiểm tra packet WAN và lặp lại |

Đây là **số liệu giả định**, không phải giá trị chuẩn của NAT. Muốn ước lượng điểm đổi, thử thêm 25, 30, 35 giây và **lặp ít nhất vài lượt** mỗi mốc. Nếu gói mất ngẫu nhiên ở khoảng 20 giây, một lần thất bại tại 40 giây không đủ xác định timeout. Kết luận mạnh hơn khi thấy entry hết hạn/được xóa trong NAT log và gói PROBE **đến WAN nhưng không ra LAN**.

Nếu phép thử luôn nhận được PROBE sau 120 giây, chỉ kết luận **mapping/filter state cho flow và điều kiện này tồn tại ít nhất qua khoảng thử**; chưa có bằng chứng lifetime tối đa. Nếu nhận PROBE thất bại ở 10 giây nhưng thành công ở 60 giây khi lặp, nên nghi **mất gói, sai peer/source port, firewall policy hoặc thay đổi điều kiện test**, không ép kết quả thành một timeout cố định.

### 8.4. Vì sao phép thử “gửi lại từ client rồi đợi reply” là sai mục tiêu?

~~~text
Sai cho mục tiêu đo idle lifetime:
  Client INIT → im lặng 60s → Client gửi DATA → Server trả lời DATA
                                      ^
                                      Có thể tạo/làm mới NAT mapping trước reply.

Đúng hướng để kiểm tra mapping cũ:
  Client INIT → Server READY → im lặng 60s → Server chủ động PROBE tới public tuple cũ
                                          ^
                                          Không có outbound client làm mới mapping.
~~~

Không có ACK hay SYN của TCP nên cần **nonce/payload ID**, capture hoặc log ứng dụng để biết đã nhận đúng gói. Bài lab dùng READY/PROBE cố định cho đơn giản; trong hệ thống nhiều client hãy gắn định danh duy nhất, nhưng tránh gửi dữ liệu nhận dạng nhạy cảm.

## 9. Phân tích tình huống NAT rebinding và thay đổi external port

**NAT rebinding** trong thực tế là việc địa chỉ/cổng bên ngoài gắn với endpoint/flow thay đổi (chẳng hạn sau khi mapping cũ hết hạn và tạo lại, đổi mạng, hoặc thay đường). Giả sử client giữ IP/cổng nội bộ `10.10.1.25:54000` nhưng sau một khoảng im lặng:

~~~text
Lần đầu:
  10.10.1.25:54000 → 203.0.113.45:62000 → server:41000

Sau idle và client gửi packet mới:
  10.10.1.25:54000 → 203.0.113.45:62118 → server:41000
~~~

Server có thể vẫn gửi dữ liệu tới **`203.0.113.45:62000`**, nên client không nhận được dù client đã chủ động gửi qua tuple mới `:62118`. Để chứng minh, phải xác nhận external tuple ở **server capture** và NAT state cũ/mới; đừng dùng `ip route get` trên client để đo external port — route không hiển thị NAT mapping.

Nhiều thiết bị có xu hướng **giữ nguyên** external port khi tái tạo mapping nếu port còn trống. Vì vậy **mapping hết hạn không bắt buộc port phải đổi**. Ngược lại port đổi không phải luôn do idle: NAT phụ thuộc đích, port collision, network handover hoặc load balancer cũng có thể làm thay đổi tuple.

### NAT nhiều tầng và CGNAT

Một sơ đồ phổ biến:

~~~mermaid
flowchart LR
    C["Ứng dụng<br/>10.10.1.25:54000"] --> H["Router LAN NAT<br/>192.168.1.1"]
    H --> W["WAN router / CGNAT pool<br/>100.64.0.0/10"]
    W --> P["IP:port public thật<br/>do ISP NAT cấp"]
    P --> S["Server UDP Internet"]
~~~

`100.64.0.0/10` là Shared Address Space thường dùng trong CGNAT, **không phải** dải IPv4 public trực tiếp. Nếu NAT LAN giữ mapping 120 giây nhưng CGNAT upstream dọn sau 30 giây, inbound vẫn hỏng sau 30 giây. Cần log/capture từ thiết bị ISP hoặc thử nghiệm từ ngoài để xác định tầng ảnh hưởng; không tự quy trách nhiệm cho NAT gần client.

**Hairpin test không thay thế external test:** khi một máy trong LAN truy cập IP public của chính mạng đó, NAT hairpin có thể có đường đi/rule khác traffic từ Internet. Để đo inbound thật, server thử nghiệm phải ở **bên ngoài** NAT cần kiểm tra.

## 10. QUIC qua UDP: mapping timeout, keepalive và migration

QUIC dùng UDP làm lớp vận chuyển bên dưới nhưng bổ sung **connection ID, điều khiển luồng, phát hiện mất gói và bảo mật TLS 1.3**. Vì thế tình huống không nhận UDP sau một khoảng idle có thể ảnh hưởng tới QUIC, nhưng **không thể đánh đồng** conntrack timeout với trạng thái QUIC:

| Khía cạnh | UDP thông thường | QUIC chạy trên UDP |
| --- | --- | --- |
| Nhận diện giao dịch ở ứng dụng | Do app tự thiết kế ID/session | QUIC connection ID và packet number theo giao thức |
| NAT quan sát | IP nguồn/đích, UDP port và state; thường không hiểu QUIC connection ID | Vẫn chủ yếu thấy UDP tuple và traffic; không tự hiểu connection ID |
| Nếu NAT tạo mapping mới | Server ứng dụng có thể gửi nhầm tuple cũ | QUIC có thể xử lý **NAT rebinding/connection migration** khi hai endpoint và chính sách cho phép |
| Giữ hoạt động | App heartbeat/keepalive tự thiết kế | QUIC PING hoặc dữ liệu đủ điều kiện có thể giúp tạo traffic, tùy cấu hình implementation |
| Thời gian idle ở giao thức | Tùy ứng dụng | Có `max_idle_timeout` được thương lượng giữa endpoints; không phải thời hạn NAT |

QUIC có cơ chế nhận diện connection vượt qua thay đổi một số thông tin IP/port bằng **connection ID**, kèm biện pháp **path validation** khi phát hiện đường mới (ví dụ PATH_CHALLENGE/PATH_RESPONSE tùy tình huống và triển khai). **Không được mặc định** mọi ứng dụng QUIC sẽ phục hồi liền mạch sau NAT rebinding: có thể bị cấm migration, CID không phù hợp, network policy hoặc đường mới không thể xác minh.

### Xác định đồng hồ nào hết trước

Giả sử **các số sau chỉ là ví dụ**:

- NAT UDP idle timeout: 40 giây.
- QUIC idle timeout hiệu lực: 90 giây.
- Ứng dụng chỉ gửi request sau mỗi 120 giây.

Không có traffic giữa các request, mapping NAT có thể bị dọn ở giây ~40 **trước khi** connection QUIC bị coi là idle hết hạn. Server gửi dữ liệu không được qua tuple cũ. Tuy nhiên, nếu **client chủ động gửi lại**, NAT có thể tạo mapping mới; QUIC có thể thử xác minh đường mới và tiếp tục hoặc phải lập connection mới, tùy endpoint.

Đổi ví dụ:

- NAT idle timeout 120 giây.
- QUIC idle timeout 30 giây.
- Client gửi lại sau 60 giây.

Khi đó QUIC có thể đã tự đóng connection ở mốc 30 giây **dù NAT mapping chưa hết hạn**. Nâng NAT timeout không giải quyết được timeout giao thức; phải đối chiếu log QUIC/transport parameters, trạng thái ứng dụng và kết quả handshake lại.

### Keepalive: hiểu đúng lợi ích và rủi ro

Một số ứng dụng duy trì UDP mapping bằng **gói keepalive/heartbeat** trước khi NAT hết idle. Với QUIC, implementation có thể gửi PING hoặc dữ liệu phù hợp để tránh idle; nhưng **không nên mặc định QUIC tự gửi keepalive theo chu kỳ cố định**. Cần kiểm tra thư viện/ứng dụng sử dụng, thông số negotiated idle timeout và chính sách mạng.

Trước khi đề xuất keepalive:

1. **Đo lifetime thực tế** với flow và đường đi tương ứng; không chọn chu kỳ từ giá trị timeout đoán.
2. Xác định **chiều traffic nào gia hạn mapping**. Một heartbeat chỉ từ server có thể không làm mới state trên một số NAT.
3. Kiểm tra **chính sách của ISP/cloud NAT/firewall**, QUIC idle timer và trạng thái session; keepalive có thể không khắc phục nếu ứng dụng đã đóng connection.
4. Đánh giá tác động quy mô: hàng trăm nghìn clients × keepalive thường xuyên làm tăng **packet rate, chi phí cloud/NAT, pin battery và log volume**.
5. Áp dụng cấu hình theo quy trình phê duyệt, theo dõi loss/timeout và rollback criteria; không tắt timeout vô hạn hoặc mở UDP inbound cho mọi IP chỉ để ngăn idle.

## 11. Ma trận xử lý sự cố có chứng cứ

### A. Call/voice stream mất chiều nhận sau 45 giây im lặng

**Triệu chứng:** client gửi UDP ban đầu và nghe được; sau một khoảng không có voice packet, server gửi lại nhưng client không nhận. Gửi packet client mới thì traffic hồi phục.

**Dữ kiện cần thu:** server biết external tuple nào, NAT entry còn hay đã hết, WAN có thấy packet inbound sau 45 giây, LAN có thấy không, socket client còn bind cùng port không.

**Kết luận tạm:** có thể là NAT/UDP state expired, nhưng chưa được loại trừ firewall hoặc ứng dụng tự dừng receive. **Phép thử:** server-initiated PROBE sau idle 10/20/40/60 giây bằng cùng socket và capture hai phía; đối chiếu conntrack event expire/drop.

### B. Ping và HTTPS hoạt động, UDP/41000 không hoạt động

**Triệu chứng:** ping gateway bình thường, HTTPS tới cùng server được nhưng server UDP reply không tới client.

**Diễn giải:** ICMP và TCP có state/policy khác UDP. **Phép thử:** kiểm tra chính UDP/41000, source port server và NAT inbound filtering; không viện ping để kết luận port UDP hoạt động. Nếu TCP/HTTPS qua proxy, chúng có thể không đi cùng đường.

### C. Conntrack entry còn nhưng client không nhận PROBE

**Triệu chứng:** tại NAT Linux `conntrack -L -p udp` vẫn hiện flow, server đã gửi PROBE và WAN thấy gói.

**Giả thuyết cạnh tranh:** NAT mapping đúng nhưng firewall filter drop, entry thuộc zone/interface khác, return tuple không khớp IP/port, routing sau DNAT sai, client firewall hoặc socket đã đóng. **Phép thử:** kiểm tra packet ở LAN sau NAT, rule/counter, NAT mapping tuple chính xác và packet capture client. “Entry còn” **không đủ** khẳng định dữ liệu đã được chuyển.

### D. Public source port của client đổi sau idle

**Triệu chứng:** server thấy `:62000` lúc đầu, `:62118` khi client chủ động gửi sau một khoảng im lặng.

**Diễn giải:** đã có thay đổi external tuple, phù hợp **NAT rebinding**. **Chưa kết luận:** chính timer 30 giây là nguyên nhân, hay thiết bị NAT nào đổi port. **Phép thử:** NAT state/event log, thời điểm gói cuối, topology nhiều NAT, so các lần test không có thay đổi WAN/VPN.

### E. QUIC tự đóng sau 30 giây, NAT còn state 90 giây

**Triệu chứng:** QUIC logs ghi idle timeout; conntrack NAT vẫn cho thấy mapping trước khi app đóng.

**Diễn giải:** lỗi gần hơn với **QUIC/application idle policy**. **Phép thử:** xem negotiated `max_idle_timeout`, keepalive setting và qlog; không đổ lỗi cho mapping chỉ vì transport dùng UDP.

### F. Một số flow thất bại ở 10 giây, flow khác thành công sau 90 giây

**Triệu chứng:** kết quả đo lifetime không có ngưỡng nhất quán.

**Giả thuyết:** policy theo destination/source port, packet loss, NAT session eviction khi đầy bảng, thay upstream NAT, endpoint-dependent filtering hoặc thử nghiệm không thực sự idle. **Phép thử:** giữ cùng peer và port, socket mới từng lượt, đo byte traffic nền, NAT zone, tải CPU/session, WAN/LAN capture và thống kê theo số mẫu.

## 12. Quy trình điều tra và báo cáo

~~~mermaid
flowchart TD
    A["UDP/QUIC mất chiều nhận sau một khoảng idle"] --> B["Chốt client/server IP:port, đường NAT, thời gian"]
    B --> C["Khởi tạo UDP flow, ghi external mapping"]
    C --> D["Chờ im lặng thật sự, không client keepalive"]
    D --> E["Server PROBE từ đúng source IP:port tới external tuple cũ"]
    E --> F{"Client nhận PROBE?"}
    F -->|"Có"| G["Mapping/filter state còn dùng được cho khoảng thử"]
    F -->|"Không"| H["Kiểm tra packet WAN → LAN và NAT/firewall state"]
    H --> I{"PROBE đã tới WAN nhưng không ra LAN?"}
    I -->|"Có"| J["So mapping expired, endpoint filtering và policy DROP"]
    I -->|"Không"| K["Kiểm tra server thực gửi, route/ISP/điểm capture"]
    G --> L["Lặp ở các mốc idle khác, ghi phân bố kết quả"]
    J --> L
    K --> L
    L --> M["Đối chiếu QUIC/app timeout, đề xuất thử nghiệm khắc phục"]
~~~

### Checklist thực hành

1. **Cô lập nguồn và đích:** xác nhận source IP/port, server IP/port, UDP direction, network namespace/VRF, IP public và số NAT trên hành trình.
2. **Phân biệt lớp lỗi:** UDP send/receive của ứng dụng, mapping NAT, firewall state, QUIC/app idle timeout, server rate limit và network changes.
3. **Lưu baseline:** IP/route, trạng thái socket, mapping tuple ngoài và thời điểm cuối có traffic theo từng hướng.
4. **Kiểm tra hoạt động bình thường:** INIT và READY thành công, cùng peer, cùng port; lưu payload ID và timestamps.
5. **Tạo idle có kiểm soát:** không outbound client/heartbeat/probe; đảm bảo socket tiếp tục mở; server gửi vào external tuple cũ sau mốc idle.
6. **Thu gói/log tại ranh giới:** server egress, NAT WAN, NAT LAN, client ingress; đọc conntrack/counter tương ứng thời điểm.
7. **Lặp để khoanh khoảng:** thay idle time, lặp với flow mới, so tỷ lệ thất bại và thời gian state expire thay vì kết luận từ một mẫu.
8. **Đối chiếu QUIC nếu có:** negotiated idle timeout, qlog, NAT rebinding/path validation, keepalive thực tế và khả năng gửi của server.
9. **Ghi kết luận:** nêu điểm cuối cùng thấy packet, điểm đầu không thấy, nguyên nhân khả dĩ và phương án đo xác nhận; chỉ thay đổi NAT/firewall sau đánh giá tác động.

### Mẫu biên bản incident

~~~text
Thời gian ISO 8601 + múi giờ; đồng bộ đồng hồ:
Ứng dụng / giao thức: UDP custom / DNS / VoIP / QUIC:
Nguồn: host/container, IP nội bộ:port, interface/VRF/VPN:
Đích ngoài: IP:port; tên ứng dụng/server thực:
Sơ đồ các NAT/firewall và IP public egress:
External mapping quan sát tại server: IP:port:
NAT mapping/filter policy hoặc conntrack state:
Gói cuối trước idle: hướng, timestamp, payload ID:
Idle interval thử, số lượt và port source mới từng lượt:
Server PROBE: source IP:port, external destination, timestamp:
PROBE tại WAN? tại LAN? client socket có nhận không?:
NAT timeout/state log, firewall counter/drop, conntrack events:
QUIC/app timeout hoặc keepalive (nếu có):
Kết quả từng lần thử / số lần thành công-thất bại:
Điểm cuối cùng thấy gói, điểm đầu tiên không thấy:
Giả thuyết, nguyên nhân cạnh tranh, phép thử xác nhận:
Đề xuất xử lý, tác động lên số flow và tiêu chí rollback:
~~~

### Ví dụ kết luận có thể bảo vệ bằng chứng

> **Quan sát:** Trong môi trường lab, 5/5 lượt PROBE sau 15 giây được chuyển từ WAN NAT sang LAN; 0/5 lượt sau 50 giây tới LAN. Trong các lượt 50 giây, server capture chứng minh đã phát PROBE từ cùng UDP/41000 tới tuple public cũ; NAT WAN nhận được, nhưng entry conntrack tương ứng không còn và LAN không thấy gói. Socket client vẫn bind ở cổng nguồn cũ, không gửi keepalive.
>
> **Kết luận tạm thời:** Các dữ kiện **phù hợp mạnh với việc NAT mapping/state trên gateway đang được đo hết hạn trước 50 giây idle**, trong khi vẫn hoạt động tại 15 giây. Ngưỡng chính xác chưa được xác định. Nếu còn CGNAT phía ISP, cần điều tra riêng lớp đó và xác nhận packet đã tới đúng gateway.
>
> **Bước tiếp:** lặp tại 20, 30, 40 giây; đối chiếu log conntrack expire, filtering rules và traffic nền. Sau khi xác định policy thực, thử keepalive có kiểm soát hoặc giải pháp ứng dụng phù hợp và theo dõi kết quả UDP/QUIC thật.

## 13. Bài tập tự kiểm tra

**Câu 1.** Client gửi UDP ở giây 0, im lặng 60 giây, rồi tự gửi UDP ở giây 60 và nhận được reply. Có thể kết luận NAT mapping được giữ đủ 60 giây không?

*Đáp án:* Không. UDP outbound ở giây 60 có thể tạo hoặc làm mới mapping. Để đo mapping cũ, phải để client im lặng và cho server gửi vào **external tuple cũ**.

**Câu 2.** Server A từng nhận UDP từ client, nhưng server B gửi vào cùng public IP:port lại thất bại. Có phải mapping đã hết hạn?

*Đáp án:* Chưa chắc. NAT inbound filtering có thể giới hạn nguồn peer theo IP/port. Phép thử lifetime phải dùng server A với **đúng source tuple**.

**Câu 3.** `conntrack` cho thấy flow UDP có `[ASSURED]`. Có thể coi nó là kết nối TCP established không?

*Đáp án:* Không. `[ASSURED]` là trạng thái/flag theo logic theo dõi flow UDP khi thấy traffic phù hợp hai chiều; UDP không có TCP handshake và entry vẫn có timeout.

**Câu 4.** PROBE có mặt tại NAT WAN nhưng không thấy tại LAN, state conntrack vừa biến mất. Bạn có thể nói chắc điều gì và chưa chắc điều gì?

*Đáp án:* PROBE đã tới NAT ở WAN, nhưng không được quan sát sau NAT ở LAN; state của thiết bị đã biến mất trong cửa sổ đó. Cần thêm log timeout, filter/drop và xác minh đúng điểm capture để khẳng định lý do gói không ra LAN.

**Câu 5.** Một QUIC connection bị đóng vì `max_idle_timeout` hiệu lực là 20 giây, còn NAT giữ UDP state 90 giây. Tăng NAT timeout lên 180 giây có giải quyết lỗi idle của QUIC không?

*Đáp án:* Không, nếu QUIC đã đóng trước vì idle của giao thức. Cần kiểm tra transport parameters, ứng dụng và chính sách keepalive/path thay vì chỉ tăng NAT timer.

**Câu 6.** Mapping hết hạn có bắt buộc external source port phải đổi khi client gửi lại không?

*Đáp án:* Không. NAT có thể cấp lại cùng port. Port đổi là một dấu hiệu rebinding có thể quan sát, nhưng **không phải điều kiện cần** của expiration.

**Câu 7.** Hai flow giống nhau, nhưng một flow qua CGNAT và một flow không qua CGNAT. Cùng một `nf_conntrack_udp_timeout` ở router LAN có chứng minh lifetime toàn đường giống nhau không?

*Đáp án:* Không. NAT upstream có policy/state riêng; thiết bị có thời hạn **ngắn hơn hoặc filter chặt hơn** có thể quyết định hành vi inbound.

**Câu 8.** Vì sao khi thử timeout cần giữ nguyên socket UDP của client và để server gửi từ cùng IP/port?

*Đáp án:* Đóng socket khiến client không còn nhận được gói dù NAT còn mapping; đổi source của server có thể bị endpoint-dependent filtering. Hai thay đổi đó làm kết quả không còn đo riêng thời hạn mapping.

**Câu 9.** Gói PROBE server sau idle không tới client, nhưng `tcpdump` trên server cho thấy `sendto` đã được gọi. Đã đủ bằng chứng lỗi NAT chưa?

*Đáp án:* Chưa. Cần xác nhận PROBE **thật sự rời server**, tới **WAN NAT**, có/không qua **LAN NAT**, và trạng thái mapping/filter ở đúng điểm; server application log đơn lẻ không định vị được nơi drop.

## Ghi nhớ

**Thời hạn ánh xạ NAT UDP phải được thử bằng traffic từ bên ngoài gửi vào sau khoảng im lặng**, chứ không phải bằng việc client tự gửi packet mới sau khi chờ. Hãy giữ **cùng IP:port server, cùng public tuple đã quan sát**, để client socket **còn mở nhưng không phát keepalive**, và đặt capture ở **WAN/LAN NAT** cùng log conntrack/firewall. Nếu UDP inbound không về, phân biệt **mapping expired**, **filter state/peer policy**, **socket/app đã đóng** và **đường upstream** trước khi kết luận.

Với QUIC, còn phải đối chiếu **transport idle timeout, NAT rebinding và cơ chế path validation/keepalive**. Tư duy chẩn đoán đúng: **định danh flow → đo thời gian idle và packet theo từng hướng → so NAT state với capture → lặp lại có kiểm soát → liên kết app/QUIC logs → chỉ thay cấu hình khi nguyên nhân đã được chứng minh**.
