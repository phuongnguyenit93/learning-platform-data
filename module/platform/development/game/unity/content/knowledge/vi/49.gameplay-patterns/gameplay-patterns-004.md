# Chặn nhận sát thương lặp trong một lần va chạm rồi cập nhật thanh máu theo sự kiện

## Mục tiêu học tập

Trong Unity, nhân vật có 100 HP bước vào một bẫy gai gây 20 sát thương. Nếu script trừ máu mỗi lần `OnTriggerStay` được gọi, HP có thể giảm 100 → 80 → 60 → 40 chỉ vì nhân vật đứng trong bẫy qua nhiều bước mô phỏng vật lý. Nếu nhân vật còn có collider ở chân và thân, ngay cả cách xử lý sơ sài trong `OnTriggerEnter` cũng có thể gây **hai lần trừ máu trong một lượt chạm**. Một lỗi khác là thanh HP chỉ cập nhật trong `Update()` và vẫn tốn công khi HP không đổi.

Bài thuộc chương **Mẫu gameplay Unity** trong module **GAME_UNITY** — phát triển và phát hành trò chơi với Unity, tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

**Yêu cầu gameplay của bài:** **mỗi đối tượng nhận tối đa một lượt sát thương từ mỗi vùng gây sát thương trong một lần tiếp xúc liên tục**, dù đối tượng có nhiều collider. Khi **tất cả** collider của đối tượng rời vùng, lần vào kế tiếp được phép gây sát thương mới. **HP thuộc về model**, thanh máu chỉ quan sát sự kiện.

Sau bài học, bạn có thể:

1. Phân biệt `OnTriggerEnter`, `OnTriggerStay`, `OnTriggerExit` và nhánh va chạm vật lý `OnCollision...`.
2. Giải thích vì sao **một GameObject nhiều collider** không tương ứng với một callback.
3. Tổ chức khóa chống trùng **theo mục tiêu + tập collider đang tiếp xúc**, thay vì theo frame.
4. Viết `Health` là nơi duy nhất thay đổi HP và phát `HealthChanged` khi số HP đổi.
5. Viết `DamageOncePerContactZone` chỉ tính một hit cho một phiên tiếp xúc liên tục.
6. Dọn contact state khi đối tượng bị hủy, disable hoặc đưa về object pool.
7. Bind `HealthBarPresenter` với UI Slider/TextMeshPro bằng subscribe/unsubscribe theo vòng đời.
8. Phân biệt quy tắc **once per contact**, **cooldown**, **invulnerability frames** và **damage over time**.
9. Kiểm tra cấu hình Rigidbody/Collider, 2D/3D, trật tự sự kiện và hiệu năng trên Player.
10. Thực hành, đo kỳ vọng HP chính xác và lập ma trận test tránh regression.

> **Nguyên tắc:** Callback vật lý chỉ **đề xuất tác động**; `Health` quyết định số HP hợp lệ; UI hiển thị giá trị phát ra từ model. **Không dùng giá trị Slider để tính gameplay.**

---

## 1. Ba lỗi rất giống nhau nhưng có nguyên nhân khác nhau

| Dấu hiệu | Nguồn lỗi thường gặp | Phương án đúng cho bài |
| --- | --- | --- |
| Nhân vật đứng trên bẫy 1 giây bị trừ liên tục | `TakeDamage()` trong `OnTriggerStay`/`OnCollisionStay`. | Gây một hit khi **phiên tiếp xúc bắt đầu**. |
| Nhân vật có collider thân + chân, bước vào một lần bị trừ hai lần | Hai callback `OnTriggerEnter` khác collider. | Dedupe theo **Health target**, giữ tập collider đang chạm. |
| HP model đã đổi nhưng thanh máu đứng yên/sai sau bật panel | View chỉ init trong `Start` hoặc cache giá trị cũ. | Subscribe `HealthChanged`, **đọc snapshot ngay lúc bind/enable**. |
| Thanh máu vẫn format lại mỗi frame | UI đọc HP trong `Update()`. | Cập nhật UI chỉ khi event phát hoặc view đổi target. |
| Qua pool một lượt bẫy mới không gây sát thương | Contact cũ không được xóa khi collider biến mất. | Dọn trạng thái theo lifecycle, không chỉ chờ `OnTriggerExit`. |

**Định nghĩa một phiên tiếp xúc (contact session):** khoảng thời gian **ít nhất một collider thuộc cùng một Health** vẫn còn nằm trong cùng một damage zone. Phiên chỉ kết thúc khi **số collider chạm = 0**, hoặc khi owner/object bị despawn và contact state được reset theo chính sách.

Một bẫy gây 20 sát thương và một bẫy khác gây 20 sát thương là **hai nguồn độc lập**. Bài không gộp mọi nguồn sát thương trong scene thành một khóa toàn cục.

## 2. Kiến trúc data flow

~~~mermaid
flowchart LR
    P["Physics 3D<br/>OnTriggerEnter/Exit"] --> Z["Damage Zone<br/>Contact tracking"]
    Z -->|"Một lần khi bắt đầu overlap"| H["Health model<br/>TryTakeDamage"]
    H -->|"HealthChanged(current,max)"| V["HealthBarPresenter"]
    V --> S["uGUI Slider + TMP_Text"]
    H -->|"Died, nếu HP = 0"| G["Gameplay / respawn"]
    G -->|"ResetForSpawn + despawn cleanup"| H
    G -->|"Clear contact state"| Z
~~~

**Trách nhiệm rõ ràng:**

- **Collider/Rigidbody:** phát hiện cặp hình học chồng lấn; không quyết định HP.
- **Damage zone:** lọc mục tiêu, theo dõi colliders và quyết định *khi nào thử một hit*.
- **Health:** xác thực lượng sát thương, clamp HP về \([0,max]\), phát sự kiện khi thực sự thay đổi.
- **HUD/health bar:** chỉ nhận `HealthChanged` và render; không gọi `TakeDamage`.
- **Pool/respawn owner:** bảo đảm vòng đời mục tiêu và danh sách contacts không giữ trạng thái từ lượt spawn cũ.

Một `Health` có thể được đặt ở root của prefab `Player`, trong khi các child colliders ở `Body`/`FootSensor`. Zone tìm `GetComponentInParent<Health>()` để quy về **cùng một chủ thể gameplay**.

### Sơ đồ ví dụ

~~~text
SCN_ContactLab
├── Player                         (Health, Rigidbody)
│   ├── Visual
│   ├── BodyCollider               (CapsuleCollider)
│   └── FootCollider               (BoxCollider)
├── SpikeZone                      (BoxCollider: Is Trigger)
│   └── DamageOncePerContactZone
└── Canvas
    └── HealthHUD                  (Slider + TMP_Text)
        └── HealthBarPresenter     (target = Player.Health)
