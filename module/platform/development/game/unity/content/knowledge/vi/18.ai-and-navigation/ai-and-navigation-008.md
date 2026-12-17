# Đánh giá behavior tree và các mô hình hành vi mở rộng

Một lính gác trong game Unity cần **tuần tra khi bình thường, truy đuổi khi phát hiện mục tiêu, tấn công khi đủ gần và quay lại tuần tra nếu mất dấu**. Viết vài câu lệnh `if/else` có thể xử lý bản mẫu, nhưng khi bổ sung báo động, phối hợp đồng đội, tìm chỗ nấp, hết đạn và chạy trốn, logic dễ thành mạng lưới điều kiện khó kiểm soát. **Behavior Tree (BT)** là một cách tổ chức các quyết định này; nó không phải lựa chọn duy nhất.

Bài thuộc chương **AI và điều hướng** của module **GAME_UNITY**. Trọng tâm là **đánh giá và lựa chọn mô hình hành vi** cho các GameObject/prefab điều khiển bởi C# và `MonoBehaviour`, kết hợp cảm biến, `NavMeshAgent`, Animator, vật lý và các hệ thống khác mà không tạo quá nhiều phụ thuộc. Bài cũng nêu tiêu chí kiểm thử, đo chi phí CPU/GC và kiểm tra trên bản Player của thiết bị đích.

Sau bài học, bạn có thể:

- Giải thích `Success`, `Failure`, `Running`; cách `Selector`, `Sequence` và decorator xử lý nút con.
- Đọc và đánh giá một Behavior Tree theo thứ tự ưu tiên, khả năng ngắt hành vi và chi phí tick.
- Phân biệt **FSM**, **HFSM**, **Behavior Tree**, **Utility AI**, **GOAP** và mô hình lai.
- Kết nối phần ra quyết định với perception, blackboard và navigation mà không lẫn trách nhiệm.
- Viết và thử một BT tối thiểu cho lính gác tuần tra–đuổi–tấn công trong Unity.
- Đưa ra quyết định kiến trúc dựa trên khả năng diễn giải, mở rộng, kiểm thử và hiệu năng, thay vì chạy theo độ phức tạp.

## 1. Mô hình hành vi giải quyết vấn đề gì?

Hệ AI gameplay thường có ba bước:

```text
Thế giới game
    |
    v
Perception: nhìn/nghe/nhận sự kiện
    |
    v
Decision: nên làm gì tiếp?
    |
    v
Actuation: NavMeshAgent, Animator, vũ khí, âm thanh...
    |
    v
Thế giới thay đổi
```

**Mô hình hành vi** thuộc chủ yếu về **Decision**. Nó không tự tìm đường trên NavMesh, không tự biết người chơi ở đâu và không tự làm animation phát đúng. Một hệ thống AI tốt cần hợp đồng rõ:

- **Perception** tạo sự kiện hoặc trạng thái như `hasTarget`, `lastSeenPosition`, `canHearNoise`.
- **Decision** chọn ý định `Patrol`, `Chase`, `Attack`, `Retreat` theo luật đã thiết kế.
- **Actuation** biến ý định thành lời gọi `NavMeshAgent.SetDestination`, điều khiển Animator hoặc yêu cầu hệ chiến đấu đánh.
- **Gameplay state** sở hữu máu, đạn, cooldown, nhiệm vụ; BT **đọc/ra lệnh**, không tự trở thành nguồn dữ liệu thứ hai.

Ví dụ: `distanceToTarget < attackRange` là **điều kiện ra quyết định**, nhưng chỉ được phép gây sát thương khi hệ thống chiến đấu xác nhận mục tiêu, cooldown, tầm đánh và hoạt ảnh tương ứng. Một nhánh BT đạt `Success` không mặc định đồng nghĩa đòn đánh đã trúng.

## 2. Thành phần cơ bản của Behavior Tree

BT là một cấu trúc phân cấp được cập nhật bằng thao tác **tick** từ nút gốc. Một nút thường trả về một trong ba trạng thái:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `Success` | Nút đã thực hiện thành công yêu cầu tại lượt đánh giá. | “Đã có mục tiêu hợp lệ”, “đã tới điểm tuần tra”. |
| `Failure` | Điều kiện không thỏa hoặc hành động không thể hoàn thành theo hợp đồng. | “Không thấy mục tiêu”, “không có đường đi hợp lệ”. |
| `Running` | Hành động chưa kết thúc, cần được kiểm tra/tick tiếp. | Đang chạy tới vị trí, đang chờ animation đánh xong. |

Những nút thường dùng:

| Node | Quy tắc điển hình | Lưu ý |
| --- | --- | --- |
| **Condition** | Trả `Success` khi điều kiện đúng, nếu không `Failure`. | Nên thuần, nhanh, không gây tác dụng phụ. |
| **Action** | Thực hiện bước gameplay, trả `Running` nếu chưa hoàn tất. | Phải có chính sách bắt đầu, hủy và cleanup. |
| **Selector** (ưu tiên) | Thử con theo thứ tự; gặp `Success` hoặc `Running` thì dừng, chỉ sang con sau khi con trước `Failure`. | **Thứ tự nhánh là chính sách ưu tiên.** |
| **Sequence** | Thử con lần lượt; gặp `Failure` hoặc `Running` thì dừng; chỉ `Success` khi tất cả con `Success`. | Hợp với “nếu đủ điều kiện, thực hiện hành vi”. |
| **Decorator** | Biến đổi hoặc kiểm soát kết quả một child: đảo điều kiện, cooldown, giới hạn lần thử, timeout. | Không giấu quá nhiều logic vào nhiều lớp decorator. |
| **Parallel** | Tổ chức nhiều child cùng được tick theo chính sách hoàn tất/hủy riêng. | Không có một ngữ nghĩa chuẩn chung cho mọi thư viện BT; phải định nghĩa chính xác. |

