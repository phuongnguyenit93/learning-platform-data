# Dùng Multiplayer Play Mode để xác nhận mỗi người chỉ điều khiển nhân vật của mình

## 1. Bài toán: ba cửa sổ Unity, nhưng ai đang điều khiển ai?

Một nhóm làm game co-op Unity có ba người chơi. Khi chỉ chạy **Host** trong Editor, nhân vật di chuyển đúng bằng WASD. Nhưng sau khi mở thêm hai client, cả ba nhân vật đôi khi cùng đi theo một phím; ở một máy khác, camera chuyển sang nhân vật vừa kết nối, hoặc một client thấy mình đang điều khiển nhân vật người khác. Lỗi không nhất thiết ở phép cộng vị trí: thường là **quyền sở hữu đối tượng**, **đường nhận input** và **quyền ghi trạng thái mạng** bị trộn lẫn.

**Multiplayer Play Mode (MPPM)** giúp chạy thử nhiều phiên Player trong môi trường Editor theo các khả năng của phiên bản package. Ta dùng nó để trả lời một câu hỏi rất cụ thể: **mỗi người chỉ có thể điều khiển PlayerObject của mình, trong khi vẫn nhìn thấy chuyển động của các nhân vật khác**.

Bài thuộc chương **Phiên chơi với Netcode** của module `GAME_UNITY`. Phạm vi là phát triển game bằng Unity với Scene, GameObject/Prefab, C# và `MonoBehaviour`/`NetworkBehaviour`, đồng bộ trạng thái, xử lý input, Camera và kiểm thử hiệu năng. Kịch bản minh họa dùng **Netcode for GameObjects (NGO)**, **Unity Transport** và **Multiplayer Play Mode**; nếu dùng Netcode for Entities hoặc networking framework khác, cần đổi API nhưng vẫn giữ nguyên nguyên tắc authority/ownership.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Tách rõ **Server**, **Host**, **Client**, **Owner**, **Local Player** và **Remote Proxy** trong một Scene mạng.
2. Cấu hình một `NetworkManager`, một Player Prefab có `NetworkObject` và các phiên Host/Client để kiểm thử bằng MPPM.
3. Viết điều kiện **chỉ local owner đọc input** và chỉ local owner bật Camera/AudioListener.
4. Đưa ý định di chuyển từ owner lên server, rồi đồng bộ vị trí bằng `NetworkTransform` server-authoritative.
5. Kiểm tra log từng replica để chứng minh **một client không điều khiển PlayerObject của client khác**.
6. Thử các trường hợp join muộn, disconnect/reconnect, đổi ownership, despawn, scene transition và lỗi cấu hình thường gặp.
7. Biết giới hạn của MPPM và khi nào phải chuyển sang **Player build trên thiết bị đích**.

**Lưu ý phiên bản:** tên cửa sổ/menu, số phiên MPPM hỗ trợ và API RPC khác nhau giữa Unity Editor, Multiplayer Play Mode, NGO và Transport. Ví dụ C# ở phần code chọn **NGO 2.x với universal RPC** (`[Rpc(SendTo.Server)]`). Với project NGO 1.x, cần thay bằng API `[ServerRpc]` tương ứng và kiểm tra chữ ký/authority theo phiên bản đang dùng. Đừng ghép hai kiểu RPC trong cùng một method.

## 2. Phân biệt các vai trò trước khi viết một dòng input

| Thuật ngữ | Nghĩa trong NGO | Được làm gì? |
| --- | --- | --- |
| **Server** | Phiên giữ quyền mô phỏng authoritative cho luật gameplay theo kiến trúc đã chọn | Xác nhận input, tính vị trí/hitpoint và phát trạng thái. |
| **Client** | Phiên kết nối tới server | Nhận spawn/state, gửi yêu cầu hoặc input theo quyền được cấp. |
| **Host** | Một process vừa đóng vai **server** vừa có **local client** | Phải chạy đúng hai vai trò mà không tạo hai PlayerObject của cùng một người. |
| **Owner** | Client ID sở hữu một `NetworkObject` theo NGO | Có thể được phép gửi owner-restricted RPC và điều khiển input nếu đây là PlayerObject của mình. |
| **Local Player** | PlayerObject đại diện cho client trong phiên đang xét | Đọc input, Camera, UI/haptics cục bộ; không áp dụng cho PlayerObject của người khác. |
| **Remote Proxy** | Replica của PlayerObject người khác trong client hiện tại | Nhận và render state; **không đọc input cục bộ** để tự điều khiển replica. |
| **Observer** | Client được cho phép nhìn thấy một `NetworkObject` | Có thể thấy trạng thái nhưng **không mặc nhiên là owner**. |

**Authority khác ownership.** Client A có thể là owner của nhân vật A để gửi input, nhưng **server** vẫn là nơi kiểm tra tốc độ, va chạm và vị trí cuối cùng. `IsOwner == true` không có nghĩa client được phép gửi “position bất kỳ” rồi server phải chấp nhận.

### Một `NetworkObject`, nhiều bản sao

Giả sử Host có LocalClientId 0, Client A có LocalClientId 1 và Client B có LocalClientId 2. Server tạo ba PlayerObjects với `OwnerClientId` lần lượt 0, 1, 2. Mỗi phiên thấy các replica của các PlayerObjects đang được spawn và quan sát.

| Bản chạy | Player 0 | Player 1 | Player 2 | Đọc input của ai? |
| --- | --- | --- | --- | --- |
| **Host (client 0 + server)** | Local Player, owner=0 | Remote Proxy | Remote Proxy | **Chỉ Player 0**. |
| **Client A (client 1)** | Remote Proxy | Local Player, owner=1 | Remote Proxy | **Chỉ Player 1**. |
| **Client B (client 2)** | Remote Proxy | Remote Proxy | Local Player, owner=2 | **Chỉ Player 2**. |

Đây là **ID minh họa của một lần chạy**, không phải bảo đảm Host luôn có ID 0 hoặc Client A luôn có ID 1 trong mọi lần reconnect/architecture. Đừng hardcode client ID theo thứ tự cửa sổ. Dùng `OwnerClientId`, `NetworkManager.LocalClientId` và trạng thái `IsLocalPlayer` của **phiên hiện tại**.

### Ma trận role và quyền ghi

| Replica | `IsServer` | `IsClient` | `IsOwner` / `IsLocalPlayer` | Hành vi đúng |
| --- | --- | --- | --- | --- |
| Player 0 trên Host | true | true | true / true | Đọc WASD local, gửi input; server tính vị trí. |
| Player 1 trên Host | true | true | false / false | Không đọc WASD cho Player 1; server vẫn mô phỏng Player 1 bằng input nhận từ Client A. |
| Player 1 trên Client A | false | true | true / true | Đọc WASD của A và gửi input; không tự ghi position authoritative. |
| Player 0 trên Client A | false | true | false / false | Chỉ hiển thị và nội suy trạng thái đồng bộ. |
| Player 2 trên Client B | false | true | true / true | Đọc input của B; chỉ bật Camera của Player 2. |
| Player objects trên Dedicated Server | true | false | không phải local player | Mô phỏng, không nhận điều khiển bàn phím/camera cục bộ. |

**Đặc biệt với Host:** chỉ kiểm tra `IsServer` để cho phép input là sai. Host sẽ có `IsServer == true` trên **mọi** PlayerObject, kể cả player của hai client từ xa. Phải tách “đọc input” (`IsLocalPlayer`/`IsOwner`) khỏi “mô phỏng server” (`IsServer`).

## 3. Hai luồng độc lập: input đi lên và trạng thái đi xuống

