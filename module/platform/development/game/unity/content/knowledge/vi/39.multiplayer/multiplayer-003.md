# Đồng bộ trạng thái, sự kiện và vòng đời đối tượng mạng trong Unity

> **Chương:** Trò chơi nhiều người  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity bằng scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Bài tập trung vào phần **multiplayer** của game, không thay thế các bài về chuyển động, save game hoặc tối ưu CPU/GPU.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trạng thái có thể khôi phục** với **sự kiện xảy ra tại một thời điểm**, chọn NetworkVariable/snapshot hay RPC cho đúng mục đích.
2. Mô tả quyền **server authority, client ownership** và khác biệt giữa host, dedicated server và client.
3. Tổ chức vòng đời `NetworkObject`: sinh ra, đồng bộ lần đầu, chuyển owner, despawn, scene unload, client join/leave và reconnect.
4. Viết một tương tác cửa mạng bằng **Netcode for GameObjects (NGO)**: client gửi yêu cầu, server kiểm tra, cập nhật trạng thái; các máy tự hiển thị đúng khi tham gia muộn.
5. Dùng RPC cho hiệu ứng **thoáng qua**, nhưng không nhầm RPC với dữ liệu lưu trạng thái hoặc lời hứa “thực thi chính xác một lần”.
6. Định nghĩa tần suất cập nhật, phạm vi người nhận, nội suy/prediction và ngân sách truyền dữ liệu mà không làm sai gameplay.
7. Kiểm thử bằng nhiều instance PC/Android, mô phỏng latency/jitter/packet loss, theo dõi băng thông và các tình huống spawn/despawn bất thường.

## 1. Ba đối tượng cần suy nghĩ tách biệt

Trong một trận chơi đồng đội, có người chơi điều khiển nhân vật, bắn đạn, nhặt vật phẩm và mở cửa. Trên một thiết bị, tất cả là GameObject/Transform bình thường; qua mạng, phải trả lời ba câu hỏi khác nhau:

| Câu hỏi | Ví dụ | Cơ chế điển hình |
| --- | --- | --- |
| **Điều gì đang đúng?** | Cửa đang mở, HP hiện tại = 65, ai đang giữ chìa khóa. | **Trạng thái** do máy có thẩm quyền quyết định; snapshot/NetworkVariable. |
| **Điều gì vừa xảy ra?** | Có tiếng mở cửa, đạn trúng tường, thông báo hoàn thành nhiệm vụ. | **Sự kiện**/RPC/message; đôi khi cần mã sự kiện và trình tự. |
| **Đối tượng nào tồn tại?** | NPC được spawn, pickup đã bị nhặt, người chơi rời trận. | **Vòng đời** NetworkObject: spawn, ownership, despawn, scene management. |

Ba lớp này có quan hệ nhưng **không thay thế nhau**. Nếu chỉ phát RPC “OpenDoor” một lần, người tham gia sau RPC không biết cửa hiện mở hay đóng. Nếu chỉ đồng bộ `isOpen=true`, người xem có thể biết trạng thái đúng nhưng không nghe được tiếng **đúng lúc sự kiện mở cửa**. Nếu chỉ xóa GameObject tại một client, server và các máy khác có thể vẫn xem pickup tồn tại.

```text
            Client A              Server               Client B
        người chơi bấm E     nguồn trạng thái tin cậy   người đang xem
                |                    |                       |
                +--- Request ------- >|                       |
                                     | Kiểm yêu cầu           |
                                     | Đổi IsOpen = true       |
                   <--- State -------+------- State -------->|
                   <--- FX event ----+------- FX event ------>|
                                     |
        Client C kết nối sau ------- >|
                   <--- Spawn + trạng thái IsOpen=true -------
                   (không cần nhận lại âm thanh mở cửa cũ)
```

**Một mô hình tư duy hữu ích:** trạng thái trả lời *hiện tại là gì*, sự kiện trả lời *vừa có chuyện gì*, còn vòng đời trả lời *thực thể này có còn là một phần của thế giới mạng không*.

## 2. Authority và ownership: ai được quyết định?

Một game có thể theo nhiều kiến trúc mạng, nhưng ví dụ trong bài sử dụng **server-authoritative state** với **Netcode for GameObjects**. Server quyết định kết quả tương tác, client gửi **yêu cầu/ý định**; `owner` là khái niệm cấp NetworkObject, **không đồng nghĩa** ai có quyền quyết định mọi dữ liệu.

| Vai trò | Quyền và trách nhiệm thường gặp | Giới hạn |
| --- | --- | --- |
| **Dedicated server** | Mô phỏng luật chơi quan trọng, xác nhận hit/pickup, quản lý spawn/despawn, đồng bộ kết quả. | Không có người chơi local; cần server build và vận hành riêng. |
| **Host** | Một tiến trình vừa là server vừa là local client. | Có lợi thế latency local; phải tránh chạy VFX/tác vụ hai lần do cả hai vai trò. |
| **Remote client** | Thu input, gửi yêu cầu, hiển thị trạng thái, nội suy/dự đoán theo thiết kế. | Không được tự tuyên bố server đã chấp nhận hit, pickup hay thay HP. |
| **Owner của NetworkObject** | Client được gán ownership, thường là player avatar tương ứng. | Ownership không mặc nhiên cho phép ghi NetworkVariable có quyền `Server`. |
| **Observer** | Client được server chọn để nhìn thấy NetworkObject. | Không đồng nghĩa owner hay quyền sửa trạng thái; còn tùy interest management. |

Ví dụ player object có thể **thuộc sở hữu** client A để gửi input. Tuy vậy, cửa đặt trong scene thuộc quyền quyết định của server, bất kỳ client hợp lệ nào cũng có thể **yêu cầu** mở cửa; server vẫn kiểm phạm vi, trạng thái và luật game.

### 2.1. Quy trình xác thực tối thiểu

```text
Client yêu cầu ToggleDoor
          |
          v
Server đọc SenderClientId thực từ kết nối
          |
          v
Client còn connected? Có PlayerObject?
          |
          v
Khoảng cách thực trên server <= 3m?
          |
          v
Đã vượt thời gian chống spam?
          |
          +-- Không -> Reject (không đổi state)
          |
          v
Server đổi IsOpen và phát FX hợp lệ
```

**Không tin** client gửi `isAdmin=true`, `newHealth=999` hoặc `distance=1` rồi server dùng trực tiếp. Các dữ kiện có ý nghĩa luật chơi phải đến từ trạng thái server hoặc được server xác minh độc lập. Nếu vị trí player đang dùng **client-authoritative movement** và chưa có cơ chế giới hạn tốc độ/teleport, việc kiểm khoảng cách với vị trí đó vẫn có thể bị thao túng; sample dưới chỉ minh họa một tầng validation, không phải hệ chống gian lận hoàn chỉnh.

### 2.2. Ownership có thể thay đổi

Server có thể đổi owner một NetworkObject bằng cơ chế ownership của NGO theo phiên bản; đây là thao tác **vòng đời/quyền điều khiển**, không nên thực hiện chỉ để chuyển một hiệu ứng trang trí. Khi ownership đổi, cần xác định:

- Ai đọc input và ai được gửi RPC yêu cầu?
- Những dữ liệu có quyền ghi `Owner` có được chuyển sang owner mới đúng lúc?
- Những coroutine/prediction buffers của owner cũ có bị vô hiệu hóa?
- Những object con thuộc mạng có chính sách ownership/visibility riêng không?

Trong những game server-authoritative, nhiều đối tượng thế giới (**door, pickup, NPC**) có thể luôn do server sở hữu. Không cần chuyển ownership cho client chỉ để client bấm nút tương tác.

## 3. Trạng thái, snapshot và sự kiện khác nhau như thế nào?

