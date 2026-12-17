# Tạo sảnh chờ hai người bằng Multiplayer Services SDK và hiển thị mã tham gia phiên trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình C# với `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi thêm tính năng chơi cùng bạn bè, một bước nhỏ nhưng quyết định trải nghiệm là **tạo sảnh chờ, hiển thị mã tham gia và đưa đúng hai người vào cùng một phiên**.

Bài thuộc chương **Phiên chơi với Netcode**. Ta xây một phòng chờ cho **một người tạo phòng (host) và một người tham gia (guest)** bằng **Unity Multiplayer Services SDK (Sessions)**, với đường kết nối **Relay** trong cấu hình hỗ trợ. Bài sử dụng Unity Authentication để có danh tính dịch vụ cho từng client, nhưng **đăng nhập ẩn danh không tương đương xác thực tài khoản lâu dài**.

Mục tiêu sau bài học:

1. Phân biệt **session**, mã tham gia, Lobby, Relay, transport, host và Netcode for GameObjects (NGO).
2. Chuẩn bị Unity project, liên kết Unity Gaming Services (UGS), cài các package cần thiết và chọn môi trường dịch vụ.
3. Thiết kế màn hình tạo phòng/tham gia phòng/rời phòng dành cho **tối đa hai người**.
4. Gọi `UnityServices.InitializeAsync()`, đăng nhập qua Unity Authentication và dùng `MultiplayerService.Instance.CreateSessionAsync()`.
5. Đọc `ISession.Code` để hiển thị mã mời; dùng `JoinSessionByCodeAsync()` để tham gia.
6. Quản lý trạng thái UI, nút bấm, lỗi, thao tác bất đồng bộ và vòng đời phiên.
7. Phân biệt **membership 2/2** với **kết nối gameplay thực sự sẵn sàng**.
8. Kiểm thử hai process/hai thiết bị, mạng chậm, host rời, nhập mã sai và phiên hết hạn.
9. Biết cách xử lý mã tham gia, log, quota và các thông tin kết nối một cách thận trọng.
10. Tự tính tỷ lệ người vào phòng thành công, số người tham gia và các chỉ số vận hành cơ bản.

**Lưu ý phiên bản:** Các đoạn C# minh họa workflow **Multiplayer Services Sessions** có `Unity.Services.Multiplayer`, `SessionOptions`, `ISession` và `WithRelayNetwork()`. API, cách wiring network handler, cài đặt Relay và giao diện Dashboard có thể thay đổi theo **Unity Editor, Multiplayer Services SDK, Unity Transport và Netcode package versions**. Khi áp dụng, đối chiếu chữ ký và hướng dẫn tích hợp của **phiên bản đang cài**, không trộn API Sessions mới với API Lobby/Relay cũ chỉ vì tên gần giống nhau.

## 1. Ta đang xây gì?

Sảnh chờ là màn hình nơi một người tạo phiên, lấy mã mời, chuyển mã đó cho bạn và đợi người thứ hai tham gia.

```text
THIẾT BỊ A: HOST                        THIẾT BỊ B: GUEST
──────────────────                      ───────────────────
[ Tạo phòng ]                           [ Nhập mã: ______ ]
       │                                [ Tham gia phòng ]
       ▼                                        │
Đăng nhập dịch vụ                                │
CreateSessionAsync(MaxPlayers=2)                │
       │                                        │
       ▼                                        ▼
Session code = "AB12CD"  ── mã mời ──> JoinSessionByCodeAsync
Người chơi: 1/2                          Đang tham gia...
       │                                        │
       └──────── session membership ───────────┘
                          │
                          ▼
                  HOST: Người chơi 2/2
                  GUEST: Đã vào phiên
                          │
                          ▼
               Kiểm tra network readiness
                          │
                          ▼
                 Chuyển sang gameplay
```

Mã `AB12CD` là **ví dụ giả định**, không phải mã thật được SDK trả về hoặc cam kết độ dài/định dạng cố định.

**Định nghĩa phạm vi bài:**

- Một phiên có **tối đa 2 thành viên**, gồm người tạo và người tham gia.
- Hai client dùng **cùng project UGS và environment thích hợp**.
- Dùng **Sessions API** để tạo/tham gia phiên và quản lý metadata/membership.
- Cấu hình **Relay-backed network** để hỗ trợ đường truyền khi phù hợp với transport và thiết bị.
- **Chưa** xây game logic multiplayer, đồng bộ player prefab, ready check đầy đủ hoặc host migration.

Một UI hiện “2/2” chứng minh **hai thành viên đã được dịch vụ ghi nhận theo trạng thái mà client biết**, chứ **không tự chứng minh** rằng cả hai đã spawn cùng scene, nhận input và xử lý RPC đúng.

## 2. Các lớp dịch vụ không được đánh đồng

| Thành phần | Trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| **Unity Gaming Services (UGS)** | Nhóm dịch vụ cloud và quản lý cấu hình dự án | Gameplay chạy đúng trên mọi máy |
| **Unity Authentication** | Xác thực danh tính dịch vụ của client | Người chơi có tài khoản được khôi phục lâu dài khi chỉ đăng nhập ẩn danh |
| **Multiplayer Services SDK – Sessions** | Tạo, tìm/tham gia, quản lý phiên, danh sách thành viên và mã mời theo workflow hỗ trợ | Quy tắc chiến thắng, inventory, combat hoặc UI hoàn chỉnh |
| **Lobby service** | Metadata, tìm và quản lý phòng trong các workflow liên quan | Truyền gameplay packets theo thời gian thực |
| **Relay service** | Hỗ trợ trung chuyển lưu lượng giữa các endpoint trong topology phù hợp | Trở thành dedicated game authority |
| **Unity Transport** | Tầng truyền dữ liệu mạng cho integration được hỗ trợ | Tự đồng bộ GameObject |
| **Netcode for GameObjects (NGO)** | NetworkObjects, RPC, variables, spawn và logic role khi được cấu hình | Authentication/authorization và gameplay validation tự động |
| **UI (uGUI/TMP)** | Tạo nút, nhập mã, hiển thị trạng thái | Cấu hình network service/transport |

Sessions có thể **điều phối một số lớp trên** trong cùng API. Vì vậy, đối với bài sử dụng **Multiplayer Services Sessions**, không cần tự gọi một chuỗi các API **LobbyService.CreateLobbyAsync + RelayService.CreateAllocationAsync + manual join code + NetworkManager.StartHost** nếu Sessions integration đã phụ trách những bước tương ứng.

Ngược lại, chỉ gọi `CreateSessionAsync()` trong một project chưa cài và cấu hình network handler phù hợp **không thể được coi là đã kiểm thử gameplay networking**.

### Phân biệt hai loại “mã”

- **Session code / join code** là mã được chia sẻ để **tìm và tham gia phiên**, xuất phát từ dịch vụ theo workflow đang dùng.
- **Relay join code** là dữ liệu kết nối tới Relay allocation theo API Relay trực tiếp. Hai loại mã có thể khác nhau và có vòng đời riêng.

**Không thay `ISession.Code` bằng mã Relay trực tiếp** khi gọi `JoinSessionByCodeAsync()` trừ khi tài liệu phiên bản xác nhận rõ cơ chế ánh xạ. Bài này dùng **mã phiên của Multiplayer Services SDK** xuyên suốt.

## 3. Chuẩn bị dự án Unity và UGS

Trước khi viết mã, khóa một bộ phiên bản để hai máy dùng cùng protocol.

### Bước 1 — Project và môi trường dịch vụ

