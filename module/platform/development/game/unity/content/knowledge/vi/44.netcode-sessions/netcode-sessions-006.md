# Thử vào muộn, rời phiên rồi kết nối lại mà không tạo thêm bản sao nhân vật trong Unity

Một trò chơi Unity có **Host H** và hai người chơi **A, B**. A vào trận trước, B vào muộn sau khi trận đã bắt đầu. B phải nhìn thấy các nhân vật đang tồn tại và nhận đúng trạng thái. Khi A rời phiên rồi kết nối lại, game chỉ được có **một nhân vật đại diện cho A**, không phải một bản cũ đứng bất động cộng một bản mới có thể điều khiển. Đây là một lỗi dễ mắc khi trộn **Player Prefab được Netcode tự spawn** với code `Instantiate`/`Spawn` tự viết trong callback kết nối, hoặc khi giữ avatar của người đã rời nhưng không dọn quyền sở hữu.

Bài thuộc chương **Phiên chơi với Netcode** trong module **GAME_UNITY**: phát triển và phát hành trò chơi Unity bằng Scene, GameObject, prefab, C#/MonoBehaviour, hình ảnh, vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta tập trung vào **Netcode for GameObjects (NGO)**, trong đó server/host chịu trách nhiệm với vòng đời `NetworkObject`. Nội dung hướng dẫn thiết lập, đọc trạng thái trên host–client, xử lý người vào muộn, rời và kết nối lại, bảo vệ khỏi avatar trùng, viết test thuần C# và kiểm tra trên nhiều Player. Tên API/công cụ có thể khác giữa phiên bản NGO, Multiplayer Play Mode và Unity Transport; kiểm đúng package version thực tế trước khi dùng trong sản phẩm.

## 1. Mục tiêu và sản phẩm của bài

Sau bài học, bạn có thể:

1. Phân biệt **server, host, client, session, connection** và `NetworkObject`.
2. Hiểu vai trò `NetworkManager`, **Player Prefab**, `PlayerObject`, `OwnerClientId` và `NetworkObjectId` trong một phiên.
3. Cấu hình **late join** để người vào sau nhận những object hiện còn được spawn và trạng thái ban đầu phù hợp.
4. Thực hiện **leave → disconnect → reconnect** mà không gọi spawn hai lần hoặc giữ avatar vô chủ.
5. Chọn đúng **một cơ chế tạo player**: NGO auto player spawn **hoặc** server manual `SpawnAsPlayerObject`.
6. Phân biệt **client ID của kết nối** với **user ID được server xác thực**; biết lý do reconnect không tự khôi phục identity.
7. Bảo đảm logic local-only (input/camera/HUD) chỉ hoạt động với **nhân vật chủ sở hữu**.
8. Lập bảng kiểm server–clients, viết NUnit cho khóa phiên và kiểm các lỗi trùng object khi test thực.

### 1.1. Tiêu chí nghiệm thu

Trong Scene mẫu `LobbyRoom` và `Arena`:

- **Host H** khởi động phiên có đúng một PlayerObject của H nếu host tham gia chơi.
- **Client A** vào và chỉ có một PlayerObject thuộc client ID của A.
- **Client B vào muộn** nhìn thấy H/A với vị trí và trạng thái server hiện tại, đồng thời chỉ tạo một PlayerObject của B.
- **A rời phiên:** player của A được despawn/cleanup theo chính sách; object không trở thành “bóng ma” không có chủ.
- **A kết nối lại:** nếu chính sách cho phép và server đã giải phóng lease cũ, A có một PlayerObject mới hoặc nhận lại trạng thái gameplay được lưu **mà không giữ hai avatar active**.
- **A/Host/B không bị cấp quyền điều khiển nhầm:** `IsOwner` chỉ bật input local của đúng player; người chơi B không thể tự quyết định spawn avatar của A.
- Host/client scene state không nhân đôi khi load lại lobby/arena hoặc khi UI thử gọi StartClient hai lần.

**Ngoài phạm vi cần phân biệt:** NGO không mặc nhiên cung cấp authentication, reconnect, session persistence, host migration hay dịch vụ Lobby/Relay. Các tính năng đó cần được thiết kế bằng SDK/dịch vụ phù hợp, không được suy từ việc gọi `NetworkManager.StartClient()` thành công.

## 2. Các định danh phải tách riêng

| Khái niệm | Bản chất | Khi reconnect |
| --- | --- | --- |
| **User/account ID đáng tin** | Identity do backend/server xác thực, ví dụ `user-42`. | Có thể giữ nguyên sau khi người dùng đăng nhập lại. |
| **NGO ClientId** | `ulong` được cấp cho **một kết nối** trong Netcode. | **Không được giả định giữ nguyên**; phiên mới có thể mang ID khác. |
| **NetworkObjectId** | Định danh của **một NetworkObject đã spawn** trong phiên network. | PlayerObject mới có ID khác; không dùng làm ID tài khoản. |
| **PlayerObject** | NetworkObject được gắn vai trò player object của một client. | Có thể được NGO tạo lại khi client kết nối thành công. |
| **GameObject instance** | Đối tượng trong memory của mỗi Player/host. | Không dùng `GetInstanceID()` để đồng nhất qua máy hoặc phiên. |
| **Lobby/session code** | Thông tin để người chơi tìm/đi vào một phiên multiplayer. | Có thể hết hạn/thay đổi; không đồng nghĩa quyền sở hữu avatar. |

Ví dụ trong cùng một lượt kết nối, A có `ClientId = 7`, `PlayerObject.NetworkObjectId = 101`; sau khi rời và quay lại, A được cấp `ClientId = 12` và player object mới có `NetworkObjectId = 156`. Các con số chỉ minh họa. Nếu server đã xác thực rằng cả hai kết nối thuộc `user-42`, game **có thể** dùng dữ liệu hồ sơ đã lưu để khôi phục inventory/score, nhưng **không được** coi ClientId 7 là identity vĩnh viễn hoặc tin chuỗi `user-42` do client tự khai.

### 2.1. Một phiên Netcode không phải một phiên đăng nhập

`NetworkManager.StartHost()` khởi động server và local client trong cùng tiến trình; `StartServer()` chỉ khởi động server; `StartClient()` bắt đầu kết nối client. **Giá trị trả về true** ở bước khởi động không có nghĩa đã được server chấp thuận, đồng bộ Scene và nhận PlayerObject. UI phải phân biệt **Connecting**, **Synchronizing** và **InGame**.

Relay giúp truyền tải/kết nối theo cấu hình, Lobby giúp khám phá/quản lý metadata phiên, còn NGO đồng bộ object/gameplay. Sử dụng Lobby/Relay **không tự bổ sung** cơ chế khôi phục PlayerObject hoặc chống tạo avatar trùng. Khi transport disconnect, chính sách reconnect và việc tìm lại endpoint/join allocation cần được điều phối riêng.

## 3. Kiến trúc server-authoritative cho bài thử

~~~text
                   Host H (Server + Client)
                 ┌─────────────────────────┐
                 │ NetworkManager           │
                 │  SpawnManager / NGO      │
                 │  Arena state + rules     │
                 │  PlayerObjects H,A,B     │
                 └───────────┬─────────────┘
                             │ Netcode transport
                    ┌────────┴────────┐
                    │                 │
             Client A             Client B
         Owned PlayerObject      Owned PlayerObject
         + remote replicas       + remote replicas
         (camera/input A)        (camera/input B)
~~~

**Server quyết định NetworkObject nào tồn tại.** Client có thể gửi **input/yêu cầu gameplay** qua RPC theo contract, nhưng client không tự `Instantiate` rồi kỳ vọng mọi peer nhìn thấy object đó. Chỉ tạo GameObject local để làm hiệu ứng/UI là chuyện khác với tạo một **network player**.

### 3.1. Cấu hình tối thiểu trong Editor

