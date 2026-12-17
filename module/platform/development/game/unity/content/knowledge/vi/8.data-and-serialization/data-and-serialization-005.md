# Quản lý bản sao dữ liệu và tránh sửa asset ngoài ý muốn lúc chạy trong Unity

> **Chương:** Dữ liệu và serialization  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; viết hành vi bằng C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **asset dùng chung**, **instance trong scene**, **trạng thái runtime** và **dữ liệu cần lưu thành save game**.
2. Giải thích khác biệt giữa **copy giá trị**, **copy tham chiếu**, **shallow copy** và **deep copy** trong C# và Unity serialization.
3. Sử dụng `ScriptableObject` làm nguồn cấu hình và khởi tạo trạng thái riêng cho từng GameObject mà không vô tình sửa asset.
4. Biết khi nào `Instantiate` một `ScriptableObject` hoặc dữ liệu Unity khác tạo **bản sao runtime**, khi nào những asset được tham chiếu bên trong bản sao vẫn dùng chung.
5. Tránh sửa nhầm `Renderer.sharedMaterial`, `MeshFilter.sharedMesh` và những tài nguyên dùng chung; chọn cách cập nhật per-instance phù hợp.
6. Dọn bản sao runtime đúng vòng đời, thiết kế object pool và kiểm chứng khác biệt giữa Editor, Play Mode, prefab instance và player build.

## 1. Một thay đổi của enemy có thể làm cả trò chơi thay đổi

Giả sử game có 20 kẻ địch dùng cùng asset `EnemyStats.asset` với `maxHealth = 100` và `moveSpeed = 3`. Khi một enemy nhặt vật phẩm tăng tốc, lập trình viên viết:

```csharp
// Ví dụ SAI: stats là ScriptableObject dùng chung.
stats.moveSpeed += 1f;
```

Nếu `stats` trỏ trực tiếp tới **asset dùng chung** và field có thể sửa, lệnh này thay đổi chính object cấu hình mà các enemy khác đang tham chiếu. Những enemy đọc `stats.moveSpeed` ở lần tiếp theo có thể cùng nhận tốc độ mới. Trong Unity Editor, thay đổi lên một số asset khi Play còn có nguy cơ để lại dữ liệu chỉnh sửa ngoài ý muốn sau khi dừng chơi.

Lỗi xuất phát từ việc đồng nhất ba vai trò:

- **Cấu hình gốc (template/config):** giá trị thiết kế tái sử dụng, ví dụ máu tối đa hoặc tốc độ cơ bản.
- **Trạng thái runtime:** giá trị thay đổi riêng theo từng enemy, ví dụ máu hiện tại, tốc độ sau buff, mục tiêu AI.
- **Dữ liệu lưu game (save data):** thông tin cần tồn tại sau khi thoát trò chơi, ví dụ cấp độ, vị trí hồi sinh hoặc vật phẩm đã sở hữu.

Ba loại dữ liệu có thể liên quan nhau nhưng **không nên có cùng một quyền sở hữu hoặc cùng một vòng đời**. Asset cấu hình dùng để tạo trạng thái ban đầu; mỗi instance quản lý trạng thái riêng; save system ghi dữ liệu cần duy trì giữa các phiên chơi.

```mermaid
flowchart TD
    A["EnemyStats.asset<br/>Cấu hình dùng chung"] --> B["Enemy_01<br/>Runtime state riêng"]
    A --> C["Enemy_02<br/>Runtime state riêng"]
    A --> D["Enemy_03<br/>Runtime state riêng"]
    B --> E["Save DTO khi cần lưu"]
    C --> F["Save DTO khi cần lưu"]
    D --> G["Save DTO khi cần lưu"]
```

Các mũi tên từ asset sang runtime state biểu diễn thao tác **đọc/copy dữ liệu có chủ đích**. Chúng không có nghĩa mọi dữ liệu tham chiếu sâu bên trong đều được clone tự động.

## 2. Bản sao giá trị và bản sao tham chiếu trong C#

### 2.1. Value type và reference type

| Loại | Ví dụ | Khi gán sang biến khác |
| --- | --- | --- |
| **Value type** | `int`, `float`, `bool`, `enum`, một `struct` | Sao chép giá trị của biến; thay đổi biến đích không đổi biến nguồn. |
| **Reference type** | `class`, `List<T>`, mảng, `ScriptableObject`, `Material`, `GameObject` | Sao chép **tham chiếu** tới cùng đối tượng; thay đổi đối tượng qua một biến có thể được biến khác nhìn thấy. |
| **Struct chứa reference** | `struct` có field `List<int>` | Phần struct được sao chép theo giá trị, nhưng field danh sách vẫn trỏ tới cùng list nếu không clone riêng. |

Ví dụ C# thuần:

```csharp
int healthA = 100;
int healthB = healthA;
healthB = 40;
// healthA vẫn là 100.

var inventoryA = new System.Collections.Generic.List<string> { "Sword" };
var inventoryB = inventoryA;
inventoryB.Add("Potion");
// inventoryA cũng chứa "Potion": hai biến trỏ tới cùng List.
```

`new List<string>(inventoryA)` tạo **List mới**, nhưng nếu phần tử của list là object mutable, các phần tử ấy vẫn có thể được chia sẻ tham chiếu giữa hai danh sách.

### 2.2. Shallow copy so với deep copy

**Shallow copy** tạo một lớp vỏ object hoặc container mới nhưng **không tự sao chép mọi object được tham chiếu bên trong**. **Deep copy** tạo các bản sao độc lập cho những dữ liệu con có thể thay đổi mà nghiệp vụ yêu cầu tách biệt.

Ví dụ inventory chứa `ItemStack` là một class mutable:

```csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class ItemStack
{
    public string itemId;
    public int quantity;
}

[Serializable]
public sealed class InventorySnapshot
{
    public List<ItemStack> items = new List<ItemStack>();

    public InventorySnapshot DeepCopy()
    {
        var copy = new InventorySnapshot();

        foreach (ItemStack item in items)
        {
            if (item == null) continue;

            copy.items.Add(new ItemStack
            {
                itemId = item.itemId,
                quantity = item.quantity
            });
        }

        return copy;
    }
}
```

