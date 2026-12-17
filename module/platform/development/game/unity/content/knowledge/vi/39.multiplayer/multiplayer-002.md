# Thiết kế authority, sở hữu đối tượng và kiểm tra hành động

## Mục tiêu học tập

Trong một game Unity nhiều người chơi, client A có thể gửi yêu cầu “tôi muốn nhặt rương số 42”. Nếu server tin ngay rằng client đã đứng cạnh rương và được cộng 100 vàng, một phiên bản game bị sửa có thể gửi yêu cầu từ xa, nhận phần thưởng nhiều lần hoặc cố nhận thay người khác. Ngược lại, nếu server không tính đến độ trễ và prediction, người chơi hợp lệ có thể thấy nhân vật ở cạnh rương nhưng nhận phản hồi từ chối.

Bài thuộc chương **Trò chơi nhiều người** của module **GAME_UNITY**: tổ chức scene, GameObject/prefab, lập trình C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ví dụ dùng **Netcode for GameObjects (NGO) 2.13.x**, với topology **client–server**, trên Unity 6. Các API `[Rpc]` và `InvokePermission` khác cú pháp `[ServerRpc]` của nhiều hướng dẫn NGO cũ; nếu dùng distributed authority, chính sách authority cũng khác.

Sau bài học, bạn có thể:

1. Phân biệt **simulation authority**, **NetworkObject ownership**, quyền gửi input và quyền ghi trạng thái.
2. Chọn **host, dedicated server hoặc distributed authority** theo yêu cầu công bằng, độ trễ và vận hành.
3. Thiết kế đường đi **client intent → server RPC → validate → commit → replicate → presentation**.
4. Kiểm hành động theo **sender, owner, trạng thái gameplay, distance, line of sight, cooldown, sequence và quota**.
5. Dùng `RpcParams.Receive.SenderClientId` từ server thay vì tin `clientId` do client kê trong payload.
6. Viết mẫu `NetworkBehaviour` gửi request nhặt vật phẩm, còn server quyết định Coins/Taken.
7. Giải thích xử lý **hai người tranh cùng vật phẩm, reconnect, late join, rollback và client prediction**.
8. Lập kiểm thử đa client/latency và nêu chính xác những gì chưa được bảo đảm.

> **Quy tắc:** client gửi **ý định** (intent) và có thể hiển thị phản hồi dự đoán; server quyết định trạng thái có giá trị. **Được sở hữu một NetworkObject không đồng nghĩa được quyết định mọi kết quả gameplay của nó.**

---

## 1. Authority và ownership không phải một

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Simulation authority** | Ai tính kết quả cuối cùng? | Server quyết định hit, HP, vật phẩm và vàng. |
| **Ownership** | NetworkObject thuộc client ID nào? | Player A sở hữu NetworkObject của chính mình. |
| **Input authority** | Ai được yêu cầu điều khiển một đối tượng? | A gửi di chuyển, tương tác qua Player object của A. |
| **Write permission** | Ai được thay `NetworkVariable.Value`? | `Coins` chỉ server ghi; một cosmetic có thể cho owner ghi. |
| **Presentation** | Ai vẽ hiệu ứng tạm thời? | Client phát animation bấm E ngay, đợi server xác nhận. |
| **Persistence authority** | Ai giữ kết quả bền qua reconnect/restart? | Server/backend có inventory/transaction ledger. |

Trong **client–server**, NGO xem server là authority của gameplay, dù quyền sở hữu object có thể thuộc client. Các thuộc tính cần đọc đúng:

- `IsOwner`: tiến trình hiện tại là **owner** của NetworkObject.
- `OwnerClientId`: ID connection hiện được ghi nhận sở hữu object, chỉ có nghĩa phù hợp khi object đã spawned.
- `IsServer`: logic đang chạy ở phía server trong topology client–server.
- `HasAuthority`: trong client–server, server có authority; trong distributed authority, owner thường chính là authority.
- `IsSpawned`: object đã trải qua network spawn, cần kiểm trước khi dùng NetworkObject/NetworkManager liên quan.

~~~text
Dedicated/Host Server (authoritative gameplay)
├── PlayerA [NetworkObject, owner=A]
│   ├── A được gửi intent từ object này
│   └── Coins/HP do server quyết định
├── PlayerB [NetworkObject, owner=B]
├── Chest42 [NetworkObject, owner=server]
│   └── Taken do server quyết định
└── Enemy7 [NetworkObject, owner=server]
    └── AI, damage, loot do server quyết định
~~~

**Điều không được suy ra:** Client A có `IsOwner=true` trên Player A **không** có quyền đổi `Coins.Value=999999` hoặc quyết định rằng Chest42 đã mở. Quyền ghi và luật được thiết kế riêng.

Nguồn: [Ownership — NGO 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/terms-concepts/ownership.html), [NetworkBehaviour ownership](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/components/core/networkbehaviour-ownership.html).

## 2. Chọn topology theo yêu cầu của game

| Topology | Ai quyết định? | Điểm mạnh | Đổi lại |
| --- | --- | --- | --- |
| **Host/listen server** | Máy một người vừa làm server vừa chơi. | Nhanh thử co-op, chi phí vận hành thấp. | Host có lợi thế latency, có thể rời trận; người kiểm soát host process có thể can thiệp authority. |
| **Dedicated server** | Tiến trình server độc lập, không điều khiển nhân vật. | Ranh giới tin cậy rõ hơn, phù hợp kinh tế/thi đấu. | Cần deploy, giám sát, bảo mật và trả chi phí hạ tầng. |
| **Distributed authority** | Owner/authority được phân phối theo cơ chế session. | Chia tải và giảm độ trễ một số thao tác. | Khác mô hình tin cậy, ownership transfer và cơ chế chống gian lận. |

