# Mạng, nút, liên kết và truyền dữ liệu theo gói

Khi một người gửi ảnh qua ứng dụng nhắn tin, nội dung không nhất thiết được đưa từ máy gửi tới máy nhận bằng một “đường dây riêng” duy nhất. Dữ liệu đi qua nhiều **nút mạng**, nhiều **liên kết** và những thiết bị trung gian. Trong Internet hiện đại, dữ liệu thường được chia và đóng gói thành những đơn vị có giới hạn kích thước, được **chuyển tiếp theo từng chặng**. Các gói có thể bị trễ, mất, đi theo những đường khác nhau hoặc đến không đúng thứ tự. Những giao thức và chương trình phía trên phải làm rõ cần xử lý tình huống ấy ra sao.

Hiểu quá trình này là nền tảng của khoa học máy tính, không chỉ của quản trị mạng. Tư duy **đồ thị** giúp mô tả đường đi; **biểu diễn thông tin** giúp hiểu byte, bit và header; **thuật toán** giải thích cách chọn next hop; **hàng đợi** giải thích độ trễ và mất gói; **hệ điều hành** cung cấp socket, bộ đệm và driver; còn **ứng dụng** quyết định thế nào là dữ liệu đã được nhận, kiểm chứng và xử lý thành công.

Trong chương **Mạng và Internet**, ta sẽ xây dựng mô hình từ đơn giản đến thực tế:

- Mạng là gì; nút, cổng và liên kết biểu thị điều gì?
- Vì sao cần chia dữ liệu thành gói? Gói chứa gì và thay đổi thế nào qua từng chặng?
- Switch khác router ra sao; địa chỉ MAC, IP và cổng dịch vụ có những vai trò nào?
- Những yếu tố nào quyết định **băng thông, thông lượng, độ trễ, jitter và mất gói**?
- Vì sao gói đến nơi không tự có nghĩa là ứng dụng đã nhận được toàn bộ thông điệp?
- Làm thế nào quan sát và suy luận đường đi khi một ứng dụng gặp lỗi mạng?

Các sơ đồ lấy **Ethernet, Wi-Fi, IP, TCP/UDP và Internet** làm ví dụ phổ biến. Chúng là những triển khai cụ thể; không phải mọi loại mạng đều có cùng format frame, cùng cơ chế chuyển tiếp hoặc cùng quy tắc đảm bảo dữ liệu.

## 1. Mạng máy tính là gì?

**Mạng máy tính (computer network)** là tập hợp những thiết bị hoặc hệ thống có khả năng trao đổi thông tin thông qua các **liên kết truyền thông** và **quy tắc giao tiếp**. Một mạng có thể nối hai máy trong cùng phòng, nhiều máy trong một tòa nhà hoặc các hệ thống cách nhau nhiều châu lục.

Hai ý quan trọng:

1. **Có đường trao đổi dữ liệu:** tín hiệu phải đi qua một hoặc nhiều phương tiện truyền.
2. **Có giao thức chung:** các bên phải hiểu cách biểu diễn, gửi, nhận và diễn giải dữ liệu phù hợp với giao thức.

Một dây cáp nối hai máy không tự làm chúng hiểu cùng một định dạng dữ liệu. Ngược lại, hai ứng dụng cùng hiểu JSON nhưng không có đường truyền hoặc thiếu giao thức mạng cũng chưa thể giao tiếp.

### Sơ đồ mạng đơn giản

```mermaid
flowchart LR
    A["Laptop A"] --- S["Switch"]
    B["Laptop B"] --- S
    C["Máy in"] --- S
    S --- R["Router"]
    R --- I["Mạng của nhà cung cấp"]
    I --- W["Máy chủ web"]
```

Trong sơ đồ:

- Laptop, máy in và máy chủ là **thiết bị đầu cuối (end systems/hosts)**.
- Switch, router và thiết bị mạng của nhà cung cấp là những **nút trung gian**.
- Mỗi đường nối là một **liên kết (link)** ở mức mô hình; thực tế có thể là cáp, sóng vô tuyến hoặc một mạng trung gian phức tạp.

### Mạng cục bộ và liên mạng

- **LAN (Local Area Network):** mạng cục bộ, thường trong phạm vi nhà ở, văn phòng hoặc một khu vực quản lý.
- **WAN (Wide Area Network):** mạng diện rộng kết nối các vị trí xa nhau.
- **Internet:** một hệ thống **các mạng liên kết với nhau** sử dụng bộ giao thức Internet và cơ chế định tuyến liên mạng.

Không phải mọi mạng LAN đều sử dụng Internet để hai máy trong cùng LAN trao đổi dữ liệu. Nhưng khi gửi tới máy ở một mạng xa, thông điệp thường cần đi qua **một hoặc nhiều router**.

## 2. Nút mạng: ai tạo, nhận và chuyển tiếp dữ liệu?

Một **nút (node)** là thành phần tham gia vào mạng theo mô hình đang xét. Trong một sơ đồ đồ thị, nút là đỉnh; trong hệ thống thực, nút có thể là máy tính, switch, router, điểm truy cập Wi-Fi hoặc thiết bị khác.

| Loại nút | Vai trò chính | Ví dụ |
| --- | --- | --- |
| **Host/endpoint** | Tạo hoặc tiêu thụ dữ liệu ứng dụng | Laptop, điện thoại, web server |
| **Switch lớp liên kết** | Chuyển tiếp frame giữa các cổng trong phạm vi lớp liên kết | Ethernet switch |
| **Router** | Chuyển tiếp IP packet giữa các mạng/đường đi | Router gia đình, router nhà mạng |
| **Access point (AP)** | Kết nối thiết bị không dây với hạ tầng mạng, xử lý chức năng Wi-Fi | Wi-Fi AP |
| **Firewall/gateway** | Áp chính sách truy cập hoặc chuyển đổi/kết nối các miền mạng | Firewall, NAT gateway |
| **Thiết bị trung gian chuyên dụng** | Cân bằng tải, proxy, chuyển đổi giao thức, tối ưu mạng | Reverse proxy, load balancer |

### Một thiết bị có thể đảm nhiệm nhiều vai trò

“Router Wi-Fi” trong gia đình thường kết hợp **router IP, Ethernet switch, Wi-Fi AP, NAT, firewall, DHCP server** và có thể nhiều dịch vụ khác trong cùng một thiết bị.

Do đó, khi nói “router làm gì” cần phân biệt:

- Vai trò **logic của bộ định tuyến**: quyết định chuyển tiếp packet qua giao diện/next hop.
- Những tính năng **khác được tích hợp** trên thiết bị thương mại.

Một máy Linux cũng có thể vừa chạy ứng dụng web vừa được cấu hình định tuyến giữa hai interface. Tên thiết bị **không tự xác định duy nhất một tầng giao thức**.

### Cổng vật lý và cổng dịch vụ không phải cùng một thứ

Từ “port” xuất hiện ở hai ngữ cảnh:

1. **Cổng/giao diện thiết bị (interface/physical port):** vị trí kết nối Ethernet, radio hoặc interface ảo.
2. **Cổng giao thức vận chuyển (TCP/UDP port):** số định danh điểm cuối dịch vụ, ví dụ TCP port `443` cho HTTPS trong cấu hình phổ biến.

Không nên nhầm **“switch có 8 port”** với **“server lắng nghe port 443”**. Cả hai đều dùng từ port, nhưng đối tượng và cơ chế khác nhau.

## 3. Liên kết mạng: con đường truyền tín hiệu

**Liên kết (link)** là đường truyền giữa các nút được xét trong một mô hình. Liên kết có thể dùng:

- **Cáp đồng:** Ethernet qua twisted pair; tín hiệu điện được mã hóa theo chuẩn cụ thể.
- **Sợi quang:** tín hiệu quang, phù hợp nhiều kết nối băng thông cao hoặc khoảng cách xa.
- **Sóng vô tuyến:** Wi-Fi, di động, liên kết vi ba hoặc vệ tinh.
- **Liên kết logic/ảo:** tunnel, VPN, VLAN hoặc interface ảo chạy trên hạ tầng vật lý khác.

### Những thuộc tính cần biết

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **Capacity/link rate** | Khả năng truyền bit danh nghĩa hoặc hiệu dụng trên liên kết |
| **Propagation delay** | Thời gian tín hiệu lan truyền theo môi trường và chiều dài đường đi |
| **Transmission/serialization delay** | Thời gian đưa tất cả bit của đơn vị dữ liệu lên link ở tốc độ truyền đã cho |
| **Error characteristics** | Khả năng bit/frame bị lỗi do nhiễu, chất lượng đường truyền và thiết bị |
| **Duplex** | Hai chiều có thể truyền đồng thời hay phải chia sẻ lượt truyền theo quy tắc |
| **Contention/sharing** | Có bao nhiêu bên cùng cạnh tranh quyền dùng môi trường truyền |

### “Dài hơn” không luôn đồng nghĩa “chậm hơn” theo mọi nghĩa

Một đường cáp quang dài có thể có băng thông cao nhưng **độ trễ lan truyền không thể bằng 0**. Ngược lại, Wi-Fi gần máy có thể có độ trễ biến động do cạnh tranh sóng và truyền lại ở lớp liên kết.

Để đánh giá trải nghiệm ứng dụng, ta phải xem **độ trễ**, **tốc độ dữ liệu thực** và **độ ổn định**, không chỉ một con số “Mbps” trên hộp thiết bị.

## 4. Mạng dưới góc nhìn đồ thị

Một cách trừu tượng hóa mạng là **đồ thị**:

\[
G=(V,E),
\]

trong đó `V` là tập các nút và `E` là tập các liên kết. Một đường đi từ `A` tới `D` là chuỗi các nút nối tiếp nhau theo những cạnh thích hợp.

```mermaid
flowchart LR
    A["A: Laptop"] --- B["B: Switch"]
    B --- C["C: Router 1"]
    C --- D["D: Router 2"]
    D --- E["E: Server"]
    C --- F["F: Router 3"]
    F --- E
```

Trong mô hình, có ít nhất hai đường từ `C` đến `E`:

- `C → D → E`.
- `C → F → E`.

**Không nhất thiết** gói nào cũng đi cùng một đường. Đường sử dụng phụ thuộc bảng định tuyến, trạng thái mạng, chính sách, cân bằng tải và những cơ chế khác.

### Trọng số cạnh là gì?

Ta có thể gán trọng số cho liên kết:

- Số chặng (hop count).
- Độ trễ ước lượng.
- Chi phí vận hành hoặc metric của giao thức định tuyến.
- Giá trị kết hợp theo chính sách.

Thuật toán tìm đường ngắn nhất sẽ tìm đường tốt **theo trọng số đã chọn**, không bảo đảm đó là đường ít mất gói nhất, ít tiền nhất hoặc nhanh nhất ngoài đời nếu trọng số không phản ánh các yếu tố ấy.

### Topology vật lý và topology logic

- **Topology vật lý:** thiết bị và cáp/sóng thật được bố trí, kết nối như thế nào.
- **Topology logic:** dữ liệu hoặc các miền giao tiếp được tổ chức và nhìn thấy như thế nào.

Một mạng có thể có rất nhiều switch và cáp vật lý nhưng được phân tách thành những **VLAN** với các broadcast domain khác nhau. Một tunnel VPN làm hai điểm ở xa xuất hiện như có một liên kết logic, dù các gói tunnel vẫn đi qua nhiều router vật lý.

## 5. Vì sao truyền dữ liệu thành gói?

Giả sử một máy muốn gửi tệp 12 MB. Cách ngây thơ là “chiếm toàn bộ đường truyền cho đến khi gửi xong”. Nhưng trên một mạng có nhiều người dùng, ta cần chia sẻ tài nguyên và xử lý từng phần dữ liệu theo những quy tắc đã xác định.

**Packet switching (chuyển mạch gói)** là mô hình trong đó dữ liệu được đưa vào những đơn vị có cấu trúc và được chuyển tiếp qua mạng. Các nút trung gian sử dụng metadata của các đơn vị ấy để đưa chúng tới nơi phù hợp.

Ưu điểm có thể gồm:

1. **Chia sẻ tài nguyên:** nhiều luồng dữ liệu có thể xen kẽ trên một liên kết.
2. **Định tuyến linh hoạt:** packet có thể được chuyển qua những next hop phù hợp.
3. **Giới hạn đơn vị xử lý:** mỗi node có thể đệm, kiểm tra và chuyển tiếp từng đơn vị.
4. **Khôi phục ở những tầng phù hợp:** khi một phần dữ liệu mất, giao thức tin cậy có thể yêu cầu truyền lại phần cần thiết.

Những lợi ích này **không có nghĩa** packet switching đảm bảo mọi gói sẽ đến nơi. Phân gói tạo khả năng chia sẻ và xử lý linh hoạt, nhưng còn phải giải quyết overhead, mất gói, chờ hàng đợi, thứ tự và kiểm soát nghẽn.

### Ví dụ xen kẽ hai luồng

```text
Luồng A:  A1   A2   A3   A4
Luồng B:  B1   B2   B3

Một liên kết chung:
          A1 B1 A2 B2 B3 A3 A4
```

Đây là một **lịch chuyển tiếp minh họa**. Packet switch có thể sử dụng nhiều cơ chế hàng đợi và scheduling khác nhau; không có cam kết rằng hai nguồn luôn được xen kẽ công bằng như ví dụ.

### Packet switching không phải công nghệ duy nhất

**Circuit switching** tổ chức một đường hoặc phần tài nguyên được dành trước theo các điều kiện của hệ thống. Packet switching thường dùng **statistical multiplexing**: đường truyền được các luồng chia sẻ theo nhu cầu, không nhất thiết giữ nguyên một phần băng thông cho từng luồng trong toàn bộ thời gian.

Mạng thực tế có thể kết hợp cơ chế đặt trước tài nguyên, lập lịch, traffic engineering và chuyển mạch gói. Vì vậy “mạng gói luôn không có bất kỳ bảo đảm nào” cũng là cách diễn đạt quá đơn giản.

## 6. Gói tin chứa gì? Payload, header và trailer

Một đơn vị dữ liệu trên mạng thường có:

- **Payload:** dữ liệu cần chuyển cho tầng tiếp theo hoặc ứng dụng.
- **Header:** thông tin điều khiển dùng để xử lý và chuyển tiếp; ví dụ địa chỉ nguồn/đích, loại giao thức hoặc thông tin thứ tự theo tầng.
- **Trailer:** thông tin cuối đơn vị truyền, nếu giao thức sử dụng; chẳng hạn FCS trong nhiều frame Ethernet.

```text
+-------------------+-----------------------------+------------------+
| Header            | Payload                     | Trailer (nếu có)|
+-------------------+-----------------------------+------------------+
       metadata               dữ liệu                  kiểm tra/điều khiển
```

Không phải **mọi giao thức** đều có trailer và không phải header nào cũng có cùng trường. Một gói IP thông thường không mang trailer kiểu Ethernet FCS trong chính định dạng IP.

### Đơn vị dữ liệu ở mỗi tầng có tên khác nhau

Trong ví dụ Internet thông thường:

| Tầng | Đơn vị hay được gọi | Thông tin thường thấy |
| --- | --- | --- |
| Ứng dụng | Message/request/response | HTTP method, nội dung JSON, định dạng ứng dụng |
| Vận chuyển TCP | **TCP segment** | Source/destination port, sequence, flags |
| Vận chuyển UDP | **UDP datagram** | Source/destination port, length, checksum |
| Liên mạng IP | **IP packet/datagram** | Source/destination IP, TTL/Hop Limit, next-header/protocol |
| Liên kết Ethernet | **Ethernet frame** | Source/destination MAC, EtherType, FCS theo định dạng |
| Vật lý | Bit/symbol/signal | Biểu diễn điện/quang/vô tuyến |

Từ “packet” trong hội thoại có thể được dùng chung cho các đơn vị này; nhưng khi phân tích lỗi, cần nói rõ **gói ở tầng nào**. Một **TCP segment** có thể được đặt trong IP packet, và IP packet có thể được truyền trong Ethernet frame.

### Tưởng tượng những phong bì lồng nhau

Thông điệp ứng dụng là nội dung. TCP/UDP thêm thông tin vận chuyển, IP thêm địa chỉ liên mạng, còn Ethernet thêm thông tin giao hàng trên **liên kết hiện tại**.

```text
Ethernet frame
┌──────────────────────────────────────────────────────────┐
│ Ethernet header                                          │
│   IP packet                                              │
│   ┌───────────────────────────────────────────────────┐  │
│   │ IP header                                         │  │
│   │   TCP segment                                     │  │
│   │   ┌───────────────────────────────────────────┐   │  │
│   │   │ TCP header | Application data             │   │  │
│   │   └───────────────────────────────────────────┘   │  │
│   └───────────────────────────────────────────────────┘  │
│ Ethernet FCS (theo cấu trúc frame)                       │
└──────────────────────────────────────────────────────────┘
```

Sơ đồ là **mô hình TCP trên IPv4/IPv6 qua Ethernet**, không phải khuôn mẫu của mọi giao thức (ví dụ QUIC dùng UDP và có các lớp riêng).

