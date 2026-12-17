# Sử dụng raycast và truy vấn không gian cho thị giác hoặc tầm đánh

Một lính canh trong game có thể ở rất gần người chơi nhưng **không nhìn thấy** vì có tường chắn. Ngược lại, người chơi ở trước mặt và không bị che khuất có thể bị phát hiện. Khi lính canh vung kiếm, chỉ các mục tiêu **nằm trong tầm, trong cung đánh và không bị vật cản che** mới nhận sát thương. Ba câu hỏi “gần không?”, “đúng hướng không?” và “có bị chắn không?” cần được xử lý tách biệt.

Bài thuộc chương **AI và điều hướng** của module **GAME_UNITY**, hướng tới phát triển và phát hành game Unity với Scene, GameObject/prefab, C# và MonoBehaviour, hệ vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **Physics raycast và các truy vấn không gian cho thị giác/tầm đánh**, không nhầm chúng với thuật toán tìm đường NavMesh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Overlap**, **Raycast**, **Linecast**, **SphereCast** và truy vấn đường đi của NavMesh.
2. Xây bộ phát hiện mục tiêu theo **bán kính → góc nhìn (FOV) → che khuất**, có LayerMask và giới hạn tần suất truy vấn.
3. Viết phép kiểm tra góc bằng `Vector3.Dot` với đơn vị độ, biết vì sao phải chuẩn hóa vector.
4. Thiết kế vùng đánh cận chiến bằng `Physics.OverlapSphereNonAlloc` và ngăn trúng nhiều lần khi một mục tiêu có nhiều Collider.
5. Xử lý các trường hợp tường chắn, trigger, vật ở sau lưng, tia bắt đầu bên trong Collider và vị trí điểm ngắm.
6. Kiểm thử toán học trong EditMode, kết nối với prefab/Animator ở PlayMode và đo chi phí trên thiết bị đích.

## 2. Chọn truy vấn phù hợp với câu hỏi gameplay

| Câu hỏi | API vật lý 3D thường dùng | Đầu ra chính |
| --- | --- | --- |
| Những Collider nào ở gần lính canh? | `Physics.OverlapSphere` hoặc `Physics.OverlapSphereNonAlloc` | Tập Collider giao với một hình cầu. |
| Tia nhìn có bị tường chặn? | `Physics.Raycast` hoặc `Physics.Linecast` | Có hit hay không, Collider, điểm và khoảng cách hit. |
| Vật thể dày như một quả cầu có thể quét qua cửa? | `Physics.SphereCast` | Hit theo đường quét của một thể tích; hữu ích cho một số kiểm tra khoảng hở. |
| Địch có thể đi theo bề mặt NavMesh từ A đến B? | `NavMesh.CalculatePath`; `NavMesh.Raycast` để kiểm tra đường thẳng trên NavMesh | Thông tin lộ trình/vật cản **trên NavMesh**, không phải tia nhìn vật lý. |
| AI của game 2D có nhìn thấy đối tượng? | `Physics2D.OverlapCircle` và `Physics2D.Raycast` | Collider2D/hit 2D; không dùng lẫn Physics 3D. |

**Raycast không phải radar diện rộng.** Một ray chỉ kiểm tra theo một hướng. Muốn tìm các đối tượng tiềm năng trong vùng, dùng truy vấn overlap hoặc một hệ thống mục tiêu đã biết, rồi chỉ raycast các ứng viên vượt qua điều kiện rẻ.

### 2.1. Chuỗi kiểm tra tiết kiệm

~~~text
AI Guard (eye position)
       |
       v
OverlapSphere: tìm ứng viên theo target layer
       |
       v
Kiểm tra đối tượng còn sống / hợp lệ
       |
       v
Khoảng cách và góc nhìn (Vector3.Dot)
       |
       v
Raycast: tường có chắn đường tới điểm ngắm?
       |
     +----+----+
     |         |
   Có tường   Không tường
     |         |
     v         v
   Bỏ qua    Mục tiêu nhìn thấy
               |
               v
      Chọn mục tiêu theo chính sách
~~~

Ở đây **thị giác** là dữ liệu cảm nhận (*perception*). AI quyết định đuổi theo, cảnh báo đồng đội hay tấn công là tầng **ra quyết định** riêng. Đừng gắn việc mở cửa, chuyển state của quest hoặc trừ máu trực tiếp vào mọi lần scan thị giác.

## 3. Toán góc nhìn: dot product và giới hạn khoảng cách

Giả sử lính canh có điểm mắt `O`, hướng nhìn `F` và mục tiêu có điểm ngắm `T`. Vector từ mắt đến đích là:

\[
\mathbf{V}=\mathbf{T}-\mathbf{O}
\]

Nếu `F` và `V` được chuẩn hóa, tích vô hướng bằng cosine của góc `θ`:

\[
\cos\theta=\widehat{\mathbf F}\cdot\widehat{\mathbf V}
\]

Với **góc nhìn toàn phần** `A`, một mục tiêu nằm trong hình nón khi:

\[
\lVert\mathbf V\rVert\le R,\qquad
\widehat{\mathbf F}\cdot\widehat{\mathbf V}
\ge\cos(A/2)
\]