1. Cài các package NGO và Unity Transport **tương thích bản Unity**. Dùng một `NetworkManager` và một transport được cấu hình trong Scene boot.
2. Tạo `PlayerAvatar.prefab` chứa `NetworkObject` ở root và các `NetworkBehaviour` cần đồng bộ. Đăng ký prefab vào **Network Prefabs list** theo phiên bản NGO.
3. Với phương án mặc định, đặt `PlayerAvatar` làm **Player Prefab** trong NetworkManager, cho phép Netcode **tự tạo PlayerObject** khi client được chấp thuận.
4. Bật và cấu hình **NGO Scene Management** nếu dùng Scene mạng. Server chuyển `LobbyRoom` → `Arena` bằng `NetworkManager.SceneManager.LoadScene`, không độc lập gọi `UnityEngine.SceneManagement.SceneManager.LoadScene` trên từng client rồi mong Netcode tự khớp mọi object.
5. Đặt các NetworkObject **in-scene** đúng theo thiết kế và kiểm chúng có tồn tại trên client vào muộn. Object runtime phải spawn từ **server** và đăng ký prefab.
6. Ở scene gameplay, camera, input và HUD local phải được kích hoạt dựa trên `IsOwner`/quy tắc owner phù hợp. Không để cả ba bản replica của A trên ba máy cùng đọc input thiết bị.
7. Chuẩn bị một cách chạy **Host + 2 client**: nhiều Player builds/Multiplayer Play Mode nếu được hỗ trợ; kiểm kết quả trong Player thật trước khi chốt.

**Cạm bẫy lớn nhất:** khi đã gán `Player Prefab` để NGO tự tạo player, **không tự gọi thêm** `Instantiate(playerPrefab)` + `SpawnAsPlayerObject(clientId)` trong `OnClientConnectedCallback`. Ngoài ra đừng spawn thêm “PlayerPrefab bản local” trong `Awake`/`Start` của UI manager, hoặc clone avatar mỗi lần chuyển Scene.

### 3.2. Hai chế độ tạo PlayerObject — chỉ chọn một

| Chiến lược | Nơi tạo player | Dùng khi | Quy tắc |
| --- | --- | --- | --- |
| **A — Auto PlayerObject** | NGO tạo từ Player Prefab khi chấp thuận kết nối. | Phần lớn bài học/coop đơn giản. | **Không** tự SpawnAsPlayerObject thêm. |
| **B — Manual PlayerObject** | Server dùng `SpawnAsPlayerObject(clientId)` sau khi đã kiểm đủ điều kiện. | Có approval/điều kiện chọn nhân vật hoặc spawn delayed. | **Tắt auto-create** trong connection approval và kiểm idempotency. |

Đoạn code của hai chiến lược **không được chạy song song**. Một NetworkObject sinh bằng `Spawn()` có thể không được NGO đánh dấu `IsPlayerObject` và gán vào `NetworkClient.PlayerObject`; đó là lý do chỉ kiểm một cờ PlayerObject đôi khi **bỏ sót avatar duplicate được tự spawn sai kiểu**.

## 4. Timeline: join, late join, leave, reconnect

~~~text
t0: Host H   StartHost → server active → PlayerObject(H)
t1: Client A StartClient → approved → PlayerObject(A)
t2: Server   Load Arena qua NGO SceneManager
t3: H + A    Chơi; cập nhật dữ liệu server-authoritative
t4: Client B StartClient → approved → scene/object sync → PlayerObject(B)
t5: B        OnNetworkSpawn cho các object đã đồng bộ
t6: Client A Disconnect → server despawn/cleanup PlayerObject(A)
t7: Client A Reconnect → kết nối mới → approval/identity check
t8: Server   chỉ khi old lease được release → PlayerObject(A mới)
t9: All      mỗi user đang active có tối đa một avatar hợp lệ
~~~

**Không giả định thứ tự callback giống hệt mọi version.** `OnClientConnectedCallback` là tín hiệu kết nối đã xảy ra theo NGO; nó không nhất thiết là ranh giới “mọi scene object, UI và NetworkVariable đã sẵn sàng cho người dùng”. Dựa vào **scene synchronization/OnNetworkSpawn** hoặc event hoàn tất phù hợp phiên bản NGO trước khi bật UI gameplay cần những object đó.

### 4.1. Late join được đồng bộ như thế nào?

Khi NGO scene management hoạt động, server là nguồn sự thật cho Scene mạng, network object hiện đang spawn và dữ liệu trạng thái đồng bộ. Người vào muộn thường được đưa về trạng thái hiện tại của những NetworkObject hợp lệ, thay vì phải chạy lại tất cả hành động lịch sử từ lúc trận bắt đầu.

**Nhưng “late join đồng bộ” không có nghĩa mọi thứ tự nhiên khớp:**

- **NetworkVariables** giúp đưa giá trị trạng thái hiện tại tới client mới; trong `OnNetworkSpawn` có thể đọc baseline ban đầu.
- **RPC không phải kho lịch sử**: một RPC hiệu ứng đã gửi trước khi B vào thường không tự được phát lại cho B. Với dữ liệu phải tồn tại (vị trí, HP, cửa mở, score), dùng state đồng bộ.
- Những thứ **chỉ do code local Instantiate** sẽ không trở thành NetworkObject ở client B.
- **Spawn order** giữa các object và thời điểm scene load có thể khác kỳ vọng; đừng giả định dependency đã sẵn trong `Awake` của tất cả objects.
- Với networked scene, thay đổi Scene bằng Unity SceneManager riêng trên một client có thể tạo mismatch; dùng đường quản lý scene phù hợp NGO.

**Thành công của late join:** B có đúng bản replica của H/A/B theo server, các đối tượng trận (cửa đã mở, điểm số, vật phẩm còn tồn tại) hiển thị trạng thái đúng và B không tạo nhân vật H/A bằng code thủ công.

### 4.2. Rời phiên không phải tắt ứng dụng

Người chơi có thể bấm **Leave** khi game còn chạy. Hãy phân biệt:

1. **Client** gửi yêu cầu rời/kết thúc kết nối, ngừng UI/input đang phụ thuộc phiên.
2. **Server** nhận disconnect, xóa quyền sở hữu và giải phóng lease phiên theo chính sách.
3. **NetworkObject** thuộc client được xử lý theo NGO/spawn policy; với player mặc định thường được despawn khi owner rời, trừ khi dự án chủ động giữ lại bằng cấu hình/logic đặc biệt.
4. UI chuyển về **Disconnected/Lobby**, hủy event subscribers, request/retry timers, không giữ avatar local cũ.

Nếu game dùng custom `DontDestroyWithOwner` hoặc giữ ghost để reconnect nhanh, **không tự tạo nhân vật thứ hai** khi user quay lại. Phải chọn chính sách rõ ràng: **despawn ghost trước khi tạo lại** hoặc chuyển quyền sở hữu/rebind ghost theo logic server-authoritative được thiết kế, không chạy cả hai.

## 5. Avatar prefab: chỉ owner xử lý input, server xử lý state

Trên `PlayerAvatar.prefab`, đặt `NetworkObject` ở root và thêm `NetworkBehaviour` sau. Các hành vi input local được kéo vào `localOnlyInputBehaviours`; không kéo các component đồng bộ/network object mà mọi replica cần.

Tạo `NetworkPlayerAvatar.cs` trong runtime assembly có NGO:

~~~csharp
using Unity.Netcode;
using UnityEngine;

[RequireComponent(typeof(NetworkObject))]
public sealed class NetworkPlayerAvatar : NetworkBehaviour
{
    [SerializeField] private Behaviour[] localOnlyInputBehaviours;

