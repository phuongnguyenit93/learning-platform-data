# Đo chi phí suy luận trên thiết bị và thử chuyển sang điều khiển theo luật khi thiếu mô hình

## 1. Bài toán: tác nhân chơi được trong Editor nhưng đứng im trên một thiết bị

Một game Unity có robot tuần tra, tránh chướng ngại và đuổi theo mục tiêu. Nhóm dùng **Unity ML-Agents** huấn luyện một chính sách, đưa mô hình vào Prefab robot và chạy thử trong Editor. Trên máy phát triển, robot di chuyển khá mượt. Nhưng bản Android trên thiết bị cấu hình thấp có thời gian khung hình tăng rõ khi xuất hiện 24 robot; ở một bản Player khác, trường Model trong Prefab bị thiếu hoặc file mô hình không tương thích nên robot không có hành động hợp lệ.

Hai vấn đề cần xử lý **riêng biệt**:

1. **Chi phí suy luận trên thiết bị:** phải biết thời gian, CPU/GPU, bộ nhớ và độ trễ từ quan sát tới hành động trong Player thật. Không thể chỉ nhìn reward khi huấn luyện hoặc FPS của Editor.
2. **Tính sẵn sàng của gameplay:** nếu mô hình không có hoặc không được chấp nhận ở thiết bị đó, robot phải chuyển có kiểm soát sang **điều khiển theo luật (heuristic/rule-based)** hoặc trạng thái an toàn, thay vì đứng im, nhận action cũ hay làm hỏng gameplay.

Bài thuộc chương **Huấn luyện với ML-Agents** của module `GAME_UNITY`: phát triển và phát hành trò chơi Unity, tổ chức Scene, GameObject/Prefab, lập trình C# với `MonoBehaviour` và `Agent`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Nội dung là **suy luận khi game đã được build**, không phải chạy Python trainer trên điện thoại.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt thời gian **thu thập quan sát**, **chạy mô hình**, **áp action**, **vật lý/render** và **độ trễ ra quyết định**.
2. Tạo benchmark ổn định trong Player: cùng Scene, số Agent, tần suất quyết định, thiết bị, model/backend và điều kiện nhiệt.
3. Đọc frame time P50/P95/P99, CPU/GPU workload, thời gian nạp mô hình, bộ nhớ đỉnh và tỷ lệ frame vượt ngân sách.
4. Biết vì sao `DecisionRequester.DecisionPeriod` và `Take Actions Between Decisions` làm thay đổi cả chi phí lẫn cảm giác điều khiển.
5. Xây hành vi `Heuristic` dùng **cùng action space** với policy đã huấn luyện, tách luật điều khiển khỏi trạng thái thưởng và hành động vật lý.
6. Kiểm tra **mô hình có được gán không**, quyết định mode ngay từ đầu, và thiết kế chuyển về luật theo mã lỗi khi runtime không đủ điều kiện.
7. Kiểm thử fallback với thiếu model, sai action/observation spec, lỗi runtime, Scene unload, pause/resume và nhiều thiết bị khác nhau.
8. Tạo release gate không biến “benchmark chưa đo được” thành PASS.

**Ghi chú phiên bản:** Unity ML-Agents có các thành phần `Agent`, `BehaviorParameters`, `DecisionRequester`, `ActionBuffers` và `Heuristic`; hệ suy luận/kiểu asset mô hình có thể thay đổi theo phiên bản package (ví dụ các phiên bản dùng **Barracuda** hoặc **Sentis/Inference Engine**). Ví dụ C# bên dưới dùng các API ML-Agents phổ biến; cần kiểm tài liệu/API của **phiên bản đã khóa trong project** trước khi biên dịch. Không trộn một mẫu NNModel/Barracuda với ModelAsset/Sentis nếu package không tương thích.

## 2. Đường đi của một lần quyết định trong ML-Agents

```mermaid
flowchart TD
    Scene[Unity Scene + Agent + sensors] --> Obs[CollectObservations + cảm biến]
    Obs --> Decision{Chọn hành vi}
    Decision -->|Inference| Model[Mô hình trong Player: CPU/GPU backend]
    Decision -->|Heuristic| Rules[Luật C# trong Heuristic]
    Decision -->|Training| Trainer[External Python trainer khi đang huấn luyện]
    Model --> Actions[ActionBuffers]
    Rules --> Actions
    Trainer --> Actions
    Actions --> Apply[OnActionReceived: kiểm và áp hành động]
    Apply --> Physics[Physics/animation/state Unity]
    Physics --> Scene
```

| Giai đoạn | Ví dụ | Có phải chi phí model inference? |
| --- | --- | --- |
| **Quan sát** | `VectorSensor.AddObservation`, RayPerceptionSensor, CameraSensor, lấy Rigidbody/Transform | **Không**. Đây là chi phí tạo input. |
| **Xử lý cảm biến** | Normalize, stack observations, texture capture, sensor compression | **Không hoàn toàn**; cần đo riêng. |
| **Suy luận** | Chạy các phép toán của model với backend được hỗ trợ | **Có**; cần backend/Profiler thực để quy chi phí. |
| **Hành động** | `OnActionReceived` clamp input, quay robot, `Rigidbody.MovePosition` | **Không**; là game simulation. |
| **Vật lý** | Collision, path/obstacle, rigidbody solving | **Không**, nhưng có thể tăng khi hành động thay đổi đường đi. |
| **Vẽ khung hình** | Mesh/Animator/VFX/URP/HDRP/đổ bóng | **Không**; có thể ảnh hưởng FPS tổng. |
| **Trao đổi với Python** | Dữ liệu trainer trong lúc training | Không phải đường inference độc lập trên Player phát hành. |

**Hai phép đo khác nhau:** “toàn Scene P95 tăng 4 ms khi bật policy” là **chênh lệch end-to-end của benchmark**. Nó **chưa chứng minh** riêng mô hình mất đúng 4 ms, vì quan sát, số hành động, simulation và GPU đều có thể đổi. Muốn đo chi phí inference cụ thể, cần profiler/backend markers chính xác và thí nghiệm có kiểm soát.

### Người chơi cảm nhận cái gì?

Độ trễ nhận thấy có thể gồm **thời gian chờ lần RequestDecision tiếp theo + tiền xử lý sensor + model execution + áp action + physics/render + display presentation**. Một model rất nhanh nhưng chỉ ra quyết định mỗi 10 physics steps vẫn có thể phản ứng chậm. Ngược lại tăng tần suất quyết định có thể tăng tải trên thiết bị mà không giúp chất lượng đáng kể.

## 3. Behavior Parameters: huấn luyện, suy luận và Heuristic

Trên Prefab Agent, `Behavior Parameters` mô tả behavior name, action specification, observations, model và lựa chọn chạy. Các tên mode thường thấy:

| Behavior Type | Khi nào dùng? | Điều cần nhớ |
| --- | --- | --- |
| **Default** | Workflow tự chọn training/inference theo khả năng kết nối của phiên bản ML-Agents | Đừng dựa vào suy đoán “thiếu model chắc tự fallback an toàn”; xác minh behavior thực ở Player. |
| **Inference Only** | Muốn Player dùng model đã gán cho policy | Nếu model/runner không khả dụng, cần kiểm chứng lỗi; không coi mode này là fallback rule-based. |
| **Heuristic Only** | Muốn hành động do `Agent.Heuristic` tạo | Không chạy model; phù hợp với mode dự phòng hoặc rule-only benchmark. |

**`Heuristic` không đồng nghĩa “điều khiển bằng bàn phím”.** Đó là một hàm C# cung cấp action cho Agent. Trong workshop, nó là **luật tự động đuổi mục tiêu và tránh chướng ngại**; vì thế có thể chạy trên Android không có bàn phím. Trong bài khác, Heuristic có thể đọc input người chơi, nhưng làm vậy ở đây sẽ sai mục tiêu.

### Ba trạng thái cần phân biệt

1. **Model asset không được gán**: kiểm tra được sớm khi khởi tạo Prefab.
2. **Model asset có nhưng không tương thích hoặc backend không chạy được**: chỉ kiểm null **không đủ**; cần release validation, shape/behavior checks, device smoke test và tín hiệu lỗi khi chạy.
3. **Model chạy được nhưng quá chậm**: không phải “thiếu model”, nhưng có thể cần chính sách giảm tần suất quyết định, bớt Agent, chọn model nhẹ hơn hoặc chuyển sang luật trên tier thiết bị cụ thể.

Không gộp cả ba vào một log `model missing` vì cách sửa khác nhau.

## 4. Thiết lập ngân sách thời gian cho thiết bị đích

Với màn hình mục tiêu 60 FPS, ngân sách mỗi khung hình là:

```text
Frame budget = 1000 / targetFPS

30 FPS -> 33,33 ms
60 FPS -> 16,67 ms
90 FPS -> 11,11 ms
120 FPS ->  8,33 ms
```

Trong game thật, animation, physics, audio, script, renderer, UI, asset streaming và hệ điều hành cũng dùng ngân sách. **Không dành toàn bộ 16,67 ms cho inference**. Giả sử nhóm quy ước ngân sách CPU model inference **P95 ≤2,5 ms/frame** trên Android A (chỉ là chính sách bài học), thì số này được xác minh bằng **dấu đo backend/Profiler**, không bằng cách lấy FPS trung bình.

### Chi phí theo lần quyết định khác chi phí theo frame

| Chỉ số | Ví dụ | Cách hiểu |
| --- | --- | --- |
| **Inference time per decision** | 0,6 ms/decision | Một hoặc một batch quyết định; cần ghi batching/backend và sample window. |
| **Inference CPU/GPU per frame** | 2,1 ms/frame ở peak | Có thể gồm nhiều Agent được xử lý trong một step; không tự tính bằng tổng từng Agent. |
| **Decision frequency** | 10 quyết định/s/Agent | Tần suất cập nhật policy; cần tách physics Hz và frame FPS. |
| **Action latency** | 80 ms P95 từ quan sát đến hành động có hiệu lực | Ngoài thời gian tính toán còn có thời gian chờ step, queue và rendering. |
| **Frame interval P95** | 19 ms | Khoảng 95% frames không vượt giá trị theo thuật toán đo; là kết quả toàn Player. |
| **Peak process memory** | 710 MB | Bộ nhớ theo metric OS; không đồng nhất với model weight file size. |
| **Model warm-up/load** | 240 ms cold start | Không được trộn vào steady-state inference time. |

**P95 không thể cộng đơn giản:** P95 của inference và P95 physics có thể xảy ra ở các frame khác nhau, còn CPU/GPU có thể pipeline. Không lấy `P95 CPU + P95 GPU` làm P95 frame. Đo trực tiếp tổng frame interval và xem timeline cho nguyên nhân.

## 5. Thiết kế benchmark ba chế độ thay vì chỉ hai

