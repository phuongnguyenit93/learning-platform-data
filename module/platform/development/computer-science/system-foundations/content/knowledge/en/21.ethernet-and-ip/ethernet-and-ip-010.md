# NAT, PAT và ảnh hưởng đến kết nối đầu cuối

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học tìm hiểu cách máy tính biểu diễn dữ liệu, thực thi chương trình, quản lý bộ nhớ và trao đổi dữ liệu qua mạng. Ở tầng mạng, địa chỉ IP giúp định danh giao diện và định tuyến gói tin giữa các mạng. Tuy nhiên, không gian địa chỉ IPv4 công cộng có giới hạn, trong khi mạng gia đình, doanh nghiệp và nhà cung cấp dịch vụ có rất nhiều thiết bị cần truy cập Internet. NAT và PAT được dùng để chuyển đổi địa chỉ, đôi khi cả số cổng, khi gói tin đi qua ranh giới mạng.

Những cơ chế này giúp tiết kiệm địa chỉ IPv4 công cộng và hỗ trợ nhiều thiết bị dùng chung một kết nối. Đồng thời, chúng làm thay đổi cách các máy bên ngoài khởi tạo kết nối tới máy bên trong, tạo thêm trạng thái trung gian và ảnh hưởng đến các ứng dụng cần kết nối trực tiếp giữa hai đầu cuối.

## 1. NAT là gì?

**NAT (Network Address Translation)** là cơ chế thay đổi một hoặc nhiều trường địa chỉ IP trong header gói tin khi gói tin đi qua một thiết bị mạng. Thiết bị thực hiện NAT thường là router hoặc firewall ở biên mạng. Nó có thể thay địa chỉ nguồn, địa chỉ đích hoặc cả hai, tùy chính sách.

NAT thường được dùng để:

- Cho phép nhiều thiết bị trong mạng riêng sử dụng một hoặc một nhóm địa chỉ IPv4 công cộng.
- Kết nối các mạng dùng không gian địa chỉ riêng hoặc có dải địa chỉ bị trùng.
- Công bố một dịch vụ nội bộ ra bên ngoài thông qua địa chỉ và cổng của thiết bị biên.
- Hỗ trợ chuyển tiếp giữa một số không gian địa chỉ IPv4 và IPv6 trong các kiến trúc chuyển đổi.

NAT không phải một cơ chế mã hóa. Nó cũng không tự xác thực người dùng hoặc bảo đảm rằng lưu lượng đi qua là an toàn. Việc cho phép hay chặn gói tin vẫn cần chính sách lọc của firewall và các biện pháp bảo vệ ở máy chủ, ứng dụng.

### 1.1. Địa chỉ riêng và địa chỉ công cộng

IPv4 có các dải địa chỉ riêng được dành cho mạng nội bộ theo RFC 1918:

| Dải địa chỉ riêng | Số lượng địa chỉ | Ví dụ sử dụng |
| --- | ---: | --- |
| `10.0.0.0/8` | Khoảng 16,7 triệu | Mạng doanh nghiệp lớn |
| `172.16.0.0/12` | Khoảng 1,05 triệu | Mạng tổ chức hoặc hệ thống nội bộ |
| `192.168.0.0/16` | 65.536 | Mạng gia đình và văn phòng nhỏ |

Các địa chỉ này không được định tuyến trực tiếp trên Internet công cộng. Một máy trong mạng riêng có thể có địa chỉ `192.168.1.10`, trong khi router biên có địa chỉ IPv4 công cộng do nhà cung cấp dịch vụ cấp. Khi máy gửi gói tin ra Internet, router có thể thay địa chỉ nguồn riêng bằng địa chỉ công cộng của nó.

Địa chỉ IP công cộng được dùng trong ví dụ dưới đây thuộc các dải dành riêng cho tài liệu minh họa. Chúng không đại diện cho máy chủ thật trên Internet.

## 2. Các kiểu chuyển đổi địa chỉ

NAT là tên chung cho nhiều cách chuyển đổi. Hai hướng cơ bản thường gặp là thay đổi địa chỉ nguồn và thay đổi địa chỉ đích.

### 2.1. SNAT: thay đổi địa chỉ nguồn

**SNAT (Source NAT)** thay địa chỉ IP nguồn của gói tin. Một trường hợp phổ biến là máy trong mạng riêng gửi yêu cầu ra Internet; router thay địa chỉ nguồn riêng bằng địa chỉ công cộng của mình.