Khi gọi `DeepCopy`, mỗi `ItemStack` nhận một instance mới; thay đổi `quantity` trong snapshot mới không sửa instance ở snapshot gốc. Ở ví dụ này `itemId` là `string` (kiểu bất biến về nội dung trong C#), nên việc giữ cùng chuỗi không làm mất tính độc lập của giá trị.

Nếu `ItemStack` còn chứa một `List<Modifier>`, mảng byte, dictionary hoặc object mutable khác, cần định nghĩa rõ những phần nào cũng phải clone. Nếu nó chứa một tham chiếu tới **asset icon `Sprite`**, thông thường không cần nhân bản sprite chỉ để độc lập hóa số lượng item.

**Không có một lệnh clone chung tự hiểu mọi luật sở hữu.** Cần quyết định phần dữ liệu nào được phép dùng chung và phần nào phải độc lập.

## 3. Unity serialization không đồng nghĩa với deep copy ở runtime

Unity dùng hệ thống serialization để lưu dữ liệu của scene, prefab, `ScriptableObject` và một số đối tượng có thể serialize. Field `public` hoặc `private` có `[SerializeField]` có thể được lưu nếu kiểu và ngữ cảnh đáp ứng quy tắc của Unity. **Property C# thông thường không tự được Unity serialize.**

Những điều quan trọng:

| Dữ liệu | Cách Unity thường xử lý | Điều dễ hiểu sai |
| --- | --- | --- |
| `[SerializeField] int count` | Lưu giá trị số trong owner tương ứng. | Sửa `count` trên một component không đồng nghĩa sửa số của mọi instance. |
| `[Serializable] class Stats` đặt trực tiếp trong một field serialized | Theo cơ chế mặc định, dữ liệu của class thường được **serialize inline theo giá trị** trong owner. | Cơ chế lưu asset khác với việc hai biến C# runtime cùng giữ reference tới object đó. |
| `[SerializeReference]` với managed object | Có thể giữ cấu trúc tham chiếu/polymorphism trong phạm vi owner được serialize theo quy tắc managed reference. | Không tự tạo cơ chế chia sẻ một managed object toàn cục giữa các `UnityEngine.Object` khác nhau. |
| Field `ScriptableObject` / `Material` / `Sprite` / `AudioClip` | Thường lưu **tham chiếu tới Unity asset**. | Hai prefab/component trỏ cùng asset không tự có hai asset độc lập. |
| `Dictionary<TKey, TValue>` | Không thuộc nhóm Unity serializer hỗ trợ trực tiếp theo cơ chế field thông thường. | Chỉ thêm `[SerializeField]` không bảo đảm dictionary được lưu như mong đợi. |
| `static`, `readonly` hoặc `const` | Không được Unity serialize như field thông thường. | Giá trị static sống theo quy tắc runtime/domain, không phải prefab instance. |

Phân biệt hai thời điểm:

1. **Khi Unity lưu/nạp dữ liệu:** serializer chuyển dữ liệu đã hỗ trợ thành biểu diễn của scene/prefab/asset rồi phục hồi.
2. **Khi mã C# đang chạy:** phép gán một reference vẫn là phép gán reference; Unity serialization không tự can thiệp để tạo một bản sao mỗi lần bạn truyền object.

Ví dụ: hai component cùng trỏ tới một `ScriptableObject` trong Inspector sẽ tiếp tục dùng chung asset trừ khi script tạo bản sao có chủ đích. Ngược lại, hai prefab instance có thể có những field `int` riêng, vì Unity tạo instance và phục hồi dữ liệu cho từng component.

### 3.1. Dữ liệu nào được ghi xuống disk?

Không nên đồng nhất **serialization của Unity** với **save game**:

- Scene và prefab asset được lưu trong project ở thời điểm làm nội dung.
- `ScriptableObject` asset là dữ liệu tạo bởi người phát triển; nó không tự trở thành cơ chế lưu trạng thái người chơi giữa các lần mở game.
- Các component runtime được `Instantiate` và state C# của chúng tồn tại trong bộ nhớ theo vòng đời game.
- Trạng thái người chơi cần tồn tại sau khi thoát game phải được ghi qua cơ chế lưu riêng: ví dụ file JSON/binary phù hợp, `PlayerPrefs` cho thiết lập đơn giản, hoặc dịch vụ lưu cloud. Khi dùng file, kiểm soát đường dẫn lưu, phiên bản schema và xử lý dữ liệu lỗi.

Trong **player build**, thay đổi object asset trong bộ nhớ không có nghĩa Unity ghi lại nội dung đóng gói của build. Trong **Editor**, sửa asset khi đang Play có thể có hậu quả lưu lại hoặc bị đánh dấu dirty tùy thao tác/hệ thống; vì vậy **không lấy Stop Play làm cơ chế hoàn nguyên an toàn cho asset**.

## 4. Cách an toàn phổ biến: asset cấu hình chỉ để đọc, state nằm ở từng GameObject

Ví dụ game action có nhiều enemy dùng chung thông số nhưng nhận sát thương độc lập. Một `ScriptableObject` cung cấp giá trị thiết kế; mỗi `MonoBehaviour` tự tạo runtime state từ giá trị ấy.

### 4.1. `EnemyStatsConfig.cs` — nguồn cấu hình dùng chung

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "EnemyStatsConfig",
    menuName = "GAME_UNITY/Enemy Stats Config")]
public sealed class EnemyStatsConfig : ScriptableObject
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField, Min(0f)] private float baseMoveSpeed = 3f;
    [SerializeField] private AudioClip hitSound;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public float BaseMoveSpeed => Mathf.Max(0f, baseMoveSpeed);
    public AudioClip HitSound => hitSound;
}
```

Trong Editor:

1. Tạo script và để Unity biên dịch.
2. Mở **Assets > Create > GAME_UNITY > Enemy Stats Config** để tạo asset.
3. Đặt tên ví dụ `EnemyGruntStats.asset`, sửa `Max Health = 100` và `Base Move Speed = 3`.
4. Các prefab enemy có thể kéo cùng asset vào field cấu hình của component.

Các property chỉ có getter giúp mã gameplay **không thể sửa qua API công khai** của config. Đây là một ranh giới thực dụng, không phải hàng rào bảo mật tuyệt đối trước reflection hay các công cụ của Editor; hãy giữ quy ước rằng asset này chỉ chứa **cấu hình**.

### 4.2. `EnemyActor.cs` — tạo state riêng trong `Awake`

```csharp
using UnityEngine;

public sealed class EnemyActor : MonoBehaviour
{
    [SerializeField] private EnemyStatsConfig statsConfig;

    private int currentHealth;
    private float currentMoveSpeed;

    public int CurrentHealth => currentHealth;
    public float CurrentMoveSpeed => currentMoveSpeed;

    private void Awake()
    {
        if (statsConfig == null)
        {
            Debug.LogError("EnemyActor chưa được gán Stats Config.", this);
            enabled = false;
            return;
        }

        // Copy dữ liệu giá trị: mỗi enemy có state độc lập.
        currentHealth = statsConfig.MaxHealth;
        currentMoveSpeed = statsConfig.BaseMoveSpeed;
    }

