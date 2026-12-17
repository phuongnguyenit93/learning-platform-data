# Kết nối hiệu ứng với va chạm, animation và trạng thái gameplay trong Unity

Một viên đạn chạm tường cần tạo tia lửa đúng điểm va chạm; trúng kẻ địch cần phát hiệu ứng **chỉ sau khi sát thương hợp lệ**; bước chân tạo bụi đúng nhịp animation; còn hào quang của boss phải tắt khi boss bị choáng hoặc chết. Nếu mỗi prefab tự kiểm tra HP, tự tạo hạt và tự bật/tắt audio, game dễ bị **double hit, hiệu ứng sai trạng thái, giật hình hoặc rò GameObject**.

Bài thuộc chương **Hiệu ứng hình ảnh** trong module **GAME_UNITY**, nơi phát triển và phát hành game bằng Unity với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là kết nối **sự kiện đã được gameplay xác nhận** với Particle System hoặc Visual Effect Graph, không để một hiệu ứng quyết định luật chơi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Tách **hit detected**, **damage accepted/blocked**, **animation timing** và **gameplay state changed**.
2. Phân biệt dữ liệu của `OnCollisionEnter` và `OnTriggerEnter` trong Physics 3D/2D.
3. Truyền điểm chạm/pháp tuyến tới VFX và xử lý orientation của particle prefab.
4. Viết chuỗi **Health → Damage Result → Feedback Presenter → VFX/Animator/Audio**.
5. Dùng **Animation Event** cho footstep mà không biến event thành nguồn luật sát thương.
6. Bật/tắt hiệu ứng vòng lặp theo state và cleanup khi disable, despawn hoặc unload scene.
7. Pool Particle System với ngân sách instance, tránh Instantiate/Destroy ở mỗi hit.
8. Biết khi nào chọn Particle System, VFX Graph, GPU effect hoặc giả lập đơn giản.
9. Đo CPU, GPU, overdraw, GC và khả năng hoạt động trên thiết bị đích.

## 2. Thiết kế luồng từ gameplay đến VFX

**Gameplay có quyền quyết định sự kiện nào hợp lệ; VFX chỉ phản hồi.** Một tia lửa xuất hiện không chứng minh enemy đã mất HP. Enemy có thể đang bất tử, được che bởi khiên hoặc game đã kết thúc.

~~~mermaid
flowchart TD
    I[Input/Collision/AI] --> R[Gameplay rules và State owner]
    R --> Q{Kết quả hợp lệ?}
    Q -- Không --> B[Blocked/Immune feedback nếu thiết kế cần]
    Q -- Có --> M[Cập nhật HP/State/Objective]
    M --> E[Thông báo kết quả có dữ liệu]
    E --> P[Feedback Presenter]
    P --> V[Particle System hoặc VFX Graph]
    P --> A[Animator/Audio/Camera/UI]
~~~

| Thành phần | Sở hữu | Không nên làm |
| --- | --- | --- |
| Projectile/Hitbox | Phát hiện tiếp xúc và gửi yêu cầu hit | Tự quyết định HP địch bị giảm |
| Health/Combat | Miễn nhiễm, damage, tử vong, kết quả hợp lệ | Instantiate particle, sửa UI |
| Presenter | Ánh xạ kết quả sang VFX, animation, audio | Quyết định thắng/thua |
| VFX Pool | Cấp phát/tái sử dụng instance | Làm mất damage nếu hết hạt rảnh |
| Animator/Animation Event | Nhịp pose, thời điểm biểu diễn | Tự cộng điểm hoặc cấp vật phẩm |
| Gameplay State owner | Chấp nhận chuyển state | Đoán state theo particle có còn phát không |

**Các loại tín hiệu nên đặt tên riêng:** `HitDetected`, `DamageAccepted`, `DamageBlocked`, `FootContact`, `StateChanged`, `ItemCollected`. Chúng giúp tránh dùng một event `OnHit` mơ hồ cho cả va chạm môi trường, damage và animation.

## 3. Bản đồ sự kiện và loại hiệu ứng

| Tình huống | Điều kiện | VFX và vòng đời |
| --- | --- | --- |
| Đạn đụng tường kim loại | Projectile chưa xử lý collision này | Sparks tại contact, **one-shot** |
| Đạn đụng đất | Surface được xác định | Dust burst, **one-shot** |
| Đạn trúng Enemy | Health chấp nhận damage | Impact/flash, Hit hoặc Die reaction |
| Enemy chặn damage | Combat trả Blocked | Shield spark; **không** phát animation đau |
| Bước chân chạm đất | Animation Event + raycast trúng Ground | Foot dust theo clip, one-shot |
| Player đáp đất | Motor xác nhận chuyển Airborne → Grounded | Landing dust, one-shot |
| Boss bắt đầu sạc | State transition thành công | Aura bắt đầu, **loop** |
| Boss bị stun/chết | Rời Charging, state mới được chấp nhận | Dừng aura, có thể phát burst |
| Nhặt vật phẩm | Inventory chấp nhận pickup | Sparkle + UI feedback |
| Level thắng | Game flow xác nhận Won một lần | Victory burst/âm thanh một lần |

