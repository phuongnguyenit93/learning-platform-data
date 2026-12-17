# Quản lý phạm vi truy cập, thuộc tính và tính đóng gói trong C# cho Unity

> **Chương:** C# cho Unity  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity; quản lý scene, GameObject, prefab; viết hành vi bằng C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **phạm vi biến** (*scope*) và **phạm vi truy cập** (*accessibility*) của class, field, method, property trong C#.
2. Chọn đúng `public`, `private`, `protected`, `internal`, `protected internal`, `private protected` cho mã gameplay và các lớp cơ sở.
3. Thiết kế **property** với `get`, `set`, `private set`, getter tính toán và phương thức cập nhật dữ liệu có kiểm tra điều kiện.
4. Giải thích vì sao **quyền truy cập của C# khác với cơ chế serialization và Inspector của Unity**, đặc biệt với `[SerializeField]`.
5. Viết `MonoBehaviour` bảo toàn trạng thái của nhân vật trước mã nguồn bên ngoài, đồng thời vẫn cho phép designer cấu hình trên prefab.

## 1. Vấn đề: một field `public` có thể làm hỏng luật chơi

Giả sử một nhân vật có 100 máu. Cách viết sau rất ngắn, nhưng bất kỳ script nào giữ tham chiếu đến `PlayerHealthUnsafe` đều có thể ghi một giá trị không hợp lệ:

```csharp
using UnityEngine;

public class PlayerHealthUnsafe : MonoBehaviour
{
    public int health = 100;
}
```

```csharp
// Trong một MonoBehaviour khác đã có tham chiếu tới player:
player.health = -200;  // Bỏ qua mọi luật về sát thương hoặc hồi máu.
player.health = 9999;  // Vượt giới hạn máu tối đa.
```

Vấn đề không nằm ở bản thân từ khóa `public`: **một thành phần đang cho phép thành phần khác tùy ý thay đổi trạng thái nội bộ**, khiến khó đảm bảo điều kiện `0 <= health <= maxHealth`. Khi game có hệ thống chiến đấu, hồi máu, UI, save/load, multiplayer hoặc nhiều prefab dùng chung script, lỗi này càng khó truy ra nguồn.

**Đóng gói (encapsulation)** là thiết kế trong đó đối tượng **giữ quyền kiểm soát dữ liệu của mình** và chỉ cung cấp các thao tác hợp lệ cho phần còn lại của trò chơi. Với ví dụ máu nhân vật:

- Cấu hình `maxHealth` được phép chỉnh trên Inspector nhưng không cho script bất kỳ sửa trực tiếp.
- Các script khác đọc `CurrentHealth` để hiển thị UI.
- Các script khác gọi `TakeDamage(amount)` hoặc `Heal(amount)` để thay đổi máu theo luật.
- Chính `PlayerHealth` kiểm tra giới hạn, xử lý trường hợp đã chết và phát sự kiện thay đổi trạng thái.

Trong C#, đóng gói thường sử dụng **access modifier + field riêng tư + property công khai có kiểm soát + method thể hiện hành động**.

## 2. Phân biệt scope, accessibility và lifetime

Ba khái niệm này thường bị nhầm:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Scope (phạm vi tên biến)** | Có thể nhắc đến tên biến ở đoạn mã nào? | Biến `damage` khai báo trong method chỉ tồn tại trong phạm vi block tương ứng. |
| **Accessibility (quyền truy cập)** | Mã bên ngoài class/assembly có được sử dụng thành viên này không? | `private int currentHealth` chỉ được mã trong class chứa nó truy cập trực tiếp. |
| **Lifetime (vòng đời)** | Dữ liệu tồn tại trong thời gian nào? | Field của một `MonoBehaviour` tồn tại cùng instance; biến local tồn tại trong lần thực thi method. |

Ví dụ:

```csharp
public class HitCalculator
{
    private int bonusDamage = 2; // Field: thuộc instance, chỉ class được truy cập.

    public int Calculate(int baseDamage)
    {
        int finalDamage = baseDamage + bonusDamage; // Biến local.
        return finalDamage;
    }
}
```

`bonusDamage` có **quyền truy cập `private`** nhưng vẫn tồn tại sau khi method `Calculate` kết thúc, miễn instance còn sống. `finalDamage` là **biến local** và không thể truy cập từ một method khác bằng tên đó. `private` không có nghĩa là “chỉ tồn tại tạm thời”; `public` không có nghĩa là “tồn tại mãi mãi”.

## 3. Access modifiers của C#

### 3.1. Bảng quyền truy cập