| Loại dữ liệu | Ví dụ | Cơ chế gợi ý | Người tham gia muộn |
| --- | --- | --- | --- |
| **Trạng thái bền trong phiên** | `Door.IsOpen`, HP, điểm số, vòng đấu hiện tại. | `NetworkVariable` hoặc snapshot state được server phát. | Phải nhận **giá trị hiện tại**. |
| **State có tần suất cao** | Vị trí, vận tốc, hướng nhân vật. | NetworkTransform/state snapshots tùy authority và tick; interpolation/prediction. | Nhận trạng thái gốc tại lúc spawn, sau đó các update. |
| **Sự kiện thoáng qua** | Âm thanh mở cửa, particle hit không ảnh hưởng luật chơi. | RPC/event gửi tới những observer cần thấy. | Thường **không phát lại** event quá khứ. |
| **Sự kiện có hậu quả bền** | Nhặt vật phẩm, gây damage, mở khóa cửa. | **Server cập nhật state/despawn**; RPC chỉ diễn tả FX. | Nhận trạng thái **sau sự kiện**, không cần replay RPC. |
| **Lịch sử cần phát lại** | Match replay, kill feed 20 giây, event log giao dịch. | Event IDs + log/buffer có retention/ack; hệ chuyên biệt. | Cần API snapshot/historical replay có chủ đích. |

**Nguyên tắc:** một RPC “vừa mở cửa” không phải bản thay thế cho `IsOpen`. Khi có người tham gia muộn, hệ thống phải có đủ dữ liệu **để dựng lại hiện trạng** mà không cần phụ thuộc việc người đó từng nhận các RPC trước đây.

### 3.1. Snapshot và delta

- **Snapshot** là ảnh trạng thái ở một tick/thời điểm. Nó có thể đủ dữ liệu để xác lập lại hiện trạng.
- **Delta** chỉ chứa những field đã đổi giữa các snapshot/update, tiết kiệm dữ liệu nhưng phụ thuộc baseline hoặc cơ chế đồng bộ tương ứng.
- **NetworkVariable** trong NGO giúp đồng bộ giá trị ban đầu và các thay đổi theo khả năng của package; không tự thay thế một hệ snapshot/prediction được thiết kế riêng cho chuyển động phức tạp.

Một số kiểu có serializer riêng, giới hạn kích thước hoặc semantics đồng bộ khác nhau. Không nhét liên tục một `List` lớn/JSON string hàng nghìn ký tự vào NetworkVariable mỗi frame. Với dữ liệu lớn/collection, cân nhắc `NetworkList`, cấu trúc DTO phù hợp hoặc message/snapshot riêng và đo chi phí.

### 3.2. Giá trị “hiện tại” và vòng đời của state

Chọn **authority**, **người quan sát**, **tần suất** và **thời điểm kết thúc** cho mỗi state:

| Field | Ai được ghi? | Khi nào thay đổi? | Hết hiệu lực khi nào? |
| --- | --- | --- | --- |
| Door.IsOpen | Server | Sau tương tác hợp lệ. | Cửa despawn/reset round hoặc scene unload. |
| Player.Health | Server | Sau damage/heal đã kiểm tra. | Player despawn/respawn theo thiết kế. |
| Match.CurrentPhase | Server | Chuyển phase theo luật. | Match kết thúc; vẫn đồng bộ cho late join. |
| Projectile.Position | Server hoặc authority đã được định nghĩa. | Theo tick/snapshot, không tùy tiện mọi frame. | Projectile despawn. |
| Local camera yaw/UI hover | Chính client đó. | Theo input hiển thị nội bộ. | Không cần sync nếu không ảnh hưởng gameplay người khác. |

## 4. Vòng đời NetworkObject: spawn, sử dụng, despawn

Trong NGO, một GameObject được đồng bộ vòng đời thường cần **`NetworkObject`**, còn logic mạng kế thừa **`NetworkBehaviour`**. Đối tượng có thể là **in-scene placed NetworkObject** (được bố trí trong scene mạng) hoặc **dynamic spawned prefab** (được server tạo khi chạy).

```text
           Prefab được đăng ký / in-scene object
                         |
             Server cho phép spawn
                         |
                         v
                    Network Spawn
              có NetworkObjectId/owner
                         |
       +-----------------+-----------------+
       |                 |                 |
 OnNetworkSpawn    State initial sync   RPC/State updates
       |                 |                 |
       +-----------------+-----------------+
                         |
          Ownership change / observer updates
                         |
                         v
                  Network Despawn
                         |
                  OnNetworkDespawn
                         |
           Destroy hoặc giữ instance để pool
```

| Mốc | Việc nên làm |
| --- | --- |
| **Awake** | Cache component local, cấu hình không cần trạng thái mạng. |
| **OnNetworkSpawn** | Bắt đầu subscription NetworkVariable và **áp giá trị hiện tại**; phân nhánh `IsServer/IsClient/IsOwner` nếu cần. |
| **State update** | Server đổi giá trị được phép; clients cập nhật visual/UI khi nhận thay đổi. |
| **Ownership change** | Reset input/prediction state nếu quyền điều khiển đổi; kiểm đúng callback API phiên bản. |
| **OnNetworkDespawn** | Hủy subscription, dừng visual/network-dependent effects, bỏ registration. |
| **OnDestroy** | Giải phóng tài nguyên local, không coi nó là tín hiệu mạng authoritative duy nhất. |

**Điểm dễ nhầm:** thứ tự `Awake`/`Start` so với `OnNetworkSpawn` có thể khác giữa **in-scene object** và **dynamic spawned object** theo vòng đời của NGO. Do đó không đọc `NetworkVariable.Value` trong `Awake` rồi mặc định nó là state đã sync từ server. Hãy làm công việc phụ thuộc mạng trong `OnNetworkSpawn`.

### 4.1. Server mới được spawn/despawn authoritative

Với cấu hình NGO server-authoritative thông dụng:

1. Server tạo prefab có `NetworkObject` bằng `Instantiate`.
2. Server gọi `NetworkObject.Spawn()` hoặc API ownership phù hợp.
3. NGO tạo/đồng bộ bản sao trên những client được quan sát.
4. Khi vật phẩm đã được nhặt, server xử lý reward và gọi `NetworkObject.Despawn()`.
5. Client nhận despawn và dọn object mạng theo chính sách destroy/pooling.

**Gọi `Instantiate` ở remote client không biến một prefab thành đối tượng mạng được đồng bộ.** Tương tự, chỉ gọi `Destroy` ở một client không đảm bảo server và những máy khác xóa object đó. Với in-scene NetworkObject, cần dùng cách quản lý scene được NGO hỗ trợ; không tự ý hủy một bản sao tại client rồi mong hệ mạng thống nhất.

### 4.2. Late join và reconnect không giống nhau

- **Late join**: người chơi mới tham gia khi trận đã diễn ra. Họ cần nhận NetworkObjects đang tồn tại và **current state** của chúng; một RPC xảy ra 10 giây trước không tự replay.
- **Reconnect**: client đã từng tham gia rồi mất kết nối. Hệ thống cần quyết định người chơi cũ được phục hồi hay trở thành người mới, ai sở hữu player object, cùng cơ chế xác thực/session token và timeout.
- **Host migration**: nếu host rời và game cần giữ phiên, đó là **tính năng riêng**. NGO không tự bảo đảm khôi phục toàn bộ authoritative state sang một host mới trong mọi cấu hình; phải thiết kế migration/persistence hoặc dùng dedicated server.

**Không dùng `NetworkObjectId` làm định danh vĩnh viễn của nhân vật qua nhiều phiên/host migration.** Đó là ID mạng thuộc vòng đời spawn và có thể không còn giữ ý nghĩa sau despawn/reconnect. Cần player/session ID từ hệ xác thực/gameplay, rồi ánh xạ sang network object hiện tại.

## 5. Đồng bộ NetworkVariable: trạng thái từ nguồn tin cậy

Một `NetworkVariable<T>` cho phép đồng bộ **giá trị hiện tại và các lần thay đổi** theo quyền đọc/ghi của nó. Với cửa đặt trong scene, ví dụ server sở hữu `NetworkVariable<bool>` và mọi client được đọc.

### 5.1. Hai bước bắt buộc khi spawn

```csharp
public override void OnNetworkSpawn()
{
    // Đăng ký nghe các lần thay đổi *sau* thời điểm spawn.
    isOpen.OnValueChanged += OnOpenChanged;

    // Áp ngay trạng thái đã được đồng bộ ban đầu.
    ApplyDoorVisual(isOpen.Value);
}

public override void OnNetworkDespawn()
{
    isOpen.OnValueChanged -= OnOpenChanged;
}
```

Nếu chỉ đặt visual ở `OnValueChanged`, client tham gia khi cửa **đã mở** có thể không nhận sự kiện đổi giá trị nào ngay lập tức vì nó đã có initial value; dẫn đến cửa hiển thị sai. Nếu chỉ áp initial value mà không subscribe, client không phản ánh các lần mở/đóng sau.