Trước khi triển khai, ghi rõ: **điểm phát**, **hướng**, **cường độ**, **thời lượng**, **độ ưu tiên**, **owner** và **chính sách bỏ qua nếu quá tải** của từng hiệu ứng. One-shot cần tự kết thúc; loop phải có đường dừng rõ ràng.

## 4. Collision 3D không giống Trigger 3D

### Collision vật lý

`OnCollisionEnter(Collision collision)` cung cấp thông tin các tiếp điểm khi cấu hình Collider/Rigidbody và collision matrix cho phép callback.

~~~csharp
private void OnCollisionEnter(Collision collision)
{
    if (collision.contactCount <= 0)
        return;

    ContactPoint first = collision.GetContact(0);
    Vector3 hitPoint = first.point;
    Vector3 hitNormal = first.normal;

    // Dữ liệu hình học cho gameplay/VFX, không tự trừ HP tại đây.
}
~~~

Một va chạm có thể có **nhiều contact**. Với viên đạn nhỏ, contact đầu tiên thường đủ làm điểm phát; vật thể lớn có thể cần tổng hợp hoặc giới hạn số burst để không tạo hàng chục particle trên một lần chạm. Hướng normal phải được đối chiếu với **trục phát local của prefab**, vì `Quaternion.LookRotation(normal)` hướng trục +Z, trong khi nhiều particle mặc định phát dọc +Y.

### Trigger vật lý

`OnTriggerEnter(Collider other)` cho biết Collider nào đi vào vùng Trigger nhưng **không có `Collision` hay `ContactPoint`**:

~~~csharp
private void OnTriggerEnter(Collider other)
{
    Vector3 approximatePoint =
        other.ClosestPoint(transform.position);
    // Không suy ra normal chính xác từ callback này.
}
~~~

`ClosestPoint` là phương án xấp xỉ; với projectile nhanh hoặc decal cần bám mặt, hãy dùng **Raycast/SphereCast theo hướng di chuyển** và lấy `RaycastHit.point/normal`, hoặc dùng hit data do hệ projectile sở hữu. Không giả định callback trigger là “va chạm cứng” có đủ contact.

### 2D là một bộ API khác

Physics 2D dùng `Collider2D`, `Rigidbody2D`, `OnCollisionEnter2D(Collision2D)`, `OnTriggerEnter2D(Collider2D)`. Chọn đúng hệ vật lý; không pha `Collision.GetContact` 3D vào 2D. Với VFX trong mặt phẳng XY, rotation theo normal 2D thường cần xoay quanh Z hoặc thiết kế emitter 2D riêng.

**Checklist callback:** Collider có active? Is Trigger có đúng? Rigidbody phù hợp? Hai layer có được phép collision? Script nằm trên object nhận callback? Một viên đạn có nhiều colliders có thể kích hoạt nhiều callback, vì vậy cần một **guard resolved**.

## 5. Health: phát kết quả sau khi luật chấp nhận damage

Ví dụ sau cho Enemy 5 HP. `Health` không biết có bao nhiêu ParticleSystem, cũng không tự phát âm thanh. Nó kiểm tra damage và thông báo giá trị **đã áp dụng**.

### Health.cs

~~~csharp
using System;
using UnityEngine;

public readonly struct DamageResult
{
    public readonly int AppliedAmount;
    public readonly Vector3 Point;
    public readonly Vector3 Normal;
    public readonly bool IsFatal;

    public DamageResult(
        int amount, Vector3 point, Vector3 normal, bool fatal)
    {
        AppliedAmount = amount;
        Point = point;
        Normal = normal;
        IsFatal = fatal;
    }
}

public sealed class Health : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 5;

    public int CurrentHealth { get; private set; }
    public bool IsDead => CurrentHealth <= 0;

    public event Action<DamageResult> DamageAccepted;

    private void Awake()
    {
        ResetForSpawn();
    }

    public void ResetForSpawn()
    {
        CurrentHealth = Mathf.Max(1, maxHealth);
    }

    public bool TryApplyDamage(
        int amount, Vector3 point, Vector3 normal)
    {
        if (amount <= 0 || IsDead)
            return false;

        // Mở rộng ở đây: invulnerability, team, armor,
        // damage type, knockback rules...
        int applied = Mathf.Min(amount, CurrentHealth);
        CurrentHealth -= applied;

        var outcome = new DamageResult(
            applied, point, normal, IsDead);

        DamageAccepted?.Invoke(outcome);
        return true;
    }
}
~~~

**Bất biến:** damage bị từ chối không làm mất HP và không phát `DamageAccepted`. Khi HP đã 0, damage đến muộn không phát thêm hit reaction; một sự kiện chí mạng duy nhất có `IsFatal = true`.

Khi thêm bất tử/khiên, nên tạo một kiểu kết quả phân biệt `Accepted` và `Blocked`; presenter chỉ phát đúng hiệu ứng theo kết quả đó. Không ép `TryApplyDamage` trả true khi không thật sự áp damage chỉ để có VFX khiên.

