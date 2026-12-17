# So sánh Netcode for GameObjects và Netcode for Entities theo mô hình dữ liệu và cách dự đoán chuyển động

> **Chương:** Phiên chơi với Netcode  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.  
> **Tình huống thực hành:** `kiem-thu-ghep-tran` — **Từ hàng chờ đến phiên chơi hai người**. Các ngưỡng trong bài là giả định của nhóm thử, không phải cam kết của dịch vụ Unity.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. So sánh **Netcode for GameObjects (NGO)** và **Netcode for Entities (NfE)** theo đơn vị dữ liệu đồng bộ, quyền sở hữu, cập nhật trạng thái và mô hình client–server.
2. Phân biệt **server authority**, **interpolation**, **client-side prediction** và **reconciliation/re-simulation**; nhận ra những năng lực có sẵn và phần cần tự thiết kế trong hai hướng Netcode.
3. Chọn một hướng triển khai Unity cho game hợp tác **G01 (máy tính) + G02 (điện thoại)**, giải thích vì sao việc ghép trận không đồng nghĩa đã kết nối vào phiên chơi.
4. Thiết kế một **ticket tìm trận duy nhất cho mỗi nhóm**, kiểm tra chế độ/giao thức/crossplay/khu vực và loại bỏ kết quả về muộn sau cancel hoặc timeout.
5. Tách vai trò **Matchmaker**, **Relay/transport**, **máy chủ có thẩm quyền**, party/lobby và phiên chơi; xử lý chủ phòng rời trước khi hai người sẵn sàng.
6. Chạy mô hình **một dedicated server + hai clients**, đối chiếu cùng mã trận, mã phiên và điểm đội trên ba nhật ký, kể cả sau khi một client kết nối lại.
7. Phân tích dữ liệu tải thấp/cao với trung vị thời gian chờ và tỷ lệ nối lại; tránh kết luận nguyên nhân từ một tương quan.

## 1. Hai hướng Netcode giải quyết cùng bài toán bằng mô hình dữ liệu khác nhau

Ví dụ một game Unity có hai người điều khiển nhân vật hợp tác qua mạng. Khi G01 nhấn sang phải, máy G01 muốn thấy phản hồi ngay; G02 cần thấy chuyển động tương đối mượt; server phải ngăn hai máy tự ý sửa điểm đội hoặc vị trí của nhau. **Mô hình dữ liệu** ảnh hưởng cách cài đặt mọi yêu cầu này.

| Tiêu chí | **Netcode for GameObjects (NGO)** | **Netcode for Entities (NfE)** |
| --- | --- | --- |
| Kiến trúc gốc | GameObject, `MonoBehaviour`, `NetworkObject`, `NetworkBehaviour`. | Entities/ECS: entity, các component dữ liệu, systems, **ghosts** được replicate. |
| Dữ liệu thay đổi theo mạng | `NetworkVariable<T>`, RPC, `NetworkTransform` và các cơ chế đồng bộ tùy package. | Ghost fields/components trong snapshot; input commands, ghost ownership, prediction/interpolation theo Netcode for Entities. |
| Quyền kiểm soát | Server và/hoặc owner theo cấu hình từng `NetworkBehaviour`/transform; cần xác minh quyền ghi. | Server-authoritative simulation và các ghost owner/predicted modes, input của owner được server xử lý. |
| Người chơi là gì? | Thường là prefab có `NetworkObject`, `NetworkBehaviour` và các thành phần gameplay. | Ghost prefab được bake sang ECS; entity với dữ liệu được systems xử lý. |
| Dự đoán chuyển động | Có interpolation và một số cơ chế **client anticipation** theo phiên bản; prediction/replay đầy đủ thường cần thiết kế và kiểm tra riêng. | Hỗ trợ đường xử lý **predicted ghosts**, tick, rollback/re-simulation của ECS systems theo cấu hình; vẫn cần logic đúng để dự đoán. |
| Tổ chức xử lý nhiều đối tượng | Nhiều GameObject/behaviours và chi phí engine tương ứng. | Dữ liệu tập trung theo chunk, systems/Jobs/Burst thích hợp workload lớn. |
| Chi phí chuyển đổi | Thường thấp với project dựa trên GameObjects/prefabs hiện có. | Cần hiểu ECS, baking, ghost authoring, client/server worlds và tương thích hệ dữ liệu. |
| Khả năng kết hợp với Matchmaker/Relay | **Không tự động ghép trận**; cần lớp service/session bên ngoài. | **Không tự động ghép trận**; cũng cần orchestration và transport phù hợp. |
| Phù hợp ví dụ G01–G02 | Lựa chọn thực hành khi game còn dùng MonoBehaviour và có số ít người chơi. | Đáng xem xét nếu gameplay vốn theo ECS, nhiều thực thể/prediction systems hoặc có mục tiêu quy mô lớn. |

**Không có kết luận “NGO luôn chậm” hoặc “NfE luôn nhanh”.** Phải đo cùng lượng đối tượng, dữ liệu replicate, tick rate, latency, số người chơi, logic vật lý và cách hiển thị trên thiết bị đích. NfE không tự giải quyết trải nghiệm mạng chập chờn; NGO cũng không bắt buộc game chỉ chơi mạng kiểu đơn giản.

### Minh họa đường đi dữ liệu

```mermaid
flowchart LR
    I[Input G01/G02] --> S[Simulation/authority trên server]
    S --> N[Network state/snapshots]
    N --> V1[Client G01: render local + remote]
    N --> V2[Client G02: render local + remote]
    I -. nếu có prediction .-> P[Local predicted state]
    P --> V1
    N -. reconciliation .-> P
```

Sơ đồ mô tả mục tiêu chung, **không** nói NGO và NfE dùng cùng một API snapshot hoặc quy trình rollback. Hai hướng cần được cài đặt và đo theo hệ thống tick, ownership và render riêng của chúng.

## 2. Quyền điều khiển, quyền ghi và dữ liệu cần đồng bộ

Trong game hợp tác, “G01 sở hữu nhân vật” có ít nhất hai nghĩa khác nhau:

- **Quyền gửi input:** G01 được gửi lệnh di chuyển/nhắm bắn cho nhân vật G01; G02 không được điều khiển thay.
- **Quyền quyết định trạng thái authoritative:** server kiểm tra lệnh và quyết định vị trí hợp lệ, máu, vật phẩm và điểm đội.

Một player object có owner ID **không đồng nghĩa** client được quyền sửa mọi `NetworkVariable`. Trái lại, một hệ ECS biết `GhostOwner` cũng không mặc nhiên bảo vệ mọi hành vi nếu server tin dữ liệu client mà không validate.

| Dữ liệu | Ai tạo/giữ thẩm quyền? | Cách đồng bộ gợi ý |
| --- | --- | --- |
| Lệnh Move/Aim/Fire của G01 | G01 tạo input; server xác thực thời gian/tần suất và áp dụng. | NGO: thông điệp input/RPC hoặc giải pháp tick có kiểm soát; NfE: input components/commands cho predicted owner. |
| Vị trí/movement state | Server xác nhận, client có thể render/predict. | NGO: state replication/interpolation; nếu tự prediction cần sequence/tick và reconciliation. NfE: ghost snapshot + predicted/interpolated modes. |
| Đối tượng do G02 điều khiển nhìn từ G01 | Server xác nhận, G01 không gửi input cho G02. | Thường interpolation từ snapshots để mượt và tránh giật do jitter. |
| Điểm đội | **Server duy nhất** tính sau sự kiện gameplay hợp lệ. | NGO: `NetworkVariable<int>` server-write; NfE: ghost component data từ server. |
| Mã trận `matchId`, mã phiên `sessionId` | Backend/session coordinator và server authoritative. | Phân phối trong handshake/state có xác thực; ghi log trên cả ba tiến trình. |
| Ticket tìm trận | Backend Matchmaker/orchestration quản lý. | **Không** nằm trong ghost hay `NetworkTransform`; là control plane. |

**Server là nguồn sự thật về điểm:** không cộng điểm khi `OnNetworkSpawn` được gọi lại do reconnection. Nếu client G02 mất mạng rồi tham gia lại, client mới phải **nhận điểm hiện tại từ server**, không chạy lại logic thưởng.

## 3. Dự đoán chuyển động: khác biệt quan trọng nhất cần hiểu

Khi một người chơi có độ trễ, nếu client phải đợi server trả vị trí rồi mới hiển thị chuyển động, cảm giác điều khiển sẽ chậm. **Client-side prediction** giải quyết vấn đề phản hồi địa phương:

1. Client lấy input và gắn **tick/sequence** theo nhịp mô phỏng.
2. Client áp input ngay trên trạng thái **dự đoán** để người chơi thấy phản hồi.
3. Server áp cùng input theo luật authoritative và gửi trạng thái xác nhận kèm tick đã xử lý.
4. Client so với predicted state của tick tương ứng. Nếu khác, **reconcile** về trạng thái server rồi **replay** các input chưa được xác nhận.
5. Các nhân vật **không do client điều khiển** thường được render bằng interpolation giữa các snapshot, hoặc một chiến lược chuyên biệt.

```text
Client owner: input[t] -> predict[t] -> render ngay
Server:       input[t] -> simulate/tick -> authoritative[t]
Client owner: nhận authoritative[t] -> sửa state -> replay t+1...current
Remote view:  authoritative snapshots -> interpolation có độ trễ render
```