    // Trạng thái tồn tại để người vào muộn nhận baseline.
    public readonly NetworkVariable<int> Health =
        new NetworkVariable<int>(
            100,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    private void Awake()
    {
        SetLocalInputEnabled(false);
    }

    public override void OnNetworkSpawn()
    {
        // Host cũng là client; server dedicated không đọc input.
        SetLocalInputEnabled(IsClient && IsOwner);

        Health.OnValueChanged += OnHealthChanged;
        RenderHealth(Health.Value); // State hiện tại cho late join.

        Debug.Log(
            $"Avatar spawned: object={NetworkObjectId}, " +
            $"owner={OwnerClientId}, localOwner={IsOwner}");
    }

    public override void OnNetworkDespawn()
    {
        Health.OnValueChanged -= OnHealthChanged;
        SetLocalInputEnabled(false);
    }

    public void ServerSetHealth(int health)
    {
        if (!IsServer || !IsSpawned)
            return;

        Health.Value = Mathf.Clamp(health, 0, 100);
    }

    private void OnHealthChanged(int oldValue, int newValue)
    {
        RenderHealth(newValue);
    }

    private void RenderHealth(int value)
    {
        // Chỉ minh họa: thay bằng UI/HUD được sở hữu rõ.
        // Late join vẫn đọc được Health.Value trong OnNetworkSpawn.
        if (IsClient && IsOwner)
            Debug.Log($"Your HP: {value}");
    }

    private void SetLocalInputEnabled(bool enable)
    {
        if (localOnlyInputBehaviours == null)
            return;

        foreach (Behaviour behaviour in localOnlyInputBehaviours)
        {
            if (behaviour != null)
                behaviour.enabled = enable;
        }
    }
}
~~~

### 5.1. Điều code này giải quyết

- **Chỉ owner** bật input, nên cùng một avatar có nhiều replica nhưng không bị điều khiển bởi nhiều thiết bị.
- `OnNetworkSpawn` nhận trạng thái `Health.Value` hiện tại; nếu A còn 40 HP, B vào muộn không phải đợi A bị đánh lần nữa mới biết HP.
- `OnNetworkDespawn` hủy subscribe để tránh callback rơi vào component không còn trong phiên.
- `ServerSetHealth` chỉ cho server thay đổi giá trị (đừng chuyển luật trừ máu sang client tùy ý).

**Cần hoàn thiện trong game thật:** movement/physics phải dùng authority model rõ ràng và đồng bộ transform bằng cơ chế đúng version NGO (ví dụ NetworkTransform hoặc custom prediction), không chỉ bật input. `Health` sample là một giá trị state; camera/HUD nên có owner riêng, không tạo một Camera main có AudioListener hoạt động ở mọi replica.

**Lưu ý lifecycle:** thứ tự `Awake`/`Start`/`OnNetworkSpawn` có thể khác nhau giữa NetworkObject được đặt sẵn trong Scene và object được instantiate runtime. Không đặt logic tìm network peer/UI quan trọng chỉ vào `Start` rồi giả định đã có owner/network state. Đăng ký/unsubscribe các NetworkVariable events trong `OnNetworkSpawn`/`OnNetworkDespawn` là mẫu phù hợp.

## 6. Tự động tạo PlayerObject: giữ mọi callback ở vai trò giám sát

**Đây là phương án A được khuyến nghị cho workshop.** Khi NetworkManager đã có Player Prefab và auto player creation, hệ NGO chịu trách nhiệm spawn player object của client được chấp thuận. Code của dự án **không được** tạo thêm player khi nhận callback.

Tạo `SessionEventObserver.cs` và đặt trên GameObject dịch vụ có lifetime rõ, được kích hoạt **trước khi StartHost/StartClient**:

~~~csharp
using Unity.Netcode;
using UnityEngine;

public sealed class SessionEventObserver : MonoBehaviour
{
    [SerializeField] private NetworkManager networkManager;

    private void OnEnable()
    {
        if (networkManager == null)
            return;

        networkManager.OnClientConnectedCallback += OnConnected;
        networkManager.OnClientDisconnectCallback += OnDisconnected;
    }

    private void OnDisable()
    {
        if (networkManager == null)
            return;

        networkManager.OnClientConnectedCallback -= OnConnected;
        networkManager.OnClientDisconnectCallback -= OnDisconnected;
    }

    private void OnConnected(ulong clientId)
    {
        if (networkManager == null || !networkManager.IsServer)
            return;

        Debug.Log(
            $"Server accepted connection: clientId={clientId}");

        // Quan trọng: KHÔNG Instantiate/Spawn ở đây.
        // NGO đã xử lý Player Prefab trong chế độ auto spawn.
    }