| Modifier | Có thể truy cập từ đâu? | Ứng dụng phù hợp |
| --- | --- | --- |
| `public` | Từ mọi mã có thể tham chiếu tới kiểu chứa thành viên. | API gameplay cần script khác gọi: `TakeDamage`, `CurrentHealth`, `IsDead`. |
| `private` | Trong kiểu khai báo (class/struct) chứa thành viên. | Field trạng thái, phương thức hỗ trợ và chi tiết cài đặt. |
| `protected` | Trong kiểu khai báo và các kiểu kế thừa nó. | Hook cho lớp con như `OnAttack`, `OnDestroyed`. |
| `internal` | Từ mã thuộc **cùng assembly**. | Các công cụ/hàm nội bộ của một assembly gameplay. |
| `protected internal` | Trong **cùng assembly hoặc** trong kiểu dẫn xuất ở assembly khác. | API mở rộng chỉ cho assembly hiện tại và các lớp con bên ngoài. |
| `private protected` | Trong kiểu khai báo hoặc kiểu dẫn xuất **cùng assembly**. | Hook dành riêng cho lớp con trong thư viện hiện tại. |

Hai từ khóa cuối là hai điều kiện khác nhau:

- `protected internal` là phép **HOẶC** (*same assembly* **OR** *derived type*).
- `private protected` là phép **VÀ** (*same assembly* **AND** *derived type*).

Không nhất thiết dùng cả sáu modifier trong một trò chơi. Phần lớn logic gameplay chỉ cần `private` để bảo vệ cài đặt, `public` cho giao diện cần gọi và `protected` khi thật sự thiết kế kế thừa.

**Quy tắc mặc định đáng nhớ:** Thành viên của `class` không ghi modifier thường là `private`; một kiểu đặt trực tiếp trong namespace mà không ghi modifier thường là `internal`. Nên **ghi rõ modifier** ở các API quan trọng để người đọc không phải suy đoán.

### 3.2. `internal` phụ thuộc assembly, không phụ thuộc namespace hoặc folder

Trong Unity, các script mặc định có thể được biên dịch vào những assembly định sẵn; khi tạo **Assembly Definition** (`.asmdef`), các script thuộc assembly riêng. Hai class nằm cùng namespace hoặc ở hai folder cạnh nhau **chưa chắc** được phép truy cập một thành viên `internal` nếu chúng thuộc hai assembly khác nhau.

```csharp
// Thuộc assembly Gameplay.Core theo cấu hình .asmdef.
internal static class DamageRules
{
    internal static int ClampDamage(int amount)
    {
        return Mathf.Max(0, amount);
    }
}
```

> Khi dùng đoạn mã trên trong file thật, thêm `using UnityEngine;` để truy cập `Mathf`.

Script trong assembly `Gameplay.UI` không thể mặc nhiên gọi `DamageRules.ClampDamage`, dù có thêm `using` hoặc cùng namespace. Nếu UI thật sự cần chức năng đó, hãy cân nhắc đưa chức năng cần thiết vào một API `public` của assembly được tham chiếu, thay vì biến mọi helper nội bộ thành công khai. Đối với test assembly, có thể cân nhắc cơ chế `InternalsVisibleTo` khi cấu hình phù hợp, nhưng không nên dùng chỉ để bỏ qua thiết kế ranh giới assembly.

### 3.3. Dùng `protected` cho khả năng mở rộng có chủ đích

Lớp cơ sở có thể công bố một **phương thức công khai** để áp dụng quy trình chung, đồng thời cho phép lớp con thay đổi một bước thông qua `protected`:

```csharp
using UnityEngine;

public abstract class BreakableObject : MonoBehaviour
{
    public void Break()
    {
        OnBroken();
    }

    protected abstract void OnBroken();
}

public sealed class WoodenCrate : BreakableObject
{
    protected override void OnBroken()
    {
        Destroy(gameObject);
    }
}
```

Trong dự án, hãy lưu `BreakableObject` và `WoodenCrate` vào các script tương ứng với tên class khi dùng làm component trên GameObject. Code khác chỉ cần gọi `Break()`; không cần biết mỗi vật thể xử lý bên trong ra sao. `protected` phù hợp khi **muốn hỗ trợ kế thừa**; đừng dùng nó chỉ vì “có thể một ngày sẽ cần”. Nếu không cần lớp con, ưu tiên `private`.

## 4. Field, property và phương thức: chọn đúng vai trò

### 4.1. Field là dữ liệu lưu trữ; property là giao diện truy cập