**Pooling:** gọi `ResetForSpawn` khi một lượt thuê prefab mới bắt đầu; không tự reset HP ở mỗi `OnEnable` nếu object có thể disable giữa combat. Buff/debuff, cooldown và cờ chết cũng cần reset theo quy tắc run mới.

## 6. Presenter kết nối VFX, Animator và Audio

Một component nhận kết quả sát thương có thể cùng lúc yêu cầu impact particle, hit/death animation và audio. Nếu Animator không có transition cho trigger được đặt thì animation vẫn có thể không chạy; vì thế logic và cấu hình Animator Controller phải nhất quán.

### DamageFeedbackPresenter.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Health))]
public sealed class DamageFeedbackPresenter : MonoBehaviour
{
    [SerializeField] private Animator animator;
    [SerializeField] private AudioSource audioSource;
    [SerializeField] private AudioClip hitSfx;
    [SerializeField] private AudioClip deathSfx;
    [SerializeField] private ImpactFxPool impactPool;

    private static readonly int HitId = Animator.StringToHash("Hit");
    private static readonly int DieId = Animator.StringToHash("Die");

    private Health health;

    private void Awake()
    {
        health = GetComponent<Health>();
    }

    private void OnEnable()
    {
        if (health != null)
            health.DamageAccepted += HandleDamage;
    }

    private void OnDisable()
    {
        if (health != null)
            health.DamageAccepted -= HandleDamage;
    }

    private void HandleDamage(DamageResult data)
    {
        if (impactPool != null)
            impactPool.PlayAt(data.Point, data.Normal);

        if (animator != null)
            animator.SetTrigger(data.IsFatal ? DieId : HitId);

        AudioClip clip = data.IsFatal ? deathSfx : hitSfx;

        if (audioSource != null && clip != null)
            audioSource.PlayOneShot(clip);
    }
}
~~~

**Cách dùng:** gắn Health và presenter trên cùng Enemy root; gán Animator, AudioSource và pool từ scene composition root. Health phát kết quả, presenter chỉ tiêu thụ. Khi vừa chết, trigger **Die thay vì Hit**, tránh hai nhánh animation tranh nhau ở cùng một lần damage.

**Vòng đời quan trọng:** nếu Enemy bị Destroy ngay khi HP về 0, Animator death có thể chưa kịp chạy và AudioSource trên Enemy có thể dừng khi object bị hủy. Hãy dùng trạng thái **Dying** ở game controller rồi despawn sau khi death sequence kết thúc, hoặc phát death SFX/VFX qua pool riêng sống lâu hơn Enemy. Không cho presenter tự quyết định khi nào trao loot/đánh dấu quest hoàn thành.

## 7. Pool Particle System để phát hiệu ứng nhiều lần

Tạo/destroy prefab mỗi lần va chạm có thể làm tăng CPU, allocations và spike khi nhiều projectile cùng nổ. Một pool có **capacity cố định** sẽ tái sử dụng ParticleSystem đã phát xong.

### ImpactFxPool.cs

~~~csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class ImpactFxPool : MonoBehaviour
{
    [SerializeField] private ParticleSystem prefab;
    [SerializeField, Min(1)] private int capacity = 12;
    [SerializeField, Min(0f)] private float surfaceOffset = 0.02f;

    private readonly List<ParticleSystem> items =
        new List<ParticleSystem>();

    private void Awake()
    {
        if (prefab == null)
        {
            Debug.LogError("Chưa gán prefab ParticleSystem.", this);
            return;
        }

        for (int i = 0; i < capacity; i++)
        {
            ParticleSystem fx = Instantiate(prefab, transform);
            fx.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            items.Add(fx);
        }
    }

    public bool PlayAt(Vector3 position, Vector3 normal)
    {
        Vector3 direction = normal.sqrMagnitude > 0.0001f
            ? normal.normalized : Vector3.up;

        foreach (ParticleSystem fx in items)
        {
            if (fx == null || fx.IsAlive(true))
                continue;

            fx.transform.SetPositionAndRotation(
                position + direction * surfaceOffset,
                Quaternion.LookRotation(direction));

            fx.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
            fx.Play(true);
            return true;
        }

        // Quá tải: bỏ effect ưu tiên thấp, không spawn vô hạn.
        return false;
    }
}
~~~

**Cấu hình bắt buộc của prefab one-shot:** `Looping = false`, `Play On Awake = false`. Chỉnh trục phát để rotation theo normal đúng ý đồ, hoặc thêm rotation offset tại emitter. Nếu dùng subemitters, `IsAlive(true)` xét cả hệ con, tránh tái sử dụng khi hạt cũ chưa tan.

**Chính sách khi pool đầy:** mẫu trả `false` nhưng **không làm mất damage**. Nó phù hợp với bụi/tia lửa trang trí, không phù hợp nếu VFX là tín hiệu cảnh báo sống còn; khi đó dùng ngân sách riêng cho hiệu ứng ưu tiên cao hoặc fallback UI khác.

