# Đối chiếu kết luận của Expert Information với bằng chứng gói thực tế

## Mục tiêu bài học

Trong chương **Phân tích Wireshark** thuộc mô-đun **NETWORK_TROUBLESHOOTING**, bài học này tập trung vào một kỹ năng quyết định chất lượng điều tra sự cố: **không xem cảnh báo trong Expert Information là kết luận nguyên nhân gốc, mà dùng chúng làm đầu mối để quay lại kiểm tra từng packet, từng luồng và từng điểm bắt**.

Wireshark có thể tự đánh dấu những sự kiện đáng chú ý như TCP retransmission, duplicate ACK, previous segment not captured, zero window, malformed packet, một số lỗi giao thức hoặc thông điệp cảnh báo. Tính năng đó giúp người điều tra ưu tiên hàng nghìn packets, nhưng phần lớn nhãn được tạo từ **heuristics, trạng thái dissector, thứ tự packet xuất hiện trong file và mức độ đầy đủ của capture**. Một dòng “TCP Retransmission” chưa nói được packet mất ở router nào; “Previous segment not captured” không đồng nghĩa packet đã mất trên đường; còn nhãn “Malformed” chưa chứng minh ứng dụng gửi gói hỏng.

Sau bài học, bạn có thể:

- Xác định **Expert Information** là một tập hợp chú giải của dissectors, không phải công cụ trực tiếp định danh root cause hay severity của incident.
- Phân biệt **Error / Warning / Note / Chat** hoặc các nhãn mức độ khác theo phiên bản, hiểu mức expert không đồng nhất với mức tác động tới người dùng.
- Dùng cửa sổ Expert Information để **đi từ nhóm cảnh báo → packet number → conversation/stream → bằng chứng cạnh tranh**, thay vì chỉ chụp bảng tổng hợp.
- Đọc TCP sequence/ACK/SACK/window/flags/timing để kiểm chứng retransmission, fast retransmission, out-of-order, duplicate ACK, zero window và missing segments.
- Tách **lỗi thật của flow** khỏi **capture bắt giữa chừng, thiếu gói, gói trùng do `-i any`, GRO/TSO/checksum offload, snaplen nhỏ, NAT hoặc TCP proxy**.
- Đối chiếu các sự kiện DNS, ICMP/ICMPv6, TLS, HTTP/2, gRPC và HTTP status với trạng thái kết nối thực.
- Kết hợp Wireshark, `tshark`, `tcpdump`, log client/proxy/backend, các PCAP tại hai điểm và timeline có timestamp đồng bộ.
- Viết kết luận **đủ bằng chứng, ghi rõ điểm chưa biết và phép thử bác bỏ giả thuyết**, thay vì sửa DNS, firewall, routing, TCP hay TLS theo suy đoán.

> **Quy tắc cốt lõi:** Expert Information trả lời “trong file này có điều gì đáng xem?”; điều tra mạng cần trả lời “điều gì đã xảy ra trên đường thực, ở đâu, do đâu và ảnh hưởng tới request nào?”. Hai câu hỏi đó khác nhau.

## 1. Tình huống khởi đầu: 120 retransmissions có chắc là mạng hỏng?

Một ứng dụng gọi API qua HTTPS và đôi khi timeout. Kỹ sư mở PCAP trên máy proxy, vào **Analyze → Expert Information**, thấy:

```text
Expert Information (minh họa, không phải output cố định)
  Warning  TCP Retransmission                120 events
  Note     TCP Dup ACK                        95 events
  Warning  TCP Previous segment not captured  18 events
  Note     TCP Out-Of-Order                    14 events
```

Người điều tra đề xuất đổi route, tăng TCP timeout và thay LB vì “Wireshark đã báo mất 120 gói”.

**Có ít nhất bốn vấn đề:**

1. Bảng đếm **events/packet annotations**, không phải số packet thực sự rơi trên dây hoặc tỷ lệ mất gói của một kết nối.
2. Capture có thể gồm **nhiều TCP streams**; 120 annotations thuộc flow tải file không liên quan, còn API bị lỗi có thể không có retransmission.
3. Capture tại host có thể chịu **GRO/GSO/TSO, packet duplication, dropped packets hoặc bắt giữa stream**, làm Wireshark đánh dấu không đúng với thực tế trên dây.
4. Dù có retransmission thật, một TCP retransmission chỉ cho biết sender **gửi lại phần dữ liệu chưa được xác nhận hoặc bị nghi thất lạc**; chưa xác định mất data, mất ACK, packet reordering, receiver pause hay chặng nào gây vấn đề.

**Cách xử lý đúng:** chọn request/5-tuple/timestamp đang lỗi, lọc đúng `tcp.stream`, kiểm tra sequence ranges, ACK/SACK, thời điểm và capture loss, sau đó đối chiếu với packet phía nhận hoặc log nếu cần.

### 1.1. Expert Information là bản đồ ưu tiên, không phải bản án

Có cảnh báo quan trọng trong một file **không có nghĩa** nó liên quan triệu chứng. Không có cảnh báo **không chứng minh** không có sự cố: packet có thể vắng trong capture, traffic được mã hóa, dissector không hiểu protocol, hoặc request không bao giờ được gửi.

## 2. Expert Information trong Wireshark hoạt động ra sao?

Wireshark giải mã các lớp packet bằng những **dissectors**. Một dissector hoặc cơ chế phân tích có thể thêm **expert items** khi thấy tình trạng đáng chú ý, ví dụ TCP retransmission, một trường giao thức không hợp lệ, thông tin sequence không khớp hoặc một thông điệp lỗi mà dissector nhận diện được.

Các expert items có thể được tổng hợp trong cửa sổ **Analyze → Expert Information** của các phiên bản Wireshark phổ biến. Tên menu, phân nhóm, icon và mức độ có thể khác theo phiên bản và protocol. Khi nhấp hoặc chọn một mục, người học nên đi tới **frame/packet liên quan**, chứ không dừng ở số tổng.

### 2.1. Bốn mức hiển thị thường gặp

| Mức expert | Cách hiểu thực hành | Không nên diễn giải thành |
|---|---|---|
| **Error** | Dissector coi một tình trạng là nghiêm trọng/không hợp lệ trong bối cảnh protocol | Incident chắc chắn Sev-1 hoặc đã mất dịch vụ |
| **Warning** | Trạng thái đáng chú ý hoặc bất thường theo phân tích | Lỗi chắc do mạng hoặc đã biết thiết bị gây ra |
| **Note** | Thông tin có giá trị điều tra, đôi khi là hoạt động protocol bình thường | Bắt buộc phải thay cấu hình |
| **Chat** | Sự kiện/tin hiệu giao thức ở mức thông tin thấp, tùy dissector | Packet không đáng đọc hoặc không quan trọng |

Một số phiên bản/hiển thị có mức **Comment** hoặc phân nhóm khác. Các mức trên là **mức expert annotations**, không phải phân cấp sự cố của tổ chức. Một HTTP 500 có thể gây tác động kinh doanh lớn mà Expert Information không hiển thị ở mức Error; ngược lại một packet malformed trong một flow lab không liên quan có thể xuất hiện rất nổi bật.

### 2.2. Nhóm lỗi và severity là hai chiều riêng

Wireshark có thể nhóm expert items theo những loại như **Protocol**, **Sequence**, **Response Code**, **Checksum**, **Malformed** hoặc tên nhóm khác theo phiên bản. Severity mô tả mức độ mà dissector gắn cho sự kiện; group mô tả bản chất phân loại.

Không dùng “Warning + Checksum” để kết luận router làm hỏng gói. Checksum có thể chưa được NIC hoàn thiện ở thời điểm capture host outbound.

### 2.3. Cùng frame có thể có nhiều expert items

Một packet có thể đồng thời được đánh dấu:

```text
Frame 314:
  [TCP Previous segment not captured]
  [TCP ACKed unseen segment]
  [Expert warning: sequence-related event]
```

Đây là ví dụ về **cách một frame có thể mang nhiều chú giải**, không khẳng định ba nhãn nhất định luôn cùng xuất hiện. Khi xuất bằng `tshark -T fields`, các trường expert có thể có **nhiều values** trong một frame, không được mặc định mỗi dòng output tương ứng đúng một event.

### 2.4. Thay đổi version và preference có thể làm kết quả khác

Hai người đọc cùng PCAP bằng hai phiên bản Wireshark có thể thấy số lượng/nhãn expert không giống nhau do:

- Dissector cập nhật logic.
- Preferences về **TCP sequence analysis**, protocol reassembly, checksum validation, relative sequence numbers hoặc heuristic dissectors.
- Decode As khác nhau khi protocol chạy trên non-standard port.
- TLS secrets/decryption có hoặc không.
- Một file được mở/cắt/export khác với bản đầu.

Vì vậy, trong báo cáo nên ghi **Wireshark version, preferences có liên quan, file hash và capture source**, không coi expert count là metric đồng nhất tuyệt đối giữa công cụ khác version.

## 3. Phương pháp bảy câu hỏi cho mỗi expert item

Khi thấy một dòng cảnh báo, hỏi lần lượt:

1. **Frame nào?** Ghi `frame.number`, timestamp, IP family, source/destination IP:port, protocol.
2. **Flow nào?** Xác định 5-tuple và `tcp.stream`/conversation ID trong **file hiện tại**.
3. **Triệu chứng nào?** Có nằm trong thời gian và request/attempt thực đang lỗi không?
4. **Trước đó có gì?** Tìm các packets/ACK/SACK/flags, DNS query/response, TLS handshake hoặc HTTP headers liên quan.
5. **Sau đó có gì?** Kết nối phục hồi, timeout, RST/FIN, HTTP 502/504, hay response 200?
6. **Chất lượng capture ra sao?** Bắt từ đầu flow chưa, đúng interface, có gói thiếu/trùng, truncated, offload, lọc quá hẹp hay clock skew?
7. **Bằng chứng độc lập nào kiểm chứng được?** Capture phía nhận, proxy/backend logs, counters, route/firewall/conntrack state.

Nếu thiếu một câu trả lời then chốt, dùng thuật ngữ **“gợi ý”, “chưa xác định”, “cần kiểm chứng”** thay vì viết tên thiết bị lỗi.

### 3.1. Từ nhãn đến timeline có ngữ cảnh

```text
Triệu chứng: Request req-42 timeout 09:10:03
    |
    v
Tìm đúng flow 10.10.1.15:51500 -> 203.0.113.80:443
    |
    v
Expert item ở frame 314, tcp.stream == 7
    |
    v
Đọc frames 300–330: seq/ack/window/flags/timing
    |
    v
Đối chiếu ACK phía nhận, retransmission, RST/FIN
    |
    v
Tìm packet tương ứng trong PCAP server/proxy
    |
    v
Báo cáo mức chắc chắn và next test
```

## 4. Thao tác GUI: đọc Expert Information nhưng không đánh mất ngữ cảnh

Một workflow với Wireshark Desktop:

1. Mở PCAP được cấp quyền và xác minh file đúng incident/điểm bắt/timezone.
2. Quan sát **Statistics → Conversations** hoặc **Endpoints** để thấy số flows, top talkers và địa chỉ thực.
3. Mở **Analyze → Expert Information**; xem các nhóm, severity, count và protocol. Tên menu có thể thay đổi theo version.
4. Chọn expert item liên quan **đúng timestamp/5-tuple** và nhảy tới packet được gắn nhãn.
5. Xem **Packet Details**: TCP sequence/ack numbers, TCP options, expert item, IP TTL/Hop Limit, checksum state, TLS/HTTP protocol fields.
6. Xem các frame lân cận; filter `tcp.stream == N` nếu là TCP. **Không chỉ xem một frame được highlight**.
7. Chuyển sang **Statistics → I/O Graphs**, **TCP Stream Graphs**, **Flow Graph** hoặc công cụ tương ứng khi chúng trả lời câu hỏi cụ thể.
8. Ghi lại packet numbers, mốc thời gian, ý nghĩa, giới hạn capture, không chỉ screenshot tổng hợp Expert Information.

### 4.1. Display filter cơ bản

```text
# Expert items, có thể dùng tùy phiên bản:
_ws.expert

# Lọc theo stream đang điều tra, ví dụ stream 7:
tcp.stream == 7

# Lọc một dải frame:
frame.number >= 300 && frame.number <= 330

# Ghép stream với những expert flags TCP cụ thể:
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.duplicate_ack)

# HTTP status và DNS RCODE mang ý nghĩa protocol riêng:
http.response.code >= 400
dns.flags.rcode != 0
```

Các biểu thức này là **Wireshark display filters**, không phải BPF capture filters cho `tcpdump`. Sự hiện diện và tên chính xác của các trường expert có thể khác theo phiên bản/dissector. Dùng giao diện chọn field hoặc `tshark -G fields` để kiểm tra hỗ trợ trên môi trường thực, không copy một filter chưa kiểm chứng rồi coi file rỗng là “không có lỗi”.

### 4.2. Dùng Follow TCP Stream cẩn thận

**Follow TCP Stream** hữu ích để đọc thứ tự bytes của một connection, nhưng:

- Không cho biết gói rơi ở hop nào.
- Có thể hiển thị payload HTTP, Cookie, token hoặc dữ liệu cá nhân nếu capture ở plaintext point.
- Payload của TLS chưa giải mã không biến thành HTTP chỉ nhờ “Follow Stream”.
- Với HTTP/2 multiplex, một TCP stream có nhiều HTTP/2 streams; phải dùng HTTP/2 stream ID/request ID nếu cần phân biệt RPC.
- Nếu capture bắt giữa flow/truncated, reassembly có thể thiếu bytes dù giao tiếp trên dây bình thường.

Chỉ xem/chia sẻ nội dung stream trong phạm vi được phép; khi báo cáo ra ngoài, ưu tiên timestamp/flags/status đã giảm dữ liệu.

## 5. Dùng tshark để xuất Expert Information có thể tái lập

### 5.1. Lệnh đọc file, không sửa PCAP

```bash
# Kiểm tra version phân tích.
tshark --version

# Liệt kê frames có expert items theo field được hỗ trợ.
tshark -r incident.pcapng \
  -Y '_ws.expert' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.stream \
  -e _ws.expert.severity -e _ws.expert.group -e _ws.expert.message

# Xem các field chuyên biệt theo tool version:
tshark -G fields | grep '_ws.expert'
```

`tshark -G fields` có thể tạo rất nhiều output; ở môi trường hạn chế chỉ chạy khi cần kiểm tra khả năng hỗ trợ, hoặc dùng Wireshark GUI field reference. Trường `_ws.expert.message`, severity và group có thể có nhiều values trên một packet. Không diễn giải **một dòng = một lỗi riêng biệt** mà không xét repeat fields.

### 5.2. Lọc những nhóm TCP đang nghi ngờ

```bash
# In số frame, thời gian, stream, seq/ack và nhãn TCP.
tshark -r incident.pcapng \
  -Y 'tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.number -e frame.time_epoch -e tcp.stream \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len

# Chỉ stream cụ thể, không in nội dung payload.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e tcp.srcport -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.flags -e tcp.window_size
```

**Giới hạn:** `tcp.stream` là chỉ số do dissector gán **trong file hiện tại**; nó có thể khác khi mở một file khác, merge PCAP hoặc đổi decode. Ghép flows qua hai PCAP theo 5-tuple, NAT mapping, TCP sequence/timing và connection ID, không dựa vào stream index.

### 5.3. Dùng dòng lệnh để trích báo cáo có kiểm soát

Nếu gửi báo cáo cho nhóm khác, chỉ xuất những fields cần thiết; tránh `tshark -V` hoặc “Follow Stream” toàn bộ khi không cần payload. Một bảng timestamp/packet number/seq/ack/tcp.len/expert annotation vẫn có thể chứa IP nhạy cảm và phải được phân loại theo policy. Khi cần ẩn IP, tạo **nhãn nhất quán** trong bản báo cáo thay vì tự biến original PCAP.

## 6. Trước khi tin Expert Information: kiểm tra chất lượng capture

### 6.1. Bắt có từ đầu connection không?

Nếu PCAP bắt đầu khi TCP đã `ESTABLISHED`, Wireshark không có đủ lịch sử sequence/window scaling để diễn giải mọi sự kiện:

```text
Trên dây:
  SYN ---- SYN,ACK ---- ACK ---- data1 ---- data2 ---- data3 ---- ACK

PCAP bắt từ giữa:
                              data2 ---- data3 ---- ACK
```

Một packet bị đánh dấu “Previous segment not captured” có thể chỉ vì **data1 được gửi trước khi bắt đầu capture**. Không kết luận data1 mất trên mạng. Hãy xác minh capture start time, TCP handshake có hay không, socket age, và packet đầu tiên trong stream.

### 6.2. Capture drop counters

`tcpdump` hoặc `dumpcap` có thể báo dropped packets khi capture buffer đầy, CPU/storage không theo kịp, interface quá tải. Một PCAP thiếu frame 102 rồi thấy frame 103 có thể làm Wireshark đánh dấu missing segment dù **gói đi bình thường trên dây**.

```text
Captured packets: 1200
Kernel dropped packets: 30
```

Đây là số minh họa. Số packet capture mất không nhất thiết trùng số retransmission annotations. Nếu counters báo capture loss, giảm volume, dùng filter đúng flow, ring buffer, bắt lại và đối chiếu phía nhận.

### 6.3. Snaplen/truncation

Capture `-s 96` hoặc `-s 128` có thể thiếu payload/TCP options sau encapsulation; frame có cặp **captured length < original length**. Một dissector có thể không tái dựng được message và phát cảnh báo về gói không đủ dữ liệu.

Kiểm tra **Frame → Captured length / Length on wire** và tùy chọn capture. Không nhầm “truncated by capture” với “peer gửi packet quá ngắn”. File được export/chia sẻ đã truncate để bảo vệ dữ liệu cũng có thể không còn đủ để phân tích application protocol.

### 6.4. Duplication do nhiều interfaces

Với `tcpdump -i any` trong namespace của router, cùng một packet có thể được nhìn ở ingress và egress:

```text
Capture:
  09:10:01.001  packet A on veth0 ingress
  09:10:01.001  packet A on ens192 egress
```

Wireshark thấy hai packets cùng sequence/payload gần nhau; heuristic có thể phân loại bản sau là retransmission hoặc out-of-order. Đây có thể là **hai quan sát của một forwarded packet**, không phải sender retransmit thật.

Tách theo interface ID/metadata hoặc bắt trên một interface cụ thể để kiểm chứng. Trong NAT, 5-tuple có thể thay đổi giữa hai điểm nhìn; cần NAT mapping.

### 6.5. Offloading và hardware datapath

