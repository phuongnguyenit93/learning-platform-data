# Xử lý độ trễ, jitter, mất gói và ngắt kết nối

Game Unity nhiều người chơi có thể hoạt động mượt khi chạy hai client trên cùng máy, nhưng xuất hiện giật vị trí, đòn đánh trúng muộn hoặc nhân vật đứng yên khi chơi qua Wi-Fi và mạng di động. Nguyên nhân không chỉ là **ping cao**: độ trễ biến thiên (*jitter*), gói đến sai thứ tự, mất gói, tạm ngắt mạng và nhịp cập nhật gameplay khác nhịp render đều ảnh hưởng trải nghiệm.

Bài thuộc chương **Trò chơi nhiều người** của module GAME_UNITY. Người học sẽ phân biệt các hiện tượng mạng, quyết định khi nào dùng **client-side prediction**, **server reconciliation**, **snapshot interpolation**, cách chọn mức độ tin cậy của dữ liệu và xây dựng luồng **mất kết nối–kết nối lại** có kiểm soát. Ví dụ dùng C#, `MonoBehaviour` và `Transform`; phần trao đổi mạng là ranh giới trừu tượng, có thể tích hợp với Unity Netcode for GameObjects/Unity Transport hoặc một thư viện mạng khác **theo API của phiên bản dự án**. Không giả định mọi thư viện hỗ trợ cùng loại kênh, RPC hay cơ chế đồng bộ thời gian.

## 1. Đo đúng hiện tượng trước khi sửa chuyển động

### 1.1. Latency, RTT, jitter, packet loss

| Thuật ngữ | Ý nghĩa | Triệu chứng thường thấy |
| --- | --- | --- |
| **One-way latency** | Thời gian dữ liệu đi từ máy gửi tới máy nhận | Input hoặc trạng thái xuất hiện muộn |
| **RTT (round-trip time)** | Thời gian một lượt yêu cầu và phản hồi đi–về | Ping tăng, kết quả xác nhận chậm |
| **Jitter** | Sự biến thiên độ trễ giữa các gói hoặc mẫu đo | Đang mượt bỗng đứng lại rồi nhảy vị trí |
| **Packet loss** | Một phần gói không tới đích hoặc không tới đủ hạn cần thiết | Bỏ lỡ snapshot, thiếu cập nhật, phải gửi lại thông tin quan trọng |
| **Reordering/duplication** | Gói đến đảo thứ tự hoặc lặp | Trạng thái cũ ghi đè trạng thái mới nếu thiếu sequence/tick |
| **Disconnect** | Kênh liên lạc không còn sử dụng được theo timeout hoặc báo lỗi | Người chơi không nhận dữ liệu, cần khôi phục session |
| **Frame/tick delay** | Trễ do hàng đợi, server tick, client simulation hoặc render | Game cảm giác trễ dù RTT không quá cao |

**Ví dụ:** client gửi ping ở thời điểm local 12,000 giây và nhận phản hồi ở 12,090 giây ⇒ `RTT = 90 ms`. Lấy `RTT/2 ≈ 45 ms` chỉ là **ước lượng thô** one-way khi đường đi hai chiều và thời gian xử lý phản hồi gần đối xứng. Không dùng RTT/2 như thời gian mạng một chiều đã được đo chính xác nếu thiếu đồng bộ đồng hồ và mô hình xử lý.

Jitter có thể được đo từ mức thay đổi delay của các gói hoặc phân bố RTT theo thời gian. Đừng nhầm **khoảng cách đến giữa các lần nhận snapshot** với jitter thuần của mạng: khoảng này còn bị ảnh hưởng bởi server tick, packet batching và frame scheduling trên client.

### 1.2. Thu thập số liệu có ngữ cảnh

Ghi ít nhất RTT p50/p95, jitter hoặc độ biến thiên delay theo định nghĩa dự án, tỷ lệ packet loss, **burst loss** (mất liên tiếp), reordering, nhịp snapshot thực nhận, frame time client/server và số lần mất kết nối.

Phân biệt:

- **Transport RTT** và **thời gian phản hồi gameplay**: server còn phải nhận input, chờ tick, tính trạng thái và gửi snapshot.
- **Mạng chậm** với **main thread lag**: nếu server bị giật 200 ms, client cũng có thể thấy cập nhật thành từng đợt dù gói mạng không mất.
- **Loss thật** với **gói đến muộn**: khi quan sát sequence gap phải chờ một cửa sổ thích hợp trước khi kết luận vĩnh viễn mất; trên mạng không thứ tự, gói cũ có thể đến sau.
- **Ngắt kết nối ứng dụng** với **bị hệ điều hành tạm dừng**: ứng dụng mobile bị đưa xuống nền có thể ngừng xử lý và gây timeout dù đường truyền vật lý vẫn còn.

## 2. Phân vai: server xác nhận, client trình bày

Một mô hình phổ biến với game có tính cạnh tranh là **server-authoritative**:

```text
       CLIENT LOCAL                               SERVER
        Nhận input          input(seq/tick)         Nhận + validate input
             │ ──────────────────────────────────► │
     Dự đoán chuyển động                            │ Mô phỏng trạng thái thật
             │       snapshot + ack tick            │
             ◄───────────────────────────────────────┤
  So khớp, sửa sai, replay input                      │
             │
      Render local player

 CLIENT KHÁC
       nhận snapshots → interpolation buffer → render remote player
```

Client gửi **ý định** (di chuyển, nhảy, bắn...), server quyết định hành động có hợp lệ và cập nhật trạng thái. Không tin client chỉ vì nó gửi vị trí mới, điểm số hay thông báo “đã gây 100 damage”. Server cần kiểm tra tốc độ, cooldown, va chạm, phạm vi và quy tắc trò chơi; kiểm soát quyền sở hữu nhân vật và giới hạn tần suất request.

Có thể chọn mô hình khác (peer-to-peer, lockstep, server relay hoặc host authoritative), nhưng mục tiêu độ chính xác, khả năng chống gian lận, chi phí hạ tầng và xử lý disconnect sẽ khác. Nội dung dưới đây dùng **server authoritative** để các kỹ thuật có một nguồn trạng thái chuẩn.

### 2.1. Ba luồng dữ liệu có yêu cầu khác nhau

| Luồng | Người tiêu thụ | Cơ chế thường dùng | Lý do |
| --- | --- | --- | --- |
| **Input của local player** | Server + client prediction | Tick/sequence, kiểm soát tần suất, có thể gửi lặp input gần đây tùy transport | Không đợi round-trip mới cho nhân vật phản hồi |
| **Snapshot vị trí nhân vật khác** | Các remote clients | Thường gửi trạng thái mới nhất qua đường **unreliable/sequenced** nếu transport hỗ trợ | Snapshot cũ có thể bị thay thế bằng snapshot mới, tránh chờ retransmit |
| **Sự kiện không được mất về mặt gameplay** | Chủ thể liên quan | Delivery/ack/retry theo thư viện, ID idempotent và xác nhận server | Inventory, giao dịch, vào trận, kết thúc nhiệm vụ cần được áp dụng đúng quy tắc |

Không phải mọi gói đều nên **reliable ordered**. Với vị trí cập nhật 20–30 lần/giây, retransmit một gói cũ có thể làm gói mới phải đợi ở một kênh có **head-of-line blocking**. Ngược lại, dùng unreliable cho lệnh mua vật phẩm mà không có ứng dụng xác nhận và chống trùng có thể dẫn đến mất thao tác hoặc thực thi hai lần.

**Cảnh báo:** “reliable” không có nghĩa game sẽ chắc chắn nhận sự kiện khi đã **mất kết nối hoàn toàn** hoặc server đã reboot. Với dữ liệu quan trọng, cần kết quả server xác nhận, cơ chế thử lại có ID thao tác và khả năng truy vấn lại trạng thái sau reconnect.

## 3. Xử lý người chơi hiện tại: prediction và reconciliation

Nếu nhân vật local phải đợi server phản hồi trước khi di chuyển, người chơi cảm giác input trễ xấp xỉ thời gian network round-trip cộng tick/render. **Client-side prediction** cho phép client áp input vào mô phỏng cục bộ ngay, đồng thời gửi input đó lên server.

Khi server gửi authoritative state kèm **tick input cuối đã xử lý**, client đối chiếu với trạng thái dự đoán ở tick tương ứng rồi **replay các input chưa được server xác nhận**.

### 3.1. Ví dụ theo tick

```text
Client đã mô phỏng:   tick 300, 301, 302, 303, 304
Server gửi state:     đã xử lý đến tick 301
Client làm:
  1. Tìm predicted state tại tick 301.
  2. Đối chiếu state server với state dự đoán tick 301.
  3. Nếu khác vượt ngưỡng phù hợp: đặt lại state tick 301 theo server.
  4. Replay inputs tick 302, 303, 304 theo đúng thứ tự.
  5. Render trạng thái mới; làm mượt hiệu chỉnh visual khi phù hợp.
```

**Không** so state server tick 301 với vị trí client đang ở tick 304 rồi kết luận “sai 3 tick”, bởi đó là hai thời điểm khác nhau.

Một vòng giả mã độc lập thư viện mạng:

```csharp
// Minh họa ý tưởng, không phải script Unity hoàn chỉnh.
void OnAuthoritativeState(State authoritative, long lastAckedTick)
{
    // Chỉ xử lý ack mới; bỏ các ack đã cũ.
    if (lastAckedTick <= lastAcceptedAck) return;
    lastAcceptedAck = lastAckedTick;

    State predictedAtAck = history.GetState(lastAckedTick);

    if (Distance(predictedAtAck, authoritative) > correctionThreshold)
    {
        simulation.Restore(authoritative);

        foreach (InputCommand input in history.After(lastAckedTick))
            simulation.Apply(input);

        // Chỉ làm mượt phần visual nếu có thể;
        // gameplay/hitbox vẫn theo state có thẩm quyền.
    }

    history.DiscardThrough(lastAckedTick);
}
```