## 7. Đóng gói và tháo gói theo tầng

**Encapsulation (đóng gói)** là quá trình tầng dưới đặt dữ liệu của tầng trên vào payload, rồi thêm metadata cần thiết cho nhiệm vụ của tầng đó.

**Decapsulation (tháo gói)** là việc bên nhận hoặc nút trung gian xử lý metadata của tầng liên quan rồi đưa payload cho tầng phù hợp.

### Ví dụ: gửi một HTTP request qua TCP/IP/Ethernet

```mermaid
flowchart TD
    A["HTTP request bytes"] --> B["TCP: thêm segment header"]
    B --> C["IP: thêm IP header"]
    C --> D["Ethernet: thêm frame header/FCS"]
    D --> E["Tín hiệu trên liên kết"]
    E --> F["Thiết bị nhận frame"]
    F --> G["Phân tích lớp liên kết"]
    G --> H["IP: xử lý và giao cho transport"]
    H --> I["TCP: xử lý dữ liệu theo byte stream"]
    I --> J["HTTP parser: diễn giải request"]
```

Đây là một hành trình **logic**. Nếu dữ liệu HTTP được bảo vệ bằng TLS, còn có tầng bảo mật/đóng gói tương ứng; bên nhận TCP cũng có thể cần ghép nhiều segment để cung cấp đủ bytes cho một message.

### Đóng gói giúp các tầng tách trách nhiệm

- HTTP không cần tự định nghĩa từng tín hiệu điện trên cáp.
- IP không cần hiểu `GET /products` có ý nghĩa nghiệp vụ gì.
- Ethernet không cần phân tích trường `Content-Type`.
- TCP không cần biết JSON có trường `customer_id` hợp lệ hay không.

Đó là **trừu tượng hóa**: mỗi tầng đưa ra một giao diện phù hợp cho tầng trên. Nhưng ranh giới không có nghĩa implementation hoàn toàn độc lập: MTU, lỗi mạng, chính sách bảo mật và hiệu năng có thể ảnh hưởng đến toàn bộ ứng dụng.

### Không mặc định một message bằng một packet

Giả sử application gọi `send` một lần với 10.000 byte. Với TCP, dữ liệu là **luồng byte**, nên implementation có thể chia thành nhiều TCP segment và IP packet. Bên nhận có thể đọc 3.000 byte, rồi 7.000 byte hoặc những phân đoạn khác tùy thời điểm.

Ngược lại, một TCP segment không nhất thiết chứa trọn một HTTP request. **Ranh giới của lời gọi `send`/`recv` không phải ranh giới thông điệp TCP**.

## 8. TCP/IP và mô hình OSI: bản đồ khái niệm, không phải hộp vật lý

Trong giáo dục, người ta dùng mô hình OSI 7 tầng để phân chia trách nhiệm. Internet thực tế thường được mô tả bằng **bộ tầng TCP/IP** linh hoạt hơn.

| Mô hình OSI tham khảo | Cách nhóm trong TCP/IP thường gặp | Chức năng minh họa |
| --- | --- | --- |
| 7. Application | Application | HTTP, DNS |
| 6. Presentation | Thường thuộc application/library | Mã hóa dữ liệu, biểu diễn, nén |
| 5. Session | Thường thuộc application/library | Quản lý phiên ở cấp giao thức |
| 4. Transport | Transport | TCP, UDP |
| 3. Network | Internet | IPv4, IPv6, IP routing |
| 2. Data Link | Link | Ethernet, Wi-Fi framing |
| 1. Physical | Physical/link hardware | Cáp, sóng, tín hiệu |

### Không thể gán mọi công nghệ vào đúng một ô duy nhất

- TLS thường được đặt **giữa ứng dụng và transport** trong các sơ đồ khái niệm, nhưng có nhiều cấu hình.
- DNS là giao thức ứng dụng, dù được dùng trước nhiều kết nối để tìm địa chỉ.
- QUIC chạy trên UDP và cung cấp những chức năng như stream, reliability, congestion control, bảo mật tích hợp theo mô hình của nó.
- Wi-Fi có cả đặc tính MAC/data link và physical đặc thù.

Vì thế, mô hình tầng là **công cụ suy luận**, không phải định luật “mỗi thư viện chỉ được nằm trong một tầng”.

### Một câu hỏi theo tầng rất hữu ích

Khi không thể truy cập website, hỏi:

1. **Link:** thiết bị đã có kết nối Ethernet/Wi-Fi phù hợp chưa?
2. **Internet:** có địa chỉ IP và đường tới mạng đích không?
3. **Transport:** có thể thiết lập kết nối/trao đổi UDP tới điểm cuối cần thiết không?
4. **Application/TLS:** tên miền, chứng chỉ, HTTP và xác thực ứng dụng có đúng không?

Chẩn đoán theo tầng giúp không quy mọi lỗi “không vào được trang web” thành “đứt cáp”.

## 9. MAC, IP và transport port: ba loại định danh khác nhau

Một IP packet có thể đi qua nhiều mạng. Trên từng liên kết Ethernet/Wi-Fi, nó được vận chuyển trong frame có cơ chế định địa chỉ tại **lớp liên kết**.

### Địa chỉ MAC

MAC address là một loại định danh dùng ở **lớp liên kết** trong những công nghệ như Ethernet/Wi-Fi. Ethernet MAC thường dài **48 bit**, biểu diễn như `02:11:22:33:44:55`.

Nó giúp các thiết bị trên một miền liên kết xử lý frame. MAC address có thể được cấu hình, ảo hóa hoặc randomize; không nên xem MAC là **danh tính người dùng toàn cầu không thể thay đổi**.

### Địa chỉ IP

Địa chỉ IP dùng cho **định danh giao diện/đích trong giao thức liên mạng và định tuyến**:

- IPv4 dài **32 bit**, ví dụ `192.0.2.25` (dải dành cho tài liệu).
- IPv6 dài **128 bit**, ví dụ `2001:db8::25` (tiền tố dành cho tài liệu).

IP address có thể là private/public, unicast/multicast hoặc những loại đặc biệt theo địa chỉ và giao thức. Một host có thể có nhiều địa chỉ IP và nhiều interface.

### TCP/UDP port

Số cổng TCP/UDP dài **16 bit**, giúp các endpoint giao tiếp với những **dịch vụ/luồng** khác nhau trên cùng host. Ví dụ:

```text
TCP connection:
Source IP:   192.0.2.25
Source port: 53124
Dest IP:     198.51.100.8
Dest port:   443
```

Hai địa chỉ trong ví dụ thuộc **các dải dành cho tài liệu**, không đại diện cho máy đang tồn tại trên Internet. Một kết nối TCP truyền thống thường được phân biệt bằng bộ bốn `(source IP, source port, destination IP, destination port)` trong ngữ cảnh thích hợp, kèm thông tin như protocol/network namespace khi triển khai.

### Một bảng dễ nhớ

| Định danh | Câu hỏi trả lời | Phạm vi sử dụng chính |
| --- | --- | --- |
| MAC | Frame cần đi tới interface nào trên liên kết? | Link layer |
| IP | Packet cần đi tới đích liên mạng nào? | Internet layer |
| TCP/UDP port | Dữ liệu thuộc endpoint/dịch vụ vận chuyển nào? | Transport layer |
| Tên miền | Tên dễ dùng được ánh xạ tới dữ liệu DNS nào? | Application layer |
| ID người dùng | Ai được phép làm gì trong ứng dụng? | Application/authN/authZ |

**IP address không phải đồng nghĩa thiết bị vật lý mãi mãi, và transport port không phải cổng Ethernet trên router.**

## 10. Truyền trong cùng LAN: switch chuyển frame ra sao?

Một Ethernet switch thông thường học quan hệ giữa **source MAC address** và cổng nó nhận frame, từ đó xây dựng **bảng forwarding/learning** trong phạm vi VLAN phù hợp.

Giả sử:

```text
      Laptop A (MAC AA)
             |
           Port 1
          +--------+
          | Switch |
          +--------+
           Port 2
             |
      Laptop B (MAC BB)
```

Khi switch nhận frame có source MAC `AA` từ port 1, nó có thể ghi `AA → port 1`. Khi đã biết destination `BB → port 2`, nó chuyển frame tới port phù hợp thay vì gửi tới mọi port.

### Bảng học MAC

| MAC (minh họa) | Port được học | Điều kiện |
| --- | --- | --- |
| `AA` | 1 | Source đã được quan sát trên port 1 |
| `BB` | 2 | Source đã được quan sát trên port 2 |
| `CC` | 5 | Source đã được quan sát trên port 5 |

Trong thiết bị thật, bảng thường xét VLAN và cơ chế aging, học động, giới hạn bảo mật, loop prevention. Không có cam kết bảng luôn chính xác mãi hoặc không bị đầu vào giả mạo tác động.

### Nếu chưa biết MAC đích?

Với **unknown unicast** trên nhiều kiểu Ethernet switch, frame có thể được flood ra các port thuộc cùng VLAN phù hợp (trừ port nhận và theo policy). Broadcast cũng được xử lý theo miền broadcast, còn multicast có cơ chế và tối ưu riêng.

**Flooding không phải định tuyến tới mọi router trên Internet.** Nó thuộc phạm vi lớp liên kết/broadcast domain cụ thể.

### Vì sao một switch không cần nhìn TCP port?

Một Ethernet switch lớp 2 có thể quyết định frame đi cổng nào bằng **địa chỉ MAC và VLAN** mà không phải đọc `TCP destination port`. Các thiết bị multilayer hoặc tính năng bảo mật nâng cao có thể xem nhiều tầng, nhưng đó là chức năng bổ sung.

### Broadcast domain và VLAN

**VLAN (Virtual LAN)** cho phép tổ chức nhiều miền liên kết logic trên một hạ tầng switch. Các host ở VLAN khác nhau không mặc định trao đổi Ethernet broadcast trực tiếp với nhau; để giao tiếp IP giữa các mạng/VLAN thường cần **routing** và chính sách phù hợp.

Chia VLAN có ích cho thiết kế mạng, nhưng VLAN **không tự là ranh giới bảo mật hoàn hảo** nếu cấu hình sai hoặc các ACL/routing policy quá rộng.

## 11. Router: chuyển tiếp packet giữa các mạng

**Router** chuyển tiếp IP packet bằng cách xét **địa chỉ IP đích**, bảng định tuyến/forwarding và những chính sách liên quan để chọn giao diện đầu ra và next hop.

Giả sử laptop `A` trong mạng `192.0.2.0/24` muốn liên hệ server `198.51.100.8` nằm ở mạng khác. Để đơn giản hóa:

```text
Laptop A              Router R1             Router R2             Server B
192.0.2.25      [LAN | WAN interface]   [WAN | LAN interface]  198.51.100.8
    |                     |                    |                     |
    +--- Ethernet/Wi-Fi --+---- Link X --------+--- Ethernet --------+
                 một chặng       một chặng             một chặng
```

Các địa chỉ IP minh họa thuộc dải dành cho tài liệu. Địa chỉ các interface trung gian và bảng định tuyến được lược bỏ để tập trung vào ý tưởng.

### Router làm gì với gói IP?

Trong trường hợp IP forwarding thông thường:

1. Nhận một frame trên interface.
2. Xác định và xử lý **IP packet** chứa trong frame.
3. Kiểm tra một số trường và điều kiện chuyển tiếp, ví dụ **TTL (IPv4)** hoặc **Hop Limit (IPv6)**.
4. Tra bảng forwarding để chọn next hop và interface.
5. Xử lý những điều kiện như MTU, chính sách bảo mật, hàng đợi hoặc lỗi đường đi.
6. Đóng gói packet trong **frame của liên kết đầu ra** phù hợp.

Điều đáng nhớ: **router thông thường không cần hiểu nội dung JSON hoặc hình ảnh nằm trong payload** để chuyển tiếp gói theo địa chỉ IP.

### Header lớp liên kết có thể thay đổi từng chặng

Một IP packet đi qua Ethernet link thứ nhất được đặt trong frame có **MAC source/destination của chặng đó**. Sang một Ethernet link khác, router tạo frame mới với **MAC của interface gửi và next hop/đích trên link mới**.

```text
Hop 1: Laptop -> R1
Ethernet [MAC laptop -> MAC R1] [IP A -> IP B] [payload]

Hop 2: R1 -> R2
Frame của link X             [IP A -> IP B] [payload]

Hop 3: R2 -> Server B
Ethernet [MAC R2 -> MAC B]   [IP A -> IP B] [payload]
```

**IP nguồn/đích thường được giữ** trên đường đi theo mô hình không có NAT/proxy/encapsulation đặc biệt, nhưng **TTL/Hop Limit và một số trường IP khác có thể thay đổi** theo quy tắc. Với NAT, địa chỉ/port có thể bị viết lại; với tunnel, có thể thêm một header IP bên ngoài.

### TTL/Hop Limit giúp tránh lặp vô hạn

Trong IP, mỗi router chuyển tiếp thông thường làm giảm **TTL của IPv4** hoặc **Hop Limit của IPv6** theo quy tắc. Khi giá trị không còn cho phép chuyển tiếp, packet bị hủy; router có thể tạo thông báo ICMP thích hợp.

Nếu các router có cấu hình gây vòng lặp, gói không được phép chạy mãi chỉ vì hai bảng định tuyến cùng trỏ qua lại. Trường TTL/Hop Limit là cơ chế giới hạn số chặng, **không phải đồng hồ đo thời gian trôi qua chính xác của packet**.

## 12. Routing table và forwarding table

Một router cần trả lời: **địa chỉ đích này nên gửi theo hướng nào?**

Trong thực tế:

- **Routing/control plane** học hoặc cấu hình các tuyến qua static routing, dynamic routing protocol hoặc chính sách.
- **Forwarding/data plane** sử dụng thông tin được cài đặt để xử lý từng packet ở tốc độ phù hợp.

Ví dụ bảng đơn giản:

| Tiền tố đích | Next hop/giao diện | Diễn giải |
| --- | --- | --- |
| `192.0.2.0/24` | LAN | Mạng nội bộ |
| `198.51.100.0/24` | R2 qua link X | Mạng ở phía R2 |
| `0.0.0.0/0` | Upstream router | Tuyến mặc định IPv4 |

`0.0.0.0/0` khớp mọi địa chỉ IPv4 về mặt tiền tố; nhưng khi có nhiều tuyến khớp, thiết bị thường áp dụng **longest-prefix match** và những quy tắc lựa chọn phù hợp.

### Longest-prefix match

Giả sử router có:

```text
10.0.0.0/8       -> Gateway A
10.20.0.0/16     -> Gateway B
10.20.30.0/24    -> Gateway C
0.0.0.0/0        -> Gateway D
```

Với destination `10.20.30.5`, tuyến `10.20.30.0/24` là **tiền tố cụ thể nhất** trong các tuyến trên, nên thường được chọn theo longest-prefix match, nếu các điều kiện định tuyến khác cho phép.

**Không nên nhầm “ít ký tự hơn” với “tuyến tốt hơn”**: trong CIDR, số bit tiền tố lớn hơn có nghĩa mạng khớp cụ thể hơn.

### Quyết định mỗi chặng có thể khác nhau

Router A chọn R2 làm next hop, nhưng router R2 sẽ tra **bảng riêng của R2** để quyết định bước tiếp. Một gói IP không nhất thiết chứa toàn bộ danh sách router sẽ đi qua.

Đây là điểm phân biệt giữa nhiều mạng **datagram hop-by-hop** với mô hình **source routing hoặc đường đi được thiết lập tường minh** trong một số công nghệ đặc biệt.

### Route không có nghĩa là đã liên lạc được

Có tuyến tới destination không đảm bảo:

- Link đang hoạt động.
- Firewall cho phép giao tiếp.
- Đích đang bật.
- TCP/UDP service đang nghe.
- Application xử lý thành công.

Bảng định tuyến giải quyết **hướng chuyển tiếp** trong tầng liên mạng, không giải quyết toàn bộ hợp đồng của ứng dụng.

## 13. Chọn đường trên đồ thị: BFS, Dijkstra và chính sách

Mạng có thể được mô hình hóa bằng một đồ thị có trọng số. Nếu một thuật toán tìm đường được giao nhiệm vụ tối thiểu hóa tổng trọng số cạnh, ta có bài toán:

\[
\operatorname*{arg\,min}_{P\colon s\leadsto t}\ \sum_{e\in P}w(e).
\]

### Đường ít chặng nhất với BFS

Trong đồ thị **không trọng số** hoặc coi mọi cạnh có chi phí bằng nhau, **Breadth-First Search (BFS)** có thể tìm đường ngắn nhất theo số cạnh trong `O(|V|+|E|)` với biểu diễn danh sách kề.

Ví dụ:

```text
A -- B -- D
|    |
C -- E -- D  (minh họa một đường khác)
```

Nếu cả hai đường hợp lệ, BFS ưu tiên số cạnh ít hơn, **không cân nhắc băng thông hoặc latency thật** nếu các yếu tố đó không nằm trong trọng số.

