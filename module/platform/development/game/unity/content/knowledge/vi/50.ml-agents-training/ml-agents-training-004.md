# Ánh xạ hành động di chuyển trong OnActionReceived và chạy đối chứng bằng Heuristic

> **Chương:** Huấn luyện với ML-Agents  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Giả sử bạn tạo một tác tử trong Unity: một quả cầu phải di chuyển trên sàn tới điểm đích. Policy của ML-Agents xuất hai số liên tục, nhưng quả cầu không di chuyển, hoặc chạy theo đường chéo nhanh hơn đường thẳng. Khi chuyển Behavior Parameters sang **Heuristic Only**, phím W lại không làm tác tử tiến về phía đích. Các hiện tượng này thường không bắt nguồn từ thuật toán huấn luyện; chúng xuất phát từ **hợp đồng ánh xạ hành động** chưa rõ ràng giữa ML-Agents và mã điều khiển Unity.

Trong ML-Agents, `OnActionReceived(ActionBuffers)` là điểm **nhận và diễn giải hành động** từ nguồn đã chọn: policy huấn luyện, mô hình suy luận hoặc `Heuristic`. Hàm `Heuristic(in ActionBuffers)` chỉ phải **ghi các giá trị hành động vào cùng cấu trúc buffer**, không tạo một hệ chuyển động riêng. Nhờ đó, khi bật Heuristic Only, bạn kiểm thử chính xác logic gameplay mà mô hình sau này sẽ sử dụng.

Bài học xây một bài thực hành tự chứa: tác tử đi trên mặt phẳng **X–Z**, hai continuous actions điều khiển trục ngang/tiến, `Rigidbody.MovePosition` thực hiện dịch chuyển ở bước vật lý, Heuristic nhận input bàn phím hoặc hướng đích theo quy tắc, và các lượt chơi được đo bằng **thành công, thời gian, số bước, reward**. Các dữ kiện tọa độ/giới hạn trong bài là **giả định của phòng thí nghiệm**, không phải quy chuẩn cho mọi game.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả đường đi **observations → policy/Heuristic → ActionBuffers → OnActionReceived → gameplay**.
2. Thiết lập `Behavior Parameters` cho **Continuous Actions = 2**, `Discrete Branches = 0` và vector observations đúng số chiều.
3. Gán action index 0 thành **di chuyển X**, index 1 thành **di chuyển Z**, kèm miền giá trị và đơn vị.
4. Chuẩn hóa đầu vào để không tăng tốc theo đường chéo và không tin action nằm đúng miền nếu cấu hình sai.
5. Tách **đọc hành động** khỏi **áp lực/chuyển động** ở `FixedUpdate` một cách nhất quán.
6. Viết `Heuristic(in ActionBuffers)` cho bàn phím và chế độ điều khiển tự động theo hướng đích.
7. Biết vai trò của `DecisionRequester`, `Decision Period`, `Max Step` và `Time.fixedDeltaTime` trong một so sánh công bằng.
8. Cung cấp observations đúng thứ tự/khả năng chuẩn hóa, không làm lệch action space khi đổi nguồn hành động.
9. Thêm reward, điều kiện kết thúc episode và reset không phụ thuộc vào FPS hiển thị.
10. Chạy Play Mode với Heuristic Only để kiểm tra đường đi, giới hạn sân, điểm thưởng/phạt.
11. Lập bảng đối chứng Heuristic–policy trên cùng bài thử và biết giới hạn của baseline điều khiển bằng tay.
12. Khắc phục các lỗi phổ biến trước khi huấn luyện hoặc đưa mô hình vào player build.

## 2. ML-Agents gọi Heuristic và OnActionReceived thế nào?

### 2.1. Luồng dữ liệu

```mermaid
flowchart TD
    A["CollectObservations: vị trí agent + vector tới đích"] --> B["Behavior Parameters / Agent"]
    B --> C{"Behavior Type"}
    C -- "Heuristic Only" --> D["Heuristic: phím hoặc auto-steer"]
    C -- "Default + trainer" --> E["Python trainer gửi actions"]
    C -- "Inference Only" --> F["Model inference gửi actions"]
    D --> G["ActionBuffers: continuous[0], continuous[1]"]
    E --> G
    F --> G
    G --> H["OnActionReceived: đọc và chuẩn hóa"]
    H --> I["FixedUpdate: Rigidbody.MovePosition"]
    I --> J["Reward / EndEpisode / Reset"]
    J --> A
```

Đây là mô hình khái niệm, không cam kết một lời gọi đến từng method ở đúng thứ tự khung hình trong mọi phiên bản package. Điều quan trọng là **các nguồn hành động phải đi qua một hợp đồng ActionBuffers**. Huấn luyện và Heuristic không nên chứa hai logic gameplay trái nhau.

### 2.2. Ba chế độ Behavior Type

| Chế độ | Nguồn hành động mong đợi | Mục tiêu |
| --- | --- | --- |
| **Heuristic Only** | `Heuristic(in ActionBuffers)` của script Agent. | Kiểm thử mapping, điều khiển tay hoặc baseline quy tắc. |
| **Default** | Khi kết nối trainer phù hợp, actions từ huấn luyện; hành vi fallback phụ thuộc setup/model/package. | Tạo trải nghiệm training qua ML-Agents Python. |
| **Inference Only** | Mô hình đã gán, tương thích package/runtime. | Chạy policy đã huấn luyện trong player. |

**Không suy rằng đổi Behavior Type tự thay đổi cách game di chuyển.** `OnActionReceived` vẫn phải nhận đúng **hai số** và giải mã chúng theo cùng một mapping.

### 2.3. Khi nào Agent nhận quyết định?

Một `Agent` cần được **yêu cầu quyết định**. Cách đơn giản cho ví dụ là thêm **Decision Requester**:

- `Decision Period = 1`: yêu cầu quyết định ở mỗi nhịp quyết định tương ứng bước Academy; với setup chuẩn ở ví dụ, thường đồng bộ với vật lý.
- `Take Actions Between Decisions`: nếu có tùy chọn này, hiểu nó điều khiển việc lặp xử lý action giữa các lượt quyết định, không phải phép nhân vận tốc.
- Nếu không dùng Decision Requester, code phải tự gọi `RequestDecision()`/`RequestAction()` trong nhịp phù hợp.

Một Agent có `OnActionReceived` đúng nhưng **không được request action** có thể đứng yên. Ngược lại, khi đặt `Decision Period = 5`, việc tích lũy một “bước dịch chuyển cố định” **mỗi lần nhận action** khiến tốc độ phụ thuộc vào số quyết định, không phản ánh thời gian thực.

**Trong bài này:** `Decision Period = 1`, `Time.fixedDeltaTime = 0,02s`, và di chuyển thực hiện **một lần mỗi `FixedUpdate`** theo vận tốc mục tiêu đã giải mã. Khi tăng Decision Period, hướng gần nhất được giữ lại cho các physics ticks giữa những lần quyết định (action-hold); cần hiểu thiết kế này nếu mở rộng dự án.

## 3. Định nghĩa hợp đồng hành động trước khi viết mã

### 3.1. Hai continuous actions trên mặt phẳng X–Z

Ta chọn action space:

| Index | Tên | Miền nhận vào | Ý nghĩa |
| --- | --- | --- | --- |
| `ContinuousActions[0]` | `moveX` | `[-1, 1]` | Dịch trái/phải theo **world X**. |
| `ContinuousActions[1]` | `moveZ` | `[-1, 1]` | Dịch lùi/tiến theo **world Z**. |

Các cặp thường gặp:

| Hai action | Hướng mong đợi | Ghi chú |
| --- | --- | --- |
| `(0, 0)` | Đứng yên | Không tự đổi state sang chạy. |
| `(1, 0)` | Sang phải | World +X. |
| `(-1, 0)` | Sang trái | World -X. |
| `(0, 1)` | Tiến | World +Z. |
| `(0, -1)` | Lùi | World -Z. |
| `(1, 1)` | Chéo phải–tiến | Chuẩn hóa độ lớn về tối đa 1. |
| `(2, -3)` | Đầu vào ngoài miền | Clamp từng thành phần rồi chuẩn hóa; nên theo dõi vì policy thường được kỳ vọng trong miền [-1,1]. |

**Không đánh tráo world-space và local-space.** Demo giả định nhân vật không xoay, sàn hướng world X–Z. Với game góc nhìn camera hoặc nhân vật có `Transform.rotation`, cần quyết định chính xác hướng action theo camera/local basis rồi **áp dụng giống hệt cho Heuristic lẫn policy**.

### 3.2. Vì sao chuẩn hóa vector đường chéo?

Nếu code dùng:

```csharp
Vector3 direction = new Vector3(1f, 0f, 1f);
Vector3 delta = direction * speed * Time.fixedDeltaTime;
```

Độ dài direction là `sqrt(2) ≈ 1,414`. Như vậy agent đi chéo nhanh hơn **41,4%** so với đi dọc khi cùng `speed`.

Giải pháp giới hạn độ lớn:

```csharp
Vector2 input = new Vector2(moveX, moveZ);
Vector2 normalized = Vector2.ClampMagnitude(input, 1f);

Vector3 displacement = new Vector3(
    normalized.x, 0f, normalized.y
) * speed * Time.fixedDeltaTime;
```

`ClampMagnitude` khác với `Normalize()` luôn đặt magnitude = 1. Với analog stick input `(0,3; 0)`, ta muốn nhân vật di chuyển khoảng **30% tốc độ tối đa**, không tự tăng lên 100%.

### 3.3. Action không phải vận tốc theo đơn vị m/s

Action `(1,0)` có nghĩa **yêu cầu** di chuyển phải hết mức. Vận tốc thật được chuyển đổi thành:

\[
\mathbf{v}_{xz} = s\,\operatorname{ClampMagnitude}(\mathbf{a},1)
\]

với `s` là tốc độ tối đa (Unity units/second). Một physics tick có thời gian \(\Delta t\) sẽ dịch chuyển:

\[
\Delta\mathbf{p}_{xz} = \mathbf{v}_{xz}\Delta t
\]

Ví dụ `s = 3 units/s`, `Time.fixedDeltaTime = 0,02s`, action `(1,0)` dẫn đến displacement **0,06 unit/tick** nếu không bị giới hạn/tương tác vật lý.

Không nhân tốc độ bằng `Time.deltaTime` trong `OnActionReceived` rồi lại nhân `fixedDeltaTime` trong `FixedUpdate`; đó là **nhân thời gian hai lần**.

### 3.4. Không trộn discrete action với continuous action

Một thiết kế **discrete** khác có thể dùng một branch gồm năm lựa chọn {đứng, trái, phải, trước, sau}. Khi đó xử lý là `actions.DiscreteActions[0]` và `Branch Size = 5`. Đó là **action space khác**; không để Behavior Parameters đặt discrete rồi code lại đọc `ContinuousActions[0]` và `[1]`.

Bài này giữ **2 continuous / 0 discrete** để điều khiển analog và thử cả phím lẫn hướng tự động.

## 4. Dựng phòng thí nghiệm Unity

### 4.1. Scene và đối tượng

Tạo một scene `MoveToGoalLab` mới:

| Object | Thiết lập minh họa | Vai trò |
| --- | --- | --- |
| `Floor` | Plane tại (0,0,0), scale (1,1,1). | Sàn 10 × 10 Unity units. |
| `ArenaCenter` | Empty tại (0,0,0). | Tâm giới hạn world X–Z. |
| `SpawnPoint` | Empty tại (-3,5; 0,5; -3,5). | Vị trí bắt đầu agent. |
| `Goal` | Sphere/marker tại (3,5; 0,5; 3,5). | Vị trí đích, không chặn collider agent. |
| `MoveAgent` | Sphere tại SpawnPoint, scale khoảng 0,8. | `Agent` + Rigidbody + Collider + script. |
| `Main Camera` | Nhìn từ trên xuống. | Dễ thấy hướng action. |
| `Directional Light` | Ánh sáng mặc định. | Quan sát rõ agent và goal. |

Các dấu phẩy trong số `(-3,5; 0,5; -3,5)` dùng **quy ước thập phân Việt Nam**: tọa độ C# tương ứng `(-3.5f, 0.5f, -3.5f)`; goal tương ứng `(3.5f, 0.5f, 3.5f)`. Dấu chấm phẩy chỉ ngăn cách ba thành phần tọa độ.

Đặt `halfExtent = 4,5` (world X và Z trong `[-4,5; +4,5]` quanh `ArenaCenter`), `moveSpeed = 3`, `successRadius = 0,7`, `maxPhysicsSteps = 400`. Từ SpawnPoint tới Goal chênh 7 units trên mỗi trục, quãng đường ngắn nhất:

\[
d = \sqrt{7^2+7^2} \approx 9{,}90\ \text{units}
\]

Ở 3 units/s, Agent đi thẳng theo hướng Goal có thể đạt vùng đích trong khoảng **3,1–3,3 giây** (ước lượng theo radius và physics ticks), thấp hơn giới hạn `400 × 0,02 = 8s`.

**Đây là sân không có vật cản** để chỉ kiểm action mapping. Thêm tường/obstacle về sau đòi observations, collision và baseline heuristic phức tạp hơn.

### 4.2. Cấu hình MoveAgent

Thêm các component:

1. `Sphere Collider`, dùng kích thước phù hợp; sàn có collider.
2. `Rigidbody`: `Is Kinematic = true`, `Use Gravity = false`, giữ trục Y/rotation cố định.
3. `PlaneMoveAgent` (script ở mục 5).
4. `Behavior Parameters` của ML-Agents.
5. `Decision Requester`.

Cấu hình **Behavior Parameters**:

| Thuộc tính | Giá trị bài thử |
| --- | --- |
| `Behavior Name` | `MoveToGoal` |
| `Behavior Type` | **Heuristic Only** trong bước đầu |
| `Vector Observation / Space Size` | **4** |
| `Stacked Vectors` | **1** |
| `Continuous Actions` | **2** |
| `Discrete Branches` | **0** |
| Model | Chưa gán khi kiểm Heuristic |
| `Max Step` của Agent | **0** (không dùng giới hạn step nội bộ Agent ở demo này) |

**Decision Requester:** đặt `Decision Period = 1`. Nếu đặt `Max Step` trong Agent **khác 0**, Unity có thể kết thúc episode theo số bước Agent riêng và làm log thời gian ở script không khớp; trong bài, timeout được tính **theo số FixedUpdate ticks**.

