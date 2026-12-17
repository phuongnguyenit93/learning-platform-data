# Thiết kế hành vi bằng finite state machine

> **Chương:** AI và điều hướng  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **finite state machine (FSM)** bằng các thành phần: trạng thái, đầu vào/điều kiện chuyển, hành động khi vào–đang ở–rời trạng thái.
2. Thiết kế AI lính gác với bốn trạng thái **Patrol → Chase → Attack → Search** và các trường hợp mất dấu hoặc rời tầm đánh.
3. Viết lớp **FSM thuần C#** có thể kiểm thử độc lập với Scene/MonoBehaviour, rồi nối nó với cảm biến, `NavMeshAgent` và Animator của Unity.
4. Đặt ưu tiên chuyển trạng thái rõ ràng, thêm **hysteresis**, thời gian tìm kiếm và nhịp tấn công để tránh đổi trạng thái liên tục.
5. Phân biệt **FSM quyết định hành vi** với **NavMesh điều hướng**, **Physics phát hiện**, và **Animator biểu diễn chuyển động**.
6. Kiểm tra FSM bằng NUnit/Edit Mode và thử tích hợp trong scene, nhận biết các lỗi thường gặp khi mục tiêu mất dấu, đường đi thất bại hoặc scene bị dỡ.

## 1. Từ chuỗi `if` rời rạc đến mô hình trạng thái

Trong một nguyên mẫu, AI có thể được viết: “nếu thấy Player thì đi tới, nếu ở gần thì đánh, nếu không thấy thì tuần tra”. Khi nhiều điều kiện chồng lấn, mã dễ trở thành một tập `if` không có quy tắc ưu tiên rõ ràng: một frame vừa ra lệnh đuổi theo vừa dừng lại tấn công, animation Walk và Attack cùng bị kích hoạt, hoặc AI lập tức quên Player khi nó vừa khuất sau tường.

**Finite state machine** (máy trạng thái hữu hạn) giải quyết bằng cách quy định: một thực thể ở **một trạng thái hành vi chính** tại một thời điểm, và chỉ chuyển qua trạng thái khác khi đáp ứng **điều kiện (guard/transition condition)** đã thiết kế.

| Thành phần FSM | Định nghĩa | Ví dụ lính gác |
| --- | --- | --- |
| **State** | Chế độ hành vi hiện tại. | `Patrol`, `Chase`, `Attack`, `Search`. |
| **Input / observation** | Dữ kiện AI nhận từ môi trường. | Có nhìn thấy Player? Khoảng cách? Đã hết thời gian tìm? |
| **Transition** | Quy tắc chọn trạng thái kế tiếp. | `Chase → Attack` khi thấy Player và đủ gần. |
| **Entry action** | Việc thực hiện **một lần** khi vào trạng thái. | Khi vào Search, đặt hạn tìm kiếm. |
| **Update action** | Việc thực hiện trong khi trạng thái hoạt động. | Khi Chase, cập nhật điểm đến của NavMeshAgent. |
| **Exit action** | Dọn dẹp hoặc bỏ hiệu ứng của trạng thái cũ. | Ngừng chờ animation tấn công hoặc xóa cờ đặc biệt. |

FSM là mô hình **ra quyết định**, không phải thuật toán tìm đường. Nó chọn “đuổi theo”, còn hệ điều hướng quyết định đi qua hành lang nào. Tương tự, việc thấy mục tiêu cần thông tin từ cảm biến/vật lý; animation diễn tả hành vi đã được quyết định.

```mermaid
flowchart TD
    O[Physics / Perception: nhìn thấy, khoảng cách] --> F[FSM C#: lựa chọn state]
    T[Đồng hồ / nhiệm vụ / sự kiện] --> F
    F --> N[NavMeshAgent: điểm đến, dừng]
    F --> A[Animator: Move, Attack]
    F --> G[Gameplay: yêu cầu gây sát thương]
    N --> S[Transform / scene]
```

## 2. Bốn trạng thái cho một NPC lính gác

Giả sử Guard tuần tra theo vài điểm trên mặt đất 3D. Khi nhìn thấy Player, Guard chạy tới; vào tầm thì tấn công; khi mất dấu, Guard đi tới vị trí cuối cùng đã thấy và tìm trong một khoảng thời gian rồi mới quay lại tuần tra.

| State | Hành vi | Điều kiện chuyển |
| --- | --- | --- |
| **Patrol** | Đi qua các waypoint; không biết vị trí mục tiêu hiện tại. | Thấy Player → `Chase`, hoặc vào thẳng `Attack` nếu đã ở rất gần. |
| **Chase** | Liên tục cập nhật điểm đến theo Player, có giới hạn tần suất cập nhật. | Trong tầm đánh và còn thấy → `Attack`; mất dấu → `Search`. |
| **Attack** | Dừng di chuyển và yêu cầu animation/hành động đánh theo cooldown. | Mất dấu → `Search`; mục tiêu vượt ngưỡng rời tầm đánh → `Chase`. |
| **Search** | Đến vị trí cuối thấy Player, chờ tìm một khoảng thời gian. | Thấy lại → `Chase` hoặc `Attack`; hết thời gian → `Patrol`. |