1. Tạo project Unity hoặc nhánh làm việc riêng cho bài lab; tạo scene `TwoPlayerLobbyLab`.
2. Đảm bảo Unity Editor có quyền dùng Unity Gaming Services và project đã được liên kết đúng với **Cloud Project ID**.
3. Đăng nhập với tài khoản có quyền cấu hình project; chọn **environment** phát triển/thử nghiệm thích hợp.
4. Kiểm tra dịch vụ được dùng đã được bật/cấu hình theo quy trình và chính sách của UGS tại thời điểm triển khai.
5. Kiểm tra quota, pricing, số region và các điều kiện sử dụng hiện hành cho Sessions/Relay/Authentication.
6. Không copy credentials của một project production vào sample hoặc log.

### Bước 2 — Packages

Tùy phiên bản Unity và SDK, kiểm tra trong **Window > Package Manager**:

- **Multiplayer Services SDK** có namespace `Unity.Services.Multiplayer`.
- **Unity Services Core** và **Authentication** là dependencies hoặc packages phù hợp được cài.
- **Unity Transport** và **Netcode for GameObjects** nếu nhánh Sessions/Relay dùng NGO cho gameplay.
- **TextMeshPro** cho ô nhập mã và nhãn trạng thái.
- Công cụ **Multiplayer Play Mode** hoặc workflow chạy nhiều Player khi version hỗ trợ, phục vụ test trong Editor.

Không chèn version số được đoán từ tutorial cũ vào package manifest. **Đọc compatibility và integration guide đúng phiên bản**, đặc biệt các mẫu `WithRelayNetwork` và việc SDK khởi động transport/netcode.

### Bước 3 — NetworkManager và Relay

Nếu dùng NGO trong bài lab:

1. Đặt **NetworkManager** trong bootstrap scene theo hướng dẫn NGO.
2. Gắn **Unity Transport** (hoặc network handler được Sessions integration hỗ trợ) và cấu hình đúng, tránh hai driver đồng thời điều khiển cùng connection.
3. Chuẩn bị Network Prefabs/Player Prefab nếu sau này muốn thấy player spawn; riêng **mã mời và số thành viên** không bắt buộc có gameplay prefab ngay.
4. Chọn **host/client** networking path thống nhất với `WithRelayNetwork()`.
5. Không tự gọi `StartHost()` hoặc `StartClient()` lần hai **nếu Sessions đang tự điều khiển lifecycle NGO** theo integration đang dùng.
6. Chỉ xem “kết nối gameplay thành công” khi có bằng chứng từ **network events, connection state và scene/gameplay synchronization**, không chỉ từ Services response.

### Bước 4 — Hai client khác nhau

Cần hai người chơi có identity/session khác nhau. Hai cửa sổ Editor sử dụng cùng vùng lưu Authentication có thể vô tình **dùng lại cùng danh tính ẩn danh** và gây lỗi ghép phiên.

Có thể thử:

- Một Unity Editor và một standalone Player build với thư mục dữ liệu riêng.
- Hai Player builds độc lập.
- Multiplayer Play Mode hoặc workflow multi-instance được phiên bản hỗ trợ, bảo đảm các player profiles/identities tách biệt.

Không dùng hai tab UI trong **cùng một NetworkManager instance** rồi kết luận đã kiểm thử hai người qua mạng.

## 4. Thiết kế UX: tối giản nhưng kiểm soát được trạng thái

Màn hình cần ít nhất những vùng sau:

```text
┌─────────────────────────────────────┐
│           SẢNH CHỜ 2 NGƯỜI          │
│                                     │
│ Trạng thái: Chưa vào phiên          │
│ Người chơi: 0/2                      │
│                                     │
│ [ Tạo phòng ]                       │
│                                     │
│ Mã mời của bạn: ----                 │
│                                     │
│ Nhập mã bạn bè: [____________]      │
│ [ Tham gia ]                        │
│                                     │
│ [ Rời phòng ]                       │
│                                     │
│ (Thực hiện xong 2/2 mới bước tiếp)  │
└─────────────────────────────────────┘
```

### Bốn trạng thái hiển thị chủ yếu

| Trạng thái UI | Nút tạo | Nút tham gia | Nút rời | Mã hiển thị |
| --- | --- | --- | --- | --- |
| **Chưa vào phiên** | Bật | Bật | Tắt | Trống |
| **Đang tạo/tham gia** | Tắt | Tắt | Tắt | Giữ trạng thái phù hợp, không hiển thị mã giả |
| **Đã vào phiên** | Tắt | Tắt | Bật | Host thấy mã mời thật |
| **Đang rời/đang lỗi có thể khôi phục** | Tắt trong thao tác; bật lại theo kết quả | Tương tự | Theo ownership còn hiệu lực | Không tự đoán mã mới |

Trường hợp host đã tạo phòng nhưng guest chưa vào, màn hình host nên báo **1/2 – đang đợi người thứ hai**. Sau khi guest vào, UI có thể chuyển sang **2/2 – đã đủ thành viên**.

**Không nên tự động chuyển sang gameplay chỉ vì `Players.Count == 2`.** Cần một điều kiện readiness rõ: kết nối transport/NGO của cả hai hoạt động, object/scene đã sẵn sàng và host được phép bắt đầu.

### Nút “Sao chép mã” có cần không?

Có thể thêm để giảm lỗi nhập, nhưng cần xét:

- Mã chỉ hiện khi **create thành công**.
- Không copy giá trị placeholder `----`.
- Mã mời có thể được chia sẻ có chủ đích với bạn bè nhưng **không đưa vào analytics/log công khai**.
- Clipboard support và quyền sử dụng khác theo desktop/mobile/console; kiểm tra target.
- Khi phiên đóng/hết hạn, mã cũ phải được xóa khỏi UI, không để người chơi tiếp tục gửi mã không dùng được.

## 5. State machine của một phiên hai người

Mạng có độ trễ và có thể thất bại. Nên định nghĩa trạng thái thay vì đặt nhiều biến `isLoading` rải rác ở các Buttons.

```mermaid
flowchart TD
    A["Idle: chưa vào phiên"] -->|"Tạo"| B["Initializing Services/Authentication"]
    A -->|"Tham gia với mã"| B
    B -->|"Lỗi"| E["Error: thông báo và thử lại"]
    B -->|"Được phép tiếp tục"| C{"Tác vụ nào?"}
    C -->|"Create"| D["CreateSessionAsync"]
    C -->|"Join"| F["JoinSessionByCodeAsync"]
    D -->|"Thành công"| G["InSession: host, hiển thị mã"]
    F -->|"Thành công"| H["InSession: guest"]
    D -->|"Lỗi"| E
    F -->|"Lỗi"| E
    G -->|"2 thành viên"| I["MemberReady: 2/2"]
    H -->|"2 thành viên"| I
    G -->|"Leave"| J["Leaving"]
    H -->|"Leave"| J
    I -->|"Leave / disconnect"| J
    J -->|"Hoàn tất"| A
    E -->|"Người dùng thử lại"| A
```

Các trạng thái quan sát của service và gameplay có thể chi tiết hơn. Sơ đồ dùng để đảm bảo **UI không tạo hai phiên đồng thời do bấm nút liên tiếp** và không chuyển scene giữa lúc request chưa hoàn tất.

### Những luật bất biến

