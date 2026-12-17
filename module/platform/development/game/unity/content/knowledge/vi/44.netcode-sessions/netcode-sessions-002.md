# Kết nối phiên với Netcode for GameObjects và kiểm tra NetworkManager khởi tạo đúng một lần

Một game Unity có thể mở menu tạo phòng, sinh mã mời thành công nhưng **client vẫn không vào được trận**. Hoặc game chạy tốt khi Host bấm Play lần đầu nhưng lần quay lại menu rồi tạo phòng thứ hai xuất hiện hai `NetworkManager`, hai transport hoặc callback kết nối chạy lặp. Để xử lý, phải tách rõ **vòng đời của một phiên chơi** khỏi **vòng đời của kết nối Netcode** và xác định **duy nhất nơi được tạo, khởi động và dừng mạng**.

Bài thuộc chương **Phiên chơi với Netcode** của module **GAME_UNITY**, gắn với scene, GameObject/prefab, C#/`MonoBehaviour`, Input, vật lý, UI và việc kiểm thử hiệu năng trên thiết bị đích. Ta sẽ cấu hình **Netcode for GameObjects (NGO)** với `NetworkManager` và `UnityTransport`, thiết kế luồng Host/Client/Server, chặn khởi tạo trùng, phân biệt kết nối LAN với phiên dùng **Sessions/Relay**, xử lý chuyển scene và kiểm thử reconnect. Ví dụ minh họa dùng API phổ biến của **NGO 1.x–2.x** và **Unity Transport/UTP** tương ứng; luôn đối chiếu version package, thành phần transport và API session đang được dự án sử dụng.

## 1. “Có phiên” không đồng nghĩa “đã kết nối”

Một hệ multiplayer thường có ba lớp khác nhau:

| Lớp | Công việc | Dấu hiệu hoàn thành |
| --- | --- | --- |
| **Session/discovery** | Tạo/tìm/join phòng, mã mời, thành viên, metadata và quyền truy cập | Người chơi được chấp nhận vào phiên ở tầng dịch vụ |
| **Transport** | Thiết lập đường truyền thực tế: LAN IP/port, Relay allocation hoặc cơ chế kết nối khác | Transport thiết lập hoặc có thể trao đổi dữ liệu |
| **Netcode for GameObjects** | Chạy Host/Server/Client, handshake/approval, tạo `NetworkObject`, đồng bộ scene và trạng thái | Client có callback kết nối thành công và được server chấp nhận |

Ví dụ người chơi B nhập **mã phòng** và dịch vụ Sessions báo đã join. Điều đó **chưa chứng minh** B đã kết nối vào Host NGO, nhận player prefab hoặc sẵn sàng gameplay. Khi dùng Relay, **session code**, **Relay join code** và **địa chỉ IP/port** là những loại thông tin khác nhau, không được lấy một mã thay cho loại còn lại.

```text
                 MENU / SESSION UI
                   Tạo hoặc join phòng
                            │
                            ▼
               SESSION SERVICE (nếu dùng)
              Thành viên, mã mời, metadata
                            │
                            ▼
                TRANSPORT CONFIGURATION
          Direct IP:host:port  hoặc  Relay config
                            │
                            ▼
                  NETWORK MANAGER
           StartHost / StartServer / StartClient
                            │
                Handshake / approval / sync
                            │
                            ▼
                    NGO CONNECTED
                  Spawn, scene, gameplay
```

**Không dùng cùng một biến `isConnected` cho mọi lớp.** Có thể có session join thành công nhưng Netcode đang kết nối; cũng có thể Netcode mất đường truyền trong khi session metadata còn tồn tại một thời gian. UI cần trạng thái cụ thể để người chơi hiểu đang gặp vấn đề ở bước nào.

### 1.1. Host, Server và Client

- **Host:** cùng tiến trình vừa là server có thẩm quyền vừa là client local. Trong NGO, `StartHost()` khởi động vai trò này.
- **Dedicated Server:** chạy server không kèm client người chơi ở cùng tiến trình; dùng `StartServer()` trong quy trình server build phù hợp.
- **Client:** kết nối tới server/host qua transport đã cấu hình; dùng `StartClient()`.
- **Session owner/host member:** vai trò trong dịch vụ session, **không được tự động coi là `NetworkManager.IsServer`**; cách liên kết hai khái niệm do SDK session/network handler quyết định.

Trong listen-server/Host, một process có thể có cả `IsServer == true` và `IsClient == true`. Code như “nếu client thì luôn gọi StartClient” sẽ sai trên Host nếu không xét vai trò. Luôn xác định **một role duy nhất** khi khởi chạy.

## 2. Chuẩn bị project NGO và scene bootstrap

### 2.1. Gói, prefab và cấu hình

Đối với một bài lab kết nối LAN đơn giản:

1. Cài **Netcode for GameObjects** và **Unity Transport** có phiên bản tương thích qua Package Manager. Bật các build module cần thiết cho Windows/Android hoặc nền tảng sẽ phát hành.
2. Tạo scene `Bootstrap`; trong đó tạo một GameObject gốc **SessionNetworkRoot** chứa **NetworkManager**, **UnityTransport** và script điều phối phiên.
3. Trong Inspector của `NetworkManager`, chọn **UnityTransport** làm Network Transport. Cấu hình các mục network như tick rate, connection approval hoặc scene management theo nhu cầu bài lab.
4. Tạo prefab `PlayerAvatar` có `NetworkObject` ở gốc và các component network cần thiết; đăng ký vào danh sách network prefabs/đường đăng ký mà bản NGO sử dụng. Nếu dùng Player Prefab tự spawn, thiết lập trường Player Prefab tương ứng.
5. Thêm scene `Bootstrap`, `Lobby`, `Arena` vào danh sách scene được build và cấu hình **network scene management** nếu muốn server đồng bộ tải scene.
6. Trong `Lobby` và `Arena` **không đặt thêm NetworkManager hoặc UnityTransport đang hoạt động như một manager độc lập**. Chỉ các network-spawned objects, UI và gameplay components cần thiết.
7. Cấu hình một camera/UI local và các component âm thanh theo owner, không tạo camera/HUD trên mọi avatar remote rồi bật tất cả.
8. Tạo nút Host, Client, Server (nếu test dedicated server) và Disconnect gọi vào **một coordinator**, không gọi NGO trực tiếp trong nhiều nút/script riêng.

Khi dùng một root tồn tại qua scene, đặt root ở **đỉnh hierarchy** để có thể `DontDestroyOnLoad(gameObject)`. Không gọi `DontDestroyOnLoad` cho một GameObject con gắn lẫn dưới prefab gameplay rồi mong mọi quan hệ scene tự đúng.

### 2.2. Một nguồn sở hữu NetworkManager

Thiết kế đơn giản:

```text
Bootstrap scene
  └─ SessionNetworkRoot  ← CHỈ MỘT
       ├─ NetworkManager
       ├─ UnityTransport
       └─ NgoSessionCoordinator
                │
       DontDestroyOnLoad root
                │
      Lobby / Arena / Results
         (không tạo thêm manager)
```

**Một `NetworkManager` trên mỗi tiến trình** là mặc định cho vòng đời NGO thông thường. Điều này không có nghĩa cả hai máy dùng chung một instance; mỗi client và server có instance riêng **trong tiến trình của mình**.

Các bẫy thường gặp:

- Root network có mặt **cả trong Bootstrap lẫn Lobby prefab**, nên khi load additive xuất hiện hai manager.
- Mỗi lần bấm Create Room, code `Instantiate(networkManagerPrefab)` lần nữa thay vì dùng instance đã khởi tạo.
- Một `OnEnable`, một UI button và một callback của Sessions SDK **đều gọi `StartHost()`**.
- Khi quay lại Bootstrap sau trận, scene tạo root mới trong khi root cũ ở `DontDestroyOnLoad`.
- Enter Play Mode Options có **Domain Reload tắt**, khiến static cache/handlers còn từ lượt chạy trước dù scene đã dựng lại.
- Callback không được unsubscribe khi panel bị destroy, dẫn tới hai UI cùng phản ứng với một sự kiện.

**Quy tắc:** xác định một **composition root/session coordinator** sở hữu mọi thao tác start/stop; UI chỉ gửi **ý định**. Các event từ SDK bên ngoài phải đến coordinator rồi mới ảnh hưởng Netcode.

## 3. Điều kiện an toàn trước khi StartHost/StartClient

Một nút “Tạo phòng” chỉ nên gọi Start khi:

1. `NetworkManager` và `NetworkTransport` đã có tham chiếu hợp lệ.
2. `NetworkManager.Singleton` hiện tại trỏ về manager dự kiến; không có manager thứ hai trong các object đã load.
3. Transport đã được cấu hình cho **phương thức kết nối được chọn**, ví dụ địa chỉ LAN hoặc Relay.
4. Không đang có một phiên đang lắng nghe/đang kết nối; không trong quá trình shutdown.
5. Session/Auth/Relay đã chuẩn bị xong nếu là phương thức cần chúng.
6. Coordinator có thể nhận callback ngay từ lúc Start, tránh bỏ mất event do đăng ký quá muộn.

`StartClient()` trả `true` không có nghĩa “đã kết nối và vào gameplay”: đó chỉ là **tín hiệu start thủ tục ở thời điểm gọi**. Kết nối hoàn tất/bị từ chối được phản ánh qua callback/trạng thái NGO và session flow. Tương tự, `StartHost()` thành công không chứng minh một remote client đã join.

### 3.1. Kiểm tra instance nhưng đừng coi check một lần là đủ

Một kiểm tra trong scene có thể dùng `FindObjectsOfType<NetworkManager>(true)` để đếm manager hiện đang load (API này có thể được đánh dấu obsolete ở Unity mới; tương đương có `FindObjectsByType` trên các phiên bản hỗ trợ). Nhưng phép đếm **không thấy prefab asset chưa instantiate** và không ngăn một scene load về sau tạo bản sao.

Cần kết hợp:
- **Quy tắc cấu trúc scene**: chỉ Bootstrap chứa manager.
- **Kiểm tra runtime trước khi bắt đầu**: count và singleton đúng.
- **Theo dõi mỗi khi load scene**: không spawn manager mới, không mất instance cũ.
- **Test qua nhiều vòng**: Connect → Arena → Disconnect → Lobby → Connect, xem instance ID và event count.