Ví dụ cây lính gác:

```mermaid
flowchart TD
    R["Selector: ưu tiên từ trái sang phải"]
    R --> A["Sequence: Attack"]
    R --> C["Sequence: Chase"]
    R --> P["Action: Patrol"]
    A --> A1{"Trong tầm đánh?"}
    A --> A2["Đánh / chờ cooldown"]
    C --> C1{"Trong tầm phát hiện?"}
    C --> C2["Đi tới mục tiêu"]
```

Quy tắc:

1. Nếu **đủ gần để đánh**, dùng nhánh Attack.
2. Nếu chưa đánh được nhưng **đủ gần để đuổi**, dùng nhánh Chase.
3. Nếu không có mục tiêu hợp lệ, tuần tra.

Cây này thể hiện ưu tiên rõ hơn một chuỗi `if/else` rải ở nhiều component, nhưng **độ dễ đọc chỉ tồn tại nếu node đơn giản và tên phản ánh ý nghĩa thực**.

## 3. “Reactive” và “Memory” không phải chi tiết nhỏ

Một BT phải định nghĩa **khi nào kiểm tra lại nhánh ưu tiên** và **hành động đang Running có bị ngắt hay không**.

- **Reactive Selector/Sequence:** xét lại các điều kiện từ đầu mỗi lần tick. Nếu đang Chase mà mục tiêu vào tầm Attack, nhánh Attack có thể được chọn ngay ở tick tiếp theo.
- **Memory Selector/Sequence:** nhớ child đang Running và tiếp tục child đó; không tự quay về đầu để kiểm tra lại mọi ưu tiên. Dễ giữ một hành động dài, nhưng có thể chậm phản ứng khi nguy hiểm xuất hiện.
- **Abort/Preemption:** khi chọn hành vi mới, hệ thống phải dừng/tắt hành vi cũ một cách có kiểm soát, ví dụ hủy đường chạy, dừng animation channeling hoặc giải phóng vị trí đặt trước.

Xét chuỗi tick:

| Tick | Điều kiện Attack | Điều kiện Chase | Hành vi cần chạy với Reactive Selector |
| --- | --- | --- | --- |
| 1 | Sai | Sai | Patrol |
| 2 | Sai | Đúng | Chase |
| 3 | Đúng | Đúng | Attack, ngừng tiến tới đích cũ |
| 4 | Sai | Đúng | Chase, tiếp tục điều hướng |
| 5 | Sai | Sai | Patrol |

Nếu **Chase vẫn giữ lệnh SetDestination** khi chuyển sang Attack, nhân vật có thể vừa đánh vừa trượt tới người chơi. Vì vậy việc chọn nhánh đúng chưa đủ: action phải chịu trách nhiệm **OnEnter/OnExit/Abort** hoặc coordinator phải có quy tắc bàn giao điều khiển cho NavMeshAgent, Animator và vũ khí.

**Đặc biệt với Sequence:** có thư viện luôn đánh giá lại condition, có thư viện nhớ child đang Running. Trong ví dụ tự xây ở mục 6, ta dùng **reactive composite**: mỗi tick bắt đầu từ đầu cây. Đây là lựa chọn có chủ đích, không phải thuộc tính mặc định của mọi Behavior Tree.

## 4. Blackboard: chia sẻ dữ liệu nhưng không chia sẻ trách nhiệm vô hạn

**Blackboard** là nơi lưu ngữ cảnh mà các node cần đọc/ghi, ví dụ:

| Dữ liệu | Nguồn có thẩm quyền | Hành vi dùng |
| --- | --- | --- |
| `target`, `lastSeenPosition` | Perception/targeting | Chase, Search, Attack |
| `hasLineOfSight` | Cảm biến nhìn, Physics.Raycast và bộ lọc layer | Quyết định có thể đánh hay không |
| `isLowHealth` | Health/gameplay state | Retreat hoặc gọi hỗ trợ |
| `lastHeardPosition` | Hệ thống âm thanh gameplay/perception | Investigate |
| `currentIntent` | Decision/coordinator | Animator, vũ khí, UI debug |
| `pathStatus` | NavMeshAgent/navigation adapter | Xử lý không tìm thấy đường |

Blackboard **không nên là một từ điển toàn cục tùy ý** mà mọi script đều sửa mọi key. Có thể dùng một lớp C# có field/property kiểu rõ ràng, phân biệt dữ liệu quan sát và dữ liệu trạng thái. Mỗi enemy prefab thường có **ngữ cảnh riêng**; không để nhiều enemy vô tình chia sẻ một biến `target` mutable chỉ vì cùng dùng một ScriptableObject cấu hình.

Với nhiều đối tượng, hãy cache kết quả perception có thời hạn thay vì gọi raycast hoặc tìm tất cả GameObject ở từng condition mỗi tick. Dữ liệu stale phải có quy tắc: ví dụ thấy mục tiêu trong 2 giây gần nhất được phép tiếp tục tìm vị trí cuối, còn muốn tấn công phải có tầm nhìn hiện tại.

## 5. BT và điều hướng NavMesh: phân chia ranh giới

`NavMeshAgent` chịu trách nhiệm điều hướng trên NavMesh đã xây dựng; BT chỉ quyết định **đi đâu, khi nào dừng và hành động gì khi không đi được**.

Trước khi gọi `SetDestination`, cần xem:

- `agent.isOnNavMesh`: agent đã đứng trên NavMesh hợp lệ chưa.
- `agent.pathPending`: tác vụ tính đường vẫn chưa hoàn thành.
- `agent.hasPath` và `agent.pathStatus`: có đường và đường có hoàn chỉnh không.
- `agent.remainingDistance` và `agent.stoppingDistance`: dùng để xác định đã tới vị trí, nhưng có thể tạm thời chưa biết khoảng cách.
- `agent.isStopped`: tạm ngừng/tiếp tục chuyển động, không đồng nghĩa đã xóa đường đi.

Đừng gọi `SetDestination` cho hàng trăm agent ở **mọi frame** nếu mục tiêu không đổi đáng kể. Có thể cập nhật theo chu kỳ, theo khoảng cách mục tiêu đã di chuyển hoặc khi trạng thái thay đổi. Khi chuyển sang Attack, nên tạm dừng/giải phóng đường cũ theo thiết kế.

**Phát hiện mục tiêu không giống tìm đường:** một người chơi nằm trong phạm vi 10 m nhưng bị tường che vẫn có thể thỏa điều kiện khoảng cách. Một hệ thống perception thực tế cần góc nhìn, che khuất, layer, trạng thái ẩn nấp hoặc tín hiệu âm thanh. Trong mã minh họa tiếp theo, điều kiện “phát hiện” **chỉ dùng khoảng cách** để tập trung vào cấu trúc BT; không gọi đó là thị giác AI hoàn chỉnh.

## 6. Ví dụ C# tự chứa: lính gác với Reactive Behavior Tree

**Mục tiêu:** một enemy có `NavMeshAgent`; khi mục tiêu vào tầm, nó truy đuổi; khi đủ gần thì dừng và “tấn công” bằng log; nếu không thấy mục tiêu thì tuần tra qua các waypoint. Code này minh họa **ngữ nghĩa tree** và đường gọi NavMesh, không tự tạo hệ sát thương.

Tạo file **`GuardBehaviorTree.cs`**:

```csharp
using System;
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardBehaviorTree : MonoBehaviour
{
    [Header("Scene references")]
    [SerializeField] private Transform target;
    [SerializeField] private Transform[] patrolPoints;

    [Header("Decision thresholds (world units)")]
    [SerializeField, Min(0.1f)] private float sightRange = 10f;
    [SerializeField, Min(0.1f)] private float attackRange = 1.7f;

    [Header("Timing (game seconds)")]
    [SerializeField, Min(0.1f)] private float repathInterval = 0.25f;
    [SerializeField, Min(0.1f)] private float attackCooldown = 1f;

    private NavMeshAgent agent;
    private Node root;
    private int patrolIndex;
    private bool patrolPathIssued;
    private float nextRepathAt;
    private float nextAttackAt;

    private enum Result { Success, Failure, Running }

    private abstract class Node
    {
        public abstract Result Tick();
    }

    private sealed class Condition : Node
    {
        private readonly Func<bool> test;
        public Condition(Func<bool> test) { this.test = test; }
        public override Result Tick() =>
            test() ? Result.Success : Result.Failure;
    }

    private sealed class Action : Node
    {
        private readonly Func<Result> execute;
        public Action(Func<Result> execute) { this.execute = execute; }
        public override Result Tick() => execute();
    }

    private sealed class Sequence : Node
    {
        private readonly Node[] children;
        public Sequence(params Node[] children)
        {
            this.children = children;
        }

        // Reactive: mỗi tick đánh giá lại từ node con đầu tiên.
        public override Result Tick()
        {
            foreach (Node child in children)
            {
                Result result = child.Tick();
                if (result != Result.Success)
                    return result;
            }
            return Result.Success;
        }
    }

    private sealed class Selector : Node
    {
        private readonly Node[] children;
        public Selector(params Node[] children)
        {
            this.children = children;
        }

        public override Result Tick()
        {
            foreach (Node child in children)
            {
                Result result = child.Tick();
                if (result != Result.Failure)
                    return result;
            }
            return Result.Failure;
        }
    }

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();

        root = new Selector(
            new Sequence(
                new Condition(() => IsWithin(attackRange)),
                new Action(Attack)),
            new Sequence(
                new Condition(() => IsWithin(sightRange)),
                new Action(Chase)),
            new Action(Patrol));
    }

    private void Update()
    {
        if (agent == null || !agent.isOnNavMesh)
            return;

        root.Tick();
    }

    private bool IsWithin(float range)
    {
        if (target == null)
            return false;

        float limit = Mathf.Max(0f, range);
        return (target.position - transform.position).sqrMagnitude
            <= limit * limit;
    }

    private Result Attack()
    {
        patrolPathIssued = false;
        nextRepathAt = 0f;

        if (!agent.isStopped)
        {
            agent.isStopped = true;
            agent.ResetPath();
        }

        if (Time.time >= nextAttackAt)
        {
            nextAttackAt = Time.time + attackCooldown;
            Debug.Log("[GUARD_ATTACK_DEMO]", this);
            // Trong game thật: yêu cầu CombatSystem thực hiện đòn đánh.
        }

        // Đang duy trì hành vi Attack khi mục tiêu còn ở trong tầm.
        return Result.Running;
    }

    private Result Chase()
    {
        if (target == null)
            return Result.Failure;

        patrolPathIssued = false;
        if (agent.isStopped)
            agent.isStopped = false;

        // Giới hạn số lần yêu cầu tính lại đường.
        if (Time.time >= nextRepathAt)
        {
            nextRepathAt = Time.time + repathInterval;
            if (!agent.SetDestination(target.position))
                return Result.Failure;
        }

        return Result.Running;
    }

    private Result Patrol()
    {
        if (patrolPoints == null || patrolPoints.Length == 0)
        {
            if (!agent.isStopped)
            {
                agent.isStopped = true;
                agent.ResetPath();
            }
            return Result.Failure;
        }

        if (agent.isStopped)
            agent.isStopped = false;

        bool arrived = patrolPathIssued
            && !agent.pathPending
            && agent.remainingDistance <=
                Mathf.Max(agent.stoppingDistance, 0.35f);

        if (!patrolPathIssued || arrived)
        {
            if (patrolPathIssued)
                patrolIndex = (patrolIndex + 1)
                    % patrolPoints.Length;

            Transform point = patrolPoints[patrolIndex];
            if (point == null ||
                !agent.SetDestination(point.position))
                return Result.Failure;

            patrolPathIssued = true;
        }

        return Result.Running;
    }

    private void OnDisable()
    {
        if (agent != null && agent.isOnNavMesh)
        {
            agent.isStopped = true;
            agent.ResetPath();
        }
        patrolPathIssued = false;
        nextRepathAt = 0f;
    }
}
```

