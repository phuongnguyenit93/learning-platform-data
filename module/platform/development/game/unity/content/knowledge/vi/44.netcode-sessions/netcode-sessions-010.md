# Tạo yêu cầu Matchmaker theo nhóm và hủy tìm khi hết thời gian chờ mà không để lại phiên thừa

## 1. Từ hàng chờ đến phiên chơi hai người: vì sao hủy tìm trận khó hơn đóng UI?

Hai người **G01** và **G02** muốn chơi hợp tác trong **MiniRunner Co-op Arena**: G01 dùng máy tính, G02 dùng điện thoại. Cả hai vào chung một nhóm bạn (party) trước khi tìm trận. Người giữ vai trò điều phối nhấn **Tìm trận**; nếu hết thời gian hoặc một thành viên hủy, cả nhóm quay về sảnh mà không có phòng chơi “ma”, ticket còn mở hoặc lời mời cũ có thể đưa người chơi vào một trận đã kết thúc.

Bài thuộc chương **Phiên chơi với Netcode** trong module **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức scene/GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ở đây, trọng tâm là **một yêu cầu Matchmaker cho cả nhóm, timeout/cancel đúng cách, bàn giao sang phiên kết nối và quyền điều khiển qua Netcode**, chứ không chỉ gọi một API rồi chờ thành công.

Sau bài học, bạn có thể:

- Phân biệt **party**, **matchmaking ticket**, **match assignment**, **match/session ID**, **Relay allocation**, **lobby/ready room** và kết nối **Netcode**.
- Tạo **một ticket chứa hai thành viên**, không gửi hai ticket độc lập cho một nhóm.
- Kiểm tra chế độ, phiên bản giao thức, quyền chơi chéo và QoS của **từng thành viên** trước khi ghép; cấu hình quy tắc tương đương ở phía server.
- Chọn vùng có độ trễ **dưới 120 ms với cả hai**; không lấy ping tốt của G01 bù cho ping xấu của G02.
- Định nghĩa vòng đời request với **attempt ID**, **ticket ID**, deadline, trạng thái **Cancelling/ReconcileNeeded** và dữ liệu kết quả đến muộn.
- Dọn cả **ticket** lẫn **lobby/session/hosting allocation** khi chúng đã được tạo; không nhầm hủy `CancellationToken` với hủy ticket trên dịch vụ.
- Đối chiếu hai hướng **Netcode for GameObjects (NGO)** và **Netcode for Entities (NfE)**; chọn một hướng để kiểm chứng trên **máy chủ riêng + hai máy khách**.
- Đọc thời gian chờ trung vị, tỷ lệ nối lại, nhật ký ba bên và nhận diện vi phạm ngưỡng tải cao mà **không tự suy nguyên nhân**.

### 1.1. Dữ kiện mô phỏng bắt buộc

Bài thực hành **`kiem-thu-ghep-tran` — Từ hàng chờ đến phiên chơi hai người** sử dụng các giả định do nhóm thử đặt:

- Mỗi party có **tối đa một yêu cầu tìm trận còn hiệu lực**. Không tự tách party khi timeout.
- Server chỉ ghép hai người có **cùng chế độ, cùng giao thức và cùng đồng ý chơi chéo**.
- Ưu tiên khu vực gần nhất mà **cả hai** đo được độ trễ **nhỏ hơn 120 ms**. Ngưỡng **120 ms là quy tắc riêng của bài**, không phải mặc định Unity.
- Các ca **N1–N5 là độc lập**; không cộng dồn trạng thái, thời gian hoặc số lượt giữa các ca.
- Ngưỡng đánh giá lô tải: **median wait ≤ 20 s**, **reconnect success ≥ 90%**. Đây cũng là tiêu chí học tập giả định, không phải cam kết của Unity.

| Ca | Dữ kiện tình huống | Cần xác minh |
| --- | --- | --- |
| **N1** | G01/G02 cùng protocol 7, đều bật cross-play; Đông 42/90 ms, Tây 130/25 ms | Chọn vùng thỏa cả hai người |
| **N2** | G02 chỉ hỗ trợ protocol 6 | Thông báo cập nhật; không vào phòng |
| **N3** | G02 hủy lúc **t=15 s**; phản hồi ghép thành công về lúc **t=17 s** | Không tự chuyển vào phòng |
| **N4** | Timeout ở **t=30 s**; Retry ở **t=31 s** | Hai mã request riêng và ticket cũ được xử lý dứt điểm |
| **N5** | Chủ phòng rời trước khi cả hai Ready; lời mời cũ được mở lại | Kết thúc phiên theo quy ước bài, người còn lại về sảnh |

> **Phân biệt ID:** `G01/G02` là **nhãn người chơi trong bộ mô phỏng**, không phải UGS Player ID được xác thực. `A01/A02` là ví dụ **attempt ID** do ứng dụng phát sinh, `T01/T02` là ví dụ **ticket ID** do Matchmaker trả về. Trong một bản chạy thật, dùng ID thực do dịch vụ cấp; **không hardcode `G01` làm credential**.

## 2. Bốn hệ thống liên tiếp, bốn trách nhiệm khác nhau

```text
┌─────────────────────────────────────────────────────┐
│ PARTY / LOBBY — G01 + G02, cùng một groupId         │
│ - thành viên, leader, Ready? mode/protocol/cross-play │
│ - một active attempt, party version/generation       │
└────────────────────────────┬────────────────────────┘
                             │ ticket chứa 2 players
                             ▼
┌─────────────────────────────────────────────────────┐
│ MATCHMAKER — Ticket T01, queue, pool/rules, QoS      │
│ - Searching → Assignment hoặc Timeout/Error         │
│ - DeleteTicket(T01) khi cancel/timeout               │
└────────────────────────────┬────────────────────────┘
                             │ assignment: matchId + endpoint
                             ▼
┌─────────────────────────────────────────────────────┐
│ HOSTING / SESSION / RELAY (tùy topology)             │
│ - dành chỗ trên dedicated server hoặc client host    │
│ - lobby/ready room + lease/expiry + joining rights    │
│ - đóng session + thu hồi allocation nếu bị hủy       │
└────────────────────────────┬────────────────────────┘
                             │ connection parameters
                             ▼
┌─────────────────────────────────────────────────────┐
│ NETCODE — NGO hoặc NfE                              │
│ - kết nối và đồng bộ Player/score/gameplay state      │
│ - server phê duyệt thành viên/role, chặn invite cũ    │
└─────────────────────────────────────────────────────┘
```

| Thuật ngữ | Ai quản lý? | Dữ liệu chính | Không đảm bảo điều gì? |
| --- | --- | --- | --- |
| **Party** | Lobby/backend điều phối nhóm | groupId, danh sách thành viên, leader, consent, revision | Không tự tạo kết nối gameplay |
| **Ticket** | Matchmaker | ticketId, queue, 2 players, constraints, QoS, status | Không tự là một GameObject hay socket |
| **Match assignment** | Matchmaker + hosting integration | matchId, khu vực, server endpoint/connection hints | Không bảo đảm hai client đã Ready |
| **Session/lobby** | Multiplayer Services/Lobby/backend | sessionId, membership, host/ready state, invite | Không mặc định lưu tiến độ vĩnh viễn |
| **Relay allocation** | Relay + host | đường chuyển tiếp, join code/connection data | **Relay không phải Matchmaker**, không quyết định cặp ghép |
| **Netcode connection** | NGO/NfE + Transport | client/connection ID, objects/ghosts, ticks, RPC/snapshot | Không tự xác thực quyền nhận lời mời cũ |

Với **dedicated server**, Matchmaker thường ghép và yêu cầu cấp server qua hệ hosting tích hợp (ví dụ Cloud Code allocation/poll functions). Client lấy assignment rồi **kết nối trực tiếp** hoặc qua Relay nếu topology yêu cầu; không cần tạo Relay chỉ vì có Matchmaker. Với **host-client**, Relay giúp client khác xuyên NAT kết nối đến host, nhưng **Relay vẫn không phải thuật toán chọn người chơi**.

**Quan hệ quan trọng:** Một ticket có thể đã được Matchmaker gán kết quả trước khi client bấm Cancel, nhưng client còn chưa join; ở phía hosting có thể đã tạo server/session. Vì thế **DeleteTicket không mặc nhiên thu hồi một allocation/server hoặc huỷ phòng đã mở**. Cleanup phải xét từng tài nguyên thật sự được tạo.

## 3. Chọn API Unity: không giả định `MatchmakeSessionAsync` ghép cả party

Trong Unity 6, nên dùng **Multiplayer Services SDK** (`com.unity.services.multiplayer`) cho tích hợp mới. SDK gom Lobby, Matchmaker và Relay; các API dịch vụ mức thấp vẫn có thể truy cập qua package. Nhóm đã dùng standalone Lobby/Matchmaker/Relay nên đánh giá migration, **không cài các SDK trùng lặp vô ý**.

| Đường tích hợp | Ưu điểm | Điểm cần cẩn trọng với bài này |
| --- | --- | --- |
| `MultiplayerService.Instance.MatchmakeSessionAsync` | Trọn flow matchmaking → session, có `CancellationToken`; với `WithRelayNetwork()` có thể tự dựng mạng | Không được **mặc định** nó tạo **ticket chung chứa G01+G02**. Chức năng party và host/ready lifecycle tùy SDK |
| **Low-level Matchmaker**: `CreateTicketAsync(List<Player>, options)`, `GetTicketAsync`, `DeleteTicketAsync` | Có thể gửi **một ticket chứa toàn bộ party**, kiểm soát attempt/ticket ID và cancel | Phải tự ghép assignment với hosting/session/Relay, dọn stale resources |
| **Backend/Cloud Code điều phối party** gọi Matchmaker REST/SDK | Có thể xác thực thành viên, giữ **atomic one-ticket lock**, idempotency, reconciliation khi client crash | Phải xây server registry, lease, job cleanup và đo chi phí |