**Phạm vi các script dưới đây là client–server.** NGO hỗ trợ distributed authority, nhưng `IsServer`, quyền spawn/despawn và mặc định NetworkVariable khác giữa các topology. Không bê code kiểm `IsServer` từ bài sang dự án distributed authority mà không thiết kế lại.

**Relay không phải authoritative game server.** Relay giúp kết nối/truyền dữ liệu; khi game dùng host qua Relay, **host vẫn chạy logic server**. Lobby/matchmaking cũng không tự xác thực damage, coins hay vật phẩm.

### Chọn trước theo mức độ rủi ro

- Game co-op vui vẻ, private room, chấp nhận host có quyền mạnh: **host** có thể phù hợp.
- Game PvP/ranked hoặc có vật phẩm giao dịch: thường cần **dedicated server** và backend có quyền quyết định.
- Game shared simulation ít cạnh tranh dùng distributed authority: xác định rõ ai sở hữu object, cơ chế chuyển ownership và những kết quả nào có thể bị client thao túng.

## 3. Vòng đời NetworkObject và trạng thái mạng

### NetworkObject, NetworkBehaviour, NetworkManager

- `NetworkObject` có `NetworkObjectId` trong session; ID này được dùng để tham chiếu một object đã spawn, **không phải ID save bền qua server restart**.
- `NetworkBehaviour` kế thừa `MonoBehaviour`, hỗ trợ RPC và NetworkVariable.
- `NetworkManager` quản lý connection, NetworkConfig, spawning và network scene management.
- `NetworkManager.SpawnManager.SpawnedObjects` chứa bảng đối tượng spawned theo `NetworkObjectId` trong phiên.

### Thao tác ownership phía server

~~~csharp
// Snippet phía SERVER, chỉ chạy khi các quyền hợp lệ.
// playerPrefab đã có NetworkObject và được đăng ký đúng.
NetworkObject instance = Instantiate(playerPrefab)
    .GetComponent<NetworkObject>();

instance.SpawnWithOwnership(clientId);

// Khi có policy server cho phép chuyển owner:
instance.ChangeOwnership(newOwnerClientId);

// Trả ownership về server:
instance.RemoveOwnership();
~~~

`SpawnWithOwnership`, `ChangeOwnership` và `RemoveOwnership` **thay đổi chủ sở hữu**, không biến client đó thành chủ thể quyết định số vàng của game. Một RPC xin sở hữu vật phẩm phải được server kiểm người gửi, vị trí, trạng thái và điều kiện chuyển quyền; không công khai `ChangeOwnership(requestedId)` cho client tùy ý.

### Spawn/Despawn và người vào muộn

| Cơ chế | Vai trò |
| --- | --- |
| `OnNetworkSpawn` | NetworkBehaviour đã spawned; có thể đọc state đồng bộ ban đầu và đăng ký `OnValueChanged`. |
| `OnNetworkDespawn` | Hủy subscriptions, ngừng input hoặc thao tác object đã despawn. |
| `OnGainedOwnership`/`OnLostOwnership` | Đổi active input/UI theo owner và xử lý pending commands. |
| `NetworkVariable<T>` | Trạng thái hiện tại, tự đồng bộ cho người quan sát và **late joiners** theo permissions. |
| **RPC** | Sự kiện/yêu cầu tại một thời điểm; late joiner không tự nhận lại RPC đã phát trước khi họ kết nối. |

Đừng lưu `NetworkObjectId` làm ID vật phẩm lâu dài trong save. Cần **stable gameplay ID/transaction ID** rồi map với NetworkObject ở session hiện tại.

Nguồn: [NetworkObject ownership — 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/components/core/networkobject-ownership.html), [NetworkVariables — 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/basics/networkvariable.html).

## 4. Phân loại dữ liệu và quyền ghi

| Dữ liệu | Người gửi đề xuất | Người quyết định | Đồng bộ |
| --- | --- | --- | --- |
| Di chuyển Player | Client owner gửi **input**. | Server mô phỏng/validate vị trí. | Server snapshots và prediction/reconciliation. |
| HP/damage/respawn | Client gửi hành động bắn/đánh. | Server kiểm hit/rules rồi ghi HP. | Server-written NetworkVariable/snapshot. |
| Coins/inventory online | Client request nhặt/mua. | Server/ledger kiểm và ghi. | Server write, có thể owner-only read. |
| Chest Taken/door state | Client gửi tương tác. | Server kiểm khoảng cách và world state. | Server write để late join thấy state. |
| Cosmetic thuần hiển thị | Client chọn ID trong allowlist. | Có thể owner write theo policy. | Owner write hoặc server approve. |
| VFX/âm thanh tạm | Client phát nhanh cho UX. | Không được coi là xác nhận damage/coins. | Local/predicted; confirmed state từ server. |

Ví dụ ở NGO client–server:

~~~csharp
// Chỉ server ghi health, mọi observer được đọc.
private readonly NetworkVariable<int> health =
    new NetworkVariable<int>(
        100,
        NetworkVariableReadPermission.Everyone,
        NetworkVariableWritePermission.Server);
~~~

**Lỗi thường gặp:** cấp quyền server-write nhưng lại tạo RPC `SetHealthRpc(int wantedHealth)` để server ghi thẳng giá trị do client gửi. Khi đó server vẫn có khả năng ghi độc quyền, nhưng **đã trao logic quyết định cho client qua API không được validate**.

Phải phân biệt:
- `NetworkVariableWritePermission.Server` chặn client tự sửa state qua đường đồng bộ.
- **Server validation** ngăn client yêu cầu server viết dữ liệu sai.
- **Persistence/ledger** giúp bảo đảm giao dịch đã duyệt không bị lặp qua reconnect/restart.

## 5. Đường đi đúng của một lệnh tương tác

