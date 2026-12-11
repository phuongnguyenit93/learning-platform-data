# UDP hole punching và giới thiệu STUN, TURN, ICE

Hai thiết bị nằm sau NAT thường không thể chủ động gửi UDP đến địa chỉ private của nhau. Mỗi thiết bị chỉ biết địa chỉ nội bộ của mình, trong khi NAT tạo mapping giữa địa chỉ/port nội bộ và địa chỉ/port public. **UDP hole punching** giúp hai peer tạo mapping UDP phù hợp bằng cách trao đổi thông tin qua một máy chủ signaling rồi gửi packet ra ngoài gần như đồng thời. Nếu NAT và firewall cho phép, packet của peer còn lại có thể đi vào mapping đã mở.

Ba giao thức/cơ chế thường phối hợp để thiết lập kết nối media hoặc dữ liệu ngang hàng:

- **STUN** giúp endpoint khám phá địa chỉ/port mà server nhìn thấy ở phía public và thực hiện connectivity checks.
- **TURN** cấp địa chỉ relay công khai để chuyển tiếp packet khi kết nối trực tiếp không khả thi.
- **ICE** thu thập các candidate, thử các cặp đường đi và chọn đường kết nối hoạt động tốt nhất, thường ưu tiên đường trực tiếp rồi dùng relay khi cần.

STUN không bảo đảm NAT sẽ cho peer đi qua; hole punching không hoạt động với mọi kiểu NAT; TURN cần hạ tầng relay và băng thông; ICE điều phối quá trình thử và chọn đường đi. Hiểu vai trò riêng của từng phần giúp chẩn đoán cuộc gọi video, voice, game hoặc ứng dụng P2P không thiết lập được media.

Sau bài học, bạn có thể:

- Mô tả cách NAT tạo UDP mapping và filtering state.
- Giải thích trình tự UDP hole punching giữa hai peer có signaling server.
- Phân biệt STUN server-reflexive candidate, TURN relay candidate và host candidate.
- Mô tả cách ICE thu thập candidate, kiểm tra candidate pair và nominate đường đi.
- Nhận biết trường hợp hole punching có thể thất bại và khi nào cần TURN.
- Đọc STUN Binding, ICE connectivity check và packet flow bằng Wireshark.
- Chẩn đoán lỗi NAT traversal bằng log ICE, counter TURN và capture ở các điểm phù hợp.

## 1. Vì sao hai peer sau NAT khó kết nối trực tiếp?

### 1.1. Địa chỉ private không định tuyến trực tiếp trên Internet

Một thiết bị trong mạng gia đình hoặc mạng doanh nghiệp thường dùng địa chỉ private, ví dụ `192.168.1.20:50000`. Router NAT thay đổi địa chỉ nguồn/port khi packet đi ra Internet. Máy chủ ở ngoài có thể nhìn thấy địa chỉ public như `198.51.100.25:62000`.

```text
Peer A                                  NAT A                    Internet
192.168.1.20:50000  -- UDP packet -->  198.51.100.25:62000  ------------>
```

Peer B không thể gửi packet trực tiếp đến `192.168.1.20:50000` vì đó là địa chỉ private chỉ có ý nghĩa trong mạng của A. B cần một địa chỉ public và port mà NAT A đang ánh xạ đến endpoint của A.

### 1.2. NAT tạo mapping và filtering state

Khi thiết bị gửi UDP ra ngoài, NAT thường tạo một mapping giữa endpoint nội bộ và endpoint bên ngoài. Packet phản hồi có thể được cho phép đi vào dựa trên chính sách filtering của NAT.

Hai khái niệm cần tách biệt:

- **Mapping behavior:** NAT chọn địa chỉ/port public nào cho một endpoint nội bộ và có giữ mapping đó khi endpoint gửi đến các đích khác nhau hay không.
- **Filtering behavior:** NAT cho phép packet từ địa chỉ/port bên ngoài nào đi vào mapping đã tạo.

Ví dụ, một NAT có thể giữ cùng public mapping cho nhiều đích nhưng chỉ cho packet từ địa chỉ mà peer nội bộ đã liên lạc đi vào. NAT khác có thể tạo mapping public khác nhau tùy đích hoặc chỉ cho packet từ đúng địa chỉ và port đã được liên lạc đi vào.

Các thuật ngữ cũ như “full-cone”, “restricted-cone” và “symmetric NAT” thường được dùng trong tài liệu phổ thông, nhưng không mô tả đầy đủ mọi hành vi NAT hiện đại. Khi phân tích, nên xem mapping và filtering behavior cụ thể thay vì chỉ dựa vào một nhãn.