Để biết model có làm chậm game không và fallback có khả thi không, tạo ba **biến thể kiểm thử có cùng môi trường**:

| Variant | Điều đang chạy | Mục tiêu |
| --- | --- | --- |
| **V0 — scripted/reference actions** | Agent/physics/render và hành động đã ghi trước, không thực hiện model | Tham chiếu end-to-end khi không chạy model và Heuristic; cố giữ cùng quỹ đạo. |
| **V1 — rule-based** | `BehaviorType.HeuristicOnly`; luật C# tạo action | Xác định chất lượng gameplay và chi phí heuristic fallback. |
| **V2 — model inference** | `BehaviorType.InferenceOnly`, có model tương thích | Đo gameplay, inference backend và frame time có policy học máy. |

**Điều kiện so sánh:** cùng Scene, GameObjects, số robot, camera path, render scale, graphics API, material/VFX/Animator, physics timestep, OS/build backend, device, nhiệt/nguồn điện và kịch bản. Nếu model V2 chọn đường khác V1 khiến số collision hay animation khác, chênh P95 là **kết quả của cả chính sách và đường đi**, không chỉ thời gian suy luận.

### Dùng cùng hành động tham chiếu có khó không?

Có. Nếu V0 replay actions ở một Scene khác trạng thái, robot có thể đi sai đường hoặc va vật cản khác và workload thay đổi. Một benchmark **inference micro-cost** nên dùng quan sát cố định, batch size cố định và profiler chính xác nếu backend cho phép. Một benchmark **gameplay end-to-end** nên chấp nhận hai policy có hành vi khác nhau nhưng ghi rõ giới hạn khi quy nguyên nhân.

### Quy định reset giữa các lượt

1. Restore Scene/test layout và agent spawn points.
2. Khóa random seed khi có thể; ghi mọi thành phần nondeterministic còn lại (physics, GPU, sensor ray hits).
3. Giữ cùng số Agent active; chỉ thay policy mode.
4. Warm-up model và renderer **riêng**, không xóa các hitches thực tế khỏi bài đo cold start.
5. Đo mỗi cấu hình ít nhất ba lượt hợp lệ; tách mốc phút đầu và phút 20 khi muốn tìm sustained regression.
6. Ghi thứ tự chạy V0/V1/V2 và điều kiện nhiệt để hạn chế thiên lệch do máy nóng dần.

## 6. DecisionRequester: tiết kiệm suy luận hay chỉ giảm tốc phản ứng?

Một `DecisionRequester` thường gọi quyết định theo một chu kỳ Agent/Academy steps. Hai tham số rất quan trọng là:

- **Decision Period:** số step giữa các quyết định mới.
- **Take Actions Between Decisions:** có tiếp tục gọi action với giá trị gần nhất ở các step giữa quyết định hay không.

Giả sử simulation **50 physics/Academy steps mỗi giây** và behavior nhận một decision theo lịch:

| Decision Period | Quyết định mới, xấp xỉ | Hệ quả thường gặp |
| --- | ---: | --- |
| 1 | 50 decisions/s/Agent | Phản ứng nhanh hơn nhưng tốn inference thường xuyên hơn. |
| 2 | 25 decisions/s/Agent | Giảm tần suất decision, có thể tăng trễ phản ứng. |
| 5 | 10 decisions/s/Agent | Giảm số model calls, hành động cần được giữ/phát tiếp theo policy. |
| 10 | 5 decisions/s/Agent | Phù hợp AI chậm, nhưng có thể không đủ cho tránh chướng ngại gần. |

**Đây là phép tính `50 / period` giả định**, không phải cam kết Player luôn đạt đúng 50 steps mỗi giây. `Time.fixedDeltaTime`, Academy stepping và cách gọi `RequestDecision`/`RequestAction` thực tế phải được kiểm. Một model được batch có chi phí không tuyến tính với số quyết định hoặc số Agent.

### Giữ action giữa các decision

Nếu `Take Actions Between Decisions` bật, action cũ có thể tiếp tục được áp trong các step không có inference mới. Với robot dùng vận tốc và `Rigidbody.MovePosition`, điều này giúp tránh đứng–đi–đứng, nhưng cũng có nghĩa robot có thể tiếp tục tiến lên sau khi mục tiêu đã biến mất cho tới khi có decision mới. **Điều kiện an toàn phải kiểm lại trong `OnActionReceived`**.

Nếu tắt, cần thiết kế movement để không bị “khựng” giữa các lần decision. Đừng giảm `DecisionPeriod` và thay `Time.deltaTime` tùy tiện khiến tốc độ chuyển động bị nhân sai; khi xử lý ở physics step, dùng một policy thời gian nhất quán.

### Thử một biến mỗi lượt

Để đo trade-off, giữ model, agent count, action repeat policy và frame cap như cũ; chỉ thay Decision Period từ 1→5. Đo **decision calls/s, backend inference time, P95 frame, hành vi tránh vật cản, thành công nhiệm vụ và action latency**. Một FPS cao hơn nhưng robot đâm tường nhiều hơn **không phải thành công gameplay**.

## 7. Đóng gói mô hình cho Player không cần Python trainer

Khi game đã phát hành, Python trainer không phải thành phần bắt buộc để chạy policy inference. Player dùng model asset và runtime backend đã được build/đóng gói tương thích. Nhưng việc “có file model trong thư mục Assets” **không tự bảo đảm** nó nằm trong gói phát hành và tương thích.

| Điều phải khóa | Bằng chứng |
| --- | --- |
| **Unity Editor + ML-Agents package + inference backend version** | Package lock/build manifest; tránh model import của package khác không kiểm chứng. |
| **Model artifact identity** | File ID/hash, model architecture/observation-action contract, version training/export. |
| **Behavior Name + Action Spec** | Discrete/Continuous branches, số chiều, action bounds và cách mapping thành movement. |
| **Observation Spec** | Số float, thứ tự, normalize/range, stacked observations, sensors bổ sung. |
| **Runtime backend/device** | CPU/GPU inference device hợp lệ, graphics API, OS, chipset/architecture, backend logs. |
| **Player packaging** | Model được gán đúng BehaviorParameters hoặc nguồn được load thật; không phụ thuộc Editor-only asset. |
| **Fallback rule set** | Rule version, safety invariant, chủ sở hữu config và test không có model. |
| **Content/Scene version** | Prefab, sensors, physics settings và gameplay state tương thích với model. |

**CPU vs GPU không phải lựa chọn “GPU luôn nhanh”.** Model nhỏ với ít Agent có thể nhanh hơn trên CPU vì tránh dispatch/readback overhead, trong khi batch lớn có thể phù hợp GPU hơn tùy backend và thiết bị. Cần đo **CPU Main Thread, GPU queue/utilization, latency, memory** trên target; trong Unity version này hay version khác có thể không hỗ trợ mọi inference device.

### Kiểm tra trước phát hành

1. Mở đúng Player Prefab và Behavior Parameters trong profile phát hành.
2. Xác nhận model asset có mặt, type/backend và input/output shape theo contract.
3. Build Release-like Player, chạy smoke test **không có Python trainer**.
4. Theo dõi khi model load/khởi tạo, hành động đầu tiên và runtime exceptions.
5. Thử cấu hình cố ý thiếu model ở bản QA để xác minh fallback, **không làm điều đó trực tiếp trên bản production của người chơi**.

Một model được tải qua Addressables hoặc CDN cần quy trình load/version/integrity riêng. Cho tới khi được xác minh và gán hợp lệ, behavior phải dùng luật hoặc trạng thái an toàn. Đừng giả định sửa URL/remote catalog cũng cập nhật tự động model runner đã tạo trong Player.

## 8. Setup Scene workshop và contract của robot

Một Scene 3D `InferenceLab` gồm mặt sàn, vài chướng ngại, điểm đích và Prefab robot:

```text
InferenceLab (Scene)
├── Floor + Obstacles (Collider, Layer 'Obstacle')
├── TargetMarker (Transform)
├── RobotSpawner (tạo đúng N Agents theo kịch bản)
├── BenchmarkScenarioRunner (điều khiển seed/mốc đo)
├── PerformanceHUD (QA only; không log mỗi frame)
└── RobotAgent.prefab
    ├── Rigidbody (Is Kinematic = true trong ví dụ)
    ├── Collider
    ├── Behavior Parameters
    │   ├── Behavior Name = SteeringRobot
    │   ├── Vector Observation Space Size = 4
    │   ├── Stacked Vectors = 1
    │   ├── Continuous Actions = 2; Discrete = 0
    │   └── Model = assigned model hoặc null để test fallback
    ├── Decision Requester
    │   ├── Decision Period = 1 ở baseline workshop
    │   └── Take Actions Between Decisions = true
    ├── SteeringFallbackAgent (Agent)
    └── PolicyAvailabilityGate (config fallback trước khi Agent dùng policy)
```

**Bốn quan sát đề xuất**, theo đúng thứ tự:

| Vị trí | Observation | Range |
| --- | --- | --- |
| 0 | Thành phần **local X** của hướng tới mục tiêu | [-1,1] |
| 1 | Thành phần **local Z** của hướng tới mục tiêu | [-1,1] |
| 2 | Khoảng cách tới mục tiêu chia `observationRange` và clamp | [0,1] |
| 3 | Có chướng ngại phía trước theo ray probe? | 0 hoặc 1 |

Hai action liên tục có nghĩa **hướng chuyển động world X/Z được clamp**; nếu người huấn luyện model dùng local axes mà Player dùng world axes, đó là lỗi contract. Cần kiểm nhất quán training-to-inference, không đổi semantics để “phù hợp heuristic”.

### Vì sao cùng Observation/Action Spec quan trọng?

Nếu model trông chờ 6 floats nhưng Player tạo 4, runner có thể báo shape mismatch, từ chối chạy hoặc trả hành vi sai tùy version/backend. Nếu model xuất 3 continuous actions nhưng Player chỉ khai báo 2, phải **sửa contract hoặc train/export lại model**, không cố cắt bớt kết quả tùy tiện rồi đánh dấu tương thích.

## 9. C# — Agent có cả model policy và luật dự phòng

`SteeringFallbackAgent` thừa kế `Agent`. Khi Behavior Type là **Heuristic Only**, ML-Agents gọi `Heuristic(in ActionBuffers)` để tạo hai action. Khi Behavior Type là **Inference Only**, runtime dùng model tạo hai action. Cả hai đường đi vào **cùng `OnActionReceived`**, nên physics gameplay không tách thành hai bộ khác nhau.

Để hỗ trợ xử lý sự cố khi đang chạy, Agent còn có một cờ `forceRules`: nếu đang chuyển mode mà action cũ còn chờ áp, `OnActionReceived` **không tin action cũ**, mà tái tính luật. Cờ này **không thay thế** việc chuyển `BehaviorParameters.BehaviorType`; nó là một lớp bảo vệ tạm cho simulation.