```mermaid
stateDiagram-v2
    [*] --> Patrol
    Patrol --> Chase: thấy mục tiêu, ở xa
    Patrol --> Attack: thấy mục tiêu, rất gần
    Chase --> Attack: thấy và trong tầm đánh
    Attack --> Chase: thấy nhưng đã vượt tầm rời
    Chase --> Search: mất dấu
    Attack --> Search: mất dấu
    Search --> Chase: thấy lại, ở xa
    Search --> Attack: thấy lại, rất gần
    Search --> Patrol: hết thời gian tìm
```

**Quy tắc an toàn quan trọng:** `Attack` chỉ được vào hoặc duy trì khi **cảm biến còn xác nhận mục tiêu** theo quy tắc gameplay. Một mục tiêu ở gần nhưng sau tường không mặc nhiên được tấn công chỉ vì khoảng cách nhỏ. Phạm vi tấn công và tầm nhìn vẫn cần kiểm tra góc, vật cản, phe hoặc trạng thái sống khi mở rộng dự án.

### Chọn mức chi tiết vừa đủ

Không cần tạo mười hai trạng thái nếu chỉ có bốn chế độ hành vi khác nhau. Ví dụ `WalkAnimation`, `RunAnimation` là **trạng thái Animator** có thể tồn tại bên dưới state `Chase`; không nhất thiết trở thành hai state FSM gameplay. Ngược lại, `Stunned` hoặc `Dead` cần được thêm khi chúng thay đổi **quyền ra quyết định** của NPC, không chỉ biểu diễn tư thế.

## 3. Đầu vào và ưu tiên của transition

Để FSM có thể kiểm thử, hãy mô tả **đầu vào** bằng dữ liệu thay vì gọi trực tiếp các API Unity trong phương thức quyết định:

- `targetVisible`: kết quả từ bộ cảm biến (đã xét tầm, góc nhìn và đường nhìn).
- `targetDistance`: khoảng cách từ Guard tới Player theo quy ước nhất quán, ở ví dụ là khoảng cách **trên mặt đất XZ**.
- `searchExpired`: bộ điều phối báo đã hết thời gian tìm.

Mỗi lần đánh giá trạng thái, dùng **một thứ tự ưu tiên cố định**. Ví dụ khi Guard đang `Attack` mà Player biến mất sau tường, ưu tiên **mất dấu** hơn việc tiếp tục đánh vì khoảng cách vẫn nhỏ. Khi Guard `Search` nhưng vừa nhìn thấy Player đúng lúc đồng hồ hết hạn, ưu tiên **phát hiện lại** hơn quay về Patrol.

### Hysteresis để tránh đổi trạng thái rung lắc

Nếu `Chase → Attack` và `Attack → Chase` đều dùng cùng ngưỡng 2 mét, Player dao động quanh 2 mét có thể làm Guard đổi trạng thái mỗi frame:

```text
1.99 m → Attack
2.01 m → Chase
1.98 m → Attack
2.02 m → Chase
```

Giải pháp **hysteresis** dùng **hai ngưỡng**:

| Điều kiện | Ngưỡng ví dụ |
| --- | ---: |
| Bắt đầu Attack khi đã nhìn thấy Player | `distance <= 1.8 m` |
| Rời Attack để Chase khi Player đi xa | `distance >= 2.4 m` |

Khoảng **1.8–2.4 m** là vùng giữ trạng thái hiện tại: đang Chase thì vẫn Chase; đã Attack thì vẫn Attack (nếu còn nhìn thấy). Giá trị là dữ liệu minh họa cho gameplay; không phải đơn vị bắt buộc của NavMeshAgent. Nên chọn ngưỡng rời **lớn hơn** ngưỡng vào.

## 4. FSM thuần C#: chỉ quyết định state

Tạo file **`GuardStateMachine.cs`** trong phần mã gameplay. Lớp này **không cần namespace UnityEngine**, vì chỉ nhận những dữ kiện đã được quan sát.

