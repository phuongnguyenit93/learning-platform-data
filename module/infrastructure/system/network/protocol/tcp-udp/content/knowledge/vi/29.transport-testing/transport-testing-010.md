# Lưu cấu hình, PCAP, số đo và cách tái hiện

Một kết quả kiểm thử TCP/UDP chỉ hữu ích lâu dài khi người khác có thể hiểu điều kiện đã tạo ra nó và chạy lại phép thử trong môi trường tương đương. Con số “TCP đạt 700 Mb/s” hoặc “UDP mất 2% packet” chưa đủ để so sánh nếu thiếu địa chỉ và chiều truyền, RTT, MTU, số luồng, kích thước payload, thời lượng, cấu hình endpoint, phiên bản công cụ và bằng chứng thu thập.

Hãy lưu mỗi lần chạy thành một **test run có định danh**, gồm manifest mô tả môi trường, lệnh/script thực thi, PCAP nếu cần, metrics, log, kết quả và checksum của artifact. Giữ bản gốc bất biến; nếu cần che dữ liệu nhạy cảm, tạo bản đã xử lý riêng và ghi lại thao tác đã thực hiện. Khi tái hiện, thay đổi từng yếu tố một và so sánh cùng loại số đo trong cùng khoảng thời gian.

Mục tiêu là giữ đủ ngữ cảnh để trả lời ba câu hỏi: đã chạy chính xác điều gì, kết quả được đo ở đâu và bằng cách nào, và một người khác cần làm gì để kiểm tra lại kết quả đó.

## 1. Một test run cần những gì?

Một bộ bằng chứng tối thiểu cho kiểm thử truyền tải nên có:

| Thành phần | Nội dung cần lưu | Dùng để trả lời |
|---|---|---|
| Test manifest | ID, thời gian, mục tiêu, endpoint, chiều truyền, protocol, workload, cấu hình | Phép thử nào đã chạy? |
| Environment snapshot | OS/kernel, NIC/driver, link speed, MTU, route, CPU/memory, proxy/VPN | Điều kiện môi trường là gì? |
| Tool and command | Phiên bản công cụ, command line, script, exit code | Đã chạy bằng cách nào? |
| PCAP/PCAPNG | Capture tại client/server/gateway, interface và filter | Packet nào được quan sát tại điểm bắt? |
| Metrics | Throughput/goodput, RTT, loss, jitter, retransmission, CPU, queue | Kết quả định lượng là gì? |
| Logs | Tool stdout/stderr, service log, firewall/NAT log liên quan | Có lỗi hoặc thay đổi nào trong lúc chạy? |
| Analysis | Kết luận, giới hạn, giả thuyết chưa xác minh | Kết quả có ý nghĩa gì? |
| Checksums | SHA-256 của artifact | File có bị thay đổi sau khi thu thập không? |

Nếu phép thử chỉ cần xác nhận một lỗi đơn giản, có thể không cần PCAP. Nếu đang điều tra packet loss, handshake, retransmission hoặc NAT, capture ở các điểm liên quan thường là bằng chứng quan trọng. Ghi rõ lý do không thu capture nếu nó bị bỏ qua.

## 2. Định danh và cấu trúc thư mục cho mỗi lần chạy

Mỗi lần chạy nên có ID duy nhất, dễ tham chiếu trong ticket, báo cáo và tên file. Có thể kết hợp tên bài test, ngày giờ UTC và số lần lặp:

```text
tcp-throughput-20261211T091500Z-run03/
  manifest.yaml
  README.md
  commands/
    client.sh
    server.sh
  environment/
    client.txt
    server.txt
    route-client.txt
    route-server.txt
  captures/
    client.pcap
    server.pcap
    gateway-wan.pcap
    gateway-lan.pcap
  metrics/
    iperf3-tcp.json
    interface-before.txt
    interface-after.txt
    socket-state.txt
    application-metrics.csv
  logs/
    client.stdout.txt
    client.stderr.txt
    server.log
  analysis/
    findings.md
    checksums.sha256
```

Không bắt buộc dùng đúng cấu trúc này. Điều quan trọng là một test run có một thư mục riêng, file names có ý nghĩa và mọi artifact trong báo cáo đều trỏ đến đúng run ID.

