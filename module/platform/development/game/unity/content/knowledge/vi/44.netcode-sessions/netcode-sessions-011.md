# Kết nối hai máy khách qua Relay rồi xử lý mã tham gia hết hiệu lực và chủ phòng rời phiên

Người chơi **G01** dùng máy tính, **G02** dùng điện thoại. Cả hai muốn tìm một trận co-op, kết nối dù khác mạng và có thể quay về sảnh nếu lời mời hết hạn hoặc chủ phòng rời đi. Một nút **Join** có thể báo thành công ở tầng dịch vụ nhưng nhân vật không được tạo; một mã Relay cũ có thể vẫn nằm trong chat; một kết quả ghép trận có thể đến sau khi người chơi đã bấm **Hủy**. Nếu các bước này bị gộp vào một biến `isConnected`, game Unity dễ tự mở phiên thừa, tự tách nhóm hoặc đưa người chơi vào phòng ngoài ý muốn.

Bài thuộc chương **Phiên chơi với Netcode** của module **GAME_UNITY**: phát triển game dùng scene, GameObject, prefab, C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị. Trọng tâm là **kết nối qua Relay**, **xử lý join code không còn hợp lệ**, **quy tắc khi host rời phiên** và **kiểm thử nhiều client**. Bài dùng tình huống thực hành **`kiem-thu-ghep-tran` – “Từ hàng chờ đến phiên chơi hai người”** do nhóm cung cấp; mọi ngưỡng trong tình huống đều do nhóm thử đặt, không phải SLA hoặc giá trị mặc định của Unity.

Các khái niệm áp dụng rộng cho Unity multiplayer; ví dụ tập trung vào **Netcode for GameObjects (NGO)** và Unity Transport. API **Multiplayer Services Sessions, Matchmaker, Relay, Authentication** có thể khác theo phiên bản/package và cách cấu hình network handler, vì vậy các đoạn kết nối dịch vụ bên dưới được trình bày qua **adapter** thay vì giả định một lời gọi SDK luôn khởi động NGO giống nhau.

## 1. Tách ghép trận, phiên, Relay và gameplay thành bốn lớp

Bốn thành phần trả lời **bốn câu hỏi khác nhau**:

| Lớp | Câu hỏi | Kết quả không được hiểu nhầm |
| --- | --- | --- |
| **Matchmaker / queue** | G01 và G02 có phù hợp chế độ, giao thức, chơi chéo, khu vực không? | “Đã tìm được trận” **chưa** có nghĩa đã nối mạng |
| **Session / lobby metadata** | Ai thuộc phiên, ai là chủ, phiên đang chờ hay đã đóng, mã mời còn dùng được không? | Membership **chưa** bảo đảm Relay/NGO kết nối |
| **Relay / transport** | Các tiến trình trao đổi packet qua đường nào? | Đường truyền thông **chưa** đồng nghĩa client được duyệt và spawn |
| **NGO / game state** | Ai là host/server/client, có `NetworkObject` nào, điểm chung và scene nào là authoritative? | `StartClient()` trả true **chưa** có nghĩa world đã đồng bộ xong |

Luồng tham khảo khi **tự điều phối**:

```text
G01 + G02 (party)
   │ một yêu cầu tìm trận active cho cả nhóm
   ▼
Matchmaker: mode + protocol + cross-play + RTT policy
   │ đề xuất match/assignment (gắn requestId)
   ▼
Session: mã phiên, membership, host, expiration
   │ trạng thái phiên hợp lệ
   ▼
Relay: host allocation; client join code/endpoint hợp lệ
   │ cấu hình UnityTransport trước NGO Start
   ▼
NGO: StartHost / StartClient → connection approval
   │ đồng bộ scene, NetworkObject, score baseline
   ▼
GameplayReady: cả hai thấy cùng matchId, shared score
```

**Lưu ý về thứ tự:** đây là sơ đồ trách nhiệm, không phải quy trình API cố định. Một phiên bản Sessions có **network handler tự thiết lập Relay và khởi động NGO** khi create/join. Khi chọn đường ấy, code gameplay **không được gọi thêm `StartHost()`/`StartClient()`**. Nếu chọn đường thủ công, **một coordinator duy nhất** chịu trách nhiệm gọi Start sau khi adapter cấu hình transport.

### 1.1. Có ba loại “mã”, không thay thế cho nhau

- **Queue request ID / ticket ID:** nhận diện một lượt yêu cầu tìm trận, dùng để chống kết quả đến muộn hoặc hủy nhầm.
- **Session ID / session join code:** nhận diện một phiên/mã mời trong dịch vụ session; có thể hết hạn hoặc phiên bị đóng.
- **Relay join code / allocation data:** dữ liệu để một client tham gia đường Relay của host theo SDK được sử dụng; không tự động giống session code.

Không truyền thẳng session code vào API Relay rồi đoán SDK sẽ tự hiểu; chỉ dùng mã đúng **lớp phát hành ra nó**. Khi SDK cấp một join code mới sau reconnect/host restart, code cũ có thể không còn dùng được. **Không tự đặt thời hạn cố định cho mã Relay** nếu SDK không công bố thời hạn đó; xử lý chính xác trạng thái **invalid/expired/not found/permission denied** trả về từ tầng tương ứng.

### 1.2. Hai cách bố trí hai người chơi

**Bài thử 1 – listen host + remote client:** G01 trên PC chạy `StartHost` (vừa là server vừa là client local); G02 trên điện thoại chạy `StartClient` qua Relay. Có **hai người chơi**, nhưng chỉ **một tiến trình client từ xa**; Host tự chứa local player.

