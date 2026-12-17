# Phân bổ nhịp cập nhật AI theo mức quan trọng

## Mục tiêu học tập

Trong một game Unity có 150 NPC, không phải mọi nhân vật đều cần **nhìn, ra quyết định và tính lại đường đi ở mỗi frame**. Kẻ địch sắp tấn công Player cần phản ứng nhanh; người gác ở cách xa hàng trăm mét thường chỉ cần kiểm tra thưa hơn. Nếu toàn bộ AI chạy cùng một khối xử lý nặng trong `Update`, những frame có nhiều NPC có thể gây tụt FPS, đặc biệt trên thiết bị di động.

Bài thuộc chương **AI và điều hướng** của module **GAME_UNITY**. Trọng tâm là tối ưu các hành vi AI viết bằng C# và `MonoBehaviour`, phối hợp scene/prefab, NavMesh, hoạt ảnh, vật lý, âm thanh và đo hiệu năng trên thiết bị đích mà **không làm mất tính đúng đắn của gameplay**.

Sau bài học, bạn có thể:

1. Tách **nhịp cảm biến, ra quyết định và yêu cầu tính đường** khỏi phần vận động/va chạm phải được xử lý đều đặn.
2. Phân nhóm NPC theo **tầm quan trọng đối với gameplay**, không chỉ theo việc có nằm trong khung hình hay không.
3. Thiết kế một **AI scheduler** điều phối số lần quyết định và số yêu cầu đường đi trong mỗi frame.
4. Dàn đều lần cập nhật, tránh tất cả NPC cùng xử lý một frame, đồng thời có cơ chế tránh bỏ đói NPC ít quan trọng.
5. Dùng `NavMeshAgent.SetDestination` và `pathPending` đúng ngữ nghĩa, không nhầm việc giảm tần suất quyết định với tắt toàn bộ điều hướng.
6. Đo mức giảm chi phí bằng Unity Profiler và kiểm thử độ trễ phản ứng, đường đi, thay đổi ưu tiên, scene unload và object pooling.

**Ý chính:** giảm **tần suất các công việc tốn kém khi chúng chưa cần thiết**, không giảm mọi loại cập nhật một cách mù quáng. Va chạm gây sát thương, sự kiện chết, hủy đối tượng và những quy tắc gameplay bắt buộc vẫn phải được xử lý kịp thời.

---

## 1. Không phải mọi công việc AI đều cần chạy mỗi frame

Một NPC có thể thực hiện nhiều nhóm công việc với tần suất khác nhau:

| Nhóm | Ví dụ | Nhịp thường phù hợp |
| --- | --- | --- |
| **An toàn và sự kiện tức thời** | Nhận damage, phát hiện chết, xác nhận trúng đòn, kích hoạt trạng thái báo động. | Theo **event/physics callback**; không đợi một tick AI thưa. |
| **Cảm biến** | Kiểm tra khoảng cách, góc nhìn, raycast line-of-sight, nghe tiếng động. | Định kỳ theo mức quan trọng; tác động khẩn cấp có thể báo qua event. |
| **Quyết định** | FSM/Behaviour Tree chọn Patrol, Chase, Search, Attack. | Theo nhịp ưu tiên; có thể 5–10 Hz cho NPC quan trọng, thấp hơn cho NPC xa. |
| **Yêu cầu đường đi** | `NavMeshAgent.SetDestination` khi Player di chuyển hoặc đường cũ không hợp lệ. | Có **ngưỡng thay đổi vị trí** và giới hạn tần suất riêng. |
| **Di chuyển và tránh va chạm** | NavMeshAgent đi theo đường, physics giải quyết contact. | Hệ thống simulation của Unity tiếp tục hoạt động theo thiết kế; không tự động dừng vì bỏ qua AI decision. |
| **Hiển thị/animation** | Cập nhật Animator, VFX, LookAt, audio, UI. | Có thể có chính sách LOD riêng, nhưng phải giữ tính đúng của pose/gameplay. |

### Phân biệt "AI tick" và "NavMesh simulation"

Khi gọi `NavMeshAgent.SetDestination(target)`, bạn **yêu cầu Unity tính một đường mới**. Kết quả có thể chưa sẵn sàng ngay; `agent.pathPending` cho biết đang tính đường. Trong lúc đó, NavMeshAgent vẫn có logic di chuyển/steering/avoidance của hệ thống điều hướng.

Vì vậy, bỏ qua một lần gọi **AI decision** không có nghĩa engine đã dừng mô phỏng NavMeshAgent. Nếu muốn **ngủ hẳn** NPC xa, phải có chính sách riêng về `isStopped`, enabled state, Animation, collider, physics, spawn/despawn hoặc simulation theo chunk. Tắt NavMeshAgent không đúng lúc có thể gây mất path, teleport, khó ghép với Animator hoặc va chạm sai.