Hãy dùng **ML-Agents package phiên bản phù hợp Unity Editor** đang chạy. Chỉ sử dụng `Unity.MLAgents`, `Unity.MLAgents.Actuators` và `Unity.MLAgents.Sensors`; không cần Python trainer để chạy Heuristic Only.

### 4.3. Input cho Heuristic

Mã mẫu dùng `Input.GetAxisRaw("Horizontal")` và `Input.GetAxisRaw("Vertical")` thuộc **legacy Input Manager**, vốn thường có mappings A/D, W/S và các phím mũi tên.

- Nếu project bật **Active Input Handling = Input Manager (Old)** hoặc **Both**, cách đọc này phù hợp.
- Nếu project chỉ bật **Input System Package (New)**, đọc `Keyboard.current`/InputActions từ package mới và chuyển thành **chính hai giá trị [-1,1]**.
- Không cố gọi legacy `Input.GetAxisRaw` trong project new-input-only rồi kết luận Heuristic hỏng.
- Bấm focus vào **Game view** trước khi kiểm phím.

ML-Agents **không** quyết định game phải dùng Input System nào; contract action của Agent mới là điều cần nhất quán.

## 5. Ví dụ Agent hoàn chỉnh: một đường chuyển động dùng chung

Tạo `Assets/Scripts/Agents/PlaneMoveAgent.cs` trong project thực hành. Mã minh họa dùng `Rigidbody` **kinematic** để làm movement dễ tái hiện. Với nhân vật dùng lực/động lực học, cần thiết kế lại điều khiển và observations; không sao chép `MovePosition` lên Rigidbody dynamic đang dùng solver forces rồi coi là hệ physics đúng.

```csharp
using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;

[RequireComponent(typeof(Rigidbody))]
[RequireComponent(typeof(Collider))]
public sealed class PlaneMoveAgent : Agent
{
    [Header("Arena references")]
    [SerializeField] private Transform arenaCenter;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform goal;

    [Header("Movement & episode")]
    [SerializeField, Min(0.1f)]
    private float halfExtent = 4.5f;

    [SerializeField, Min(0.1f)]
    private float moveSpeed = 3f;

    [SerializeField, Min(0.1f)]
    private float successRadius = 0.7f;

    [SerializeField, Min(20)]
    private int maxPhysicsSteps = 400;

    [Header("Heuristic & evaluation")]
    [SerializeField] private bool autoSteerHeuristic = false;
    [SerializeField] private bool logEpisodeResults = false;
    [SerializeField] private string evaluationLabel = "heuristic";

    private Rigidbody body;
    private Vector2 desiredMove;
    private int physicsSteps;
    private bool warnedWrongActionCount;

    public override void Initialize()
    {
        body = GetComponent<Rigidbody>();
        body.isKinematic = true;
        body.useGravity = false;
        body.constraints = RigidbodyConstraints.FreezePositionY |
                           RigidbodyConstraints.FreezeRotation;

        if (arenaCenter == null ||
            spawnPoint == null ||
            goal == null)
        {
            Debug.LogError(
                "Assign ArenaCenter, SpawnPoint and Goal.", this);
            enabled = false;
        }
    }

    public override void OnEpisodeBegin()
    {
        if (!enabled || body == null || spawnPoint == null)
            return;

        // Mỗi episode bắt đầu từ cùng cấu hình để
        // kiểm mapping trước khi thêm randomization.
        desiredMove = Vector2.zero;
        physicsSteps = 0;

        body.position = spawnPoint.position;
        body.rotation = Quaternion.identity;
    }

    public override void CollectObservations(VectorSensor sensor)
    {
        // Đúng 4 giá trị cho Vector Observation Space Size=4.
        // Arena song song world X/Z, không xoay.
        Vector3 position = body.position;
        Vector3 center = arenaCenter.position;
        Vector3 toGoal = goal.position - position;

        sensor.AddObservation(
            (position.x - center.x) / halfExtent);
        sensor.AddObservation(
            (position.z - center.z) / halfExtent);
        sensor.AddObservation(
            toGoal.x / (2f * halfExtent));
        sensor.AddObservation(
            toGoal.z / (2f * halfExtent));
    }

    public override void OnActionReceived(
        ActionBuffers actions)
    {
        // Một chỗ duy nhất giải mã action, bất kể
        // Heuristic, trainer hay inference model.
        var continuous = actions.ContinuousActions;

        if (continuous.Length != 2)
        {
            desiredMove = Vector2.zero;

            if (!warnedWrongActionCount)
            {
                warnedWrongActionCount = true;
                Debug.LogError(
                    "Behavior Parameters phải có " +
                    "đúng 2 continuous actions.", this);
            }

            return;
        }

        float x = continuous[0];
        float z = continuous[1];

        if (float.IsNaN(x) || float.IsInfinity(x))
            x = 0f;

        if (float.IsNaN(z) || float.IsInfinity(z))
            z = 0f;

        Vector2 input = new Vector2(
            Mathf.Clamp(x, -1f, 1f),
            Mathf.Clamp(z, -1f, 1f));

        // Không cộng hai nguồn di chuyển, không
        // chuẩn hóa mọi analog input lên 100%.
        desiredMove = Vector2.ClampMagnitude(input, 1f);
    }

    public override void Heuristic(
        in ActionBuffers actionsOut)
    {
        var continuous = actionsOut.ContinuousActions;

        if (continuous.Length != 2)
            return;

        Vector2 input;

        if (autoSteerHeuristic)
        {
            // Đối chứng quy tắc: đi thẳng tới goal.
            Vector3 delta = goal.position - body.position;

            input = new Vector2(delta.x, delta.z);
            input = input.sqrMagnitude > 0.000001f
                ? input.normalized
                : Vector2.zero;
        }
        else
        {
            // Input Manager (Old/Both); nếu dùng new-only
            // thay bằng InputActions rồi vẫn ghi 2 actions.
            input = new Vector2(
                Input.GetAxisRaw("Horizontal"),
                Input.GetAxisRaw("Vertical"));

            input = Vector2.ClampMagnitude(input, 1f);
        }

        continuous[0] = input.x;
        continuous[1] = input.y;
    }

    private void FixedUpdate()
    {
        if (!enabled || body == null || goal == null)
            return;

        physicsSteps++;
        AddReward(-0.001f); // Chi phí thời gian, mỗi physics tick.

        Vector3 movement = new Vector3(
            desiredMove.x, 0f, desiredMove.y);

        Vector3 next = body.position +
            movement * moveSpeed * Time.fixedDeltaTime;

        Vector3 offset = next - arenaCenter.position;

        if (Mathf.Abs(offset.x) > halfExtent ||
            Mathf.Abs(offset.z) > halfExtent)
        {
            AddReward(-0.25f);
            FinishEpisode("out-of-bounds", false);
            return;
        }

        Vector2 toGoal = new Vector2(
            goal.position.x - next.x,
            goal.position.z - next.z);

        if (toGoal.sqrMagnitude <=
            successRadius * successRadius)
        {
            AddReward(1f);
            FinishEpisode("goal", true);
            return;
        }

        if (physicsSteps >= maxPhysicsSteps)
        {
            AddReward(-0.25f);
            FinishEpisode("timeout", false);
            return;
        }

        // Di chuyển đúng một lần / physics tick.
        // OnActionReceived chỉ cập nhật desiredMove.
        body.MovePosition(next);
    }

    private void FinishEpisode(string reason, bool success)
    {
        if (logEpisodeResults)
        {
            Debug.Log(
                "[MoveEpisode] label=" + evaluationLabel +
                "; outcome=" + reason +
                "; success=" + success +
                "; ticks=" + physicsSteps +
                "; seconds=" +
                (physicsSteps * Time.fixedDeltaTime).ToString("F2") +
                "; reward=" +
                GetCumulativeReward().ToString("F3"));
        }

        EndEpisode();
    }
}
```