```mermaid
sequenceDiagram
    participant A as Client A / owner Player 1
    participant S as Server / Host
    participant B as Client B / observer
    A->>A: Read local input, chỉ Player 1
    A->>S: Input RPC của Player 1
    S->>S: Validate sender/owner + input
    S->>S: Simulate Player 1
    S-->>A: NetworkTransform state của Player 1
    S-->>B: NetworkTransform state của Player 1
    B->>B: Render remote proxy Player 1
    B->>B: Không chạy input Player 1
```

**Input RPC không phải snapshot**: nó chỉ là ý định. **NetworkTransform không phải người đọc phím**: nó đồng bộ Transform theo authority được cấu hình. Nếu client tự thay vị trí remote proxy, NetworkTransform server-authoritative có thể sửa ngược lại, gây giật hoặc tranh quyền ghi.

Một mô hình khác có thể dùng **client-authoritative transform** hoặc prediction/reconciliation. Nhưng để xác nhận quyền điều khiển trong bài này, ta chọn **server-authoritative movement**: dễ quan sát nguồn thay đổi state và dễ phát hiện client không đúng owner gửi input. Đây không phải câu trả lời duy nhất cho cảm giác di chuyển của game hành động latency cao.

## 4. Multiplayer Play Mode làm được gì và không làm được gì?

Multiplayer Play Mode là công cụ **thử nhiều player/phiên trong Editor**. Tùy phiên bản, nó cung cấp các virtual player hoặc cửa sổ/phiên Play riêng, giúp kiểm tra **spawn, owner, RPC, disconnect và scene state** nhanh hơn việc build ứng dụng mỗi lần sửa mã.

**MPPM phù hợp khi:**

- Muốn nhìn đồng thời Host, Client A, Client B và xác nhận nhân vật nào di chuyển.
- Thử một Prefab `NetworkObject` được spawn cho mỗi kết nối.
- Xem log `OwnerClientId`, `LocalClientId`, `IsOwner`, `IsLocalPlayer` ở từng replica.
- Kiểm tra Camera và UI của từng client, trạng thái join/leave, event subscription và network despawn.

**MPPM không thay thế:**

- Performance, input và memory đo trên **Android/iOS/PC Player build**.
- Test client qua Internet thật, NAT/firewall, latency/jitter/loss/packet reordering.
- Kịch bản dedicated server deployment, headless build, platform services, mobile background/resume.
- Hệ thống xác thực, connection approval và server anti-cheat; Editor nhiều cửa sổ không chứng minh client không thể sửa packet.

**Đừng coi mọi “virtual player” là một thiết bị vật lý độc lập.** Việc cô lập process, state, input focus và static fields phụ thuộc phiên bản/hình thức chạy của công cụ. Luôn xem **log và trạng thái từng phiên**, không dựa vào tên cửa sổ.

## 5. Chuẩn bị project và cài package

Trong Package Manager, kiểm tra các gói cần thiết theo phiên bản Unity dự án:

| Thành phần | Vai trò | Điều cần xác minh |
| --- | --- | --- |
| **Netcode for GameObjects** | `NetworkObject`, `NetworkBehaviour`, ownership, RPC, `NetworkTransform` | API tương thích với script; các RPC attributes đúng bản NGO. |
| **Unity Transport** | Vận chuyển dữ liệu giữa các phiên mạng | `UnityTransport` được gắn vào `NetworkManager`, địa chỉ/cổng phù hợp. |
| **Multiplayer Play Mode** | Chạy thử nhiều phiên trong Editor | Menu/cửa sổ MPPM hoạt động, bật số virtual players cần thiết. |
| **Input System** (tùy project) | Đọc input qua action maps/control schemes | Nếu dùng Input System mới, thay `Input.GetAxisRaw` trong demo bằng `InputAction`. |
| **Multiplayer Tools / Network Simulator** (tùy nhu cầu) | Mô phỏng latency, jitter, loss nếu hệ hỗ trợ | **Không mặc định** MPPM tự cung cấp cấu hình mạng xấu. |

### Quy trình setup gợi ý

1. Tạo Scene `NetworkOwnershipLab` có sàn, vài vật mốc và một `NetworkManager`.
2. Gắn/khai báo **UnityTransport** đúng cấu hình trong `NetworkManager`; chọn địa chỉ loopback/cổng nhất quán để các phiên thử kết nối được.
3. Tạo **Player Prefab** chứa `NetworkObject`; đặt script điều khiển kế thừa `NetworkBehaviour` và `NetworkTransform` server-authoritative lên chính root PlayerObject hoặc hierarchy hợp lệ.
4. Gán Player Prefab vào cấu hình **Player Prefab** của `NetworkManager`; bật cơ chế tạo PlayerObject tự động khi kết nối nếu dùng luồng mặc định của NGO.
5. Đảm bảo Player Prefab được đưa vào **Network Prefabs registration** theo cơ chế phù hợp phiên bản NGO. Không tự Instantiate một prefab mạng bằng `Object.Instantiate` ở mỗi client rồi kỳ vọng nó tự có network identity.
6. Cung cấp UI/debug nút **Start Host** và **Start Client** hoặc cấu hình auto-start rõ ràng cho từng phiên MPPM. Không để mọi virtual player cùng gọi `StartHost()` trên cùng một cổng.
7. Mở cửa sổ **Multiplayer Play Mode** theo menu của Editor/package đang dùng; bật ít nhất **hai phiên client**, cộng Host. Nếu bản package/hệ thống chỉ hỗ trợ số phiên ít hơn, chia thử nghiệm thành nhiều lượt thay vì đoán.
8. Chạy Play, xác minh mỗi phiên có một `NetworkManager` active với đúng vai trò, ba PlayerObjects xuất hiện, không có lỗi mismatch prefab/protocol.

### Cấu trúc Scene/Prefab minh họa

```text
NetworkOwnershipLab
├── NetworkManager              (UnityTransport + NGO config)
├── SessionDebugUI              (host/client buttons, status)
├── Environment
│   ├── Floor
│   └── SpawnMarkers (3 vị trí cách nhau)
└── PlayerNetworkPrefab         (đăng ký trong NetworkManager)
    ├── NetworkObject
    ├── NetworkTransform        (server-authoritative)
    ├── OwnerMovementController (NetworkBehaviour)
    ├── Capsule / MeshRenderer
    └── LocalCameraRig
        ├── Camera
        └── AudioListener
```

**Quan trọng:** PlayerNetworkPrefab trong sơ đồ là **asset Prefab được đăng ký**, không phải một instance cần đặt sẵn vào Scene. Với NGO player spawn tự động, để một PlayerNetworkPrefab trong Scene **và** để NetworkManager spawn một bản khi client join có thể khiến dư player/camera.

## 6. Ba điều kiện phải đúng để một Player đọc input

Giả sử script gắn **chỉ trên Player Prefab**:

```csharp
// Đường đọc input của client:
if (!IsSpawned || !IsClient || !IsOwner || !IsLocalPlayer)
    return;

// Chỉ PlayerObject thuộc client này mới đi tới Input API.
Vector2 move = ReadLocalInput();
```

| Điều kiện | Vai trò | Không thay thế được điều kiện nào? |
| --- | --- | --- |
| `IsSpawned` | NetworkObject có vòng đời spawn hợp lệ | Một MonoBehaviour active có thể tồn tại trước Network Spawn. |
| `IsClient` | Đang ở client/host side để đọc local input | Dedicated server không có người bấm phím local. |
| `IsOwner` | Client hiện tại sở hữu NetworkObject này | Sở hữu một object khác không nhất thiết là local PlayerObject. |
| `IsLocalPlayer` | Đây là PlayerObject của local client | Không nên đọc input trên projectile, item hoặc drone chỉ vì nó được client sở hữu. |

