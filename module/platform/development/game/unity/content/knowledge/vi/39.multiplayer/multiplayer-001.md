# Lựa chọn mô hình client-server, host hoặc mô hình kết nối phù hợp trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, trò chơi được tạo từ scene, GameObject, prefab và hành vi C# với `MonoBehaviour`, rồi tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Khi chuyển sang **nhiều người chơi**, một thay đổi quan trọng xuất hiện: cùng một trận đấu phải có **trạng thái nhất quán giữa nhiều máy** trong điều kiện mạng không ổn định và mỗi máy có độ trễ khác nhau.

Bài thuộc chương **Trò chơi nhiều người**, với câu hỏi trung tâm: **nên dùng dedicated client-server, listen host, peer-to-peer hay một tổ hợp kết nối khác?** Lựa chọn này phải xuất phát từ quy mô trận, nhịp gameplay, yêu cầu chống gian lận, thiết bị, ngân sách vận hành và khả năng khôi phục khi mất kết nối. Không có một kiến trúc tối ưu cho mọi trò chơi Unity.

Sau bài, bạn có thể:

1. Phân biệt **topology kết nối**, **authority (quyền quyết định trạng thái)**, **transport** và các dịch vụ Lobby/Relay/Matchmaking.
2. Hiểu ưu điểm, giới hạn và chi phí của **dedicated authoritative server**, **listen server/host**, **peer-to-peer** và **turn-based/lockstep**.
3. Giải thích vì sao **Relay không tự biến host thành dedicated server**.
4. Chọn kiến trúc theo thể loại: co-op nhỏ, PvP cạnh tranh, mobile, casual async hoặc game nhiều người lâu dài.
5. Ước lượng băng thông khi chia sẻ trạng thái theo mô hình đơn giản, đồng thời nhận diện overhead và chi phí thực.
6. Hiểu tick, latency, jitter, prediction, interpolation, interest management và ownership.
7. Viết mã Unity C# để khởi tạo **Host/Client/Server** trong một phòng lab có **Netcode for GameObjects**.
8. Thiết kế xử lý NAT, ngắt kết nối, reconnect, host migration và bảo mật.
9. Xây ma trận kiểm thử đa thiết bị và lập quyết định kiến trúc có thể bảo vệ bằng dữ liệu.

## 1. Trước khi chọn mạng: mô tả trò chơi và các ràng buộc

Hãy xét ba sản phẩm giả định:

- **Game A:** co-op sinh tồn, tối đa 4 người, bạn bè mời nhau, chấp nhận trận kết thúc nếu người tạo phòng rời đi.
- **Game B:** đấu trường PvP 8 người, xếp hạng, vật phẩm có giá trị và kết quả phải được ghi nhận đáng tin cậy.
- **Game C:** chiến thuật theo lượt, người chơi gửi lệnh vài lần/phút; có thể chơi không đồng thời.

Tất cả đều là multiplayer, nhưng yêu cầu kết nối hoàn toàn khác nhau. Game A có thể bắt đầu với **listen host**; Game B thường có lý do mạnh để dùng **dedicated authoritative server**; Game C có thể dùng **dịch vụ trạng thái/lệnh bất đồng bộ** mà không cần một server simulation 60 tick/giây chạy liên tục.

### Bảng câu hỏi kiến trúc

| Câu hỏi | Vì sao ảnh hưởng lựa chọn |
| --- | --- |
| Có bao nhiêu người trong một trận? | 2, 4, 16, 100 người tạo khác biệt rất lớn về kết nối và băng thông |
| Có cạnh tranh/xếp hạng hay không? | Mức chống gian lận và khả năng kiểm toán kết quả khác nhau |
| Gameplay có phản hồi theo mili giây không? | FPS, fighting game, racing cần chiến lược latency khác turn-based |
| Có cần trận sống khi một người rời đi? | Listen host cần host migration/fallback hoặc chấp nhận kết thúc |
| Thiết bị có thể mở cổng mạng trực tiếp không? | NAT, CGNAT, firewall và mobile mạng di động làm kết nối khó |
| Người chơi ở nhiều khu vực địa lý không? | Cần chọn region, relay/edge và theo dõi RTT |
| Có lưu tiến trình và vật phẩm trên server không? | Quyền quyết định dữ liệu và xác thực không thể hoàn toàn dựa vào client |
| Đội ngũ vận hành có ngân sách/DevOps không? | Dedicated fleet, monitoring, scaling và incident response là chi phí thực |
| Có WebGL/mobile/console không? | Transport và mạng nền tảng có giới hạn khác nhau |
| Có chơi offline và mời bạn sau không? | Cần giải pháp chuyển vai trò và đồng bộ save/world state |

**Không chọn giải pháp chỉ vì nút “Start Host” hoạt động trong Editor.** Một bản prototype chạy localhost chưa chứng minh trò chơi kết nối được qua Internet, chống cheat, giữ trạng thái đúng hay chịu được mất mạng.

## 2. Bốn khái niệm dễ bị đánh đồng

Một thiết kế mạng thường có ít nhất bốn lớp khác nhau.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Topology** | Những máy nào giữ kết nối với nhau? | Client–dedicated server, client–listen host, peer mesh |
| **Authority** | Máy nào có quyền quyết định trạng thái cuối cùng? | Server-authoritative, host-authoritative, distributed authority |
| **Transport** | Bytes được gửi bằng cơ chế nào? | UDP-based transport, TCP, WebSocket, nền tảng relay |
| **Session services** | Người chơi tìm, tạo và tham gia trận bằng cách nào? | Lobby, matchmaking, identity, allocation, relay, presence |

Hai game cùng sử dụng UDP và cùng một framework networking có thể có **authority** rất khác nhau. Cũng có thể hai game đều dùng Relay nhưng một game do người chơi làm host, game kia dùng server được vận hành riêng.

### Một hành trình kết nối thực tế

```mermaid
flowchart TD
    A["Người chơi bấm Join"] --> B["Identity / authentication theo sản phẩm"]
    B --> C["Lobby hoặc matchmaking chọn phòng"]
    C --> D{"Trận được chạy ở đâu?"}
    D -->|"Dedicated"| E["Nhận endpoint hoặc allocation server"]
    D -->|"Listen host"| F["Nhận đường kết nối tới host"]
    F --> G{"Có đường mạng trực tiếp?"}
    G -->|"Có"| H["Kết nối theo transport"]
    G -->|"Không"| I["NAT traversal/Relay nếu được hỗ trợ"]
    E --> H
    I --> H
    H --> J["Handshake, version, connection approval"]
    J --> K["Đồng bộ trạng thái ban đầu"]
    K --> L["Nhận input, simulate, replicate, reconcile"]
```

Các bước có thể được ghép hoặc thay thế theo dịch vụ cụ thể; sơ đồ chỉ mô tả **những trách nhiệm cần giải quyết**. Có Lobby không có nghĩa engine đã đồng bộ Transform hay xử lý scene loading cho bạn.

## 3. Dedicated client-server: server tách khỏi máy người chơi

Trong mô hình **dedicated server**, một tiến trình được vận hành riêng nhận kết nối từ các client. Nếu dùng **server-authoritative simulation**, server quyết định trạng thái gameplay: vị trí hợp lệ, damage, inventory, spawn, điểm và thắng/thua.

```text
           Client A
              |
Client B -- Dedicated Server -- Client C
              |
           Client D

Server chạy riêng, không phải người đang chơi.
```

### Luồng xử lý một hành động

Ví dụ người chơi A bấm bắn:

1. **Client A** lấy input và có thể dự đoán hiệu ứng bắn tức thời để giảm cảm giác trễ.
2. Client gửi **yêu cầu hành động** kèm metadata cần thiết, không gửi “tôi đã hạ gục B, cộng 100 điểm”.
3. **Server** xác thực quyền hành động, đạn, cooldown và quy tắc va chạm theo simulation của nó.
4. Server cập nhật authoritative health/state.
5. Server gửi state/event cho các client quan tâm.
6. Client nội suy hoặc sửa dự đoán theo kết quả authoritative.

Điểm quyết định: **server không tin client về kết quả cuối cùng**. Client chỉ là nguồn input/request, có thể sai, đến muộn hoặc bị chỉnh sửa.

### Khi nào mô hình này phù hợp?

- PvP có cạnh tranh và thứ hạng.
- Game cần **trạng thái/trận sống độc lập** với một người chơi.
- Nhiều khu vực cần deploy server gần người chơi.
- Có tiến trình/vật phẩm cần được xác thực hoặc kiểm toán.
- Trận đông người hoặc có yêu cầu điều phối quy mô lớn.
- Cần chạy logic authoritative và audit logs do nhà phát triển kiểm soát.

### Ưu điểm và đánh đổi

| Ưu điểm | Đánh đổi |
| --- | --- |
| Không phụ thuộc người tạo phòng còn online | Chi phí máy chủ, mạng, điều phối instance |
| Quyền quyết định trạng thái tập trung | Phải vận hành bảo mật, backup, monitoring |
| Cơ hội kiểm soát cheat tốt hơn | Không tự chống mọi cheat; server validation phải được viết |
| Có thể chọn region/balancing | Player xa region vẫn có RTT cao |
| Dễ ghi nhận kết quả theo một nguồn xác thực | Cần thiết kế reconnect, persistence, recovery |
| Có thể chạy không có đồ họa player | Phải phân tách code client/server và tài nguyên không cần trên server |

**Dedicated không đồng nghĩa tự an toàn.** Một dedicated server cho client gửi RPC “AddGold(1000000)” rồi tin luôn vẫn có thể bị exploit. Quyền server phải đi kèm **validation nghiệp vụ**.

### Server build trong Unity

Với những workflow Unity hỗ trợ, có thể tạo build dành cho **dedicated/headless server** để bỏ rendering/audio không cần thiết. Tên tùy chọn/build profile, package và hỗ trợ platform thay đổi theo phiên bản. Riêng việc gọi `NetworkManager.StartServer()` trong Editor **chỉ tạo vai trò server của networking framework**, chưa tự deploy một dedicated process lên cloud.

Phải phân biệt:

- **StartServer:** bật vai trò network server.
- **Build dedicated server:** gói executable phù hợp để chạy không cần client render.
- **Allocate/deploy:** chuẩn bị máy/instance, mở endpoint, health check, scaling và shutdown.
- **Authentication/monitoring:** những hệ phục vụ vận hành thật.

## 4. Listen host: một người chơi vừa là client vừa là server

Trong mô hình **listen server** (thường gọi **host**), máy của một người chơi chạy cả **server simulation** và **local client**.

```text
  Host Player
  [Server + Local Client]
       /      |      \
  Client B  Client C  Client D

Host giữ quyền quyết định trận nếu là host-authoritative.
```

Đây là mô hình khác với một **dedicated server** dù đều có các client gửi input lên một authority.

### Điểm mạnh

- Có thể bắt đầu prototype/co-op nhỏ nhanh hơn.
- Không nhất thiết phải cấp một server process riêng cho mỗi phòng.
- Có thể có trải nghiệm tạo phòng/mời bạn quen thuộc.
- Với host-authoritative, logic gameplay có một nguồn quyết định thay vì mọi peer tự bỏ phiếu cho từng hành động.
- Thường phù hợp với trận ngắn giữa bạn bè khi sản phẩm chấp nhận giới hạn host.

### Giới hạn phải thiết kế từ đầu

**Host advantage:** host có đường local đến server simulation nên đường input/feedback khác với client ở xa. Trong game cạnh tranh, đây có thể là vấn đề công bằng.

**Host outage:** host mất mạng, khóa máy, app bị kill hoặc rời trận thì server simulation biến mất. Không tự có host migration.

**Host uplink:** host phải gửi state tới nhiều người khác; đường upload của mạng gia đình hoặc 4G có thể trở thành bottleneck.

**Trust:** người làm host kiểm soát máy có authoritative process; với một số mô hình, người đó có nhiều khả năng thao túng trạng thái hơn so với server do nhà phát triển vận hành.

**NAT:** client muốn kết nối trực tiếp tới host thường gặp NAT, CGNAT, firewall; cần relay hoặc cơ chế traversal phù hợp.

### Chọn host khi nào?

- Co-op 2–4 người với nhóm bạn tin cậy.
- Trận ngắn, không có thứ hạng/giải thưởng giá trị cao.
- Đội ngũ cần ra bản thử nghiệm sớm và đã quyết định rõ xử lý host disconnect.
- Mạng/transport có hỗ trợ Relay hoặc cấu hình kết nối đáng tin.
- Trò chơi có cơ chế lưu trạng thái để giảm hậu quả khi host thoát.

**Đừng chọn host chỉ để “miễn chi phí server”.** Relay, lobby, matchmaking, authentication và support vẫn có thể phát sinh chi phí; hosting cũng có chi phí trải nghiệm cho người chơi.

## 5. Peer-to-peer: các peer chia sẻ trực tiếp hoặc phân tán quyền

**Peer-to-peer (P2P)** có nhiều biến thể, không phải chỉ một kiến trúc duy nhất:

- **Full mesh:** mỗi peer duy trì kết nối với các peer còn lại.
- **Peer có authority phân tán:** các peer chịu trách nhiệm một phần trạng thái.
- **Deterministic lockstep:** các peer chia sẻ **lệnh/input theo tick**, tự mô phỏng cùng thế giới theo một thuật toán xác định, thường gặp trong chiến lược/RTS theo cách triển khai cụ thể.
- **Host-star nhưng truyền peer-oriented:** có thể được gọi P2P ở góc độ sản phẩm vì người chơi tự host, song topology lúc runtime gần với **client–listen server**.

### Full mesh khác host-star

Với `N` peer, full mesh có:

\[
\text{Undirected connections}=\frac{N(N-1)}{2}
\]

Ví dụ `N=6`:

\[
\frac{6\times5}{2}=15\ \text{kết nối hai chiều}
\]

Mỗi peer có 5 neighbor. Nếu gửi state riêng cho mọi peer khác, tổng số luồng dữ liệu hướng đi có thể tăng theo `N(N-1)`.

| Quy mô | Kết nối full mesh |
| ---: | ---: |
| 2 | 1 |
| 4 | 6 |
| 6 | 15 |
| 8 | 28 |
| 16 | 120 |

Đây là **số kết nối topology**, không phải số socket thực tế mà một framework bắt buộc tạo; transport có thể multiplex hoặc dùng relay. Ý nghĩa chính là mức tăng theo **bình phương quy mô** khiến full mesh ngày càng khó quản lý.

### Trường hợp P2P có thể phù hợp

- Một số game hai người hoặc ít người với cơ chế đồng bộ đặc biệt.
- Game chiến thuật lockstep có input ít và simulation **được thiết kế đủ deterministic**.
- Ứng dụng không yêu cầu authority trung tâm liên tục, đã có mô hình giải quyết xung đột.
- Hạ tầng mạng cho phép traversal/relay phù hợp và đội ngũ đủ khả năng xử lý consistency.

### Điểm dễ sai

