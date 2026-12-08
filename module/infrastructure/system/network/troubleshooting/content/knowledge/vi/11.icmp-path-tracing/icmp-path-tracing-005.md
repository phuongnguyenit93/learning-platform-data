# Diễn giải hop không phản hồi mà không mặc định đường truyền bị đứt

Một kỹ sư chạy `traceroute` tới dịch vụ HTTPS và thấy dòng thứ tư là `* * *`. Người này kết luận: «Đường truyền đứt ở router số 4». Nhưng các hop thứ 5, 6 vẫn trả lời và ứng dụng nhận được HTTP 200. Vậy dòng `* * *` nói gì? Nó chỉ cho biết **chưa nhận được phản hồi phù hợp từ hop đó trong thời gian chờ của những phép thử đã gửi**. Nó **không chứng minh** router đã ngừng chuyển tiếp gói dữ liệu.

Bài học thuộc chương **ICMP và đường đi** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc đúng kết quả `ping`, `traceroute`, `tracert`, `tracepath` và `mtr`; giải thích các hop im lặng, độ trễ bất thường và mất gói trung gian bằng bằng chứng; sau đó dùng DNS, routing, TCP, TLS, HTTP, packet capture và log để xác định đoạn gặp sự cố. Nguyên tắc xuyên suốt là **phân biệt không nhận phản hồi đo đạc với lỗi chuyển tiếp lưu lượng thật**.

## 1. Một hop trong traceroute thực sự được đo như thế nào?

Trong IPv4, mỗi router chuyển tiếp gói sẽ giảm trường **TTL (Time To Live)**; trong IPv6, trường tương đương tên là **Hop Limit**. Khi TTL/Hop Limit không còn đủ để tiếp tục chuyển tiếp, router thường loại gói và *có thể* gửi thông báo **ICMP Time Exceeded** về nguồn. `traceroute` khai thác điều này bằng cách gửi probe với TTL tăng dần.

~~~mermaid
flowchart LR
    C["Client"] --> R1["R1"] --> R2["R2"] --> R3["R3"] --> D["Server"]
    C -. "TTL=1" .-> R1
    R1 -. "ICMP Time Exceeded" .-> C
    C -. "TTL=2 (qua R1)" .-> R2
    R2 -. "ICMP Time Exceeded" .-> C
    C -. "TTL=3 (qua R1,R2)" .-> R3
    R3 -. "ICMP Time Exceeded" .-> C
~~~

Ví dụ (số liệu, IP và tên thiết bị giả định):

~~~text
$ traceroute -n 203.0.113.20
traceroute to 203.0.113.20 (203.0.113.20), 30 hops max
 1  192.0.2.1      1.2 ms   1.3 ms   1.1 ms
 2  198.51.100.1   4.5 ms   4.6 ms   4.4 ms
 3  *              *        *
 4  198.51.100.9  10.2 ms  10.0 ms  10.1 ms
 5  203.0.113.20  12.8 ms  12.5 ms  12.7 ms