### `SteeringFallbackAgent.cs`

```csharp
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;
using Unity.Profiling;
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class SteeringFallbackAgent : Agent
{
    [SerializeField] private Transform target;
    [SerializeField] private LayerMask obstacleMask;
    [SerializeField, Min(0.1f)] private float speed = 3f;
    [SerializeField, Min(0.5f)]
    private float observationRange = 12f;
    [SerializeField, Min(0.1f)]
    private float obstacleProbeDistance = 1.4f;

    private static readonly ProfilerMarker ObsMarker =
        new ProfilerMarker("AI.Agent.CollectObservations");
    private static readonly ProfilerMarker RuleMarker =
        new ProfilerMarker("AI.Agent.Heuristic");
    private static readonly ProfilerMarker ActMarker =
        new ProfilerMarker("AI.Agent.ApplyAction");

    private Rigidbody body;
    private bool forceRules;

    public override void Initialize()
    {
        body = GetComponent<Rigidbody>();
    }

    public void SetForceRules(bool enabled)
    {
        forceRules = enabled;
    }

    public override void CollectObservations(VectorSensor sensor)
    {
        using (ObsMarker.Auto())
        {
            if (target == null)
            {
                // Luôn phát đúng 4 floats, kể cả thiếu target.
                sensor.AddObservation(0f);
                sensor.AddObservation(0f);
                sensor.AddObservation(0f);
                sensor.AddObservation(0f);
                return;
            }

            Vector3 delta = target.position - transform.position;
            delta.y = 0f;
            Vector3 direction = delta.sqrMagnitude > 0.0001f
                ? delta.normalized : Vector3.zero;
            Vector3 local =
                transform.InverseTransformDirection(direction);

            sensor.AddObservation(Mathf.Clamp(local.x, -1f, 1f));
            sensor.AddObservation(Mathf.Clamp(local.z, -1f, 1f));
            sensor.AddObservation(
                Mathf.Clamp01(delta.magnitude / observationRange));
            sensor.AddObservation(IsBlocked(direction) ? 1f : 0f);
        }
    }

    public override void Heuristic(in ActionBuffers actionsOut)
    {
        using (RuleMarker.Auto())
        {
            Vector2 move = ComputeRuleMove();
            var actions = actionsOut.ContinuousActions;
            if (actions.Length < 2)
                return;

            actions[0] = move.x;
            actions[1] = move.y;
        }
    }

    public override void OnActionReceived(ActionBuffers actions)
    {
        using (ActMarker.Auto())
        {
            if (body == null || target == null)
                return;

            Vector2 movement;
            if (forceRules)
            {
                // Phòng action inference cũ đến trong lúc
                // đang chuyển policy.
                movement = ComputeRuleMove();
            }
            else
            {
                var continuous = actions.ContinuousActions;
                if (continuous.Length < 2)
                    return;

                movement = new Vector2(
                    continuous[0], continuous[1]);
            }

            if (!IsFinite(movement))
                return;

            movement = Vector2.ClampMagnitude(movement, 1f);
            Vector3 worldMove = new Vector3(
                movement.x, 0f, movement.y);

            // Bài lab dùng DecisionRequester trong physics
            // steps; Rigidbody được cấu hình kinematic.
            body.MovePosition(
                body.position + worldMove * speed *
                Time.fixedDeltaTime);
        }
    }

    private Vector2 ComputeRuleMove()
    {
        if (target == null)
            return Vector2.zero;

        Vector3 delta = target.position - transform.position;
        delta.y = 0f;
        if (delta.sqrMagnitude < 0.04f)
            return Vector2.zero;

        Vector3 desired = delta.normalized;
        if (IsBlocked(desired))
        {
            // Luật tránh chướng ngại cực đơn giản:
            // tạm rẽ sang phải. Không phải pathfinding hoàn chỉnh.
            desired = Vector3.Cross(Vector3.up, desired);
        }

        return Vector2.ClampMagnitude(
            new Vector2(desired.x, desired.z), 1f);
    }

    private bool IsBlocked(Vector3 direction)
    {
        if (direction.sqrMagnitude < 0.0001f)
            return false;

        return Physics.Raycast(
            transform.position + Vector3.up * 0.5f,
            direction.normalized,
            obstacleProbeDistance,
            obstacleMask,
            QueryTriggerInteraction.Ignore);
    }

    private static bool IsFinite(Vector2 value)
    {
        return !float.IsNaN(value.x) &&
               !float.IsNaN(value.y) &&
               !float.IsInfinity(value.x) &&
               !float.IsInfinity(value.y);
    }
}
```

### Vì sao Heuristic này là fallback hợp lệ về mặt kỹ thuật?

- **Cùng Action Spec:** cả model và luật sinh hai action liên tục x/z trong [-1,1].
- **Cùng gameplay execution:** `OnActionReceived` xử lý cả hai, áp giới hạn tốc độ và dùng một mô hình physics.
- **Không phụ thuộc thiết bị input:** luật theo Transform/Physics, nên chạy được trên Player mobile không có keyboard/controller.
- **Không phụ thuộc model:** `ComputeRuleMove` thuần C#/Unity, không gọi inference backend.
- **Có trạng thái an toàn:** nếu mục tiêu biến mất, không di chuyển; nếu model trả NaN/Infinity, không áp action rác.

**Đây không phải thuật toán dẫn đường đầy đủ:** rẽ cùng một phía có thể mắc kẹt ở tường hoặc đi vòng sai. Game production cần waypoints/NavMesh/steering có kiểm tra, hoặc chọn luật đứng yên ở vùng nguy hiểm. Mục tiêu bài là chứng minh policy fallback **tiếp tục hoạt động đúng contract cơ bản**, không hứa chất lượng bằng model đã huấn luyện.

### Lưu ý về nhịp physics

Trong workshop, DecisionRequester chạy cùng physics/Academy steps và `Take Actions Between Decisions` bật để `OnActionReceived` áp movement mỗi bước. Nếu project gọi `RequestDecision` thủ công trong `Update` hoặc thay nhịp, **không được áp `Time.fixedDeltaTime` mù quáng**. Hãy định nghĩa rõ đâu là simulation step và đo quãng đường thực trên thiết bị. Nếu model dùng quan sát khác (stacking, RayPerceptionSensor, camera), phải cập nhật chính xác Behavior Parameters và model đã train.

## 10. C# — chọn model hoặc Heuristic ở thời điểm khởi tạo

Một Prefab có thể chạy trên thiết bị không có asset model hoặc trên tier bị vô hiệu hóa inference có chủ đích. `PolicyAvailabilityGate` làm ba việc:

1. Đọc **Model đã gán trong Behavior Parameters** (nếu API version hỗ trợ getter tương ứng).
2. Chọn `BehaviorType.InferenceOnly` khi **được phép dùng model và asset đã gán**; ngược lại chọn `BehaviorType.HeuristicOnly`.
3. Khi một hệ bên ngoài **đã xác minh có sự cố** và gọi `ForceHeuristicAfterIncident`, bật cờ bảo vệ trên Agent trước rồi yêu cầu chuyển Behavior Type.

Không hiểu nhầm: **kiểm null không kiểm được shape, GPU backend hoặc lỗi khi execute**; kiểm những điều đó ở build gate và device smoke test. “ForceHeuristicAfterIncident” cũng **không tự bắt native crash**, không có API ML-Agents chung nào bảo đảm mọi lỗi backend đều phát thành callback chuyển mode.

### `PolicyAvailabilityGate.cs`

```csharp
using Unity.MLAgents.Policies;
using UnityEngine;

// Sắp trước nhiều user scripts để chọn policy trước khi
// gameplay bắt đầu; vẫn phải test thứ tự khởi tạo ML-Agents.
[DefaultExecutionOrder(-500)]
public sealed class PolicyAvailabilityGate : MonoBehaviour
{
    [SerializeField] private BehaviorParameters behavior;
    [SerializeField] private SteeringFallbackAgent agent;

    [Header("Cấu hình do build/device policy cung cấp")]
    [SerializeField] private bool inferenceAllowed = true;
    [SerializeField] private bool forceRulesForQa = false;

    private bool fallbackEnabled;

    private void Awake()
    {
        if (behavior == null || agent == null)
        {
            Debug.LogError(
                "[AI-POLICY] Missing components; disable Agent.", this);
            if (agent != null)
                agent.enabled = false;
            return;
        }

        bool hasAssignedModel = behavior.Model != null;
        bool shouldInfer = inferenceAllowed &&
                           !forceRulesForQa &&
                           hasAssignedModel;

        if (shouldInfer)
        {
            fallbackEnabled = false;
            agent.SetForceRules(false);
            behavior.BehaviorType = BehaviorType.InferenceOnly;
        }
        else
        {
            ActivateRules(hasAssignedModel
                ? "CONFIG_RULES"
                : "MODEL_NOT_ASSIGNED");
        }
    }

    // Một lớp giám sát thật gọi sau khi đã phân loại
    // lỗi inference theo cơ chế package/backend cụ thể.
    public void ForceHeuristicAfterIncident(string reasonCode)
    {
        if (fallbackEnabled || behavior == null ||
            agent == null)
            return;

        ActivateRules(string.IsNullOrEmpty(reasonCode)
            ? "INFERENCE_UNAVAILABLE"
            : reasonCode);
    }

    private void ActivateRules(string reasonCode)
    {
        fallbackEnabled = true;

        // An toàn trước: bỏ action cũ ngay cả khi policy
        // switching chưa được runtime áp dụng xong.
        agent.SetForceRules(true);
        behavior.BehaviorType = BehaviorType.HeuristicOnly;

        Debug.LogWarning(
            $"[AI-POLICY] heuristic active reason={reasonCode}",
            this);
    }
}
```

### Những giới hạn quan trọng của ví dụ

- `behavior.Model != null` chỉ kiểm **model được gán**. Một model được tải/gán động cần đường kiểm khác và phải quản lý lifetime của asset. Với các package có getter/type khác, điều chỉnh theo API version; **đừng đoán kiểu asset bằng tên thư viện cũ**.
- `[DefaultExecutionOrder(-500)]` chỉ giúp sắp callback của script này so với script khác. Hãy test **thời điểm tạo policy/Agent.Initialize/OnEnable**, đặc biệt với object được instantiate runtime. Nếu chọn mode sau khi runner đã tạo, package có thể cần reinitialize/rebind theo API chính thức. Không khẳng định đổi `BehaviorType` luôn cập nhật inference runner tức thời trên mọi ML-Agents version.
- Runtime switch phải chạy **trên Unity main thread** và ở điểm an toàn. Nếu một lỗi backend đã làm Player crash hoặc không trả về quyền điều khiển, không có code C# nào bảo đảm fallback sẽ chạy sau crash đó.
- `reasonCode` nên là mã chẩn đoán **không chứa dữ liệu cá nhân**. Không log toàn bộ input/sensor, tọa độ người chơi thật hoặc token backend.
- `forceRulesForQa` là công tắc thử nghiệm. Production cần policy từ build/profile hoặc config tin cậy và test lại; đừng để một công tắc client tự vô hiệu hóa authority/chống gian lận của game multiplayer.
- Nếu Agent đang có action cũ, `SetForceRules(true)` bảo đảm `OnActionReceived` dùng luật khi còn được gọi. Nhưng để chuyển **lịch RequestDecision** sang Heuristic đúng, vẫn phải xác minh Behavior Type đã được thực thi và các policy resources cũ được dọn theo package.