**Bài thử 2 – dedicated server + hai remote clients:** một server riêng chạy `StartServer`, G01 PC và G02 phone đều chạy `StartClient`. Có **ba tiến trình** độc lập; đây là bài kiểm tra tốt hơn để phát hiện lỗi quyền sở hữu và đồng bộ. Server có thể dùng đường kết nối trực tiếp phù hợp hoặc Relay nếu stack/version hỗ trợ phương án đó: **không mặc định dedicated server được cấu hình hệt listen-host Relay**.

## 2. Chọn một hướng Netcode để thử

Trong Unity có các hướng thiết kế dữ liệu và quyền điều khiển khác nhau. Hai lựa chọn đáng phân biệt trong bài là **Netcode for GameObjects (NGO)** và **Netcode for Entities** (một hệ thống gắn với Entities/DOTS, thường dùng khái niệm ghost). Chúng **không phải hai API có thể thay thế bằng cách đổi một class**.

| Tiêu chí | Netcode for GameObjects | Netcode for Entities |
| --- | --- | --- |
| Biểu diễn người chơi | GameObject/prefab với `NetworkObject`, `NetworkBehaviour` | Entity/components, ghost prefab và systems |
| Điều khiển | Thường xác định owner bằng `OwnerClientId`/`IsOwner`; server kiểm tra request rồi thay state | Các mô hình ownership/prediction theo GhostOwner, command và tick simulation của Entities version |
| Đồng bộ | `NetworkVariable`, RPC và NetworkTransform/cơ chế phù hợp; server quản lý spawn | Ghost snapshots, replicated components và prediction/interpolation theo hệ thống Entities |
| Tích hợp scene/MonoBehaviour | Thuận tiện với prefab, Animator, uGUI, AudioSource có sẵn | Cần pipeline baking/authoring, chuyển đổi dữ liệu và systems |
| Cần quan tâm | Vòng đời NetworkManager, owner/authority, network prefab, scene sync | Tick/prediction, ghost ownership, conversion/baking, data locality |
| Phù hợp demo này | **Chọn** vì hai avatar và score chung dễ quan sát | Để so sánh kiến trúc, không triển khai song song trong bài lab |

**Quyết định:** dùng **NGO** cho workshop với một prefab `PlayerAvatar`, một `NetworkObject` ở root, thành phần điều khiển chỉ mở cho chủ sở hữu, và **shared score do server giữ**. Bài không tạo bản thứ hai bằng Netcode for Entities. Điều này tránh vừa viết một luồng theo `NetworkBehaviour` vừa giả định ghost snapshot/ownership tự tương thích.

### 2.1. Tách điều khiển cục bộ khỏi trạng thái chung

Ví dụ với NGO:

```text
G01 PC (IsOwner của avatar 01) ── input ──► Server
G02 Phone (IsOwner của avatar 02) ─ input ─► Server
                                               │
                                        validate + simulate
                                               │
                          sharedMatchId + sharedScore + state
                                               │
                NGO replication ───────────────┼──────────────► G01/G02
```

- **Camera, Input System action maps, HUD cá nhân** chỉ bật cho local owner. Không bật camera trên tất cả bản sao của một prefab player.
- **Score chung, trạng thái trận, kết quả hoàn thành** do server quyết định; client không được gửi một số điểm tùy ý để ghi thẳng lên mọi máy.
- **Định danh trận** phải có nguồn server và được ghi cùng score khi reconnect, không lấy từ tên scene hoặc mã phòng hiển thị cũ.
- Khi G02 reconnect, client có thể được cấp **client ID mới**. Muốn trả lại đúng avatar/tiến trình, server phải gắn **account/player identity đã xác thực** với seat/session, không coi client ID tồn tại vĩnh viễn.

## 3. Cấu hình Relay và NGO cho bài lab

### 3.1. Project và scene tối thiểu

1. Trong Package Manager, chọn bộ phiên bản tương thích: **Netcode for GameObjects**, **Unity Transport**, và các gói **Multiplayer Services/Relay/Authentication/Matchmaker** thực sự cần. Phiên bản API và mô hình Sessions network handler phải được kiểm tra trong project.
2. Tạo scene `Bootstrap` với đúng **một** root `SessionNetworkRoot` chứa `NetworkManager`, `UnityTransport` và một coordinator điều phối start/stop. Giữ root xuyên scene nếu dùng `DontDestroyOnLoad`; **không đặt bản sao** trong `Lobby`/`Arena`.
3. Tạo `PlayerAvatar` prefab có `NetworkObject`; khai báo trong danh sách prefabs mà phiên bản NGO sử dụng. Tách local camera/input khỏi các thành phần chạy trên mọi bản sao.
4. Tạo `Lobby` và `Arena` (đưa vào build); chọn chính sách **NGO Network Scene Management** nếu server điều phối load scene. Không để client tự load scene mạng rồi giả định các network objects sẽ đồng bộ.
5. Định nghĩa dữ liệu trạng thái chung có **matchId, score, phase** do server ghi và gửi snapshot cho người vào lại. Một chuỗi join code trong UI **không** thay cho matchId authoritative.
6. Bố trí một `Session/MatchmakingCoordinator` thuộc game-level service: UI gửi Create/Join/Cancel/Leave; coordinator kiểm tra state và đi qua đúng adapter.
7. Trên PC host và điện thoại, xác nhận **Input System**, camera owner, đồ họa, âm thanh và application pause/resume; một nút Join được bấm không có nghĩa transport hoàn tất.

**Kết nối trực tiếp trên LAN** có thể dùng địa chỉ IP/port của server nhưng **không phải bài kiểm tra Relay**. Với Relay, Host tạo allocation và lấy join code từ dịch vụ, Client join allocation, cả hai cấu hình `UnityTransport` bằng dữ liệu Relay thích hợp trước khi Start NGO. **Đừng đưa `127.0.0.1` vào transport của Client và gọi đó là Relay.**

