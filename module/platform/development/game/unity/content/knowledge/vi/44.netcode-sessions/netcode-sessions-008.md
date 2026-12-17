# Dọn đối tượng mạng và trở về sảnh khi chủ phòng kết thúc phiên trong Unity

> **Chương:** Phiên chơi với Netcode  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity qua scene, GameObject/prefab, lập trình C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng thiết bị đích. Bài tập trung vào **kết thúc một phiên mạng Netcode for GameObjects (NGO) do host điều hành**; không thay thế hệ đăng nhập, matchmaking, lưu tiến trình hoặc host migration.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết thúc trận**, **đóng phiên kết nối**, **trở về giao diện sảnh cục bộ**, và **xóa/rời Lobby/Relay ở dịch vụ bên ngoài**.
2. Giải thích vì sao **host là server và client trong cùng tiến trình**, nhưng remote client không được tự quyết định hủy toàn bộ phiên.
3. Thiết kế luồng **Running → Ending → Stopping → Local Lobby** với trạng thái kết thúc do server nắm quyền, thông báo, ACK trong thời hạn giới hạn và xử lý mất kết nối.
4. Dọn **NetworkObject, NetworkBehaviour, RPC subscriptions, coroutines, particle/audio**, cùng quyền sở hữu và tài nguyên session, không tạo object “ma” qua lần vào trận kế tiếp.
5. Dùng `NetworkManager.Shutdown()` và callback disconnect/stop đúng vai trò; tránh gửi RPC rồi tắt transport trong cùng frame mà mặc định mọi máy nhận được.
6. Viết ví dụ C# dùng NGO universal `Rpc` cho kết thúc có kiểm soát và một **local lobby return coordinator** để client về menu sau khi transport thực sự ngừng.
7. Kiểm thử **host kết thúc bình thường, host crash/force-quit, mất gói, client rời giữa cleanup, scene transition, pooling và rehost**, đo tính nhất quán và khả năng mở phiên mới.

## 1. “Trở về sảnh” nghĩa là gì?

Trong một game Unity co-op, người chơi có thể bấm **Leave**, còn chủ phòng có thể bấm **End Session**. Hai thao tác khác nhau:

- **Client Leave:** một client chủ động rời; server và những người còn lại có thể tiếp tục phiên.
- **Host End Session:** máy host kết thúc **cả phiên host-client**; những người tham gia phải ngừng gửi lệnh gameplay và chuyển sang màn an toàn.
- **End Match, Keep Party:** trận kết thúc nhưng người chơi vẫn giữ kết nối/session rồi được chuyển sang **networked lobby scene** để chuẩn bị trận tiếp theo. Đây **không phải** Shutdown.
- **Return to Local Lobby:** tất cả ngừng kết nối NGO, dọn NetworkObjects rồi tải một **scene menu/sảnh cục bộ** để tạo hoặc tìm phiên mới.

Bài này triển khai **Host End Session → Shutdown NGO → Local Lobby**. Nếu sản phẩm muốn giữ kết nối sang network lobby, hãy dùng **network scene management và state chuyển trận**, không sao chép quy trình Shutdown vào đó.

### 1.1. Sảnh cục bộ và Unity Lobby cloud không phải một thứ

| Khái niệm | Nằm ở đâu? | Kết thúc bằng gì? |
| --- | --- | --- |
| **Local Lobby UI** | Scene hoặc Canvas trên máy người chơi. | `SceneManager.LoadScene` cục bộ sau khi network không còn chạy. |
| **NGO session / transport** | `NetworkManager` + transport + spawned objects. | `NetworkManager.Shutdown()` và lifecycle/network callbacks. |
| **Unity Lobby service** (nếu tích hợp) | Dịch vụ multiplayer cloud có Lobby ID/players. | Chủ phòng xóa lobby hoặc thành viên rời theo API/quyền và version. |
| **Relay allocation** (nếu tích hợp) | Dịch vụ relay/connection allocation. | Connection/transport dừng; allocation kết thúc theo lifecycle/TTL của dịch vụ, không đồng nhất với local scene load. |
| **Party/session service khác** | Backend hoặc SDK khác. | Hợp đồng đóng/rời riêng; không giả định NGO Shutdown xóa nó. |

**Quy tắc:** `NetworkManager.Shutdown` **không tự hứa xóa Unity Lobby, invalid mọi mã join hoặc hoàn tất server-side persistence**. Trước khi hiển thị sảnh đã sẵn sàng nhận người mới, phải xác minh trạng thái backend và chính sách reconnect theo thiết kế.

### 1.2. Vòng đời dự kiến

```text
                         Chủ phòng chọn End Session
                                    |
                             IsHost / IsServer?
                             /              \
                           No                Yes
                           |                  |
                   Không có quyền       Server phase = Ending
                                              |
                      Chặn join mới, chặn gameplay requests
                                              |
                      Client nhận Ending + chuẩn bị UI an toàn
                                              |
                    ACK từ client đã nhận, hoặc hết deadline
                                              |
                            Backend cleanup theo chính sách
                                              |
                             Host Shutdown NetworkManager
                                              |
                    Local clients nhận disconnect / timeout
                                              |
                     NGO không còn listening, dọn local state
                                              |
                       SceneManager.LoadScene(LocalLobby)
                                              |
                        Có thể tạo hoặc tìm phiên mới
```

**Hai đường thoát bắt buộc:** (1) host kết thúc có kiểm soát; (2) host **mất mạng, crash, force-stop**, client **không bao giờ nhận** phase Ending nhưng vẫn phải được đưa về sảnh an toàn. Không có giao thức graceful shutdown nào loại bỏ hoàn toàn khả năng host chết giữa chừng.

## 2. Quyền quyết định và đối tượng còn sống tới khi nào?

NGO thường chạy theo kiến trúc **server-authoritative**: host vừa là server (`IsServer=true`) vừa là client (`IsClient=true`). Remote client có thể sở hữu player NetworkObject nhưng **không vì thế được quyền kết thúc toàn phiên**.

| Thực thể | Owner/quyền | Hành vi khi host kết thúc |
| --- | --- | --- |
| **Host UI End button** | Chỉ chủ phòng có quyền gọi luồng End. | Disable nút khi Ending để tránh yêu cầu trùng. |
| **Network session state** | Server ghi, clients đọc. | Chuyển `Running → Ending` một lần; nhận late state nếu còn trong cửa sổ. |
| **Player avatars** | Có thể client-owned; server quản lý spawn/despawn. | Không tự gọi Despawn từ remote client; mạng teardown xử lý object tương ứng. |
| **Dynamic pickup/projectile** | Server-owned, spawn theo luật. | Dừng producer/damage; để NGO despawn hoặc server dọn theo dependency trước Shutdown. |
| **RPC in-flight** | Có thể vẫn nằm trong queue. | Không dựa vào việc chúng chắc chắn được phát trước Shutdown nếu chưa có ACK/ordering phù hợp. |
| **Network scene manager** | Đồng bộ network scenes trong phiên. | Không dùng để tải scene cục bộ sau Shutdown. |
| **Audio/VFX/Coroutine local** | Script trên từng client sở hữu. | Tắt/reset subscriptions, timers, VFX, tránh còn chạy sau trở về menu. |
| **Player profile / save game** | Local profile hoặc backend authoritative. | Lưu theo checkpoint/server transaction, không coi Shutdown là điểm save duy nhất. |

### 2.1. Phân biệt OnNetworkDespawn và OnDestroy

`OnNetworkDespawn()` báo NetworkBehaviour không còn ở trạng thái network-spawned; object có thể **bị hủy hoặc vẫn còn để tái sử dụng** theo scene/pool. `OnDestroy()` là hủy component/GameObject cục bộ. Chúng **không là cùng một sự kiện**.

Do đó:

- **Đăng ký** NetworkVariable/NetworkManager callbacks ở điểm tương ứng, **hủy đăng ký** ở OnNetworkDespawn/OnDisable.
- VFX/coroutine liên quan một network spawn cần được dừng khi despawn, kể cả pooled GameObject vẫn còn.
- Không dùng `OnDestroy()` để gửi “tôi đã kết thúc phiên” cho server; khi object bị hủy, transport có thể đã ngắt.
- Host crash/OS kill có thể không gọi callback teardown, nên server-side reward/persistence phải dựa trên cơ chế bền hơn nếu cần.

