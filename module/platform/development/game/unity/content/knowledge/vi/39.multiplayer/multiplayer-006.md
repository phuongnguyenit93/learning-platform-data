# Thiết kế lobby, tham gia trận và kết nối lại

> **Chương:** Trò chơi nhiều người  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một người chơi tạo phòng bốn người, gửi mã mời cho bạn và nhấn **Sẵn sàng**. Sau khi host bấm **Bắt đầu**, các máy tải scene chiến đấu. Giữa trận, một điện thoại mất Wi-Fi trong 12 giây rồi chuyển sang mạng di động. Câu hỏi không chỉ là “kết nối mạng có lại chưa?”: người đó còn thuộc phòng không, slot trong trận có được giữ không, host còn tồn tại không, nhân vật và vật phẩm có được khôi phục chính xác không?

Một hệ multiplayer tốt cần tách **lobby**, **đường truyền mạng** và **phiên trận có thẩm quyền**. Lobby cho người chơi tìm nhau và thống nhất sẵn sàng; Relay/Transport tạo kết nối; host hoặc dedicated server giữ trạng thái gameplay đáng tin. **Kết nối lại** không đơn giản là gọi `StartClient()` lần thứ hai. Client thường phải được xác thực lại, nhận đúng phiên trận, đồng bộ snapshot mới và chỉ mở input khi server xác nhận.

Bài này mô tả kiến trúc áp dụng được cho **Netcode for GameObjects (NGO)** và dịch vụ **Unity Gaming Services (Authentication, Lobby, Relay)**, đồng thời trình bày một ví dụ C# **không phụ thuộc SDK mạng** để thử state machine trước khi nối backend thật. API cụ thể của Unity Services và NGO có thể thay đổi giữa các phiên bản package; vì vậy các đoạn tích hợp SDK được mô tả theo **trình tự hành động** và nêu rõ chỗ cần kiểm tra tài liệu của phiên bản dự án.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm của **Authentication**, **Lobby**, **Relay/Transport**, **Netcode** và **host/dedicated server**.
2. Thiết kế vòng đời **tạo lobby → tham gia → ready → khởi tạo trận → tải scene → đồng bộ → chơi → kết thúc**.
3. Tạo hợp đồng dữ liệu phòng: `LobbyId`, mã mời, host, giới hạn người, trạng thái ready, phiên trận và quyền gia nhập.
4. Tổ chức **state machine** để UI không cho thao tác sai lúc đang join, loading, reconnect hoặc leave.
5. Phân biệt **mất kết nối tạm**, **rời trận có chủ đích**, **bị kick/ban**, **host rời** và **trận đã kết thúc**.
6. Thiết kế phiên reconnect có **stable PlayerId**, thời gian giữ slot, token/credential được xác thực và server snapshot.
7. Giải thích vì sao `NetworkManager.LocalClientId`/`OwnerClientId` không phải định danh bền vững giữa các kết nối.
8. Viết controller async có cancellation, timeout, retry/backoff, chống callback cũ ghi đè trạng thái mới.
9. Lập ma trận kiểm thử hai đến bốn client với trễ, mất mạng, join race, host loss và timeout.
10. Biết những giới hạn của mô hình listen-server/Relay và khi nào cần dedicated server hoặc host migration được thiết kế riêng.

## 2. Năm thành phần cần phân biệt

| Thành phần | Trả lời câu hỏi gì? | Không nên dùng để làm gì? |
| --- | --- | --- |
| **Authentication** | “Người chơi này là ai?” | Không thay thế gameplay authorization, không cho client tự cấp quyền sở hữu vật phẩm. |
| **Lobby service** | “Phòng nào đang mở, ai tham gia, ai sẵn sàng?” | Không tự đồng bộ vị trí, sát thương, vật lý hay snapshot trận. |
| **Relay service** | “Các peer/host trao đổi gói tin qua đường nào?” | Không tự trở thành **authoritative game server** hay lưu lại trận sau khi host chết. |
| **Transport + NGO** | “Client kết nối, spawn NetworkObject, RPC và NetworkVariable ra sao?” | Không tự bảo đảm lobby code, game rules, lưu session hay reconnection hoàn chỉnh. |
| **Host/dedicated server** | “Ai có quyền quyết định kết quả, giữ roster và authoritative state?” | Không nên tin mù quáng giá trị do client gửi như HP, tiền thưởng, quyền sở hữu. |

Với **listen-server**, một người chơi đồng thời là **host và server**. Relay có thể giúp các client kết nối mà không cần mở port trực tiếp, nhưng nếu host ngắt hẳn, **trận thông thường không tự động chuyển sang host khác**. Dedicated server tách quá trình có thẩm quyền khỏi một thiết bị người chơi, thích hợp hơn khi yêu cầu tính liên tục cao.

### 2.1. Hai mã hay bị nhầm

- **Lobby code**: mã để **tìm/tham gia phòng**; khi được chấp nhận, người chơi trở thành thành viên lobby theo chính sách.
- **Relay join code**: thông tin để **kết nối tới relay allocation**; thuộc bước thiết lập transport cho một phiên mạng.

Không công bố Relay join code như một credential đủ để cấp quyền gameplay. Mã phòng dễ chia sẻ **không phải mật khẩu xác thực vĩnh viễn**. Bảo mật và quyền vào trận phải được kiểm tra ở server/backend.

### 2.2. Ai tạo cái gì?

Ví dụ trận **4 người, host + 3 client** dùng Unity Services:

```mermaid
sequenceDiagram
    participant H as Host
    participant L as Lobby service
    participant R as Relay service
    participant N as NGO/Transport
    participant C as Client
    H->>L: Tạo lobby (maxPlayers = 4)
    L-->>H: LobbyId + lobby code
    C->>L: Join lobby bằng code
    L-->>C: Lobby metadata + roster
    C->>L: Cập nhật Ready
    H->>L: Đọc đủ Ready và quyết định Start
    H->>R: Tạo relay allocation
    R-->>H: Allocation + relay join code
    H->>N: Cấu hình transport, StartHost
    H->>L: Công bố match/session metadata có kiểm soát
    C->>R: Join allocation theo join code
    C->>N: Cấu hình transport, StartClient
    N-->>H: Connection approval + xác thực
    H->>N: Load scene trận và đồng bộ
    N-->>C: Spawn/scene sync + authoritative snapshot
    C-->>H: Acknowledge đã sẵn sàng
```

Sơ đồ là **hợp đồng kiến trúc**, không phải thứ tự callback cố định của mọi bản NGO. Ví dụ server có thể bắt đầu nạp scene trước rồi chờ late join, hoặc cấp allocation ở giai đoạn host tạo phòng. Quan trọng là **không hiển thị “Đã vào trận” chỉ vì JoinLobbyAsync trả về thành công**.

## 3. Thiết kế dữ liệu phòng và phiên trận

### 3.1. Những ID cần có

| Thuộc tính | Ví dụ / phạm vi | Vòng đời |
| --- | --- | --- |
| `LobbyId` | ID do Lobby service cấp | Dùng khi thao tác lobby; không đồng nhất với mã mời. |
| `LobbyCode` | `AB12CD` | Dùng để mời/tìm phòng; có thể đổi hoặc hết hiệu lực. |
| `StablePlayerId` | ID từ dịch vụ xác thực đáng tin | Giữ ổn định qua lần kết nối mạng lại của cùng tài khoản. |
| `MatchId` | ID phiên gameplay duy nhất | Không được reuse vô ý cho một trận khác. |
| `SessionEpoch` | Thế hệ của phiên host/server | Giúp phát hiện endpoint/snapshot cũ khi phiên bị thay đổi. |
| `TransportClientId` | ID do transport/NGO cấp sau connect | Có thể khác hoàn toàn khi client reconnect. |
| `ResumeCredential` | Token/ticket ngắn hạn do server/backend phát | Bí mật, có thời hạn, ràng buộc đúng player và match. |
| `ServerTick` | Mốc snapshot authoritative | Dùng để phục hồi trạng thái theo tick/sequence. |