### 3.2. Chuỗi Host và Client trong cách tự điều phối

```text
HOST / G01:
  Authenticate (nếu dịch vụ yêu cầu)
  → Xác nhận session/assignment hiện hành
  → Create Relay allocation đủ số peer
  → Nhận Relay join code
  → Cấu hình UnityTransport với Relay server data
  → StartHost() ĐÚNG MỘT LẦN
  → Chờ NGO host/server ready và player local spawned
  → Publish thông tin mời theo policy
  → Chờ G02 approved/synchronized
  → GameplayReady

CLIENT / G02:
  Authenticate
  → Kiểm tra phiên và mã mời còn hợp lệ
  → Join Relay allocation bằng Relay join code tương ứng
  → Cấu hình UnityTransport với dữ liệu trả về
  → StartClient() ĐÚNG MỘT LẦN
  → Chờ OnClientConnectedCallback / approval
  → Chờ scene + player + match state baseline
  → GameplayReady
```

Đây là luồng **manual adapter**, không phải khẳng định một SDK chỉ có đúng những phương thức này. Nếu dùng **Sessions + NGO network handler tự động**, Host gọi API tạo phiên của handler và Client gọi API join phiên; **handler** sở hữu ConfigureTransport/Start. Tránh double-start do menu hoặc code ghép trận tự gọi Start sau khi handler đã làm.

**Không bật GameplayReady chỉ vì `StartClient()` trả true**, vì đó có thể mới là giai đoạn bắt đầu kết nối. Khi kết nối bị từ chối bởi version mismatch, approval, authentication hoặc session đã đóng, client phải quay lại trạng thái lỗi/cho thử lại.

## 4. Mã tham gia hết hiệu lực: đường về sảnh phải rõ

Một lời mời có thể trở nên vô hiệu khi: Host kết thúc phòng, allocation không còn sử dụng được, session bị đóng/hết thời hạn, người chơi bị từ chối quyền tham gia hoặc mã nhập sai. Phân loại lỗi theo lớp:

| Tầng báo lỗi | Ví dụ điều kiện | UI/ứng dụng nên làm |
| --- | --- | --- |
| **Session** | Session ID/code không còn tồn tại, đã đóng hoặc không được phép join | Không nối transport; báo “Phòng không còn khả dụng”; quay lại Lobby |
| **Relay** | Join code/allocation không còn hợp lệ | Không gọi `StartClient` bằng cấu hình cũ; giải phóng trạng thái chuẩn bị, yêu cầu lời mời mới |
| **NGO transport/approval** | Start thất bại, timeout hoặc server từ chối | Stop/cleanup theo SDK; không spawn avatar local tùy ý |
| **Gameplay sync** | Connected nhưng không nhận được match baseline kịp hạn | Bỏ trạng thái ready, resync hoặc rời phiên theo policy |

Không coi mọi exception là “mã hết hạn”: mất mạng, rate limit và lỗi dịch vụ tạm thời có thể cần xử lý khác. Adapter dịch **lỗi cụ thể của SDK** thành các loại nội bộ `CodeExpired`, `PermissionDenied`, `TransientNetworkError`, `VersionMismatch`, tránh viết UI phụ thuộc trực tiếp chuỗi exception vốn có thể đổi theo locale/version.

### 4.1. Mã hết hạn không được âm thầm vào phòng khác

Quy trình đề xuất:

1. Nhận mã, gắn với **joinAttemptId** và **session generation**.
2. Nếu session/code bị xác định hết hiệu lực, **đánh dấu attempt kết thúc**, bỏ metadata/Relay preparation thuộc attempt đó.
3. Không retry mã cũ vô hạn; không tự tạo phòng mới hoặc thay session ID mà không có ý định rõ của người chơi.
4. Chuyển UI về **Lobby**, giữ group/party hiện tại theo quy ước bài.
5. Cho phép lấy mã mới hoặc tìm trận lại qua một **request ID mới**, chỉ sau khi request trước đã đóng/được thay thế nguyên tử tại server.
6. Nếu callback “join thành công” của attempt cũ đến muộn, kiểm tra attempt ID/generation rồi **bỏ qua và dọn tài nguyên phát sinh**, tuyệt đối không chuyển scene ngoài ý muốn.

Một mã join code có thể được chia sẻ trong chat/screenshot nên không được coi là bằng chứng người chơi có quyền. Session/provider/server vẫn phải xác minh membership, giao thức, account hoặc điều kiện vào trận theo chính sách.

### 4.2. Chống callback đến muộn

```text
Attempt J-101: Join(code-old)
   │ người chơi Cancel/CodeExpired
   ▼
Marked terminal + cleanup, lobby ready

Attempt J-102: Join(code-new)
   │
   ├─ response từ J-101 đến muộn → IGNORE + RELEASE
   └─ response từ J-102 hợp lệ → configure Relay, StartClient
```

**Token hủy ở client chỉ là cơ chế hợp tác**, không chắc request đã dừng phía server hoặc SDK. Cần **mã request + generation**, và server/provider có trạng thái hủy/leave/idempotency để không giữ session thừa. Không chỉ kiểm tra một bool `isJoining` sau khi hủy vì callback cũ có thể đến lúc một request mới đã bắt đầu.

## 5. Chủ phòng rời: kết thúc phiên, không tự host migration

Trong **bài mô phỏng này**, quy ước là: **nếu chủ phòng rời trước khi cả hai sẵn sàng, phiên kết thúc và người còn lại về sảnh**. Không tự gán G02 thành Host mới; không tự tách party; lời mời cũ bị xem là không còn hợp lệ.