**Hai máy đều chạy cùng Unity physics không mặc định deterministic tuyệt đối.** Floating-point, thứ tự callback, engine physics, platform, scheduling và random seeds có thể khiến simulation lệch nhau. Lockstep phải kiểm soát tính xác định rất chặt, đôi khi sử dụng simulation/custom math thay vì dựa vào Unity Physics thô cho state chính.

**P2P không tự miễn cheat.** Nếu một peer có quyền tuyên bố kết quả có lợi cho mình và các peer khác tin, gian lận rất dễ xảy ra. Các kỹ thuật xác minh hoặc đồng thuận có thể phức tạp hơn nhiều so với dùng server-authoritative.

## 6. Quyền quyết định trạng thái quan trọng hơn tên topology

Một câu hỏi quyết định là: **ai được phép nói “đây là trạng thái đúng của trận”?**

| Authority | Đặc điểm | Ví dụ/rủi ro |
| --- | --- | --- |
| **Server-authoritative** | Server quyết định trạng thái cuối; client gửi input/request | Thích hợp PvP nhưng cần validation và server resources |
| **Host-authoritative** | Host player vừa là server có quyền cuối | Co-op tiện, host advantage và host tampering |
| **Client-authoritative một phần** | Client có quyền quyết định một số state được giới hạn | Có thể cho cosmetic/UI, nhưng state nhạy cảm cần validate |
| **Distributed authority** | Trách nhiệm state phân tán giữa peers/entities | Cần giải quyết conflict, ownership changes và cheat |
| **Lockstep input-synchronized** | Đồng bộ command/tick; mỗi peer tính cùng simulation | Dễ lệch nếu không deterministic và xử lý packet loss tốt |

### Ownership không phải authority tuyệt đối

Trong nhiều networking frameworks, một đối tượng mạng có **owner** hoặc **client ID**. Điều đó có thể dùng để xác định ai được phép gửi một số input/RPC, nhưng không có nghĩa người đó **được phép sửa bất kỳ game state nào**.

Ví dụ nhân vật do Client A điều khiển:

- Client A có thể **sở hữu quyền điều khiển input**.
- Server vẫn có thể kiểm tra tốc độ di chuyển, giới hạn nhảy, hit, inventory và damage.
- Client A có thể dự đoán vị trí để tạo cảm giác điều khiển mượt.
- Khi server gửi state khác, client phải reconcile theo quy tắc.

**Đừng biến mạng thành cơ chế đồng bộ mọi `Transform.position` liên tục mà không định nghĩa luật.** Trước hết hãy vẽ sơ đồ trách nhiệm gameplay, rồi mới quyết định gì cần gửi.

### Bảng quyền mẫu cho game PvP

| Hành động | Client được gửi | Authority cần quyết định |
| --- | --- | --- |
| Đi sang trái | Input/tick + metadata | Server áp movement rules và state |
| Bắn | Yêu cầu bắn, aim/input phù hợp | Server kiểm tra cooldown/ammo/hit |
| Nhận damage | Có thể hiển thị hit feedback dự đoán | Server cập nhật health cuối |
| Nhặt vật phẩm | Yêu cầu tương tác | Server xác nhận vị trí/availability |
| Cộng tiền/xếp hạng | Không tự khai báo kết quả cuối | Server/backend tin cậy |
| VFX camera shake | Local cosmetic event | Client có thể quyết định hiển thị |

Sự tách biệt giữa **cosmetic** và **gameplay-authoritative** giúp tránh gửi các thông tin không cần thiết mà vẫn giữ an toàn logic.

## 7. NAT, firewall, Relay và đường kết nối thực tế

Một trò chơi hoạt động khi hai Player trên cùng LAN chưa chắc hoạt động qua Internet. Các máy gia đình/di động thường nằm sau **NAT**, đôi khi **carrier-grade NAT (CGNAT)**. Kết nối đến một host player có thể bị chặn vì không có đường inbound tới ứng dụng.

### Các lựa chọn kết nối

| Cơ chế | Vai trò | Giới hạn |
| --- | --- | --- |
| **Public endpoint/server IP** | Client kết nối đến máy chủ có địa chỉ/port khả dụng | Vận hành firewall, routing, DDoS và region |
| **Port forwarding** | Người host mở port trên router | Khó hướng dẫn đại trà, CGNAT không giải quyết |
| **NAT traversal / hole punching** | Cố tạo đường đi trực tiếp qua NAT | Không thành công với mọi NAT/firewall |
| **STUN-like discovery** | Phát hiện thông tin địa chỉ/ánh xạ mạng trong một số giao thức | Không tự thay thế TURN/relay khi direct thất bại |
| **Relay/TURN-like service** | Trung chuyển gói giữa các bên không có đường trực tiếp | Thêm độ trễ/chi phí băng thông, chưa phải authority |
| **Platform network service** | Dùng đường kết nối của nền tảng phân phối | Phụ thuộc SDK, quyền truy cập và policy |

**Relay là người chuyển dữ liệu**, không mặc định là tiến trình chạy AI, physics và quyết định damage. Trong trận listen-host qua relay, **host vẫn thường giữ authority**, còn relay chỉ giúp các peer gặp nhau qua Internet.

### Hai sơ đồ kết nối

```text
TRỰC TIẾP:                     QUA RELAY:

Client A ---> Host             Client A ---\
Client B ---> Host                        Relay ---> Host
Client C ---> Host             Client B ---/
                                     ...
Host quyết định gameplay            Host vẫn quyết định gameplay
khi dùng listen server.             nếu topology/authority không đổi.
```

Một dedicated server có thể dùng hạ tầng proxy/relay hoặc edge network riêng, nhưng việc có relay **không làm nó trở thành host player**, và một host player đi qua relay **không biến thành dedicated server**.

### Chọn region và kiểm tra độ trễ

Với dedicated server, thường chọn region sao cho độ trễ của cả nhóm chấp nhận được. Với host, host nằm tại nhà một người chơi; latency có thể **bất đối xứng**. Với relay, đường mạng có thể gồm nhiều chặng; phải đo RTT thực từ các location quan trọng thay vì coi relay luôn nhanh hơn hoặc luôn chậm hơn direct.

## 8. Transport: UDP, TCP, WebSocket và loại dữ liệu

**Transport** truyền bytes/gói, nhưng không quyết định toàn bộ gameplay replication.

| Đặc điểm | Gợi ý ứng dụng | Điều cần lưu ý |
| --- | --- | --- |
| **UDP-based game transport** | State snapshots tần suất cao, cần linh hoạt reliability | Phải xử lý ordering/loss/retransmit theo transport và message type |
| **Reliable ordered channel** | Inventory, mua vật phẩm, chat quan trọng, event có thứ tự | Head-of-line blocking/retransmission có thể tăng latency |
| **Unreliable sequenced/snapshot** | Vị trí/movement state mới nhất | Có thể bỏ snapshot cũ; cần interpolation và delta handling |
| **TCP/WebSocket** | Lobby/web services, một số target browser | Có semantics khác; xem latency và platform support |
| **HTTP request/response** | Account, matchmaking, lưu tiến trình, leaderboard | Không thay cho realtime gameplay stream nếu yêu cầu tick nhanh |

Không đồng nhất mọi snapshot là `unreliable` và mọi event là `reliable`: chẳng hạn **spawn/despawn** thường cần một đường đồng bộ đáng tin cậy, còn vị trí lặp có thể gửi snapshot không cần retransmit từng gói cũ. Quyết định cụ thể phụ thuộc framework, thiết kế reconciliation và tần suất.