    private void OnDisconnected(ulong clientId)
    {
        if (networkManager == null || !networkManager.IsServer)
            return;

        Debug.Log($"Server disconnected clientId={clientId}");

        // Cleanup state server-owned của client: reservation,
        // ready flag, pending gameplay requests. KHÔNG tự
        // Spawn player mới trong callback disconnect.
    }
}
~~~

Code này **không tạo nhân vật** và không có `DontDestroyOnLoad` tự động cho observer. Đặt một observer trên một dịch vụ/Scene persistent duy nhất, tránh load thêm một observer trên mỗi Scene rồi đăng ký cùng callback nhiều lần. Khi load `Arena` qua NGO, kiểm observer có còn tồn tại hoặc được tái đăng ký đúng lúc; không dựa vào callback của một GameObject đã bị unload.

### 6.1. Một player, nhiều bản replica — không phải duplicate

Khi server có một avatar networked của A, mỗi client có **một bản replica local** của cùng `NetworkObjectId`. Trên máy H, A và B có thể thấy ba GameObject đại diện A ở **ba tiến trình khác nhau**; đó là đồng bộ bình thường. Lỗi duplicate chỉ xảy ra khi **trong cùng một world/network session** có hai NetworkObject active cùng đóng vai trò avatar của A ngoài thiết kế, hoặc một máy tạo thêm một **GameObject local clone** không thuộc mạng gây hiển thị nhân đôi.

| Máy | Replica của avatar A | Chủ sở hữu mạng |
| --- | --- | --- |
| Host H | 1 | A (`OwnerClientId` của A) |
| Client A | 1 | A, có `IsOwner == true` |
| Client B | 1 | A, có `IsOwner == false` |

Đừng dùng số bản replica trên **nhiều máy** làm bằng chứng duplicate; phải đếm theo `NetworkObjectId`/ownership trên **server** và kiểm Scene local có clone không được NGO quản lý.

### 6.2. Kiểm tra bằng công cụ giám sát trên server

Tạo `ServerAvatarAudit.cs`, gắn vào GameObject được bật ở server/host trong phiên. Script quét `SpawnManager.SpawnedObjects` và đếm mọi object có `NetworkPlayerAvatar`, kể cả object bị spawn sai kiểu `Spawn()` thay vì `SpawnAsPlayerObject()`.

~~~csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class ServerAvatarAudit : MonoBehaviour
{
    [SerializeField] private NetworkManager networkManager;

    [ContextMenu("Diagnostics/Audit Active Avatars")]
    public void AuditNow()
    {
        if (networkManager == null ||
            !networkManager.IsServer ||
            networkManager.SpawnManager == null)
        {
            Debug.LogWarning(
                "Audit chỉ chạy khi server đang hoạt động.");
            return;
        }

        var counts = new Dictionary<ulong, int>();

        foreach (var entry in
                 networkManager.SpawnManager.SpawnedObjects)
        {
            NetworkObject obj = entry.Value;
            if (obj == null || !obj.IsSpawned ||
                obj.GetComponent<NetworkPlayerAvatar>() == null)
            {
                continue;
            }

            ulong owner = obj.OwnerClientId;
            counts.TryGetValue(owner, out int previous);
            counts[owner] = previous + 1;

            if (!obj.IsPlayerObject)
            {
                Debug.LogWarning(
                    $"Avatar {obj.NetworkObjectId} của {owner} " +
                    "được spawn nhưng không mang vai trò PlayerObject.");
            }

            if (!networkManager.ConnectedClients.ContainsKey(owner))
            {
                Debug.LogError(
                    $"Ghost avatar {obj.NetworkObjectId}: " +
                    $"owner {owner} không còn kết nối.");
            }
        }

        foreach (var client in networkManager.ConnectedClients)
        {
            counts.TryGetValue(client.Key, out int count);
            if (count != 1)
            {
                Debug.LogError(
                    $"Client {client.Key} có {count} avatars " +
                    "(trong bài thử kỳ vọng đúng 1).");
            }
            else
            {
                Debug.Log(
                    $"Client {client.Key}: 1 avatar — PASS.");
            }
        }
    }
}
~~~

**Khi nào chạy audit?** Gọi **sau khi client đã được chấp thuận, spawn/sync cần thiết hoàn tất** và tại những checkpoint ổn định. Nếu chạy ngay thời điểm callback kết nối **trước khi PlayerObject được tạo xong**, `count=0` có thể là cảnh báo giả. Trước khi phát hành, nối audit vào tín hiệu **scene sync completed** phù hợp NGO version và ghi số client/người đang active.

**Giới hạn:** audit dựa trên component `NetworkPlayerAvatar`. Nếu dự án có loại avatar khác, cần một marker chung hoặc registry gameplay. Audit này chỉ **phát hiện**, không tự hủy object vì có thể xóa nhầm entity có giá trị; server authority phải có chính sách cleanup xác định.

## 7. Lựa chọn B: manual spawn có guard ở server

Chỉ dùng phương án này khi game **cần trì hoãn chọn prefab hoặc đặt vị trí spawn sau approval**. Nếu chạy bài mẫu theo phương án A, **bỏ hẳn phần code spawner bên dưới**.

### 7.1. Điều kiện bắt buộc trước khi bật script

1. Dùng **Connection Approval** của NGO, bật cấu hình tương ứng trên NetworkManager; trong approval handler phía server, đặt `response.CreatePlayerObject = false` cho client được duyệt.
2. Dùng logic approval **thực sự xác thực phiên** trong bản phát hành; không `Approved = true` vô điều kiện cho người lạ chỉ vì muốn demo. Connection data từ client không phải nguồn identity đáng tin.
3. Đảm bảo `PlayerAvatar.prefab` có `NetworkObject` và đã đăng ký network prefab, nhưng **không có đường auto-spawn khác** tạo cùng avatar.
4. Script spawner phải tồn tại và đăng ký callback **trước khi server/host bắt đầu nhận client**. Nó có lifetime cùng NetworkManager, không nhân đôi qua các Scene.
5. Chỉ **server** gọi `SpawnAsPlayerObject(clientId)`. Client không quyết định object network nào được tạo.

Ví dụ `ServerManualPlayerSpawner.cs` minh họa guard theo **một kết nối**:

~~~csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class ServerManualPlayerSpawner : MonoBehaviour
{
    [SerializeField] private NetworkManager networkManager;
    [SerializeField] private NetworkObject avatarPrefab;

    private readonly Dictionary<ulong, NetworkObject> created =
        new Dictionary<ulong, NetworkObject>();

    private void OnEnable()
    {
        if (networkManager == null)
            return;

        networkManager.OnClientConnectedCallback += OnConnected;
        networkManager.OnClientDisconnectCallback += OnDisconnected;
    }

    private void OnDisable()
    {
        if (networkManager == null)
            return;

        networkManager.OnClientConnectedCallback -= OnConnected;
        networkManager.OnClientDisconnectCallback -= OnDisconnected;
    }

    private void OnConnected(ulong clientId)
    {
        if (networkManager == null || !networkManager.IsServer ||
            avatarPrefab == null)
            return;

        // Bảo vệ cả khi ai đó quên tắt auto-create:
        if (networkManager.ConnectedClients.TryGetValue(
            clientId, out NetworkClient client) &&
            client.PlayerObject != null && client.PlayerObject.IsSpawned)
        {
            Debug.LogWarning(
                "Client đã có PlayerObject; bỏ qua manual spawn.");
            return;
        }

        if (created.TryGetValue(clientId, out NetworkObject old) &&
            old != null && old.IsSpawned)
            return;

        NetworkObject avatar = Instantiate(avatarPrefab);
        avatar.SpawnAsPlayerObject(
            clientId, destroyWithScene: false);
        created[clientId] = avatar;
    }

    private void OnDisconnected(ulong clientId)
    {
        if (networkManager == null || !networkManager.IsServer)
            return;

        if (!created.TryGetValue(
            clientId, out NetworkObject avatar))
            return;

        created.Remove(clientId);

        // NGO có thể đã despawn player khi owner disconnect.
        // Chỉ gọi Despawn khi còn IsSpawned.
        if (avatar != null && avatar.IsSpawned)
            avatar.Despawn(destroy: true);
    }
}
~~~

**Guard không thay cho cấu hình chuẩn:** nếu auto-create vẫn bật, điều kiện `client.PlayerObject` chỉ giúp phát hiện/bỏ qua khi PlayerObject đã tồn tại **tại thời điểm callback**. Không xây kiến trúc production dựa vào thứ tự callback ngẫu nhiên; vẫn phải đặt `CreatePlayerObject = false` trong approval khi chọn manual. Việc dùng `destroyWithScene: false` minh họa avatar tồn tại qua chuyển Scene do NGO quản lý; nếu game muốn tạo avatar mới mỗi level, cần một chính sách unload/despawn khác nhất quán, không để hai cấp cùng spawn.

### 7.2. Trách nhiệm chưa được tự giải quyết bởi spawner

- Nó khóa **một avatar theo `ClientId` hiện tại**, không khóa theo **tài khoản đáng tin**. User reconnect có ID mới vẫn cần xử lý identity/lease ở phần tiếp.
- Nó chưa chọn prefab/điểm sinh theo inventory/mode của người chơi; cần dữ liệu **server-authoritative** và validation điểm spawn.
- Nếu component bị disable khi session đang chạy, callback disconnect có thể không được nhận; **không đặt spawner trong Scene sẽ bị unload**.
- Với host đang là player, listener phải được gắn **trước `StartHost()`** để không bỏ lỡ callback local client.
- Nếu dùng server-authoritative entity persistence, không vừa giữ ghost (`DontDestroyWithOwner`) vừa auto spawn player mới mà không reconcile.
- Khi shutdown server, những dictionary/registries cần được reset theo đúng session lifecycle; không mang ClientId cũ sang phiên Netcode mới.

## 8. Reconnect: khóa theo danh tính đáng tin, không theo `ClientId`

Một client ID mới sau reconnect có thể trỏ tới **cùng một tài khoản**. Nếu server có một cơ chế giữ avatar để reconnect nhanh, chỉ kiểm `created.ContainsKey(newClientId)` không thể phát hiện avatar cũ của tài khoản đó. Cần một **nguồn identity tin cậy phía server** và chính sách quản lý một phiên hoạt động trên mỗi tài khoản.

**Điều kiện bảo mật:** `verifiedUserId` phải là kết quả từ **dịch vụ authentication/identity do server xác thực**. Không chấp nhận chuỗi `userId` trong `NetworkConfig.ConnectionData` do client tự truyền mà không kiểm chứng; không lấy `SystemInfo.deviceUniqueIdentifier` làm định danh xác thực. Nếu trò chơi chỉ dùng guest sessions không có xác thực, bạn có thể giới hạn **một avatar trên mỗi ClientId**, nhưng không thể tuyên bố đã chống mạo danh/tái chiếm tài khoản qua reconnect.

### 8.1. Chính sách đơn giản: từ chối kết nối trùng khi phiên cũ còn active

Để giảm lỗi race trong workshop, áp chính sách **một active lease trên một verified user**:

- User đã có một kết nối active? **Từ chối kết nối mới** hoặc cho trạng thái chờ; không tự spawn avatar thứ hai.
- Callback disconnect của ClientId cũ đã tới server, cleanup hoàn tất? **Release lease cũ**.
- User xác thực lại và được cấp ClientId mới? **Claim lease mới**, sau đó cho một PlayerObject được tạo.
- Nếu sản phẩm muốn **kick phiên cũ rồi nhận phiên mới**, phải có bước server-authoritative **disconnect → despawn/cleanup → release → claim → spawn** có thứ tự; đừng xóa dictionary rồi tưởng old avatar đã biến mất.

### 8.2. C#: khóa một phiên theo verified user

Tạo `VerifiedSessionLeaseIndex.cs`. Đây là lớp dữ liệu thuần C# để kiểm một bất biến, **không phải hệ authentication hoặc NetworkManager approval callback**:

~~~csharp
using System;
using System.Collections.Generic;

public sealed class VerifiedSessionLeaseIndex
{
    private readonly Dictionary<string, ulong> clientByUser =
        new Dictionary<string, ulong>(StringComparer.Ordinal);

    private readonly Dictionary<ulong, string> userByClient =
        new Dictionary<ulong, string>();

    public int ActiveUserCount => clientByUser.Count;

    // verifiedUserId phải do server/auth service cấp sau khi
    // xác minh danh tính; KHÔNG nhận thẳng từ client payload.
    public bool TryClaim(
        string verifiedUserId, ulong clientId)
    {
        if (string.IsNullOrWhiteSpace(verifiedUserId))
            return false;

        if (userByClient.TryGetValue(
            clientId, out string boundUser))
        {
            // Gọi lặp đúng cùng lease là idempotent.
            return string.Equals(
                boundUser, verifiedUserId,
                StringComparison.Ordinal);
        }

        if (clientByUser.ContainsKey(verifiedUserId))
            return false; // User đã có kết nối khác.

        clientByUser.Add(verifiedUserId, clientId);
        userByClient.Add(clientId, verifiedUserId);
        return true;
    }

    public bool ReleaseClient(ulong clientId)
    {
        if (!userByClient.TryGetValue(
            clientId, out string verifiedUserId))
            return false;

        userByClient.Remove(clientId);

        // Không xóa lease mới do một sự kiện disconnect cũ.
        if (clientByUser.TryGetValue(
            verifiedUserId, out ulong boundId) &&
            boundId == clientId)
        {
            clientByUser.Remove(verifiedUserId);
        }

        return true;
    }

    public bool TryGetActiveClient(
        string verifiedUserId, out ulong clientId)
    {
        if (string.IsNullOrWhiteSpace(verifiedUserId))
        {
            clientId = default;
            return false;
        }

        return clientByUser.TryGetValue(
            verifiedUserId, out clientId);
    }