### 5.1. Những bất biến quan trọng của mã

1. **Chỉ `OnActionReceived` giải mã actions.** Heuristic và policy không tự gọi `MovePosition`.
2. `Heuristic` **ghi đủ hai slot**, không trả về Vector3 hay gọi `EndEpisode`.
3. **MovePosition một lần mỗi physics tick**, dùng `fixedDeltaTime` thay vì số lần quyết định.
4. `Vector2.ClampMagnitude` giữ tốc độ chéo ≤ tốc độ thẳng.
5. Tính reward/time penalty theo **FixedUpdate** để không thay đổi chỉ vì `Decision Period`; khi đổi decision frequency vẫn phải kiểm hành vi điều khiển.
6. **Quan sát chính xác 4 số**, thứ tự ổn định trong training/inference.
7. Episode dùng start/goal cố định để học viên kiểm mapping; **training thật cần randomize** nếu muốn tổng quát hóa.
8. `GetCumulativeReward()` dùng cho báo cáo cuối episode; log được tắt mặc định để tránh overhead khi huấn luyện nhiều episode.
9. Demo giới hạn theo **world X/Z**; arena xoay, camera-relative input hoặc vật cản yêu cầu thiết kế khác.
10. Mã không dùng callback va chạm để kết thúc episode: đạt đích được xác định theo **khoảng cách dự kiến trên X/Z**, giúp phép thử tránh phụ thuộc tag/trigger collider.

### 5.2. Về việc đặt `Rigidbody.position` lúc reset

`OnEpisodeBegin` đặt trực tiếp `body.position` để teleport kinematic agent về SpawnPoint; **không** dùng `MovePosition` để “đi” về vị trí spawn. Nếu các cảm biến/Collider/physics queries khác được gọi ngay sau teleport trong cùng bước, có thể cần bảo đảm đồng bộ transforms/physics theo thiết kế (`Physics.SyncTransforms` khi có nhu cầu cụ thể). Trong demo không có overlap query ngay sau reset nên giữ tối giản.

Khi reset nhiều objects, đặt lại **target, obstacles, velocity/forces, timer, subscriptions và trạng thái pool** theo đúng cơ chế của game. Với Rigidbody **dynamic**, cần reset velocity/angular velocity hợp phiên bản Unity; demo kinematic không mô phỏng lực quán tính.

### 5.3. Giới hạn của ví dụ

- Hướng `autoSteerHeuristic` luôn **đi thẳng tới goal**; nó không né vật cản.
- Chỉ kiểm tra giới hạn hình vuông và khoảng cách Goal, chưa có penalty cho chạm tường vật lý/đối thủ.
- Trong nhánh success, code gọi `EndEpisode` trước khi MovePosition tới điểm cuối: **đây là phép đo đạt vùng đích theo vị trí dự kiến**, phù hợp lab, không phải hệ hit detection cho game thương mại.
- Nếu yêu cầu collision accuracy với nhiều vật cản, cần dùng physics contacts/casts và kiểm collision resolution thực tế.
- Input đọc legacy axis. Project chỉ có Input System mới phải điều chỉnh nguồn phím nhưng **giữ nguyên hai actions**.
- Không thêm sensor ảnh/Rangefinder vào Behavior Parameters rồi quên cập nhật model observation space khi huấn luyện.

## 6. Kiểm tra bằng Heuristic điều khiển tay

### 6.1. Bật chế độ thủ công

Trong Inspector:

- `Behavior Parameters → Behavior Type = Heuristic Only`.
- `Continuous Actions = 2`, `Discrete Branches = 0`.
- `Vector Observation Space Size = 4`, `Stacked Vectors = 1`.
- `Decision Requester → Decision Period = 1`.
- `PlaneMoveAgent → Auto Steer Heuristic = false`.
- `Log Episode Results = true`; `Evaluation Label = heuristic-manual`.
- Kiểm tra Input Manager mapping và focus Game view.

Bấm Play và thử:

| Thao tác | Kỳ vọng | Nếu sai, kiểm gì? |
| --- | --- | --- |
| Không bấm phím | Agent đứng yên. | `desiredMove` có bị giữ từ episode trước không? |
| Giữ D / Right | Agent đi **+X**. | Có đảo dấu action[0]? |
| Giữ A / Left | Agent đi **-X**. | Input axis `Horizontal` có hoạt động? |
| Giữ W / Up | Agent đi **+Z**. | Action[1] có bị dùng làm Y không? |
| Giữ S / Down | Agent đi **-Z**. | Có world/local basis nhầm không? |
| Giữ W + D | Agent đi chéo, không nhanh ~1,414 lần. | Thiếu ClampMagnitude? |
| Đi tới Goal | Episode kết thúc `goal`, rồi reset. | `successRadius`, spawn/goal references? |
| Đi vượt biên | Episode kết thúc `out-of-bounds`. | `halfExtent`, ArenaCenter? |
| Đứng yên tới timeout | Episode kết thúc sau ~8 s. | DecisionRequester/MaxStep/FixedUpdate? |

### 6.2. Quan sát output mong đợi

Khi `Log Episode Results` được bật, Console có thể hiện dòng mẫu:

```text
[MoveEpisode] label=heuristic-manual;
outcome=goal; success=True; ticks=207;
seconds=4.14; reward=0.793
```

**Đây là kết quả minh họa, không phải đo thực tế.** Giá trị có thể khác do đường đi và nhịp physics. Trong ví dụ reward = `+1` khi đến Goal trừ `0.001 × 207` thời gian, nên `0,793` (không phát sinh penalty khác); nếu bạn đổi reward shaping, phép tính cũng đổi.

### 6.3. Một lỗi phổ biến: Heuristic tự di chuyển object

**Sai về thiết kế đối chứng:**

```csharp
public override void Heuristic(in ActionBuffers actionsOut)
{
    // Không nên: chỉ bàn phím mới làm dịch chuyển.
    transform.Translate(
        Input.GetAxisRaw("Horizontal") * Time.deltaTime,
        0f,
        Input.GetAxisRaw("Vertical") * Time.deltaTime);
}
```

Code này có thể làm Agent chạy trong Heuristic Only, nhưng model inference qua `OnActionReceived` có thể không có đường di chuyển giống vậy. **Bản đúng:** `Heuristic` chỉ ghi `actionsOut.ContinuousActions[0..1]`; mọi nguồn đi qua cùng `OnActionReceived` và `FixedUpdate`.

## 7. Đối chứng Heuristic tự động và policy

### 7.1. Vì sao thêm auto-steer?

