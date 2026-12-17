# Đồng bộ bảng xếp hạng khi kết thúc trận và thử gửi lại kết quả sau khi mất phản hồi

## Mục tiêu học tập

Một trận Unity co-op kết thúc với bốn người chơi. Server tính điểm và gửi bảng kết quả cho mọi client. Client A thấy bảng điểm, nhưng kết nối chập chờn đúng lúc hệ thống ghi thành tích lên dịch vụ bảng xếp hạng. Sau 5 giây không có phản hồi, client không biết **yêu cầu đã thất bại**, hay **server đã ghi thành công nhưng gói xác nhận (ACK) bị mất**. Nếu gửi lại vô điều kiện như một lượt cộng điểm mới, người chơi có thể được cộng hai lần.

Chủ đề này nằm trong chương **Phiên chơi với Netcode** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity bằng scene, GameObject/prefab, C#/MonoBehaviour, vật lý, đồ họa, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài dùng **Netcode for GameObjects (NGO) 2.13.x**, kiến trúc **client–server có server authority** và Unity Gaming Services (UGS) **Leaderboards** làm ví dụ dịch vụ lưu điểm.

Sau bài học, bạn có thể:

1. Phân biệt **bảng kết quả trong trận** với **bảng xếp hạng lâu dài trên dịch vụ**.
2. Chốt điểm, luật phá hòa và người tham gia trên server trước khi phát kết quả cho client.
3. Dùng `NetworkList`/`NetworkVariable` để đồng bộ trạng thái kết thúc trận, kể cả người vào muộn.
4. Phân biệt **RPC reliable** với **xác nhận nghiệp vụ rằng điểm đã được lưu**.
5. Thiết kế khóa idempotency `(seasonId, matchId, accountId)` và retry an toàn khi ACK bị mất.
6. Tách **chấp nhận kết quả vào ledger** khỏi **đã cập nhật UGS Leaderboards**.
7. Hiểu ảnh hưởng của chính sách **Best, Latest, Total Score** đến việc gửi lại.
8. Viết ví dụ C# cho snapshot Netcode, mô phỏng mất ACK và chỉ đọc leaderboard.
9. Xử lý disconnect, reconnect, host rời trận, reset mùa giải, tải lại bảng và lỗi tạm thời.
10. Lập ma trận kiểm thử để chứng minh **không mất điểm, không nhân đôi thành tích, UI không báo thành công khi chưa có bằng chứng**.

> **Quy tắc:** truyền có thể **ít nhất một lần** (at-least-once) khi phải thử lại; muốn tác dụng nghiệp vụ **tối đa một lần** (at-most-once effect), cần idempotency tại nơi có thẩm quyền. RPC reliable **không thay** transaction/ledger và không bảo đảm điểm đã lưu lên dịch vụ.

---

## 1. Hai loại bảng xếp hạng không được gộp làm một

| Đối tượng | Phạm vi | Nguồn dữ liệu | Khi nào cập nhật? | Cách đồng bộ |
| --- | --- | --- | --- | --- |
| **Match result board** | Một trận `matchId`, 2–8 người | Thống kê **server đã xác minh** | Khi kết thúc trận và chốt snapshot | NGO `NetworkList` + header `NetworkVariable`, hoặc snapshot có phiên bản |
| **Season/global leaderboard** | Nhiều trận, nhiều ngày/mùa giải | Backend/UGS Leaderboards | Sau khi kết quả đã được chấp nhận và xử lý | HTTPS/UGS API, query/refresh, phân trang |
| **Personal receipt** | Một account trong một trận | Ledger/Outbox phía server/backend | Khi ghi nhận/đẩy kết quả | Truy vấn theo `matchId` và tài khoản đã xác thực |
| **Local provisional UI** | Một client chưa đồng bộ xong | Dự đoán/giá trị hiển thị | Ngay khi match kết thúc cục bộ | Placeholder; **không dùng để phát thưởng** |

Một bảng 4 người ở cuối trận **không tự** là bảng xếp hạng toàn server. Một client có thể nhìn thấy mình đứng hạng 1 trong match, nhưng chưa có nghĩa thứ hạng global đã cập nhật hoặc score đã được lưu bền.

### Phân biệt ba trạng thái

~~~text
Match Finished       Server đã chốt thống kê trận
Result Accepted      Backend/ledger đã nhận và lưu kết quả
Leaderboard Synced   Điểm đã được ghi/xác minh trên bảng xếp hạng
~~~

Chỉ hiện “Đã lưu lên bảng xếp hạng” khi có bằng chứng từ backend; nếu chưa có ACK, UI nên ghi **“Đang xác nhận kết quả…”**, không tự suy thành thất bại hay thành công.

## 2. Trust boundary và đường đi chuẩn

~~~mermaid
sequenceDiagram
    participant P as Player client
    participant N as NGO match server
    participant D as Trusted result ledger/outbox
    participant L as UGS Leaderboards
    N->>N: Freeze authoritative stats / matchId
    N->>P: Publish finished board state
    N->>D: Commit(matchId,accountId,score,key)
    D->>D: Atomic dedupe / durable record
    D-->>N: Accepted or AlreadyAccepted
    D->>L: Outbox worker writes score
    L-->>D: Provider response
    D->>D: Mark synced / receipt
    P->>N: Query receipt (nếu chưa thấy ACK)
    N->>D: Lookup by trusted account+matchId
    D-->>N: Pending/Accepted/Synced
    N-->>P: Receipt state, không cấp điểm lại
    P->>L: Read public/player ranking
~~~

Có hai đường độc lập:

- **Realtime session:** NGO chỉ hiển thị bảng điểm và trạng thái kết thúc trận. Nó không phải nơi lưu thành tích bền qua server restart.
- **Trusted persistence:** backend hoặc dịch vụ server kiểm kết quả, ghi **ledger idempotent**, sau đó đồng bộ Leaderboards bằng cơ chế retry và giám sát riêng.

**Không cho client gửi `SetMyScoreRpc(1000000)`** rồi để server cộng vào bảng. Client chỉ được hỏi **“kết quả trận X của tôi đã được ghi chưa?”**. Điểm cần lấy từ thống kê **server**, không từ payload trong yêu cầu retry.

### Host và dedicated server

Nếu dùng **host** (một người vừa làm server vừa chơi), người kiểm soát tiến trình host cũng kiểm soát authority. Với game cạnh tranh/có reward giá trị, dùng **dedicated authoritative server** hoặc backend có chứng cứ trận phù hợp. NGO/Relay không biến host độc hại thành trusted server.

## 3. Chốt trận: một quyết định, một snapshot

### Khi nào được chốt kết quả?

Server cần một **state machine**:

| Trạng thái | Ý nghĩa | Cho phép |
| --- | --- | --- |
| `Playing` | Trận còn diễn ra. | Ghi kills/deaths/objectives theo luật server. |
| `Finishing` | Đã thỏa điều kiện kết thúc, dừng nhận thêm event điểm. | Tổng hợp và kiểm các chỉ số. |
| `Frozen` | Bảng cuối trận đã có `matchId` và version. | Phát snapshot, bắt đầu commit backend. |
| `Accepted` | Ledger xác nhận nhận kết quả. | Có thể hiển thị “đã ghi nhận”; chờ sync leaderboard. |
| `Synced` | Provider ghi/xác minh điểm. | Cho phép đọc lại global rank mới. |

**Không** cho `OnKill`, `OnObjectiveCompleted` hoặc callback physics tới sau khi Frozen âm thầm cộng điểm khác vào snapshot đã gửi. Nếu luật phải tính event đến trễ (ví dụ mô phỏng tick mạng), chốt ở **server tick định nghĩa trước**, đợi xử lý các pending events hợp lệ rồi freeze một lần.

### Xác định rank khi bằng điểm

Ví dụ luật trong bài:

1. `Score` giảm dần.
2. Nếu bằng score, `Kills` giảm dần.
3. Nếu bằng tiếp, `Deaths` tăng dần.
4. Nếu vẫn bằng, `SessionClientId` tăng dần **chỉ để trình bày ổn định trong trận**.

`SessionClientId` là ID connection NGO của trận, **không phải** account ID lưu dài hạn. Trong backend dùng `playerAccountId` gắn với tài khoản đã xác thực; client reconnect có thể nhận ClientId khác.

## 4. Định danh cho retry: matchId không phải NetworkObjectId

| ID | Ví dụ | Có dùng để dedupe lưu bền? |
| --- | --- | --- |
| `NetworkObjectId` | ID của Player Prefab đã spawned | **Không**, chỉ có giá trị trong network session. |
| `OwnerClientId` | 1, 2, 3 trong NGO | **Không**, có thể đổi khi reconnect. |
| `matchId` | UUID do authoritative match service cấp | **Có** sau khi backend xác minh nó thuộc trận hợp lệ. |
| `accountId` | ID account đã xác thực ở backend | **Có**, không chấp nhận giá trị client tự kê. |
| `seasonId` | `season_2026_12` | **Có**, phân biệt mùa/reset. |
| `boardRevision` | 1 cho snapshot cuối trận | Chống nhầm UI version; **không thay idempotency key**. |

**Khóa idempotency gợi ý:**

~~~text
leaderboardContributionKey = (seasonId, matchId, accountId)
~~~

Với mỗi khóa:

- Lần đầu: **insert** kết quả hợp lệ.
- Lần sau **cùng payload/hash**: trả lại **cùng receipt**, không tạo điểm mới.
- Lần sau **khác score**: báo **Conflict**, không ghi đè âm thầm.
- Trận không hợp lệ/score sai: **Rejected**, không lưu.
- Khi hết hạn season hoặc archival: xác định rõ policy giữ khóa, không tái sử dụng `matchId`.

**Chỉ lưu hash từ payload không làm payload trở nên đáng tin**; server phải tính điểm, và backend phải xác thực người gửi có quyền báo kết quả của trận đó.

## 5. NGO: RPC dành cho sự kiện, NetworkVariable/NetworkList dành cho trạng thái

NGO 2.13 có `[Rpc]` với `SendTo`/`RpcInvokePermission`. `RpcDelivery.Reliable` là mặc định và đảm bảo thứ tự nhất định trên cùng luồng sender, nhưng **không đảm bảo application/business commit đã hoàn thành** nếu tiến trình chết hoặc server gửi tiếp dữ liệu tới dịch vụ ngoài.

| Cơ chế | Nên dùng để | Hạn chế |
| --- | --- | --- |
| `[Rpc(SendTo.ClientsAndHost)]` | Gửi hiệu ứng kết thúc trận/chime hoặc lời nhắc tức thời. | Một lần; người vào muộn không tự nhận lịch sử RPC. |
| `NetworkVariable<T>` | Header trạng thái kết thúc trận, ID/revision, cờ đã kết thúc. | Phải tự định nghĩa dữ liệu, event lifecycle, permissions. |
| `NetworkList<T>` | Danh sách 2–8 hàng điểm cập nhật server-authoritative. | Dữ liệu nhiều rows/băng thông, cần kiểm consistency khi nhiều field đổi. |
| HTTP/Cloud Code/Backend | Lưu kết quả bền, retry, query và kiểm quyền. | Có lỗi timeout/5xx, cần idempotency và bảo mật. |

**Phân biệt 2 loại ACK:**

1. **Transport ACK:** một tầng truyền xác nhận packet được chuyển theo cơ chế của transport.
2. **Business receipt:** backend nói “khóa `(seasonId,matchId,accountId)` đã commit” hoặc “leaderboard đã sync”.

Ngay cả khi RPC đã gửi bằng **Reliable**, phản hồi application có thể mất hoặc server/backend chết giữa hai hành động; phải có truy vấn trạng thái và retry **không nhân đôi hiệu ứng**.

Nguồn: [NGO RPC 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/advanced-topics/message-system/rpc.html), [NetworkVariables 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/basics/networkvariable.html).

## 6. C# mẫu 1: một hàng điểm có thể serialize qua NGO

Tạo `MatchBoardTypes.cs`. Đây là dữ liệu **hiển thị trong session**, dùng `SessionClientId` để xác định Player hiện kết nối; phần ghi backend **không** dùng ID này làm account key.

~~~csharp
using System;
using Unity.Collections;
using Unity.Netcode;

public struct MatchBoardRow :
    INetworkSerializable, IEquatable<MatchBoardRow>
{
    public ulong SessionClientId;
    public int Score;
    public int Kills;
    public int Deaths;
    public int Place;
    public int Revision;

    public void NetworkSerialize<T>(
        BufferSerializer<T> serializer)
        where T : IReaderWriter
    {
        serializer.SerializeValue(ref SessionClientId);
        serializer.SerializeValue(ref Score);
        serializer.SerializeValue(ref Kills);
        serializer.SerializeValue(ref Deaths);
        serializer.SerializeValue(ref Place);
        serializer.SerializeValue(ref Revision);
    }

    public bool Equals(MatchBoardRow other)
    {
        return SessionClientId == other.SessionClientId &&
               Score == other.Score &&
               Kills == other.Kills &&
               Deaths == other.Deaths &&
               Place == other.Place &&
               Revision == other.Revision;
    }
}

public struct MatchBoardHeader :
    INetworkSerializable, IEquatable<MatchBoardHeader>
{
    // UUID "N" dài 32 ký tự, không chứa PII.
    public FixedString64Bytes MatchId;
    public int Revision;
    public int RowCount;

    public void NetworkSerialize<T>(
        BufferSerializer<T> serializer)
        where T : IReaderWriter
    {
        serializer.SerializeValue(ref MatchId);
        serializer.SerializeValue(ref Revision);
        serializer.SerializeValue(ref RowCount);
    }

    public bool Equals(MatchBoardHeader other)
    {
        return MatchId.Equals(other.MatchId) &&
               Revision == other.Revision &&
               RowCount == other.RowCount;
    }
}
~~~

**Lý do dùng dữ liệu unmanaged:** `NetworkList<T>` yêu cầu `T : unmanaged, IEquatable<T>`. Không đặt `string displayName` hay `Texture2D` vào struct mạng này. Tên hiển thị cần đi qua hệ profile/name service phù hợp, privacy/moderation và cache riêng.

**Không lấy `Place` làm rank toàn mùa.** Đây là thứ hạng trong một trận do server tính, theo luật phá hòa mô tả ở mục 3.

## 7. C# mẫu 2: server phát bảng điểm kết thúc trận một lần

Tạo `EndMatchBoardNet.cs` trên GameObject có `NetworkObject`, được server spawn và giữ đủ lâu để clients đọc bảng điểm. Với scene transition, bảo đảm object tồn tại/được đồng bộ bằng NGO network scene management theo thiết kế.

~~~csharp
using System;
using System.Collections.Generic;
using Unity.Netcode;
using Unity.Collections;
using UnityEngine;

[RequireComponent(typeof(NetworkObject))]
public sealed class EndMatchBoardNet : NetworkBehaviour
{
    private const int MaxPlayers = 16;

    private NetworkList<MatchBoardRow> rows;