Bài toán: Player A muốn nhặt `Pickup42`. Client có thể dùng raycast/trigger để chọn target, nhưng server phải tự kiểm.

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant N as NGO RPC
    participant S as Server
    participant P as Pickup42
    participant I as Inventory
    C->>C: Local highlight / press E
    C->>N: RequestCollectRpc(pickupId,seq)
    N->>S: SenderClientId từ connection
    S->>S: Connected/owner/sequence/rate
    S->>P: Check spawned, taken, range, LOS
    alt Hợp lệ
      S->>I: Credit reward do server cấu hình
      S->>P: Taken=true
      S-->>C: Sync Coins/Taken
    else Không hợp lệ
      S-->>C: State giữ nguyên
    end
    C->>C: UI render authoritative state
~~~

**Server không nhận payload kiểu “tôi có 1000 Coins”**. Nó nhận `pickupId`, xác minh object và luật, tự lấy `rewardCoins` từ cấu hình phía server. Client có thể dựng một ảnh ảo “đã nhặt” để tránh chậm nhưng khi server từ chối phải cập nhật về trạng thái xác nhận.

### Những phần không được tin từ RPC

- `claimedClientId` hoặc `claimedAccountId` tự do từ client.
- `claimedPlayerPosition` hoặc `clientDistance=1` nếu movement không được server validate.
- `requestedRewardAmount`, `newCoins`, `hitDamage`.
- `clientTimestamp` dùng làm bằng chứng cooldown/daily reward.
- Một sequence rất lớn, âm, sai kiểu hoặc stale target ID.

Ngược lại, **`RpcParams.Receive.SenderClientId`** là danh tính của connection ở tầng NGO trên **server**, nhưng vẫn cần ràng buộc với **account được xác thực** nếu game có đăng nhập. `SenderClientId` chỉ là ID session, không tự thay thế authentication backend.

## 6. Các lớp kiểm tra cần có trên server

| Lớp | Kiểm gì? | Rủi ro nếu bỏ |
| --- | --- | --- |
| **Session** | Client đã connected và được duyệt? | Nhận action từ kết nối cũ/bất hợp lệ. |
| **Sender identity** | Sender ID lấy từ RPC context, không tin payload? | Client giả danh Player khác. |
| **Network ownership** | Sender sở hữu Player object phát RPC? | Client A gọi lệnh của Player B. |
| **Gameplay state** | Player còn sống, không stun, không spectator? | Hành động ngoài trạng thái được phép. |
| **Target existence** | Target ID đang spawned, đúng loại? | Xử lý object bị Destroy/despawn hoặc ID bịa. |
| **Spatial validation** | Player trên server gần target, đúng scene/LOS? | Nhặt từ xa/xuyên tường. |
| **Temporal validity** | Cooldown, tick, input age và rate? | Spam click/hành động vượt nhịp. |
| **Replay/idempotency** | Sequence/event đã dùng, target đã Taken? | Nhận thưởng lặp. |
| **Bounds** | Amount, capacity, currency cap, overflow? | Nhận reward vượt giới hạn. |
| **Abuse limits** | Quota per-client và kích thước/tần suất payload? | RPC flood gây quá tải. |

**RPC permission chỉ là lớp lọc ban đầu.** `InvokePermission.Owner` không thể xác nhận player có đủ máu, ở cạnh rương hay rương đã được người khác nhặt.

Một policy sản phẩm thường có **rate limit per-action** và **per-connection**: giới hạn 0,1 giây mỗi yêu cầu nhặt chỉ chặn một phần spam; client vẫn có thể tấn công hàng nghìn NetworkObjects khác nhau. Cần tổng quota, giới hạn payload và đo chi phí CPU/network trên server.

## 7. C# mẫu 1: PlayerCollectController — RPC do owner gửi

Tạo `PlayerCollectController.cs` và gắn trên **Player Prefab** có `NetworkObject`. Server spawn Player object cho đúng client, ví dụ qua cấu hình Player Prefab/connection approval và `SpawnWithOwnership`.

Mục tiêu mẫu: owner gửi **pickupNetworkId và sequence**, server xác định sender, kiểm owner, connected player, rate, sequence và tìm target; **Coins chỉ server được cập nhật**.

~~~csharp
using System;
using Unity.Netcode;
using UnityEngine;

public sealed class PlayerCollectController : NetworkBehaviour
{
    private const int MaxCoins = 10000;
    private const int MaxRewardPerPickup = 100;
    private const double MinRequestInterval = 0.10;