```csharp
using System;

namespace Game.AI
{
    public enum GuardState
    {
        Patrol,
        Chase,
        Attack,
        Search
    }

    public sealed class GuardStateMachine
    {
        private readonly float attackEnterRange;
        private readonly float attackExitRange;

        public GuardState State { get; private set; } = GuardState.Patrol;

        public GuardStateMachine(float attackEnterRange, float attackExitRange)
        {
            if (!(attackEnterRange > 0f))
                throw new ArgumentOutOfRangeException(nameof(attackEnterRange));

            if (!(attackExitRange > attackEnterRange))
                throw new ArgumentOutOfRangeException(nameof(attackExitRange));

            this.attackEnterRange = attackEnterRange;
            this.attackExitRange = attackExitRange;
        }

        // Trả về trạng thái mới; không truy cập Scene, Time hay NavMesh.
        public GuardState Evaluate(
            bool targetVisible, float targetDistance, bool searchExpired)
        {
            GuardState next = State;

            switch (State)
            {
                case GuardState.Patrol:
                    if (targetVisible)
                        next = targetDistance <= attackEnterRange
                            ? GuardState.Attack : GuardState.Chase;
                    break;

                case GuardState.Chase:
                    if (!targetVisible)
                        next = GuardState.Search;
                    else if (targetDistance <= attackEnterRange)
                        next = GuardState.Attack;
                    break;

                case GuardState.Attack:
                    if (!targetVisible)
                        next = GuardState.Search;
                    else if (targetDistance >= attackExitRange)
                        next = GuardState.Chase;
                    break;

                case GuardState.Search:
                    if (targetVisible)
                        next = targetDistance <= attackEnterRange
                            ? GuardState.Attack : GuardState.Chase;
                    else if (searchExpired)
                        next = GuardState.Patrol;
                    break;
            }

            State = next;
            return State;
        }
    }
}
```

Lớp này trả lời **chỉ một câu hỏi**: “Dựa vào quan sát hiện tại, state nên là gì?” Nó **không** gọi `SetDestination`, phát âm thanh hay gây sát thương. Nhờ vậy có thể test chuyển trạng thái bằng vài tham số mà không tạo GameObject hoặc giả lập frame.

**Giả định:** `targetDistance` là số hợp lệ khi `targetVisible = true`; adapter phải tính khoảng cách thống nhất và không gọi ra quyết định dựa trên vector chưa kiểm tra. `searchExpired` chỉ có ý nghĩa trong `Search`. Nếu game cần xử lý stun, death, độ ưu tiên mục tiêu hoặc nhiều Player, mô hình đầu vào/transition sẽ được mở rộng có chủ đích.

## 5. Nối FSM với thế giới Unity: perception, NavMesh và animation

FSM không tự biết Player đang ở đâu. Một `MonoBehaviour` đảm nhiệm việc lấy quan sát từ scene, truyền vào FSM và thực thi hành vi của state đã chọn.

Trong ví dụ 3D dưới đây:

1. **Perception** xét phạm vi trên mặt đất XZ, góc nhìn bằng dot product và **raycast 3D** tới mục tiêu để loại vật cản.
2. **Navigation** dùng `NavMeshAgent` để tuần tra hoặc đuổi theo trên NavMesh đã được bake.
3. **Attack** là hành động minh họa: phát trigger Animator/log theo cooldown, chưa có hitbox gây sát thương thật.
4. **Search** đi về vị trí cuối cùng nhìn thấy và kết thúc sau một khoảng thời gian.

### Chuẩn bị NavMesh

Với các phiên bản Unity sử dụng package **AI Navigation** (`com.unity.ai.navigation`), cấu hình phổ biến là thêm **NavMeshSurface** vào GameObject quản lý điều hướng rồi **Bake** bề mặt có thể đi. Ở những phiên bản/thiết lập cũ, công cụ Navigation và nơi Bake có thể khác; kiểm tra package thực tế trước khi thao tác.

Tạo một mặt phẳng sàn 3D và một ít tường. Đặt Guard có **NavMeshAgent** đang ở trên bề mặt đi được, Hero/Player có Transform mục tiêu, một số GameObject trống làm waypoint. Cấu hình bán kính, chiều cao, speed, stopping distance và agent type nhất quán với NavMeshSurface; nếu agent không đứng trên NavMesh hợp lệ, các lệnh điều hướng sẽ không hoạt động đúng.

**Đường đi và trạng thái AI tách nhau:** `SetDestination` yêu cầu tìm đường, không chứng minh chắc chắn đã tìm được đường hoàn chỉnh. Khi cần xử lý thật, kiểm tra `pathPending`, `pathStatus`, `hasPath`, `remainingDistance` và tình trạng agent đang trên NavMesh.

## 6. Mã C#: GuardFsmBehaviour điều phối hành vi

Tạo file **`GuardFsmBehaviour.cs`** và gắn lên Guard cùng `NavMeshAgent`. Mẫu chạy trên **mặt đất 3D XZ**, không phải controller vật lý 2D. Layer trong `obstacleLayers` **chỉ nên chứa tường/vật cản**, không chứa Guard hoặc Player, để tia kiểm tra che khuất không tự chạm collider mục tiêu.

