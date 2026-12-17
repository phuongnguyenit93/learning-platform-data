# Kết nối gameplay với UI, âm thanh và phản hồi hình ảnh

Trong Unity, khi người chơi nhận 20 sát thương, trò chơi thường phải **trừ máu**, cập nhật thanh HP, phát tiếng va chạm, tạo hạt lửa và có thể kích hoạt animation trúng đòn. Những việc này liên quan nhau nhưng **không cùng trách nhiệm**: HP là trạng thái gameplay, còn giao diện, âm thanh và hiệu ứng là các cách **thể hiện** trạng thái đó.

Nếu một script `PlayerController` trực tiếp sửa `Slider.value`, gọi `AudioSource.PlayOneShot`, tìm `ParticleSystem` và tự quyết định Game Over, mỗi lần đổi HUD hoặc prefab hiệu ứng đều buộc sửa logic gameplay. Bài thuộc chương **Hệ thống gameplay** của module **GAME_UNITY**, hướng dẫn kết nối các component C#/`MonoBehaviour` một cách tường minh, dễ tái sử dụng giữa scene/prefab và có thể kiểm thử trên thiết bị đích.

**Kết quả học tập:**

- Phân biệt **nguồn sự thật gameplay** (*authoritative state*) với **phản hồi trình bày** (*presentation feedback*).
- Dùng sự kiện C# để các thành phần UI, âm thanh, VFX và Animator phản ứng độc lập.
- Cập nhật UI theo trạng thái thực, kể cả khi UI mở muộn hoặc vừa được bật lại.
- Quản lý `OnEnable`/`OnDisable`, thay mục tiêu đang theo dõi, vòng đời scene và prefab.
- Thiết lập ví dụ thực hành: **Health → thanh HP + âm thanh + hiệu ứng hạt + animation**.
- Tránh phát phản hồi trùng, bỏ lỡ sự kiện, phát âm thanh quá dày hoặc tạo rác bộ nhớ không cần thiết.

## 1. Tách dữ liệu gameplay khỏi phần trình bày

Một sự kiện nhận sát thương có thể có luồng:

```mermaid
flowchart LR
    I["Đòn đánh / bẫy / AI"] -->|"ApplyDamage(20)"| H["HealthState"]
    H -->|"Changed(current, max)"| U["HealthHudView"]
    H -->|"Damaged(amount)"| A["HealthAudioFeedback"]
    H -->|"Damaged(amount)"| V["HealthVisualFeedback"]
    H -->|"Died"| V
    H -->|"Died"| A
    U --> S["Slider / Canvas"]
    A --> O["AudioSource"]
    V --> P["ParticleSystem / Animator"]
```

`HealthState` giữ HP hiện tại và luật trừ/hồi máu. Các hệ trình bày **đọc hoặc lắng nghe** nó nhưng không trực tiếp thay đổi HP. Khi một người chơi không có UI, ví dụ enemy hoặc mô phỏng trên server, luật máu vẫn hoạt động.

| Loại dữ liệu/thao tác | Nơi sở hữu nên chọn | Vì sao? |
| --- | --- | --- |
| HP, đạn, tiền, điểm, điều kiện nhiệm vụ | Component hoặc service gameplay | Phải đúng ngay cả khi không có Canvas/audio/VFX. |
| Phần trăm trên thanh HP, số đạn hiển thị | View UI | Chỉ chuyển trạng thái gameplay thành hình ảnh. |
| Tiếng trúng đòn, tiếng chết | Audio feedback/service | Có thể thay clip, âm lượng, vị trí âm mà không sửa phép tính sát thương. |
| Hạt, flash, camera shake, hit animation | Visual feedback/coordinator | Có thể bật/tắt, thay prefab, giảm chất lượng theo thiết bị. |
| Lưu savegame, chuyển scene | Hệ quản lý tiến trình/scene | Là **tác dụng gameplay**, không nên kích hoạt chỉ vì một hiệu ứng chạy xong. |

Một quy tắc quan trọng: **thanh HP bằng 0 không phải nguyên nhân khiến nhân vật chết**. Chính `HealthState` quyết định đã chết; thanh HP chỉ thể hiện kết quả. Tương tự, việc particle không phát vì máy yếu không được làm thay đổi sát thương.

## 2. Chọn kiểu giao tiếp: gọi trực tiếp, event hay service?

Không phải mọi component đều cần event. Cân nhắc theo **số nơi phản ứng** và **phạm vi thay đổi**:

| Cơ chế | Phù hợp | Đổi lại cần kiểm soát |
| --- | --- | --- |
| Gọi trực tiếp `health.ApplyDamage(amount)` | Đòn đánh biết rõ đối tượng nhận sát thương. | Kiểm tra đối tượng/null và quyền gây sát thương. |
| C# `event Action<...>` | Nhiều phản hồi độc lập khi một trạng thái thay đổi. | Subscribe, unsubscribe, vòng đời và dữ liệu sự kiện. |
| `UnityEvent` | Designer nối các callback đơn giản trong Inspector. | Khó theo vết hơn khi wiring phức tạp, cần tránh gọi trùng. |
| Interface như `IDamageable` | Nhiều loại mục tiêu có thể nhận sát thương theo cách riêng. | Không thêm abstraction chỉ để bọc một class duy nhất. |
| Audio/VFX service hoặc pool | Phản hồi cần sống ngoài vòng đời của nhân vật hoặc dùng chung rất nhiều nơi. | Service phải có điểm khởi tạo, cơ chế request và cleanup rõ ràng. |
| ScriptableObject event channel | Cần giao tiếp cấu hình qua asset giữa các thành phần độc lập. | Asset dùng chung không được giữ tham chiếu runtime lỗi thời qua scene/reload. |

Đối với ví dụ trong bài, **lệnh gây sát thương** là một lời gọi trực tiếp, còn **phản hồi sau khi máu thay đổi** dùng C# event. Hệ thống nhỏ và dễ hiểu vẫn có thể dùng gọi trực tiếp cho một phản ứng duy nhất; mục tiêu là **ít phụ thuộc không cần thiết**, không phải càng nhiều lớp càng tốt.

### Hai loại tín hiệu: trạng thái và sự kiện tức thời

Nên phân biệt:

- **State:** HP hiện tại là 80/100. UI có thể đọc lại bất cứ lúc nào.
- **Occurrence/event:** vừa mất 20 HP tại thời điểm này. Hiệu ứng âm thanh/hạt nên phát một lần cho lần tác động đó.

Nếu một HUD chỉ dựa vào event `Changed` mà không đọc `Current` khi được bật, nó có thể hiện **0/100** dù nhân vật đang có 80 HP, vì sự kiện trước đó đã xảy ra. Ngược lại, nếu hiệu ứng hit được phát mỗi lần view đọc lại trạng thái, người chơi có thể nghe tiếng trúng đòn khi chỉ mở menu.

## 3. Gameplay state: HealthState phát sự kiện rõ nghĩa

Tạo file **`HealthState.cs`** trên GameObject nhân vật/enemy. Script sau **không phụ thuộc Canvas, AudioSource hay ParticleSystem**.

```csharp
using System;
using UnityEngine;

public sealed class HealthState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maximum = 100;

    public int Maximum => maximum;
    public int Current { get; private set; }
    public bool IsDead => Current <= 0;

    // Dữ liệu bền: view có thể đọc Current/Maximum bất cứ lúc nào.
    public event Action<int, int> Changed;

    // Sự kiện tức thời: phát một lần cho mỗi lần mất máu thật.
    public event Action<int> Damaged;
    public event Action Died;

    private void Awake()
    {
        maximum = Mathf.Max(1, maximum);
        Current = maximum;
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || IsDead)
            return;

        // Không thể trừ nhiều HP hơn lượng đang còn.
        int actual = Mathf.Min(amount, Current);
        Current -= actual;

        Changed?.Invoke(Current, maximum);
        Damaged?.Invoke(actual);

        if (Current == 0)
            Died?.Invoke();
    }

    public void Heal(int amount)
    {
        if (amount <= 0 || IsDead)
            return;

        int missing = maximum - Current;
        int actual = Mathf.Min(amount, missing);
        if (actual == 0)
            return;

        Current += actual;
        Changed?.Invoke(Current, maximum);
    }

    // Dùng khi respawn hoặc tái sử dụng từ object pool.
    // Gọi rõ ràng từ hệ thống spawn, không tự reset mỗi lần OnEnable.
    public void ResetForSpawn()
    {
        Current = maximum;
        Changed?.Invoke(Current, maximum);
    }
}
```

**Hợp đồng của script:**

1. `Current` chỉ được đổi qua API có kiểm tra quy tắc. `0 ≤ Current ≤ Maximum`.
2. `Changed` phát khi HP thực sự đổi; chứa giá trị mới và giá trị tối đa.
3. `Damaged` chứa **lượng HP thực tế đã mất**, tránh báo mất 500 HP khi nhân vật chỉ còn 10 HP.
4. `Died` chỉ phát khi từ HP dương chuyển về 0; gọi `ApplyDamage` thêm khi đã chết không phát lại.
5. `Heal` không hồi sinh nhân vật đã chết. Respawn có đường `ResetForSpawn` riêng.

Ở lần gọi gây chết, ví dụ **HP 10 nhận yêu cầu sát thương 20**, thứ tự sự kiện là `Changed(0,100)`, `Damaged(10)`, rồi `Died`. Subscriber được phép đọc `IsDead` để chọn chỉ phát hiệu ứng chết, tránh âm thanh trúng đòn và âm thanh chết chồng nhau.

**Lưu ý vòng đời:** `Awake` khởi tạo HP. Khi view ở một GameObject khác bật trong giai đoạn khởi tạo scene, thứ tự `Awake` giữa các object không được đảm bảo theo ý người viết. View ở mục sau sẽ cập nhật lại trong `Start`, và có phương thức `Bind` dành cho nhân vật được tạo sau.