### 2.2. Thứ tự không nên đảo

Không nên:

```csharp
// Phản mẫu: gửi ý định rồi tắt transport ngay.
NotifyEveryoneSessionEndedRpc();
NetworkManager.Singleton.Shutdown();
// Không thể suy ra mọi client đã xử lý RPC.
```

Tương tự, không nên xóa `SessionEndSignal` NetworkObject **trước khi** remote clients đọc nó và gửi ACK. Không cần gọi `Despawn()` thủ công cho **mọi** NetworkObject nếu sắp Shutdown toàn bộ Netcode session; làm vậy có thể sinh thêm network messages/synchronization không cần thiết và phá luồng báo kết thúc.

## 3. Máy trạng thái kết thúc phiên

Một coordinator nên có trạng thái rõ thay vì nhiều cờ `isQuitting`, `didDisconnect`, `menuLoading` không cùng owner:

| Phase | Ai quyết định? | Hành động hợp lệ |
| --- | --- | --- |
| **Running** | Server. | Gameplay RPC, spawn/despawn theo luật; client join theo chính sách. |
| **Ending** | Server, một lần. | Từ chối gameplay requests mới; phát state và nhận ACK; overlay “Phiên đã kết thúc”. |
| **Stopping** | Host local coordinator. | Dừng transport, chờ network stop và dọn local runtime state. |
| **LocalLobby** | Mỗi máy sau khi NGO ngừng. | Tải menu offline, làm sạch biến session; chỉ sau đó cho phép join/create mới. |
| **UnexpectedDisconnect** | Client phát hiện lost connection/timeout. | Hủy input/retry cũ, báo mất kết nối, dọn network và về sảnh dự phòng. |

**Chuyển phase phải idempotent:** hai lần bấm End hoặc một client vừa nhận `Ending` vừa nhận `Disconnect` không được tạo hai coroutine tải scene, hai lần xóa Lobby hay hai đối tượng `NetworkManager`.

### 3.1. ACK là bằng chứng gì?

ACK nhận từ client có nghĩa **một tiến trình client đã nhận thông báo và gọi hành vi ACK**. Nó **không bảo đảm**:

- Người chơi đã đọc popup.
- Mọi hiệu ứng/audio đã kết thúc.
- RPC cuối cùng khác đã được xử lý.
- Dữ liệu user đã lưu bền trên đĩa.
- Client đã về scene LocalLobby.

Do đó server cần **deadline hữu hạn** (ví dụ **2 giây** ở workshop). Sau deadline, host tiếp tục shutdown dù chưa nhận đủ ACK, vì một client treo không được giữ host mắc kẹt vô hạn. Nếu game cần bảo đảm **giao dịch có giá trị** hoặc kết quả trận, commit ở **server/backend authoritative** trước khi shutdown; ACK UI chỉ phục vụ graceful UX.

### 3.2. Ngăn yêu cầu mới trong khi đang Ending

Mỗi server RPC có tác dụng gameplay nên kiểm:

```csharp
if (sessionPhase != SessionPhase.Running)
{
    // Bỏ qua yêu cầu bắn/nhặt vật/đổi inventory.
    return;
}
```

Đây là **điều kiện logic cần tích hợp** vào gameplay services; chỉ set `NetworkVariable.Phase=Ending` không tự chặn một RPC gameplay đã viết trước đây. Nếu game dùng connection approval, cũng cần **từ chối join mới** khi Ending, nhưng **đừng tự cấu hình lại connection-approval callback một cách tùy tiện ngay lúc đang có clients**; approval owner kiểm chung phase và xử lý race.

### 3.3. Kết thúc trận vẫn cần lưu kết quả trước shutdown

Phân biệt **transaction của game** và **lifecycle transport**:

1. Server xác nhận kết quả trận (người thắng, thưởng, inventory, XP).
2. Ghi kết quả qua hệ authoritative mà game sử dụng. Nếu persistence async, giữ phase Ending và hiển thị “đang hoàn tất trận” tới khi commit hoặc timeout/error policy rõ.
3. Chỉ sau đó thông báo ending/cho phép reconnect về menu theo trạng thái thật.
4. Không hứa “tiến trình đã lưu” khi chỉ vừa gọi `NetworkManager.Shutdown()`.

Ví dụ code ở phần sau **không thực hiện giao dịch backend**; nó chỉ dạy kết thúc transport/scene. Production phải đưa commit vào trước bước đóng, với cơ chế chống xử lý hai lần nếu retry.

## 4. Chuẩn bị scene và NetworkManager cho workshop

Giả sử game có hai scene trong Build Settings/Build Profiles:

- **`LocalLobby`:** menu offline với nút Host, Join, Settings. Không yêu cầu người chơi đã kết nối NGO.
- **`ArenaMatch`:** scene gameplay mạng, có in-scene `SessionEndSignal`, player/pickup NetworkObjects và UI host.

Một `NetworkManager` cùng transport cấu hình trong **bootstrap** được giữ sống qua lần chuyển về sảnh để phục vụ kết nối lần sau, hoặc được chủ động hủy/tạo lại theo kiến trúc **một owner**. **Không** đặt hai NetworkManager hoạt động đồng thời chỉ vì cả `LocalLobby` và `ArenaMatch` đều có prefab `NetworkManager`.

### 4.1. Sơ đồ ownership

```text
Bootstrap (không phụ thuộc một match scene)
├── NetworkManager + Transport (một owner)
├── ReturnToLocalLobbyCoordinator (MonoBehaviour, sống qua scene)
└── Local profile / connection UI state

ArenaMatch (networked scene)
├── SessionEndSignal (NetworkObject + NetworkBehaviour)
├── Players (dynamic NetworkObjects)
├── Pickups (server-owned NetworkObjects)
└── World VFX / audio / gameplay systems

LocalLobby (scene offline)
├── Host/Join buttons
├── Error/status message
└── Settings UI
```

**Lưu ý về in-scene NetworkObjects:** `SessionEndSignal` phải được đồng bộ/spawn đúng qua network scene management theo cấu hình NGO. Nếu `ArenaMatch` được tự load riêng ở mỗi client bằng `SceneManager.LoadScene` ngoài hợp đồng network scene, các in-scene objects có thể không được ánh xạ đúng. Khi **kết nối đang chạy**, dùng scene workflow của NGO; khi **đã Shutdown**, `LocalLobby` được load cục bộ.

### 4.2. API trong ví dụ

Code dùng **Unity Netcode for GameObjects hỗ trợ universal `[Rpc]`** (họ NGO 2.x) với `RpcParams`, `NetworkVariable<T>` và `NetworkBehaviour`. Các phiên bản cũ dùng `[ServerRpc]` và `[ClientRpc]`; cần chuyển cú pháp đúng phiên bản chứ không trộn API rồi mong mã biên dịch.

**Hợp đồng tích hợp:** `SessionEndSignal.RequestHostEnd()` chỉ được gọi **sau khi server-side kết quả trận đã được commit** và service owner đã khởi động cleanup Lobby/Relay theo policy. Ví dụ không tự xóa tài nguyên cloud.

## 5. C# phần 1: server báo Ending, nhận ACK và đóng phiên

Tạo file **`SessionEndSignal.cs`**, gắn vào một GameObject có `NetworkObject` trong scene trận. Script truy cập bootstrap coordinator qua `ReturnToLocalLobbyCoordinator.Instance`; với kiến trúc dependency injection, có thể thay bằng registration/service locator có vòng đời rõ.