Code chỉ thể hiện thứ tự xử lý; `history`, `State` và `simulation` là các thành phần cần triển khai theo motor/physics thực tế. **Replay chính xác** yêu cầu mô phỏng đủ xác định và lưu đủ input/state. Nếu dùng Rigidbody/PhysX, hai nền tảng có thể không mô phỏng hoàn toàn giống nhau; cần chính sách correction phù hợp, không giả định replay native physics luôn bit-for-bit deterministic.

### 3.2. Ngưỡng hiệu chỉnh và giới hạn dự đoán

- Độ lệch nhỏ của **vị trí hiển thị** có thể được làm mượt trong thời gian ngắn; va chạm/hitbox không nên dùng một vị trí visual cố tình sai.
- Lỗi lớn, teleport hoặc respawn nên **snap/reset** đúng phiên bản trạng thái, không lerp xuyên tường hay toàn bản đồ.
- Client không dự đoán mọi kết quả từ server: inventory, sát thương đã xác nhận, vật phẩm tranh chấp và kết thúc trận cần hiển thị trạng thái pending/authoritative phù hợp.
- Giới hạn history và xử lý tick cũ; khi mất mạng lâu, không lưu input vô hạn hoặc gửi replay hàng nghìn lệnh không còn hợp lệ.
- Input thường được gửi theo **simulation/network tick** đã xác định, không phụ thuộc trực tiếp FPS render. `FixedUpdate` của Unity không mặc nhiên trùng server tick nếu hai cấu hình dùng tần số khác nhau.

## 4. Xử lý người chơi khác: snapshot interpolation và jitter buffer

Remote client nhận snapshot ở nhịp thấp hơn render. Ví dụ **server gửi 20 snapshots/giây** ⇒ mỗi snapshot cách nhau khoảng `50 ms` theo lịch server, trong khi client render 60 FPS ⇒ khoảng `16,67 ms/frame`. Nếu mỗi snapshot tới là đặt `Transform.position` ngay, đối tượng dễ dịch chuyển thành từng bước hoặc nhảy mạnh khi mạng có jitter.

Giải pháp là hiển thị **một thời điểm quá khứ có chủ đích**:

```text
Estimated server time now: T
Interpolation delay:       D
Remote visual time:        T - D

Snapshot N ─── Snapshot N+1 ─── Snapshot N+2
             ↑ thời gian đang render nằm giữa hai snapshot
```

Ví dụ D = **120 ms** với snapshot rate 20 Hz tương đương khoảng **2,4 khoảng snapshot** để chứa biến thiên thời gian nhận. Đây là giá trị minh họa, không phải ngưỡng chuẩn cho mọi game. Tăng D giúp chống jitter/loss ngắn tốt hơn nhưng làm remote entity trông **lùi thời gian thêm D** so với trạng thái server.

Cần dùng **ước lượng server clock đã đồng bộ** (qua cơ chế network time của thư viện hoặc phương pháp time-sync phù hợp), không lấy `DateTime.Now` của hai máy khác nhau rồi so trực tiếp. Bắt đầu session mới hoặc server thay đổi epoch phải reset clock estimate và buffer.

### 4.1. Ví dụ C# buffer chấp nhận snapshot đến sai thứ tự

`RemoteSnapshotBuffer.cs` chỉ xử lý dữ liệu, **không phụ thuộc transport**. Nó sắp snapshot theo `ServerTime`, từ chối duplicate tick, loại trạng thái đến quá muộn để còn dùng và giới hạn memory bằng 32 snapshot.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public readonly struct PositionSnapshot
{
    public readonly ulong Tick;
    public readonly double ServerTime;
    public readonly Vector3 Position;

    public PositionSnapshot(
        ulong tick, double serverTime, Vector3 position)
    {
        Tick = tick;
        ServerTime = serverTime;
        Position = position;
    }
}

public sealed class RemoteSnapshotBuffer
{
    private const int MaxSnapshots = 32;
    private readonly List<PositionSnapshot> samples =
        new List<PositionSnapshot>(MaxSnapshots);

    private double lastRenderedTime = double.NegativeInfinity;

    public void Reset()
    {
        samples.Clear();
        lastRenderedTime = double.NegativeInfinity;
    }

    public bool Add(PositionSnapshot value)
    {
        if (double.IsNaN(value.ServerTime) ||
            double.IsInfinity(value.ServerTime) ||
            !IsFinite(value.Position) ||
            value.ServerTime <= lastRenderedTime)
            return false;

        int insertAt = 0;
        for (; insertAt < samples.Count; insertAt++)
        {
            PositionSnapshot current = samples[insertAt];

            if (current.Tick == value.Tick ||
                current.ServerTime == value.ServerTime)
                return false; // Trùng hoặc timestamp không phân biệt được.

            if (current.ServerTime > value.ServerTime)
                break;
        }

        samples.Insert(insertAt, value);

        // Bỏ quá khứ lâu nhất, tránh buffer tăng vô hạn.
        while (samples.Count > MaxSnapshots)
            samples.RemoveAt(0);

        return true;
    }