| Cơ chế | Hiện tượng trong PCAP | Cách phản biện |
|---|---|---|
| Checksum offload | Outbound TCP checksum trông không hợp lệ | So capture phía nhận/NIC status, không suy ngay wire corruption |
| TSO/GSO | Outbound segment rất lớn tại host | NIC có thể chia thành frames nhỏ trên dây |
| GRO/LRO | Inbound packet/segment có vẻ được hợp nhất | Phân biệt coalescing trong host với wire traffic |
| VLAN offload | VLAN tag không thấy trong frame | Kiểm tra interface/switch/NIC settings |
| XDP/eBPF/DPDK/SR-IOV | Packet có thể bypass hook libpcap thường dùng | Quan sát đúng datapath/counters/mirror point |
| SPAN/mirror oversubscription | Capture monitor mất frames | Kiểm tra switch mirror config và loss/drop counters |

Không tắt offloading production chỉ để “Expert Information sạch hơn”: thay đổi có thể gây tải CPU, giảm throughput, thay thời điểm race và làm mất hiện trạng.

### 6.6. BPF filter, NAT, proxy và sai network namespace

Một BPF filter ở client dùng `host 203.0.113.80 and tcp port 443` có thể bỏ qua connection tới **HTTP proxy:3128**. Một filter ở phía ngoài SNAT dùng IP client private có thể không match. Một `tcpdump -i any` trên host không tự thấy mọi Pod namespace. Các giới hạn này có thể dẫn tới **false missing segments**, empty capture hoặc chỉ thấy một chiều.

**Kết luận:** Trước khi tin nhãn expert, xác minh **capture point, IP family, actual 5-tuple, ingress/egress direction, NAT/proxy boundary, time window và packet drop**.

## 7. Kiểm chứng TCP Retransmission: có gửi lại thật không?

### 7.1. TCP sequence number theo byte

Mỗi chiều TCP có sequence space riêng. Với payload dài `N` bytes, sequence của byte tiếp theo thường tăng `N`; SYN và FIN cũng chiếm một sequence number. ACK thường xác nhận **byte tiếp theo mà receiver mong đợi**, không phải “packet number”.

Ví dụ:

```text
Sender A                                Receiver B
  Seq=1000 Len=1000 --------------------> (bytes 1000..1999)
           <------------------- ACK=2000
  Seq=2000 Len=1000 --------------------> (bytes 2000..2999)
           <------------------- ACK=3000
```

Wireshark thường hiển thị **relative sequence numbers** để dễ đọc; giá trị sequence trong TCP header có thể khác. Khi ghép capture hai điểm, dùng raw sequence values hoặc thống nhất cách hiển thị để tránh so nhầm.

### 7.2. Retransmission có thể do data hoặc ACK bị mất

```text
Trường hợp 1: DATA bị mất
  A -> B seq=2000 len=1000   X
  A -> B seq=2000 len=1000   (gửi lại)
  B -> A ACK=3000

Trường hợp 2: ACK bị mất
  A -> B seq=2000 len=1000   (B nhận)
  B -> A ACK=3000           X
  A -> B seq=2000 len=1000  (A chưa thấy ACK, gửi lại)
  B -> A ACK=3000
```

Ở cả hai trường hợp, capture phía sender có thể thấy data retransmitted. **Chỉ capture sender không biết gói data đầu đã tới receiver hay ACK đã mất trên đường về**. Capture phía receiver/đường về và log socket giúp phân biệt.

### 7.3. Một số nhãn Wireshark cần hiểu

| Nhãn thường gặp | Dấu hiệu Wireshark tìm | Cần kiểm chứng thêm |
|---|---|---|
| **TCP Retransmission** | Một đoạn sequence range có vẻ được gửi lại | Original packet có nằm trong capture? ACK/SACK phía nhận ra sao? |
| **TCP Fast Retransmission** | Gửi lại nhanh theo dấu hiệu duplicate ACK/SACK, tùy heuristic | Sender thuật toán nào, timing, reorder, đã mất data hay ACK? |
| **TCP Spurious Retransmission** | Gửi lại đoạn mà phân tích cho thấy có thể đã được ACK | ACK timeline chính xác? Capture thiếu/đảo thứ tự? |
| **TCP Out-Of-Order** | Segment đến không theo thứ tự sequence dự kiến | ECMP/reordering thật hay multi-interface capture/truncated history? |
| **TCP Dup ACK** | ACK lặp lại trong bối cảnh phù hợp | Đây là dấu hiệu receiver chờ byte nào? SACK có nêu segment đến sau? |
| **TCP Previous segment not captured** | Thiếu sequence range trong lịch sử capture tại điểm quan sát | Capture bắt giữa, drop, filter, đường khác hay packet loss? |
| **TCP ACKed unseen segment** | ACK xác nhận bytes mà capture chưa thấy | Data đi đường khác/mất capture, hoặc capture bắt muộn? |

Tên nhãn/phân loại có thể thay đổi theo phiên bản, nhất là khi bật/tắt TCP analysis. Các nhãn chỉ mô tả **khả năng suy ra từ packet set hiện có**.

### 7.4. Phép kiểm chứng sequence range

Giả sử một TCP stream:

```text
Frame 100  A -> B Seq=1000 Len=1000
Frame 101  B -> A ACK=2000
Frame 102  A -> B Seq=2000 Len=1000
Frame 110  A -> B Seq=2000 Len=1000  [TCP Retransmission]
Frame 111  B -> A ACK=3000
```

Bạn có thể nói:

- A **gửi đoạn sequence 2000..2999 thêm lần nữa** trong capture nếu frame 102 và 110 thực sự là packets từ A ở cùng điểm nhìn.
- B (hoặc phía capture) có ACK=3000 sau đó.
- **Chưa đủ để nói** frame 102 đã rơi trên đường, vì ACK có thể bị chậm/mất, reorder hoặc missing capture.

Để xác định drop segment ở đâu, cần capture trên chặng khác: A egress, B ingress và nếu cần firewall/LB giữa chúng. Đọc TTL, TCP timestamps/options và time offsets khi ghép.

### 7.5. Khi nào có thể gọi “mất gói đã xác minh”?

Mức bằng chứng cao hơn:

```text
A egress:   Frame seq=2000 len=1000 đã rời A
FW ingress: Frame seq=2000 len=1000 đã tới firewall
FW egress:  Không thấy trong capture đủ điều kiện
B ingress:  Không thấy packet đầu; chỉ nhận bản retransmit
FW log:     Drop policy đúng 5-tuple/seq/timestamp
```

Nếu FW egress capture hợp lệ và log drop cùng packet/flow, có căn cứ tốt để quy chặng. Không chỉ dùng một dòng Expert Information để viết “firewall làm mất packet”.

## 8. Duplicate ACK và SACK: đọc hướng đúng

### 8.1. Duplicate ACK không phải “ACK bị gửi thừa vô ích”

TCP dùng cumulative ACK: `ACK=2000` nghĩa receiver đang chờ byte 2000 ở hướng dữ liệu tương ứng. Nếu byte 2000 chưa đến nhưng các đoạn 3000..3999 và 4000..4999 đến trước, receiver có thể gửi nhiều ACK cùng giá trị, kèm **SACK blocks** nếu đã thương lượng SACK.

```text
A -> B: seq=1000 len=1000   B nhận, ACK=2000
A -> B: seq=2000 len=1000   X
A -> B: seq=3000 len=1000   B nhận out-of-order
B -> A: ACK=2000 + SACK 3000..4000
A -> B: seq=4000 len=1000   B nhận out-of-order
B -> A: ACK=2000 + SACK 3000..5000
```

Nếu chỉ nhìn duplicate ACK count mà không xem **ACK number, direction, SACK ranges và data direction**, bạn có thể quy nhầm receiver bị lỗi. Duplicate ACKs có thể là **tín hiệu receiver nhận dữ liệu sau chỗ hổng sequence**; sender data loss/reordering có thể nằm trên chiều ngược lại.

### 8.2. Cách đọc trên Wireshark

- Lọc một `tcp.stream`.
- Xem **ACK Number** và **SACK TCP options** (nếu có).
- Tìm missing sequence range và packet đầu tiên lẽ ra mang byte đó.
- So timing giữa duplicate ACK và retransmission/fast retransmission.
- Xem packet nào là original, packet nào là retransmission từ **cùng sender**.
- Kiểm tra capture loss và offload trước khi kết luận network reorder.

**Không quy một loạt Duplicate ACK là packet loss trên chiều gửi ACK**; nó có thể phản ánh missing data ở chiều đối diện.

### 8.3. SACK không phải chứng cứ packet đã ACK tới sender

Receiver có thể đã gửi ACK/SACK nhưng sender không nhận được vì ACK bị drop. Capture gần receiver thấy ACK/SACK chỉ chứng minh **receiver tạo/gửi** thông tin đó tại điểm bắt; muốn biết sender đã nhận, cần capture gần sender hoặc TCP stack telemetry.

## 9. Out-of-Order và Previous Segment Not Captured

### 9.1. Out-of-order có thể là hiện tượng mạng thật

Khi nhiều paths có khác biệt latency hoặc NIC/CPU xử lý không đều, các segments có thể tới receiver không đúng thứ tự phát. TCP có cơ chế xử lý reordering; **một vài out-of-order packets không tự chứng minh ứng dụng lỗi**.

Để đánh giá:

1. Xác định packet gửi trước/sau theo sequence/timestamp.
2. So thứ tự trên **capture gần sender** và **capture gần receiver**.
3. Nếu sender phát đúng thứ tự còn receiver thấy đảo thứ tự, hiện tượng nằm giữa hai điểm đo.
4. Kiểm tra ECMP, link aggregation, NIC queues, proxy/load balancing, packet capture timestamps.
5. Xem receiver có SACK, sender có retransmit, latency/throughput thật có bị ảnh hưởng không.

Nếu chỉ có capture tại router dùng `-i any`, packet có thể được ghi hai lần/đảo thứ tự do nhiều interfaces; không đủ bằng chứng reordering trên dây.

### 9.2. “Previous segment not captured” có nghĩa gì?

Một ví dụ:

```text
Frame 200: Seq=1000 Len=1000
Frame 201: Seq=3000 Len=1000  [Previous segment not captured]
```

Wireshark không có segment chứa bytes 2000..2999 **trong lịch sử capture tại thời điểm phân tích**. Các khả năng:

- Segment 2000..2999 đã **mất trên network path** trước điểm bắt.
- Packet đó đã đi qua nhưng **capture không lưu** vì buffer drop/filter/điểm bắt.
- Capture **bắt giữa kết nối** hoặc mở file subset không đầy đủ.
- Segments bị xử lý lại bởi offload/virtual switch/multi-interface.
- Dissector nhầm protocol/flow, hoặc seq tracking bị ảnh hưởng bởi một reset/reuse liên quan.

Vì vậy, nhãn nói **“không có trong capture”**, không phải **“chắc chắn thất lạc trên mạng”**.

### 9.3. “ACKed unseen segment” nói gì?

Nếu Wireshark thấy `ACK=4000` mà chưa có packets chứa toàn bộ bytes trước 4000 trong hướng data, có thể receiver đã nhận data mà điểm capture **không ghi được**. Đây thường là dấu hiệu phải kiểm tra **capture completeness và đường dữ liệu bất đối xứng** trước khi quy mất packet.

**Đối chứng tốt:** Capture phía sender và receiver, xem original data có ở đâu, ACK có đi đường nào; nếu packet data/ACK đi qua proxy TCP/L7, phải tách stream vì proxy tạo sequence space mới.

## 10. Zero Window, Window Full và Zero Window Probe

### 10.1. TCP receive window là gì?

Receiver quảng bá **receive window** để báo sender còn bao nhiêu buffer trong luồng TCP. Khi receiver chưa đọc kịp dữ liệu hoặc buffer bị áp lực, advertised window có thể giảm, thậm chí bằng 0.

```text
Sender A                                 Receiver B
   | --- data --------------------------> |
   | <---------------- ACK window=4096 -- |
   | --- data --------------------------> |
   | <---------------- ACK window=0 ----- |  B tạm không nhận thêm
   |           [zero window probes]       |
   | <------------ window update -------- |
   | --- data tiếp tục -----------------> |
```

### 10.2. Hướng của zero window phải đọc chính xác

Một frame **do B gửi** có advertised window=0 nghĩa **B đang thông báo cửa sổ nhận của B** cho A; không phải “A không có khả năng nhận”. Muốn tìm nguyên nhân, kiểm tra:

- Ứng dụng trên B có đọc socket đủ nhanh không?
- CPU, memory, queue, GC pause hoặc backpressure trên B?
- Flow có bị giới hạn application-level?
- Zero window kéo dài bao lâu và có window update/probe không?
- Wireshark có đầy đủ TCP handshake để tính **window scaling** đúng không?

**Zero window có thể là flow control hợp lệ**. Một sự kiện ngắn trong luồng dữ liệu lớn không tự là incident, còn kéo dài và trùng với deadline thì đáng điều tra.

### 10.3. “TCP Window Full” là heuristic

Wireshark có thể đánh dấu **TCP Window Full** khi sender dường như đã gửi đến ranh giới advertised receive window theo cách tool quan sát được. Điều đó chưa xác nhận buffer receiver đã cạn hoặc sender làm sai TCP. Kiểm tra sequence/ACK, scaled window (đã thấy SYN option chưa?), bytes in flight và thời gian. Bắt giữa stream có thể thiếu window scale negotiation làm diễn giải khó chính xác.

### 10.4. Phân biệt zero window với packet loss

| Tình huống | Dấu hiệu | Hướng điều tra |
|---|---|---|
| **Zero window** | Receiver quảng bá window=0, có probes/update | Receiver application/backpressure/buffer |
| **Network packet loss** | Missing ACK/data, retransmission, SACK, không necessarily window=0 | Chặng path/capture hai phía |
| **Congestion** | RTT tăng, retransmission, queueing, throughput giảm | Sender congestion control, queue, link |
| **Application chậm** | TCP healthy, response delay dài, không có data mới | Backend logs, dependencies, request processing |

Đừng tăng firewall timeout chỉ vì Expert Information có “Window Full”; cũng đừng quy mọi zero window thành “mạng chậm”.

## 11. Checksum Error và Malformed Packet: đừng sửa hệ thống khi decode chưa đúng

### 11.1. TCP checksum “bad” trên host egress

Với **checksum offloading**, capture được thực hiện trước khi NIC điền checksum trên dây có thể chứa giá trị chưa hoàn chỉnh. Wireshark đánh dấu incorrect checksum, nhưng peer có thể đã nhận data và ACK bình thường.

```text
Host sender TCP stack
     |
     | packet được copy cho capture (checksum chưa hoàn tất)
     v
   Wireshark: [Bad checksum]
     |
     v
NIC offload tính checksum trên wire
     |
     v
Peer nhận và ACK bình thường
```

Nếu capture phía receiver có checksum hợp lệ và mọi giao tiếp thành công, **bad checksum ở outbound capture sender là dấu hiệu offload đáng xét**. Không tuyên bố cáp/NIC hỏng từ cảnh báo này.

### 11.2. Khi checksum error thực đáng điều tra

Nếu checksum sai **tại điểm nhận sau dây**, packet bị drop hoặc có hardware error counters tăng tương ứng, cần kiểm tra:

- NIC/switch/interface errors, offload và capture point.
- Có tunnel/encapsulation/virtual switch thay đổi phần nhìn không?
- Checksum validation settings của Wireshark.
- Capture có bị truncated, malformed hoặc thiếu header không?
- Có thể tái hiện trên nhiều điểm bắt độc lập và cùng flow không?

Các nguồn chẩn đoán khác như `ethtool -S` hoặc interface counters có thể hữu ích nếu được phép; số counter đơn lẻ cũng không chỉ ra ngay root cause.

### 11.3. “Malformed Packet” có thể do nhiều nguyên nhân

Một dissector báo packet malformed khi dữ liệu không phù hợp cấu trúc mà nó dự kiến. Nhưng:

- BPF/snaplen cắt payload.
- Protocol dùng **custom port**, Wireshark decode sai dissector theo port.
- Gói là phần giữa của stream, reassembly thiếu.
- Giao thức có extension/proprietary encoding chưa được hỗ trợ.
- File capture hỏng/truncated, một frame bị lỗi thực.
- Một attacker hoặc thiết bị lỗi gửi data không hợp lệ.

Cách kiểm tra:

1. Xem **Frame caplen vs len** và packet raw bytes trong phạm vi được phép.
2. Kiểm tra port, TLS/h2c/proxy/tunnel và **Decode As**.
3. Xem `tcp.stream`, frame trước/sau, reassembly status.
4. So capture phía peer hoặc version Wireshark khác.
5. Chỉ kết luận packet malformed trên dây nếu đã loại trừ capture/dissector issues.

**Không** coi mọi “Malformed” là tấn công, và không bỏ qua mọi lỗi malformed vì nghĩ “Wireshark decode nhầm”; cần bằng chứng đúng.

## 12. Expert Information với DNS: RCODE và transaction phải đi cùng nhau

### 12.1. Một DNS lỗi phải gắn với query/response cụ thể

DNS có transaction ID, QNAME, QTYPE (A/AAAA, v.v.), transport và endpoint resolver. Giả sử:

```text
Query:    api.example.com. A, ID=0x1234, UDP to resolver 10.20.0.53
Response: api.example.com. A, ID=0x1234, RCODE=SERVFAIL
```

Bạn có thể nói resolver đã trả **SERVFAIL cho query này** (nếu packet và match đúng); chưa đủ nói authoritative server bị hỏng hay client mọi nơi đều lỗi. Cần so client resolver chain, upstream DNS logs và thời điểm.

### 12.2. RCODE thường gặp

| RCODE | Ý nghĩa khái quát | Kiểm tra tiếp |
|---|---|---|
| **NOERROR (0)** | Không báo lỗi DNS cơ bản; câu trả lời có thể rỗng | QTYPE/QNAME, answer count, NODATA, CNAME |
| **SERVFAIL (2)** | Resolver không hoàn tất xử lý truy vấn | Upstream, DNSSEC, timeout, policy, recursion |
| **NXDOMAIN (3)** | Tên được truy vấn không tồn tại theo response | Search suffix, typo, split DNS, negative cache, expected naming |
| **REFUSED (5)** | Server từ chối xử lý truy vấn | Resolver ACL, view/policy, source subnet |

**NXDOMAIN không tự là sự cố**: một ứng dụng có thể thử hostname không tồn tại theo thiết kế hoặc resolver search suffix tạo các truy vấn phụ. **NOERROR với answer rỗng** cũng không tự tương đương “đã tìm ra IP”. Đọc QTYPE, Answer/Authority sections và context.

### 12.3. DNS timeout khác DNS error response

