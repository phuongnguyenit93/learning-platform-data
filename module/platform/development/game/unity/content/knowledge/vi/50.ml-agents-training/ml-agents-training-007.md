# Gắn mô hình đã xuất vào Behavior Parameters và thử suy luận trên sân chưa dùng để huấn luyện trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, chúng ta phát triển và phát hành game bằng Unity, tổ chức scene, GameObject, prefab, lập trình hành vi bằng C# và `MonoBehaviour`, kết hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. **Unity ML-Agents** mở rộng quy trình này bằng khả năng cho `Agent` học chính sách hành động qua tương tác với môi trường: trong quá trình huấn luyện, chương trình trainer nhận quan sát, gửi hành động và cập nhật trọng số; khi đã xuất mô hình, **Unity Player có thể thực hiện suy luận mà không cần một phiên Python trainer đang kết nối**.

Bài thuộc chương **Huấn luyện với ML-Agents**, với nhiệm vụ trực tiếp: **“Gắn mô hình đã xuất vào Behavior Parameters và thử suy luận trên sân chưa dùng để huấn luyện”**. Trọng tâm là đoạn chuyển quan trọng giữa *mô hình vừa huấn luyện xong* và *chính sách hoạt động tin cậy trên sân mới*: xác minh file mô hình, đối chiếu hợp đồng quan sát–hành động, cấu hình `Behavior Parameters`, thử `Inference Only`, xây tập kịch bản giữ lại và đo kết quả mà không làm rò rỉ dữ liệu kiểm thử vào huấn luyện.

Sau bài, bạn có thể:

1. Phân biệt **checkpoint huấn luyện**, **file ONNX đã xuất**, **model asset trong Unity** và **runtime inference**.
2. Đặt mô hình đã xuất vào đúng ô **Model** của `Behavior Parameters` và chọn chế độ **Inference Only**.
3. Kiểm tra **Behavior Name, Action Spec, Vector Observation Size, Stacked Vectors, sensors, thứ tự và cách chuẩn hóa quan sát** giống lúc huấn luyện.
4. Xây sân tập và **sân kiểm thử chưa dùng để huấn luyện** có nhiệm vụ, action space và ý nghĩa sensor nhất quán.
5. Tạo `Agent` chạy với Rigidbody và đọc 10 quan sát, trả 2 hành động liên tục.
6. Dùng một ngân hàng tình huống để tách các vị trí spawn/goal của training, validation và held-out test.
7. Ghi số lượt thành công, va chạm, timeout, số bước, reward và chi phí suy luận trên thiết bị.
8. Phân biệt **mô hình suy luận lỗi**, **môi trường/observation bị lệch** và **chính sách học tốt trên sân cũ nhưng không tổng quát hóa**.
9. Kiểm chứng bằng Editor inference, sau đó bằng **Player build release-like** trên thiết bị mục tiêu.
10. Hoàn thành một bài thực hành có số liệu, ma trận thử nghiệm và đáp án tự đối chiếu.

**Lưu ý phiên bản:** giao diện và các package xử lý ONNX/inference, tùy chọn CPU/GPU cùng tên trường Inspector có thể thay đổi giữa các bản `com.unity.ml-agents`, Unity Editor và runtime backend. Bài mô tả workflow ML-Agents thường gặp với `Behavior Parameters`, `Agent`, `ActionBuffers` và mô hình xuất từ trainer tương thích. **Không khẳng định mọi tệp ONNX bất kỳ đều dùng được**, hay API sau đây biên dịch nguyên trạng trên mọi Unity/package version. Hãy khóa và kiểm tra bộ version thực trước khi triển khai.

## 1. Bạn đang chuyển từ “học” sang “sử dụng chính sách”

Một hệ ML-Agents thường có hai đường chạy:

```mermaid
flowchart TD
    A["Unity Training Arena"] --> B["Agent: CollectObservations"]
    B --> C["Python Trainer: PPO/SAC ..."]
    C --> D["Action + training feedback"]
    D --> A
    C --> E["Trained weights / exported ONNX"]

    E --> F["Import ONNX to Unity project"]
    F --> G["Behavior Parameters: Model"]
    G --> H["Inference Only: no trainer connection"]
    H --> I["Unseen Test Arena / Player Build"]
    I --> J["Success, failures, timing, memory"]
```

- **Training:** quan sát và reward được chuyển tới trainer, chính sách còn được tối ưu. Mục tiêu là *thay đổi trọng số*.
- **Inference:** một mô hình đã được xuất và nạp; Unity dùng nó để chuyển **quan sát → hành động** trong game. Trọng số **không tự học thêm** khi chơi.
- **Evaluation:** dùng mô hình đã đóng băng để đo hiệu năng trên các tình huống đã định. Evaluation không phải “bật Train rồi xem robot có chạy” vì trainer có thể vẫn thay đổi chính sách.

### Những câu hỏi phải trả lời trước khi đánh giá

1. Đây là **đúng file mô hình** của lần train đã chọn, hay là model cũ cùng tên?
2. Unity `Behavior Parameters` có **đúng observation/action specification** của model không?
3. Có còn `Heuristic Only`, trainer đang điều khiển hoặc script nào ghi đè action không?
4. Sân mới có những vật cản/bố cục **thực sự chưa được dùng để train** không?
5. Spawn/goal có hợp lệ; đích có thể tới được; collider, layer và vật lý có nhất quán không?
6. Bạn đang đếm thành công theo **episode**, hay vô tình đếm số frame/reward?
7. Có ghi lại **model ID, arena ID, seed, platform, physics settings** để tái hiện không?

Một cảnh robot chạy đẹp trong Editor là tín hiệu hữu ích, nhưng **chưa chứng minh chính sách tổng quát hóa**.

## 2. Phân biệt trainer checkpoint, ONNX và Unity model asset

| Thành phần | Nguồn gốc | Mục đích |
| --- | --- | --- |
| **Trainer config** | Tệp YAML cấu hình PPO/SAC/... | Quy định quá trình tối ưu, lịch cập nhật, tên behavior |
| **Checkpoint/training state** | Artifact trainer lưu trong lúc huấn luyện | Tiếp tục/phân tích training theo công cụ tương thích |
| **Exported ONNX** | Trainer xuất tại một mốc hoặc cuối run | Biểu diễn mạng đã học để inference |
| **Imported model asset** | Unity Asset Pipeline nhận file mô hình | Được kéo vào `Behavior Parameters > Model` |
| **Behavior Parameters** | Component trên GameObject Agent | Quy định behavior, quan sát, hành động, model và kiểu điều khiển |
| **Inference runtime** | Các package/runtime ML-Agents tương thích | Tính action từ observation của Player |
| **Evaluation report** | Logger/QA hoặc script đo riêng | Chứng minh model chạy tốt/kém trên môi trường nào |

Một **file `.onnx` không phải source C#** và không phải một AssetBundle chứa scene. Bạn cần **import file vào Unity project** để runtime inference sử dụng theo cơ chế của package tương ứng.

### Vị trí output trainer

Với một workflow ML-Agents phổ biến, trainer có thể tạo artifact dưới thư mục dạng:

```text
results/
  rover_ppo_v1/
    RoverPolicy.onnx
    <training checkpoints, summaries, metadata...>
```

Đây là **đường dẫn minh họa**. Tên file và cấu trúc thực tế phụ thuộc `run-id`, `Behavior Name`, khả năng export của phiên bản trainer và cấu hình. Không đoán model được tạo chỉ vì thư mục `results` tồn tại: phải tìm file xuất hoàn chỉnh, xác nhận tên/version và kiểm tra log trainer.

### Điều nên lưu trong model manifest

```yaml
model_id: rover-ppo-2026-12-trial-07
behavior_name: RoverPolicy
onnx_file: RoverPolicy.onnx
training_run_id: rover_ppo_v1
observation:
  vector_size: 10
  stacked_vectors: 1
  extra_sensors: []
action:
  continuous: 2
  discrete_branches: []
evaluation:
  training_layouts: "A and B"
  validation_layouts: "V"
  held_out_layouts: "C and D"
```

Đây là **manifest tài liệu**, không phải YAML đặt tự động vào Unity hay trainer config đầy đủ. Với dự án thật cần ghi thêm phiên bản Unity/ML-Agents/trainer, source revision, action meanings, observation order, normalization, model checksum và thông tin thiết bị.

**Đừng nhầm model ID với tên behavior.** `RoverPolicy` là nhãn định tuyến behavior; có thể có nhiều phiên bản trọng số cùng Behavior Name nhưng model ID khác nhau.

## 3. Hợp đồng dữ liệu giữa lúc train và lúc inference

Đây là phần quan trọng nhất để tránh “mô hình được gắn đúng nhưng robot di chuyển kỳ lạ”.

Chính sách đã học một ánh xạ:

\[
\pi_\theta(a_t\mid o_t)
\]

trong đó `o_t` là observation ở thời điểm `t`, `a_t` là action mà Agent thực thi và `\theta` là trọng số cố định ở inference.

**Mô hình không hiểu ý nghĩa của từng phần tử**, chỉ nhìn cấu trúc và các giá trị số. Nếu lúc train phần tử thứ 1 là “hướng đích theo local X”, nhưng khi test lại là “world X”, model vẫn có thể cho action hợp lệ về hình dạng nhưng sai về nghĩa.

### Ví dụ observation vector 10 số

| Vị trí | Tên | Số phần tử | Quy ước |
| ---: | --- | ---: | --- |
| 0–1 | Vectơ tới đích, local X/Z | 2 | Chia `maxArenaDistance`, giới hạn [-1,1] |
| 2 | Khoảng cách tới đích | 1 | Chia `maxArenaDistance`, giới hạn [0,1] |
| 3–4 | Vận tốc local X/Z | 2 | Chia `maxSpeed`, giới hạn [-1,1] |
| 5 | Ray trái 90° | 1 | 0 = sát vật cản, 1 = không trúng trong tầm |
| 6 | Ray trái 45° | 1 | Cùng quy ước |
| 7 | Ray trước 0° | 1 | Cùng quy ước |
| 8 | Ray phải 45° | 1 | Cùng quy ước |
| 9 | Ray phải 90° | 1 | Cùng quy ước |
| | **Tổng** | **10** | Giữ nguyên thứ tự khi train và test |

