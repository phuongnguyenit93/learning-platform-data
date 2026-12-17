# Áp dụng interpolation, prediction và reconciliation theo nhu cầu

## 1. Bài toán multiplayer: dữ liệu đến trễ nhưng hình ảnh phải liên tục

Trong game Unity chơi qua mạng, `GameObject` của hai người chơi không thể có trạng thái giống hệt nhau ở mọi máy tại mọi thời điểm. Dữ liệu cần đi qua mạng, chịu **độ trễ (latency)**, **dao động thời gian đến (jitter)**, mất gói và sự khác biệt giữa các vòng cập nhật. Ngay cả khi cả hai máy đều chạy 60 FPS, server có thể mô phỏng ở 30 ticks/giây và chỉ gửi snapshot 20 lần/giây.

Giả sử một nhân vật đang chạy từ điểm A sang B. Nếu client chỉ thay `transform.position` khi gói tin tới, nhân vật khác có thể **nhảy 20 lần mỗi giây** thay vì di chuyển liên tục. Nếu client chờ server xác nhận từng nút bấm trước khi di chuyển nhân vật của chính mình, người chơi có thể cảm thấy điều khiển **nặng và trễ**. Nếu client tự quyết mọi thứ, hai máy lại dễ bất đồng về vị trí hoặc bị gian lận.

Ba kỹ thuật có mục tiêu khác nhau:

- **Interpolation (nội suy):** hiển thị trạng thái **giữa những snapshot đã biết**, thường dùng cho nhân vật **không do máy hiện tại điều khiển**.
- **Client-side prediction (dự đoán phía client):** mô phỏng ngay input **của người chơi cục bộ** để phản hồi trước khi server trả lời.
- **Server reconciliation (đối soát với server):** khi nhận trạng thái authoritative, sửa sai khác bằng cách áp trạng thái server tại tick đã xác nhận rồi **phát lại các input chưa được xác nhận**.

Bài thuộc chương **Trò chơi nhiều người** trong module `GAME_UNITY`: phát triển Unity với Scene, GameObject và Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Các ví dụ dưới đây **độc lập thư viện truyền tin** để tập trung vào nguyên lý; khi áp dụng với Netcode for GameObjects, Netcode for Entities hoặc giải pháp khác, cần nối vào network tick, ownership và serialization của **phiên bản package đang dùng**.

Sau bài này, bạn sẽ:

1. Chọn kỹ thuật theo **loại đối tượng, mức cạnh tranh, độ trễ và yêu cầu công bằng**.
2. Phân biệt **render frame**, **simulation tick**, **snapshot tick**, RTT và buffer nội suy.
3. Viết interpolation cho remote proxy không phụ thuộc thứ tự nhận gói.
4. Tổ chức input history, authoritative acknowledgement và replay cho owner prediction.
5. Kiểm soát teleport, packet loss, jitter, resync, collision và hiệu ứng phụ không được phát lại.
6. Lập ma trận thử nghiệm có latency/jitter/loss và đo sai số cùng chi phí CPU/băng thông.

## 2. Trước hết chọn ai có quyền quyết định trạng thái

Ở mô hình **authoritative server**, server giữ trạng thái gameplay đáng tin cậy; client gửi **ý định điều khiển** như hướng di chuyển, nhấn nhảy hoặc bắn. Client không được tự tuyên bố “tôi đã đến vị trí X” rồi buộc server chấp nhận.

```mermaid
sequenceDiagram
    participant C as Client (owner)
    participant S as Authoritative server
    participant R as Client khác (remote viewer)
    C->>C: Nhận input tick 100, dự đoán di chuyển
    C->>S: Input {tick:100, move:(1,0)}
    S->>S: Kiểm tra input, mô phỏng tick 100
    S-->>C: State {ackTick:100, position:...}
    S-->>R: Snapshot {serverTick:100, position:...}
    C->>C: Reconcile + replay input chưa ACK
    R->>R: Buffer snapshot, nội suy lúc render
```

| Loại dữ liệu | Nguồn quyết định | Client có thể làm gì? |
| --- | --- | --- |
| Input hướng di chuyển | Client **đề nghị**, server kiểm tra | Đọc input ngay, gửi cùng tick/sequence, dự đoán phản hồi. |
| Vị trí gameplay cuối cùng | Server | Chủ sở hữu local dự đoán tạm; remote render state từ server. |
| HP, damage, vật phẩm, currency | Server theo thiết kế multiplayer có cạnh tranh | Hiển thị phản hồi UI dự đoán có thể có rollback; không tự ghi nhận phần thưởng. |
| Hiệu ứng bước chân/VFX/âm thanh cục bộ | Client có thể phát tức thì | Đánh dấu sự kiện và tránh phát trùng khi xác nhận/replay. |
| Việc trúng đạn/va chạm có ảnh hưởng kết quả | Server (hoặc thẩm quyền được thiết kế rõ) | Gửi ý định, hiển thị feedback có kiểm soát, nhận kết luận authoritative. |
| Remote character pose | Snapshot từ server | Nội suy và render; thường không cần prediction toàn diện. |

**Authority khác ownership.** Một object do client “sở hữu” để gửi input không có nghĩa client được quyền sửa trực tiếp HP, inventory hoặc position authoritative. Một số kiến trúc là host/listen-server hoặc dùng authority chuyển giao, nhưng nguyên tắc phải được định nghĩa rõ với từng loại dữ liệu.

## 3. Bốn mốc thời gian không được đánh đồng

| Đồng hồ | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Render frame** | Màn hình 60 Hz, `Update`/`LateUpdate` | Tạo hình ảnh mượt; một render frame có thể không trùng một simulation tick. |
| **Unity physics step** | `Time.fixedDeltaTime = 0,02 s` | Vòng mô phỏng vật lý Unity; có thể chạy 0, 1 hoặc nhiều lần cho mỗi render frame. |
| **Network simulation tick** | Server 30 Hz → 33,33 ms/tick | Đánh số input/state có thứ tự, dùng prediction và reconciliation. |
| **Snapshot send rate** | Server gửi 20 snapshots/giây → 50 ms/lần | Quyết định độ thưa dữ liệu remote; có thể thấp hơn simulation rate. |

**Đừng mặc định `FixedUpdate` chính là network tick.** Nếu netcode chạy 30 Hz trong khi physics là 50 Hz, phải có cơ chế chuyển đổi/tích hợp được thiết kế. Ví dụ C# ở phần sau yêu cầu host gọi `OnLocalTick` đúng **một lần cho mỗi network tick**, không tự suy tick từ `Time.frameCount` hoặc một lần `Update`.

### RTT, one-way latency và jitter

- **RTT (round-trip time):** thời gian một lượt đi và một lượt về. Với đường mạng tương đối đối xứng, one-way latency có thể gần RTT/2, nhưng đây chỉ là **xấp xỉ**, không phải giá trị luôn chính xác.
- **Jitter:** thời gian đến giữa các gói dao động; snapshot gửi đều 50 ms chưa chắc client nhận đều 50 ms.
- **Packet loss:** một snapshot không tới, đến rất muộn hoặc bị thay thế. Với một số transport, delivery guarantee và thứ tự được xử lý khác nhau.
- **Clock offset/drift:** đồng hồ cục bộ không cùng thời điểm với đồng hồ server; cần dùng network time/tick synchronization hoặc mô hình ước lượng server tick.