**Không dùng `TransportClientId` để tìm inventory/save/score sau reconnect.** Nếu client rớt mạng rồi kết nối lại, NGO có thể cấp **ClientId mới**; cần ánh xạ định danh tài khoản đã xác thực sang player slot và state của trận.

### 3.2. Trạng thái lobby

Dữ liệu phòng thường cần:

- `Mode`, `MapId`, `MaxPlayers`, số người hiện tại;
- `HostPlayerId` và `LobbyState` như Open, Starting, InMatch, Closed;
- mỗi thành viên có `Ready`, `CharacterSelection`, `Team` khi phù hợp;
- `MatchId` hoặc reference tới phiên trận khi đã khởi tạo;
- một **revision/version** hoặc cơ chế cập nhật có điều kiện để tránh hai lệnh Start cùng lúc.

Không lưu **resume token, mật khẩu hoặc thông tin xác thực** trong thuộc tính lobby nhìn thấy bởi các player khác. Khi công bố thông tin endpoint, xét phạm vi quyền đọc và chỉ chia sẻ những gì client được phép sử dụng. Backend phải xác minh quyền tham gia **trước** khi cho spawn nhân vật, không dựa duy nhất vào dữ liệu do client chọn.

### 3.3. Ready không đồng nghĩa với connected

Người chơi có thể `Ready=true` trong lobby nhưng:

- Relay allocation chưa tồn tại;
- chưa tải asset/scene gameplay;
- transport chưa kết nối;
- connection approval chưa thành công;
- chưa nhận server snapshot.

Hãy có **hai mốc rõ ràng**:

1. **Lobby Ready:** người chơi đã xác nhận cấu hình và muốn bắt đầu.
2. **Gameplay Ready:** player đã kết nối, scene/dependencies được đồng bộ và server xác nhận có thể nhận input.

**Chỉ mốc thứ hai mới cho phép UI hiển thị “Trong trận”**.

## 4. Vòng đời lobby → trận → kết nối lại

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> JoiningLobby: Nhập mã / tạo lobby
    JoiningLobby --> Lobby: Join hợp lệ
    JoiningLobby --> Error: Hết chỗ / mã sai / timeout
    Lobby --> WaitingForMatch: Ready & host Start
    WaitingForMatch --> Connecting: Có MatchGrant
    Connecting --> Syncing: Transport đã xác thực
    Syncing --> InMatch: Server snapshot + ack
    InMatch --> Reconnecting: Mất transport bất ngờ
    Reconnecting --> InMatch: Resume & snapshot xác thực
    Reconnecting --> Expired: Slot hết hạn / match kết thúc
    Reconnecting --> Error: Từ chối danh tính / quá retry
    Lobby --> Leaving: Rời có chủ đích
    InMatch --> Leaving: Rời có chủ đích
    Reconnecting --> Leaving: Người chơi thoát
    Leaving --> Idle: Cleanup local và best effort server
    InMatch --> Finished: Server xác nhận hết trận
    Finished --> Idle: Trở về menu
    Error --> Idle: Reset / chọn phòng khác
```

Một UI hợp lý chỉ hiển thị thao tác phù hợp trạng thái:

| Trạng thái | UI chính | Điều không được làm |
| --- | --- | --- |
| Idle | Tạo/nhập mã phòng | Không gọi StartClient khi chưa có session grant. |
| JoiningLobby | Đang tham gia, Cancel | Không gửi nhiều lệnh Join song song. |
| Lobby | Roster, Ready, Leave | Chưa spawn nhân vật chiến đấu. |
| WaitingForMatch | “Đang đợi host”, Cancel/Leave | Không đoán endpoint khi chưa có grant. |
| Connecting/Syncing | Loading, timeout, Leave | Chưa cho input gameplay hoặc thưởng điểm. |
| InMatch | HUD và gameplay | Không dùng dữ liệu lobby để thay kết quả server. |
| Reconnecting | Overlay mất kết nối, số lần thử, Quit | Không tạo thêm nhân vật mới hoặc gửi lệnh cũ không có ID. |
| Expired/Finished | Thông báo và Return | Không reconnect vô hạn vào phiên đã kết thúc. |

### 4.1. Ai được nhấn Start?

Trong mô hình host lobby, **chỉ host hoặc backend có thẩm quyền** được đưa lobby sang Starting. Server xác minh số thành viên, trạng thái Ready và luật trận; không tin client tự sửa `LobbyState = InMatch` rồi đòi được vào.

Cần xử lý **double-click Start** hoặc hai request đến gần nhau. Dùng bước chuyển trạng thái một chiều (Open → Starting) có kiểm soát version/cas, hoặc backend idempotent theo `MatchId`. Một trận không nên được tạo hai Relay allocations chỉ vì người dùng nhấn nút hai lần.

### 4.2. Heartbeat và roster cập nhật

Một số Lobby service cần **host gửi heartbeat** đều đặn để phòng còn active. Điều kiện timeout/interval/rate limit phụ thuộc phiên bản dịch vụ; dùng thông số từ SDK và tài liệu hiện hành thay vì hard-code một giá trị nhớ từ tutorial cũ.

Client nên nhận thay đổi roster/ready qua **events** nếu được hỗ trợ, nhưng phải có kế hoạch **resync/poll** khi event bị mất hoặc connection chuyển trạng thái. Khi poll, dùng giới hạn tần suất/backoff để không vượt rate limit.

Khi host dùng listen-server, ngắt kết nối hoặc app background kéo dài có thể ảnh hưởng cả heartbeat **và** host transport. Đây là hai liveness signal khác nhau; không suy “lobby còn active” đồng nghĩa “game server vẫn hoạt động”.

## 5. Thiết kế chính sách reconnect trước khi viết code

### 5.1. Từ disconnect tới resume

Giả sử chính sách trận là **giữ slot tối đa 45 giây** sau mất mạng (chỉ là tham số ví dụ do game tự thiết kế):

1. Server phát hiện connection mất/timeout.
2. Server đánh dấu player `TemporarilyDisconnected`, lưu **stable PlayerId, slot, state và tick**.
3. Client hiện overlay Reconnecting và bắt đầu retry có backoff.
4. Client xác thực tài khoản, lấy endpoint phiên còn hiệu lực và trình **resume credential** phù hợp.
5. Server xác minh **player đúng, match đúng, chưa hết hạn, không bị kick/ban**.
6. Server gán connection mới cho **slot cũ**, không tạo một inventory/score mới.
7. Server gửi snapshot/Delta theo tick và xác nhận player đã catch up.
8. Client chỉ bật input sau khi snapshot và các object quan trọng sẵn sàng.

Nếu quá 45 giây, slot có thể bị giải phóng theo policy. Client phải nhận trạng thái **Expired** và quay về lobby/menu; không có nghĩa “bấm Connect lại mãi thì sẽ vào được”.

### 5.2. Các loại rời cần xử lý khác nhau

| Nguyên nhân | Có nên tự reconnect? | Hành vi server |
| --- | --- | --- |
| Mất Wi-Fi tạm | Có, trong grace period | Giữ slot và authoritative state tạm thời. |
| App pause/background ngắn | Tùy policy nền tảng | Duy trì hoặc tạm ngắt; kiểm tra phiên khi resume. |
| Người chơi nhấn Leave | **Không** | Hủy quyền resume theo policy, dọn slot và subscription. |
| Bị kick/ban | **Không** | Từ chối resume, không giữ credential có hiệu lực. |
| Lobby hết hạn, match chưa bắt đầu | Không thể resume trận chưa tồn tại | Cho tìm/tạo lobby mới. |
| Match đã kết thúc | Không | Chuyển sang kết quả hoặc menu; không spawn lại. |
| Dedicated server đổi endpoint có điều phối | Có thể, nếu backend cấp grant mới | Định danh session/epoch và state cần được quản lý. |
| Host listen-server mất hẳn | **Không mặc định** | Cần host migration/checkpoint backend được thiết kế riêng. |

**Thành phần nào quyết định?** Server/backend có thẩm quyền. Client chỉ yêu cầu và trình bằng chứng; không được tự nói “tôi vẫn có 100 HP” hay “tôi sở hữu slot #2”.

### 5.3. Chiến lược retry

Ví dụ trong 45 giây grace period:

```text
Thử 1: ngay khi có mạng
Thử 2: sau khoảng 1 giây
Thử 3: sau khoảng 2 giây
Thử 4: sau khoảng 4 giây
Thử 5: sau khoảng 8 giây
Sau mỗi phản hồi: kiểm tra slot/match còn hợp lệ không.
```

Backoff tránh spam request khi server/service đang lỗi. Trong production, nên thêm **jitter nhỏ**, giới hạn tối đa, phân loại lỗi transient (timeout, mất mạng) và lỗi fatal (token sai, match ended, không còn slot). **Không retry vô hạn** một request không bao giờ được chấp nhận.

Đừng dùng mỗi `Task.Delay` của C# làm bảo đảm tổng reconnect dưới 45 giây: thời gian connect, load scene, sync snapshot cũng tốn thời gian. Backend phải có timeout theo từng bước và deadline tổng, còn server có quyền từ chối khi grace period hết.

## 6. Kiến trúc code: giao diện backend tách khỏi màn hình

Một flow controller **không nên gắn cứng** với một phiên bản Unity Lobby/Relay package. Chia thành:

```text
MatchFlowController (MonoBehaviour)
    ├── State/UI: Idle, Lobby, Connecting, Syncing, InMatch...
    ├── Cancellation, retry, timeout, stale callback guard
    └── IMatchBackend
        ├── JoinLobbyByCodeAsync
        ├── WaitForMatchGrantAsync
        ├── ConnectAndSynchronizeAsync
        ├── ResumeAndSynchronizeAsync
        └── LeaveAsync