Ví dụ, máy nội bộ gửi gói tin:

~~~text
Nguồn:  192.168.1.10
Đích:   198.51.100.20
~~~

Khi gói tin đi qua router có địa chỉ công cộng `203.0.113.5`, router thay địa chỉ nguồn:

~~~text
Trước NAT:
192.168.1.10  ->  198.51.100.20

Sau SNAT:
203.0.113.5   ->  198.51.100.20
~~~

Máy chủ đích phản hồi về địa chỉ công cộng của router. Router cần biết gói phản hồi thuộc luồng nội bộ nào để chuyển nó trở lại máy `192.168.1.10`. Thông tin ánh xạ này thường được lưu trong bảng trạng thái NAT hoặc connection tracking.

SNAT thường được dùng cho lưu lượng đi ra khỏi mạng riêng. Một số cấu hình SNAT thay địa chỉ nguồn bằng một địa chỉ công cộng cố định; cấu hình khác chọn địa chỉ từ một nhóm địa chỉ công cộng.

### 2.2. DNAT: thay đổi địa chỉ đích

**DNAT (Destination NAT)** thay địa chỉ IP đích của gói tin. Một trường hợp điển hình là chuyển yêu cầu gửi đến địa chỉ công cộng của router tới máy chủ nằm trong mạng nội bộ.

Ví dụ, máy khách bên ngoài gửi yêu cầu tới:

~~~text
Đích ban đầu: 203.0.113.5:443
~~~

Router áp dụng quy tắc DNAT để chuyển tới máy chủ nội bộ:

~~~text
Đích sau DNAT: 192.168.1.20:443
~~~

Máy chủ nội bộ xử lý yêu cầu và gửi phản hồi. Router theo dõi trạng thái luồng để chuyển phản hồi trở lại máy khách với thông tin địa chỉ phù hợp với kết nối ban đầu.

DNAT thường xuất hiện trong cấu hình **port forwarding**: quản trị viên chỉ định một địa chỉ/cổng bên ngoài sẽ được chuyển tới địa chỉ/cổng của máy chủ nội bộ. Việc chuyển tiếp gói tin không có nghĩa là mọi lưu lượng tới cổng đó đều an toàn; firewall vẫn cần giới hạn nguồn, giao thức và dịch vụ được phép truy cập.

### 2.3. NAT tĩnh và NAT động

NAT tĩnh thiết lập một ánh xạ cố định giữa địa chỉ bên trong và địa chỉ bên ngoài. Ví dụ, một máy chủ nội bộ luôn được ánh xạ với một địa chỉ công cộng cụ thể. Cách này thuận tiện khi cần định danh ổn định từ bên ngoài, nhưng thường cần nhiều địa chỉ công cộng.

NAT động chọn địa chỉ công cộng từ một nhóm địa chỉ có sẵn khi một thiết bị bắt đầu trao đổi dữ liệu. Ánh xạ có thể được giữ trong một khoảng thời gian hoặc trong vòng đời của trạng thái kết nối. Khi ánh xạ được giải phóng, địa chỉ công cộng có thể được cấp cho luồng khác.

NAT động theo địa chỉ có thể không thay đổi số cổng. PAT mở rộng ý tưởng này bằng cách cho phép nhiều thiết bị dùng chung một địa chỉ công cộng thông qua các số cổng khác nhau.

## 3. PAT: nhiều thiết bị dùng chung một địa chỉ công cộng

**PAT (Port Address Translation)** là kỹ thuật chuyển đổi địa chỉ và số cổng. Nó thường được gọi là NAT overload vì nhiều địa chỉ IP riêng có thể cùng sử dụng một địa chỉ IP công cộng. Thiết bị biên phân biệt các luồng bằng giao thức vận chuyển và số cổng, đồng thời ghi lại ánh xạ cần thiết để xử lý gói phản hồi.

Ví dụ, hai máy nội bộ cùng truy cập một máy chủ HTTPS:

~~~text
Máy A: 192.168.1.10:51500
Máy B: 192.168.1.11:51500

Router công cộng: 203.0.113.5
Máy chủ:          198.51.100.20:443
~~~

Cả hai máy có thể tình cờ dùng cùng số cổng nguồn `51500` vì chúng có địa chỉ IP riêng khác nhau. Router có thể tạo hai ánh xạ khác nhau:

| Giao thức | Địa chỉ/cổng nội bộ | Địa chỉ/cổng bên ngoài | Máy chủ đích |
| --- | --- | --- | --- |
| TCP | `192.168.1.10:51500` | `203.0.113.5:62001` | `198.51.100.20:443` |
| TCP | `192.168.1.11:51500` | `203.0.113.5:62002` | `198.51.100.20:443` |

Khi máy chủ gửi phản hồi tới `203.0.113.5:62001`, router tra bảng ánh xạ và chuyển gói tới `192.168.1.10:51500`. Phản hồi gửi tới cổng `62002` được chuyển tới máy B. Nhờ đó, hai luồng được phân biệt dù dùng chung địa chỉ IPv4 công cộng.

Một mục trạng thái NAT/PAT thường cần lưu những thông tin tương tự:

- Giao thức vận chuyển, chẳng hạn TCP hoặc UDP.
- Địa chỉ và cổng phía trong trước khi chuyển đổi.
- Địa chỉ và cổng phía ngoài sau khi chuyển đổi.
- Địa chỉ và cổng phía đối tác, tùy cách thiết bị áp dụng ánh xạ và lọc.
- Trạng thái hoặc thời hạn tồn tại của mục ánh xạ.

Số cổng bên ngoài có thể được chọn tự động từ một khoảng khả dụng. Nếu bảng ánh xạ cạn tài nguyên hoặc không còn cổng phù hợp, thiết bị có thể không tạo được luồng mới. Vì vậy, NAT/PAT cũng có giới hạn về số lượng kết nối đồng thời.

### 3.1. PAT xử lý gói tin như thế nào?

Với một kết nối TCP đi ra, quá trình khái quát gồm:

1. Máy nội bộ chọn cổng nguồn tạm thời và gửi gói SYN tới máy chủ.
2. Router nhận gói, xác định quy tắc NAT/PAT và chọn địa chỉ/cổng công cộng.
3. Router ghi mục ánh xạ vào bảng trạng thái rồi gửi gói đã chuyển đổi ra ngoài.
4. Máy chủ phản hồi về địa chỉ/cổng công cộng được ghi trong gói.
5. Router tra bảng trạng thái, đổi thông tin đích về địa chỉ/cổng nội bộ và chuyển gói cho máy ban đầu.
6. Khi luồng kết thúc hoặc hết thời hạn trạng thái, mục ánh xạ được giải phóng theo chính sách thiết bị.

TCP có cờ và trạng thái kết nối giúp thiết bị theo dõi tiến trình của luồng. UDP không thiết lập kết nối theo cách của TCP, nhưng NAT vẫn có thể tạo trạng thái tạm dựa trên các gói đã thấy và hết hạn sau một khoảng thời gian không có lưu lượng. Do đó, một luồng UDP đang tạm ngừng có thể mất ánh xạ nếu thiết bị hết thời gian chờ.

ICMP không dùng cổng TCP/UDP. Khi xử lý một số thông điệp ICMP, thiết bị NAT có thể dựa vào trường định danh (identifier) hoặc thông tin gói được trích dẫn để liên kết thông điệp với luồng ban đầu. Không phải mọi loại gói IP đều được xử lý giống TCP và UDP.

### 3.2. NAT phải điều chỉnh những gì trong gói tin?

Khi thay đổi địa chỉ IP hoặc cổng, thiết bị NAT cần cập nhật các checksum liên quan. IPv4 có checksum cho header IP; checksum TCP và checksum UDP (nếu được dùng) bao phủ cả dữ liệu giả lập chứa địa chỉ IP nguồn/đích cùng phần header vận chuyển. Với UDP trên IPv4, checksum có thể được bỏ qua theo quy định của giao thức. Nếu một checksum đang được dùng mà địa chỉ hoặc cổng thay đổi nhưng checksum không được điều chỉnh đúng, máy nhận có thể loại bỏ gói tin.

Các gói phân mảnh, thông điệp ICMP báo lỗi có chứa phần header của gói ban đầu và một số giao thức mang địa chỉ/cổng ngay trong payload cũng khiến việc chuyển đổi phức tạp hơn. Thiết bị có thể cần theo dõi thêm trạng thái hoặc dùng cơ chế hỗ trợ riêng cho giao thức.

## 4. Kết nối đi ra và kết nối đi vào

