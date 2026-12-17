# Xử lý hai yêu cầu nhặt cùng vật phẩm và xác nhận máy chủ chỉ ghi điểm cho một người

Trong một trận co-op Unity, hai người chơi A và B cùng chạy tới viên tinh thể trị giá **10 điểm**. Cả hai máy thấy viên tinh thể còn trên màn hình và đều gửi yêu cầu nhặt trong khoảng vài mili giây. Nếu mỗi client tự tắt vật phẩm và cộng điểm ngay, hai người có thể đều nhận 10 điểm. Nếu máy chủ nhận hai RPC mà không kiểm tra trạng thái sau khi xử lý RPC đầu, lỗi vẫn xảy ra dù đã dùng Netcode.

Bài thuộc chương **Phiên chơi với Netcode** của module **GAME_UNITY**: phát triển/phát hành game Unity, tổ chức scene, GameObject và prefab, viết hành vi bằng C#/MonoBehaviour, sử dụng vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ xây một luật duy nhất: **máy chủ quyết định người thắng, đánh dấu vật phẩm đã được nhận và cộng điểm đúng một lần**; mọi client chỉ hiển thị kết quả đã xác nhận.

> **Phạm vi kỹ thuật:** Bài dùng nguyên tắc server-authoritative và minh họa cách kết nối với **Unity Netcode for GameObjects (NGO) 2.x**, đặc biệt dạng RPC mới `[Rpc(SendTo.Server)]`. API/version có thể khác nếu dùng NGO 1.x, Mirror, FishNet hay kiến trúc distributed authority. Các ví dụ là mẫu thực hành cần tích hợp với Player prefab, spawn logic và server movement của project; chưa thay thế QA hoặc kiểm thử build thật.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích **race condition giữa hai yêu cầu nhặt cùng một vật phẩm**.
2. Phân biệt **hiển thị dự đoán trên client** và **kết quả chính thức trên server**.
3. Định nghĩa các bất biến: vật phẩm có **tối đa một người nhận**, điểm chỉ tăng khi claim thành công.
4. Đọc đúng `SenderClientId` từ RPC thay vì tin một `playerId` do client tự gửi.
5. Thiết kế trạng thái vật phẩm `Available → Claimed` và ID duy nhất theo từng lần spawn.
6. Xử lý hai yêu cầu trong cùng tick bằng **một bước kiểm tra-và-ghi trạng thái không bị xen ngang**.
7. Phân biệt **trùng RPC**, **request retry**, **vật phẩm đã despawn** và **nhặt item khác**.
8. Cập nhật điểm bằng trạng thái server-owned rồi đồng bộ cho client/late join.
9. Viết C# arbiter độc lập transport, NGO adapter và NUnit tests cho các thứ tự đến.
10. Thiết kế phép thử hai Player builds có RTT/loss, log bằng chứng và tiêu chí nghiệm thu.

## 2. Đề bài và điều kiện thành công

Giả sử trận đang hoạt động, có hai client:

| Đối tượng | Dữ kiện |
| --- | --- |
| **A** | `clientId = 11`; điểm ban đầu 0 |
| **B** | `clientId = 22`; điểm ban đầu 0 |
| **Vật phẩm** | `itemInstanceId = 501`; vị trí world `(0, 0, 0)` |
| **Giá trị** | 10 điểm |
| **Bán kính nhặt** | 2 world units, do server kiểm tra |
| **Vị trí đã xác minh của A** | `(0.6, 0, 0)` |
| **Vị trí đã xác minh của B** | `(-0.8, 0, 0)` |
| **Gửi yêu cầu** | A và B cùng yêu cầu `item 501` |
| **Luật chọn người thắng của demo** | Yêu cầu **hợp lệ được server xử lý trước** thắng |

Các dữ kiện này chỉ phục vụ **bài thực hành**, không phải benchmark độ trễ hay mẫu thiết kế bắt buộc của mọi game.

### Bất biến cần giữ

\[
\mathrm{claimedCount}(item_{501}) \leq 1
\]

\[
\Delta score_A + \Delta score_B \leq 10
\]

Khi **ít nhất một yêu cầu hợp lệ được xử lý**, tổng điểm tăng phải là **đúng 10** và **chỉ một người** được tăng. Nếu cả hai đều không hợp lệ (ở ngoài tầm nhặt, không có quyền chơi hoặc item đã hết hiệu lực), tổng điểm tăng **0**.

**Không ràng buộc A luôn thắng.** Kết quả tùy thứ tự server thực sự xử lý các yêu cầu hợp lệ. Hai RPC phát sinh “cùng lúc” ở client không bảo đảm đến server cùng thời điểm hay theo thứ tự người chơi nhìn thấy.

## 3. Vì sao kiểm tra trên client tạo race condition?

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server
    participant B as Client B
    A->>A: Local trigger thấy item 501
    B->>B: Local trigger thấy item 501
    A->>S: RequestPickup(501, attempt 71)
    B->>S: RequestPickup(501, attempt 39)
    S->>S: Kiểm tra Available, nhận A
    S->>S: Ghi ClaimedBy=A và ScoreA+=10
    S-->>A: Accepted, score A=10
    S-->>B: ItemConsumed / score state
    S->>S: Xử lý yêu cầu B: AlreadyClaimed
    S-->>B: Rejected, winner=A
~~~

Tại thời điểm B bấm nhặt, **bản sao scene ở B có thể vẫn hiển thị item** vì thông điệp server chưa đến. Điều này bình thường trong mạng có độ trễ. Quyền hiển thị không phải bằng chứng về quyền sở hữu.

### Ba thiết kế sai

~~~csharp
// SAI 1: client tự cộng điểm.
if (localTriggerHasItem)
{
    playerScore += 10;
    Destroy(itemObject);
}
~~~

~~~csharp
// SAI 2: Server đọc "Available" rồi chờ async.
if (item.IsAvailable)
{
    await SomeDatabaseCallAsync();
    item.IsAvailable = false; // RPC khác có thể đã chen vào.
    AwardPoints();
}
~~~

~~~csharp
// SAI 3: mỗi RPC luôn cộng điểm, chỉ kiểm tra null.
if (itemObject != null)
{
    ScoreOf(sender) += itemValue;
    Destroy(itemObject); // Destroy không phải khóa giao dịch.
}
~~~

**Trong trường hợp thứ hai**, chèn `await` vào giữa kiểm tra và đánh dấu tạo khả năng hai handlers đều nhìn thấy `Available`. Trong trường hợp thứ ba, `Destroy()` là thao tác lifecycle Unity, **không bảo đảm một giao dịch đã được khóa** trước khi RPC tiếp theo chạy.