### NGO: prediction là một quyết định kiến trúc

Với **Netcode for GameObjects**, `NetworkTransform` đồng bộ thay đổi transform theo authority/config và có khả năng smoothing/interpolation tùy thiết lập. Một số phiên bản NGO cung cấp API **client anticipation** (ví dụ `AnticipatedNetworkTransform`), giúp hiển thị thay đổi local trước khi nhận trạng thái authoritative; **anticipation không đồng nghĩa** engine tự rollback và replay toàn bộ physics/gameplay theo tick.

Nếu yêu cầu prediction nghiêm ngặt trong NGO, nhóm thường phải xác định **input sequence**, snapshot/tick, buffer lệnh, trạng thái cần rollback, cách phát hiện sai số và replay, đồng thời kiểm thử collisions/side effects. Một cơ chế chỉ lerp vị trí sau nhận phản hồi có thể đủ cho game chậm, nhưng chưa tương đương client prediction.

### Netcode for Entities: prediction gắn với ECS simulation

Với **Netcode for Entities**, hệ ghost có thể được cấu hình **predicted** hoặc **interpolated** theo quyền sở hữu và ghost mode. Predicted simulation chạy trong các nhóm hệ thống/tick tương ứng; khi nhận snapshot cũ hơn tick hiện tại, runtime có thể **re-simulate** những tick cần thiết. Điều này đòi hỏi hệ movement có hành vi đủ xác định, quản lý trạng thái đầu vào đúng tick và tránh side effect không idempotent khi hệ được chạy lại.

Đừng đặt `Instantiate` GameObject, phát âm thanh, trao vật phẩm hay gửi giao dịch thật **mỗi lần một predicted system re-simulate**. Các hiệu ứng/side effects cần gắn với sự kiện được xác nhận hoặc thiết kế phát một lần theo ID. Các API ghost authoring/input trong NfE thay đổi theo phiên bản Entities/Netcode package; trước khi triển khai phải kiểm tra cách khai báo, baking và prediction groups đang được hỗ trợ.

### Một ví dụ tính tay tách khỏi giao thức mạng

Giả sử chuyển động 1D, \(v=2\) world units/giây, mỗi tick \(\Delta t=0{,}05\) giây và input “sang phải” có giá trị 1:

\[
x_{t+1}=x_t+v\,u_t\,\Delta t.
\]

- Từ \(x_0=0\), client dự đoán sau tick 1, 2, 3: **0,10; 0,20; 0,30**.
- Server xác nhận ở **tick 2 là \(x_2=0{,}19\)**, giả định do luật authoritative của ca mô phỏng.
- Client đặt lại state của tick 2 là 0,19 rồi **replay input tick 3**: \(x_3=0{,}19+2\times1\times0{,}05=\mathbf{0{,}29}\).
- Sai khác so với predicted cũ tại tick 3 là **0,01 world unit**. Có thể render sửa dần sai số nhỏ, nhưng state logic/physics cần tuân thủ kết quả authoritative.

Đây là phép tính về **cơ chế**, không phải mô phỏng vật lý hoặc chứng minh một package có sẵn logic tránh vật cản. Khi có physics collision, randomness, animation events hoặc tick trễ, phải thiết kế replay/đồng bộ trạng thái chặt chẽ hơn.

### Tính độ trễ theo tick đúng cách

Giả sử tick rate mô phỏng là **60 Hz**, một tick khoảng **16,67 ms**. RTT 90 ms tương đương **khoảng 5,4 khoảng tick của một vòng khứ hồi** (không phải “server chậm đúng 5,4 ticks”). RTT 90 ms không nói chính xác độ trễ một chiều, jitter, xử lý server, input sampling hay render; client không được suy thời điểm authoritative snapshot chỉ từ RTT/2 khi đường đi bất đối xứng.

## 4. Chọn đường triển khai cho nguyên mẫu G01–G02

Tình huống `kiem-thu-ghep-tran` gồm **G01 trên máy tính** và **G02 trên điện thoại**, chơi hợp tác hai người. Bản thử cần quan sát ticket tìm trận, phiên chơi, điểm chung và kết nối lại. Chọn **NGO + GameObject** làm hướng triển khai mẫu bởi:

- Module đã có MonoBehaviour, GameObject, prefab, scene và input C#, nên có thể giữ vòng đời/gameplay hiện tại.
- Chỉ có **hai người chơi** và một điểm đội, chưa có bằng chứng cần ECS để xử lý hàng chục nghìn entity.
- Dễ dựng **dedicated server + hai client builds**, dùng `NetworkObject`, `NetworkBehaviour` và `NetworkVariable` để kiểm tra quyền ghi và snapshot sau reconnect.
- Để phép so được công bằng, **không tuyên bố bản thử NGO có prediction hoàn chỉnh** chỉ nhờ `NetworkTransform`. Phần prediction/reconciliation cần một thử nghiệm riêng với tick và input buffer.

**Khi nào cân nhắc NfE?** Nếu phần gameplay đã ở Entities/ECS, nhiều ghost cần prediction/re-simulation và benchmark cho thấy chi phí data layout/behaviour lớn, NfE có thể là hướng hợp lý. Việc chuyển kiến trúc có chi phí về baking, toolchain và debug; phải kiểm chứng trên thiết bị di động đích. Ở bài này **đặt lựa chọn**, không yêu cầu xây hai game hoàn chỉnh.

### So sánh cách biểu diễn một nhân vật

```text
NGO:
PlayerPrefab (GameObject)
├─ NetworkObject (NetworkObjectId, OwnerClientId)
├─ NetworkBehaviour: input/authority/movement
├─ NetworkTransform (cấu hình authority/interpolation)
└─ SpriteRenderer / Animator / Collider

NfE (mô hình khái niệm):
Ghost prefab → baking → Entity
├─ GhostOwner / ownership information
├─ PlayerInput / command data theo tick
├─ Position/Velocity (component data)
├─ Ghost snapshot replication metadata
└─ Movement systems (predicted hoặc interpolated theo ghost mode)
```

Ở NGO, **Object ID** là danh tính instance network object, còn **Client ID** là định danh kết nối; chúng có thể thay đổi khi client kết nối lại. Ở NfE, ghost ID/entity handle cũng không thay thế **player account ID** hoặc **session ID** bền vững. Đừng dùng bất kỳ network object ID tạm thời nào làm khóa duy nhất để cấp quyền/đối soát điểm sau reconnect.

## 5. Matchmaker, Relay và dedicated server là ba trách nhiệm khác nhau

**Matchmaker** tìm đối thủ/đồng đội phù hợp theo luật ghép; **Relay** chuyển tiếp lưu lượng mạng để hỗ trợ kết nối theo topology đã cấu hình; **server authoritative** duy trì simulation và trạng thái phiên. Một dịch vụ tìm trận có thể trả assignment chứa thông tin kết nối sau khi có allocation, nhưng **kết quả Matchmaker không tự làm client kết nối**.

```mermaid
flowchart TD
    P[Party G01 + G02: một ticket còn hiệu lực] --> Q[Matchmaker / queue]
    Q -->|Tương thích mode/protocol/crossplay/region| A[Match assignment]
    A --> S[Session backend: cấp sessionId, admission, server endpoint]
    S --> T{Đường transport}
    T -->|Dedicated server direct| D[NGO Dedicated Server]
    T -->|Nếu topology hỗ trợ Relay| R[Relay allocation / join]
    R --> D
    D --> C1[Client G01]
    D --> C2[Client G02]
    D --> SC[TeamScore authoritative]
```

### Ranh giới trách nhiệm

| Thành phần | Làm gì | Không mặc nhiên làm gì |
| --- | --- | --- |
| **Party / Lobby** | Lưu hai thành viên, leader, chế độ muốn chơi và trạng thái sẵn sàng. | Không tự chạy mô phỏng authoritative. |
| **Matchmaker** | Nhận ticket, so tương thích, chọn khu vực/thông số assignment, hủy ticket theo hợp đồng. | Không thay thế transport hoặc tự đảm bảo client đã join phòng. |
| **Session backend / allocator** | Gắn `ticketId` → `matchId` → `sessionId`, cấp room/server allocation và admission; phát trạng thái kết thúc. | Không biến một callback client đến muộn thành yêu cầu còn hợp lệ. |
| **Relay** | Chuyển tiếp lưu lượng và hỗ trợ kết nối của topology đã cấu hình. | Không tự ghép theo độ trễ, không xác minh gameplay score, không tự cấp dedicated server. |
| **Dedicated server** | Validate input, chạy gameplay, giữ điểm và quyết định session outcome. | Không mặc nhiên lưu dữ liệu bền khi process bị mất, trừ khi có backend/khôi phục riêng. |
| **NGO/NfE transport** | Gửi/nhận các message/ghosts/snapshots sau khi kết nối. | Không quyết định một nhóm được tạo bao nhiêu ticket khi timeout. |

**Lượt chạy thực hành chính:** một **dedicated server riêng và hai client** kết nối **trực tiếp** tới server thử nghiệm được cấu hình. Nếu muốn kiểm tra Relay, làm **ca kết nối riêng** sau khi xác nhận server/client cơ bản hoạt động, thiết lập allocation/join chính xác theo topology và dịch vụ. Không lấy một Relay join code thay cho `matchId`, không ghi join code/secret vào nhật ký công khai.

