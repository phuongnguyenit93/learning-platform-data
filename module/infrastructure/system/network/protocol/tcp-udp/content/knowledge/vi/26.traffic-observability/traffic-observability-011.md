# Ẩn danh và lưu trữ tệp PCAP phục vụ phân tích

Tệp PCAP/PCAPNG ghi lại packet tại một điểm quan sát của mạng. Nó có thể chứa địa chỉ IP, MAC, port, tên miền, thời điểm giao tiếp, metadata TLS và cả payload ứng dụng. Vì vậy, capture hữu ích cho chẩn đoán TCP/UDP nhưng cũng có thể chứa thông tin cá nhân, thông tin nội bộ, cookie, token hoặc dữ liệu nghiệp vụ.

Quy trình tốt cần giảm dữ liệu thu thập ngay từ đầu, bảo vệ bản capture gốc, tạo bản đã ẩn danh khi cần chia sẻ và kiểm tra bản đã xử lý trước khi phát hành. Chỉ đổi địa chỉ IP trong packet chưa đủ để bảo đảm riêng tư: payload, DNS, timestamp, tên interface, metadata PCAPNG và TLS key log cũng có thể tiết lộ thông tin.

## 1. PCAP và PCAPNG lưu những gì?

PCAP là định dạng capture packet phổ biến, thường lưu thông tin timestamp, độ dài packet và byte đã bắt được. PCAPNG là định dạng capture thế hệ mới hơn, hỗ trợ nhiều interface trong cùng file và thêm metadata theo từng section/interface/packet.

| Định dạng | Đặc điểm | Cần lưu ý về riêng tư |
| --- | --- | --- |
| PCAP | Định dạng đơn giản, được nhiều công cụ hỗ trợ; thường gắn với một link-layer type trong file | Packet bytes và timestamp vẫn có thể chứa dữ liệu nhạy cảm |
| PCAPNG | Có section/interface blocks, metadata, comments, name-resolution information và có thể chứa Decryption Secrets Block | Metadata bổ sung có thể tiết lộ interface, hostname, capture context hoặc TLS secrets |

PCAP và PCAPNG không tự mã hóa dữ liệu. Ai có quyền đọc file có thể phân tích các packet đã lưu. Với PCAPNG, cần kiểm tra cả các block metadata và secrets; một file capture có thể chứa TLS key log nếu người dùng chủ động đưa secrets vào file.

## 2. Những dữ liệu nhạy cảm có thể xuất hiện trong capture

Ngay cả khi payload đã mã hóa, packet capture vẫn có thể tiết lộ nhiều thông tin:

- **Địa chỉ mạng:** IP nguồn/đích, MAC, VLAN ID, subnet và cấu trúc mạng nội bộ.
- **Port và giao thức:** dịch vụ đang chạy, loại ứng dụng, mô hình kết nối và cổng quản trị.
- **Tên và metadata:** DNS query/response, hostname, TLS certificate metadata, SNI trong các trường hợp có thể quan sát, DHCP option, SSID hoặc tên interface.
- **Payload không mã hóa:** HTTP header/body, cookie, Authorization header, DNS nội bộ, thông tin đăng nhập hoặc dữ liệu nghiệp vụ.
- **Mẫu thời gian:** thời điểm làm việc, tần suất truy cập, thời lượng phiên và quan hệ giữa các hệ thống.
- **Thông tin giải mã:** TLS key log hoặc secrets được nhúng trong PCAPNG có thể cho phép giải mã traffic tương ứng.

Capture chỉ chứa header vẫn có thể nhạy cảm. Ví dụ, danh sách IP nội bộ và thời điểm kết nối có thể tiết lộ topology, vai trò server hoặc hoạt động của một người dùng.

## 3. Giảm dữ liệu trước khi capture

Ẩn danh hiệu quả nhất bắt đầu bằng việc không thu thập dữ liệu không cần thiết. Trước khi bắt gói, xác định câu hỏi chẩn đoán và chỉ lấy phạm vi cần thiết:

1. Chọn đúng interface và hướng traffic.
2. Dùng capture filter để giới hạn host, subnet, protocol hoặc port liên quan.
3. Chỉ capture trong khoảng thời gian cần thiết.
4. Chọn snap length phù hợp; nếu chỉ cần header, có thể không cần lưu toàn bộ payload.
5. Tránh capture trên interface chứa traffic của nhiều tenant/người dùng nếu có điểm capture hẹp hơn.
6. Chỉ thu TLS secrets hoặc payload đầy đủ khi có phê duyệt và nhu cầu điều tra cụ thể.