```csharp
using System.Collections;
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public enum NetworkSessionPhase : byte
{
    Running = 0,
    Ending = 1
}

public sealed class SessionEndSignal : NetworkBehaviour
{
    [Header("Maximum time spent waiting for remote acknowledgements")]
    [SerializeField, Min(0.1f)]
    private float ackTimeoutSeconds = 2f;

    private readonly NetworkVariable<NetworkSessionPhase> phase =
        new NetworkVariable<NetworkSessionPhase>(
            NetworkSessionPhase.Running,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    private readonly HashSet<ulong> acknowledgedClients =
        new HashSet<ulong>();

    private bool observedEnding;
    private bool hostEndStarted;

    public bool IsEnding =>
        IsSpawned && phase.Value == NetworkSessionPhase.Ending;

    public override void OnNetworkSpawn()
    {
        hostEndStarted = false;
        acknowledgedClients.Clear();
        observedEnding = false;

        // Mỗi network spawn ở phiên mới bắt đầu từ
        // Running. Không respawn signal giữa phase Ending.
        if (IsServer)
            phase.Value = NetworkSessionPhase.Running;

        phase.OnValueChanged += OnPhaseChanged;

        // Quan trọng cho những client được spawn khi
        // server đã chuyển phase nhưng chưa Shutdown.
        ObserveCurrentPhase();
    }

    public override void OnNetworkDespawn()
    {
        phase.OnValueChanged -= OnPhaseChanged;
        observedEnding = false;
        acknowledgedClients.Clear();
    }

    // Gọi từ host UI khi server results đã commit.
    public void RequestHostEnd()
    {
        if (!IsSpawned || !IsHost || hostEndStarted
            || phase.Value != NetworkSessionPhase.Running)
            return;

        hostEndStarted = true;
        StartCoroutine(EndHostSessionRoutine());
    }

    private IEnumerator EndHostSessionRoutine()
    {
        // Server-side gameplay RPCs phải từ chối các
        // yêu cầu mới sau khi phase chuyển Ending.
        phase.Value = NetworkSessionPhase.Ending;
        ObserveCurrentPhase(); // host không chờ net update

        float deadline =
            Time.realtimeSinceStartup + ackTimeoutSeconds;

        // Bounded waiting: một client không ACK không
        // được giữ host chờ vô hạn.
        while (Time.realtimeSinceStartup < deadline
               && NetworkManager != null
               && NetworkManager.IsListening)
        {
            if (AllRemoteClientsAcknowledged())
                break;

            yield return null; // không busy-wait
        }

        // Host đã thông báo và có ACK hoặc timeout.
        // Local return coordinator chỉ load menu SAU
        // khi NGO ngừng listening.
        if (NetworkManager != null
            && NetworkManager.IsListening)
            NetworkManager.Shutdown();
    }

    private bool AllRemoteClientsAcknowledged()
    {
        if (NetworkManager == null)
            return true;

        foreach (ulong clientId
                 in NetworkManager.ConnectedClientsIds)
        {
            // Trong Host mode, server local client
            // không cần ACK qua network.
            if (clientId == Unity.Netcode.NetworkManager.ServerClientId)
                continue;

            if (!acknowledgedClients.Contains(clientId))
                return false;
        }

        return true;
    }

    private void OnPhaseChanged(
        NetworkSessionPhase previous,
        NetworkSessionPhase current)
    {
        ObserveCurrentPhase();
    }

    private void ObserveCurrentPhase()
    {
        if (!IsSpawned
            || phase.Value != NetworkSessionPhase.Ending
            || observedEnding)
            return;

        observedEnding = true;

        // Mỗi máy dừng gửi lệnh gameplay và hiển thị
        // overlay. Coordinator chưa Shutdown ngay.
        // Bootstrap coordinator tồn tại qua các scene.
        ReturnToLocalLobbyCoordinator.Instance
            ?.BeginExpectedReturn();

        // Client remote ACK sau khi đã quan sát Ending.
        // Host không phải gửi ACK cho chính mình.
        if (IsClient && !IsServer)
            AcknowledgeEndingRpc();
    }

    [Rpc(SendTo.Server, RequireOwnership = false)]
    private void AcknowledgeEndingRpc(RpcParams rpcParams = default)
    {
        if (!IsServer || NetworkManager == null
            || phase.Value != NetworkSessionPhase.Ending)
            return;

        ulong sender = rpcParams.Receive.SenderClientId;

        if (!NetworkManager.ConnectedClients.ContainsKey(sender))
            return;

        acknowledgedClients.Add(sender); // ACK trùng vô hại
    }
}
```

### 5.1. Đồ thị message

```text
Host (server+local client)              Client A              Client B
             |                              |                     |
   Phase = Ending                           |                     |
   Host overlay                             |                     |
             +---- State Ending ----------->|                     |
             +---- State Ending ---------------------------------->|
                                            |                     |
                                       Input blocked          Input blocked
                                       Overlay shown          Overlay shown
                                            |                     |
             |<---- ACK A ------------------+                     |
             |<---------------------------------------- ACK B ------+
             |
    All ACK hoặc timeout (2s)
             |
     NetworkManager.Shutdown()
             |
     transport closes ------------------- disconnect -------- disconnect
             |                              |                     |
     LocalLobby load                  LocalLobby load        LocalLobby load
```

**Điểm quan trọng:** server **không dựa vào callback client để shutdown đúng giây nào**. Nó đợi tối đa `ackTimeoutSeconds` rồi quyết định. Nếu host mất mạng hoặc process bị kill ở bất kỳ bước nào, client không thể bắt buộc server thực hiện tiếp coroutine; client cần **đường disconnect fallback** ở phần 6.

### 5.2. Tại sao dùng NetworkVariable thay vì chỉ RPC?

`phase` là **trạng thái hiện tại** của phiên, không phải chỉ âm thanh kết thúc trận. `OnNetworkSpawn` áp initial value để client vừa quan sát object khi Ending cũng biết tình trạng đó. Trong thực tế, **approval owner cần từ chối join mới** khi Ending, vì host sắp đóng, và sau thời hạn ngắn thì không nên tạo player mới.

RPC ACK vẫn là **sự kiện/ý định từ client tới server**, có người gửi thật trong `RpcParams.Receive.SenderClientId`. `RequireOwnership=false` cho phép remote client gửi ACK qua **server-owned** NetworkObject, nhưng server vẫn kiểm phase và sender đang connected. Đừng đưa `acknowledged=true` do client tự khai thành nguồn tin cậy của quyết định kết thúc nếu không xác thực người gửi.

### 5.3. Những gì ví dụ cố ý không làm

- **Không commit kết quả trận**: gọi `RequestHostEnd()` chỉ sau bước lưu authoritative có kết quả rõ.
- **Không xóa Lobby/Relay**: backend session owner xử lý song song/theo policy, với timeout/error reporting riêng.
- **Không tự gọi Despawn trên mọi player/pickup**: khi đóng toàn bộ NGO, Netcode tự dọn network lifecycle theo khả năng của nó; script mỗi object vẫn phải dọn resource cục bộ trong `OnNetworkDespawn`.
- **Không xử lý reconnect vào session đã đóng**: dịch vụ xác thực/join policy cần báo Session Ended hoặc cho người chơi tìm phiên mới.
- **Không hứa reliable delivery tuyệt đối**: ACK chỉ xác nhận tới bước này, không bảo đảm host không crash ngay sau đó.
- **Không dùng phase NetworkVariable để tự chặn mọi gameplay RPC**: gameplay services phải kiểm trạng thái server trước khi thực hiện luật.

## 6. C# phần 2: quay về LocalLobby sau khi transport thực sự ngừng

Một client có thể đi tới sảnh vì **nhận phase Ending** hoặc **mất host đột ngột**. Hai nguồn tín hiệu phải dùng **cùng một coordinator**, tránh load scene hai lần hoặc để một coroutine đang chạy trên NetworkObject đã bị despawn.

Tạo file **`ReturnToLocalLobbyCoordinator.cs`**. Đặt trên một GameObject thuộc bootstrap, không phải NetworkObject trong match. Đảm bảo `LocalLobby` nằm trong build và **không tự tạo NetworkManager thứ hai**.

