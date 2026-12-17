# Dựng sân tìm đích rồi đặt lại vị trí Agent và mục tiêu trong OnEpisodeBegin

Hãy tưởng tượng một nhân vật hình hộp đứng trên sân phẳng, cần tự học cách đi tới một quả cầu màu xanh. Nếu lần nào người học cũng xuất phát tại cùng vị trí và quả cầu không di chuyển, mô hình có thể **ghi nhớ một đường đi cố định** thay vì học hành vi tìm đích. Ngược lại, nếu sân được đổi vị trí ngẫu nhiên nhưng **vận tốc, trạng thái va chạm hoặc bộ đếm cũ chưa được đặt lại**, tập huấn luyện sẽ chứa những lần bắt đầu bất thường khiến việc học khó ổn định.

Trong Unity ML-Agents, **`OnEpisodeBegin()` là nơi chuẩn bị trạng thái ban đầu của một episode**: đặt Agent và mục tiêu vào các vị trí hợp lệ, xóa vận tốc/tác dụng từ episode trước và reset những bộ đếm phụ thuộc episode. Bài thuộc chương **Huấn luyện với ML-Agents** của module **GAME_UNITY**, kết nối scene, GameObject/prefab, C# và MonoBehaviour với vật lý 3D, kiểm thử và đo kết quả trên Player. Bạn sẽ tạo một sân tìm đích đủ nhỏ để quan sát được toàn bộ vòng lặp, rồi kiểm tra rằng sự ngẫu nhiên không làm mất tính hợp lệ của môi trường.

Bài dùng **Unity ML-Agents package** và **Python trainer tương thích** với nhau. Các tên class runtime như `Agent`, `VectorSensor`, `ActionBuffers` và `Behavior Parameters` là các khái niệm/API cốt lõi; **giao diện Inspector, trainer YAML và cách phân phối package có thể khác theo phiên bản**. Mã minh họa dùng Rigidbody 3D, sân nằm ngang; không tự áp dụng trực tiếp cho Rigidbody2D hoặc XR.

**Sau bài học, bạn có thể:**

- Mô tả chính xác vòng đời `Initialize → OnEpisodeBegin → CollectObservations → OnActionReceived → EndEpisode/MaxStep`.
- Dựng một arena 3D gồm sàn, Agent có Rigidbody/Collider, Goal có Trigger và root riêng.
- Đặt **ngẫu nhiên** vị trí Agent và Goal trong giới hạn sân, có khoảng cách tối thiểu và phương án dự phòng.
- Reset **`Rigidbody.position`, `rotation`, velocity, angular velocity** và state phụ mỗi đầu episode.
- Thiết kế sáu quan sát vector nhất quán với hai action liên tục, reward đạt đích và phạt thời gian.
- Cấu hình `Behavior Parameters`, `Decision Requester` và `Max Step` để lần chạy test khớp C#.
- Huấn luyện một mô hình baseline, kiểm tra bằng Heuristic/Inference và nhận diện reward hacking.
- Viết PlayMode smoke test để bắt lỗi spawn chồng đích, velocity chưa xóa và sự cố khi nhân bản arena.

## 1. Tìm đích là một episode gồm những gì?

Một **episode** là một lần Agent thử hoàn thành nhiệm vụ từ trạng thái khởi đầu đến điểm kết thúc. Trong bài này:

1. Chọn hai vị trí ngẫu nhiên **không chồng nhau** trong sân: Agent và Goal.
2. Xóa chuyển động cũ để Agent **đứng yên tại điểm xuất phát**.
3. Agent nhận quan sát (hướng/khoảng cách tương đối đến đích, vận tốc, vị trí trong sân).
4. Policy/trainer chọn action: đi theo trục **X/Z** trên mặt phẳng.
5. Nếu chạm Goal: nhận thưởng **+1**, gọi `EndEpisode()` và chuẩn bị lượt mới.
6. Nếu rời vùng sân: nhận phạt **−1**, kết thúc.
7. Nếu hết số bước tối đa `Max Step`: ML-Agents tự kết thúc episode theo cơ chế Agent, sau đó chuẩn bị lượt mới; không cần tạo vòng reset riêng trong `Update`.

```mermaid
flowchart TD
    A["OnEpisodeBegin: chọn vị trí, reset Rigidbody"] --> B["CollectObservations: 6 floats"]
    B --> C["Policy / Heuristic tạo action X,Z"]
    C --> D["OnActionReceived: di chuyển + step penalty"]
    D --> E{"Đã chạm đích?"}
    E -->|Có| F["AddReward(+1), EndEpisode"]
    E -->|Không| G{"Ra ngoài hoặc MaxStep?"}
    G -->|Ra ngoài| H["AddReward(-1), EndEpisode"]
    G -->|MaxStep| I["Agent tự kết thúc lượt"]
    G -->|Chưa| B
    F --> A
    H --> A
    I --> A
```

### Bốn trạng thái quan trọng

| Thành phần | Tồn tại ở đâu? | Reset ở đầu episode? |
| --- | --- | --- |
| **Vị trí, hướng Agent** | Rigidbody/Transform. | **Có**, đặt về spawn mới. |
| **Vận tốc tuyến tính/góc** | Rigidbody 3D. | **Có**, nếu không Agent “trượt” từ lượt trước. |
| **Vị trí Goal** | Goal Transform/Collider. | **Có**, tạo nhiệm vụ mới và tránh học thuộc đường cố định. |
| **Điểm thưởng, bộ đếm episode** | Agent/ML-Agents và state script phụ. | ML-Agents quản lý episode reward/step nội bộ; **state riêng của bạn phải tự reset**. |

**Không gọi `OnEpisodeBegin()` thủ công mỗi frame.** Trong môi trường huấn luyện, framework gọi nó khi khởi đầu episode và khi một episode kết thúc. Thủ công chỉ phù hợp với **test có kiểm soát**; nếu gameplay tự đặt vị trí trong `Update`, Agent sẽ “teleport” giữa các action và không học được động lực học thực tế.

## 2. Dựng scene Arena tìm đích trong Unity

Tạo scene `FindGoalTraining` riêng khỏi scene gameplay thương mại để dễ quan sát, lặp lại và tăng số lượng môi trường song song khi cần. Cấu trúc mẫu:

```text
FindGoalTraining (scene)
└── Arena_01 (Empty GameObject, position = 0,0,0)
    ├── Floor (Cube, center y=-0.25, scale 12,0.5,12)
    ├── Wall_N / Wall_S / Wall_E / Wall_W (tùy chọn)
    ├── FindGoalAgent (Cube + BoxCollider + Rigidbody + Agent script)
    └── Goal (Sphere + SphereCollider isTrigger = true)
```

| Đối tượng | Inspector/setup | Vì sao? |
| --- | --- | --- |
| **Arena_01** | Transform không xoay nghiêng, **scale (1,1,1)**; có thể quay quanh Y hoặc dịch toàn root. | Spawn sử dụng tọa độ **local** để nhân bản arena. |
| **Floor** | Cube rộng 12×12, tâm y=−0,25, đỉnh sàn ở y=0; có Collider. | Agent có Rigidbody đứng trên sàn thay vì rơi. |
| **Agent** | Cube kích thước khoảng 0,9×0,9×0,9, tâm ở y≈0,45; thêm Rigidbody, BoxCollider, `FindGoalAgent`. | Có va chạm vật lý và nhận action. |
| **Rigidbody** | `Use Gravity = true`, `Is Kinematic = false`, khóa `Freeze Rotation X/Z`; có thể chỉnh damping ma sát phù hợp. | Không ngã lăn; vẫn giữ phản ứng vật lý theo chiều Y. |
| **Goal** | Sphere bán kính khoảng 0,4–0,45, tâm y≈0,45; SphereCollider **Is Trigger = true**; không cần Rigidbody riêng. | Agent có Rigidbody đi vào trigger và nhận sự kiện chạm đích. |
| **Walls** | Đặt gần mép sân ±6 nếu dùng, có Collider; không gắn script làm đổi Agent pose. | Giới hạn vùng đi lại; nếu có tường, điều chỉnh luật phạt biên nhất quán. |
| **Camera/Light** | Camera nhìn từ trên/xéo, có ánh sáng, màu Agent và Goal dễ phân biệt. | Người quan sát thấy quá trình học; camera không bắt buộc là observation. |

Với **Floor** rộng 12 m, vùng chọn spawn ví dụ **X,Z ∈ [−4,4]**, để lại khoảng đệm tránh chạm tường ngay khi bắt đầu. Agent và Goal ở độ cao theo collider, không đặt cùng y=0 nếu pivot nằm giữa hình. **Không tạo Goal bên dưới Agent** và không đánh dấu collider Agent là trigger trừ khi bạn chủ động thiết kế lại điều kiện chạm.

### Prefab để tăng tốc huấn luyện

Khi chạy nhiều Agent cùng lúc, biến toàn bộ `Arena_01` thành **prefab Arena** gồm root, floor, Agent và Goal được gán reference **trong cùng prefab**. Dịch các bản Arena sang các vùng không giao nhau, ví dụ tâm X=0, 25, 50. Mỗi Agent phải dùng Goal thuộc **arena của chính nó**, không tìm bằng `GameObject.Find("Goal")` hoặc `FindObjectOfType` vì có thể lấy nhầm đối tượng từ sân khác.

## 3. Hiểu vòng đời Agent trước khi viết reset

