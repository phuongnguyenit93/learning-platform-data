# Thiết kế tuần tra, truy đuổi, tấn công và rút lui cho AI trong Unity

> **Chương:** AI và điều hướng  
> **Phạm vi GAME_UNITY:** Xây dựng và phát hành game Unity với scene, GameObject, prefab, C# và `MonoBehaviour`; phối hợp AI với NavMesh, vật lý, animation, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế một **finite state machine (FSM)** cho NPC gồm `Patrol`, `Chase`, `Attack` và `Retreat`, có trạng thái `Dead` kết thúc.
2. Tạo NavMesh, cấu hình `NavMeshAgent`, waypoint và điểm rút lui; phân biệt **đường đi hợp lệ** với **mục tiêu nhìn thấy được**.
3. Xử lý cảm biến tầm nhìn bằng khoảng cách, góc nhìn và phép kiểm tra vật cản; cho NPC nhớ vị trí cuối của người chơi trong thời gian giới hạn.
4. Dùng ngưỡng khác nhau khi vào/ra phạm vi tấn công, cooldown và điều kiện máu để tránh NPC đổi state liên tục.
5. Viết một `MonoBehaviour` điều phối state/di chuyển và phát **yêu cầu tấn công**, trong khi hệ thống sát thương xử lý kết quả.
6. Kiểm tra các tình huống đường đi không hoàn chỉnh, mất dấu, pause, respawn và hiệu năng khi nhiều NPC hoạt động.

## 1. Một NPC có hành vi nhất quán cần những gì?

Xét một bảo vệ trong game 3D: khi bình thường đi qua ba điểm canh gác, nhìn thấy người chơi thì truy đuổi, đến gần và có tầm nhìn trực tiếp thì tấn công, bị thương nặng thì rút về điểm an toàn. Nếu bị hạ gục, NPC ngừng ra quyết định.

Không nên triển khai bằng bốn script cùng đổi `NavMeshAgent.destination` trong `Update`. Mỗi script có thể ghi đè script khác: tuần tra kéo NPC ra khỏi mục tiêu, truy đuổi phá animation đánh, còn lệnh rút lui mất tác dụng vì một lệnh SetDestination đến sau.

Nên có **một nơi sở hữu quyết định hành vi**:

```text
Player / World
      |
      v
Perception: khoảng cách + FOV + vật cản
      |
      v
Guard AI State Machine
├── Patrol  : chọn waypoint
├── Chase   : đến vị trí người chơi/điểm thấy cuối
├── Attack  : giữ khoảng cách, gửi attack request theo cooldown
├── Retreat : đến điểm an toàn, chờ điều kiện hồi phục
└── Dead    : dừng hành vi
      |
      +--> NavMeshAgent: yêu cầu di chuyển
      +--> Combat System: yêu cầu tấn công
      +--> Animator/Audio: phản ánh state
```

**Phân chia trách nhiệm:** AI quyết định *làm gì*, NavMesh giải bài toán *đi đường nào*, hệ thống combat quyết định *đòn nào gây sát thương*, Animator/VFX/Audio trình diễn kết quả. Không coi việc NPC đang phát clip Attack là bằng chứng rằng sát thương đã được phép xảy ra.

## 2. State, sự kiện và luật chuyển

| State | Hành vi chính | Điều kiện rời state |
| --- | --- | --- |
| **Patrol** | Đi tuần tự qua waypoint; phát hiện đối tượng đáng chú ý. | Thấy người chơi → Chase; máu thấp → Retreat; chết → Dead. |
| **Chase** | Di chuyển đến mục tiêu khi còn thấy, hoặc đến vị trí cuối cùng còn nhớ. | Thấy mục tiêu trong tầm đánh → Attack; mất dấu quá hạn → Patrol; máu thấp → Retreat. |
| **Attack** | Ngừng đuổi sát, quay về phía người chơi, phát yêu cầu đánh theo cooldown. | Mục tiêu ra ngoài tầm/không còn thấy → Chase; máu thấp → Retreat. |
| **Retreat** | Đi đến điểm an toàn; dừng lại, không tấn công khi máu thấp. | Đã về điểm an toàn **và** hồi máu qua ngưỡng quay lại → Patrol. |
| **Dead** | Dừng điều hướng, tấn công và cảm biến. | Chỉ thoát bằng quy trình respawn/reset riêng. |

```mermaid
flowchart TD
    P[Patrol] -->|Thấy Player| C[Chase]
    C -->|Trong tầm + nhìn rõ| A[Attack]
    A -->|Ngoài tầm / khuất| C
    C -->|Mất dấu quá hạn| P
    P -->|HP thấp| R[Retreat]
    C -->|HP thấp| R
    A -->|HP thấp| R
    R -->|Về nơi an toàn + hồi phục| P
    P -->|HP = 0| D[Dead]
    C -->|HP = 0| D
    A -->|HP = 0| D
    R -->|HP = 0| D
```

### 2.1. Thứ tự ưu tiên quyết định

Một frame có thể đồng thời xảy ra: NPC nhìn thấy Player, bị trúng đạn và đạt phạm vi tấn công. Cần thống nhất:

1. **Dead** có ưu tiên cao nhất: HP về 0 thì không tiếp tục bắn.
2. **Retreat** ưu tiên hơn Chase/Attack khi HP chạm ngưỡng rút lui.
3. **Attack** chỉ khi thấy mục tiêu và ở trong tầm.
4. **Chase** cần mục tiêu nhìn thấy hoặc vị trí nhớ còn hiệu lực.
5. **Patrol** là hành vi mặc định.

State machine quyết định chuyển state; code không nên để `OnTriggerEnter`, `OnCollisionEnter`, animation event hoặc một Behaviour khác tự đổi destination tùy tiện.

### 2.2. Hysteresis chống dao động

Nếu NPC **vào Attack ở 2 m và rời Attack cũng đúng 2 m**, người chơi đứng ngay ranh giới có thể khiến NPC đổi `Chase ↔ Attack` liên tục. Dùng hai ngưỡng:

- **Attack enter:** khoảng cách ≤ `2,0 m` và có line of sight.
- **Attack exit:** khoảng cách > `2,7 m` **hoặc** mất line of sight.