Field giữ trạng thái của instance. Property cung cấp cú pháp đọc/ghi giống field nhưng có thể giới hạn setter, kiểm tra giá trị hoặc tính dữ liệu từ trạng thái khác.

```csharp
public class CharacterProgress
{
    private int experience;

    // Chỉ đọc từ bên ngoài, chỉ class tự ghi.
    public int Experience
    {
        get { return experience; }
        private set { experience = value; }
    }

    public bool IsExperienced => Experience >= 100; // Property tính toán.

    public void GainExperience(int amount)
    {
        if (amount <= 0) return;
        Experience += amount;
    }
}
```

Từ bên ngoài:

```csharp
var progress = new CharacterProgress();
progress.GainExperience(20);             // Hợp lệ.
Debug.Log(progress.Experience);          // Đọc hợp lệ khi có using UnityEngine.
// progress.Experience = -50;             // Lỗi biên dịch: setter private.
```

Property `Experience` không thay thế nhu cầu kiểm tra luật chơi; nó chỉ ngăn bên ngoài gán trực tiếp. Method `GainExperience` thể hiện **một hành động có ý nghĩa**, dễ bổ sung log, âm thanh, achievement hoặc sự kiện sau này. Với lệnh có hiệu ứng phụ như trừ máu, phát đạn, đổi scene, gọi method thường rõ ràng hơn `set` property.

### 4.2. Các dạng property thường dùng

| Mẫu C# | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| `public int Score { get; private set; }` | Mọi nơi đọc; chỉ class chứa property gán. | Điểm số, máu hiện tại, trạng thái gameplay. |
| `public bool IsDead => CurrentHealth <= 0;` | Giá trị được tính mỗi khi đọc, không có setter. | Cờ trạng thái suy ra từ các field khác. |
| `public int Level { get; }` | Getter-only auto property; thường gán từ constructor hoặc phần khởi tạo hợp lệ. | Giá trị thiết lập một lần trong class C# thuần. |
| `public float Volume { get; set; }` | Mọi mã có thể đọc và gán, chưa kiểm tra dữ liệu. | Chỉ nên dùng khi không có ràng buộc hoặc có lớp kiểm soát khác. |
| `public float Volume { get => volume; set => volume = Mathf.Clamp01(value); }` | Setter có kiểm tra miền `[0, 1]`. | Cấu hình thay đổi qua **API C#**, cần chống giá trị vượt giới hạn. |

Với ví dụ `Volume` cuối, biến `volume` là field của class và `Mathf` cần namespace `UnityEngine`. Tránh xem property như một nơi luôn thực hiện tác vụ tốn thời gian: getter thường được gọi rất nhiều lần từ `Update`, UI hoặc profiler; getter nên nhanh, dễ dự đoán và không tự động thay đổi scene.

### 4.3. `private set` chưa chắc làm dữ liệu bất biến

```csharp
private readonly List<string> itemIds = new List<string>();
public List<string> ItemIds => itemIds;
```

Ngay cả khi không có setter, mã bên ngoài vẫn có thể gọi `ItemIds.Clear()` vì đang được trả về **một danh sách có thể chỉnh sửa**. Nếu muốn hạn chế sửa, cân nhắc công bố `IReadOnlyList<string>` hoặc một bản đọc độc lập, rồi đưa thao tác `AddItem`, `RemoveItem` qua method có kiểm tra. `IReadOnlyList<T>` chỉ hạn chế thao tác qua interface, không biến đối tượng gốc thành bất biến tuyệt đối nếu nơi khác vẫn giữ tham chiếu có thể chỉnh sửa.

Tương tự, `public Transform Target { get; private set; }` ngăn gán lại `Target` từ ngoài nhưng **không cấm** mã khác đổi `Target.position`. Đóng gói phụ thuộc vào toàn bộ API được phơi bày, không chỉ từ khóa `private`.

## 5. Unity Inspector và C# access modifier là hai cơ chế khác nhau

### 5.1. `[SerializeField] private` là mẫu phổ biến

Unity dùng **serialization** để lưu dữ liệu cấu hình của scene, prefab và `ScriptableObject`. Điều kiện field có được serialize phụ thuộc vào quy tắc của Unity, **không trùng hoàn toàn** với quyền truy cập C#.

```csharp
using UnityEngine;

public class ProjectileConfig : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 12f;
    [SerializeField] private GameObject impactPrefab;

    public float Speed => speed;
    public GameObject ImpactPrefab => impactPrefab;
}
```

