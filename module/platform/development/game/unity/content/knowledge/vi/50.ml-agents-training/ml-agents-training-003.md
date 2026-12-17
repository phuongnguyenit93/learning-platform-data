# Chuẩn hóa khoảng cách và vận tốc trong CollectObservations để giữ đúng thứ tự đầu vào

Một Agent trong Unity ML-Agents đang học điều khiển nhân vật đến một mục tiêu. Trong Scene A, nhân vật cách đích **3 m theo trục X** và **4 m theo trục Z**, vận tốc **(+2, −1) m/s**. Trong Scene B, cả sân được xoay 90° và một lập trình viên đổi thứ tự `AddObservation` để “dễ đọc hơn”. Cả hai Scene vẫn gửi **6 số float**, mô hình vẫn nhận đầu vào đúng kích thước, nhưng những vị trí mà mô hình hiểu là “khoảng cách” đột nhiên chứa “vận tốc”. Huấn luyện có thể thất bại mà không xuất hiện lỗi compile hay cảnh báo shape.

Bài thuộc chương **Huấn luyện với ML-Agents** trong **GAME_UNITY** — phát triển và phát hành trò chơi Unity bằng Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Ta thiết kế, cài đặt và kiểm thử **một hợp đồng quan sát cố định** trong `Agent.CollectObservations(VectorSensor sensor)`, chú trọng **chuẩn hóa khoảng cách/vận tốc**, **đổi world space sang hệ tọa độ ổn định** và **giữ tuyệt đối thứ tự/số phần tử** giữa train và inference.

**Phạm vi ví dụ:** game 3D nhìn từ trên xuống, Agent di chuyển trên mặt phẳng **XZ** nhờ `Rigidbody` và điều khiển lực hai chiều. Các chiều dài, vận tốc và ngưỡng sau đây là **giả định của bài thực hành**, không phải giá trị mặc định ML-Agents. Các đoạn mã dành cho **Unity 6 + ML-Agents package tương thích**, có chú thích cho phiên bản Rigidbody cũ.

> **Hợp đồng quan trọng nhất:** Một slot trong vector quan sát có **tên, thứ tự, hệ quy chiếu, đơn vị, khoảng giá trị và ý nghĩa cố định**. Không được đổi ý nghĩa một slot sau khi huấn luyện rồi gắn mô hình cũ vào Player.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **distance** (độ dài không âm), **signed relative position** (chênh lệch có hướng) và **velocity vector** (hướng + tốc độ), tránh làm mất thông tin bằng `normalized`.
2. Chọn thang đo cố định để biến dữ liệu game thành các số thường thuộc **[−1, 1]** hoặc **[0, 1]**.
3. Chuyển vị trí mục tiêu tương đối và vận tốc **cùng một frame reference** thay vì trộn world-space và local-space.
4. Viết `CollectObservations(VectorSensor)` có đúng **6 float theo thứ tự bất biến** ở mọi quyết định.
5. Đặt **Behavior Parameters → Vector Observation Space Size = 6**, **Stacked Vectors = 1**, **Continuous Actions = 2** cho bài lab.
6. Giữ shape khi mục tiêu tạm mất bằng **zero padding + hasTarget flag**, không bỏ các lệnh `AddObservation`.
7. Hiểu `Rigidbody.linearVelocity` ở Unity 6, khác `Rigidbody.velocity` trong các bản cũ, và tại sao phải lấy vận tốc vật lý chứ không suy tùy tiện từ `transform.position`.
8. Kiểm số học chuẩn hóa và **rotation invariance** bằng NUnit trước khi tiêu tốn thời gian huấn luyện.
9. Phân biệt thay đổi **observation schema** với thay đổi **reward, action space, Decision Period** và trainer configuration.
10. Theo dõi saturation/NaN, kiểm bảng quan sát train–inference và thiết kế thử nghiệm A/B có thể tái hiện.

## 2. Đi từ trạng thái trong game tới input của policy

Trong ML-Agents, `Agent` lấy trạng thái game, chuyển thành sensor observations, gửi cho **policy** (trainer khi huấn luyện hoặc model khi chạy suy luận), nhận `ActionBuffers`, thực thi `OnActionReceived` rồi nhận reward/episode termination.

```mermaid
flowchart LR
    W["Unity physics/world state"]
    S["Planar observation schema v1<br/>6 floats in fixed order"]
    N["Normalize + validate<br/>same transform/scales"]
    V["CollectObservations<br/>VectorSensor"]
    P["Policy / PPO trainer<br/>or inference model"]
    A["OnActionReceived<br/>2 continuous actions"]
    W --> S --> N --> V --> P --> A --> W
```

Theo tài liệu ML-Agents, mỗi lần gọi `CollectObservations` phải ghi **cùng số phần tử, cùng thứ tự**. `sensor.AddObservation(Vector3)` ghi **3 float**, `AddObservation(Vector2)` ghi **2 float**, `AddObservation(float)` ghi **1**. Viết thêm một `AddObservation(Vector3)` làm thay đổi kích thước ba slot, không chỉ thêm một “giá trị”.

**Trong lab này chỉ dùng vector observation do `CollectObservations` tạo.** Nếu có thêm `RayPerceptionSensorComponent`, `CameraSensorComponent` hoặc `[Observable]`, policy sẽ có thêm sensory inputs theo cách tương ứng. Cần kiểm tên/thứ tự sensor và tensor shapes, không tự cộng bừa số chiều hình ảnh vào **Vector Observation Space Size** của `CollectObservations`.

### 2.1. Vì sao tốc độ quan trọng?

Nếu chỉ có vị trí đích tương đối, hai trạng thái sau nhìn **giống nhau**:

- Agent cách đích 2 m, đang lao **về** phía đích 6 m/s.
- Agent cách đích 2 m, đang di chuyển **ra xa** đích 6 m/s.

Policy cần ra hành động **phanh** hoặc **tăng tốc** khác nhau; vector vận tốc giúp phân biệt. Dùng duy nhất `rb.linearVelocity.magnitude` lại mất **hướng vận tốc**, nên thường không đủ cho điều khiển có quán tính. Trong ví dụ, ta gửi **hai thành phần vx/vz có dấu**, không chỉ một tốc độ không dấu.

## 3. Khoảng cách, chênh lệch và vận tốc là ba đối tượng khác nhau

Ký hiệu:

- `p_agent`: vị trí Agent trong **world space**, đơn vị Unity units (trong lab quy ước 1 unit = 1 m).
- `p_target`: vị trí đích trong world space.
- `Δp_world = p_target − p_agent`: vector **từ Agent đến đích**; chứa hướng và độ dài.
- `v_world`: `Rigidbody.linearVelocity`, đơn vị Unity units/giây; **không** lấy từ `transform.forward`.
- `R_frame`: quaternion biểu diễn hướng của **ArenaFrame** ổn định.
- `Δp_local = inverse(R_frame) × Δp_world`; `v_local = inverse(R_frame) × v_world`.
- `D_max`: cự ly tham chiếu cố định của task, ví dụ **10 m**.
- `V_max`: vận tốc tham chiếu cố định, ví dụ **5 m/s**.

Ta chỉ điều khiển trên mặt phẳng **XZ**, vì vậy chọn các thành phần `x, z` trong cùng frame. Độ dài phẳng:

\[
d=\sqrt{\Delta p_{\mathrm{local},x}^{2}+\Delta p_{\mathrm{local},z}^{2}}.
\]

Các quan sát chuẩn hóa:

\[
x_n=\mathrm{clip}(\Delta p_{\mathrm{local},x}/D_{\max},-1,1),
\qquad
z_n=\mathrm{clip}(\Delta p_{\mathrm{local},z}/D_{\max},-1,1).
\]

\[
v_{x,n}=\mathrm{clip}(v_{\mathrm{local},x}/V_{\max},-1,1),
\qquad
v_{z,n}=\mathrm{clip}(v_{\mathrm{local},z}/V_{\max},-1,1).
\]

\[
d_n=\mathrm{clip}(d/D_{\max},0,1).
\]

**Các scales phải cố định trong một phiên bản observation schema.** Không chia khoảng cách cho **`distanceToTarget` ngay lúc đó**; cách ấy luôn làm độ dài tương đối gần 1 và **xóa thông tin gần/xa**. Cũng không chọn `V_max = currentSpeed` vì có thể chia 0 và khiến mọi frame có speed khác 0 biến thành vector đơn vị.

### 3.1. `Vector3.normalized` không có nghĩa “chuẩn hóa feature”

```csharp
Vector3 delta = target.position - agent.position;

// SAI cho task cần biết còn xa bao nhiêu:
Vector3 directionOnly = delta.normalized;

// ĐÚNG: giữ chênh lệch tương đối theo thang cố định:
Vector3 scaled = delta / maxObservationDistance;
```

`delta.normalized` chỉ trả về **hướng có độ dài 1** (hoặc vector 0 khi delta quá nhỏ), nên 1 m và 100 m **trông giống nhau** nếu cùng hướng. `delta / maxObservationDistance` giữ tỷ lệ khoảng cách; clipping về [−1,1] là một quyết định thêm của schema, không đồng nghĩa `Vector3.normalized`.