Đối với `kiem-thu-ghep-tran`, chọn **low-level party ticket thông qua backend điều phối** để thiết lập đúng bất biến **một party → một active ticket**. Các ví dụ SDK thấp ở mục 8 dùng đúng ý nghĩa API nhưng không thay thế logic backend bảo đảm atomicity.

**Lưu ý phiên bản:** Unity công bố Multiplayer Services **2.5.0 (19/11/2026)** với cải tiến khi hủy `MatchmakeSessionAsync`: SDK thử **DeleteTicket** tối đa ba lần và ngừng nhận assignment khi cancel. Nếu mọi lần delete đều lỗi, SDK vẫn có thể trả lỗi và ticket **có khả năng còn mở**. Không suy “Cancel token luôn xóa ticket và session”. Khi dùng phiên bản khác, kiểm tra changelog chính xác trước khi dựa vào hành vi này.

## 4. Quy tắc chấp nhận nhóm, phiên bản và vùng

### 4.1. Quy tắc cứng của bài

Một party có đúng hai người **G01** và **G02**; để tạo ticket:

1. Cả hai đã **Authentication** hợp lệ, thuộc đúng party và không có pending membership change.
2. `gameMode` của hai người **giống nhau**; trong lab là `coop_duo`.
3. Cả hai dùng **protocol 7** — không ghép protocol 6 với 7 chỉ vì build có thể đăng nhập UGS.
4. Cả hai đã **đồng ý cross-play**. Một bên không đồng ý thì ticket mixed-platform bị từ chối; lab yêu cầu cả hai đồng ý cho cả dữ kiện cùng nền tảng.
5. Phải tồn tại ít nhất một vùng mà **ping của từng người < 120 ms**. Ping = 120 **không đạt** dấu `<` trong giả định.
6. Party backend chưa giữ **một active attempt/ticket khác**; nếu đang tạo, poll, cancel hoặc reconcile thì **không** gửi ticket mới.

Đừng chỉ kiểm tra các điều này ở UI. Backend phải xác minh **UGS Player ID thực**, quyền party, dữ liệu profile/server protocol, consent có hiệu lực, QoS freshness rồi mới tạo ticket. Giá trị `mode=coop_duo`/`protocol=7` trong payload cần được ánh xạ vào **Matchmaker queue rules** để ghép cứng, **không có relaxations** vô tình bỏ rào tương thích.

### 4.2. Chọn vùng cân bằng cho hai người

Trong bài, phương pháp ưu tiên là chọn vùng có **max(ping G01, ping G02)** nhỏ nhất trong các vùng đạt ngưỡng; nếu bằng nhau chọn tổng ping thấp hơn, rồi dùng ID vùng làm tie-break. Đây là **chính sách mô phỏng do bài chọn**, không phải thuật toán nội bộ cố định của Unity. Matchmaker có **QoS rules** và chính sách pool/hosting riêng để chọn region thực tế.

| Region | G01 | G02 | Cả hai `<120 ms`? | Max ping |
| --- | ---: | ---: | --- | ---: |
| **Đông** | 42 ms | 90 ms | **Có** | 90 ms |
| **Tây** | 130 ms | 25 ms | **Không** (G01 vượt ngưỡng) | 130 ms |

**Kết luận N1: chọn Đông.** Không được tính trung bình Tây `(130+25)/2=77,5 ms` rồi tuyên bố Tây đạt chuẩn: **một người có ping 130 ms**. Với N2, G02 protocol 6, **từ chối trước tạo ticket**, hiển thị “Phiên bản không tương thích, hãy cập nhật lên protocol 7”; không chuyển sang lobby chơi trận.

Nếu không có region đạt, báo **“Chưa tìm được khu vực phù hợp cho cả nhóm”**, giữ party và cho phép đo lại QoS hoặc người chơi chủ động thay điều kiện; **không tự tách G01/G02 hoặc hạ rào protocol** khi timeout.

## 5. State machine: một ticket còn hiệu lực và đóng chắc chắn

```text
                          [PartyIdle]
                              │ Start, validated
                              ▼
                           Creating ── create returned ──► Searching
                              │                              │
            Cancel/timeout    │                 ┌────────────┼───────────┐
            hoặc lỗi          │                 ▼            ▼           ▼
                              │            Assigned       Timeout      Cancel
                              │                 │            │           │
                              │       kiểm tra attempt      │           │
                              │          còn hợp lệ         │           │
                              │                 ▼            │           │
                              │          ReadyRoom          │           │
                              │        cả hai Ready?        │           │
                              │           │     │           │           │
                              │           │     └─ host rời │           │
                              │           ▼                 │           │
                              │      Playing                │           │
                              │                             │           │
                              └───────────────┬─────────────┴───────────┘
                                              ▼
                                          Cancelling
                                   mark tombstone/deny join
                                   DeleteTicket if applicable
                                   close session/release lease
                                          │          │
                              confirmed   │          │ failed/unknown
                                          ▼          ▼
                                      PartyIdle   ReconcileNeeded
                                                     │
                                          retry cleanup/reaper
                                          KHÔNG Start ticket mới
```

**Các ID và trạng thái cần tách:**

| Trường | Nơi tạo | Ví dụ | Tác dụng |
| --- | --- | --- | --- |
| `partyId` | Lobby/backend | `P-COOP-01` | Nhóm không tự tách khi timeout |
| `partyRevision` | Backend khi member/consent thay đổi | 5 | Phát hiện snapshot cũ |
| `attemptId` | Client/backend idempotency key | `A01` | Gắn Start/Cancel/Retry thành những lần thử riêng |
| `ticketId` | **Matchmaker** | `T01` | Poll và Delete **đúng ticket** |
| `matchId` | Matchmaker assignment | `M01` | Ghép nhật ký client/server |
| `sessionId` | Lobby/session/backend | `S01` | Phòng chờ/chơi đang sống và invite |
| `roomGeneration` | Backend | 1 | Từ chối lời mời cũ sau khi đóng/tạo lại phòng |

**Hai mức bất biến quan trọng:**

- **Tại UI:** một `AttemptContext` còn active; Start/Retry bị chặn cho đến khi cancel/reconcile xong. `CancellationToken`, nếu dùng, chủ yếu **ngừng chờ tại client**, **không** xác nhận ticket đã bị xóa trên dịch vụ.
- **Tại backend:** dùng **atomic compare-and-set / transaction / unique active-party key** theo `partyId`. Snapshot/attempt ID, trạng thái closing/tombstone và ticket ID phải được lưu bền vững. Nếu hai máy cùng bấm Search, backend chỉ cho **một** create thắng; các yêu cầu trùng cùng attempt ID trả cùng kết quả **idempotent**, không tạo ticket thứ hai.

### 5.1. Vì sao phải có `ReconcileNeeded`?

Ở t=30s, timeout có thể đến **cùng lúc** Matchmaker đang gán phiên hoặc network mất khi gọi DeleteTicket. Không thể suy “đã hủy” chỉ vì UI trở về sảnh. Nếu `DeleteTicketAsync` lỗi không xác định, backend phải **tra cứu trạng thái**, thử xóa lại có giới hạn, đối soát session/hosting và giữ party bị khóa cho tới khi có **bằng chứng terminal**. Một scheduled reaper/TTL phía server giúp hoàn tất nếu client thoát. **Không báo người dùng rằng tài nguyên đã được dọn khi chưa xác nhận.**

### 5.2. Timeout 30 giây là ở lớp nào?

- **Client UX deadline:** 30 giây trong bài, đo từ lúc Start được chấp nhận; dùng đồng hồ monotonic khi app ở foreground, xử lý app suspend riêng.
- **Matchmaker ticket timeout:** do **pool settings** cấu hình; không phải tự động giống 30 giây UI. Chỉ để dựa vào ticket timeout của dịch vụ là chưa đủ cho cancel UX.
- **Hosting allocation lease/ready room timeout:** tách biệt; đặt TTL và cleanup policy riêng để không giữ phòng vô hạn.

Khi UX hết 30 giây, hệ phải hủy/đối soát **cả ticket và mọi session đã tạo**; không tự tách nhóm. Nếu backend chưa hoàn tất dọn lúc người dùng nhấn Retry ở giây 31, hiển thị **“Đang kết thúc yêu cầu trước”**, chưa được mở ticket mới.

## 6. Tổ chức project Unity và hợp đồng backend

### 6.1. Các lớp trong một scene

```text
NetworkLobbyScene
├── PlayerSession (DontDestroyOnLoad)
│   ├── UGS Authentication
│   ├── PartyMembershipGateway         (server-authenticated)
│   ├── PartyMatchmakingCoordinator     (state machine)
│   └── SessionConnectionCoordinator    (không tự join stale)
├── UI
│   ├── PartyPanel                     (G01/G02, protocol, cross-play)
│   ├── RegionLatencyPanel             (Đông/Tây)
│   ├── Find / Cancel / Retry
│   └── Error / ReconcilePending
├── NetworkManager                     (NGO lab)
└── SceneLoader

CoopArenaScene
├── Server-authoritative match state
├── Network player prefab (NetworkObject + NetworkBehaviour)
└── Ready / Score / Reconnect panels
```

Yêu cầu package/workflow:

1. **Multiplayer Services SDK** + **Authentication**, gắn Unity Project với environment test/staging.
2. **Matchmaker**: một queue `coop-duo-v7`, một pool cho mode phù hợp, rule cứng protocol/cross-play và QoS theo từng player, số player tối thiểu/tối đa phù hợp **hai người**. Không có relaxation làm mất quy tắc cứng.
3. **Hosting**: chọn client-hosted Relay *hoặc* dedicated server. Với dedicated, cần allocation/poll backend phù hợp provider. Đừng yêu cầu Relay allocation trong Matchmaker ticket payload.
4. **Netcode for GameObjects** + **Unity Transport** cho lab dễ quan sát hai player prefabs; nếu thử NfE thay thế, dùng project/workflow riêng, không chạy cả NGO và ECS network stack như thể cùng một player representation.
5. **Backend/Cloud Code server logic**: lưu durable `partyId→activeAttemptId/ticketId/state`, xác thực membership, atomic lock, revoke join, terminal cleanup/reaper và data correlation.

