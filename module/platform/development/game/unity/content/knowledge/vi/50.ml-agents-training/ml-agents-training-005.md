# Phân biệt kết thúc do tới đích, ra ngoài sân và hết số bước cho phép trong Unity ML-Agents

## 1. Tình huống: cả ba lần reset đều giống nhau, nhưng không cùng ý nghĩa

Trong **MiniRunner Training Arena**, một GameObject hình cầu đóng vai trò **Agent**. Agent quan sát vị trí tương đối của đích và chọn hướng di chuyển trên sân hình vuông. Mỗi lượt huấn luyện (*episode*) bắt đầu từ vị trí giữa sân, kết thúc trong một trong ba trường hợp:

1. **Tới đích**: Agent chạm vùng đích hợp lệ → hoàn thành nhiệm vụ.
2. **Ra ngoài sân**: Agent vượt giới hạn an toàn → thất bại thực sự.
3. **Hết số bước**: Agent chưa tới đích, cũng chưa ra ngoài, nhưng đã dùng hết ngân sách tương tác → dừng để không huấn luyện mãi một lượt.

Cả ba đều có thể khiến Unity gọi `OnEpisodeBegin()` để tạo lượt tiếp theo. Nếu chỉ nhìn Agent bất ngờ trở lại điểm xuất phát, ta rất dễ cho rằng ba trường hợp giống nhau. **Trong học tăng cường, cách đánh dấu kết thúc ảnh hưởng cách thuật toán xử lý phần thưởng và trạng thái cuối**, vì vậy phải phân biệt từ lúc thiết kế môi trường.

Bài thuộc chương **Huấn luyện với ML-Agents** của module **GAME_UNITY**. Unity không chỉ dựng cảnh, GameObject và prefab bằng C#/MonoBehaviour mà còn mô phỏng vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm thử trên thiết bị đích. Với ML-Agents, chúng ta bổ sung lớp **Agent–Observation–Action–Reward–Episode** để tạo dữ liệu huấn luyện từ gameplay Unity. Chủ đề hôm nay tập trung vào **ba nguyên nhân kết thúc episode**, không phải cách viết toàn bộ thuật toán PPO.

### Bạn sẽ thực hiện được

- Giải thích khác nhau giữa **terminal thành công**, **terminal thất bại** và **truncation/interruption do giới hạn bước**.
- Sử dụng `EndEpisode()`, `EpisodeInterrupted()` và `MaxStep` đúng vai trò.
- Xác định thứ tự ưu tiên khi đích, biên sân và giới hạn bước xảy ra gần như đồng thời.
- Viết `Agent` C# hoàn chỉnh cho sân phẳng, giới hạn bước **chỉ được quản lý một nơi**.
- Reset Transform, mục tiêu và mọi biến đếm trong `OnEpisodeBegin()`, tránh phạt/thưởng hai lần.
- Ghi log nguyên nhân, bước và reward; tính tỷ lệ thành công, vượt biên, timeout mà không trộn các episode.
- Tạo test cho classifier, test thủ công và ma trận tình huống để đối chiếu log với dữ liệu trainer.

**Phạm vi phiên bản:** Mã sử dụng các API công khai `Unity.MLAgents.Agent`, `Unity.MLAgents.Actuators.ActionBuffers` và `Unity.MLAgents.Sensors.VectorSensor` có trong ML-Agents Toolkit hiện đại. Phiên bản package Unity/`mlagents-learn` cần **tương thích nhau theo release notes của bộ đang cài**; không mặc định một package version cụ thể là “mới nhất” trong mọi project.

## 2. Thuật ngữ: terminal khác interruption

| Tình huống | Trạng thái môi trường | Lý do nghiệp vụ | ML-Agents API nên dùng | Cờ interrupted gửi cho trainer |
| --- | --- | --- | --- | --- |
| **Goal** | Bài toán đã hoàn thành | Agent tới đích | `AddReward(+1f); EndEpisode();` | **false** |
| **OutOfBounds** | Không thể tiếp tục lượt đó | Agent ra ngoài sân | `AddReward(-1f); EndEpisode();` | **false** |
| **StepLimit** | Chưa có kết quả dứt khoát; ngân sách hữu hạn | Hết bước cho phép | `EpisodeInterrupted();` | **true** |

`EndEpisode()` đánh dấu episode kết thúc theo điều kiện nhiệm vụ (thành công **hoặc** thất bại). `EpisodeInterrupted()` cũng bắt đầu lượt mới, nhưng đánh dấu episode bị **ngắt khi lẽ ra còn có thể tiếp tục**. Tài liệu API Unity mô tả hai method có kết quả reset tương tự, **khác hiệu ứng khi huấn luyện**. `MaxStep > 0` là giới hạn tích hợp của Agent: khi đến số bước quy định, ML-Agents tự kết thúc lượt vì max step, thay vì báo thành công hay thất bại thông thường.

Ở Python Low-Level API, một `TerminalStep` có `interrupted`; chính cờ này là bằng chứng trainer thấy episode bị ngắt. **Không** định nghĩa timeout bằng `EndEpisode()` chỉ vì GameObject đã reset giống nhau; nó sẽ gửi tín hiệu terminal thay vì interruption. Việc có nên gán thêm **penalty timeout** phụ thuộc mục tiêu thưởng của dự án; **không tự mặc định timeout = out-of-bounds**.

### 2.1. Hiểu bằng ví dụ

Giả sử Agent ở gần đích sau 199 quyết định nhưng chưa chạm, ngân sách tối đa 200. Nếu dừng ở 200:

- **Goal?** Không, vì chưa vào vùng đích.
- **OutOfBounds?** Không, vì vẫn đứng trong sân.
- **Timeout?** Có, nhưng nếu được thêm thời gian nó **có thể** tới đích.
- **API:** `EpisodeInterrupted()`, ghi `reason=StepLimit` và `interrupted=true`.

Ngược lại, khi Agent đã rơi khỏi sân, không thể coi đó là timeout chỉ vì rơi vào quyết định cuối; nó là thất bại nhiệm vụ. Phần 4 xây một quy tắc **ưu tiên kết quả quan sát được trước budget**, tránh làm bẩn thống kê.

### 2.2. Sơ đồ vòng đời

```text
OnEpisodeBegin() → Reset position/velocity/goal/step counter
       │
       ▼
CollectObservations() → Model/Trainer chooses action
       │
       ▼
OnActionReceived() → Move → Count step → Evaluate reason
       │
       ├── ReachedGoal  → Reward +1 → EndEpisode()
       ├── OutOfBounds  → Reward -1 → EndEpisode()
       ├── StepLimit    → no terminal bonus → EpisodeInterrupted()
       └── None         → Continue next decision
                              │
              Every end ─────┘
                    ▼
             OnEpisodeBegin()
```

**Chú ý:** trong môi trường nhiều Agent hoặc nhóm cooperative, kết thúc có thể dùng `SimpleMultiAgentGroup.EndGroupEpisode()` / `GroupEpisodeInterrupted()`. Bài này chỉ có **một Agent độc lập**; không tự gọi `EndEpisode()` cho từng thành viên rồi mong cả đội reset đồng bộ.

## 3. Dựng sân, Agent và cấu hình quyết định

### 3.1. Scene thực hành

```text
TrainingArena.unity
└── ArenaRoot
    ├── Floor (Plane / MeshRenderer, 8 × 8 units giả định)
    ├── AgentSphere (Agent, Behavior Parameters, Decision Requester)
    ├── GoalCube (Transform / visual mesh)
    ├── BorderGizmo (visual only)
    └── TrainingCamera / Lighting
```