NAT/PAT thường hoạt động thuận lợi với kết nối do máy bên trong khởi tạo vì thiết bị biên nhìn thấy gói đầu tiên và tạo được mục ánh xạ. Với kết nối do máy bên ngoài khởi tạo, thiết bị biên có thể không biết phải chuyển gói đến máy nội bộ nào.

### 4.1. Kết nối đi ra

Một máy trong mạng riêng gửi yêu cầu tới máy chủ Internet. Router tạo ánh xạ nguồn và chuyển gói ra ngoài. Khi phản hồi quay về đúng địa chỉ/cổng đã ánh xạ, router tra trạng thái và chuyển phản hồi vào máy nội bộ.

~~~text
Máy nội bộ             Router NAT/PAT             Máy chủ Internet
192.168.1.10            203.0.113.5                198.51.100.20
     |                       |                            |
     |  192.168.1.10:51500   |                            |
     |  -------------------> |                            |
     |                       |  203.0.113.5:62001         |
     |                       | -------------------------> |
     |                       |                            |
     |                       |  phản hồi tới :62001       |
     |                       | <------------------------- |
     |  chuyển về :51500     |                            |
     | <-------------------  |                            |
~~~

Đường đi của phản hồi được xác định nhờ mục trạng thái đã tạo. Nếu mục này bị xóa hoặc hết hạn trước khi trao đổi hoàn tất, gói tiếp theo có thể không được chuyển tới đúng máy.

### 4.2. Kết nối đi vào

Giả sử một máy khách Internet chủ động gửi SYN tới `203.0.113.5:443`. Nếu router không có ánh xạ phù hợp hoặc quy tắc chuyển tiếp cổng, nó không biết máy nội bộ nào phải nhận yêu cầu. Gói tin thường bị loại bỏ theo chính sách NAT/firewall.

Để công bố máy chủ nội bộ, quản trị viên có thể cấu hình DNAT hoặc port forwarding:

~~~text
203.0.113.5:443  --DNAT-->  192.168.1.20:443
~~~

Quy tắc này cho phép các kết nối phù hợp được chuyển tới máy chủ đã chọn. Máy chủ cần có dịch vụ đang lắng nghe, firewall nội bộ phải cho phép lưu lượng, và đường phản hồi phải quay lại qua thiết bị giữ trạng thái NAT tương ứng.

Port forwarding thường phù hợp với dịch vụ có địa chỉ nội bộ ổn định. Nếu máy chủ nhận địa chỉ mới qua DHCP, quy tắc có thể trỏ tới địa chỉ cũ. Có thể dùng DHCP reservation hoặc cấu hình địa chỉ phù hợp để duy trì đích chuyển tiếp.

### 4.3. NAT không tự tạo đường truy cập từ Internet

Một địa chỉ công cộng trên router không đồng nghĩa mọi thiết bị phía trong đều có thể được truy cập trực tiếp từ Internet. Với PAT, mỗi luồng thường cần một ánh xạ cụ thể. Nếu không có mục trạng thái hoặc quy tắc DNAT tương ứng, router không thể suy ra thiết bị nội bộ dự định nhận kết nối.

Đây là khác biệt quan trọng giữa hai hướng kết nối. Kết nối đi ra thường tạo trạng thái cần thiết cho phản hồi; kết nối mới đi vào cần một ánh xạ đã có, một quy tắc công bố dịch vụ hoặc một cơ chế thiết lập đường đi khác.

## 5. NAT và nguyên tắc kết nối đầu cuối

Nguyên tắc đầu cuối (end-to-end principle) trong thiết kế mạng khuyến khích đặt chức năng cần hiểu ngữ nghĩa ứng dụng ở các hệ thống đầu cuối khi có thể. Mạng trung gian chủ yếu chuyển tiếp dữ liệu; hai đầu cuối chịu trách nhiệm cho các chức năng như xác thực, độ tin cậy ở tầng ứng dụng và mã hóa.

NAT làm giảm tính trong suốt của mô hình này vì địa chỉ mà ứng dụng thấy ở bên trong có thể khác địa chỉ được quan sát từ Internet. Một máy không thể luôn công bố địa chỉ riêng của mình như một địa chỉ có thể định tuyến toàn cầu. Các kết nối mới từ bên ngoài còn phụ thuộc vào trạng thái và chính sách của thiết bị NAT.