| Method/cơ chế | Khi nào chạy? | Nên đặt logic gì? |
| --- | --- | --- |
| `Initialize()` | Khởi tạo Agent một lần cho vòng đời component. | Lấy `Rigidbody`, cache references, cấu hình ổn định. |
| `OnEpisodeBegin()` | Bắt đầu episode mới sau khởi tạo hoặc sau kết thúc. | Random spawn, xóa velocity/rotation, reset state và Goal. |
| `CollectObservations(VectorSensor)` | Khi hệ thống yêu cầu quan sát cho một decision. | Ghi **cùng số và thứ tự** quan sát mỗi lần. |
| `OnActionReceived(ActionBuffers)` | Khi Agent được cấp action (tần suất chịu ảnh hưởng Decision Requester). | Di chuyển Rigidbody, tính step penalty phù hợp. |
| `OnTriggerEnter(Collider)` | Physics phát hiện collider Agent đi vào Goal trigger. | Kiểm đúng collider, thưởng và `EndEpisode()`. |
| `FixedUpdate()` | Tần suất physics. | Kiểm tra rơi/ra ngoài vùng nếu cần, không random spawn liên tục. |
| `EndEpisode()` | Do code gọi khi thắng/thua. | Đánh dấu episode kết thúc; framework bắt đầu lượt tiếp theo. |
| **Max Step** | Agent đạt giới hạn bước đã cấu hình. | Framework tự kết thúc; dùng để tránh lượt chạy vô hạn. |

**Đừng nhầm `Start()`/`Awake()` của MonoBehaviour với `OnEpisodeBegin()`.** `Initialize()` thường dành cho setup một lần; nếu random Goal trong `Start()` thì sau mỗi `EndEpisode()` Goal có thể không được đặt lại. Ngược lại, nếu tạo mới GameObject/Material trong mỗi `OnEpisodeBegin()`, đào tạo hàng nghìn lượt dễ gây GC/memory churn.

### Định nghĩa kết thúc rõ ràng

- **Thành công:** Agent Collider đi vào đúng Goal Collider. Không dựa vào tên GameObject bằng string hoặc `OnCollisionEnter` khi Goal đã được cấu hình **Is Trigger**.
- **Thất bại:** Agent rơi xuống dưới sàn hoặc đi quá biên theo tọa độ local.
- **Timeout:** `Max Step`; số bước ở Agent không phải đồng hồ thời gian thực do `Time.timeScale` có thể thay đổi.
- **Không kết thúc nhầm:** cùng một trigger có thể có các callback khi đối tượng bị teleport/enable; dùng cờ `episodeActive` để chặn thưởng trùng sau khi kết thúc.

## 4. Bất biến reset: không spawn đè và không mang động lượng cũ

Hãy coi `OnEpisodeBegin` như bước tạo ra một **trạng thái hợp lệ**:

| Bất biến | Cách kiểm tra |
| --- | --- |
| Agent nằm trong sân | `abs(localX), abs(localZ) <= spawnHalfExtent`. |
| Goal nằm trong sân | Điều kiện tọa độ local tương tự. |
| Khoảng cách tối thiểu | Khoảng cách X/Z giữa Agent và Goal **≥ 2 m** trong lab. |
| Không spawn xuyên sàn | Agent/Goal center y khớp collider và sàn tại y=0. |
| Không có động lượng từ lượt trước | Linear velocity = (0,0,0), angular velocity = (0,0,0). |
| Không mang reward/state phụ từ lượt trước | Xóa timer, previous distance, “already rewarded”, target cached nếu có. |
| Goal thuộc đúng arena | Reference trong prefab, vị trí tạo từ `arenaRoot.TransformPoint`. |
| Cùng topology observation | Mọi lần `CollectObservations` ghi **6 floats** cùng thứ tự. |

### Random có giới hạn và fallback

Đặt Agent ở một điểm ngẫu nhiên trong hình vuông spawn. Thử chọn Goal nhiều lần cho tới khi đủ khoảng cách. Dùng số lượt thử tối đa **64**, tránh `while(true)` nếu sân quá chật. Nếu không tìm được, dùng **hai góc đối diện** trong vùng spawn như fallback có xác định. `minSpawnDistance` phải được ràng buộc để fallback luôn hợp lệ.

Sau này khi thêm tường, chướng ngại, vùng nước hoặc bẫy, khoảng cách đơn thuần **chưa đủ**. Phải kiểm tra điểm spawn bằng footprint/collider và điều kiện gameplay: `Physics.CheckBox/CheckSphere` với LayerMask hợp lệ, raycast xuống mặt sàn, loại các vùng cấm và **tránh chồng Goal lên obstacle**. Nếu physics query được gọi ngay sau khi teleport nhiều Transform, cần cân nhắc `Physics.SyncTransforms()` đúng chỗ và đo chi phí; không gọi SyncTransforms vô điều kiện cho hàng nghìn Agent mỗi step.

**Không seed global `UnityEngine.Random.InitState` trong mỗi `OnEpisodeBegin`** khi nhiều arena dùng chung random stream: nó có thể làm các lượt giống nhau hoặc ảnh hưởng ngẫu nhiên của hệ khác. Với thí nghiệm cần tái tạo, quản lý seed từ trainer/run và một nguồn random được định nghĩa rõ theo môi trường; ghi seed trong báo cáo.

## 5. C# hoàn chỉnh: FindGoalAgent với OnEpisodeBegin

Tạo file **`FindGoalAgent.cs`** trong runtime assembly có tham chiếu Unity ML-Agents. Gán `Arena Root`, `Goal Transform` và **đúng Collider được bật Is Trigger** của Goal trong Inspector. Mẫu giữ logic reset tại một chỗ, không tạo/hủy prefab sau mỗi episode.