Một số phiên bản NGO có cơ chế singleton tự từ chối/destroy duplicate khi `Awake`. Nếu bản trùng đã bị xử lý trước lúc phép đếm chạy, **count = 1 chưa chứng minh cách dựng scene đúng**. Phải kiểm tra log cảnh báo và cấu trúc scene/prefab, không dựa duy nhất vào counter.

## 4. Ví dụ C#: coordinator khởi động đúng một lần

Đây là **lab kết nối trực tiếp bằng IP/port** sử dụng `UnityTransport.SetConnectionData`, **không phải code tạo/join Unity Sessions hoặc Relay**. File `NgoSessionCoordinator.cs` gắn lên **cùng GameObject gốc** với `NetworkManager` và `UnityTransport`. Các API dùng cách đặt tên phổ biến của NGO 1.x–2.x; nếu project ở một version khác, sửa theo package thực tế.

```csharp
using System;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

[RequireComponent(typeof(NetworkManager))]
[RequireComponent(typeof(UnityTransport))]
public sealed class NgoSessionCoordinator : MonoBehaviour
{
    [Header("References on this root")]
    [SerializeField] private NetworkManager manager;
    [SerializeField] private UnityTransport transport;

    [Header("LAN test only")]
    [SerializeField] private string clientAddress = "127.0.0.1";
    [SerializeField] private ushort port = 7777;

    private bool valid;
    private bool starting;
    private bool stopping;
    private bool subscribed;
    private string state = "NotInitialized";

    public string State => state;
    public event Action<string> StateChanged;

    private void OnEnable()
    {
        // OnEnable đầu tiên chạy trước Start: valid vẫn false.
        // Nếu component được bật lại, đăng ký một lần nữa.
        if (valid) SubscribeCallbacks();
    }

    private void Start()
    {
        // Start chạy sau Awake của các components trong scene.
        if (manager == null) manager = GetComponent<NetworkManager>();
        if (transport == null) transport = GetComponent<UnityTransport>();

        NetworkManager[] found =
            FindObjectsOfType<NetworkManager>(true);

        valid = found.Length == 1 &&
                found[0] == manager &&
                NetworkManager.Singleton == manager &&
                manager.NetworkConfig != null &&
                manager.NetworkConfig.NetworkTransport == transport &&
                transform.parent == null;

        if (!valid)
        {
            Debug.LogError(
                "Network bootstrap sai: phải có đúng một " +
                "NetworkManager, đúng Singleton và UnityTransport.",
                this);
            enabled = false;
            return;
        }

        // Root là đối tượng tồn tại xuyên Lobby / Arena.
        DontDestroyOnLoad(gameObject);

        // Đăng ký trước khi bất kỳ Start... nào được gọi.
        SubscribeCallbacks();

        SetState("Idle");
    }

    public void HostLan()
    {
        if (!TryBegin("StartingHost")) return;

        // Listen 0.0.0.0 để máy LAN có thể kết nối;
        // client trên máy khác dùng IP LAN thực của host.
        transport.SetConnectionData(
            "127.0.0.1", port, "0.0.0.0");

        if (!manager.StartHost())
            StartFailed("StartHostFailed");
    }

    public void DedicatedServerLan()
    {
        if (!TryBegin("StartingServer")) return;

        transport.SetConnectionData(
            "127.0.0.1", port, "0.0.0.0");

        if (!manager.StartServer())
            StartFailed("StartServerFailed");
    }

    public void ClientLan()
    {
        if (string.IsNullOrWhiteSpace(clientAddress))
        {
            SetState("MissingServerAddress");
            return;
        }

        if (!TryBegin("Connecting")) return;

        // Đặt địa chỉ máy chủ trước StartClient.
        transport.SetConnectionData(clientAddress.Trim(), port);

        if (!manager.StartClient())
            StartFailed("StartClientFailed");
    }

    private bool TryBegin(string newState)
    {
        if (!valid || starting || stopping || manager.IsListening)
            return false;

        starting = true;
        SetState(newState);
        return true;
    }

    private void StartFailed(string reason)
    {
        starting = false;
        SetState(reason);
        // Xem NGO/Transport logs, dọn trạng thái còn dang dở
        // theo API version trước khi cho người dùng retry.
    }

    private void OnServerStarted()
    {
        if (stopping) return;

        if (manager.IsHost)
            SetState(starting ? "HostListening" : "HostReady");
        else if (manager.IsServer)
        {
            starting = false;
            SetState("ServerListening");
        }
    }

    private void OnClientConnected(ulong clientId)
    {
        if (stopping) return;

        if (manager.IsClient && clientId == manager.LocalClientId)
        {
            starting = false;
            SetState(manager.IsHost
                ? "HostReady" : "ClientConnected");
        }
        else if (manager.IsServer)
        {
            // Server được thông báo client khác đã join.
            Debug.Log("Client connected, id=" + clientId, this);
        }
    }

    private void OnClientDisconnected(ulong clientId)
    {
        if (stopping) return;

        if (clientId == manager.LocalClientId && !manager.IsServer)
        {
            starting = false;
            SetState("Disconnected");
        }
        else if (manager.IsServer)
        {
            Debug.Log("Remote client left, id=" + clientId, this);
        }
    }

    public void Disconnect()
    {
        if (!valid || stopping)
            return;

        if (!starting && !manager.IsListening)
            return;

        stopping = true;
        starting = false;
        SetState("Stopping");
        manager.Shutdown();
        // Shutdown có thể chưa hoàn tất ngay trong mọi version.
    }

    private void Update()
    {
        if (stopping &&
            !manager.IsListening &&
            !manager.IsClient &&
            !manager.IsServer)
        {
            stopping = false;
            SetState("Idle");
        }
    }

    private void SetState(string next)
    {
        if (state == next) return;
        state = next;
        StateChanged?.Invoke(next);
        Debug.Log("NGO session state: " + next, this);
    }

    private void SubscribeCallbacks()
    {
        if (subscribed || manager == null) return;

        manager.OnServerStarted += OnServerStarted;
        manager.OnClientConnectedCallback += OnClientConnected;
        manager.OnClientDisconnectCallback += OnClientDisconnected;
        subscribed = true;
    }

    private void OnDisable()
    {
        if (!subscribed || manager == null) return;

        manager.OnServerStarted -= OnServerStarted;
        manager.OnClientConnectedCallback -= OnClientConnected;
        manager.OnClientDisconnectCallback -= OnClientDisconnected;
        subscribed = false;
    }
}
```