**State replication không đồng nghĩa quyết định gameplay được phân tán.** Các client có thể nhận `isOpen` nhưng chỉ **server** được thay giá trị khi đáp ứng điều kiện hợp lệ; collider logic/hit checks có thể dùng state authoritative server, còn client cập nhật collider hiển thị để giảm cảm giác lệch.

### 5.2. Khi nào không dùng một NetworkVariable cho mọi thứ?

Tránh viết mọi frame:

```csharp
// Phản mẫu ý tưởng: mọi Update tự gửi nhiều dữ liệu lớn.
// netPlayerState.Value = SerializeWholePlayerToHugeString();
```

Với chuyển động liên tục, dùng đồng bộ transform có tick/interpolation hoặc snapshot riêng. Với inventory hàng trăm mục, đồng bộ thay đổi có cấu trúc và giới hạn phạm vi người nhận; cân nhắc dữ liệu **chỉ owner được đọc** đối với thông tin riêng tư. Với thông tin không cần đồng bộ (UI focus, tooltip, hiệu ứng hover), giữ local.

## 6. RPC và sự kiện: truyền ý định, phát hiệu ứng

Một **RPC** cho phép gửi lời gọi từ phía có quyền gửi tới phía nhận theo phương thức mạng đang dùng. Trong các phiên bản NGO mới có **universal `[Rpc(...)]`**, còn tài liệu/dự án NGO cũ có `[ServerRpc]`/`[ClientRpc]` với API khác nhau. Ví dụ bên dưới viết theo **NGO 2.x-style universal RPC**; cần đối chiếu đúng package version, không trộn hai cú pháp trong cùng code rồi mặc định chúng tương thích.

### 6.1. Phân biệt ba loại message

| Message | Sender → receiver | Tác dụng | Có phải state bền? |
| --- | --- | --- | --- |
| **Request RPC** | Client → Server | “Tôi muốn mở cửa/nhặt vật phẩm.” | **Không**; phải validation trên server. |
| **State replication** | Server → Observers | “Cửa hiện mở; HP còn 65.” | **Có**, giúp late join dựng hiện trạng. |
| **FX RPC** | Server → Clients/Observers phù hợp | “Phát âm thanh/các hạt ở lần chuyển cửa này.” | **Không**, thường không replay cho late join. |

**Không đặt luật game chỉ trong client FX RPC.** Nếu người nhặt vật phẩm được thưởng điểm trong `PlayPickupFxRpc()`, client join muộn hoặc client mất message sẽ có trạng thái thưởng khác server. Server phải cập nhật score/inventory và despawn vật phẩm **trước**, FX chỉ phản ánh kết quả.

### 6.2. Delivery: reliable/unreliable là lựa chọn theo ý nghĩa

- **Reliable** hữu ích cho những lệnh/sự kiện cần được nhận theo contract của transport trong khi kết nối còn tồn tại. Tuy nhiên reliable **không đồng nghĩa** “đúng một lần vĩnh viễn” sau reconnect, crash, retry ở tầng ứng dụng hoặc host migration.
- **Unreliable** thích hợp cho một số cập nhật có thể bị thay thế bởi dữ liệu mới (ví dụ snapshot vị trí mới nhất). Nếu mất một gói, người nhận tiếp tục dựa trên snapshot tiếp theo.
- **Ordering** và sequencing phụ thuộc **delivery mode/channel**, cách gửi và transport. Không tự suy mọi RPC, NetworkVariable và transform updates có **một thứ tự toàn cục**.
- Đối với **hành động phải xử lý duy nhất một lần**, cân nhắc **request ID/sequence + xử lý idempotent ở server** và trả kết quả/ack nếu game cần.

Ví dụ client gửi `PurchaseItem(requestId=42)` rồi mạng timeout, client thử lại. Server nên lưu request 42 đã xử lý và trả lại kết quả cũ thay vì trừ tiền thêm một lần. Không dùng `NetworkObjectId` thay request ID nghiệp vụ.

### 6.3. Không biến mọi sự kiện thành RPC đáng tin cậy

Một game có 40 vết đạn nhỏ mỗi giây, mỗi vết đạn gửi reliable RPC tới tất cả client, có thể tăng lưu lượng và chờ gửi các message tiếp theo khi mất gói. Hãy đánh giá:

- Vết đạn là **chỉ dẫn trang trí** hay cần cho hit validation?
- Server đã quyết định hit từ authoritative state chưa?
- Có thể cho client tự dựng cosmetic effect từ snapshot/impact summary không?
- Gộp/spatial-filter event theo những client nhìn thấy, giảm số message và tránh resend không cần?

Với object gameplay quan trọng, sự tồn tại và HP phải được sync bền; với spark trang trí, mất một event có thể chấp nhận hơn là chặn toàn bộ channel. Mỗi game phải xác định UX và consistency requirements trước khi chọn delivery.

## 7. C# mẫu hoàn chỉnh: cửa mạng do server quyết định

Giả sử một cánh cửa trong scene có:

```text
DoorRoot (NetworkObject, NetworkDoor)
├── ClosedVisual (GameObject chỉ có hình ảnh)
├── OpenVisual   (GameObject chỉ có hình ảnh)
├── Blocker      (Collider cản đường)
└── Sparks       (ParticleSystem trang trí)
```

Người chơi ở gần có thể bấm tương tác trên client. Cửa thuộc quyền quyết định của **server**, không đổi state chỉ vì client tự click UI. Server kiểm người gửi có PlayerObject, khoảng cách với cửa và cooldown; nếu hợp lệ mới đổi `NetworkVariable<bool>`. Client nhận state và cập nhật hình ảnh. Một FX RPC phát hạt ở thời điểm chuyển trạng thái.

**Phụ thuộc code:** ví dụ viết cho **Unity Netcode for GameObjects dùng universal `Rpc`**, namespace `Unity.Netcode`, có NetworkManager/Transport và NetworkObject trên cửa. Nếu dự án dùng bản NGO cũ chỉ có `ServerRpc/ClientRpc`, cần chuyển cú pháp theo đúng package; không sao chép nửa nọ nửa kia.

Tạo file **`NetworkDoor.cs`**:

```csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkDoor : NetworkBehaviour
{
    [Header("Visuals only")]
    [SerializeField] private GameObject closedVisual;
    [SerializeField] private GameObject openVisual;
    [SerializeField] private Collider blockerCollider;
    [SerializeField] private ParticleSystem toggleSparks;

    [Header("Server validation")]
    [SerializeField, Min(0.5f)]
    private float interactionDistance = 3f;
    [SerializeField, Min(0f)]
    private float minSecondsBetweenRequests = 0.25f;

    private readonly NetworkVariable<bool> isOpen =
        new NetworkVariable<bool>(
            false,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    // Dữ liệu rate limit chỉ sống trên server.
    private readonly Dictionary<ulong, double> lastRequestTime =
        new Dictionary<ulong, double>();

    public bool IsOpen => isOpen.Value;

    public override void OnNetworkSpawn()
    {
        // Đăng ký cho những thay đổi tiếp theo.
        isOpen.OnValueChanged += OnOpenChanged;

        // Bắt buộc áp initial state cho late join.
        ApplyVisuals(isOpen.Value);
    }

    public override void OnNetworkDespawn()
    {
        isOpen.OnValueChanged -= OnOpenChanged;

        if (IsServer)
            lastRequestTime.Clear();
    }

    // Gọi từ input/UI local khi người chơi bấm tương tác.
    public void RequestToggle()
    {
        if (!IsSpawned || !IsClient)
            return;

        // Local input KHÔNG tự sửa isOpen.Value.
        RequestToggleRpc();
    }

    [Rpc(SendTo.Server, RequireOwnership = false)]
    private void RequestToggleRpc(RpcParams rpcParams = default)
    {
        if (!IsServer || NetworkManager == null)
            return;

        // SenderClientId đến từ lớp nhận RPC,
        // không tin một ulong do client tự truyền.
        ulong senderId = rpcParams.Receive.SenderClientId;

        if (!NetworkManager.ConnectedClients.TryGetValue(
                senderId, out NetworkClient requester))
            return;

        NetworkObject player = requester.PlayerObject;
        if (player == null || !player.IsSpawned)
            return;

        // Chỉ an toàn nếu player position này là
        // dữ liệu server đã xác minh/kiểm soát.
        float distanceSqr =
            (player.transform.position
             - transform.position).sqrMagnitude;
        float maxSqr =
            interactionDistance * interactionDistance;
        if (distanceSqr > maxSqr)
            return;

        double now = NetworkManager.ServerTime.Time;
        if (lastRequestTime.TryGetValue(
                senderId, out double previousTime)
            && now - previousTime
                < minSecondsBetweenRequests)
            return;

        lastRequestTime[senderId] = now;

        // Server là nguồn sự thật của trạng thái cửa.
        isOpen.Value = !isOpen.Value;

        // FX chỉ là sự kiện thoáng qua. State được
        // NetworkVariable đồng bộ riêng.
        PlayToggleSparksRpc();
    }

    private void OnOpenChanged(bool previous, bool current)
    {
        ApplyVisuals(current);
    }

    private void ApplyVisuals(bool opened)
    {
        if (closedVisual != null)
            closedVisual.SetActive(!opened);

        if (openVisual != null)
            openVisual.SetActive(opened);

        // Collider trên server có quyền quyết định
        // va chạm. Collider client chỉ hỗ trợ hiển thị/
        // mô phỏng local; không là nguồn authoritative.
        if (blockerCollider != null)
            blockerCollider.enabled = !opened;
    }

    [Rpc(SendTo.ClientsAndHost)]
    private void PlayToggleSparksRpc()
    {
        if (toggleSparks != null)
            toggleSparks.Play();
    }
}
```

