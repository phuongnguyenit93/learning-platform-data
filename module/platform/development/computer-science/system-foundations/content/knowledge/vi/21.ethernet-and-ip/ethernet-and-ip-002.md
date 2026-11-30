# Switch, học địa chỉ, bảng chuyển tiếp và vòng lặp lớp liên kết

Trong mạng Ethernet có dây, các thiết bị thường kết nối với nhau qua **switch** (bộ chuyển mạch). Switch nhận frame ở một cổng, đọc địa chỉ MAC và quyết định cổng nào cần gửi frame ra. Để làm được điều đó, switch tự học vị trí của các thiết bị từ địa chỉ MAC nguồn và lưu kết quả vào **bảng địa chỉ MAC** (*MAC address table*, còn gọi là bảng chuyển tiếp).

Cơ chế học địa chỉ và chuyển tiếp giúp Ethernet hoạt động hiệu quả mà không cần gửi mọi frame đến mọi cổng. Tuy nhiên, khi các switch được nối thành nhiều đường dự phòng, mạng lớp liên kết có thể hình thành vòng lặp. Vì Ethernet truyền frame mà không có trường giới hạn số chặng như TTL của IP, vòng lặp lớp liên kết có thể làm frame lặp lại, gây bão broadcast và khiến bảng MAC dao động. Các giao thức như **Spanning Tree Protocol (STP)** và **Rapid Spanning Tree Protocol (RSTP)** được dùng để ngăn các đường nối tạo thành vòng lặp chuyển tiếp.

## 1. Switch hoạt động ở lớp liên kết

Switch Ethernet truyền thống hoạt động chủ yếu ở **lớp liên kết dữ liệu (Layer 2)** của mô hình OSI. Nó xử lý frame Ethernet và dùng địa chỉ MAC để chuyển frame trong cùng miền lớp liên kết hoặc VLAN.

Một frame Ethernet thông thường chứa:

- Địa chỉ MAC đích (*destination MAC*).
- Địa chỉ MAC nguồn (*source MAC*).
- Trường loại hoặc độ dài (*EtherType/Length*).
- Dữ liệu tải (*payload*).
- Trường kiểm tra lỗi FCS ở cuối frame.

Switch thường không cần đọc địa chỉ IP bên trong payload để chuyển tiếp frame lớp 2. Nó tra cứu địa chỉ MAC đích trong bảng chuyển tiếp thuộc VLAN tương ứng, sau đó chọn cổng ra. Switch có thể hỗ trợ các chức năng lớp cao hơn, nhưng cơ chế học MAC cơ bản vẫn dựa trên frame Ethernet.

### Hub, switch và router

| Thiết bị | Cách xử lý chính | Phạm vi chuyển tiếp |
|---|---|---|
| Hub | Lặp tín hiệu nhận được ra các cổng khác, không học MAC | Một miền chia sẻ vật lý |
| Switch Layer 2 | Học MAC nguồn, tra MAC đích và chuyển frame theo cổng | Miền lớp liên kết/VLAN |
| Router hoặc switch Layer 3 | Tra địa chỉ IP và bảng định tuyến để chuyển gói giữa các mạng IP | Giữa các mạng hoặc VLAN |

Switch không tự động chuyển tiếp frame Ethernet sang một mạng IP khác. Khi thiết bị đích nằm ngoài subnet hoặc VLAN, host thường gửi frame đến MAC của default gateway; router hoặc thiết bị Layer 3 sẽ xử lý gói IP rồi tạo frame mới trên liên kết tiếp theo.

## 2. Bảng địa chỉ MAC là gì?

**Bảng địa chỉ MAC** là cấu trúc dữ liệu mà switch dùng để ánh xạ địa chỉ MAC với cổng mà switch đã quan sát thấy địa chỉ đó. Trong nhiều thiết bị, bảng này còn gắn thông tin VLAN để phân biệt cùng một địa chỉ được học trong các miền lớp 2 khác nhau.

