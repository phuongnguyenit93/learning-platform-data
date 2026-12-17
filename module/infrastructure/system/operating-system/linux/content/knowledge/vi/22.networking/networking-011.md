# Chẩn đoán xung đột địa chỉ và khác biệt giữa lỗi mạng với lỗi ứng dụng

Một website lúc mở được, lúc hiện chứng chỉ lạ có thể liên quan hai máy cùng dùng một địa chỉ. Nó cũng có thể là lỗi DNS, load balancer, cấu hình virtual host hoặc một phiên bản ứng dụng mới. Một dòng “Address already in use” trong log lại có thể chỉ là hai tiến trình muốn bind cùng socket trên một máy.

Các biểu hiện giống nhau không bảo đảm cùng nguyên nhân. Cần giữ đúng endpoint, thời điểm, phạm vi link và giai đoạn thất bại để phân biệt xung đột địa chỉ với lỗi đường đi, kết nối và ứng dụng.

Bài học thuộc chương **Mạng Linux**, dùng Ubuntu làm môi trường quản trị và chẩn đoán máy trạm, máy chủ. Bạn sẽ xây dựng một chuỗi bằng chứng từ địa chỉ/neighbor đến giao thức ứng dụng, xác định mức chắc chắn và chọn bước xử lý đúng phạm vi.

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Nhận diện dấu hiệu xung đột IPv4/IPv6 và phân biệt chúng với bằng chứng đã xác nhận.
- Đối chiếu IP, MAC, interface, VLAN/link, nguồn cấp địa chỉ và thời điểm.
- Đọc ARP/neighbor, trạng thái DAD và log liên quan trên Ubuntu.
- Dùng một phép probe địa chỉ IPv4 có giới hạn khi được cấp quyền, hiểu giới hạn của kết quả không có phản hồi.
- Phân biệt lỗi tên, route, next hop, TCP, TLS, HTTP và nghiệp vụ.
- Kiểm tra listener/phạm vi bind trên server để giải thích trường hợp ping được nhưng dịch vụ không dùng được.
- Ghi một báo cáo chuyển giao rõ điều đã xác nhận và dữ kiện còn thiếu.
- Đề xuất cách xử lý xung đột tại nguồn quản lý địa chỉ thay vì đổi IP ngẫu nhiên hoặc xóa cache liên tục.

Phần thực hành chủ yếu chỉ đọc. Các phép ping, arping và yêu cầu HTTPS gửi lưu lượng thật; chỉ thực hiện trên link/endpoint lab hoặc tài nguyên được phép kiểm tra, với số lượng nhỏ.

Bài không yêu cầu tạo cố ý hai máy cùng IP, phát thông báo ARP giả, tắt DAD, flush toàn bảng neighbor, release lease hay restart dịch vụ đang phục vụ. Các thao tác xử lý được thực hiện sau khi có bằng chứng và kế hoạch riêng.

Các địa chỉ `192.0.2.x`, `198.51.100.x`, `203.0.113.x`, prefix `2001:db8::/32`, tên `app.lab.example` và interface `enp1s0` là minh họa. Thay bằng dữ liệu được cấp trong lab; không chờ địa chỉ tài liệu phản hồi trên Internet.

## 1. Bắt đầu từ triệu chứng có thể kiểm tra

Câu “mạng lỗi” cần được chuyển thành một mô tả quan sát:

| Mô tả ban đầu | Câu hỏi chẩn đoán cụ thể hơn |
|---|---|
| Máy chủ chập chờn | Từ client nào, tới IP/family/cổng nào, trong khoảng nào? |
| Ping được mà web không được | Client web dừng ở tên, TCP, TLS hay HTTP? |
| Có cảnh báo trùng địa chỉ | Cảnh báo của công cụ nào, trên link nào, địa chỉ nào? |
| IP đổi MAC | Có cùng link và cùng thời điểm không, có HA/proxy theo thiết kế không? |
| Address already in use | Lỗi bind socket của tiến trình hay bằng chứng duplicate IP trên link? |
| Website trả nội dung khác | Có cùng hostname, IP, proxy, backend và phiên người dùng không? |

Một mô tả hữu ích:

> Từ client Ubuntu A trên VLAN lab, ba lần truy cập HTTPS tới hostname B lúc 10:05–10:06 có hai lần TLS thành công và một lần lỗi tên trong chứng chỉ. Cả ba lần đã ghi IP đích thực tế. Chưa xác định có xung đột IP hay lỗi chọn backend.

Mô tả này giữ được phần chưa biết, không biến giả thuyết đầu tiên thành nguyên nhân.

### Ba mức diễn đạt

- **Dấu hiệu**: mapping của một IP thay đổi giữa MAC A và MAC B trong mẫu.
- **Giả thuyết**: có hai host đang dùng cùng IP hoặc có chuyển giao HA.
- **Kết luận được xác nhận**: hai host đã được nhận diện, cùng link, cùng lúc dùng IP đó ngoài thiết kế; bằng chứng cấu hình và trao đổi phù hợp.

Nếu mới có một dấu hiệu, ghi mức đó. Không cần tuyên bố chắc chắn để báo cáo vẫn có ích.

## 2. Xung đột địa chỉ là vấn đề trong phạm vi nào?