    public void ClearWhenSessionEnds()
    {
        clientByUser.Clear();
        userByClient.Clear();
    }
}
~~~

**Bất biến:** tại một thời điểm, mỗi `verifiedUserId` có tối đa **một ClientId active** trong index; mỗi ClientId cũng chỉ đại diện một verified user. `TryClaim` gọi lại đúng cặp là idempotent; `ReleaseClient(oldId)` không xóa lease khác. Vì lớp này nằm trong bộ nhớ server process, nó **không phải distributed lock** giữa nhiều dedicated servers. Nếu cần ngăn một tài khoản chơi đồng thời trên nhiều servers, backend session service phải điều phối lease/TTL/transaction.

### 8.3. Nơi gắn index vào Netcode

Luồng **mang tính kiến trúc**, không phải đoạn approval có thể copy nguyên mà bỏ authentication:

~~~text
Client yêu cầu Join + credentials theo transport/auth contract
                 |
                 v
Server xác minh identity bằng cơ chế đáng tin
                 |
          +------+------+
          |             |
         Fail          VerifiedUserId
          |             |
       Reject           v
                 lease.TryClaim(userId, clientId)
                       |
            +----------+----------+
            |                     |
         Conflict               Accepted
            |                     |
          Reject                 Approve
                                  |
                     A: NGO auto-create PlayerObject
                     hoặc
                     B: approval CreatePlayerObject=false
                        → server SpawnAsPlayerObject
                                  |
                         Scene/Object synchronization
                                  |
                              InGame
~~~

Trong **NGO Connection Approval**, server nhận `ConnectionApprovalRequest` và thiết lập `ConnectionApprovalResponse`; các property phổ biến gồm `Approved`, `CreatePlayerObject` và `Reason`. Tùy phiên bản, có `Pending` cho approval bất đồng bộ, timeout và cơ chế callback riêng. Với credential check bất đồng bộ, xử lý **timeout, client đã ngắt khi đang chờ, exception và thất bại** trước khi approve; không claim lease rồi bỏ quên khi approval fail.

Khi server nhận disconnect, thứ tự hợp lý là **cleanup avatar theo policy → release lease**. Trong code thật, nếu callback đến sau khi NGO đã despawn player, cleanup phải idempotent; không gọi `Despawn` trên object đã bị hủy. Phải có thêm đường rollback lease khi approval/reject/StartClient failure trước khi client được xem là connected.

**Điều chưa được code trên giải quyết:** xác thực token, encryption, anti-replay, session timeout, backend persistence, chuyển host hoặc rebind ghost. Những thứ này phụ thuộc thiết kế dịch vụ của game; không viết một callback giả dùng `Approved = true` rồi coi là an toàn.

### 8.4. NUnit: kết nối lại không thể giữ hai lease

Tạo `VerifiedSessionLeaseIndexTests.cs` trong EditMode Test Assembly:

~~~csharp
using NUnit.Framework;

public sealed class VerifiedSessionLeaseIndexTests
{
    [Test]
    public void SameUser_CannotClaimTwoConcurrentClientIds()
    {
        var leases = new VerifiedSessionLeaseIndex();

        Assert.IsTrue(leases.TryClaim("user-42", 7));
        Assert.IsFalse(leases.TryClaim("user-42", 12));
        Assert.AreEqual(1, leases.ActiveUserCount);

        Assert.IsTrue(leases.TryGetActiveClient(
            "user-42", out ulong currentId));
        Assert.AreEqual(7UL, currentId);
    }

    [Test]
    public void ReconnectAfterRelease_GetsOneNewLease()
    {
        var leases = new VerifiedSessionLeaseIndex();

        Assert.IsTrue(leases.TryClaim("user-42", 7));
        Assert.IsTrue(leases.ReleaseClient(7));
        Assert.IsTrue(leases.TryClaim("user-42", 12));
        Assert.AreEqual(1, leases.ActiveUserCount);
        Assert.IsTrue(leases.TryGetActiveClient(
            "user-42", out ulong currentId));
        Assert.AreEqual(12UL, currentId);
    }

    [Test]
    public void OldDisconnect_DoesNotRemoveNewLease()
    {
        var leases = new VerifiedSessionLeaseIndex();

        leases.TryClaim("user-42", 7);
        leases.ReleaseClient(7);
        leases.TryClaim("user-42", 12);

        Assert.IsFalse(leases.ReleaseClient(7));
        Assert.IsTrue(leases.TryGetActiveClient(
            "user-42", out ulong currentId));
        Assert.AreEqual(12UL, currentId);
    }

    [Test]
    public void SameClient_CannotClaimAnotherUser()
    {
        var leases = new VerifiedSessionLeaseIndex();

        Assert.IsTrue(leases.TryClaim("user-42", 7));
        Assert.IsFalse(leases.TryClaim("user-99", 7));
        Assert.IsTrue(leases.TryClaim("user-42", 7));
        Assert.AreEqual(1, leases.ActiveUserCount);
    }