Tương tự với HP: bắt đầu Retreat khi máu ≤ **25%**, chỉ quay về tuần tra sau khi **về điểm an toàn** và hồi đến ≥ **70%**. Đây là quy tắc gameplay minh họa, không phải tham số Unity bắt buộc. Hai ngưỡng cách nhau ngăn state lắc qua lại khi chỉ hồi chút máu.

## 3. Chuẩn bị NavMesh và NavMeshAgent

### 3.1. Dựng scene và bake

Các phiên bản Unity hiện đại có thể dùng package **AI Navigation** (`com.unity.ai.navigation`), cung cấp `NavMeshSurface` và những công cụ bake/runtime tương ứng. Giao diện Navigation ở các dự án cũ có thể khác; hãy kiểm tra phiên bản Unity/package đang dùng.

Tạo scene thử:

```text
GuardArena
├── Environment
│   ├── Ground                 (Collider, hình học walkable)
│   ├── Wall                   (Collider, chặn tầm nhìn)
│   └── NavigationRoot         (NavMeshSurface)
├── Player                     (Transform + Collider/gameplay)
├── Guard                      (NavMeshAgent + GuardTacticsAI)
├── PatrolPoints
│   ├── Point_A
│   ├── Point_B
│   └── Point_C
└── SafePoint                  (đích rút lui trên NavMesh)
```

1. Cài/kiểm tra **AI Navigation**; thêm `NavMeshSurface` vào object quản lý hình học cần bake.
2. Chọn phạm vi thu thập đối tượng, layer/geometry phù hợp; không vô tình đưa các vật thể trang trí không walkable vào bề mặt đi được.
3. Cấu hình loại **Agent Type** với radius/height/step height/max slope phù hợp kích thước NPC.
4. Bake NavMesh, quan sát vùng đi được, mép hành lang, cầu thang và cửa.
5. Đặt `Guard` và các `PatrolPoints`/`SafePoint` trên hoặc đủ gần vùng NavMesh thích hợp.
6. Gắn `NavMeshAgent` vào Guard, kiểm tra **Agent Type**, Radius, Height, Speed, Acceleration, Angular Speed, Stopping Distance, Auto Braking.
7. Đảm bảo `NavMeshAgent` của Guard và `NavMeshSurface` có **Agent Type tương thích**.

**NavMesh là dữ liệu định tuyến**, không phải Collider. Bức tường muốn chặn NPC vật lý/camera/đạn vẫn cần cấu hình collider thích hợp; NavMesh chỉ cho biết vùng Agent có thể đi theo thiết kế. Cũng không coi “Player nằm gần NPC” là chắc chắn có đường đi qua một tường hoặc tầng khác.

### 3.2. Giá trị demo và cách hiểu

| Thuộc tính | Giá trị thử | Tác động |
| --- | ---: | --- |
| NavMeshAgent Speed | 3,5 unit/s | Tốc độ tối đa dọc đường đi, tùy steering/acceleration. |
| Acceleration | 8 unit/s² | Độ nhanh khi đổi tốc độ. |
| Angular Speed | 360°/s | Tốc độ quay tối đa theo cơ chế Agent. |
| Stopping Distance | 0,25 unit khi tuần tra | Agent cố dừng gần điểm đến, không nhất thiết trùng tuyệt đối. |
| Attack enter / exit | 2,0 / 2,7 unit | Guard để vào/ra Attack. |
| Vision radius / FOV | 12 unit / 110° | Phạm vi kiểm tra tầm nhìn. |
| Repath interval | 0,3 s | Khoảng cách giữa các yêu cầu cập nhật đường đuổi. |
| Lose-memory duration | 2,0 s | Thời gian còn theo điểm thấy cuối sau khi mất dấu. |

Các thông số này chỉ để dựng bài thử. Số lượng NPC, quy mô map, animation, collider và camera quyết định cảm giác cuối cùng. Khi NPC bị rung/đảo hướng, kiểm tra cả logic state **và** steering/obstacle avoidance, không tăng Speed/Angular Speed theo cảm tính.

## 4. Cảm biến: nhìn thấy không đồng nghĩa có đường đi

Một AI truy đuổi tốt thường kết hợp ba điều kiện khi xác nhận nhìn thấy người chơi:

1. **Distance:** Player nằm trong bán kính `visionRange`.
2. **Field of view:** hướng về Player nằm trong nửa góc nhìn mỗi bên trục trước NPC.
3. **Line of sight:** giữa mắt NPC và điểm quan sát ở Player không có collider vật cản thuộc `obstacleLayers`.

```text
             Field of view ~110°
                 \       /
                  \     /
                   Guard ---------- Player
                      \      x
                       \  Wall     (che ray -> không nhìn rõ)

NavMeshAgent.pathStatus trả lời chuyện đường đi,
không trả lời chuyện Player có đang bị tường che hay không.
```

### 4.1. Cấu hình Physics Layer cho raycast

`obstacleLayers` nên chứa **tường/vật cản tầm nhìn**, không chứa collider của chính NPC hay Player nếu ray dùng để kiểm tra **chướng ngại** giữa hai điểm. Nếu mask chứa Player collider, `Linecast` có thể coi Player là “vật cản” và báo không nhìn thấy.

Ray hướng từ `EyeAnchor` của NPC đến một điểm hợp lý ở Player (ví dụ cao hơn chân 1 m). Với đối tượng lớn hoặc có vật che chỉ một phần, một ray đơn có thể báo khuất dù vẫn thấy đầu/vai: game nâng cao có thể lấy nhiều điểm quan sát. Tránh tăng hàng loạt ray cho mọi NPC mỗi frame nếu không cần.

**Tần suất cảm biến:** với 100 NPC, mỗi NPC raycast mỗi frame có thể tạo nhiều truy vấn không cần thiết. Mẫu trong bài dùng khoảng `0,15 s` giữa hai lần cảm biến và `0,3 s` giữa hai lần cập nhật path. Độ trễ vài phần mười giây là trade-off cần đo và cân bằng theo game.

### 4.2. Trí nhớ mục tiêu

Khi Player khuất sau tường, không cần lập tức chuyển về Patrol. Lưu:

- `lastSeenPosition`: nơi Player xuất hiện trong lần quan sát hợp lệ gần nhất.
- `lastSeenTime`: thời điểm thấy cuối.
- `memorySeconds`: thời gian còn cho Chase sau mất dấu.

Trong khoảng nhớ, NPC đi tới vị trí cuối đã thấy. Hết hạn mà không thấy lại thì chuyển Patrol. **Đây là trí nhớ vị trí, không phải AI “biết xuyên tường”.** Không cập nhật `lastSeenPosition` bằng `player.position` mỗi frame khi Player đã bị che.

## 5. Ví dụ C#: FSM tuần tra – truy đuổi – tấn công – rút lui

Tạo file **`GuardTacticsAI.cs`**. Script dùng NavMesh đã bake và ba waypoint cố định, có một điểm rút lui. `AttackRequested` là **ý định tấn công**, không tự trừ máu Player: vũ khí, cooldown nghiệp vụ, hit detection và sát thương do Combat System đảm nhận.

```csharp
using System;
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardTacticsAI : MonoBehaviour
{
    public enum GuardState
    {
        None,
        Patrol,
        Chase,
        Attack,
        Retreat,
        Dead
    }

    [Header("Scene References")]
    [SerializeField] private Transform player;
    [SerializeField] private Transform eyePoint;
    [SerializeField] private Transform[] patrolPoints;
    [SerializeField] private Transform safePoint;
    [SerializeField] private LayerMask obstacleLayers;

    [Header("Perception")]
    [SerializeField, Min(0.1f)] private float visionRange = 12f;
    [SerializeField, Range(1f, 360f)] private float viewAngle = 110f;
    [SerializeField, Min(0.02f)] private float senseInterval = 0.15f;
    [SerializeField, Min(0f)] private float memorySeconds = 2f;

    [Header("Navigation & Combat")]
    [SerializeField, Min(0.1f)] private float attackEnter = 2f;
    [SerializeField, Min(0.1f)] private float attackExit = 2.7f;
    [SerializeField, Min(0.02f)] private float repathInterval = 0.3f;
    [SerializeField, Min(0.05f)] private float arrivalRadius = 0.35f;
    [SerializeField, Min(0.1f)] private float attackCooldown = 1f;
    [SerializeField, Min(0.1f)] private float navSampleRadius = 1f;

    [Header("Retreat")]
    [SerializeField, Min(1f)] private float maxHealth = 100f;
    [SerializeField, Range(0.01f, 0.95f)]
    private float retreatAtRatio = 0.25f;
    [SerializeField, Range(0.05f, 1f)]
    private float rejoinAtRatio = 0.7f;

    private NavMeshAgent agent;
    private GuardState state = GuardState.None;
    private float health;
    private bool simulationEnabled = true;
    private bool targetVisible;
    private bool hasSeenTarget;
    private float lastSeenTime = float.NegativeInfinity;
    private Vector3 lastSeenPosition;
    private float nextSenseTime;
    private float nextRepathTime;
    private float nextAttackTime;
    private int patrolIndex;
    private bool retreatGoalRequested;
    private bool retreatArrived;
    private bool hasDestination;
    private Vector3 requestedDestination;

    public GuardState CurrentState => state;
    public float HealthRatio => health / Mathf.Max(1f, maxHealth);
    public event Action<Transform> AttackRequested;
    public event Action Died;

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();
        health = Mathf.Max(1f, maxHealth);
    }

    private void Start()
    {
        if (agent == null || !agent.isOnNavMesh || player == null
            || safePoint == null || patrolPoints == null
            || patrolPoints.Length == 0)
        {
            Debug.LogError(
                "Guard cần NavMesh, Player, SafePoint và waypoints.",
                this);
            enabled = false;
            return;
        }

        if (rejoinAtRatio <= retreatAtRatio)
        {
            Debug.LogError(
                "Ngưỡng trở lại phải lớn hơn ngưỡng rút lui.",
                this);
            enabled = false;
            return;
        }

        ChangeState(GuardState.Patrol);
    }

    private void Update()
    {
        if (!simulationEnabled || state == GuardState.Dead
            || agent == null || !agent.isOnNavMesh)
            return;

        if (Time.time >= nextSenseTime)
        {
            nextSenseTime = Time.time + senseInterval;
            targetVisible = CanSeePlayer();

            if (targetVisible)
            {
                hasSeenTarget = true;
                lastSeenTime = Time.time;
                lastSeenPosition = player.position;
            }
        }

        // Sức khỏe ưu tiên hơn các chuyển động/tấn công bình thường.
        if (HealthRatio <= retreatAtRatio
            && state != GuardState.Retreat)
            ChangeState(GuardState.Retreat);

        switch (state)
        {
            case GuardState.Patrol: TickPatrol(); break;
            case GuardState.Chase: TickChase(); break;
            case GuardState.Attack: TickAttack(); break;
            case GuardState.Retreat: TickRetreat(); break;
        }
    }

    private void TickPatrol()
    {
        if (targetVisible)
        {
            ChangeState(GuardState.Chase);
            return;
        }

        if (Time.time < nextRepathTime) return;

        if (!agent.pathPending
            && (!agent.hasPath || ReachedDestination()
                || agent.pathStatus != NavMeshPathStatus.PathComplete))
        {
            MoveToNextWaypoint();
            nextRepathTime = Time.time + repathInterval;
        }
    }

    private void TickChase()
    {
        if (targetVisible
            && Vector3.Distance(transform.position, player.position)
                <= attackEnter)
        {
            ChangeState(GuardState.Attack);
            return;
        }

        if (!targetVisible && (!hasSeenTarget
            || Time.time - lastSeenTime > memorySeconds))
        {
            ChangeState(GuardState.Patrol);
            return;
        }

        if (Time.time < nextRepathTime) return;
        nextRepathTime = Time.time + repathInterval;

        Vector3 goal = targetVisible
            ? player.position : lastSeenPosition;

        if (!TrySetGoal(goal))
            ChangeState(GuardState.Patrol);
    }

    private void TickAttack()
    {
        if (!targetVisible || player == null
            || Vector3.Distance(transform.position, player.position)
                > attackExit)
        {
            ChangeState(GuardState.Chase);
            return;
        }

        Vector3 look = player.position - transform.position;
        look.y = 0f;
        if (look.sqrMagnitude > 0.001f)
        {
            Quaternion desired = Quaternion.LookRotation(look);
            transform.rotation = Quaternion.RotateTowards(
                transform.rotation, desired, 360f * Time.deltaTime);
        }

        if (Time.time < nextAttackTime) return;
        nextAttackTime = Time.time + attackCooldown;
        AttackRequested?.Invoke(player);
    }

    private void TickRetreat()
    {
        if (!retreatGoalRequested && Time.time >= nextRepathTime)
        {
            nextRepathTime = Time.time + 1f;
            retreatGoalRequested = TrySetGoal(safePoint.position);
            if (!retreatGoalRequested)
            {
                Debug.LogWarning(
                    "SafePoint chưa có NavMesh/path hợp lệ.", this);
                agent.isStopped = true;
                return;
            }
        }

        if (!retreatArrived && ReachedDestination())
        {
            retreatArrived = true;
            agent.isStopped = true;
        }

        // Giữ nguyên Retreat khi HP thấp; hệ thống chữa trị
        // quyết định khi nào có đủ máu để quay lại nhiệm vụ.
        if (retreatArrived && HealthRatio >= rejoinAtRatio)
            ChangeState(GuardState.Patrol);
    }

    private void ChangeState(GuardState next)
    {
        if (state == next || state == GuardState.Dead)
            return;

        state = next;
        if (agent == null || !agent.isOnNavMesh) return;

        agent.isStopped = !simulationEnabled
            || next == GuardState.Attack
            || next == GuardState.Dead;

        if (next == GuardState.Attack
            || next == GuardState.Dead)
            agent.ResetPath();

        if (next == GuardState.Patrol)
        {
            agent.stoppingDistance = 0.2f;
            if (simulationEnabled) MoveToNextWaypoint();
            nextRepathTime = Time.time + repathInterval;
        }
        else if (next == GuardState.Chase)
        {
            agent.stoppingDistance = Mathf.Max(
                0.1f, attackEnter * 0.75f);
            nextRepathTime = 0f;
        }
        else if (next == GuardState.Attack)
        {
            nextAttackTime = Time.time; // Bắn ngay nếu cooldown hợp lệ.
        }
        else if (next == GuardState.Retreat)
        {
            agent.stoppingDistance = arrivalRadius;
            nextRepathTime = 0f;
            retreatGoalRequested = false;
            retreatArrived = false;
        }
    }

    private void MoveToNextWaypoint()
    {
        // Bỏ qua điểm null hoặc không gần NavMesh.
        for (int i = 0; i < patrolPoints.Length; i++)
        {
            Transform point = patrolPoints[patrolIndex];
            patrolIndex = (patrolIndex + 1) % patrolPoints.Length;

            if (point != null && TrySetGoal(point.position))
                return;
        }

        agent.isStopped = true;
        Debug.LogWarning("Không có waypoint dùng được.", this);
    }

    private bool TrySetGoal(Vector3 worldPoint)
    {
        if (agent == null || !agent.isOnNavMesh)
            return false;

        if (!NavMesh.SamplePosition(
                worldPoint, out NavMeshHit navHit,
                navSampleRadius, agent.areaMask))
            return false;

        bool accepted = agent.SetDestination(navHit.position);
        if (accepted)
        {
            requestedDestination = navHit.position;
            hasDestination = true;
            agent.isStopped = !simulationEnabled
                || state == GuardState.Attack
                || state == GuardState.Dead;
        }
        return accepted;
    }

    private bool ReachedDestination()
    {
        if (!hasDestination || agent.pathPending)
            return false;

        float radius = Mathf.Max(
            arrivalRadius, agent.stoppingDistance);

        // Agent có thể hết path khi đã tới điểm; đối chiếu
        // với đích mà script thực sự đã yêu cầu.
        if (!agent.hasPath)
            return Vector3.Distance(
                transform.position, requestedDestination) <= radius;

        return agent.pathStatus == NavMeshPathStatus.PathComplete
            && !float.IsInfinity(agent.remainingDistance)
            && agent.remainingDistance <= radius
            && agent.velocity.sqrMagnitude <= 0.04f;
    }

    private bool CanSeePlayer()
    {
        if (player == null) return false;

        Vector3 eye = eyePoint != null
            ? eyePoint.position
            : transform.position + Vector3.up * 1.6f;
        Vector3 target = player.position + Vector3.up;
        Vector3 toTarget = target - eye;

        if (toTarget.sqrMagnitude > visionRange * visionRange)
            return false;

        Vector3 flat = Vector3.ProjectOnPlane(
            toTarget, Vector3.up);
        if (flat.sqrMagnitude > 0.001f
            && Vector3.Angle(transform.forward, flat)
                > viewAngle * 0.5f)
            return false;

        return !Physics.Linecast(
            eye, target, obstacleLayers,
            QueryTriggerInteraction.Ignore);
    }

    // Health/combat system gọi khi NPC nhận sát thương.
    public void ReceiveDamage(float amount)
    {
        if (state == GuardState.Dead || amount <= 0f)
            return;

        health = Mathf.Max(0f, health - amount);
        if (health <= 0f)
        {
            ChangeState(GuardState.Dead);
            Died?.Invoke();
        }
        else if (HealthRatio <= retreatAtRatio)
            ChangeState(GuardState.Retreat);
    }

    public void Heal(float amount)
    {
        if (state == GuardState.Dead || amount <= 0f)
            return;
        health = Mathf.Min(maxHealth, health + amount);
    }

    // Gọi từ GameFlow khi pause/unpause; không reset state.
    public void SetSimulationEnabled(bool value)
    {
        simulationEnabled = value;
        if (agent == null || !agent.isOnNavMesh) return;
        agent.isStopped = !value
            || state == GuardState.Attack
            || state == GuardState.Dead
            || (state == GuardState.Retreat && retreatArrived);
    }

    [ContextMenu("Demo Damage 30")]
    private void DemoDamage() => ReceiveDamage(30f);

    [ContextMenu("Demo Heal 80")]
    private void DemoHeal() => Heal(80f);
}
```