### 7.1. Vì sao RequestToggleRpc không yêu cầu ownership?

Cửa là **server-owned world object**; client bình thường không sở hữu nó nhưng vẫn cần gửi yêu cầu tương tác. `RequireOwnership = false` cho phép gửi RPC trên NetworkObject này mà **không tự trao quyền sửa state**. Bởi vậy validation ở server bắt buộc: **người gửi thực, khoảng cách từ player server-authoritative, cooldown và luật riêng như chìa khóa/team/door locked**.

**Đây không phải hệ chống gian lận hoàn chỉnh:** sample chưa kiểm line-of-sight, cánh cửa khóa, trạng thái trận hoặc chuyển động player bất hợp lệ. Trước khi phát hành, phải kiểm server có thật sự tin cậy dữ liệu `PlayerObject.position`; nếu client được phép teleport tùy ý, distance check như trên không đủ. Với game competitive, server có thể cần kiểm chuyển động, vật cản và các giới hạn gameplay bổ sung.

### 7.2. Vì sao không gửi `bool newOpen` từ client?

Một client có thể gửi trạng thái mong muốn sai hoặc đã cũ. Ở ví dụ, server **tự đảo** `isOpen` khi nhận request hợp lệ. Nhưng ngay cả kiểu “toggle” cũng có rủi ro **hai lần gửi liên tiếp**: hai request hợp lệ có thể bật rồi tắt cửa. Với hành động quan trọng cần bảo đảm ý định:

- Thiết kế message `RequestSetDoor(open=true, requestId)` và xác minh quyền đặt.
- Dùng state/version của cửa để từ chối request dựa trên dữ liệu quá cũ.
- Có request ID và server deduplication khi game có retry ứng dụng.

Cooldown chỉ giảm spam cơ bản; **không bảo đảm exactly-once** và không thay request ID.

### 7.3. Vì sao không cần phát RPC “SetDoorOpen” cho mọi client?

`NetworkVariable` đã đồng bộ **giá trị hiện tại** và late join. RPC `PlayToggleSparksRpc` chỉ chơi particle; không mang state authority. Khi client C tham gia sau khi cửa đã mở, `OnNetworkSpawn` áp `isOpen.Value=true` mà không phát lại spark, là hành vi đúng.

**Đừng tắt DoorRoot bằng `SetActive(false)` để “đóng cửa”**: đó là NetworkObject và có logic vòng đời. Chỉ bật/tắt các child visual hoặc collider tương ứng. `OnNetworkDespawn` có thể xảy ra khi ngừng đồng bộ object; visual state cần reset nếu pooling tái sử dụng instance.

### 7.4. Client nhập liệu từ đâu?

Script input local tìm cửa đang đứng gần hoặc raycast tới object có `NetworkDoor`, sau đó gọi `RequestToggle()`. Input được xử lý **trên client có quyền điều khiển người chơi**, nhưng phải để server quyết định. Nếu chạy host, input chỉ phát ra **một yêu cầu** từ local player owner; không đồng thời gọi trực tiếp server apply và RPC, tránh thao tác hai lần.

### 7.5. Visual state khác gameplay state

Việc đặt `blockerCollider.enabled` ở client giúp hiển thị/điều khiển cục bộ, nhưng kiểm va chạm và kết quả gameplay authoritative phải xảy ra ở server hoặc theo kiến trúc dự đoán/đối soát đã thiết kế. Với cửa animation dài, `isOpen` có thể chưa đủ: cần state `Closed/Opening/Open/Closing` và **startTick/time** để client join giữa animation dựng đúng pha, không chỉ bật ngay mesh cuối.

## 8. C# vòng đời: server spawn và despawn pickup

Một pickup xuất hiện trong thế giới mạng cần được **server spawn**. Khi người chơi nhặt, chỉ server xác nhận điều kiện nhặt, cập nhật inventory/score và **despawn** pickup. Một client không tự xóa pickup của người khác.

### 8.1. Server spawner tối thiểu

Chuẩn bị prefab `Pickup` có `NetworkObject` và đăng ký nó trong NetworkPrefabs theo cách NGO version đang dùng. Tạo một NetworkObject làm `SpawnPointManager` trong scene, gắn script:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkPickupSpawner : NetworkBehaviour
{
    [SerializeField] private NetworkObject pickupPrefab;
    [SerializeField] private Transform spawnPoint;

    private NetworkObject activePickup;

    public override void OnNetworkSpawn()
    {
        if (IsServer)
            SpawnOne();
    }

    public void SpawnOne()
    {
        if (!IsServer || !IsSpawned || pickupPrefab == null)
            return;

        if (activePickup != null && activePickup.IsSpawned)
            return; // đã có một pickup trong slot này

        Vector3 position = spawnPoint != null
            ? spawnPoint.position : transform.position;

        activePickup = Instantiate(
            pickupPrefab, position, Quaternion.identity);
        activePickup.Spawn(); // authoritative network spawn
    }

    // Chỉ hệ gameplay SERVER đã xác minh pickup thành công
    // mới được gọi method này, không phải input client.
    public void DespawnConsumedPickup()
    {
        if (!IsServer || activePickup == null
            || !activePickup.IsSpawned)
            return;

        activePickup.Despawn(true);
        activePickup = null;
    }
}
```

### 8.2. Những chỗ phải bổ sung khi làm game thật

- **Validation:** Hàm `DespawnConsumedPickup` không chứa kiểm tra quyền vì nó chỉ dành cho **server-side gameplay service** đã xác minh khoảng cách/collision, inventory capacity, người chơi còn sống và pickup chưa được lấy. Không tạo client RPC trực tiếp gọi hàm này khi chưa có validation.
- **Không nhân bản vật phẩm:** chỉ một server spawn mỗi điểm. Khi client mới join, nó nhận object đang tồn tại; `OnNetworkSpawn` trên **client** không được tự gọi `SpawnOne`.
- **Thứ tự thưởng và despawn:** server xác nhận người thắng pickup, cập nhật authoritative inventory/score, đánh dấu đã lấy và despawn. Hai client gửi yêu cầu đồng thời phải chỉ có **một** phần thưởng; server thực hiện một transaction/guard phù hợp.
- **Prefab registration:** dynamic NetworkObject phải có đường đăng ký prefab theo Netcode version. Nếu prefab không đăng ký, client có thể không dựng bản sao đúng.
- **Pooling:** `Despawn(false)` có thể giữ GameObject để dùng lại tùy NGO version và pool handler; khi tái dùng, phải reset component/VFX/state và không reuse network ID/session state sai.
- **FX khi despawn:** đừng gắn toàn bộ RPC phát FX vào đúng NetworkObject sắp despawn rồi kỳ vọng mọi client nhận trước; nếu cần bảo đảm FX diễn ra, dùng một đối tượng tồn tại đủ lâu/event stream có thứ tự được xác minh, hoặc thiết kế client phát effect khi nhận despawn theo UX cho phép.
- **Server authority:** những client nhìn thấy pickup không mặc nhiên có quyền `Spawn`, `Despawn` hoặc quyết định ai nhặt được.

### 8.3. Spawn/despawn là thay đổi state của thế giới

Nếu pickup được nhặt, client tham gia muộn **không nên nhìn thấy lại pickup**. Server có thể chỉ cần không spawn object đó trong snapshot thế giới hiện tại, thay vì replay event “Player A picked item 10”. Nhưng nếu game cần lịch sử vật phẩm đã nhặt, phải lưu **trạng thái kinh doanh** riêng (ID vật phẩm, người nhặt, thời gian, seed/round), không phụ thuộc NetworkObject đã despawn còn tồn tại.

## 9. Đồng bộ Transform: tick, nội suy và dự đoán

Chuyển động là dạng dữ liệu khác `bool isOpen`. Vị trí thay đổi thường xuyên, gói tin có latency/jitter và không phải frame render nào cũng có snapshot mới.

```text
Server simulation ticks:
 T100 -------- T101 -------- T102 -------- T103
    |             |             |           |
    +-- pos A ----+-- pos B ----+-- pos C ---+
           \             \            \
            \             \            v
 Client nhận: A ------ B ----------- C
 Client render: dùng interpolation buffer
           (có trễ nhỏ để hình ảnh mượt hơn)