Ví dụ giả định: RTT = **120 ms**, snapshot gửi mỗi **50 ms**, jitter đến có thể dao động ±20 ms. Nếu render remote ngay tại tick mới nhất, đôi lúc không có snapshot tiếp theo để nối hình. Một buffer nội suy **100–150 ms** (2–3 snapshot intervals) có thể giúp che jitter, nhưng đổi lại remote nhìn **trễ hơn thực tại**. Đây là **điểm bắt đầu thử nghiệm**, không phải độ trễ chuẩn của mọi game.

## 4. Chọn kỹ thuật theo nhu cầu, không áp một mẫu cho mọi đối tượng

| Gameplay / đối tượng | Giải pháp thường đủ | Khi nào cần thêm? |
| --- | --- | --- |
| Game turn-based, cờ bàn, quiz | Gửi lệnh/trạng thái authoritative theo lượt | Ít khi cần prediction vị trí; UI transition có thể nội suy hình ảnh. |
| NPC/remote players trong co-op chậm | Snapshot + interpolation | Giới hạn extrapolation nếu mạng xấu, xử lý teleport. |
| Người chơi chính của game action | Local prediction + reconciliation | Có thể cần visual correction smoothing và cơ chế chống gian lận. |
| Đạn/hit-scan cạnh tranh | Server validation, đôi khi lag compensation | Prediction VFX chỉ là feedback; hit detection phải dùng lịch sử/timing đúng. |
| Vật lý nhiều Rigidbody tương tác | Server-authoritative state + smoothing hoặc giải pháp prediction chuyên biệt | Vật lý khó replay nhất quán; cân nhắc framework có physics prediction. |
| Xe đua tốc độ cao | Local steering prediction + correction, remote interpolation | Bảo đảm simulation/collision và camera ổn khi correction. |
| VFX, ambience, animation không quyết định gameplay | Triggers/clock và interpolation đơn giản | Tránh truyền state mỗi frame nếu có thể đồng bộ bằng sự kiện. |
| Inventory, score, quest | State replication/RPC/sự kiện | Không cần motion prediction chỉ vì game là multiplayer. |

**Không nên prediction mọi object:** replay hàng trăm Rigidbody có thể làm CPU tăng, kéo theo sai lệch mô phỏng và bug khó giải thích. Ưu tiên prediction cho những hành động **cần phản hồi ngay** và có hàm simulation có thể chạy lại đủ nhất quán.

## 5. Interpolation cho nhân vật từ xa

Server gửi hai snapshot đã biết:

```text
Snapshot A: tick 100, position x = 10,0 m
Snapshot B: tick 102, position x = 10,6 m
Render tại tick 101:
    alpha = (101 - 100) / (102 - 100) = 0,5
    x = 10,0 + (10,6 - 10,0) × 0,5 = 10,3 m
```

Với vị trí vector, dùng `Vector3.Lerp(a, b, alpha)`. Với hướng quay, dùng `Quaternion.Slerp` hoặc `Quaternion.Lerp` theo nhu cầu. Khi alpha nằm trong [0,1], đây là **interpolation**; khi tính vượt snapshot mới nhất, đó đã là **extrapolation**.

```mermaid
flowchart LR
    N100[Server snapshot tick 100] --> Buffer[Buffer theo server tick]
    N102[Server snapshot tick 102] --> Buffer
    Clock[Ước lượng server tick] --> Delayed[Render tick = server tick - delay]
    Delayed --> Buffer
    Buffer --> Lerp[Interpolate proxy Transform]
    Lerp --> Display[Remote player render mượt]
```

### 5.1. Snapshot buffer cần làm gì?

1. Giữ snapshot theo **server tick/timestamp**, không theo thứ tự gói đến.
2. Bỏ bản trùng tick, xử lý gói đến muộn và **giới hạn dung lượng buffer**.
3. Render tại `estimatedServerTick - interpolationDelayTicks`.
4. Nếu không có snapshot mới hơn để nội suy, chọn **giữ state mới nhất** hoặc extrapolate **trong giới hạn thời gian** theo chính sách.
5. Nếu vị trí thay đổi quá lớn do teleport/respawn, **snap** hoặc xử lý transition đặc biệt; không kéo nhân vật xuyên bản đồ bằng Lerp.

### 5.2. Ví dụ C#: remote proxy position interpolation

Mã sau không phụ thuộc thư viện network. Network adapter gọi `PushSnapshot` khi nhận snapshot hợp lệ và gọi `RenderAtServerTick` trong đường render với **server tick đã đồng bộ**.

#### `RemotePositionInterpolator.cs`

```csharp
using System.Collections.Generic;
using UnityEngine;

public struct RemotePositionSnapshot
{
    public int Tick;
    public Vector3 Position;

    public RemotePositionSnapshot(int tick, Vector3 position)
    {
        Tick = tick;
        Position = position;
    }
}

public sealed class RemotePositionInterpolator : MonoBehaviour
{
    [SerializeField, Min(1)] private int interpolationDelayTicks = 3;
    [SerializeField, Min(0.1f)] private float teleportDistance = 6f;

    private const int MaxBufferedSnapshots = 32;
    private readonly List<RemotePositionSnapshot> buffer =
        new List<RemotePositionSnapshot>(MaxBufferedSnapshots);

    public void PushSnapshot(RemotePositionSnapshot snapshot)
    {
        if (snapshot.Tick < 0) return;

        // Cần validate vị trí trước hoặc tại network boundary.
        if (!IsFinite(snapshot.Position)) return;

        // Tránh nhận gói cũ hơn dữ liệu đầu buffer đã giữ.
        if (buffer.Count > 0 && snapshot.Tick < buffer[0].Tick)
            return;

        int insertAt = 0;
        while (insertAt < buffer.Count &&
               buffer[insertAt].Tick < snapshot.Tick)
            insertAt++;

        if (insertAt < buffer.Count &&
            buffer[insertAt].Tick == snapshot.Tick)
            buffer[insertAt] = snapshot; // Thay bản trùng tick.
        else
            buffer.Insert(insertAt, snapshot);

        while (buffer.Count > MaxBufferedSnapshots)
            buffer.RemoveAt(0);
    }

    // Host gọi ở LateUpdate/render phase với estimatedServerTick
    // tăng liên tục theo thời gian server, không dùng Time.frameCount.
    public void RenderAtServerTick(float estimatedServerTick)
    {
        if (buffer.Count == 0) return;

        float renderTick =
            estimatedServerTick - interpolationDelayTicks;

        if (renderTick <= buffer[0].Tick)
        {
            transform.position = buffer[0].Position;
            return;
        }

        for (int i = 1; i < buffer.Count; i++)
        {
            var a = buffer[i - 1];
            var b = buffer[i];
            if (renderTick > b.Tick) continue;

            // Không interpolate qua cú dịch chuyển đột ngột.
            if ((b.Position - a.Position).sqrMagnitude >
                teleportDistance * teleportDistance)
            {
                transform.position = renderTick < b.Tick
                    ? a.Position : b.Position;
                return;
            }

            float alpha = Mathf.InverseLerp(
                a.Tick, b.Tick, renderTick);
            transform.position =
                Vector3.Lerp(a.Position, b.Position, alpha);
            return;
        }

        // Hết snapshot để nội suy: hold, KHÔNG extrapolate vô hạn.
        transform.position = buffer[buffer.Count - 1].Position;
    }

    public void ResetForTeleport(RemotePositionSnapshot snapshot)
    {
        buffer.Clear();
        if (snapshot.Tick >= 0 && IsFinite(snapshot.Position))
        {
            buffer.Add(snapshot);
            transform.position = snapshot.Position;
        }
    }

    private static bool IsFinite(Vector3 position)
    {
        return !float.IsNaN(position.x) &&
               !float.IsNaN(position.y) &&
               !float.IsNaN(position.z) &&
               !float.IsInfinity(position.x) &&
               !float.IsInfinity(position.y) &&
               !float.IsInfinity(position.z);
    }
}
```

