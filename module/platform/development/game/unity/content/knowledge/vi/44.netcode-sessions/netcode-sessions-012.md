# Dựng bản Dedicated Server và xác minh hai máy khách cùng nhận một kết quả cuối trận

Một trò chơi hợp tác hai người có thể chạy tốt trong **Host mode** nhưng sai khi tách ra **Dedicated Server + hai Client**: một bên hiện “Thắng” còn bên kia vẫn chờ, điểm cuối trận bị cộng hai lần sau reconnect, hoặc client nhận kết quả của một yêu cầu ghép trận đã hủy. Muốn kiểm được tính đúng, phải phân định **ai có quyền quyết định kết quả**, **phiên nào còn hợp lệ**, **kênh mạng nào đưa state đến client**, rồi đối chiếu ba nhật ký từ các tiến trình độc lập.

Bài thuộc chương **Phiên chơi với Netcode** của **GAME_UNITY**: phát triển/phát hành trò chơi trong Unity, sử dụng Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **dựng Dedicated Server** với **Netcode for GameObjects (NGO)**, kết nối **G01 và G02** từ máy tính/điện thoại và chứng minh **cả hai nhận cùng bản ghi kết quả cuối trận do server phát hành**. Bài cũng liên kết ghép trận, Relay, vòng đời request và reconnect theo dữ kiện thực hành đã giao.

> **Bối cảnh thực hành: `kiem-thu-ghep-tran` — “Từ hàng chờ đến phiên chơi hai người”.** Đây là **một bài duy nhất**; các ca **N1–N5 độc lập**, không gộp thời điểm hoặc kết quả của một ca sang ca khác. Mọi giới hạn QoS, thời gian chờ, tỷ lệ nối lại và điểm cuối trận ngoài dữ kiện đề cho đều là quy ước của nhóm học, **không phải mặc định Unity**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác nhau giữa **Dedicated Server**, **Host/Client**, **party**, **Matchmaker ticket**, **Multiplayer Session**, **Relay allocation** và **Netcode connection**.
- So sánh cách biểu diễn người chơi, quyền điều khiển và dữ liệu đồng bộ trong **Netcode for GameObjects** với **Netcode for Entities**; chọn hướng phù hợp bài lab.
- Tạo **Build Profile dành cho Server** và Player builds, chạy server/Client trong các process độc lập qua Unity Transport.
- Định nghĩa hợp đồng **cùng mode, protocol, crossplay** và chọn region khi **cả hai** có latency **dưới 120 ms**.
- Giữ tối đa **một request tìm trận đang hoạt động cho một party**, dùng `requestId` và **generation/epoch** để từ chối phản hồi đến muộn.
- Kiểm các ca hủy ở giây 15/nhận kết quả giây 17, timeout giây 30/thử lại giây 31 và lời mời đã hết hiệu lực.
- Dùng **server-authoritative `NetworkVariable`** lưu **một snapshot kết quả cuối trận**, kể cả khi client reconnect hoặc vào muộn.
- Phân biệt **client đã kết nối**, **đã đồng bộ Scene/NetworkObject**, **đã Ready** và **đã nhận kết quả cuối**.
- Đối chiếu các trường `matchId`, `requestId`, `resultId`, `revision`, `teamScore`, `phase` giữa nhật ký server/G01/G02.
- Tính và đánh giá số liệu đợt tải **20 phòng / 8 giây / 19÷20** và **80 phòng / 22 giây / 34÷40** theo yêu cầu chất lượng đề bài.
- Sử dụng log, Profiler và network metrics để tìm chi phí **phân bổ phòng** và **thiết lập kết nối**, không vội kết luận nguyên nhân từ số phòng.

## 2. Chọn hướng Netcode: GameObjects hay Entities?

Unity cung cấp hai nhánh Netcode chính. Cả hai có thể phối hợp với hạ tầng multiplayer phù hợp, nhưng **không dùng chung API gameplay**.

| Khía cạnh | **Netcode for GameObjects (NGO)** | **Netcode for Entities (NfE)** |
| --- | --- | --- |
| Mô hình | `GameObject`, `NetworkObject`, `NetworkBehaviour`, Prefab/Scene. | ECS World, Entity, ghost snapshots, system groups. |
| Người chơi | Thường là player prefab có `NetworkObject`, `OwnerClientId`; có thể có server-owned match object. | Player/entity/ghost, liên kết connection/network ID; thường dùng `GhostOwner` khi cần owner-predicted hoặc command targeting. |
| Điều khiển | Client gửi ý định qua RPC/input, server kiểm và cập nhật state; ownership không tự bằng quyền quyết định mọi thứ. | Client gửi input/commands; server-authoritative simulation, predicted/interpolated ghosts và reconciliation theo Netcode for Entities. |
| Kết quả tồn tại | `NetworkVariable<T>` trên một networked object; Client vào muộn nhận trạng thái hiện tại. | Ghost component chứa trạng thái cuối, gửi qua snapshot; Client có logic đọc và hiển thị theo ghost/system. |
| Khi phù hợp | Game nhỏ/vừa, đã dùng MonoBehaviour/Prefab, muốn lab nhanh. | Trò chơi ECS/DOTS có nhiều đối tượng và hệ prediction/serialization phức tạp. |
| Cần thận trọng | Một client sở hữu object **không** được tự ý viết kết quả trận nếu server authority là luật. | `GhostOwner` xác định quan hệ owner/prediction, **không** biến kết quả client thành authority. |

**Chọn NGO cho bài này** vì bài thực hành cần xác nhận kết quả cuối qua ba process, không cần viết ECS GhostAuthoring hay prediction pipeline. Ví dụ dùng cấu trúc **server-authoritative**; NGO hiện có tùy chọn distributed authority trong topology khác, nhưng **không dùng** tùy chọn đó cho lab.

### 2.1. Ai thực sự được quyết định kết quả?

- **G01/G02:** gửi **input hoặc tín hiệu “Đã sẵn sàng”**, không tự tạo bản ghi “Thắng, điểm 10”.
- **Dedicated Server:** xác thực người gửi và phase, thực hiện logic game, quyết định kết quả đúng **một lần**, phát hành snapshot có `resultId`.
- **Client:** đọc state từ server, chỉ hiển thị và ghi log; không tự “cộng điểm để bù packet” hay chỉnh `NetworkVariable`.
- **Backend/Matchmaker:** quyết định ai có quyền vào match nào, protocol nào, ticket nào còn hợp lệ. NGO chỉ đồng bộ **sau khi kết nối**, không thay dịch vụ ghép trận.

Với NGO, `NetworkVariable` thích hợp cho trạng thái **còn ý nghĩa với client kết nối sau**; RPC thích hợp cho sự kiện tức thời. Một popup cuối trận có thể được kích hoạt bởi event nhưng **nguồn sự thật** phải là một trạng thái server persistent để client nối lại vẫn nhận.

## 3. Phân tách ghép trận, kết nối và mô phỏng gameplay

```mermaid
flowchart LR
    A["G01 + G02<br/>party P-COOP"]
    B["Matchmaker<br/>ticket / mode / protocol / QoS"]
    C["Allocation / Session<br/>matchId + requestId + endpoint"]
    D["Transport<br/>Direct IP hoặc Relay"]
    E["NGO Dedicated Server<br/>Ready / authoritative score"]
    F["G01 Client"]
    G["G02 Client"]
    A --> B --> C --> D --> E
    E --> F
    E --> G
```

| Thành phần | Trả lời câu hỏi | **Không** làm thay |
| --- | --- | --- |
| **Party** | Nhóm nào đi cùng nhau, ai là trưởng nhóm, một yêu cầu còn hiệu lực hay không. | Không tự ghép/khởi động server. |
| **Matchmaker** | Ghép các yêu cầu theo queue/rules: mode, protocol, crossplay, QoS, party. | Không tự đồng bộ gameplay bằng `NetworkVariable`. |
| **Server allocation / Multiplayer Session** | Match nào được tạo, người chơi nào thuộc phiên, endpoint và vòng đời session. | Không phải persistent Cloud Save hoặc một network snapshot. |
| **Unity Transport (Direct)** | Client đi tới IP/port của Dedicated Server. | Không giải NAT/Firewall công cộng tự động. |
| **Relay** | Cung cấp đường chuyển tiếp mạng cho topology cần Relay. | **Không phải Matchmaker**; không tự áp mode/protocol/điểm trận. |
| **NGO** | Connection, NetworkObject, RPC, replication và gameplay state. | Không tự thực hiện chính sách login/reconnect/Matchmaker ticket. |

**Đường kiểm trong mạng nội bộ:** **Matchmaker/adapter tạo assignment → Dedicated Server có IP/port → G01/G02 dùng `UnityTransport.SetConnectionData` kết nối trực tiếp.** Trong môi trường vận hành có hosting/Multiplayer Services, Matchmaker ticket đi qua allocation và trả thông tin kết nối; API/flow phụ thuộc **MPS SDK/package version**.

**Relay không bắt buộc với Dedicated Server.** Đường hosting chuyên dụng thường dùng **Direct Network**; nếu server cần Relay theo kiến trúc, cần cấu hình Relay cho **server và clients** có kiểm chứng, không tự coi join code Relay chính là mã ticket của Matchmaker. Với phiên người chơi làm Host, Relay có luồng allocation/join code riêng. Multiplayer Services **Sessions API** có thể thống nhất một số thao tác nhưng các thực thể **Matchmaker match**, **Session** và **Relay allocation** vẫn có lifecycle khác nhau.

### 3.1. Danh tính tuyệt đối không được nhập nhằng

| ID | Vòng đời | Ai cấp | Dùng để |
| --- | --- | --- | --- |
| `partyId` | Trong khi nhóm G01/G02 còn tồn tại. | Party service/game. | Một yêu cầu tìm trận hiệu lực cho cả party. |
| `requestId / ticketId` | Một lượt tìm trận; N4 retry phải dùng **ID mới**. | Matchmaking client/server service. | Chặn response cũ, audit, cancel. |
| `generation` | Tăng mỗi khi tạo request mới của party. | Gate/backend. | Race với callback cũ. |
| `matchId` | Một phiên trò chơi được tạo hợp lệ. | Matchmaker/session backend. | Chống lạc kết quả sang phòng khác. |
| `resultId` | Một **kết quả cuối** authoritative. | Dedicated Server/game backend. | Chống xử lý hai lần, đối chiếu ba log. |
| `NGO clientId` | Mỗi kết nối transport của Client. | NGO server runtime. | Tra RPC sender; **có thể đổi sau reconnect**. |
| `stablePlayerId` | Tài khoản/người chơi G01/G02 theo hệ đáng tin. | Authentication/backend. | Gắn lại nhân vật và quyền sau reconnect. |

**Trong ví dụ local** có thể dùng nhãn G01/G02 và requestId cố định trên command line để kiểm đường dữ liệu. **Không coi chuỗi do Client tự khai là bằng chứng danh tính hay vé hợp lệ trong production.** Backend phải xác thực ticket/signed claims, bảo vệ replay/expiry và kiểm session entitlement server-side.