Trong đó `R` là tầm nhìn; `A/2` là **nửa góc nhìn**. Sai lầm phổ biến là so tích vô hướng với `cos(A)`, khiến vùng nhìn rộng hơn dự kiến.

**Ví dụ số:** lính canh nhìn về `+Z`, mắt ở `(0,1,0)`, điểm ngắm ở `(6,1,8)`. Khoảng cách là **10 đơn vị** và tích vô hướng với hướng `+Z` là **0,8**. Với `R = 12` và `A = 90°`, ngưỡng `cos(45°) ≈ 0,707` nên mục tiêu **đạt điều kiện khoảng cách/góc**. Tuy nhiên, nếu một tường chặn đoạn từ mắt đến điểm ngắm, kết quả thị giác vẫn phải là **không nhìn thấy**.

### 3.1. Góc nhìn 3D hay góc nhìn ngang?

- **Hình nón 3D**: kiểm tra góc giữa hai vector 3D. Mục tiêu quá cao/thấp có thể nằm ngoài FOV; phù hợp camera/cảm biến có giới hạn góc đứng.
- **Góc nhìn ngang**: chiếu cả hướng nhìn và vector đến đích xuống mặt phẳng XZ trước khi tính dot. Mục tiêu trên cầu thang vẫn có thể được tính là “ở trước mặt”, sau đó cần kiểm tra riêng độ chênh cao.

Ví dụ bên dưới dùng **hình nón 3D**. Nếu game có nhiều tầng hoặc kẻ địch bay, hãy xác định chính sách chiều cao thay vì tự bỏ Y mà không kiểm chứng yêu cầu gameplay.

### 3.2. Hàm toán học độc lập Scene

Tạo file **`SpatialPerceptionMath.cs`**:

~~~csharp
using UnityEngine;

public static class SpatialPerceptionMath
{
    // fullAngleDegrees là góc nhìn TOÀN PHẦN, không phải nửa góc.
    public static bool IsInsideCone(
        Vector3 origin,
        Vector3 forward,
        Vector3 targetPoint,
        float radius,
        float fullAngleDegrees)
    {
        if (radius <= 0f ||
            float.IsNaN(radius) || float.IsInfinity(radius) ||
            fullAngleDegrees < 0f ||
            fullAngleDegrees > 360f ||
            float.IsNaN(fullAngleDegrees) ||
            float.IsInfinity(fullAngleDegrees))
        {
            return false;
        }

        Vector3 toTarget = targetPoint - origin;

        if (toTarget.sqrMagnitude < 0.000001f ||
            toTarget.sqrMagnitude > radius * radius ||
            forward.sqrMagnitude < 0.000001f)
        {
            return false;
        }

        float dot = Vector3.Dot(
            forward.normalized, toTarget.normalized);

        float minDot = Mathf.Cos(
            0.5f * fullAngleDegrees * Mathf.Deg2Rad);

        return dot >= minDot;
    }
}
~~~

Hàm trả `false` nếu điểm ngắm trùng gần như hoàn toàn với gốc mắt vì hướng ray trở nên không xác định. Đây là lựa chọn **an toàn cho ví dụ**, không phải một quy tắc chung cho mọi game. Các vector truyền vào được giả định có thành phần hữu hạn; nếu dữ liệu vị trí đến từ mạng/save không đáng tin, cần kiểm tra NaN/Infinity của từng thành phần trước khi tính.

## 4. Raycast kiểm tra đường nhìn thực sự

Sau khi lọc theo khoảng cách và góc, thực hiện raycast từ **mắt** tới **điểm ngắm**:

~~~csharp
Vector3 direction = targetPoint - eye.position;
float distance = direction.magnitude;

bool blocked = distance > 0.0001f &&
    Physics.Raycast(
        eye.position,
        direction.normalized,
        distance,
        obstacleLayers,
        QueryTriggerInteraction.Ignore);
~~~

Ở đoạn mã này, `eye`, `targetPoint` và `obstacleLayers` là các tham chiếu/biến đã có trong script. Nếu `blocked == true`, tia đã gặp một Collider thuộc các **obstacle layer** trước điểm ngắm. Không kết luận mục tiêu đã bị che nếu mask chứa sai layer hoặc ray xuất phát **ngay trong tường**.

| Quyết định | Thiết lập ví dụ | Vì sao |
| --- | --- | --- |
| Ray origin | Transform `EyePoint` cao gần mắt nhân vật | Tránh tia xuất phát từ chân và va ngay nền. |
| Điểm ngắm | Transform `AimPoint` gần ngực/đầu mục tiêu | Ổn định hơn dùng pivot ở chân. |
| Target mask | Layer `Target` trên Collider ứng viên | Lọc vật thể AI quan tâm. |
| Obstacle mask | Layer `WorldOccluder` cho tường/cửa đóng | Phân biệt vật chắn với chính target. |
| Trigger | `QueryTriggerInteraction.Ignore` | Một trigger vô hình không tự chặn tầm nhìn. |
| Max distance | Khoảng cách từ mắt tới AimPoint | Không dò Collider xa hơn mục tiêu. |