**Tại sao không chỉ dùng `if (IsOwner)`?** Nếu Player Prefab script chỉ gắn đúng PlayerObject thì thường đủ cho ownership gate. Nhưng trong game lớn, client còn có thể sở hữu NetworkObject khác (đạn, vật cầm, camera rig). Kiểm tra `IsLocalPlayer` cho logic player input làm ý đồ rõ và tránh tái sử dụng script sai đối tượng.

**Không dùng `gameObject.activeSelf` hay `Input.GetKey` để xác định quyền điều khiển.** Tất cả remote proxy đều có thể active và chạy `Update`. Unity sẽ không tự ngăn bạn đọc cùng bàn phím trên mọi replica nếu code không chặn.

## 7. Ví dụ C#: owner-only input, server-authoritative movement

Mục đích demo:

- Mỗi Client chỉ đọc input trên **PlayerObject của chính mình**.
- Input được gửi **từ owner lên server** bằng RPC có xác minh sender.
- **Chỉ server thay `transform.position`**. `NetworkTransform` chuyển state tới các client.
- Camera/AudioListener bên trong Prefab **chỉ bật cho local player**, tránh nhiều camera cùng render và cảnh báo multiple AudioListeners.

### `OwnerMovementController.cs` — NGO 2.x

```csharp
using Unity.Netcode;
using UnityEngine;

// Gắn lên root của Player Prefab có NetworkObject.
// Cần một NetworkTransform server-authoritative trên Prefab.
public sealed class OwnerMovementController : NetworkBehaviour
{
    [Header("Movement do server quyết định")]
    [SerializeField, Min(0.1f)] private float moveSpeed = 4f;
    [SerializeField, Range(5f, 30f)]
    private float inputSendRateHz = 20f;

    [Header("Chỉ local player được dùng")]
    [SerializeField] private Camera playerCamera;
    [SerializeField] private AudioListener playerAudioListener;

    private Vector2 serverMoveInput;
    private float nextInputSendTime;

    private void Awake()
    {
        // Tắt ngay trước NetworkSpawn để remote prefab
        // không có camera/listener active ngoài ý muốn.
        SetLocalPresentation(false);
    }

    public override void OnNetworkSpawn()
    {
        base.OnNetworkSpawn();

        SetLocalPresentation(IsClient && IsOwner &&
                             IsLocalPlayer);

        if (IsServer)
        {
            // Chỉ để dễ phân biệt 3 người trong workshop;
            // hệ spawn production cần quản lý spawn points.
            float x = (OwnerClientId % 4) * 3f;
            float z = (OwnerClientId / 4) * 3f;
            transform.position = new Vector3(x, 0f, z);
        }

        Debug.Log(
            $"[SPAWN] localClient={NetworkManager.LocalClientId}, " +
            $"netId={NetworkObjectId}, " +
            $"owner={OwnerClientId}, " +
            $"IsOwner={IsOwner}, IsLocalPlayer={IsLocalPlayer}, " +
            $"IsServer={IsServer}, IsClient={IsClient}", this);
    }

    public override void OnNetworkDespawn()
    {
        SetLocalPresentation(false);
        serverMoveInput = Vector2.zero;
        base.OnNetworkDespawn();
    }

    public override void OnGainedOwnership()
    {
        base.OnGainedOwnership();
        SetLocalPresentation(IsClient && IsOwner &&
                             IsLocalPlayer);
    }

    public override void OnLostOwnership()
    {
        SetLocalPresentation(false);
        base.OnLostOwnership();
    }

    private void Update()
    {
        if (!IsSpawned || !IsClient ||
            !IsOwner || !IsLocalPlayer)
            return;

        // Demo dùng Legacy Input Manager, yêu cầu
        // Active Input Handling phù hợp trong Player Settings.
        Vector2 input = new Vector2(
            Input.GetAxisRaw("Horizontal"),
            Input.GetAxisRaw("Vertical"));

        // Gửi có giới hạn tần suất, không gửi RPC mỗi render frame.
        if (Time.unscaledTime < nextInputSendTime)
            return;

        nextInputSendTime = Time.unscaledTime +
            1f / inputSendRateHz;

        SubmitMoveInputRpc(Vector2.ClampMagnitude(input, 1f));
    }

    [Rpc(SendTo.Server)]
    private void SubmitMoveInputRpc(
        Vector2 input, RpcParams rpcParams = default)
    {
        if (!IsServer || !IsSpawned ||
            !NetworkObject.IsPlayerObject)
            return;

        // Hợp đồng RPC mặc định cũng có thể hạn chế ownership;
        // kiểm tra sender rõ ràng để demo và audit dễ hiểu.
        if (rpcParams.Receive.SenderClientId != OwnerClientId)
            return;

        if (!IsFinite(input))
            return;

        // Không nhận speed/deltaTime/position từ client.
        serverMoveInput = Vector2.ClampMagnitude(input, 1f);
    }

    private void FixedUpdate()
    {
        if (!IsSpawned || !IsServer)
            return;

        // Server xử lý tất cả PlayerObjects bằng input
        // của owner tương ứng đã được xác minh.
        Vector3 motion = new Vector3(
            serverMoveInput.x, 0f, serverMoveInput.y);
        transform.position +=
            motion * moveSpeed * Time.fixedDeltaTime;
    }

    private static bool IsFinite(Vector2 value)
    {
        return !float.IsNaN(value.x) &&
               !float.IsNaN(value.y) &&
               !float.IsInfinity(value.x) &&
               !float.IsInfinity(value.y);
    }

    private void SetLocalPresentation(bool enabled)
    {
        if (playerCamera != null)
            playerCamera.enabled = enabled;

        if (playerAudioListener != null)
            playerAudioListener.enabled = enabled;
    }
}
```

### Vì sao mã này không khiến cả ba người cùng đi?

Đối với Client A:

1. Replica Player 0 chạy `Update` nhưng `IsOwner == false` và `IsLocalPlayer == false` → **không đọc Input**.
2. Replica Player 1 chạy `Update`, `IsOwner == true` và `IsLocalPlayer == true` → **đọc phím của A**.
3. Replica Player 2 chạy `Update` nhưng không phải local owner → **không đọc Input**.
4. Server nhận `SubmitMoveInputRpc` của Player 1 và kiểm tra sender đúng `OwnerClientId`.
5. `FixedUpdate` trên **server** thay position của Player 1; `NetworkTransform` đồng bộ tới Host và Client B để họ nhìn thấy Player 1 di chuyển.

**Host không phải ngoại lệ:** trên Host, `IsServer` đúng với mọi replica nên server vẫn mô phỏng Player 1/2; nhưng chỉ Player 0 là `IsLocalPlayer`, vì vậy WASD của Host **không gửi input cho Player 1/2**.

### Giới hạn về tính năng và an toàn

Mã chỉ là workshop **kinematic trên mặt phẳng XZ**, chưa có Rigidbody, collision, slope, jumping, input buffering, network tick reconciliation hay validation tốc độ gửi RPC. Cần thêm những tính năng đó trước khi dùng cho game hành động thật. Đặc biệt:

- `UnityTransport` và NGO có tick riêng; `FixedUpdate` là **physics timestep Unity**, không mặc định là network tick. Code cố ý chỉ dùng nó để demo server movement; sản phẩm nên thiết kế tick scheduler rõ.
- Server clamp hướng và tự quyết speed, nhưng vẫn phải **giới hạn rate**, kiểm tra state gameplay, cooldown và collision để chống gian lận hoặc RPC flood.
- Client gửi input theo chu kỳ; nếu kết nối mất, `serverMoveInput` cuối cùng có thể còn khác zero làm nhân vật tiếp tục đi. Production cần **input timeout/neutral fallback**.
- Dùng `Input.GetAxisRaw` đòi Legacy Input Manager hoặc chế độ hỗ trợ cả hai. Nếu project chỉ dùng **Input System package**, dùng `InputAction.ReadValue<Vector2>()` trong callback owner, không đổi netcode authority.
- Một số phiên bản NGO khác nhau về `[Rpc]`, `RpcParams` và callbacks. Bảo đảm script biên dịch với **package đang khóa phiên bản**; đừng trộn snippet NGO 1.x/2.x.
- `NetworkTransform` cần được cấu hình **server-authoritative** (mặc định trong cách dùng phổ biến của NGO); đừng gắn thêm component client-authoritative rồi đồng thời để server ghi cùng Transform.
- Chỉ dùng `NetworkManager` của phiên đang chạy; MPPM có nhiều phiên mô phỏng, không lưu static client ID từ lần Play trước.

## 8. NetworkTransform không tự xác nhận quyền điều khiển

`NetworkTransform` đồng bộ transform (position, rotation, scale tùy cài đặt). **Nó không quyết định ai được đọc bàn phím.** Nếu bạn gắn script di chuyển local lên mọi prefab mà không kiểm tra owner, một client có thể tự sửa remote transform trong vài frame, rồi bị NetworkTransform sửa ngược lại.

| Cấu hình | Ai thực sự ghi Transform? | Điều nên kiểm tra |
| --- | --- | --- |
| **Server-authoritative NetworkTransform** | Server là nguồn state chính | Client chỉ gửi input; chỉ server chạy movement/physics; mọi client render state nhận. |
| **Client-authoritative NetworkTransform** | Owner có quyền ghi state theo architecture tương ứng | Client có thể di chuyển object sở hữu; server **phải xác minh** nếu game cần công bằng/chống cheat. |
| **Transform thuần, không đồng bộ** | Mỗi replica tự có Transform riêng | Một client di chuyển nhưng những người khác không thấy cập nhật. |
| **Hai hệ cùng cập nhật** | Ví dụ owner script + server NetworkTransform | Rubber-band, jitter hoặc quyền ghi xung đột; phải chọn một mô hình. |

Trong bài này, **đúng một đường input** là điều kiện cần, nhưng chưa đủ. Còn phải kiểm tra **đúng một authority ghi trạng thái** và **trạng thái được replication** tới các observer.

### Một phép thử phân biệt nhanh

Cho Host bấm sang phải 2 giây. Nếu Host Player 0 di chuyển nhưng Client A thấy Player 0 đứng yên, nghi vấn là **NetworkTransform/observer/synchronization**. Nếu cả Player 0 và Player 1 trên Host cùng di chuyển, nghi vấn là **input gate/ownership**. Hai triệu chứng giống “mạng không đúng” nhưng root cause khác nhau.

## 9. Bật Camera, AudioListener và UI của đúng Local Player

Trên mỗi Client, cả ba Player Prefabs có thể tồn tại. Nếu mỗi Prefab chứa Camera enabled theo mặc định, có thể có ba Camera cùng render và nhiều AudioListeners được bật. Cả ba prefab có thể cùng chạy camera-follow script.

### Quy tắc

- **Local player:** Camera/AudioListener/controller feedback có thể bật; UI gameplay theo local player.
- **Remote player:** Camera/AudioListener cục bộ trong remote prefab phải tắt; chỉ hiển thị mesh/animation/VFX remote.
- **Dedicated server:** Không cần Camera gameplay hoặc AudioListener người chơi.
- **Host:** Chỉ Camera của local Host Player bật; PlayerObject của remote client không được bật camera trên Host.

**Tốt hơn cho game lớn:** tách Camera khỏi Player Prefab, có một `LocalCameraRig` do client giữ. Khi `IsLocalPlayer` xuất hiện, camera này follow đúng local object; khi despawn, gỡ target. Cách này giảm số Camera component trong mỗi remote prefab và tránh race bật/tắt trước network spawn.

### Khi nào không được dùng `IsOwner` đơn thuần cho UI?

Client có thể sở hữu một drone, projectile, item hoặc seat. Nếu script UI chỉ kiểm tra `IsOwner`, khi chuyển ownership item nó có thể tự tạo **HUD thứ hai**. Đối với HUD một người chơi, hãy bind tới **PlayerObject/IsLocalPlayer** hoặc hệ player identity đã xác minh, không tạo HUD cho mọi owned NetworkObject.

## 10. Debug ID: nhận biết đúng ba góc nhìn

Trong một lần chạy MPPM, hãy ghi thông tin trên **mỗi replica**:

```text
[SPAWN]
  localClient = client ID của phiên hiện tại
  netId = NetworkObjectId được đồng bộ
  owner = OwnerClientId của PlayerObject
  IsServer / IsClient
  IsOwner / IsLocalPlayer
```

### Đọc một tập log minh họa

| Phiên đang đọc log | Object | localClient | owner | IsLocalPlayer | Expected |
| --- | --- | ---: | ---: | --- | --- |
| Host | Player 0 | 0 | 0 | true | Owner-only Camera và input bật. |
| Host | Player 1 | 0 | 1 | false | Remote Camera/input tắt; server mô phỏng input của A. |
| Host | Player 2 | 0 | 2 | false | Remote Camera/input tắt; server mô phỏng input của B. |
| Client A | Player 0 | 1 | 0 | false | Proxy chỉ nhận state. |
| Client A | Player 1 | 1 | 1 | true | Local A đọc phím. |
| Client A | Player 2 | 1 | 2 | false | Proxy chỉ nhận state. |
| Client B | Player 0 | 2 | 0 | false | Proxy chỉ nhận state. |
| Client B | Player 1 | 2 | 1 | false | Proxy chỉ nhận state. |
| Client B | Player 2 | 2 | 2 | true | Local B đọc phím. |

**NetworkObjectId không phải OwnerClientId.** NetworkObjectId là danh tính đối tượng mạng; OwnerClientId là danh tính client sở hữu. Không dùng tên Prefab, thứ tự Instantiate hoặc `GetInstanceID()` của Unity để thay thế hai ID này.

**Log minh họa không có nghĩa NGO bảo đảm các client ID theo đúng dãy 0,1,2 mọi lần.** Khi chạy thật, kiểm tra ID của mỗi phiên rồi lập ma trận theo dữ liệu nhận được.

### Một điểm đo rất hữu ích

Trên từng phiên client, đếm **số PlayerObject có `IsLocalPlayer == true`** trong các object đang spawn và quan sát. Với setup một người chơi mỗi kết nối, **kỳ vọng đúng 1**. Nếu 0, có thể PlayerObject chưa spawn, NetworkManager không tạo player hoặc chưa connected. Nếu từ 2 trở lên, xem lỗi spawn thủ công/double registration/player identity hoặc code đọc role không đúng.

Không áp tiêu chí “đúng một IsOwner” cho mọi NetworkObject trong game: client có thể hợp lệ sở hữu nhiều object khác. Mục tiêu bài là **một local PlayerObject và input gate đúng**.

## 11. Quy trình Multiplayer Play Mode với Host và hai Client

Giả sử project có Player Prefab như phần 7, NetworkManager đã tham chiếu prefab, không có PlayerObject đặt thủ công trong Scene.

### Giai đoạn A — Chạy Host một mình