### 1.3. Vì sao packet gửi ra có thể mở đường cho packet đi vào?

Nhiều NAT tạo state khi endpoint nội bộ gửi packet ra ngoài. Sau khi A gửi UDP đến B, NAT A có thể cho phép packet phù hợp từ phía ngoài quay vào mapping của A. UDP hole punching khai thác hành vi stateful này: A và B đều gửi packet ra địa chỉ public của nhau trong một khoảng thời gian phối hợp.

Nếu filtering policy cho phép packet của peer đến mapping đã tạo, hai chiều có thể bắt đầu trao đổi trực tiếp. Nếu NAT không cho phép, mapping thay đổi theo đích, hoặc firewall chặn UDP, đường trực tiếp có thể thất bại.

## 2. UDP hole punching hoạt động như thế nào?

### 2.1. Các thành phần

Một mô hình cơ bản có ba loại thành phần:

- Peer A và Peer B, mỗi peer ở sau một NAT.
- Signaling server để trao đổi thông tin phiên và candidate giữa hai peer.
- STUN server để mỗi peer khám phá địa chỉ/port public mà server quan sát được.

Signaling server không nhất thiết chuyển tiếp media. Nó chỉ giúp hai peer trao đổi thông tin điều phối như session ID, candidate, credential và trạng thái thiết lập.

### 2.2. Trình tự tổng quát

```text
Peer A             NAT A          Signaling/STUN          NAT B             Peer B
  |                  |                   |                  |                 |
  |-- STUN Binding ->|------------------>|                  |                 |
  |<-- mapped addr --|<------------------|                  |                 |
  |                  |                   |                  |<-- STUN Binding-|
  |                  |                   |----------------->|-- mapped addr ->|
  |                  |                   |                  |                 |
  |-- candidate A ----------------------->|<---------------- candidate B -----|
  |                  |                   |                  |                 |
  |<---------------- signaling trao đổi candidate --------------------------->|
  |                  |                   |                  |                 |
  |-- UDP probe ---->|----------------------------------------------->|       |
  |                  |<--------------------------------------- UDP probe |       |
  |<================ UDP trực tiếp nếu NAT cho phép ========================>|
```

Diễn giải:

1. A gửi UDP đến STUN server. NAT A tạo mapping; STUN server phản hồi địa chỉ/port public mà nó nhìn thấy.
2. B thực hiện tương tự để khám phá địa chỉ/port public của mình.
3. A và B gửi candidate cho signaling server; server chuyển candidate và thông tin ICE cho peer còn lại.
4. Hai peer gửi connectivity check/probe đến candidate của nhau. Các packet đi ra tạo hoặc cập nhật NAT state theo hành vi thiết bị.
5. Nếu packet từ peer kia được NAT cho phép đi vào và phản hồi hai chiều thành công, một candidate pair trực tiếp có thể được chọn.

Trong ICE thực tế, connectivity checks là STUN Binding request/response có credential và transaction state, không chỉ là một packet UDP tùy ý. Hai peer có thể gửi check đồng thời và thử nhiều candidate pair.

### 2.3. Vì sao cần gửi gần như đồng thời?

Nếu A gửi packet đến B trước, NAT A có thể mở state cho mapping của A. B cũng cần gửi packet đến candidate public của A để tạo state tương ứng ở NAT B. Khi hai bên gửi trong cùng giai đoạn kiểm tra, cơ hội packet đi vào qua filtering state của NAT cao hơn.

Thời gian mapping tồn tại có giới hạn. Nếu peer chờ quá lâu, NAT có thể hết hạn mapping. Ứng dụng thường gửi connectivity check hoặc keepalive phù hợp để duy trì state khi phiên đang hoạt động.

### 2.4. Một ví dụ địa chỉ

Giả sử:

| Thành phần | Địa chỉ nội bộ | Địa chỉ public quan sát được |
|---|---|---|
| Peer A | `10.0.0.10:40000` | `203.0.113.10:51000` |
| Peer B | `192.168.1.30:42000` | `198.51.100.20:62000` |

STUN server thấy A ở `203.0.113.10:51000` và B ở `198.51.100.20:62000`. Hai peer trao đổi các địa chỉ này qua signaling. A gửi UDP đến `198.51.100.20:62000`; B gửi UDP đến `203.0.113.10:51000`.

Nếu NAT A và NAT B giữ mapping tương thích với các đích peer và filtering cho phép packet đến, hai peer có thể trao đổi trực tiếp. Địa chỉ trong ví dụ là tài liệu minh họa thuộc các dải địa chỉ dành cho tài liệu, không phải địa chỉ máy thật.