### 6.2. Hợp đồng dịch vụ cần trước khi nối UI

| Endpoint/tác vụ backend | Input bắt buộc | Output & điều kiện |
| --- | --- | --- |
| `BeginPartySearch` | Auth token người gọi; partyId, expectedRevision, attemptId, 2 player IDs + mode/protocol/crossplay/QoS | Một ticketId hoặc error; **khóa active party atomically** |
| `GetPartySearchStatus` | partyId, attemptId, ticketId | Waiting/Assigned/Failed/Expired cùng IDs và reason |
| `CancelAndReconcile` | partyId, attemptId, ticketId **có thể chưa biết**, reason | Tombstone rồi DeleteTicket; giải phóng session/allocation; trả `terminalConfirmed` |
| `ApproveAssignment` | partyId, attemptId, ticketId, matchId, partyRevision | Chỉ cho join nếu attempt chưa cancelled, member/rule vẫn đúng |
| `CloseReadyRoom` | sessionId, roomGeneration, reason | Đóng phiên theo policy N5; mọi invite cũ hết hiệu lực |
| `ValidateJoin` | Auth player, matchId, sessionId, roomGeneration, một lần join nonce | Server từ chối stale/cancelled, chặn member ngoài danh sách |

**Tính bảo mật:** Client không được gọi endpoint service-account với secret nhúng trong build; backend kiểm tra UGS Authentication và quyền của **hai thành viên thực**, không nhận tùy ý `playerId=G02` do G01 gửi rồi coi là đã xác thực. Các QoS values từ client cần được đo theo cơ chế SDK/provider và thẩm định trước khi dùng; **custom Data không phải nguồn tin cậy tuyệt đối**.

## 7. Code 1 — kiểm tra party và chọn vùng trước khi tạo ticket

File `PartyAdmissionRules.cs` **không phụ thuộc UGS API**, giúp test dữ kiện N1/N2 trong Editor. Input là snapshot đã được backend xác thực; code local chỉ tăng trải nghiệm, **server phải kiểm tra lại cùng rào cứng**.

```csharp
using System;
using System.Collections.Generic;

namespace MiniRunner.NetcodeSessions
{
    [Serializable]
    public sealed class RegionPing
    {
        public string Region;
        public int LatencyMs;
    }

    [Serializable]
    public sealed class PartyPlayer
    {
        // Đây phải là UGS Player ID thực trong request live.
        public string PlayerId;
        public string Platform;
        public string Mode;
        public int Protocol;
        public bool CrossPlayConsent;
        public List<RegionPing> Pings = new List<RegionPing>();
    }

    public static class PartyAdmissionRules
    {
        public const int RequiredProtocol = 7;
        public const int MaxExclusiveLatencyMs = 120;
        public const string RequiredMode = "coop_duo";

        public static bool TryChooseRegion(
            PartyPlayer a, PartyPlayer b,
            out string region, out string reason)
        {
            region = null;
            reason = null;

            if (a == null || b == null ||
                string.IsNullOrWhiteSpace(a.PlayerId) ||
                string.IsNullOrWhiteSpace(b.PlayerId) ||
                a.PlayerId == b.PlayerId)
            {
                reason = "Party cần hai player IDs khác nhau.";
                return false;
            }
            if (a.Mode != RequiredMode || b.Mode != RequiredMode ||
                a.Mode != b.Mode)
            {
                reason = "Hai người phải chọn cùng chế độ coop_duo.";
                return false;
            }
            if (a.Protocol != RequiredProtocol ||
                b.Protocol != RequiredProtocol)
            {
                reason = "Giao thức không tương thích; cập nhật lên 7.";
                return false;
            }
            if (!a.CrossPlayConsent || !b.CrossPlayConsent)
            {
                reason = "Cả hai phải đồng ý chơi chéo.";
                return false;
            }
            if (a.Pings == null || b.Pings == null)
            {
                reason = "Thiếu dữ liệu QoS.";
                return false;
            }

            int bestWorst = int.MaxValue;
            int bestSum = int.MaxValue;

            foreach (RegionPing x in a.Pings)
            {
                if (x == null || string.IsNullOrWhiteSpace(x.Region) ||
                    x.LatencyMs < 0 ||
                    x.LatencyMs >= MaxExclusiveLatencyMs)
                    continue;

                foreach (RegionPing y in b.Pings)
                {
                    if (y == null || y.Region != x.Region ||
                        y.LatencyMs < 0 ||
                        y.LatencyMs >= MaxExclusiveLatencyMs)
                        continue;

                    int worst = Math.Max(x.LatencyMs, y.LatencyMs);
                    int sum = x.LatencyMs + y.LatencyMs;
                    bool better = worst < bestWorst ||
                        (worst == bestWorst && sum < bestSum) ||
                        (worst == bestWorst && sum == bestSum &&
                         string.CompareOrdinal(x.Region, region) < 0);
                    if (!better) continue;

                    bestWorst = worst;
                    bestSum = sum;
                    region = x.Region;
                }
            }

            if (region != null) return true;
            reason = "Không có vùng mà cả hai cùng dưới 120 ms.";
            return false;
        }
    }
}
```

### 7.1. Gắn dữ kiện N1 vào đoạn code

```csharp
using System.Collections.Generic;
using UnityEngine;
using MiniRunner.NetcodeSessions;

public sealed class PartyRulesSmokeTest : MonoBehaviour
{
    private void Start()
    {
        var g01 = new PartyPlayer
        {
            PlayerId = "G01", Platform = "PC",
            Mode = "coop_duo", Protocol = 7,
            CrossPlayConsent = true,
            Pings = new List<RegionPing> {
                new RegionPing { Region = "Dong", LatencyMs = 42 },
                new RegionPing { Region = "Tay", LatencyMs = 130 }
            }
        };
        var g02 = new PartyPlayer
        {
            PlayerId = "G02", Platform = "Mobile",
            Mode = "coop_duo", Protocol = 7,
            CrossPlayConsent = true,
            Pings = new List<RegionPing> {
                new RegionPing { Region = "Dong", LatencyMs = 90 },
                new RegionPing { Region = "Tay", LatencyMs = 25 }
            }
        };

        bool ok = PartyAdmissionRules.TryChooseRegion(
            g01, g02, out string region, out string reason);
        Debug.Log($"N1 ok={ok}, region={region}, reason={reason}");
        // N1: true, Dong.

        g02.Protocol = 6;
        ok = PartyAdmissionRules.TryChooseRegion(
            g01, g02, out region, out reason);
        Debug.Log($"N2 ok={ok}, reason={reason}");
        // N2: false, yêu cầu cập nhật protocol 7.
    }
}
```

**Giới hạn ví dụ:** `G01/G02` trong `PartyRulesSmokeTest` là **dữ liệu giả lập**, không được truyền làm ID vào Matchmaker production. Các trường `Region` phải dùng region IDs thật của QoS service, không dùng nhãn người dùng “Đông/Tây” để request allocation. QoS có tuổi thọ; trước khi ghép thật phải xác minh kết quả **chưa quá cũ**, packet loss và rules trên server. Nếu region assignment sau Matchmaker khác vùng dự kiến, xác minh tất cả người chơi vẫn nằm trong ngưỡng trước khi cấp quyền join.

## 8. Code 2 — tạo **một** Matchmaker ticket chứa cả party

Unity có API mức thấp `MatchmakerService.Instance.CreateTicketAsync(List<Player>, CreateTicketOptions)`. Đây là **một lần CreateTicket** với **hai entries Player**, không phải G01 và G02 mỗi người tự gọi một ticket. Ví dụ sau là **adapter SDK minh họa điểm tích hợp**, chưa phải backend atomic đầy đủ.

Tạo `UnityPartyTicketApi.cs` sau khi cài Multiplayer Services SDK đúng phiên bản:

```csharp
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Unity.Services.Authentication;
using Unity.Services.Matchmaker;
using Unity.Services.Matchmaker.Models;

namespace MiniRunner.NetcodeSessions
{
    public sealed class UnityPartyTicketApi
    {
        public async Task<string> CreateForPartyAsync(
            PartyPlayer g01, PartyPlayer g02)
        {
            if (!AuthenticationService.Instance.IsAuthorized)
                throw new InvalidOperationException(
                    "Cần UGS Authentication trước khi tạo ticket.");

            if (!PartyAdmissionRules.TryChooseRegion(
                g01, g02, out string region, out string reason))
                throw new InvalidOperationException(reason);

            // Đây là request shape; Backend phải xác thực
            // membership, consent, QoS và active-party lock.
            var players = new List<Player>
            {
                new Player(g01.PlayerId, new Dictionary<string, object>
                {
                    ["mode"] = g01.Mode,
                    ["protocol"] = g01.Protocol,
                    ["crossPlay"] = g01.CrossPlayConsent
                }),
                new Player(g02.PlayerId, new Dictionary<string, object>
                {
                    ["mode"] = g02.Mode,
                    ["protocol"] = g02.Protocol,
                    ["crossPlay"] = g02.CrossPlayConsent
                })
            };

            var options = new CreateTicketOptions(
                "coop-duo-v7",
                new Dictionary<string, object>
                {
                    ["mode"] = "coop_duo",
                    ["protocol"] = 7,
                    ["preferredRegion"] = region
                });

            var ticket =
                await MatchmakerService.Instance.CreateTicketAsync(
                    players, options);
            return ticket.Id; // Lưu ticket ID bền vững ở backend.
        }

        public Task<TicketStatusResponse> PollAsync(string ticketId)
        {
            return MatchmakerService.Instance.GetTicketAsync(ticketId);
        }

        public Task DeleteAsync(string ticketId)
        {
            return MatchmakerService.Instance.DeleteTicketAsync(ticketId);
        }
    }
}
```

### 8.1. Ranh giới của đoạn code