```csharp
using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;

[RequireComponent(typeof(Rigidbody), typeof(BoxCollider))]
public sealed class FindGoalAgent : Agent
{
    [Header("Arena references (same prefab instance)")]
    [SerializeField] private Transform arenaRoot;
    [SerializeField] private Transform goalTransform;
    [SerializeField] private Collider goalTrigger;

    [Header("Spawn in arena-local X/Z coordinates")]
    [SerializeField, Min(1f)] private float spawnHalfExtent = 4f;
    [SerializeField, Min(0.5f)] private float minSpawnSeparation = 2f;
    [SerializeField] private float agentCenterY = 0.45f;
    [SerializeField] private float goalCenterY = 0.45f;
    [SerializeField, Min(1f)] private float exitHalfExtent = 5.5f;

    [Header("Movement and reward")]
    [SerializeField, Min(0.1f)] private float moveSpeed = 3.5f;
    [SerializeField, Min(0f)] private float stepPenalty = 0.001f;

    private Rigidbody body;
    private bool episodeActive;

    // Read-only test accessors: không để test sửa physics state.
    public Vector3 AgentPosition => body.position;
    public Vector3 GoalPosition => goalTransform.position;
    public Vector3 CurrentLinearVelocity => ReadVelocity();
    public Vector3 CurrentAngularVelocity => body.angularVelocity;
    public float MinimumSpawnSeparation => minSpawnSeparation;
    public float SpawnHalfExtent => spawnHalfExtent;
    public Vector3 AgentArenaPosition =>
        arenaRoot.InverseTransformPoint(body.position);
    public Vector3 GoalArenaPosition =>
        arenaRoot.InverseTransformPoint(goalTransform.position);

    private void OnValidate()
    {
        spawnHalfExtent = Mathf.Max(1f, spawnHalfExtent);
        minSpawnSeparation = Mathf.Clamp(
            minSpawnSeparation, 0.5f, 2f * spawnHalfExtent);
        exitHalfExtent = Mathf.Max(
            exitHalfExtent, spawnHalfExtent + 0.5f);
    }

    public override void Initialize()
    {
        body = GetComponent<Rigidbody>();
        body.constraints |= RigidbodyConstraints.FreezeRotationX |
                            RigidbodyConstraints.FreezeRotationZ;
    }

    public override void OnEpisodeBegin()
    {
        episodeActive = false;

        // Chọn hai vị trí mới trong cùng local arena.
        Vector2 agentXZ = PickLocalPoint();
        Vector2 goalXZ = PickLocalPoint();
        bool validPair = false;

        for (int attempt = 0; attempt < 64; attempt++)
        {
            if (Vector2.Distance(agentXZ, goalXZ) >=
                minSpawnSeparation)
            {
                validPair = true;
                break;
            }

            goalXZ = PickLocalPoint();
        }

        if (!validPair)
        {
            // Fallback hai góc đối diện, không vòng lặp vô hạn.
            agentXZ = new Vector2(-spawnHalfExtent, -spawnHalfExtent);
            goalXZ = new Vector2(spawnHalfExtent, spawnHalfExtent);
        }

        // Goal không là con của Agent; dịch chuyển độc lập.
        goalTransform.position = ToWorld(goalXZ, goalCenterY);

        // Đặt Rigidbody, không cộng dồn Transform.Translate.
        body.position = ToWorld(agentXZ, agentCenterY);
        body.rotation = Quaternion.Euler(
            0f, arenaRoot.eulerAngles.y, 0f);

        WriteVelocity(Vector3.zero);
        body.angularVelocity = Vector3.zero;
        body.WakeUp();

        // Nếu có timer, previousDistance, trail VFX riêng,
        // hãy reset chúng tại đây trước bước quan sát tiếp.
        episodeActive = true;
    }

    // 6 floats; Behavior Parameters Vector Observation Space Size = 6.
    public override void CollectObservations(VectorSensor sensor)
    {
        Vector3 agentLocal =
            arenaRoot.InverseTransformPoint(body.position);
        Vector3 goalLocal =
            arenaRoot.InverseTransformPoint(goalTransform.position);
        Vector3 toGoal = goalLocal - agentLocal;
        Vector3 localVelocity =
            arenaRoot.InverseTransformDirection(ReadVelocity());

        float maxDelta = 2f * spawnHalfExtent;

        // (1,2): độ lệch Goal so với Agent, trong local X/Z.
        sensor.AddObservation(Mathf.Clamp(
            toGoal.x / maxDelta, -1f, 1f));
        sensor.AddObservation(Mathf.Clamp(
            toGoal.z / maxDelta, -1f, 1f));

        // (3,4): vận tốc ngang, chuẩn hóa theo moveSpeed.
        sensor.AddObservation(Mathf.Clamp(
            localVelocity.x / moveSpeed, -1f, 1f));
        sensor.AddObservation(Mathf.Clamp(
            localVelocity.z / moveSpeed, -1f, 1f));

        // (5,6): vị trí trong sân, giúp biết gần biên.
        sensor.AddObservation(Mathf.Clamp(
            agentLocal.x / spawnHalfExtent, -1f, 1f));
        sensor.AddObservation(Mathf.Clamp(
            agentLocal.z / spawnHalfExtent, -1f, 1f));
    }

    // 2 continuous actions, mỗi thành phần trong [-1,1].
    public override void OnActionReceived(ActionBuffers actionBuffers)
    {
        if (!episodeActive)
            return;

        float x = Mathf.Clamp(
            actionBuffers.ContinuousActions[0], -1f, 1f);
        float z = Mathf.Clamp(
            actionBuffers.ContinuousActions[1], -1f, 1f);

        Vector3 localInput = Vector3.ClampMagnitude(
            new Vector3(x, 0f, z), 1f);
        Vector3 worldInput =
            arenaRoot.TransformDirection(localInput);

        Vector3 oldVelocity = ReadVelocity();
        WriteVelocity(new Vector3(
            worldInput.x * moveSpeed,
            oldVelocity.y,
            worldInput.z * moveSpeed));

        // Với Decision Period = 1, phạt nhỏ mỗi action step.
        AddReward(-stepPenalty);
    }

    private void FixedUpdate()
    {
        if (!episodeActive)
            return;

        Vector3 localPosition =
            arenaRoot.InverseTransformPoint(body.position);

        bool outside = Mathf.Abs(localPosition.x) > exitHalfExtent ||
                       Mathf.Abs(localPosition.z) > exitHalfExtent ||
                       localPosition.y < -1.5f;

        if (outside)
        {
            episodeActive = false;
            AddReward(-1f);
            EndEpisode();
        }
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!episodeActive || other != goalTrigger)
            return;

        episodeActive = false;
        AddReward(1f);
        EndEpisode();
    }

    // Dùng trong Behavior Type = Heuristic Only nếu Input cũ bật.
    public override void Heuristic(in ActionBuffers actionsOut)
    {
        var actions = actionsOut.ContinuousActions;
        actions[0] = 0f;
        actions[1] = 0f;

#if ENABLE_LEGACY_INPUT_MANAGER
        if (Input.GetKey(KeyCode.A)) actions[0] -= 1f;
        if (Input.GetKey(KeyCode.D)) actions[0] += 1f;
        if (Input.GetKey(KeyCode.S)) actions[1] -= 1f;
        if (Input.GetKey(KeyCode.W)) actions[1] += 1f;
#endif
    }

    private Vector2 PickLocalPoint()
    {
        return new Vector2(
            Random.Range(-spawnHalfExtent, spawnHalfExtent),
            Random.Range(-spawnHalfExtent, spawnHalfExtent));
    }

    private Vector3 ToWorld(Vector2 xz, float y)
    {
        return arenaRoot.TransformPoint(
            new Vector3(xz.x, y, xz.y));
    }

    private Vector3 ReadVelocity()
    {
#if UNITY_6000_0_OR_NEWER
        return body.linearVelocity;
#else
        return body.velocity;
#endif
    }

    private void WriteVelocity(Vector3 value)
    {
#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = value;
#else
        body.velocity = value;
#endif
    }
}
```

### Các quyết định kỹ thuật trong ví dụ

- **Reset bằng `body.position`**, không dùng `transform.Translate` để bù vị trí cũ. Đây là dịch chuyển đầu episode, **không phải cách điều khiển Rigidbody mỗi frame**.
- **Xóa cả `linearVelocity/velocity` và `angularVelocity`**. Nếu chỉ đổi Transform, chuyển động từ cú chạm đích cuối lượt trước vẫn tồn tại.
- **Hai vị trí tạo theo cùng `arenaRoot`** và có khoảng cách tối thiểu. Hệ này hoạt động khi copy Arena prefab đến tọa độ khác, miễn root không nghiêng và scale = (1,1,1).
- `OnValidate` giới hạn `minSpawnSeparation` để các góc fallback luôn cách nhau đủ xa; khi có obstacles, cần thêm phép kiểm tra vị trí hợp lệ chứ không chỉ khoảng cách.
- **`Goal Collider` được so bằng reference**, không dựa vào tên GameObject hoặc tag có thể trùng khi nhân bản sân.
- Cờ `episodeActive` giúp tránh nhận thêm trigger/reward cùng episode sau lúc hoàn thành; **không dùng cờ để thay thế `EndEpisode()`**.
- Mã dùng `Rigidbody.velocity` trước Unity 6 và `Rigidbody.linearVelocity` trên Unity 6 theo compile symbol; **kiểm tra API của Editor project thực** nếu backend/version khác.
- `OnActionReceived` đặt vận tốc ngang trực tiếp để lab dễ hiểu, nhưng vẫn giữ trục Y cho gravity/va chạm sàn. Nếu game thật dùng mô phỏng gia tốc, lực hoặc animation root motion, cần thiết kế action khác và test vật lý riêng.
- `Heuristic` đọc bàn phím chỉ khi dự án bật **Legacy Input Manager**. Nếu chỉ dùng **Input System mới**, viết Heuristic adapter dựa Input Actions; fallback này trả action 0 chứ **không có điều khiển WASD**.

### Những trường hợp cần chỉnh thêm

Ví dụ giả định **sàn không có obstacle tại spawn**, và Agent là khối có collider phù hợp độ cao 0,45. Nếu thêm tường ở bên trong sân, hãy chọn spawn từ vùng đi được bằng raycast/overlap query. Nếu thay Goal bằng prefab có nhiều child colliders, giữ reference đến **trigger collider thực** được `OnTriggerEnter` gửi lại.

Nếu bạn cần quan sát vị trí sau reset và lập tức dùng `Physics.OverlapSphere` cùng frame, có thể phải đồng bộ transform/physics state tùy cách thay đổi Transform và setting; **không gọi `Physics.SyncTransforms` cho mọi Agent ở mọi FixedUpdate** vì chi phí có thể đáng kể trong huấn luyện song song.

## 6. Nối Inspector đúng để Agent thực sự có thể học

Sau khi thêm `FindGoalAgent` vào GameObject Agent, gắn ba reference:

| Field | Kéo thả đối tượng nào? | Lỗi nếu gắn sai |
| --- | --- | --- |
| `Arena Root` | GameObject `Arena_01` chứa Floor/Agent/Goal. | Spawn ở gốc thế giới hoặc theo root khác, môi trường copy lệch. |
| `Goal Transform` | Transform của Sphere Goal thuộc **cùng arena**. | Agent theo đuổi Goal ở sân khác hoặc NullReferenceException. |
| `Goal Trigger` | **SphereCollider Is Trigger** của đúng Sphere Goal. | Agent đi vào đích nhưng `OnTriggerEnter` không nhận `other == goalTrigger`. |
| `Spawn Half Extent` | **4** trong lab. | Spawn sát tường, ngoài sàn hoặc không đủ khoảng trống. |
| `Min Spawn Separation` | **2** trong lab. | Một số episode bắt đầu ngay tại đích, làm reward trở nên quá dễ. |
| `Agent Center Y / Goal Center Y` | **0,45 / 0,45** khi collider có kích thước như mục 2. | Chìm xuống sàn, lơ lửng hoặc không chạm Trigger đúng. |
| `Exit Half Extent` | **5,5**. | Agent ra sân mà không bị phạt hoặc bị phạt quá sớm. |
| `Move Speed` | **3,5** world units/giây theo điều khiển velocity lab. | Di chuyển quá nhanh làm physics/step khó quan sát. |
| `Step Penalty` | **0,001**. | Học đi vòng/không tìm đích nếu reward không cân đối. |

### Checklist vật lý