Một mục trong bảng có thể có dạng:

| VLAN | Địa chỉ MAC | Cổng | Loại mục |
|---:|---|---|---|
| 10 | 00:11:22:33:44:55 | Gi0/1 | Dynamic |
| 10 | 00:11:22:33:44:66 | Gi0/2 | Dynamic |
| 20 | 00:11:22:33:44:55 | Gi0/8 | Dynamic |

Ví dụ cho thấy cùng một địa chỉ MAC có thể xuất hiện trong các VLAN khác nhau. Switch dùng cặp thông tin VLAN và MAC để xác định mục phù hợp.

Các mục phổ biến:

- **Dynamic entry:** được switch tự học từ frame nhận vào và thường bị xóa sau một khoảng thời gian không được làm mới (*aging time*).
- **Static entry:** do quản trị viên cấu hình, không được học tự động theo cách thông thường và có thể tồn tại cho đến khi bị xóa hoặc cấu hình thay đổi.
- **Local hoặc system entry:** một số thiết bị giữ mục nội bộ phục vụ chức năng quản lý hay giao thức của chính switch.

Tên gọi, dung lượng, thời gian aging và cách hiển thị bảng phụ thuộc nhà sản xuất và hệ điều hành mạng. Bảng MAC thường được triển khai bằng bộ nhớ tra cứu phần cứng như CAM hoặc cấu trúc tương đương, nhưng không phải mọi nền tảng đều dùng cùng một thiết kế.

## 3. Switch học địa chỉ MAC như thế nào?

Switch học địa chỉ từ **MAC nguồn** của frame đi vào. Khi nhận một frame, switch xác định VLAN của frame, đọc MAC nguồn rồi ghi nhận rằng địa chỉ đó có thể được tiếp cận qua cổng nhận frame.

Quy trình học khái quát:

1. Frame đi vào một cổng của switch.
2. Switch xác định VLAN mà frame thuộc về dựa trên cấu hình cổng hoặc thẻ VLAN.
3. Switch đọc địa chỉ MAC nguồn.
4. Switch thêm hoặc cập nhật mục ánh xạ VLAN + MAC nguồn → cổng nhận.
5. Switch đọc MAC đích để quyết định chuyển tiếp frame.

Ví dụ, PC-A có MAC AA:AA:AA:AA:AA:AA nối vào cổng Gi0/1 và gửi frame. Switch học rằng trong VLAN tương ứng, MAC AA:AA:AA:AA:AA:AA nằm sau cổng Gi0/1. Khi PC-A gửi frame lần sau, switch có thể dùng mục này để gửi frame trả về đúng cổng.

Nếu switch đã có mục cho MAC nguồn nhưng frame mới xuất hiện ở cổng khác trong cùng VLAN, switch có thể cập nhật mục sang cổng mới. Điều này hữu ích khi thiết bị di chuyển, nhưng nếu MAC liên tục xuất hiện luân phiên trên nhiều cổng, đó có thể là dấu hiệu vòng lặp lớp 2, cấu hình sai hoặc một tình huống di chuyển thiết bị bất thường. Hiện tượng này thường được gọi là **MAC flapping**.

Switch không cần chờ một gói tin từ mọi thiết bị để xây dựng bảng. Nó học dần từ lưu lượng thực tế. Một thiết bị im lặng có thể chưa có mục trong bảng; mục dynamic cũng có thể hết hạn nếu không được làm mới trong thời gian aging.

## 4. Switch chuyển tiếp frame như thế nào?

Sau khi học MAC nguồn, switch tra cứu MAC đích trong bảng MAC của VLAN tương ứng. Có bốn tình huống quan trọng.

### 4.1. Unicast đã biết (known unicast)

Nếu MAC đích đã có trong bảng và cổng đích khác cổng nhận, switch chuyển frame ra cổng đã học. Frame không cần được phát ra mọi cổng trong VLAN.

Ví dụ:

    PC-A -- Gi0/1 [Switch] Gi0/2 -- PC-B