```text
Session S-01: Host G01 + Member G02 (chưa GameplayReady)
   │ G01 rời
   ▼
Server/provider đánh dấu SessionClosing → Closed
   ├─ vô hiệu đường join/mời theo khả năng dịch vụ
   ├─ NGO Host Shutdown / Relay allocation hết dùng
   ├─ G02 nhận disconnect hoặc session closed
   ├─ G02 hủy pending join, clear match baseline
   └─ G01/G02 trở về Lobby (party giữ hay rời tùy quy tắc party)
```

**Relay không tự thay thế Host khi listen-host rời**, và `NetworkManager.Shutdown()` không mặc nhiên xóa metadata session trên dịch vụ. Coordinator phải dọn **cả NGO/transport và membership/session** theo đúng thứ tự/phương thức SDK. Kết thúc phiên **không tương đương giải tán nhóm bạn**: group G01+G02 có thể còn trong sảnh, nhưng không còn match/session đang chạy.

Nếu người chơi bấm lại lời mời cũ, yêu cầu phải bị từ chối rõ (session closed/code expired). Không tái dùng world state cũ hoặc tự mở phiên mới theo code cũ.

### 5.1. Reconnect thuộc phiên đang tồn tại, không phải phép hồi sinh phiên đã đóng

Khi Host vẫn sống và **G02 mất mạng ngắn**, sản phẩm có thể cho reconnect vào **cùng matchId** trong grace period, sau xác thực và full state resync. Cần:

- Xác thực lại đúng người chơi; không tin client tự khai `clientId` cũ.
- Đối chiếu session còn `Active`, người chơi còn seat/permission, token chưa hết hạn.
- Thiết lập transport hợp lệ, reconnect NGO, chờ approval và nhận **matchId/score** authoritative.
- Reset dự đoán/interpolation, bỏ sự kiện/NetworkObjects cũ để không nhân avatar.
- Chỉ vào trận khi ba nhật ký **server, G01, G02** cùng cho thấy matchId/score đã nhất quán.

Nếu Host đã rời khiến session bị đóng, G02 **không reconnect** vào match cũ: về Lobby và nhận thông báo. Một hệ thống dedicated server có thể không bị ảnh hưởng khi một client rời; đó là khác biệt giữa hai topology chứ không phải lỗi NGO.

## 6. Ghép trận: một party chỉ có một yêu cầu còn hiệu lực

Tình huống `kiem-thu-ghep-tran` yêu cầu **một nhóm bạn chỉ được có một yêu cầu tìm trận còn hiệu lực**. Đây là bất biến **của server/coordinator**, không chỉ là việc disable nút UI.

### 6.1. Bộ điều kiện đủ để ghép

Theo dữ kiện bài thực hành, hai người chỉ được ghép nếu:

1. **Cùng chế độ chơi**.
2. **Cùng giao thức** (protocol version tương thích theo quy tắc đề).
3. **Cả hai đều đồng ý chơi chéo**.
4. Có ít nhất một **khu vực mà cả hai đo RTT dưới 120 ms**.
5. Party chưa có một ticket active khác; không tự tách thành hai ticket sau timeout.

Điều kiện khu vực dùng dấu **dưới**: `latencyG01 < 120 && latencyG02 < 120`, không phải chỉ trung bình dưới 120. Khi nhiều khu vực cùng hợp lệ, nhóm có thể định nghĩa thêm tiêu chí như tối thiểu hóa **RTT tệ nhất** và ưu tiên cố định để hòa điểm; đó là **gợi ý thiết kế**, không phải luật đã được cho trong dữ kiện.

### 6.2. State machine của một request

```text
IDLE
  │ Start(req-001), server nhận ticket duy nhất cho party
  ▼
SEARCHING
  ├─ MatchReady(req-001) đúng id, còn hợp lệ ─► MATCHED
  ├─ Cancel được yêu cầu ─────────────────────► CANCEL_PENDING
  └─ Deadline đạt (30 s ở N4) ────────────────► CANCEL_PENDING
                                                    │
                       server ack terminal / atomic replacement
                                                    ▼
                                                   IDLE
                                                    │
                                     Retry(req-002) có id mới
                                                    ▼
                                                SEARCHING
```

**Không cho retry tạo ticket thứ hai khi ticket cũ vẫn active ở Matchmaker.** Nếu server không trả hủy ngay, UI có thể hiển thị “Đang kết thúc tìm trận” và giữ yêu cầu thử lại ở hàng đợi **cục bộ**, hoặc dùng API **atomic replace/unique active-ticket constraint** do backend hỗ trợ. Hai mã khác nhau chỉ là bằng chứng hai **attempt**, không cho phép chúng đồng thời còn hiệu lực.

Khi Cancel và MatchReady xảy ra sát nhau, **server** cần một quyết định nhất quán (cancel thắng hoặc match đã commit) cùng cleanup/compensation; client vẫn không vào phòng khi **ý định hiện hành đã hủy**. Nếu match đã tạo session nhưng client từ chối vì kết quả trễ, coordinator phải **leave/close orphan session** theo chính sách, không chỉ bỏ UI popup rồi để tài nguyên chạy nền.

## 7. Ví dụ C#: chặn kết quả ghép trận đến muộn

`MatchRequestGate` là mã C# thuần, dễ unit test. Nó giữ **một ticket hiện hành**, deadline và trạng thái chờ xác nhận hủy. Nó **không phải Matchmaker SDK**: server vẫn phải thực thi ràng buộc duy nhất và hủy/release thật sự. Đặt class trong assembly runtime, rồi để coordinator gọi từ callback SDK.

### 7.1. MatchRequestGate.cs