## 3. STUN: khám phá địa chỉ public và connectivity checks

### 3.1. STUN làm gì?

**STUN (Session Traversal Utilities for NAT)** là giao thức cho phép một endpoint biết địa chỉ/port transport mà STUN server quan sát được khi request đến server. Client gửi một STUN Binding request; server trả Binding success response chứa địa chỉ nguồn mà server nhìn thấy, thường qua thuộc tính `XOR-MAPPED-ADDRESS`.

STUN cũng cung cấp cơ chế kiểm tra kết nối và được ICE dùng trong connectivity checks. STUN không tự tạo đường đi xuyên qua mọi NAT, không relay media và không bảo đảm địa chỉ quan sát được sẽ hoạt động với peer khác.

### 3.2. Binding request/response

Một giao dịch Binding đơn giản:

```text
STUN client                         STUN server
     |                                  |
     |--- Binding Request ------------>|
     |                                  | đọc địa chỉ nguồn packet
     |<-- Binding Success Response -----|
     |    XOR-MAPPED-ADDRESS            |
     |                                  |
```

Response cho biết địa chỉ/port nguồn mà server quan sát được. Nếu client nằm sau NAT, đó thường là địa chỉ/port public của mapping được dùng cho đường đến STUN server.

STUN message có header, message type, message length, magic cookie và transaction ID. Attributes mang thông tin như XOR-MAPPED-ADDRESS, USERNAME, MESSAGE-INTEGRITY, FINGERPRINT hoặc các thuộc tính khác tùy giao dịch.

### 3.3. Địa chỉ STUN không phải lúc nào cũng là candidate dùng được cho peer

Địa chỉ public mà STUN server nhìn thấy được tạo ra qua đường từ client đến STUN server. Một NAT có mapping phụ thuộc đích có thể dùng public port khác khi client gửi đến peer ở địa chỉ khác. Vì vậy, mapped address từ STUN không phải cam kết rằng cùng endpoint public sẽ dùng được trên đường peer-to-peer.

Đây là một lý do ICE cần thử candidate pair thực tế thay vì chỉ trao đổi một địa chỉ STUN rồi giả định kết nối đã sẵn sàng.

### 3.4. STUN trong ICE

Khi ICE thực hiện connectivity check, STUN Binding request được gửi qua candidate pair. Request chứa thông tin xác thực ICE như username fragment và MESSAGE-INTEGRITY theo quy tắc ICE/STUN. Response hợp lệ giúp agent xác nhận đường đi hai chiều và cập nhật trạng thái candidate pair.

STUN trong ICE có vai trò kiểm tra đường đi và xác thực peer ở mức giao thức. Nó khác một STUN Binding request đơn giản chỉ để khám phá mapped address.

## 4. TURN: relay khi đường trực tiếp không hoạt động

### 4.1. Vì sao cần TURN?

Hole punching có thể thất bại khi:

- NAT tạo mapping khác nhau theo địa chỉ/port đích.
- Filtering chỉ cho packet từ endpoint đã được liên lạc đi vào và hành vi hai phía không tương thích.
- Một hoặc cả hai phía nằm sau CGNAT hoặc nhiều lớp NAT với chính sách hạn chế.
- Firewall chặn UDP hoặc chỉ cho một số cổng/đích nhất định.
- Mạng doanh nghiệp, Wi-Fi công cộng hoặc nhà mạng giới hạn lưu lượng peer-to-peer.
- Mapping hết hạn hoặc thay đổi trong quá trình thiết lập.

Khi không có candidate trực tiếp hoạt động, **TURN (Traversal Using Relays around NAT)** cung cấp một relay public. Mỗi peer tạo kết nối đến TURN server; server chuyển tiếp dữ liệu giữa hai allocation/peer theo quyền được cấp.

### 4.2. TURN allocation và relay address

Client gửi TURN Allocate request. TURN server cấp một **relayed transport address** mà peer khác có thể gửi packet đến. Client chia sẻ relay candidate này qua signaling/ICE.

Đường đi khi relay:

```text
Peer A ---- UDP/TCP/TLS ----> TURN server <---- UDP/TCP/TLS ---- Peer B
             allocation       chuyển tiếp       allocation
```

TURN server nhận packet ở một allocation rồi chuyển tiếp đến peer/permission tương ứng. Tùy transport giữa client và TURN server, kết nối có thể dùng UDP, TCP hoặc TLS. Relay transport address là endpoint mà peer khác sử dụng để gửi dữ liệu tới TURN server.

### 4.3. Permission và ChannelBind