## 4. State machine và điểm chốt duy nhất

Một vật phẩm runtime có ID theo lần spawn, điểm và trạng thái do server sở hữu.

~~~mermaid
stateDiagram-v2
    [*] --> Available: Server spawn
    Available --> Claimed: Một request hợp lệ thắng
    Available --> Expired: Match/scene kết thúc
    Claimed --> [*]: Server despawn + lưu claim record
    Expired --> [*]: Server cleanup
~~~

| Trạng thái | Có nhận yêu cầu mới không? | Có cộng điểm không? |
| --- | --- | --- |
| **Available** | Có, nếu player hợp lệ | **Một lần duy nhất** khi chuyển sang Claimed |
| **Claimed** | Không, trả AlreadyClaimed | Không |
| **Expired** | Không, trả Invalid/Expired | Không |

**Định nghĩa “giao dịch” ở đây:** trên **server main thread**, xử lý trọn một request không có `await` hoặc nhường quyền giữa *kiểm tra trạng thái → đánh dấu Claimed → cập nhật score*. Vì chỉ một luồng xử lý state này, request kế tiếp nhìn thấy `Claimed`. Nếu dự án xử lý bằng nhiều threads hoặc có database/backend, phải dùng **khóa/atomic conditional update/transaction** ở hệ lưu trữ thực; không thể lấy giả định main thread để áp cho mọi backend.

### Ưu tiên khi cập nhật

1. Kiểm tra request có nguồn hợp lệ (connection/session).
2. Tìm player state từ server, không từ dữ liệu tùy ý do client khai.
3. Kiểm tra item ID tồn tại trong **match hiện tại**.
4. Kiểm tra item còn `Available`.
5. Kiểm tra player đủ điều kiện: đang sống, đúng scene/match, trong tầm, không cooldown.
6. Kiểm tra phép cộng điểm không tràn/ngược luật.
7. **Commit**: chuyển vật phẩm thành Claimed + ghi score trong cùng bước.
8. Phát ack và replication; despawn object hiển thị nếu policy yêu cầu.

## 5. ID vật phẩm và idempotency khác nhau

| ID | Dùng để làm gì? | Khi nào đổi? |
| --- | --- | --- |
| **itemInstanceId** | Định danh **một lần spawn** của item | Mỗi instance mới, kể cả khi prefab tái sử dụng |
| **requestId** | Định danh **một lần thử nhặt** của client | Mỗi lần thử mới; retry giữ cùng ID |
| **connection clientId** | Định danh người gửi trong **phiên kết nối** | Có thể đổi khi reconnect |
| **player account/profile ID** | Định danh tiến trình dài hạn khi game có auth | Theo cơ chế tài khoản, không suy từ nickname |
| **matchId/epoch** | Tách ID giữa các trận/round | Mỗi trận khi service tạo mới |

Đối với NGO, `NetworkObjectId` có thể nhận diện một spawned NetworkObject trong phiên mạng, nhưng không nên dùng **đơn độc làm khóa lưu xuyên trận/vào save backend**. Server cần bảo đảm ID không bị tái sử dụng gây nhầm phiên; với hệ lưu lâu dài, phối hợp `matchId + itemSpawnId`.

### Retry phải giữ request ID

A gửi `requestId = 71`, server xử lý thành công nhưng response mất. A gửi lại **71**, không tạo 72; server có thể trả lại kết quả cũ, không cộng thêm.

Nếu A nhấn nhặt **một item khác**, đó là một attempt mới với ID mới. Nếu người chơi đã bị từ chối vì ngoài tầm nhưng di chuyển lại gần và thử lại, **cần request ID mới** vì trạng thái attempt đã thay đổi.

**Idempotency trong client queue không thay thế quyền sở hữu trên server.** Ngay cả khi A cố tình gửi hàng trăm ID khác nhau cho item 501, server vẫn phải ngăn item được nhận lần thứ hai.

## 6. C# lõi xử lý phía server, không phụ thuộc SDK Netcode

Để kiểm tra tranh chấp dễ dàng, đưa luật nhặt vào một **class C# thuần dùng `Vector3` của Unity**, không trộn `NetworkBehaviour`, UI hoặc Instantiate. Class có hai bảng server-owned: player state và item state. Không có tham số “client báo điểm được cộng”.

### PickupAuthority.cs

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public enum PickupStatus : byte
{
    Granted = 0,
    AlreadyClaimed = 1,
    UnknownItem = 2,
    UnknownPlayer = 3,
    TooFar = 4,
    InvalidRequest = 5,
    ScoreOverflow = 6
}

public readonly struct PickupResult
{
    public readonly PickupStatus Status;
    public readonly ulong WinnerClientId;
    public readonly int ScoreAfter;

    public bool Granted => Status == PickupStatus.Granted;

    public PickupResult(
        PickupStatus status, ulong winnerClientId, int scoreAfter)
    {
        Status = status;
        WinnerClientId = winnerClientId;
        ScoreAfter = scoreAfter;
    }
}

public sealed class PickupAuthority
{
    private sealed class PlayerState
    {
        public Vector3 ServerPosition;
        public int Score;
    }

    private sealed class ItemState
    {
        public Vector3 Position;
        public int Points;
        public bool Claimed;
        public ulong WinnerClientId;
    }

    private readonly struct RequestKey : IEquatable<RequestKey>
    {
        private readonly ulong clientId;
        private readonly ulong requestId;

        public RequestKey(ulong clientId, ulong requestId)
        {
            this.clientId = clientId;
            this.requestId = requestId;
        }

        public bool Equals(RequestKey other) =>
            clientId == other.clientId &&
            requestId == other.requestId;

        public override bool Equals(object obj) =>
            obj is RequestKey other && Equals(other);

        public override int GetHashCode()
        {
            unchecked
            {
                return (clientId.GetHashCode() * 397) ^
                    requestId.GetHashCode();
            }
        }
    }

    private sealed class CachedAttempt
    {
        public ulong ItemId;
        public PickupResult Result;
    }

    private readonly Dictionary<ulong, PlayerState> players =
        new Dictionary<ulong, PlayerState>();

    private readonly Dictionary<ulong, ItemState> items =
        new Dictionary<ulong, ItemState>();

    // Ví dụ giữ cache đến hết trận, không lưu lâu dài.
    private readonly Dictionary<RequestKey, CachedAttempt> attempts =
        new Dictionary<RequestKey, CachedAttempt>();

    private readonly float maxDistanceSquared;