- Agent **BoxCollider không Is Trigger**, **Rigidbody không Is Kinematic**, gravity bật.
- Goal **SphereCollider Is Trigger = true**. Cần ít nhất một Collider/Rigidbody phù hợp trong cặp trigger; ở bài này Agent có Rigidbody nên đủ cho trigger 3D thông thường.
- Floor có Collider, nằm đúng **y=0** ở bề mặt trên. Không vô tình đặt Goal dưới Floor.
- Không dùng `Rigidbody2D`, `Collider2D` và `OnTriggerEnter2D` với code 3D này.
- **Project Settings → Physics → Layer Collision Matrix** không được tắt tương tác giữa layer Agent và Goal. Kiểm tra tùy chọn trigger query khi thêm các physics queries kiểm tra spawn.
- Không gắn một script PlayerController khác cũng ghi `body.velocity/linearVelocity` trong FixedUpdate; hai chủ sở hữu vận động sẽ gây hành vi không ổn định.
- Nếu Agent cứ rơi hoặc trượt lạ, kiểm tra kích thước collider, Rigidbody constraints, Physics Material, Floor scale/rotation và thời điểm `OnEpisodeBegin` được gọi.

### Cách kiểm tra reset lần đầu

1. Nhấn Play, mở Inspector Agent và Goal.
2. Để Agent chạy ở **Heuristic Only** và WASD nếu dự án bật Legacy Input Manager (hoặc điều khiển Input System đã tích hợp).
3. Chạm Goal rồi nhìn vị trí hai đối tượng: phải **đổi vị trí trong cùng arena**.
4. Ở khung đầu lượt mới, vận tốc ngang và vận tốc góc phải về gần 0; không có động lượng còn sót.
5. Nếu không chạm đích, chờ hết `Max Step` rồi xác nhận bắt đầu lượt mới. Không cần tự viết timer reset trong `Update`.
6. Nếu xảy ra nhiều episode liên tiếp mà Agent/Goal dần lệch khỏi sân, kiểm tra **local vs world coordinates**, parent Transform và giới hạn spawn.

## 7. Quan sát vector: sáu giá trị theo cùng một thứ tự

Vì policy cần biết hướng đi, tốc độ hiện tại và biên sân, `CollectObservations` ghi **6 số float** ở mỗi lần decision:

| Thứ tự | Giá trị trong code | Dải mong muốn | Mục đích |
| --- | --- | --- | --- |
| 1 | `toGoal.x / (2 × spawnHalfExtent)` | [−1,1] sau clamp. | Đích nằm bên trái/phải bao xa. |
| 2 | `toGoal.z / (2 × spawnHalfExtent)` | [−1,1] sau clamp. | Đích nằm phía trước/sau bao xa. |
| 3 | `localVelocity.x / moveSpeed` | [−1,1] sau clamp. | Agent đang di chuyển theo X như thế nào. |
| 4 | `localVelocity.z / moveSpeed` | [−1,1] sau clamp. | Agent đang di chuyển theo Z như thế nào. |
| 5 | `agentLocal.x / spawnHalfExtent` | [−1,1] sau clamp. | Agent có gần biên X không. |
| 6 | `agentLocal.z / spawnHalfExtent` | [−1,1] sau clamp. | Agent có gần biên Z không. |

**Không đổi thứ tự hoặc số lượng quan sát giữa các episode.** Nếu Inspector `Vector Observation → Space Size` đặt 8 nhưng code chỉ gửi 6, ML-Agents có thể log cảnh báo hoặc bổ sung padding tùy phiên bản; policy sẽ có đầu vào không như thiết kế. Trong bài, đặt **Space Size = 6**, **Stacked Vectors = 1**, và không thêm cảm biến Ray Perception/Camera cho baseline.

### Vì sao dùng arena-local thay world position?

Giả sử có hai arena cách nhau 25 world units trên trục X. Nếu quan sát trực tiếp `goal.position.x`, Agent sân hai luôn thấy giá trị lớn khác hẳn sân một dù nhiệm vụ tương đương. Dùng `arenaRoot.InverseTransformPoint` biến vị trí về hệ local và **giữ cùng miền quan sát**. `TransformDirection/InverseTransformDirection` biến đổi hướng và vận tốc trong không gian của arena.

Trong ví dụ, root có **scale (1,1,1)** và không nghiêng. Nếu root bị scale không đều hoặc nghiêng, khoảng cách chuẩn hóa và thao tác giữ trục Y khi di chuyển không còn tương ứng mặt phẳng sân; cần thiết kế lại phép biến đổi/physics. Hãy thống nhất scale/hướng của prefab thay vì dùng scaling tùy tiện để nhân bản môi trường.

### Quan sát không phải nhãn kết quả

Policy **không nhận đáp án “đi đúng hướng” từ script**; nó chỉ nhận thông tin về trạng thái. Tuy nhiên `toGoal` đã cho vị trí mục tiêu tương đối, nên nhiệm vụ này dễ hơn dùng camera và raycasts. Đây là lựa chọn có chủ đích để **kiểm thử vòng đời episode trước**, sau đó mới tăng độ khó bằng chướng ngại vật, partial observability hoặc visual observations.

**Đừng dùng observations vô hạn hoặc NaN:** code clamp các thành phần đã chuẩn hóa, đồng thời `OnValidate` giữ extent/speed dương. Với custom observations bổ sung, kiểm tra sensor/normalization trong Player, không để tốc độ, quãng đường hoặc điểm thưởng tăng vô hạn.

## 8. Action, phần thưởng và giới hạn episode

Code nhận **hai continuous actions** trong [−1,1] tương ứng **trục X/Z local**. `Vector3.ClampMagnitude` giữ tốc độ đi chéo không vượt quá tốc độ đi thẳng. Script đặt **vận tốc ngang** mỗi lần `OnActionReceived`; đây là baseline điều khiển arcade, không phải mô hình gia tốc chính xác cho mọi loại nhân vật.

| Sự kiện | Reward trong lab | Lý do |
| --- | --- | --- |
| **Mỗi action step** | `AddReward(−0,001)`. | Khuyến khích hoàn thành nhanh, tránh đi vòng. |
| **Chạm Goal** | `AddReward(+1)` rồi `EndEpisode()`. | Nhiệm vụ thành công. |
| **Ra khỏi biên / rơi** | `AddReward(−1)` rồi `EndEpisode()`. | Hành vi không hợp lệ. |
| **Hết Max Step** | Framework kết thúc, **không thêm reward riêng** trong mẫu. | Ngăn episode vô hạn; đã có step penalty. |

Giả sử `Decision Period = 1` và `Max Step = 500`, nếu Agent đi đủ 500 action steps mà không kết thúc thì phần phạt thời gian xấp xỉ:

\[
R_{\mathrm{step}} = 500 \times (-0{,}001) = -0{,}5.
\]

Nếu `Time.fixedDeltaTime = 0,02 s` và một Academy step tương ứng một bước physics thông thường, 500 bước tương đương **khoảng 10 giây thời gian mô phỏng**, **không phải 10 giây đồng hồ thực** khi môi trường được tăng tốc huấn luyện.

**Cảnh báo quan trọng:** nếu đổi `Decision Period` hoặc tùy chọn **Take Actions Between Decisions**, số lần `OnActionReceived` được gọi có thể khác số physics steps. Khi đó **reward phạt mỗi action không còn tương ứng “mỗi FixedUpdate”** như baseline; phải định nghĩa lại reward/thời gian và kiểm thử. Đừng đổi Decision Period để tăng hiệu năng mà không đo lại episode statistics.

### Khi nào cần thưởng tiến bộ theo khoảng cách?

Nếu random start quá xa và Agent hiếm khi chạm đích, chỉ có terminal reward **+1** tạo tín hiệu học thưa. Có thể bổ sung **progress reward nhỏ** dựa trên **giảm khoảng cách đến Goal** giữa hai bước:

\[
r_t = \alpha \,(d_{t-1}-d_t),
\]

với `α` nhỏ, giới hạn biên độ, và **`previousDistance` phải được đặt lại từ vị trí mới trong `OnEpisodeBegin`**. Nếu quên reset, Agent có thể nhận reward khổng lồ chỉ vì mục tiêu teleport sau episode; nếu thưởng sai dấu hoặc thưởng đơn thuần cho việc di chuyển, nó có thể học đi lòng vòng thay vì tới Goal. **Bài code giữ sparse terminal reward + step penalty trước** để dễ quan sát đúng/sai.

### Tránh reward hacking

- Không cho success chỉ vì Agent ở gần Goal **trước khi physics trigger xác nhận** nếu thiết kế muốn kiểm tra chạm.
- Không phát thưởng nhiều lần từ nhiều Collider hoặc callback trùng.
- Không đặt target mới trước khi EndEpisode mà vẫn giữ tích lũy previousDistance cũ.
- Không tạo “đích phụ” có Collider dùng chung tag và để `OnTriggerEnter` trả thưởng nhầm.
- Không thưởng cho việc di chuyển liên tục nếu nhiệm vụ là **tới Goal sớm nhất**.

## 9. Behavior Parameters, Decision Requester và Max Step

Gắn component **Behavior Parameters** và **Decision Requester** vào GameObject có `FindGoalAgent`. Trong một project ML-Agents thông thường, các mục trong Inspector cần khớp:

| Tùy chọn | Giá trị baseline | Cần khớp với |
| --- | --- | --- |
| **Behavior Name** | `FindGoal`. | Key trong YAML huấn luyện Python. |
| **Behavior Type** | `Default` khi training. | Cho phép kết nối trainer; khi test tay dùng `Heuristic Only`. |
| **Vector Observation → Space Size** | **6**. | Sáu lần `sensor.AddObservation(float)`. |
| **Vector Observation → Stacked Vectors** | **1**. | Chưa học từ lịch sử nhiều bước. |
| **Actions → Continuous Actions** | **2**. | `ContinuousActions[0]` và `[1]`. |
| **Actions → Discrete Branches** | **0**. | Code không đọc discrete actions. |
| **Decision Requester → Decision Period** | **1**. | Nhận action mới mỗi Academy step trong lab. |
| **Take Actions Between Decisions** | Không làm thay đổi case Period=1. | Nếu tăng Period, phải xem lại logic di chuyển/reward. |
| **Agent → Max Step** | **500**. | Episode tự kết thúc khi không tìm được Goal. |
| **Model** | **Không cần gắn model trong lúc kết nối Python trainer**. | Khi inference, gắn model đã xuất ra và chọn kiểu phù hợp. |

Nếu Behavior Name trong Inspector là `FindGoalAgent` nhưng trainer YAML dùng `FindGoal`, trainer có thể không điều khiển đúng behavior. Nếu đổi tên behavior sau khi có model, cũng cần xem cách runtime chọn model/behavior và đảm bảo đúng action/observation specs.

### Heuristic để kiểm tra physics trước training

Đặt **Behavior Type = Heuristic Only** và dùng WASD qua code `Heuristic` của bài **nếu Legacy Input Manager bật**. Mục tiêu là chứng minh:

1. W/S/A/D di chuyển ngang đúng hướng.
2. Đi chéo không nhanh hơn quá mức do normalize vector.
3. Đi vào Goal trigger tạo reward và episode mới.
4. Ra khỏi biên kích hoạt thất bại/reset.
5. Mỗi lượt mới có spawn khác nhau, không tiếp tục trôi do vận tốc cũ.

**Nếu project chỉ bật Input System mới**, đoạn Heuristic demo trả action 0. Hãy gắn Input Actions hoặc viết adapter `UnityEngine.InputSystem.Keyboard.current` đúng package version cho chế độ chơi thử; **không kết luận Agent không học được chỉ vì phím không hoạt động ở Heuristic**.

## 10. Chạy huấn luyện baseline và kiểm tra inference

Quy trình chuẩn gồm **Unity package ML-Agents runtime** cùng **Python trainers `mlagents-learn`**. Các package Unity/Python trainer phải **tương thích**, và có thể yêu cầu phiên bản Python, PyTorch, Unity Editor nhất định. Không tùy tiện cập nhật Python trainer mới nhất khi project đang khóa một Unity package cũ.

### YAML trainer tối giản để bắt đầu

Ví dụ **`configs/find_goal.yaml`** là cấu hình minh họa kiểu PPO thường gặp. Các giá trị chỉ phục vụ baseline, cần kiểm tra schema đúng với phiên bản trainer bạn cài và điều chỉnh khi có kết quả đo:

```yaml
behaviors:
  FindGoal:
    trainer_type: ppo
    hyperparameters:
      batch_size: 64
      buffer_size: 2048
      learning_rate: 0.0003
      beta: 0.005
      epsilon: 0.2
      lambd: 0.95
      num_epoch: 3
    network_settings:
      normalize: false
      hidden_units: 128
      num_layers: 2
    reward_signals:
      extrinsic:
        gamma: 0.99
        strength: 1.0
    max_steps: 200000
    time_horizon: 64
    summary_freq: 10000
```

**Phân biệt hai tên dễ nhầm:** `Max Step = 500` trong Inspector giới hạn **mỗi episode**, còn `max_steps: 200000` trong trainer YAML là ngân sách **bước huấn luyện tổng** theo cách trainer định nghĩa (thường tích lũy trên các Agent). Chúng không phải cùng đơn vị điều khiển vòng đời.

### Trình tự chạy

1. Kiểm tra Python environment có ML-Agents trainer và dependencies tương thích, Unity Editor mở scene `FindGoalTraining`.
2. Đặt Behavior Type **Default**, Behavior Name **FindGoal**, Vector Observation = 6, Continuous Actions = 2, Decision Period = 1.
3. Chạy trainer từ terminal môi trường đã cài: `mlagents-learn configs/find_goal.yaml --run-id=FindGoal_Baseline_01`.

4. Khi trainer sẵn sàng chờ Unity environment, **nhấn Play trong Editor**. Với bản huấn luyện qua executable Player, cách dùng `--env`, build path/headless và graphics support phụ thuộc platform/trainer version; làm theo tài liệu phiên bản đang dùng.
5. Quan sát số episode, **cumulative reward**, episode length và success rate (tự ghi nếu trainer không xuất sẵn metric này). Xem agent có thật sự di chuyển tới Goal hay bị kẹt/sai trigger.
6. Khi huấn luyện hoàn tất, tìm model xuất ra (thường định dạng **ONNX** ở các phiên bản ML-Agents hiện đại) tại thư mục kết quả run; **không giả định tên hoặc vị trí tuyệt đối của file nếu chưa kiểm tra output thực**.
7. Gắn model đúng behavior vào Behavior Parameters, chọn **Inference Only** khi cần đánh giá riêng, rồi chạy các episode **không tiếp tục training**.

Không lấy kết quả sau một lần Play ngắn làm bằng chứng mô hình đã hội tụ. Cần nhiều lượt đánh giá, cả spawn chưa thấy trong quá trình huấn luyện, kiểm tra metric và giới hạn phần cứng. **Bài học này không yêu cầu thực thi trainer** khi chỉ viết tài liệu; những lệnh ở trên là hướng dẫn thực hành, không phải kết quả chạy thực tế.

### Tách training và evaluation

- **Training:** cho phép ngẫu nhiên hóa điểm spawn và thu rewards để tối ưu policy.
- **Evaluation:** dùng một tập seed/điểm bắt đầu **được cố định và không trùng tùy tiện với training**, chỉ chạy inference, thống kê success rate và thời gian tới Goal.
- **Heuristic:** dùng để test collider, input, scene và reward flow trước khi huấn luyện; không dùng thành tích của người bấm phím làm performance của model.
- **Baseline không học:** policy action = 0 hoặc action ngẫu nhiên giúp so sánh xem mô hình có cải thiện thực sự không.

**Nếu mô hình rất giỏi ở một spawn cố định nhưng thất bại khi Goal đổi góc**, đó là dấu hiệu học thuộc đường đi hoặc quan sát chưa đủ/tập spawn lệch, không phải lý do bỏ `OnEpisodeBegin`.

## 11. PlayMode smoke test: reset 100 episode không lỗi

Reset tốt phải được kiểm chứng như **một hợp đồng kỹ thuật** thay vì nhìn bằng mắt. Một kiểm thử nên tạo Agent trong scene thật, mô phỏng vận tốc cũ và gọi `OnEpisodeBegin()` nhiều lần, sau mỗi lần xác nhận:

- Agent/Goal nằm trong vùng spawn local.
- Khoảng cách X/Z đủ `MinimumSpawnSeparation`.
- Rigidbody linear/angular velocity **về 0**, kể cả khi trước đó Agent đang di chuyển.
- Không có exception, NullReference hoặc Collider bị gán nhầm.