**Thiết lập thử nghiệm:** tạo một RemotePlayer Prefab có mesh/sprite, thêm script này. Giả lập các gói snapshot tick 100, 101, 102... có position tăng đều. Network adapter có đồng hồ ước lượng server tick (ví dụ `125,4`), gọi `RenderAtServerTick(125.4f)`. Với delay 3 ticks, thời điểm render là khoảng tick 122,4.

**Lưu ý của demo:**

- Chỉ dùng cho **visual proxy không có quyền authoritative physics**. Nếu một Rigidbody dynamic đang chịu lực/va chạm, đừng vừa cho engine tích phân vừa ghi `transform.position` từ interpolation. Có thể nội suy **visual child** hoặc dùng đường netcode/physics sync phù hợp.
- Đoạn code giữ tối đa 32 snapshots và quét tuyến tính; đủ cho minh họa. Với hàng trăm proxy cần profile GC, CPU, chính sách trim, thời điểm interpolation và có thể dùng ring buffer.
- Trên **packet gap**, interpolation từ tick 100 sang 104 có thể che thiếu gói, nhưng nếu độ trễ quá lớn, chuyển động trở nên chậm hoặc đứng lại. Chính sách hold thay vì extrapolate là lựa chọn an toàn cho demo.
- Biến `estimatedServerTick` là **giả thiết do network adapter cung cấp**. Dùng trực tiếp `Time.time / tickDuration` trên client khi chưa đồng bộ clock sẽ làm renderTick lệch server.
- `ResetForTeleport` là API rõ ràng khi nhận respawn/teleport kèm flag authoritative, tốt hơn dựa duy nhất vào ngưỡng khoảng cách.

## 6. Interpolation delay: độ mượt đổi lấy độ trễ hiển thị

Tại tick rate 20 Hz, mỗi tick dài 50 ms:

| Buffer delay | Thời gian giữ lại | Lợi ích/rủi ro |
| --- | ---: | --- |
| 0 tick | 0 ms | Thường hết dữ liệu để nội suy; dễ đứng hình khi jitter. |
| 1 tick | 50 ms | Phản hồi remote nhanh nhưng cần mạng ổn định. |
| 2 tick | 100 ms | Có cơ hội che jitter vừa phải, remote trễ thêm. |
| 3 tick | 150 ms | Mượt hơn khi packet arrival không đều, nhưng vị trí remote lùi hơn. |
| 4 tick | 200 ms | Chịu jitter cao hơn nhưng làm cảm giác combat chậm; không luôn phù hợp. |

**Không chọn delay bằng cách lấy nguyên RTT**: RTT bao gồm cả lượt đi/về; interpolation delay được chọn từ tần suất gửi snapshot, jitter, thời gian đến và chính sách hiển thị. Một số framework có **adaptive interpolation delay** dựa trên network timing; muốn dùng phải test rằng nó không làm remote “giật lùi” khi buffer thay đổi nhanh.

### Extrapolation chỉ nên có giới hạn

Khi thiếu snapshot tiếp theo, có thể ước lượng:

```text
predictedPosition = latestPosition +
                    latestVelocity × min(timeAhead, maxExtrapolationTime)
```

Đây là **extrapolation**, khác client-side prediction bằng input của chủ sở hữu. Đối tượng từ xa không có đầy đủ input tương lai, va chạm hoặc quyết định AI, nên extrapolate lâu sẽ làm nhân vật chạy xuyên tường. Giới hạn khoảng 50–100 ms có thể là điểm khởi đầu để thử trong game phù hợp, nhưng phải đo sai số và snap/correction. Một game bắn súng cạnh tranh có thể chọn **không extrapolate vị trí authoritative** để tránh hiển thị sai đáng kể.

## 7. Prediction: phản hồi input của chủ sở hữu trước server

Trong mô hình server-authoritative, người chơi bấm nút đi phải tại tick 100. Nếu client chờ RTT 120 ms để nhận phản hồi rồi mới dịch chuyển Player, cảm giác điều khiển rất trễ. Với **client-side prediction**, client:

1. Lấy input ở tick 100.
2. Gửi input có **tick/sequence** tới server.
3. Chạy cùng một hàm simulation **ngay trên client**, hiển thị kết quả dự đoán.
4. Lưu input và trạng thái dự đoán vào **history** theo tick.
5. Khi nhận authoritative state và ACK tick 100, so với predicted state tại tick tương ứng.
6. Nếu khác, đặt state server làm gốc và **replay input tick 101, 102, ... chưa được xác nhận**.

```mermaid
sequenceDiagram
    participant P as Predicting client
    participant A as Server
    P->>P: Tick 100 predict x=0.25
    P->>P: Tick 101 predict x=0.50
    P->>P: Tick 102 predict x=0.75
    P-->>A: Inputs 100,101,102
    A->>A: Authoritative state tick 100 x=0.20
    A-->>P: ACK tick 100, x=0.20
    P->>P: Reset x=0.20 at tick 100
    P->>P: Replay 101: x=0.45; 102: x=0.70
```

**Điều khác biệt:** reconciliation **không đơn giản kéo client về vị trí mới nhất server vừa gửi**. Vì server trả lời chậm hơn local prediction, phải lấy đúng **tick của ACK** và phát lại các input xảy ra sau đó. Nếu chỉ ghi `transform.position = serverPosition` ở mọi packet, nhân vật owner sẽ liên tục bị kéo về quá khứ.

### Input history cần lưu tối thiểu

| Dữ liệu | Ví dụ | Lý do |
| --- | --- | --- |
| Tick/sequence | 100, 101, 102 | Căn đúng state server với lịch sử dự đoán. |
| Input đã chuẩn hóa | Hướng đi, nhảy, nút hành động | Chạy lại đúng hành động chưa ACK. |
| Predicted state tại tick | Position, velocity, grounded, cooldown nếu liên quan | So sai khác và debug. |
| Simulation parameters | Speed, tick delta, movement mode | Replay đúng logic; tránh giá trị thay theo thời gian thực. |
| Pending event identity | Input sequence + event ID | Tránh phát lại SFX/VFX/RPC khi replay. |