## 4. Đề thực hành `kiem-thu-ghep-tran`: dữ liệu chính xác

Hai người chơi **G01 (máy tính)** và **G02 (điện thoại)** muốn tham gia một trận **hợp tác**. Quy ước nhóm học:

- Mỗi **party** chỉ có **một request tìm trận còn hiệu lực**. Trong bài, giả định G01 và G02 cùng party `P-COOP`; nếu họ tìm dưới hai party độc lập thì ràng buộc được áp **riêng từng party**.
- Chỉ ghép khi **cùng chế độ chơi**, **cùng giao thức** và **cả hai đồng ý chơi chéo**.
- Ưu tiên region gần nhất **trong tập region mà mỗi người đo được độ trễ dưới 120 ms**. Một người 25 ms không bù được người còn lại 130 ms.
- **Hết hạn không được tự tách nhóm.** Party vẫn nguyên thành phần, có thể thử lại bằng request mới.
- Mã request/phiên **hết hiệu lực không được đưa Client vào phòng** dù server trả kết quả muộn.

### 4.1. Năm ca độc lập — trước khi xem đáp án

| Ca | Dữ kiện từ đề | Cần quan sát |
| --- | --- | --- |
| **N1** | Cả hai **giao thức 7**, **bật crossplay**. Region **Đông** có latency G01 **42 ms**, G02 **90 ms**; region **Tây** G01 **130 ms**, G02 **25 ms**. | Chọn region đủ điều kiện **cho cả hai**. |
| **N2** | Điện thoại G02 **chỉ hỗ trợ giao thức 6**. | Không tham gia phòng sai protocol; thông báo/đề nghị cập nhật. |
| **N3** | G02 **hủy ở giây 15**, callback “ghép thành công” về **giây 17**. | Không tự chuyển vào phòng ngoài ý muốn. |
| **N4** | Request **timeout ở giây 30**, người chơi nhấn **thử lại ở giây 31**. | Lưu **hai request IDs khác nhau**, kết thúc rõ request cũ. |
| **N5** | **Chủ phòng rời trước khi hai người cùng Ready**, một lời mời cũ được mở lại. | Đóng session theo luật bài; người còn lại về sảnh, lời mời cũ vô hiệu. |

Các mốc N3 và N4 thuộc **hai lần chạy khác nhau**; không xem t=15 và t=30 là cùng một lịch tiến trình bắt buộc. Đề không đưa **mode name** cụ thể, nên mã mẫu dùng `Coop` làm **nhãn do bài thực hành đặt**; giao thức **7** và ngưỡng **<120 ms** là dữ kiện thật của ca.

### 4.2. Dữ liệu tải — chưa kết luận ngay

| Đợt | Phòng hoạt động | Trung vị chờ trận | Nối lại thành công | Điều kiện của nhóm |
| --- | ---: | ---: | ---: | --- |
| **Thấp** | **20** | **8 giây** | **19/20** | Median **≤20 giây** và reconnect **≥90%**. |
| **Cao** | **80** | **22 giây** | **34/40** | Median **≤20 giây** và reconnect **≥90%**. |

Giữ số đo **requestId** và trạng thái terminal của nó để không đếm hai lần khi callback về muộn. Bài yêu cầu đo thêm **thời gian phân bổ server/phòng** và **thời gian kết nối client tới server**, không tự khẳng định “80 phòng là nguyên nhân” chỉ từ hai dòng số liệu.

## 5. State machine: Request và Session phải độc lập

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Searching: Start ticket (new ID + generation)
    Searching --> Matched: offer current and valid
    Searching --> Canceled: user cancel
    Searching --> Expired: timeout at 30s
    Searching --> Failed: error
    Canceled --> [*]
    Expired --> [*]
    Failed --> [*]
    Matched --> [*]
```

**`Canceled`, `Expired`, `Failed` và `Matched` là terminal của một request.** Đợt thử lại N4 **tạo object request mới**, không đổi object cũ về `Searching`. Request terminal không được nhận lại thành công vì có một callback đến trễ.

Session có vòng đời riêng:

```mermaid
stateDiagram-v2
    [*] --> Allocated
    Allocated --> WaitingReady: server online + clients admitted
    WaitingReady --> Playing: G01 & G02 both Ready
    WaitingReady --> Closed: leader left / ticket revoked / session expired
    Playing --> Finished: server finalizes
    Playing --> Closed: server ends session by policy
    Finished --> Closed: cleanup after result acknowledged
    Closed --> [*]
```

**Một Matchmaker offer đến không đồng nghĩa Client đã Ready.** Backend chỉ cấp endpoint/assignment, Transport cần kết nối, NGO còn phải sync Scene/NetworkObject, game logic còn phải xác thực player và xác nhận Ready. **Không giữ lời mời cũ mở mãi**: server/backend phải kiểm session epoch, expiry và entitlement khi client cố tham gia lại.

### 5.1. Bất biến cần assert

1. **≤ 1 active ticket/party:** không submit tìm trận mới trong khi request cũ còn `Searching`; riêng khi đã terminal thì mới retry.
2. **Không nhận offer sai ID/generation:** callback t=17 không thể hồi sinh request bị cancel t=15.
3. **Không tạo room từ ticket cũ:** nếu allocation đã được tạo trước khi client phát hiện stale offer, cần **release/close** ở service sở hữu nó.
4. **Không tự chia party** khi timeout: roster G01/G02 vẫn đi cùng nhau, nếu retry phải đánh giá lại cả hai.
5. **Server authority:** cùng một match tạo tối đa **một kết quả cuối cho một revision**; Client không được tự phát minh điểm.
6. **Kết quả đồng nhất:** ba log server/G01/G02 cùng `matchId`, `requestId`, `resultId`, `revision` và `teamScore`. Không dùng thứ tự log do clock khác nhau làm bằng chứng chính.

## 6. Code 1 — Quy tắc chọn vùng và giao thức, dễ unit test

Tạo `Assets/Scripts/Matchmaking/CoopMatchPolicy.cs`. Thuật toán chỉ nhận dữ liệu **đã đo/đã xác minh bởi hệ backend**; đoạn demo chọn region bằng **minimax latency** (thấp nhất theo người có ping cao hơn), phá hòa bằng tổng ping rồi tên region. Đây là **quy tắc ưu tiên bổ sung của bài**, không phải API Matchmaker mặc định.

```csharp
using System;
using System.Collections.Generic;

public sealed class CoopPlayerCandidate
{
    public string PlayerId;
    public string Mode;
    public int Protocol;
    public bool CrossplayOptIn;
    public readonly Dictionary<string, int> LatencyMs =
        new Dictionary<string, int>();
}

public static class CoopMatchPolicy
{
    // "Dưới 120" nghĩa là < 120, không phải <= 120.
    public static bool TryChooseRegion(
        CoopPlayerCandidate a,
        CoopPlayerCandidate b,
        int latencyCapMs,
        out string chosen,
        out string reason)
    {
        chosen = null;
        reason = "";

        if (a == null || b == null ||
            a.Mode != b.Mode ||
            a.Protocol != b.Protocol)
        {
            reason = "Cần cùng mode và protocol; hãy cập nhật.";
            return false;
        }

        if (!a.CrossplayOptIn || !b.CrossplayOptIn)
        {
            reason = "Cả hai phải đồng ý chơi chéo.";
            return false;
        }

        int bestWorst = int.MaxValue;
        int bestSum = int.MaxValue;

        foreach (var kv in a.LatencyMs)
        {
            int otherMs;
            if (!b.LatencyMs.TryGetValue(kv.Key, out otherMs))
                continue;

            int x = kv.Value;
            int y = otherMs;
            if (x < 0 || y < 0 ||
                x >= latencyCapMs || y >= latencyCapMs)
                continue;

            int worst = Math.Max(x, y);
            int sum = x + y;
            bool better = chosen == null ||
                worst < bestWorst ||
                (worst == bestWorst && sum < bestSum) ||
                (worst == bestWorst && sum == bestSum &&
                 string.CompareOrdinal(kv.Key, chosen) < 0);

            if (!better) continue;
            chosen = kv.Key;
            bestWorst = worst;
            bestSum = sum;
        }

        if (chosen == null)
        {
            reason = "Không có vùng nào đủ QoS cho cả hai.";
            return false;
        }

        return true;
    }
}
```

**Không được để Client đổi payload và tự tuyên bố protocol 7 để qua cửa.** Matchmaker/Allocation/Server phải thống nhất build protocol, hàng đợi, quyền chơi chéo và version check dựa trên dữ liệu đáng tin. Network handshake NGO còn cần tương thích NetworkConfig; nó **không thay** contract giao thức sản phẩm.

## 7. Code 2 — `MatchAttemptGate.cs` chống callback muộn và đếm hai lần

Tạo một lớp C# thuần, không phụ thuộc Unity, để xử lý `requestId`, `generation`, timeout và terminal state. Mỗi party sở hữu **một instance**; hệ thống thật lưu trạng thái bền vững trong backend nếu nhiều process cùng xử lý.

```csharp
using System;
using System.Collections.Generic;

public enum AttemptStatus
{
    Searching,
    Matched,
    Canceled,
    Expired,
    Failed
}

public sealed class AttemptRecord
{
    public string RequestId;
    public long Generation;
    public double StartedAtSeconds;
    public AttemptStatus Status;
    public bool MetricCounted;
}

public sealed class MatchAttemptGate
{
    private readonly Dictionary<string, AttemptRecord> history =
        new Dictionary<string, AttemptRecord>();

    private string activeRequestId;
    private long nextGeneration;

    public string ActiveRequestId => activeRequestId;

    public bool TryBegin(
        string requestId, double now, out long generation)
    {
        generation = 0;

        if (string.IsNullOrEmpty(requestId) ||
            activeRequestId != null ||
            history.ContainsKey(requestId))
            return false;

        AttemptRecord record = new AttemptRecord
        {
            RequestId = requestId,
            Generation = ++nextGeneration,
            StartedAtSeconds = now,
            Status = AttemptStatus.Searching
        };

        history.Add(requestId, record);
        activeRequestId = requestId;
        generation = record.Generation;
        return true;
    }

    public bool TryCancel(string requestId) =>
        EndActive(requestId, AttemptStatus.Canceled);

    public bool TryExpire(string requestId, double now,
                          double timeoutSeconds)
    {
        AttemptRecord record;
        if (!IsActive(requestId, out record) ||
            now - record.StartedAtSeconds < timeoutSeconds)
            return false;

        return EndActive(requestId, AttemptStatus.Expired);
    }

    public bool TryAcceptOffer(
        string requestId, long generation,
        double now, double timeoutSeconds)
    {
        AttemptRecord record;
        if (!IsActive(requestId, out record) ||
            record.Generation != generation)
            return false;

        if (now - record.StartedAtSeconds >= timeoutSeconds)
        {
            EndActive(requestId, AttemptStatus.Expired);
            return false;
        }

        return EndActive(requestId, AttemptStatus.Matched);
    }

    // Dùng khi service phản hồi error có mã request.
    public bool TryFail(string requestId) =>
        EndActive(requestId, AttemptStatus.Failed);