### 4.1. Cách chạy lab bằng hai Player

1. Thêm `SessionNetworkRoot` trong `Bootstrap`, mở scene đó khi chạy Player. Đảm bảo một `NetworkManager` cùng một `UnityTransport` trong hierarchy.
2. Tạo giao diện đơn giản với nút **Host LAN** gọi `HostLan`, nút **Client LAN** gọi `ClientLan` và nút **Disconnect** gọi `Disconnect`. Inspector của `ClientAddress` mặc định `127.0.0.1` chỉ đúng khi host và client chạy **cùng máy**.
3. Trên máy host, gọi `HostLan`. Nếu kết nối từ máy khác trong cùng LAN, đặt `clientAddress` của Player thứ hai là **IPv4 LAN của host**, mở cổng/tường lửa phù hợp.
4. Trên máy client, gọi `ClientLan` và quan sát trạng thái `Connecting` rồi `ClientConnected` khi được server chấp nhận. Không tải gameplay chỉ vì hàm `StartClient()` trả true.
5. Kiểm tra `OnClientConnectedCallback`, scene/network spawn và đồng bộ player. Gọi `Disconnect`; đợi kết thúc trước khi bắt đầu vai trò mới.
6. Thử lại các nút nhiều lần: khi đã `HostReady` mà bấm Host lần nữa, `TryBegin` không gọi `StartHost` lần hai. Khi đang connecting cũng không tạo lần start mới.

**Ranh giới của ví dụ:**

- Lab chỉ nối mạng trực tiếp, **chưa có discovery, Relay, NAT traversal, account authentication hay matchmaking**. Dùng `0.0.0.0` để lắng nghe trên LAN không biến host thành một endpoint Internet an toàn; mở port trên Internet không nên là chiến lược mặc định của game thương mại.
- `FindObjectsOfType<T>(true)` là cách thông dụng ở Unity LTS cũ; ở Unity mới có thể chuyển sang `FindObjectsByType` để tránh cảnh báo obsolete. Chỉ kiểm tra những object **đã load** tại thời điểm chạy.
- `StartHost/StartClient/StartServer` trả bool phản ánh **lệnh khởi động**, không phải một lệnh kết nối blocking. Trạng thái có thể cần timeout và xử lý failure/approval riêng.
- `OnClientDisconnected` không bao phủ toàn bộ lý do fail trong mọi trạng thái SDK. Production nên dùng các callback/reason/transport diagnostics thích hợp với version và tạo một state machine rõ ràng cho timeout, cancel, retry.
- `port`, địa chỉ và vai trò chỉ được thay đổi **khi chưa có session active**. Không gọi `SetConnectionData` trong lúc transport đang kết nối rồi kỳ vọng endpoint đổi an toàn.
- `DontDestroyOnLoad` giữ **cả root** qua scene. Không thêm manager vào `Lobby` hay `Arena`; khi muốn khởi động lại `Bootstrap`, phải tránh instantiate root thứ hai.
- `StateChanged` là event của coordinator. UI đăng ký trong `OnEnable`, hủy trong `OnDisable`; không giữ `TMP_Text` của scene đã unload trong service sống lâu.
- Code không quản lý đổi tài khoản hoặc kết nối lại sau khi server mất mạng; trước khi thêm tính năng đó phải thiết kế xác thực/session generation để không dùng state của trận cũ.

### 4.2. Lỗi dễ bị che trong Host

Trên Host, `OnServerStarted` có thể đến trước khi client local hoàn tất. Ví dụ chuyển `HostListening` sang `HostReady` theo client ID của chính Host; **không lấy server-listening làm bằng chứng rằng mọi remote player đã nhận gameplay state**. Trong dedicated server, không đợi một “local client connected” vì nó không có player local.

Nếu client bị từ chối vì approval, số lượng phiên đã đầy, không phù hợp protocol hoặc transport timeout, UI phải chuyển sang trạng thái lỗi/phục hồi phù hợp. Điều đó **không tự xảy ra** chỉ nhờ nút Disconnect của bài lab.

## 5. Sessions hoặc Relay: ai thực sự sở hữu lệnh Start?

