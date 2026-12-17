# Giới hạn dữ liệu tin từ client và bảo vệ thông tin kết nối trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, việc phát triển và phát hành trò chơi không chỉ gồm tổ chức scene, GameObject, prefab và hành vi C# với `MonoBehaviour`, mà còn phải tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đánh giá hiệu năng trên thiết bị đích. Với **trò chơi nhiều người**, một máy client do người chơi kiểm soát có thể gửi yêu cầu sai, dữ liệu cũ, gói lặp hoặc thông tin cố tình giả mạo. Vì thế, **một gói tin gửi thành công không đồng nghĩa nội dung của nó đáng tin**.

Bài thuộc chương **Trò chơi nhiều người**, tập trung vào hai vấn đề gắn chặt nhau:

1. **Giới hạn dữ liệu tin từ client:** server nên tin điều gì, phải tự kiểm tra điều gì và khi nào cần từ chối hoặc điều chỉnh một yêu cầu?
2. **Bảo vệ thông tin kết nối:** session ticket, token, join code, địa chỉ mạng, metadata thiết bị và dữ liệu chẩn đoán phải được thu, lưu, truyền và xóa ra sao?

Sau bài, bạn có thể:

- Xác định **ranh giới tin cậy** giữa client, server/host, relay và backend.
- Phân biệt **xác thực danh tính**, **phân quyền hành động**, **kiểm tra tính hợp lệ gameplay** và **mã hóa kết nối**.
- Thiết kế giao thức **client gửi ý định**, server quyết định kết quả cuối.
- Kiểm soát **owner, sender ID, tốc độ, vị trí, thời gian, độ dài payload, sequence và replay**.
- Xây ví dụ Unity Netcode for GameObjects (NGO) về **yêu cầu nhặt vật phẩm được kiểm tra hoàn toàn trên server**.
- Phân loại và xử lý thông tin nhạy cảm như **access token, Relay allocation data, join code, địa chỉ IP, log mạng**.
- Thiết kế phản hồi khi bị ngắt kết nối, reconnect hoặc host chuyển vai trò mà không trao quyền sai.
- Lập bài kiểm thử trong môi trường QA với số liệu tải, độ trễ và bảo mật.

## 1. Vì sao server không thể tin mọi thứ do client gửi?

Một client hợp lệ có thể gửi dữ liệu sai **không nhất thiết vì gian lận**: mạng có thể mất gói, đồng hồ lệch, bản build cũ có serializer khác, hoặc người chơi vừa chuyển scene. Tuy nhiên, một người dùng có thể chỉnh sửa game client, gọi RPC ngoài UI thông thường, gửi thông điệp lặp và cố yêu cầu những thao tác mình không có quyền.

Hãy phân loại dữ liệu thành **ý định** và **kết quả**:

| Client có thể gửi dưới dạng yêu cầu | Không nên tin như kết quả cuối |
| --- | --- |
| “Tôi muốn di chuyển theo hướng này ở tick X” | “Vị trí của tôi đã là (999, 0, 999)” |
| “Tôi bấm bắn với input Y” | “Đạn chắc chắn trúng đối thủ B, trừ 100 HP” |
| “Tôi muốn nhặt vật phẩm có network reference Z” | “Tôi đã nhặt vật phẩm Z, cộng 500 vàng” |
| “Tôi muốn tương tác với cánh cửa D” | “Cửa D đã mở và tôi đã hoàn thành nhiệm vụ” |
| “Tôi yêu cầu dùng kỹ năng K” | “Cooldown đã xong, mana đủ và mục tiêu đã chết” |
| “Tôi xin tham gia phòng R” | “Tôi là host/admin và được toàn quyền điều khiển phòng R” |

**Nguyên tắc:** client cung cấp **input, yêu cầu và dữ liệu hỗ trợ**; nguồn có thẩm quyền quyết định **state hợp lệ** dựa trên quy tắc và bằng chứng mà nó sở hữu.

Điều này đặc biệt quan trọng với **health, inventory, vật phẩm giao dịch, điểm xếp hạng, kết quả trận, quyền mở nội dung và lưu tiến trình**. VFX cục bộ, camera shake hoặc hiệu ứng UI có thể do client tự quyết định vì chúng thường không làm thay đổi sự thật gameplay.

### Server-authoritative không tự động an toàn

Dù dùng dedicated server, nếu server có RPC `AddGoldServerRpc(1000000)` và không kiểm tra gì, client vẫn có thể khai thác. **Authority là nơi quyết định**, còn **validation là logic bảo vệ quyết định đó**.

## 2. Vẽ bản đồ ranh giới tin cậy trước khi viết RPC

```mermaid
flowchart TD
    A["Client Unity do người chơi kiểm soát"] -->|"Input / request không đáng tin"| B["Cổng kết nối / Transport"]
    B --> C["Authentication + session validation"]
    C --> D["Server-authoritative gameplay"]
    D -->|"Kết quả được phép công bố"| A
    D --> E["Persistence / inventory / ranking backend"]
    F["Relay / kết nối trung chuyển"] --> B
    G["Admin console / secret store"] --> E
```

Sơ đồ là **mô hình trách nhiệm**, không phải yêu cầu hệ nào cũng có đủ các service hoặc chạy qua đúng thứ tự trên. Một trận listen host có thể chạy server gameplay ngay trong máy của người chơi làm host. Khi đó host **không có cùng mức tin cậy** như dedicated server do đội ngũ vận hành.

| Thành phần | Có thể chịu trách nhiệm | Không được suy ra |
| --- | --- | --- |
| **Client** | Thu input, dự đoán hình ảnh, hiển thị UI | Client được quyền xác nhận inventory/điểm |
| **Listen host** | Chạy simulation của phòng co-op | Host player là nguồn đáng tin tương đương backend |
| **Dedicated server** | Chạy authoritative gameplay, xác thực request | Có server là đã chống cheat |
| **Relay** | Chuyển gói hoặc hỗ trợ đường mạng | Relay là gameplay authority hoặc tự xác thực mọi RPC |
| **Lobby/Matchmaking** | Tìm phòng, ghép trận, cung cấp thông tin join | Người có lobby ID được phép thực hiện mọi action trong trận |
| **Backend tài khoản** | Xác thực phiên, quyền người dùng, trạng thái lâu dài | Dữ liệu từ client tự động hợp lệ sau khi login |
| **Admin/service credentials** | Thao tác vận hành đặc quyền | Được phép nhúng trong Unity Player build |

### Ba lớp kiểm tra không thay thế nhau

1. **Authentication:** đây là kết nối/phiên của ai, vé tham gia có còn hợp lệ không?
2. **Authorization:** tài khoản/connection này có quyền điều khiển object hoặc thực hiện action đó không?
3. **Game-state validation:** theo trạng thái server hiện tại, action có hợp lệ về khoảng cách, cooldown, tài nguyên, tick và điều kiện nhiệm vụ không?

Một client có thể đăng nhập thành công nhưng **không sở hữu** object được yêu cầu, hoặc sở hữu object nhưng **không đủ mana**. Cần kiểm tra cả ba.

## 3. Xây hợp đồng dữ liệu giữa client và server

Hợp đồng RPC tốt nên có **ít trường, ý nghĩa rõ, giới hạn kích thước và điều kiện kiểm tra**.

Ví dụ yêu cầu nhặt vật phẩm:

```text
Client → Server:
  RequestPickup(pickupNetworkReference)

Server tự xác định:
  senderClientId từ metadata kết nối
  playerNetworkObject của sender
  vị trí player theo trạng thái server
  vật phẩm có tồn tại, đang spawned và còn nhặt được?
  player có đủ gần và được phép tương tác?
  inventory có chỗ không?
  request có vượt rate limit không?

Server → Client:
  trạng thái authoritative của vật phẩm/inventory
  hoặc phản hồi lỗi có giới hạn nếu thiết kế cần
```

Không cần client gửi `playerPosition`, `itemPrice`, `ownerClientId` hay `rewardAmount` nếu server đã có dữ liệu đúng của chúng. **Ít trường tự khai báo đồng nghĩa ít giả định phải tin**.

### Bảng kiểm tra một message

| Trường | Nguồn | Kiểm tra cần có |
| --- | --- | --- |
| `senderClientId` | Network stack của server | Liên kết tới kết nối còn active, không lấy từ payload |
| `sessionId`/ticket | Cơ chế session được backend xác nhận | Expiry, audience, match ID, khả năng replay |
| `networkObjectRef` | Client chọn đối tượng mục tiêu | Object tồn tại, đúng loại, đúng scene và trạng thái |
| `actionCode` | Client lựa chọn hành động | Thuộc allowlist, được phép trong state hiện tại |
| `requestedDirection` | Input do client gửi | Finite values, độ dài hợp lý, giới hạn tốc độ |
| `clientTick` | Metadata để sắp xếp input | Cửa sổ tick hợp lý, sequence, không tin làm thời gian server |
| `amount` | Chỉ khi protocol cần | Range, units, quyền; nhiều trường hợp server tự tính |
| `payloadLength` | Tầng transport/serializer | Không vượt trần theo message type |
| `text` | Chat/nickname nếu game có | Length, encoding, moderation/escaping và rate limits |

**Không dùng một RPC chung** kiểu `ExecuteAction(string name, byte[] arbitraryData)` cho mọi thao tác nếu có thể định nghĩa các action rõ kiểu dữ liệu và quyền. Giao thức quá linh hoạt thường khó kiểm soát parsing, compatibility và các ranh giới bảo mật.

## 4. Pipeline xử lý một yêu cầu nhạy cảm

Một request liên quan state có giá trị nên đi qua các bước sau:

```mermaid
flowchart TD
    A["Nhận request"] --> B{"Connection và session còn hợp lệ?"}
    B -->|"Không"| X["Từ chối có giới hạn"]
    B -->|"Có"| C{"Type, size, rate và sequence hợp lệ?"}
    C -->|"Không"| X
    C -->|"Có"| D{"Sender có quyền với action/object?"}
    D -->|"Không"| X
    D -->|"Có"| E{"Gameplay state cho phép?"}
    E -->|"Không"| X
    E -->|"Có"| F["Commit thay đổi tại authority"]
    F --> G["Replicate state, ghi audit event tối thiểu"]
```

Một số tầng (chẳng hạn kích thước gói) cần kiểm tra **trước khi deserialize hay cấp phát bộ nhớ lớn**. Đừng hiểu sơ đồ là mọi kiểm tra phải xảy ra sau khi Unity đã tạo xong một mảng từ payload.

### Kiểm tra sai khác với từ chối vô điều kiện

Các gói cũ/trùng có thể xuất hiện do latency, packet loss hoặc reconnect. Server có thể:

- **Bỏ qua** input quá cũ nhưng không coi là cheat ngay.
- **Từ chối** message không có quyền hoặc vượt giới hạn.
- **Phục hồi đồng bộ** nếu client thiếu authoritative snapshot.
- **Ngắt kết nối** khi có dấu hiệu abuse nghiêm trọng hoặc lặp lại, theo chính sách chống false positive.

Không tiết lộ tất cả quy tắc nội bộ qua lỗi trả về: một thông báo cho client như `ACTION_NOT_ALLOWED` có thể đủ, còn nguyên nhân chi tiết được ghi ở server với dữ liệu đã tối thiểu hóa.

## 5. Mã Unity C#: server tự kiểm tra yêu cầu nhặt vật phẩm

Ví dụ sử dụng **Netcode for GameObjects (NGO)** với kiểu `[ServerRpc]` và `ServerRpcParams` truyền thống, trên các phiên bản NGO còn hỗ trợ API này. Các phiên bản NGO hiện đại có cơ chế RPC thống nhất như `[Rpc(SendTo.Server)]`; khi áp dụng cần **đối chiếu chính xác API/package của dự án**, không trộn hai kiểu annotation trong cùng ví dụ mà chưa điều chỉnh.

### Thiết lập scene

- Có `NetworkManager` và transport được cấu hình cho bản thử.
- Player prefab có `NetworkObject` và `ServerInventory`.
- Pickup prefab có `NetworkObject` và `ServerCollectible`.
- Một network object giữ `PickupRequestGateway` tồn tại trên server và client.
- Client chỉ gọi `RequestPickup` khi bấm tương tác. Server vẫn không tin client đã ở đủ gần.
- Các cấu hình authentication, connection approval và chính sách session được triển khai **riêng** ở tầng kết nối trước khi vào gameplay.

Tạo `ServerInventory.cs`:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class ServerInventory : NetworkBehaviour
{
    [SerializeField, Min(1)]
    private int maxItems = 99;

    // Server được ghi; chỉ owner đọc giá trị đồng bộ.
    private readonly NetworkVariable<int> itemCount =
        new NetworkVariable<int>(
            0,
            NetworkVariableReadPermission.Owner,
            NetworkVariableWritePermission.Server);

    public int Count => itemCount.Value;

    public bool ServerTryGrantOne()
    {
        if (!IsServer || itemCount.Value >= maxItems)
            return false;

        itemCount.Value++;
        return true;
    }
}
```

Tạo `ServerCollectible.cs`:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class ServerCollectible : NetworkBehaviour
{
    private readonly NetworkVariable<bool> available =
        new NetworkVariable<bool>(
            true,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public bool ServerTryCollect(ServerInventory inventory)
    {
        if (!IsServer || inventory == null ||
            !available.Value)
            return false;

        // Không có await/chuyển thread ở giữa:
        // thực hiện cùng một callback phía server.
        if (!inventory.ServerTryGrantOne())
            return false;

        available.Value = false;
        return true;
    }
}
```

Tạo `PickupRequestGateway.cs`:

```csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class PickupRequestGateway : NetworkBehaviour
{
    [SerializeField, Min(0.1f)]
    private float allowedPickupRadius = 2.5f;

    [SerializeField, Min(0.01f)]
    private float minSecondsBetweenRequests = 0.125f;

    // Chỉ sử dụng trên server main thread.
    // Không phải bộ lọc DDoS ở tầng mạng.
    private readonly Dictionary<ulong, double>
        lastRequestAt = new Dictionary<ulong, double>();

    public override void OnNetworkSpawn()
    {
        if (IsServer && NetworkManager != null)
        {
            NetworkManager.OnClientDisconnectCallback +=
                ForgetDisconnectedClient;
        }
    }

    public override void OnNetworkDespawn()
    {
        if (NetworkManager != null)
        {
            NetworkManager.OnClientDisconnectCallback -=
                ForgetDisconnectedClient;
        }

        lastRequestAt.Clear();
    }

    private void ForgetDisconnectedClient(ulong clientId)
    {
        lastRequestAt.Remove(clientId);
    }

    // Gọi từ UI/input của client đang kết nối.
    public void RequestPickup(NetworkObject pickup)
    {
        if (!IsClient || pickup == null ||
            !pickup.IsSpawned)
            return;

        RequestPickupServerRpc(
            new NetworkObjectReference(pickup));
    }

    // Chấp nhận lời gọi từ client không sở hữu Gateway.
    // Bù lại server BẮT BUỘC xác thực sender/action.
    [ServerRpc(RequireOwnership = false)]
    private void RequestPickupServerRpc(
        NetworkObjectReference pickupReference,
        ServerRpcParams rpcParams = default)
    {
        if (!IsServer || NetworkManager == null)
            return;

        // ID do NGO cung cấp ở phía nhận request,
        // KHÔNG phải trường do client tự khai báo.
        ulong sender =
            rpcParams.Receive.SenderClientId;

        if (!NetworkManager.ConnectedClients.TryGetValue(
                sender, out NetworkClient client))
            return;

        NetworkObject player = client.PlayerObject;

        if (player == null || !player.IsSpawned ||
            player.OwnerClientId != sender)
            return;

        // Rate limit cả request vô hiệu sau khi
        // đã xác nhận connection của sender.
        double now = Time.realtimeSinceStartupAsDouble;

        if (lastRequestAt.TryGetValue(
                sender, out double lastTime) &&
            now - lastTime < minSecondsBetweenRequests)
            return;

        lastRequestAt[sender] = now;

        // Network reference từ client là một LỰA CHỌN,
        // không phải bằng chứng target hợp lệ.
        if (!pickupReference.TryGet(
                out NetworkObject pickup) ||
            pickup == null || !pickup.IsSpawned)
            return;

        ServerCollectible collectible =
            pickup.GetComponent<ServerCollectible>();

        ServerInventory inventory =
            player.GetComponent<ServerInventory>();

        if (collectible == null || inventory == null)
            return;

        // Phải dùng state vị trí mà SERVER tin cậy.
        Vector3 delta =
            player.transform.position -
            pickup.transform.position;

        float radiusSquared =
            allowedPickupRadius * allowedPickupRadius;

        if (delta.sqrMagnitude > radiusSquared)
            return;

        // Server quyết định availability, inventory
        // và kết quả cuối. Client không gửi số vàng.
        collectible.ServerTryCollect(inventory);
    }
}
```

### Vì sao cách này giới hạn dữ liệu tin từ client?

1. Request chỉ mang **tham chiếu vật phẩm**, không mang lượng phần thưởng hay tọa độ “đã chứng minh”.
2. Server lấy **sender ID từ metadata của RPC**.
3. Server kiểm tra sender có player object còn spawned và đúng owner.
4. Server áp một giới hạn tốc độ để hạn chế spam ở **tầng gameplay**.
5. Server kiểm tra target là **ServerCollectible hợp lệ**, vẫn tồn tại trong network world.
6. Server dùng **vị trí server tin cậy** để kiểm tra bán kính.
7. Server cập nhật inventory và trạng thái vật phẩm, rồi NGO đồng bộ network variables theo chính sách đọc/ghi.

**Điều kiện quan trọng:** nếu server chấp nhận vị trí player do client tự đặt tùy ý, bước kiểm tra khoảng cách không còn nhiều ý nghĩa. Phải có **movement validation/server-authoritative movement** hoặc cơ chế đối chiếu vị trí phù hợp mô hình gameplay.

### Các giới hạn của mẫu

- `RequireOwnership = false` chỉ phù hợp vì đây là **gateway được gọi bởi nhiều client**, sau đó server tự kiểm tra sender/permission. Không mở tùy tiện cho mọi RPC.
- Kiểm tra `player.OwnerClientId` không đồng nghĩa đã kiểm tra mọi quyền: sản phẩm thật còn cần xác thực trận/phòng, state player, trạng thái stun/dead, line of sight, team/quest, giới hạn vật phẩm và quy tắc tương tác.
- `minSecondsBetweenRequests=0.125` tạo khoảng cách tối thiểu giữa các lần xử lý cho mỗi connection, tương đương khoảng **8 request/giây** trong điều kiện lý tưởng. Đây là **chính sách bài lab**, không phải rate limit tối ưu chung.
- Dictionary được xóa theo sự kiện disconnect, nhưng sản phẩm thật có thể cần kết hợp **quota theo session/account/transport** và thời gian hết hạn.
- Code không xác thực session ticket ở thời điểm join; đó là việc ở **tầng connection approval/back-end**. Một ClientId hợp lệ từ NGO không tự chứng minh một người có quyền vào trận ranked.
- Việc nhặt đồ ở đây tăng **một đơn vị đếm** để dễ hiểu. Game thực cần item definition từ dữ liệu server, inventory transaction, anti-duplication và persistence.
- `NetworkVariable<bool>` không tự bảo vệ khỏi mọi cạnh tranh nếu hệ khác thay inventory bằng async backend calls; khi đó cần transaction/idempotency/locking phù hợp.
- Không dùng sample này như hệ bảo vệ **network flood**: request lớn/mất kiểm soát cần kiểm tra từ tầng transport, serializer, ingress và edge.

**Tách gameplay correctness và security:** code ví dụ có thể an toàn hơn trước client giả dữ liệu, nhưng chưa thay thế được authentication, encryption, monitoring hay kiểm thử penetration có phạm vi cho phép.

## 6. Xác thực kết nối: connection ID không phải danh tính

Một kết nối đến được `NetworkManager` không có nghĩa client đó có quyền tham gia một trận hoặc sở hữu một nhân vật cụ thể. Server cần cơ chế ràng buộc **người dùng đã xác thực** với **phiên trận cụ thể**.

### Một luồng được thiết kế cẩn thận

```text
1. Client đăng nhập/được cấp session bằng kênh backend an toàn.
2. Backend cho phép tham gia match M theo policy.
3. Client nhận ticket NGẮN HẠN, scope match M.
4. Client kết nối transport + gửi bằng chứng phiên theo giao thức.
5. Server kiểm tra chữ ký/hiệu lực ticket hoặc hỏi backend tin cậy.
6. Server gắn principal/account ID nội bộ với connection ID.
7. Server cấp player object/roles chỉ sau khi được chấp nhận.
8. Khi disconnect/reconnect, ticket/epoch/connection binding được kiểm tra lại.
```

**Không đưa access token dài hạn, refresh token hoặc admin secret vào payload mà transport chưa được bảo vệ thích hợp.** Nếu sử dụng cơ chế connection approval của NGO, phải hiểu giới hạn payload, cấu hình bảo mật transport và khả năng kiểm tra bất đồng bộ của phiên bản NGO đang dùng; **approval callback không tự tạo ra mã hóa hoặc một hệ xác thực**.

### Thông tin cần giới hạn trong ticket

| Thuộc tính | Mục đích |
| --- | --- |
| `audience` | Ticket chỉ dùng cho đúng service/game |
| `matchId` | Chỉ cho tham gia một trận/phòng đã được cấp |
| `expiresAt` | Giảm thời gian có thể bị lạm dụng nếu lộ |
| `issuedAt`/`notBefore` | Kiểm tra thời điểm với clock-skew policy |
| `sessionNonce`/`ticketId` | Hỗ trợ kiểm tra replay, một lần sử dụng nếu cần |
| `role` | Player/spectator theo quyền được backend cấp |
| `principalId` | Danh tính nội bộ do backend xác thực |
| `signature` hoặc đối chiếu backend | Tránh tự sửa payload rồi được chấp nhận |

**Một ticket chỉ có Base64/JSON không phải là ticket an toàn.** Server cần xác thực chữ ký/MAC qua khóa bảo vệ ở phía server hoặc kiểm tra trạng thái ticket với backend. Không đặt **khóa ký** trong Unity client build.

### Session rebind sau reconnect

Khi người chơi reconnect:

- Không tin một trường `ownerClientId` do client tự gửi.
- Kiểm tra principal/session còn quyền với match và slot cũ.
- Vô hiệu hóa hoặc hết hạn quyền của connection cũ theo quy tắc.
- Chỉ sau khi xác thực mới chuyển quyền điều khiển player object.
- Có cửa sổ reconnect hữu hạn; tránh giữ slot vô thời hạn.

**ClientId của framework là định danh kết nối**, không phải ID tài khoản bền vững. Nó có thể thay đổi sau reconnect và không nên được lưu như account identity.

## 7. Phân quyền mỗi hành động: ownership chỉ là một điều kiện

Trong NGO và nhiều networking frameworks, `NetworkObject.OwnerClientId` biểu thị ownership của network object trong context tương ứng. Nó có thể được dùng để giới hạn loại RPC hoặc quyền điều khiển, nhưng **không đủ để chứng minh action hợp lệ**.

Ví dụ client sở hữu một player object có thể:

- Gửi **input** để di chuyển.
- Yêu cầu dùng item/kỹ năng của chính nhân vật.
- Yêu cầu tương tác với vật thể gần.

Nhưng không vì thế mà client được:

- Ghi health của đối thủ.
- Tự sửa inventory/currency.
- Spawn boss hoặc thay scene cho mọi người.
- Gửi admin/server debug commands.
- Chọn lại vai trò host hoặc game master không có xác thực.
- Đọc thông tin bí mật của người chơi khác chỉ vì network packet đến máy họ.

### Bảng quyền ứng dụng

| Action | Ai được yêu cầu? | Quyền server cần kiểm tra |
| --- | --- | --- |
| Move player | Owner đang sống trong trận | Input đúng tick, speed, movement state |
| Shoot | Player có vũ khí | Cooldown, ammo, state, target rules |
| Pickup | Player hợp lệ gần vật phẩm | Khoảng cách, available, inventory capacity |
| Drop item | Player có item | Ownership, item quantity, duplication policy |
| Change team | Theo phase hoặc lobby role | Match rule và quota đội |
| Start match | Host role/lobby owner được backend công nhận | Session phase và quyền thật |
| Kick player | Moderator/admin được ủy quyền | Authorization, audit và lý do |
| Update rank | Server/backend tin cậy | Kết quả trận được kiểm chứng |

Các quyền có thể thay đổi khi người chơi bị stun, chết, rời phòng hoặc chuyển spectator. Vì thế, **authorization phải kiểm tra theo state hiện tại**, không chỉ lúc join.

## 8. Chống yêu cầu cũ, lặp và phát lại ngoài thời điểm

Độ trễ, packet loss và retry khiến thông điệp có thể đến khác thứ tự. Với một số hành động, **replay** một request hợp lệ có thể gây nhân đôi vật phẩm hoặc thanh toán.

### Sequence, tick và idempotency

- **Sequence number:** phân biệt thứ tự input trong một stream/session. Server cần xử lý rollover/reconnect theo protocol.
- **Client tick:** gắn input với bước mô phỏng. Là dữ liệu tham khảo, **không phải đồng hồ đáng tin**.
- **Server tick:** mốc authority dùng để giới hạn thời điểm action có thể được xử lý.
- **Idempotency key:** cùng một giao dịch gửi lại **không tạo kết quả lần hai**.
- **Session epoch/generation:** tách request của phiên trước và sau reconnect/migration.

### Ví dụ giao dịch inventory

```text
Request:
  useItem(itemId, actionId=REQ-123, clientTick=500)

Server:
  - xác thực owner và session;
  - kiểm tra actionId chưa commit;
  - kiểm tra item/tình trạng/cooldown;
  - commit đúng một lần;
  - lưu kết quả của actionId trong cửa sổ phù hợp;
  - retry cùng actionId trả lại kết quả cũ thay vì trừ thêm item.
```

Không dùng `Time.time` do client tự gửi làm chứng cứ “tôi đã chờ đủ 30 giây cooldown”. Server nên giữ mốc thời gian/tick authoritative hoặc kiểm tra cửa sổ hợp lệ dựa trên state do server quản lý.

### Reconciliation không phải quyền sửa lịch sử

Các game realtime có thể sử dụng client prediction, lag compensation và rewind để xác định hit trong điều kiện mạng. Nếu cho client khai báo một tick cũ không giới hạn, người dùng có thể lợi dụng việc “quay ngược thời gian”. Cần:

1. **Giới hạn rewind window** theo latency policy và tick rate.
2. Kiểm tra server vẫn giữ state lịch sử được phép.
3. Kiểm tra input sequence/cooldown hợp lệ.
4. Không cho client tự chọn kết quả hit.
5. Đo false negatives/positives cho player ping cao.

Độ rộng cửa sổ là **đánh đổi fairness/latency**, không phải một con số chung áp dụng cho mọi game.

## 9. Giới hạn kích thước, cấu trúc và tốc độ thông điệp

Một RPC có thể hợp lệ về cú pháp nhưng vẫn gây tốn CPU/bộ nhớ nếu cho phép mảng cực dài, chuỗi không giới hạn hoặc quá nhiều lần gọi mỗi giây.

### Giới hạn theo nhiều tầng

| Tầng | Ví dụ giới hạn | Mục đích |
| --- | --- | --- |
| **Ingress/transport** | Kích thước datagram/packet và connection quotas theo API | Chặn flood/overlarge payload trước các bước tốn kém |
| **Serializer** | Max array length, string length, depth, type allowlist | Tránh cấp phát hoặc parse vô hạn |
| **RPC layer** | Max requests/giây theo message type và sender | Bảo vệ workload gameplay |
| **Gameplay state** | Cooldown, số item, khoảng cách, phase | Đảm bảo luật chơi |
| **Session/backend** | Quota join/reconnect/ticket/lobby | Tránh abuse qua các kết nối |
| **Monitoring** | Counters, histogram, alert thresholds | Phát hiện tải bất thường và false positives |

**Giới hạn ở gameplay sau deserialize không chặn được toàn bộ chi phí trước đó.** Để chống flood/DoS ở quy mô thật còn cần nhà cung cấp hạ tầng, reverse proxy/edge protection, network quotas và khả năng scale.

### Các lỗi dữ liệu phải kiểm tra

- `NaN`, `+Infinity`, `-Infinity` ở các giá trị float mà game dùng cho vị trí/hướng/tốc độ.
- Số âm khi protocol chỉ cho giá trị không âm.
- Số lượng vật phẩm vượt sức chứa.
- ID không thuộc match hiện tại.
- Mảng quá dài hoặc có entries trùng.
- Tên dài quá giới hạn, ký tự điều khiển không hợp lệ, encoding lỗi.
- Enum không thuộc allowlist, version schema chưa hỗ trợ.
- Chênh lệch giữa declared length và payload thực; định dạng nén có output lớn bất thường.
- Tham chiếu NetworkObject đã despawn hoặc instance không còn quyền.

### Ví dụ input vector

Nếu client gửi một hướng di chuyển `float2(x,y)`:

- Từ chối vector không hữu hạn (`float.IsNaN`, `float.IsInfinity`).
- Kiểm tra hoặc chuẩn hóa độ dài theo luật game.
- Server áp tốc độ/acceleration và collision từ authoritative state.
- Không lấy khoảng cách di chuyển cuối cùng do client tự tuyên bố.

Một player có thể có ping cao hoặc jitter; **không gọi mọi sai lệch dự đoán là cheat**. Cần ghi nhận server correction và xác minh quy tắc, giảm false positives.

## 10. Rate limiting phải gắn với mục đích của hành động

