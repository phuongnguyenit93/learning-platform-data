# Lưu pcap hoặc pcapng và xoay tệp để theo dõi lỗi gián đoạn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một lỗi kéo dài vài giây mỗi giờ cần cơ chế **bắt gói liên tục có giới hạn**, thay vì chỉ bắt đầu capture sau khi người dùng báo lỗi.
- Phân biệt **pcap** và **pcapng**: dữ liệu packet, timestamps, giao diện, khả năng tương thích và metadata nhạy cảm.
- Thiết kế capture theo **đúng nguồn–đích, giao thức, cổng, interface, chiều đi/về, network namespace**, đồng thời chọn capture filter và snaplen đủ cho giả thuyết.
- Sử dụng `tcpdump -C/-W` cho vòng xoay theo dung lượng, `tcpdump -G` cho phân đoạn theo thời gian, và `dumpcap -b` cho pcapng ring buffer.
- Ước lượng dung lượng, khoảng lịch sử có thể giữ, số lượng file, tác động IO và packet drops; nhận ra những rủi ro khi vòng xoay ghi đè chứng cứ.
- Dừng capture an toàn, đọc lại từng file, xem khoảng timestamps thực, ghi SHA-256, bảo quản bản gốc và chia sẻ dữ liệu theo chính sách.
- Đối chiếu PCAP với log DNS, TCP, TLS, HTTP/gRPC, NAT và proxy để khoanh vùng thay vì thay cấu hình dựa trên suy đoán.

Bài thuộc chương **Bắt gói tin** trong mô-đun **NETWORK_TROUBLESHOOTING**: rèn quy trình từ xác định triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP, dùng công cụ đo, phân tích gói và log để tìm nguyên nhân. Trọng tâm là **giữ đúng gói tin trước, trong và sau một sự cố hiếm gặp**, với tài nguyên và quyền riêng tư được kiểm soát.