- **Có response RCODE=SERVFAIL**: có DNS response packet và mã lỗi.
- **Không có response trong PCAP**: có thể resolver không trả, response đi đường khác, capture thiếu, application đã cancel hoặc traffic bị mã hóa.
- **TCP DNS retransmission**: liên quan transport nếu DNS qua TCP, không phải tự động authoritative DNS lỗi.
- **DoH/DoT**: DNS nội dung có thể bị TLS mã hóa; Expert Information ở TCP/TLS không giải thích trực tiếp QNAME/RCODE.

Một bản ghi Expert “DNS response error” là đầu mối; nguyên nhân phải dựa vào query chain và logs liên quan.

## 13. ICMP, ICMPv6 và PMTUD: error message không luôn là firewall block

### 13.1. Đọc type/code và packet gốc

ICMP errors có thể mang phần đầu của **packet gây lỗi** để người gửi liên kết về flow. Một thông điệp ICMP Destination Unreachable có thể do router hoặc endpoint phát; còn ICMPv6 Packet Too Big hỗ trợ Path MTU Discovery.

Ví dụ:

```text
IPv6 Client -> Server: TCP/TLS data packet
Router đường giữa: link MTU thấp
Router -> Client: ICMPv6 Packet Too Big (type 2), kèm MTU và quoted packet
Client: điều chỉnh packetization nếu nhận và xử lý được
```

Nếu firewall chặn ICMPv6 PTB, có thể xảy ra **PMTUD black hole**: TCP SYN/ACK nhỏ đi được nhưng TLS certificate/data lớn retransmit. Expert item về TCP retransmission không tự chỉ ra lỗi PMTUD; cần xem ICMPv6 type 2, sizes, route/tunnel MTU và hai điểm capture.

### 13.2. Một ICMP error có thể là phản hồi hợp lệ

- TTL/Hop Limit Exceeded thường xuất hiện khi dùng traceroute.
- Port Unreachable có thể xảy ra khi UDP tới port không listen.
- Packet Too Big/fragmentation needed có thể là thông điệp điều khiển quan trọng.
- Administratively prohibited có thể cho thấy policy route/firewall từ chối theo ngữ cảnh.

Không xem tất cả ICMP errors là sự cố; và ngược lại, **không chặn toàn bộ ICMP/ICMPv6** để bảng Expert Information ít cảnh báo. Cần xét type/code và flow thực.

### 13.3. Display filters

```text
icmp
icmpv6
icmpv6.type == 2
tcp.analysis.retransmission
```

Khi lọc chỉ `host <backend> and icmp` có thể bỏ qua ICMP do router trung gian phát với source IP khác backend. Nên thu ICMP/ICMPv6 được phép **theo time window và interface liên quan**, không bó quá chặt source router đã biết trước.

## 14. TLS: Expert items không nói thay kết quả xác minh chứng chỉ

### 14.1. Các giai đoạn TLS cần phân biệt

```text
DNS resolution
     |
TCP SYN / SYN,ACK / ACK
     |
TLS ClientHello / ServerHello
     |
Certificate/trust/hostname validation (tùy TLS version, client)
     |
TLS Finished / application data
     |
HTTP response / gRPC trailers
```

Nếu client không hoàn tất TCP connect, một cảnh báo TLS không liên quan trong file khác không giải thích được request đó. Nếu TCP đã established nhưng nhận TLS alert/handshake failure, cần xem **SNI, ALPN, certificate chain, mTLS, version/ciphers và timestamp**.

### 14.2. TLS alert: hiểu giới hạn quan sát

TLS 1.2 có thể có Alert record được nhận diện trên wire, tùy loại và thời điểm; trong **TLS 1.3**, nhiều messages/alerts sau giai đoạn đầu được **mã hóa** và có thể xuất hiện như application_data nếu không giải mã. Wireshark không nhất thiết nêu được nguyên nhân thật trong một encrypted alert.

Để xác định certificate verify error, thường cần **client error message, trust store và TLS endpoint logs**, không chỉ một dòng Expert Information. Một `unexpected EOF`/TCP RST trong handshake cũng có thể đến từ proxy, LB, server, firewall hoặc middlebox.

### 14.3. Đối chứng với openssl/curl

```bash
# Kiểm tra TLS với hostname/SNI chính xác trên endpoint được phép.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null

# Thấy TCP/TLS/HTTP stage và HTTP status tại client.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Nếu có nhiều IP hoặc cần bypass DNS khi thử endpoint cụ thể, dùng `curl --resolve` để **giữ Host/SNI**. Không chuyển sang URL IP literal rồi kết luận lỗi SNI là lỗi network; không dùng `-k`/`--insecure` như biện pháp khắc phục production.

### 14.4. TLS encrypted packet không đồng nghĩa không có HTTP

Khi PCAP không chứa decryption secrets, Wireshark có thể không decode HTTP body/status trong TLS application data. “Không thấy HTTP 200 trong PCAP” **không chứng minh server không trả HTTP**. Dùng client/proxy/backend access logs hoặc capture tại endpoint đã giải mã theo phạm vi cho phép, không tự thu TLS secrets.

## 15. HTTP, HTTP/2 và gRPC: phân tích status theo đúng connection/stream

### 15.1. HTTP 502/504 từ proxy là phản hồi thật, không phải TCP SYN error phía client

Client nhận HTTP 502 hoặc 504 nghĩa downstream path đã truyền được **HTTP response từ một gateway/proxy**. Cần xem connection **proxy→backend**:

```text
Client --- TCP/TLS A ---> Reverse proxy --- TCP/TLS B ---> Backend
                 |                        |
                 | HTTP 502/504           | upstream reset/timeout?
                 v                        v
       Downstream có response     cần capture/log trên B
```

Một Expert item “TCP Retransmission” ở TCP A chưa chứng minh upstream B mất packet. Nếu proxy terminate TLS và tạo một TCP connection B khác, `tcp.stream` và TCP seq numbers **không liên tục** giữa hai leg.

### 15.2. HTTP/2 RST_STREAM khác TCP RST

- **TCP RST** phá/đóng TCP connection; có thể ảnh hưởng mọi HTTP/2 streams trên connection đó.
- **HTTP/2 RST_STREAM** kết thúc một HTTP/2 stream cụ thể; TCP connection có thể tiếp tục phục vụ streams khác.
- **HTTP/2 GOAWAY** dùng trong connection drain/không nhận stream mới; không tự là sự cố mạng.
- **HTTP/2 PING** kiểm tra connection-level, không chứng minh backend business API khỏe.

Các HTTP/2 flags/frame types có display filters theo phiên bản, chẳng hạn `http2.type == 3` cho RST_STREAM và `http2.type == 7` cho GOAWAY. Để biết stream nào lỗi, xem HTTP/2 **stream ID** và log tương ứng; không chỉ đếm TCP retransmissions chung connection.

### 15.3. gRPC status thường nằm ở trailers

Trong gRPC native qua HTTP/2:

```text
HTTP/2 HEADERS:
  :status = 200

HTTP/2 DATA:
  (message bytes...)

HTTP/2 trailers:
  grpc-status = 14  # UNAVAILABLE, minh họa
```

HTTP/2 `:status=200` **không chứng minh RPC thành công**; client cần final `grpc-status` hoặc xác định stream kết thúc lỗi trước trailers. Một stream reset có thể khiến client báo UNAVAILABLE/INTERNAL tùy ngữ cảnh. Đọc log client/proxy/backend và gRPC deadline, không suy nguyên nhân chỉ từ Expert item.

### 15.4. Retry có thể che transport failure

Proxy hoặc client có thể retry một upstream TCP reset và cuối cùng trả HTTP 200. Expert Information ghi RST/retransmission của attempt #1, còn dashboard chỉ có 200 của attempt #2. Cần **request ID, attempt ID, upstream address, retry policy và kết quả nghiệp vụ**.

Không tự retry POST/gRPC method có side effects vì TCP timeout **không chứng minh backend chưa xử lý/commit**. Xem idempotency key và trace nghiệp vụ.

## 16. QUIC/HTTP/3: không gán nhãn TCP cho UDP

HTTP/3 chạy trên QUIC/UDP, thường UDP/443. Một PCAP lọc `tcp port 443` có thể bỏ qua traffic HTTP/3 và không sinh TCP expert items, dù ứng dụng hoạt động.

```text
Browser -- QUIC / UDP 443 --> Edge
          |
          +-- Packet Number spaces / ACK frames
          +-- Connection IDs / migration
          +-- Stream-level và connection-level errors
```

QUIC có cơ chế packet numbering, ACK và loss detection **khác TCP**, phần lớn nội dung được mã hóa. Không suy “không có TCP retransmission = không mất QUIC packet”. Đối chiếu QUIC dissector, handshake, connection IDs, logs/qlog (nếu có và được phép), UDP path, firewall idle timeout và trạng thái fallback HTTP/2.

Nếu user báo HTTP/3 timeout nhưng `curl --http1.1` thành công, hai phép thử không cùng transport. Phải kiểm chứng đúng protocol của flow thực.

## 17. Đối chiếu hai điểm bắt: từ expert heuristic tới bằng chứng đường mạng

### 17.1. Sơ đồ điểm quan sát

```mermaid
flowchart LR
    C["Client<br/>PCAP C"] -->|"TCP flow A"| F["Firewall/NAT<br/>PCAP FI, FO"]
    F -->|"Tuple có thể đổi"| P["Proxy/LB<br/>PCAP downstream/upstream"]
    P -->|"TCP flow B nếu proxy terminate"| S["Backend<br/>PCAP S"]