### Hợp đồng ghép trận của đề bài

Backend chỉ nhận một ticket mới khi party **không có yêu cầu còn hiệu lực**. Với hai người chơi, chỉ ghép khi:

1. Cùng **chế độ hợp tác** đã chọn.
2. Cùng **giao thức game** (ví dụ `protocol=7`, không coi `6` và `7` tương thích).
3. **Cả hai đồng ý chơi chéo** khi ghép PC và điện thoại.
4. Chọn khu vực có RTT **của từng người đều nhỏ hơn 120 ms**. Không lấy trung bình chung để che một người vượt ngưỡng.

Nếu có nhiều khu vực hợp lệ, một quy tắc minh họa là chọn vùng có **RTT lớn nhất giữa hai người thấp nhất** (minimize worst-case latency), sau đó so tổng RTT và dùng tên vùng để quyết định khi hòa. Đề bài chỉ yêu cầu ưu tiên vùng gần nhất cho **cả hai**; quy tắc phụ nêu ra để thuật toán có kết quả xác định khi nhiều vùng cùng đạt.

### N1–N5 là các sự kiện **độc lập**

| Ca | Dữ kiện cố định | Quyết định |
| --- | --- | --- |
| **N1** | G01/G02 cùng giao thức **7**, cả hai bật crossplay. Đông: **42/90 ms**; Tây: **130/25 ms**. | Chọn **Đông** vì **42 và 90 đều < 120**; Tây bị loại do **130 ≥ 120**, dù RTT trung bình của Tây có thể thấp. |
| **N2** | Điện thoại G02 chỉ hỗ trợ giao thức **6**, bên kia yêu cầu **7**. | **Không vào phòng**; thông báo cập nhật client/protocol trước khi tham gia. |
| **N3** | G02 **hủy ở giây 15**; callback ghép thành công về **giây 17**. | Ticket đã Cancelled: **bỏ kết quả muộn**, không mở kết nối và không tạo phiên thừa. Backend cần xử lý cancel/đóng allocation nếu đã tạo. |
| **N4** | Ticket cũ **timeout giây 30**; người chơi Retry **giây 31**. | Đánh dấu ticket cũ terminal, tạo **ticket ID mới**, vô hiệu hóa ticket cũ; callback cũ không được làm hỏng lượt mới. |
| **N5** | **Chủ phòng rời trước khi cả hai sẵn sàng**, một lời mời cũ được mở lại. | Theo quy ước bài: **kết thúc phiên**, vô hiệu hóa invite/room cũ và **trả người còn lại về sảnh**. Không tự tái nhập phòng bằng lời mời cũ. |

**Đừng tự tách party khi ticket hết hạn.** Timeout kết thúc **yêu cầu ghép** chứ không nhất thiết xóa thành viên G01/G02 khỏi nhóm; nhóm vẫn có thể chủ động retry bằng ID mới. Trong N5, “chủ phòng” là **leader nghiệp vụ của room/party**, **không** phải process của dedicated server; việc leader rời dẫn tới đóng **phiên** theo quy ước, server vẫn có thể chạy cho phiên khác.

### Vòng đời và xử lý callback đến muộn

```text
Lobby → Searching(ticket A)
            ├─ Match accepted → Connecting(session S) → InRoom khi đủ ready
            ├─ Cancel → Lobby, ticket A = Cancelled
            ├─ Timeout → Lobby, ticket A = TimedOut
            └─ Failed → Lobby, ticket A = Failed

Searching(ticket B) sau khi A terminal:
    Chỉ accept callback mang đúng ticket B.
    Callback success của A → stale, phải reject và reconcile ở backend.

Connecting(session S) + leader leave trước cả hai ready:
    Session S = Ended; invite S vô hiệu → những người còn lại về Lobby.
```

Client nên lưu **`partyId`, `ticketId`, `matchId`, `sessionId`, `protocol`, `region` và trạng thái terminal** trong log/telemetry không chứa token. Backend phải dùng cập nhật nguyên tử hoặc cơ chế tương đương để **không có hai live tickets cho một party**; chỉ so ID ở UI **chưa đủ** vì kết quả có thể đồng thời đến từ nhiều tiến trình.

## 6. C# thuần: quy tắc chọn vùng và sổ trạng thái ticket

Code này dùng **C# thông thường**, không gọi trực tiếp dịch vụ Matchmaker, Relay hoặc NGO. Mục tiêu là **kiểm thử logic hợp đồng** trước khi nối backend thật. Khi chạy online, backend vẫn phải là nguồn thẩm quyền cuối cùng, xác thực thành viên party và xử lý hủy/match đồng thời bằng cập nhật nguyên tử.

Tạo **`PartyMatchRules.cs`** trong runtime assembly:

```csharp
using System;
using System.Collections.Generic;

public readonly struct RegionLatency
{
    public readonly string Name;
    public readonly int G01Ms;
    public readonly int G02Ms;

    public RegionLatency(string name, int g01Ms, int g02Ms)
    {
        Name = name;
        G01Ms = g01Ms;
        G02Ms = g02Ms;
    }
}

public static class PartyMatchRules
{
    public const int RttLimitExclusiveMs = 120;
    public const float TicketTimeoutSeconds = 30f;

    public static bool AreCompatible(
        string modeG01, int protocolG01, bool crossplayG01,
        string modeG02, int protocolG02, bool crossplayG02)
    {
        return !string.IsNullOrWhiteSpace(modeG01) &&
               string.Equals(modeG01, modeG02,
                   StringComparison.Ordinal) &&
               protocolG01 == protocolG02 &&
               crossplayG01 && crossplayG02;
    }

    // Trước hết lọc vùng hợp lệ cho CẢ HAI.
    // Nếu nhiều vùng đạt, ưu tiên RTT lớn nhất thấp hơn,
    // sau đó tổng RTT thấp hơn và tên vùng theo thứ tự chữ.
    public static string SelectRegion(
        IReadOnlyList<RegionLatency> regions)
    {
        if (regions == null)
            return null;

        RegionLatency? best = null;

        foreach (RegionLatency item in regions)
        {
            if (string.IsNullOrWhiteSpace(item.Name) ||
                item.G01Ms < 0 || item.G02Ms < 0 ||
                item.G01Ms >= RttLimitExclusiveMs ||
                item.G02Ms >= RttLimitExclusiveMs)
                continue;

            if (!best.HasValue)
            {
                best = item;
                continue;
            }

            RegionLatency old = best.Value;
            int worst = Math.Max(item.G01Ms, item.G02Ms);
            int oldWorst = Math.Max(old.G01Ms, old.G02Ms);
            int sum = item.G01Ms + item.G02Ms;
            int oldSum = old.G01Ms + old.G02Ms;

            if (worst < oldWorst ||
                (worst == oldWorst && sum < oldSum) ||
                (worst == oldWorst && sum == oldSum &&
                 string.CompareOrdinal(item.Name, old.Name) < 0))
                best = item;
        }

        return best.HasValue ? best.Value.Name : null;
    }
}

public enum TicketState
{
    Searching,
    Cancelled,
    TimedOut,
    Matched
}

public enum RoomPhase
{
    Lobby,
    Connecting,
    InRoom
}

// Sổ trạng thái PHÍA CLIENT để chặn callback cũ.
// Backend phải lưu trạng thái tương ứng và không dựa vào
// lời khai client để quyết định match/admission.
public sealed class PartyMatchLedger
{
    private readonly Dictionary<string, TicketState> tickets =
        new Dictionary<string, TicketState>(
            StringComparer.Ordinal);
    private readonly HashSet<string> readyPlayers =
        new HashSet<string>(StringComparer.Ordinal);

    public string PartyId { get; }
    public string ActiveTicketId { get; private set; }
    public string SessionId { get; private set; }
    public RoomPhase Phase { get; private set; } = RoomPhase.Lobby;

    public PartyMatchLedger(string partyId)
    {
        if (string.IsNullOrWhiteSpace(partyId))
            throw new ArgumentException(
                "PartyId không hợp lệ.", nameof(partyId));
        PartyId = partyId;
    }

    public bool TryBegin(string ticketId)
    {
        if (Phase != RoomPhase.Lobby ||
            ActiveTicketId != null ||
            string.IsNullOrWhiteSpace(ticketId) ||
            tickets.ContainsKey(ticketId))
            return false;

        tickets.Add(ticketId, TicketState.Searching);
        ActiveTicketId = ticketId;
        return true;
    }

    public TicketState? StatusOf(string ticketId)
    {
        if (string.IsNullOrWhiteSpace(ticketId))
            return null;

        return tickets.TryGetValue(ticketId, out TicketState state)
            ? state : (TicketState?)null;
    }

    public bool Cancel(string ticketId) =>
        FinishSearching(ticketId, TicketState.Cancelled);

    public bool Expire(string ticketId, float elapsedSeconds)
    {
        return elapsedSeconds >= PartyMatchRules.TicketTimeoutSeconds &&
               FinishSearching(ticketId, TicketState.TimedOut);
    }

    private bool FinishSearching(string ticketId, TicketState terminal)
    {
        if (string.IsNullOrWhiteSpace(ticketId) ||
            ActiveTicketId != ticketId ||
            !tickets.TryGetValue(ticketId, out TicketState state) ||
            state != TicketState.Searching)
            return false;

        tickets[ticketId] = terminal; // Giữ lịch sử theo ID.
        ActiveTicketId = null;
        return true; // PartyId không đổi.
    }

    public bool TryAcceptMatch(string ticketId, string sessionId)
    {
        if (string.IsNullOrWhiteSpace(ticketId) ||
            ActiveTicketId != ticketId ||
            !tickets.TryGetValue(ticketId, out TicketState state) ||
            state != TicketState.Searching ||
            string.IsNullOrWhiteSpace(sessionId))
            return false;

        tickets[ticketId] = TicketState.Matched;
        ActiveTicketId = null;
        SessionId = sessionId;
        readyPlayers.Clear();
        Phase = RoomPhase.Connecting;
        return true;
    }

    public bool MarkReady(string sessionId, string playerId)
    {
        if (Phase != RoomPhase.Connecting ||
            SessionId != sessionId ||
            (playerId != "G01" && playerId != "G02"))
            return false;

        readyPlayers.Add(playerId);
        if (readyPlayers.Count == 2)
            Phase = RoomPhase.InRoom;
        return true;
    }

    // Chỉ gọi sau khi backend/server xác nhận leader đã rời
    // khi CHƯA đủ hai người sẵn sàng.
    public bool CloseWhenLeaderLeavesBeforeReady(string sessionId)
    {
        if (Phase != RoomPhase.Connecting ||
            SessionId != sessionId)
            return false;

        ResetRoom();
        return true;
    }

    public bool IsCurrentInvite(string sessionId)
    {
        return !string.IsNullOrWhiteSpace(sessionId) &&
               SessionId == sessionId &&
               (Phase == RoomPhase.Connecting ||
                Phase == RoomPhase.InRoom);
    }

    public void EndSession()
    {
        if (SessionId != null)
            ResetRoom();
    }

    private void ResetRoom()
    {
        SessionId = null;
        readyPlayers.Clear();
        Phase = RoomPhase.Lobby;
    }
}
```