```csharp
using Game.AI;
using UnityEngine;
using UnityEngine.AI;

[RequireComponent(typeof(NavMeshAgent))]
public sealed class GuardFsmBehaviour : MonoBehaviour
{
    [Header("References")]
    [SerializeField] private Transform target;
    [SerializeField] private Transform[] patrolPoints;
    [SerializeField] private Animator animator;
    [SerializeField] private LayerMask obstacleLayers;

    [Header("Perception (ground plane XZ)")]
    [SerializeField, Min(0.1f)] private float sightRange = 10f;
    [SerializeField, Range(1f, 360f)] private float fieldOfView = 110f;
    [SerializeField, Min(0f)] private float eyeHeight = 1.5f;
    [SerializeField, Min(0f)] private float targetAimHeight = 1f;

    [Header("Behavior")]
    [SerializeField, Min(0.1f)] private float attackEnterRange = 1.8f;
    [SerializeField, Min(0.1f)] private float attackExitRange = 2.4f;
    [SerializeField, Min(0.1f)] private float searchDuration = 3f;
    [SerializeField, Min(0.1f)] private float attackCooldown = 1.2f;
    [SerializeField, Min(0.05f)] private float patrolReach = 0.45f;
    [SerializeField, Min(0.05f)] private float repathInterval = 0.25f;

    private NavMeshAgent agent;
    private GuardStateMachine brain;
    private Vector3 lastSeenPosition;
    private float searchEndsAt;
    private float nextAttackAt;
    private float nextRepathAt;
    private int patrolIndex;
    private bool warnedOffMesh;

    private static readonly int MovingId = Animator.StringToHash("Moving");
    private static readonly int AttackId = Animator.StringToHash("Attack");

    private void Awake()
    {
        agent = GetComponent<NavMeshAgent>();

        // Giữ hai ngưỡng hợp lệ cả khi Inspector bị nhập sai.
        float exitRange = Mathf.Max(
            attackEnterRange + 0.05f, attackExitRange);
        brain = new GuardStateMachine(attackEnterRange, exitRange);
    }

    private void Update()
    {
        if (!agent.isActiveAndEnabled || !agent.isOnNavMesh)
        {
            if (!warnedOffMesh)
            {
                Debug.LogWarning("Guard chưa ở trên NavMesh hợp lệ.", this);
                warnedOffMesh = true;
            }
            return;
        }

        warnedOffMesh = false;

        float distance;
        bool visible = CanSeeTarget(out distance);
        if (visible)
            lastSeenPosition = target.position;

        GuardState oldState = brain.State;
        GuardState newState = brain.Evaluate(
            visible, distance, Time.time >= searchEndsAt);

        if (newState != oldState)
            EnterState(newState);

        switch (newState)
        {
            case GuardState.Patrol:
                UpdatePatrol();
                break;
            case GuardState.Chase:
                if (target != null) MoveTo(target.position);
                break;
            case GuardState.Attack:
                UpdateAttack();
                break;
            case GuardState.Search:
                MoveTo(lastSeenPosition);
                break;
        }

        // Animator là lớp hiển thị: phải tạo đúng parameter.
        if (animator != null)
            animator.SetBool(MovingId, agent.velocity.sqrMagnitude > 0.04f);
    }

    private bool CanSeeTarget(out float distance)
    {
        distance = float.PositiveInfinity;
        if (target == null) return false;

        // Cự ly và FOV tính trên XZ; tia che khuất vẫn là ray 3D.
        Vector3 flatOffset = Vector3.ProjectOnPlane(
            target.position - transform.position, Vector3.up);
        distance = flatOffset.magnitude;

        if (distance < 0.001f || distance > sightRange)
            return false;

        Vector3 flatForward = Vector3.ProjectOnPlane(
            transform.forward, Vector3.up);
        if (flatForward.sqrMagnitude < 0.000001f) return false;

        float dot = Vector3.Dot(
            flatForward.normalized, flatOffset / distance);
        float threshold = Mathf.Cos(
            fieldOfView * 0.5f * Mathf.Deg2Rad);
        if (dot < threshold) return false;

        Vector3 origin = transform.position + Vector3.up * eyeHeight;
        Vector3 point = target.position + Vector3.up * targetAimHeight;
        Vector3 ray = point - origin;
        if (ray.sqrMagnitude < 0.000001f) return true;

        return !Physics.Raycast(
            origin, ray.normalized, ray.magnitude,
            obstacleLayers, QueryTriggerInteraction.Ignore);
    }

    private void EnterState(GuardState state)
    {
        nextRepathAt = 0f; // Phản hồi ngay sau chuyển state.

        if (state == GuardState.Search)
            searchEndsAt = Time.time + searchDuration;

        if (state == GuardState.Attack)
        {
            StopMovement();
            nextAttackAt = Time.time;
        }
    }

    private void UpdatePatrol()
    {
        if (patrolPoints == null || patrolPoints.Length == 0)
        {
            StopMovement();
            return;
        }

        Transform waypoint = patrolPoints[patrolIndex];
        if (waypoint == null)
        {
            patrolIndex = (patrolIndex + 1) % patrolPoints.Length;
            return;
        }

        if (!agent.pathPending &&
            Vector3.Distance(transform.position, waypoint.position) <= patrolReach)
        {
            if (patrolPoints.Length == 1)
            {
                StopMovement();
                return;
            }

            patrolIndex = (patrolIndex + 1) % patrolPoints.Length;
            waypoint = patrolPoints[patrolIndex];
        }

        if (waypoint != null)
            MoveTo(waypoint.position);
    }

    private void MoveTo(Vector3 destination)
    {
        if (!agent.isOnNavMesh) return;

        agent.isStopped = false;
        if (Time.time >= nextRepathAt)
        {
            agent.SetDestination(destination);
            nextRepathAt = Time.time + repathInterval;
        }
    }

    private void StopMovement()
    {
        if (!agent.isOnNavMesh) return;
        agent.isStopped = true;
        agent.ResetPath();
    }

    private void UpdateAttack()
    {
        if (Time.time < nextAttackAt) return;

        nextAttackAt = Time.time + attackCooldown;
        if (animator != null)
            animator.SetTrigger(AttackId);

        Debug.Log("Guard yêu cầu tấn công (chưa gây sát thương).", this);
    }
}
```

