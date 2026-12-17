# Kiểm thử nhiều phiên, điều kiện mạng xấu và tải máy chủ

Một game Unity nhiều người chơi có thể hoạt động hoàn hảo khi chạy **Host + một Client trên localhost**, nhưng gặp lỗi nghiêm trọng ở môi trường thật: client vào muộn không thấy đối tượng đã spawn, gói tin đến trễ khiến vị trí giật lùi, reconnect tạo hai nhân vật, phòng A nhận sự kiện của phòng B hoặc máy chủ tụt nhịp mô phỏng khi nhiều người cùng bắn. Đây không phải những lỗi có thể phát hiện chỉ bằng việc bấm Play một lần trong Editor.

Bài thuộc chương **Trò chơi nhiều người** của **GAME_UNITY**, phạm vi phát triển và phát hành trò chơi với Unity: tổ chức Scene, GameObject/Prefab, lập trình hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là xây **chiến lược kiểm thử có thể tái hiện** cho ba lớp: **nhiều phiên và vòng đời kết nối**, **mạng kém (latency, jitter, loss, disconnect)**, **tải máy chủ (concurrency, network throughput, CPU/tick và memory)**.

Ví dụ sử dụng **Netcode for GameObjects (NGO)** cùng **Unity Transport (UTP)** vì chúng phù hợp workflow GameObject/MonoBehaviour. Các khái niệm áp dụng tương tự cho Mirror, FishNet hoặc một backend tùy chỉnh, nhưng **API và khả năng host migration, reconnect, lobby, load test** không mặc định giống nhau. Tên nút/công cụ có thể khác theo phiên bản Unity và package; hãy khóa version của dự án trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Host**, **Dedicated Server**, **Client**, **Player**, **Connection**, **Session/Match** và số lượng **server instance**.
- Thiết kế ma trận kiểm thử 1, 2, 4 và nhiều client với **join, late join, leave, reconnect, kick, timeout, server restart**.
- Chỉ rõ đâu là lỗi **replication/authority/ownership**, đâu là lỗi **session isolation**, đâu là lỗi **network transport**.
- Thiết lập kịch bản **delay, jitter, packet loss, lag spike, disconnect** bằng Unity Multiplayer Tools/Network Simulator và biết giới hạn của mô phỏng.
- Giải thích vì sao **RTT** khác one-way delay và vì sao một gói tin đáng tin cậy không có nghĩa “không có độ trễ”.
- Tạo Player/Server builds có tham số dòng lệnh cho nhiều tiến trình mà không mở nhiều bản Unity Editor thủ công.
- Viết probe ghi nhận số client đang kết nối, tổng join/leave và trạng thái heartbeat đồng bộ, không log spam mỗi packet.
- Thiết kế **bot/load-generator** có hành vi tương đương người chơi, tăng tải theo bậc và tránh gây nhiễu từ máy phát tải.
- Đo **server tick budget, p50/p95/p99, CPU, native/managed memory, bytes/s, packets/s, RTT và lỗi** theo cùng mốc thời gian.
- Thiết lập tiêu chí PASS/FAIL có số liệu, phân biệt ví dụ SLA với số liệu thực đo.
- Tái hiện lỗi trong CI và dọn trạng thái test: session IDs, cổng mạng, tiến trình, tài khoản test, log và tài nguyên server.

## 2. Định nghĩa topology trước khi bắt đầu

| Thuật ngữ | Nghĩa trong bài | Lỗi đo lường thường gặp |
| --- | --- | --- |
| **Host** | Một process vừa là server vừa là client. | Host local client có latency gần 0, không đại diện remote player. |
| **Dedicated Server** | Process chạy logic authoritative không cần giao diện render của người chơi. | Đo FPS Client rồi gọi đó là server capacity. |
| **Client** | Process/connection nhận state và gửi input theo protocol. | Một process có thể có bot logic khác người dùng thật. |
| **Player** | Nhân vật/tài khoản tham gia match, **không luôn bằng** số connection. | Reconnect có thể sinh client ID mới nhưng vẫn là cùng tài khoản. |
| **Session/Match** | Một vùng trạng thái gameplay có thành viên, luật và vòng đời riêng. | Hai room dùng chung static state, nhận chéo sự kiện. |
| **Connection** | Kênh transport có trạng thái connected/disconnected; có thể thay khi reconnect. | Dùng transport client ID làm player identity vĩnh viễn. |
| **Server instance** | Một tiến trình server chạy một hoặc nhiều match tùy kiến trúc. | 20 match không tự suy ra 20 server process. |
| **Tick rate** | Số lần cập nhật logic/network simulation mục tiêu mỗi giây, tùy hệ. | Nhầm network ticks với Render FPS hoặc `FixedUpdate`. |

```mermaid
flowchart LR
    subgraph LOCAL["Kiểm chức năng cục bộ"]
        H["Host"]
        C1["Client A"]
        C2["Client B"]
        H <--> C1
        H <--> C2
    end
    subgraph LOAD["Kiểm tải trên hạ tầng"]
        S1["Dedicated Server #1<br/>Match A"]
        S2["Dedicated Server #2<br/>Match B"]
        BOTS["N bot độc lập<br/>input / gameplay / transport"]
        BOTS --> S1
        BOTS --> S2
    end
```

**Bài lab không giả định NGO tự tạo phòng hoặc cung cấp matchmaking.** Tùy dự án, mỗi match có thể là một server process/cổng riêng hoặc nhiều match cùng nằm trong một service đã tự cài **session router và state isolation**. Unity Lobby/Relay/Matchmaker, authentication và game server orchestration nếu được dùng phải có test riêng theo integration contract.

### 2.1. Từ kết nối đơn tới nhiều phiên

1. **Host + Client** phát hiện lỗi replication/ownership sơ cấp.
2. **Dedicated Server + hai Client** phát hiện khác biệt host mode và headless, ai có quyền thay state.
3. **Client vào muộn** xác nhận initial snapshot và object spawn/state sau khi đã có hoạt động.
4. **Hai session đồng thời** kiểm cô lập người chơi, state, mạng và lifecycle.
5. **N client trên một server và nhiều server** đo capacity/scale, không chỉ tính đúng.

**Không gọi “nhiều người chơi” là “nhiều phiên” chỉ vì 4 cửa sổ Client cùng vào một phòng.** Để kiểm **session isolation**, ít nhất phải tồn tại hai room/match độc lập và có tác động gameplay khác nhau giữa chúng.

## 3. Tổ chức môi trường và cấu hình thử nghiệm

Một môi trường kiểm thử tốt phải trả lời được **ai chạy ở đâu, cấu hình gì và cách tái hiện**.

```text
MultiplayerLab/
  Unity Project
    Scenes/
      NetworkTestScene.unity    <- NetworkManager + NGO objects
    Scripts/
      NetworkRoleBootstrap.cs   <- launch role bằng CLI/UI
      NetworkSessionAudit.cs    <- audit join/leave
      SessionHeartbeat.cs       <- kiểm replication đơn giản
  Test configuration
    build-id, NGO/UTP/Tools versions
    server ports, session IDs, build target
    scenario ID, network profile, random seed
  Outputs ngoài game
    server.log / client-A.log / client-B.log
    profiler capture / network trace / pass-fail report
```

Đây là **sơ đồ bố trí cho bài tập**, không yêu cầu tạo các thư mục/tệp mới ngoài nội dung kiến thức hiện tại.

### 3.1. Công cụ theo lớp thử