**Hợp đồng action**:

| Index | Action | Dải | Ý nghĩa |
| ---: | --- | --- | --- |
| 0 | `drive` | [-1,1] | Tiến/lùi theo hướng robot |
| 1 | `steer` | [-1,1] | Quay trái/phải quanh trục Y |
| | **Continuous Actions** | **2** | Không có discrete branch |

Cần đối chiếu thêm **Ray sensor layers, Collider setup, Fixed Timestep, Decision Period, Max Step, reward rule, Rigidbody constraints**. Các mục này không nhất thiết nằm trong tensor ONNX, nhưng lại quyết định ý nghĩa hành động và trải nghiệm mà chính sách đã học.

### Thay thứ tự là tạo ra một bài toán khác

Ví dụ dữ liệu quan sát có dạng:

```text
Train: [targetLocalX, targetLocalZ, distance, velLocalX,
        velLocalZ, left90, left45, front, right45, right90]

Test sai:
       [distance, targetLocalX, targetLocalZ, velLocalX,
        velLocalZ, left90, left45, front, right45, right90]
```

Hai vector đều có **10 phần tử**, nhưng model sẽ hiểu nhầm một thành phần khoảng cách thành hướng đích. **Bộ kiểm tra kích thước có thể vẫn PASS**. Vì vậy phải review cả **semantic contract**, không chỉ số chiều.

## 4. Thiết kế sân luyện và sân kiểm thử chưa thấy

Bài lab dùng robot 3D đi tới cột đích, tránh vật cản. Để đo tổng quát hóa, tách môi trường rõ ràng.

```text
Assets/Game/ML/
  Prefabs/
    RoverAgent.prefab
    Goal.prefab
    Obstacle.prefab
  Scenes/
    Rover_Train_A.unity
    Rover_Train_B.unity
    Rover_Validate_V.unity
    Rover_Test_C_HeldOut.unity
    Rover_Test_D_HeldOut.unity
  Models/
    RoverPolicy.onnx
  Config/
    (trainer config/manifest được quản lý riêng)
```

### Ba lớp dữ liệu, không trộn

| Tập | Vai trò | Ví dụ |
| --- | --- | --- |
| **Training** | Cập nhật trọng số `\theta` | Sân A/B, random các spawn–goal hợp lệ, vật cản thuộc phân phối train |
| **Validation** | So các checkpoint, điều chỉnh hyperparameter/điều kiện đánh giá | Sân V, không dùng để backprop nhưng có thể ảnh hưởng việc chọn model |
| **Held-out test** | Ước lượng hiệu năng trên bố cục chưa nhìn thấy | Sân C/D với cách sắp vật cản khác, giữ kín tới khi đóng băng model |

**Đừng lấy cùng sân A, chỉ đổi tên thành C, rồi gọi là “unseen arena”.** Nếu chính bố cục vật cản và spawn distribution vẫn y hệt, kết quả đó chủ yếu đo khả năng lặp trên phân phối cũ.

### Tạo thay đổi có ý nghĩa nhưng không phá hợp đồng

Thay đổi **đúng hướng** cho unseen test:

- Thay vị trí/tổ hợp tường và chướng ngại trong phạm vi tầm cảm biến.
- Thử hành lang chữ L, khe hẹp hợp lệ, đường vòng quanh vật chắn.
- Đổi start/goal markers và hướng khởi đầu trong phạm vi agent đã được định nghĩa.
- Bổ sung biến thể ánh sáng/texture nếu agent dùng visual observations; với **vector-only observations** mẫu này, thay ánh sáng thuần túy thường không làm thay đổi input chính sách.
- Giữ trục tọa độ, tag/layer, action meanings và kích thước vật lý hợp lý.

Thay đổi **không nên làm nếu mục tiêu là kiểm tra tổng quát hóa thuần túy**:

- Đổi observation order từ local sang world mà không train lại.
- Đổi số action từ 2 lên 3.
- Đổi ray mask khiến model không thấy tường nữa.
- Tăng kích thước robot gấp ba khiến hành lang hợp lệ trở thành không thể đi.
- Đặt goal xuyên tường hoặc ngoài vùng chơi có thể tới được.
- Đổi thời gian physics hoặc điều khiển theo kiểu khác mà không ghi nhận; lúc đó bạn cũng đang thử một hệ điều khiển mới.

**Một sân khó hơn là hợp lệ; một sân không thể giải thì không phù hợp để chấm tỷ lệ thành công của chính sách** trừ khi đang kiểm tra khả năng nhận diện “không thể tới đích” bằng một bài toán riêng.

## 5. Thiết lập scene, vật lý và layer để có thể so sánh

Cấu trúc một sân:

```text
Rover_Test_C_HeldOut
├── Ground (Collider, static)
├── ArenaWalls
│   ├── NorthWall (Collider, Tag: Obstacle, Layer: Obstacle)
│   ├── SouthWall ...
│   ├── EastWall ...
│   └── WestWall ...
├── Obstacles
│   ├── Block_01 (Collider, Tag: Obstacle, Layer: Obstacle)
│   ├── Block_02 ...
│   └── CornerWall ...
├── Goal (Collider IsTrigger, Tag: Goal)
├── RoverAgent (Rigidbody, CapsuleCollider, Agent,
│               Behavior Parameters, Decision Requester,
│               RoverNavigationAgent)
├── RoverScenarioBank
│   ├── StartMarker_01..N
│   └── GoalMarker_01..N
└── EvaluationRecorder (chỉ bật ở test)
```

### Thiết lập không thể bỏ qua

1. **Rigidbody Rover**: non-kinematic, dùng gravity theo sân, collider phù hợp; khóa rotation X/Z nếu robot chỉ quay trên mặt phẳng.
2. **Obstacles**: có Collider, Tag `Obstacle`, Layer `Obstacle`; có thể phải tạo tag/layer trước trong Unity.
3. **Goal**: Collider `Is Trigger`, Tag `Goal`; đủ lớn để agent đi tới, không chồng vật cản.
4. **Ground**: collider và layer riêng; **không gắn tag Obstacle** nếu robot được phép chạm sàn.
5. **Raycast obstacle mask**: chỉ các vật cản có ý nghĩa trong đường đi; phải giống giữa train và test.
6. **Markers**: spawn không nằm trong tường hay trigger Goal, goal marker nằm trong vùng có thể tới.
7. **Physics settings**: Fixed Timestep, gravity, collision layers và material/friction thống nhất nếu muốn so hành vi.
8. **Decision Requester**: quyết định tần suất model được gọi; cấu hình tương đương lúc train.
9. **Một policy**: cùng model file và Behavior Parameters trên các sân, không có script khác ghi đè action.
10. **Scene isolation**: có thể chạy nhiều sân song song nhưng phải quản lý vị trí, physics và ownership để không có collision chéo.

Một Agent có thể chạy đúng code ở Edit Mode nhưng không đi được vì **Layer Mask = Nothing** khiến 5 ray luôn báo “không có tường”. Đây là sai khác quan sát, không phải bằng chứng model học kém.

## 6. C# — Ngân hàng spawn–goal cho training và evaluation

Để không hardcode một điểm spawn trong `OnEpisodeBegin`, ta tạo danh sách cặp **spawn–goal** bằng marker trong scene. Khi train, chọn ngẫu nhiên từ tập training; khi đánh giá, đi qua danh sách có thứ tự để có thể lặp lại.

Tạo `RoverScenarioBank.cs`:

```csharp
using System;
using UnityEngine;

public enum RoverScenarioMode
{
    TrainingRandom = 0,
    EvaluationSequence = 1
}

[Serializable]
public sealed class RoverScenario
{
    public Transform spawnMarker;
    public Transform goalMarker;
}

public sealed class RoverScenarioBank : MonoBehaviour
{
    [SerializeField]
    private RoverScenarioMode mode =
        RoverScenarioMode.TrainingRandom;

    [SerializeField]
    private int randomSeed = 12345;

    [SerializeField]
    private RoverScenario[] scenarios;

    private System.Random _random;
    private int _nextEvaluationIndex;

    private void Awake()
    {
        _random = new System.Random(randomSeed);
    }

    public bool TryNext(
        out Vector3 spawnPosition,
        out Quaternion spawnRotation,
        out Vector3 goalPosition,
        out int scenarioIndex)
    {
        spawnPosition = Vector3.zero;
        spawnRotation = Quaternion.identity;
        goalPosition = Vector3.zero;
        scenarioIndex = -1;

        if (scenarios == null || scenarios.Length == 0)
            return false;

        if (_random == null)
            _random = new System.Random(randomSeed);

        int index;

        if (mode == RoverScenarioMode.TrainingRandom)
        {
            index = _random.Next(scenarios.Length);
        }
        else
        {
            index =
                _nextEvaluationIndex % scenarios.Length;

            _nextEvaluationIndex++;
        }

        RoverScenario selected = scenarios[index];

        if (selected == null ||
            selected.spawnMarker == null ||
            selected.goalMarker == null)
        {
            return false;
        }

        spawnPosition = selected.spawnMarker.position;
        spawnRotation = selected.spawnMarker.rotation;
        goalPosition = selected.goalMarker.position;
        scenarioIndex = index;
        return true;
    }
}
```

### Quy tắc dựng ngân hàng kịch bản