Designer chỉnh `speed`, `impactPrefab` trên **Inspector của component hoặc prefab**. Script khác đọc `Speed` và `ImpactPrefab` qua getter, nhưng không thể ghi trực tiếp vào các field `private`. Đây là sự kết hợp có chủ đích: **cấu hình được trong Editor, API runtime có giới hạn**.

### 5.2. Bảng hành vi thường gặp

| Khai báo | Script khác ghi trực tiếp? | Có hiện trong Inspector mặc định? | Có được Unity serialize như field thông thường? |
| --- | --- | --- | --- |
| `public int score;` | Có | Thường có | Có, nếu kiểu dữ liệu và ngữ cảnh được hỗ trợ. |
| `[SerializeField] private int maxHealth;` | Không | Có | Có. |
| `private int currentHealth;` | Không | Không | Không, nếu thiếu thuộc tính serialize khác. |
| `public int CurrentHealth { get; private set; }` | Không | Không | Không mặc định; **property không phải field được Unity serialize**. |
| `[HideInInspector] public int counter;` | Có | Không | Thông thường vẫn có. |
| `[System.NonSerialized] public int runtimeCounter;` | Có | Không | Không. |
| `public static int total;` | Có qua tên kiểu | Không | Không theo quy tắc serialization field thông thường. |
| `public readonly int seed;` | Không sau lúc khởi tạo | Không | Không theo quy tắc serialization field thông thường. |

Điều kiện chung gồm: field không phải `static`, `const` hoặc `readonly`; có quyền `public` hoặc được đánh dấu `[SerializeField]`; kiểu dữ liệu thuộc những loại Unity hỗ trợ serialize. Unity hỗ trợ nhiều kiểu cơ bản, enum, `UnityEngine.Object` tham chiếu và một số lớp/struct được đánh dấu `[Serializable]`; **không mặc định serialize mọi kiểu .NET**, chẳng hạn `Dictionary<TKey, TValue>` thường cần cách biểu diễn khác hoặc cơ chế riêng. Một số kỹ thuật nâng cao như `[SerializeReference]` cho managed reference có quy tắc riêng.

**Đừng suy luận:** “Field `public` là để Inspector thấy” hoặc “property `public` sẽ hiển thị trong Inspector”. Nếu chỉ cần chỉnh giá trị trong Editor, dùng `[SerializeField] private` trước tiên; nếu cần mã khác sử dụng, tạo getter/method phù hợp. Dùng `public` vì đó là **hợp đồng API**, không phải mẹo để hiện field.

### 5.3. Inspector không đi qua property setter

Xét ví dụ:

```csharp
using UnityEngine;

public class AudioSetting : MonoBehaviour
{
    [SerializeField] private float volume = 0.5f;

    public float Volume
    {
        get { return volume; }
        set { volume = Mathf.Clamp01(value); }
    }

    private void OnValidate()
    {
        volume = Mathf.Clamp01(volume);
    }
}
```

- Gán `setting.Volume = 2f` bằng C# sẽ qua setter, kết quả là `1f`.
- Chỉnh **field `volume` trên Inspector** làm thay đổi dữ liệu serialized và **không gọi setter `Volume`**. Với component này, `OnValidate` giúp chuẩn hóa giá trị khi chỉnh trên Editor.
- `OnValidate` dành cho xác minh dữ liệu khi Editor nạp hoặc người dùng đổi giá trị; **không phải cơ chế bảo đảm mọi thay đổi trong bản build**. Đối với thay đổi runtime, vẫn cần kiểm tra trong setter/method, và với dữ liệu cấu hình quan trọng nên kiểm tra khi khởi tạo (`Awake`, v.v.).
- Các attribute như `[Range]`, `[Min]`, `[Tooltip]`, `[Header]` chủ yếu hỗ trợ người chỉnh Inspector; không thay thế kiểm tra dữ liệu trong code gameplay.

Vì `OnValidate` có thể được gọi nhiều lần trong quá trình Unity quản lý dữ liệu Editor, chỉ nên đặt ở đó các thao tác kiểm tra/chỉnh cấu hình đơn giản. Không dùng nó làm nơi tạo GameObject, gọi dịch vụ mạng hoặc thực hiện logic gameplay phức tạp.

### 5.4. Scene, prefab, `ScriptableObject` và vòng đời dữ liệu