## 4. UI: phản chiếu HealthState, không tự sửa máu

Tạo **Canvas → UI → Slider** bằng Unity UI (uGUI). Đặt nó là thanh HP **chỉ hiển thị**, không cho người chơi kéo để tự hồi máu.

Tạo file **`HealthHudView.cs`**:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthHudView : MonoBehaviour
{
    [SerializeField] private HealthState health;
    [SerializeField] private Slider slider;

    private void OnEnable()
    {
        if (health != null)
            health.Changed += OnHealthChanged;

        Refresh();
    }

    private void Start()
    {
        // Đồng bộ sau pha Awake ban đầu của các object trong scene.
        Refresh();
    }

    private void OnDisable()
    {
        if (health != null)
            health.Changed -= OnHealthChanged;
    }

    public void Bind(HealthState newHealth)
    {
        // Hữu ích khi player respawn hoặc HUD dùng chung đổi target.
        if (isActiveAndEnabled && health != null)
            health.Changed -= OnHealthChanged;

        health = newHealth;

        if (isActiveAndEnabled && health != null)
            health.Changed += OnHealthChanged;

        Refresh();
    }

    private void Refresh()
    {
        if (slider == null)
            return;

        slider.interactable = false;
        slider.minValue = 0f;
        slider.maxValue = 1f;

        if (health == null || health.Maximum <= 0)
        {
            slider.SetValueWithoutNotify(0f);
            return;
        }

        OnHealthChanged(health.Current, health.Maximum);
    }

    private void OnHealthChanged(int current, int maximum)
    {
        if (slider == null)
            return;

        float normalized = maximum > 0
            ? Mathf.Clamp01((float)current / maximum)
            : 0f;

        // Không kích hoạt Slider.onValueChanged ngược về gameplay.
        slider.SetValueWithoutNotify(normalized);
    }
}
```

**Vì sao cần `Refresh`?** Event C# không lưu lịch sử. Nếu HUD được mở khi nhân vật đã mất máu, dữ liệu `Current` mới là nguồn để hiển thị đúng ở thời điểm đó. `OnEnable` giúp view đồng bộ mỗi khi mở lại; `Start` bảo vệ thứ tự khởi tạo của scene ban đầu; `Bind` dùng khi HUD trỏ sang một nhân vật khác ở runtime.

**Vì sao dùng `SetValueWithoutNotify`?** Slider chỉ là view; không nên làm một thay đổi hiển thị vô tình kích hoạt handler `onValueChanged` như thể người chơi đã gửi lệnh gameplay. Nếu có giao diện điều chỉnh một giá trị gameplay (ví dụ kéo thanh phân bổ điểm kỹ năng), hãy thiết kế một **lệnh xác nhận riêng** với validation, không lẫn với thanh chỉ báo HP.

## 5. Âm thanh: phản ứng theo sự kiện, có chính sách chống phát dồn

Gắn `AudioSource` lên nhân vật hoặc một GameObject phát âm thanh phù hợp. Với âm thanh trúng đòn trong thế giới 3D, chọn `spatialBlend` theo khoảng cách nghe; với âm thanh HUD, thường dùng nguồn 2D. Không để mọi đối tượng đều cần biết tên clip hoặc AudioMixer.

Tạo file **`HealthAudioFeedback.cs`**:

```csharp
using UnityEngine;

public sealed class HealthAudioFeedback : MonoBehaviour
{
    [SerializeField] private HealthState health;
    [SerializeField] private AudioSource output;
    [SerializeField] private AudioClip hitClip;
    [SerializeField] private AudioClip deathClip;
    [SerializeField, Range(0f, 1f)] private float volume = 1f;
    [SerializeField, Min(0f)] private float minHitInterval = 0.07f;

    private float lastHitTime = float.NegativeInfinity;

    private void OnEnable()
    {
        if (health == null)
            return;

        health.Damaged += OnDamaged;
        health.Died += OnDied;
    }

    private void OnDisable()
    {
        if (health == null)
            return;

        health.Damaged -= OnDamaged;
        health.Died -= OnDied;
    }

    private void OnDamaged(int amount)
    {
        if (health == null || health.IsDead ||
            output == null || hitClip == null)
            return;

        // Nếu nhiều hit sát nhau, không phát một tiếng mới mỗi callback.
        if (Time.unscaledTime - lastHitTime < minHitInterval)
            return;

        lastHitTime = Time.unscaledTime;
        output.PlayOneShot(hitClip, volume);
    }