```csharp
using System;
using System.Collections;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ReturnToLocalLobbyCoordinator : MonoBehaviour
{
    public static ReturnToLocalLobbyCoordinator Instance
        { get; private set; }

    [SerializeField] private NetworkManager networkManager;
    [SerializeField] private string localLobbySceneName = "LocalLobby";
    [SerializeField] private GameObject returningOverlay;

    [Header("When server stops unexpectedly, return sooner")]
    [SerializeField, Min(0.1f)]
    private float unexpectedDisconnectGraceSeconds = 1f;
    [SerializeField, Min(0.5f)]
    private float expectedShutdownGraceSeconds = 7f;
    [SerializeField, Min(0.5f)]
    private float stopCompletionTimeoutSeconds = 5f;

    private bool returning;
    private bool expected;

    // Gameplay input owner nghe event này; không
    // deactivate NetworkManager hoặc root coordinator.
    public event Action<bool> ReturnStarted;
    public event Action LocalSessionReset;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void Start()
    {
        if (networkManager == null)
            networkManager = NetworkManager.Singleton;

        if (networkManager != null)
            networkManager.OnClientDisconnectCallback
                += OnClientDisconnected;
        else
            Debug.LogError(
                "NetworkManager chưa được gán.", this);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;

        if (networkManager != null)
            networkManager.OnClientDisconnectCallback
                -= OnClientDisconnected;
    }

    public void BeginExpectedReturn()
    {
        expected = true;
        BeginReturn();
    }

    // Gắn nút Retry trên overlay nếu lần dừng transport
    // trước đã quá timeout và chưa về được sảnh.
    public void RetryReturn()
    {
        BeginReturn();
    }

    private void OnClientDisconnected(ulong clientId)
    {
        if (networkManager == null
            || clientId != networkManager.LocalClientId)
            return;

        // Client mất host chưa từng nhận Ending:
        // vẫn phải dọn để trở về sảnh.
        BeginReturn();
    }

    private void BeginReturn()
    {
        if (returning)
            return; // idempotent khi Ending + Disconnect

        returning = true;
        ReturnStarted?.Invoke(expected);

        if (returningOverlay != null)
            returningOverlay.SetActive(true);

        StartCoroutine(WaitForStopThenLoadLocalLobby());
    }

    private IEnumerator WaitForStopThenLoadLocalLobby()
    {
        float waitSeconds = expected
            ? expectedShutdownGraceSeconds
            : unexpectedDisconnectGraceSeconds;
        float deadline =
            Time.realtimeSinceStartup + waitSeconds;

        // Client đã thấy Ending thì dành một khoảng
        // cho host hoàn tất ACK/backend/Shutdown.
        while (networkManager != null
               && networkManager.IsListening
               && Time.realtimeSinceStartup < deadline)
            yield return null;

        // Host chết hoặc network không tự dừng:
        // kết thúc local connection để không kẹt mãi.
        if (networkManager != null
            && networkManager.IsListening)
            networkManager.Shutdown();

        float stopDeadline = Time.realtimeSinceStartup
            + stopCompletionTimeoutSeconds;
        while (networkManager != null
               && networkManager.IsListening
               && Time.realtimeSinceStartup < stopDeadline)
            yield return null;

        if (networkManager != null
            && networkManager.IsListening)
        {
            Debug.LogError(
                "NGO chưa dừng; không load scene " +
                "và tạo kết nối mới khi còn listening.",
                this);
            returning = false;
            yield break; // overlay vẫn hiển thị; Retry được phép
        }

        // Reset dữ liệu của session cũ: input pending,
        // selected player ref, HUD binding, local cache.
        LocalSessionReset?.Invoke();

        AsyncOperation loading =
            SceneManager.LoadSceneAsync(
                localLobbySceneName, LoadSceneMode.Single);

        if (loading != null)
        {
            while (!loading.isDone)
                yield return null;
        }

        if (returningOverlay != null)
            returningOverlay.SetActive(false);

        returning = false;
        expected = false;
    }
}
```

### 6.1. Vì sao coordinator không là NetworkBehaviour?

Nếu script quay về sảnh gắn trên một `NetworkObject` thuộc scene `ArenaMatch`, nó có thể bị **despawn/destroy trong Shutdown** trước khi coroutine tải menu hoàn tất. Vì vậy phần điều phối local được đặt ở **bootstrap MonoBehaviour không chịu vòng đời Netcode spawn/despawn**.

### 6.2. Tại sao đợi ngừng IsListening?

Khi client vẫn có `NetworkManager.IsListening=true`, scene/NetworkObjects/network spawn handlers có thể còn đang dọn hoặc transport vẫn chạy. Đưa local scene vào quá sớm dễ tạo **in-scene object lỗi, reference cũ, singleton trùng hoặc callback gửi vào object đã bị hủy**. Cần chờ lifecycle dừng theo NGO version. `IsListening` là một tín hiệu thực dụng cho ví dụ; ở production nên dùng thêm **OnClientStopped/OnServerStopped** hoặc callback tương đương đúng phiên bản để xác nhận completion, có watchdog và test trên thiết bị.

### 6.3. Idempotency có hai lớp

1. `SessionEndSignal.RequestHostEnd()` có `hostEndStarted` và phase guard, nên không khởi động hai lần.
2. `ReturnToLocalLobbyCoordinator.BeginReturn()` có `returning`, nên cả `Ending` và `OnClientDisconnectCallback` không load scene trùng.

`expected` chỉ ảnh hưởng thời gian chờ/kịch bản UI. Khi host crash chưa báo Ending, nó giữ `false`; nếu client đã thấy Ending, nó giữ `true`. Đây là **phân loại đường thoát**, không thay thế một message lỗi riêng cho UI.

### 6.4. Giới hạn của ví dụ và tích hợp bắt buộc

- Gắn `ReturnStarted` với gameplay input gate và overlay để **không gửi thêm input/RPC** trong khi chờ. Script không biết `PlayerInput` nào thuộc ứng dụng nên cố ý không tự disable NetworkManager.
- `LocalSessionReset` cần dọn **input queue, interpolation/prediction buffers, selection, HUD references và pending requests** của hệ gameplay. Mọi subscriber phải sống đủ lâu; nếu không có subscription, một event không tự dọn dữ liệu.
- Khi `SceneManager.LoadSceneAsync` thất bại do scene thiếu trong build hoặc lỗi resource, cần báo lỗi và có đường quay về menu an toàn; ví dụ yêu cầu cấu hình scene hợp lệ.
- Khi chờ ngừng transport quá deadline, sample giữ overlay và cho phép `RetryReturn()`; **không** load local lobby để tạo session mới khi Netcode vẫn listening. Với lỗi không tự xử lý được, UI cần đường “khởi động lại ứng dụng/liên hệ hỗ trợ” phù hợp, không vòng lặp retry liên tục.
- Với dedicated server, không có LocalLobby UI để tải; máy server phải theo quy trình stop/process recycle riêng. Sample **nhắm vào host-client và remote clients**.
- `ReturnToLocalLobbyCoordinator` có singleton guard để bỏ instance trùng nhưng **không thay việc bootstrap có một owner**. Khi vào phiên mới, kiểm instance cũ còn hợp lệ, callbacks không đăng ký lặp và không có NetworkManager thứ hai.
- UI “Host” trong LocalLobby chỉ được active sau khi **network đã ngừng và backend session cleanup ở trạng thái phù hợp**. Script demo chỉ chờ network stop, nên tầng dịch vụ phải bổ sung điều kiện backend nếu có Lobby/Relay.

## 7. Dọn từng NetworkObject và tài nguyên cục bộ

**Shutdown giải quyết vòng đời kết nối**, nhưng một GameObject có thể còn giữ subscription, coroutine, VFX, audio, camera follow, input binding hoặc đối tượng ngoài Netcode. Cần phân quyền **ai đang sở hữu tài nguyên đó**.

### 7.1. Dọn một NetworkBehaviour bằng OnNetworkDespawn

Ví dụ `NetworkDamagePresentation` chỉ là **visual/presentation consumer**. HP do server cập nhật qua NetworkVariable; component này không ra quyết định hit/damage, chỉ hiển thị thay đổi. Đặt trên một GameObject có `NetworkObject` thuộc prefab player/NPC.