- **Prefab/scene:** giá trị của field được Unity serialize trở thành một phần dữ liệu được lưu. Đổi giá trị một field `private [SerializeField]` trên prefab có tác động đến instance của prefab tùy theo override, dù code ngoài class không được sửa trực tiếp.
- **Runtime state:** biến như `CurrentHealth` có thể được khởi tạo khi `Awake` chạy; nó không cần là dữ liệu của prefab. Nếu muốn lưu game giữa các lần mở, phải có cơ chế save/load riêng thay vì dựa vào property tự động tồn tại sau khi thoát game.
- **`ScriptableObject`:** thích hợp cho dữ liệu cấu hình dùng chung (ví dụ chỉ số vũ khí). Tuy nhiên `ScriptableObject` là asset tham chiếu: sửa trực tiếp một asset dùng chung trong Play Mode/Editor có thể gây ảnh hưởng ngoài ý muốn. Có thể sao chép dữ liệu cần thay đổi sang instance runtime.
- **Đổi tên field đã serialize:** có thể làm dữ liệu prefab/scene cũ không ánh xạ sang field mới. Khi refactor, xem xét `[FormerlySerializedAs]` với namespace `UnityEngine.Serialization`, đồng thời thử mở prefab/scene và xác nhận dữ liệu được giữ đúng.

## 6. Ví dụ hoàn chỉnh: component máu có tính đóng gói

Thiết kế dưới đây áp dụng cho nhân vật dùng GameObject và `MonoBehaviour`. Giá trị `maxHealth` do designer cấu hình; `CurrentHealth` chỉ được thay đổi bởi phương thức hợp lệ của chính component. UI, script nhận va chạm hoặc hệ thống chiến đấu có thể đọc trạng thái và gọi hành động công khai.

Tạo file **`PlayerHealth.cs`**:

```csharp
using System;
using UnityEngine;

public sealed class PlayerHealth : MonoBehaviour
{
    // Cấu hình prefab: Inspector nhìn thấy, script bên ngoài không được ghi.
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int MaxHealth => maxHealth;
    public int CurrentHealth { get; private set; }
    public bool IsDead => CurrentHealth <= 0;

    // Code ngoài class được đăng ký/hủy đăng ký, không được tự Invoke.
    public event Action<int> HealthChanged;

    private void Awake()
    {
        // Kiểm tra thêm khi chạy vì Inspector không phải nơi duy nhất có dữ liệu.
        maxHealth = Mathf.Max(1, maxHealth);
        CurrentHealth = maxHealth;
    }

    private void OnValidate()
    {
        maxHealth = Mathf.Max(1, maxHealth);
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || IsDead) return;

        SetHealth(CurrentHealth - amount);
    }

    public void Heal(int amount)
    {
        if (amount <= 0 || IsDead) return;

        // Giới hạn phần được hồi trước khi cộng, tránh tràn số nguyên.
        int missingHealth = maxHealth - CurrentHealth;
        int healedAmount = Mathf.Min(amount, missingHealth);
        SetHealth(CurrentHealth + healedAmount);
    }

    public void RestoreFullHealth()
    {
        // Là thao tác riêng cho respawn/reset, có thể hồi từ trạng thái chết.
        SetHealth(maxHealth);
    }

    private void SetHealth(int candidate)
    {
        int next = Mathf.Clamp(candidate, 0, maxHealth);
        if (next == CurrentHealth) return;

        CurrentHealth = next;
        HealthChanged?.Invoke(CurrentHealth);
    }
}
```

**Vì sao cấu trúc này bảo vệ được trạng thái?**

1. `maxHealth` là `private` có `[SerializeField]`: prefab được cấu hình trong Editor nhưng script khác không gán tùy tiện.
2. `CurrentHealth` là **property đọc công khai, ghi riêng tư**, không bị chỉnh trực tiếp bởi hệ thống UI/chiến đấu.
3. `TakeDamage` và `Heal` từ chối tham số âm hoặc bằng 0. `Heal` ở đây không hồi sinh nhân vật đã chết; luật hồi sinh được đặt thành phương thức `RestoreFullHealth` riêng.
4. `SetHealth` là `private`, thống nhất giới hạn `[0, maxHealth]` và chỉ phát `HealthChanged` khi giá trị thực sự thay đổi. Dùng `event` thay vì public delegate field ngăn code bên ngoài trực tiếp gọi hoặc gán đè toàn bộ danh sách subscriber.
5. `Awake` khởi tạo runtime health; `OnValidate` giúp giữ cấu hình Inspector hợp lệ. Nếu game cần **đổi `maxHealth` trong runtime**, phải thêm một method riêng cập nhật cả giới hạn và `CurrentHealth` nhất quán; không sửa field bằng phản chiếu hoặc đường vòng Inspector.

Tạo file **`DamageDemo.cs`** cho một GameObject khác và kéo reference `playerHealth` trong Inspector:

```csharp
using UnityEngine;

public sealed class DamageDemo : MonoBehaviour
{
    [SerializeField] private PlayerHealth playerHealth;

    private void Start()
    {
        if (playerHealth == null) return;

        Debug.Log($"Trước hit: {playerHealth.CurrentHealth}/{playerHealth.MaxHealth}");
        playerHealth.TakeDamage(25);
        Debug.Log($"Sau hit: {playerHealth.CurrentHealth}/{playerHealth.MaxHealth}");

        // playerHealth.CurrentHealth = -10; // Lỗi biên dịch: private set.
        // playerHealth.maxHealth = -10;      // Lỗi biên dịch: field private.
    }
}
```

Với `maxHealth = 100`, kết quả mong đợi khi `Start` chạy là `100/100`, sau đó `75/100`. `Start` được dùng để đọc trạng thái đã khởi tạo trong `Awake`; không nên giả định thứ tự `Awake` giữa mọi component khi không thiết lập rõ luồng khởi tạo.

Nếu UI cần cập nhật khi máu đổi, nó có thể đăng ký `playerHealth.HealthChanged += OnHealthChanged` và hủy đăng ký bằng `-=` khi không còn theo dõi component. Khi dùng `OnEnable`/`OnDisable`, xử lý việc reference có thể rỗng hoặc bị hủy theo vòng đời GameObject; UI cũng cần đọc giá trị hiện tại ban đầu vì sự kiện chỉ phát khi máu **thay đổi**.

### Tự thử trên Unity Editor

1. Tạo GameObject `Player` và gắn `PlayerHealth`; đặt **Max Health** là `80` trên Inspector.
2. Tạo GameObject `Test` gắn `DamageDemo`; kéo `Player` vào trường `Player Health`.
3. Nhấn Play, quan sát Console: máu ban đầu `80/80`, sau hit `55/80`.
4. Trong `DamageDemo`, thử bỏ dấu comment ở một phép gán trái phép cho `CurrentHealth`/`maxHealth`, quan sát **lỗi compile**; sau đó hoàn tác để dự án build được.
5. Thử gọi `TakeDamage(-5)`, `TakeDamage(1000)`, `Heal(10)`, `RestoreFullHealth()` theo thứ tự trong script thử. Dự đoán máu sau từng lệnh, sau đó đối chiếu log thực tế.

Đây là kiểm tra logic nhỏ trong Editor. Khi dùng component cho game thật, vẫn cần thử trên các prefab và **player build trên nền tảng đích** để bảo đảm hành vi không phụ thuộc cách khởi tạo hoặc cấu hình chỉ tồn tại trong Editor.

## 7. Ranh giới thiết kế API giữa các thành phần Unity

| Thành phần | Dữ liệu nên giữ riêng | Giao diện nên công bố | Lỗi thiết kế cần tránh |
| --- | --- | --- | --- |
| `PlayerHealth` | Máu hiện tại, giới hạn, luật hồi máu/chết | `CurrentHealth`, `TakeDamage`, `Heal`, sự kiện thay đổi | Cho UI/AI sửa trực tiếp `currentHealth`. |
| `WeaponController` | Thời gian hồi chiêu, số đạn, trạng thái reload | `CanFire`, `TryFire()`, `Reload()` | Cho script khác gán `cooldown = -1` để bỏ qua luật. |
| `Inventory` | Danh sách item, giới hạn slot | `TryAddItem`, `RemoveItem`, danh sách chỉ đọc | Trả ra `List<T>` mutable để ai cũng `Clear()`. |
| `AudioController` | Mixer group, âm lượng gốc, trạng thái playback | `PlaySfx`, `SetVolume` có kiểm tra | Để script bên ngoài tùy tiện thay đổi toàn bộ AudioSource trên prefab. |
| `GameFlow` | Trạng thái chuyển scene, tiến độ load | `RequestSceneChange`, `CurrentState` | Để nhiều nơi tự gọi logic load cùng lúc, không kiểm soát chuyển trạng thái. |

**Không cần biến mọi field thành property công khai.** Một field chỉ được dùng trong class và không cần theo dõi bên ngoài nên cứ giữ `private`. Một thao tác liên quan luật chơi nên có tên method diễn đạt ý định, thay vì để mọi script truy cập trực tiếp dữ liệu.

Các `MonoBehaviour` hay giao tiếp qua **component reference**, `GetComponent<T>()`, sự kiện hoặc interface. Chọn `public` cho API mà hệ thống khác thực sự cần. Một API nhỏ, ổn định giúp thay prefab, thay implementation hoặc chuyển một phần logic sang assembly khác mà ít ảnh hưởng mã gọi.

