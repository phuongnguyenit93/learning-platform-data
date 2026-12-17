# Tạo prefab theo vai trò nhân vật, vật phẩm và thành phần giao diện

> **Chương:** Prefab  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity. Tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích prefab là **mẫu GameObject** chứa cấu trúc, component và cấu hình dùng lại, đồng thời phân biệt **prefab asset**, **prefab instance** và **scene object**.
2. Thiết kế prefab theo ba vai trò: **nhân vật**, **vật phẩm tương tác** và **thành phần giao diện**; biết chọn component phù hợp cho từng loại.
3. Tạo, chỉnh sửa và sử dụng **prefab variants**, **nested prefabs**, **instance overrides** mà không làm sai lệch các instance khác.
4. Dùng `Instantiate` để tạo instance lúc chạy, kết nối tham chiếu giữa đối tượng trong scene với instance mới và xử lý vòng đời khi hủy hoặc tái sử dụng đối tượng.
5. Tổ chức script `MonoBehaviour` theo trách nhiệm, cấu hình dữ liệu bằng Inspector và xác minh tương tác giữa nhân vật, vật phẩm, UI.
6. Nhận biết những rủi ro thực tế của prefab: liên kết scene không hợp lệ, bản sao manager, mất tham chiếu, vòng đời sự kiện, vật lý 2D/3D và chi phí bộ nhớ/hiệu năng trên thiết bị đích.

## 1. Vì sao nên tạo prefab theo vai trò?

Trong trò chơi, một loại nhân vật có thể xuất hiện hàng chục lần, vật phẩm hồi máu có thể nằm ở nhiều màn và một thanh máu có thể dùng cho nhiều nhân vật. Nếu sao chép từng GameObject rồi chỉnh tay, nhóm phát triển dễ tạo ra những bản có component thiếu, giá trị khác nhau ngoài ý muốn hoặc không còn đồng bộ khi thiết kế thay đổi.

**Prefab** cho phép lưu cấu trúc GameObject (kể cả các GameObject con), danh sách component, dữ liệu được Unity serialize và tham chiếu đến các asset phù hợp dưới dạng **mẫu trong Project**. Từ mẫu đó có thể tạo nhiều **instance** trong scene hoặc bằng mã C# lúc chạy.

Ví dụ nhóm phát triển định nghĩa:

- `PlayerCharacter.prefab`: nhân vật người chơi có hình ảnh, collider, `Rigidbody2D` và script quản lý máu.
- `HealthPickup.prefab`: vật phẩm hồi máu có sprite, vùng trigger và logic nhặt.
- `HealthBarView.prefab`: một khối giao diện chứa `RectTransform`, `Slider` và script hiển thị chỉ số.

Cả ba đều là prefab nhưng **trách nhiệm, vị trí tạo instance và cách kết nối dữ liệu** khác nhau. Prefab nhân vật thường nằm trong thế giới game; vật phẩm thường được rải theo màn hoặc tạo từ hệ thống spawn; UI thường phải được tạo dưới **Canvas** và nhận dữ liệu của nhân vật đang được theo dõi.

```mermaid
flowchart TD
    A[Prefab Assets trong Project]
    A --> P[PlayerCharacter: nhân vật]
    A --> I[HealthPickup: vật phẩm]
    A --> U[HealthBarView: giao diện]
    P -->|Instantiate| PI[Player instance trong scene]
    I -->|Kéo vào scene hoặc Instantiate| II[Nhiều Pickup instances]
    U -->|Instantiate dưới Canvas| UI[HealthBarView instance]
    PI -. cung cấp CharacterHealth .-> UI
    II -. Heal trên CharacterHealth .-> PI
```

### Phân biệt ba thứ thường bị gọi chung là prefab

| Khái niệm | Nằm ở đâu? | Đặc điểm |
| --- | --- | --- |
| **Prefab asset** | Trong cửa sổ **Project**, ví dụ `Assets/Prefabs/Characters/PlayerCharacter.prefab`. | Định nghĩa mẫu; không tự là đối tượng đang chạy trong scene. |
| **Prefab instance** | Trong **Hierarchy** hoặc được tạo lúc runtime. | Có bộ GameObject/component thực tế; có thể có **override** so với mẫu. |
| **GameObject thông thường** | Trong scene, chưa được lưu thành prefab asset. | Có thể biến thành prefab bằng cách kéo từ Hierarchy vào Project. |

Một prefab asset **không phải bản sao đang chơi**. Chỉnh lượng máu hiện tại của một nhân vật lúc runtime không có nghĩa sửa asset prefab trên đĩa. Tương tự, tạo 50 viên đạn từ một prefab vẫn tạo ra 50 GameObject/component thực tế, nên vẫn có chi phí CPU, vật lý và kết xuất.

## 2. Cách xác định ranh giới của một prefab

Trước khi tạo prefab, hãy trả lời ba câu hỏi:

1. **Những thành phần nào luôn xuất hiện cùng nhau?** Ví dụ sprite, collider và `HealthPickup2D` tạo thành một vật phẩm nhặt được; lưu chung chúng trong prefab giúp mọi instance hợp lệ.
2. **Dữ liệu nào là cấu hình của loại đối tượng?** Ví dụ máu tối đa của kẻ địch cơ bản là `40`, số điểm thưởng là `10`, lượng hồi máu của vật phẩm là `25`; các trường này phù hợp để chỉnh qua Inspector.
3. **Thành phần nào thuộc riêng scene hay phiên chơi?** Ví dụ vị trí spawn, Player đang hoạt động, Camera chính, HUD trong Canvas hoặc manager cảnh; thường cần liên kết bằng mã tại runtime hoặc thông qua scene instance.