## 11. Những tình huống fallback phải định nghĩa trước

| Tình huống | Nhận diện | Quyết định an toàn |
| --- | --- | --- |
| Model không được gán trong Prefab | `BehaviorParameters.Model == null` ở lúc bootstrap | Bật HeuristicOnly trước khi Agent bắt đầu hành động; báo code `MODEL_NOT_ASSIGNED`. |
| Model asset không có trong Player vì packaging | Build validation/Player smoke test không tìm thấy hoặc load được asset | Chặn release; với game đang chạy chuyển rule nếu còn điều kiện, không tự tải URL không tin cậy. |
| Mismatch input/output shapes | So observation/action contract và logs inference backend | Chặn model không tương thích; đưa Robot sang rule ở safe point; không cắt tensor tùy ý. |
| CPU/GPU backend không hỗ trợ op | Thiết bị/backend execution báo lỗi hoặc test trước không qua | Chọn model/backend khác được hỗ trợ hoặc fallback; không tự đoán GPU chắc hoạt động. |
| Không đủ memory lúc load model | Loader/OS signals, allocation failure nếu được báo | Dọn tài nguyên theo lifecycle; rule-based hoặc trạng thái an toàn, không gọi load lại vô hạn. |
| Inference vượt latency/P95 budget | Profiling thực và kết quả nhiều lượt | Giảm tần suất/agent count, model nhỏ, backend phù hợp hoặc rules trên tier đó theo policy. |
| Target/Scene đã bị Destroy | Reference/lifecycle invalid | **Neutral action hoặc dừng Agent**, không chạy tới vị trí cũ. |
| Game pause/background | `OnApplicationPause`, session state | Tạm dừng/tiếp tục có kiểm soát; không áp action stale ngay sau resume. |
| Policy chuyển giữa trận multiplayer | Server policy/authority/version contract | Server xác minh gameplay, client không tự quyết định trạng thái authoritative. |
| Model bị lỗi trước khi callback C# tới | Crash/native failure | Recovery ở lần khởi động tiếp theo nếu có telemetry/state; không hứa hot fallback. |

### Đặt hợp đồng gameplay cho heuristic

Trước khi dùng rule fallback trong production, hãy xác định tiêu chí tối thiểu: robot không ra khỏi map, không đi xuyên chướng ngại, không spam action, không cấp thưởng sai, không gây bế tắc mission và không tăng P95 vượt ngân sách. Có thể chấp nhận AI “ít thông minh hơn” trong vài phút, nhưng **không chấp nhận sai logic gameplay**.

Nếu policy học máy điều khiển cơ chế quan trọng như đối kháng trực tuyến, kinh tế game hoặc robot vật lý nguy hiểm, rule fallback đơn giản chưa đủ. Cần state machine an toàn và authority thích hợp; bài lab chủ yếu xét robot di chuyển trong game Unity.

## 12. Đo inference mà không nhầm marker quan sát với model execution

Trong `SteeringFallbackAgent` có ba `ProfilerMarker`:

| Marker | Đo gì? | Không đo gì? |
| --- | --- | --- |
| `AI.Agent.CollectObservations` | C# tạo vector quan sát + raycast minh họa | Không bao trùm toàn bộ sensor pipeline hoặc model inference. |
| `AI.Agent.Heuristic` | Thời gian C# chạy luật dự phòng | Không bao trùm physics/frame/render và không dùng khi mode inference. |
| `AI.Agent.ApplyAction` | Thời gian kiểm và đưa action vào Rigidbody | Không tách được model compute; không đồng nghĩa toàn bộ physics solve. |

**Điểm dễ nhầm:** đặt `Stopwatch` trước `RequestDecision()` rồi ngay sau đó đọc elapsed sẽ **không** cho thời gian model chạy nếu request chỉ được xếp lịch và kết quả xử lý ở step khác. Ngay cả khi backend tính đồng bộ, thời gian chờ/dispatch có thể không đại diện GPU compute.

### Thu dữ liệu theo thứ tự

1. Build **Development Player có profiling** để tìm marker của ML-Agents/inference backend phiên bản hiện tại. Không tự bịa tên marker cố định: xem Profiler Timeline thực, ML-Agents runtime stats, Sentis/Barracuda tools hoặc backend sample instrumentation được hỗ trợ.
2. Ghi **số quyết định/s và số Agent mỗi batch**, CPU Main Thread stalls, model execution markers, render/GPU profiler nếu có.
3. Xem riêng **cold model load/warm-up** và **steady inference**; lần suy luận đầu có thể gồm setup/shader compilation/backend initialization.
4. Đo lại **Release-like Player** với instrumentation tối thiểu để kết luận P95/P99 frame, memory và gameplay.
5. Nếu dùng GPU backend, xét **dispatch/CPU wait/readback, GPU workload** và frame latency. Tổng GPU queue time có thể ảnh hưởng rendering dù main thread sample trông nhỏ.
6. Khi không có backend metrics chính xác, ghi kết luận hạn chế: “V2 end-to-end chậm hơn V1 trong điều kiện này”, **không** ghi “model mất đúng bằng chênh lệch hai P95 frames”.

### Thời điểm lấy mẫu hợp lệ

Một benchmark cần ít nhất hai loại cửa sổ:

- **Cold start:** thời gian asset/model load đến action đầu tiên; chạy trên thiết bị sau khi app/cache được đặt theo policy.
- **Steady/sustained:** sau warm-up, cùng một đoạn gameplay trong 60–120 giây và lặp kiểm phút 20 để thấy memory/thermal/workload changes.

Không loại cold-start hitches khỏi hồ sơ sản phẩm chỉ vì steady FPS đẹp; nhưng **tách báo cáo** để biết bug nằm ở loading hay inference.

## 13. C# — một cửa sổ đo frame time trong Player

Ví dụ `AgentFrameWindowProbe` sau ghi **thời gian giữa các khung `Update`**, tính P50/P95/P99 theo phương pháp nearest-rank và ghi file JSON khi hoàn tất. Đây là công cụ kiểm tra **kết quả end-to-end trên Player**, **không** đo riêng model execution, không đo được GPU inference kernels và **không thay thế** Memory Profiler/OS process footprint.

Đặt nó lên một GameObject QA trong `InferenceLab` và dùng cùng cửa sổ/warm-up khi thử V0, V1, V2. Dừng app khi đo sẽ khiến ca đo mất hợp lệ; đừng gửi số đó lên release gate như thể là đủ mẫu.

### `AgentFrameWindowProbe.cs`

```csharp
using System;
using System.IO;
using UnityEngine;
using UnityEngine.Profiling;

[DisallowMultipleComponent]
public sealed class AgentFrameWindowProbe : MonoBehaviour
{
    [SerializeField] private string scenarioId = "ML-INF-24AGENTS";
    [SerializeField] private string policyVariant = "V2-INFERENCE";
    [SerializeField, Min(1f)] private float warmupSeconds = 15f;
    [SerializeField, Min(5f)] private float sampleSeconds = 60f;

    private const int MaxSamples = 100000;
    private float[] frameIntervalsMs;
    private int count;
    private float startedAt;
    private bool completed;
    private bool invalidatedByPause;
    private long maxUnityReservedBytes;

    [Serializable]
    private sealed class ProbeResult
    {
        public string scenarioId;
        public string policyVariant;
        public string unityVersion;
        public string appVersion;
        public string platform;
        public string deviceModel;
        public string os;
        public int sampleCount;
        public float p50Ms;
        public float p95Ms;
        public float p99Ms;
        public long peakUnityReservedBytes;
        public bool invalidatedByPause;
        public bool truncated;
    }

    private void Awake()
    {
        // Cấp phát một lần trước khi warm-up.
        frameIntervalsMs = new float[MaxSamples];
        startedAt = Time.realtimeSinceStartup;
    }

    private void Update()
    {
        if (completed || invalidatedByPause)
            return;

        float elapsed = Time.realtimeSinceStartup - startedAt;
        if (elapsed < warmupSeconds)
            return;

        if (elapsed >= warmupSeconds + sampleSeconds ||
            count >= frameIntervalsMs.Length)
        {
            Complete(count >= frameIntervalsMs.Length);
            return;
        }

        frameIntervalsMs[count++] =
            Time.unscaledDeltaTime * 1000f;

        // Sample ít lần để hạn chế overhead đo.
        if ((count & 31) == 0)
        {
            long reserved =
                Profiler.GetTotalReservedMemoryLong();
            if (reserved > maxUnityReservedBytes)
                maxUnityReservedBytes = reserved;
        }
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused && !completed)
        {
            invalidatedByPause = true;
            Debug.LogWarning(
                "[ML-PERF] Window invalidated by pause.", this);
        }
    }

    private void Complete(bool truncated)
    {
        completed = true;
        if (count == 0)
        {
            Debug.LogWarning("[ML-PERF] No valid frames.", this);
            return;
        }

        Array.Sort(frameIntervalsMs, 0, count);
        var result = new ProbeResult
        {
            scenarioId = scenarioId,
            policyVariant = policyVariant,
            unityVersion = Application.unityVersion,
            appVersion = Application.version,
            platform = Application.platform.ToString(),
            deviceModel = SystemInfo.deviceModel,
            os = SystemInfo.operatingSystem,
            sampleCount = count,
            p50Ms = Quantile(0.50f),
            p95Ms = Quantile(0.95f),
            p99Ms = Quantile(0.99f),
            peakUnityReservedBytes = maxUnityReservedBytes,
            invalidatedByPause = invalidatedByPause,
            truncated = truncated
        };

        string fileName = "ml-agent-frames-" +
            DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ") + ".json";
        string destination = Path.Combine(
            Application.persistentDataPath, fileName);

        try
        {
            File.WriteAllText(
                destination, JsonUtility.ToJson(result, true));
            Debug.Log(
                $"[ML-PERF] P95={result.p95Ms:F2} ms, " +
                $"N={result.sampleCount}; saved={destination}",
                this);
        }
        catch (Exception error)
        {
            Debug.LogError(
                $"[ML-PERF] Could not write report: {error.Message}",
                this);
        }
    }

    private float Quantile(float fraction)
    {
        int index = Mathf.Clamp(
            Mathf.CeilToInt(fraction * count) - 1,
            0, count - 1);
        return frameIntervalsMs[index];
    }
}
```