### Dijkstra với trọng số không âm

Giả sử:

```text
A --(2)-- B --(4)-- D
 \\       /
  (3)  (1)
    \\ /
     C --(2)-- D
```

Các cạnh:

| Cạnh | Trọng số |
| --- | ---: |
| A–B | 2 |
| A–C | 3 |
| B–C | 1 |
| B–D | 4 |
| C–D | 2 |

Các đường từ A đến D:

- A→B→D: tổng 6.
- A→C→D: tổng 5.
- A→B→C→D: tổng 5.

Dijkstra có thể tìm **chi phí tối thiểu 5** với trọng số không âm. Có **nhiều đường cùng tối ưu**, nên việc chọn đường nào còn phụ thuộc tie-breaking và triển khai.

### Code minh họa một phép tìm đường

```python
import heapq
from math import inf


def shortest_distances(graph: dict[str, dict[str, float]],
                       source: str) -> dict[str, float]:
    """Dijkstra cho trọng số hữu hạn không âm."""
    if source not in graph:
        raise ValueError("Nút nguồn không tồn tại")
    distances = {node: inf for node in graph}
    distances[source] = 0
    queue = [(0, source)]

    while queue:
        dist, node = heapq.heappop(queue)
        if dist != distances[node]:
            continue
        for neighbor, weight in graph[node].items():
            if neighbor not in graph:
                raise ValueError("Nút đích cạnh thiếu trong đồ thị")
            if not (0 <= weight < inf):
                raise ValueError("Trọng số phải hữu hạn và không âm")
            candidate = dist + weight
            if candidate < distances[neighbor]:
                distances[neighbor] = candidate
                heapq.heappush(queue, (candidate, neighbor))
    return distances


links = {
    "A": {"B": 2, "C": 3},
    "B": {"A": 2, "C": 1, "D": 4},
    "C": {"A": 3, "B": 1, "D": 2},
    "D": {"B": 4, "C": 2},
}
assert shortest_distances(links, "A")["D"] == 5
```

Đoạn này minh họa **bài toán đường đi trên đồ thị**, không phải một bộ định tuyến Internet. Router thật có thể dùng BGP, OSPF, IS-IS, static routes, chính sách, ECMP, MPLS hoặc những cơ chế khác; không đơn giản chạy Dijkstra cho mọi packet.

### Từ thuật toán tới hoạt động của mạng

Giao thức định tuyến thu thập/trao đổi thông tin theo mô hình riêng, tính toán hoặc chọn tuyến và cập nhật forwarding state. Trong khi bảng thay đổi, các packet vẫn có thể đang được chuyển tiếp. **Hội tụ (convergence)** và lỗi tạm thời có thể tạo mất gói, vòng lặp ngắn hạn hoặc đường đi thay đổi.

## 14. ARP và Neighbor Discovery: tìm địa chỉ link của next hop

Trên mạng Ethernet/Wi-Fi, để gửi một frame phù hợp, máy thường cần thông tin **địa chỉ lớp liên kết** của đích cùng link hoặc **router next hop**.

### IPv4: ARP

**ARP (Address Resolution Protocol)** thường được dùng trong mạng Ethernet IPv4 để tìm MAC tương ứng với địa chỉ IPv4 trong phạm vi link:

```text
Laptop A muốn gửi tới 192.0.2.1 (gateway trong cùng LAN):
  "Ai có IPv4 192.0.2.1?"
       |
       v
  ARP Request trên miền liên kết
       |
       v
  Gateway trả lời MAC phù hợp
       |
       v
  A dùng MAC ấy làm destination của frame tới gateway
```

Đây là một mô hình đơn giản; hệ thống có cache ARP, timeout và các cơ chế bảo vệ/rủi ro giả mạo. Không nên coi câu trả lời ARP là bằng chứng mật mã rằng người trả lời là gateway thật.

### IPv6: Neighbor Discovery

IPv6 thông thường sử dụng **Neighbor Discovery Protocol (NDP)** dựa trên ICMPv6 cho các chức năng như phân giải địa chỉ link, tìm router và kiểm tra khả năng tiếp cận neighbor.

NDP không phải “ARP y hệt nhưng đổi chiều dài địa chỉ”: cách sử dụng multicast, thông điệp và các chức năng của nó khác ARP truyền thống.

### Vì sao IP không cần biết MAC của máy xa?

Nếu server ở **mạng khác**, laptop thường gửi frame tới **MAC của default gateway/next hop trên link hiện tại**, không phải tìm MAC Ethernet của server ở đầu bên kia Internet.

Mỗi router sẽ xử lý next hop trên link đầu ra của **chính nó**. Đó là lý do địa chỉ link thường có **ý nghĩa theo chặng**, trong khi địa chỉ IP đích phục vụ định tuyến liên mạng.

## 15. Kích thước gói: MTU, MSS, segmentation và fragmentation

Một liên kết không thể luôn mang một đơn vị dữ liệu có kích thước tùy ý trong một frame. **MTU (Maximum Transmission Unit)** mô tả giới hạn kích thước đơn vị dữ liệu của tầng mạng phù hợp với giao diện/liên kết theo quy ước.

Với Ethernet thông thường, **IP MTU 1500 byte** là một giá trị phổ biến, nhưng không phải chuẩn duy nhất cho mọi đường truyền. Tunnel, PPPoE, mạng di động, VPN hoặc một số cấu hình jumbo frame có thể dùng giới hạn khác.

### Đóng gói tiêu thụ byte

Giả sử IPv4 không có tùy chọn header và TCP không có option:

- IP header: **20 byte**.
- TCP header: **20 byte**.
- IP MTU: **1500 byte**.

Số byte payload TCP tối đa trong một IP packet như vậy về mặt kích thước:

\[
\mathrm{MSS}=1500-20-20=1460\ \mathrm{byte}.
\]

Đây là ví dụ tính **TCP Maximum Segment Size (MSS)** theo giả định cụ thể; TCP options, IPv6, tunnel hoặc những ràng buộc path MTU có thể làm giá trị dùng thực tế khác.

### Segment hóa không giống fragment hóa IP

- **TCP segmentation:** TCP chia dòng bytes ứng dụng thành các segment theo logic và giới hạn phù hợp. Người nhận khôi phục **byte stream**.
- **IP fragmentation:** một IP datagram bị phân mảnh tại tầng IP khi cơ chế cho phép và yêu cầu; việc phân mảnh có metadata/ràng buộc riêng.
- **Link framing:** packet được đặt trong frame cho liên kết tương ứng.

Trong IPv4, router **có thể** phân mảnh một số datagram nếu cần và được cho phép, hoặc gửi thông báo lỗi theo quy tắc khi không thể chuyển tiếp. Trong IPv6, **router trung gian không phân mảnh IPv6 packet** theo cách IPv4; việc xử lý kích thước do host nguồn/các cơ chế path MTU và tùy chọn fragment liên quan đảm trách.

### Path MTU và PMTUD

**Path MTU** là giới hạn kích thước packet có thể đi qua toàn bộ đường mà không cần phân mảnh vượt khả năng của các link trong điều kiện xét. **Path MTU Discovery (PMTUD)** và các biến thể giúp endpoint điều chỉnh kích thước gửi theo thông tin đường đi.

Một kết nối hoạt động với packet nhỏ nhưng bị treo khi gửi payload lớn có thể liên quan **MTU hoặc ICMP bị chặn không phù hợp**, nhưng cũng có nhiều nguyên nhân khác. Không nên suy ra lỗi MTU chỉ từ triệu chứng ấy mà không kiểm tra thêm.

### Payload không phải toàn bộ byte truyền trên dây

Ngoài payload ứng dụng còn có TCP/UDP/IP/link headers, trailer, preamble và những overhead có thể khác theo công nghệ. Vì vậy băng thông link **không thể được sử dụng 100% cho byte nội dung ứng dụng** trong mọi điều kiện.

## 16. Một packet đi qua mạng mất thời gian vì những lý do nào?

Khi phân tích một chặng của mạng chuyển mạch gói, ta thường chia **node/link delay** thành bốn thành phần khái niệm:

\[
d_{\text{node}}
=d_{\text{processing}}
+d_{\text{queue}}
+d_{\text{transmission}}
+d_{\text{propagation}}.
\]

| Thành phần | Ý nghĩa | Phụ thuộc chủ yếu |
| --- | --- | --- |
| **Processing delay** | Kiểm tra header, tra forwarding, áp policy và xử lý liên quan | Thiết bị, công việc và tải |
| **Queueing delay** | Chờ các packet khác trong buffer/hàng đợi | Mức tải, burst, cơ chế scheduling |
| **Transmission delay** | Đưa các bit của packet lên liên kết ở link rate | Kích thước packet và tốc độ truyền |
| **Propagation delay** | Tín hiệu lan từ đầu này tới đầu kia của đường truyền | Khoảng cách và tốc độ lan truyền môi trường |

Đây là mô hình cho một chặng **store-and-forward đơn giản**. Các thiết bị có cut-through forwarding, pipeline, DMA, offload, ghép nhiều link hoặc tác vụ chồng lấp sẽ không luôn có một phép cộng cứng theo đúng thứ tự. Tuy nhiên mô hình rất hữu ích để ước lượng.

### Transmission/serialization delay

Nếu một đơn vị truyền có `L` bit và link rate `R` bit/giây:

\[
d_{\text{tx}}=\frac{L}{R}.
\]

Ví dụ một packet dài **1.500 byte** tương đương:

\[
L=1500\times8=12\,000\ \mathrm{bit}.
\]

Nếu `R=10\ \mathrm{Mbit/s}=10\,000\,000\ \mathrm{bit/s}`:

\[
d_{\text{tx}}
=\frac{12\,000}{10\,000\,000}\ \mathrm{s}
=0.0012\ \mathrm{s}
=1.2\ \mathrm{ms}.
\]

Đây là thời gian đưa **12.000 bit được đếm** lên liên kết theo mô hình. Nếu tính overhead trên dây, thực tế có thể nhiều bit hơn so với giả định packet dài 1.500 byte.

### Propagation delay

Với khoảng cách `d` mét và tốc độ lan truyền `v` mét/giây:

\[
d_{\text{prop}}=\frac{d}{v}.
\]

Giả sử đường truyền dài **1.000 km** và tín hiệu lan với tốc độ hiệu dụng `2\times10^8\ \mathrm{m/s}`:

\[
d_{\text{prop}}
=\frac{1\,000\,000}{2\times10^8}
=0.005\ \mathrm{s}
=5\ \mathrm{ms}.
\]

**Nâng từ 10 Mbps lên 1 Gbps có thể giảm serialization delay**, nhưng không xóa độ trễ lan truyền do khoảng cách. Đây là nguyên nhân khiến máy chủ xa vẫn có RTT đáng kể ngay trên đường mạng băng thông cao.

### Queueing delay

Nếu router đang bận chuyển tiếp các packet khác, packet mới có thể phải chờ. Giá trị phụ thuộc traffic arrival, tốc độ phục vụ, buffer và thuật toán hàng đợi nên **không có một con số cố định** chỉ từ kích thước packet.

Một mạng có độ trễ nhàn rỗi thấp vẫn có thể có **độ trễ rất cao khi đường bị bão hòa**.

## 17. Băng thông, throughput, goodput, latency và jitter

Những từ này thường bị dùng lẫn nhau, trong khi chúng đo những khía cạnh khác nhau.

### Băng thông/link capacity

Trong hội thoại mạng, “băng thông 100 Mbps” thường chỉ **tốc độ bit danh nghĩa hoặc khả năng truyền theo tầng đang được mô tả**, không đảm bảo mỗi ứng dụng luôn nhận 100 Mbps dữ liệu hữu ích.

### Throughput

**Throughput (thông lượng)** là lượng dữ liệu được truyền hoặc xử lý thành công trong một khoảng thời gian, theo định nghĩa đo ở tầng nào:

\[
\text{Throughput}=\frac{\text{bits được tính}}{\text{thời gian}}.
\]

Phải nói rõ đo **byte trên dây, byte transport hay byte ứng dụng** để không so những con số khác mẫu số.

### Goodput

**Goodput** là tốc độ truyền **dữ liệu hữu ích của ứng dụng** tới đích theo định nghĩa bài toán, loại trừ những byte overhead hoặc dữ liệu truyền lại đã được tính ở tầng thấp.

Ví dụ một mạng truyền 100 MB trên giao diện nhưng chỉ có 70 MB payload ứng dụng mới được bên nhận xử lý trong cùng khoảng đo, goodput ứng dụng thấp hơn mức byte trên giao diện.

### Latency

**Latency (độ trễ)** nói về thời gian dữ liệu hoặc giao dịch đến/hoàn tất, tùy điểm bắt đầu/kết thúc được chọn. **One-way delay** khác **Round-Trip Time (RTT)**:

- One-way: từ phía A tới phía B.
- RTT: từ lúc gửi probe/yêu cầu tới khi nhận phản hồi phù hợp.

RTT có thể bao gồm xử lý ở điểm nhận và chiều về, không đơn giản luôn bằng hai lần one-way delay nếu hai chiều khác nhau.

### Jitter

**Jitter** thường mô tả mức **biến động thời gian đến/độ trễ của packet** theo định nghĩa được dùng. Nó đặc biệt quan trọng với âm thanh/video thời gian thực.

Hai mạng có average RTT 30 ms có thể đem lại trải nghiệm khác nếu mạng thứ nhất ổn định 29–31 ms, còn mạng thứ hai thường dao động mạnh từ 10 đến 100 ms.

### Bảng so sánh

| Câu hỏi | Chỉ số phù hợp |
| --- | --- |
| Link có thể đưa tối đa bao nhiêu bit theo cấu hình? | Link rate/capacity |
| Đã truyền thực tế bao nhiêu byte trên giao diện? | Interface throughput |
| Ứng dụng nhận bao nhiêu nội dung mới mỗi giây? | Application goodput |
| Một packet/request mất bao lâu? | One-way delay/RTT/latency |
| Thời gian đến có đều không? | Jitter/delay variation |
| Bao nhiêu packet không tới được tầng cần đo? | Loss rate theo điểm đo |

**Một con số Mbps không mô tả trọn chất lượng cuộc gọi video hoặc độ phản hồi của game.**

## 18. Nút thắt cổ chai và hiệu ứng nhiều liên kết

Giả sử một đường truyền từ A đến D gồm ba link có capacity:

```text
A --(100 Mbps)-- B --(20 Mbps)-- C --(50 Mbps)-- D
```

Trong mô hình đường một luồng, không mất overhead và không có traffic khác, **throughput ổn định không thể vượt quá capacity thấp nhất trên đường**:

\[
R_{\max}\le\min(100,20,50)=20\ \mathrm{Mbps}.
\]

Link 100 Mbps ở đầu không khiến toàn đường đạt 100 Mbps nếu link giữa chỉ cho phép 20 Mbps.

### Bottleneck không chỉ là link có tốc độ nhỏ nhất

Trong thực tế, thông lượng còn bị giới hạn bởi:

- Mức tải của các luồng khác.
- Cơ chế congestion control và receiver flow control.
- CPU của endpoint, mã hóa TLS, copy bộ nhớ hoặc storage.
- Wi-Fi contention, tỷ lệ lỗi, cơ chế scheduling.
- Proxy, VPN, rate limiter, quota hoặc chính sách của nhà mạng.

Vì thế **20 Mbps trong ví dụ là một giới hạn lý tưởng**, không phải cam kết tốc độ ứng dụng sẽ đo được.

### Link utilization

Nếu link có capacity `C` bit/giây và lượng traffic trung bình gửi qua link theo một định nghĩa phù hợp là `R`:

\[
\rho=\frac{R}{C}
\]

được gọi gần đúng là **mức sử dụng (utilization)**.

Khi `\rho` gần 1, những đợt packet đến không đều có thể làm hàng đợi tăng nhanh. Một link đang dùng trung bình 70% capacity vẫn có thể có **burst ngắn làm đầy queue**, nhất là khi những luồng đồng thời cùng phát tại một thời điểm.

### Tốc độ truyền file và sự khác biệt giữa bit/byte

Giả sử 20 Mbps có thể dùng hoàn toàn cho 20 megabit nội dung:

\[
20\,000\,000\ \mathrm{bit}/(20\,000\,000\ \mathrm{bit/s})=1\ \mathrm{s}.
\]

Nhưng 20 **MB** thập phân là 160 **Mbit**:

\[
20\ \mathrm{MB}\times8=160\ \mathrm{Mbit}.
\]

Ngay cả ở 20 Mbps lý tưởng, riêng việc đưa 20 MB nội dung qua bottleneck đòi **ít nhất khoảng 8 giây**, chưa tính overhead, bắt tay giao thức, cạnh tranh và các giới hạn khác.

**MB và Mb khác nhau hệ số 8** khi cùng dùng tiền tố thập phân.

## 19. Hàng đợi, nghẽn mạng, mất gói và bufferbloat

Router/switch thường có **buffer** để giữ packet khi có nhiều packet cùng muốn ra một interface có năng lực truyền hữu hạn.