Điều khiển bằng tay phụ thuộc kỹ năng người chơi, độ trễ bàn phím và đường đi họ chọn. Một **scripted Heuristic** điều khiển hướng thẳng tới Goal cho kết quả có thể tái hiện trên sân không vật cản. Nó đóng vai trò **baseline rule-based**, không phải “mô hình RL đã huấn luyện”.

Trong script, bật:

- `Behavior Type = Heuristic Only`.
- `Auto Steer Heuristic = true`.
- `Evaluation Label = heuristic-scripted`.
- `Log Episode Results = true`.

Mỗi lần `Heuristic` được gọi, nó tính vector tới Goal, ghi hai actions đã chuẩn hóa. `OnActionReceived` và `FixedUpdate` **không thay đổi**. Kết quả dự kiến: Agent đi theo đường chéo ngắn nhất, đến gần Goal trong khoảng ~3,1–3,3 giây với các thông số lab.

**Lưu ý:** một scripted heuristic đi thẳng có thể là baseline rất mạnh trong sân đơn giản. Khi thêm chướng ngại, nó có thể đâm vào tường; phải nâng observations/rules hoặc xác định baseline khác, không kết luận “policy kém” từ kịch bản không tương xứng.

### 7.2. Đối chứng với policy đã học

Sau khi có mô hình học thích hợp:

1. Đảm bảo **cùng scene, action mapping, observation shape, speed, rewards và giới hạn**.
2. Gán mô hình tương thích với phiên bản Unity ML-Agents/inference runtime đang dùng.
3. Chọn `Behavior Type = Inference Only` cho lượt policy evaluation.
4. Đặt `Evaluation Label = policy-inference`, bật log episode để ghi kết quả.
5. Giữ `Decision Period = 1` và `Time.fixedDeltaTime = 0,02s` giống Heuristic.
6. Thu kết quả đủ lượt với **cùng tập start/goal/obstacles** (trong demo khởi đầu là một vị trí cố định).
7. Không thay code `OnActionReceived` để policy có tốc độ tối đa khác baseline.
8. So sánh tỷ lệ thành công, trung vị số ticks, thời gian vật lý và tổng reward.

Không lấy training reward trong Python và so trực tiếp với một log Play Mode trên scenario khác. Training có thể dùng môi trường random, nhiều agents hoặc `Time.timeScale` khác; cần chạy **một evaluation protocol riêng**.

### 7.3. Khi nào dùng `Behavior Type = Default`?

Trong quá trình huấn luyện, thiết lập Behavior Type phù hợp kết nối trainer và `Behavior Name = MoveToGoal`; dùng Python ML-Agents trainer đúng phiên bản package. Sau khi huấn luyện xong, chạy inference với model tương thích để so đối chứng.

Không giả định một mô hình từ Unity/package phiên bản khác luôn import/chạy được. Đảm bảo Behavior Parameters có **đúng hai continuous outputs và bốn vector observations** như lúc train; thay số chiều hoặc thứ tự quan sát mà giữ model cũ có thể gây lỗi hoặc hành vi vô nghĩa.

Mục tiêu trọng tâm của bài vẫn là **hợp đồng actions và Heuristic validation**; file PPO trainer/config và hyperparameters chuyên sâu thuộc quy trình huấn luyện riêng.

## 8. Thiết kế phép đối chứng có thể tái hiện

### 8.1. Một bảng so sánh cần ghi những gì?

Để không kết luận dựa trên cảm giác, hãy đo ít nhất:

- **Success rate:** số episodes kết thúc ở Goal / tổng episodes.
- **Physics ticks to goal:** số lần `FixedUpdate` từ reset đến thành công; tính riêng cho các episodes thành công.
- **Simulation seconds:** `ticks × Time.fixedDeltaTime`. Khác **wall-clock time** khi thay `Time.timeScale` hoặc tốc độ training.
- **Cumulative reward:** cộng tất cả rewards/penalties cho mỗi episode, gồm thất bại.
- **Failure modes:** timeout, out-of-bounds, physics/contact issues nếu có.
- **Action quality:** đầu vào có NaN/Infinity hoặc mismatch size không?
- **Scenario ID:** tọa độ start/goal, obstacles, random seed, reward/physics settings.
- **Runtime metadata:** Unity/ML-Agents versions, Behavior Type, model file/version, build ID và device khi đo player.

Với cùng reward shaping của demo, một episode thành công sau `T` ticks (không penalty khác) nhận:

\[
R_{\mathrm{success}} = 1 - 0{,}001\,T
\]

Một lượt timeout ở tick 400 nhận:

\[
R_{\mathrm{timeout}} = -0{,}001\cdot400 - 0{,}25 = -0{,}65
\]

Các công thức này giải thích log, **không** đồng nghĩa reward là phép đo trực tiếp trải nghiệm người chơi hay policy quality cho mọi nhiệm vụ.

### 8.2. Protocol A/B gợi ý

1. **Đóng băng cùng scene** và môi trường, mọi prefabs/Collider/goal.
2. Kiểm `Time.fixedDeltaTime` và `Decision Period = 1` cho cả hai chế độ.
3. Đặt `Max Step = 0` nếu timeout nằm trong script và giữ `maxPhysicsSteps = 400`.
4. Chạy **Heuristic Only + Auto Steer = true**, `evaluationLabel = heuristic-scripted`.
5. Ghi log ít nhất 30 episodes; không tự thay spawn/goal giữa hai lượt.
6. Đổi sang **Inference Only + model đã huấn luyện** tương thích action/observation shape.
7. Ghi log cùng số episodes, `evaluationLabel = policy-inference`.
8. Không đổi `moveSpeed`, `successRadius`, rewards, player build flags hoặc arena.
9. Tính success rate, median ticks của **thành công**, số timeout, mean reward toàn bộ lượt.
10. Xác minh trên **player target** nếu dự định phát hành model, không chỉ Editor.

Lượt **Heuristic bàn phím** có thể ghi thêm để kiểm UX/input, nhưng khác người điều khiển và thời gian phản ứng nên không phải baseline tự động có phương sai thấp.

### 8.3. Bảng số liệu hoàn toàn giả định

Dữ liệu dưới đây là **minh họa toán học**, không phải kết quả đã chạy Unity:

| Chế độ | Lượt | Thành công | Success rate | Median ticks khi thành công | Mean reward (minh họa) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Heuristic bàn phím | 30 | 22 | 73,3% | 205 | +0,41 |
| Heuristic tự hướng đích | 30 | 30 | 100% | 154 | +0,846 |
| Policy inference | 30 | 27 | 90% | 178 | +0,675 |

Với các giả định đơn giản rằng các lượt thành công có gần số ticks trung vị và các lượt thất bại chủ yếu timeout ở 400 ticks, bảng reward có thể được kiểm sơ bộ:

- Scripted Heuristic: \(1 - 0{,}001\cdot154 = 0{,}846\).
- Manual: \((22\cdot0{,}795 + 8\cdot(-0{,}65))/30 \approx 0{,}41\).
- Policy: \((27\cdot0{,}822 + 3\cdot(-0{,}65))/30 \approx 0{,}675\).

**Mean reward và median ticks trong bảng chỉ là số tưởng tượng nhất quán với giả định trên**, không được nhập vào báo cáo thử nghiệm thật. Trên thực tế, median và mean của một phân bố không có quan hệ tuyến tính bắt buộc; phải tính từ **từng episode log**.