### 3.2. Chuẩn hóa tốc độ: vì sao phải giữ dấu?

Giả sử `v_local = (2, 0, −1) m/s`, `V_max = 5 m/s`. Khi đó `vx = 0,4`, `vz = −0,2`.

- Nếu dùng `magnitude/5`, kết quả ≈ **0,447** nhưng **không biết hướng**.
- Nếu dùng `v.normalized`, kết quả xấp xỉ `(0,894, −0,447)` trên XZ và **không biết đang nhanh/chậm bao nhiêu**.
- Nếu giữ `(vx/5,vz/5)`, input mang **cả hướng có dấu và thang vận tốc**.

**Không chuẩn hóa velocity bằng Delta Time** trong phép đọc `Rigidbody.linearVelocity`: property đã là vận tốc theo **đơn vị/giây**. Nếu bạn tự đo từ vị trí thì phải dùng đúng thời gian và xử lý teleport/physics interpolation, nhưng với Rigidbody đang mô phỏng, đọc vận tốc do physics cung cấp thường đáng tin hơn.

### 3.3. Khi nào phải clamp?

Nếu `d > D_max` hoặc `|vx| > V_max`, sau clamp nhiều trạng thái khác nhau **có thể bị ép thành cùng input**. Clipping giữ numeric range nhưng làm mất thông tin.

- Chọn `D_max` đủ lớn cho **mọi trạng thái hợp lệ cần điều khiển**, hoặc có cơ chế terminal khi Agent vượt sân.
- Chọn `V_max` từ vận tốc quan sát có thể đạt khi dùng Action/force settings thực, thêm headroom cho va chạm.
- Ghi `saturation fraction` khi thử nghiệm (tỷ lệ observations bị clamp). Nếu nhiều frame bị clamp, **xem lại physics/task/scales**, không chỉ tăng network hidden units.
- Với những task có khoảng cách không bị chặn, có thể dùng **log scaling hoặc phân tầng thông tin**; khi đổi công thức phải **đổi schema version và huấn luyện lại**.

## 4. Hệ tọa độ: sai frame là sai nghĩa của slot

`Rigidbody.linearVelocity` ở Unity 6 là **world-space velocity**. `target.position − transform.position` cũng là world-space difference. Nếu vị trí được đưa về local nhưng velocity giữ world, xoay toàn sân sẽ đổi quan hệ giữa các slot:

```csharp
// SAI: hai feature ở hai hệ tham chiếu khác nhau.
Vector3 localDelta = Quaternion.Inverse(arena.rotation) *
                     (target.position - transform.position);
Vector3 worldVelocity = body.linearVelocity;

sensor.AddObservation(localDelta.x / 10f);
sensor.AddObservation(worldVelocity.x / 5f);
```

**Đúng:** cả `Δp` và `v` đều nhân cùng quaternion nghịch đảo của **ArenaFrame**, và **hành động điều khiển lực** cũng được ánh xạ qua frame đó.

### 4.1. Không lấy frame từ vật đang quay do physics

Với một quả cầu lăn, `transform.rotation` xoay liên tục theo spin của quả cầu. Nếu dùng nó để biến đổi `Δp`, các slot “đích bên phải/phía trước” bị xoay theo **rotation do lăn**, dù hướng điều khiển XZ của game không đổi.

**Dùng một `ArenaFrame` ổn định** (một GameObject làm gốc sân, chỉ quay quanh Y nếu muốn domain randomization). `ArenaFrame.rotation` được dùng cho **observation lẫn action**. Nếu Agent là nhân vật có hướng di chuyển chủ động, có thể dùng **yaw-only orientation root** tách khỏi rotation của mesh/physics body.

### 4.2. Vì sao không tùy tiện dùng `InverseTransformVector`?

`Transform.InverseTransformVector` có liên quan đến scale của Transform, tùy version/API và hierarchy, trong khi velocity là đại lượng theo **world units/giây**. Để thí nghiệm nhất quán khi không cần co giãn đơn vị theo scale, dùng:

```csharp
Quaternion worldToArena = Quaternion.Inverse(arenaFrame.rotation);
Vector3 localDelta = worldToArena * (target.position - body.position);
Vector3 localVelocity = worldToArena * body.linearVelocity;
```

Phép quay quaternion giữ độ dài vector. Trong lab đặt `ArenaFrame.localScale = (1,1,1)` và **chỉ xoay quanh Y**, tránh nhầm giữa thay đổi hệ trục và thay đổi đơn vị do hierarchy scale. Nếu game phải hỗ trợ non-uniform scale, định nghĩa rõ biến đổi và thang đo mới, test riêng.

## 5. Schema cố định: đúng 6 float theo thứ tự bất biến

Trong bài này đặt tên schema **`reach-planar-v1`**. Vector quan sát được **gửi tuần tự**:

| Chỉ số | Tên feature | Nguồn và phép biến đổi | Miền giá trị | Ý nghĩa |
| ---: | --- | --- | --- | --- |
| **0** | `target_dx` | `Δp_local.x / D_max`, clamp | [−1, 1] | Đích lệch trái/phải theo trục X của ArenaFrame. |
| **1** | `target_dz` | `Δp_local.z / D_max`, clamp | [−1, 1] | Đích lệch trước/sau theo trục Z của ArenaFrame. |
| **2** | `velocity_x` | `v_local.x / V_max`, clamp | [−1, 1] | Vận tốc ngang có dấu. |
| **3** | `velocity_z` | `v_local.z / V_max`, clamp | [−1, 1] | Vận tốc dọc mặt phẳng có dấu. |
| **4** | `target_distance` | `magnitude(Δp_local.xz) / D_max`, clamp | [0, 1] | Khoảng cách phẳng, không âm. |
| **5** | `has_target` | 1 nếu target hợp lệ; ngược lại 0 | {0,1} | Phân biệt không có mục tiêu với mục tiêu ở ngay vị trí Agent. |

**Tổng cộng 6**: 2 tọa độ đích + 2 thành phần vận tốc + 1 khoảng cách + 1 cờ.

Nếu target tạm null, vẫn gửi **6 float**: `target_dx=0, target_dz=0, target_distance=0, has_target=0`, còn **velocity_x/velocity_z vẫn được gửi đúng vị trí 2–3**. Không làm thế này:

```csharp
// SAI: thiếu target thì chỉ gửi vận tốc,
// kích thước/thứ tự vector bị thay đổi giữa các decision.
if (target != null)
    sensor.AddObservation(target.position - transform.position);
sensor.AddObservation(body.linearVelocity);
```

Ngoài nguy cơ shape không cố định, đoạn sai còn gửi **đơn vị thô khác scale** và **số chiều khác** so với schema 6 phần tử.

### 5.1. Một bản “schema manifest” mà team có thể review

```yaml
schemaId: reach-planar-v1
behaviorName: ReachTargetPlanar
coordinateFrame: arena-yaw-only
distanceScaleUnits: 10
speedScaleUnitsPerSecond: 5
vectorObservationSpaceSize: 6
stackedVectors: 1
fields:
  - {index: 0, name: target_dx,       range: "[-1,1]"}
  - {index: 1, name: target_dz,       range: "[-1,1]"}
  - {index: 2, name: velocity_x,      range: "[-1,1]"}
  - {index: 3, name: velocity_z,      range: "[-1,1]"}
  - {index: 4, name: target_distance, range: "[0,1]"}
  - {index: 5, name: has_target,      range: "{0,1}"}
actions:
  continuous: 2
  discreteBranches: []
```

Đây là **mẫu tài liệu đặc tả**, không phải một file ML-Agents tự đọc. Đưa schema version cùng **mô hình .onnx, build ID và trainer config** trong artifact quản lý model. **Thay thứ tự slot 2 và slot 0 mà vẫn giữ size=6 là breaking change** dù Unity không báo lỗi shape.

## 6. Dựng Scene `ReachTargetPlanarLab`

### 6.1. Cấu trúc GameObjects

```text
ReachTargetPlanarLab
├── ArenaFrame                   (position center, yaw only, scale 1)
│   ├── Ground                   (collider, kinematic/static)
│   ├── AgentBall
│   │   ├── MeshRenderer + Collider
│   │   ├── Rigidbody            (constraints: Y position & rotations)
│   │   ├── Behavior Parameters  (ReachTargetPlanar, vector size 6)
│   │   ├── Decision Requester   (Decision Period = 1)
│   │   └── ReachTargetAgent
│   └── Target                   (Transform, collider trigger optional)
└── Camera
```

**Thiết lập tối thiểu trong Inspector:**