**Chính sách che khuất quyết định kết quả.** Nếu các nhân vật khác cũng cần chặn tầm nhìn, hãy thêm họ vào truy vấn che khuất và xác định liệu vật bị ray chạm đầu tiên có chính là mục tiêu đang xét hay không. Mẫu dưới dùng mask **chỉ chứa tường/vật cản**, nên một NPC khác **không** che mục tiêu trừ khi được đặt vào obstacle mask có chủ đích.

**Hạn chế quan trọng của raycast:** khi ray **bắt đầu bên trong một Collider**, Physics raycast có thể không phát hiện Collider đó theo cách bạn kỳ vọng. Đặt `EyePoint` ngoài hình collider thân/đầu, tránh đứng quá sát hoặc bên trong tường; kiểm thử khi cửa chuyển trạng thái và khi spawn gần vật cản. Trường hợp cần kiểm tra hình quét có bán kính, cân nhắc `SphereCast`, nhưng cũng phải hiểu các giới hạn khi hình bắt đầu chồng lấn.

## 5. Thiết kế prefab mục tiêu có nhiều Collider

Một nhân vật có thể có CapsuleCollider ở root, collider vùng đầu và collider vũ khí ở các child. Ba Collider này vẫn thuộc **một thực thể gameplay**; không nên coi chúng là ba mục tiêu khác nhau.

Tạo file **`TargetableActor.cs`**:

~~~csharp
using UnityEngine;

public sealed class TargetableActor : MonoBehaviour
{
    [SerializeField] private Transform aimPoint;
    [SerializeField, Min(1)] private int maxHealth = 30;

    public bool IsAlive => currentHealth > 0;
    public Vector3 AimPosition =>
        aimPoint != null ? aimPoint.position : transform.position;

    private int currentHealth;

    private void Awake()
    {
        currentHealth = Mathf.Max(1, maxHealth);
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || !IsAlive)
        {
            return;
        }

        currentHealth = Mathf.Max(0, currentHealth - amount);
        Debug.Log(
            $"{name}: HP còn {currentHealth}", this);
    }
}
~~~

Gắn `TargetableActor` ở root, tạo child `AimPoint` tại ngực và gán tham chiếu. Mọi Collider của nhân vật nằm trên layer `Target` hoặc layer được cho phép trong target mask. Từ Collider con, gọi `GetComponentInParent<TargetableActor>()` để đưa kết quả vật lý trở về **một thực thể**.

**Lưu ý:** `currentHealth` là trạng thái **riêng của instance**; không đưa nó vào ScriptableObject cấu hình chung. Ví dụ chỉ có HP để kiểm tra tầm đánh, chưa phải hệ combat có armor, event chết, save hoặc đồng bộ multiplayer. Nếu dùng object pooling, phải reset HP tại thời điểm spawn theo chính sách riêng; `Awake` không tự chạy lại mỗi lần lấy object từ pool.

## 6. Cài đặt bộ cảm biến thị giác có giới hạn chi phí

Tạo file **`GuardSightSensor.cs`** trên prefab lính canh:

~~~csharp
using UnityEngine;

public sealed class GuardSightSensor : MonoBehaviour
{
    [SerializeField] private Transform eyePoint;
    [SerializeField, Min(0.1f)] private float viewRadius = 12f;
    [SerializeField, Range(1f, 360f)]
    private float viewAngle = 90f;
    [SerializeField, Min(0.05f)]
    private float scanInterval = 0.15f;

    [SerializeField] private LayerMask targetLayers;
    [SerializeField] private LayerMask obstacleLayers;

    // Buffer tái sử dụng, KHÔNG cấp phát Collider[] mỗi lần scan.
    private readonly Collider[] candidates = new Collider[32];
    private float nextScanTime;
    private bool warnedBufferFull;

    public TargetableActor CurrentTarget { get; private set; }

    private void Update()
    {
        if (eyePoint == null || Time.time < nextScanTime)
        {
            return;
        }

        nextScanTime = Time.time +
            Mathf.Max(0.05f, scanInterval);

        Scan();
    }