    private readonly NetworkVariable<int> coins =
        new NetworkVariable<int>(
            0,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    private uint nextLocalSequence;
    private uint lastServerSequence;
    private bool serverHasSequence;
    private double nextRequestTime;

    public int Coins => coins.Value;
    public event Action<int> CoinsChanged;

    public override void OnNetworkSpawn()
    {
        coins.OnValueChanged += OnCoinsChanged;

        if (IsServer)
        {
            lastServerSequence = 0;
            serverHasSequence = false;
            nextRequestTime = 0;
        }

        if (IsOwner)
            nextLocalSequence = 0;

        CoinsChanged?.Invoke(coins.Value);
    }

    public override void OnNetworkDespawn()
    {
        coins.OnValueChanged -= OnCoinsChanged;
        CoinsChanged = null;
    }

    private void OnCoinsChanged(int previous, int current)
    {
        CoinsChanged?.Invoke(current);
    }

    // Được gọi từ UI/Input của local owner.
    public void RequestCollect(ulong pickupNetworkId)
    {
        if (!IsSpawned || !IsClient || !IsOwner)
            return;

        nextLocalSequence++;
        RequestCollectRpc(pickupNetworkId, nextLocalSequence);
    }

    [Rpc(
        SendTo.Server,
        InvokePermission = RpcInvokePermission.Owner)]
    private void RequestCollectRpc(
        ulong pickupNetworkId,
        uint clientSequence,
        RpcParams rpcParams = default)
    {
        if (!IsServer || !IsSpawned || NetworkManager == null)
            return;

        // NGO cung cấp sender trên SERVER.
        ulong senderId = rpcParams.Receive.SenderClientId;

        if (senderId != OwnerClientId)
            return;

        if (!NetworkManager.ConnectedClients.TryGetValue(
                senderId, out NetworkClient connection) ||
            connection.PlayerObject != NetworkObject)
            return;

        // Chỉ lọc sequence cũ/trùng trong vòng đời object.
        // uint wrap-around chưa được hỗ trợ ở demo này.
        if (clientSequence == 0 ||
            (serverHasSequence &&
             clientSequence <= lastServerSequence))
            return;

        lastServerSequence = clientSequence;
        serverHasSequence = true;

        double now = NetworkManager.ServerTime.Time;

        if (now < nextRequestTime)
            return;

        nextRequestTime = now + MinRequestInterval;

        // ID là lựa chọn target; server tự tra cứu.
        if (!NetworkManager.SpawnManager.SpawnedObjects
                .TryGetValue(
                    pickupNetworkId,
                    out NetworkObject objectFound) ||
            objectFound == null || !objectFound.IsSpawned)
            return;

        if (!objectFound.TryGetComponent(
                out ServerPickupItem pickup))
            return;

        pickup.ServerTryClaim(this);
    }

    // Chỉ gọi trên SERVER sau khi gameplay rule PASS.
    public bool ServerTryCredit(int reward)
    {
        if (!IsServer || !IsSpawned ||
            reward <= 0 ||
            reward > MaxRewardPerPickup ||
            coins.Value > MaxCoins - reward)
            return false;

        coins.Value += reward;
        return true;
    }
}
~~~

### Tại sao đoạn mã không dùng claimedClientId?

Vì nếu một RPC nhận `clientId` do client gửi, attacker chỉ cần gửi ID của Player B. Thay vào đó, NGO điền `rpcParams.Receive.SenderClientId` trên server, rồi server so với `OwnerClientId` và `connection.PlayerObject`.

### Giới hạn thật sự

- `clientSequence` giúp loại bỏ request trùng/cũ trong vòng đời Player object, **không phải khóa xác thực hoặc idempotency bền qua reconnect**.
- So `uint` tăng dần sẽ lỗi sau khi wrap-around; production cần **session epoch + sequence window**.
- Lọc request **trong mã RPC** vẫn tốn CPU/network để nhận gói; phải có quota/transport protections bên ngoài.
- `coins` đang để **Everyone read** cho dễ nhìn trong demo; inventory riêng tư nên cân nhắc `NetworkVariableReadPermission.Owner` hoặc snapshot riêng. Ẩn giá trị không đồng nghĩa bảo vệ logic.
- `OnNetworkDespawn` xóa callback cục bộ; nếu server muốn lưu Coins qua reconnect, phải lưu **account state/ledger** trước khi object mất.
- Demo chưa có feedback RPC cho request bị từ chối; production nên thông báo UI bằng reason code an toàn và rate-limited.
- **Host có thể chạy cả client và server cùng process**; chỉ test host dễ bỏ sót lỗi sender/permission ở remote client.

Nguồn: [RPC — NGO 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/advanced-topics/message-system/rpc.html), [NetworkClient API](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkClient.html).

## 8. C# mẫu 2: ServerPickupItem — server quyết định rương đã nhặt

Tạo `ServerPickupItem.cs` và gắn trên prefab vật phẩm có `NetworkObject`. **Server** giữ ownership mặc định; nếu đặt sẵn trong scene, dùng network scene management, còn nếu tạo động server instantiate rồi `Spawn()`.

~~~csharp
using Unity.Netcode;
using UnityEngine;

[RequireComponent(typeof(NetworkObject))]
public sealed class ServerPickupItem : NetworkBehaviour
{
    [SerializeField, Range(1, 100)]
    private int rewardCoins = 5;

    [SerializeField, Min(0.25f)]
    private float collectDistance = 2.5f;

    // 0: demo không kiểm đường nhìn.
    [SerializeField] private LayerMask obstacleLayers;

    // Đây phải là CHILD, không phải root NetworkObject.
    [SerializeField] private GameObject visualRoot;