```

Không phải network nào cũng có đủ các hop. Với NAT, **cùng flow** có thể đổi IP/port; với TCP proxy, **hai flow độc lập**. Chọn các điểm đo phù hợp câu hỏi, không cần bắt full payload tất cả các điểm.

### 17.2. Bốn câu hỏi khi so packet qua ranh giới

1. **Có cùng flow thực không?** Kiểm tra original/translated tuple, TCP seq, protocol và request/connection ID.
2. **Capture đồng bộ chưa?** Timezone, NTP/PTP offset, timestamp resolution và clock skew.
3. **Điểm quan sát có nhìn cùng dạng packet không?** Inner vs outer VPN, trước/sau NAT, offload, checksum, VLAN.
4. **Các capture có mất gói không?** `tcpdump/dumpcap` drop counters, filter, snaplen và capture start/end.

### 17.3. Một ví dụ có căn cứ mạnh hơn Expert Information

```text
Đúng flow A: 10.10.1.15:51500 -> 203.0.113.80:443 TCP

09:10:00.000 C egress   SYN seq=100
09:10:00.002 FI ingress SYN seq=100
09:10:00.003 FW log     DROP same tuple/rule
09:10:00.004 FO egress  Không thấy SYN, capture filter/clock đã kiểm tra
09:10:01.000 C egress   SYN retransmission
09:10:03.000 Client     connect timeout
```

Kết luận hợp lý: có bằng chứng mạnh SYN bị chặn trong đoạn qua firewall với rule được log, nếu tất cả điểm đo là những nơi packet phải đi theo route thực. Bản Expert Information ở client có “TCP Retransmission” **chỉ là một phần bằng chứng**.

### 17.4. Ví dụ bác bỏ kết luận mất gói

```text
Expert: Previous segment not captured, frame 212

PCAP sender: frame seq=2000 len=1000 có mặt
PCAP receiver: seq=2000 len=1000 cũng có mặt
PCAP giữa đường: thiếu frame vì capture drop counters tăng
```

Kết luận: missing segment nằm ở **bản ghi tại điểm giữa**, không đủ bằng chứng packet thất lạc trên mạng. Không chỉnh route/firewall để sửa lỗi do capture.

### 17.5. Giới hạn của so hai file

Nếu đã SNAT, source IP/port thay đổi; nếu TLS terminating proxy, TCP seq/ack thay đổi; nếu ESP/VXLAN, packet inner/outer khác; nếu QUIC migration, 5-tuple thay đổi nhưng connection ID có thể giữ continuity. Cần **mapping và đúng lớp** trước khi match.

## 18. Case study A — Retransmission sau idle: packet thật mất hay conntrack hết state?

**Triệu chứng:** Request đầu sau 70 giây idle trên một HTTP/1.1 upstream connection từ proxy tới backend bị 504; request mới ngay sau đó thành công.

**Expert Information:** Nhiều TCP retransmission trên `tcp.stream == 12`, không có response từ backend trong PCAP phía proxy.

**Các giả thuyết:**

- Stateful firewall/NAT hết flow state sau 60 giây và **silent drop** data trên connection cũ.
- Backend chủ động FIN nhưng proxy nhận/đọc chưa đúng, gây race khi reuse.
- Network packet loss độc lập với idle.
- Capture phía proxy bị thiếu ACK vì filter/capture loss.
- Backend nhận request nhưng quá tải/không trả response.

**Thử nghiệm:**

1. Thu TCP stream từ trước request đầu qua khoảng idle tới request lỗi.
2. Đọc **SYN gốc**, last packet before idle, FIN/RST trong idle.
3. Xác minh request sau idle dùng **cùng TCP sequence space** hay có SYN mới.
4. Bắt proxy egress và backend ingress, đọc conntrack/LB session log.
5. Dùng connection mới làm đối chứng cùng backend/path.
6. Không retry request ghi dữ liệu nếu chưa có idempotency.

**Kết luận có thể bảo vệ:** “Proxy gửi lại data trên TCP connection cũ, backend-side capture không thấy packet sau idle và FW session log có expiry cùng 5-tuple” nếu thu đủ chứng cứ. **Không** kết luận chỉ từ “Wireshark báo retransmission”.

## 19. Case study B — Duplicate ACK hàng loạt nhưng không có lỗi người dùng

**Triệu chứng:** Wireshark thấy 300 duplicate ACKs trong PCAP 10 phút; người vận hành lo ngại link có vấn đề. HTTP latency p95 vẫn bình thường, retry rate không tăng.

**Điều tra:**

- Sắp xếp expert items theo `tcp.stream` và timestamp.
- 280 events thuộc một bulk TCP download lớn, không liên quan service đang điều tra.
- Sequence ranges cho thấy một số segments đến out-of-order rồi được SACK/ACK; connection phục hồi và đạt throughput dự kiến.
- Capture là switch SPAN có dấu hiệu packet loss trong mirror; sender/receiver không có bằng chứng mất tương ứng.

**Kết luận:** Có packet reorder hoặc capture artifact trong bulk flow; chưa có bằng chứng ảnh hưởng API. Số lượng Expert warnings không thể thay thế **phân tích theo affected flow và impact metrics**.

**Bài học:** Không tối ưu router/firewall chỉ để giảm số warning trong PCAP khi chưa chứng minh liên hệ với symptom.

## 20. Case study C — “Malformed” xuất hiện vì bắt trên sai cổng/protocol

**Triệu chứng:** Wireshark báo nhiều malformed HTTP packets ở TCP port 8080. Backend log cho thấy service chạy **h2c (HTTP/2 cleartext)** trên port đó.

**Phép kiểm tra:**

1. Xác định protocol ứng dụng và điểm TLS termination từ cấu hình/owner.
2. Xem raw bytes và frame history, có HTTP/2 connection preface/frames hợp lệ không?
3. Kiểm tra Wireshark **Decode As** và TCP desegmentation settings.
4. Bắt từ đầu connection, snaplen đủ để decode, không dùng truncated derivative.
5. Đối chiếu backend/client logs và thử request được phép.

**Kết luận:** Nếu decode đúng HTTP/2 làm mất cảnh báo HTTP/1.1 malformed, lỗi là **giả định dissector**, không phải backend gửi HTTP sai. Ngược lại nếu raw framing thực sự sai khi đã decode đúng, tiếp tục điều tra protocol bug.

**Không làm:** Bỏ qua cảnh báo malformed mà không kiểm tra, hoặc nâng cấp backend chỉ vì dissector sai.

## 21. Case study D — Zero Window xuất hiện ở máy nhận, không phải lỗi firewall

**Triệu chứng:** Một gRPC streaming response chậm; Wireshark trên backend thấy ZeroWindow liên tục do client side gửi window=0.

**Phân tích:**

- Với packet **client → backend** quảng bá receive window=0, client đang báo không nhận thêm data trong thời điểm đó.
- Kiểm tra socket receive buffers, client consume speed, GC pause và application backpressure.
- Đọc window update, zero window probes, TCP retransmission và gRPC stream deadlines.
- Đối chiếu metrics client và server. Nếu cùng lúc client CPU bão hòa hoặc ứng dụng không đọc stream, đó là giả thuyết mạnh hơn firewall drop.

**Kết luận đúng mức:** “Client liên tục quảng bá receive window=0 trong interval trùng với latency; cần kiểm tra client read path/buffer” — không nói chắc “mạng quá tải” chỉ vì có Warning trong Expert Information.

## 22. Case study E — Checksum warning trên outbound capture nhưng peer bình thường

**Triệu chứng:** PCAP trên Linux server báo nhiều “Bad TCP checksum” outbound. Client nhận HTTP 200 và ACK đủ.

**Đối chứng:**

- `ethtool -k` nếu được phép cho thấy TX checksum offload bật.
- Capture từ peer hoặc switch mirror cho thấy checksum on-wire hợp lệ.
- Interface/NIC error counters không tăng tương ứng.
- TCP latency và retransmission không bất thường.

**Kết luận:** Dấu hiệu tương thích checksum offloading tại điểm bắt, chưa có căn cứ lỗi wire. Không tắt offload production chỉ để sửa Expert flags; ghi rõ giới hạn capture.

## 23. Case study F — TLS alert từ edge, nhưng HTTP backend không nhận request

**Triệu chứng:** Client có TLS handshake failure trên IPv6, còn IPv4 cùng hostname trả HTTP 200. Expert Information cho thấy một alert hoặc TLS protocol event ở IPv6 flow.

**Phương pháp:**

1. Cố định từng A/AAAA endpoint với `curl -4/-6 --resolve`, giữ hostname/SNI.
2. Kiểm tra IPv6 SYN/SYN-ACK, TLS ClientHello, ServerHello, ALPN, certificate verification.
3. Đọc client error và edge TLS logs; xem mTLS, SNI/cert chain, policy khác giữa IPv4 và IPv6 LB frontends.
4. Nếu TLS chưa hoàn tất, backend HTTP logs **có thể không có request**, điều đó là dự kiến.
5. Nếu TLS 1.3 encrypted alert, Wireshark có thể không thấy alert reason; không đoán từ sự vắng mặt.

**Kết luận:** Lỗi đang ở giai đoạn TLS frontend của IPv6 endpoint nếu TCP OK và TLS verify/handshake fail được client+edge xác nhận. Không suy “backend HTTP 500” khi request chưa đến tầng HTTP.

## 24. Case study G — HTTP/2 RST_STREAM bị nhầm với TCP reset

**Triệu chứng:** Một RPC trong HTTP/2 connection lỗi; Wireshark báo protocol event và chuyên viên nói “TCP connection đã bị reset”.

**Đối chứng:**

```text
TCP connection A vẫn ESTABLISHED
HTTP/2 stream 3: HEADERS -> DATA -> RST_STREAM
HTTP/2 stream 5: HEADERS -> DATA -> trailers hoàn tất
TCP FIN/RST: không có ở thời điểm stream 3 lỗi
```

**Kết luận:** Sự kiện là **RST_STREAM của stream 3**, không phải TCP RST phá toàn connection. Điều tra gRPC deadline/cancellation, proxy stream reset reason, backend logs và status/trailers; không sửa TCP routing nếu không có bằng chứng network drop.

### 24.1. Bài học chung từ các case

Trong tất cả các case, cảnh báo expert **đúng vai trò khởi đầu** khi dẫn tới câu hỏi kỹ thuật và packet liên quan. Sai lầm xuất hiện khi người điều tra **nhảy từ tên cảnh báo sang tên nguyên nhân** mà bỏ qua flow, capture artifacts, endpoint logs và lớp giao thức.

## 25. Runbook chẩn đoán 12 bước

### Bước 1 — Chốt symptom của người dùng

Ghi client/process/namespace, hostname/IP, protocol, thời điểm, lỗi chính xác, request/attempt ID, tỷ lệ lỗi và ảnh hưởng. Không dùng nhãn “mạng bất ổn” làm đầu vào duy nhất.

### Bước 2 — Xác nhận file nguồn và phạm vi

Điểm bắt ở đâu, interface nào, trước/sau NAT, proxy downstream/upstream, IPv4/IPv6, TCP/QUIC? Ghi timezone, version, snaplen, filter, dropped packets và hash khi cần.

### Bước 3 — Chỉ chọn flows liên quan

Dùng DNS/socket/proxy logs tìm **remote IP, source port, upstream address, stream**. Nếu PCAP có hàng nghìn flows, đừng đọc Expert Information aggregate như thuộc một service.

### Bước 4 — Mở Expert Information và phân nhóm

Ghi expert events theo severity/group, protocol, time và stream. Chọn những items trùng affected flow; những items ngoài phạm vi có thể ghi nhận riêng nhưng không gộp nguyên nhân.

### Bước 5 — Nhảy về đúng frame và khoảng lân cận

Xem frame đã highlight, các packets trước/sau, seq/ack/window/options, flags và payload length. Không kết luận chỉ từ dòng Info.

### Bước 6 — Kiểm tra capture artifacts

Capture từ đầu connection chưa? Có dropped packets, duplicate due multi-interface, snaplen truncation, wrong dissector, offload/encapsulation, asymmetric path không?

### Bước 7 — Dựng timeline layer-by-layer

DNS → route/neighbor → TCP SYN/SYN-ACK/ACK → TLS → HTTP/gRPC → backend response. Với proxy, dựng timeline **riêng cho từng TCP leg**.

### Bước 8 — Đối chiếu ACK/SACK/window theo đúng chiều

Với retransmission/duplicate ACK, xác định byte range, sender, receiver, ACK direction, SACK range và timing. Với zero window, xác định **ai quảng bá zero window**.

### Bước 9 — Bổ sung một điểm đo độc lập

Nếu cần định vị packet loss, bắt thêm tại phía nhận hoặc trước/sau firewall, giữ cùng flow/time và NAT mapping. Không yêu cầu full capture nhiều tenants nếu chỉ cần TCP flags.

### Bước 10 — Ghép application và policy logs

Client error, proxy upstream status/retry, backend request trace, firewall decision, conntrack state, LB health; kiểm tra có thực cùng request/attempt hay chỉ trùng hostname.

### Bước 11 — Viết kết luận theo cấp độ chắc chắn

Phân biệt **Observed**, **Inferred**, **Unknown**; đưa ra tối thiểu một phản ví dụ có thể bác bỏ giả thuyết, không ấn định nguồn lỗi chỉ từ Expert warning.

### Bước 12 — Xác minh sau thay đổi có kiểm soát

Khi chủ hệ thống phê duyệt fix, đo lại cả **packet path, status, latency, retries, error rate và tác dụng phụ**. Nếu Expert warnings vẫn còn ở flow không liên quan mà triệu chứng đã hết, không tự coi fix thất bại.

## 26. Mẫu báo cáo có chứng cứ

Ví dụ giả định; các địa chỉ và thời điểm phục vụ đào tạo:

```text
Incident              : WS-EXPERT-DEMO-009
Symptom               : GET /health timeout một số lần sau idle
Time window           : 2026-12-08 09:10–09:20 ICT (+07:00)
Source/process        : Client app orders 10.10.1.15:51500
Destination           : 203.0.113.80:443 TCP/HTTPS
Actual path           : Client -> FW-A -> proxy -> backend
Capture               : Proxy upstream eth1, single interface, full TCP headers
File hash             : Chưa ghi; phải điền SHA256 thực nếu bàn giao
Wireshark version     : Ghi version thực tại máy phân tích
Capture quality       : Bắt trước request; kernel drops=0 theo công cụ
Expert events         : TCP Retransmission frames 314, 322
Selected tcp.stream   : 7 (chỉ có nghĩa trong file này)
Packet evidence       : Seq=2000 Len=1000 gửi lại sau 1.0s
ACK/SACK              : Không thấy ACK cho đoạn trong capture tại proxy
Opposite-side PCAP    : Chưa có
FW/session logs       : Chưa được cung cấp
Application outcome   : Client báo HTTP 504 từ gateway
Observed              : Proxy gửi lại segment đã gửi trên upstream TCP flow
Inferred              : Có khả năng mất data/ACK trên upstream path
Unknown               : Segment đầu có đến backend chưa; hop rơi ở đâu
Next discriminating   : Đồng bộ capture proxy egress và backend ingress,
                        kiểm tra FW conntrack/session state cùng tuple