- **Mỗi cặp marker phải hợp lệ**: có đường đi hình học và collider không overlap khi spawn.
- `TrainingRandom` chọn từ các marker train mà thôi. Sân C/D không được đưa vào list train.
- `EvaluationSequence` giúp ghi lại `scenarioIndex` và tái hiện thứ tự; ở bài lab có thể dùng đúng **40 tình huống đánh giá khác nhau** cho 40 lượt.
- Nếu list chỉ có 8 tình huống rồi chạy 40 lượt, code sẽ **lặp lại 5 lần mỗi tình huống**. Kết quả đo repeatability, **không phải 40 trường hợp độc lập**. Báo rõ để tránh thổi phồng bằng chứng tổng quát hóa.
- `System.Random(seed)` giúp tái lập trình tự chọn scenario trong một instance; không bảo đảm kết quả vật lý 100% giống nhau giữa OS/physics backend, frame timing và GPU.
- Nếu chạy nhiều bản sao arena cùng seed, chúng có thể chọn cùng chuỗi. Có thể gán seed có kiểm soát cho từng instance để tăng độ phủ train, và ghi lại trong manifest.
- Code này **chọn marker** chứ không tự kiểm tra tính hợp lệ của đường đi. Team nên kiểm tra bằng quy tắc hình học/NavMesh hay test riêng, tùy nhiệm vụ.
- Training với chỉ một bố cục tường và vài marker có thể khiến policy ghi nhớ đường đi. Muốn tổng quát hóa tốt hơn cần **nhiều bố cục và domain randomization có mục tiêu**.

## 7. C# — Agent có 10 quan sát và 2 hành động liên tục

Đây là phần trung tâm của bài: một `Agent` hoàn chỉnh đủ để huấn luyện, xuất model và thử inference trên sân mới khi các package và Inspector được thiết lập đúng.

Tạo `RoverNavigationAgent.cs`. Mã dùng `Unity.MLAgents`, `VectorSensor`, `ActionBuffers` và Rigidbody. Sự khác biệt tên velocity giữa các nhánh Unity được xử lý có điều kiện:

```csharp
using System;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public sealed class RoverNavigationAgent : Agent
{
    [Header("Scene dependencies")]
    [SerializeField] private Transform goal;
    [SerializeField] private RoverScenarioBank scenarios;
    [SerializeField] private RoverEvaluationRecorder evaluator;

    [Header("Movement")]
    [SerializeField, Min(0.1f)]
    private float driveAcceleration = 12f;

    [SerializeField, Min(0.1f)]
    private float turnDegreesPerSecond = 180f;

    [SerializeField, Min(0.1f)]
    private float maxSpeed = 6f;

    [Header("Observations")]
    [SerializeField, Min(0.1f)]
    private float maxArenaDistance = 20f;

    [SerializeField, Min(0.1f)]
    private float rayLength = 5f;

    [SerializeField]
    private LayerMask obstacleMask;

    private static readonly float[] RayAngles =
    {
        -90f, -45f, 0f, 45f, 90f
    };

    private Rigidbody _body;
    private bool _episodeStarted;
    private bool _episodeResolved;
    private int _steps;
    private int _scenarioIndex = -1;

    public override void Initialize()
    {
        _body = GetComponent<Rigidbody>();

        if (goal == null || scenarios == null)
        {
            throw new InvalidOperationException(
                "Rover Agent requires Goal and ScenarioBank.");
        }

        if (obstacleMask.value == 0)
        {
            Debug.LogWarning(
                "[ML-QA] Obstacle mask is empty.",
                this);
        }
    }

    public override void OnEpisodeBegin()
    {
        // ML-Agents tự giới hạn episode theo Max Step.
        // Khi auto-reset mà chưa chạm goal/obstacle,
        // lần trước được ghi là timeout.
        if (_episodeStarted && !_episodeResolved)
        {
            evaluator?.Record(
                false, _scenarioIndex, _steps,
                "timeout_or_interruption");
        }

        if (!scenarios.TryNext(
            out Vector3 spawnPosition,
            out Quaternion spawnRotation,
            out Vector3 goalPosition,
            out int scenarioIndex))
        {
            throw new InvalidOperationException(
                "ScenarioBank has no valid scenario.");
        }

        _scenarioIndex = scenarioIndex;
        _steps = 0;
        _episodeResolved = false;
        _episodeStarted = true;

        goal.position = goalPosition;
        _body.position = spawnPosition;
        _body.rotation = spawnRotation;

        SetBodyVelocity(Vector3.zero);
        _body.angularVelocity = Vector3.zero;

        // Cập nhật vị trí collider sau teleport
        // trước raycast/trigger của episode mới.
        Physics.SyncTransforms();
    }

    public override void CollectObservations(
        VectorSensor sensor)
    {
        // 2: hướng tới goal trong hệ local.
        Vector3 toGoal = goal.position -
            _body.position;

        Vector3 localTarget =
            transform.InverseTransformDirection(toGoal) /
            maxArenaDistance;

        sensor.AddObservation(
            Mathf.Clamp(localTarget.x, -1f, 1f));

        sensor.AddObservation(
            Mathf.Clamp(localTarget.z, -1f, 1f));

        // 1: khoảng cách chuẩn hóa.
        sensor.AddObservation(
            Mathf.Clamp01(toGoal.magnitude /
                maxArenaDistance));

        // 2: vận tốc local X/Z.
        Vector3 localVelocity =
            transform.InverseTransformDirection(
                GetBodyVelocity()) / maxSpeed;

        sensor.AddObservation(
            Mathf.Clamp(localVelocity.x, -1f, 1f));

        sensor.AddObservation(
            Mathf.Clamp(localVelocity.z, -1f, 1f));

        // 5: khoảng cách vật cản dọc các tia.
        Vector3 rayOrigin =
            _body.position + Vector3.up * 0.35f;

        foreach (float angle in RayAngles)
        {
            Vector3 direction =
                Quaternion.Euler(0f, angle, 0f) *
                transform.forward;

            if (Physics.Raycast(
                rayOrigin,
                direction,
                out RaycastHit hit,
                rayLength,
                obstacleMask,
                QueryTriggerInteraction.Ignore))
            {
                sensor.AddObservation(
                    Mathf.Clamp01(
                        hit.distance / rayLength));
            }
            else
            {
                sensor.AddObservation(1f);
            }
        }
        // 2 + 1 + 2 + 5 = 10 quan sát số.
    }

    public override void OnActionReceived(
        ActionBuffers actions)
    {
        if (!_episodeStarted || _episodeResolved)
            return;

        // Behavior Parameters: Continuous Actions = 2.
        float drive = Mathf.Clamp(
            actions.ContinuousActions[0], -1f, 1f);

        float steer = Mathf.Clamp(
            actions.ContinuousActions[1], -1f, 1f);

        _steps++;
        AddReward(-0.001f);

        Quaternion desiredRotation =
            _body.rotation *
            Quaternion.Euler(
                0f,
                steer * turnDegreesPerSecond *
                    Time.fixedDeltaTime,
                0f);

        _body.MoveRotation(desiredRotation);

        _body.AddForce(
            transform.forward *
                (drive * driveAcceleration),
            ForceMode.Acceleration);

        Vector3 velocity = GetBodyVelocity();
        Vector3 planar = new Vector3(
            velocity.x, 0f, velocity.z);

        if (planar.sqrMagnitude > maxSpeed * maxSpeed)
        {
            planar = planar.normalized * maxSpeed;

            SetBodyVelocity(new Vector3(
                planar.x, velocity.y, planar.z));
        }
    }

    private void OnTriggerEnter(Collider other)
    {
        if (other.CompareTag("Goal"))
            Finish(true, 2f, "goal");
    }

    private void OnCollisionEnter(Collision collision)
    {
        if (collision.gameObject.CompareTag("Obstacle"))
            Finish(false, -1f, "obstacle");
    }

    private void Finish(
        bool success, float reward, string outcome)
    {
        if (!_episodeStarted || _episodeResolved)
            return;

        _episodeResolved = true;
        AddReward(reward);

        evaluator?.Record(
            success, _scenarioIndex, _steps, outcome);

        EndEpisode();
    }

    public override void Heuristic(
        in ActionBuffers actionsOut)
    {
        // Legacy Input Manager demo.
        // Với Input System mới, đọc từ actions tương ứng.
        var continuous = actionsOut.ContinuousActions;

        continuous[0] = Input.GetAxisRaw("Vertical");
        continuous[1] = Input.GetAxisRaw("Horizontal");
    }

    private Vector3 GetBodyVelocity()
    {
#if UNITY_6000_0_OR_NEW
        return _body.linearVelocity;
#else
        return _body.velocity;
#endif
    }

    private void SetBodyVelocity(Vector3 value)
    {
#if UNITY_6000_0_OR_NEW
        _body.linearVelocity = value;
#else
        _body.velocity = value;
#endif
    }
}
```

### Hợp đồng reward của ví dụ

| Sự kiện | Reward | Ý nghĩa |
| --- | ---: | --- |
| Mỗi action step | `-0.001` | Khuyến khích đi nhanh, có giới hạn thời gian |
| Chạm Goal trigger | `+2` | Hoàn thành episode |
| Va chạm vật cản có tag `Obstacle` | `-1` | Thất bại episode |
| Hết `Max Step` | Không có thưởng cuối đặc biệt trong mẫu | Recorder ghi timeout; episode auto-reset |

Các con số là **thiết kế reward cho bài lab**, không phải cấu hình tối ưu đã được chứng minh. Reward shaping, tỷ lệ positive/negative và Max Step phải được đo trong training. Một policy học “đứng yên” hoặc chạy vòng có thể do reward không khuyến khích di chuyển đúng.

### Những điều cần rà soát trong C#

- `CollectObservations` thêm **10 floats cố định**, mọi lần, theo đúng một thứ tự.
- Raycast chỉ đọc `obstacleMask`, không ray vào chính agent hoặc sàn.
- `goal` và `scenarios` được gán trong Inspector.
- `OnEpisodeBegin` reset **vị trí, góc, vận tốc và angular velocity**; không mang trạng thái physics từ episode trước.
- `OnActionReceived` nhận đúng **2 continuous actions**; không có discrete action.
- `OnTriggerEnter` chỉ thưởng khi chạm goal, `OnCollisionEnter` phạt khi chạm obstacle.
- `Finish` chặn báo kết thúc lặp.
- `Heuristic` chỉ dùng làm baseline/debug, không được xem là kết quả model.
- `Time.fixedDeltaTime` là bước vật lý; cần giữ chính sách Decision Requester phù hợp.
- Phần vật lý trong mẫu giả định di chuyển ngang XZ; robot không có cơ chế nhảy/leo và có thể mắc ở bố cục vượt khả năng vận động.