### 5.1. Cách kết nối trong Inspector

1. Đặt `Guard` trên NavMesh đã bake, gắn `NavMeshAgent` và `GuardTacticsAI`.
2. Gán `Player`, `EyePoint` (có thể là child trống ở ngang mắt), ba `PatrolPoints` và `SafePoint`. Mọi waypoint nên ở vùng có thể đi được.
3. Đặt `Obstacle Layers` chỉ gồm **tường/vật chặn thị giác**, không gồm Player hoặc Guard; nếu để mask rỗng thì không kiểm tra được tường che.
4. Bắt đầu với `visionRange = 12`, `viewAngle = 110`, `attackEnter = 2`, `attackExit = 2.7`, `retreatAtRatio = 0.25` và `rejoinAtRatio = 0.7`.
5. Nhấn Play: Guard đi tới waypoint, quay sang Chase khi thấy Player, dừng gần Player để phát AttackRequested, mất dấu thì đuổi tới vị trí cuối và về Patrol sau hạn nhớ.
6. Trong Play Mode, mở menu context component dùng `Demo Damage 30` lặp để HP ≤ 25%; Guard phải sang Retreat và đi về SafePoint. Khi đã tới nơi, dùng `Demo Heal 80` để vượt ngưỡng hồi phục và trở lại Patrol.