```text
Packet đến: A B C D E F G H
                |
                v
         +---------------+
         | A B C D ...   |  Hàng đợi
         +---------------+
                |
                v
        Link đầu ra: 1 packet/lượt theo mô hình
```

Nếu packet đến **nhanh hơn khả năng phục vụ** trong một khoảng thời gian đủ dài:

1. Queue tăng.
2. Queueing delay tăng.
3. Khi vượt buffer/cơ chế policy, packet có thể bị drop hoặc bị đánh dấu theo **ECN** trong những cấu hình hỗ trợ.

### Nghẽn không đồng nghĩa đứt dây

Một link hoàn toàn hoạt động về vật lý vẫn có thể mất packet khi:

- Hàng đợi đầy.
- Hệ thống chủ động drop theo chính sách congestion management.
- Thiết bị quá tải CPU hoặc tài nguyên.
- Kết nối không dây lỗi tín hiệu và không phục hồi được ở lớp liên kết.
- Có lỗi route, policy hoặc các lý do khác.

### Bufferbloat

Nếu một thiết bị giữ **hàng đợi quá dài**, packet có thể ít bị drop hơn trong một số giai đoạn nhưng bị **độ trễ cao**. Hiện tượng này thường được gọi là **bufferbloat**.

Ví dụ: đang tải file lớn, cuộc gọi video trở nên giật và phản hồi game chậm dù số Mbps đo được cao. Hàng đợi dài khiến packet nhỏ, nhạy thời gian phải chờ sau dữ liệu bulk.

Các cơ chế như **active queue management (AQM)** và **fair queueing** có thể cải thiện độ trễ, nhưng phải cấu hình và đánh giá theo workload. “Càng nhiều buffer càng tốt” không phải quy tắc chung.

### Mất gói có thể là tín hiệu congestion hoặc lỗi vật lý

Một thuật toán transport không nên mặc định mọi loss có cùng nguyên nhân. TCP cổ điển thường dùng loss như một tín hiệu của congestion, nhưng mạng không dây còn có lỗi truyền; ECN và các thuật toán khác bổ sung thông tin.

Điều quan trọng ở tầng ứng dụng là chọn **timeout, retry và mức chịu lỗi** phù hợp, tránh vô tình làm tình trạng nghẽn tệ hơn vì phát lại không giới hạn.

## 20. Packet có thể mất, trùng hoặc đổi thứ tự

Một packet network không phải thư được chuyển theo một đường bất biến có bảo đảm tuyệt đối. Tùy giao thức và mạng:

- **Loss:** packet không đến đích quan sát trong thời gian/điều kiện cần.
- **Reordering:** packet số 2 có thể tới trước packet số 1.
- **Duplication:** nhiều bản của một đơn vị dữ liệu có thể xuất hiện theo cơ chế hoặc hành vi truyền lại nào đó.
- **Corruption:** bit bị lỗi trong quá trình truyền hoặc xử lý; một số tầng có checksum/FCS để phát hiện theo khả năng của chúng.

```text
Nguồn gửi:      P1    P2    P3    P4

Mạng:          P1 --->\             ---> Đích
               P2 ----X (mất)
               P3 -----------\
               P4 ------\

Đích quan sát:  P1, P4, P3     (P2 không đến)
```

Sơ đồ chỉ minh họa một kết quả có thể. Trong Internet, những packet cùng một luồng thường có xu hướng đi cùng đường do cơ chế forwarding và load balancing, nhưng **không được suy rằng thứ tự luôn được giữ**.

### Khi nào phải khôi phục thứ tự và phát lại?

Tùy yêu cầu ứng dụng:

- **Tải tệp:** cần byte đúng, đầy đủ và theo thứ tự trước khi dùng nội dung; thường dùng giao thức truyền đáng tin cậy hoặc kiểm tra toàn vẹn.
- **Cuộc gọi âm thanh thời gian thực:** dữ liệu quá trễ có thể không còn hữu ích; hệ thống có thể ưu tiên phát đúng thời gian thay vì đợi vô hạn một gói.
- **Gửi lệnh thanh toán:** không chỉ cần byte tới nơi mà còn cần **ngữ nghĩa idempotency và giao dịch nghiệp vụ**, vì gửi lại có thể gây tác dụng phụ lặp.

**Mạng có thể cung cấp các đơn vị dữ liệu, nhưng ứng dụng phải định nghĩa “gửi thành công” ở mức kết quả cần thiết.**

## 21. IP best-effort, TCP và UDP: mức bảo đảm khác nhau

**IP** cung cấp dịch vụ chuyển tiếp packet giữa các mạng theo **best effort** trong mô hình Internet thông thường: mỗi packet được xử lý và chuyển tiếp theo thông tin đích/chính sách, nhưng IP **không cam kết** mọi packet sẽ đến đích, đúng thứ tự hoặc đúng thời hạn.

Những tầng phía trên lựa chọn cơ chế phù hợp cho ứng dụng.

### TCP: byte stream đáng tin cậy trong phạm vi một kết nối

TCP thường cung cấp:

- **Truyền một luồng byte có thứ tự** cho ứng dụng khi kết nối hoạt động đúng.
- **Phát hiện mất dữ liệu và truyền lại** qua sequence number, acknowledgment và timer/cơ chế khôi phục.
- **Flow control** để tránh đẩy quá nhiều dữ liệu vượt khả năng nhận của peer.
- **Congestion control** để thích nghi với tín hiệu tình trạng mạng theo thuật toán triển khai.

Điểm quan trọng: TCP **không giữ ranh giới message của lời gọi `send`**. Nó cung cấp byte stream, không phải “mỗi `recv` trả đúng một JSON”.

Ví dụ dữ liệu:

```text
Ứng dụng gửi: "HELLO" rồi "WORLD"

TCP byte stream: H E L L O W O R L D

Ứng dụng nhận có thể thấy:
  recv #1 -> "HE"
  recv #2 -> "LLOWOR"
  recv #3 -> "LD"
```

Đây là ví dụ minh họa. Ứng dụng cần tự xác định message boundary bằng **độ dài, delimiter hoặc giao thức phía trên**, chẳng hạn framing của HTTP.

### UDP: datagram có ranh giới nhưng không bảo đảm phát lại

UDP cung cấp đơn vị **datagram** qua port và checksum theo quy tắc. Ứng dụng có thể nhận các datagram tách biệt, nhưng UDP **không tự**:

- Thiết lập một kết nối đáng tin cậy kiểu TCP.
- Bảo đảm gói đến đích.
- Sắp xếp lại mọi gói thành byte stream có thứ tự.
- Phát lại những datagram bị mất.
- Điều tiết congestion theo một thuật toán cụ thể bắt buộc tại UDP layer.

Một ứng dụng dùng UDP vẫn có thể thêm **reliability, encryption, ordering hoặc congestion control ở tầng trên**, ví dụ QUIC.

### Không đánh đồng UDP với “nhanh hơn TCP trong mọi trường hợp”

UDP có header nhỏ và mô hình đơn giản hơn, nhưng ứng dụng có thể phải tự xử lý độ tin cậy, congestion và bảo mật. TCP có thể đạt hiệu năng tốt nhờ thuật toán tối ưu sẵn có. Kết quả thực tế phụ thuộc workload, RTT, loss, implementation và quy tắc ứng dụng.

### Khi TCP cũng không đủ để biết nghiệp vụ thành công

Một client gửi lệnh “tạo đơn hàng” qua TCP rồi mất kết nối trước khi nhận phản hồi. TCP có thể đã chuyển bytes đến server, nhưng client **không biết chắc** server đã commit database hay chưa.

Để retry an toàn, ứng dụng cần hợp đồng như **idempotency key, unique constraint, transaction và truy vấn trạng thái**. TCP đảm bảo byte stream trong những điều kiện nhất định, **không đảm bảo “thanh toán đúng một lần” ở cấp nghiệp vụ**.

## 22. Flow control khác congestion control

Hai vấn đề đều liên quan tốc độ gửi nhưng bảo vệ **hai loại tài nguyên khác nhau**.

### Flow control: đừng làm tràn phía nhận

Giả sử máy nhận có bộ đệm nhỏ, ứng dụng nhận xử lý chậm. Nếu máy gửi liên tục phát quá khả năng tiêu thụ, dữ liệu có thể làm đầy buffer.

**Flow control** điều chỉnh lượng dữ liệu được phép gửi đang chờ nhận, dựa trên khả năng của endpoint nhận theo cơ chế transport.

Trong TCP, phía nhận quảng bá thông tin **receive window** để peer biết giới hạn nhận trong những điều kiện thích hợp.

### Congestion control: đừng làm quá tải đường đi

Ngay cả khi máy nhận có bộ nhớ rất lớn, **router hoặc liên kết trung gian** vẫn có capacity hữu hạn. Nếu quá nhiều nguồn gửi không kiểm soát, queue tăng và loss có thể gây nghẽn.

**Congestion control** điều chỉnh tốc độ/lượng dữ liệu gửi dựa trên tín hiệu tình trạng mạng và thuật toán cụ thể, như loss, ACK timing, RTT hoặc ECN tùy transport.

### So sánh

| Câu hỏi | Flow control | Congestion control |
| --- | --- | --- |
| Ai là đối tượng cần bảo vệ chính? | Bộ đệm/khả năng xử lý của bên nhận | Liên kết/queue và tài nguyên đường truyền |
| Triệu chứng | Receiver không theo kịp | Packet queue, delay, loss, link bão hòa |
| Ví dụ TCP | Receive window | Congestion window/algorithm |
| Có loại trừ nhau không? | Không | Không |

Một TCP sender thường phải tôn trọng **cả giới hạn của receiver và chính sách congestion**, cùng các điều kiện khác. Không thể tăng throughput chỉ bằng nâng receive buffer nếu bottleneck thực tế là Wi-Fi yếu hoặc router nghẽn.

### Ví dụ độ trễ làm giới hạn lượng dữ liệu đang bay

Trong mô hình liên kết có tốc độ `R` và RTT `T`, **bandwidth-delay product (BDP)**:

\[
\mathrm{BDP}=R\times T
\]

gợi ý lượng dữ liệu đang “ở trên đường” cần có để sử dụng tốt tốc độ trong mô hình lý tưởng.

Giả sử `R=100\ \mathrm{Mbit/s}` và `RTT=0.1\ \mathrm{s}`:

\[
\mathrm{BDP}=10\ \mathrm{Mbit}
=1.25\ \mathrm{MB\ (thập\ phân)}.
\]

Đây là một **ước lượng**, không có nghĩa chỉ cần đặt buffer chính xác 1,25 MB là bảo đảm ứng dụng đạt 100 Mbps: congestion, receiver, loss, protocol overhead và server đều có thể giới hạn.

## 23. Phát hiện lỗi và bảo mật: checksum không phải mã hóa

Trong quá trình truyền, bit có thể bị hỏng do nhiễu hoặc lỗi thiết bị. Nhiều tầng sử dụng **checksum, CRC hoặc cơ chế kiểm tra tính toàn vẹn** để phát hiện những dạng lỗi nhất định.

### Một số ví dụ

- **Ethernet FCS:** thường dùng CRC để kiểm tra frame theo định dạng Ethernet.
- **IPv4 header checksum:** bảo vệ phần **IPv4 header**, không bảo vệ toàn bộ payload. IPv6 không có trường checksum tương ứng trong header cơ bản.
- **TCP/UDP checksum:** có quy tắc kiểm tra dữ liệu vận chuyển và những thành phần liên quan, bao gồm pseudo-header trong các trường hợp thích hợp.
- **Ứng dụng:** có thể dùng checksum/hash tệp để kiểm tra dữ liệu tải xuống có đúng nội dung mong đợi.

### CRC/checksum không phải xác thực mật mã

Một CRC có thể giúp phát hiện lỗi bit vô tình, nhưng **không ngăn kẻ tấn công có khả năng sửa dữ liệu tính lại CRC**. Để xác thực nguồn và bảo vệ tính toàn vẹn trước hành vi cố ý, cần **cơ chế mật mã** thích hợp như MAC, chữ ký số hoặc giao thức bảo mật có xác thực.

### HTTPS/TLS bảo vệ phạm vi nào?

Khi sử dụng HTTPS thông thường qua TLS, ứng dụng thiết lập một kênh bảo mật với endpoint TLS, cung cấp bảo vệ bí mật/tính toàn vẹn và xác thực endpoint theo cấu hình, chứng chỉ và giao thức thích hợp.

Tuy nhiên:

- Router trung gian vẫn cần thấy **thông tin định tuyến như IP đích** của packet phía ngoài theo mô hình thường.
- Một số metadata như kích thước, timing và endpoint có thể vẫn quan sát được.
- Nếu TLS bị kết thúc ở một proxy/CDN, phạm vi mã hóa **có những điểm kết thúc khác**.
- TLS **không tự chứng minh** người dùng ứng dụng được quyền xem đơn hàng nào.

**Đường truyền được mã hóa** và **ứng dụng phân quyền đúng** là hai yêu cầu riêng phải phối hợp.

## 24. Unicast, broadcast, multicast và anycast

Không phải lúc nào một nguồn cũng gửi tới đúng một đích theo cùng một mô hình phân phối.

| Kiểu truyền | Ý tưởng | Ví dụ |
| --- | --- | --- |
| **Unicast** | Từ một nguồn tới một endpoint cụ thể | TCP connection tới server IP |
| **Broadcast** | Gửi tới mọi thành viên thuộc miền broadcast tương ứng | Ethernet broadcast, IPv4 limited/directed broadcast theo quy tắc |
| **Multicast** | Gửi tới nhóm thành viên theo cơ chế multicast | Một số ứng dụng streaming/định tuyến nội bộ |
| **Anycast** | Nhiều node dùng một địa chỉ/prefix dịch vụ; mạng/chính sách đưa traffic tới một node phù hợp | Một số DNS/CDN deployments |

### Broadcast không lan khắp Internet

Một Ethernet broadcast thường được xử lý trong **broadcast domain** của VLAN/link liên quan. Router IP thông thường **không chuyển tiếp Ethernet broadcast như một frame duy nhất qua toàn Internet**.

### Multicast cần hạ tầng và quản lý nhóm

Việc dùng IP multicast có thể giúp phân phối một luồng tới nhiều receiver trong một hạ tầng được cấu hình phù hợp, nhưng **không mặc định được hỗ trợ end-to-end trên Internet công cộng**. Có thể cần multicast routing, quản lý membership và policy riêng.

### Anycast không phải gửi bản sao tới tất cả node

Trong mô hình anycast, các node cùng công bố một địa chỉ/prefix dịch vụ và routing đưa packet tới **một node được chọn theo mạng/chính sách**. Nó không đồng nghĩa multicast tới mọi node. Trạng thái phiên, cân bằng tải và thay đổi đường đi cần được thiết kế ở tầng dịch vụ.

### ARP/ND liên quan thế nào?

ARP request IPv4 thường dùng **broadcast ở lớp liên kết Ethernet**; IPv6 Neighbor Discovery sử dụng các địa chỉ multicast phù hợp. Cả hai giúp giải quyết những câu hỏi về láng giềng trong **phạm vi link**, không thay thế giao thức định tuyến IP toàn cầu.

## 25. Wi-Fi và Ethernet: cùng phục vụ mạng nhưng khác môi trường

### Ethernet có dây

Trên các link Ethernet hiện đại nối trực tiếp giữa host và switch theo **full-duplex**, hai chiều có thể truyền đồng thời theo công nghệ/link mode thích hợp. Các đường chuyển mạch riêng giúp giảm tình trạng collision trên những kiểu Ethernet dùng chung cũ.

### Wi-Fi không dây

Wi-Fi thường sử dụng **môi trường vô tuyến chia sẻ**. Những thiết bị trên cùng vùng sóng phải phối hợp quyền truyền; có thể gặp:

- Cạnh tranh thời gian phát sóng (**airtime contention**).
- Suy hao tín hiệu theo khoảng cách/vật cản.
- Nhiễu từ thiết bị khác và các mạng lân cận.
- Truyền lại frame ở lớp liên kết khi điều kiện cho phép.
- Chuyển kênh, thay modulation/rate và roaming.

Vì vậy, một máy có “link speed 866 Mbps” không có nghĩa **application goodput** sẽ đạt 866 Mbps: còn có overhead PHY/MAC, chia sẻ airtime, khả năng thiết bị, nhiễu và đường đi phía sau AP.

### Wireless loss không nhất thiết đi thẳng tới TCP

Một số mất frame trên Wi-Fi có thể được **phục hồi bằng retransmission ở lớp liên kết** trước khi TCP nhìn thấy loss. Đổi lại, các lần truyền lại đó có thể làm **delay và jitter tăng**.

Điều này là ví dụ điển hình của các tầng phối hợp: tầng dưới có thể che một phần lỗi khỏi tầng trên nhưng vẫn làm thay đổi hiệu năng quan sát được.

### Trường hợp mạng di động/vệ tinh