### Giới hạn của mẫu

Mã không có ground check, pathfinding planner, tìm lối thoát khi goal bị chắn hoàn toàn, tự động domain randomization vật cản, sensor noise simulation hoặc điều phối nhiều Agent. `Physics.SyncTransforms` ở đầu episode chỉ để đồng bộ sau teleport; **không nên gọi mỗi physics step** vì overhead. Với một bài kiểm thử tổng quát hóa nghiêm ngặt, cần kiểm tra marker hợp lệ, tầng vật lý và tập scenario trước khi chạy số lượng lớn.

## 8. C# — Recorder chỉ bật khi đánh giá

Thành công cần được tính theo **episode**, không theo số lần reward `AddReward` được gọi. Đoạn recorder dưới đây nhận kết quả từ `RoverNavigationAgent`, ghi mỗi episode gồm `scenarioIndex`, số action steps và nguyên nhân kết thúc.

Tạo `RoverEvaluationRecorder.cs`:

```csharp
using UnityEngine;

public sealed class RoverEvaluationRecorder : MonoBehaviour
{
    [SerializeField]
    private bool recordingEnabled;

    [SerializeField, Min(1)]
    private int targetEpisodes = 40;

    private int _episodes;
    private int _successes;
    private long _totalSteps;

    public void Record(
        bool success,
        int scenarioIndex,
        int steps,
        string outcome)
    {
        if (!recordingEnabled ||
            _episodes >= targetEpisodes)
        {
            return;
        }

        _episodes++;

        if (success)
            _successes++;

        _totalSteps += steps;

        Debug.Log(
            "[EVAL] Episode=" + _episodes +
            " Scenario=" + scenarioIndex +
            " Success=" + success +
            " Outcome=" + outcome +
            " ActionSteps=" + steps,
            this);

        if (_episodes == targetEpisodes)
        {
            float successRate =
                100f * _successes / _episodes;

            float meanSteps =
                (float)_totalSteps / _episodes;

            Debug.Log(
                "[EVAL] SUMMARY Episodes=" + _episodes +
                " Successes=" + _successes +
                " SuccessRatePercent=" +
                    successRate.ToString("F2") +
                " MeanActionSteps=" +
                    meanSteps.ToString("F1"),
                this);
        }
    }
}
```

### Cách dùng đúng

- **Training arenas:** để `recordingEnabled = false` hoặc không gán recorder; tránh làm log phình trong hàng triệu bước.
- **Held-out test arena:** bật recorder, nhập số episode dự kiến, ví dụ 40.
- Dùng `RoverScenarioBank` ở `EvaluationSequence` với danh sách scenario giữ lại, đánh số/ghi điều kiện thật.
- Một episode kết thúc khi chạm goal, obstacle hoặc ML-Agents tự reset do `Max Step`.
- Khi kết thúc, recorder in tổng tỉ lệ thành công và trung bình action steps.
- Lưu log theo **model ID, arena ID, build ID, seed và cấu hình physics**; recorder mẫu chưa tự ghi các metadata này.
- Nếu cần đo reward tổng, nguyên nhân chi tiết và thời gian thực, mở rộng recorder bằng cách ghi **cumulative reward** và duration theo contract; tránh sửa logic reward để thuận tiện cho log.
- Code **không tự dừng mô phỏng** ở 40 lượt: nó ngừng ghi thêm sau khi đủ. Cần người hoặc test runner quản lý thời gian chạy và xuất log.

### Cẩn thận với timeout

`Agent.MaxStep` được đặt trong Inspector. Khi hết Max Step, framework quản lý kết thúc/reset episode. Recorder mẫu nhận ra một episode chưa được `Finish` xử lý ở lần `OnEpisodeBegin` tiếp theo và ghi `timeout_or_interruption`. Nếu có các hệ thống bên ngoài gọi `EndEpisode` hoặc `EpisodeInterrupted`, cần mở rộng protocol đo để phân biệt **timeout**, **manual reset** và **interruption**. Không khẳng định mọi failure được mã hóa giống nhau chỉ dựa vào callback của mẫu.

### Không nhầm “action steps” với FPS

`_steps` đếm số lần `OnActionReceived`. Khi bật `Take Actions Between Decisions`, số action callbacks có thể **nhiều hơn số lần model inference**. Nếu bạn muốn đo latency/throughput của model, cần ghi **decision count** và Profiler markers từ runtime tương ứng, không lấy `_steps` làm số lượt ONNX inference.

## 9. Cấu hình Behavior Parameters trong Inspector

Trên prefab `RoverAgent`, thêm component **Behavior Parameters** do `com.unity.ml-agents` cung cấp, cùng `Decision Requester` nếu dùng lịch yêu cầu quyết định tự động.

### Những trường bắt buộc phải khớp

| Trường | Giá trị lab | Kiểm tra |
| --- | --- | --- |
| **Behavior Name** | `RoverPolicy` | Khớp tên behavior trong trainer config/model provenance |
| **Vector Observation / Space Size** | `10` | Bằng đúng số float trong `CollectObservations` |
| **Stacked Vectors** | `1` | Không thay số lớp quan sát thời gian nếu model được train với 1 |
| **Continuous Actions** | `2` | `drive`, `steer` |
| **Discrete Branches** | `0` hoặc danh sách rỗng | Không có branch nào trong bài lab |
| **Model** | Model import từ `RoverPolicy.onnx` | Phải chọn đúng artifact và version |
| **Behavior Type** | `Inference Only` cho đánh giá | Không phụ thuộc kết nối Python trainer |
| **Inference Device** | CPU lúc kiểm chứng đầu, thử GPU nếu hỗ trợ | Ghi kết quả theo backend và target |
| **Team ID** | Mặc định/trị số phù hợp nếu dùng | Không thay logic reward mẫu một người |
| **Observation sensors** | Không gắn thêm RayPerceptionSensor component trong lab | Mọi ray đã nằm trong 10 vector observations |

**Điểm dễ nhầm:** `RayPerceptionSensorComponent3D` nếu được thêm vào GameObject sẽ tạo **một sensor bổ sung**. Trong bài lab, 5 ray đã được tính thủ công và đưa vào `VectorSensor`; nếu bạn thêm RayPerception sensor mà không train lại, tổng observation input có thể khác và model không còn cùng hợp đồng.

### Behavior Type: ba chế độ hay gặp

- **Default:** dùng policy/trainer/inference theo workflow và kết nối khả dụng của package. Trong lúc train thường chọn cấu hình này và kết nối trainer.
- **Heuristic Only:** lấy action từ `Heuristic()`, thuận tiện kiểm tra di chuyển/physics độc lập model.
- **Inference Only:** dùng **Model asset** đã nạp để suy luận, không lấy action từ người chơi hoặc trainer trong workflow thông thường.

Tên hiển thị của các chế độ có thể thay đổi. Trong bài test, **ghi rõ chế độ trước khi thu số liệu**; một robot điều khiển bằng keyboard không phải policy inference dù cùng script `Agent`.

### Quy trình đổi từ training sang inference

1. Kết thúc huấn luyện và xác định mô hình ONNX đã được xuất.
2. Đóng băng **model ID + checksum** trong manifest.
3. Copy/import `.onnx` vào `Assets/Game/ML/Models` hoặc nơi nhóm quản lý.
4. Chờ Unity import xong, xem Console nếu có lỗi unsupported operator/model import.
5. Mở prefab `RoverAgent`.
6. Kéo **model đã import** vào trường `Model` của Behavior Parameters.
7. Đặt `Behavior Type = Inference Only`.
8. Đối chiếu lại 10 vector obs, 2 continuous actions, 1 stack và extra sensors.
9. Đặt `Decision Requester` đúng tần suất mà policy được train/thử.
10. Apply prefab changes và bảo đảm các scene A/V/C/D sử dụng **cùng phiên bản Agent + model** khi so sánh.

Không bắt đầu test trên sân mới trước khi robot **có thể chạy cùng model ở sân huấn luyện** theo mức dự kiến. Nếu sân quen cũng fail ngay, trước tiên phải điều tra đường inference/config.

## 10. Từ trainer đến ONNX: truy vết model đúng phiên bản

Một cấu hình PPO tối giản (mang tính minh họa cho ML-Agents 1.x trainer) có thể như sau:

```yaml
behaviors:
  RoverPolicy:
    trainer_type: ppo
    hyperparameters:
      batch_size: 1024
      buffer_size: 10240
      learning_rate: 3.0e-4
      beta: 5.0e-4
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
    max_steps: 2000000
    time_horizon: 64
    summary_freq: 10000
```

**Cấu hình chỉ để giải thích mối liên hệ:** nếu version trainer hiện tại dùng schema/option khác, cần chỉnh theo package thực. Không xem các hyperparameters này là tối ưu cho mọi sân. Mẫu chọn `normalize: false` vì C# đã chuẩn hóa gần đúng các đầu vào; nếu bạn bật network input normalization trong train, **model đã xuất phải mang logic tương ứng** qua pipeline version đó và inference phải được kiểm chứng.

### Ví dụ gọi trainer

```bash
mlagents-learn config/rover_ppo.yaml --run-id=rover_ppo_v1
```

Đây là lệnh minh họa, chỉ chạy khi bộ Python `mlagents`, Unity ML-Agents package và môi trường đã cài phiên bản tương thích. Khi trainer chờ Unity kết nối, mở scene Training trong Editor hoặc khởi động một executable training theo hướng dẫn phiên bản. Sau khi train hoàn tất, lấy model ONNX do trainer xuất.