**Không đủ** nếu history chỉ lưu vị trí nhưng không lưu input. Khi server trả về một state cũ, client không thể tái tạo trạng thái hiện tại chỉ từ một điểm trong quá khứ.

## 8. Ví dụ C#: hàm simulation chung, không phụ thuộc mạng

Để dễ hiểu và kiểm thử, ví dụ dùng nhân vật **kinematic trên mặt phẳng XZ**, không có lực, va chạm, trọng lực hay physics engine. Client và server gọi **cùng một hàm tính** với tick delta cố định.

### `SimpleMoveProtocol.cs`

```csharp
using UnityEngine;

public struct MoveInput
{
    public int Tick;
    public Vector2 Direction;

    public MoveInput(int tick, Vector2 direction)
    {
        Tick = tick;
        Direction = direction;
    }
}

public struct MoveState
{
    // Tick của input cuối cùng đã được áp dụng để ra state này.
    public int Tick;
    public Vector3 Position;

    public MoveState(int tick, Vector3 position)
    {
        Tick = tick;
        Position = position;
    }
}

public static class SimpleMoveSimulation
{
    public const int TickRate = 30;
    public const float TickSeconds = 1f / TickRate;
    public const float SpeedMetersPerSecond = 5f;

    public static Vector3 Step(
        Vector3 previous, Vector2 rawInput)
    {
        // Giới hạn đường chéo; không cho client gửi vector vô hạn.
        Vector2 direction = Vector2.ClampMagnitude(rawInput, 1f);
        return previous +
            new Vector3(direction.x, 0f, direction.y) *
            SpeedMetersPerSecond * TickSeconds;
    }

    public static bool InputIsFinite(Vector2 input)
    {
        return !float.IsNaN(input.x) &&
               !float.IsNaN(input.y) &&
               !float.IsInfinity(input.x) &&
               !float.IsInfinity(input.y);
    }
}
```

Hai hàm ở đây là **thuật toán thuần dữ liệu**: không đọc `Transform`, `Time.deltaTime` hay `Physics.Raycast`, không phát âm thanh và không gửi RPC. Điều đó giúp replay rõ ràng. Hãy giữ version, speed và tick delta **tương thích giữa client/server**; khi thay đổi thông số nhân vật, server cần gửi/truyền thông tin có hiệu lực tại tick tương ứng.

**Giới hạn về tính quyết định (determinism):** cùng code float trên client và server **không đảm bảo tuyệt đối bit-for-bit** giữa mọi CPU/graphics/runtime. Với simulation kinematic đơn giản, sai khác thường dễ quản lý bằng reconciliation. Với game cần đồng bộ chính xác, cân nhắc fixed-point/quantization, architecture deterministic hoặc framework prediction có xử lý vật lý/rollback chuyên biệt.

## 9. Ví dụ C#: authoritative server xử lý input theo tick

Ở server, client chỉ gửi `MoveInput`, còn server quyết định position mới. Mẫu dưới minh họa **một player session** và **input liên tục, đúng thứ tự**, không phải một máy chủ sản xuất hoàn chỉnh.

### `ServerMoveProcessor.cs`

```csharp
using UnityEngine;

public sealed class ServerMoveProcessor
{
    public int LastProcessedTick { get; private set; } = -1;
    public Vector3 Position { get; private set; }

    public ServerMoveProcessor(Vector3 startPosition)
    {
        Position = startPosition;
    }

    public bool TryProcess(MoveInput input, out MoveState state)
    {
        state = new MoveState(LastProcessedTick, Position);

        // Demo yêu cầu tick bắt đầu tại 0, không bỏ tick.
        if (input.Tick != LastProcessedTick + 1 ||
            !SimpleMoveSimulation.InputIsFinite(input.Direction))
            return false;

        Position = SimpleMoveSimulation.Step(
            Position, input.Direction);
        LastProcessedTick = input.Tick;
        state = new MoveState(LastProcessedTick, Position);
        return true;
    }
}
```

**Cần bổ sung trước khi dùng trong game thật:**

- Network transport có thể làm mất hoặc đảo thứ tự input. Server phải có **input queue theo tick**, giới hạn thời gian chờ, chính sách input bị thiếu và cơ chế ACK/redundancy. Mẫu đơn giản trả false khi mất tick **không được dùng nguyên xi** trên mạng mất gói vì sẽ khiến nhân vật kẹt.
- **Ownership/session validation:** gói input chỉ được điều khiển player thuộc kết nối hợp lệ, không tin client tự gửi player ID bất kỳ.
- **Rate limit và chống gian lận:** tick hợp lệ theo server clock, không chấp nhận flood nhiều input trong một tick hoặc tick tương lai quá xa; clamp hướng đi, kiểm tra hành động, tốc độ, cooldown và va chạm.
- **Collision/ability:** server không chỉ cập nhật position bằng phép cộng nếu game có tường, độ dốc, nhảy hoặc khả năng đẩy. Simulation authoritative phải xử lý các quy tắc này và gửi state đủ để reconcile.
- Tick `int` của demo dùng cho phiên thử ngắn. Trận kéo dài, reconnect và wrap-around cần chiến lược sequence/tick hoặc epoch/`uint` phù hợp.

## 10. Ví dụ C#: owner prediction và reconciliation bằng ring buffer

Mẫu `OwnerMovePredictor` lưu **256 input + state gần nhất**. Network adapter phải gọi:

- `OnLocalTick(input)` một lần mỗi tick theo lịch network tick, và gửi **đúng input này** tới server.
- `OnAuthoritativeState(state)` khi nhận ACK/state của chính player từ server.
- `ApplyFullResync(state)` khi cần tái đồng bộ toàn phần (ví dụ history đã bị ghi đè hoặc server yêu cầu reset).

### `OwnerMovePredictor.cs`