- Code chủ yếu **minh họa schema SDK** và sử dụng được làm prototype trong môi trường kiểm soát. **Không tin client tự khai Player ID G02** nếu không có backend xác thực thành viên. Trong production, cho **leader** hoặc server tạo ticket từ snapshot party đã được xác thực và từ chối một party có hai yêu cầu đang mở.
- Khi dùng `List<Player>` để tạo ticket, **mỗi Player.Id phải là UGS Player ID thực đã xác thực**. Mọi custom data cần ánh xạ vào **pool/queue rules** để Matchmaker thực thi; chỉ gửi trường mà không có rule thì không có tác dụng bảo vệ.
- `preferredRegion` ở đây là **attribute ví dụ** do dự án định nghĩa. Dịch vụ **không tự hiểu trường custom này là chọn server** nếu rules/hosting không dùng nó. QoS của mỗi player phải được đưa vào ticket qua dữ liệu QoS chính thức hoặc tích hợp SDK phù hợp; ở đây **chưa gửi `qosResults`**, nên không thể khẳng định service đã áp ràng buộc 120 ms chỉ từ ví dụ.
- `GetTicketAsync` trả kết quả kiểu `TicketStatusResponse` (có `Type`/`Value`). Assignment có thể là kiểu Multiplay/Relay/hosting khác theo cấu hình; phải phân loại **đúng loại và trạng thái**, không tự coi mọi response khác null là Found.
- `DeleteAsync(ticketId)` chỉ gọi **Matchmaker DeleteTicket**. Nếu đã có session/server allocation, backend **còn phải thu hồi tài nguyên đó**; nếu Delete trả lỗi unknown, không được suy ticket đã bị xóa.
- SDK và namespace dùng trong ví dụ dựa trên API Matchmaker hiện có trong hệ Multiplayer Services; **khóa package version trong project** và đối chiếu API khi migrate. Không đặt Service Account key vào client.

### 8.2. Poll có giới hạn, không spam

Matchmaker giới hạn request từ player auth; tài liệu hiện hành cho phép **Get ticket status tối đa 1 request/giây** trong bucket player auth. Vòng poll nên dùng khoảng **1 giây hoặc chậm hơn**, không gọi trong `Update` mỗi frame. Xử lý HTTP 429 bằng backoff và báo lỗi rõ, không bắt người chơi bấm Retry liên tục và mở ticket mới.

Ví dụ khái niệm:

```text
Ticket ID T01:
  poll t=1s  → Searching
  poll t=2s  → Searching
  poll t=3s  → Assigned(matchId=M01)
  trước khi Join → backend.ApproveAssignment(partyId, A01, T01, M01)

Cancel/timeout tại bất kỳ thời điểm nào:
  mark A01 revoked/tombstoned → Delete(T01)
  → close session/lease nếu đã được phân bổ
  → verify terminal → mới cho Start A02.
```

## 9. Code 3 — coordinator Unity không nhận kết quả của attempt đã hủy

Trong game thật, **client không thể tự bảo đảm xóa hết phiên thừa nếu app crash**, do đó ta dùng `IPartyMatchBackend`. Đây là **hợp đồng** cho Cloud Code/custom backend đã được cấu hình, không phải API SDK Unity có sẵn. Backend phải:

1. **Begin** theo `(partyId, attemptId)` kiểu idempotent, kiểm tra snapshot/party revision và khóa active-party atomically.
2. **CancelAndReconcile** ghi tombstone **trước** khi gọi Delete, xóa ticket kể cả khi ID được cấp muộn, thu hồi mọi session/allocation nếu đã tạo.
3. Trả `true` **chỉ khi** không còn ticket/session active của attempt; nếu mạng mơ hồ trả false và giữ **ReconcileNeeded**.
4. **ApproveJoin** từ chối mọi attempt/roomGeneration đã đóng, dù assignment đã gửi về cho client.

File `PartySearchCoordinator.cs` có thể nằm trong scene Lobby. Backend production phải implement interface và được kéo vào Inspector bằng một `MonoBehaviour` thực:

```csharp
using System;
using System.Threading.Tasks;
using UnityEngine;

namespace MiniRunner.NetcodeSessions
{
    public enum PartySearchState
    {
        Idle, Creating, Searching, Assigned,
        ReadyRoom, Cancelling, ReconcileNeeded
    }

    public enum TicketPhase
    {
        Searching, Assigned, Failed, Expired
    }

    public sealed class PartyTicketResponse
    {
        public string TicketId;
    }

    public sealed class PartyAssignment
    {
        public TicketPhase Phase;
        public string TicketId;
        public string MatchId;
        public string SessionId;
        public string RoomGeneration;
        public string Reason;
    }

    public interface IPartyMatchBackend
    {
        Task<PartyTicketResponse> BeginAsync(
            string partyId, string attemptId,
            PartyPlayer a, PartyPlayer b, string region);

        Task<PartyAssignment> PollAsync(
            string partyId, string attemptId, string ticketId);

        // True chỉ khi server đã xác nhận cleanup terminal.
        // Phải hỗ trợ ticketId=null do Cancel xảy ra khi Creating.
        Task<bool> CancelAndReconcileAsync(
            string partyId, string attemptId,
            string ticketId, string reason);

        Task<bool> ApproveJoinAsync(
            string partyId, string attemptId,
            PartyAssignment assignment);
    }

    public sealed class PartySearchCoordinator : MonoBehaviour
    {
        [SerializeField] private MonoBehaviour _backendBehaviour;
        [SerializeField] private string _partyId = "P-COOP-01";
        [SerializeField, Min(1f)] private float _timeoutSeconds = 30f;

        private IPartyMatchBackend Backend =>
            _backendBehaviour as IPartyMatchBackend;

        private sealed class Attempt
        {
            public string Id;
            public string TicketId;
            public string MatchId;
            public double Deadline;
            public bool AcceptResults = true;
            public bool CleanupStarted;
        }

        private Attempt _active;
        private PartySearchState _state = PartySearchState.Idle;
        public PartySearchState State => _state;

        // UI leader calls after both players consent.
        public async void StartPartySearch(
            PartyPlayer a, PartyPlayer b)
        {
            if (_active != null || _state != PartySearchState.Idle ||
                Backend == null)
            {
                Debug.LogWarning("Party còn attempt đang xử lý.");
                return;
            }

            if (!PartyAdmissionRules.TryChooseRegion(
                a, b, out string region, out string reason))
            {
                Debug.LogWarning(reason);
                return;
            }

            var attempt = new Attempt
            {
                Id = Guid.NewGuid().ToString("N"),
                Deadline = Time.realtimeSinceStartupAsDouble
                    + _timeoutSeconds
            };
            _active = attempt;
            _state = PartySearchState.Creating;
            Debug.Log("party=" + _partyId +
                      " attempt=" + attempt.Id + " creating");

            try
            {
                PartyTicketResponse created = await Backend.BeginAsync(
                    _partyId, attempt.Id, a, b, region);

                if (created == null ||
                    string.IsNullOrEmpty(created.TicketId))
                    throw new InvalidOperationException(
                        "Backend không trả ticket ID.");

                // Ticket đến muộn sau cancel? Vẫn ghi ID để dọn.
                attempt.TicketId = created.TicketId;

                if (!IsAccepting(attempt))
                {
                    await CancelAttemptAsync(attempt, "late_create");
                    return;
                }

                _state = PartySearchState.Searching;
                await PollUntilTerminalAsync(attempt);
            }
            catch (Exception error)
            {
                Debug.LogWarning("Search error " +
                    error.GetType().Name);
                await CancelAttemptAsync(attempt, "error");
            }
        }

        private bool IsAccepting(Attempt a)
        {
            return ReferenceEquals(a, _active) &&
                a.AcceptResults &&
                _state != PartySearchState.Cancelling &&
                _state != PartySearchState.ReconcileNeeded;
        }

        private async Task PollUntilTerminalAsync(Attempt attempt)
        {
            while (IsAccepting(attempt))
            {
                if (Time.realtimeSinceStartupAsDouble >=
                    attempt.Deadline)
                {
                    await CancelAttemptAsync(attempt, "timeout_30s");
                    return;
                }

                PartyAssignment result = await Backend.PollAsync(
                    _partyId, attempt.Id, attempt.TicketId);

                // N3: user cancel t=15; result assigned t=17.
                if (!IsAccepting(attempt))
                {
                    Debug.Log("late result discarded " + attempt.Id);
                    return;
                }
                if (result == null)
                    throw new InvalidOperationException(
                        "Null status từ backend.");

                switch (result.Phase)
                {
                    case TicketPhase.Assigned:
                        if (Time.realtimeSinceStartupAsDouble >=
                            attempt.Deadline)
                        {
                            await CancelAttemptAsync(
                                attempt, "late_assignment");
                            return;
                        }

                        _state = PartySearchState.Assigned;
                        attempt.MatchId = result.MatchId;

                        bool approved = await Backend.ApproveJoinAsync(
                            _partyId, attempt.Id, result);
                        if (!IsAccepting(attempt) || !approved)
                        {
                            await CancelAttemptAsync(
                                attempt, "assignment_revoked");
                            return;
                        }

                        // KHÔNG tự StartClient tại đây.
                        // App coordinator sẽ kiểm tra ready/connection
                        // và generation trước khi cho join.
                        _state = PartySearchState.ReadyRoom;
                        Debug.Log("party=" + _partyId +
                            " attempt=" + attempt.Id +
                            " ticket=" + attempt.TicketId +
                            " match=" + result.MatchId +
                            " ready_room");
                        return;

                    case TicketPhase.Failed:
                    case TicketPhase.Expired:
                        await CancelAttemptAsync(
                            attempt, "service_terminal");
                        return;
                }

                // Desktop/mobile lab; không poll mỗi frame.
                await Task.Delay(1000);
            }
        }

        // G01 hoặc G02 gửi cancel command; backend kiểm tra
        // thành viên và áp dụng cancel cho CẢ party.
        public async void CancelPartySearch()
        {
            Attempt a = _active;
            if (a != null)
                await CancelAttemptAsync(a, "member_cancel");
        }

        public async void CancelForHostLeftBeforeReady()
        {
            Attempt a = _active;
            if (a != null)
                await CancelAttemptAsync(a, "host_left_before_ready");
        }

        private async Task CancelAttemptAsync(
            Attempt a, string reason)
        {
            if (a == null || a.CleanupStarted) return;
            a.CleanupStarted = true;
            a.AcceptResults = false; // Tombstone local tức thời.
            _state = PartySearchState.Cancelling;

            try
            {
                bool confirmed = await Backend.CancelAndReconcileAsync(
                    _partyId, a.Id, a.TicketId, reason);

                if (!ReferenceEquals(a, _active)) return;

                if (confirmed)
                {
                    _active = null;
                    _state = PartySearchState.Idle;
                    Debug.Log("cleanup confirmed attempt=" + a.Id);
                }
                else
                {
                    _state = PartySearchState.ReconcileNeeded;
                    Debug.LogWarning(
                        "Cancel chưa xác nhận, cấm Retry tạo ticket.");
                }
            }
            catch (Exception error)
            {
                if (!ReferenceEquals(a, _active)) return;
                _state = PartySearchState.ReconcileNeeded;
                Debug.LogError("Cancel ambiguous; cần reconcile. " +
                    error.GetType().Name);
            }
        }

        // Backend hỗ trợ idempotent recheck/cleanup.
        // Chỉ bật lại Retry khi đã confirmed.
        public async void RetryCleanup()
        {
            Attempt a = _active;
            if (_state != PartySearchState.ReconcileNeeded ||
                a == null) return;

            a.CleanupStarted = false;
            await CancelAttemptAsync(a, "reconcile_retry");
        }

        private void OnDisable()
        {
            // Best effort. Không được dựa duy nhất vào callback Unity:
            // server còn cần tombstone + reaper khi client bị kill.
            if (_active != null &&
                _state != PartySearchState.ReconcileNeeded)
                CancelPartySearch();
        }
    }
}
```