Not justified         : Chưa có căn cứ thay route, MTU hay firewall rule
Data handling         : Chỉ chia sẻ metadata đã giảm dữ liệu, không raw tokens
```

### 26.1. Ba cấp độ phát biểu có thể bảo vệ

| Cấp | Ví dụ | Điều kiện |
|---|---|---|
| **Quan sát trực tiếp** | “Trong PCAP A, cùng sequence range đã được sender gửi hai lần.” | Đã xác minh cùng stream/source, không phải capture duplicate |
| **Suy luận có căn cứ** | “Nhiều khả năng ACK/data bị thất lạc trước sender.” | Timing, ACK/SACK và đối chứng phù hợp, còn giới hạn |
| **Kết luận nguyên nhân** | “FW-A drop TCP segment thuộc flow này theo policy X.” | Ingress/egress packets, log rule/tuple/time và điểm bắt hợp lệ |

Không chuyển từ cấp 1 lên cấp 3 chỉ nhờ mức severity “Error”.

## 27. Sai lầm phổ biến khi dùng Expert Information

- **“Warning = nguyên nhân.”** Warning là chú giải của dissector, cần kiểm tra packet và context.
- **“Error = incident severity cao.”** Severity expert khác mức ưu tiên kinh doanh.
- **“120 retransmissions = mất 120 packets trên dây.”** Có thể cùng đoạn gửi lại nhiều lần, nhiều flows, capture artifacts.
- **“Previous segment not captured = network packet loss.”** Có thể bắt muộn, BPF filter sai hoặc capture buffer drop.
- **“ACKed unseen segment = receiver gian lận sequence.”** Có thể capture thiếu data hướng đi.
- **“Dup ACK chứng minh ACK direction bị mất.”** Có thể receiver đang đợi missing data chiều ngược lại.
- **“Out-of-order luôn là lỗi router.”** Có thể đa queue, ECMP, capture at any hoặc reorder bình thường.
- **“Zero window nghĩa server không nhận data.”** Phải xem ai gửi advertised window=0, client hay server.
- **“Window Full nghĩa receiver hỏng.”** Đây là flow-control heuristic, có thể là trạng thái bình thường.
- **“Bad checksum trên outbound PCAP = lỗi NIC trên dây.”** Checksum offload có thể là nguyên nhân.
- **“Malformed là attack hoặc gói thật hỏng.”** Có thể decode sai protocol, partial capture, truncated snaplen.
- **“Không thấy DNS response nghĩa resolver không trả.”** Có thể capture sai interface, DoH/DoT, return path khác.
- **“DNS NXDOMAIN luôn là sự cố.”** Có thể là kết quả đúng hoặc lookup của search suffix.
- **“ICMPv6 Packet Too Big là lỗi phải chặn.”** PTB cần cho Path MTU Discovery.
- **“TLS alert cho biết certificate nào sai.”** TLS 1.3 alerts có thể encrypted và client logs mới có thông tin.
- **“Không thấy HTTP trong TLS PCAP nghĩa backend không trả.”** Traffic mã hóa làm Wireshark không đọc được nội dung.
- **“HTTP 200 headers nghĩa gRPC call hoàn tất.”** Cần `grpc-status` trailers/stream completion.
- **“HTTP/2 RST_STREAM là TCP RST.”** Một stream reset không nhất thiết phá TCP connection.
- **“Không có TCP analysis warning nên QUIC tốt.”** QUIC/UDP có analysis/loss semantics riêng.
- **“tcp.stream == 7 giống nhau ở mọi PCAP.”** Stream index chỉ mang nghĩa nội bộ file phân tích.
- **“Bắt ở proxy frontend đã biết backend packet loss.”** Proxy tách upstream TCP connection và sequence space.
- **“IP trước/sau NAT khác thì không ghép được.”** Dùng NAT mapping, port/timing và packet context.
- **“Một PCAP đủ xác định hop rơi.”** Nhiều trường hợp cần capture ở hai phía hoặc thiết bị log.
- **“Cứ tăng timeout nếu thấy retransmission.”** Timeout chỉ là triệu chứng; chỉnh sai có thể che nguyên nhân.
- **“Chia sẻ Follow TCP Stream thoải mái.”** Có thể chứa token, Cookie, body và thông tin khách hàng.
- **“Khác version Wireshark mà expert counts khác là network đổi.”** Preferences/dissector cũng ảnh hưởng counts.

## 28. Bài tập tự đánh giá

### Bài tập 1 — Đếm retransmissions

Expert Information báo 50 TCP Retransmission events trong file có 500 TCP conversations. Có thể kết luận API `api.example.com` mất 50 packets không?

**Đáp án:** Không. Phải chọn affected flow theo request/timestamp/IP/port, xem stream và sequence ranges. Expert events có thể thuộc flows khác, cùng đoạn gửi lại nhiều lần hoặc capture artifact.

### Bài tập 2 — Missing segment

Frame 200 có Seq=1000 Len=1000; frame 201 có Seq=3000 Len=1000 và được gắn “Previous segment not captured”. Điều gì chắc chắn?

**Đáp án:** Trong lịch sử capture đến thời điểm phân tích chưa có đoạn bytes 2000..2999 theo hiểu biết dissector. Chưa chứng minh packet thất lạc trên mạng; có thể capture mất/bắt muộn hoặc flow reassembly không đầy đủ.

### Bài tập 3 — Retransmission do ACK mất

Sender gửi seq=2000 len=1000, receiver đã nhận và phát ACK=3000 nhưng ACK bị drop trước sender. Sender retransmit. Expert Information có thể báo gì?

**Đáp án:** TCP Retransmission ở sender capture. Cảnh báo này không phân biệt tự động data mất với ACK mất; cần capture phía nhận và ACK path.

### Bài tập 4 — Duplicate ACK xác nhận hướng nào?

Receiver gửi nhiều ACK=2000 cùng SACK 3000..5000. Dữ liệu bytes 2000..2999 của hướng nào cần kiểm tra?

**Đáp án:** Chiều **sender dữ liệu → receiver gửi ACK**; receiver đang đợi bytes bắt đầu tại 2000 và đã nhận một số bytes đến sau. Duplicate ACK không tự chứng minh chiều truyền ACK bị nghẽn.

### Bài tập 5 — Zero Window do ai?

Server capture thấy các TCP packets **client → server** quảng bá window=0. Hệ thống nào đang thông báo thiếu khả năng nhận dữ liệu?

**Đáp án:** Client, vì advertised window trong packet do client gửi đại diện receive window của client. Kiểm tra client socket read/application backpressure, window update và timeline; chưa cần quy firewall.

### Bài tập 6 — Checksum warning trên host

Server host capture báo Bad TCP checksum outbound, nhưng client capture có checksum hợp lệ và nhận HTTP 200. Giả thuyết ưu tiên?

**Đáp án:** Checksum offloading tại host sender. Cần đọc NIC offload/capture path và counters; không kết luận wire corruption.

### Bài tập 7 — Expert Information có Error “Malformed”

Một PCAP bị cắt `-s 96` ở điểm có VXLAN inner HTTP/2; dissector hiển thị Malformed Packet. Có thể khẳng định ứng dụng gửi frame sai không?

**Đáp án:** Không. Snaplen có thể thiếu inner header/payload, decode sai protocol hoặc reassembly thiếu. Phải kiểm tra captured length, decode, đúng interface và capture đủ bytes trong môi trường được phép.

### Bài tập 8 — ICMPv6 Packet Too Big

Client IPv6 kết nối TCP thành công, nhưng TLS handshake lớn treo qua tunnel. Capture có ICMPv6 Packet Too Big gửi về client. Nên làm gì?

**Đáp án:** Điều tra Path MTU Discovery, packet size/MTU/tunnel overhead, việc PTB tới nguồn và sender điều chỉnh segment size; không coi PTB là packet lỗi cần chặn. Kiểm tra capture hai phía và retransmissions.

### Bài tập 9 — TLS 1.3 alert

Client báo TLS handshake error nhưng Wireshark không decode được cleartext TLS alert. Có thể kết luận không có alert không?

**Đáp án:** Không. TLS 1.3 có encrypted alerts sau giai đoạn đầu; PCAP thiếu decryption có thể không hiển thị lý do. Dùng client/edge TLS logs, SNI/ALPN/cert details và giai đoạn TCP/TLS thực.

### Bài tập 10 — HTTP/2 stream reset

Một HTTP/2 connection phục vụ streams 3 và 5. Stream 3 có RST_STREAM, stream 5 hoàn tất. Có thể gọi toàn TCP connection đã bị reset không?

**Đáp án:** Không. RST_STREAM kết thúc một HTTP/2 stream cụ thể; TCP vẫn có thể phục vụ stream khác. Cần đọc HTTP/2 stream ID, error code và log, không nhầm với TCP RST.

### Bài tập 11 — gRPC trả HTTP 200

HTTP/2 headers có `:status=200`, trailers có `grpc-status=14`. RPC có thành công không?

**Đáp án:** Không; `grpc-status=14` là UNAVAILABLE. Cần phân biệt HTTP transport status với final gRPC status và nguyên nhân downstream/upstream.

### Bài tập 12 — Cảnh báo không liên quan triệu chứng

PCAP API timeout lúc 09:10 nhưng hầu hết retransmissions thuộc tải file lúc 08:50. Bạn nên ưu tiên gì?

**Đáp án:** Flow/attempt trùng timestamp và 5-tuple API đang lỗi, kể cả khi chỉ có một expert item hoặc không có expert item. Tổng cảnh báo ngoài cửa sổ không chứng minh nguyên nhân của API.

### Bài tập 13 — Chỉ bắt ở một router

Router capture thấy một SYN inbound, không thấy egress. Có chắc router drop theo policy không?

**Đáp án:** Chưa. Cần kiểm tra route, NAT/tuple sau translation, interface egress thật, capture loss, offload, local delivery và policy logs/counters. Nếu không có chứng cứ rule drop đúng flow, chưa gọi đó là root cause.

### Bài tập 14 — PCAP ở hai phía TCP proxy

Client→proxy có `tcp.stream == 2`, proxy→backend có `tcp.stream == 4`. Có thể dùng TCP sequence number để nối trực tiếp packets hai phía không?

**Đáp án:** Không, vì TCP proxy tạo hai connections và hai sequence spaces độc lập. Dùng request/trace ID, proxy connection/upstream logs và timing, không chỉ seq numbers.

### Bài tập 15 — Bắt giữa stream

Capture bắt sau khi TCP handshake đã hoàn tất, Wireshark cảnh báo ACKed unseen segments và window anomalies. Nên đánh giá confidence ra sao?

**Đáp án:** Thấp hơn đối với những kết luận phụ thuộc lịch sử sequence/window scaling. Bắt lại từ đầu connection khi được phép, xem capture start và packet loss, đối chiếu endpoint logs; không quy network loss chỉ từ nhãn.

### Bài tập 16 — tcpdump -i any tạo duplicate

PCAP từ `-i any` trên một router Linux có cùng TCP packet ở veth ingress và NIC egress, Wireshark đánh dấu retransmission. Có thể là retransmission trên dây không?

**Đáp án:** Có thể nhưng chưa đủ căn cứ; hai bản có thể là cùng forwarded packet được quan sát hai lần. Tách interface metadata và bắt một điểm cụ thể; so timestamps/seq/ACK.

### Bài tập 17 — DNS RCODE

Một response DNS có RCODE=NXDOMAIN cho `missing.example.com`, trong khi A/AAAA của `api.example.com` được trả bình thường. Có thể nói lỗi DNS của API không?

**Đáp án:** Chưa. Hai QNAME khác nhau; NXDOMAIN có thể là kết quả đúng hoặc probe/search suffix. Ghép đúng query/response ID, QNAME, QTYPE, resolver/source/time với request API.

### Bài tập 18 — Hết timeout nhưng backend có thể đã commit

Client thấy HTTP 504 từ proxy; Expert Information báo upstream retransmission. Có thể retry POST tạo đơn an toàn vì “gói đã mất” không?

**Đáp án:** Không. HTTP 504/retransmission không chứng minh backend chưa nhận request hoặc commit. Cần backend request/transaction IDs, idempotency policy và log từng attempt trước khi retry.

---

**Kết luận:** Khi Expert Information trong Wireshark báo bất thường, hãy làm đúng chuỗi **triệu chứng → affected flow → expert event → frame và các gói lân cận → sequence/ACK/window/protocol semantics → kiểm tra capture artifacts → đối chứng hai điểm và logs → kết luận theo mức chắc chắn**. Nhãn “Retransmission”, “Duplicate ACK”, “Malformed” hay “Error” chỉ là **tín hiệu cần điều tra**; chúng không thay thế bằng chứng về nơi packet thực sự đi qua, trạng thái TCP/TLS/HTTP/gRPC và kết quả nghiệp vụ. Chẩn đoán mạng có chất lượng là **xác minh chứ không sửa cấu hình theo phỏng đoán**.