### Kiểm chứng provenance trước import

| Kiểm tra | Vì sao |
| --- | --- |
| Model file thuộc đúng `run-id` | Tránh dùng trọng số của lần train khác |
| Behavior Name = `RoverPolicy` | Phân biệt nhiều behaviors |
| Trainer không báo export lỗi | Tránh lấy file chưa hoàn chỉnh |
| Source revision của Agent C# | Observation order/physics logic được giữ |
| Số chiều/Action Spec | Model và `Behavior Parameters` tương thích |
| Version Unity/ML-Agents/Python trainer | Hạn chế unsupported model ops/metadata |
| Model checksum hoặc artifact ID | Tránh overwrite âm thầm |
| Training/validation split | Không làm rò rỉ tập held-out |
| Reward/Max Step/Decision Period | Có cơ sở so hiệu năng |
| Kết quả trên sân A/B | Baseline trước khi thử sân mới |

**Checkpoint tốt nhất theo cumulative reward không nhất thiết có tỉ lệ thành công cao nhất hoặc latency thấp nhất**. Chọn checkpoint bằng metric validation đã quyết định, không quay lại chọn checkpoint theo kết quả held-out test C/D rồi vẫn gọi C/D là “chưa dùng”.

## 11. Quy trình thử suy luận trên sân chưa huấn luyện

Đây là lab chính. Không có trainer đang kết nối; model giữ nguyên trọng số.

### Pha A — Sanity check trong sân huấn luyện

1. Clone/cài Player test hoặc mở scene `Rover_Train_A` với model vừa import.
2. Xác nhận `Inference Only`, Model được gán và không có lỗi model load.
3. Chạy vài episode, quan sát robot có tiến tới Goal theo hợp đồng không.
4. So outcome/reward/số bước với baseline train/validation tương ứng.
5. Nếu robot không chuyển động, ưu tiên kiểm tra **Action Spec, Decision Requester và Rigidbody** thay vì kết luận model kém.
6. Chụp Inspector cấu hình model, sensor và physics để đối chiếu lúc sang sân C.

### Pha B — Chuyển sang sân held-out

1. Mở `Rover_Test_C_HeldOut.unity`, **không thay các weights**.
2. Dùng cùng prefab `RoverAgent` và cùng model asset.
3. Chỉ thay geometry/mẫu spawn–goal nằm trong ngân hàng test, giữ cùng ý nghĩa quan sát–hành động.
4. Kiểm tra LayerMask/Tag/Collider, wall heights, ground, goal triggers và các marker hợp lệ.
5. Chọn `EvaluationSequence`, kích hoạt `RoverEvaluationRecorder`.
6. Chạy số episode đã định trước, ví dụ **40**; ghi rõ có bao nhiêu scenario độc lập và có bị lặp.
7. Thu số episode goal, obstacle, timeout, action steps và video/Player logs hợp lệ.
8. Không dùng kết quả sân C để train/chỉnh reward rồi vẫn gọi sân C là **held-out cuối cùng**. Nếu đã dùng để tune, đổi tên C thành validation và tạo sân test mới D.
9. Khi có bất thường, chạy một lần với `Heuristic Only` để xác nhận đường đi khả thi, nhưng ghi số liệu heuristic riêng.

### Pha C — Đánh giá trên Player build

1. Build một **release-like Player** với cùng Unity/package/physics settings đã lưu.
2. Đảm bảo model asset nằm trong Player theo serialized reference của Behavior Parameters.
3. Chạy test trên target thật: desktop, Android hoặc target được hỗ trợ.
4. Thu success/timeout/collision, frame time, memory và inference latency nếu có Profiler instrumentation.
5. Thử lại sau warmup, so các profile CPU/GPU nếu package/platform hỗ trợ.
6. Ghi kết quả bằng **build ID + model ID + scenario-set ID**, không chỉ “chạy ổn trên máy tôi”.

**Không đánh dấu PASS cho thử nghiệm trên thiết bị đích nếu chỉ chạy Play Mode trong Unity Editor.**

## 12. Thiết kế bộ thử: thành công, thất bại và độ tin cậy

Một episode có thể kết thúc bởi:

- **Goal:** agent vào trigger đích, thành công.
- **Obstacle:** agent va collider có tag `Obstacle`, thất bại.
- **Timeout:** hết Max Step mà chưa đạt goal, thất bại.
- **Invalid scenario:** spawn nằm trong tường, goal không thể tới hoặc lỗi cấu hình; **loại bỏ ca khỏi đánh giá chỉ sau khi xác nhận trước bài test** hoặc ghi riêng, không sửa điểm số tùy tiện.
- **Runtime error:** model không load, exception, inference backend fail; tính là **QA failure**, không bí mật loại khỏi mẫu số thành công.

### Metric cơ bản

Với `N` episode hợp lệ, `S` episode đạt goal:

\[
SuccessRate = \frac{S}{N}\times100\%
\]

Các chỉ số kèm theo:

| Metric | Ý nghĩa | Cách thu |
| --- | --- | --- |
| **Success Rate** | Tỷ lệ vào Goal | Từng episode, đúng mẫu số |
| **Collision Rate** | Tỷ lệ đụng vật cản theo điều kiện thua | Episode outcome, không đếm contacts/frame |
| **Timeout Rate** | Tỷ lệ quá Max Step | Episode outcome |
| **Mean/Median/P95 steps to goal** | Hiệu quả đường đi khi thành công | Tách episode thành công và tất cả episode |
| **Episode return** | Tổng reward theo reward design | `GetCumulativeReward`/logger phù hợp |
| **Decision latency** | Chi phí inference mỗi lần decision | Profiler/SDK markers thực |
| **FPS/frame time** | Trải nghiệm người chơi | Profiler, target device |
| **Memory peak** | RAM/bundles/model/allocations | Memory Profiler/device telemetry |
| **Distribution of scenarios** | Độ phủ bố cục/start–goal | Scenario IDs/seed |
| **Failures by scenario** | Những layout nào khó | Per-layout matrix/video |

**Không chỉ báo cumulative reward.** Một policy có thể kiếm reward bằng cách ở gần đích nhưng không thật sự vào trigger; success rate và loại failure giúp phát hiện “reward hacking”.

### Tính mẫu và bất định

Với 40 episode, nếu 25 thành công thì `SuccessRate = 62,5%`. Nhưng 40 episode không chứng minh chính xác mức thành công trong mọi cách bố trí sân tương lai. Đặc biệt nếu bạn **lặp cùng một cặp spawn/goal nhiều lần**, mẫu quan sát không độc lập và độ tin cậy thực thấp hơn 40 tình huống khác nhau.

Để đánh giá tốt hơn:

- Khóa danh sách scenario test trước khi xem kết quả.
- Tăng số **bố cục và spawn/goal độc lập**.
- Tách chỉ số theo khoảng cách, mật độ chướng ngại và loại hành lang.
- Có thể báo khoảng tin cậy bootstrap/Wilson với thiết kế mẫu phù hợp; không áp máy móc nếu dữ liệu phụ thuộc cao.
- So với baseline heuristic/random hoặc model cũ với **cùng điều kiện thử**, tránh lệch do sân.

## 13. Thử nghiệm và số liệu minh họa: generalization gap

Giả sử khóa một model `rover-ppo-v1`, chạy **40 tình huống hợp lệ** cho mỗi tập; các tình huống giữ độc lập và không dùng C/D để cập nhật trọng số.

| Tập | Episodes | Goal | Collision/Timeout | Success rate |
| --- | ---: | ---: | ---: | ---: |
| Training-like Arena A | 40 | 36 | 4 | 90% |
| Validation Arena V | 40 | 30 | 10 | 75% |
| Held-out Arena C | 40 | 23 | 17 | 57,5% |
| Held-out Arena D | 40 | 19 | 21 | 47,5% |

### Gap giữa sân quen và sân C

\[
P_A = \frac{36}{40}\times100 = 90\%
\]

\[
P_C = \frac{23}{40}\times100 = 57{,}5\%
\]

\[
Gap_{A-C}=90-57{,}5
=32{,}5\text{ điểm phần trăm}
\]

**Không viết “giảm 32,5%”** nếu muốn nói hiệu số tỉ lệ theo điểm phần trăm. Nếu xét tỉ lệ giảm tương đối so với 90%, phép tính khác:

\[
\frac{90-57{,}5}{90}\times100
\approx36{,}11\%
\]

### Gộp hai held-out arenas theo cùng trọng số

Nếu C và D đều có **40 episode hợp lệ và độc lập theo giả định**, tổng:

\[
N=40+40=80,\quad S=23+19=42
\]

\[
Success_{C+D}=
\frac{42}{80}\times100\%
=52{,}5\%
\]

Kết quả gộp **không thay việc báo riêng từng arena**: C đạt 57,5% còn D chỉ 47,5%, cho biết có thể có kiểu vật cản chưa xử lý.

**Tất cả số liệu ở đây chỉ là bài tập giả định**, không phải kết quả đã chạy Unity ML-Agents thực. Không kết luận model đã “overfit” chỉ từ một bảng; cần kiểm tra sensor, physics, điều kiện khó và đánh giá trên nhiều seeds/layouts rồi mới giải thích nguồn gốc.

## 14. Lỗi tổng quát hóa và lỗi tích hợp là hai nhóm khác nhau

### Lỗi tích hợp inference

- Model field trống hoặc chọn sai `.onnx`.
- Trọng số/metadata của model không tương thích package inference.
- `Behavior Type` vẫn là `Heuristic Only`.
- Mô hình có **2 actions** nhưng Agent nhận 3, hoặc discrete branch không khớp.
- `Vector Observation Size` khác, sensor bị thêm/bớt.
- Số observation bằng nhau nhưng thứ tự hoặc chuẩn hóa khác.
- `DecisionRequester` thiếu hoặc không gọi `RequestDecision()` theo thiết kế.
- Raycast layer/tag khác train; 5 ray luôn trả `1`.
- Rigidbody bị `isKinematic`, freeze sai hoặc bị script Animator/root motion ghi đè.
- Goal collider không `IsTrigger` hoặc sai tag/layer.
- Unity Player không đóng gói đúng model asset/compatible inference runtime.
- CPU/GPU inference backend không hỗ trợ một operator, tạo exception hoặc fallback khác.

