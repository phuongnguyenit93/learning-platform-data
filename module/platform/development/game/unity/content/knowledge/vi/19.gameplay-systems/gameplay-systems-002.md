# Xây dựng hệ thống máu, sát thương và tương tác

> **Chương:** Hệ thống gameplay  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tách **trạng thái máu (Health)**, **nguồn gây sát thương**, **phản hồi hình ảnh/âm thanh**, **xử lý chết** và **hành động tương tác** thành những trách nhiệm rõ ràng.
2. Viết component máu có giới hạn `0..MaxHealth`, từ chối lượng sát thương không hợp lệ, hồi máu có giới hạn, khoảng miễn sát thương và sự kiện chết **chỉ một lần**.
3. Truyền ngữ cảnh một đòn đánh (mức sát thương, nguồn, vị trí trúng đòn), kiểm tra collider/layer và tránh đánh trúng chính mình hoặc tính một mục tiêu nhiều lần.
4. Cập nhật thanh máu/UI bằng **event** thay vì quét mọi frame; xử lý vòng đời đăng ký/hủy đăng ký.
5. Thiết kế `IInteractable` để Player nhặt vật phẩm hồi máu hoặc kích hoạt đối tượng khác qua một bộ dò tương tác chung.
6. Kiểm thử đường đi sát thương–chết–hồi máu–tương tác, nhận biết các lỗi khi pooling, pause, multiplayer và build lên thiết bị đích.

## 1. Vì sao không nên cho mọi việc vào một PlayerController?

Trong một nguyên mẫu, có thể viết: khi kiếm chạm kẻ địch thì trừ `enemyHP`, phát tiếng trúng đòn, cập nhật Slider, cộng điểm, hủy Enemy và mở cửa. Mã chạy được với một loại Enemy nhưng khó tái sử dụng cho quái khác, thùng có thể phá, bẫy hoặc vật phẩm hồi máu.

**Nguồn gây sát thương không nên sở hữu trạng thái máu của mục tiêu.** Nó chỉ gửi yêu cầu sát thương. Mục tiêu quyết định có chấp nhận không; UI, âm thanh, animation và nhiệm vụ phản ứng với **kết quả**.

```mermaid
flowchart LR
    A[Kiếm / đạn / bẫy] -->|DamageInfo| H[Health / IDamageable]
    H -->|HealthChanged| U[Thanh máu UI]
    H -->|Damaged| V[Âm thanh / VFX]
    H -->|Died| D[AI dừng / điểm / despawn]
    I[Input] -->|Interact request| P[PlayerInteractor]
    P -->|IInteractable| K[Thuốc / cửa / NPC]
    K -->|Heal| H
```

| Thành phần | Trách nhiệm chính | Tránh phụ thuộc trực tiếp vào |
| --- | --- | --- |
| `Health` | HP hiện tại/tối đa, xác thực sát thương/hồi máu, chết, sự kiện. | Input, UI, cách tấn công, scene quản lý nhiệm vụ. |
| `DamageInfo` | Ngữ cảnh một lần đánh: lượng sát thương, nguồn, điểm chạm. | Animator, vật lý hoặc công thức AI của cả trò chơi. |
| `MeleeAreaDamage` | Tìm collider trong vùng đòn và yêu cầu nhận sát thương. | Biến HP riêng hay Slider của từng Enemy. |
| `HealthHud` / feedback | Hiển thị HP, phát hiệu ứng, animation phản ứng. | Sửa trực tiếp trạng thái máu. |
| `PlayerInteractor` | Tìm đối tượng người chơi đang ngắm, chuyển ý định tương tác. | Từng loại item/cửa/NPC cụ thể. |
| `IInteractable` implementer | Quyết định điều kiện và kết quả của tương tác. | Phím bàn phím cố định hoặc phương thức đọc input. |

Đây là mô hình **GameObject gồm nhiều component**: prefab Player có Health, input và bộ tương tác; prefab Enemy có Health, AI và xử lý chết; Potion chỉ cần collider cùng component hồi máu.

## 2. Định nghĩa quy tắc trước khi viết mã

Ví dụ xuyên suốt bài sử dụng một trò chơi hành động 3D đơn giản:

| Quy tắc | Giá trị giả định |
| --- | --- |
| Máu tối đa của Player/Enemy mẫu | **100 HP** |
| Một nhát kiếm | **20 HP** sát thương cơ bản |
| Thời gian miễn nhận đòn kế tiếp | **0,25 giây** theo `Time.time` |
| Một vật phẩm hồi máu | **25 HP**, tối đa đến MaxHealth |
| Khi HP về 0 | Chết một lần; không nhận thêm damage hoặc Heal thông thường |
| Nhấn tương tác | **E** trong bridge Legacy minh họa; backend khác gọi cùng API |

Các giá trị chỉ phục vụ học tập. Game thực tế còn phải chọn quy tắc giáp, chí mạng, đánh đồng đội, hồi sinh, bất tử, lưu game và quyền quyết định HP khi chơi mạng.

**Invariant phải được bảo vệ:**