### Tại sao đoạn code này là BT chứ không chỉ là if/else?

`Condition`, `Action`, `Sequence` và `Selector` là những **node có hợp đồng trả kết quả thống nhất**. Cây được ghép trong `Awake` theo thứ tự ưu tiên. Mỗi lần `root.Tick()`, Selector thử nhánh Attack, rồi Chase, rồi Patrol. Condition và Action không cần biết toàn bộ cây mà chỉ biết trách nhiệm của chính chúng.

Trong bản mẫu, ba action duy trì `Running` để nhánh hiện hành có thể bị **nhánh ưu tiên hơn** thay thế ở tick tiếp theo. Vì action trực tiếp cập nhật `agent.isStopped`, `ResetPath` và đường đi theo mỗi nhánh, việc chuyển Attack ↔ Chase ↔ Patrol không để lại lệnh di chuyển hoàn toàn không kiểm soát. Đây **chưa** phải hệ BT tổng quát có `OnEnter`/`OnExit`, nhớ trạng thái con, timeout, abort token hay hành vi animation bất đồng bộ.

### Những giới hạn phải biết trước khi tái sử dụng

- Điều kiện `IsWithin` chỉ xét **khoảng cách Euclid**; chưa kiểm tra line-of-sight, khả năng nghe, NavMesh path, góc nhìn hay phe phái.
- `Attack` chỉ ghi log theo cooldown, **không tự gây sát thương**. Trong game thật, gọi combat API có kiểm tra animation, tầm đánh và mục tiêu còn hợp lệ.
- `Chase` chỉ xét `SetDestination` trả về giá trị chấp nhận yêu cầu; trong thực tế đường đi có thể **Partial/Invalid** hoặc kẹt sau đó. Cần theo dõi `pathStatus` và có chiến lược mất đường.
- `Patrol` giả định waypoint hợp lệ và có thể đi tới. Nếu một waypoint không hợp lệ, cần chính sách bỏ qua, cảnh báo hoặc chọn điểm khác thay vì thử mãi.
- `Update` tick mỗi frame để ví dụ phản ứng dễ quan sát. Với đông NPC, có thể giảm tần suất **quyết định** và cảm biến; `NavMeshAgent` vẫn cập nhật theo cơ chế engine.
- Khi bắt đầu trò chơi, `target` được gán từ Inspector và agent đã đứng trên NavMesh. Với đối tượng được spawn runtime, cần bind target, spawn/warp lên vị trí hợp lệ và xác minh `isOnNavMesh`.

Không nên đưa toàn bộ mã BT demo vào một kiến trúc production mà không viết test hành vi và hợp đồng dọn tài nguyên. Giá trị của ví dụ nằm ở **cấu trúc và ranh giới**, không ở việc đã giải quyết mọi trường hợp AI.

## 7. Thiết lập scene thử với AI Navigation

1. Tạo scene `GuardBTLab` gồm sàn, vài tường và hai hoặc ba Empty GameObject làm `PatrolPointA/B/C`.
2. Cài/cấu hình **AI Navigation** theo Unity đang sử dụng; tạo NavMesh cho vùng sàn bằng quy trình bake phù hợp, ví dụ qua `NavMeshSurface` nếu dùng package AI Navigation. Bảo đảm agent có vùng đi đủ rộng.
3. Tạo Capsule `Guard`, gắn `NavMeshAgent` và `GuardBehaviorTree`. Với cấu hình NavMeshAgent điều khiển vị trí, **không để một Rigidbody động/motor khác cùng ghi `transform.position`**. Nếu cần Animator, chọn cách đồng bộ animation với vận tốc của agent.
4. Tạo Capsule `PlayerTarget` (có thể di chuyển thủ công bằng công cụ Move trong Play Mode để thử). Gán nó vào `target`, gán danh sách waypoint vào `patrolPoints`.
5. Đặt `sightRange = 10`, `attackRange = 1.7`, `repathInterval = 0.25`, `attackCooldown = 1`. Đảm bảo attack range nhỏ hơn sight range.
6. Play và lần lượt đặt target: xa hơn 10 đơn vị (Patrol), trong 10 nhưng ngoài 1,7 (Chase), vào dưới 1,7 (Attack), rồi đưa ra xa để quan sát chuyển nhánh.