```csharp
using UnityEngine;

public sealed class OwnerMovePredictor : MonoBehaviour
{
    private const int HistoryCapacity = 256;
    private const float CorrectionTolerance = 0.002f;

    private readonly MoveInput[] inputHistory =
        new MoveInput[HistoryCapacity];
    private readonly MoveState[] stateHistory =
        new MoveState[HistoryCapacity];

    private Vector3 predictedPosition;
    private int latestTick = -1;
    private int lastAcknowledgedTick = -1;
    private bool needsResync;

    public bool NeedsResync => needsResync;

    private void Awake()
    {
        predictedPosition = transform.position;
    }

    // Host đảm bảo đúng một lần/tick, tick bắt đầu bằng 0.
    public void OnLocalTick(MoveInput input)
    {
        if (needsResync) return;
        if (input.Tick != latestTick + 1 ||
            !SimpleMoveSimulation.InputIsFinite(input.Direction))
        {
            RequestResync("Local tick bị nhảy hoặc input không hợp lệ");
            return;
        }

        predictedPosition = SimpleMoveSimulation.Step(
            predictedPosition, input.Direction);
        int slot = input.Tick % HistoryCapacity;
        inputHistory[slot] = input;
        stateHistory[slot] =
            new MoveState(input.Tick, predictedPosition);
        latestTick = input.Tick;

        // Demo kinematic; physics dynamic cần đường apply khác.
        transform.position = predictedPosition;
    }

    public void OnAuthoritativeState(MoveState serverState)
    {
        if (needsResync ||
            serverState.Tick <= lastAcknowledgedTick ||
            serverState.Tick > latestTick)
            return;

        int slot = serverState.Tick % HistoryCapacity;
        if (latestTick - serverState.Tick >= HistoryCapacity ||
            stateHistory[slot].Tick != serverState.Tick)
        {
            RequestResync("Authoritative tick ngoài lịch sử");
            return;
        }

        lastAcknowledgedTick = serverState.Tick;

        // Nếu lệch rất nhỏ, giữ prediction, tránh sửa liên tục.
        Vector3 predictedAtAck = stateHistory[slot].Position;
        if ((predictedAtAck - serverState.Position).sqrMagnitude <=
            CorrectionTolerance * CorrectionTolerance)
            return;

        Vector3 replayed = serverState.Position;
        for (int tick = serverState.Tick + 1;
             tick <= latestTick; tick++)
        {
            int historySlot = tick % HistoryCapacity;
            if (inputHistory[historySlot].Tick != tick)
            {
                RequestResync("Thiếu input history khi replay");
                return;
            }

            replayed = SimpleMoveSimulation.Step(
                replayed, inputHistory[historySlot].Direction);
            stateHistory[historySlot] =
                new MoveState(tick, replayed);
        }

        predictedPosition = replayed;
        transform.position = replayed;
    }

    public void ApplyFullResync(MoveState serverState)
    {
        // Network adapter chỉ gọi khi có full state hợp lệ từ server.
        if (serverState.Tick < 0) return;

        predictedPosition = serverState.Position;
        latestTick = serverState.Tick;
        lastAcknowledgedTick = serverState.Tick;
        needsResync = false;
        transform.position = serverState.Position;
        // Network tick sender phải tiếp tục tại serverState.Tick + 1.
    }

    private void RequestResync(string reason)
    {
        needsResync = true;
        Debug.LogWarning(
            $"Prediction cần full resync: {reason}", this);
        // Adapter gửi yêu cầu resync có xác thực tới server.
        // Không tự gọi Play/Spawn/award gameplay ở đây.
    }
}
```

### Điểm cần hiểu trong code

1. `latestTick` là input cuối cùng client đã mô phỏng; `lastAcknowledgedTick` là state server mới nhất đã xử lý.
2. `stateHistory[tick % 256]` chỉ đáng tin khi **tick lưu bên trong khớp** tick đang hỏi. Không đọc một slot chỉ dựa vào phép chia dư.
3. Nếu server gửi ACK tick quá cũ, history có thể đã bị ghi đè. Code **yêu cầu resync**, không cố replay trên dữ liệu khác phiên.
4. Replay **chỉ gọi hàm tính toán thuần**; không gọi `SpawnEffect`, `AudioSource.PlayOneShot`, `RPC` hoặc award XP lần nữa.
5. Correction ở demo ghi thẳng `transform.position` nên có thể tạo một cú snap nhìn thấy. Bản production nên tách **simulation transform** và **visual child** để làm mượt phần hình mà không làm sai authoritative state.
6. Code giả định một dòng tick liên tục, bắt đầu bằng 0, cùng speed/tick delta và không có physics. Nó không tích hợp transport, authentication, clock sync, server snapshots cho người khác hoặc input redundancy.

**Thận trọng về validation của server state:** dữ liệu nhận từ mạng phải được deserialize và kiểm tra hạn mức/tick/session, bao gồm giá trị NaN/Infinity. Mẫu tập trung vào reconciliation; một lớp network boundary đáng tin cậy phải xử lý trạng thái bất hợp lệ trước khi gọi `OnAuthoritativeState` hoặc `ApplyFullResync`.

## 11. Ví dụ số: tại sao replay đúng tick giảm “rubber-banding”

Tốc độ là **5 m/s**, mỗi network tick dài **0,05 giây** trong ví dụ toán học riêng (20 Hz), hướng đi luôn sang phải. Để minh họa rõ, giả sử position x ban đầu = 0:

| Tick | Client đã dự đoán | Server authoritative đến muộn | Sau replay |
| --- | ---: | ---: | ---: |
| 100 | 0,25 m | 0,20 m | Đặt gốc về 0,20 m tại tick 100. |
| 101 | 0,50 m | Chưa ACK | 0,20 + 0,25 = 0,45 m. |
| 102 | 0,75 m | Chưa ACK | 0,45 + 0,25 = 0,70 m. |

Client nhận ACK tick 100 khi đã chạy tới 102. Nếu đặt nhân vật hiện tại về **x = 0,20 m** rồi bỏ qua input 101–102, người chơi thấy nhân vật bị kéo lùi **0,55 m**. Nếu replay hai input chưa ACK, kết quả **x = 0,70 m**, cách dự đoán cũ chỉ **0,05 m**.

**Hai bộ số có mục đích khác nhau:** ví dụ số ở đây dùng **20 Hz**, còn code `SimpleMoveSimulation` dùng **30 Hz**. Muốn mô phỏng đúng bảng trong code, phải đổi tick rate ở cả client và server thành 20 Hz; không áp `0,25 m/tick` vào code 30 Hz rồi so. Sự nhất quán về tick delta là bắt buộc.

### Có cần reconcile mỗi khi khác một chút?

Với float quantization hoặc các rung động rất nhỏ, nhóm có thể chọn tolerance. Nhưng tolerance không được che một sai lệch tích lũy ngày càng lớn. Ghi **magnitude error** theo tick và kiểm tra drift dài hạn. Một ngưỡng 2 mm trong code chỉ minh họa: game đua xe, bắn súng, VR hoặc nhân vật lớn có cảm nhận sai khác khác nhau; phải đo và điều chỉnh theo sản phẩm.

## 12. Hình ảnh được làm mượt, nhưng gameplay phải giữ state đúng

Reconciliation sửa simulation state của local owner. Nếu mỗi correction trực tiếp teleport Camera/visual, người chơi thấy **giật/rubber-band**. Có thể cho **visual child** tiến dần tới simulation root với một tốc độ phù hợp:

```text
Simulation root: sửa ngay sau authoritative reconciliation
Visual child:   dùng interpolation/smoothing có giới hạn
Camera:         follow visual target theo chính sách
Hitbox / gameplay queries: dùng authoritative/predicted simulation state
```

Đừng làm mượt root gameplay rồi gửi kết quả mượt đó trở lại server làm “position mới”. Nếu smoothing tác động cả collider/hitbox, client có thể nhìn và tương tác tại một vị trí khác kết quả simulation. Với correction lớn hoặc teleport, phải **snap visual ngay**; nếu không, visual có thể đi xuyên tường trên đường lerp.

### Tránh phát hiệu ứng đôi khi replay

Một input nhảy tick 100 có thể kích hoạt VFX/SFX dự đoán. Khi client replay tick 100 hoặc nhận server event xác nhận, **không phát lại âm thanh đó như lần nhảy mới**.

Nên dùng **event identity** (player ID + sequence/tick + event type) và trạng thái:

- *Predicted event*: local hiển thị/phát một lần, chờ xác nhận.
- *Confirmed*: server chấp nhận, chỉ cập nhật trạng thái; không tạo bản âm thanh thứ hai.
- *Rejected*: thay đổi UI/VFX theo chính sách, không thưởng/damage giả.
- *Replay simulation*: chỉ cập nhật dữ liệu thuần, không gọi side effect.

Đối với những hiệu ứng không thể “thu hồi”, như âm đã phát ra loa, nên thiết kế phản hồi prediction không gây hiểu nhầm nghiêm trọng. Một game có thể cho phép tiếng bước chân local dự đoán nhưng không phát âm “đã hạ đối thủ” trước khi server xác nhận.

## 13. Physics và collision: nơi prediction khó nhất

Ví dụ toán học không xét va chạm; game Unity thật có `Rigidbody`, `CharacterController`, Animator root motion, slope, moving platform và những tác động từ đối tượng khác.

| Loại simulation | Mức độ phù hợp prediction thủ công | Điều phải xét |
| --- | --- | --- |
| Kinematic di chuyển trên mặt phẳng | Tốt cho bài học và game đơn giản | Tick delta, speed, input quantization, server validation. |
| CharacterController có vật cản cơ bản | Có thể nếu thiết kế đồng bộ rõ | Collision queries, bước nhảy/slope/step offset, state grounded. |
| Rigidbody dynamic với nhiều tương tác | Khó tái hiện đồng nhất giữa máy | Solver order, contacts, lực, physics timestep, state rollback. |
| Root-motion animation ảnh hưởng position | Cần đồng bộ animation state/normalized time | Không dự đoán từ vị trí đơn thuần nếu animation quyết định chuyển động. |
| Vehicle/physics network | Nên dùng kiến trúc/framework phù hợp | Input/state history, rollback, reconciliation, visual smoothing. |

**Không giả định Unity PhysX/Physics2D mặc nhiên deterministic bit-for-bit giữa client và server.** Kể cả cùng seed, thứ tự object/contact và floating-point có thể khác. Với game đòi prediction vật lý, ưu tiên một giải pháp có **rollback/resimulation pipeline** được hỗ trợ và profile chi phí trên thiết bị.

### Input nhảy và state có điều kiện

Khi prediction cho nhân vật nhảy, chỉ lưu `moveVector` là chưa đủ. Simulation cần biết `grounded`, vertical velocity, jump count, cooldown và collision state tại tick. Nếu server nói tick 100 không grounded, client không thể reconcile chính xác bằng cách chỉ thay X/Z position.

Một thiết kế tốt có:

- `InputCommand`: move, jump, dash và sequence/tick.
- `CharacterState`: position, velocity, grounded, ability state, cùng checksum/version khi cần.
- `Simulate(state, input, tickDelta)`: logic nhất quán, hạn chế side effects.
- `Present(state)`: cập nhật GameObject, Animator/Camera/VFX ở pha riêng.

## 14. Packet loss, input ordering và thiết kế snapshot thực tế

### 14.1. Input liên tục nhưng gói tin có thể mất

Trong code server demo, thiếu tick 101 khiến server từ chối tick 102. Điều này minh họa ràng buộc tick nhưng **không thể dùng nguyên xi với UDP/unreliable packets**. Các hệ multiplayer thường cần:

1. Buffer input theo tick, từ chối duplicate/tick ngoài cửa sổ thời gian.
2. Dùng **input redundancy** (gửi lại vài input gần nhất) hoặc kênh bảo đảm theo lựa chọn transport.
3. Định nghĩa **fallback khi thiếu input**: giữ hướng cuối trong một số tick có giới hạn, dùng input neutral hoặc policy theo gameplay.
4. Không cho client tự “bù” hàng trăm tick nhằm gian lận tốc độ mô phỏng.
5. Xác nhận server state bằng **last processed input tick**, không chỉ timestamp packet nhận.

Reliable ordered delivery có thể tránh mất dữ liệu logic nhưng có thể gây **head-of-line blocking** khi một packet mất. Với snapshot vị trí thời gian thực, nhiều game ưu tiên **snapshot mới** thay vì chờ gói cũ; cần kiểm tra semantics của transport/package thay vì tự tuyên bố một lựa chọn luôn tốt nhất.

### 14.2. Late snapshots

Nếu client đã có snapshot tick 205 rồi nhận tick 202, không được ghi `transform.position` về tick 202. Remote interpolator có thể dùng snapshot 202 nếu nó nằm **trong cửa sổ nội suy đang xét**, hoặc bỏ nếu quá cũ. Gói cho local owner phải so với **ACK tick**, bỏ ACK lặp/stale và yêu cầu resync nếu history không còn.

### 14.3. Teleport, respawn và authority handoff

Một player chết rồi xuất hiện ở spawn point khác. Snapshot position mới chênh 100 m nhưng đây là hành động **hợp lệ**. Nội suy từ vị trí chết tới spawn sẽ tạo hình ảnh xuyên map.

Server nên gửi **teleport/respawn flag hoặc state epoch**. Client:

- Xóa hoặc tách interpolation history cũ.
- Snap remote visual sang state mới.
- Reset prediction/input history phù hợp với epoch mới trên owner.
- Tách VFX “xuất hiện” khỏi reconciliation thông thường.
- Không áp gói của epoch cũ vào một object vừa được tái sử dụng từ pool.

**Mốc tick đơn thuần không đủ** nếu network object ID bị tái sử dụng và packet cũ tới muộn. Dùng generation/session/epoch hoặc network object identity theo framework.

## 15. Tích hợp vào vòng đời MonoBehaviour và Prefab

### 15.1. Đề xuất cấu trúc cho một Player Prefab

```text
PlayerNetworkPrefab
├── NetworkIdentity / NetworkBehaviour (của framework)
├── PlayerSimulationRoot (state gameplay theo authority)
│   └── Collision / Character Motor
├── PlayerVisual (Mesh/Sprite/Animator; được smoothing riêng)
└── Components
    ├── OwnerInputDriver (chỉ bật cho local owner)
    ├── OwnerMovePredictor (chỉ cho local owner)
    └── RemotePositionInterpolator (chỉ cho remote proxy)
```

Trong thực tế ba vai trò có thể nằm trong một component theo framework nhưng phải **tránh hai nơi cùng ghi Transform**. Một cách tổ chức rõ:

1. **Owner client:** đọc input một lần/tick, prediction, nhận state ACK, reconciliation; render visual/camera.
2. **Server:** nhận và validate input, mô phỏng authoritative, phát snapshots/state.
3. **Remote client:** nhận snapshots, buffer, render interpolation; không tự chạy input local.

Một host chạy **server và client trên cùng máy** vẫn phải tránh cho hai path cùng tác động lên object ngoài ý muốn. Phân biệt `IsServer`, `IsClient`, `IsOwner` hoặc role tương ứng **theo API cụ thể**, không suy từ `Application.isEditor`.

### 15.2. Khi Scene unload hoặc object despawn