Không dùng tên file chung như `final.pcap` hoặc `latest.json` nếu chúng có thể bị ghi đè. Nếu cần bản mới, tạo run ID mới hoặc tên revision rõ ràng.

## 3. Viết manifest mô tả phép thử

Manifest là bản ghi có cấu trúc về điều kiện chạy. Nên dùng YAML/JSON/TOML hoặc định dạng máy đọc được khác để có thể so sánh giữa các lần chạy.

Ví dụ manifest:

```yaml
test_run:
  id: tcp-throughput-20261211T091500Z-run03
  title: TCP single-stream throughput baseline
  started_at_utc: "2026-12-11T09:15:00Z"
  operator: network-test-team
  purpose: "Compare TCP throughput before and after route change"

endpoints:
  client:
    hostname: client-lab-01
    os: "Linux 6.x"
    interface: eth0
    address: "192.0.2.10"
  server:
    hostname: server-lab-01
    os: "Linux 6.x"
    interface: eth0
    address: "192.0.2.20"

transport:
  protocol: TCP
  destination_port: 5201
  direction: client-to-server
  streams: 1
  duration_seconds: 30
  warmup_seconds: 3
  payload_or_buffer: "iperf3 default"

path:
  client_mtu: 1500
  server_mtu: 1500
  vpn: false
  proxy: false
  nat_or_firewall: "lab gateway gw-01"

measurement:
  primary_metric: receiver_throughput
  additional_metrics:
    - rtt
    - retransmissions
    - cpu_utilization
  capture_points:
    - client:eth0
    - server:eth0

tools:
  iperf3: "version recorded in environment files"
  tcpdump: "version recorded in environment files"

artifacts:
  capture_files:
    - captures/client.pcap
    - captures/server.pcap
  result_files:
    - metrics/iperf3-tcp.json
```

Các địa chỉ trong ví dụ thuộc dải tài liệu dành cho minh họa; thay bằng endpoint thực của lab. Không lưu password, private key, token hoặc secret vào manifest. Nếu cần tham chiếu credential, ghi tên secret manager/key reference và quyền truy cập riêng theo policy.

Manifest phải mô tả đúng những gì thực sự chạy. Nếu một trường không được đo, ghi `not-collected` hoặc bỏ trường theo schema đã thống nhất; không điền số ước đoán.

## 4. Chụp lại cấu hình môi trường

Hiệu năng TCP/UDP phụ thuộc vào cả hai endpoint và đường đi. Ghi cấu hình trước khi chạy, đặc biệt khi so sánh trước/sau thay đổi.

### Thông tin endpoint

- Hostname/role và hệ điều hành.
- Kernel version hoặc Windows build.
- CPU model, số core, RAM và mức tải nền.
- NIC/interface, driver, firmware và link speed/duplex.
- MTU, VLAN, bonding/teaming và virtual interface.
- IP address, subnet, default gateway và route liên quan.
- VPN, tunnel, proxy, NAT, firewall hoặc load balancer đi qua.
- TCP congestion control, socket buffer/autotuning và offload nếu có liên quan.

### Linux: snapshot chỉ đọc

```bash
date -u
uname -a
ip -br address
ip route
ip -s link
ethtool eth0
ethtool -i eth0
ss -s
nstat -az
```

Thay `eth0` bằng interface thực tế. Một số lệnh có thể cần quyền cao hơn hoặc package tương ứng. Lưu output nguyên bản cùng thời điểm thu thập; ghi rõ lệnh nào không chạy được và lý do.

### Windows: snapshot chỉ đọc

```powershell
(Get-Date).ToUniversalTime()
Get-ComputerInfo
Get-NetIPConfiguration
Get-NetRoute
Get-NetAdapter |
  Format-List Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterStatistics
Get-NetTCPSetting
```

Các trường khả dụng phụ thuộc phiên bản Windows và quyền hiện tại. Nếu một cmdlet không tồn tại hoặc không trả trường mong muốn, ghi lại thay vì suy diễn.

### Ghi nhận trạng thái đường truyền