Với scene có tường, bản mẫu **vẫn truy đuổi qua tường nếu mục tiêu đủ gần theo khoảng cách** vì cảm biến chỉ dùng khoảng cách. Đây là dấu hiệu giới hạn thiết kế đã nêu, không phải lỗi NavMesh. Để có AI nhìn thật, bổ sung kiểm tra che khuất (`Physics.Raycast`), góc nhìn và trạng thái nhớ mục tiêu; chỉ khi cảm biến xác nhận mới chuyển thông tin cho cây.

### Bài toán mở rộng nhỏ: thêm trạng thái Investigate

Nếu lính gác nghe tiếng động nhưng không thấy người chơi, cấu trúc có thể được nâng thành:

```text
Selector
├── Sequence [CanAttack, Attack]
├── Sequence [CanSeeTarget, Chase]
├── Sequence [HasFreshNoise, InvestigateNoise]
└── Patrol
```

Perception cần cung cấp `lastHeardPosition` và hạn sử dụng của tín hiệu. `InvestigateNoise` nhận một vị trí world, gọi navigation adapter và chuyển `Success` khi tới nơi; nếu đường đi invalid thì `Failure` và cây chuyển về Patrol. Thêm nhánh mới **không buộc sửa mọi nhánh cũ**, nhưng chi phí tick và số trạng thái cần kiểm thử cũng tăng.

## 8. So sánh BT với FSM và Hierarchical FSM

**Finite State Machine (FSM)** mô tả trạng thái và các chuyển tiếp: `Patrol → Chase → Attack → Patrol`. Nó thường rất hợp lý cho vài trạng thái rõ ràng. Khi thêm nhiều điều kiện chéo, số cạnh chuyển trạng thái có thể tăng nhanh.

**Hierarchical FSM (HFSM)** nhóm trạng thái con để chia sẻ quy tắc. Ví dụ `Combat` chứa `Approach`, `Attack`, `Retreat`; cả nhóm có thể bị ngắt bởi trạng thái `Stunned` ở cấp cha.

| Tiêu chí | FSM | HFSM | Behavior Tree |
| --- | --- | --- | --- |
| Dễ học/debug với 3–5 hành vi | Rất tốt | Khá tốt nhưng thêm cấu trúc | Tốt nếu cây ngắn |
| Ưu tiên một hành vi thay thế | Cần quy tắc transition | Tốt với chuyển tiếp cấp cha | Tự nhiên ở priority Selector |
| Hành vi dài có trạng thái đang thực hiện | Tự lưu trong state | State con và lifecycle | `Running` + quy tắc abort/memory |
| Tái sử dụng nhóm hành vi | Cần thiết kế tách state | Hỗ trợ nhóm trạng thái | Node/subtree dễ ghép lại |
| Rủi ro khi mở rộng | Mạng chuyển tiếp chằng chịt | Hierarchy sâu, quy tắc override khó hiểu | Cây sâu, tick/abort phức tạp |
| Cách kiểm thử | State và transition | State/transition theo tầng | Tick, status, ưu tiên và lifecycle node |

Nếu enemy chỉ có `Idle`, `Chase` và `Attack`, **FSM có thể đơn giản hơn BT**. Nếu cần nhiều hành vi ưu tiên, tái sử dụng subtrees và thay đổi thứ tự quyết định theo từng loại địch, BT thường đáng cân nhắc. Không nên coi số dòng code của một ví dụ nhỏ là bằng chứng chung về khả năng mở rộng.

## 9. Utility AI, GOAP và mô hình mở rộng khác

### Utility AI: chọn hành động theo điểm

Utility AI tính một **điểm phù hợp** cho từng hành động từ tình huống hiện tại:

```text
score(Attack)  = f(khoảng cách, HP, đạn, nguy hiểm)
score(Retreat) = g(HP thấp, số kẻ địch, khoảng trống)
score(Heal)    = h(HP mất đi, có vật phẩm hồi máu)

Chọn hành động có score cao nhất, có kiểm soát chuyển đổi.
```

Ưu điểm: phù hợp với lựa chọn **mềm** và tình huống nhiều biến liên tục (thích đánh khi đủ đạn, thích bỏ chạy khi HP thấp). Điểm khó: hàm chấm điểm cần thiết kế, chuẩn hóa và cân bằng; hai score gần nhau có thể khiến NPC **đổi hành động liên tục**. Cần hysteresis hoặc khoảng thời gian duy trì ý định, và log giải thích vì sao score này thắng.

### GOAP: lập kế hoạch theo mục tiêu

**Goal-Oriented Action Planning (GOAP)** mô tả một mục tiêu và các action có **preconditions/effects/costs**. Planner tìm chuỗi hành động thỏa mục tiêu.

Ví dụ mục tiêu `DoorOpen = true`:

```text
Goal: DoorOpen
Action FindKey  : tiền đề HasKey = false; hệ quả HasKey = true
Action GoToDoor : tiền đề HasKey = true;  hệ quả AtDoor = true
Action Unlock   : tiền đề HasKey = true, AtDoor = true
                  hệ quả DoorOpen = true
```

Ví dụ chỉ diễn tả ý tưởng; một planner thực tế cần biểu diễn world state đầy đủ, vị trí/key còn tồn tại và chi phí từng bước. GOAP hữu ích khi có **nhiều con đường đạt cùng mục tiêu**, ví dụ tìm chìa khóa, phá cửa hoặc nhờ đồng đội mở. Đánh đổi là chi phí lập kế hoạch, khó dự đoán kết quả nếu mô hình precondition/effect thiếu dữ liệu, và nhu cầu replan khi thế giới thay đổi.

### Những mô hình lai đáng cân nhắc