**Dấu hiệu:** model fail cả trên sân quen A, log runtime báo model/sensor error, hoặc action luôn bằng 0. Trước tiên sửa hợp đồng/tích hợp.

### Lỗi policy không tổng quát hóa

- Model chạy tốt trên A/B, nhưng kẹt khi nhìn thấy góc tường chữ L.
- Chỉ điều hướng được theo một hướng goal mà training hay gặp.
- Né một loại chướng ngại nhưng không nhận diện hành lang hẹp.
- Chạy gần goal rồi quay vòng vì reward shaping khuyến khích khoảng cách mà không có chiến lược hoàn thành.
- Gặp vật cản dài hơn `rayLength` nên quyết định quay sai.
- Thay friction/khối lượng khiến policy điều khiển quá đà nếu hệ thống cho phép thay đổi động lực học.

**Dấu hiệu:** cấu hình inference đã đối chiếu, model vẫn chạy ổn trên A nhưng giảm đáng kể trên C/D. Khi đó đánh giá **coverage training, observation sufficiency, domain randomization, reward design và chính sách lựa chọn action**. Đừng tự động kết luận “tăng epochs sẽ sửa mọi thứ”.

### Bảng phân loại nhanh

| Triệu chứng | Kiểm tra trước | Điều không nên làm |
| --- | --- | --- |
| Không cử động trên mọi sân | Inference Only, Model, actions, Decision Requester, Rigidbody | Train lại ngay |
| Chỉ chạy bằng bàn phím | Behavior Type đang Heuristic Only | Báo kết quả là model |
| Model load error | Package/runtime/ONNX version và import log | Đổi random game settings |
| Mọi ray luôn báo 1 | LayerMask, ray origin, tag/collider | Đánh giá model né tường kém |
| A tốt, C kẹt ở góc | Held-out geometry, rays, path feasibility | Tự động sửa test arena để dễ hơn |
| C tốt trong Editor, fail Android | Player packaging, inference backend, physics/perf | Chỉ nhìn screenshot Editor |
| Success 100% sau 40 lượt | Có lặp cùng kịch bản? goal vô tình ngay spawn? | Gọi đây là chứng minh generalization |
| Reward cao nhưng success thấp | Reward hacking, cách log return | Lấy reward làm tiêu chí duy nhất |
| C chậm dù success cao | Path inefficiency, inference calls, time budget | Chỉ tối ưu model size |
| Nhiều Agent gây FPS giảm | Decisions/s, sensor raycasts, inference batching | Giảm FPS goal mà không đo |

## 15. Decision Requester, tốc độ suy luận và vật lý

`Decision Requester` quyết định khi nào Agent yêu cầu **một quyết định mới** từ policy. Tùy version, có thể có các trường tương đương:

- **Decision Period:** số physics/academy steps giữa hai quyết định.
- **Decision Step / offset:** điều chỉnh thứ tự/tần suất trên nhiều agent.
- **Take Actions Between Decisions:** có tiếp tục gọi hành động theo policy gần nhất ở các bước xen kẽ hay không.

Với mẫu lab, bắt đầu với **Decision Period = 1**, giữ đúng cấu hình lúc training. Khi đã có baseline, mới đo phương án khác như 5 để giảm tần suất model inference. **Đổi Decision Period là một thay đổi behavior/control dynamics**, không phải tối ưu không ảnh hưởng gameplay.

### Tính tải suy luận lý thuyết

Giả sử:

- `Fixed Timestep = 0,02 s` → **50 physics steps/s** theo thời gian mô phỏng.
- Có `60` Rover Agents cùng hoạt động.
- Decision Period = `1`, mỗi agent yêu cầu một quyết định mỗi bước.

Khi đó:

\[
50\times60=3000
\]

Tức **3.000 agent decisions/giây mô phỏng**.

Nếu Decision Period = `5` và các agent được phân bố đều, xấp xỉ:

\[
\frac{50\times60}{5}
=600
\]

Tức **600 agent decisions/giây mô phỏng**.

### Những giới hạn của phép tính

- Đây là số **requests**, không phải số lần backend gọi kernel GPU hoặc số batch inference. ML-Agents có thể batch nhiều agent cùng behavior.
- `Take Actions Between Decisions` làm action được áp dụng liên tục giữa hai lần model suy luận, nhưng số callbacks hành động khác số decisions.
- Nếu máy không giữ được real-time physics, decisions/s theo **đồng hồ thực** có thể thấp hơn.
- CPU, GPU, scene physics, 5 raycasts/agent, logging và rendering đều góp thời gian xử lý.
- Tỉ lệ suy luận giảm còn 1/5 **không chứng minh FPS tăng 5 lần**; performance phải đo trên target.
- Nếu chậm phản ứng với vật cản ở Decision Period 5, success rate có thể giảm. Hãy đánh giá **cả latency và gameplay quality**.

### Đo đúng hiệu năng

- Dùng Unity Profiler/SDK markers phù hợp để theo dõi **model inference duration**, batch size và main-thread cost.
- Đo **CPU frame time, GPU frame time, physics duration, sensor collection**, không chỉ FPS trung bình.
- Dùng Player release-like để kiểm chứng IL2CPP/runtime backend, đặc biệt thiết bị di động.
- Theo dõi allocation/GC, memory của model và assets; không gọi `Debug.Log` mỗi frame trong benchmark.
- So cùng số Agent, cùng camera/render pipeline và cùng scene conditions khi đổi inference device.
- GPU inference không tự động tốt hơn CPU với mô hình nhỏ hoặc batch thấp; phụ thuộc backend/platform.

## 16. Những khác biệt cần giữ ổn định khi đổi sân

Để đánh giá một chính sách đã huấn luyện, nên **giữ cố định những gì xác định nghĩa của nhiệm vụ**.

| Thành phần | Nên giữ | Có thể thay để kiểm thử generalization |
| --- | --- | --- |
| Action Spec | 2 continuous `drive/steer` | Không đổi nếu dùng cùng model |
| Vector Observation | 10 phần tử, đúng thứ tự/normalization | Có thể thay **giá trị thực tế** do sân thay |
| Ray geometry | Góc/tầm/cách chuẩn hóa theo contract | Thay vị trí vật cản trong tầm tia |
| Goal behavior | Trigger, tag, reward criterion | Đổi vị trí goal hợp lệ |
| Obstacle behavior | Collider/layer/tag | Đổi hình dạng, vị trí, số lượng |
| Agent physics | Kích thước, mass, friction, constraints | Chỉ đổi có chủ đích nếu muốn thử robustness to dynamics |
| Episode Max Step | Cùng budget trong so sánh trực tiếp | Có thể thêm sensitivity test riêng |
| Time.fixedDeltaTime | Cùng trong so sánh trực tiếp | Thử timestep robustness tách biệt |
| Inference model | **Cùng artifact/hash** trên A/V/C/D | Model khác là thí nghiệm khác |
| Reward/termination | Cùng tiêu chí goal/collision/timeout | Không nới quy tắc để nâng success test |
| Sampling | Định nghĩa và seeds rõ | Sân held-out có marker/layout mới |
| Logging | Cùng metric definition | Có thể thêm thiết bị/metadata, không đổi mẫu số |

**Domain randomization có mục đích**: nếu muốn robot chịu được đa dạng ma sát, tốc độ, vật cản hay độ trễ sensor, đưa biến thể vào **training distribution** rồi kiểm chứng trên một held-out distribution. Nhưng khi thay action/observation contract, cần train/xuất lại model, không chỉ đổi Inspector trong inference.

## 17. Đánh giá Heuristic, Random và ONNX theo cùng điều kiện

Một tỉ lệ thành công 57,5% có thể là tốt hoặc kém tùy độ khó của sân C. Để hiểu rõ, hãy dùng một số baseline:

1. **Heuristic Only:** người điều khiển bằng phím trong bài lab để xác minh sân có thể đi được và hệ vật lý hoạt động. Đây **không phải** một số liệu tự động tương đương policy vì kỹ năng người chơi khác nhau.
2. **Random policy:** action lấy ngẫu nhiên theo dải phù hợp, làm mức nền ngẫu nhiên. Random có thể chạm vật cản nhanh, không nên dùng nó thay “trần hiệu năng”.
3. **Rule-based controller:** ví dụ định hướng theo vector goal và né vật cản đơn giản, nếu đã có thì so cùng observation/action constraints.
4. **Previous trained model:** có thể so model v1/v2 theo cùng tập validation/held-out theo quy trình đánh giá có kiểm soát.
5. **Oracle/path planner:** nếu có bản đồ và thuật toán tìm đường, có thể ước lượng độ khó của các path; oracle dùng thêm thông tin nên không phải so sánh công bằng tuyệt đối.

### So công bằng

- Cùng danh sách kịch bản, spawn/goal, Max Step và môi trường physics.
- Cùng tiêu chí goal/collision/timeout và metric definition.
- Ghi Behavior Type/model ID, tránh lẫn Heuristic Only với Inference Only.
- Không chấm “thành công” khi robot được người thử **đẩy xuyên vật cản** hoặc dùng công cụ Editor Move.
- Nếu heuristic dùng input của con người, báo thiết bị/điều khiển và sample size; tránh tuyên bố model kém hơn “người trung bình” từ một người thử vài lượt.
- Khi dùng random baseline, cố định và ghi seed, không tái sử dụng test để chọn model theo cách che giấu data leakage.