    public void TakeDamage(int amount)
    {
        if (!enabled || amount <= 0 || currentHealth <= 0) return;
        currentHealth = Mathf.Max(0, currentHealth - amount);
    }

    public void SetSpeedMultiplier(float multiplier)
    {
        if (!enabled || statsConfig == null) return;

        // Ví dụ cho phép multiplier hữu hạn trong [0, 5].
        if (float.IsNaN(multiplier) || float.IsInfinity(multiplier))
            return;

        currentMoveSpeed =
            statsConfig.BaseMoveSpeed * Mathf.Clamp(multiplier, 0f, 5f);
    }
}
```

Hành vi cần hiểu:

- `statsConfig` vẫn là **tham chiếu tới một asset dùng chung**.
- `currentHealth` và `currentMoveSpeed` là **field giá trị của riêng `EnemyActor`**. Một enemy bị trúng đòn không làm giảm máu của enemy khác.
- Buff thay đổi `currentMoveSpeed` mà **không ghi** ngược `statsConfig.BaseMoveSpeed`.
- Audio clip dùng chung có thể được đọc từ `statsConfig.HitSound`; không cần clone âm thanh chỉ vì hai enemy cùng phát một sound.
- Ví dụ ở trên chỉ minh họa vòng đời một lần. Khi dùng **object pooling**, `Awake` không chạy lại mỗi lần spawn; cần phương thức reset state như `ResetForSpawn()` sau khi pool cấp/khởi động lại instance.

**Giới hạn của mẫu:** vì actor sao chép primitive trong `Awake`, nếu designer thay asset trong lúc Play thì `currentHealth` đang chạy **không tự thay đổi**; đó thường là hành vi mong muốn đối với state. Nếu game cần thay cân bằng động, hãy thiết kế sự kiện hoặc hành động `ApplyNewConfig` rõ ràng, kèm luật giữ/đổi phần trăm máu.

### 4.3. Vì sao không dùng `maxHealth` từ asset làm nơi chứa máu hiện tại?

Hai khái niệm có vòng đời khác nhau:

| Dữ liệu | Chủ sở hữu | Thời điểm thay đổi | Có nên nằm trong asset dùng chung? |
| --- | --- | --- | --- |
| Máu tối đa mặc định của loại enemy | Designer/asset `EnemyStatsConfig` | Khi cân bằng game hoặc tạo biến thể | **Có**, là cấu hình. |
| Máu hiện tại của `Enemy_01` | Instance `EnemyActor` | Khi nhận sát thương/hồi máu | **Không**. |
| Buff tốc độ của `Enemy_01` | Instance hoặc hệ thống hiệu ứng theo session | Khi nhận/hết buff | **Không**. |
| Âm thanh trúng đòn chung | Asset `AudioClip` | Thay khi sản xuất nội dung | **Có**, tham chiếu dùng chung. |
| Máu được lưu khi tải lại save | Dữ liệu save riêng của phiên game | Khi save/load | **Không** ghi ngược asset thiết kế. |

## 5. Khi nào nên clone `ScriptableObject` lúc chạy?

Mẫu ở phần trước giữ nguyên cấu hình và copy giá trị cần thay đổi vào field của component. Trong một số hệ thống, code đã được thiết kế để vận hành trực tiếp trên một cấu trúc dữ liệu dạng `ScriptableObject` có nhiều field. Khi đó có thể tạo **bản sao trong bộ nhớ** bằng `Instantiate(configAsset)`, sửa bản sao và hủy khi hết vòng đời.

### 5.1. Ví dụ clone có kiểm soát

Tạo `WeaponTuning.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(menuName = "GAME_UNITY/Weapon Tuning")]
public sealed class WeaponTuning : ScriptableObject
{
    [SerializeField, Min(1)] private int magazineSize = 30;
    [SerializeField] private AudioClip fireClip;

    public int MagazineSize => magazineSize;
    public AudioClip FireClip => fireClip;

    public void SetMagazineSize(int size)
    {
        magazineSize = Mathf.Max(1, size);
    }
}
```

Tạo `WeaponRuntimeTuning.cs`:

```csharp
using UnityEngine;

public sealed class WeaponRuntimeTuning : MonoBehaviour
{
    [SerializeField] private WeaponTuning template;

    private WeaponTuning ownedCopy;

    public int MagazineSize =>
        ownedCopy != null ? ownedCopy.MagazineSize : 0;

    private void Awake()
    {
        if (template == null)
        {
            Debug.LogError("Thiếu Weapon Tuning template.", this);
            enabled = false;
            return;
        }

        // Clone ScriptableObject: không ghi vào template asset.
        ownedCopy = Instantiate(template);
    }

    public void UpgradeMagazine(int extraSlots)
    {
        if (ownedCopy == null || extraSlots <= 0) return;

        // Tránh tràn int khi cộng số lượng lớn.
        int maxExtra = int.MaxValue - ownedCopy.MagazineSize;
        int safeExtra = Mathf.Min(extraSlots, maxExtra);
        ownedCopy.SetMagazineSize(ownedCopy.MagazineSize + safeExtra);
    }