    public PickupAuthority(float maxPickupDistance)
    {
        if (maxPickupDistance <= 0f ||
            float.IsNaN(maxPickupDistance) ||
            float.IsInfinity(maxPickupDistance))
            throw new ArgumentOutOfRangeException(
                nameof(maxPickupDistance));

        maxDistanceSquared =
            maxPickupDistance * maxPickupDistance;
    }

    // Chỉ server movement system gọi với vị trí đã xác minh.
    // Upsert không reset Score khi player di chuyển.
    public void UpsertPlayer(
        ulong clientId, Vector3 authoritativePosition)
    {
        if (!players.TryGetValue(
            clientId, out PlayerState player))
        {
            player = new PlayerState();
            players.Add(clientId, player);
        }

        player.ServerPosition = authoritativePosition;
    }

    // Gọi đúng một lần cho mỗi item runtime đã spawn.
    public void RegisterItem(
        ulong itemInstanceId, Vector3 position, int points)
    {
        if (points <= 0 ||
            items.ContainsKey(itemInstanceId))
            throw new InvalidOperationException(
                "Item points/instanceId không hợp lệ.");

        items.Add(itemInstanceId, new ItemState
        {
            Position = position,
            Points = points,
            Claimed = false
        });
    }

    public PickupResult TryPickup(
        ulong senderClientId, ulong requestId, ulong itemId)
    {
        if (requestId == 0UL)
            return new PickupResult(
                PickupStatus.InvalidRequest, 0, 0);

        var requestKey = new RequestKey(
            senderClientId, requestId);

        if (attempts.TryGetValue(
            requestKey, out CachedAttempt previous))
        {
            // Không cho reuse cùng ID request cho item khác.
            return previous.ItemId == itemId
                ? previous.Result
                : new PickupResult(
                    PickupStatus.InvalidRequest, 0, 0);
        }

        PickupResult result =
            DecideAndCommit(senderClientId, itemId);

        attempts[requestKey] = new CachedAttempt
        {
            ItemId = itemId,
            Result = result
        };

        return result;
    }

    private PickupResult DecideAndCommit(
        ulong senderClientId, ulong itemId)
    {
        if (!players.TryGetValue(
            senderClientId, out PlayerState player))
            return new PickupResult(
                PickupStatus.UnknownPlayer, 0, 0);

        if (!items.TryGetValue(
            itemId, out ItemState item))
            return new PickupResult(
                PickupStatus.UnknownItem,
                0, player.Score);

        if (item.Claimed)
            return new PickupResult(
                PickupStatus.AlreadyClaimed,
                item.WinnerClientId, player.Score);

        Vector3 delta =
            player.ServerPosition - item.Position;

        if (delta.sqrMagnitude > maxDistanceSquared)
            return new PickupResult(
                PickupStatus.TooFar, 0, player.Score);

        // Tính trước, không mutate nếu overflow.
        int nextScore;

        try
        {
            nextScore = checked(player.Score + item.Points);
        }
        catch (OverflowException)
        {
            return new PickupResult(
                PickupStatus.ScoreOverflow, 0, player.Score);
        }

        // COMMIT trên MỘT luồng server, không await ở giữa.
        item.Claimed = true;
        item.WinnerClientId = senderClientId;
        player.Score = nextScore;

        return new PickupResult(
            PickupStatus.Granted, senderClientId, nextScore);
    }

    public int GetScore(ulong clientId)
    {
        return players.TryGetValue(
            clientId, out PlayerState player)
                ? player.Score : 0;
    }

    public bool IsClaimed(ulong itemId)
    {
        return items.TryGetValue(
            itemId, out ItemState item) && item.Claimed;
    }
}
~~~

### Hiểu đúng phạm vi class

- `TryPickup` **không có tham số points hoặc player position từ client**. Server chỉ dùng item đã đăng ký và vị trí authoritative mà server cập nhật.
- Không có `await` từ lúc kiểm tra `Claimed` tới lúc cộng điểm. Dùng **một owner server thread**; nếu code được gọi từ nhiều threads, phải serialize requests vào server loop hoặc đồng bộ access phù hợp.
- Hai client nhận `Granted` chỉ có thể xảy ra nếu caller **tạo hai instance PickupAuthority cho cùng match/item**, hoặc cập nhật score ở đường khác bỏ qua authority. Vì vậy cần **một authoritative session owner**.
- Lúc retry request cũ, `TryPickup` trả lại result đã cache. Nếu client gửi ID đã dùng cho item khác, nhận `InvalidRequest`.
- Cache và bảng items hiện được giữ **tới hết trận**, cần giới hạn kích thước, rate limit và dọn đúng lúc trong sản phẩm. Không dùng bộ nhớ tăng vô hạn để giải quyết replay.
- Để giữ score qua reconnect, cần ánh xạ `connectionClientId → authenticated player ID` và quy tắc khôi phục. Trong demo, client ID chỉ có ý nghĩa **trong cùng session**.
- Ví dụ chưa xử lý sức khỏe nhân vật, line-of-sight, inventory capacity, cooldown và item despawn timeout; bổ sung các điều kiện đó **trước commit**.
- Nếu hệ thống lưu điểm trong database, cập nhật claim và ledger bằng **transaction/unique constraint/conditional write** phù hợp thay vì chỉ dùng biến in-memory.

## 7. NUnit: kiểm tra đúng hai yêu cầu cạnh tranh

Dùng Unity Test Framework **EditMode test assembly**. Test core logic không cần mở network; nó cho phép đảo thứ tự request để chứng minh **thứ tự server xử lý** chứ không phải máy nào tên A.