### Unity Transport và framework replication

Trong hệ Unity, có thể gặp:

- **Unity Transport**: tầng truyền dữ liệu; tích hợp và khả năng relay/WebSocket phụ thuộc phiên bản/platform.
- **Netcode for GameObjects (NGO)**: framework network object, RPC/NetworkVariable và quản lý vai trò host/client/server cho workflow GameObject.
- **Netcode for Entities**: hướng ECS/data-oriented cho các yêu cầu và quy mô khác, có kiến trúc riêng.
- **Giải pháp bên thứ ba/custom**: có tradeoff tính năng, hỗ trợ, licensing, vận hành.

**Không có lựa chọn nào tự thay thế việc xác định authority, anti-cheat, session lifecycle và vận hành.** Trước khi chốt framework, hãy kiểm tra tính năng tương thích với **Unity version, package, transport, build target và đội ngũ**. Các API networking thay đổi theo bản phát hành; mã ở mục 11 là ví dụ cho workflow NGO hỗ trợ các phương thức vai trò cơ bản.

## 9. Tick, snapshot rate, latency và trải nghiệm người chơi

**Render frame rate** và **network simulation tick** là hai nhịp khác nhau.

Ví dụ:

- Game render ở **60 FPS**: khoảng 16,67 ms/frame nếu ổn định.
- Server simulation chạy **30 tick/s**: khoảng 33,33 ms/tick.
- Replication snapshot gửi **20 lần/s**: mỗi 50 ms một bản.

Không có yêu cầu mọi game phải dùng ba nhịp giống nhau. Tăng tick rate có thể làm phản ứng theo simulation chi tiết hơn nhưng cũng tăng CPU/network, và không loại bỏ RTT vật lý.

### Các yếu tố latency

| Khái niệm | Ý nghĩa |
| --- | --- |
| **RTT** | Thời gian một tín hiệu đi và quay về, đo theo điều kiện thực |
| **One-way delay** | Chiều đi đơn lẻ; không luôn bằng đúng RTT/2 |
| **Jitter** | Biến thiên thời gian đến của gói |
| **Packet loss** | Gói bị mất; cần chiến lược chịu mất theo loại message |
| **Simulation tick** | Khi server tính một bước trạng thái |
| **Interpolation delay** | Client giữ buffer để hiển thị trạng thái giữa các snapshots |
| **Prediction/reconciliation** | Client dự đoán và sửa về state authoritative |

### Một ví dụ interpolation

Nếu client nhận snapshot **20 Hz**, khoảng cách danh nghĩa là:

\[
\Delta t = \frac{1}{20}=0{,}05\text{ s}=50\text{ ms}
\]

Giữ một buffer khoảng **2 snapshots** tương đương **100 ms** dữ liệu để nội suy, trong giả định stream ổn định. Đó **không phải độ trễ mạng bắt buộc** hay thiết lập chuẩn cho mọi game. Jitter, packet loss và thiết kế interpolation có thể đòi buffer khác.

Client prediction giúp thao tác của **local player** có phản hồi sớm nhưng phải xử lý server correction. Với remote players, interpolation/extrapolation cần kiểm soát teleport, phanh, va chạm và chuyển trạng thái animation để không giật hình.

### Đồng bộ quá nhiều có thể làm trải nghiệm tệ hơn

Gửi Transform của 500 NPC ở 60 Hz tới mọi người không phải điều kiện để game “realtime”. Có thể:

1. Giảm snapshot rate cho NPC xa.
2. Chỉ gửi các object trong vùng **interest** của player.
3. Gửi delta so với state đã biết khi framework hỗ trợ và dữ liệu đủ ổn định.
4. Gửi event thay vì gửi trạng thái không đổi.
5. Dùng prediction/interpolation thay vì tăng tần suất gói vô hạn.

**Giảm bandwidth không được phá game rules.** Những state như damage, vật phẩm và thứ tự quan trọng vẫn phải giữ được tính đúng.

## 10. Ước lượng băng thông: dedicated, host và full-mesh

Để so topology, hãy bắt đầu bằng **một mô hình đơn giản có giả định rõ**.

Giả sử trận có:

- `N=6` người chơi.
- Mỗi người có **100 byte dữ liệu trạng thái hữu ích** trong một snapshot.
- Gửi trạng thái **20 lần/giây**.
- Mỗi client cần nhận trạng thái của **5 người còn lại**, không tính chính mình.
- Không tính headers, encryption, ACK, retransmission, fragmentation, lobby traffic, voice chat hay interest filtering.

### Dedicated authoritative server

Nếu server gửi trạng thái mỗi người tới mọi client khác, tổng **server egress**:

\[
B_{\text{server out}}=
N(N-1)\times P\times f
\]

Với `N=6`, `P=100` byte và `f=20`/s:

\[
B_{\text{server out}}=
6\times5\times100\times20
=60\,000\text{ byte/s}
\]

Tương đương **60 kB/s** (decimal), khoảng **58,6 KiB/s**, hoặc **480 kbit/s** dữ liệu payload server gửi. Nếu client chỉ gửi một bản state riêng mỗi tick thì aggregate ingress giả định:

\[
B_{\text{in}}=6\times100\times20=12\,000\text{ byte/s}
\]

Nhưng trong **server-authoritative game thật**, client thường gửi **input** nhỏ thay vì state đã quyết định; số inbound này chỉ là mô hình minh họa, **không phải công thức bắt buộc**.

### Full-mesh P2P

Mỗi người gửi `100×20=2.000 byte/s` tới **5 peer khác**:

\[
B_{\text{per peer upstream}}=
(N-1)Pf=5\times100\times20
=10\,000\text{ byte/s}
\]

Tổng payload upstream của sáu máy:

\[
B_{\text{mesh total}}=
N(N-1)Pf=60\,000\text{ byte/s}
\]

Bằng về **tổng payload trong mô hình giả định**, nhưng **nơi gánh chi phí khác**: P2P chia upload cho các peer, dedicated tập trung outbound ở server. Trên Internet thật, NAT, relay, congestion, reliability và các channel làm số liệu khác.

### Listen host

Nếu có một host và **5 remote clients**, host phải gửi đến năm remote. Trong mô hình mỗi remote nhận trạng thái của năm người khác:

\[
B_{\text{host outbound}}=
5\times5\times100\times20
=50\,000\text{ byte/s}
\]

Đây là **payload host gửi ra**, không tính input inbound, reliability overhead, voice, replication riêng cho mỗi client và các yêu cầu khác. Host không cần gửi gói tới chính local client qua Internet. Khác biệt **không có nghĩa host rẻ hơn chuyên biệt ở mọi hoàn cảnh**, vì host uplink, jitter và CPU còn phụ thuộc máy người chơi.

### Kết luận đúng từ bài toán

- Bandwidth tăng theo **số người cần thấy mỗi player**.
- Interest management có thể giảm payload lớn khi các player ở xa nhau.
- Server egress/host uplink thường quan trọng hơn chỉ số download của người chơi.
- Full mesh mở rộng kém về số kết nối khi `N` tăng.
- **Con số 60 kB/s chỉ là payload theory**, không phải dự báo hóa đơn cloud hay tốc độ Internet tối thiểu.

## 11. C# lab: khởi chạy NGO Host, Client hoặc Server

Để thấy vai trò khác nhau, có thể tạo một scene mạng đơn giản dùng **Netcode for GameObjects**. Ví dụ sau chỉ minh họa **start/stop role**; nó **không tự tạo Lobby, Matchmaking, Relay hay secure production session**.

### Yêu cầu trước khi chạy