    public bool TryRecordTerminalMetricOnce(
        string requestId, out AttemptStatus terminalStatus)
    {
        terminalStatus = AttemptStatus.Searching;
        AttemptRecord record;
        if (!history.TryGetValue(requestId, out record) ||
            record.Status == AttemptStatus.Searching ||
            record.MetricCounted)
            return false;

        record.MetricCounted = true;
        terminalStatus = record.Status;
        return true;
    }

    public bool TryGet(
        string requestId, out AttemptRecord record) =>
        history.TryGetValue(requestId, out record);

    private bool IsActive(
        string requestId, out AttemptRecord record)
    {
        return requestId == activeRequestId &&
               history.TryGetValue(requestId, out record) &&
               record.Status == AttemptStatus.Searching;
    }

    private bool EndActive(string requestId, AttemptStatus terminal)
    {
        AttemptRecord record;
        if (!IsActive(requestId, out record))
            return false;

        record.Status = terminal;
        activeRequestId = null;
        return true;
    }
}
```

### 7.1. N3 và N4 diễn ra thế nào?

- **N3:** tạo ticket `REQ-N3-A`, cancel ở **15 s** → trạng thái `Canceled`. Callback thành công ở **17 s** gọi `TryAcceptOffer` → **false**; không điều hướng vào gameplay. Nếu bên provider đã allocate một room/Relay allocation, **báo service sở hữu để giải phóng theo API đúng version**. Không tự assume hủy CancellationToken luôn ngăn được callback.
- **N4:** tạo ticket `REQ-N4-A`, timeout ở **30 s** (điều kiện `>= 30`). Ở **31 s**, tạo `REQ-N4-B` với **generation mới**, giữ history A là `Expired`. Callback mang A không thể được chấp nhận dưới B. Party G01/G02 **không bị tách tự động**.
- **Metric:** `TryRecordTerminalMetricOnce` chỉ trả true lần đầu của từng request terminal; callback thứ hai không làm tăng tổng lượt tìm/nối lại.

**Giới hạn:** lớp demo quản lý trạng thái **trong RAM** và **một party trong một process**, chưa đủ để khóa race ở backend nhiều instance. Production cần **atomic compare-and-set / idempotency key, durable ticket ledger, expiration/cleanup worker**, đặc biệt khi yêu cầu hủy và allocation hoàn tất gần đồng thời. Mỗi callback được gắn **requestId + generation + session epoch**.

### 7.2. Pseudocode tích hợp Matchmaker theo phiên bản

```text
request = ticketGate.TryBegin(newUniqueRequestId, monotonicNow)
  -> submit ONE party ticket with verified mode/protocol/crossplay/QoS
  -> await Matchmaker outcome for this exact requestId
  -> if result arrives:
       if ticketGate.TryAcceptOffer(id, generation, monotonicNow, 30):
          verify allocation + sessionId + ticket validity on server
          connect via Direct Network or configured Relay transport
       else:
          do NOT StartClient; release unclaimed offer/resource if created
  -> on Cancel/Timeout:
       mark local request terminal immediately
       send cancel/delete ticket to provider, handle eventual replies
       do NOT split G01/G02
```

Đây là **pseudocode kiến trúc**, không phải C# API Unity có thể dán trực tiếp. MPS SDK có phiên bản sử dụng `MatchmakeSessionAsync` và `CancellationToken`, nhưng **không giả định** cancellation token đủ để hủy hết server allocation; phải đọc tài liệu version, theo dõi server-side ticket cleanup và late-response handling. Đặc biệt **không gán “ticket = Relay join code”**.

## 8. Chuẩn bị Scene để chạy Dedicated Server và hai Client

### 8.1. Package và kiến trúc demo

- Unity phiên bản có **Dedicated Server Build Target/Build Profiles**, cài module Server phù hợp máy build.
- **Netcode for GameObjects** bản có cú pháp `[Rpc(SendTo.Server)]` (ví dụ NGO 2.x), **Unity Transport**, **Collections** và các dependencies theo Package Manager.
- Scene `CoopMatchLab`, trong build scene list cho **Server và Client**.
- **GameObject NetworkManager:** gắn `NetworkManager` + `UnityTransport` + `CoopLabBootstrap`.
- **GameObject MatchAuthority:** gắn `NetworkObject` + `CoopMatchAuthority`. Đây là **in-scene placed NetworkObject**, được sync bằng NGO Scene Management.
- **Client-only Canvas**: một Button **Ready**, label **MatchId / Score / Phase**, nút **Trở về sảnh**, gắn `CoopLabResultPanel` (mục 11). Tắt UI Canvas bằng xử lý `UNITY_SERVER` hoặc cấu hình platform nếu server vẫn có prefab UI.
- Trong bản lab **không tạo Player Prefab** vì cần kiểm final state trước; Connection Approval đặt `CreatePlayerObject = false`. Game thật có avatar phải cấu hình Player Prefab/ownership và authorization phù hợp.

```text
CoopMatchLab
├── NetworkManager
│   ├── UnityTransport
│   └── CoopLabBootstrap
├── MatchAuthority
│   ├── NetworkObject             (in-scene)
│   └── CoopMatchAuthority        (NetworkVariable<CoopSnapshot>)
└── ClientCanvas
    ├── ReadyButton
    ├── TerminalResultLabel
    ├── ReturnToLobbyButton
    └── CoopLabResultPanel
```

**Không để hai NetworkManager hoạt động trong cùng Player.** Đối chiếu Netcode configuration, Prefab list, Scene Management và package versions giữa server và hai clients. Với build **Server**, đây là một process khác, **không có local player** (khác Host mode).

### 8.2. Thỏa thuận kết quả demo

Khi **G01 và G02 đều gửi Ready** và server xác minh chúng thuộc đúng phiên, server chạy một bước **giả lập kết thúc sau 2 giây unscaled** rồi phát hành:

- `phase = Finished`;
- `teamScore = 10` (**điểm giả định của bài lab**, không có trong dữ kiện N1–N5);
- `revision = 1`;
- `resultId = matchId + "-final-v1"`;
- cùng `matchId` và `requestId` đã gắn khi khởi tạo server.

**Điểm 10 không được cộng từ Client.** Khi đưa vào game thật, thay timer bằng **server-validated gameplay objective/combat end condition** và ghi dữ liệu bền vững nếu cần sau khi tắt process. Tất cả trường cuối nằm trong **một snapshot**, hạn chế UI đọc “đã Finished” nhưng score vẫn là bản cũ ở cùng một update.

## 9. Code 3 — `CoopLabBootstrap.cs`: role, cổng và approval trong lab

Tệp này chỉ là **harness localhost/LAN**. Payload gồm ID G01/G02 là **dữ liệu tự khai không có chữ ký**, vì vậy **không được đưa nguyên mẫu connection approval này vào production**. Trong production, server phải xác minh session ticket/claims với Authentication/Matchmaker/backend để chống giả mạo G01, replay ticket, lách phiên/crossplay.

```csharp
using System;
using System.Collections.Generic;
using System.Text;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;

public sealed class CoopLabBootstrap : MonoBehaviour
{
    [SerializeField] private NetworkManager manager;
    [SerializeField] private UnityTransport transport;

    [Header("Local/LAN test configuration")]
    [SerializeField] private string roomId = "COOP-LAB-01";
    [SerializeField] private string requestId = "REQ-LAB-01";
    [SerializeField] private string localPlayerId = "G01";
    [SerializeField] private string mode = "Coop";
    [SerializeField] private int protocol = 7;
    [SerializeField] private bool crossplay = true;
    [SerializeField] private string address = "127.0.0.1";
    [SerializeField] private ushort port = 7777;

    private readonly Dictionary<ulong, string> roster =
        new Dictionary<ulong, string>();
    private bool roomOpen = true;

    public event Action<string> PlayerLeft;

    public string RoomId => roomId;
    public string RequestId => requestId;
    public string LocalPlayerId => localPlayerId;

    private void Awake()
    {
        if (manager == null)
            manager = GetComponent<NetworkManager>();
        if (transport == null)
            transport = GetComponent<UnityTransport>();

        if (manager == null || transport == null)
        {
            Debug.LogError("Thiếu NGO NetworkManager/UTP.", this);
            enabled = false;
            return;
        }

        manager.ConnectionApprovalCallback += Approve;
        manager.OnClientDisconnectCallback += OnDisconnect;
    }

    private void Start()
    {
        roomId = Arg("lab-room", roomId);
        requestId = Arg("lab-request", requestId);
        localPlayerId = Arg("lab-player", localPlayerId);
        mode = Arg("lab-mode", mode);
        address = Arg("lab-address", address);

        int parsed;
        if (int.TryParse(Arg("lab-protocol",
            protocol.ToString()), out parsed))
            protocol = parsed;
        if (int.TryParse(Arg("lab-port",
            port.ToString()), out parsed) &&
            parsed > 0 && parsed <= ushort.MaxValue)
            port = (ushort)parsed;

        crossplay = Arg("lab-crossplay",
            crossplay ? "1" : "0") == "1";

        string role = Arg("lab-role", "");
        if (role == "server") StartServer();
        else if (role == "client") StartClient();
        // Nếu không có role: gọi StartClient từ UI
        // trên Android hoặc StartServer từ UI trong Editor.
    }

    private static string Arg(string name, string fallback)
    {
        string prefix = "--" + name + "=";
        foreach (string s in Environment.GetCommandLineArgs())
            if (s.StartsWith(prefix,
                    StringComparison.OrdinalIgnoreCase))
                return s.Substring(prefix.Length);
        return fallback;
    }

    public void StartServer()
    {
        if (manager == null || manager.IsListening)
            return;

        // Chỉ trong lab. Production xác thực ticket thật.
        manager.NetworkConfig.ConnectionApproval = true;
        transport.SetConnectionData(
            address, port, "0.0.0.0");

        if (!manager.StartServer())
            Debug.LogError("StartServer failed.", this);
        else
            Debug.Log("SERVER_READY room=" + roomId +
                      " request=" + requestId +
                      " protocol=" + protocol +
                      " port=" + port);
    }

    public void StartClient()
    {
        if (manager == null || manager.IsListening)
            return;

        // Dùng nhất quán NetworkConfig cho hai phía
        // của handshake; server mới quyết định approval.
        manager.NetworkConfig.ConnectionApproval = true;

        // Payload KHÔNG an toàn với client không tin cậy.
        string payload = localPlayerId + "|" +
            protocol + "|" + mode + "|" +
            (crossplay ? "1" : "0") + "|" +
            roomId + "|" + requestId;

        manager.NetworkConfig.ConnectionData =
            Encoding.UTF8.GetBytes(payload);
        transport.SetConnectionData(address, port);

        if (!manager.StartClient())
            Debug.LogError("StartClient failed.", this);
    }

    // Android không chạy file .exe kèm CLI Windows;
    // đặt những field này bằng UI/test setup.
    public void ConfigureClient(
        string ip, ushort serverPort, string player,
        string room, string ticket, int version,
        bool optIn)
    {
        if (manager == null || manager.IsListening)
            return;

        address = ip;
        port = serverPort;
        localPlayerId = player;
        roomId = room;
        requestId = ticket;
        protocol = version;
        crossplay = optIn;
    }