Nếu bảng MAC cho biết MAC của PC-B nằm ở Gi0/2, frame từ PC-A đến PC-B sẽ được chuyển ra Gi0/2.

### 4.2. Unicast chưa biết (unknown unicast)

Nếu MAC đích chưa có trong bảng, switch thường **flood** frame ra các cổng khác thuộc cùng VLAN, ngoại trừ cổng nhận frame. Khi thiết bị đích phản hồi, switch học MAC nguồn của thiết bị đó và có thể chuyển tiếp các frame tiếp theo theo kiểu known unicast.

Flood unknown unicast là hành vi bình thường để mạng vẫn chuyển được frame khi switch chưa biết vị trí đích. Một số thiết bị có tính năng cấu hình hạn chế hoặc xử lý khác theo chính sách, nhưng không nên mặc định mọi switch đều flood trong mọi cấu hình.

### 4.3. Broadcast

Frame broadcast Ethernet có MAC đích FF:FF:FF:FF:FF:FF. Switch flood frame broadcast đến các cổng khác trong cùng VLAN theo quy tắc chuyển tiếp, trừ cổng nhận. Broadcast không được chuyển tự do sang VLAN khác qua switch Layer 2 thông thường.

Ví dụ, ARP Request IPv4 thường được gửi dưới dạng Ethernet broadcast để tìm MAC tương ứng với một địa chỉ IPv4 trong cùng mạng lớp 2.

### 4.4. Multicast

Địa chỉ MAC multicast biểu thị frame gửi đến một nhóm thiết bị. Nếu không có cơ chế tối ưu multicast, switch có thể flood frame multicast trong VLAN. Các tính năng như IGMP snooping có thể giúp switch chỉ gửi lưu lượng multicast IPv4 đến những cổng có thành viên nhóm phù hợp. Cách xử lý còn tùy giao thức multicast và cấu hình thiết bị.

### 4.5. Lọc frame trên cổng nhận

Nếu bảng MAC chỉ ra MAC đích nằm cùng cổng mà frame vừa đi vào, switch thường không gửi frame trở lại chính cổng đó. Frame được lọc vì thiết bị đích nằm cùng phân đoạn phía sau cổng nhận, hoặc mục MAC cho biết không cần chuyển ra cổng khác.

## 5. Ví dụ từng bước: hai máy tính qua một switch

Giả sử PC-A nối cổng 1, PC-B nối cổng 2 và cả hai thuộc VLAN 10. Ban đầu bảng MAC của switch chưa có địa chỉ của hai máy.

**Lần trao đổi đầu tiên:**

1. PC-A gửi frame broadcast ARP Request để hỏi ai đang có địa chỉ IP của PC-B.
2. Switch nhận frame ở cổng 1 và học MAC nguồn của PC-A → cổng 1, VLAN 10.
3. Vì frame có MAC đích broadcast, switch flood frame ra các cổng khác trong VLAN 10, bao gồm cổng 2.
4. PC-B nhận ARP Request và gửi ARP Reply unicast về PC-A.
5. Switch nhận Reply ở cổng 2, học MAC nguồn của PC-B → cổng 2, VLAN 10.
6. MAC đích của Reply là PC-A, đã có trong bảng nên switch chuyển frame ra cổng 1.

Sau trao đổi, bảng có thể chứa:

| VLAN | MAC | Cổng |
|---:|---|---|
| 10 | MAC-PC-A | 1 |
| 10 | MAC-PC-B | 2 |

Các frame unicast tiếp theo giữa hai máy có thể được chuyển trực tiếp qua cổng tương ứng mà không cần flood toàn VLAN.

## 6. VLAN và phạm vi của bảng MAC

**VLAN** (*Virtual LAN*) chia một hạ tầng switch vật lý thành nhiều miền lớp 2 logic. Mỗi VLAN có miền broadcast riêng. Cổng access thường được gán vào một VLAN; liên kết trunk có thể mang lưu lượng của nhiều VLAN thông qua thẻ VLAN IEEE 802.1Q.