1. Dự án Unity đã cài phiên bản **Netcode for GameObjects** và transport tương thích, ví dụ Unity Transport, theo bộ package của dự án.
2. Scene có GameObject `NetworkBootstrap` gắn `NetworkManager` và component transport được cấu hình theo phiên bản.
3. NetworkManager được cấu hình đúng **Network Prefabs/Player Prefab** nếu muốn spawn nhân vật.
4. Với LAN hoặc localhost, cấu hình endpoint server/host và port qua transport settings **trước khi gọi StartClient/StartHost/StartServer**.
5. Với Internet, cần thiết lập connection path (direct public endpoint, Relay hoặc dịch vụ mạng khác) theo nền tảng trước khi Start — đoạn code này không tự vượt NAT.
6. Chạy **mỗi instance với một vai trò**, không bấm nhiều nút khởi động trên cùng NetworkManager đang listening.

### Mã C#: `SessionRoleLauncher.cs`

```csharp
using Unity.Netcode;
using UnityEngine;

// Chỉ dùng làm launcher trong scene thử nghiệm.
// Địa chỉ/port/Relay và connection approval
// phải cấu hình riêng trước khi Start...().
public sealed class SessionRoleLauncher : MonoBehaviour
{
    [SerializeField] private NetworkManager networkManager;

    private void Awake()
    {
        if (networkManager == null)
            networkManager = NetworkManager.Singleton;
    }

    [ContextMenu("Networking/Start Host (lab)")]
    public void StartAsHost()
    {
        StartRole(Role.Host);
    }

    [ContextMenu("Networking/Start Client (lab)")]
    public void StartAsClient()
    {
        StartRole(Role.Client);
    }

    [ContextMenu("Networking/Start Server (lab)")]
    public void StartAsServer()
    {
        StartRole(Role.Server);
    }

    [ContextMenu("Networking/Stop Session (lab)")]
    public void StopSession()
    {
        if (networkManager != null &&
            networkManager.IsListening)
        {
            networkManager.Shutdown();
        }
    }

    private enum Role
    {
        Host,
        Client,
        Server
    }

    private void StartRole(Role role)
    {
        if (networkManager == null)
        {
            Debug.LogError(
                "Missing Netcode NetworkManager.", this);
            return;
        }

        if (networkManager.IsListening)
        {
            Debug.LogWarning(
                "NetworkManager is already active.", this);
            return;
        }

        // Transport, address, Relay, approval/identity:
        // cấu hình và xác thực ngoài ví dụ này.
        bool started;

        switch (role)
        {
            case Role.Host:
                started = networkManager.StartHost();
                break;

            case Role.Client:
                started = networkManager.StartClient();
                break;

            default:
                started = networkManager.StartServer();
                break;
        }

        if (!started)
        {
            Debug.LogError(
                "Failed to start networking role: " +
                role, this);
            return;
        }

        Debug.Log(
            "Networking role started: " + role,
            this);
    }
}
```

### Thử một lượt trên localhost/LAN

1. Mở hai hoặc nhiều instance game tương thích (Editor và build, hoặc hai Player build).
2. Cấu hình transport để **host/server bind** vào endpoint thích hợp; client dùng địa chỉ trỏ tới host/server. `127.0.0.1` chỉ phù hợp khi cả hai instance cùng máy, không phải địa chỉ bạn đưa cho bạn bè ở Internet.
3. Ở instance đầu, gọi `StartAsHost()`.
4. Ở instance thứ hai, gọi `StartAsClient()` với endpoint đã cấu hình.
5. Quan sát trạng thái connected của framework và thử spawn object mạng đúng quy tắc NGO. Chỉ log “Role started” **chưa chứng minh client đã kết nối thành công**.
6. Dừng host: quan sát client bị ngắt. Chưa có host migration thì trận **không tự chuyển host**.
7. Lặp với một instance gọi `StartAsServer()` và các instance khác `StartAsClient()`. Đây là **server role**, chưa chứng minh instance server là **dedicated cloud deployment**.
8. Đối chiếu quyền xử lý gameplay trong hai cấu hình.

### Những giới hạn phải ghi rõ

- NGO package/transport version có thể thay đổi API và quy trình build; hãy đối chiếu tài liệu của version trong project khi áp dụng.
- Demo không có **authentication, authorization, connection approval hoặc chống gian lận**. Không phát hành nguyên vẹn làm public game.
- `NetworkManager.StartHost` không cấu hình hoặc tạo Relay allocation; Relay cần setup/credentials riêng và xử lý lỗi join.
- `NetworkManager.StartClient` không tìm trận; address/session phải có trước.
- `StartServer` không tự tạo một headless server build. Muốn dedicated, phải triển khai executable/server container/instance độc lập.
- Khi dùng build server, không phụ thuộc scene UI/graphics/audio cho logic authoritative.
- Không tin lời gọi role từ UI public để quyết định quyền trên backend; quyền thật đến từ kết nối, server validation và identity.

## 12. C# mô phỏng: tính lượng payload theo topology

Một cách học hiệu quả là tính các con số **trước khi đo lưu lượng mạng thực**. Script thuần trong Unity dưới đây không mở socket và không đo packet on wire; nó chỉ tính theo mô hình N người, mỗi người gửi P byte trạng thái mỗi tick tới các người chơi khác.

Tạo `TopologyPayloadEstimator.cs`:

```csharp
using UnityEngine;

public sealed class TopologyPayloadEstimator : MonoBehaviour
{
    [SerializeField, Min(2)]
    private int players = 6;

    [SerializeField, Min(1)]
    private int bytesPerPlayerState = 100;

    [SerializeField, Min(1)]
    private int snapshotsPerSecond = 20;

    [ContextMenu("Networking/Estimate Payload")]
    public void Estimate()
    {
        int n = Mathf.Max(2, players);
        int p = Mathf.Max(1, bytesPerPlayerState);
        int hz = Mathf.Max(1, snapshotsPerSecond);

        // Double tránh integer overflow cho phép tính.
        double perSource = (double)p * hz;

        // Mỗi client nhận N-1 players khác.
        double dedicatedServerOut =
            (double)n * (n - 1) * perSource;

        // Full mesh: mỗi peer gửi tới N-1 peer khác.
        double meshUpstreamPerPeer =
            (n - 1) * perSource;

        // Host là một player; chỉ gửi cho N-1 remote.
        // Mỗi remote nhận N-1 state nguồn.
        double listenHostOut =
            (double)(n - 1) * (n - 1) * perSource;

        Debug.Log(
            "Dedicated server payload egress: " +
            dedicatedServerOut.ToString("F0") +
            " bytes/s", this);

        Debug.Log(
            "Full mesh per-peer payload upstream: " +
            meshUpstreamPerPeer.ToString("F0") +
            " bytes/s", this);

        Debug.Log(
            "Listen host payload upstream: " +
            listenHostOut.ToString("F0") +
            " bytes/s", this);
    }
}
```

### Giải thích giới hạn

- Công thức giả định mọi player đều gửi cùng một kích thước payload và đều cần thấy mọi player khác.
- Không tính server-generated entities, AI, projectiles, voice chat, packet headers, reliable retransmission hoặc encryption.
- Với authoritative server, client có thể chỉ gửi **inputs** nhỏ thay vì `P` bytes of final state.
- Interest management, delta compression, connection filtering hoặc nhiều snapshot types làm lượng dữ liệu thật khác xa.
- Chỉ số `bytes/s` là **decimal bytes/second**; muốn xem kbit/s, nhân 8 rồi chia 1.000.
- Bài toán không quyết định kiến trúc một mình; phải cân nhắc fairness, security, uptime và vận hành.