Tạo **`FindGoalResetPlayModeTests.cs`** trong **PlayMode test assembly** có tham chiếu đến runtime assembly chứa `FindGoalAgent`. Scene `FindGoalTraining` phải được thêm vào Build Settings/Build Profiles cho ca test này. Mẫu sau chạy khi test runner hỗ trợ API tương ứng:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class FindGoalResetPlayModeTests
{
    [UnityTest]
    public IEnumerator OnEpisodeBeginResetsAndSeparatesSpawns()
    {
        SceneManager.LoadScene("FindGoalTraining");
        yield return null; // Đợi scene/Agent Initialize.

        var agent = Object.FindObjectOfType<FindGoalAgent>();
        Assert.IsNotNull(agent, "Training scene must contain Agent.");

        Rigidbody rb = agent.GetComponent<Rigidbody>();
        Assert.IsNotNull(rb);

        for (int i = 0; i < 100; i++)
        {
            // Cố tình tạo vận tốc cũ trước khi reset.
#if UNITY_6000_0_OR_NEWER
            rb.linearVelocity = new Vector3(2f, 0f, -3f);
#else
            rb.velocity = new Vector3(2f, 0f, -3f);
#endif
            rb.angularVelocity = new Vector3(0f, 2f, 0f);

            agent.OnEpisodeBegin();

            Vector3 a = agent.AgentArenaPosition;
            Vector3 g = agent.GoalArenaPosition;
            float bound = agent.SpawnHalfExtent + 0.0001f;

            Assert.LessOrEqual(Mathf.Abs(a.x), bound);
            Assert.LessOrEqual(Mathf.Abs(a.z), bound);
            Assert.LessOrEqual(Mathf.Abs(g.x), bound);
            Assert.LessOrEqual(Mathf.Abs(g.z), bound);

            float separation = Vector2.Distance(
                new Vector2(a.x, a.z),
                new Vector2(g.x, g.z));

            Assert.GreaterOrEqual(
                separation,
                agent.MinimumSpawnSeparation - 0.0001f);

            Assert.Less(
                agent.CurrentLinearVelocity.sqrMagnitude,
                0.000001f);
            Assert.Less(
                agent.CurrentAngularVelocity.sqrMagnitude,
                0.000001f);
        }
    }
}
```

**Lưu ý về API tìm đối tượng:** `FindObjectOfType` có thể bị đánh dấu obsolete ở Unity mới; nếu project hỗ trợ, dùng `FindFirstObjectByType<FindGoalAgent>()` hoặc inject reference test bằng phương thức phù hợp. Mẫu dành cho **một Arena trong scene**; khi có nhiều Arena, cần chọn Agent theo ID/root cụ thể, không dựa “Agent đầu tiên” để test nhầm sân.

**Vì sao test không `yield return new WaitForFixedUpdate()` sau mỗi reset?** Mục tiêu ở đây là **kiểm tra trạng thái ngay sau khi hàm reset trả về**, trước khi một physics tick hoặc policy action mới lại làm thay đổi vận tốc. Các test bổ sung về va chạm/trigger phải cho Physics chạy qua `WaitForFixedUpdate` hoặc step mô phỏng phù hợp; hai loại test kiểm tra **hai hợp đồng khác nhau**.

### Test gì nữa ngoài 100 lần đặt vị trí?

| Nhóm | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| **Trigger** | Heuristic đưa Agent vào đúng Goal trigger. | +1, EndEpisode một lần, chuyển sang spawn mới. |
| **Timeout** | Heuristic action 0 trong 500 steps. | Tự reset theo Max Step, không treo episode. |
| **Biên sân** | Điều khiển Agent vượt `exitHalfExtent` hoặc rơi. | Reward −1 và reset, không nằm ngoài sân lượt sau. |
| **Reset đang chuyển động** | Cho Agent chạy rồi gọi reset test. | Velocity và angularVelocity về 0. |
| **Prefab reference** | Nhân bản Arena ở vị trí khác. | Mỗi Agent chỉ tương tác với Goal cùng arena. |
| **Observation contract** | Kiểm tra sensor/Behavior Parameters trong runtime. | 6 floats; không có NaN/Inf, không warning mismatch. |
| **Training action** | Trainer kết nối và gửi 2 continuous actions. | Không index error, Agent di chuyển đúng local X/Z. |
| **Inference** | Dùng model đã train rồi thay Goal nhiều vị trí. | Tỷ lệ tìm đích đo được; không chỉ một ca thắng. |

Test code trên **không chạy trainer Python và không chứng minh policy đã học được**. Nó chặn lỗi kỹ thuật của môi trường trước khi mất hàng giờ huấn luyện một bản lỗi.

## 12. Nhiều sân song song và ngẫu nhiên hóa hợp lệ

Sau khi baseline một sân chạy ổn, việc nhân bản arena giúp thu thêm kinh nghiệm huấn luyện. Nhưng chỉ đúng khi các bản sao **độc lập về physics state, Goal reference, reward và reset**.

### Ví dụ nhân bản 8 arena

| Arena | Tâm world-space X (ví dụ) | Goal reference | Behavior Name |
| --- | ---: | --- | --- |
| `Arena_01` | 0 | `Arena_01/Goal` | `FindGoal` |
| `Arena_02` | 25 | `Arena_02/Goal` | `FindGoal` |
| `Arena_03` | 50 | `Arena_03/Goal` | `FindGoal` |
| `Arena_04` | 75 | `Arena_04/Goal` | `FindGoal` |
| `Arena_05` | 100 | `Arena_05/Goal` | `FindGoal` |
| `Arena_06` | 125 | `Arena_06/Goal` | `FindGoal` |
| `Arena_07` | 150 | `Arena_07/Goal` | `FindGoal` |
| `Arena_08` | 175 | `Arena_08/Goal` | `FindGoal` |

Những tâm trên cách nhau 25 units, lớn hơn bề ngang sân 12 units, nên các môi trường mẫu không chạm nhau. **Đây là quy ước tạo prefab, không phải bắt buộc phải có đúng 8 Agent**. Có thể đổi vị trí/đếm dựa ngân sách CPU/physics.

### Quy tắc cô lập

1. Các Arena prefab cần có **Transform root scale 1** và tương quan Agent–Goal không đổi về cấu trúc, nhưng vị trí world-space có thể khác.
2. Không dùng `static Transform currentGoal`, global `GameObject.FindWithTag("Goal")` hoặc một SceneManager duy nhất để lưu Goal cho toàn bộ Agent.
3. Mỗi Arena tự quản lý `OnEpisodeBegin`, vận tốc và trạng thái thưởng riêng; không reset cả 8 Goal khi **một** Agent kết thúc, trừ khi bài toán multi-agent thật sự yêu cầu điều đó.
4. Nếu có obstacles ngẫu nhiên, randomize trước khi kiểm tra spawn, **đảm bảo agent/goal không nằm trong collider** và luôn có đường đi khả thi.
5. Không để một số Arena có floor collider ở layer bị loại khỏi physics khi các Arena khác không có; nếu dùng local PhysicsScene, phải có một kiến trúc mô phỏng riêng.
6. Tránh randomize toàn bộ camera/lighting/material ở mỗi episode khi bài toán chỉ cần học điều khiển vector; chúng tăng chi phí nhưng không thêm thông tin hữu ích cho policy hiện tại.
7. Với curriculum, giữ các mức độ khó có định nghĩa: ban đầu spawn gần/ít obstacle, sau đó tăng khoảng cách/số chướng ngại. Khi thay phân phối spawn, **ghi thông số** để kết quả có thể so sánh.

### Vì sao dùng tên Behavior giống nhau?

Các Agent có **observation/action spec giống nhau** có thể chia sẻ một behavior/policy trong ML-Agents. Khi cùng `Behavior Name = FindGoal`, trainer có thể thu trải nghiệm từ nhiều bản Arena cho một policy. Nếu một Arena thêm observation thứ 7 hoặc một action thứ 3 nhưng vẫn dùng Behavior Name cũ, đó là **mismatch contract**; hãy thống nhất spec hoặc tách behavior có tên riêng.

**Đừng nhầm số arena với số lần quyết định mỗi giây:** 8 Agent đều bước physics có thể tăng workload, không có nghĩa training wall-clock nhanh gấp 8. Đo `Academy step throughput`, CPU Main Thread/Physics, memory, GC và độ trễ training bridge trước khi nâng lên hàng trăm Arena.

## 13. Đánh giá mô hình và độ tái lập của thí nghiệm

Đã biết reset chính xác, bước tiếp theo là chứng minh Agent **học nhiệm vụ** thay vì khai thác lỗi spawn/reward:

| Chỉ số | Công thức/ý nghĩa | Cần đọc cùng |
| --- | --- | --- |
| **Success rate** | `episodes chạm Goal / tổng episodes đánh giá`. | Tập spawn, min separation, Max Step, version model. |
| **Boundary failure rate** | `episodes ra ngoài / tổng episodes`. | Có/không có walls, exitHalfExtent. |
| **Timeout rate** | `episodes hết Max Step / tổng episodes`. | Quy định thời gian, Decision Period. |
| **Steps to Goal** | Số bước tới thành công; có thể xem median/p95. | Chỉ tính episodes thành công hoặc báo rõ cách xử lý timeout. |
| **Cumulative reward** | Tổng reward theo episode. | Reward scale, thay đổi difficulty và thời lượng. |
| **Spawn distance distribution** | Min/mean/max khoảng cách ban đầu. | Đảm bảo training/evaluation phân phối hợp lệ. |
| **Training throughput** | Academy steps/giây đồng hồ và số Agent. | CPU/GPU/trainer, `timeScale` và physics settings. |
| **Runtime Player FPS/GC** | Frame pacing, allocation, memory khi inference. | Thiết bị đích, model size, số Agent và physics. |

**Ví dụ giả định:** đánh giá **100 episodes** với 76 lần đến Goal, 12 lần ra khỏi biên, 12 lần timeout. Khi đó:

\[
\text{Success rate} = \frac{76}{100}\times100\% = 76\%,
\]

còn boundary failure rate và timeout rate đều **12%**. Đây là **dữ liệu luyện cách đọc kết quả**, không phải benchmark đã chạy. Ba nhóm là **các kết thúc loại trừ nhau** trong ví dụ, tổng đúng 100 episodes; không cộng chồng một episode thất bại và timeout.

### Những thay đổi khiến hai run không thể so trực tiếp

- Thay `spawnHalfExtent` hoặc `minSpawnSeparation` mà không giữ tập evaluation cố định.
- Thay floor size, chướng ngại, physics material hoặc `Fixed Timestep`.
- Đổi `Decision Period` nhưng giữ nguyên step penalty, gây reward/time mapping khác.
- Đổi số/vector thứ tự observations, action spec hoặc tên behavior rồi dùng lại model cũ.
- Dùng cùng seed toàn cục nhưng khác số Arena, khiến thứ tự random calls đổi và nhiệm vụ khác.
- Thay ML-Agents Unity/Python package, PPO hyperparameters, model architecture hoặc Unity/IL2CPP backend giữa hai run.

**Ghi nhận cần tối thiểu:** Unity version, ML-Agents Unity/Python versions, cấu hình trainer, behavior name/spec, arena prefab/scene revision, random seed, số Arena, `Max Step`, `Time.fixedDeltaTime`, số episodes evaluation, model artifact và commit. Nếu một kết quả chỉ có ảnh GIF Agent tới Goal một lần mà không có các dữ kiện này, chưa đủ để kết luận huấn luyện hiệu quả.

### Profile ngay trên môi trường học

Training nhanh cần giữ chi phí scene thấp:

- Không tạo/destroy hàng trăm GameObject mỗi episode; **tái sử dụng** Agent/Goal như `OnEpisodeBegin` mẫu.
- Không gọi Debug.Log mỗi action/FixedUpdate trong hàng nghìn Agent; logging gây I/O và spike.
- Chỉ chạy sensors cần thiết cho nhiệm vụ; sáu vector floats rẻ hơn camera vision nhưng độ khó quan sát cũng khác.
- Không bật visual effects/animations đắt nếu chúng không ảnh hưởng reward/observations; dùng **training scene riêng**.
- Đo Unity Profiler CPU Physics/GC, bước huấn luyện mỗi giây, cả **Editor và Player** khi workload lớn. Một cảnh chạy 60 FPS ở 1 Agent không dự báo 64 Agent vẫn chạy tốt.
- Nếu tăng `Time.timeScale` khi train, giữ kiểm soát `Time.fixedDeltaTime` và xem độ ổn định physics; việc chạy nhanh hơn không làm mọi lỗi va chạm biến mất.

## 14. Bài thực hành: FindGoal Arena từ một Agent đến tám Arena

**Bối cảnh:** nhóm làm một mini game Unity nơi robot phải đi tới viên năng lượng. Nhóm muốn dùng ML-Agents để học điều khiển trên sân phẳng trước khi đưa kết quả vào gameplay. Yêu cầu trước mắt **không phải xây game hoàn chỉnh**, mà là chứng minh mỗi episode có trạng thái bắt đầu hợp lệ, reward nhất quán và Agent có thể tìm Goal ở nhiều vị trí khác nhau.

### Dữ kiện cố định cho workshop

| Mục | Giá trị |
| --- | --- |
| Scene | `FindGoalTraining`, một Arena prefab có Floor, Agent, Goal. |
| Floor | Cube scale **(12,0,5,12)** theo thứ tự x,y,z; mặt trên ở y=0. |
| Agent | Box khoảng **0,9×0,9×0,9**, tâm ở y=0,45, Rigidbody 3D có gravity. |
| Goal | Sphere bán kính khoảng 0,4–0,45, `SphereCollider.isTrigger = true`, tâm y=0,45. |
| Spawn | X/Z local từ **−4 đến +4**, Agent–Goal cách ít nhất **2 m** trên mặt phẳng. |
| Failure boundary | `exitHalfExtent = 5,5` theo X/Z local; rơi khi local Y < −1,5. |
| Điều khiển | **2 continuous actions**, velocity ngang tối đa khoảng **3,5 units/s**. |
| Observations | **6 floats**, không thêm camera/ray sensors trong baseline. |
| Reward | Chạm Goal **+1**, ra biên/rơi **−1**, mỗi action step **−0,001**. |
| Decision/episode | `Decision Period = 1`, `Max Step = 500`, `Fixed Timestep = 0,02 s` trong lab. |
| Behavior | `FindGoal`, `Default` khi trainer kết nối. |
| Training baseline | PPO cấu hình ở mục 10, `max_steps=200000` là **ngân sách minh họa**. |
| Kiểm thử bắt buộc | 100 reset; trigger/timeout; 100 episodes evaluation riêng; kiểm tra Player nếu có model. |

**Tất cả số liệu là giả định lab**, không phải công thức RL tối ưu cho mọi máy. Khi dùng một Unity version khác, đổi input system hoặc arena scale, cập nhật bảng và test theo cấu hình thực.

### Phần A — dựng scene và hệ reset

1. Tạo `FindGoalTraining`; thêm Floor/Agent/Goal và camera quan sát. Đặt Floor top y=0, agent/goal center y≈0,45.
2. Gắn BoxCollider + Rigidbody lên Agent, SphereCollider trigger lên Goal. Khóa rotation X/Z để Agent không lăn nghiêng rồi mất hướng điều khiển.
3. Thêm `FindGoalAgent.cs`, gán `Arena Root`, `Goal Transform`, `Goal Trigger` đúng prefab. Đặt spawn extent=4, min separation=2, exit extent=5,5.
4. Thêm Behavior Parameters và Decision Requester; khớp `FindGoal`, 6 observations, 2 continuous actions, period=1, Max Step=500.
5. Chạy Heuristic/điều khiển thủ công thích hợp. Chạm Goal; nhìn Agent/Goal nhảy sang **hai vị trí mới**, không còn vận tốc cũ. Thử ra biên và đứng yên tới timeout.

### Phần B — kiểm chứng reset có kiểm soát

6. Chạy PlayMode test `OnEpisodeBeginResetsAndSeparatesSpawns` cho 100 lượt. Ghi có bao nhiêu lần fail vị trí, khoảng cách hoặc velocity; yêu cầu **0 lượt vi phạm** trên testcase này.
7. Trong một bản sao thử, tạm **bỏ `WriteVelocity(Vector3.zero)`** rồi cho Agent đang chạy gọi reset. Quan sát velocity còn sót và tại sao test ở bước 6 phát hiện. **Khôi phục dòng reset** trước huấn luyện.
8. Trong branch lab, tạm đặt Goal trùng Agent để quan sát thành công “miễn phí” và sai lệch reward. **Khôi phục minimum separation** rồi so số lượt thành công.
9. Thêm một obstacle ở gần mép spawn; tự xác định `OnEpisodeBegin` hiện **chưa kiểm occupancy**. Thiết kế bước nâng cấp spawn checker bằng Collider/LayerMask và số lần thử giới hạn; không chấp nhận fallback nằm trong obstacle.

### Phần C — chạy baseline training

10. Xác minh phiên bản Unity package và Python trainer tương thích; dùng YAML PPO theo mẫu và Behavior Name đúng.
11. Chạy `mlagents-learn` với một run ID riêng; nhấn Play khi trainer sẵn sàng. Theo dõi cumulative reward và số episode, không chỉnh cùng lúc reward/size trong một run đang đo.
12. Nếu reward không cải thiện, kiểm tra trigger, observation count/order, action size, `Max Step`, khoảng cách spawn, vận tốc reset và môi trường Python trước khi vội tăng số bước training.
13. Đánh giá mô hình ở **100 lượt spawn định nghĩa trước/seed riêng**; ghi success, fail, timeout, median/p95 steps-to-goal và giới hạn. So với heuristic/random baseline có cùng điều kiện.

### Phần D — nhân bản môi trường

14. Biến arena thành prefab nếu chưa làm, nhân thành 8 bản cách nhau 25 units trên trục X. Mỗi Agent gắn đúng Goal thuộc bản prefab của nó; tất cả sử dụng Behavior Name `FindGoal` và observation/action spec giống nhau.
15. Chạy lại reset smoke cho **từng** Arena theo ID/root; quan sát không có reward chéo hoặc Goal của arena khác bị reset.
16. So throughput training và hiệu năng khi có 1 so với 8 Agent, nhưng không tự nhận tốc độ tăng 8 lần. Thu CPU Physics, GC alloc và memory trên máy huấn luyện.

### Phần E — inference trên Player

17. Gắn model đã train đúng Behavior Parameters, đặt **Inference Only** và tạo Player build cho target phù hợp. Không để Heuristic của Input Manager cũ trở thành đường kiểm thử inference.
18. Chạy Player trong ít nhất một số spawn mới, kiểm tra goal success, trigger, FPS/GC, Rigidbody và không có missing model/ML-Agents runtime errors.
19. Ghi Unity version, ML-Agents versions, build target/backend, trainer run ID, model artifact ID, arena prefab version và kết quả test. Nếu chưa có GPU/device, đánh dấu **Not Tested** cho ca Player chứ không đoán PASS.

### Phiếu kết quả

| Test ID | Ca kiểm tra | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| **A01** | Scene physics setup | Agent đứng trên Floor, Goal là trigger. | Inspector/Play Mode. |
| **A02** | Observation/action spec | 6 vector floats, 2 continuous actions. | Inspector + runtime logs. |
| **A03** | Reset 100 lượt | 0 spawn chồng, không ngoài biên, velocity=0. | Unity Test Runner. |
| **A04** | Trigger success | +1 và episode tiếp theo. | Reward/debug trace không spam. |
| **A05** | Fall/exit failure | −1 và episode tiếp theo. | PlayMode/Player logs. |
| **A06** | Timeout 500 steps | Episode reset không kẹt. | Agent step counter/log. |
| **A07** | Training baseline | Không mismatch/exception, có learning curve đo được. | Trainer results. |
| **A08** | Evaluation 100 episodes | Success/failure/timeout và step statistics. | Bảng kết quả thật. |
| **A09** | 8 Arena song song | Không nhầm Goal/reference, specs đồng nhất. | Per-arena smoke tests. |
| **A10** | Inference Player | Load model, action/reward và FPS/GC đúng. | Player/device report hoặc Not Tested. |

**Tiêu chí đạt:** code reset ở `OnEpisodeBegin` đảm bảo **bất biến spawn/velocity**; behavior spec khớp 6/2, trigger và timeout kết thúc đúng; một policy có thể được train/evaluate mà không dựa vào spawn cố định; báo cáo phân biệt kết quả thật với dữ liệu minh họa. Đối với mục tiêu học nâng cao, nhóm có thể đặt **success rate ≥ 70% trên 100 episodes evaluation** làm tiêu chí nội bộ, nhưng đây **không phải bảo đảm** rằng PPO sẽ đạt sau 200.000 steps và không thay thế kiểm thử khi chuyển game/thiết bị.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Agent không di chuyển khi Play | Behavior Type/decision chưa đúng, Heuristic dùng Input System khác, không có trainer/model. | Kiểm tra Decision Requester, Behavior Type, action spec và input adapter. |
| ML-Agents báo observation mismatch | Inspector Space Size khác 6 hoặc thêm sensor không cập nhật spec. | Đếm chính xác `AddObservation`, đặt size=6, kiểm tra sensors khác. |
| `IndexOutOfRangeException` ở `ContinuousActions[1]` | Continuous Actions đang đặt 1 hoặc 0. | Đặt 2 actions, 0 discrete branches. |
| Trainer không thấy Behavior `FindGoal` | Tên behavior trong Inspector/YAML khác nhau hoặc kết nối environment sai. | Đối chiếu Behavior Name và trainer process/version. |
| Agent chạm Goal nhưng không có reward | Goal không `Is Trigger`, collider khác reference, layer collision bị tắt. | Kiểm tra SphereCollider cụ thể, Rigidbody và OnTriggerEnter. |
| Goal và Agent gần như trùng nhau sau reset | Bỏ minimum separation hoặc random range sai. | Test khoảng cách planar; bounded attempts + fallback. |
| Agent tiếp tục trượt sau khi teleport | Chỉ reset position, quên velocity/AngularVelocity. | Reset Rigidbody cả tuyến tính/góc và test ngay sau reset. |
| Agent spawn dưới sàn, rơi liên tục | Pivot/collider height sai hoặc Floor center/scale sai. | Kiểm tra center y≈0,45 cho Box 0,9 và Floor top y=0. |
| Agent rơi ra biên không kết thúc | Exit bound quá lớn, physics layer sai, script FixedUpdate không chạy. | Test local X/Z/Y và cấu hình Collider/Enable. |
| Episode không reset khi Agent đứng yên | `Max Step = 0` hoặc không có timeout logic. | Đặt Max Step=500, xác minh Academy/Agent steps chạy. |
| Agent chỉ đi một hướng cố định | Spawn/Goal không random, reward không đủ tín hiệu, observation sai. | Kiểm tra OnEpisodeBegin mỗi episode, toGoal observations, evaluation mới. |
| Episode vừa reset đã thắng | Agent/Goal overlap khi spawn hoặc trigger cũ chưa ổn định. | Minimum separation, đúng collider, reset trước physics step, cờ episodeActive. |
| Reward tăng khi Agent chạy vòng | Progress reward sai dấu/reset, thưởng movement dương vô hạn. | Kiểm tra công thức, xóa previousDistance, cap reward. |
| Nhân arena thứ hai làm Agent tìm Goal sân một | Dùng global Find/Tag/static target. | Reference Goal **cùng prefab instance** và arena-local coordinates. |
| Random spawn thường mắc trong obstacle | Chỉ kiểm khoảng cách Agent–Goal, không kiểm occupancy. | Physics.CheckBox/CheckSphere, LayerMask, sampling/fallback hợp lệ. |
| FixedUpdate dùng position world gây sai giữa các arena | Không biến đổi qua arenaRoot, scale/rotation root khác. | Dùng InverseTransformPoint/TransformPoint, root scale1 và yaw-only. |
| Agent giật/cứng mỗi bước | Có script khác ghi Rigidbody; Decision Period/Physics timing khác. | Xác định một owner vận động, thử Period1 và đo physics. |
| Policy inference không chạy sau export | Model/behavior/spec không khớp hoặc inference runtime chưa đúng. | Xác minh file model đúng, ML-Agents runtime, build logs. |
| Training nhanh trong Editor nhưng chậm ở Player | Số Arena, TimeScale, camera/physics workload, build backend khác. | So Academy steps/s, Profiler CPU/GC và settings thực. |
| Test reset PASS nhưng model không học | Reset đúng không bảo đảm reward/observations/trainer đúng. | Tách physics smoke, behavioral tests, learning curve và evaluation. |

**Cách khoanh vùng ít tốn thời gian:** trước hết dùng **Heuristic** để xác minh collider, hướng di chuyển và reset; sau đó test **6 observations / 2 actions**; tiếp theo chạy **một Agent** với trainer; cuối cùng mới nhân bản Arena và tăng độ khó. Đừng huấn luyện nhiều giờ để tìm một lỗi `Goal Trigger` chưa gắn trong Inspector.

## 16. Tự kiểm tra kiến thức và tổng kết

1. `OnEpisodeBegin` khác `Initialize` ở tần suất và trách nhiệm gì?
2. Vì sao Agent và Goal nên được đặt ở vị trí ngẫu nhiên **mỗi episode**?
3. Những thành phần nào của Rigidbody phải xóa sau khi đặt lại vị trí?
4. Vì sao vòng `while(true)` để tìm spawn có thể làm game/CI treo?
5. `arenaRoot.TransformPoint` và `InverseTransformPoint` giải quyết vấn đề gì khi nhân bản Arena?
6. Vì sao Goal có `Is Trigger` nhưng callback cần dùng `OnTriggerEnter` chứ không phải `OnCollisionEnter`?
7. Trong ví dụ, 6 observations gồm những nhóm thông tin nào?
8. Continuous Actions = 2 được ánh xạ sang chuyển động ra sao?
9. Tại sao `Max Step = 500` không đồng nghĩa `max_steps: 200000` trong YAML?
10. Với step penalty = −0,001 và 500 action steps, phần thưởng thời gian tổng là bao nhiêu?
11. Đổi Decision Period từ 1 lên 5 có thể ảnh hưởng reward/thời gian vì sao?
12. Nếu Goal bị teleport sau episode nhưng `previousDistance` còn giữ từ lượt cũ, chuyện gì có thể xảy ra?
13. PlayMode test reset 100 lần chứng minh được điều gì và **không chứng minh** được điều gì?
14. Vì sao tám Arena cùng Behavior Name phải có observation/action specs giống nhau?
15. Khi Agent success 76 trên 100 lượt, success rate là bao nhiêu?
16. Có thể đánh giá inference bằng cách nhấn WASD ở Heuristic Only rồi ghi kết quả thành model accuracy không?
17. Muốn đưa một prefab Goal với collider con vào lab, phải kiểm tra reference nào?
18. Cần ghi thông tin gì để so sánh hai lần huấn luyện công bằng?

**Gợi ý tự đối chiếu:**

1. `Initialize` setup một lần; `OnEpisodeBegin` chuẩn bị trạng thái mới **mỗi episode**.
2. Tránh ghi nhớ một đường đi cố định, tăng phủ phân phối trạng thái và kiểm chứng khả năng tổng quát.
3. **Position/rotation**, velocity tuyến tính và angular velocity; thêm timer/state phụ nếu có.
4. Sân có thể quá chật hoặc tất cả vị trí bị cấm, khiến sampling không bao giờ thành công; cần số lần thử tối đa và fallback hợp lệ.
5. Giữ logic spawn/observations theo tọa độ từng Arena, không phụ thuộc bản prefab đặt ở world X=0 hay X=100.
6. Goal là trigger; Agent có Rigidbody và collider không trigger, nên dùng callback trigger 3D và so đúng Collider reference.
7. Vector tới Goal local X/Z, vận tốc local X/Z và vị trí Agent local X/Z.
8. `[0]` là X, `[1]` là Z trong hệ local, chuyển sang world direction và áp vận tốc ngang.
9. Max Step giới hạn một episode; max_steps trong trainer định nghĩa ngân sách huấn luyện tổng.
10. \(500\times(-0{,}001)=-0{,}5\), khi đúng 500 lần gọi action ở baseline.
11. Số lần `OnActionReceived`/action lặp có thể đổi, nên time penalty theo action không còn y hệt mỗi physics step.
12. Reward tiến bộ bị tính từ hai trạng thái thuộc episode khác nhau, làm tín hiệu giả lớn/sai dấu.
13. Chứng minh reset invariants tại thời điểm gọi; **không chứng minh** model học, trigger hoạt động trên thiết bị đích hay seed phân phối tốt.
14. Trainer chung cần cùng số/thứ tự observations và action spec; khác schema phải đổi behavior hoặc chuẩn hóa.
15. **76%**, vì 76/100 × 100%.
16. **Không.** Heuristic là điều khiển của người dùng; inference phải chạy model thật, đo nhiều episode.
17. `Goal Transform` và **đúng Collider Is Trigger** có thể nằm ở child; script so `other == goalTrigger`.
18. Unity/ML-Agents versions, commit, seed, arena config, reward/action/obs spec, số Agent, trainer config, step budget và evaluation set.

**Kết luận:** bài toán tìm đích có vẻ đơn giản nhưng chất lượng huấn luyện phụ thuộc lớn vào việc **`OnEpisodeBegin` tạo lại một trạng thái đúng**. Hãy tách setup một lần khỏi reset mỗi episode, dùng tọa độ **arena-local** để spawn Agent và Goal, giữ **khoảng cách tối thiểu**, xóa **cả vận tốc tuyến tính và vận tốc góc**, rồi khớp chính xác **6 observations / 2 continuous actions** với Inspector. Chỉ khi reset, trigger, reward, Max Step và test lặp lại đều đạt, mới nên tăng số Arena và huấn luyện PPO. Thành công của bài không được suy từ một lần Agent chạm đích: cần đánh giá nhiều episode, đo kết quả thật, ghi phiên bản và kiểm tra inference trên Player phù hợp.