Khi dùng **Unity Gaming Services Multiplayer Services Sessions** hoặc Relay, cần tìm hiểu **cơ chế network handler** của bản SDK đang dùng:

- **Sessions** quản lý việc tạo/tìm/join phiên, người tham gia, quyền vào, session properties hoặc mã mời theo khả năng API.
- **Relay** cung cấp đường truyền trung gian và thông tin allocation/join phù hợp; transport NGO cần được cấu hình từ thông tin này trước khi kết nối nếu dùng Relay.
- **Netcode for GameObjects** chạy handshake/spawn/sync sau khi transport đã có cấu hình.
- **Authentication** (nếu có) nhận diện người dùng với dịch vụ, còn **connection approval/game authority** kiểm tra quyền vào trận. Xác thực với dịch vụ không tự chứng minh client được server gameplay cho phép làm mọi hành động.

**Có hai kiểu điều phối chính; chọn một, không trộn:**

| Kiểu | Ai gọi StartHost/Client? | Trách nhiệm của code dự án |
| --- | --- | --- |
| **Manual NGO orchestration** | `NgoSessionCoordinator` (một nơi) | Tạo/join session, cấu hình Relay/transport, gọi Start, theo dõi connected/reconnect |
| **SDK Sessions network handler quản lý NGO** | Thành phần/handler của integration, theo SDK cấu hình | Chờ session creation/join và callback của handler, **không tự gọi Start lần thứ hai** |

Không có một lời gọi `CreateSessionAsync` chung chung nào bảo đảm mọi phiên bản Unity sẽ tự StartHost; behavior phụ thuộc **package, network handler và cấu hình**. Đọc contract thực tế của SDK trong project. Nếu đã có package tự cấu hình transport và start NGO khi tạo/join session, nút Create/Join chỉ gọi **session API**, rồi theo dõi tình trạng NGO; không chạy thêm `HostLan()` hoặc `ClientLan()` của mục 4.

### 5.1. Luồng tạo/join session khi tự điều phối

```text
HOST
  Authenticate (nếu yêu cầu)
    → Create session/room
    → Allocate Relay (nếu chọn Relay)
    → Configure UnityTransport for Relay
    → NetworkManager.StartHost()  [ONE OWNER]
    → Wait for server started/ready
    → Publish invite/session readiness policy

CLIENT
  Authenticate
    → Join session bằng mã/ID phù hợp
    → Nhận thông tin transport hợp lệ
    → Configure UnityTransport
    → NetworkManager.StartClient()  [ONE OWNER]
    → Wait for approved NGO connection
    → Wait for world/baseline/player ready
    → Enter gameplay
```

Đây là **sơ đồ trách nhiệm**, không phải thứ tự API cứng cho mọi SDK. Một provider có thể đòi Host bắt đầu network trước khi publish session, hoặc tự quản lý readiness; hãy dùng đúng workflow SDK phiên bản cụ thể.

**Không gọi `UnityTransport.SetConnectionData("127.0.0.1", ...)` để kết nối tới Relay allocation.** Cấu hình Relay thường dùng dữ liệu allocation, endpoint và giao thức cụ thể do SDK/transport cung cấp; giá trị IP/port LAN từ bài lab không thay thế Relay.

### 5.2. Có session nhưng kết nối thất bại

Ví dụ `JoinSessionByCode` thành công nhưng `StartClient` thất bại:

1. Ghi lỗi vào **đúng lớp**: session join đã thành công; transport/NGO chưa thành công.
2. Không spawn player bằng tay tại client khi chưa được server approve.
3. Dọn/rollback **membership hoặc connection resources** theo contract của session provider; tránh ghost participant chiếm chỗ.
4. Hiển thị retry hoặc quay về lobby. Không spam StartClient trong mỗi `Update`.
5. Nếu đã nhận Relay allocation, kiểm tra thời hạn/validity của allocation khi retry; không giữ endpoint cũ vô thời hạn.

Khi **Host đóng phòng**, đừng chỉ `NetworkManager.Shutdown()` nếu session service vẫn giữ room là open. Cần chính sách đóng/rời session, release transport resources, tắt NGO và cập nhật UI; thứ tự cụ thể do integration quyết định. Một số backend hỗ trợ host migration; **NGO + Relay tự thân không bảo đảm phiên tiếp tục khi listen-host rời**.

## 6. Scene và NetworkObject: kết nối xong vẫn chưa vào trận

Sau khi Netcode connected, server thường phải đồng bộ scene/gameplay:

- **NetworkObject** là cơ sở nhận diện object theo NGO; prefab người chơi cần được cấu hình và đăng ký đúng.
- **NetworkBehaviour** dùng `OnNetworkSpawn` để khởi tạo phần phụ thuộc owner/server/client, không dựa vào `Awake` làm thời điểm đã có network identity.
- Nếu bật **Network Scene Management** của NGO, server dùng API scene manager của NGO để đồng bộ những scene cần thiết thay vì client tự `SceneManager.LoadScene` và kỳ vọng các `NetworkObject` scene-based tự đồng nhất.
- Late-join client có thể cần đợi cả **synchronization/baseline/scene load** trước khi UI đánh dấu `GameplayReady`.
- Object local camera/input/HUD chỉ bật cho **owner phù hợp**; dedicated server không cần camera hoặc audio scene của người chơi.
- Khi network despawn/scene unload, component unsubscribe event và xóa reference cũ; không để callbacks từ trận trước cập nhật entity mới.