### PickupAuthorityTests.cs

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class PickupAuthorityTests
{
    private static PickupAuthority CreateMatch()
    {
        var authority = new PickupAuthority(2f);

        authority.UpsertPlayer(
            11UL, new Vector3(0.6f, 0f, 0f));
        authority.UpsertPlayer(
            22UL, new Vector3(-0.8f, 0f, 0f));

        authority.RegisterItem(501UL, Vector3.zero, 10);
        return authority;
    }

    [Test]
    public void AThenB_AOnlyGetsTenPoints()
    {
        PickupAuthority server = CreateMatch();

        PickupResult a =
            server.TryPickup(11UL, 71UL, 501UL);
        PickupResult b =
            server.TryPickup(22UL, 39UL, 501UL);

        Assert.AreEqual(PickupStatus.Granted, a.Status);
        Assert.AreEqual(
            PickupStatus.AlreadyClaimed, b.Status);
        Assert.AreEqual(11UL, b.WinnerClientId);
        Assert.AreEqual(10, server.GetScore(11UL));
        Assert.AreEqual(0, server.GetScore(22UL));
        Assert.IsTrue(server.IsClaimed(501UL));
    }

    [Test]
    public void BThenA_BOnlyGetsTenPoints()
    {
        PickupAuthority server = CreateMatch();

        PickupResult b =
            server.TryPickup(22UL, 39UL, 501UL);
        PickupResult a =
            server.TryPickup(11UL, 71UL, 501UL);

        Assert.AreEqual(PickupStatus.Granted, b.Status);
        Assert.AreEqual(
            PickupStatus.AlreadyClaimed, a.Status);
        Assert.AreEqual(22UL, a.WinnerClientId);
        Assert.AreEqual(0, server.GetScore(11UL));
        Assert.AreEqual(10, server.GetScore(22UL));
    }

    [Test]
    public void RetryingSameAttempt_DoesNotAwardTwice()
    {
        PickupAuthority server = CreateMatch();

        PickupResult first =
            server.TryPickup(11UL, 71UL, 501UL);
        PickupResult repeated =
            server.TryPickup(11UL, 71UL, 501UL);

        Assert.AreEqual(PickupStatus.Granted, first.Status);
        Assert.AreEqual(PickupStatus.Granted, repeated.Status);
        Assert.AreEqual(10, server.GetScore(11UL));
    }

    [Test]
    public void NewAttemptOnClaimedItem_DoesNotAwardTwice()
    {
        PickupAuthority server = CreateMatch();

        server.TryPickup(11UL, 71UL, 501UL);
        PickupResult later =
            server.TryPickup(11UL, 72UL, 501UL);

        Assert.AreEqual(
            PickupStatus.AlreadyClaimed, later.Status);
        Assert.AreEqual(10, server.GetScore(11UL));
    }

    [Test]
    public void TooFar_MustNotClaimOrAward()
    {
        PickupAuthority server = CreateMatch();

        server.UpsertPlayer(
            11UL, new Vector3(8f, 0f, 0f));

        PickupResult result =
            server.TryPickup(11UL, 71UL, 501UL);

        Assert.AreEqual(PickupStatus.TooFar, result.Status);
        Assert.IsFalse(server.IsClaimed(501UL));
        Assert.AreEqual(0, server.GetScore(11UL));
    }

    [Test]
    public void ReusingRequestIdForDifferentItem_IsRejected()
    {
        PickupAuthority server = CreateMatch();

        server.RegisterItem(
            502UL, new Vector3(0f, 0f, 1f), 5);

        server.TryPickup(11UL, 71UL, 501UL);

        PickupResult reuse =
            server.TryPickup(11UL, 71UL, 502UL);

        Assert.AreEqual(
            PickupStatus.InvalidRequest, reuse.Status);
        Assert.AreEqual(10, server.GetScore(11UL));
        Assert.IsFalse(server.IsClaimed(502UL));
    }
}
~~~

**Bộ test chứng minh bất biến của `PickupAuthority`**, chưa chứng minh NGO RPC, spawning, network object visibility hoặc Player build hoạt động. Những điều đó cần **PlayMode/multiple Player integration tests** ở cuối bài.

## 8. NGO 2.x: server nhận yêu cầu và đọc danh tính người gửi

Trong Netcode for GameObjects 2.x, dạng RPC mới dùng `[Rpc(SendTo.Server)]`. Tham số `RpcParams.Receive.SenderClientId` do **netcode cung cấp ở phía nhận**, là cơ sở tốt hơn một `clientId` mà người chơi tự nhét vào payload. Với **server-owned NetworkObject** dùng chung cho cả phiên, cho phép mọi client hợp lệ gọi RPC rồi **xác thực gameplay bên trong**.

### PlayerScoreNet.cs

~~~csharp
using Unity.Netcode;

public sealed class PlayerScoreNet : NetworkBehaviour
{
    public readonly NetworkVariable<int> Score =
        new NetworkVariable<int>(
            0,
            NetworkVariableReadPermission.Everyone,
            NetworkVariableWritePermission.Server);

    public void SetFromServer(int value)
    {
        if (!IsServer)
            return;

        Score.Value = value;
    }
}
~~~

`NetworkVariable` của `PlayerScoreNet` có quyền ghi **Server**, client chỉ đọc và cập nhật HUD từ state đã được replicated. Đây là ví dụ **score thuộc một PlayerObject còn spawned**; nếu player disconnect và PlayerObject bị despawn, cần **bảng điểm authoritative theo session/player identity** để giữ qua reconnect hoặc phục vụ late join.

### NetworkPickupItem.cs

~~~csharp
using Unity.Netcode;
using UnityEngine;

public sealed class NetworkPickupItem : NetworkBehaviour
{
    [SerializeField, Min(1)]
    private int pointValue = 10;

    public int PointValue => pointValue;

    // Chỉ server có quyền thực sự thu hồi item.
    public void ConsumeOnServer()
    {
        if (!IsServer || !IsSpawned)
            return;

        NetworkObject.Despawn(true);
    }
}
~~~

Mã này **không tự tạo state của server**: server spawner phải instantiate prefab, gọi `NetworkObject.Spawn()` và **đăng ký** item vào authority. Dù client có animation ẩn item tạm thời, `Despawn` thật vẫn do server quyết định.

### PickupSessionBridge.cs

~~~csharp
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

public sealed class PickupSessionBridge : NetworkBehaviour
{
    [SerializeField, Min(0.1f)]
    private float pickupRadius = 2f;

    private PickupAuthority authority;

    private readonly Dictionary<ulong, NetworkPickupItem> itemViews =
        new Dictionary<ulong, NetworkPickupItem>();

    public override void OnNetworkSpawn()
    {
        if (IsServer)
            authority = new PickupAuthority(pickupRadius);
    }

    public override void OnNetworkDespawn()
    {
        itemViews.Clear();
        authority = null;
    }

    // Chỉ gọi trên server sau khi item.NetworkObject.Spawn().
    public void RegisterSpawnedItem(NetworkPickupItem item)
    {
        if (!IsServer || authority == null ||
            item == null || !item.IsSpawned)
            return;

        authority.RegisterItem(
            item.NetworkObjectId,
            item.transform.position,
            item.PointValue);

        itemViews.Add(item.NetworkObjectId, item);
    }

    // Chỉ hệ movement authoritative trên server được gọi.
    public void SetValidatedPlayerPosition(
        ulong clientId, Vector3 verifiedPosition)
    {
        if (IsServer && authority != null)
            authority.UpsertPlayer(clientId, verifiedPosition);
    }

    // Hàm gọi từ input/interact ở local client.
    public void TryPickupLocally(
        ulong itemNetworkObjectId, ulong requestId)
    {
        if (!IsClient || !IsSpawned)
            return;

        RequestPickupRpc(itemNetworkObjectId, requestId);
    }