UnityServicesMatchBackend (tích hợp riêng)
    ├── Authentication + Lobby/Events/heartbeat
    ├── Relay allocation/join code + UnityTransport
    ├── NGO NetworkManager + connection approval
    └── Snapshot/resume protocol trên host/server
```

Ưu điểm:

- Có thể chạy **mock backend** trong Editor để kiểm tra state transitions mà không tạo dịch vụ mạng thật.
- SDK upgrade chỉ cần sửa adapter.
- Lỗi lobby join không bị nhầm với lỗi transport hoặc scene sync.
- Async result đến muộn không được phép tự chuyển UI sang InMatch sau khi người dùng đã nhấn Leave.

## 7. Mã đầy đủ: MatchFlowController.cs

Đặt file `Assets/Scripts/Multiplayer/MatchFlowController.cs`. Code này dùng **UnityEngine + C# Tasks/CancellationToken**, không yêu cầu package UGS hoặc NGO để compile. **Nó không tự kết nối multiplayer**: `IMatchBackend` là hợp đồng phải được hiện thực bởi một adapter thật hoặc mock ở mục 8.

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public enum MatchPhase
{
    Idle,
    JoiningLobby,
    Lobby,
    WaitingForMatch,
    Connecting,
    Syncing,
    InMatch,
    Reconnecting,
    Leaving,
    Finished,
    Failed
}

public sealed class LobbyMembership
{
    public string LobbyId;
    public string PlayerId; // Identity do backend xác thực.
}

public sealed class MatchGrant
{
    public string MatchId;
    public int SessionEpoch;
    public string ResumeTicket; // Bí mật: không log/đưa vào lobby public.
}

public sealed class WorldAck
{
    public string MatchId;
    public string PlayerId;
    public int SessionEpoch;
    public long ServerTick;
    public bool Authorized;
}

public enum ResumeResultCode
{
    Success,
    TemporaryUnavailable,
    Expired,
    Rejected,
    MatchEnded
}

public sealed class ResumeOutcome
{
    public ResumeResultCode Code;
    public WorldAck Snapshot;
}

public interface IMatchBackend
{
    Task<LobbyMembership> JoinLobbyByCodeAsync(
        string lobbyCode, CancellationToken cancellation);

    Task<MatchGrant> WaitForMatchGrantAsync(
        LobbyMembership member, CancellationToken cancellation);

    // Task hoàn tất chỉ sau khi transport, quyền tham gia
    // và snapshot ban đầu được server xác nhận.
    Task<WorldAck> ConnectAndSynchronizeAsync(
        LobbyMembership member,
        MatchGrant grant,
        CancellationToken cancellation);

    // Có thể resolve endpoint mới, re-auth và nhận snapshot mới.
    Task<ResumeOutcome> ResumeAndSynchronizeAsync(
        LobbyMembership member,
        MatchGrant grant,
        CancellationToken cancellation);

    Task LeaveAsync(
        LobbyMembership member,
        CancellationToken cancellation);
}

public sealed class MatchFlowController : MonoBehaviour
{
    [SerializeField] private MonoBehaviour backendComponent;
    [SerializeField] private string lobbyCode = "ROOM42";
    [SerializeField, Range(1, 8)] private int maxRetry = 5;

    private IMatchBackend backend;
    private CancellationTokenSource lifetime;
    private CancellationTokenSource activeOperation;
    private int generation;
    private long lastConfirmedTick = -1;

    private LobbyMembership member;
    private MatchGrant grant;

    public MatchPhase Phase { get; private set; } = MatchPhase.Idle;

    private void Awake()
    {
        backend = backendComponent as IMatchBackend;
        lifetime = new CancellationTokenSource();

        if (backend == null)
        {
            Debug.LogError(
                "Backend component phải triển khai IMatchBackend.",
                this
            );
        }
    }

    private int BeginOperation(out CancellationToken token)
    {
        CancelCurrentOperation();
        activeOperation =
            CancellationTokenSource.CreateLinkedTokenSource(
                lifetime.Token
            );

        generation++;
        token = activeOperation.Token;
        return generation;
    }

    private void CancelCurrentOperation()
    {
        if (activeOperation == null)
            return;

        activeOperation.Cancel();
        activeOperation.Dispose();
        activeOperation = null;
    }

    private bool IsCurrent(int id, CancellationToken token)
    {
        return id == generation &&
            !token.IsCancellationRequested &&
            this != null;
    }

    private void SetPhase(MatchPhase next)
    {
        Phase = next;
        Debug.Log("Multiplayer phase: " + next, this);
    }

    private void Fail(int id, CancellationToken token, string reason)
    {
        if (!IsCurrent(id, token))
            return;

        SetPhase(MatchPhase.Failed);
        Debug.LogWarning("Match flow: " + reason, this);
    }

    public async void JoinLobbyButton()
    {
        if (backend == null || member != null ||
            (Phase != MatchPhase.Idle &&
             Phase != MatchPhase.Failed))
        {
            return;
        }

        int id = BeginOperation(out CancellationToken ct);
        SetPhase(MatchPhase.JoiningLobby);

        try
        {
            LobbyMembership entered =
                await backend.JoinLobbyByCodeAsync(
                    lobbyCode.Trim(), ct
                );

            // SDK có thể trả thành công sau khi người dùng
            // đã rời. Cố dọn membership đến muộn.
            if (!IsCurrent(id, ct))
            {
                await BestEffortLeaveAsync(entered);
                return;
            }

            if (entered == null ||
                string.IsNullOrEmpty(entered.LobbyId) ||
                string.IsNullOrEmpty(entered.PlayerId))
            {
                throw new InvalidOperationException(
                    "Lobby response không hợp lệ."
                );
            }

            member = entered;
            grant = null;
            lastConfirmedTick = -1;
            SetPhase(MatchPhase.Lobby);
        }
        catch (OperationCanceledException)
        {
            // Cancel hoặc object bị hủy: không tự cập nhật UI.
        }
        catch (Exception error)
        {
            // Không log token/credential từ SDK exception.
            Fail(id, ct, "Lobby join failed: "
                + error.GetType().Name);
        }
    }

    public async void EnterMatchButton()
    {
        if (backend == null ||
            member == null ||
            Phase != MatchPhase.Lobby)
        {
            return;
        }

        int id = BeginOperation(out CancellationToken ct);
        SetPhase(MatchPhase.WaitingForMatch);

        try
        {
            MatchGrant received =
                await backend.WaitForMatchGrantAsync(
                    member, ct
                );

            if (!IsCurrent(id, ct))
                return;

            if (received == null ||
                string.IsNullOrEmpty(received.MatchId) ||
                string.IsNullOrEmpty(received.ResumeTicket))
            {
                throw new InvalidOperationException(
                    "Match grant không hợp lệ."
                );
            }

            grant = received;
            SetPhase(MatchPhase.Connecting);

            WorldAck ack =
                await backend.ConnectAndSynchronizeAsync(
                    member, grant, ct
                );

            if (!IsCurrent(id, ct))
                return;

            SetPhase(MatchPhase.Syncing);

            if (!IsAuthorizedSnapshot(ack))
            {
                throw new InvalidOperationException(
                    "Server chưa xác nhận world snapshot."
                );
            }

            lastConfirmedTick = ack.ServerTick;
            SetPhase(MatchPhase.InMatch);
        }
        catch (OperationCanceledException)
        {
            // Bị hủy bởi Leave/Destroy.
        }
        catch (Exception error)
        {
            Fail(id, ct, "Enter match failed: "
                + error.GetType().Name);
        }
    }

    private bool IsAuthorizedSnapshot(WorldAck ack)
    {
        return ack != null &&
            ack.Authorized &&
            member != null &&
            grant != null &&
            ack.MatchId == grant.MatchId &&
            ack.PlayerId == member.PlayerId &&
            ack.SessionEpoch == grant.SessionEpoch &&
            ack.ServerTick >= 0;
    }

    // Gọi từ callback mất kết nối thật của transport/NGO.
    // Không gọi khi người chơi đã chọn Leave.
    public async void NotifyUnexpectedDisconnect()
    {
        if (backend == null ||
            member == null ||
            grant == null ||
            Phase != MatchPhase.InMatch)
        {
            return;
        }

        int id = BeginOperation(out CancellationToken ct);
        SetPhase(MatchPhase.Reconnecting);

        for (int attempt = 1; attempt <= maxRetry; attempt++)
        {
            if (!IsCurrent(id, ct))
                return;

            try
            {
                ResumeOutcome response =
                    await backend.ResumeAndSynchronizeAsync(
                        member, grant, ct
                    );

                if (!IsCurrent(id, ct))
                    return;

                if (response == null)
                {
                    throw new InvalidOperationException(
                        "Empty reconnect response."
                    );
                }

                if (response.Code == ResumeResultCode.Success)
                {
                    WorldAck ack = response.Snapshot;

                    if (!IsAuthorizedSnapshot(ack) ||
                        ack.ServerTick < lastConfirmedTick)
                    {
                        Fail(id, ct, "Resume snapshot invalid.");
                        return;
                    }

                    lastConfirmedTick = ack.ServerTick;
                    SetPhase(MatchPhase.InMatch);
                    return;
                }

                if (response.Code == ResumeResultCode.MatchEnded)
                {
                    SetPhase(MatchPhase.Finished);
                    return;
                }

                if (response.Code == ResumeResultCode.Expired ||
                    response.Code == ResumeResultCode.Rejected)
                {
                    Fail(id, ct,
                        "Reconnect bị từ chối/hết hạn.");
                    return;
                }

                // TemporaryUnavailable: retry nếu còn lượt.
            }
            catch (OperationCanceledException)
            {
                return;
            }
            catch (Exception error)
            {
                // Network/timeout có thể retry; backend thật
                // phải phân loại lỗi auth/fatal trước khi ném.
                Debug.LogWarning(
                    "Reconnect attempt " + attempt
                    + ": " + error.GetType().Name,
                    this
                );
            }

            if (attempt < maxRetry)
            {
                int delayMs = Math.Min(
                    8000, 1000 * (1 << (attempt - 1))
                );

                try
                {
                    await Task.Delay(delayMs, ct);
                }
                catch (OperationCanceledException)
                {
                    return;
                }
            }
        }

        Fail(id, ct, "Hết số lần reconnect cho phép.");
    }

    public async void LeaveButton()
    {
        if (backend == null || Phase == MatchPhase.Leaving)
            return;

        LobbyMembership previous = member;

        int id = BeginOperation(out CancellationToken ct);
        SetPhase(MatchPhase.Leaving);

        member = null;
        grant = null;
        lastConfirmedTick = -1;

        await BestEffortLeaveAsync(previous);

        if (IsCurrent(id, ct))
            SetPhase(MatchPhase.Idle);
    }

    private async Task BestEffortLeaveAsync(
        LobbyMembership oldMember)
    {
        if (backend == null || oldMember == null)
            return;

        using (var timeout = new CancellationTokenSource(
            TimeSpan.FromSeconds(8)))
        {
            try
            {
                await backend.LeaveAsync(
                    oldMember, timeout.Token
                );
            }
            catch (Exception error)
            {
                Debug.LogWarning(
                    "Cleanup chưa được xác nhận: "
                    + error.GetType().Name,
                    this
                );
            }
        }
    }

    private void OnDestroy()
    {
        generation++;
        CancelCurrentOperation();

        if (lifetime != null)
        {
            lifetime.Cancel();
            lifetime.Dispose();
            lifetime = null;
        }
    }
}
```