Ví dụ capture TCP 443 với snap length giới hạn:

```bash
sudo tcpdump -i eth0 -nn -s 128 -C 100 -W 10 \
  -w /var/lib/pcap/edge.pcap 'tcp port 443'
```

Trong ví dụ:

- `-i eth0` chọn interface.
- `-nn` không phân giải địa chỉ và port thành tên, giúp output dễ đối chiếu và tránh lookup phụ.
- `-s 128` chỉ lưu tối đa 128 byte đầu mỗi packet; đây là ví dụ giảm payload, không phải giá trị phù hợp cho mọi phân tích.
- `-C 100` xoay file khi đạt ngưỡng kích thước khoảng 100 MB.
- `-W 10` giới hạn vòng file; khi dùng với file-size rotation, file cũ có thể bị ghi đè khi vòng quay đầy.
- `'tcp port 443'` là capture filter BPF, giới hạn packet được ghi vào file.

Snap length nhỏ có thể làm mất phần payload cần thiết để phân tích, và không bảo đảm mọi bí mật đều bị loại: thông tin nhạy cảm có thể nằm ngay trong các byte đầu. Capture filter cũng phải được chọn đúng; lọc quá rộng có thể thu dữ liệu không liên quan, lọc quá hẹp có thể bỏ mất packet cần điều tra.

## 4. Capture filter khác display filter

Đây là khác biệt quan trọng khi bảo vệ dữ liệu:

| Loại filter | Áp dụng khi nào? | Có loại packet khỏi file đã lưu không? |
| --- | --- | --- |
| Capture filter (BPF) | Trước hoặc trong lúc capture | Có; packet không khớp filter sẽ không được ghi vào capture |
| Display filter của Wireshark | Khi mở và xem file | Không; nó chỉ ẩn packet khỏi giao diện, dữ liệu vẫn còn trong file |

Ví dụ `tcp port 443` dùng làm capture filter có thể giới hạn packet được ghi. Còn display filter `tcp.port == 443` trong Wireshark chỉ thay đổi packet đang hiển thị; gửi file đó cho người khác vẫn có thể gửi toàn bộ packet ban đầu.

Không dùng display filter như một công cụ ẩn danh. Muốn loại packet khỏi bản chia sẻ, cần tạo một file dẫn xuất mới bằng công cụ trích xuất/chỉnh sửa capture hoặc pipeline xử lý dữ liệu, sau đó kiểm tra file kết quả.

## 5. Ẩn danh địa chỉ IP

Địa chỉ IP thường là trường đầu tiên cần xem xét khi chia sẻ capture. Có nhiều chiến lược, tùy mục tiêu phân tích:

| Phương pháp | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- |
| Thay bằng địa chỉ giả cố định theo mapping | Giữ được quan hệ cùng host giữa các packet | Mapping table phải được bảo vệ; mapping có thể bị suy ra nếu lộ quy tắc |
| Pseudonymization bằng khóa bí mật | Cùng địa chỉ luôn ra cùng token trong phạm vi khóa, hỗ trợ tương quan flow | Không tự giữ cấu trúc subnet; cần bảo vệ khóa và kiểm soát va chạm |
| Prefix-preserving anonymization | Có thể giữ quan hệ prefix/subnet để phân tích topology | Vẫn tiết lộ một phần cấu trúc mạng; không đồng nghĩa ẩn danh tuyệt đối |
| Thay ngẫu nhiên từng packet | Có thể che địa chỉ trực tiếp | Phá tương quan flow, TCP handshake, NAT mapping và phân tích hai chiều |
| Xóa trường hoặc loại packet | Giảm dữ liệu nhạy cảm rõ rệt | Có thể làm mất ngữ cảnh hoặc khiến packet không còn giải mã được |

Nếu cần phân tích một TCP stream, nên dùng mapping nhất quán cho cùng một IP trong toàn bộ capture và cả hai chiều. Thay địa chỉ ngẫu nhiên từng packet làm một connection trông như nhiều endpoint khác nhau, phá hỏng việc ghép flow.

Không nên dùng hash không khóa đơn giản cho IP nếu cần chống suy đoán. Không gian IPv4 nhỏ có thể bị dò từ điển. Dùng cơ chế pseudonymization có khóa hoặc mapping được quản lý; lưu khóa/mapping riêng với capture và chỉ cấp quyền cho người thực sự cần khả năng đảo ngược.

## 6. Ẩn danh MAC, port và định danh mạng