1. Chọn phiên Editor chính làm **Host**, những phiên còn lại chưa kết nối.
2. Gọi `NetworkManager.StartHost()` từ nút debug/menu; xác minh Host và local client cùng hoạt động.
3. Kiểm tra **chỉ một PlayerObject** spawn cho Host. Trong log của object này, `IsServer=true`, `IsClient=true`, `IsLocalPlayer=true`.
4. Bấm WASD ở cửa sổ Host đang nhận focus: **chỉ Player Host** di chuyển.
5. Kiểm tra không có hai AudioListener, không có camera của proxy khác bật.

Nếu Host không di chuyển, tách nguyên nhân: `Input.GetAxisRaw` không trả dữ liệu, prefab không có script, `IsLocalPlayer` không đúng, RPC không tới server hay NetworkTransform không cập nhật? Đừng đổi hết cấu hình cùng lúc.

### Giai đoạn B — Kết nối Client A

1. Trong MPPM, bật một virtual player/client theo cấu hình package; đảm bảo kết nối tới Host, **không gọi StartHost lần thứ hai**.
2. Server/Host cần có PlayerObject sở hữu bởi Client A. Mỗi phiên được quan sát thấy Player Host và Player A.
3. Ghi log từ **Host**: Player A có `owner=A` nhưng `IsLocalPlayer=false` trên client Host.
4. Ghi log từ **Client A**: Player A có `IsLocalPlayer=true` và `IsOwner=true`; Player Host là proxy.
5. Đưa focus vào cửa sổ Client A, bấm sang trái: chỉ Player A thay vị trí trên **cả Host và Client A**.
6. Đưa focus vào cửa sổ Host, bấm sang phải: chỉ Player Host thay vị trí. Không phải Player A.
7. Đo camera: Client A nhìn từ Player A; Host nhìn từ Player Host.

### Giai đoạn C — Kết nối Client B

1. Bật client thứ hai theo khả năng MPPM; mỗi client kết nối tới cùng host endpoint.
2. Xác nhận có ba PlayerObjects trên mỗi phiên được phép quan sát.
3. Lần lượt focus từng cửa sổ để thử **WASD của Host, A, B**. Mỗi lượt chỉ một PlayerObject có state thay đổi do input tương ứng.
4. Đối chiếu vị trí sau mỗi lượt ở cả ba phiên: proxy của cùng `NetworkObjectId` phải tiến tới cùng trạng thái server; có thể có trễ/nội suy.
5. Thử mở/đóng bảng Settings trên Client B: không được tự sửa UI/Camera của Client A; NetworkManager vẫn connected.
6. Không cần ép FPS, latency hoặc frame ordering của ba cửa sổ giống nhau; mục tiêu hiện tại là **ownership/control isolation**.

### Giai đoạn D — Thử tình huống xấu

1. Client A mất kết nối hoặc đóng virtual player: Player A được despawn/cleanup theo chính sách session, Client B và Host không đột ngột nhận input A.
2. Client A reconnect: xem có PlayerObject mới/ID mới, không hardcode ID cũ; camera chỉ bind cho local player hiện tại.
3. Player B bị server despawn rồi spawn lại: `OnNetworkDespawn` tắt camera cũ và unsub callback.
4. Nếu có đổi ownership theo gameplay, **server** làm thao tác đổi; owner cũ dừng input, owner mới tiếp quản theo policy, camera và input gate cập nhật.
5. Thử Scene chuyển từ Lobby sang Game bằng cơ chế Netcode scene management của dự án; không tạo duplicate NetworkManager và PlayerObject.

## 12. Input focus: lỗi giao diện hay lỗi ownership?

Trong MPPM, người dùng có thể nhấn phím ở **cửa sổ không có focus**. Khi không có input, điều đó không tự là lỗi Netcode. Ngược lại, nếu một tool mô phỏng hoặc Input System dùng chung thiết bị giữa các phiên theo cách khác dự kiến, người thử có thể thấy nhiều cửa sổ cùng nhận input.

### Phép thử để tách hai nguyên nhân

| Hiện tượng | Điều cần làm trước |
| --- | --- |
| Client A không di chuyển khi bấm WASD | Focus cửa sổ Client A, kiểm tra action map, log giá trị input và `IsLocalPlayer`. |
| Cả ba nhân vật đều di chuyển trong một cửa sổ | Kiểm tra script có chạy input trên mọi replica không; đặt breakpoint ngay **trước `Input.GetAxisRaw`**. |
| Host bấm phím làm Client A proxy di chuyển trên Host | Kiểm tra role gate trên Player A, có nhiều script movement/Camera follow, và authority của NetworkTransform. |
| Một nhân vật chỉ di chuyển trong một viewport | Kiểm tra network spawn/NetworkTransform/observer, không chỉ input. |
| Input được gửi nhưng Server từ chối RPC | Kiểm tra `OwnerClientId`, sender, ownership restriction và phiên kết nối. |
| Player A di chuyển trễ rồi quay về vị trí cũ | Có thể do server-authoritative correction hoặc hệ khác ghi Transform client; xem cả hai đường ghi. |

**Bằng chứng mạnh nhất:** với Client A được focus, trên đúng **replica local Player A** thấy log/gắn breakpoint vào `SubmitMoveInputRpc`; trên server chỉ **Player A** cập nhật position; Player Host/B không đổi; mọi client thấy cùng NetworkObject A sau replication. Đừng suy từ việc camera đang nhìn một nhân vật nào đó.

### Input System mới

Nếu dùng Input System package, không gọi `Input.GetAxisRaw` trong project chỉ bật New Input System. Tạo `InputActionAsset` có action `Move` dạng Vector2, đọc bằng `MoveAction.ReadValue<Vector2>()` **chỉ từ local Player** hoặc một local input service.

Nếu Player Prefab có `PlayerInput`, các instance remote cũng có thể tồn tại và tự bật action map nếu không tắt. Cần bật input component/channels **chỉ cho `IsLocalPlayer`** sau spawn, và tắt khi mất ownership/despawn. Việc ghép input devices cho nhiều Editor virtual players phụ thuộc MPPM và phiên bản Input System; **không dùng cùng một keyboard làm bằng chứng mỗi phiên có input độc lập**.

## 13. Camera và audio: phép kiểm thử thường bị quên

Một lỗi thường gặp là số người điều khiển đúng nhưng camera sai:

- Player Prefab có Camera enabled trong asset; mọi replica spawn đều có camera active trước khi xử lý ownership.
- Một `CameraFollow` dùng `FindWithTag("Player")` nên chọn instance đầu tiên thay vì local PlayerObject.
- Host có Scene Camera và Player Camera cùng active.
- Một `AudioListener` từ Scene và các Player Prefabs đều enabled, gây warning và audio behavior khó đoán.

**Giải pháp:** tạo camera local một lần, hoặc tắt Camera/Listener ngay ở `Awake` như ví dụ và chỉ bật trong `OnNetworkSpawn` khi local PlayerObject. Nếu có camera gameplay tồn tại từ Scene, chỉ giữ một AudioListener active theo chính sách; màn hình menu và gameplay có thể cần chuyển listener.

### Chỉ số QA tối thiểu

| Kiểm tra | Host | Client A | Client B |
| --- | --- | --- | --- |
| Local player nhận input | 1 | 1 | 1 |
| Camera gameplay active cho local player | 1 | 1 | 1 |
| Remote-owned player có camera active | 0 | 0 | 0 |
| PlayerObjects đang quan sát | 3 | 3 | 3 |
| AudioListener active trong gameplay (theo thiết kế 3D đơn giản) | 1 | 1 | 1 |

Đây là bảng kỳ vọng cho **bài lab một client một player và cùng observer scope**. Trong một game spectator, split-screen, camera cutscene hoặc interest management, số camera/player objects có thể khác có chủ đích; test phải nêu contract trước khi đặt ngưỡng PASS.