    private void OnDied()
    {
        if (output != null && deathClip != null)
            output.PlayOneShot(deathClip, volume);
    }
}
```

Ở đây `Time.unscaledTime` dùng để giới hạn tần suất **phản hồi nghe**, không thay đổi số lần nhận sát thương. Gameplay có thể trúng 5 lần nhưng chỉ phát 2 tiếng để tránh audio chồng dày, méo hoặc chiếm quá nhiều voice.

`AudioSource.PlayOneShot` phát âm thanh trên AudioSource mà không bắt buộc dừng clip one-shot khác; nhiều lần gọi liên tiếp vẫn có thể tạo âm thanh chồng. Nếu một âm thanh phải **tiếp tục sau khi nhân vật bị Destroy hoặc SetActive(false)**, không nên phụ thuộc duy nhất vào AudioSource trên GameObject đó. Hãy phát qua **AudioService/pool emitter** có vòng đời dài hơn, tự thu hồi sau khi clip hoàn thành.

Với nhiều camera, bảo đảm thiết lập **Audio Listener** hợp lệ. Nếu dùng AudioMixer, có thể tách nhóm **SFX**, **Music** và **UI** để điều khiển âm lượng chung mà không sửa logic máu.

## 6. Phản hồi hình ảnh: hạt, Animator và flash

Phần trình bày có thể gồm **particle bắn ra khi trúng đòn**, Animator chuyển sang `Hit`, đổi tint màu, rung camera hoặc hiện số sát thương. Tất cả là hệ quả của gameplay, không phải nguồn dữ liệu HP.

Tạo file **`HealthVisualFeedback.cs`**:

```csharp
using UnityEngine;

public sealed class HealthVisualFeedback : MonoBehaviour
{
    [SerializeField] private HealthState health;
    [SerializeField] private ParticleSystem hitParticles;
    [SerializeField] private Animator animator;
    [SerializeField, Min(1)] private int particlesPerHit = 10;

    private static readonly int HitTrigger =
        Animator.StringToHash("Hit");
    private static readonly int DieTrigger =
        Animator.StringToHash("Die");

    private void OnEnable()
    {
        if (health == null)
            return;

        health.Damaged += OnDamaged;
        health.Died += OnDied;
    }

    private void OnDisable()
    {
        if (health == null)
            return;

        health.Damaged -= OnDamaged;
        health.Died -= OnDied;
    }

    private void OnDamaged(int amount)
    {
        if (hitParticles != null)
            hitParticles.Emit(particlesPerHit);

        // Khi hit gây chết, ưu tiên animation Die.
        if (health != null && !health.IsDead && animator != null)
            animator.SetTrigger(HitTrigger);
    }

    private void OnDied()
    {
        if (animator != null)
            animator.SetTrigger(DieTrigger);
    }
}
```

**Cấu hình VFX:** tạo một ParticleSystem làm child của nhân vật, hướng hạt theo vị trí cần biểu diễn, tắt phát tự động không mong muốn và để emission rate thích hợp (có thể 0 nếu chỉ dùng `Emit`). Gán child vào `Hit Particles`. Nếu muốn hiệu ứng xuất hiện đúng **điểm va chạm**, nên mở rộng hợp đồng sự kiện với một dữ liệu hit gồm `worldPoint`, `normal` và `amount`, thay vì luôn phát tại tâm nhân vật.

**Cấu hình Animator:** tạo hai Trigger đúng tên **`Hit`** và **`Die`** trong Animator Controller và thiết kế transition phù hợp. Nếu không có tham số/transition, việc gọi `SetTrigger` không tạo animation như mong muốn; điều đó **không ảnh hưởng HP**.

**Flash bằng vật liệu:** có thể dùng `MaterialPropertyBlock` hoặc một hiệu ứng shader hỗ trợ đổi màu/độ sáng tạm thời. Không nên thay `renderer.material.color` trên hàng trăm nhân vật mà không kiểm tra shader, cấp phát material instance và chi phí render. Property name có thể khác giữa Built-in Render Pipeline, URP và HDRP; kiểm thử đúng material/shader đang dùng.

### Camera shake nên đặt ở đâu?

Camera của scene có thể đang theo người chơi, chuyển sang cinematic hoặc dùng split-screen. Vì vậy **một enemy không nên giữ trực tiếp tham chiếu camera chính** chỉ để rung khi trúng đòn. Thay vào đó, phát một yêu cầu qua feedback/camera service có quy tắc chọn **đúng camera của người cần nhận phản hồi**, giới hạn biên độ/tần suất và tùy chọn giảm chuyển động cho người chơi nhạy cảm với hiệu ứng rung.

## 7. Kích hoạt gameplay từ va chạm hoặc thao tác thử nghiệm

Hệ thống phản hồi không quyết định **khi nào** gây sát thương. Nguồn tác động có thể là đạn, bẫy, đòn cận chiến, AI hoặc logic nhiệm vụ. Ví dụ bẫy trigger 3D:

```csharp
using UnityEngine;

public sealed class DamageTrigger3D : MonoBehaviour
{
    [SerializeField, Min(1)] private int damage = 20;
    [SerializeField] private HealthState owner;