### 7.1. Vì sao `async void` xuất hiện?

Unity UI Button/UnityEvent thường gọi phương thức `void`. Trong code trên, `async void` chỉ nằm ở **ranh giới event**, mỗi handler bắt exception từ các `Task` đã await. Các lớp backend trả về `Task<T>` để có thể kiểm thử và truyền cancellation. **Không dùng `async void` cho các hàm nghiệp vụ lồng nhau** vì khó await và lỗi dễ bị bỏ sót.

### 7.2. Chống kết quả đến muộn

Một người nhấn Join, mạng chậm; sau đó nhấn Leave. Request Join có thể đã thành công ở Lobby service trước khi client biết. `generation + CancellationToken` ngăn callback Join cũ tự đưa UI trở lại Lobby. Nếu Join thực sự trả về membership sau khi đã hủy, ví dụ gọi **best-effort leave** để giảm nguy cơ ghost member.

**Giới hạn quan trọng:** hủy `CancellationToken` không buộc một SDK không hỗ trợ cancellation phải dừng network request. Trong adapter thật cần theo dõi **request ID/idempotency key**, xử lý kết quả muộn, có timeout và cleanup server-side. Không xem token cancellation trên client là một giao dịch rollback hoàn chỉnh.

Nếu đã vào Lobby nhưng bước Connect/Sync thất bại, `member` vẫn có thể còn đại diện cho membership cũ. Controller chặn Join phòng khác cho tới khi người chơi nhấn **Leave** để cố dọn phiên trước; backend thật còn phải có expiry/cleanup server-side cho trường hợp mất mạng hoàn toàn.