- `MaxHealth >= 1` và `0 <= CurrentHealth <= MaxHealth`.
- Damage bằng 0 hoặc âm bị từ chối; không tự biến damage âm thành hồi máu.
- Heal không vượt MaxHealth và không tự hồi sinh người đã chết.
- Từ HP dương giảm về 0 chỉ phát sự kiện chết **một lần**.
- Một đòn kiếm trúng hai collider của **cùng một Enemy** không tự nhân damage đôi.
- UI chỉ phản ánh Health và luôn hủy event subscription khi bị disable.

## 3. Hợp đồng truyền sát thương: DamageInfo và IDamageable

Tạo **`DamageInfo.cs`**. Ví dụ dùng HP nguyên để dễ quan sát và kiểm thử; nếu thiết kế cần HP phần lẻ, nhóm phải thống nhất kiểu số và cách làm tròn:

```csharp
using UnityEngine;

public readonly struct DamageInfo
{
    public int Amount { get; }
    public GameObject Source { get; }
    public Vector3 HitPoint { get; }

    public DamageInfo(int amount, GameObject source, Vector3 hitPoint)
    {
        Amount = amount;
        Source = source;
        HitPoint = hitPoint;
    }
}
```

Tạo **`IDamageable.cs`**:

```csharp
public interface IDamageable
{
    // true nếu mục tiêu chấp nhận lần gây sát thương.
    bool TryTakeDamage(DamageInfo damage);
}
```

`DamageInfo.Source` lưu nguồn để quy điểm hạ gục, xác định phe/đội hoặc tạo knockback khi mở rộng. `HitPoint` dùng cho VFX phản ứng trúng đòn. Nguồn tấn công không bắt buộc biết kiểu `Health` cụ thể nếu các mục tiêu đều tuân theo hợp đồng `IDamageable`.

**Vì sao trả `bool`?** Đòn có thể bị từ chối vì mục tiêu đã chết, đang miễn thương hoặc damage không hợp lệ. Nguồn đánh có thể sử dụng kết quả để phân biệt âm thanh trúng và hụt; trong ví dụ melee phía dưới, ta ưu tiên tập trung vào việc **gửi** damage.

## 4. Health: nguồn sự thật về máu

Tạo **`Health.cs`**. Các script bên ngoài chỉ được **đọc** `CurrentHealth`; mọi thay đổi phải qua API của Health:

```csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class Health : MonoBehaviour, IDamageable
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField, Min(0f)] private float invulnerableSeconds = 0.25f;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth { get; private set; }
    public bool IsDead => CurrentHealth <= 0;

    public event Action<int, int> HealthChanged; // current, max
    public event Action<DamageInfo, int> Damaged; // hit, damage thực nhận
    public event Action<DamageInfo> Died;

    private float nextAllowedDamageAt;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
        nextAllowedDamageAt = 0f;
    }

    private void OnValidate()
    {
        maxHealth = Mathf.Max(1, maxHealth);
        invulnerableSeconds = Mathf.Max(0f, invulnerableSeconds);
    }

    public bool TryTakeDamage(DamageInfo damage)
    {
        if (IsDead || damage.Amount <= 0 ||
            Time.time < nextAllowedDamageAt)
            return false;

        int before = CurrentHealth;
        CurrentHealth = Mathf.Max(0, before - damage.Amount);

        // Thiết lập cooldown trước khi gọi event bên ngoài.
        nextAllowedDamageAt = Time.time + invulnerableSeconds;
        bool diedThisHit = CurrentHealth == 0;

        HealthChanged?.Invoke(CurrentHealth, MaxHealth);
        Damaged?.Invoke(damage, before - CurrentHealth);
        if (diedThisHit)
            Died?.Invoke(damage);

        return true;
    }

    // Trả về lượng HP thực tế đã hồi, không phải amount yêu cầu.
    public int Heal(int amount)
    {
        if (IsDead || amount <= 0) return 0;

        int restored = Mathf.Min(amount, MaxHealth - CurrentHealth);
        if (restored <= 0) return 0;

        CurrentHealth += restored;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);
        return restored;
    }
}
```

### Các quyết định quan trọng

1. **Giới hạn HP:** nếu đang có 15 HP và trúng damage 20, máu còn **0**, còn `Damaged` báo **15 sát thương thực nhận**. Không để HP âm.
2. **Khoảng miễn sát thương:** sau một hit, `Time.time` phải đạt hạn kế tiếp mới chấp nhận hit mới. Đây là quy tắc i-frames của **người nhận**, khác thời gian chờ giữa hai đòn đánh của vũ khí.
3. **Chết một lần:** khi HP về 0, các đòn sau bị từ chối và `Died` không phát lại. `Heal` thông thường không làm nhân vật hồi sinh.
4. **Không hủy object trong Health:** xử lý animation chết, phần thưởng, nhiệm vụ hoặc trả về object pool cần do component phù hợp thực hiện.
5. **Event tách khỏi hiển thị:** `HealthChanged` dùng cho UI, `Damaged` cho VFX/SFX, `Died` cho logic kết thúc vòng đời.