    [Rpc(
        SendTo.Server,
        InvokePermission = RpcInvokePermission.Everyone)]
    private void RequestPickupRpc(
        ulong itemId, ulong requestId,
        RpcParams rpcParams = default)
    {
        if (!IsServer || authority == null)
            return;

        ulong sender = rpcParams.Receive.SenderClientId;

        // Check kết nối và PlayerObject trước khi commit.
        if (!NetworkManager.ConnectedClients.TryGetValue(
            sender, out NetworkClient networkClient) ||
            networkClient.PlayerObject == null ||
            !networkClient.PlayerObject.TryGetComponent(
                out PlayerScoreNet playerScore))
        {
            return; // Production nên trả lỗi rõ.
        }

        PickupResult result =
            authority.TryPickup(sender, requestId, itemId);

        if (result.Granted)
        {
            // Chỉ đường Granted được cập nhật điểm/nhặt thật.
            playerScore.SetFromServer(result.ScoreAfter);

            if (itemViews.TryGetValue(
                itemId, out NetworkPickupItem item))
            {
                item.ConsumeOnServer();
                itemViews.Remove(itemId);
            }
        }

        // Gửi kết quả cho riêng người yêu cầu.
        PickupReplyRpc(
            itemId, requestId,
            (byte)result.Status,
            result.WinnerClientId,
            result.ScoreAfter,
            RpcTarget.Single(sender, RpcTargetUse.Temp));
    }

    [Rpc(
        SendTo.SpecifiedInParams,
        InvokePermission = RpcInvokePermission.Server)]
    private void PickupReplyRpc(
        ulong itemId,
        ulong requestId,
        byte status,
        ulong winnerClientId,
        int scoreAfter,
        RpcParams rpcParams = default)
    {
        // Thay Debug.Log bằng việc điều khiển pending UI/FX.
        Debug.Log(
            $"item={itemId} attempt={requestId} " +
            $"status={(PickupStatus)status} " +
            $"winner={winnerClientId} score={scoreAfter}");
    }
}
~~~

### Ghép vào scene (phải thực hiện)

1. Tạo một `PickupSessionBridge` nằm trên **NetworkObject còn spawned suốt trận**, được mọi client nhìn thấy; chỉ **một bridge/authority** được phép xử lý item ID của trận.
2. Đăng ký Player prefab có `NetworkObject` + `PlayerScoreNet`. Khi player kết nối/spawn, movement system phía server gọi `SetValidatedPlayerPosition(clientId, verifiedPosition)` theo tick hoặc khi vị trí thay đổi đáng kể.
3. Server spawner tạo prefab `NetworkPickupItem`, gọi `NetworkObject.Spawn()` **trước khi** `RegisterSpawnedItem(item)`. Khi đó `NetworkObjectId` hợp lệ cho round hiện tại.
4. Khi local player bấm Interact với item đang trong tầm theo UI, gọi `TryPickupLocally(itemId, requestId)`. Không truyền `points` hoặc `winnerClientId` từ client.
5. Máy chủ trả `PickupReplyRpc` trên **bridge sống lâu**, không gửi reply trên item đã Despawn.
6. Gắn HUD điểm vào `PlayerScoreNet.Score.OnValueChanged` hoặc đọc snapshot khi spawn; client không tự tăng điểm vì local trigger.
7. Test cả **dedicated server** và **host**: với host, RPC có thể thực thi cục bộ ngay trên server process. Logic không được dựa vào một frame delay giả định.

**Cảnh báo tích hợp:** ví dụ chỉ quản lý một match đang chạy. Nếu server spawns item nhưng chưa register hoặc movement system chưa cập nhật player position, `UnknownItem/UnknownPlayer` là kết quả hợp lệ. Cần khởi tạo đúng thứ tự. Nếu item di chuyển, authority phải cập nhật **vị trí item authoritative**, không giữ mãi spawn position. Trong sản phẩm, tích hợp movement/interest management/session identity, kiểm soát RPC rate và gửi phản hồi lỗi rõ thay vì im lặng ở precheck.

## 9. Vì sao cần cập nhật trạng thái trước khi Despawn?

Hãy so hai luồng:

~~~text
SAI:
Request A → Destroy gameObject
Request B → vẫn xử lý scoring dựa vào object/trigger còn trong queue
Server → cộng điểm lần hai trước khi object thật sự dọn

ĐÚNG:
Request A → item.Claimed=true → ScoreA += 10 (một transaction)
          → replication ScoreA=10 → Despawn item
Request B → authority thấy Claimed → không cộng điểm
~~~

`NetworkObject.Despawn` là cách **đồng bộ việc object không còn hiện diện** tới clients, nhưng điểm chốt nghiệp vụ là **state Claimed của authority**, không phải việc object có bị hủy ngay trong memory hay không.

**Không xóa record claim quá sớm.** Khi đã despawn item, một request cũ đến muộn phải không thể tạo lại quyền nhận. Trong demo, `PickupAuthority` còn giữ `ItemState.Claimed` đến hết trận; ở production, có thể dùng tombstone/consumed set được giới hạn theo match và chính sách cleanup rõ ràng.

### Đồng bộ điểm cho nhiều người và người vào muộn

- `Score` là server-written `NetworkVariable`, client không thể tự tăng điểm qua client write permission.
- Người chơi vào muộn nhận **giá trị state hiện tại** của những NetworkObjects đang spawned và được quan sát, không chỉ dựa vào RPC “đã nhận item” trước đó.
- Nếu người nhận đã disconnect, PlayerObject bị despawn và game muốn giữ bảng điểm, **session scoreboard riêng** cần lưu điểm theo player identity; NetworkVariable trên PlayerObject đơn lẻ không giải quyết reconnect.
- Nếu game lưu điểm qua match, cần persistent server ledger và serializable session snapshot với match ID.
- Không lấy một UI popup “Bạn đã nhặt được” làm nguồn điểm; popup chỉ phản ánh ack hoặc state authoritative.

## 10. Client prediction, FX và trải nghiệm người thua

Chờ server ack có thể làm cảm giác nhặt chậm. Client có thể **dự đoán hiệu ứng**, nhưng không được coi dự đoán là kết quả chính thức.

| Thao tác | Client có thể làm ngay? | Khi server trả kết quả |
| --- | --- | --- |
| Phát âm thanh nhặt nhẹ | Có, nếu chấp nhận rollback | Đổi/cancel FX nếu bị từ chối |
| Ẩn item tạm thời ở local | Có, chỉ visual | Khôi phục nếu reject, Despawn thật theo server |
| Hiển thị điểm trong UI | Có thể hiển thị số **dự kiến** tách biệt | Chốt theo `NetworkVariable.Score` |
| Ghi save/huy hiệu vĩnh viễn | **Không**, khi chưa có quyết định server | Chỉ ghi sau xác nhận |
| Tăng score server | **Không** | Chỉ server làm |
| Đổi quyền sở hữu item | **Không**, nếu game server-authoritative | Theo quyết định server |