### 9.1. Điều mã mẫu làm được và chưa làm được

Mã trên cho thấy **state machine tại client** và cách **không nhận kết quả muộn**. Nhưng để bảo đảm “không để lại phiên thừa”, **backend vẫn phải implement đủ hợp đồng**:

- `BeginAsync` là transaction/idempotent trên `(partyId, attemptId)`: **lưu attempt record trước khi** gọi CreateTicket; nếu client cancel khi chưa nhận ticket ID, backend vẫn biết phải dọn ticket xuất hiện sau.
- `CancelAndReconcileAsync` **đánh dấu attempt revoked ngay** ở phía server rồi xóa ticket, kiểm tra allocation/session. Nếu một allocation đã được tạo ở thời điểm race, đóng hoặc trả lease ấy; **chỉ trả true khi đã xử lý terminal**.
- `ApproveJoinAsync` kiểm tra `partyRevision`, mode, protocol, cross-play, connection region và **roomGeneration**. Bản production nên gửi các trường đó cùng assignment; ở code demo chúng nằm ở backend record đã lưu.
- `RetryCleanup` chỉ dùng khi backend thực hiện **lệnh cleanup idempotent**. Nếu delete trả “not found” và backend đã xác minh không còn session, có thể xem là terminal; nếu không biết chắc, tiếp tục reconcile.
- `Task.Delay(1000)` được dùng cho bài PC/mobile. Trên Web và khi app background, timing/Tasks có thể khác; cần scheduler theo vòng đời app và server-side deadline. Với mobile suspend, client không phải nguồn timeout duy nhất.

**Giới hạn kỹ thuật cần đọc trước khi sao chép:** `_timeoutSeconds` đã gán 30 trong Inspector là UX timer; một Poll request kéo dài vượt deadline vẫn phải được backend kiểm tra/revoke. `OnDisable` không thể chờ shutdown/cleanup bảo đảm khi process bị kill. Đoạn mã minh họa **không implement kết nối Netcode**, chỉ phát trạng thái `ReadyRoom` sau khi backend phê duyệt; controller thật phải nhận match/session identity từ backend và kiểm tra token/generation trước `StartClient`.

### 9.2. Không biến từ chối retry thành “mất nhóm”

Khi `State=ReconcileNeeded`:

- **Party membership của G01 và G02 vẫn còn**, chỉ tạm khóa Find.
- UI hiển thị “Đang kết thúc yêu cầu trước; thử lại sau khi xác nhận”.
- Backend tự thử cleanup theo policy/reaper, tránh để người dùng phải chờ vô hạn trong im lặng; có nút Retry cleanup **không tạo ticket mới**.
- Khi terminal confirmed, backend/leader có thể tạo **attempt mới với ID khác**; không reuse ticket ID cũ.

**Bài N4** cần hai mã riêng **T01/T02**. Chỉ tạo T02 ở t=31 nếu **T01 đã terminal trước đó**; nếu chưa, t=31 ghi `retry_requested` nhưng hoãn CreateTicket — không được phá bất biến một ticket còn hiệu lực.

## 10. Diễn tiến N3, N4, N5: ba loại race khác nhau

### 10.1. N3 — G02 hủy ở giây 15, assignment tới giây 17

```text
t=00  Party P1 → Begin A01 → Matchmaker T01 (Searching)
t=15  G02 bấm Cancel:
      server atomically marks A01=Revoked
      join gate chặn A01; request DeleteTicket(T01)
      session/hosting lease sẽ được thu hồi nếu đã cấp
t=17  poll/assignment cũ: Found(M01)
      ticketId=T01, attemptId=A01 → Revoked
      client bỏ qua, backend close M01/S01 nếu tồn tại
      G01 + G02 vẫn ở party lobby
```

**PASS** khi không có `StartClient`/JoinSession từ A01 sau t=15; không tạo orphan ticket/session; trạng thái backend có terminal evidence. Dù Unity `CancellationToken` đã cancel, cần dọn ticket **ở service** và server **từ chối lời mời trễ**.

### 10.2. N4 — Timeout 30, retry 31

```text
t=00  Start attempt A01 → Ticket T01
t=30  UX timeout:
      mark A01=Revoked, DeleteTicket(T01), clean session
t=30.x  backend confirms A01 terminal
t=31  User Retry → NEW attempt A02 → NEW ticket T02
      old T01 remains in audit, not active
```

Nên ghi **hai ID** `T01` và `T02`, cùng lý do `timeout_30s`/`manual_retry`. Nếu t=30.x **chưa** xác nhận cleanup, **không** gửi T02 ở t=31; giữ `ReconcileNeeded` và log retry intent. Việc “bấm nút” không là bằng chứng request mới đã được gửi. Không cộng chờ t=0–30 của attempt cũ vào timeout 30 giây của attempt mới.

### 10.3. N5 — Chủ phòng rời trước khi cả hai Ready

```text
Match M01 / session S01 / generation=1
G01 (host) Ready? False
G02 Ready? False
    ↓ G01 rời
backend sets session S01=Closing/Closed
deny all joins with (S01, generation=1)
close lobby/session and Relay/network/allocation as needed
G02 notified → leaves ready room → party lobby
    ↓ G02 mở invite cũ (S01, generation=1)
server returns Expired/SessionClosed; không tái tạo S01
```

**Chính sách của bài:** host rời **trước khi cả hai Ready** thì **kết thúc phiên**, không chuyển host và không tự tách nhóm. SDK Sessions có thể hỗ trợ **host election/migration** trong topology khác; đó không phải policy đang thử. Phải cấu hình backend/ready room thực thi policy N5 và **vô hiệu hóa lời mời cũ bằng sessionId + roomGeneration**, không chỉ xóa nút trên UI.

## 11. Tách Matchmaker khỏi Relay và dedicated server

### 11.1. Hai kiến trúc kết nối

| Bước | **Client-hosted với Relay** | **Dedicated game server** |
| --- | --- | --- |
| Matchmaker | Chọn party/ticket phù hợp và assignment | Tương tự, thêm hosting allocation |
| Ai chạy mô phỏng authoritative? | Host player (mô hình client-server NGO) | Server build riêng |
| Kết nối | Host cấp Relay allocation + join data, clients kết nối qua Relay | Direct endpoint hoặc Relay nếu server vận hành qua Relay |
| Host rời trước Ready (N5) | Đóng session theo policy bài, không host migration | “Chủ phòng” là người tạo ready room/party; server vẫn có thể đang chạy, backend đóng allocation/session |
| Reconnect | Cần session/host còn sống và policy cho phép | Server vẫn sống trong lease, member có thể reconnect bằng token hợp lệ |
| Cần quan sát | Relay allocation, host transport, Lobby membership | Matchmaker assignment, server allocation, auth/connection approval, server logs |

Đối với **group matchmaking**, low-level ticket trả assignment nhưng **không tự làm bước tạo Relay allocation, host election, Lobby updates và `NetworkManager.StartHost/StartClient`**. Nếu dùng unified `MatchmakeSessionAsync` cho **một người tìm trận**, ví dụ tài liệu có:

```csharp
// Ví dụ SDK mức cao cho một request bình thường;
// KHÔNG thay bằng một ticket chứa cả party G01/G02.
var options = new Unity.Services.Multiplayer.MatchmakerOptions
{
    QueueName = "coop-duo-v7"
};
var sessionOptions =
    new Unity.Services.Multiplayer.SessionOptions
    { MaxPlayers = 2 }.WithRelayNetwork();

// ISession session = await MultiplayerService.Instance
//     .MatchmakeSessionAsync(options, sessionOptions, token);
// CancellationToken giúp dừng thao tác phía SDK;
// vẫn phải bắt lỗi/cleanup khi DeleteTicket thất bại.
```

Đây là **đoạn so sánh API**, không phải code chạy trọn vẹn: cần namespace/using tương ứng, Authentication init, CancellationToken, lỗi SessionException và lifecycle session. Với bài group, dùng đường **ticket một lần cho hai Player** kèm backend điều phối.

### 11.2. Connection approval phải xác minh điều gì?

Khi client gửi yêu cầu vào server, không tin chỉ vì nó biết join code. Backend/server phải kiểm:

- `matchId` và `sessionId` có tồn tại, chưa `Closed/Revoked`.
- `roomGeneration` khớp đời hiện tại; lời mời cũ không được tái sử dụng.
- UGS/player identity của client thuộc **danh sách hai người được assignment** (không chỉ dựa tên `G01/G02` do client đặt).
- `protocolVersion=7`, mode đúng, quy định cross-play và anti-replay nonce/token còn hiệu lực.
- **Mỗi player ID** chỉ có một connection được chấp nhận theo policy; khi reconnect, đóng/thu hồi connection cũ rồi map client ID mới.
- Trận/điểm số do server authoritative; một client reconnect **không được tạo lại match score ở 0**.

Với NGO có cơ chế **Connection Approval callback** và server/client NetworkManager; không viết token Authentication thô vào nhật ký. Với NfE, cơ chế connection/ghost/RPC khác, nhưng server validation vẫn phải có.

## 12. Hai hướng Netcode: player representation và quyền điều khiển

| Tiêu chí | **Netcode for GameObjects (NGO)** | **Netcode for Entities (NfE)** |
| --- | --- | --- |
| Player representation | GameObject prefab có `NetworkObject` + `NetworkBehaviour` | Entity “ghost” có replicated components/`GhostAuthoringComponent` |
| Identity ownership | `NetworkObject.OwnerClientId` và `NetworkBehaviour.IsOwner`, mapping với Player ID phải do app quản lý | `GhostOwner.NetworkId`, `GhostOwnerIsLocal`/command target; kết nối ECS world |
| Input từ client | Server RPC/ownership policy, server kiểm tra rồi cập nhật state | `ICommandData` gửi input cho ghost phù hợp, prediction/rollback |
| Authority mặc định client-server | Server quyết định spawn/despawn và trạng thái gameplay; NGO cũng có topology distributed authority riêng | Server-authoritative simulation; client prediction/interpolation cho ghosts |
| Đồng bộ | `NetworkVariable`, RPC, `NetworkTransform`, custom messages | Ghost snapshots, RPC, command stream, prediction |
| Dự án nên thử khi | Game 2 người, nhiều GameObject/Animator/MonoBehaviour, cần nhanh debug | Nhiều entities/networked units, data-oriented và team đã quen ECS/Jobs |
| Rủi ro tích hợp | Owner không đồng nghĩa được quyền tự sửa mọi state | Ghost input ownership không đồng nghĩa simulation authority của server |

**Lựa chọn cho workshop:** bắt đầu với **NGO client-server, dedicated server + 2 clients**. Hai player game objects có NetworkObject, một `CoopMatchScore` chạy authoritative trên server. Không để mỗi client tự tăng score của match. NfE là hướng so sánh để người học hiểu sự khác biệt; **không bắt buộc cài cả hai** trong cùng project thực hành.

### 12.1. Code 4 — điểm chung từ server, client reconnect nhận lại

File `CoopMatchScore.cs` dùng `NetworkVariable`. Score được cập nhật **chỉ từ server sau khi gameplay objective đã được xác minh**; `objectiveId` dùng để chống cộng lặp một sự kiện khi các request đến trễ. `MatchId` nên được truyền từ assignment/server config tin cậy, không tự lấy từ field client.

```csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

namespace MiniRunner.NetcodeSessions
{
    public sealed class CoopMatchScore : NetworkBehaviour
    {
        private readonly NetworkVariable<int> _score =
            new NetworkVariable<int>(
                0, NetworkVariableReadPermission.Everyone,
                NetworkVariableWritePermission.Server);

        private readonly NetworkVariable<int> _revision =
            new NetworkVariable<int>(
                0, NetworkVariableReadPermission.Everyone,
                NetworkVariableWritePermission.Server);

        private readonly HashSet<string> _awardedObjectives =
            new HashSet<string>();

        [SerializeField] private string _matchIdForDebug;

        public int Score => _score.Value;
        public int Revision => _revision.Value;

        public override void OnNetworkSpawn()
        {
            _score.OnValueChanged += OnScoreChanged;
            Debug.Log("[MATCH] join match=" + _matchIdForDebug +
                " role=" + (IsServer ? "server" : "client") +
                " rev=" + _revision.Value +
                " score=" + _score.Value);
        }

        // CHỈ server-side gameplay objective handler gọi.
        public bool ServerAwardObjective(string objectiveId)
        {
            if (!IsServer || string.IsNullOrWhiteSpace(objectiveId))
                return false;

            if (!_awardedObjectives.Add(objectiveId))
                return false; // Duplicate event / retry.

            _score.Value += 1;
            _revision.Value += 1;
            Debug.Log("[MATCH] authoritative match=" +
                _matchIdForDebug +
                " rev=" + _revision.Value +
                " score=" + _score.Value);
            return true;
        }

        private void OnScoreChanged(int before, int after)
        {
            Debug.Log("[MATCH] sync match=" + _matchIdForDebug +
                " rev=" + _revision.Value +
                " score=" + after);
        }

        public override void OnNetworkDespawn()
        {
            _score.OnValueChanged -= OnScoreChanged;
        }
    }
}
```

**Giới hạn demo:** Trường `_matchIdForDebug` cần được server điền cùng **matchId từ assignment** trước khi spawn/đồng bộ; field serialized trong prefab là **chỗ giữ demo**, **không tự đồng bộ matchId sang client**. Bản production nên dùng `NetworkVariable<FixedString...>`, session property hay authenticated connection metadata từ server để mọi log có **cùng matchId đã xác minh**. `HashSet` trên server chỉ sống trong lifetime của object/process: nếu muốn bảo toàn điểm qua server restart cần event log/persistent state và idempotency server-side bền vững. `OnValueChanged` của `NetworkVariable` chỉ phát khi có thay đổi; giá trị ban đầu lúc player vừa spawn đã được đọc riêng trong `OnNetworkSpawn`.

**Kết nối lại:** một người chơi có thể nhận **client connection ID mới**. Không dùng `OwnerClientId` làm persistent Player ID hoặc matchId. Server xác minh auth player, gắn đúng avatar, gửi snapshot score/revision hiện tại, rồi mở input. Khi chạy lại test, điểm trên server/G01/G02 phải giống nhau sau khi các client đã nhận snapshot của **cùng revision**, không chỉ vì ba máy in số 5 tại ba thời điểm khác nhau.

## 13. Máy chủ riêng và hai máy khách: kiểm chứng N5 và nối lại

### 13.1. Dựng ba tiến trình

Trong Unity:

1. Tạo **Server Build Profile** headless hoặc dedicated-server target theo hướng dẫn Unity. Cấu hình **NGO + Unity Transport** chỉ server authoritative; đừng chạy host-đồng-thời-client khi muốn thử ba tiến trình độc lập.
2. Build **Client PC** và **Client Mobile** cùng **protocol 7**. Bản mobile protocol 6 được dùng riêng ở **N2** và phải bị từ chối.
3. Trên cả ba, hiển thị/log **build/protocol, partyId, attemptId, ticketId, matchId, sessionId, roomGeneration, playerId hash/alias, connectionId, ready, scoreRevision, score**. Đừng log access tokens, join secrets hay địa chỉ nhà người chơi.
4. Backend điều phối Matchmaker → dedicated hosting tạo session/endpoint → clients nhận kết quả. Server chỉ cho G01/G02 vào đúng match đang active; server gửi trạng thái authoritative.
5. Xác minh G01 và G02 **đều Ready** rồi mới vào gameplay. N5 đặt host-leave **trước** mốc đó để test đúng quy ước.
6. Khi G02 mất kết nối, **không tạo ticket mới** nếu match session còn cho reconnect; backend cho tái kết nối qua **session hiện tại** và token/nonce đúng, sau đó server gửi snapshot.

### 13.2. Ba nhật ký phải khớp những trường nào?

```text
[SERVER]
ts=11:24:02 party=P-COOP-01 attempt=A02 ticket=T02
match=M02 session=S02 generation=2 status=Playing
conn=pc:7,mobile:12 rev=5 score=9

[CLIENT G01 / PC]
ts=11:24:02 match=M02 session=S02 generation=2
player=G01 conn=7 snapshotRev=5 score=9

[CLIENT G02 / MOBILE / AFTER RECONNECT]
ts=11:24:03 match=M02 session=S02 generation=2
player=G02 conn=18 snapshotRev=5 score=9
```

**Đây là nhật ký ví dụ tự đặt**, không phải log của một hệ Unity đã chạy. `connectionId` có thể đổi **12 → 18** sau reconnect, nhưng `match=M02`, `session=S02` và `generation=2` phải khớp; `rev=5` và `score=9` phải khớp **sau khi snapshot ở cùng revision đã được áp dụng**. Không dùng đồng hồ các máy để kết luận thứ tự sự kiện tuyệt đối; dựa vào server monotonic sequence/event ID và correlation IDs.

### 13.3. Bắt buộc dọn gì khi N5?

Khi host/leader rời trước khi cả hai Ready, backend:

1. Mark `S02` room generation hiện tại **Closing** và **revoke invite/join nonce**.
2. Gửi sự kiện `SessionClosed(host_left_before_ready)` cho G02; nếu offline, trả `Expired` khi G02 dùng invite cũ.
3. Dừng/đóng network session và kết thúc hosting lease/allocation theo topology; cập nhật trạng thái ticket liên quan nếu còn cần.
4. UI G02 quay về **party lobby** với cùng G01/G02 membership theo bài, nếu không có hành động user tách nhóm riêng.
5. Không tự khởi động lại `ReadyRoom` từ invite cũ, ngay cả khi UI từng lưu join code hợp lệ.

**Dedicated-server nuance:** “Chủ phòng rời” ở đây là party/session leader theo **policy bài**, không nhất thiết là quá trình dedicated server bị kill. Cần backend áp quy tắc đóng phiên chủ động; game có thể chọn host migration ở sản phẩm khác nhưng không thay giả định N5.

## 14. Đo tải và reconnect: tính đúng từng mẫu, không suy nguyên nhân

### 14.1. Dữ liệu hai đợt đo độc lập