TURN không phải relay mở cho mọi địa chỉ tùy ý. Client cần tạo permission cho peer được phép nhận dữ liệu. Với lưu lượng thường xuyên, client có thể dùng ChannelBind để ánh xạ peer address vào channel number, giảm overhead so với Data indication trong một số trường hợp.

Allocation, permission và channel binding có lifetime. Client phải refresh đúng hạn khi phiên còn hoạt động; nếu không, allocation hoặc quyền có thể hết hạn và relay path ngừng hoạt động.

### 4.4. Trade-off khi dùng TURN

| Yếu tố | Kết nối trực tiếp | TURN relay |
|---|---|---|
| Độ trễ | Thường thấp hơn nếu đường đi ngắn | Có thêm chặng qua relay; phụ thuộc vị trí và tải server |
| Băng thông server | Không cần relay media | Relay phải nhận và gửi toàn bộ traffic |
| Khả năng vượt NAT/firewall | Phụ thuộc mapping/filtering và chính sách mạng | Thường đáng tin cậy hơn nếu client truy cập được TURN qua transport được phép |
| Chi phí vận hành | Signaling/STUN tương đối nhẹ | Cần capacity, monitoring và chi phí băng thông relay |
| Quyền riêng tư | Peer có thể biết địa chỉ public của nhau | Peer giao tiếp qua địa chỉ relay; TURN operator vẫn xử lý packet |

TURN tăng khả năng kết nối nhưng không tự mã hóa payload ứng dụng. Với media thời gian thực, ứng dụng thường dùng DTLS-SRTP hoặc cơ chế bảo vệ tương đương để mã hóa và xác thực nội dung đầu cuối.

## 5. ICE: thu thập candidate và chọn đường đi

### 5.1. ICE giải quyết bài toán điều phối

**ICE (Interactive Connectivity Establishment)** là framework để hai agent tìm một đường truyền có thể hoạt động qua NAT/firewall. ICE phối hợp candidate gathering, trao đổi candidate, connectivity checks, nomination và quản lý trạng thái kết nối.

ICE thường dùng STUN để khám phá server-reflexive address và kiểm tra candidate pair; dùng TURN để lấy relay candidate. Signaling channel do ứng dụng cung cấp, ví dụ HTTPS, WebSocket hoặc signaling của WebRTC. ICE không quy định signaling server phải là giao thức cụ thể nào.

### 5.2. Các loại candidate

Một ICE candidate mô tả địa chỉ/port và transport có thể dùng để nhận packet. Các loại phổ biến:

| Candidate type | Nguồn hình thành | Ý nghĩa |
|---|---|---|
| `host` | Địa chỉ interface cục bộ | Đường trực tiếp trong cùng LAN hoặc qua mạng có route phù hợp. |
| `srflx` (server-reflexive) | STUN server quan sát mapped address | Địa chỉ public do NAT ánh xạ cho request STUN. |
| `relay` | TURN allocation | Địa chỉ relay public để packet đi qua TURN server. |
| `prflx` (peer-reflexive) | Phát hiện trong connectivity check | Candidate được học từ địa chỉ peer quan sát được trong một check, không nhất thiết đã có trong signaling ban đầu. |

Một candidate còn có component, transport, priority, foundation và thông tin liên quan. Candidate không chỉ là một chuỗi IP:port; ICE dùng metadata để so sánh và điều phối.

### 5.3. Candidate gathering

Mỗi agent thường:

1. Thu thập host candidate từ interface được phép công bố.
2. Gửi STUN Binding request để lấy server-reflexive candidate.
3. Tạo TURN allocation để lấy relay candidate nếu cấu hình TURN được cung cấp.
4. Gửi candidate qua signaling đến peer.
5. Nhận candidate của peer và hình thành các candidate pair có thể thử.

ICE có thể dùng trickle ICE để gửi candidate ngay khi tìm thấy thay vì chờ thu thập tất cả. Điều này giúp rút ngắn thời gian thiết lập trong nhiều ứng dụng.

### 5.4. Connectivity checks

Agent tạo các candidate pair từ candidate local và remote tương thích. ICE sắp xếp pair theo priority rồi gửi STUN Binding checks. Một check thành công cần request/response hợp lệ theo credential và trạng thái ICE.

Connectivity checks có thể tạo peer-reflexive candidate nếu địa chỉ nguồn quan sát được khác với candidate dự kiến. Điều này giúp ICE xử lý một số hành vi NAT mà signaling ban đầu chưa mô tả đầy đủ.

### 5.5. Nomination và selected pair