Ví dụ B bị từ chối nhưng B đã tạm ẩn item: nên **không phát hiệu ứng nhận điểm thật**, hiển thị một thông báo ngắn hoặc tự khôi phục visual. Vì người thắng đã nhặt item, object có thể đã bị despawn cho tất cả; không nên “spawn lại item” cho B chỉ vì local prediction sai.

### Phản hồi cần khớp request

Khi client nhận `PickupReplyRpc`, so `requestId` với pending interaction hiện hành. Nếu đã chuyển scene hoặc item không còn trong session, bỏ qua UI callback cũ. Không dùng kết quả của request 71 để hoàn tất request 72.

## 11. Thứ tự xử lý không phải công bằng tuyệt đối

Trong demo, yêu cầu hợp lệ được **server xử lý trước** thắng. Đây là luật đơn giản và nhất quán, nhưng không đồng nghĩa người nhặt “nhanh hơn về mặt vật lý” luôn thắng.

- Người chơi có ping thấp thường có yêu cầu đến sớm hơn.
- Client timestamp có thể bị sửa; **không dùng thời gian client khai một cách vô điều kiện**.
- Hai request ở cùng server tick vẫn được xử lý theo thứ tự queue/dispatch nào đó.
- Reliable delivery đảm bảo thứ tự theo phạm vi truyền của một sender/transport, **không bảo đảm một thứ tự tổng giữa hai client khác nhau**.

### Khi cần luật công bằng theo tick

Có thể thiết kế một **cửa sổ tranh chấp** ngắn: tập hợp các yêu cầu trong cùng tick, server kiểm tra tất cả, rồi quyết định người thắng theo khoảng cách authoritative, tick validation và tie-break có thể giải thích được.

Ví dụ luật:

1. Chỉ nhận request trong tick T khi item còn Available.
2. Server xác minh vị trí lịch sử theo server snapshots, có giới hạn lag compensation.
3. Chọn người có **khoảng cách hợp lệ nhỏ nhất** tới item ở tick xét.
4. Nếu bằng nhau, dùng tie-break nhất quán như player server ID (hoặc RNG seed server có log).
5. Commit một lần sau khi kết thúc cửa sổ.

**Đánh đổi:** chờ thêm một tick tăng latency, rollback/prediction phức tạp và có thể gây tranh chấp ở mép tick. Không tự chuyển demo sang lag compensation khi chưa có yêu cầu gameplay và năng lực xác minh input.

## 12. Retry, disconnect, reconnect và đổi scene

### Ba tình huống cần phân biệt

| Tình huống | Điều đúng |
| --- | --- |
| A nhận item, reply tới A bị mất | A retry **cùng requestId**, server trả kết quả đã cache, score vẫn 10 |
| B gửi request muộn sau khi item despawn | Server trả AlreadyClaimed/Expired hoặc invalid theo policy, không cộng |
| A disconnect sau khi nhận | Điểm match đã commit không mất; UI/PlayerObject có thể cần rebuild |

### Trong cùng match

Một RPC có thể bị gửi lại bởi tầng ứng dụng do timeout. Cần giữ **attempt/result cache** hoặc dựa vào trạng thái item Claimed; riêng record item Claimed đã đủ ngăn cộng lặp, còn cache cho client biết rằng **attempt cũ của mình đã thành công**.

### Qua reconnect

`clientId` mới có thể khác ID trước. Để phục hồi score và pending, phải dùng **danh tính game đã xác thực** hoặc player slot trong session được bảo vệ, không tự suy từ nickname hoặc index trong `ConnectedClients`. Khi người chơi trở lại, server gửi **snapshot điểm và items còn sống**.

### Qua scene/match mới

Đừng để item `501` của match cũ lẫn item `501` của match mới. Tạo **match epoch**, reset authority có kiểm soát và tách idempotency keys theo match. Khi scene unload, service phải hủy/hoàn tất pending operations theo ownership; callbacks cũ không được thay state của trận mới.

### Khi có database hoặc giải thưởng thật

Một giao dịch in-memory như `item.Claimed=true; score+=10` chỉ đảm bảo **trong process khi vẫn còn sống**. Nếu thưởng có giá trị lâu dài và server crash, cần giao dịch bền vững:

~~~text
BEGIN TRANSACTION
  UPDATE item_claim
     SET claimed_by = playerA
   WHERE item_id = 501 AND claimed_by IS NULL
  -- Nếu affected_rows == 1:
  INSERT score_event(match_id, item_id, player_id, +10)
  -- UNIQUE(match_id, item_id) ngăn thưởng lần hai
COMMIT
~~~

Đây là **SQL giả mã** để diễn giải điều kiện cạnh tranh; tên bảng/cột và transaction syntax tùy hệ lưu trữ. Không gửi reward lên dịch vụ ngoài trước khi có trạng thái commit được phục hồi, trừ khi dùng **outbox/idempotent delivery** rõ ràng.

## 13. Kiểm tra chống gian lận và giới hạn RPC

**Client chỉ được gửi ý định nhặt**, không gửi quyết định đã thắng. Trên server, tối thiểu cần:

- Kiểm tra sender đã auth/thuộc trận, nhân vật không chết hoặc spectator.
- Kiểm tra item tồn tại và chưa Claimed/Expired; ID thuộc đúng match epoch.
- Kiểm tra khoảng cách từ **server-authoritative player position**, không tin tọa độ client gửi.
- Với game có tường/vật cản, kiểm tra **line of sight** hoặc vùng tương tác nếu luật yêu cầu.
- Với inventory capacity/weight, kiểm tra còn chỗ trước commit.
- Giới hạn một người gửi **bao nhiêu requests/giây**, không để spam tạo cache không giới hạn.
- Giới hạn requestId về format/uniqueness; phát hiện reuse khác item hoặc match.
- Không tin client gửi itemPoints, reward rarity, playerId, timestamp hoặc score.
- Ghi log từ chối theo category; không công khai thông tin nhạy cảm của người khác.

**Không dùng một trigger collider phía client để quyết định khoảng cách tin cậy.** Trigger chỉ giúp biết khi nào nên gửi `RequestPickupRpc`; kiểm tra server mới có giá trị bảo vệ.

### Vật phẩm di chuyển hoặc physics-driven