    public bool TrySample(
        double estimatedServerNow,
        double interpolationDelay,
        out Vector3 position,
        out bool starved)
    {
        position = default;
        starved = false;

        if (samples.Count == 0 ||
            double.IsNaN(estimatedServerNow) ||
            double.IsInfinity(estimatedServerNow))
            return false;

        double targetTime =
            estimatedServerNow - Math.Max(0.0, interpolationDelay);

        // Không tua thời gian visual lùi nếu time-sync cập nhật.
        targetTime = Math.Max(targetTime, lastRenderedTime);

        if (targetTime < samples[0].ServerTime)
            return false; // Chưa có mốc để hiển thị.

        lastRenderedTime = targetTime;

        // Khi thiếu snapshot mới, giữ vị trí cuối, không
        // extrapolate vô hạn qua tường.
        PositionSnapshot last = samples[samples.Count - 1];
        if (targetTime >= last.ServerTime)
        {
            position = last.Position;
            starved = targetTime > last.ServerTime;
            return true;
        }

        for (int i = 0; i < samples.Count - 1; i++)
        {
            PositionSnapshot a = samples[i];
            PositionSnapshot b = samples[i + 1];

            if (a.ServerTime <= targetTime &&
                targetTime <= b.ServerTime)
            {
                float t = (float)(
                    (targetTime - a.ServerTime) /
                    (b.ServerTime - a.ServerTime));

                position = Vector3.Lerp(a.Position, b.Position, t);
                return true;
            }
        }

        return false;
    }

    private static bool IsFinite(Vector3 p)
    {
        return !float.IsNaN(p.x) && !float.IsInfinity(p.x) &&
               !float.IsNaN(p.y) && !float.IsInfinity(p.y) &&
               !float.IsNaN(p.z) && !float.IsInfinity(p.z);
    }
}
```

**Ý nghĩa quan trọng:**

- Duy trì buffer **theo ServerTime**, không theo thứ tự gói đến; duplicate tick bị bỏ.
- Chỉ dùng các snapshot **chưa quá thời điểm đã render** để tránh một packet cũ kéo hình ảnh quay lại.
- `TrySample` trả `starved = true` khi thời gian cần hiển thị đã vượt snapshot mới nhất. Chính sách đơn giản của ví dụ là **đóng băng ở snapshot cuối**, không tiếp tục đoán vị trí vô hạn.
- Giới hạn 32 phần tử chỉ khống chế bộ nhớ. Nếu mạng rất xấu và server gửi 20 Hz, khoảng 32 snapshot trải dài tối đa cỡ 1,6 giây; không phải lý do giữ buffer lâu đến vậy trong gameplay.
- Code dùng thời gian server **tăng đều trong cùng session** và duy nhất cho từng snapshot. Khi tick wrap, server reboot, teleport hoặc session đổi, cần phiên bản tick/epoch và reset theo giao thức.
- `List.Insert` có thể dịch chuyển phần tử, nhưng với buffer 32 snapshot thường nhỏ; nếu cần hàng chục nghìn entity, đo rồi chọn cấu trúc/cách tổ chức phù hợp.

Code chỉ nội suy **vị trí**; quay nhân vật có thể dùng `Quaternion.Slerp` với snapshots rotation, còn animation có thể đồng bộ theo state và timestamp phù hợp. Với teleport, **không nội suy xuyên khoảng cách lớn**: gửi cờ teleport/respawn đáng tin cậy theo giao thức rồi `Reset` buffer.

### 4.2. MonoBehaviour áp kết quả lên nhân vật remote

`RemotePlayerView.cs` nhận snapshot từ tầng networking rồi đưa vị trí ra visual. **Mọi lời gọi vào script và truy cập Transform trong ví dụ phải chạy ở main thread Unity**; nếu thư viện nhận gói trên worker thread, chuyển dữ liệu qua một hàng đợi main-thread an toàn trước.

```csharp
using UnityEngine;

public sealed class RemotePlayerView : MonoBehaviour
{
    [SerializeField] private Transform visualRoot;
    [SerializeField, Range(0.05f, 0.4f)]
    private float interpolationDelay = 0.12f;

    private readonly RemoteSnapshotBuffer buffer =
        new RemoteSnapshotBuffer();

    private double serverTimeOffset;
    private bool timeSynced;

    // Được tầng time-sync gọi khi có offset hợp lệ:
    // estimatedServerNow = localRealtime + offset.
    public void SetServerTimeOffset(double seconds)
    {
        serverTimeOffset = seconds;
        timeSynced = true;
    }

    // Được network dispatcher gọi trên Unity main thread.
    public void ReceiveSnapshot(
        ulong tick, double serverTime, Vector3 position,
        bool isTeleport)
    {
        if (isTeleport)
            buffer.Reset();

        buffer.Add(new PositionSnapshot(
            tick, serverTime, position));

        if (isTeleport && visualRoot != null)
            visualRoot.position = position;
    }

    private void LateUpdate()
    {
        if (!timeSynced || visualRoot == null)
            return;

        double serverNow =
            Time.realtimeSinceStartupAsDouble + serverTimeOffset;

        if (buffer.TrySample(
            serverNow, interpolationDelay,
            out Vector3 visualPosition,
            out bool starved))
        {
            visualRoot.position = visualPosition;

            if (starved)
            {
                // Có thể tăng thống kê buffer underrun.
                // Không log trong mỗi frame.
            }
        }
    }