Đo RTT nền và ghi route ở cả hai đầu. Nếu có nhiều đường đi hoặc policy routing, lưu cả route được chọn cho endpoint cụ thể. Ghi MTU trên interface và tunnel; MTU của hai endpoint giống nhau không bảo đảm Path MTU trên toàn tuyến cũng giống.

Ghi trạng thái trước và sau bài test để thấy counter delta. Một bộ đếm tổng tích lũy không cho biết lượng traffic riêng của test nếu có cross-traffic trong cùng thời gian.

## 5. Lưu command line và script có thể chạy lại

Lưu nguyên command line thực tế, working directory, phiên bản công cụ, biến môi trường không nhạy cảm, exit code và thời gian bắt đầu/kết thúc. Nếu dùng script, lưu chính script đã chạy; không chỉ lưu một đoạn lệnh được viết lại sau sự cố.

Ví dụ lệnh TCP với iperf3:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -J \
  > metrics/iperf3-tcp.json
```

Đo chiều ngược lại:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R -J \
  > metrics/iperf3-tcp-reverse.json
```

Đo bốn stream song song:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4 -J \
  > metrics/iperf3-tcp-p4.json
```

Ví dụ UDP:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -J \
  > metrics/iperf3-udp.json
```

Ghi rõ `-b` là offered bitrate phía sender; so sánh với receive rate, loss và jitter báo ở receiver. Với TCP, ghi số stream, duration, warm-up, chiều truyền và kết quả receiver. Không trộn kết quả một stream với bốn stream thành một chỉ số duy nhất.

### Lưu stdout, stderr và exit code

Khi chạy script, lưu stdout và stderr riêng nếu công cụ hỗ trợ. Exit code khác zero cần được ghi lại và giải thích; file JSON được tạo không có nghĩa phép thử đã hoàn tất thành công.

Một wrapper shell có thể ghi thời điểm và exit code:

```bash
#!/usr/bin/env bash
set -u

date -u +"start=%Y-%m-%dT%H:%M:%SZ"
iperf3 -c 192.0.2.20 -t 30 -O 3 -J \
  > metrics/iperf3-tcp.json \
  2> logs/iperf3-tcp.stderr.txt
result=$?
printf 'exit_code=%s\n' "$result"
date -u +"end=%Y-%m-%dT%H:%M:%SZ"
exit "$result"
```

Script là ví dụ cho Bash; môi trường PowerShell/Windows cần wrapper tương ứng. Không đưa secret vào command line vì process list, shell history hoặc log có thể làm lộ giá trị đó.

## 6. Thu PCAP/PCAPNG đúng điểm và đúng thời gian

PCAP/PCAPNG là bằng chứng packet tại một capture point. tcpdump thường ghi định dạng PCAP cổ điển; Wireshark/Npcap và một số công cụ khác có thể ghi PCAPNG. Luôn ghi:

- Host và interface.
- Capture bắt đầu/kết thúc lúc nào, theo timezone nào.
- Capture filter và snap length.
- Công cụ/phiên bản và capture drop counters.
- Capture point nằm trước/sau NAT, firewall, proxy hay tunnel.
- Có offload hoặc SPAN/mirror port nào ảnh hưởng quan sát không.

### Capture bằng tcpdump

Ví dụ bắt TCP, UDP và ICMP trên interface lab:

```bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  -w captures/endpoint.pcap \
  '(tcp or udp or icmp or icmp6)'
```

Filter này khá rộng và có thể tạo file lớn. Trong lab có thể giới hạn host/port để giảm dung lượng, nhưng khi điều tra PMTUD hoặc lỗi đường đi, đừng vô tình loại ICMP error do router gửi từ địa chỉ khác endpoint.

Sau khi dừng capture, lưu phần thống kê cuối phiên của tcpdump, đặc biệt số packet bị drop bởi kernel. Nếu capture process bị kill đột ngột, file có thể thiếu phần cuối hoặc không được flush đầy đủ.

### Capture có rotation

Với test dài, có thể xoay file theo thời gian hoặc kích thước để tránh một file duy nhất quá lớn. Ví dụ tcpdump hỗ trợ rotation theo thời gian:

```bash
sudo tcpdump -i eth0 -nn -s 0 \
  -G 300 -W 12 \
  -w 'captures/trace-%Y%m%d-%H%M%S.pcap' \
  '(tcp or udp or icmp or icmp6)'
```

Ở ví dụ này, file được xoay theo chu kỳ 5 phút với số file giới hạn theo tùy chọn `-W`. Hành vi rotation cụ thể phụ thuộc phiên bản tcpdump/libpcap; xác nhận danh sách file thực tế sau khi chạy. Đảm bảo thời gian test không dài hơn retention vòng lặp nếu cần giữ toàn bộ trace.

### Nên capture ở những điểm nào?

| Điểm | Mục tiêu |
|---|---|
| Client NIC | Xác nhận packet được quan sát ở phía gửi/nhận client |
| Server NIC | Xác nhận packet đến endpoint và phản hồi được phát |
| Gateway WAN | Quan sát tuple trước/sau NAT theo vị trí bắt |
| Gateway LAN | Xác nhận packet được forward sau firewall/DNAT |
| Proxy ingress/egress | Phân biệt connection client-proxy với proxy-backend |

Không phải test nào cũng cần capture mọi điểm. Chọn điểm theo giả thuyết đang kiểm tra và ghi rõ điểm nào không có dữ liệu.

## 7. Lưu metrics cùng thời gian với PCAP

Metrics nên dùng cùng time window với capture. Tối thiểu ghi:

- TCP throughput ở receiver và số stream.
- UDP offered bitrate, receive bitrate, datagram loss và jitter.
- RTT p50/p95 hoặc min/median/max tùy công cụ.
- TCP retransmission, RTO, `cwnd`, `rwnd`/zero-window nếu quan sát được.
- Interface RX/TX bytes, packets, errors và drops.
- CPU, memory, disk I/O và process/thread count ở hai endpoint.
- Application goodput hoặc số operation hoàn tất.
- Queue depth, socket `Recv-Q`/`Send-Q` và worker queue nếu liên quan.

### Ghi counter trước/sau

Đọc interface counters ngay trước và sau phép thử để tính delta. Ví dụ trên Linux:

```bash
ip -s link show dev eth0 > metrics/interface-before.txt
# Run the transport test here
ip -s link show dev eth0 > metrics/interface-after.txt
```

Counter delta vẫn có thể bao gồm traffic khác trên cùng interface. Nếu cần tách riêng test flow, dùng flow telemetry, socket counters hoặc capture lọc theo endpoint/port.

### Tách throughput và goodput

Ghi rõ số đo thuộc lớp nào:

- Interface/link throughput: byte/bit qua điểm interface theo định nghĩa counter.
- IP/transport throughput: byte tại lớp IP/TCP/UDP.
- Application goodput: payload mới và hợp lệ mà receiver application thực sự chấp nhận.

Không gọi mọi con số Mb/s là goodput. Nếu ứng dụng có message ID, loại duplicate và message lỗi trước khi tính payload hữu ích.

## 8. Đồng bộ thời gian và tương quan artifact

Khi ghép capture ở nhiều máy, timestamp phải có thể so sánh. Dùng NTP hoặc PTP theo độ chính xác yêu cầu và ghi trạng thái đồng bộ clock. NTP đủ cho nhiều bài test thông thường nhưng có thể không đủ cho đo one-way latency rất nhỏ; khi cần chính xác cao, dùng hardware timestamp/PTP phù hợp.

Ghi timestamp UTC theo ISO 8601 trong manifest, đồng thời giữ monotonic duration trong script để đo thời gian trôi qua tại một host. Wall clock có thể được điều chỉnh; monotonic clock phù hợp hơn cho timeout và duration nội bộ.

Để liên kết log với PCAP:

- Dùng test run ID giống nhau trong mọi file và log.
- Ghi request ID/message ID ở tầng ứng dụng nếu protocol cho phép.
- Ghi timestamp bắt đầu/kết thúc mỗi lượt test.
- Lưu port và endpoint thực tế; port nguồn có thể thay đổi giữa các lần chạy.
- Ghi mapping NAT/conntrack hoặc proxy request ID khi tuple bị thay đổi.