Một limit duy nhất cho mọi RPC thường thiếu chính xác:

- Input movement có thể đến theo network tick.
- Chat chỉ cần một số tin/giây và yêu cầu moderation.
- Pickup có thể thử vài lần/giây.
- Purchase/claim reward cần chống lặp và idempotency.
- Join/reconnect là loại thao tác tốn tài nguyên hạ tầng.

### Token bucket và fixed interval

Đối với lời gọi nhặt vật phẩm, ví dụ code dùng khoảng cách tối thiểu `0,125 s` giữa requests cho mỗi sender. Nó đơn giản nhưng không linh hoạt với một burst hợp lệ.

Một **token bucket** có thể mô tả chính sách: người chơi có `capacity=4` tokens; refill `2 tokens/giây`; mỗi lần pickup tốn 1 token. Điều này cho phép burst nhỏ nhưng hạn chế nhịp dài hạn.

\[
tokens_{\text{new}}=\min(capacity,\ tokens_{\text{old}}+
rate\times\Delta t)
\]

Sau đó:

\[
\text{Nếu } tokens\ge cost,\quad tokens\leftarrow tokens-cost
\]

Dùng **thời gian phía server** để refill, không dùng timestamp do client gửi. Hạn mức phải đo trên gameplay thực; đừng cấu hình quá thấp khiến một người chơi ping cao hoặc có packet retry bị khóa tương tác chính đáng.

### Cần kiểm soát việc lưu state hạn mức

Nếu có map `sender → bucket`:

- Xóa khi disconnect/hết phiên.
- Tách quota theo user/session nếu client liên tục reconnect.
- Không giữ key vô hạn từ request không hợp lệ.
- Không dùng IP đơn lẻ làm identity: NAT khiến nhiều người dùng chung IP.
- Rate limiting ở tầng application không thay thế protection trước game server.

## 11. Bảo vệ token, join code và thông tin kết nối

**Thông tin kết nối không chỉ là địa chỉ IP.** Những trường dưới đây có mục đích và mức độ nhạy cảm khác nhau:

| Thông tin | Ví dụ | Chính sách nên cân nhắc |
| --- | --- | --- |
| **Access token** | Token cấp quyền API/phiên | Không log; lifetime ngắn; bảo vệ trong truyền/lưu |
| **Refresh token** | Gia hạn phiên đăng nhập | Không đưa vào gameplay RPC/log/crash report; lưu theo SDK/platform được duyệt |
| **Match ticket** | Vé tham gia trận, có expiry/scope | Không dùng lại vô hạn; không coi là ID công khai |
| **Relay allocation/join data** | Thông tin kết nối tới relay | Có thể đóng vai trò “quyền tham gia”; xử lý như dữ liệu nhạy cảm theo dịch vụ |
| **Lobby join code** | Mã người chơi nhập để vào phòng | Có thể chia sẻ có chủ đích, nhưng không log công khai nếu cho phép người khác join |
| **IP/port** | Địa chỉ endpoint | Hạn chế hiển thị/công khai và retention theo mục đích |
| **ClientId/NetworkObjectId** | ID trong phiên networking | Không thay thế identity hoặc authentication |
| **Session ID/correlation ID** | ID ngẫu nhiên cho chẩn đoán | Không dùng làm secret; không chứa tài khoản/PII khi không cần |
| **Admin/service secret** | Khóa gọi backend hoặc ký ticket | **Chỉ nằm phía server/secret store**, không có trong client build |

### Không đặt bí mật quản trị trong Player build

Game Unity trên thiết bị người chơi phải được coi là **môi trường không tin cậy**: binary, asset, memory và request có thể bị phân tích hoặc thay đổi. Không hardcode private API key, server ticket signing key, database credential hoặc service admin token vào C# client, `ScriptableObject`, Prefab, `Resources` hay Addressables.

Một API key công khai dành cho SDK client có thể có cơ chế riêng của nhà cung cấp, nhưng **không được nhầm với secret cho quyền quản trị**. Các quyền mạnh phải nằm phía server và được giới hạn scope.

### Token không nên bị đưa vào nơi nào?

- `Debug.Log`, Unity Console hoặc Player.log.
- Analytics, crash reporter custom attributes, screenshot support.
- URL query string dễ bị lưu vào log/proxy/browser history khi có lựa chọn an toàn hơn.
- Gói bug report người chơi gửi lên diễn đàn công khai.
- `PlayerPrefs` như kho bí mật bảo đảm an toàn.
- Git repository hoặc file config được đóng gói kèm game.

**PlayerPrefs không phải kho bí mật an toàn.** Khi cần lưu thông tin đăng nhập, ưu tiên SDK identity hoặc secure storage của nền tảng theo chính sách sản phẩm; token ngắn hạn nên giữ trong bộ nhớ và hủy sau phiên khi có thể.

## 12. Mã hóa đường truyền, relay và nguy cơ hiểu nhầm “có bảo mật”

Ba khái niệm khác nhau:

- **Confidentiality:** bên thứ ba trên đường truyền không dễ đọc nội dung.
- **Integrity/authenticity:** dữ liệu không bị sửa hoặc giả mạo ngoài giao thức cho phép.
- **Authorization:** client đã kết nối có được thực hiện action này không?

**Mã hóa không thay authorization.** Một client đã đăng nhập hợp lệ vẫn có thể cố gửi RPC sai quyền. Ngược lại, server kiểm tra gameplay rất tốt nhưng gửi access token không được bảo vệ qua mạng vẫn là vấn đề.

### Các tình huống cần xác minh

1. **Backend HTTPS:** chứng chỉ, TLS, token handling và domain được cấu hình đúng.
2. **Gameplay transport:** xác định transport thực tế hỗ trợ mã hóa/xác thực ở tầng nào, có bật hay không và trên platform nào.
3. **Relay:** xác định tính chất bảo vệ từ tài liệu nhà cung cấp; không giả định “đi qua Relay” đồng nghĩa end-to-end encrypted.
4. **Peer-to-peer/direct:** có thể làm peer nhìn thấy thông tin kết nối của nhau, tùy topology.
5. **Phiên đã hết hạn:** không tiếp tục chấp nhận ticket cũ sau reconnect chỉ vì socket còn mở.
6. **Build cũ:** từ chối phiên bản giao thức không tương thích trước khi áp state.

Nếu dùng TLS ở HTTP backend, không được suy ra gameplay transport UDP cũng tự có TLS. Các cơ chế như DTLS/secure sessions có **cấu hình và phạm vi riêng** tùy Unity Transport/SDK/nền tảng.

### Về địa chỉ IP và quyền riêng tư

Direct/P2P có thể tiết lộ IP/endpoint của peers. Relay có thể giảm việc lộ trực tiếp peer-to-peer, nhưng **nhà cung cấp relay hoặc hạ tầng vẫn có thể xử lý metadata kết nối**. Điều này cần được mô tả trung thực trong kiến trúc và privacy notice; đừng hứa “ẩn IP tuyệt đối”.

## 13. Log, crash report và dữ liệu chẩn đoán mạng

Khi người chơi báo “không join được”, đội QA cần bằng chứng kỹ thuật. Tuy nhiên, việc log toàn bộ handshake hay traffic thô có thể lộ thông tin kết nối.

### Chỉ ghi metadata đủ để điều tra