1. Cài **ML-Agents Unity package** đúng với Unity Editor và bộ Python trainer tương thích. Tên package `com.unity.ml-agents`; dùng Package Manager/Git release được khuyến nghị bởi tài liệu ML-Agents.
2. `AgentBall` có một `Rigidbody` động, collision/ground phù hợp, **khóa Y position và rotation** cho ví dụ chỉ đi XZ. Không dùng Rigidbody kinematic trong bài lực `AddForce`.
3. Gắn `Behavior Parameters` với **Behavior Name = ReachTargetPlanar**, **Behavior Type = Default** khi train, **Vector Observation Space Size = 6**, **Stacked Vectors = 1** và **Continuous Actions = 2**, discrete branches rỗng.
4. Gắn `Decision Requester` với **Decision Period = 1** để mỗi step vật lý đều có decision cho lab đầu. Thay Decision Period **làm thay đổi tần suất action/reward**, phải kiểm lại reward/timing khi A/B.
5. Gắn script `ReachTargetAgent` (mục 8). Kéo `ArenaFrame`, `Target` và Rigidbody vào đúng reference; đặt `distanceScale=10`, `speedScale=5`.
6. Đặt kích thước sân và phạm vi spawn hợp lý: ví dụ random Agent/Target trong **[−3,3] × [−3,3]** tính từ ArenaFrame; khoảng xa nhất giữa hai điểm ~**8,49** units, nhỏ hơn `D_max=10`.
7. Chọn `Max Step = 500` để episode tự kết thúc khi không đến đích; `OnEpisodeBegin` reset **vị trí, vận tốc tuyến tính, vận tốc góc**.
8. Trong lab không gắn thêm `[Observable]`, `VectorSensorComponent` hay Ray/Camera sensors nhằm giữ giản đồ chỉ có **6 float**. Nếu sau này thêm sensor, ghi schema mới.

**Quan trọng:** Scene có thể hiển thị target bằng Sprite/Mesh, nhưng **policy không đọc pixel nếu bạn chưa gắn visual sensor**. Nó chỉ thấy sáu float bạn viết trong `CollectObservations`. Cách bố trí vật thể, UI hay ánh sáng có thể thay đổi mà không làm đổi vector, miễn physics/action/reward không bị thay theo.

## 7. Code 1 — bộ chuẩn hóa thuần C#, không cấp phát mỗi decision

Đặt `Assets/Scripts/MLAgents/PlanarObservationMath.cs`. Code này **không phụ thuộc ML-Agents**, trả một `struct` gồm đúng 6 float, giúp unit test thứ tự/đơn vị mà không cần chạy trainer. Mã **không dùng `new float[]` trong CollectObservations**, giảm áp lực GC ở nhiều Agents.

```csharp
using System;
using UnityEngine;

public struct PlanarObservation
{
    public float TargetDx;         // slot 0
    public float TargetDz;         // slot 1
    public float VelocityX;        // slot 2
    public float VelocityZ;        // slot 3
    public float TargetDistance;   // slot 4
    public float HasTarget;        // slot 5
}

public static class PlanarObservationMath
{
    public const int Size = 6;
    public const string SchemaId = "reach-planar-v1";

    // All inputs are world-space except frameRotation.
    // frameRotation must represent a stable yaw-only frame.
    public static PlanarObservation Build(
        Vector3 relativeTargetWorld,
        Vector3 velocityWorld,
        Quaternion frameRotation,
        float distanceScale,
        float speedScale,
        bool hasTarget)
    {
        if (!ValidScale(distanceScale) ||
            !ValidScale(speedScale))
            throw new ArgumentOutOfRangeException(
                "Observation scales must be finite and > 0.");

        Quaternion inverse = Quaternion.Inverse(frameRotation);

        Vector3 delta = hasTarget
            ? inverse * relativeTargetWorld
            : Vector3.zero;
        Vector3 velocity = inverse * velocityWorld;

        // Avoid NaN/Infinity reaching a neural network.
        delta = FiniteOrZero(delta);
        velocity = FiniteOrZero(velocity);

        float planarDistance =
            Mathf.Sqrt(delta.x * delta.x +
                       delta.z * delta.z);

        return new PlanarObservation
        {
            TargetDx = Signed(delta.x, distanceScale),
            TargetDz = Signed(delta.z, distanceScale),
            VelocityX = Signed(velocity.x, speedScale),
            VelocityZ = Signed(velocity.z, speedScale),
            TargetDistance = hasTarget
                ? Mathf.Clamp01(planarDistance / distanceScale)
                : 0f,
            HasTarget = hasTarget ? 1f : 0f
        };
    }

    private static float Signed(float value, float scale)
    {
        return Mathf.Clamp(value / scale, -1f, 1f);
    }

    private static bool ValidScale(float value)
    {
        return value > 0f &&
               !float.IsNaN(value) &&
               !float.IsInfinity(value);
    }

    private static Vector3 FiniteOrZero(Vector3 value)
    {
        if (float.IsNaN(value.x) ||
            float.IsInfinity(value.x) ||
            float.IsNaN(value.y) ||
            float.IsInfinity(value.y) ||
            float.IsNaN(value.z) ||
            float.IsInfinity(value.z))
            return Vector3.zero;
        return value;
    }
}
```

### 7.1. Những quyết định phải hiểu rõ

- `Quaternion.Inverse(frameRotation)` đổi **cùng một cơ sở** cho relative target và world velocity; đổi orientation của sân bằng một yaw chung không đổi sáu số khi mọi trạng thái được xoay tương ứng.
- `hasTarget=false` vẫn giữ velocity slots 2–3; một bit/cờ **bảo toàn ý nghĩa** của input target là 0.
- `Signed` clamp các thành phần vào [−1,1]. Khoảng cách không âm `TargetDistance` dùng `Clamp01`.
- `FiniteOrZero` chống NaN/Infinity lọt vào tensor, nhưng **không phải cách chữa một Rigidbody bị physics instability**. Nếu gặp giá trị không hợp lệ, production nên đếm/ghi một **diagnostic count** và sửa nguyên nhân; không âm thầm bỏ qua toàn bộ lỗi.
- `distanceScale`/`speedScale` phải lớn hơn 0, finite. Thay từ 10/5 sang 20/10 là thay **ý nghĩa của input** dù size không đổi: cập nhật schema/model artifact và huấn luyện/đánh giá lại.
- Tính toán thuộc `struct` và toán Vector3/Quaternion, không tạo managed array/list mỗi decision. Đối với hàng nghìn Agents, vẫn nên Profiler đo CPU/GC trước và sau nếu tối ưu sâu.

### 7.2. Một điểm tinh tế: khoảng cách được dùng hai lần?

`TargetDx` và `TargetDz` đã chứa thông tin để tính `TargetDistance`. Vì sao thêm slot 4? Đây là **feature có phần dư thừa có chủ đích** giúp policy dễ học ngưỡng “đã gần đích”. Không phải lúc nào thêm slot cũng tốt: nếu bài kiểm thử so phiên bản 5 và 6 giá trị, đó là **hai schema và hai mô hình khác nhau**, không tráo mô hình trên cùng Behavior Name mà không version.

## 8. Code 2 — Agent hoàn chỉnh với thứ tự AddObservation cố định

Đặt `Assets/Scripts/MLAgents/ReachTargetAgent.cs`. Script minh họa **Agent 3D top-down di chuyển trên mặt phẳng XZ**, thang đo và action đều dùng `ArenaFrame`. Trên Unity 6, Rigidbody có `linearVelocity`; với Unity 2022/2023, property phổ biến là `velocity`. Đoạn code xử lý cả hai nhánh bằng define theo Unity version.