Khi một hoặc nhiều pair kiểm tra thành công, ICE chọn đường sử dụng theo quy tắc nomination và role controlling/controlled. Pair được chọn trở thành selected candidate pair cho component/transport tương ứng.

ICE không nhất thiết chọn pair có RTT thấp nhất theo một phép đo đơn giản; priority, loại candidate, chính sách và trạng thái kiểm tra đều ảnh hưởng. Ứng dụng có thể ưu tiên đường trực tiếp bằng cấu hình candidate policy, nhưng cần chấp nhận relay fallback nếu kết nối trực tiếp không thành công.

## 6. Toàn bộ luồng thiết lập phiên

### 6.1. Ví dụ hai peer dùng ICE

```text
Peer A              Signaling              STUN/TURN              Peer B
  |                     |                      |                     |
  |-- tạo host cand ----|                      |                     |
  |---------------- Binding request ---------->|                     |
  |<--------------- mapped address ------------|                     |
  |---------------- TURN Allocate ------------>|                     |
  |<--------------- relay candidate ------------|                     |
  |                     |                      |                     |
  |-- gửi SDP/candidates -->|                  |                     |
  |                     |<-- SDP/candidates ---|<-- Peer B gathering  |
  |<-- candidates -------|                      |                     |
  |                     |                      |                     |
  |==== STUN connectivity checks qua candidate pairs ================|
  |                     |                      |                     |
  |<========== nominated direct pair hoặc relay pair ===============>|
  |                     |                      |                     |
  |<================ media/data đã chọn đường ======================>|
```

Signaling có thể trao đổi SDP hoặc một định dạng session description khác tùy ứng dụng. Trong WebRTC, SDP mang thông tin ICE username fragment, password và candidate; signaling channel chuyển nội dung này giữa hai peer.

### 6.2. Nếu direct candidate thành công

ICE chọn candidate pair trực tiếp, ví dụ host-host trong LAN hoặc srflx-srflx qua NAT. Media/data đi peer-to-peer mà không cần TURN chuyển tiếp. STUN checks và consent freshness có thể tiếp tục để duy trì trạng thái và xác nhận peer vẫn cho phép nhận dữ liệu.

### 6.3. Nếu chỉ relay candidate thành công

ICE có thể chọn relay candidate khi direct pair thất bại. Cả hai peer gửi đến TURN allocation của mình; TURN chuyển tiếp packet giữa hai phía. Ứng dụng vẫn có thể hoạt động nhưng latency, bandwidth và chi phí server tăng.

### 6.4. Nếu không có candidate pair thành công

Nếu signaling lỗi, credential không khớp, firewall chặn mọi transport khả dụng, TURN không truy cập được hoặc server hết capacity, ICE có thể kết thúc thất bại. Ứng dụng cần báo lỗi có thể hành động được và ghi log trạng thái, thay vì chỉ báo “UDP không kết nối”.

## 7. Các kiểu NAT và khả năng hole punching

### 7.1. Endpoint-independent mapping

Với endpoint-independent mapping, một endpoint nội bộ có thể dùng cùng public IP:port khi gửi đến nhiều địa chỉ đích. Hành vi này thường thuận lợi cho UDP hole punching vì địa chỉ STUN quan sát được có khả năng trùng với mapping dùng khi gửi đến peer.

### 7.2. Address-dependent mapping và address-and-port-dependent mapping

Với mapping phụ thuộc đích, public mapping có thể thay đổi theo địa chỉ IP đích hoặc cả IP:port đích. Khi đó, port mà STUN server nhìn thấy có thể khác port NAT dùng khi gửi đến peer. Candidate srflx thu được từ STUN có thể không đủ để peer kết nối trực tiếp.

### 7.3. Filtering behavior

Ngay cả khi mapping giữ nguyên, filtering policy có thể chặn packet từ peer chưa được liên lạc. Endpoint-independent filtering thường dễ traversal hơn address-dependent hoặc address-and-port-dependent filtering.

Mapping behavior và filtering behavior là hai trục riêng. Không thể chỉ nhìn một địa chỉ STUN rồi kết luận NAT có hỗ trợ hole punching.

### 7.4. CGNAT và nhiều lớp NAT

Carrier-Grade NAT (CGNAT) đặt thêm một lớp NAT trong mạng nhà cung cấp. Router gia đình có thể tạo mapping private-to-home-public, rồi CGNAT tiếp tục ánh xạ sang địa chỉ public của nhà mạng. Người dùng không kiểm soát lớp NAT bên ngoài; port mapping và filtering có thể thay đổi theo chính sách nhà cung cấp.

Nhiều lớp NAT làm việc dự đoán candidate và giữ mapping khó hơn. ICE vẫn thử candidate pair thực tế; TURN là phương án dự phòng khi direct path không khả thi.