**Giới hạn cố ý của demo:**

- `RegionLatency` nhận độ trễ đã đo; nó **không tự ping** server hoặc chuẩn hóa packet loss/jitter. RTT âm hoặc **đúng 120 ms** bị loại vì đề yêu cầu **dưới 120 ms**.
- `PartyMatchLedger` cố định **hai ID `G01`, `G02`** theo tình huống học tập. Khi xây game tổng quát, danh sách thành viên và quyền leader phải được backend xác thực.
- `Expire` nhận thời gian đã trôi qua theo đồng hồ **monotonic** do orchestrator cung cấp, không dùng `Time.time` chịu `timeScale`; backend còn phải thực thi expiry theo thời gian server.
- `TryBegin` ngăn party có **hai ticket searching** ở phía client; party không tự tách khi timeout vì `PartyId` và membership của backend vẫn giữ.
- `TryAcceptMatch` **không mở socket** và không khẳng định đã được server admission; chỉ chuyển control-plane phase sang `Connecting`. Khi nhận callback trễ, hàm trả `false`, nhưng backend vẫn phải tombstone ticket và release allocation/room thừa nếu đã tạo.
- `CloseWhenLeaderLeavesBeforeReady` giả định **sự kiện leader rời đã được backend xác minh**. Không cho client khác gọi nó tùy ý để đóng phiên của người khác. Việc invalid invite/đưa G02 về lobby phải diễn ra **trên server và được phát cho client**, không chỉ đổi một biến cục bộ.
- Lịch sử `tickets` giữ ID để nhận diện sự kiện trùng trong một phiên chạy. Production cần TTL/giới hạn lưu, persistent backend audit và truy vấn trạng thái sau khi ứng dụng khởi động lại.

## 7. NUnit: kiểm tra N1–N5 mà không cần mạng thật

Tạo **`PartyMatchRulesTests.cs`** trong Edit Mode test assembly. Các hàm C# thuần không phụ thuộc Unity Transport hoặc tài khoản Matchmaker; vì thế bài test tập trung vào **luật nhóm, ranh giới RTT và race theo ticket ID**.

```csharp
using NUnit.Framework;

public sealed class PartyMatchRulesTests
{
    [Test]
    public void N1_OnlyEastHasBothRttBelow120()
    {
        Assert.IsTrue(PartyMatchRules.AreCompatible(
            "Coop", 7, true, "Coop", 7, true));

        string region = PartyMatchRules.SelectRegion(
            new[]
            {
                new RegionLatency("Đông", 42, 90),
                new RegionLatency("Tây", 130, 25)
            });

        Assert.AreEqual("Đông", region);
    }

    [Test]
    public void N2_Protocol6OnPhoneMustBeUpdated()
    {
        Assert.IsFalse(PartyMatchRules.AreCompatible(
            "Coop", 7, true, "Coop", 6, true));
    }

    [Test]
    public void Boundary120IsNotBelow120()
    {
        Assert.IsNull(PartyMatchRules.SelectRegion(
            new[] { new RegionLatency("Đông", 120, 20) }));
    }

    [Test]
    public void N3_CancelAt15_RejectsSuccessArrivingAt17()
    {
        var book = new PartyMatchLedger("party-G01-G02");
        Assert.IsTrue(book.TryBegin("req-N3"));

        // Mốc giả lập t=15: G02 hủy.
        Assert.IsTrue(book.Cancel("req-N3"));

        // Mốc giả lập t=17: callback success đến muộn.
        Assert.IsFalse(
            book.TryAcceptMatch("req-N3", "session-stale"));
        Assert.AreEqual(TicketState.Cancelled,
            book.StatusOf("req-N3"));
        Assert.AreEqual(RoomPhase.Lobby, book.Phase);
        Assert.IsNull(book.SessionId);
    }

    [Test]
    public void N4_TimeoutAt30_RetryAt31_UsesNewRequestId()
    {
        var book = new PartyMatchLedger("party-G01-G02");
        Assert.IsTrue(book.TryBegin("req-N4-old"));
        Assert.IsFalse(book.Expire("req-N4-old", 29.9f));
        Assert.IsTrue(book.Expire("req-N4-old", 30f));

        // Mốc giả lập t=31: người chơi Retry.
        Assert.IsTrue(book.TryBegin("req-N4-new"));
        Assert.AreEqual("req-N4-new", book.ActiveTicketId);

        Assert.IsFalse(
            book.TryAcceptMatch("req-N4-old", "room-stale"));
        Assert.IsFalse(book.TryBegin("req-N4-new"));
        Assert.AreEqual(TicketState.TimedOut,
            book.StatusOf("req-N4-old"));
        Assert.AreEqual(TicketState.Searching,
            book.StatusOf("req-N4-new"));
        Assert.AreEqual("party-G01-G02", book.PartyId);
        Assert.IsNull(book.SessionId);
    }

    [Test]
    public void N5_LeaderLeavesBeforeBothReady_EndsRoom()
    {
        var book = new PartyMatchLedger("party-G01-G02");
        Assert.IsTrue(book.TryBegin("req-N5"));
        Assert.IsTrue(
            book.TryAcceptMatch("req-N5", "session-N5"));
        Assert.IsTrue(book.MarkReady("session-N5", "G02"));
        Assert.AreEqual(RoomPhase.Connecting, book.Phase);

        // Sự kiện leader G01 rời đã được server xác minh.
        Assert.IsTrue(
            book.CloseWhenLeaderLeavesBeforeReady("session-N5"));

        Assert.AreEqual(RoomPhase.Lobby, book.Phase);
        Assert.IsFalse(book.IsCurrentInvite("session-N5"));
        Assert.IsFalse(book.MarkReady("session-N5", "G01"));
        Assert.AreEqual("party-G01-G02", book.PartyId);
    }

    [Test]
    public void BothReady_EnterRoom_ButCannotCreateSecondTicket()
    {
        var book = new PartyMatchLedger("party-G01-G02");
        Assert.IsTrue(book.TryBegin("req-live"));
        Assert.IsFalse(book.TryBegin("req-duplicate"));

        Assert.IsTrue(
            book.TryAcceptMatch("req-live", "session-live"));
        Assert.IsTrue(book.MarkReady("session-live", "G01"));
        Assert.IsTrue(book.MarkReady("session-live", "G02"));
        Assert.AreEqual(RoomPhase.InRoom, book.Phase);
        Assert.IsFalse(book.TryBegin("req-after-match"));

        book.EndSession();
        Assert.IsTrue(book.TryBegin("req-after-room-end"));
    }
}
```

**Cách hiểu test N3/N4:** mốc thời gian 15/17/30/31 là **dữ kiện của ca mô phỏng**, không phải `yield return WaitForSeconds` trong NUnit. `Expire(..., 30f)` giả lập orchestrator đã quan sát hết hạn; trong player thật cần dùng **server time/monotonic timeout** và nhận cancel acknowledgment đúng ID.

Các test chứng minh **client sẽ không áp callback cũ**, nhưng không chứng minh server đã dọn allocation. Để kiểm tra “không để lại phiên thừa” trong N3/N4, cần một **integration test backend**: truy vấn trạng thái ticket cũ, session allocation, invite và log; xác nhận ticket terminal/room không còn admission hợp lệ. Khi kết quả Matchmaker thành công và cancel diễn ra đồng thời, backend phải có quy ước ưu tiên/đối soát nguyên tử; chỉ so `ticketId` ở client là chưa đủ.