### 7.3. Snapshot mới là mốc được vào trận

`ConnectAndSynchronizeAsync` chỉ được hoàn tất sau khi:

1. Transport đã kết nối;
2. server chấp nhận player/credential;
3. scene và NetworkObjects quan trọng đủ sẵn sàng;
4. client có snapshot đúng MatchId/PlayerId/SessionEpoch.

Ví dụ đưa `Syncing` ngay sau khi adapter trả về ack để minh họa bước kiểm tra cuối. Với UI production, adapter nên cung cấp **hai event/mốc riêng** cho TransportConnected và SnapshotReady, rồi chỉ chuyển `InMatch` sau khi bước Syncing hoàn tất. Không dùng mỗi `NetworkManager.IsConnectedClient` làm tiêu chí toàn bộ gameplay đã ready.

### 7.4. Những phần phải bổ sung ở bản production

Code minh họa tập trung vào **state transition**. Trong dự án thật, adapter còn cần:

- timeout tổng thể cho join, grant, connect, scene load và mỗi lần resume;
- deadline server-side cho slot retention; ví dụ `45s`, không chỉ `maxRetry`;
- kiểm tra lỗi fatal/throttle và jitter trong backoff;
- quản lý các callback/event subscription NGO để không trigger reconnect sau intentional Leave;
- hủy/teardown transport ngay khi bị loại, và khi Join/Connect trả kết quả trễ;
- lưu thông tin resume trong **memory an toàn** theo chính sách xác thực, không log, không đặt vào lobby data public;
- phân biệt snapshot tick theo **session epoch** nếu có host migration/backend failover.

Đừng dùng demo state machine như hệ thống multiplayer đã chống gian lận; quyền authoritative và snapshot validation phải triển khai trên server/backend.

## 8. Mock backend để thử state machine không cần mạng