Switch thường duy trì thông tin MAC theo VLAN. Vì vậy, MAC được học trong VLAN 10 không tự động có nghĩa thiết bị đó có thể được tìm thấy trong VLAN 20. Cùng một MAC có thể được học ở các cổng khác nhau trong các VLAN khác nhau.

    VLAN 10: PC-A ──┐                 ┌── PC-C
                    ├── Switch/Trunk ─┤
    VLAN 20: PC-B ──┘                 └── PC-D

Các VLAN có thể đi qua cùng một switch hoặc liên kết trunk nhưng vẫn giữ miền broadcast riêng. Muốn thiết bị VLAN 10 giao tiếp với thiết bị VLAN 20, cần định tuyến liên VLAN (*inter-VLAN routing*) bằng router hoặc switch Layer 3 và có chính sách phù hợp.

## 7. Aging: vì sao bảng MAC phải hết hạn?

Thiết bị có thể tắt, chuyển cổng hoặc thay đổi cấu trúc mạng. Nếu switch giữ mọi mục MAC động mãi mãi, bảng có thể chứa thông tin cũ và chuyển frame sai cổng.

Vì vậy, mục dynamic thường có bộ đếm thời gian aging. Khi switch nhận frame mới có MAC nguồn tương ứng, bộ đếm có thể được làm mới. Nếu không có frame làm mới trong khoảng thời gian quy định, mục có thể bị xóa. Frame tiếp theo đến địa chỉ đó sẽ được xử lý như unknown unicast cho đến khi switch học lại.

Thời gian aging là tham số cấu hình, không phải một giá trị bắt buộc giống nhau trên mọi thiết bị. Một số giao thức hoặc loại mục MAC có quy tắc tồn tại riêng.

## 8. Vòng lặp lớp liên kết hình thành như thế nào?

Switch thường flood broadcast và unknown unicast trong VLAN. Nếu các switch được nối thành một vòng mà không có cơ chế ngăn vòng lặp, một frame bị flood có thể quay lại switch đã gửi và tiếp tục được phát ra các cổng khác. Ethernet frame thông thường không có TTL để tự giảm sau mỗi switch, nên frame có thể lặp lại cho đến khi bị loại bỏ bởi một điều kiện khác hoặc mạng bị quá tải.

Ví dụ, ba switch được nối thành hình tam giác:

    Switch A -------- Switch B
       \                /
        \              /
         ------ Switch C

Hình tam giác cung cấp đường dự phòng nếu một liên kết hỏng. Nhưng nếu cả ba liên kết đều chuyển tiếp broadcast theo cách không kiểm soát, frame có thể đi vòng qua các switch và được nhân bản nhiều lần.

### Hậu quả của vòng lặp

- **Broadcast storm:** broadcast bị lặp và nhân bản, chiếm băng thông của các liên kết và tài nguyên xử lý của switch.
- **Unknown-unicast flooding tăng mạnh:** frame chưa biết đích cũng có thể bị lặp trên các đường nối.
- **MAC flapping:** switch liên tục học cùng một MAC nguồn từ những cổng khác nhau do frame lặp đi qua nhiều đường.
- **Frame trùng lặp:** máy đích có thể nhận nhiều bản sao của cùng một frame.
- **Mất ổn định mạng:** độ trễ tăng, gói tin bị mất và các dịch vụ có thể không truy cập được.

Một vòng lặp lớp 2 có thể khiến cả VLAN gần như ngừng hoạt động dù các liên kết vật lý vẫn sáng và switch vẫn bật.

## 9. Spanning Tree Protocol (STP)

**Spanning Tree Protocol (STP)** được thiết kế để tạo một cấu trúc chuyển tiếp không có vòng lặp trong một mạng Ethernet có các liên kết dự phòng. STP cho phép tồn tại nhiều đường vật lý, nhưng chọn một tập liên kết chuyển tiếp tạo thành cây bao phủ (*spanning tree*). Các đường dư thừa được đặt vào trạng thái không chuyển tiếp dữ liệu thông thường. Khi topology thay đổi, giao thức có thể tính toán lại để mở đường dự phòng.