~~~

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` được dành cho tài liệu; đây không phải kết quả kiểm tra mạng thật. **Hop 3 không phản hồi**, nhưng các probe có TTL lớn hơn vẫn nhận được câu trả lời từ những điểm xa hơn. Vì vậy, đầu ra này **không chứng minh** đường truyền dừng ở hop 3.

### Những điểm phải hiểu đúng

- **Hop** thường là một router hoặc điểm xử lý TTL/Hop Limit tạo phản hồi cho một probe. Không phải mọi thiết bị trên đường truyền đều bắt buộc xuất hiện thành một dòng; tunnel, MPLS, thiết bị chuyển mạch lớp 2 hoặc chính sách ẩn topology có thể thay đổi cách hiển thị.
- **Ba giá trị trên một dòng** thường là ba probe riêng biệt. Chúng có thể khác cổng nguồn/đích hoặc các thuộc tính khiến ECMP chọn nhánh khác nhau. Chúng không nhất thiết là ba phép đo qua cùng một đường cố định.
- **RTT** là thời gian từ máy đo phát probe tới khi nhận được phản hồi liên quan. Nó gồm cả đường tới hop, thời gian router tạo ICMP và **đường quay về**; không phải chỉ là độ trễ xử lý chuyển tiếp tại router.
- **`*`** thường là không có phản hồi hợp lệ trước timeout, không phải một mã ICMP chính thức có nghĩa «cáp đứt».
- **Đích được cho là đã tới** theo cách công cụ nhận diện của từng phương pháp: UDP traceroute kiểu cổ điển có thể nhận ICMP Destination Unreachable/Port Unreachable; traceroute TCP có thể nhận SYN-ACK hoặc RST; ICMP traceroute thường dựa vào Echo Reply. Không được diễn giải một dấu hiệu đến đích của phương pháp này như của phương pháp khác.

## 2. Vì sao router vẫn chuyển tiếp nhưng không trả lời traceroute?

Một router có hai loại công việc cần phân biệt:

1. **Data plane / forwarding plane:** xử lý chuyển tiếp gói qua thiết bị theo bảng chuyển tiếp và chính sách.
2. **Control plane:** xử lý những gói cần đến CPU hoặc sinh ICMP, duy trì giao thức điều khiển và quản trị.

Khi probe hết TTL, router có thể cần tạo ICMP Time Exceeded. Việc tạo ICMP có thể bị giới hạn hoặc bỏ qua, dù việc **chuyển tiếp gói không hết TTL** vẫn diễn ra bình thường.

| Nguyên nhân hop không phản hồi | Điều xảy ra | Dấu hiệu để phân biệt |
| --- | --- | --- |
| **ICMP rate limiting** | Router giới hạn tần suất gửi Time Exceeded hoặc Echo Reply | Hop trả lời lúc có lúc không; hop sau/đích vẫn ổn; rate-limit counter/log nếu có |
| **Control-plane policing (CoPP/CPPr)** | Ưu tiên bảo vệ CPU, hạn chế ICMP tạo tại router | Chỉ probe quản trị/ICMP tới thiết bị bị giới hạn, lưu lượng qua thiết bị vẫn hoạt động |
| **ACL/firewall** | Chặn probe hoặc ICMP trả về; có thể ở chiều đi hoặc chiều phản hồi | Thay giao thức probe cho kết quả khác; log/ACL counter hoặc capture chỉ ra vị trí |
| **Router không phát ICMP Time Exceeded** | Chính sách/triển khai không gửi hoặc không trả lời loại ICMP đó | Các hop xa hơn và traffic ứng dụng vẫn hoạt động |
| **Đường phản hồi bất đối xứng** | ICMP gửi về nguồn theo route khác và bị mất/lọc | Forward tới đích được nhưng ICMP về client thiếu; capture/log ở hướng về |
| **MPLS/tunnel/overlay** | Xử lý TTL, ICMP tunneling hoặc cấu trúc đường đi khác với sơ đồ IP đơn giản | Hop bị ẩn, địa chỉ nguồn phản hồi lạ, path thay đổi theo chế độ tunnel |
| **Thiết bị ưu tiên chuyển tiếp hơn trả lời** | Thời gian tạo ICMP dao động khi CPU bận nhưng forwarding có thể bình thường | RTT riêng hop cao nhưng RTT tới hop sau/đích không tăng tương ứng |
| **Thay đổi tuyến/ECMP** | Probe ở các TTL khác nhau đi những nhánh khác nhau | Hop thay đổi theo lần chạy, theo port hoặc protocol; cần theo dõi 5-tuple |
| **Sự cố chuyển tiếp thật** | Gói không đến được một phần hoặc toàn bộ đích | Mất gói/timeout **ở đích và lưu lượng ứng dụng**, cùng bằng chứng trên route, interface, firewall |

**Điểm cần ghi nhớ:** một hop có thể *không trả lời gói dành cho chính nó* hoặc gói hết TTL, nhưng *vẫn chuyển tiếp gói đi qua nó*. Ngược lại, khi đích thật sự mất kết nối, không được bỏ qua mọi dấu sao với lý do «ICMP có thể bị chặn». Cần thêm phép đo ở đúng đích và đúng protocol.

## 3. Đọc đúng ba kiểu kết quả dấu sao

### 3.1. Một hop `* * *` nhưng các hop sau và đích trả lời

~~~text
1  192.0.2.1       1 ms  1 ms  1 ms
2  198.51.100.1    4 ms  4 ms  4 ms
3  *               *     *
4  198.51.100.9    9 ms  9 ms 10 ms
5  203.0.113.20   12 ms 13 ms 12 ms
~~~

**Điều được xác nhận:** ở thời điểm đo, probe giới hạn TTL ở hop 3 không nhận phản hồi; các probe khác đi xa hơn có phản hồi. **Điều chưa xác nhận:** router ở hop 3 đang làm rơi gói ứng dụng. Các khả năng gồm ICMP bị giới hạn, lọc gói trả lời hoặc hop không tạo phản hồi.

**Bước tiếp:** kiểm tra kết nối thật tới đích, đặc biệt TCP cổng dịch vụ và thời gian trả HTTP; nếu ứng dụng tốt và đích ổn định thì không nên thay routing chỉ vì hop 3 im lặng.

### 3.2. Một hop có RTT rất cao nhưng các hop sau vẫn thấp

~~~text
1  192.0.2.1       1 ms   1 ms   1 ms
2  198.51.100.1  300 ms 290 ms 310 ms
3  198.51.100.9    9 ms  10 ms   9 ms
4  203.0.113.20   12 ms  12 ms  13 ms
~~~

Nếu hop 2 làm tăng đáng kể độ trễ **chuyển tiếp dữ liệu** trong cùng khoảng đo, ta thường kỳ vọng phần độ trễ tăng này cũng ảnh hưởng gói qua hop 3 và đích. Việc chỉ **ICMP do hop 2 sinh ra** chậm còn các hop sau phản hồi nhanh gợi ý hop 2 ưu tiên thấp việc tạo/trả ICMP, hoặc các phép probe đi qua nhánh/đường về khác nhau.

**Không suy ra một hop có RTT 300 ms gây thêm 300 ms cho ứng dụng.** Hãy so RTT và mất gói ở các hop tiếp theo, traffic TCP thật và dữ liệu qua nhiều chu kỳ; lưu ý thời gian lấy mẫu và ECMP có thể tạo sai khác.

### 3.3. Từ hop N trở đi đều `* * *`, kể cả đích

~~~text
1  192.0.2.1      1 ms  1 ms  1 ms
2  198.51.100.1   5 ms  5 ms  5 ms
3  *              *     *
4  *              *     *
5  *              *     *
...
~~~

Trường hợp này **cần điều tra**, nhưng vẫn chưa chứng minh đường bị đứt tại hop 3. Có thể cả đường đang gặp lỗi, hoặc router/filter từ chặng đó chặn probe/ICMP, hoặc đích không phản hồi loại probe mà traceroute đang dùng. Đích cũng có thể nằm xa hơn giới hạn TTL tối đa của lệnh.

**Phép thử phân biệt:**

- Thử TCP đến **đúng IP:port dịch vụ**; nếu nhận HTTP hoặc TCP handshake hoàn tất, tuyến phục vụ giao dịch đó vẫn hoạt động dù traceroute không tới đích.
- So traceroute bằng UDP, ICMP hoặc TCP nếu phù hợp quyền và chính sách mạng; ghi rõ **phương pháp** đã dùng.
- Từ host được phép gần đích, kiểm tra phía máy chủ có nhận probe hoặc SYN không; capture/log theo chặng để tìm nơi gói dừng.
- Kiểm tra routing, ACL, firewall, NAT và log mạng; nếu gói ứng dụng cũng thất bại, chỉ có bằng chứng từ một hop cuối trả lời là **chưa đủ** để xác định chính xác thiết bị đầu tiên hỏng.

## 4. Một dấu sao không đồng nghĩa packet loss của ứng dụng

`mtr` thường hiển thị tỷ lệ `Loss%` ở từng hop. Con số này có thể bị nhầm thành tỷ lệ gói **được forward qua hop đó** bị mất. Thực tế nó chủ yếu mô tả việc **probe tới hop đó có nhận phản hồi ICMP/response tương ứng hay không** trong khoảng đo.

Ví dụ `mtr` giả định:

~~~text
HOST: laptop             Loss%  Snt  Last  Avg  Best  Wrst
 1. 192.0.2.1             0.0%   20   1.0  1.1   0.8   2.0
 2. 198.51.100.1         65.0%   20   4.0  4.5   3.8   7.0
 3. 198.51.100.9          0.0%   20   9.0  9.2   8.5  11.0
 4. 203.0.113.20          0.0%   20  13.0 13.2  12.0  15.0
~~~

**Cách đọc đúng:** hop 2 chỉ phản hồi một phần probe dành cho hop 2; hop 3 và đích trả lời đầy đủ các probe dành cho chúng. Dữ liệu **không ủng hộ** kết luận «65% gói ứng dụng mất khi đi qua hop 2». Router có thể giới hạn ICMP riêng trong control plane.

Nếu mất gói **xuất hiện từ một hop và tiếp tục ở mọi hop sau, kể cả đích**, điều này **đáng nghi hơn**, nhất là nếu đo lặp lại và ứng dụng đồng thời lỗi. Tuy vậy, không thể khẳng định tỷ lệ mất tại hop đầu tiên tương đương mức packet loss của đường truyền: ICMP có thể bị hạn chế khác nhau, probe ECMP có thể đổi đường, return path có thể bị lọc. Muốn quy trách nhiệm cho một chặng, cần log/counter/capture hoặc phép đo thực từ cả hai phía.

| Quan sát trong `mtr` | Kết luận có căn cứ | Điều cần kiểm tra |
| --- | --- | --- |
| 80% loss tại hop 4, 0% ở các hop 5–7 và đích | Probe **đến hop 4** không được trả lời đầy đủ | ICMP rate limit/control plane; chưa có bằng chứng ứng dụng mất 80% gói |
| RTT cao tại hop 4, bình thường ở hop 5 và đích | Thời gian phản hồi riêng hop 4 cao | CPU/control plane, return path, ECMP, thời điểm probe |
| Loss xuất hiện từ hop 4 đến đích; TCP/HTTP đồng thời lỗi | Có dấu hiệu thật về mất/gián đoạn tuyến | Capture, interface drops, ACL/firewall, tuyến cả hai hướng |
| Đích 100% loss nhưng HTTP 200 đều đặn | Đích hoặc mạng chặn loại probe; HTTP vẫn có phản hồi | Kiểm tra ICMP policy, probe type, route HTTP thực tế |
| Các hop đổi địa chỉ giữa các lượt chạy | Có thể có ECMP, đổi route hoặc ICMP source address khác | 5-tuple, route flap, traceroute kiểu Paris/flow-consistent nếu có |

**Số lượng mẫu rất quan trọng:** 1 lần timeout trong 3 probe là dữ kiện thô, chưa phải tỷ lệ mất gói ổn định. Khi so hai thời điểm, giữ cùng nguồn gọi, đích, chế độ probe, khoảng đo và tải hệ thống gần nhau.

## 5. Các loại probe traceroute không tương đương nhau

Một số công cụ có cùng mục đích «hiện đường đi» nhưng dùng gói khác nhau, từ đó bị firewall, QoS, ECMP và máy đích đối xử khác nhau.

| Công cụ / chế độ phổ biến | Probe thường dùng | Nhận diện đến đích | Giới hạn cần ghi |
| --- | --- | --- | --- |
| Linux `traceroute` mặc định (bản phổ biến) | UDP đến cổng cao | ICMP Port Unreachable từ đích | Firewall có thể chặn UDP/các ICMP liên quan |
| `traceroute -I` (nếu hỗ trợ) | ICMP Echo Request | ICMP Echo Reply | ICMP Echo có thể bị block/rate-limit |
| `traceroute -T -p 443` (nếu hỗ trợ) | TCP SYN tới TCP/443 | SYN-ACK/RST hoặc phản hồi tương ứng | TCP 443 có thể được phép trong khi UDP probe bị chặn |
| Windows `tracert` | ICMP Echo Request với TTL tăng | Echo Reply và Time Exceeded | Cú pháp/timeout khác Linux; ICMP có thể bị lọc |
| `tracepath` trên Linux | Probe UDP theo cơ chế công cụ | ICMP/UDP error liên quan | Hữu ích thêm về PMTU nhưng không chứng minh mọi luồng IP đi cùng tuyến |
| `mtr` | ICMP mặc định trên nhiều bản, có thể hỗ trợ UDP/TCP | Thống kê nhiều vòng tới từng TTL | Loss% của hop phản ánh **phản hồi probe**, không tự là loss dữ liệu |

Một số phiên bản và hệ điều hành dùng mặc định khác hoặc không hỗ trợ các flag trên. **Xem `--help`/man page của công cụ đang cài**, ghi protocol, port, số probe, timeout và quyền. Không giải thích kết quả từ traceroute TCP như thể đó là ICMP Echo truyền thống.

### Vì sao TCP traceroute có thể hữu ích cho sự cố HTTPS?

Nếu DNS đã phân giải đúng IP đích, ứng dụng dùng HTTPS qua **TCP/443**, thì probe `traceroute -T -p 443` thường gần chính sách mạng của giao dịch hơn UDP đến cổng cao. Nhưng traceroute TCP vẫn không đồng nhất với phiên HTTPS: port nguồn có thể khác, thiết bị có thể hash ECMP theo 5-tuple, không hoàn tất TLS và các middlebox có thể xử lý TCP SYN TTL thấp khác với traffic ứng dụng.

Với **HTTP/3 qua QUIC/UDP 443**, TCP 443 cũng không mô tả đúng loại lưu lượng. Khi cần tìm lỗi QUIC, phải kiểm cả UDP 443, đường trả UDP và khả năng HTTP client fallback về TCP/HTTP/2.

## 6. Chạy phép thử trên Linux theo từng tầng

Giả sử đích `203.0.113.20` là địa chỉ **minh họa** của dịch vụ. Hãy thay bằng IP được xác minh và có quyền kiểm tra; không đo tới IP tài liệu rồi coi timeout là lỗi thật.

~~~bash
# Đọc đường đi mà hệ điều hành dự kiến chọn đến IP đích:
ip route get 203.0.113.20

# Ping chỉ kiểm ICMP Echo (nếu đích cho phép):
ping -c 5 -W 2 203.0.113.20

# Traceroute dạng số, hạn chế số probe và timeout:
traceroute -n -q 3 -w 2 203.0.113.20

# So với ICMP traceroute khi phiên bản công cụ hỗ trợ:
traceroute -n -I -q 3 203.0.113.20

# So với TCP SYN traceroute tới cổng dịch vụ 443:
traceroute -n -T -p 443 -q 3 203.0.113.20

# Tracepath (nếu có), có thể giúp quan sát thông tin path MTU:
tracepath -n 203.0.113.20
~~~

`-n` tránh việc phân giải tên ngược làm chậm/nhầm đầu ra. `-q` quy định số probe cho mỗi TTL trong các phiên bản `traceroute` hỗ trợ. Tham số `-w` liên quan thời gian đợi phản hồi và có thể có cách diễn giải khác nhau theo phiên bản. Nếu cần đủ tính năng, kiểm output của `traceroute --help` đang cài trước khi kết luận; BusyBox, bản hệ điều hành khác hoặc container tối giản có thể không có các option trên.

### Đo theo chu kỳ bằng `mtr`

~~~bash
# Ví dụ MTR ở chế độ report; -c có thể đặt số chu kỳ trên bản phổ biến:
mtr -n -r -c 30 203.0.113.20

# Nếu phiên bản hỗ trợ TCP mode và chọn cổng:
mtr -n -r -c 30 --tcp --port 443 203.0.113.20
~~~

Đừng dùng `mtr` liên tục ở tần suất cao hoặc theo danh sách đích rộng khi không được phép: nhiều probe có thể gây ICMP rate limiting, thêm nhiễu cho phép đo và tạo tải cho router. Cần kiểm tra đúng phiên bản/binary và thực hiện trong phạm vi được cấp quyền.

### Kiểm tra TCP và HTTPS thực tế

~~~bash
# TCP connect (chỉ khi có netcat bản hỗ trợ các tham số này):
nc -vz -w 3 203.0.113.20 443

# Nếu kết nối là HTTPS theo hostname, ưu tiên thử bằng URL thật:
curl -v --connect-timeout 5 --max-time 15 \
  https://app.example.com/health

# In IP thực tế, mã HTTP và các mốc thời gian:
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s status=%{http_code}\n' \
  --connect-timeout 5 --max-time 15 \
  https://app.example.com/health
~~~

`app.example.com` là tên minh họa, cần thay bằng hostname hợp lệ; `nc` tới IP chỉ kiểm TCP chứ chưa kiểm SNI/certificate và HTTP. `curl` có thể dùng proxy, chọn IPv4/IPv6, truy cập CDN, theo chính sách DNS hoặc kết nối lại, nên ghi **`remote_ip` và hostname thực tế**. Các trường `time_connect`, `time_appconnect`, `time_starttransfer` là **mốc kể từ khi bắt đầu**, không phải thời gian riêng từng giai đoạn. HTTP status do gateway/proxy sinh ra không tự xác nhận origin đã nhận request.

## 7. Thực hành trên Windows và điểm khác biệt quan trọng

Trong PowerShell hoặc Command Prompt:

~~~powershell
# Windows tracert mặc định dùng ICMP Echo, -d bỏ reverse DNS lookup:
tracert -d -h 20 -w 2000 203.0.113.20

# Ping hữu hạn số lần để xem Echo Reply:
ping -n 10 203.0.113.20

# Kiểm TCP đến đúng cổng ứng dụng:
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed

# Khi có curl.exe thật trên Windows:
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.com/health
~~~

`-h 20` giới hạn số hop và `-w 2000` của `tracert` trên Windows là **timeout tính bằng mili giây**. `-w` của một số bản Linux traceroute lại được giải thích khác; vì vậy không sao chép cú pháp hay đơn vị từ Windows sang Linux. Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`, nên gọi `curl.exe` nếu muốn dùng cú pháp curl.