### Vì sao code được chia như vậy?

- `GuardStateMachine` hoàn toàn **không biết NavMeshAgent**. Khi thay điều hướng bằng steering, grid pathfinding hay controller 2D, logic chuyển state có thể giữ nguyên.
- `CanSeeTarget` tạo một **quan sát**; ví dụ dùng khoảng cách/góc trên **XZ** và raycast 3D để kiểm tra tường. Kết quả phụ thuộc điểm đặt mắt, điểm nhắm và layer mask, nên không đại diện cho mọi cấu hình AI.
- `EnterState` chỉ chạy **một lần khi thực sự đổi state**. Nếu đặt `searchEndsAt = Time.time + searchDuration` trong mọi frame của Search, đồng hồ sẽ liên tục được gia hạn và Guard không bao giờ về Patrol.
- `MoveTo` giới hạn yêu cầu cập nhật đích theo `repathInterval`, tránh `SetDestination` vô điều kiện hàng trăm lần/giây; khi đổi state thì được phép cập nhật ngay.
- `Attack` được minh họa bằng trigger `Attack` và log theo cooldown. Trong trò chơi thực, **gây sát thương phải qua hệ thống chiến đấu** với xác thực tầm đánh/hitbox, cooldown và đúng thời điểm animation, không chỉ dựa vào mỗi log.
- `Animator` cần có parameter Bool `Moving` và Trigger `Attack` đúng tên. Nếu không cần animation trong bài thử, có thể để field animator rỗng.

### Giới hạn và quy tắc nâng cấp

Mẫu này chủ ý giữ ngắn, chưa xử lý `NavMeshPathStatus.PathPartial/PathInvalid`, nhiều người chơi, mất mục tiêu khi chết, vật cản động, network authority, stun hay lựa chọn mục tiêu theo độ ưu tiên. Khi đưa vào game hoàn chỉnh, cần thêm chính sách xử lý đường đi không tới được và điểm đến ngoài NavMesh; có thể dùng `NavMesh.SamplePosition` trong một bán kính nhỏ thích hợp, nhưng không dùng nó như bảo đảm mọi điểm đích đều có thể tiếp cận.

`CanSeeTarget` xem mục tiêu trùng vị trí XZ là “không có hướng xác định” và trả false; trò chơi có thể chọn chính sách khác cho mục tiêu quá gần. Khi Attack dừng agent, hướng quay của Guard có thể không tự bám Player đang chạy vòng quanh; nếu cần nhìn theo mục tiêu lúc đánh, bổ sung xoay có kiểm soát, đồng bộ với `agent.updateRotation` và hệ animation.

## 7. Setup và chạy thử trong Unity Editor

1. Kiểm tra **AI Navigation** hoặc công cụ NavMesh phù hợp phiên bản; tạo NavMeshSurface và Bake vùng sàn có thể đi. Đảm bảo Guard thực sự ở trên NavMesh, đúng Agent Type.
2. Tạo prefab `Guard` có `NavMeshAgent`, collider phù hợp và `GuardFsmBehaviour`. Với mẫu này, **NavMeshAgent sở hữu di chuyển**; không đồng thời dùng một motor Rigidbody/Transform khác ghi vị trí.
3. Tạo hai hoặc ba waypoint trên những phần sàn **có đường đi tới**, gán vào `patrolPoints` theo thứ tự.
4. Tạo `PlayerTarget` trên sàn và gán vào `target`; tạo Wall có Collider 3D và đưa vào layer `Obstacles`.
5. Chọn chỉ layer `Obstacles` cho `obstacleLayers`; Guard và Player dùng layer khác. Đặt `sightRange = 10`, `fieldOfView = 110°`, `attackEnterRange = 1.8`, `attackExitRange = 2.4`, `searchDuration = 3`, `attackCooldown = 1.2`.
6. Nếu có Animator, tạo Bool `Moving` và Trigger `Attack`. Bảo đảm Walk/Attack clip, Animator Controller và Avatar được gán đúng kiểu rig.
7. Nhấn Play và quan sát: Guard tuần tra khi không thấy, đuổi khi Player bước vào góc nhìn, dừng và log Attack ở tầm gần, tìm kiếm khi Player khuất sau tường rồi trở lại Patrol.