    private void Scan()
    {
        Vector3 origin = eyePoint.position;

        int count = Physics.OverlapSphereNonAlloc(
            origin,
            viewRadius,
            candidates,
            targetLayers,
            QueryTriggerInteraction.Ignore);

        // Buffer đầy: kết quả có thể bị cắt, không bảo đảm đã
        // xem mọi mục tiêu. Trong sản phẩm cần tăng dung lượng
        // hoặc thiết kế truy vấn theo phân vùng không gian.
        if (count == candidates.Length && !warnedBufferFull)
        {
            warnedBufferFull = true;
            Debug.LogWarning(
                "Sight buffer đầy, có thể bỏ sót mục tiêu.", this);
        }
        else if (count < candidates.Length)
        {
            warnedBufferFull = false;
        }

        TargetableActor best = null;
        float bestDistanceSq = float.PositiveInfinity;

        for (int i = 0; i < count; i++)
        {
            Collider candidate = candidates[i];
            if (candidate == null)
            {
                continue;
            }

            TargetableActor actor =
                candidate.GetComponentInParent<TargetableActor>();

            if (actor == null || !actor.IsAlive ||
                actor.transform.IsChildOf(transform))
            {
                continue;
            }

            Vector3 aim = actor.AimPosition;
            if (!SpatialPerceptionMath.IsInsideCone(
                    origin, eyePoint.forward, aim,
                    viewRadius, viewAngle))
            {
                continue;
            }

            Vector3 toAim = aim - origin;
            float distanceSq = toAim.sqrMagnitude;

            if (distanceSq >= bestDistanceSq)
            {
                continue;
            }

            float distance = Mathf.Sqrt(distanceSq);
            bool blocked = Physics.Raycast(
                origin,
                toAim / distance,
                distance,
                obstacleLayers,
                QueryTriggerInteraction.Ignore);

            if (blocked)
            {
                continue;
            }

            best = actor;
            bestDistanceSq = distanceSq;
        }

        CurrentTarget = best;
    }

    private void OnDisable()
    {
        CurrentTarget = null;
    }

    private void OnDrawGizmosSelected()
    {
        if (eyePoint == null)
        {
            return;
        }

        Gizmos.color = Color.yellow;
        Gizmos.DrawWireSphere(eyePoint.position, viewRadius);

        if (Application.isPlaying && CurrentTarget != null)
        {
            Gizmos.color = Color.green;
            Gizmos.DrawLine(
                eyePoint.position, CurrentTarget.AimPosition);
        }
    }
}
~~~

**Hợp đồng của bộ cảm biến:**

- Mỗi `scanInterval` giây **gameplay time**, quét các Collider ở vùng gần, không làm toàn bộ truy vấn mỗi `Update`. Khi `Time.timeScale = 0`, `Time.time` không tiến nên sensor dừng quét theo chính sách này.
- Sau khi lọc FOV và vật cản, chọn **mục tiêu nhìn thấy gần nhất** theo khoảng cách đến `AimPoint`. Thứ tự Collider do overlap trả về không được xem là thứ tự ưu tiên.
- Trường `CurrentTarget` được cập nhật theo lần scan cuối; giữa hai lần quét, mục tiêu có thể đã di chuyển hoặc bị che. AI chiến đấu phải **kiểm tra lại điều kiện tức thời** ở thời điểm ra đòn.
- Khi có hơn 32 Collider trong phạm vi, phương thức NonAlloc có thể trả một tập chưa đủ. Cảnh báo buffer đầy giúp nhận ra lỗi thiết kế; có thể tăng dung lượng, giảm candidate layers hoặc chia vùng, không giả định 32 luôn đủ.
- `Physics.OverlapSphereNonAlloc` dùng Collider 3D; các đối tượng chỉ có Collider2D **không xuất hiện** trong kết quả.

**Đặt đúng mask:** nếu `targetLayers` gồm nền hoặc vũ khí, scan tốn chi phí và có thể không tìm được `TargetableActor`; nếu `obstacleLayers` chứa chính Collider của người chơi, tia có thể kết luận bị chặn sai. Một cách xây đáng tin cậy là tách layer `Target` và `WorldOccluder`, kiểm tra mọi prefab mới được đặt đúng layer. Trong game nhiều đội, còn cần lọc faction/team, không chỉ layer.

## 7. Truy vấn tầm đánh cận chiến và chống trúng nhiều lần

Thị giác quyết định **AI có thể phát hiện** mục tiêu; tầm đánh quyết định **cú vung hiện tại có trúng hay không**. Không dùng `CurrentTarget` từ lần scan trước làm chứng cứ duy nhất để gây sát thương, vì mục tiêu có thể vừa rời khỏi cung đánh.

Ví dụ một đòn vung kiếm có:

- Tâm truy vấn tại `AttackOrigin` ở phía trước/ngang thân.
- Bán kính **1,6 đơn vị**.
- Cung đánh toàn phần **120°** quanh `AttackOrigin.forward`.
- Damage **10 HP**, mỗi actor nhận tối đa **một lần** trong một lần thực thi đòn.
- Tường thuộc `WorldOccluder` có thể cản đòn theo chính sách game.

Tạo file **`GuardMeleeAttack.cs`**:

~~~csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class GuardMeleeAttack : MonoBehaviour
{
    [SerializeField] private Transform attackOrigin;
    [SerializeField, Min(0.1f)]
    private float attackRadius = 1.6f;
    [SerializeField, Range(1f, 360f)]
    private float attackArcDegrees = 120f;
    [SerializeField, Min(1)] private int damage = 10;
    [SerializeField] private LayerMask targetLayers;
    [SerializeField] private LayerMask obstacleLayers;

    private readonly Collider[] hits = new Collider[32];
    private readonly HashSet<TargetableActor> struck =
        new HashSet<TargetableActor>();

    // Gọi ở thời điểm đòn đánh có hiệu lực, ví dụ Animation Event.
    public void ExecuteHit()
    {
        if (attackOrigin == null)
        {
            return;
        }

        struck.Clear();
        Vector3 origin = attackOrigin.position;

        int count = Physics.OverlapSphereNonAlloc(
            origin, attackRadius, hits, targetLayers,
            QueryTriggerInteraction.Ignore);

        if (count == hits.Length)
        {
            Debug.LogWarning(
                "Attack buffer đầy; có thể chưa xét hết mục tiêu.",
                this);
        }

        for (int i = 0; i < count; i++)
        {
            Collider hitCollider = hits[i];
            if (hitCollider == null)
            {
                continue;
            }

            TargetableActor actor =
                hitCollider.GetComponentInParent<TargetableActor>();

            if (actor == null || !actor.IsAlive ||
                actor.transform.IsChildOf(transform) ||
                struck.Contains(actor))
            {
                continue;
            }

            Vector3 aim = actor.AimPosition;
            if (!SpatialPerceptionMath.IsInsideCone(
                    origin, attackOrigin.forward, aim,
                    attackRadius, attackArcDegrees))
            {
                continue;
            }

            bool wallBlocked = Physics.Linecast(
                origin, aim, obstacleLayers,
                QueryTriggerInteraction.Ignore);

            if (wallBlocked)
            {
                continue;
            }

            // Chỉ đánh dấu sau khi mọi điều kiện đã qua.
            // Dù actor có nhiều Collider cũng chỉ chịu 1 lần.
            struck.Add(actor);
            actor.ApplyDamage(damage);
        }
    }

    private void OnDrawGizmosSelected()
    {
        if (attackOrigin == null)
        {
            return;
        }

        Gizmos.color = Color.red;
        Gizmos.DrawWireSphere(
            attackOrigin.position, attackRadius);
    }
}
~~~

**Vì sao phải dùng `HashSet`?** Một actor có thể xuất hiện nhiều lần trong mảng `hits` do nhiều Collider con cùng chồng lấn vùng đánh. `HashSet<TargetableActor>` tập hợp theo **thực thể** để ngăn trừ HP nhiều lần. Nó được tái sử dụng giữa các lần `ExecuteHit`; hệ thống lớn cần cân nhắc cả chi phí cấp phát nội bộ khi tập kết quả phình ra.

**Giới hạn của ví dụ:** để kiểm tra cung đánh và khoảng cách, code dùng **`AimPoint` của actor**, không dùng điểm gần nhất trên Collider. Vì thế một quái lớn có cạnh collider nằm trong bán kính nhưng AimPoint ở ngoài có thể **không trúng**. Đây là chính sách chủ đích, không phải thuật toán hitbox chuẩn cho mọi loại vũ khí. Một game đối kháng chính xác hơn có thể dùng `Collider.ClosestPoint`, swept hitboxes, nhiều sample points hoặc weapon collision traces.

### 7.1. Gọi đòn đánh đúng thời điểm animation

Trong game dùng Animator, có thể đặt **Animation Event** tại frame thanh kiếm cắt qua mục tiêu để gọi `ExecuteHit()`, hoặc dùng state machine gameplay phát lệnh ở thời điểm đã định. Không nên gọi `ExecuteHit()` liên tục trong `Update` chỉ vì AI đang ở state Attack; như vậy mỗi frame có thể là một đòn mới.

Với hoạt ảnh **một cú đánh gồm nhiều frame sát thương**, cần giữ danh sách actor đã bị đánh **trong suốt hit window của cú đó**, thay vì xóa `struck` mỗi frame. Ví dụ `ExecuteHit()` ở trên đại diện cho **một lần kiểm tra duy nhất**; nếu thiết kế multi-sample swing, chuyển `struck.Clear()` sang `BeginAttack()` và xóa/đóng hit window ở `EndAttack()`.

**Chống tấn công quá nhanh:** lớp AI/combat điều khiển cooldown, trạng thái tấn công và tính hợp lệ của animation. `GuardMeleeAttack` chỉ thực thi truy vấn/hit tại thời điểm được yêu cầu, không tự quyết định lúc nào được vung kiếm. Nếu game multiplayer, hệ thống có quyền quyết định sát thương (thường phía server) phải xác thực đòn đánh; client chỉ hiển thị hiệu ứng không nên tự cấp quyền thay đổi HP authoritative.

### 7.2. Khi nào dùng SphereCast?

`Physics.SphereCast` quét một **hình cầu có bán kính** dọc theo một hướng, phù hợp kiểm tra thể tích chuyển động như projectile lớn hoặc vùng rộng hơn một ray mảnh. Nó **không đồng nghĩa** `OverlapSphere`:

- `OverlapSphere` hỏi “hiện tại hình cầu có chồng với Collider nào?”.
- `SphereCast` hỏi “hình cầu **di chuyển từ đây theo hướng này** có chạm Collider trên đường không?”.
- `Raycast` hỏi “tia mảnh theo hướng này chạm gì trước?”.

Một thanh kiếm vung theo quỹ đạo cong có thể cần **nhiều lần cast giữa các vị trí của vũ khí qua các bước thời gian** để giảm bỏ sót hit khi FPS thấp; chỉ một SphereCast từ nhân vật theo hướng trước mặt không mô tả đúng mọi chuyển động vung.