| Mô hình | Phù hợp khi | Cẩn trọng |
| --- | --- | --- |
| **Utility AI + BT** | Utility chọn mục tiêu/hành vi cấp cao; BT thi hành một lựa chọn có nhiều bước. | Phải quản lý đổi mục tiêu và abort subtree đang Running. |
| **GOAP + BT/FSM** | Planner chọn chuỗi việc; BT/FSM thực hiện mỗi action và báo thành công/thất bại. | Preconditions/effects phải khớp gameplay thực. |
| **HFSM + BT** | HFSM quản lý cấp lớn (Alive/Stunned/Dead), BT điều khiển chiến đấu trong Alive. | Tránh hai lớp cùng tranh quyền locomotion/combat. |
| **HTN (Hierarchical Task Network)** | Nhiệm vụ có thể phân rã thành các phương pháp nhiều bước theo ngữ cảnh. | Tác giả phải duy trì phương pháp phân rã và điều kiện hợp lệ. |

**Không mô hình nào tự làm AI “thông minh”** nếu perception sai, NavMesh không tồn tại, hợp đồng gameplay không nhất quán hoặc nội dung hành vi thiếu. Chọn mô hình giúp **tổ chức quyết định**, không thay thế thiết kế trò chơi.

## 10. Đánh giá phương án bằng tiêu chí cụ thể

Trước khi đổi từ FSM sang BT hay từ BT sang planner, hãy liệt kê nhu cầu của trò chơi:

| Câu hỏi | Chỉ báo phù hợp |
| --- | --- |
| Có bao nhiêu hành vi và điều kiện ngắt? | Ít hành vi ít ưu tiên: FSM; nhiều tổ hợp ưu tiên: BT/HFSM. |
| Hành vi có cấu trúc nhiệm vụ nhiều bước? | Sequence/subtree BT hoặc HTN/GOAP. |
| Có nhiều mục tiêu cạnh tranh với mức độ hấp dẫn liên tục? | Utility AI, có hysteresis. |
| Cùng một mục tiêu có thể đạt bằng nhiều kế hoạch khác nhau? | GOAP/HTN, nếu thực sự cần search/planning. |
| Có thể giải thích “vì sao NPC chọn X”? | FSM transition trace, BT node trace, utility score trace hoặc planner trace. |
| Có tái sử dụng giữa nhiều loại enemy? | BT subtree, HFSM state hoặc dữ liệu action có hợp đồng rõ. |
| Có nhiều AI đồng thời trên mobile/console? | Ưu tiên mô hình có ngân sách tick, perception/navigation phân tầng và dễ profile. |
| Team thiết kế có cần chỉnh hành vi không viết C#? | Cân nhắc công cụ authoring/visual BT hoặc data-driven model, cùng validation. |

Nên xây **prototype đại diện**: một enemy tuần tra, truy đuổi, đánh và mất dấu; sau đó thêm một thay đổi thật như “nghe tiếng động” hoặc “bỏ chạy khi HP thấp”. Ghi số node/state bị sửa, số lỗi phát sinh, thời gian debug và chi phí runtime. Những dữ liệu này hữu ích hơn việc chọn BT chỉ vì nó được gọi là “nâng cao”.

## 11. Chi phí tick, hủy tác vụ và hiệu năng

BT có thể rất nhẹ khi condition chỉ đọc biến có sẵn, nhưng đắt khi mỗi tick gọi `Physics.Raycast`, tìm mọi enemy, truy vấn đường NavMesh hoặc cấp phát nhiều đối tượng.

### Những nguồn chi phí cần nhận diện

- **Decision tick:** số node được đánh giá mỗi NPC mỗi giây; reactive selector có thể kiểm tra lại nhiều condition thường xuyên.
- **Perception:** raycast, sphere overlap, tìm mục tiêu trong vùng nhìn, cập nhật bộ nhớ vị trí cuối.
- **Navigation:** tính lại đường, xử lý `SetDestination`, tránh va chạm, các truy vấn NavMesh.
- **Actuation:** Animator, vũ khí, hiệu ứng và chuyển động vật lý.
- **Bộ nhớ/GC:** tạo closure, danh sách mới hoặc object node mới trong `Update` có thể gây cấp phát không cần thiết. Nên dựng tree một lần, tái sử dụng node/blackboard.

Ví dụ: nếu có **100 NPC**, mỗi NPC tick **10 lần/giây** thì có **1.000 lượt tick gốc/giây**. Nếu mỗi lượt đánh giá 8 node, lượng đánh giá vào khoảng **8.000 node/giây**, *trước khi* tính chi phí cảm biến và navigation. Con số này chỉ minh họa cách lập ngân sách; thời gian CPU thực tế phải đo, vì một raycast có thể đắt hơn nhiều phép so sánh số.

Các biện pháp phù hợp:

1. **Phân tần:** perception xa có thể cập nhật thưa hơn perception trong combat; quyết định chiến đấu cần phản ứng nhanh hơn hành vi xa màn hình.
2. **Hạn chế repath:** chỉ tính lại đường khi cần, theo thời gian hoặc target di chuyển đủ xa.
3. **Hủy hành vi đúng cách:** một action `Running` cần cơ chế abort khi chuyển nhánh/disable prefab; dọn coroutine, reservation, animation và lệnh movement.
4. **Cache và chia sẻ dữ liệu đọc hợp lý:** ví dụ danh sách mục tiêu đã được hệ perception lập chỉ mục; tránh `FindObjectsOfType` trong nhiều condition.
5. **Profile trên Player:** đo CPU main thread, Physics, Navigation, Animator, GC và độ ổn định frame rate trên thiết bị đích.