Dùng script làm **sanity check**, sau đó đo network profiler/packet capture và server metrics trên các build thật.

## 13. Lobby, matchmaking, Relay và server allocation không thay gameplay networking

Trong thiết kế sản phẩm, các trách nhiệm này thường thuộc **session control plane**:

| Dịch vụ | Chức năng | Không tự làm |
| --- | --- | --- |
| **Identity/authentication** | Xác định/kiểm tra người kết nối theo chính sách | Không tự kiểm tra damage hợp lệ |
| **Lobby/presence** | Hiển thị phòng, lời mời, người tham gia | Không nhất thiết chạy simulation |
| **Matchmaking** | Ghép người theo region, kỹ năng, chế độ, ping | Không tự gửi gameplay snapshots |
| **Dedicated server allocation** | Cấp một process/server instance và endpoint | Không tự viết game rules |
| **Relay** | Trung chuyển traffic khi các bên cần | Không tự sở hữu authoritative world |
| **Persistence/backend** | Lưu account, kết quả, inventory, tiến trình | Không tự làm realtime prediction |

### Hai luồng phổ biến

**Listen host qua Relay**

```text
Tạo Lobby → chọn Host → cấp đường Relay cho Host
→ các Client nhận thông tin Join → kết nối tới Host qua Relay
→ Host authoritative simulation → Client nhận snapshots
```

**Dedicated server qua Allocation**

```text
Matchmaking → cấp server instance tại region
→ các Client nhận endpoint/connection ticket
→ xác thực join → Server authoritative simulation
→ trận kết thúc: ghi kết quả rồi shutdown/recycle instance
```

Trong cả hai, cần thiết kế **client timeout, version mismatch, session expiry, quota, reconnection** và UX khi network lỗi. Không chỉ xử lý đường thành công.

## 14. Khi host thoát, mất mạng hoặc người chơi reconnect

Mất kết nối có nhiều nguyên nhân: Wi-Fi chuyển 4G, app background/suspend, router restart, timeout hoặc host thật sự rời trận. UX cần phân biệt các tình huống hợp lý.

### Với dedicated server

- Server tiếp tục tồn tại khi một client rời.
- Có thể giữ **session/player slot trong một khoảng thời gian** để cho reconnect.
- Client đăng nhập lại, xác thực, nhận authoritative snapshot mới và tái tạo UI/scene state.
- Server phải xử lý input cũ, duplicate requests và thời điểm client mất quyền điều khiển.
- Nếu **server process** chết, cần cơ chế match recovery khác; dedicated không có nghĩa server không bao giờ lỗi.

### Với listen host

Khi host biến mất, **authority và server simulation** có thể biến mất cùng lúc. Một sản phẩm có ba lựa chọn chính:

1. **Kết thúc trận:** thông báo rõ, giữ tiến trình hợp lệ, trở lại lobby.
2. **Host migration:** bầu/định người làm host mới, chuyển state và reconnect.
3. **Chuyển sang dedicated server:** đòi hỏi thiết kế hạ tầng và migration được chuẩn bị từ trước.

**Host migration không chỉ là chọn máy có ping thấp nhất.** Cần chuyển:

- Authoritative world snapshot và tick/version.
- Player identities, ownership và connection mapping.
- RNG state, timers, AI/spawn state và gameplay events đang chờ.
- State của physics hoặc dữ liệu cần tái tạo; không nhất thiết serialize mọi engine object.
- Các action đã commit và các action còn pending.
- Quy tắc tránh hai host cùng nhận mình authoritative (**split-brain**).

Nếu không có snapshot đủ mới/đáng tin hoặc giao thức đồng thuận phù hợp, migration có thể làm duplicate loot, rollback sai hoặc hai người có trạng thái khác nhau. Với game co-op nhỏ, **kết thúc phiên có thông báo rõ** đôi khi tốt hơn hứa một migration thiếu chắc chắn.

### Reconnect phải có kiểm tra an toàn

Không để client chỉ tự khai báo `playerId = 7` rồi chiếm quyền của người khác. Rejoin cần bằng chứng identity/ticket/session được server/backend kiểm tra, cùng hạn sử dụng và cơ chế chống replay theo thiết kế.

## 15. Dữ liệu gửi qua mạng: ưu tiên input, delta và interest

Một game networking hiệu quả không gửi toàn bộ scene hierarchy mỗi frame.

### Nguyên tắc tối thiểu

1. **Tách input và authoritative state.** Client gửi action/intention, authority xác nhận state.
2. **Định nghĩa tick/sequence.** Có cơ chế phát hiện gói cũ/trùng.
3. **Chọn replication granularity.** Player position, animation state, health, inventory và VFX không cần cùng tần suất.
4. **Interest management:** chỉ gửi đối tượng liên quan vị trí/team/visibility/gameplay của receiver.
5. **Delta và quantization:** gửi thay đổi có ích với precision đủ cho gameplay; chú ý resync khi mất baseline.
6. **Compression có giới hạn:** giảm payload nhưng không làm ngưỡng va chạm/damage sai.
7. **Reliable cho sự kiện quan trọng:** spawn/despawn, giao dịch, quyết định thắng/thua theo protocol cụ thể.
8. **Không tin client data.** Validate state transitions và quyền thao tác trên server.

### Ví dụ các tần suất để thử nghiệm

| Loại dữ liệu | Chính sách thử nghiệm | Tại sao |
| --- | --- | --- |
| Input player | Theo network tick hoặc input batching | Cần phản hồi và khả năng reconcile |
| Vị trí remote players | 10–30 snapshots/s tùy game | Nội suy giữa gói nhận |
| NPC xa | Tần suất thấp hoặc chỉ khi vùng interest | Giảm egress |
| Health change | Event/state theo thay đổi | Không gửi cùng giá trị mỗi tick nếu không cần |
| Animation emote/cosmetic | Event hoặc state transition | Có thể xử lý local visual |
| Inventory transaction | Reliable request/response và idempotency | Không mất hoặc nhân đôi vật phẩm |
| Voice chat | Kênh/codec riêng nếu game có | Audio realtime không giống state sync |

Những con số này **không phải khuyến nghị bắt buộc**. Game bắn súng, đua xe hoặc game theo lượt có yêu cầu khác; cần đo latency, packet loss và cảm giác điều khiển thực.

## 16. Bảo mật, chống cheat, quyền riêng tư và an toàn vận hành

Mọi client do người chơi kiểm soát đều **có thể bị sửa**. Không dùng client như nguồn chân lý cho dữ liệu có giá trị.

### Phân lớp kiểm soát

| Mục | Cách tiếp cận |
| --- | --- |
| **Identity/session ticket** | Xác thực và có hạn dùng; không hardcode secret quản trị trong client |
| **Connection approval** | Kiểm tra version, quyền vào trận, slot, region theo hệ thống |
| **RPC validation** | Server kiểm tra caller, object ownership, range, rate và gameplay preconditions |
| **Input sanitization** | Bounds, tick, sequence, tốc độ gửi và kích thước payload |
| **Authority** | Health, damage, inventory, score và xếp hạng do nguồn tin cậy quyết định |
| **Replay/idempotency** | Tránh request trùng gây nhân đôi tài nguyên |
| **Transport security** | Cấu hình mã hóa/xác thực theo transport/platform được hỗ trợ |
| **Abuse/rate limiting** | Tránh spam RPC, tạo phòng, join attempts và lỗi tài nguyên |
| **Observability** | Theo dõi disconnect reasons, tick drift, CPU, network egress và crash |
| **Privacy** | Thu telemetry cần thiết; không log token, email, IP thô hoặc nội dung chat tùy tiện |