    private void OnTriggerEnter(Collider other)
    {
        HealthState victim =
            other.GetComponentInParent<HealthState>();

        if (victim == null || victim == owner)
            return;

        victim.ApplyDamage(damage);
    }
}
```

Với vật lý **3D**, đối tượng trigger phải có Collider bật **Is Trigger** và cặp collider cần cấu hình Rigidbody/layer thích hợp để Unity phát `OnTriggerEnter`. Ví dụ chỉ gây sát thương khi **đi vào** vùng trigger; không tự tính sát thương liên tục theo giây. Nếu nhân vật có nhiều collider con, có thể nhận nhiều callback và cần cơ chế chống hit lặp theo **đối tượng nhận sát thương**, không chỉ theo từng collider.

Nếu muốn kiểm tra UI–Audio–VFX trước khi thiết lập physics, gắn script sau lên GameObject đang active và chọn lệnh từ menu ngữ cảnh của component trong **Play Mode**:

```csharp
using UnityEngine;

public sealed class HealthDebugActions : MonoBehaviour
{
    [SerializeField] private HealthState health;

    [ContextMenu("Damage 20")]
    private void Damage20()
    {
        if (Application.isPlaying && health != null)
            health.ApplyDamage(20);
    }

    [ContextMenu("Heal 10")]
    private void Heal10()
    {
        if (Application.isPlaying && health != null)
            health.Heal(10);
    }

    [ContextMenu("Reset For Spawn")]
    private void ResetForSpawn()
    {
        if (Application.isPlaying && health != null)
            health.ResetForSpawn();
    }
}
```

Nhờ đó, **cùng một kết quả gameplay** có thể được tạo từ bẫy hoặc từ thao tác debug. HUD, âm thanh và VFX không cần biết nguồn gây sát thương là gì.

## 8. Vòng đời event: subscribe, unsubscribe và đổi mục tiêu

Với các thành phần chỉ hoạt động khi GameObject/component đang bật, mẫu phổ biến là:

```csharp
private void OnEnable()
{
    // publisher.Changed += HandleChanged;
}

private void OnDisable()
{
    // publisher.Changed -= HandleChanged;
}
```

Đây là **khung minh họa**, không phải phương thức hoàn chỉnh có thể dùng nguyên xi nếu chưa thay `publisher` và `HandleChanged`. Cặp đăng ký/hủy tương ứng giúp tránh callback khi UI đóng, listener trùng sau nhiều lần mở hoặc tham chiếu còn tồn tại sau khi scene unload.

Các trường hợp cần suy nghĩ thêm:

| Tình huống | Hành vi đúng |
| --- | --- |
| HUD mở sau khi nhân vật đã nhận sát thương | Subscribe, **đọc lại `Current`**, rồi hiển thị ngay; không phát lại âm thanh hit. |
| HUD tắt trong lúc HP thay đổi | Không cần nhận event khi tắt; khi bật lại phải `Refresh` từ trạng thái thật. |
| Nhân vật cũ bị hủy, player mới được spawn | Unsubscribe nguồn cũ, `Bind` nguồn mới, refresh ngay. |
| Audio/VFX nằm trên prefab enemy bị disable | Unsubscribe; khi cần giữ âm thanh/hiệu ứng sau cái chết, chuyển yêu cầu sang service độc lập. |
| Nhiều UI xem cùng một HealthState | Mỗi view subscribe riêng, không ghi ngược HP vào nguồn. |
| Event handler bị lỗi | Không coi việc UI lỗi là lý do sửa trạng thái gameplay; có log và kiểm thử callback. |

**C# event gọi subscriber đồng bộ** trên luồng đang phát sự kiện. Handler nặng hoặc phát sinh exception có thể làm gián đoạn code đang xử lý ở main thread. Do đó callback nên ngắn, xử lý việc cần thiết, hoặc gửi yêu cầu cho hệ thống chuyên trách để thực hiện ở thời điểm phù hợp. Không dựa vào thứ tự đăng ký event để bảo đảm logic nhiệm vụ quan trọng.

Trong game local multiplayer, từng `HealthHudView` phải được bind tới **HealthState của player tương ứng**; không mặc định `FindObjectOfType<HealthState>()` tìm đúng người. Với scene mới, session/controller nên quản lý bind các reference sau spawn.

## 9. Phân biệt phản hồi ngay và hậu quả gameplay

**Phản hồi tức thời** là hit sound, hạt, nháy màu, popup số sát thương. **Hậu quả gameplay** là chết, thua trận, cộng điểm, mở cửa, lưu tiến trình. Hậu quả phải có nơi chịu trách nhiệm riêng và tính **idempotent** (không thực hiện hai lần ngoài ý muốn).

Ví dụ luồng khi HP về 0:

```text
HealthState.ApplyDamage()
    ├── Changed(0, 100)  → HUD về 0%
    ├── Damaged(10)     → hit particles
    └── Died            → Animator Die / death SFX
                         → GameFlow xử lý một lần:
                           Game Over / respawn / cập nhật nhiệm vụ