```

| Khái niệm | Mục đích | Đánh đổi |
| --- | --- | --- |
| **Network tick** | Nhịp xử lý/gửi state mạng theo cấu hình. | Không nhất thiết trùng FPS/FixedUpdate. |
| **Snapshot replication** | Gửi state đủ để client cập nhật world. | Bandwidth, serialization và processing cost. |
| **Interpolation** | Làm mượt chuyển động remote bằng cách hiển thị giữa hai snapshot đã có. | Cần buffer và **trễ hiển thị** có chủ đích. |
| **Extrapolation** | Dự đoán tiếp khi thiếu snapshot, thường từ vận tốc. | Sai nếu đổi hướng/va chạm bất ngờ; cần giới hạn. |
| **Client prediction** | Local player phản hồi input ngay trước server confirmation. | Phải reconciliation/rollback theo authoritative state. |
| **Lag compensation** | Server xét ngữ cảnh lịch sử có kiểm soát cho hit/hành động theo network delay. | Chống gian lận, dữ liệu lịch sử, tick timing phức tạp. |

NGO có các component/cấu hình đồng bộ Transform như `NetworkTransform`, nhưng **cách authority, interpolation và tick rate** phụ thuộc version, prefab, ownership mode và thiết kế game. Không tự tạo `NetworkVariable<Vector3>` rồi gán `transform.position` từ mỗi `OnValueChanged` để kết luận đã có chuyển động mượt; cần một cơ chế interpolation/prediction thực sự nếu gameplay đòi hỏi.

### 9.1. Tính băng thông và tick trước khi code

Giả sử một hệ tự xây gửi **32 byte dữ liệu trạng thái** cho mỗi entity ở **10 updates/giây**:

\[
R_{\text{entity}}=32\times10=320\ \text{byte/s}.
\]

Nếu 60 entities đều cần được gửi tới **một client**:

\[
R_{\text{client,payload}}=60\times320=19.200\ \text{byte/s}
\approx 19{,}2\ \text{kB/s}.
\]

Nếu server gửi cùng bộ dữ liệu đó cho **10 clients**, phần payload outbound xấp xỉ `192.000 byte/s = 192 kB/s`. Đây **chỉ là payload giả định**, chưa tính header transport, reliability/ack, encryption, object IDs, retransmission, compression, message framing, snapshots kích hoạt và upstream. Không suy byte của `NetworkVariable` thực tế luôn bằng một kích thước cố định như trên; phải profile chính build.

**Quan trọng:** khi client chỉ cần nhìn 15/60 entities ở gần, interest management/observer filtering có thể tiết kiệm hơn giảm update rate của **mọi** đối tượng. Nhưng không loại object ảnh hưởng gameplay chỉ vì nó ngoài camera; thiết kế visibility/interest phải dựa vùng ảnh hưởng và logic game.

### 9.2. Băng thông không phải nút thắt duy nhất

Một game có bandwidth thấp vẫn có thể lag vì:

- Server tick xử lý physics/AI quá chậm.
- Client CPU dành nhiều ms để deserialize và spawn prefabs.
- GC allocations do tạo object/list/message liên tục.
- Remote player bị giật do không interpolation hoặc buffer quá nhỏ trước jitter.
- Lệnh client phản hồi trễ do RTT, không có prediction hoặc đối soát sai.
- Mất gói/tái truyền reliable làm tăng tail latency.

Đo **bytes per second, messages/sec, RPC counts, RTT, jitter, packet loss, tick duration và frame p95/p99** cùng nhau, không chỉ FPS trong Editor.

## 10. Những tình huống mạng chập chờn: state phải tự phục hồi

### 10.1. Message tới chậm hoặc khác thứ tự mong đợi

Một client nhận snapshot vị trí `tick=102` rồi nhận gói cũ `tick=101` qua đường truyền không bảo đảm thứ tự. Nếu áp thẳng snapshot 101 sau 102, nhân vật có thể **giật lùi**.

Thiết kế đồng bộ custom cần:

1. Mỗi snapshot có **sequence/tick** từ nguồn authoritative.
2. Chỉ chấp nhận state mới hơn theo quy tắc so sánh sequence **có xử lý wraparound** nếu bộ đếm giới hạn.
3. Có interpolation buffer cho remote entities.
4. Chỉ dự đoán trong khoảng hữu hạn và reconcile về authoritative state khi đủ dữ liệu.
5. Dữ liệu game critical có contract khác cosmetic state.

**Không tự áp đặt quy tắc này lên nội bộ NGO NetworkTransform** nếu đang dùng component có sẵn. Cần hiểu package đã xử lý sequencing/interpolation ở mức nào, tránh thêm một bộ lọc bên ngoài gây bỏ snapshot hợp lệ.

### 10.2. Gửi lệnh retry có thể tạo tương tác kép

Giả sử Client A bấm nhặt vật phẩm, server đã xử lý nhưng client chưa nhận ack; user bấm lại hoặc tầng ứng dụng retry.

```text
Client A                Server
  | -- Pickup(item7,id42) --> |
  |                           | validate + award + despawn
  | <-- ack mất gói ---------- X
  |
  | -- Retry(item7,id42) -->  |
  |                           | nhận ra id42 đã xử lý
  | <-- same result/ack ------ |
```

Nếu không có request ID/idempotence hoặc server không guard pickup đã consumed, client có thể được cộng điểm **hai lần**. Với lệnh cần exactly-once *theo nghiệp vụ*, server phải làm cho **việc xử lý idempotent**, lưu kết quả và kiểm request ID trong khoảng sống thích hợp. Reliable transport một mình không bảo đảm exactly-once xuyên qua retry/reconnect.

**Đặc biệt với Toggle:** hai request giống nhau có thể tạo trạng thái cuối khác dự định. Với cửa quan trọng, ưu tiên lệnh `SetOpen(true, expectedVersion, requestId)` hơn việc chỉ dùng “toggle” khi game cần chịu retry.

### 10.3. Không phát RPC tới object đã despawn rồi trông chờ kết quả

Object không còn được spawn/observe ở client có thể không nhận RPC liên kết với object ấy. Trong vòng đời pickup:

1. Server xác nhận thưởng và cập nhật authoritative state.
2. Server phát sự kiện cosmetic qua cơ chế có lifecycle phù hợp nếu cần.
3. Server despawn pickup.

Không cho sự kiện UI/âm thanh là **nguồn sự thật** của việc nhặt. Nếu FX muộn hoặc mất, inventory/score vẫn đúng. Khi một thông báo kết quả cần bảo đảm hiển thị (ví dụ thanh toán ingame bằng đơn vị ảo), nên có **state/ack** ở kênh gameplay độc lập với object tạm thời.

### 10.4. Không giả định host và remote client chạy cùng đường code

Host có cả `IsServer` và `IsClient`. Một đoạn như:

```csharp
// Sai về mặt ý tưởng nếu hai nhánh cùng áp damage:
if (IsServer) ApplyDamage();
if (IsClient) ApplyDamage();
```

có thể gây nhân đôi hành động trên host. Đặt **luật damage trên server**; client chỉ hiển thị state/FX. Test **host** và **dedicated server + remote clients** vì lỗi do hai vai trò chồng lên nhau không giống nhau.

### 10.5. Vòng đời callback có thể trùng với vòng đời pooling

Prefab pooled có thể trải qua:

```text
Instantiate -> Awake -> OnNetworkSpawn
           -> OnNetworkDespawn -> inactive pool
           -> reset local fields -> OnNetworkSpawn -> ...