Nếu clock giữa hai máy lệch, ghi offset ước lượng và độ bất định. Không tính one-way latency bằng cách trừ timestamp của hai host chưa được đồng bộ phù hợp.

## 9. Kiểm tra artifact và tạo checksum

Sau khi thu thập, tạo checksum để phát hiện file bị thay đổi khi copy, upload hoặc lưu trữ.

Linux:

```bash
sha256sum manifest.yaml captures/* metrics/* logs/* \
  > analysis/checksums.sha256
```

Windows PowerShell:

```powershell
Get-ChildItem manifest.yaml, captures, metrics, logs -File -Recurse |
  Get-FileHash -Algorithm SHA256 |
  Format-Table Path, Hash -AutoSize
```

Lưu output checksum trong thư mục analysis hoặc file manifest. Nếu sau đó tạo bản đã ẩn danh, hãy tạo checksum riêng cho bản đã xử lý và giữ liên hệ với artifact gốc theo policy. Checksum chứng minh file hiện tại khớp với digest đã ghi; nó không chứng minh nội dung capture là đầy đủ hoặc phép đo đúng.

Sau khi kết thúc test:

1. Kiểm tra mọi file được liệt kê trong manifest có tồn tại và kích thước hợp lý.
2. Mở thử PCAP/PCAPNG bằng Wireshark hoặc tshark.
3. Xác nhận capture có packet trong khoảng thời gian test.
4. Kiểm tra capture drop counters và file có bị truncate không.
5. Xác nhận JSON/CSV parse được và có kết quả cuối.
6. Tạo checksum sau khi artifact đã hoàn tất.
7. Ghi artifact bị thiếu hoặc hỏng; không âm thầm bỏ qua.

## 10. Bảo vệ dữ liệu nhạy cảm trong PCAP và log

Packet capture có thể chứa:

- Cookie, authorization header, API token hoặc dữ liệu đăng nhập.
- Payload nghiệp vụ, dữ liệu cá nhân và nội dung file.
- DNS query, hostname nội bộ, địa chỉ IP và topology.
- TLS/QUIC metadata, timing và kích thước traffic.
- Nội dung không mã hóa của giao thức legacy.

Trước khi capture, xác định mục đích, phạm vi, người có quyền truy cập, nơi lưu trữ và thời hạn retention. Chỉ thu những interface/endpoint/time window cần thiết. Hạn chế quyền đọc file, mã hóa nơi lưu trữ/truyền tải nếu policy yêu cầu và xóa theo retention đã phê duyệt.

### Ẩn danh hóa mà vẫn giữ khả năng phân tích

Không chỉnh sửa bản PCAP gốc. Nếu cần chia sẻ, tạo sanitized copy và ghi:

- Công cụ/phiên bản dùng để xử lý.
- Trường đã thay đổi: IP, port, payload, hostname hoặc header.
- Quy tắc ánh xạ nhất quán để cùng endpoint vẫn có cùng pseudonym trong một bộ trace.
- Trường nào bị loại hoặc truncate.
- Tác động có thể có đến checksum, protocol validation và khả năng ghép flow.

Thay đổi địa chỉ/port hoặc payload có thể làm mất tính nhất quán checksum, phá tương quan NAT hoặc khiến trace không còn tái phát đúng. Vì vậy, bản đã ẩn danh phù hợp chia sẻ phân tích ở mức được phép, nhưng không phải lúc nào cũng phù hợp làm input để replay nguyên trạng. Giữ mapping key riêng, hạn chế quyền truy cập và không đưa secret vào báo cáo.

## 11. Viết hướng dẫn tái hiện (reproduction steps)

Một người khác cần có thể chạy lại phép thử mà không phải đoán. README của test run nên có:

1. Mục đích và triệu chứng cần tái hiện.
2. Sơ đồ endpoint và chiều truyền.
3. Điều kiện tiên quyết: quyền, package, service, route và firewall policy.
4. Phiên bản công cụ và hệ điều hành.
5. Cấu hình cần thiết trước khi chạy.
6. Lệnh server và client theo đúng thứ tự.
7. Thời lượng, warm-up, số lần lặp và khoảng nghỉ.
8. Artifact được tạo ở đâu.
9. Kết quả kỳ vọng và ngưỡng chấp nhận.
10. Cách cleanup an toàn và khôi phục cấu hình nếu test thay đổi môi trường.