## 8. Physics.Raycast và NavMesh.Raycast không cùng mục đích

Trong game có điều hướng NavMesh, dễ nhầm “kiểm tra đường thẳng không bị chặn” của hai API:

~~~csharp
using UnityEngine.AI;

// Đoạn code minh họa khi đã có start/end nằm trên NavMesh.
bool navBlocked = NavMesh.Raycast(
    start, end, out NavMeshHit navHit, NavMesh.AllAreas);
~~~

`NavMesh.Raycast` trả về thông tin bị chặn dọc đoạn đường **trên NavMesh** theo area mask. Nó không thay thế phép raycast vật lý giữa mắt và mục tiêu: một bức tường cao có thể chặn **thị giác**; một hố ngoài NavMesh có thể chặn **đường đi** mà vẫn cho phép nhìn xuyên.

| Tình huống | Physics raycast thị giác | Truy vấn NavMesh |
| --- | --- | --- |
| Cửa kín chắn tầm nhìn | Có thể hit Collider cửa. | Tùy NavMesh/obstacle đang carve hoặc cập nhật. |
| Vách kính nhìn xuyên nhưng không đi qua | Chính sách chọn collider/layer quyết định kính có chặn mắt không. | Có thể chặn lộ trình. |
| Một vực sâu không có tường | Tầm nhìn có thể thông thoáng. | NavMesh không có đường đi trực tiếp. |
| Kẻ địch đứng sau bức tường | Tầm nhìn cần Physics/occlusion. | `NavMeshAgent` có thể tìm đường vòng qua tường. |

Nếu AI nhìn thấy mục tiêu, chưa chắc nó **đi tới được**. Phối hợp perception với `NavMeshAgent.SetDestination`/`CalculatePath` ở tầng ra quyết định; không liên tục tính đường đi trong mỗi lần kiểm tra từng Collider.

## 9. 2D, trigger và các trường hợp dễ gây kết quả sai

Game 2D dùng `Collider2D` cần API tương ứng:

~~~csharp
// Minh họa trong một phương thức có eye2D, target2D,
// targetLayers2D và wallLayers2D.
Collider2D nearby = Physics2D.OverlapCircle(
    eye2D.position, 5f, targetLayers2D);

Vector2 toTarget = target2D.position - eye2D.position;
RaycastHit2D wall = Physics2D.Raycast(
    eye2D.position, toTarget.normalized,
    toTarget.magnitude, wallLayers2D);

bool visible = nearby != null && wall.collider == null;
~~~

Đây là ví dụ **minh họa cách chọn API**, không phải hệ thị giác 2D hoàn chỉnh: `OverlapCircle` chỉ trả một Collider, chưa đảm bảo đó là `target2D` đang xét; muốn chọn đúng mục tiêu, kiểm tra đối tượng, góc nhìn và collider liên quan. Đối với sensor 2D có nhiều mục tiêu, dùng phiên bản truy vấn nhận bộ đệm hoặc tập kết quả phù hợp với phiên bản Unity.

### Một số bẫy thiết lập 3D/2D

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| AI nhìn xuyên qua tường | Tường không có Collider hoặc không nằm trong obstacle mask. | Kiểm tra Collider, layer, truy vấn che khuất. |
| AI không thấy mục tiêu ngay trước mặt | FOV dùng nhầm góc toàn phần/nửa góc, AimPoint quá cao, target mask sai. | In `dot`, khoảng cách, điểm ngắm và ngưỡng cosine. |
| AI tự thấy mình | Collider chính AI nằm trong target layer và không lọc self. | Lọc actor thuộc hierarchy của AI hoặc team/faction. |
| Kẻ địch có nhiều Collider bị đánh nhiều lần | Gây damage theo từng Collider thay vì actor. | Deduplicate theo thành phần gameplay trên root. |
| Vùng trigger vô hình làm chắn mắt | Dùng query trigger toàn cục hoặc mask không phù hợp. | Chọn `QueryTriggerInteraction.Ignore` khi thiết kế cần. |
| Tia không hit khi ở trong tường | Ray origin nằm bên trong Collider. | Dời EyePoint, xử lý va chạm/spawn phù hợp. |
| Buffer kết quả luôn đầy | `OverlapSphereNonAlloc` trả tối đa sức chứa mảng. | Tăng buffer/chia vùng và cảnh báo khi chạm giới hạn. |
| 2D AI raycast không thấy vật | Dùng `Physics.Raycast` cho Collider2D. | Đổi sang `Physics2D`. |
| AI tấn công mục tiêu đã chạy đi | Dùng cảm nhận từ scan cũ mà không kiểm tra lại khi đánh. | Recheck range, arc, obstacle tại hit frame. |
| Vừa nhìn thấy mục tiêu mà agent không tới được | Đường nhìn và NavMesh path là hai điều kiện khác nhau. | Kiểm tra NavMesh/SetDestination/path status riêng. |

## 10. Kiểm thử tách toán học khỏi vật lý Scene

### 10.1. EditMode test cho khoảng cách và FOV