- Hủy đăng ký nhận snapshot/input callback trong `OnDisable`/`OnNetworkDespawn` hay hook tương ứng.
- Bỏ history của object/epoch cũ, không dùng state của nhân vật đã Destroy.
- Hủy timer/coroutine gửi input và camera follow cũ.
- Nếu dùng object pool, gọi reset đúng khi checkout và release, đặc biệt các buffer snapshot/replay.
- Khi reconnect, server cấp lại full authoritative state/epoch; **không tiếp tục tick cũ** nếu session đã khác.

## 16. Đo chất lượng prediction/interpolation bằng số liệu

Không chỉ nhìn thấy nhân vật “có vẻ mượt”; lập các metric phục vụ tối ưu và phát hiện bug:

| Metric | Cách tính hoặc ghi | Dùng phát hiện |
| --- | --- | --- |
| **RTT P50/P95** | Từ thông tin network transport | Độ trễ bình thường và tail latency. |
| **Inter-arrival jitter** | Khoảng cách thời gian nhận snapshots so với send interval | Buffer nội suy có đủ không. |
| **Snapshot buffer underrun** | Số frame render không có snapshot tương lai để lerp | Remote bị giữ vị trí hoặc extrapolate quá lâu. |
| **Interpolation delay thực** | Estimated server tick − rendered tick | Trade-off giữa mượt và remote visual latency. |
| **Prediction error at ACK** | `distance(predictedHistory[ack], authoritativePosition)` | Drift, mismatch simulation/collision. |
| **Corrections > threshold** | Số lần replay phải sửa vượt ngưỡng | Tần suất rubber-banding. |
| **Replay ticks per correction** | Số input chưa ACK cần mô phỏng lại | CPU cost khi RTT tăng/packet loss. |
| **Full resync requests** | Số lần history overflow, epoch mismatch, invalid state | Lỗi lịch tick hoặc reconnect. |
| **Bandwidth bytes/s và packets/s** | Theo chiều client→server, server→client | Scale khi tăng số player/observer. |
| **CPU frame time, GC, memory** | Unity Profiler trong Player build | Giá của interpolation buffers, replay và serialization. |

**Ví dụ ngân sách:** nếu 30 network ticks/s và RTT 150 ms, số tick chưa ACK trong điều kiện đơn giản có thể ở mức vài tick (30 × 0,15 = 4,5 tick). Nhưng con số thật còn phụ thuộc chiều truyền, tần suất snapshot, buffer server, tick offset, jitter và hệ thống ACK. Một history 256 tick dài khoảng 8,53 giây ở 30 Hz; nó không đồng nghĩa server cho phép packet trễ 8,53 giây hoặc bộ nhớ luôn nhỏ nếu state chứa nhiều đối tượng.

### Phân biệt CPU profiling và bandwidth

Prediction/replay có thể cải thiện input feel nhưng dùng thêm CPU. Interpolation buffer nhỏ vẫn tốn băng thông nếu server gửi state quá thường xuyên. Giảm send rate có thể tiết kiệm bandwidth nhưng khiến remote motion cần buffer nội suy dài hơn. **Không báo thắng chỉ vì FPS cao hơn** khi kết quả gameplay sai hoặc network traffic vượt ngân sách.

## 17. Phép thử mạng có thể lặp lại

### Ma trận QA

| Mã | Điều kiện mô phỏng | Tiêu chí kiểm thử |
| --- | --- | --- |
| T01 | Local host / RTT gần 0 | Owner prediction không rung; server và client state khớp. |
| T02 | RTT 80 ms, jitter thấp | Owner phản hồi ngay; remote nội suy trơn. |
| T03 | RTT 150 ms, jitter ±20 ms | Replay hợp lệ, đo error và buffer underrun. |
| T04 | RTT 250 ms, jitter ±50 ms | Correction/latency vẫn chấp nhận theo yêu cầu game. |
| T05 | Packet loss 2–5% | Không đứng vĩnh viễn vì thiếu một tick; input gap policy hoạt động. |
| T06 | Snapshot đến đảo thứ tự | Buffer sắp theo tick; không giật lùi vì packet cũ. |
| T07 | Snapshot trùng tick | Deduplicate, không tăng buffer vô hạn. |
| T08 | Server tick 30 Hz, snapshot 20 Hz, render 60 FPS | Interpolation không nhầm ba nhịp thời gian. |
| T09 | Owner đứng yên, server gửi correction nhỏ | Không rung tại chỗ; error tolerance có kiểm chứng. |
| T10 | Owner gặp tường/moving platform | Collision authoritative đúng; replay không xuyên tường. |
| T11 | Nhảy/dash có cooldown | Input và state đủ để replay, không nhân đôi khả năng. |
| T12 | Đạn trúng/hit feedback | SFX/VFX không phát hai lần khi replay/xác nhận. |
| T13 | Remote teleport/respawn 100 m | Snap/reset buffer; không lerp xuyên bản đồ. |
| T14 | Disconnect/reconnect, object ID tái sử dụng | Epoch/identity hợp lệ; không nhận state cũ. |
| T15 | Object pooled/despawned khi packet đang trên đường | Không tác động vào object mới dùng lại cùng Prefab. |
| T16 | Network tick wrap/test dài hạn | So sequence/tick đúng theo chiến lược sản phẩm. |
| T17 | 8, 32, 100 players với interest management | CPU, memory, packets/s và bandwidth phù hợp scale. |
| T18 | Android/PC build thực, Wi-Fi/cellular phù hợp | Frame pacing, battery/thermal, input feel và authority đạt. |

Từ một công cụ network simulation hoặc chế độ mô phỏng mạng của framework, cố định **seed**, mô hình latency, jitter, loss và replay input giống nhau trong mỗi lượt A/B. **Không dùng Editor Play Mode như bằng chứng duy nhất**: cần Player builds và, nếu phù hợp, host/server đặt ở máy khác.

### Quy trình A/B

1. **A — Không prediction:** local chờ state server; remote áp snapshot trực tiếp. Ghi input latency và remote jitter.
2. **B — Chỉ interpolation:** remote render qua buffer; local vẫn chờ. Đo remote smoothness và visual latency.
3. **C — Local prediction:** owner nhận input ngay, remote interpolation giữ nguyên. Đo prediction error/corrections.
4. **D — Prediction + reconciliation:** bật ACK/history/replay, kiểm tra xác nhận và các case collision/teleport.
5. Giữ cùng **tick rates, transport, Scene, tốc độ, camera và packet model**; không đồng thời thay graphics quality.
6. Nếu performance giảm, phân biệt chi phí simulation/replay với CPU GC serialization, render interpolation hoặc số network objects.

**Không coi A→B→C→D là một thang “càng nhiều càng tốt” cho mọi game.** Với turn-based, A có thể đủ. Với remote VFX không ảnh hưởng gameplay, B có thể là lựa chọn hợp lý nhất.

## 18. Bài tập: ba người chơi, hai loại độ trễ

**Bối cảnh:** nhóm làm game Unity 3D co-op có **3 người chơi**. Server authoritative mô phỏng chuyển động ở **30 Hz**, gửi snapshot vị trí ở **20 Hz**. Client A điều khiển nhân vật của mình, xem B và C từ xa. RTT của A tới server trung bình **120 ms**, jitter nhận snapshot khoảng **±20 ms**. Render mục tiêu **60 FPS**. Tốc độ nhân vật khi chạy thẳng **6 m/s**.