Ví dụ hướng dẫn ngắn:

```text
1. Trên server 192.0.2.20, chạy: iperf3 -s
2. Trên client 192.0.2.10, bắt capture trên eth0.
3. Chạy TCP một stream trong 30 giây, bỏ qua 3 giây warm-up.
4. Lưu JSON output vào metrics/iperf3-tcp.json.
5. Lưu capture và capture-drop counters.
6. Lặp lại 5 lần, mỗi lần tạo một run ID riêng.
7. Tính median receiver throughput và báo p5/p95 nếu có đủ mẫu.
8. So sánh RTT, retransmission, CPU và interface drops giữa các run.
```

Thay địa chỉ minh họa bằng địa chỉ lab đã được xác nhận. Không chạy bài test trên hệ thống production hoặc mạng không được phép nếu nó tạo tải đáng kể.

## 12. Tái hiện có kiểm soát: thay đổi một yếu tố mỗi lần

Khi muốn kiểm tra giả thuyết, giữ nguyên các điều kiện còn lại và thay đổi một biến:

| Giả thuyết | Biến cần thay đổi | Số đo cần theo dõi |
|---|---|---|
| Một TCP flow bị giới hạn per-flow | So sánh 1 stream và nhiều stream | Receiver throughput, `cwnd`, RTT |
| RTT ảnh hưởng throughput | Dùng hai endpoint/route có RTT khác nhưng cùng capacity đã biết | BDP, throughput, latency |
| Receiver đọc chậm | So sánh workload receiver bình thường với consumer tối giản trong lab | `rwnd`, zero window, Recv-Q, CPU |
| Packet loss làm giảm tốc độ | Tạo loss có kiểm soát trong lab được phép | Retransmission, RTO, `cwnd`, throughput |
| MTU/PMTUD có vấn đề | So sánh kích thước payload/MTU trong môi trường lab | Packet size, ICMP, retransmission, completion |
| UDP sender vượt khả năng receiver | Tăng offered bitrate theo từng nấc | Receive rate, loss, jitter, CPU |

Ghi rõ giá trị baseline, giá trị mới và thời điểm thay đổi. Không đồng thời đổi MTU, congestion control, socket buffer và số stream rồi kết luận yếu tố nào đã cải thiện kết quả.

Nếu cần mô phỏng loss/delay, chỉ thực hiện trong lab hoặc môi trường đã được cho phép, có giới hạn tải và quy trình khôi phục. Ghi chính xác cấu hình mô phỏng, interface/queue áp dụng và cách xóa sau test.

## 13. Số lần lặp và cách báo cáo kết quả

Một lần chạy có thể bị ảnh hưởng bởi cross-traffic, CPU scheduling, cache, warm-up, thermal throttling hoặc trạng thái mạng tức thời. Với benchmark định lượng, chạy nhiều lần dưới cùng điều kiện.

Báo cáo nên có:

- Số lần chạy hợp lệ và lý do loại run lỗi.
- Median throughput/goodput.
- Min/max hoặc percentile phù hợp với số mẫu.
- RTT và loss/retransmission đi kèm.
- Chiều truyền và số stream.
- Điều kiện môi trường có thay đổi hay không.
- Khoảng tin cậy/độ biến thiên nếu phương pháp thống kê phù hợp.

Không chỉ chọn lần chạy cao nhất. Nếu một run có capture drop, tool error hoặc CPU saturation ngoài dự kiến, đánh dấu run đó và giải thích cách xử lý; không xóa artifact khiến người đọc không thể kiểm tra.

## 14. Phân tích PCAP và metrics sau khi chạy

Giữ nguyên artifact gốc, tạo output phân tích ở thư mục riêng.

Một số lệnh tshark:

```bash
# Thống kê packet theo khoảng một giây
tshark -r captures/client.pcap -q -z io,stat,1

# Liệt kê TCP retransmission được Wireshark nhận diện
tshark -r captures/client.pcap \
  -Y 'tcp.analysis.retransmission' \
  -T fields -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq -e tcp.ack

# Xuất thống kê conversation
tshark -r captures/client.pcap -q -z conv,tcp
```