## 8. Lỗi phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Field `private` không hiện Inspector | Chưa có `[SerializeField]`, không phải kiểu Unity hỗ trợ serialize, hoặc field là `static`/`readonly`. | Kiểm tra thuộc tính và kiểu field; không vội đổi thành `public`. |
| Property `public` không hiện Inspector | Unity mặc định serialize **field**, không tự serialize property. | Dùng `[SerializeField] private` backing field và property getter. |
| Chỉnh Inspector nhưng setter không chạy | Inspector cập nhật serialized field trực tiếp. | Chuẩn hóa đơn giản trong `OnValidate`; luôn kiểm tra thêm trong API runtime. |
| Method trong assembly khác không truy cập `internal` | `.asmdef` tạo ranh giới assembly. | Xem cấu hình assembly và tham chiếu; thiết kế lại API công khai nếu thật sự cần. |
| Lớp con không sửa được field `private` của lớp cha | `private` chỉ cho phép class chứa thành viên truy cập. | Cung cấp `protected` hook có chủ đích hoặc method công khai phù hợp, không mở toàn bộ trạng thái. |
| Getter chỉ đọc nhưng danh sách vẫn bị sửa | Getter trả về cùng instance mutable. | Dùng giao diện đọc hoặc bản sao/readonly wrapper; thao tác sửa qua method riêng. |
| Prefab mất dữ liệu sau khi đổi tên field | Tên field serialized đã thay đổi khi refactor. | Xem `[FormerlySerializedAs]`, kiểm tra prefab/scene và dữ liệu override. |
| Script thay đổi trạng thái nhưng UI không cập nhật | Đường thay đổi bỏ qua method phát sự kiện hoặc UI chưa subscribe. | Gom cập nhật trong method riêng; đăng ký/hủy event đúng vòng đời và đọc trạng thái ban đầu. |

**Lưu ý về giới hạn bảo vệ:** Access modifier giúp **kiểm soát hợp đồng truy cập khi viết và biên dịch C#**, không phải một hàng rào bảo mật chống mọi hình thức chỉnh sửa bằng reflection, serialization hay công cụ debug. Luật gameplay và dữ liệu đến từ mạng, save file hoặc SDK bên ngoài vẫn cần được kiểm tra tại ranh giới nhận dữ liệu.

## 9. Bài tập tự luyện

### Bài 1 — Dự đoán quyền truy cập và Inspector

Xét component:

```csharp
using UnityEngine;

public class PlayerStats : MonoBehaviour
{
    [SerializeField] private int baseAttack = 10;
    public int BonusAttack { get; private set; }
    private int totalHits;

    public int TotalAttack => baseAttack + BonusAttack;

    public void AddBonus(int amount)
    {
        if (amount > 0) BonusAttack += amount;
    }
}
```

Hãy xác định: (a) field/property nào có thể chỉnh trực tiếp bằng Inspector mặc định; (b) thành viên nào một script khác có thể **đọc**; (c) thành viên nào script khác có thể **gán**; (d) vì sao `TotalAttack` không cần field riêng.

### Bài 2 — Sửa component đạn dược

Code ban đầu:

```csharp
public class GunAmmo
{
    public int bullets = 30;
    public int capacity = 30;
}
```

Yêu cầu refactor:

1. `capacity` phải lớn hơn 0; `bullets` luôn nằm trong `[0, capacity]`.
2. Mã bên ngoài **đọc** số đạn, không được tự gán số âm hoặc vượt sức chứa.
3. Có method `TryFire()` trả `bool`: trừ một viên khi còn đạn, `false` nếu hết đạn.
4. Có `Reload()` đưa số đạn về sức chứa tối đa.
5. Nêu sự khác nhau nếu chuyển `GunAmmo` thành `MonoBehaviour` và cần chỉnh `capacity` trên prefab.

### Bài 3 — Lựa chọn modifier khi tách assembly

Một nhóm có hai assembly `Game.Combat` và `Game.UI`. Class `CombatFormula` chỉ hỗ trợ tính toán bên trong `Game.Combat`; UI chỉ cần hiển thị `CurrentHealth`. Hãy chỉ ra modifier nên dùng cho `CombatFormula`, `CurrentHealth` và `SetHealth`, giải thích vì sao UI không nên gọi trực tiếp công thức hoặc sửa máu của nhân vật.

### Gợi ý tự đối chiếu (đọc sau khi làm)