```csharp
using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;

[RequireComponent(typeof(Rigidbody))]
public sealed class ReachTargetAgent : Agent
{
    [Header("Scene references")]
    [SerializeField] private Rigidbody body;
    [SerializeField] private Transform arenaFrame;
    [SerializeField] private Transform target;

    [Header("Observation schema reach-planar-v1")]
    [Min(0.01f)]
    [SerializeField] private float distanceScale = 10f;
    [Min(0.01f)]
    [SerializeField] private float speedScale = 5f;

    [Header("Episode and motion")]
    [Min(0.1f)]
    [SerializeField] private float resetHalfExtent = 3f;
    [Min(0.1f)]
    [SerializeField] private float forceAcceleration = 9f;
    [Min(0.1f)]
    [SerializeField] private float goalRadius = 0.65f;
    [Min(0.1f)]
    [SerializeField] private float arenaFailRadius = 7f;

    private bool ready;

    public override void Initialize()
    {
        if (body == null)
            body = GetComponent<Rigidbody>();

        ready = body != null && target != null &&
                arenaFrame != null &&
                distanceScale > 0f && speedScale > 0f;

        if (!ready)
            Debug.LogError(
                "ReachTargetAgent: missing reference/invalid scale.",
                this);
    }

    public override void OnEpisodeBegin()
    {
        if (!ready)
            return;

        // Keep task within the observed distance range.
        Vector3 agentLocal = RandomPoint();
        Vector3 targetLocal = RandomPoint();

        // Avoid trivial episodes where agent starts at goal.
        for (int i = 0; i < 20 &&
             (agentLocal - targetLocal).magnitude < 2f; i++)
            targetLocal = RandomPoint();

        body.position =
            arenaFrame.position +
            arenaFrame.rotation * agentLocal;
        body.rotation = Quaternion.identity;

#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = Vector3.zero;
#else
        body.velocity = Vector3.zero;
#endif
        body.angularVelocity = Vector3.zero;

        target.position =
            arenaFrame.position +
            arenaFrame.rotation * targetLocal;
    }

    private Vector3 RandomPoint()
    {
        return new Vector3(
            Random.Range(-resetHalfExtent, resetHalfExtent),
            0f,
            Random.Range(-resetHalfExtent, resetHalfExtent));
    }

    public override void CollectObservations(VectorSensor sensor)
    {
        // Produce ALWAYS six floats in the same order.
        Vector3 targetDelta = target != null && body != null
            ? target.position - body.position
            : Vector3.zero;

        Vector3 velocity = Vector3.zero;
        if (body != null)
        {
#if UNITY_6000_0_OR_NEWER
            velocity = body.linearVelocity;
#else
            velocity = body.velocity;
#endif
        }

        Quaternion frameRotation = arenaFrame != null
            ? arenaFrame.rotation : Quaternion.identity;

        PlanarObservation observation =
            PlanarObservationMath.Build(
                targetDelta,
                velocity,
                frameRotation,
                distanceScale,
                speedScale,
                target != null);

        sensor.AddObservation(observation.TargetDx);       // 0
        sensor.AddObservation(observation.TargetDz);       // 1
        sensor.AddObservation(observation.VelocityX);      // 2
        sensor.AddObservation(observation.VelocityZ);      // 3
        sensor.AddObservation(observation.TargetDistance); // 4
        sensor.AddObservation(observation.HasTarget);      // 5
    }

    public override void OnActionReceived(ActionBuffers actions)
    {
        if (!ready)
            return;

        var continuous = actions.ContinuousActions;
        if (continuous.Length < 2)
            return;

        float x = Mathf.Clamp(continuous[0], -1f, 1f);
        float z = Mathf.Clamp(continuous[1], -1f, 1f);

        // Action and observations share ArenaFrame axes.
        Vector3 worldDirection =
            arenaFrame.rotation * new Vector3(x, 0f, z);

        body.AddForce(
            worldDirection * forceAcceleration,
            ForceMode.Acceleration);

        Vector3 offset = target.position - body.position;
        float distanceXZ =
            Mathf.Sqrt(offset.x * offset.x +
                       offset.z * offset.z);

        if (distanceXZ <= goalRadius)
        {
            SetReward(1f);
            EndEpisode();
            return;
        }

        Vector3 arenaOffset = body.position - arenaFrame.position;
        if (arenaOffset.magnitude >= arenaFailRadius)
        {
            SetReward(-1f);
            EndEpisode();
            return;
        }

        // Small penalty per decision; DecisionPeriod matters.
        AddReward(-0.001f);
    }
}
```

### 8.1. Tại sao sample này đủ tính nhất quán?

- **Hợp đồng 6 slots** nằm thành **6 lệnh AddObservation không phụ thuộc if/else**.
- Các slot khoảng cách và vận tốc đều được biến đổi bởi **`arenaFrame.rotation`**, không dùng world velocity trộn local position.
- `OnActionReceived` biến `(action_x,action_z)` từ frame của sân sang **world acceleration cùng frame**. Nếu xoay sân Y=90°, ý nghĩa action vẫn thống nhất với observation.
- `OnEpisodeBegin` reset `Rigidbody.position/rotation/linearVelocity/angularVelocity` và random Agent/Target trong sân. Khi dùng nhiều Agent học song song, **mỗi Agent phải có arena và target riêng** nếu muốn reset độc lập.
- Phạm vi reset [−3,3] trên X/Z và thang quan sát 10 m tạo đủ headroom cho cự ly ban đầu (tối đa ~8,49 m); trong lúc chạy Agent đi xa có thể bị clamp, cần đo saturation và có terminal khi ra khỏi sân.
- `Decision Requester` nên đặt **Decision Period = 1** trong lab; nếu tăng, lực AddForce và hình phạt per-decision xảy ra ít hơn, so sánh policy sẽ không còn cùng động lực học/reward rate.
- `Max Step = 500` là chặn episode kéo dài, không đồng nghĩa “500 giây”; số bước phụ thuộc decision/Academy stepping.
- Việc `body.rotation = Quaternion.identity` không mâu thuẫn `ArenaFrame` yaw trong lab vì Rigidbody bị **freeze rotations**, và hướng quan sát vẫn theo ArenaFrame; nếu Agent cần hướng quay chủ động, tách orientation root và thiết kế schema mới.

**Lưu ý vật lý:** với `Rigidbody` dynamic top-down, nên khóa `Freeze Position Y` và `Freeze Rotation`, giữ agent trên plane và kiểm ground collisions. `ForceMode.Acceleration` không phụ thuộc mass; nếu dùng `ForceMode.Force`, thay mass có thể đổi hành vi và v_max. Khi demo bằng Rigidbody2D, dùng `Rigidbody2D.linearVelocity` (và trục XY) với code riêng, **không copy property 3D một cách máy móc**.

## 9. Tự tính sáu giá trị trước khi huấn luyện

Đặt `ArenaFrame.rotation = identity` (sân chưa xoay), Agent ở `(0,0,0)`, Target ở `(3,0,4)`, vận tốc Agent là `(2,0,−1) m/s`. Dùng `D_max=10 m`, `V_max=5 m/s`, có target.

| Slot | Phép tính | Kết quả |
| ---: | --- | ---: |
| 0 — `target_dx` | `3 / 10` | **0,3** |
| 1 — `target_dz` | `4 / 10` | **0,4** |
| 2 — `velocity_x` | `2 / 5` | **0,4** |
| 3 — `velocity_z` | `−1 / 5` | **−0,2** |
| 4 — `target_distance` | `√(3² + 4²) / 10 = 5/10` | **0,5** |
| 5 — `has_target` | true → 1 | **1,0** |

**Vector đầu vào đúng thứ tự:**

```text
schemaId = reach-planar-v1
[0.3, 0.4, 0.4, -0.2, 0.5, 1.0]
  |    |    |      |    |    |
 dx   dz   vx     vz   d  hasTarget
```

### 9.1. Xoay toàn bộ sân, kết quả nào nên thay?

Xoay `ArenaFrame` **90° quanh trục Y**, đồng thời quay **vị trí tương đối của target và vector vận tốc cùng 90°** trong world. Ta có:

```csharp
Quaternion yaw90 = Quaternion.Euler(0f, 90f, 0f);
Vector3 rotatedDelta = yaw90 * new Vector3(3f, 0f, 4f);
Vector3 rotatedVelocity = yaw90 * new Vector3(2f, 0f, -1f);

PlanarObservation obs = PlanarObservationMath.Build(
    rotatedDelta,
    rotatedVelocity,
    yaw90,
    10f,
    5f,
    true);
```

Kết quả **vẫn** là `[0.3, 0.4, 0.4, −0.2, 0.5, 1]` vì `inverse(yaw90)` biến hai vector về cùng hệ trục ArenaFrame. Đây là một **bất biến** thiết kế hữu ích cho kiểm thử: xoay cả sân không được biến vận tốc “đi về đích” thành “đi lệch đích” trong mô tả mà policy đọc.

### 9.2. Cùng vận tốc nhưng Target tạm không tồn tại

Giả sử target bị tắt/xóa giữa hai bước, Agent vẫn có `v_local=(2,0,−1)`. Không được bỏ các AddObservation liên quan Target. Đúng schema:

```text
[0.0, 0.0, 0.4, -0.2, 0.0, 0.0]
 dx    dz    vx     vz    d   hasTarget
```

Nếu target hiện diện **ngay tại vị trí Agent**, ba giá trị mục tiêu bằng 0 nhưng slot cuối bằng **1**, giúp policy phân biệt hai trạng thái. Trong **lab huấn luyện**, target phải được gán đúng; nhánh null là **phòng vệ về shape** cho runtime/UI/scene transition, không phải cơ chế để train thành công khi task thiếu mục tiêu.

### 9.3. Khi chạm biên thang đo

Với `D_max=10`, nếu target lệch X=13 m thì `target_dx` được clamp thành **1**, dù khác với X=20 m. Nếu kiểm các rollout thấy nhiều frame có raw distance `>10`, policy mất khả năng phân biệt “xa” và “rất xa”. Điều chỉnh **arena bounds/terminal** trước; nếu tăng `D_max`, cập nhật **schema ID, scale manifest, model** và train lại.

## 10. Unit tests NUnit: số học, thứ tự, shape và rotation