    [Test]
    public void SessionEnd_ResetsAllLeases()
    {
        var leases = new VerifiedSessionLeaseIndex();

        leases.TryClaim("user-42", 7);
        leases.TryClaim("user-99", 8);
        leases.ClearWhenSessionEnds();

        Assert.AreEqual(0, leases.ActiveUserCount);
        Assert.IsTrue(leases.TryClaim("user-42", 12));
    }
}
~~~

**Đây là EditMode unit tests cho lease dictionary**, không spawn NetworkObject và không xác minh Unity Transport. Test pass không chứng minh server thực sự chặn kết nối trùng nếu code Approval chưa gọi `TryClaim` theo đúng lifecycle.

## 9. Điều phối nút Join/Leave/Rejoin trên UI

Không cho nút Join gọi `StartClient()` vô hạn trong mỗi `Update` hoặc mỗi lần nút được bấm khi đang Connecting. Dùng một **state machine** cho session local:

| Trạng thái UI/session | Ý nghĩa | Tác vụ hợp lệ |
| --- | --- | --- |
| **Disconnected** | Chưa có phiên network active. | Chọn endpoint/room, bấm Join/Host. |
| **Connecting** | `StartClient` đã yêu cầu kết nối, chờ approval/transport. | Cancel; không gọi `StartClient` lần nữa. |
| **Synchronizing** | Đã kết nối nhưng cần Scene/NetworkObject state đầy đủ. | Hiện loading; không spawn avatar local. |
| **InGame** | Đã có local PlayerObject và gameplay state sẵn. | Di chuyển/điều khiển, bấm Leave. |
| **Disconnecting** | Đã yêu cầu `Shutdown`/disconnect, chờ cleanup. | Không Join ngay cho đến khi session cũ kết thúc rõ ràng. |
| **RetryableError** | Connection failed/timed out/kick, client đã được cleanup. | Xem lý do; bấm Retry có giới hạn/thủ công. |

### 9.1. Luồng UI an toàn

~~~text
Click JOIN một lần
    |
    v
UI: Connecting; disable button
    |
    v
NetworkManager.StartClient()
    |
    +--> false: khởi động kết nối thất bại → cleanup/Error
    |
    +--> true: chỉ có nghĩa "đã khởi động attempt"
                 |
         Server approval + connection
                 |
        +--------+---------+
        |                  |
    Reject/fail        Connected callback
        |                  |
      Error            Synchronizing
                           |
               Network scene/object sync + local avatar ready
                           |
                         InGame
                           |
                    Click LEAVE
                           |
                  Disconnecting + Shutdown
                           |
                server despawn/release lease
                           |
                      Disconnected
                           |
             User chủ động JOIN lại
~~~

`StartClient()` có thể trả true dù server sau đó từ chối approval. Client **không được** tự đặt trạng thái `InGame` ngay sau lệnh; phải dựa trên sự kiện kết nối, đồng bộ Scene, `OnNetworkSpawn` của player local và điều kiện dữ liệu gameplay đã sẵn.

### 9.2. Reconnect không tự có bằng một nút

Khi client tự rời, gọi API shutdown phù hợp phiên bản NGO và đợi session/transport **thật sự dọn xong** trước khi StartClient mới; UI không khởi tạo đồng thời hai NetworkManagers. Khi mất mạng đột ngột, có thể cần timeout và đường cleanup dài hơn. Với Relay/Lobby, session metadata/join allocation có thể không còn hợp lệ; phải lấy lại hoặc thiết lập lại đúng contract.

Các tình huống cần xử lý riêng:

- **A mất mạng nhưng server chưa hết disconnect timeout:** lease cũ vẫn có thể active. Rejoin A ngay bị từ chối theo policy để **tránh ghost + avatar mới**; client chờ server xử lý, không retry liên tục mỗi frame.
- **A reconnect khi host H đã đóng phiên:** không có server cũ để giữ state; phải báo session ended hoặc tạo phiên mới. NGO mặc định **không có host migration tự động**.
- **A reconnect từ thiết bị khác nhưng dùng cùng tài khoản:** identity backend có thể trùng, nhưng chính sách concurrent sessions phải được xác định; không tự kick người chơi đang active nếu chưa có UX và xác minh.
- **A rời đúng khi đang load Scene:** phải hủy/hoàn tất requests phù hợp, dọn state và tránh spawn player khi client đã bị disconnect.
- **A được approved nhưng Scene sync fail:** không được phát UI “đã vào game”; giải phóng lease/avatar/connection theo policy.

**Bất biến cần giữ:** mỗi user active có **tối đa một avatar gameplay server-authoritative**, kể cả khi request kết nối lặp, timeout hoặc callbacks về khác thứ tự; client không được phép tự quyết định tạo một avatar mới để “sửa” UI loading.

## 10. Ma trận kiểm thử Host + 2 Clients

Chuẩn bị ít nhất **ba instance** của game: một Host H, Client A và Client B. Có thể dùng **Multiplayer Play Mode** hoặc các Player builds riêng nếu phiên bản Unity và package hỗ trợ; kiểm qua **Unity Transport thực** trong môi trường target trước khi nghiệm thu. Với local test, các instance phải có endpoint/port hợp lệ; với Internet test có thể cần Relay, NAT/firewall hoặc backend phiên.

**Cấu hình kiểm thử có thể tái hiện:**

- Cùng build revision, NGO/Transport version, Player Prefab và Network Prefabs list.
- Một NetworkManager cho mỗi instance; **một server authority** cho phiên.
- `LobbyRoom` và `Arena` được khai báo trong build; chuyển Scene qua cơ chế NGO Scene Management.
- Một `NetworkPlayerAvatar` trên đúng mỗi Player Prefab; có NetworkObject đúng root.
- Server có `ServerAvatarAudit`; UI có lựa chọn Host, Join, Leave và hiển thị trạng thái.
- Logging ghi `ClientId`, `NetworkObjectId`, owner, thời điểm spawn/despawn, Scene và connection stage.
- Có thể dùng network simulator của tooling phù hợp NGO version để thêm latency/disconnect **sau khi** baseline hoạt động.

### 10.1. Bảng checkpoint

Các số dưới đây là **kỳ vọng cho kịch bản 1 avatar mỗi client**, không phải log đã đo:

| Bước | Kết nối hiện hành | Avatar networked trên server | Bất biến cần kiểm |
| --- | --- | ---: | --- |
| **T0** Host H đã vào | H | **1** | Một PlayerObject owner H. |
| **T1** A kết nối | H, A | **2** | H/A mỗi người một avatar. |
| **T2** Server load Arena | H, A | **2** | Không spawn thêm avatar vì đổi Scene. |
| **T3** B vào muộn | H, A, B | **3** | B thấy H/A, bản thân B đúng một avatar. |
| **T4** A bấm Leave, server cleanup xong | H, B | **2** | Không còn avatar owner A hoặc ghost. |
| **T5** A join lại, approval + sync xong | H, B, A mới | **3** | A mới một avatar, các replica không bị nhân đôi. |
| **T6** B rời rồi join nhanh | H, A, B mới | **3** | Không có hai avatar cùng user B. |
| **T7** Host Shutdown phiên | Không còn phiên | **0** | Dọn registry/network resources, không còn PlayerObject active của phiên cũ. |

**Đếm ở server**, không cộng tổng GameObjects từ ba máy. Ở T3, nếu mỗi máy có ba replica, có thể có **chín GameObject local trên ba tiến trình**, nhưng chỉ **ba network avatars** trong session. Nếu server báo 4 avatars ở T3 hoặc 3 avatars ở T4 sau cleanup, hãy điều tra duplicate/ghost.

### 10.2. Các phép thử bắt buộc

| Case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| **Late join sau Scene load** | Host/A ở Arena; B join sau khi door/HP đã thay đổi. | B đồng bộ Scene, thấy đúng avatar/door/HP hiện tại. |
| **Leave tự nguyện** | A bấm Leave từ Arena. | Server xóa avatar/lease của A; H/B không còn ghost. |
| **Reconnect mới** | A join lại sau cleanup. | ClientId có thể mới; một avatar A, state authoritative khôi phục theo policy. |
| **Join button spam** | Bấm Join liên tục khi Connecting. | Chỉ một attempt; không gọi StartClient lặp. |
| **Disconnect giữa Sync** | Ngắt client đang load Arena. | Không spawn avatar muộn sau disconnect; lease được dọn. |
| **Late join và Leave đồng thời** | B đang sync thì A rời. | B nhận trạng thái cuối hợp lệ; không tự khôi phục avatar A đã despawn. |
| **Server giữ stale avatar** | Cố tình tạo case test giữ object không owner (test fixture). | Audit báo ghost; approval/reclaim không tạo hai avatar account A. |
| **Sai cấu hình spawn** | Bật cả auto player và manual spawner trong test riêng. | Audit phát hiện duplicate hoặc manual guard từ chối; sửa cấu hình, không ship. |
| **Client/Owner input** | B nhìn avatar A; bấm input B. | Chỉ avatar B nhận input local; A không bị điều khiển bởi B. |
| **Scene transition lặp** | Arena → Lobby → Arena nhiều lần. | Không tăng số player; event subscribers và NetworkManagers không nhân đôi. |
| **Host đóng phiên** | H Shutdown; A/B cố Rejoin. | Không tự nối vào phiên đã mất; hiển thị session ended/fallback. |
| **Network timeout/flap** | Giả lập độ trễ và mất kết nối. | State machine cleanup đúng, retry có giới hạn, không sinh ghost. |

**Khi điều tra, tắt các tính năng nền** chưa cần như spawn NPC/VFX networked hàng loạt để dễ nhìn số avatars; sau đó bật chúng lại để test gameplay thật. Nếu sản phẩm có chế độ spectator không có PlayerObject, điều chỉnh kỳ vọng **0 avatar cho spectator** thay vì bắt mọi connected client phải có một avatar.

## 11. Quan sát log và Network Profiler

Kết hợp **NGO logs**, Unity Profiler/Multiplayer Tools theo package version và `ServerAvatarAudit`. Với mỗi lần join/leave, ghi:

~~~text
Build         : revision a1b2c3 / Unity + NGO + Transport versions
World         : Arena
Server role   : Host H / dedicated server
Event         : ClientConnected / ClientDisconnected
ClientId      : 7
Avatar        : NetworkObjectId=101, OwnerClientId=7
IsPlayerObject: true
Avatar count  : 3 (H, A, B) before A leaves
Checkpoint    : T3 / T4 / T5
Scene sync    : complete / pending / failed
Identity lease: verified-and-claimed / released (no secret logs)
Result        : PASS / FAIL + issue identifier
~~~

Không log **authentication tokens, connection payload secrets hoặc tài khoản cá nhân** vào Console/analytics. Nếu cần điều tra reconnect trên backend, dùng correlation ID an toàn và log được giới hạn truy cập, không phát tán trong screenshot công khai.

### 11.1. Đo những thứ nào?

| Chỉ số | Gợi ý công cụ | Tại sao có ích |
| --- | --- | --- |
| Server avatar count theo ClientId | `ServerAvatarAudit`, NetworkObject registry. | Phát hiện duplicate/ghost chính xác. |
| Số connected clients | `NetworkManager.ConnectedClients` trên server. | So expected players với avatar count. |
| Object ID và owner | `NetworkObjectId`, `OwnerClientId`. | Phân biệt replica của cùng object với hai object thực. |
| Scene sync readiness | Scene events/NetworkObject lifecycle phù hợp version. | Không bật gameplay UI trước khi world sẵn sàng. |
| Join latency/p95 | Timer trong app + logs, chia DNS/Relay/approval/sync. | Phát hiện join chậm không đồng nghĩa duplicate. |
| Sent/received bytes, RPC/NetworkVariables | Multiplayer Tools/Unity Profiler nếu hỗ trợ. | Tìm snapshot lớn, network spam và sync bottleneck. |
| CPU/GC/frame time lúc join | Unity Profiler trên Player. | Late join có thể làm frame giật khi spawn prefab hàng loạt. |
| Disconnect reason/timeout | Transport/NGO logs và server events. | Phân biệt Leave chủ động, auth reject và mất mạng. |

**Không dùng một log `OnClientConnectedCallback` thành công để tuyên bố toàn bộ Scene đã sync.** Và không dùng Network Profiler bytes thấp làm bằng chứng người chơi không bị kẹt trong một state machine. Cần cả dữ liệu network và snapshot logic của game.

## 12. Bài thực hành: người chơi A quay lại sau khi rời trận

### 12.1. Đề bài

Trong game coop `ForestRunner Online`, host **H** mở phòng với `LobbyRoom` và `Arena`. **A** đăng nhập với verified user `user-42`; **B** với `user-99`. Server dùng **phương án A: auto Player Prefab**. Hệ tài khoản cung cấp identity thật đã được xác minh; dữ liệu dưới đây là **giả định phục vụ học tập**.

Diễn biến:

1. H mở phiên, game có **1** avatar H.
2. A kết nối với `ClientId=7`, PlayerObject `NetworkObjectId=101`; server có **2** avatars.
3. Server đổi Scene sang `Arena` và trừ HP A từ 100 xuống **40** qua `NetworkVariable<int> Health`.
4. B vào muộn với `ClientId=8`, PlayerObject `NetworkObjectId=102`.
5. A bấm Leave; backend ghi state A có **40 HP**, NGO despawn PlayerObject A và release lease `user-42 → 7`.
6. A nhấn Join lại; kết nối mới được server cấp `ClientId=12`. Nếu account/lease hợp lệ, avatar A mới được spawn và server **phục hồi HP=40** từ state đáng tin. NetworkObjectId mới do NGO cấp; **không cố tái sử dụng 101 bằng tay**.

Một bug report nói sau bước 6, client B vẫn thấy A cũ đứng yên và A mới đang di chuyển. Người học cần xác định nơi nhân đôi.

### 12.2. Nhiệm vụ

1. Thiết lập `NetworkManager`/Unity Transport, `PlayerAvatar.prefab` và NGO Scene Management. Chọn **auto player creation**; chưa thêm `ServerManualPlayerSpawner`.
2. Gắn `NetworkPlayerAvatar` và `SessionEventObserver`; bảo đảm only-owner input và `Health` do server ghi.
3. Chạy Host H + A rồi server load `Arena`; đặt Health A thành **40** từ code server-authoritative, không để client tự quyết định.
4. Cho B vào **sau** khi Arena đang chạy. Kiểm `OnNetworkSpawn`/NetworkVariable state và ảnh chụp B nhìn A 40 HP.
5. Cho A rời, đợi disconnect/cleanup. Chạy `ServerAvatarAudit.AuditNow` **sau khi server ổn định** và ghi count.
6. Cho A kết nối lại với ClientId mới, dùng identity/lease nếu sản phẩm có auth, kiểm đúng một avatar của A và state gameplay được khôi phục từ server.
7. Nếu thấy ghost A, kiểm có code `Instantiate(playerPrefab)` ở UI/`OnClientConnectedCallback`, object `DontDestroyOnLoad`, bản clone không phải `IsPlayerObject`, reference còn giữ trong pool hoặc spawner bị đăng ký hai lần không.
8. Thử trường hợp **hai lần Join liên tiếp** khi chưa kết nối xong, và trường hợp A reconnect khi server vẫn coi ClientId 7 active; ứng dụng phải không tạo hai avatars.
9. Chạy `VerifiedSessionLeaseIndexTests`, rồi đối chiếu bằng kiểm tra thực trong Player/transport; unit tests không thay được network test.
10. Lập báo cáo checkpoint T0–T7, số avatar trên server, owner/NetworkObjectId và những lỗi đã xử lý.

### 12.3. Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Sau H và A vào, server có mấy avatar? | **2**. |
| Sau khi B vào muộn, server có mấy avatar? | **3** (H, A, B), với đúng một avatar/player active. |
| B có cần nhận lại tất cả RPC damage trước khi vào để biết HP A = 40? | **Không**, state hiện tại phải đến qua NetworkVariable/snapshot phù hợp. |
| A rời và đã cleanup xong, server còn bao nhiêu avatar? | **2** (H, B), không còn ghost A. |
| A vào lại với ClientId 12, server có bao nhiêu avatar? | **3** (H, B, A mới), không phải 4. |
| ClientId 7 có phải danh tính lâu dài của A không? | **Không**; đó là ID của kết nối cũ. |
| Có thể cho client gửi `userId=user-42` rồi tự tin nhận lại nhân vật không? | **Không**; identity phải được server xác thực. |
| Client mới có thể dùng lại NetworkObjectId 101 để nhận quyền không? | **Không nên/không được tự gán**; NGO quản lý NetworkObjectId, không phải account ID. |
| `StartClient()` trả true có nghĩa B đã sync Arena chưa? | **Chưa**; mới khởi động một attempt. |
| Đã gán Player Prefab auto, callback OnConnected có nên thêm `SpawnAsPlayerObject`? | **Không**; đây là nguyên nhân duplicate điển hình. |
| B ở máy riêng có một replica avatar A, host cũng có một replica A: duplicate không? | **Không**, đó là hai bản của cùng NetworkObject trên hai tiến trình. |
| Avatar A cũ còn sau disconnect, audit có thể báo gì? | Owner không connected hoặc count 2 nếu A mới đã spawn. |
| User A đang active ở ClientId 7 mà cố claim ClientId 12? | `TryClaim` trả **false** cho tới khi lease cũ được release. |
| Release ClientId 7 lần hai sau khi A đã claim ClientId 12 có làm mất lease mới? | **Không**, lookup theo client ID cũ trả false. |
| Host đóng phiên thì client có tự tiếp tục dưới host khác không? | **Không mặc định**; cần thiết kế host migration/rehost riêng. |

### 12.4. Lời giải hướng chẩn đoán ghost A

Trên **server**, chọn checkpoint T4 sau khi A rời:

- Nếu `ConnectedClients` không chứa 7 nhưng `SpawnManager.SpawnedObjects` còn `NetworkPlayerAvatar` owner 7, đó là **ghost network object**. Kiểm cleanup/despawn/custom persistence và server authority.
- Nếu server không còn object owner 7 nhưng client B vẫn thấy một mô hình A, tìm **local GameObject clone** không gắn NetworkObject, render pooling hoặc UI ghost chưa xóa.
- Nếu server có hai `NetworkPlayerAvatar` owner 12, rất có thể **hai đường spawn** hoặc callback được đăng ký hai lần; kiểm auto Player Prefab và manual spawner.
- Nếu server có một avatar A nhưng client A có hai cameras/controllers, lỗi có thể là **local-only components** được nhân bản, không nhất thiết là hai NetworkObjects.
- Nếu backend ghi đúng HP 40 nhưng A mới có 100, logic **restore state** chưa được nối từ server vào PlayerObject mới; không sửa bằng cách để client ghi Health tuỳ ý.

**Kết luận chỉ PASS** khi cả server invariant, client view, input ownership và trạng thái gameplay đều đúng sau late join/leave/reconnect.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm và sửa |
| --- | --- | --- |
| Vừa Join đã có **hai avatar** trên server | Vừa dùng auto Player Prefab vừa gọi `SpawnAsPlayerObject` hoặc `Spawn` trong callback. | Chọn **A hoặc B**, không cả hai; audit `NetworkObjectId` và `IsPlayerObject`. |
| Vào muộn thấy cảnh trống hoặc Scene cũ | Không dùng NGO Scene Management, đang sync hoặc asset/scene bị thiếu. | Kiểm server-driven scene load, build scenes, synchronization events. |
| B vào muộn thấy cửa đã mở lại thành đóng | Cửa chỉ cập nhật bằng RPC trước lúc B vào, không có state mới. | Dùng NetworkVariable/network state hiện tại và áp trong `OnNetworkSpawn`. |
| Người cũ rời nhưng avatar vẫn đứng | Custom persistence/`DontDestroyWithOwner`, reference hoặc clone local còn. | Phân biệt ghost networked và local clone; server despawn/ownership policy. |
| Reconnect sinh hai avatar cùng account | Chỉ guard ClientId, không có identity lease hoặc release chưa hoàn tất. | Auth server, `TryClaim`, cleanup cũ trước claim mới, audit. |
| Player mới mang HP mặc định thay vì HP trước khi rời | Gameplay state chỉ sống trong component avatar đã despawn. | Lưu state server-authoritative theo verified user rồi restore có kiểm. |
| B điều khiển được avatar A | Input component bật trên mọi replica, không kiểm `IsOwner`. | Bật input local ở `OnNetworkSpawn` đúng owner; server validate RPC. |
| Host có hai NetworkManagers sau khi đổi Scene | Boot scene persistent bị load lặp hoặc prefab dịch vụ bị Instantiate lại. | Một NetworkManager/transport trên mỗi process, quản lý lifetime rõ. |
| OnClientConnected gọi handler hai lần | Cùng listener được subscribe nhiều lần hoặc tạo hai observer. | Đăng ký `OnEnable`/hủy `OnDisable`; audit số listeners/instances. |
| A bấm Join liên tiếp, lần hai báo lỗi transport | Không khóa trạng thái Connecting. | State machine; một attempt, nút Retry sau cleanup. |
| `StartClient()` true mà không có player | Server chưa approve, Scene sync chưa xong hoặc request fail sau đó. | Đợi callback và local `OnNetworkSpawn`/scene sync completed. |
| Object bị Destroy trực tiếp trên client nhưng server vẫn có | Client local `Destroy` không thay server-owned network state. | Chỉ server có quyền `Despawn` theo policy; request gameplay đúng RPC. |
| `OnNetworkSpawn` đọc UI khác và bị null | Khác thứ tự khởi tạo in-scene/dynamic objects hoặc UI chưa sẵn. | Tách readiness, subscribe sau đúng lifecycle, không lệ thuộc `Start`. |
| Kết nối lại với ClientId mới nhưng server dùng ClientId cũ trong save | Dùng `ClientId` làm account key. | Lưu bằng verified user/account ID, ClientId chỉ dùng cho active connection. |
| Spectator không có avatar nhưng audit báo FAIL | Kỳ vọng sai: spectator được phép không có PlayerObject. | Phân biệt role; audit theo số player hoạt động, không mọi client. |
| Client B thấy avatar A chập chờn/teleport sai | NetworkTransform interpolation/authority, scene spawn, ownership. | Kiểm transform sync và host/client logs, không chỉ đếm avatar. |
| A disconnect giữa load nhưng object sinh sau đó | Pending approval/spawn task không kiểm trạng thái client. | Hủy/rollback pending tasks, xác nhận client vẫn connected trước spawn. |
| Host rời thì mọi client mất phiên | Host vừa là server; session đã kết thúc. | Thiết kế dedicated server/host migration nếu sản phẩm cần. |
| Dữ liệu lease giữ sau một lần StopHost rồi StartHost lại | Registry không được reset khi session kết thúc. | `ClearWhenSessionEnds` và reset service theo phiên mới. |
| Kết quả test tốt trong Editor nhưng Player mạng thật lỗi | Transport firewall/NAT/Relay, CPU/latency hoặc build config khác. | Player builds đa thiết bị, network simulation và server logs. |

### 13.1. Tại sao không giải quyết bằng “Destroy mọi avatar rồi Spawn lại”?

Với hệ thống networked, việc hủy hàng loạt có thể làm mất **health, inventory, authority, references tới object**, đồng thời tạo spike CPU/network. Nếu chỉ xuất hiện duplicate trong một bước join, phải sửa **nguồn duplicate** (hai đường spawn, callback lặp, lease stale), không biến spawn/despawn toàn phiên thành workaround mỗi khi có client mới.

Nếu thật sự cần thay đổi player prefab khi chọn nhân vật, server phải có một giao dịch có thứ tự: **validate yêu cầu → xác định owner hiện tại → despawn/replace theo cơ chế NGO → gắn PlayerObject mới → đồng bộ state**. Không thực hiện điều đó từ mỗi client hoặc từ cả OnNetworkSpawn lẫn OnClientConnected.

## 14. Kiểm soát hiệu năng và độ tin cậy lúc người vào muộn

Late join có thể gây **spike** khi server gửi trạng thái nhiều NetworkObjects và client instantiate nhiều prefab/mesh/audio. Lỗi duplicate khác với lỗi join chậm:

- Với **đúng số avatar** nhưng B đợi tải rất lâu, xem **scene sync, tải prefab/Addressables, network bandwidth, GC và render warmup**.
- Nếu **số avatar tăng sau mỗi lần vào/rời**, ưu tiên lifecycle, registry và owner cleanup.
- Nếu **chỉ client B tạo clone local**, xem code UI/visual/spawn local trên client, không chỉ NetworkManager server.
- Nếu avatar đúng nhưng transform stale, xem authority, NetworkTransform, interpolation và network ticks.

| Mốc cần đo | Điều có thể làm chậm | Công cụ/giải pháp |
| --- | --- | --- |
| Client khởi động request | DNS/Relay/transport setup. | Log latency và endpoint, không spam retries. |
| Server approval | Auth/backend session lease và timeout. | Đo riêng approval time, xử lý bất đồng bộ an toàn. |
| Scene/object synchronization | Asset load, prefab instantiation, NetworkVariable state. | Multiplayer Tools/Profiler, giảm payload, lazy assets nếu phù hợp. |
| Local avatar ready | Camera/UI dependencies, Input Actions, OnNetworkSpawn. | Readiness markers và kiểm owner. |
| Disconnect cleanup | Pending tasks, server-owned state, object despawn. | Audit object count và lease sau cleanup. |
| Reconnect attempt | Lease stale, server timeout, endpoint đổi. | State machine và chờ cleanup, không tạo player tạm local. |

**Không báo chỉ FPS hoặc độ trễ trung bình.** Đo p95/p99 của join duration nếu kịch bản có đủ lượt lặp, CPU/GC spike lúc spawn, bytes network và trạng thái server sau cleanup. Với Android/iOS, test background/foreground và mạng yếu; với dedicated server, đo server CPU/memory khi nhiều người cùng late join. Các công cụ và số liệu có mức hỗ trợ khác nhau theo Unity/NGO/Transport version.

## 15. Checklist trước khi đánh dấu bài thử PASS

- **Cấu hình đúng một nguồn tạo player:** auto Player Prefab hoặc manual server `SpawnAsPlayerObject`; không trộn hai luồng.
- **Server authority rõ:** client không tự tạo PlayerObject; RPC/movement/health được validate theo quyền sở hữu.
- **Một NetworkManager trên mỗi process:** service và event listeners không bị nhân đôi khi load Scene hoặc reconnect.
- **Dùng NGO Scene Management cho scene networked:** late join nhận đúng Scene và trạng thái network objects hiện tại.
- **State quan trọng có snapshot:** NetworkVariables/serialized state cho HP, vị trí, cửa; không dựa vào RPC cũ đã phát trước khi client vào.
- **Input chỉ trên owner:** `OnNetworkSpawn` bật, `OnNetworkDespawn` tắt và unsubscribe.
- **ID đúng phạm vi:** `ClientId` và `NetworkObjectId` không phải account ID; danh tính phải được server xác thực.
- **Lease/cleanup có thứ tự:** một verified user tối đa một active avatar; disconnect cleanup trước khi chấp thuận tạo lại.
- **UI có state machine:** Connecting/Synchronizing/InGame/Disconnecting rõ, không bắn nhiều `StartClient` đồng thời.
- **Quan sát được bất biến:** server audit sau checkpoint join/leave/rejoin và xử lý ghost/local clone riêng.
- **Có test nhiều lớp:** NUnit cho lease, multiplayer session test cho spawn/despawn/late join, Player build cho transport và scene sync.
- **Có fallback khi phiên không còn:** nếu host/server biến mất, thông báo session ended; không giả định có host migration.
- **Không rò dữ liệu:** log client/network object IDs kỹ thuật nhưng không log tokens hoặc nội dung xác thực nhạy cảm.
- **Ghi bằng chứng:** revision, NGO/Transport version, host/client IDs, avatar count, Scene, bước tái hiện và issue owner.

## Ghi nhớ

**Thử vào muộn và kết nối lại trong NGO là bài toán vòng đời network object, không phải chỉ gọi lại StartClient.** Hãy để **server/host quản lý một đường tạo PlayerObject duy nhất**, đồng bộ Scene/trạng thái hiện tại cho client vào muộn, dọn avatar và quyền sở hữu khi client rời. Vì **ClientId thay đổi theo kết nối**, việc khôi phục danh tính và dữ liệu qua reconnect phải dựa trên **identity được server xác thực**, có lease/cleanup chống trùng; không để client tự gửi một ID bất kỳ để chiếm avatar. Kiểm **số avatar thật trên server theo từng checkpoint**, phân biệt replica hợp lệ với clone lỗi, chạy NUnit và kiểm lại bằng **Host + 2 Player clients** trên đúng transport và thiết bị mục tiêu. Chỉ hoàn tất khi **không còn ghost, không có hai người điều khiển một avatar và mọi người nhìn thấy cùng trạng thái gameplay hợp lệ**.