Ví dụ một dấu vết kiểm tra network spawn trong prefab:

```csharp
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkAvatarDiagnostics : NetworkBehaviour
{
    public override void OnNetworkSpawn()
    {
        Debug.Log(
            "Avatar spawned; NetworkObjectId=" + NetworkObjectId +
            "; OwnerClientId=" + OwnerClientId +
            "; IsOwner=" + IsOwner +
            "; IsServer=" + IsServer,
            this);

        // Production: local camera/input chỉ bật nếu IsOwner.
        // Gameplay authority: server kiểm tra quyền rồi mới mutate.
    }

    public override void OnNetworkDespawn()
    {
        // Unsubscribe events và bỏ tham chiếu tới scene/owner cũ.
    }
}
```

`OnNetworkSpawn` cho biết object đã được NGO spawn trong phạm vi context hiện tại, **không nhất thiết** toàn bộ scene/đối tượng liên quan đã sẵn sàng cho một thao tác gameplay. Nếu cần gate mở input, định nghĩa bước **GameplayReady** phụ thuộc những entity và dữ liệu nền tảng bắt buộc.

### 6.1. Load scene qua NetworkManager

Trong đường NGO với scene management được bật, server có thể gọi API dạng:

```csharp
// Ví dụ chỉ chạy ở phía server sau khi manager sẵn sàng.
using Unity.Netcode;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class NetworkArenaLoader : MonoBehaviour
{
    [SerializeField] private NetworkManager manager;

    public void LoadArena()
    {
        if (manager == null ||
            !manager.IsServer ||
            !manager.NetworkConfig.EnableSceneManagement)
            return;

        manager.SceneManager.LoadScene("Arena", LoadSceneMode.Single);
    }
}
```

Cần đưa scene `Arena` vào Build Settings/Build Profiles, định nghĩa cách chuyển scene cho client đã connected, kiểm tra object `DontDestroyOnLoad` và handlers hoàn tất load. Không gắn NetworkManager vào `Arena`: nếu mỗi lần server chuyển scene lại tạo thêm manager, toàn bộ guard ban đầu mất ý nghĩa.

Nếu dự án dùng **custom scene management**, phải tự chịu trách nhiệm đồng bộ scene/object lifecycle theo contract của NGO, không gọi `NetworkSceneManager` khi tính năng đó bị tắt rồi tự cho là API lỗi.

## 7. Chẩn đoán: NetworkManager khởi tạo mấy lần?

**Đếm instance** và **đếm start/connected events** là hai loại kiểm tra khác nhau:

| Tình huống | Instance count | Vấn đề |
| --- | ---: | --- |
| Một manager, bấm Host hai lần liên tiếp | 1 | Có hai **lệnh start**; cần guard `starting/IsListening` |
| Hai manager trong hai scene đang load | 2 hoặc bản trùng tự bị hủy | Sai bootstrap/scene design |
| Một manager, hai UI scripts subscribe cùng callback | 1 | UI nhận event đôi; cần rõ event lifetime |
| Một manager sống qua scene, `OnDisable` tắt subscription sai | 1 | Không còn nhận trạng thái, dù transport vẫn chạy |
| Một manager nhưng session SDK đã tự start rồi code gọi StartHost | 1 | **Hai nguồn điều phối**, xung đột ownership |
| Mỗi lần quay menu lại tạo prefab manager mới | Có thể thay đổi theo thời điểm | Vòng đời không xác định, mất callback hoặc duplicate |

### 7.1. Quy trình tái hiện lỗi có kiểm soát

1. Khi vào `Bootstrap`, xác minh có **một** manager sống và Singleton trỏ vào nó; ghi `GetInstanceID()` trong log nội bộ nếu cần.
2. Bấm Host **một lần**, ghi role, state, port, status transport và callback; test double click.
3. Từ máy thứ hai, StartClient; kiểm tra `OnClientConnectedCallback` và player spawn đúng một lần mỗi client theo chính sách.
4. Server load `Arena` rồi quay `Lobby`. Kiểm tra **manager instance ID không đổi**, không có hai transport, và callback không nhân đôi.
5. Disconnect khi đang kết nối hoặc khi remote client vừa vào; xem state machine có cleanup một lần.
6. Thử **20 chu kỳ** Start → Connect → Scene load → Disconnect → Reconnect; kiểm tra CPU/Memory và các reference cũ.
7. Tắt Domain Reload trong Editor (nếu dự án dùng), lặp Play–Stop–Play; kiểm tra static state, callbacks và root cũ.
8. Build **Development Player** và xác minh hành vi tương tự; Editor/Host chung process không đủ chứng minh client ngoài mạng thực hoạt động.

Một log có cấu trúc trong Development Player nên chứa: build version, session ID **không nhạy cảm**, network role, server/client ID, event stage, local state, số manager đang load, thời điểm và mã lỗi transport. **Không log auth token, Relay credential, join secret hoặc thông tin cá nhân**. Bật logging có chọn lọc để tránh tác động frame time.

### 7.2. Tại sao sự kiện Connected chạy hai lần?

Trước khi kết luận có hai `NetworkManager`, kiểm tra xem:

- Callback đăng ký hai lần do `OnEnable` hoặc vì không hủy ở `OnDisable`?
- Có event từ Host local client **và** một remote client, thực chất là **hai client ID khác nhau**?
- Có code server và client cùng chạy trong Host, làm cùng logic một lần trên mỗi role?
- UI vừa nhận callback NGO vừa nhận callback session provider cho cùng bước logic?
- `OnNetworkSpawn` của prefab diễn ra trên **mỗi process** là đúng; không phải đối tượng được spawn hai lần trên cùng máy.

Để phát hiện lỗi thật, ghi **process/role/clientId/objectId/session generation**. Không dùng tổng số dòng Console của tất cả máy làm số lần network spawn toàn hệ thống.

## 8. Lỗi phổ biến khi tạo hoặc tham gia phiên

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `NetworkManager.Singleton` null | Manager chưa có/đã Destroy, code chạy trước Awake | Tạo bootstrap một lần; gọi từ thời điểm sau component init |
| StartHost trả false | Manager đang active, transport thiếu/sai, cấu hình invalid | Kiểm tra instance/role/transport, logs và shutdown state |
| Bấm Create hai lần tạo hai room | Session request đang pending nhưng UI vẫn cho nhấn | State machine + idempotent tạo phiên khi provider hỗ trợ |
| Create session xong không vào game | Chỉ có session metadata, chưa NGO connect/sync | Theo dõi riêng session, transport, NGO, GameplayReady |
| Client StartClient true nhưng vẫn bị kick | Timeout/approval/auth/version mismatch | Đợi callback, đọc reason theo NGO/transport version |
| Client từ máy khác không vào Host LAN | Dùng `127.0.0.1` ở client khác, firewall, sai port | Dùng IP LAN của host, kiểm tra cổng và routing |
| Join bằng mã Relay nhưng dùng SetConnectionData LAN | Nhầm thông tin session/Relay/IP | Cấu hình transport từ allocation đúng SDK |
| Vào Arena thì disconnect | Scene mới có manager/transport thứ hai hoặc scene sync sai | Một persistent root, NGO scene manager nếu dùng |
| Host chơi được, remote player không spawn | PlayerPrefab/NetworkObject chưa đăng ký hoặc approval lỗi | Kiểm prefab, spawn flow, session state |
| Gọi StartClient trong SDK callback tự start | Hai nguồn điều phối | Chọn manual hoặc SDK network handler |
| UI cập nhật hai lần | Listener trùng, callback từ Host và Client được xử lý như nhau | Unsubscribe, phân biệt role/clientId |
| Quay menu rồi không thể Host lại | Shutdown chưa hoàn tất hoặc session cũ chưa release | Đợi teardown theo state, dọn session/transport |
| Client không reconnect được | Relay allocation hết hạn, world generation/session cũ | Tạo/join lại theo policy, đồng bộ full state |
| Dedicated server cố bật UI/HMD/camera | Presentation không tách server gameplay | Tách scene/client view và dùng headless/server build thích hợp |

**Không sửa mọi lỗi bằng cách gọi `Shutdown()` rồi `StartHost()` ngay trong cùng callback.** Transport, session provider, object despawn, approvals và scene lifecycle có thể còn đang teardown. Phải có một state transition rõ và chỉ start lại sau khi tầng liên quan thực sự hoàn tất.

## 9. Bài thực hành: một phòng co-op, không trùng NetworkManager

### 9.1. Dữ kiện

Game Unity `SkyHarborCoop` có các scene `Bootstrap`, `Lobby` và `Arena`. Trong `Bootstrap` có prefab `SessionNetworkRoot` gồm `NetworkManager + UnityTransport + NgoSessionCoordinator`. Nhóm thử trên Windows Player qua LAN, port **7777**. Server gửi state qua NGO; prefab người chơi `PlayerAvatar` có `NetworkObject`. Sau khi kết nối, server load `Arena` cho mọi client qua NGO scene management.

Trong một phiên test, nhóm ghi nhận:

- Host gọi `StartHost()` một lần và start thành công.
- Khi mở `Lobby`, scene này cũng tự instantiate thêm `SessionNetworkRoot`; giả định cả hai object còn tồn tại trước khi cơ chế singleton/cleanup xử lý.
- Một nút `CreateRoom` có hai listeners cùng gọi `HostLan()`.
- Máy Client B dùng `127.0.0.1:7777` mặc dù chạy trên laptop thứ hai cùng mạng LAN.
- Dịch vụ session trả trạng thái `Joined` cho Client B, nhưng callback NGO `OnClientConnectedCallback` chưa xuất hiện.
- Khi Host load `Arena`, một script ở client tự gọi `SceneManager.LoadScene("Arena")`; scene còn chứa manager riêng.
- Khi Host bấm Disconnect, UI gọi `StartHost()` ngay frame kế tiếp trong lúc `Shutdown` còn đang xử lý.

**Yêu cầu:**