**Lab 2D trên mặt XZ**: sân giới hạn theo tâm là `-4 ≤ x ≤ 4` và `-4 ≤ z ≤ 4` trong **local space của ArenaRoot**; Y không được dùng để xác định ra ngoài sân. Agent và Goal là **hai con trực tiếp cùng ArenaRoot**, vì vậy `transform.localPosition` và `goal.localPosition` cùng hệ trục. Một luật Goal đặt vùng đích là hình tròn bán kính `0,35 unit` trên mặt XZ. Người học có thể thay bằng trigger collider khi tích hợp với hệ vật lý, nhưng ví dụ cốt lõi sẽ kiểm bằng tọa độ để mọi nhánh kết thúc có thể test tất định.

| Thành phần | Cấu hình ví dụ | Tại sao |
| --- | --- | --- |
| `AgentSphere` | Component script `ArenaRunnerAgent : Agent` | Định nghĩa observation/action/reward/terminal |
| `Behavior Parameters` | Behavior Name `ArenaRunner`; vector observation space size **5**; Continuous Actions **2** | Nhận vị trí và phần ngân sách còn lại, xuất hướng X/Z |
| `Decision Requester` | Decision Period **1** | Một lần `OnActionReceived` tương ứng một quyết định của lab |
| `Max Step` trên Agent | **0** trong ví dụ chính | **Không dùng cùng lúc** với bộ đếm giới hạn thủ công |
| Script `_decisionLimit` | **200** | Khi đếm đến 200 và chưa goal/out → `EpisodeInterrupted()` |
| `GoalCube` | Nằm trong biên, không chồng điểm spawn | Bài toán có thể học được |
| Mọi renderer/collider | Dùng để nhìn/test, không cần để classifier hoạt động | Không phụ thuộc collision order |

`MaxStep = 0` **không có nghĩa không giới hạn** trong bài này: ta quản lý giới hạn bằng `_decisionLimit=200` và luôn có đường `EpisodeInterrupted()`. Nếu bạn bỏ bộ đếm thủ công, phải dùng `MaxStep > 0` để tránh các episode không bao giờ kết thúc.

Trong lab, Agent di chuyển bằng cách đổi local Transform mỗi quyết định — **không mô phỏng lực Rigidbody** — để dễ kiểm kết quả tức thì. Khi nâng lên môi trường physics/CharacterController, phải chuyển đến cùng một nơi đánh giá sau khi solver cập nhật vị trí, tránh lỗi thứ tự callback. Đây là mô hình học thuật; không suy ra hiệu năng vật lý thực tế từ nó.

### 3.2. Các giá trị thưởng do nhóm đặt

| Event | Reward trong lab | Giải thích |
| --- | ---: | --- |
| Mỗi lần thực hiện một action | **-0,001** | Khuyến khích tới đích sớm |
| Chạm đích | **+1,0** | Terminal success |
| Vượt biên sân | **-1,0** | Terminal failure |
| Hết 200 quyết định | **0 terminal bonus** | Interruption, không giả làm thất bại |

Trong code, dùng `AddReward` để cộng terminal bonus vào penalty của bước cuối; không dùng `SetReward(-1f)` một cách vô ý vì nó **thay** reward của bước hiện tại. Reward cuối một episode là **tổng reward đã cộng**, không chỉ giá trị +1/-1 của thời điểm kết thúc.

Ví dụ goal ở bước 40: `40×(-0,001)+1 = 0,960`. Out ở bước 15: `15×(-0,001)−1 = -1,015`. Timeout ở bước 200: `200×(-0,001)+0 = -0,200`. Những con số này chỉ đúng với **reward schedule giả định** của bài và không có thưởng shaping khác.

## 4. Một nơi xác định lý do: ưu tiên ranh giới và đích trước thời hạn

### 4.1. Hàm phân loại thuần, dễ kiểm thử

Tạo mã dưới trong `Assets/Scripts/Training/EpisodeOutcomeRules.cs` của Unity project thực hành. Đây là code ví dụ **nằm trong bài Markdown**, không có file `.cs` nào được tạo trực tiếp trong module kiến thức.

```csharp
using UnityEngine;

namespace MiniRunner.Training
{
    public enum EpisodeOutcome
    {
        None = 0,
        ReachedGoal = 1,
        OutOfBounds = 2,
        StepLimit = 3
    }

    public static class EpisodeOutcomeRules
    {
        public static EpisodeOutcome Evaluate(
            Vector3 agentLocal,
            Vector3 goalLocal,
            float halfExtent,
            float goalRadius,
            int steps,
            int stepLimit)
        {
            // Quy ước: tọa độ đúng tại biên vẫn nằm trong sân.
            if (Mathf.Abs(agentLocal.x) > halfExtent ||
                Mathf.Abs(agentLocal.z) > halfExtent)
                return EpisodeOutcome.OutOfBounds;

            float dx = agentLocal.x - goalLocal.x;
            float dz = agentLocal.z - goalLocal.z;
            if (dx * dx + dz * dz <= goalRadius * goalRadius)
                return EpisodeOutcome.ReachedGoal;

            // Chỉ dùng khi người học tự quản lý step limit.
            if (stepLimit > 0 && steps >= stepLimit)
                return EpisodeOutcome.StepLimit;

            return EpisodeOutcome.None;
        }
    }
}
```

Thứ tự có ý nghĩa:

1. **Ra ngoài sân** ưu tiên cao nhất trong môi trường an toàn này: một Agent đã ra ngoài không được “ăn” thưởng Goal dù vị trí goal cấu hình lỗi ở bên ngoài.
2. **Tới đích** được tính trước StepLimit: nếu hoàn thành ngay tại bước 200 thì **success**, không bị đánh nhầm timeout.
3. **StepLimit** chỉ còn lại khi chưa có terminal kết thúc nào ở vị trí vừa cập nhật.

Đây là **quy ước thiết kế của MiniRunner**, không phải thứ tự bắt buộc của mọi môi trường ML-Agents. Một môi trường khác có thể dùng ưu tiên khác, nhưng phải được tài liệu hóa, test ở ranh giới và không thay lặng lẽ giữa các training runs.

### 4.2. Vị trí sát biên và sát goal

| Agent (x,z) | Goal (x,z) | Steps / limit | Expected |
| --- | --- | --- | --- |
| (0,0) | (0,1) | 10 / 200 | None |
| (0,0) | (0,0.3) | 10 / 200 | ReachedGoal vì 0,3 ≤ 0,35 |
| (4,0) | (0,0) | 20 / 200 | None vì đúng tại biên |
| (4.001,0) | (0,0) | 20 / 200 | OutOfBounds |
| (0,0) | (1,1) | 200 / 200 | StepLimit |
| (0,0) | (0,0.3) | 200 / 200 | ReachedGoal, ưu tiên Goal |
| (4.5,0) | (4.5,0) | 200 / 200 | OutOfBounds, ưu tiên biên |

**Đừng dựa vào so sánh vector 3D** khi game chỉ dùng XZ; thay đổi Y của mesh/collider khi nhảy có thể khiến một Goal ở cùng XZ bị bỏ qua hoặc kích hoạt sai. Nếu bài toán cần nhảy 3D thật, sửa mục tiêu và ranh giới cho phù hợp, thêm test cho Y.

## 5. Agent C# hoàn chỉnh: ghi đúng ba lý do kết thúc

Tạo `Assets/Scripts/Training/ArenaRunnerAgent.cs`, thêm lên GameObject `AgentSphere`, kéo `GoalCube` vào field `_goal`. Đảm bảo hai object là con trực tiếp của cùng ArenaRoot. Giữ `DecisionRequester.DecisionPeriod=1` và **`MaxStep=0`** cho code minh họa. 