## 8. Dùng NGO biểu diễn điểm chung trên dedicated server

Trong hướng NGO đã chọn, điểm chung phải thuộc **một NetworkObject tồn tại trên server**, không phải được cộng độc lập ở hai clients. `NetworkVariable` đồng bộ trạng thái đã xác nhận đến client đã được kết nối, kể cả **giá trị hiện tại khi một client mới spawn lại object sau reconnect**.

Tạo file **`CoopSessionState.cs`** trong một project đã cài package **Netcode for GameObjects** và dependencies tương thích:

```csharp
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;

public sealed class CoopSessionState : NetworkBehaviour
{
    public NetworkVariable<int> TeamScore =
        new NetworkVariable<int>(
            0,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public NetworkVariable<FixedString64Bytes> MatchId =
        new NetworkVariable<FixedString64Bytes>(
            default(FixedString64Bytes),
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public NetworkVariable<FixedString64Bytes> SessionId =
        new NetworkVariable<FixedString64Bytes>(
            default(FixedString64Bytes),
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    // Server gọi sau khi session allocation được xác nhận.
    public void InitializeOnServer(string matchId, string sessionId)
    {
        if (!IsServer) return;

        MatchId.Value = new FixedString64Bytes(matchId);
        SessionId.Value = new FixedString64Bytes(sessionId);
        TeamScore.Value = 0;
        LogSnapshot("init");
    }

    // Chỉ đường gameplay SERVER đã validate objective mới gọi.
    public void AwardPointOnValidatedServerEvent()
    {
        if (!IsServer) return;
        TeamScore.Value += 1;
        LogSnapshot("score-awarded");
    }

    public override void OnNetworkSpawn()
    {
        TeamScore.OnValueChanged += OnScoreChanged;

        // Đọc initial snapshot; OnValueChanged không thay thế
        // thao tác đọc state ngay khi object spawn/rejoin.
        LogSnapshot("spawn-or-rejoin");
    }

    public override void OnNetworkDespawn()
    {
        TeamScore.OnValueChanged -= OnScoreChanged;
    }

    private void OnScoreChanged(int previous, int current)
    {
        LogSnapshot("score-changed");
    }

    private void LogSnapshot(string reason)
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        if (!IsSpawned || NetworkManager == null)
            return;

        string role = IsServer ? "server" : "client";
        Debug.Log(
            $"[COOP_STATE] role={role} clientId=" +
            $"{NetworkManager.LocalClientId} " +
            $"matchId={MatchId.Value} " +
            $"sessionId={SessionId.Value} " +
            $"teamScore={TeamScore.Value} " +
            $"reason={reason}");
#endif
    }
}
```

### Cấu hình và quy tắc của ví dụ

1. Tạo prefab network với `NetworkObject` và `CoopSessionState`; đăng ký prefab theo cấu hình NGO. Chỉ **dedicated server** spawn instance dùng chung.
2. Khi server đã được cấp `matchId`/`sessionId` từ session coordinator, gọi `InitializeOnServer(...)` **một lần cho phiên mới**, trước khi cho clients tham gia hoặc trước khi báo session sẵn sàng. Đừng gọi hàm này ở mỗi lần client reconnect vì sẽ **reset điểm về 0**.
3. Khi objective được server xác minh, gọi `AwardPointOnValidatedServerEvent()`. Không expose RPC kiểu “client yêu cầu cộng 10 điểm” mà server tin ngay; hãy validate tương tác, quyền điều khiển và chống phát sự kiện trùng.
4. Hai clients G01/G02 nhận các `NetworkVariable` từ server. G02 có thể ngắt kết nối và vào lại bằng **session ID/admission hợp lệ**, sau đó đọc score hiện hành khi `OnNetworkSpawn`.
5. `FixedString64Bytes` chứa **ID không bí mật, độ dài giới hạn**. Không đưa Relay join code, access token, password hoặc thông tin cá nhân vào `NetworkVariable` hay log.
6. Khi bản NGO/package khác API hoặc cấu hình serialization, kiểm tra tài liệu package đang cài. Mẫu trên **không tự triển khai đăng nhập, xác thực admission, reconnect handshake, transport, persistence hoặc ghép trận**.

**Nếu làm tương tự bằng Netcode for Entities:** `TeamScore` sẽ nằm trong dữ liệu ECS của ghost có server authority, được replicate theo ghost snapshot. Hệ xử lý objective trên server cập nhật điểm, client render ghost state; không đặt cộng điểm trong predicted system có thể re-simulate nhiều lần. Đây là khác biệt **mô hình dữ liệu**, trong khi các ràng buộc `matchId/sessionId` và idempotent scoring vẫn giống nhau về mặt nghiệp vụ.

### Tránh gọi “kết nối lại” khi đã tạo trận mới

Reconnection là tiếp tục **cùng `sessionId`** (và cùng match theo thiết kế), thường qua **một kết nối client mới** có `ClientId` mới. Server xác thực danh tính G02 và slot cũ trước khi cho join, trả snapshot điểm/đối tượng hiện tại. Nếu `sessionId` đã hết hạn hoặc N5 đã đóng room, phải **trả về lobby**, không tự tạo session khác rồi coi đó là reconnect thành công. Một dedicated server bị restart không tự khôi phục điểm nếu backend chưa lưu snapshot bền vững.

## 9. Đo chuyển động để so sánh NGO và NfE công bằng

Không chỉ đo “mở phòng thành công”. Nếu cần chọn kiến trúc Netcode cho gameplay, phải xem **đường đi input và chất lượng hiển thị** tại cùng điều kiện mạng.

### Hai pipeline cần ghi rõ

| Bước | Bản NGO điển hình trong game GameObject | Bản NfE nếu triển khai so sánh |
| --- | --- | --- |
| Thu input | `PlayerInput`/Input System đọc di chuyển, ghép với tick/sequence của game. | Input data cho owner, tổ chức theo tick trong hệ thống input ECS phù hợp phiên bản. |
| Gửi lên server | RPC/message được validate và đưa vào simulation authoritative. | Input commands của predicted ghost theo network tick, xử lý trong hệ simulation. |
| Server tính movement | Unity component/physics theo cấu hình server, phát state/transform. | ECS systems chạy ở server, phát ghost snapshots. |
| Client owner | Có thể chờ server, anticipation hoặc **custom prediction + reconciliation**. | Predicted ghost chạy local, rồi resimulate theo snapshot authoritative khi cần. |
| Client nhìn người khác | Thường dùng transform interpolation/smoothing theo mạng. | Interpolated ghosts theo snapshot timeline. |
| Side effects | Gắn vào sự kiện server xác nhận; tránh bắn/nhận thưởng hai lần sau reconnect. | Càng phải tránh phát lại hiệu ứng trong những lần prediction re-simulation. |
| Công cụ đo | Profiler, network metrics, NGO transport/snapshot counters theo gói. | Profiler, ghost metrics và prediction tick/re-simulation diagnostics theo gói. |

**Ba phương án không được gọi bằng cùng một tên:**

- **Interpolation:** hiển thị giữa hai trạng thái đã biết, thường chậm lại một chút để mượt. Không giúp owner nhận phản hồi tức thời từ lệnh vừa bấm.
- **Anticipation:** hiển thị kết quả dự kiến mà không nhất thiết có cơ chế rollback/replay tổng quát. Có thể đủ cho tương tác ít ràng buộc.
- **Prediction + reconciliation:** mô phỏng local theo tick, nhận state server, rollback/replay input còn lại; khó hơn vì logic cần tái chạy nhất quán.

Một bài kiểm chứng movement có thể dùng cùng vận tốc, cùng input sequence, cùng player/collider, cùng tick rate và cùng điều kiện mô phỏng latency. Trong lần đo với NfE, ghi số lần resimulation và sai số correction; trong bản NGO nếu **chưa có prediction**, đánh dấu “không áp dụng” thay vì bịa số replay tick bằng 0. Đối với N1, **90 ms RTT** nằm dưới ngưỡng chọn vùng **120 ms**, nhưng vẫn có thể gây cảm giác trễ nếu client đợi server; quyết định chọn vùng **không thay thế** thiết kế phản hồi input.

### Thước đo nên có trong báo cáo

| Metric | Đơn vị / cách hiểu | Tác dụng |
| --- | --- | --- |
| RTT của G01/G02 tới vùng | ms, đo độc lập từng thiết bị | Lọc vùng có cả hai **dưới 120 ms**. |
| Packet loss / jitter | % gói / ms theo công cụ transport | Giải thích giật dù RTT trung bình thấp. |
| Input-to-visual feedback | ms từ lệnh tới phản hồi local có thể quan sát | Đánh giá anticipation/prediction, không chỉ ping. |
| Authoritative correction magnitude | world units hoặc góc, theo tick | So chất lượng prediction với luật server. |
| Prediction re-simulation | số tick được replay, số lần correction | Quan sát chi phí/tính ổn định của pipeline NfE hoặc custom NGO. |
| Snapshot bandwidth | bytes/s nhận/gửi, số snapshot | Kiểm soát chi phí replicate trên mobile. |
| CPU/GPU P50/P95 | ms/frame trên thiết bị đích | Không quy FPS giảm tất cả cho networking. |
| Object/ghost count | số đối tượng replicate, độ thường xuyên thay đổi | Bảo đảm hai bản so cùng workload. |