> **Giới hạn:** Ví dụ dùng `api.example.test` và các dải IP tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`. Không chạy chúng như các đích Internet thực. Chỉ bắt traffic được phép quản trị; các lệnh lưu dữ liệu trên máy đích là ví dụ, không phải yêu cầu thực thi trên hệ thống production không được phê duyệt.

## 1. Vì sao lỗi gián đoạn cần xoay tệp?

### 1.1. Capture phải có trước thời điểm lỗi

Một client đôi lúc nhận TCP reset tại 10:18:42, lỗi chỉ kéo dài 8 giây. Nếu đội trực bắt đầu capture lúc 10:21, kết nối có thể đã bình thường.

~~~text
10:00               10:18:42   10:18:50        10:21
  |--------------------|-----------|-------------|
  Mạng bình thường     LỖI        Tự phục hồi   Người trực chạy tcpdump

Capture chỉ chạy từ 10:21:
  Không thể hiện packet của sự cố 10:18.
~~~

Một vòng xoay có thể liên tục lưu dữ liệu mới, chỉ giữ N file mới nhất:

~~~text
[File 1] -> [File 2] -> [File 3] -> [File 4]
    ^                                     |
    +--------- khi hết vòng --------------+

Khi sự cố xuất hiện:
  Khoanh mốc thời gian -> giữ các file liên quan -> đọc/đối chiếu log.
~~~

**Vòng xoay không tự lưu được sự cố vĩnh viễn.** Nếu đội trực biết lỗi sau khi file cũ đã bị ghi đè, packet không thể khôi phục từ ring. Cần thiết kế **retention đủ dài + phản ứng bảo toàn chứng cứ**.

### 1.2. Những trường hợp phù hợp

- TCP connect timeout hoặc reset lẻ tẻ, nghi timeout của NAT, stale keep-alive hoặc backend restart.
- DNS UDP query có lúc không có reply, cần xem query ID, resolver IP, retransmission và đường về.
- VPN failover, routing/MTU thay đổi khiến HTTPS tải dữ liệu lớn bị treo.
- Chỉ một backend của load balancer có reset/502/504, cần capture đúng chặng proxy → backend.
- IPv6/QUIC lỗi theo đợt, muốn giữ ICMPv6 Packet Too Big, TCP/UDP flow và lựa chọn IP family.
- gRPC stream ngắt không đều, cần ghép TCP stream reset với log RPC, deadline và proxy.

Không dùng PCAP mặc định nếu lỗi đã có đủ chứng cứ ở L7, ví dụ WAF báo rule ID rõ ràng cho HTTP 403. Bắt traffic không liên quan làm tăng chi phí và nguy cơ lộ dữ liệu.

## 2. pcap và pcapng: định dạng khác cơ chế xoay

### 2.1. PCAP

`pcap` truyền thống chứa header file và các bản ghi packet với timestamps, captured length, original length và thông tin link-layer tương ứng. Nó phổ biến trong `tcpdump`, Wireshark và nhiều parser.

Ưu điểm: đơn giản, nhiều công cụ đọc được, thích hợp một interface/link type. Giới hạn: metadata cho nhiều interface có link types khác nhau, comments và capture context không phong phú như pcapng.

Không mặc định mọi pcap có cùng độ phân giải thời gian: có biến thể microsecond/nanosecond và cách đọc khác theo parser. Đuôi `.pcap` **không phải bằng chứng chắc** về bytes bên trong file.

### 2.2. PCAPNG

`pcapng` là định dạng theo block, có thể chứa thông tin giao diện, timestamp resolution, packet records, comments và metadata khác **khi công cụ tạo ra chúng**. Nó thuận lợi với capture nhiều interface hoặc cần metadata như link type/ID giao diện.

Tuy nhiên, không phải mọi chương trình đều ghi đủ metadata, và công cụ cũ có thể không đọc được một số pcapng. File pcapng cũng có thể chứa interface name, host name hoặc dữ liệu khác cần bảo vệ.

| Tiêu chí | pcap | pcapng |
| --- | --- | --- |
| Packet bytes và timestamps | Có | Có |
| Tương thích công cụ cũ | Thường rộng | Phụ thuộc parser/phiên bản |
| Nhiều interface/link type trong một file | Hạn chế ở pcap cổ điển | Được thiết kế hỗ trợ |
| Comments, capture/interface metadata | Ít | Có thể có |
| Tự xoay tệp | Không phải tính năng của định dạng | Không phải tính năng của định dạng |
| Tự chứng minh không mất gói | Không | Không |

**Chọn format độc lập với rotation.** `tcpdump` thường xuất pcap cổ điển; `dumpcap` của Wireshark hỗ trợ pcapng. Đọc lại metadata/file type bằng tool thực, không đổi phần mở rộng để “chuyển định dạng”.

### 2.3. PCAP không phải nhật ký đầy đủ toàn mạng

Một file chỉ cho thấy traffic đã qua điểm đo, khớp capture filter, chưa bị capture drop và còn được ring giữ lại. Nó không cho biết trực tiếp:

- Packet bị drop trước điểm capture.
- Flow trên interface hoặc namespace khác.
- Giao thức HTTP trong session TLS/QUIC đã mã hóa nếu không có quyền giải mã hợp lệ.
- Backend nào được proxy gọi khi chỉ capture ở client.
- Dữ liệu đã bị snaplen cắt.
- Packets bị ghi đè khỏi ring trước khi bảo toàn.

Vì vậy phải ghi **capture point, filter, snaplen, time window, file inventory và drop statistics**.

## 3. Thu đúng luồng trước khi tính dung lượng

### 3.1. Mẫu yêu cầu có thể kiểm chứng

> “Từ client `10.20.8.17` trên VPN A tới `203.0.113.20:443/TCP`, giai đoạn 10:00–11:00 có vài lần tải HTTPS treo. Cần lưu 20 phút trước và 5 phút sau lỗi; thu SYN/SYN-ACK/RST, retransmission và ICMP liên quan trên interface chính xác, sau đó ghép log theo request ID.”

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Nguồn | `10.20.8.17`, VPN A | IP nguồn trước/sau NAT là gì? |
| Đích | `203.0.113.20:443` | IP đã chọn từ DNS thực hay IP khác theo LB? |
| Protocol | TCP/443 | Có HTTP/3 chạy trên UDP/443 không? |
| Đường đi | Client → VPN → LB → backend | Capture nằm trên chặng nào? |
| Thời điểm | ISO 8601 có timezone | Clock các máy có đồng bộ không? |
| Triệu chứng | Reset, timeout, mất ACK | Cần thấy những flags và thông điệp nào? |
| Lưu giữ | 20 phút trước + 5 phút sau | Với traffic burst, ring có đủ không? |
| Mức nhạy cảm | IP, TLS, DNS, plaintext | Có cần payload đầy đủ không? |

### 3.2. Hai TCP connection khác nhau

~~~text
Client -- TCP/TLS A --> Edge/Ingress -- TCP/TLS B --> Backend
          Capture C1                 Capture C2

TLS A:
   source client IP, destination edge IP
TLS B:
   source ingress/proxy IP, destination backend IP
~~~

Nếu client thấy HTTP 502 do ingress không kết nối được backend, PCAP ở C1 **không bao giờ phải có** SYN của chặng B. Phải kiểm tra log upstream và capture ở ingress hoặc backend.

Với VPN tunnel, capture tại giao diện ảo có thể thấy **inner IP**, trong khi NIC vật lý thấy **outer tunnel packets**. Filter cho IP inner ở NIC vật lý có thể không khớp nếu tunnel mã hóa.

### 3.3. Hướng phản hồi và ICMP

~~~text
Request:  10.20.8.17:52144 -> 203.0.113.20:443 TCP
Response: 203.0.113.20:443 -> 10.20.8.17:52144 TCP
~~~

Filter chỉ có `src host 10.20.8.17` có thể bỏ response. Nếu nghi PMTU, ICMP Frag Needed hoặc ICMPv6 Packet Too Big có thể đến từ một **router trung gian**, không phải đích `203.0.113.20`. Đừng lọc chặt đến mức loại thông điệp lỗi cần tìm.

## 4. Capture filter và display filter

**Capture filter** được áp khi ghi, dùng cú pháp BPF/libpcap:

~~~text
host 203.0.113.20 and tcp port 443
~~~

**Display filter** khi đọc trong Wireshark/tshark dùng cú pháp riêng:

~~~text
ip.addr == 203.0.113.20 && tcp.port == 443
tcp.analysis.retransmission
tcp.flags.reset == 1
~~~

Không đưa `tcp.analysis.retransmission` vào tham số capture BPF của `tcpdump` hoặc `dumpcap -f`. Trong khi capture, hãy giữ **đủ các packets có thể liên quan**; sau khi đã có file, display filter có thể hẹp tùy ý mà không xóa bản gốc.

Một số ví dụ BPF:

| Nhu cầu | Capture filter gợi ý | Giới hạn |
| --- | --- | --- |
| TCP tới/đi một server | `host 203.0.113.20 and tcp port 443` | Có thể bỏ ICMP từ router, proxy backend và IPv6 khác. |
| DNS UDP/TCP tới resolver | `host 192.0.2.53 and port 53` | Nếu client dùng DoH/DoT, đây không phải traffic DNS thực. |
| TCP/443 + ICMP liên quan | `(host 203.0.113.20 and tcp port 443) or icmp or icmp6` | ICMP toàn interface có thể khá rộng. |
| Một subnet cụ thể | `net 10.20.0.0/16` | Có thể chứa traffic không liên quan và nhạy cảm. |
| UDP/443 QUIC | `host 203.0.113.20 and udp port 443` | Không có TCP SYN/MSS; muốn chẩn đoán PMTU cần ICMP tương ứng. |

Với IP fragmentation, các mảnh IP sau mảnh đầu có thể không mang TCP/UDP header. Filter quá dựa vào port có thể bỏ các mảnh liên quan. Khi cần phân tích fragmentation, cân nhắc filter theo host/protocol/range hoặc điểm đo khác theo quyền cho phép.

## 5. Snaplen và capture buffer

### 5.1. Snaplen không phải MTU

`tcpdump -s N` lưu tối đa N byte của mỗi packet vào file, không thay đổi kích thước packet đang truyền:

| Snaplen | Dùng khi nào | Nguy cơ |
| --- | --- | --- |
| 96–128 byte | Một số phép xem TCP SYN/RST/flags đơn giản | Thiếu header khi có VLAN/IPv6 extension/tunnel. |
| 256 byte | Header, TCP options, ICMP trích gói gốc trong nhiều tình huống | Vẫn có thể cắt DNS payload và header lồng sâu. |
| 512 byte | Muốn thêm thông tin protocol/encapsulation | Dung lượng và thông tin nhạy cảm tăng. |
| 0 | Yêu cầu giữ packet đầy đủ theo công cụ | Có thể chứa token/cookie/plaintext; tăng disk/IO. |

Trong PCAP, phân biệt **captured length** với **original packet length**. Nếu original length là 1500 còn captured length chỉ 128, không được suy rằng gói mạng chỉ dài 128 byte.

**Chọn snaplen dựa vào câu hỏi**. Nếu chỉ xem TCP retransmission/RST, có thể không cần toàn bộ payload. Nếu phải đọc DNS question, ICMP quoted header sau tunnel hoặc TLS handshake, 128 byte có thể không đủ.

### 5.2. Buffer và lưu lượng cao

`tcpdump -B 8192` thường yêu cầu buffer thu gói khoảng **8192 KiB**; hệ điều hành có thể đặt giới hạn và không áp đúng nguyên giá trị. Buffer lớn giúp hấp thụ burst ngắn, nhưng không giải quyết disk quá chậm trong hàng giờ.

Những điều có thể làm PCAP thiếu packet:

- NIC/hypervisor drop trước capture hook.
- Kernel capture buffer tràn.
- CPU/IO không xử lý kịp.
- Capture filter loại packet.
- Sai interface/namespace.
- Ring đã ghi đè file chứa packet.
- Tệp cuối chưa flush khi chương trình bị dừng cưỡng bức.

`tcpdump -U` yêu cầu packet-buffered output khi ghi, giúp dữ liệu sớm được flush hơn nhưng có thể tăng IO. Không bật trên mọi capture tốc độ cao chỉ vì muốn “an toàn”.

## 6. tcpdump: vòng xoay theo dung lượng với -C và -W

### 6.1. Ý nghĩa các tham số

- `-i ens160`: capture đúng interface, không dùng tùy tiện `any`.
- `-nn`: tắt resolve DNS và dịch tên port trong phần diễn giải.
- `-s 256`: snaplen 256 byte.
- `-B 8192`: yêu cầu capture buffer khoảng 8192 KiB.
- `-C 50`: chuyển sang file mới quanh ngưỡng **50 triệu byte** (đơn vị của `-C` thường tính theo triệu byte thập phân).
- `-W 8` kết hợp `-C`: chạy theo vòng xoay với giới hạn khoảng 8 file, các file cũ có thể bị ghi đè.
- `-w`: ghi output file thay vì in mọi packet.

Ví dụ Linux:

~~~bash
# Thư mục phải được chuẩn bị và phân quyền trước.
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -C 50 -W 8 \
  -w /var/tmp/netcap/https-flow.pcap \
  'host 203.0.113.20 and tcp port 443'
~~~

Khoảng lưu trữ tối đa gần **8 × 50 MB = 400 MB**, nhưng phải dành dư cho file hiện hành, filesystem overhead và cách tool kiểm tra ngưỡng. Đây **không phải quota filesystem được bảo đảm**.

Tên file do tcpdump tạo có thể thêm số/hậu tố theo chế độ và phiên bản. Sau capture, **liệt kê tên thật** và xem timestamp packet; đừng mặc định file số 0 luôn là file cũ nhất.

### 6.2. Vì sao phải có -W?

Chỉ có `-C 50` có thể tạo file mới liên tiếp **không giới hạn số lượng**, làm đầy đĩa. Trong capture kéo dài, `-C` và `-W` kết hợp giúp hạn chế dung lượng tương đối, nhưng sẽ **ghi đè chứng cứ cũ**. Phải thiết kế thời gian phát hiện/giữ chứng cứ sao cho còn kịp.

Ví dụ: ring chứa gần 400 MB, traffic sau lọc là 10 MB/phút thì giữ khoảng 40 phút; khi traffic burst lên 40 MB/phút, chỉ còn khoảng 10 phút.

### 6.3. Chọn basename, owner và nơi lưu

Đừng dùng cùng tên `capture.pcap` cho nhiều incident hoặc tiến trình trong cùng thư mục. Chọn thư mục riêng có quyền hạn chế; trước khi chạy kiểm tra disk free và file có sẵn để tránh đè chứng cứ khác.

Ghi rõ người dùng chạy capture, interface, tên host, số phiên và tham số rotation. Không lưu trực tiếp vào webroot hoặc volume ứng dụng đang gần đầy. Nếu muốn giới hạn disk bằng quota hoặc filesystem riêng, phải được đội vận hành phê duyệt.

## 7. tcpdump: xoay theo thời gian với -G

`-G 300` xoay output sau khoảng **300 giây** theo cơ chế của tcpdump. Có thể kết hợp định dạng tên file qua `strftime`:

~~~bash
# Ví dụ cho một ca capture có thời hạn, không tự giới hạn số file.
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -G 300 \
  -w '/var/tmp/netcap/https-%Y%m%d-%H%M%S.pcap' \
  'host 203.0.113.20 and tcp port 443'
~~~

Ưu điểm: những file được tạo gần mốc 10:15, 10:20, 10:25 dễ liên hệ với incident time. Nhược điểm quan trọng:

- **`-G` đơn lẻ không hạn chế tổng số file**; nếu chạy không giới hạn, đĩa vẫn có thể đầy.
- File 5 phút có kích thước thay đổi theo traffic, có thể cực lớn khi burst.
- Đặt tên theo đồng hồ local có thể gây trùng/nhầm khi clock nhảy lùi hoặc đổi timezone.
- Các phiên bản tcpdump có thể diễn giải `-W` kết hợp `-G` là **giới hạn số file rồi dừng**, không tương đương vòng xoay `-C/-W`. Không hứa rằng `-G 300 -W 8` chắc chắn là ring 8 file.

Khi cần vừa **xoay theo thời gian** vừa **giới hạn số file**, dùng một công cụ có ring semantics rõ ràng như `dumpcap`; hoặc thiết lập thời gian chạy và retention đã được phê duyệt riêng. Trong mọi trường hợp, timestamp packet bên trong quan trọng hơn filename.

## 8. dumpcap: ghi pcapng và ring buffer

### 8.1. Chuẩn bị công cụ

`dumpcap` là công cụ capture của Wireshark, có thể ghi pcapng và xoay tệp mà không cần mở GUI để render traffic liên tục.

Kiểm tra tại máy thực:

~~~bash
dumpcap -v
dumpcap -D
dumpcap -h
~~~

`-D` liệt kê interface và tên/ID công cụ nhìn thấy. Đừng đoán index interface giữa hai máy; VPN, virtual adapter và network namespaces khác nhau có thể khiến thứ tự khác.

### 8.2. Ring có ngưỡng theo size, time và file count

~~~bash
dumpcap -i ens160 \
  -f 'host 203.0.113.20 and tcp port 443' \
  -F pcapng \
  -b filesize:51200 \
  -b duration:300 \
  -b files:8 \
  -w /var/tmp/netcap/incident.pcapng
~~~

Giải thích:

| Tùy chọn | Vai trò | Hạn chế |
| --- | --- | --- |
| `-f` | Capture filter kiểu BPF | Không dùng cú pháp `tshark -Y`. |
| `-F pcapng` | Yêu cầu format pcapng | Kiểm tra hỗ trợ của phiên bản thực. |
| `-b filesize:51200` | Xoay quanh 51.200 kB, xấp xỉ 50 MB | Không đảm bảo thời lượng mỗi file. |
| `-b duration:300` | Xoay sau khoảng 5 phút | File có thể đạt filesize trước 5 phút. |
| `-b files:8` | Giới hạn số file trong ring | File cũ bị ghi đè theo vòng xoay. |
| `-w ...` | Prefix/filename của output | Dumpcap có thể thêm suffix/index/timestamp. |

Khi có nhiều điều kiện `-b`, một điều kiện đạt có thể kích hoạt xoay; không nên hiểu rằng mỗi file luôn chứa vừa **đúng 5 phút** vừa **đúng 50 MB**. Giới hạn gần 8 × 50 MB giúp dự toán disk; **không bảo đảm** giữ 8 × 5 = 40 phút trong lúc burst.

### 8.3. Auto-stop khác rotation

Nếu chỉ muốn capture trong một cửa sổ tối đa 1 giờ (khi được phép):

~~~bash
dumpcap -i ens160 \
  -f 'host 203.0.113.20 and tcp port 443' \
  -F pcapng \
  -b filesize:51200 -b files:8 \
  -a duration:3600 \
  -w /var/tmp/netcap/one-hour.pcapng
~~~

- `-b` là **điều kiện xoay**.
- `-a` là **điều kiện dừng capture**.

Dừng sau một giờ không có nghĩa tất cả một giờ traffic vẫn còn; ring có thể chỉ giữ phần cuối. Với các bản dumpcap khác nhau, kiểm tra `dumpcap -h` trước khi áp dụng.

### 8.4. Capture nhiều interface

pcapng có thể lưu packet của nhiều interface trong một file với interface metadata **nếu công cụ/cấu hình hỗ trợ**. Tuy vậy:

- Packet có thể xuất hiện ở tunnel interface dưới dạng inner IP và ở NIC dưới dạng outer encapsulation.
- BPF filter theo inner IP có thể không khớp trên outer interface.
- Hai bản sao ở hai điểm quan sát **không phải bằng chứng mạng retransmit**.
- Cần phân biệt interface ID, link type, timestamp và capture-drop của từng adapter.

Nếu chưa rõ tool xử lý nhiều interfaces thế nào, dùng hai capture riêng, tên file rõ và đồng bộ clock rồi đối chiếu; không gộp dữ liệu mơ hồ.

## 9. Quy trình Linux trước, trong và sau khi bắt gói

### Bước 1 — Xác minh thời gian, interface và disk

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 203.0.113.20
ip -6 route show
df -h /var/tmp
tcpdump -D
~~~

Nếu ứng dụng trong container/pod, phải xác minh đúng namespace và source IP; capture trên host có thể thấy nhiều điểm/hình thức khác nhau. Nếu có proxy, `remote IP` thực của ứng dụng có thể là proxy thay vì origin.

Khi được cấp quyền tạo một thư mục riêng:

~~~bash
# Lệnh này thay đổi filesystem: chỉ thực thi khi được phê duyệt.
sudo install -d -m 0700 -o root -g root /var/tmp/netcap
~~~

Nếu thư mục đã có file, cần kiểm tra ownership/retention trước khi chọn basename để không ghi đè dữ liệu khác.

### Bước 2 — Capture có giới hạn

Để xem HTTPS/TCP và ICMP liên quan trên một interface:

~~~bash
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -C 50 -W 8 \
  -w /var/tmp/netcap/https-incident.pcap \
  '((host 203.0.113.20 and tcp port 443) or icmp or icmp6)'
~~~

Filter ICMP khá rộng; nếu interface nhiều traffic, phải đánh giá lưu lượng/tính nhạy cảm và điều chỉnh theo mục tiêu. Không dùng `tcp port 443` để bắt QUIC/UDP 443. Một đích DNS hoặc LB có thể có nhiều A/AAAA/IP; filter vào một IP duy nhất chỉ đo flow tới IP ấy.

### Bước 3 — Thu lỗi ứng dụng cùng thời điểm

Ghi thời gian người dùng báo lỗi, IP đích thực, request ID, stack exception, HTTP/gRPC status và các network changes gần thời điểm đó. Nếu có tín hiệu lỗi đáng tin cậy, bảo toàn các file **bao gồm trước và sau sự kiện**.

### Bước 4 — Dừng và xem packet-drop statistics

Dừng bằng **Ctrl+C** hoặc cơ chế graceful stop được phê duyệt. Tcpdump có thể in:

~~~text
NNN packets captured
MMM packets received by filter
KKK packets dropped by kernel
~~~

Ý nghĩa/khả năng thu các bộ đếm thay đổi theo OS và capture backend. `packets dropped by kernel` phản ánh tổn thất **trong đường capture ở máy đó**, không phải tỷ lệ packet loss của Internet/VPN. `0 dropped` không chứng minh capture toàn bộ packets: filter, NIC và interface sai vẫn có thể làm thiếu.

Tránh dùng `kill -9` hoặc tắt máy cưỡng bức khi còn ghi file; file cuối có thể chưa flush và capture stats bị mất.

### Bước 5 — Đọc lại file

~~~bash
ls -lh /var/tmp/netcap
tcpdump -nn -tttt -r /var/tmp/netcap/https-incident.pcap -c 10
~~~

Tên file trong ring thực tế có thể gồm suffix số. Hãy chọn **tên file tồn tại**, kiểm tra mỗi file quan trọng có packet, start/end timestamp và nội dung đúng mục tiêu. File header-only có thể chỉ là khoảng chưa có traffic hoặc do filter sai, không tự quy công cụ hỏng.

## 10. Windows: dumpcap với PowerShell

Dùng Wireshark/dumpcap đã được tổ chức cài đặt và cấp quyền:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
& "C:\Program Files\Wireshark\dumpcap.exe" -D
~~~

ID interface trong `dumpcap -D` không nhất thiết trùng Windows `InterfaceIndex`. Chọn theo tên adapter và IP đúng.

Ví dụ PowerShell nhập một dòng, với interface số 3 **chỉ là giả định**:

~~~powershell
& "C:\Program Files\Wireshark\dumpcap.exe" -i 3 -f "host 203.0.113.20 and tcp port 443" -F pcapng -b filesize:51200 -b files:8 -w "C:\Captures\https-incident.pcapng"
~~~

Thư mục `C:\Captures` phải tồn tại, được phân quyền, có disk đủ theo policy; file ring có thể ghi đè những file cùng prefix. Nếu muốn chia theo 5 phút, thêm `-b duration:300` khi phiên bản hỗ trợ.

Với Windows packet monitor hoặc ETW, khả năng ghi/convert pcapng và cú pháp thay đổi theo OS/phiên bản; dùng quy trình được phê duyệt, không giả định mọi máy có cùng lệnh. Packet capture trên VPN adapter và physical NIC có thể khác nhau về inner/outer traffic.

Khi dừng, phải bảo toàn file đã đóng và đọc lại bằng Wireshark/tshark/capinfos. Một screenshot Wireshark không thay thế metadata capture và file gốc nếu cần điều tra nghiêm túc.

## 11. Tính ngân sách dung lượng và thời gian giữ

### 11.1. Công thức gần đúng

~~~text
Dung lượng ring ≈ số file × ngưỡng MB mỗi file

Lưu lượng ghi MB/phút ≈ tốc độ byte sau filter/snaplen

Thời gian giữ ≈ dung lượng ring / lưu lượng ghi MB/phút
~~~

Ví dụ 8 file × 50 MB ≈ **400 MB**. Nếu capture tạo 12 MB/phút, khoảng giữ lý thuyết là **33,3 phút**. Nếu sự cố làm retry tăng và traffic lên 40 MB/phút, chỉ còn khoảng **10 phút**.

Tính theo byte thực ghi ra file, **không lấy thẳng tốc độ NIC**: snaplen, capture filter, packet overhead và traffic trong đoạn đo đều ảnh hưởng. Cần thêm dự phòng filesystem/IO; tệp có thể vượt ngưỡng một ít do kiểm tra theo packet.

### 11.2. Tính từ yêu cầu bảo toàn

Giả sử cần giữ:

- 20 phút trước lỗi.
- 5 phút trong/sau lỗi.
- 5 phút để hệ thống/đội trực nhận biết rồi dừng capture.

Tổng cửa sổ thiết kế ít nhất **30 phút**. Nếu ở mức burst dự kiến 18 MB/phút, ước lượng phần lưu cần **540 MB**, cộng dự phòng. Với quota chỉ 400 MB, không nên giả vờ đủ 30 phút: phải **giảm phạm vi filter/snaplen đúng cách**, rút ngắn thời gian phản ứng hoặc xin dung lượng được duyệt.

Đừng chọn số file và thời lượng dựa trên lưu lượng trung bình lúc bình thường khi chính sự cố có thể làm tăng retry/retransmissions và tăng tốc độ ghi.

### 11.3. Theo dõi giới hạn vận hành

| Giới hạn | Rủi ro nếu bỏ qua | Dấu hiệu/kiểm tra |
| --- | --- | --- |
| Disk free | Hết đĩa ảnh hưởng service/log | `df -h`, filesystem quota, file sizes. |
| IO throughput | Kernel capture drops | Capture stats, disk latency, CPU. |
| Capture buffer | Mất packet khi burst | Stats drop, behavior của `-B`. |
| Snaplen | Thiếu header/payload | Captured vs original length. |
| Retention | Ring ghi đè đúng thời điểm lỗi | Timestamp file cũ nhất. |
| BPF filter | Bỏ flow sau NAT, ICMP, IPv6 | So route/interface/5-tuple và logs. |
| Dữ liệu riêng tư | PCAP chứa thông tin nhạy cảm | Phân quyền, thời hạn, snaplen, review. |

## 12. Timestamp và correlation: dùng packet time, không chỉ filename

Các file như `https-20261208-101500.pcap` chỉ gợi ý **mốc đặt tên**; không chứng minh packet đầu tiên có timestamp 10:15:00 hoặc capture liên tục không gap. Khi clock NTP thay đổi, filename và thứ tự tạo cũng có thể gây nhầm.

Ghi:

~~~bash
date --iso-8601=seconds
~~~

Trước/sau capture. Với hai host, đo/suy mốc clock offset theo nguồn tin cậy. **Timestamp có múi giờ** nên dùng trong ticket; PCAP tools có thể hiển thị local hoặc UTC. Nếu hai host lệch 300 ms, một so sánh giữa hai PCAP theo timestamp tuyệt đối có thể đảo thứ tự thực.

Ghép bằng:

1. Timestamp + timezone và clock offset.
2. IP nguồn/đích, source/dest port, protocol tại từng chặng.
3. TCP sequence/ACK/SYN/RST, DNS query ID hoặc QUIC Connection ID nếu phù hợp.
4. NAT translation mapping và proxy upstream host.
5. Request ID/trace ID, HTTP/gRPC error log ứng dụng.

Với TLS 1.3 hoặc HTTP/3 mã hóa, PCAP không tự hiển thị HTTP path/response code. Dùng access log/tracing; không giải mã traffic ngoài phạm vi được phép.

## 13. Đọc lại, lọc và bảo quản chứng cứ

### 13.1. Kiểm tra định dạng và thời gian thực

Nếu có Wireshark CLI:

~~~bash
capinfos /var/tmp/netcap/some-file.pcapng
~~~

Sử dụng **tên file thật**. Công cụ có thể báo định dạng, packet count, kích thước, first/last packet timestamps, capture duration và interface info nếu file có dữ liệu. Với pcap:

~~~bash
tcpdump -nn -tttt -r /var/tmp/netcap/some-file.pcap -c 20
~~~

Đối chiếu file quan trọng **trước, trong, sau lỗi** và tìm khoảng gap/overlap lúc rotate. File có số thứ tự nhỏ **không nhất thiết** là file cũ nhất sau vòng ghi đè.

### 13.2. Display filters sau khi đọc

~~~bash
tshark -r /var/tmp/netcap/some-file.pcapng \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst -e tcp.srcport -e tcp.dstport -e tcp.len
~~~

`tcp.analysis.retransmission` dựa trên **packets có trong file** và thuật toán phân tích của dissector; nếu capture thiếu packet, nhãn retransmission có thể sai. Trường `ip.src`/`ip.dst` là IPv4; với IPv6 cần dùng `ipv6.src`/`ipv6.dst`.

Khi cần ghép các file theo thời gian, có thể dùng `mergecap` với phiên bản hỗ trợ; **giữ bản gốc** và xem metadata interface/timestamp của file kết quả. Không mặc định merge theo thứ tự suffix filename.

### 13.3. Nguyên tắc bảo toàn

Khi lỗi xảy ra:

1. Ghi giờ, error, request ID và flow.
2. Xác định file ring nào chứa **ít phút trước sự cố**, file lúc lỗi và thời gian sau lỗi.
3. Dừng capture **gracefully** khi đủ dữ liệu hoặc dùng snapshot cơ chế được phê duyệt; tránh copy file còn đang ghi mà không bảo đảm tính toàn vẹn.
4. Liệt kê toàn bộ file, size, first/last packet timestamps, interface và filter.
5. Tạo checksum **sau khi đã đóng file** và lưu bản gốc trong kho hạn chế truy cập.
6. Phân tích trên bản sao; ghi checksum cả file đã xử lý/anonymize nếu có.
7. Chỉ giữ chứng cứ trong thời gian retention được tổ chức cho phép; bảo đảm xóa/bảo quản đúng policy.

Ví dụ kiểm chứng hash:

~~~bash
sha256sum /var/tmp/netcap/some-file.pcap
~~~

Checksum giúp phát hiện thay đổi ngoài ý muốn, **không chứng minh packet đã được thu đầy đủ**. Cần lưu người tạo, máy, thời gian, điểm thu, bản gốc, chain of custody và giới hạn capture.

### 13.4. Dữ liệu nhạy cảm

Không mặc định TLS mã hóa làm PCAP vô hại. File có thể chứa source IP nội bộ, tên DNS, SNI khi không được ECH bảo vệ, thời gian hoạt động, các gói plaintext, token/cookie nếu capture traffic không mã hóa, và metadata interface/host của pcapng.

Ưu tiên quyền tối thiểu, snaplen phù hợp, mã hóa lưu trữ nếu chính sách yêu cầu, hạn chế người xem, chia sẻ bản đã ẩn danh. Không gửi file PCAP raw lên hệ thống công khai hoặc đính kèm ticket không được phân quyền.

## 14. Phân biệt mất gói trong capture với mất gói mạng

### 14.1. Những lý do “không thấy gói”

- Gói không qua interface/namespace đang nghe.
- BPF capture filter loại packet.
- NIC/hypervisor/vSwitch mất packet trước capture hook.
- Kernel capture buffer tràn.
- Tool/disk không đọc/ghi kịp.
- Ring đã ghi đè lịch sử.
- Snaplen cắt header cần giải mã.
- File bị hỏng do dừng cưỡng bức.
- Route/NAT/ECMP đưa flow qua nhánh khác.

Vì thế **không thấy SYN-ACK** ở client PCAP không đồng nghĩa server chưa gửi SYN-ACK. Cần có capture/log từ gateway và server, đúng thời gian và flow.

### 14.2. Đọc dropped statistics đúng nghĩa

Nếu tcpdump in:

~~~text
5000 packets captured
5200 packets received by filter
100 packets dropped by kernel
~~~

Không lấy các số ví dụ ấy để tuyên bố Internet mất 100/5200 packets. Ngữ nghĩa các bộ đếm có thể khác theo OS/libpcap và tầng capture. Một số packet có thể bị drop ở NIC mà kernel counter không thấy; có thể không có packet do BPF loại từ đầu.

**Không suy “0 dropped by kernel = không có packet loss”.** Mặt khác, nếu drop tăng cao trong lúc lỗi xuất hiện, kết luận dựa trên “không thấy packet” trong file phải ghi rõ độ bất định.

### 14.3. Offload và packet kích thước lạ

TSO/GSO/GRO/LRO và checksum offload có thể khiến host capture trình bày packet lớn hoặc checksum trông không hợp lệ. Một record có IPv4 length lớn hơn MTU của NIC **không tự chứng minh** jumbo frame vượt MTU thực đi trên dây. Cần xem điểm capture, offload và packet phía peer/sau segmentation.

Không tắt offload production để “cho Wireshark hiện đúng” nếu chưa có owner, baseline, change approval và rollback.

## 15. Tình huống A: reset TCP sau 60 giây idle

**Triệu chứng:** App HTTPS đôi khi gặp `ECONNRESET` khi reuse connection sau khoảng 60 giây không có traffic, retry kết nối mới thành công.

**Thiết kế capture:** lọc đúng client/edge/backend flow, giữ SYN/FIN/RST/ACK; dùng ring size với retention tối thiểu trước lỗi và 2 phút sau lỗi. Snaplen 256 có thể đủ cho TCP/IP header nếu không có encapsulation sâu; so capture client với firewall/proxy/backend.

~~~text
10:18:39.800 Client gửi TCP data trên connection đã idle
10:18:39.805 Client nhận TCP RST
10:18:40.100 Client mở TCP SYN mới
10:18:40.160 Kết nối mới hoạt động
~~~

**Kết luận đúng:** reset liên quan kết nối sau idle; chưa xác định ai phát RST. RST có source IP server vẫn có thể do middlebox hoặc NAT. Cần đối chiếu state timeout, keep-alive close logs và capture trước/sau điểm nghi vấn. Không tăng retry/idle timeout toàn hệ thống vì một PCAP.

## 16. Tình huống B: HTTPS qua VPN treo khi tải lớn

**Triệu chứng:** health check nhỏ thành công, tải báo cáo lớn đôi khi đứng sau VPN failover. Nghi PMTU black hole.

**Capture cần có:** TCP/443, ICMPv4 Fragmentation Needed hoặc ICMPv6 Packet Too Big; nếu có quyền, inner và outer tunnel; data sizes/retransmissions ở chiều server → client; route/tunnel state logs.

Nếu client chỉ thấy retransmissions mà không thấy ICMP, **chưa chứng minh firewall chặn PTB**: capture filter có thể không lưu ICMP từ router, hoặc ICMP đi qua interface khác. Cần xác minh ngưỡng kích thước, capture ở router/tunnel và source có xử lý feedback không.

**Điểm chú ý:** TCP MSS clamping có thể giúp TCP nhưng không áp dụng cho QUIC/UDP. Đừng dùng thành công của một TCP download để tuyên bố mọi UDP service đã được sửa.

## 17. Tình huống C: DNS timeout nửa đêm

**Triệu chứng:** một số client không phân giải FQDN nội bộ từ 00:30 tới 00:32, lỗi tự hết trước giờ trực.

**Kế hoạch:** capture từ trước khoảng thời gian lỗi, lưu UDP và TCP/53 đúng resolver IP, cả query/reply, đủ snaplen cho DNS ID, question, RCODE/EDNS; giới hạn ring và tạo cơ chế bảo toàn ngay khi cảnh báo.

| Quan sát | Diễn giải |
| --- | --- |
| Client phát query, resolver không thấy | Có điểm mất gói giữa client và resolver hoặc capture không đủ. |
| Resolver trả REFUSED | Có DNS response từ chối theo policy, không phải im lặng UDP thuần. |
| Resolver trả response, client không nhận | Nghi chiều về/NAT/firewall, cần capture ở nhiều điểm. |
| Client không có DNS/53 | Có thể dùng DoH/DoT, cache, proxy hoặc interface khác. |
| Chỉ DNS response lớn lỗi | Xem EDNS, truncation/TCP fallback, fragmentation/PMTU. |

Không chẩn đoán DNS của ứng dụng chỉ bằng capture UDP/53 nếu ứng dụng thực dùng DNS-over-HTTPS.

## 18. Tình huống D: HTTP 502 qua ingress

**Triệu chứng:** client nhận 502, ingress log báo upstream connection failure tới pod A.

~~~text
Client -- TLS A --> Ingress -- TLS/TCP B --> Backend A
     Capture C1          Capture C2       Capture C3
~~~

PCAP C1 của client không cần chứa SYN trên TLS/TCP B. Phải dùng capture C2/C3, log upstream IP:port, route, backend health/TLS để khoanh vùng.

Nếu ingress có SYN đi ra nhưng backend không nhận, cần kiểm tra route, SG/NACL/NSG, CNI, host firewall và NAT; **chưa được quy lỗi cho một rule chỉ từ capture một phía**. Nếu backend gửi RST, xem listener/app logs và khả năng middlebox tạo RST. Nếu TCP/TLS tới backend thành công rồi HTTP 503, đó là nhánh khác.

## 19. Tình huống E: vòng xoay ghi đè bằng chứng

Ring có 8 file × 50 MB. Ngày thường traffic 8 MB/phút nên giữ gần 50 phút. Trong incident retry storm, traffic tăng 40 MB/phút, chỉ còn khoảng 10 phút. Đội trực lấy file sau 20 phút nên **file cũ nhất còn lại bắt đầu sau thời điểm lỗi**.

Kết luận: công cụ có thể chạy đúng, nhưng thiết kế **retention và độ trễ phản ứng không đủ**. Không gọi file đã bị overwrite là “capture hỏng”. Cần đo traffic burst, chọn ring lớn hơn trong quota được duyệt hoặc giảm filter/snaplen có cơ sở, và bảo toàn snapshot sớm theo trigger/phương án vận hành được phê duyệt.

## 20. Bảng quyết định khi capture không có bằng chứng

| Quan sát | Nguyên nhân có thể | Bước tiếp |
| --- | --- | --- |
| Không có tệp output | Quyền ghi, sai đường dẫn, tool/interface lỗi | Kiểm tra stderr, folder/permission và interface. |
| File có 0 packet | Không traffic đúng filter, nhầm interface, không có flow | Xem route, NAT, proxy và filter; thử ít gói được phép. |
| File chỉ chứa traffic sau lỗi | Bắt đầu muộn hoặc ring ghi đè | Kiểm tra oldest timestamp và thiết kế retention. |
| File quá lớn làm đầy disk | Thiếu cap cho rotation, traffic burst, snaplen full | Xem `-C/-W`, `-b files`, dung lượng và IO. |
| Timestamps hai host lệch | NTP/clock/timezone khác | Ghi offset và normalize khi ghép trace. |
| pcapng không mở bằng tool cũ | Tool không hỗ trợ format/feature | Dùng tshark/Wireshark/capinfos phù hợp; không đổi đuôi. |
| Không thấy response trong PCAP | Filter, wrong hop, route khác hoặc network drop | Capture/log đa điểm, kiểm tra chiều về. |
| Host PCAP thấy packet lớn hơn MTU | TSO/GSO/GRO/encapsulation | Đối chiếu wire/peer capture. |
| Client nhận 502, không có upstream SYN ở C1 | C1 là chặng client → ingress | Capture/log tại ingress → backend. |
| HTTPS PCAP có gói nhưng không có HTTP status | TLS mã hóa payload | Dùng proxy/backend access logs, request ID. |

## 21. Mẫu biên bản capture và bàn giao

~~~yaml
incident_id: NET-PCAP-20261208-005
topic: "Lưu pcap hoặc pcapng và xoay file cho lỗi gián đoạn"
status: investigating
time_window:
  capture_start: "2026-12-08T10:00:00+07:00"
  incident_time: "2026-12-08T10:18:42+07:00"
  capture_stop: "2026-12-08T10:25:00+07:00"
  clocks_synchronized: "chưa xác minh offset giữa hosts"
symptom:
  type: "TCP reset sau idle, tự phục hồi khi reconnect"
  scope: "một nhóm client VPN A"
flow:
  source_host: "client-vpn-07"
  source_ip: "10.20.8.17"
  source_port: "lấy từ PCAP thực"
  destination_ip: "203.0.113.20"
  destination_port: 443
  transport: TCP
  ip_family: IPv4
capture:
  host: "client-vpn-07"
  interface: "ens160"
  network_namespace: "host"
  tool: "tcpdump"
  tool_version: "chưa ghi từ máy thực"
  output_format: pcap
  bpf: "host 203.0.113.20 and tcp port 443"
  snaplen_bytes: 256
  kernel_buffer_kib_requested: 8192
  rotation:
    mode: "size ring"
    file_limit: 8
    size_threshold_decimal_mb: 50
  dropped_packet_statistics: "chưa đọc sau khi dừng"
evidence:
  files: "danh sách tên file THỰC sau capture"
  oldest_packet_time: "chưa xác minh"
  newest_packet_time: "chưa xác minh"
  sha256: "chỉ tính sau khi file đóng"
  original_preserved: false
  secure_storage: "theo chính sách tổ chức"
  retention: "chưa xác nhận với owner"
logs:
  - "client request/error log"
  - "proxy upstream log"
  - "backend connection logs"
observed:
  - "chưa đưa kết luận khi chưa đọc lại file"
hypotheses:
  - "idle connection state hoặc upstream reset"
not_proven:
  - "chưa biết ai tạo TCP RST"
  - "chưa biết capture có bỏ mất packet không"
next_actions:
  - "dừng capture graceful và đọc packet/drop statistics"
  - "kiểm tra file inventory, timestamps, checksum"
  - "ghép TCP RST với logs tại proxy và backend"
changes_made: "Không thay routing, firewall hoặc timeout"
owner: "network/VPN phối hợp backend/SRE"
~~~

Mọi kết luận trong ticket cần phân biệt **quan sát**, **giả thuyết** và **chưa xác minh**. Không giả sử những giá trị minh họa ở template là số liệu thực.

## 22. Bài tập thực hành và đáp án định hướng

### Bài A — Chạy một file trong nhiều ngày

**Đề:** Một người muốn chạy `tcpdump -w all.pcap` cả tuần trên ổ root còn 2 GB vì lỗi xảy ra vài lần mỗi ngày. Có phù hợp không?

**Đáp án:** Không. Có nguy cơ làm đầy đĩa và thu dữ liệu nhạy cảm quá mức. Chọn BPF/snaplen phù hợp, vòng xoay `-C/-W` hoặc `dumpcap -b files`, kiểm tra tốc độ ghi và khả năng bảo toàn trước overwrite.

### Bài B — Tính thời gian giữ

**Đề:** Ring 8 file × 50 MB, lưu lượng ghi trung bình 20 MB/phút. Ước tính thời gian giữ?

**Đáp án:** Gần `400 / 20 = 20 phút`, chưa tính overhead. Nếu trong incident lưu lượng 40 MB/phút thì gần 10 phút. Phải kiểm tra first packet timestamp của file cũ nhất.

### Bài C — Nhầm -G với ring

**Đề:** Chạy `tcpdump -G 300 -w 'cap-%Y%m%d-%H%M%S.pcap'` rồi cho rằng luôn giữ đúng 8 file.

**Đáp án:** Sai. `-G` tự nó xoay theo thời gian và có thể sinh file không giới hạn. `-W` khi dùng cùng `-G` không mặc nhiên có semantics ghi đè như `-C/-W`; dùng dumpcap `-b files:8` nếu cần ring hữu hạn.

### Bài D — Capture filter sai cú pháp

**Đề:** Viết `tcpdump 'tcp.analysis.retransmission'` để chỉ lưu retransmission. Vì sao không được?

**Đáp án:** `tcp.analysis.retransmission` là Wireshark/tshark display filter, không phải capture BPF. Bắt traffic TCP theo host/port, rồi phân tích với `tshark -Y`. Chú ý heuristic retransmission phụ thuộc độ đầy đủ của PCAP.

### Bài E — Filter loại ICMP

**Đề:** Bắt `host 203.0.113.20 and tcp port 443`, không thấy ICMP Frag Needed từ router khác IP, rồi kết luận router không gửi ICMP.

**Đáp án:** Không đủ. Filter có thể loại ICMP từ router. Bắt ICMP/ICMPv6 có kiểm soát hoặc thu trên tunnel/router; ghép thông điệp với original flow.

### Bài F — Zero capture drops

**Đề:** Tcpdump in `0 packets dropped by kernel`. Có chứng minh mạng không có packet loss?

**Đáp án:** Không. Đây chỉ là thống kê một tầng thu thập. Gói vẫn có thể mất ở router, NIC trước hook, bị BPF loại, sai interface hoặc ring ghi đè. Cần capture/log đa điểm.

### Bài G — Sao chép tệp đang mở

**Đề:** Khi thấy incident, đội trực copy tệp capture đang ghi và xóa thư mục ring ngay. Rủi ro?

**Đáp án:** Bản copy có thể thiếu buffered bytes hoặc block chưa đóng; xóa làm mất chứng cứ khác. Dừng graceful hoặc snapshot theo quy trình được duyệt, kiểm tra đọc lại, lưu checksum và bản gốc, tránh ghi đè.

### Bài H — PCAP hai interface có packet giống nhau

**Đề:** Một pcapng chứa packet trên interface VPN và NIC vật lý có nội dung/timestamp tương tự. Có chắc mạng gửi duplicate?

**Đáp án:** Không. Có thể thấy cùng một dữ liệu ở inner và outer tunnel. Đọc interface metadata, encapsulation, flags và source/destination trước khi gọi là duplication.

### Bài I — Snaplen cắt mất DNS

**Đề:** Dùng `-s 64`, file ghi original length 300 nhưng captured length 64. Có thể tăng snaplen sau capture để khôi phục DNS response không?

**Đáp án:** Không. Bytes đã bị cắt không nằm trong file. Chọn snaplen đủ trước khi capture với chính sách quyền riêng tư/disk phù hợp.

### Bài J — Client không thấy SYN upstream

**Đề:** Client nhận 502 từ gateway; client-side PCAP không có SYN tới backend nội bộ. Có chứng minh gateway không gửi request?

**Đáp án:** Không. Gateway tạo kết nối upstream riêng. Cần capture tại gateway/backend, log upstream route/TCP/TLS và mapping request ID.

### Bài K — File cũ nhất muộn hơn lỗi

**Đề:** Lỗi lúc 10:18, file cũ nhất trong ring còn packet từ 10:29. Có kết luận không có RST lúc 10:18 không?

**Đáp án:** Không. Cửa sổ 10:18 đã mất do overwrite/retention. Dùng logs còn lại, thiết kế tăng thời gian giữ hoặc giảm độ trễ bảo toàn.

### Bài L — RST có source IP server

**Đề:** Client thấy TCP RST có IP nguồn server. Có đủ khẳng định process server phát RST?

**Đáp án:** Chưa. Middlebox có thể gửi RST và NAT có thể đổi địa chỉ. So captures hai phía, TCP seq/ack, logs server/firewall và state tracking.

## Checklist thực hiện capture gián đoạn

1. Có xác định **flow, đúng interface/namespace, IP family, port, chiều dữ liệu và mốc lỗi** chưa?
2. Có biết **đo ở client, proxy, router/VPN hay backend**, trước hay sau NAT/tunnel không?
3. Đã phân biệt **pcap** với **pcapng** và kiểm tra format công cụ thực hỗ trợ chưa?
4. BPF capture filter có giữ **hai chiều, ICMP/ICMPv6 và IP/port liên quan** mà không thu quá rộng không?
5. Snaplen có đủ cho packet fields cần thiết, tránh thu payload nhạy cảm không cần thiết không?
6. Với tcpdump, có dùng `-C/-W` cho vòng xoay dung lượng và hiểu `-G` không tự giới hạn file không?
7. Với dumpcap, có hiểu `-b filesize/duration/files` khác `-a duration` không?
8. Có tính disk theo **burst traffic** và giữ được khoảng trước–trong–sau lỗi cộng thời gian phản ứng không?
9. Thư mục output có quyền hạn chế, đủ IO/disk và không trùng tên với chứng cứ khác không?
10. Có ghi capture buffer, drop statistics, giới hạn offload/OS và sự khác nhau giữa capture drop với network drop không?
11. Khi lỗi xuất hiện, có bảo toàn file trước overwrite và dừng/đóng file bằng cách an toàn không?
12. Có đọc lại từng file, xem packet count, timestamps thật, định dạng và checksum sau khi đóng không?
13. Có bảo quản **bản gốc**, ghi chain of custody, retention và phân tích trên bản sao không?
14. Có ghép PCAP với DNS/TCP/TLS/HTTP/gRPC logs, request ID, NAT và đồng bộ đồng hồ không?
15. Kết luận có nêu **đã chứng minh / giả thuyết / chưa biết** trước khi thay policy hoặc network config không?

## Ghi nhớ

**Xoay file là phương tiện giữ chứng cứ trong giới hạn tài nguyên, không phải bằng chứng tự động về nơi gói tin bị mất.** PCAP và PCAPNG đều lưu packet, trong khi PCAPNG hỗ trợ thêm metadata/multiple interfaces khi công cụ ghi. Dùng `tcpdump -C/-W` cho ring theo dung lượng, `-G` cho tệp theo thời gian trong cửa sổ hữu hạn, hoặc `dumpcap -b` cho pcapng ring. Phải xác minh **filter, interface, snaplen, thời gian giữ, packet-drop statistics và quyền riêng tư**. Khi lỗi xuất hiện, bảo toàn các file trước–trong–sau sự cố trước khi bị ghi đè, đọc lại file và tính checksum, rồi đối chiếu log ứng dụng để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán.