Những hệ thống này có thể có RTT, bandwidth variation và cơ chế scheduling/điều khiển vô tuyến khác Wi-Fi/Ethernet. Cấu trúc mạng gói vẫn hữu ích để suy luận, nhưng cần dùng **đặc tính link thực tế**, không lấy số liệu Wi-Fi làm đại diện mọi môi trường.

## 26. Từ URL tới trang web: một hành trình nhiều tầng

Giả sử người dùng nhập:

```text
https://www.example.org/catalog
```

Trình duyệt cần liên hệ một dịch vụ web. Chuỗi sau là **một đường đi đơn giản có thể xảy ra**, giả sử sử dụng HTTPS qua TCP/TLS. Trên trình duyệt/mạng thực tế, cache, proxy, service worker, CDN, DNS-over-HTTPS, HTTP/3 hoặc connection reuse có thể thay đổi thứ tự và cơ chế.

### Bước 1 — Phân tích URL

Trình duyệt nhận ra:

- **Scheme:** `https`.
- **Hostname:** `www.example.org`.
- **Path:** `/catalog`.
- **Port mặc định:** thường là `443` nếu URL không chỉ rõ port HTTPS khác.

Hostname không phải chính địa chỉ IP. Một hostname có thể có nhiều địa chỉ IPv4/IPv6; kết quả DNS có thể thay đổi theo thời điểm, vùng mạng, chính sách và cơ chế cân bằng tải.

### Bước 2 — Tìm thông tin DNS

Trình duyệt/hệ điều hành hoặc một DNS resolver nhận yêu cầu phân giải tên, có thể kiểm tra cache trước. Các bản ghi như **A** và **AAAA** có thể cung cấp địa chỉ IPv4 hoặc IPv6 phù hợp.

DNS là một **hệ thống ứng dụng phân tán**, không phải một nút trung tâm duy nhất bắt buộc phải được hỏi ở mọi request.

### Bước 3 — Chọn đường gửi IP packet

Máy gửi biết địa chỉ IP đích và đối chiếu với cấu hình route:

- Nếu địa chỉ thuộc phạm vi có thể tới trực tiếp trên link phù hợp, gửi tới neighbor thích hợp.
- Nếu không, sử dụng **gateway/next hop** do bảng định tuyến quyết định.

Để gửi frame trên Ethernet/Wi-Fi, máy có thể cần **ARP/NDP** để biết địa chỉ link của next hop.

### Bước 4 — Thiết lập transport/bảo mật

Với HTTPS qua TCP:

1. TCP thực hiện cơ chế thiết lập kết nối, chẳng hạn **three-way handshake** trong mô hình cổ điển.
2. TLS thương lượng/thiết lập phiên bảo mật, xác minh server identity theo chính sách/certificates và phiên bản giao thức.
3. Ứng dụng truyền yêu cầu HTTP qua kênh đã thiết lập.

Với **HTTP/3**, transport là **QUIC trên UDP**, tích hợp các chức năng tương ứng khác TCP + TLS truyền thống. Không nên mô tả “mọi HTTPS luôn chạy trên TCP”.

### Bước 5 — Các thiết bị chuyển tiếp từng chặng

```mermaid
sequenceDiagram
    participant B as Browser + OS
    participant G as Gateway
    participant R as Routers / ISP
    participant S as Web server/CDN
    B->>G: Frames chứa IP packets
    G->>R: IP packets qua link kế tiếp
    R->>S: Chuyển tiếp tới mạng đích
    S-->>R: Response packets
    R-->>G: Chuyển tiếp chiều về
    G-->>B: Frames tới host
```

Sơ đồ không thể hiện tất cả các bước DNS/TCP/TLS và không có nghĩa đường về phải trùng chính xác đường đi. Network path có thể **không đối xứng** và nhiều proxy có thể là endpoint của những kết nối riêng.

### Bước 6 — Nhận bytes và dựng trang

Tầng liên kết xử lý frame, IP định tuyến/giao tiếp với transport, TCP/QUIC xử lý trạng thái transport, TLS bảo vệ/ký nhận dữ liệu theo giao thức, HTTP parser giải nghĩa response, rồi trình duyệt dùng HTML/CSS/JS để dựng trang.

**Một request hiển thị một trang có thể phát sinh hàng chục/hàng trăm request khác** cho hình ảnh, CSS, script và dữ liệu API. Không phải trang web là một packet duy nhất.

### Khi nào “đã gửi xong”?

- Link layer: một frame đã được truyền trên một link.
- IP layer: một packet được forwarding theo next hop.
- Transport: các bytes/datagrams được giao theo mức bảo đảm.
- HTTP layer: response hợp lệ theo giao thức được nhận.
- Application: nội dung được xử lý đúng, trạng thái đã được cập nhật.

Mỗi tầng có một điều kiện thành công khác nhau; không nên lấy ACK của một tầng để suy ra **giao dịch nghiệp vụ đã thành công**.

## 27. Case study: tải một tệp lớn qua mạng gói

Giả sử một máy muốn tải **100 MB thập phân** dữ liệu từ server qua một đường có bottleneck lý tưởng **50 Mbps**, không có traffic khác.

### Bước 1 — Cận dưới theo kích thước payload

\[
B=100\times10^6\ \mathrm{byte}
=800\times10^6\ \mathrm{bit}.
\]

\[
T_{\min}\ge\frac{800\times10^6}{50\times10^6}
=16\ \mathrm{s}.
\]

**16 giây** chỉ là cận lý tưởng do bottleneck theo cách đếm payload; thực tế còn có overhead, kiểm soát tắc nghẽn, RTT, server, storage, bắt tay và các yếu tố khác.

### Bước 2 — File bị chia thành nhiều đơn vị truyền

Trong cấu hình TCP/IP giả định MSS tối đa khoảng 1460 byte, một tệp 100 MB sẽ cần **rất nhiều segment**, không phải một IP packet khổng lồ. Header và việc packet hóa tạo overhead.

Có thể ước lượng một cận số segment theo giả định mỗi segment chứa tối đa 1460 byte payload:

\[
N_{\min}=\left\lceil\frac{100\,000\,000}{1460}\right\rceil
=68\,494.
\]

Con số đó chỉ là **ước lượng lý tưởng** khi liên tục đóng đủ 1460 byte/segment. Các segment thực tế có thể nhỏ hơn do điều kiện kết nối, options, application write patterns và các cơ chế network stack.

### Bước 3 — Mất một số packet sẽ ra sao?

Với TCP, những bytes chưa được nhận/xác nhận đúng quy tắc có thể được phát hiện và truyền lại. Ứng dụng thấy **byte stream có thứ tự** khi TCP chuyển dữ liệu, nhưng thời gian hoàn tất tăng do mất packet và các phản ứng congestion control.

Không nên nói “mất 1% packet thì thời gian tải chỉ tăng đúng 1%”: tác động thực tế phụ thuộc RTT, cửa sổ gửi, mẫu loss và thuật toán khôi phục.

### Bước 4 — Bên nhận cần kiểm chứng nội dung

TCP checksum và cơ chế transport không tự thay thế **kiểm tra tính toàn vẹn của bản phát hành phần mềm**. Đối với file quan trọng, ứng dụng có thể kiểm tra hash/chữ ký theo nguồn đáng tin.

Nếu file được phát qua HTTPS, TLS giúp bảo vệ kênh với endpoint thích hợp; tuy vậy còn cần xác định **đúng nội dung dự kiến, phiên bản, quyền phát hành và chính sách cập nhật**.

### Bước 5 — Download thành công về mạng khác về lưu trữ

Nhận đủ bytes trong RAM **không đồng nghĩa đã ghi bền vững xuống đĩa**. Hệ điều hành, filesystem, bộ đệm và cơ chế đồng bộ hóa file có thể quyết định khi nào dữ liệu bền. Với trình tải file, cần phân biệt:

- Network transfer completed.
- File đã được ghi vào bộ đệm/hệ thống tệp.
- File đã được xác minh.
- File được công bố với tên cuối theo quy trình an toàn.

Đây là liên hệ giữa **mạng gói, hệ điều hành, biểu diễn dữ liệu và tính đúng chương trình**.

## 28. Case study: cuộc gọi video thời gian thực

Một cuộc gọi video khác tải tệp ở **mục tiêu tối ưu**.

### Điều người dùng cần

- Âm thanh đến gần đúng thời điểm đang nói.
- Hình ảnh ít giật và không đóng băng quá lâu.
- Chịu được packet loss ngắn hạn và biến động delay.
- Có thể giảm chất lượng/bitrate nếu đường truyền xấu.

Một gói âm thanh bị trễ vài giây có thể **không còn giá trị thực tế** dù cuối cùng vẫn đến đầy đủ. Ngược lại, trong tải file, trễ hơn nhưng nhận đủ byte có thể chấp nhận được.

### Jitter buffer

Ứng dụng thời gian thực có thể dùng **jitter buffer** để đệm một số đơn vị âm thanh/video, giảm biến động thời gian đến:

```text
Gói đến:     P1     P3  P2      P4
                \   |   /      /
Jitter buffer: giữ và sắp lịch phát phù hợp
                |
                v
Người nghe:  P1  P2  P3  P4   (nếu kịp deadline)
```

Nếu buffer quá nhỏ, packet hơi muộn dễ bị loại/giật. Nếu buffer quá lớn, **độ trễ hội thoại tăng**. Đây là một đánh đổi giữa latency và khả năng chống jitter.

### Mất gói, FEC và thích nghi bitrate

Một hệ thống có thể dùng:

- Packet loss concealment hoặc nội suy trong codec.
- **Forward Error Correction (FEC)** ở những mô hình phù hợp.
- Truyền lại có giới hạn khi còn kịp deadline.
- Điều chỉnh bitrate/độ phân giải/frame rate theo điều kiện mạng.
- Phân tách mức ưu tiên của các luồng nếu giao thức hỗ trợ.

Những cơ chế trên có chi phí băng thông, CPU hoặc chất lượng; không có một chính sách tối ưu cho mọi mạng.

### Vì sao Mbps cao vẫn có cuộc gọi tệ?

Nếu mạng có 200 Mbps nhưng RTT/jitter cao, packet loss hoặc bufferbloat, âm thanh/video có thể kém. Cần đo **latency, jitter, loss và bitrate thực nhận**, không chỉ bài speed test.

### Bảo mật đường truyền và quyền tham gia

Một cuộc gọi an toàn cần phân biệt:

- Bảo vệ dữ liệu khi truyền giữa các endpoint/relay.
- Xác thực người tham gia.
- Quyền vào phòng, ghi âm/chia sẻ.
- Chính sách lưu lại dữ liệu.

Đường truyền được mã hóa không tự đảm bảo người lạ không vào phòng nếu logic phân quyền của ứng dụng sai.

## 29. Case study: cảm biến IoT gửi dữ liệu định kỳ

Một cảm biến nhiệt độ chỉ có vài byte payload mỗi phút. Tưởng như mạng rất nhẹ, nhưng overhead và khả năng mất kết nối có thể trở thành vấn đề chính.

### Thông điệp nhỏ, metadata tương đối lớn

Giả sử payload ứng dụng chỉ 12 byte. Nếu gửi bằng một datagram trên các tầng mạng có tổng overhead vài chục byte hoặc nhiều hơn tùy stack, **tỷ lệ overhead/payload** có thể khá lớn.

Không nên gán một số byte overhead chung cho mọi IoT network: thiết bị có thể dùng IPv6, UDP, CoAP, MQTT/TCP, radio link chuyên biệt, 6LoWPAN hoặc gateway dịch giao thức.

### Mất một phép đo có sao không?

Tùy bài toán:

- Theo dõi nhiệt độ môi trường: mất một bản ghi giữa hàng nghìn bản có thể chấp nhận.
- Báo động cháy: mất một thông điệp quan trọng có thể không chấp nhận.
- Điều khiển thiết bị vật lý: trùng lệnh “bật bơm” hoặc “chuyển tiền” có thể gây hậu quả.

Vì vậy, không chọn TCP/UDP chỉ từ kích thước payload. Cần nêu **mức bảo đảm, deadline, quyền truy cập, năng lượng và xử lý mất mạng**.

### Dùng sequence number và timestamp

Một message ứng dụng có thể gồm:

```json
{
  "sensor_id": "S-17",
  "sequence": 1042,
  "timestamp": "2026-01-01T00:00:00Z",
  "temperature_c": 23.5
}
```

Sequence number và timestamp có thể hỗ trợ phát hiện **gói lặp, gói thiếu hoặc dữ liệu đến trễ**, nhưng không tự chứng minh nội dung đáng tin hay đồng hồ cảm biến chính xác. Nên kết hợp **xác thực thiết bị, chống replay và kiểm tra miền giá trị** khi dữ liệu có ảnh hưởng điều khiển.

### Gateway có thể là nút xử lý ứng dụng

Một gateway IoT có thể không chỉ chuyển IP packet; nó có thể **dịch giao thức, đệm dữ liệu, xác thực và tổng hợp kết quả**. Vì vậy trong sơ đồ mạng, cần biết nút trung gian hoạt động ở tầng nào trước khi kết luận nó “chỉ là router”.

## 30. Socket: ứng dụng nhìn thấy mạng qua giao diện của hệ điều hành

Chương trình ứng dụng thông thường không điều khiển từng bit trên Ethernet bằng mã Python hoặc JavaScript. Nó dùng **socket API** hoặc thư viện cấp cao, và hệ điều hành/runtime phối hợp xử lý những tầng thấp hơn.

### TCP socket là byte stream

Giả sử một ứng dụng muốn gửi các message JSON. Nếu chỉ gọi:

```python
sock.sendall(b'{"id": 1}')
sock.sendall(b'{"id": 2}')
```

phía nhận **không được giả định**:

```python
first = sock.recv(4096)   # Không bảo đảm chỉ nhận JSON thứ nhất!
second = sock.recv(4096)  # Không bảo đảm chỉ nhận JSON thứ hai!
```

Vì TCP là luồng byte, kết quả có thể bị chia nhỏ hoặc gộp. Muốn nhận **từng message**, phải xây dựng một quy tắc **framing**.

### Ví dụ framing bằng tiền tố độ dài

Một giao thức đơn giản gửi **4 byte big-endian chỉ độ dài** rồi gửi payload:

```text
+---------------------------+-----------------------------+
| Length (4 bytes, network) | Payload (length bytes)      |
+---------------------------+-----------------------------+
```

```python
import socket
import struct

MAX_MESSAGE = 1024 * 1024  # 1 MiB; giới hạn minh họa.


def send_message(sock: socket.socket, payload: bytes) -> None:
    if len(payload) > MAX_MESSAGE:
        raise ValueError("Thông điệp quá lớn")
    sock.sendall(struct.pack("!I", len(payload)) + payload)


def read_exact(sock: socket.socket, count: int) -> bytes:
    chunks = []
    remaining = count
    while remaining:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("Kết nối kết thúc khi đang nhận")
        chunks.append(part)
        remaining -= len(part)
    return b"".join(chunks)


def receive_message(sock: socket.socket) -> bytes:
    (length,) = struct.unpack("!I", read_exact(sock, 4))
    if length > MAX_MESSAGE:
        raise ValueError("Thông điệp vượt giới hạn")
    return read_exact(sock, length)
```

Các hàm trên được sử dụng với một **TCP socket đã kết nối** và giả định peer nói cùng giao thức. Chúng minh họa ranh giới message; hệ thống sản xuất còn cần **timeout, xử lý lỗi mạng, đóng tài nguyên, xác thực/ủy quyền, mã hóa khi cần và chính sách chống cạn bộ nhớ**.

### Giới hạn của `sendall`

`sendall` cố gửi toàn bộ buffer theo hợp đồng thư viện khi kết nối hoạt động, nhưng thành công **không khẳng định bên nhận đã parse payload hoặc commit thao tác nghiệp vụ**. Lỗi xảy ra giữa chừng có thể khiến bên gửi không biết chính xác bao nhiêu byte đã được peer xử lý.

### UDP socket giữ ranh giới datagram

Một ví dụ minh họa API UDP:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2.0)
    sock.sendto(b"temperature=23.5", ("127.0.0.1", 9999))