    private void Approve(
        NetworkManager.ConnectionApprovalRequest req,
        NetworkManager.ConnectionApprovalResponse res)
    {
        string payload = Encoding.UTF8.GetString(
            req.Payload ?? Array.Empty<byte>());
        string[] fields = payload.Split('|');

        bool valid = roomOpen &&
            fields.Length == 6 &&
            (fields[0] == "G01" || fields[0] == "G02") &&
            fields[1] == protocol.ToString() &&
            fields[2] == mode &&
            fields[3] == "1" && crossplay &&
            fields[4] == roomId &&
            fields[5] == requestId;

        if (valid)
        {
            foreach (var pair in roster)
                if (pair.Value == fields[0])
                {
                    valid = false; // Đang có cùng player online.
                    break;
                }
        }

        res.Approved = valid;
        res.Pending = false;
        res.CreatePlayerObject = false;
        res.Reason = valid
            ? "" : "BAD_MATCH_TICKET_OR_PROTOCOL";

        if (valid)
            roster[req.ClientNetworkId] = fields[0];
    }

    public bool TryGetPlayer(ulong clientId, out string playerId)
    {
        return roster.TryGetValue(clientId, out playerId);
    }

    public bool IsPlayerOnline(string player)
    {
        if (manager == null || !manager.IsServer)
            return false;

        foreach (ulong clientId in manager.ConnectedClientsIds)
        {
            string found;
            if (roster.TryGetValue(clientId, out found) &&
                found == player)
                return true;
        }
        return false;
    }

    public void CloseRoom()
    {
        roomOpen = false; // Mời cũ bị từ chối tiếp.
    }

    private void OnDisconnect(ulong clientId)
    {
        if (manager == null || !manager.IsServer)
            return;

        string player;
        if (roster.TryGetValue(clientId, out player))
        {
            PlayerLeft?.Invoke(player);
            roster.Remove(clientId);
            Debug.Log("SERVER_LEAVE player=" + player +
                      " netClientId=" + clientId);
        }
    }

    private void OnDestroy()
    {
        if (manager != null)
        {
            manager.ConnectionApprovalCallback -= Approve;
            manager.OnClientDisconnectCallback -= OnDisconnect;
        }
    }
}
```

### 9.1. Cấu hình/giới hạn bảo mật

- NGO `ConnectionApprovalCallback` chạy khi Client kết nối. `req.Payload` có thể bị **giả mạo**; code trên chỉ phù hợp kiểm đường đi LAN. Trên server thật, yêu cầu **signed one-time ticket/short TTL + server-side match roster**, xử lý duplicates và expired IDs.
- Bản demo chỉ gắn G01/G02 qua chuỗi **trong request**, chưa chống thất bại **sau khi được approval nhưng trước khi trở thành fully connected**. Hệ thật cần dọn cả pending approvals, connection timeout và kết nối bị mất không sạch.
- `SetConnectionData(address, port, "0.0.0.0")` ở Server yêu cầu network/firewall mở đúng port; chỉ nên bind interface phù hợp theo hạ tầng thật.
- `CloseRoom` ở đây chặn **kết nối mới**, còn việc xóa ticket/invitation/session trong service là trách nhiệm **backend**. Server không thể chỉ dùng một bool RAM làm chứng cứ mọi người chơi và mọi node đã hủy.
- Với **G02 Android**, `127.0.0.1` chính là điện thoại, không phải PC server. Cần địa chỉ LAN/endpoint có thể truy cập, hoặc đúng Relay setup.
- Test load cần chạy **nhiều process/thiết bị**, không lấy một Editor+Client làm đại diện cho 80 phòng.

## 10. Code 4 — `CoopMatchAuthority.cs`: kết quả cuối trận từ server

**Lý do dùng snapshot struct:** nếu lưu `Finished`, `Score` và `ResultId` trong ba `NetworkVariable` khác nhau, UI có thể quan sát các giá trị ở những thời điểm cập nhật khác nhau. Với một `NetworkVariable<CoopSnapshot>`, bản kết quả cuối được gán **một lần** dưới dạng một giá trị, và Client mới join/reconnect nhận trạng thái hiện tại qua cơ chế đồng bộ `NetworkVariable`.

Tạo `Assets/Scripts/Netcode/CoopMatchAuthority.cs`:

```csharp
using System;
using System.Collections.Generic;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;

public enum CoopPhase : byte
{
    Waiting = 0,
    Playing = 1,
    Finished = 2,
    Closed = 3
}

public struct CoopSnapshot :
    INetworkSerializable, IEquatable<CoopSnapshot>
{
    public FixedString64Bytes MatchId;
    public FixedString64Bytes RequestId;
    public FixedString64Bytes ResultId;
    public int Revision;
    public int TeamScore;
    public byte Phase;
    public byte ReasonCode;

    public void NetworkSerialize<T>(BufferSerializer<T> s)
        where T : IReaderWriter
    {
        s.SerializeValue(ref MatchId);
        s.SerializeValue(ref RequestId);
        s.SerializeValue(ref ResultId);
        s.SerializeValue(ref Revision);
        s.SerializeValue(ref TeamScore);
        s.SerializeValue(ref Phase);
        s.SerializeValue(ref ReasonCode);
    }

    public bool Equals(CoopSnapshot other)
    {
        return MatchId.Equals(other.MatchId) &&
               RequestId.Equals(other.RequestId) &&
               ResultId.Equals(other.ResultId) &&
               Revision == other.Revision &&
               TeamScore == other.TeamScore &&
               Phase == other.Phase &&
               ReasonCode == other.ReasonCode;
    }

    public override bool Equals(object obj)
    {
        return obj is CoopSnapshot other && Equals(other);
    }

    public override int GetHashCode()
    {
        unchecked
        {
            int h = MatchId.GetHashCode();
            h = (h * 397) ^ RequestId.GetHashCode();
            h = (h * 397) ^ ResultId.GetHashCode();
            h = (h * 397) ^ Revision;
            h = (h * 397) ^ TeamScore;
            h = (h * 397) ^ Phase;
            return (h * 397) ^ ReasonCode;
        }
    }
}