Nếu item có `Rigidbody`, vị trí item phải đến từ physics/server-authoritative state, không dùng vị trí cố định khi spawn. Chọn thời điểm xét request (ví dụ FixedUpdate tick) sao cho server movement và item physics được đọc nhất quán.

### Không coi RPC là miễn phí

Spam 1.000 requests/giây cho cùng item có thể không tăng điểm nhưng vẫn tốn network bandwidth, CPU, allocations và bộ nhớ cache. Anti-cheat gồm cả **rate limit, input validation, session ownership và memory bounds**.

## 14. Quan sát và đo lỗi tranh chấp

Khi test hai máy, log phải chứng minh **server ghi điểm đúng một lần**, không chỉ UI của hai client trông đúng.

| Field | Ví dụ | Mục đích |
| --- | --- | --- |
| matchId | `match-07` | Tách phiên |
| serverTick | `1024` | Biết thời điểm xử lý |
| itemInstanceId | `501` | Chứng minh cùng một vật phẩm |
| requestId | `71`, `39` | Theo dõi retry/duplicate |
| senderClientId | `11`, `22` | Xác định nguồn RPC |
| result | `Granted` / `AlreadyClaimed` | Xác định quyết định |
| winnerId | `11` | Đối chiếu người thắng |
| serverScoreAfter | `10` hoặc `0` | Đối chiếu điểm |
| acceptedCountForItem | `1` | Kiểm tra bất biến |
| RTT/loss | theo công cụ | Tái lập điều kiện mạng |
| build/NGO version | ghi thực tế | Tái lập chính xác |

### Ví dụ log mong đợi

~~~text
[server] tick=1024 item=501 sender=11 req=71 result=Granted winner=11 scoreA=10 scoreB=0
[server] tick=1024 item=501 sender=22 req=39 result=AlreadyClaimed winner=11 scoreA=10 scoreB=0
[server] tick=1029 item=501 sender=11 req=71 result=GrantedCached winner=11 scoreA=10 scoreB=0
[assert] item=501 grants=1 totalAwarded=10 PASS
~~~

**Lưu ý:** `GrantedCached` trong ví dụ là **nhãn log**, không phải giá trị enum `PickupStatus` đã khai báo. Service trả lại `Granted` đã cache; logger có thể phát hiện cache hit và thêm hậu tố mô tả.

Không log access token/tài khoản thật. Với server chuyên dụng, dùng structured logging và giới hạn dung lượng để điều tra race trong các phiên có tải lớn.

## 15. Test ma trận có thể tái hiện

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **P01** | A đến server trước B | A +10; B +0; item Claimed |
| **P02** | B đến server trước A | B +10; A +0 |
| **P03** | A và B gọi trong cùng tick | Có đúng một Granted |
| **P04** | A retry cùng requestId sau thắng | Score vẫn chỉ +10 |
| **P05** | A dùng requestId mới trên item đã nhặt | AlreadyClaimed, không thưởng thêm |
| **P06** | B ở ngoài radius rồi nhấn | TooFar; item còn Available |
| **P07** | B tiến gần, requestId mới | Có thể Granted nếu item còn |
| **P08** | Client tự sửa itemPoints = 999 | Server vẫn dùng giá trị prefab/authority |
| **P09** | Client giả clientId của A trong payload | Server lấy SenderClientId thật |
| **P10** | Reply của winner bị mất | Retry/reconcile, không nhân đôi |
| **P11** | Item despawn rồi RPC cũ đến | Không cấp điểm mới |
| **P12** | A disconnect sau nhặt | Điểm giữ trong server ledger theo policy |
| **P13** | Late join vào trận | Thấy item đã mất và scoreboard hiện tại |
| **P14** | Scene reload/match epoch mới | Không bị nhầm claim item ID cũ |
| **P15** | RTT ~100 ms, loss 2% giả lập | Không có double award, UI reconcile |
| **P16** | Host mode và dedicated server | Cùng bất biến, không phụ thuộc local RPC timing |
| **P17** | 100 client requests vào cùng item (load test) | Một thắng; queue/memory bounded |
| **P18** | Backend ghi điểm lỗi/crash (nếu dùng) | Transaction/outbox/recovery đúng policy |

**Tách hai loại test:** NUnit kiểm logic `PickupAuthority`; PlayMode/multiple Player build kiểm RPC/spawn/NetworkVariable/despawn; backend test kiểm transaction nếu dùng dữ liệu bền vững. Không coi mock PASS là thay thế test kết nối trên thiết bị đích.

## 16. Bài thực hành: hai người tranh nhặt cùng tinh thể

### Đề bài

Tạo một scene `ArenaPickup` với hai Player prefabs và một tinh thể prefab `NetworkPickupItem`. Dùng **NGO 2.x** với một `PickupSessionBridge` server-owned network object được spawn từ đầu trận.

Dữ kiện:

| Thông số | Giá trị |
| --- | --- |
| Player A | clientId demo 11, tại `(0.6, 0, 0)` |
| Player B | clientId demo 22, tại `(-0.8, 0, 0)` |
| Item instance | 501 (trong kiểm thử lõi); NGO Player build dùng NetworkObjectId thực |
| Item position | `(0, 0, 0)` |
| Item points | 10 |
| Pickup radius | 2 units |
| Điểm ban đầu | A=0, B=0 |
| Request A | 71 |
| Request B | 39 |
| Kết quả phải đo | Một winner, một loser, tổng thưởng 10 |
| Network variation | LAN, RTT giả lập 100 ms, loss 2% |
| Test variants | Host + client và dedicated server + hai clients |

### Phần A — Lõi server

1. Tạo `PickupAuthority` như mục 6, chạy `PickupAuthorityTests`.
2. Xác nhận P01 và P02 cùng PASS khi đảo thứ tự A/B.
3. Thêm test P04 với request ID 71 gửi lặp, không cộng 20 điểm.
4. Thêm test P07: sau khi nhận TooFar với ID cũ, server cập nhật vị trí; thử lại **bằng ID mới**, chỉ được Granted nếu item còn Available.
5. Kiểm tra các lệnh `RegisterItem` chỉ gọi một lần cho item runtime, không dùng lại ID trong một match.

### Phần B — Netcode trên Player

6. Spawn `PickupSessionBridge` một lần trong phiên; server tạo `NetworkPickupItem` và register sau khi Spawn.
7. Trên PlayerObject thêm `PlayerScoreNet`, HUD đọc `Score.Value` thay vì tự cộng.
8. Từ input Interact ở cả A và B, gửi `TryPickupLocally` với **ID attempt ổn định**; không gửi điểm hoặc clientId do UI khai.
9. Bảo đảm movement server xác minh và cập nhật `SetValidatedPlayerPosition` trước khi xử lý request.
10. Gửi hai yêu cầu gần cùng thời điểm; ghi log server của `SenderClientId`, item ID, request ID, result và total score.
11. Dùng Network Simulator hoặc công cụ mô phỏng packet latency/loss được project hỗ trợ, lặp 30–100 lượt từ match state sạch.
12. Chạy cùng test trên **dedicated server**; test lại khi host là một trong hai players.