Tạo **`SpatialPerceptionMathTests.cs`** trong Unity Test Framework/NUnit:

~~~csharp
using NUnit.Framework;
using UnityEngine;

public sealed class SpatialPerceptionMathTests
{
    [Test]
    public void CandidateWithDotPointEight_IsInsideNinetyFov()
    {
        Vector3 eye = new Vector3(0f, 1f, 0f);
        Vector3 aim = new Vector3(6f, 1f, 8f);

        Assert.IsTrue(SpatialPerceptionMath.IsInsideCone(
            eye, Vector3.forward, aim, 12f, 90f));
    }

    [Test]
    public void BehindAndBeyondRange_AreRejected()
    {
        Assert.IsFalse(SpatialPerceptionMath.IsInsideCone(
            Vector3.zero, Vector3.forward,
            Vector3.back * 5f, 12f, 90f));

        Assert.IsFalse(SpatialPerceptionMath.IsInsideCone(
            Vector3.zero, Vector3.forward,
            Vector3.forward * 13f, 12f, 90f));
    }

    [Test]
    public void HalfAngleMatters()
    {
        // Dot = 0.6 nhỏ hơn cos(45°) khoảng 0.707.
        Vector3 aim = new Vector3(8f, 0f, 6f);

        Assert.IsFalse(SpatialPerceptionMath.IsInsideCone(
            Vector3.zero, Vector3.forward, aim,
            12f, 90f));

        // FOV toàn phần 120°: nửa góc 60°, cos = 0.5.
        Assert.IsTrue(SpatialPerceptionMath.IsInsideCone(
            Vector3.zero, Vector3.forward, aim,
            12f, 120f));
    }
}
~~~

Các test này **không yêu cầu GameObject** và không thể xác nhận tường che hay LayerMask; đó là kiểm thử tích hợp physics trong **PlayMode**.

### 10.2. Ma trận kiểm thử tích hợp

| Thử nghiệm Scene | Kết quả đúng |
| --- | --- |
| Player trước mặt, cách 8 đơn vị, không có vật cản | Sensor nhận mục tiêu nếu nằm trong FOV và collider trên target layer. |
| Đặt tường vào đoạn từ EyePoint đến AimPoint | Sensor bỏ mục tiêu khi tường thuộc obstacle mask. |
| Player đứng sau lưng ở cùng khoảng cách | Loại bởi kiểm tra dot/FOV. |
| Thêm Collider con thứ hai trên Player | Sensor vẫn xem đây là **một TargetableActor**; đòn đánh không cộng damage hai lần. |
| Player dịch chuyển ra khỏi bán kính đánh trước hit frame | Không trúng ở lần `ExecuteHit()`, dù sensor vừa thấy trước đó. |
| Đặt một trigger giữa mắt và mục tiêu | Trigger không cản nếu truy vấn đặt `Ignore`. |
| Có nhiều hơn 32 Collider ứng viên | Cảnh báo buffer; không khẳng định đã xét mọi mục tiêu. |
| Tắt layer tường trong obstacle mask | Tia có thể nhìn xuyên — là kết quả phù hợp cấu hình nhưng sai thiết kế nếu không chủ ý. |
| Game pause bằng `Time.timeScale = 0` | Sensor dựa trên `Time.time` không tiếp tục quét trong pause. |

## 11. Bài thực hành: lính canh nhìn thấy và đánh mục tiêu

### Dữ liệu cấu hình

Tạo Scene 3D đơn giản:

1. Tạo `Ground` với Collider; tạo prefab `Guard` có root chứa `GuardSightSensor` và `GuardMeleeAttack`, thêm các Transform con `EyePoint` (cao khoảng **1,5**) và `AttackOrigin` (cao khoảng **1,0**, hướng +Z).
2. Tạo layer **Target** cho các Collider thuộc Player và layer **WorldOccluder** cho tường; đặt collider của Guard vào layer khác Target để tránh tự phát hiện.
3. Tạo `Player` có root `TargetableActor`, HP **30**, child `AimPoint` cao khoảng **1,2**, cùng một CapsuleCollider và thêm một BoxCollider con nếu muốn thử nhiều collider.
4. Gán sensor: `viewRadius = 12`, `viewAngle = 90°`, `scanInterval = 0,15 s`. Gán đúng target/obstacle masks.
5. Gán melee: `attackRadius = 1,6`, `attackArcDegrees = 120°`, `damage = 10`; test bằng cách gọi `ExecuteHit()` từ một nút debug **trong Play Mode**, rồi chuyển sang Animation Event khi có clip đòn đánh thực.
6. Tạo `Wall` có BoxCollider nằm trong WorldOccluder; di chuyển tường để che hoặc mở đường nhìn.

### Các yêu cầu

