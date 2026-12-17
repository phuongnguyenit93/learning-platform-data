# Đo băng thông, độ trễ và retransmission mạng

## Mục tiêu

Trong quản trị Linux, câu “mạng chậm” cần được chuyển thành dữ kiện có thể kiểm tra. Sau bài này, bạn có thể:

- Phân biệt dung lượng đường truyền, thông lượng thực đo và độ trễ.
- Đo TCP hai chiều bằng `iperf3`, đối chiếu RTT bằng `ping` và `ss`.
- Đọc số TCP truyền lại theo kết nối và theo máy mà không nhầm thành tỷ lệ mất gói.
- Lập kết luận có giới hạn từ một phép thử trên hai máy Ubuntu.

Môi trường thực hành là Ubuntu 24.04 LTS, áp dụng cho máy trạm và máy chủ do bạn quản trị. Đây là bài **đo và chẩn đoán**, không phải bài tăng buffer, sửa Netplan hay thay thuật toán điều khiển tắc nghẽn.

## 1. Đo đúng đại lượng

| Đại lượng | Câu hỏi được trả lời | Đơn vị thường gặp |
|---|---|---|
| Dung lượng đường truyền, thường gọi là bandwidth/capacity | Đường truyền có khả năng mang bao nhiêu dữ liệu mỗi giây? | Mbit/s, Gbit/s |
| Thông lượng, throughput | Trong điều kiện thử, hai đầu truyền được bao nhiêu dữ liệu mỗi giây? | bit/s |
| Dữ liệu hữu ích, goodput | Ứng dụng nhận được bao nhiêu dữ liệu hữu ích sau khi loại phần phụ trội? | bit/s hoặc byte/s |
| RTT, round-trip time | Một lượt đi và phản hồi quay về mất bao lâu? | ms |
| Retransmission | TCP đã phải gửi lại dữ liệu bao nhiêu lần/segment? | số đếm, segment/s |

Thông lượng được tính theo cửa sổ đo:

```text
throughput (bit/s) = số byte dữ liệu × 8 / thời gian (s)
1 Mbit/s = 1 000 000 bit/s
1 MB/s   = 1 000 000 byte/s
1 MiB    = 1 048 576 byte
```