Địa chỉ MAC có thể nhận diện nhà sản xuất qua OUI và tiết lộ thiết bị cụ thể. VLAN ID, DHCP client identifier, hostname, SSID, interface name và các identifier trong giao thức nội bộ cũng có thể tiết lộ topology.

Các lựa chọn xử lý:

- Thay MAC bằng mapping ổn định theo capture nếu cần theo dõi cùng thiết bị qua nhiều packet.
- Xóa hoặc ánh xạ hostname, DHCP identifiers, SSID và interface descriptions.
- Giữ VLAN/subnet chỉ khi cần phân tích đường đi; nếu không, tổng quát hóa hoặc pseudonymize.
- Cân nhắc port: giữ port dịch vụ đã biết nếu cần nhận diện protocol, nhưng ánh xạ ephemeral port để giảm khả năng liên kết phiên/người dùng.
- Nếu cần giữ quan hệ source/destination port, dùng mapping nhất quán trong file thay vì thay độc lập từng packet.

Giữ một phần metadata để bảo toàn khả năng phân tích luôn là trade-off. Ví dụ, giữ OUI có thể giúp xác định vendor của thiết bị nhưng cũng tiết lộ loại thiết bị; giữ VLAN ID có thể giúp phát hiện routing issue nhưng tiết lộ phân đoạn mạng.

## 7. Xử lý payload và dữ liệu ứng dụng

Payload có thể chứa dữ liệu nhạy cảm ngay cả khi header đã được ẩn danh. Một số ví dụ:

- HTTP plaintext: cookie, token, header xác thực, query string và nội dung form.
- DNS: tên miền nội bộ, tên máy, tên dịch vụ và truy vấn người dùng.
- Giao thức quản trị: username, cấu hình, lệnh hoặc thông tin thiết bị.
- SMB/file transfer: tên file, metadata và nội dung file.
- Giao thức tùy biến: request ID, email, account ID hoặc dữ liệu nghiệp vụ.

Các biện pháp:

1. Không capture payload nếu header đủ để trả lời câu hỏi.
2. Dùng snap length phù hợp để giới hạn phần payload được lưu, đồng thời kiểm tra có còn lộ thông tin ở phần đầu không.
3. Nếu phải chia sẻ payload, dùng parser theo giao thức để loại hoặc thay field nhạy cảm; tránh thay byte tùy tiện trong packet nhị phân.
4. Nếu payload được mã hóa, không đưa key log hoặc secrets vào bản chia sẻ trừ khi đã có phê duyệt riêng.
5. Xác minh bản đã xử lý bằng cách tìm lại các mẫu dữ liệu nhạy cảm đã biết và kiểm tra parser/flow còn hoạt động.

Không thể ẩn danh payload mã hóa bằng cách thay vài byte ciphertext. Thao tác đó thường làm hỏng authentication tag hoặc integrity check. Nếu cần ẩn danh nội dung sau giải mã, phải xử lý ở lớp ứng dụng trong môi trường được kiểm soát, rồi tạo artifact chia sẻ phù hợp.

## 8. Timestamp và dữ liệu có thể liên kết

Timestamp giúp phân tích RTT, retransmission, ordering và tương quan giữa nhiều capture. Nhưng thời điểm chính xác có thể tiết lộ lịch làm việc, hoạt động của người dùng hoặc thời gian xảy ra sự kiện nhạy cảm.

Một số cách giảm rủi ro:

- Dịch toàn bộ timestamp theo cùng một offset để giữ khoảng thời gian tương đối nhưng che ngày/giờ tuyệt đối.
- Giảm độ chính xác timestamp nếu chỉ cần phân tích theo giây hoặc phút.
- Loại bỏ timestamp tuyệt đối trong bản báo cáo và chỉ giữ latency đã tính.
- Không thêm jitter độc lập tùy tiện nếu cần phân tích RTT hoặc thứ tự packet; nó có thể làm sai quan hệ thời gian.

Nếu cần đối chiếu nhiều capture, dùng cùng offset hoặc cùng quy tắc dịch thời gian cho các file liên quan. Ghi lại quy tắc trong manifest để người phân tích hiểu các mốc thời gian đã được biến đổi.

## 9. Ẩn danh phải giữ tính nhất quán của packet

Thay đổi header packet có thể làm checksum không còn hợp lệ. Ví dụ, TCP/UDP checksum bao gồm pseudo-header IP, nên đổi địa chỉ IP có thể yêu cầu tính lại checksum transport. Với IPv4, đổi địa chỉ còn ảnh hưởng header checksum của IP.