Một prefab tốt có **ranh giới trách nhiệm** rõ: tự mang đủ component cho chức năng vốn có, đồng thời chỉ yêu cầu những phụ thuộc thật sự cần thiết từ môi trường xung quanh.

| Vai trò | Thành phần nên nằm trong prefab | Thành phần thường nên nằm ngoài prefab |
| --- | --- | --- |
| **Nhân vật người chơi** | Visual, collider, `Rigidbody2D`/`Rigidbody`, health, script hành vi nhân vật. | Camera điều phối chung, `EventSystem`, hệ thống save và session nếu dùng chung. |
| **Kẻ địch** | Hình ảnh, va chạm, máu, animation, hành vi AI, hiệu ứng đặc trưng. | Bộ quản lý số lượng enemy toàn màn, hệ thống nhiệm vụ chung. |
| **Vật phẩm nhặt** | Renderer, trigger, loại/giá trị phần thưởng, script xử lý nhặt. | Inventory/score/health của người nhặt; audio manager toàn game. |
| **HUD và UI widget** | `RectTransform`, hình ảnh, thanh giá trị, text, script trình bày. | Canvas gốc dùng chung, nguồn dữ liệu gameplay, `EventSystem` dùng chung. |

Trong một dự án nhỏ, có thể tổ chức thư mục:

```text
Assets/
├─ Prefabs/
│  ├─ Characters/
│  │  ├─ CharacterBase.prefab
│  │  ├─ PlayerCharacter.prefab
│  │  └─ EnemyBasic.prefab
│  ├─ Items/
│  │  ├─ HealthPickup.prefab
│  │  └─ EnergyPickup.prefab
│  └─ UI/
│     ├─ HealthBarView.prefab
│     └─ ItemToast.prefab
├─ Scripts/
├─ Scenes/
└─ Art/
```

Đây là gợi ý tổ chức, không phải các file cần tạo ngay trong bài. Cấu trúc thực tế phải thích ứng với quy mô và quy ước của nhóm; điều đáng giữ là prefab có tên phản ánh **vai trò** và không lẫn asset với scene instance.

## 3. Tạo prefab nhân vật: Player và Enemy

Nhân vật thường gồm một **root GameObject** quản lý trạng thái/vật lý và các đối tượng con phục vụ biểu diễn. Với mẫu nhân vật 2D, có thể đặt:

```text
PlayerCharacter (root)
├─ Transform
├─ Rigidbody2D
├─ CapsuleCollider2D
├─ CharacterHealth (script)
├─ PlayerMovement2D (script điều khiển, nếu có)
└─ Visual (child)
   ├─ Transform
   ├─ SpriteRenderer
   └─ Animator (nếu có hoạt ảnh)
```

`Visual` là con để có thể lật hướng sprite hoặc chỉnh độ lệch hình ảnh mà không tùy tiện sửa collider của root. Trường hợp 3D có thể dùng `MeshFilter`, `MeshRenderer`, `Animator`, `Collider` và `Rigidbody` 3D. Không trộn `Collider2D` với `Rigidbody` 3D rồi kỳ vọng chúng tạo thành một hệ va chạm tương thích.

### Tạo prefab Player trong Editor

1. Tạo một GameObject `PlayerCharacter` trong **Hierarchy**. Gán **Tag = Player** cho root nếu các script vật phẩm sẽ dựa vào tag ấy.
2. Thêm `Rigidbody2D`, collider 2D phù hợp và script `CharacterHealth` ở mục 6. Cấu hình va chạm theo gameplay. Với thử nghiệm đứng yên, có thể đặt `Gravity Scale = 0`, nhưng chuyển động thực tế cần cấu hình thích hợp hơn.
3. Tạo child `Visual`, gắn `SpriteRenderer` và sprite; thêm `Animator` nếu đã có controller/clip. Tối ưu việc đặt pivot và local position để hình ảnh khớp collider.
4. Kéo `PlayerCharacter` từ **Hierarchy** vào `Assets/Prefabs/Characters` để tạo prefab asset. Nhấn đúp prefab trong Project để mở **Prefab Mode** và xem cấu trúc mẫu.
5. Kéo prefab trở lại scene một hoặc nhiều lần để thấy instance. Mỗi instance có dữ liệu trạng thái của riêng mình khi runtime; việc sử dụng chung prefab không khiến tất cả nhân vật chia sẻ chung biến `CurrentHealth` thông thường.

### Kẻ địch: cái gì nên tái sử dụng, cái gì phải khác?

Với `EnemyBasic`, có thể tái sử dụng `CharacterHealth`, mô hình/sprite, collider và hệ thống nhận sát thương. Tuy nhiên, **điều khiển của Player và AI của Enemy là trách nhiệm khác nhau**. Nếu tạo `CharacterBase.prefab` làm prefab nền, chỉ đặt phần **thực sự dùng chung** như health, collider và Visual; tạo prefab variant `PlayerCharacter` với script input và variant `EnemyBasic` với script AI. Tránh đặt sẵn `PlayerMovement2D` vào base rồi cố xóa nó ở mọi enemy variant.

Những khác biệt phù hợp để cấu hình theo variant: máu tối đa, sprite, material, collider size, animation controller, hiệu ứng chết hoặc tốc độ AI. Các hành vi hoàn toàn khác nhau nên có script riêng thay vì một script khổng lồ chứa nhiều `if (isPlayer) ... else ...`.

## 4. Tạo prefab vật phẩm: tự mang hình ảnh, trigger và luật sử dụng

Một vật phẩm hồi máu 2D có thể chứa:

```text
HealthPickup (root)
├─ Transform
├─ SpriteRenderer
├─ CircleCollider2D (Is Trigger = true)
└─ HealthPickup2D (script)
```