Tốc độ NIC không phải lời hứa về thông lượng xuyên suốt. Đường đi còn có switch, router, VPN, giới hạn máy ảo, CPU và lưu lượng cạnh tranh. `iperf3` đo giữa hai tiến trình, không đo riêng sợi cáp và không bao gồm toàn bộ công việc của ứng dụng thật. Hãy thiết lập mức nền phù hợp thay vì lấy nhãn cổng mạng làm kết quả phải đạt. [ESnet: Network Performance Expectations](https://fasterdata.es.net/performance-testing/troubleshooting/network-performance-expectations/)

RTT không phải độ trễ một chiều. Không mặc định chia RTT cho hai vì đường đi, đường về và thời gian xử lý có thể khác nhau. Với tác vụ tương tác, RTT dưới tải có thể quan trọng hơn thông lượng cực đại.

### Vì sao TCP chịu ảnh hưởng của RTT?

TCP cần giữ dữ liệu chưa được xác nhận trong khi chờ ACK. Tích dung lượng đường truyền với RTT cho biết quy mô dữ liệu đang trên đường:

```text
dữ liệu đang bay cần thiết, xấp xỉ (byte)
    = dung lượng mục tiêu (bit/s) × RTT (s) / 8
```

Cửa sổ tắc nghẽn, cửa sổ nhận, mất gói và khả năng xử lý hai đầu đều có thể giới hạn tốc độ. Công thức này giúp đặt câu hỏi, không đủ để tự quyết định tăng buffer; Linux có cơ chế tự điều chỉnh TCP buffer. [ESnet: TCP Background](https://fasterdata.es.net/host-tuning/background/)

## 2. Ba phạm vi quan sát không thể thay thế nhau

### 2.1. Phép thử ứng dụng: iperf3

`iperf3` tạo lưu lượng thử giữa client và server. Mặc định client gửi; `-R` đảo chiều. Đọc dòng tổng kết `receiver` để ghi thông lượng nhận và `sender` để xem `Retr` khi nền tảng hỗ trợ. `-P` là số luồng, `-t` là thời gian đo, `-O` bỏ phần khởi động, `-J` xuất JSON. Luôn kiểm tra `iperf3 --version` và `man iperf3` tại cả hai đầu. [ESnet: Invoking iperf3](https://software.es.net/iperf/invoking.html)

TCP tự giảm tốc khi gặp vấn đề. UDP không có TCP retransmission; phép thử UDP thường quan tâm tốc độ nhận, mất datagram và jitter. Muốn thử UDP phải đặt mức gửi hữu hạn phù hợp bằng `-b`, đồng thời cho phép cả kênh điều khiển TCP và lưu lượng UDP. Bài thực hành dưới đây chỉ dùng TCP.

### 2.2. Theo kết nối: ss

`ss -tin` hiển thị socket TCP, địa chỉ/cổng dạng số và thông tin TCP nội bộ. `rtt:a/b` gồm RTT ước lượng và độ biến thiên RTT, đều tính bằng ms; không đọc `b` như phần trăm mất gói. Có thể lọc theo địa chỉ/cổng để tránh lẫn kết nối quản trị. [iproute2: ss(8)](https://github.com/iproute2/iproute2/blob/main/man/man8/ss.8)

Ở các phiên bản có trường `retrans:x/y`, phần sau dấu `/` là tổng retransmission của socket. Giá trị trước dấu `/` là trạng thái retransmission hiện tại, không phải mẫu số của một tỷ lệ. Trường có thể không xuất hiện khi bằng không hoặc khi phiên bản không cung cấp. [iproute2: phần xuất thông tin TCP của ss](https://github.com/iproute2/iproute2/blob/main/misc/ss.c)

### 2.3. Theo máy và giao diện: nstat, ip

`nstat` đọc các bộ đếm giao thức. Dùng `-a` lấy số tuyệt đối, `-z` hiện cả số không, `-s` không cập nhật lịch sử của công cụ. Chụp trước và sau rồi tự trừ giúp tránh phụ thuộc lần chạy `nstat` trước đó. Không dùng `nstat -r` để “xóa lỗi mạng”: nó đặt lại lịch sử của công cụ, không xóa bộ đếm kernel. [iproute2: nstat/rtacct(8)](https://github.com/iproute2/iproute2/blob/main/man/man8/rtacct.8)

`TcpRetransSegs` là số segment TCP truyền lại, không phải số byte và không đếm số gói bị mất duy nhất. Một phần dữ liệu có thể được gửi lại nhiều lần. [IETF: RFC 4022, TCP counters](https://datatracker.ietf.org/doc/html/rfc4022#section-5)

`ip -s -s link` cho thấy byte, packet và lỗi/drop của giao diện; `ethtool -S` bổ sung thống kê do driver cung cấp. Đơn vị và phạm vi từng bộ đếm khác nhau, nên không cộng packet của NIC với TCP segment. [Linux kernel: Interface statistics](https://docs.kernel.org/networking/statistics.html)

Các bộ đếm giao thức thuộc network namespace đang quan sát, thường bao gồm nhiều kết nối trong namespace đó. Với container, cần đo ở đúng namespace. Offload như GRO/GSO cũng làm số packet ở các tầng khác nhau không tương ứng một-một. [Linux kernel: SNMP counters](https://docs.kernel.org/networking/snmp_counter.html)

## 3. Ví dụ xuyên suốt: chẩn đoán truyền TCP bất đối xứng

### 3.1. Đề bài và giới hạn

Bạn quản trị hai máy Ubuntu trong một mạng lab riêng:

| Thành phần | Dữ kiện |
|---|---|
| Máy A, client | `10.10.20.11` |
| Máy B, server | `10.10.20.12` |
| Giao diện thực hành của hai máy | `enp1s0` |
| Kết nối | Ethernet 1 Gbit/s, full duplex, cùng VLAN qua switch |
| Hiện tượng | Truyền A → B chậm hơn B → A |
| Mục tiêu | Đo thông lượng, RTT khi nhàn rỗi/dưới tải và TCP retransmission |
| Quyền thực hiện | Được phép thử tải trên cả hai máy và đường mạng lab |

Các IP trên là địa chỉ ví dụ, không phải mục tiêu công cộng. Thay bằng hai máy được phép sử dụng. Lab không có tác vụ truyền dữ liệu lớn khác trong cửa sổ đo; vẫn ghi nhận lưu lượng nền như SSH. Chuẩn bị truy cập console nếu cần, vì thử tải có thể làm phiên SSH phản hồi chậm.

**Không chạy phép thử không giới hạn này trên mạng production dùng chung.** Trong môi trường thật, thống nhất cửa sổ đo, mức tải và ngưỡng dừng; có thể bắt đầu bằng giới hạn `-b` thấp rồi tăng trong phạm vi được duyệt. Dừng ngay khi dịch vụ bị ảnh hưởng. Không tắt firewall để “cho phép thử chạy”.

Các kết quả ở mục 3.6 là **số liệu minh họa được dựng cho bài học**, không phải đầu ra đã đo trên máy của bạn.

### 3.2. Chuẩn bị hai đầu

Cài công cụ trên **cả A và B**:

```bash
sudo apt update
sudo apt install iperf3 iproute2 iputils-ping
iperf3 --version
uname -r
ip -br address
```

Nếu trình cài đặt hỏi có chạy `iperf3` như daemon hay không, chọn không cho lab này. Ta sẽ chạy server ở foreground và dừng khi xong.

Trên A, kiểm tra tuyến đến B:

```bash
ip route get 10.10.20.12
```

Trên B, kiểm tra tuyến về A:

```bash
ip route get 10.10.20.11
```

Ghi địa chỉ nguồn, giao diện và đường đi thực tế. Chỉ tiếp tục với `enp1s0` nếu đó đúng là giao diện được chọn; VM, VPN hoặc máy nhiều NIC có thể đi qua giao diện khác.

Trên terminal B1, khởi động server chỉ trên địa chỉ lab:

```bash
iperf3 -s -B 10.10.20.12 -p 5201
```

Giữ terminal này mở. Trên terminal B2, xác nhận listener:

```bash
ss -lnt 'sport = :5201'
```

Chính sách mạng cần cho phép A kết nối TCP 5201 đến B, chỉ trong phạm vi lab. Nếu không kết nối được, kiểm tra listener, route và quy tắc firewall liên quan; không mở cổng cho mọi nguồn.

### 3.3. Đo RTT nền và chụp trạng thái ban đầu

Trong terminal A1, dùng Bash:

```bash
B=10.10.20.12
IFACE=enp1s0
D=$(mktemp -d "$HOME/netperf.XXXXXX")
printf 'Thu muc ket qua: %s\n' "$D"

ping -n -c 20 -i 0.5 -W 1 "$B" | tee "$D/ping-idle.txt"
ip -s -s link show dev "$IFACE" | tee "$D/link-idle.txt"
nstat -asz TcpOutSegs TcpRetransSegs | tee "$D/tcp-idle.txt"
```

`ping` đo ICMP Echo RTT. Đọc số phản hồi, tỷ lệ không phản hồi và `min/avg/max/mdev`; `mdev` mô tả độ phân tán RTT, không phải jitter của UDP. Kết quả ICMP không thay cho phép đo TCP của ứng dụng. [iputils: ping(8)](https://github.com/iputils/iputils/blob/master/doc/ping.xml)

Nếu ICMP bị chặn, ghi “không có phép đo ICMP”, không ghi RTT bằng không. Nếu ping không mất gói, cũng chưa chứng minh luồng TCP lớn không gặp mất gói.

Đồng thời chụp `ip -s -s link` trên B vào nơi ghi chép riêng của B. Khi so sánh trước/sau, phải cùng máy, cùng giao diện và không có reboot hoặc việc tạo lại interface ở giữa.

### 3.4. Chạy một luồng A → B và quan sát đồng thời

Ở terminal A2, theo dõi socket trong lúc A1 chạy phép thử:

```bash
watch -n 1 "ss -tin '( dst 10.10.20.12 and dport = :5201 )'"
```

Bộ lọc có thể hiện cả kết nối điều khiển và kết nối dữ liệu. Nhận diện luồng dữ liệu bằng địa chỉ/cổng đầy đủ và số byte truyền lớn; không lấy số liệu của socket điều khiển làm đại diện.

Ở terminal A1, giữ nguyên các biến `B`, `IFACE`, `D`:

```bash
date -u --iso-8601=ns > "$D/time-before.txt"
nstat -asz TcpOutSegs TcpRetransSegs > "$D/tcp-before.txt"
ip -s -s link show dev "$IFACE" > "$D/link-before.txt"

ping -n -c 50 -i 0.5 -W 1 "$B" > "$D/ping-load.txt" &
PING_PID=$!

iperf3 -c "$B" -p 5201 -P 1 -t 20 -O 3 -i 1 \
  --get-server-output | tee "$D/tcp-a-b-1.txt"

nstat -asz TcpOutSegs TcpRetransSegs > "$D/tcp-after.txt"
ip -s -s link show dev "$IFACE" > "$D/link-after.txt"
date -u --iso-8601=ns > "$D/time-after.txt"
wait "$PING_PID"
```

Phần đo là 20 giây sau 3 giây khởi động bị bỏ qua. `nstat` chụp quanh toàn bộ tiến trình nên cửa sổ của nó dài hơn phần tổng kết đo. Ping cũng có vài mẫu ở rìa trước/sau tải. Nếu cần thống kê đúng một cửa sổ, phải lưu timestamp từng mẫu và chỉ chọn đoạn giao nhau.

Sau khi hoàn tất:

1. Đọc tổng kết `receiver` và `Retr` phía gửi, không chỉ chọn một giây nhanh nhất.
2. Ghi RTT và retransmission của **socket dữ liệu khi nó còn tồn tại**.
3. Chụp lại bộ đếm giao diện trên B, đối chiếu với trước phép thử.
4. Quan sát CPU từng lõi của cả hai đầu trong lúc thử, không chỉ CPU tổng. Ghi nhận nếu một lõi hoặc tiến trình thử chạm giới hạn.

Nếu `iperf3` báo lỗi, bị ngắt giữa chừng hoặc không có dòng tổng kết hợp lệ, đánh dấu lần đo lỗi. Không coi file log có nội dung là phép đo thành công.

### 3.5. Đo chiều ngược và lặp lại có kiểm soát

Đợi mạng về trạng thái nền, rồi từ A:

```bash
iperf3 -c "$B" -p 5201 -P 1 -t 20 -O 3 -i 1 -R \
  --get-server-output | tee "$D/tcp-b-a-1.txt"
```

Lúc này B gửi và A nhận. Muốn xem retransmission của phía gửi bằng `ss`, quan sát trên B2:

```bash
watch -n 1 "ss -tin '( dst 10.10.20.11 and sport = :5201 )'"
```

Chụp trước/sau và ping cho từng lần theo cùng cách ở trên, dùng tên log riêng. Thực hiện ba lần mỗi chiều, có khoảng nghỉ giữa các lần. Giữ nguyên phiên bản, thời lượng, giao thức, số luồng và đường đi; ghi sự thay đổi nếu không thể giữ.

Dùng trung vị để tránh chỉ báo cáo lần đẹp nhất, đồng thời giữ cả ba giá trị để thấy độ dao động. Không so phép đo một luồng với nhiều luồng như cùng một điều kiện. Nếu sau đó cần khảo sát `-P 4`, coi đó là phép thử khác: tổng thông lượng cao hơn không chứng minh một kết nối đơn đã hết vấn đề. [ESnet: Network Performance Expectations](https://fasterdata.es.net/performance-testing/troubleshooting/network-performance-expectations/)

### 3.6. Dữ liệu minh họa và phần tự đối chiếu

Giả sử các lần đo hợp lệ thu được:

| Chỉ số | A → B | B → A |
|---|---:|---:|
| Receiver, lần 1 | 600 Mbit/s | 925 Mbit/s |
| Receiver, lần 2 | 610 Mbit/s | 930 Mbit/s |
| Receiver, lần 3 | 590 Mbit/s | 920 Mbit/s |
| Retr phía gửi, lần 1/2/3 | 120 / 110 / 130 | 0 / 0 / 1 |
| Trung vị thông lượng | 600 Mbit/s | 925 Mbit/s |

Riêng lần A → B đầu tiên:

| Quan sát | Dữ liệu minh họa |
|---|---|
| Ping nền | 20/20 phản hồi; RTT trung bình 0,4 ms |
| Ping trong cửa sổ tải | 50/50 phản hồi; RTT trung bình 18 ms |
| Snapshot socket dữ liệu tại một thời điểm | `rtt:18.4/2.1 retrans:0/93` |
| `TcpRetransSegs` trên A trước/sau | 900 → 1028 |
| Khoảng cách hai snapshot, làm tròn | 24 giây |
| RX/TX errors và dropped của NIC hai đầu | Không tăng trong cửa sổ |
| CPU | Không quan sát thấy lõi nào bão hòa trong các mẫu đã lấy |

**Tự tính trước khi đọc tiếp:**

1. Trung vị 600 Mbit/s tương đương bao nhiêu MB/s?
2. Bộ đếm truyền lại tăng bao nhiêu, tốc độ tăng xấp xỉ bao nhiêu segment/s?
3. Tại sao `Retr=120` không nhất thiết bằng mức tăng của `nstat`?
4. Có thể kết luận switch hỏng từ bảng trên không?

**Đối chiếu:**

- `600 / 8 = 75 MB/s` theo hệ thập phân. Đây là thông lượng nhận của phép thử, không phải tốc độ sao chép file thực tế.
- `ΔTcpRetransSegs = 1028 − 900 = 128`. Tốc độ tăng xấp xỉ `128 / 24 ≈ 5,3 segment/s`.
- `nstat` bao gồm phần khởi động và các kết nối TCP khác trong namespace; tổng kết `iperf3` có cửa sổ và phạm vi riêng. Snapshot `ss` lại được lấy khi phép thử chưa kết thúc. Ba số đếm không bắt buộc trùng nhau.
- `retrans:0/93` không có nghĩa “0% mất gói”. Nó cho biết trạng thái hiện tại không còn phần retransmission đang được phản ánh ở trường đầu, trong khi tổng của socket đã tăng đến 93.
- RTT tăng mạnh dưới tải, retransmission tăng và chiều A → B thấp hơn là các dấu hiệu cần điều tra. Ping vẫn có thể nhận đủ 50 phản hồi dù luồng TCP gặp vấn đề.
- Không thấy lỗi NIC tăng chỉ làm yếu giả thuyết lỗi được chính các bộ đếm đó ghi nhận. Nó không loại trừ drop ở switch, hàng đợi, hypervisor hoặc chỗ khác.

**Kết luận phù hợp:** trong các điều kiện lab đã ghi, A → B đạt trung vị 600 Mbit/s, thấp hơn B → A; chiều chậm xuất hiện truyền lại và RTT tăng dưới tải. Dữ kiện gợi ý vấn đề phụ thuộc hướng truyền hoặc tải, nhưng chưa xác định vị trí hay nguyên nhân.

**Bước tiếp theo của chính ca này:** kiểm tra bộ đếm cổng switch của hai máy trong cùng cửa sổ, đối chiếu hàng đợi/drop và tiếp tục lấy mẫu CPU. Nếu được phép thay dây hoặc đổi cổng, thay **một yếu tố mỗi lần** rồi chạy lại cùng quy trình. Chưa có cơ sở để tăng TCP buffer hoặc cài lại hệ điều hành.

## 4. Cách đọc kết quả mà không kết luận quá mức

| Mẫu kết quả | Hướng kiểm tra tiếp | Chưa thể khẳng định |
|---|---|---|
| Thông lượng thấp, Retr tăng | Tắc nghẽn, drop, xử lý hai đầu, đường ACK | Một thiết bị cụ thể bị hỏng |
| Thông lượng thấp, Retr gần không | CPU, giới hạn tốc độ, cửa sổ, năng lực một luồng | Mạng không có vấn đề |
| RTT nhàn rỗi thấp nhưng tăng dưới tải | Hàng đợi, tranh chấp và tải ở hai đầu/đường đi | Chỉ cần đổi DNS |
| Một chiều chậm hơn rõ rệt | So phía gửi/nhận, cổng mạng, route và chính sách từng chiều | Hai chiều đi cùng tuyến hoặc cùng giới hạn |
| Iperf tốt nhưng ứng dụng vẫn chậm | Đĩa, mã hóa, xử lý ứng dụng, nhiều yêu cầu tuần tự | Hiệu năng ứng dụng phải bằng iperf |

TCP retransmission là bằng chứng về việc gửi lại, không phải phép đo trực tiếp tỷ lệ mất gói của đường truyền. ACK mất, gói bị đảo thứ tự hoặc truyền lại không cần thiết cũng có thể ảnh hưởng cách diễn giải. Đừng lấy `ΔTcpRetransSegs / ΔTcpOutSegs` rồi gọi đó là “% packet loss” mà không định nghĩa rõ phép đo và các giới hạn.

Nếu bộ đếm giảm, kiểm tra reboot, đổi namespace, tạo lại thiết bị hoặc hiện tượng bộ đếm quay vòng. Không biến delta âm thành “mạng đã hết lỗi”.

## 5. Hồ sơ tối thiểu cho một kết luận có thể tái lập

Giữ lại:

- Thời điểm, nguồn/đích, hướng truyền, giao diện, route và phiên bản công cụ/kernel.
- Giao thức, số luồng, thời lượng, phần bỏ qua và giới hạn tốc độ nếu có.
- Log đầy đủ; thông lượng receiver; Retr sender; cả các lần đo lỗi.
- RTT nền/dưới tải, số mẫu, cách xử lý mẫu rìa; không tự gọi trung bình là p95.
- Delta bộ đếm TCP và NIC, đúng khoảng thời gian và phạm vi quan sát.
- Lưu lượng nền, tải CPU và mọi thay đổi giữa các lần thử.
- Điều gì đã được chứng minh, giả thuyết còn lại và phép kiểm tra tiếp theo.

Kết thúc lab bằng `Ctrl+C` ở server B1 và các phiên `watch`. Kiểm tra lại listener TCP 5201 đã đóng; nếu từng thêm quy tắc firewall tạm thời, gỡ đúng quy tắc đó. Log chứa địa chỉ mạng và chi tiết hệ thống, cần ẩn thông tin nội bộ trước khi chia sẻ.

Điểm cốt lõi: **đo thông lượng, RTT và truyền lại trong cùng điều kiện, nhưng luôn giữ riêng phạm vi và cửa sổ của từng chỉ số**.