    private void OnDestroy()
    {
        if (ownedCopy != null)
        {
            Destroy(ownedCopy);
            ownedCopy = null;
        }
    }
}
```

Mỗi `WeaponRuntimeTuning` tự có `ownedCopy`; gọi `UpgradeMagazine` trên vũ khí A không tăng `MagazineSize` của template hoặc vũ khí B. Khi GameObject kết thúc vòng đời, bản sao `ScriptableObject` được hủy bằng `Destroy` để tránh giữ object runtime không cần thiết.

**Quan trọng:** `Instantiate(template)` tạo một object `ScriptableObject` mới, nhưng **không phải deep clone toàn bộ graph các `UnityEngine.Object` được tham chiếu**. Trong ví dụ trên, `ownedCopy.FireClip` vẫn có thể trỏ tới **cùng `AudioClip`** như template; điều này thường đúng vì âm thanh được dùng chung. Nếu template chứa reference tới `Material`, `Texture2D` hoặc một `ScriptableObject` con mutable, muốn chỉnh chúng độc lập thì phải thiết kế cách clone/ownership riêng.

### 5.2. Không phải lúc nào clone asset cũng là lựa chọn tốt nhất

| Trường hợp | Giải pháp thường phù hợp |
| --- | --- |
| Chỉ có máu hiện tại, stamina, buff tốc độ, đạn | Copy primitive/struct cần thiết vào **runtime state** của `MonoBehaviour` hoặc class C# thuần. |
| Cần cấu trúc Unity object mutable giống config nhưng độc lập | Clone `ScriptableObject` bằng `Instantiate`, giữ reference owned và `Destroy` đúng vòng đời. |
| Nhiều entity dùng chung dữ liệu chỉ đọc | Giữ **một asset cấu hình**, không clone không cần thiết. |
| Có danh sách mutable và nested class | Viết phương thức deep copy phù hợp với nghiệp vụ. |
| Item có icon `Sprite` và mã ID | Copy số lượng/trạng thái; giữ reference asset icon dùng chung. |
| Cần lưu trạng thái sau khi thoát | Chuyển sang **save DTO** và ghi bằng hệ thống lưu riêng. |

Clone `ScriptableObject` cho hàng nghìn đối tượng có thể tốn allocation, bộ nhớ và thời gian tạo/hủy. Nếu chỉ cần hai con số, một class/struct runtime thường đơn giản và nhẹ hơn. Hãy dùng Profiler/Memory Profiler trên thiết bị đích khi số lượng object lớn.

## 6. Prefab Asset, Prefab Instance và dữ liệu runtime

Prefab lưu cấu trúc GameObject, component và các field được serialize. Nhiều prefab instance có:

1. **Các component instance riêng** như `EnemyActor`, `Rigidbody` và `Transform`.
2. **Các field primitive riêng** sau khi được khởi tạo/nạp.
3. **Tham chiếu tới asset dùng chung** như `Material`, `Sprite`, `AudioClip`, `ScriptableObject` khi field được gán cùng asset.

```text
Enemy.prefab
└── EnemyActor.statsConfig --------┐
                                  │
Enemy_A (instance)                │
└── EnemyActor.statsConfig --------+--> EnemyStatsConfig.asset
    currentHealth = 35            │    maxHealth = 100
                                  │
Enemy_B (instance)                │
└── EnemyActor.statsConfig --------┘
    currentHealth = 80
```

Trong scene, chỉnh `maxHealth` qua tham chiếu `ScriptableObject` có nghĩa đang chỉnh **asset config** nếu thực hiện trên chính asset. Nếu muốn enemy A có max health khác, có thể:

- Đặt một field cấu hình riêng trên prefab instance để tạo **override**;
- Cấp một `EnemyStatsConfig` asset khác cho enemy A;
- Sử dụng **Prefab Variant** cho một loại enemy được dùng lại nhiều lần;
- Truyền tham số vào runtime state qua factory/spawner.

Chọn cách nào phụ thuộc điểm khác biệt là **giá trị thiết kế dùng lại**, **giá trị riêng trong scene**, hay **trạng thái phát sinh trong lúc chạy**. Không biến một asset chung thành nơi chứa state cá thể vì muốn tránh tạo thêm field.

### 6.1. Clone prefab không clone mọi asset con

`Instantiate(enemyPrefab)` tạo các GameObject/component thuộc prefab instance mới, nhưng các trường tham chiếu tới asset ngoài prefab (như material, audio clip, stats config) thường **vẫn trỏ cùng asset**. Tương tự, Addressables có thể tải một asset dùng chung cho nhiều consumer; việc nhận asset handle không đồng nghĩa nhận bản sao độc lập.

Muốn tạo nhiều enemy độc lập, phần cần độc lập là **trạng thái gameplay**, không nhất thiết là mọi model, texture hay audio clip. Chia sẻ resource nặng là một đặc điểm quan trọng giúp game sử dụng bộ nhớ hiệu quả.

## 7. Cạm bẫy với Material: `sharedMaterial` và `material`

### 7.1. Vì sao đổi màu một enemy làm tất cả đổi màu?

`Renderer.sharedMaterial` cho phép truy cập **material được chia sẻ**. Nếu nhiều renderer dùng cùng material asset, thay đổi trực tiếp material đó có thể tác động đến những đối tượng khác; trong Editor thay đổi còn có nguy cơ ảnh hưởng asset được lưu.

```csharp
// Ví dụ SAI: có thể thay đổi material dùng chung.
renderer.sharedMaterial.color = Color.red;
```

`renderer.material` thường cung cấp một **bản instance của material** cho renderer (Unity có thể tự tạo copy khi truy cập lần đầu nếu material đang được chia sẻ). Điều này tiện khi muốn đổi property riêng nhưng có thể tạo allocation, mất sharing, tăng số material runtime và cần quản lý hủy copy do code tạo hoặc khiến engine tạo.

```csharp
// Ví dụ dùng khi thật sự cần một material instance riêng:
Material ownedMaterial = renderer.material;
ownedMaterial.color = Color.red;
// Cần thiết kế cách sở hữu/hủy material instance khi hết vòng đời.
```

Không gọi `renderer.material` mỗi frame chỉ để đọc nhanh một property nếu không có lý do, vì có thể kích hoạt tạo bản sao và làm khó quản lý tài nguyên. Với renderer có nhiều material slot, phải xem cả API `materials`/`sharedMaterials` và vị trí slot.

### 7.2. Đổi thuộc tính per-renderer bằng `MaterialPropertyBlock`

Nếu mục tiêu chỉ là đổi màu từng enemy nhưng vẫn dùng material asset chung, có thể sử dụng `MaterialPropertyBlock`:

```csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class EnemyTint : MonoBehaviour
{
    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    private Renderer targetRenderer;
    private MaterialPropertyBlock block;

    private void Awake()
    {
        targetRenderer = GetComponent<Renderer>();
        block = new MaterialPropertyBlock();
    }

    public void SetTint(Color tint)
    {
        if (targetRenderer == null || block == null) return;

        targetRenderer.GetPropertyBlock(block);
        block.SetColor(BaseColorId, tint);
        targetRenderer.SetPropertyBlock(block);
    }
}
```

Trong ví dụ, `_BaseColor` phù hợp với nhiều shader URP Lit; shader khác có thể dùng `_Color` hoặc tên property riêng. **Phải kiểm tra shader thực tế** và chọn property đúng.

`MaterialPropertyBlock` có thể giúp tránh clone material per-instance khi đổi property. Tuy nhiên nó cũng có trade-off: với các shader/pipeline hỗ trợ **SRP Batcher**, dùng property block có thể khiến renderer không đi theo đường batching đó. Không coi property block luôn nhanh hơn `Material` instance; hãy so sánh **CPU render, batching, draw calls và GPU** trong pipeline/thiết bị đích.

Nếu dùng object pool, khi trả enemy về pool phải **reset** tint/property block theo chính sách sở hữu, nếu không enemy mới có thể xuất hiện với màu của lượt spawn trước. Nếu nhiều hệ thống cùng sửa property block trên một renderer, cần thống nhất trách nhiệm cập nhật để không ghi đè property của nhau.

## 8. Cạm bẫy với Mesh, Texture và resource khác

### 8.1. `sharedMesh` và bản sao mesh

`MeshFilter.sharedMesh` truy cập mesh được dùng chung, có thể là imported asset. Sửa trực tiếp `vertices`, `triangles` hoặc dữ liệu mesh trên `sharedMesh` khi mesh đó còn được nhiều object tham chiếu có thể thay đổi đồng loạt, và trong Editor có nguy cơ ảnh hưởng asset nguồn.

`MeshFilter.mesh` có hành vi tạo/lấy mesh riêng cho instance trong những trường hợp nhất định; không nên dùng nó như một property đọc vô hại khi không cần clone.

Khi thực sự cần biến dạng một mesh cho **một** GameObject, có thể clone tường minh:

```csharp
using UnityEngine;