```csharp
using System.Collections;
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkDamagePresentation : NetworkBehaviour
{
    [SerializeField] private ParticleSystem hitParticles;
    [SerializeField] private AudioSource hitAudio;
    [SerializeField] private GameObject lowHealthIndicator;

    private readonly NetworkVariable<int> health =
        new NetworkVariable<int>(
            100,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    private Coroutine indicatorRoutine;

    public override void OnNetworkSpawn()
    {
        health.OnValueChanged += OnHealthChanged;
        ApplyHealthVisual(health.Value);
    }

    public override void OnNetworkDespawn()
    {
        health.OnValueChanged -= OnHealthChanged;

        if (indicatorRoutine != null)
        {
            StopCoroutine(indicatorRoutine);
            indicatorRoutine = null;
        }

        if (hitParticles != null)
            hitParticles.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);

        if (hitAudio != null)
            hitAudio.Stop();

        if (lowHealthIndicator != null)
            lowHealthIndicator.SetActive(false);
    }

    private void OnHealthChanged(int previous, int current)
    {
        ApplyHealthVisual(current);

        if (current < previous)
        {
            if (hitParticles != null)
                hitParticles.Play();

            if (hitAudio != null)
                hitAudio.Play();

            if (indicatorRoutine != null)
                StopCoroutine(indicatorRoutine);

            indicatorRoutine =
                StartCoroutine(FlashIndicator());
        }
    }

    private void ApplyHealthVisual(int value)
    {
        if (lowHealthIndicator != null)
            lowHealthIndicator.SetActive(value <= 25);
    }

    private IEnumerator FlashIndicator()
    {
        yield return new WaitForSecondsRealtime(0.2f);
        indicatorRoutine = null;
    }
}
```

**Điểm cần hiểu:** `OnNetworkDespawn` dừng những việc chỉ có nghĩa khi object đang spawn. Nếu object được **pool giữ lại**, nó có thể `OnNetworkSpawn` thêm lần nữa; subscribe đúng một lần/lần spawn và hủy ở despawn. Khi chuyển từ match sang lobby, UI/HUD hoặc hệ audio sống trong bootstrap **cũng cần cleanup riêng**; despawn một prefab không tự hủy mọi script ngoài nó.

### 7.2. Bảng sở hữu cleanup

| Tài nguyên | Ai tạo/giữ | Dọn ở đâu? |
| --- | --- | --- |
| Player/Pickup `NetworkObject` | NGO server/spawn manager | Spawn/despawn theo network lifecycle; Shutdown toàn phiên xử lý session. |
| NetworkVariable subscription của object | `NetworkBehaviour` | `OnNetworkDespawn`, tránh listener còn trỏ object cũ. |
| Local VFX/AudioSource của prefab | Presentation component | Stop/clear khi despawn hoặc trả về pool. |
| Local camera follow / HUD target | Local player UI/controller | `LocalSessionReset` và owner/player despawn. |
| Input queue / action map gameplay | Input service local | Ngay khi `BeginReturn`; không chờ LoadScene mới chặn input. |
| Addressables asset handles | Asset-loading owner | Release sau khi tất cả object/FX đang dùng asset đã xong. |
| Scene event subscriptions | Scene manager/gameplay service | Unsubscribe trong lifecycle thích hợp. |
| Match score / inventory authoritative | Server/backend | Commit hoặc rollback theo transaction policy trước Shutdown. |
| Lobby ID / relay join code | Multiplayer service owner | Invalidate/leave/delete theo service API, không giao cho NetworkObject. |

### 7.3. Despawn thủ công khi nào cần?

- Khi **một pickup đã được nhặt giữa trận**, server gọi `NetworkObject.Despawn()` theo luật, không đợi Shutdown.
- Khi **kết thúc cả phiên**, nếu gameplay có cần gửi một trạng thái cuối (ví dụ tổng kết), phải publish/commit nó trước; sau đó **không bắt buộc tuần tự `Despawn` từng player, pickup và projectile** chỉ để thoát, vì NGO sẽ teardown session.
- Nếu dùng **pool hoặc object tồn tại ngoài match scene**, kiểm rõ nó có `NetworkObject` còn spawn hay không và tái tạo state như thế nào khi sang phiên mới.
- **Remote clients không được tự `Despawn` world NetworkObject trên server** để “dọn cho nhanh”. Việc đó không thay đổi authoritative world theo cách tin cậy.
- Không gọi `Destroy(NetworkManager.gameObject)` khi transport còn active rồi hy vọng callback despawn vẫn chạy theo thứ tự; phải đi qua shutdown contract trước.

### 7.4. Không phụ thuộc thứ tự OnNetworkDespawn giữa các object

Khi host đóng, player, match state, UI references, session signal, pickups có thể nhận callback ở thứ tự không giống trực giác, tùy scene/pooling/NGO version. Không viết:

```csharp
// Phản mẫu:
public override void OnNetworkDespawn()
{
    // Phụ thuộc một player network object khác vẫn sống.
    otherPlayerNetworkObject.GetComponent<PlayerInventory>()
        .CommitMatchReward();
}
```

Reward phải được commit từ **gameplay/server session owner trước Shutdown**, không từ thứ tự hủy prefab. Với local UI, dùng reference nullable, unsubscribe và reset; không dùng callback despawn để gửi RPC “đã về sảnh” qua transport có thể đã ngừng.

## 8. Lobby, Relay và dịch vụ session: cleanup là việc độc lập

Ứng dụng có thể sử dụng **Unity Lobby, Relay, Authentication, Multiplayer Services Sessions** hoặc backend riêng. Mỗi thành phần có lifecycle và quyền khác nhau. **Không tạo giả định rằng một phương thức universal** có thể hủy tất cả với cùng tham số.

### 8.1. Ma trận trách nhiệm

| Hệ | Khi host kết thúc | Khi client rời | Cách xử lý nếu request lỗi |
| --- | --- | --- | --- |
| **NGO/Transport** | Host `Shutdown`; client phát hiện disconnect/stop. | Client `Shutdown` local, server xử lý disconnect. | Timeout/retry có giới hạn, local fallback. |
| **Unity Lobby** | Owner delete lobby nếu muốn đóng hẳn, theo quyền/SDK; hoặc giữ lobby nếu thiết kế party riêng. | Leave/remove player theo API và policy. | Phân biệt đã xóa, mất quyền, hết hạn và lỗi tạm thời. |
| **Relay** | Dừng kết nối; quản lý allocation TTL/rejoin policy của dịch vụ đang dùng. | Ngắt transport/relay connection tương ứng. | Không tái sử dụng join code cũ cho phiên mới khi không hợp lệ. |
| **Authentication** | Thường **không cần sign-out** khi kết thúc match. | Local player vẫn có thể dùng account để tạo/join match khác. | Không xóa tokens/tài khoản chỉ vì host End. |
| **Backend match results** | Commit result/rewards một lần với match ID. | User progress tiếp tục được đọc từ backend. | Dùng idempotent match ID, retry/compensation và server authoritative logs. |

**Một nguyên tắc quan trọng:** Host có thể mất mạng **trước khi kịp gọi DeleteLobby**, nên hệ thống cần **TTL/heartbeat/cleanup backend** phù hợp để lobby không tồn tại như phòng chơi hợp lệ mãi mãi. Trên client, nếu cố Join vào một lobby còn ghi người nhưng NGO transport đã chết, phải đưa ra lỗi “Phiên đã kết thúc”/refresh list, không để UI chờ vô hạn.

### 8.2. Thứ tự cleanup theo sản phẩm

Một ví dụ quy trình **host kết thúc phiên có ghi kết quả trận**:

```text
Host nhấn End
      |
Chặn nút End và input gameplay local
      |
Server khóa match transactions mới,
commit rewards/score theo match ID
      |
Server phase = Ending; clients được báo
      |
Chặn join trên connection approval/Lobby
      |
Đợi ACK có deadline, không đợi vô hạn
      |
Backend owner xác minh đóng/rời Lobby
hoặc đặt phiên ở trạng thái không join được
      |
NGO Shutdown & transport stop
      |
LocalSessionReset + LocalLobby scene
      |
Cho phép tìm/tạo session mới khi backend ready
```

Ở một số hệ, **đóng Lobby** hoặc **commit result** là API bất đồng bộ. Việc đợi chúng có thể chạy **song song** với ACK waiting nếu dependency cho phép, nhưng **không đóng network trước khi đã phát thông báo quan trọng** mà client cần. Nếu deadline backend dài, hiển thị trạng thái rõ và quyết định retry/compensate, không âm thầm coi thành công.