Pool phải sống trong **Level/Scene VFX owner**, không nằm dưới một Enemy bị Destroy sớm. Nếu pool bị disable/unload trong khi effect đang chạy, quyết định rõ có dừng/clear hay chờ hết hạt. Khi tạo pool bằng Addressables, owner vẫn phải quản lý handle và release đúng API.

## 8. Projectile: phân biệt trúng Enemy với trúng môi trường

Một projectile xử lý collision một lần; nếu đối tượng có Health thì gửi yêu cầu damage, còn tường/đất dùng impact môi trường.

### CollisionProjectile.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class CollisionProjectile : MonoBehaviour
{
    [SerializeField, Min(1)] private int damage = 1;
    [SerializeField] private ImpactFxPool environmentPool;

    private bool resolved;

    private void OnEnable()
    {
        resolved = false;
    }

    private void OnCollisionEnter(Collision collision)
    {
        if (resolved)
            return;

        resolved = true;

        if (collision.contactCount <= 0)
        {
            Despawn();
            return;
        }

        ContactPoint contact = collision.GetContact(0);
        Health target =
            collision.collider.GetComponentInParent<Health>();

        if (target != null)
        {
            bool accepted = target.TryApplyDamage(
                damage, contact.point, contact.normal);

            // Nếu accepted == false, gameplay có thể phát
            // DamageBlocked cho shield VFX riêng.
            // Không tự gọi presenter hit khi bị từ chối.
        }
        else if (environmentPool != null)
        {
            environmentPool.PlayAt(
                contact.point, contact.normal);
        }

        Despawn();
    }

    private void Despawn()
    {
        // Nếu projectile dùng pool thì trả về pool ở đây.
        Destroy(gameObject);
    }
}
~~~

**Luồng hoạt động:**

- Trúng Enemy hợp lệ: `TryApplyDamage` phát `DamageAccepted`, presenter phát impact/animation/audio.
- Trúng tường: không có Health nên projectile phát environment impact.
- Trúng Enemy đang miễn nhiễm: Health từ chối và không phát hit reaction. Có thể thêm `BlockedPresenter` nếu game yêu cầu phản hồi khác.

`resolved` được bật **trước** việc gọi hệ khác để ngăn event trùng. Với prefab projectile có Rigidbody, khi pool cần reset cờ, velocity, angular velocity, trail và thời gian sống. Mẫu không tự xử lý friendly fire, đạn xuyên nhiều mục tiêu hoặc va chạm chính người bắn: các quy tắc ấy thuộc combat layer.

**Vật thể bay nhanh:** collision mode không phù hợp có thể làm đạn xuyên tường giữa các physics steps; khi cần hit đáng tin cậy, dùng continuous collision detection hoặc sweep/raycast theo thiết kế projectile. Đừng để VFX che giấu một lỗi phát hiện hit.

## 9. Animation Event đồng bộ bụi bước chân

**Animation Event** đặt một mốc trong clip để gọi phương thức trên đối tượng nhận event của Animator. Đây là lựa chọn phù hợp cho bụi, SFX bước chân hoặc swing trail đúng khung animation. Nhưng không nên dùng mốc này làm **nguồn duy nhất của damage hoặc kết quả gameplay** vì clip có thể bị interrupt, skip, blend hoặc lặp.

### FootstepVfxBridge.cs

Đặt hai Animation Events tên `FootstepLeft` và `FootstepRight` tại các frame chân trái/phải chạm mặt đất; script gắn trên GameObject nhận event.

~~~csharp
using UnityEngine;

public sealed class FootstepVfxBridge : MonoBehaviour
{
    [SerializeField] private Transform leftFoot;
    [SerializeField] private Transform rightFoot;
    [SerializeField] private ImpactFxPool dustPool;
    [SerializeField] private LayerMask groundMask;
    [SerializeField, Min(0f)] private float minimumGap = 0.07f;
    [SerializeField, Min(0.01f)] private float rayLength = 0.55f;

    private float lastStepTime = -100f;

    public void FootstepLeft() => EmitAt(leftFoot);
    public void FootstepRight() => EmitAt(rightFoot);

    private void EmitAt(Transform foot)
    {
        if (foot == null || dustPool == null)
            return;

        if (Time.time - lastStepTime < minimumGap)
            return;

        Vector3 origin = foot.position + Vector3.up * 0.2f;

        if (!Physics.Raycast(
            origin, Vector3.down, out RaycastHit hit,
            rayLength, groundMask,
            QueryTriggerInteraction.Ignore))
            return;

        if (dustPool.PlayAt(hit.point, hit.normal))
            lastStepTime = Time.time;
    }

    private void OnEnable()
    {
        lastStepTime = -100f;
    }
}
~~~

**Tại sao cần Raycast?** Animation clip có thể tiếp tục phát khi nhân vật đang rời mép sàn hoặc chuyển qua trạng thái khác. GroundMask chỉ cho phép bụi khi có bề mặt hợp lệ gần bàn chân. `minimumGap` giảm event trùng từ animation blending, nhưng không thay quy tắc grounded của **movement controller** nếu game cần độ chính xác gameplay.