**Tác động của pause:** `Time.time` chịu quy luật thời gian gameplay; khi `Time.timeScale = 0`, thời hạn miễn thương trong mẫu cũng không tiến bình thường. Nếu thiết kế cần sát thương trong pause hoặc đồng bộ mạng, chọn nguồn thời gian có thẩm quyền và chính sách riêng.

**Pooling:** `Awake` chỉ chạy khi instance mới được tạo; `SetActive(true)` không tự đặt HP lại 100. Với pooled Enemy, phải thiết kế `ResetForSpawn` rõ ràng để reset HP, cooldown, AI và phản hồi; không mặc định `OnEnable` là một lần sinh nhân vật mới.

## 5. Hitbox kiếm: tìm mục tiêu, không trực tiếp sửa máu

Ví dụ dùng **Physics 3D**: tại đúng frame kiếm chém, gọi một lần `ApplyHit()`. Component quét hình cầu ở trước nhân vật, bỏ qua chủ thể đánh và **gộp các collider thuộc cùng một Health**.

Tạo **`MeleeAreaDamage.cs`** trên GameObject được **Animator/Animation Event** gọi tới; gán `owner` là root Player/Enemy. `hitLayers` chỉ chứa layer đối tượng có thể trúng đòn.

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class MeleeAreaDamage : MonoBehaviour
{
    [SerializeField] private GameObject owner;
    [SerializeField, Min(1)] private int damageAmount = 20;
    [SerializeField, Min(0f)] private float forwardOffset = 1f;
    [SerializeField, Min(0.01f)] private float radius = 0.8f;
    [SerializeField] private LayerMask hitLayers;

    private readonly Collider[] results = new Collider[24];
    private readonly HashSet<Health> touched = new HashSet<Health>();

    private void Awake()
    {
        if (owner == null) owner = transform.root.gameObject;
    }

    // Gọi một lần tại mốc va chạm của một nhát kiếm.
    public void ApplyHit()
    {
        Vector3 center = transform.position +
            transform.forward * forwardOffset;

        int count = Physics.OverlapSphereNonAlloc(
            center, radius, results, hitLayers,
            QueryTriggerInteraction.Ignore);

        touched.Clear();
        for (int i = 0; i < count; i++)
        {
            Collider col = results[i];
            if (col == null) continue;

            Health health = col.GetComponentInParent<Health>();
            if (health == null || health.gameObject == owner)
                continue;

            if (!touched.Add(health))
                continue; // Một Health, tối đa một hit trong lần quét.

            var hit = new DamageInfo(
                damageAmount, owner, col.ClosestPoint(center));
            health.TryTakeDamage(hit);
        }

        if (count == results.Length)
            Debug.LogWarning("Hit buffer đầy: có thể bỏ sót collider.", this);
    }

    private void OnDrawGizmosSelected()
    {
        Gizmos.color = Color.red;
        Vector3 center = transform.position +
            transform.forward * forwardOffset;
        Gizmos.DrawWireSphere(center, radius);
    }
}
```

### Gắn vào animation

1. Player có Animator và `MeleeAreaDamage` trên đúng GameObject **nhận Animation Event**, hoặc có script chuyển tiếp lời gọi từ Animator tới vũ khí con.
2. Trong clip Attack, tạo **một Animation Event** tại frame lưỡi kiếm đi qua vùng trúng đích, gọi phương thức public `ApplyHit`.
3. Enemy có `Health` ở root và một hoặc nhiều Collider 3D ở chính nó hoặc con. Chọn layer Enemy trong `hitLayers`; bảo đảm `owner` tham chiếu chính xác root người tấn công.
4. Ở Play Mode, đánh một lần: Enemy bị trừ **20 HP** nếu trúng và hợp lệ, dù có hai collider nằm trong vùng quét. Người đánh không tự gây thương tích nếu owner và hierarchy được gán đúng.

**Chống hit trùng có hai tầng khác nhau:** `HashSet<Health>` chống trùng nhiều collider trong **một lần quét**, còn `invulnerableSeconds` của Health ngăn nhiều hit sát nhau **giữa các lần quét**. Một Animation Event bị đặt hai lần có thể tạo hai lần gửi damage; không dùng `Update()` để gọi `ApplyHit` mỗi frame.

**Giới hạn:** bộ đệm 24 collider có thể thiếu kết quả khi bị lấp đầy. Với game đòi hỏi phát hiện đủ mục tiêu, mở rộng buffer hoặc chọn API/chiến lược thu thập phù hợp. Mẫu cũng chưa lọc phe, giáp, critical hit, mục tiêu bất tử theo trạng thái khác hoặc đòn đánh có knockback. Các luật này cần được định nghĩa trước khi gửi `DamageInfo` hoặc trong pipeline nhận damage. Với game **2D**, thay Physics 3D bằng `Physics2D` cùng `Collider2D` và giữ lại hợp đồng Health/DamageInfo.

## 6. UI và chết: phản ứng với event

Tạo **`HealthHud.cs`**. Nó sử dụng `UnityEngine.UI.Slider` của hệ **uGUI**; dự án dùng UI Toolkit có thể thay presenter khác nhưng Health không đổi.

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthHud : MonoBehaviour
{
    [SerializeField] private Health observedHealth;
    [SerializeField] private Slider healthSlider;

    private void OnEnable()
    {
        if (observedHealth != null)
            observedHealth.HealthChanged += OnHealthChanged;

        Refresh();
    }

    private void Start()
    {
        // Đồng bộ sau giai đoạn khởi tạo Awake của scene.
        Refresh();
    }

    private void OnDisable()
    {
        if (observedHealth != null)
            observedHealth.HealthChanged -= OnHealthChanged;
    }

    private void OnHealthChanged(int current, int max)
    {
        if (healthSlider == null) return;
        healthSlider.maxValue = max;
        healthSlider.value = current;
    }

    private void Refresh()
    {
        if (observedHealth != null)
            OnHealthChanged(
                observedHealth.CurrentHealth,
                observedHealth.MaxHealth);
    }
}
```