`pathping` (trên các bản Windows có sẵn) kết hợp phép đo đường đi và thống kê phản hồi nhiều vòng; nó mất thời gian và có thể tạo thêm probe. Kết quả mất phản hồi ở một hop vẫn cần đọc với cùng giới hạn như `mtr`, đặc biệt nếu các hop sau và đích không mất gói.

## 8. Kết hợp ICMP, routing, TCP và packet capture

Một công cụ traceroute báo hop 4 im lặng chưa đủ để xác định thiết bị gây lỗi. Khi ứng dụng thực sự không kết nối, cần mở rộng quan sát theo hướng **client → thiết bị trung gian → server → đường phản hồi**.

~~~mermaid
flowchart TD
    A["Ghi IP nguồn/đích, TCP/UDP port, thời gian lỗi"] --> B["Kiểm DNS, route, proxy, IP family"]
    B --> C["Ping/traceroute + TCP/TLS/HTTP tới cùng đích"]
    C --> D{"Đích hoặc dịch vụ có phản hồi hợp lệ?"}
    D -- "Có" --> E["Dấu * không chứng minh đứt tuyến; đánh giá ICMP/rate-limit/probe mode"]
    D -- "Không" --> F["Theo dấu gói thật bằng capture/counter/log từng chặng"]
    F --> G{"Gói vào thiết bị nhưng không đi ra, có log/counter tương ứng?"}
    G -- "Có" --> H["Khoanh vùng drop: ACL, firewall, route, NAT, RPF, MTU..."]
    G -- "Chưa" --> I["Thêm điểm đo/đối chứng, kiểm đường trả về và ECMP"]