### Hiểu đúng dữ liệu được ghi

- `Time.unscaledDeltaTime` phản ánh **frame interval theo cập nhật Unity**, không cho biết **model inference dùng bao nhiêu millisecond**. Muốn khẳng định thời gian của model phải dùng backend profiler/marker riêng.
- `Profiler.GetTotalReservedMemoryLong()` là **Unity reserved memory**, không phải **peak OS process RAM**; một GPU buffer hoặc native allocation có thể không được phản ánh đầy đủ trong số đó. Release gate RAM phải lấy số từ nguồn OS đã chuẩn hóa.
- `Array.Sort` và `File.WriteAllText` chạy **sau cửa sổ đo**, nhằm tránh tạo spike trong các frame đang tính P95. Việc ghi file có thể không khả dụng hoặc cần cách xuất khác trên một số platform.
- Kết quả bị pause/terminate trước `Complete` **không được đánh PASS**. Một OS kill có thể khiến không có file, cần test infrastructure báo thiếu dữ liệu.
- Dòng `policyVariant` do QA cấu hình; code không chứng minh Behavior Type đang thực sự là V1/V2. Phải thu kèm **effective mode, model hash, behavior name, Decision Period và build manifest**.
- Một script recorder cũng có overhead; nên đo biến thể không có recorder trong một lượt kiểm soát để ước lượng mức ảnh hưởng.
- `maxUnityReservedBytes` chỉ được sample mỗi 32 frames; có thể bỏ lỡ peak rất ngắn. Memory gate cần công cụ lấy peak theo phương thức phù hợp.
- Khi đo sustained ở phút 20, đừng giữ 20 phút frame samples trong một mảng không giới hạn; chạy **một session liên tục**, kích hoạt **các cửa sổ đo có nhãn thời điểm** hoặc dùng hệ sampling bền vững.

## 14. Hồ sơ benchmark phải ghi cả model, backend và luật dự phòng

Một phép đo sẽ khó lặp nếu chỉ lưu ảnh Profiler mà không biết model và scene nào đã chạy. Dùng một manifest gắn với binary và test case:

```text
releaseCandidate      : game-0.8.3-mobile-rc2
sourceRevision        : <source commit ID>
unityEditorVersion    : <exact version>
mlAgentsPackage       : <exact package version>
inferenceBackend      : <backend + exact version>
buildVariant          : release-like / dev-profiler
platform              : Android / iOS / PC
deviceCode            : A / B / C
deviceOS              : <OS version>
graphicsAPI           : <actual API>
agentPrefab           : RobotAgent
behaviorName          : SteeringRobot
modelHash             : <SHA-256 or artifact identifier>
modelAssigned         : true / false
policyMode            : inference / heuristic / replay
ruleVersion           : <rule policy version>
vectorObservations    : 4
actionSpace           : 2 continuous
decisionPeriod        : 1 / 2 / 5 ...
takeActionsBetween    : true / false
agentCount            : 1 / 8 / 24 ...
scenario              : ML-INF-24AGENTS
warmup                : 15 s
sampleWindow          : 60 s around minute 1 / 20
frameP50P95P99        : <ms values>
backendInferenceTime  : <metric + batch definition, if supported>
osProcessPeak         : <value + metric/source/unit>
thermalState          : <OS-reported value or unavailable>
successRate           : <completed tasks / eligible episodes>
fallbackReason        : NONE / MODEL_NOT_ASSIGNED / ...
```

**Không lưu toàn bộ sensor vectors của người chơi thật** nếu không có yêu cầu và chính sách dữ liệu phù hợp. Không đưa keys/signing secrets, token của dịch vụ hoặc dữ liệu nhạy cảm vào QA report. `modelHash` là danh tính artifact và giúp truy vết; nó không thay việc xác minh compatibility.

### Hai cấp báo cáo tách nhau

| Báo cáo | Mục đích | Nguồn số liệu |
| --- | --- | --- |
| **Diagnostic Dev Player** | Giải thích vì sao một frame chậm; thấy markers, backend timings, allocs | Unity Profiler/ML-Agents inference backend tools, logs, Player trace. |
| **Release-like Player** | Quyết định FPS/memory/latency thực tế trên target | Frame windows, OS/graphics tools, model load test, functional QA. |

Không thay kết quả release bằng **Editor Deep Profiling**, vì instrumentation có thể làm tăng CPU time và thay scheduler. Khi backend inference sử dụng GPU, cần đo đúng **GPU/frame/present time**, không chỉ CPU method samples.

## 15. Một ma trận thiết bị và số Agent hữu ích

Thử ít nhất ba mức số lượng để tìm **ngưỡng tăng chi phí**, thay vì đo một con robot rồi ngoại suy tuyến tính:

| Mức | Agent count | Mục tiêu |
| --- | ---: | --- |
| **Single-agent** | 1 | Cold load, shape/action correctness, latency tối thiểu. |
| **Typical gameplay** | 8 | Số Agent người chơi gặp thường xuyên trong một Scene. |
| **Worst-case/peak** | 24 | Cảnh combat/boss có nhiều robots quyết định cùng lúc. |

Ở cùng `DecisionPeriod=1`, giả sử Academy chạy **50 bước/s**, lượng **decision requests lý thuyết** sẽ là:

```text
1 Agent   -> 1 x 50 =   50 decisions/s
8 Agents  -> 8 x 50 =  400 decisions/s
24 Agents -> 24 x 50 = 1200 decisions/s

Nếu DecisionPeriod = 5:
24 Agents -> 24 x (50/5) = 240 decisions/s
```

**Đây chỉ là số lượt yêu cầu quyết định**, không mặc định bằng **1200 lần GPU dispatch** hoặc 1200 model executions. Runtime có thể batch nhiều Agents cùng behavior, scheduling thay đổi theo package/backend. Muốn báo “ms/batch”, phải ghi kích thước batch; muốn báo “ms/Agent”, phải định nghĩa cách phân bổ chi phí và không suy từ số dispatch đơn thuần.

### Thiết bị cần ghi gì?

- Mã máy thử nghiệm, model/SoC/GPU/OS, phiên bản Unity Player, RAM/phân vùng và graphics API; các trường nhận dạng cá nhân hoặc tài khoản không cần thiết.
- Độ sáng màn hình, độ phân giải/render scale, target FPS/VSync, nguồn điện/sạc và trạng thái nền khác.
- Trạng thái nhiệt được OS cung cấp **nếu có**, đặc biệt ở phút 1 và phút 20.
- Thời gian model initialization, số Agent active, số decision/s và policy mode thực tế.
- Chạy đúng Scene, camera path, collider/layout/target movement và random seed.

Không kết luận **thermal throttling** chỉ vì P95 tăng vào phút 20. Cần so clock/thermal signal nếu có và loại các giả thuyết khác như memory growth, shader loading, garbage collection, AI thay quỹ đạo hoặc workload Scene thay đổi.

## 16. Số liệu giả định: một model đạt ở A nhưng không đạt ở B

**Dữ kiện luyện tập, hoàn toàn giả lập:** game Unity nhắm **30 FPS**, ngân sách **P95 ≤33,3 ms**, **peak OS process memory ≤800 MB**, cold model-to-first-action time **≤1.500 ms**, và hoàn thành mục tiêu tuần tra **≥90%** trên kịch bản kiểm thử. Cả ba máy chạy **24 Agent**, cùng Scene, camera path, model, action spec và DecisionPeriod=1. Mỗi phép đo có ba lượt đủ thời lượng; các số P95 là giá trị tổng hợp theo quy trình QA của bài.

| Thiết bị | Variant | P95 frame | Peak OS memory | Cold model→action | Tỷ lệ hoàn thành |
| --- | --- | ---: | ---: | ---: | ---: |
| **Android A** | V0 Reference | 22,0 ms | 590 MB | N/A | N/A |
| **Android A** | V1 Heuristic | 23,5 ms | 630 MB | N/A | 94% |
| **Android A** | V2 Inference | 31,5 ms | 710 MB | 740 ms | 98% |
| **Android B** | V0 Reference | 26,2 ms | 680 MB | N/A | N/A |
| **Android B** | V1 Heuristic | 29,2 ms | 735 MB | N/A | 94% |
| **Android B** | V2 Inference | 39,1 ms | 862 MB | 1.900 ms | 97% |
| **iOS C** | V0 Reference | 21,6 ms | 610 MB | N/A | N/A |
| **iOS C** | V1 Heuristic | 23,0 ms | 650 MB | N/A | 95% |
| **iOS C** | V2 Inference | 28,4 ms | 695 MB | 860 ms | 96% |

| Thiết bị | Model inference P95 theo backend, minh họa | Đơn vị thống kê |
| --- | ---: | --- |
| Android A | 2,4 ms | **Một batch decision** cho nhóm Agent theo backend thử, không phải mỗi Agent. |
| Android B | 6,8 ms | Cùng định nghĩa backend sample/batch được ghi ở A. |
| iOS C | 2,1 ms | Cùng định nghĩa backend sample/batch. |

**Các số này không phải benchmark thật của ML-Agents, Barracuda, Sentis hoặc một GPU.** Backend measurement có thể dùng CPU hoặc GPU theo API được hỗ trợ, do đó phải ghi backend/device và cách lấy timestamp khi đo thật.

### Cách diễn giải

**Android A:** inference có P95 31,5 ms, còn `33,3−31,5=1,8 ms` headroom; memory 710 MB còn 90 MB; cold-to-action 740 ms đạt; success 98% ≥90%. **Đạt bốn tiêu chí mẫu** cho V2 ở A.

**Android B:** V2 có P95 39,1 ms, **vượt 5,8 ms**; memory 862 MB **vượt 62 MB**; cold-to-action 1.900 ms **vượt 400 ms**. Dù success 97%, V2 **không đạt release gate** trên máy B.

**iOS C:** V2 có P95 28,4 ms, headroom 4,9 ms; memory 695 MB, còn 105 MB; cold 860 ms; success 96%. **Đạt bốn tiêu chí mẫu** ở C.

**Điều đặc biệt:** trên B, **V1 Heuristic** có P95 29,2 ms, headroom 4,1 ms; memory 735 MB, headroom 65 MB; success 94%. Nó là **phương án dự phòng có triển vọng** khi model thiếu hoặc policy của tier B không cho phép inference. Nhưng nếu sản phẩm bắt buộc AI đạt một năng lực khác (ví dụ tránh vật cản 99%), phải thử thêm; **đạt FPS không đồng nghĩa đạt chức năng**.

### Không tính sai “model tốn bao nhiêu”