```

Đoạn mã dùng **địa chỉ loopback** `127.0.0.1`; nếu không có tiến trình lắng nghe, ứng dụng vẫn có thể gửi datagram qua stack cục bộ nhưng không chứng minh peer đã nhận. Với UDP, bên nhận gọi `recvfrom` để lấy datagram, cần cấp buffer đủ lớn hoặc hiểu quy tắc truncation của nền tảng.

**UDP không tự phát lại khi mất dữ liệu**. Nếu muốn xác nhận, ứng dụng phải dùng protocol phù hợp hoặc chọn transport khác.

### Loopback không chứng minh một mạng vật lý đang tốt

Kiểm thử `127.0.0.1` hữu ích để kiểm tra socket, logic server/client trên một máy, nhưng dữ liệu không phải đi qua Wi-Fi AP, cáp ISP hay router ngoài. Muốn kiểm tra chất lượng mạng thực tế, cần đo **qua chính những link và thiết bị liên quan**.

## 31. Quan sát và chẩn đoán mạng theo từng tầng

Khi một trang web không mở được, có nhiều nguyên nhân. Thay vì đổi ngẫu nhiên router, DNS và ứng dụng, hãy xác định **điểm đầu tiên bị lỗi trong chuỗi phụ thuộc**.

### Bước 1 — Link và interface

Kiểm tra:

- Interface có đang bật/kết nối không?
- Wi-Fi có kết nối đúng mạng và chất lượng tín hiệu phù hợp không?
- Cáp Ethernet có hoạt động và link negotiation đúng không?
- Có nhận địa chỉ IP/gateway/DNS theo cấu hình dự kiến không?

Một link ở trạng thái connected không chứng minh bạn đã có quyền Internet; mạng có thể cần captive portal, xác thực bổ sung hoặc chính sách.

### Bước 2 — Địa chỉ IP và định tuyến

Quan sát cấu hình IP/subnet/gateway và xem có route tới đích.

Ví dụ lệnh **tham khảo** theo hệ điều hành (không thực hiện trong bài):

```bash
# Trên nhiều hệ Linux:
ip address
ip route

# Một số công cụ phổ biến ở nhiều môi trường:
ping -c 4 192.0.2.1
traceroute 198.51.100.8
```

Các IP là địa chỉ **dành cho tài liệu**; lệnh ping/traceroute với địa chỉ ấy chỉ là ví dụ cú pháp, không kỳ vọng có host thật phản hồi. Các tùy chọn và công cụ khác nhau giữa Linux, macOS và Windows.

### Bước 3 — DNS

Kiểm tra tên có được phân giải thành dữ liệu phù hợp:

```bash
nslookup www.example.org
```

Nếu DNS thất bại, đó là một **giả thuyết** cần điều tra; không tự kết luận máy chủ web đã ngừng hoạt động. Có thể DNS resolver/đường truy cập DNS bị lỗi, cache sai hoặc tên không tồn tại.

### Bước 4 — Giao thức dịch vụ

```bash
curl -I https://www.example.org/
```

Lời gọi minh họa kiểm tra một yêu cầu HTTP HEAD, nhưng ứng dụng thật có thể không hỗ trợ HEAD hoặc trả kết quả khác GET. Khi phân tích cần xem lỗi **DNS, TCP/QUIC, TLS, HTTP status và ứng dụng** thay vì chỉ nhìn một dòng “failed”.

### Bước 5 — Phân tách các kiểu sự cố

| Dấu hiệu | Tầng hoặc nguyên nhân đáng điều tra |
| --- | --- |
| Không có link Wi-Fi/Ethernet | Vật lý/link, quyền tham gia mạng |
| Có link nhưng thiếu địa chỉ/gateway | DHCP/cấu hình IP, policy |
| IP đích tới được nhưng hostname không phân giải | DNS/resolver |
| DNS hoạt động nhưng TCP connection từ chối | Endpoint/service, firewall, port |
| TCP được, TLS handshake thất bại | Chứng chỉ, thời gian, policy TLS, proxy |
| HTTP trả `403` | Phân quyền ứng dụng hoặc policy proxy |
| HTTP trả `500` | Server/application/back-end |
| Tốc độ tốt nhưng game lag | RTT, jitter, loss, buffering |
| Tải file lớn kẹt nhưng gói nhỏ đi được | MTU/PMTUD, congestion, thiết bị, timeout hoặc nguyên nhân khác |

### Ping không là phép kiểm chứng toàn diện

**Ping** thường dùng ICMP Echo/Reply và đo RTT nếu có phản hồi. Nhưng firewall hoặc host có thể chặn/giới hạn ICMP trong khi TCP/HTTPS vẫn hoạt động. Ngược lại, ping thành công không có nghĩa application server hoặc database đang khỏe.

**Traceroute/tracert** giúp quan sát những bước trên đường bằng giới hạn TTL/Hop Limit và phản hồi điều khiển theo cơ chế, nhưng những router có thể không trả lời, có thể giới hạn rate, và phép đo không chắc phản ánh đường dữ liệu ứng dụng ở mọi thời điểm.

### Công cụ packet capture

Wireshark hoặc tcpdump có thể giúp quan sát những frame/packet mà interface thấy, theo quyền và chính sách sử dụng. Khi xem capture, cần phân biệt:

- Packet trên link nào, interface nào?
- Địa chỉ MAC theo chặng và IP theo path.
- TCP retransmission, handshake, RTT, cờ kết nối.
- Những dữ liệu đã được mã hóa bằng TLS, không thể đọc nội dung plaintext nếu không có quyền/khả năng giải mã phù hợp.

Không thu thập traffic của người khác nếu không được phép. Capture có thể chứa **cookie, token, địa chỉ, metadata cá nhân và dữ liệu nhạy cảm**, nên cần xử lý như dữ liệu vận hành có bảo vệ.

## 32. NAT, firewall và các thiết bị có trạng thái

Trong các ví dụ đơn giản, IP source/destination có thể giữ nguyên từ máy gửi tới máy nhận. Trong mạng thực, **Network Address Translation (NAT)** hoặc một số proxy có thể thay đổi địa chỉ, port hoặc đường kết nối theo chính sách.

### NAT IPv4 phổ biến

Một mạng gia đình có thể dùng địa chỉ riêng:

```text
Laptop:        192.168.1.20:53000
Router NAT:    Public_IP:62000
Web server:    198.51.100.8:443
```

Router duy trì trạng thái ánh xạ và có thể chuyển:

```text
Source 192.168.1.20:53000
      -> Public_IP:62000
```

Đây là ví dụ đơn giản của **NAPT/PAT**. IP public trong sơ đồ là placeholder; không phải mọi NAT đều dịch port và không phải mọi mạng đều phải dùng NAT.

### NAT không phải cơ chế bảo mật đầy đủ

NAT làm thay đổi tính nhìn thấy/địa chỉ kết nối trong một số tình huống, nhưng nó **không thay thế firewall policy, xác thực hay phân quyền ứng dụng**. Một router NAT vẫn có thể cho phép/đưa traffic theo cấu hình, còn một ứng dụng có lỗi phân quyền vẫn có thể làm lộ dữ liệu qua kết nối hợp lệ.

### Firewall lọc traffic theo chính sách

Một firewall có thể áp quy tắc dựa trên địa chỉ, port, giao thức, trạng thái kết nối, ứng dụng hoặc thông tin khác tùy sản phẩm/cấu hình.

```text
Allow:  client -> web service TCP/443
Deny:   Internet -> database TCP/5432
Allow:  application -> database TCP/5432
```

Đó chỉ là minh họa chính sách; mạng thật cần xác định **network namespace, IP/port và hướng traffic** cho chính xác.

### Stateful inspection

Một firewall có thể theo dõi trạng thái kết nối/flow để cho phép traffic phản hồi tương ứng. Vì vậy **không thể hiểu toàn bộ hành vi của firewall chỉ từ một rule “allow inbound”** mà bỏ qua state và các thứ tự/quy tắc xử lý khác.

### Proxy và CDN thay đổi ranh giới kết nối

Khi dùng reverse proxy/CDN, client có thể thiết lập TCP/TLS/QUIC với proxy, trong khi proxy tạo một kết nối **riêng** tới origin server. Lúc đó:

- Đường đi và IP mà origin thấy có thể khác IP client.
- Một số header ứng dụng mang thông tin chuyển tiếp nhưng phải được **xác minh từ proxy tin cậy**, không tin mọi header do client gửi.
- Log, TLS termination và chính sách truy cập nằm ở nhiều điểm khác nhau.

Từ “máy chủ đích” trong một sơ đồ đơn giản có thể thực ra chỉ **điểm đến của một chặng ứng dụng**, không nhất thiết là process xử lý dữ liệu cuối cùng.

## 33. Những ngộ nhận thường gặp về mạng và truyền gói

### “Internet là một dây cáp khổng lồ nối mọi máy”

Không. Internet là **các mạng liên kết**, có nhiều loại link, router và chính sách điều khiển. Giữa hai host có thể đi qua nhiều nhà mạng và điểm trung gian.

### “Một node mạng luôn là một máy tính cá nhân”

Không. Node có thể là router, switch, AP, server, cảm biến hoặc thiết bị/gateway logic khác.

### “Một link luôn là cáp đồng nối trực tiếp”

Không. Link có thể dùng sợi quang, sóng vô tuyến, kết nối ảo hoặc một hạ tầng truyền mà sơ đồ đang trừu tượng hóa.

### “Switch và router chỉ khác số lượng cổng”

Không. Chức năng forwarding lớp liên kết thường dựa trên **MAC/VLAN**, còn routing IP dựa trên **IP destination và forwarding state**. Một thiết bị có thể tích hợp cả hai.

### “IP address và MAC address là cùng một địa chỉ”

Không. Chúng thuộc những tầng và phạm vi sử dụng khác nhau. Khi IP packet đi qua router, **frame/MAC trên mỗi link có thể thay đổi**.

### “TCP port là lỗ cắm dây trên switch”

Không. TCP/UDP port là một định danh **giao thức vận chuyển**; physical switch port là giao diện thiết bị.

### “Mạng chỉ cần địa chỉ IP đích là đủ để gửi frame”

Không phải trong mọi tình huống. Trên Ethernet IPv4/IPv6 thường cần biết **địa chỉ link next hop** thông qua ARP/ND hoặc thông tin tương đương.

### “ARP tìm MAC của server bên kia Internet”

Thông thường không. Khi đích nằm ngoài local link, host tìm MAC của **default gateway/next hop** trên link hiện tại.

### “Mỗi packet mang toàn bộ danh sách router sẽ đi qua”

Không trong mô hình IP forwarding hop-by-hop thông thường. Mỗi router chọn next hop dựa trên bảng và chính sách của chính nó.

### “Header Ethernet giữ nguyên từ client tới server ở xa”

Không. Frame của mỗi link có định dạng và địa chỉ theo **chặng hiện tại**, thường được tháo và đóng lại khi qua router.

### “IP packet luôn giữ nguyên từng byte”

Không. Các trường như **TTL/Hop Limit** thay đổi theo quá trình routing; NAT, tunnel hoặc fragmentation có thể thay đổi thêm cấu trúc trong những trường hợp cụ thể.

### “Gói có TTL = 64 nghĩa là tồn tại 64 giây”

Không. TTL trong IPv4 được sử dụng như cơ chế giới hạn số chặng theo cách forwarding hiện đại, không phải đồng hồ tồn tại chính xác tính bằng giây.

### “Đóng gói chỉ thêm đúng một header”

Không. Dữ liệu có thể đi qua nhiều tầng, mỗi tầng thêm header/trailer hoặc cơ chế framing riêng.

### “Một lời gọi `send` luôn tương ứng một packet”

Không, đặc biệt với TCP byte stream. Network stack có thể chia/gộp dữ liệu, segmentation/offload và buffering.

### “Mỗi `recv` trả đúng một message TCP”

Không. TCP không giữ message boundary. Ứng dụng cần framing như length prefix hoặc delimiter theo giao thức.

### “UDP luôn nhanh hơn TCP và luôn không an toàn”

Không. Khả năng/hiệu năng phụ thuộc tải và stack; tính bảo mật phụ thuộc giao thức/app trên UDP như QUIC với cơ chế bảo mật phù hợp, không chỉ chữ UDP.

### “IP bảo đảm mọi packet đến đúng thứ tự”

Không. IP best-effort không cung cấp cam kết ấy. TCP hoặc giao thức tầng trên có thể khôi phục byte stream theo thứ tự.

### “Một TCP ACK nghĩa là đơn hàng đã được lưu thành công”

Không. ACK transport liên quan tới dữ liệu ở transport layer, không phải **transaction nghiệp vụ**. Cần response/idempotency và cơ chế giao dịch phù hợp.

### “Tăng bandwidth sẽ luôn giảm ping”

Không. Nâng tốc độ link có thể giảm serialization/queue ở bottleneck nhưng **không xóa propagation delay, routing delay hoặc độ trễ server**.

### “Mbps và MB/s là cùng đơn vị”

Không. Bit và byte khác nhau hệ số 8. `80 Mbps` lý tưởng bằng `10 MB/s` thập phân trước overhead.

### “Một link 1 Gbps chắc chắn tải file qua Internet ở 1 Gbps”

Không. Đường nhiều link bị giới hạn bởi bottleneck và các yếu tố server, transport, policy, storage, congestion.

### “Mất gói luôn do cáp bị hỏng”

Không. Packet có thể bị drop do hàng đợi đầy, chính sách, routing, firewall, radio error hoặc thiết bị quá tải.

### “Buffer càng lớn thì mạng càng nhanh và mượt”

Không. Queue dài có thể gây **bufferbloat**, tăng RTT/jitter đáng kể ngay khi throughput cao.

### “Nếu ping được thì HTTPS chắc chắn hoạt động”

Không. ICMP Echo thành công không chứng minh DNS, TCP/QUIC, TLS, HTTP hoặc quyền ứng dụng đúng.

### “Ping thất bại chứng minh host chết”

Không. ICMP có thể bị chặn/rate-limit, trong khi service khác vẫn chạy.

### “Traceroute hiện đầy đủ mọi router trên đường”

Không chắc. Router có thể không phản hồi hoặc phản hồi từ interface khác; ECMP, policy, rate limiting và thay đổi đường làm kết quả khác packet ứng dụng.

### “Wi-Fi hiện 866 Mbps nghĩa là ứng dụng nhận 866 Mbps”

Không. Airtime, tín hiệu, retransmission, overhead và bottleneck upstream có thể làm goodput thấp hơn nhiều.

### “VLAN hoặc NAT tự bảo vệ mọi dữ liệu”

Không. Chúng giúp phân chia/phân phối traffic theo cơ chế nhưng không thay cho firewall policy, bảo mật truyền và phân quyền ứng dụng.

### “Checksum Ethernet có thể ngăn người tấn công sửa gói”

Không. CRC/FCS giúp phát hiện một số lỗi bit vô tình; xác thực mật mã cần cơ chế khác.

### “HTTPS giấu toàn bộ metadata mạng”

Không. Bảo mật dữ liệu ứng dụng không tự giấu mọi thông tin IP, kích thước, timing, endpoint hoặc những thông tin khác tùy giao thức và cấu hình.

### “Ứng dụng đã nhận JSON thì dữ liệu chắc chắn đúng”

Không. JSON hợp lệ mới là **đúng cú pháp**, không chứng minh schema, quyền người dùng, tính mới, số liệu hợp lệ hoặc giao dịch đã commit.

### “Cùng một domain luôn trả một IP duy nhất”

Không. DNS có nhiều record, load balancing, chính sách theo vùng, cache và vòng đời; địa chỉ có thể thay đổi.

### “Router hoạt động như một server HTTP luôn đọc payload”

Không bắt buộc. Router IP thông thường chuyển tiếp theo header/forwarding state. Proxy, firewall lớp ứng dụng hoặc middlebox mới có thể xử lý thêm các tầng.

### “Một snapshot packet capture chứng minh nguyên nhân duy nhất”

Không. Capture ở một interface chỉ nhìn thấy traffic tại **điểm đo**, chịu tác động offload, filtering và thời điểm. Cần kết hợp log/metrics và dữ liệu ở những điểm phù hợp.

## 34. Bài tập thực hành

Hãy dự đoán kết quả trước khi đọc đáp án. Với những câu hỏi có công thức, ghi rõ **đơn vị** và **giả định**. Với bài thiết kế, nêu ranh giới giữa mạng, hệ điều hành và ứng dụng.

**Bài 1 — Mô hình mạng.** Một laptop, một điện thoại, một switch, một Wi-Fi AP, một router và một máy chủ cùng tham gia một hệ thống. Hãy xác định các node đầu cuối, node trung gian và giải thích vì sao AP/router có thể cùng nằm trong một thiết bị.

**Bài 2 — Link.** Một link cáp quang dài có bandwidth cao; một link Wi-Fi ngắn có throughput thấp. Có thể kết luận link cáp quang có latency thấp hơn không? Nêu ít nhất ba yếu tố liên quan.

**Bài 3 — Đồ thị.** Cho mạng A–B–C và A–D–C, mỗi cạnh được coi có chi phí 1. Có bao nhiêu đường hai hop từ A đến C? BFS tối thiểu hóa đại lượng nào?

**Bài 4 — Packet.** Trong một ví dụ HTTP trên TCP/IP/Ethernet, hãy đặt tên đơn vị dữ liệu ở tầng HTTP, TCP, IP và Ethernet. Header nào thường mang địa chỉ MAC?

**Bài 5 — Encapsulation.** Vì sao HTTP request không cần tự chứa quy tắc tín hiệu điện của Ethernet? Khi packet tới máy nhận, các tầng phối hợp thế nào để đưa dữ liệu lên HTTP parser?

**Bài 6 — Địa chỉ.** Phân biệt MAC, IP, TCP/UDP port và hostname theo phạm vi sử dụng. Số TCP port `443` có nghĩa router có 443 cổng vật lý không?

**Bài 7 — Chặng truyền.** Laptop A gửi IP packet cho server B khác mạng qua router R. Trên Ethernet link A→R, frame có destination MAC của R hay B? Trong giả định không có NAT, IP destination của packet là gì?

**Bài 8 — TTL.** IPv4 packet có TTL ban đầu 3. Nó đã qua hai router chuyển tiếp bình thường. Khi router thứ ba xem packet, điều gì có thể xảy ra với TTL và khả năng chuyển tiếp tiếp?

**Bài 9 — Switch học MAC.** Switch nhận frame có source MAC X từ port 4. Nó có thể học điều gì? Khi destination MAC chưa biết, switch Ethernet thường làm gì theo phạm vi VLAN?

**Bài 10 — VLAN.** Hai host ở VLAN 10 và VLAN 20 cùng cắm vào một switch hỗ trợ VLAN. Chúng có tự nhận Ethernet broadcast của nhau không? Muốn giao tiếp IP giữa hai VLAN thường cần cơ chế gì?

**Bài 11 — Longest-prefix match.** Bảng định tuyến có `0.0.0.0/0`, `10.0.0.0/8`, `10.12.0.0/16`, `10.12.5.0/24`. Đích `10.12.5.7` nên khớp tiền tố nào theo quy tắc này?

**Bài 12 — Đường có trọng số.** Với các cạnh A–B=2, B–D=4, A–C=3, C–D=2, B–C=1, tính chi phí thấp nhất từ A đến D. Có bao nhiêu đường tối ưu trong ví dụ?

**Bài 13 — ARP.** Host IPv4 muốn gửi packet tới địa chỉ Internet nằm ngoài LAN. Nó cần tìm địa chỉ MAC của host xa hay địa chỉ MAC next hop trong LAN? Vì sao?

**Bài 14 — IPv6 neighbor.** IPv6 dùng cơ chế thông thường nào cho neighbor discovery thay vì ARP IPv4? Nó liên quan tới ICMPv6 như thế nào?

**Bài 15 — MSS.** Giả sử IP MTU 1500 byte, IPv4 header 20 byte, TCP header 20 byte, không options. TCP payload tối đa trong packet theo kích thước bằng bao nhiêu byte?

**Bài 16 — Segmentation và fragmentation.** Khi ứng dụng viết 20 KB lên TCP socket, có cần tạo một IPv4 packet 20 KB không? Phân biệt TCP segmentation với IP fragmentation.

**Bài 17 — Transmission delay.** Một packet dài 1.000 byte được gửi qua link 8 Mbps. Theo `L/R` và bỏ qua overhead khác, thời gian serialization là bao nhiêu ms?

**Bài 18 — Propagation delay.** Một đường cáp có chiều dài đường tín hiệu 2.000 km, tốc độ truyền tín hiệu hiệu dụng `2\times10^8` m/s. Propagation delay một chiều bằng bao nhiêu ms?

**Bài 19 — Tổng delay.** Trên một hop, giả sử processing 0,2 ms, queueing 2 ms, transmission 1 ms và propagation 5 ms. Độ trễ nút theo mô hình cộng là bao nhiêu?

**Bài 20 — Mbps và MB.** Một link có capacity lý tưởng 25 Mbps. Bỏ qua mọi overhead và chờ, gửi 50 MB thập phân cần ít nhất bao nhiêu giây?

**Bài 21 — Bottleneck.** Đường A→B→C→D có link rate lần lượt 100 Mbps, 10 Mbps, 40 Mbps. Thông lượng ổn định lý tưởng của một luồng qua cả ba link không thể vượt bao nhiêu?

**Bài 22 — Goodput.** Trong 10 giây, interface ghi nhận truyền 100 MB thập phân, còn ứng dụng nhận được 70 MB dữ liệu mới hữu ích. Throughput giao diện và application goodput lần lượt bao nhiêu Mbps?

**Bài 23 — Jitter.** Hai đường mạng đều có RTT trung bình 30 ms. Đường X dao động 29–31 ms; đường Y dao động 10–80 ms. Ứng dụng thoại có thể thích đường nào hơn, và vì sao trung bình không đủ?

**Bài 24 — Bufferbloat.** Người dùng tải file ở tốc độ cao, cùng lúc video call có độ trễ lớn và audio bị giật. Vì sao buffer quá lớn tại bottleneck có thể là một nguyên nhân dù speed test Mbps cao?

**Bài 25 — TCP và UDP.** Một ứng dụng cần nhận đầy đủ byte của file; một ứng dụng khác cần cập nhật vị trí đối tượng liên tục và có thể bỏ dữ liệu trễ. So sánh yêu cầu, không chỉ trả lời đơn giản “TCP tốt, UDP xấu”.

**Bài 26 — Message framing.** Ứng dụng gửi hai chuỗi `ABC` và `DEF` bằng hai lần `sendall` trên TCP. Có thể phía nhận nhận một lần `recv` thành `ABCDEF` không? Nêu hai cách xác định ranh giới message.

**Bài 27 — Flow control.** Bộ đệm bên nhận sắp đầy trong khi đường mạng trung gian chưa nghẽn. Đây chủ yếu là vấn đề flow control hay congestion control? TCP có cơ chế nào hỗ trợ?

**Bài 28 — Congestion control.** Một router bị quá tải và drop packet dù server nhận còn nhiều RAM. Đây là vấn đề chính của flow control hay congestion control?

**Bài 29 — BDP.** Một đường có bottleneck 40 Mbps, RTT 50 ms. Tính bandwidth-delay product dưới dạng Mbit và MB thập phân.

**Bài 30 — Checksum/TLS.** Một frame Ethernet vượt qua kiểm tra CRC. Có thể kết luận packet không bị một đối thủ cố ý sửa trong một quá trình khác không? TLS có giải quyết cùng vấn đề theo cách tương đương CRC không?

**Bài 31 — Broadcast/multicast/anycast.** Mỗi trường hợp tương ứng loại nào: (a) một Ethernet frame tới mọi thiết bị của miền broadcast; (b) một luồng tới nhóm host đã tham gia; (c) các node DNS dùng cùng IP và routing chọn một node để xử lý?

**Bài 32 — DNS và HTTPS.** Người dùng nhập `https://www.example.org`. Hãy mô tả tối thiểu năm bước logic từ phân giải hostname tới trang hiển thị và phân biệt mô hình HTTPS TCP/TLS với HTTP/3.