**Đừng so bản NGO với 2 player + 200 GameObject render đầy đủ với bản NfE chỉ tính 2 input ghosts không hiển thị.** Muốn so model dữ liệu cần thống nhất lượng công việc; muốn so toàn game phải tính cả chuyển dữ liệu lên render, scene objects, animation, physics và UI.

## 10. Thử dedicated server + hai clients và xác minh sau reconnect

Lượt chạy chính **không dùng client làm NGO Host**: xây **một server player riêng** và hai client builds, chạy ba tiến trình. Đây là cách tách rõ vòng đời G01/G02 khỏi máy chủ có thẩm quyền, nhất là trong N5 (leader nghiệp vụ rời nhưng server có thể tiếp tục chạy).

### Bố trí phiên test

```text
Process A: Dedicated Server
    └─ NGO NetworkManager / Unity Transport
       └─ CoopSessionState(server authority)
          matchId=M-TEST-01
          sessionId=S-TEST-01
          teamScore=3 (sau khi server xác minh 3 mục tiêu)

Process B: Client G01 (PC)
    └─ admission đúng session S-TEST-01
       └─ đọc matchId, sessionId, teamScore từ server

Process C: Client G02 (mobile)
    └─ admission đúng session S-TEST-01
       └─ nhận snapshot, ngắt kết nối có kiểm soát rồi join lại
```

Các ID trong sơ đồ là **giá trị mẫu để đối chiếu log**, không phải token/địa chỉ server thật. Trong integration thật, hãy lấy ID từ **assignment/admission đã xác thực** thay vì hard-code hoặc tự tin vào string do client đưa lên.

### Các bước chạy

1. **Build:** tạo server build với cấu hình NGO transport riêng và hai client builds (G01 PC, G02 điện thoại) dùng **cùng protocol 7**, cùng phiên bản schema/prefabs/gameplay. Đặt graphics/input phù hợp mobile; server không cần render gameplay như client.
2. **Giai đoạn control plane:** backend tạo `partyId` có G01/G02, nhận một `ticketId`, kiểm tra mode/crossplay/RTT và trả assignment `matchId`, `sessionId`, endpoint/admission. Với N1, vùng **Đông** hợp lệ; N2 phải bị chặn ngay từ compatibility check.
3. **Kết nối:** khởi chạy dedicated server, spawn `CoopSessionState`, cấu hình ID **trước khi công bố phiên có thể join**; cho G01/G02 kết nối bằng transport và admission đã cấp. Lượt đầu dùng **đường trực tiếp** để giảm biến số.
4. **Điểm chung:** server xác minh 3 objective độc lập, mỗi objective cộng **1 điểm** một lần; `TeamScore` lên **3**. Cả hai clients thấy **3**, không được gửi RPC tự cộng điểm.
5. **Ngắt G02:** ngắt kết nối G02 có kiểm soát, **không** dừng dedicated server; G01 tiếp tục thấy session/score authoritative. Backend giữ slot G02 theo chính sách reconnect có giới hạn thời gian.
6. **Nối lại G02:** G02 xác thực cùng `sessionId`, nhận kết nối mới, chờ `CoopSessionState` spawn/snapshot. G02 phải thấy `matchId`, `sessionId` như trước và điểm **3**, không tạo phiên khác hay cộng điểm lại.
7. **Đối chiếu ba log:** kiểm tra dòng trạng thái của server, G01, G02 sau G02 nối lại. Đồng nhất ID **và điểm**; `NetworkObjectId`/`ClientId` được phép thay đổi khi reconnect.
8. **Mã phiên hết hiệu lực:** sau khi backend đóng S-TEST-01, thử mở lại invite/admission cũ. Server phải từ chối, client hiển thị phiên không còn hợp lệ và **quay về lobby**, không kết nối lại như một phiên mới.
9. **Thử N5:** tạo phiên test khác, chỉ có một người Ready, sau đó leader rời; backend đóng phòng, vô hiệu invite, hai phía quay lobby. Không gộp dữ liệu test N5 vào ca reconnect thành công ở trên.

### Ba dòng log nên khớp nhau

```text
SERVER  [COOP_STATE] matchId=M-TEST-01 sessionId=S-TEST-01 teamScore=3
G01-PC  [COOP_STATE] matchId=M-TEST-01 sessionId=S-TEST-01 teamScore=3
G02-MOB [COOP_STATE] matchId=M-TEST-01 sessionId=S-TEST-01 teamScore=3
```

Đây là **kết quả kỳ vọng** sau khi replication đã hoàn tất, không phải log thu được từ thiết bị thực. Nếu G02 log score **0** trong một frame khi đang spawn nhưng sau đó lên 3, cần xem trình tự cấu hình/sync; chỉ đối chiếu ở mốc **session initialized và snapshot sẵn sàng**. Nếu server/G01 đang 3 mà G02 tiếp tục 0 hoặc match/session khác, ghi FAIL và kiểm tra admission, spawn, stale snapshot hoặc logic reset điểm.

**Lưu ý kiến trúc:** một bản NGO cơ bản có `NetworkVariable` giúp client nhận **state hiện tại khi spawn**; ứng dụng vẫn phải tự triển khai **disconnection detection, retry/backoff, admission, resume slot, xóa input giữ cũ và UI trở về lobby**. Không coi việc `StartClient()` lại là “hỗ trợ reconnect hoàn chỉnh”. Relay nếu được dùng cho topology phù hợp cũng **không tự khôi phục session**.

## 11. Đọc số liệu tải thấp/cao mà không gán nhầm nguyên nhân

Nhóm đặt **hai ngưỡng nghiệm thu** trong tình huống này:

- Trung vị thời gian chờ tìm trận **không quá 20 giây**.
- Tỷ lệ nối lại thành công **ít nhất 90%** trên các lượt reconnect được ghi nhận.

Dữ kiện quan sát được:

| Chỉ số | Đợt tải thấp | Đợt tải cao | Ngưỡng |
| --- | ---: | ---: | --- |
| Phòng hoạt động | **20** | **80** | Chỉ là mức tải của phép thử. |
| Thời gian chờ trung vị | **8 s** | **22 s** | **≤ 20 s** |
| Lượt reconnect thành công / tổng lượt | **19/20** | **34/40** | Đếm **một kết quả cuối** cho mỗi lần reconnect. |
| Tỷ lệ nối lại | **95%** | **85%** | **≥ 90%** |
| Đánh giá | **Đạt cả hai ngưỡng** | **Không đạt cả hai ngưỡng** | Không suy nguyên nhân chỉ từ tương quan. |

Phép tính:

\[
p_\text{thấp}=\frac{19}{20}\times100\%=95\%,
\qquad
p_\text{cao}=\frac{34}{40}\times100\%=85\%.
\]

Tỷ lệ nối lại **giảm 10 điểm phần trăm** (từ 95% xuống 85%). Trung vị tăng **14 giây** (từ 8 lên 22), đợt cao vượt mục tiêu **2 giây**, còn reconnect thiếu **5 điểm phần trăm** so với yêu cầu 90%. Số phòng tăng từ 20 lên 80 (**gấp 4**), nhưng đó **không chứng minh** số phòng trực tiếp làm lỗi reconnect: còn có thể do phân bổ server, hết capacity, xác thực slot, thiết lập transport, mobile backgrounding, timeout hay vùng mạng.

### Cần đo thêm hai chặng quan trọng

```text
Người chơi bấm Find
  ├─ T_queue: vào hàng chờ đến khi Matchmaker quyết định match
  ├─ T_allocate: cấp/khởi động phòng hoặc dedicated server
  ├─ T_connect: thiết lập endpoint / transport / admission
  └─ T_ready: cả hai client kết nối, nhận initial state và báo Ready
```

Thời gian chờ trung vị 8/22 giây trong đề **chưa chỉ rõ** bao gồm bước cấp phòng/kết nối hay chỉ là phần queue. Trước khi so sánh, phải thống nhất **mốc bắt đầu/kết thúc của metric**. Tối thiểu cần tách **thời gian phân bổ phòng** và **thời gian kết nối** như yêu cầu; có thể đo thêm queue, admission, initial snapshot và retry count.

| Mốc cần log | ID liên kết | Câu hỏi cần trả lời |
| --- | --- | --- |
| `ticket-created` / `ticket-closed` | `partyId`, `ticketId` | Có party nào giữ hơn một ticket đang tìm? Có callback cũ được đếm hai lần? |
| `match-accepted` | `ticketId`, `matchId`, `region` | Khu vực/crossplay/protocol hợp lệ? Match được nhận sau cancel hay không? |
| `room-allocated` | `matchId`, `sessionId` | Allocation chậm do capacity, khởi động server hay lỗi session? |
| `transport-connected` | `sessionId`, player ID | G01/G02 tốn bao lâu để kết nối; direct hay Relay? |
| `player-ready` | `sessionId`, G01/G02 | Có delay sau connect do tải scene/spawn/sync state? |
| `reconnect-begin` / `reconnect-final` | `sessionId`, reconnect attempt ID | Thành công/thất bại một lần, không đếm trùng callback hoặc retry con. |
| `session-ended` / `invite-revoked` | `sessionId` | N5 có còn đường rejoin qua invite cũ không? |