public sealed class CoopMatchAuthority : NetworkBehaviour
{
    // One server-owned value for phase + final outcome.
    public readonly NetworkVariable<CoopSnapshot> Snapshot =
        new NetworkVariable<CoopSnapshot>(
            default,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public event Action<CoopSnapshot> SnapshotReceived;

    private readonly HashSet<string> readyPlayers =
        new HashSet<string>();

    private CoopLabBootstrap bootstrap;
    private float finishAt;
    private string lastClientTerminalKey;

    public override void OnNetworkSpawn()
    {
        bootstrap = NetworkManager.GetComponent<CoopLabBootstrap>();

        if (IsServer)
        {
            var initial = new CoopSnapshot
            {
                MatchId = new FixedString64Bytes(
                    bootstrap.RoomId),
                RequestId = new FixedString64Bytes(
                    bootstrap.RequestId),
                ResultId = default,
                Revision = 0,
                TeamScore = 0,
                Phase = (byte)CoopPhase.Waiting,
                ReasonCode = 0
            };

            Snapshot.Value = initial;
            bootstrap.PlayerLeft += HandlePlayerLeft;
            Debug.Log("SERVER_SESSION room=" +
                initial.MatchId + " request=" +
                initial.RequestId + " phase=Waiting");
        }

        if (IsClient)
        {
            Snapshot.OnValueChanged += HandleChanged;
            // NetworkVariable state is already available
            // to a late-joining client at OnNetworkSpawn.
            HandleClientSnapshot(Snapshot.Value);
        }
    }

    public override void OnNetworkDespawn()
    {
        if (IsClient)
            Snapshot.OnValueChanged -= HandleChanged;

        if (IsServer && bootstrap != null)
            bootstrap.PlayerLeft -= HandlePlayerLeft;
    }

    // Gắn vào Button Ready trên mỗi Client.
    public void PressReady()
    {
        if (IsClient && IsSpawned)
            ReadyRpc();
    }

    [Rpc(SendTo.Server)]
    private void ReadyRpc(RpcParams rpcParams = default)
    {
        if (!IsServer || bootstrap == null ||
            Snapshot.Value.Phase != (byte)CoopPhase.Waiting)
            return;

        string playerId;
        if (!bootstrap.TryGetPlayer(
            rpcParams.Receive.SenderClientId, out playerId))
            return; // Không tin input id do Client gửi.

        if (playerId != "G01" && playerId != "G02")
            return;

        if (!readyPlayers.Add(playerId))
            return; // Ready lặp không làm tăng số người.

        Debug.Log("SERVER_READY player=" + playerId +
                  " room=" + Snapshot.Value.MatchId);

        if (!readyPlayers.Contains("G01") ||
            !readyPlayers.Contains("G02") ||
            !bootstrap.IsPlayerOnline("G01") ||
            !bootstrap.IsPlayerOnline("G02"))
            return;

        var active = Snapshot.Value;
        active.Phase = (byte)CoopPhase.Playing;
        Snapshot.Value = active;
        finishAt = Time.realtimeSinceStartup + 2f;
    }

    private void Update()
    {
        if (!IsServer ||
            Snapshot.Value.Phase != (byte)CoopPhase.Playing ||
            Time.realtimeSinceStartup < finishAt)
            return;

        // Mô phỏng kết thúc 2 giây sau hai nút Ready.
        // Trò chơi thật dùng điều kiện objective server-side.
        var final = Snapshot.Value;
        final.Phase = (byte)CoopPhase.Finished;
        final.TeamScore = 10; // Dữ kiện giả lập riêng của lab.
        final.Revision = 1;
        final.ResultId = new FixedString64Bytes(
            final.MatchId.ToString() + "-final-v1");

        Snapshot.Value = final; // Chỉ SERVER gán.
        TraceTerminal("SERVER_FINAL", final);
    }

    private void HandlePlayerLeft(string playerId)
    {
        if (!IsServer)
            return;

        readyPlayers.Remove(playerId);

        // Luật N5: "Chủ phòng" G01 rời trước khi
        // cả hai Ready -> đóng session, không host migrate.
        if (playerId != "G01" ||
            Snapshot.Value.Phase != (byte)CoopPhase.Waiting)
            return;

        bootstrap.CloseRoom();

        var closed = Snapshot.Value;
        closed.Phase = (byte)CoopPhase.Closed;
        closed.ReasonCode = 1; // LeaderLeftBeforeReady
        closed.Revision = 1;
        closed.ResultId = new FixedString64Bytes(
            closed.MatchId.ToString() + "-closed-v1");

        Snapshot.Value = closed;
        TraceTerminal("SERVER_CLOSED", closed);
    }

    private void HandleChanged(
        CoopSnapshot previous, CoopSnapshot current)
    {
        HandleClientSnapshot(current);
    }

    private void HandleClientSnapshot(CoopSnapshot state)
    {
        SnapshotReceived?.Invoke(state);

        if (state.Phase != (byte)CoopPhase.Finished &&
            state.Phase != (byte)CoopPhase.Closed)
            return;

        string key = state.MatchId.ToString() + "|" +
            state.ResultId.ToString() + "|" +
            state.Revision;

        // Không đếm hai lần khi OnValueChanged và
        // OnNetworkSpawn cùng nhìn thấy một snapshot.
        if (key == lastClientTerminalKey)
            return;

        lastClientTerminalKey = key;
        TraceTerminal("CLIENT_TERMINAL", state);
    }

    private void TraceTerminal(
        string source, CoopSnapshot state)
    {
        string player = bootstrap != null
            ? bootstrap.LocalPlayerId : "unknown";

        Debug.Log("MATCH_TERMINAL source=" + source +
            " player=" + player +
            " matchId=" + state.MatchId +
            " requestId=" + state.RequestId +
            " resultId=" + state.ResultId +
            " revision=" + state.Revision +
            " teamScore=" + state.TeamScore +
            " phase=" + state.Phase +
            " reason=" + state.ReasonCode);
    }
}
```

### 10.1. Đọc bốn quyết định kỹ thuật

1. **`[Rpc(SendTo.Server)]`** chỉ chuyển yêu cầu Ready tới server. `RpcParams.Receive.SenderClientId` giúp tra người gửi đã được chấp thuận; **không truyền “tôi là G01” dưới dạng tham số RPC để server tin ngay**.
2. **`HashSet<string>`** chống Ready hai lần. Khi **G01 và G02 đã thực sự online và đều Ready**, server đổi phase sang `Playing`.
3. **Chỉ server viết `Snapshot.Value`.** Kết quả được gán đúng một lần khi phase còn `Playing`; những frame tiếp theo không phát sinh resultId/revision mới.
4. `HandleClientSnapshot` đọc cả **initial synced value ở `OnNetworkSpawn`** lẫn cập nhật sau đó, nhưng chống log trùng dựa trên **matchId + resultId + revision**. Một Client reconnect có **NGO client ID mới** vẫn thấy kết quả cũ nếu session còn tồn tại và được cho phép vào.

**Chú ý:** cơ chế `NetworkVariable` cho phép late join nhận trạng thái **khi NetworkObject còn tồn tại, còn được observe và client được vào phiên**. Nó **không thay save cloud hoặc kết quả bền vững**: nếu server process tắt hoặc session bị dọn trước khi kết quả được ghi vào backend, `NetworkVariable` không tự tồn tại qua restart.

### 10.2. Vì sao N5 không gọi Host migration?

Bài dựng Dedicated Server nên **G01 là trưởng party/chủ phòng theo quy ước ứng dụng**, **không phải process server**. Khi G01 rời trước cả hai Ready, server chuyển state `Closed`, G02 về sảnh và ticket cũ không được dùng lại. Đây là **luật N5 của đề**, **không phải quy tắc chung** của NGO hay Unity Sessions. Với game Host-client khác, host departure có thể cần migration riêng; bài này **không tự migrate và không tự tách party**.

### 10.3. Những giới hạn sản phẩm chưa có trong lab

- **Auth:** G01/G02 còn là nhãn từ client approval payload. Production phải xác minh stable player ID, token và session membership **server-side** trước khi ánh xạ network ID.
- **Score:** `TeamScore=10` là **kết thúc giả lập** để kiểm replication. Gameplay thật phải xác nhận từng mục tiêu/mạng/physics theo quyền server, không tin Client gửi score.
- **Result persistence:** phát hành một `resultId` chưa bảo đảm **durable commit**. Nếu ghi leaderboard/inventory, backend cần idempotency key, retry và atomic transaction tương ứng.
- **Rejoin:** chính sách session TTL, reconnect grace period, admission khi match Finished và player ownership phải do service quyết định. N5 là trạng thái Closed nên **không cho rejoin**.
- **Authority callback:** nếu `CoopLabBootstrap` bị tắt/hủy trước khi callback xử lý, cần owner service độc lập. Project thực cần mô hình lifecycle rõ hơn lab.

## 11. Code 5 — `CoopLabResultPanel.cs`: hiển thị và trở về sảnh

Mỗi Client gắn một màn kết quả có Button **Ready**; **G01 và G02 dùng cùng script**, khác dữ liệu role/IP. Scene `Lobby` cần có trong **Build Profiles scene list** nếu muốn chạy đường về sảnh thật.

```csharp
using System.Collections;
using TMPro;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class CoopLabResultPanel : MonoBehaviour
{
    [SerializeField] private CoopMatchAuthority authority;
    [SerializeField] private TMP_Text phaseLabel;

    private bool returningToLobby;

    private void OnEnable()
    {
        if (authority != null)
        {
            authority.SnapshotReceived += Show;
            if (authority.IsSpawned)
                Show(authority.Snapshot.Value);
        }
    }

    private void OnDisable()
    {
        if (authority != null)
            authority.SnapshotReceived -= Show;
    }

    public void ReadyButtonPressed()
    {
        if (authority != null && !returningToLobby)
            authority.PressReady();
    }

    private void Show(CoopSnapshot state)
    {
        var phase = (CoopPhase)state.Phase;

        if (phaseLabel != null)
            phaseLabel.text = "Phòng: " + state.MatchId +
                "\nGiai đoạn: " + phase +
                "\nĐiểm đội: " + state.TeamScore +
                "\nResult ID: " + state.ResultId;

        if (phase == CoopPhase.Closed && !returningToLobby)
        {
            returningToLobby = true;
            StartCoroutine(ReturnNextFrame());
        }
    }

    private IEnumerator ReturnNextFrame()
    {
        // Không destroy NetworkObjects / shutdown Netcode
        // giữa callback OnValueChanged.
        yield return null;
        ReturnToLobby();
    }

    public void ReturnToLobby()
    {
        if (NetworkManager.Singleton != null &&
            NetworkManager.Singleton.IsListening)
            NetworkManager.Singleton.Shutdown();

        // Lobby phải tồn tại trong scene list.
        // Trong game thật, UI này cũng cần reset
        // session ID, ticket ID, approval state.
        SceneManager.LoadScene("Lobby");
    }
}
```

**Giới hạn chú ý:** nếu Client mất kết nối trước khi nhận `Closed`, event update không thể tới được. Ứng dụng thật cần **OnClientDisconnectCallback + timeout** làm đường dự phòng về sảnh. `CloseRoom()` của server chỉ chặn connection mới trong process lab, còn service Session/Matchmaker phải **invalidate invite** ở backend. Khi game đang Finished, bài lab **không tự chuyển Scene** để người chơi còn đọc kết quả và kiểm log.

## 12. Dựng bản Dedicated Server và chạy ba tiến trình

### 12.1. Build Profile: Server khác Player

1. Trong **Unity 6**, mở **File > Build Profiles**. Thêm profile **Linux Server** hoặc **Windows Server** tương ứng máy chủ; cài module Dedicated Server qua Unity Hub nếu chưa có.
2. Kiểm Scene list có **`Lobby`** và **`CoopMatchLab`**. Với server, khởi động vào `CoopMatchLab` hoặc có server bootstrap Scene load nó trước khi `StartServer`; ví dụ lab giả định Scene đã mở là `CoopMatchLab`.
3. Gán `NetworkManager`, `UnityTransport` và `CoopLabBootstrap`, bảo đảm `ConnectionApproval` có callback và một in-scene `NetworkObject` chứa `CoopMatchAuthority`.
4. Chọn **Switch Profile** sang Server và **Build**. Profile server loại bỏ nhiều workload graphics/audio không cần cho một dedicated process; **chỉ dùng `-batchmode -nographics` trên Player thường không đồng nghĩa có Server build subtarget**.
5. Đổi profile sang **Standalone Windows/Linux Client** và build riêng một Player. Đối với G02 là **điện thoại**, tạo **Android Client** build tương thích và cài lên máy thử.
6. **Không đưa file `CoopLabBootstrap.cs`, `CoopMatchAuthority.cs`,... ra ngoài thư mục bài được giao trong lượt worker này**; các đoạn code là nội dung học để người đọc tự tạo trong Unity khi thực hành.

**Tuỳ chọn build tự động:** Unity `BuildPlayerOptions.subtarget = (int)StandaloneBuildSubtarget.Server` hoặc dùng CLI `-standaloneBuildSubtarget Server` trong Unity Editor build script tương thích. Lệnh **build** chạy trên Editor, còn tham số `--lab-*` bên dưới được **app demo tự parse tại runtime**, không phải flag chính thức của Unity.

### 12.2. Chạy một Server, hai máy khách trên PC (test vòng đầu)

Giả sử đã build đúng binary và Scene. Các **request ID/room ID dưới đây là mã minh họa cho một run lab**, không phải ID Matchmaker sinh từ cloud:

```text
# Tiến trình 1: dedicated server (một terminal riêng)
CoopServer.exe --lab-role=server --lab-room=COOP-LAB-01 --lab-request=REQ-LAB-01 --lab-port=7777 --lab-protocol=7 --lab-crossplay=1 -logFile server.log

# Tiến trình 2: Client G01
CoopClient.exe --lab-role=client --lab-player=G01 --lab-room=COOP-LAB-01 --lab-request=REQ-LAB-01 --lab-protocol=7 --lab-crossplay=1 --lab-address=127.0.0.1 --lab-port=7777 -logFile g01.log

# Tiến trình 3: Client G02
CoopClient.exe --lab-role=client --lab-player=G02 --lab-room=COOP-LAB-01 --lab-request=REQ-LAB-01 --lab-protocol=7 --lab-crossplay=1 --lab-address=127.0.0.1 --lab-port=7777 -logFile g02.log
```

Trên Linux, thực thi binary server Linux thay `.exe`. Trên Windows, đặt binary/ứng dụng trong đường dẫn đúng của bạn, chọn **mỗi log file khác nhau**, bảo đảm không có process cũ giữ cổng 7777. Nếu server chạy trên máy khác, clients dùng **IP/DNS reachable**, cần mở firewall/UDP port phù hợp.

**Nhấn Ready ở G01 và G02**. Server sẽ đổi `Waiting → Playing`, sau khoảng **2 giây** chuyển `Finished` với `teamScore=10`. Kiểm log từ ba process, không nhìn hai cửa sổ trong một Editor rồi tuyên bố đã thử Dedicated Server.

### 12.3. Chạy lại với máy tính G01 và điện thoại G02

1. Đặt Dedicated Server trên **máy PC/LAN hoặc một server có endpoint reachable**. G01 PC kết nối bằng IP thực của server.
2. Trên Android, giao diện `Client` hoặc bài test setup gọi `ConfigureClient(serverIp, port, "G02", roomId, requestId, 7, true)` trước `StartClient()`. **Không dùng `127.0.0.1` trên điện thoại** để gọi server nằm ở PC.
3. Đảm bảo **cùng NGO/UTP package, protocol 7, mode Coop, crossplay và match/session assignment**, không cần giống graphics settings/build target.
4. Kiểm Android network permission/cleartext requirements nếu dùng các HTTP service phụ, UDP firewall/transport và foreground/background policy; chụp Player logs theo phương pháp của nền tảng.
5. Khi cả hai Ready, đối chiếu các trường cuối trên **server log, PC client log, Android log**. Nếu một log thiếu, chưa PASS dù hai UI nhìn giống nhau.
6. Sau đó **tắt G02, mở lại Client với cùng stablePlayerId/session có hiệu lực**, xác minh server chấp nhận rejoin theo chính sách và G02 nhận lại state hiện tại. Trong lab, payload không chứng minh auth; khi test sản phẩm, dùng token/ticket thật.

### 12.4. Mẫu bằng chứng ba nhật ký

```text
server.log:
MATCH_TERMINAL source=SERVER_FINAL player=G01
  matchId=COOP-LAB-01 requestId=REQ-LAB-01
  resultId=COOP-LAB-01-final-v1 revision=1
  teamScore=10 phase=2 reason=0

g01.log:
MATCH_TERMINAL source=CLIENT_TERMINAL player=G01
  matchId=COOP-LAB-01 requestId=REQ-LAB-01
  resultId=COOP-LAB-01-final-v1 revision=1
  teamScore=10 phase=2 reason=0

g02.log:
MATCH_TERMINAL source=CLIENT_TERMINAL player=G02
  matchId=COOP-LAB-01 requestId=REQ-LAB-01
  resultId=COOP-LAB-01-final-v1 revision=1
  teamScore=10 phase=2 reason=0
```

Đây là **log dự kiến theo mã demo**, **không phải log đã đo trên thiết bị thật**. Các dòng trong Console thực tế được in trên **một dòng**; bảng trên xuống dòng để dễ đọc. `source` và `player` khác nhau là hợp lệ; **sáu trường định danh/kết quả** phải giống nhau. Server lab in `player=G01` vì field inspector mặc định của bootstrap; trên dedicated server giá trị này **không có nghĩa server là người chơi G01** — chỉ dùng `source=SERVER_FINAL` để nhận vai trò.

### 12.5. Kiểm lại sau reconnect

- Khi G02 rời và vào lại, **NGO clientId có thể khác**; điều đó không phải lỗi. So `stablePlayerId G02` và **server-authenticated entitlement**, không so ID transport cũ.
- Nếu match vẫn `Finished` và session còn cho join, `CoopMatchAuthority.OnNetworkSpawn` trên G02 phải nhận **snapshot kết quả hiện tại** và log cùng `resultId/revision/score`, dù G02 không chứng kiến khoảnh khắc server finalize.
- Nếu **session expired/Closed**, server/backend phải từ chối vé cũ. **Không** giữ mã hết hạn để lách phép thử reconnect.
- Mẫu hiện tại dùng identity tự khai nên **chỉ kiểm đường replication và lifecycle**, chưa kiểm chống giả mạo hoặc khôi phục inventory/owner trong hệ production.

## 13. Chạy N1–N5: đường ghép trận, quay sảnh và cleanup

Các ca là **những test độc lập**. Dùng cùng test harness `MatchAttemptGate` và rule, hoặc Matchmaker thật có instrumentation cho `requestId + generation`; **không chạy N1 rồi để lại session và dùng luôn cho N2–N5**.

| Ca | Thao tác trong lab/integration | Dấu hiệu cần PASS |
| --- | --- | --- |
| **N1** | Đưa bảng QoS, mode Coop, giao thức 7 và crossplay cả hai vào `CoopMatchPolicy`. Chỉ allocation sau khi rule PASS. | Region chọn thỏa **cả hai latency**; server hai clients nhận đúng `matchId` và final state. |
| **N2** | Giữ G01 protocol 7, cấu hình G02 protocol **6**, thử Matchmaker và sau đó connection approval. | **Chặn trước phòng**, UI hướng dẫn cập nhật; không tạo avatar/session sai protocol. |
| **N3** | Tạo `REQ-N3-A`, G02 hủy ở **15 s**, tiêm callback “Matched” của cùng ID ở **17 s**. | `TryAcceptOffer` false; không gọi StartClient/JoinSession; release allocation nếu đã có; trở lại sảnh. |
| **N4** | `REQ-N4-A` timeout ở **30 s**, **31 s** retry tạo `REQ-N4-B`/generation mới; tiêm callback cũ A. | A terminal Expired; B Searching độc lập; callback A bị bỏ, không phát sinh phiên thừa; không tự tách party. |
| **N5** | G01 là **chủ phòng** (không phải process Dedicated Server); G01 rời **trước khi cả hai Ready**, rồi thử mở lại invitation cũ. | Server phát `Closed`, G02 về `Lobby`, service revoke invite, client cũ không nối vào room. |

**N3 và N4 kiểm hai tầng:** client không **đi vào** kết quả cũ, **và** backend phải **dọn allocation/session không còn chủ sở hữu** nếu đã tạo. Chỉ thấy màn “Đã hủy” không chứng minh không có server lease/pending connection sót lại.

### 13.1. Tự kiểm tra dữ kiện: chưa đối chiếu đáp án

- Trong N1, cả Đông và Tây có phù hợp điều kiện “**mỗi người** dưới 120 ms” không?
- Trong N2, việc cùng mode Coop nhưng khác protocol có thể được “bỏ qua” vì G01 có mạng tốt không?
- N3: khi callback về 17 s, ID còn `Searching` không?
- N4: `REQ-N4-A` và `REQ-N4-B` có được dùng chung generation hay chung đếm terminal không?
- N5: nếu G02 còn trên màn trận nhưng backend đã đóng room, cần một đường UI/timeout nào để trở về sảnh?

### 13.2. Đường riêng cho mã phiên hết hiệu lực

Kiểm ba đường lỗi:
 
1. **Invite code đã bị revoke:** Backend/Session service trả `NotFound/Expired/Forbidden` theo contract; UI không khởi động Netcode.
2. **Ticket cũ lọt tới transport:** Connection approval từ chối nếu `requestId`, `matchId` hoặc session epoch không đúng **với dữ liệu đã xác minh trên server**; demo `CloseRoom` chặn sau N5.
3. **Đã vào rồi server đóng room:** server phát trạng thái `Closed` cho G02, Client hủy kết nối và chuyển Scene Lobby; nếu mạng đứt trước callback, **OnClientDisconnect/timeout** cũng phải về Lobby.

Trong sản phẩm thật, không dùng **client-side cached invitation** như nguồn sự thật để mở lại một match đã đóng. Nút “Thử lại” tạo **request mới**, không tái sử dụng invitation của N5.

## 14. Đánh giá đợt tải: tính đúng rồi mới tìm nguyên nhân

### 14.1. Các đại lượng và ngưỡng

Dữ liệu đề bài là **median thời gian chờ tìm trận** và **số lượt reconnect thành công**:

\[
+\text{Tỷ lệ nối lại}=\frac{\text{lượt nối lại thành công}}
+{\text{tổng lượt nối lại}} \times 100\%.
+\]

**Ngưỡng nhóm đề xuất:** `median wait <= 20 s`, `reconnect success >= 90%`. **Không** suy ra SLA cho mọi game Unity; đây là tiêu chí của **kiem-thu-ghep-tran**.

| Đợt | Số phòng | Median chờ | Reconnect thành công | Tỷ lệ | Chờ ≤20s? | Reconnect ≥90%? |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **Tải thấp** | 20 | 8 s | 19/20 | **95%** | PASS | PASS |
| **Tải cao** | 80 | 22 s | 34/40 | **85%** | FAIL | FAIL |

**Tính tay:**

- Tải thấp: `19 / 20 × 100% = 95%`; `8 ≤ 20`. **Đạt cả hai**.
- Tải cao: `34 / 40 × 100% = 85%`; `22 > 20`. **Vi phạm cả hai**.
- Tỷ lệ nối lại giảm **95% → 85%**, tức **10 điểm phần trăm**, không được gọi là “giảm 10% tương đối” (giảm tương đối xấp xỉ 10,53%).
- Trung vị chờ tăng **8 → 22 giây**, tức **14 giây**; chưa đủ dữ liệu để kết luận bottleneck nằm ở Matchmaker, khởi động server hay mạng.

### 14.2. Phân đoạn thời gian phải đo thêm

```text
T0: user submits party ticket
T1: Matchmaker marks match found
T2: hosting provider starts allocation request
T3: server reports ready + endpoint assigned
T4: Client starts connect to endpoint/Relay
T5: NGO connection accepted and Scene synced
T6: game ReadyInMatch (G01 and G02)
T7: server finalized match
T8: clients acknowledged final result
```

Các đoạn cần instrument:

| Khoảng | Ý nghĩa | Đọc từ đâu |
| --- | --- | --- |
| **T0→T1** | Chờ quy tắc Matchmaker/tìm người phù hợp. | Ticket created/matched timestamps. |
| **T1→T3** | **Phân bổ phòng/server** và đợi dedicated process ready. | Allocation request/result, server startup log. |
| **T3→T5** | **Thiết lập kết nối**: endpoint/Relay, UTP handshake, NGO approval/Scene sync. | Client transport/netcode logs, server accepted timestamps. |
| **T5→T6** | Người chơi nhận Scene/NetworkObjects và chuyển Ready. | Game-specific ReadyInMatch event. |
| **T6→T7** | Mô phỏng trận thật; không nằm trong wait time tìm trận trừ khi product định nghĩa khác. | Server gameplay tick/authority logs. |
| **T7→T8** | Chuyển kết quả cuối, UI/ACK. | `resultId` và thời điểm nhận trên từng Client. |

**Đồng hồ trên ba process không nhất thiết đồng bộ tuyệt đối.** Đo thời lượng từng chặng bằng monotonic clock cùng service hoặc clock correlation/NTP có kiểm chứng, không trừ bừa `Time.time` của PC và Android. Với outcome, so **ID/revision/score**, không dùng thứ tự log giữa ba máy làm bằng chứng nhất quán.

### 14.3. Điều không được suy diễn từ số liệu

- 80 phòng hoạt động **không đồng nghĩa một Dedicated Server process phục vụ 80 phòng**: kiến trúc có thể một process/match hoặc nhiều match/process.
- Median 22 giây không nói phân bố **p95/p99**, không cho biết bao nhiêu người chờ 60 giây; cần thu thêm.
- Reconnect 34/40 có thể thất bại do **TTL ticket, authentication, load của server, mobile background, transport timeout** hoặc race state, không tự khẳng định do thiếu CPU.
- Mỗi `requestId` phải ghi **một trạng thái terminal**; callback success sau cancel không được tính một success và một canceled như **hai lượt tìm trận**.
- Phải đo **server CPU, memory, network bytes/s, tick p95**, allocation wait, connect wait và errors theo build/platform/region trước khi thay tối ưu.

## 15. Unit tests và ma trận xác minh trên thiết bị thật

### 15.1. NUnit Edit Mode — rule và request fence

Tạo một Edit Mode test assembly có references tới code gameplay thuần. Các ca không cần Cloud SDK để kiểm race logic:

```csharp
using NUnit.Framework;

public sealed class CoopMatchPolicyTests
{
    private static CoopPlayerCandidate Player(
        string id, int protocol)
    {
        var player = new CoopPlayerCandidate
        {
            PlayerId = id,
            Mode = "Coop",
            Protocol = protocol,
            CrossplayOptIn = true
        };
        return player;
    }