    private void OnDisable()
    {
        buffer.Reset(); // Scene/remote entity không giữ snapshot cũ.
        timeSynced = false;
    }
}
```

**Cách ghép:** tạo prefab remote player có `visualRoot` (không phải local-owned player), tầng kết nối gọi `SetServerTimeOffset` khi đã đồng bộ thời gian và `ReceiveSnapshot` cho mỗi snapshot. Nhịp snapshot là nhịp **network/server tick**; `LateUpdate` chỉ làm nhiệm vụ hiển thị tại render frame.

Nếu thời gian server bị hiệu chỉnh mạnh hoặc đổi phiên mạng, hãy **reset buffer và đồng bộ lại** thay vì để `lastRenderedTime` cũ khóa mọi snapshot mới. Trong production cần giới hạn stale session, bounded extrapolation khi phù hợp, reset khi teleport, counter starved và chính sách hiển thị “đang kết nối lại”.

**Không lấy `Time.realtimeSinceStartupAsDouble` của máy khác làm timestamp server trực tiếp.** Server và client có gốc đồng hồ khác nhau; offset phải được xác định bởi tầng đồng bộ thời gian. API mạng cung cấp “server time” khác nhau theo thư viện/phiên bản và có thể đã có cơ chế interpolation riêng; **không chồng thêm buffer thứ hai** nếu SDK đã nội suy cùng một Transform.

## 5. Mất gói: gửi lại cái gì và bỏ qua cái gì?

Không có một chiến lược retransmit phù hợp mọi loại dữ liệu.

### 5.1. Snapshot trạng thái liên tục

Đối với snapshot vị trí/rotation của remote entity, trạng thái mới thường làm trạng thái cũ bớt giá trị. Một kênh **unreliable có sequence/tick** phù hợp trong nhiều game thời gian thực: nhận gói mới nhất, bỏ trạng thái trùng/quá cũ, interpolation khi đủ hai mẫu.

Nếu server gửi **delta snapshots** (chỉ phần thay đổi từ một base), client phải biết **base snapshot nào đã có và được xác nhận**. Mất base làm delta mới không thể áp dụng đúng; chiến lược thường là keyframe định kỳ, chọn base được ack hoặc yêu cầu resync. Không gửi delta chỉ dựa trên bản server đã phát nếu client có thể chưa nhận.

### 5.2. Input và sự kiện quan trọng

Client có thể gửi input theo tick và **đính kèm lại vài input gần đây** để giảm ảnh hưởng mất gói. Server xử lý theo ID/tick, từ chối trùng và quá cũ; xác nhận **tick cuối đã xử lý** hoặc cơ chế ack phù hợp. Điều này không đồng nghĩa gửi vô hạn toàn bộ lịch sử input mỗi lần.

Với giao dịch inventory, item pickup, đổi đội hoặc kết thúc nhiệm vụ:

- Dùng cơ chế delivery có xác nhận phù hợp, nhưng vẫn cần **ID thao tác idempotent** để gửi lại không thực hiện hai lần.
- Server ghi trạng thái có thẩm quyền trước khi phản hồi thành công theo chính sách.
- Client có thể hiển thị pending; khi reconnect, **truy vấn state cuối** thay vì phát lại mù mọi yêu cầu.
- Phân biệt **transport ack** (gói đã được nhận ở tầng mạng) và **business ack** (thao tác đã được server chấp nhận và commit).

### 5.3. Reorder, burst loss và các chính sách tránh lỗi

| Hiện tượng | Chính sách |
| --- | --- |
| Gói N+2 đến trước N+1 | Sắp theo server timestamp/tick trong buffer, hoặc dùng sequenced channel nếu phù hợp |
| Snapshot N đến lại sau N+3 | Bỏ khi đã quá thời điểm rendered hoặc đã có bản trùng |
| Mất 1–2 snapshots | Interpolation buffer hấp thụ trong giới hạn có sẵn |
| Mất 10 snapshots liên tục | Buffer cạn, đóng băng hoặc extrapolate **có giới hạn**; hiển thị suy giảm mạng |
| Delta thiếu base | Không áp delta tùy tiện, dùng keyframe/resync |
| Packet quan trọng nhận hai lần | Idempotent ID và server deduplication |
| Connection chuyển giữa Wi-Fi và cellular | Xác minh session còn hợp lệ, clock offset và state version; có thể cần reconnect |

**Đừng che mọi packet loss bằng extrapolation vô hạn.** Nếu đối tượng đang chạy 5 m/s, đoán thêm 1 giây có thể đặt nó sai 5 m và xuyên vật cản. Một số game cho phép extrapolate khoảng rất ngắn rồi dừng, nhưng phải kiểm tra gameplay và chống sai khác khi authoritative state trở lại.

## 6. Ngắt kết nối: trạng thái, timeout và reconnect

Không nên coi một socket đóng là toàn bộ bài toán. Với multiplayer, **kết quả gameplay phải xác định** khi người chơi rời mạng, mất mạng ngắn, ứng dụng vào nền hoặc server restart.

Một state machine ví dụ:

```text
Connecting
   │ handshake/auth/time sync
   ▼
Connected
   │ thời gian không nhận phản hồi tăng
   ▼