| Mục tiêu | Công cụ phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Thử nhanh hai–bốn player | **Multiplayer Play Mode** (một Editor + các virtual/editor Players). | Hỗ trợ số lượng nhỏ, **không dùng để kết luận sức tải**. |
| Thử nhiều tiến trình cùng máy | Nhiều **standalone Player** và server build. | CPU/RAM máy phát Client có thể là nút thắt; cùng localhost không mô phỏng Internet. |
| Tạo mạng kém | **Network Simulator** của Multiplayer Tools trên UTP, hoặc network shaping ngoài. | Xác định **mỗi chiều**, cấu hình và tính năng công cụ đang thực sự hỗ trợ. |
| Xem gói/traffic NGO | **Network Profiler**, **Runtime Net Stats Monitor**, các UTP metrics tương thích version. | Đo packet/counter phát sinh khi bật profiler có overhead. |
| Xem main/worker/render/server workload | **Unity Profiler CPU/Memory**, Development Player. | Đừng gộp EditorLoop vào CPU server. |
| Chạy server headless | **Dedicated Server Build Target** (Build Profiles). | Không tự tạo hệ match/reconnect/autoscale; chỉ tạo player optimized cho server. |
| Kiểm tải lớn | Bot/load generators nhiều tiến trình/máy, orchestration, log/metrics. | Bot phải gửi **traffic giống gameplay**, không chỉ kết nối rồi đứng yên. |

Phiên bản **Multiplayer Play Mode** khác nhau có giới hạn triển khai khác nhau; các phiên bản phổ biến hỗ trợ **tối đa bốn Editor Players cục bộ**, còn các bản mới có cách thêm built Player riêng. Đọc đúng docs của package đang cài, **không nhân 4 virtual players thành kết luận về 400 client**.

### 3.2. Trước mỗi run cần khóa thông tin

| Metadata | Ví dụ cần lưu | Lý do |
| --- | --- | --- |
| Build/version | commit hash, Unity Editor, NGO, UTP, Multiplayer Tools versions. | Khác RPC/replication pipeline giữa package versions. |
| Vai trò | Server / Host / Client, instance ID, port. | Không nhầm output các tiến trình. |
| Session | `match-A`, `match-B` hoặc ID test riêng. | Kiểm không có state cross-room. |
| Network | Delay, jitter, loss, disconnect thời điểm nào, chiều nào. | Cùng “ping 200 ms” có thể có jitter và loss khác. |
| Gameplay | Scene, số avatar/NPC, tick rate, spawn frequency, action rates. | Server load phụ thuộc hành vi, không chỉ client count. |
| Hạ tầng | Số core, RAM, region, virtual machine/container, server OS. | Để so capacity giữa run. |
| Seed/time | Random seed, start timestamp UTC/monotonic cho đo thời gian. | Dễ tái hiện và correlate log. |

**Tài khoản test phải riêng biệt**, token/auth secrets không ghi nguyên văn vào log. Có thể hash/ẩn định danh khi cần correlate, không đưa thông tin thật của người chơi vào test report.

## 4. Kiểm thử vòng đời kết nối và nhiều phiên

Không chỉ hỏi “connect được không?”, mà phải kiểm **chuỗi trạng thái**:

```text
Disconnected
   | StartClient / login (nếu có)
   v
Connecting -> Authenticated/Approved -> InSession
   |                                   |
   | timeout/denied                    | Network interruption
   v                                   v
Failed/Rejected                    Reconnecting
                                       |
                            success / timeout / leave
                                       v
                               InSession / Disconnected
```

Các trạng thái `Authenticated/Approved` hoặc `Reconnecting` là **khái niệm của game/service**, không phải tất cả đều có sẵn như một state machine mặc định của NGO. NGO có các network callbacks; app cần định nghĩa luật đăng nhập, timeout, reconnect token, resume state và UI.

### 4.1. Những ca không được bỏ qua

| Ca | Hành động | Kỳ vọng gameplay/server | Quan sát |
| --- | --- | --- | --- |
| C01 | Client A kết nối server rỗng. | A vào đúng session, có đúng một avatar. | Client ID, player ID, spawn count. |
| C02 | Client B vào sau A. | A/B cùng thấy state authoritative. | Object IDs/HP/score so với server. |
| C03 | Client C join giữa trận. | C nhận initial state hiện tại, không reset trận. | Late-join snapshot, active match phase. |
| C04 | B leave sạch (`Shutdown`). | B biến mất/được xử lý theo chính sách; A vẫn chơi. | Disconnect callback, object ownership. |
| C05 | B mất mạng đột ngột. | Timeout/reconnect path hữu hạn; không treo slot mãi. | Timeout, cleanup deadline. |
| C06 | B reconnect dùng identity hợp lệ. | Cùng account được xử lý theo chính sách; không duplicate avatar. | New connection ID vs stable player ID. |
| C07 | B reconnect bằng token hết hạn/sai. | Từ chối đúng, không chiếm quyền avatar cũ. | Approval/authorization result. |
| C08 | Server restart/crash. | Client hiển thị trạng thái kết thúc/mất kết nối hoặc resume theo thiết kế. | Recovery, server process logs. |
| C09 | Host mất kết nối/đóng app. | Match xử lý theo luật host migration/disconnect của **sản phẩm**. | Không giả định NGO tự host-migrate. |
| C10 | A/B ở match-A; C/D ở match-B. | Chat/score/spawn của A **không** xuất hiện ở B. | SessionId trên mỗi event/object. |
| C11 | 2 client dùng trùng stable player ID. | Có chính sách 1 login hay multi-device rõ ràng. | Server dedupe/kick/replace. |
| C12 | Hàng loạt join/leave trong 30 s. | Không leak player objects, listeners, room slots. | Active/peak count, memory trend. |

**Chỉ test callback connect/disconnect chưa đủ.** Một lần NGO connection thành công có thể xảy ra trước khi **scene sync, player spawn, inventory initialization hoặc gameplay ready** hoàn tất. Nên có state ứng dụng `ReadyInMatch` hoặc nhận ACK sau khi trạng thái thiết yếu đã đồng bộ, rồi mới chấp nhận hành động của người chơi.

### 4.2. Session isolation: kiểm thật bằng hai phòng

Thiết kế một kiểm thử độc lập:

1. Tạo **match-A** và **match-B** với **session ID khác nhau**, mỗi match có server/route phù hợp.
2. A1, A2 kết nối A; B1, B2 kết nối B.
3. A1 nhặt vật phẩm `item-42`, khiến tổng điểm A tăng 10; B1/B2 không thấy event đó.
4. B1 spawn enemy `enemy-7` chỉ trong match-B; A1/A2 không nhận object/event.
5. Ngắt A2 và reconnect vào match-A; A2 không bị đưa nhầm vào B.
6. Shutdown match-A, kiểm B tiếp tục hoạt động không đổi state, không mất connection.

**Server identity không thay thế session identity.** Nếu một server process chứa nhiều matches, mỗi message phải được route theo match và được server kiểm tra quyền. Nếu một process chỉ phục vụ một match, cần test cách mapping session → endpoint và cleanup process.

## 5. Kiểm thử mạng xấu: định nghĩa điều kiện trước khi bấm mô phỏng

| Tham số | Đơn vị/ý nghĩa | Triệu chứng cần kiểm |
| --- | --- | --- |
| **One-way delay** | ms cho một chiều truyền. | Input tới server chậm; state trả về trễ. |
| **RTT** | ms đi và về, gồm queue/process/network. | Không đơn giản bằng delay một chiều. |
| **Jitter** | Biến thiên độ trễ theo thời gian. | Interpolation bị rung/đứt nhịp. |
| **Packet loss** | % packet bị bỏ; thường theo chiều/loại traffic. | State updates mất; reliable retransmit gây chờ/burst. |
| **Out-of-order** | Packet tới không theo thứ tự gửi trên kênh/path tương ứng. | State cũ ghi đè state mới nếu không có sequence/timestamp. |
| **Duplicate** | Nhận lặp message/command theo tính chất protocol/retry. | Award/transaction bị xử lý hai lần nếu thiếu idempotency. |
| **Disconnect/partition** | Không truyền được dữ liệu trong một khoảng thời gian. | Timeout, reconnect, authority cleanup và UI. |
| **Bandwidth cap** | Kbit/s hoặc MiB/s, tùy hướng. | Queue tăng, congestion, stale snapshots. |