```csharp
using System;
using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;

namespace MiniRunner.Training
{
    public sealed class ArenaRunnerAgent : Agent
    {
        [Header("Hai object cùng ArenaRoot/local space")]
        [SerializeField] private Transform _goal;

        [Header("Quy tắc lab")]
        [SerializeField, Min(0.1f)] private float _halfExtent = 4f;
        [SerializeField, Min(0.01f)] private float _goalRadius = 0.35f;
        [SerializeField, Min(0.01f)] private float _movePerDecision = 0.2f;
        [SerializeField, Min(1)] private int _decisionLimit = 200;
        [SerializeField] private int _randomSeed = 2026;
        [SerializeField] private bool _printEpisodeLogs = true;

        private System.Random _rng;
        private Vector3 _spawnLocal;
        private int _decisionsThisEpisode;
        private long _episodeOrdinal;
        private bool _terminalCommitted;

        public override void Initialize()
        {
            if (_goal == null)
                throw new InvalidOperationException(
                    "Chưa gán Goal Transform trong Inspector.");

            _rng = new System.Random(_randomSeed);
            _spawnLocal = transform.localPosition;

            // QUAN TRỌNG: chỉ một nguồn timeout.
            // Nếu dùng _decisionLimit, MaxStep phải bằng 0.
            MaxStep = 0;
        }

        public override void OnEpisodeBegin()
        {
            _episodeOrdinal++;
            _decisionsThisEpisode = 0;
            _terminalCommitted = false;

            // Reset Agent; không cộng/trừ reward ở đây.
            transform.localPosition = _spawnLocal;
            transform.localRotation = Quaternion.identity;

            // Goal thay đổi có thể tái lập nhờ seed cố định.
            // Spawn ở giữa; goal nằm sâu bên trong biên x/z.
            float sx = _rng.Next(0, 2) == 0 ? -1f : 1f;
            float x = sx * (2.0f + (float)_rng.NextDouble());
            float z = (float)(_rng.NextDouble() * 2.0 - 1.0);
            _goal.localPosition = new Vector3(
                x, _goal.localPosition.y, z);
        }

        public override void CollectObservations(VectorSensor sensor)
        {
            Vector3 p = transform.localPosition;
            Vector3 g = _goal.localPosition;
            // Chính xác 5 quan sát, luôn cùng thứ tự.
            sensor.AddObservation(p.x / _halfExtent);
            sensor.AddObservation(p.z / _halfExtent);
            sensor.AddObservation((g.x - p.x) / _halfExtent);
            sensor.AddObservation((g.z - p.z) / _halfExtent);
            sensor.AddObservation(
                1f - (_decisionsThisEpisode / (float)_decisionLimit));
        }

        public override void OnActionReceived(ActionBuffers actions)
        {
            if (_terminalCommitted) return;

            float ax = Mathf.Clamp(
                actions.ContinuousActions[0], -1f, 1f);
            float az = Mathf.Clamp(
                actions.ContinuousActions[1], -1f, 1f);
            Vector3 move = new Vector3(ax, 0f, az);
            if (move.sqrMagnitude > 1f) move.Normalize();

            // Lab transform-based: không dựa vào OnCollisionEnter.
            transform.localPosition += move * _movePerDecision;
            _decisionsThisEpisode++;
            AddReward(-0.001f);

            EpisodeOutcome reason = EpisodeOutcomeRules.Evaluate(
                transform.localPosition, _goal.localPosition,
                _halfExtent, _goalRadius,
                _decisionsThisEpisode, _decisionLimit);

            if (reason != EpisodeOutcome.None)
                CommitEndOnce(reason);
        }

        private void CommitEndOnce(EpisodeOutcome reason)
        {
            if (_terminalCommitted) return;
            _terminalCommitted = true;

            switch (reason)
            {
                case EpisodeOutcome.ReachedGoal:
                    AddReward(+1f);
                    break;
                case EpisodeOutcome.OutOfBounds:
                    AddReward(-1f);
                    break;
                case EpisodeOutcome.StepLimit:
                    // Không thưởng/phạt terminal khi chỉ hết budget.
                    break;
                default:
                    throw new ArgumentOutOfRangeException(
                        nameof(reason), reason, null);
            }

            bool interrupted = reason == EpisodeOutcome.StepLimit;
            float cumulative = GetCumulativeReward();

            // Stats Recorder gửi số liệu vào trainer/TensorBoard
            // khi có kết nối. Mỗi episode gửi 1 mẫu cho MỖI metric.
            var stats = Academy.Instance.StatsRecorder;
            stats.Add("Arena/ReachedGoal",
                reason == EpisodeOutcome.ReachedGoal ? 1f : 0f);
            stats.Add("Arena/OutOfBounds",
                reason == EpisodeOutcome.OutOfBounds ? 1f : 0f);
            stats.Add("Arena/StepLimit",
                reason == EpisodeOutcome.StepLimit ? 1f : 0f);
            stats.Add("Arena/EpisodeDecisions",
                _decisionsThisEpisode);

            if (_printEpisodeLogs)
                Debug.Log(
                    $"[EP_END] episode={_episodeOrdinal} " +
                    $"reason={reason} interrupted={interrupted} " +
                    $"decisions={_decisionsThisEpisode} " +
                    $"reward={cumulative:F3}");

            // Sau một trong hai hàm này, ML-Agents reset episode;
            // OnEpisodeBegin() chạy cho lượt mới.
            if (interrupted)
                EpisodeInterrupted();
            else
                EndEpisode();
        }
    }
}
```

### 5.1. Vì sao đoạn này phân biệt đúng?

- Goal/OutOfBounds đi qua **`EndEpisode()`**, còn StepLimit qua **`EpisodeInterrupted()`**. Không phạt timeout như thất bại rơi khỏi sân.
- `_terminalCommitted` được đặt **trước** khi cộng terminal reward và gọi API kết thúc, chống code trong cùng episode ghi hai lần; `OnEpisodeBegin` reset cờ cho episode sau.
- `EpisodeOutcomeRules.Evaluate` chỉ chạy **một lần**, theo một thứ tự, tránh hai callback cạnh tranh ở frame cuối.
- `_decisionsThisEpisode` tăng **một lần mỗi `OnActionReceived`**. Với Decision Period 1, đây là số quyết định trong lab; không sử dụng `Time.deltaTime` hoặc `Time.timeSinceLevelLoad` để đo “số bước”.
- `GetCumulativeReward()` được đọc **trước** `EndEpisode/EpisodeInterrupted` vì reset sau đó có thể đưa reward về 0.
- Mỗi episode gửi ba chỉ số 0/1 **và** episode length vào `StatsRecorder`; từ đó phân tích tỷ lệ thực sự chứ không chỉ nhìn mean reward.
- Dùng `System.Random` với seed cố định để tạo chuỗi goal có thể lặp lại giữa các runs trên cùng thiết lập; **không** seed lại y hệt mỗi `OnEpisodeBegin` vì sẽ tạo mãi một goal.

### 5.2. Những giới hạn cố ý của lab

Đây là **môi trường training tối giản**. `transform.localPosition += move` cập nhật tức thì để classifier kiểm được kết quả ngay. Game dùng Rigidbody/CharacterController không nên dịch chuyển Transform như vậy thay vì tuân theo physics solver. Với Rigidbody thật, dùng `Rigidbody.MovePosition` hoặc lực đúng FixedUpdate, phát hiện sự kiện sau physics update và đưa các cờ đó vào **một bộ quyết định kết thúc tập trung**.