Degraded (cảnh báo, giảm dự đoán/đóng băng remote nếu cần)
   │ heartbeat/traffic hồi phục ──────────────► Connected
   │ vượt timeout
   ▼
Disconnected
   │ người chơi chọn thử lại, session vẫn cho phép
   ▼
Reconnecting
   │ xác thực và nhận authoritative full state
   ├─ thành công ─► Resync ─► Connected
   └─ hết phiên/từ chối ─► Lobby/Menu hoặc kết thúc trận
```

Các ngưỡng timeout phải tính tới **RTT cao, jitter, mobile background và chính sách server**. Ví dụ cảnh báo sau 2 giây không có traffic hợp lệ, đóng session client sau 8 giây và cho reconnect trong 30 giây **chỉ là cấu hình minh họa**, không phải giá trị chuẩn của mọi game. Heartbeat/timers cần chạy theo thời gian thực/transport chứ không dựa duy nhất vào `Time.timeScale`, vì game pause có thể đặt `timeScale = 0`.

### 6.1. Server xử lý thế nào khi client biến mất?

Quy tắc sản phẩm cần định nghĩa:

- Nhân vật **đứng yên, bị AI điều khiển, tiếp tục chịu sát thương hay được tạm bảo vệ**? Tránh mặc định “mất mạng = bất tử” nếu có thể bị lợi dụng.
- Server giữ slot/team/đồ vật trong **grace period** bao lâu? Có giới hạn chi phí tài nguyên và chống giữ chỗ vô hạn.
- Các lệnh gameplay pending có được hoàn tất trước disconnect hay không?
- Nếu host của mô hình listen-server rời trận, cần cơ chế host migration hoặc kết thúc session theo sản phẩm; **server-authoritative dedicated server không tự có host migration**.
- Trong co-op và competitive, chọn chính sách khác nhau về pause/AI takeover/rank penalty.

### 6.2. Reconnect không phải tiếp tục dùng cache cũ

1. Thiết lập lại transport và **xác thực session** bằng cơ chế token ngắn hạn, được server kiểm tra quyền sở hữu/expiration; không đặt tin cậy vào client tự khai player ID.
2. Nhận **authoritative full state** và đồng bộ time/tick mới; xác định session/world generation.
3. Bỏ input/snapshot cũ không còn hợp lệ, reset interpolation/prediction history; nếu có thao tác pending, tra cứu kết quả theo ID trước khi gửi lại.
4. Tạo lại hoặc bind prefab remote/local, UI, camera, AudioSource và các event theo scene mới; không giữ `Transform` đã bị Destroy.
5. Chỉ mở input gameplay và ẩn “Đang kết nối lại” khi state sẵn sàng, không chỉ khi socket vừa mở.
6. Nếu server từ chối hoặc hết grace period, đưa người chơi về lobby/menu với thông báo và xử lý tiến trình theo quy tắc sản phẩm.

**Bảo mật:** reconnect token phải được bảo vệ trong giao thức phù hợp, có expiry/revocation và ràng buộc phiên; server cần chống replay/spoofing và rate-limit. Đây là một phần của tính đúng multiplayer chứ không chỉ vấn đề UX.

## 7. Kiểm thử mạng có thể tái hiện trong Unity

Cần kết hợp **test thuật toán** và **test mạng thực**. LAN ít jitter không đại diện cho 4G hoặc Wi-Fi yếu. Dùng network simulation của transport/công cụ được phép trên môi trường thử nghiệm để áp profile delay, jitter, loss và reordering; thử trên **Development Player** thay vì chỉ chạy nhiều Editor clients.

### 7.1. Bộ profile lỗi minh họa

| Profile | Điều kiện tiêm trong môi trường test | Đặc điểm cần quan sát |
| --- | --- | --- |
| LAN ổn định | RTT 10–20 ms, loss gần 0 | Baseline và correctness |
| Latency cao | RTT 180 ms, jitter thấp | Client prediction, xác nhận hit, remote visual delay |
| Jitter cao | RTT khoảng 90 ms nhưng biến thiên ±40 ms (mô hình test) | Cạn buffer, giật vị trí và adaptive delay |
| Random loss | Mất 5% packets, độc lập giả định | Snapshot gaps, input ack/redundancy |
| Burst loss | Mất liên tục 300–500 ms | Freeze/extrapolate limit, resync khi data trở lại |
| Reorder/duplicate | Đảo hoặc phát lại một số snapshots | Không quay về vị trí cũ, không áp lệnh quan trọng hai lần |
| Tạm ngắt 3–10 giây | Chặn network trong khoảng test | State degraded/disconnected/reconnect |
| Chuyển mạng/mobile pause | Wi-Fi ↔ cellular, app vào background | Timeout, token/session, time resync |
| Server chậm | Spike ở server tick/CPU | Phân biệt network jitter với simulation lag |

Các điều kiện này **không phải số đo khuyến nghị cho mọi game**: điều chỉnh theo thị trường mục tiêu, tick rate, transport và thiết bị. Đối với UDP, một số công cụ mô phỏng riêng có thể thay đổi traffic khác với TCP/reliable streams. Không tiêm lỗi vào mạng dùng chung của người khác; chạy trong môi trường test có kiểm soát.

### 7.2. Unit test cho snapshot buffer

Ví dụ test trong assembly Unity Test Framework có tham chiếu tới code runtime:

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class RemoteSnapshotBufferTests
{
    [Test]
    public void OutOfOrderSnapshots_InterpolateInServerTimeOrder()
    {
        var buffer = new RemoteSnapshotBuffer();

        Assert.IsTrue(buffer.Add(new PositionSnapshot(
            12, 0.60, new Vector3(6f, 0f, 0f))));
        Assert.IsTrue(buffer.Add(new PositionSnapshot(
            10, 0.50, new Vector3(5f, 0f, 0f))));
        Assert.IsTrue(buffer.Add(new PositionSnapshot(
            11, 0.55, new Vector3(5.5f, 0f, 0f))));

        // Duplicate tick phải bị loại.
        Assert.IsFalse(buffer.Add(new PositionSnapshot(
            11, 0.55, new Vector3(99f, 0f, 0f))));

        // Server now 0.70 - delay 0.15 = render time 0.55.
        Assert.IsTrue(buffer.TrySample(
            0.70, 0.15, out Vector3 position,
            out bool starved));

        Assert.That(position.x,
            Is.EqualTo(5.5f).Within(0.0001f));
        Assert.IsFalse(starved);
    }

    [Test]
    public void BufferStarvation_FreezesAtLatestSnapshot()
    {
        var buffer = new RemoteSnapshotBuffer();
        buffer.Add(new PositionSnapshot(
            10, 0.50, new Vector3(5f, 0f, 0f)));
        buffer.Add(new PositionSnapshot(
            11, 0.55, new Vector3(6f, 0f, 0f)));

        // Render time = 1.0 - 0.1 = 0.9, vượt snapshot mới nhất.
        Assert.IsTrue(buffer.TrySample(
            1.0, 0.10, out Vector3 p, out bool starved));

        Assert.That(p.x, Is.EqualTo(6f));
        Assert.IsTrue(starved);
    }
}
```