**Không yêu cầu Guard gây sát thương thật** trong demo. Nếu AI nhận thấy mục tiêu nhưng không di chuyển, kiểm tra `agent.isOnNavMesh`, vị trí agent, cài đặt radius/speed, NavMesh đã Bake, trạng thái `pathPending` và `pathStatus` thay vì sửa FSM một cách ngẫu nhiên.

## 8. Kiểm thử FSM bằng NUnit/Edit Mode

Vì `GuardStateMachine` là class C# thuần, có thể viết test NUnit mà không cần khởi động Scene. Với Unity Test Framework, đặt mã test trong **Edit Mode test assembly** có tham chiếu assembly chứa `Game.AI`; cấu hình asmdef phải đúng theo project.

File **`GuardStateMachineTests.cs`**:

```csharp
using Game.AI;
using NUnit.Framework;

public class GuardStateMachineTests
{
    [Test]
    public void VisibleTarget_ChangesPatrolToChase()
    {
        var fsm = new GuardStateMachine(1.8f, 2.4f);

        Assert.AreEqual(GuardState.Chase,
            fsm.Evaluate(true, 5f, false));
    }

    [Test]
    public void Attack_HysteresisPreventsRapidSwitching()
    {
        var fsm = new GuardStateMachine(1.8f, 2.4f);

        Assert.AreEqual(GuardState.Attack,
            fsm.Evaluate(true, 1.7f, false));
        Assert.AreEqual(GuardState.Attack,
            fsm.Evaluate(true, 2.1f, false));
        Assert.AreEqual(GuardState.Chase,
            fsm.Evaluate(true, 2.5f, false));
    }

    [Test]
    public void LostTarget_TriggersSearchThenPatrol()
    {
        var fsm = new GuardStateMachine(1.8f, 2.4f);
        fsm.Evaluate(true, 4f, false); // Chase

        Assert.AreEqual(GuardState.Search,
            fsm.Evaluate(false, 4f, false));
        Assert.AreEqual(GuardState.Search,
            fsm.Evaluate(false, 4f, false));
        Assert.AreEqual(GuardState.Patrol,
            fsm.Evaluate(false, 4f, true));
    }

    [Test]
    public void ReacquireWinsOverSearchTimeout()
    {
        var fsm = new GuardStateMachine(1.8f, 2.4f);
        fsm.Evaluate(true, 5f, false);
        fsm.Evaluate(false, 5f, false); // Search

        Assert.AreEqual(GuardState.Attack,
            fsm.Evaluate(true, 1.2f, true));
    }
}
```

Kiểm thử quyết định **không phải** kiểm thử hệ tìm đường. Test trên chỉ chứng minh logic chuyển trạng thái theo đầu vào. Muốn kiểm tra Guard thật sự tới waypoint, raycast nhìn thấy Player hay animation Attack được bật, dùng **Play Mode/integration test** hoặc scene thử phù hợp. Đối với AI dựa trên môi trường, test nên dùng dữ kiện rõ ràng để có thể tái hiện lỗi.

## 9. Những sai lầm hay gặp khi áp dụng FSM

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Guard đổi liên tục Chase/Attack gần ngưỡng. | Dùng cùng một khoảng cách vào/rời Attack. | Hai ngưỡng hysteresis, xác định điều kiện biên. |
| Guard mãi ở Search. | Mỗi frame lại đặt deadline = now + duration. | Đặt deadline trong **entry action**, chỉ một lần khi chuyển vào Search. |
| Guard Attack xuyên tường. | Dựa vào distance, không xác thực đường nhìn/occlusion. | Kiểm tra FOV, raycast và layer trước khi cho phép tấn công. |
| Guard không đến waypoint. | NavMesh chưa Bake, agent ngoài NavMesh, điểm đích không đến được. | Kiểm tra NavMesh, `isOnNavMesh`, `pathPending` và `pathStatus`. |
| Guard giật/lắc khi di chuyển. | NavMeshAgent và motor/Transform khác cùng ghi vị trí. | Chỉ định **một nguồn sở hữu di chuyển**. |
| Guard đứng yên khi thấy Player. | Đường đi thất bại hoặc destination liên tục bị reset sai. | Log path status, điểm đến, tốc độ, stopping distance. |
| Thấy mục tiêu sau lưng. | Dùng range mà không tính FOV; hướng nhìn lấy sai trục. | Dot product trên mặt phẳng phù hợp và xác nhận hướng prefab. |
| Attack animation phát liên tục mỗi frame. | SetTrigger trong mỗi Update mà không có cooldown. | Cooldown, event/animation control rõ ràng. |
| Player chết nhưng Guard vẫn đuổi theo. | Không có điều kiện “target alive” hoặc chưa dọn reference. | Đưa trạng thái hợp lệ của mục tiêu vào cảm biến/observation. |
| Đổi scene làm AI báo missing reference. | Target/waypoint thuộc scene bị unload. | Rebind khi scene nạp, xử lý đối tượng bị hủy, cleanup khi disable. |
| FPS thấp khi có nhiều Guard. | Raycast và `SetDestination` cho tất cả agent mỗi frame. | Giảm nhịp perception/repath, dùng layer mask, Profile trên build. |