**Thứ tự trong code sample:** `RequestHostEnd()` được gọi sau bước backend commit/điều phối cần thiết; nó không chờ cloud API. Hệ sản phẩm có thể đưa thêm `Finalizing` phase để client thấy progress trong lúc commit; không tự coi hai bước này là không thể gián đoạn.

### 8.3. Host migration không tự xảy ra

Với host-client, nếu chủ phòng rời hoặc crash, **host authority biến mất**. NGO không tự bảo đảm bầu một host mới rồi chuyển tất cả NetworkObjects, ownership, server time, physics state và player inventories trong mọi cấu hình.

Nếu product muốn **host migration**, cần thiết kế riêng: snapshot authoritative lưu được, xác thực người thay host, mapping player/session IDs, ownership reassignment, Relay/Lobby update, đồng bộ lại scene và xử lý dữ liệu đang bay trên mạng. **Không gọi hành vi host crash là “End Session graceful”**; client cần fallback ngay cả khi migration chưa được hỗ trợ.

## 9. Các trường hợp bất thường cần có đường thoát

| Tình huống | Điều có thể xảy ra | Chiến lược an toàn |
| --- | --- | --- |
| Host bấm End hai lần | Hai routine/Shutdown/scene loads. | Guard phase + hostEndStarted và return coordinator idempotent. |
| A ACK, B ACK, C không ACK | Host có thể chờ mãi nếu không timeout. | Deadline 2 giây giả định rồi Shutdown. |
| Client C rời trong lúc đợi | C không còn trong ConnectedClientsIds. | Chỉ đợi các client còn connected; không giữ session vì người đã rời. |
| Host crash trước khi thông báo | Không có Ending/ACK. | Client nhận disconnect/timeout, dọn local, trở về sảnh. |
| Host crash sau khi client thấy Ending | Client đang chờ host shutdown. | Expected wait có watchdog rồi local Shutdown. |
| Client bị lag khi Ending | Không nhận timely phase, mất ACK. | Server shutdown theo deadline; client dựa disconnect fallback. |
| RPC hit đến server sau Ending | Gameplay state có thể bị sửa sau khi chốt kết quả. | Server-side gameplay RPC guard phase; idempotent result commit. |
| Client join ngay lúc Ending | Late connection tạo player/camera ngoài ý muốn. | Connection approval/session owner từ chối, không dựa chỉ UI. |
| NetworkObject vừa spawn lúc Shutdown | In-flight spawn/despawn và object references. | Ngừng producer, guard phase, cleanup ở OnNetworkDespawn. |
| UI thuộc NetworkObject match | UI/coroutine bị phá trước khi tải sảnh. | Local return coordinator ở bootstrap, không phụ thuộc network spawn. |
| OnClientDisconnectCallback đến hai lần theo integration | UI chạy return hai lần nếu không guard. | `returning` và một local scene load. |
| Lobby delete thất bại | Phòng còn hiện trong danh sách dù transport đã chết. | Backend TTL/retry/expiry và thông báo không thể join. |
| Relay join code cũ | Người dùng nhấn Join vào phiên đã đóng. | Đừng reuse code; refresh session info/transport. |
| Client quit giữa save | Được về menu nhưng reward chưa commit. | Commit ở server/backend trước shutdown; không dựa client UI ACK. |
| LocalLobby tạo NetworkManager mới | Singleton trùng, kết nối lần sau lỗi. | Bootstrap một NetworkManager; test rehost nhiều vòng. |
| Android app background/force-stop | Coroutine host không hoàn thành. | Coi như abrupt loss, dựa backend TTL và client disconnect fallback. |

### 9.1. Khi client không nhận được callback mất kết nối ngay

Transport timeout có thể mất nhiều giây tùy cấu hình và mạng. Không giả định `OnClientDisconnectCallback` sẽ tới **đúng một frame** sau khi host mất mạng. Khi client không còn nhận được heartbeat/state quá giới hạn **đã cấu hình**, UI có thể hiển thị “Đang kiểm tra kết nối”, rồi dùng đường timeout kết hợp transport/session status để chuyển về sảnh.

Không tự dùng `Time.deltaTime` trong một menu đã đặt `Time.timeScale=0` để tính deadline: thời gian có thể không tiến. Dùng **realtime/unscaled time** cho watchdog, tránh đứng chờ vô hạn trong một coroutine phụ thuộc scaled time.

### 9.2. Không để lỗi cleanup che mất nguyên nhân

Khi host mất bất ngờ, client có thể thấy các lỗi tiếp theo như `MissingReferenceException` do HUD vẫn giữ pointer tới player object đã despawn. Cần ghi:

- **Lỗi gốc:** transport disconnect/host stopped với reason phù hợp.
- **Lỗi thứ cấp:** UI/player prefab/callback nào truy cập object đã mất.
- **Phiên/reason:** local session ID/match ID, phase, device/build version và thời điểm.
- **Kết quả:** có về LocalLobby không, có thể Join phiên mới không, có còn connection/listener không.

Không log access tokens, Relay keys, join codes thực hoặc dữ liệu người chơi nhạy cảm vào log chia sẻ công khai. Log lỗi network theo mức phù hợp, tránh spam mỗi frame.

## 10. Kiểm thử trên nhiều instance và trên thiết bị đích

### 10.1. Môi trường kiểm thử tối thiểu

Tạo các cấu hình riêng:

1. **Host + 2 remote clients**, chạy PC standalone builds để xác minh flow Ending/ACK/Shutdown.
2. **Host + 3 remote clients**, cố ý ngắt mạng một client đúng lúc host kết thúc.
3. **Host PC + client Android** trên mạng khác nhau, kiểm RTT/jitter/packet loss và app pause/resume.
4. **Dedicated server + clients** nếu sản phẩm hỗ trợ, để xác nhận End flow không tự giả định luôn có host UI; dedicated server cần process lifecycle riêng.
5. **Rehost vòng lặp**: mở phiên A → End → LocalLobby → mở phiên B → End, lặp nhiều lần và so số NetworkObject/listener/memory còn lại.

Ghi Unity Editor/NGO/Transport versions, Connection Approval mode, scene topology, build/platform, số client, latency, trạng thái Lobby/Relay và UI return. Có thể dùng **Multiplayer Play Mode**, standalone multi-instance và **Unity Multiplayer Tools/Network Simulator** đúng version, nhưng kiểm cuối cùng vẫn nên ở player build và mạng/thiết bị đích.

### 10.2. Ma trận chức năng

| Mã | Kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **T01** | Host bấm End một lần. | Server chuyển Ending, clients khóa input, về LocalLobby sau network stop. |
| **T02** | Host bấm End liên tục trong 0,5 s. | Chỉ một End routine/Shutdown và một lần load scene mỗi máy. |
| **T03** | Hai clients ACK nhanh, một client im lặng. | Host hết deadline vẫn Shutdown; client chậm có fallback. |
| **T04** | Client C disconnect khi host đang đợi ACK. | C không bị đợi sau khi rời tập connected; không kẹt session. |
| **T05** | Host force-quit trước khi gửi Ending. | Clients phát hiện disconnect/timeout, chuyển về sảnh an toàn không cần RPC cuối. |
| **T06** | Host crash sau khi A đã thấy Ending nhưng B chưa thấy. | Cả A/B vẫn rời: A theo expected watchdog, B theo unexpected disconnect. |
| **T07** | RPC Pickup/Damage gửi đến sau Ending. | Server từ chối thay đổi gameplay/điểm thưởng, không commit trùng. |
| **T08** | Client cố join khi phase Ending. | Connection approval/session owner từ chối, không spawn player mới. |
| **T09** | Dynamic pickup vừa spawn khi End bắt đầu. | Spawn producer bị chặn, không còn pickup/FX “ma” sau local lobby. |
| **T10** | Prefab pooled được despawn và tái dùng ở phiên sau. | Listener/FX/health/owner state không rò từ phiên cũ. |
| **T11** | Host chính là người cuối cùng đang trong trận. | Không cần đợi ACK remote; vẫn Shutdown/LocalLobby đúng. |
| **T12** | Client chủ động Leave khi host vẫn chơi. | Chỉ client đó rời; phiên của người còn lại không bị đóng. |
| **T13** | Host End khi Time.timeScale=0 vì Pause menu. | Realtime watchdog vẫn tiến, không kẹt coroutine WaitForSeconds theo game time. |
| **T14** | LocalLobby có NetworkManager thứ hai do cấu hình sai. | Test phát hiện duplicate owner; sửa để chỉ một manager. |
| **T15** | Backend DeleteLobby thất bại hoặc join code còn xuất hiện. | UI báo trạng thái phù hợp, không cho join phiên đã chết; có TTL/retry. |
| **T16** | Client Android bấm Home trước End, resume sau 20 s. | Network/session đã đóng được nhận ra; không tiếp tục gameplay bằng state cũ. |
| **T17** | Mạng loss/jitter trong End. | Có timeout bounded; không dựa RPC cuối được nhận 100%. |
| **T18** | 5 lần Host → End → Host liên tiếp. | Không listener trùng, memory tăng liên tục hoặc scene/network state sai. |
| **T19** | Host/guest thay đổi scene đúng lúc End. | Không dùng reference của NetworkObject đã despawn; local menu load sau stop. |
| **T20** | Dedicated server process dừng theo policy riêng. | Clients có fallback; không cố load menu UI trên headless server. |