```csharp
using System;

public enum MatchRequestPhase
{
    Idle,
    Searching,
    CancelPending,
    Matched
}

public sealed class MatchRequestGate
{
    public MatchRequestPhase Phase { get; private set; } =
        MatchRequestPhase.Idle;

    public string ActiveId { get; private set; }
    public long Generation { get; private set; }
    public double DeadlineSeconds { get; private set; }

    public bool TryStart(
        string requestId, double nowSeconds, double timeoutSeconds)
    {
        if (Phase != MatchRequestPhase.Idle ||
            string.IsNullOrWhiteSpace(requestId) ||
            timeoutSeconds <= 0 ||
            double.IsNaN(nowSeconds) ||
            double.IsInfinity(nowSeconds))
            return false;

        // Không tự tái sử dụng requestId: backend cần định danh
        // duy nhất theo party/user và khóa idempotency.
        ActiveId = requestId;
        Generation++;
        DeadlineSeconds = nowSeconds + timeoutSeconds;
        Phase = MatchRequestPhase.Searching;
        return true;
    }

    public bool RequestCancel(string requestId)
    {
        if (Phase != MatchRequestPhase.Searching ||
            !string.Equals(
                ActiveId, requestId, StringComparison.Ordinal))
            return false;

        Phase = MatchRequestPhase.CancelPending;
        return true; // Coordinator phải gửi cancel tới server.
    }

    public bool CheckTimeout(double nowSeconds)
    {
        if (Phase != MatchRequestPhase.Searching ||
            nowSeconds < DeadlineSeconds)
            return false;

        Phase = MatchRequestPhase.CancelPending;
        return true; // Chưa được tạo ticket mới trước server ack.
    }

    public bool TryAcceptMatch(
        string requestId, long generation, double nowSeconds)
    {
        if (Phase != MatchRequestPhase.Searching ||
            nowSeconds >= DeadlineSeconds ||
            generation != Generation ||
            !string.Equals(
                ActiveId, requestId, StringComparison.Ordinal))
            return false;

        Phase = MatchRequestPhase.Matched;
        return true;
    }

    public bool CompleteTerminal(string requestId)
    {
        if (Phase != MatchRequestPhase.CancelPending ||
            !string.Equals(
                ActiveId, requestId, StringComparison.Ordinal))
            return false;

        ActiveId = null;
        DeadlineSeconds = 0;
        Phase = MatchRequestPhase.Idle;
        return true;
    }

    public void LeaveCompletedMatch()
    {
        if (Phase != MatchRequestPhase.Matched)
            return;

        ActiveId = null;
        DeadlineSeconds = 0;
        Phase = MatchRequestPhase.Idle;
    }
}
```

**Ý nghĩa:** `CancelPending` không có nghĩa server đã dừng queue. `CompleteTerminal` chỉ được gọi sau khi backend **xác nhận request đã kết thúc** hoặc coordinator đã thực hiện phép thay thế nguyên tử được backend hỗ trợ. Nếu kết quả match đến sau Cancel, `TryAcceptMatch` trả false. Nhưng tầng integration **vẫn phải xử lý session/match đã lỡ tạo** bằng leave/cleanup/idempotent resolve, không được lấy giá trị false làm bằng chứng server không có orphan.

**Điểm giới hạn:** class cho phép mã `requestId` trùng nhau ở hai lần khác nhau nếu caller cố tình truyền; production phải sinh ID unique và ràng buộc theo party. `Generation` giúp phân biệt callback của từng lượt ngay cả khi adapter bị lỗi tái dùng ID. Class này cũng không biết membership/cross-play; validation đó thuộc Matchmaker/back-end. Deadline truyền vào là **thời gian monotonic** do coordinator cung cấp; trong Unity dùng thời gian không bị `Time.timeScale` làm dừng hoặc timestamp/timer từ backend thích hợp, không dựa vào `Time.time` khi game pause.

### 7.2. Dùng gate trong MonoBehaviour coordinator

Ví dụ tích hợp **mang tính sơ đồ**, các hàm `matchmaker.CancelTicketAsync`, `leaveOrphanSessionAsync` bên dưới là tên giả định của **adapter dự án**, không phải API Unity Matchmaker có sẵn:

```csharp
// Các đoạn chính của SessionCoordinator (pseudocode C#):
var gate = new MatchRequestGate();

void Search(string requestId, double now)
{
    if (!gate.TryStart(requestId, now, timeoutSeconds: 30))
        return; // Không tạo request active thứ hai.

    // Gửi tới backend: partyId + requestId + mode
    // + protocolVersion + crossPlay + RTT per region.
    // Chỉ một coordinator được phát lệnh này.
}

void OnUserCancel(string requestId)
{
    if (!gate.RequestCancel(requestId)) return;

    // Gửi hủy cho backend; chờ ack terminal.
    // Không StartClient hoặc rời party ngoài ý muốn.
}

void OnMatchFound(string requestId, long generation, double now)
{
    if (!gate.TryAcceptMatch(requestId, generation, now))
    {
        // Không join; yêu cầu backend dọn nếu kết quả
        // đã tạo room/Relay allocation của attempt cũ.
        return;
    }

    // Chỉ tiếp tục create/join session theo match assignment
    // hợp lệ và phân quyền host/client.
}
```

**Đừng gọi `TryAcceptMatch` rồi quên kiểm tra trạng thái ticket phía server**: backend vẫn phải quyết định ticket đã commit cho party hợp lệ và trạng thái request không bị cancel/replaced. Trong project thật, callback đến từ worker thread phải được dispatch về Unity main thread trước khi chạm `MonoBehaviour`, scene hoặc UI.

### 7.3. Một số test cho gate

Các ca test dùng NUnit/Unity Test Framework; không cần kết nối thật:

```csharp
using NUnit.Framework;

public sealed class MatchRequestGateTests
{
    [Test]
    public void CancelAt15_LateMatchAt17_CannotJoin()
    {
        var gate = new MatchRequestGate();

        Assert.IsTrue(gate.TryStart("req-N3-001", 0, 30));
        long generation = gate.Generation;

        Assert.IsTrue(gate.RequestCancel("req-N3-001"));
        Assert.IsFalse(gate.TryAcceptMatch(
            "req-N3-001", generation, 17));

        // Server đã xác nhận request kết thúc.
        Assert.IsTrue(gate.CompleteTerminal("req-N3-001"));
        Assert.AreEqual(MatchRequestPhase.Idle, gate.Phase);
    }

    [Test]
    public void Timeout30_Retry31_RequiresTerminalAck()
    {
        var gate = new MatchRequestGate();

        Assert.IsTrue(gate.TryStart("req-N4-001", 0, 30));
        long firstGeneration = gate.Generation;

        Assert.IsTrue(gate.CheckTimeout(30));
        Assert.IsFalse(gate.TryStart("req-N4-002", 31, 30));

        // Backend ack terminal cho req-001 trước khi retry.
        Assert.IsTrue(gate.CompleteTerminal("req-N4-001"));
        Assert.IsTrue(gate.TryStart("req-N4-002", 31, 30));

        Assert.IsFalse(gate.TryAcceptMatch(
            "req-N4-001", firstGeneration, 31));
        Assert.AreEqual("req-N4-002", gate.ActiveId);
    }
}
```

Đây là unit test cho **thứ tự chuyển trạng thái**. Test integration còn phải chứng minh backend không giữ hai ticket cho cùng party, không có room mồ côi sau Cancel/Timeout và không tự chia G01–G02 thành hai hàng đợi.

## 8. Nối Relay an toàn: adapter, mã cũ và callback

Một adapter thường có hai trách nhiệm:

- **Resolve/Prepare:** xác minh mã phiên/Relay code, lấy dữ liệu connection và kiểm tra **request/session generation** hiện hành.
- **Connect/Observe:** cấu hình UnityTransport, gọi NGO start **nếu coordinator là owner**, đợi connection approval và world sync; theo dõi disconnect/leave.

Khung diễn đạt, **pseudocode** không phụ thuộc SDK:

```csharp
async Task JoinFromLobbyAsync(
    string code, long attemptGeneration,
    CancellationToken cancelToken)
{
    // 1. Phân loại mã đang dùng: session code hay Relay join code.
    // 2. Resolve với dịch vụ ĐÚNG LOẠI mã.
    var preparation = await relayAdapter.PrepareAsync(
        code, cancelToken);

    // 3. Chặn kết quả đến muộn, kể cả khi cancelToken
    // đã bị bỏ qua bởi một thao tác SDK.
    if (!IsCurrentAttempt(attemptGeneration))
    {
        await preparation.ReleaseAsync();
        return;
    }

    // 4. Chỉ coordinator manual được cấu hình transport
    // và StartClient; SDK auto-handler không đi qua đây.
    preparation.ApplyTo(unityTransport);

    if (!networkManager.StartClient())
    {
        await StopAndReleaseAsync(preparation);
        ShowLobbyError("Không khởi động được kết nối");
        return;
    }

    // 5. Đợi NGO approved + player/world baseline;
    //    không dùng StartClient() == true làm GameplayReady.
    await WaitForNgoAndWorldReadyAsync(cancelToken);

    // 6. Kiểm tra attemptGeneration lần cuối
    //    trước khi chuyển sang scene gameplay.
}
```

**Các tên `relayAdapter`/`WaitForNgoAndWorldReadyAsync` là contract minh họa do dự án phải hiện thực**, không phải lớp có sẵn trong Unity. Khi ánh xạ sang SDK thật, kiểm tra return type, exception/result code, việc release allocation, platform transport protocol (UDP/DTLS/WSS...) và quyền điều phối của Sessions network handler.

### 8.1. Callback NGO và khi Host đóng phiên

Ví dụ một observer nhỏ dùng **NGO** để phát hiện local client bị mất kết nối; nó **không tự start** mạng:

```csharp
using System;
using Unity.Netcode;
using UnityEngine;

public sealed class NgoConnectionObserver : MonoBehaviour
{
    [SerializeField] private NetworkManager manager;

    public event Action LocalClientDisconnected;

    private void Awake()
    {
        if (manager == null)
            manager = NetworkManager.Singleton;
    }

    private void OnEnable()
    {
        if (manager != null)
            manager.OnClientDisconnectCallback += HandleDisconnect;
    }

    private void OnDisable()
    {
        if (manager != null)
            manager.OnClientDisconnectCallback -= HandleDisconnect;
    }

    private void HandleDisconnect(ulong clientId)
    {
        if (manager == null) return;

        // Chỉ client thường; dedicated server và host phải
        // có luồng chủ động close session của mình.
        if (!manager.IsServer &&
            clientId == manager.LocalClientId)
        {
            LocalClientDisconnected?.Invoke();
        }
    }
}
```

Coordinator nhận event và quyết định: với phiên còn sống, có thể bắt đầu reconnect; nếu session đã đóng hoặc Host rời theo **N5**, **không retry mã cũ**. Đừng để observer tự xóa party, tự tạo session mới hoặc gọi `StartClient` trong `OnClientDisconnectCallback`.

**Lifecycle:** nếu `NetworkManager` được tạo muộn hơn `Awake` của observer, cần inject manager/đăng ký lúc network bootstrap sẵn sàng thay vì trông vào `Singleton` null. Nếu manager đổi instance sau teardown, phải unsubscribe manager cũ và đăng ký lại manager mới. Với root sống lâu, xử lý UI event subscription theo `OnEnable/OnDisable` để tránh callback trùng khi đổi scene.

## 9. Thực hành có dữ kiện: “Từ hàng chờ đến phiên chơi hai người”