## 18. Những lỗi phổ biến khi kéo model vào Behavior Parameters

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Ô Model không nhận file | Import không hợp lệ hoặc asset type/version khác | Xem Console, Unity/ML-Agents compatibility và model importer |
| Inference Only nhưng robot đứng yên | Model null, agent không nhận decisions, physics frozen | Kiểm tra Inspector, DecisionRequester và action callbacks |
| Observation mismatch warning/error | Vector size/stack/sensors khác training | Khôi phục contract và train lại nếu đã đổi kiến trúc |
| Model có actions sai | Continuous/discrete spec không khớp | Đối chiếu ONNX provenance và Behavior Parameters |
| Robot quay liên tục | Dữ liệu ray/local direction/action mapping sai | Log quan sát chọn lọc trong QA, so semantic order |
| Mọi ray = 1 | Obstacle LayerMask = Nothing hoặc ray không trúng Collider | Sửa layer/tag/collider và ray origin |
| Robot xuyên vật cản | Physics layers/Collision Matrix, tốc độ/quá bước | Kiểm tra Collider, Rigidbody, Fixed Timestep |
| Robot đứng sát Goal nhưng không thành công | Trigger thiếu, tag Goal sai, collider geometry | OnTriggerEnter và reward rule |
| Thử ở sân test nhưng vẫn dùng mô hình heuristic | Behavior Type chưa chuyển Inference Only | Chụp Inspector và manifest |
| Policy tốt trên A nhưng fail C/D | Generalization gap hoặc môi trường mới không khả thi | Test path feasibility, training coverage và sensors |
| Mô hình chạy trong Editor nhưng không trong Player | Model import/package/IL2CPP/inference backend mismatch | Build QA, logs/symbols, package support |
| FPS giảm mạnh khi nhiều Agent | Inference requests, raycasts, rendering | Profiler, batching/Decision Period, model/runtime |
| Evaluation 100% bất thường | Scenario repeated, goal overlap spawn, code skip tests | Audit scenario bank và episode outcomes |
| Tỉ lệ thay đổi giữa các lượt thử | Random seed, physics nondeterminism, build khác | Cố định config và báo variability |
| Một vài scenario kẹt vô hạn | Max Step chưa đặt hoặc evaluation reset không đúng | Cấu hình Max Step, xác minh timeout |
| Summary không có đủ episode | Recorder disabled, Agent không kết thúc, process dừng | Kiểm tra toggle, Max Step và runtime logs |
| Trainer không nhận Behavior Name | Trainer config key khác `RoverPolicy` | Đối chiếu tên behavior và training process |
| ONNX model cũ nhưng file trùng tên | Artifact overwrite/không lưu checksum | Model ID + checksum trong build manifest |
| Goal thay vị trí nhưng ray/test lệch | Marker/physics sync/reference khác | Validate scenario geometry và reset |
| Inference ra action khác giữa CPU/GPU | Backend precision/implementation khác | So kết quả theo tolerance và game outcomes |

### Trình tự chẩn đoán để tiết kiệm công sức

1. **Mô hình đúng chưa?** model ID/checksum và import log.
2. **Behavior đúng chưa?** Inference Only, Model field, 10 observations, 2 actions, 1 stack.
3. **Agent có nhận quyết định không?** DecisionRequester/RequestDecision, `OnActionReceived`.
4. **Physics có phản hồi không?** kiểm tra bằng Heuristic Only.
5. **Observations có đúng nghĩa không?** local direction, velocities, rays, masks và normalization.
6. **Episode có thể hoàn thành không?** valid spawn/goal, trigger/collision, Max Step.
7. **Sân C có thực sự held-out không?** phân phối layout, seed và marker list.
8. **Metric có đúng không?** mỗi episode một outcome, sample size, repeated scenarios.
9. **Chỉ sau đó** bàn về retraining hoặc thay architecture/policy.

## 19. Kiểm thử Player build, packaging và vận hành model

Cùng một prefab chạy inference ở Editor chưa đủ để đảm bảo bản phát hành sử dụng đúng model.

### Checklist đóng gói

- Model được **serialized reference** từ Behavior Parameters của prefab trong scene hoặc qua Addressables/content pipeline hợp lệ.
- Nếu load model từ xa, runtime backend và đường model loading có hỗ trợ đúng cách; không giả định file ONNX tùy ý ở remote URL tự thành model asset.
- `Behavior Type` đúng với môi trường QA/release, không vô tình gửi trainer communication hoặc dùng heuristic.
- Không phát hành script/editor-only utilities có `UnityEditor` vào Player.
- ML-Agents/inference backend packages tương thích target, IL2CPP và scripting backend.
- Native dependencies, permissions và graphics/inference device settings phù hợp.
- Model được version cùng build ID/content revision, có checksum để truy vết.
- Cấu hình scene, prefab và physics tương đương môi trường đánh giá.
- Không gửi dữ liệu riêng tư/credentials trong observation logs hoặc evaluation artifact.
- Thử performance với **đúng số agents hoạt động đồng thời** dự kiến, không chỉ một robot.

### Cẩn trọng khi cập nhật model sau phát hành

Nếu một model được phân phối qua Addressables hoặc hệ remote content được hỗ trợ, **mô hình mới vẫn phải tương thích contract**: 10 vector obs, 2 continuous actions, cùng semantic ordering và package/runtime ops. Đổi observation spec hoặc code physics có thể đòi hỏi **Player update**.

Model v2 có success tốt hơn ở sân C nhưng kém ở sân A hoặc tiêu thụ RAM vượt ngân sách trên Android vẫn cần đánh giá regression. Không thay `RoverPolicy.onnx` bằng một file mới rồi giữ nguyên model ID/build provenance.

## 20. Ma trận kiểm thử ML-01 đến ML-30

Dùng `RoverAgent` có 10 quan sát, 2 continuous actions, `RoverScenarioBank`, Goal trigger và tường với Tag/Layer `Obstacle`. Chỉ chấm **PASS / FAIL / BLOCKED / NOT RUN** khi có bằng chứng đúng môi trường. Các thử nghiệm cố tình tạo lỗi cấu hình phải làm trên **QA scene/prefab clone**, không ghi đè release artifacts.

| Mã | Kiểm thử | Điều kiện đạt |
| --- | --- | --- |
| **ML-01** | Ghi provenance và checksum của model ONNX | Đúng run ID, Behavior Name, version và model ID |
| **ML-02** | Import ONNX vào Unity | Importer thành công, không unsupported op |
| **ML-03** | Behavior Parameters có Model | Không null, trỏ đúng model |
| **ML-04** | Chọn `Inference Only` | Không chạy heuristic/trainer |
| **ML-05** | Vector Observation Size = 10 | Đúng số phần tử mỗi CollectObservations |
| **ML-06** | Observation semantic order | Direction, distance, velocity, rays đúng thứ tự |
| **ML-07** | Stacked Vectors = 1, không thêm sensors | Input spec giống training |
| **ML-08** | Continuous Actions = 2, Discrete = 0 | Đúng `drive` và `steer` |
| **ML-09** | Decision Requester chạy | Có decisions/actions theo lịch |
| **ML-10** | Heuristic Only kiểm tra physics | Robot đi/đổi hướng đúng với input, ghi riêng |
| **ML-11** | Spawn reset vị trí/góc/velocity | Không giữ trạng thái episode cũ |
| **ML-12** | Goal trigger và Obstacle collision | Goal reward/EndEpisode đúng, crash không xảy ra |
| **ML-13** | Max Step timeout | Không treo vô hạn, recorder ghi outcome |
| **ML-14** | Ray obstacle mask đúng | Ray có khả năng thấy cả tường/obstacles theo thiết kế |
| **ML-15** | Sân A/B với model inference | Kết quả gần baseline đã định |
| **ML-16** | Sân V validation | Có report độc lập, không dùng để train trực tiếp |
| **ML-17** | Sân C held-out mới | Không trùng geometry train; đủ ca và outcomes |
| **ML-18** | Sân D held-out mới | Ghi riêng layout-specific failures |
| **ML-19** | Scenario bank có valid markers | Không spawn trong tường/goal, goal có thể tới |
| **ML-20** | Lặp scenario bank theo seed | Đếm số scenario độc lập và số lần repeat |
| **ML-21** | Success/collision/timeout tổng đúng | Tổng outcomes khớp episodes |
| **ML-22** | Episode recorder dừng ghi sau N | Không nhân đôi outcome, không mất summary |
| **ML-23** | Thử sai observation order trong QA clone | Phát hiện policy suy giảm/mismatch quy ước |
| **ML-24** | Thử bỏ model và sai Action Spec trong QA clone | Có lỗi rõ và quay lại config đúng |
| **ML-25** | Compare heuristic/random/model | Cùng scenarios, test protocol và metrics |
| **ML-26** | Decision Period 1 vs 5 | Đo quality và decisions/s, không suy FPS |
| **ML-27** | CPU/GPU inference nếu hỗ trợ | Kết quả và performance có ghi backend |
| **ML-28** | Release-like Player x64 | Có model inference, không Editor-only dependencies |
| **ML-29** | Player trên thiết bị di động được hỗ trợ | Memory, frame time, inference backend và success |
| **ML-30** | Rollout model/version manifest và regression | Không đưa model mới lên release mà thiếu QA |

**Đừng đánh PASS ML-28/29 chỉ vì scene chạy trong Editor.** Nếu chưa có Android/iOS device, backend phù hợp hoặc trainer/export artifact thật, phải ghi **BLOCKED / NOT RUN**. Một mô hình chỉ có 23/40 goal trên sân C không tự động đạt release gate; ngưỡng phải được xác định theo gameplay và mức rủi ro của dự án.

### Bằng chứng mỗi thử nghiệm nên lưu

- Model ID/checksum và đường ONNX asset trong project.
- Unity/ML-Agents/Python trainer versions, source revision.
- Behavior Name, Vector Observation Size, Stacked Vectors, sensor list, Action Spec.
- Behavior Type và Inference Device ở thời điểm thử.
- Decision Period, Take Actions Between Decisions, Fixed Timestep, Max Step.
- Arena layout ID, scenario IDs, seed và cách chọn tập train/validation/test.
- Goal/collision/timeout counts, số steps và reward definition.
- Player build ID, thiết bị/OS/graphics API, Profiler/Memory metrics.
- Ảnh/video lỗi hoặc logs đã lọc, không đưa secrets/PII vào evidence.