Không thêm một `OnTriggerEnter` gọi `EndEpisode` riêng và một `Update` khác gọi `EpisodeInterrupted` mà không đồng bộ; đó là cách dễ nhất để reset/ghi reward hai lần. Khi cần callbacks vật lý, chỉ **ghi nhận candidate events** rồi giải quyết tại một thời điểm cố định, kiểm cờ episode ID.

## 6. MaxStep tích hợp hay giới hạn thủ công: chọn một trong hai

ML-Agents có `Agent.MaxStep` (Max Step trong Inspector); giá trị **> 0** giới hạn độ dài episode, **0** nghĩa là không có giới hạn do chính trường này. Khi tới giới hạn, framework tự đánh dấu episode hết bước và reset; trong Python `TerminalStep.interrupted` có thể cho thấy tình huống này. Ngược lại, `EpisodeInterrupted()` cho phép script chủ động khai báo một sự ngắt khi còn khả năng tiếp tục.

| Phương án | Thiết lập | Khi hết bước | Cách thống kê |
| --- | --- | --- | --- |
| **A — Built-in** | `MaxStep=200`, **không viết** manual `_decisionCount>=200` để kết thúc | Framework tự giới hạn episode | Đọc `TerminalStep.interrupted`/trainer, hoặc instrument theo lifecycle có kiểm tra |
| **B — Manual (lab này)** | `MaxStep=0`, `_decisionLimit=200` | `EpisodeInterrupted()` từ `CommitEndOnce` | Log chính xác `reason=StepLimit`/stats trong C# |
| **C — Cả hai cùng bật** | `MaxStep=200` **và** script cũng tự ngắt ở 200 | Dễ tranh thứ tự reset và khó phân loại | **Không dùng** |
| **D — Cả hai tắt** | `MaxStep=0` và không có manual limit | Episode có thể chạy vô hạn khi Agent lạc | **Không phù hợp lab** |

Trong phương án **A**, do `OnEpisodeBegin()` chỉ là callback **lượt mới**, không được tự gán “mọi reset không có Goal log = Timeout”: reset còn xảy ra do disable Agent, external environment reset hoặc lỗi logic. Nếu cần thống kê nguyên nhân chính xác cho mọi episode, phương án B với một nơi ghi lý do và bộ đếm riêng thường dễ đối chiếu hơn.

**Điểm tinh tế về số bước:** `Agent.StepCount` là số bước của agent theo ML-Agents; `Academy.Instance.StepCount`/`TotalStepCount` là bộ đếm khác ở phạm vi môi trường. Khi Decision Period không phải 1, số lần gọi `OnActionReceived` có thể không trùng số lần nhận quyết định mới (do hành động cũ được lặp). Vì vậy lab **cố định Decision Period = 1**, ghi rõ `_decisionsThisEpisode` đang đếm **các lần gọi OnActionReceived**, và không lẫn với số physics frames hay số giây. Nếu thay decision period, cần sửa định nghĩa, đơn vị và test/budget tương ứng.

## 7. Reset đúng thứ cần reset, không làm mất dấu vết lượt cũ

`OnEpisodeBegin` là nơi đưa môi trường về trạng thái hợp lệ cho episode mới:

- **Agent transform**: vị trí, hướng quay, vận tốc và angular velocity nếu có Rigidbody.
- **Goal transform**: được đặt lại ở vị trí hợp lệ, không chồng Agent, có thể random hóa bằng seed.
- **Gameplay state**: cờ “đã ăn goal”, các trigger tạm, mạng sống/HP nếu liên quan, vật thể tương tác, cooldown, camera/visual marker.
- **Episode state**: `_decisionsThisEpisode = 0`, `_terminalCommitted = false`, ID/ordinal của lượt.
- **Reward state**: framework quản lý cumulative reward theo episode; không tự gọi `SetReward(0)` sau khi đã kết thúc rồi tưởng vẫn còn tổng reward cũ.

Với Rigidbody trong lab mở rộng, việc reset `position/rotation` mà quên `linearVelocity/angularVelocity` sẽ khiến Agent **vừa reset đã trượt/rơi** và bị tính false OutOfBounds. Khi reset collider/trigger giữa physics callbacks, tránh nhận lại event của episode trước vào episode mới; có thể tạm tắt sensor, đặt vật thể, `Physics.SyncTransforms()` khi cần rồi kích hoạt lại theo một protocol thống nhất.

### 7.1. Không ghi “kết quả episode trước” trong `OnEpisodeBegin`

Đoạn sai điển hình:

```csharp
public override void OnEpisodeBegin()
{
    // SAI: không biết reset do Goal, Out, MaxStep hay external reset.
    Debug.Log("timeout");
    transform.position = Vector3.zero;
}
```

Ghi lý do trong `CommitEndOnce` **trước lúc gọi kết thúc**, hoặc đọc `TerminalStep.interrupted` từ Python và kết hợp event logs phù hợp. Giữ `episodeOrdinal`, `reason`, `steps`, `reward` và `build/training run ID` để không ghép hai logs của hai lần reset khác nhau.

## 8. Kiểm thử luật kết thúc bằng Unity Test Framework

Vì `EpisodeOutcomeRules.Evaluate` không gọi `EndEpisode` và không phụ thuộc Scene, có thể test nhanh bằng **EditMode tests**. Tạo `Assets/Tests/Editor/EpisodeOutcomeRulesTests.cs`, đặt trong assembly dành cho Unity Test Framework/NUnit.

```csharp
using MiniRunner.Training;
using NUnit.Framework;
using UnityEngine;

public sealed class EpisodeOutcomeRulesTests
{
    private const float Half = 4f;
    private const float Radius = 0.35f;
    private const int Limit = 200;

    private static EpisodeOutcome Decide(
        float x, float z, float gx, float gz, int steps)
    {
        return EpisodeOutcomeRules.Evaluate(
            new Vector3(x, 0f, z),
            new Vector3(gx, 0f, gz),
            Half, Radius, steps, Limit);
    }

    [Test]
    public void StandingInsideBeforeLimitDoesNotFinish()
    {
        Assert.AreEqual(EpisodeOutcome.None,
            Decide(0f, 0f, 1f, 1f, 199));
    }

    [Test]
    public void ReachingGoalFinishesAsSuccess()
    {
        Assert.AreEqual(EpisodeOutcome.ReachedGoal,
            Decide(0f, 0f, 0.3f, 0f, 17));
    }

    [Test]
    public void LeavingBoundaryFinishesAsFailure()
    {
        Assert.AreEqual(EpisodeOutcome.OutOfBounds,
            Decide(4.01f, 0f, 0f, 0f, 18));
    }

    [Test]
    public void ExactlyOnBoundaryIsStillInside()
    {
        Assert.AreEqual(EpisodeOutcome.None,
            Decide(4f, 0f, 0f, 0f, 18));
    }

    [Test]
    public void StayingInsideAtLimitIsInterrupted()
    {
        Assert.AreEqual(EpisodeOutcome.StepLimit,
            Decide(0f, 0f, 1f, 1f, 200));
    }

    [Test]
    public void GoalOnLastStepWinsOverStepLimit()
    {
        Assert.AreEqual(EpisodeOutcome.ReachedGoal,
            Decide(0f, 0f, 0.2f, 0f, 200));
    }

    [Test]
    public void OutsideWinsEvenIfGoalIsBadlyPlacedOutside()
    {
        Assert.AreEqual(EpisodeOutcome.OutOfBounds,
            Decide(4.5f, 0f, 4.5f, 0f, 200));
    }
}
```