~~~

Không nên đặt cả `BodyCollider` và `FootCollider` trên những GameObject thuộc **hai Health khác nhau** nếu chúng đại diện cho cùng một nhân vật. Nếu collider chân chỉ dùng để ground-check, hãy xem collision matrix để tránh nó gây hit ngoài ý muốn; bài vẫn chủ động xử lý trường hợp nhiều collider cùng tham gia overlap.

## 3. Chọn Trigger hay Collision?

Unity có hai hệ physics độc lập: **3D** (`Collider`, `Rigidbody`, `Physics`) và **2D** (`Collider2D`, `Rigidbody2D`, `Physics2D`). Các callback của chúng **không giao nhau**.

| Tình huống | Callback hợp lý | Ghi chú |
| --- | --- | --- |
| Bẫy gai/hitbox không cần đẩy nhân vật | `OnTriggerEnter(Collider)` và `OnTriggerExit(Collider)`. | Phù hợp ví dụ chính. |
| Va đập vào tường, cần vận tốc va chạm | `OnCollisionEnter(Collision)`. | Có `relativeVelocity`, contact points. |
| Vật ở trong vùng độc qua nhiều giây | `OnTriggerStay` + tick timer **có chủ đích**. | Đây là **damage over time**, không phải once-per-contact. |
| 2D top-down/platformer | `OnTriggerEnter2D(Collider2D)` / `OnTriggerExit2D`. | Cần `Rigidbody2D` theo quy tắc 2D. |
| Đạn bắn từng lần, dùng pool | Hitbox mỗi **attack instance/projectile life**. | Cần clear hit registration khi phát đạn mới. |

Trong 3D, để nhận trigger events, hai object cần colliders, **ít nhất một collider được bật Is Trigger và ít nhất một phía thuộc physics body (Rigidbody)**. Không đặt hai collider tĩnh không có Rigidbody rồi mong trigger báo. Với `OnCollisionEnter` 3D, thông thường ít nhất một phía có **non-kinematic Rigidbody** để nhận collision message; kiểm chính xác theo physics setup.

Các callback xảy ra theo **bước mô phỏng vật lý**, không buộc trùng thời điểm `Update()`/frame render. Không dùng `Time.frameCount` làm khóa “một lần va chạm”: một contact có thể kéo dài nhiều frames, còn một frame có thể chứa nhiều bước physics.

Nguồn: [OnTriggerEnter — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerEnter.html), [OnTriggerExit](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerExit.html), [OnCollisionEnter](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnCollisionEnter.html).

## 4. C# mẫu 1 — Health là nguồn sự thật

Tạo script `Health.cs` trên GameObject root của nhân vật.

~~~csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class Health : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int maximumHealth = 100;

    public int Maximum => Mathf.Max(1, maximumHealth);
    public int Current { get; private set; }

    public event Action<int, int> HealthChanged;
    public event Action Died;

    // Cho contact zones và UI biết owner đã
    // vô hiệu hóa/despawn, tránh giữ stale contacts.
    public event Action<Health> Deactivated;

    private void Awake()
    {
        Current = Maximum;
    }

    public bool TryTakeDamage(int amount)
    {
        if (!isActiveAndEnabled ||
            amount <= 0 ||
            Current <= 0)
            return false;

        // Không overflow nếu amount rất lớn.
        int applied = Mathf.Min(amount, Current);
        Current -= applied;

        // Event chỉ phát khi HP thực sự đổi.
        HealthChanged?.Invoke(Current, Maximum);

        if (Current == 0)
            Died?.Invoke();

        return true;
    }

    public bool TryHeal(int amount)
    {
        if (!isActiveAndEnabled ||
            amount <= 0 ||
            Current <= 0 ||
            Current >= Maximum)
            return false;

        int space = Maximum - Current;
        Current += Mathf.Min(amount, space);

        HealthChanged?.Invoke(Current, Maximum);
        return true;
    }

    // Chỉ pool/respawn owner gọi khi bắt đầu
    // một lượt sống mới; KHÔNG reset tại OnEnable
    // vì mở/tắt UI hoặc component không phải respawn.
    public void ResetForSpawn()
    {
        Current = Maximum;
        HealthChanged?.Invoke(Current, Maximum);
    }

    private void OnDisable()
    {
        Deactivated?.Invoke(this);
    }

    private void OnValidate()
    {
        maximumHealth = Mathf.Max(1, maximumHealth);
    }
}
~~~

### Hợp đồng của `Health`

| Hành động | HP ban đầu | Tham số | HP sau | Event |
| --- | ---: | ---: | ---: | --- |
| `TryTakeDamage(20)` | 100 | 20 | 80 | `HealthChanged(80,100)`. |
| `TryTakeDamage(20)` | 80 | 20 | 60 | `HealthChanged(60,100)`. |
| `TryTakeDamage(9999)` | 60 | 9999 | 0 | `HealthChanged(0,100)` rồi `Died` một lần. |
| `TryTakeDamage(20)` khi đã chết | 0 | 20 | 0 | Không phát gì. |
| `TryTakeDamage(0)` | 80 | 0 | 80 | Không phát gì. |
| `TryHeal(15)` | 80 | 15 | 95 | `HealthChanged(95,100)`. |
| `TryHeal(30)` | 95 | 30 | 100 | `HealthChanged(100,100)`. |
| `ResetForSpawn()` | 0 | — | 100 | Phát event để view refresh. |

**Một điều kiện luật rõ:** `TryHeal` không hồi sinh từ HP=0. Nếu game có revive, tạo API `Revive` với quyền gọi và điều kiện riêng, thay vì tình cờ cho potion hồi sinh.

**Event ordering:** khi sát thương cuối cùng làm HP về 0, `HealthChanged` phát **trước** `Died` để thanh máu có cơ hội hiện 0. Nếu listener `Died` despawn object ngay lập tức, UI vẫn phải xử lý lifecycle và snapshot đúng. Không gắn thay đổi điểm/mana vào `HealthBarPresenter`.

**Đừng sửa `maximumHealth` bằng Inspector trong lúc play rồi giả định `Current` tự được scale.** Nếu thay max HP trong gameplay, tạo API riêng công bố quy tắc giữ % HP/giữ giá trị tuyệt đối và phát event.

## 5. Vì sao HashSet theo một Collider vẫn chưa đủ?

Giả sử nhân vật có **2 collider** chạm bẫy:

~~~text
t0   Body enters             → OnTriggerEnter(Body)
t1   Foot enters             → OnTriggerEnter(Foot)
t2   Stay simulation steps   → vẫn chạm
t3   Body exits              → Foot vẫn nằm trong bẫy
t4   Body re-enters          → vẫn cùng lần chạm liên tục
t5   Foot exits              → Body vẫn nằm trong bẫy
t6   Body exits              → 0 collider đang chạm, phiên kết thúc
t7   Body enters again       → phiên mới, có thể nhận hit tiếp
~~~

Nếu chỉ dùng `HashSet<Collider> hitColliders`, Body và Foot là hai khóa khác nhau nên **gây hai hit**. Nếu xóa khóa của cả player ngay khi **Body** thoát ở t3 thì **Body** vào lại ở t4 sẽ trừ máu lần nữa, dù Foot không hề rời bẫy.

Ta cần:

- `Dictionary<Health, HashSet<Collider>>`: đối tượng nào đang có **những** colliders nào chạm.
- `Dictionary<Collider, Health>`: tra ngược owner khi `OnTriggerExit`, kể cả collider đã bị re-parent.
- Khi tập của một `Health` từ **0 → 1**, thử **một hit**.
- Khi tập trở về **0**, kết thúc phiên và xóa khóa.
- Khi `Health` deactivated/despawn, xóa toàn bộ contacts vì Unity **không bắt buộc gửi `OnTriggerExit`** khi collider bị disable/destroy.

Sơ đồ trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Outside
    Outside --> Inside: Collider đầu tiên vào / hit một lần
    Inside --> Inside: Collider khác vào hoặc rời, vẫn còn >= 1
    Inside --> Outside: Collider cuối cùng ra / clear session
    Inside --> Outside: Despawn/disable/explicit cleanup
    Outside --> Inside: Lượt chạm mới / hit lại được
~~~

## 6. C# mẫu 2 — DamageOncePerContactZone

Tạo `DamageOncePerContactZone.cs` trên GameObject `SpikeZone` có **Collider 3D được bật Is Trigger**. Đặt số damage trong Inspector; chọn `targetRootLayers` để chỉ chạm người chơi/enemy phù hợp. Tham chiếu `ownerHealth` là tùy chọn để tránh hit chính chủ của một attack.

~~~csharp
using System.Collections.Generic;
using UnityEngine;

[RequireComponent(typeof(Collider))]
[DisallowMultipleComponent]
public sealed class DamageOncePerContactZone : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int damage = 20;

    [SerializeField]
    private LayerMask targetRootLayers = ~0;

    [SerializeField]
    private Health ownerHealth;

    private Collider zoneCollider;

    private readonly Dictionary<Health, HashSet<Collider>>
        collidersByTarget =
            new Dictionary<Health, HashSet<Collider>>();

    private readonly Dictionary<Collider, Health>
        targetByCollider =
            new Dictionary<Collider, Health>();

    public int TrackedTargetCount => collidersByTarget.Count;

    private void Awake()
    {
        zoneCollider = GetComponent<Collider>();

        if (!zoneCollider.isTrigger)
        {
            Debug.LogError(
                "Damage zone Collider must be Is Trigger.",
                this);
        }
    }

    private void OnTriggerEnter(Collider other)
    {
        // Unity có thể gửi trigger message ngay cả khi
        // MonoBehaviour disabled: luôn tự kiểm enabled.
        if (!isActiveAndEnabled ||
            zoneCollider == null ||
            !zoneCollider.enabled ||
            !zoneCollider.isTrigger ||
            other == null ||
            !other.enabled)
            return;

        Health target = other.GetComponentInParent<Health>();

        if (target == null ||
            target == ownerHealth ||
            !target.isActiveAndEnabled)
            return;

        // Filter layer của Health ROOT, không phải
        // layer tùy ý trên một child collider.
        int targetLayer = target.gameObject.layer;

        if ((targetRootLayers.value &
             (1 << targetLayer)) == 0)
            return;

        if (targetByCollider.ContainsKey(other))
            return;

        if (!collidersByTarget.TryGetValue(
                target, out HashSet<Collider> touching))
        {
            touching = new HashSet<Collider>();
            collidersByTarget.Add(target, touching);

            // Khi target bị disable/destroy/pool,
            // không chờ OnTriggerExit.
            target.Deactivated += ForgetTarget;
        }

        if (!touching.Add(other))
            return;

        targetByCollider.Add(other, target);

        // CHỈ collider đầu tiên bắt đầu một phiên
        // tiếp xúc mới có quyền thử gây sát thương.
        if (touching.Count == 1)
            target.TryTakeDamage(damage);
    }

    private void OnTriggerExit(Collider other)
    {
        ForgetCollider(other);
    }

    // Pool/collider owner có thể gọi khi CHỈ MỘT
    // child collider bị disable/hủy, vì Unity có
    // thể không phát OnTriggerExit cho tình huống đó.
    public void ForgetCollider(Collider collider)
    {
        if (ReferenceEquals(collider, null) ||
            !targetByCollider.TryGetValue(
                collider, out Health target))
            return;

        targetByCollider.Remove(collider);

        if (!collidersByTarget.TryGetValue(
                target, out HashSet<Collider> touching))
            return;

        touching.Remove(collider);

        if (touching.Count == 0)
            ForgetTarget(target);
    }

    // Gọi tự động qua Health.Deactivated; pool
    // manager cũng có thể gọi tường minh khi despawn.
    public void ForgetTarget(Health target)
    {
        if (ReferenceEquals(target, null) ||
            !collidersByTarget.TryGetValue(
                target, out HashSet<Collider> touching))
            return;

        foreach (Collider collider in touching)
            targetByCollider.Remove(collider);

        collidersByTarget.Remove(target);

        if (target != null)
            target.Deactivated -= ForgetTarget;
    }

    private void OnDisable()
    {
        // Zone bị disable cũng hủy phiên tiếp xúc.
        // Không giữ state từ một lượt pool khác.
        foreach (var entry in collidersByTarget)
        {
            Health target = entry.Key;

            if (target != null)
                target.Deactivated -= ForgetTarget;
        }

        collidersByTarget.Clear();
        targetByCollider.Clear();
    }
}
~~~

### Giải thích các trường hợp khó

**Một nhân vật nhiều hitboxes.** `GetComponentInParent<Health>()` đưa Body và Foot về cùng `Health`. `HashSet<Collider>` giữ cả hai. Collider thứ hai thêm vào tập khi `Count=2`, không gây thêm hit.

**Một collider tạm ra nhưng một collider khác còn trong.** `ForgetCollider` xóa đúng một collider. Nếu `Count>0`, khóa của target còn tồn tại. Chỉ khi `Count=0` mới `ForgetTarget`.