Gắn lên Canvas/HUD, gán Health của Player và Slider trong Inspector. Khi HP đổi, Slider cập nhật qua `HealthChanged`. Khi HUD tắt/bật lại, `OnEnable` đăng ký và `Refresh` giá trị mới; `OnDisable` hủy đăng ký.

Với Enemy, một script riêng có thể lắng nghe **`Died`** để tắt AI, phát animation chết và hủy đối tượng. Ví dụ **`DespawnOnDeath.cs`**:

```csharp
using UnityEngine;

public sealed class DespawnOnDeath : MonoBehaviour
{
    [SerializeField] private Health health;
    [SerializeField, Min(0f)] private float delay = 1.5f;

    private void Awake()
    {
        if (health == null) health = GetComponent<Health>();
    }

    private void OnEnable()
    {
        if (health != null) health.Died += HandleDeath;
    }

    private void OnDisable()
    {
        if (health != null) health.Died -= HandleDeath;
    }

    private void HandleDeath(DamageInfo hit)
    {
        // Có thể yêu cầu animation, tắt collider/AI trước khi despawn.
        Destroy(gameObject, delay);
    }
}
```

`Destroy(gameObject, delay)` là cách xử lý demo; khi dùng pooling, thay bằng cơ chế **trả về pool sau khi hiệu ứng chết kết thúc** và reset Health/Animator/AI khi spawn. Các hệ thưởng điểm hoặc nhiệm vụ có thể nghe `Died`, nhưng phải có **một nguồn sở hữu việc ghi điểm** để tránh cộng điểm hai lần khi nhiều subscriber cùng xử lý.

## 7. Tương tác: một ý định, nhiều đối tượng

Hệ **tương tác** không nhất thiết đồng nghĩa với va chạm sát thương. Khi người chơi nhìn vào Potion và nhấn nút, hành động đó có thể thành công nếu Player đang thiếu HP; khi nhìn vào Door, cần kiểm tra chìa khóa; với NPC, có thể mở hội thoại. Bộ đọc input **không cần biết từng loại đối tượng**.

Tạo **`IInteractable.cs`**:

```csharp
using UnityEngine;

public interface IInteractable
{
    bool CanInteract(GameObject actor);
    void Interact(GameObject actor);
}
```

`CanInteract` là phép kiểm tra **không nên tạo hiệu ứng phụ**: chỉ trả lời actor hiện có đủ điều kiện hay không. `Interact` thực hiện tác động khi yêu cầu được chấp nhận. Nếu sau này tương tác tốn vật phẩm hoặc có animation dài, việc tiêu thụ tài nguyên và trạng thái đang tương tác cần được kiểm soát ở component implementer hoặc gameplay service.

### Không để ray tương tác xuyên tường

Ví dụ 3D dùng một tia từ camera tới collider gần nhất. **LayerMask của ray phải gồm cả Interactables và vật cản chặn tia** như Walls/Obstacles. Nếu mask chỉ có Interactables, ray bỏ qua Wall và có thể nhặt Potion ở sau tường.

| Yếu tố | Quy tắc demo |
| --- | --- |
| Nguồn ray | Camera của Player, hướng `transform.forward`. |
| Phạm vi | **3 đơn vị world** từ camera. |
| `rayLayers` | **Interactables + Obstacles**, không chỉ vật phẩm. |
| Trigger | Cho phép ray nhận Collider của Potion có `Is Trigger = true`. |
| Chọn đối tượng | Chỉ xét **collider đầu tiên** trên đường ray; Wall không implement interface nên chặn tương tác. |
| Đối tượng nhiều collider | Tìm implementer trên GameObject chứa collider hoặc parent, không dựa vào tên collider. |

## 8. Mã C#: PlayerInteractor và bridge đọc input

Tạo **`PlayerInteractor.cs`** trên **root Player**. Gán Camera trực tiếp hoặc sử dụng `Camera.main` khi camera đã có tag MainCamera; chọn đúng các layer `Interactables + Obstacles` ở Inspector.

