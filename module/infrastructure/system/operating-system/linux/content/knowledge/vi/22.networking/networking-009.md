# Bắt gói bằng tcpdump và phân tích cơ bản với Wireshark

## 1. Bắt gói để trả lời một câu hỏi cụ thể

Log ứng dụng nói yêu cầu bị timeout; ss cho thấy listener vẫn tồn tại; route lookup trả về đường đi. Bắt gói bổ sung một góc nhìn khác: tại điểm quan sát đã chọn, trong khoảng thời gian đã chọn, các packet nào thực sự được capture?

Một quy trình có thể kiểm chứng:

~~~text
Định nghĩa hiện tượng và endpoint
  → chọn điểm bắt, interface và namespace
    → đặt filter và giới hạn thu thập
      → bắt trước khi tái hiện một lần
        → dừng, lưu thống kê và kiểm tra file
          → đọc timeline/stream
            → đối chiếu với log và nêu giới hạn kết luận
~~~

Tcpdump phù hợp thu thập trên terminal và đọc nhanh. Wireshark phù hợp xem cấu trúc protocol, lọc hiển thị, theo dõi stream và thống kê tương tác. Cả hai đều cần dữ liệu đúng điểm/thời gian; một giao diện đẹp không bù được capture sai interface.

Sau bài này, bạn có thể:

- Chọn đúng interface, family, namespace và điểm bắt.
- Phân biệt capture filter với display filter.
- Bắt một phiên thử hữu hạn bằng tcpdump, lưu file và đọc lại.
- Nhận diện TCP handshake, dữ liệu, ACK, đóng phiên và reset ở mức cơ bản.
- Đọc một truy vấn DNS hoặc thông điệp ICMP trong đúng ngữ cảnh.
- Mở capture trong Wireshark, lọc, chọn stream và đối chiếu packet details/bytes.
- Nhận biết giới hạn do snaplen, capture drop, offload, mã hóa và đường đi bất đối xứng.
- Viết kết luận dựa trên bằng chứng đã thấy, không suy một cảnh báo thành nguyên nhân cuối cùng.

Lab chỉ bắt loopback của VM Ubuntu riêng và một cổng thử do bạn sở hữu, dùng payload giả. Không bắt phiên đăng nhập thật, không bật monitor mode Wi-Fi, không cấu hình port mirroring và không sửa firewall hay offload.

## 2. Hiểu mình đang đo ở đâu

### 2.1. Capture là một lát cắt của đường truyền

Một request có thể đi qua:

~~~text
Client → local stack → NIC/VPN → router/firewall
  → load balancer/proxy → server stack → ứng dụng/backend
~~~

Capture tại client và tại server có thể thấy tuple hoặc lớp đóng gói khác nhau khi có NAT, proxy hoặc tunnel. Proxy có thể tạo một connection mới; không coi nó như một router chỉ giữ nguyên phiên TCP đầu cuối.

Nếu chỉ thấy SYN rời client mà không thấy trả lời, các khả năng gồm đích/đường đi/đường về không trả lời, policy drop hoặc capture bỏ lỡ phản hồi. Một điểm bắt không tự xác định packet mất ở thiết bị nào.

Nếu thấy packet đi vào server stack, cũng chưa chứng minh ứng dụng đã đọc hoặc xử lý thành công. TCP ACK thường phản ánh nhận ở tầng TCP, không phải xác nhận giao dịch nghiệp vụ.

### 2.2. Chọn interface dựa trên đường thực

Đọc trạng thái trước:

~~~bash
ip -br address
ip -4 route show
ip -6 route show
sudo tcpdump -D
~~~

Khi có đích cụ thể, route get có thể giúp biết interface/source dự kiến cho input lookup. Không dùng nó như phép thử giao tiếp.

Các ví dụ điểm bắt:

| Tình huống | Điểm cần xem xét |
|---|---|
| Hai tiến trình trao đổi qua 127.0.0.1 | lo trong cùng network namespace |
| Client tới LAN qua card Ethernet | Interface thực được route chọn |
| Ứng dụng trong container | Namespace/interface của ứng dụng và chặng host liên quan |
| VPN/tunnel | Interface trong tunnel hoặc ngoài tunnel tùy câu hỏi |
| Proxy tới backend | Connection client-proxy và proxy-backend là hai phạm vi riêng |

Tên enp1s0, ens3 hoặc eth0 trong ví dụ không thay thế việc đọc interface thật. Bắt trên card LAN không buộc nhìn thấy traffic loopback.

### 2.3. “any” không có nghĩa toàn bộ mạng

Trên Linux, pseudo-interface any có thể bắt traffic từ nhiều interface nhìn thấy trong namespace hiện tại. Nó không tự truy cập mọi container namespace, mọi switch port hoặc toàn bộ Internet.

Dữ liệu có thể dùng Linux cooked capture thay vì Ethernet header thông thường. Các trường MAC/direction/interface phụ thuộc link type và phiên bản. Một packet đi qua nhiều interface có thể xuất hiện nhiều lần, nên không đếm mọi dòng như các packet duy nhất trên dây.

Any có ích khi chưa biết đường, nhưng phải giữ filter và phạm vi nhỏ. Khi đã xác định chặng, chọn interface cụ thể để dễ giải thích hơn.

Promiscuous mode cũng không làm switch gửi mọi traffic unicast của LAN tới máy bạn. Bài không thay topology hay bật một chế độ rộng chỉ để có thêm packet.

### 2.4. Namespace là một phần của danh tính capture

Network namespace tách stack, device, route và socket theo cơ chế Linux. Một lệnh tcpdump chạy ở host không tự là capture của interface lo trong container.

Khi ghi kết quả, nêu:

~~~text
Host/VM:
Network namespace/ngữ cảnh:
Interface:
Family và tuple trước/sau NAT nếu có:
Thời gian bắt và timezone:
Vị trí tương đối với client/server/proxy:
~~~

Không enter namespace của workload khác hoặc thêm capability cho container chỉ để làm bài. Dùng quyền và nguồn telemetry được môi trường cho phép.

## 3. Quyền bắt gói và dữ liệu lưu lại

### 3.1. Bắt live và đọc file có yêu cầu khác nhau

Bắt live thường cần quyền phù hợp. Đọc một capture đã lưu không cần quyền capture, chỉ cần quyền đọc file. Có thể dùng tcpdump với sudo trong thời gian nhỏ được phép, rồi mở file offline bằng user thường.

Wireshark dùng cơ chế tách thành phần capture, thường có dumpcap với quyền được cấu hình theo gói/hệ thống. Không chạy toàn bộ GUI bằng `sudo wireshark` để giải quyết một lỗi quyền.