Hãy xác định **giới hạn độ trễ ra quyết định**. Tick 5 Hz đồng nghĩa sự kiện có thể đợi tới khoảng 0,2 giây trước lượt đánh giá tiếp theo, chưa tính thời gian động tác; có thể chấp nhận với NPC tuần tra nhưng không đủ nhạy cho một số phản ứng né đòn. Một kiến trúc kết hợp **event báo nguy cấp** và tick định kỳ sẽ hợp lý khi cần.

## 12. Kiểm thử và quan sát hành vi

Một Behavior Tree “chạy được” chưa chắc “đúng”. Tối thiểu cần log/hình dung:

- Nhánh nào đang `Running`; nhánh nào vừa `Success` hoặc `Failure`.
- Điều kiện perception đang đọc gì, dữ liệu có mới không, tại sao chọn ưu tiên đó.
- `NavMeshAgent` đã nhận đích nào, `pathPending`/`pathStatus` và `remainingDistance` ra sao.
- Bao nhiêu lần chuyển Patrol ↔ Chase ↔ Attack trong một khoảng thời gian.
- Có action cũ tiếp tục gây hiệu ứng sau khi bị ngắt không.

### Ma trận kiểm thử

| Ca | Dữ kiện | Hành vi mong đợi |
| --- | --- | --- |
| Không có target | `target = null` | Patrol, không `NullReferenceException`. |
| Target xa hơn sightRange | Có waypoint hợp lệ | Patrol. |
| Target vào tầm truy đuổi | Ngoài attackRange | Chase, cập nhật đích theo chu kỳ. |
| Target vào tầm đánh | Khoảng cách nhỏ hơn attackRange | Attack, ngừng chạy; không spam log đánh mỗi frame. |
| Target rời tầm đánh | Vẫn trong sightRange | Chase trở lại. |
| Target biến mất | `Destroy(target.gameObject)` | Không cố truy cập Transform đã hủy; Patrol. |
| Waypoint không hợp lệ | `patrolPoints` chứa phần tử null hoặc không thể tới | Báo/giải quyết `Failure` theo chính sách. |
| Agent đứng ngoài NavMesh | `isOnNavMesh = false` | Không gọi SetDestination vô điều kiện; thông báo lỗi cấu hình khi debug. |
| Target sau tường | Chỉ dùng distance condition của demo | Vẫn có thể Chase; sau khi bổ sung LOS, phải nhận diện tường. |
| Nhiều NPC | Cùng loại prefab nhưng target/waypoint khác | Mỗi NPC có blackboard/timer/đường riêng; không rò trạng thái. |
| Disable prefab giữa Chase | Agent có path đang chạy | Cleanup/stop; không để coroutine hoặc lệnh cũ tiếp diễn. |

### Thước đo có ích

Không chỉ đo FPS. Hãy đo **thời gian phản ứng phát hiện → Chase**, **thời gian Chase → Attack**, **số lần chuyển trạng thái bất thường**, **tỉ lệ hành động thất bại**, **số lần repath mỗi giây**, **CPU/GC ở 10/50/100 NPC**, và **khả năng người thiết kế giải thích quyết định từ log**. Dùng cùng scene, cùng waypoint, cùng loại target và cùng thiết bị khi so sánh FSM/BT/Utility AI.

## 13. Bài thực hành: đánh giá mô hình khi mở rộng hành vi

**Bối cảnh:** một game hành động 3D có 20 lính gác trên cùng bản đồ. Mỗi lính có `NavMeshAgent`, tầm phát hiện 10 đơn vị, tầm đánh 1,7 đơn vị; có đường tuần tra gồm 3 waypoint. Gameplay muốn thêm hai yêu cầu: **đến xem nơi có tiếng động** và **bỏ chạy nếu HP dưới 25%**.

**Phần A — Behavior Tree:**

1. Dựng scene `GuardBTLab` theo mục 7; thử một lính gác trước khi nhân rộng thành prefab.
2. Quan sát ba trạng thái Patrol/Chase/Attack. Xác định branch nào đang `Running` trong từng tình huống.
3. Phác thảo cách thêm `InvestigateNoise` với dữ liệu `lastHeardPosition` và timeout của tiếng động. Chỉ rõ khi mất mục tiêu thì chạy nhánh nào.
4. Thêm `Retreat` ưu tiên cao hơn Attack khi `HealthRatio < 0.25`. Xác định cách hủy Chase/Attack và ai đặt điểm trốn an toàn.
5. Không cần lập trình toàn bộ hệ thống âm thanh/chiến đấu chỉ để chứng minh cây: có thể tạo các cờ/cấu hình debug trong Inspector rồi đánh giá logic với dữ kiện rõ.

**Phần B — So sánh phương án:**

| Yêu cầu | FSM/HFSM | BT | Utility AI / GOAP |
| --- | --- | --- | --- |
| Thêm Investigate | Thêm state và transition; có thể nhóm trong HFSM. | Thêm một Sequence trước Patrol. | Thêm action/goal và quy tắc score/plan. |
| Retreat khi HP thấp | Transition ưu tiên cao vào Retreat. | Condition + nhánh ưu tiên; cần abort đúng. | Điểm Retreat tăng theo nguy hiểm; GOAP nếu cần kế hoạch trốn nhiều bước. |
| Đổi ưu tiên lúc đang đánh | Transition/interrupt được định nghĩa. | Reactive Selector hoặc abort decorator. | Scheduler chấm lại utility/replan với chính sách chống dao động. |
| Giải thích quyết định | Trace transition. | Trace đường tick và node status. | Log score hoặc kế hoạch và chi phí. |