1. Một UI owner chỉ quản lý **tối đa một `ISession` đang active**.
2. Khi đang chờ async request, **khóa Create/Join/Leave** theo logic phù hợp.
3. Chỉ hiển thị mã nếu **session create trả về thành công** và mã thật sẵn sàng.
4. Join thất bại **không được đặt trạng thái “đã vào phiên”**.
5. Leave thất bại cần trạng thái có thể xử lý, **không tự xóa quyền sở hữu rồi cho tạo phiên khác** một cách vô điều kiện.
6. Sau scene unload hoặc component destroy trong lúc async, **không dùng UI đã bị Destroy**.
7. Số người trong session chỉ là **membership**, không phải chứng nhận simulation ready.
8. Không dựa vào code mời để xác định người nào có quyền host/owner trên backend.

## 6. Ví dụ C# hoàn chỉnh: tạo, tham gia và hiển thị mã phiên

Tạo file `TwoPlayerSessionLobby.cs`. Mẫu này sử dụng:

- `Unity.Services.Core` và `Unity.Services.Authentication` để khởi tạo dịch vụ và đăng nhập ẩn danh cho lab.
- `Unity.Services.Multiplayer` để tạo/tham gia/leave session.
- `TMP_InputField` và `TMP_Text` để nhập mã, hiển thị mã và số người.
- Một biến `_busy` để chặn double-click.
- Kiểm tra component đã bị hủy sau `await`.
- Không ghi mã mời, access token hoặc chi tiết session vào log.

**Giả định:** phiên bản Multiplayer Services SDK của project cung cấp `ISession.Code`, `ISession.Players.Count`, `ISession.LeaveAsync()`, `CreateSessionAsync()`, `JoinSessionByCodeAsync()` và extension `SessionOptions.WithRelayNetwork()` như dưới đây. Nếu API khác, chỉnh theo SDK documentation của đúng version, không copy chữ ký từ một version khác.

```csharp
using System;
using System.Threading.Tasks;
using TMPro;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.Multiplayer;
using UnityEngine;
using UnityEngine.UI;

public sealed class TwoPlayerSessionLobby : MonoBehaviour
{
    [Header("Inputs")]
    [SerializeField] private TMP_InputField joinCodeInput;

    [Header("Outputs")]
    [SerializeField] private TMP_Text statusText;
    [SerializeField] private TMP_Text inviteCodeText;
    [SerializeField] private TMP_Text playerCountText;

    [Header("Buttons")]
    [SerializeField] private Button createButton;
    [SerializeField] private Button joinButton;
    [SerializeField] private Button leaveButton;

    private ISession _session;
    private bool _createdByThisClient;
    private bool _busy;
    private bool _destroyed;

    private string _status = "Chưa vào phiên.";
    private float _nextUiRefresh;

    private void Start()
    {
        Draw();
    }

    private void Update()
    {
        // Cập nhật phần UI từ trạng thái hiện có.
        // Đây không phải request refresh lên cloud.
        if (_session == null ||
            Time.unscaledTime < _nextUiRefresh)
            return;

        _nextUiRefresh = Time.unscaledTime + 0.25f;
        Draw();
    }

    private void OnDestroy()
    {
        _destroyed = true;

        // Không thể bảo đảm một async Leave hoàn tất
        // trong OnDestroy hoặc khi ứng dụng bị kill.
        // Dùng nút Leave và lifecycle session rõ ràng.
    }

    private async Task PrepareServicesAsync()
    {
        if (UnityServices.State !=
            ServicesInitializationState.Initialized)
        {
            await UnityServices.InitializeAsync();
        }

        if (!AuthenticationService.Instance.IsSignedIn)
        {
            await AuthenticationService.Instance
                .SignInAnonymouslyAsync();
        }
    }

    // Gắn vào Button.onClick của nút Tạo phòng.
    public async void CreateClicked()
    {
        if (_busy || _session != null || _destroyed)
            return;

        _busy = true;
        _status = "Đang tạo phòng...";
        Draw();

        try
        {
            await PrepareServicesAsync();

            if (_destroyed)
                return;

            var options = new SessionOptions
            {
                MaxPlayers = 2
            }.WithRelayNetwork();

            ISession created = await MultiplayerService
                .Instance.CreateSessionAsync(options);

            if (_destroyed)
            {
                // UI owner đã mất khi request hoàn tất:
                // cố dọn session vừa tạo, không cập nhật UI.
                try { await created.LeaveAsync(); }
                catch { /* Chờ TTL/cleanup phía service. */ }
                return;
            }

            _session = created;
            _createdByThisClient = true;
            _status = "Đã tạo phòng. Mời một người bạn.";
            _nextUiRefresh = 0f;
        }
        catch (Exception error)
        {
            if (!_destroyed)
            {
                _status =
                    "Tạo phòng thất bại. Kiểm tra mạng " +
                    "và cấu hình dịch vụ, rồi thử lại.";

                // Chỉ log loại lỗi; không in access token,
                // raw join code hoặc response body.
                Debug.LogWarning(
                    "Session create failed: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            _busy = false;

            if (!_destroyed)
                Draw();
        }
    }

    // Gắn vào Button.onClick của nút Tham gia.
    public async void JoinClicked()
    {
        if (_busy || _session != null || _destroyed)
            return;

        string code = joinCodeInput != null
            ? joinCodeInput.text.Trim()
            : string.Empty;

        // Đây là trần input UI bảo vệ cơ bản.
        // Định dạng/mã hợp lệ thực do SDK xác định.
        if (string.IsNullOrWhiteSpace(code) ||
            code.Length > 64)
        {
            _status = "Hãy nhập mã tham gia hợp lệ.";
            Draw();
            return;
        }

        _busy = true;
        _status = "Đang tham gia phòng...";
        Draw();

        try
        {
            await PrepareServicesAsync();

            if (_destroyed)
                return;

            ISession joined = await MultiplayerService
                .Instance.JoinSessionByCodeAsync(code);

            if (_destroyed)
            {
                try { await joined.LeaveAsync(); }
                catch { /* Cleanup phía service/TTL. */ }
                return;
            }

            _session = joined;
            _createdByThisClient = false;
            _status = "Đã tham gia phòng.";
            _nextUiRefresh = 0f;

            // Không giữ mã đã nhập trong ô UI sau join.
            if (joinCodeInput != null)
                joinCodeInput.text = string.Empty;
        }
        catch (Exception error)
        {
            if (!_destroyed)
            {
                _status =
                    "Không thể tham gia. Mã có thể sai, " +
                    "hết hạn hoặc phòng đã đủ hai người.";

                Debug.LogWarning(
                    "Session join failed: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            _busy = false;

            if (!_destroyed)
                Draw();
        }
    }

    // Gắn vào Button.onClick của nút Rời phòng.
    public async void LeaveClicked()
    {
        if (_busy || _session == null || _destroyed)
            return;

        _busy = true;
        _status = "Đang rời phòng...";
        Draw();

        try
        {
            await _session.LeaveAsync();

            if (_destroyed)
                return;

            _session = null;
            _createdByThisClient = false;
            _status = "Đã rời phòng.";
        }
        catch (Exception error)
        {
            if (!_destroyed)
            {
                // Không tuyên bố đã rời nếu API chưa
                // xác nhận; cần xử lý trạng thái mạng.
                _status =
                    "Rời phòng chưa được xác nhận. " +
                    "Kiểm tra kết nối và thử lại.";

                Debug.LogWarning(
                    "Session leave failed: " +
                    error.GetType().Name, this);
            }
        }
        finally
        {
            _busy = false;

            if (!_destroyed)
                Draw();
        }
    }

    private void Draw()
    {
        if (statusText != null)
            statusText.text = _status;

        if (createButton != null)
            createButton.interactable =
                !_busy && _session == null;

        if (joinButton != null)
            joinButton.interactable =
                !_busy && _session == null;

        if (leaveButton != null)
            leaveButton.interactable =
                !_busy && _session != null;

        if (inviteCodeText != null)
        {
            bool showCode =
                _session != null &&
                _createdByThisClient &&
                !string.IsNullOrEmpty(_session.Code);

            inviteCodeText.text = showCode
                ? _session.Code
                : "----";
        }

        if (playerCountText != null)
        {
            if (_session == null)
            {
                playerCountText.text = "0/2";
            }
            else
            {
                int members = _session.Players.Count;

                playerCountText.text =
                    members.ToString() + "/2";

                // Số 2/2 chỉ là membership, chưa
                // chứng minh NGO gameplay đã ready.
                if (!_busy && members == 2 &&
                    statusText != null)
                {
                    statusText.text =
                        "Đã đủ 2 người. " +
                        "Đang chờ kiểm tra kết nối game.";
                }
            }
        }
    }
}
```