STP cổ điển được chuẩn hóa trong IEEE 802.1D. Các triển khai hiện đại thường sử dụng RSTP hoặc biến thể theo VLAN, nhưng các nguyên tắc cơ bản về bridge root, chi phí đường đi và chặn đường dư thừa vẫn quan trọng.

### 9.1. Bridge ID và root bridge

Các switch trao đổi thông điệp điều khiển gọi là **BPDU** (*Bridge Protocol Data Unit*) để xây dựng cây. Mỗi bridge có Bridge ID, thường được hình thành từ bridge priority và địa chỉ MAC theo quy tắc của giao thức.

Switch có Bridge ID tốt nhất theo thứ tự so sánh sẽ được chọn làm **root bridge**. Trong STP, root bridge là điểm tham chiếu để các switch khác tính đường đi có chi phí thấp nhất đến root.

Nếu quản trị viên không cấu hình priority, switch có giá trị mặc định hoặc MAC phù hợp nhất có thể trở thành root một cách ngoài ý muốn. Vì vậy, trong mạng doanh nghiệp, người quản trị thường chủ động chọn switch trung tâm hoặc switch có vị trí phù hợp làm root primary và dự phòng root secondary.

### 9.2. Root port và designated port

Sau khi xác định root bridge:

- Mỗi non-root bridge chọn một **root port** là cổng có đường đi tốt nhất về root bridge.
- Trên mỗi phân đoạn mạng, một cổng được chọn làm **designated port**, chịu trách nhiệm chuyển tiếp frame từ phân đoạn đó vào spanning tree.
- Các cổng còn lại có thể bị đặt vào trạng thái không chuyển tiếp để loại bỏ vòng lặp.

Việc chọn đường dựa trên các tiêu chí của STP như tổng path cost, Bridge ID và Port ID. Path cost thường phản ánh tốc độ liên kết, nhưng bảng giá trị và cách tính cụ thể phụ thuộc phiên bản tiêu chuẩn và cấu hình.

### 9.3. Trạng thái cổng

Trong STP cổ điển, cổng có các trạng thái như Blocking, Listening, Learning, Forwarding và Disabled. Cổng ở trạng thái Learning có thể học địa chỉ MAC nhưng chưa chuyển tiếp frame dữ liệu thông thường. Cổng Forwarding vừa học MAC vừa chuyển frame.

Trong RSTP, các trạng thái được đơn giản hóa thành Discarding, Learning và Forwarding. RSTP còn phân loại vai trò cổng như Root, Designated, Alternate và Backup để hội tụ nhanh hơn trong nhiều tình huống.

### 9.4. Khi liên kết chính bị lỗi

Giả sử trong sơ đồ tam giác, STP đặt liên kết A–C ở trạng thái không chuyển tiếp, còn đường A–B–C đang hoạt động. Nếu liên kết A–B bị lỗi, giao thức nhận biết thay đổi topology và có thể đưa đường A–C vào trạng thái chuyển tiếp sau khi tính toán hoặc trao đổi thông tin cần thiết.

Như vậy, STP giữ được đường dự phòng vật lý nhưng chỉ cho phép một cấu trúc logic không có vòng lặp chuyển tiếp tại một thời điểm. Thời gian hội tụ phụ thuộc STP/RSTP, topology, cấu hình và cách thiết bị triển khai giao thức.

## 10. RSTP và các biện pháp bảo vệ bổ sung

**Rapid Spanning Tree Protocol (RSTP)** được chuẩn hóa trong IEEE 802.1w và sau đó được tích hợp vào các phiên bản tiêu chuẩn bridging. RSTP cải thiện tốc độ hội tụ so với STP cổ điển nhờ cơ chế trao đổi BPDU và phân loại vai trò cổng rõ ràng hơn.