Chênh P95 frame giữa V2 và V1 ở B là `39,1−29,2=9,9 ms`. **Không gọi đó là “thời gian inference =9,9 ms”**. Có thể khác physics, quỹ đạo và nội suy; profiler backend ghi **P95 6,8 ms/batch** theo định nghĩa riêng. Cũng không cộng 6,8 ms vào 29,2 ms rồi hy vọng ra chính xác 39,1 ms.

## 17. Nạp model và khởi động: một chi phí riêng

Một model nhỏ có thể chạy mỗi decision rất nhanh nhưng mất thời gian chuẩn bị ở lần đầu do:

1. Đọc và giải mã model asset đã được đóng gói.
2. Kiểm shape, tensors/operators và tạo inference worker/runner.
3. Cấp phát CPU/native/GPU buffers, upload weights nếu backend hỗ trợ.
4. Warm-up/shader/compute pipeline setup hoặc first-execution compilation tùy backend/target.
5. Tạo `Agent`, cảm biến, episode state và request decision đầu tiên.

| Chỉ số | Bắt đầu | Kết thúc |
| --- | --- | --- |
| **Model asset load** | Khi bắt đầu yêu cầu asset/model | Khi model object sẵn sàng theo API và validate thành công. |
| **Runner initialization** | Khi khởi tạo inference policy/worker | Khi runner sẵn sàng nhận input theo API. |
| **First-action latency** | Bắt đầu policy setup hoặc lúc event yêu cầu điều khiển, tùy contract | Khi action đầu tiên **được áp** cho gameplay. |
| **Steady inference latency** | Khi sensor input đã sẵn ở một quyết định | Khi model output sẵn theo backend, không gồm load lần đầu. |

Không ghi “model load mất 1.900 ms” nếu con số thực đo là **model-to-first-action** có bao gồm cả Scene loading/Agent activation. Trước khi tối ưu, chốt điểm đo. Trong bảng ví dụ phần 16, `1.900 ms` là thời gian **cold model-to-first-action**, không phải riêng file I/O.

### Warm-up trong màn loading

Có thể tạo runner và thực hiện một số lượt inference warm-up khi đang hiển thị màn loading, miễn là không tạo hitch phá trải nghiệm startup và không khiến asset/sensor chưa sẵn. Nhưng không được giấu một chi phí 2 giây vào màn hình loading rồi tuyên bố “khởi động không tốn thời gian”: UX vẫn chịu tổng thời gian đó. Đo **start-to-interactive** và warm model tách nhau.

## 18. Khi thiếu model: thử fallback như một tính năng phát hành

**Missing model** nên là kịch bản QA có chủ đích:

1. Tạo một **test prefab/QA build variant** trong đó Model được bỏ gán, Behavior Parameters có action spec và observations như cũ.
2. Chạy Player không có Python trainer; `PolicyAvailabilityGate` chọn `HeuristicOnly` ở startup.
3. Ghi **effective mode** và mã `MODEL_NOT_ASSIGNED` (không chỉ tên file). Xác minh `Agent.Heuristic` được gọi khi đến lượt quyết định.
4. Robot vẫn quan sát target, điều khiển bằng luật và hoàn thành nhiệm vụ trong ngưỡng gameplay đã chốt.
5. Không có model/backend inference initialization ngoài ý muốn; không có exception lặp hoặc log spam.
6. Chạy cùng kịch bản ở thiết bị thật, lấy P95/memory/success rate của fallback.
7. Chuyển Scene, tắt/bật GameObject, pause/resume và Spawn/Despawn robot, bảo đảm mode không tự đổi trái policy.
8. Thử bản có model trở lại: gate chọn Inference Only khi build/device policy cho phép và model tương thích.

### Không xóa model thật của một Player production

Một bản QA test không model cần được **đặt tên build riêng**, có build hash và không ký/phân phối như bản production. Nếu game đã phát Player không model với gameplay cần model, thay đổi đó có thể làm sai experience trên mọi thiết bị. Test **trước** bằng candidate/sandbox và bảo đảm fallback được chủ sản phẩm chấp nhận.

### Thử model “có nhưng sai”

Không chỉ test Model null. Một model sai số observation/action hoặc export từ package/backend không tương thích có thể lỗi trước khi Agent chạy. Hãy đưa vào **build validation** để phát hiện và **chặn release**. Chỉ thử runtime switch trong sandbox nếu lỗi được **báo an toàn** và Player vẫn sống; không hứa bắt được native crash bằng `try/catch` C#.

## 19. Fallback không được làm thay đổi luật gameplay hoặc authority

Một Heuristic robot có thể là AI di chuyển, nhưng các luật game như sát thương, nhặt vật phẩm, tiền tệ, checkpoint và lưu dữ liệu cần **cùng một nguồn sự thật** bất kể policy:

```text
Model/Heuristic -> 2 movement actions
                 -> OnActionReceived
                 -> collision/physics/gameplay rules
                 -> authoritative state/save

Không được:
  Model path -> kiểm tra reward/permission
  Heuristic path -> bỏ qua kiểm tra để dễ chạy
```

### Với multiplayer

- **Server-authoritative gameplay:** server xác minh movement/hit/currency, không tin client báo “policy của tôi là rule-based nên được di chuyển nhanh hơn”.
- **Client local inference:** có thể dùng cho NPC visual hoặc prediction, nhưng không tự trao quyền authoritative cho máy người chơi.
- **Đồng bộ mode/content version:** nếu policy mode ảnh hưởng gameplay, các bên cần biết contract và version hợp lệ.
- **Thay policy giữa trận:** nên chuyển ở safe point hoặc theo rule của server, reset action buffer/episode state để không tiếp tục action cũ.

### Với dữ liệu người chơi

Policy fallback không được tự overwrite save state khi thiếu model. Nếu robot làm nhiệm vụ dẫn người chơi và không thể pathfind bằng luật đơn giản, phương án an toàn có thể là **đứng lại + hiển thị hướng dẫn**, không cố chạy bừa làm mất tiến trình.

## 20. Thiết kế hệ cảnh báo và chuyển mode theo hai giai đoạn

Một chiến lược có thể vận hành:

**Giai đoạn A — kiểm tra trước khi Agent chạy**

- Model có được gán và xuất bản trong đúng Player build?
- Observation/action spec và backend/version có nằm trong compatibility matrix?
- Thiết bị có nằm trong danh sách được bật inference sau performance QA?
- Nếu bất kỳ điều kiện bắt buộc nào không đạt, chọn HeuristicOnly hoặc safe idle **ngay từ bootstrap**.

**Giai đoạn B — theo dõi khi đang chạy**

- Model runner có trả output hợp lệ? Action finite và nằm trong bounds?
- Latency/backlog có vượt ngưỡng **trong nhiều cửa sổ đo hợp lệ**, không phải một frame spike ngẫu nhiên?
- Game có ở trạng thái an toàn để chuyển policy không?
- Khi có lỗi đã được hệ theo dõi xác nhận, **chặn áp action cũ → chuyển mode theo API version → xác minh Heuristic được gọi → log một sự kiện**.

**Cảnh báo:** ví dụ `PolicyAvailabilityGate` không có code backend-specific để tự phát hiện inference failure. Cần tích hợp health signals/exception paths **thực** của package/inference backend đang dùng. Nếu không có API báo lỗi an toàn, trọng tâm phải là **preflight + device compatibility gate**, không hứa “mọi lỗi đều tự fallback”.

### Không chuyển qua lại liên tục

Một model chậm trong một frame không đủ lý do bật/tắt `BehaviorType` mỗi giây. Dùng hysteresis/cooldown theo policy, ghi nguyên nhân và chuyển có thời điểm rõ. Với lỗi compatibility nghiêm trọng, thường nên **giữ rule mode cho phần còn lại của session** hoặc tới lần restart; chỉ quay lại model sau khi được kiểm nghiệm.

## 21. Tối ưu trước khi bỏ model

Nếu V2 không đạt ngân sách trên máy B, có các lựa chọn ít rủi ro hơn việc chuyển tất cả sang Heuristic:

| Can thiệp | Mục đích | Rủi ro cần đo |
| --- | --- | --- |
| Giảm **Decision Period frequency** (tăng Period) | Bớt quyết định mới mỗi giây | Robot phản ứng chậm hơn, va chướng ngại nhiều hơn. |
| Giảm số Agent đồng thời | Giảm batch size/physics/sensors | Gameplay khó/nhạt khác thiết kế. |
| Chọn model nhỏ hơn | Ít phép toán/weights | Policy quality/reward/success rate có thể giảm. |
| Chuyển CPU ↔ GPU backend khi hỗ trợ | Tìm runtime phù hợp device | Upload/readback/dispatch, graphics contention, memory. |
| Giảm quan sát đắt | Bớt raycasts/camera sensors | Model cần train lại nếu observation spec/semantics đổi. |
| Batch và lên lịch Agent hợp lý | Giảm overhead scheduler hoặc peak spikes | Không phải mọi runtime hỗ trợ tối ưu giống nhau. |
| Giảm VFX/lighting trong scene | Có thêm frame budget chung | Không phải giảm riêng inference, chất lượng hình ảnh đổi. |
| Heuristic trên tier được duyệt | Không cần model ở tier đó, vẫn có hành vi tối thiểu | AI quality/pathfinding phải được test độc lập. |

**Không đổi observation space hoặc action space chỉ trong Player mà không đổi model.** Nếu từ 4 floats sang 6 để thêm ray sensor, model hiện tại không tự biết ý nghĩa hai biến mới. Huấn luyện/export lại hoặc dùng policy khác đã tương thích.

### Một phép thử quyết định tần suất

Giả sử Android B có V2 period 1: P95 39,1 ms, success 97%. Tăng `DecisionPeriod` lên 5 khiến P95 xuống 32,0 ms nhưng success còn 82% (số giả định khác bài trước). Theo gate **P95 ≤33,3** và **success ≥90%**, phép thử mới **vẫn FAIL** dù FPS đạt. Điều này giúp tránh tối ưu “đẹp dashboard” mà robot không làm được nhiệm vụ.

## 22. Memory, thermal và năng lượng: chi phí ngoài frame time

Một model được import/loaded có thể tiêu tốn:

- Model weights trong asset/build artifact, intermediate tensors và buffers inference.
- Bộ nhớ native/GPU của backend, có thể được giữ lại để tái sử dụng.
- Camera sensor textures/render targets hoặc RayPerception buffers.
- Allocation khi nhiều Agents tạo và huỷ runner/Policy theo Scene.
- Băng thông bộ nhớ/điện năng khi GPU/CPU chạy model nhiều lần mỗi giây.

**Pool hoặc reuse inference worker** theo hướng dẫn backend/version thích hợp có thể tránh load lại liên tục, nhưng không được để model runtime còn giữ references sang Scene đã unload. Nếu Agent model được đổi runtime, phải dọn đúng instance/worker theo API package; **không gọi Destroy tùy tiện với native/GPU buffer**.