**Bài 33 — Ping/traceroute.** Ping tới một host không có hồi đáp, nhưng HTTPS tới nó vẫn hoạt động. Có mâu thuẫn không? Traceroute có bảo đảm hiển thị mọi router theo đường của HTTPS không?

**Bài 34 — NAT và firewall.** Một máy nội bộ có IP riêng truy cập web qua router NAT. Những thông tin nào có thể được viết lại? NAT có tự thay thế kiểm tra quyền người dùng ứng dụng không?

**Bài 35 — Thiết kế giám sát.** Một API có latency p99 cao, nhưng ping tới server tương đối ổn định. Bạn cần đo thêm những gì để phân biệt vấn đề network queueing, DNS/TLS, database và server CPU?

**Bài 36 — Bài toán tổng hợp.** Thiết kế mô hình truyền một lệnh “tạo đơn hàng” qua HTTP. Nêu các node/link, các tầng giao thức, hai kiểu lỗi mạng có thể gặp, và giải pháp tránh tạo đơn trùng nếu response bị mất sau khi database đã commit.

### Gợi ý mở rộng

Nếu muốn tự kiểm chứng bằng một mạng thực do mình sở hữu, hãy so sánh **ping tới gateway nội bộ**, **ping tới một host xa**, và **thời gian ứng dụng truy cập HTTPS** trong các giai đoạn có tải/không tải. Ghi lại tình huống và điểm đo; tránh suy từ một packet hay một lần chạy rằng đã biết toàn bộ đường đi. Chỉ thực hiện phép đo trên mạng/hệ thống mà bạn có quyền sử dụng, và bảo vệ dữ liệu capture.

## 35. Đáp án và giải thích

### Bài 1 — Xác định nút

Laptop, điện thoại và máy chủ thường là **end hosts** trong mô hình. Switch, AP và router là **nút trung gian**. Một thiết bị gia đình có thể tích hợp switch, Wi-Fi radio/AP, IP router và dịch vụ khác, nên một hộp vật lý đảm nhiệm nhiều vai trò logic.

### Bài 2 — Link và latency

**Không thể kết luận** chỉ từ bandwidth. Cần xét khoảng cách và tốc độ lan truyền (`d/v`), queueing, contention, xử lý thiết bị, retransmissions và đường đi thực tế. Một link quang dài có serialization delay nhỏ nhưng propagation delay lớn; Wi-Fi gần có propagation rất nhỏ nhưng queue/jitter có thể lớn.

### Bài 3 — BFS

Hai đường hai hop: **A→B→C** và **A→D→C**. Khi mọi cạnh bằng nhau, BFS tìm đường có **số cạnh nhỏ nhất**, không đo chất lượng link thật.

### Bài 4 — Tên đơn vị dữ liệu

HTTP dùng message/request/response, TCP dùng **segment**, IP dùng **packet/datagram**, Ethernet dùng **frame**. MAC source/destination thông thường nằm trong **Ethernet header** ở link tương ứng.

### Bài 5 — Đóng/tháo gói

HTTP định nghĩa giao thức ứng dụng; TCP/UDP, IP, link và physical xử lý các trách nhiệm vận chuyển/tín hiệu. Bên gửi đóng gói qua các tầng, thiết bị chuyển tiếp xử lý những header cần thiết, bên nhận tháo những phần tương ứng và đưa bytes/stream tới HTTP parser. **Không có tầng đơn lẻ giải quyết toàn bộ yêu cầu.**

### Bài 6 — Địa chỉ

MAC định danh theo link, IP giúp định tuyến giữa mạng, port TCP/UDP định danh endpoint transport, còn hostname là tên được phân giải qua DNS/cơ chế thích hợp. **TCP port 443 không phải số cổng vật lý trên switch**.

### Bài 7 — Frame và IP

Trên link từ A tới R, frame thường có **MAC destination của interface router next hop R**. Trong mô hình không NAT/tunnel hoặc xử lý đặc biệt, **IP destination vẫn là IP của server B** qua các router.

### Bài 8 — TTL

Sau hai router, TTL từ 3 xuống 1 theo mô hình. Router thứ ba không thể chuyển tiếp thêm theo quy tắc TTL; nó sẽ **hủy packet** khi xử lý TTL không đủ để forwarding và có thể tạo phản hồi ICMP phù hợp. TTL không phải số giây sống chính xác.

### Bài 9 — MAC learning/flooding

Switch có thể học **MAC X → port 4** trong VLAN phù hợp từ địa chỉ nguồn. Với destination unknown unicast, nhiều switch Ethernet flood ra các port thích hợp thuộc VLAN (trừ port nhận), theo policy và trạng thái forwarding.

### Bài 10 — VLAN

Hai VLAN không tự nhận **cùng một Ethernet broadcast domain**. Để host giao tiếp IP qua các VLAN, thường cần **inter-VLAN routing** trên router/L3 switch và cấu hình chính sách phù hợp.

### Bài 11 — Longest prefix

`10.12.5.7` khớp cả bốn entry đã nêu, nhưng cụ thể nhất là **`10.12.5.0/24`**. Quy tắc chọn theo số bit tiền tố khớp dài nhất trước khi xét các quy tắc bổ sung.

### Bài 12 — Đường ngắn nhất

`A→B→D` có chi phí 6, `A→C→D` có chi phí 5, và `A→B→C→D` có chi phí 5. Do đó chi phí tối thiểu **5**, với **hai đường tối ưu** trong các đường hợp lệ của đồ thị minh họa.

### Bài 13 — ARP tới next hop

Nếu đích ở ngoài local subnet/link theo định tuyến, host thường cần **MAC của default gateway/next hop** trên link hiện tại. Router sau đó xử lý chặng tiếp theo. ARP thông thường không hỏi trực tiếp MAC server ở xa trên Internet.

### Bài 14 — IPv6 Neighbor Discovery

IPv6 dùng **Neighbor Discovery Protocol** với các thông điệp **ICMPv6** thích hợp, không dùng ARP IPv4 theo cơ chế thường. NDP còn liên quan tới router discovery và các chức năng neighbor khác.

### Bài 15 — MSS

\[
1500-20-20=\boxed{1460\ \mathrm{byte}}.
\]

Kết quả phụ thuộc giả định **IPv4/TCP không options**, IP MTU là 1500 và không có overhead tunnel ảnh hưởng giới hạn.

### Bài 16 — Segment và fragment

Không cần tạo một IP packet 20 KB. TCP có thể chia byte stream thành **nhiều segment** phù hợp MSS/path; mỗi segment thường đặt trong packet IP. **Fragmentation** ở IP là cơ chế phân mảnh một datagram IP theo quy tắc riêng, khác segmentation của TCP.

### Bài 17 — Transmission delay

\[
L=1000\times8=8000\ \mathrm{bit},\qquad
d_{\mathrm{tx}}=\frac{8000}{8\,000\,000}
=0.001\ \mathrm{s}=\boxed{1\ \mathrm{ms}}.
\]

Chưa tính các byte header/trailer khác trên dây.

### Bài 18 — Propagation delay

\[
d=\frac{2\,000\,000}{2\times10^8}
=0.01\ \mathrm{s}=\boxed{10\ \mathrm{ms}}.
\]

Đây là độ trễ lan truyền **một chiều trên quãng đường 2.000 km đã giả định**, chưa tính xử lý hay hàng đợi.

### Bài 19 — Tổng delay

\[
0.2+2+1+5=\boxed{8.2\ \mathrm{ms}}.
\]

Đây là mô hình cộng bốn thành phần cho một hop. Với pipeline, queueing biến động và thiết bị đặc biệt, phép đo thực tế còn có yếu tố khác.

### Bài 20 — Truyền 50 MB ở 25 Mbps

\[
50\,000\,000\ \mathrm{byte}\times8
=400\,000\,000\ \mathrm{bit}.
\]

\[
T_{\min}=\frac{400\,000\,000}{25\,000\,000}
=\boxed{16\ \mathrm{s}}.
\]

Đây là cận lý tưởng, **không phải thời gian tải thực được cam kết**.

### Bài 21 — Bottleneck

\[
R_{\max}\le\min(100,10,40)
=\boxed{10\ \mathrm{Mbps}}.
\]

Đường dài không thể chuyển dữ liệu mới ổn định nhanh hơn link có năng lực nhỏ nhất trong mô hình một luồng không có traffic khác.

### Bài 22 — Throughput và goodput

Throughput giao diện:

\[
\frac{100\,000\,000\times8}{10}
=80\,000\,000\ \mathrm{bit/s}
=\boxed{80\ \mathrm{Mbps}}.
\]

Application goodput:

\[
\frac{70\,000\,000\times8}{10}
=56\,000\,000\ \mathrm{bit/s}
=\boxed{56\ \mathrm{Mbps}}.
\]

Hai con số khác nhau vì chúng **đếm byte ở những tầng khác nhau**.

### Bài 23 — Jitter

Với ứng dụng thoại, đường **X** có thể thuận lợi hơn vì delay variation nhỏ, giúp jitter buffer dễ phát âm thanh đều. RTT trung bình giống nhau không mô tả phân bố, burst loss, p95/p99 hoặc biến động; cần đo cả các đại lượng ấy và chất lượng dịch vụ thực tế.

### Bài 24 — Bufferbloat

Khi link bão hòa và router giữ queue lớn, packet âm thanh/video thời gian thực phải chờ sau packet dữ liệu bulk, làm RTT/jitter tăng. Speed test có thể vẫn báo Mbps cao trong khi **latency dưới tải** rất xấu. Cần đo queue/loaded latency và xem xét AQM/fair queuing hoặc quản lý lưu lượng phù hợp.

### Bài 25 — Chọn transport

Tải file cần byte **đầy đủ, đúng thứ tự, kiểm tra toàn vẹn**, nên TCP/QUIC hoặc giao thức ứng dụng đáng tin cậy là lựa chọn tự nhiên. Trạng thái vị trí liên tục cần **độ mới và deadline**; có thể dùng UDP cùng số thứ tự, timestamp, kiểm soát nghẽn và bảo mật phù hợp, cho phép bỏ cập nhật cũ. Tuy nhiên có thể dùng TCP cho một số hệ thời gian thực và dùng UDP với độ tin cậy ở tầng trên; phải chọn theo hợp đồng.

### Bài 26 — Framing

**Có thể** nhận `ABCDEF` trong một `recv`, hoặc nhiều mảnh nhỏ. Hai cách framing:

1. **Length prefix:** gửi độ dài cố định/mã hóa rồi đọc đúng số byte.
2. **Delimiter:** dùng ký hiệu phân cách và quy tắc escape/encoding rõ ràng, chẳng hạn newline-delimited messages khi nội dung không được chứa newline thô ngoài quy tắc.

Phải xử lý partial read, payload quá lớn và disconnect giữa chừng.

### Bài 27 — Flow control