Trong mạng IPv4 Ethernet thông thường, hai host độc lập cùng dùng một địa chỉ unicast trên cùng link có thể làm việc ánh xạ và giao nhận không ổn định. Cơ chế phát hiện xung đột IPv4 có dùng ARP để hỗ trợ kiểm tra và nhận biết tình huống này. [RFC 5227 về xung đột địa chỉ IPv4](https://www.rfc-editor.org/rfc/rfc5227.html).

Để đánh giá một “IP trùng”, cần thêm phạm vi:

| Thông tin | Vai trò |
|---|---|
| Family IPv4/IPv6 | Cơ chế phát hiện và quan sát khác nhau |
| Địa chỉ cụ thể | Không chỉ tên DNS |
| Interface/link/VLAN | Xác định miền liên lạc liên quan |
| VRF/namespace/mạng tách biệt | Cùng chuỗi IP ở hai miền riêng có thể hợp lệ |
| Thời điểm sử dụng | Hai bản ghi cũ khác thời điểm chưa chứng minh dùng đồng thời |
| Thiết kế đặc biệt | VIP, anycast hoặc proxy có thể có hành vi được phối hợp |

Hai máy ở hai mạng lab tách biệt cùng dùng `192.0.2.10` chưa đủ để gọi là xung đột tại runtime. Một link-local IPv6 giống chuỗi trên hai link khác nhau cũng cần hiểu scope.

Ngược lại, một máy ảo clone vào đúng VLAN của máy gốc, giữ lại địa chỉ tĩnh, là tình huống đáng điều tra ngay.

### Các nguồn gây xung đột thường gặp

- Khai báo tĩnh một IP vẫn nằm trong phạm vi DHCP có thể cấp cho host khác.
- Clone máy ảo giữ cấu hình địa chỉ/định danh không phù hợp.
- Hai nhóm quản trị cùng phân bổ địa chỉ mà thiếu hồ sơ chung.
- Khôi phục một máy cũ với cấu hình đã được tái sử dụng cho máy khác.
- Cấu hình VIP/HA không đúng làm nhiều node cùng giữ vai trò ngoài thiết kế.
- Nhập nhầm interface, VLAN hoặc namespace khi áp dụng cấu hình.

Đây là danh sách khả năng, không dùng để kết luận nguyên nhân nếu chưa đối chiếu trạng thái.

### Xung đột có thể chỉ ảnh hưởng một phần

Hai host không nhất thiết đều mất mọi kết nối ngay. Một client có cache khác client khác; một phiên TCP đang có và một phiên mới có thể có hành vi khác; cơ chế xác minh neighbor diễn ra theo thời gian.

Vì vậy “từ máy tôi vẫn vào được” không phủ nhận báo cáo của client khác. Cần giữ client/source/time và đối chiếu mapping tại các điểm liên quan.

## 3. Dấu hiệu mạnh và dấu hiệu yếu

| Quan sát | Giá trị bằng chứng |
|---|---|
| Một lần ping timeout | Rất nhiều nguyên nhân; chưa chỉ riêng duplicate |
| Hai client nhận hành vi khác nhau | Cần đối chiếu IP, cache, proxy và thời điểm |
| Neighbor mapping đổi MAC | Dấu hiệu cần điều tra, có thể có chuyển giao hợp lệ |
| ARP cùng IP được công bố từ hai MAC trong cùng cửa sổ | Bằng chứng trực tiếp hơn về nhiều bên trả lời, vẫn xét proxy/HA |
| Log client báo address conflict hoặc DAD failed | Tín hiệu cụ thể cần giữ nguyên ngữ cảnh |
| Hai cấu hình cùng IP | Nguy cơ/cấu hình trùng, chưa chứng minh cả hai đang dùng đồng thời |
| Hai host được xác nhận cùng link, cùng lúc dùng IP ngoài thiết kế | Cơ sở mạnh để xác nhận xung đột |

Không coi packet ARP là chứng thực danh tính. Nó cung cấp thông tin ánh xạ được quan sát; cần hồ sơ thiết bị và trạng thái vận hành để xác định chủ sở hữu.

### Mapping thay đổi có thể hợp lệ

Một gateway dự phòng có thể chuyển vai trò, một NIC có thể được thay, hoặc một cơ chế proxy có thể trả lời thay theo thiết kế.

Trước khi gọi thay đổi MAC là lỗi hay tấn công, đọc hồ sơ HA, lịch bảo trì, thiết bị mạng và vai trò của IP. Trong môi trường có virtual MAC ổn định, chuyển node còn có thể không làm MAC nhìn thấy đổi theo cách bạn dự đoán.

### Cùng MAC cũng chưa đủ để loại trừ

Máy ảo clone hoặc cấu hình tầng liên kết sai có thể tạo tình huống nhận diện khó hơn. Một bảng neighbor đang có đúng một MAC không chứng minh không có bên khác im lặng hoặc chưa xuất hiện trong cửa sổ đo.

Không có phép chụp cache một lần nào cấp một “giấy chứng nhận IP duy nhất vĩnh viễn”. Mức chắc chắn đến từ nhiều bằng chứng phù hợp với khoảng thời gian cần điều tra.

## 4. Thu thập trạng thái trên Ubuntu trước khi sửa

### Ghi định danh của lần quan sát

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
```

Ghi thêm VLAN/link hoặc profile kết nối của lab, VPN, container/namespace và địa chỉ cần điều tra.

Hai lệnh ở hai namespace khác nhau có thể cho hai bức tranh đúng nhưng không thể ghép thành cùng một cache. Nếu không có góc nhìn host đầy đủ, nêu rõ giới hạn quan sát.

### Đọc địa chỉ và route cho endpoint thực tế

Thay interface/IP minh họa bằng dữ liệu thật:

```bash
ip -4 addr show dev enp1s0
ip -6 addr show dev enp1s0
ip -4 route get 192.0.2.40
```

Nếu endpoint ở xa, route có thể chọn một gateway. Khi đó MAC quan sát ở nguồn thường là MAC next hop, không phải MAC của server xa. Không lấy việc gateway đổi mapping làm bằng chứng trực tiếp rằng server xa có duplicate IP.

Nếu route coi đích là trực tiếp do prefix sai, phải xác định lỗi route/prefix trước. Một neighbor FAILED cho đích bị coi on-link nhầm không chứng minh có xung đột.

### Đọc neighbor theo family và interface

```bash
ip -4 neigh show dev enp1s0
ip -6 neigh show dev enp1s0
```

`ip neigh show` hiển thị các mapping và trạng thái neighbor; các nhóm add/delete/flush của cùng công cụ làm thay đổi trạng thái và không thuộc bước này. [Tài liệu ip neighbour](https://man7.org/linux/man-pages/man8/ip-neighbour.8.html).

Ghi địa chỉ, MAC nếu có, interface và trạng thái:

| Trạng thái | Cách dùng trong bài |
|---|---|
| REACHABLE | Có xác nhận reachability gần đây theo cơ chế |
| STALE | Mapping cần được xác minh theo vòng đời; chưa tự là lỗi |
| INCOMPLETE | Chưa hoàn tất phân giải tương ứng |
| FAILED | Việc phân giải/xác minh đã thất bại theo trạng thái quan sát |
| PERMANENT | Mapping cố định do chính sách/cấu hình liên quan |

STALE không chứng minh duplicate. FAILED cũng có thể do link, VLAN, địa chỉ/route sai hoặc neighbor không hiện diện. Một nhãn riêng lẻ không thay thế việc tìm bên nào đang công bố IP.

### Lấy nhiều mẫu cùng ngữ cảnh

Có thể đọc ba lần, mỗi lần ghi timestamp rồi bảng liên quan. Chẳng hạn:

```bash
date --iso-8601=seconds
ip -4 neigh show dev enp1s0
```

Lặp có kiểm soát vào các thời điểm gắn với triệu chứng. Không cần tạo traffic liên tục tốc độ cao. So sánh cùng IP/interface; đừng ghép một MAC ở Wi-Fi với một MAC ở Ethernet thành kết luận cùng link.

Nếu cần chuyển giao, bảng nhỏ có ích hơn một ảnh thiếu thời điểm:

| Thời điểm | Client quan sát | IP | Interface/link | MAC | Trạng thái | Triệu chứng |
|---|---|---|---|---|---|---|
| T0 | A | Địa chỉ đang xét | Phạm vi thật | A | Giá trị thật | Kết quả ứng dụng |
| T1 | A | Cùng địa chỉ | Cùng phạm vi | B hoặc A | Giá trị thật | Kết quả ứng dụng |

## 5. Quan sát ARP trong một cửa sổ ngắn

Khi có quyền capture trên link lab và cần biết ai trả lời cho một IPv4, dùng capture có giới hạn. Ví dụ với GNU timeout và tcpdump có sẵn:

```bash
sudo timeout --signal=INT 15 \
  tcpdump -p -nne -i enp1s0 -c 20 'arp'
```

Lệnh giới hạn theo thời gian và số packet khớp, hiển thị thông tin tầng liên kết để đối chiếu. Nó không ghi file capture và không yêu cầu bật promiscuous mode.

Nếu hết thời gian trước khi đủ 20 packet, ghi đúng số thu được. Exit status do timeout không tự nói mạng bị lỗi. Capture chỉ nhìn các packet công cụ thấy trên interface/filter ấy. [Tài liệu tcpdump](https://man7.org/linux/man-pages/man8/tcpdump.8.html).

### Một mẫu dữ liệu đáng điều tra

Đầu ra được rút gọn và giả định:

```text
10:05:01  ARP Reply 192.0.2.40 is-at 02:00:00:00:00:0a
10:05:03  ARP Reply 192.0.2.40 is-at 02:00:00:00:00:0b
```

Dữ kiện mạnh hơn một timeout: trong cửa sổ đó, cùng địa chỉ được công bố với hai MAC nhìn thấy tại điểm quan sát.

Nhưng còn phải trả lời:

1. Hai thông báo thuộc đúng VLAN/link và có timestamp đáng tin cậy không?
2. IP có vai trò VIP/proxy/HA được thiết kế không?
3. MAC gắn với thiết bị/cổng nào theo hồ sơ quản trị?
4. Hai host có đang dùng IP đồng thời ngoài thiết kế không?
5. Triệu chứng có tương quan với mapping/đường đi tới các host ấy không?

Không gọi đây là tấn công chỉ từ hai dòng ARP. Cũng không bỏ qua dữ kiện chỉ vì ping có một lần thành công.

### Không có packet khớp là kết quả hạn chế

Cache có thể đã có mapping, bên liên quan chưa phát thông báo trong 15 giây, capture có thể ở sai điểm hoặc filter chưa phù hợp lớp đóng gói.

Không flush bảng toàn máy để buộc dữ liệu xuất hiện. Nếu cần một probe nhỏ, xác định đích và quyền trước, giữ rõ nó là bước gửi lưu lượng.

## 6. Một phép kiểm tra IPv4 chủ động có giới hạn

Phần này dùng `arping` của **iputils**. Tên chương trình giống nhau không bảo đảm mọi bản triển khai có cùng ý nghĩa tùy chọn; kiểm tra:

```bash
arping -V
arping -h
```

Nếu chưa có công cụ, việc chuẩn bị package thuộc quy trình quản lý gói của lab. Không tải một binary không rõ nguồn chỉ để làm bài.

### Khi nào dùng DAD mode?

Giả sử quản trị viên lab đã cấp một **địa chỉ ứng viên chưa gán** `192.0.2.40` trên link enp1s0 để kiểm tra trước khi sử dụng. Đã xác nhận interface đúng và có quyền gửi probe tại link ấy.

Phép minh họa:

```bash
sudo arping -D -I enp1s0 -c 3 192.0.2.40
printf 'Exit status: %s\n' "$?"
```

`-D` của iputils chọn chế độ phát hiện địa chỉ trùng, dùng source IP 0.0.0.0 theo cơ chế công cụ. Đây là probe; nó không tự cấu hình địa chỉ ứng viên cho host. [Tài liệu arping](https://man7.org/linux/man-pages/man8/arping.8.html).

### Đọc kết quả theo cả đầu ra và status

Với iputils, DAD mode có thể trả 0 khi không nhận reply theo điều kiện kiểm tra. Tuy nhiên:

- Không có reply chỉ là không có reply quan sát được trong phép thử.
- Nó không chứng minh địa chỉ chưa được phân bổ trong hồ sơ.
- Thiết bị đang tắt, isolation, sai VLAN hoặc lọc phản hồi có thể làm phép thử không thấy bên đang giữ IP.
- Nonzero có thể do phản hồi hoặc lỗi thực thi; phải đọc thông báo, không tự chuyển mọi lỗi thành “đã xác nhận duplicate”.
- Một bên proxy trả lời có thể cần được đối chiếu với thiết kế.

Nếu nhận phản hồi cho địa chỉ ứng viên, giữ IP/MAC/interface/time và dừng việc đưa địa chỉ đó vào dùng cho đến khi xác định chủ sở hữu.

Không dùng “không thấy reply” để tự lấy một IP ngoài phạm vi được cấp. Quản lý phân bổ và probe có vai trò bổ sung, không thay thế nhau.

### Điều không thuộc phép thử này

Không thêm tùy chọn phát công bố unsolicited để tranh quyền sở hữu IP. Không cấu hình tạm địa chỉ lên interface để xem thiết bị khác có mất kết nối hay không.

Bài không yêu cầu kiểm tra cả một dải địa chỉ. Một địa chỉ ứng viên đã được cấp là phạm vi đủ để học cách đọc kết quả.

## 7. Đọc xung đột và DAD của IPv6

IPv6 dùng cơ chế Neighbor Discovery/DAD, không dùng arping IPv4 để xác minh địa chỉ IPv6.

Trên interface thực tế:

```bash
ip -6 addr show dev enp1s0
ip -6 neigh show dev enp1s0
```

Cần phân biệt:

| Đối tượng | Ví dụ trạng thái | Câu hỏi |
|---|---|---|
| Địa chỉ của host | tentative, dadfailed, deprecated | Host đã chuẩn bị/được dùng địa chỉ này thế nào? |
| Neighbor của next hop/đích cùng link | INCOMPLETE, REACHABLE, FAILED | Đã xác minh/phân giải nút kế tiếp thế nào? |

`dadfailed` là dấu hiệu quy trình kiểm tra địa chỉ đã phát hiện điều kiện thất bại; cần giữ địa chỉ, interface và log. `tentative` trong giai đoạn ngắn có thể thuộc quá trình chuẩn bị bình thường.

DAD hỗ trợ kiểm tra trùng trên link theo cơ chế IPv6. Nó không xác minh server xa hay cấp quyền dùng một prefix bất kỳ. [DAD trong RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4).

### Ghi log đúng khoảng thời gian

Có thể xem log kernel và backend thật của interface:

```bash
journalctl -k -b --since "-15 min" --no-pager
journalctl -u systemd-networkd -b --since "-15 min" --no-pager
```

Nếu interface do NetworkManager quản lý, đọc log của NetworkManager tương ứng. Không giả định mọi hệ thống phát cùng một chuỗi thông báo hoặc giữ log đầy đủ.

Các dữ kiện cần đối chiếu gồm địa chỉ được tạo/cấp thế nào, prefix/link đúng không, có clone cấu hình hay chuyển giao nào không và trao đổi NS/NA nhìn thấy ở điểm nào.

### Đừng tắt DAD để ép địa chỉ được sử dụng

Tắt cơ chế bảo vệ không giải quyết chủ sở hữu IP hoặc thiết kế link. Nó có thể đưa một địa chỉ đang có vấn đề vào dùng và làm triệu chứng khó truy nguyên hơn.

Nếu nghi vòng lặp/phản chiếu packet hoặc vấn đề của lớp ảo hóa ảnh hưởng phép phát hiện, cần kiểm tra thiết kế/điểm quan sát theo tài liệu môi trường. Không mặc định mọi thất bại DAD đều do hai máy riêng mà bạn đã nhận diện được.

### Một phép kiểm tra không thấy xung đột chưa phủ nhận toàn bộ lịch sử

Một địa chỉ có thể đã gặp vấn đề trước khi thiết bị kia tắt hoặc sau khi đổi link. Cần giữ cùng khoảng thời gian với sự cố.

Cũng không dùng một link-local cùng chuỗi ở hai link khác nhau như bằng chứng duplicate. Scope và link vẫn là phần bắt buộc của định danh đang xét.

## 8. Lỗi mạng và lỗi ứng dụng không phải hai hộp tuyệt đối

Một giao dịch ứng dụng có thể đi qua nhiều chặng:

```text
Tên ứng dụng
      |
      v
Chọn IP/family
      |
      v
Route và next hop của client
      |
      v
Kết nối tới endpoint hoặc proxy
      |
      v
TLS nếu giao thức sử dụng
      |
      v
HTTP/giao thức ứng dụng
      |
      v
Xác thực, dữ liệu và các dịch vụ phụ thuộc
```

Một lỗi ở chặng sau chứng minh một phần chặng trước đã diễn ra trong phép thử, nhưng không bảo đảm toàn hệ thống mạng không có vấn đề.

Ví dụ HTTP 502 từ reverse proxy cho thấy client đã trao đổi tới một HTTP endpoint. Nguyên nhân phía sau proxy vẫn có thể là không kết nối được upstream, ứng dụng upstream lỗi hoặc một cấu hình khác.

Thay vì tranh luận “thuộc đội mạng hay đội ứng dụng”, xác định:

1. Giao dịch tới được đâu?
2. Endpoint/phía trung gian nào phát lỗi?
3. Kết nối/đường đi ở chặng nào chưa hoàn tất?
4. Ai có dữ liệu của chặng ấy để kiểm tra?

### Bảng diễn giải lỗi theo giai đoạn

| Quan sát | Điều được hỗ trợ | Điều chưa được chứng minh |
|---|---|---|
| Tên không phân giải trong client | Chưa có IP từ cơ chế phân giải đó | Endpoint IP đã hỏng |
| Route lookup không phù hợp | Có vấn đề lựa chọn đường trong ngữ cảnh nguồn | Toàn bộ mạng đích ngừng hoạt động |
| Neighbor next hop FAILED | Có thất bại ở việc phân giải/xác minh neighbor | Chắc chắn duplicate hoặc server xa hỏng |
| TCP connection refused | Có kết quả từ chối ở giai đoạn kết nối | Ping mất hoặc mọi packet đều bị drop |
| TCP timeout | Kết nối chưa hoàn tất trong hạn | Bên nào làm mất/chậm traffic |
| TLS lỗi tên/chứng chỉ | Đã tới giai đoạn TLS với endpoint nào đó | Chính endpoint đó là máy bạn định tới |
| HTTP 401/403/404/405 | Có phản hồi HTTP với ngữ nghĩa cần đọc | Tác vụ nghiệp vụ đã thành công |
| HTTP 5xx | Một HTTP thành phần báo thất bại phía server | Chắc chắn không còn lỗi mạng ở chặng upstream |
| Request nghiệp vụ chậm | Tác động của toàn chuỗi đang có | Chỉ MTU hoặc chỉ CPU là nguyên nhân |

Các thông báo socket như connection refused, timeout hoặc lỗi quyền có ngữ nghĩa khác nhau; cần giữ nguyên thông báo và bối cảnh trước khi phân loại. [Các lỗi kết nối socket trên Linux](https://man7.org/linux/man-pages/man2/connect.2.html).

## 9. Chốt IP và cơ chế phân giải tên

### Quan sát tên trong đúng môi trường client

```bash
getent ahosts app.lab.example
```

`getent` đọc qua cơ chế Name Service Switch; kết quả có thể phụ thuộc hosts, DNS và cấu hình hệ thống tương ứng. Nó không có nghĩa chỉ hỏi một DNS server hoặc liệt kê mọi record có thể có. [Tài liệu getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Ghi IP thật mà client đã kết nối hoặc cố kết nối, không chỉ tên đầu vào. Một hostname có nhiều địa chỉ và client có thể chọn IPv4/IPv6 khác nhau giữa các chương trình.

### IP sai hoặc endpoint khác có thể bắt chước xung đột

Nếu một client đang dùng IP A và client khác dùng IP B, hai chứng chỉ/nội dung khác nhau có thể do split DNS, cache hoặc lựa chọn backend. Chưa cần có duplicate trên cùng link để giải thích.

Ngược lại, cùng IP cũng chưa bảo đảm cùng backend khi có load balancer, anycast hoặc proxy. Cần giữ danh tính TLS, request/context và log của hệ thống có liên quan.

### Đối chiếu từng family

Với client HTTPS trong lab, có thể buộc family để so sánh:

```bash
curl -4 --head --connect-timeout 3 --max-time 8 https://app.lab.example/
curl -6 --head --connect-timeout 3 --max-time 8 https://app.lab.example/
```

Nếu không có địa chỉ family tương ứng, phân biệt lỗi phân giải family với lỗi route/kết nối. Không dùng IPv4 thành công làm bằng chứng IPv6 đã đúng.

Không tắt một family toàn máy chỉ để làm kết quả so sánh gọn hơn.

## 10. Dùng client ứng dụng thay cho suy luận từ ping

### Một yêu cầu HTTPS nhỏ có giới hạn

```bash
curl --head --connect-timeout 3 --max-time 8 https://app.lab.example/
```

Đây là HEAD tới endpoint được phép. Nó có thể nhận 405 nếu server không hỗ trợ phương thức đó; kết quả vẫn là một phản hồi HTTP cần đọc đúng.

Nếu lab cung cấp một endpoint GET kiểm tra chỉ đọc, dùng đúng phương thức/path theo hướng dẫn của ứng dụng. Không gửi thao tác ghi, đăng ký, thanh toán hoặc request nghiệp vụ lặp lại để thử đường mạng.

Ghi nguyên lỗi/timing cần thiết, không chép token/cookie hay thông tin xác thực vào báo cáo.

### Giữ hostname khi chỉ định IP cho lần so sánh

Khi quản trị viên đã xác nhận IP của đúng dịch vụ, có thể dùng một phép đối chiếu:

```bash
curl --head --connect-timeout 3 --max-time 8 \
  --resolve app.lab.example:443:192.0.2.40 \
  https://app.lab.example/
```

`--resolve` cung cấp địa chỉ cho cặp hostname/cổng trong lần chạy client. Hostname trong URL vẫn giữ vai trò của tên ứng dụng trong HTTPS; đây không phải sửa DNS của cả máy. [Các tùy chọn của curl](https://curl.se/docs/manpage.html).

Không lấy một IP chỉ vì nó ping được rồi giả định đó là endpoint hợp lệ. IP cần được xác nhận qua hồ sơ/cấu hình.

Nếu client đi qua proxy, đường kết nối/phân giải có thể khác phép thử trực tiếp. Ghi rõ ngữ cảnh proxy và chỉ so các phép thử cùng điều kiện phù hợp; không bỏ qua proxy bắt buộc theo chính sách của môi trường.

### TLS thành công hay thất bại nói gì?

TLS có thể thất bại do tên, trust chain, thời gian hệ thống, cấu hình giao thức hoặc endpoint được chọn khác dự kiến.

Một lỗi chứng chỉ không tự chứng minh duplicate IP. Nó là lý do xác minh IP, hostname, SNI/virtual host, proxy và chứng chỉ được trình bày.

Không thêm tùy chọn bỏ xác minh chứng chỉ để biến một lỗi danh tính thành kết quả “đã hoạt động”. Phần TLS đang cung cấp dữ kiện cần giữ.

### HTTP có ý nghĩa riêng

Các nhóm status và phương thức HTTP có ngữ nghĩa ở lớp ứng dụng. Một 404 cho path không có, 403 do chính sách hoặc 405 cho phương thức HEAD không tương đương với không có route tới server. [Ngữ nghĩa HTTP trong RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html).

Tuy nhiên, nhận một status chưa xác định được mọi nguyên nhân gốc. Một proxy có thể trả 502 do không kết nối upstream; một ứng dụng có thể trả 500 do dữ liệu hoặc cấu hình; một thiết bị trung gian có thể trả trang chặn.

Giữ status, header cần thiết, endpoint/path/method và request ID nếu hệ thống có cung cấp. Đối chiếu log để biết thành phần phát phản hồi.

### Ping thành công vẫn có thể tới nhầm host

Trong tình huống hai host dùng cùng IP, việc nhận Echo Reply không xác minh danh tính ứng dụng. Nó chỉ cho thấy probe đó có phản hồi theo điều kiện đo.

Vì vậy, khi nghi duplicate, cần nối kết quả ứng dụng với bằng chứng mapping/thiết bị cùng khoảng thời gian. Không gọi một phản hồi từ bất kỳ bên nào là xác nhận máy chủ mong muốn khỏe.

## 11. Kiểm tra phía server: listener, bind và service

Phần này chỉ áp dụng khi bạn có quyền đọc trên server đúng được xác định. Một client không kết nối được không cấp quyền mặc định quét mọi máy khác.

### Có socket lắng nghe ở đúng địa chỉ/cổng không?

Trên server thật, nếu ứng dụng cần TCP 443:

```bash
sudo ss -lntp 'sport = :443'
```

`-l` lọc listener, `-n` giữ dạng số, `-t` chọn TCP và `-p` hiển thị thông tin tiến trình khi quyền cho phép. [Tài liệu ss](https://man7.org/linux/man-pages/man8/ss.8.html).

Đọc địa chỉ bind:

| Listener | Ý nghĩa cần đối chiếu |
|---|---|
| `127.0.0.1:443` | Chỉ phạm vi loopback IPv4 trong namespace ấy |
| IP cụ thể của server | Phải khớp địa chỉ/interface và thiết kế truy cập |
| `0.0.0.0:443` | Wildcard IPv4 trong phạm vi namespace |
| `[::1]:443` | Loopback IPv6 |
| `[::]:443` | Wildcard IPv6; khả năng nhận IPv4 còn tùy socket/cấu hình |

Không tự mở bind ra mọi interface để sửa một dịch vụ vốn được thiết kế chỉ nội bộ. Trước hết xác định client phải đi trực tiếp hay qua proxy.

Socket trong container có thể nằm ở namespace khác và còn cần cơ chế publish/proxy theo thiết kế. Thấy listener bên trong container chưa chứng minh cổng host đã sẵn sàng.

### Service active chưa chứng minh listener hoặc nghiệp vụ khỏe

Ví dụ với unit thực tế thay tên minh họa:

```bash
systemctl status example-web.service --no-pager
systemctl show example-web.service \
  --property=LoadState,ActiveState,SubState,MainPID,Result
journalctl -u example-web.service -b --since "-15 min" --no-pager
```

Các lệnh status/show hỗ trợ đối chiếu trạng thái manager và log; chúng không thực hiện giao dịch ứng dụng thay người dùng. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Một ứng dụng active có thể chưa mở đúng cổng hoặc đang lỗi bên trong. Với socket activation, service inactive ở một thời điểm cũng chưa đủ kết luận không có listener; phải xét unit socket và thiết kế liên quan.

### Address already in use thường là câu hỏi về socket cục bộ

`EADDRINUSE` trong lỗi bind nói về địa chỉ/socket đã được dùng theo quy tắc bind của giao thức. Nó có thể do một tiến trình khác giữ cổng, cấu hình nhiều instance hoặc phạm vi wildcard xung đột.

Nó không tự là cảnh báo hai host cùng IP trên LAN. `EADDRNOTAVAIL` cũng cần đối chiếu địa chỉ cục bộ/namespace và bối cảnh bind tương ứng. [Tài liệu bind trên Linux](https://man7.org/linux/man-pages/man2/bind.2.html).

Khi log ứng dụng ghi `Address already in use`:

1. Giữ chính xác địa chỉ/cổng/family được yêu cầu.
2. Đọc listener và tiến trình sở hữu nếu được phép.
3. Đối chiếu số instance, socket activation và profile triển khai.
4. Không đổi IP của server trước khi xác định xung đột socket thực tế.

Không kill tiến trình đang giữ cổng theo phỏng đoán. Nó có thể là instance hợp lệ của chính dịch vụ hoặc một proxy đang phục vụ.

## 12. Ghép thời gian để tránh đổ nhầm nguyên nhân

Xung đột địa chỉ có thể gián đoạn, nên một lần thử sau khi sự cố kết thúc khó tái hiện được toàn bộ hiện tượng.

Ghi cùng cửa sổ:

| Dữ kiện phía client | Dữ kiện phía link/server |
|---|---|
| Timestamp và IP thực tế | Timestamp công bố ARP/ND |
| Kết quả TCP/TLS/HTTP | Mapping IP/MAC/interface |
| Family/source/VPN/proxy | Host nào đang có địa chỉ ấy |
| Request ID nếu có | Log request/handshake ở thành phần tương ứng |
| Kết quả cùng thao tác nhỏ | Sự kiện HA, DHCP hoặc đổi cấu hình |

Nếu đồng hồ các máy lệch, nêu độ lệch đã biết hoặc dùng dữ kiện tương quan khác. Không khẳng định hai sự kiện “cùng lúc” chỉ vì ảnh được chụp trong một cuộc trao đổi chat.

### Một chuỗi tương quan có giá trị

Ví dụ giả định:

```text
10:05:01  Client thấy 192.0.2.40 → MAC A
10:05:02  HTTPS tới hostname đúng thành công

10:05:05  Client thấy 192.0.2.40 → MAC B
10:05:06  HTTPS tới cùng hostname nhận chứng chỉ không phù hợp

10:05:07  Hồ sơ/capture trên link xác định A và B là hai host
           đang dùng cùng IP ngoài thiết kế
```

Chuỗi này hỗ trợ mối liên hệ giữa xung đột và việc tới endpoint khác. Tuy nhiên vẫn nên giữ log/danh tính host để kết luận nguyên nhân cụ thể, thay vì chỉ nói MAC B “có vẻ lạ”.

### Một chuỗi chưa đủ

Ví dụ:

```text
09:00  Website lỗi
15:00  Neighbor có MAC khác ảnh của tháng trước
```

Khoảng cách và thiếu ngữ cảnh HA/bảo trì làm bằng chứng yếu. Bạn có thể nêu cần điều tra thay đổi MAC, chưa nên báo đã xác nhận nó gây lỗi lúc 09:00.

### Không có log request chưa chứng minh packet không tới NIC

Request có thể dừng trước tầng ứng dụng, bị proxy xử lý, đến nhầm backend, bị lọc hoặc không được ghi theo mức log hiện tại.

Nếu cần xác định server có nhận SYN/packet hay không, cần quan sát ở lớp phù hợp, không chỉ access log. Ngược lại, một access log khớp request ID/status là dữ kiện mạnh về phần ứng dụng đã nhận.

## 13. Ma trận phân biệt các tình huống thường gặp

| Tình huống | Cần ưu tiên kiểm tra | Điều tránh kết luận vội |
|---|---|---|
| IP/MAC đổi cùng triệu chứng và có hai host nhận diện được | Phân bổ IP, đồng thời sử dụng, HA/proxy | Mọi thay đổi MAC đều là tấn công |
| Ping được, cổng ứng dụng bị từ chối | Listener, bind, cổng, policy reject | Ping chứng minh dịch vụ khỏe |
| Ping không được, HTTPS đúng hostname được | Chính sách probe và kết quả ứng dụng | Endpoint mất mạng hoàn toàn |
| TCP kết nối nhưng TLS sai tên | Endpoint/IP, SNI/virtual host, cert, proxy | Chắc chắn duplicate IP |
| HTTP 404/405 với TLS hợp lệ | Path/method/virtual host | Không có route tới server |
| HTTP 502/504 từ gateway/proxy | Log proxy và kết nối upstream | Chỉ có thể là code ứng dụng |
| Tên không phân giải, IP đã xác nhận vẫn dùng được qua phép thử phù hợp | Resolver/NSS/DNS trong ngữ cảnh client | Toàn mạng bị hỏng |
| Chỉ IPv6 lỗi | IPv6 source/route/ND/listener riêng | IPv4 tốt loại trừ lỗi mạng |
| Chỉ request lớn treo | PMTU/tunnel cùng ứng dụng và proxy | Duplicate là nguyên nhân duy nhất |
| Log bind EADDRINUSE | Socket/tiến trình/instance cục bộ | Hai máy cùng IP |
| Localhost dùng được, client xa không dùng được | Bind, publish, route, policy, namespace | Local test đã kiểm tra toàn đường xa |
| Service restart liên tục | Log tiến trình, lỗi config, tài nguyên | Mọi timeout client là lỗi router |

### Timeout là dấu hỏi về thời gian, không phải tên thủ phạm

Timeout có thể phát sinh khi:

- SYN hoặc phản hồi không hoàn tất.
- Tầng TLS chưa hoàn tất trong hạn.
- Server đã nhận request nhưng xử lý chậm.
- Proxy đang chờ upstream.
- Backend bị restart hoặc thiếu tài nguyên.
- Một packet lớn cần cho trao đổi không qua được.
- Client chọn một IP/family khác với lần thử trước.

Vì vậy, giữ giai đoạn timeout và endpoint. Một dòng timeout tổng thể của client chưa quyết định được đội nào cần sửa.

### Connection refused khác timeout

Refused có một kết quả từ chối ở quá trình kết nối; timeout là không hoàn tất trong thời gian phép thử. Refused có thể liên quan không có listener hoặc phản hồi từ chối theo chính sách/thiết bị phù hợp.

Không dùng cùng một cách khắc phục cho cả hai. Nếu server đúng không có listener ở cổng cần dùng, đọc log ứng dụng trước khi thay route. Nếu server có listener, xác nhận client tới đúng IP/namespace và đường nào phát phản hồi.

### HTTP 5xx không chứng nhận mọi chặng mạng

Một reverse proxy có thể nhận kết nối client tốt nhưng thất bại ở kết nối từ proxy sang upstream. Phải tách hai chặng.

Sơ đồ:

```text
Client -- chặng 1 --> Proxy -- chặng 2 --> Backend -- chặng 3 --> Database
```

HTTP 502/504 ở chặng client chỉ cho thấy có thành phần HTTP phản hồi lỗi. Điều tra tiếp log/probe được phép tại proxy cho đúng upstream, không lấy ping từ client tới proxy để xác nhận chặng 2 hoặc 3.

## 14. Một lượt điều tra có giới hạn và điểm dừng

### Bước 1: Xác định giao dịch cần dùng

Ghi hostname, IP nếu đã biết, family, cổng/giao thức, phương thức/path và thời điểm. Nêu ứng dụng có proxy/VPN/container hay không.

Nếu chưa biết IP thực tế, chưa nên kết luận mapping ARP của một IP khác gây ra lỗi.

### Bước 2: Đọc trạng thái nguồn

Đọc địa chỉ/prefix, route get và neighbor cho đúng next hop. Xác định endpoint là on-link hay qua router.

Nếu nghi xung đột của một server xa, cần bằng chứng từ link nơi server dùng địa chỉ ấy hoặc từ hệ thống cấp phát/thiết bị quản lý. Cache MAC của gateway ở client không thay thế dữ liệu đó.

### Bước 3: Kiểm tra đúng giao thức

Dùng một request chỉ đọc, có giới hạn và endpoint được phép. Ghi giai đoạn thành công/lỗi; không bỏ xác minh TLS để che dữ kiện.

Nếu kết quả đã chỉ rõ lỗi path/method, điều tra ứng dụng tương ứng. Vẫn giữ giả thuyết khác nếu có bằng chứng riêng, nhưng không tăng probe mạng vô mục đích.

### Bước 4: Thu bằng chứng xung đột khi có dấu hiệu

Đọc mapping nhiều thời điểm, capture ngắn được phép và trạng thái địa chỉ/log của các host được quản trị. Đối chiếu DHCP/static/HA.

Một phép arping không thấy reply không phải điểm kết thúc toàn bộ điều tra khi còn log hoặc cấu hình cho thấy rủi ro.

### Bước 5: Đọc phía server hoặc proxy liên quan

Nếu có quyền, xem listener đúng địa chỉ/family, unit và log cùng khoảng. Với nhiều backend, xác định request đã tới node nào.

Không restart tất cả node để “loại trừ ứng dụng”. Việc ấy có thể tạm che xung đột hoặc làm mất dấu vết.

### Bước 6: Chọn một kết luận có mức chắc chắn

Ví dụ:

> Có bằng chứng hai host được nhận diện cùng link đang sử dụng IP 192.0.2.40 ngoài thiết kế. Mapping đổi tương quan với việc client nhận hai danh tính TLS khác nhau. Cần xử lý phân bổ/cấu hình của host cấp sai theo hồ sơ.

Hoặc:

> Chưa có bằng chứng xung đột IP trong cửa sổ quan sát. TCP/TLS tới endpoint xác nhận được, HEAD trả 405. Bước tiếp theo là dùng phương thức được API hỗ trợ và đọc log định tuyến HTTP.

Câu thứ hai không khẳng định IP không bao giờ trùng; nó báo đúng dữ kiện hiện có.

### Khi nào dừng gửi thêm probe?

Dừng khi:

- Đã có bằng chứng đủ cho một bước xử lý cụ thể.
- Phần chưa biết cần dữ liệu tại một hệ thống bạn không có quyền quan sát.
- Thử nghiệm có nguy cơ ảnh hưởng dịch vụ hoặc vượt phạm vi được cấp.
- Cùng một phép thử không bổ sung thông tin mới.
- Sự cố đã hết và cần chuyển sang giám sát theo thời gian thay vì ép tái hiện.

Không quét dải/cổng hoặc tạo duplicate chỉ vì phép thử nhỏ chưa cho một kết luận chắc chắn.

## 15. Xử lý xung đột tại nguồn quản lý địa chỉ

Phần này mô tả thứ tự ra quyết định, không thực hiện thay đổi trên máy thật.

### Xác định chủ sở hữu hợp lệ

Dựa vào hồ sơ phân bổ, cấu hình triển khai, DHCP reservation/pool và vai trò dịch vụ. Host trả lời trước trong capture không tự có quyền giữ IP.

Nếu IP là VIP/HA, xác định node được phép giữ vai trò, điều kiện chuyển giao và thiết kế MAC/announcement. Có thể lỗi nằm ở cơ chế phối hợp, không phải một host “vô tình chọn IP”.

### Chọn thay đổi đúng đối tượng

Các ví dụ hướng xử lý:

| Nguyên nhân đã xác định | Hướng xử lý theo quản trị |
|---|---|
| Host tĩnh dùng IP thuộc lease của host khác | Cấp lại địa chỉ theo hồ sơ, điều chỉnh quản lý pool/reservation nếu cần |
| Máy clone giữ cấu hình không phù hợp | Sửa cấu hình và định danh theo quy trình clone của nền tảng |
| Hai hệ thống cùng phân bổ một IP | Hợp nhất/đối chiếu hồ sơ và sửa nguồn cấu hình |
| VIP cùng hoạt động ngoài thiết kế | Sửa cơ chế HA/role theo runbook |
| Profile cũ áp lại IP sau boot | Sửa profile/nguồn sinh cấu hình, kiểm chứng bền vững |

Không tự tái tạo machine identity, đổi MAC hoặc release lease của máy đang phục vụ chỉ vì thấy chúng có thể liên quan. Mỗi thay đổi ấy có ảnh hưởng riêng và cần đúng quy trình của nền tảng.

### Giữ đường quản trị trước khi đổi IP

Nếu IP đang dùng cho SSH hoặc dịch vụ quan trọng, xác định console/đường quản trị khác và cửa sổ thực hiện. Việc đổi IP có thể làm mất phiên điều khiển và làm client tiếp tục dùng cache cũ trong một thời gian.

Tạo kết quả thay đổi cụ thể để rà soát: host nào bỏ IP nào, nguồn cấu hình nào được sửa, DNS/service nào cần cập nhật và cách khôi phục. Không chọn một IP mới bằng việc ping im lặng.

### Xử lý cache theo kế hoạch sau khi sửa nguyên nhân

Sau khi nguồn cấp/cấu hình đã được xử lý, mapping có thể cần hội tụ theo cơ chế mạng và runbook phù hợp. Đừng coi flush toàn bộ cache mọi client là biện pháp chữa nguyên nhân.

Nếu một runbook yêu cầu thao tác cache/announcement có đích, thực hiện theo quyền và thiết kế đó. Bài học không đưa một lệnh phát công bố hàng loạt như bước mặc định.

### Kiểm chứng cả danh tính lẫn chức năng

Sau thay đổi được phép:

1. Xác nhận các host có đúng địa chỉ được cấp.
2. Quan sát mapping/ND và không còn bằng chứng sử dụng trùng ngoài thiết kế.
3. Kiểm tra từ các client bị ảnh hưởng, giữ cùng hostname/family/giao thức.
4. Xác minh TLS/danh tính endpoint và chức năng cần dùng.
5. Đọc log DHCP/DAD/HA/application liên quan.
6. Kiểm tra cấu hình bền vững sau sự kiện manager/boot phù hợp lịch.

Một lần ping thành công chưa chứng minh đã giải quyết xung đột lâu dài. Nếu profile cũ vẫn áp lại địa chỉ khi boot, lỗi có thể quay lại.

## 16. Thực hành quan sát chỉ đọc

### Chuẩn bị

Chọn một môi trường lab được cấp quyền, có:

- Client Ubuntu và interface/ngữ cảnh đã xác định.
- Hostname, IP dự kiến, family và cổng của dịch vụ.
- Một phương thức/path chỉ đọc được phép dùng.
- Hồ sơ chủ sở hữu địa chỉ và DHCP/static/HA liên quan.
- Quyền đọc server/capture nếu sẽ dùng các phần tương ứng.

Không cần cố tạo xung đột. Nếu lab không có sự cố, vẫn có thể hoàn thành bằng cách xác nhận chuỗi bằng chứng hiện tại và phân tích các ca giả định.

### Phần A: Bảng hiện trạng

Thu thập:

```bash
date --iso-8601=seconds
hostname
ip -br addr
getent ahosts app.lab.example
```

Với IP/interface thực tế, đọc route và neighbor. Ghi rõ đích on-link hay qua gateway.

Điền:

| Hạng mục | Kết quả thật |
|---|---|
| Client/thời điểm | Máy, timestamp, family |
| Hostname và IP được chọn | Cặp tên–IP trong lần thử |
| Link/ngữ cảnh | VLAN/VPN/namespace/proxy theo thiết kế |
| Route | Source/interface/next hop |
| Neighbor cần xem | IP/MAC/trạng thái/phạm vi |
| Hồ sơ IP | Chủ sở hữu, static/DHCP/VIP |
| Điều chưa biết | Phần cần quản trị viên bổ sung |

### Phần B: Một request ứng dụng có giới hạn

Dùng client đúng giao thức, một lần với timeout phù hợp. Ghi giai đoạn hoàn tất/lỗi.

Với HTTPS, giữ hostname và xác minh chứng chỉ. Nếu cần chỉ định IP bằng `--resolve`, IP phải được xác nhận là endpoint phù hợp và phép so sánh phải có cùng ngữ cảnh proxy.

Không đưa cookie/token vào báo cáo. Nếu cần request ID, dùng ID không chứa dữ liệu xác thực theo thiết kế ứng dụng.

### Phần C: Đối chiếu phía server nếu có quyền

Đọc listener ở đúng cổng/family, trạng thái service và log cùng khoảng.

So sánh địa chỉ bind với địa chỉ client đang gọi. Nếu có container hoặc proxy, nêu rõ chặng đang đo và namespace của listener.

Không sửa bind, restart service hoặc kill tiến trình ở phần này.

### Phần D: Điều tra xung đột khi có dấu hiệu

Chọn quan sát mapping nhiều lần hoặc capture ngắn được phép. Đối chiếu với hồ sơ thiết bị.

Nếu có một địa chỉ ứng viên chưa gán được cấp cho phép thử DAD IPv4, có thể làm theo mục 6. Nếu không có, bỏ phần probe ấy; không cần tự chọn địa chỉ.

Ghi một trong các mức:

- Đã có bằng chứng xác nhận sử dụng trùng ngoài thiết kế.
- Có dấu hiệu cần điều tra thêm.
- Chưa quan sát bằng chứng xung đột trong khoảng kiểm tra.
- Chưa đủ quyền/ngữ cảnh để đánh giá.

Không dùng mức cuối cùng như một tuyên bố “IP chắc chắn không trùng”.

## 17. Tình huống phân tích độc lập

Các dữ kiện sau phục vụ học tập. Không hợp nhất các ca thành một hệ thống hoặc chạy lệnh để cố tạo triệu chứng tương ứng.

### Ca A: Hai máy ảo cùng giữ IP

Lab có hai máy ảo A và B trên cùng VLAN. Hồ sơ chỉ cấp `192.0.2.40/24` cho A. Cấu hình tĩnh của B được clone từ A và chưa chỉnh. Quan sát trực tiếp trên cả hai xác nhận địa chỉ đang được dùng trong cùng thời điểm.

Capture trên client C thấy:

```text
10:05:01  192.0.2.40 is-at 02:00:00:00:00:0a
10:05:04  192.0.2.40 is-at 02:00:00:00:00:0b
```

Hồ sơ MAC xác định hai giá trị thuộc A và B. Không có VIP/proxy/HA theo thiết kế. Khi mapping trỏ tới A, HTTPS hostname đúng thành công; khi trỏ tới B, client gặp chứng chỉ không phù hợp. Log của hai máy xác nhận các kết nối tương ứng.

Yêu cầu:

1. Mức bằng chứng đã đủ để xác nhận xung đột chưa?
2. Vì sao một lần ping vẫn thành công không phủ nhận xung đột?
3. Host nào có quyền giữ IP theo dữ liệu?
4. Thay đổi cần tập trung ở nguồn nào?
5. Sau xử lý, cần kiểm chứng gì ngoài Echo Reply?

### Ca B: Arping không nhận reply nhưng IP đã được phân bổ

Một IP ứng viên được đưa vào phép kiểm tra trên đúng interface lab. Công cụ iputils arping DAD gửi ba probe, không nhận reply và trả 0. Tuy nhiên hồ sơ phân bổ cho thấy địa chỉ đó thuộc một máy khác đang tắt để bảo trì.

Không có quyết định thu hồi/cấp lại địa chỉ.

Yêu cầu:

1. Có được tự gán IP cho host mới không?
2. Kết quả arping nói chính xác điều gì?
3. Thiết bị đang tắt ảnh hưởng cách đọc phép thử thế nào?
4. Nguồn dữ liệu nào quyết định quyền sử dụng?
5. Nếu nhận reply, có luôn xác định được ngay host thật không?

### Ca C: Ping được, server chỉ bind loopback

Client ping tới IP server nhận đủ ba phản hồi. HTTPS từ client tới IP/family/cổng đúng nhận connection refused.

Trên server đã được nhận diện đúng, `ss` cho thấy:

```text
LISTEN ... 127.0.0.1:443 ...
```

Không có listener trên IP LAN của server ở cổng 443. Theo thiết kế mới được xác nhận, client phải truy cập qua một reverse proxy riêng, không đi trực tiếp vào listener này.

Không có dấu hiệu IP/MAC bất thường trong dữ liệu được cung cấp.

Yêu cầu:

1. Ping có chứng minh đường truy cập trực tiếp HTTPS đúng thiết kế không?
2. Bind loopback giải thích phần nào?
3. Có nên lập tức đổi bind thành 0.0.0.0 không?
4. Cần dùng endpoint nào để kiểm chứng mục tiêu?
5. Có bằng chứng duplicate IP chưa?

### Ca D: Address already in use trong log

Một service không khởi động. Log ghi không bind được TCP 8080 do `EADDRINUSE`. Trên cùng namespace, `ss` xác định một instance cũ của ứng dụng đang lắng nghe `0.0.0.0:8080`.

Địa chỉ IP của server khớp hồ sơ. Chưa có dữ liệu về duplicate trên link; lỗi xảy ra trước khi instance mới mở listener.

Yêu cầu:

1. Đây có tự là lỗi hai host cùng IP không?
2. Tại sao cần giữ cổng/family/namespace?
3. Bước tiếp theo là đọc quản lý instance hay đổi IP máy?
4. Có nên kill instance cũ ngay chỉ vì nó giữ cổng không?
5. Cần báo cáo thế nào cho người quản trị dịch vụ?

### Ca E: Hai client đang gọi hai IP khác nhau

Client A phân giải hostname thành `192.0.2.40`, client B phân giải cùng tên thành `192.0.2.50`. A đi qua VPN, B không dùng VPN. Hai phép HTTPS tới hostname có kết quả khác nhau.

Chưa có quan sát hai MAC cho cùng IP. Hồ sơ DNS dự kiến có split DNS nhưng chưa xác nhận cấu hình thực tế.

Yêu cầu:

1. Hai nội dung/chứng chỉ khác nhau có đủ chứng minh duplicate IP không?
2. Dữ kiện nào cần chốt trước khi so sánh kết quả?
3. Vai trò VPN/resolver cần được điều tra thế nào?
4. Có nên sửa ARP cache client để giải quyết không?
5. Một phép `--resolve` có điều kiện có thể hỗ trợ câu hỏi gì?

### Ca F: Proxy trả HTTP 502

Client tới proxy bằng HTTPS với hostname đúng; TLS hợp lệ. Client nhận HTTP 502. Log proxy ghi request tương ứng và một lần kết nối tới upstream bị timeout.

Chưa có capture hoặc log phía upstream, chưa biết route/policy giữa proxy và upstream. Ping từ client tới proxy vẫn thành công.

Yêu cầu:

1. Đã có bằng chứng chặng client–proxy trao đổi tới lớp nào?
2. HTTP 502 có chứng minh mọi chặng mạng đều tốt không?
3. Ping client–proxy có xác nhận chặng proxy–upstream không?
4. Bước tiếp theo cần dữ liệu từ đâu?
5. Có thể gọi chắc là lỗi code backend hay duplicate IP chỉ từ dữ kiện này không?

### Ca G: IPv6 dadfailed

Một interface có địa chỉ IPv6 đang hiển thị dadfailed. Ứng dụng không bind được vào địa chỉ ấy như dự kiến. Trong cùng VLAN có một máy clone chưa được đối chiếu đầy đủ; chưa có bằng chứng nhận diện chắc bên nào khác sử dụng địa chỉ.

Quản trị viên đề xuất tắt DAD rồi thử bind lại.

Yêu cầu:

1. dadfailed là trạng thái của địa chỉ host hay neighbor next hop?
2. Có đủ bằng chứng để đặt tên host gây xung đột chưa?
3. Vì sao không tắt DAD như một bước “xác minh”?
4. Cần xem thêm nguồn tạo địa chỉ và link/NS/NA/log nào?
5. Một địa chỉ IPv4 khác trên máy vẫn dùng được có bác bỏ lỗi IPv6 này không?

### Ca H: HEAD trả 405

Một client dùng HTTPS đúng hostname tới endpoint đã được xác nhận. TLS hợp lệ, server ghi request HEAD và trả 405. Tài liệu API của lab xác định path này chỉ hỗ trợ GET; một GET chỉ đọc được phép tới đúng path hoàn tất 200 và trả kết quả mong muốn.

Không có dấu hiệu xung đột hoặc lỗi kết nối trong cửa sổ được cung cấp.

Yêu cầu:

1. HEAD 405 có phải mất kết nối IP không?
2. Vì sao phương thức và path cần có trong báo cáo?
3. Có nên sửa gateway hoặc MTU vì HEAD không đạt 200 không?
4. Kết luận có thể xác nhận trong phạm vi nào?
5. GET 200 có chứng minh mọi nghiệp vụ/mọi thời điểm đều khỏe không?

## 18. Gợi ý tự đối chiếu

### Ca A

Có bằng chứng xác nhận hai host nhận diện được cùng link, cùng thời điểm sử dụng IP ngoài thiết kế. Mapping và log ứng dụng còn hỗ trợ liên hệ với việc client tới hai danh tính khác nhau.

Ping có thể được một trong hai bên trả lời; nó không xác thực đúng ứng dụng. Theo hồ sơ, A giữ IP hợp lệ; B cần được xử lý tại nguồn cấu hình clone/phân bổ theo kế hoạch quản trị.

Sau xử lý, xác minh địa chỉ của cả hai, mapping, TLS đúng hostname và chức năng cần dùng từ client bị ảnh hưởng. Kiểm tra cấu hình không áp lại IP cũ khi reboot/manager áp lại.

### Ca B

Không được tự lấy địa chỉ. Không có reply trong ba probe không thay quyết định phân bổ đang có.

Máy giữ IP đang tắt là một lý do phép thử không thấy phản hồi. Cần quản trị viên địa chỉ xác nhận thu hồi/cấp lại hoặc cấp một IP khác. Ngay cả có reply, còn cần đối chiếu proxy/HA và thiết bị; packet ARP không tự chứng thực mọi danh tính.

### Ca C

Ping chỉ xác nhận probe Echo hoàn tất, không xác nhận đường truy cập HTTPS trực tiếp đúng thiết kế.

Listener loopback phục vụ phạm vi nội bộ server trong namespace đó. Nếu thiết kế yêu cầu proxy, kiểm chứng qua hostname/endpoint proxy phù hợp; không tự mở bind ra LAN.

Chưa có bằng chứng duplicate trong dữ kiện. Kết quả ưu tiên điều tra cách client chọn endpoint theo kiến trúc dịch vụ.

### Ca D

Dữ kiện hỗ trợ xung đột socket/instance cục bộ ở TCP 8080, không tự là duplicate IP trên link.

Cổng/family/namespace giúp xác định các quy tắc bind đang va chạm. Cần xem instance nào hợp lệ, unit/profile và mục tiêu triển khai trước khi dừng tiến trình.

Báo cáo nên ghi địa chỉ/cổng bị yêu cầu, lỗi bind, PID/unit giữ listener và phần chưa biết về vòng đời instance. Đổi IP máy không phải bước đầu theo bằng chứng này.

### Ca E

Hai client đang thử hai endpoint IP khác nhau. VPN/split DNS là nhánh cần xác minh trước khi suy từ nội dung khác nhau sang duplicate.

Giữ resolver, IP, family, proxy và thời điểm của mỗi client. Không có lý do sửa ARP chỉ vì kết quả phân giải khác.

Nếu được phép và có IP đúng được xác nhận, `--resolve` hỗ trợ giữ hostname trong một phép thử tới địa chỉ cụ thể để tách ảnh hưởng phân giải. Nó không sửa DNS hệ thống và không tự làm hai ngữ cảnh VPN trở nên giống nhau.

### Ca F

Client đã trao đổi HTTPS tới một HTTP thành phần với TLS hợp lệ theo dữ liệu. Chặng proxy–upstream chưa hoàn tất và cần điều tra từ proxy/upstream.

502 không chứng nhận mọi chặng mạng. Ping client–proxy không đi thay chặng từ proxy tới backend. Cần route, policy, listener, log và quan sát có đích ở chặng thứ hai.

Chưa đủ để gọi chắc lỗi code hoặc duplicate. Đã có một phạm vi thất bại rõ hơn để chuyển giao.

### Ca G

dadfailed thuộc trạng thái địa chỉ của host. Đây là dấu hiệu cụ thể cần điều tra, chưa tự nhận diện được host khác.

Tắt DAD không giải quyết nguồn địa chỉ hoặc link; nó bỏ qua cơ chế đang đưa dữ kiện về thất bại. Cần đối chiếu cấu hình clone, nguồn tạo/cấp địa chỉ, trao đổi ND và log đúng khoảng.

IPv4 hoạt động không phủ nhận vấn đề của địa chỉ IPv6. Hai family cần được đánh giá riêng.

### Ca H

405 là một phản hồi HTTP theo phương thức không được hỗ trợ trong dữ liệu ca. Client đã tới lớp HTTP; gateway/MTU không phải phần được dữ kiện này chỉ ra cần sửa.

Phương thức/path quyết định câu hỏi ứng dụng đang kiểm tra. GET đúng được phép hoàn tất giúp xác nhận chức năng đã thử tại thời điểm đó; không suy thành mọi nghiệp vụ hoặc mọi thời điểm đều khỏe.

## 19. Câu hỏi củng cố

1. Một IP đổi MAC có luôn chứng minh duplicate không?
2. Hai cấu hình cùng IP có tự chứng minh hai host cùng hoạt động trong cùng link không?
3. Ping thành công có xác minh danh tính ứng dụng không?
4. Arping DAD không nhận reply có cấp quyền sử dụng IP không?
5. Vì sao cần biết đích on-link hay qua router trước khi đọc MAC?
6. STALE có phải bằng chứng cache hỏng không?
7. DAD IPv6 và ARP DAD mode của iputils arping có phải cùng một giao thức không?
8. Lỗi bind EADDRINUSE có tự là IP trùng trên LAN không?
9. Connection refused và timeout có cùng ý nghĩa không?
10. TLS sai tên có đủ để kết luận duplicate không?
11. HTTP 502 từ proxy có loại trừ lỗi mạng phía upstream không?
12. Localhost dùng được có chứng minh client xa tới được không?
13. Vì sao nên giữ hostname khi dùng `--resolve` cho HTTPS?
14. Hai client khác VPN có cần ghi ngữ cảnh khi so sánh không?
15. Flush neighbor có giải quyết hồ sơ cấp phát trùng không?
16. Vì sao phải kiểm tra cấu hình bền vững sau khi xử lý?

### Đáp án ngắn

1. Không; cần xem HA/proxy/chuyển giao và thiết bị thực.
2. Không; cần link, thời điểm và runtime.
3. Không; Echo Reply không thay xác minh dịch vụ.
4. Không; chỉ là kết quả probe trong phạm vi đã đo.
5. Vì MAC ở nguồn có thể thuộc gateway, không thuộc server xa.
6. Không.
7. Không; một bên dùng ND/ICMPv6, một bên là ARP IPv4.
8. Không; thường cần điều tra socket/instance cục bộ theo bối cảnh.
9. Không; cần giữ loại lỗi và giai đoạn.
10. Không; còn endpoint/DNS/virtual host/proxy/chứng chỉ.
11. Không; phải tách các chặng.
12. Không; còn bind, namespace, route và policy.
13. Để giữ danh tính/tên ứng dụng trong phép đối chiếu địa chỉ.
14. Có.
15. Không; nguồn cấp/cấu hình vẫn có thể tái tạo lỗi.
16. Để tránh profile hoặc hệ thống triển khai đưa địa chỉ sai trở lại.

## 20. Mẫu báo cáo chuyển giao

Một báo cáo có thể ngắn nhưng cần đủ dữ kiện để nhóm tiếp theo hành động:

```text
Triệu chứng và thời điểm:
Client/ngữ cảnh:
Hostname/IP/family/cổng/method/path:

Cấp địa chỉ:
  Chủ sở hữu theo hồ sơ:
  Static/DHCP/SLAAC/VIP:
  Link/VLAN/namespace:

Bằng chứng xung đột:
  Mapping/capture/log:
  Host được nhận diện:
  Khoảng thời gian:
  Điều đã loại trừ hoặc chưa xác định:

Bằng chứng giao dịch:
  Route/next hop:
  TCP:
  TLS:
  HTTP/giao thức:
  Listener/log server hoặc proxy:

Kết luận:
  Phạm vi đã xác nhận:
  Giả thuyết còn lại:
  Dữ liệu cần từ hệ thống khác:

Xử lý được đề xuất:
  Đúng nguồn cấu hình:
  Tác động và đường khôi phục:
  Cách kiểm chứng:
```

Không gửi chỉ một ảnh ping hoặc dòng “mạng OK” cho người vận hành ứng dụng. Cũng không chuyển mọi lỗi HTTP sang nhóm ứng dụng mà bỏ qua chặng upstream đang có timeout.

Các kết luận có thể hành động gồm: địa chỉ đang bị hai host sử dụng ngoài thiết kế; client đang chọn sai IP theo resolver; service chỉ bind loopback đúng thiết kế nhưng client đi nhầm endpoint; hoặc proxy chưa kết nối được upstream trong khoảng đã ghi.

Khi bằng chứng chưa đủ, nêu rõ nguồn dữ liệu tiếp theo cần đọc. Việc phân biệt mạng và ứng dụng hiệu quả nhất khi xác định được **đối tượng, chặng và thời điểm thất bại**, rồi xử lý đúng nơi sở hữu cấu hình.