**Network Simulator** trong Unity Multiplayer Tools hỗ trợ delay, jitter, packet loss, lag spike và disconnect theo cấu hình UTP. **Không tự giả định** nó mô phỏng chính xác mọi kiểu **reorder/duplicate/bandwidth throttle/NAT/firewall**; dùng network shaper/proxy chuyên dụng khi test yêu cầu và kiểm hiệu lực trên đúng transport pipeline.

### 5.1. Các profile đề xuất để thực hành — không phải giá trị Unity mặc định

| Profile đề xuất | Delay mỗi chiều | Jitter | Loss | Thêm biến cố | Mục tiêu |
| --- | ---: | ---: | ---: | --- | --- |
| **N0 — Baseline** | 0–10 ms | 0–2 ms | 0% | Không | Kiểm đúng chức năng và thiết lập nền. |
| **N1 — Tương đối tốt** | 30 ms | 10 ms | 1% | Không | Kiểm prediction/interpolation thông thường. |
| **N2 — Mạng di động xấu** | 120 ms | 40 ms | 5% | Không | Quan sát input delay, retries, smoothing và UI. |
| **N3 — Bất ổn** | 200 ms | 80 ms | 10% | Spike +600 ms trong 3 s | Kiểm queue, stale state và recovery. |
| **N4 — Mất kết nối** | Như N2 | Như N2 | 100% trong 5 s | Khôi phục mạng | Test timeout/reconnect/room cleanup. |
| **N5 — Bất đối xứng** | Upstream 180 ms, downstream 30 ms | Khác nhau | 4%/0% | Không | Kiểm client input lên server khác server state xuống client. |

Các giá trị trên là **kịch bản luyện tập**, cần điều chỉnh theo quốc gia/thiết bị/loại game và công cụ hỗ trợ. Khi simulator áp dụng cùng một độ trễ **30 ms ở cả hai chiều**, RTT cơ bản có thể tăng xấp xỉ **60 ms cộng thời gian xử lý**, không nhất thiết chính xác bằng 60 ms. Đo RTT trên kết nối thực rồi mới kết luận profile đã được áp dụng đúng.

### 5.2. Reliable không đồng nghĩa mọi packet “không thể mất”

- **Reliable ordered:** transport có thể gửi lại packet bị mất, bảo đảm theo contract của channel/connection khi kết nối còn hoạt động, nhưng tăng latency, có thể chặn các message phía sau trong stream (head-of-line).
- **Unreliable:** snapshot vị trí mới có thể thay snapshot cũ; packet mất thường được bỏ qua, không nên yêu cầu mọi tick phải tới.
- **Across channels:** không tự giả định thứ tự toàn cục giữa mọi message loại reliable/unreliable khác nhau.
- **Disconnect:** mọi bảo đảm giao nhận đều có giới hạn khi kết nối đứt, timeout hoặc process crash.

**Một input quan trọng phải được xác nhận bởi authoritative server** thay vì coi “đã gọi Send” là hành động đã được game xử lý. Khi retry những lệnh không idempotent như dùng vật phẩm/thưởng tiền, dùng **request ID / sequence / server-side deduplication** để không xử lý trùng.

### 5.3. Snapshot cũ đến muộn

Nếu Client nhận các trạng thái vị trí `seq=52` trước `seq=51` trên một đường gửi không đảm bảo thứ tự, nó **không được áp trạng thái 51 để làm vị trí giật lùi**. Quy tắc phía Client thường gồm kiểm `serverTick/sequence`, đặt dữ liệu vào interpolation buffer theo tick và bỏ dữ liệu quá cũ theo chính sách.

**Không đơn giản bỏ tất cả packet đến muộn:** nhiều game sử dụng snapshot buffer phục vụ interpolation, prediction và reconciliation. Quy tắc phải xác định rõ thứ tự, horizon, jitter buffer và khi nào cần resync.

## 6. Unity Multiplayer Play Mode và Network Simulator: dùng đúng việc

### 6.1. Multiplayer Play Mode cho kiểm chức năng

1. Cài **Multiplayer Play Mode** từ Package Manager theo Unity version tương thích.
2. Mở cấu hình Multiplayer Play Mode và tạo các Virtual/Editor Players (tên chức năng thay đổi theo package).
3. Chạy **Host + Client A + Client B** để kiểm spawn, ownership, RPC/NetworkVariable và late join.
4. Đổi role thành **Dedicated Server process + các Client Player** khi cần xác minh headless mode.
5. Khi debug, nhìn riêng log của từng Player; không coi log của Editor chính là log đại diện mọi client.

Multiplayer Play Mode có giới hạn về số lượng Editor Player và tài nguyên máy. **Không dùng để kiểm hiệu năng nhiều trăm kết nối**, không dùng kết quả localhost để khẳng định Internet RTT hoặc băng thông.

### 6.2. Network Simulator/Multiplayer Tools

1. Kiểm package **Multiplayer Tools**, **Netcode for GameObjects**, **Unity Transport** tương thích với dự án.
2. Thêm hoặc cấu hình **Network Simulator component/preset** theo hướng dẫn đúng package (có thể cần một GameObject tồn tại xuyên Scene).
3. Chạy profile **N0**, chụp baseline Network Profiler và xác nhận gameplay đúng.
4. Chuyển **N1 → N2 → N3**, quan sát latency, jitter, packet loss, timeout; kiểm Client lẫn Server nếu pipeline/setting yêu cầu.
5. Thực hiện N4/lag spike ở mốc thời gian rõ ràng; ghi khi ngắt, khi bắt đầu reconnect, khi trở lại `ReadyInMatch`.
6. Tắt simulator/hoàn nguyên profile sau test để không làm nhiễm run kế tiếp.

**Các thông số simulator được áp qua UTP simulator pipeline stage** khi cấu hình hỗ trợ; hãy đo hoặc kiểm setting thực tế, không chỉ nhìn preset được chọn. Một số yếu tố như NAT, mobile handover hoặc bandwidth bottleneck của ISP cần thử trên thiết bị/mạng thật và công cụ khác.

## 7. Thực hành — Scene và các vai trò chạy

Tạo Scene `MultiplayerTestScene`:

```text
MultiplayerTestScene
├── NetworkManager                      (Unity.Netcode.NetworkManager)
│   ├── UnityTransport                  (component)
│   ├── NetworkRoleBootstrap            (script ở mục 8)
│   └── NetworkSessionAudit             (script ở mục 9)
├── SessionHeartbeat                    (NetworkObject + script mục 10)
└── Canvas
    ├── Start Host button
    ├── Start Server button
    ├── Start Client button
    └── Shutdown button
```

Đảm bảo **Netcode for GameObjects** và **Unity Transport** được cài và cấu hình cho `NetworkManager.NetworkConfig`. Đặt **Player Prefab** có `NetworkObject` nếu muốn test player spawn; tránh tạo hai NetworkManager trong một Player. `SessionHeartbeat` là một **in-scene NetworkObject** do Netcode scene management hỗ trợ; xác nhận scene synchronization / in-scene placed objects được cấu hình phù hợp và Scene nằm trong build list.

Để kiểm session isolation thật, chạy **hai server độc lập** với hai cổng khác nhau (ví dụ 7777 và 7778) hoặc dùng backend multi-room thực tế của dự án; không cố gọi `StartServer` hai lần trên cùng một NetworkManager.

### 7.1. Cấu hình role và cổng