**Đây là test classifier, không phải test toàn bộ ML-Agents:** Nó bảo vệ ưu tiên outcome, ranh giới và thời hạn nhưng không xác minh xem `EndEpisode`/`EpisodeInterrupted` có được gọi đúng trong Scene, Agent có đủ observations, hay trainer Python có đọc được interruption. Vì vậy vẫn cần **PlayMode/Player smoke test và đọc trainer outputs**.

### 8.1. Test tích hợp bằng ba đường đi chủ động

Trong Unity Editor:

1. Đặt **Behavior Parameters → Behavior Type = Heuristic Only** nếu bạn đã viết `Heuristic` phù hợp thiết lập Input Handling, hoặc **Default** khi có trainer/model điều khiển. Đừng dùng `Heuristic Only` mà không viết `Heuristic`: mặc định không có điều khiển có ích.
2. Chạy episode với goal ở gần vị trí spawn, hướng Agent đi tới goal; log phải có **`ReachedGoal interrupted=False`** và reset.
3. Hướng Agent đi về phía rìa; log phải có **`OutOfBounds interrupted=False`**.
4. Cho action bằng 0 hoặc đưa Agent đi vòng trong biên tới đủ 200 lần gọi `OnActionReceived`; log phải có **`StepLimit interrupted=True`**, không có terminal bonus -1.
5. Lặp từng ca và xác nhận **một `[EP_END]` cho mỗi lần `OnEpisodeBegin` của episode hoàn thành**, không có một episode bị ghi hai kết quả.

Nếu cần điều khiển thủ công bằng Input System mới, bạn có thể thêm một `Heuristic(in ActionBuffers actionsOut)` để đọc `Keyboard.current`, **khi project đã cài `com.unity.inputsystem`**. Nếu không cài, đoạn này không nên phụ thuộc package để tránh lỗi compile. Trong automation, có thể chạy `BehaviorType.Default` kết nối trainer hoặc dùng scripted test harness gửi action tương thích; **không gọi thủ công `OnEpisodeBegin()`** để mô phỏng terminal như thể framework đã gửi dữ liệu.

### 8.2. Kiểm tra reset và thời gian

Đừng đồng nhất hai biến:

- `_decisionsThisEpisode` đếm **số lần xử lý action** trong bộ giới hạn của lab.
- `Time.fixedDeltaTime` (mặc định nhiều project là 0,02 s nhưng tùy setting) là bước mô phỏng vật lý; khi Academy/DecisionRequester có nhịp khác, **200 decision steps không nhất thiết = 4 giây thực**.

Ví dụ nếu mỗi decision chính xác tương ứng một FixedUpdate với `fixedDeltaTime=0,02 s`, 200 quyết định tương đương **4,0 giây mô phỏng**. Nếu Decision Period = 5, nhận một decision mỗi 5 fixed frames thì **cách đếm decision và action phải được định nghĩa lại**; đừng tự nhân 200×5 mà quên việc `Take Actions Between Decisions` có thể gọi lại action cũ. Khi tăng `Time.timeScale` trong training để mô phỏng nhanh, **thời gian ngoài đời thực không tăng cùng tỷ lệ**.

## 9. Đọc log, StatsRecorder và TerminalStep đúng nghĩa

### 9.1. Log mẫu cho ba episode độc lập

```text
[EP_END] episode=101 reason=ReachedGoal interrupted=False
         decisions=40 reward=0.960
[EP_END] episode=102 reason=OutOfBounds interrupted=False
         decisions=15 reward=-1.015
[EP_END] episode=103 reason=StepLimit interrupted=True
         decisions=200 reward=-0.200
```

Những log trên là **dữ liệu mô phỏng để học**, không phải kết quả chạy Unity thật. Khi thu log production/training, thêm `runId`/seed/config hash, version model, worker index và build ID; không trộn episode=101 từ **hai** runs khác nhau. Với nhiều Agent cùng lúc, dùng `agentInstanceId` hoặc environment instance ID bên cạnh episode ordinal.

**Cách diễn giải:**

- `reason=ReachedGoal`: hoàn thành được mục tiêu; reward không nhất thiết đúng +1 vì đã có step penalty.
- `reason=OutOfBounds`: thất bại thực sự; reward thường âm theo schedule.
- `reason=StepLimit`: tới hạn step budget; reward có thể âm do penalty từng bước, nhưng **không** được suy nó là một lần rơi khỏi sân.
- `interrupted=True`: lý do kỹ thuật mà trainer nhận về thời hạn; không phải đồng nghĩa “đã chiến thắng” hoặc “môi trường bị crash”.

### 9.2. StatsRecorder không tự phát hiện nguyên nhân

`Academy.Instance.StatsRecorder.Add("Arena/ReachedGoal", 1f hoặc 0f)` ở đoạn code **phải được gọi một lần cho mỗi episode**. Nếu ghi cả ba indicator 0/1 mỗi lần:

\[
P(\mathrm{goal}) \approx \operatorname{mean}(I_\mathrm{goal}),
\quad
P(\mathrm{out}) \approx \operatorname{mean}(I_\mathrm{out}),
\quad
P(\mathrm{limit}) \approx \operatorname{mean}(I_\mathrm{limit})
\]

với tất cả episode được ghi đủ và nhất quán. Theo cách tổng hợp của StatsRecorder/trainer, giá trị trên dashboard thường là các thống kê trong **summary window**, không phải đếm lifetime tuyệt đối. Nếu nhiều worker đẩy dữ liệu không đồng nhất hoặc một số episode không ghi, tỷ lệ có thể sai; với báo cáo chốt, phân tích log/CSV có episode ID và lý do rõ ràng.

**Không dùng duy nhất mean cumulative reward** để suy độ thành công: một policy đạt đích chậm có thể có reward trung bình tương tự một policy timeout nhiều nhưng có shaping dương; cần tách outcome ratio, episode length và reward cùng lúc.

### 9.3. Cờ `interrupted` trong Python ML-Agents

Ở Low-Level API, khi một Agent kết thúc episode, thông tin xuất hiện trong `TerminalSteps`; `TerminalStep.interrupted` là boolean cho biết interruption (ví dụ max step). Nó không tự nói rõ terminal bình thường là **Goal** hay **OutOfBounds**: hai trường hợp đều `interrupted=false`, nên phải có **log/metric outcome riêng ở môi trường Unity** hoặc truyền signal thích hợp theo contract.

```python
# Pseudocode minh họa ý nghĩa; không phải pipeline đầy đủ.
decision_steps, terminal_steps = env.get_steps(behavior_name)
for agent_id in terminal_steps.agent_id:
    terminal = terminal_steps[agent_id]
    if terminal.interrupted:
        print("Episode truncated: timeout/budget")
    else:
        print("Episode terminal: kiểm thêm Goal/OutOfBounds")
```

Không kết luận “terminal với reward dương là Goal” nếu reward shaping có thể tạo reward dương trong một episode OutOfBounds. Phân biệt **cờ trainer** với **nguyên nhân nghiệp vụ**: cờ là terminal/interrupted, còn nghiệp vụ là ReachedGoal/OutOfBounds/StepLimit.

## 10. Huấn luyện: chọn ngưỡng hợp lý và kiểm kết quả

### 10.1. Cấu hình trainer minh họa

Ví dụ cấu hình PPO **trong bài**, cần kiểm schema với phiên bản `mlagents-learn` đang cài:

```yaml
behaviors:
  ArenaRunner:
    trainer_type: ppo
    hyperparameters:
      batch_size: 1024
      buffer_size: 10240
      learning_rate: 3.0e-4
      beta: 5.0e-3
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
    max_steps: 300000
    time_horizon: 64
    summary_freq: 10000
```

Chạy từ môi trường Python **đúng phiên bản đã cài và tương thích** với package Unity:

```bash
# Dùng đường dẫn tới YAML training config bạn tự tạo.
mlagents-learn config/arena_ppo.yaml --run-id=arena_end_v1
# Sau khi trainer báo đang chờ Unity environment,
# mở scene TrainingArena và bấm Play.
```

Với một bản Player đã build làm môi trường training, các lệnh có thể có `--env=...` và `--num-envs`; mỗi instance cần seed/environment ID và đảm bảo không có gameplay không liên quan ảnh hưởng observations. **Không dùng `max_steps: 300000` trong trainer để thay cho episode limit 200**:

| Tham số | Cấp độ | Ý nghĩa |
| --- | --- | --- |
| `_decisionLimit=200` | Một episode của một Agent | Khi chưa kết thúc thì gọi `EpisodeInterrupted()` ở bước giới hạn |
| `Agent.MaxStep` | Giới hạn episode tự động của ML-Agents | Trong lab **đặt 0**, không đè với manual |
| Trainer `max_steps: 300000` | Ngân sách **huấn luyện tổng thể** của một behavior | Quy định dừng training run; không phải episode length |
| `time_horizon: 64` | Độ dài đoạn kinh nghiệm trainer thu để cập nhật | Không phải điều kiện `EndEpisode` và không reset scene |

**Sai phổ biến:** thấy trainer `max_steps=300000` rồi tuyên bố mỗi lượt được 300.000 bước. Nó là giới hạn toàn chương trình huấn luyện cho behavior theo trainer, trong khi episode của bài tối đa 200 action calls.

### 10.2. Cách chọn step limit thay vì phỏng đoán

Giả sử Heuristic/reference policy có các lượt đến đích trong **35–85** quyết định; nếu đặt limit = 50 thì nhiều hành vi hợp lệ sẽ bị truncation trước khi hoàn tất, làm tỷ lệ timeout cao **không phải vì model lười**. Nếu đặt = 5000, Agent đi vòng mãi sẽ tiêu tốn dữ liệu/CPU mà không tạo terminal signal hữu ích.

Quy trình thực tế:

1. Dùng Heuristic hoặc policy baseline để đo **phân phối** số quyết định đến đích cho nhiều seed và vị trí Goal.
2. Chọn ngưỡng phù hợp với độ khó và hiệu suất huấn luyện; đây là **quy tắc sản phẩm**, không có số “MaxStep đúng cho Unity”.
3. Giữ ngưỡng nhất quán khi so sánh mô hình A/B; nếu đổi, phải ghi version environment/config và báo lại số liệu theo từng ngưỡng.
4. Thống kê **goal rate**, **out-of-bounds rate**, **timeout rate**, chiều dài episode theo outcome, cumulative reward và thời gian huấn luyện.
5. Test thêm seed chưa dùng trong training, device/platform thực tế nếu policy dùng cho gameplay phát hành.

**Tránh Reward Hacking:** Nếu Agent nhận reward vì đứng yên hoặc lặp vòng mà ít bị phạt hơn đi ra biên, nó có thể học cách **chờ timeout** thay vì theo đuổi đích. Điều chỉnh reward schedule, observations, điều kiện kết thúc và độ khó bằng bằng chứng; không sửa thành `EndEpisode(-1)` cho mọi timeout để che triệu chứng.

## 11. Số liệu thực hành: tính tỷ lệ mà không trộn terminal và timeout

Trong một đợt đánh giá giả định, cố định seed set, limit=200, Behavior=`ArenaRunner` và chạy **100 episode hoàn tất**:

| Outcome | Số episode | Số quyết định trung bình trong nhóm | Reward trung bình nhóm |
| --- | ---: | ---: | ---: |
| ReachedGoal | 62 | 75 | 0,925 |
| OutOfBounds | 23 | 38 | -1,038 |
| StepLimit | 15 | 200 | -0,200 |
| **Tổng** | **100** | — | — |

Tính riêng:

\[
\mathrm{GoalRate}=62/100=62\%,\quad
\mathrm{OutRate}=23/100=23\%,\quad
\mathrm{TimeoutRate}=15/100=15\%.
\]

Tổng bằng `62+23+15=100` khi một episode có đúng **một kết quả cuối**. Trung bình số quyết định theo bảng:

\[
\overline{L}=(62\times75 + 23\times38 + 15\times200)/100
=85{,}24\ \text{decisions}.
\]

Với 85 **terminal thật** (Goal+Out), tỷ lệ thành công **trong nhóm terminal** là `62/(62+23)≈72,94%`. Con số **72,94%** trả lời câu hỏi *“trong số các lượt đã có kết quả thắng/thua, bao nhiêu lượt thắng?”*, **không** thay thế **GoalRate trên tất cả episodes = 62%**. Báo cáo model cần ghi rõ mẫu số để tránh đưa ra một tỷ lệ thắng nghe có vẻ cao hơn thực tế.

### 11.1. Đọc trung bình reward trong bảng

Trong lab này, reward khi Goal ở `L` bước là `1−0,001L`; với `L=75` → `0,925`. Out với `L=38` là `-1−0,038=-1,038`. Timeout `L=200` là `-0,200`. Nếu số quan sát không khớp công thức, kiểm tra có ai gọi `AddReward` ngoài `ArenaRunnerAgent` hoặc terminal bị ghi hai lần.

**So sánh A/B:** Model A Goal 62%, Out 23%, Timeout 15%; Model B Goal 70%, Out 10%, Timeout 20%. B tăng thành công và giảm rơi, nhưng timeout **tăng**; không kết luận “B tốt hơn mọi mặt” nếu thời gian chờ ảnh hưởng UX. Phải xem thêm episode length, distribution theo seed/độ khó và confidence interval khi mẫu nhỏ.

## 12. Lab kiểm thử ba nguyên nhân trên một scene

### 12.1. Chuẩn bị

1. Trong Unity project, cài ML-Agents package và tạo `TrainingArena.unity` với ArenaRoot, AgentSphere, GoalCube và Camera.
2. Thêm `EpisodeOutcomeRules.cs` và `ArenaRunnerAgent.cs` như phần 4–5; gán GoalCube vào field `_goal` trong Inspector. Đặt Agent tại local (0,0,0).
3. Đặt `Behavior Parameters`: Behavior Name `ArenaRunner`, **Vector Observation Space Size=5**, Continuous Actions=2, không có discrete actions. Nếu thêm sensor component khác, kiểm tổng observation spec với network model.
4. Thêm `Decision Requester`: **Decision Period=1** để đếm action calls rõ ràng; không tự gọi `RequestDecision()` song song từ script khác.
5. Bảo đảm **Max Step = 0** (script `Initialize()` cũng thiết lập 0); `_decisionLimit=200`.
6. Bật `_printEpisodeLogs` để quan sát training smoke; với hàng nghìn agents ở production training, tắt log chi tiết để tránh ảnh hưởng CPU/I/O.
7. Chạy EditMode tests cho `EpisodeOutcomeRules` trước. Sau đó dùng trainer kết nối Editor hoặc Behavior Heuristic có code, đọc log ba kết quả.
8. Đổi seed để kiểm tính tổng quát, giữ các tham số reward/limit cố định khi so sánh các bản model.

### 12.2. Ma trận 20 ca chấp nhận