### 7.5. UDP bị chặn

Một số mạng chỉ cho phép TCP/TLS qua proxy hoặc firewall. Nếu UDP bị chặn, hole punching UDP sẽ thất bại. TURN có thể được cấu hình để client kết nối đến relay qua TCP hoặc TLS trên cổng được mạng cho phép, nhưng relay path có thể có latency cao hơn và throughput thấp hơn.

Không có kỹ thuật STUN nào có thể buộc firewall cho phép packet bị chính sách mạng chặn. Cần dùng transport được phép hoặc thay đổi cấu hình mạng với sự chấp thuận của quản trị viên.

## 8. Giữ NAT mapping và consent freshness

### 8.1. Mapping có timeout

UDP không có handshake hoặc trạng thái kết nối ở transport layer. NAT thường giữ mapping theo timer; nếu không có packet trong một khoảng thời gian, mapping có thể hết hạn. Thời gian timeout khác nhau giữa router, firewall, nhà mạng và cấu hình.

Ứng dụng realtime có thể gửi STUN consent checks hoặc keepalive phù hợp để duy trì đường đi và xác nhận peer vẫn đồng ý nhận traffic. Không nên gửi packet vô hạn với tần suất quá cao; cần tuân thủ cơ chế và timer của giao thức, đồng thời cân nhắc pinhole/resource trên NAT.

### 8.2. Consent freshness

Trong WebRTC, consent freshness dùng STUN Binding request định kỳ để xác nhận peer vẫn cho phép gửi dữ liệu. Nếu không nhận phản hồi hợp lệ trong giới hạn quy định, endpoint phải ngừng gửi media đến peer đó.

Consent freshness có mục tiêu bảo vệ peer và tài nguyên mạng; nó không đơn thuần là NAT keepalive. Nó giúp tránh tiếp tục gửi traffic đến địa chỉ không còn được xác nhận hoặc peer không còn đồng ý nhận.

### 8.3. TURN refresh

TURN allocation và permission có lifetime. Client cần gửi Refresh request hoặc thao tác duy trì tương ứng trước khi hết hạn. Nếu refresh thất bại, relay address có thể không còn dùng được; ICE/application cần phát hiện và có chiến lược khôi phục.

## 9. Bảo mật và quyền riêng tư

### 9.1. STUN/TURN không thay thế mã hóa ứng dụng

STUN và TURN phục vụ traversal/relay. TURN chuyển tiếp packet nhưng không mặc nhiên mã hóa end-to-end payload của ứng dụng. Nếu payload chứa media hoặc dữ liệu nhạy cảm, dùng cơ chế bảo mật ở tầng phù hợp, ví dụ DTLS-SRTP trong WebRTC.

### 9.2. Xác thực TURN

TURN server không nên cho phép relay ẩn danh tùy tiện. Dùng credential có thời hạn, quota, giới hạn allocation/bandwidth và chính sách chống abuse. Credential dài hạn bị lộ có thể bị lợi dụng để dùng relay và phát sinh chi phí.

### 9.3. Kiểm soát truy cập STUN/ICE checks

ICE connectivity checks sử dụng credential và MESSAGE-INTEGRITY để xác thực giao dịch theo giao thức. Server cần giới hạn rate và xử lý input không tin cậy. Không dùng dữ liệu candidate nhận từ signaling để tự động tin cậy mọi địa chỉ hoặc gửi traffic không giới hạn.

### 9.4. Địa chỉ IP và quyền riêng tư

Candidate có thể tiết lộ địa chỉ interface hoặc địa chỉ public của người dùng cho peer hoặc signaling service. Ứng dụng cần cân nhắc chính sách quyền riêng tư, candidate filtering và cơ chế che địa chỉ cục bộ như mDNS host candidate trong môi trường hỗ trợ.

TURN relay có thể giảm việc peer nhìn thấy địa chỉ public trực tiếp của nhau, nhưng nhà cung cấp TURN vẫn thấy metadata kết nối và chuyển tiếp packet. Cần xác định rõ ai có thể quan sát địa chỉ, thời gian, kích thước và tần suất traffic.

## 10. Chẩn đoán bằng Wireshark và log ICE

### 10.1. Nhận diện STUN

STUN thường dùng UDP và có magic cookie trong header. Wireshark có thể giải mã các message như Binding request/response, Allocate, CreatePermission và ChannelBind tùy capture và phiên bản.

Display filter hữu ích:

```text
stun
udp.port == 3478
udp.port == 5349
```