| Tiến trình | `--net-role` | `--net-address` | `--net-port` | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Server A | server | 127.0.0.1 | 7777 | Match A trong lab localhost. |
| Client A1 | client | 127.0.0.1 | 7777 | Vào A. |
| Client A2 | client | 127.0.0.1 | 7777 | Vào A muộn hơn. |
| Server B | server | 127.0.0.1 | 7778 | Match B độc lập. |
| Client B1 | client | 127.0.0.1 | 7778 | Vào B; không thấy object A. |

**127.0.0.1 chỉ dùng khi server và client ở cùng máy**. Khi server nằm ở máy khác, client phải dùng địa chỉ IP/DNS phù hợp và phải mở đúng firewall/port, hoặc dùng Relay/Lobby theo kiến trúc thực tế. Đừng dùng địa chỉ loopback để test traffic qua Internet rồi cho rằng network chưa hoạt động.

## 8. Code 1 — `NetworkRoleBootstrap.cs`: chạy Server/Host/Client

Script dưới đây nhận role từ UI hoặc từ command line. Đây là **harness test cơ bản**, không thay thế login, Relay configuration, connection approval hay orchestration production.

```csharp
using System;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

public sealed class NetworkRoleBootstrap : MonoBehaviour
{
    [SerializeField] private NetworkManager manager;
    [SerializeField] private UnityTransport transport;
    [SerializeField] private string serverAddress = "127.0.0.1";
    [SerializeField] private ushort port = 7777;

    private void Awake()
    {
        if (manager == null)
            manager = GetComponent<NetworkManager>();
        if (transport == null)
            transport = GetComponent<UnityTransport>();
    }

    private void Start()
    {
        // Các option --net-* là quy ước của bài lab,
        // không phải option mặc định của Unity Player.
        string role = FindArg("--net-role=");
        if (string.IsNullOrEmpty(role))
            return; // Cho phép chọn role bằng UI.

        string addressArg = FindArg("--net-address=");
        if (!string.IsNullOrEmpty(addressArg))
            serverAddress = addressArg;

        string portArg = FindArg("--net-port=");
        if (ushort.TryParse(portArg, out ushort parsed) &&
            parsed > 0)
            port = parsed;

        if (string.Equals(role, "server",
                StringComparison.OrdinalIgnoreCase))
            StartServer();
        else if (string.Equals(role, "host",
                StringComparison.OrdinalIgnoreCase))
            StartHost();
        else if (string.Equals(role, "client",
                StringComparison.OrdinalIgnoreCase))
            StartClient();
        else
            Debug.LogError("Unknown --net-role: " + role);
    }

    private static string FindArg(string prefix)
    {
        string[] args = Environment.GetCommandLineArgs();
        foreach (string arg in args)
        {
            if (arg.StartsWith(prefix,
                StringComparison.OrdinalIgnoreCase))
                return arg.Substring(prefix.Length);
        }
        return null;
    }

    private bool CanStart()
    {
        if (manager == null || transport == null)
        {
            Debug.LogError(
                "Missing NetworkManager / UnityTransport.", this);
            return false;
        }
        if (manager.IsListening)
        {
            Debug.LogWarning(
                "Network session already running.", this);
            return false;
        }
        return true;
    }

    public void StartServer()
    {
        if (!CanStart()) return;

        // Lắng nghe trên các interface; địa chỉ kết nối
        // cho client được cấu hình riêng.
        transport.SetConnectionData(
            serverAddress, port, "0.0.0.0");

        if (!manager.StartServer())
            Debug.LogError("StartServer failed.", this);
    }

    public void StartHost()
    {
        if (!CanStart()) return;
        transport.SetConnectionData(
            serverAddress, port, "0.0.0.0");

        if (!manager.StartHost())
            Debug.LogError("StartHost failed.", this);
    }

    public void StartClient()
    {
        if (!CanStart()) return;
        transport.SetConnectionData(serverAddress, port);

        if (!manager.StartClient())
            Debug.LogError("StartClient failed.", this);
    }

    public void Shutdown()
    {
        if (manager != null && manager.IsListening)
            manager.Shutdown();
    }
}
```

### 8.1. Cách sử dụng

Gắn component cùng GameObject với NetworkManager/UnityTransport, kéo bốn public methods vào **Button.onClick**. Hoặc chạy build có tham số (tên executable tùy platform):

```text
Server.exe --net-role=server --net-port=7777
Client.exe --net-role=client --net-address=127.0.0.1 --net-port=7777
Client.exe --net-role=client --net-address=127.0.0.1 --net-port=7777
```

Muốn tạo phòng B trên máy lab, khởi chạy **một server khác** với `--net-port=7778` và Client B trỏ tới 7778. **Không dùng hai server cùng bind một cổng/IP**, trừ khi có cơ chế socket sharing/balancer được thiết kế riêng.

**Lưu ý version:** `UnityTransport.SetConnectionData` và NGO `NetworkManager.StartHost/StartServer/StartClient` là API của workflow NGO/UTP; kiểm phiên bản đang cài. Nếu dùng **Relay**, không gọi SetConnectionData kiểu direct-IP rồi kỳ vọng tự đi qua Relay; phải cấu hình transport bằng thông tin Relay allocation/join tương ứng.

### 8.2. Không coi role launcher là cơ chế production

- `StartServer()` không tự tạo lobby/match ID, không tự chạy authentication hoặc connection approval.
- `Shutdown()` không tự lưu kết quả trận, chuyển người chơi sang server khác hoặc dọn mọi gameplay singleton.
- Một client ở `Connected` có thể vẫn đang sync Scene/Asset; UI cần state `ReadyInMatch`.
- Trong dedicated server build (Build Profile **Server**, ví dụ Linux Server), role nên được truyền/đọc từ cấu hình khởi chạy; dedicated build **không** tự gọi `NetworkManager.StartServer` nếu game không lập trình.

## 9. Code 2 — `NetworkSessionAudit.cs`: theo dõi join/leave đúng phạm vi

Chỉ đếm kết nối là **kiểm tra tầng thấp** nhưng rất hữu ích khi phát hiện rò slot, duplicate callback hoặc tải kết nối tăng. Probe dưới đây chỉ ghi nhận sự kiện trên **server** và lấy snapshot số connection theo chu kỳ; không phát log mỗi packet.

```csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkSessionAudit : MonoBehaviour
{
    [SerializeField] private NetworkManager manager;
    private readonly HashSet<ulong> observedIds =
        new HashSet<ulong>();

    private bool subscribed;
    private float nextSampleAt;

    public int JoinEvents { get; private set; }
    public int LeaveEvents { get; private set; }
    public int PeakObservedConnections { get; private set; }
    public int LastServerConnectionCount { get; private set; }

    private void OnEnable()
    {
        if (manager == null)
            manager = GetComponent<NetworkManager>();
        if (manager == null)
            return;

        // Cài trước StartServer để bắt cả join đầu tiên.
        observedIds.Clear();
        JoinEvents = 0;
        LeaveEvents = 0;
        PeakObservedConnections = 0;
        LastServerConnectionCount = 0;

        manager.OnClientConnectedCallback += OnClientJoin;
        manager.OnClientDisconnectCallback += OnClientLeave;
        subscribed = true;
    }

    private void OnClientJoin(ulong clientId)
    {
        if (manager == null || !manager.IsServer)
            return;

        if (observedIds.Add(clientId))
        {
            JoinEvents++;
            PeakObservedConnections =
                Mathf.Max(PeakObservedConnections,
                          observedIds.Count);
        }
    }

    private void OnClientLeave(ulong clientId)
    {
        if (manager == null || !manager.IsServer)
            return;

        if (observedIds.Remove(clientId))
            LeaveEvents++;
    }

    private void Update()
    {
        if (manager == null || !manager.IsServer ||
            !manager.IsListening)
            return;

        // Sampling nhẹ; không in Console mỗi frame.
        if (Time.realtimeSinceStartup < nextSampleAt)
            return;

        nextSampleAt = Time.realtimeSinceStartup + 5f;
        LastServerConnectionCount =
            manager.ConnectedClientsIds.Count;
    }

    private void OnDisable()
    {
        if (subscribed && manager != null)
        {
            manager.OnClientConnectedCallback -= OnClientJoin;
            manager.OnClientDisconnectCallback -= OnClientLeave;
        }
        subscribed = false;
        observedIds.Clear();
    }
}
```