**Đối tượng chết và bị đưa về pool.** `Health.OnDisable` phát `Deactivated`; zone xóa contacts của target, tránh giữ collider cũ cho lần spawn mới. `DamageOncePerContactZone.OnDisable` cũng clear toàn bộ state của riêng zone.

**Collider con bị tắt nhưng Health root vẫn active.** Unity có thể **không gửi exit**. Khi tắt riêng Body/Foot collider, hệ owner phải **gọi `ForgetCollider(collider)` trên những zone đang theo dõi** hoặc dùng component relay/contact registry do dự án kiểm soát. Mã này cung cấp hàm dọn, **không tự phát hiện mọi thay đổi collider trong scene**. Không thể tuyên bố hoàn toàn chống stale contacts nếu bỏ qua đường cleanup này.

**Damage bị từ chối vì target bất tử/HP=0.** Zone vẫn ghi nhận phiên tiếp xúc. Khi target trở nên nhận damage được trong cùng overlap, nó **không tự đánh lại**. Đây là quy tắc “một *lần thử hit* cho một phiên contact”; nếu design yêu cầu đánh ngay khi invincibility hết dù còn đứng trong bẫy, phải thiết kế **cooldown/timer** riêng.

**Vùng attack gồm hai DamageZone con.** Mỗi zone có dictionary riêng, vì vậy **có thể gây hai hit** nếu cả hai va vào một Health. Đó là giới hạn cố ý: để gộp toàn attack, dùng `AttackInstanceId`/shared hit registry ở owner (mục 11).

**Đa luồng:** physics callbacks/MonoBehaviour/gameplay thuộc main-thread lifecycle theo ví dụ này. Nếu có Jobs/Burst/Physics callbacks đặc biệt, không truy cập dictionary/UnityEngine Objects từ nhiều threads mà không có quyền sở hữu rõ ràng.

## 7. C# mẫu 3 — HealthBarPresenter cập nhật theo sự kiện

Tạo một `Canvas > Slider` trong uGUI, thêm một `TextMeshProUGUI` cho số HP. Gắn script sau trên `HealthHUD`.

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthBarPresenter : MonoBehaviour
{
    [SerializeField]
    private Health target;

    [SerializeField]
    private Slider healthSlider;

    [SerializeField]
    private TMP_Text healthText;

    private void OnEnable()
    {
        Attach();
        RefreshFromModel();
    }

    private void OnDisable()
    {
        Detach();
    }

    // Dùng khi đổi player target, respawn hoặc
    // tái sử dụng widget trong UI pool.
    public void Bind(Health nextTarget)
    {
        if (target == nextTarget)
        {
            if (isActiveAndEnabled)
                RefreshFromModel();

            return;
        }

        if (isActiveAndEnabled)
            Detach();

        target = nextTarget;

        if (isActiveAndEnabled)
        {
            Attach();
            RefreshFromModel();
        }
    }

    private void Attach()
    {
        if (target == null)
            return;

        target.HealthChanged += OnHealthChanged;
        target.Deactivated += OnTargetDeactivated;
    }

    private void Detach()
    {
        if (target == null)
            return;

        target.HealthChanged -= OnHealthChanged;
        target.Deactivated -= OnTargetDeactivated;
    }

    private void OnHealthChanged(int current, int maximum)
    {
        Show(current, maximum);
    }

    private void OnTargetDeactivated(Health disabledTarget)
    {
        // Không cho HUD pool hiển thị nhầm HP
        // của đối tượng đã despawn.
        Bind(null);
    }

    private void RefreshFromModel()
    {
        if (target == null)
        {
            Show(0, 1, showUnknown: true);
            return;
        }

        Show(target.Current, target.Maximum);
    }

    private void Show(
        int current,
        int maximum,
        bool showUnknown = false)
    {
        if (healthSlider != null)
        {
            healthSlider.minValue = 0f;
            healthSlider.maxValue = Mathf.Max(1, maximum);
            healthSlider.wholeNumbers = true;

            // Không phát onValueChanged ngược vào
            // gameplay từ thao tác render HUD.
            healthSlider.SetValueWithoutNotify(current);
        }

        if (healthText != null)
        {
            healthText.text = showUnknown
                ? "-- / --"
                : $"{current} / {maximum}";
        }
    }
}
~~~

### Vì sao vừa subscribe vừa đọc snapshot?

Một tình huống phổ biến:

~~~text
t0  Player.Health.Awake            → Current = 100
t1  Player nhận hit                → Current = 80, event đã phát
t2  HealthHUD được SetActive(true) → đăng ký listener quá muộn
~~~

Nếu HUD **chỉ chờ `HealthChanged`**, nó không biết HP hiện tại là 80. `OnEnable` vì vậy phải **Attach() rồi RefreshFromModel()**. Nếu event đến trước lúc panel bật, snapshot vẫn giúp HUD đúng.

**Ngược lại**, nếu chỉ đọc HP trong `Start`, các hit sau đó không thay đổi bar. Dùng **cả snapshot ban đầu và sự kiện thay đổi** mới giải quyết đủ hai thời điểm.

### Vì sao SetValueWithoutNotify?

`Slider.value` có thể phát `onValueChanged` khi thay đổi. Thanh HP ở đây là **view chỉ đọc**, nên `SetValueWithoutNotify` tránh phát ngược một sự kiện input UI không cần thiết. Không gắn `Slider.onValueChanged → Health.TryTakeDamage`.

**Không cần `Update()` trong presenter.** Câu interpolated string `$"{current} / {maximum}"` chỉ tạo/format khi HP đổi hoặc khi view bind, không phải liên tục mỗi khung hình.

**Lưu ý pooling:** `Bind(null)` xóa bar/text, hủy liên kết target cũ. Nếu game có HUD chung dùng cho nhiều player/spectator, chỉ bind đến Health của player đang quan sát; đừng cache `FindObjectOfType<Health>()` trên mỗi frame.