**Mã tình huống: `kiem-thu-ghep-tran`.** Bài dưới đây dùng **toàn bộ dữ kiện của nhóm thử**; không cộng dồn các ca N1–N5 thành một lượt chơi liên tiếp. Mỗi ca là một tình huống cần đánh giá riêng, trừ khi yêu cầu ghi rõ việc thử lại trong chính ca đó.

G01 và G02 muốn chơi co-op từ **máy tính và điện thoại**. Một party chỉ có **một yêu cầu tìm trận còn hiệu lực**. Matchmaker chỉ ghép nếu hai người **cùng chế độ, giao thức và đều bật chơi chéo**. Khu vực phải có RTT **dưới 120 ms đối với từng người**, ưu tiên khu vực gần phù hợp. **Không tự tách party** khi request hết hạn.

### 9.1. Năm ca kiểm thử N1–N5

| Ca | Dữ kiện | Điều cần xác minh |
| --- | --- | --- |
| **N1** | Cùng giao thức **7**, cả hai bật cross-play; khu vực **Đông** có RTT **42 ms (G01)** và **90 ms (G02)**; **Tây** có **130 ms (G01)** và **25 ms (G02)** | Chọn khu vực thỏa **cả hai** điều kiện dưới 120 ms |
| **N2** | Điện thoại chỉ hỗ trợ **giao thức 6** trong trường hợp phía còn lại yêu cầu giao thức 7 | Thông báo không tương thích và yêu cầu cập nhật; **không vào phòng** |
| **N3** | **G02 hủy ở giây 15**, kết quả ghép thành công đến muộn **giây 17** | Không tự chuyển vào phòng; xử lý orphan room/ticket nếu đã tạo |
| **N4** | Hết thời gian tìm **giây 30**; bấm thử lại **giây 31** | Ghi hai request ID khác nhau, đảm bảo request cũ đã terminal hoặc được thay thế nguyên tử |
| **N5** | Chủ phòng rời **trước khi cả hai sẵn sàng**; lời mời cũ được mở lại | Theo quy ước bài: đóng phiên, người còn lại về Lobby, code cũ không join được |

**Bảng số liệu tải đo từ cùng bài thực hành:**

| Đợt | Số phòng đang hoạt động | Trung vị chờ ghép | Nối lại thành công |
| --- | ---: | ---: | ---: |
| Tải thấp | **20** | **8 giây** | **19/20** |
| Tải cao | **80** | **22 giây** | **34/40** |

Ngưỡng nhóm thử là **trung vị thời gian chờ không quá 20 giây** và **tỷ lệ nối lại ít nhất 90%**. Đây là **hai điều kiện độc lập**; một đợt cần đạt cả hai mới PASS theo tiêu chí này. Không dùng p50 của frame time thay cho **trung vị thời gian ghép trận**.

### 9.2. Nhiệm vụ thực hành

1. **Vẽ kiến trúc:** phân vai Matchmaker, Session, Relay, NGO, nơi lưu matchId/score authoritative; nêu hai ranh giới “đã join session nhưng chưa connect NGO” và “NGO connected nhưng chưa GameplayReady”.
2. **Chọn Netcode:** so sánh cách biểu diễn avatar và quyền điều khiển trong NGO với Netcode for Entities. Chọn **một hướng** triển khai demo và nêu vì sao.
3. **Đánh giá N1–N2:** chọn vùng, kiểm tra protocol/cross-play/mode và nêu thông báo đúng cho điện thoại protocol 6.
4. **Đánh giá N3:** mô tả state ở giây 15, xử lý callback giây 17 và biện pháp không để lại match/session thừa.
5. **Đánh giá N4:** tự ghi **hai mã request khác nhau** (ví dụ `req-N4-001` và `req-N4-002`) và giải thích thứ tự server cancel/terminal/retry tại giây 30–31.
6. **Đánh giá N5:** Host rời trước ready; nêu cách đóng NGO/Relay/session, vô hiệu lời mời và đưa G02 về sảnh **mà không tự tách nhóm**.
7. **Tính số liệu:** tỷ lệ reconnect ở tải thấp/cao, chênh lệch điểm phần trăm và điều kiện PASS/FAIL của từng đợt; nêu đo đạc tiếp theo trước khi quy nguyên nhân.
8. **Chạy LAN/Relay:** thử G01 làm Host PC, G02 làm Client điện thoại; phân biệt mã session với Relay join code, ghi trạng thái trước/sau `StartClient()` và khi world ready. Dùng **mã phiên hết hiệu lực** để kiểm tra đường quay về sảnh.
9. **Chạy dedicated:** chạy lại với **một server riêng và hai client**; test G02 mất mạng, reconnect và đối chiếu **matchId/score trên ba nhật ký** server, G01 và G02. Không coi client ID cũ là identity bền vững.
10. **Viết báo cáo:** ghi mỗi request ID chỉ một lần trong tính số liệu cuối, trạng thái terminal của request cũ và bất kỳ cleanup/timeout lỗi nào. Không nhập các ca N1–N5 vào một giao dịch duy nhất.

### 9.3. Tự đối chiếu và lời giải

**N1 – khu vực:** Đông hợp lệ vì `42 < 120` và `90 < 120`. Tây **không hợp lệ** vì `130 >= 120` đối với G01, dù G02 chỉ 25 ms. **Chọn Đông**. Không lấy trung bình của hai RTT ở Tây để cứu một vùng không đạt cho một người.

**N2 – giao thức:** khi phiên/đối tác cần protocol 7 nhưng điện thoại chỉ có protocol 6, **không vào phòng**. Thông báo phiên bản giao thức không tương thích, hướng dẫn cập nhật client trước khi tham gia; không lặng lẽ thử kết nối Relay rồi bỏ qua mismatch của gameplay protocol.