    private readonly NetworkVariable<bool> taken =
        new NetworkVariable<bool>(
            false,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public bool IsTaken => taken.Value;

    public override void OnNetworkSpawn()
    {
        taken.OnValueChanged += OnTakenChanged;
        UpdateVisual(taken.Value);
    }

    public override void OnNetworkDespawn()
    {
        taken.OnValueChanged -= OnTakenChanged;
    }

    private void OnTakenChanged(bool previous, bool current)
    {
        UpdateVisual(current);
    }

    private void UpdateVisual(bool wasTaken)
    {
        if (visualRoot != null)
            visualRoot.SetActive(!wasTaken);
    }

    // Chỉ SERVER được quyết định reward.
    public bool ServerTryClaim(PlayerCollectController player)
    {
        if (!IsServer || !IsSpawned ||
            !IsOwnedByServer || taken.Value ||
            player == null || !player.IsSpawned)
            return false;

        // Vị trí này chỉ đáng tin khi server mô phỏng
        // hoặc VALIDATE chuyển động của player.
        Vector3 playerPosition = player.transform.position;
        Vector3 itemPosition = transform.position;

        float radius = Mathf.Max(0.25f, collectDistance);

        if ((playerPosition - itemPosition).sqrMagnitude >
            radius * radius)
            return false;

        if (obstacleLayers.value != 0 &&
            Physics.Linecast(
                playerPosition + Vector3.up * 0.5f,
                itemPosition + Vector3.up * 0.5f,
                obstacleLayers,
                QueryTriggerInteraction.Ignore))
            return false;

        // rewardCoins đến từ prefab/config SERVER.
        if (!player.ServerTryCredit(rewardCoins))
            return false;

        // Chỉ server ghi trạng thái đã lấy.
        taken.Value = true;
        return true;
    }
}
~~~

### Những ranh giới của mẫu

1. **Server-side player position phải đáng tin.** Nếu sử dụng owner-authoritative `NetworkTransform` mà không kiểm tốc độ/teleport, client có thể gửi position gần pickup và vượt qua điều kiện bán kính.
2. `IsOwnedByServer` đúng với demo client–server. Đổi sang distributed authority cần viết lại chính sách.
3. `Taken` còn nằm trên NetworkObject đã spawned; late joiner có thể nhận `Taken=true`. Nếu despawn pickup hoàn toàn, phải có **snapshot hoặc state bền khác** để bảo đảm nó không xuất hiện lại không đúng.
4. Hai `NetworkVariable` Coins/Taken **không phải một database transaction** và có thể cập nhật UI ở thời điểm khác nhau.
5. Cấp thưởng và set Taken là thao tác đồng bộ trong một server callback; nếu sản phẩm dùng database/async cần atomic transaction/unique key.
6. `visualRoot` chỉ là phần hình ảnh con; **không tắt cả root có NetworkObject** chỉ để ẩn vật phẩm.
7. Demo dùng **Physics 3D**; game 2D cần `Physics2D.Linecast` và luật Collider2D tương ứng.
8. Nếu Pickup có giới hạn quest, class, party, alive/stun, instance scene hoặc inventory capacity phức tạp, hãy **bổ sung kiểm luật** trước khi credit.

### Kết nối vào Input/UI

Client thực hiện raycast/trigger chỉ để chọn ứng viên gần và hiển thị nút E. Khi đã chọn `ServerPickupItem` spawned:

~~~csharp
// Đoạn gọi trong UI/Input của local Player.
// localPlayer = PlayerCollectController thuộc chính client.
if (localPlayer != null &&
    localPlayer.IsSpawned &&
    localPlayer.IsOwner &&
    candidate != null &&
    candidate.IsSpawned)
{
    localPlayer.RequestCollect(candidate.NetworkObjectId);
}
~~~

**Raycast phía client không phải bằng chứng nhặt hợp lệ.** Client có thể gửi một ID tùy ý, nhưng server vẫn tìm target đang spawn và tự kiểm khoảng cách.

## 9. Đặt RPC permission phù hợp

| Mẫu RPC | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `[Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Owner)]` | Chỉ owner của object được invoke. | Gửi input trên Player-owned NetworkBehaviour. |
| `[Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]` | Nhiều clients có thể invoke lên object. | Interactable server-owned: **bắt buộc** kiểm sender và luật trong method. |
| `[Rpc(SendTo.ClientsAndHost)]` | Phát event đến clients/host phù hợp. | Animation/sound feedback; không cấp quyền quyết định gameplay. |
| `[Rpc(SendTo.SpecifiedInParams)]` | Chỉ rõ đích runtime bằng `RpcParams`. | Trả phản hồi riêng cho một client. |

`SendTo` là **đích nhận RPC**; `InvokePermission` là **ai được quyền gọi**. Không đánh đồng hai khái niệm. Trong NGO 2.13, `RequireOwnership` của RPC cũ đã deprecated để ưu tiên `InvokePermission`.

Ví dụ thiết kế **không an toàn**:

~~~csharp
// Mẫu SAI về bảo mật, KHÔNG sử dụng trong game.
[Rpc(SendTo.Server, InvokePermission = RpcInvokePermission.Everyone)]
private void GiveMeCoinsRpc(int amount)
{
    coins.Value += amount; // Tin amount do client gửi.
}
~~~

Một hacker có thể gửi amount rất lớn, nhiều lần. Dù code chạy trên server và NetworkVariable chỉ server được ghi, **server đang làm theo lệnh tùy ý của client**.

### Chuyển quyền sở hữu có kiểm soát

Khi Player A vào một chiếc xe co-op, server có thể `ChangeOwnership(A)` sau khi kiểm xe trống và Player ở gần. Khi A rời xe, server `RemoveOwnership()`. Nếu B nhận quyền tiếp theo:

- Vô hiệu input/camera của A thông qua callbacks ownership.
- Bật input B sau khi `OnGainedOwnership` được xử lý.
- Bỏ qua packet cũ đã gửi khi A còn quyền; nếu cần, gắn **ownership epoch/generation** vào command.
- Server vẫn kiểm HP/fuel/ammo của xe từ nguồn tin cậy.

**Không tạo RPC cho mọi client gọi `ChangeOwnership(requestedClientId)` mà không kiểm.**

## 10. Server validation cho movement, combat và economy

### Movement

**Sai:** client gửi vị trí `Vector3(999,0,999)` và server áp ngay vào Transform authoritative.

**Đúng hướng:** client gửi intent theo tick (direction, jump), server kiểm dữ liệu hữu hạn/normalized, tốc độ, collision, physics và trạng thái nhân vật rồi mô phỏng. Sau đó server gửi authoritative snapshot để client reconcile predicted movement.

Nếu vì UX cho owner-authoritative movement, server phải có luật kiểm vị trí/tốc độ/quãng đường và các trường hợp teleport. Không dùng vị trí client chưa kiểm để xác thực nhặt vật phẩm có giá trị.

### Combat

Client request `Fire(direction, inputTick)`; server kiểm:

- Player còn sống và có quyền bắn.
- Server ammo, reload, fire rate và cooldown hợp lệ.
- Hướng aim trong giới hạn, không có NaN/Infinity.
- Server raycast/hitbox/layer/mask và team damage theo luật.
- Nếu có lag compensation, lịch sử state được server ghi, rewind có giới hạn theo tick/latency.
- Damage/HP, ammo được commit một lần; client chỉ render VFX dự đoán.

### Economy và inventory

| Client có thể gửi | Server cần tự lấy |
| --- | --- |
| `pickupId` | Reward, range, Taken, capacity. |
| `shopItemId` | Giá, quyền mua, tiền đủ, stock. |
| `recipeId` | Nguyên liệu, recipe rules, output. |
| `questId` | Completion state, event eligibility. |
| `weaponSlot` | Ownership/allowlist, reload/switch cooldown. |

**Không nhận `newBalance` từ client** rồi ghi vào server. Client chỉ gửi hành động cần xét.

## 11. Replay, race và giao dịch bền

### Một sequence không giải quyết mọi replay

`uint clientSequence` trong demo giúp bỏ request cũ/trùng đã thấy trong một phiên Player object. Nó không chống:

- Server restart hoặc reconnect tạo entity mới và reset sequence.
- Sequence wrap-around ở phiên rất dài.
- Cùng phần thưởng được phát qua **hai object/network events khác nhau**.
- Backend trả kết quả chậm, hai request cùng vượt qua kiểm tra “chưa nhận” trước khi commit.
- Client điều khiển host/server process.

Nếu có giao dịch online, dùng **idempotency key/unique event ID** gắn account, ví dụ khóa `(accountId,rewardEventId)`, kiểm unique và commit balance/ledger trong transaction phía server/database.

### Hai client tranh rương

Giả sử:

- A cách rương **1,5 m**, B cách **2,0 m**; collect radius **2,5 m**.
- `Taken=false`, cả hai gửi lệnh gần như cùng lúc.
- Server xử lý request A trước và đặt `Taken=true`.
- Request B được xử lý sau: kiểm `taken.Value` thấy true, từ chối.

Cả A/B đều đủ điều kiện về **khoảng cách**, nhưng chỉ **một reward** được phát trong mẫu xử lý đồng bộ. Không nên hứa thứ tự toàn cục giữa hai connections; nếu cần người thắng theo “ai bấm trước” phải định nghĩa luật server tick/lag compensation.

**Không đúng với backend async nếu chỉ làm:**

~~~text
if (!claimed) {
    await Database.SaveCoin();
    claimed = true;
}
~~~

Hai request có thể cùng đọc `claimed=false` trước `await`. Cần transaction atomic, unique constraint hoặc lock phù hợp, kiểm retry và rollback.

## 12. Prediction và reconciliation trong mạng có độ trễ

Giả sử RTT trung bình **120 ms** (con số minh họa). Nếu client phải đợi server xác nhận mới nhúc nhích hoặc phát mọi hiệu ứng, gameplay sẽ kém mượt. Nhưng nếu client cộng thật 5 Coins trước khi server đồng ý, nó có thể hiển thị thông tin sai hoặc dẫn đến bug logic.

| Nhóm hành vi | Client được làm trước? | Nguồn cuối cùng |
| --- | --- | --- |
| Nhấn nút, highlight rương, phát animation tay | Có. | Local presentation. |
| Di chuyển predicted theo input | Có, nếu có cơ chế reconcile. | Server state. |
| Bắn VFX/âm thanh trước khi hit confirm | Có, theo thiết kế. | Server hit/damage. |
| Cộng Coins bền, HP/leaderboard | **Không tự quyết.** | Server/backend. |
| Ẩn rương tạm có pending state | Có thể, nhưng phải revert nếu reject. | `Taken` của server. |

~~~text
t0:          A bấm E; UI báo “đang nhặt”
t0 + 60 ms:  Server nhận request, kiểm state/position
t0 + 120 ms: A thấy Coins/Taken authoritative; UI xác nhận
~~~

Đây là **timeline giả định**, chưa tính jitter, tick, buffering và server processing.

### Client thấy 2,3 m nhưng server thấy 2,7 m

Server dùng vị trí authoritative có thể từ chối dù client vừa tới gần rương. Các lựa chọn:

1. Client phản hồi “tiến lại gần” và retry theo policy.
2. Nếu game đòi tương tác nhanh, server có thể kiểm input tick và **rewind vị trí đã được server ghi** trong cửa sổ giới hạn.
3. Không tin `clientTimestamp` hay `claimedDistance` như bằng chứng.
4. Không tăng radius quá lớn chỉ để che latency; điều đó làm mất tính chặt của luật.

Với tick **30 Hz**, một tick khoảng **33,33 ms**; render **60 FPS** có budget lý thuyết **16,67 ms/frame**. **Tick và frame khác nhau**, và thời điểm input được nhận không nhất thiết trùng frame hiển thị.

## 13. Debug, đo lường và xử lý lỗi phổ biến

| Hiện tượng | Giả thuyết | Cách xác minh |
| --- | --- | --- |
| A không gọi được RPC | Không owner, chưa spawned, wrong prefab. | IsOwner, IsSpawned, OwnerClientId và permission. |
| A điều khiển Player B | Thiếu owner check hoặc tin ID payload. | SenderClientId + connection.PlayerObject. |
| Host chạy ổn, remote không | Host path thực thi local che lỗi. | Host + 2 remote clients, dedicated server. |
| Coins bị tự sửa | Owner-write hoặc RPC set balance không validate. | Server-write, audit mọi đường tăng currency. |
| Nhặt qua tường | Không server LOS hoặc position do client thao túng. | Server Physics.Linecast và movement authority. |
| Rương bị nhặt hai lần | Taken chỉ nằm ở client hoặc transaction DB không atomic. | State server, unique event/ledger. |
| Client mới thấy rương chưa nhặt | Chỉ gửi one-shot RPC, không snapshot. | NetworkVariable Taken khi OnNetworkSpawn. |
| Gửi ID cũ vẫn tạo thưởng | Không tra SpawnedObjects hoặc object tái tạo sai ID. | Kiểm IsSpawned, pickup state và stable ID. |
| Client bị reject do ping | Vị trí dự đoán khác server state. | Server tick, position history, RTT/jitter. |
| Reconnect làm mất Coins | Player object bị despawn, state không persisted. | Account mapping/ledger, load state khi join. |
| Ownership A→B còn nhận input A | Pending command chưa vô hiệu. | Ownership epoch/generation + OnLostOwnership. |
| Server CPU tăng khi bị spam | Chỉ rate limit per object. | Quota per-client/global, transport-level limits. |

### Telemetry an toàn

Ghi **request type, sender session ID tạm, pickup ID, reason code, server tick, RTT bucket** và số rejected requests. Không log access token, thông tin tài khoản cá nhân, payload bí mật hay mọi packet nguyên văn. Rate-limit logs để attacker không thể làm đầy ổ/console khi spam.

Dùng **Multiplayer Play Mode**, một hoặc nhiều Player Build, Network Simulator khi platform/package hỗ trợ để thử latency/packet loss; điều quan trọng nhất là **server runtime khác host-client local path**.

## 14. Ma trận kiểm thử authority và anti-abuse

| ID | Trường hợp | Kết quả cần chứng minh |
| --- | --- | --- |
| **M01** | Host + remote A nhặt rương gần. | Server cập nhật Coins và Taken; clients nhận đồng bộ. |
| **M02** | Dedicated server + A/B remote. | Không phụ thuộc logic chạy cùng host player. |
| **M03** | A cố gửi RPC trên Player của B. | Permission/identity guard từ chối. |
| **M04** | pickupNetworkId không tồn tại. | Server reject, không crash. |
| **M05** | Player cách 20 m, radius 2,5 m. | Không phát thưởng. |
| **M06** | Tường nằm ở obstacle layer. | Server linecast từ chối đúng policy. |
| **M07** | Client đổi local Coins thành 9999. | Server vẫn authoritative, không có quyền tăng thật. |
| **M08** | A và B gửi gần như đồng thời. | Chỉ một người được +5 Coins, Taken=true. |
| **M09** | Gửi lại cùng sequence. | Server từ chối trong phạm vi phiên demo. |
| **M10** | Spam 100 RPC/s. | Interval chặn credit; stress test per-connection quotas khi triển khai. |
| **M11** | RPC cũ sau reconnect. | Test epoch/replay policy production; **demo chưa đủ**. |
| **M12** | Pickup đã despawn. | ID cũ không còn target hợp lệ. |
| **M13** | Client C late join sau khi A nhặt. | Snapshot Taken=true và visual ẩn. |
| **M14** | Ownership chuyển A→B. | A mất input; B nhận quyền theo policy. |
| **M15** | Player đã chết/stun vẫn request. | Server gameplay state từ chối; **chưa có trong demo**. |
| **M16** | Rớt mạng sau khi nhận Coins. | Khi có ledger, account state được phục hồi chính xác. |
| **M17** | RTT 120 ms và jitter lớn. | UI pending/reconciliation đúng, không cấp thưởng giả. |
| **M18** | Android/PC Player Build. | Server validation hoạt động, đo bandwidth/RTT và CPU. |
| **M19** | Client owner-authoritative teleport. | Chỉ rõ lỗ hổng demo nếu server chưa validate position. |
| **M20** | Server restart sau transaction. | Unique event/ledger chặn duplicate trong production. |

Những test cần **movement authority, backend ledger hoặc rate limiter ngoài hai script** phải ghi **BLOCKED/NOT IMPLEMENTED**, không đánh dấu PASS chỉ vì code mẫu có kiểm khoảng cách và sequence. Khi test gian lận, chỉ thực hiện trên session/test server do nhóm sở hữu, không tấn công game người khác.

## 15. Bài thực hành: hai người tranh một vật phẩm

### Dữ kiện

Scene `SCN_NetPickup` trong Unity 6 có:

- Package **Netcode for GameObjects 2.13.x**, Unity Transport, NetworkManager.
- Player Prefab có `NetworkObject`, `PlayerCollectController`, Collider và movement do server mô phỏng/kiểm.
- Hai clients **A** và **B** với Player được server spawn đúng owner; ban đầu cả hai **Coins=0**.
- Một Pickup `PF_CoinPickup` có `NetworkObject` và `ServerPickupItem`, **server-owned**.
- `rewardCoins=5`; `collectDistance=2,5` world units; `obstacleLayers=0` ở test đầu.
- A cách Pickup **1,5 m**; B cách Pickup **2,0 m**; Pickup `Taken=false`.
- Có test phụ A ở **20 m**, test wall LOS, test simultaneous request và late join.
- Giả định độ trễ RTT **120 ms** để học phân biệt UI predicted với authoritative state.
- Hai script **chưa có** backend login, persistence/ledger, chống DDoS, server movement hoặc anti-cheat toàn diện.

### Yêu cầu thực hiện

1. Vẽ sơ đồ owner/authority của PlayerA, PlayerB và Pickup; xác định ai ghi Coins/Taken.
2. Cài và cấu hình NGO/Transport; đăng ký player/pickup prefabs; mở host + ít nhất một remote client.
3. Tạo Player A/B với ownership đúng và kiểm RPC owner-only.
4. Client A gọi `RequestCollect(pickupNetworkId)`; quan sát sender, owner, object ID và distance trên server.
5. Xác nhận **Coins A=5**, `Taken=true`, B nhìn thấy visual pickup bị ẩn.
6. Reset phiên; A và B cùng request. Xác nhận tổng Coins phát ra từ **một pickup không vượt 5**.
7. Reset; A đứng 20 m nhưng vẫn gửi ID: server phải reject.
8. Thử target ID giả, sequence lặp và tường/LOS.
9. Client thứ ba join sau khi rương đã Taken; xác nhận state snapshot.
10. Thử ping 120 ms: UI có thể phát animation chờ nhưng không tự cộng Coins authoritative.
11. Mô tả cách server kiểm input movement để biến `player.transform.position` thành nguồn đáng tin.
12. Thiết kế backend ledger với unique `(accountId, rewardEventId)` và transaction atomic cho reward có giá trị.
13. Thử dedicated server (nếu có) và ghi điều kiện khác giữa host vs remote.
14. Hoàn thành M01–M20 dưới dạng **PASS/FAIL/BLOCKED**, kèm build/device, sequence/cooldown logs đã loại thông tin nhạy cảm.

### Tự đối chiếu

- A/B đều ở trong phạm vi 2,5 m ban đầu; người thắng phụ thuộc server processing order/rules, **không phải đồng hồ local client**.
- Khi một request hợp lệ thành công, `Taken=true`. Request tới sau phải bị từ chối.
- Item chỉ thưởng 5 Coins; tổng phát mới từ item ấy **tối đa 5** trong server memory demo.
- Player ở 20 m phải bị từ chối nếu server giữ **vị trí đáng tin**.
- RPC sender identity không dựa vào số client tự kê khai trong packet.
- Late join đọc NetworkVariable hiện tại, không dựa vào những RPC xảy ra trước khi vào.
- Sequence của demo chỉ xử lý một phần replay trong session; **không thay transaction ledger**.
- Client có thể phản hồi UX nhanh, nhưng HP/Coins/score authoritative luôn do server.
- Host không phải trusted dedicated server khi người chơi có quyền sửa tiến trình máy host.

## 16. Checklist triển khai

- [ ] Ghi rõ topology và ai có simulation authority.
- [ ] Không nhầm `IsOwner` với quyền quyết định HP/Coins/damage.
- [ ] Không tin claimed IDs, position, hit result, amount hoặc timestamp từ client.
- [ ] RPC dùng `InvokePermission` đúng, sender được xác minh qua `RpcParams.Receive`.
- [ ] Kiểm connected player và đúng PlayerObject trước khi xử lý lệnh.
- [ ] NetworkVariable có quyền đọc/ghi phù hợp với dữ liệu.
- [ ] Server xác minh gameplay state, target existence, range, LOS, cooldown.
- [ ] Player position dùng để xét tương tác đã được server mô phỏng/validate.
- [ ] Có chống replay, sequence/epoch và server-side rate quotas.
- [ ] Có transaction id/ledger bền cho reward và giao dịch giá trị.
- [ ] Server ownership transfer có điều kiện, xử lý stale commands sau đổi owner.
- [ ] Client prediction được reconcile khi server reject.
- [ ] Late join và reconnect có authoritative state snapshot.
- [ ] Có test hai clients tranh rương và server/host khác nhau.
- [ ] Logs, metrics và rate limits không tạo thêm lỗ hổng dữ liệu/CPU.
- [ ] Không coi hai script này là hệ chống gian lận production hoàn chỉnh.

## 17. Kết luận và tài liệu tham khảo

Trong game multiplayer, **authority là quyền quyết định kết quả**, **ownership là quan hệ giữa client và NetworkObject**, còn **permissions quyết định ai được gọi RPC/ghi state nào**. Với client–server, client chỉ gửi **intent**; server kiểm **sender, ownership, luật gameplay, khoảng cách, tần suất, trạng thái và idempotency** trước khi cập nhật trạng thái cho mọi người. Game tốt cần cả **prediction để cảm giác điều khiển mượt** lẫn **server/backend có thẩm quyền để bảo vệ tính công bằng và tiến trình**.

**Tài liệu Unity chính thức, Netcode for GameObjects 2.13:**

1. [Ownership](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/terms-concepts/ownership.html): Authority/ownership và khác biệt topology.
2. [NetworkObject ownership](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/components/core/networkobject-ownership.html): SpawnWithOwnership, ChangeOwnership, RemoveOwnership.
3. [NetworkBehaviour ownership](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/components/core/networkbehaviour-ownership.html): IsOwner/HasAuthority và callbacks.
4. [RPC](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/advanced-topics/message-system/rpc.html): SendTo, InvokePermission, RpcParams và SenderClientId.
5. [ServerRpcAttribute API](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.ServerRpcAttribute.html): Chuyển từ ServerRpc cũ sang Rpc mới.
6. [NetworkVariables](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/basics/networkvariable.html): Server/Owner permissions, late join state.
7. [NetworkSpawnManager](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkSpawnManager.html): SpawnedObjects lookup.
8. [NetworkClient](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkClient.html): PlayerObject và ClientId.
9. [NetworkBehaviour API](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkBehaviour.html): IsSpawned, OwnerClientId, HasAuthority.
10. [NetworkVariableReadPermission](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkVariableReadPermission.html): Quyền đọc state.
11. [Unity Multiplayer — authority và ownership](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/ownership/): Tổng quan các topology.

> **Phạm vi:** hai script minh họa server-authoritative nhặt vật phẩm trong **NGO 2.13 client–server**. Chưa có implementation server movement, authentication backend, persistent ledger hay giới hạn tấn công mạng toàn diện. Code chưa được biên dịch hoặc chạy Player ở bước tạo bài; những bảo đảm về khoảng cách chỉ đúng nếu vị trí server đáng tin. Content QA chuyên môn sâu thuộc STEP 6.