    [Test]
    public void N1_ChoosesRegionValidForBoth()
    {
        var g01 = Player("G01", 7);
        var g02 = Player("G02", 7);
        g01.LatencyMs["Đông"] = 42;
        g01.LatencyMs["Tây"] = 130;
        g02.LatencyMs["Đông"] = 90;
        g02.LatencyMs["Tây"] = 25;

        string region;
        string reason;
        Assert.IsTrue(CoopMatchPolicy.TryChooseRegion(
            g01, g02, 120, out region, out reason));
        Assert.AreEqual("Đông", region);
    }

    [Test]
    public void N2_ProtocolMismatchIsRejected()
    {
        var g01 = Player("G01", 7);
        var g02 = Player("G02", 6);
        g01.LatencyMs["Đông"] = 42;
        g02.LatencyMs["Đông"] = 90;

        string region;
        string reason;
        Assert.IsFalse(CoopMatchPolicy.TryChooseRegion(
            g01, g02, 120, out region, out reason));
        Assert.IsNull(region);
    }

    [Test]
    public void N3_LateSuccessAfterCancelIsIgnored()
    {
        var gate = new MatchAttemptGate();
        long generation;
        Assert.IsTrue(gate.TryBegin(
            "REQ-N3-A", 0, out generation));

        Assert.IsTrue(gate.TryCancel("REQ-N3-A"));
        Assert.IsFalse(gate.TryAcceptOffer(
            "REQ-N3-A", generation, 17, 30));
    }