`CircleCollider2D` chỉ xác định vùng phát hiện. Lượng hồi máu nằm trong script vật phẩm; máu thật sự thuộc component quản lý máu của nhân vật. Cách phân chia này cho phép nhiều vật phẩm dùng cùng script nhưng khác tham số.

### Mã script `HealthPickup2D.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(CircleCollider2D))]
public class HealthPickup2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int healAmount = 25;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (!other.CompareTag("Player")) return;

        CharacterHealth health = other.GetComponent<CharacterHealth>();
        if (health == null || health.CurrentHealth >= health.MaxHealth) return;

        health.Heal(healAmount);
        Destroy(gameObject);
    }
}
```

`CharacterHealth` được định nghĩa đầy đủ ở mục 6. Để `OnTriggerEnter2D` chạy, hãy bật **Is Trigger** trên collider của vật phẩm và cấu hình hệ thống vật lý 2D đúng: người chơi cần `Collider2D`, ít nhất một đối tượng trong cặp tương tác có `Rigidbody2D`, các layer cho phép tương tác và những component liên quan đang hoạt động. Trong ví dụ, tag `Player` và `CharacterHealth` phải nằm ngay trên GameObject mang collider mà callback nhận được. Nếu collider nằm trong child riêng, cần thiết kế cách nhận diện và tra `GetComponentInParent<CharacterHealth>()` cho cấu trúc đó.

**Giải thích lựa chọn:** vật phẩm chỉ bị tiêu thụ nếu người chơi thật sự còn thiếu máu. Nếu máu đã đầy, nó tiếp tục tồn tại. `Destroy(gameObject)` hủy toàn GameObject chứa vật phẩm, bao gồm renderer và `AudioSource` nếu có, nên âm thanh tiêu thụ cần được phát qua nguồn âm sống lâu hơn hoặc thiết kế lại thời điểm hủy. Khi cần hồi sinh vật phẩm nhiều lần, hãy cân nhắc object pooling thay cho chu trình tạo/hủy liên tục.

### Tạo hai loại vật phẩm cùng logic

Từ `HealthPickup.prefab` với `Heal Amount = 25`, có thể tạo **Prefab Variant** `HealthPickupLarge.prefab`, đổi sprite, kích thước và `Heal Amount = 50` mà vẫn thừa hưởng cấu trúc chung. Hoặc đặt hai instance prefab gốc trong cùng scene rồi override `Heal Amount` trên một instance. Sự khác nhau:

- **Variant** hợp lý khi biến thể là một loại nội dung cần dùng ở nhiều scene (vật phẩm nhỏ/lớn có danh tính riêng).
- **Instance override** hợp lý cho ngoại lệ ở một vị trí trong scene, ví dụ vật phẩm đặc biệt tại cuối màn.

## 5. Tạo prefab UI: widget hiển thị dữ liệu nhân vật

UI prefab có đặc điểm khác với nhân vật/vật phẩm: phần hiển thị của nó thường thuộc cây **Canvas**, sử dụng `RectTransform`, anchor/pivot, `Image`, `Slider` hoặc text. Mẫu `HealthBarView` không nên tự quyết định ai là người chơi; nó chỉ biết **hiển thị `CurrentHealth`/`MaxHealth` của nguồn được gán**.

```text
Canvas (ở scene UI hoặc scene đang chạy)
└─ HealthBarView (prefab instance, RectTransform)
   ├─ HealthBarView (script)
   └─ HealthSlider (child)
      └─ Slider + các thành phần Image phù hợp
```

Khi tạo prefab asset, kéo **GameObject root `HealthBarView`** từ một Canvas đang thiết kế vào `Assets/Prefabs/UI`. Khi chạy, tạo instance prefab **dưới Canvas cần dùng**. Nên giữ `Canvas` và `EventSystem` dùng chung ở mức scene hoặc hệ thống UI điều phối; tạo một EventSystem cho mỗi health bar thường gây dư thừa, thậm chí xung đột xử lý input.

### Mã script `HealthBarView.cs`

Ví dụ dùng `Slider` của UI Canvas (`UnityEngine.UI`). Nếu dự án dùng UI Toolkit hoặc TextMeshPro, phần view và API tương ứng cần được thay bằng công cụ đó.

```csharp
using UnityEngine;
using UnityEngine.UI;

public class HealthBarView : MonoBehaviour
{
    [SerializeField] private Slider slider;

    private CharacterHealth target;

    public void Bind(CharacterHealth newTarget)
    {
        if (isActiveAndEnabled && target != null)
        {
            target.HealthChanged -= HandleHealthChanged;
        }

        target = newTarget;

        if (isActiveAndEnabled && target != null)
        {
            target.HealthChanged += HandleHealthChanged;
        }

        Refresh();
    }

    private void OnEnable()
    {
        if (target != null)
        {
            target.HealthChanged += HandleHealthChanged;
        }

        Refresh();
    }

    private void OnDisable()
    {
        if (target != null)
        {
            target.HealthChanged -= HandleHealthChanged;
        }
    }

    private void HandleHealthChanged(int current, int maximum)
    {
        if (slider == null) return;

        slider.minValue = 0;
        slider.maxValue = maximum;
        slider.value = current;
    }