    private readonly NetworkVariable<MatchBoardHeader> header =
        new NetworkVariable<MatchBoardHeader>(
            default,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public event Action BoardReady;

    private void Awake()
    {
        // NetworkList: khởi tạo trong Awake, không phải
        // field initializer, theo NGO lifecycle.
        rows = new NetworkList<MatchBoardRow>();
    }

    public override void OnNetworkSpawn()
    {
        rows.OnListChanged += OnRowsChanged;
        header.OnValueChanged += OnHeaderChanged;

        // Late joiner có thể nhận full state lúc spawn;
        // đừng chỉ đợi OnValueChanged ở tương lai.
        NotifyIfReady();
    }

    public override void OnNetworkDespawn()
    {
        rows.OnListChanged -= OnRowsChanged;
        header.OnValueChanged -= OnHeaderChanged;
        BoardReady = null;
        base.OnNetworkDespawn();
    }

    public override void OnDestroy()
    {
        if (rows != null)
            rows.Dispose();

        base.OnDestroy();
    }

    private void OnRowsChanged(
        NetworkListEvent<MatchBoardRow> change)
    {
        NotifyIfReady();
    }

    private void OnHeaderChanged(
        MatchBoardHeader previous,
        MatchBoardHeader current)
    {
        NotifyIfReady();
    }

    private bool IsConsistent()
    {
        MatchBoardHeader h = header.Value;

        if (!IsSpawned || h.Revision <= 0 ||
            h.RowCount <= 0 ||
            h.RowCount != rows.Count)
            return false;

        for (int i = 0; i < rows.Count; i++)
        {
            if (rows[i].Revision != h.Revision)
                return false;
        }

        return true;
    }

    private void NotifyIfReady()
    {
        if (IsConsistent())
            BoardReady?.Invoke();
    }

    // Gọi từ server match coordinator SAU khi đã
    // khóa thống kê. KHÔNG gọi bằng RPC từ client.
    public bool ServerPublishFinalBoard(
        string matchId,
        IReadOnlyList<MatchBoardRow> verifiedStats)
    {
        if (!IsServer || !IsSpawned ||
            header.Value.Revision != 0 ||
            verifiedStats == null ||
            verifiedStats.Count < 1 ||
            verifiedStats.Count > MaxPlayers ||
            !Guid.TryParseExact(matchId, "N", out _))
            return false;

        // Chỉ nhận thống kê từ server gameplay owner.
        var sorted = new List<MatchBoardRow>(
            verifiedStats.Count);

        for (int i = 0; i < verifiedStats.Count; i++)
        {
            MatchBoardRow r = verifiedStats[i];

            if (r.Score < 0 || r.Score > 1000000 ||
                r.Kills < 0 || r.Deaths < 0)
                return false;

            for (int j = 0; j < i; j++)
            {
                if (verifiedStats[j].SessionClientId ==
                    r.SessionClientId)
                    return false;
            }

            sorted.Add(r);
        }

        // Rank trong trận: Score desc; Kills desc;
        // Deaths asc; SessionClientId asc.
        sorted.Sort((a, b) =>
        {
            int cmp = b.Score.CompareTo(a.Score);
            if (cmp != 0) return cmp;

            cmp = b.Kills.CompareTo(a.Kills);
            if (cmp != 0) return cmp;

            cmp = a.Deaths.CompareTo(b.Deaths);
            if (cmp != 0) return cmp;

            return a.SessionClientId.CompareTo(
                b.SessionClientId);
        });

        rows.Clear();

        for (int i = 0; i < sorted.Count; i++)
        {
            MatchBoardRow r = sorted[i];
            r.Place = i + 1;
            r.Revision = 1;
            rows.Add(r);
        }

        // Header set cuối; client chỉ coi board hợp lệ
        // khi count và mọi row revision khớp.
        header.Value = new MatchBoardHeader
        {
            MatchId = new FixedString64Bytes(matchId),
            Revision = 1,
            RowCount = rows.Count
        };

        return true;
    }

    // UI gọi hàm read-only này (không tự ghi scores).
    public bool TryCopyFinalBoard(
        List<MatchBoardRow> output,
        out string matchId)
    {
        matchId = string.Empty;

        if (output == null || !IsConsistent())
            return false;

        output.Clear();

        for (int i = 0; i < rows.Count; i++)
            output.Add(rows[i]);

        matchId = header.Value.MatchId.ToString();
        return true;
    }
}
~~~

### Đọc code theo luồng

1. **Server** chốt thống kê, gọi `ServerPublishFinalBoard` đúng một lần. Sau khi `header.Revision` khác 0, lời gọi thứ hai bị từ chối.
2. Code sort theo luật đã định; không tin `Place` từ client.
3. `rows.Clear/Add` có thể tạo nhiều delta; quy mô bài chỉ **2–8 người**, demo đặt giới hạn 16. Đừng áp nguyên cho leaderboard toàn cầu hàng nghìn người.
4. `header` được ghi cuối. Client chỉ hiển thị khi `RowCount` khớp và mọi `row.Revision` bằng header.
5. `OnNetworkSpawn` gọi `NotifyIfReady` để **late joiner** thấy snapshot sẵn có. Khi đang load/delta chưa đồng bộ, nó chờ event tiếp theo.
6. UI subscribe `BoardReady` ở lifecycle riêng, nhưng cũng **phải gọi `TryCopyFinalBoard` ngay lúc mở panel**; nếu nó subscribe sau khi board đã ready thì có thể không nhận event mới.
7. `NetworkList` được tạo ở `Awake` và `Dispose` khi object bị hủy, không tạo trong mỗi frame.
8. Bảng này chỉ chứa **session ClientId và thống kê đã xác minh**. Dữ liệu account ID/purchase/backend receipt **không** được phát cho mọi client.
9. Header revision=1 vì ví dụ **một snapshot cuối trận**. Nếu game có correction hợp lệ, phải thiết kế revision mới, đồng bộ atomically ở cấp nghiệp vụ và xử lý lệnh đã lưu trước đó.

**Chú ý tính nhất quán:** header + list là hai network fields khác nhau, không phải database transaction/packet snapshot nguyên tử. Kiểm Count và Revision giúp tránh phần lớn trường hợp hiển thị bảng nửa cũ/nửa mới trong mô hình **publish một lần**; nếu có nhiều revisions song song, cần protocol chuyển trạng thái hoặc snapshot message có version toàn bộ.

Nguồn: [NetworkList API 2.13](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkList-1.html), [NetworkBehaviour lifecycle](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkBehaviour.html).

## 8. Chuỗi thực hiện sau khi chốt trận

~~~text
ServerMatchCoordinator
  → Stop combat scoring at final server tick
  → Build trusted per-player stats
  → Allocate authoritative matchId (unique, stable)
  → EndMatchBoardNet.ServerPublishFinalBoard(...)
  → Build durable result per authenticated player
  → Enqueue/commit through trusted backend gateway
  → On backend receipt: Accepted / AlreadyAccepted
  → On Leaderboards provider confirmation: Synced
  → UI shows status; clients can query again
~~~

Để tránh race giữa client disconnect và cuối trận:

- Giữ **danh sách người tham gia** và điểm đã server ghi, không chỉ liệt kê `ConnectedClients` ở giây cuối.
- Ánh xạ `SessionClientId → authenticatedAccountId` ở server khi connection được xác thực; lưu theo **match participant snapshot**, không tự hỏi client “accountId của bạn là gì” trong RPC.
- Xác định policy cho người rời trận: được giữ điểm, bị xử thua, chỉ tính khi đủ thời lượng, hoặc hủy trận. Luật phải nhất quán và chống việc disconnect để tránh penalty.
- Chỉ ghi kết quả sau khi biết chắc **trận đã kết thúc theo luật**; không để clients tự gửi kết quả đầy đủ.
- Nếu kết quả đang được commit, đừng xóa ledger/outbox chỉ vì scene match bị unload.

## 9. Tại sao phải retry dù đã gửi Reliable RPC?

Giả sử server gửi bản ghi result tới backend qua HTTPS:

~~~text
t0:   Server → Backend: Submit(match=M, account=A, score=1200)
t1:   Backend INSERT result thành công
t2:   Backend → Server: 200 Accepted
t3:   Mất kết nối ngay trước khi Server nhận response
t4:   Server timeout; kết quả nghiệp vụ UNKNOWN
t5:   Server retry cùng key (M,A)
t6:   Backend trả AlreadyAccepted, không INSERT lần nữa
~~~

Nếu ở `t4` server giả định request **chắc chắn thất bại** và tạo một lệnh “cộng 1200” mới không có idempotency key, có thể ghi **2.400** vào season total.

### Ba mức bảo đảm phải phân biệt

| Tình huống | Điều có thể đảm bảo |
| --- | --- |
| Chỉ gửi một lần, không retry | At-most-once send: có thể **mất kết quả** nếu gói không tới. |
| Retry timeout mà không dedupe | At-least-once delivery: có thể **nhân đôi hiệu ứng**. |
| Retry **cùng stable key**, backend atomic dedupe | At-least-once attempt, **một kết quả được chấp nhận cho mỗi key**. |

**Không hứa “exactly-once network delivery”.** Thiết kế thực tế hướng tới **effectively-once business effect** nhờ unique constraint/transaction và truy vấn trạng thái sau lỗi không rõ.

### Mất ACK khác với request bị từ chối

| Server nhận phản hồi | Cách xử lý |
| --- | --- |
| `Accepted` | Đã lưu ledger; gửi receipt cho người chơi. |
| `AlreadyAccepted` | Lệnh trùng hợp lệ; **không** ghi thêm điểm. |
| `Conflict` | Cùng key nhưng score khác; **không retry tự động bằng score mới**. |
| `ValidationRejected` / `Unauthorized` | Sửa lỗi/truy cập, không retry vô hạn. |
| Timeout, kết nối reset, lỗi 5xx | **Unknown outcome**; query hoặc retry cùng idempotency key với backoff. |
| Rate limit/429 | Tôn trọng `Retry-After` nếu có, giảm tốc, không tạo request ID mới. |

## 10. C# mẫu 3: mô phỏng mất ACK sau khi dữ liệu đã ghi

Mẫu này minh họa đúng tình huống **giao dịch đã thành công nhưng server không nhận response**. Code C# thuần để thử bằng harness/unit test; **không** giả vờ có backend thật. Lưu trong `LossyResultGatewayLab.cs`.

~~~csharp
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

public sealed class TrustedMatchResult
{
    public string SeasonId { get; }
    public string MatchId { get; }
    public string AccountId { get; }
    public int Score { get; }