NAT không khiến mọi giao tiếp đầu cuối trở nên bất khả thi. Các luồng do bên trong khởi tạo vẫn có thể trao đổi hai chiều thông qua ánh xạ trạng thái. Ảnh hưởng rõ nhất xuất hiện khi ứng dụng cần bên ngoài khởi tạo kết nối mới, nhiều thiết bị cần công bố dịch vụ, hoặc các đầu cuối phải trao đổi trực tiếp mà không có máy chủ trung gian.

### 5.1. Ảnh hưởng tới ứng dụng

Một số nhóm ứng dụng nhạy cảm với NAT:

- **Máy chủ tự lưu trữ:** dịch vụ web, SSH, trò chơi hoặc máy chủ tệp cần truy cập từ bên ngoài thường phải cấu hình port forwarding và firewall.
- **Gọi thoại và hội nghị trực tuyến:** hai thiết bị có thể cần trao đổi âm thanh/video trực tiếp; địa chỉ riêng trong payload hoặc cổng động có thể làm kết nối thất bại nếu không có cơ chế hỗ trợ.
- **Chia sẻ tệp ngang hàng (P2P):** hai máy phía sau NAT có thể không thể nhận kết nối mới từ nhau nếu không thiết lập được ánh xạ phù hợp.
- **Ứng dụng dùng UDP:** ánh xạ UDP có thể hết hạn khi không có lưu lượng, khiến ứng dụng cần gửi gói duy trì trạng thái (keepalive) hoặc thiết lập lại đường truyền.
- **Giao thức nhúng địa chỉ trong payload:** ứng dụng có thể gửi địa chỉ IP hoặc cổng trong phần dữ liệu. NAT chỉ sửa header IP/TCP/UDP thì chưa chắc sửa được thông tin bên trong payload.

Một số giao thức cũ hoặc giao thức đặc thù cần Application-Level Gateway (ALG), proxy hoặc relay để xử lý thông tin địa chỉ/cổng ở tầng ứng dụng. ALG có thể giúp một số giao thức hoạt động qua NAT, nhưng cũng tăng độ phức tạp và có thể gây lỗi khi thiết bị hiểu sai biến thể giao thức hoặc payload được mã hóa.

### 5.2. NAT traversal: STUN, TURN và ICE

Các ứng dụng thời gian thực và P2P thường cần kỹ thuật **NAT traversal** để tìm cách thiết lập đường truyền giữa các đầu cuối.

- **STUN** giúp một thiết bị biết địa chỉ và cổng công cộng mà máy chủ STUN quan sát được đối với yêu cầu của nó. Kết quả này cung cấp thông tin về ánh xạ đang được NAT tạo ra; nó không bảo đảm rằng mọi đầu cuối bên ngoài đều có thể gửi tới ánh xạ đó.
- **UDP hole punching** là kỹ thuật các đầu cuối phối hợp gửi gói UDP ra ngoài để tạo trạng thái ánh xạ/lọc ở hai thiết bị NAT. Khi điều kiện phù hợp, các gói tiếp theo có thể đi trực tiếp giữa hai đầu cuối.
- **ICE** thu thập và kiểm tra nhiều đường kết nối khả dĩ, chẳng hạn địa chỉ cục bộ, địa chỉ phản ánh qua STUN và đường relay. Hai đầu cuối thử các cặp địa chỉ để chọn đường hoạt động.
- **TURN** cung cấp máy chủ chuyển tiếp khi không thể tạo đường trực tiếp. Hai đầu cuối gửi dữ liệu qua relay, làm tăng lưu lượng và độ trễ nhưng tăng khả năng kết nối trong các mạng hạn chế.

~~~text
                 +------------------+
                 | Signaling service|
                 +------------------+
                    /            \
                   /              \
             +---------+      +---------+
             | NAT A   |      | NAT B   |
             +---------+      +---------+
                  \              /
                   \  direct    /
                    \ candidate/
                     +--------+
                     | Peer A |
                     | Peer B |
                     +--------+

Nếu đường trực tiếp thất bại:
Peer A  <---->  TURN relay  <---->  Peer B
~~~

STUN, ICE và TURN thường được phối hợp trong ứng dụng WebRTC. STUN giúp khám phá địa chỉ ánh xạ; ICE điều phối việc thử các đường; TURN làm đường dự phòng qua relay. Việc một máy chủ STUN trả về địa chỉ công cộng không đồng nghĩa rằng địa chỉ đó chắc chắn có thể nhận kết nối từ mọi nơi.