    private void Refresh()
    {
        if (slider == null) return;

        if (target == null)
        {
            slider.minValue = 0;
            slider.maxValue = 1;
            slider.value = 0;
            return;
        }

        HandleHealthChanged(target.CurrentHealth, target.MaxHealth);
    }
}
```

`Bind` cho phép một prefab UI được **nối tới bất kỳ instance CharacterHealth nào** ở runtime. Khi đổi nhân vật đang được theo dõi, script hủy đăng ký event cũ trước khi đăng ký nguồn mới. `OnEnable`/`OnDisable` xử lý việc UI bị bật/tắt; `Refresh` giúp hiển thị đúng trạng thái kể cả khi đã bỏ lỡ event trong lúc inactive. Một event không tự phát lại lịch sử cho listener đăng ký muộn.

**Thiết lập Inspector:** gắn `HealthBarView` lên root UI prefab, tạo `Slider` làm child và kéo đúng component `Slider` vào trường `Slider` của script. Kiểm tra anchor, pivot, kích thước và `CanvasScaler` trên Canvas. Nếu health bar dùng để **chỉ hiển thị**, có thể đặt `Slider.interactable = false` trên prefab; nếu người dùng phải kéo thanh thì đó là một loại UI tương tác khác với yêu cầu logic riêng.

## 6. Mã C# dùng chung: `CharacterHealth.cs`

Để Player, Enemy, vật phẩm và UI giao tiếp với nhau, tạo một component quản lý máu có giao diện công khai rõ ràng. Component này không chứa tham chiếu tới Canvas hay item.

```csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public class CharacterHealth : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth { get; private set; }

    public event Action<int, int> HealthChanged;
    public event Action Died;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        int next = Mathf.Max(0, CurrentHealth - amount);
        if (next == CurrentHealth) return;

        CurrentHealth = next;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);

        if (CurrentHealth == 0)
        {
            Died?.Invoke();
        }
    }

    public void Heal(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        int next = Mathf.Min(MaxHealth, CurrentHealth + amount);
        if (next == CurrentHealth) return;

        CurrentHealth = next;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);
    }
}
```

**Những điểm cần hiểu:**

- `[SerializeField, Min(1)]` cho phép thiết lập máu tối đa qua Inspector; `MaxHealth` chặn trường hợp giá trị không hợp lệ. `CurrentHealth` là **trạng thái runtime của instance**, được khởi tạo trong `Awake()`.
- `ApplyDamage` và `Heal` là API có ý nghĩa, không để các script khác tự gán máu. `Mathf.Clamp` theo giới hạn được thực hiện qua `Max`/`Min` để máu không âm và không vượt máu tối đa.
- `HealthChanged` báo cho UI hoặc hiệu ứng khi máu **thực sự thay đổi**. `Died` chỉ phát trong lần chuyển từ còn sống về 0. Đoạn mã mẫu **không hỗ trợ hồi sinh** sau khi máu bằng 0; sản phẩm cần thêm API và quy tắc nếu có cơ chế đó.
- `HealthPickup2D` chỉ gọi `health.Heal(...)`. `HealthBarView` chỉ nghe `HealthChanged` và đọc trạng thái khi cần. Vì vậy, thay thế HUD không làm thay đổi logic của vật phẩm hay component máu.

### Gắn script vào prefab nào?

`CharacterHealth` nằm trên **root `PlayerCharacter`** và các prefab nhân vật cần hệ máu (ví dụ `EnemyBasic`). `HealthPickup2D` nằm trên **root `HealthPickup`** có collider trigger. `HealthBarView` nằm trên **UI prefab** chứa Slider. Ba script thuộc ba loại prefab khác nhau và có vòng đời khác nhau.

## 7. Tạo prefab instance ở runtime và kết nối giữa các vai trò

Khi kéo prefab vào scene, Unity đã có instance được cấu hình sẵn. Với trò chơi cần spawn nhân vật theo cấp độ hoặc tạo UI sau khi chọn nhân vật, ta dùng `Instantiate(...)`.

Tạo script **`PrefabSpawnDemo.cs`** sau và gắn nó lên một GameObject riêng trong scene, ví dụ `DemoController`. Script có trách nhiệm **tạo instance và nối tham chiếu**, không thực hiện thay công việc quản lý máu hay vẽ UI.

```csharp
using UnityEngine;

public class PrefabSpawnDemo : MonoBehaviour
{
    [SerializeField] private GameObject playerPrefab;
    [SerializeField] private HealthBarView healthBarPrefab;
    [SerializeField] private Transform playerSpawnPoint;
    [SerializeField] private Canvas hudCanvas;

    private CharacterHealth spawnedPlayerHealth;

    private void Start()
    {
        if (playerPrefab == null || healthBarPrefab == null
            || playerSpawnPoint == null || hudCanvas == null)
        {
            Debug.LogError("Thiếu tham chiếu prefab, SpawnPoint hoặc Canvas.", this);
            return;
        }

        GameObject player = Instantiate(
            playerPrefab,
            playerSpawnPoint.position,
            playerSpawnPoint.rotation);

        spawnedPlayerHealth = player.GetComponent<CharacterHealth>();
        if (spawnedPlayerHealth == null)
        {
            Debug.LogError("Player prefab chưa có CharacterHealth trên root.", player);
            Destroy(player);
            return;
        }

        HealthBarView bar = Instantiate(
            healthBarPrefab, hudCanvas.transform, false);

        bar.Bind(spawnedPlayerHealth);
    }

    [ContextMenu("Damage Player 30 (Play Mode)")]
    private void DamagePlayerForTest()
    {
        if (Application.isPlaying && spawnedPlayerHealth != null)
        {
            spawnedPlayerHealth.ApplyDamage(30);
        }
    }