### Những điểm quan trọng trong ví dụ

**1. `CreateSessionAsync` trả về session, không phải mã do mình tự tạo.** Host lấy `_session.Code` để hiển thị. Không dùng `Guid.NewGuid()` rồi tự coi đó là mã hợp lệ của dịch vụ.

**2. `JoinSessionByCodeAsync` cần đúng mã của cùng hệ Sessions.** Guest nhận code qua người tạo phòng; SDK xác nhận có phiên tương ứng và điều kiện tham gia theo service.

**3. `MaxPlayers = 2` là capacity của phiên.** Nếu host đã tính là một thành viên, phiên chỉ còn một slot cho guest. Không “tạo phòng với MaxPlayers=1 vì chỉ muốn mời một người”.

**4. `WithRelayNetwork()` cấu hình đường network theo integration của SDK.** Nó không tự biến listen host thành dedicated server, và không làm gameplay authority an toàn hơn về chống gian lận.

**5. `async void` chỉ dùng cho điểm vào của Button.** Toàn bộ thao tác được bao bởi `try/catch/finally`; không phát tán `async void` cho lớp nghiệp vụ hoặc bỏ qua exception.

**6. Sau `await` phải xét lifecycle.** Người chơi có thể rời scene giữa lúc đang tạo phòng. Ví dụ không truy cập label đã bị hủy; nếu SDK tạo xong phiên sau khi component mất owner, code cố `LeaveAsync` để cleanup.

**7. Demo dùng anonymous Authentication.** Với production, phải xây account/session policy, liên kết identity nếu cần khôi phục người dùng, và kiểm tra platform-specific requirements.

**8. UI chỉ polling trạng thái local `ISession.Players.Count`.** Tùy SDK version, membership changes được phản ánh qua event, automatic state updates hoặc cần refresh theo API. Mẫu này **không tự gọi network refresh**; nếu UI không cập nhật khi guest join, phải dùng cơ chế subscribe/session refresh chính thức của version.

**9. Mẫu chưa có host migration/timeout handling tự động.** Với production, cần theo dõi connection/session changed events và chính sách khi host/guest disconnect, thay vì chỉ trông vào polling.

**10. Log chỉ chứa loại exception.** Không đưa mã mời/Relay tokens/connection data thô vào Console, telemetry hay crash custom attributes.

## 7. Kết nối script với scene và các nút

### Hierarchy đề xuất

```text
TwoPlayerLobbyLab
├── NetworkManager (nếu gameplay dùng NGO)
├── Canvas
│   └── LobbyPanel
│       ├── StatusText         (TextMeshProUGUI)
│       ├── MemberCountText    (TextMeshProUGUI)
│       ├── InviteCodeText     (TextMeshProUGUI)
│       ├── JoinCodeInput      (TMP_InputField)
│       ├── CreateButton       (Button)
│       ├── JoinButton         (Button)
│       └── LeaveButton        (Button)
├── EventSystem
└── SessionLobbyController (TwoPlayerSessionLobby)
```

### Trong Inspector

1. Gắn `TwoPlayerSessionLobby` vào `SessionLobbyController`.
2. Kéo `JoinCodeInput`, `StatusText`, `InviteCodeText` và `MemberCountText` vào các trường của script.
3. Gán ba Button.
4. Trong `CreateButton.onClick`, gọi `TwoPlayerSessionLobby.CreateClicked()`.
5. Trong `JoinButton.onClick`, gọi `JoinClicked()`.
6. Trong `LeaveButton.onClick`, gọi `LeaveClicked()`.
7. Kiểm tra EventSystem và Input System/legacy UI module tương thích với project.
8. Đảm bảo chỉ có **một component điều khiển session** cho một Player instance.

### Nên hiển thị mã thế nào?

- Hiển thị mã bằng font dễ phân biệt chữ `O` với số `0`, chữ `I` với `1` nếu định dạng SDK có các ký tự đó.
- Có khoảng trắng/nhóm ký tự chỉ ở **presentation layer** nếu được SDK hỗ trợ; không tự chèn dấu vào mã truyền khi Join.
- Hiện nút Copy khi code thật sẵn sàng.
- Không tự phát hiện mã từ URL/email rồi lưu làm telemetry.
- Khi phiên đóng, reset CodeText về `----`.

**Mã tham gia được chia sẻ có chủ đích**, nhưng không nên xuất hiện trên public screenshot/log theo mặc định. Với phòng riêng cho bạn bè, mã là một **khả năng tìm/join phiên**, không phải mật khẩu quản trị.

## 8. Bảng trạng thái mong đợi khi chạy hai instance

| Thời điểm | Host UI | Guest UI | Ghi chú |
| --- | --- | --- | --- |
| Ban đầu | `0/2`, không có mã | `0/2` | Cả hai chưa vào phiên |
| Host bấm tạo | “Đang tạo phòng...” | Chưa vào | SDK initialization/auth có thể phát sinh network calls |
| Host tạo thành công | Hiện mã, `1/2` | Chưa vào | Mã do `ISession.Code` cung cấp |
| Guest nhập đúng mã | `1/2` hoặc cập nhật sau | “Đang tham gia...” | Không giả định cùng frame cập nhật |
| Guest join thành công | Cuối cùng `2/2` | Cuối cùng `2/2` | Cần session change mechanism hoặc refresh đúng version |
| Host/guest bị mất mạng | Trạng thái có thể cũ | Reconnect/disconnect theo SDK | Membership chưa chắc đã đồng bộ tức thì |
| Guest bấm rời | Cuối cùng `1/2` | `0/2` | Host vẫn có thể giữ phiên |
| Host bấm rời | Phiên mất host | Guest có thể bị ngắt hoặc xử lý khác theo SDK | Không giả định migration tự có |

**Đừng suy từ một local session snapshot rằng số người luôn cập nhật tức thì**. Với sản phẩm thật, nút Start nên phản ánh **server/network authoritative readiness**, không chỉ giá trị cache hiển thị.

## 9. Sảnh đủ người và game ready là hai cấp khác nhau

Một lỗi logic phổ biến:

```csharp
// KHÔNG coi điều này là đủ để bắt đầu simulation.
if (session.Players.Count == 2)
{
    // LoadArena();  // Chưa kiểm tra networking readiness.
}
```

Dù session có hai thành viên, guest có thể chưa hoàn thành:

- Relay/transport connection và handshake.
- NGO NetworkManager/client connected state.
- Đồng bộ NetworkObject/PlayerPrefab và scene.
- Tải Addressables/assets ban đầu.
- Xác nhận version/protocol đúng.
- Người chơi chọn Ready, nếu sản phẩm yêu cầu.

### Luồng readiness đề xuất

