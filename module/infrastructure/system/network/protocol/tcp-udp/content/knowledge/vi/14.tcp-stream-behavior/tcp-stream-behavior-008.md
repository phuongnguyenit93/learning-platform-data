# Dữ liệu khẩn và giới hạn khi dùng OOB

TCP cung cấp một luồng byte có thứ tự. Ứng dụng gửi byte vào socket và phía nhận đọc lại luồng đó; TCP không giữ ranh giới của từng lần gọi send hoặc write. Tuy nhiên, TCP có một cơ chế đặc biệt gọi là **urgent data** (dữ liệu khẩn), thường được ứng dụng truy cập qua API **out-of-band (OOB)**. Cơ chế này cho phép đánh dấu một vị trí trong luồng byte để báo cho ứng dụng biết có dữ liệu cần chú ý ngay, chẳng hạn tín hiệu ngắt trong một phiên terminal tương tác.

Tên gọi OOB dễ gây hiểu nhầm. Dữ liệu khẩn vẫn thuộc không gian số thứ tự của kết nối TCP và vẫn chịu các quy tắc truyền tải của TCP. URG không tạo ra một kênh mạng độc lập, không bảo đảm byte khẩn vượt qua các byte đã gửi trước đó và cũng không tự biến dữ liệu thành gói có độ ưu tiên cao trên đường truyền.

Bài học này giải thích cờ URG và urgent pointer, cách socket API biểu diễn dữ liệu OOB, những khác biệt giữa các hệ điều hành và lý do cơ chế này có giới hạn trong ứng dụng hiện đại.

## 1. Urgent data là gì?

Một luồng TCP bình thường có thể chứa cả dữ liệu thông thường lẫn thông tin điều khiển của ứng dụng. Nếu ứng dụng cần báo một sự kiện đặc biệt trong khi luồng đang truyền, TCP cung cấp hai thành phần liên quan:

- **URG flag:** cờ trong TCP header cho biết urgent pointer có ý nghĩa đối với segment này.
- **Urgent pointer:** trường chỉ ra ranh giới của vùng dữ liệu được đánh dấu khẩn, dựa trên số thứ tự TCP.

Trong cách mô tả của TCP hiện đại, urgent pointer xác định số thứ tự của octet **ngay sau** vùng urgent data. Cách diễn giải urgent pointer từng có khác biệt giữa các triển khai cũ và các API hệ điều hành. Khi dùng socket API, ứng dụng nên tuân theo tài liệu của nền tảng thay vì tự giả định rằng pointer luôn trỏ trực tiếp vào byte khẩn.

Urgent data được thiết kế cho các tình huống điều khiển tương tác. Một ví dụ lịch sử là phiên terminal từ xa: người dùng gửi tín hiệu interrupt để yêu cầu chương trình ở đầu kia dừng hoặc hủy thao tác đang chạy, ngay cả khi phiên vẫn còn dữ liệu thông thường đang được truyền.

### URG không phải một kênh riêng

Hãy hình dung ứng dụng gửi:

~~~text
Dữ liệu thông thường:  A B C
Dữ liệu được đánh dấu:       X
Dữ liệu tiếp theo:             D E
~~~

TCP vẫn đánh số các byte trong cùng một không gian sequence number. Urgent pointer đánh dấu ranh giới liên quan đến X. API OOB có thể cho ứng dụng nhận byte khẩn theo một cách riêng với thao tác đọc luồng thông thường, nhưng dữ liệu đó không được truyền trên một kết nối thứ hai hoặc một kênh độc lập.

Các byte thông thường đứng trước vị trí urgent vẫn đứng trước nó trong luồng TCP. TCP không bỏ qua những byte đó để đưa byte khẩn đến ứng dụng trước. Việc ứng dụng có thể lấy dữ liệu qua một lời gọi recv đặc biệt là hành vi ở giao diện socket, không phải bằng chứng rằng dữ liệu đã đi nhanh hơn trên mạng.

## 2. Cách TCP đánh dấu vùng urgent