## 21. Bài tập tổng hợp

### Tình huống GAME_UNITY

Nhóm phát triển game 3D đã train một robot bằng ML-Agents để đi qua vật cản tới Goal. Agent có **10 vector observations**: 2 hướng mục tiêu local, 1 khoảng cách, 2 vận tốc local và 5 ray distances. Model xuất là `RoverPolicy.onnx`, Behavior Name `RoverPolicy`, **Continuous Actions = 2**, không có discrete branches và `Stacked Vectors = 1`. Mô hình được huấn luyện trên sân A và B. Sân V được dùng để chọn checkpoint; sân C và D **chưa được dùng trong bất kỳ quyết định train/tune nào**.

Nhóm dự định gắn model vào Behavior Parameters, chọn Inference Only và chạy 40 tình huống hợp lệ cho mỗi sân. Số liệu **giả định**:

| Arena | Episodes | Goal | Failure |
| --- | ---: | ---: | ---: |
| A | 40 | 36 | 4 |
| V | 40 | 30 | 10 |
| C | 40 | 23 | 17 |
| D | 40 | 19 | 21 |

Một bước Fixed Timestep = `0,02 s`; khi chạy 60 agents với Decision Period = 1 thì mỗi agent yêu cầu một decision/physics step. Nhóm đang cân nhắc Decision Period = 5 để giảm chi phí suy luận. Hệ raycast mẫu dùng 5 tia, chiều dài `5 m`, LayerMask Obstacle. Đầu ra đích được tính bằng goal trigger.

### Nhiệm vụ

1. Giải thích sự khác nhau giữa **checkpoint trainer**, ONNX và Model field trong Unity.
2. Liệt kê các trường trong `Behavior Parameters` phải đối chiếu trước khi chạy Inference Only.
3. Tại sao 10 phần tử observation đúng kích thước vẫn có thể sai semantics?
4. Nêu chức năng của `Decision Requester` và tác dụng của `Take Actions Between Decisions`.
5. Cấu hình `RoverScenarioBank` cho training và held-out evaluation.
6. Giải thích vì sao chỉ đổi seed spawn trên chính sân A chưa hẳn là sân C chưa từng thấy.
7. Thiết kế thử nghiệm khả năng đi được của sân C mà **không dùng kết quả để chọn model**.
8. Tính success rate của A, V, C và D.
9. Tính generalization gap **theo điểm phần trăm** giữa A và C.
10. Tính tỉ lệ giảm tương đối giữa A và C, phân biệt với điểm phần trăm.
11. Gộp C và D theo đúng số episode, tính tỉ lệ chung.
12. Nêu lý do không thể gọi một tỉ lệ trên 40 episode là kết luận ổn định cho mọi sân.
13. Tính agent decisions/s lý thuyết ở 60 agents, 50 physics steps/s, Decision Period = 1.
14. Tính tương tự khi Decision Period = 5, nêu hai giới hạn của phép ước lượng.
15. Thử lỡ thêm `RayPerceptionSensor3D` vào GameObject mà không train lại; điều gì có thể xảy ra?
16. Thiết kế case khi obstacleMask trống: dấu hiệu nào giúp phân biệt lỗi sensor với overfitting?
17. Giải thích vì sao không nên tăng `Max Step` trên sân C chỉ để có tỉ lệ thành công “đẹp”.
18. Đề xuất ba metric khác ngoài success rate để kiểm tra một model trước release.
19. Chọn ít nhất 15 ca trong ML-01–ML-30, ghi setup, input, expected, actual và evidence.
20. Nếu sau khi thấy sân C thất bại, nhóm retrain để cải thiện trên C, cần tổ chức tập validation/test như thế nào cho lần chấm cuối?

## 22. Đáp án tự đối chiếu

### A. Cấu hình inference chuẩn

Trong `Behavior Parameters`:

- `Behavior Name = RoverPolicy`.
- Model gán đúng `RoverPolicy.onnx` đã import, có model ID/checksum.
- `Behavior Type = Inference Only`.
- Vector Observation Size = **10** và Stacked Vectors = **1**.
- Continuous Actions = **2**, Discrete Branches = **0**.
- Không thêm sensor ngoài những gì model đã train.
- Decision Requester theo chính sách training (khởi đầu **Decision Period 1** cho bài lab).
- Không có trainer/script override và Rigidbody/physics/collider đúng.

Đúng hình dạng thôi chưa đủ: thứ tự, local coordinate, ray angles, layer mask và normalization phải giữ nguyên.

### B. Success rate theo từng sân

\[
A=\frac{36}{40}=90\%
\]

\[
V=\frac{30}{40}=75\%
\]

\[
C=\frac{23}{40}=57{,}5\%
\]

\[
D=\frac{19}{40}=47{,}5\%
\]

### C. Gap theo điểm phần trăm

\[
90-57{,}5=32{,}5
\]

**Gap = 32,5 điểm phần trăm**.

Nếu tính giảm tương đối so với A:

\[
\frac{32{,}5}{90}\times100\%
\approx36{,}11\%
\]

Không dùng hai đại lượng này thay nhau.

### D. Tỉ lệ gộp C và D

\[
Success_{C+D}=\frac{23+19}{40+40}
=\frac{42}{80}
=52{,}5\%
\]

Đừng ẩn đi việc sân D chỉ đạt 47,5%.

### E. Tải decisions lý thuyết

Với timestep 0,02 s, có `1/0,02 = 50` physics steps/s mô phỏng.

- Period 1: `60 × 50 = 3.000` agent decisions/s.
- Period 5: `60 × 50 / 5 = 600` agent decisions/s.

Đây không phải số batches inference hay FPS và không bảo đảm game chạy real-time ở tải đó. Cần đo với Profiler/Player trên target.

### F. Thế nào là unseen test thật?

Sân C/D cần bố cục vật cản và tình huống **không dùng để cập nhật weights hoặc chọn/tune checkpoint**, có hợp đồng quan sát–hành động tương đương và đường tới goal hợp lệ. Nếu đã điều chỉnh chính sách theo kết quả sân C, chuyển C thành **validation/development set** và tạo **held-out test mới** cho lần đánh giá cuối.

### G. Khi nào nên train lại?

Sau khi kiểm tra model đúng, observation/action cùng nghĩa, scene physics, raycast, scenario validity và log không lỗi. Nếu chính sách vẫn suy giảm trên unseen geometry, có thể tăng training layout diversity, domain randomization, sửa reward shaping hoặc observation coverage. Nhưng mỗi thay đổi cần **train run/model ID mới** và evaluation độc lập; không “giấu” kết quả test cũ.

### H. Release gate không thể chỉ dựa vào một chỉ số

Cần success/collision/timeout theo sân và độ khó, số bước/latency, model inference time, CPU/GPU frame time, memory, behavior trên thiết bị đích và mức rủi ro gameplay. Không có Android Player hoặc model thực thì **không đánh PASS** các ca tương ứng.

## 23. Ghi nhớ

- **ONNX là chính sách đã xuất**, không phải trainer đang chạy; Unity dùng nó qua Model field và runtime inference tương thích.
- **Gắn mô hình vào Behavior Parameters phải giữ đúng hợp đồng observation/action**, bao gồm cả ý nghĩa, thứ tự, normalization và sensors.
- **Inference Only** phù hợp để thử mô hình cố định; `Heuristic Only` chỉ kiểm tra control/physics, không phải performance của policy.
- **Vector observations = 10** của lab gồm 2 hướng, 1 khoảng cách, 2 vận tốc và 5 raycasts; Continuous Actions = 2.
- **Decision Requester và Max Step** ảnh hưởng hành vi và tần suất gọi model; hãy giữ cấu hình đúng lúc so sánh.
- **Sân chưa dùng để huấn luyện phải khác phân phối có ý nghĩa**, không chỉ đổi tên scene hoặc chạy lại cùng marker.
- **Training, validation, held-out test có vai trò khác nhau**; không tune trên held-out rồi tiếp tục gọi đó là test độc lập.
- **Số kịch bản độc lập quan trọng hơn số lượt lặp**; báo rõ seed, scenario IDs và cách chọn mẫu.
- **Success rate, collision, timeout, steps, reward, latency, memory** đều cần xem; một model có reward cao vẫn có thể chơi kém.
- **Đừng nhầm integration failure với generalization failure**: kiểm tra import/model field, behavior spec, ray masks, Rigidbody, trigger và Player logs trước khi train lại.
- **CPU/GPU inference, batching và fixed timestep** phải được đo; 3.000 decisions/s lý thuyết không đồng nghĩa 3.000 kernel launches hay FPS.
- **Player build cần gói đúng model/inference runtime**, test IL2CPP/platform/backend và thiết bị thật trước phát hành.
- **Model, scene và cấu hình kiểm thử phải có provenance**: run ID, checksum, Unity/package versions, arena ID và build ID.
- **Nếu thay đổi observation/action schema hoặc code điều khiển**, hãy train và xuất lại model tương ứng, không trông chờ ONNX cũ tự thích nghi.

Câu hỏi quyết định của bài **GAME_UNITY** là: **“Mô hình ONNX đã được gắn vào Behavior Parameters với đúng hợp đồng quan sát–hành động, và chúng ta có bằng chứng độc lập rằng chính sách vẫn đi tới đích trên sân chưa được dùng để huấn luyện, với chi phí suy luận chấp nhận được trên thiết bị đích không?”** Chỉ khi có cả hai nhóm bằng chứng — **tích hợp đúng** và **tổng quát hóa thực sự** — một mô hình ML-Agents mới đủ cơ sở để chuyển từ kết quả huấn luyện sang hành vi gameplay đáng tin cậy.