**Bài 1:** Inspector mặc định hiển thị `baseAttack`; `BonusAttack` và `TotalAttack` là property nên không mặc định hiển thị. Mã ngoài class có thể đọc `BonusAttack`, `TotalAttack` và gọi `AddBonus`, nhưng không thể gán `BonusAttack` hay truy cập trực tiếp `baseAttack` và `totalHits`. `TotalAttack` được tính từ dữ liệu khác, tránh lưu hai phiên bản dễ lệch nhau.

**Bài 2:** Một lời giải C# thuần:

```csharp
public class GunAmmo
{
    private readonly int capacity;
    public int Bullets { get; private set; }
    public int Capacity => capacity;

    public GunAmmo(int capacity)
    {
        this.capacity = capacity > 0 ? capacity : 1;
        Bullets = this.capacity;
    }

    public bool TryFire()
    {
        if (Bullets <= 0) return false;
        Bullets--;
        return true;
    }

    public void Reload()
    {
        Bullets = capacity;
    }
}
```

Khi chuyển thành `MonoBehaviour`, không dùng constructor tham số để cấu hình component theo cách thông thường; có thể dùng `[SerializeField, Min(1)] private int capacity = 30`, kiểm tra giá trị trong `Awake`/`OnValidate`, rồi khởi tạo `Bullets` khi chạy.

**Bài 3:** `CombatFormula` có thể là `internal` nếu chỉ dùng trong assembly `Game.Combat`. `CurrentHealth` có thể là `public` property chỉ đọc với `private set`; `SetHealth` để `private`. `Game.UI` nhận trạng thái qua API công khai của component hoặc event, giảm phụ thuộc vào thuật toán combat và giữ luật chơi ở một nơi.

## 10. Checklist khi viết một `MonoBehaviour`

- [ ] Dữ liệu nội bộ mặc định dùng `private`; chỉ mở API khi có bên ngoài thật sự cần.
- [ ] Field chỉnh từ Inspector nhưng không muốn script khác ghi dùng `[SerializeField] private`.
- [ ] Trạng thái runtime công bố qua property chỉ đọc hoặc method truy vấn.
- [ ] Thao tác đổi trạng thái đi qua method có tên rõ và kiểm tra bất biến.
- [ ] Đã phân biệt setter C# với serialization/Inspector; không phụ thuộc `OnValidate` để bảo vệ bản build.
- [ ] Nếu dùng `.asmdef`, đã xét ranh giới assembly đối với `internal` và phụ thuộc giữa các module.
- [ ] Getter không vô tình trả về collection mutable hoặc mở quyền thay đổi tham chiếu Unity ngoài dự kiến.
- [ ] Đã thử giá trị biên (âm, 0, vượt giới hạn), prefab/scene và các lối gọi từ component khác.

**Điểm cần nhớ:** `public`/`private` mô tả **ai được dùng API C#**; `[SerializeField]` mô tả **dữ liệu nào Unity có thể lưu và chỉnh trên Inspector**; property và method xác định **cách trạng thái được đọc hoặc thay đổi hợp lệ**. Khi tách bạch ba việc này, các GameObject và prefab có thể phối hợp mà không dễ phá vỡ luật gameplay.

## Tài liệu tham khảo

- [Microsoft Learn — Access Modifiers (C#)](https://learn.microsoft.com/en-us/dotnet/csharp/programming-guide/classes-and-structs/access-modifiers): các mức truy cập trong class và assembly.
- [Microsoft Learn — Properties (C#)](https://learn.microsoft.com/en-us/dotnet/csharp/programming-guide/classes-and-structs/properties): getter, setter và đóng gói.
- [Unity Manual — Script serialization](https://docs.unity3d.com/Manual/script-Serialization.html): điều kiện để field được Unity serialize.
- [Unity Scripting API — SerializeField](https://docs.unity3d.com/ScriptReference/SerializeField.html): hiển thị và lưu field `private` trên Inspector.
- [Unity Scripting API — MonoBehaviour.OnValidate](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnValidate.html): kiểm tra giá trị khi chỉnh trong Editor.
- [Unity Manual — Assembly definitions](https://docs.unity3d.com/Manual/assembly-definitions-intro.html): tổ chức assembly và ranh giới phụ thuộc trong dự án Unity.

> Các chi tiết hỗ trợ phiên bản ngôn ngữ C# và serialization có thể thay đổi theo phiên bản Unity. Khi phát triển game thực tế, hãy kiểm chứng trên phiên bản Editor, nền tảng và cấu hình build mà dự án đang sử dụng.