### 8.4. Tính công bằng khi sân có nhiều tình huống

Chạy 30 lần **cùng SpawnPoint và Goal** chỉ kiểm một bài toán lặp, không đánh giá tổng quát hóa. Để có đánh giá tốt hơn:

- Định nghĩa một **danh sách scenarios** cố định, ví dụ 20 cặp start/goal và vị trí obstacle.
- Mỗi scenario có ID và seed; **cả baseline và model** nhận cùng dữ liệu.
- Với training, randomize positions/goals trong miền hợp lệ để tránh học thuộc một đường đi.
- Với evaluation, **khóa scenario list/seed**, không lấy tập từng dùng optimize model làm toàn bộ điểm kiểm.
- Ghi success rate theo scenario khó/dễ, không chỉ cộng gộp một tỷ lệ chung.
- Tránh thay obstacle collision hoặc reward logic chỉ cho model mà không cập nhật baseline.

Code ở mục 5 cố ý **chưa cài tự randomize**, để người mới nhìn rõ mapping. Nếu thêm scenario controller, hãy đảm bảo `OnEpisodeBegin` đặt start/goal theo scenario ID **trước khi observations đầu tiên được thu**, và cả hai chế độ dùng **cùng sequence**. Không dùng thời gian thực/`Random.Range` không ghi seed rồi tự nhận phép A/B công bằng.

## 9. Kiểm tra observation space và reward trước khi training

### 9.1. Đúng bốn observation theo thứ tự

`CollectObservations` gửi bốn giá trị:

| Index | Ý nghĩa | Khoảng dự kiến khi mọi object ở trong arena |
| --- | --- | --- |
| 0 | `(agent.x − center.x)/halfExtent` | Gần `[-1,1]` |
| 1 | `(agent.z − center.z)/halfExtent` | Gần `[-1,1]` |
| 2 | `(goal.x − agent.x)/(2 × halfExtent)` | Gần `[-1,1]` |
| 3 | `(goal.z − agent.z)/(2 × halfExtent)` | Gần `[-1,1]` |

Ở arena center (0,0,0), spawn (-3.5,0.5,-3.5), goal (3.5,0.5,3.5), halfExtent=4.5:

- Observation 0 ≈ **−0,778**.
- Observation 1 ≈ **−0,778**.
- Observation 2 ≈ **+0,778**.
- Observation 3 ≈ **+0,778**.

Nếu observation 2 ra khoảng 7 thay vì 0,778, có thể bạn quên **chia \(2\cdot halfExtent\)**. Việc chuẩn hóa không phải yêu cầu cứng mọi policy, nhưng các observation scales quá khác nhau thường làm training khó.

### 9.2. Không đổi observation shape sau training

Giả sử đã train model với thứ tự:

`[agentX, agentZ, goalDeltaX, goalDeltaZ]`

Sau đó bạn đổi script thành:

`[goalDeltaX, goalDeltaZ, agentX, agentZ]`

Tổng số dimensions vẫn bằng 4, nên không phải lỗi shape; nhưng **ý nghĩa các slot đã đổi**. Mô hình vẫn có thể nhận dữ liệu và đưa ra hướng sai. Vì vậy **số chiều, thứ tự, chuẩn hóa, không gian tọa độ và đơn vị** đều thuộc contract của policy.

Khi thêm ray sensor/visual sensor hoặc velocity observations, phải kiểm cách sensors được đăng ký, total observation specs và khả năng model tương thích; không chỉ tăng `Space Size` một cách cảm tính.

### 9.3. Reward không nên gắn với số lần quyết định ngoài ý muốn

Một lỗi:

```csharp
public override void OnActionReceived(ActionBuffers actions)
{
    AddReward(-0.001f);
    // ...
}
```

Nếu `Decision Period` đổi từ 1 lên 5, số lần `OnActionReceived` được gọi theo cấu hình quyết định/action repeat có thể khác, khiến penalty/time không còn cùng ý nghĩa. Demo gắn time penalty ở **FixedUpdate**, mỗi physics tick một lần.

Điều này không có nghĩa **mọi reward luôn phải đặt trong FixedUpdate**. Reward cho sự kiện thành công, va chạm, hoàn thành mục tiêu có thể đặt ở callback có thẩm quyền phù hợp. Quy tắc là **reward semantics phải gắn đúng sự kiện/thời gian**, tránh double reward khi một callback chạy nhiều lần.

### 9.4. Reward hacking và giới hạn của demo

Demo chỉ có thưởng khi tới Goal, phạt thời gian và vượt biên. Nếu có obstacle thật, một policy có thể tìm cách khai thác reward/teleport/physics nếu có lỗ hổng. Khi mở rộng:

- Chỉ thưởng **một lần** cho mỗi sự kiện hoàn thành.
- Đảm bảo Agent không spawn ngay trong `successRadius` nếu không có chủ đích.
- Không cấp reward vô hạn khi đứng tại đích qua nhiều frame.
- Không kết thúc episode trước khi thống kê success/failure.
- Nếu có collision/trigger, dùng đúng authority và chống callback lặp.
- Test bằng Heuristic và logs trước khi tin trainer progress.

## 10. Kiểm thử tích hợp và đo trên thiết bị đích

### 10.1. Ma trận test tối thiểu

| ID | Cấu hình | Kỳ vọng |
| --- | --- | --- |
| M1 | Heuristic Only, phím D | Di chuyển +X; x actions[0] dương. |
| M2 | Heuristic Only, phím W | Di chuyển +Z; z actions[1] dương. |
| M3 | Giữ W + D | Tốc độ chéo không vượt `moveSpeed`. |
| M4 | Không input | Agent đứng yên, time penalty vẫn tích lũy. |
| M5 | Auto-steer bật | Agent đi tới Goal bằng cùng OnActionReceived. |
| M6 | Đổi Behavior Type sang Inference Only | Policy dùng **same movement code**, không có logic input riêng. |
| M7 | Continuous Actions khác 2 | Có error rõ, không lặng lẽ đọc sai slots. |
| M8 | Observation size khác 4 | Thông số/test báo mismatch, không huấn luyện mù. |
| M9 | Agent ngoài biên | Episode out-of-bounds và reset. |
| M10 | Đến Goal | Reward +1, episode kết thúc và SpawnPoint được reset. |
| M11 | Đứng yên 400 ticks | Timeout sau khoảng 8s simulation. |
| M12 | Input System new-only nhưng dùng legacy API | Có lỗi input; sửa nguồn input, không sửa action mapping. |
| M13 | Decision Period tăng | Hướng được giữ giữa quyết định; tốc độ theo physics tick vẫn kiểm được. |
| M14 | Pause/timeScale hoặc đổi fixedDeltaTime | Ghi lại cấu hình; không so metrics như cùng một điều kiện. |
| M15 | Build player target | Hành vi và input/model hoạt động đúng ngoài Editor. |

### 10.2. Đo performance và determinism đúng mức

Cần phân biệt:

- **Physics ticks** là mốc logic theo `FixedUpdate`; dùng để đánh giá số bước/tốc độ di chuyển trong lab.
- **Wall-clock seconds** có thể khác khi `Time.timeScale`/training acceleration thay đổi.
- **Frame time/FPS** đo trên player dùng Unity Profiler CPU/GPU; không suy từ tổng reward.
- **Model inference cost** phụ thuộc network architecture, backend, thiết bị và phần mềm inference; chỉ đo khi có model thật.
- **GC/allocations**: logging mỗi episode, tạo object mỗi frame hoặc mới dựng observation buffer sai có thể gây noise.
- **Determinism tuyệt đối** không được bảo đảm giữa mọi CPU/OS/Unity physics version; so kịch bản cùng build/settings và đánh giá sai số.

Với Heuristic Only dùng keyboard trên PC, một bản Android touch input cần **action adapter tương đương**; không coi một lỗi do `Input.GetAxisRaw` không được hỗ trợ là lỗi ML policy.

### 10.3. Ghi kết quả ra sao?

Báo cáo nên có: Unity version, ML-Agents package version, training/model ID (nếu có), build target, scene revision, physics fixed timestep, Behavior Parameters screenshot hoặc metadata, số episodes, success rate, median ticks, mean cumulative reward, các failure modes.

Đừng dùng “model chạy tốt hơn” khi chỉ mới kiểm **một video không có dữ liệu**; hãy cho phép người khác tái hiện bằng cùng scenario list/seed và cùng evaluation script.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Heuristic Only nhưng agent đứng yên | Không có DecisionRequester/RequestDecision, Game view không focus hoặc Input legacy bị tắt. | Kiểm Behavior Type, quyết định và Input Handling. |
| W làm agent bay lên | Đọc action[1] thành world **Y** thay vì **Z**. | Chuyển `new Vector3(x, 0, z)`; khóa trục Y. |
| A/D bị đảo | Action[0] trái/phải sai dấu hoặc camera-relative mapping không nhất quán. | Xác định world/local axes và thử (+1,0),(-1,0). |
| Agent chạy chéo nhanh hơn | Không chuẩn hóa vector hoặc cộng hai dịch chuyển riêng. | `Vector2.ClampMagnitude(input,1)` trước khi nhân speed. |
| Analog stick nhẹ vẫn full speed | Dùng `input.normalized` ngay cả magnitude nhỏ. | Clamp magnitude thay vì normalize tất cả. |
| Agent không chạy khi inference nhưng Heuristic chạy | Sai action space/model, không assign model, version incompatibility hoặc observations khác. | Kiểm model/action shape 2, obs size 4, logs/Behavior Type. |
| Báo out-of-range action index | Behavior Parameters không có 2 continuous actions. | Đặt Continuous=2, Discrete=0; kiểm script đang gắn đúng. |
| Agent chạy nhưng không đến đích | Goal/Spawn references sai; halfExtent quá nhỏ; target ngoài arena. | Kiểm Inspector/tọa độ, test auto-steer trước. |
| Episode timeout quá sớm | `Max Step` nội bộ khác 0 hoặc `maxPhysicsSteps` nhỏ; fixed timestep khác. | Dùng một cơ chế timeout nhất quán. |
| Reward đổi khi chỉnh Decision Period | Penalty đặt trong `OnActionReceived` hoặc action-hold khác. | Gắn time cost với physics tick và so workload. |
| Agent đến đích nhưng không tăng reward | SuccessRadius sai, điều kiện Goal không được xét, reset trước ghi log. | Kiểm distance XZ, `AddReward` trước `EndEpisode`. |
| Episode đầu chạy nhưng episode sau đứng im | Không reset `desiredMove` hoặc state/pool subscriptions. | Reset mọi state ở `OnEpisodeBegin`. |
| Agent đi xuyên/vướng vật lý | Rigidbody mode/Collider sai, MovePosition không phù hợp dynamic-body design. | Kiểm kinematic, Colliders, constraints và physics timestep. |
| Bị giật khi render dù physics đều | Render FPS/interpolation khác physics tick. | Đo fixed ticks, cân nhắc Rigidbody interpolation nếu cần visuals. |
| Phím báo exception new Input System | Script dùng legacy Input trong new-only project. | Dùng InputActions/Keyboard.current, vẫn ghi 2 action slots. |
| Một model học tốt sân cố định nhưng fail sân mới | Overfit start/goal, thiếu observations hoặc randomization. | Train với phân bố nhiều scenes/seed và evaluate held-out cases. |
| Policy đột nhiên chạy sai sau thêm observation | Đổi order/scale/type dù vector count vẫn đúng. | Version observation contract và train lại nếu cần. |
| Training không nhận behavior | Behavior Name/config không khớp, Python/Unity package không tương thích. | So tên `MoveToGoal`, version và logs; không sửa action mapping tùy tiện. |
| Console ngập logs, training chậm | `logEpisodeResults` bật khi chạy nhiều agent/episode. | Tắt log khi train, bật có kiểm soát lúc evaluation. |
| Thành công trong Editor nhưng lỗi trên player | Model inference backend, input, physics/platform khác. | Build target thực, test action/obs và profiler trên thiết bị. |

### 11.1. Thứ tự debug hiệu quả

1. **References:** `ArenaCenter`, `SpawnPoint`, `Goal` đã gắn chưa?
2. **Behavior Parameters:** Continuous=2, Discrete=0, Vector Obs=4, Stacked=1?
3. **Decision:** có DecisionRequester, Period=1, Behavior Type Heuristic Only?
4. **Input:** Game view focus, Horizontal/Vertical đã trả giá trị khi giữ W/A/S/D?
5. **Action:** Heuristic có ghi hai slots, `OnActionReceived` có nhận và clamp không?
6. **Movement:** body kinematic, MovePosition ở FixedUpdate, không bị physics constraints chặn X/Z?
7. **Episode:** success/out-of-bounds/timeout, reward trước EndEpisode, reset start?
8. **Policy:** sau khi Heuristic pass mới kiểm training/inference/model compatibility.

Đừng bắt đầu bằng thay learning rate PPO khi **nhấn W cũng không làm agent đi**. Một hành vi sai trong Heuristic Only chứng minh cần sửa **input/action/physics scene** trước khi bàn đến learning algorithm.

## 12. Bài tập tự luyện

### Bài 1 — Giải mã action

Action Buffer chứa `(0,8; 0,6)` (tương ứng `x=0.8f`, `z=0.6f`), `moveSpeed=3`, `fixedDeltaTime=0,02s`. Agent dịch chuyển bao nhiêu units theo X/Z trong một physics tick khi không bị giới hạn?

### Bài 2 — Lỗi chạy chéo

Một học viên dùng `new Vector3(action[0], 0, action[1]) * speed` mà không clamp vector. Với action `(1,1)`, hệ số tốc độ tăng là bao nhiêu? Vì sao `Normalize()` mọi input không phải sửa đúng cho analog stick?

### Bài 3 — Sai action dimensions

Behavior Parameters đặt **Discrete Branches=1, Branch Size=5** và Continuous Actions=0, nhưng script lại đọc hai phần tử `actions.ContinuousActions`. Nêu triệu chứng và hai hướng sửa có thể lựa chọn.

### Bài 4 — Cùng sân, khác Decision Period

Nhánh A đặt `Decision Period=1`, nhánh B đặt Period=5; cả hai trừ `-0.01` tại mỗi lần `OnActionReceived`. Hai kết quả cumulative reward có công bằng không? Thiết kế lại penalty thế nào?