Các nhãn phân tích TCP là heuristic dựa trên capture hiện có. Nếu capture bị mất packet hoặc chỉ bắt một phía, kết quả cần được diễn giải thận trọng và đối chiếu trace phía đối diện.

Ghi lại phiên bản tshark/Wireshark và command line đã dùng. Nếu lọc ra một file PCAP mới, ghi rõ filter và giữ file gốc.

## 15. Viết findings có thể kiểm chứng

Phần findings nên phân biệt ba mức:

- **Quan sát:** dữ liệu trực tiếp trong artifact, ví dụ “client capture ghi nhận ba SYN trong 5 giây; không ghi nhận SYN-ACK”.
- **Suy luận:** giải thích phù hợp nhưng chưa chứng minh, ví dụ “có thể response bị drop trên return path hoặc không đến điểm capture”.
- **Nguyên nhân đã xác minh:** có bằng chứng ở ranh giới liên quan, ví dụ “gateway WAN nhận SYN, firewall counter tăng đúng rule drop, không có packet ở LAN egress trong cùng test run”.

Mỗi kết luận quan trọng nên tham chiếu:

- Run ID.
- Tên artifact.
- Timestamp hoặc packet number/stream ID.
- Metric và time window.
- Lệnh/phiên bản công cụ tạo kết quả.
- Giới hạn quan sát và dữ liệu còn thiếu.

Tránh viết “mạng bị lỗi” nếu bằng chứng chỉ cho thấy một client không nhận response. Nêu đúng vị trí và phạm vi đã kiểm chứng.

## 16. Checklist trước khi đóng một test run

### Trước khi chạy

- [ ] Có run ID duy nhất và mục tiêu rõ ràng.
- [ ] Manifest ghi endpoint, chiều, protocol, workload và measurement boundary.
- [ ] Đã ghi OS/kernel, NIC/driver, link speed, MTU, route và middlebox.
- [ ] Đã lưu phiên bản tool và command/script.
- [ ] Đã xác định metrics chính và time window.
- [ ] Đã chọn capture point, filter, snap length và retention.
- [ ] Đã xác định dữ liệu nhạy cảm và quyền truy cập artifact.

### Trong khi chạy

- [ ] Ghi start/end timestamp UTC.
- [ ] Lưu stdout, stderr và exit code.
- [ ] Capture đúng interface và theo dõi capture drops.
- [ ] Thu metrics cùng khoảng thời gian.
- [ ] Ghi nhận cross-traffic, CPU saturation hoặc thay đổi môi trường.
- [ ] Không thay nhiều biến cấu hình cùng lúc.

### Sau khi chạy

- [ ] Kiểm tra PCAP mở được và bao phủ thời gian test.
- [ ] Kiểm tra capture drop, interface drops và file truncation.
- [ ] Xác nhận JSON/CSV/log đầy đủ và tool exit code hợp lệ.
- [ ] Tạo SHA-256 checksum cho artifact.
- [ ] Viết findings phân biệt observation, inference và verified cause.
- [ ] Ghi rõ cách tái hiện, expected result và cleanup.
- [ ] Lưu bản gốc bất biến; tạo bản sanitized riêng nếu cần chia sẻ.

## 17. Mẫu README cho một lần kiểm thử

Có thể dùng mẫu sau trong thư mục run:

```markdown
# Test run: <RUN_ID>

## Mục tiêu
<Câu hỏi hoặc triệu chứng cần kiểm tra>

## Topology và endpoint
- Client:
- Server:
- Gateway/NAT/proxy:
- Direction:
- Protocol/port:

## Điều kiện môi trường
- OS/kernel:
- NIC/driver/link speed:
- MTU/route:
- RTT baseline:
- Cross-traffic:

## Cách chạy
1. <Lệnh khởi động server>
2. <Lệnh capture>
3. <Lệnh chạy client>
4. <Số lần lặp và warm-up>

## Metrics
- Primary:
- Secondary:
- Measurement point:
- Time window:

## Artifacts
- Manifest:
- PCAP:
- Tool output:
- Environment snapshots:
- Checksums:

## Kết quả
<Số đo, đơn vị, số lần chạy, median/percentile>

## Findings
- Observed:
- Inferred:
- Verified:
- Limitations:

## Reproduction and cleanup
<Các bước tái hiện và khôi phục môi trường>
```