1. Đặt EyePoint tại `(0,1,0)`, hướng nhìn `+Z`; đặt AimPoint tại `(6,1,8)`. **Tự tính khoảng cách, dot và kết luận FOV**, chưa xét tường.
2. Thêm tường chắn giữa hai điểm, chạy sensor và ghi nhận `CurrentTarget` trước/sau khi có tường.
3. Đặt Player ở vị trí sao cho AimPoint cách AttackOrigin **1,4 đơn vị** phía trước; chạy `ExecuteHit()` một lần.
4. Thêm Collider thứ hai vào Player và thử lại trên một Player mới có đủ **30 HP**. Xác nhận mỗi lần đánh chỉ trừ 10 HP.
5. Đặt một Player có AimPoint phía sau Guard, cách **1 đơn vị**. Kiểm tra cung đánh **120°** có cho trúng không.
6. Đổi obstacle mask để bỏ layer Wall, quan sát sự thay đổi và khôi phục cấu hình.
7. Nhân bản nhiều Target để làm đầy buffer 32 Collider, quan sát cảnh báo và thảo luận giới hạn của kết quả.

### Tự đối chiếu

| Câu hỏi | Kết quả dự kiến |
| --- | --- |
| `(6,1,8)` so với `(0,1,0)` | Khoảng cách **10**; vector chuẩn hóa `(0,6;0;0,8)`, dot **0,8**. |
| FOV toàn phần `90°` | Ngưỡng `cos45° ≈ 0,707`; **0,8 ≥ 0,707**, nên nằm trong FOV. |
| Có tường chắn ray | Mục tiêu bị loại bởi obstacle raycast. |
| Đánh một Player HP 30, damage 10 | Còn **20 HP** sau một hit hợp lệ. |
| Player có hai Collider cùng trong vùng đánh | Vẫn chỉ **20 HP** sau một `ExecuteHit()` nhờ HashSet theo actor. |
| Player phía sau Guard | Dot âm, bị loại bởi cung đánh 120° dù đủ gần. |
| Bỏ tường khỏi obstacle mask | Raycast không thấy tường đó; có thể phát hiện qua tường. |
| Buffer 32 phần tử bị đầy | Có thể bỏ sót; không được xem kết quả là danh sách đầy đủ. |

**Câu hỏi mở:** khi NPC đang nhìn mục tiêu nhưng người chơi chạy quanh góc tường ngay trước khi đòn đánh chạm, nên gây sát thương không? **Gợi ý:** dùng truy vấn tầm đánh/che khuất **tại hit frame**, có chính sách rõ ràng nếu kỹ năng được thiết kế “khóa mục tiêu” hoặc tấn công theo vùng bất chấp che khuất.

## 12. Hiệu năng và nguyên tắc áp dụng

- **Lọc rẻ trước, raycast sau:** khoảng cách/góc/đội trước; chỉ raycast các ứng viên còn lại. Sensor có thể quét mỗi 0,1–0,25 giây tùy yêu cầu phản ứng; không cần mọi lính canh đều scan 60 lần/giây.
- **Tránh cấp phát lặp:** buffer `Collider[]` tái sử dụng và cache tham chiếu. `OverlapSphereNonAlloc` có giới hạn kết quả; đo tần suất đầy buffer và chi phí truy vấn.
- **Phân tầng quyền sở hữu:** sensor chỉ xuất trạng thái cảm nhận; state machine/behavior tree quyết định chase/attack; combat system xác định damage; NavMesh điều hướng trên mặt phẳng đi được.
- **Xem xét physics timing:** Transform vừa bị đổi từ script có thể chưa đồng bộ với bộ mô phỏng vật lý trong một số cấu hình/thời điểm. Hạn chế di chuyển Collider bằng Transform rồi raycast tức thì; dùng Rigidbody/vòng cập nhật hợp lý và chỉ `Physics.SyncTransforms` khi có yêu cầu rõ cùng số đo chi phí.
- **Đừng dùng `Debug.Log` mỗi scan trong build:** log chỉ cho debug và có thể gây CPU/GC spike. Dùng `Debug.DrawRay` hoặc Gizmos khi quan sát và Unity Profiler để đo.
- **Tính ổn định thiết kế:** Layers, trigger policy, điểm Eye/Aim, kết quả khi mục tiêu quá lớn và thứ tự ưu tiên phải nhất quán giữa prefab/Scene.
- **Đo trên thiết bị đích:** profile CPU Physics queries, số AI cùng lúc, số Collider, frame time và GC Alloc khi tăng mật độ enemy. Nếu AI có nhiều nhân vật, phân bổ lịch scan xen kẽ để tránh mọi sensor cùng chạy một frame.

## Ghi nhớ

**Thị giác và tầm đánh là các truy vấn hình học, không chỉ là khoảng cách.** Với AI 3D, dùng **OverlapSphere** tìm ứng viên, **Dot + cos(nửa FOV)** lọc góc, **Raycast/Linecast** kiểm tra vật cản; chỉ gây sát thương sau khi kiểm tra lại vùng đánh tại thời điểm đòn có hiệu lực. Chọn LayerMask và điểm Eye/Aim có chủ đích, tránh trúng lặp khi một actor có nhiều Collider và không xem `NavMesh.Raycast` là tia nhìn vật lý. Tách sensor khỏi quyết định AI, kiểm thử các trường hợp bị che/khuất/đa Collider và dùng Unity Profiler để kiểm tra hiệu năng trên thiết bị phát hành.