Các cổng 3478 và 5349 là cổng STUN/TURN thường gặp theo cấu hình phổ biến; server có thể dùng cổng khác. Không nên lọc chỉ theo port nếu triển khai dùng port tùy chỉnh.

### 10.2. Theo dõi một giao dịch Binding

Kiểm tra:

- Binding request có rời endpoint không?
- Có response tương ứng với transaction ID không?
- Response có XOR-MAPPED-ADDRESS như mong đợi không?
- Địa chỉ/port quan sát được có thay đổi khi gửi qua interface hoặc server khác không?
- Có retransmission hoặc timeout của STUN request không?

Nếu request rời máy nhưng không có response, kiểm tra route, firewall, DNS, server và NAT. Nếu response đến nhưng candidate pair không hoạt động, cần tiếp tục kiểm tra filtering/mapping và ICE checks.

### 10.3. Theo dõi ICE connectivity checks

Log ICE thường có trạng thái candidate pair như Waiting, In-Progress, Succeeded hoặc Failed, cùng loại candidate local/remote và lý do lỗi. Tên log tùy thư viện.

Để điều tra:

1. Xác định local/remote candidate pair đang thử.
2. Kiểm tra STUN Binding request có được gửi qua đúng interface/port không.
3. Tìm response cùng transaction ID và xác thực integrity.
4. Xem pair chuyển sang Succeeded hay Failed và lý do.
5. Xác định selected candidate pair là host, srflx hay relay.
6. Nếu relay được chọn, kiểm tra TURN allocation, permission, channel binding và refresh.

### 10.4. Capture ở nhiều điểm

Một capture chỉ ở peer A có thể cho biết A đã gửi probe nhưng không chứng minh packet đến được peer B. Nếu có thể, thu ở cả hai peer và TURN/STUN server:

- A thấy packet đi ra nhưng B không thấy: kiểm tra NAT/firewall/đường đi giữa hai bên.
- B thấy request nhưng response không quay lại A: kiểm tra filtering hoặc đường về.
- Direct checks thất bại nhưng TURN allocation thành công: kiểm tra direct path policy; relay có thể là fallback dự kiến.
- TURN client kết nối được nhưng không chuyển tiếp: kiểm tra permission, peer address, allocation lifetime và relay capacity.

Capture cần được đồng bộ thời gian tương đối. NAT có thể đổi địa chỉ/port, vì vậy đối chiếu tuple ở từng điểm thay vì chỉ tìm cùng một tuple end-to-end.

## 11. Ví dụ cấu hình và kiểm thử

### 11.1. Cấu hình STUN/TURN trong ứng dụng

Một ứng dụng WebRTC thường cung cấp danh sách ICE server cho thư viện:

```javascript
const peerConnection = new RTCPeerConnection({
  iceServers: [
    { urls: "stun:stun.example.net:3478" },
    {
      urls: [
        "turn:turn.example.net:3478?transport=udp",
        "turns:turn.example.net:5349?transport=tcp"
      ],
      username: shortLivedUsername,
      credential: shortLivedCredential
    }
  ]
});
```

Đây là cấu hình minh họa. Thay hostname bằng server do ứng dụng quản lý; TURN credential nên được cấp ngắn hạn từ backend đã xác thực người dùng. Không nhúng secret dài hạn của TURN server vào client công khai.

### 11.2. Kiểm thử direct và relay

Một bộ kiểm thử NAT traversal nên bao gồm:

1. Hai peer cùng LAN để xác minh host candidate.
2. Hai mạng gia đình khác nhau để thử srflx/direct candidate.
3. Một peer sau CGNAT hoặc mạng di động.
4. Một mạng doanh nghiệp chặn UDP.
5. Buộc relay-only để xác minh TURN hoạt động độc lập với direct path.
6. Mạng có packet loss, latency và NAT idle timeout khác nhau.
7. Peer đổi mạng/interface giữa phiên nếu ứng dụng hỗ trợ ICE restart.

Ghi nhận thời gian gathering, thời gian connectivity checks, selected pair, tỷ lệ direct/relay, thời gian thiết lập và tỷ lệ phiên thất bại.

### 11.3. Coturn và relay capacity

Coturn là một triển khai STUN/TURN thường dùng. Khi vận hành TURN, cần theo dõi:

- Số allocation đang hoạt động và allocation tạo mới/thất bại.
- Băng thông ingress/egress và số packet relay.
- CPU, memory, file descriptor và network interface utilization.
- Authentication failure, permission failure và allocation timeout.
- Vị trí địa lý relay so với peer và latency thực tế.