| Ca | Dữ kiện/động tác | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Agent và Goal cách xa, steps=1 | `None`, không reset |
| T02 | Vào vùng Goal radius 0,35 trước hạn | `ReachedGoal`, reward +1 bonus, `EndEpisode` |
| T03 | Agent local x=4, đúng biên | Chưa OutOfBounds |
| T04 | Agent local x=4,001 | `OutOfBounds`, reward -1 bonus, `EndEpisode` |
| T05 | Agent local z=-4,001 | `OutOfBounds` bất kể x |
| T06 | Agent không di chuyển, steps=199 | Chưa timeout |
| T07 | Agent không di chuyển, steps=200 | `StepLimit`, `EpisodeInterrupted` |
| T08 | Tới Goal đúng bước 200 | Goal ưu tiên timeout |
| T09 | Ra ngoài đúng bước 200 | OutOfBounds ưu tiên timeout |
| T10 | Goal vô tình đặt ngoài sân, Agent ở ngoài | OutOfBounds ưu tiên Goal, phát hiện config sai |
| T11 | Mỗi step AddReward(-0,001), Goal bước 40 | Cumulative reward ≈0,960 |
| T12 | OutOfBounds bước 15 | Cumulative reward ≈-1,015 |
| T13 | StepLimit 200 bước | Cumulative reward ≈-0,200, interrupted true |
| T14 | Cùng episode có hai sự kiện trong một nhịp | Chỉ một `[EP_END]`, một reset |
| T15 | `OnEpisodeBegin` sau Goal | Step counter=0, Goal/Agent reset, trạng thái terminal xóa |
| T16 | Bật `MaxStep=200` cùng manual limit | Test cấu hình **FAIL**, sửa để chỉ một giới hạn |
| T17 | Không có Goal và không có giới hạn nào | Test cấu hình **FAIL**, cảnh báo endless episode |
| T18 | Decision Period đổi từ 1 sang 5 | Kiểm lại đơn vị budget; không tự coi 200 calls = 200 decisions |
| T19 | Python `TerminalStep.interrupted` ở StepLimit | true; Goal/Out terminal là false |
| T20 | Chạy 100 episodes, gom outcome | Tổng Goal+Out+StepLimit=100, không đếm double |

**Chú ý T16/T17:** Trong code mục 5, `MaxStep=0` được gán ở `Initialize()` để chống cấu hình nhầm trên Inspector. T16 là kiểm thử **trạng thái cấu hình thiết kế** (ví dụ trong một biến thể đã bỏ assignment), chứ không phải kết luận script mẫu hiện tại sẽ chạy với cả hai limits bật.

### 12.3. Phép thử quan trọng trên giới hạn bước

**C1 — Không hành động:** Khi `ContinuousActions[0]=ContinuousActions[1]=0`, Agent không đổi vị trí; tới bước thứ **200**, nếu Goal không chồng vị trí xuất phát, classifier trả StepLimit. Log `interrupted=True`.

**C2 — Thành công ở hạn cuối:** Giả định Agent vừa di chuyển chạm Goal ở action call thứ 200. Vì Evaluate kiểm Goal **trước** StepLimit, log phải là `ReachedGoal interrupted=False`.

**C3 — Thất bại ở hạn cuối:** Giả định Agent vượt x=4,001 cùng ở action thứ 200. Vì Evaluate kiểm Out **trước** StepLimit, log là `OutOfBounds interrupted=False`.

Ba ca này có thể tự test bằng hàm thuần mà không phụ thuộc lịch FixedUpdate. Khi môi trường chuyển sang Rigidbody thật, phải viết lại PlayMode test có physics timestep để xác nhận **thời điểm phân loại chính xác**; Unit test của classifier không chứng minh callback physics sẽ được gọi đúng.

### 12.4. Điều kiện nghiệm thu lab

- Có **đúng một** trong ba outcome cho mỗi episode kết thúc.
- Goal/Out được đánh dấu terminal, StepLimit được đánh dấu interrupted; không dùng `EndEpisode()` cho timeout do budget.
- `_decisionLimit` không bị kích hoạt đồng thời với built-in `MaxStep > 0`.
- `OnEpisodeBegin` đưa Agent/Goal/step count về trạng thái hợp lệ, không làm mất log episode vừa kết thúc.
- Reward và số bước khớp công thức giả định; không có reward lặp hoặc counter bị reset giữa lúc đang ghi.
- Trainer/evaluation reports phân biệt ba nhóm, có run ID, config, version, seed, không dùng mean reward để giả tỷ lệ goal.
- Trong bản môi trường hoàn chỉnh có Rigidbody/Collider, kiểm thêm physics timing, transform reset và frame-rate/FixedUpdate consistency.

## 13. Bài tập tình huống và tính toán

### Đề bài — tự giải trước

1. Agent chạm Goal ở bước **40**, không ra ngoài sân. Nêu outcome, hàm kết thúc và cumulative reward nếu mỗi bước -0,001, terminal Goal +1.
2. Agent vượt biên ở bước **15**, không chạm Goal. Nêu outcome, `interrupted` và cumulative reward với cùng schedule.
3. Agent vẫn đứng trong sân, không chạm Goal, tới **bước 200/200**. Nêu outcome, API, cờ interrupted và cumulative reward.
4. Agent chạm Goal **đúng action thứ 200**. Theo luật ưu tiên bài này là Goal hay StepLimit? Vì sao?
5. Agent ở x=4,5, Goal cũng được đặt nhầm x=4,5 tại bước 200. Theo classifier, outcome nào được ghi?
6. Người học đặt `Agent.MaxStep=200` nhưng code cũng dùng `_decisionLimit=200` để gọi `EpisodeInterrupted()`. Cách sửa đúng? Nêu hai lựa chọn.
7. Trong YAML trainer, `max_steps: 300000`, `time_horizon: 64`; trong Agent `_decisionLimit=200`. Một episode có thể kéo dài 300.000 bước không?
8. Trong 100 episode, có **50 Goal, 30 OutOfBounds, 20 StepLimit**. Tính ba tỷ lệ theo tất cả episodes và tỷ lệ Goal **trong các terminal thật**.
9. Một tập 40 episode có 20 Goal trung bình 30 bước, 10 Out trung bình 15 bước, 10 StepLimit mỗi lượt 200 bước. Tính mean episode length toàn tập.
10. Nếu `Decision Period=5` và `Take Actions Between Decisions` bật, bộ đếm `OnActionReceived` có thể không tương đương số quyết định mới như thế nào?
11. Nếu đổi step limit từ **200** sang **150** và giữ step penalty -0,001, một lượt chỉ timeout sau đúng 150 action calls nhận cumulative reward nào?
12. Trong log chỉ ghi `OnEpisodeBegin()`, có 120 lần reset nhưng không có reason. Có thể tuyên bố bao nhiêu lượt timeout không? Đề xuất bổ sung log/metric tối thiểu.

### Tự đối chiếu