```mermaid
flowchart TD
    A["Sessions membership 2/2"] --> B["Xác nhận game transport connected"]
    B --> C["Xác nhận player objects/scene sync"]
    C --> D["Guest báo Ready qua kênh gameplay"]
    D --> E["Authority kiểm tra cả hai Ready"]
    E --> F["Authority cho phép chuyển gameplay"]
```

Từng bước phải được triển khai theo **NGO/networking version** và thiết kế game. Trong trò chơi có server/host authority, client **không tự báo “tôi và bạn tôi đều Ready, hãy tăng state của phòng”** mà không có validation từ server.

### Một readiness gate đơn giản về ý tưởng

Các biến gameplay có thể là:

```text
memberCount == 2
networkConnectedClientCount == 2
playerObjectsReady == 2
allClientsLoadedScene == true
bothPlayersPressedReady == true
hostOrServerAuthoritative == true
```

Chỉ khi thỏa điều kiện sản phẩm mới chuyển sang Arena. Với game không có nút Ready, bỏ điều kiện tương ứng, **không bỏ network readiness**.

### Scene chuyển đồng bộ

Khi dùng NGO, scene management có thể dùng **NetworkSceneManager** và các callback hoàn tất được hỗ trợ, thay vì mỗi client tự gọi `SceneManager.LoadScene` ngay sau khi `JoinSessionByCodeAsync`. Cách làm cụ thể cần tuân theo version/config của NGO và cơ chế scene sync, nếu không dễ tạo scene lệch giữa host và guest.

## 10. Phiên host qua Relay không giống dedicated server

Với `WithRelayNetwork()` trong workflow host/client, mục tiêu là hỗ trợ đường kết nối qua Relay. Host vẫn thường chịu trách nhiệm mô phỏng gameplay nếu dùng **host-authoritative NGO**.

```text
Host Player
[ Local Client + Game Server ]
               │
        Relay connection path
               │
Guest Player
[ Remote Client ]
```

**Relay là trung chuyển**, không tự quyết định movement, HP, inventory hay thắng/thua. Một mã join của Sessions có thể liên quan metadata phiên; thông tin Relay allocation là tầng network phía dưới được integration quản lý.

### Khi nào mô hình này phù hợp?

- Co-op hai người, trận ngắn, chơi cùng bạn bè.
- Mục tiêu là onboarding và thử nghiệm networking trước khi mở rộng.
- Có chính sách rõ nếu host thoát.
- Không cần kết quả PvP ranked phải được server của nhà phát triển xác thực.

### Những vấn đề không được che giấu

- **Host advantage:** host xử lý local input gần authority.
- **Host disconnect:** host rời/kill app có thể kết thúc trận.
- **Cheat:** người làm host chạy code trên máy mình, không có mức tin cậy giống dedicated server.
- **Quota/cost:** Relay, Authentication và session metadata có thể có hạn mức/chi phí.
- **Privacy:** join code không phải “bí mật tuyệt đối”, và điều kiện relay/transport bảo vệ dữ liệu phải được kiểm tra theo SDK thật.

Bài này không tạo host migration. Nếu sản phẩm yêu cầu phiên tồn tại khi host mất mạng, cần kiến trúc và trạng thái khôi phục được thiết kế riêng.

## 11. Xử lý lỗi khi tạo và tham gia phòng

Một luồng join tốt không chỉ có trạng thái “thành công/thất bại”. Các loại lỗi có ý nghĩa UX khác nhau.

| Trường hợp | Có thể phát hiện ở đâu? | UI nên làm gì? |
| --- | --- | --- |
| Dịch vụ chưa initialize | `UnityServices.InitializeAsync` | Hiện lỗi cấu hình/mạng, có thử lại |
| Authentication thất bại | `SignInAnonymouslyAsync` | Không tiếp tục Create/Join khi identity chưa sẵn |
| Mã rỗng/không hợp lệ | Input UI + SDK response | Nhắc nhập đúng mã, không đóng app |
| Mã không tìm thấy/hết hạn | `JoinSessionByCodeAsync` | “Không tìm thấy phiên”, thử mã mới |
| Phòng đã đủ 2/2 | Sessions service | “Phòng đã đủ người” |
| Host đã rời | Session/Relay/network events | “Phòng không còn khả dụng”, quay lại menu |
| Guest bị mất kết nối | Network/session events | Thông báo reconnect hoặc quay về sảnh |
| Hai lần Create liên tiếp | UI state trước async call | Khóa nút; không tạo hai phiên |
| Scene unload khi async còn chạy | Controller lifecycle | Không cập nhật UI đã bị hủy; cleanup session |
| Service quota/rate limit | Error code từ backend | Thử lại có backoff, không spam request |
| Build khác protocol | Connection/gameplay approval | Từ chối rõ; không vào game với state lỗi |
| Thành viên đủ nhưng game chưa connected | Network readiness | Giữ lobby, không tự load scene |

**Không hiện raw exception message trực tiếp cho người chơi.** Nó có thể chứa endpoint, provider details hoặc chuỗi không phù hợp UX. Production nên ánh xạ **mã lỗi documented của SDK** sang những thông báo và hành động khắc phục phù hợp; demo chỉ ghi loại exception để tránh lộ dữ liệu.

### Retry có kiểm soát

Khi người chơi bấm Join và gặp lỗi tạm thời:

1. Khóa nút trong lúc request đang chạy.
2. Trả lời bằng trạng thái rõ ràng, cho phép bấm lại khi đã kết thúc.
3. Nếu retry tự động, giới hạn số lần và dùng **exponential backoff + jitter**.
4. Không tự retry vô hạn khi mã đã sai, phiên đã bị xóa hoặc người dùng chưa có quyền.
5. Kiểm tra UI owner/scene lifetime sau mỗi `await`.
6. Nếu create có thể đã thành công nhưng response bị mất, cần chính sách khôi phục/orphan cleanup theo khả năng của SDK; **không mặc định bấm lại tạo một phòng khác an toàn tuyệt đối**.

## 12. Session code là lời mời, không phải một hệ xác thực

Mã tham gia được thiết kế để **người tạo phiên chia sẻ**. Nhưng biết mã **không nhất thiết chứng minh** người tham gia là một bạn bè được xác minh, người mua game, hoặc người có quyền vào lobby private.

### Những lớp bảo vệ cần cân nhắc

| Lớp | Việc cần làm |
| --- | --- |
| **Identity** | Dùng Authentication, không coi guest nhập mã là đã có account hợp lệ |
| **Access policy** | Nếu phòng riêng, xác định ai được join và thời gian mã có hiệu lực |
| **Capacity** | MaxPlayers=2; khi đủ phải từ chối người thứ ba |
| **Code handling** | Không log mã công khai, không đưa vào analytics, ẩn sau khi leave |
| **Network security** | Kiểm tra mã hóa/bảo vệ transport theo provider/version |
| **Gameplay authority** | Host/server validate input và state, không tin guest tự khai |
| **Disconnect/rejoin** | Có chính sách slot, TTL, expired invite và session reauthorization |
| **Abuse control** | Rate-limit join attempts ở tầng phù hợp, không phơi service credentials |

Mã lời mời có thể bị người chơi **cố ý chia sẻ**; ứng dụng không nên ghi nó thành analytics chỉ để tính conversion. Nếu muốn thống kê, ghi `session_created`, `join_attempted` và `join_succeeded` với **correlation ID ngẫu nhiên không bí mật**, không ghi raw code.

### Không nhúng secret vào Unity Player

Mọi binary/asset chạy trên máy người chơi có thể bị phân tích. Không hardcode:

- Service admin credentials.
- Server token signing key.
- Private API secret.
- Relay access credentials có quyền quản trị.
- Database connection string.
- Một mã phòng “toàn năng” để vào mọi phiên.