```csharp
using UnityEngine;

public sealed class PlayerInteractor : MonoBehaviour
{
    [SerializeField] private Camera viewCamera;
    [SerializeField, Min(0.1f)] private float maxDistance = 3f;
    [SerializeField] private LayerMask rayLayers;

    private void Awake()
    {
        if (viewCamera == null)
            viewCamera = Camera.main;
    }

    public bool TryInteract()
    {
        if (viewCamera == null) return false;

        Ray ray = new Ray(
            viewCamera.transform.position,
            viewCamera.transform.forward);

        if (!Physics.Raycast(
            ray, out RaycastHit hit, maxDistance,
            rayLayers, QueryTriggerInteraction.Collide))
            return false;

        // Không phụ thuộc GetComponentInParent<T>() với T là interface,
        // vì ràng buộc generic có thể khác giữa phiên bản Unity.
        MonoBehaviour[] components =
            hit.collider.GetComponentsInParent<MonoBehaviour>();

        foreach (MonoBehaviour behaviour in components)
        {
            if (behaviour is IInteractable target &&
                behaviour.isActiveAndEnabled &&
                target.CanInteract(gameObject))
            {
                target.Interact(gameObject);
                return true;
            }
        }

        return false;
    }
}
```

Vì `TryInteract` không trực tiếp đọc phím, có thể gọi nó từ legacy input, Input System mới, một nút UI hay một cơ chế tự động được gameplay cho phép. Ví dụ **`LegacyInteractInput.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(PlayerInteractor))]
public sealed class LegacyInteractInput : MonoBehaviour
{
    private PlayerInteractor interactor;

    private void Awake()
    {
        interactor = GetComponent<PlayerInteractor>();
    }

    private void Update()
    {
        if (Input.GetKeyDown(KeyCode.E))
            interactor.TryInteract();
    }
}
```

Script bridge này chỉ hoạt động khi **Active Input Handling = Input Manager (Old) hoặc Both** và sử dụng `UnityEngine.Input`. Với **New Input System**, gắn action kiểu **Button** tên `Interact` (E, nút gamepad hoặc touch), đăng ký callback `performed` rồi gọi `interactor.TryInteract()` một lần. Không đồng thời để hai bridge xử lý **cùng một lần nhấn** và tiêu thụ Potion hai lần.

**Vòng đời:** với Input System callback, cần subscribe trong `OnEnable` và unsubscribe trong `OnDisable`, đồng thời thống nhất ai bật/tắt action map. Không để UI đang mở menu nhưng gameplay vẫn tự động nhận mọi phím Interact.

**Hiệu năng:** `GetComponentsInParent<MonoBehaviour>()` tạo mảng khi tương tác; trong demo chỉ chạy lúc nhấn, thường chấp nhận được. Với dự án có hàng nghìn lần kiểm tra mỗi frame, có thể dùng cache/registry những object tương tác được, nhưng phải quản lý vòng đời khi prefab bị hủy hoặc spawn lại. Đừng tối ưu bằng một cache toàn cục chứa reference đã chết.

## 9. Mã C#: vật phẩm hồi máu sử dụng cùng giao diện

Tạo **`HealingPickup.cs`**, gắn vào Potion có Collider 3D và **layer Interactables**. Có thể bật `Is Trigger` để vật phẩm không tạo vật cản rắn; `PlayerInteractor` đã dùng `QueryTriggerInteraction.Collide`.

```csharp
using UnityEngine;

public sealed class HealingPickup : MonoBehaviour, IInteractable
{
    [SerializeField, Min(1)] private int healAmount = 25;

    public bool CanInteract(GameObject actor)
    {
        Health health = actor.GetComponent<Health>();
        return health != null &&
            !health.IsDead &&
            health.CurrentHealth < health.MaxHealth;
    }

    public void Interact(GameObject actor)
    {
        if (!CanInteract(actor)) return;

        Health health = actor.GetComponent<Health>();
        int actuallyHealed = health.Heal(healAmount);

        if (actuallyHealed > 0)
            Destroy(gameObject);
    }
}
```

Ví dụ Player đang có **80/100 HP**, dùng Potion +25 sẽ **hồi 20 HP thực tế**, đạt 100/100, Potion bị tiêu thụ. Khi đã đủ HP, `CanInteract` trả `false`, Potion vẫn còn. Khi đã chết, Heal thông thường không hồi sinh; nếu game có revive, hãy thêm luồng phục sinh riêng thay vì dùng `Heal` như một lối tắt.

**Mở rộng không sửa PlayerInteractor:** script `DoorInteractable` có thể implement `CanInteract` theo inventory và `Interact` để yêu cầu cửa mở; `NpcTalkInteractable` có thể kiểm tra quest rồi phát hội thoại. Trong cả hai trường hợp, input bridge và logic chọn collider vẫn giống nhau.

**Một lưu ý về kiểu tương tác:** đoạn code lấy `actor.GetComponent<Health>()` giả định `PlayerInteractor` gắn **cùng root GameObject với Health**. Nếu nhóm đặt Health ở child hoặc kiến trúc multiplayer tách chủ thể điều khiển khỏi nhân vật, truyền đúng root actor hoặc thiết kế một `InteractionContext` chứa ID/ngữ cảnh tương tác thay vì âm thầm lấy sai object.