## 14. Join, disconnect và reconnect không được tái sử dụng quyền cũ

Client ID, PlayerObject và ownership có lifecycle. Khi một người rời lobby rồi vào lại, người mới có thể nhận ID khác; một object cũ có thể đã được despawn, hoặc gameplay dùng một object mới sau respawn.

### Những dữ liệu cần làm mới

1. Local Player reference/Camera target.
2. Input Action subscriptions hoặc local input service binding.
3. `NetworkObjectId` và `OwnerClientId` được nhìn thấy trong phiên mới.
4. Buffers input/prediction (nếu dự án có), thứ tự tick/sequence và trạng thái movement.
5. Tương tác với scene HUD (inventory, camera follow, audio listener).
6. RPC/event listeners đã đăng ký ở `OnNetworkSpawn` và phải gỡ ở `OnNetworkDespawn`.

**Không khẳng định `OnDestroy` luôn chạy đúng thời điểm network despawn.** Một object có thể **despawn nhưng chưa bị Destroy** (ví dụ pooling). Dùng hook mạng phù hợp để dọn các thành phần được quản lý bởi session, còn `OnDisable`/`OnDestroy` theo vòng đời GameObject cho tài nguyên local khác.

### Nếu quyền sở hữu thay đổi

`NetworkObject.ChangeOwnership(clientId)` là thao tác phía server trong những API NGO có hỗ trợ. Khi gọi theo quy tắc trò chơi:

- Owner **cũ** phải dừng input, camera/interaction gắn với object đó theo thiết kế.
- Owner **mới** bắt đầu đọc input **chỉ nếu object đó thực sự là local player hoặc controllable object mà game cho phép**.
- Server phải kiểm tra controller state, quyền và session; **không cho client tự yêu cầu chuyển ownership tùy ý**.

Với **PlayerObject**, việc đổi ownership giữa người chơi không phải mẫu mặc định của game co-op đơn giản; có thể cần điều chỉnh player identity và camera/local-player semantics. Mã ví dụ có `OnGainedOwnership`/`OnLostOwnership` để tránh camera bị bỏ quên, nhưng **không tự bảo đảm thay owner biến object thành PlayerObject của local client**. Phần này là case mở rộng, cần test riêng.

## 15. Quyền điều khiển không chỉ ở vị trí: RPC và tương tác

Một Player có thể bị gate di chuyển đúng nhưng client vẫn gửi RPC tương tác thay nhân vật khác, chẳng hạn:

```text
InteractRequest(targetNetworkObjectId, playerNetworkObjectId)
```

Server không được tin `playerNetworkObjectId` do client đưa vào là “nhân vật của tôi”. Thay vào đó, lấy **sender client ID** từ RPC context, tìm authoritative PlayerObject thuộc sender, kiểm tra khoảng cách, cooldown, state, target tồn tại và quyền tương tác.

| Hành động | Client gửi gì? | Server kiểm tra gì? |
| --- | --- | --- |
| Di chuyển | Input direction/action theo tick | Sender sở hữu player, input hữu hạn, tốc độ/physics hợp lệ. |
| Nhảy | Nút nhảy hoặc command | Đúng owner, grounded, cooldown, state animation/ability. |
| Nhặt vật | Target NetworkObject ID | Player của sender trong phạm vi, target còn tồn tại, item chưa được lấy. |
| Bắn | Trigger, aim input/timestamp trong policy | Quyền bắn, ammo, fire rate, lag compensation khi cần. |
| Đổi tên nhân vật | Chuỗi đề nghị | Quyền account, độ dài, nội dung và uniqueness/rate limits. |
| Mua vật phẩm/cộng tiền | ID hành động hoặc yêu cầu | Server/commerce backend xác minh transaction, không tin position/inventory client. |

**Chặn input trên UI không phải chống gian lận.** Client bị sửa đổi có thể gọi trực tiếp RPC với payload giả. Server authority và validation vẫn bắt buộc cho gameplay/currency, dù bài lab MPPM đã chứng minh chỉ local input được đọc trong bản client nguyên vẹn.

## 16. Các dấu hiệu chọn sai thời điểm khởi tạo

Trên network prefab, `Awake` và `Start` là lifecycle Unity, còn `OnNetworkSpawn` gắn với lifecycle Netcode. Với **dynamically spawned NetworkObjects** và **in-scene placed NetworkObjects**, thứ tự một số callback có thể khác nhau tùy loại và version.

| Cần làm | Vị trí gợi ý |
| --- | --- |
| Cache reference component, tắt camera mặc định | `Awake` khi chỉ dùng các component local đã gán. |
| Đọc `OwnerClientId`/`IsOwner`, bật input của local player | `OnNetworkSpawn`. |
| Bắt đầu subscription network/session | `OnNetworkSpawn`, kèm guard có owner/session. |
| Hủy subscription network/input, clear target | `OnNetworkDespawn`, và xử lý ownership changes khi cần. |
| Khởi tạo tham số inspector/visual không phụ thuộc network | `Awake`/`Start` theo logic Component. |
| Thực hiện chuyển scene network cho các client | Theo NetworkManager/NGO scene management của project, không tự scene-load riêng một client nếu game yêu cầu đồng bộ. |

**Không gọi `IsOwner` ở `Awake` rồi lưu thành một bool bất biến cho cả đời object**: ownership có thể chưa sẵn sàng lúc đó hoặc thay đổi về sau. Kiểm tra trong hook đúng, và khi input chạy cần guard runtime.

### Khi chỉ Client A không thấy Player B

Đừng tự tạo thêm GameObject bằng `Instantiate` trên Client A để “vá hình”. Kiểm tra:

- Player Prefab/network prefab registration.
- NetworkObject được server spawn và observer visibility.
- Scene load/NetworkSceneManager đồng bộ.
- Client A thật sự connected tới cùng Host/endpoint.
- Object bị despawn hoặc có interest management.
- NetworkTransform/renderer enabled đúng theo authority.

## 17. Trình tự debug nếu mọi nhân vật cùng di chuyển

Đi từ nơi có khả năng phân biệt cao nhất:

1. **Đặt breakpoint ở đường Input**: có bao nhiêu replica chạy `Input.GetAxisRaw` trong một phiên? Với ba PlayerObjects, chỉ **một** được đi tới câu lệnh.
2. **Xem log role**: instance nào có `IsLocalPlayer`, `IsOwner` và owner ID? Có đúng một PlayerObject local?
3. **Xem sự kiện RPC**: từ sender nào, trên PlayerObject nào? Server có bỏ RPC gửi sai owner không?
4. **Xem nơi ghi Transform**: server ghi một nơi hay client cũng gọi `transform.position +=` trên remote?
5. **Xem NetworkTransform authority**: server vs owner authority, có component sync trùng không?
6. **Xem Camera/UI**: có phải đang nhìn nhầm nhân vật chứ không thật sự điều khiển nhầm?
7. **Kiểm tra MPPM focus/Input System**: thiết bị input có được route sang phiên mong muốn không?
8. **Chạy riêng hai player** để loại biến thứ ba rồi quay lại ba player; test cả Host là người nhấn phím và Client là người nhấn.

### Ba cách sửa tưởng đúng nhưng sai

- **Sai:** `if (IsServer) ReadInput()`. Host server nhìn thấy mọi PlayerObject; lỗi càng nặng.
- **Sai:** `if (OwnerClientId == 0) ReadInput()`. Chỉ Host được điều khiển; client khác bị khóa.
- **Sai:** `transform.position += input` trên mỗi replica rồi để NetworkTransform tự sửa. Tạo quyền ghi xung đột và jitter.

**Đúng với bài lab:** local PlayerObject đọc input, gửi tới server; server validate và mô phỏng; remote proxies chỉ nhận state.