### 5.3. Vì sao hole punching không phải lúc nào cũng thành công?

Hành vi NAT khác nhau theo cách thiết bị tạo ánh xạ và lọc gói đến. Một số NAT cho phép gói đến từ nhiều địa chỉ nếu ánh xạ đã tồn tại; một số khác ràng buộc chặt hơn với địa chỉ hoặc cổng đích mà máy nội bộ từng liên lạc. NAT đối xứng (symmetric NAT) có thể tạo ánh xạ khác nhau tùy điểm đích, khiến địa chỉ/cổng mà STUN quan sát được không dùng được cho một peer khác.

Các yếu tố sau cũng có thể ngăn kết nối trực tiếp:

- Firewall chặn UDP hoặc các cổng cần thiết.
- Mạng của nhà cung cấp dịch vụ đặt thêm một lớp NAT.
- Một đầu cuối ở sau nhiều router NAT.
- NAT xóa ánh xạ UDP do hết thời gian chờ.
- Chính sách mạng doanh nghiệp chỉ cho phép một số lưu lượng nhất định.

Do đó, ứng dụng cần có phương án relay hoặc máy chủ trung gian khi kết nối trực tiếp không khả dụng. Cần kiểm tra thực tế trên nhiều loại mạng thay vì giả định rằng một kỹ thuật traversal sẽ hoạt động ở mọi nơi.

## 6. Double NAT và Carrier-Grade NAT

### 6.1. Double NAT

Double NAT xảy ra khi gói tin đi qua hai thiết bị thực hiện NAT trước khi tới Internet. Ví dụ, một router gia đình có NAT riêng nhưng cổng WAN của nó lại nhận địa chỉ riêng từ modem/router của nhà cung cấp:

~~~text
Thiết bị LAN
192.168.1.10
     |
     v
Router gia đình
WAN: 192.168.0.2
LAN: 192.168.1.1
     |
     v
Modem/router nhà cung cấp
WAN: địa chỉ công cộng
LAN: 192.168.0.1
     |
     v
Internet
~~~

Kết nối đi ra thường vẫn hoạt động vì mỗi thiết bị tạo ánh xạ riêng. Tuy nhiên, để truy cập máy chủ bên trong từ Internet, quản trị viên có thể phải cấu hình chuyển tiếp cổng ở cả hai thiết bị. Nếu chỉ cấu hình router gia đình, gói tin có thể dừng ở modem/router phía trước.

Một cách giảm lớp NAT là chuyển modem/router phía trước sang chế độ bridge nếu thiết bị và nhà cung cấp hỗ trợ, hoặc cấu hình thiết bị phía trước chuyển tiếp tới router phía sau. Thay đổi chế độ vận hành cần phù hợp với cấu hình truy cập Internet và dịch vụ thoại/truyền hình của nhà cung cấp.

### 6.2. Carrier-Grade NAT

**Carrier-Grade NAT (CGNAT)** là NAT được triển khai trong mạng của nhà cung cấp dịch vụ Internet. Nhiều thuê bao có thể cùng chia sẻ một nhóm địa chỉ IPv4 công cộng. Router gia đình có thể nhận một địa chỉ WAN thuộc không gian dùng chung thay vì địa chỉ IPv4 công cộng có thể định tuyến trực tiếp.

Một dải thường được dành cho không gian địa chỉ dùng chung giữa nhà cung cấp và thuê bao là `100.64.0.0/10` theo RFC 6598. Nếu giao diện WAN của router có địa chỉ thuộc dải này, đó là dấu hiệu có thể đang sử dụng CGNAT; cần kiểm tra thêm với nhà cung cấp vì chỉ một dấu hiệu không đủ kết luận toàn bộ cấu hình.

CGNAT làm cho port forwarding trên router gia đình không đủ để công bố máy chủ ra Internet. Gói tin từ Internet trước hết phải đi qua NAT của nhà cung cấp, nơi thuê bao thường không có quyền tạo quy tắc ánh xạ tùy ý. Một số nhà cung cấp cung cấp IPv4 công cộng riêng, dịch vụ mở cổng hoặc giải pháp truy cập từ xa thay thế theo gói dịch vụ.

## 7. NAT, firewall và IPv6

### 7.1. NAT không đồng nghĩa với firewall