**Quan trọng:** mỗi sự kiện trong log cần timestamp và nguồn (`client`, `backend`, `server`) để phân tích. Đồng hồ các thiết bị có thể lệch; không lấy hiệu hai timestamp của hai máy làm latency tuyệt đối nếu chưa đồng bộ đồng hồ. Ưu tiên đo durations bằng đồng hồ monotonic **trên cùng tiến trình**, dùng correlation IDs để ghép mốc giữa tiến trình.

### Một lần reconnect chỉ có một kết quả cuối

G02 có thể gửi hai transport attempts trong cùng một **reconnect operation** do timeout; nếu attempt đầu báo thành công muộn, không được ghi cả hai lần là thành công. Backend cần một `reconnectOperationId` riêng và trạng thái cuối **Succeeded / Failed / Cancelled / Expired**, cập nhật một lần theo điều kiện nguyên tử. Retry transport là **lượt thử con**, không làm tăng mẫu số 19/20 hoặc 34/40 trừ khi nhóm đã định nghĩa metric như thế ngay từ đầu.

## 12. Bài thực hành `kiem-thu-ghep-tran`: từ hàng chờ đến phiên hai người

### Dữ kiện và chuẩn bị

G01 chơi trên **máy tính**, G02 trên **điện thoại**. Hai người muốn chơi cùng một chế độ hợp tác. Đây là **mô phỏng**; mọi ngưỡng do nhóm thử đặt. Hệ thống phải chỉ có **một yêu cầu tìm trận còn hiệu lực cho party**, kiểm tra **chế độ/giao thức/crossplay** trước khi cấp phiên, ưu tiên vùng có **mỗi RTT < 120 ms**, và **không tự tách party khi ticket hết hạn**.

Thiết lập bản Unity có các thành phần:

1. `PartyMatchRules` và `PartyMatchLedger` để kiểm soát logic phía client; server/backend có trạng thái ticket authoritative tương ứng.
2. Một service adapter **Matchmaker** nhận party ticket, cancel/expire và match assignment. Ghi `partyId`, `ticketId`, `matchId` tách biệt.
3. Một lớp kết nối **Transport/Relay tùy topology** nhận assignment, kết nối tới dedicated server; ghi `sessionId` và trạng thái admission.
4. NGO `NetworkManager`, prefab `CoopSessionState` và hệ server-side validate một objective cộng đúng 1 điểm.
5. Màn Lobby với trạng thái `Searching`, `Connecting`, `Ready`, `Error/Expired` và nút Cancel/Retry. Đừng cho kết quả callback cũ trực tiếp gọi `StartClient`.

### Phần A — Quyết định ghép: ca N1 và N2

**N1:** cả G01/G02 dùng **giao thức 7**, đều bật chơi chéo. Độ trễ ở **Đông** lần lượt **42 và 90 ms**; ở **Tây** lần lượt **130 và 25 ms**. Chạy `AreCompatible` rồi `SelectRegion`, ghi **vùng đạt và lý do loại vùng kia**. Không dùng trung bình RTT để cho phép một người vượt ngưỡng.

**N2:** giữ các điều kiện khác, đổi G02 về **giao thức 6**. Kiểm tra party **không được vào phòng**; UI cần thông báo bản điện thoại cần **cập nhật để dùng giao thức tương thích**, không âm thầm chọn transport khác rồi bỏ qua kiểm tra server.

### Phần B — Race của ticket: ca N3 và N4

**N3:** tạo ticket N3 cho party, G02 **Cancel ở giây 15**; giả lập backend callback match thành công tại **giây 17**. Yêu cầu kiểm tra: ticket đã Cancelled, không chuyển `Connecting`, không gửi admission, không để allocation cũ nhận người chơi. Nếu backend thực sự đã tạo phòng trong race, nó phải **reconcile/giải phóng hoặc vô hiệu admission** theo quy ước triển khai.

**N4:** tạo ticket **`req-N4-old`**, hết hạn **ở giây 30**; người chơi bấm Retry **ở giây 31**, tạo **`req-N4-new`**. Log phải có **hai ID khác nhau**, terminal state của ID cũ và active state của ID mới. Sau đó bơm kết quả thành công muộn gắn `req-N4-old`; UI/server phải bỏ qua, không đổi session của yêu cầu mới. Party vẫn giữ thành viên G01/G02, không tự tách vì timeout.

**Không tự tạo thêm một ticket “dự phòng” khi ticket đầu vẫn Searching.** Backend phải chống duplicate khi hai thiết bị cùng bấm Find hoặc khi mạng làm mất phản hồi tạo ticket; dùng idempotency của lệnh tạo yêu cầu theo party nếu service hỗ trợ, rồi tra cứu trạng thái thay vì tự cấp nhiều ticket.

### Phần C — Quy ước phòng và reconnect: ca N5 cùng chạy ba tiến trình

**N5:** leader của phòng rời **trước khi cả G01/G02 sẵn sàng**; backend đóng `sessionId` đó. Sau khi một client mở lại **invite cũ**, nó phải nhận kết quả phiên hết hạn/không hợp lệ và **quay về Lobby**. Không kết nối lén vào dedicated server còn đang chạy chỉ vì địa chỉ mạng vẫn truy cập được.

Ở **một phiên khác vẫn còn hiệu lực**, chạy **một dedicated server riêng + G01 PC + G02 mobile**. Cho server xác minh ba objective để team score bằng **3**. Ngắt G02 rồi cho kết nối lại bằng cùng session/identity; kiểm tra **matchId, sessionId và TeamScore** bằng nhau trên cả **ba nhật ký**. Ghi thêm client connection ID trước/sau để thấy ID tạm có thể đổi mà vẫn là một người chơi.

### Phần D — Đo hai đợt tải và tự đối chiếu

Chạy hoặc xử lý dữ liệu nhóm đã cung cấp theo **hai đợt độc lập**:

| Đợt | Phòng hoạt động | Chờ trung vị | Reconnect thành công |
| --- | ---: | ---: | ---: |
| Thấp | **20** | **8 giây** | **19/20** |
| Cao | **80** | **22 giây** | **34/40** |

So với hai mục tiêu **median ≤ 20 giây** và **reconnect ≥ 90%**. Sau đó lập kế hoạch đo thêm **room allocation duration** và **connection duration** (đặt tên metric, thời điểm bắt đầu/kết thúc, nguồn timestamp và correlation ID) trước khi kết luận vì sao tải cao kém hơn.

### Bảng tự đối chiếu kết quả

| Câu hỏi | Kết quả đúng |
| --- | --- |
| N1, vùng Đông với 42/90 ms | **Đạt** vì cả hai **dưới 120 ms**. |
| N1, vùng Tây với 130/25 ms | **Loại**, dù G02 có 25 ms; G01 vượt ngưỡng. |
| N1, khu vực được chọn | **Đông**. |
| N2, mobile protocol 6 khi yêu cầu protocol 7 | **Không vào phòng**, báo cần cập nhật client/protocol. |
| N3, cancel t=15 rồi success t=17 | **Bỏ success muộn**, không tạo/join phiên ngoài ý muốn; server cleanup theo ticket ID. |
| N4, timeout t=30 và retry t=31 | **Hai ticket ID khác nhau**, ticket cũ terminal, ticket mới active; không còn phiên thừa. |
| N4, party có tự tách khi timeout? | **Không**; nhóm chỉ retry hoặc rời theo thao tác chủ động. |
| N5, leader rời khi chưa đủ Ready | **Đóng phiên**, revoke invite cũ, người còn lại về Lobby. |
| Reconnect G02 vào phiên còn hiệu lực | Cùng **matchId/sessionId**, điểm đội **3** trên server, G01, G02; không cấp điểm lại. |
| Tải thấp: 19/20 | **95%**, đạt ngưỡng **≥ 90%**; chờ 8 s đạt **≤ 20 s**. |
| Tải cao: 34/40 | **85%**, không đạt; chờ 22 s cũng không đạt. |
| Mức giảm reconnect rate | **10 điểm phần trăm** (95% xuống 85%). |
| Phân tích nguyên nhân tải cao | Cần đo **phân bổ phòng và kết nối**, chưa kết luận do riêng Netcode hoặc room count. |

**Không trộn các ca độc lập:** N3/N4 đo race ticket, N5 đo phiên đã đóng, còn reconnect thành công phải diễn ra ở **một session khác chưa hết hạn**. Hai đợt tải 20 và 80 phòng là hai tập quan sát riêng; không cộng 19/20 với 34/40 rồi dùng một tỷ lệ gộp để đánh giá từng đợt. Điểm đội 3 trong ví dụ ba log là **giá trị được tạo có chủ đích trong bài test**, không phải kết quả đo từ server thật.

