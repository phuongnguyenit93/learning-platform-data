# Khác biệt phân mảnh giữa IPv4 và IPv6

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích MTU, phân mảnh IP và lý do một gói tin có thể vượt quá MTU trên đường truyền.
- Đọc các trường phân mảnh của IPv4 như Identification, DF, MF và Fragment Offset.
- Mô tả cách IPv6 dùng Fragment extension header và vì sao router IPv6 không phân mảnh gói tin.
- Phân biệt phân mảnh IP với việc TCP chia dữ liệu thành segment.
- Giải thích vai trò của Path MTU Discovery (PMTUD) và tác động của phân mảnh đến TCP, UDP.
- Dùng công cụ bắt gói và kiểm tra MTU để tìm lỗi liên quan đến gói tin quá lớn.

## 1. MTU và phân mảnh IP

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói dữ liệu tầng mạng mà một liên kết có thể mang trong một lần truyền. Với Ethernet thông thường, MTU IP thường là 1500 byte. Con số này tính kích thước gói IP, không tính header Ethernet và phần overhead của tầng liên kết.

Một đường truyền có thể đi qua nhiều liên kết với MTU khác nhau. **Path MTU (PMTU)** là MTU nhỏ nhất trên toàn đường đi từ nguồn đến đích. Một gói IP có thể phù hợp với MTU của mạng LAN nhưng quá lớn đối với một liên kết trung gian, chẳng hạn đường hầm VPN hoặc kết nối có encapsulation.

Khi gói IP lớn hơn MTU của liên kết kế tiếp, thiết bị gửi phải xử lý tình huống đó. Tùy phiên bản IP và các cờ điều khiển, gói có thể được chia thành các mảnh (fragments), hoặc bị loại bỏ và báo lỗi về nguồn. Phân mảnh xảy ra ở tầng IP; nó không phải là thao tác chia dữ liệu của ứng dụng.

~~~mermaid
flowchart TD
    A[Nguồn tạo gói IP] --> B{Gói có vừa MTU kế tiếp?}
    B -->|Có| C[Chuyển tiếp gói]
    B -->|Không| D{Phiên bản IP và chính sách phân mảnh?}
    D -->|IPv4, DF = 0| E[Có thể phân mảnh IPv4]
    D -->|IPv4, DF = 1| F[Loại bỏ và báo lỗi nếu có thể]
    D -->|IPv6 qua router| G[Router loại bỏ và gửi Packet Too Big]
    E --> H[Đích tái lắp mảnh]
    F --> I[Nguồn điều chỉnh kích thước]
    G --> I
~~~

Mỗi mảnh IP được truyền như một gói IP riêng. Nếu một mảnh bị mất, đích không thể tái lắp toàn bộ datagram ban đầu. Vì vậy, phân mảnh làm tăng overhead và khiến một gói lớn phụ thuộc vào việc tất cả các mảnh đều đến nơi.

## 2. Phân mảnh trong IPv4

Header IPv4 có các trường hỗ trợ phân mảnh:

- **Identification:** giá trị dùng để nhận biết các mảnh thuộc cùng một datagram gốc.
- **DF (Don't Fragment):** nếu được đặt thành 1, gói không được phân mảnh. Nếu một router cần gửi gói qua liên kết có MTU nhỏ hơn, router phải loại bỏ gói và thường gửi ICMP báo cần phân mảnh.
- **MF (More Fragments):** bằng 1 nếu còn mảnh tiếp theo; bằng 0 ở mảnh cuối cùng của datagram.
- **Fragment Offset:** vị trí dữ liệu của mảnh trong payload ban đầu, tính theo đơn vị 8 byte.

Khi phân mảnh, mỗi mảnh có header IPv4 riêng. Các mảnh cùng datagram có cùng địa chỉ nguồn, địa chỉ đích, giao thức và Identification; Fragment Offset cho biết vị trí dữ liệu, còn MF cho biết đã đến mảnh cuối hay chưa. Mảnh đầu tiên có offset bằng 0; nếu còn mảnh sau thì MF bằng 1. Mảnh cuối có MF bằng 0.

Ví dụ, giả sử một datagram IPv4 có 4000 byte payload và cần đi qua liên kết MTU 1500 byte. Với header IPv4 cơ bản 20 byte, mỗi mảnh có thể mang tối đa 1480 byte payload. 1480 chia hết cho 8 nên phù hợp với cách biểu diễn Fragment Offset. Datagram có thể được chia thành ba mảnh:

| Mảnh | Payload của mảnh | Fragment Offset | MF |
|---|---:|---:|---:|
| 1 | 1480 byte | 0 | 1 |
| 2 | 1480 byte | 185 | 1 |
| 3 | 1040 byte | 370 | 0 |

Offset của mảnh thứ hai là `1480 / 8 = 185`; offset của mảnh thứ ba là `2960 / 8 = 370`. Mỗi mảnh còn có header IPv4 20 byte, nên kích thước lần lượt là 1500, 1500 và 1060 byte. Ví dụ giả định không có IPv4 options và liên kết có MTU đúng 1500 byte.

IPv4 cho phép nguồn tạo mảnh và cho phép router phân mảnh gói khi DF bằng 0. Các mảnh được tái lắp tại máy đích cuối cùng, không phải tại từng router trung gian. Nếu một mảnh bị mất hoặc không đến trước khi bộ đệm tái lắp hết thời gian chờ, toàn bộ datagram không thể được tái lắp và sẽ bị loại bỏ.

## 3. Phân mảnh trong IPv6

Header IPv6 cơ bản không có các trường DF, MF và Fragment Offset như IPv4. IPv6 dùng một **Fragment extension header** riêng khi nguồn cần chia một gói thành nhiều mảnh.

Điểm khác biệt quan trọng là **router IPv6 không phân mảnh gói tin khi chuyển tiếp**. Nếu gói lớn hơn MTU của liên kết kế tiếp, router loại bỏ gói và gửi thông điệp ICMPv6 **Packet Too Big** về nguồn. Nguồn có trách nhiệm giảm kích thước gói hoặc tạo các mảnh IPv6 nếu giao thức phía trên và ứng dụng cần truyền datagram lớn.

Fragment extension header chứa thông tin cần để tái lắp, gồm:

- **Identification:** giá trị 32 bit giúp ghép các mảnh thuộc cùng một gói gốc.
- **Fragment Offset:** vị trí dữ liệu của mảnh, tính theo đơn vị 8 byte.
- **M flag:** cho biết còn mảnh tiếp theo hay đây là mảnh cuối.

Mỗi mảnh IPv6 mang header IPv6 và Fragment extension header. Các extension header nằm trước Fragment header được sao chép theo quy tắc của IPv6; phần dữ liệu sau Fragment header được chia thành các mảnh. Chỉ đích cuối cùng tái lắp gói ban đầu.

IPv6 yêu cầu mọi liên kết phải hỗ trợ MTU tối thiểu 1280 byte. Nếu một liên kết không thể truyền gói 1280 byte nguyên vẹn, tầng liên kết phải cung cấp cơ chế phân mảnh và tái lắp riêng để IPv6 vẫn có thể hoạt động với kích thước tối thiểu này.

~~~mermaid
sequenceDiagram
    participant S as Nguồn IPv6
    participant R as Router IPv6
    participant D as Đích
    S->>R: Gói IPv6 lớn hơn MTU kế tiếp
    R-->>S: ICMPv6 Packet Too Big (MTU phù hợp)
    Note over S: Nguồn giảm kích thước hoặc tạo Fragment header
    S->>R: Các mảnh IPv6 phù hợp MTU
    R->>D: Chuyển tiếp từng mảnh
    Note over D: Đích tái lắp gói ban đầu
~~~

Như vậy, IPv6 chuyển trách nhiệm quyết định kích thước và phân mảnh về nguồn. Router trung gian chỉ chuyển tiếp gói phù hợp MTU hoặc báo cho nguồn biết cần điều chỉnh.

## 4. So sánh phân mảnh IPv4 và IPv6

| Tiêu chí | IPv4 | IPv6 |
|---|---|---|
| Thông tin phân mảnh | Các trường trong header IPv4: Identification, DF, MF, Fragment Offset | Fragment extension header riêng |
| Router có phân mảnh khi chuyển tiếp? | Có thể, nếu DF = 0 | Không |
| Nguồn có thể phân mảnh? | Có | Có, bằng Fragment extension header |
| Khi gói quá lớn và không được phân mảnh | Với DF = 1, router loại bỏ và thường gửi ICMP Destination Unreachable, code Fragmentation Needed | Router loại bỏ và gửi ICMPv6 Packet Too Big |
| Nơi tái lắp | Đích cuối cùng | Đích cuối cùng |
| MTU tối thiểu bắt buộc | Không có MTU tối thiểu chung cho mọi liên kết; host IPv4 phải sẵn sàng nhận datagram 576 byte | Mọi liên kết IPv6 phải hỗ trợ MTU tối thiểu 1280 byte |

IPv6 không loại bỏ hoàn toàn khả năng phân mảnh. Nó thay đổi nơi và cách phân mảnh xảy ra: nguồn có thể tạo Fragment header, còn router không tự chia gói khi chuyển tiếp. Trong thiết kế mạng hiện đại, cả hai phiên bản IP đều nên hạn chế phụ thuộc vào phân mảnh bằng cách tìm và tuân thủ PMTU.

## 5. Path MTU Discovery

**Path MTU Discovery (PMTUD)** giúp nguồn tìm kích thước gói IP lớn nhất có thể đi qua toàn bộ đường truyền mà không cần router phân mảnh.

Với IPv4, PMTUD truyền các gói có DF được đặt thành 1. Nếu một router gặp liên kết có MTU nhỏ hơn kích thước gói, router loại bỏ gói và gửi ICMP Destination Unreachable, mã 4 (Fragmentation Needed), kèm thông tin MTU kế tiếp nếu có. Nguồn giảm kích thước gói rồi thử lại.

Với IPv6, router gửi ICMPv6 Packet Too Big (Type 2) khi gói quá lớn. Thông điệp này chứa MTU của liên kết khiến gói không thể đi qua. Nguồn dùng thông tin đó để điều chỉnh kích thước gói; router không tạo fragment thay nguồn.

~~~mermaid
flowchart TD
    A[Nguồn gửi gói theo kích thước hiện tại] --> B[Router trên đường đi]
    B --> C{Kích thước có vừa MTU?}
    C -->|Có| D[Đích nhận gói]
    C -->|Không| E[ICMP báo Fragmentation Needed hoặc Packet Too Big]
    E --> F[Nguồn cập nhật PMTU]
    F --> G[Giảm kích thước gói]
    G --> A
~~~

PMTUD chỉ hoạt động tốt khi thông điệp ICMP cần thiết có thể quay về nguồn. Nếu firewall hoặc thiết bị mạng chặn ICMP, nguồn có thể tiếp tục gửi gói quá lớn mà không nhận được thông tin cần thiết. Hiện tượng này thường được gọi là **PMTU black hole**: kết nối có thể thiết lập thành công, một số dữ liệu nhỏ vẫn đi qua, nhưng các phản hồi hoặc nội dung lớn bị treo.

Một hướng bổ sung là **Packetization Layer PMTUD (PLPMTUD)**. Cơ chế này dùng phản hồi ở tầng packetization hoặc tầng giao vận để dò kích thước gói phù hợp, giảm sự phụ thuộc vào việc nhận được thông báo ICMP. PLPMTUD không có nghĩa là có thể chặn toàn bộ ICMP an toàn; các thông điệp lỗi cần thiết cho hoạt động mạng vẫn phải được xử lý đúng.

## 6. Phân mảnh IP ảnh hưởng thế nào đến TCP và UDP?

### TCP: dùng MSS để tránh phân mảnh IP

TCP cung cấp luồng byte và tự chia luồng dữ liệu thành các segment. Mỗi segment được đóng trong một gói IP. Kích thước dữ liệu TCP tối đa trong một segment được gọi là **MSS (Maximum Segment Size)**; MSS chỉ tính phần dữ liệu TCP, không bao gồm header IP và header TCP.

Trong bắt tay TCP, mỗi đầu có thể quảng bá MSS mà nó sẵn sàng nhận. MSS thường được tính dựa trên MTU giao diện và kích thước header IP/TCP cơ bản. Ví dụ với MTU 1500 byte, không có IP options hay IPv6 extension headers:

| Trường hợp | Header IP | Header TCP cơ bản | MSS xấp xỉ |
|---|---:|---:|---:|
| IPv4 | 20 byte | 20 byte | 1460 byte |
| IPv6 | 40 byte | 20 byte | 1440 byte |

TCP options và các header mở rộng làm tăng overhead thực tế của từng gói. TCP phải tính đến chúng khi tạo segment để kích thước gói không vượt PMTU. MSS được quảng bá trong handshake là giới hạn dữ liệu mà đầu nhận sẵn sàng nhận; PMTU trên đường đi vẫn có thể thấp hơn MTU của giao diện nguồn, vì vậy TCP cần điều chỉnh theo PMTUD hoặc PLPMTUD.

Nếu TCP dùng segment phù hợp PMTU, IP có thể chuyển mỗi segment thành một gói vừa MTU mà không cần phân mảnh. Điều này thường đáng tin cậy và hiệu quả hơn việc để một segment bị IP chia thành nhiều mảnh: nếu một fragment bị mất, toàn bộ datagram IP phải được tái lắp trước khi TCP có thể xử lý segment đó.

### UDP: một datagram có thể cần nhiều mảnh IP

UDP giữ ranh giới datagram của ứng dụng. UDP không tự chia một datagram ứng dụng thành nhiều datagram nhỏ hơn để phù hợp PMTU. Nếu datagram UDP sau khi đóng header IP vượt MTU, IP có thể phân mảnh nó theo quy tắc của IPv4 hoặc IPv6; nếu không thể phân mảnh, gói sẽ bị loại bỏ và nguồn cần điều chỉnh.

UDP không có ACK hay retransmission tích hợp. Nếu một mảnh của datagram UDP bị mất, đích không thể tái lắp datagram đó; ứng dụng nhận được datagram bị thiếu hoàn toàn. Vì vậy, ứng dụng UDP thường nên giới hạn kích thước datagram theo PMTU, hoặc tự thiết kế phân mảnh ở tầng ứng dụng với số thứ tự, phát hiện thiếu mảnh và chính sách truyền lại phù hợp.

Ví dụ, với MTU 1500 byte và chỉ dùng header cơ bản, payload UDP tối đa của một gói không phân mảnh xấp xỉ 1472 byte trên IPv4 (`1500 - 20 - 8`) và 1452 byte trên IPv6 (`1500 - 40 - 8`). Đây là giới hạn minh họa tại MTU 1500; PMTU thực tế có thể thấp hơn do VPN, tunnel, PPPoE hoặc encapsulation khác.

## 7. Ví dụ và cách chẩn đoán

Giả sử máy khách gửi dữ liệu qua một đường truyền có MTU 1500 byte, nhưng một tunnel trên đường đi chỉ cho phép gói IP 1400 byte. Nếu nguồn cứ gửi gói 1500 byte:

- Với IPv4 và DF = 0, router có thể phân mảnh gói để từng mảnh vừa MTU 1400 byte.
- Với IPv4 và DF = 1, router phải loại bỏ gói và gửi ICMP Fragmentation Needed nếu có thể.
- Với IPv6, router loại bỏ gói và gửi ICMPv6 Packet Too Big; nguồn cần giảm kích thước hoặc tạo fragment.
- Với TCP, PMTUD/MSS phù hợp giúp tạo segment vừa PMTU 1400 byte.
- Với UDP, ứng dụng cần gửi datagram nhỏ hơn hoặc có cơ chế xử lý datagram lớn; không nên dựa vào phân mảnh IP để truyền thông điệp lớn.

### Các dấu hiệu trong bản bắt gói

| Dấu hiệu | Ý nghĩa cần kiểm tra |
|---|---|
| IPv4 có MF = 1 hoặc Fragment Offset khác 0 | Gói IPv4 là một mảnh của datagram đã phân mảnh. |
| IPv4 DF = 1 và xuất hiện ICMP Fragmentation Needed | Gói vượt MTU của chặng kế tiếp và không được phép phân mảnh. |
| Có ICMPv6 Packet Too Big | Router IPv6 thông báo gói quá lớn và cung cấp MTU cần tuân thủ. |
| Chỉ dữ liệu lớn bị treo, dữ liệu nhỏ hoạt động | Có thể liên quan PMTU black hole hoặc ICMP bị lọc. |
| Một UDP datagram lớn xuất hiện dưới dạng nhiều mảnh IP | Cần kiểm tra PMTU và rủi ro mất toàn bộ datagram khi một mảnh bị mất. |

Wireshark có thể dùng các display filter sau để bắt đầu phân tích:

    ip.flags.mf == 1 || ip.frag_offset > 0
    icmp.type == 3 && icmp.code == 4
    icmpv6.type == 2

Với IPv6, hãy kiểm tra phần extension headers của gói để tìm Fragment header. Không phải mọi gói IPv6 đều có Fragment header; phần lớn lưu lượng TCP bình thường nên được điều chỉnh theo PMTU để không cần phân mảnh.

Trên Windows, có thể thử một gói ICMPv4 không phân mảnh bằng lệnh sau:

    ping -f -l 1472 <địa-chỉ-IPv4-đích>

`-f` đặt cờ Don't Fragment và `-l 1472` đặt kích thước payload ICMP. Thay `<địa-chỉ-IPv4-đích>` bằng địa chỉ máy đích có thể kiểm tra. Cộng thêm 8 byte ICMP và 20 byte IPv4 sẽ thành gói IP 1500 byte. Nếu cần thử kích thước khác, giảm payload từng bước và ghi nhận phản hồi. Kết quả còn phụ thuộc việc ICMP có được cho phép trên đường đi hay không; ping thất bại không tự động chứng minh MTU quá nhỏ.

Một quy trình chẩn đoán thực tế:

1. Xác định giao thức, địa chỉ nguồn/đích và kích thước gói đang gặp lỗi.
2. Kiểm tra MTU trên giao diện nguồn, đường đi và các tunnel hoặc lớp encapsulation.
3. Bắt gói ở nguồn và, nếu có thể, ở phía sau liên kết nghi ngờ để xem gói có bị phân mảnh hay bị loại bỏ.
4. Với IPv4, kiểm tra DF, MF, Fragment Offset và ICMP Fragmentation Needed. Với IPv6, kiểm tra ICMPv6 Packet Too Big và Fragment extension header.
5. Kiểm tra firewall có cho phép các thông điệp ICMP cần thiết quay về nguồn hay không.
6. Với TCP, kiểm tra MSS và khả năng PMTUD/PLPMTUD. Với UDP, kiểm tra kích thước datagram và cách ứng dụng phản ứng khi mất datagram.

Lưu ý khi bắt gói ngay trên máy gửi: các tính năng offload như TSO, GSO hoặc GRO có thể khiến bản bắt gói ở host hiển thị đơn vị dữ liệu lớn hơn gói thực tế trên dây. Khi kết quả có vẻ vượt MTU, hãy so sánh với bản bắt gói trên giao diện vật lý hoặc thiết bị mạng trung gian trước khi kết luận có phân mảnh.

## 8. Những nhầm lẫn thường gặp

- **“IPv6 không hỗ trợ phân mảnh.”** IPv6 vẫn hỗ trợ phân mảnh bằng Fragment extension header; chỉ nguồn mới tạo fragment, router không phân mảnh khi chuyển tiếp.
- **“Router IPv4 luôn phân mảnh gói quá lớn.”** Router chỉ có thể phân mảnh khi DF bằng 0. Khi DF bằng 1, router phải loại bỏ gói và báo lỗi nếu có thể.
- **“TCP segmentation và IP fragmentation là một.”** TCP segmentation chia luồng byte thành segment ở tầng giao vận. IP fragmentation chia một datagram IP thành các mảnh ở tầng Internet.
- **“Một mảnh bị mất chỉ làm mất một phần dữ liệu ứng dụng.”** Nếu một fragment bị mất, toàn bộ datagram IP không thể tái lắp. TCP có thể phục hồi segment nhờ truyền lại; UDP không có cơ chế này tích hợp.
- **“Chặn ICMP giúp mạng an toàn và không ảnh hưởng truyền dữ liệu.”** Chặn các thông điệp ICMP cần thiết có thể làm PMTUD thất bại, khiến kết nối chỉ hoạt động với dữ liệu nhỏ.

## Ghi nhớ

MTU giới hạn kích thước gói IP trên từng liên kết; PMTU là MTU nhỏ nhất trên đường đi. IPv4 có thể phân mảnh tại nguồn hoặc router nếu DF bằng 0, dùng Identification, MF và Fragment Offset để tái lắp ở đích. IPv6 dùng Fragment extension header, chỉ nguồn phân mảnh; router gửi Packet Too Big khi gói vượt MTU. PMTUD giúp nguồn điều chỉnh kích thước để tránh phân mảnh. TCP thường dùng MSS và PMTU để tạo segment vừa đường truyền, trong khi ứng dụng UDP cần chú ý kích thước datagram vì mất một fragment sẽ làm mất toàn bộ datagram.