Tham khảo [Wireshark Capture Privileges](https://wiki.wireshark.org/CaptureSetup/CapturePrivileges). Cấp nhóm/capability là thay đổi quyền; lab không tự cấp quyền lâu dài hoặc sửa cấu hình gói. Nếu không có quyền capture, phân tích một file thử được cấp thay vì mở rộng quyền tùy tiện.

### 3.2. Pcap không chỉ là danh sách IP

Capture có thể chứa tên miền, metadata kết nối, payload plaintext, cookie/token hoặc dữ liệu cá nhân. Ngay cả khi nội dung được mã hóa, địa chỉ, thời điểm và kích thước vẫn có thể nhạy cảm.

Chỉ thu phần cần cho câu hỏi; chọn interface/filter/time/count và snaplen phù hợp. Lưu ở thư mục riêng, quyền hạn chế, với tên file không đè một capture cũ.

Không upload pcap lên dịch vụ phân tích công cộng hoặc gửi người khác chỉ để tiện đọc. Khi cần chia sẻ theo quy trình môi trường, xem cả payload, metadata và phạm vi trích xuất.

Filter hiển thị không xóa packet khỏi file gốc. Xóa một cột khỏi GUI cũng không xóa dữ liệu trong capture.

### 3.3. Không để việc đo gây thêm sự cố

In mọi payload ra terminal, bắt không giới hạn hoặc ghi vào filesystem gần đầy có thể ảnh hưởng máy. Trên server, cần storage budget, giới hạn và cách dừng rõ.

Lab nhỏ dùng cả số packet tối đa lẫn thời hạn. Chỉ `-c 80` không bảo đảm dừng sau một số giây nếu chưa có đủ packet khớp. Ngược lại, giới hạn thời gian chưa tự bảo đảm dung lượng nhỏ nếu traffic quá lớn.

Capture rotation/ring buffer cần thiết kế riêng về tổng file, kích thước và retention khi dùng dài hạn. Không chép một lệnh rotation phức tạp vào production mà chưa hiểu file nào sẽ bị ghi đè.

## 4. Tcpdump: các lựa chọn cần hiểu

### 4.1. Một lệnh quan sát nhỏ có cấu trúc

Ví dụ cho traffic thử loopback, không phải traffic ứng dụng thật:

~~~bash
sudo tcpdump -i lo -p -nn -c 20 'ip and tcp port 49155'
~~~

| Thành phần | Mục đích |
|---|---|
| -i lo | Chọn interface rõ ràng |
| -p | Không yêu cầu promiscuous mode |
| -nn | Giữ địa chỉ và port dạng số, tránh name/service resolution |
| -c 20 | Dừng khi xử lý đủ số packet khớp, trừ khi được dừng sớm |
| Biểu thức cuối | Capture filter theo libpcap |
| Dấu nháy | Giữ biểu thức cho công cụ, tránh shell xử lý các toán tử |

Tùy chọn và output cần đối chiếu phiên bản cài trên máy; xem [tcpdump(8)](https://man7.org/linux/man-pages/man8/tcpdump.8.html). Lệnh trên nếu không có traffic khớp vẫn chờ; lab hoàn chỉnh sẽ thêm thời hạn.

### 4.2. Lưu packet khác chuyển output văn bản

~~~text
-w FILE    Ghi dữ liệu packet ở định dạng capture
-r FILE    Đọc dữ liệu capture đã lưu
~~~

`tcpdump ... > text.txt` theo chế độ in không tương đương một pcap. Đổi đuôi file văn bản thành .pcap không tạo cấu trúc packet cho Wireshark.

Khi dùng `-w`, việc terminal không hiện từng dòng packet là bình thường; đọc thông báo capture ở stderr và mở file sau khi dừng. Có thể dùng `-w -` để xuất binary ra stdout, nhưng phải redirect vào file, không để binary đổ ra terminal.

Lab dùng cách này để file được shell user tạo trong thư mục riêng, trong khi quyền cao chỉ phục vụ thu thập.

### 4.3. Snaplen và buffer

Snaplen là số byte tối đa được giữ của mỗi packet theo giới hạn capture. Snaplen nhỏ có thể giữ đủ header cho một câu hỏi nhưng cắt payload hoặc một phần protocol cần phân tích.

`-s 0` ở tcpdump hiện đại chọn mức snapshot tối đa/mặc định lớn theo phiên bản; không có nghĩa giữ0 byte. Nó không phải bảo đảm thu mọi packet không mất mát hoặc đọc được dữ liệu mã hóa.

`-U` khi ghi capture hỗ trợ flush theo packet thay vì đợi buffer ghi đầy. Nó không có nghĩa đã fsync lên đĩa sau từng packet và không khắc phục mọi capture drop.

Đừng nhầm:

- Số packet bị bỏ vì không khớp filter.
- Byte bị cắt do snaplen.
- Packet bị capture mechanism drop do buffer/tải.
- Packet mất trên đường truyền mạng thật.

Bốn việc cần chứng cứ khác nhau.

### 4.4. Đọc bằng tcpdump offline

Sau khi capture đã dừng và file hợp lệ:

~~~bash
tcpdump -nn -tttt -r /duong/dan/capture-thu.pcap
~~~

Đường dẫn là placeholder. `-tttt` giúp in ngày giờ dễ đối chiếu; vẫn cần ghi timezone và nhận biết timestamp phụ thuộc nguồn capture.

Thêm một filter khi đọc chỉ chọn phần xem từ dữ liệu đang có:

~~~bash
tcpdump -nn -r /duong/dan/capture-thu.pcap 'tcp port 49155'
~~~

Không thể dùng filter offline để lấy lại packet đã không được capture hoặc byte đã bị snaplen cắt. Đây là chọn lại từ file, không phải chạy lại mạng.

## 5. Capture filter và display filter

### 5.1. Hai ngôn ngữ, hai thời điểm

| Mục | Capture filter | Display filter |
|---|---|---|
| Khi áp dụng | Trong quá trình thu thập, hoặc libpcap đọc/chọn dữ liệu phù hợp | Trong Wireshark khi phân tích dữ liệu đã có |
| Ngôn ngữ thường dùng | libpcap/BPF expression | Wireshark field expression |
| Ví dụ TCP port | tcp port 49155 | tcp.port == 49155 |
| Packet không khớp | Không đi vào tập capture của lần bắt | Vẫn có trong file nếu file ban đầu có, chỉ bị ẩn khỏi view |
| Đổi sau capture | Không khôi phục phần chưa thu | Có thể đổi/clear để xem lại dữ liệu trong file |

Wireshark dùng capture filter libpcap nhưng có ngôn ngữ display filter riêng. Xem [Capture Filters](https://www.wireshark.org/docs/wsug_html_chunked/ChCapCaptureFilterSection.html) và [Display Filter Expressions](https://www.wireshark.org/docs/wsug_html_chunked/ChWorkBuildDisplayFilterSection.html).

Không gõ `tcp.port == 443` vào capture filter của tcpdump, cũng không mặc định `tcp port 443` là display filter hợp lệ của Wireshark.

### 5.2. Capture filter cần cả hai chiều khi phân tích phiên

Một số mẫu minh họa:

| Câu hỏi | Capture filter |
|---|---|
| TCP có source hoặc destination port 49155 | tcp port 49155 |
| TCP chỉ đi tới destination49155 | tcp dst port 49155 |
| IPv4 tới/đi từ một host tài liệu | ip and host 192.0.2.10 |
| Một cặp host, hai chiều | host 192.0.2.10 and host 198.51.100.20 |
| TCP hoặc UDP53 theo mục tiêu DNS truyền thống | (udp port 53 or tcp port 53) |
| ICMP v4 | icmp |
| ICMP v6 | icmp6 |
| ARP trên link phù hợp | arp |

Các địa chỉ tài liệu không phải đích phải tạo traffic thật. Với IPv6, dùng address/filter thích hợp, không lọc `ip` rồi mong thấy IPv6.

Chỉ lọc `dst port 49155` sẽ bỏ phản hồi có source port 49155. Nếu cần handshake/timeline hai chiều, bắt `tcp port 49155` rồi tách chiều khi phân tích.

Cú pháp/libpcap có chi tiết về family, fragment, extension header và link type; xem [pcap-filter(7)](https://man7.org/linux/man-pages/man7/pcap-filter.7.html). Một port filter không tự bao phủ mọi packet liên quan như ARP, ICMP error hoặc fragment không có transport header.

### 5.3. Dùng ngoặc để ý định rõ ràng

Ví dụ muốn chỉ TCP/UDP port53 liên quan một host:

~~~text
host 192.0.2.10 and (udp port 53 or tcp port 53)
~~~

Ngoặc giúp tránh việc người đọc/công cụ kết hợp điều kiện khác ý định. Không viết một biểu thức dài rồi dùng việc “không báo lỗi cú pháp” để chứng minh nó bắt đúng traffic.

Với shell, đặt toàn biểu thức trong một đối số có nháy đơn. Không để `>`, `&`, `|` hoặc ngoặc bị shell xử lý thành redirect/background/pipeline.

Có thể dùng tính năng compile filter của tcpdump để phát hiện một số lỗi cú pháp trước khi bắt. Compile thành công chưa chứng minh đã chọn đúng host, interface hoặc chiều traffic.

### 5.4. Cân bằng đủ ngữ cảnh và thu thập tối thiểu

Filter quá rộng tạo dữ liệu thừa và rủi ro. Filter quá hẹp có thể bỏ thông điệp giải thích lỗi.

Ví dụ một TCP timeout có thể cần cả packet TCP và thông điệp ICMP liên quan; một lỗi phân giải tên có thể cần DNS/ARP/ND ở đúng chặng. Không vì thế mặc định bắt mọi traffic trong nhiều giờ.

Bắt đầu từ giả thuyết có phạm vi, ghi rõ phần filter chưa bao phủ, rồi mở rộng có chủ đích nếu chứng cứ yêu cầu. Nếu tiếp tục một capture mới, dùng file mới và ghi cấu hình tương ứng.

## 6. Lab: bắt một phiên TCP loopback rồi đọc file

### 6.1. Điều kiện và mục tiêu

Dùng VM Ubuntu riêng, không có công việc quan trọng hoặc dữ liệu nhạy cảm. Cần các công cụ đã có:

~~~bash
command -v tcpdump
command -v nc
command -v timeout
tcpdump --version
nc -h
~~~

Nhánh này dùng netcat-openbsd với `-4`, `-n`, `-d`, `-l`, `-N`, `-w`. Nếu bản nc khác không có cú pháp tương ứng, dừng nhánh và dùng dữ liệu học tập thay vì đoán.

Wireshark có thể ở cùng VM hoặc một máy phân tích được phép nhận file. Không có GUI trên server không ngăn tcpdump thu thập; việc chuyển file phải theo quy trình và quyền của môi trường, không upload công khai.

Lab dùng:

~~~text
Interface: lo
Family: IPv4
Server endpoint: 127.0.0.1:49155
Client: cùng VM và network namespace
Payload: packet-lab-marker-01
Capture: tối đa80 packet khớp hoặc45 giây, có thể dừng sớm
Listener: tối đa40 giây theo wrapper
~~~

Port 49155 chỉ là số ví dụ, không được dành riêng. Nếu đang dùng, chọn một cổng cao khác được phép, thay nhất quán cả filter, listener và client; không dừng service khác để lấy cổng.

### 6.2. Bố trí ba terminal

| Terminal | Vai trò |
|---|---|
| A | Tạo nơi lưu riêng, chạy capture foreground, đọc thống kê lúc dừng |
| B | Chạy listener thử foreground |
| C | Xác minh socket và gửi một marker |

Tất cả trong cùng VM/namespace. Chỉ bắt đầu client sau khi A báo đang listening/capture đúng interface và B đã được xác minh LISTEN.

Nếu capture hết hạn trước khi thao tác xong, chưa có cơ sở kết luận một phiên đầy đủ. Dọn listener cũ, tạo một file capture mới và lặp một lần có tổ chức; không mở nhiều capture/listener chồng nhau.

### 6.3. Baseline: loopback và cổng thử

Terminal C:

~~~bash
date -Is
ip -4 address show dev lo
ss -4 -lnt 'sport = :49155'
ss -ant '( sport = :49155 or dport = :49155 )'
~~~

Chỉ tiếp tục nếu loopback có trạng thái phù hợp và không có listener/process cần giữ tại endpoint thử. Một snapshot chưa giữ chỗ cổng; nếu bind sau đó thất bại, kiểm tra lại thay vì dùng force.

Lab không đổi address, route, firewall hoặc card mạng. Không thêm địa chỉ tài liệu vào lo để làm ví dụ giống một topology xa.

### 6.4. Tạo thư mục riêng và ghi rõ đường dẫn

Terminal A, trong Bash của user thường:

~~~bash
umask 077
capture_lab_dir=$(mktemp -d /tmp/packet-lab.XXXXXX)
mktemp_rc=$?
printf 'mktemp exit=%s; directory=%s\n' "$mktemp_rc" "$capture_lab_dir"
~~~

Chỉ tiếp tục nếu mã 0 và đường dẫn đúng thư mục mới dưới /tmp. Nếu thất bại hoặc biến rỗng, dừng; không tự chọn một thư mục cũ.

~~~bash
stat -c 'name=%n type=%F owner=%U:%G mode=%a' -- "$capture_lab_dir"
capture_file="$capture_lab_dir/loopback-tcp.pcap"
printf 'capture file=%s\n' "$capture_file"
~~~

Kỳ vọng thư mục thuộc user hiện tại, mode 700. Umask 077 áp dụng cho phiên shell này để file mới không bị mở quyền quá rộng. Ghi lại đường dẫn để mở offline, không chỉ ghi tên file không biết nằm ở đâu.

Không dùng một file đã có làm target. Khối capture bên dưới bật noclobber trong subshell để từ chối đè tên đã tồn tại.

### 6.5. Bắt đầu capture trước khi tạo traffic

Terminal A:

~~~bash
(
    set -o noclobber
    sudo timeout --signal=INT --kill-after=3s 45s \
      tcpdump -i lo -p -nn -s 0 -U -c 80 -w - \
      'ip and host 127.0.0.1 and tcp port 49155' > "$capture_file"
)
capture_rc=$?
printf 'capture wrapper exit=%s\n' "$capture_rc"
~~~

Shell user tạo file qua stdout redirect; dữ liệu binary không đi ra terminal. Thông báo tcpdump và thống kê vẫn có thể xuất trên stderr. Không đổi `> "$capture_file"` thành một pipe xử lý văn bản.

Đợi thông báo đang capture trên lo trước khi chuyển các terminal còn lại. Nếu lỗi quyền, interface hoặc filter, dừng và đọc nguyên nhân; file có thể tồn tại nhưng rỗng/chưa hợp lệ. Không đánh dấu capture thành công chỉ vì có tên file.

Lệnh có hai giới hạn:

- Đủ 80 packet khớp thì tcpdump có thể tự kết thúc.
- Sau 45 giây, GNU timeout gửi INT, có giới hạn dự phòng nếu không kết thúc.

Trong lab ít traffic, hết thời gian trước khi đủ 80 là bình thường. Mã 124 của wrapper có thể phản ánh hết hạn, không phải port lỗi. Ctrl+C cũng có thể làm mã khác theo signal/cách bao ngoài; giữ mã thật và xác minh file, không suy từ một con số rằng dữ liệu đã đầy đủ.

Có thể dừng sớm bằng Ctrl+C tại đúng terminal A sau khi trao đổi xong. Không dùng pkill tcpdump để dừng mọi capture khác của máy.

### 6.6. Tạo listener trong khi capture đang chạy

Terminal B:

~~~bash
timeout --signal=TERM --kill-after=2s 40s \
  nc -4 -n -d -l 127.0.0.1 49155
listener_rc=$?
printf 'listener wrapper exit=%s\n' "$listener_rc"
~~~

Listener chạy foreground. Các dòng ghi mã chỉ thực hiện sau khi nó kết thúc. Không thêm -k để nhận vô hạn; lab chỉ cần một connection.

Terminal C xác minh:

~~~bash
ss -4 -lntp 'sport = :49155'
~~~

Kỳ vọng listener 127.0.0.1:49155 của nc thử, không phải process khác. Ss đọc socket, không mở một connection tới listener. Không chạy nc -z ở bước này vì một probe có thể tiêu thụ listener one-shot trước khi gửi marker.

### 6.7. Gửi một dòng marker

Terminal C:

~~~bash
date -Is
printf 'packet-lab-marker-01\n' |
  nc -4 -n -N -w 3 127.0.0.1 49155
client_rc=$?
printf 'client pipeline exit=%s\n' "$client_rc"
~~~

Ở pipeline này, nc là lệnh cuối trong chế độ Bash thông thường; muốn đánh giá mọi thành phần producer/client trong tự động hóa phải xử lý trạng thái pipeline có chủ đích. Marker của bài cố định và rất ngắn.

`-N` yêu cầu shutdown chiều gửi sau EOF stdin theo bản nc này. Nó không phát một lệnh ứng dụng QUIT và không phải bảo đảm dành cho mọi server.

Quan sát terminal B hiện đúng marker. Lưu hai dữ kiện: lệnh phía client hoàn tất thế nào và receiver đã quan sát marker hay chưa.

Không yêu cầu marker phải nằm trong đúng một packet hoặc một dòng output tcpdump. TCP là byte stream, việc chia segment/đóng gói có thể khác theo môi trường. Lab không tạo HTTP/TLS dù dùng TCP.

### 6.8. Dừng và ghi chất lượng capture

Sau client/receiver hoàn tất, dừng capture ở A bằng Ctrl+C hoặc để wrapper hết hạn. Không mở file đang được ghi rồi coi đó là bản hoàn chỉnh cuối cùng.

Ghi thống kê tcpdump:

| Thông tin | Cách đọc |
|---|---|
| Captured | Số packet công cụ đã nhận/xử lý trong lần capture |
| Received by filter | Ngữ nghĩa phụ thuộc OS/cơ chế; không tự xem là cùng đại lượng ở mọi máy |
| Dropped by kernel | Capture mechanism có thể đã bỏ packet do buffer/tải nếu OS báo |
| Cửa sổ thời gian | Có bắt đầu trước connect và giữ tới phần đóng cần xem không? |
| Điểm bắt/filter/snaplen | Quyết định phạm vi chứng cứ có trong file |

Drop của capture không đồng nghĩa packet đã mất trên đường mạng. Drop 0 cũng không tự chứng minh toàn bộ mạng không mất packet; dữ liệu còn phụ thuộc điểm bắt, filter và phạm vi.

Nếu capture bị cưỡng bức KILL, file có thể thiếu phần cuối/buffer hoặc chưa đóng hoàn chỉnh; kiểm tra đọc được và ghi hạn chế. Không sửa một file lỗi bằng cách thay đuôi.

### 6.9. Xác minh file và đọc offline

Terminal A, sau capture đã dừng:

~~~bash
stat -c 'name=%n type=%F bytes=%s owner=%U:%G mode=%a' -- "$capture_file"
tcpdump -nn -tttt -r "$capture_file"
readback_rc=$?
printf 'offline read exit=%s\n' "$readback_rc"
~~~

Kỳ vọng file thường thuộc user, mode 600 và công cụ đọc được các packet. Một file chỉ có header có thể không rỗng nhưng chưa có phiên; cần nhìn dữ liệu thực.

Để xem riêng TCP của lab:

~~~bash
tcpdump -nn -r "$capture_file" 'tcp port 49155'
~~~

Chỉ với capture giả của lab, có thể nhìn dữ liệu ASCII:

~~~bash
tcpdump -nn -A -r "$capture_file" 'tcp port 49155'
~~~

Không áp -A/-X toàn bộ capture production ra terminal khi chưa biết dữ liệu chứa gì. Lab marker là dữ liệu giả được chọn để nhìn plaintext có kiểm soát.

Nếu không có marker trong một packet view, xem stream/reassembly và snaplen trước khi kết luận sender không gửi. Nếu file không có đúng phiên, cần xác minh thời điểm/interface/port, không tự điền handshake vào báo cáo.

### 6.10. Kết thúc lab và giữ tài nguyên có chủ đích

Xác nhận listener/client/wrapper của lab đã kết thúc và không còn listener 49155 do phiên này:

~~~bash
ss -4 -lnt 'sport = :49155'
ss -ant '( sport = :49155 or dport = :49155 )'
~~~

TIME-WAIT nếu có không tự là listener còn chạy. Không kill process khác chỉ để không còn dòng nào ở bộ lọc.

Giữ file ở thư mục riêng để phân tích Wireshark. Khi không còn cần và đúng chính sách môi trường, chỉ xóa đúng file/thư mục lab đã xác minh; không dùng glob hoặc xóa đệ quy một đường dẫn được đoán.

Không có cấu hình mạng, firewall hoặc quyền capture lâu dài nào được lab tạo. Báo cáo phải ghi nếu còn một phiên chưa dừng hoặc file chưa đọc được.

## 7. Đọc TCP trong tcpdump theo timeline

### 7.1. Những trường nên đọc trước

Ví dụ minh họa rút gọn, không phải số liệu phải khớp file của bạn:

~~~text
12:00:00.100000 IP 127.0.0.1.53000 > 127.0.0.1.49155: Flags [S], ...
12:00:00.100100 IP 127.0.0.1.49155 > 127.0.0.1.53000: Flags [S.], ...
12:00:00.100200 IP 127.0.0.1.53000 > 127.0.0.1.49155: Flags [.], ...
~~~

Đọc lần lượt:

1. Timestamp và chênh lệch quan sát.
2. Family, address và source/destination port.
3. Chiều packet.
4. Flags.
5. Sequence/acknowledgment và độ dài TCP payload.
6. Context của các packet trước/sau cùng flow.

Dấu chấm trước port trong output tcpdump không làm IPv4 có octet thứ năm. Cần biết cú pháp hiển thị để tách endpoint.

### 7.2. Cờ TCP thường gặp

| Ký hiệu tcpdump thường gặp | Cờ | Ý nghĩa cơ bản |
|---|---|---|
| S | SYN | Thiết lập/đồng bộ sequence space |
| S. | SYN+ACK | Phản hồi ở bước thiết lập thường gặp |
| . | ACK | Acknowledgment flag được đặt |
| P. | PSH+ACK | Có PSH/ACK; không tự là ranh giới một message |
| F. | FIN+ACK | Đóng chiều gửi theo cơ chế TCP |
| R hoặc R. | RST hoặc RST+ACK | Reset theo ngữ cảnh |

Không gọi mọi packet có ACK là “packet không có dữ liệu”. Một segment vừa có payload vừa có ACK là bình thường. PSH cũng không bảo đảm đúng một lần write của ứng dụng.

Handshake ba bước là mô hình mở kết nối thông thường, nhưng capture có thể bắt đầu giữa phiên hoặc bỏ packet. Thiếu SYN trong file không tự chứng minh connection không có handshake.

### 7.3. Sequence và ACK tính theo byte, không phải số packet

Giả sử trong một mô hình sequence tương đối, client gửi payload N byte từseq 1, phía nhận ACK 1+N. ACK là vị trí byte tiếp theo được chờ theo cơ chế, không phải “đã nhậnN packet”.

SYN và FIN tiêu thụ một vị trí sequence theo quy tắc TCP. Khi đọc relative sequence, công cụ có thể lấy điểm mốc để hiển thị đơn giản; không so một số relative từ file này với raw sequence trong file khác như cùng giá trị.

ACK dữ liệu chứng tỏ tầng TCP của bên nhận đã xác nhận theo cơ chế, chưa chứng minh handler nghiệp vụ đã commit. Với lab, dòng marker ở receiver cung cấp thêm chứng cứ ở ứng dụng thử.

### 7.4. Đóng bình thường và reset

FIN là đóng một chiều; hai chiều có thể đóng ở thời điểm khác nhau. Các ACK/FIN có thể kết hợp, nên không bắt buộc mọi phiên đúng bốn dòng tách biệt sau payload.

RST có thể xuất hiện khi không có listener, ứng dụng hủy socket, proxy/policy chủ động ngắt hoặc nhiều tình huống khác. Xem nguồn, chiều, thời điểm và trạng thái ứng dụng; không gán mọi RST là tấn công hoặc server chết.

Nếu muốn phân tích ca không có listener, dùng một capture mới có tên riêng, xác nhận port thử không có listener rồi thực hiện một nc -z hữu hạn trên loopback. Kết quả thường có từ chối/reset trong VM đơn giản, nhưng ghi đúng thực tế thay vì sửa firewall để ép ra một trace mong muốn.

### 7.5. Không suy đường mạng từ RTT loopback

Chênh SYN tới SYN-ACK trong capture loopback phản ánh môi trường local/timestamp/scheduling, không phải latency Internet. Một đơn vị microsecond trong output không có nghĩa phép đo có độ chính xác tuyệt đối tương đương.

Không so loopback với request production đi qua proxy/TLS/database như cùng một metric. Ghi rõ đây là lab mô hình protocol, không phải benchmark mạng.

## 8. Mở capture trong Wireshark bằng user thường

### 8.1. Mở file và xem thông tin đầu vào

Khởi động Wireshark không dùng sudo. Chọn File → Open và mở đúng file lab đã được tcpdump đọc lại thành công.

Ghi tên file, định dạng, khoảng timestamp, số packet và link type. Tcpdump thường ghi pcap theo cách sử dụng tương ứng; Wireshark có thể lưu pcapng với metadata khác. Đuôi file không phải bằng chứng đầy đủ của định dạng thực.

Nếu Wireshark báo lỗi mở file, phân biệt:

- Quyền đọc file/thư mục.
- Đường dẫn không đúng.
- File vẫn đang được ghi hoặc thiếu dữ liệu.
- Định dạng/link type không được nhận.
- File không phải capture mà là output văn bản.

Không chạy GUI với root để bỏ qua việc file sai định dạng. File lab được user tạo nên không cần chuyển toàn bộ thư mục thành world-readable.

### 8.2. Ba vùng đọc packet

| Vùng | Cách dùng |
|---|---|
| Packet List | Chọn frame/packet theo thời gian, endpoint, protocol và thông tin tóm tắt |
| Packet Details | Mở cây protocol/field của packet đang chọn |
| Packet Bytes | Xem byte tương ứng với field; nội dung có thể không phải text |

Chọn một dòng SYN của phiên lab, rồi mở phần IPv4 và TCP trong Details. Chọn source port, destination port, flags; xem vùng byte được highlight khi layout hỗ trợ.

Cột Protocol/Info là kết quả dissector/trình bày, không phải một bộ header độc lập. Layout có thể được tùy chỉnh theo phiên bản/profile. Tham khảo [Wireshark Main Window](https://www.wireshark.org/docs/wsug_html_chunked/ChUseMainWindowSection.html).

Không kỳ vọng capture lo phải có MAC của một card Ethernet thật. Link type của file quyết định cấu trúc header có thể đọc.

### 8.3. Time và frame number

No./frame number định vị packet trong file; khi đổi display filter, nó không trở thành số thứ tự mới của tập đang hiện. Ghi frame number thật để người khác đối chiếu cùng file.

Chọn time display phù hợp qua View → Time Display Format hoặc tùy chọn tương ứng:

- Absolute time để đối chiếu với log, kèm timezone.
- Relative time từ mốc capture/điểm tham chiếu để xem diễn tiến.
- Delta giữa các packet theo định nghĩa cột đang dùng.

Delta với packet trước được hiển thị có thể khác delta với packet trước được capture sau khi filter. Ghi rõ bạn đang tính từ hai frame nào, không chỉ viết “delta cao”.

Một khoảng trống dài trong danh sách sau filter có thể vì các packet khác đã bị ẩn; không mặc định mạng im lặng toàn bộ thời gian đó.

## 9. Display filter thực hành

### 9.1. Tập filter nhỏ cho file lab

Gõ từng biểu thức vào ô display filter, áp dụng và nhìn số packet đang hiển thị:

~~~text
tcp
tcp.port == 49155
ip.addr == 127.0.0.1 && tcp.port == 49155
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.len > 0
tcp.flags.fin == 1 || tcp.flags.reset == 1
~~~

Xóa/clear filter để quay lại toàn bộ packet có trong file. Việc không có dòng phù hợp chưa chứng minh packet không từng tồn tại trên mạng; trước hết đó là không khớp dữ liệu/filter hiện tại.

Với fieldboolean, chỉ viết `tcp.flags.syn` thường hỏi sự có mặt của field, không tương đương kiểm tra giá trị SYN bằng 1. Dùng phép so sánh rõ cho câu hỏi cờ.

Không lọc chỉ SYN rồi cố xem mọi payload trong tập đó. Filter phục vụ từng câu hỏi, không phải một cấu hình chung cần bật mãi.

### 9.2. Field cho hai family và hai giao thức

| Mục tiêu | Display filter minh họa |
|---|---|
| IPv4 của host tài liệu | ip.addr == 192.0.2.10 |
| IPv6 loopback | ipv6.addr == ::1 |
| TCP port443 | tcp.port == 443 |
| UDP port53 | udp.port == 53 |
| DNS đã được dissector nhận diện | dns |
| ICMP v4 | icmp |
| ICMP v6 | icmpv6 |
| TCP payload có độ dài dương | tcp.len > 0 |
| TCP RST | tcp.flags.reset == 1 |

Các filter ngoài lab có thể không khớp file lab; đó là bình thường vì file không tạo các giao thức đó.

Đừng dùng `ip.addr` để tìm một IPv6 address. Không suy “không có dns” nghĩa resolver không được dùng: có thể capture sai chặng, cache, DNS mã hóa hoặc filter lúc bắt đã loại nó.

Với protocol/field không được nhận do phiên bản/dissector, đọc Details và tài liệu đúng bản. Không dùng Decode As để ép một protocol bất kỳ rồi coi kết quả parse là chứng cứ chắc chắn.

### 9.3. Lọc chiều và tuple khi nhiều phiên cùng port

Port chung chưa đủ tách một flow. Dùng source/destination address/port hoặc stream index để thu hẹp.

Ví dụ logic minh họa một chiều:

~~~text
ip.src == 192.0.2.10 && tcp.srcport == 53000 &&
ip.dst == 198.51.100.20 && tcp.dstport == 443
~~~

Muốn cả hai chiều phải bao gồm chiều ngược hoặc dùng stream tương ứng. Không lấy mỗi chiều request rồi kết luận server không trả lời.

Trong lab loopback, cả hai address đều 127.0.0.1, nên port/stream quan trọng để phân biệt vai trò. Không gọi address đó là hai host khác nhau chỉ vì có hai dòng endpoint.

## 10. Theo dõi stream và xác minh marker

### 10.1. Chọn đúng phiên trước khi Follow

Trong file lab:

1. Lọc `tcp.port == 49155`.
2. Chọn packet thuộc phiên gửi marker, ưu tiên SYN hoặc payload của phiên đó.
3. Chọn Analyze → Follow → TCP Stream hoặc menu ngữ cảnh tương ứng.
4. Xem chiều client→server, server→client và toàn conversation theo lựa chọn.
5. Tìm `packet-lab-marker-01` trong nội dung được dựng lại.
6. Ghi stream index, endpoint và các frame liên quan.

Wireshark có thể áp một display filter theo stream khi Follow; sau khi đóng hộp thoại, kiểm tra filter còn hiệu lực hay đã được khôi phục. Xem [Following Protocol Streams](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvFollowStreamSection.html).

Stream index như `tcp.stream == 0` do Wireshark phân loại trong capture, không phải một trường TCP truyền trên dây. Không dùng cùng số 0 ở một file khác để khẳng định đó là cùng phiên.

### 10.2. Follow Stream không phát minh dữ liệu bị thiếu

Nếu capture mất segment hoặc snaplen cắt payload, stream dựng lại có thể không đầy đủ. TCP reassembly giúp ghép byte đã có theo cơ chế, không khôi phục tùy ý nội dung chưa thu được.

Một marker không nằm trọn trong một packet view vẫn có thể xuất hiện khi theo dõi stream. Ngược lại, nhìn thấy một chuỗi trong packet không thay việc xác định đúng flow/chiều.

Follow TCP Stream của TLS thường cho dữ liệu mã hóa/record theo những gì có, không tự có plaintext chỉ nhờ nhấn Follow. Không suy “nội dung không đọc được” là dữ liệu bị hỏng.

Với lab, dữ liệu được cố ý gửi raw TCP và không nhạy cảm, nên marker plaintext là kết quả dự kiến.

### 10.3. Liên hệ stream với log và socket

Một pcap thông thường không luôn có PID/FD của process gửi/nhận. Có tuple và thời gian chưa tự đủ để truy ngược PID sau nhiều lần restart.

Lab đã ghi endpoint, PID từ ss nếu có và timestamp gửi. Dùng chúng để nối:

~~~text
Socket listener đã được xác minh
→ connect và payload trong capture
→ marker quan sát ở receiver
~~~

Ba chứng cứ bổ sung nhau. Đừng viết “pcap chứng minh PID X đã xử lý request nghiệp vụ” nếu chỉ thấy một TCP payload không có dữ liệu/process context cần thiết.

## 11. Thống kê cơ bản và đọc tín hiệu bất thường

### 11.1. Xem tổng thể trước khi nhìn một dòng đỏ

Một trình tự trong Wireshark:

| Mục | Câu hỏi |
|---|---|
| Capture File Properties | File có bao nhiêu packet, thời gian và đặc điểm capture nào? |
| Protocol Hierarchy | Các protocol được dissector nhìn thấy là gì? |
| Conversations | Những cặp endpoint nào có traffic, chiều nào có byte/packet? |
| Endpoints | Endpoint nào xuất hiện trong phạm vi dữ liệu? |
| I/O Graphs | Traffic biến động theo khoảng thời gian thế nào? |

Đọc filter đang áp dụng và tùy chọn giới hạn thống kê; không so số của tập filtered với tổng file mà bỏ khác phạm vi. Mục thống kê được mô tả trong [Wireshark User’s Guide](https://www.wireshark.org/docs/wsug_html/).

Trên capture lab rất ngắn, đồ thị không phải một benchmark throughput. Đỉnh trong một time bin còn phụ thuộc độ rộng khoảng, đơn vị Packets/Bytes/Bits và cấu hình tính.

### 11.2. Cảnh báo TCP là kết quả phân tích trên capture

Wireshark có thể đánh dấu retransmission, duplicate ACK, out-of-order hoặc previous segment not captured. Các nhãn được suy luận từ packet/thứ tự/sequence mà file chứa.

Dùng chúng để đặt câu hỏi, không thay cho kết luận cuối:

- Có bắt đầu giữa phiên không?
- Có capture drop hoặc chỉ một chiều không?
- Có duplicate do nhiều interface/điểm bắt không?
- Thứ tự timestamp có đáng tin cho câu hỏi này không?
- Segment có bị offload/coalesce hoặc snaplen tác động không?
- Có bằng chứng ở phía khác hỗ trợ mất gói trên đường không?

Xem cơ chế trong [Wireshark TCP Analysis](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvTCPAnalysis.html). Màu sắc/Expert Info giúp định vị, không tự chứng minh root cause.

### 11.3. ACK trùng, retransmission và zero window

Duplicate ACK có thể liên quan một khoảng byte bị thiếu hoặc thứ tự đến, nhưng cần chuỗi trước/sau và SACK/sequence. Không đếm mọi ACK lặp như một lần mất packet độc lập.

Retransmission là việc phía gửi phát lại dữ liệu/control theo cơ chế; label trong analyzer còn phụ thuộc dữ liệu quan sát. Nếu file có gap do capture drop, nó có thể dẫn tới một bức tranh thiếu.

Zero window cho biết bên quảng bá hiện báo không nhận thêm dữ liệu theo window tại thời điểm đó. Cần xem ứng dụng nhận, socket buffer và tiến triển sau đó, không đổ ngay cho bandwidth đường truyền.

Bài không điều chỉnh TCP buffer hoặc sysctl để xóa cảnh báo. Thu hẹp giả thuyết rồi mới quyết định biện pháp theo môi trường.

### 11.4. Checksum/offload và packet lớn bất thường

Capture ở host có thể thấy packet trước khi NIC hoàn tất checksum hoặc trước/sau cơ chế segmentation/coalescing. Vì vậy một cảnh báo checksum outgoing hoặc packet lớn hơn MTU mong đợi không tự là frame lỗi thực trên dây.

Cũng không mặc định mọi checksum bất thường đều vô hại. Xem chiều, điểm bắt, offload hiện tại và capture từ điểm khác nếu được phép. Tài liệu [Wireshark Offloading](https://wiki.wireshark.org/CaptureSetup/Offloading) mô tả những ảnh hưởng này.

Lab không tắt offload trên NIC sản xuất. Thay offload có thể ảnh hưởng hiệu năng/traffic và cần một kế hoạch kiểm tra riêng. Trong báo cáo, giữ cảnh báo và giải thích giới hạn thay vì sửa packet để nó không còn đỏ.

## 12. DNS, ICMP và mã hóa: phân tích có ngữ cảnh

### 12.1. DNS: ghép query/response đúng cuộc trao đổi

Với capture đã có DNS truyền thống, tìm:

~~~text
dns
dns.flags.response == 0
dns.flags.response == 1
~~~

Đọc query name/type, transaction ID, endpoint, transport và response code. Transaction ID đơn lẻ có thể lặp lại, nên không ghép response của phiên khác chỉ vì cùng số.

Một response NXDOMAIN là câu trả lời DNS theo ngữ nghĩa tương ứng, khác không có response. Một response có answer chưa chứng minh ứng dụng đã dùng được address đó.

DNS có thể dùng UDP hoặc TCP; DNS được mã hóa trên TLS/HTTPS/QUIC có cơ chế khác. Filter port 53 không bao phủ mọi hoạt động phân giải tên trong máy. Resolver cache hoặc stub local cũng làm câu hỏi xuất hiện ở chặng khác.

Bài không tạo truy vấn tới domain lạ để lấy dữ liệu. Dùng capture mẫu được phép hoặc dữ liệu học tập, rồi ghi rõ chúng không thuộc file lab TCP.

### 12.2. ICMP: đọc loại thông điệp và packet gốc liên quan

ICMP v4/ICMP v6 có Echo, Unreachable, Time Exceeded và các thông điệp khác tùy family. Không gọi mọi ICMP là ping.

Một error có thể chứa phần header của packet dẫn tới lỗi; dùng phần đó để liên hệ flow. Address nguồn của ICMP có thể là router/thiết bị policy, không nhất thiết server cuối.

Không thấy Echo Reply có thể do policy hoặc điểm bắt, không tự chứng minh mọi TCP/UDP đều hỏng. Ngược lại, ping thành công không kiểm chứng TLS/HTTP.

Với IPv6, ICMP v6 còn phục vụ ND và thông tin như Packet Too Big. Capture filter TCP đơn lẻ có thể bỏ thông điệp giải thích lỗi; nếu cần mở rộng, giữ đúng phạm vi thay vì bắt toàn bộ mạng.

### 12.3. TLS/HTTPS: metadata và plaintext là hai phạm vi

TLS bảo vệ payload theo phiên/cơ chế. Pcap vẫn có thể cho thấy endpoint, thời điểm, kích thước và một số metadata handshake tùy phiên bản/điều kiện, nhưng không tự có HTTP body hoặc password.

Không yêu cầu private key hoặc session secret để làm bài cơ bản. Một private key server cũng không mặc nhiên giải mã được mọi TLS hiện đại, đặc biệt với các phiên có forward secrecy.

Key log phục vụ debug chỉ nên được tạo trong môi trường được phép, được bảo vệ như secret và không thuộc lab này. Bài chỉ cần hiểu rằng không thấy plaintext trong capture mã hóa là điều dự kiến.

### 12.4. Công cụ dòng lệnh offline tùy chọn

Nếu TShark đã có sẵn, có thể đọc file lab không cần quyền capture:

~~~bash
tshark -n -r "$capture_file" -Y 'tcp.port == 49155'
~~~

Để lấy vài field cụ thể:

~~~bash
tshark -n -r "$capture_file" -Y 'tcp.port == 49155' \
  -T fields -E header=y \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.stream -e tcp.flags.syn -e tcp.flags.ack -e tcp.len
~~~

`-Y` là display filter; `-f` trong ngữ cảnh capture là capture filter. Đừng tráo hai loại. Field không có trong packet thường để trống, không tự là0. Tham khảo [tshark(1)](https://www.wireshark.org/docs/man-pages/tshark.html).

Lệnh đọc file không thay việc kiểm tra capture đủ phiên hay không. Không cần cài TShark chỉ để hoàn thành nhánh tùy chọn nếu phân tích offline bằng công cụ đã có đáp ứng mục tiêu.

## 13. Ca phân tích và cách đặt kết luận

Các ca sau là dữ liệu học tập độc lập, không phải kết quả đã chạy trên VM của bạn.

### 13.1. Chỉ thấy SYN từ client

Dữ kiện:

~~~text
Điểm bắt: interface ra của client.
Có một số SYN cùng tuple theo thời gian.
Không thấy SYN-ACK hoặc RST trong cửa sổ capture.
Filter có cả hai chiều TCP của tuple.
~~~

Được kết luận: tại điểm/cửa sổ đó, capture quan sát các lần gửi SYN nhưng không quan sát phản hồi TCP tương ứng.

Chưa được kết luận: packet chắc chắn mất ở firewall X hoặc server Y chắc chắn chết.

Cần xem route/source/family thực, capture drop, điểm bắt phía server hoặc log liên quan nếu được phép. Nếu filter chưa bao gồm ICMP error, ghi giới hạn đó. Không đổi firewall để thử khi chưa biết policy nào có liên quan.

### 13.2. Có SYN rồi RST+ACK

Dữ kiện:

~~~text
Client gửi SYN tới IP:port đã xác định.
Capture quan sát phản hồi RST+ACK cho lần mở đó.
Client báo Connection refused.
~~~

Dữ liệu hỗ trợ một từ chối/reset chủ động trong đường thử. Một endpoint không có listener là nguyên nhân thường gặp; policy reject hoặc một thành phần trung gian cũng cần xét theo kiến trúc.

Đối chiếu ss/lsof trong đúng namespace và local address, cùng log/timing. Đừng khẳng định PID cụ thể đã chết chỉ từ RST.

### 13.3. Handshake thành công, ứng dụng vẫn timeout

Dữ kiện:

~~~text
SYN → SYN-ACK → ACK được quan sát.
Client gửi dữ liệu và có ACK từ tầng TCP bên kia.
Không thấy response ứng dụng theo mục tiêu trong cửa sổ còn lại.
~~~

Được biết mức transport đã có tiến triển theo trace. Chưa biết handler đã đọc, worker có bị tắc, backend có chậm hoặc request có hợp lệ không.

Cần log ứng dụng, queue/thread/backend và giao thức thực. Nếu dữ liệu mã hóa, capture có thể chưa đọc được nội dung request/response dù traffic tồn tại.

Không ghi “mạng hoàn toàn không có vấn đề” từ một handshake: đường request thật, retransmission hoặc các khoảng sau đó vẫn cần xem theo mục tiêu.

### 13.4. Capture bắt giữa phiên có cảnh báo thiếu segment

Bạn mở capture không có SYN, frame đầu đã là một ACK/data, rồi Wireshark đánh dấu previous segment not captured.

Có thể file bắt đầu sau phần dữ liệu đó. Cũng có thể capture bỏ packet hoặc chỉ có một chiều. Nhãn không tự chứng minh packet mất trên dây.

Ghi thời điểm bắt, snaplen/drop và tập filter. Nếu cần phân tích handshake, lấy một capture mới bắt trước connect; không tự chèn một SYN giả vào file để làm analyzer hết cảnh báo.

### 13.5. DNS có NXDOMAIN

Một query name/type có response NXDOMAIN phù hợp endpoint/transaction, không phải không có response. Điều tra tên được hỏi, search domain, resolver và cấu hình record theo phạm vi.

Không gọi ngay đây là lỗi TCP hoặc cổng DNS đóng. Đồng thời, một DNS response hợp lệ không chứng minh các dịch vụ khác dùng cùng resolver đều hoạt động.

### 13.6. Packet bị cắt, không thấy toàn marker

Nếu frame báo captured length thấp hơn original length và snaplen nhỏ, byte phần sau có thể chưa được lưu. Wireshark không thể Follow để tạo lại nội dung không có trong bất kỳ packet nào của file.

Muốn kiểm chứng payload đầy đủ cần capture mới có snaplen phù hợp trong cùng phạm vi được phép. Không tăng thành bắt full payload của mọi workload chỉ vì một marker lab bị cắt.

## 14. Bài tập tự thực hành và phân tích

Làm phần đề trước khi đọc hướng dẫn ở phần 15. Không yêu cầu bắt traffic người khác, giải mã phiên thật hoặc thay cấu hình mạng.

### Bài 1 — Định nghĩa câu hỏi và điểm bắt

Một ứng dụng Ubuntu gọi service qua VPN và báo timeout. Bạn định chạy tcpdump không chỉ định interface, không filter và để qua đêm.

Hãy sửa kế hoạch thành một lần thu thập có mục tiêu. Nêu các dữ kiện về endpoint, family, source, interface/namespace, thời gian, filter và cách dừng cần có trước.

### Bài 2 — Lo hay card LAN?

Hai process trong cùng VM trao đổi qua 127.0.0.1. Bạn bắt trên interface LAN và không thấy gì.

Có thể kết luận ứng dụng không gửi dữ liệu không? Nên chọn điểm nào cho lab và vì sao? Nếu hai process ở hai namespace khác nhau, điều gì cần xác minh thêm?

### Bài 3 — Any và promiscuous

Một người nói `-i any` sẽ thấy mọi packet của LAN và mọi container; bật promiscuous còn thấy mọi phiên unicast qua switch.

Nêu giới hạn của cả hai nhận định. Vì sao cooked capture hoặc packet xuất hiện ở nhiều interface cần được ghi khi đếm/analyze?

### Bài 4 — Hai loại filter

Điền capture filter và display filter cho TCP port 49155. Giải thích:

1. Packet không khớp capture filter có còn trong file lần bắt đó không?
2. Packet không khớp display filter có bị xóa khỏi file gốc không?
3. Đổi display filter có lấy lại byte bị snaplen cắt không?
4. Vì sao `tcp.flags.syn` chưa tương đương `tcp.flags.syn == 1`?

### Bài 5 — Một chiều và hai chiều

Capture filter `tcp dst port 49155` được dùng để phân tích handshake client tới server 49155. File chỉ thấy các packet đi tới port đó.

1. Phản hồi có source 49155 có bị bỏ không?
2. Viết filter phù hợp hơn cho cả hai chiều của cổng lab.
3. Nếu cần ICMP error liên quan, filter TCP này đã tự bao phủ chưa?

### Bài 6 — Count không phải timeout

Bạn chạy tcpdump có `-c 80`, chỉ có 10 packet khớp rồi mạng yên tĩnh.

Có tự dừng ở giây 80 không? Cần thêm giới hạn nào và vì sao giới hạn thời gian cũng chưa tự là budget dung lượng cho traffic lớn?

### Bài 7 — File text hay pcap?

Bạn chạy tcpdump theo chế độ in và redirect stdout vào file .pcap. Wireshark không mở đúng packet.

Vì sao đổi đuôi chưa đủ? Tùy chọn nào ghi packet data, tùy chọn nào đọc offline? Vì sao binary stdout cần được redirect thay vì hiện trên terminal?

### Bài 8 — SYN, ACK và payload

Dữ liệu TCP tương đối được đơn giản hóa:

~~~text
Client SYN dùng seq0.
Server SYN-ACK theo cơ chế.
Client gửi20 byte payload bắt đầu seq1.
Server ACK21.
~~~

1. ACK 21 có nghĩa nhận 21 packet không?
2. TCP ACK có chứng minh handler nghiệp vụ đã commit không?
3. Trong lab, chứng cứ nào bổ sung rằng receiver thử đã nhìn thấy marker?
4. PSH có tạo ranh giới message ứng dụng tuyệt đối không?

### Bài 9 — Không có phản hồi ở client

Capture tại client có SYN lặp lại, không quan sát phản hồi trong cửa sổ đủ cho phép thử. Filter TCP hai chiều đúng tuple, chưa bắt ICMP và chưa có dữ liệu server.

Viết một kết luận có giới hạn. Nêu ít nhất bốn khả năng hoặc bước kiểm chứng còn cần trước khi xác định một firewall cụ thể là nguyên nhân.

### Bài 10 — Capture drop và mất gói mạng

Tcpdump báo captured 1000, dropped by kernel 50 trong cơ chế đang dùng.

Có được báo “mạng mất chính xác 50 packet” không? Drop 0 có chứng minh không có packet mất trên đường không? Cần ghi những giới hạn nào khi phân tích retransmission từ file này?

### Bài 11 — Nhãn retransmission và checksum

Wireshark đánh dấu retransmission, previous segment not captured và checksum bất thường trên outgoing traffic ở host.

Có thể coi ba nhãn là bằng chứng cuối cùng của lỗi đường mạng không? Nêu vai trò capture start time, offload, filter, capture drop và dữ liệu ở điểm khác.

### Bài 12 — Stream và frame number

Bạn chọn Follow TCP Stream và thấy `tcp.stream == 0`. Một người dùng file khác cũng có stream 0.

1. Đó có phải cùng phiên TCP trên mạng không?
2. Stream index có phải trường trong header TCP không?
3. Sau display filter, frame number có được đánh lại để chỉ 1,2,3... của tập đang hiện không?
4. Muốn người khác đối chiếu cần ghi những dữ kiện gì?

### Bài 13 — TLS và DNS

Một capture có traffic TCP 443 nhưng không thấy HTTP body; một capture khác không có port 53.

1. Có đủ kết luận TLS hỏng hoặc máy không dùng DNS không?
2. Vì sao server private key không mặc nhiên giải mã được mọi phiên TLS?
3. Những yếu tố cache, stub resolver, DNS mã hóa và điểm bắt cần được xem thế nào?
4. Có cần thu private key/session secret thật để hoàn thành bài cơ bản không?

### Bài 14 — Quyền và dữ liệu

Bạn có pcap lab thuộc user, đọc được bằng tcpdump. Một đồng nghiệp đề nghị mở GUI bằngsudo và upload file lên một trang phân tích để tiện Follow Stream.

Nêu cách phù hợp để phân tích offline và lý do quyền capture khác quyền đọc file. Filter hiển thị hoặc ẩn cột có xóa dữ liệu nhạy cảm khỏi file không?

### Bài 15 — Kiểm chứng lab trung thực

Bạn có file đọc được, thấy handshake và marker trong Follow Stream. Terminal receiver cũng hiện marker. Capture chỉ ởlo, không TLS, không DNS, không traffic LAN.

Viết các kết quả được kiểm chứng và ít nhất bốn điều chưa kiểm chứng. Nếu capture bắt đầu sau connect, cần sửa kết luận nào?

### Bài 16 — Lập báo cáo ca refused

Dữ liệu học tập:

~~~text
Thời gian 12:03:10–12:03:20, capture lo trong VM thử.
TCP IPv4 tới 127.0.0.1:49155.
Không có listener ở endpoint theo ss ngay trước phép thử.
Capture thấy SYN và RST+ACK tương ứng.
Client nc báo Connection refused.
Không có workload/application thật trong ca.
~~~

Viết báo cáo5–7 câu nêu vị trí, dữ kiện, kết luận và giới hạn. Không mở rộng thành kết luận về LAN/Internet hoặc một service production.

## 15. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Cần xác định service/endpoint thực, address/family sau resolution, source/namespace của ứng dụng, route và vị trí tương đối với VPN. Chọn interface trong hoặc ngoài tunnel theo câu hỏi; outer capture có thể không thấy inner tuple/plaintext.

Chọn filter nhỏ đủ cả hai chiều/thông điệp cần thiết, tên file mới trong nơi lưu riêng, time/count/storage budget và cách dừng. Bắt trước một lần tái hiện hữu hạn, lưu timestamp/drop và đọc lại offline. Không dùng capture không giới hạn như điểm khởi đầu mặc định.

### Đáp án 2

Chưa thể kết luận ứng dụng không gửi. Packet tới loopback cùng namespace không buộc đi qua NIC LAN.

Lab chọnlo của namespace đúng. Với nhiều namespace, phải biết process ở đâu và loopback nào thuộc phạm vi đó;127.0.0.1 không mặc nhiên nối hai namespace. Không đổi routing chỉ để packet xuất hiện ở điểm bắt đã chọn sai.

### Đáp án 3

Any chỉ là phạm vi interface mà cơ chế/namespace hiện tại nhìn thấy, không mở mọi namespace hoặc mọi switch port. Promiscuous không buộc switch gửi các frame vốn không tới port capture.

Cooked header có cấu trúc khác Ethernet; packet có thể được nhìn ở nhiều chặng/interface. Cần giữ link type/interface/direction và phân biệt bản quan sát với packet duy nhất trên đường để tránh đếm trùng hoặc đọc sai MAC.

### Đáp án 4

Capture filter: `tcp port 49155`. Display filter: `tcp.port == 49155`.

Packet không khớp capture filter không có trong tập dữ liệu của lần bắt đó. Display filter chỉ chọn view; clear có thể hiện lại packet đã có, không xóa gốc.

Byte bị snaplen cắt không thể lấy lại bằng filter. Với Boolean field, sự có mặt của field khác giá trị của nó; dùng so sánh bằng 1 khi cần chọn SYN được đặt.

### Đáp án 5

Phản hồi có destination là source port client, không phải49155, nên filter một chiều có thể bỏ nó.

`tcp port 49155` phù hợp cho cả source hoặc destination port của lab. Nó chưa tự lấy ARP/ND hoặc ICMP error không khớp TCP; khi cần các dữ liệu đó phải xây filter có phạm vi phù hợp và nêu rõ việc mở rộng.

Không suy từ file một chiều rằng server thật không gửi phản hồi.

### Đáp án 6

Không.80 là số packet khớp cần xử lý, không phải số giây. Nếu chưa đủ count, công cụ có thể chờ tới khi được dừng.

Thêm giới hạn thời gian hoặc điều kiện dừng có kiểm soát. Với traffic lớn, cùng45 giây có thể sinh file lớn; vẫn cần filter, snaplen phù hợp, count/storage budget hoặc cơ chế rotation được hiểu rõ.

### Đáp án 7

Output mô tả văn bản không chứa cấu trúc packet savefile chỉ nhờ có đuôi.pcap. `-w` dùng ghi capture data; `-r` đọc file capture.

Binary stdout có thể làm rối terminal và không phải văn bản để pipe qua grep/sed. Lab redirect trực tiếp vào file mới do user tạo trong thư mục quyền hạn chế, rồi đọc bằng công cụ hiểu định dạng.

### Đáp án 8

ACK 21 là vị trí byte tiếp theo được chờ trong mô hình sequence đã cho, không phải21 packet. SYN đã chiếm một vị trí sequence;20 byte từ seq 1 đưa vị trí tiếp theo tới 21.

TCP ACK chưa chứng minh nghiệp vụ. Receiver lab in đúng marker là chứng cứ bổ sung ở chương trình thử. PSH không tạo ranh giới message tuyệt đối; TCP vẫn là byte stream và có thể chia/ghép dữ liệu khác các lần write/read ứng dụng.

### Đáp án 9

Một kết luận phù hợp: tại điểm bắt client và cửa sổ/filter đã nêu, quan sát SYN lặp lại nhưng chưa quan sát phản hồi TCP tương ứng.

Cần xem target/source/family, route/return path, policy/drop, trạng thái server/listener, capture drop, timing và ICMP chưa bắt. Capture ở điểm khác hoặc log phù hợp có thể thu hẹp. Không đủ dữ kiện gán cho duy nhất một firewall cụ thể.

### Đáp án 10

Không.50 là drop do capture mechanism báo trong điều kiện đó, không phải đếm loss trên đường truyền mạng. Drop 0 cũng không chứng minh mạng không mất packet hoặc không có phần traffic bị filter/điểm bắt bỏ qua.

Khi phân tích retransmission, ghi capture có thể thiếu, thời điểm bắt, một/hai chiều, filter và snaplen. Đối chiếu sequence/ACK và điểm khác trước kết luận root cause. Không cộng raw counters khác ngữ nghĩa như cùng một tổng.

### Đáp án 11

Chưa đủ. Analyzer suy nhãn theo các packet trong file; bắt giữa phiên, thiếu một chiều, drop hoặc thứ tự/duplicate có thể làm bức tranh khác thực tế trên dây.

Checksum outgoing có thể chịu tác động offload trước NIC; packet lớn có thể liên quan segmentation/coalescing. Không tự bỏ qua lỗi, nhưng cần đối chiếu điểm bắt/chiều/offload và dữ liệu khác. Không tắt offload production chỉ để hết cảnh báo khi chưa có kế hoạch.

### Đáp án 12

Không. Stream index là số phân loại trong quá trình phân tích capture, không phải ID toàn cục và không phải trường TCP. Stream0 của hai file không tự là cùng phiên.

Frame number dùng định vị trong file, không đánh lại chỉ theo tập đang hiện sau filter. Cần cùng file, frame numbers, timestamp/timezone, tuple/family, stream index trong file đó, filter và context capture để đối chiếu.

### Đáp án 13

Không. TLS có thể hoạt động đúng nhưng payload được mã hóa;443 cũng chưa tự xác thực protocol. Không có port 53 có thể do cache, DNS mã hóa, stub hoặc capture sai chặng/filter.

Private key không tự cung cấp bí mật phiên của mọi cơ chế, đặc biệt các phiên có forward secrecy. Bài không cần private key/session secret thật. Nếu có thiết kế debug key log riêng trong môi trường được phép, nó là một phạm vi và tài sản nhạy cảm khác.

### Đáp án 14

Mở file bằng Wireshark với user thường có quyền đọc file. Quyền live capture là quyền khác; đọc offline không đòi chạy toàn GUI với root.

Không upload pcap ra ngoài khi chưa có phạm vi/quy trình cho phép. File có thể chứa payload/metadata nhạy cảm. Display filter hoặc ẩn cột không xóa dữ liệu gốc; muốn trích xuất cần tạo bản mới có phạm vi và kiểm tra chính bản đó, đồng thời quản lý cả file gốc.

### Đáp án 15

Có thể xác nhận file đọc được, handshake của phiên đã chọn được quan sát nếu capture có đủ, marker có trong stream và receiver thử đã hiện đúng marker.

Chưa kiểm chứng LAN, Internet, firewall ngoài máy, TLS, DNS, throughput/latency production, nhiều client hoặc persistence của một dịch vụ. Nếu capture bắt sau connect, không báo đã quan sát handshake từ file đó; chỉ ghi phần phiên hiện có.

Không dùng báo cáo mẫu như kết quả đã chạy nếu người học chỉ đọc hướng dẫn.

### Đáp án 16

Một báo cáo phù hợp:

~~~text
Phân tích dữ liệu ca thử lo trong VM, thời gian12:03:10–12:03:20.
Endpoint là TCP IPv4 127.0.0.1:49155.
Ss ngay trước phép thử không ghi listener tại endpoint này.
Capture quan sát SYN và RST+ACK tương ứng; client nc báo Connection refused.
Các dữ kiện phù hợp ca local không có listener và có từ chối chủ động.
Ca không dùng workload thật, không kiểm chứng dịch vụ nghiệp vụ.
Không kết luận về LAN, Internet hoặc một service production từ dữ liệu này.
~~~

Trong vận hành thật, cần giữ thêm namespace, thời điểm, filter/capture quality và khả năng policy/endpoint thay đổi. Kết luận chỉ mở rộng khi có chứng cứ tương ứng.

## 16. Mẫu báo cáo capture có thể đối chiếu

~~~text
Mục tiêu:
  Hiện tượng, endpoint, family, giao thức, nguồn thử và kết quả mong đợi.

Điểm bắt:
  Host/VM/namespace, interface, link type.
  Trước/sau VPN/NAT/proxy theo kiến trúc.

Điều kiện thu thập:
  Timestamp/timezone, thời gian bắt đầu/kết thúc.
  Capture filter, snaplen, count/time/storage budget.
  Công cụ/phiên bản, cách dừng và thống kê drop.

Dữ liệu:
  File/path được quản lý, đọc offline có thành công không.
  Số packet, phần đầu/cuối phiên có trong file không.
  Dữ liệu bị cắt/thiếu hoặc phạm vi không bao phủ.

Phân tích:
  Display filter, stream index trong file, frame numbers.
  Tuple/chiều/flags/seq-ack hoặc query-response liên quan.
  Timeline đối chiếu log/receiver/application.

Kết luận:
  Điều trực tiếp quan sát.
  Giả thuyết được hỗ trợ và phần chưa đủ chứng cứ.
  Điểm cần đo tiếp hoặc thay đổi có chủ đích.

Kết thúc:
  Các tiến trình capture/listener thử đã dừng.
  Nơi lưu/quyền/retention của file.
~~~

Một báo cáo tốt viết “tại điểm X, trong cửa sổ T, chưa quan sát phản hồi phù hợp” khi đó là chứng cứ có được. Nó không biến một khoảng trống, một dòng đỏ hoặc một nhãn retransmission thành bản đồ chính xác của mọi lỗi mạng.

Bắt đúng phạm vi, giữ chất lượng dữ liệu và nối packet với log/ứng dụng sẽ giúp tcpdump và Wireshark trở thành công cụ chẩn đoán có thể kiểm chứng.