**Đừng cho T01 Pass rồi mặc nhiên cho T05 Pass.** Một lần host bấm End thành công không chứng minh đường host crash an toàn; đó là **hai cơ chế khác nhau**. Tương tự, client nhận ACK thành công không chứng minh backend reward đã commit hay Lobby đã thực sự đóng.

### 10.3. Các dấu hiệu cần đo

| Metric/log | Nguồn quan sát | Mục đích |
| --- | --- | --- |
| `endRequestAt`/`phaseEndingAt` | Server session coordinator. | Xác nhận chuyển phase đúng một lần. |
| `ackCount` và `connectedRemoteCount` | Server. | Biết còn client nào đang đợi, không đếm host là remote. |
| `shutdownCalledAt`/`networkStoppedAt` | Host và client. | Kiểm deadline và độ trễ cleanup. |
| `localLobbyLoadedAt` | Local coordinator. | Tìm client bị kẹt giữa stop và menu. |
| `activeNetworkObjects` | NetworkManager/runtime diagnostics theo version. | Tìm object tồn tại sai sau teardown. |
| `subscriptions`/coroutines/VFX | Chủ các hệ local. | Phát hiện listener trùng và object effect còn chạy. |
| Lobby/session ID và trạng thái close | Backend service owner. | Phát hiện cloud lobby “ma”; không log secret. |
| CPU Main/GC/Memory/Frame p95-p99 | Unity Profiler/player build. | Phát hiện teardown spike hoặc memory leak qua nhiều vòng. |
| RTT/jitter/loss/send queues | Transport/network tools. | Giải thích ACK đến muộn hoặc disconnect. |

Một báo cáo **có ý nghĩa** gồm thời điểm, session ID (không nhạy cảm), client ID, phase, reason, build/version và kết quả. Dùng timestamp cùng miền clock trên **một máy** để tính duration nội bộ; muốn so server và remote thời điểm tuyệt đối phải tính clock offset/synchronization, không trừ hai đồng hồ máy tùy tiện.

### 10.4. Kiểm hiệu năng của chính lúc cleanup

`NetworkManager.Shutdown()` và tháo nhiều GameObject có thể sinh spike CPU/GC, đặc biệt nếu mỗi `OnNetworkDespawn` đồng loạt release asset, dispose buffer, stop VFX, unload scene hoặc instantiate UI mới.

Các phương án:

- **Dừng spawn/logic mới ở phase Ending** để số lượng object không còn tăng.
- Không tạo **hàng nghìn RPC Despawn riêng** chỉ để dọn toàn phiên.
- Đo CPU Timeline/GC và kiểm callback nào chạy quá lâu.
- Chỉ preload màn LocalLobby khi có ownership bộ nhớ phù hợp; không giữ hai scene lớn cùng lúc vô hạn.
- Với Addressables/native memory, giải phóng sau khi không còn object sử dụng, kiểm snapshot trước/sau nhiều lần rehost.
- Nếu cần animation kết thúc trận, giới hạn thời gian và không dùng nó thay server commit/ACK.

## 11. Bài thực hành: chủ phòng đóng phiên HarborArena

**Bối cảnh giả định:** `HarborArena` là game Unity co-op dùng **NGO host-client**. Host H đã commit điểm/giải thưởng lên hệ authoritative và muốn đóng phiên. Có **3 remote clients A, B, C**; game có một scene LocalLobby offline và một scene ArenaMatch được load qua NGO khi đang kết nối.

### 11.1. Dữ kiện

| Đối tượng/tham số | Giá trị giả định |
| --- | --- |
| Host và remote clients | **1 host H + 3 remote A, B, C**. |
| Player NetworkObjects | **4**. |
| Server-owned pickup objects | **12**. |
| Networked NPC objects | **6**. |
| Networked projectiles còn hoạt động | **14**. |
| SessionEndSignal | **1 NetworkObject**. |
| ACK timeout của host | **2,0 giây**, thời gian realtime. |
| Expected-return watchdog của client | **7,0 giây** trước khi tự Shutdown local nếu transport chưa dừng. |
| Timeout sau khi yêu cầu local Shutdown | **5,0 giây** để đợi stop theo sample. |
| Tình huống G1 | A ACK ở **0,18 s**, B ACK ở **0,53 s**, C còn connected nhưng **không ACK**. |
| Tình huống G2 | A/B như G1, nhưng C **disconnect ở 0,70 s** và server thấy client rời tập connected tại **0,75 s**. |
| Tình huống G3 | Host crash ở **0,30 s** trước khi B nhận phase Ending. |
| Scene local | `LocalLobby` không có NetworkManager trùng, coordinator sống qua scene. |

**Phạm vi tính toán:** G1, G2 và G3 là **những tình huống thử riêng**, không cộng thời gian/ACK của chúng. Các mốc 0,18/0,53/0,70/0,75 là dữ kiện giả định trên **timeline server trong bài**, không phải thời gian truyền một chiều áp cho mọi thiết bị. Thời gian load scene và cloud cleanup chưa được cho nên không được tự bịa.

### 11.2. Yêu cầu thực hành

1. Vẽ state machine **Running → Ending → Stopping → LocalLobby**, thêm đường **UnexpectedDisconnect**. Chỉ ra nguồn quyết định của từng state và thời điểm chặn RPC gameplay.
2. Tính số NetworkObjects trong ArenaMatch từ năm nhóm đã cho. Khi đóng **toàn phiên**, có cần client gọi `Despawn()` **từng** object đó không? Giải thích.
3. Ở **G1**, với C còn connected nhưng không ACK, host có thể shutdown sớm theo `AllRemoteClientsAcknowledged()` không? Mốc trễ nhất do timeout là bao nhiêu giây?
4. Ở **G2**, giả sử ACK của A/B đã được server ghi nhận, khi C bị loại khỏi connected set tại 0,75 s, host có thể kết thúc chờ từ thời điểm nào? Vì sao không cần ACK của C sau khi đã disconnect?
5. Ở **G3**, client B chưa nhận Ending, còn A có thể đã nhận. Hãy mô tả đường quay về sảnh của **mỗi client**, bao gồm fallback nếu callback disconnect trễ.
6. Host gọi `Shutdown()` ngay sau gửi RPC End trong cùng frame. Những rủi ro consistency và UX nào xuất hiện? ACK giải quyết **một phần nào** và **không giải quyết phần nào**?
7. Nếu host đã ở `Time.timeScale=0` do menu Pause, lựa chọn `WaitForSeconds(2)` trong coroutine timeout có an toàn không? Cần dùng clock/cơ chế nào?
8. Nếu client ở LocalLobby lại gặp **NetworkManager trùng** hoặc một pooled pickup còn gọi event, bước cleanup/lifecycle nào còn thiếu? Đề xuất cách tái hiện qua 5 lần tạo/đóng phiên.
9. Lobby cloud còn hiển thị session sau khi transport đã Shutdown nhưng `DeleteLobby` thất bại. Vì sao không được nói phiên “hoàn tất cleanup” chỉ vì màn LocalLobby đã load? Xử lý trạng thái danh sách/phòng đó ra sao?
10. Lập test matrix ít nhất tám ca gồm: host End, spam End, client Leave, client không ACK, host crash, packet loss, Android background, rehost/memory leak. Ghi các metric kiểm nghiệm chính.