Unit test chứng minh **hành vi nội suy/đóng băng** của một buffer nhỏ, chưa chứng minh thời gian mạng thật hay server correctness. Cần Play Mode/integration tests với transport, time synchronization, scene lifecycle và server build thực tế.

### 7.3. Checklist kiểm chứng luồng multiplayer

- Local player nhận input ngay ở RTT cao; authoritative correction không tạo teleport nhỏ lặp lại hoặc ghost hitbox.
- Remote player không giật khi gói đến đảo thứ tự; snapshot cũ/duplicate không kéo vị trí lùi.
- Mất vài snapshot không làm client crash; khi buffer starved, chính sách freeze/bounded extrapolation hiển thị rõ.
- Mất delta base không biến dữ liệu thành vị trí sai; keyframe/resync phục hồi được.
- Sự kiện item pickup/inventory không mất hoặc áp hai lần sau retry/reconnect.
- Server không chấp nhận speed hack, fire-rate vượt ngưỡng hoặc thao tác không thuộc player ID được cấp quyền.
- Mobile app pause/resume hoặc chuyển Wi-Fi/cellular không giữ trạng thái “connected” giả.
- Disconnect khi đang load scene, chết/respawn hoặc despawn prefab không để event subscriber/Transform cũ.
- Reconnect nhận full state mới, reset clock/interpolation/prediction; xử lý hết phiên hợp lý.
- Sau nhiều chu kỳ reconnect, không tăng vô hạn buffer, event listeners, AudioSource, GameObject hoặc native memory.
- Chạy Dedicated Server/Host theo kiến trúc định phát hành và test trên thiết bị đích, không chỉ LAN/Editor.

## 8. Bài thực hành: xử lý giật vị trí và mất kết nối trong co-op

### 8.1. Dữ kiện

Game Unity co-op 3D `ForestRaid` dùng server authoritative. Server mô phỏng **60 ticks/giây**, phát snapshot vị trí remote player **20 lần/giây**. Client render mục tiêu **60 FPS**. Phép thử mạng cho thấy:

- RTT trung vị **90 ms**; độ trễ một chiều thực tế **không được đo trực tiếp**.
- Một đoạn có jitter delay xấp xỉ **±35 ms** theo profile test.
- Trong 200 gói snapshot dự kiến, **5 gói không tới trong cửa sổ đo**; giả định không có gói đến muộn được tính bù.
- Remote interpolation buffer dùng delay **120 ms**.
- Client có ước lượng server time hiện tại **10,250 giây** và nhận hai snapshot hợp lệ ở **10,100 s** và **10,150 s**.
- Local player có input history đến tick **304**; server vừa xác nhận trạng thái sau input tick **301**.
- Sau mất mạng **4 giây**, transport kết nối lại nhưng client vẫn giữ snapshot và clock offset của session cũ.
- Nhân vật remote di chuyển đều **4 m/s** trong một đoạn không va chạm, chỉ để tính độ lệch biểu kiến do interpolation delay.

**Yêu cầu:**