```

Không nên để **animation Die kết thúc** là điều kiện duy nhất cập nhật trạng thái đã chết. Animation có thể bị ngắt do chuyển scene, tắt GameObject, đổi chất lượng hoặc lỗi asset. Ngược lại, hệ gameplay có thể quyết định chờ animation một khoảng hợp lệ trước khi hiển thị Game Over, nhưng vẫn phải có timeout/đường fallback.

### Khi sự kiện cần nhiều thông tin hơn

Một `Action<int> Damaged` đủ cho ví dụ hit đơn giản. Trong game có vũ khí, yêu cầu feedback thường cần thêm:

| Trường dữ liệu | Ví dụ | Công dụng |
| --- | --- | --- |
| `amount` | 20 | Hiện số sát thương, chọn độ mạnh hiệu ứng. |
| `worldPoint` | Vị trí đạn chạm | Spawn particle đúng nơi. |
| `normal` | Pháp tuyến bề mặt | Định hướng decal, tia lửa. |
| `damageType` | Fire, Ice, Physical | Chọn clip, màu, shader. |
| `source` | Người gây sát thương | Attribution, camera/haptics đúng player. |

Nếu nhiều subscriber cần dữ liệu đó, dùng một **struct/record sự kiện bất biến có kiểu rõ** thay vì thêm quá nhiều tham số rời. Nhưng đừng xây event bus toàn ứng dụng chỉ để phát một con số HP.

## 10. Tổ chức scene, prefab và tham chiếu

Một cấu trúc thực hành:

```text
Arena (scene)
├── Player
│   ├── HealthState
│   ├── HealthAudioFeedback
│   ├── HealthVisualFeedback
│   ├── AudioSource
│   ├── Animator / Renderer
│   └── HitParticles (child ParticleSystem)
├── DamageTrap
│   ├── BoxCollider (Is Trigger = true)
│   └── DamageTrigger3D
├── Camera
└── Canvas
    ├── PlayerHealthSlider
    └── HealthHudView