    [ContextMenu("Heal Player 20 (Play Mode)")]
    private void HealPlayerForTest()
    {
        if (Application.isPlaying && spawnedPlayerHealth != null)
        {
            spawnedPlayerHealth.Heal(20);
        }
    }
}
```

**Cấu hình để chạy được:**

1. Trong scene tạo `DemoController`, gắn `PrefabSpawnDemo`. Tạo GameObject rỗng `PlayerSpawnPoint` ở vị trí muốn nhân vật xuất hiện; kéo Transform của nó vào trường script.
2. Kéo **prefab asset** `PlayerCharacter.prefab` vào `Player Prefab`. Đảm bảo root của prefab có `CharacterHealth`; collider và tag cấu hình đúng cho vật phẩm.
3. Tạo Canvas trong scene (ví dụ chế độ **Screen Space - Overlay**) và kéo vào `Hud Canvas`.
4. Kéo **component `HealthBarView` trên prefab asset** `HealthBarView.prefab` vào `Health Bar Prefab`. Trong prefab này, trường `Slider` đã được gán tới child Slider.
5. Nhấn **Play**. Script tạo Player instance tại điểm spawn, tạo health bar dưới Canvas và gọi `Bind` để UI nghe sự kiện từ **đúng Player instance vừa được tạo**.
6. Mở menu ngữ cảnh component `PrefabSpawnDemo` trong Inspector, chọn **Damage Player 30 (Play Mode)**. Nếu máu mặc định là 100, thanh máu về **70**. Chọn **Heal Player 20 (Play Mode)**, thanh máu lên **90**.

Đây là một luồng tạo instance **đồng bộ đơn giản** để học cơ chế prefab. Dự án sản xuất có thể cần quy trình spawn theo màn, animation, lưu trạng thái, tải prefab bất đồng bộ hoặc xử lý trạng thái đang tải. Nếu `Start()` tạo lại Player sau mỗi lần vào scene mà scene đã có Player, có thể sinh ra bản sao; hãy xác định rõ **đâu là chủ sở hữu việc spawn**.

## 8. Prefab Variant, Nested Prefab và Override

Prefab không chỉ giúp sao chép một cấu hình cố định. Unity còn cho phép kế thừa và ghép prefab để tái sử dụng có cấu trúc.

| Cơ chế | Ý nghĩa | Ví dụ theo vai trò |
| --- | --- | --- |
| **Prefab Instance** | Một bản dùng trong scene hoặc runtime từ prefab asset. | Ba vật phẩm hồi máu đặt ở ba vị trí. |
| **Instance Override** | Thuộc tính hoặc một số thay đổi cấu trúc trên instance khác với mẫu. | Vật phẩm tại khu cuối có `Heal Amount = 50` dù mẫu là 25. |
| **Prefab Variant** | Prefab asset dựa trên prefab khác, kế thừa cấu trúc và giữ các khác biệt. | `EnemyFast` dựa trên `EnemyBasic`, đổi tốc độ và sprite; `HealthPickupLarge` dựa trên `HealthPickup`. |
| **Nested Prefab** | Một prefab được đặt làm thành phần bên trong prefab khác. | Prefab `WeaponVisual` nằm trong prefab `EnemyWithWeapon`. |

### Ví dụ xây dựng prefab variant

1. Tạo `CharacterBase.prefab` chỉ gồm `Transform`, collider, `CharacterHealth` và child `Visual` được chia sẻ.
2. Trong Project, tạo **Prefab Variant** từ base để có `PlayerCharacter.prefab` và `EnemyBasic.prefab` (thao tác menu tùy phiên bản Unity).
3. Mở variant của Player trong Prefab Mode, thêm script điều khiển người chơi, điều chỉnh sprite và máu. Mở variant của Enemy, thêm script AI và đặt máu tối đa thấp hơn.
4. Chỉnh một thuộc tính chung ở prefab base, ví dụ vị trí mặc định của child `Visual`. Quan sát variant nhận thay đổi khi chúng không có override đối với thuộc tính đó.
5. Nếu variant đang override thuộc tính, sửa giá trị ở base có thể không thay giá trị hiệu lực của variant. Quyết định **giữ override** hay **Revert** một cách chủ đích.

Các lựa chọn **Apply** và **Revert** cần dùng đúng ngữ cảnh: Apply đưa thay đổi phù hợp từ instance lên prefab asset liên quan; Revert bỏ override của instance để dùng giá trị từ asset. Với nested prefab hoặc variant, có thể có nhiều cấp mẫu/nguồn áp dụng, nên hãy kiểm tra target trong giao diện Overrides trước khi xác nhận. Một lần Apply thiếu kiểm tra có thể tác động tới nhiều màn chơi đang sử dụng cùng asset.

### Khi nào dùng Nested Prefab?

Một nhân vật có vũ khí lắp ghép có thể chứa `WeaponSocket` và một instance `SwordVisual.prefab` làm con. Khi mẫu kiếm được chỉnh (material, âm thanh, mô hình), các nhân vật dùng prefab kiếm có thể nhận cập nhật. Nested prefab phù hợp khi một tập GameObject con **có ý nghĩa tái sử dụng độc lập**. Không nhất thiết tạo prefab con cho mọi GameObject trang trí nhỏ nếu nó không dùng lại hay không có vòng đời thiết kế riêng.

**Cảnh báo về liên kết biến thể:** cấu trúc kế thừa sâu, quá nhiều override và nested prefab nhiều cấp làm khó xác định giá trị cuối cùng. Nên ưu tiên một số cấp rõ ràng, đặt tên biến thể có nghĩa và rà soát Overrides khi thay đổi cấu trúc chung.

## 9. Tham chiếu trong prefab: điều gì được lưu, điều gì cần nối runtime?

Với Unity, việc serializing tham chiếu là yếu tố quyết định prefab hoạt động được ở nhiều scene.

| Tham chiếu | Có thể lưu trong prefab asset? | Ví dụ |
| --- | --- | --- |
| Asset trong Project | Có, nếu kiểu dữ liệu được Unity hỗ trợ. | `Sprite`, `AudioClip`, `Material`, prefab khác. |
| Component nằm **bên trong chính prefab** | Có; liên kết tới các đối tượng thuộc cấu trúc prefab được giữ. | `HealthBarView.slider` trỏ tới Slider child. |
| GameObject chỉ tồn tại trong **một scene cụ thể** | Không lưu cố định trực tiếp vào prefab asset như tham chiếu nội bộ thông thường. | `HealthBarView` asset trỏ thẳng tới Player instance của `Level01`. |
| Tham chiếu do mã tạo sau `Instantiate` | Cần nối từ runtime. | `bar.Bind(spawnedPlayerHealth)`. |
| Giá trị cấu hình được Unity serialize | Có, nếu là trường/kiểu được hỗ trợ. | Máu tối đa, heal amount, tốc độ di chuyển. |

Nếu kéo `Player` của scene vào trường dữ liệu của prefab asset mà Editor không cho phép hoặc liên kết không được giữ, đó là dấu hiệu đối tượng nằm ngoài phạm vi lưu trữ của asset. Cách đúng là **nối tham chiếu ở nơi biết instance thật**: bộ điều phối trong scene, script spawn, hoặc thông qua sự kiện đăng ký khi nhân vật xuất hiện.

Prefab instance **đã nằm trong một scene** có thể giữ một số tham chiếu tới các object cùng scene phù hợp qua Inspector; nhưng nếu UI, Player và Systems có thể được nạp/dỡ ở các scene khác nhau, hãy tránh giả định tham chiếu scene sẽ luôn tồn tại. Cần xử lý rõ `Bind`, `Unbind`, hủy đăng ký sự kiện và đổi nguồn dữ liệu khi chuyển scene.

### Vòng đời của instance và listener

Trong ví dụ `HealthBarView`, `Bind` dùng event `HealthChanged`; khi component bị tắt, `OnDisable` hủy đăng ký. Khi người chơi bị hủy và tạo lại, cần gán nguồn mới cho health bar. Nếu một UI đã được tạo cùng scene nhưng nhân vật bị thay thế, việc tham chiếu tới `CharacterHealth` cũ có thể không còn hợp lệ. Hệ thống spawn hoặc quản lý phiên chơi nên giữ trách nhiệm gọi `Bind(newHealth)` hoặc `Bind(null)` vào thời điểm chuyển đổi.

**Không lạm dụng `DontDestroyOnLoad`:** nếu hệ thống HUD sống qua nhiều level, có thể giữ Canvas ở scene UI được nạp additively hoặc dùng đối tượng persistent có chủ đích. Lưu cả HUD, Player và nhiều manager vào vùng persistent một cách thiếu quy ước dễ dẫn tới duplicate và tham chiếu cũ khi quay lại scene.

## 10. Tổ chức tài nguyên, hiệu năng và phát hành

Việc tạo prefab không tự tối ưu trò chơi. Mỗi instance có GameObject, component, callback `MonoBehaviour`, collider, renderer, animation và tham chiếu asset tương ứng. Nhiều instance có thể chia sẻ các asset như mesh, texture, sprite hoặc material, nhưng **logic và trạng thái runtime** vẫn có chi phí.

### Những điều cần đo và kiểm tra

- **CPU:** số component chạy `Update()`/`FixedUpdate()`, logic AI, spawn/despawn nhiều lần, chi phí xử lý va chạm và gọi sự kiện.
- **GPU:** số object được render, số material khác nhau, hiệu ứng/particle, độ phức tạp shader và khả năng batching/instancing phù hợp render pipeline.
- **Bộ nhớ:** texture, mesh, audio, animation và số instance; chú ý đỉnh bộ nhớ khi nạp scene additively hoặc tạo nhiều prefab trong cùng một frame.
- **GC/cấp phát:** tạo/hủy GameObject hoặc callback/closure liên tục có thể tạo áp lực cấp phát. Với vật phẩm, đạn hoặc hiệu ứng xuất hiện thường xuyên, cân nhắc **object pooling** và reset trạng thái trước khi tái dùng.
- **Build trên thiết bị đích:** input, UI anchor, tỷ lệ màn hình, thời gian frame và hành vi tải asset có thể khác Play Mode trong Editor.

### Object pooling có thay đổi thiết kế prefab không?

Prefab vẫn là **mẫu để tạo các object ban đầu**. Pool giữ một số instance ở trạng thái tạm không hoạt động, rồi bật lại khi cần thay vì tạo/hủy liên tục. Cách này phù hợp với đạn hoặc hiệu ứng xuất hiện dày đặc; không phải luôn cần cho một vật phẩm hiếm.

Khi pool một `HealthPickup2D`, bản demo hiện dùng `Destroy(gameObject)`, nên để dùng pool cần thay hành động tiêu thụ bằng trả instance về pool và **đảm bảo reset đúng trạng thái**. Tương tự, pool nhân vật có `CharacterHealth` cần khởi tạo lại máu mỗi lần spawn: `Awake()` chỉ chạy khi instance lần đầu được tạo, **không tự chạy lại mỗi lần `SetActive(true)`**. Đây là nguyên nhân phổ biến khiến enemy tái sử dụng có máu bằng 0 nếu không có quy trình reset rõ.

### Quản lý tài nguyên khi nạp bằng Addressables

Với prefab được quản lý bằng Addressables, việc lấy asset, instantiate và release handle tuân theo vòng đời của Addressables, khác với việc kéo prefab vào một trường Inspector rồi gọi `Instantiate` trực tiếp. Chỉ cần dùng cơ chế này khi nhu cầu tải nội dung, cập nhật hoặc ngân sách bộ nhớ thực sự đòi hỏi; với bài học cơ bản, tham chiếu prefab thông qua Inspector giúp hiểu rõ ownership trước khi thêm tầng quản lý asset.

## 11. Thực hành: một nhân vật, hai vật phẩm và một HUD dùng prefab

**Tình huống:** xây dựng scene mẫu 2D. Người chơi có **100 máu**, hai vật phẩm hồi **25** và **50** máu, một thanh máu hiển thị số máu của đúng Player instance đang xuất hiện. Bài tập tập trung vào cách tạo và kết nối prefab, không yêu cầu hệ điều khiển chuyển động hoàn chỉnh.

### Chuẩn bị

1. Tạo `PlayerCharacter.prefab` với root có tag `Player`, `CharacterHealth`, `Rigidbody2D`, collider 2D và visual. Với bài thử có thể đặt `Gravity Scale = 0` và giữ Rigidbody2D/collider hợp lệ; muốn tương tác bằng va chạm thì phải thực sự cho hai collider đi vào nhau trong Play Mode.
2. Tạo `HealthPickup.prefab` với `SpriteRenderer`, `CircleCollider2D` bật **Is Trigger**, và `HealthPickup2D`; đặt **Heal Amount = 25**. Tạo `HealthPickupLarge.prefab` dưới dạng variant, đổi Heal Amount thành **50** và dùng sprite hoặc màu dễ phân biệt.
3. Tạo `HealthBarView.prefab` trong Canvas mẫu: root có `RectTransform`, script `HealthBarView`; child có `Slider` và hình ảnh phù hợp. Gán Slider vào script trước khi tạo asset prefab.
4. Trong scene thử, tạo `Canvas`, `PlayerSpawnPoint`, `DemoController`; gắn `PrefabSpawnDemo` và nối các trường của nó bằng Inspector. Đặt hai vật phẩm bằng cách kéo prefab asset/variant vào scene tại hai vị trí khác nhau.
5. Nếu muốn điều khiển nhân vật tới vật phẩm, gắn thêm script di chuyển phù hợp dự án hoặc dùng cách thử đơn giản để cho collider của Player đi vào vùng vật phẩm khi đang ở Play Mode. Không kết luận trigger hoạt động chỉ vì hai sprite nhìn như chồng lên nhau ngoài Play Mode.

### Nhiệm vụ

1. Nhấn **Play**, xác nhận chỉ có **một** `PlayerCharacter` do `PrefabSpawnDemo` tạo và một `HealthBarView` xuất hiện dưới Canvas.
2. Gọi menu **Damage Player 30 (Play Mode)** trên `PrefabSpawnDemo`, xác nhận máu từ **100 xuống 70** và Slider cập nhật tương ứng.
3. Cho Player nhặt vật phẩm hồi **25**. Kỳ vọng máu **70 → 95**, vật phẩm đã nhặt biến mất, HUD thay đổi theo `HealthChanged`.
4. Tiếp tục nhặt vật phẩm hồi **50**. Kỳ vọng máu **95 → 100**, không phải 145, vì `CharacterHealth.Heal()` giới hạn tại `MaxHealth`.
5. Tắt GameObject chứa UI trong lúc Player có thể thay đổi máu; sau đó bật lại và kiểm tra `Refresh()` hiển thị giá trị mới. Giải thích vì sao listener có thể bỏ lỡ event khi bị tắt mà vẫn hiển thị đúng khi bật lại.
6. Sửa màu hoặc sprite của `HealthPickupLarge` và quan sát đây là **variant** hay chỉ là **instance override**. Thử thay đổi cấu hình chung ở prefab gốc và xem giá trị nào được kế thừa, giá trị nào đang override.
7. Thêm một `EnemyBasic` từ prefab nhân vật có `CharacterHealth` nhưng **không** gắn điều khiển Player và không gán tag `Player`. Trình bày phần component nào được dùng chung, phần nào khác nhau giữa Player và Enemy.
8. Nếu có môi trường build, kiểm tra trên nền tảng đích; quan sát kích thước/thứ tự UI và Profiler khi tạo nhiều vật phẩm hoặc chuyển scene.

### Kết quả tự đối chiếu

| Bước | Máu Player | Trạng thái UI/vật phẩm | Kiến thức được kiểm chứng |
| --- | ---: | --- | --- |
| Bắt đầu | 100/100 | Health bar được tạo và `Bind` tới Player. | Prefab asset → instance; liên kết runtime. |
| Gây 30 sát thương | 70/100 | Slider giảm đúng 70. | Event từ `CharacterHealth` tới UI. |
| Nhặt vật phẩm 25 | 95/100 | Pickup nhỏ bị tiêu thụ. | Prefab item có trigger và tham số riêng. |
| Nhặt vật phẩm 50 | 100/100 | Pickup lớn bị tiêu thụ, máu không vượt giới hạn. | Cùng mã dùng cho nhiều variant; logic đặt ở component health. |
| Tắt/bật HUD | Theo trạng thái hiện tại | Thanh máu đồng bộ lại khi bật. | Vòng đời listener và `Refresh`. |

**Điều kiện để bảng đúng:** `CharacterHealth.maxHealth = 100`, mỗi lần nhặt vật phẩm chỉ được xử lý một lần, hai vật phẩm có giá trị 25 và 50, không có nguồn gây sát thương/hồi phục khác trong lúc thử. Nếu prefab đã có override máu tối đa hoặc scene chứa thêm Player khác, kết quả có thể thay đổi; cần kiểm tra cấu hình thay vì sửa công thức.

### Câu hỏi tự kiểm tra

1. Vì sao ba GameObject cùng tạo từ `HealthPickup.prefab` có thể có vị trí khác nhau dù dùng chung mẫu?
2. Khi nào nên dùng **Prefab Variant** thay cho việc override riêng một instance trong scene?
3. Vì sao prefab asset `HealthBarView` không nên lưu tham chiếu trực tiếp tới Player của một scene cụ thể?
4. Khi gọi `Instantiate` từ prefab `PlayerCharacter`, `CharacterHealth.CurrentHealth` của mỗi instance có phải là cùng một biến dùng chung không?
5. Nếu slider không cập nhật sau khi tạo Player, cần kiểm tra những trường và bước nào?
6. Vì sao vật phẩm `HealthPickup2D` chỉ gọi `Heal()` mà không trực tiếp viết lại số máu trong HUD?
7. Nếu nhặt một vật phẩm có `AudioSource`, vì sao `Destroy(gameObject)` ngay lập tức có thể ảnh hưởng âm thanh?
8. Khi tái dùng nhân vật qua object pool, vì sao chỉ khởi tạo máu trong `Awake()` có thể không đủ?
9. Nếu thay prefab gốc khiến một số instance không đổi, nên kiểm tra điều gì trước khi cho rằng Unity không đồng bộ prefab?
10. Prefab có tự bảo đảm 500 kẻ địch chạy mượt trên điện thoại không? Cần đo những gì?

**Gợi ý trả lời:** (1) Mỗi instance có Transform và override riêng. (2) Khi cần một **loại** dùng lại ở nhiều nơi, ví dụ vật phẩm lớn. (3) Scene instance không phải phần nội bộ của prefab asset; cần `Bind` đúng instance runtime. (4) Không, trạng thái của component instance là riêng. (5) Kiểm tra `Slider`, Canvas, `HealthBarView`, `Bind`, `CharacterHealth` trên root và trạng thái UI. (6) Health sở hữu dữ liệu, UI chỉ hiển thị trạng thái đã được quản lý. (7) Nguồn âm trên GameObject bị hủy có thể bị ngắt; cần nguồn âm sống đủ lâu. (8) Pool bật/tắt instance cũ và `Awake()` không chạy lại mỗi lần bật. (9) Override và cấp prefab/variant đang sửa. (10) Không; cần đo CPU, GPU, bộ nhớ và các điểm tạo/hủy instance trên thiết bị đích.

## 12. Những lỗi thường gặp khi làm việc với prefab

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Kéo prefab vào scene nhưng không có hình ảnh | Thiếu renderer/sprite/material, camera không nhìn thấy, GameObject inactive. | Kiểm tra Visual và các component hiển thị, camera, layer và trạng thái active. |
| `GetComponent<CharacterHealth>()` trả về `null` | Script health ở child hoặc chưa gắn trên root prefab. | Đồng nhất cấu trúc prefab hoặc điều chỉnh API truy cập theo hierarchy thực tế. |
| Vật phẩm không kích hoạt `OnTriggerEnter2D` | Thiếu `Rigidbody2D`, chưa bật Is Trigger, layer/Collider2D/tag sai. | Kiểm tra đủ điều kiện Physics 2D và GameObject nhận callback. |
| UI prefab nằm sai vị trí hoặc biến mất | Được instantiate ngoài Canvas hoặc anchor/scale chưa phù hợp. | Tạo instance dưới Canvas với `Instantiate(prefab, canvas.transform, false)` và kiểm tra RectTransform. |
| Health bar luôn bằng 0 | Chưa gọi `Bind`, tham chiếu Slider bị thiếu hoặc mục tiêu bị hủy. | Gọi `Bind` sau khi spawn đúng Player; xác nhận Slider và vòng đời nhân vật. |
| Sửa prefab gốc nhưng một instance giữ giá trị cũ | Instance/variant có override riêng. | Kiểm tra Overrides, chọn Apply/Revert đúng nơi khi cần. |
| Có nhiều HUD hoặc Player sau mỗi lần vào scene | Mỗi scene/controller cùng spawn một bản; manager chưa xác định chủ sở hữu. | Thiết kế rõ quy trình spawn/unload và xử lý duplicate. |
| Âm thanh pickup không kịp phát hết | `AudioSource` thuộc GameObject vật phẩm bị hủy. | Dùng nguồn âm độc lập, xử lý hiệu ứng trước khi tiêu thụ hoặc giải pháp audio phù hợp. |
| Pool enemy có máu còn 0 khi tái xuất hiện | Chỉ reset trong `Awake()` khi tạo lần đầu. | Bổ sung phương thức reset/tái khởi tạo khi lấy instance từ pool. |
| Nhiều instance làm FPS giảm | Nhiều callback, collider, renderer, particle, cấp phát. | Dùng Profiler trên bản build, giảm công việc không cần thiết, cân nhắc pooling/batching. |

## Kết luận

Prefab là công cụ trọng tâm của Unity để **tổ chức và tái sử dụng GameObject theo vai trò**. Với nhân vật, prefab giữ hệ component điều khiển, trạng thái, vật lý và hình ảnh; với vật phẩm, prefab giữ cấu hình phần thưởng và điều kiện tương tác; với UI, prefab giữ cấu trúc trình bày và được nối với dữ liệu gameplay khi tạo instance. Dùng đúng prefab asset, variant, nested prefab và override giúp nhóm phát triển mở rộng nội dung nhất quán mà vẫn tùy chỉnh từng loại. Để prefab vận hành đúng trong sản phẩm thật, cần xác định chủ sở hữu của việc spawn, nối tham chiếu đúng scene/runtime, quản lý vòng đời event và pool, đồng thời đo tài nguyên và hiệu năng trên thiết bị đích.