NAT thay đổi thông tin địa chỉ/cổng và duy trì trạng thái ánh xạ. Firewall áp dụng chính sách cho phép, từ chối hoặc giới hạn lưu lượng dựa trên địa chỉ, cổng, giao thức, trạng thái kết nối và các tiêu chí khác.

Một thiết bị gia đình thường kết hợp NAT với firewall trạng thái (stateful firewall). Vì thiết bị chỉ có trạng thái cho các kết nối đi ra đã được khởi tạo, nhiều gói đến không mong muốn có thể bị chặn. Tuy nhiên, việc chặn đó là kết quả của chính sách lọc và xử lý trạng thái, không phải tính năng bảo mật được bảo đảm chỉ bởi phép dịch địa chỉ.

Không nên xem NAT như lớp bảo vệ duy nhất. Dịch vụ được port forward vẫn cần cập nhật bảo mật, xác thực mạnh, giới hạn quyền truy cập và firewall phù hợp.

### 7.2. IPv6 thay đổi bài toán địa chỉ

IPv6 có không gian địa chỉ rất lớn, cho phép nhiều thiết bị có địa chỉ định tuyến toàn cầu mà không cần chia sẻ một địa chỉ IPv4 công cộng bằng PAT. Điều này giúp khôi phục khả năng định địa chỉ đầu cuối rõ ràng hơn trong nhiều kiến trúc.

Tuy nhiên, có địa chỉ IPv6 toàn cầu không có nghĩa mọi gói tin đều được phép đi vào. Firewall IPv6 vẫn có thể chặn kết nối mới không được yêu cầu, và quản trị viên vẫn cần chính sách truy cập rõ ràng. Việc loại bỏ nhu cầu PAT không loại bỏ nhu cầu bảo vệ mạng.

Trong môi trường chuyển đổi IPv4/IPv6, có các cơ chế như NAT64 kết hợp DNS64 để cho máy khách IPv6 truy cập một số dịch vụ chỉ có IPv4. Đây là bài toán chuyển đổi giữa hai họ địa chỉ và cần thiết kế riêng; không nên nhầm nó với PAT thông thường trong mạng IPv4.

## 8. Những giới hạn và lỗi thường gặp khi vận hành NAT

Một số lỗi thực tế xuất phát từ giả định sai về ánh xạ và trạng thái:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Truy cập Internet đi ra được nhưng không truy cập được máy chủ nội bộ từ ngoài | Chưa có DNAT/port forwarding hoặc firewall chặn | Kiểm tra IP công cộng, quy tắc chuyển tiếp và firewall ở từng lớp |
| Port forwarding đã cấu hình nhưng vẫn không truy cập được | CGNAT, double NAT, sai IP nội bộ hoặc dịch vụ không lắng nghe | Kiểm tra địa chỉ WAN, các router trung gian và cổng dịch vụ |
| Cuộc gọi hoặc P2P kết nối lúc được lúc không | Ánh xạ UDP hết hạn, NAT lọc chặt hoặc thay đổi cổng | Kiểm tra keepalive, ICE candidate và relay |
| Một số ứng dụng cũ lỗi khi qua NAT | Payload chứa địa chỉ/cổng hoặc giao thức cần ALG | Kiểm tra đặc tả ứng dụng, ALG, proxy hoặc relay |
| Kết nối bị ngắt sau thời gian không hoạt động | Mục trạng thái NAT hết hạn | Kiểm tra timeout TCP/UDP và cơ chế duy trì kết nối |
| Nhiều kết nối mới thất bại khi tải cao | Cạn cổng ánh xạ hoặc giới hạn bảng trạng thái | Theo dõi số mục NAT, cổng khả dụng và giới hạn thiết bị |

Khi điều tra, cần xác định vị trí thiết bị NAT, địa chỉ trước và sau chuyển đổi, giao thức, cổng nguồn/đích và thời điểm mục trạng thái được tạo hoặc hết hạn. Ghi lại cả hai phía của thiết bị giúp xác định gói tin bị mất trước NAT, tại NAT hay sau NAT.

## 9. Quy trình thiết kế và kiểm tra cấu hình NAT/PAT

Khi cần cho phép một ứng dụng hoạt động qua NAT, có thể đi theo trình tự sau:

1. **Xác định hướng kết nối:** ứng dụng chỉ tạo kết nối đi ra hay cần nhận kết nối mới từ bên ngoài?
2. **Xác định đường đi:** liệt kê router, firewall, modem và lớp NAT của nhà cung cấp có thể nằm trên đường truyền.
3. **Xác định giao thức và cổng:** phân biệt TCP, UDP, ICMP và các cổng động mà ứng dụng thực sự sử dụng.
4. **Chọn kiểu chuyển đổi:** SNAT/PAT cho lưu lượng đi ra; DNAT hoặc port forwarding khi công bố dịch vụ nội bộ.
5. **Thiết lập chính sách firewall:** chỉ cho phép giao thức, cổng và nguồn cần thiết; không mở rộng phạm vi truy cập tùy tiện.
6. **Kiểm tra đường phản hồi:** bảo đảm phản hồi đi qua thiết bị có trạng thái ánh xạ và không bị định tuyến bất đối xứng làm mất trạng thái.
7. **Kiểm tra thời hạn và tải:** quan sát timeout, số lượng mục trạng thái, cổng được cấp và hành vi khi nhiều kết nối đồng thời.
8. **Kiểm thử từ mạng bên ngoài:** thử bằng một kết nối thực sự ở ngoài mạng nội bộ; truy cập địa chỉ công cộng từ bên trong có thể phụ thuộc tính năng hairpin NAT.
9. **Chuẩn bị phương án dự phòng:** nếu không thể nhận kết nối trực tiếp do CGNAT hoặc chính sách mạng, xem xét IPv4 công cộng, IPv6, VPN, reverse tunnel hoặc relay.

Một lưu ý quan trọng: truy cập địa chỉ công cộng của chính router từ một máy ở cùng mạng nội bộ được gọi là hairpin NAT hoặc NAT loopback. Không phải router nào cũng hỗ trợ. Vì vậy, việc dịch vụ không truy cập được bằng địa chỉ công cộng từ trong LAN chưa đủ chứng minh port forwarding từ Internet bị lỗi. Hãy kiểm tra từ một mạng bên ngoài độc lập.

## 10. Những điểm cần ghi nhớ

NAT thay đổi địa chỉ IP; SNAT thay địa chỉ nguồn, DNAT thay địa chỉ đích. PAT bổ sung việc chuyển đổi số cổng để nhiều thiết bị có thể chia sẻ một địa chỉ IPv4 công cộng. Thiết bị NAT/PAT lưu trạng thái ánh xạ để chuyển gói phản hồi về đúng đầu cuối bên trong.

Các kết nối đi ra thường tạo được ánh xạ khi bắt đầu trao đổi, trong khi kết nối mới đi vào cần ánh xạ có sẵn, quy tắc DNAT hoặc cơ chế traversal. Điều này ảnh hưởng đến máy chủ tự lưu trữ, ứng dụng thời gian thực và P2P. STUN, ICE và TURN giúp ứng dụng tìm đường trực tiếp hoặc dùng relay khi cần; double NAT và CGNAT có thể làm việc công bố dịch vụ khó hơn.

NAT/PAT giải quyết một phần bài toán địa chỉ IPv4, nhưng làm tăng trạng thái và giảm tính trong suốt của kết nối đầu cuối. Cần kết hợp chúng với firewall, quản lý vòng đời ánh xạ, giám sát và thiết kế ứng dụng phù hợp. IPv6 giảm nhu cầu chia sẻ địa chỉ bằng PAT, nhưng vẫn cần chính sách lọc và bảo vệ ở biên mạng.

### Câu hỏi tự kiểm tra

1. SNAT và DNAT khác nhau ở trường địa chỉ nào trong gói tin?
2. PAT dùng thông tin nào để phân biệt hai luồng cùng đi qua một địa chỉ IPv4 công cộng?
3. Vì sao phản hồi của một kết nối đi ra có thể được NAT chuyển về máy nội bộ, nhưng một kết nối mới đi vào thường cần port forwarding?
4. Bảng trạng thái NAT cần lưu những thông tin nào để chuyển tiếp gói phản hồi?
5. NAT có đồng nghĩa với firewall hay mã hóa dữ liệu không? Giải thích.
6. Vì sao CGNAT khiến port forwarding trên router gia đình có thể không đủ?
7. STUN, ICE và TURN đóng vai trò gì trong việc thiết lập kết nối giữa hai đầu cuối?
8. IPv6 làm giảm nhu cầu PAT như thế nào, và vì sao firewall vẫn cần thiết?