~~~

### Capture ICMP/TTL và TCP có giới hạn trên Linux

~~~bash
# Chỉ thu một số gói ICMP liên quan và TCP/443 với đích đã xác minh:
sudo tcpdump -ni any -c 80 \
  'icmp or (host 203.0.113.20 and tcp port 443)'
~~~

Trên Wireshark, các display filter tham khảo:

~~~text
icmp
icmp.type == 11
icmp.type == 3
icmpv6
tcp.port == 443
ip.ttl <= 3
~~~

`icmp.type == 11` là IPv4 **Time Exceeded**; `icmp.type == 3` là IPv4 **Destination Unreachable**, trong đó **code** quyết định lý do cụ thể như port unreachable hoặc administratively prohibited. Với ICMPv6, các **type khác IPv4**, ví dụ ICMPv6 Time Exceeded là type 3 và Destination Unreachable là type 1. Không đọc `icmpv6.type == 3` như thể đó là cùng mã với ICMPv4 type 3. `ip.ttl <= 3` minh họa lọc IPv4 theo TTL nhỏ; nó có thể không thấy IPv6 (dùng Hop Limit) và không chứng minh router đã xử lý gói nếu đang bắt ở nguồn.

Khi capture được ICMP Time Exceeded, gói ICMP thường chứa phần đầu của gói gốc làm căn cứ ghép phản hồi với probe. Đối chiếu **IP nguồn/đích, protocol, port hoặc identifier, TTL, timestamp**; một ICMP không liên quan cùng thời điểm không phải bằng chứng cho probe đang phân tích. Cần xem gói **đến/đi** trên interface thực, vì `tcpdump -i any` có giới hạn lớp 2/namespace và có thể bỏ sót traffic đi qua hardware offload hoặc VRF khác.