Đặt `Assets/Tests/EditMode/PlanarObservationMathTests.cs` trong **test assembly** có reference tới UnityEngine và assembly chứa `PlanarObservationMath`. Dùng NUnit `Test Runner` trong Edit Mode; đây là **ví dụ mã để người học tạo**, không phải test đã chạy.

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class PlanarObservationMathTests
{
    private const float Epsilon = 0.00001f;

    private static PlanarObservation Build(
        Vector3 relativeWorld,
        Vector3 velocityWorld,
        Quaternion rotation,
        bool hasTarget = true)
    {
        return PlanarObservationMath.Build(
            relativeWorld, velocityWorld,
            rotation, 10f, 5f, hasTarget);
    }

    [Test]
    public void SixFields_ExactOrderAndValues()
    {
        var obs = Build(
            new Vector3(3f, 0f, 4f),
            new Vector3(2f, 0f, -1f),
            Quaternion.identity);

        Assert.AreEqual(6, PlanarObservationMath.Size);
        Assert.AreEqual(0.3f, obs.TargetDx, Epsilon);
        Assert.AreEqual(0.4f, obs.TargetDz, Epsilon);
        Assert.AreEqual(0.4f, obs.VelocityX, Epsilon);
        Assert.AreEqual(-0.2f, obs.VelocityZ, Epsilon);
        Assert.AreEqual(0.5f, obs.TargetDistance, Epsilon);
        Assert.AreEqual(1f, obs.HasTarget, Epsilon);
    }

    [Test]
    public void RotatingWholeArena_LeavesObservationsSame()
    {
        Vector3 delta = new Vector3(3f, 0f, 4f);
        Vector3 speed = new Vector3(2f, 0f, -1f);
        Quaternion yaw = Quaternion.Euler(0f, 90f, 0f);

        var baseline =
            Build(delta, speed, Quaternion.identity);
        var rotated =
            Build(yaw * delta, yaw * speed, yaw);

        Assert.AreEqual(
            baseline.TargetDx, rotated.TargetDx, Epsilon);
        Assert.AreEqual(
            baseline.TargetDz, rotated.TargetDz, Epsilon);
        Assert.AreEqual(
            baseline.VelocityX, rotated.VelocityX, Epsilon);
        Assert.AreEqual(
            baseline.VelocityZ, rotated.VelocityZ, Epsilon);
        Assert.AreEqual(
            baseline.TargetDistance,
            rotated.TargetDistance, Epsilon);
        Assert.AreEqual(
            baseline.HasTarget, rotated.HasTarget, Epsilon);
    }

    [Test]
    public void MissingTarget_PadsWithoutShiftingVelocity()
    {
        var obs = Build(
            new Vector3(3f, 0f, 4f),
            new Vector3(2f, 0f, -1f),
            Quaternion.identity,
            false);

        Assert.AreEqual(0f, obs.TargetDx, Epsilon);
        Assert.AreEqual(0f, obs.TargetDz, Epsilon);
        Assert.AreEqual(0.4f, obs.VelocityX, Epsilon);
        Assert.AreEqual(-0.2f, obs.VelocityZ, Epsilon);
        Assert.AreEqual(0f, obs.TargetDistance, Epsilon);
        Assert.AreEqual(0f, obs.HasTarget, Epsilon);
    }

    [Test]
    public void ZeroDistanceWithTarget_IsNotMissingTarget()
    {
        var obs = Build(
            Vector3.zero, Vector3.zero,
            Quaternion.identity);

        Assert.AreEqual(0f, obs.TargetDistance, Epsilon);
        Assert.AreEqual(1f, obs.HasTarget, Epsilon);
    }

    [Test]
    public void OutOfRangeValues_AreClamped()
    {
        var obs = Build(
            new Vector3(13f, 0f, -20f),
            new Vector3(100f, 0f, -100f),
            Quaternion.identity);

        Assert.AreEqual(1f, obs.TargetDx, Epsilon);
        Assert.AreEqual(-1f, obs.TargetDz, Epsilon);
        Assert.AreEqual(1f, obs.VelocityX, Epsilon);
        Assert.AreEqual(-1f, obs.VelocityZ, Epsilon);
        Assert.AreEqual(1f, obs.TargetDistance, Epsilon);
    }

    [Test]
    public void InvalidScale_ThrowsInsteadOfProducingNaN()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => PlanarObservationMath.Build(
                Vector3.zero,
                Vector3.zero,
                Quaternion.identity,
                0f,
                5f,
                true));
    }
}
```

### 10.1. Unit test không thay Play Mode integration

Những phép thử trên xác nhận **logic chuẩn hóa và tên trường**, nhưng **không tự chứng minh** thứ tự sáu câu lệnh `sensor.AddObservation` trong Agent chưa bị người khác sửa hoặc Inspector `Space Size` đã đúng.

Trong Play Mode test/integration, cần:

- Kiểm Behavior Parameters **Space Size = 6**, **Stacked Vectors = 1**, action continuous count **2**.
- Đặt Rigidbody/Target theo đúng trạng thái `(3,4)` và vận tốc `(2,−1)`, yêu cầu **một decision**; xác nhận vector thực được gửi tới sensor tương ứng schema.
- Chạy thêm với target missing, episode reset, arena yaw 90° và nhiều Agent clone.
- Xem Unity Console, trainer logs để phát hiện **number-of-observations mismatch**, NaN hoặc Inference shape errors.
- Có test/QA giữ bản **schema manifest v1** bên cạnh model; không chỉ dựa vào **chạy không exception** vì tráo slot nhưng vẫn cùng size có thể không báo lỗi.

**Khi API `VectorSensor`/`ISensor` thay đổi theo package version**, viết test integration theo version đang dùng; không hardcode một constructor test-only trích từ bản ML-Agents khác rồi coi đó là test production.

## 11. Kích thước quan sát và Stacked Vectors

### 11.1. `Space Size` là số float mỗi step

Với sáu lệnh `AddObservation(float)`:

```text
CollectObservations, one decision:
[target_dx, target_dz, velocity_x, velocity_z, distance, has_target]
             exactly 6 floats
```

- **Vector Observation Space Size = 6** ở `Behavior Parameters`.
- **Stacked Vectors = 1** theo baseline.
- Nếu chọn **Stacked Vectors = 3**, network nhận lịch sử 3 observation frames có 18 scalar values cho sensor này (với padding lúc khởi đầu), nhưng **Space Size cấu hình cho một step vẫn là 6**, **không đổi thành 18**.
- Nếu thêm `sensor.AddObservation(Vector3 angularVelocity)`, vector sẽ tăng **3** phần tử: thành 9 nếu không xóa slot cũ. Đây là **schema version khác** và phải reconfigure Behavior Parameters + retrain.
- Nếu Agent nhận danh sách `n` kẻ địch thay đổi số lượng, không thể gọi AddObservation mỗi enemy mà không giới hạn: cần **fixed maximum + padding/validity flags** hoặc `BufferSensor` đúng ngữ nghĩa và version.

### 11.2. Đừng trộn nhiều kiểu sensor vào cùng phép tính

`[Observable]`, `RayPerceptionSensorComponent`, `CameraSensorComponent` và `BufferSensorComponent` có pipeline/shape khác. Trong ML-Agents, các sensors có thể được **sắp xếp theo tên** và có các observation tensors riêng; nếu muốn dùng thêm chúng, bảo đảm tên sensor unique, version và shape ổn định, không suy “giữ đúng thứ tự” chỉ có nghĩa **thứ tự trong CollectObservations**.

**Bài này deliberately không thêm sensor khác**, để học viên kiểm được chính xác 6 slots. Trong production, nên có **schema table cho toàn bộ sensor list**, bao gồm observation shape và input order trong từng sensor.

### 11.3. Thay shape trong training vs inference

Một model huấn luyện với `reach-planar-v1` không thể tự hiểu `reach-planar-v2` nếu v2 thay đơn vị/slot/shape. Nếu đổi **x/z** thành **z/x** nhưng vẫn size=6, runtime có thể **không cảnh báo**: đầu vào hợp kiểu nhưng sai nghĩa. Với v2 hãy:
1. Viết schema manifest mới.
2. Viết test values/rotation và so với oracle mới.
3. Huấn luyện model **từ đầu hoặc fine-tune có đánh giá rõ** theo quy trình ML, không giả định weights cũ vẫn phù hợp.
4. Đóng gói đúng **model artifact + normalization constants + action specification + Unity build**.
5. Chạy canary/playtests có seed cố định và trạng thái ngoài phân bố train.

## 12. Huấn luyện thử với PPO, giữ nguyên một schema

Ví dụ `config/ReachTargetPlanar.yaml` là **nội dung học viên có thể tạo trong project/training workspace**, không phải một file worker ghi vào repository ở bước này:

```yaml
behaviors:
  ReachTargetPlanar:
    trainer_type: ppo
    hyperparameters:
      batch_size: 1024
      buffer_size: 10240
      learning_rate: 3.0e-4
      beta: 5.0e-3
      epsilon: 0.2
      lambd: 0.95
      num_epoch: 3
      learning_rate_schedule: linear
    network_settings:
      normalize: false
      hidden_units: 128
      num_layers: 2
    reward_signals:
      extrinsic:
        gamma: 0.99
        strength: 1.0
    max_steps: 500000
    time_horizon: 64
    summary_freq: 10000