Hai trường hợp độc lập cần đánh giá:

- **Trường hợp I — Remote B:** client A nhận snapshot B tại server tick 200 (x = 5,0 m) và tick 202 (x = 5,6 m). Muốn render vị trí ở tick 201.
- **Trường hợp II — Local A:** A đã dự đoán tới tick 103 ở x = 2,0 m. Server gửi ACK cho tick 101 với position x = 1,70 m, còn lịch sử input chưa ACK gồm tick 102 và 103, mỗi tick hướng sang phải với tốc độ 6 m/s. Giả sử chỉ xét di chuyển tuyến tính, không có va chạm và state cơ sở server đủ dùng replay.

### Yêu cầu

1. Tính thời gian một network tick và một snapshot interval. Chúng có giống render frame time 60 FPS không?
2. Nội suy vị trí B tại tick 201 từ hai snapshot, ghi rõ công thức alpha.
3. Nếu đặt interpolation delay **2 snapshot intervals**, remote B có thêm bao nhiêu mili-giây trễ hiển thị danh nghĩa? Nêu ưu/nhược.
4. Với trường hợp II, tính quãng đường mỗi tick của A và vị trí sau replay tick 102, 103. Vì sao không nên để A chỉ đứng ở x = 1,70 m?
5. Chọn mô hình phù hợp cho: A owner, B/C remote, HP/inventory và VFX footsteps; giải thích khi nào dùng server validation.
6. Đề xuất chính sách khi một snapshot mất, hai gói đảo thứ tự và một cú teleport 40 m.
7. Lập sáu ca kiểm thử có RTT 0/120/250 ms, jitter, loss, respawn và Player build; chọn metric về correction và buffer underrun.
8. Nếu client phải replay nhiều tick nhưng server physics không nhất quán, nên sửa dữ liệu/mô hình simulation gì trước khi tăng độ mượt render?

### Tự đối chiếu

- Network tick 30 Hz → `1000/30 ≈ 33,33 ms`; snapshot 20 Hz → `1000/20 = 50 ms`; render 60 FPS → `1000/60 ≈ 16,67 ms`. Đây là **ba nhịp độc lập**.
- Trường hợp I: `alpha=(201−200)/(202−200)=0,5`; x = `5,0 + (5,6−5,0)×0,5 = 5,3 m`.
- Delay 2 snapshot intervals → `2 × 50 = 100 ms` trễ hiển thị danh nghĩa để che jitter, **không phải thêm chính xác 100 ms RTT**.
- Trường hợp II: mỗi tick đi `6/30 = 0,2 m`. Replay hai tick chưa ACK → `1,70 + 0,2 + 0,2 = 2,10 m`. Không cộng với predicted x = 2,0 m; số đó chỉ dùng để tính correction sau replay. Trong ví dụ, sai khác cuối là **0,10 m**.
- A cần prediction/reconciliation nếu mục tiêu phản hồi điều khiển nhanh; B/C thường chỉ cần interpolation; HP/inventory do server xác nhận; footsteps local có thể phát dự đoán nhưng phải deduplicate.
- Physics không đủ nhất quán cần thiết kế lại state/tick/collision/rollback; giảm snap bằng visual smoothing **không sửa** simulation sai.

## 19. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Remote player nhảy từng đoạn | Áp snapshot trực tiếp, không có render buffer | Interpolate theo server tick và snapshot delay. |
| Remote đứng lại rồi đột ngột nhảy | Buffer underrun, packet loss, extrapolation không có policy | Đo jitter, tăng delay có kiểm soát, giới hạn extrapolation. |
| Remote chạy xuyên bản đồ khi respawn | Lerp giữa hai vị trí thuộc hai epoch | Teleport flag, reset buffer, snap. |
| Owner liên tục bị giật lùi | Áp state server cũ trực tiếp mà không replay | ACK tick + input history + reconciliation. |
| Owner drift ngày càng xa server | Speed/tick delta không khớp, input order, collision divergence | Đồng bộ tick, simulation parameters và authoritative state. |
| CharacterController xung đột physics | Hai nơi cùng ghi Transform/Rigidbody | Một owner simulation; tách visual smoothing khỏi gameplay state. |
| Jump/SFX bắn hai lần | Replay gọi side effect hoặc xác nhận tạo event trùng | Simulation thuần và event identity/deduplication. |
| CPU tăng mạnh khi mạng xấu | Replay quá nhiều tick, history overflow, serialize/deserialize dư | Bounded history, resync, profile replay và traffic. |
| Server từ chối mọi input sau một gói mất | Pipeline yêu cầu tick liên tiếp nhưng không có loss policy | Input buffering/redundancy, xử lý missing tick. |
| Vị trí không thống nhất dù không lag | Khác physics/settings/solver, frame delta dùng sai | Fixed network tick, state đầy đủ, server authority. |
| Người chơi gian lận tăng tốc | Server tin client position hoặc tick tương lai | Validate input, speed/cooldown, ownership và rate limits. |
| Reconnect làm object mới nhận gói cũ | Không có epoch/generation/session check | Clear buffers/history và xác minh network identity. |

## 20. Checklist triển khai trước khi phát hành

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã phân biệt server authority và owner client chưa? | Server quyết định gameplay state; client gửi input hợp lệ. |
| Network tick và render frame có được tách rõ không? | Input, snapshot và presentation dùng clock/tick phù hợp. |
| Remote interpolation có buffer đủ và xử lý trễ không? | Snapshot theo tick, dedup/reorder, delay được đo, không extrapolate vô hạn. |
| Owner prediction có đúng history và ACK không? | Có input/state ring buffer, replay chưa ACK, resync khi mất history. |
| Có tách simulation thuần khỏi side effects không? | Replay không tạo trùng damage, SFX, VFX hay RPC. |
| Teleport/reconnect/pooling có reset epoch/buffer không? | Không lerp qua map hoặc nhận gói của phiên cũ. |
| Physics/abilities có state đủ để reconcile không? | Collision, velocity, grounded và cooldown được xét khi cần. |
| Server có chống input bất hợp lệ không? | Tick, ownership, speed, rate limit, finite values, game rules. |
| Đã thử mạng xấu và nhiều player chưa? | Có RTT/jitter/loss/reordering, CPU/GC/bandwidth và visual QA. |
| Đã đo trên Player build thiết bị đích chưa? | Có build ID, tick rates, latency distribution, error/correction và frame pacing. |

**Ghi nhớ:** interpolation làm **nhân vật từ xa mượt hơn bằng cách hiển thị quá khứ gần**, prediction giúp **người chơi cục bộ phản hồi ngay**, còn reconciliation giữ prediction **phù hợp với trạng thái server đã xác nhận**. Không bật cả ba kỹ thuật cho mọi GameObject; hãy dựa vào quyền sở hữu, gameplay, nhịp tick, độ trễ và mức nhất quán của simulation. Một giải pháp multiplayer tốt là giải pháp **đúng gameplay, phản hồi hợp lý, chịu được mạng xấu và có thể đo được trên build thật**.