| Chỉ số | Tải thấp | Tải cao | Tiêu chí |
| --- | ---: | ---: | --- |
| Phòng hoạt động | **20** | **80** | Bối cảnh tải, không phải số lần reconnect |
| Thời gian chờ **trung vị** | **8 s** | **22 s** | **≤ 20 s** |
| Reconnect thành công / tổng thử | **19/20** | **34/40** | **≥ 90%** |
| Reconnect rate | **95%** | **85%** | **≥ 90%** |
| Kết luận | **Đạt cả hai** | **Vi phạm cả hai** | Đánh giá từng đợt độc lập |

Tính toán:

\[
\text{Reconnect rate}_{\text{thấp}}=19/20\times100=95\%.
\]

\[
\text{Reconnect rate}_{\text{cao}}=34/40\times100=85\%.
\]

**Mức giảm: 10 điểm phần trăm** (95% − 85%); không gọi là “giảm 10% tương đối”. Nếu cần tỷ lệ giảm tương đối so baseline 95% thì `(95−85)/95×100≈10,53%`. Median wait tăng **14 giây** (22−8), bằng **2,75 lần** mức tải thấp, nhưng không chứng minh mức phòng hoạt động tăng từ 20 lên 80 **gây ra** mức tăng ấy.

**Không cộng 19/20 với 34/40 để che vi phạm tải cao.** Hai kịch bản có tải và tiêu chí riêng: muốn báo cáo toàn bộ có thể trình bày thêm aggregated rate với nhãn rõ, nhưng **không thay kết luận** tải cao 85% không đạt 90%.

### 14.2. Cần đo gì trước khi tìm nguyên nhân?

Phân rã mỗi `attemptId`:

```text
Begin accepted
  ├─ T_queue          (ticket accepted → matched)
  ├─ T_alloc          (matched → hosting allocation ready)
  ├─ T_connect        (endpoint ready → network established)
  ├─ T_ready          (connected → both Ready)
  └─ T_reconnect      (disconnect → authenticated + snapshot applied)

Wait shown to user = định nghĩa thống nhất của bài,
  ví dụ Begin accepted → ReadyRoom usable.
```

**Tránh cộng các khoảng đang overlap**: nếu allocation và transport handshake chồng lấp, đo bằng monotonic timestamps từ từng hệ và dùng end-to-end wall time. Ngoài median cần xem **P95/P99**, số ticket timeout, số fail cleanup, số session orphan, 429/rate limits, QoS theo region, server capacity/queue depth, heap/GC và CPU/GPU frame-time. **Tải cao vi phạm cả hai ngưỡng**, nhưng **chưa đủ bằng chứng** để kết luận Matchmaker, server provisioning, Relay hay transport handshake là thủ phạm.

### 14.3. Tránh đếm hai lần khi kết quả về muộn

Mỗi attempt có một record và các event idempotent:

| Khóa | Dùng để | Quy tắc |
| --- | --- | --- |
| `attemptId` | Mẫu số lần bắt đầu tìm trận | Một logical attempt, dù retry HTTP nhiều lần |
| `ticketId` | Lifecycle Matchmaker | Không coi cùng ticket status trả 3 lần là 3 matches |
| `matchId` | Match outcome/server logs | Gắn mọi events của cùng match, chống double allocation |
| `sessionId+generation` | Ready room và invite | Invite generation cũ **không hợp lệ** |
| `reconnectAttemptId` | Một lần thử reconnect | Có đúng một terminal outcome success/fail |
| `eventId` | Dedup log/callback | Viết once hoặc upsert theo unique key |

N3: callback `Found` ở t=17 thuộc **A01 đã Cancel**, chỉ ghi một event `late_assignment_discarded` rồi reconcile, **không** cộng vào success matched. N4: A01 và A02 là **hai attempts khác nhau**, nhưng A01 chỉ một lần timeout dù client/user đều xử lý ở gần t=30.

## 15. Thực hành `kiem-thu-ghep-tran` và ma trận kiểm thử

### 15.1. Các bước dựng kịch bản

1. Dựng `NetworkLobbyScene` với UI Party G01/G02, chọn `coop_duo`, protocol 7, cả hai checkbox cross-play, bảng region QoS giả định.
2. Chạy `PartyAdmissionRules` với N1: Đông 42/90, Tây 130/25; ghi log kết quả. Thử N2 bằng cách đổi G02 protocol 6 và kiểm tra **không phát BeginPartySearch**.
3. Cấu hình Matchmaker queue/pool test **2 players**; rules cùng mode/protocol/cross-play, QoS **<120 ms** và không relax rào bắt buộc. Dùng UGS Authentication đúng player IDs và party backend đảm bảo **one active ticket**.
4. Tích hợp `UnityPartyTicketApi` cho tạo/poll/xóa ticket, nhưng bọc trong backend `IPartyMatchBackend` có atomic record/lease/reaper. Ghi attemptId/ticketId kể cả đường lỗi.
5. Với **N3**, dùng fake/staging backend mô phỏng G02 cancel t=15 và assignment Found t=17. Xác minh **không vào phòng** và cleanup trên server được xác nhận.
6. Với **N4**, đặt deadline **30 s**, bấm Retry **t=31**: có A01/T01 và A02/T02 **nếu T01 đã dọn**; ngược lại Retry bị giữ cho tới khi cleanup terminal.
7. Kết nối qua Relay **trong một nhánh thử client-hosted**, sau đó chạy lại **dedicated server + hai clients**, không nhầm allocation với Matchmaker ticket.
8. Với **N5**, host/leader rời trước cả hai Ready. Server đóng session/lease, G02 quay về party lobby; mở invite cũ phải nhận `Expired/SessionClosed`.
9. Cho G02 mất mạng rồi reconnect vào cùng match còn sống, kiểm tra **matchId, sessionId, generation, score, revision** ở **server + G01 + G02** sau snapshot.
10. Thử hai lô tải thấp/cao độc lập, ghi đúng mẫu số 20 và 40 reconnect attempts, median wait 8/22 s, pass/fail theo ngưỡng; sau đó đo thêm allocation/connection times.

### 15.2. Ma trận 20 ca kiểm thử

| Ca | Tình huống | PASS khi |
| --- | --- | --- |
| **N1** | Protocol 7, cross-play hai bên; Đông 42/90, Tây 130/25 | **Đông**, cả hai ping <120 |
| **N2** | G02 chỉ protocol 6 | Từ chối ticket, hiện hướng dẫn cập nhật |
| **N3** | Cancel t=15, Found t=17 | Found bị loại, không join, ticket/session terminal |
| **N4** | Timeout t=30, Retry t=31 | Ghi T01/T02; T02 chỉ mở sau cleanup T01 |
| **N5** | Host rời trước Ready, mở invite cũ | Đóng S01 và deny invite, G02 về sảnh |
| **T1** | G01/G02 nhấn Find cùng lúc | Backend chỉ một ticket active theo partyId |
| **T2** | Cả hai cùng Mode nhưng khác Protocol | Không gửi vào queue |
| **T3** | Một người bỏ consent cross-play | Không có match mixed-platform |
| **T4** | Một người có ping đúng 120 ms mọi vùng | Không đạt rào `<120 ms` |
| **T5** | Không region chung | Giữ party, báo không vùng phù hợp |
| **T6** | Member rời party khi Creating | Cancel intent theo attempt, dọn ticket trả về muộn |
| **T7** | DeleteTicket trả 503/timeout | ReconcileNeeded; không tạo ticket mới |
| **T8** | CreateTicket response tới sau Cancel | Cleanup theo attempt ID kể cả chưa biết ticket ID |
| **T9** | Assignment thành công nhưng session provisioning fail | Không gọi Netcode StartClient; dọn hosting/record |
| **T10** | Match/session ID khác giữa client và server | Connection approval từ chối |
| **T11** | G02 reconnect cùng Player ID, client ID mới | Rebind đúng avatar và nhận score/revision |
| **T12** | Client retry objective event trùng | Score server chỉ cộng một lần cho cùng objectiveId |
| **T13** | NfE/NGO input ownership sai | Không được phép client sửa trực tiếp authoritative score |
| **T14** | Tải thấp 20 rooms, 19/20 reconnect | 95%, median 8 s → đạt |
| **T15** | Tải cao 80 rooms, 34/40 reconnect | 85%, median 22 s → vi phạm cả hai, log phân rã |

### 15.3. Điều kiện hoàn thành

- Một party, một active ticket **ở backend**, kể cả khi hai thiết bị cùng nhấn Find.
- Không có orphan ticket/assigned session sau N3/N4/N5 theo kết quả reconcile.
- G01/G02 cùng protocol/mode/crossplay, tất cả QoS regions đều được đánh giá **theo từng người**.
- Không tự tách G01/G02 khi hết 30 s.
- Có **ba log server/PC/mobile** cùng match/session/generation, score/revision nhất quán sau reconnect.
- Có báo cáo riêng hai lô tải, chỉ ra tải cao vi phạm và đề xuất **đo thời gian phân bổ phòng, kết nối** trước khi quy nguyên nhân.

## 16. Bài tập tự kiểm tra và tính toán

### Đề bài