```

**Giải thích quan trọng:**

- `ReachTargetPlanar` ở YAML phải trùng `Behavior Name` trong `Behavior Parameters`.
- `normalize: false` nghĩa là **trainer không áp running mean/variance normalization bổ sung**. C# đã chuẩn hóa deterministic theo thang 10 m, 5 m/s. Nếu thử `normalize: true`, coi đó là **thử nghiệm cấu hình mới**, bảo đảm pipeline train và inference tương thích.
- PPO/hyperparameters trong block **là giá trị thí nghiệm minh họa**, không tối ưu cho mọi game. Reward có ±1 và `−0.001/decision`, max steps 500; cần quan sát episode reward/success/time-to-target qua runs chứ không chỉ loss.
- Khi scaling action/ForceMode/DecisionPeriod thay đổi, **môi trường MDP thay đổi**; một lần train mới không còn chỉ thử “observation normalization” nữa.
- Nhiều bản Python `mlagents-learn` có ràng buộc Python/package versions. Cài theo **ML-Agents release package** đang dùng, không dùng bừa phiên bản mới nhất nếu Unity package và trainer không khớp.

### 12.1. Lệnh chạy mẫu

```bash
# Tạo Python env theo hướng dẫn release của Unity ML-Agents,
# cài ML-Agents trainer tương thích với Unity package.

mlagents-learn config/ReachTargetPlanar.yaml --run-id=reach-v1-seed01

# Khi terminal báo kết nối, mở Unity Editor và nhấn Play.
# Hoặc chỉ định --env=<path-to-built-environment>
# nếu đã build binary tương thích cho training.
```

Đây là **lệnh minh họa**, **chưa chạy trainer** trong lượt soạn bài. `Behavior Type = Default` và Editor không gắn inference model khi train; kiểm Unity Console nhận kết nối Academy/trainer, training logs ghi đúng behavior name và số agents.

### 12.2. Những metric nên giữ

| Metric | Ý nghĩa | Cẩn thận |
| --- | --- | --- |
| Episode reward (moving average) | Tổng reward một episode. | Reward cao không đồng nghĩa success nếu reward shaping sai. |
| Goal reach rate | Episode tới target / eligible episodes. | Phải đếm đúng mẫu số, phân biệt timeout/failure. |
| Median steps to goal | Độ dài episode đến đích. | Decision Period/Max Step phải giữ giống giữa runs. |
| Collision / out-of-bounds | Sai lầm hành vi | Cần domain-specific test, không tự coi là reward. |
| Observation saturation % | Bao nhiêu phần tử bị clamp. | Clipping nhiều làm mất phân biệt trạng thái. |
| Observation invalid count | NaN/Infinity/missing reference. | Nếu cao phải điều tra physics/config, không che bằng normalization. |
| Inference latency | Thời gian một decision trên device. | Không suy FPS game chỉ từ trainer throughput. |

Đặc biệt với mục tiêu **thứ tự input**, lưu **schema version + sample vector 6 giá trị đã đối chiếu** cùng checkpoint/model. Một policy có reward cao trên Editor nhưng đọc sai schema sau bản cập nhật Player có thể thất bại ngay khi phát hành.

## 13. Kiểm tra inference: file model và môi trường phải thống nhất

Sau training, artifact model (thường là `.onnx` trong workflow ML-Agents tương ứng) được gắn vào `Behavior Parameters → Model` và `Behavior Type` phù hợp (thường `Inference Only`). Chạy trên **Player build của thiết bị đích**, có GPU/CPU inference constraints thực.

**Bảng kiểm tương thích:**

| Thành phần | Train | Inference | Điều kiện |
| --- | --- | --- | --- |
| `schemaId` | `reach-planar-v1` | `reach-planar-v1` | Khớp **cả nghĩa slot**, không chỉ size. |
| `Vector Observation Space Size` | 6 | 6 | Không đổi. |
| `Stacked Vectors` | 1 | 1 | Không đổi thời gian lịch sử. |
| `D_max / V_max` | 10 m / 5 m/s | 10 m / 5 m/s | Không đổi đơn vị/clip. |
| `ArenaFrame` | yaw-only stable | yaw-only stable | Không biến thành rotation của quả bóng đang lăn. |
| `Continuous Actions` | 2: x, z | 2: x, z | Cùng thứ tự/trục và ForceMode. |
| `Decision Period` | 1 | 1 | Cùng tần suất physics/action. |
| `Unity/ML-Agents package` | version đã khóa | version tương thích | Test build/plugin/backend inference. |
| `Physics settings` | gravity, timestep, mass, damping | tương ứng | Sự khác nhau làm dịch chuyển phân bố velocity. |

Không tự đặt “chỉ cần gắn file .onnx là xong”. Một model có input đúng size nhưng được train trên **world velocity**, còn Player mới gửi **local velocity**, vẫn **hỏng về ngữ nghĩa**.

### 13.1. Kiểm nhiều Scene và nhiều Agents

- Clone một Agent Prefab thành 10 Agent trong 10 sân xoay yaw khác nhau. Mỗi Agent phải dùng **ArenaFrame riêng** và target/physics riêng.
- Dù các sân xoay, trạng thái tương đương phải cho vector **tương đương** (quaternion invariance), không trộn ArenaFrame của Agent A với Target của B.
- Khi dùng physics timestep mới, đo velocity theo units/s và quyết định reward/Max Step phù hợp; không “chia vận tốc cho fixedDeltaTime” để bù frame-rate.
- Với target động, thêm **target velocity** có thể cần thiết cho tối ưu điều khiển; đó là **schema mới**, không nhét tùy tiện vào slot 4 là distance.
- Giới hạn vật lý/forces phải đủ để state không có NaN; ghi diagnostics khi bất thường, không cho trainer học từ input invalid.

## 14. Instrumentation quan sát giá trị mà không làm chậm huấn luyện

**Không gọi `Debug.Log` mỗi lần CollectObservations** cho hàng trăm Agent; log có thể làm chậm simulation và tạo allocation. Nếu cần debug:
- Ghi **một mẫu cụ thể** với vector sáu số và metadata `schemaId/episodeId/step` trong **Development Build hoặc Editor** theo chu kỳ.
- Theo dõi **min/max từng slot, số mẫu NaN/Infinity và số lần clamp** bằng counters, xuất báo cáo theo **100–1.000 decisions**.
- Lưu seed, ArenaFrame orientation, Rigidbody speed, target delta raw, expected six numbers và final six numbers khi tái hiện lỗi.
- Chụp Unity Gizmos **vị trí và vận tốc** để kiểm vector world→local trực quan, không dùng Gizmos như dữ liệu sensor.
- Nếu dùng ML-Agents StatsRecorder/TensorBoard, đối chiếu APIs theo **package đang cài**; đừng nhúng mã giám sát tùy biến chưa được test vào policy production.

### 14.1. Ví dụ phép kiểm số học trong Editor

Đặt script `ObservationSanityProbe.cs` (không cần chạy trainer). Nó dùng **cùng pure helper**, in duy nhất một vector mẫu khi người học chọn từ context menu:

```csharp
using UnityEngine;