**Điều cần hiểu:**

- Trong Host mode, **server local client cũng có thể nằm trong ConnectedClientsIds**; ghi rõ bạn đang đếm tất cả NGO client IDs hay chỉ remote players.
- `clientId` là ID connection trong runtime NGO, **không phải stable account ID hoặc match ID**.
- `JoinEvents − LeaveEvents` chỉ là một phép kiểm chéo khi probe đã được gắn **trước kết nối đầu tiên** và lifecycle sự kiện phù hợp. Khi Shutdown/crash, không phải mọi leave đều được log như một disconnect sạch.
- Sau khi gọi `Shutdown`, số liệu có thể cần reset theo **run/session epoch**; mã probe này tự reset khi component được enable, nhưng **không thay thế service quản lý nhiều match**.
- Để ghi metric ra hệ quan sát, lấy snapshots có timestamp/matchID và đẩy qua logger bất đồng bộ có giới hạn; **tránh Debug.Log mỗi message trong stress test**.

## 10. Code 3 — `SessionHeartbeat.cs`: kiểm đồng bộ state có thể bỏ qua bản trung gian

Để kiểm network replication qua các client, thêm một component `NetworkBehaviour` lên GameObject có `NetworkObject` trong Scene được đồng bộ. Server tăng sequence mỗi khoảng 1 giây; client quan sát giá trị mới:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class SessionHeartbeat : NetworkBehaviour
{
    public NetworkVariable<int> Sequence =
        new NetworkVariable<int>(
            0,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    private float nextChangeAt;
    private int lastObserved;

    public int ObservedRegressions { get; private set; }
    public int ObservedChanges { get; private set; }

    public override void OnNetworkSpawn()
    {
        if (IsServer)
            nextChangeAt = Time.realtimeSinceStartup + 1f;

        lastObserved = Sequence.Value;
        if (IsClient)
            Sequence.OnValueChanged += HandleChange;
    }

    private void Update()
    {
        if (!IsSpawned || !IsServer ||
            Time.realtimeSinceStartup < nextChangeAt)
            return;

        nextChangeAt = Time.realtimeSinceStartup + 1f;
        Sequence.Value++;
    }

    private void HandleChange(int previous, int current)
    {
        ObservedChanges++;
        if (current <= lastObserved)
            ObservedRegressions++;

        lastObserved = current;
    }

    public override void OnNetworkDespawn()
    {
        if (IsClient)
            Sequence.OnValueChanged -= HandleChange;
    }
}
```

**Không assert `Sequence` phải tăng đúng 1 ở mọi Client callback.** `NetworkVariable` là cơ chế **đồng bộ trạng thái**: giữa hai lần cập nhật có thể có nhiều lần server đổi value và Client chỉ nhận một trạng thái mới (coalescing, loss/tick/update schedule). Với sequence monotonic, ta kiểm rằng trạng thái **không lùi** theo kỳ vọng, và Client mới join nhận giá trị hiện hành thay vì chờ xem toàn bộ các giá trị trước đó.

**Heartbeat này không đo RTT và không đại diện toàn bộ game traffic.** Nó chỉ tạo một tín hiệu replication có kiểm soát. Nếu cần RTT, dùng metric transport/round-trip test có timestamp và đồng hồ phù hợp; không tính RTT bằng cách lấy timestamp `Time.time` của hai process khác nhau rồi trừ trực tiếp vì clock chưa đồng bộ.

### 10.1. Cần thêm một action thực sự của game

Sau khi heartbeat PASS, chạy workload có **input, server validation và replicated gameplay**: di chuyển, bắn, nhặt đồ, AI spawn, đổi scene, interest management và chat theo match. Nếu mọi bot chỉ xem heartbeat 1 Hz, tải mạng nhỏ và kết quả server capacity sẽ không đại diện trận đấu.

## 11. Tải máy chủ: số kết nối chưa phải tải gameplay

**Load test** kiểm hệ thống đáp ứng khối lượng hoạt động dự kiến; **stress test** đẩy vượt mức để xem cách suy giảm/phục hồi; **soak test** duy trì lâu để phát hiện leak, fragmentation và state tồn đọng.

| Kiểu test | Mục tiêu | Ví dụ run |
| --- | --- | --- |
| **Functional multi-client** | Đúng replication/authority/lifecycle. | 1 server + 2–4 clients, nhiều lần join/leave. |
| **Load** | Đạt SLA ở số người chơi mục tiêu. | 16 clients/match, 20 matches theo kiến trúc thật. |
| **Stress** | Tìm điểm gãy, hệ thống có backpressure/fail gracefully không. | Tăng 16 → 32 → 64 clients/match nếu game hỗ trợ. |
| **Spike** | Hàng loạt clients vào cùng lúc, đồng loạt action. | 100 connect attempts trong 10 s, hoặc 50 bắn cùng lúc ở môi trường thử riêng. |
| **Soak** | Leak/native/managed memory, stale listeners, session slots. | 30–120 phút tải ổn định với join/leave lặp. |
| **Recovery** | Server crash/restart/scale-down và client reconnect. | Ngắt server một phòng, phòng khác không bị ảnh hưởng. |

Con số trong bảng chỉ là **kịch bản đề xuất**, không có nghĩa dự án này đã kiểm hoặc đã hỗ trợ các mức tải đó.

### 11.1. Bot cần gửi traffic hợp lý

Một bot không cần render Camera/Animator, nhưng phải **thực thi phần protocol thiết yếu**: connect/auth, ready, nhận snapshot, gửi input, xử lý error và disconnect. Ví dụ phân bố workload giả định:

| Nhóm bot | Tỷ lệ | Hành vi |
| --- | ---: | --- |
| Di chuyển | 70% | Gửi input di chuyển theo cadence gameplay, server xử lý movement authoritative. |
| Combat/ability | 20% | Gửi hành động tấn công theo cooldown hợp lệ, nhận hit/event state. |
| Chờ/quan sát | 10% | Vẫn nhận state/heartbeats/interest updates, thỉnh thoảng đổi mục tiêu. |

**Tỷ lệ 70/20/10 là workload thử nghiệm**, không phải mô hình người dùng thật. Thay theo telemetry sản phẩm nếu có. Nếu game có yếu tố giao tiếp thoại, matchmaking, inventory hay nhiều NPC, tải đó phải được đo thành nhóm riêng.

**Tuyệt đối không dùng load test không được phép trên hạ tầng công cộng hoặc endpoint người khác.** Chỉ chạy trên hệ thống do nhóm sở hữu/được cấp quyền, với giới hạn tài nguyên và lịch thử nghiệm rõ ràng.

### 11.2. Ramp-up để phân biệt ngưỡng

1. Chạy server sạch, **warm-up** Scene/shader/asset/service và ghi baseline.
2. Tăng **1 → 4 → 8 → 16 → 32** clients/match (chỉ trong giới hạn game hỗ trợ); giữ mỗi mức đủ lâu để số liệu ổn định.
3. Nếu hệ hỗ trợ nhiều match/process, giữ 16 clients/match rồi tăng **1 → 5 → 20 matches**.
4. Thêm burst join/leave, combat và network profile N2/N3 để kiểm tải phối hợp.
5. Giảm tải về baseline; đo **server memory sau cooldown**, session slots và còn bao nhiêu ghost players.
6. Lặp 2–3 lần trên phần cứng cùng loại, so p50/p95/p99 và xu hướng memory.

**Tách nguồn phát tải khỏi server nếu có thể.** Một máy vừa chạy 200 bot vừa chạy server có thể cho kết quả nghẽn CPU/RAM của bot host, chứ không phải giới hạn của server thực tế.

### 11.3. Tính băng thông sơ bộ — không nhầm payload với network wire bytes

Giả sử server gửi **một snapshot 300 byte cho mỗi client ở tốc độ 20 lần/giây**, có **16 clients** trong một match:

\[
300\ \text{B/snapshot/client}\times 20\ \text{snapshots/s}
\times 16\ \text{clients}
= 96.000\ \text{B/s}.
\]

Đó là **96 KB/s** (decimal), tương đương khoảng **93,75 KiB/s outbound payload** của một match; nếu có **8 matches độc lập** với cùng pattern thì khoảng **768 KB/s** payload. **Chưa tính** UDP/IP headers, reliability overhead, retransmissions, handshakes, payload fragmentation, interest management, packet batching và các message gameplay khác.

Nếu một message chứa state của **mỗi người chơi và được broadcast cho tất cả người khác**, payload có thể tăng gần **O(N²)** theo số người chơi khi không có interest management. Vì vậy **biết client count chưa đủ**: phải biết **messages/s × recipients × bytes/message** và cách serialize/batch.

## 12. Số đo bắt buộc để kết luận capacity

### 12.1. Server tick khác Render FPS

Nếu server simulation chạy mục tiêu **30 ticks/s**, ngân sách thời gian một tick xấp xỉ:

\[
\text{tick budget}=\frac{1000}{30}\approx 33{,}33\text{ ms/tick}.
\]

Mục tiêu **60 ticks/s** tương đương **16,67 ms/tick**. Nhưng thời gian từ `MonoBehaviour.Update`, `FixedUpdate`, NGO network tick, physics simulation và render FPS là **những nhịp có thể khác nhau**; phải kiểm Netcode tick config và kiến trúc simulation đang dùng. Không đồng nhất mỗi `FixedUpdate` với một network tick.

| Nhóm số đo | Cách đọc | Dấu hiệu cần kiểm |
| --- | --- | --- |
| **Server tick duration** p50/p95/p99 | Thời gian làm việc cho logic/tick theo hệ đã instrument. | Tick p99 vượt ngân sách nhiều lần, backlog. |
| **Main Thread CPU active time** | Unity Profiler CPU Usage Timeline. | Movement/Physics/serialization/GC nào chiếm critical path. |
| **Process CPU / core usage** | OS/VM/container metrics; so với mức cấp CPU. | Server throttling, scheduler contention. |
| **Managed/Native Memory + RSS** | Profiler/Memory Profiler/OS. | Leak sau nhiều join/leave/Scene cycle. |
| **Bytes/s và packets/s** | Network Profiler/UTP metrics, theo chiều và loại message. | Băng thông theo N, spikes sau retries. |
| **RTT/jitter/loss** | Client hoặc transport measurements. | Mạng thật khác profile được set. |
| **Connections/matches/players** | Counters sau server approval và ready state. | Ghost players, slots leak, wrong room. |
| **RPC/message rate** | Network Profiler, game-specific counters. | Chatty protocol, duplicate messages. |
| **Exceptions/disconnect/timeout** | Server/client structured logs. | Quá tải dẫn đến mất kết nối. |
| **Game correctness** | Authority, state divergence, hit/score/spawn invariants. | Tối ưu mà state sai vẫn là FAIL. |

**Theo dõi percentiles**, không chỉ Average. Server có thể median tick 12 ms nhưng p99 50 ms làm người chơi gặp stutter/late snapshots. Đo cả **tốc độ tạo dữ liệu** và **tốc độ xử lý**: nếu queue cứ tăng trong khi server có vẻ “đang chạy”, hệ có thể không theo kịp tải.

### 12.2. SLA ví dụ để học cách đặt tiêu chí — không phải chuẩn Unity

Giả định game có **30 Hz authoritative simulation, 16 players/match**, tự chọn tiêu chí:

| Chỉ tiêu giả định | Ngưỡng PASS ví dụ | Lý do |
| --- | --- | --- |
| p95 server tick duration | Không quá 25 ms | Có khoảng trống dưới 33,33 ms budget. |
| p99 server tick duration | Không quá 33 ms | Tránh phần lớn spike vượt tick budget. |
| Rejoin thành công sau mất mạng 5 s | Trong 10 s sau khi mạng phục hồi, nếu protocol hỗ trợ | Định nghĩa trải nghiệm player và deadline. |
| Duplicate avatar/ownership conflict | **0** | Invariant chức năng. |
| Cross-room event leakage | **0** | Session isolation bắt buộc. |
| Unexpected server exceptions | **0** | Không chấp nhận lỗi runtime trong run. |
| Memory sau 10 vòng join/leave | Không tăng live resource/slot không giải thích được | Tránh leak tăng theo lần kết nối. |

Ngưỡng phải do **gameplay, sản phẩm, SLO vận hành và phần cứng đích** thống nhất; không áp bảng này như giá trị mặc định của Unity/NGO. Với MMO/real-time FPS, yêu cầu tick, packet rates, hit registration và reconnect có thể khác lớn.

## 13. Kiểm tải có thể tái hiện và tự động hóa trong CI

### 13.1. Cấu trúc một scenario

```yaml
scenario_id: MP-N2-RECONNECT-16
build_id: "commit-and-package-versions"
topology:
  dedicated_servers: 1
  matches: 1
  clients_per_match: 16
  port: 7777
network_profile:
  one_way_delay_ms: 120
  jitter_ms: 40
  packet_loss_percent: 5
events:
  - "0-60s: warm up, join 16 clients"
  - "60-180s: gameplay movement/combat mix"
  - "180-185s: disconnect 4 selected clients"
  - "185-195s: restore link, attempt rejoin"
  - "195-300s: continue gameplay"
assertions:
  - "No duplicated avatar after rejoin"
  - "Authoritative state consistent after recovery"
  - "No unexpected exceptions"
  - "All 16 expected players or documented failures"
```

Đây là **mẫu dữ kiện cho harness/CI**, không phải schema mà Unity tự hiểu. Bạn phải viết hoặc dùng test runner/orchestrator có khả năng **khởi chạy process, điều khiển network conditions, gửi gameplay input, collect metrics và assert**.

### 13.2. Các bước CI tối thiểu

1. **Build client và dedicated server** từ cùng commit, khóa NGO/UTP package versions.
2. Cấp port/match/session IDs **duy nhất theo CI run**, không dùng dữ liệu tài khoản production.
3. Chạy server và đợi dấu hiệu **listening/ready** có timeout, không chỉ sleep cố định rồi cho Client vào.
4. Khởi chạy clients/bots trên các máy/container hợp lệ, đợi tất cả vào trạng thái **ReadyInMatch**.
5. Kích hoạt network profile ở mốc đã định; tạo input gameplay theo seed đã biết.
6. Lấy **logs có timestamp, build ID, role, session ID, client/player ID được ẩn danh**, cùng snapshots/tick/traffic metrics.
7. Kiểm assertions và percentiles; kết thúc mọi process, giải phóng port, dọn state/bot accounts.
8. Nếu run FAIL, giữ lại capture, seed và trace tối thiểu để replay; không tự bỏ qua lỗi bằng cách tăng timeout vô hạn.

**Một kịch bản CI cần timeout tối đa và cleanup ngay cả khi assert fail.** Nếu bot hoặc server crash, harness phải thu hồi process khác, dọn tài nguyên và ghi nguyên nhân, không để kết nối/cổng tồn tại gây lỗi test sau.

### 13.3. So đồng hồ giữa các process

Khi cần đo thời gian action → server → client, không trừ trực tiếp `DateTime.Now` hoặc `Time.time` của hai process trên máy khác nhau nếu clock chưa đồng bộ. Có thể dùng:

- **RTT đo tại một endpoint** bằng monotonic clock: gửi request có ID → nhận ack ở cùng endpoint.
- **Server tick/time** cho thứ tự authoritative, kèm mapping client interpolation.
- **Timestamp UTC được đồng bộ** ở cấp hạ tầng khi correlate logs, nhưng phải ghi sai lệch đồng hồ/độ phân giải.

**Không dùng log serialization per packet ở tải cao** làm phép đo chính: chính logging có thể trở thành nút thắt và tăng memory allocations.

## 14. Vấn đề authority, reconnect và an toàn dữ liệu

Khi tạo lỗi mạng để test, luôn kiểm **quy tắc authoritative server**:

- Client có thể **dự đoán hiển thị** chuyển động, nhưng server quyết định state chính thức theo architecture.
- Không nhận “tôi đã nhặt 999 coin” từ client như sự thật; server xác thực vị trí, quyền, cooldown và idempotency.
- Một **reconnect** có thể cấp NGO client ID mới; quyền sở hữu nhân vật phải ánh xạ qua **player/session identity đã xác thực**, không tin ID connection mới tự động là tài khoản cũ.
- Thông điệp **đến trễ sau disconnect** phải bị từ chối hoặc xử lý theo session epoch/tick; không áp inventory hoặc hit của trận cũ cho trận mới.
- Nếu yêu cầu **host migration**, phải viết hạ tầng/bài test cho chuyển authority, snapshot ownership và rollback; không coi đó là chức năng tự động có sẵn.
- Với **Relay/NAT**, test server reachability, relay allocation expiration, token lifecycle và reconnect path khác direct-IP LAN.
- Khi load test, không mở endpoint debug/cheat cho client public; harness có thể dùng **test flags và tài khoản có quyền giới hạn** trong môi trường được phép.

### 14.1. Hai failure mode cần được định nghĩa từ trước

**Network partition 5 giây:** game có thể tạm giữ avatar (reconnect grace period), hoặc kick ngay. Hai lựa chọn đều có thể hợp lệ nếu đúng đặc tả; nhưng **phải nhất quán** giữa server, client UI, gameplay ownership và metrics.

**Server process crash:** mặc định tiến trình bị mất làm clients mất kết nối; **resume trận** chỉ có nếu game có server state persistence/checkpoint/reallocation và client reconnect logic. Test không được đánh dấu FAIL chỉ vì không có chức năng chưa từng được thiết kế; phải yêu cầu chính sách rõ.

## 15. Troubleshooting: xác định lỗi theo tầng

| Hiện tượng | Khả năng | Kiểm trước |
| --- | --- | --- |
| Host chơi được nhưng remote Client không kết nối. | Dùng 127.0.0.1 sai máy, firewall/port, UTP/Relay config. | Endpoint/transport, listen address, NAT và log server. |
| Hai Client thấy hai phiên bản HP khác nhau. | Quyền ghi NetworkVariable, message loss/late join, state sync. | Server authoritative state, OnNetworkSpawn/snapshot/ownership. |
| Join muộn không thấy object cũ. | Object chưa NetworkSpawn/in-scene sync hoặc scene setup sai. | NetworkObject, prefab registration, scene synchronization. |
| Reconnect sinh duplicate avatar. | Match identity trộn với client ID, cleanup/approval không idempotent. | Stable ID, reconnect token, spawn guards, despawn ownership. |
| Cùng một item được nhặt hai lần khi lag. | Retry xử lý command không idempotent. | Request ID, server dedupe, cooldown/transaction boundary. |
| State vị trí giật lùi khi loss. | Nhận snapshot cũ, buffer/interpolation/sequence sai. | ServerTick, sequence order, input reconciliation. |
| Ping cao nhưng Client không disconnect. | Reliable retries và timeout thresholds khác kỳ vọng. | Timeout config, RTT/jitter/loss, congestion. |
| Network Simulator bật nhưng RTT không đổi. | Chưa áp đúng UTP simulator pipeline hoặc đo sai chiều. | Package versions, preset, transport stage, actual packet path. |
| 16 clients ổn, 32 clients tụt tick. | CPU game logic/serialization/interest management hoặc bandwidth. | Server Profiler Timeline, bytes/s, packets/s, p95 ticks. |
| Server CPU thấp nhưng Client lag. | GPU/Client frame issue, network queue/jitter, server tick scheduling. | Client Profiler, RTT/loss, send cadence. |
| p99 cao khi nhiều join cùng lúc. | Auth/Scene load/instantiate/GC spike. | CPU markers ở join phase, memory/asset warm-up. |
| Server RSS tăng sau mỗi match. | Pool/static events/Addressables/NativeArray/NetworkObjects không dọn. | Memory snapshots và roots sau cooldown. |
| Phòng B nhận score của phòng A. | Không filter session ID/transport routing. | Server-side authorization và session ownership. |
| Bot test “đỡ tải” hơn người thật. | Bot chỉ connect, không gửi input/AI/equipment actions. | Traffic model, packets/s, RPC rate so người thật. |
| 200 bots làm server chậm trên localhost. | Máy bot cũng bị CPU throttling/không đủ core. | Tách máy phát tải, đo CPU bot và server riêng. |
| Client không thể vào sau server restart. | Auth token/session route cũ, server endpoint thay. | Rejoin/matchmaker/relay allocation lifecycle. |
| Trường hợp chỉ FAIL trên thiết bị đích. | Packet scheduling, OS background policy, mobile handover, platform limits. | Player builds, network device traces và app lifecycle. |

**Thứ tự debug hữu ích:** **role/endpoint → transport connection → approval/session identity → NetworkObject spawn/state → message ordering/authority → RTT/loss/jitter → server tick/CPU/memory → nhiều match/scale**. Không tối ưu packet size khi lỗi gốc là client vào sai room.

## 16. Bài tập tự kiểm tra

Các bài độc lập; tự trả lời trước khi đọc phần tự đối chiếu.

### Bài 1 — Host và dedicated server

Host local chơi tốt, nhưng hai client trên máy khác kết nối không ổn định. Nêu hai lý do tại sao kết quả Host localhost chưa đại diện trải nghiệm Internet và cấu hình thử cần có.

### Bài 2 — Kiểm nhiều phiên

Có 4 Client cùng một Server trong **match-A**. Đã chứng minh “nhiều phiên độc lập” chưa? Muốn kiểm cross-room leakage, cần tổ chức thêm gì?

### Bài 3 — One-way delay và RTT

Simulator thêm 80 ms ở đường đi Client → Server và 80 ms ở chiều Server → Client. Nếu bỏ qua thời gian xử lý/queue, RTT tăng khoảng bao nhiêu?

### Bài 4 — Loss + reliable

Snapshot vị trí được gửi qua reliable ordered mỗi tick ở mạng loss 10%. Điều gì có thể xảy ra với độ trễ và hàng đợi? Vì sao không phải mọi update vị trí đều nên reliable?

### Bài 5 — Late join

Một Player vào sau khi trận đã có 3 enemy; Client mới chỉ thấy 1 enemy. Kiểm những lớp nào trước khi đổ lỗi “mạng chậm”?

### Bài 6 — Reconnect identity

Một Client trước mất mạng có NGO client ID 12, reconnect nhận ID 19. Có nên cấp avatar mới chỉ vì ID khác? Cần dùng loại identity nào?

### Bài 7 — Băng thông

Server gửi 300 byte/client/snapshot, 20 snapshots/giây, 16 clients trong một match. Tính outbound payload byte/giây và KiB/giây (không tính overhead).

### Bài 8 — Tick budget

Server tick rate = 30 Hz, p95 tick duration = 25 ms, p99 = 42 ms. Nếu SLA đặt p95 ≤ 25 ms và p99 ≤ 33 ms, run PASS hoàn toàn không? Vì sao?

### Bài 9 — Load bot sai mô hình

Một team kết luận server chịu được 200 người chơi vì 200 bot đứng yên kết nối 10 phút. Nêu ít nhất ba hành vi/tài nguyên thiếu trong phép thử.

### Bài 10 — Network partition

Client bị mất mạng 5 giây rồi trở lại. Theo đặc tả, server giữ avatar trong grace period 10 giây. Nêu ba assertion cần kiểm để xác nhận reconnect an toàn.

### Tự đối chiếu

1. **Bài 1:** Host local ít delay, không có NAT/ISP/mobility và còn chia sẻ tài nguyên server/client. Thử Dedicated Server và các standalone Client qua mạng thật hoặc simulator đã xác minh, đo RTT/loss và CPU.
2. **Bài 2:** Chưa. Cần **match-B** độc lập với session ID/route riêng; tạo event trong A và xác nhận B không nhận, rồi shutdown A để kiểm B còn hoạt động.
3. **Bài 3:** Khoảng **160 ms RTT tăng thêm**, cộng thời gian xử lý/queue thực tế nếu có.
4. **Bài 4:** Packet loss gây retransmission và head-of-line blocking, snapshot mới có thể bị kẹt sau bản cũ. Vị trí cập nhật liên tục thường cần cân nhắc unreliable/tick sequence/interpolation.
5. **Bài 5:** Kiểm server object authoritative count, NetworkObject spawn/registration, scene synchronization, observer visibility/interest management, initial state và late-join lifecycle trước.
6. **Bài 6:** Không mặc định. Dùng **stable authenticated player/session ID** và reconnect token/approval, xử lý quyền sở hữu theo chính sách và chống duplicate avatars.
7. **Bài 7:** `300 × 20 × 16 = 96.000 B/s`, xấp xỉ **93,75 KiB/s** payload outbound.
8. **Bài 8:** Không. p95 đạt ngưỡng nhưng p99 **42 > 33 ms**, vượt SLA; cần xem spike trong CPU Timeline và điều kiện tải.
9. **Bài 9:** Thiếu movement inputs, combat/actions, state replication/interest visibility, scene transitions, NPC/Physics và packet send rate thật; cần đối chiếu traffic/CPU theo hành vi người chơi.
10. **Bài 10:** Client dùng đúng identity và reconnect trong 10s, **không có avatar duplicate**, authoritative HP/score/inventory đúng và không nhận event của session khác; ghi thời gian trở lại ReadyInMatch.

## 17. Checklist triển khai và tài liệu tham khảo

- [ ] Xác định kiến trúc **Host/Dedicated Server**, client/connection/player/session/match rõ ràng.
- [ ] Đã thử từ localhost đến nhiều standalone Players/Server, không coi Host local là bằng chứng Internet.
- [ ] Có ít nhất hai session thật để kiểm **cross-room state isolation** khi hệ thống có nhiều phòng.
- [ ] Có ca join, late join, leave, timeout, reconnect, duplicate login, kick, server restart và authority.
- [ ] Có stable player identity/reconnect policy; không dùng NGO client ID làm account ID lâu dài.
- [ ] Client chỉ được chơi khi state/gameplay ready, không chỉ khi connection established.
- [ ] Có kịch bản N0–N4 delay/jitter/loss/spike/disconnect, xác nhận profile thực sự áp dụng lên đúng transport.
- [ ] Hiểu RTT khác one-way delay, reliable vs unreliable, sequence/tick và vấn đề stale snapshots.
- [ ] Không giả định simulator hỗ trợ NAT, bandwidth throttling, reorder/duplicate nếu chưa xác minh.
- [ ] Chạy **Dedicated Server Player** và bots có protocol/traffic đại diện, không chỉ Virtual Players trong Editor.
- [ ] Có kế hoạch tăng client/match count theo bậc và test spike/soak/recovery phù hợp phần cứng.
- [ ] Ghi server tick budget, p50/p95/p99, CPU active, memory, connections, packets/s và bytes/s.
- [ ] Các mục tiêu SLA/tải đều là **giá trị được dự án phê duyệt**, không coi số ví dụ là tiêu chuẩn Unity.
- [ ] Có tính payload/recipients rõ ràng, không nhầm raw payload với wire bytes và không bỏ qua interest management.
- [ ] Dùng log có role/session/build/timestamp, không lộ token/auth secrets hoặc spam log per packet.
- [ ] Test runner có seed, timeout, cleanup tiến trình/cổng, lưu trace và kết quả PASS/FAIL để replay.
- [ ] Không đẩy load test lên endpoint công cộng không được phép; dành môi trường và giới hạn tài nguyên riêng.
- [ ] Khi fail, điều tra đúng tầng endpoint → session → replication → network → load, không tối ưu mù quáng.

### Tài liệu Unity chính thức

- [Unity — Multiplayer Play Mode 3.0 overview](https://docs.unity.cn/Packages/com.unity.multiplayer.playmode%403.0/manual/index.html): tạo nhiều Editor Players, giới hạn test nhỏ, yêu cầu phiên bản.
- [Unity — Multiplayer Tools Network Simulator](https://mp-docs.dl.it.unity3d.com/tools/current/tools-network-simulator/index.html): delay, jitter, loss, disconnect, presets và scenarios. Trang package cũ có thể được lưu trữ; tra bản package docs hiện tại nếu URL đổi.
- [Unity — Multiplayer Tools package manual](https://docs.unity.cn/6000.6/Documentation/Manual/com.unity.multiplayer.tools.html): package và phiên bản tích hợp Unity.
- [Unity — Dedicated Server build](https://docs.unity.com/en-us/engine/6000.6/manual/platform-specific/dedicated-server/build): tạo server build bằng Build Profiles và command line.
- [Unity — Dedicated Server optimization](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/dedicated-server/get-started/optimizations): loại bỏ phần graphics/audio không cần cho server.
- [Unity — Netcode for GameObjects manual](https://docs.unity3d.com/6000.0/Documentation/Manual/com.unity.netcode.gameobjects.html): NGO, GameObject workflow và package versions.
- [Unity — Unity Transport simulator pipeline](https://mp-docs.dl.it.unity3d.com/transport/current/pipelines/): simulator pipeline, độ trễ, jitter và drop.
- [Unity — Multiplayer Tools network metrics](https://docs.unity.cn/Packages/com.unity.multiplayer.tools%402.2/manual/index.html): Network Profiler, Runtime Net Stats Monitor và metrics.

**Ghi nhớ:** **một test kết nối thành công không chứng minh gameplay nhiều người đúng**, và **một server chịu được 100 kết nối idle không chứng minh 100 người chơi thật có thể chiến đấu đồng thời**. Phải kiểm **nhiều session**, **mạng kém và recovery**, rồi **tăng tải bằng hành vi gameplay có thể tái hiện** cùng số đo CPU/tick/memory/network.

Trong **GAME_UNITY**, quy trình hữu ích nhất là **chốt topology/session policy → lập ma trận lifecycle → mô phỏng delay/jitter/loss/partition → kiểm authority và reconnect → đo stress/soak trên dedicated server → so SLA và điều tra theo từng tầng**. Khi các test đều độc lập, có log/capture và cleanup đầy đủ, nhóm mới có cơ sở để phát hành multiplayer ổn định trên thiết bị và mạng thực tế.