### Phần C — Quan sát và sửa

13. Thử cho client local hide item khi bấm; nếu server reject, UI rollback không hiển thị điểm ảo như điểm thật.
14. Bấm Interact 20 lần liên tiếp khi item đã nhận; server không thêm điểm.
15. Thử disconnect/reconnect A và late join B; ghi chính sách scoreboard có giữ theo account/session hay không.
16. Chạy scene transition nhiều lần; authority/registry phải thuộc đúng match và không giữ callbacks cũ.
17. Nếu có leaderboard/backend, thêm điều kiện unique `(matchId, itemInstanceId)` cho score event và test recovery.

### Bảng kết quả tự điền

| Lượt | Request xử lý trước | Winner | Score A | Score B | Grants/item | Network status |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | A | … | … | … | … | … |
| 2 | B | … | … | … | … | … |
| 3 | Gần đồng thời | … | … | … | … | … |
| 4 | Retry A | … | … | … | … | … |
| 5 | Retry B | … | … | … | … | … |
| 6 | RTT 100 ms/loss 2% | … | … | … | … | … |

Dấu “…” là dữ liệu phải **đo trên build thực**. Không coi thứ tự đo ping nhỏ nhất là lời giải tự động cho người thắng; trong luật của demo, **thứ tự xử lý RPC hợp lệ trên server** mới quyết định.

### Tự đối chiếu

- A được xử lý trước và hợp lệ: A=10, B=0.
- B được xử lý trước và hợp lệ: A=0, B=10.
- Retry sau khi thắng không nâng tổng từ 10 lên 20.
- Cả hai request không hợp lệ: A=0, B=0, item chưa nhận hoặc hết hiệu lực theo policy.
- Một player ngoài radius không được nhặt dù client gửi RPC liên tục.
- Score visible ở clients phải theo **trạng thái replicated server**, không theo trigger local.

### Tiêu chí nghiệm thu

1. `claimedCount(item)` luôn ≤1, và **tổng điểm trao từ item ≤10**.
2. Khi có ít nhất một yêu cầu hợp lệ trước khi item hết hiệu lực, **tổng thưởng đúng 10**.
3. Server dùng sender identity từ transport/Netcode; client không được quyết định điểm.
4. Không có `await` hoặc handler song song chen giữa check và commit.
5. Retry/replay không thưởng lại; ID item không nhầm giữa các match.
6. Server-owned score được replicated cho clients, late join/reconnect policy rõ.
7. Item despawn và kết quả RPC được xử lý an toàn kể cả khi order/loss khác nhau.
8. Có NUnit tests, PlayMode tests và bằng chứng hai Player builds.
9. Không memory leak do history cache, item registry hoặc callback vòng đời.
10. Log có match/tick/item/request/result/score nhưng không chứa thông tin riêng tư.

## 17. Câu hỏi ôn tập

1. Vì sao hai client cùng nhìn thấy item không có nghĩa hai người cùng được nhận?
2. Trong mô hình server-authoritative, ai quyết định trạng thái Claimed?
3. Vì sao `Destroy(item)` không đủ thay một bước claim atomic?
4. Vì sao không đặt `await` giữa kiểm tra Available và ghi Claimed?
5. `itemInstanceId`, `requestId` và `SenderClientId` khác nhau thế nào?
6. Nếu retry cùng request ID sau timeout, tại sao server nên trả lại kết quả đã cache?
7. Vì sao một request mới vào item đã Claimed không được cộng điểm dù dùng ID mới?
8. Khi player di chuyển, vị trí nào được quyền xác nhận khoảng cách nhặt?
9. Nếu authority đang giữ position từ lúc spawn, điều gì sai khi item hoặc player di chuyển?
10. `NetworkVariableWritePermission.Server` giúp tránh kiểu lỗi nào?
11. Vì sao nên gửi ack trên session bridge thay vì item sẽ bị Despawn?
12. Thứ tự xử lý RPC giữa A/B có bảo đảm ai bấm trước ngoài đời thắng không?
13. Khi nào cần luật chọn theo server tick và khoảng cách thay vì first-processed-wins?
14. Vì sao replay cache cần giới hạn và dọn theo match?
15. Điều gì khác nhau giữa bảo đảm in-memory và giao dịch điểm trong database?
16. Làm thế nào để UI rollback khi local prediction bị từ chối?
17. Vì sao cần kiểm thử host mode riêng với dedicated server?
18. Late join và reconnect cần snapshot nào ngoài RPC kết quả?
19. Nếu client gửi 1000 requests/giây, tại sao vẫn có vấn đề dù score không cộng trùng?
20. Một test nào chứng minh rõ nhất server đã trao đúng **một** phần thưởng?

## 18. Tài liệu chính thức để đối chiếu phiên bản

- [Unity NGO 2.x: RPC attribute, targets và runtime RpcParams](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects@2.13/manual/advanced-topics/message-system/rpc.html) — dạng `[Rpc(SendTo.Server)]`, `SenderClientId` và targeted RPC.
- [Unity NGO: NetworkVariable và quyền ghi](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects@2.13/manual/basics/networkvariable.html) — client đọc/server ghi và đồng bộ trạng thái.
- [Unity NGO: NetworkObject lifecycle và quyền Spawn/Despawn](https://mp-docs.dl.it.unity3d.com/netcode/current/basics/networkobject/index.html) — xác định owner và vòng đời replicated object.

Khi dùng phiên bản khác NGO 2.x hoặc networking package khác, giữ **bất biến và quy trình kiểm thử**, rồi thay API tương ứng. Không chép nguyên mẫu `RpcParams` vào SDK không có cùng contract.

**Kết luận:** Xử lý tranh chấp nhặt vật phẩm đúng trong Unity không phải làm hai client “thấy giống nhau”, mà là giữ **một nguồn sự thật phía server**. Client gửi ý định, server xác minh khoảng cách/quyền và **commit duy nhất trạng thái Claimed cùng điểm**, rồi replicated kết quả. Retry dùng ID ổn định; late join dựa vào state, không dựa vào hiệu ứng. Với ví dụ tinh thể 10 điểm, điều phải chứng minh qua **NUnit, nhiều Player builds và log server** là **mỗi vật phẩm chỉ một người thắng, tổng điểm không bao giờ vượt 10**.