1. N1: Đông có G01/G02 lần lượt 42/90 ms, Tây 130/25 ms. Region nào đạt điều kiện **mỗi người <120 ms**? Tại sao không chọn Tây dù một người 25 ms?
2. N2: G02 chỉ protocol 6 trong khi G01 protocol 7. Bạn tạo ticket rồi để server từ chối, hay chặn ở bước nào? Nếu G02 tải bản cập nhật rồi quay lại, cần xác minh những thông tin nào?
3. N3: G02 hủy tại 15 s và callback Found tới ở 17 s. Vì sao chỉ gọi `CancellationToken.Cancel()` không đủ, và tối thiểu phải có những hành động cleanup nào?
4. N4: T01 bắt đầu tại 0 s, timeout 30 s, Retry 31 s. Nếu Delete T01 được xác nhận lúc 30,5 s thì có thể tạo T02 lúc 31 s không? Nếu Delete bị lỗi unknown tới 32 s thì xử lý Retry thế nào?
5. N5: Host rời khi hai người chưa Ready, G02 mở lại join code của S01. Kiểm tra gì để chặn và G02 sẽ ở đâu?
6. Tải thấp: 20 phòng hoạt động, median wait 8 s, reconnect 19/20. Tính tỷ lệ reconnect và PASS/FAIL theo **≤20 s** và **≥90%**.
7. Tải cao: 80 phòng, median wait 22 s, reconnect 34/40. Tính tỷ lệ reconnect và đánh giá hai tiêu chí. Nếu số phòng tăng gấp bốn, có thể quy trực tiếp nguyên nhân cho server allocation không?
8. Tỷ lệ reconnect giảm từ 95% xuống 85%. Giảm bao nhiêu **điểm phần trăm**, bao nhiêu **% tương đối so mức thấp**?
9. Một ticket được poll 4 lần, đều trả cùng `Found(M01)`. Có bao nhiêu **match success logic** được ghi cho attempt đó? Khi có thêm một callback Found sau Cancel, có được cộng thêm success không?
10. Khi G02 reconnect, `connectionId` chuyển 12 → 18, nhưng `matchId=M02`, `session=S02` và `rev=5,score=9` giống nhau trên ba log. Đâu là ID cần giữ ổn định, đâu là ID có thể đổi?
11. NGO: trong mô hình client-server, `IsOwner` và `OwnerClientId` cho biết điều gì? Có được để client tăng trực tiếp score authoritative không?
12. Một backend đã `DeleteTicket(T01)` thành công nhưng vẫn còn Relay allocation hoặc dedicated session S01. Có được báo “không còn phiên thừa” không? Cần dọn gì nữa?

### Tự đối chiếu

- **1:** **Đông**; G01=42, G02=90 đều dưới 120. **Tây không đạt** vì G01=130; trung bình ping không thay quy tắc từng người.
- **2:** **Chặn sớm ở admission/UI và kiểm tra lại ở backend**; thông báo yêu cầu cập nhật lên **protocol 7**. Sau update, xác minh cả hai thực dùng protocol 7, cùng mode, consent cross-play, party membership/QoS còn hợp lệ trước khi tạo ticket.
- **3:** CancellationToken chỉ dừng chờ phía client, không đảm bảo xóa ticket server. Tombstone attempt, DeleteTicket, chặn join, reconcile session/allocation phát sinh; callback Found t=17 **bị bỏ qua**, không vào phòng.
- **4:** Nếu terminal confirmed lúc 30,5 s, **có thể** tạo attempt mới/T02 lúc 31 s. Nếu chưa xác nhận (đến 32 s vẫn unknown), **không** tạo T02 ở t=31; giữ ReconcileNeeded và ghi retry intent.
- **5:** Server kiểm `sessionId=S01`, `roomGeneration`, trạng thái **Closed/Revoked** và join nonce; từ chối invite cũ, đưa G02 về **party lobby**, không tự tạo room mới.
- **6:** `19/20×100=95%`, median **8 s ≤20** → **cả hai đạt**. “20 phòng” chỉ là tải, không tự coi tất cả là 20 tickets.
- **7:** `34/40×100=85%`, median **22 s >20** và **85%<90%** → **vi phạm cả hai**. Chưa biết nguyên nhân; phải đo thời gian queue, server allocation/provisioning, Relay/direct connect và reconnect.
- **8:** **10 điểm phần trăm**; giảm tương đối `(95−85)/95×100≈10,53%`.
- **9:** **Một** match outcome logic cho attempt đang active, không đếm 4 lần polling. Late Found sau Cancel chỉ là `late_assignment_discarded`, **không** tính success.
- **10:** Ổn định: authenticated Player ID, `matchId`, `sessionId`, generation và score/revision của cùng snapshot; có thể đổi: **connectionId** khi reconnect. Ticket/attempt ID phản ánh lần tìm ban đầu, không thay mỗi lần reconnect.
- **11:** `OwnerClientId/IsOwner` xác định chủ sở hữu input hoặc quyền điều khiển được cấu hình của NetworkObject. Với topology client-server, server vẫn quyết định authoritative gameplay; client chỉ gửi request/input được xác minh, không tự tăng score server.
- **12:** **Không.** Còn session/Relay/hosting lease thì có thể vẫn tốn tài nguyên hoặc cho người chơi reconnect nhầm. Phải close session/ready room, revoke join nonce/invite, dừng network và release hosting allocation theo topology; xác minh terminal rồi mới cho attempt mới.

## 17. Troubleshooting, checklist và tài liệu chính thức

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Hai người trong cùng party nhưng vào hai phòng khác | G01/G02 tự gọi ticket riêng | Tạo **một `List<Player>`** trong ticket và khóa active party |
| Một điện thoại protocol 6 vẫn join được protocol 7 | Chỉ kiểm ở UI, không có server rule | Hard rule protocol, validate lại khi connection approval |
| Khu Tây được chọn dù G01 130 ms | Chọn ping trung bình/tối thiểu | Ràng buộc **mọi player <120 ms** rồi mới xếp hạng vùng |
| Đã bấm Cancel nhưng vào phòng sau 2 s | Chỉ hủy Task, không tombstone và reject late result | Revoke attempt phía server trước, DeleteTicket và chặn join |
| Timeout rồi Retry tạo ticket song song | Dọn T01 chưa xác nhận | ReconcileNeeded; chặn create T02 tới khi terminal |
| Ticket deleted nhưng server vẫn chạy | Không close session/hosting lease | Dọn resource ở hosting và session layer riêng |
| Leader rời trước Ready nhưng invite cũ join được | Invite không có generation/revocation | Gắn session generation, validation server, deny stale |
| `GetTicketAsync` spam 60 lần/s | Poll trong `Update` | Chỉ poll ~1s hoặc chậm hơn, backoff 429 |
| Matchmaker tìm thấy trận nhưng kết nối thất bại | Assignment ≠ connection; endpoint/Relay/port lỗi | Tách log T_alloc/T_connect, kiểm tra transport |
| Hai người Ready nhưng điểm khác nhau | Client tự quản score hoặc snapshot chưa cùng revision | Server-authoritative score, await cùng revision |
| G02 reconnect thành một player mới | Chỉ dựa vào client connection ID | Map authenticated Player ID và member, rebind avatar |
| Reconnect 85% nhưng báo PASS | Chỉ xem tổng hoặc số phòng | Dùng 34/40=85%, so với ≥90% |
| Median wait tăng rồi kết luận “Matchmaker chậm” | Chưa đo allocation/handshake | Phân rã từng giai đoạn và P95/P99 |
| Group matchmaking qua Session API tạo một ticket/player | Dùng API high-level không hỗ trợ party contract đang cần | Dùng low-level group ticket/backend điều phối |
| Join code bị lộ/trùng dùng lại | Không kiểm trạng thái server khi Join | Short-lived token + generation, auth/nonce và revoke |
| Server crash mà ticket còn mở | Cleanup phụ thuộc OnDisable phía client | Durable attempt record, TTL/reaper, idempotent deletion |
| Login thất bại/Unauthorized Matchmaker | Chưa UGS Authentication hoặc token expired | Initialize/re-auth đúng, không log access token |

**Checklist trước khi hoàn thành bài:** đúng một pair `INFO/Markdown` đã giao; **party G01+G02** vẫn nguyên khi timeout; một ticket/party; server rule mode/protocol/cross-play/QoS; vùng Đông đạt N1; N2 từ chối; N3 không join late assignment; N4 hai ID nhưng không overlap; N5 đóng phòng và invite; Matchmaker không bị đánh đồng Relay; chọn NGO hoặc NfE; dedicated server và hai client có 3 log cùng match/score; đo hai lô tải riêng và báo cáo tải cao không đạt.

### Tài liệu Unity chính thức

- [Unity Multiplayer Services SDK — tổng quan Sessions, Matchmaker và Relay](https://docs.unity.com/en-us/mps-sdk)
- [Unity Multiplayer Services SDK — Get started with matchmaking](https://docs.unity.com/en-us/mps-sdk/matchmaking/get-started-mm)
- [Unity Multiplayer Services SDK — Matchmaker ticket flow](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-ticket-flow)
- [Unity Multiplayer Services SDK — Matchmaker rate limits](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-rate-limits)
- [Unity Multiplayer Services SDK — Advanced matchmaking và QoS](https://docs.unity.com/en-us/mps-sdk/adv-matchmaking)
- [Unity Multiplayer Services SDK — Matchmaker rules](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-rules)
- [Unity Matchmaker — IMatchmakerService (Create/Get/Delete ticket)](https://docs.unity.cn/Packages/com.unity.services.matchmaker@1.1/api/Unity.Services.Matchmaker.IMatchmakerService.html)
- [Unity Matchmaker — Player và QoSResults](https://docs.unity.cn/Packages/com.unity.services.matchmaker@1.1/api/Unity.Services.Matchmaker.Models.Player.html)
- [Unity Multiplayer Services SDK — Matchmaking to a local server](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-local-server)
- [Unity Multiplayer Services SDK — Sessions overview](https://docs.unity.com/en-us/mps-sdk/sessions-overview)
- [Unity Multiplayer Services SDK — Reconnect và joined sessions](https://docs.unity.com/en-us/mps-sdk/get-joined-lobbies)
- [Unity Netcode for GameObjects — Ownership](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects@2.6/manual/terms-concepts/ownership.html)
- [Unity Netcode for Entities 1.4 — GhostOwner](https://docs.unity.cn/Packages/com.unity.netcode@1.4/api/Unity.NetCode.GhostOwner.html)
- [Unity Netcode for Entities 1.4 — Ghost snapshots](https://docs.unity.cn/Packages/com.unity.netcode@1.4/manual/ghost-snapshots.html)
- [Unity Multiplayer Services — Matchmaker logging](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-logs)
- [Unity Multiplayer Services 2.5.0 — Cancel MatchmakeSessionAsync patch notes (19/11/2026)](https://discussions.unity.com/t/multiplayer-services-package-2-5-0-is-now-available/1742326)