TCP header có trường sequence number và urgent pointer. Khi URG được bật, receiver biết urgent pointer có hiệu lực và có thể xác định vị trí urgent mark trong luồng.

~~~text
Một phần luồng byte TCP (minh họa):

Sequence number tăng theo từng byte  ------------------------>

... [A] [B] [C] [X] [D] [E] ...
                  ^   ^
                  |   |
             vùng urgent
                      urgent pointer đánh dấu ranh giới
                      ngay sau vùng urgent
~~~

Urgent pointer không mang nội dung dữ liệu. Nội dung vẫn nằm trong payload TCP; cờ URG và pointer chỉ bổ sung thông tin về vị trí. Receiver phải kết hợp sequence number của segment với urgent pointer để hiểu vị trí đó trong luồng.

URG là một cờ TCP, không phải cờ của IP hay UDP. Nó cũng không tương đương với DSCP, IP precedence hoặc cơ chế QoS của router. Thiết bị mạng không có nghĩa vụ đưa segment mang URG vào hàng đợi ưu tiên.

### Một ví dụ theo sequence number

Giả sử byte đầu tiên của đoạn minh họa có sequence number 1000:

| Byte | Sequence number | Ý nghĩa |
|---|---:|---|
| A | 1000 | Byte thông thường |
| B | 1001 | Byte thông thường |
| C | 1002 | Byte thông thường |
| X | 1003 | Byte được đánh dấu urgent |
| D | 1004 | Byte thông thường tiếp theo |

Theo cách biểu diễn urgent pointer như ranh giới ngay sau vùng urgent, pointer có thể chỉ đến sequence number 1004. Ví dụ này chỉ minh họa cách xác định ranh giới; chi tiết offset trong TCP header và cách API trình bày dữ liệu cần được hiểu theo chuẩn TCP cùng tài liệu hệ điều hành.

## 3. Đọc và ghi OOB qua socket API

Trên các hệ thống cung cấp Berkeley sockets, ứng dụng có thể dùng cờ MSG_OOB khi gửi hoặc nhận:

~~~c
/* Gửi một byte urgent trên socket TCP đã kết nối. */
char urgent_byte = '!';
ssize_t sent = send(fd, &urgent_byte, 1, MSG_OOB);

/* Nhận byte urgent theo chế độ out-of-line. */
char received_urgent;
ssize_t n = recv(fd, &received_urgent, 1, MSG_OOB);
~~~

Đây là ví dụ API ở mức khái niệm. Ứng dụng thật cần kiểm tra giá trị trả về, xử lý lỗi, nonblocking socket và các khác biệt của hệ điều hành. Không nên mặc định rằng mọi nền tảng đều cho phép gửi hoặc nhận nhiều byte urgent theo cùng một cách.

Trên nhiều triển khai socket kiểu BSD, dữ liệu OOB thường được xử lý như một byte urgent tại một thời điểm. Nếu ứng dụng gửi nhiều lần urgent trước khi receiver xử lý mark trước đó, trạng thái urgent có thể được cập nhật hoặc ghi đè theo cách phụ thuộc triển khai. Vì vậy, không nên xây dựng một giao thức điều khiển cần hàng đợi nhiều thông điệp khẩn chỉ dựa trên MSG_OOB.

### Hai cách receiver nhìn thấy dữ liệu urgent

Receiver thường có hai lựa chọn:

1. **Out-of-line:** không bật SO_OOBINLINE; ứng dụng nhận urgent data qua recv với MSG_OOB. Dữ liệu thông thường vẫn được đọc qua recv/read thông thường.
2. **Inline:** bật SO_OOBINLINE; dữ liệu urgent được đưa vào luồng đọc thông thường tại vị trí mark. Ứng dụng đọc byte theo thứ tự của stream và có thể kiểm tra vị trí urgent mark.

Ví dụ bật inline:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_OOBINLINE,
           &enabled, sizeof(enabled));
~~~

Tên tùy chọn và chi tiết sử dụng cần đối chiếu với hệ điều hành đích. Khi bật inline, ứng dụng không lấy byte urgent bằng recv(MSG_OOB) theo cách out-of-line thông thường; nó đọc byte qua luồng dữ liệu và kiểm tra mark nếu cần xử lý đặc biệt.