Khi dùng Animation Override Controller hoặc nhiều Animator, phải xác nhận đúng clip có event và phương thức nằm đúng object nhận thông báo. Với bề mặt cát/gỗ/đá, có thể đọc component `SurfaceType` từ collider trúng ray rồi chọn effect/sound riêng; không cần để Health hay PlayerController tự quản từng loại texture.

### Không lạm dụng Animation Events

- **Melee attack:** Event có thể bật một cửa sổ hitbox, nhưng combat service vẫn kiểm tra mục tiêu và tránh trúng cùng enemy nhiều lần trong một cú đánh.
- **Footstep:** Event cho nhịp hình ảnh; tiếng bước chân có thể cũng cần lọc theo grounded/surface.
- **Death:** Event cuối animation có thể hỗ trợ yêu cầu despawn, nhưng state owner phải có phương án fallback khi clip bị interrupt.
- **Loot/quest/victory:** không gắn luật thưởng hoặc thắng chỉ vào event của clip vì có thể bị skip hoặc lặp.

Nếu cần phản hồi lúc **vào/ra trạng thái animation**, cân nhắc `StateMachineBehaviour.OnStateEnter/OnStateExit`, nhưng vẫn phân biệt Animator state với gameplay state.

## 10. Hiệu ứng loop phải có đường dừng theo state

Aura boss khi sạc, khói máy bị hỏng hoặc glowing shield là **loop effects**. Chúng không thể chỉ được `Play()` khi một animation bắt đầu mà không có luật tắt khi đổi state.

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Charging: Gameplay xác nhận charge
    Charging --> Attacking: Charge xong
    Charging --> Stunned: Bị ngắt
    Attacking --> Idle: Attack kết thúc
    Stunned --> Idle: Hết stun
    Idle --> Dead: HP về 0
    Charging --> Dead: HP về 0
    Attacking --> Dead: HP về 0
    Stunned --> Dead: HP về 0
~~~

### LoopVfxPresenter.cs

~~~csharp
using UnityEngine;

public enum VisualCombatState
{
    Idle,
    Charging,
    Attacking,
    Stunned,
    Dead
}

public sealed class LoopVfxPresenter : MonoBehaviour
{
    [SerializeField] private ParticleSystem chargingAura;
    [SerializeField] private ParticleSystem stunnedEffect;

    private VisualCombatState current = VisualCombatState.Idle;

    private void Awake()
    {
        StopAll();
    }

    public void ApplyConfirmedState(VisualCombatState next)
    {
        if (current == next)
            return;

        current = next;
        StopAll();

        if (next == VisualCombatState.Charging &&
            chargingAura != null)
            chargingAura.Play(true);

        if (next == VisualCombatState.Stunned &&
            stunnedEffect != null)
            stunnedEffect.Play(true);
    }

    private void StopAll()
    {
        if (chargingAura != null)
            chargingAura.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);

        if (stunnedEffect != null)
            stunnedEffect.Stop(
                true, ParticleSystemStopBehavior.StopEmittingAndClear);
    }

    private void OnDisable()
    {
        StopAll();
        current = VisualCombatState.Idle;
    }
}
~~~

Boss gameplay controller gọi `ApplyConfirmedState` **sau khi** chuyển trạng thái thật thành công. VisualCombatState chỉ là **bản biểu diễn**, không thay thế state machine gameplay. Hai enum/controller tự chạy độc lập là nguồn lỗi không đồng bộ.

`StopEmittingAndClear` dừng và xóa hạt hiện có ngay. Nếu thiết kế muốn hào quang **tan dần**, có thể dùng `StopEmitting`, nhưng phải xác định thời gian fade và kiểm soát khi despawn. `OnDisable` đảm bảo không có loop còn hoạt động khi object được trả về pool.

## 11. Particle System hay Visual Effect Graph?

| Tiêu chí | Particle System | Visual Effect Graph |
| --- | --- | --- |
| Hệ xây dựng | Module Particle System và ParticleSystemRenderer | Graph Spawn/Initialize/Update/Output |
| Điểm mạnh | Dễ làm impact, dust, muzzle flash, nhiều platform | Các hiệu ứng hạt quy mô lớn và mô phỏng hướng GPU trên platform hỗ trợ |
| Runtime API | `Play`, `Stop`, `Emit`, transform, modules | `VisualEffect.SendEvent`, exposed properties/attributes |
| Ownership | GameObject/ParticleSystem pool | VisualEffect instance, graph event/instance pool |
| Lưu ý | CPU/module overhead, draw calls, overdraw | Compute/graphics API, package/pipeline, GPU buffers |
| Kiểm thử | Profiler CPU/GPU và material renderer | GPU profiling, platform support, shader/graph compatibility |

**Không mặc định Graph nhanh hơn:** một hiệu ứng 15 hạt có thể đơn giản hơn bằng Particle System. VFX Graph mạnh ở một số hiệu ứng phức tạp hoặc mật độ hạt cao, nhưng vẫn có chi phí overdraw, texture và GPU simulation. Phải kiểm tra package **Visual Effect Graph**, render pipeline và graphics API của **bản Unity/thiết bị đích**.