Khi xử lý capture, cần chú ý:

- Cập nhật IPv4 header checksum sau khi đổi địa chỉ IPv4.
- Tính lại TCP/UDP checksum khi thay địa chỉ hoặc port có liên quan.
- Cập nhật length field nếu payload hoặc cấu trúc packet thay đổi.
- Giữ mapping nhất quán cho cùng endpoint trong cả hai chiều.
- Kiểm tra TCP sequence/acknowledgment và protocol framing nếu payload bị thay đổi độ dài.
- Không sửa ciphertext TLS như thể đó là văn bản thường; dữ liệu có thể không còn vượt qua integrity check.

Một số công cụ chuyên dụng như `tcprewrite` hỗ trợ rewrite địa chỉ/field packet và cập nhật checksum theo chức năng của chúng. `editcap` hữu ích cho các thao tác như trích xuất, chia file hoặc thay đổi snap length, nhưng không nên mặc định rằng một lệnh lọc packet đã ẩn danh đầy đủ mọi metadata/payload. Chọn công cụ theo loại field cần xử lý và xác minh output.

## 10. Quy trình tạo bản capture đã ẩn danh

Một quy trình có thể lặp lại:

1. **Giữ bản gốc:** lưu capture gốc vào vùng hạn chế quyền truy cập; không sửa trực tiếp bản này.
2. **Tạo bản làm việc:** sao chép sang vùng xử lý riêng với quyền đọc/ghi giới hạn.
3. **Xác định dữ liệu cần giữ:** IP, port, timestamp, payload, VLAN hoặc metadata nào thực sự cần cho câu hỏi phân tích.
4. **Áp dụng mapping:** pseudonymize IP/MAC/port/identifier nhất quán; xử lý payload bằng parser phù hợp nếu cần.
5. **Loại secrets và metadata nhạy cảm:** kiểm tra TLS key log, comments, interface names, name-resolution records và các PCAPNG blocks.
6. **Kiểm tra cấu trúc:** mở bản dẫn xuất bằng Wireshark/tshark; kiểm tra packet count, protocol decode, checksums, flow direction và TCP stream.
7. **Kiểm tra rò rỉ:** tìm lại IP, hostname, token, cookie, email hoặc chuỗi nhạy cảm đã biết; kiểm tra cả metadata ngoài packet.
8. **Ghi manifest:** mô tả capture point, filter, snaplen, thời gian, tool/version và các phép biến đổi đã áp dụng.
9. **Tạo hash:** tính SHA-256 cho bản gốc và bản dẫn xuất riêng biệt; lưu hash trong manifest hoặc hệ thống quản lý evidence.
10. **Chia sẻ bản dẫn xuất:** chỉ cấp cho người nhận được phép và qua kênh truyền an toàn.

Ẩn danh không phải lúc nào cũng hoàn toàn không thể đảo ngược. Nếu cần giữ mapping để tương quan các capture trong tương lai, hãy coi mapping/key là dữ liệu nhạy cảm và lưu riêng với quyền hạn nghiêm ngặt.

## 11. Lưu trữ capture gốc an toàn

Capture gốc nên được quản lý như dữ liệu nhạy cảm hoặc evidence kỹ thuật:

- Lưu trong thư mục hoặc object storage có quyền truy cập tối thiểu.
- Mã hóa at rest bằng cơ chế quản lý khóa của tổ chức hoặc nền tảng lưu trữ.
- Dùng TLS/SSH hoặc kênh truyền được phê duyệt khi chuyển file.
- Bật audit log cho truy cập, tải xuống, thay đổi quyền và xóa.
- Giữ bản gốc read-only hoặc immutable khi yêu cầu điều tra/forensics cần bảo toàn evidence.
- Tách TLS key log, mapping key và secret material khỏi PCAP; nếu phải lưu cùng file PCAPNG, phân loại và bảo vệ file ở mức nhạy cảm tương ứng.
- Không gửi capture chứa dữ liệu thật lên dịch vụ phân tích công cộng hoặc chia sẻ rộng qua chat/email không được phê duyệt.

Hash SHA-256 giúp kiểm tra file có thay đổi so với thời điểm tạo hash hay không. Hash không mã hóa file, không chứng minh nội dung đã được ẩn danh và không thay thế access control.

## 12. Retention, rotation và xóa an toàn

Capture có thể tăng rất nhanh. Cần định nghĩa thời hạn lưu theo mục đích:

| Loại capture | Chính sách tham khảo |
| --- | --- |
| Capture ngắn để debug thường ngày | Giữ trong thời gian ngắn đủ để xác nhận và đóng ticket |
| Capture phục vụ incident | Giữ theo quy trình incident/evidence và yêu cầu pháp lý của tổ chức |
| Capture đã ẩn danh dùng cho nghiên cứu | Giữ theo mục đích đã phê duyệt, kiểm tra khả năng tái nhận diện |
| Capture có secrets hoặc payload nhạy cảm | Hạn chế tối đa người truy cập và thời gian lưu; xóa theo quy trình được kiểm soát |

Ring buffer giúp giới hạn dung lượng nhưng thường ghi đè file cũ khi vòng quay đầy. Nó phù hợp cho giám sát liên tục nếu đã xác định rõ cửa sổ lưu; không phù hợp để làm kho evidence duy nhất nếu file có thể bị ghi đè trước khi được bảo toàn.

Khi hết retention, xóa file theo quy trình của hệ thống lưu trữ. Với SSD, snapshot, backup và object storage versioning, xóa một file đơn lẻ có thể không xóa mọi bản sao vật lý/ngầm. Cần áp dụng retention lifecycle và quy trình crypto-erasure hoặc secure deletion phù hợp với nền tảng, đồng thời kiểm tra bản sao lưu.

## 13. Ví dụ capture có rotation và quyền truy cập hạn chế

Ví dụ Linux tạo thư mục chỉ root đọc được rồi capture TCP 443 theo vòng file:

```bash
sudo install -d -m 0700 /var/lib/pcap/restricted

sudo tcpdump -i eth0 -nn -s 128 -C 100 -W 10 \
  -w /var/lib/pcap/restricted/edge.pcap 'tcp port 443'
```

Lưu ý:

- Quyền `0700` giới hạn truy cập thư mục cho owner; cần quản lý user/service chạy capture và nhóm vận hành theo policy.
- `-C 100 -W 10` tạo vòng file giới hạn dung lượng; file cũ có thể bị ghi đè khi vòng quay đầy.
- `-s 128` là snap length ví dụ; tăng hoặc giảm theo mục tiêu và dữ liệu cần phân tích.
- Capture filter giới hạn traffic được ghi nhưng không tự ẩn danh IP, metadata hoặc payload còn lại.

Với `dumpcap`, có thể dùng ring buffer theo thời gian:

```bash
sudo dumpcap -i eth0 -f 'tcp port 443' -s 128 \
  -b duration:300 -b files:12 \
  -w /var/lib/pcap/restricted/edge.pcapng
```

Ví dụ này xoay file theo khoảng thời gian và số file tối đa. Hãy kiểm tra `dumpcap --help` của phiên bản đang dùng và xác nhận quyền thư mục, dung lượng đĩa, hành vi ghi đè trước khi chạy trong production.

## 14. Kiểm tra file và tạo manifest

`capinfos` có thể hiển thị thông tin tổng quát về capture như thời gian bắt đầu/kết thúc, packet count và file size:

```bash
capinfos -a -e -c -s edge.pcapng
```

Tính hash:

```bash
sha256sum edge.pcapng
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\edge.pcapng -Algorithm SHA256
```

Một manifest nên ghi các trường:

| Trường | Ví dụ nội dung |
| --- | --- |
| Capture ID | Mã incident hoặc mã công việc |
| Capture point | Router biên, server interface hoặc mirror port |
| Interface/link type | Tên interface và loại link-layer |
| Capture filter | BPF filter đã dùng |
| Snap length | Số byte tối đa lưu cho mỗi packet |
| Start/end time | Timestamp kèm timezone và quy tắc đã dịch nếu anonymized |
| Tool/version | tcpdump, dumpcap, Wireshark và phiên bản |
| Packet/drop counters | Số packet ghi được và số packet bị capture engine drop nếu có |
| Transformations | IP/MAC/port/payload/time mapping đã áp dụng |
| Hash | SHA-256 của bản gốc và bản dẫn xuất |
| Retention/classification | Mức nhạy cảm, owner và ngày hết hạn |

Hash bản gốc và bản dẫn xuất phải được lưu riêng. Nếu thay đổi file đã ẩn danh, tạo hash mới và cập nhật manifest; không ghi đè hash của artifact trước đó.

## 15. Kiểm tra bản đã ẩn danh trước khi chia sẻ

Trước khi gửi file cho người khác, hãy kiểm tra ít nhất:

1. Mở file bằng Wireshark hoặc `tshark` để chắc chắn file đọc được.
2. Kiểm tra số packet, timestamp và protocol decode có phù hợp với mục tiêu phân tích.
3. Xác nhận cùng IP/MAC/port được ánh xạ nhất quán ở cả hai chiều.
4. Kiểm tra IPv4/TCP/UDP checksum sau khi rewrite; chú ý checksum offload có thể làm capture tại host hiển thị checksum chưa được NIC tính xong.
5. Kiểm tra TCP stream, sequence/ACK và payload framing có còn đủ để phân tích không.
6. Tìm các địa chỉ, hostname, cookie, token, email hoặc chuỗi nhạy cảm đã biết.
7. Kiểm tra PCAPNG comments, interface names, name-resolution blocks và Decryption Secrets Blocks.
8. Xác nhận timestamp đã được xử lý theo đúng quy tắc và manifest mô tả chính xác.
9. Tính hash cho file dẫn xuất cuối cùng.
10. Mở lại đúng file sẽ chia sẻ, không chỉ kiểm tra file trung gian trước bước cuối.

Việc kiểm tra không thể chứng minh tuyệt đối rằng file không còn dữ liệu nhạy cảm. Cần kết hợp data minimization, parser-aware sanitization, rà soát metadata và quy trình phê duyệt trước khi chia sẻ.

## 16. Các lỗi thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Chỉ dùng display filter rồi chia sẻ file | Packet bị ẩn vẫn còn nguyên trong capture | Tạo file dẫn xuất bằng capture/extract filter hoặc công cụ xử lý file |
| Chỉ thay IP nhưng giữ payload | Token, hostname, cookie hoặc dữ liệu cá nhân vẫn lộ | Rà soát payload theo giao thức và loại field nhạy cảm |
| Thay IP không nhất quán | Mất tương quan hai chiều và flow | Dùng mapping ổn định trong toàn bộ capture |
| Rewrite IP/port nhưng không sửa checksum | Packet decode hoặc phân tích transport sai | Dùng công cụ hỗ trợ checksum repair và xác minh output |
| Dùng hash IP không khóa | Có thể dò ngược bằng từ điển địa chỉ | Dùng keyed pseudonymization hoặc mapping được bảo vệ |
| Giữ timestamp tuyệt đối | Lộ lịch hoạt động và sự kiện | Dịch thời gian hoặc giảm precision khi phù hợp |
| Để TLS key log trong PCAPNG | Người nhận có thể giải mã traffic | Loại secrets khỏi bản chia sẻ và bảo vệ riêng |
| Chỉ giới hạn snaplen rồi cho rằng đã ẩn danh | Secrets có thể nằm trong phần byte đầu | Kiểm tra payload thực tế và dùng parser-aware sanitization |
| Ring buffer ghi đè evidence | Mất capture cần cho điều tra | Bảo toàn bản cần thiết trước khi vòng quay ghi đè |
| Không có hash/manifest | Khó chứng minh file có bị thay đổi hoặc hiểu ngữ cảnh | Ghi metadata capture và hash từng artifact |

## 17. Những điểm cần nhớ

- PCAP/PCAPNG có thể chứa IP, MAC, port, DNS, payload, timestamp và metadata nhạy cảm; định dạng không tự mã hóa file.
- PCAPNG hỗ trợ metadata và secrets blocks, vì vậy cần kiểm tra comments, interface information và TLS key log.
- Giảm dữ liệu từ lúc capture bằng interface/filter/snaplen và thời gian thu thập tối thiểu.
- Capture filter loại packet khỏi file; display filter chỉ ẩn packet khi xem.
- Ẩn danh IP/MAC/port cần mapping nhất quán để bảo toàn khả năng phân tích flow.
- Payload và timestamp vẫn có thể nhận diện người dùng dù địa chỉ đã được thay.
- Rewrite header cần cập nhật checksum/length phù hợp; kiểm tra lại TCP stream và protocol decode.
- Giữ bản gốc hạn chế quyền truy cập; chia sẻ bản dẫn xuất đã kiểm tra.
- Mã hóa at rest/in transit, access control, audit log và retention lifecycle bảo vệ capture trong suốt vòng đời.
- SHA-256 kiểm tra integrity nhưng không ẩn danh hay mã hóa dữ liệu.
- Ring buffer có thể ghi đè file cũ; bảo toàn evidence trước khi hết cửa sổ lưu.
- Trước khi chia sẻ, kiểm tra packet, metadata, secrets, dữ liệu nhận diện và hash của đúng artifact cuối cùng.