**Quyền và an toàn vận hành:** bắt gói có thể cần root/capability; chỉ chụp trong phạm vi được phép, giới hạn số gói và thời gian. Packet capture có thể chứa metadata, địa chỉ nội bộ hoặc thông tin nhạy cảm; phải bảo vệ tệp và che dữ liệu khi chia sẻ. Không chỉnh firewall, ngừng bảo vệ CoPP hay bật debug quá mức chỉ để làm traceroute hiện đủ hop.

### Kết luận được gì từ ICMP Destination Unreachable?

ICMP Destination Unreachable có thể do máy đích hoặc thiết bị trung gian sinh ra, với mã lý do khác nhau. Ví dụ:

- **Port unreachable** từ máy đích là phản hồi kết thúc thường gặp của UDP traceroute cổ điển khi probe tới cổng UDP không có listener; đây có thể biểu thị **đã đến đích**, không phải toàn bộ mạng bị lỗi.
- **Administratively prohibited** có thể chỉ ra lọc theo policy tại một thiết bị; cần xác định IP nguồn của ICMP, vị trí và log ACL/firewall.
- **Network/host unreachable** có thể do router không có tuyến phù hợp hoặc cơ chế khác; phải đối chiếu đường đi và đích thực tế.

Không dùng riêng thông báo ICMP để xác định thiết bị gây lỗi nếu ICMP có thể được tạo ở một chặng khác hoặc bị NAT/tunnel thay đổi.