| Mục đích | Nên ghi | Không nên ghi mặc định |
| --- | --- | --- |
| Join lỗi | Build/protocol version, stage, reason code, region | Token, join code đầy đủ |
| Session timeout | Anonymous session correlation, duration bucket | Raw credentials |
| RPC bị từ chối | Action code, rejection category, count | Toàn bộ payload gameplay |
| Matchmaking chậm | Queue/mode/region, thời lượng | Account data không cần thiết |
| Relay lỗi | Provider error category, transport type | Allocation secret hoặc join data raw |
| Disconnect | Reason enum, ping/loss bucket | IP và endpoint công khai |
| Anti-cheat triage | Server validation categories, rate-limited counts | Log mọi thao tác cá nhân vô hạn |

Một **mã phiên chẩn đoán** có thể ngẫu nhiên và thay theo trận, không phải ID đăng nhập dài hạn. Nếu phải liên kết với tài khoản để hỗ trợ, chỉ backend có quyền thích hợp mới nên lưu mapping trong thời hạn cần thiết.

### Tránh vòng phản hồi log khi bị spam

Nếu mỗi request sai tạo một `Debug.LogError`, một client phát nhiều message có thể khiến **log I/O và storage trở thành bottleneck**. Ghi event có cấu trúc, aggregate theo sender/session/action, giới hạn log rate và giữ counter. Một số lượng bị từ chối cao không phải lý do tự động lưu **toàn bộ packet bytes**.

### Retention, consent và xóa

Chính sách tùy sản phẩm, storefront và quy định áp dụng, nhưng nên có:

- Mục đích và nguồn dữ liệu được xác định.
- Mức phân loại nhạy cảm theo field.
- Quyền truy cập theo vai trò và audit cần thiết.
- Thời hạn giữ khác nhau cho log thô và thống kê tổng hợp.
- Cơ chế xóa/cache cleanup theo yêu cầu và chính sách.
- Không đưa secrets vào hệ phân tích của bên thứ ba.
- Xác định các yêu cầu về thông báo/consent khi dùng crash analytics hoặc connection telemetry.

Không khẳng định “mọi loại log cần cùng một consent” hoặc “mọi thông tin IP đều có thể giữ vô hạn”. Nhóm phát triển nên phối hợp yêu cầu sản phẩm và quyền riêng tư ngay khi thiết kế protocol.

## 14. Ngắt kết nối, reconnect và host migration

Một kết nối có thể bị rớt vì Wi-Fi, mobile handoff, ứng dụng background, timeout hoặc người chơi chủ động rời. Các tình huống phải được tách khỏi cố tình giả mạo, vì xử lý sai sẽ gây mất quyền hoặc duplicate state.

### Khi client reconnect

1. **Không tin ClientId cũ** do client gửi như bằng chứng sở hữu.
2. Xác thực lại ticket/session/identity và match membership.
3. Kiểm tra phiên cũ đã hết quyền hoặc có chính sách thay thế rõ.
4. Rebind authoritative player state sau khi kiểm tra identity.
5. Gửi snapshot hiện hành; reset sequence/tick window theo session epoch.
6. Không replay tùy tiện các action tiêu tốn tài nguyên từ phiên cũ.
7. Dọn state rate limit và resource theo chính sách để tránh memory leak.

### Khi host rời trận

Với **listen host**, người làm host có thể mang theo cả gameplay authority. Host migration không đơn thuần chọn người có ping thấp nhất: cần chuyển state, tick, RNG, quyền player, transaction status, object ownership và quy tắc tránh **hai host cùng tự nhận authoritative**.

Ngoài ra, nếu host từng có quyền quyết định kết quả, **không thể tin trạng thái host cũ như dữ liệu server do nhà phát triển xác thực** trong các trò chơi cạnh tranh. Đây là một lý do quan trọng để cân nhắc dedicated server cho ranked.

### Khi dedicated server khởi động lại

Kết nối đã xác thực ở process cũ không tự chuyển thành quyền tại process mới. Cần cơ chế session recovery/ticket refresh và dữ liệu gameplay được lưu một cách nhất quán. Không khôi phục bằng cách để client tự gửi “toàn bộ inventory của tôi trước crash”.

## 15. Chống lạm dụng ở cấp hệ thống và triển khai an toàn

Một game server có thể kiểm tra mọi action chính xác nhưng vẫn bị quá tải bởi:

- Quá nhiều yêu cầu kết nối hoặc phòng chờ.
- Deserialize payload lớn.
- Số object/physics query không giới hạn theo request.
- Nhiều RPC không hợp lệ buộc server truy vấn backend đồng bộ.
- Ghi log vô hạn hoặc phát warning mỗi frame.
- Dùng cùng một secret trên nhiều môi trường và bản build.

### Phòng thủ nhiều lớp

| Lớp | Biện pháp phù hợp |
| --- | --- |
| **Network/edge** | Provider DDoS/traffic protection, endpoint segmentation, connection quotas |
| **Transport** | Packet size/connection limits, handshake timeouts, secure configuration |
| **Authentication** | Vé ngắn hạn, validate signature/expiry/scope, rate-limit join |
| **Message parsing** | Bounded buffers, schema version, length checks, hạn chế allocation |
| **RPC/gameplay** | Ownership, sender metadata, rate, action preconditions, server state |
| **Backend** | Least privilege credentials, concurrency/idempotency, circuit breakers |
| **Operations** | Metrics, alerts, rotation secrets, patching, incident runbook |
| **Privacy** | Redaction, access control, data minimization, retention |

### Một số quy tắc vận hành

- Tách **development/staging/production** credentials và endpoints.
- Không cho client gọi trực tiếp **admin service** chỉ vì có token public của game.
- Cấu hình server firewall theo những cổng cần thiết, không mở thừa debugging endpoints.
- Server build nên giữ source revision, package versions và protocol version để so sự cố.
- Tạo quy trình rotate/revoke keys và tickets khi bị lộ.
- Chọn timeout/quota dựa trên profile và traffic thực.
- Không dùng ban tự động theo **IP đơn lẻ** mà thiếu bối cảnh vì nhiều người có thể chung NAT.
- Đảm bảo các lỗi xác thực không tạo vòng lặp join vô hạn gây tải thêm.

**Bảo vệ trên máy chủ/edge không thể thay thế kiểm tra gameplay.** Ngược lại, một số RPC rate limit bên trong Unity không thay thế các biện pháp chống flood cấp hạ tầng.

## 16. Quy trình áp dụng vào một dự án GAME_UNITY

### Bước 1 — Liệt kê những dữ liệu có giá trị

Inventory, score, damage, checkpoint, quyền host/admin, xếp hạng, trạng thái nhiệm vụ và vật phẩm. Xác định cái gì thuộc client-cosmetic và cái gì phải có nguồn authoritative.

### Bước 2 — Vẽ luồng kết nối và trust boundary

Client login, backend, lobby/matchmaking, relay, dedicated/listen host và persistence. Chỉ rõ secrets nằm ở đâu và điểm nào xác thực danh tính.

### Bước 3 — Thiết kế RPC tối thiểu

Với mỗi action: payload type, max size, sender identity, ownership, gameplay preconditions, rate limit, kết quả server và error category. Không gửi thông tin mà server tự biết được.

### Bước 4 — Tách validation khỏi hiển thị

Input/cosmetic có thể được dự đoán ở client; server quyết định hậu quả gameplay. Dùng network variables hoặc các message replication để thông báo kết quả chính thức.

### Bước 5 — Chọn chính sách phiên

Auth ticket lifetime, match membership, reconnect grace period, generation, replay window, cleanup khi disconnect. Không đồng nhất ClientId với tài khoản.

### Bước 6 — Bảo vệ thông tin kết nối

Kiểm tra transport encryption/authentication, HTTPS backend, secret storage, Relay data, join code, IP exposure và privacy notice theo dịch vụ/nền tảng.