```

**Gán các reference trong Inspector**: `HealthAudioFeedback.health`, `HealthVisualFeedback.health` và `HealthHudView.health` đều trỏ tới `Player/HealthState`; `output` trỏ tới AudioSource; `hitParticles` trỏ tới ParticleSystem child; `slider` trỏ tới Slider dưới Canvas. Trong dự án thực, component `HealthHudView` có thể gắn lên chính UI GameObject đang chứa Slider.

Prefab nhân vật có thể lưu các tham chiếu **nằm bên trong prefab** như HealthState, AudioSource, Animator và ParticleSystem. Nhưng một **prefab asset không nên dựa vào tham chiếu trực tiếp tới Canvas của một scene cụ thể**. Canvas/HUD thuộc scene nên được một scene installer/session controller bind vào `HealthState` của instance player **sau khi spawn**.

Nếu nhân vật có nhiều mạng camera, audio listener hoặc mô hình local co-op, UI và feedback phải nhận đúng **ngữ cảnh người chơi**, không dựa vào tên `Player` hoặc vị trí trong hierarchy.

## 11. Hiệu năng và chất lượng phản hồi trên thiết bị đích

Một hệ event-driven không tự động nhanh hơn mọi cách polling. Lợi thế chính là **đúng trách nhiệm và chỉ cập nhật khi cần**. Với một thanh HP, đọc một giá trị mỗi frame cũng có thể rất rẻ; vấn đề là tránh để hàng trăm hiệu ứng, layout hoặc UI rebuild không cần thiết chạy trong `Update`.

| Khu vực | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| **UI** | Cập nhật nhiều Text/Slider gây Canvas rebuild quá thường xuyên. | Chỉ update khi dữ liệu đổi; tách Canvas tĩnh/động nếu cần; đo UI Profiler. |
| **Audio** | Nhiều hit liên tiếp gây chồng voice và méo âm. | Cooldown/mix policy, AudioMixer groups, pool emitter. |
| **VFX** | `Instantiate/Destroy` prefab hạt liên tục gây GC/spike. | Reuse ParticleSystem hoặc pool VFX, cấu hình giới hạn particle. |
| **Animator** | Quá nhiều trigger và transition làm thay đổi pose bất ngờ. | Quy tắc ưu tiên Hit/Die, trạng thái chết rõ ràng. |
| **Event** | Listener trùng sau `OnEnable`/`OnDisable`, callback nặng. | Bắt cặp subscribe/unsubscribe, tránh xử lý nặng trong handler. |
| **Camera** | Shake chồng biên độ, ảnh hưởng khả năng quan sát. | Camera service giới hạn cường độ, ưu tiên accessibility. |
| **Thiết bị** | FPS/render pipeline/audio backend khác Editor. | Profile trên Player thật, thử cấu hình đồ họa thấp và mất focus. |

Các phản hồi cũng cần chính sách **thời gian**: hiệu ứng gameplay thường theo `Time.timeScale`, trong khi UI thông báo có thể dùng thời gian không scale. Nếu game Pause, cần quyết định nhạc, âm thanh, particle và animation nào còn hoạt động, tránh vô tình phát tiếng hit khi gameplay đã đứng yên.

Chú ý tính **khả dụng**: không dùng chỉ màu đỏ/xanh để báo HP thấp; có thể thêm số/text, icon, rung nhẹ hoặc âm thanh phù hợp. Cho người chơi điều chỉnh âm lượng SFX và giảm camera shake nếu cần.

## 12. Bài thực hành tích hợp

**Mục tiêu:** tạo một scene 3D mà mỗi lần `HealthState` nhận sát thương, UI và phản hồi thay đổi **độc lập**, có thể tắt một thành phần trình bày mà gameplay không đổi.

### Chuẩn bị

1. Tạo scene `FeedbackLab` và GameObject `Player` với `HealthState`, đặt `Maximum = 100`.
2. Tạo Canvas và Slider. Gắn `HealthHudView` lên một GameObject UI, gán HealthState của Player và Slider. Đảm bảo Slider không tương tác bằng tay.
3. Gắn `AudioSource` và `HealthAudioFeedback` lên Player; gán HealthState, AudioSource và hai AudioClip **hit/death** hợp lệ.
4. Tạo ParticleSystem làm child `HitParticles`, cấu hình hạt; gắn `HealthVisualFeedback` lên Player, gán HealthState, particle và Animator nếu có. Nếu chưa có Animator Controller, bỏ trống tham chiếu Animator để thử particle trước.
5. Gắn `HealthDebugActions` vào một GameObject active, kéo HealthState của Player vào field `health`.
6. Tùy chọn tạo Cube `DamageTrap` với BoxCollider Is Trigger và `DamageTrigger3D`; đảm bảo cặp Collider/Rigidbody 3D phát trigger đúng cấu hình và layer.

### Thử theo từng bước

| Thao tác | Trạng thái gameplay | Phản hồi kỳ vọng |
| --- | --- | --- |
| Bắt đầu Play | HP = 100/100 | Slider = 1, không phát hit sound. |
| Chọn `Damage 20` một lần | HP = 80/100 | Slider = 0,8; hit sound và hạt phát một lần. |
| Chọn `Heal 10` | HP = 90/100 | Slider = 0,9; **không** phát phản hồi trúng đòn. |
| Tắt `HealthHudView` rồi gây sát thương | HP vẫn giảm đúng | HUD ngừng nghe; bật lại sẽ đồng bộ HP mới. |
| Tắt `HealthAudioFeedback` | HP vẫn giảm đúng | Không phát âm thanh, UI/VFX vẫn phản ứng. |
| Tắt `HealthVisualFeedback` | HP vẫn giảm đúng | Không tạo phản hồi hình ảnh mới, UI/audio vẫn hoạt động. |
| Gây sát thương lớn hơn HP đang còn | HP về 0, không âm | `Died` một lần, chọn hiệu ứng chết; Slider = 0. |
| Gây thêm sát thương khi đã chết | HP = 0 | Không phát hit/death mới. |
| Chọn `Reset For Spawn` | HP = 100/100 | Slider trở lại 1; không tự phát hit/death. |

**Thử đổi nguồn tác động:** dùng `DamageTrap` thay cho lệnh debug. Mọi phản hồi vẫn giống nhau vì UI/audio/VFX lắng nghe **HealthState**, không biết chính xác HP bị thay đổi bởi bẫy hay nút thử nghiệm.

### Bài tập mở rộng

Tạo một **HUD dành cho hai người chơi cục bộ**: Player 1 và Player 2 có `HealthState` riêng; hai `HealthHudView` bind tới đúng instance tương ứng. Kiểm tra khi gây sát thương Player 2 thì HUD Player 1 không đổi. Sau đó mô phỏng respawn: spawn người chơi mới và gọi `HealthHudView.Bind(newHealth)` để xem có còn listener gắn với nhân vật cũ không.

**Tiêu chí hoàn thành:** không script trình bày nào trực tiếp viết `Current`; không phải sửa `HealthState` khi thay UI/audio/VFX; việc tắt một phản hồi không ảnh hưởng gameplay; event không trùng khi bật/tắt nhiều lần; respawn và scene transition giữ đúng tham chiếu.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra/sửa |
| --- | --- | --- |
| HP đúng nhưng Slider đứng yên | Chưa gán `health`/`slider`, view chưa subscribe hoặc trỏ nhầm instance. | Kiểm tra Inspector; `Refresh`/`Bind` theo lifecycle. |
| Mở HUD thấy 0 HP dù nhân vật còn sống | UI chỉ chờ event cũ, không đọc trạng thái hiện tại. | `Refresh` ngay khi mở/bind. |
| Mỗi hit phát 2–3 tiếng | Subscribe chồng hoặc nhiều nguồn va chạm gọi damage. | Kiểm tra số subscriber và số callback trigger/collider. |
| Nhân vật chết phát cả hit SFX và death SFX quá lớn | Hai phản hồi được phát cùng thời điểm. | Ưu tiên death SFX khi `IsDead`, quy định mix policy. |
| VFX không xuất hiện | ParticleSystem chưa active/chưa gán, ở sai vị trí, shader bị cắt hoặc camera không nhìn thấy. | Kiểm tra inspector, ParticleSystem và culling/render pipeline. |
| Animator có trigger nhưng không chuyển state | Thiếu parameter/transition hoặc bị override bởi state khác. | Kiểm tra tên `Hit`/`Die`, conditions và layers. |
| Death SFX bị cắt khi object bị disable | AudioSource sống trên object bị tắt. | Audio service/pool emitter sống đủ lâu cho clip phát hết. |
| HUD cũ cập nhật sau respawn | Listener chưa unsubscribe target cũ. | Đổi target qua `Bind` có tháo/gắn handler. |
| Gây damage trong pause vẫn tạo phản hồi không mong muốn | Gameplay không khóa lệnh khi Pause hoặc feedback dùng đồng hồ khác. | Chặn nguồn lệnh gameplay khi Pause; xác định time policy cho hiệu ứng. |
| Player 2 đổi HP nhưng HUD Player 1 thay đổi | Hai view dùng chung tham chiếu HealthState hoặc Find sai. | Bind theo session/player instance, không dùng global tìm đối tượng đầu tiên. |
| FPS giảm khi nhiều enemy trúng đòn | Instantiate hạt, UI rebuild, âm thanh trùng, hoặc GC do handler. | Profile, reuse/pool và giới hạn tần suất hiển thị. |

## 14. Tự kiểm tra kiến thức

1. Vì sao `HealthState` không nên giữ tham chiếu `Slider` hoặc `AudioSource`?
2. `Changed` và `Damaged` khác nhau thế nào về **trạng thái** và **sự kiện tức thời**?
3. Nếu HUD mở sau khi HP đã giảm, tại sao chỉ `health.Changed += Handler` chưa đủ?
4. `OnEnable`/`OnDisable` giải quyết những vấn đề gì khi dùng C# event?
5. Vì sao `AudioSource.PlayOneShot` không bảo đảm một clip death sẽ phát hết khi nhân vật bị hủy ngay?
6. Nếu người chơi nhận sát thương chết, làm sao tránh việc cả animation Hit và Die cùng tranh quyền?
7. Khi người chơi respawn bằng prefab mới, tại sao cần `Bind` lại HUD?
8. Làm thế nào để tắt VFX trên máy cấu hình yếu mà không ảnh hưởng sát thương?
9. Nếu một trigger có nhiều collider con đi vào cùng vùng, điều gì có thể xảy ra với lượng sát thương?
10. Nếu bẫy gây sát thương nhưng UI không đổi, đâu là hai nhóm kiểm tra cần tách riêng?

**Gợi ý đối chiếu:**

1. Để luật gameplay không phụ thuộc công nghệ hiển thị và âm thanh; enemy hoặc server không cần HUD vẫn nhận sát thương đúng.
2. `Changed` thông báo **giá trị mới** mà view có thể đọc lại; `Damaged` là một **lần mất máu** để phát phản hồi đúng thời điểm.
3. Event không phát lại lịch sử; view phải đọc `Current/Maximum` để đồng bộ ngay.
4. Tránh listener trùng, callback sau khi UI đóng và tham chiếu lỗi thời qua scene hoặc pool.
5. AudioSource gắn trên đối tượng bị vô hiệu hóa/hủy có thể bị ngắt; dùng emitter/service có vòng đời độc lập.
6. Khi `IsDead`, ưu tiên `Die` và không phát trigger `Hit`; định nghĩa state transition của Animator.
7. Vì đối tượng HealthState cũ và mới là hai nguồn khác nhau; cần hủy đăng ký nguồn cũ, đăng ký nguồn mới và refresh.
8. Disable riêng component VFX hoặc đặt chính sách quality trong feedback service; không tắt `HealthState`.
9. Có thể nhận nhiều `OnTriggerEnter` và trừ HP nhiều lần; cần chính sách dedupe/cooldown theo đối tượng nhận sát thương.
10. Kiểm tra **gameplay có thực sự giảm Current và phát Changed không**, sau đó kiểm tra **view binding, lifecycle và Slider** riêng.

**Ghi nhớ:** gameplay quyết định **điều gì đã xảy ra**, còn UI, âm thanh và hiệu ứng quyết định **người chơi cảm nhận điều đó ra sao**. Một nguồn sở hữu dữ liệu, sự kiện có hợp đồng rõ, subscriber có vòng đời đúng và cơ chế khôi phục trạng thái khi mở lại UI giúp scene/prefab Unity dễ thay đổi, dễ kiểm thử và giữ hiệu năng ổn định trên thiết bị đích.