### Phát hiện urgent condition

Một số API thông báo socket có điều kiện urgent:

- Với select, socket có thể xuất hiện trong tập ngoại lệ (exception set).
- Với poll, hệ điều hành có thể báo sự kiện POLLPRI.
- Trên POSIX, sockatmark() có thể giúp xác định liệu vị trí đọc tiếp theo có đang ở urgent mark hay không.

Các sự kiện này báo rằng có urgent condition hoặc đã đến vị trí mark. Chúng không có nghĩa ứng dụng đã nhận và xử lý byte khẩn. Ứng dụng vẫn phải đọc dữ liệu đúng cách, xử lý trạng thái socket và kiểm tra kết quả từng lời gọi.

## 4. Vì sao OOB không bảo đảm dữ liệu được ưu tiên?

Tên gọi out-of-band chỉ mô tả cách ứng dụng có thể truy cập dữ liệu qua socket API. Ở tầng truyền tải, urgent data vẫn thuộc luồng TCP:

- Nó vẫn được đánh số bằng sequence number.
- Nó vẫn cần được xác nhận và truyền lại theo cơ chế TCP khi cần.
- Nó vẫn chịu ảnh hưởng của congestion control, flow control và tình trạng đường truyền.
- Các byte trước vị trí urgent không bị loại bỏ hoặc tự động vượt qua.
- Segment mang URG không tự có mức ưu tiên cao hơn trong router, firewall hay NIC.

Vì vậy, nếu một lượng lớn dữ liệu thông thường đã được gửi trước urgent data, receiver vẫn phải xử lý thứ tự luồng. OOB không phải cơ chế ngắt hàng đợi truyền của TCP và không phải cách gửi một thông điệp điều khiển có độ trễ được bảo đảm.

### So sánh ba khái niệm dễ nhầm

| Khái niệm | Tác dụng | Có bảo đảm vượt qua dữ liệu đã gửi trước? |
|---|---|---|
| TCP urgent/OOB | Đánh dấu vị trí urgent trong luồng và cung cấp API socket đặc biệt | Không |
| QoS/DSCP ở IP | Gắn lớp dịch vụ để mạng có thể áp dụng chính sách hàng đợi | Không có bảo đảm tuyệt đối; phụ thuộc chính sách mạng |
| Kênh điều khiển riêng | Tách thông điệp điều khiển khỏi luồng dữ liệu chính ở mức thiết kế ứng dụng | Có thể giảm cạnh tranh với luồng chính, nhưng vẫn chịu giới hạn mạng và hệ thống |

Nếu ứng dụng cần thông điệp điều khiển được xử lý trước dữ liệu lớn đang truyền, phải thiết kế điều đó ở tầng ứng dụng hoặc dùng một kiến trúc có luồng/kênh độc lập. Chỉ đặt cờ URG không giải quyết được bài toán lập lịch và ưu tiên end-to-end.

## 5. Các giới hạn và khác biệt giữa nền tảng

Urgent mechanism có lịch sử triển khai lâu dài và một số khác biệt quan trọng:

**Khác biệt về urgent pointer.** Các triển khai cũ từng không thống nhất về việc pointer biểu thị byte urgent cuối cùng hay ranh giới ngay sau byte urgent. Các chuẩn TCP hiện đại mô tả ranh giới theo sequence number của octet ngay sau vùng urgent, nhưng ứng dụng cần dựa vào socket API của hệ điều hành thay vì tự diễn giải header theo giả định lịch sử.

**Khác biệt về số byte urgent.** Nhiều socket API kiểu BSD hỗ trợ một byte OOB nổi bật. Hành vi khi gửi nhiều urgent byte hoặc khi một urgent mark mới xuất hiện trước khi mark cũ được xử lý có thể khác nhau. Đừng dùng OOB như hàng đợi thông điệp có độ dài tùy ý.