### Ví dụ gửi event cho VFX Graph

Ví dụ sau chỉ biên dịch khi dự án đã cài package VFX Graph và graph có exposed Vector3 property `ImpactPosition` cùng custom event `OnImpact`:

~~~csharp
using UnityEngine;
using UnityEngine.VFX;

public sealed class GraphImpactBridge : MonoBehaviour
{
    [SerializeField] private VisualEffect effect;

    private static readonly int PositionId =
        Shader.PropertyToID("ImpactPosition");

    public void PlayImpact(Vector3 position)
    {
        if (effect == null)
            return;

        effect.SetVector3(PositionId, position);
        effect.SendEvent("OnImpact");
    }
}
~~~

Khi nhiều impact cùng được gửi vào **một VisualEffect instance**, một exposed property dùng chung có thể bị ghi đè nếu graph không lưu dữ liệu theo event như mong muốn. Với nhu cầu burst song song theo nhiều điểm, cần kiểm tra **event attributes**, cơ chế spawn hoặc instance pooling phù hợp với phiên bản VFX Graph đang dùng; không giả định mỗi `SendEvent` tự lưu một bản sao property độc lập.

## 12. Đồng bộ VFX, audio, camera và UI

Một kết quả damage có thể được quan sát bởi nhiều hệ:

~~~text
DamageAccepted { amount, point, normal, fatal }
          |
          +-- VFX: impact, hit flash
          +-- Animator: Hit hoặc Die
          +-- Audio: hit/death SFX
          +-- Camera: impulse có giới hạn
          +-- UI: HP/damage number
~~~

Để tránh hiệu ứng nhân đôi, các presenter nên **cùng tiêu thụ kết quả từ một owner gameplay**, thay vì presenter VFX gọi presenter Audio rồi Audio lại phát một event damage khác. Với những sự kiện có thể lặp từ mạng/replay, thêm **event ID/run ID** và cơ chế deduplicate nếu cần.

### Thời điểm phát thông thường

| Hiệu ứng | Mốc nên dùng | Điểm cần phân biệt |
| --- | --- | --- |
| Muzzle flash | Khi controller xác nhận vũ khí bắn | Không chờ đạn va chạm |
| Bullet impact | Khi projectile/sweep giải quyết hit | Contact/normal không có sẵn ở Trigger |
| Footstep | Mốc Animation Event, kiểm tra Ground | Không để clip tự trừ stamina/HP |
| Landing dust | Motor xác nhận Airborne → Grounded | Có thể không trùng clip Land |
| Boss aura | Gameplay chuyển vào Charging | Dừng khi rời state |
| Victory burst | GameFlow xác nhận Won | Không phát lại nếu callback lặp |

**Pause/time scale:** gameplay VFX thường dừng khi `Time.timeScale = 0`; UI thông báo pause có thể cần dùng thời gian không scaled. Tránh bật unscaled update cho mọi particle/animation vì như vậy thế giới vẫn “chuyển động” khi người chơi đã pause. Chọn policy theo từng hệ và kiểm tra trên build.

## 13. Pool, respawn, chuyển scene và tải tài nguyên

### Những vòng đời dễ gây lỗi

- **Projectile pool:** reset `resolved`, Rigidbody velocity, trail renderer, các cờ hit khi spawn lại.
- **Enemy pool:** reset Health, Animator triggers, material flash, aura và event subscription.
- **Death sequence:** nếu Enemy bị Destroy ngay, effect con/audio clip có thể mất; hãy để effect thuộc pool riêng, hoặc chờ kết thúc death.
- **Scene unload:** VFX Pool của Level01 bị hủy; không để manager persistent tiếp tục giữ reference tới pool của scene cũ.
- **Async load:** prefab VFX từ Addressables có thể tải xong sau khi scene đã chuyển; owner phải nhận diện run/scene generation cũ, bỏ kết quả và release handle.
- **Event subscription:** subscribe ở `OnEnable` và unsubscribe ở `OnDisable` để listener đã vô hiệu hóa không nhận damage.
- **Addressables:** `SetActive(false)` chỉ giữ object inactive; không tự release prefab/AssetBundle. Khi dùng `InstantiateAsync`/`LoadAssetAsync`, owner phải release đúng instance/handle theo API tương ứng.

**Culling theo camera:** có thể bỏ VFX trang trí ở xa/ngoài màn hình, nhưng không được bỏ luôn yêu cầu damage hoặc state transition. `IsAlive` và số particle đang phát cũng không được dùng làm điều kiện enemy thực sự chết.

### Hiệu ứng quan trọng cần quyền ưu tiên

Nếu một pool 12 instance đã đầy bụi trang trí, hiệu ứng cảnh báo một đòn nguy hiểm không nên bị bỏ theo cùng chính sách. Cách đơn giản là **tách pool theo độ ưu tiên** hoặc cung cấp fallback như UI marker/audio. Dữ liệu gameplay không phụ thuộc vào việc hiệu ứng có phát thành công không.

## 14. Kiểm tra hiệu năng: CPU, GPU và overdraw

VFX có thể gây nghẽn ở nhiều lớp:

| Chi phí | Ví dụ | Công cụ |
| --- | --- | --- |
| CPU | Instantiate/Destroy, ParticleSystem updates, collision modules | Unity Profiler Scripts/Particles |
| GC | Tạo collection/closure/chuỗi trong từng hit | Profiler GC Allocations |
| GPU | Particle transparent che nhiều pixel, distortion, soft particles | GPU profiler và Frame Debugger |
| Draw calls | Nhiều material/renderer khác nhau, không batching | Frame Debugger/Rendering stats |
| Memory | Flipbook textures, prefab instances, VFX Graph buffers | Memory Profiler |
| Asset loading | Lần đầu spawn prefab/compile shader nặng | Player build/profile loading |

### Những cách giảm chi phí có kiểm chứng

1. Prewarm one-shot pool trước khi combat, không Instantiate mỗi collision.
2. Giới hạn **peak concurrent VFX**, ghi số lần pool bị đầy.
3. Giảm particle count, kích thước billboard che màn hình và transparent overdraw.
4. Tắt bóng đổ của bụi/sparks nhỏ nếu không giúp ích gameplay.
5. Dùng LOD/distance culling cho effect phụ; giữ feedback gameplay quan trọng.
6. Khi nhiều hit rất gần nhau, có thể gộp burst/âm thanh theo khoảng thời gian nếu không gây mất tín hiệu.
7. Không tải texture/clip từ Addressables ngay trong callback va chạm nếu có thể preload.
8. So kết quả trên device yếu nhất, mạng/asset loading thật, nhiều resolution và graphics API cần hỗ trợ.

**Ví dụ ngân sách giả định:** scene thử có 12 impact effect đồng thời; nếu có 30 projectile trúng cùng frame, nhiều effect trang trí bị bỏ nhưng **HP vẫn phải giảm theo luật**. Con số 12 chỉ là dữ kiện bài tập, không phải khuyến nghị cố định cho mọi sản phẩm.

## 15. Chẩn đoán lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Một đạn trừ HP hai lần | Nhiều collider/contact, thiếu guard | `resolved` hoặc hit/attack ID |
| Enemy bất tử vẫn chớp đỏ | Projectile phát presenter trực tiếp | Chỉ phát khi Health chấp nhận |
| Trigger không có contact | Dùng `OnTriggerEnter` nhưng muốn `Collision` | Raycast/sweep hoặc ClosestPoint có giới hạn |
| Sparks phun vào tường | Trục emitter không khớp normal | Kiểm tra +Y/+Z và rotation |
| Footstep khi nhảy | Không có kiểm tra Ground | Raycast + mask và grounded policy |
| Hai bước chân một frame | Clip blend/Animation Events trùng | Debounce và transition check |
| Boss còn aura sau chết | Không stop ở state exit | Stop/clear trong presenter |
| Die animation bị cắt | Destroy Enemy ngay khi HP về 0 | Dying stage hoặc owner effect riêng |
| Pool đầy nhưng tăng GameObject | Fallback Instantiate vô hạn | Hard capacity hoặc policy rõ |
| Pool luôn báo hết chỗ | Prefab Looping true, `IsAlive` luôn true | Kiểm tra prefab/child emitters |
| Respawn giữ VFX cũ | Không reset state khi thuê pool | Reset Health/Animator/VFX |
| Đổi scene vẫn phát hit cũ | Event subscriber/coroutine/handle rò | Unsubscribe, kiểm tra generation |
| VFX không hiện trên mobile | Shader/pipeline/Graph không tương thích | Test build thật |
| FPS giảm dù CPU ổn | Transparent overdraw/GPU fragment cost | GPU profiler, giảm particle footprint |

**Thứ tự debug:** callback có chạy không → gameplay có chấp nhận không → presenter có còn subscribe không → pool có instance rảnh không → particle/graph có được cấu hình đúng không → shader/pipeline có render không → Profiler cho thấy chi phí gì. Không sửa shader nếu nguồn lỗi là combat từ chối damage.

## 16. Bài thực hành: đạn, bước chân và aura boss

**Bối cảnh:** dựng scene Unity 3D có Player, Enemy 5 HP, một bức tường kim loại, mặt đất, Boss có trạng thái Charging/Stunned/Dead và camera gameplay.

### Dữ kiện bắt buộc

| Hạng mục | Yêu cầu |
| --- | --- |
| Enemy | 5 HP, mỗi projectile gây 1 damage |
| Projectile | Collision 3D, xử lý đúng một lần, despawn khi va chạm |
| Tường | Metal sparks ở contact point/normal |
| Enemy hit | VFX + Hit/Die animation + SFX sau damage hợp lệ |
| Pool sparks | Capacity 12, non-looping, Play On Awake off |
| Footstep | Hai Animation Events, Ground Raycast, minimum gap 0,07 s |
| Boss | Charging bật aura; Stunned/Dead tắt aura |
| Kiểm thử | Multi-collider, pause, pooling, respawn, unload scene |
| Đo | CPU/GPU, số effect bị bỏ, GC, memory trên Player build |

### Các bước