## 9. Traceroute hai chiều có thể rất khác nhau

Đường **client → server** và **server → client** không bắt buộc đi qua cùng router. Traceroute hiển thị phản hồi ICMP đi ngược về máy đo, nên một hop có thể không xuất hiện vì **đường trả lời** bị lọc hoặc khác tuyến.

~~~text
Chiều đi TCP:   Client → R1 → R2 → R3 → Server
Chiều về TCP:   Server → R5 → R4 → Client
ICMP hop R2:    R2 ──────────→ (đường về khác/ACL) → Client
~~~

Khi đích cuối vẫn truy cập được, không có cơ sở sửa route chỉ vì traceroute chạy từ hai đầu khác nhau. Nếu ứng dụng timeout, cần xem **gói thực tế theo cùng 5-tuple**:

- Client có gửi TCP SYN đi không? Interface và địa chỉ nguồn là gì?
- Server có nhận SYN và phát SYN-ACK không?
- Nếu server phát SYN-ACK nhưng client không thấy, đường về có đi qua firewall stateful, NAT, ACL hoặc thiết bị không nhìn thấy chiều đi không?
- Có ECMP/PBR/VRF làm probe traceroute đi đường khác traffic TCP thật không?

**Traceroute chiều ngược** từ server về client vẫn là một phép đo riêng: nó sử dụng protocol, port, nguồn và thời điểm khác so với SYN-ACK của phiên gốc. Nó giúp đặt giả thuyết, không tự xác nhận đường đi từng gói TCP.

## 10. Các yếu tố dễ làm đổi hoặc ẩn hop

### 10.1. ECMP và việc thay đổi 5-tuple

Nhiều router chia lưu lượng có cùng chi phí theo hash của source/destination IP, protocol và một số cổng. UDP traceroute truyền thống có thể đổi cổng đích giữa các probe, khiến **mỗi TTL được đo trên một nhánh khác nhau**. Đầu ra có thể xuất hiện hop lạ, bỏ qua hop hoặc thứ tự khó hiểu, dù không có loop thực sự.

Nếu có công cụ hỗ trợ kiểu **Paris traceroute** hoặc mode giữ luồng nhất quán, nó có thể giảm sai lệch do hash trong phạm vi khả năng của công cụ. Tuy vậy, route vẫn có thể thay đổi theo thời gian, đường phản hồi có thể khác và các thiết bị dùng hash trên thuộc tính khác. Khi so các flow, hãy ghi rõ protocol, port nguồn/đích và IP family.

### 10.2. MPLS, GRE, IPsec và overlay

Trong MPLS hoặc tunnel, cách truyền/giảm TTL, xử lý ICMP và hiển thị địa chỉ trung gian phụ thuộc mô hình triển khai. Một số node của underlay không xuất hiện, một số trả địa chỉ ít quen thuộc hoặc gom nhiều hop lại. Một trace ngắn **không chứng minh** topology có ít router, và một hop `*` trong tunnel **không chứng minh** tunnel bị đứt.

Kiểm trạng thái tunnel, route bên trong/ngoài tunnel, log encapsulation và gói ứng dụng tại các điểm quan sát phù hợp. Với VPN, trace tại host ngoài tunnel có thể không mô tả đường của workload trong tunnel.

### 10.3. ICMP source address và các địa chỉ không định tuyến ngược

Router có thể dùng địa chỉ loopback hoặc interface khác để gửi ICMP Time Exceeded. Địa chỉ xuất hiện trong traceroute có thể khác IP trên interface thực mà gói probe đi qua. Một địa chỉ IP riêng, CGNAT hoặc loopback hiện ở hop trung gian **không tự chứng minh** gói đang đi sai mạng; cần đối chiếu sơ đồ và route.

Nếu địa chỉ nguồn ICMP không có đường trả về máy đo, hop có thể im lặng trong khi gói quá cảnh vẫn được chuyển tiếp.

### 10.4. DNS reverse lookup ảnh hưởng hiển thị