**Phần C — Đo và đánh giá:** chạy lần lượt 1, 20 và 50 NPC trong cùng scene; dùng Profiler ghi CPU, GC, thời gian Physics/Navigation và số lần `SetDestination`. Ghi rõ phần perception và pathfinding có được thay đổi hay không, vì nếu mỗi bản dùng thuật toán cảm biến khác nhau thì không thể kết luận mô hình quyết định nào “nhanh hơn” chỉ từ FPS.

**Tiêu chí đạt:** bạn giải thích được lý do chọn mô hình cho game này, chỉ ra ít nhất một rủi ro ngắt hành vi, một đường thất bại của NavMesh và một kết quả đo có thể lặp lại. Không được kết luận mô hình nào thắng chỉ từ số dòng code hoặc một lần chạy.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Vì sao xảy ra | Hướng khắc phục |
| --- | --- | --- |
| BT quá sâu, khó biết đang ở đâu | Lạm dụng decorator/subtree và condition lặp. | Đặt tên rõ, xem trace từng tick, giới hạn tầng, tách subtree theo mục tiêu. |
| NPC đang Attack vẫn tự chạy về phía target | Chase chưa được ngắt, NavMeshAgent còn lệnh cũ. | Một nơi sở hữu locomotion; hỗ trợ OnExit/Abort và stop path. |
| Enemy cứ đổi giữa Attack và Chase ở ngưỡng | Điều kiện gần bằng nhau và thiếu hysteresis. | Dùng ngưỡng vào/ra khác nhau hoặc thời gian duy trì trạng thái. |
| Cây báo thành công khi đường đi không tới đích | Chỉ kiểm tra `SetDestination` trả true. | Đọc `pathPending`, `pathStatus`, khoảng cách và timeout. |
| Logic “nhìn thấy” qua tường | Chỉ xét khoảng cách. | Perception có góc nhìn, raycast che khuất và bộ nhớ mục tiêu. |
| Mỗi NPC chiếm nhiều CPU | Tick/raycast/repath quá thường xuyên. | Phân tần, cache, ngân sách và profile. |
| BT làm hỏng gameplay khi đổi scene | Callback/coroutine/action Running không được cleanup. | Quy tắc lifecycle và cancel rõ ràng. |
| GOAP chọn kế hoạch vô lý | Preconditions/effects không phản ánh thế giới game. | Kiểm chứng model world state và replan khi thất bại. |
| Utility AI đổi hành động liên tục | Score dao động gần nhau. | Hysteresis, cooldown và commitment. |
| Cả BT và Animator đều quyết định vị trí | Nhiều nguồn sở hữu chuyển động. | Tách Decision khỏi motor, xác định quyền sử dụng root motion. |

## 15. Tự kiểm tra kiến thức

Hãy trả lời trước khi xem phần đối chiếu:

1. Trong BT, điểm khác nhau giữa `Success`, `Failure` và `Running` là gì?
2. Một priority Selector làm gì khi child đầu tiên `Failure`, child thứ hai `Running`?
3. Vì sao Reactive Selector có thể phản ứng với mục tiêu vào tầm đánh nhanh hơn Memory Selector đang Chase?
4. Khi chuyển từ Chase sang Attack, việc quan trọng nào cần thực hiện ngoài chọn đúng nhánh?
5. Vì sao `NavMeshAgent.SetDestination` trả về true chưa đủ kết luận nhân vật sẽ tới đích?
6. Với một enemy chỉ có Idle/Chase/Attack, có nhất thiết phải dùng BT thay vì FSM không?
7. Utility AI và GOAP khác nhau về loại quyết định mà chúng giải quyết tốt nhất như thế nào?
8. Vì sao không thể so sánh chi phí BT và FSM công bằng nếu bản BT raycast mỗi frame còn FSM không raycast?

**Gợi ý đối chiếu:**

1. `Success` là hoàn tất tốt, `Failure` là không thỏa/không thực hiện được, `Running` là đang tiếp diễn.
2. Selector tiếp tục từ child đầu bị `Failure` tới child thứ hai, rồi trả `Running` và không thử các child sau trong tick đó.
3. Reactive Selector kiểm tra lại các nhánh ưu tiên ở mỗi tick; Memory Selector có thể giữ child đang Running và chưa xét nhánh Attack.
4. Dừng/cleanup điều hướng và action cũ theo hợp đồng để nhân vật không vừa đánh vừa chạy.
5. Hệ thống còn cần tính đường; kết quả có thể Partial/Invalid, bị chặn hoặc mục tiêu đã đổi vị trí.
6. **Không.** FSM đơn giản có thể dễ đọc và ít chi phí hơn với số trạng thái nhỏ.
7. Utility AI **chấm điểm và chọn hành động** theo hoàn cảnh; GOAP **tìm chuỗi hành động** thỏa một mục tiêu từ preconditions/effects.
8. Chi phí raycast thuộc perception, không thể quy hoàn toàn cho cơ chế decision tree. Phải giữ cùng workload và đo từng phần.

**Kết luận:** Behavior Tree hữu ích khi NPC có **nhiều hành vi ưu tiên, điều kiện ngắt và nhu cầu tái sử dụng nhánh**, nhưng vẫn cần quản lý `Running`, abort, blackboard và giới hạn chi phí. FSM/HFSM phù hợp khi trạng thái rõ ràng, Utility AI phù hợp khi nhiều nhu cầu cạnh tranh, còn GOAP/HTN hữu ích khi phải lập kế hoạch nhiều bước. Hãy chọn theo **độ phức tạp thật của gameplay**, luôn tách perception–decision–navigation, và xác minh hành vi bằng kịch bản cùng số đo trên Player ở thiết bị đích.