```

Khi tái sử dụng:

- Hủy subscription trong `OnNetworkDespawn`; không đăng ký lặp.
- Xóa state local như `lastPlayedFxId`, cooldown không còn hợp lệ, interpolation buffer và reference cũ.
- Giữ network state authoritative đúng policy reset của server; không tự tin rằng giá trị NetworkVariable tự trở về mặc định trong mọi cách pool.
- Kiểm VFX đang chạy, coroutine, target references và child GameObjects.
- Không giữ `NetworkObjectId` cũ làm định danh dữ liệu gameplay.

## 11. Scene, quyền quan sát và reconnect

### 11.1. Chuyển scene đồng bộ

Game có lobby, map `Arena`, map `Dungeon`. Nếu server chuyển scene nhưng clients tự gọi `SceneManager.LoadScene` không theo network scene management, một số in-scene NetworkObjects hoặc ID mapping có thể không khớp. Với NGO, sử dụng **network scene manager** đúng package version khi yêu cầu đồng bộ scene, tách những scene/camera/UI thuần local.

Quy trình tư duy:

```text
Server quyết định map/round mới
              |
       Network scene transition
              |
    Clients load scene tương ứng
              |
      In-scene network objects
      được đăng ký/spawn đúng
              |
        State initial sync
              |
      Trận bắt đầu khi clients
      đã ready theo luật game