**Dedicated server giảm một số cơ hội cheat, không bảo đảm chống mọi gian lận.** Aimbot, information exposure, account abuse hoặc khai thác lỗi logic server vẫn cần biện pháp riêng.

**Listen host làm trust boundary khó hơn**: nếu host độc lập chạy authoritative logic trên máy người chơi, không thể giả định host là đối tác đáng tin như một service do nhà phát triển vận hành.

### Về IP của người chơi

Khi kết nối trực tiếp hoặc dùng P2P, kiến trúc có thể làm lộ thông tin kết nối giữa peers; các dịch vụ relay có thể giúp hạn chế một số mức phơi lộ nhưng **không phải cam kết ẩn danh tuyệt đối**. Thiết kế privacy và platform policy cần được đánh giá theo đường truyền thực.

### Không gửi toàn bộ save và credential qua gameplay RPC

Game networking cần trao đổi trạng thái trận. Account credentials, cloud save payload, purchase receipt và API secrets nên xử lý ở boundary/endpoint được thiết kế tương ứng, với quyền truy cập và kiểm soát dữ liệu riêng.

## 17. Bảng quyết định theo các tình huống sản phẩm

| Tình huống | Lựa chọn đáng thử trước | Lý do | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| Co-op 2–4 người, nhóm bạn, trận ngắn | **Listen host** + Relay khi cần | Dễ khởi động, chi phí vận hành simulation thấp | Host disconnect, NAT, host uplink |
| PvP ranked 4–16 người | **Dedicated authoritative server** | Fairness và quyền ghi nhận kết quả | Server validation, region, scaling và chi phí |
| Game thế giới chung lâu dài | **Dedicated/server partitioning** | State cần sống ngoài máy người chơi | Persistence, zone transfer, recovery |
| Chiến thuật theo lượt không đồng thời | **Backend turn submission/state** | Không cần simulation liên tục 30–60 tick/s | Auth, turn order, concurrency/conflict |
| RTS deterministic lockstep nhóm nhỏ | **Input sync/lockstep** khi khả thi | Lượng input nhỏ, simulation trên peers | Determinism đa nền tảng, desync recovery |
| Party game casual 6 người | **Host hoặc dedicated nhỏ** tùy UX | Tradeoff vận hành và khả năng chịu host rời | Latency, trust, migration |
| Game mobile qua mạng di động | **Relay/dedicated path** tùy topology | NAT/CGNAT, network switching | Reconnect, data/battery, RTT |
| WebGL/browser | **Transport phù hợp browser** + authority phù hợp | Browser/transport constraints | WebSocket/WebTransport/API support thực |
| Competitive shooter với hit validation | **Dedicated authoritative** và client prediction | Fairness, server-side hit logic | Latency compensation, anti-cheat |
| Game không cho player host | **Dedicated hoặc async backend** | Vận hành tập trung | Server costs, availability và autoscaling |

Bảng là **gợi ý khởi đầu**, không phải quyết định thay cho game design. Một game 4 người vẫn có thể cần dedicated server nếu có xếp hạng/tiền thật; một game không cạnh tranh vẫn có thể chọn dedicated để hỗ trợ seamless reconnect.

### Một ma trận điểm thử nghiệm

Để so hai phương án, nhóm có thể chấm mỗi tiêu chí `1–5` theo mức **đáp ứng yêu cầu sản phẩm**, không theo danh tiếng công nghệ:

| Tiêu chí | Mô hình đo/đánh giá |
| --- | --- |
| **Gameplay fairness** | RTT/host advantage, server validation, exploit tests |
| **Host/network resilience** | Join success rate, reconnect, host disconnect |
| **Latency** | RTT p50/p95, packet loss, correction frequency |
| **Scale** | Players/session, CPU server, bytes/s, packet queue |
| **Operating cost** | Fleet, egress, relay, support và monitoring |
| **Development complexity** | Time-to-ship, maintenance, debugging |
| **Platform coverage** | Windows/macOS/Linux/Android/iOS/browser/console target |
| **Data safety** | Auth, persistence và khả năng audit state changes |

Không lấy điểm trung bình nếu có **điều kiện bắt buộc**: ví dụ “không cho host có quyền quyết định kết quả xếp hạng” có thể loại mô hình host-authoritative ngay từ đầu.

## 18. Kiểm thử topology trong Unity

Tạo scene `MultiplayerTopologyLab` với NetworkManager, player prefab mạng, nút gọi ba role của `SessionRoleLauncher` và màn UI hiển thị connection state/tick. Nếu có backend/relay, dùng **môi trường QA**, không test trên dữ liệu tài khoản thật.

### Ma trận tình huống

| Mã | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **MP-01** | Host và client cùng máy qua localhost | Join đúng phiên, spawn đúng |
| **MP-02** | Client trên máy khác cùng LAN | Transport endpoint đúng; không nhầm localhost |
| **MP-03** | Join qua Internet với NAT/CGNAT | Dùng đường kết nối/Relay đã hỗ trợ; có thông báo lỗi rõ |
| **MP-04** | Dedicated server process + hai clients | Server role ở process độc lập, clients đồng bộ |
| **MP-05** | Host tắt app giữa trận | Client nhận disconnect; không khẳng định tự migration |
| **MP-06** | Dedicated client mất mạng rồi reconnect | Reauth và nhận state đúng; input cũ không replay sai |
| **MP-07** | Packet loss 2–5% trong môi trường test | Gameplay chịu mất, không duplicate transaction |
| **MP-08** | RTT 100–250 ms + jitter | Prediction/interpolation đúng policy, có số đo latency |
| **MP-09** | Host vs remote client cùng thao tác | Đo và ghi nhận host advantage |
| **MP-10** | Chọn server region khác nhau | RTT/quality phù hợp, không mặc định region gần tên gọi |
| **MP-11** | Một client gửi input vượt giới hạn | Server reject/sanitize, không làm sai state |
| **MP-12** | Gửi RPC lặp/ngoài quyền sở hữu | Validation/rate limit phù hợp |
| **MP-13** | Spawn/despawn 100 objects/network interest | Không gửi/truy xuất state thừa và không mất ownership |
| **MP-14** | Client join muộn | Nhận initial snapshot trước khi chạy gameplay |
| **MP-15** | Scene change trong trận | Đồng bộ scene/objects, không orphan network instances |
| **MP-16** | Mismatched client build/version | Rejection/UX rõ, không crash/undefined state |
| **MP-17** | Audio/voice/VFX có bật/tắt | Không nhầm bandwidth gameplay với các traffic khác |
| **MP-18** | 6 players, 20 Hz, 100 byte/player | Đối chiếu payload estimator với network profiler |
| **MP-19** | Host migration (nếu sản phẩm cam kết) | Snapshot, authority transition và ownership nhất quán |
| **MP-20** | Build trên thiết bị đích, chạy 20–30 phút | RTT, bandwidth, CPU, pin/nhiệt và reliability đạt yêu cầu |

**Không đánh dấu MP-03/MP-04/MP-07/MP-19/MP-20 là PASS** nếu chưa có môi trường kết nối, server/relay hoặc thiết bị thực. Không suy kết quả Internet từ localhost, và không mô phỏng packet loss bằng cách đơn thuần làm chậm `Update`.

### Thu dữ liệu để ra quyết định

Ghi lại:

- Build ID, Unity version, transport/framework version và platform.
- Số player/instance, region, đường direct hay Relay.
- RTT/jitter/loss và session join success rate.
- Server/host CPU, network egress, update tick và backlog.
- Số resimulation/correction, teleport visual, disconnect reasons.
- Chi phí server/relay giả định theo **số giờ trận và băng thông**, sau đó thay bằng số đo thật.
- Cơ chế game bị ảnh hưởng: hit registration, inventory consistency, host advantage, UX reconnect.

## 19. Bài tập thực hành và tự đối chiếu

**Bối cảnh:** nhóm phát triển **GAME_UNITY** chuẩn bị hai chế độ:

- **Co-op:** 4 người cùng qua dungeon trong 20 phút, chơi với bạn bè, không có thứ hạng.
- **Ranked:** 8 người PvP, một trận khoảng 10 phút, phần thưởng/xếp hạng cần được server tin cậy ghi nhận.

Một prototype co-op đã chạy `StartHost` và `StartClient` trên hai máy cùng LAN. Nhóm muốn dùng Relay để chơi qua Internet. Đồng thời, nhóm đang cân nhắc dùng cùng kiến trúc host cho chế độ Ranked.

Bài toán bandwidth độc lập giả định có **6 người**, mỗi người tạo **100 byte state** mỗi snapshot, **20 snapshots/s**. Mọi người cần nhận state của năm người khác. Không tính headers, reliability, voice và các traffic khác.

### Nhiệm vụ

1. Xác định một topology/authority nên thử trước cho Co-op và Ranked; nêu ít nhất ba lý do cho từng lựa chọn.
2. Giải thích sự khác biệt giữa **Host, Dedicated Server, Relay, Lobby và Matchmaking** trong quá trình join.
3. Vì sao build chạy cùng LAN không chứng minh người chơi Internet có thể kết nối trực tiếp tới host?
4. Dùng `SessionRoleLauncher` và NGO làm một phiên thử: host+client, rồi server+hai client. Mô tả sự khác nhau khi host tắt ứng dụng.
5. Cho 6 player, tính số kết nối undirected của full-mesh.
6. Tính dedicated server egress payload theo giả định state mỗi người gửi đến 5 người khác.
7. Tính uplink payload của **mỗi peer** nếu full-mesh.
8. Tính uplink payload của listen host có **5 remote clients**, mỗi remote nhận state của 5 người khác.
9. Nếu gửi 20 snapshots/s, tính khoảng thời gian giữa hai snapshots và độ trễ buffer cho 2 snapshot.
10. Liệt kê input/action nào client có thể gửi và state nào phải được authority xác nhận cho PvP Ranked.
11. Đề xuất cách xử lý host disconnect trong Co-op; giải thích vì sao migration khó hơn chọn host mới.
12. Thiết kế tối thiểu các trường bug report khi thử NAT, packet loss, region và reconnect.
13. Chạy MP-01–MP-20 phù hợp và ghi rõ các test chưa đủ môi trường là **chưa kiểm chứng**, không tự điền PASS.

### Đáp án tự đối chiếu

**A. Co-op 4 người và Ranked 8 người nên chọn gì?**

Với Co-op nhỏ và trận ngắn, **listen host** là lựa chọn hợp lý để prototype khi đội ngũ chấp nhận host disconnect/host advantage, có Relay hoặc đường kết nối tin cậy và kiểm soát tiến trình. Với Ranked có kết quả cần tin cậy, **dedicated authoritative server** thường phù hợp hơn vì tránh host player tự quyết định kết quả và hỗ trợ kiểm soát cheat/ghi nhận thứ hạng. Đây là **lựa chọn có điều kiện**, phải xác minh chi phí/latency và platform.

**B. Relay có thay đổi authority không?**

Không tự động. Relay chỉ chuyển dữ liệu giữa các bên theo đường nối đã cấu hình; trong listen-host qua Relay, host vẫn thường là authority. Dedicated server cần **server simulation được vận hành độc lập**, không phải chỉ một join code Relay.

**C. Full mesh 6 người có bao nhiêu kết nối?**

\[
\frac{6(6-1)}{2}=\frac{30}{2}=15
\]

Đây là 15 cặp kết nối hai chiều theo mô hình toán học.

**D. Dedicated server egress payload?**

\[
6\times5\times100\times20
=60\,000\ \text{byte/s}
=480\ \text{kbit/s}
\]

Chưa có headers, retransmits hoặc compression.

**E. Uplink payload mỗi peer full-mesh?**

\[
5\times100\times20=10\,000\ \text{byte/s}
\]

Tổng sáu máy là `60.000 byte/s` trong giả định.

**F. Listen host upload payload có 5 remote clients?**

\[
5\times5\times100\times20
=50\,000\ \text{byte/s}
\]

Host không gửi một stream Internet riêng tới local player trong mô hình này. Input inbound và các loại gói khác chưa được tính.

**G. Snapshot 20 Hz và buffer 2 snapshot?**

Một snapshot mỗi `1/20 = 0,05` giây, tức **50 ms**; 2 khoảng snapshot tương đương **100 ms** trong mô hình đơn giản. Độ trễ thật còn phụ thuộc jitter, buffering và các bước simulation.

**H. Điều gì cần xác minh ở Ranked?**

Server xác thực input và điều kiện gameplay, damage, item pickup, score và thứ hạng. Client có thể dự đoán VFX/di chuyển local nhưng không tự tuyên bố kết quả cuối. Cần kiểm tra rate limits, phiên bản, ownership, latency, reconnect và logging.

**I. Host rời trận thì sao?**

Nếu chưa làm host migration, authority biến mất và client ngắt. Migration cần snapshot/tick, owner mapping, pending actions và cơ chế tránh hai host đồng thời; nếu sản phẩm chưa thể làm an toàn, nên kết thúc trận có thông báo và lưu tiến trình đúng chính sách.

## 20. Ghi nhớ

- **Topology, authority, transport và session services là bốn quyết định khác nhau.** Relay/Lobby/Matchmaking không tự cung cấp gameplay simulation.
- **Dedicated authoritative server** phù hợp hơn khi cần kết quả tin cậy, cạnh tranh, khả năng vận hành không phụ thuộc máy người chơi — đổi lại là chi phí và DevOps.
- **Listen host** phù hợp cho co-op nhỏ khi chấp nhận host advantage, phụ thuộc uplink và xử lý host disconnect.
- **P2P/full mesh** có số kết nối tăng gần bậc hai; lockstep chỉ phù hợp khi simulation đủ deterministic.
- **Client gửi input, authority xác nhận state gameplay.** Ownership không phải giấy phép tự chỉnh mọi state.
- **NAT/CGNAT và relay** quyết định join success trên Internet; thử localhost/LAN không đủ.
- **RTT, jitter, snapshot rate, prediction và interpolation** quyết định cảm giác realtime cùng với băng thông.
- **Chọn message type, reliability, delta và interest** giúp tránh đồng bộ toàn bộ scene mỗi frame.
- **Host migration và reconnect phải được thiết kế**, không tự xuất hiện khi bấm StartHost.
- **Đo trên build thật:** join success, server CPU, bandwidth, latency, fairness, security, retention và chi phí theo quy mô.

Câu hỏi cốt lõi trước khi chọn multiplayer architecture cho **GAME_UNITY** là: **“Ai giữ quyền quyết định trạng thái, các máy kết nối với ai, hệ thống còn hoạt động khi một người rời đi không, và ngân sách/độ trễ nào sản phẩm chấp nhận?”** Khi trả lời được bốn câu hỏi ấy, đội ngũ có thể chọn client-server, host hoặc kết nối phân tán theo bằng chứng thay vì chỉ theo cách dễ tạo phiên chạy đầu tiên.