1. **Asset:** tạo prefab sparks/dust ParticleSystem phù hợp Built-in/URP/HDRP của dự án, chỉnh trục phát và material.
2. **Pool:** gắn hai `ImpactFxPool` vào LevelRoot: một cho sparks, một cho dust. Đặt capacity và kiểm tra không tự play khi tạo.
3. **Enemy:** gắn Health, Animator với trigger Hit/Die, AudioSource và DamageFeedbackPresenter; gán pool references.
4. **Projectile:** gắn Rigidbody, Collider, `CollisionProjectile`; đặt collision layers để bắn được tường và Enemy.
5. **Va chạm:** bắn tường → sparks; bắn Enemy → trừ HP và feedback; Enemy chết sau 5 hit đúng quy tắc.
6. **Blocked hit:** mở rộng Health có thời gian bất tử để trả false; chứng minh khi bất tử thì hit reaction không xuất hiện, có thể thêm shield VFX riêng.
7. **Animation:** thêm FootstepLeft/Right Events vào clip chạy; chỉ phát dust khi raycast tìm thấy Ground.
8. **Boss:** gọi ApplyConfirmedState từ state controller sau transition; thử Charging → Stunned và Charging → Dead.
9. **Multi-collider:** cho Enemy hai child Colliders, kiểm tra một projectile không tạo nhiều damage.
10. **Pool:** gửi 30 projectile vào cùng vùng trong một khoảng ngắn; ghi số effect bị bỏ mà không làm mất damage.
11. **Lifecycle:** trả projectile về pool, disable/respawn Enemy, unload scene rồi load lại; không còn VFX loop hay listener của scene cũ.
12. **Build:** đo frame time trên thiết bị đích, so cảnh nhiều hạt với cảnh giảm count/billboard và ghi nhận GPU overdraw.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Hit tường | Sparks tại điểm chạm, không sửa HP |
| Hit Enemy | HP giảm 1, impact/hit feedback một lần |
| Damage bị từ chối | Không phát hit reaction sai |
| HP từ 1 xuống 0 | Die thay vì Hit trigger |
| Chân chạm đất | Dust đúng nhịp và đúng layer Ground |
| Chân đang ở trên không | Không phát dust |
| Boss Charging | Aura đang phát |
| Boss Stunned/Dead | Aura đã dừng |
| Pool 12 đầy | Không instantiate thêm vô hạn, damage vẫn chính xác |
| Enemy respawn | Health/VFX/Animator trạng thái sạch |
| Scene reload | Không còn callback hoặc owner cũ |
| Bản build | Hình ảnh, animation, âm thanh và FPS phù hợp |

**Điểm kiểm chứng quan trọng:** khi pool không còn slot để vẽ impact, Enemy vẫn phải mất HP chính xác và game vẫn có thể kết thúc. Điều đó chứng minh rằng **presentation không quyết định gameplay**.

## 17. Câu hỏi ôn tập

1. Vì sao một effect đã được phát không có nghĩa đòn đánh đã được chấp nhận?
2. `OnCollisionEnter` và `OnTriggerEnter` khác nhau thế nào về dữ liệu điểm chạm?
3. Tại sao một projectile cần guard `resolved` dù physics callback thường gắn với một va chạm?
4. Vì sao nên phát `DamageAccepted` **sau khi** thay đổi HP?
5. Làm sao phân biệt hiệu ứng trúng khiên với hit reaction gây damage?
6. Nếu Enemy bị Destroy ngay khi chết, điều gì xảy ra với AudioSource và particle là child?
7. Pool dựa trên `ParticleSystem.IsAlive(true)` có hạn chế gì nếu prefab Looping?
8. Animation Event dùng tốt cho bước chân nhưng nguy hiểm thế nào nếu dùng làm luật trao thưởng?
9. Vì sao Boss state controller cần phát thông báo cho VFX khi **rời** Charging?
10. Khác biệt quan trọng giữa one-shot impact và loop aura là gì?
11. Khi nào VFX Graph thích hợp hơn Particle System, và cần kiểm tra package/platform gì?
12. Một VisualEffect nhận nhiều `SendEvent` có dùng chung exposed property sẽ gặp rủi ro nào?
13. Vì sao culling effect ngoài camera không được khiến damage bị mất?
14. Những số liệu nào giúp nhận diện CPU spawn spike và GPU transparent overdraw?
15. Khi VFX dùng Addressables và object pool, ai có trách nhiệm release handle?
16. Vì sao hiệu ứng cảnh báo quan trọng nên có budget/fallback khác bụi trang trí?

**Kết luận:** Kết nối hiệu ứng đáng tin cậy bắt đầu từ **kết quả gameplay có chủ sở hữu rõ ràng**, rồi mới tới contact point, mốc animation và thời điểm chuyển state. Presenter, Particle System/VFX Graph và pool biến kết quả đó thành hình ảnh/âm thanh mà **không sửa luật chơi**. Khi quản lý tốt subscription, pooling, scene lifecycle và đo trên thiết bị đích, game có thể phản hồi phong phú mà vẫn chính xác và ổn định.