Đó chủ yếu là vấn đề **receiver flow control**. TCP dùng thông tin receive window theo cơ chế của nó để giới hạn lượng dữ liệu chưa được bên nhận tiếp nhận, tránh sender đẩy quá khả năng nhận.

### Bài 28 — Congestion control

Đây là **network congestion**: buffer/links ở router bị quá tải dù receiver còn RAM. Sender cần điều chỉnh theo **congestion control** và phản hồi loss/ECN/RTT tùy thuật toán; tăng buffer bên nhận không giải quyết trực tiếp bottleneck router.

### Bài 29 — Bandwidth-delay product

\[
\mathrm{BDP}=40\ \mathrm{Mbit/s}\times0.05\ \mathrm{s}
=\boxed{2\ \mathrm{Mbit}}.
\]

\[
2\ \mathrm{Mbit}/8=\boxed{0.25\ \mathrm{MB}}
\]

theo tiền tố thập phân, tức **250.000 byte**. Đây là lượng dữ liệu đang bay theo mô hình lý tưởng; không tự là kích thước buffer duy nhất cần cấu hình.

### Bài 30 — CRC và TLS

**Không.** CRC/FCS giúp phát hiện một số lỗi vô ý ở phạm vi frame, nhưng kẻ có khả năng thay đổi dữ liệu có thể tạo CRC mới. TLS dùng **cơ chế mật mã xác thực/bảo vệ tính toàn vẹn** theo phiên và cấu hình thích hợp; hai cơ chế không tương đương.

### Bài 31 — Kiểu truyền

- (a) **Broadcast** trong miền liên kết.
- (b) **Multicast** tới nhóm.
- (c) **Anycast** khi routing chọn một trong các node dùng chung địa chỉ/prefix.

Unicast là mô hình gửi tới một endpoint cụ thể. Anycast không đồng nghĩa gửi tới tất cả node.

### Bài 32 — Truy cập website

Một chuỗi logic:

1. Parse URL để lấy hostname/path.
2. Phân giải DNS hoặc dùng cache/connection đã có.
3. Xác định IP, route và next hop trên link.
4. Chuyển packet qua router tới endpoint phù hợp.
5. Với **HTTP/1.1 hoặc HTTP/2 qua TLS/TCP**, thiết lập TCP và TLS phù hợp.
6. Gửi HTTP request, nhận response theo giao thức.
7. Browser phân tích HTML/CSS/JS và tải tài nguyên phụ.

Với **HTTP/3**, transport là **QUIC trên UDP**, không phải TCP; các bước bắt tay và quản lý stream/bảo mật có mô hình khác. Các proxy/cache có thể làm trình tự thực tế khác.

### Bài 33 — ICMP và traceroute

Không mâu thuẫn: ICMP Echo có thể bị firewall hoặc host hạn chế, trong khi HTTPS vẫn được cho phép. Traceroute **không bảo đảm** hiển thị mọi router hoặc đúng đường của request HTTPS, do định tuyến/ECMP, chính sách ICMP, thay đổi thời điểm và cách probe hoạt động.

### Bài 34 — NAT

Trong mô hình NAPT phổ biến, router có thể thay **source IPv4 và source TCP/UDP port** của gói đi, và ánh xạ ngược ở chiều về. Cơ chế cụ thể phụ thuộc triển khai/chính sách. NAT **không thay xác thực hoặc phân quyền đối tượng** trong ứng dụng.

### Bài 35 — Chẩn đoán p99

Cần đo/tracing theo request:

- DNS lookup latency và cache hit/miss.
- TCP/QUIC connection establishment, TLS handshake, connection reuse.
- RTT, packet loss, retransmissions, queueing/load và interface throughput.
- Thời gian trong reverse proxy, HTTP server queue và event loop.
- CPU time, GC pause, lock contention, thread pool starvation.
- Database connection pool wait, query latency, locks/transactions, I/O.
- Phân bố p50/p95/p99 theo endpoint, tải và thời điểm.

Ping ổn định chỉ nói một phần về **ICMP RTT tới điểm đo**, không loại trừ chậm do TLS, HTTP, queue trong ứng dụng hoặc database.

### Bài 36 — Tạo đơn hàng end-to-end

Ví dụ đường đi:

```text
Client host
   -> Wi-Fi/Ethernet link
   -> Gateway/router
   -> Các router/ISP links
   -> Load balancer/reverse proxy
   -> Application server
   -> Database (qua mạng hoặc IPC)
```

Các tầng có thể gồm HTTP, TLS, TCP hoặc QUIC/UDP, IP, Ethernet/Wi-Fi và physical. Hai lỗi mạng:

1. Packet/connection bị mất hoặc timeout khi đang gửi request.
2. Database commit thành công nhưng **response tới client bị mất**, client không biết trạng thái.

Giải pháp ở tầng nghiệp vụ: client gửi **idempotency key** có phạm vi đúng; server lưu trạng thái yêu cầu/đơn với unique constraint và transaction phù hợp, nhận biết request lặp và trả lại kết quả nhất quán thay vì tạo đơn thứ hai. Timeout phải được xử lý theo trạng thái **có thể đã thành công**, không tự động đồng nghĩa rollback.

**Bài học cuối phần đáp án:** giao tiếp đáng tin cậy cần sự hợp tác giữa **chuyển gói ở tầng dưới, giao thức vận chuyển và hợp đồng ứng dụng**. Không có một header hoặc một lệnh `send` duy nhất chứng minh toàn bộ nghiệp vụ hoàn tất.

## 36. Checklist phân tích một đường truyền dữ liệu theo gói

Khi thiết kế, đọc log hoặc phân tích một hệ thống mạng, hãy tự kiểm từng nhóm câu hỏi sau.

### A. Xác định nút, liên kết và topology

1. **Hai endpoint là gì?** Máy người dùng, process ứng dụng, proxy hay server gốc?
2. **Có những node trung gian nào?** Switch, AP, router, firewall, NAT, load balancer hoặc gateway dịch giao thức?
3. **Đường đi gồm những link nào?** Ethernet, Wi-Fi, quang, di động, VPN/tunnel?
4. **Đường đi là topology vật lý hay logic?** Một đường logic có thể đi qua nhiều thiết bị thật.
5. **Có nhiều đường thay thế không?** Forwarding/ECMP/chính sách có thể chọn đường nào?

### B. Hiểu đơn vị dữ liệu và địa chỉ

6. **Đang nói về HTTP message, TCP segment, IP packet hay Ethernet frame?** Đừng gọi mọi thứ là “một gói” rồi suy ra hành vi sai.
7. **Payload có bị chia qua nhiều đơn vị truyền không?** TCP `send` không giữ ranh giới message.
8. **Header nào chứa thông tin gì?** MAC theo link, IP cho routing, port cho transport.
9. **MAC destination ở chặng hiện tại là ai?** Host đích cùng link hay default gateway/next hop?
10. **Kích thước MTU/MSS là bao nhiêu?** Có tunnel, TCP options hoặc path MTU nhỏ hơn không?
11. **Khi đi qua router, trường nào thay đổi?** Frame link, TTL/Hop Limit; NAT/tunnel có được áp dụng không?
12. **Đã phân biệt segmentation với fragmentation chưa?** Một TCP message không đồng nghĩa một IP datagram.

### C. Phân tích độ trễ và khả năng truyền

13. **Link capacity là bao nhiêu?** Đơn vị Mbps, Gbps, MB/s đã được chuyển đổi đúng chưa?
14. **Serialization delay có đáng kể không?** Sử dụng `L/R` theo số bit thực được đếm.
15. **Propagation delay có đáng kể không?** Khoảng cách và tốc độ tín hiệu làm tăng thời gian dù link rất nhanh.
16. **Queueing delay ở đâu?** Router, AP, NIC, server socket buffer, application queue hoặc database?
17. **Bottleneck của toàn path là gì?** Link chậm nhất, congestion, CPU endpoint, TLS, disk hay policy?
18. **Đang đo throughput hay goodput?** Byte của giao diện và byte mới ứng dụng nhận không nhất thiết bằng nhau.
19. **Latency dưới tải ra sao?** RTT trung bình thấp không bảo đảm jitter/p99 tốt.
20. **Có mất gói, retransmission hoặc bufferbloat không?** Chỉ số nào chứng minh giả thuyết?

### D. Đánh giá mức bảo đảm

21. **Ứng dụng cần byte đầy đủ hay dữ liệu đúng deadline?** File transfer khác cuộc gọi video.
22. **Transport cung cấp gì?** TCP byte stream, UDP datagrams hay QUIC có cơ chế riêng?
23. **Có thiết kế framing ở ứng dụng chưa?** Length prefix/delimiter/protocol parser xử lý partial read thế nào?
24. **Flow control hay congestion control đang giới hạn?** Receiver buffer khác queue của đường mạng.
25. **Có checksum và bảo vệ mật mã phù hợp không?** CRC không thay authentication.
26. **Nhiều request/packet có thể đến trùng hay đổi thứ tự không?** Làm sao nhận biết phiên bản và tác dụng phụ lặp?
27. **Một ACK/HTTP response có ý nghĩa thành công nào?** Đã gửi bytes, đã nhận request hay DB đã commit?
28. **Khi timeout, trạng thái có thể là gì?** Chưa gửi, đang xử lý, đã xử lý nhưng mất response?

### E. Chẩn đoán và vận hành

29. **Có phân biệt lỗi link, IP, DNS, transport, TLS, HTTP và ứng dụng không?**
30. **Ping/traceroute đo đúng giao thức và đường cần chẩn đoán chưa?** ICMP không đại diện cho mọi traffic.
31. **Có NAT, firewall hoặc proxy làm đổi ranh giới kết nối không?**
32. **Máy chủ có nhiều IP/hostname/CDN endpoints không?** DNS và routing có thể thay đổi theo khu vực.
33. **Có đo ở nhiều điểm phù hợp không?** Một capture trên một interface không tự cho biết mọi hop.
34. **Có bảo vệ log và packet capture không?** Traffic chứa metadata và có thể chứa dữ liệu nhạy cảm.
35. **Thử nghiệm có đại diện tải thật không?** Mạng khi nhàn rỗi khác nhiều luồng cạnh tranh cùng lúc.
36. **Đã kiểm chứng lại hợp đồng ứng dụng khi tối ưu chưa?** Batching, retry, caching và multiplexing có thể đổi thứ tự, latency hoặc tính nhất quán.

### Ma trận chọn giải pháp theo triệu chứng

| Triệu chứng | Không nên kết luận vội | Bước suy luận đầu tiên |
| --- | --- | --- |
| Không truy cập được website | “Chắc do DNS” | Kiểm tra link/IP/route rồi DNS/TLS/HTTP |
| Ping cao khi tải file | “CPU server chậm” | Đo loaded latency, queue và bandwidth bottleneck |
| Một file rất lớn tải chậm | “Nâng tốc độ cổng là đủ” | Xác định path bottleneck, RTT, loss, server/disk |
| TCP nhận dữ liệu không đủ một lần | “TCP đã mất bytes” | Kiểm tra framing và loop đọc partial reads |
| API tạo đơn trùng sau retry | “TCP không đáng tin” | Kiểm tra idempotency và trạng thái transaction |
| LAN cùng switch nhưng hai máy không thấy nhau | “Switch hỏng” | Kiểm tra VLAN, IP/subnet, firewall và link |
| Wi-Fi link speed cao nhưng video giật | “Internet đủ Mbps nên không thể lỗi mạng” | Đo jitter, retransmission, airtime và queueing |
| Packet nhỏ đi được, packet lớn lỗi | “MTU chắc chắn sai” | Kiểm tra MTU/PMTUD cùng firewall, tunnel và transport |
| HTTPS báo lỗi chứng chỉ | “Router không định tuyến” | Tách TLS/cert/time/hostname khỏi IP reachability |
| Traceroute thiếu nhiều hop | “Các router đó đã chết” | Xem ICMP policy, rate limiting và phương pháp probe |

## 37. Từ vựng cốt lõi và bức tranh tổng kết

### Từ vựng

| Thuật ngữ | Nghĩa ngắn |
| --- | --- |
| **Network** | Tập các nút/liên kết dùng giao thức để trao đổi thông tin |
| **Node/host** | Thành phần mạng; host thường là endpoint của ứng dụng |
| **Link** | Kênh kết nối giữa các nút ở mức mô hình đang xét |
| **Topology** | Cấu trúc kết nối vật lý hoặc logic của mạng |
| **Packet switching** | Chuyển dữ liệu dưới dạng các đơn vị có cấu trúc qua những liên kết dùng chung |
| **Packet/frame/segment** | Đơn vị dữ liệu được gọi khác nhau theo tầng IP/link/TCP |
| **Payload** | Nội dung dữ liệu bên trong một đơn vị truyền |
| **Header/trailer** | Metadata điều khiển ở đầu/cuối một đơn vị |
| **Encapsulation** | Đặt dữ liệu tầng trên vào một đơn vị có metadata tầng dưới |
| **Switch** | Thiết bị/chức năng chuyển frame theo link-layer forwarding |
| **Router** | Thiết bị/chức năng chuyển IP packet giữa mạng theo tuyến |
| **MAC/IP/port** | Định danh theo link, liên mạng và transport tương ứng |
| **ARP/NDP** | Cơ chế tìm/kiểm tra neighbor trên những loại mạng IP phù hợp |
| **Routing/forwarding** | Chọn và sử dụng next hop/interface cho packet |
| **TTL/Hop Limit** | Trường giới hạn số chặng forwarding để tránh packet chạy vòng vô hạn |
| **MTU/MSS** | Giới hạn packet trên đường/link và kích thước dữ liệu TCP segment theo ngữ cảnh |
| **Segmentation/fragmentation** | Chia byte stream thành segment và phân mảnh IP datagram là hai cơ chế khác |
| **Transmission delay** | Thời gian đẩy `L` bit lên link ở tốc độ `R` |
| **Propagation delay** | Thời gian tín hiệu lan theo khoảng cách/môi trường |
| **Queueing delay** | Thời gian packet chờ trước khi được phục vụ |
| **Throughput/goodput** | Tốc độ dữ liệu đo ở tầng truyền/tốc độ dữ liệu ứng dụng hữu ích |
| **RTT/jitter/loss** | Độ trễ vòng khứ hồi, biến thiên delay, mất packet |
| **Congestion** | Tài nguyên đường truyền/queue chịu tải vượt khả năng phục vụ phù hợp |
| **Flow control** | Điều tiết theo khả năng tiếp nhận dữ liệu của peer |
| **Congestion control** | Điều tiết theo điều kiện/khả năng của đường mạng |
| **TCP/UDP/QUIC** | Các cơ chế vận chuyển có giao diện/mức bảo đảm khác nhau |
| **DNS** | Hệ thống thông tin phân giải tên và các record liên quan |
| **NAT/firewall/proxy** | Những cơ chế trung gian thay địa chỉ/áp chính sách/chuyển giao yêu cầu |

### Sơ đồ nhớ nhanh

```text
Ứng dụng A: một thông điệp
          |
          v
   Transport: dữ liệu theo stream/datagram
          |
          v
       IP: packet, địa chỉ đích
          |
          v
  Link 1: frame/tín hiệu tới next hop
          |
          v
      Router/forwarder
          |
          v
  Link 2: frame/tín hiệu mới theo chặng
          |
         ...
          |
          v
       Host đích: IP + transport
          |
          v
Ứng dụng B: diễn giải nội dung và xử lý nghiệp vụ
```

Các tín hiệu truyền qua mạng có thể gặp **lỗi, hàng đợi và cạnh tranh**, và mỗi tầng chỉ bảo đảm phần việc thuộc hợp đồng của mình.

### Kết luận

**Mạng** có thể được hiểu như một đồ thị gồm **nút** và **liên kết**, nhưng để trao đổi dữ liệu thật, mỗi nút còn phải tuân thủ những **giao thức** và ranh giới địa chỉ. **Truyền dữ liệu theo gói** cho phép nhiều luồng chia sẻ hạ tầng và được chuyển tiếp linh hoạt qua các chặng, đổi lại xuất hiện những bài toán về **đóng gói, MTU, định tuyến, hàng đợi, mất gói, thứ tự và độ trễ**.

**Switch** thường chuyển frame trong phạm vi lớp liên kết; **router** chuyển IP packet giữa các mạng; **TCP, UDP và các giao thức cao hơn** đưa ra những mức bảo đảm khác nhau cho ứng dụng. Một phản hồi mạng thành công chưa tự đồng nghĩa giao dịch cơ sở dữ liệu hay thao tác nghiệp vụ đã hoàn thành.

Khi phân tích được **dữ liệu đang ở tầng nào, node nào xử lý nó, link nào là bottleneck và hợp đồng nào đang được kiểm chứng**, người học có thể kết nối tư duy đồ thị, thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng, cơ sở dữ liệu và kiểm thử thành một mô hình thực tế. Đó là nền tảng để thiết kế những hệ thống giao tiếp **đúng, hiệu quả và có khả năng phục hồi trước lỗi**.