## 18. Ma trận QA bắt buộc cho bài thực hành

| Mã | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| N01 | Host khởi tạo một mình | Chỉ một PlayerObject, Camera/AudioListener của Host đúng. |
| N02 | Client A join | Mỗi phiên quan sát đúng số PlayerObjects, owner IDs theo server. |
| N03 | Client B join | Host + hai client cùng nhìn ba nhân vật khi không có interest filtering. |
| N04 | Host bấm WASD | Chỉ Player Host thay state do input Host; A/B remote thấy replication. |
| N05 | Client A bấm WASD | Chỉ Player A di chuyển; Host/B không đọc input A cho object khác. |
| N06 | Client B bấm WASD | Chỉ Player B di chuyển; Host/A thấy Player B. |
| N07 | Bấm từng cửa sổ MPPM theo focus | Input được gán đúng phiên; nếu focus không đúng, phân biệt với lỗi ownership. |
| N08 | Kiểm log tất cả replicas | Mỗi client có đúng một PlayerObject với `IsLocalPlayer=true`. |
| N09 | Kiểm remote cameras/listeners | Remote PlayerObjects không có Camera/AudioListener cục bộ đang bật. |
| N10 | Server nhận RPC từ owner hợp lệ | SenderClientId khớp OwnerClientId và server chấp nhận input. |
| N11 | Gửi RPC từ non-owner trong test an toàn | Bị RPC ownership/security kiểm tra/từ chối; không dịch chuyển người khác. |
| N12 | Sửa remote transform thử trong Editor (negative test) | Server-authoritative state sửa về, không chấp nhận remote làm authority. |
| N13 | Disable PlayerObject và spawn lại | Input/camera được tắt khi despawn, bind đúng khi spawn mới. |
| N14 | Client A disconnect | Player A cleanup theo chính sách, B không nhận điều khiển A. |
| N15 | Client A reconnect | Không dùng owner ID cũ; một local PlayerObject mới hoạt động đúng. |
| N16 | Host stop/restart session | Không còn NetworkManager/player/camera stale từ session trước. |
| N17 | Late join khi hai người đang di chuyển | Người mới thấy state đúng, chỉ điều khiển local Player. |
| N18 | Load Lobby → Gameplay với NetworkSceneManager | Không double spawn PlayerObject, ownership giữ đúng. |
| N19 | Client-own item/projectile | `IsOwner` của item không làm bật Player HUD/input thứ hai. |
| N20 | Dedicated server không có local client | Không đọc Input/khởi tạo local camera trên server. |
| N21 | Server gửi state với độ trễ giả lập riêng (nếu tool hỗ trợ) | Input ownership vẫn đúng; tách delay/visual smoothness. |
| N22 | Player build Android/PC cùng server | Kết quả role và ownership tương ứng, không phụ thuộc MPPM. |
| N23 | 10 phút chơi đổi camera/respawn | Không leak event, extra camera hoặc local input duplicate. |
| N24 | Hai client tương tác cùng một item | Server xác minh quyền/khoảng cách, chỉ một thao tác hợp lệ nếu item dùng một lần. |

**Không chạy negative test gửi RPC gian lận trên môi trường production.** Dùng sandbox, server thử nghiệm và bản debug có kiểm soát. Đặc biệt N11/N12 là **phép thử phát hiện lỗi thiết kế**, không phải chỉ dẫn can thiệp vào người chơi khác.

### Phiếu ghi kết quả

```text
Build/Commit:
Unity version:
NGO / Transport / Multiplayer Play Mode versions:
Role đang kiểm thử: Host | Client A | Client B
LocalClientId:
PlayerObject NetworkObjectId:
OwnerClientId:
IsOwner / IsLocalPlayer / IsServer / IsClient:
Số PlayerObjects quan sát:
Số Camera/AudioListeners local active:
Input focus / device:
Expected: chỉ PlayerObject local đổi state do input
Actual: ...
PASS / FAIL / N/A:
Ảnh hoặc log role / reproduction steps:
```

Không ghi PASS chỉ vì “cả ba cửa sổ có nhân vật”. Cần bằng chứng **input của mỗi phiên không chạm sai object**, đúng camera, state nhìn thấy từ server và hệ vẫn đúng sau reconnect/despawn.

## 19. Performance, latency và điều gì nên đo sau khi đúng ownership

Một chức năng đúng trong MPPM vẫn có thể tốn CPU/GPU/network:

| Chỉ số | Lý do đo | Nơi đo phù hợp |
| --- | --- | --- |
| **Network tick / RPC rate** | Gửi input theo frame có thể tạo hàng trăm RPC/giây | NGO/Transport metrics, Player logs có kiểm soát. |
| **Bytes/s và packets/s** | Player count tăng khiến server gửi snapshot cho nhiều observers | Multiplayer Tools/network metrics, backend/transport. |
| **Frame time P50/P95** | NGO serialization, input và NetworkTransform có thể tạo spike | Unity Profiler ở Player build. |
| **GC Alloc** | Log/allocations mỗi callback/update có thể làm giật | Unity Profiler CPU/GC. |
| **Ownership/control correctness** | Bao nhiêu local PlayerObjects và RPC sai owner? | QA role matrix và server validation logs. |
| **Replication delay** | Remote có thấy movement kịp không? | Network time/logs, mô phỏng latency và Player builds. |
| **Scene/reconnect memory** | NetworkObject/prefab listener bị giữ sau nhiều vòng? | Memory Profiler và OS process footprint. |

**Đừng tối ưu smoothing trước khi xác minh quyền điều khiển.** Interpolation giúp remote chuyển động mượt hơn; client prediction giúp owner đỡ cảm giác trễ. Nhưng cả hai **không tự sửa** việc một client đang đọc input của PlayerObject sai.

### Server-only simulation trong ví dụ có hạn chế nào?

Nếu RTT cao, owner sẽ đợi server position phản hồi trước khi nhìn thấy kết quả, nên có thể cảm thấy trễ. Game action thật thường cần **prediction và reconciliation theo tick**. Tuy nhiên cần tách test:

1. **Bài lab hiện tại:** mỗi input chỉ điều khiển đúng object, server là authority.
2. **Bài test tiếp theo:** chủ sở hữu được prediction và reconcile nhưng không cấp quyền cho remote proxy.
3. **Bài performance:** gửi input theo network tick, giảm băng thông, đo frame pacing và mức CPU/GPU.

Không đưa prediction vào ngay từ đầu khiến khó phân biệt lỗi authority với lỗi visual correction.

## 20. Bài tập: ba người chơi qua Multiplayer Play Mode

### Dữ kiện

Một nhóm kiểm thử Scene `NetworkOwnershipLab` với **Host H**, **Client A**, **Client B** và server-authoritative `NetworkTransform`. Giả định lần chạy này:

- H có `LocalClientId = 0`, A có `LocalClientId = 1`, B có `LocalClientId = 2`.
- Có đúng **ba PlayerObjects** đã spawn, owner IDs 0, 1, 2. Không có spectator hoặc interest filtering.
- Mỗi PlayerObject có `OwnerMovementController` và chỉ local player có Camera active.
- Move speed do server ấn định là **4 m/s**; nút WASD gửi hướng đã clamp tới độ dài tối đa 1.
- Physics timestep trên server là `0,02 s`; **không xét latency/packet loss**, hệ luôn nhận input đúng trước frame cần mô phỏng và chỉ một người bấm mỗi lượt.
- Vị trí ban đầu: Player 0 ở `(0,0,0)`, Player 1 ở `(3,0,0)`, Player 2 ở `(6,0,0)`.