**Quan trọng về code mẫu:** `GuardTacticsAI` giữ HP trong ví dụ để minh họa điều kiện rút lui; game thật nên để `HealthComponent` sở hữu máu, phát event cho AI. Khi tách, đừng giữ **hai nguồn HP** độc lập dễ lệch nhau. `AttackRequested` không tự gây sát thương, vì game còn cần xác thực tầm đánh, animation hit window, cooldown, phe phái và trạng thái Player.

### 5.2. Chạy thử một yêu cầu tấn công

Để quan sát event mà không cần xây hệ sát thương ngay, tạo **`GuardAttackDebug.cs`**:

```csharp
using UnityEngine;

public sealed class GuardAttackDebug : MonoBehaviour
{
    [SerializeField] private GuardTacticsAI guard;

    private void OnEnable()
    {
        if (guard != null)
            guard.AttackRequested += OnAttackRequested;
    }

    private void OnDisable()
    {
        if (guard != null)
            guard.AttackRequested -= OnAttackRequested;
    }

    private void OnAttackRequested(Transform target)
    {
        Debug.Log(
            $"Guard yêu cầu tấn công {target.name}.", this);
    }
}
```

Gắn component vào một object active, gán field `guard`. Khi Guard vào Attack, log xuất hiện khoảng một lần mỗi `attackCooldown`. **Đây chỉ là công cụ kiểm thử:** log liên tục của hàng trăm NPC sẽ làm sai phép đo Profiler. Khi tích hợp chiến đấu, một Combat System có thể nhận event này và thực hiện hit test/animation/âm thanh theo luật riêng.

## 6. Đọc path và xử lý NPC bị kẹt

`NavMeshAgent.SetDestination` **trả về việc yêu cầu đích được nhận**, không bảo đảm đã tìm xong đường đi hoàn chỉnh tới đích. Tính toán path có thể bất đồng bộ theo bước engine. Các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Sử dụng đúng |
| --- | --- | --- |
| `pathPending` | Đang tính đường đi. | Chưa vội kết luận không có path hoặc đã tới đích. |
| `hasPath` | Agent hiện có đường đi. | Không tự khẳng định path dẫn chính xác tới mục tiêu mong muốn. |
| `pathStatus` | `PathComplete`, `PathPartial` hoặc `PathInvalid`. | Phân biệt tới được với chỉ tới gần/không tới được. |
| `remainingDistance` | Khoảng cách còn lại dọc path; có thể vô hạn khi chưa biết. | Chỉ xét sau khi `pathPending` kết thúc và trong ngữ cảnh thích hợp. |
| `stoppingDistance` | Khoảng chấp nhận dừng trước đích. | Không so khoảng cách với 0 tuyệt đối. |
| `isOnNavMesh` | Agent đã được gắn với một NavMesh hợp lệ. | Kiểm tra trước khi yêu cầu SetDestination hoặc di chuyển. |
| `isStopped` | Tạm dừng/tiếp tục Agent di chuyển trên path. | Phù hợp Attack/Pause; không đồng nghĩa disable component. |

Mã ví dụ chủ yếu kiểm tra tính khả dụng của mục tiêu qua `NavMesh.SamplePosition` và phản hồi Agent; **chưa phải giải pháp chọn đường đầy đủ** trong một map nhiều tầng, cầu hoặc cổng động. Cụ thể:

- `NavMesh.SamplePosition` tìm điểm gần trên NavMesh, không xác minh **line of sight** và có thể chọn vùng ở tầng khác nếu bán kính tìm quá lớn.
- `SetDestination` trả `true` không đồng nghĩa `pathStatus == PathComplete`. Với việc rút lui có tính sống còn, nên bổ sung kiểm tra PathComplete và điểm đến thực sự.
- `NavMeshObstacle` có thể cản hoặc carve NavMesh theo cấu hình; vật di chuyển nhanh có thể cần avoidance khác với carve để tránh cập nhật NavMesh quá nhiều.
- Với cửa đóng/mở hoặc địa hình biến đổi, phải cập nhật đường đi/links phù hợp; `NavMeshAgent` không tự mở khóa nhiệm vụ.

**Điểm nâng cấp cần chú ý:** trong `TickRetreat` của demo, NPC có thể chờ mãi nếu SafePoint không thể tới vì đường đi chỉ partial; đó là hành vi an toàn hơn “dịch chuyển xuyên tường” nhưng chưa phải gameplay hoàn chỉnh. Ở sản phẩm cần **timeout hoặc đánh giá pathStatus**: thử safe point dự phòng, đứng che chắn gần nhất hoặc báo state `FailedRetreat` cho AI director. Hãy test trường hợp tường/ngõ bị khóa khi Guard đã bắt đầu chạy.

## 7. Rút lui là hành vi chiến thuật, không chỉ chạy ngược hướng

Một cách viết đơn giản `destination = transform.position - (player.position - transform.position)` có thể làm NPC chạy thẳng vào tường, vực, vùng cấm hoặc đi khỏi NavMesh. Cần lựa chọn điểm rút lui có nghĩa:

| Chính sách | Cách thực hiện | Khi phù hợp |
| --- | --- | --- |
| **SafePoint cố định** | Gán một Transform ở vùng an toàn và kiểm tra path. | Guard bảo vệ một khu vực, mức độ phức tạp thấp. |
| **Điểm trú gần nhất** | Chọn trong nhiều cover points theo path/LOS/nguy hiểm. | Game chiến thuật hoặc bắn súng. |
| **Điểm ngẫu nhiên hợp lệ** | Lấy candidate quanh NPC, `NavMesh.SamplePosition` và xác minh path. | Sinh tồn/AI đơn giản, không có cover layout cố định. |
| **Rút lui theo chỉ huy nhóm** | AI director phân công vị trí tránh chen chúc. | Nhiều NPC phối hợp hoặc giữ đội hình. |

Điểm an toàn không nhất thiết là điểm **xa Player nhất theo khoảng cách Euclidean**. Đường đi thực tế, độ che chắn, độ dốc, chướng ngại và thời gian đến nơi đều quan trọng. Nếu chọn điểm nằm sau tường nhưng không có đường đi, NPC có thể mắc kẹt trong state Retreat.

### 7.1. Những điều kiện kết thúc Retreat

Ở ví dụ, AI chỉ trở lại Patrol khi **đã tới điểm an toàn** và HP phục hồi lên **70%**. Nếu không có cơ chế hồi máu, Guard sẽ đứng ở SafePoint vô thời hạn. Đây là **chính sách có chủ ý** để dễ kiểm tra, không phải lỗi NavMesh.

Trong game thật có thể chọn:

- Hồi phục có giới hạn rồi tái gia nhập sau một khoảng cooldown.
- Rút lui đến nơi an toàn và phát tín hiệu cầu cứu, không quay lại đánh.
- Rút lui nhưng vẫn bắn che chắn theo một state phức tạp hơn.
- Rút lui kết thúc bằng `Surrender` hoặc `FleeFromScene` thay vì Patrol.

Chọn một hành vi rõ và đưa vào transition table. Không cho HP tăng 1% lập tức chuyển Chase lại khi đang chạy khỏi Player, vì sẽ khiến NPC đổi hướng liên tục.

## 8. Điều phối với animation, combat và vòng đời

### 8.1. Animation không sở hữu state AI

Animator có thể nhận parameter `Speed` từ `NavMeshAgent.velocity.magnitude` và một enum/bool trạng thái `Attacking`, `Retreating`. Nhưng AI vẫn quyết định việc tấn công. Một animation event tại frame vũ khí chạm mục tiêu **phải kiểm tra** actor còn sống, vẫn ở state hợp lệ, mục tiêu còn trong tầm và session chưa bị đổi.

Nếu animation chạy với Root Motion, cần xác định ai điều khiển vị trí:

- **NavMeshAgent là owner:** thường tắt Apply Root Motion hoặc chỉ dùng animation in-place, để Agent dời root.
- **Animation/root motion là owner:** phải tích hợp `agent.nextPosition`/đường đi với Animator theo quy ước, tránh Agent và Animator cùng viết Transform.

Không bật cả hai hệ cho cùng root rồi tìm cách chữa jitter bằng tăng Angular Speed.

### 8.2. Attack cần hit validation

`AttackRequested` trong ví dụ là đề nghị thực hiện hành động. Combat System nên đánh giá thêm:

1. Guard còn sống, game đang Playing và đang ở state cho phép.
2. Mục tiêu còn hợp lệ, không invulnerable hoặc ngoài team logic.
3. Thời điểm phát đòn/hit window có phù hợp không; weapon cooldown đã đủ chưa?
4. Có cần kiểm tra tầm nhìn/collision **tại thời điểm gây damage**, không chỉ lúc bắt đầu animation?
5. Một attack gây damage tối đa bao nhiêu lần lên mỗi mục tiêu?

Với đạn bay, hệ thống vũ khí tạo projectile/hit scan và phát tín hiệu riêng; với cận chiến, hitbox/motion window phụ thuộc thiết kế. Không tạo damage chỉ vì log AttackRequested đã xuất hiện.

### 8.3. Pause, respawn và object pool

`Time.timeScale = 0` thường làm scaled time ngừng nhưng `Update` vẫn có thể được gọi; một game có pause tùy biến hoặc multiplayer cần một **GamePhase/AI pause service** rõ ràng. Ví dụ cung cấp `SetSimulationEnabled(bool)` để dừng điều hướng và ra quyết định theo policy thay vì chỉ tin vào timeScale.

Khi Guard chết hoặc được trả về pool:

- Dừng Agent, hủy/yêu cầu path cũ và tắt phát attack.
- Gỡ subscriber thuộc session, coroutine, animation event và async callback nếu có.
- Khi spawn lại, **reset state** về Patrol, HP, lastSeenTime, cooldown, waypoint index, trạng thái NavMesh và target reference; `Awake` không chạy lại mỗi lần lấy từ pool.
- Không dùng một `NavMeshAgent` đang off NavMesh để gọi `SetDestination`; nếu teleport cần xem `NavMeshAgent.Warp` và điều kiện gắn lại NavMesh.

**Giới hạn của code minh họa:** script hiện khởi tạo một lượt bằng `Awake/Start` và không cung cấp `ResetForSpawn`; để dùng object pool thật, cần tách rõ `Initialize` một lần và `ResetForSpawn` mỗi lượt, cùng xử lý agent khi parent/scene thay đổi.

## 9. Hiệu năng khi có nhiều NPC

Chi phí AI không chỉ nằm ở FSM. Một NPC thường phát sinh:

- `Physics.Linecast`/Raycast cho tầm nhìn, và phép kiểm tra khoảng cách/FOV.
- Yêu cầu tìm đường từ `NavMeshAgent.SetDestination` và xử lý pathfinding/avoidance.
- Cập nhật steering/rotation, animation, physics/collider, VFX/âm thanh.
- Script `Update`, sự kiện combat và tương tác với đối tượng Player.

Mẫu trong bài đã **throttling** cảm biến/repath; nhưng khi có 100 Guard spawn cùng một frame, tất cả có thể đồng thời raycast hoặc repath đúng cùng mốc 0,15/0,3 giây. Có thể bổ sung:

1. **Stagger** thời điểm cảm biến ban đầu theo ID/slot để phân tán qua nhiều frame.
2. **AI LOD:** NPC ở rất xa camera/Player cập nhật chậm hơn hoặc ngủ khi không ảnh hưởng gameplay.
3. **Bộ lọc rẻ trước đắt:** kiểm tra khoảng cách bình phương rồi FOV, chỉ raycast khi có cơ hội nhìn thấy.
4. **Chỉ repath khi cần:** Player đổi vị trí đủ lớn hoặc path trở nên không hợp lệ, thay vì tìm đường mỗi frame.
5. **Bộ điều phối ngân sách:** giới hạn số truy vấn path/sensing mỗi frame khi game có hàng trăm NPC.
6. **PathStatus & stuck detection:** tránh NPC liên tục yêu cầu một đích không thể tới.

Đo trong Unity Profiler:

| Nhóm | Chỉ số nên xem | Ý nghĩa |
| --- | --- | --- |
| CPU main thread | AI `Update`, Physics queries, scripts, frame time p95/p99. | Phát hiện spike điều khiển. |
| Navigation | Chi phí pathfinding/agent update theo marker có sẵn ở phiên bản Unity. | Biết bottleneck do tìm đường hay tránh nhau. |
| Animation | Animator/SkinnedMeshRenderer CPU/GPU. | Đừng quy mọi chậm cho FSM. |
| Memory/GC | Allocation, số prefab/agent, object pooling. | Phát hiện tạo/hủy không cần thiết. |
| Gameplay | Thời gian phát hiện, độ trễ đổi state, attack interval và tỷ lệ stuck. | Tối ưu nhưng AI vẫn phản hồi phù hợp. |

Ví dụ game hướng **60 FPS** có ngân sách khoảng **16,67 ms cho toàn frame**, không phải 16,67 ms chỉ cho AI. Đừng hạ vision interval rất lớn để tăng FPS nếu Guard nhìn Player sau 2 giây và làm hỏng gameplay. Dùng **player build trên PC/Android hoặc thiết bị đích** để đo, vì Editor có thể khác hiệu năng runtime.

## 10. Lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Guard đứng yên ngay đầu scene | Chưa bake NavMesh, sai Agent Type hoặc spawn ngoài NavMesh. | Kiểm tra `isOnNavMesh`, NavMeshSurface, vị trí spawn và Console. |
| Guard đi xuyên hướng “đường thẳng” vào tường | Script thay Transform trực tiếp, thiếu path hoặc collider/NavMesh không khớp. | Để Agent điều khiển root; xem path/collider và animation root motion. |
| Guard không thấy Player dù đứng trước mặt | `obstacleLayers` chứa Player/Guard, EyePoint sai hoặc FOV/range thiếu. | Debug ray, mask, angle và độ cao mục tiêu. |
| Guard thấy Player xuyên tường | Không dùng Linecast hoặc obstacle mask thiếu layer của tường. | Cấu hình layer vật cản và QueryTriggerInteraction rõ ràng. |
| Guard nhìn thấy nhưng không tới được | Điểm target ngoài NavMesh/khác tầng, path partial/invalid. | Xem `pathPending`, `pathStatus` và `NavMesh.SamplePosition`. |
| Guard chuyển Chase/Attack liên tục | Ngưỡng vào/ra bằng nhau, sensing quá thưa hoặc path/rotation chập chờn. | Dùng hysteresis, cooldown và kiểm tra cảm biến. |
| Guard không ngừng bám Player sau khi khuất | Vô tình cập nhật lastSeenPosition bằng vị trí Player khi bị che. | Chỉ cập nhật trong lần cảm biến **nhìn thấy hợp lệ**. |
| Guard đứng mãi ở safe point | Chính sách Retreat yêu cầu hồi đủ HP; không có heal system. | Thiết kế đường hồi máu/surrender hoặc timeout theo game. |
| Guard rút lui nhưng vẫn bắn | Combat script bỏ qua state AI hoặc callback cũ còn chạy. | Combat kiểm tra state/owner/session khi phát damage. |
| Guard bị kẹt ở vị trí đến | SetDestination nhận nhưng path partial, hoặc remainingDistance không còn ý nghĩa. | Xem pathStatus, thời gian kẹt, safe point/waypoint dự phòng. |
| Guard quay giật khi Attack | Agent quay và script quay cùng lúc, animation root motion sửa root. | Một owner rotation, khóa agent rotation khi cần và đồng bộ lại khi Chase. |
| Agent spawn lại không đi | Pool giữ state Dead, agent đang off NavMesh hoặc target cũ. | ResetForSpawn, Warp hợp lệ, gỡ callback từ lượt cũ. |
| 100 Guard gây spike định kỳ | Cùng lúc cảm biến/repath, nhiều callback hoặc animation nặng. | Stagger tick, AI LOD và kiểm tra Timeline Profiler. |

## 11. Bài thực hành: bảo vệ cổng thành

**Tình huống giả định:** Scene Unity 3D có một Guard dùng `NavMeshAgent` tuần tra ba điểm A–B–C, Player di chuyển quanh hai bức tường, một `SafePoint` phía sau cổng. Guard nhìn trong bán kính **12 unit**, góc **110°**; cảm biến mỗi **0,15 s**; đường truy đuổi cập nhật mỗi **0,3 s**; nhớ vị trí Player **2 s**. Guard vào Attack ở **≤ 2,0 unit**, rời Attack khi **> 2,7 unit** hoặc không còn nhìn thấy; cooldown một lần đánh mỗi **1 s**. HP tối đa **100**; rút lui khi HP **≤ 25**, chỉ quay Patrol nếu đến SafePoint và HP **≥ 70**. Game mục tiêu 60 FPS trên Android.

**Yêu cầu:**