### Những gì cần đo

| Metric | Nguồn phù hợp | Giới hạn |
| --- | --- | --- |
| OS process footprint / peak | Android/iOS/system profiling | Khác Unity allocator reserved; cần cùng định nghĩa. |
| Unity native/managed/graphics allocations | Unity Memory Profiler/Profiler | Snapshot có overhead, không phải mọi GPU memory đều được thể hiện. |
| GPU workload khi inference | GPU/graphics profiler được hỗ trợ trên target | GPU backend có thể cùng dùng GPU với rendering; CPU marker không phản ánh hết. |
| Thermal state | OS/device API khi có | Thiết bị không báo thì ghi “Not available”, không suy đoán. |
| Battery/power | Device power profiler hoặc test bench theo policy | Cần thời lượng đủ và điều kiện ánh sáng/mạng ổn định. |
| Scene transitions | Timeline + memory snapshots/handles | Tìm model/Agent/sensors giữ lại sau unload. |

Trong bài giả lập, Android B V2 có peak memory 862 MB so budget 800 MB. Dù inference chạy nhanh hơn sau tối ưu, **memory vẫn FAIL nếu còn 862 MB**. Một thay đổi performance chỉ được duyệt khi cả ngân sách RAM, độ trễ và chức năng vẫn đúng.

## 23. Ma trận QA để kiểm chứng inference và fallback

| Mã | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| M01 | Model được gán trên Player Prefab release | Inference Only chạy, không phụ thuộc Python trainer. |
| M02 | Model không được gán ở bản QA | Heuristic Only được chọn trước hành động đầu; mã MODEL_NOT_ASSIGNED. |
| M03 | Có model nhưng sai số quan sát/action | Build validation FAIL hoặc policy chọn safe mode có bằng chứng; không áp output vô nghĩa. |
| M04 | Model export không tương thích backend | Chặn release; không khẳng định runtime fallback bắt được native crash. |
| M05 | Heuristic target tồn tại, không có chướng ngại | Robot đuổi mục tiêu trong tốc độ đã clamp và hoàn thành nhiệm vụ. |
| M06 | Heuristic target biến mất giữa Scene | Robot dừng/neutral; không dùng target reference cũ. |
| M07 | Chướng ngại đơn giản | Rule đi tránh theo hợp đồng lab; trường hợp bị kẹt được nhận diện. |
| M08 | Action model chứa NaN/Infinity trong test có kiểm soát | Không áp movement không hữu hạn; ghi lỗi/safe mode. |
| M09 | Chuyển mode khi đang có action cũ | Cờ forceRules ngăn áp action stale, chính policy mode được cập nhật. |
| M10 | Chuyển mode nhiều lần trong một giây (negative) | Hệ hạn chế/throttles, không tạo memory leaks hoặc oscillation. |
| M11 | Behavior Name/Vector Observation Size = 4 | Runtime nhận đúng 4 observations theo thứ tự training. |
| M12 | Continuous Action Size = 2 | Heuristic và model cùng mapping world X/Z [-1,1]. |
| M13 | Decision Period 1→5 | Decision rate giảm tương ứng, action latency/success rate được đo lại. |
| M14 | Take Actions Between Decisions bật/tắt | Không bị dừng–đi bất ngờ; physics policy được xác minh. |
| M15 | 1/8/24 Agents trong cùng Scene | Đo decision calls, inference batch, P95/GC/memory và thành công. |
| M16 | CPU backend được hỗ trợ | Có Player/device evidence, không chỉ Editor. |
| M17 | GPU backend được hỗ trợ | Có GPU workload/readback/graphics contention và memory evidence. |
| M18 | Model cold load và first action | Thời gian được đo riêng với steady-state inference. |
| M19 | Warm-up 15 giây + 60 giây đo | Sample count đủ, mode/build ID đúng và recorder không bị pause. |
| M20 | Sustained 20 phút | Cửa sổ phút đầu/phút 20, memory/thermal status được ghi. |
| M21 | Android A, B và iOS C theo kịch bản mẫu | A/C inference đạt mẫu, B inference FAIL; không gộp kết quả. |
| M22 | Android B Heuristic | P95/memory/success đạt ngân sách; không tuyên bố model đã chạy. |
| M23 | Mất mạng trong Player inference | Nếu model đã đóng gói local thì policy không đòi Python/server trainer; game network riêng vẫn test. |
| M24 | Pause/resume/background trên mobile | Không áp action stale sau resume, không ghi frame benchmark bị pause là PASS. |
| M25 | Load/unload Scene nhiều lần | Không còn Agent/runner/sensors/models bị giữ ngoài policy. |
| M26 | Đổi model giữa session nếu feature hỗ trợ | Tại safe point, đúng contract, dọn worker cũ, action không sai dimension. |
| M27 | Model không có trong build artifact (negative test) | Build gate phát hiện; QA fallback chạy nếu policy cho phép. |
| M28 | Multiplayer với AI authoritative | Không có client tự tạo reward/movement authority khi chuyển policy. |
| M29 | Heuristic có tỷ lệ hoàn thành thấp | Gameplay quality gate FAIL dù performance tốt. |
| M30 | Device lab offline hoặc thiếu 1 trong 3 runs | UNVERIFIED, không dùng số Editor thay cho Player. |
| M31 | Release build không có debug trainer | Robot inference hoặc fallback vẫn có policy hợp lệ, không chờ Python. |
| M32 | Bản phân phối sau ký và đóng gói | Model hash, mode/behavior, symbols/build ID và smoke result đúng artifact đã duyệt. |

**Ghi bằng chứng:** mỗi testcase gắn Player build ID, Unity/ML-Agents/backend version, OS/device, model hash, observation/action contract, DecisionRequester settings, mode hiệu lực, FPS cap, sample window, inference backend stats nếu có, OS memory, tỷ lệ hoàn thành, logs redacted và PASS/FAIL/UNVERIFIED. Một Screenshot robot đang di chuyển **không chứng minh** có model inference; robot có thể chạy Heuristic.

## 24. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra đúng |
| --- | --- | --- |
| Robot không di chuyển trên Android release | Model thiếu, behavior mode sai, Agent chưa nhận decision, target null, action mismatch | Xem effective Behavior Type, model/Agent logs, action spec, DecisionRequester và physics. |
| Heuristic không được gọi dù Model null | Behavior Type vẫn Inference Only/Default, policy đã initialize trước khi chuyển | Chọn HeuristicOnly sớm và kiểm lifecycle/API version. |
| Model trả output nhưng robot đứng yên | `OnActionReceived` bỏ qua input, Rigidbody kinematic/collider/config sai, speed=0, target null | Debug action values, physics step và Transform/Rigidbody authority. |
| FPS tụt khi tăng Agent từ 8 lên 24 | Inference batching, sensors/raycast, physics/render hoặc observation overhead | So markers và V0/V1/V2 trên target, không đoán là GPU model. |
| P95 Model tăng nhưng Profiler marker ApplyAction nhỏ | Model compute/sensor/backend/GPU chứ không nằm trong marker ApplyAction | Dùng backend markers và GPU timeline đúng version. |
| GPU inference “nhanh” nhưng render frame chậm | Compute và render tranh GPU hoặc readback/queue stalls | GPU profiler/present timings, thử backend CPU nếu hỗ trợ. |
| First action trễ nhưng steady FPS tốt | Model load/compile/warm-up, policy init/sensor setup | Đo model-to-first-action riêng, tránh “xóa” dữ liệu cold-start. |
| Model load trước vào menu, chuyển Scene lại load lần nữa | Runner/model ownership/lifetime sai | Kiểm Scene/persistent policy, object cleanup và asset handles. |
| Fallback robot đâm tường | Luật tránh vật cản quá đơn giản, target path không có | Nâng rule/NavMesh hoặc chọn safe idle, test success riêng. |
| FPS cải thiện khi tăng Period nhưng nhiệm vụ fail | Ít quyết định, phản ứng chậm/action repeat không phù hợp | Giữ gate gameplay success và action latency bên cạnh P95. |
| Memory tăng dù giảm model calls | Weights/buffers/sensors/Scene references vẫn giữ, pool/runner chưa dọn | Unity+OS memory evidence, unload/Dispose theo API. |
| Android B chậm ở phút 20 | Nhiệt **hoặc** thay workload/memory/OS/sensor count | Thu thermal state nếu có, CPU/GPU/memory trace và timeline. |
| Release khác Editor | Backend/AOT/graphics/sensors/package versions, Editor overhead | Player build đúng target, locked dependencies, shader/physics settings. |
| Script `RequestDecision` đo gần 0 ms | Request chỉ enqueue/schedule, không đại diện model execute | Dùng backend-specific profiling và end-to-end metrics. |
| QA bỏ model rồi thấy robot vẫn đi | Model không được gọi; Heuristic đã hoạt động | Xác nhận mode hiệu lực; đây có thể là PASS fallback, không phải PASS inference. |

### Trình tự điều tra tiết kiệm thời gian

1. **Xác nhận policy thực tế:** đang Training/Inference/Heuristic, model asset tồn tại không, có Python trainer không?
2. **Xác nhận contract:** observation count/order/stack, action spec, DecisionPeriod và physics step.
3. **Xác nhận Agent lifecycle:** `Initialize`, `CollectObservations`, `Heuristic` hoặc runner và `OnActionReceived`.
4. **Xác nhận performance scope:** V0/V1/V2, Agent count, model/backend versions, device thermal status.
5. **Đối chiếu markers và Player frame data:** quan sát, inference, action, physics, rendering.
6. **Đổi một biến mỗi lượt:** model size, backend, Period, số Agent hoặc sensors.
7. **Đo lại Release-like:** cả frame pacing, memory, time-to-first-action, success rate và game state.

## 25. Bài tập: chọn inference hay heuristic cho ba thiết bị

### Dữ kiện cho người học

Một game Unity có 24 robot trong Scene `InferenceLab`. Model và luật C# tạo cùng hai continuous actions world X/Z, cùng bốn quan sát (local direction X/Z, distance, obstacle ray flag). Nhịp giả định 50 decision opportunities/s/Agent khi `DecisionPeriod=1`. Phép đo được làm trên ba thiết bị có cùng Scene/camera/quality và cùng model. Các số **hoàn toàn giả lập**, không phải benchmark thực.

**Release policy của bài:** P95 frame interval ≤**33,3 ms**, OS process peak ≤**800 MB**, cold model-to-first-action ≤**1.500 ms**, nhiệm vụ thành công ≥**90%**. Với mỗi mode/thiết bị đã có ba lượt đo hợp lệ trừ khi câu hỏi yêu cầu giả sử thiếu chứng cứ.