### FSM so với những kiến trúc AI khác

FSM dễ hiểu, dễ debug khi số trạng thái **ít và ranh giới hành vi rõ ràng**. Khi số trạng thái/transition tăng rất lớn, có thể xem xét **hierarchical FSM**, behavior tree hoặc utility AI để tránh ma trận điều kiện phức tạp. Không cần chuyển kiến trúc sớm nếu bốn trạng thái Patrol/Chase/Attack/Search đã đáp ứng tốt gameplay. Trong mọi thiết kế, cảm biến và bộ điều hướng vẫn có thể là các component độc lập.

## 10. Thực hành: lính gác tuần tra và mất dấu

**Bối cảnh:** một trò chơi Unity 3D có Guard đi trên NavMesh, Player di chuyển tự do, một bức tường có collider che khuất. Mục tiêu bài tập là kiểm tra **quy tắc chuyển trạng thái**, không phải xây đầy đủ hệ chiến đấu.

### Cấu hình đầu vào

| Thông số | Giá trị ví dụ |
| --- | ---: |
| Sight Range trên mặt đất XZ | **10 m** |
| Field of View toàn phần | **110°** |
| Vào Attack | **≤ 1,8 m** |
| Rời Attack sang Chase | **≥ 2,4 m** |
| Search Duration | **3 s** |
| Attack Cooldown | **1,2 s** |
| Repath Interval | **0,25 s** |

**Giả định:** Guard và Player đứng trên cùng sàn XZ; Wall thuộc `obstacleLayers`, raycast 3D có thể chạm tường, hai nhân vật ở layer khác; các waypoint đều nằm trên NavMesh đã được Bake. Các ca dưới đây cần **đặt lại trạng thái ban đầu** khi ghi kết quả độc lập.

### Các bước

1. Tạo scene, Bake NavMesh, gắn `NavMeshAgent` và `GuardFsmBehaviour`. Kiểm tra Patrol trước khi đặt Player vào vùng quan sát.
2. Đưa Player vào **phía trước Guard** ở khoảng cách 5 m, không có tường. Dự đoán state kế tiếp.
3. Tiếp cận khoảng cách 1,7 m: quan sát Guard dừng và log yêu cầu Attack. Dịch Player ra 2,1 m: giải thích vì sao Guard **vẫn giữ Attack**.
4. Đưa Player tới 2,5 m và còn trong tầm nhìn: dự đoán Guard chuyển sang Chase.
5. Cho Player khuất sau Wall. Guard cần chuyển Search và hướng tới **vị trí cuối cùng đã thấy**, không lập tức “đọc xuyên tường” vị trí mới.
6. Giữ Player bị khuất **hơn 3 giây** để Guard trở về Patrol. Sau đó cho Player xuất hiện lại trước khi Search hết hạn: state cần quay về Chase hoặc Attack theo khoảng cách.
7. Tạm tắt NavMeshSurface hoặc đặt một waypoint ngoài vùng đi được **trên bản thử**. Quan sát lỗi/path status và khôi phục scene. Đề xuất cách xử lý waypoint không thể tiếp cận.
8. Chạy bốn unit test ở mục 8; nếu có Profiler, quan sát chi phí khi tăng số Guard, so sánh nhịp cập nhật đường đi và cảm biến.

### Bảng tự đối chiếu

| Trạng thái trước | Quan sát | Kết quả FSM |
| --- | --- | --- |
| Patrol | Thấy Player, khoảng cách 5 m | **Chase**. |
| Chase | Vẫn thấy, khoảng cách 1,7 m | **Attack**. |
| Attack | Vẫn thấy, khoảng cách 2,1 m | **Attack** nhờ hysteresis. |
| Attack | Vẫn thấy, khoảng cách 2,5 m | **Chase**. |
| Chase | Mất dấu vì Wall | **Search**. |
| Search | Không thấy, còn thời gian | **Search**. |
| Search | Không thấy, đã hết 3 s | **Patrol**. |
| Search | Thấy lại ở khoảng cách 1,2 m | **Attack**, ưu tiên tái phát hiện. |