    public TrustedMatchResult(
        string seasonId,
        string matchId,
        string accountId,
        int score)
    {
        SeasonId = seasonId;
        MatchId = matchId;
        AccountId = accountId;
        Score = score;
    }

    public string IdempotencyKey =>
        SeasonId + "|" + MatchId + "|" + AccountId;
}

public enum CommitOutcome
{
    Accepted,
    AlreadyAccepted,
    Conflict
}

public sealed class LossyResultGatewayLab
{
    private readonly Dictionary<string, TrustedMatchResult>
        accepted = new Dictionary<string, TrustedMatchResult>(
            StringComparer.Ordinal);

    // Test injection: chỉ làm mất ACK lần đầu.
    public bool DropNextAcknowledgement { get; set; }

    public int UniqueResults => accepted.Count;

    public async Task<CommitOutcome> SubmitAsync(
        TrustedMatchResult result,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();

        if (result == null ||
            string.IsNullOrWhiteSpace(result.SeasonId) ||
            string.IsNullOrWhiteSpace(result.MatchId) ||
            string.IsNullOrWhiteSpace(result.AccountId) ||
            result.Score < 0)
            throw new ArgumentException(
                "Only trusted valid results are accepted.");

        string key = result.IdempotencyKey;
        CommitOutcome reply;

        if (accepted.TryGetValue(
                key, out TrustedMatchResult original))
        {
            reply = original.Score == result.Score
                ? CommitOutcome.AlreadyAccepted
                : CommitOutcome.Conflict;
        }
        else
        {
            // Mô phỏng ghi thành công ở backend.
            accepted.Add(key, result);
            reply = CommitOutcome.Accepted;
        }

        await Task.Yield();

        // Trường hợp khó: dữ liệu ĐÃ ghi nhưng
        // phản hồi lại bị mất. Caller sẽ timeout.
        if (DropNextAcknowledgement)
        {
            DropNextAcknowledgement = false;
            throw new TimeoutException(
                "Simulated ACK loss AFTER commit.");
        }

        return reply;
    }
}

public static class ServerResultRetry
{
    // Chỉ server/backend chạy với trusted result.
    public static async Task<CommitOutcome> RetryAsync(
        LossyResultGatewayLab gateway,
        TrustedMatchResult result,
        CancellationToken cancellationToken)
    {
        for (int attempt = 0; attempt < 4; attempt++)
        {
            try
            {
                CommitOutcome outcome = await gateway
                    .SubmitAsync(result, cancellationToken);

                // Conflict là lỗi nghiệp vụ, không
                // tạo ID mới hoặc tự sửa score để retry.
                return outcome;
            }
            catch (TimeoutException) when (attempt < 3)
            {
                int backoffMs = 100 * (1 << attempt);
                await Task.Delay(
                    backoffMs, cancellationToken);
            }
        }

        throw new TimeoutException(
            "Retry budget exhausted; status UNKNOWN.");
    }
}
~~~

### Chạy bài thử mất ACK

~~~csharp
// Đặt trong async Task của test harness; đây là
// bản ghi được tạo từ kết quả SERVER đã freeze.
var gateway = new LossyResultGatewayLab
{
    DropNextAcknowledgement = true
};

var result = new TrustedMatchResult(
    "season_01",
    "9bd3a1ce6e784d4caf04e872a135672b",
    "account_A",
    1200);

CommitOutcome outcome = await ServerResultRetry
    .RetryAsync(
        gateway,
        result,
        System.Threading.CancellationToken.None);

// outcome == AlreadyAccepted
// gateway.UniqueResults == 1
~~~

**Điều diễn ra thật trong mẫu:**

1. Attempt 1: `accepted.Add(key,result)` lưu thành công; hàm cố ý `throw TimeoutException` **sau khi ghi**.
2. Server không biết đã lưu hay chưa và thử lại **cùng `TrustedMatchResult`/key**.
3. Attempt 2: dictionary thấy key cũ và cùng score ⇒ `AlreadyAccepted`.
4. Số bản ghi duy nhất vẫn là **1**.

Nếu attempt 2 dùng **cùng key nhưng score=9000**, backend trả `Conflict`. **Không tự gộp hai điểm, không tự lấy score lớn hơn** nếu luật chưa cho phép.

### Giới hạn của in-memory test

- `Dictionary` mất dữ liệu khi tiến trình restart; nó **không** phải persistent ledger, không có transaction hay concurrency control.
- `SubmitAsync` dùng `Task.Yield` để mô phỏng bất đồng bộ, **không tạo timeout thật** của HTTP.
- Mẫu chỉ mô phỏng **một server process và một request tuần tự**; nhiều workers đồng thời cần unique constraint/atomic insert trong DB.
- `String key` demo cần namespace/delimiter escaping hoặc composite key typed trong production; backend phải kiểm season/match/account được cấp phát hợp lệ.
- Trường hợp response luôn mất quá 4 lần trả trạng thái **UNKNOWN**, không được ghi “Failed chắc chắn” hay cho phép người chơi nhận thưởng lại bằng key khác.
- Không gửi `TrustedMatchResult` từ client: chữ “Trusted” chỉ có ý nghĩa nếu server thật sự **tự tính và xác thực**.

## 11. Backend thật: ledger và outbox thay cho Dictionary

Trong production, cần một thành phần server tin cậy giữa NGO match server và Leaderboards:

~~~text
Trusted Match Result API
  Input: seasonId, matchId, authenticated accountId,
         server-calculated score, resultHash/version
  ├─ Verify match server credentials/authorization
  ├─ Verify match finalized, participant/member, score range
  ├─ TRANSACTION
  │   ├─ INSERT unique (seasonId,matchId,accountId)
  │   ├─ If same key+payload: return existing receipt
  │   ├─ If same key+different payload: reject conflict
  │   └─ INSERT outbox event if first accepted
  └─ Return receipt (accepted, receiptId, status)
                   ↓
      Outbox worker (retry/backoff/jitter)
                   ↓
        UGS Leaderboards (provider)
                   ↓
      Mark Synced / track provider response
~~~

**Điểm then chốt:** ledger insert và outbox insert cần **cùng transaction**. Nếu ghi ledger thành công rồi crash trước khi tạo outbox, bản ghi sẽ mắc kẹt không được đẩy leaderboard. Nếu ghi provider trước rồi mới ghi ledger, một lần retry có thể cộng trùng.

### Pseudocode SQL (không chạy nguyên xi mọi database)

~~~sql
BEGIN;

-- Cần UNIQUE(season_id, match_id, account_id).
INSERT INTO match_results
  (season_id, match_id, account_id, score, payload_hash)
VALUES
  (:season, :match, :account, :score, :hash)
ON CONFLICT (season_id, match_id, account_id)
DO NOTHING;

-- Sau đó SELECT bản ghi đã có theo key.
-- Nếu hash/score khác: rollback + trả Conflict.
-- Nếu là bản mới, INSERT outbox event bằng unique key
-- trong CÙNG transaction, rồi COMMIT.

COMMIT;
~~~

Câu lệnh chỉ minh họa **unique key + transaction**, chưa phải stored procedure hoàn chỉnh. Đừng chuyển một `SELECT "có chưa?"` rồi `await` rồi `INSERT` không khóa, vì hai workers có thể đều thấy chưa có kết quả.

### Trạng thái cần lưu

| Trạng thái | Ý nghĩa | Phản hồi UI |
| --- | --- | --- |
| `Pending` | Chưa biết backend đã nhận; có request đang chờ/thử lại. | “Đang lưu kết quả…” |
| `Accepted` | Ledger đã commit kết quả hợp lệ. | “Kết quả đã được ghi nhận.” |
| `Syncing` | Outbox đang đẩy lên Leaderboards. | “Đang cập nhật bảng xếp hạng…” |
| `Synced` | Provider ghi/xác minh theo policy. | “Đã cập nhật bảng xếp hạng.” |
| `Rejected/Conflict` | Result không hợp lệ hoặc trùng key khác payload. | Thông báo hỗ trợ và mã sự cố, không đổi score client. |
| `Unknown` | Timeout/không thể xác định outcome. | “Chưa xác nhận; có thể thử kiểm tra lại.” |

**Đừng ép `Synced` chỉ vì HTTP 200 từ một endpoint trung gian** nếu endpoint chỉ xác nhận đã xếp hàng. Phải định nghĩa rõ receipt cấp nào.

## 12. UGS Leaderboards: Best, Latest, Total ảnh hưởng retry ra sao?

Unity Leaderboards hỗ trợ **Best Score, Latest Score, Total Score** và thứ tự rank tăng/giảm theo cấu hình; có cả season reset, metadata, bucketing/tiering.

| Strategy | Nếu gửi cùng score 1200 hai lần | Nguy cơ |
| --- | --- | --- |
| **Best Score (Keep Best)** | Giá trị tốt nhất thường không đổi nếu gửi lại chính xác cùng 1200. | Ít rủi ro cộng trùng, nhưng **không thay quyền xác minh score**; điểm giả cao vẫn có thể được lưu nếu client có quyền viết. |
| **Latest Score (Keep Latest)** | Giá trị cuối có thể vẫn là 1200 nếu duplicate không đổi. | Retry **bản cũ đến muộn** có thể ghi đè một kết quả mới nếu chưa có ordering/version policy. |
| **Total Score (Aggregate)** | Có thể cộng **1200 + 1200 = 2400**. | **Nguy hiểm nhất khi retry ghi trùng**; cần dedupe trước side effect và cơ chế reconcile. |

**Cấu hình Leaderboards không tự biết `matchId` của bạn.** Đính metadata `matchId` vào submission **không mặc nhiên tạo unique constraint/idempotency**. Metadata có giới hạn kích thước và chỉ nên dùng để tra cứu/hiển thị, không giả định provider sẽ dedupe theo đó.

### Chọn chiến lược theo game

- Time trial muốn thấp nhất: **Best Score + sort ascending**.
- Điểm cao nhất trong một màn: **Best Score + sort descending**.
- Xếp hạng kết quả hiện hành của một run: **Latest Score**, với protection khỏi stale/out-of-order update.
- Điểm tích lũy cả mùa: **Total Score** nếu nghiệp vụ cần cộng từng contribution; **outbox + ledger** và đối soát là bắt buộc.

Nếu provider **không có idempotency token cho thao tác aggregate**, dù worker đã dedupe local, sự cố **provider ghi thành công nhưng HTTP response bị mất** vẫn nguy hiểm. Chỉ dùng outbox retry đơn thuần **không tự bảo đảm exactly-once side effect ở provider**. Có ba lựa chọn kiến trúc:

1. **Lưu season total authoritative trong ledger**, rồi đồng bộ **giá trị tuyệt đối** sang leaderboard Latest/Best phù hợp, có version/ordering/reconciliation; tránh dùng phép cộng provider cho retry.
2. Nếu buộc dùng **Total Score**, cần kiểm khả năng idempotency giao thức/provider hoặc cơ chế status/reconcile có thể chứng minh không cộng trùng; khi outcome unknown phải **đối soát trước khi re-submit**.
3. Thiết kế một bảng xếp hạng custom từ **sum ledger** ở backend, rồi chỉ dùng UGS để hiển thị những giá trị đã chốt theo mô hình phù hợp.

**Không khẳng định một giao dịch DB nội bộ bảo đảm idempotency của API Leaderboards bên ngoài** nếu cả hai không có transaction chung.

Nguồn: [UGS Leaderboards features](https://docs.unity.com/en-us/leaderboards/features), [Leaderboards Admin API — updateType](https://docs.unity.com/en-us/oas-leaderboards-admin/1.0.0).

## 13. Khi mất phản hồi: ai được thử gửi lại cái gì?

### Client không được gửi lại điểm

**Sai:**

~~~text
Client chưa thấy rank mới
  → gọi AddPlayerScoreAsync(leaderboardId, 1200)
  → gọi lại sau 5 giây
  → nếu Total Score có thể cộng trùng
  → score có thể bị client giả mạo
~~~

**Đúng:**

~~~text
Client chưa nhận business receipt
  → gửi "CheckResult(matchId)" qua Player-owned RPC
  → server xác định SenderClientId → authenticated accountId
  → backend lookup (seasonId, matchId, accountId)
  → trả Pending / Accepted / Synced / Unknown
  → nếu server cần retry, server dùng CÙNG trusted record/key
  → client chỉ cập nhật trạng thái UI và refresh leaderboard
~~~

### RPC truy vấn receipt (pseudocode tích hợp)

~~~csharp
// Gắn lên Player-owned NetworkBehaviour.
// Đây là snippet thiết kế: backendResultService và
// account mapping phải do server dự án triển khai.

[Rpc(SendTo.Server,
     InvokePermission = RpcInvokePermission.Owner)]
private void QueryResultReceiptRpc(
    FixedString64Bytes matchId,
    RpcParams rpcParams = default)
{
    if (!IsServer || !IsSpawned)
        return;

    ulong sender = rpcParams.Receive.SenderClientId;

    if (sender != OwnerClientId)
        return;

    // PHẢI xác minh sender là PlayerObject của
    // connection, rồi resolve accountId trên SERVER.
    // backendResultService.Lookup(seasonId, matchId, accountId)
    // chỉ TRA CỨU trạng thái; KHÔNG credit score.
    // Trả receipt bằng server-only RPC tới Owner
    // hoặc state owner-read thích hợp.
}
~~~

Đoạn trên **cố ý là pseudocode tích hợp** để không tạo cảm giác một lệnh RPC đã có backend identity/ledger thật. `matchId` do client gửi chỉ dùng để chọn bản ghi; server kiểm **match thuộc account** trước khi trả receipt, tránh lộ kết quả của người khác.

**Với reconnect:** ClientId có thể thay đổi; backend lưu theo accountId xác thực. Người chơi vào phiên mới vẫn có thể query `matchId` cũ, nếu retention/authorization cho phép. Nếu chỉ giữ receipt trong `NetworkObject` của trận đã despawn, mất kết nối là mất khả năng truy vấn.

### Nếu thiếu cả kết nối tới match server

Có thể cho UI gọi **backend receipt read endpoint** bằng session/auth token phù hợp, hoặc dùng một dịch vụ history riêng. Không cho client tự tạo bản ghi trusted mới. Nếu kết quả chưa có vì match server chưa gửi/đã crash, hệ thống cần **durable match journal/recovery policy** phía server, không thể phục hồi điểm đúng chỉ từ ảnh chụp màn hình của client.

## 14. Hiển thị global ranking bằng UGS SDK (chỉ đọc)

Nếu dự án đã cấu hình UGS Project ID, `com.unity.services.leaderboards` và Authentication, client có thể **đọc** bảng xếp hạng để trình bày. Ví dụ khởi tạo một lần tại bootstrap:

~~~csharp
using System;
using System.Threading.Tasks;
using UnityEngine;
using Unity.Services.Core;
using Unity.Services.Authentication;
using Unity.Services.Leaderboards;
using Unity.Services.Leaderboards.Models;

public sealed class GlobalLeaderboardReader : MonoBehaviour
{
    [SerializeField]
    private string leaderboardId = "arena_season_01";

    private bool ready;

    private async void Start()
    {
        try
        {
            await UnityServices.InitializeAsync();

            if (!AuthenticationService.Instance.IsSignedIn)
            {
                await AuthenticationService.Instance
                    .SignInAnonymouslyAsync();
            }

            ready = true;
        }
        catch (Exception e)
        {
            Debug.LogWarning(
                "Leaderboard init unavailable: " +
                e.GetType().Name);
        }
    }

    public async Task RefreshTopTenAsync()
    {
        if (!ready)
            return;

        try
        {
            var response = await LeaderboardsService
                .Instance.GetScoresAsync(
                    leaderboardId,
                    new GetScoresOptions
                    {
                        Offset = 0,
                        Limit = 10
                    });

            // Render bằng UI/presenter của dự án,
            // không biến rank thành score mới.
            Debug.Log(
                "Leaderboard rows received: " +
                response.Results.Count);
        }
        catch (Exception e)
        {
            Debug.LogWarning(
                "Leaderboard read unavailable: " +
                e.GetType().Name);
        }
    }
}
~~~

**Đây là mã đọc**, không có `AddPlayerScoreAsync` trên client. SDK công khai có hỗ trợ ghi score:

~~~csharp
// API tồn tại, nhưng KHÔNG để client cạnh tranh
// tự gọi bằng kết quả tự kê khai:
await LeaderboardsService.Instance
    .AddPlayerScoreAsync("arena_season_01", 1200);
~~~

Trong production, dùng **Access Control/Cloud Code/trusted server gateway** để chặn đường ghi trực tiếp không được phép, xác minh số liệu ở server rồi mới submit. **Chỉ chuyển việc gọi SDK vào Cloud Code** chưa đủ an toàn nếu Cloud Code vẫn tin `score` do client tự truyền mà không kiểm luật; backend phải kiểm chữ ký/quyền server, match ID và kết quả frozen.

**Các lưu ý vận hành:**

- Kết quả từ `GetScoresAsync` có thể chưa phản ánh record vừa được chấp nhận nếu outbox/provider đang xử lý; UI giữ hai trạng thái **receipt và ranking** riêng.
- Pagination/sort/reset/version do leaderboard cấu hình; top 10 toàn cầu **không** giống bảng xếp hạng trong trận.
- Bucketing có thể yêu cầu player đã nộp score mới truy xuất một số range; xử lý 404/ScoreSubmissionRequired theo API.
- Nếu người dùng chưa sign-in hoặc mạng lỗi, UI cho phép xem bảng match đã sync và hiện retry read, không dùng giá trị giả thay rank.
- `AuthenticationService.SignInAnonymouslyAsync` là cách setup mẫu; nếu cần score bền khi đổi thiết bị, dùng account linking/chính sách identity phù hợp.
- API/package versions có thể thay đổi: kiểm bản package thật trong Package Manager, namespace và overload trong IDE khi triển khai.

Nguồn: [UGS Leaderboards SDK — Add score](https://docs.unity.com/en-us/leaderboards/tutorials/unity-sdk/add-new-score), [Get scores](https://docs.unity.com/en-us/leaderboards/tutorials/unity-sdk/get-score), [Get started](https://docs.unity.com/en-us/leaderboards/get-started), [Access Control example](https://docs.unity.com/en-us/engine/6000.3/manual/building-blocks/liveops/leaderboard).

## 15. Chiến lược retry phía server

Không phải lỗi nào cũng đáng thử lại:

| Phân loại | Ví dụ | Hành động |
| --- | --- | --- |
| **Transient** | Connection reset, timeout, 502, 503 | Giữ idempotency key, exponential backoff + jitter. |
| **Rate limited** | HTTP 429 | Tôn trọng Retry-After và giới hạn concurrency. |
| **Unknown commit outcome** | Đã POST nhưng ACK mất | Lookup receipt/reconcile; retry cùng key nếu an toàn. |
| **Permanent validation** | Invalid score, không thuộc match, season không hợp lệ | Reject, không retry mãi. |
| **Conflict** | Cùng key nhưng payload khác | Cảnh báo/manual review, không overwrite. |
| **Unauthorized** | Token server hết hạn/misconfigured | Refresh credential theo quy trình server, không ghi bằng token client. |
| **Season changed** | Bảng được reset khi job còn pending | Chốt seasonId/version trong record; policy archive/reconcile. |

### Exponential backoff minh họa

Đặt delay cơ bản \(d=0{,}5\) giây, giới hạn 4 lần retry:

| Lần retry | Delay trước thử lại | Tổng thời gian chờ |
| --- | ---: | ---: |
| 1 | 0,5 s | 0,5 s |
| 2 | 1,0 s | 1,5 s |
| 3 | 2,0 s | 3,5 s |
| 4 | 4,0 s | 7,5 s |

Số liệu **giả định trước jitter**, không tính network time hay retry-after. Production thêm jitter và giới hạn tổng thời gian/attempts, đồng thời giữ record pending bền cho worker hồi phục. Không cho 1.000 clients cùng retry ở đúng một thời điểm, tạo **thundering herd**.

### Outbox retry khác client retry

- **Outbox** tồn tại bền phía server/backend, có thể tiếp tục sau khi match server tắt.
- Client “Refresh status” chỉ **đọc receipt**; không tạo kết quả mới.
- Khi provider trả xác nhận, worker ghi `Synced` với metadata/thời gian và chỉ thông báo UI khi có kết nối.
- Nếu provider không có idempotent write semantics, cần reconcile trước khi replay side effect.
- Dùng retry có hạn mức và telemetry để phát hiện queue backlog; không cố retry vô hạn trên main thread Unity.

## 16. Disconnect, late join, host migration và scene lifecycle

| Tình huống | Điều cần làm |
| --- | --- |
| Client mất mạng lúc trận kết thúc | Server vẫn freeze stats và persist dựa trên participant/account mapping. |
| Client quay lại trước khi match object bị hủy | `NetworkList`/header đồng bộ snapshot hiện tại nếu còn quan sát object. |
| Client quay lại sau khi server/session đóng | Đọc receipt/history từ backend bằng authenticated account + matchId. |
| Host rời đột ngột | Không giả định NGO tự bảo toàn toàn bộ ledger; cần host-migration/recovery riêng hoặc dedicated server. |
| Một người thoát trận sớm | Theo policy server: forfeit/reward điều kiện, không cho client tự quyết. |
| NGO scene unload | Không giữ `NetworkObjectId` đã despawn làm stable record ID. |
| Backend timeout khi game đã quay menu | Outbox tiếp tục commit; UI phải cho xem trạng thái pending và refresh sau. |
| Season reset giữa lúc pending | Bản ghi giữ seasonId gốc, xử lý theo chính sách version/archival. |
| Offline spectator/late join | Không nhận các RPC kết thúc trận cũ, cần snapshot/network state hoặc history. |
| Player đổi tên hiển thị | Kết quả và accountId vẫn ổn; UI dùng tên hiện tại theo privacy/moderation policy. |

**Đừng cho session kết thúc bằng cách xóa mọi pending result trong MonoBehaviour.OnDestroy().** Nếu kết quả có giá trị lâu dài, backend phải sở hữu nó trước khi match server có thể thoát thành công hoặc có cơ chế bền phục hồi.

### Vòng đời UI

- Panel cuối trận có thể subscribe `EndMatchBoardNet.BoardReady`, nhưng **phải gọi `TryCopyFinalBoard` ngay khi mở** vì bảng có thể đã có trước lúc panel bật.
- Không đặt `BoardReady += ...` trong mỗi lần `OnEnable` mà không unsubscribe; có thể tạo listener trùng.
- Nếu người chơi mở/đóng panel rồi reconnect, phải rebinding đúng NetworkObject/session.
- Hiển thị **match place** riêng với **global rank** và **persistence state**.
- Khi provider read lỗi, giữ match board đã xác thực; không reset Score về 0 trên màn hình.

## 17. Test hai đường ACK và mất phản hồi

### Mô phỏng mạng

Có thể dùng **Multiplayer Play Mode** để smoke test nhiều phiên, **Multiplayer Tools Network Simulator** khi package hỗ trợ để thêm latency/loss/packet delay và **fault injection ở gateway backend** để làm mất HTTP response **sau khi server đã commit**.

Chỉ bật packet loss ở NGO transport **không thay thế** việc làm mất ACK ở HTTP/backend: chúng là hai kết nối và hai failure modes khác nhau.

### Ma trận kiểm thử

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **N01** | 4 players kết thúc trận bình thường. | Server freeze một bảng điểm, mọi client thấy cùng Place/Score. |
| **N02** | Score bằng nhau giữa A/B. | Tie-break Kills/Deaths/ClientId áp đúng và ổn định. |
| **N03** | Client thử gọi hàm ghi score tùy ý. | Không có đường tin client; server tính điểm. |
| **N04** | Hai lần gọi ServerPublishFinalBoard. | Lần thứ hai bị từ chối; không nhân đôi bảng. |
| **N05** | Client join sau khi board đã công bố, object còn spawn. | OnNetworkSpawn nhận full state và UI hiển thị. |
| **N06** | UI bật sau khi đã có board. | TryCopyFinalBoard trả dữ liệu đúng không cần event mới. |
| **N07** | List chưa đủ RowCount khi header tới. | UI chờ, không hiện bảng nửa cũ/nửa mới. |
| **N08** | NGO packet loss/latency. | Reliable state hội tụ khi kết nối hoạt động, không tự lưu điểm trùng. |
| **N09** | Ledger nhận record lần đầu. | Accepted, đúng một unique key. |
| **N10** | Ledger commit rồi mất ACK. | Retry cùng key trả AlreadyAccepted, UniqueResults=1. |
| **N11** | Retry cùng key nhưng score khác. | Conflict, không ghi đè/nhân đôi. |
| **N12** | Không có mạng trước lần gửi đầu. | Pending bền trên server/outbox, không tuyên bố đã Synced. |
| **N13** | Backend 5xx/429 liên tiếp. | Backoff + Retry-After/budget, không flood service. |
| **N14** | Server crash sau ledger commit. | Backend trả receipt cũ sau restart (cần persistent DB, demo Dictionary không đáp ứng). |
| **N15** | Provider commit Total Score nhưng mất response. | Không replay cộng điểm vô điều kiện; có reconcile/idempotency policy. |
| **N16** | UGS Leaderboards chưa có score mới khi ledger Accepted. | UI phân biệt Accepted vs Synced; refresh không ghi lại. |
| **N17** | Client reconnect với ClientId mới. | AccountId/matchId lookup đúng; không lưu theo session ClientId. |
| **N18** | Host rời trận lúc đang gửi kết quả. | Recovery/forfeit policy rõ; không tuyên bố kết quả bền khi chưa persist. |
| **N19** | Hai accounts trùng display name. | Xếp hạng theo ID/state, không lấy tên làm khóa. |
| **N20** | Season reset khi còn outbox pending. | Dùng đúng season/version, không gửi nhầm bảng mùa mới. |
| **N21** | Build Android/PC + 100–200 ms RTT. | UI kết quả rõ, không đóng băng main thread vì retry/read. |
| **N22** | Reload menu 20 lần, bật/tắt result panel. | Không trùng listeners, không stale network object callback. |

**Ghi trung thực:** một số ca cần backend production-like, UGS environment hoặc hai thiết bị. Nếu chỉ chạy mã `LossyResultGatewayLab`, bạn chỉ chứng minh **N09–N11 trong bộ nhớ một tiến trình**, chưa đạt N14–N20.

## 18. Bài thực hành: Arena Duel, phản hồi bị mất ngay sau khi ghi

### Bối cảnh giả định (đủ dữ kiện)

Unity 6, NGO 2.13 client–server. Một trận `ArenaDuel` có:

- `seasonId="season_01"`.
- `matchId="9bd3a1ce6e784d4caf04e872a135672b"`, định dạng UUID N, do server tạo và giữ.
- 4 người A/B/C/D. Trong session họ có `ClientId=1,2,3,4`; backend account IDs là `account_A`...`account_D`.
- Stats server đã xác minh:

| Player | ClientId | Score | Kills | Deaths |
| --- | ---: | ---: | ---: | ---: |
| A | 1 | 1200 | 8 | 2 |
| B | 2 | 1200 | 7 | 1 |
| C | 3 | 950 | 6 | 3 |
| D | 4 | 400 | 2 | 5 |

- Luật xếp hạng trong trận: Score ↓, Kills ↓, Deaths ↑, ClientId ↑.
- `EndMatchBoardNet` chỉ được công bố **một lần** sau server tick cuối.
- Leaderboard `arena_season_01` trong UGS được cấu hình **Best Score** cho bài đọc an toàn; một phần nâng cao sẽ so rủi ro với `Total Score`.
- Match server tạo một bản ghi của A: `(season_01, matchId, account_A, 1200)`.
- Test injection **chỉ làm mất ACK lần đầu sau khi backend đã ghi**, rồi lần hai server retry cùng record/key.
- `LossyResultGatewayLab` là bộ nhớ giả lập, **không phải backend/UGS thật**.
- Target 60 FPS, ngân sách frame lý thuyết \(1000/60 \approx16{,}67\) ms; RTT thử 100–200 ms **là tình huống test**, không phải số đo.

### Nhiệm vụ

1. Thiết lập NetworkManager/NetworkObject, host hoặc dedicated server với 4 client instances.
2. Tạo `MatchBoardTypes.cs` và `EndMatchBoardNet.cs`, gắn `EndMatchBoardNet` trên NetworkObject do server sở hữu.
3. Trên server, tạo `List<MatchBoardRow>` từ thống kê game thật, không lấy `Score` qua request do client tự kê.
4. Gọi `ServerPublishFinalBoard(matchId, rows)` một lần; kiểm A/B bằng điểm nhưng A có nhiều kills hơn.
5. Mọi client mở màn kết quả, gọi `TryCopyFinalBoard`; ghi `MatchId`/Place/Score.
6. Client thứ năm vào muộn khi NetworkObject còn tồn tại; kiểm header/list full sync.
7. Chạy `LossyResultGatewayLab` ở mục 10 với `DropNextAcknowledgement=true`; giải thích outcome và UniqueResults.
8. Thử lại với **same key, score=9999** và kiểm trả Conflict.
9. Mô phỏng server retry khi không có mạng và backend có thể đã ghi: **không tạo matchId mới**.
10. Phân tích vì sao nếu dùng Leaderboards `Total Score`, submit 1200 hai lần có thể thành 2400.
11. Thiết kế unique index ở DB và outbox flow bằng bảng/phác thảo, chỉ ra điểm cần transaction.
12. Cho UI trạng thái Accepted nhưng global rank chưa cập nhật, kiểm label và nút “Kiểm tra lại” là **read-only**.
13. Ngắt mạng của client A, reconnect với một ClientId khác; mô tả cách backend resolve account_A.
14. Thử Multiplayer Tools Network Simulator (nếu có) với packet loss/latency và fault injection backend riêng.
15. Hoàn thành N01–N22 với PASS/FAIL/BLOCKED, lưu build, UGS env, snapshot revision, request key và thứ tự lỗi.

### Tự đối chiếu kết quả

- Xếp hạng trong trận: **A hạng 1**, **B hạng 2**, **C hạng 3**, **D hạng 4** vì điểm bằng nhau 1200 nhưng A có 8 kills so với 7 của B.
- Retry mất ACK: attempt 1 **ghi thành công** rồi timeout, attempt 2 trả **AlreadyAccepted**; `UniqueResults=1`.
- Thử cùng key/khác score: **Conflict**, không tự phát 9999 hay cộng 1200 lần nữa.
- Bảng NGO là trạng thái **trong session**; global leaderboard cần backend/UGS và có thể hiển thị trễ.
- Khi client reconnect có ClientId khác, **accountId** mới là một phần khóa backend.
- Với `Total Score`, retry API không an toàn có nguy cơ **2400 thay vì 1200**; Best Score cùng 1200 giảm rủi ro cộng trùng nhưng không chứng minh quyền tác giả score.
- `Reliable` là bảo đảm truyền trong phạm vi NGO, không phải bằng chứng ledger/Leaderboards đã ghi.
- `Dictionary` của lab mất dữ liệu khi restart; để giải N14 phải có persistent DB/outbox.
- Trước khi tuyên bố pass trên Android/PC phải có Player build và capture thật, không dùng con số giả định 16,67 ms làm benchmark.

## 19. Checklist trước khi phát hành

- [ ] Đã tách match result board khỏi season/global leaderboard và business receipt.
- [ ] Server có authoritative match end tick, frozen stats và unique matchId.
- [ ] Không có RPC nhận điểm/thành tích client tự kê rồi ghi thẳng lên leaderboard.
- [ ] Tách SessionClientId khỏi authenticated AccountId, cả khi reconnect.
- [ ] `NetworkList`/`NetworkVariable` có read/write permissions và lifecycle hợp lệ.
- [ ] UI late join đọc snapshot, không chỉ chờ one-shot RPC.
- [ ] UI có phân biệt Pending, Accepted, Syncing, Synced, Conflict.
- [ ] Khóa `(seasonId,matchId,accountId)` ổn định; duplicate same payload trả cùng receipt.
- [ ] DB có atomic unique insert/transaction; conflict được phân loại và audit.
- [ ] Ledger và outbox ghi cùng transaction; worker có retry/backoff/jitter và monitor.
- [ ] Provider side effect có idempotency/reconciliation cụ thể, đặc biệt với Total Score.
- [ ] Không coi HTTP timeout đồng nghĩa request chưa hề thành công.
- [ ] Client “Thử lại” chỉ hỏi trạng thái; không tự submit/nhân score.
- [ ] Đã cấu hình Access Control/Cloud Code hoặc trusted backend để hạn chế client writes.
- [ ] Không truyền service tokens/admin credentials trong Unity Player.
- [ ] Có policy season reset, replay cũ, host disconnect và server crash recovery.
- [ ] Đã thử NGO loss, backend ACK loss **riêng**, HTTP 429/5xx và delayed ranking.
- [ ] Dữ liệu telemetry không chứa token/PII; có matchId hash/revision và status.
- [ ] Đã kiểm hiệu năng/GC/băng thông, UI localization và accessibility ở màn kết quả.
- [ ] Không gọi code mô phỏng Dictionary là hệ thống persistent chính thức.

## 20. Kết luận và tài liệu tham khảo

**Bảng xếp hạng cuối trận và điểm trên dịch vụ là hai tầng khác nhau.** NGO giúp phân phối một **snapshot đã chốt bởi server** để người chơi thấy kết quả giống nhau, kể cả người vào muộn khi session còn tồn tại. Việc lưu bền cần **matchId/accountId/seasonId**, ledger có **unique key và giao dịch nguyên tử**, outbox và quy trình truy vấn/retry. Khi response bị mất sau commit, **gửi lại cùng request** phải trả receipt cũ thay vì tạo score mới. Với UGS Leaderboards, đặc biệt policy **Total Score**, cần kiểm khả năng idempotency của side effect; đừng nhầm một lần retry HTTP với một điểm cộng mới.

**Tài liệu Unity chính thức:**

1. [NGO 2.13 — RPC](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/advanced-topics/message-system/rpc.html): `SendTo`, `InvokePermission`, reliable delivery và sender identity.
2. [NGO 2.13 — NetworkVariables](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/basics/networkvariable.html): snapshot, late join và permissions.
3. [NGO 2.13 — NetworkList](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkList-1.html): unmanaged list synchronization và lifecycle.
4. [NGO 2.13 — NetworkBehaviour](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/api/Unity.Netcode.NetworkBehaviour.html): OnNetworkSpawn/Despawn/Destroy và authority.
5. [NGO 2.13 — Ways to synchronize states and events](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects%402.13/manual/advanced-topics/ways-to-synchronize.html): chọn RPC hay NetworkVariable.
6. [UGS Leaderboards](https://docs.unity.com/en-us/leaderboards): overview, SDK/REST, Cloud Code.
7. [UGS Leaderboards — Features](https://docs.unity.com/en-us/leaderboards/features): Best/Latest/Total, reset và metadata.
8. [UGS Leaderboards — Add a score](https://docs.unity.com/en-us/leaderboards/tutorials/unity-sdk/add-new-score): `AddPlayerScoreAsync` và metadata.
9. [UGS Leaderboards — Get scores](https://docs.unity.com/en-us/leaderboards/tutorials/unity-sdk/get-score): `GetScoresAsync` và pagination.
10. [UGS Leaderboards — SDK setup](https://docs.unity.com/en-us/leaderboards/get-started): package, Auth và UGS Project ID.
11. [UGS Leaderboards — Admin API](https://docs.unity.com/en-us/oas-leaderboards-admin/1.0.0): `updateType` keepBest/keepLatest/aggregate.
12. [UGS Cloud Code — Server authority](https://docs.unity.com/en-us/cloud-code/3.2/server-authority): authoritative validation và bảo vệ scores.
13. [Leaderboards Building Block — Access Control](https://docs.unity.com/en-us/engine/6000.3/manual/building-blocks/liveops/leaderboard): ví dụ hạn chế ghi trực tiếp từ client.

> **Phạm vi:** mã minh họa Unity 6, NGO 2.13 và UGS Leaderboards SDK hiện hành. `EndMatchBoardNet` xử lý **snapshot trong network session**; `LossyResultGatewayLab` chỉ mô phỏng dedupe/ACK loss trong bộ nhớ; backend DB/outbox/Cloud Code thực phải được xây và kiểm riêng. Chưa compile Unity, deploy UGS, chạy server hoặc thử Player ở bước viết bài. Dữ liệu trận, request ID, thời gian backoff và frame budget đều được khai báo là ví dụ học tập; Content QA chuyên môn thuộc STEP 6.