TURN relay có thể chuyển tiếp traffic của nhiều phiên; capacity planning cần dựa trên bitrate media đồng thời, overhead và đỉnh tải, không chỉ số lượng kết nối.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| STUN mở port NAT và bảo đảm peer kết nối được | STUN cho biết mapped address và hỗ trợ checks; NAT/firewall vẫn có thể chặn peer traffic. |
| Địa chỉ STUN luôn là địa chỉ dùng cho mọi peer | Mapping có thể phụ thuộc đích; ICE phải thử candidate pair thực tế. |
| Hole punching là gửi một packet rồi kết nối thành công | Hai peer cần phối hợp candidate và connectivity checks; NAT behavior quyết định kết quả. |
| TURN giống STUN | STUN khám phá/kiểm tra; TURN relay traffic qua server. |
| ICE chỉ chọn địa chỉ public | ICE thu thập host, srflx, relay và peer-reflexive candidate rồi kiểm tra các pair. |
| Có relay candidate nghĩa media chắc chắn đang đi qua TURN | Chỉ selected candidate pair cho biết đường thực tế được chọn. |
| TURN mã hóa end-to-end media | TURN chuyển tiếp packet; ứng dụng cần DTLS-SRTP hoặc cơ chế mã hóa phù hợp. |
| UDP hole punching hoạt động với mọi NAT | Mapping/filtering phụ thuộc NAT, CGNAT và firewall; có trường hợp cần relay. |
| STUN Binding thành công nghĩa ICE đã kết nối | Binding tới STUN server chỉ chứng minh đường đến server; peer connectivity check vẫn có thể thất bại. |
| UDP mapping tồn tại mãi sau lần gửi đầu | NAT state có timeout; cần checks/keepalive theo chính sách và giao thức. |

## 13. Tự kiểm tra

**Tình huống 1:** Peer A gửi STUN Binding request và nhận `XOR-MAPPED-ADDRESS`. Thông tin đó cho biết điều gì, và không chứng minh điều gì?

**Gợi ý:** Nó cho biết địa chỉ/port nguồn mà STUN server quan sát được cho giao dịch đó. Nó không chứng minh mapping giống hệt khi gửi đến peer hoặc firewall sẽ cho peer đi vào.

**Tình huống 2:** A và B đều có server-reflexive candidate nhưng connectivity checks trực tiếp thất bại. Bước tiếp theo của ICE là gì nếu relay candidate đã được thu thập?

**Gợi ý:** ICE tiếp tục thử candidate pair có relay. Nếu pair relay thành công và được nominate, dữ liệu đi qua TURN.

**Tình huống 3:** STUN server trả response bình thường nhưng peer B không nhận được packet từ A. Cần kiểm tra lớp nào?

**Gợi ý:** Kiểm tra NAT mapping/filtering, firewall, CGNAT và đường đi giữa hai peer. STUN response chỉ xác nhận đường đến STUN server.

**Tình huống 4:** Log cho thấy candidate pair `relay/relay` được chọn. Điều đó có nghĩa gì với latency và chi phí?

**Gợi ý:** Traffic đi qua TURN relay, tăng tải băng thông/CPU của relay và có thể thêm một chặng mạng; cần theo dõi vị trí relay và capacity.

**Tình huống 5:** UDP bị chặn trong mạng doanh nghiệp nhưng TURN qua TLS được phép. Ứng dụng có thể tiếp tục kết nối không?

**Gợi ý:** Có thể, nếu TURN server hỗ trợ transport đó và firewall cho phép kết nối. Đường relay thường có latency/overhead cao hơn direct UDP.

**Tình huống 6:** Sau một thời gian idle, phiên P2P mất media dù signaling vẫn hoạt động. Những trạng thái nào cần kiểm tra?

**Gợi ý:** Kiểm tra NAT mapping timeout, STUN consent freshness, ICE selected pair, TURN allocation/permission lifetime và refresh.

## Kết luận

UDP hole punching phối hợp các packet đi ra từ hai peer để tạo NAT state tương thích, nhưng chỉ hoạt động khi mapping và filtering behavior cho phép. STUN khám phá mapped address và hỗ trợ connectivity checks; TURN cung cấp relay khi direct path thất bại; ICE thu thập host/srflx/relay candidate, thử candidate pair và nominate đường hoạt động. Một Binding response từ STUN server không bảo đảm peer-to-peer thành công. Khi chẩn đoán, hãy xem candidate pair được chọn, log STUN/ICE, NAT/firewall behavior, TURN allocation và capture ở hai đầu. Thiết kế thực tế cần relay fallback, credential TURN ngắn hạn, consent freshness và bảo vệ media ở tầng ứng dụng.