[RequireComponent(typeof(MeshFilter))]
public sealed class RuntimeMeshOwner : MonoBehaviour
{
    private MeshFilter meshFilter;
    private Mesh ownedMesh;

    private void Awake()
    {
        meshFilter = GetComponent<MeshFilter>();
        Mesh source = meshFilter.sharedMesh;

        if (source == null)
        {
            Debug.LogError("MeshFilter chưa có source mesh.", this);
            enabled = false;
            return;
        }

        ownedMesh = Instantiate(source);
        meshFilter.sharedMesh = ownedMesh;
    }

    // Các thay đổi vertices, UV hoặc triangles phải làm trên ownedMesh.
    // Nếu thay đổi hình học, cập nhật bounds/normals/collider khi phù hợp.

    private void OnDestroy()
    {
        if (ownedMesh != null)
        {
            Destroy(ownedMesh);
            ownedMesh = null;
        }
    }
}
```

Mẫu này tạo quyền sở hữu rõ: một GameObject giữ `ownedMesh` và hủy nó khi GameObject bị hủy. Trong sản phẩm thật, nếu dùng `MeshCollider`, skinning hoặc hệ thống dựng hình riêng, phải đồng bộ dữ liệu hình học/physics tương ứng. Không làm biến dạng imported mesh asset để giả lập trạng thái riêng của một nhân vật.

### 8.2. Texture, AnimationClip, AudioClip

Các asset này thường được **chia sẻ có chủ đích** để tránh lặp bộ nhớ. Một số thao tác sửa texture runtime yêu cầu texture readable/writable và có thể phải tạo bản sao; chi phí RAM/CPU/GPU cần đo. Đừng clone texture hoặc clip chỉ vì cần thay chỉ số gameplay; hãy tách state khỏi tài nguyên hình ảnh/âm thanh.

Ví dụ thay màu UI, lượng đạn hay volume cá nhân thường nên thao tác bằng trạng thái riêng, tham số shader/UI/AudioMixer thích hợp, thay vì sửa source texture hoặc `AudioClip`. Nếu cần tạo nội dung procedural thật sự, thiết kế quy trình tạo, đặt quyền sở hữu và giải phóng runtime asset riêng.

### 8.3. Asset được tải bằng Addressables/AssetBundles

Load một asset và phân phối reference cho nhiều component không mặc nhiên tạo bản sao độc lập. Nếu một consumer thay đổi object dùng chung, consumer khác có thể nhìn thấy thay đổi trong bộ nhớ.

Đối với Addressables, hệ thống còn có **handle/reference counting**. Phải phân biệt:

- Tải một asset dùng chung và dùng reference của nó.
- Instantiate prefab thành những GameObject riêng.
- Tạo bản sao `ScriptableObject`/material/mesh có quyền sở hữu riêng.
- Release handle của asset/instance theo API tương ứng, không tự `Destroy` một asset đang được hệ thống quản lý chia sẻ.

Khi có nhiều người cùng sử dụng asset, việc release quá sớm hoặc quên release đều có thể gây lỗi/lãng phí bộ nhớ. Cơ chế chi tiết phụ thuộc cách dự án tải và instantiate; cần kiểm tra tài liệu phiên bản package Addressables đang dùng.

## 9. Vòng đời của bản sao và object pool

### 9.1. Một lần `Awake` không bằng một lần spawn

Trong object pool, enemy được tạo một lần rồi bật/tắt hoặc tái sử dụng nhiều lần. `Awake` thường chỉ xảy ra khi component được tạo/lần đầu nạp, **không chạy lại sau mỗi lần bật**. Nếu chỉ đặt `currentHealth = stats.MaxHealth` trong `Awake`, enemy có thể quay lại game với máu thấp của lượt trước.

Mẫu hoạt động:

```text
Tạo instance lần đầu:
  Awake -> cấp reference/config và khởi tạo cơ bản

Spawn lần 1:
  ResetForSpawn -> gắn session -> SetActive(true) -> gameplay

Despawn:
  ngắt đăng ký event -> reset hiệu ứng/tác vụ -> SetActive(false)

Spawn lần 2:
  ResetForSpawn -> gắn session mới -> SetActive(true) -> gameplay