```

**Đừng mở cổng tính sát thương chỉ vì client tự báo “loaded=true”**; server phải kiểm game phase và sự sẵn sàng của những thành phần liên quan. Những client tải chậm cần timeout/late join behavior phù hợp.

### 11.2. Visibility/observer và vùng quan tâm

Mỗi NetworkObject không nhất thiết phải gửi mọi update tới tất cả client. Ví dụ game open world có 200 NPC; một client chỉ cần 30 NPC trong vùng tương tác hiện tại.

- **Interest management** chọn nhóm client có quyền quan sát một object; có thể giảm bytes và cost deserialize.
- **Ownership** chọn bên điều khiển/sở hữu; không tự động tương đương observer.
- **Lifetime** object trên server vẫn có thể tiếp tục tồn tại dù một client không còn quan sát.
- Khi object trở lại phạm vi quan sát, client phải có cơ chế **spawn/initial state** phù hợp thay vì chờ những delta xảy ra khi nó không quan sát.

Đối với sự kiện toàn trận (đếm giờ, phase, score của đội), state cần tới những client phù hợp dù object không nằm trong camera. **Culling render không phải bộ lọc mạng đủ an toàn**.

### 11.3. Client disconnect

Khi một client rời:

1. Server quyết định **giữ player object tạm thời** (reconnect grace period) hay despawn ngay.
2. Hủy ownership hoặc tái gán theo luật, dừng input, xử lý inventory/đối tượng người chơi mang.
3. Xóa rate limit/cooldown/request state không còn hiệu lực theo chính sách.
4. Client khác nhận cập nhật player state/despawn, không tự quyết định người chơi rời theo timeout UI.
5. Nếu có match persistence, lưu thông tin vòng đấu **theo định danh nghiệp vụ**, không chỉ NetworkObjectId.

Với reconnect, authentication/session identity và anti-duplicate login phải được định nghĩa ở tầng dịch vụ phù hợp. Không để hai kết nối cùng điều khiển một nhân vật chỉ vì chúng tuyên bố cùng player name.

### 11.4. Late join: dựng lại snapshot tối thiểu

Một người tham gia sau phút thứ 5 cần:

| Nội dung | Nguồn thông tin |
| --- | --- |
| Vị trí/HP/player status hiện tại | State replication theo quyền quan sát. |
| Door đang mở hay đóng | `NetworkVariable.IsOpen` của cửa. |
| Pickup nào còn tồn tại | Danh sách NetworkObjects đang spawn/observe. |
| Phase/time/score trận đấu | Match state authoritative, không replay hết RPC cũ. |
| Âm thanh nổ xảy ra phút thứ 2 | **Không cần phát lại** nếu chỉ là cosmetic. |
| Kill feed gần đây (nếu product yêu cầu) | Buffer event có retention, timestamps và replay policy riêng. |

**Bài kiểm “late join khi server không thay đổi gì” rất quan trọng:** nếu mọi thứ chỉ cập nhật khi có `OnValueChanged` mới, người join muộn có thể nhìn cảnh sai dù đường truyền vẫn ổn. Hãy xác minh initial state được áp ngay ở `OnNetworkSpawn`.

## 12. Kiểm thử và đo mạng trong Unity

### 12.1. Cấu hình test tối thiểu

Một vòng test có thể dùng **host + 2 clients** trên local PC để bắt logic, sau đó **dedicated server + 2 remote clients** để loại lợi thế host, rồi thử Android với điều kiện mạng thực. Dùng **Unity Multiplayer Tools/Network Simulator hoặc công cụ network shaping phù hợp version/OS** để kiểm latency, jitter và packet loss; không giả vờ một kết nối loopback đại diện Internet.

| Thông số phải ghi | Ví dụ trong test | Mục tiêu |
| --- | --- | --- |
| **RTT** | 20/80/180 ms | Xem input delay và prediction. |
| **Jitter** | 0/20/60 ms | Xem interpolation buffer và sự kiện đến không đều. |
| **Packet loss** | 0/2/5% | Thử update bị mất, event cosmetic và retry. |
| **Client count** | 2/4/8 | Tăng fan-out server, bandwidth và CPU serialization. |
| **Tick/update rate** | 10/20/30 Hz | So mượt, bandwidth và Server CPU. |
| **Platform** | PC/Android | Kiểm performance và graphics/serialization khác nhau. |

**Các giá trị là điều kiện thử giả định**, không phải ngưỡng chứng nhận mọi trò chơi. Để đánh giá, phải đo latency phản ứng/gameplay và mất đồng bộ có thật; không chỉ xem Console “Connected”.

### 12.2. Ma trận test chức năng

| Kịch bản | Thao tác | Tiêu chí đạt |
| --- | --- | --- |
| **Host + client** | Client tương tác cửa cách 2 m. | Server xác nhận, hai màn đều thấy mở, FX phát đúng lúc. |
| **Ngoài phạm vi** | Client gửi yêu cầu từ 10 m. | Server từ chối, trạng thái không đổi. |
| **Spam request** | Gửi nhiều lần trong 0,25 s. | Rate limit ngăn cập nhật quá nhanh; không double-trigger unintended. |
| **Late join** | Cửa đã mở, client mới vào. | Thấy cửa mở ngay, không cần nhận RPC mở cũ. |
| **Door reset** | Server đổi sang Closed ở round mới. | Clients nhận state và collider/hình ảnh đúng. |
| **Pickup race** | Hai client nhặt cùng pickup gần như đồng thời. | Chỉ một thưởng; object despawn nhất quán. |
| **Dynamic prefab** | Server spawn pickup ở phút 3. | Các observers thấy đúng prefab/transform. |
| **Client tự Instantiate** | Client cố tạo local prefab không qua server. | Không thay thế object authoritative; server không nhận như pickup thật. |
| **OnNetworkDespawn** | Cửa/pickup bị despawn. | Subscription/tài nguyên local được dọn, không gọi RPC trên object đã mất. |
| **Pooling reuse** | Despawn(false), reset, spawn lại. | Không duplicate listener/FX; state không rò từ lượt trước. |
| **Reconnect** | Ngắt client khi đang giữ item. | Ownership/identity/inventory theo chính sách, không duplicate player. |
| **Scene transition** | Server chuyển Arena → Dungeon. | In-scene objects khớp, không có object “ma”. |
| **Packet loss** | 5% lost packets. | Snapshot mới cập nhật được state, cosmetic mất gói không phá luật chơi. |
| **Jitter** | 60 ms jitter. | Remote players mượt trong giới hạn chấp nhận, không teleport liên tục. |
| **Host authority** | Host nhặt item/mở cửa. | Không chạy damage/reward/FX hai lần do IsClient và IsServer cùng true. |
| **Client authority abuse** | Client thử gửi HP/position không hợp lệ. | Server từ chối hoặc kiểm theo luật, không tin dữ liệu tự khai. |
| **Bandwidth scaling** | 2 → 8 clients, giữ nội dung cảnh. | Đo server outgoing bytes/CPU theo số recipient. |
| **Android network** | Wi-Fi yếu, app background rồi foreground. | Có reconnect/resync hoặc thông báo rõ, không giữ trạng thái giả. |

### 12.3. Dùng Profiler và Network Statistics

Trong một phiên capture, ghi:

- **Server:** CPU tick/simulation time, transport send queues, số object spawn/despawn, RPC count, data serialized và outbound bytes/s.
- **Client:** inbound bytes/s, RTT, jitter/loss, deserialize cost, số lần catch-up, interpolation stutter, CPU Main/Render, GC.
- **Gameplay:** độ trễ bấm tương tác → trạng thái confirmed, số lần pickup duplicate/rollback, state mismatch giữa clients, tỷ lệ request bị server reject.
- **Thiết bị:** nhiệt, FPS p95/p99, packet behavior trên Android và PC theo cùng kịch bản.

Nếu server tăng outgoing bytes vì số clients tăng, xem **gói nào gửi tới những recipient nào** trước khi giảm tick của toàn bộ gameplay. Nếu client giảm FPS do Instantiate 500 prefab trong một frame, nút thắt có thể là **CPU/asset loading**, không phải băng thông.

**Không dùng FPS 60 trong host Editor làm bằng chứng server chịu được 100 người chơi.** Tách server CPU/network capacity và client GPU/render workload, chạy nhiều kết nối mô phỏng nếu bộ công cụ hỗ trợ và xác minh ở môi trường thật.

## 13. Bài thực hành: đồng bộ trận PortRaid

**Bối cảnh giả định:** `PortRaid` là game co-op Unity dùng NGO, một **dedicated server** và **4 clients** (PC hoặc Android). Mỗi round có **6 cửa**, **12 pickup**, **24 NPC** và **4 player avatars**. Cửa mở/đóng bởi người đứng cách cửa không quá 3 m, pickup chỉ trao thưởng một lần, NPC và player cần cập nhật vị trí từ server. Có thể có **client thứ 5 tham gia muộn** sau khi trận bắt đầu, nhưng phép tính băng thông bên dưới chỉ xét **4 client hiện tại** trước late join.

**Dữ liệu ở thời điểm kiểm thử:**

| Dữ kiện | Giá trị |
| --- | --- |
| Tổng entity có transform cần gửi | 24 NPC + 4 player = **28**. |
| Payload giả định mỗi entity/update | **20 byte**, đã là kích thước dữ liệu bài toán, **chưa có header/transport**. |
| Tần suất gửi position snapshot | **20 update/giây**. |
| Số client nhận toàn bộ 28 entity | **4**. |
| Nếu dùng interest filtering | Mỗi client quan sát **14/28** entities, trong bài giả định không chồng ảnh hưởng khác. |
| Trạng thái cửa | `isOpen` do server ghi; RPC chỉ phát FX khi thay đổi. |
| Trạng thái pickup | NetworkObject có tồn tại hay đã despawn; inventory/score riêng trên server. |
| Tình huống tranh chấp | Client A và B cùng request nhặt Pickup07 trong một khoảng tick. |
| Tình huống gói đến muộn | Client nhận snapshot tick 102 rồi tick 101. |
| Tình huống retry | Một yêu cầu có `requestId=42` được gửi lại sau khi client chưa thấy ack. |

### Yêu cầu

1. Phân loại **Door.IsOpen**, **DoorOpenSparks**, **Player.Health**, **Pickup07 đã bị nhặt**, **vị trí NPC** và **click hover UI** thành *state*, *event*, *lifecycle* hoặc *local-only*. Chọn cơ chế đồng bộ phù hợp.
2. Vẽ luồng Client A bấm mở cửa: sender RPC → validation server → thay NetworkVariable → observer nhận state → FX. Khi client thứ 5 join sau đó, phải nhận gì để thấy cửa mở?
3. Với cửa server-owned, client không có ownership. Vì sao có thể dùng `RequireOwnership=false` cho request, nhưng **không được** cho client trực tiếp ghi `isOpen.Value`?
4. Hai người cùng nhặt Pickup07: đề xuất thứ tự server validate, award, mark consumed và `Despawn` để không double reward.
5. Tính payload position **cho một client** mỗi giây khi nhận đủ 28 entity, và tổng payload outbound server cho **4 client**. Không cộng thêm NetworkVariables/RPC vào con số này vì đề bài chưa cung cấp kích thước của chúng.
6. Nếu interest filtering để mỗi client chỉ nhận 14 entity, tính lại payload cho một client và tổng server outbound. Tính phần trăm giảm payload lý thuyết; nêu rủi ro khi ẩn nhầm object gameplay.
7. Nếu client nhận tick 102 rồi 101, state position update custom nên xử lý ra sao? Tại sao không áp quy tắc thủ công đó lên NetworkTransform có sẵn nếu package đã xử lý sequencing?
8. `RequestPickup(item7, requestId=42)` đã được server xử lý rồi client gửi lại. Thiết kế cách trả kết quả không cộng thêm thưởng lần nữa.
9. Nếu host rời trận, NGO có tự chuyển mọi state sang host mới chắc chắn không? Hãy mô tả phần nào cần hệ migration/persistence riêng.
10. Đề xuất ma trận thử **host, dedicated server, late join, disconnect/reconnect, 80–180 ms RTT, loss 5%, Android FPS drop và pooling pickup**. Chỉ số nào chứng minh game không lệch state?

### Gợi ý tự đối chiếu

- **State:** `Door.IsOpen`, `Player.Health`, positions; **event:** sparks/âm thanh mở cửa; **lifecycle:** Pickup07 không còn được spawn sau khi nhặt; **local-only:** click hover UI không liên quan player khác.
- Late join nhận `NetworkObject` đang tồn tại và **current `isOpen.Value`**, không cần replay `DoorOpenSparks` đã xảy ra.
- Client chỉ gửi ý định. Server kiểm client/player, phạm vi/tốc độ và luật chơi; server tự ghi NetworkVariable có `WritePermission.Server`.
- Pickup07 chỉ có một transaction thưởng authoritative. Server xử lý theo thứ tự/guard `consumed` hoặc request dedup, rồi despawn; request tới sau bị từ chối/trả kết quả đã xử lý.
- Cho một client, payload position là `28×20×20=11.200 byte/s =11,2 kB/s`. Với 4 client là `44.800 byte/s=44,8 kB/s` **server outbound payload** theo giả định.
- Interest 14 entity: `14×20×20=5.600 byte/s` mỗi client, `22.400 byte/s` cho 4 clients, giảm `(44.800−22.400)/44.800×100=50%` **payload lý tưởng**. Đây không phải kết quả băng thông thật sau header/reliable/interest overhead.
- Snapshot tick 101 đến sau 102 thường phải được nhận diện là **cũ**; bộ lọc sequence có xử lý wraparound và snapshot interpolation theo contract. Không áp thêm bộ lọc lên NGO NetworkTransform khi chưa hiểu nó đã làm gì.
- Retry `requestId=42` phải có business-level dedup/idempotence; chỉ gửi reliable RPC không đủ chứng minh exactly-once xuyên reconnect.
- Host migration cần thiết kế riêng về snapshot, network object mapping, authority và session identity. Trận dùng **dedicated server** tránh phụ thuộc máy host chơi, nhưng server failure/recovery vẫn là bài toán khác.

## 14. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Client mới thấy cửa đóng dù server đã mở | Chỉ cập nhật visual trong `OnValueChanged`. | Áp initial value tại `OnNetworkSpawn` và subscribe thay đổi. |
| Client nhấn E nhưng cửa không đổi | NetworkObject chưa spawn, không được gửi RPC, sender không đủ điều kiện hoặc khác API NGO version. | Kiểm `IsSpawned`, server logs/reject reasons, Rpc attribute và NetworkManager. |
| Client bấm E từ xa vẫn mở cửa | Server tin khoảng cách client tự khai hoặc movement bị spoof. | Xác minh player authoritative state/LOS và rule tại server. |
| Host mở cửa/nhặt vật phẩm hai lần | Nhánh `IsServer` và `IsClient` cùng apply luật. | Áp gameplay một lần trên server, client chỉ phản ánh visual. |
| Cửa đổi trạng thái nhưng không phát FX ở late join | FX là RPC thoáng qua, đã xảy ra trước khi join. | Đó có thể là đúng; current state phải đủ để hiển thị. |
| Late join thiếu pickup đang tồn tại | Prefab không đăng ký, object chưa spawn/observe hoặc scene lifecycle lệch. | Kiểm NetworkPrefabs, server spawn, visibility/scene management. |
| Pickup đã nhặt lại xuất hiện trên một client | Client tự Destroy, server chưa despawn hoặc snapshot lifecycle sai. | Server xử lý consumed và authoritative `Despawn`. |
| Hai client cùng được điểm từ một pickup | Server thiếu guard/idempotence, award ở client FX. | Atomic server processing + consumed state + dedup request. |
| RPC trên object sắp despawn không tới | Recipient đã không observe object hoặc lifecycle đổi trước khi xử lý. | Dùng state hoặc service sống đủ lâu cho sự kiện cần thiết. |
| Remote player giật khi chuyển động | Không interpolation, buffer không hợp jitter, snapshot đến thưa. | Đo RTT/jitter/tick, chỉnh interpolation theo architecture. |
| Local player phản hồi input chậm | Đợi server round-trip cho mọi thao tác không cần chờ. | Prediction/reconciliation có kiểm soát cho movement phù hợp. |
| Player teleport sai sau reconciliation | Replay inputs/ticks sai, thiếu authoritative snapshot history. | Kiểm sequence, input buffer, tick timestamps và server validation. |
| Bandwidth tăng mạnh theo số người chơi | Mọi entity/RPC gửi tới toàn bộ clients, quá nhiều NetworkVariables lớn. | Interest management, dirty updates, tick policy và message profiling. |
| CPU client giật khi nhiều object spawn | Instantiate/Awake/asset loading dồn vào một frame. | Profile CPU/loading; phân kỳ spawn/asset preload theo contract. |
| Object pool phát nhiều hiệu ứng mỗi lần reuse | Subscription không được gỡ hoặc state local không reset. | Hủy listeners trong `OnNetworkDespawn`, reset trước spawn lại. |
| Client không tìm thấy owner sau reconnect | Dùng NetworkObjectId như player identity vĩnh viễn. | Tách session/player ID và network object mapping mới. |
| Scene transition tạo object “ma” | Load scene local ngoài network scene manager, in-scene object không sync. | Dùng scene synchronization workflow của NGO version. |
| Server có state đúng, client còn hiển thị sai | Observer/rpc filtering, OnNetworkSpawn không áp current state hoặc UI cache cũ. | So server state, client view, observer set và callbacks. |
| Mọi thứ ổn trên loopback nhưng lỗi trên 4G/Wi-Fi | Test không có RTT/loss/jitter thực tế. | Simulate network conditions, chạy dedicated server và Android build. |

## 15. Checklist thiết kế đồng bộ trước khi phát hành

- [ ] Với mỗi dữ liệu đã định nghĩa rõ **state, event, lifecycle hay local-only**.
- [ ] Có nguồn **authority** cho HP, score, cửa, pickup và luật game; client gửi intent không tự tuyên bố kết quả.
- [ ] Phân biệt **NetworkObject ownership** với quyền server ghi state và quyền observer nhìn thấy object.
- [ ] Request RPC có validation từ sender thực, trạng thái server, khoảng cách, quyền và chống spam/retry khi cần.
- [ ] Không dùng RPC một lần để thay **current state** cần cho late join.
- [ ] Mỗi NetworkVariable cần initial state application và listener cleanup đúng vòng đời.
- [ ] In-scene và dynamic NetworkObjects được spawn/despawn qua workflow NGO đúng phiên bản, không gọi Destroy cục bộ thay despawn.
- [ ] Prefab mạng được đăng ký đúng, không trùng NetworkObject hoặc tạo bản sao ngoài server.
- [ ] VFX/âm thanh chỉ là presentation, không chứa awarding/damage gameplay authoritative.
- [ ] Có quy tắc idempotent/request ID cho action critical và duplicate RPC/retry scenarios.
- [ ] Đã xác định tần suất snapshot/tick, người quan sát, interpolation/prediction và xử lý gói cũ.
- [ ] Có kế hoạch cho client **late join**, disconnect, reconnect, host departure và session identity.
- [ ] Pooling tái sử dụng object có reset state/FX/subscription, không lạm dụng NetworkObjectId làm ID nghiệp vụ.
- [ ] Không kỳ vọng server authority tự cung cấp lag compensation/hit validation chống gian lận.
- [ ] Đã ước lượng bandwidth theo **số recipient**, có tính overhead và đo mạng thật bằng công cụ thích hợp.
- [ ] Đã đo server/client CPU tick, deserialization, GC, memory và frame p95/p99 bên cạnh RTT/jitter/loss.
- [ ] Đã kiểm thử host **và** dedicated server, PC/Android, latency/jitter/packet loss, tranh chấp pickup và late join.
- [ ] Có logs/traces đủ để truy các lỗi **state divergence** mà không log nhạy cảm hoặc flood Console mỗi tick.
- [ ] Quy tắc network version/package, transport, scene management và prefab ownership được ghi rõ cho cả đội.

**Ghi nhớ:** Multiplayer ổn định không phải là “gửi mọi GameObject liên tục”. Hãy **server xác nhận những điều phải đúng**, đồng bộ **trạng thái có thể khôi phục**, gửi **sự kiện thoáng qua đúng người nhận** và quản lý **spawn/ownership/despawn** như một hợp đồng vòng đời. Late join, retry, packet loss và reconnect là các phép thử xác định thiết kế có thực sự nhất quán hay chỉ hoạt động trên mạng cục bộ.

## Tài liệu tham khảo chính thức

- [Unity Multiplayer — Netcode for GameObjects documentation](https://docs-multiplayer.unity3d.com/netcode/current/about/): kiến trúc NGO và phạm vi phiên bản.
- [Unity Multiplayer — NetworkObject](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkobject/): định danh, spawn và ownership.
- [Unity Multiplayer — NetworkBehaviour](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkbehaviour/): vòng đời và callback khi spawn/despawn.
- [Unity Multiplayer — NetworkVariable](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkvariable/): trạng thái, quyền đọc/ghi và late join.
- [Unity Multiplayer — RPC](https://docs-multiplayer.unity3d.com/netcode/current/advanced-topics/message-system/rpc/): universal RPC, đích gửi và delivery.
- [Unity Multiplayer — Object Spawning](https://docs-multiplayer.unity3d.com/netcode/current/basics/object-spawning/): dynamic NetworkPrefabs và spawn/despawn.
- [Unity Multiplayer — NetworkTransform](https://docs-multiplayer.unity3d.com/netcode/current/components/networktransform/): authority và đồng bộ chuyển động.
- [Unity Multiplayer — Scene Management](https://docs-multiplayer.unity3d.com/netcode/current/basics/scenemanagement/): đồng bộ scene và in-scene NetworkObjects.
- [Unity Multiplayer — Ownership](https://docs-multiplayer.unity3d.com/netcode/current/basics/ownership/): quyền sở hữu đối tượng mạng.
- [Unity Multiplayer Tools package documentation](https://docs.unity3d.com/Packages/com.unity.multiplayer.tools@2.2/manual/index.html): network profiling và các công cụ thử nghiệm theo package.
- [Unity Transport package documentation](https://docs.unity3d.com/Packages/com.unity.transport@2.2/manual/index.html): transport, kết nối và delivery.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU/GC/Memory và frame spikes do multiplayer.

> **Lưu ý phiên bản:** API `[Rpc]` và `RpcParams` trong ví dụ thuộc họ NGO hỗ trợ **universal RPC**; các dự án dùng NGO cũ có API `[ServerRpc]`/`[ClientRpc]`. Tên thuộc tính/khả năng scene, pooling, ownership và transport delivery thay đổi theo Unity Editor và package version. Khi triển khai thật, dùng tài liệu **đúng phiên bản đang cài**, biên dịch và test với player build trên PC/Android cùng server phù hợp; không xem bài mẫu là giải pháp chống gian lận hoặc reconnect hoàn chỉnh.