**Khác biệt về thông báo sự kiện.** select, poll, sockatmark, SO_OOBINLINE và cờ MSG_OOB có sẵn hoặc hoạt động chi tiết khác nhau giữa hệ điều hành và thư viện. Cần thử nghiệm trên tất cả nền tảng mà ứng dụng hỗ trợ.

**Thiết bị trung gian có thể làm thay đổi hành vi.** Một số firewall, NAT hoặc middlebox có thể xử lý không nhất quán cờ URG và urgent pointer. Một đường truyền hoạt động trong mạng thử nghiệm có thể hoạt động khác khi đi qua thiết bị mạng của nhà cung cấp hoặc doanh nghiệp.

**Không phù hợp với mọi giao thức ứng dụng.** OOB không cung cấp framing, xác thực, mã hóa riêng, xác nhận xử lý ở tầng ứng dụng hoặc hàng đợi ưu tiên. Ứng dụng vẫn phải định nghĩa cách nhận diện, kiểm tra và phản hồi thông điệp điều khiển.

Do các khác biệt đó, nhiều giao thức và ứng dụng mới tránh phụ thuộc vào TCP urgent data. Nếu phải hỗ trợ một giao thức cũ có dùng OOB, cần kiểm thử cả hai chế độ inline/out-of-line, các trường hợp nhiều urgent mark, kết nối bị reset và đường truyền qua middlebox.

## 6. Ví dụ: tín hiệu interrupt trong phiên terminal

Giả sử người dùng chạy một lệnh mất nhiều thời gian trên một phiên terminal từ xa. Người dùng muốn gửi tín hiệu interrupt trong lúc đầu cuối vẫn có dữ liệu thông thường đang truyền.

Một giao thức terminal lịch sử có thể dùng urgent mechanism để báo một dấu điều khiển như Data Mark, kết hợp với quy tắc giao thức để diễn giải sự kiện đồng bộ hoặc interrupt. TCP chỉ cung cấp dấu urgent và vị trí trong stream; ý nghĩa “dừng lệnh hiện tại” do giao thức terminal và ứng dụng ở hai đầu quyết định.

Luồng xử lý khái niệm:

~~~text
Ứng dụng phía client
    |
    | dữ liệu terminal bình thường
    | tín hiệu điều khiển được đánh dấu urgent
    v
TCP socket / mạng
    |
    | receiver nhận urgent condition
    v
Ứng dụng phía server
    |
    | diễn giải theo giao thức terminal
    v
Xử lý interrupt hoặc đồng bộ phiên
~~~

Không thể kết luận rằng lệnh ở server sẽ dừng ngay khi URG xuất hiện. Byte khẩn vẫn phải đến được receiver, ứng dụng phải được đánh thức, đọc dữ liệu và thực hiện hành động tương ứng. Nếu server đang bận hoặc không xử lý urgent condition, hiệu quả thực tế có thể bị trễ.

Trong một ứng dụng hiện đại, cùng yêu cầu này thường được biểu diễn bằng một thông điệp điều khiển tường minh trong giao thức, một kênh điều khiển riêng hoặc cơ chế cancellation đã được định nghĩa. Cách đó giúp quy định rõ định dạng, xác nhận, quyền hạn và hành vi khi thông điệp đến trễ.

## 7. Quan sát urgent data bằng công cụ phân tích gói tin

### Wireshark

Có thể lọc các segment TCP có cờ URG:

~~~text
tcp.flags.urg == 1
~~~

Khi chọn một segment, kiểm tra:

- địa chỉ IP và port nguồn/đích;
- TCP sequence number và acknowledgment number;
- URG flag có được bật không;
- giá trị urgent pointer;
- payload và các segment liền trước/liền sau;
- retransmission, duplicate ACK hoặc dấu hiệu mất gói quanh vùng dữ liệu đó.

Một gói có URG flag chỉ cho thấy segment đánh dấu urgent condition. Nó không chứng minh receiver đã đọc byte OOB hoặc ứng dụng đã thực hiện hành động tương ứng. Muốn xác nhận hành vi ứng dụng, cần đối chiếu log hoặc trace ở hai đầu.

### tcpdump

Trên Linux, có thể bắt gói TCP và hiển thị thông tin chi tiết:

~~~bash
sudo tcpdump -nn -vv 'tcp port 23'
~~~

Thay port 23 bằng port của phiên thử nghiệm. Trong output, tìm thông tin cờ TCP có URG và urgent pointer nếu phiên bản tcpdump cùng bộ giải mã hiển thị trường đó. Có thể lưu capture để mở bằng Wireshark:

~~~bash
sudo tcpdump -nn -s 0 -w urgent-test.pcap 'tcp port 23'
~~~

Chỉ bắt gói trên hệ thống và phiên mà bạn có quyền quan sát. Khi phân tích, nên so sánh capture ở phía gửi và phía nhận để biết cờ hoặc pointer có bị thay đổi trên đường đi không.

### Kiểm tra ở tầng socket

Khi ứng dụng có dùng OOB, ghi log các sự kiện sau:

- thời điểm socket báo urgent condition;
- kết quả của recv(MSG_OOB) hoặc thao tác đọc inline;
- vị trí đọc hiện tại so với urgent mark;
- số byte thông thường đã đọc trước và sau mark;
- lỗi socket, trạng thái kết nối và hành động ứng dụng thực hiện.

Nếu packet capture thấy URG nhưng ứng dụng không nhận sự kiện, hãy kiểm tra chế độ SO_OOBINLINE, cách dùng select/poll, việc đọc dữ liệu trước urgent mark và khác biệt API trên nền tảng. Nếu sender và receiver nhìn thấy pointer khác nhau, xem xét middlebox và cách giải mã capture.

## 8. Lựa chọn thiết kế cho ứng dụng mới

Trước khi dùng TCP OOB, hãy hỏi liệu ứng dụng có thực sự cần một urgent mark trong byte stream hay chỉ cần thông điệp điều khiển có mức ưu tiên cao hơn.

| Nhu cầu | Hướng thiết kế nên cân nhắc |
|---|---|
| Gửi lệnh hủy một thao tác đang chạy | Dùng cancellation token hoặc thông điệp CANCEL có request ID. |
| Truyền dữ liệu và thông điệp điều khiển độc lập | Dùng hai luồng logic hoặc một kênh điều khiển riêng. |
| Ưu tiên một số thông điệp trong cùng kết nối | Định nghĩa framing, loại thông điệp và hàng đợi ưu tiên ở tầng ứng dụng; lưu ý TCP vẫn giữ thứ tự byte trên wire. |
| Gửi thông điệp nhỏ, chấp nhận mất và cần độ trễ thấp | Cân nhắc UDP với sequence number, timeout và chính sách mất gói được định nghĩa rõ. |
| Hỗ trợ giao thức terminal cũ vốn dùng urgent data | Triển khai theo chuẩn giao thức, kiểm thử trên hệ điều hành và middlebox mục tiêu. |

Nếu dùng một TCP connection duy nhất, thông điệp điều khiển được ghi sau một lượng lớn dữ liệu đã xếp hàng vẫn có thể phải chờ các byte trước đó. Một kết nối điều khiển riêng có thể giảm hiện tượng này ở tầng ứng dụng, nhưng không bảo đảm tuyệt đối vì hai kết nối vẫn chia sẻ đường mạng, router, băng thông và tài nguyên server.

Một giao thức điều khiển tốt nên có message type rõ ràng, request ID, xác nhận kết quả nếu cần, quy tắc xử lý lặp và giới hạn thời gian. Nếu lệnh hủy đến sau khi công việc đã hoàn thành, server cần có hành vi xác định thay vì diễn giải tùy ý.

## 9. Quy trình chẩn đoán khi OOB không hoạt động như mong đợi