```

Các bước có thể đổi thứ tự tùy prefab; đặc biệt `OnEnable` trên prefab active có thể chạy **trước** khi factory kịp gọi `Initialize` sau `Instantiate`. Nếu `OnEnable` cần dữ liệu session, thiết kế factory/prefab cho phép inject trước khi logic sử dụng. Không để getter tự tìm hoặc tạo session ngầm chỉ để sửa lỗi thứ tự.

Ví dụ reset rõ ý định:

```csharp
public void ResetForSpawn()
{
    if (statsConfig == null) return;

    currentHealth = statsConfig.MaxHealth;
    currentMoveSpeed = statsConfig.BaseMoveSpeed;
    // Đồng thời reset các trạng thái buff, mục tiêu, VFX hoặc timer khi có.
}
```

Đây là method **minh họa thêm vào `EnemyActor`** ở phần 4, nơi các field đã tồn tại; không phải script standalone. Factory/pool phải gọi ở thời điểm trạng thái sẵn sàng và before gameplay. Nếu runtime clone `ScriptableObject` cần dùng lại qua nhiều lần spawn, cần quyết định **reset dữ liệu trên clone** hay **Destroy và Instantiate clone mới** mỗi lượt. Tránh clone lại vô hạn mà không giải phóng.

### 9.2. Quy tắc sở hữu và cleanup

| Tài nguyên | Ai sở hữu? | Khi nào giải phóng/reset? |
| --- | --- | --- |
| `EnemyStatsConfig.asset` dùng chung | Asset/project/loader | Không `Destroy` từ mỗi enemy. |
| Field `currentHealth`, `currentMoveSpeed` | `EnemyActor` | Reset khi spawn hoặc tạo session mới. |
| `Instantiate(template)` của `ScriptableObject` | Component/factory tạo bản sao | `Destroy` khi kết thúc ownership; nếu pool giữ lâu thì có chính sách reset. |
| Material/mesh clone riêng | Component/render system tạo bản sao | `Destroy` khi không còn sử dụng; tránh tạo trong mỗi `Update`. |
| Asset handle Addressables | Hệ thống đã load/giữ handle | Release theo vòng đời và API của Addressables, không release thay cho consumer khác. |
| Event/subscription | Đối tượng đăng ký | Unsubscribe khi hết thời gian cần lắng nghe hoặc trước khi trả pool/hủy. |

Nên định nghĩa **mỗi runtime clone có đúng một chủ thể chịu trách nhiệm cleanup**. Nếu hai component cùng nghĩ mình “sở hữu” một clone và cùng hủy, hệ thống có thể gặp reference hỏng; nếu không ai sở hữu, tài nguyên có thể tồn tại quá lâu.

## 10. Editor, Play Mode và các cách làm bẩn asset

### 10.1. Phân biệt các ngữ cảnh thay đổi

| Hành động | Kết quả dự kiến | Điều cần thận trọng |
| --- | --- | --- |
| Sửa field cấu hình trong Inspector của `ScriptableObject` asset ở Edit Mode | Thay đổi asset thiết kế. | Có thể ảnh hưởng tất cả prefab/scene dùng asset. |
| Code Play Mode sửa trực tiếp field của asset được tham chiếu | Thay đổi object asset trong bộ nhớ mà nhiều consumer cùng dùng. | Trong Editor có thể ảnh hưởng dữ liệu asset; đừng tin Stop Play chắc chắn undo. |
| Code Play Mode sửa field primitive runtime trên `MonoBehaviour` instance | Đổi trạng thái riêng của instance đó. | Thường không được tự lưu thành save game; pool cần reset. |
| Code `Instantiate(configAsset)` rồi sửa clone | Thay đổi clone trong bộ nhớ. | Reference con có thể vẫn dùng chung; phải dọn clone. |
| Sửa prefab instance ngoài Play Mode | Có thể tạo override trên instance. | Phân biệt với sửa Prefab Asset hoặc Apply override. |
| `Renderer.sharedMaterial` hoặc `MeshFilter.sharedMesh` bị mutate | Có thể làm thay đổi tài nguyên dùng chung. | Đặc biệt rủi ro trong Editor và ở nhiều instance. |

### 10.2. Enter Play Mode Options và static state

Unity Editor cho phép cấu hình **Enter Play Mode Options**, trong đó có việc bỏ Domain Reload hoặc Scene Reload. Khi Domain Reload bị bỏ, `static` field/event có thể giữ dữ liệu qua nhiều lần vào Play Mode. Đây là một loại **trạng thái dùng chung khác** với asset `ScriptableObject`, nhưng có thể tạo triệu chứng tương tự: chỉ enemy đầu tiên bị sai, lần Play thứ hai bị cộng buff gấp đôi, event phát trùng.

Một giá trị static cần reset theo phiên có thể dùng:

```csharp
using UnityEngine;

public static class RuntimeSessionCounters
{
    public static int SpawnedEnemies;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatics()
    {
        SpawnedEnemies = 0;
    }
}
```

Với static event, phải hủy subscriber đúng vòng đời và reset event theo cấu trúc bạn sở hữu; chỉ reset counter không giải quyết được đăng ký trùng. Không lấy static state làm thay thế cho save game, và không dùng `OnValidate` như cơ chế bảo vệ dữ liệu runtime.

### 10.3. Không dùng API Editor để “lưu buff”

Một số editor utility như `EditorUtility.SetDirty` hoặc `AssetDatabase.SaveAssets` phục vụ thao tác asset trong **Unity Editor**, không phải cơ chế lưu tiến trình người chơi trong player build. Không sử dụng chúng trong mã gameplay để ghi lại thay đổi máu, đạn, buff hoặc inventory của người chơi.

Nếu người chơi cần tiếp tục game ở lần mở sau, chuyển runtime state thành **save data** đơn giản, xác định schema, version, storage và logic tải lại. Không cố lưu state cá thể vào prefab hoặc ScriptableObject asset dùng chung.

## 11. Thiết kế save data tách khỏi asset cấu hình

Một model lưu game tối thiểu có thể giữ ID cấu hình và các giá trị state:

```csharp
using System;