Traceroute không có `-n` có thể cố phân giải địa chỉ hop thành hostname bằng PTR. Tên reverse DNS có thể cũ, sai, hoặc gợi ý vị trí địa lý không chính xác. **Hostname của hop không phải bằng chứng cấu hình route.** Khi chẩn đoán ban đầu, ghi IP số và thời điểm trước, sau đó mới dùng reverse DNS như thông tin bổ sung.

## 11. Bốn tình huống thực tế để luyện cách suy luận

### Tình huống A — Hop 4 `* * *` nhưng ứng dụng hoàn toàn bình thường

**Quan sát giả định:**

~~~text
Traceroute: 1,2,3 trả lời; 4 = * * *; 5,6,đích trả lời.
TCP đến dịch vụ 443: thành công.
HTTPS GET /health: HTTP 200, thời gian phản hồi ổn định.
~~~

**Kết luận:** traceroute không nhận phản hồi tại hop 4; hiện không có bằng chứng lưu lượng ứng dụng bị chặn ở đó. Giả thuyết đáng xét là rate limit, CoPP hoặc phản hồi ICMP bị lọc. **Không đổi route hoặc khởi động lại router** chỉ để bỏ dấu sao; chỉ xem log/counter nếu có lý do điều tra thêm.

### Tình huống B — `mtr` báo 70% loss ở hop 5, 0% tới đích

**Quan sát giả định:** sau 100 probe, hop 5 trả lời khoảng 30 probe, còn đích đáp ứng 100 probe đo tới nó; client chạy ứng dụng ổn định. Trong khoảng lấy mẫu, RTT tại hop 5 cũng dao động mạnh nhưng đích ổn định.

**Kết luận:** bằng chứng phù hợp với việc hop 5 ưu tiên thấp/giới hạn ICMP dành cho chính nó. **Không báo cáo «đường truyền mất 70% packet»**. Nếu người dùng thật vẫn phản ánh lỗi từng thời điểm khác, phải thu mẫu trong lúc lỗi và đối chiếu packet TCP/UDP của ứng dụng.

### Tình huống C — Từ hop 7 trở đi tối hoàn toàn, nhưng TCP/443 thành công

**Quan sát giả định:** UDP traceroute dừng hiển thị từ hop 7; TCP traceroute cổng 443 tới đích và `curl` lại kết nối được.

**Kết luận:** phù hợp chính sách chặn UDP probe hoặc ICMP trả về trên một phần tuyến. Điều này không chứng minh phần sau hop 7 hỏng. Cần xác định traceroute mode, ACL/WAF/firewall liên quan và tiếp tục kiểm ứng dụng theo TCP/443.

### Tình huống D — Từ hop 6 trở đi `*` và ứng dụng cũng timeout

**Quan sát giả định:** TCP SYN phát từ client; server không nhìn thấy SYN khi chụp đúng interface; firewall giữa chặng 5 và 6 có counter drop trùng 5-tuple và timestamp. Client không nhận phản hồi TCP.

**Kết luận:** giờ đây có bằng chứng mạnh hơn về **điểm chặn liên quan đến chặng firewall**. Dấu sao chỉ gợi hướng; log/capture và thiết kế ACL mới quyết định khắc phục. Nếu server lại thấy SYN và đã phát SYN-ACK, phải chuyển điều tra sang **đường về**, không khẳng định chiều đi đứt tại hop 6.

## 12. Quy trình chẩn đoán theo bằng chứng

~~~mermaid
flowchart TD
    A["Ghi nguồn gọi, FQDN/IP, đích thực và thời điểm"] --> B["Xác nhận route, IPv4/IPv6, proxy/VPN, cổng dịch vụ"]
    B --> C["Chạy traceroute với mode và timeout được ghi rõ"]
    C --> D{"Có hop * hoặc RTT cao?"}
    D -- "Có" --> E["Xem hop sau và đích, so mất gói/RTT theo nhiều lượt"]
    D -- "Không" --> F["Vẫn kiểm giao dịch thực nếu người dùng báo lỗi"]
    E --> G["Thử đúng TCP/UDP dịch vụ, TLS/HTTP và log"]
    F --> G
    G --> H{"Giao dịch thực có lỗi phù hợp không?"}
    H -- "Không" --> I["Đánh dấu hop im lặng là giới hạn phép đo; không tự kết luận đứt tuyến"]
    H -- "Có" --> J["Capture/log hai chiều, đối chiếu hop, ACL, route, NAT, MTU, ECMP"]
    J --> K["Khoanh vùng vị trí và nguyên nhân có thể chứng minh"]
~~~

Một lần điều tra nên tiến hành như sau:

1. **Xác định đúng giao dịch:** nguồn máy/pod/VPN, IP nguồn, tên/IP đích thực sự, protocol và port. Ghi FQDN/A/AAAA vì hostname có thể trả nhiều IP/CDN.
2. **Giữ nguyên điều kiện đo:** cùng mạng, cùng thời điểm gần nhau, thống nhất số probe, timeout, giao thức traceroute; ghi phiên bản công cụ và quyền.
3. **Đọc traceroute như tập phản hồi probe:** đánh dấu hop không trả lời, hop sau có trả lời, RTT bất thường; tách «hạn chế phản hồi ICMP» khỏi «mất gói chuyển tiếp».
4. **Kiểm đích bằng giao thức người dùng đang dùng:** TCP/443, UDP/443 hoặc kết nối cụ thể; đối chiếu TLS/HTTP status, request ID và log ứng dụng. Không dùng mỗi ping làm tiêu chuẩn.
5. **Nếu ứng dụng lỗi, thêm điểm quan sát:** packet capture client/server, ACL/firewall counters, NAT state, route hai hướng, tunnel/VRF và ECMP. Cần tìm chặng có gói đi vào nhưng không đi ra hoặc bị từ chối với bằng chứng rõ.
6. **Ghi nhận giả thuyết và mức chắc chắn:** «hop 6 không trả lời ICMP» là quan sát; «FW-A drop SYN tới port 443, log trùng timestamp và 5-tuple» mới là bằng chứng cụ thể hơn.
7. **Chỉ điều chỉnh theo nguyên nhân được xác nhận** và kiểm chứng lại giao dịch thật, không làm yếu CoPP/firewall hoặc tăng quyền capture tràn lan.

## 13. Bài tập tự đánh giá và lời giải

| Dữ liệu quan sát | Câu hỏi | Trả lời hợp lý |
| --- | --- | --- |
| Hop 3 `* * *`, hop 4–8 trả lời và đích HTTP 200 | Đứt đường ở hop 3? | **Không có cơ sở.** Chỉ probe TTL=3 không nhận phản hồi; kiểm chính sách ICMP nếu cần |
| `mtr` hop 5 loss 90%, đích loss 0% | Có 90% packet loss qua hop 5? | **Chưa chứng minh.** Nghi ICMP rate limiting/control plane hop 5 |
| RTT hop 2 = 400 ms, hop 3 và đích = 15 ms | Router hop 2 đang thêm 400 ms latency? | **Không suy ra như vậy.** RTT tới phản hồi của hop 2 khác RTT forward qua nó |
| Tất cả `*` từ hop 4, nhưng `curl` tới HTTPS tốt | Có cần sửa routing? | Không chỉ vì traceroute; thử protocol khác, kiểm ICMP filtering và đường ứng dụng |
| Tất cả `*` từ hop 4, TCP cũng timeout | Có chắc đứt tại router hop 4? | Chưa. Bắt gói/log client, server và thiết bị trung gian để xác định điểm rơi |
| Linux UDP traceroute lỗi, TCP traceroute/443 thành công | Mâu thuẫn? | Không. Protocol/port khác có thể bị chính sách firewall và ECMP xử lý khác |
| Traceroute hai chiều hiển thị hai tuyến khác nhau, dịch vụ tốt | Phải ép route đối xứng? | Không. Định tuyến bất đối xứng có thể là thiết kế bình thường |
| ICMPv4 type 3 code 3 từ đích với UDP traceroute | Đích không vào được? | Thường là **Port Unreachable** biểu thị UDP probe tới đích/cổng không mở |
| ICMPv6 type 3 từ router | Có phải Destination Unreachable? | Không: **ICMPv6 type 3 là Time Exceeded**; type khác ICMPv4 |
| `tracepath` gợi ý PMTU thấp, TCP handshake được nhưng tải dữ liệu lớn treo | Nghi gì tiếp? | Kiểm path MTU, tunnel overhead, ICMP Packet Too Big/fragmentation needed và packet capture; không quy trực tiếp cho hop `*` |

### Mẫu báo cáo hiện trường

~~~text
Thời gian và timezone:
Nguồn gọi (host/container/pod/VPN), IP nguồn, interface:
FQDN và IP đích thực tế (A/AAAA), protocol, port, proxy nếu có:
Công cụ / phiên bản / chế độ UDP-ICMP-TCP / TTL max / timeout / probe count:
Kết quả traceroute/mtr (đính kèm nguyên văn, ghi hop *):
Kết quả TCP/UDP/TLS/HTTP thật, thời gian, request ID:
So RTT/loss ở hop trước, hop * và hop sau/đích:
Route đi/về, tunnel, NAT, ECMP/PBR hoặc firewall có liên quan:
Capture/log/counter với vị trí, hướng, 5-tuple và timestamp:
Điều đã quan sát:
Điều đã chứng minh:
Giả thuyết chưa kiểm chứng và phép đo tiếp theo:
Điều chỉnh được phê duyệt, kết quả sau điều chỉnh và phương án quay lui:
~~~

## 14. Điều cần ghi nhớ

**Hop không phản hồi trong traceroute là một giới hạn của phép đo phản hồi, không mặc nhiên là điểm đứt của mạng.** Router có thể tiếp tục forward lưu lượng dù không gửi ICMP Time Exceeded; firewall có thể chặn riêng probe; ECMP, đường về, MPLS và tunnel có thể làm danh sách hop khó đọc.

Hãy quan sát **hop sau và đích**, so probe theo nhiều lượt, phân biệt RTT của ICMP với độ trễ ứng dụng, rồi kiểm kết nối **đúng IP, protocol và port người dùng đang dùng**. Nếu dịch vụ thật có lỗi, dùng route, packet capture và log hai chiều để tìm vị trí gói bị mất hoặc bị chặn. Kết luận dựa trên **gói thực tế và nguyên nhân được chứng minh**, không dựa vào một dòng `* * *`.