1. Vẽ state diagram gồm Patrol, Chase, Attack, Retreat, Dead; ghi **guard** và ưu tiên cho từng chuyển trạng thái.
2. Tạo hierarchy scene, NavMeshSurface, Guard prefab/Agent, waypoint, SafePoint và layer che tầm nhìn.
3. Giải thích vì sao `Vector3.Distance(Guard, Player) < 12` chưa đủ để kết luận đã nhìn thấy; nêu phép kiểm tra FOV và Linecast.
4. Player đứng ở **2,1 unit**, sau đó tiến đến **1,9 unit**, rồi lùi về **2,3 unit**; dự đoán state trong điều kiện luôn nhìn thấy rõ. Nếu Player lùi quá **2,7 unit** thì sao?
5. Khi Guard còn **20 HP**, nêu hành vi rút lui; nếu được hồi **40 HP** ở SafePoint thì có đủ điều kiện quay Patrol chưa? Nếu hồi thêm **15 HP** thì sao?
6. Mô tả cách xử lý khi SafePoint ở phía bên kia cửa đang đóng và `pathStatus = PathPartial`.
7. Thiết kế **ít nhất sáu test**: phát hiện sau tường, mất dấu, đổi Attack/Chase gần ngưỡng, rút lui, chết khi đang đánh, pause, respawn, và đo nhiều NPC trên Android.

### Gợi ý tự đối chiếu

- State chỉ thay đổi theo luật của AI; Dead > Retreat > Attack/Chase > Patrol. NavMeshAgent nhận lệnh di chuyển, không tự quyết cooldown/damage.
- Nhìn thấy cần **khoảng cách + góc + không có vật cản**; một Player có thể gần nhưng ở sau tường hoặc ngoài tầm nhìn.
- Khi cách **2,1**, Guard chưa vào Attack nếu đang Chase; đến **1,9** thì vào Attack; lùi **2,3** vẫn có thể giữ Attack nhờ exit threshold **2,7**. Xa hơn 2,7 thì quay Chase.
- HP **20/100** ≤ 25% → Retreat. Hồi 40 thành **60/100**, chưa đạt 70%; hồi thêm 15 thành **75/100**, đã đạt 70%, được quay Patrol nếu **đã tới SafePoint**.
- Nếu path chỉ partial thì không được tuyên bố đã rút lui thành công. Thử safe point khác, chờ cửa mở hoặc chuyển sang một hành vi dự phòng có kiểm soát.
- Test pass khi Guard không nhìn xuyên tường, không bắn sau khi chết, path failure được phát hiện, không đổi state liên tục và thời gian/frame đạt mục tiêu. Khi tăng số Guard, theo dõi p95/p99 và tần suất truy vấn physics/navigation.

## 12. Checklist trước khi đưa AI vào prefab/game thật

- [ ] Có **một chủ sở hữu FSM** và bảng chuyển trạng thái với guard/ưu tiên rõ ràng.
- [ ] NavMeshSurface được bake đúng Agent Type; spawn và waypoint/safe point nằm ở vùng có thể đi.
- [ ] `NavMeshAgent` không đồng thời tranh quyền root với Rigidbody động/root motion không được phối hợp.
- [ ] Cảm biến phân biệt **distance, FOV, LOS**, mask không chứa nhầm chính Player/Guard.
- [ ] Vị trí nhìn thấy cuối chỉ được lưu khi thật sự thấy Player; trí nhớ có thời hạn.
- [ ] Attack có enter/exit hysteresis, cooldown và validation ở Combat System.
- [ ] Retreat có SafePoint phù hợp, path hợp lệ và điều kiện kết thúc cụ thể.
- [ ] AI kiểm tra `pathPending`, `pathStatus`, `remainingDistance` và có phương án khi đường đi thất bại.
- [ ] HP/Dead có ưu tiên, combat và animation event không gây sát thương ngoài state hợp lệ.
- [ ] Pause, scene unload và object pool có reset/cleanup theo phiên sử dụng.
- [ ] Cảm biến/pathfinding được giới hạn tần suất, phân tán tick và có chính sách AI LOD khi đông NPC.
- [ ] Đã kiểm thử tường che, mất dấu, cận biên Attack, rút lui, chết, respawn và nhiều Player nếu game hỗ trợ.
- [ ] Đã đo CPU, physics/nav queries, animation, GC và frame time trên player build của thiết bị đích.

**Ghi nhớ:** `Patrol`, `Chase`, `Attack` và `Retreat` là **quyết định hành vi**, còn NavMeshAgent chỉ giúp thực thi chuyển động. Một AI ổn định cần cảm biến đúng, ngưỡng vào/ra có hysteresis, trí nhớ giới hạn, đường rút lui hợp lệ và combat kiểm tra quyền tấn công ở thời điểm thực thi. Tách các trách nhiệm này giúp bạn mở rộng từ một Guard sang nhiều enemy prefab mà vẫn dễ kiểm thử và đo hiệu năng.

## Tài liệu tham khảo chính thức

- [Unity AI Navigation package](https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/index.html): NavMeshSurface, điều hướng và quy trình bake theo package.
- [Unity Manual — Navigation and Pathfinding](https://docs.unity3d.com/Manual/nav-Overview.html): các khái niệm NavMesh/Agent/Obstacle.
- [Unity Scripting API — NavMeshAgent](https://docs.unity3d.com/ScriptReference/AI.NavMeshAgent.html): `SetDestination`, `isStopped`, `remainingDistance` và path state.
- [Unity Scripting API — NavMesh.SamplePosition](https://docs.unity3d.com/ScriptReference/AI.NavMesh.SamplePosition.html): tìm vị trí gần trên NavMesh.
- [Unity Scripting API — NavMeshPathStatus](https://docs.unity3d.com/ScriptReference/AI.NavMeshPathStatus.html): PathComplete, PathPartial, PathInvalid.
- [Unity Scripting API — Physics.Linecast](https://docs.unity3d.com/ScriptReference/Physics.Linecast.html): kiểm tra vật cản theo đường ngắm.
- [Unity Manual — Animator](https://docs.unity3d.com/Manual/class-Animator.html): liên kết animation với trạng thái gameplay.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo chi phí CPU/physics/animation và frame time.

> Menu bake, NavMeshSurface và API liên quan AI Navigation có thể thay đổi theo Unity/package version. Khi áp dụng sản phẩm thật, hãy đối chiếu tài liệu đúng bản Unity đang sử dụng, xác minh đường đi trên NavMesh thực tế và đo kết quả bằng player build trên nền tảng mục tiêu.