1. Tính chu kỳ gửi snapshot, render frame và tick server; ba nhịp này có giống nhau không?
2. Từ RTT trung vị 90 ms, có thể kết luận one-way latency chính xác 45 ms không? Vì sao?
3. Tính tỷ lệ gói không tới từ 5/200. Có thể dùng tỷ lệ này để khẳng định không có burst loss không?
4. Với delay 120 ms, client cố hiển thị mốc server time nào? Nếu có snapshot tại 10,100 và 10,150 s, vị trí nên được nội suy thế nào?
5. Tính độ lùi vị trí biểu kiến (mét) khi remote di chuyển đều 4 m/s và client cố tình hiển thị chậm 120 ms, dưới giả định chuyển động thẳng.
6. Khi nhận authoritative state đến tick 301, client phải xử lý lịch sử input tick 302–304 ra sao?
7. Client reconnect sau 4 giây nhưng giữ buffer/clock cũ: điều gì có thể xảy ra và quy trình sửa là gì?
8. Nêu ít nhất sáu test có bao phủ jitter, loss/reorder, critical event, scene reload và mobile reconnect.

### 8.2. Tự đối chiếu

**Câu 1.** Snapshot rate 20 Hz ⇒ `1000/20 = 50 ms` giữa các snapshot theo lịch server. Render 60 FPS ⇒ khoảng `16,67 ms/frame`. Server tick 60 Hz ⇒ khoảng `16,67 ms/tick`. Tick và render có cùng con số mục tiêu nhưng là **hai đồng hồ khác nhau**, không có bảo đảm luôn trùng thời điểm.

**Câu 2.** `90/2 ≈ 45 ms` chỉ là ước lượng khi đường hai chiều gần đối xứng và server xử lý phản hồi nhanh; one-way thực chưa được đo, không được báo “chính xác 45 ms”.

**Câu 3.** `5/200 × 100% = 2,5%` mất trong cửa sổ đo. Tỷ lệ trung bình này không cho biết 5 gói bị mất rải đều hay mất liên tiếp; cần đo **burst length**.

**Câu 4.** Render server time mục tiêu là `10,250 - 0,120 = 10,130 s`. Vị trí nằm giữa hai snapshot 10,100 và 10,150 với hệ số `(10,130 - 10,100)/(10,150 - 10,100) = 0,6`: dùng `Vector3.Lerp(p100, p150, 0.6f)`. Nếu không có đủ dữ liệu bao quanh thời điểm render, áp chính sách buffer starved/freeze thích hợp.

**Câu 5.** 120 ms = 0,12 s; với 4 m/s, độ lùi tương đương `4 × 0,12 = 0,48 m` theo giả định thẳng đều. Đây là **độ trễ hiển thị có chủ đích**, không phải sai số do mạng đo trực tiếp.

**Câu 6.** So authoritative state tick 301 với predicted state của tick 301. Nếu có sai lệch đáng kể, restore state server tick 301 rồi **replay input 302, 303, 304** theo thứ tự. Không so tick 301 với client tick 304 và gọi đó là chênh lệch của cùng thời điểm.

**Câu 7.** Buffer cũ và đồng hồ lệch epoch có thể làm remote player đứng yên, nhảy sai, bỏ snapshot mới vì `lastRenderedTime` lớn hơn timestamp session mới hoặc dùng state không thuộc world hiện tại. Cần xác thực reconnect, nhận **full authoritative state**, đồng bộ lại server time/session generation, reset snapshots/prediction history, bind lại GameObject và chỉ mở input khi sẵn sàng.

**Câu 8.** Ví dụ: (a) RTT cao kiểm tra local prediction; (b) jitter ±35 ms kiểm tra buffer underrun; (c) 5% random loss và 300–500 ms burst loss; (d) reorder/duplicate snapshots không làm lùi vị trí; (e) item pickup retry không nhân đôi inventory; (f) kill/pause app, Wi-Fi ↔ cellular, reconnect hợp lệ/hết hạn; (g) unload–load scene lúc snapshot pending không giữ Transform cũ; (h) server authoritative từ chối input gian lận; (i) test Performance/GC trên Player build thiết bị đích.

### 8.3. Tiêu chí hoàn thành

- Phân biệt được **RTT, one-way latency, jitter, loss, reordering và disconnect**, ghi metrics phù hợp.
- Thiết kế server-authoritative với input ticks và **client-side prediction/reconciliation** cho local player.
- Dùng **snapshot interpolation theo server time** cho remote player, xử lý duplicate/out-of-order và buffer starvation.
- Chọn reliability/ack/idempotency đúng loại dữ liệu, không gửi mọi trạng thái qua một kênh reliable ordered.
- Có state machine disconnect/reconnect, timeout hợp lý và quy trình **full resync** sau kết nối lại.
- Test các profile mạng bất lợi trên build thực và đánh giá cả tính đúng gameplay lẫn độ mượt hiển thị.

**Kết quả cần đạt:** người học xử lý được độ trễ, jitter, mất gói và ngắt kết nối trong game multiplayer Unity bằng cách tách thời gian server, simulation và render; biết dùng prediction, reconciliation, interpolation và cơ chế reliability phù hợp, đồng thời khôi phục session an toàn và kiểm chứng hành vi bằng network simulation cùng Player build trên thiết bị đích.