| Máy | Policy | P95 frame | OS peak | Cold model→action | Success |
| --- | --- | ---: | ---: | ---: | ---: |
| Android A | Heuristic | 23,5 ms | 630 MB | N/A | 94% |
| Android A | Inference | 31,5 ms | 710 MB | 740 ms | 98% |
| Android B | Heuristic | 29,2 ms | 735 MB | N/A | 94% |
| Android B | Inference | 39,1 ms | 862 MB | 1.900 ms | 97% |
| iOS C | Heuristic | 23,0 ms | 650 MB | N/A | 95% |
| iOS C | Inference | 28,4 ms | 695 MB | 860 ms | 96% |

Model inference backend có P95 **theo batch** ở A = 2,4 ms, B = 6,8 ms và C = 2,1 ms (định nghĩa batch được chuẩn hóa giữa ba máy). Một người đề nghị không kiểm model asset lúc bootstrap, cứ để InferenceOnly và tin rằng Heuristic sẽ tự chạy khi model thiếu. Một người khác đề nghị tăng `DecisionPeriod` trên B từ 1 lên 5; phép thử phụ cho kết quả **P95=32,0 ms nhưng success=82%**.

### Yêu cầu

1. Tính frame budget 30 FPS và mức **dư/vượt** ngân sách P95 cho A/B/C ở mode Inference.
2. So memory và cold-to-first-action với budget; thiết bị nào không đạt toàn bộ tiêu chí Inference dù success ≥90%?
3. Nếu model bị thiếu trong build cho B, hãy mô tả cách bootstrap chọn mode, cách `Heuristic` tạo hai actions và ai chịu trách nhiệm cho movement.
4. Với `24 Agent` và `50 Academy steps/s` giả định, tính decision requests/s ở Period 1 và Period 5. Vì sao số đó không bằng số lần GPU kernel được gọi?
5. Phép thử tăng DecisionPeriod lên 5 trên B đạt P95 32,0 ms nhưng success 82% có được thông qua không? Vì sao?
6. Tính chênh lệch `P95 V2−V1` ở B. Có được gọi đây là “thời gian model inference” không? Đối chiếu với backend P95=6,8 ms/batch.
7. Lập bảng ít nhất **sáu nguồn bằng chứng** để kiểm tra inference trên thiết bị: shape contract, mode, cold-load, frame P95, backend marker, OS peak và success.
8. Nếu thiếu một trong ba lượt đo B vì device lab offline, bạn ghi `PASS`, `FAIL` hay `UNVERIFIED` cho **tính đầy đủ dữ liệu**? Có được lấy số từ Editor bù vào không?
9. Viết một ca test ép Model null, một ca test mismatch action spec và một ca test model bị lỗi trước khi có callback C#; nêu giới hạn hot fallback.
10. Đề xuất policy phát hành theo tier: A/C chạy Inference, B tạm chuyển Heuristic nếu sản phẩm chấp nhận chất lượng; cần kiểm điều gì trước khi bật rule mode cho B?

### Tự đối chiếu

- **30 FPS:** `1000/30 ≈33,33 ms`; bài dùng budget 33,3 ms.
- **A Inference:** `33,3−31,5=1,8 ms` headroom; memory 710 còn **90 MB**, cold 740 còn **760 ms**, success 98%. **Đạt bốn tiêu chí**.
- **B Inference:** `39,1−33,3=5,8 ms` vượt frame; memory `862−800=62 MB` vượt; cold `1.900−1.500=400 ms` vượt, dù success 97%. **Không đạt**.
- **C Inference:** `33,3−28,4=4,9 ms` headroom; memory 695 còn **105 MB**, cold 860 còn **640 ms**, success 96%. **Đạt bốn tiêu chí**.
- **B Heuristic:** P95 29,2 còn **4,1 ms**, memory 735 còn **65 MB**, success 94%. Có thể dùng làm **fallback đạt các tiêu chí áp dụng cho rule mode**, với điều kiện behavior/pathfinding/gameplay đã được QA; tiêu chí cold **model** load không áp dụng khi model không chạy.
- **Decision requests:** Period 1: `24×50=1.200/s`; Period 5: `24×(50/5)=240/s`. Backend batching có thể gom nhiều Agents, nên số requests khác GPU dispatch.
- **Period 5 thử phụ:** P95 32,0 ms PASS ngân sách thời gian nhưng **success 82% <90%**, nên **FAIL gameplay quality**.
- **P95 delta B:** `39,1−29,2=9,9 ms` là chênh **end-to-end** giữa hai chính sách; không phải model execution time. Backend ghi 6,8 ms/batch theo metric riêng.
- **Missing model:** chọn `HeuristicOnly` trước khi Agent hoạt động, xác nhận `Heuristic` gọi thực, `OnActionReceived` áp cùng action spec; không trông cậy tự fallback từ `InferenceOnly`.
- **Data missing:** thiếu lượt B = **UNVERIFIED** về completeness, không bịa mẫu hoặc lấy Editor làm Player target; chỉ duyệt khi đủ evidence.
- **Release decision:** chỉ cho A/C dùng Inference nếu các build/functional gates thật đã đạt; B cần xác nhận rule được sản phẩm chấp nhận và verify trên đúng signed Player, không bật model B chỉ vì robot hoàn thành 97% nhiệm vụ.

## 26. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “FPS Editor đủ cao là Android inference đạt.” | Editor và Player khác backend, threading, GPU, memory/thermal. |
| “Heuristic của ML-Agents là input bàn phím.” | Heuristic có thể là luật tự động trong C#, không cần người bấm phím. |
| “BehaviorType.InferenceOnly thiếu model thì luôn gọi Heuristic.” | Không dựa vào fallback ngầm; chọn và kiểm HeuristicOnly chủ động. |
| “Model asset khác null là chắc chắn chạy được.” | Còn observation/action shape, backend, OS/GPU và Player packaging. |
| “Đồng hồ quanh RequestDecision đo model time.” | Quyết định có thể được schedule; cần profiler/backend timing. |
| “Thời gian quan sát chính là inference.” | CollectObservations/raycasts khác model compute. |
| “Chênh P95 frame V2−V1 chính là P95 inference.” | Hai percentile của gameplay khác policies, workload có thể khác. |
| “P95 CPU và P95 GPU cộng lại bằng P95 frame.” | CPU/GPU pipeline và percentile không nhất thiết cùng frame. |
| “GPU backend luôn nhanh hơn CPU.” | Phụ thuộc model size/batch, device, dispatch/readback và GPU rendering load. |
| “Giảm Decision Period nghĩa là giảm inference calls.” | **Tăng** Period mới giảm tần suất decisions, theo scheduler. |
| “Giảm decisions mà FPS tốt hơn là đủ.” | Còn action latency, collisions, mission completion và UX. |
| “Không có model thì Heuristic nên skip gameplay validation.” | Physics/reward/authority phải giữ cùng contract. |
| “Model load time bằng một lần inference.” | Cold asset/runner init và steady execution là hai đo khác. |
| “Model nặng 5 MB thì RAM tăng đúng 5 MB.” | Runtime tensors/GPU buffers/native memory có thể lớn hơn artifact size. |
| “B máy nóng vì P95 tăng lúc phút 20.” | Chưa có thermal evidence; có thể do memory/workload khác. |
| “Try/catch C# bắt được mọi native inference crash.” | Không bảo đảm; preflight và release QA quan trọng hơn. |
| “Một máy PASS là cả sản phẩm PASS.” | Cần mọi device tier/quality/functional gates đã cam kết. |
| “Thiếu kết quả device lab được xem là PASS.” | Thiếu evidence là UNVERIFIED và phải được xử lý theo policy. |

## 27. Checklist trước khi phát hành một Agent inference có fallback

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Model, backend và ML-Agents version đã được khóa chưa? | Có model ID/hash và package/runtime versions đúng Player. |
| Observation/action contract có giống lúc training không? | Đủ dimension, thứ tự, normalization, branches và action meanings. |
| Behavior mode thực đã được xác minh chưa? | Inference Only/Heuristic Only khớp build/device policy. |
| Có kiểm Model null trước khi Agent action không? | Test thiếu model chạy rule có log code, không freeze. |
| Có xử lý model incompatible/runner failure không? | Build gate + smoke test; runtime fail-safe trong phạm vi API hỗ trợ. |
| Heuristic có tự hoạt động không cần người chơi không? | Có đường mục tiêu/obstacle, không cần keyboard trên mobile. |
| Heuristic dùng cùng action application không? | `OnActionReceived` xử lý chung và clamp action. |
| Chuyển mode có ngăn action stale không? | Chuyển ở safe point, forceRules/neutral, verify runtime mode. |
| Có tách observation/model/action cost không? | Profiler markers/backend metrics, không lấy P95 delta làm model time. |
| Decision frequency đã được đo chưa? | DecisionPeriod, requests/s, batch size và action repeat có evidence. |
| Có đo cold model-to-first-action không? | Đo riêng warm-up và steady gameplay. |
| Có Player release-like benchmark trên device không? | P50/P95/P99, OS memory, thermal khi có, cùng Scene/profile. |
| Có ma trận 1/8/24 Agents không? | Không ngoại suy tuyến tính từ một Agent. |
| Có sustained 20 phút không? | Chạy liên tục, ghi frame windows và memory trend, không suy nhiệt vô căn cứ. |
| Fallback có đủ chất lượng gameplay không? | Success rate, obstacle handling, latency và safety tests. |
| Không có Python trainer thì Player vẫn chạy chứ? | Inference hoặc rule mode hoạt động offline theo tính năng game. |
| Có test background/Scene unload không? | Không policy/Agent/runner bị giữ sai, không action stale khi resume. |
| Dữ liệu thiếu có được ghi UNVERIFIED không? | Không bù bằng Editor numbers hoặc lượt đo bịa. |
| Final artifact có đúng model/config đã QA không? | Signed Player hash, behavior, backend và fallback version khớp. |

**Ghi nhớ:** ML-Agents giúp đưa chính sách đã huấn luyện vào game Unity, nhưng **chi phí suy luận thật** phải được đo trong **Player trên thiết bị đích** và tách khỏi quan sát, physics, render và model startup. Dùng cùng Agent/Action Spec để so **model inference** với **Heuristic theo luật**, ghi Decision Period và backend/batch size, rồi kiểm cả **frame P95, bộ nhớ, độ trễ lẫn chất lượng hành vi**. Khi thiếu mô hình, hãy chủ động chọn **HeuristicOnly** trước khi chạy, bảo vệ khỏi action cũ và kiểm thử fallback như một tính năng chính thức — không trông cậy vào chuyển đổi ngầm hoặc khả năng bắt mọi lỗi native. Quyết định phát hành chỉ hợp lệ khi có đủ bằng chứng cho từng tier thiết bị và không còn điều kiện bắt buộc bị bỏ qua.