Tạo file `Assets/Scripts/Multiplayer/MockMatchBackend.cs`. Nó cho phép kiểm tra đường đi **Join → EnterMatch → giả lập mất mạng → Resume → Leave** ngay trong một scene Editor. Đây chỉ là **giả lập**, không gọi Unity Lobby, Relay hoặc NGO, không có xác thực thật và **không được phát hành như backend bảo mật**.

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class MockMatchBackend : MonoBehaviour, IMatchBackend
{
    [SerializeField] private bool forceMatchEnded;
    [SerializeField] private bool forceExpired;
    [SerializeField, Range(0, 5)]
    private int transientFailuresBeforeResume;

    public Task<LobbyMembership> JoinLobbyByCodeAsync(
        string code, CancellationToken cancellation)
    {
        cancellation.ThrowIfCancellationRequested();

        if (!string.Equals(
            code, "ROOM42",
            StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException("Invalid lobby code.");
        }

        return Task.FromResult(new LobbyMembership
        {
            LobbyId = "mock-lobby",
            PlayerId = "mock-stable-player"
        });
    }

    public async Task<MatchGrant> WaitForMatchGrantAsync(
        LobbyMembership member,
        CancellationToken cancellation)
    {
        await Task.Delay(200, cancellation);

        return new MatchGrant
        {
            MatchId = "mock-match-01",
            SessionEpoch = 1,
            ResumeTicket = "MOCK-ONLY-NOT-A-REAL-CREDENTIAL"
        };
    }

    public async Task<WorldAck> ConnectAndSynchronizeAsync(
        LobbyMembership member,
        MatchGrant grant,
        CancellationToken cancellation)
    {
        await Task.Delay(300, cancellation);

        return MakeAck(member, grant, 10);
    }

    public async Task<ResumeOutcome> ResumeAndSynchronizeAsync(
        LobbyMembership member,
        MatchGrant grant,
        CancellationToken cancellation)
    {
        await Task.Delay(300, cancellation);

        if (forceMatchEnded)
        {
            return new ResumeOutcome
            {
                Code = ResumeResultCode.MatchEnded
            };
        }

        if (forceExpired)
        {
            return new ResumeOutcome
            {
                Code = ResumeResultCode.Expired
            };
        }

        if (transientFailuresBeforeResume > 0)
        {
            transientFailuresBeforeResume--;
            return new ResumeOutcome
            {
                Code = ResumeResultCode.TemporaryUnavailable
            };
        }

        return new ResumeOutcome
        {
            Code = ResumeResultCode.Success,
            Snapshot = MakeAck(member, grant, 11)
        };
    }

    public Task LeaveAsync(
        LobbyMembership member,
        CancellationToken cancellation)
    {
        cancellation.ThrowIfCancellationRequested();
        return Task.CompletedTask;
    }

    private static WorldAck MakeAck(
        LobbyMembership member,
        MatchGrant grant,
        long tick)
    {
        return new WorldAck
        {
            MatchId = grant.MatchId,
            PlayerId = member.PlayerId,
            SessionEpoch = grant.SessionEpoch,
            ServerTick = tick,
            Authorized = true
        };
    }
}
```

### 8.1. Chạy demo trong Unity Editor

1. Tạo scene thử `MultiplayerFlowLab.unity` với GameObject `MatchServices`.
2. Thêm `MockMatchBackend` và `MatchFlowController` lên `MatchServices`.
3. Kéo component `MockMatchBackend` vào `Backend Component` của controller.
4. Để `Lobby Code = ROOM42` và `Max Retry = 5`.
5. Tạo Canvas với bốn nút: **Join**, **Enter Match**, **Simulate Disconnect**, **Leave**.
6. Nối Join → `MatchFlowController.JoinLobbyButton()`; Enter Match → `EnterMatchButton()`; Leave → `LeaveButton()`.
7. Để nút Simulate Disconnect gọi `NotifyUnexpectedDisconnect()` trực tiếp (chỉ dùng để thử, trong game thật callback transport gọi hàm này).
8. Play: Join → đợi Lobby; Enter → đợi InMatch; Simulate Disconnect → đợi Reconnecting → InMatch; Leave → Idle.

Đây là mô phỏng: **không có phòng thật, không có kết nối mạng và không có NetworkObject**. Mục tiêu là test UI/state/cancellation trước khi phụ thuộc mạng và quota dịch vụ.

### 8.2. Các thí nghiệm lỗi với mock

- Đổi code thành `WRONG` → Join phải Failed, không vào Lobby.
- Bật `Force Expired` trước khi Simulate Disconnect → Reconnect phải Failed, không tự trở lại InMatch.
- Bật `Force Match Ended` → chuyển Finished, không retry vô hạn.
- Đặt `Transient Failures Before Resume = 2` → thử backoff rồi vào lại InMatch.
- Ngay sau nhấn Join hoặc Enter, bấm Leave → trạng thái cuối phải Idle; callback cũ không được chuyển lại Lobby/InMatch.
- Khi Reconnecting, nhấn Leave → dừng retry và trả về Idle.

Khi thay bằng backend thật, cùng bộ test này sẽ cần thêm **hai đến bốn player**, host và dedicated server nếu có; mock không kiểm tra latency, quyền, snapshot hay network reliability thực tế.

## 9. Ghép Unity Lobby, Relay và NGO vào IMatchBackend

### 9.1. Phần adapter cần làm

| Backend method | Hành động khi dùng Unity Services/NGO |
| --- | --- |
| `JoinLobbyByCodeAsync` | Đảm bảo Authentication hợp lệ, gọi Lobby join bằng code, ghi membership và subscribe updates. |
| `WaitForMatchGrantAsync` | Quan sát trạng thái lobby, chờ host/server cấp match/session metadata; không trả về nếu trận chưa được khởi tạo. |
| `ConnectAndSynchronizeAsync` | Lấy Relay join info (hoặc endpoint dedicated), cấu hình `UnityTransport`, bắt đầu NGO client, chờ connection approval và scene/snapshot sync. |
| `ResumeAndSynchronizeAsync` | Kiểm tra match còn tồn tại; refresh endpoint/relay allocation nếu cần; re-auth, reconnect transport, ánh xạ stable player slot, nhận server snapshot mới. |
| `LeaveAsync` | Ngắt NGO/transport có chủ đích, hủy subscription/heartbeat theo vai trò, rời lobby, dọn state local. |

**Không giả định “join Lobby thành công” tạo relay allocation hoặc tự gọi `NetworkManager.StartClient()`.** Những bước này do flow adapter phối hợp. Nếu host đã đóng, Relay join code cũ không làm server hồi sinh.

### 9.2. Trình tự UGS ở mức API

Tên các API phổ biến trong workflow UGS gồm `UnityServices.InitializeAsync`, `AuthenticationService.Instance.SignInAnonymouslyAsync`, `LobbyService.Instance.CreateLobbyAsync` / `JoinLobbyByCodeAsync`, `RelayService.Instance.CreateAllocationAsync` / `GetJoinCodeAsync` / `JoinAllocationAsync`. NGO thường sử dụng `NetworkManager`, `UnityTransport` và các callback kết nối/scene tương ứng.

**Các dòng sau là pseudocode**, không phải một file hoàn chỉnh có thể chép vào Unity để build, vì tùy SDK version và transport constructor:

```text
Host:
  Initialize Unity Services; bảo đảm authenticated identity.
  LobbyService.CreateLobbyAsync(maxPlayers=4, visibility=private).
  Gửi heartbeat/duy trì lobby theo policy SDK.
  Khi đủ Ready và host chọn Start:
    RelayService.CreateAllocationAsync(maxRemotePlayers=3).
    RelayService.GetJoinCodeAsync(allocationId).
    Cấu hình UnityTransport bằng RelayServerData tương ứng.
    NetworkManager.StartHost().
    Công bố matchId/endpoint metadata có quyền đọc phù hợp.
    Chạy server connection approval, scene sync và snapshot.

Client:
  Initialize Services; xác thực account.
  LobbyService.JoinLobbyByCodeAsync(lobbyCode).
  Chờ lobby/grant báo trận có thể kết nối.
  RelayService.JoinAllocationAsync(relayJoinCode).
  Cấu hình UnityTransport cho kết nối Relay.
  NetworkManager.StartClient().
  Chờ server approval + scene/world snapshot.
  Chỉ khi server ack mới mở input.

Reconnect:
  Không lấy lại ClientId cũ làm danh tính.
  Xác minh account/session + resume ticket còn hạn.
  Resolve endpoint hiện hành; StartClient theo lifecycle mới.
  Server map StablePlayerId sang slot/state cũ.
  Apply authoritative snapshot và acknowledge.
```

**Vấn đề phiên bản:** cấu hình Relay/UnityTransport, luồng Unity Services Sessions, NGO scene events và callback có thể khác giữa các package. Kiểm tra **package versions trong dự án**, code samples chính thức tương ứng và chọn một stack thống nhất. Đừng trộn method từ bài viết NGO đời cũ với package mới mà chưa kiểm chứng.

### 9.3. Host phải dọn lobby và heartbeat

Nếu host rời lobby mà heartbeat timer vẫn chạy, bạn có thể tạo subscription/task rò rỉ hoặc spam service. Khi host bắt đầu một trận, cần quyết định **lobby có tiếp tục tồn tại để reconnect hay không**, hoặc server dùng một session directory riêng cho resume.

Nếu chỉ đóng lobby lúc trận bắt đầu, các client mất mạng **không còn tìm endpoint qua lobby** trừ khi backend có một cơ chế tra cứu match khác. Vì vậy flow reconnect cần được thiết kế ngay từ lúc tạo trận, không thêm `StartClient()` ở cuối dự án rồi hy vọng đủ.

## 10. Server authority và khôi phục đúng nhân vật

### 10.1. Quy trình server khi một client rớt mạng

Một bản ghi slot có thể ở dạng khái niệm:

```text
MatchId          = "match-742"
StablePlayerId   = "player-18"
Slot             = 2
SessionEpoch     = 4
LastServerTick   = 12680
ReconnectUntil   = serverClock + 45 seconds
State            = TemporarilyDisconnected
Health           = 73
Inventory        = [item_a, item_b]
Score            = 140
CurrentClientId  = disconnected / unset
```

**Dữ liệu trên chỉ là ví dụ**, không dùng slot record client gửi lên để xác nhận HP/Inventory. Server giữ source of truth cho gameplay. Khi client reconnect, backend xác thực account/resume token, kiểm tra match/epoch/deadline rồi **gắn client mới** vào slot 2.

### 10.2. Không spawn nhân vật thứ hai

Nếu mỗi lần `OnClientConnectedCallback` bạn lại `SpawnAsPlayerObject` mà không kiểm tra stable identity, người chơi reconnect có thể nhận **hai nhân vật, hai inventory hoặc hai lượt thưởng**.

Server phải có chính sách:

- Nếu slot chưa tồn tại: tạo player state mới theo luật join;
- nếu slot tạm mất kết nối và resume hợp lệ: rebind ownership/kết nối mới theo API NGO được hỗ trợ, **không khởi tạo gameplay state từ đầu**;
- nếu slot đã bị chiếm hoặc token hết hạn: từ chối;
- nếu trận đã kết thúc: trả về results, không spawn mới.

Trong NGO, việc **giữ hay despawn PlayerObject khi client disconnect** phụ thuộc cách game quản lý NetworkObjects và callback; không mặc định object tự sống qua disconnect. Có thể giữ **authoritative player state tách khỏi NetworkObject** rồi tạo/bind lại representation khi reconnect.

### 10.3. Đồng bộ snapshot và tránh thao tác lặp

Ví dụ trước khi mất mạng, client gửi lệnh `UsePotion(actionId=981)`, server xử lý nhưng xác nhận bị mất. Client reconnect rồi gửi lại cùng action. Nếu server không có **idempotency key/sequence**, potion có thể bị trừ hai lần.

Thiết kế an toàn:

1. Input/command có ID hoặc sequence trong phiên được server quản lý.
2. Server xử lý một command hợp lệ **một lần** và lưu kết quả cần thiết theo policy.
3. Khi resume, client nhận authoritative state và mốc **last processed command**.
4. Client không tự phát lại mọi lệnh cũ; chỉ reconcile những lệnh còn chưa biết kết quả theo protocol.
5. Phần thưởng, giao dịch, currency có quy tắc idempotency và lưu trữ bền vững hơn nếu cần.

**Không tin snapshot từ client**. Client có thể dùng prediction/interpolation để hình ảnh mượt, nhưng kết quả cuối về HP, score, loot và quyền chuyển trận do server quyết định.

### 10.4. Ngắt mạng lúc scene loading

Đây là case dễ bỏ sót: client mất mạng sau khi Relay đã connect nhưng trước khi gameplay scene load xong.

- Phải dọn connection attempt cũ và callback một cách nhất quán.
- Khi resume, không thể coi scene đã sẵn chỉ vì trước đó có `OnClientConnectedCallback`.
- Đánh giá scene version, network object spawn và world snapshot mới trước khi mở input.
- Nếu server đã tiến sang map/match epoch mới, grant cũ phải bị từ chối hoặc được refresh có kiểm soát.

## 11. Host migration, late join và giới hạn hệ thống

### 11.1. Listen-server không có host migration mặc định

Với NGO listen-server + Relay, nếu host thật sự mất mạng quá lâu hoặc tắt app, **authoritative state của host có thể biến mất**. Lobby có thể chuyển quyền host hoặc có event báo host mất, nhưng điều đó **không tự di chuyển NetworkManager, NetworkObjects, physics và trận gameplay** sang máy khác.

Nếu sản phẩm yêu cầu host migration:

1. Cần checkpoint state có thể phục hồi bởi host mới hoặc backend;
2. cơ chế chọn host mới và **session epoch** tăng rõ ràng;
3. cấp Relay allocation mới, phân phối endpoint theo quyền;
4. xác thực lại player và sync toàn bộ world;
5. xử lý in-flight RPC, tick, inventory/score và chống double-authority.

Nếu chưa thiết kế đủ các bước, hành vi đúng khi host mất là **thông báo trận không thể tiếp tục** thay vì hứa “đang reconnect” vô hạn.

### 11.2. Dedicated server và late join

Dedicated server thường phù hợp hơn cho game cần:

- quyền authoritative độc lập thiết bị người chơi;
- giữ trận tiếp tục khi một client disconnect;
- quản lý slot/reconnect trong trận lâu;
- kiểm soát anti-cheat và matchmaking ở quy mô lớn.

Nhưng dedicated server tăng chi phí vận hành và cần session orchestration. **Late join** (người đến sau khi trận bắt đầu) là một policy riêng: trận đấu có cho vào không, spawn ở vị trí nào, đồng bộ map/snapshot thế nào? Đừng coi late join giống reconnect; reconnect trở lại **slot đã có**, còn late join tạo **quyền tham gia mới**.

## 12. Ma trận kiểm thử end-to-end

Tối thiểu thử **1 host + 2 client**, sau đó mở rộng lên số người tối đa. Dùng một máy Editor và nhiều player build khi thuận tiện, nhưng kiểm tra thêm **thiết bị thật** để có latency, app background và chuyển mạng thực.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **L1** | Host tạo lobby 4 người | Có LobbyId/code; host là chủ phòng hợp lệ. |
| **L2** | Client nhập mã sai | Join bị từ chối, không spawn nhân vật. |
| **L3** | Lobby đủ bốn người, client thứ năm join | Trả room full; không vượt capacity. |
| **L4** | Hai người đổi Ready nhanh | Roster/ready cuối được đồng bộ đúng, không lặp Start. |
| **L5** | Host bấm Start hai lần | Chỉ một MatchId/phiên được tạo, không tạo hai trận. |
| **L6** | Client rời khi Join đang chờ | Callback đến muộn không chuyển lại Lobby; cleanup membership nếu request đã thành công. |
| **M1** | Lobby join xong nhưng Relay chưa có | UI ở Lobby/Waiting; không thông báo InMatch. |
| **M2** | Relay connect thành công, scene chưa load | Vẫn ở Connecting/Syncing; input chưa mở. |
| **M3** | Server từ chối approval | Không spawn PlayerObject, báo lỗi phù hợp. |
| **M4** | Server snapshot đã xác nhận | Chỉ lúc này vào InMatch và mở điều khiển. |
| **R1** | Client mất Wi-Fi 8 giây | Trong grace period resume đúng slot, HP/inventory/score không reset. |
| **R2** | Client mất mạng quá 45 giây theo policy ví dụ | Server báo Expired, không resume vào slot cũ. |
| **R3** | Retry gặp timeout hai lần rồi thành công | Có backoff, không tạo nhiều connections/song song. |
| **R4** | Người chơi bấm Leave trong khi retry | Dừng retry; không tự vào lại trận. |
| **R5** | Client mất mạng lúc loading scene | Dọn attempt cũ, sync scene/snapshot mới trước khi vào trận. |
| **R6** | Đổi transport ClientId khi resume | Server dùng StablePlayerId và rebind slot, không nhân đôi nhân vật. |
| **R7** | Resume ticket không hợp lệ/bị thu hồi | Server từ chối ngay, không retry mãi và không log ticket. |
| **R8** | Match đã kết thúc | Client nhận Finished, không spawn lại gameplay. |
| **R9** | Host listen-server tắt hẳn | Không hứa resume nếu không có host migration/dedicated authority. |
| **S1** | Command UsePotion đã xử lý nhưng ack mất | Server không áp dụng hai lần khi client gửi lại actionId. |
| **S2** | Client gửi HP/Score giả | Server giữ authoritative state, bỏ request không hợp lệ. |
| **P1** | App Android/iOS vào background rồi resume | Phân loại đúng connection, timeout và deadline theo platform. |
| **P2** | Mạng latency cao/packet loss | UI phản hồi đúng timeout; không treo Connecting mãi. |

### 12.1. Cách mô phỏng sự cố mạng

- Bắt đầu với mock để test **state machine** và race callback.
- Chạy build thật, bật/tắt Wi-Fi hoặc chuyển sang mạng di động; không dựa duy nhất vào giả lập network latency.
- Dùng **Unity Multiplayer Tools/Network Simulator** hoặc công cụ nền tảng **khi phiên bản và transport hỗ trợ** để thêm latency/loss có kiểm soát.
- Thử host và client riêng rẽ; rớt **host** khác hoàn toàn rớt **client**.
- Log mốc thời gian, `MatchId`, trạng thái, số retry và **mã lỗi không nhạy cảm**; không log token, secret hoặc toàn bộ payload xác thực.

### 12.2. Bộ số đo cần có

| Chỉ số | Định nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Lobby join latency p50/p95** | Bấm Join → membership được xác nhận. | Cho biết trải nghiệm vào phòng. |
| **Match enter latency** | Host Start → server snapshot/scene ready. | Không nhầm với JoinLobby thành công. |
| **Reconnect time** | Mất kết nối → world sync và input phục hồi. | So với grace period và timeout UI. |
| **Resume success rate** | Số lần thành công / số lần đủ điều kiện theo policy. | Phát hiện retry kém hoặc server mất state. |
| **Duplicate spawn count** | Số PlayerObjects dư sau nhiều reconnect. | Phải bằng 0. |
| **Network bytes/s / RTT / packet loss** | Theo transport/network profiler. | Kiểm tra tải mạng và điều kiện bất lợi. |
| **CPU/GC spike khi reconnect** | Khởi tạo transport, asset, scene và object. | Resume đúng chưa đủ nếu vẫn giật dài. |

Không báo “reconnect thành công 100%” từ mock backend: nó không mô phỏng host crash, token validation, NAT, mobile background hay trạng thái server thật.

## 13. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách chẩn đoán |
| --- | --- | --- |
| Join Lobby được nhưng client không thấy host | Lobby không tự tạo Relay/NGO session. | Xem allocation, transport config, StartHost/StartClient. |
| Dùng Lobby code làm Relay join code | Hai loại mã khác vai trò. | Tách dữ liệu LobbyId, LobbyCode, RelayJoinCode. |
| Bấm Join nhiều lần tạo nhiều request | Thiếu state guard/idempotency/cancellation. | Disable nút khi Joining, có generation guard. |
| UI báo vào trận khi NetworkManager vừa connect | Chưa hoàn tất scene/snapshot. | Chờ server ack và gameplay readiness. |
| Client reconnect thành nhân vật mới | Dùng ClientId làm PlayerId hoặc spawn mỗi OnConnected. | Dùng stable identity + slot rebind. |
| Kết nối lại giữ transport nhưng mất inventory | Authoritative state buộc vào NetworkObject tạm. | Tách player state khỏi connection representation. |
| Host mất thì mọi client đợi vô hạn | Relay không migrate authoritative host. | Báo host loss rõ; xây migration hoặc dedicated server. |
| Bị kick vẫn tự join lại | Client retry mọi disconnect không phân loại reason. | Fatal reason/token revoked không retry. |
| Lobby còn nhưng match endpoint chết | Heartbeat lobby không chứng minh server alive. | Server/session health check độc lập. |
| Trận kết thúc nhưng client vẫn reconnect | Không có MatchEnded/epoch handling. | Server trả trạng thái kết thúc, client chuyển Results. |
| Scene loading lâu rồi báo trùng spawn | Attempt cũ hoàn thành sau attempt mới. | Hủy/teardown cũ, generation guard và idempotent spawn. |
| Join thành công sau khi bấm Leave | SDK không hủy request từ server. | Xử lý late success bằng best-effort leave. |
| Mất mạng vài giây nhưng resume bị từ chối | Grace deadline quá ngắn, ticket hết hạn, clock/policy sai. | Đọc deadline server-side, phân biệt expired vs transient. |
| Thay Wi-Fi làm ClientId đổi | ID transport là tạm thời. | StablePlayerId và authenticated reconnect. |
| Client gửi lệnh potion hai lần | Không có actionId/ack reconciliation. | Deduplicate commands server-side. |
| Console có token/Relay secret | Log toàn bộ SDK response/exception. | Redact logs, lưu credential an toàn, rotate khi cần. |
| Poll lobby quá thường xuyên | Rate limit/throttling. | Subscribe events khi hỗ trợ, polling backoff. |
| Reconnect rất chậm dù server nhận | Scene/assets/shader/NetworkObjects load lại lớn. | Profile loading và sync, cache hợp lệ, hạn chế reset scene. |

## 14. Bài tập tự luyện

### Bài 1 — Tách đúng ba lớp

Một client nhập lobby code hợp lệ và `JoinLobbyByCodeAsync` thành công nhưng `NetworkManager.IsConnectedClient = false`. Có phải hệ thống đã bị lỗi không? Nêu **ba bước** cần xảy ra trước khi gameplay mở input.

### Bài 2 — Grace period

Server giữ slot **45 giây**. Client mất mạng ở giây 100, gửi yêu cầu resume ở giây 112 và được xác thực, snapshot xong ở giây 118. Trường hợp thứ hai yêu cầu resume ở giây 151. Theo policy đơn giản xét deadline server, trường hợp nào còn quyền vào lại? Vì sao UI retry không có quyền tự kéo dài deadline?

### Bài 3 — Identity và duplicate player

Player có `StablePlayerId = U15`, trước mất mạng transport `ClientId = 7`. Khi reconnect, NGO cấp `ClientId = 22`. Server hiện đang dùng dictionary keyed by ClientId chứa HP, inventory và score. Hãy nêu bug tiềm ẩn và thiết kế khóa dữ liệu phù hợp.

### Bài 4 — Host rời và Relay

Một trận listen-server dùng Relay. Host tắt ứng dụng, lobby service tự chuyển role host sang thành viên B. Liệu network game có tự động tiếp tục trên B không? Những thành phần nào phải được triển khai nếu yêu cầu host migration thực sự?

### Bài 5 — Retry và stale callback

Client nhấn Join rồi 2 giây sau nhấn Leave. Request Join hoàn tất ở giây thứ 4. UI lập tức hiển thị Lobby dù người dùng đã rời. Cần sửa state flow như thế nào? Tại sao chỉ gọi `CancellationTokenSource.Cancel` vẫn chưa đủ nếu SDK không hỗ trợ hủy request server?

### Gợi ý tự đối chiếu

**Bài 1:** Chưa chắc có lỗi: Lobby là tầng tìm/organize, không tự kết nối gameplay. Cần nhận match grant/Relay endpoint, transport connect và server approval, tải scene + snapshot authoritative được xác nhận; chỉ sau đó mở input.

**Bài 2:** Mất ở giây 100, deadline ví dụ là **145**. Resume ở 112 hợp lệ nếu các điều kiện auth/match khác đúng, snapshot ở 118 trong hạn. Yêu cầu ở **151** đã quá deadline, phải báo Expired. Server quyết định hạn; client không sửa được thời gian giữ slot bằng retry.

**Bài 3:** Sau reconnect, ClientId 22 có thể bị coi là player mới, gây reset state hoặc spawn trùng. Lưu authoritative state keyed by **StablePlayerId + MatchId**, ánh xạ ClientId hiện tại sang slot sau auth; rebind ownership theo API NGO và chỉ tạo representation mới khi cần.

**Bài 4:** **Không**. Chuyển host role của Lobby khác với di chuyển server NGO và authoritative world. Cần checkpoint/state transfer, chọn host mới, cấp relay allocation/endpoint mới, epoch, re-auth, scene/snapshot sync và chống double-authority; hoặc dùng dedicated server.

**Bài 5:** Mỗi operation có generation/request ID; khi Leave, vô hiệu operation cũ, đóng transport và cố rời membership nếu Join trả success đến muộn. Cancel token chỉ hủy tác vụ **nếu SDK hỗ trợ**; server có thể đã tạo membership, nên vẫn cần cleanup và TTL/policy backend.

## 15. Checklist trước khi phát hành

- [ ] Đã phân biệt Authentication, Lobby, Relay, Transport/NGO và server authority.
- [ ] Có trạng thái UI rõ từ Idle → Lobby → Waiting → Connecting → Syncing → InMatch.
- [ ] Join Lobby không bị coi là kết nối gameplay thành công.
- [ ] Host Start được kiểm tra quyền và idempotency, không tạo hai trận khi double-click.
- [ ] Lobby ready/roster có event/polling và xử lý stale data/rate limit.
- [ ] Đã xác định lobby có sống xuyên trận hay backend nào lưu MatchId/endpoint cho reconnect.
- [ ] Có StablePlayerId đáng tin từ authentication; không lưu game state keyed theo ClientId tạm.
- [ ] Credential resume được phát/xác minh bởi server, có deadline và phạm vi đúng match/player; không log hoặc public trong lobby.
- [ ] Disconnect có phân loại intentional Leave, transient, kick/ban, expired, match ended và host loss.
- [ ] Retry có giới hạn, backoff, timeout/deadline và cancellation; callback cũ không ghi đè state mới.
- [ ] Server giữ slot/state theo grace period; reconnect đúng slot, không trùng player/inventory/score.
- [ ] Sau reconnect, client nhận snapshot authoritative và mốc command/tick trước khi gửi input.
- [ ] Gameplay commands quan trọng có idempotency/sequence, không thưởng hoặc trừ item hai lần khi mất ACK.
- [ ] Có giải pháp rõ cho host mất: kết thúc trận an toàn, host migration được thiết kế, hoặc dedicated server.
- [ ] Đã test mã sai, phòng đầy, Start trùng, mạng rớt, resume trễ, reconnect khi đang load, đổi Wi-Fi và app background.
- [ ] Đã chạy **ít nhất hai client thật** ngoài mock và kiểm tra cùng Unity/NGO/UGS package versions.
- [ ] Có log trạng thái, mã lỗi, RTT, join/reconnect latency, snapshot tick; log không chứa bí mật.
- [ ] Đã đo CPU/GC/Loading khi reconnect và xác minh gameplay vẫn đúng sau nhiều lần rớt mạng.
- [ ] Quy trình Leave/OnDestroy dọn transport, lobby subscriptions, heartbeat, scene/state theo ownership.

**Kết luận:** thiết kế **lobby, tham gia trận và kết nối lại** là bài toán vòng đời và quyền sở hữu trạng thái, không chỉ vài lời gọi `JoinLobbyAsync`/`StartClient`. Khi tách tầng tổ chức phòng khỏi đường truyền và server authority, dùng state machine chống request đến muộn, đặt hạn giữ slot và đồng bộ snapshot theo stable identity, hệ multiplayer của GAME_UNITY có thể xử lý mất mạng có kiểm soát mà không tạo người chơi trùng hoặc làm sai kết quả trận.