Thông tin cấu hình public của SDK và mã mời cho người dùng có tính chất khác **admin secret**; phân loại đúng giúp vừa bảo vệ dữ liệu vừa không làm UX khó dùng.

## 13. Vòng đời: Leave, host rời, application pause và app bị kill

### Guest rời phòng

Nếu `LeaveAsync()` thành công:

- Guest xóa reference session ở client UI.
- UI đổi về `0/2`, bật Create/Join, xóa mã nhập.
- Host có thể nhận thay đổi membership sau một khoảng propagation; cần event/refresh theo SDK.
- Nếu gameplay transport đã chạy, cần xác minh cleanup network objects/connection theo integration.

### Host rời phòng

Trong topology listen host, máy host giữ simulation/connection authority. Khi host rời, guest có thể mất gameplay connection và session có thể kết thúc hoặc thay đổi theo chính sách SDK.

**Không khẳng định SDK tự di chuyển host.** Host migration đòi hỏi state snapshot, chuyển ownership, reconnect và protocol riêng. Bài lab chỉ xem việc host rời là điều kiện cần xử lý minh bạch cho guest.

### App pause hoặc bị hệ điều hành kill

Mobile có thể bị treo/đóng bất cứ lúc nào:

- `OnApplicationPause` hoặc `OnApplicationQuit` không bảo đảm mọi request cloud sẽ hoàn tất.
- Session service có thể cần timeout/heartbeat để đánh dấu người đã mất.
- UI khi resume phải **reconcile trạng thái phiên và kết nối**, không tin một reference cũ mãi.
- Nếu session đã chết, xóa mã không còn dùng được và đưa người dùng về Idle.
- Không tự tăng `Players.Count`/giảm chỉ số tại local để “sửa UI” khi chưa có kết quả service.

### Có nên lưu mã phòng vào PlayerPrefs?

Thường **không cần** cho lab. Mã có vòng đời và hết hiệu lực; nếu muốn hỗ trợ reconnect, cần cơ chế lưu **session identity có hạn và chính sách xác thực**, không xem `PlayerPrefs` là kho bí mật hoặc mã được lưu là bằng chứng quyền. Cần kiểm tra account/session hợp lệ trước rejoin.

## 14. Kiểm tra mã và phiên trên hai thiết bị

### Ma trận thao tác căn bản

1. Chạy **Host instance**, bấm Tạo phòng.
2. Đợi Authentication và CreateSessionAsync hoàn tất.
3. Xác minh host nhìn thấy mã thật, `1/2`.
4. Chạy **Guest instance** với danh tính riêng, nhập mã đó.
5. Bấm Tham gia; đợi service trả thành công.
6. Xác minh guest đã vào cùng phiên; host cuối cùng thấy `2/2`.
7. Xác minh **NetworkManager/transport state** nếu dùng NGO.
8. Nếu có scene gameplay test, xác nhận player prefab/network scene sync hoạt động.
9. Guest bấm Rời; host cuối cùng thấy `1/2`.
10. Host bấm Rời; phiên không còn là lời mời có hiệu lực theo lifecycle policy.
11. Thử lại với **mã sai**, **mã cũ**, **người thứ ba** và **mất mạng**.

### Hai điểm dễ kết luận nhầm

**A. Hai cửa sổ cùng máy có thể không đại diện hai tài khoản.** Nếu dùng chung Unity Authentication profile, cần thiết lập workflow nhiều instance với identity khác nhau.

**B. Host hiện 2/2 không bảo đảm client game đã connected.** Có thể session membership được dịch vụ xác nhận trước khi NGO/transport handshake xong. Cần kiểm tra cả **service layer và gameplay layer**.

## 15. Tính toán capacity và hành vi join

Một phiên đặt `MaxPlayers=2` có thể chứa:

\[
\text{Tổng thành viên} \le 2
\]

Nếu host đã vào phiên:

\[
\text{Guest slots còn lại}=2-1=1
\]

Sau khi guest đầu tiên tham gia thành công:

\[
\text{Guest slots còn lại}=2-2=0
\]

**Không nhầm người “gõ mã và bấm Join” với người “đã trở thành session member”.** Khi gửi request đồng thời, service phải phân xử capacity theo trạng thái authoritative. Trong UX, không tự đặt `Players.Count=3` rồi cắt xuống 2 để che lỗi.

### Mô hình thống kê tạo/join minh họa

Giả sử trong một ngày QA có:

- **480** lượt tạo phiên thành công.
- **400** phiên có ít nhất một lượt guest bấm Join.
- **350** phiên ghi nhận có guest join thành công (đếm **distinct sessions**, không đếm mọi retry).

Tỷ lệ các phiên tạo thành công có guest join:

\[
JoinConversion=\frac{350}{480}\times100\%
\approx72{,}92\%
\]

Trong **130 phiên còn lại** không thấy guest join thành công theo kỳ quan sát:

\[
480-350=130
\]

Không kết luận 130 phiên đều thất bại vì service: host có thể chưa gửi mã, guest đến sau kỳ đo, đóng phòng chủ động hoặc không có đủ người chơi. Trong số **400 phiên có attempted join**, tỷ lệ có ít nhất một guest join thành công là:

\[
\frac{350}{400}\times100\%=87{,}5\%
\]

**Hai tỷ lệ trả lời hai câu hỏi khác nhau**, vì mẫu số khác nhau.

### Các metric nên thu

| Chỉ số | Mẫu số/ý nghĩa | Ghi chú |
| --- | --- | --- |
| Create success rate | Creates thành công / Create attempts | Loại double-click theo event contract |
| Join success rate | Joins thành công / Join attempts | Retry có thể làm mẫu số tăng |
| Sessions with guest | Distinct sessions có guest / sessions tạo | Không bằng tỷ lệ join attempts |
| Time-to-second-player | Thời gian từ host create đến guest joined | Cần timestamp và định nghĩa mốc |
| Time-to-game-ready | Từ 2/2 đến gameplay ready | Giúp phân biệt lỗi services và NGO |
| Guest disconnect rate | Guest disconnects / active sessions hoặc connection-hours | Ghi rõ đơn vị |
| Expired/invalid invite rate | Các code errors / join attempts phù hợp | Không log raw code |
| Relay/connection failure | Lỗi đường network / connection attempts | Không coi là lỗi code join |
| Abandoned session | Session không có guest trong cửa sổ định nghĩa | Không suy ra người chơi thất vọng |

Nếu dùng telemetry, chỉ thu theo chính sách hợp lệ, gắn build version/environment, không gửi mã mời thô hoặc secret của dịch vụ.

## 16. Tối ưu UX cho mạng yếu và lỗi dịch vụ

Một số hành vi nhỏ có tác động lớn:

- **Hiển thị tiến trình riêng:** “Đang đăng nhập dịch vụ”, “Đang tạo phòng”, “Đang tham gia”, “Đã vào phòng”.
- **Không để nút Create/Join chạy nhiều lần:** khóa trong lúc thao tác.
- **Không xóa mã người dùng nhập sau lỗi join** nếu họ còn muốn sửa; chỉ xóa khi join thành công hoặc họ chủ động quay lại.
- **Bảo đảm UI vẫn responsive:** dùng async tasks, không gọi `Task.Wait()` hoặc `Result` trên main để chờ network.
- **Chống thao tác trên UI đã hủy:** xác nhận controller/scene còn tồn tại sau await.
- **Định nghĩa timeout UX:** nếu SDK không trả kết quả trong thời gian dự kiến, người dùng cần cách hủy/quay lại; không chỉ một spinner vô hạn.
- **Không để mã mời quá nhỏ:** dùng TMP font dễ đọc, text contrast hợp lý, nút Copy/Share nếu platform hỗ trợ.
- **Hiển thị cho cả hai:** host biết đang chờ bạn; guest biết đã kết nối hay chưa.
- **Chỉ mở nút bắt đầu gameplay khi ready thật:** membership là một điều kiện, không phải điều kiện duy nhất.
- **Không giấu lỗi version mismatch:** nếu game build khác protocol, thông báo rõ và hướng dẫn cập nhật.