    [Test]
    public void N4_RetryUsesNewIdAndGeneration()
    {
        var gate = new MatchAttemptGate();
        long oldGeneration;
        long newGeneration;

        Assert.IsTrue(gate.TryBegin(
            "REQ-N4-A", 0, out oldGeneration));
        Assert.IsTrue(gate.TryExpire(
            "REQ-N4-A", 30, 30));

        Assert.IsTrue(gate.TryBegin(
            "REQ-N4-B", 31, out newGeneration));
        Assert.AreNotEqual(oldGeneration, newGeneration);

        Assert.IsFalse(gate.TryAcceptOffer(
            "REQ-N4-A", oldGeneration, 32, 30));
        Assert.AreEqual("REQ-N4-B", gate.ActiveRequestId);
    }

    [Test]
    public void TerminalMetricIsReportedOnlyOnce()
    {
        var gate = new MatchAttemptGate();
        long generation;
        gate.TryBegin("REQ-ONCE", 0, out generation);
        gate.TryCancel("REQ-ONCE");

        AttemptStatus terminal;
        Assert.IsTrue(gate.TryRecordTerminalMetricOnce(
            "REQ-ONCE", out terminal));
        Assert.AreEqual(AttemptStatus.Canceled, terminal);
        Assert.IsFalse(gate.TryRecordTerminalMetricOnce(
            "REQ-ONCE", out terminal));
    }