Tài liệu: [NavMeshAgent.SetDestination](https://docs.unity3d.com/jp/current/ScriptReference/AI.NavMeshAgent.SetDestination.html), [NavMeshAgent.pathPending](https://docs.unity3d.com/ja/current/ScriptReference/AI.NavMeshAgent-pathPending.html).

## 2. Định nghĩa mức quan trọng dựa trên tác động gameplay

Không nên lấy duy nhất `Renderer.isVisible` làm tiêu chí: NPC ngoài camera vẫn có thể tấn công Player, nghe tiếng động hoặc điều khiển một cửa sắp đóng. Hơn nữa, trạng thái hiển thị phụ thuộc camera/pipeline, không biểu thị "có ảnh hưởng tới gameplay" một cách đầy đủ.

Một cách phân tầng ban đầu:

| Mức | Điều kiện minh họa | Chu kỳ **quyết định** | Chu kỳ **xem xét yêu cầu path** |
| --- | --- | ---: | ---: |
| **High** | Trong 12 m quanh Player **hoặc** đang giao chiến/báo động. | `0,10 s` (~10 Hz) | ≥ `0,30 s` |
| **Medium** | Trong 35 m, không giao chiến trực tiếp. | `0,40 s` (~2,5 Hz) | ≥ `0,80 s` |
| **Low** | Ở xa hơn, hành vi nền ít cấp bách. | `1,50 s` (~0,67 Hz) | ≥ `2,00 s` |

**Đây là thông số cho bài thực hành, không phải chuẩn Unity.** Game bắn súng PvP, game stealth hoặc RTS có ngưỡng khác nhau. Trong game cần tính công bằng qua mạng, thứ tự tick và AI authority còn phải do server/quy tắc mô phỏng quyết định.

### Các tín hiệu để tăng ưu tiên

- Khoảng cách tới Player, tầm đánh, tầm phát hiện, đang nằm trên cùng khu vực NavMesh.
- Mức đe dọa: NPC đang bắn, bị đánh, đang rượt đuổi hoặc cần né đòn.
- Sắp tương tác: đứng gần cổng, đồ vật có thể nhặt, mục tiêu nhiệm vụ.
- Camera có thể giúp ưu tiên animation/VFX, **nhưng không được là tín hiệu duy nhất**.
- Sự kiện cấp bách: bị nhận damage, phát hiện tiếng nổ, Player xuất hiện ngay cạnh.

Nếu NPC cách xa nhưng chuẩn bị phóng một projectile có thể trúng Player, nó vẫn đáng được ưu tiên cao. Ngược lại, một NPC hiện trên màn hình như đồ trang trí không nhất thiết cần raycast AI mỗi frame.

### Tránh nhảy qua lại giữa các mức: hysteresis

Giả sử Near/High có ngưỡng vào là **12 m**. Nếu ngưỡng ra cũng là 12 m, NPC đứng quanh biên có thể chuyển High ↔ Medium liên tục. Hãy dùng hai ngưỡng:

- Vào High khi khoảng cách `< 12 m`.
- Đang High thì chỉ rời High khi khoảng cách `> 16 m`.
- Vào Medium khi khoảng cách `< 35 m`; đang Medium thì chỉ rời khi `> 42 m`.

Đây là **hysteresis**: tạo biên an toàn để trạng thái ưu tiên ổn định. Có thể thêm thời gian giữ mức ưu tiên tối thiểu, ví dụ sau khi bị tấn công vẫn High thêm vài giây.

## 3. Tính ngân sách công việc trước khi viết scheduler

Giả sử có:

- **20 NPC High**, mỗi NPC quyết định 10 lần/giây.
- **50 NPC Medium**, mỗi NPC quyết định 2,5 lần/giây.
- **100 NPC Low**, mỗi NPC quyết định khoảng 0,67 lần/giây.

Tổng số lần quyết định theo cấu hình:

\[
20\times10+50\times2{,}5+100\times\frac{1}{1{,}5}
\approx392\ \text{quyết định/giây}.
\]

Nếu cả **170 NPC** đều chạy quyết định nặng mỗi `Update` ở **60 FPS**, số lượt tương ứng là:

\[
170\times60=10\,200\ \text{quyết định/giây}.
\]

Phân tầng làm giảm khoảng **26 lần số lượt gọi quyết định** trong ví dụ này. **Không được suy ra game chạy nhanh 26 lần**: NavMesh steering, Animator, physics, render, truy vấn nhẹ của scheduler và những hệ thống khác vẫn tiêu thụ CPU/GPU.

Nếu scheduler giới hạn **8 quyết định/frame**:

| Tốc độ frame thực tế | Sức chứa tối đa theo số lượt |
| --- | ---: |
| 30 FPS | 240 quyết định/giây |
| 60 FPS | 480 quyết định/giây |
| 120 FPS | 960 quyết định/giây |

Ở 30 FPS, **nhu cầu 392 > năng lực 240**, các quyết định sẽ bị trễ dù code không có bug. Vì thế giới hạn theo số lần/frame chỉ là điểm khởi đầu; cần đo **chi phí ms**, số NPC thực và độ trễ tối đa có thể chấp nhận. Có thể hạ tần suất nhóm Low/Medium, giảm raycast/path, tăng ngân sách nếu máy cho phép hoặc thay kiến trúc lưu hành vi của NPC xa.

### Hai mục tiêu cần cân bằng

1. **Không gây spike:** giới hạn công việc nặng trong một frame, tránh tất cả NPC cùng tick.
2. **Không bỏ đói:** NPC ít quan trọng vẫn được tick sau một thời gian hợp lý; NPC vừa trở thành High phải được đưa lên nhanh.

Không có cách sắp lịch nào bảo đảm cả hai khi công việc yêu cầu **vượt ngân sách liên tục**. Phải điều chỉnh nhu cầu hoặc năng lực, không chỉ thay công thức độ ưu tiên.

---

## 4. Kiến trúc scheduler theo scene

Một thiết kế dễ kiểm soát cho khoảng vài chục đến vài trăm NPC:

~~~mermaid
flowchart LR
    Spawn["NPC spawn / OnEnable"] --> Register["Đăng ký vào AiDecisionScheduler"]
    Player["Player / threat events"] --> Priority["Mức ưu tiên High/Medium/Low"]
    Register --> Priority
    Priority --> Budget{"Đến hạn và còn budget?"}
    Budget -- Có --> Decision["AiBrain.TickDecision()"]
    Budget -- Chưa --> Defer["Dời sang frame sau"]
    Decision --> Path{"Cần SetDestination?"}
    Path -- Có --> Nav["NavMeshAgent tính đường"]
    Path -- Không --> Keep["Giữ đường hiện tại"]
    Nav --> Act["NavMeshAgent tự mô phỏng movement"]
    Defer --> Budget
~~~

**Vai trò:**

- `AiDecisionScheduler`: quản lý danh sách NPC **đã đăng ký**, nhịp tick, ngân sách quyết định/path của frame.
- `BudgetedEnemyBrain`: biết target, ưu tiên, trạng thái alert và khi nào cần cập nhật destination.
- `NavMeshAgent`: thực thi điều hướng trên NavMesh có sẵn; không phải chính AI scheduler.
- `Health/Combat`: xử lý ngay các sự kiện bắt buộc (damage, death, hit), rồi thông báo cho AI chuyển mức ưu tiên.

Trong ví dụ dùng **AI Navigation/NavMesh 3D** của Unity. Đối với platformer **2D**, không mặc định ghép NavMeshAgent 3D vào Rigidbody2D: có thể dùng graph/pathfinding 2D khác, nhưng **tư duy phân tầng và ngân sách** vẫn áp dụng.

### 4.1. Scheduler: giới hạn quyết định và yêu cầu đường đi

Tạo file `AiDecisionScheduler.cs`:

~~~csharp
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

public sealed class AiDecisionScheduler : MonoBehaviour
{
    [SerializeField] private Transform focus;
    [SerializeField, Min(1)] private int maxDecisionsPerFrame = 8;
    [SerializeField, Min(1)] private int maxPathRequestsPerFrame = 3;

    private readonly List<BudgetedEnemyBrain> brains =
        new List<BudgetedEnemyBrain>();

    private int pathRequestsUsed;

    private static readonly ProfilerMarker DecisionMarker =
        new ProfilerMarker("AI.ScheduledDecisions");

    public void BindFocus(Transform newFocus)
    {
        focus = newFocus;
    }

    public void Register(BudgetedEnemyBrain brain)
    {
        if (brain != null && !brains.Contains(brain))
            brains.Add(brain);
    }

    public void Unregister(BudgetedEnemyBrain brain)
    {
        brains.Remove(brain);
    }

    // Chỉ các brain do scheduler quản lý được gọi từ TickDecision.
    public bool TryReservePathRequest()
    {
        if (pathRequestsUsed >= maxPathRequestsPerFrame)
            return false;

        pathRequestsUsed++;
        return true;
    }

    private void Update()
    {
        pathRequestsUsed = 0;

        if (focus == null)
            return;

        double now = Time.timeAsDouble;
        Vector3 focusPosition = focus.position;

        using (DecisionMarker.Auto())
        {
            // Đa phần các lượt chỉ kiểm tra đồng hồ; brain chỉ
            // tính lại khoảng cách khi đến hạn mẫu ưu tiên.
            for (int i = 0; i < brains.Count; i++)
            {
                BudgetedEnemyBrain brain = brains[i];
                if (brain != null && brain.isActiveAndEnabled)
                    brain.RefreshImportance(focusPosition, now);
            }

            int limit = Mathf.Max(1, maxDecisionsPerFrame);

            for (int executed = 0; executed < limit; executed++)
            {
                BudgetedEnemyBrain selected = null;
                double bestScore = double.NegativeInfinity;

                // Dựa trên thời gian trễ và phần thưởng ưu tiên;
                // không chỉ luôn chọn NPC gần nhất.
                for (int i = 0; i < brains.Count; i++)
                {
                    BudgetedEnemyBrain brain = brains[i];
                    if (brain == null ||
                        !brain.isActiveAndEnabled ||
                        now < brain.NextDecisionAt)
                        continue;

                    double overdue = now - brain.NextDecisionAt;
                    double score = overdue + brain.PriorityBonus;

                    if (score > bestScore)
                    {
                        selected = brain;
                        bestScore = score;
                    }
                }

                if (selected == null)
                    break;

                // Đặt hạn tiếp theo TRƯỚC khi xử lý để không
                // chọn lại cùng brain trong một frame.
                selected.ScheduleNext(now);
                selected.TickDecision(now);
            }
        }
    }
}
~~~

**Giới hạn của cấu trúc mẫu:** với `N` NPC và ngân sách `B`, chọn ứng viên bằng quét danh sách có chi phí xấp xỉ `O(N × B)`/frame. Điều này đơn giản, dễ debug ở quy mô nhỏ/vừa. Với hàng nghìn hoặc hàng chục nghìn agent, nên dùng **priority queue/min-heap theo deadline**, phân vùng không gian, cập nhật độ quan trọng theo nhóm/chunk, hoặc một hệ thống dữ liệu tập trung để tránh quét toàn bộ danh sách nhiều lần.

**Lưu ý về fairness:** điểm ưu tiên cộng một khoảng cố định cho NPC High, nhưng `overdue` tăng theo thời gian nên NPC Low có thể vươn lên nếu bị trễ lâu. Dù vậy, code **không có bảo đảm thời gian phục vụ cứng** khi tổng nhu cầu vượt năng lực. Hành vi bắt buộc có deadline nghiêm ngặt phải được xử lý bằng cơ chế ưu tiên/cấp phát riêng, không kỳ vọng vòng quét này giải quyết mọi tải đỉnh.

### 4.2. Brain: đánh giá tầm quan trọng và hạn chế SetDestination

Tạo `BudgetedEnemyBrain.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.AI;

public enum AiImportance
{
    Low = 0,
    Medium = 1,
    High = 2
}

[RequireComponent(typeof(NavMeshAgent))]
public sealed class BudgetedEnemyBrain : MonoBehaviour
{
    [SerializeField] private AiDecisionScheduler scheduler;
    [SerializeField] private Transform target;

    [Header("Khoảng cách ưu tiên (mẫu)")]
    [SerializeField, Min(1f)] private float highEnter = 12f;
    [SerializeField, Min(1f)] private float highExit = 16f;
    [SerializeField, Min(1f)] private float mediumEnter = 35f;
    [SerializeField, Min(1f)] private float mediumExit = 42f;

    [Header("Điều hướng")]
    [SerializeField, Min(0.1f)]
    private float targetMovedThreshold = 0.75f;

    private NavMeshAgent agent;
    private bool alerted;
    private bool hasRequestedDestination;
    private Vector3 lastRequestedDestination;
    private double nextImportanceSampleAt;
    private double nextPathCheckAt;

    public AiImportance Importance { get; private set; } =
        AiImportance.Low;

    public double NextDecisionAt { get; private set; }

    public float DecisionInterval =>
        Importance == AiImportance.High ? 0.10f :
        Importance == AiImportance.Medium ? 0.40f : 1.50f;

    public double PriorityBonus =>
        Importance == AiImportance.High ? 0.25 :
        Importance == AiImportance.Medium ? 0.08 : 0.0;

    private float PathCheckInterval =>
        Importance == AiImportance.High ? 0.30f :
        Importance == AiImportance.Medium ? 0.80f : 2.00f;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
    }

    private void OnEnable()
    {
        // Dàn đều lần tick đầu, không dùng ID này làm save ID.
        NextDecisionAt = Time.timeAsDouble +
            (GetInstanceID() & 15) * 0.02;

        nextImportanceSampleAt = 0.0;
        nextPathCheckAt = 0.0;
        hasRequestedDestination = false;

        if (agent != null && agent.enabled && agent.isOnNavMesh)
            agent.isStopped = false;

        if (scheduler != null)
            scheduler.Register(this);
        else
            Debug.LogWarning("Thiếu AiDecisionScheduler.", this);
    }

    private void OnDisable()
    {
        if (scheduler != null)
            scheduler.Unregister(this);

        // Khi disable riêng Brain, NavMeshAgent có thể vẫn
        // được bật; quy tắc demo là dừng di chuyển.
        if (agent != null && agent.enabled && agent.isOnNavMesh)
            agent.isStopped = true;
    }

    // Gọi sau khi spawn/respawn Player, hoặc khi đổi mục tiêu.
    public void BindTarget(Transform newTarget)
    {
        target = newTarget;
        hasRequestedDestination = false;
        nextPathCheckAt = 0.0;
        nextImportanceSampleAt = 0.0;
        NextDecisionAt = Time.timeAsDouble;

        if (agent != null && agent.enabled && agent.isOnNavMesh)
        {
            if (target == null)
            {
                agent.isStopped = true;
                agent.ResetPath();
            }
            else
                agent.isStopped = false;
        }
    }

    // Damage/alert là event cấp bách do hệ thống combat phát.
    public void SetAlerted(bool isAlerted)
    {
        alerted = isAlerted;
        nextImportanceSampleAt = 0.0;
        NextDecisionAt = Time.timeAsDouble;

        if (alerted)
            Importance = AiImportance.High;
    }

    public void RefreshImportance(Vector3 focusPosition, double now)
    {
        if (alerted)
        {
            Importance = AiImportance.High;
            return;
        }

        if (now < nextImportanceSampleAt)
            return;

        // Tính ưu tiên chỉ khoảng 3 lần/giây cho mỗi brain,
        // thay vì quét khoảng cách mỗi frame ở mọi đối tượng.
        nextImportanceSampleAt = now + 0.33;

        float distanceSq =
            (transform.position - focusPosition).sqrMagnitude;

        if ((Importance == AiImportance.High &&
             distanceSq < highExit * highExit) ||
            distanceSq < highEnter * highEnter)
        {
            Importance = AiImportance.High;
        }
        else if ((Importance != AiImportance.Low &&
                  distanceSq < mediumExit * mediumExit) ||
                 distanceSq < mediumEnter * mediumEnter)
        {
            Importance = AiImportance.Medium;
        }
        else
        {
            Importance = AiImportance.Low;
        }
    }

    public void ScheduleNext(double now)
    {
        NextDecisionAt = now + DecisionInterval;
    }

    public void TickDecision(double now)
    {
        // Trong project thật: kiểm tra trạng thái FSM, hành vi
        // Patrol/Chase/Attack và cảm biến có ngân sách riêng.
        if (target == null ||
            agent == null ||
            !agent.enabled ||
            !agent.isOnNavMesh)
            return;

        if (agent.isStopped)
            agent.isStopped = false;

        // Kiểm tra có cần path request theo nhịp RIÊNG.
        if (now < nextPathCheckAt || agent.pathPending)
            return;

        Vector3 desired = target.position;

        bool moved =
            !hasRequestedDestination ||
            (desired - lastRequestedDestination).sqrMagnitude >=
            targetMovedThreshold * targetMovedThreshold;

        if (moved || agent.isPathStale)
        {
            // Không phải mọi decision tick đều được phép
            // tạo yêu cầu path trong cùng frame.
            if (!scheduler.TryReservePathRequest())
                return;

            bool accepted = agent.SetDestination(desired);

            if (accepted)
            {
                hasRequestedDestination = true;
                lastRequestedDestination = desired;
            }
            else
            {
                // Không đánh dấu thành công; lần sau sẽ thử lại.
                hasRequestedDestination = false;
            }
        }

        nextPathCheckAt = now + PathCheckInterval;
    }
}
~~~

**Giải thích các điểm quan trọng:**

- `OnEnable/OnDisable` đăng ký/gỡ brain khi prefab được tạo, disable hoặc trả về pool. Tránh mỗi frame dùng `FindObjectsByType`/`GameObject.Find` để thu thập NPC.
- `GetInstanceID() & 15` chỉ dùng làm **độ lệch pha tạm thời** khi khởi tạo, không dùng làm ID ổn định cho save/replay/network.
- `RefreshImportance` lấy mẫu khoảng cách với nhịp riêng, dùng **bình phương khoảng cách** để tránh căn bậc hai không cần thiết. Cặp ngưỡng vào/ra tạo hysteresis.
- `SetAlerted(true)` nâng mức ưu tiên ngay sau một event combat và đặt deadline gần nhất. Tuy nhiên **sát thương, chết, ngắt tấn công nguy hiểm** vẫn phải được xử lý ngay tại hệ thống combat; scheduler chỉ quyết định hành vi tiếp theo và có thể bị giới hạn ngân sách.
- `TickDecision` kiểm tra `agent.isOnNavMesh` trước khi yêu cầu đường. Một agent spawn sai vị trí hoặc NavMesh chưa load có thể không được gắn lên NavMesh.
- `agent.pathPending` có thể đúng trong nhiều frame, không được coi lời gọi `SetDestination` là "đường đã xong". `SetDestination` trả `bool` cho biết yêu cầu được chấp nhận, **không bảo đảm có đường hoàn chỉnh**.
- Chỉ xem xét yêu cầu path khi target di chuyển đủ `0,75 m` hoặc `agent.isPathStale`. Với AI cần phát hiện đường không thể tới, thêm xử lý riêng cho `pathStatus` (`PathComplete`/`PathPartial`/`PathInvalid`), `remainingDistance` và timeout/backoff.
- `TryReservePathRequest` hạn chế số **lời yêu cầu đường đi từ mã mẫu** trong mỗi frame, nhưng **không giới hạn toàn bộ chi phí nội bộ của NavMesh**, kể cả `autoRepath`/tránh va chạm do engine quản lý.
- Khi `BindTarget(null)`, demo dừng agent và gọi `ResetPath`; khi target mới xuất hiện cần `BindTarget(newPlayer.transform)`. Nếu `scheduler` chưa được gán, mẫu phải được cấu hình đúng trước khi chạy; không để brain hoạt động trong trạng thái thiếu dependency.

**Giới hạn của mẫu:** đây là scheduler cho **quyết định đuổi theo Player**, không có phép raycast LOS, attack hitbox hoặc hệ thống FSM hoàn chỉnh. Với prefab Enemy riêng, bạn sẽ ghép các cảm biến và quyết định tương ứng vào `TickDecision`, nhưng vẫn giữ an toàn tức thời ở subsystem thích hợp. Mã ưu tiên sự rõ ràng để học; chưa phải scheduler tối ưu cho thế giới có hàng nghìn NPC.

### 4.3. Thiết lập trên Unity

1. Cài/kiểm tra **AI Navigation** package tương thích Editor. Tạo `NavMeshSurface`/dữ liệu NavMesh theo nhu cầu, bảo đảm vùng NPC di chuyển đã được bake hoặc load.
2. Tạo GameObject `AiScheduler` trong scene, gắn `AiDecisionScheduler`; gán `focus` là Player.
3. Tạo prefab Enemy có `NavMeshAgent` và `BudgetedEnemyBrain`. Kéo scheduler vào field `scheduler`; gán Player vào `target` khi spawn.
4. Gọi `scheduler.BindFocus(player.transform)` và `enemyBrain.BindTarget(player.transform)` từ hệ thống spawn; khi Player respawn, **gán lại đúng instance mới** cho tất cả brain liên quan.
5. Để Enemy đi trong vùng NavMesh; thử `isOnNavMesh` bằng Inspector/debug nếu agent không di chuyển.
6. Thử thay đổi `maxDecisionsPerFrame` và `maxPathRequestsPerFrame` trong scene test, ghi đồng thời FPS, số NPC và độ trễ hành vi.

**Không giữ tham chiếu tới Player scene cũ** trong một scheduler đặt `DontDestroyOnLoad`. Khi đổi scene hoặc Player bị Destroy, unbind và bind instance mới; nếu scheduler cũng scene-owned, để nó được hủy cùng scene.

---

## 5. Chiến lược dàn đều, ngân sách và tránh starvation

### 5.1. Vì sao `Time.frameCount % k == 0` chưa đủ?

Một cách thường thấy:

~~~csharp
if (Time.frameCount % 10 == 0)
    Think();
~~~

Nếu 200 NPC đều dùng điều kiện giống nhau, **tất cả cùng tick ở frame thứ 10**, tạo spike CPU. Thêm offset theo NPC:

~~~csharp
if ((Time.frameCount + myOffset) % 10 == 0)
    Think();
~~~

giúp dàn đều, nhưng vẫn có các giới hạn:

- Nhịp tính theo **số frame**, không phải giây; ở 30 FPS và 120 FPS tần suất thực khác nhau.
- Các nhóm có mức ưu tiên khác nhau khó đáp ứng một ngưỡng độ trễ tối đa.
- Khi nhiều NPC spawn cùng lúc có thể vẫn lệch pha kém.
- Nếu công việc có chi phí biến động, chỉ stagger không đảm bảo frame budget.

Mẫu scheduler dùng **`Time.timeAsDouble` (scaled game time)**, deadline, quota và điểm quá hạn để xử lý theo thời gian gameplay. Nếu `Time.timeScale = 0`, deadline không tiến triển trong lúc pause: phù hợp khi muốn gameplay AI dừng. Nếu game muốn AI/menu tiếp tục lúc pause, thiết kế riêng dựa trên `Time.unscaledTimeAsDouble` và kiểm tra quyền sở hữu trạng thái, không tự thay đổi đồng hồ tùy tiện.

### 5.2. Bảo đảm tính công bằng

- **Deadline:** NPC chỉ tick khi đã đến hạn.
- **Priority bonus:** NPC High được ưu tiên khi cùng đến hạn.
- **Overdue tăng theo thời gian:** NPC Low bị chờ lâu sẽ tăng điểm chọn và có cơ hội được xử lý.
- **Một tick mỗi brain mỗi frame:** `ScheduleNext` được gọi trước, tránh chọn lại cùng một NPC để tiêu hết budget.
- **Urgent event:** có thể ép deadline sớm, nhưng xử lý trạng thái bắt buộc vẫn diễn ra ngay ở nguồn phát event.

Nếu demand > capacity trong thời gian dài, vẫn có backlog; nên ghi **độ trễ vượt deadline p95/max theo tier** và số yêu cầu không được phục vụ. Những yêu cầu có hạn cứng (ví dụ hủy đòn đánh trước khi trúng) **không được giao hoàn toàn** cho scheduler best-effort.

### 5.3. Khi nào cần scheduler nâng cao?

| Quy mô / tình huống | Gợi ý |
| --- | --- |
| Dưới vài chục NPC | Có thể dùng timer riêng trong mỗi `MonoBehaviour` với offset và đo trước. |
| Vài chục đến vài trăm NPC | Registry và scheduler chung với budget/tier là cách hợp lý. |
| Hàng nghìn NPC/scene streaming | Spatial partition, chunk activation, queue theo deadline, dữ liệu tập trung/Jobs hoặc ECS nếu dự án có hạ tầng. |
| AI theo mạng | Server quyết định lịch và trạng thái, client chỉ nội suy/hiển thị khi phù hợp; giữ yêu cầu nhất quán gameplay. |
| NPC giao chiến liên tục | Ưu tiên latency và combat correctness, không đơn giản hạ toàn bộ tần suất. |

Không chuyển sang Jobs/Burst hoặc ECS chỉ vì có 100 NPC. Trước tiên phải xác định bottleneck thực là raycast, đường đi, decision tree, animation, physics, render hay quản lý dữ liệu.

## 6. Throttling cảm biến và đường đi đúng cách

### Cảm biến

Một NPC có thể dùng `Physics.OverlapSphereNonAlloc` để tìm đối tượng trong tầm nghe, và `Physics.Raycast` để xác nhận tầm nhìn. Các phép này không nhất thiết thực hiện mỗi frame:

1. **Lọc rẻ trước:** trạng thái alerted, khoảng cách bình phương, faction/layer.
2. **Lọc đắt sau:** raycast line-of-sight hoặc truy vấn nhiều collider chỉ cho ứng viên phù hợp.
3. **Cache kết quả ngắn hạn:** ví dụ kết quả nhìn thấy Player có timestamp; đừng giữ cache quá lâu sau khi cửa đóng hoặc mục tiêu biến mất.
4. **Event-driven wake-up:** tiếng nổ, bị đánh, Player tiến vào trigger có thể nâng ưu tiên ngay; combat quan trọng không chờ một tick Low 1,5 giây.

Giảm tần suất cảm biến còn có thể làm AI **phát hiện muộn**. Hãy công bố độ trễ mục tiêu cho từng hành vi; game stealth đôi khi muốn phản ứng chậm có chủ đích, còn game bắn súng nhịp nhanh thường không.

### Yêu cầu NavMesh

- Không gọi `SetDestination(player.position)` vô điều kiện trong từng `Update` của mọi enemy.
- Chỉ cập nhật khi target di chuyển đủ xa, đường bị stale hoặc chính sách AI yêu cầu target mới.
- Đợi `pathPending` khi đường đang được xử lý; sau đó kiểm tra `pathStatus`, `hasPath`, `remainingDistance` phù hợp.
- `NavMeshAgent.CalculatePath` là phép tính **đồng bộ**, có thể tốn CPU trên đường phức tạp; không dùng nó cho mọi NPC trong cùng frame như một cách "tối ưu" `SetDestination`.
- `autoRepath` có thể làm NavMeshAgent tự tìm lại đường nếu đường cũ vô hiệu; quota `TryReservePathRequest` **không bao trùm** các công việc nội bộ do engine thực hiện.
- Các thay đổi NavMeshSurface, obstacle carving, off-mesh link hoặc scene additive có thể làm đường hiện tại thay đổi; cần thử riêng thay vì chỉ đo trong bản đồ tĩnh.

Tài liệu: [NavMeshAgent.CalculatePath](https://docs.unity3d.com/ja/current/ScriptReference/AI.NavMeshAgent.CalculatePath.html), [NavMeshAgent.pathStatus](https://docs.unity3d.com/ja/current/ScriptReference/AI.NavMeshAgent-pathStatus.html).

## 7. Những thành phần không được hạ nhịp một cách tùy ý

**Collision, hit detection và damage:** logic xác nhận trúng đòn phải theo physics/event tương ứng; nếu chỉ kiểm tra 1,5 giây/lần, projectile có thể xuyên qua mục tiêu và bị bỏ sót.

**Animation, IK và root motion:** nếu clip cần điều khiển Transform hoặc hitbox chính xác, giảm tần suất update Animator bừa bãi có thể phá gameplay. Có thể tách AI decision khỏi Animator culling/update mode, rồi test lại hoạt ảnh và combat.

**Physics/NPC movement:** NavMeshAgent, Rigidbody và CharacterController không thể bị điều khiển đồng thời không kiểm soát. Nếu NavMeshAgent quyết định vị trí, dùng kiến trúc phù hợp để Animator và physics đọc trạng thái của agent; đừng đặt Transform trực tiếp trong AI tick rồi lại giao cho NavMeshAgent sửa ở bước khác.

**Chết/despawn/scene unload:** một NPC Low bị Destroy phải được gỡ đăng ký ngay, không đợi đến tick sau. Với object pooling, `OnDisable`/`OnEnable` quản lý registry và reset trạng thái. Khi Player respawn, `BindTarget` phải được gọi cho agent đang sống; không để target tham chiếu wrapper đã bị hủy.

**Gameplay quan trọng ngoài camera:** NPC có thể gây damage, kích hoạt quest, mở khóa cửa, hoặc tương tác với multiplayer từ xa. Những thay đổi mang tính quy tắc phải có owner riêng và được xử lý đúng thứ tự, không phụ thuộc camera nhìn thấy hay không.

## 8. Đo hiệu năng và chất lượng phản ứng

### 8.1. Profiler và điều kiện thử

Trong Unity Editor, dùng **Window > Analysis > Profiler**, tập trung CPU Usage và các sample AI/Navigation; kiểm tra Unity Profile trên **Development Build** thiết bị thật. Code mẫu có:

~~~csharp
private static readonly ProfilerMarker DecisionMarker =
    new ProfilerMarker("AI.ScheduledDecisions");
~~~

Trong **Profiler Hierarchy/Timeline**, marker giúp tìm thời gian thực hiện scheduler và các phần code bên trong. Khi tối ưu sâu hơn, đặt marker riêng cho `RefreshImportance`, `TickDecision`, `Physics.Raycast` và `SetDestination` (phần mã gọi; không nhầm thời gian lời gọi với toàn bộ xử lý path bên trong engine).

**Profiler gây overhead**, nhất là **Deep Profiling**. Đo đủ dữ liệu ở Development Build, sau đó kiểm tra bản build gần release để xác nhận kết quả. Không dùng `Debug.Log` trong từng decision tick khi đo CPU/GC.

### 8.2. Ghi cả hiệu năng lẫn độ đúng

| Chỉ số | Đo như thế nào | Tại sao quan trọng |
| --- | --- | --- |
| **AI CPU ms/frame (p50/p95)** | Profiler marker riêng cho decision/perception/path request. | Tìm chi phí trung bình và frame bị spike. |
| **Frame time p95 / FPS thấp nhất** | Profiler thiết bị đích, không chỉ Game View Editor. | Tối ưu AI chỉ có ích nếu cải thiện frame budget thật. |
| **Decision ticks/giây theo tier** | Bộ đếm tổng hợp, in sau mỗi phiên đo. | Phát hiện scheduler không phân bổ đúng tần suất. |
| **Deadline lateness p95/max** | `now - NextDecisionAt` khi brain được chọn. | Kiểm tra starvation/quá tải, nhất là High. |
| **Path requests/giây và pathPending** | Đếm lời gọi `SetDestination`, thời gian chờ path. | Phát hiện repath dồn vào một frame. |
| **Phản ứng với nguy hiểm** | Từ event "Player xuất hiện/bị đánh" tới hành động AI đầu tiên. | FPS tốt nhưng NPC phản ứng quá chậm vẫn không đạt. |
| **Miss / false alarm** | Đếm lần phát hiện/không phát hiện mục tiêu so với hành vi đúng. | Throttling không được bỏ qua trạng thái gameplay quan trọng. |
| **Số NPC active / pooled / destroyed** | Hierarchy, debug counters, memory. | Phát hiện instance/handler còn tồn sau reload scene. |

Ví dụ ngân sách **60 FPS** lý tưởng là khoảng `16,67 ms/frame`; một dự án có thể phân bổ khoảng `1–2 ms CPU cho **các công việc AI tự viết** trên thiết bị đích, nhưng đây chỉ là **mức giả định để thảo luận**. Phải đo thật, vì NavMesh, physics, animation, rendering, VFX và OS cùng tranh ngân sách.

### 8.3. A/B test có ý nghĩa

So sánh trong **cùng scene, cùng số NPC và đường đi**, chạy cùng một cấu hình thiết bị:

| Cấu hình | Chi phí AI | Chất lượng cần kiểm |
| --- | --- | --- |
| **A – Baseline**: mọi NPC quyết định mỗi Update | Đo thực tế | Nhịp phản ứng, đường đi, FPS gốc. |
| **B – Theo tier**: High 0,1 s, Medium 0,4 s, Low 1,5 s | Đo thực tế | High còn phản ứng đủ nhanh? Low có bị bỏ đói? |
| **C – Theo tier + path budget** | Đo thực tế | Repath giảm? Có NPC đứng chờ đường quá lâu? |
| **D – Theo tier + streaming/sleep** | Đo thực tế | Khả năng duy trì trạng thái NPC xa, respawn/scene unload. |

Đừng suy ra kết quả từ số lần gọi hàm. **Chỉ kết luận khi có CPU ms, p95 frame time và mức đúng gameplay**; một cấu hình giảm 70% lượt quyết định nhưng khiến enemy không nhận ra Player đến gần có thể không được chấp nhận.

## 9. Ma trận kiểm thử tình huống biên

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | 20 NPC High gần Player. | Quyết định đủ thường xuyên, không có spike lớn khi vào combat. |
| **T02** | 100 NPC Low xa Player. | Số lượt tick thấp, nhưng trạng thái cần giữ vẫn đúng. |
| **T03** | Player di chuyển qua ngưỡng 12/16 m liên tục. | Ưu tiên không đổi High/Medium qua lại mỗi frame. |
| **T04** | NPC Low nhận damage từ đạn xa. | Damage/death xử lý ngay; AI nâng ưu tiên, không đợi 1,5 s để ghi nhận trúng đòn. |
| **T05** | Tất cả NPC spawn cùng frame. | Lượt decision/path được dàn đều, không đồng loạt tạo spike. |
| **T06** | Player chạy nhanh làm target thay đổi liên tục. | Có repath theo ngưỡng, không gọi SetDestination mỗi frame vô điều kiện. |
| **T07** | Đường đang tính (`pathPending`). | Không gửi lặp yêu cầu đường khi vẫn đang chờ; xử lý PathPartial/Invalid. |
| **T08** | NavMesh bị thay đổi/obstacle carve. | Agent có chính sách path stale/repath, không kẹt vĩnh viễn. |
| **T09** | Chuyển scene, respawn Player. | Brain cũ unregister; scheduler/brain còn sống được bind Player mới. |
| **T10** | Tắt/bật enemy prefab từ pool 20 lần. | Không trùng đăng ký, không giữ target/alert từ lượt spawn trước ngoài ý muốn. |
| **T11** | Giảm FPS từ 60 xuống 30. | Quan sát backlog và deadline lateness; có chính sách hạ tải khi vượt capacity. |
| **T12** | Pause bằng `Time.timeScale = 0`. | Scaled-time decision tạm dừng theo thiết kế; event bắt buộc vẫn có owner rõ. |
| **T13** | NPC ngoài camera nhưng đang gây nguy hiểm. | Không bị hạ ưu tiên chỉ vì `Renderer.isVisible == false`. |
| **T14** | Build trên Android/thiết bị mục tiêu. | FPS, p95, navigation và phản ứng AI đạt tiêu chí sản phẩm. |

### Chẩn đoán lỗi nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| NPC phản ứng muộn sau khi Player tới gần | Priority chỉ cập nhật quá thưa; thiếu event wake-up. | Đo thời gian đến High và p95 lateness. |
| NPC vẫn chạy về vị trí Player cũ | Target transform đã bị hủy/respawn, không BindTarget mới. | Kiểm tra scene owner, generation của Player và lastDestination. |
| Cứ 10 frame CPU spike | Tất cả NPC dùng `frameCount % 10` cùng pha. | Stagger hoặc scheduler có budget. |
| FPS thấp dù giảm decision tick nhiều | NavMesh avoidance, Animator, physics/render vẫn tốn chi phí. | Profiler để xác định subsystem; không đo mỗi số tick. |
| SetDestination gọi nhiều, agent không đi | Agent không nằm trên NavMesh, đường invalid/partial, obstacle. | `isOnNavMesh`, `pathPending`, `pathStatus` và scene NavMeshSurface. |
| NPC Low đứng im rất lâu | Quá tải quota, chọn deadline không công bằng hoặc không được register. | Đo số brain, overdue theo tier và OnEnable/OnDisable. |
| Lúc respawn NPC đi tới Player cũ | BindTarget không được gọi sau spawn. | Điểm điều phối nhân vật mới, clear path cũ. |
| Khi pause AI vẫn tick | Đồng hồ dùng unscaled time hoặc event khác vẫn chạy. | Quy định rõ hệ thống nào phải tạm dừng. |

## 10. Bài thực hành: bảo vệ căn cứ với 170 NPC

### Bối cảnh

Trong game chiến thuật hành động 3D xây bằng Unity, người chơi tiến vào một căn cứ gồm **170 enemy prefab** được phân thành ba nhóm ban đầu:

- **20 High**: đang giao tranh hoặc cách Player dưới 12 m.
- **50 Medium**: tuần tra trong phạm vi 35 m.
- **100 Low**: NPC xa, hành vi nền không đòi hỏi phản ứng thường xuyên.
- Thử ngưỡng hysteresis `High vào 12 m / ra 16 m`; `Medium vào 35 m / ra 42 m`.
- Nhịp decision thử: `0,1 / 0,4 / 1,5 giây`.
- Nhịp xem xét repath thử: `0,3 / 0,8 / 2,0 giây`; chỉ SetDestination nếu Player dịch ≥ `0,75 m` hoặc path stale.
- Scheduler ban đầu giới hạn **8 quyết định/frame và 3 yêu cầu path/frame**.
- Mục tiêu thử ở **30 FPS và 60 FPS**, cùng một NavMeshSurface và đường đi.

**Dữ kiện trên là kịch bản học tập, không phải benchmark đã đo.** Các giá trị CPU, p95 và phản ứng thực tế phải được thu trong Play Mode/bản build.

### Nhiệm vụ

1. Tính tổng số decision tick lý thuyết mỗi giây theo ba nhóm và so với trường hợp 170 NPC chạy decision ở 60 FPS.
2. Tính capacity khi quota là 8/frame tại 30 và 60 FPS. Dự đoán vấn đề nếu nhu cầu vượt capacity.
3. Tạo NavMeshSurface và prefab Enemy có NavMeshAgent, `BudgetedEnemyBrain`; tạo `AiDecisionScheduler` trong scene.
4. Đảm bảo hệ thống spawn đăng ký brain và gán Player instance hiện tại; khi respawn, gọi `BindFocus` và `BindTarget` bằng Transform mới.
5. Di chuyển Player qua biên khoảng cách và quan sát hysteresis; ghi số lần đổi High/Medium.
6. Gây damage cho một NPC Low ở xa. Chứng minh Health/Death phản ứng ngay, còn AI decision được thúc đẩy qua `SetAlerted(true)`.
7. Cho Player chạy nhanh qua hành lang nhiều obstacle; ghi số `SetDestination`, `pathPending`, PathPartial/Invalid và trường hợp agent phải repath.
8. Dùng ProfilerMarker đo AI CPU p50/p95, frame time; kiểm tra số decision tick và lateness theo tier.
9. Tắt/bật Enemy prefab qua pool, chuyển scene và respawn Player. Kiểm tra không có brain đăng ký trùng hay target thuộc scene cũ.
10. Chạy lại cùng cấu hình trên thiết bị đích nếu có; lập bảng A/B về FPS, chi phí AI, đường đi và thời gian phản ứng của NPC High.

### Tự đối chiếu

- Tổng nhu cầu ban đầu khoảng **392 decision tick/giây**.
- 8 decision/frame ở 30 FPS chỉ cho khoảng **240 tick/giây**, **không đủ** nếu tải giữ nguyên; ở 60 FPS là **480 tick/giây**, đủ về số lần trong mô hình lý tưởng nhưng **không đảm bảo đủ ms CPU**.
- `SetDestination` là yêu cầu tính đường, không bảo đảm đường hoàn thành ngay; cần xem `pathPending` và path status.
- NPC High có mức ưu tiên cao nhưng không được thay thế cơ chế damage/death event bắt buộc.
- Không dùng Renderer visibility làm tiêu chí duy nhất; NPC ngoài camera vẫn có thể đe dọa Player.
- Có số liệu **deadline lateness** và kiểm tra starvation, không chỉ báo FPS.
- Nếu tiết kiệm CPU nhưng phản ứng combat không đáp ứng yêu cầu, cần đổi nhịp/kiến trúc thay vì công bố tối ưu thành công.

## 11. Ghi nhớ

- Chia AI thành **cảm biến, quyết định, path request, di chuyển và sự kiện bắt buộc**; mỗi nhóm có ngân sách khác nhau.
- Ưu tiên theo **tác động gameplay**, kết hợp khoảng cách, threat/alert và hysteresis.
- Dàn đều các tick, giới hạn số công việc mỗi frame và kiểm tra **độ trễ quá deadline**, đặc biệt khi FPS thấp.
- Không gọi `SetDestination` cho mọi enemy mỗi frame; dùng khoảng cách target thay đổi, path state và path quota.
- Không đồng nhất giảm AI tick với giảm toàn bộ CPU của NavMeshAgent, Animator hay physics.
- Chốt cấu hình từ **Profiler và thử nghiệm hành vi trên thiết bị thật**, không dựa riêng vào số lượng lời gọi hoặc cảm giác.

## Tài liệu tham khảo chính thức

1. Unity, [AI Navigation package (Unity 6)](https://docs.unity3d.com/Manual/com.unity.ai.navigation.html): NavMeshSurface, NavMeshAgent, obstacle và link; đối chiếu package với Editor đang dùng.
2. Unity, [NavMeshAgent](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent.html): các thuộc tính điều hướng, isStopped, autoRepath, isPathStale.
3. Unity, [NavMeshAgent.SetDestination](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent.SetDestination.html): yêu cầu tính đường bất đồng bộ, giá trị bool.
4. Unity, [NavMeshAgent.pathPending](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent-pathPending.html): trạng thái đang tính đường.
5. Unity, [NavMeshAgent.pathStatus](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent-pathStatus.html): PathComplete, PathPartial, PathInvalid.
6. Unity, [NavMeshAgent.CalculatePath](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent.CalculatePath.html): tìm đường đồng bộ và chi phí có thể ảnh hưởng frame.
7. Unity, [ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): đánh dấu khu vực code để đo CPU.
8. Unity, [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, frame time, GC và bản build.
9. Unity, [Time.timeAsDouble](https://docs.unity3d.com/ScriptReference/Time-timeAsDouble.html) và [Time.unscaledTimeAsDouble](https://docs.unity3d.com/ScriptReference/Time-unscaledTimeAsDouble.html): nhịp scaled/unscaled time.

> Các đoạn code dùng API Unity 6 phổ biến, thiết kế nhằm minh họa việc chia ngân sách AI và có thể cần điều chỉnh theo NavMeshSurface, behaviour tree, các hệ thống combat/physics và scene của game thật. Nội dung được kiểm định học thuật chuyên sâu trong STEP 6.