### Khi service lỗi chập chờn

Dùng phân loại lỗi tạm thời/permanent theo mã SDK thay vì retry tất cả. **Retry network phải giới hạn**. Có thể dùng exponential backoff với jitter, ví dụ chờ lần lượt trong một phạm vi như 1–2 s, 2–4 s, 4–8 s rồi dừng, **chỉ là cấu hình minh họa**; rate limits và API semantics thực tế do provider/version quy định.

## 17. Những lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không biên dịch `Unity.Services.Multiplayer` | Chưa cài package hoặc asmdef không reference | Package Manager, assembly references, version |
| `UnityServices.InitializeAsync` lỗi | Cloud project/environment/cấu hình mạng | Project Link và service configuration |
| Anonymous sign-in thất bại | Network, account state, authentication service | Auth error category; không log token |
| Create thành công nhưng mã trống | Session type/SDK integration/code availability | `ISession.Code` và docs đúng version |
| Mã hiển thị nhưng guest không join | Nhập sai mã, sai project/environment, hết hạn | Mã, environment, service response |
| Guest join thất bại khi host đã 2/2 | Capacity đầy | MaxPlayers và membership service |
| Hai máy nhìn như cùng player | Chung anonymous Auth profile | Tách Player data/profile, kiểm tra identity QA |
| Host thấy 1/2 mãi | Session local state chưa được refresh/subscribe | Session changed events/refresh API của version |
| Có 2/2 nhưng không thấy player | Chưa hoàn tất NGO handshake/spawn/scene sync | NetworkManager events, Player Prefab, transport |
| Guest disconnect khi host rời | Listen host bị dừng | Chính sách host disconnect/migration |
| Relay join thất bại | Transport/Relay integration, quota, region | Network handler, provider error, platform |
| Hai NetworkManagers được tạo | Bootstrap prefab không kiểm soát lifecycle | Chỉ một network owner khi chạy |
| `StartHost` gọi hai lần | Cả Sessions integration và script tự gọi | Quy định duy nhất owner của NGO lifecycle |
| Guest nhập đúng nhưng hiện lỗi chung | Không phân loại error code | Mapping error category và UI |
| Mã tham gia bị đưa vào telemetry | Log raw request/code | Redact, bỏ raw code, dùng correlation ID |
| Scene unload giữa async rồi NullRef | UI đã Destroy trước continuation | Lifecycle flag, cleanup/session owner |
| Bấm tạo nhiều lần sinh nhiều phiên | Không khóa nút/không có pending state | `_busy`, request generation |
| Reconnect không tìm thấy session | Session hết hạn/host mất, identity đổi | Session recovery policy, auth |
| App pause rồi không cập nhật thành viên | Cache stale hoặc chưa reconcile | Refresh/change events và transport state |
| Editor chạy, build lỗi | Package/runtime/backend/network platform khác | Player build, IL2CPP, UGS configs |
| Chạy trên LAN mà Internet không được | NAT/Firewall/Relay chưa cấu hình | Internet path, provider SDK và firewall |
| Scene UI bị giật khi Join | Chờ đồng bộ main hoặc tạo nhiều assets | Async flow, Profiler, no blocking waits |

**Trình tự chẩn đoán:** project/environment → package version → Authentication → Create/Join API → session membership → Relay/transport → NGO connection → scene/network objects → UI. Không đổ lỗi cho Unity Netcode khi lỗi thực nằm ở mã join hoặc Authentication.

## 18. Ma trận kiểm thử NS-01 đến NS-24

Tạo `TwoPlayerLobbyLab`, dùng hai instance thực sự và một environment QA. Những ca cần lỗi mạng/quota phải dùng dữ liệu kiểm thử được cho phép.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **NS-01** | Kiểm tra Cloud Project ID/environment | Host và guest dùng cùng dự án/môi trường hợp lệ |
| **NS-02** | Gọi Create trước khi dịch vụ sẵn sàng | Có init/auth đúng thứ tự, không crash |
| **NS-03** | Bấm Create một lần | Tạo đúng một session có MaxPlayers=2 |
| **NS-04** | Bấm Create liên tục 5 lần | Một request active, không tạo nhiều phiên ngoài ý muốn |
| **NS-05** | Host tạo thành công | Hiển thị mã từ `ISession.Code`, `1/2` |
| **NS-06** | Guest bỏ trống mã | UI từ chối trước network call |
| **NS-07** | Guest nhập mã có khoảng trắng đầu/cuối | `Trim` đúng; không thay mã tùy ý |
| **NS-08** | Guest nhập mã sai | Join thất bại, chưa gán session, có thể thử lại |
| **NS-09** | Guest nhập đúng mã | Vào cùng session, eventual membership `2/2` |
| **NS-10** | Người thứ ba thử cùng mã | Bị từ chối do capacity/policy |
| **NS-11** | Host/guest chạy hai identity riêng | Không nhầm hai instance thành một người |
| **NS-12** | Host nhìn thấy số người sau guest Join | Có thay đổi từ mechanism SDK phù hợp |
| **NS-13** | Join 2/2 nhưng NGO chưa connected | Không tự chuyển gameplay |
| **NS-14** | NGO connected + scene/player ready | Đủ điều kiện gameplay theo policy |
| **NS-15** | Guest bấm Leave | UI guest về 0/2, host eventual 1/2 |
| **NS-16** | Host bấm Leave | Guest nhận lỗi/disconnect xử lý rõ |
| **NS-17** | Đổi scene trong lúc Create đang await | Không NullRef; cleanup session mới tạo |
| **NS-18** | Mất Internet khi Join | Lỗi rõ, game không treo |
| **NS-19** | Backend trả quota/rate-limit | Retry có giới hạn, không spam |
| **NS-20** | Guest dùng mã đã hết hạn/phiên đã đóng | Có thông báo và có đường tạo/nhập lại |
| **NS-21** | App pause/resume hoặc bị OS kill | Không giả định tự rời; reconcile khi quay lại |
| **NS-22** | Chạy qua mạng ngoài LAN | Relay path và network transport được xác minh |
| **NS-23** | Log/screenshot/telemetry của bản thử | Không lộ token, mã mời thô hay secret |
| **NS-24** | Player build trên thiết bị đích | Join, Leave, connectivity, performance ổn định |

**Không đánh dấu PASS** cho NS-13/14/18/19/21/22/24 nếu chưa có evidence từ network, service hoặc Player build thực. Mỗi ca có thể là **PASS, FAIL, BLOCKED hoặc NOT RUN**, kèm nguyên nhân.

### Cần ghi gì trong biên bản kiểm thử?

- Unity Editor version, MPS SDK/Authentication/NGO/Transport versions.
- Build ID, platform, environment ID **không bí mật**.
- Topology: host+guest, direct hoặc Relay integration.
- Stage: initialize, auth, create, join, member update, gameplay ready.
- Service result categories và elapsed time (không log raw auth/Relay tokens).
- Số người ở mỗi client, thời điểm đến 2/2, mạng/rate conditions.
- Scene/network ready state và disconnect reasons.
- Xác nhận log không chứa mã mời thật.