### Bước 7 — Thêm quota và quan sát

Hạn chế payload, request rate, tốc độ spawn hoặc truy vấn server, log rate và backend calls. Đo accepted/rejected theo category, RTT, bandwidth và CPU.

### Bước 8 — Thử trên môi trường QA có nhiều máy

Không chỉ localhost: kiểm tra packet loss, jitter, NAT/Relay, disconnect/reconnect, phiên bản client sai và các yêu cầu không hợp lệ có kiểm soát.

### Bước 9 — Đo trên thiết bị đích

Đặc biệt với mobile: chuyển mạng, app background/suspend, pin/nhiệt và backend IL2CPP có thể tạo hành vi khác Editor.

### Bước 10 — Duy trì quy trình bảo mật

Review RPC mới, audit lưu credentials, rotation keys, release notes về protocol và kiểm thử regression khi thêm scene/prefab/network variable.

## 17. Bảng lỗi thường gặp và cách xử lý

| Triệu chứng | Sai lầm hoặc nguyên nhân có thể | Cách khoanh vùng |
| --- | --- | --- |
| Client tự cộng điểm được | Server tin amount hoặc final score của client | Chuyển authority và validation về server |
| Player nhặt vật phẩm rất xa | Tin client position hoặc không kiểm tra range | Dùng vị trí authoritative của player và item |
| Một item được cộng hai lần | Không có state consumed/idempotency | Kiểm tra available và commit một lần |
| RPC từ người không sở hữu object vẫn chạy | `RequireOwnership=false` không kèm authorization | Kiểm tra sender metadata, permission, target state |
| Người chơi reconnect chiếm avatar khác | Dùng ClientId tự khai báo làm identity | Reauth ticket, server-side principal mapping |
| Dữ liệu sai sau network jitter | Input/tick ngoài cửa sổ hoặc reconcile thiếu | Tick policy, sequence và server snapshot |
| Client gây `NaN` trong movement | Không kiểm tra finite input | Reject/sanitize trước tính toán |
| Backend chậm khi có spam join | Mỗi join gọi backend không quota/cache | Connection throttling, timeouts và backend protection |
| Server CPU cao nhưng player ít | RPC tốn physics query hoặc spam logging | Per-RPC metrics, rate và bounded work |
| Thấy token trong Player.log | Ghi request/handshake raw | Redact/allowlist, rotate token đã lộ |
| Join code bị công khai | Log hoặc screenshot chứa mã phòng | Hạn chế hiển thị, rotate/hết hạn code |
| Relay vẫn bị nghi lộ IP | Hiểu nhầm topology và metadata | Kiểm tra data flows và tài liệu nhà cung cấp |
| “Dùng TLS rồi vẫn cheat được” | Mã hóa khác authorization | Server validate mọi action |
| Host có quyền chỉnh ranked reward | Listen host nằm trên máy người chơi | Dùng dedicated/backend authority cho state nhạy cảm |
| Message quá lớn gây memory spike | Deserialize trước khi giới hạn size | Kiểm soát packet/schema length ở tầng sớm |
| Version mismatch gây desync | Không có protocol/version negotiation | Reject trước spawn/simulation |
| False positives khi ping cao | Validation quá cứng theo client time | Server-tick window, lag policy, đo p95 RTT |
| Dữ liệu log tăng không ngừng | Log mọi RPC invalid không rate limit | Aggregate counters, bounded retention |
| Disconnect không xóa sender bucket | State dictionary giữ ID cũ | Cleanup lifecycle và session expiry |
| Client thao tác sau khi bị kick | Ticket/connection cũ chưa bị revoke | Expire/revoke, verify active session |

**Quy trình debug:** xác định ai là authoritative → lấy sender từ transport → kiểm tra token/session → kiểm tra ownership/action → kiểm tra payload và server state → xem kết quả commit → đo CPU/network/log impact. Chỉ sửa một nhóm nguyên nhân trong mỗi lượt thử.

## 18. Ma trận kiểm thử giới hạn dữ liệu tin cậy

Tạo scene `MultiplayerTrustLab` có host/server, hai client, player prefab, pickup prefab và `PickupRequestGateway`. Các bài thử dữ liệu bất thường chỉ thực hiện **trong môi trường QA được cho phép**, không nhắm tới server của người khác.

| Mã | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **SEC-01** | Client hợp lệ nhặt item gần mình | Server xác nhận, item được đánh dấu đã nhặt một lần |
| **SEC-02** | Client nhặt item xa hơn bán kính | Server từ chối, inventory không đổi |
| **SEC-03** | Hai client nhặt cùng item gần như đồng thời | Một lần commit; không nhân đôi item |
| **SEC-04** | Client yêu cầu item đã despawn | Server bỏ qua, không crash |
| **SEC-05** | Client tự gửi owner/client ID giả trong protocol test | Server chỉ dùng sender ID từ networking metadata |
| **SEC-06** | Client không có inventory hoặc player object | Không cấp reward, không NullReferenceException |
| **SEC-07** | Gửi request vượt rate limit đã cấu hình | Request dư bị từ chối/giới hạn, có counter |
| **SEC-08** | Chuyển scene trước khi RPC tới server | Reference invalid bị từ chối, không áp state scene cũ |
| **SEC-09** | Reconnect với ClientId thay đổi | Principal/session được kiểm tra lại trước rebind |
| **SEC-10** | Sử dụng ticket hết hạn hoặc sai match | Không được join/nhận quyền |
| **SEC-11** | Phát lại cùng transaction ID | Không tạo kết quả hai lần |
| **SEC-12** | Input vector có NaN/Infinity | Validation reject trước physics/gameplay |
| **SEC-13** | Payload string/array vượt giới hạn | Bị giới hạn từ tầng phù hợp, không allocation spike |
| **SEC-14** | Build client khác protocol version | Có rejection/UX rõ ràng, không silent corruption |
| **SEC-15** | Log join lỗi và RPC reject | Không chứa token/Relay secret/join code đầy đủ |
| **SEC-16** | Transport direct/Relay theo cấu hình thật | Xác minh mức encryption và exposure thực |
| **SEC-17** | RTT cao, jitter hoặc packet loss trong lab | Validation không tạo false-positive hàng loạt |
| **SEC-18** | Host ngắt mạng giữa trận | Không tự nhận host migration nếu chưa triển khai |
| **SEC-19** | 12 clients đồng thời gửi request theo kịch bản quota | CPU, network egress/ingress và rejected count có số đo |
| **SEC-20** | Player build trên thiết bị đích, test đủ vòng đời | Join, reconnect, anti-duplication, memory/log ổn định |

**Không đánh dấu SEC-10, SEC-13, SEC-16, SEC-17, SEC-19 hoặc SEC-20 là PASS** nếu chưa xây kiểm tra tương ứng và chưa có bằng chứng từ mạng/thiết bị thực. Kiểm thử kết nối localhost không thể chứng minh đường Relay/Internet an toàn.

## 19. Bài tập tổng hợp: cửa hàng vật phẩm trong co-op và ranked

**Bối cảnh giả định:** một game trong **GAME_UNITY** có hai chế độ:

- **Co-op:** 4 người, listen host, có Relay khi cần.
- **Ranked:** 12 người, dedicated authoritative server, có xếp hạng và vật phẩm cần kiểm soát.

Trong Ranked, người chơi có thể gửi `RequestPickup` để nhặt vật phẩm. Thiết kế ban đầu nhận `itemId`, `playerPosition`, `rewardAmount` và `clientId` từ client. Server tin cả bốn trường, dẫn tới nguy cơ nhặt item ở xa hoặc tự sửa phần thưởng. Đội ngũ muốn chuyển sang cơ chế server xác thực như mục 5.