### Bài 5 — Heuristic và inference khác hành vi

Trong `Heuristic`, một người gọi `transform.Translate` trực tiếp, còn `OnActionReceived` không chứa movement. Heuristic Only vẫn đi tới Goal nhưng Inference Only đứng yên. Hãy sửa đường dữ liệu mà không thay action space.

### Bài 6 — Tính thời gian và reward

Một lượt thành công sau `180 physics ticks` với `fixedDeltaTime = 0,02s`. Demo phạt `-0.001` mỗi tick và thưởng `+1` khi thành công. Tính simulation seconds và cumulative reward nếu không có phạt khác.

### Bài 7 — Observation mismatch vô hình

Model đã train trên vector `[agentX, agentZ, targetDeltaX, targetDeltaZ]`. Lập trình viên giữ Space Size=4 nhưng đảo thành `[targetDeltaX, targetDeltaZ, agentX, agentZ]`. Vì sao không nhất thiết báo exception, nhưng vẫn có thể gây kết quả xấu?

### Bài 8 — Đối chứng đáng tin

Bạn có 30 lượt Heuristic scripted trên sân không vật cản và 30 lượt policy trên sân có tường. Người viết báo cáo nói “Heuristic thắng nên policy không có ích”. Chỉ ra các sai lệch và đề xuất lại protocol.

### Gợi ý tự đối chiếu

**Bài 1:** `0.8² + 0.6² = 1`, vector không bị giảm khi clamp. X = `0.8×3×0.02 = 0.048` unit; Z = `0.6×3×0.02 = 0.036` unit, tổng quãng đường = `0.06` unit.

**Bài 2:** Magnitude `sqrt(2)≈1.414`, nhanh hơn **41,4%** nếu không giới hạn. `Normalize()` biến cả input `(0.2,0)` thành magnitude 1, mất điều khiển analog nhẹ. Dùng `ClampMagnitude(...,1)`.

**Bài 3:** Script báo wrong action count hoặc không có hành động hợp lệ. Một cách sửa: **Continuous=2, Discrete=0**, giữ code X/Z. Cách khác: chọn discrete thật và sửa `OnActionReceived` đọc `DiscreteActions[0]` với bảng 5 lựa chọn; phải thống nhất cả Heuristic và Behavior Parameters.

**Bài 4:** Không: số lần áp penalty phụ thuộc nhịp gọi `OnActionReceived`/action repeat. Nếu muốn chi phí **mỗi physics tick**, đưa penalty vào `FixedUpdate` như demo, cùng fixedDeltaTime và MaxStep/cap; so cả hành vi action-hold giữa quyết định.

**Bài 5:** Heuristic chỉ **ghi action buffer** từ bàn phím, `OnActionReceived` đọc/clamp hai giá trị vào desiredMove, `FixedUpdate` áp chuyển động. Như vậy Heuristic, trainer và inference cùng dùng một gameplay path.

**Bài 6:** Thời gian = `180×0.02 = 3.6s`; cumulative reward = `1 − 180×0.001 = 0.82` nếu không có penalty khác.

**Bài 7:** Mô hình vẫn nhận **4 số**, nên shape hợp lệ nhưng **ngữ nghĩa từng index đã đảo**. Đây là data-contract break không có compile error; phải giữ thứ tự/scale hoặc train lại model, đồng thời version observations.

**Bài 8:** Môi trường và khó khăn khác nên không phải đối chứng. Cố định **scenario list/seed**, cùng start/goal/obstacles, code movement, rewards, fixed timestep, decision period, timeout, version và thiết bị. Chạy nhiều lượt mỗi scenario, ghi success rate và ticks; dùng held-out scenarios để đo tổng quát hóa.

## 13. Checklist trước khi huấn luyện hoặc báo cáo đối chứng

### Hành động và input

- [ ] Đã xác định action[0] là world X và action[1] là world Z, đều trong `[-1,1]`.
- [ ] Behavior Parameters: Continuous=2, Discrete=0; không đọc nhầm action space.
- [ ] Có guard cho NaN/Infinity và action count không khớp.
- [ ] Đã clamp magnitude để không tăng tốc đường chéo.
- [ ] `OnActionReceived` giải mã hành động **một lần**, không tự di chuyển nhân vật trong Heuristic.
- [ ] `Heuristic` ghi đúng hai actions, hỗ trợ nguồn input phù hợp project.
- [ ] Input Manager cũ/Both hoặc new Input System đã được cấu hình đúng.
- [ ] Không nhân `deltaTime` hai lần hoặc gắn displacement vào số decision requests.

### Quan sát, physics và episode

- [ ] CollectObservations gửi đúng 4 values, đúng thứ tự/normalization.
- [ ] ArenaCenter, SpawnPoint, Goal refs gắn đủ, ở trong giới hạn arena.
- [ ] Kinematic Rigidbody, constraints và collider cấu hình đúng cho lab.
- [ ] DecisionRequester có Period=1; các thay đổi về period được ghi lại.
- [ ] Time.fixedDeltaTime được chốt và thống nhất.
- [ ] Max Step của Agent = 0 nếu timeout được script tính theo physics ticks.
- [ ] MovePosition thực hiện trong FixedUpdate, không phụ thuộc tần suất render.
- [ ] Success, out-of-bounds và timeout kết thúc episode đúng một lần.
- [ ] OnEpisodeBegin reset vị trí, desiredMove và bộ đếm.
- [ ] Không cộng reward lặp do trigger/callback hoặc decision frequency.
- [ ] Thử W/A/S/D, không input, đường chéo, goal, biên và timeout trước khi train.

### So sánh, triển khai

- [ ] Heuristic Only thủ công dùng **cùng OnActionReceived** với policy.
- [ ] Heuristic auto-steer được xác nhận là baseline scripted, không phải RL model.
- [ ] Model inference tương thích **2 actions và 4 observations**.
- [ ] Có cùng scenario list/start/goal/seed, rewards, physics tick và time limit giữa các phương án.
- [ ] Báo success rate, median success ticks, simulation seconds, mean reward và failure modes.
- [ ] Phân biệt kết quả **giả định** với số đo thực tế.
- [ ] Đã test player trên thiết bị đích khi chuẩn bị phát hành game.
- [ ] Có Unity/ML-Agents versions, Behavior Parameters/model ID và log test để tái hiện.
- [ ] Không kết luận model tốt/xấu từ một episode hoặc từ training reward trên tập khác.
- [ ] Khi thêm observations, đổi actions, physics hay environment, phải version contract và đánh giá lại.

**Kết luận:** `OnActionReceived` là **điểm chung để giải mã hành động**, còn `Heuristic` là **một nguồn tạo hành động** phục vụ kiểm tra và đối chứng, không phải cơ chế di chuyển khác. Với GAME_UNITY, hãy định nghĩa rõ hai action X/Z, clamp để tốc độ nhất quán, cập nhật chuyển động theo physics tick, giữ observations/reward/reset có thể kiểm chứng và chạy **Heuristic Only trước khi training**. Khi Heuristic, trainer và inference dùng cùng đường gameplay, các số liệu về tỷ lệ đến đích, số bước và phần thưởng mới có giá trị để đánh giá policy trên thiết bị mục tiêu.