## 10. Quy tắc về damage, state và vòng đời khi mở rộng

| Tình huống | Nguy cơ | Hướng thiết kế |
| --- | --- | --- |
| Đồng đội lọt vào hitbox | Friendly fire ngoài ý muốn. | Kiểm tra Team/Faction trước khi gửi damage. |
| Có giáp, khiên, kháng nguyên tố | Mỗi vũ khí tự sửa HP theo một công thức khác. | Pipeline rõ: validate → tính damage → shield/armor → Health → events. |
| Enemy có nhiều collider | Một đòn gây damage theo số collider. | Gộp về một Health trong cùng đòn. |
| Nhiều vũ khí đánh gần nhau | I-frames chung chặn hit mà combat muốn tính. | Quy tắc miễn thương theo đòn hoặc theo nguồn, nếu gameplay cần. |
| Multiplayer | Client tự thông báo lượng damage/heal không đáng tin. | Server/host có thẩm quyền xác thực hit, HP và item consumption. |
| Save/load | Chỉ save MaxHealth, quên HP hiện tại. | Lưu trạng thái máu và các trạng thái liên quan bằng save-data riêng. |
| Object pooling | Tái dùng Enemy với HP 0, event vẫn đăng ký hoặc AI chưa reset. | Reset HP, i-frames, animation/AI và subscriptions khi respawn. |
| Pause | `Time.time` ngừng tiến, cooldown thay đổi theo time scale. | Quy ước thống nhất clock gameplay và trạng thái nhận input. |
| HUD bị bật/tắt | Slider vẫn hiện dữ liệu cũ hoặc nhận event nhiều lần. | Đăng ký/hủy đúng vòng đời, refresh lại giá trị khi hiện. |

**Không nhân đôi nguồn sự thật:** `PlayerController` không nên có biến `health` riêng trong khi `Health.CurrentHealth` mang giá trị khác. UI, logic chết, AI, điểm thưởng và lưu game phải dựa trên component/state có thẩm quyền hoặc các sự kiện được phát từ nó.

## 11. Kiểm thử Health theo số liệu cụ thể

Với **MaxHealth = 100**, damage **20**, i-frames **0,25 giây** và Potion **25 HP**, một chuỗi thử nhất quán có kết quả:

| Bước theo thứ tự thời gian | HP kỳ vọng | Lý do |
| --- | ---: | --- |
| Spawn Player | **100** | `Awake` khởi tạo CurrentHealth = MaxHealth. |
| Nhận một hit 20 | **80** | Damage hợp lệ. |
| Nhận tiếp hit khác **ngay lập tức** | **80** | Chưa hết 0,25 giây miễn thương. |
| Sau **hơn 0,25 giây** nhận hit 20 | **60** | Hit mới được chấp nhận. |
| Nhặt Potion +25 | **85** | Hồi 25 và chưa chạm giới hạn. |
| Sau khi hết i-frames, nhận hit 100 | **0** | Sát thương chí tử, HP được clamp về 0. |
| Nhận damage hoặc Heal thông thường khi đã chết | **0** | `IsDead` từ chối; `Died` không phát lại. |

### Play Mode test cho component Health