- **1:** `ReachedGoal`; `EndEpisode()`, `interrupted=false`; reward `1−40×0,001=0,960`.
- **2:** `OutOfBounds`; `EndEpisode()`, `interrupted=false`; reward `-1−15×0,001=-1,015`.
- **3:** `StepLimit`; `EpisodeInterrupted()`, `interrupted=true`; reward `-200×0,001=-0,200`, không cộng terminal -1.
- **4:** **Goal**. Trình tự classifier kiểm Goal trước `steps>=limit`; completion hợp lệ ở bước cuối không bị coi là timeout.
- **5:** **OutOfBounds**. Biên sân được kiểm đầu tiên, goal ngoài sân không được công nhận thành công.
- **6:** Chọn **(A)** dùng built-in `MaxStep=200` và **bỏ** manual terminate, phân loại timeout từ trainer; hoặc **(B)** đặt `MaxStep=0` và dùng manual limit 200 gọi `EpisodeInterrupted()`, như lab. Không bật đồng thời cả hai.
- **7:** **Không**. `max_steps` là budget training run; `time_horizon` là độ dài rollout segment/trajectory buffer; giới hạn một episode của lab là **200 action calls** theo code.
- **8:** Goal rate **50%**, Out rate **30%**, Timeout rate **20%** theo 100 episodes. Terminal-only Goal rate `50/(50+30)=62,5%`; phải ghi rõ mẫu số khác.
- **9:** `(20×30+10×15+10×200)/40=2750/40=68,75` bước/episode.
- **10:** Một decision có thể được lặp action trong các frame khác; `OnActionReceived` có thể được gọi nhiều lần cho một quyết định policy mới. Phải cố định Decision Period hoặc đổi cách đếm để đo **decision count** đúng định nghĩa.
- **11:** `-150×0,001=-0,150`, không tự cộng -1; các điều kiện Goal/Out vẫn có thể kết thúc sớm hơn.
- **12:** **Không thể kết luận số timeout** từ số reset. Cần log `runId`, `episodeId`, `reason`, `steps`, `reward` và `interrupted` **trước `EndEpisode/EpisodeInterrupted`**, hoặc đọc `TerminalStep.interrupted` kết hợp tín hiệu Goal/Out.

## 14. Troubleshooting: các nhầm lẫn làm sai dữ liệu huấn luyện

| Triệu chứng | Khả năng gây ra | Cách khắc phục |
| --- | --- | --- |
| Agent luôn reset sau vài khung hình | Spawn ngoài biên, goal chồng spawn, velocity chưa reset | Kiểm Inspector spawn, boundary/goal, Rigidbody state |
| Timeout bị đếm như thất bại ra ngoài | Dùng `EndEpisode()` hoặc `AddReward(-1)` cho mọi giới hạn | Dùng `EpisodeInterrupted()`, reason StepLimit |
| Goal cuối bước bị ghi timeout | Kiểm `steps>=limit` trước Goal | Kiểm terminal thật trước StepLimit |
| Rơi đúng biên bị ghi out | So sánh `>=halfExtent` thay `>halfExtent` | Xác định quy ước biên và unit test |
| Hai `[EP_END]` cho một lượt | Callback Goal/Out/Limit đều kết thúc độc lập | `CommitEndOnce`, chỉ một nơi phân loại |
| Không có tập terminal, mean reward NaN | Episode không giới hạn hoặc không bao giờ End | Bật MaxStep hoặc manual limit, kiểm Done |
| Reward cao bất thường | `AddReward(+1)` lặp nhiều khung hình | Chỉ thưởng terminal một lần trước reset |
| Cumulative reward sau reset bằng 0 | Đọc `GetCumulativeReward()` trong `OnEpisodeBegin` | Đọc trước API kết thúc |
| Agent học đứng yên chờ hết bước | Reward shaping và penalty yếu/lệch | Phân tích Goal/Out/Timeout, chỉnh reward/obs/curriculum |
| Tỷ lệ thắng báo 75% nhưng goal thực chỉ 62% | Chia goal cho terminal-only, bỏ timeout khỏi mẫu số | Ghi định nghĩa denominator trên dashboard |
| MaxStep được thiết lập mà timeout log không có | Built-in reset không qua `CommitEndOnce` | Dùng `TerminalStep.interrupted` hoặc chỉ manual policy |
| `MaxStep=0` và không có manual cap | Agent tiếp tục mãi, không có episode mới | Đặt giới hạn hữu hạn cho training |
| Decision Period thay đổi làm khác thời gian | Nhầm số action calls với policy decisions/FixedUpdate | Cố định period, điều chỉnh counter theo action cadence |
| Agent vừa reset lại đi ra biên | Vận tốc/trigger event cũ không reset | Dọn dynamics và sự kiện cũ theo episode ID |
| Goal/Out callback chạy cùng frame | Event order không xác định | Tập trung arbitration, có ưu tiên rõ |
| Màn training khác build Player | Physics timestep/input/quality khác | Test đúng Unity build và target, lưu config |
| Python không kết nối được scene | Behavior name, package version hoặc trainer chưa sẵn | Khóa package/trainer, kiểm Console/log và Behavior Parameters |
| StatsRecorder có ba tỷ lệ không cộng thành 100% | Một số episode thiếu metric, window khác nhau, multiple workers | Mỗi episode gửi đủ 0/1 và đối chiếu raw log |
| `Heuristic Only` không có action | Chưa triển khai `Heuristic` phù hợp Input System | Dùng trainer/model hoặc viết Heuristic có kiểm thử |

## 15. Tổng kết và tài liệu Unity chính thức

Trong bài này, **nguyên nhân kết thúc là một phần của dữ liệu huấn luyện**, không chỉ là animation reset trên màn hình:

1. **Tới đích** → `ReachedGoal` → bonus dương → `EndEpisode()` (**terminal**).
2. **Ra ngoài sân** → `OutOfBounds` → phạt âm → `EndEpisode()` (**terminal**).
3. **Hết số bước nhưng vẫn có thể chơi** → `StepLimit` → `EpisodeInterrupted()` (**interruption/truncation**).
4. **Chọn một nguồn giới hạn:** `MaxStep>0` do ML-Agents tự quản lý **hoặc** `MaxStep=0` với manual counter và `EpisodeInterrupted()`. Không dùng cả hai cạnh tranh.
5. **Phân loại tập trung** theo thứ tự đã công bố, khóa một kết quả mỗi episode, ghi reward/steps/reason **trước reset**.
6. **Reset toàn bộ trạng thái thực hành** trong `OnEpisodeBegin`, đặc biệt velocity/collider/trigger khi dùng physics.
7. **Đánh giá cả ba tỷ lệ** Goal/Out/Timeout và episode length, không suy tỷ lệ Goal từ mean reward hay trộn terminal-only với all-episode denominator.
8. **Kiểm trên môi trường thực** và theo dõi package/trainer/Decision Period/seed/config để kết quả tái lập được.

### Nguồn Unity ML-Agents chính thức

- [Unity ML-Agents Toolkit — Create a New Learning Environment (Goal / fall / timeout)](https://unity-technologies.github.io/ml-agents/Learning-Environment-Create-New/)
- [Unity ML-Agents Toolkit — Agents, rewards, episodes, cooperative groups](https://unity-technologies.github.io/ml-agents/Learning-Environment-Design-Agents/)
- [Unity ML-Agents Agent — EndEpisode API](https://docs.unity.cn/Packages/com.unity.ml-agents@3.0/api/Unity.MLAgents.Agent.EndEpisode.html)
- [Unity ML-Agents Agent — EpisodeInterrupted API](https://docs.unity.cn/Packages/com.unity.ml-agents@3.0/api/Unity.MLAgents.Agent.EpisodeInterrupted.html)
- [Unity ML-Agents Agent — MaxStep, StepCount and callbacks](https://docs.unity.cn/Packages/com.unity.ml-agents@3.0/api/Unity.MLAgents.Agent.html)
- [Unity ML-Agents Toolkit — Python Low-Level API: TerminalStep.interrupted](https://unity-technologies.github.io/ml-agents/Python-LLAPI-Documentation/)
- [Unity ML-Agents Toolkit — Training configuration: max_steps vs time_horizon](https://unity-technologies.github.io/ml-agents/Training-Configuration-File/)
- [Unity ML-Agents Toolkit — Training workflow](https://unity-technologies.github.io/ml-agents/Training-ML-Agents/)
- [Unity ML-Agents Toolkit — Environment design and StatsRecorder](https://unity-technologies.github.io/ml-agents/Learning-Environment-Design/)
- [Unity ML-Agents Toolkit — Repository and package documentation](https://github.com/Unity-Technologies/ml-agents)