## 13. Lỗi thường gặp khi chọn Netcode và tổ chức phiên

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| G01 di chuyển có độ trễ dù RTT chỉ 90 ms | Chờ server snapshot trước khi render owner hoặc chưa có anticipation/prediction. | Đo input-to-visual; phân biệt interpolation, anticipation và tick prediction/replay. |
| Client G01 và G02 thấy nhân vật ở hai vị trí khác | Snapshot cũ/jitter, server correction hoặc authority bị cấu hình lệch. | Đối chiếu tick/input ID, server state, interpolation buffer và reconciliation. |
| NGO `NetworkTransform` hoạt động nhưng không rollback physics | Nhầm interpolation/anticipation với prediction đầy đủ. | Thiết kế input buffer/replay riêng hoặc đánh giá NfE predicted ghosts theo đúng package. |
| NfE predicted ghost phát âm thanh hai lần | Effect chạy lại khi prediction resimulate. | Chỉ phát side effect một lần theo event ID/confirmed tick, tách visual prediction khỏi authoritative reward. |
| Client tự thay điểm đội | Quyền ghi state hoặc RPC server validate không đúng. | `NetworkVariable`/ghost state server authoritative, kiểm tra owner và input trên server. |
| Máy tính vào phòng nhưng điện thoại protocol 6 bị kẹt ở Loading | Không kiểm tra protocol trước admission hoặc UI không báo cập nhật. | Chặn N2 ngay ở compatibility check, trả thông báo phiên bản phù hợp. |
| Chọn Tây cho N1 | Dùng ping trung bình thấp mà bỏ qua G01 130 ms. | Áp điều kiện **RTT của từng người < 120 ms** trước khi xếp hạng. |
| G02 hủy nhưng vẫn bị đưa vào phòng sau t=17 | Callback success cũ không gắn/so `ticketId`. | Terminal Cancelled, local gate và backend cancel/revoke allocation theo ticket. |
| Bấm Retry sau t=30 tạo hai phiên | Ticket cũ không hết hạn dứt điểm; chưa tách `requestId` và match assignment. | N4 dùng **hai ID khác nhau**, cập nhật nguyên tử backend, từ chối success stale. |
| Party tan rã khi timeout | Nhầm thời hạn ticket với quyền sở hữu nhóm. | Giữ `partyId`/membership, chỉ đóng yêu cầu ghép; cho retry chủ động. |
| G01 leader rời mà G02 vẫn dùng invite cũ vào phòng | Session/invite chưa bị revoke ở server. | Đóng N5 theo quy ước, từ chối admission cũ, đưa G02 về Lobby. |
| Relay join code được dùng làm mã trận | Nhầm transport access với match/session identity. | Giữ `ticketId`, `matchId`, `sessionId` độc lập, token Relay là secret có lifetime riêng. |
| G02 rejoin nhưng điểm đội trở về 0 | Reset score trong `OnNetworkSpawn` hoặc tạo phiên mới thay vì rejoin. | Chỉ initialize server state ở **phiên mới**, gửi score hiện tại cho client reconnect. |
| Server và clients log cùng điểm nhưng khác `sessionId` | Client vào nhầm phiên hoặc stale assignment. | Xác thực admission/ticket, so `matchId/sessionId` trước khi kết luận thành công. |
| NfE đo nhanh hơn NGO nhưng không render đầy đủ | Hai workload khác nhau về entity count, Transform, animation, physics. | So cùng logic/state/bandwidth và workload render, hoặc tách microbenchmark. |
| Tải cao chờ 22 s nhưng không biết nghẽn ở đâu | Chỉ có thời gian chờ tổng; thiếu queue/allocation/connection metrics. | Gắn correlation IDs và đo từng chặng trước khi chọn hướng tối ưu. |
| Tỷ lệ reconnect bị đếm cao hơn thực tế | Đếm mỗi retry/late callback là một success. | Một reconnect operation ID và **một terminal result**, kiểm tra deduplication. |

### Checklist trước khi triển khai rộng

- **Mô hình dữ liệu:** đã chọn GameObject/NetworkObject hay ECS ghost? Ai gửi input và ai quyết định authoritative position/score?
- **Movement:** đang dùng interpolation, anticipation hay prediction/replay? Có test sửa sai khi server trả state khác dự đoán không?
- **Bảo mật:** server có validate input, quyền ghi, room admission, leader event và không tin score do client gửi không?
- **Ghép trận:** party có một live ticket, cùng mode/protocol/crossplay, tất cả RTT vùng được chọn **< 120 ms** không?
- **Race:** Cancel/TimedOut/Matched có trạng thái terminal gắn ticket ID, late success được xử lý ở **cả client và backend** không?
- **Kết nối:** Matchmaker assignment có được chuyển qua bước transport/direct hoặc Relay hợp lệ, sau đó server admission không?
- **Nối lại:** có xác thực danh tính, slot còn hạn, initial snapshot, xóa input cũ, giữ `sessionId` và TeamScore không?
- **N5:** leader rời trước Ready có chấm dứt session/revoke invite và trả client về lobby không?
- **Đo đạc:** tách queue/room allocation/connection/ready, thống kê P50/P95 và một kết quả terminal cho mỗi reconnect operation không?
- **Nền tảng:** đã chạy một dedicated server + G01 PC + G02 mobile trong cấu hình networking thực tế chưa?

## 14. Câu hỏi tự kiểm tra

1. `NetworkObject + NetworkBehaviour` khác `Entity + Ghost` ở mô hình dữ liệu thế nào?
2. Vì sao ownership của nhân vật không đồng nghĩa client có quyền ghi điểm đội?
3. Interpolation, anticipation và prediction/reconciliation khác nhau ở phản hồi local và khả năng replay?
4. Với NfE, predicted system có thể bị chạy lại theo tick; vì sao phải tránh phát thưởng thật trong mỗi lần mô phỏng?
5. Nếu dùng NGO `NetworkTransform` nhưng chưa có input buffer/tick replay, có nên báo “đã có full prediction” không?
6. Trong công thức ở mục 3, vì sao server xác nhận \(x_2=0{,}19\) khiến replay tick 3 thành \(x_3=0{,}29\)?
7. Matchmaker và Relay có thay thế nhau được không? Dedicated server đóng vai trò gì?
8. N1 có RTT Đông 42/90 ms, Tây 130/25 ms: vì sao không chọn Tây?
9. N2 G02 protocol 6, G01 protocol 7: hành động nào đúng?
10. N3 cancel t=15 và success callback t=17: tại sao so `ticketId` ở client vẫn chưa đủ cho cleanup?
11. N4 t=30 timeout, t=31 retry: nên có bao nhiêu ticket ID và party có bị tách không?
12. N5 leader rời trước Ready và invite cũ mở lại: backend phải làm gì?
13. Khi G02 reconnect, `ClientId` có thể đổi. Ba ID/dữ liệu nào quan trọng hơn để biết đúng phiên và điểm?
14. Tỷ lệ nối lại từ 19/20 sang 34/40 tương ứng bao nhiêu phần trăm và giảm bao nhiêu điểm phần trăm?
15. Đợt tải cao có median 22 s và reconnect 85%. So với 20 s/90%, ngưỡng nào bị vi phạm?
16. Vì sao không thể kết luận “Netcode for GameObjects gây ra lỗi ở tải cao” chỉ từ việc tăng 20 lên 80 phòng?

**Gợi ý đáp án:** (1) GameObject behaviours/NetworkVariables so với ECS component/ghost snapshots. (2) Server giữ thẩm quyền và phải validate. (3) Nội suy trạng thái cũ; hiển thị sớm; dự đoán theo tick rồi rollback/replay. (4) Re-simulation có thể chạy nhiều lần cùng sự kiện. (5) Không, phải kiểm tra cơ chế thực tế và phiên bản package. (6) \(0{,}19+2\times0{,}05=0{,}29\). (7) Không; Matchmaker quyết định ghép, Relay chuyển tiếp, dedicated server giữ simulation/score. (8) G01 ở Tây đạt 130 ms, vượt ngưỡng. (9) Chặn vào phòng và yêu cầu cập nhật. (10) Backend phải tombstone ticket, revoke admission/cleanup allocation. (11) Hai ticket IDs khác nhau; party còn nguyên. (12) End session và vô hiệu invite, người còn lại về Lobby. (13) `matchId`, `sessionId` và TeamScore authoritative. (14) **95% xuống 85%, giảm 10 điểm phần trăm**. (15) **Cả hai**. (16) Thiếu dữ liệu queue/allocation/connection, transport và điều kiện khác.

## Kết luận

**Netcode for GameObjects** và **Netcode for Entities** cùng giải quyết multiplayer trong Unity nhưng khác cách lưu trạng thái, áp quyền sở hữu và xử lý chuyển động. NGO phù hợp để bắt đầu từ prefab/GameObject/MonoBehaviour, còn NfE đem lại hệ ghost và pipeline predicted simulation theo ECS; **interpolation, anticipation và prediction/replay không phải cùng một tính năng**. Với game hợp tác G01–G02, nhóm chọn NGO để dựng **một dedicated server và hai client**, giữ `TeamScore` authoritative, đồng thời tách **Matchmaker** khỏi **Relay/transport** và trạng thái session. Những ca N1–N5 cho thấy vì sao cần kiểm tra giao thức/crossplay/RTT của **cả hai người**, lưu trạng thái theo `ticketId`, từ chối kết quả muộn, không tự tách party khi timeout và thu hồi phiên/invite khi leader rời trước Ready. Cuối cùng, số liệu tải cao **22 giây và 85% reconnect** đều không đạt ngưỡng thử; phải đo thêm **thời gian phân bổ phòng và kết nối** trước khi quy nguyên nhân cho Netcode hay kiến trúc. Khi các quyết định này được kiểm chứng bằng test, ba nhật ký và build trên thiết bị đích, việc chọn giữa NGO và NfE mới dựa trên **tính đúng, trải nghiệm chuyển động và số liệu thực tế**, không dựa vào tên công nghệ.