Một số biện pháp bảo vệ thường gặp trong mạng switch:

- **PortFast hoặc edge port:** cho phép cổng kết nối thiết bị đầu cuối chuyển sang trạng thái forwarding nhanh hơn, vì cổng đó được giả định không tạo đường nối switch-to-switch. Không nên bật tùy tiện trên liên kết giữa các switch.
- **BPDU Guard:** đưa cổng edge vào trạng thái bảo vệ nếu nhận BPDU ngoài dự kiến, giúp ngăn thiết bị switch không được phép nối vào cổng người dùng và làm thay đổi topology.
- **Root Guard:** ngăn một cổng trở thành đường dẫn đến root bridge tốt hơn ngoài dự kiến.
- **Loop Guard:** giúp phát hiện một số tình huống BPDU không còn được nhận trên cổng mà giao thức kỳ vọng nhận BPDU, giảm nguy cơ cổng chuyển tiếp sai.
- **Storm control:** giới hạn hoặc cảnh báo lưu lượng broadcast, multicast hoặc unknown unicast vượt ngưỡng; đây là biện pháp giảm tác động, không thay thế STP.

Tên tính năng và hành vi chi tiết có thể khác theo nhà sản xuất. Cấu hình bảo vệ phải phù hợp với vai trò cổng và thiết kế topology.

## 11. Quan sát bảng MAC và STP trên switch

Trên thiết bị Cisco IOS hoặc một số thiết bị có CLI tương tự, các lệnh sau thường được dùng để quan sát. Cú pháp có thể khác theo model và phiên bản phần mềm.

    # Xem toàn bộ bảng MAC
    show mac address-table

    # Lọc mục MAC động
    show mac address-table dynamic

    # Xem thông tin spanning tree
    show spanning-tree

    # Xem spanning tree của một VLAN
    show spanning-tree vlan 10

    # Xem trạng thái và cấu hình cổng
    show interfaces status

Khi chẩn đoán, có thể thực hiện theo trình tự:

1. Kiểm tra thiết bị đầu cuối có kết nối vật lý và thuộc đúng VLAN hay không.
2. Tạo lưu lượng từ thiết bị để switch có cơ hội học MAC nguồn.
3. Kiểm tra bảng MAC xem địa chỉ được học ở VLAN và cổng mong đợi chưa.
4. Kiểm tra trạng thái spanning tree của các cổng liên quan.
5. Tìm dấu hiệu MAC flapping, broadcast tăng bất thường hoặc topology thay đổi liên tục.
6. Kiểm tra các tính năng bảo vệ cổng và cấu hình trunk/access nếu có lỗi.

Không nên kết luận có vòng lặp chỉ từ một mục MAC thay đổi cổng. Cần đối chiếu topology, BPDU, log và lưu lượng để xác định nguyên nhân.

## 12. Tự kiểm tra

1. Switch học địa chỉ MAC từ trường nguồn hay trường đích của frame? Vì sao?
2. Switch xử lý known unicast, unknown unicast và broadcast khác nhau như thế nào?
3. Vì sao bảng MAC thường gắn địa chỉ với VLAN và cổng?
4. Điều gì xảy ra khi mục MAC động hết thời gian aging?
5. Vì sao một vòng lặp lớp 2 có thể gây broadcast storm và MAC flapping?
6. Root bridge, root port và designated port có vai trò gì trong STP?
7. STP giữ đường dự phòng nhưng ngăn vòng lặp bằng cách nào?
8. Vì sao PortFast phù hợp với cổng thiết bị đầu cuối nhưng cần thận trọng trên liên kết switch-to-switch?

Khi trả lời được các câu hỏi này, người học có thể mô tả quá trình switch học MAC và chuyển tiếp frame, xác định phạm vi flood trong VLAN, giải thích hậu quả của vòng lặp lớp 2 và trình bày cách STP/RSTP duy trì topology Ethernet không có vòng lặp chuyển tiếp.