Mẫu này giúp người đọc nhanh chóng tìm ra mục tiêu, điều kiện, artifact và cách lặp lại. Bổ sung trường theo nhu cầu nhưng không bỏ các thông tin ảnh hưởng đến khả năng so sánh.

## 18. Những hiểu lầm cần tránh

**“Chỉ cần lưu PCAP là đủ để tái hiện.”** Không đúng. PCAP không ghi đầy đủ cấu hình endpoint, workload, tool version, route, application state hoặc cross-traffic.

**“iperf3 JSON tự giải thích được kết quả.”** Không đúng. Cần biết chiều truyền, số stream, duration, warm-up, phiên bản, endpoint và các điều kiện môi trường.

**“Checksum chứng minh capture đầy đủ và chính xác.”** Không đúng. SHA-256 chỉ giúp phát hiện file thay đổi so với digest đã ghi; nó không chứng minh capture không bị drop hoặc điểm bắt đúng.

**“Có thể ghép hai PCAP chỉ bằng timestamp.”** Không đúng nếu clock lệch hoặc packet đi qua NAT/proxy làm thay đổi tuple. Cần đồng bộ clock, sequence/ACK, mapping và ID ứng dụng.

**“Ẩn danh hóa địa chỉ không ảnh hưởng phân tích.”** Không luôn đúng. Thay IP/port có thể phá tương quan flow, checksum hoặc NAT mapping; cần ghi rõ phép biến đổi và giữ bản gốc theo policy.

**“Một lần benchmark cao nhất là kết quả đại diện.”** Không đúng. Cần lặp lại, báo median/độ biến thiên và giải thích run bị loại.

**“Không có PCAP nghĩa là không có bằng chứng.”** Không đúng. Metrics, socket counters, application logs và interface counters cũng có giá trị; cần ghi rõ giới hạn khi thiếu capture.

## 19. Quy trình tái hiện sự cố từ một báo cáo cũ

Khi nhận một báo cáo có PCAP và metrics, thực hiện theo trình tự:

1. Đọc manifest và xác nhận run ID, endpoint, chiều, protocol và measurement boundary.
2. Kiểm tra checksum trước khi phân tích để xác nhận artifact chưa thay đổi.
3. Kiểm tra phiên bản công cụ và cấu hình môi trường so với hệ thống hiện tại.
4. Xác định khác biệt về route, MTU, NIC, driver, OS/kernel, NAT/proxy và traffic nền.
5. Chạy lại đúng command/script trong môi trường tương đương.
6. Tạo run ID mới, không ghi đè artifact của lần chạy cũ.
7. So sánh cùng metric, cùng đơn vị và cùng measurement window.
8. Nếu kết quả khác, thay đổi từng yếu tố đã xác định và chạy lại.
9. Ghi lại khác biệt không thể tái tạo, chẳng hạn ISP route hoặc traffic nền không còn giống.
10. Cập nhật findings với bằng chứng mới, giữ liên kết tới cả run cũ và run mới.

Không phải mọi lỗi mạng đều có thể tái hiện chính xác: route Internet, congestion, wireless interference và trạng thái middlebox có thể thay đổi. Trong trường hợp đó, mục tiêu là tái hiện điều kiện quan sát được càng gần càng tốt, nêu rõ sai khác và tránh tuyên bố đã tái hiện hoàn toàn nếu chưa đạt.

Một test run đáng tin cậy là một bộ bằng chứng có thể kiểm tra: manifest mô tả điều kiện, command/script xác định hành động, PCAP cho thấy packet tại vantage point, metrics định lượng kết quả, logs ghi lại trạng thái thực thi và checksum bảo vệ tính toàn vẹn file. Khi các phần này được lưu cùng run ID và có hướng dẫn tái hiện, nhóm có thể so sánh trước/sau, kiểm tra giả thuyết và bàn giao sự cố mà không phải dựa vào trí nhớ của người chạy test.