Để luyện **ước lượng payload**, giả sử:

- Có **12 client** đang hoạt động.
- Mỗi request chiếm **180 byte payload hữu ích** theo giao thức giả định.
- Phiên bản không giới hạn có thể nhận **20 requests/client/giây**.
- Chính sách lab mới chỉ xử lý tối đa trung bình **8 requests/client/giây**.
- Bỏ qua packet headers, retransmission, TLS/transport overhead và phản hồi server.

### Nhiệm vụ

1. Xác định bốn trường cũ nào client không nên được dùng làm nguồn chân lý; đề xuất message mới tối thiểu.
2. Vẽ pipeline từ request qua authentication, sender ID, rate limit, object validity, distance, inventory capacity tới commit.
3. Giải thích vì sao `RequireOwnership=false` có thể cần cho gateway chung nhưng phải kiểm tra thủ công những gì.
4. Thử `PickupRequestGateway` với hai client cùng nhặt một item; chứng minh inventory chỉ tăng một lần.
5. Tính tổng payload request/giây ở mức **20 requests/client/giây**.
6. Tính tổng payload request/giây nếu quota là **8 requests/client/giây** và tất cả gửi đúng quota.
7. Tính phần trăm giảm request payload khi so hai trường hợp lý tưởng. Nêu vì sao đây không phải bằng chứng server đã chống được DDoS.
8. Với bán kính nhặt **2,5 m**, tính khoảng cách bình phương ngưỡng và cách so với `delta.sqrMagnitude`.
9. Đề xuất kiểm tra để một client bị stun hoặc chưa vào trận không thể nhặt item dù đứng đủ gần.
10. Thiết kế session ticket có `matchId`, expiry, role, ticket ID và xác thực phía server. Giải thích vì sao không được dùng raw unsigned JSON/Base64.
11. Phân biệt khả năng bảo vệ join code/Relay data với yêu cầu che giấu admin key; cho ví dụ nơi không được log token.
12. Viết một ca reconnect: principal cũ trở lại bằng connection ID mới, server rebind đúng player và từ chối claim không được xác thực.
13. Lập báo cáo QA cho SEC-01 đến SEC-20, ghi **Chưa kiểm chứng** cho phần không có môi trường backend/Relay/target.

### Tự đối chiếu

**A. Message nhặt vật phẩm tối thiểu**

Client có thể gửi `pickupNetworkReference`. Server tự xác định sender từ `ServerRpcParams.Receive.SenderClientId`, player object, vị trí server-authoritative, item definition, inventory và phần thưởng. Không lấy `rewardAmount` hoặc `clientId` tự khai báo làm nguồn chân lý.

**B. Tổng request payload ở 20 requests/client/giây**

\[
12\times20\times180=43\,200\text{ byte/s}
\]

Tương đương **43,2 kB/s** (decimal), chưa tính các loại overhead.

**C. Tổng request payload theo quota 8 requests/client/giây**

\[
12\times8\times180=17\,280\text{ byte/s}
\]

Tương đương **17,28 kB/s**.

**D. Tỷ lệ giảm request payload lý thuyết**

\[
\frac{43\,200-17\,280}{43\,200}\times100\%
=60\%
\]

Kết quả chỉ mô tả **phần payload của requests được xử lý ở tầng giả định**. Một client độc hại vẫn có thể gửi nhiều hơn mức server chấp nhận, và hệ thống vẫn có thể chịu chi phí mạng/deserialize trước khi rate limit gameplay chạy. Muốn bảo vệ hạ tầng phải có giới hạn từ tầng transport/ingress.

**E. Vì sao so khoảng cách bình phương?**

Với bán kính `r=2,5 m`:

\[
r^2=2{,}5^2=6{,}25\ \text{m}^2
\]

Server chấp nhận về mặt khoảng cách nếu `delta.sqrMagnitude <= 6.25f`, với điều kiện `delta` lấy từ **vị trí đáng tin phía server**. Không cần `Vector3.Distance` khi chỉ so ngưỡng, nhưng vẫn phải kiểm tra các luật gameplay khác.

**F. Có token là đủ chứng minh mọi quyền không?**

Không. Ticket chứng minh một phạm vi quyền nhất định và có thể hết hạn. Sau authentication, server còn phải kiểm tra **match, role, ownership, action conditions và inventory**. Token hợp lệ của một spectator không cho phép họ nhặt đồ như player.

**G. Vì sao Relay không thay server authority?**

Relay chuyển data theo đường kết nối; co-op listen-host qua Relay thường vẫn có **host-authoritative simulation**. Với Ranked cần nguồn kết quả tin cậy, dedicated server/backend là lựa chọn phù hợp hơn nếu yêu cầu fairness và security như đề bài.

**H. Nên log gì khi có request bị từ chối?**

Log action code, rejection category, build/protocol version, session correlation ID ngẫu nhiên và số lần. Không log raw access token, ticket, join code, địa chỉ người chơi hoặc payload không cần thiết. Có rate limit và retention.

**I. Khi nào kết luận bản sửa thành công?**

Khi có bằng chứng từ các test: không nhặt từ xa, không duplicate, từ chối sai quyền, không tin client ID/amount, reconnect không chiếm quyền, log không lộ secrets, rate limit không gây false positives nghiêm trọng và Player build vận hành ổn định trên thiết bị mục tiêu.

## 20. Ghi nhớ

- **Client là nguồn input, không phải nguồn chân lý cho state nhạy cảm.** Server quyết định damage, inventory, score và quyền tham gia.
- **Authentication, authorization, gameplay validation và encryption là bốn lớp khác nhau**, phải thiết kế kết hợp.
- **Sender ID phải lấy từ metadata kết nối**, không tin một field do client khai báo.
- **Ownership không đồng nghĩa quyền thực hiện mọi hành động**; mỗi RPC cần kiểm tra điều kiện hiện tại.
- **Server chỉ nhận dữ liệu tối thiểu**, tự tra position, amount, state và cooldown khi có thể.
- **Rate limits, payload caps, schema allowlist và replay/idempotency** giúp hạn chế lạm dụng và sai dữ liệu, nhưng không thay network/edge protection.
- **Client tick, clock và tọa độ là dữ liệu có thể sai hoặc bị giả**; áp các cửa sổ/tolerance theo server state và latency policy.
- **Token, Relay data, join code và địa chỉ kết nối** cần phân loại đúng, không log công khai hoặc đưa secret quản trị vào client.
- **Relay không tự làm gameplay authoritative hoặc bảo đảm mã hóa đầu cuối**; kiểm chứng transport security theo SDK và cấu hình thật.
- **Reconnect/host migration phải xác thực lại quyền**; không dùng ClientId cũ như danh tính tài khoản.
- **Bảo mật phải được kiểm thử trên Player build, mạng và thiết bị đích**, với đo lường rate, RTT, memory và server load.

Câu hỏi cốt lõi khi triển khai multiplayer trong **GAME_UNITY** là: **“Thông tin này do ai cung cấp, ai được phép quyết định nó, server có thể tự xác minh không và điều gì xảy ra nếu client cố gửi sai hoặc thông tin kết nối bị lộ?”** Một thiết kế trả lời được các câu hỏi ấy sẽ giữ ranh giới tin cậy rõ ràng, hạn chế gian lận và bảo vệ phiên chơi mà không làm mất khả năng chẩn đoán, vận hành trên thiết bị đích.