public sealed class ObservationSanityProbe : MonoBehaviour
{
    [ContextMenu("Check reach-planar-v1 values")]
    public void Check()
    {
        var obs = PlanarObservationMath.Build(
            new Vector3(3f, 0f, 4f),
            new Vector3(2f, 0f, -1f),
            Quaternion.identity,
            10f,
            5f,
            true);

        Debug.Log(PlanarObservationMath.SchemaId + " [" +
            obs.TargetDx + ", " +
            obs.TargetDz + ", " +
            obs.VelocityX + ", " +
            obs.VelocityZ + ", " +
            obs.TargetDistance + ", " +
            obs.HasTarget + "]");
    }
}
```

Kết quả mong đợi, lưu ý dấu và decimal separator của môi trường hiển thị:

```text
reach-planar-v1 [0.3, 0.4, 0.4, -0.2, 0.5, 1]
```

**Điểm cần nhớ:** script trên **không kiểm `VectorSensor` thực** hoặc Behavior Parameters. Nó chỉ xác minh helper; vẫn cần Play Mode test và theo dõi cảnh báo size/NaN để bắt lỗi xảy ra khi một lập trình viên đổi thứ tự AddObservation riêng trong Agent.

## 15. Chẩn đoán sai lệch thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước xử lý |
| --- | --- | --- |
| Báo “observation size mismatch”. | `Space Size` không bằng số float thực, hoặc nhánh if bỏ một số AddObservation. | Đếm từng slot, tính Vector2=2, Vector3=3; cố định schema. |
| Cùng 6 float nhưng policy đột nhiên đi lùi. | Thứ tự velocity/position bị tráo hoặc world/local frame khác bản train. | So schema index 0–5 và sample oracle `[0.3,0.4,0.4,-0.2,0.5,1]`. |
| Agent xoay sân thì lệch hành động. | Observation dùng world nhưng action dùng local, hoặc ngược lại. | Dùng ArenaFrame giống nhau cho delta, velocity, actions. |
| Ball lăn làm input đích quay liên tục. | Lấy rotation của mesh/Rigidbody làm frame. | Dùng ArenaFrame/yaw root ổn định. |
| Agent chạy quá đích không biết phanh. | Chỉ quan sát vị trí, mất velocity hoặc velocity chỉ có magnitude. | Giữ `velocity_x/velocity_z` có dấu. |
| Cự ly 1 m và 9 m cho input gần giống. | Dùng `relative.normalized` thay vì chia `D_max`. | Chuẩn hóa theo thang cố định. |
| Khoảng cách gần như luôn 1. | `D_max` quá nhỏ, nhiều clip. | Đo saturation, sửa arena/task scale rồi version schema. |
| Velocity gần như luôn 0. | `V_max` quá lớn hoặc đọc sai Rigidbody/transform. | Kiểm units/s, Rigidbody động, timestep, peak velocities. |
| Vận tốc 1 m/s biến thành 50 lần giá trị. | Nhân/chia `fixedDeltaTime` sai với `linearVelocity`. | Đọc property vận tốc trực tiếp, scale bằng m/s. |
| Agent thiếu mục tiêu và model input lệch. | Có `if(target!=null)` bao quanh AddObservation. | Zero-pad + `has_target`, luôn 6 floats. |
| Chính sách học tốt trong Train nhưng fail trên Android. | Physics step, scale/config, ONNX model/schema hoặc frame khác. | Freeze build/model manifest; device smoke test. |
| Reward cao nhưng success thấp. | Reward shaping bị exploit hoặc đo reward thay vì goal rate. | Kiểm success/episode length, reward causality. |
| Mỗi lần reset Agent giật mạnh. | Không reset linear/angular velocity, Rigidbody còn momentum. | Reset cả physics state trong `OnEpisodeBegin`. |
| Đặt Stacked Vectors=3 nhưng nhập Space Size=18. | Nhầm base observation size với stacked total. | Giữ Space Size=6, stack=3 nếu cố ý đổi schema. |
| Chạy nhiều Arena có cùng target object. | Reference dùng chung gây reset/observation leak chéo. | Mỗi instance có dependencies riêng. |
| Trainer fail sau khi thêm RayPerceptionSensor. | Thêm sensor với shape/name mới, model cũ không khớp. | Version full sensor list, train/evaluate lại. |
| Frame time tăng khi bật debugging. | In hàng nghìn Debug.Log trong CollectObservations. | Sample/aggregate định kỳ, Profiler đo overhead. |
| Trainer nhận NaN/Infinities. | Physics lỗi, chia 0, scale không finite, invalid transform. | Validate scales/rigidbody, log QA counter, không che lỗi lâu dài. |

**Trình tự debug:** **schema size/order → đơn vị/thang → world/local frame → tính đúng velocity từ physics → reset/decision timing → reward/action → trainer/model version → device inference**. Đừng tăng số layer neural network để giải quyết một đầu vào sai thứ tự.

## 16. Ma trận kiểm thử và thử nghiệm A/B

### 16.1. Ma trận chấp nhận

| ID | Test case | PASS khi |
| --- | --- | --- |
| **M01** | Agent ở (0,0,0), Target (3,0,4), velocity (2,0,-1). | Chính xác `[0.3, 0.4, 0.4, -0.2, 0.5, 1]`. |
| **M02** | Xoay toàn sân cùng delta/velocity 90° yaw. | Sáu giá trị không đổi trong sai số số thực. |
| **M03** | Target biến mất giữa decision. | Vẫn 6 số; velocity giữ slot 2/3, hasTarget=0. |
| **M04** | Target tại ngay vị trí Agent. | Distance=0, hasTarget=1. |
| **M05** | Target cách đúng 10 m theo X. | TargetDx=1, distance=1. |
| **M06** | Target xa 13 m với thang 10 m. | Có clamp, counter saturation tăng; không có NaN. |
| **M07** | Velocity −5 m/s ở Z. | VelocityZ=−1, không mất dấu. |
| **M08** | Velocity >5 m/s. | Clip được ghi nhận, cân nhắc thang speed. |
| **M09** | D_max hoặc V_max = 0/NaN. | Validate/cảnh báo trước train; không đưa NaN vào policy. |
| **M10** | Đổi thứ tự `AddObservation` nhưng giữ size 6. | Schema review/test oracle phát hiện lỗi **semantic mismatch**. |
| **M11** | Đổi thứ tự 6 slots thành 7 hoặc 5. | Space Size mismatch bị phát hiện, cấu hình không được để sai. |
| **M12** | Stacked Vectors từ 1→3. | Base Space Size=6; quyết định thử schema/history mới có train. |
| **M13** | Thêm `Vector3` observation. | Đếm +3 slots; version/Behavior Parameters cập nhật. |
| **M14** | Hai Agent cùng task ở hai Arena xoay yaw khác nhau. | Observation/action semantics tương đương. |
| **M15** | Ngắt episode và reset. | Position/rotation/velocity/angularVelocity reset, không mang momentum. |
| **M16** | Physics velocity có Y nhưng task phẳng XZ. | Slot vẫn chỉ lấy X/Z, không đột nhiên có thêm slot. |
| **M17** | Rigidbody2D ở task XY. | Có schema/code 2D riêng, không cố dùng 3D vector sai trục. |
| **M18** | DecisionPeriod=1 train rồi đổi 5 inference. | Test phát hiện môi trường không tương đương, không so reward trực tiếp. |
| **M19** | Model v1 gắn vào Player đổi scales 10/5→20/10. | Gate version chặn hoặc yêu cầu model/schema tương thích. |
| **M20** | Model v1 gắn vào Player chỉ tráo slot target/velocity. | Gate schema/version/test oracle chặn dù size=6. |
| **M21** | 100 Agents chạy đồng thời. | Không tạo managed array mới mỗi CollectObservations; đo GC/CPU. |
| **M22** | Player build Android/iOS/PC (nếu target). | Hành động đúng theo model và physics constraints đã test. |
| **M23** | Target không đủ thông tin điều khiển (moving target). | Đánh giá failure, lên schema mới nếu cần target velocity. |
| **M24** | Model đạt reward train cao nhưng test trên seeds mới. | Đo success rate, steps-to-goal và generalization, không tuyên bố chỉ từ reward. |

### 16.2. A/B có kiểm soát: raw observations vs chuẩn hóa

Tạo hai nhóm **trước khi huấn luyện**:

| Thuộc tính | A — baseline lỗi/không chuẩn hóa | B — schema v1 đề xuất |
| --- | --- | --- |
| Relative position | Raw world delta X/Z (unit m), có thể magnitude lớn. | Local yaw delta / 10, clamp. |
| Velocity | Raw world velocity X/Z (m/s). | Local yaw velocity / 5, clamp. |
| Distance | Raw distance m. | Clamp(distance / 10, 0–1). |
| Has target | 0/1, fixed slot. | 0/1, fixed slot. |
| Number/order of slots | **Cùng 6 slot names/order** trong cả hai runs. | Cùng 6 slot names/order; khác preprocessing. |
| Reward/action/episodes | Giữ giống B. | Giữ giống A. |
| PPO/config/compute | Cùng hyperparameters, ngân sách steps và seeds. | Cùng A. |

**Điểm cần thận trọng:** nếu A dùng world frame trong khi B dùng local frame thì bạn đang thay đổi **hai yếu tố** (frame và scale), không chỉ normalization. Để đo riêng hiệu ứng normalization, dùng **cùng local frame** trong A/B và chỉ so raw vs divided/clipped; phép thử xoay frame là **experiment khác**. Có thể tạo **A0 world/raw, A1 local/raw, B local/normalized** để phân tách hai giả thuyết.

Quy trình so sánh:
1. Đóng băng Scene/physics/actions/reward/MaxStep và danh sách training seeds.
2. Train **nhiều seed riêng**, không lấy một run “đẹp” đại diện toàn bộ. Ghi model/checkpoint, observation schema và trainer config của từng run.
3. Đánh giá trên tập **holdout spawn positions, arena yaw và tình huống gần biên** không xuất hiện nguyên dạng trong training.
4. Báo **median/variance success rate, steps-to-goal, clipped inputs, out-of-bounds failures, inference latency**.
5. Nếu B tốt hơn A, có bằng chứng cho pipeline B dưới điều kiện test; chưa được kết luận B tối ưu cho mọi game.

### 16.3. A/B sai thứ tự là thử nghiệm âm tính (không phát hành)

Trong **test sandbox**, cố tình hoán đổi slot 0 và slot 2 khi dùng model v1, nhưng vẫn gửi 6 float. Test nên cho thấy **shape checker có thể không bắt được semantic mismatch**; phát hiện nhờ **schema hash, oracle vector hoặc hành vi xuống cấp**. Không tự dùng policy bị phá như bản phát hành thật; luôn kiểm lại schema manifest và rollback model/schema theo cặp.

## 17. Bài tập tự kiểm tra

Các bài độc lập, tự làm trước khi mở phần đối chiếu.

### Bài 1 — Tính observation

Agent ở gốc, Target (3,0,4) m, Velocity (2,0,−1) m/s, Arena không xoay, D_max=10, V_max=5. Viết đúng **6 giá trị theo slot 0–5**.

### Bài 2 — Tráo hai slot

Một lập trình viên đổi `sensor.AddObservation(velocityX)` lên trước `targetDx` nhưng không đổi `Space Size`. Model đã train có còn hiểu đúng không? Vì sao có thể không báo lỗi dimension?

### Bài 3 — Khoảng cách là gì?

Target cách Agent 5 m và 10 m trên cùng hướng; tại sao `(target−agent).normalized` làm Agent không phân biệt được gần/xa? Cách mã hóa giữ được độ dài?

### Bài 4 — Vận tốc có dấu

Agent đi theo Z âm với `−2 m/s`, thang `V_max=5 m/s`. Slot `velocity_z` là bao nhiêu? Nếu chỉ gửi `magnitude`, thông tin gì bị mất?

### Bài 5 — Target null

Target biến mất sau một frame; Agent vẫn chuyển động. Có được bỏ qua ba AddObservation về target và gửi mỗi velocity không? Viết vector phù hợp khi vận tốc normalized `(0.4,−0.2)`.

### Bài 6 — World và local

Sân xoay 90° quanh Y, nhưng code chỉ quay delta về local, còn velocity giữ world. Điều gì sai về ý nghĩa của input và cách sửa?

### Bài 7 — Stacking

Với base `Space Size = 6`, nếu đặt `Stacked Vectors = 3`, policy có bao nhiêu scalar của vector sensor đó? Cần sửa `Space Size` thành 18 không?

### Bài 8 — Clipping

Task hợp lệ có target cách 15 m nhưng thang D_max=10 m, quan sát khoảng cách thành 1. Hai khoảng cách 15 m và 30 m có được phân biệt từ slot distance không? Giải pháp nào hợp lý?

### Bài 9 — Rigidbody Unity 6

`Rigidbody.linearVelocity` là world-space hay local-space? Có nên chia thêm `Time.fixedDeltaTime` để lấy vận tốc theo m/s không?

### Bài 10 — Train và inference

Mô hình được train với schema `reach-planar-v1`, D_max=10, V_max=5, trật tự [dx,dz,vx,vz,d,flag]. Player mới giữ sáu slot nhưng đổi D_max=20, V_max=10. Có thể triển khai thẳng model cũ không? Cần quản lý artifact nào?

### Tự đối chiếu

1. **Bài 1:** `[0.3, 0.4, 0.4, −0.2, 0.5, 1.0]`.
2. **Bài 2:** **Không đảm bảo.** Vị trí/velocity bị hoán đổi về ngữ nghĩa; số float vẫn 6 nên checker chỉ kiểm shape có thể không báo. Restore order hoặc version schema/retrain.
3. **Bài 3:** `Vector3.normalized` biến cả hai thành vector hướng có độ dài 1. Chia từng thành phần delta cho **D_max cố định** và gửi distance/D_max nếu cần.
4. **Bài 4:** `−2/5=−0.4`. Magnitude làm mất hướng, không biết Agent đi theo Z dương hay âm.
5. **Bài 5:** **Không bỏ slot**. Vector `[0,0,0.4,−0.2,0,0]` (với velocity giữ nguyên), cờ cuối phân biệt missing.
6. **Bài 6:** Hai nhóm feature ở **khác frame**; dùng cùng `Quaternion.Inverse(arenaFrame.rotation)` cho delta và velocity, action cũng tương ứng.
7. **Bài 7:** 3×6 = **18 scalar** sau stacking, nhưng **base Space Size vẫn là 6**; đổi stacks cần train/infer tương thích.
8. **Bài 8:** **Không** qua slot distance đã bị clamp về 1. Tăng D_max phù hợp, hạn chế arena bounds/terminate out-of-bounds hoặc dùng scaling mới có version/retrain.
9. **Bài 9:** `Rigidbody.linearVelocity` là **world-space velocity, đơn vị Unity units/giây**; không chia fixedDeltaTime thêm. Đổi sang frame local rồi chia V_max.
10. **Bài 10:** **Không coi là an toàn**. Nghĩa phân bố input đổi dù size giống; kiểm và version **schema/scales/behavior/model/physics/trainer config**, huấn luyện hoặc đánh giá lại có kiểm chứng.

## 18. Checklist bàn giao và nguồn Unity chính thức

### 18.1. Checklist trước khi chạy trainer

- [ ] Chốt `schemaId=reach-planar-v1` và bảng sáu slot 0–5 theo đúng **thứ tự, tên, đơn vị**.
- [ ] Chọn **ArenaFrame yaw ổn định**; cả target delta, Rigidbody velocity và actions được biến đổi theo cùng frame.
- [ ] Dùng **relative target position**, không đưa world absolute coordinates vô ích khi task cần tính tương đối.
- [ ] Không dùng `Vector3.normalized` thay cho scale khoảng cách cần giữ độ dài.
- [ ] `D_max/V_max` là hằng số **dương, finite**, phù hợp arena/physics; kiểm saturation.
- [ ] `hasTarget` có slot cố định; target null vẫn trả đúng sáu float, không đổi nhánh.
- [ ] `CollectObservations` phát **đúng 6 AddObservation(float)** ở cùng thứ tự mỗi decision.
- [ ] `Behavior Parameters.Space Size=6`, `Stacked Vectors=1`, `Continuous Actions=2` theo lab.
- [ ] Không có sensor/Observable extras chưa được đưa vào schema/tensor contract.
- [ ] Rigidbody dynamic phù hợp XZ, `linearVelocity` đọc đúng world units/s; không chia thêm deltaTime.
- [ ] OnEpisodeBegin reset **position, rotation, linear/angular velocity**, target reset đúng owner.
- [ ] Reward/action/frequency/MaxStep được ghi cùng run, không thay khi thử riêng normalization.
- [ ] NUnit math tests PASS với oracle `[0.3,0.4,0.4,−0.2,0.5,1]`.
- [ ] Unit tests kiểm rotation invariance, missing-target padding, clamp và scale invalid.
- [ ] Play Mode integration test xác nhận **sensor thực và Inspector** khớp kích thước.
- [ ] Các dữ liệu bất thường (NaN, saturation, missing reference) được phát hiện bằng diagnostics, không che như thành công.
- [ ] Train config PPO/ML-Agents Unity package và Python trainer **đúng release tương thích**.
- [ ] Model inference gắn cùng **schemaId, scales, action shape, stacked settings và frame semantics**.
- [ ] Test nhiều arena orientations, spawn seeds, edge cases và trên **Player build của target hardware**.
- [ ] Không Debug.Log mỗi decision trong training nhiều Agent; đo overhead/GC nếu thêm instrumentation.
- [ ] Nếu đổi slots/order/scale, **version schema + retrain/evaluate lại**; đừng chỉ đổi `Space Size`.

### 18.2. Nguồn chính thức và tra cứu theo package version

- [Unity ML-Agents — Agent observations/best practices](https://unity-technologies.github.io/ml-agents/Learning-Environment-Design-Agents/): `CollectObservations`, cố định chiều và thứ tự, normalization, stacking.
- [Unity ML-Agents — Tạo learning environment](https://unity-technologies.github.io/ml-agents/Learning-Environment-Create-New/): Agent/Target/velocity example, reward và action loop.
- [Unity ML-Agents 3.0 API — CollectObservations](https://docs.unity.cn/Packages/com.unity.ml-agents%403.0/api/Unity.MLAgents.Agent.CollectObservations.html): `VectorSensor` và thứ tự quan sát.
- [Unity ML-Agents 3.0 API — Behavior Parameters](https://docs.unity.cn/Packages/com.unity.ml-agents%403.0/api/Unity.MLAgents.Policies.BehaviorParameters.html): behavior policy, brain settings.
- [Unity ML-Agents — Trainer Configuration File](https://unity-technologies.github.io/ml-agents/Training-Configuration-File/): PPO `network_settings.normalize`, hyperparameters và training metrics.
- [Unity ML-Agents — GitHub repository](https://github.com/Unity-Technologies/ml-agents): package releases, version compatibility, examples và migration docs.
- [Unity 6.7 — Rigidbody.linearVelocity](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/rigidbody/linearvelocity): world-space và units/giây.
- [Unity — Quaternion.Inverse](https://docs.unity3d.com/ScriptReference/Quaternion.Inverse.html): đổi hướng world-space sang stable frame.
- [Unity — Mathf.Clamp](https://docs.unity3d.com/ScriptReference/Mathf.Clamp.html): giới hạn numeric inputs và lựa chọn clipping.

**Ghi nhớ:** Đối với `CollectObservations`, **chuẩn hóa tốt** không chỉ là giữ số nằm giữa −1 và 1, mà phải **giữ nghĩa và thứ tự của từng slot qua mọi frame**. Khoảng cách giữ **độ lớn theo thang D_max**, vận tốc giữ **hướng có dấu và độ lớn theo V_max**, cả hai cùng **ArenaFrame**; mục tiêu không tồn tại vẫn có **padding + validity flag**.

Trong **GAME_UNITY**, workflow đáng tin là **định nghĩa schema và số slot → chuẩn hóa/thống nhất tọa độ → cài CollectObservations cố định → kiểm số học/rotation bằng NUnit → test sensor thật trong Play Mode → train PPO cùng scales → gắn đúng model/schema vào Player → đánh giá trên thiết bị đích**. Một mô hình có **6 số đúng kích thước nhưng sai thứ tự** vẫn có thể chạy mà quyết định hoàn toàn sai; vì vậy schema contract và phép thử giá trị mẫu phải là một phần của quy trình huấn luyện và phát hành.