**Lưu ý:** bảng mô tả quy tắc FSM với những đầu vào **đã xác định**. Khi thử trong scene, cảm biến còn phụ thuộc hướng nhìn Guard, vị trí mắt, điểm nhắm, Collider và NavMesh. Nếu kết quả khác, trước tiên xem log perception và đường đi, sau đó mới kết luận state machine sai.

### Câu hỏi tự kiểm tra

1. FSM khác Animator Controller ở vai trò nào trong AI?
2. Vì sao có thể test GuardStateMachine mà không cần GameObject?
3. Khi đang Attack mà Player vừa bị tường che, điều kiện nào cần được ưu tiên?
4. Vì sao thời gian tìm kiếm phải được đặt ở entry action thay vì Update action?
5. Vì sao dùng hai khoảng cách 1,8 m và 2,4 m giúp tránh rung trạng thái?
6. Tại sao `NavMeshAgent.SetDestination` thành công chưa chứng minh đã tìm được đường hoàn chỉnh?
7. Vì sao không nên đồng thời dùng NavMeshAgent và script thay Transform để điều khiển di chuyển?
8. Vì sao `distance <= attackEnterRange` không đủ để quyết định Attack?
9. Khi Player bị mất dấu, thông tin nào cần giữ lại để Search có ý nghĩa?
10. Nếu dự án chuyển sang 2D, phần nào của mô hình có thể tái sử dụng và phần nào cần thay?

**Đáp án định hướng:** (1) FSM chọn hành vi, Animator biểu diễn animation và transition hình ảnh. (2) FSM chỉ nhận bool/float, không gọi Unity API. (3) Mất dấu, chuyển Search. (4) Tránh gia hạn deadline vô hạn. (5) Hysteresis tạo vùng giữ state. (6) Còn pending/partial/invalid path, vị trí ngoài NavMesh. (7) Xung đột quyền sở hữu di chuyển. (8) Cần nhìn thấy, trạng thái hợp lệ và quy tắc combat. (9) Vị trí cuối nhìn thấy và thời điểm hết tìm. (10) Logic state có thể giữ; thay bộ cảm biến Physics2D, điều hướng và motor phù hợp.

## 11. Kiểm thử, bảo trì và hiệu năng khi dự án mở rộng

- **Tách ba tầng:** FSM chỉ quyết định; cảm biến lấy quan sát; các adapter Unity thực hiện di chuyển, animation, âm thanh và tấn công. Tránh để nhiều state tự gọi `FindObjectOfType`/singleton không kiểm soát.
- **Quy ước sự kiện vào/ra:** các side effect như đặt search timer, dừng agent, bật cờ invulnerable hoặc reset hitbox nên được quản lý khi chuyển state, không rải trong nhiều `if` mỗi frame.
- **Không đọc xuyên tường:** khi mục tiêu mất dấu, dùng last-seen position hoặc trí nhớ AI; tuyệt đối không coi `target.position` mới là thông tin Guard đã quan sát nếu thiết kế không cho phép.
- **Giảm tải hợp lý:** thay vì raycast mọi Guard mỗi frame, có thể cập nhật perception theo chu kỳ có kiểm soát, tách thời điểm cập nhật giữa NPC và giảm số lần repath khi Player ít di chuyển.
- **Đo trên thiết bị:** theo dõi CPU AI, NavMesh pathfinding, raycast, Animator, GC allocations và frame time bằng Unity Profiler trên build đích. Kết quả Edit Mode tests đúng không chứng minh toàn bộ scene/navigation đã tối ưu.
- **Vòng đời scene/prefab:** lưu tham chiếu mục tiêu và waypoint hợp lệ, xử lý khi Player bị hủy hoặc scene additive được dỡ; đồng bộ trạng thái AI với pause, death và save/load theo quy tắc dự án.

## Kết luận

**Finite state machine** giúp mô tả AI Unity bằng những trạng thái hành vi có tên và các điều kiện chuyển minh bạch. Với ví dụ Patrol–Chase–Attack–Search, phần **C# thuần** quyết định state từ quan sát, còn MonoBehaviour liên kết nó với cảm biến, NavMeshAgent, Animator và hệ chiến đấu. Khi xác định ưu tiên, dùng hysteresis, giữ trí nhớ vị trí cuối thấy mục tiêu và chỉ chạy entry action một lần, AI bớt rung lắc và dễ kiểm thử hơn. Kiểm thử unit cho luật chuyển trạng thái cần đi kèm thử tích hợp điều hướng/va chạm trong scene và đo hiệu năng trên thiết bị đích để hệ thống có thể bảo trì khi số nhân vật và prefab tăng lên.