1. Phân biệt ba lớp **session**, **transport** và **NGO**. Tại sao “Joined” chưa đủ để bật nút chơi?
2. Có bao nhiêu `NetworkManager` đang tồn tại ngay sau khi Lobby instantiate thêm root theo giả định? Nguyên nhân kiến trúc là gì?
3. Vì sao hai listeners vào một nút CreateRoom vẫn có thể gây lỗi dù instance count = 1? Guard nào cần có?
4. Máy B phải dùng endpoint nào để kết nối LAN tới Host? Tại sao `127.0.0.1` sai trên laptop thứ hai?
5. Phân tích vì sao client tự load `Arena` có thể xung đột NGO scene management và vòng đời persistent root.
6. Chọn thứ tự dọn phiên khi Disconnect và điều kiện hợp lệ để StartHost lại.
7. Viết checklist ít nhất tám ca regression gồm Host, remote Client, Dedicated Server (nếu hỗ trợ), scene transitions, double click, reconnect, domain reload và Player build.
8. Đề xuất log tối thiểu để điều tra liệu callback bị gọi hai lần vì **hai Client IDs**, **hai subscriptions** hay **hai managers**.

### 9.2. Tự đối chiếu

**Câu 1.** `Joined` của session service chỉ xác nhận membership/metadata. Cần transport được cấu hình và kết nối, NGO handshake/approval thành công, rồi server/client đồng bộ scene, player prefab và world baseline. Chỉ khi game state cần thiết sẵn sàng mới đánh dấu `GameplayReady`.

**Câu 2.** Ngay sau khi instantiate `Lobby` thêm root và trước khi cleanup theo giả định: **2 NetworkManager**. Lỗi là đặt manager trong nhiều scene, không có một owner bootstrap duy nhất; phải bỏ bản trong Lobby/Arena hoặc đổi cơ chế tạo để chỉ có một root trên mỗi process.

**Câu 3.** Hai listeners có thể gọi `StartHost()` hai lần trên **cùng một manager**. Dùng một coordinator, cờ `starting/stopping`, kiểm tra `IsListening`, disable nút khi request pending và tránh SDK auto-start chồng lên manual.

**Câu 4.** Máy B phải dùng **IP LAN thật của Host** (và port 7777) trong mạng được phép. `127.0.0.1` là loopback của **chính laptop B**, không trỏ tới Host ở máy A. Trong môi trường Internet/NAT, thường phải dùng Relay hoặc kiến trúc server phù hợp, không chỉ đổi IP.

**Câu 5.** Khi bật NGO scene management, server điều phối load; client tự load có thể đi lệch trạng thái synchronized scene và tạo NetworkObjects sai/lifecycle conflict. Manager ở Arena là bản sao nguy hiểm, nên chuyển sang một root persistent từ Bootstrap.

**Câu 6.** Chặn thêm lệnh start, dừng gameplay, release/disconnect NGO đúng state, rời/đóng session service và Relay theo workflow SDK, dọn callback/scene refs, chờ hoàn tất teardown rồi mới cho Start mới. Không chạy `StartHost` ngay frame sau `Shutdown` nếu chưa xác nhận trạng thái idle.

**Câu 7.** Ví dụ: (a) một manager khi vào Bootstrap; (b) bấm Host đôi chỉ có một start; (c) remote Client được NGO approve và spawn một avatar; (d) server load Lobby/Arena hai chiều không tạo root thứ hai; (e) dedicated server hoạt động không cần client camera/UI; (f) disconnect trong lúc connecting/scene loading không crash; (g) 20 chu kỳ connect/disconnect không leak/subscription trùng; (h) domain reload off Play–Stop–Play không giữ state cũ; (i) hai Player build trên hai máy LAN; (j) session provider + Relay khi dùng, không double-start.

**Câu 8.** Log `process role, manager.GetInstanceID()`, `NetworkManager.Singleton == expected`, số managers load, `clientId`, event type, session generation và timestamp. Phân biệt hai client IDs khác nhau là event đúng; cùng client ID có thể do duplicate subscription; nhiều instance IDs hoặc cảnh báo singleton phản ánh lỗi bootstrap. Không ghi token/session secret vào log.

### 9.3. Tiêu chí hoàn thành

- Phân biệt chính xác **session membership**, **transport connectivity** và **NGO connected/synchronized gameplay**.
- Tổ chức một `NetworkManager` và một nơi sở hữu start/stop trên mỗi process; không tạo duplicate khi load scene.
- Biết cấu hình `UnityTransport` cho LAN, và hiểu Relay/Sessions phải dùng luồng SDK riêng.
- Dùng đúng `StartHost`, `StartServer`, `StartClient`, `Shutdown` và callbacks; không nhầm trả về true với connect hoàn tất.
- Cấu hình player prefab có `NetworkObject`, quản lý `OnNetworkSpawn` và scene transition qua NGO khi bật network scene management.
- Xây state machine chống double-click/duplicate callbacks, xử lý disconnect và retry sau teardown đúng cách.
- Kiểm thử nhiều Player thực, scene transitions, reconnect và vòng đời root qua nhiều lần, đồng thời biết đọc logs/Profiler.

**Kết quả cần đạt:** người học kết nối được một phiên co-op Unity với Netcode for GameObjects và Unity Transport, phân biệt rõ dịch vụ phiên với đường truyền và đồng bộ gameplay, thiết kế NetworkManager khởi tạo đúng một lần và chỉ một coordinator sở hữu khởi động mạng, đồng thời chẩn đoán được lỗi double-start/duplicate manager, xử lý chuyển scene, disconnect và kiểm chứng trên Player build thiết bị đích.