## 19. Bài tập thực hành có đáp án

### Tình huống

Một nhóm phát triển **GAME_UNITY** muốn thêm nút “Chơi với bạn” cho game co-op hai người. Cả hai chơi qua Internet, một người tạo phiên làm host, người còn lại nhập mã. Nhóm đã liên kết UGS, dùng Multiplayer Services Sessions có đường kết nối Relay và NGO cho gameplay.

Điều kiện bài tập:

- Session capacity **2**, host chiếm 1 slot.
- Một ngày thử nghiệm có **480 sessions created** thành công.
- **400 sessions** có ít nhất một guest join attempt.
- **350 sessions** có guest join thành công.
- Một số guest join thành công ở service nhưng chưa network ready.
- Mỗi phiên chỉ được bắt đầu gameplay sau khi đã xác nhận cả hai kết nối và sẵn sàng.
- Nhóm chưa thực hiện host migration.
- Có hai standalone builds độc lập và một điện thoại Android làm môi trường kiểm thử bổ sung.

### Nhiệm vụ

1. Vẽ flow từ nút Create qua Services init/Auth, CreateSessionAsync, code display tới Guest Join và gameplay readiness.
2. Chỉ ra sự khác nhau giữa **session code, Relay join code, Lobby metadata và NGO gameplay connection**.
3. Tạo scene có InputField và ba nút; gắn `TwoPlayerSessionLobby`, cấu hình references.
4. Trong Host, gọi `CreateClicked` và xác minh mã chỉ hiện khi CreateSessionAsync thành công.
5. Trong Guest, gọi `JoinClicked` với mã do Host cung cấp.
6. Tại thời điểm host có `1/2`, còn bao nhiêu guest slot?
7. Nếu guest đã join thành công, còn bao nhiêu slot cho người thứ ba?
8. Tính tỷ lệ sessions có guest join thành công trong 480 sessions created.
9. Tính tỷ lệ sessions có guest join thành công trong **400 sessions đã có attempt**.
10. Giải thích vì sao hai tỷ lệ không thể dùng thay nhau.
11. Đề xuất một bộ điều kiện **game ready** tối thiểu, không dùng riêng `Players.Count==2`.
12. Mô tả UX khi host tắt app lúc guest đang đợi.
13. Mô tả cách chặn double-click Create/Join và xử lý scene unload trong lúc `await`.
14. Giải thích vì sao không đưa join code, Relay allocation data và access tokens vào telemetry/log.
15. Kiểm thử NS-01–NS-24 và ghi BLOCKED nếu còn thiếu môi trường mạng/SDK/device.

### Đáp án tự đối chiếu

**A. Capacity một phòng hai người**

Host chiếm một slot:

\[
2-1=1\text{ slot cho guest}
\]

Sau guest join thành công:

\[
2-2=0\text{ slot còn lại}
\]

Người thứ ba không được vượt MaxPlayers=2.

**B. Tỷ lệ phiên tạo có người thứ hai tham gia**

\[
\frac{350}{480}\times100\%\approx72{,}92\%
\]

Còn:

\[
480-350=130\text{ phiên}
\]

không có guest join thành công **trong cửa sổ thống kê này**. Không đồng nhất với 130 lỗi server.

**C. Tỷ lệ thành công trong các phiên có join attempt**

\[
\frac{350}{400}\times100\%=87{,}5\%
\]

Một tỷ lệ có mẫu số là **mọi phiên tạo thành công**, tỷ lệ còn lại có mẫu số là **những phiên có attempt**, nên không so trực tiếp như cùng một đại lượng.

**D. Mã hiển thị là mã nào?**

Lấy `ISession.Code` sau `CreateSessionAsync()`. Không tự tạo mã bằng `Guid`, không dùng Relay join code trực tiếp để gọi Session Join API khi chưa có chứng cứ ánh xạ theo SDK.

**E. Làm sao biết guest đã vào room?**

`JoinSessionByCodeAsync()` trả kết quả thành công và hai phía cuối cùng có membership phù hợp theo event/refresh mechanism của SDK. Tuy nhiên, điều này chưa chứng minh NGO transport connected hoặc scene player ready.

**F. Khi nào được chuyển sang Arena?**

Sau khi session đủ hai người **và** các lớp networking/gameplay theo chính sách đã sẵn sàng: connection/handshake, PlayerObject, scene synchronization và Ready nếu game có nút đó; quyền quyết định thuộc host/server.

**G. Khi host rời giữa phiên?**

Với listen host không host migration, guest có thể mất authority và bị ngắt. Cần báo rõ “Host đã rời/phiên không còn khả dụng” và cho tạo/nhập mã mới. Không tuyên bố SDK tự di chuyển host.

**H. Vì sao cần hai profiles Authentication độc lập?**

Hai Player instances dùng cùng anonymous identity có thể bị dịch vụ coi là cùng một người, khiến test membership không phản ánh hai người chơi. Hai môi trường phải có identity/session được tách đúng theo hướng dẫn multi-instance của phiên bản.

**I. Khi nào bài lab hoàn thành?**

Khi có bằng chứng **Create → hiển thị code → Join với code → membership 2/2 → Leave/host disconnect được xử lý**, cộng với kiểm tra NGO/network readiness nếu bắt đầu game. Những ca chưa chạy qua Internet hoặc Player build vẫn phải ghi rõ chưa kiểm chứng.

## 20. Ghi nhớ

- **Multiplayer Services Sessions quản lý phiên và mã tham gia; NGO quản lý gameplay networking khi đã tích hợp đúng.** Đừng đánh đồng service membership với NetworkObject sync.
- **`MaxPlayers=2`** là tổng số thành viên, gồm host và một guest.
- **Host tạo phiên bằng `CreateSessionAsync`**, nhận mã thật qua `ISession.Code`, rồi chia sẻ có chủ đích cho guest.
- **Guest tham gia bằng `JoinSessionByCodeAsync`** với cùng mã Sessions; không tự ghép lẫn Relay join code của API trực tiếp.
- **Khởi tạo Unity Services và Authentication trước khi tạo/join**; hai client cần identity độc lập cho test.
- **`WithRelayNetwork()` là một lựa chọn network integration**, không phải phép biến host thành dedicated server.
- **UI cần state rõ, khóa nút khi async đang chạy và xử lý component bị hủy sau `await`**.
- **Hiển thị 2/2 chỉ là membership.** Bắt đầu gameplay còn cần transport/NGO readiness và authority quyết định.
- **Host disconnect và session timeout phải được xử lý có chủ đích**; không tự giả định host migration/reconnect.
- **Không đưa mã mời, token, Relay allocation data vào logs/analytics**, đồng thời kiểm soát rate-limit/abuse.
- **Kiểm thử ít nhất hai tiến trình hoặc hai thiết bị với identity riêng**, sau đó xác minh qua Internet/Relay và trên thiết bị đích.
- **Chọn package/APIs theo phiên bản thực của project**; workflow Multiplayer Services Sessions khác các tutorial cũ chỉ dùng Lobby/Relay API trực tiếp.

Câu hỏi cốt lõi khi xây sảnh chờ hai người trong **GAME_UNITY** là: **“Đã tạo đúng một phiên, đã đưa đúng hai danh tính vào cùng phiên bằng mã hợp lệ, và đã xác nhận kết nối gameplay thực sự sẵn sàng chưa?”** Phân biệt được ba điểm này giúp giao diện mời bạn đơn giản nhưng ổn định, tránh lỗi khó chẩn đoán khi chuyển từ Editor sang nhiều thiết bị và mạng Internet thực tế.