Nguồn: [uGUI Slider.SetValueWithoutNotify](https://docs.unity.cn/Packages/com.unity.ugui@2.6/api/UnityEngine.UI.Slider.html).

## 8. Dựng scene thực hành từng bước

1. Tạo scene `SCN_ContactLab`, một nền có collider và ánh sáng tùy nhu cầu.
2. Tạo `Player` root, gắn `Rigidbody`, đặt `Use Gravity` phù hợp và cấu hình collision detection theo tốc độ.
3. Gắn `Health` lên `Player` root, `maximumHealth=100`.
4. Tạo hai child collider `BodyCollider` (CapsuleCollider) và `FootCollider` (BoxCollider), có hình chồng một phần lên cơ thể.
5. Đặt root `Player` vào layer `Player`; kiểm layer collision matrix cho Player và Hazard.
6. Tạo `SpikeZone` có BoxCollider 3D, **Is Trigger=true**, gắn `DamageOncePerContactZone`, `damage=20`.
7. Chọn `targetRootLayers` chỉ chứa layer `Player`; nếu SpikeZone không thuộc player, `ownerHealth` để trống.
8. Tạo Canvas dùng uGUI Slider (không dùng UI Toolkit Slider) và TextMeshPro text.
9. Gắn `HealthBarPresenter`, drag `Player.Health` vào `target`, drag Slider/TMP đúng trường.
10. Chạy Play Mode, đưa player bước vào và đứng trên bẫy qua nhiều bước physics.
11. Cho Body ra nhưng Foot còn ở trong; HP **không đổi**.
12. Rời bằng **cả Body và Foot**, bước vào lại; HP giảm thêm **20**.
13. Test bật/tắt panel HUD khi player còn 60–80 HP: hiển thị ngay snapshot đúng.
14. Test despawn/respawn player bằng pool, gọi `ResetForSpawn` trên lượt spawn mới rồi bind HUD đúng.
15. Chạy Development Player trên nền tảng đích để kiểm chi phí physics callbacks, UI rebuild và các khác biệt trong Editor.

### Bảng thiết lập kiểm nhanh

| Thành phần | Điều kiện cần |
| --- | --- |
| `SpikeZone.BoxCollider` | `isTrigger = true`, `enabled = true`. |
| `Player` hoặc `SpikeZone` | Ít nhất một phía thuộc `Rigidbody` 3D theo quy tắc trigger. |
| `Player.Health` | Nằm ở parent của Body/Foot colliders; component enabled. |
| `targetRootLayers` | Có đúng layer của **Health root**. |
| `HealthBarPresenter` | `target`, `healthSlider` và `healthText` được gán. |
| Layer Collision Matrix | Hai layer tương tác theo cấu hình Physics thực. |
| Code 2D/3D | Cả hai phía đều dùng 3D APIs cho ví dụ này. |
| Pool owner | Có đường dọn contacts khi disable collider hoặc despawn. |

Để di chuyển một Rigidbody tương tác vật lý, tránh teleport `transform.position` vô tội vạ trong mỗi `Update`; ưu tiên API di chuyển theo physics hoặc controller thiết kế riêng, rồi kiểm lại behavior của trigger trên thiết bị.

## 9. Dòng thời gian: 100 HP → 80 → 60

Giả định để tính tay:

- `maximumHealth=100`.
- Một `SpikeZone` gây `damage=20`.
- Player có 2 collider tham gia contact: `Body` và `Foot`.
- Không có heal, invulnerability hay damage source khác trong cửa sổ tính.
- `HealthChanged` được view bắt; thanh máu không có tween trì hoãn.
- Khi bẫy xử lý damage ở lúc Player bắt đầu phiên contact, mỗi contact đầy đủ chỉ gây **một** hit.

| Mốc | Trạng thái liên hệ | HP dự kiến | Event UI |
| --- | --- | ---: | --- |
| Spawn | Chưa chạm zone. | 100 | HUD hiển thị 100/100. |
| Body vào lần 1 | Tập contact 0→1. | **80** | `HealthChanged(80,100)` một lần. |
| Foot vào | Tập 1→2. | **80** | Không event. |
| 10 physics steps ở trong | Vẫn ≥1 collider. | **80** | Không event. |
| Body ra, Foot ở trong | Tập 2→1. | **80** | Không event. |
| Body trở lại | Tập 1→2. | **80** | Không event. |
| Body và Foot đều ra | Tập →0, reset session. | **80** | Không event. |
| Body vào lần 2 | Phiên mới 0→1. | **60** | `HealthChanged(60,100)` một lần. |
| Nhặt potion hồi 15 | `TryHeal(15)`. | **75** | `HealthChanged(75,100)`. |
| Nhận hit 1000 từ nguồn hợp lệ | HP clamp về 0. | **0** | `HealthChanged(0,100)` rồi `Died`. |

Tổng số lần **bẫy này** gây damage trong hai phiên: **2**; không phải 2 × số collider và không phải 10 × số physics steps.

Nếu actor được đưa về pool sau chết, contact zone phải xóa state cũ; sau lần `ResetForSpawn` hợp lệ, vào lại sẽ tạo phiên mới theo quy tắc.

## 10. Bốn chính sách sát thương dễ bị nhầm

| Chính sách | Luật | Điểm kích hoạt | Ví dụ |
| --- | --- | --- | --- |
| **Once per contact** | Một lần khi một target từ outside → inside của nguồn đó. | `OnTriggerEnter` + tập colliders. | Gai chạm lần đầu trong một overlap. |
| **Attack once per attack instance** | Một target chỉ bị một hit từ **một lần vung kiếm**. | Attack ID/generation + shared hit registry. | Hai hitboxes của thanh kiếm. |
| **Invulnerability frames (i-frames)** | Target từ chối hit trong một khoảng thời gian sau damage. | Trong `Health` hoặc CombatRules, có timer. | Nhân vật nhấp nháy sau bị trúng đòn. |
| **Damage over time** | Gây sát thương định kỳ khi còn trong vùng. | Tick scheduler/cooldown. | Độc, lửa, dung nham. |

**Một lần tiếp xúc ≠ i-frames.** Nếu nhân vật đi ra và vào lại ngay, bẫy có thể đánh lại theo luật bài dù chưa qua nửa giây. Muốn hạn chế sát thương chung trong 0,5 giây, thêm i-frame guard **ở model/combat layer**, không chỉ biến `damage=0` trong zone.

**Một lần tiếp xúc ≠ một lần swing.** Một cú kiếm có thể dùng nhiều `DamageZone` đồng thời. Khi cần một hit cho cả swing, tạo `AttackInstanceId` (hoặc generation number) dùng chung giữa các hitboxes và hit registry. Khi animator phát swing tiếp theo, cấp ID mới và reset các target được phép đánh. Không dùng `GameObject.GetInstanceID()` thay attack generation khi object pooling.

### Khi nên dùng OnCollisionEnter?

Với tai nạn va đập vật lý, `OnCollisionEnter(Collision collision)` phù hợp để xem `collision.relativeVelocity` và điều kiện sát thương dựa trên tốc độ. Nhưng vẫn cần **tập các collider/nguồn** nếu nhân vật có nhiều shape/va chạm lặp. Đừng giả định `OnCollisionEnter` tự giải quyết toàn bộ chuyện nhiều collider hoặc re-contact sau physics solver.

Nếu dùng `OnCollisionStay` để tạo **damage over time**, hãy triển khai tick theo thời gian/tick server có chủ đích, không gọi `TryTakeDamage(20)` mỗi callback.

## 11. 2D và các trường hợp prefab phức tạp

Để áp dụng cho game platformer 2D, **đổi toàn bộ chuỗi vật lý**:

| 3D trong bài | 2D tương ứng |
| --- | --- |
| `Collider` | `Collider2D` |
| `Rigidbody` | `Rigidbody2D` |
| `OnTriggerEnter(Collider other)` | `OnTriggerEnter2D(Collider2D other)` |
| `OnTriggerExit(Collider other)` | `OnTriggerExit2D(Collider2D other)` |
| `Physics` | `Physics2D` |
| `HashSet<Collider>` | `HashSet<Collider2D>` |

Mô hình `Dictionary<Health, HashSet<Collider2D>>` và sự kiện UI **giữ nguyên ý tưởng**, nhưng **không** chỉ đổi chữ ký callback rồi để `Collider` 3D trong prefab. Các phiên bản 2D yêu cầu Rigidbody2D tương ứng; đồng thời phải kiểm Layer Collision Matrix ở Physics2D, không lấy settings 3D làm chuẩn.

Nguồn: [OnTriggerEnter2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerEnter2D.html), [OnTriggerExit2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerExit2D.html).

### Child collider không đi theo một Health chung

Nếu prefab có mount, shield, summon hoặc vehicle:

- **Vehicle collider** và **rider collider** có thể thuộc **hai Health khác nhau**; không tự gộp.
- **Shield** có thể có `ShieldHealth` nhận hit trước HP; đưa luật hấp thụ vào combat resolver.
- **One-way platform/ground sensor** chỉ dùng cho ground-check, có thể loại khỏi damage layers để giảm callbacks.
- **Projectile pooled** phải xóa hit registry ở **lượt bắn mới**, không chỉ khi GameObject được enable.
- **CompositeCollider2D** cần test thực tế số callback/shape khi collider được rebuild.

**Không tự suy một hitbox tương đương một actor**; luật target identity nên được mô hình hóa rõ, nhất là multiplayer.

## 12. Pooling, disable và vòng đời contact

Unity 6 ghi rõ việc **deactivate hoặc destroy Collider đang ở bên trong trigger volume không phát `OnTriggerExit`**. Vì thế nếu chỉ dựa vào Exit để xóa state, pool sẽ gây lỗi khó tái hiện.

### Quy tắc owner cần tuân thủ

1. Pool owner dừng attack/di chuyển trước khi deactive object.
2. Nếu **cả GameObject/Health bị disable**, `Health.Deactivated` cho zone đã đăng ký dọn contact.
3. Nếu **chỉ một child Collider** bị disable mà Health vẫn active, gọi `ForgetCollider` ở các zone đang tracking hoặc có component quản lý subscription để thông báo.
4. Nếu **DamageZone** được đưa về pool, `OnDisable` hủy toàn bộ maps và unsubscribe.
5. Khi respawn, owner gọi `Health.ResetForSpawn()` và cập nhật HUD `Bind(newHealth)`; không reset máu trong mỗi lần `OnEnable` một cách vô điều kiện.
6. Nếu vị trí đã đổi/teleport vào bên trong vùng, test đường nhận enter events của physics setup; có thể cần một overlap query hoặc sync transforms theo quy trình có chủ đích, không giả định một event sẽ luôn xảy ra tại mọi dạng teleport.
7. Không “clear contacts rồi gọi lại damage” giữa lúc nhân vật vẫn trong bẫy chỉ vì đổi scene/UI.

### Giới hạn của code học tập

Mã `DamageOncePerContactZone` không tự phát hiện tất cả child colliders bị disable **riêng lẻ** hoặc bị reparent mà không có Exit. Nó cung cấp API cleanup để **owner tích hợp**; người làm bài phải tạo/test đường đó nếu prefab có hành vi này. Với nhiều zone và nhiều pooled actors, sản phẩm lớn có thể dùng một **contact registry**/relay component để bảo đảm mọi zone được báo cleanup và tránh duyệt toàn scene.

Như vậy “chống trùng” ở đây là **hợp đồng có điều kiện lifecycle**, không phải hứa không bao giờ có một callback trùng bất chấp cách object bị thao tác.

## 13. Lỗi khi thanh HP và gameplay không nhất quán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| HP giảm 2 lần lúc chạm | Chỉ dùng HashSet theo từng Collider. | Group theo `Health`, đánh khi count 0→1. |
| HP giảm mỗi physics step | Gọi damage trong `OnTriggerStay`. | Chuyển sang enter/session, hoặc DoT đúng thiết kế. |
| Nhân vật đi ra một phần rồi vào bị hit lại | Xóa target ngay khi một collider thoát. | Chỉ xóa khi **tất cả** collider đã thoát. |
| Không có callback | Không có Rigidbody phù hợp; `Is Trigger` false; Physics Layer Matrix chặn. | Xem setup 3D/2D và callback. |
| UI luôn 100/100 | Presenter chỉ init, không subscribe; reference sai. | `OnEnable` subscribe + refresh snapshot. |
| UI đúng một lúc rồi sai sau respawn | Bar còn bind Health cũ hoặc pool không reset. | `Bind` và `ResetForSpawn` theo owner. |
| HP đổi trong gameplay nhưng UI slider update gây event ngược | `Slider.onValueChanged` bị dùng như lệnh game. | `SetValueWithoutNotify`; view chỉ đọc. |
| Target disabled nhưng zone vẫn nhớ hit | Không nhận Exit khi collider deactivated. | `Deactivated`/`ForgetCollider`/pool cleanup. |
| Trigger script disabled vẫn làm damage | Trigger callback vẫn được gửi đến disabled MonoBehaviours. | Guard `isActiveAndEnabled`. |
| Sát thương xuyên hết HP âm | Trừ trực tiếp không clamp. | `TryTakeDamage` giới hạn applied damage. |
| Bẫy đánh cả owner | Layer/filter/`ownerHealth` cấu hình sai. | Kiểm target identity và friendly-fire policy. |
| Bị đánh nhiều lần từ một đòn kiếm | Hai DamageZone có registry riêng. | Shared attack hit registry/generation. |
| UI có spike GC khi nhận hàng trăm hit | Mỗi change format/layout nhiều widgets, logging liên tục. | Batch UI theo event/budget, profile Player. |
| Bản client thấy 0 HP còn server vẫn 60 | Client tự đổi Health không có authority. | Server-authoritative damage và state replication. |

## 14. Hiệu năng và quyền quyết định gameplay

### 14.1. Event-driven không có nghĩa “miễn phí”

- `OnTriggerStay` có thể phát nhiều callbacks trong khi chạm; bỏ việc xử lý damage mỗi lần sẽ giảm tính toán sai, nhưng **physics vẫn tính overlap**.
- `Dictionary`/`HashSet` có lookup trung bình gần \(O(1)\), nhưng lần đầu một target chạm zone có thể **cấp phát HashSet**, và số cặp target–zone cần được giới hạn.
- `GetComponentInParent<Health>()` trên mỗi lần Enter có chi phí; nếu game có rất nhiều hitboxes, cân nhắc **DamageReceiver relay/cache** tại child colliders (vẫn giữ đúng owner).
- UI cập nhật chỉ khi HP đổi giúp tránh format/rebuild vô ích; tuy nhiên nếu HP đổi rất nhiều lần, event vẫn có thể tạo **text/layout rebuild và GC**.
- Tránh `Debug.Log` trong từng contact hoặc `Update()` khi profile; Development Build, Deep Profiling và log có thể làm méo số liệu.
- Nếu NPC/hazard có hàng nghìn colliders, đo CPU Physics, GC.Alloc và Canvas/UI trong **Player** trên máy đích trước khi tối ưu.

### 14.2. Khi cần animate thanh máu

Event cập nhật **giá trị mục tiêu**; một tween UI có thể diễn ra qua nhiều frames để làm mượt, nhưng **chỉ tween còn hoạt động mới cần tick**. Tách hai giá trị:

~~~text
Health.Current = 60         ← nguồn sự thật gameplay
UI target value = 60        ← nhận từ HealthChanged
UI displayed value = 72    ← giá trị tween đang đi về 60
~~~

Không lấy `UI displayed value` để tính chết/hồi sinh. Khi target đổi/destroy, tween cần stop/cancel và reset view. Với accessibility, đừng chỉ báo mất HP bằng màu; thêm số HP, contrast và tùy chọn giảm chuyển động.

### 14.3. Multiplayer/Netcode

Nếu game dùng NGO hoặc server-authoritative physics:

- **Server** quyết định hit và `TryTakeDamage`; client không gửi “tôi đã trúng và mất 20 HP” làm bằng chứng.
- Mô hình Health trên server là nguồn sự thật; replicate HP/current/max hoặc snapshot phù hợp cho client.
- Client `HealthBarPresenter` subscribe **sự kiện dữ liệu đã nhận** từ network model; có thể làm mượt prediction nhưng phải reconcile.
- Tránh chạy cả logic gây damage trên client lẫn server rồi **trừ hai lần**.
- Dedupe cho một attack ngoài mạng có thể dùng **attackId, server tick, attacker/target IDs** theo authority; chỉ dùng Collider reference trong một process **không phải khóa mạng bền**.

## 15. Ma trận kiểm thử 20 tình huống

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **D01** | Player 100 HP, một collider vào zone damage=20. | HP thành 80; `HealthChanged` một lần. |
| **D02** | Collider đứng trong 10 physics steps. | HP vẫn 80, không thêm event. |
| **D03** | Body và Foot cùng chạm zone. | HP chỉ giảm 20, không giảm 40. |
| **D04** | Body thoát, Foot còn trong, Body vào lại. | Vẫn cùng contact; HP không đổi. |
| **D05** | Cả Body/Foot rời rồi vào lại. | Phiên mới gây một hit nữa: 80→60. |
| **D06** | Hai DamageZone độc lập cùng chạm. | Mỗi zone một hit; quy tắc theo nguồn rõ. |
| **D07** | Damage amount=0 hoặc âm qua public API. | `TryTakeDamage` từ chối, không event. |
| **D08** | Hit 1000 khi còn 60 HP. | HP clamp về 0; `Died` một lần. |
| **D09** | Hit tiếp sau khi HP=0. | Không phát thêm `Died` hay `HealthChanged`. |
| **D10** | Heal 15 từ HP=60. | HP=75, bar 75/100, event một lần. |
| **D11** | HUD bật sau hit, bỏ lỡ event cũ. | Snapshot refresh đúng ngay `OnEnable`. |
| **D12** | HUD disable/enable 20 lần. | Không cộng dồn event listeners. |
| **D13** | HUD pool bind Player A→B. | View hiển thị HP của B; không nhận event A. |
| **D14** | Player chết và bị disable trong trigger. | Zone cleanup dù không có OnTriggerExit. |
| **D15** | Chỉ một child collider bị tắt trong trigger. | Owner thông báo `ForgetCollider`; no stale state. |
| **D16** | Zone disable/enable hoặc pool reuse. | Registry sạch và không gây hit bất thường. |
| **D17** | Bỏ Rigidbody hoặc Is Trigger. | QA phát hiện cấu hình sai; không báo logic đã PASS. |
| **D18** | Copy 3D code vào scene Physics2D. | Chuyển đúng Collider2D/Rigidbody2D/callback, test lại. |
| **D19** | Attacker có hai hitboxes cùng một swing. | Nếu thiết kế once per attack: có shared registry, không hit đôi. |
| **D20** | Player build trên máy mục tiêu, stress nhiều enemies. | Đo physics/CPU/GC/UI; không log spam, không tự suy từ Editor. |

**Không được đánh PASS chỉ vì đọc code.** Play Mode physics thật, prefab setup, pool lifecycle và Player device performance là những bằng chứng khác nhau. Những ca chưa có đủ môi trường phải ghi `NOT RUN` hoặc `BLOCKED`.

## 16. Bài thực hành — Bẫy gai và thanh máu

### 16.1. Dữ kiện

Scene `SCN_ContactLab`:

- Nhân vật có `Health.Maximum=100`, `Current=100` lúc spawn.
- Root chứa `Rigidbody` 3D và **hai collider** (`Body`, `Foot`).
- Một `SpikeZone` có `BoxCollider.isTrigger=true`, damage **20 HP**.
- Không có i-frames, DoT, regen hoặc nguồn damage khác khi đo bẫy.
- UI có Slider uGUI và TextMeshPro; cập nhật theo `HealthChanged`.
- Đường đi: Body vào → Foot vào → đứng 10 physics steps → Body ra nhưng Foot còn → Body vào lại → cả hai ra → Body vào lại.
- Sau phiên thứ hai, potion hồi **15 HP**, cuối cùng một nguồn hit hợp lệ gây **1000 damage**.
- Một HUD được bật **sau** khi đã nhận hit đầu; một lượt sau actor được deactive và respawn qua pool.
- Target frame budget minh họa **60 FPS**, tương ứng \(1000/60\approx16{,}67\) ms/frame; **chưa có benchmark thực tế**.

### 16.2. Yêu cầu triển khai

1. Dựng đúng hierarchy và kiểm Layer Collision Matrix, Rigidbody, Is Trigger.
2. Gắn `Health.cs` và kiểm 100/100 ngay đầu run.
3. Gắn `DamageOncePerContactZone.cs`, đi đường như dữ kiện và ghi HP sau từng mốc.
4. Gắn `HealthBarPresenter.cs`; tắt HUD lúc đầu, bật sau hit đầu và kiểm snapshot 80/100.
5. Xác nhận 10 physics steps vẫn chỉ có **một hit**, không dựa vào `frameCount`.
6. Khi Body ra nhưng Foot còn, kiểm `TrackedTargetCount` vẫn là 1; Body vào lại không trừ máu.
7. Cho cả Body/Foot ra, kiểm `TrackedTargetCount` về 0, rồi vào lại.
8. Dùng `TryHeal(15)` rồi `TryTakeDamage(1000)`; kiểm event order và `Died`.
9. Đưa player về pool khi ở trong trigger; test cleanup. Tắt riêng Foot collider và mô tả đường gọi `ForgetCollider`.
10. Rebind HUD vào một Health khác, sau đó unbind; không để event từ owner cũ sửa UI.
11. Bật Profiler trong Player Build, quan sát Physics, Scripts, GC.Alloc và Canvas Rebuild khi hàng chục target vào zone.
12. Hoàn thành D01–D20 với PASS/FAIL/NOT RUN và Unity version, device/OS, ảnh hierarchy, Profiler trace.

### 16.3. Tự đối chiếu

- Lượt chạm đầu: **100→80 HP** dù Body+Foot cùng vào.
- Đứng trong 10 physics steps: **vẫn 80 HP**.
- Body ra/vào lại khi Foot vẫn ở trong: **vẫn 80 HP**.
- Chỉ khi **tất cả collider đã rời**, mới kết thúc phiên.
- Lượt vào mới: **80→60 HP**.
- Potion +15: **60→75 HP**.
- Hit 1000: **75→0 HP**, `Died` một lần, không có HP âm.
- HUD bật muộn vẫn thấy **80/100** ngay lập tức nhờ snapshot; sau đó tự đổi 60/100, 75/100, 0/100 khi model phát event.
- Khi player despawn, registry contact không được giữ qua pool; child collider riêng cần cleanup từ owner.
- Không thể kết luận P95/GC hay hiệu năng build thật chỉ từ ngưỡng lý thuyết 16,67 ms.

## 17. Checklist triển khai và tài liệu chính thức

- [ ] Một `Health` duy nhất quản lý HP của mỗi gameplay actor.
- [ ] `TryTakeDamage` chặn amount không hợp lệ, HP=0 và trạng thái disabled.
- [ ] HP clamp về 0; sự kiện chỉ phát khi thay đổi hoặc reset chủ đích.
- [ ] DamageZone dùng trigger đúng loại 3D/2D và có Rigidbody phù hợp.
- [ ] Khóa hit theo **Health + phiên overlap**, không chỉ theo từng Collider.
- [ ] Chỉ thử damage khi tập collider target chuyển từ 0 sang 1.
- [ ] Khi một collider ra mà collider khác còn, không xóa phiên.
- [ ] Có cleanup khi Health/Zone disabled, collider con bị tắt/hủy hoặc pool reuse.
- [ ] Không dùng `OnTriggerStay` để gây hit lặp ngoài ý muốn.
- [ ] Phân biệt once-per-contact với cooldown/i-frames/DoT/once-per-attack.
- [ ] HUD unsubscribe khi disabled, rebind đúng owner và refresh snapshot.
- [ ] Không tính HP bằng Slider hoặc đọc/format lại mỗi frame không cần thiết.
- [ ] Có kiểm tra UI 0 HP, full HP, heal, chết và respawn.
- [ ] Layer, friendly fire, ownerHealth và child colliders được cấu hình rõ.
- [ ] Với multiplayer, server quyết sát thương và replicate state đúng.
- [ ] Có Play Mode/device tests và Profile Physics/CPU/GC/UI trên Player.
- [ ] Không khẳng định code đã compile/build nếu chưa chạy.
- [ ] Các giới hạn lifecycle của `OnTriggerExit` được ghi trong tài liệu/pool contract.

### Tài liệu Unity chính thức

1. [MonoBehaviour.OnTriggerEnter — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerEnter.html): điều kiện kích hoạt và thời điểm callback.
2. [MonoBehaviour.OnTriggerExit — Unity 6](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerExit.html): khi nào rời trigger; **không có Exit khi disable/destroy collider đang ở trong**.
3. [Collider.isTrigger](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Collider-isTrigger.html): trigger không tạo va chạm đẩy vật lý như non-trigger.
4. [MonoBehaviour.OnCollisionEnter](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnCollisionEnter.html): contact/impact và yêu cầu Rigidbody.
5. [MonoBehaviour.OnCollisionStay](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnCollisionStay.html): callback lặp khi duy trì contact.
6. [MonoBehaviour.OnTriggerEnter2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerEnter2D.html): quy tắc Collider2D/Rigidbody2D.
7. [MonoBehaviour.OnTriggerExit2D](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnTriggerExit2D.html): kết thúc trigger 2D.
8. [MonoBehaviour.OnDisable](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/MonoBehaviour.OnDisable.html): dọn event và pooling lifecycle.
9. [uGUI Slider API 2.6](https://docs.unity.cn/Packages/com.unity.ugui@2.6/api/UnityEngine.UI.Slider.html): `SetValueWithoutNotify` tránh gửi callback UI ngược.
10. [Unity Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/Physics/GC và UI performance.

**Kết luận:** Một lượt chạm liên tục phải được mô hình hóa bằng **contact state có identity rõ**, không suy từ số callback vật lý. `Health` giữ dữ liệu và phát event; `HealthBarPresenter` vừa subscribe vừa đọc snapshot hiện tại. Chỉ khi các collider **thực sự rời hết hoặc được dọn bởi lifecycle**, một lần chạm mới mới có thể gây sát thương. Thiết kế này tránh trừ máu lặp, tránh thanh HP stale và phù hợp mở rộng sang pooling, nhiều hitboxes và Netcode với chính sách rõ ràng.

> **Phạm vi:** ví dụ hướng đến Unity 6, Physics 3D, uGUI Slider và TextMeshPro. Các script chưa được biên dịch, chạy Play Mode hoặc kiểm thử Player trong bước tạo tài liệu; việc disable riêng collider con cần tích hợp cleanup như đã nêu. Ma trận/test và số liệu HP là **dữ kiện giả định của bài thực hành**, không phải bằng chứng benchmark. Content QA chuyên môn thuộc STEP 6.