**Thử nghiệm 1:** A giữ hướng +X trong đúng **2,0 giây** mô phỏng; H và B không nhấn phím.

**Thử nghiệm 2 (độc lập, reset về vị trí ban đầu):** H giữ hướng +Z trong đúng **1,5 giây**; A và B không nhấn phím.

### Yêu cầu

1. Viết bảng quyền của H/A/B: trong mỗi phiên, đối với mỗi PlayerObject, `IsOwner`, `IsLocalPlayer` là true hay false?
2. Ở thử nghiệm 1, tính quãng đường server mô phỏng cho Player 1 và tọa độ cuối của cả ba PlayerObjects. Vì sao các remote proxies của Player 1 vẫn cần đổi vị trí hiển thị?
3. Ở thử nghiệm 2, tính tọa độ cuối của Player 0. Đừng cộng thêm chuyển động của thử nghiệm 1 vì **hai phép thử độc lập**.
4. Nếu script thay guard bằng `if (IsServer)` trước `Input.GetAxisRaw`, điều gì có thể xảy ra trên Host khi có cả ba PlayerObjects?
5. Nếu Client B thấy Player 0 di chuyển nhưng Player 1 không bao giờ xuất hiện, nên kiểm tra input hay network spawn/observer trước?
6. Nếu Server nhận `SubmitMoveInputRpc` trên Player 0 với sender client ID 2, server phải làm gì? Vì sao việc chỉ ẩn nút di chuyển trên B không đủ chống request giả?
7. Kể tối thiểu **sáu ca** trong ma trận QA: owner-only WASD, một local camera, reconnect, despawn, join muộn và Player build ngoài Editor.
8. Giả sử Player 1 đã di chuyển xong nhưng camera Client A vẫn theo Player 0: đây là lỗi authority hay lỗi local camera binding? Nêu cách kiểm chứng.

### Tự đối chiếu

- H chỉ có **Player 0** với `IsLocalPlayer=true`; A chỉ có **Player 1**; B chỉ có **Player 2**. Mỗi phiên có ba replicas nhưng chỉ một PlayerObject local.
- Thử nghiệm 1: `4 m/s × 2,0 s = 8,0 m`. Player 1 từ `(3,0,0)` tới **`(11,0,0)`**; Player 0 và Player 2 giữ vị trí ban đầu. Remote proxies cập nhật theo `NetworkTransform` vì server-authoritative state được phát cho các observers.
- Thử nghiệm 2: `4 m/s × 1,5 s = 6,0 m`. Player 0 từ `(0,0,0)` tới **`(0,0,6)`**; không cộng trạng thái thử nghiệm 1.
- `if (IsServer)` cho phép cả **ba** player replicas trên Host đọc cùng phím vì Host là server của tất cả, gây lỗi điều khiển chéo.
- Sai sender/owner phải bị từ chối bởi RPC ownership policy và/hoặc validation server, không được thay đổi state Player 0.
- Camera A theo nhầm Player 0 là **lỗi presentation/binding**, trừ khi log cho thấy A thực sự gửi input tới Player 0. Cần đối chiếu log RPC và authority state thay vì chỉ xem camera.

## 21. Những lỗi phổ biến và nguyên nhân

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Cả ba người cùng đi khi bấm một phím | Đọc input ở mọi `NetworkBehaviour.Update`, không gate local player | `IsClient && IsOwner && IsLocalPlayer` trên đúng PlayerObject. |
| Chỉ Host điều khiển được | Dùng `IsServer` làm điều kiện đọc input, client gửi RPC không đúng | Tách owner input và server simulation. |
| Mỗi client có hai nhân vật của mình | Vừa auto spawn player vừa spawn thủ công, Player Prefab bị đặt sẵn | Chọn một đường tạo PlayerObject. |
| Remote không xuất hiện | NetworkPrefab chưa đăng ký, spawn không từ server, observer/scene mismatch | Kiểm NetworkManager, spawn log, observers, scene sync. |
| A nhìn qua Camera của B | Camera trong mọi prefab đang bật, CameraFollow chọn object đầu tiên | Bật Camera theo local player, bind bằng identity. |
| Có cảnh báo multiple AudioListeners | AudioListener active ở cả Scene và remote prefabs | Chỉ giữ listener của local player theo thiết kế. |
| Input đột nhiên mất sau reconnect | Giữ reference PlayerObject cũ hoặc InputAction chưa rebind | Rebind khi spawn, unsubscribe khi despawn. |
| Client đi rồi bị giật lùi | Local transform và server NetworkTransform cùng ghi | Một authority ghi gameplay transform; smoothing sau. |
| B thấy mình điều khiển Player 0 | Hardcode owner ID bằng 0 hoặc dùng index cửa sổ | Dựa vào owner/local player thực tế, không hardcode. |
| RPC từ non-owner vẫn thay object | Server không validate sender, insecure RequireOwnership policy | Check server sender/owner/permissions cho mỗi thao tác. |
| Player cứ đi dù ngừng mạng | Server giữ hướng input cuối cùng vô hạn | Input timeout và chính sách neutral/fail-safe. |
| Chạy 1 phiên tốt nhưng 3 phiên lỗi | Static state/callback dùng chung sai scope, input focus, setup MPPM | Log theo phiên + test split host/clients và lifecycle. |

## 22. Checklist trước khi kết luận bài lab đạt

| Câu hỏi | Tiêu chí chấp nhận |
| --- | --- |
| Một Player Prefab có `NetworkObject` và đúng cấu hình không? | NGO tự spawn theo owner hoặc luồng spawn do server quản lý. |
| Mỗi phiên xác nhận đúng vai trò chưa? | LocalClientId, OwnerClientId, IsOwner, IsLocalPlayer được log. |
| Có đúng một local PlayerObject ở mỗi client không? | Count = 1 trong bài một người mỗi kết nối. |
| Input có chỉ chạy trên local owner không? | Remote replicas không đọc Input APIs. |
| Server có tự mô phỏng và xác minh sender không? | Không nhận speed/position tuỳ ý, RPC gửi sai owner bị từ chối. |
| NetworkTransform có một nguồn authority không? | Không local movement script ghi remote Transform. |
| Camera/AudioListener chỉ phục vụ local player không? | Mỗi phiên gameplay có camera/listener đúng theo contract. |
| Host có tránh điều khiển tất cả remote objects không? | Server simulation chạy mọi player, input chỉ Player Host. |
| Join/leave/reconnect/despawn có cleanup không? | Không stale PlayerObject, input/camera/event. |
| MPPM có được dùng đúng phạm vi không? | Xác minh nhiều phiên Editor, không coi là hiệu năng thiết bị. |
| Đã thử Player build và network conditions theo phạm vi chưa? | Có bằng chứng role, authority, latency và performance ở môi trường đích. |

**Ghi nhớ:** Multiplayer Play Mode là môi trường thuận tiện để phát hiện lỗi **“người chơi A bấm phím nhưng nhân vật B cũng di chuyển”** trước khi phát hành. Tuy nhiên, MPPM chỉ hữu ích khi bạn biết rõ **mỗi phiên có local client nào, mỗi PlayerObject thuộc owner nào và ai được ghi trạng thái gameplay**. Hãy để **local owner đọc input**, **server xác minh và mô phỏng** trong kiến trúc đã chọn, **NetworkTransform phân phối state**, còn **remote proxies chỉ trình bày**. Khi host và hai client đều vượt qua phép thử đúng một local PlayerObject, đúng Camera, đúng RPC sender và đúng chuyển động ở mọi cửa sổ, bạn đã có nền tảng chắc chắn để tiếp tục tối ưu prediction, network latency và hiệu năng trên thiết bị thật.