    [Test]
    public void QoSThresholdIsStrictlyBelow120()
    {
        var g01 = Player("G01", 7);
        var g02 = Player("G02", 7);
        g01.LatencyMs["Đông"] = 120;
        g02.LatencyMs["Đông"] = 10;

        string region;
        string reason;
        Assert.IsFalse(CoopMatchPolicy.TryChooseRegion(
            g01, g02, 120, out region, out reason));
    }
}
```

**Điều bài test chưa chứng minh:** C# thuần không cấp phát server, không chứng minh Android đã nhận `NetworkVariable`, không kiểm Matchmaker cloud cancel thật và không phát hiện một process giữ room orphan. Vì vậy cần **integration test** dưới đây.

### 15.2. Ma trận kiểm triển khai server và hai client

| ID | Setup | Kỳ vọng |
| --- | --- | --- |
| D01 | Dedicated Server + G01/G02 PC, cùng protocol 7. | **Ba process độc lập**, cùng matchId, hai client Ready. |
| D02 | Cả hai Ready, timer lab kết thúc. | Server phát `Finished` một lần; hai Client nhận cùng `resultId/revision/score`. |
| D03 | G02 reconnect sau Finished, session vẫn hợp lệ. | Initial NetworkVariable cho G02 **cùng kết quả**, không tạo kết quả mới. |
| D04 | G02 không Ready; G01 Ready hai lần. | Không tự bắt đầu trận; HashSet không đếm trùng. |
| D05 | Client tự giả TeamScore/resultId qua local UI. | Server authoritative state **không đổi**. |
| D06 | G02 Android kết nối server trên PC qua LAN. | Không dùng 127.0.0.1, kết quả ba log đồng nhất. |
| D07 | G02 protocol 6, G01/server protocol 7. | Reject rõ ràng, UI yêu cầu cập nhật. |
| D08 | N3 hủy ở 15 s, callback 17 s. | Không StartClient, không room orphan, log ticket Canceled. |
| D09 | N4 hết hạn 30 s, retry 31 s. | Có hai request IDs; callback request cũ bị bác. |
| D10 | N5 G01 leave trước cả hai Ready, mở invite cũ. | Server Closed, G02 về Lobby; invitation bị revoke. |
| D11 | G01 mất mạng giữa Playing, reconnect trong grace period. | Theo policy, không nhân đôi player/result. |
| D12 | Server crash sau Finished trước durable commit. | Không giả báo đã lưu bền; kiểm backend idempotency/recovery. |
| D13 | Late join khi NetworkObject đã despawn/scene khác. | Không hứa đồng bộ tự động; xử lý session state appropriately. |
| D14 | Hai local-party members cùng gửi tìm trận hai lần. | Party gate ngăn active request thứ hai. |
| D15 | 20 phòng tải thấp. | Đo đúng median, rate và phân đoạn T0–T6, không fake từ Editor FPS. |
| D16 | 80 phòng tải cao. | Report hai ngưỡng vi phạm cùng allocation/connect breakdown. |
| D17 | Cùng resultId callback nhận hai lần. | UI/metrics/leaderboard không phát sinh hai lần score. |
| D18 | Server đóng room, UI chưa nhận Closed do mất mạng. | Disconnect/timeout dự phòng trả Client về Lobby. |

### 15.3. Đối chiếu ba log theo khóa ổn định

Một test runner nên trích xuất record `MATCH_TERMINAL` và so theo **`(matchId, requestId, resultId, revision)`**, sau đó assert **phase/teamScore/reason** giống nhau. Không so `NGO clientId` sau reconnect. Với N5, phase `Closed`/reason `LeaderLeftBeforeReady` là kết quả **kết thúc phiên**, **không** phải kết quả thắng trận; test expected terminal type cho đúng từng ca.

**Ghi chú về kết quả cuối:** D02 PASS khi cả G01/G02 có cùng outcome từ server. D10 PASS khi **không có winner/score final giả**, server đóng session và trả G02 về sảnh. **Không trộn** hai loại outcome.

## 16. Troubleshooting và hiệu năng

| Hiện tượng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Server build chạy nhưng không có kết nối. | `--lab-role` không được parse, scene sai, UTP port bị chặn. | Server log `SERVER_READY`, Build Profile/scene, firewall. |
| PC Client kết nối, Android không kết nối. | Android trỏ 127.0.0.1, khác LAN, UDP bị chặn. | IP/DNS của server reachable, transport logs, thiết bị thật. |
| G02 bị từ chối khi protocol 6. | Đúng hợp đồng N2. | Hiển thị “Cần cập nhật giao thức 7”; không retry vô hạn. |
| Matchmaker trả Matched sau Cancel mà UI tự vào phòng. | Thiếu requestId/generation check. | Ticket ledger N3; từ chối stale callback và release room. |
| Tạo hai phòng sau Retry. | Tái sử dụng request ID hoặc allocation race. | So A/B ticket IDs, durable terminal status và cleanup. |
| Trưởng nhóm rời, G02 vẫn còn chơi. | Session policy không broadcast Closed, UI thiếu fallback. | `PlayerLeft`, `CloseRoom`, Session revoke và Client timeout. |
| G01 thấy điểm 10, G02 thấy điểm 0. | UI đọc trước sync, Snapshot ở hai Scene khác nhau, client update sai, packet/state chưa tới. | OnNetworkSpawn/OnValueChanged, NGO Network Profiler, logs. |
| Điểm được cộng hai lần sau reconnect. | Tính điểm trên Client hoặc xử lý callback/RPC lặp. | Server-only finalization, resultId idempotency. |
| Client mới join không thấy kết quả. | Dùng chỉ RPC thoáng qua, despawn object quá sớm. | NetworkVariable current state, session lifecycle và observers. |
| G02 reconnect vào G01 slot. | Dùng clientId thay stable player identity, approval thiếu auth. | Server roster, signed ticket, reconnect mapping. |
| G01/G02 có cùng score nhưng matchId khác. | Client vào **hai room khác nhau**. | Không cho PASS; so đủ sáu trường. |
| Server bỏ máy khi 80 phòng. | Có thể nghẽn allocation, CPU, network hoặc bot host. | Đo T1→T3, T3→T5, CPU tick/GC/bytes/s, không đoán. |
| Median chờ cao nhưng server CPU thấp. | Matchmaker queue/rule, allocation cold start hoặc network connect. | Timeline T0–T6, services metrics. |
| Unity Editor tốt, Android pause/resume lỗi. | App lifecycle, network timeout và mobile background policy. | Test Player build foreground/background. |
| NGO RPC không compile. | NGO phiên bản không hỗ trợ `[Rpc(SendTo.Server)]` hoặc package không đúng. | Kiểm phiên bản/asmdef, dùng cú pháp tương thích. |
| `NetworkVariable<CoopSnapshot>` không serialize. | Thiếu `INetworkSerializable`/`IEquatable` hoặc Unity.Collections ref. | Kiểm package, fields unmanaged, code generation. |
| Client thấy hai lần terminal log. | Không dedup key, object spawn/OnValueChanged gọi trùng. | `matchId + resultId + revision`, server idempotency. |
| Test nhiều clients trên một máy bị nghẽn. | Máy phát tải chia CPU/RAM với server. | Dùng máy khác/bot headless, đo server process riêng. |

### 16.1. Không nhầm frame time, match wait và reconnect

- **Server tick duration** là chi phí tính gameplay/network tick, không bằng “thời gian từ StartMatchmaking tới vào phòng”.
- **Allocation latency** có thể bị chi phối bởi pool, cold start, startup Scene/Asset, chưa có game logic tick.
- **Connection latency** gồm transport, authentication/approval, scene sync; Relay đường khác direct IP.
- **Reconnect success rate** cần định nghĩa mẫu số là **lượt thử nối lại**, và mỗi request/attempt được đếm **một lần**.
- **Phải ghi p50/p95** cho T0–T6, server CPU main/worker, memory, NGO bytes/s và lỗi mạng với mỗi run.
- **Dedicated Server không đồng nghĩa không cần đo memory/GC**; giải phóng Session/NetworkObject/pool đúng vòng đời.

## 17. Bài tập tự kiểm tra và đáp án

Hãy tự giải trước phần đối chiếu. Các ca N1–N5 **không cộng dồn** và không dùng kết quả phòng trước làm dữ kiện cho phòng sau.

### Bài 1 — Chọn vùng N1

Cả hai có protocol 7, crossplay bật; Đông có **42 ms/90 ms**, Tây **130 ms/25 ms**. Hãy chọn một vùng đáp ứng **cả hai có latency dưới 120 ms**. Giải thích tại sao không chọn vùng chỉ tối ưu cho một người.

### Bài 2 — Protocol N2

G02 chỉ có **protocol 6**, trong khi G01/server đòi **protocol 7**. Có thể cho join với cảnh báo nhẹ rồi “tự đồng bộ Netcode” không? UI nên hướng dẫn gì?

### Bài 3 — Cancel muộn N3

G02 hủy ở **15 giây**, kết quả Matched đến ở **17 giây**. Request cũ được phép chuyển vào Match không? Cần xử lý resource đã allocate thế nào?

### Bài 4 — Timeout và Retry N4

Ticket A timeout ở **30 giây**, người chơi retry ở **31 giây**. Có được dùng lại ticket ID cũ không? Mỗi callback cần mang những ID nào? Party có được tách khi timeout không?

### Bài 5 — Chủ phòng N5

G01 rời trước khi G01/G02 cùng Ready; G02 nhấn invite cũ. Đúng hợp đồng bài là chuyển về đâu, và **thành phần nào** phải từ chối invite cũ?

### Bài 6 — So log kết quả cuối

Server/G01/G02 có cùng `teamScore=10`, nhưng một bên có `resultId` khác. Có thể đánh dấu PASS không? Tối thiểu phải đối chiếu những trường nào?

### Bài 7 — Hai hướng Netcode

So sánh `NetworkObject`/`NetworkBehaviour`/`NetworkVariable` của NGO với player **Ghost**/`GhostOwner`/snapshot của Netcode for Entities. Cả hai có nên để client tự viết điểm cuối không?

### Bài 8 — Tải thấp và cao

Cho đợt thấp **20 phòng, median 8s, reconnect 19/20**; cao **80 phòng, median 22s, reconnect 34/40**. Ngưỡng median **≤20s**, reconnect **≥90%**. Tính tỷ lệ và kết luận từng đợt.

### Bài 9 — Nhận định nguyên nhân

Thấy tăng 20 → 80 phòng và median 8 → 22s, nhóm nói “CPU server chắc chắn quá tải”. Vì sao kết luận thiếu bằng chứng? Kể tên hai thời gian thành phần bắt buộc phải đo thêm.

### Bài 10 — Relay và Dedicated Server

Matchmaker tìm được hai người, nhưng Client chưa kết nối vào server. Relay có tự động gửi kết quả cuối trận hoặc tự cấp luật room không? Mô tả đường đúng khi dùng **Dedicated Server direct connection**.

### Tự đối chiếu

1. **Bài 1/N1:** Chọn **Đông** vì G01 **42 < 120**, G02 **90 < 120**. Tây không đạt vì G01 **130 ≥ 120** dù G02 chỉ 25 ms.
2. **Bài 2/N2:** **Không vào phòng**, hiện “Phiên bản/giao thức không tương thích. Hãy cập nhật lên protocol 7 rồi thử lại.” Không để NGO handshake thay cơ chế version policy.
3. **Bài 3/N3:** **Không được join**, ticket đã `Canceled` ở 15s. Bỏ callback 17s; nếu room/lease đã cấp thì cleanup/release theo service và không tạo phiên thừa.
4. **Bài 4/N4:** ID A ≠ ID B, generation mới cho B; A terminal `Expired` ở 30s, B bắt đầu 31s. Callback phải mang requestId, generation và match/session epoch. **Không tự tách party G01/G02**.
5. **Bài 5/N5:** Room kết thúc theo quy ước bài, G02 về **Lobby**. Backend Session/Matchmaker và server admission phải revoke/deny lời mời cũ, không chỉ đóng UI.
6. **Bài 6:** **FAIL**. Cùng score là chưa đủ. So `matchId`, `requestId`, `resultId`, `revision`, `phase`, `teamScore` trên cả ba log; server là nguồn phát.
7. **Bài 7:** NGO dùng NetworkObject/NetworkBehaviour và state persistent qua NetworkVariable; NfE dùng Ghost/NetworkStreamConnection/GhostOwner và snapshots, prediction/interpolation. **Server có authority** về kết quả cuối ở cả hai hướng.
8. **Bài 8:** Thấp `19/20 = 95%` và 8s **đạt cả hai**. Cao `34/40 = 85%` và 22s **vi phạm cả hai**. Tỷ lệ giảm **10 điểm phần trăm**, chờ tăng **14 giây**.
9. **Bài 9:** Chưa đo phần nào làm chậm. Cần ít nhất **T1→T3 thời gian allocation server/phòng** và **T3→T5 thời gian kết nối/sync**; còn T0→T1 là Matchmaker chờ ghép.
10. **Bài 10:** **Không.** Matchmaker ghép và cấp assignment; Dedicated Server được allocate, publish IP/port, hai Clients kết nối qua **Unity Transport direct** (hoặc Relay nếu kiến trúc chọn), rồi **NGO server** phát final snapshot.

## 18. Checklist bàn giao và tài liệu Unity

### 18.1. Checklist trước khi kết luận lab hoàn thành

- [ ] Bài sử dụng một hướng Netcode cụ thể **NGO**, có so sánh rõ với Netcode for Entities.
- [ ] Đã build **Dedicated Server** bằng Server Build Profile, không dùng Host/Editor làm đại diện.
- [ ] Có **một server process + hai Client processes**; đã thử lại với G01 PC và G02 Android/điện thoại.
- [ ] Hai Client kết nối tới **đúng endpoint reachable**; không lấy 127.0.0.1 trên điện thoại làm IP PC.
- [ ] `NetworkObject`/NetworkBehaviour có trong Scene và được Netcode Scene Management sync.
- [ ] Client chỉ gửi Ready; **server quyết định** phase, score, resultId, revision, không tin điểm Client.
- [ ] Kết quả cuối được lưu trong **một server-owned NetworkVariable snapshot**, Client reconnect nhận current state khi phiên còn hợp lệ.
- [ ] Server/G01/G02 có log **matchId, requestId, resultId, revision, teamScore, phase** đồng nhất.
- [ ] Có dedup terminal result và không ghi leaderboard/metrics hai lần khi callback trùng.
- [ ] Party chỉ có **một active Matchmaker request**, timeout/hủy đưa ticket về terminal và không tách nhóm.
- [ ] N1/N2 kiểm đúng protocol 7/crossplay và QoS **<120 ms cho từng người**.
- [ ] N3 ở 15s/17s và N4 ở 30s/31s không join session cũ, không để room allocation orphan.
- [ ] N5 chủ phòng rời trước Ready đóng room, Client còn lại về Lobby, lời mời cũ bị từ chối.
- [ ] Matchmaker, Session, Relay và NGO có **mục đích/lifecycle riêng**; không nhầm Matchmaker ticket với Relay join code.
- [ ] Dữ liệu từ Client approval/ticket được **xác minh server-side** khi phát hành thật; local payload không dùng làm auth production.
- [ ] Số liệu đợt tải thấp/cao được tính đúng: **95% → 85%**, cao FAIL cả median và reconnect.
- [ ] Đã tách timeline **Matchmaker wait, allocation wait, transport connect/Scene sync** trước khi kết luận nguyên nhân.
- [ ] Có test trên Player build/thiết bị, log đủ role/session/version/timestamp và đo CPU/memory/network.
- [ ] Không chỉ nhìn UI “thắng” giống nhau; xác minh **cùng server-issued result ID** và correct final data.
- [ ] Phân biệt kết quả `Finished` với phiên `Closed`; không phát điểm cuối trận trong N5.

### 18.2. Tài liệu Unity chính thức (đối chiếu theo version)

- [Unity — Dedicated Server Build](https://docs.unity.cn/6000.0/Documentation/Manual/dedicated-server-build.html): File > Build Profiles, Linux/Windows Server, server subtarget.
- [Unity — Netcode packages comparison](https://docs.unity.com/multiplayer/netcode/netcode): phạm vi Netcode for GameObjects và Netcode for Entities.
- [Unity — Netcode for GameObjects RPC (2.7)](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.7/manual/advanced-topics/message-system/rpc.html): `[Rpc(SendTo.Server)]` và sender ID.
- [Unity NGO — NetworkVariables](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/networkvariable/index.html): persistent state, late join, serialization.
- [Unity NGO — Connection approval](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/connection-approval/): `ConnectionApprovalRequest.Payload` và server approval (payload không tự bảo mật).
- [Unity — Netcode for Entities gameplay](https://docs.unity.cn/Packages/com.unity.netcode%401.9/manual/creating-multiplayer-gameplay.html): ghost/connection/system model.
- [Unity — Netcode for Entities interpolation](https://docs.unity.cn/Packages/com.unity.netcode%401.9/manual/interpolation.html): snapshot, prediction/interpolation.
- [Unity Multiplayer Services — Sessions overview](https://docs.unity.com/en-us/mps-sdk/sessions-overview): session khác lobby/relay/match/netcode connection.
- [Unity Multiplayer Services — Matchmaker ticket flow](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-ticket-flow): ticket → server allocation → connection info.
- [Unity Multiplayer Services — Advanced matchmaking](https://docs.unity.com/en-us/mps-sdk/adv-matchmaking): `MatchmakeSessionAsync`, hủy ticket, Direct/Relay topology.
- [Unity Multiplayer Services — Matchmake to a local server](https://docs.unity.com/en-us/mps-sdk/matchmaking/mm-local-server): local server test qua allocation/Session và direct hoặc Relay.
- [Unity — Relay connection flow](https://docs.unity.com/en-us/mps-sdk/advanced-config/connection-flow): allocation, binding, join code và vai trò Relay.

**Ghi nhớ:** Dedicated Server là **nguồn thẩm quyền duy nhất** cho kết quả hợp tác; **Matchmaker** chọn người/phòng, **Session** quản lý thành viên/vòng đời, **Direct/Relay/UTP** chuyển dữ liệu, **NGO** đồng bộ state. Hai Client chỉ thực sự “cùng nhận một kết quả” khi **cùng matchId + requestId + resultId + revision + phase + teamScore** từ Server.

Với bối cảnh **kiem-thu-ghep-tran**, một workflow có thể xác minh là **đối chiếu protocol/crossplay/QoS → khóa một request/party → chống callback muộn và dọn allocation → tạo Dedicated Server room → connect G01/G02 → Ready → server ghi final snapshot → đối chiếu ba log → thử expired invite/reconnect → đo allocation/connect bottlenecks khi tải cao**. **Không** lấy một màn hình “Đã ghép” hoặc một con số 80 phòng làm bằng chứng hoàn tất phiên chơi.