Trong **Unity Test Framework – Play Mode** test assembly có tham chiếu tới code gameplay, tạo file **`HealthPlayModeTests.cs`**:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class HealthPlayModeTests
{
    [UnityTest]
    public IEnumerator DamageCooldownAndHealingRespectLimits()
    {
        var go = new GameObject("HealthTest");
        var health = go.AddComponent<Health>(); // Awake: mặc định 100 HP

        Assert.AreEqual(100, health.CurrentHealth);

        Assert.IsTrue(health.TryTakeDamage(
            new DamageInfo(20, null, Vector3.zero)));
        Assert.AreEqual(80, health.CurrentHealth);

        Assert.IsFalse(health.TryTakeDamage(
            new DamageInfo(20, null, Vector3.zero)));
        Assert.AreEqual(80, health.CurrentHealth);

        // Lớn hơn i-frames mặc định 0,25 giây.
        yield return new WaitForSeconds(0.35f);

        Assert.IsTrue(health.TryTakeDamage(
            new DamageInfo(20, null, Vector3.zero)));
        Assert.AreEqual(60, health.CurrentHealth);

        Assert.AreEqual(40, health.Heal(999));
        Assert.AreEqual(100, health.CurrentHealth);

        Object.Destroy(go);
    }

    [UnityTest]
    public IEnumerator DeathEventIsEmittedOnlyOnce()
    {
        var go = new GameObject("DeathTest");
        var health = go.AddComponent<Health>();
        int deathCount = 0;
        health.Died += _ => deathCount++;

        Assert.IsTrue(health.TryTakeDamage(
            new DamageInfo(999, null, Vector3.zero)));
        Assert.IsTrue(health.IsDead);
        Assert.AreEqual(0, health.CurrentHealth);

        Assert.IsFalse(health.TryTakeDamage(
            new DamageInfo(1, null, Vector3.zero)));
        Assert.AreEqual(0, health.Heal(50));
        Assert.AreEqual(1, deathCount);

        Object.Destroy(go);
        yield return null;
    }
}
```

Test dùng `Time.time` và `WaitForSeconds`, nên phù hợp **Play Mode với `Time.timeScale = 1`**. `AddComponent<Health>()` dùng giá trị field mặc định 100/0,25 của đoạn code này; nếu dự án sửa mặc định hoặc tải prefab tùy chỉnh, test nên có fixture thiết lập giá trị rõ ràng. Đừng xem các unit/integration test Health là bằng chứng rằng **Collider, Animator, Input, UI và build** đều hoạt động.

**Kiểm thử ranh giới thêm:** damage 0/âm, Heal 0/âm, Heal khi full, damage bằng HP, damage lớn hơn HP, mất máu và hồi máu giữa hai lần hiển thị HUD, đồng thời xác nhận số lần `HealthChanged`, `Damaged`, `Died` đúng với quy tắc.

## 12. Thực hành tổng hợp: đánh Enemy và nhặt Potion

**Tình huống:** dựng scene 3D có Player, Enemy và Potion. Player dùng kiếm để gây damage cho Enemy; sau khi chính Player bị thương, nhìn vào Potion và nhấn E để hồi HP. Mục tiêu là kết nối **Health → nguồn damage → UI → tương tác** bằng những component có thể tái sử dụng.

### Phần A — Dựng đối tượng và gán layer

1. Tạo các layer **Player**, **Enemy**, **Interactables**, **Obstacles**; gán đúng cho GameObject và Collider **3D**.
2. Tạo Player có `Health` với MaxHealth 100, camera phù hợp và `PlayerInteractor`. Dùng `LegacyInteractInput` **chỉ** khi Active Input Handling hỗ trợ Input Manager (Old/Both); với New-only, viết bridge InputAction gọi `TryInteract()`.
3. Tạo Enemy có `Health` trên root, một hoặc nhiều collider ở root/child và `DespawnOnDeath`; đặt Enemy ở layer Enemy, tách khỏi hierarchy của Player.
4. Gắn `MeleeAreaDamage` trên GameObject nhận Animation Event của clip Attack; chọn `owner` là Player root, `hitLayers` gồm Enemy, cấu hình bán kính/offset để vùng đòn có thể chạm Enemy.
5. Tạo Canvas có Slider và `HealthHud`, gán Health của Player. Để quan sát Enemy HP, có thể dùng HUD riêng trỏ tới Enemy hoặc tạm đặt callback ghi log trên Health Enemy.
6. Tạo Potion có Collider 3D, `HealingPickup` và layer Interactables. Cho mask ray trong `PlayerInteractor` gồm **Interactables và Obstacles**; bật trigger-query như trong code.

### Phần B — Chạy thử các chức năng

1. Đưa Enemy vào vùng kiếm. Tạo Animation Event gọi `ApplyHit` một lần hoặc gọi method từ một thao tác debug phù hợp. Kiểm tra Enemy giảm **20 HP** khi trúng và không bị trừ gấp đôi nếu có hai collider con.
2. Để thử Player nhận sát thương, gọi `TryTakeDamage(new DamageInfo(20, source, hitPoint))` qua một component nguồn thử nghiệm hợp lệ; không gán thẳng CurrentHealth từ Inspector. Gây hit tiếp ngay sau đó, rồi sau hơn 0,25 giây.
3. Khi Player thiếu máu, hướng camera vào Potion trong 3 đơn vị, nhấn E để tương tác. Kiểm tra Health tăng đúng lượng giới hạn và Slider phản ánh HP hiện tại.
4. Cho Player đủ máu rồi nhấn E với Potion còn tồn tại ở một lượt thử khác; đảm bảo Potion **không bị tiêu thụ**.
5. Đặt Wall giữa camera và Potion; mask ray có Obstacles nên không được tương tác xuyên Wall.
6. Gây một đòn chí tử lên Enemy và quan sát `Died` chỉ phát một lần; `DespawnOnDeath` hủy GameObject sau độ trễ mẫu. Thử thêm damage trước khi bị hủy: Health không chấp nhận.
7. Tắt rồi bật HUD; đảm bảo Slider đồng bộ lại giá trị. Nếu có Profiler/bản build đích, theo dõi CPU Physics, GC và FPS ở lượt thử nhiều Enemy.

### Bảng đối chiếu

| Ca thử độc lập | Kết quả cần đạt |
| --- | --- |
| Nhát kiếm 20 trúng **hai collider** của cùng Enemy | **Một** lần trừ 20 HP trong một lần `ApplyHit`. |
| Player vừa nhận hit 20, bị đánh tiếp trong 0,25 giây | Hit thứ hai bị từ chối; HP không đổi. |
| Player 80/100, tương tác Potion +25 | Player lên **100/100**; thực hồi 20, Potion bị tiêu thụ. |
| Player đủ HP nhìn Potion và nhấn E | `CanInteract = false`, Potion còn tồn tại. |
| Có Wall ngay trước Potion | Ray trúng Wall trước, không tương tác qua tường. |
| Enemy từ HP dương bị đòn chí tử | HP về **0**, `Died` chỉ một lần; hệ chết tự quyết định despawn. |
| HUD bị disable rồi enable | Thanh máu đồng bộ `CurrentHealth`, không nhận callback trùng. |

**Lưu ý:** các ca thử có thể yêu cầu **đặt lại scene** hoặc tạo instance mới; không cộng dồn các ca độc lập rồi kỳ vọng HP/Potion/Enemy giữ trạng thái ban đầu. Mẫu `DespawnOnDeath` không tự reset Health để tái sử dụng qua pool.

### Câu hỏi tự kiểm tra

1. Vì sao truyền `DamageInfo` có nguồn và vị trí hit thay vì chỉ truyền một số damage?
2. Tại sao Slider không được trực tiếp sửa `CurrentHealth`?
3. Khi nào `Died` phát, và vì sao không phát liên tục khi HP đã bằng 0?
4. Một đòn damage 20 trúng hai collider của Enemy có nguy cơ trừ 40 như thế nào?
5. `Health.invulnerableSeconds` khác cooldown tấn công của kiếm ra sao?
6. Vì sao ray có mask **chỉ gồm Interactables** có thể xuyên tường?
7. Vì sao Potion phải kiểm tra `CanInteract` trước khi tiêu thụ?
8. Nếu đổi E sang gamepad, thành phần nào thay, thành phần nào giữ?
9. Vì sao Enemy từ pool cần reset Health/AI và event thay vì chỉ gọi `SetActive(true)`?
10. Vì sao Play Mode test của Health thành công chưa chứng minh combat và tương tác hoạt động trong bản build?

**Gợi ý:** (1) Attribution, VFX, knockback, combat log. (2) Health là nguồn sự thật và bảo vệ invariant. (3) Lần đầu HP giảm từ dương về 0. (4) Một mục tiêu có nhiều collider nên phải gộp theo Health trong cùng lần quét. (5) Một cái ngăn nhận damage, một cái giới hạn phát đòn. (6) Ray không thấy Wall bị lọc bỏ. (7) Tránh tiêu thụ item khi Player đầy HP/chết. (8) Input bridge đổi; interactor/item không đổi. (9) `Awake` không tự chạy lại. (10) Còn Collider, layer, animation, input backend, UI, scene và thiết bị.

## 13. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân | Cách kiểm tra/sửa |
| --- | --- | --- |
| Một đòn gây damage nhiều lần | Collider con trùng, Animation Event đặt nhiều lần. | Gộp theo Health trong một lần quét; xem số mốc event. |
| HP âm hoặc vượt MaxHealth | Cho các script sửa trực tiếp, thiếu clamp. | Chỉ thay HP qua Health API; bổ sung test biên. |
| Enemy chết nhưng AI vẫn đuổi theo | Không có hệ xử lý `Died` để tắt AI. | Component chết hủy/tắt motor, collider và Animator theo thiết kế. |
| HUD hiển thị giá trị cũ | Đăng ký event muộn, không Refresh sau khi bật. | Đồng bộ giá trị khi OnEnable/Start; hủy subscription. |
| Không nhận damage liên tiếp | `invulnerableSeconds` vẫn đang chặn. | Kiểm tra i-frames, timeScale và ý đồ combat. |
| Enemy respawn từ pool nhưng HP 0 | Chỉ Awake khởi tạo, object được bật lại. | ResetForSpawn có hợp đồng rõ, reset event/AI đúng vòng đời. |
| Nhấn E không tương tác | Backend Legacy chưa bật, rayLayers/camera/collider sai hoặc HP full. | Xem Active Input Handling, camera ray, `CanInteract`. |
| Nhặt Potion qua Wall | Ray mask thiếu Obstacles. | Mask có cả Interactables và vật cản chặn đường. |
| Đòn 3D không chạm Collider2D | Trộn `Physics` và `Physics2D`. | Dùng đúng hệ collider/rigidbody tương ứng. |
| Hitbox bỏ sót kẻ địch khi quá đông | Buffer NonAlloc đầy. | Kiểm tra capacity, tăng buffer hoặc đổi cách quét. |
| Multiplayer phát điểm/HP sai | Client tự xác nhận damage và item consumption. | Server/host có thẩm quyền và sự kiện có nguồn rõ. |

## Kết luận

Hệ thống **máu – sát thương – tương tác** bền vững trong Unity cần **Health làm nguồn trạng thái**, nguồn đòn gửi **DamageInfo**, các hệ UI/âm thanh/animation/nhiệm vụ phản ứng qua **event**, và một bộ tương tác gọi các đối tượng thực thi `IInteractable`. `Health` bảo vệ giới hạn HP, miễn sát thương và chết một lần; `MeleeAreaDamage` xác định hit hợp lệ; `PlayerInteractor` và `HealingPickup` minh họa cách thêm hành vi mà không nhồi code vào PlayerController. Khi kiểm soát collider, layer, input backend, vòng đời prefab và quyền sở hữu dữ liệu, gameplay sẽ dễ kiểm thử, mở rộng và đo hiệu năng trên thiết bị đích.