1. **Xác nhận ứng dụng thực sự dùng OOB:** kiểm tra lời gọi send/recv có cờ MSG_OOB và socket có bật SO_OOBINLINE hay không.
2. **Kiểm tra urgent condition:** xác minh select/poll báo sự kiện phù hợp và ứng dụng xử lý sự kiện đó.
3. **Kiểm tra vị trí mark:** dùng sockatmark nếu nền tảng hỗ trợ; xác định dữ liệu thông thường nào còn đứng trước urgent mark.
4. **Capture ở hai đầu:** lọc tcp.flags.urg == 1, so sánh sequence number, urgent pointer và payload.
5. **Kiểm tra đường truyền:** nếu cờ hoặc pointer khác nhau, thử trong mạng kiểm soát được và xem xét firewall, NAT hoặc middlebox.
6. **Kiểm tra ngữ nghĩa ứng dụng:** xác nhận ứng dụng đầu nhận đã diễn giải urgent byte theo đúng giao thức và có thực hiện hành động mong đợi.
7. **Đánh giá lại thiết kế:** nếu cần nhiều thông điệp khẩn, ưu tiên bảo đảm độ trễ hoặc khả năng tương thích rộng, chuyển sang thông điệp điều khiển hoặc kênh riêng có đặc tả rõ.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| OOB đi trên một kết nối TCP thứ hai. | OOB là cách socket API truy cập dữ liệu urgent; byte vẫn thuộc cùng TCP stream. |
| URG làm byte khẩn vượt qua mọi byte thông thường. | Các byte trước urgent mark vẫn đứng trước trong sequence space và phải được xử lý theo thứ tự TCP. |
| URG tương đương QoS hoặc DSCP. | URG đánh dấu vị trí urgent trong TCP; QoS là chính sách phân loại và xử lý lưu lượng của mạng. |
| TCP urgent data luôn là một thông điệp dài tùy ý. | Nhiều API/triển khai chỉ hỗ trợ một byte OOB nổi bật; hành vi nhiều urgent byte khác nhau. |
| Receiver thấy URG nghĩa là ứng dụng đã xử lý lệnh khẩn. | Cờ chỉ báo urgent condition; ứng dụng còn phải nhận, diễn giải và thực hiện hành động. |
| UDP có cơ chế OOB giống TCP. | UDP không có URG flag hay urgent pointer; ứng dụng phải tự định nghĩa loại thông điệp và mức ưu tiên. |

## 11. Ghi nhớ

- TCP urgent data dùng URG flag và urgent pointer để đánh dấu ranh giới của dữ liệu cần chú ý trong byte stream.
- Dữ liệu urgent vẫn nằm trong không gian sequence number của TCP và chịu retransmission, ACK, flow control và congestion control.
- MSG_OOB cho phép truy cập dữ liệu urgent theo cách out-of-line trên các socket API hỗ trợ; SO_OOBINLINE đưa dữ liệu vào luồng đọc thông thường.
- select/poll có thể báo urgent condition; sockatmark giúp xác định vị trí đọc so với urgent mark trên nền tảng hỗ trợ.
- OOB không phải kênh ưu tiên độc lập, không bỏ qua byte trước đó và không bảo đảm độ trễ thấp.
- Cách diễn giải pointer, số byte OOB và thông báo sự kiện có khác biệt lịch sử giữa các hệ điều hành. Cần tuân theo chuẩn và tài liệu nền tảng.
- Với ứng dụng mới, thông điệp điều khiển tường minh hoặc kênh riêng thường dễ kiểm thử và tương thích hơn.

### Tự kiểm tra

1. URG flag và urgent pointer phối hợp với sequence number như thế nào để đánh dấu vùng urgent?
2. Vì sao receiver có thể nhận dữ liệu bằng recv(MSG_OOB) mà điều đó không có nghĩa byte urgent đã vượt qua các byte trước nó trên mạng?
3. SO_OOBINLINE thay đổi cách ứng dụng đọc dữ liệu urgent ra sao?
4. Một packet capture cho thấy URG flag được bật. Cần kiểm tra thêm điều gì để xác nhận ứng dụng thực sự xử lý sự kiện?
5. Vì sao không nên dùng TCP OOB làm hàng đợi nhiều thông điệp ưu tiên cho một giao thức mới?
6. Nếu ứng dụng cần gửi lệnh CANCEL trong khi luồng dữ liệu lớn đang truyền, hãy so sánh thông điệp điều khiển cùng kết nối với một kênh điều khiển riêng.