### 11.3. Gợi ý tự đối chiếu

- State `Ending` là quyết định **server authoritative**; client chỉ áp overlay/chặn input và ACK. Khi stop, local coordinator chờ NGO dừng rồi load scene offline.
- Tổng NetworkObjects trong dữ kiện là `4+12+6+14+1=37`. **Không** cần remote client tự Despawn 37 objects. NGO shutdown xử lý lifecycle; các components vẫn dọn local coroutine/VFX/listeners.
- **G1:** C còn connected nên điều kiện ACK-all chưa đạt; host shutdown khi **2,0 s timeout** nếu không có lý do dừng khác.
- **G2:** khi C rời connected set ở **0,75 s**, A và B đều đã ACK, điều kiện đã đạt; host có thể shutdown từ **khoảng 0,75 s** (ở lần kiểm tra coroutine tiếp theo), không đợi 2,0 s.
- **G3:** client nào đã thấy Ending chuyển expected-return, đợi transport stop hoặc watchdog **7,0 s** rồi tự Shutdown; client chưa thấy Ending dựa vào disconnect/transport timeout, sau đó unexpected-return. Không suy ra cả hai sẽ về menu tại đúng 0,30 s vì thời gian phát hiện mất kết nối chưa cho.
- ACK có nghĩa **client đã quan sát Ending/gửi ACK**, không bảo đảm người chơi đọc, save bền, nhận mọi RPC, backend commit hay scene load hoàn tất. Ngay cả reliable RPC cũng không bảo đảm delivery nếu host crash trước khi gửi/nhận ACK.
- `WaitForSeconds` dùng scaled time có thể kẹt khi `Time.timeScale=0`. Dùng `Time.realtimeSinceStartup` với `yield return null` hoặc `WaitForSecondsRealtime` đúng deadline.
- Cloud Lobby/session service có lifecycle **ngoài NGO**, cần API quyền tương ứng và TTL/retry; không tái sử dụng join code cũ.
- Rehost cần kiểm **một NetworkManager, một return coordinator**, không callback duplicate và không còn session-scoped NetworkObject/FX tham chiếu phiên trước.

## 12. Checklist trước khi phát hành luồng End Session

- [ ] Phân biệt **End Match**, **End Session**, **Client Leave**, **LocalLobby** và backend Lobby/Relay.
- [ ] End button chỉ host có quyền bấm; server kiểm phase và idempotency.
- [ ] Kết quả trận/rewards đã **commit ở nguồn authoritative** hoặc có quy trình retry/rollback rõ trước Shutdown.
- [ ] Phase `Ending` là server-owned state; client nhận và **chặn input/gameplay requests**.
- [ ] Server gameplay RPCs đã kiểm phase, không áp pickup/damage/currency mới sau khi trận chốt.
- [ ] Connection approval/session join policy từ chối người mới trong Ending.
- [ ] Có ACK hoặc cơ chế tương đương khi cần UX kết thúc, nhưng luôn có **deadline hữu hạn** và không hứa giao tin tuyệt đối.
- [ ] Không gửi RPC rồi gọi Shutdown ngay và mặc định clients đã nhận.
- [ ] Host `Shutdown` đúng vai trò; dedicated server có stop policy riêng.
- [ ] Remote client xử lý **Ending lẫn unexpected disconnect**, không cần RPC cuối để sống sót.
- [ ] Local return coordinator sống qua NGO despawn, chặn double-load bằng cờ idempotent.
- [ ] Chỉ load scene LocalLobby sau khi transport/NGO đã dừng theo API/callback version hỗ trợ.
- [ ] Player/pickup/NPC components hủy subscription, dừng coroutine/VFX/audio ở `OnNetworkDespawn`.
- [ ] Mọi đối tượng pooled reset state và không giữ callback/NetworkObjectId cũ qua rehost.
- [ ] Input queue, UI selection, camera follow, HUD, interpolation và session cache được reset sau stop.
- [ ] Trong LocalLobby không có NetworkManager trùng và không còn networked scene object cũ.
- [ ] Backend Lobby/Relay/session owner cleanup **độc lập**, có error handling, TTL/retry và UI trạng thái khi đóng lỗi.
- [ ] Người chơi có thể **Host/Join lại** sau End mà không phải khởi động ứng dụng.
- [ ] Đã chạy host End bình thường, host crash, packet loss, client không ACK, pause/resume và reconnect.
- [ ] Đã đo CPU/GC/Memory, số callback, network stop latency và kiểm 5 vòng rehost không leak.
- [ ] Nhật ký đủ truy sự cố nhưng không lộ account tokens, service keys hay mã phòng nhạy cảm.

**Ghi nhớ:** Khi chủ phòng kết thúc phiên, **NGO state, transport, scene local và backend lobby** là những vòng đời khác nhau. Hãy chuyển server state sang Ending để ngừng gameplay, cho client cơ hội biết lý do (ACK có timeout), **dọn đúng những tài nguyên đã sở hữu**, rồi tải sảnh **sau khi kết nối đã dừng**. Đường mất host đột ngột phải hoạt động độc lập với lời chào cuối của host; nếu không, một RPC bị mất có thể để client mắc kẹt trong trận đã chết.

## Tài liệu tham khảo chính thức

- [Unity Netcode for GameObjects — About](https://docs-multiplayer.unity3d.com/netcode/current/about/): phạm vi NGO và phiên bản package.
- [Unity Netcode — NetworkManager](https://docs-multiplayer.unity3d.com/netcode/current/components/networkmanager/): connection state, server/client/host và vòng đời Shutdown.
- [Unity Netcode — NetworkObject](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkobject/): spawn, ownership, observer và định danh.
- [Unity Netcode — NetworkBehaviour](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkbehaviour/): `OnNetworkSpawn`/`OnNetworkDespawn`.
- [Unity Netcode — NetworkVariable](https://docs-multiplayer.unity3d.com/netcode/current/basics/networkvariable/): state, permissions và giá trị ban đầu.
- [Unity Netcode — RPC](https://docs-multiplayer.unity3d.com/netcode/current/advanced-topics/message-system/rpc/): universal `[Rpc]`, `RpcParams` và lựa chọn delivery.
- [Unity Netcode — Connection Approval](https://docs-multiplayer.unity3d.com/netcode/current/basics/connection-approval/): xác minh kết nối và chặn join khi phiên đóng.
- [Unity Netcode — Scene Management](https://docs-multiplayer.unity3d.com/netcode/current/basics/scenemanagement/): scene sync khi vẫn connected.
- [Unity Multiplayer Services](https://docs.unity.com/ugs/en-us/manual/mps-sdk/manual): thành phần quản lý session và các dịch vụ kết nối theo phiên bản.
- [Unity Lobby](https://docs.unity.com/ugs/en-us/manual/lobby/manual/lobby-overview): vòng đời lobby, host và player membership.
- [Unity Relay](https://docs.unity.com/ugs/en-us/manual/relay/manual/introduction): allocation, join code và connection.
- [Unity Multiplayer Tools](https://docs.unity3d.com/Packages/com.unity.multiplayer.tools@2.2/manual/index.html): network diagnostics và công cụ thử nghiệm.
- [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU, memory, GC và frame spikes khi teardown.

> **Lưu ý phiên bản:** cú pháp universal `[Rpc]`, các callbacks ngừng server/client, Connection Approval, scene sync và cách Shutdown hoàn thành có thể thay đổi theo **Unity Editor, NGO/Transport/Multiplayer Services versions và platform**. Đối chiếu tài liệu đúng package đang dùng, compile/test với **host+remote clients trong player builds**, kiểm thêm unexpected disconnect thực tế; mã workshop không thay thế session persistence, cloud cleanup hay host migration hoàn chỉnh.