**N3 – Cancel đến trước MatchReady:** giây 15 chuyển yêu cầu hiện hành thành `CancelPending` và gửi cancel đúng request ID lên backend. Kết quả đến giây 17 bị **từ chối bởi request ID/generation và trạng thái hiện hành**; không chuyển scene/khởi động NGO. Nếu match/session đã tạo trên server, dùng thao tác cancel/leave/close theo contract và reconciliation để **không có phiên mồ côi**. G02 vẫn ở sảnh/party theo quy ước.

**N4 – timeout và retry:** ví dụ `req-N4-001` hết hạn ở **giây 30** và được gửi cancel/mark terminal; `req-N4-002` là request **mới** được người chơi yêu cầu ở **giây 31**. Chỉ cho phép start `req-N4-002` nếu backend đã kết thúc `req-N4-001` hoặc hỗ trợ **thay thế nguyên tử**, vì bất biến là không có hai ticket active cho một party. Nếu ack chưa về, **giữ retry pending trong UI**, không tạo song song hai ticket. Kết quả muộn của `req-N4-001` phải bị từ chối/dọn, không tính lại như một match thành công.

**N5 – Host rời:** theo quy ước của bài, phiên kết thúc **ngay trong trạng thái chưa cả hai ready**, G02 về Lobby và mã mời cũ bị từ chối. Coordinator đóng session/membership và xử lý NGO/Relay teardown theo contract, không host migration tự phát, không split party. Thử lại code cũ phải cho thông báo “phiên không còn khả dụng”, không tạo một trận mới ngoài ý muốn.

**Số liệu tải:**

- Tải thấp: `19 / 20 × 100% = 95%` nối lại thành công; median **8 giây** ≤ 20 giây → **PASS cả hai** ngưỡng.
- Tải cao: `34 / 40 × 100% = 85%` nối lại thành công; median **22 giây** > 20 giây và 85% < 90% → **FAIL cả hai** ngưỡng.
- Tỷ lệ reconnect giảm `95% − 85% = 10 điểm phần trăm` (không gọi là “giảm 10% tương đối”); số phòng tăng từ **20 lên 80**.
- Không kết luận nguyên nhân chỉ từ số phòng và median: cần đo **thời gian Matchmaker xếp hàng**, **cấp phát/phân bổ session/server**, **Relay setup**, **NGO connection/approval**, **scene sync**, tỷ lệ timeout, mã hết hạn và lỗi theo platform/region.

**Hai hướng Netcode:** NGO dùng `NetworkObject` + `NetworkBehaviour`/owner trên prefab GameObject; Netcode for Entities dùng entity/ghost và mô hình prediction/ownership theo component và hệ thống DOTS. Bài chọn **NGO** để thử một prefab avatar, hai kiểu client (host local vs remote) và shared score. Không chuyển đổi cả project sang Entities chỉ vì mục tiêu mô phỏng có hai người.

**Đối chiếu ba nhật ký sau reconnect:** cần có cùng **matchId**, cùng **server-authoritative shared score** và session/world generation hiện hành ở **server, G01, G02** sau khi G02 nhận full baseline; số điểm trước khi G02 resync có thể tạm khác mà không có nghĩa server sai. Ghi thời điểm trạng thái **synchronized/GameplayReady** rồi mới so. Mỗi process có local client ID/connection ID riêng; client ID có thể khác sau reconnect.

### 9.4. Mẫu log cho ba tiến trình

```text
[server] event=match_recovered matchId=M-204 party=G01,G02
         worldGeneration=3 sharedScore=240 phase=Ready
         requestId=req-N4-002 sessionState=Active
[G01]    event=world_synchronized matchId=M-204
         worldGeneration=3 sharedScore=240 phase=Ready
[G02]    event=reconnected_and_synchronized matchId=M-204
         worldGeneration=3 sharedScore=240 phase=Ready
```

**Những mã/điểm ở mẫu log trên là ví dụ minh họa**, không phải dữ liệu được cho trong bài thực hành. Khi chạy thật, phải dùng matchId và score thực do server cấp. Không log Relay credentials, authentication tokens hoặc thông tin tài khoản nhạy cảm; request IDs trong bài có thể là mã test không chứa dữ liệu nhận dạng.

### 9.5. Checklist nghiệm thu

- Chỉ có **một ticket active/party** trong cả backend và UI; Cancel/Timeout đóng đúng request ID.
- Matchmaker kiểm mode, protocol, cross-play và RTT **dưới 120 ms cho từng người**.
- Session join, Relay connection, NGO connected và GameplayReady được ghi thành **những trạng thái khác nhau**.
- Với listen host, G01 Host và G02 phone Client dùng **Relay thật**, không nhầm mã/session với direct IP.
- Với dedicated, server riêng và hai Client sync cùng matchId/score theo source of truth.
- Mã hết hạn và Host rời đều **quay về Lobby**, không tạo phòng mới hay tự chia party.
- Kết quả ghép đến muộn (N3/N4) không tạo orphan; việc dọn tài nguyên có bằng chứng từ backend.
- Reconnect giữ đúng identity/seat đã xác thực, nhận full state và không spawn trùng player prefab.
- Đã đo median queue, reconnect %, thời gian cấp server/Relay và NGO handshake trên build thiết bị đích.
- UI/Controller/scene callback không giữ `NetworkObject` hay `NetworkManager` cũ sau teardown.

**Kết quả cần đạt:** người học thiết lập và kiểm thử được một phiên co-op hai người qua Relay trong Unity, tách đúng Matchmaker–Session–Relay–NGO, chọn một hướng biểu diễn player/authority phù hợp, chặn mã join hết hạn và kết quả ghép đến muộn, xử lý Host rời theo quy tắc kết thúc phiên, bảo toàn party và request IDs, đồng thời xác minh độ đúng của matchId/score và các chỉ số chờ–reconnect trên một server riêng cùng hai Player thật.