[Serializable]
public sealed class EnemySaveData
{
    public string enemyId;
    public string configId;
    public int currentHealth;
    public float positionX;
    public float positionY;
    public float positionZ;
}
```

`configId` là một khóa nghiệp vụ ổn định để tra cấu hình cần nạp; nó không nhất thiết là đường dẫn file/`InstanceID` runtime của Unity. Khi load:

1. Kiểm tra save data hợp lệ, schema/version và các giá trị đầu vào.
2. Tra `configId` để lấy đúng asset cấu hình (qua registry/Addressables/cơ chế riêng).
3. Tạo prefab instance tương ứng, cấp asset cấu hình.
4. Khởi tạo runtime state từ cấu hình, sau đó **áp dụng dữ liệu save** bằng API có kiểm tra giới hạn.
5. Khôi phục vị trí/scene và các tham chiếu gameplay theo thứ tự khởi tạo của dự án.

Ví dụ không cần serialize trực tiếp một `GameObject` hoặc `ScriptableObject` vào JSON để giữ tiến trình người chơi. Các `UnityEngine.Object` thường phải được định danh/tra cứu lại theo hệ thống asset của game.

`JsonUtility` của Unity hỗ trợ nhiều cấu trúc field được Unity serialize, nhưng không phải serializer .NET tổng quát cho mọi collection/polymorphism; chỉ lưu những cấu trúc được hỗ trợ và kiểm tra dữ liệu trước khi dùng. Không dùng `JsonUtility` như “deep clone thần kỳ”: các field/kiểu không được Unity serialize có thể bị bỏ qua, và reference asset có thể cần xử lý riêng.

## 12. Quy trình kiểm tra không sửa asset ngoài ý muốn

### Bước 1 — Xác định ai sở hữu từng dữ liệu

Lập bảng cho từng nhóm: cấu hình thiết kế, object runtime, asset texture/material, clone do script tạo, dữ liệu save. Đánh dấu ai được ghi và ai chỉ đọc. Với biến mutable được nhiều component giữ reference, hỏi “nếu A đổi, B có nhìn thấy không?”.

### Bước 2 — Chụp baseline ở Edit Mode

Ghi các giá trị `EnemyStatsConfig.asset`, material/mesh, prefab override, số enemy trong scene và bản Unity. Dùng version control để xem trước/sau những asset quan trọng. Không cần tạo file snapshot ngoài bài tập; trong quy trình thực tế có thể dùng Git hoặc công cụ diff của nhóm.

### Bước 3 — Tạo ít nhất hai instance dùng chung một asset

Tạo `Enemy_A` và `Enemy_B` đều trỏ `EnemyStatsConfig.asset`, nhưng có `currentHealth` độc lập. Chạy Play, gây sát thương cho A và buff tốc độ cho B. Kiểm tra A/B chỉ đổi state riêng, trong khi asset config vẫn giữ giá trị gốc.

### Bước 4 — Kiểm tra material và bản sao `ScriptableObject`

Cho hai renderer dùng chung material. Đổi tint bằng API per-instance đã chọn, xác nhận đối tượng còn lại và material asset không đổi. Tạo hai `WeaponRuntimeTuning` từ cùng template; nâng magazine của A, xác nhận B và template giữ giá trị gốc.

### Bước 5 — Test vòng đời và môi trường

Thử spawn/despawn nhiều lần qua pool; reload scene; Play/Stop liên tiếp; chạy với thiết lập Domain Reload mà dự án hỗ trợ. Đừng bỏ qua kiểm tra asset trong Editor **sau khi dừng Play**. Nếu có clone material/mesh/SO, dùng Memory Profiler để tìm object còn tồn tại ngoài dự kiến.

### Bước 6 — Build trên thiết bị đích

Build scene nhỏ lên Android/iOS/PC hoặc nền tảng phát hành thực. Xác nhận dữ liệu của nhiều instance độc lập, không có exception khi khởi tạo/cleanup, dung lượng bộ nhớ và frame time trong ngân sách. Chỉ Play Mode trong Editor không chứng minh được tình trạng memory khi chạy lâu trên máy yếu.

### Ma trận kiểm thử gợi ý

| Thử nghiệm | Kết quả đúng | Dấu hiệu lỗi |
| --- | --- | --- |
| A và B dùng chung `EnemyStatsConfig.asset`; gây 30 damage cho A | Chỉ `A.CurrentHealth` giảm 30; B và asset không đổi. | B hoặc asset cũng bị trừ máu. |
| Tăng tốc A bằng buff, giữ B nguyên | A có `currentMoveSpeed` riêng; B đọc base config. | B đổi tốc độ do code sửa config. |
| A/B cùng template `WeaponTuning`; upgrade A | Chỉ `A.MagazineSize` tăng. | B hoặc template cũng tăng. |
| Đổi tint một Renderer | Renderer khác và material asset giữ nguyên. | Tất cả object cùng đổi màu. |
| Despawn rồi respawn enemy từ pool | State/hiệu ứng theo lượt được reset đúng. | Enemy giữ máu thấp hoặc màu của lượt trước. |
| Play/Stop liên tiếp trong Editor | Asset config không bị ghi nhầm; static event không tích lũy. | Lần Play sau sai dù không đổi code. |
| Build chạy lâu trên thiết bị đích | Clone được giải phóng/reset, RAM ổn định trong giới hạn. | Bộ nhớ tăng liên tục sau mỗi spawn/despawn. |

## 13. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Buff một enemy khiến enemy khác mạnh lên | Các enemy dùng chung `ScriptableObject` và code ghi vào nó. | Chuyển buff sang runtime state; clone SO có chủ đích nếu cần. |
| Stop Play nhưng thông số asset thay đổi | Code hoặc Inspector tác động vào asset được chia sẻ trong Editor. | Kiểm tra reference/luồng ghi, review diff và hoàn nguyên asset; tránh ghi runtime vào template. |
| Copy `List<ItemStack>` nhưng hai inventory vẫn ảnh hưởng nhau | Copy container nông, các `ItemStack` vẫn chung tham chiếu. | Deep copy các item mutable theo hợp đồng nghiệp vụ. |
| Đổi màu một Renderer làm cả scene đổi | Sửa `sharedMaterial` hoặc dùng chung material instance. | Dùng property block hoặc material clone riêng tùy pipeline; đo batching. |
| Mesh của nhiều prefab instance bị biến dạng | Ghi trực tiếp `sharedMesh` imported/shared. | Clone mesh runtime rồi sửa bản owned, hủy khi hết vòng đời. |
| RAM tăng sau mỗi lần spawn | Tạo SO/material/mesh clone mới nhưng không cleanup. | Theo dõi ownership, hủy đúng thời điểm hoặc tái sử dụng/reset clone trong pool. |
| Enemy quay lại pool vẫn thiếu máu | `Awake` không chạy lại khi spawn. | Tạo `ResetForSpawn` và gọi mỗi lượt; reset cả buff/VFX/subscription. |
| Dữ liệu save bỏ mất field hoặc không nạp được asset | Sai schema, dùng kiểu không serialize được hoặc dựa vào runtime reference ID. | Dùng DTO được hỗ trợ, key ổn định, validate và tra asset lúc load. |
| Play lần hai phát event hai lần | Static event/subscription tồn tại qua Play do bỏ Domain Reload hoặc quên unsubscribe. | Đăng ký/hủy đúng vòng đời, reset static event/state khi cần. |
| Copy SO rồi sửa nested SO làm template đổi | `Instantiate` không deep clone mọi `UnityEngine.Object` reference. | Xác định object con nào thật sự cần clone và quản lý ownership riêng. |

## 14. Bài tập thực hành tự đánh giá

**Bối cảnh giả định:** Game Unity có hai prefab `FireGolem` và `IceGolem` cùng dùng `ElementalEnemyStats.asset`; cấu hình gốc `maxHealth = 120`, `baseSpeed = 2.5`, tham chiếu material `EnemyShared.mat`. Scene chứa 5 FireGolem và 5 IceGolem. Khi một FireGolem trúng bùa tăng tốc 50%, lập trình viên đang viết `stats.baseSpeed *= 1.5f`; khi IceGolem nhận đòn băng, script lại đổi `renderer.sharedMaterial.color` sang xanh. Game có pool enemy và mục tiêu chạy trên Android; khi Play lần thứ hai, một vài enemy xuất hiện với màu/tốc độ sai.

**Yêu cầu:**

1. Chỉ ra ít nhất **ba nguồn dữ liệu chia sẻ** có nguy cơ bị sửa và **hai trạng thái runtime** cần độc lập theo enemy.
2. Thiết kế lại `EnemyActor` để lấy cấu hình ban đầu từ asset nhưng lưu máu và tốc độ hiện tại riêng theo instance.
3. Chọn cơ chế đổi màu per-instance (material clone hoặc `MaterialPropertyBlock`) và nêu trade-off phải đo trên URP/thiết bị Android.
4. Đề xuất cách reset khi enemy được trả về/tái dùng từ pool và cách quản lý clone nếu có.
5. Nêu ít nhất năm bước kiểm thử chứng minh asset gốc, FireGolem khác và IceGolem khác không bị ảnh hưởng ngoài ý muốn.

### Gợi ý tự đối chiếu (chỉ đọc sau khi tự giải)

**(1)** Nguồn dùng chung là `ElementalEnemyStats.asset`, `EnemyShared.mat` và những asset phụ được trỏ trong config; static state/event cũng có thể là state chia sẻ giữa lần Play. Dữ liệu phải độc lập gồm `currentHealth`, `currentMoveSpeed`, tình trạng buff và màu hiển thị theo enemy.

**(2)** `EnemyActor.Awake`/`ResetForSpawn` đọc `stats.MaxHealth` và `stats.BaseMoveSpeed` để gán field riêng; `TakeDamage` chỉ sửa `currentHealth`; buff thay `currentMoveSpeed` mà không ghi vào asset. Các dữ liệu save cần theo enemy cũng nằm trong DTO riêng, không trong template.

**(3)** `MaterialPropertyBlock` có thể phù hợp nếu shader có property tương ứng, và không muốn clone material cho từng renderer. Tuy nhiên cần đo SRP Batcher/batching, CPU/GPU, draw call và memory trên Android. Nếu dùng material instance, phải clone/sở hữu/hủy đúng, tránh getter vô tình tạo quá nhiều material.

**(4)** Pool gọi reset cho mọi lần spawn: máu, tốc độ, buff, state gameplay, tint, effect và event. Clone SO/material/mesh có một owner; chọn dùng lại có reset hay giải phóng lúc hủy object/pool, tránh leak.

**(5)** So sánh asset trước Play; dùng buff và damage cho đúng một enemy; xác nhận các enemy còn lại giữ giá trị riêng; đổi màu một enemy và xem những renderer khác; spawn/despawn nhiều vòng; dừng Play kiểm tra asset; lặp Play với Domain Reload theo cấu hình; build Android rồi dùng Profiler theo dõi frame time/RAM.

## 15. Checklist trước khi đưa dữ liệu runtime vào game thật

- [ ] Biết rõ field nào là **template asset**, field nào là **runtime state**, field nào cần **save**.
- [ ] Không đặt máu hiện tại, buff hay tiến trình của một actor vào `ScriptableObject` asset dùng chung.
- [ ] Những method gameplay không ghi vào asset cấu hình trừ khi đó là thao tác tool/editor được thiết kế rõ.
- [ ] Đã phân biệt phép gán reference với tạo bản sao độc lập; collection mutable được copy ở đúng độ sâu.
- [ ] Nếu `Instantiate(ScriptableObject)`, đã xác định owner, cleanup và các asset tham chiếu bên trong vẫn dùng chung.
- [ ] Nếu đổi material/mesh trong runtime, đã tránh mutate `sharedMaterial`/`sharedMesh` của asset nguồn.
- [ ] Đã đo tác động của `MaterialPropertyBlock`/material instance với render pipeline thực tế.
- [ ] Object pool reset state, VFX, event/subscription và property hiển thị theo mỗi lượt spawn.
- [ ] Không dựa vào Stop Play để hoàn nguyên những asset đã bị sửa trong Editor.
- [ ] Không dùng static field, prefab asset hoặc `AssetDatabase` làm hệ thống save game.
- [ ] Đã kiểm tra nhiều instance cùng dùng một asset, nhiều scene, Play Mode liên tiếp và player build.
- [ ] Đã ghi bằng chứng Profiler/Memory Profiler cho số clone và bộ nhớ trên thiết bị mục tiêu khi cần.

**Ghi nhớ:** Một asset dùng chung có giá trị vì nó giúp nhiều GameObject tái sử dụng cùng cấu hình và tài nguyên. Hãy giữ asset làm **nguồn dữ liệu thiết kế**, tạo **trạng thái riêng** cho thứ biến đổi trong gameplay, và chỉ clone Unity asset khi thật sự cần một đối tượng mutable độc lập với quyền sở hữu rõ ràng. Cách này giúp prefab dễ bảo trì, gameplay không nhiễm trạng thái lẫn nhau và memory ổn định hơn trên thiết bị phát hành.

## Tài liệu tham khảo

- [Unity Manual — Script serialization](https://docs.unity3d.com/Manual/script-Serialization.html): các kiểu/field được serialize, tham chiếu và kiểu dữ liệu managed.
- [Unity Manual — ScriptableObject](https://docs.unity3d.com/Manual/class-ScriptableObject.html): sử dụng asset cấu hình, sự khác nhau giữa asset và runtime.
- [Unity Scripting API — Object.Instantiate](https://docs.unity3d.com/ScriptReference/Object.Instantiate.html): tạo bản sao Unity Object và prefab instance.
- [Unity Scripting API — Renderer.sharedMaterial](https://docs.unity3d.com/ScriptReference/Renderer-sharedMaterial.html): material dùng chung và nguy cơ chỉnh asset.
- [Unity Scripting API — Renderer.material](https://docs.unity3d.com/ScriptReference/Renderer-material.html): material instance và trách nhiệm quản lý.
- [Unity Scripting API — MaterialPropertyBlock](https://docs.unity3d.com/ScriptReference/MaterialPropertyBlock.html): ghi property ở cấp Renderer.
- [Unity Scripting API — MeshFilter.sharedMesh](https://docs.unity3d.com/ScriptReference/MeshFilter-sharedMesh.html): mesh dùng chung và ảnh hưởng khi sửa dữ liệu.
- [Unity Manual — Enter Play Mode Options](https://docs.unity3d.com/Manual/ConfigurableEnterPlayMode.html): Domain Reload, static state và tác động khi Play liên tiếp.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo bộ nhớ, CPU/GPU và tài nguyên runtime.

> Các quy tắc chi tiết của serializer, render pipeline, Addressables, Editor Play Mode và API quản lý tài nguyên có thể khác giữa các phiên bản Unity. Trước khi áp dụng vào sản phẩm, hãy đối chiếu tài liệu cho đúng bản Editor/package và kiểm tra bằng player build trên thiết bị đích.
