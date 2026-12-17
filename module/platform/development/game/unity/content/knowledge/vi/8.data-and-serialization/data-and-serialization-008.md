# Thiết lập ràng buộc và xác thực giá trị bằng công cụ Editor

> **Chương:** Dữ liệu và serialization  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity. Tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối liên hệ giữa **serialization**, dữ liệu trong **Inspector** và các ràng buộc của một `MonoBehaviour` hoặc `ScriptableObject`.
2. Dùng các attribute như `[SerializeField]`, `[Range]`, `[Min]`, `[Tooltip]`, `[Header]`, `[TextArea]` để cấu hình và hướng dẫn nhập liệu trong Unity Editor.
3. Viết `OnValidate()` để chuẩn hóa giá trị đơn giản, đồng thời phân biệt việc **chỉnh giá trị** với **báo cấu hình không hợp lệ**.
4. Kiểm tra quan hệ giữa nhiều trường và những tham chiếu bắt buộc; kết hợp kiểm tra trong Editor với xác thực khi runtime.
5. Tạo một **Custom Editor** nhỏ hiển thị cảnh báo và nút kiểm tra mà không đặt mã `UnityEditor` vào bản build trò chơi.
6. Áp dụng quy trình kiểm tra cho prefab, scene và tài nguyên cấu hình dùng chung; tránh các lỗi ghi đè prefab, thiếu tham chiếu và sai dữ liệu trên thiết bị đích.

## 1. Vì sao cần ràng buộc và xác thực dữ liệu trong Editor?

Unity cho phép nhà phát triển hoặc người thiết kế thay đổi dữ liệu của các component qua Inspector mà không sửa C#. Một prefab kẻ địch có thể khai báo tốc độ di chuyển, máu tối đa và âm thanh; một scene có thể khai báo số lượng quái xuất hiện mỗi đợt; một `ScriptableObject` có thể chứa cấu hình độ khó dùng chung.

Việc nhập dữ liệu tiện lợi cũng tạo nguy cơ:

- **Giá trị đơn lẻ sai miền:** số kẻ địch bằng `-3`, bán kính spawn âm hoặc xác suất bằng `1.7` dù được quy ước trong khoảng `0…1`.
- **Giá trị riêng lẻ hợp lệ nhưng quan hệ sai:** `minEnemies = 8` trong khi `maxEnemies = 3`.
- **Thiếu tham chiếu:** prefab kẻ địch hoặc điểm spawn chưa được gán, dẫn đến lỗi khi chạy.
- **Cấu hình khác nhau giữa các instance:** một prefab đã sửa nhưng instance trong scene vẫn giữ override cũ.
- **Giả định sai về vòng đời:** giá trị hợp lệ trong Inspector bị mã runtime thay đổi thành giá trị không hợp lệ sau đó.

Ràng buộc và xác thực nên giúp phát hiện lỗi càng sớm càng tốt, với thông báo đủ rõ để người thiết kế biết **trường nào** cần sửa và **vì sao**. Một hệ thống có thể dùng nhiều lớp bảo vệ:

```mermaid
flowchart TD
    A[Người thiết kế nhập dữ liệu trong Inspector]
    A --> B[Attribute: Range, Min, Tooltip...]
    B --> C[OnValidate: chuẩn hóa các trường đơn giản]
    C --> D[Kiểm tra quan hệ và tham chiếu trong Editor]
    D --> E[Lưu scene, prefab hoặc ScriptableObject]
    E --> F[Kiểm tra lại lúc runtime trước khi sử dụng]
    F --> G[Chạy gameplay, build và kiểm thử thiết bị đích]
```

**Điểm phân biệt quan trọng:** attribute của Inspector thường kiểm soát hoặc hướng dẫn **cách người dùng chỉnh dữ liệu trong Editor**. Nó không phải một cơ chế bảo đảm mọi giá trị về sau đều đúng, bởi mã C#, dữ liệu tải từ ngoài, khôi phục save hoặc công cụ khác vẫn có thể đưa vào giá trị bất hợp lệ. Cần đặt kiểm tra ở đúng ranh giới sử dụng dữ liệu.

## 2. Serialization quyết định dữ liệu nào được lưu

Trong Unity, **serialization** là cơ chế biến các trường dữ liệu được hỗ trợ thành dữ liệu mà Unity có thể lưu và dựng lại khi mở scene, prefab hoặc asset. Inspector thường hiển thị những trường được Unity serialize; điều đó khác với việc một đối tượng C# có thuộc tính `public`.

Ví dụ:

```csharp
using UnityEngine;

public class CharacterTuning : MonoBehaviour
{
    [SerializeField] private int maxHealth = 100;
    [SerializeField, Range(0f, 1f)] private float criticalChance = 0.1f;

    public float movementSpeed = 5f;

    private int hitsTaken;

    public int MaxHealth => maxHealth;
    public int HitsTaken { get; private set; }
}
```

Trong một cấu hình thông thường:

| Thành viên | Có xuất hiện/lưu qua Inspector mặc định? | Lý do |
| --- | --- | --- |
| `[SerializeField] private int maxHealth` | **Có.** | `SerializeField` yêu cầu Unity serialize trường private kiểu được hỗ trợ. |
| `[SerializeField] private float criticalChance` | **Có**, kèm slider. | `Range` tác động tới giao diện nhập giá trị của trường. |
| `public float movementSpeed` | **Thường có.** | Trường public thuộc kiểu được hỗ trợ thường được Unity serialize. |
| `private int hitsTaken` | **Không**, theo mặc định. | Trường private không được đánh dấu để serialize. |
| `public int MaxHealth => ...` | **Không.** | Property C# thông thường không được Inspector serialize như một field. |
| `public int HitsTaken { get; private set; }` | **Không** theo mặc định. | Có getter/setter không làm property tự thành trường serialized của Unity. |

Những kiểu thường được hỗ trợ bao gồm `int`, `float`, `bool`, `string`, enum, các kiểu Unity như `Vector3`, `Color`, `AnimationCurve`, tham chiếu tới `UnityEngine.Object`, cùng mảng/`List<T>` và lớp/struct có cách serialize phù hợp. Với một lớp dữ liệu C# tự định nghĩa, thường phải dùng `[System.Serializable]` trên lớp/struct và đặt nó trong **field** được serialize:

```csharp
using System;
using UnityEngine;

[Serializable]
public class LootSettings
{
    [Min(0)] public int gold = 10;
    [Range(0f, 1f)] public float rareDropChance = 0.15f;
}

public class ChestSettings : MonoBehaviour
{
    [SerializeField] private LootSettings loot = new LootSettings();
}
```

`ChestSettings` có thể hiển thị `loot.gold` và `loot.rareDropChance` trong Inspector. Một đối tượng dữ liệu `[Serializable]` như `LootSettings` **không tự có các callback `MonoBehaviour`**; muốn kiểm tra quan hệ phức tạp bên trong nó, hãy gọi logic kiểm tra từ thành phần sở hữu hoặc dùng công cụ Editor phù hợp.

**Giới hạn cần biết:** field `static`, `const`, `readonly` và `Dictionary<TKey, TValue>` thường không được cơ chế serialize mặc định của Unity hỗ trợ theo cách các trường trên được hỗ trợ. `[SerializeReference]` có thể dùng cho một số trường hợp tham chiếu tới đối tượng C# được quản lý và cần tính đa hình, nhưng nó không thay thế tham chiếu `UnityEngine.Object` và không tự sinh mọi loại giao diện chọn kiểu trong Inspector. Hãy kiểm tra đúng kiểu dữ liệu được sử dụng thay vì đoán từ cú pháp C#.

### Vì sao ưu tiên `[SerializeField] private`?

Trường private được serialize cho phép designer chỉnh dữ liệu trong Editor, nhưng mã khác không thể tùy ý ghi thẳng giá trị đó. Nếu có yêu cầu thay đổi lúc chạy, component nên cung cấp phương thức có kiểm tra hoặc thuộc tính chỉ đọc:

```csharp
[SerializeField, Min(1)] private int maxHealth = 100;

public int MaxHealth => Mathf.Max(1, maxHealth);

public void SetMaxHealth(int value)
{
    maxHealth = Mathf.Max(1, value);
}
```

`[Min]` hỗ trợ thao tác trong Inspector, còn `SetMaxHealth()` vẫn bảo vệ những lần sửa bằng mã. Khi thiết kế gameplay, cần xác định thêm quy tắc điều chỉnh **máu hiện tại** nếu máu tối đa thay đổi; ràng buộc một trường riêng lẻ chưa giải quyết toàn bộ quy tắc trạng thái.

## 3. Những attribute hữu ích ngay trong Inspector

Unity có nhiều attribute dựng sẵn để mô tả cách hiển thị và chỉnh sửa trường dữ liệu. Chúng dễ dùng, có giá trị với prefab và scene chứa nhiều cấu hình.

| Attribute | Tác dụng chính | Ví dụ |
| --- | --- | --- |
| `[SerializeField]` | Cho Unity serialize một field không public thuộc kiểu được hỗ trợ. | `[SerializeField] private int damage;` |
| `[Range(min, max)]` | Hiển thị slider cho field số hỗ trợ `int`/`float`; giới hạn giá trị người dùng nhập qua UI phù hợp. | `[Range(0f, 1f)] private float probability;` |
| `[Min(value)]` | Hỗ trợ giới hạn dưới trong Inspector cho field số phù hợp. | `[Min(1)] private int enemyCount;` |
| `[Tooltip("...")]` | Hiện lời giải thích khi rê chuột vào tên field. | Ghi đơn vị `mét`, `giây` hoặc `độ/giây`. |
| `[Header("...")]` | Chèn nhãn nhóm để Inspector dễ đọc. | `[Header("Movement")]` |
| `[Space]` | Tạo khoảng cách trình bày giữa các trường. | `[Space(8)]` |
| `[TextArea]` | Hiển thị ô văn bản nhiều dòng cho `string`. | `[TextArea(2, 5)] private string description;` |
| `[HideInInspector]` | Ẩn một field khỏi Inspector; bản thân nó không biến field thành không được serialize. | `public int legacyValue;` đi cùng `[HideInInspector]`. |

Ví dụ một component cấu hình vật phẩm:

```csharp
using UnityEngine;

public class PickupPresentation : MonoBehaviour
{
    [Header("Gameplay")]
    [SerializeField, Min(1)]
    [Tooltip("Số điểm cộng khi nhặt vật phẩm.")]
    private int rewardPoints = 25;

    [SerializeField, Range(0f, 1f)]
    [Tooltip("Xác suất kích hoạt hiệu ứng hiếm, trong khoảng 0–1.")]
    private float specialEffectChance = 0.2f;

    [Header("Presentation")]
    [SerializeField] private Sprite icon;

    [SerializeField, TextArea(2, 4)]
    private string description = "Vật phẩm thưởng";

    public int RewardPoints => rewardPoints;
    public float SpecialEffectChance => specialEffectChance;
    public Sprite Icon => icon;
}
```

Trong Inspector, nhóm `Gameplay` có phần thưởng và xác suất; nhóm `Presentation` có biểu tượng cùng mô tả nhiều dòng. Không cần viết Custom Editor mới để đạt được mức hiển thị này.

### Attribute nào chỉ hỗ trợ trình bày?

`Header`, `Tooltip`, `Space` và `TextArea` chủ yếu hỗ trợ người dùng chỉnh sửa, **không khẳng định dữ liệu hợp lệ**. `Range` và `Min` giúp giảm giá trị sai khi nhập qua Inspector, nhưng không thay thế kiểm tra runtime hoặc xác thực quan hệ nhiều trường. Attribute như `[RequireComponent(typeof(AudioSource))]` và `[DisallowMultipleComponent]` hỗ trợ ràng buộc **cấu trúc component** khi thêm script; chúng không xác minh toàn bộ tham chiếu, âm thanh, animation hay luật gameplay.

## 4. Ba kiểu ràng buộc: miền giá trị, quan hệ và tham chiếu

Không phải dữ liệu nào cũng có thể xác thực bằng một slider.

| Loại ràng buộc | Ví dụ | Cách kiểm tra phù hợp |
| --- | --- | --- |
| **Miền giá trị** | `spawnRadius >= 0`, `enemyCount >= 1`, `criticalChance` trong `0…1`. | `[Min]`, `[Range]`, `OnValidate()`, kiểm tra runtime. |
| **Quan hệ giữa trường** | `maxEnemies >= minEnemies`; thời gian hồi chiêu tối thiểu không lớn hơn tối đa. | `OnValidate()` cho quy tắc chuẩn hóa đơn giản; phương thức kiểm tra cho lỗi cần báo. |
| **Tham chiếu bắt buộc** | Có prefab enemy; có `Transform` làm điểm spawn; có `AudioClip` khi bật âm thanh. | Hiển thị cảnh báo ở Inspector; xác thực trước khi bắt đầu sử dụng. |
| **Ràng buộc cấu trúc scene/prefab** | Có đúng component nhận sát thương trên root; collider 2D/3D tương ứng gameplay. | `[RequireComponent]`, kiểm tra theo kiểu, kiểm tra scene/prefab bằng công cụ Editor. |
| **Ràng buộc tập dữ liệu** | Không trùng mã nhiệm vụ, không trùng ID vật phẩm, danh sách spawn point không rỗng. | Hàm kiểm tra toàn danh sách hoặc công cụ kiểm tra asset/scene có phạm vi phù hợp. |

Có hai cách xử lý dữ liệu không hợp lệ, cần chọn theo bản chất quy tắc:

- **Chuẩn hóa tự động (clamp/fix):** có một kết quả sửa rõ ràng và không gây bất ngờ, ví dụ giá trị tỷ lệ `-0.2` được đưa về `0`.
- **Thông báo lỗi để người dùng quyết định:** sửa tự động có thể làm mất ý nghĩa thiết kế, ví dụ trống prefab kẻ địch hoặc `minEnemies = 8` trong khi `maxEnemies = 3`. Có thể chọn tăng `maxEnemies` lên 8 theo quy ước hoặc cảnh báo để designer tự chọn khoảng mong muốn.

Trong trường hợp nhiều field liên quan, hãy ghi rõ **quy ước khi sửa tự động**. Nếu một thao tác chỉnh `minEnemies` làm `maxEnemies` thay đổi theo, nên cho người dùng biết hành vi đó thay vì khiến họ tưởng Editor bị lỗi.

## 5. Ví dụ đầy đủ: ràng buộc cấu hình đợt xuất hiện kẻ địch

Tình huống: trong một trò chơi Unity, một prefab hoặc GameObject điều phối đợt spawn cần có **số kẻ địch tối thiểu/tối đa**, **bán kính**, **khoảng thời gian spawn**, **prefab kẻ địch** và **điểm xuất hiện**. Ta chỉ tạo component kiểm soát **cấu hình**, chưa triển khai thuật toán tạo kẻ địch; đó là trách nhiệm riêng của một hệ thống spawn.

Tạo file `WaveSpawnSettings.cs` với toàn bộ nội dung sau:

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public class WaveSpawnSettings : MonoBehaviour
{
    [Header("Số lượng")]
    [SerializeField, Min(1)] private int minEnemies = 2;
    [SerializeField, Min(1)] private int maxEnemies = 6;

    [Header("Thời gian và khoảng cách")]
    [SerializeField, Min(0f)]
    [Tooltip("Bán kính spawn tính bằng đơn vị thế giới Unity.")]
    private float spawnRadius = 5f;

    [SerializeField, Range(0.1f, 10f)]
    [Tooltip("Số giây giữa hai lần spawn.")]
    private float intervalSeconds = 1f;

    [Header("Tham chiếu bắt buộc")]
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField] private Transform spawnCenter;

    public int MinEnemies => minEnemies;
    public int MaxEnemies => maxEnemies;
    public float SpawnRadius => spawnRadius;
    public float IntervalSeconds => intervalSeconds;
    public GameObject EnemyPrefab => enemyPrefab;
    public Transform SpawnCenter => spawnCenter;

    private void OnValidate()
    {
        // Chỉ chuẩn hóa các field của chính component này.
        minEnemies = Mathf.Max(1, minEnemies);
        maxEnemies = Mathf.Max(minEnemies, maxEnemies);
        spawnRadius = Mathf.Max(0f, spawnRadius);
        intervalSeconds = Mathf.Clamp(intervalSeconds, 0.1f, 10f);
    }

    public bool TryValidate(out string problem)
    {
        // Luôn kiểm tra lại khi sử dụng cấu hình, kể cả sau khi đã
        // có OnValidate trong Editor.
        if (minEnemies < 1 || maxEnemies < minEnemies)
        {
            problem = "Khoảng số kẻ địch không hợp lệ.";
            return false;
        }

        if (float.IsNaN(spawnRadius) || float.IsInfinity(spawnRadius)
            || spawnRadius < 0f)
        {
            problem = "Bán kính spawn phải là số hữu hạn không âm.";
            return false;
        }

        if (float.IsNaN(intervalSeconds) || float.IsInfinity(intervalSeconds)
            || intervalSeconds < 0.1f || intervalSeconds > 10f)
        {
            problem = "Khoảng thời gian spawn phải trong 0.1–10 giây.";
            return false;
        }

        if (enemyPrefab == null)
        {
            problem = "Chưa gán Enemy Prefab.";
            return false;
        }

        if (spawnCenter == null)
        {
            problem = "Chưa gán Spawn Center.";
            return false;
        }

        problem = string.Empty;
        return true;
    }

    private void Awake()
    {
        if (!TryValidate(out string problem))
        {
            Debug.LogError($"WaveSpawnSettings: {problem}", this);
            enabled = false;
        }
    }

    [ContextMenu("Kiểm tra cấu hình")]
    private void ValidateFromContextMenu()
    {
        if (TryValidate(out string problem))
            Debug.Log("Cấu hình đợt spawn hợp lệ.", this);
        else
            Debug.LogWarning($"Cấu hình đợt spawn: {problem}", this);
    }
}
```

### Kết quả mong đợi trong Inspector

1. Tạo GameObject `WaveController`, gắn `WaveSpawnSettings`.
2. Tạo prefab kẻ địch mẫu, kéo **prefab asset** vào trường `Enemy Prefab`.
3. Tạo child `SpawnCenter` dưới `WaveController`, kéo **Transform child** vào trường `Spawn Center`. Cách này cũng phù hợp nếu sau đó biến cả `WaveController` thành prefab, vì tham chiếu nằm **bên trong cùng cấu trúc prefab**.
4. Đặt `Min Enemies = 3`, `Max Enemies = 8`, `Spawn Radius = 5`, `Interval Seconds = 1.5`. Cấu hình thỏa các miền giá trị và quan hệ số lượng.
5. Thử đặt `Min Enemies = 10` khi `Max Enemies = 8`. Theo quy ước `OnValidate()` trong ví dụ, `Max Enemies` được nâng ít nhất lên **10** để duy trì `maxEnemies >= minEnemies`.
6. Xóa tham chiếu `Enemy Prefab` và chọn menu ngữ cảnh của component **Kiểm tra cấu hình**. Console phải báo `Chưa gán Enemy Prefab.`. Gán lại để vượt qua kiểm tra.
7. Nhấn Play với cả hai tham chiếu hợp lệ; `Awake()` xác thực cấu hình trước khi thành phần bắt đầu được dùng.

**Phạm vi ví dụ:** đây là **component cấu hình**; nó chưa gọi `Instantiate` để sinh kẻ địch. Một `EnemySpawner` khác có thể giữ tham chiếu tới `WaveSpawnSettings`, gọi `TryValidate()` và chỉ đọc các thuộc tính `MinEnemies`, `MaxEnemies`, `SpawnRadius`, `IntervalSeconds`, `EnemyPrefab`, `SpawnCenter` khi cấu hình được chấp nhận.

### Vì sao vừa có `OnValidate`, vừa có `TryValidate`?

`OnValidate()` chạy trong **Unity Editor** ở những thời điểm như tải script/dữ liệu hoặc chỉnh thuộc tính trong Inspector. Nó thuận tiện để **đưa dữ liệu đơn giản về miền hợp lệ** và giúp designer thấy thay đổi ngay, nhưng không phải một hợp đồng chạy mọi lần khi gameplay gán giá trị. Còn `TryValidate()` là hàm C# tường minh có thể được gọi từ công cụ Editor hoặc trước khi sử dụng cấu hình lúc runtime.

`TryValidate()` **báo nguyên nhân**, không âm thầm đổi dữ liệu; nó kiểm tra cả tham chiếu mà `[Range]`/`[Min]` không thể giải quyết. Trong ví dụ, `Awake()` dừng hoạt động của `WaveSpawnSettings` nếu cấu hình sai và ghi lỗi vào Console. Với dự án có cơ chế khởi tạo bất đồng bộ hoặc cấp tham chiếu **sau** khi tạo instance, cần chuyển thời điểm kiểm tra sang phương thức `Initialize(...)` phù hợp; `Awake()` có thể xảy ra trước lúc mã gọi `Instantiate()` kịp gán phụ thuộc.

### Giới hạn an toàn của `OnValidate()`

Unity có thể gọi `OnValidate()` khi mở scene, tải asset, deserialize dữ liệu, thao tác Inspector hoặc trong quá trình Editor xử lý nội bộ. Không được giả định callback này luôn chạy ở luồng chính. Vì vậy, chỉ nên dùng nó cho **kiểm tra và sửa những field dữ liệu đơn giản của chính đối tượng**. Tránh thực hiện `Instantiate`, `Destroy`, thay đổi hàng loạt GameObject, thao tác scene, chạy mô phỏng hay gọi API Unity không an toàn với luồng trong `OnValidate()`. Việc tạo phụ thuộc hoặc cập nhật scene có thể chuyển sang công cụ Editor được kích hoạt có chủ đích trên luồng chính.

Trong các ví dụ cần hiển thị lỗi ra Console, hãy phát thông báo từ **nút kiểm tra, menu ngữ cảnh hoặc runtime**, thay vì log liên tục trong `OnValidate()` khiến Console bị tràn khi designer đang kéo slider.

## 6. Tạo Custom Editor để hiển thị cảnh báo cấu hình

Với nhiều trường, tooltip và `OnValidate` có thể chưa đủ để người thiết kế phát hiện **thiếu prefab hoặc điểm spawn**. Ta có thể viết một **Custom Editor** hiển thị cảnh báo và nút chủ động kiểm tra ngay dưới các trường Inspector.

Trong dự án Unity của người học, tạo file **`Assets/Editor/WaveSpawnSettingsEditor.cs`**. Thư mục `Editor` là nơi phù hợp để mã sử dụng `UnityEditor` chỉ được biên dịch cho Editor, không nằm trong assembly runtime của bản build. Nếu dự án dùng Assembly Definition thì cần cấu hình assembly Editor-only tương ứng.

```csharp
using UnityEditor;
using UnityEngine;

[CustomEditor(typeof(WaveSpawnSettings))]
[CanEditMultipleObjects]
public class WaveSpawnSettingsEditor : Editor
{
    public override void OnInspectorGUI()
    {
        // Hiển thị và chỉnh các trường SerializeField như Inspector mặc định.
        DrawDefaultInspector();

        EditorGUILayout.Space();

        foreach (UnityEngine.Object selected in targets)
        {
            WaveSpawnSettings settings = (WaveSpawnSettings)selected;
            if (!settings.TryValidate(out string problem))
            {
                EditorGUILayout.HelpBox(
                    $"{settings.name}: {problem}", MessageType.Warning);
            }
        }

        if (GUILayout.Button("Kiểm tra cấu hình đã chọn"))
        {
            foreach (UnityEngine.Object selected in targets)
            {
                WaveSpawnSettings settings = (WaveSpawnSettings)selected;

                if (settings.TryValidate(out string problem))
                    Debug.Log("Cấu hình spawn hợp lệ.", settings);
                else
                    Debug.LogError($"{settings.name}: {problem}", settings);
            }
        }
    }
}
```

**Cách chạy thử:** quay lại Inspector của `WaveController`. Khi chưa gán `Enemy Prefab`, phía dưới phần trường nhập sẽ có ô cảnh báo theo kết quả `TryValidate`. Nhấn **Kiểm tra cấu hình đã chọn** để gửi thông báo vào Console; khi gán đủ tham chiếu và giá trị hợp lệ, cảnh báo biến mất. Attribute `[CanEditMultipleObjects]` cho phép Inspector thao tác trên nhiều GameObject được chọn, và vòng lặp `targets` kiểm tra từng cấu hình.

Trong mẫu này, Custom Editor **chỉ đọc để kiểm tra**; việc chỉnh sửa field vẫn do `DrawDefaultInspector()` xử lý. Nếu tự xây dựng ô nhập giá trị và sửa dữ liệu serialized, nên sử dụng `SerializedObject`/`SerializedProperty` và `ApplyModifiedProperties()` theo cơ chế Editor để hỗ trợ Undo, multi-object editing và prefab overrides. Không tùy tiện gán vào trường dữ liệu trực tiếp từ Custom Editor rồi quên ghi Undo/dữ liệu dirty.

### Editor validation khác Runtime validation ở đâu?

| Tiêu chí | Công cụ Editor | Runtime gameplay |
| --- | --- | --- |
| Thời điểm dùng | Khi tác giả chỉnh scene, prefab, asset hoặc chuẩn bị build. | Khi ứng dụng thật sự chạy và nhận dữ liệu. |
| Mục đích | Phát hiện lỗi sớm, hỗ trợ sửa ngay trong Inspector. | Giữ quy tắc trò chơi đúng dù dữ liệu sai lọt qua hoặc bị thay đổi. |
| API | `UnityEditor`, Custom Inspector, `OnValidate` và attribute. | C# / `UnityEngine`, các phương thức kiểm tra và khởi tạo rõ ràng. |
| Hành vi khi lỗi | Hiển thị cảnh báo/đánh dấu asset, hỗ trợ tác giả sửa. | Báo lỗi có ngữ cảnh, ngăn thao tác không an toàn hoặc dùng giá trị dự phòng theo thiết kế. |
| Phạm vi build | Mã Editor-only không đưa vào bản build ứng dụng. | Mã runtime có thể chạy trong bản build. |

**Không đặt** `using UnityEditor;` trong script `MonoBehaviour` runtime nếu mã cần chạy trên thiết bị đích. `#if UNITY_EDITOR` chỉ là một cơ chế biên dịch có điều kiện; đặt mã Custom Editor trong thư mục/assembly Editor-only giúp phân tách trách nhiệm rõ hơn.

## 7. Ràng buộc dữ liệu dùng chung bằng ScriptableObject

Prefab và GameObject trong scene không phải nơi lưu mọi dạng cấu hình. Nếu nhiều scene hoặc prefab cần dùng chung một bộ thông số (chẳng hạn bảng độ khó), `ScriptableObject` là lựa chọn phổ biến vì dữ liệu được lưu dưới dạng asset trong Project.

Ví dụ file `DifficultySettings.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(fileName = "DifficultySettings",
    menuName = "Game/Difficulty Settings")]
public class DifficultySettings : ScriptableObject
{
    [SerializeField, Min(1)] private int baseEnemyCount = 3;
    [SerializeField, Range(0f, 1f)] private float eliteChance = 0.1f;

    public int BaseEnemyCount => baseEnemyCount;
    public float EliteChance => eliteChance;

    private void OnValidate()
    {
        baseEnemyCount = Mathf.Max(1, baseEnemyCount);
        eliteChance = Mathf.Clamp01(eliteChance);
    }
}
```

Sau khi lưu script và Unity biên dịch, dùng menu **Create > Game > Difficulty Settings** trong Project để tạo asset cấu hình. Có thể gán asset đó cho nhiều `MonoBehaviour` có field `[SerializeField] private DifficultySettings difficulty;`. Sửa cấu hình asset sẽ ảnh hưởng những đối tượng **tham chiếu tới cùng asset** theo thiết kế.

Khác với một field serialized nằm trên mỗi prefab instance, `ScriptableObject` asset thường là **tài nguyên dùng chung**. Nếu gameplay cần thay đổi dữ liệu theo phiên chơi, hãy tạo bản dữ liệu runtime hoặc một instance thích hợp thay vì biến asset cấu hình thành nơi lưu trạng thái tạm thời. Trong Editor, sửa dữ liệu asset khi Play Mode có những hệ quả lưu trữ khác với sửa component scene; cần kiểm tra quy trình và tránh ghi nhầm cấu hình gốc.

### Prefab và giá trị override

Giả sử prefab `WaveController` có `Min Enemies = 2`, `Max Enemies = 6`. Một instance trong scene được override thành `Min Enemies = 4` và `Max Enemies = 8`. Khi sửa giá trị mặc định ở prefab asset, những trường đang **override** có thể tiếp tục giữ giá trị riêng. Việc chạy `OnValidate()` trên một instance sau khi sửa một trường cũng có thể khiến một trường liên quan thay đổi và tạo override thêm.

Khi kết quả khác mong đợi, hãy kiểm tra **Prefab Overrides**, phân biệt **Apply** (đưa thay đổi lên cấp asset phù hợp) và **Revert** (bỏ thay đổi trên instance). Với prefab variant hoặc nested prefab, phải xác định cấp prefab nguồn được tác động; một chỉnh sửa ở base có thể ảnh hưởng nhiều instance và nhiều scene.

## 8. Xác thực tham chiếu, danh sách và dữ liệu theo ngữ cảnh

`[Range]` hoặc `[Min]` không xác minh được **một prefab có những component bắt buộc** hay danh sách điểm spawn chứa giá trị trùng nhau. Với quy tắc kiểu này, hãy tạo phương thức kiểm tra có chủ đích và gọi từ công cụ Editor hoặc trước khi tạo gameplay.

Ví dụ minh họa ý tưởng với danh sách Transform đã được gán cho một hệ thống spawn:

```csharp
using System.Collections.Generic;
using UnityEngine;

public class SpawnPointList : MonoBehaviour
{
    [SerializeField] private List<Transform> points = new List<Transform>();

    public bool TryValidate(out string problem)
    {
        if (points == null || points.Count == 0)
        {
            problem = "Cần ít nhất một điểm spawn.";
            return false;
        }

        var seen = new HashSet<Transform>();

        for (int i = 0; i < points.Count; i++)
        {
            if (points[i] == null)
            {
                problem = $"Phần tử points[{i}] đang trống.";
                return false;
            }

            if (!seen.Add(points[i]))
            {
                problem = $"Điểm spawn bị lặp tại chỉ số {i}.";
                return false;
            }
        }

        problem = string.Empty;
        return true;
    }
}
```

Đoạn mã trên **không tự kiểm tra mỗi frame**; nó cung cấp một hợp đồng kiểm tra để hệ thống khác hoặc Editor gọi. Nếu dự án cho phép trùng Transform có chủ đích để tăng xác suất chọn điểm, cần thay quy tắc trùng lặp cho phù hợp. Một kết quả kiểm tra chỉ có ý nghĩa khi **quy tắc phản ánh yêu cầu gameplay thực tế**.

Đối với ràng buộc tham chiếu prefab, có thể cân nhắc kiểm tra component cần có bằng `GetComponent<T>()` tại thời điểm được phép dùng API Unity trên luồng chính. Không lạm dụng thao tác tìm kiếm và sửa GameObject trong `OnValidate()`. Với những trường hợp phức tạp, dùng nút kiểm tra chủ động ở Inspector sẽ rõ ràng hơn.

## 9. Phân biệt dữ liệu thiết kế, dữ liệu runtime và dữ liệu lưu tiến trình

`[SerializeField]` là cơ chế lưu dữ liệu của Unity trong scene/prefab/asset; nó **không có nghĩa** tự tạo hệ thống save game cho người chơi.

| Nhóm dữ liệu | Ví dụ | Cách quản lý thường dùng |
| --- | --- | --- |
| **Cấu hình tác giả đặt** | Số quái tối đa, tốc độ, tham chiếu prefab, xác suất loot. | `SerializeField` trên MonoBehaviour/prefab hoặc `ScriptableObject` asset, kèm kiểm tra Editor. |
| **Trạng thái phiên chơi** | Máu hiện tại, nhiệm vụ đã hoàn thành trong phiên, số đạn đang có. | Thuộc tính/trường runtime với API rõ ràng; reset/khôi phục theo vòng đời. |
| **Dữ liệu lưu tiến trình** | Level đã mở khóa, tùy chọn người dùng, inventory cần lưu. | Hệ save/load riêng: định dạng lưu, phiên bản dữ liệu, kiểm tra và chuyển đổi dữ liệu. |
| **Dữ liệu tải từ bên ngoài** | Cấu hình gửi từ server, file do người dùng nhập. | Xác thực ở ranh giới nhận dữ liệu, không tin rằng Inspector đã giới hạn nó. |

Ví dụ, `maxEnemies = 6` trên prefab có thể là dữ liệu thiết kế; `enemiesAlive = 3` là trạng thái hiện hành; `highestWaveCompleted = 10` là dữ liệu có thể cần lưu. Cả ba có thể đều là số nguyên nhưng có **vòng đời và quy tắc xác thực khác nhau**.

### Vì sao kiểm tra runtime vẫn cần thiết?

Một property hoặc phương thức C# có thể thay đổi giá trị sau khi scene đã được mở, không cần qua Inspector. Ngoài ra, bản build có thể nạp dữ liệu từ save hoặc server. Các attribute `[Min]`/`[Range]` và `OnValidate()` thuộc quá trình chỉnh/tải dữ liệu trong Editor không bảo đảm kiểm tra cho mọi lần cập nhật runtime. Vì vậy, nơi thực hiện spawn/nhận sát thương/tính điểm cần kiểm tra điều kiện quan trọng **trước khi sử dụng giá trị**.

Đối với quy tắc phải luôn giữ, nên gói thay đổi vào API như `SetSpawnInterval(...)`, `SetMaxHealth(...)` hoặc `Initialize(config)`. Mỗi API kiểm tra đầu vào hoặc trả thông báo lỗi có ngữ cảnh. Việc chỉ thêm một nút kiểm tra Editor là bước hỗ trợ tác giả, không thay thế hợp đồng của hệ thống gameplay.

## 10. Cách kiểm tra kết quả khi dùng Editor

Một quy trình thực tế cho scene và prefab:

1. **Kiểm tra biên dịch:** mở Console, sửa mọi lỗi C# liên quan trước khi xác minh Inspector. Script chưa biên dịch thành công sẽ không hoạt động đúng.
2. **Chỉnh các giá trị biên:** thử `0`, số âm, giá trị lớn hơn tối đa và giá trị sát ranh giới. Xác định field bị clamp hay chỉ xuất hiện cảnh báo.
3. **Kiểm tra quan hệ trường:** sửa `Min Enemies` lớn hơn `Max Enemies`; quan sát `OnValidate()` cập nhật theo đúng quy ước.
4. **Bỏ tham chiếu:** tạm xóa `Enemy Prefab` và `Spawn Center`; xác nhận công cụ Editor chỉ rõ lỗi, không để scene chạy rồi mới xuất hiện `NullReferenceException` khó truy vết.
5. **Kiểm tra prefab:** tạo prefab từ `WaveController`, tạo hai instance có override khác nhau; xem thay đổi ở asset có tác động đúng như mong đợi.
6. **Kiểm tra khi Play Mode:** xác nhận `Awake()` báo lỗi và dừng component khi cấu hình bắt buộc chưa đủ; xác nhận bộ điều phối spawn chỉ hoạt động sau khi `TryValidate` đạt.
7. **Kiểm tra bản build:** dựng và chạy trên thiết bị đích với dữ liệu hợp lệ, vì mã `UnityEditor` không có trong build và những lỗi runtime vẫn phải được xử lý bằng `UnityEngine`/C# thông thường.

**Giới hạn minh họa:** bài học không yêu cầu triển khai hệ thống kiểm tra tự động toàn bộ Project hoặc pipeline build. Khi dự án lớn lên, có thể xây dựng các công cụ Editor kiểm tra tất cả prefab/scene liên quan trước khi phát hành; các công cụ đó cần tránh sửa dữ liệu ngoài phạm vi mong muốn và cần trả danh sách lỗi có đường dẫn đối tượng, field và nguyên nhân rõ ràng.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/sửa |
| --- | --- | --- |
| Slider Inspector trông đúng nhưng runtime dùng giá trị sai. | Mã runtime hoặc dữ liệu ngoài đã ghi trường sau khi rời Inspector. | Xác thực ở nơi sử dụng; dùng setter/khởi tạo có kiểm tra. |
| Thuộc tính `public int Value { get; set; }` không hiện trong Inspector. | Unity không serialize C# property thông thường theo cách serialize field. | Dùng field `SerializeField` và property chỉ đọc hoặc API công khai phù hợp. |
| Thay giá trị mặc định trong mã nhưng scene không đổi. | Giá trị đã được Unity serialize trong scene/prefab instance. | Kiểm tra trường Inspector, reset hoặc chỉnh asset/override có chủ đích. |
| `OnValidate()` không chạy khi gọi setter bằng mã trong bản build. | `OnValidate` là callback xác thực dữ liệu trong Editor, không phải hook bắt buộc của runtime setter. | Đặt kiểm tra trong setter, `Initialize` hoặc trước khi dùng dữ liệu. |
| `OnValidate()` gây lỗi hoặc bất ổn Editor. | Thao tác scene, tạo/hủy object hoặc API không an toàn với luồng trong callback. | Giới hạn logic vào chuẩn hóa field đơn giản; chuyển tác vụ sang công cụ Editor rõ ràng. |
| Prefab có trường bắt buộc `null` dù đã thêm `[SerializeField]`. | `SerializeField` cho phép lưu tham chiếu, không buộc người dùng gán. | Dùng `TryValidate`, Custom Editor hoặc cơ chế cấp tham chiếu runtime. |
| Editor script biên dịch lỗi trên Android/iOS. | Mã `UnityEditor` nằm trong assembly runtime. | Đặt file trong `Editor`/assembly Editor-only, hoặc tổ chức điều kiện biên dịch đúng. |
| Một instance prefab giữ giá trị cũ sau khi sửa asset. | Có override ở instance hoặc variant. | Xem Overrides, Apply/Revert đúng cấp theo mục đích. |
| Lỗi trong một phần tử của danh sách bị bỏ qua. | Chỉ kiểm tra tổng số phần tử, không kiểm tra `null`/trùng/giá trị từng phần tử. | Duyệt toàn danh sách, báo index và quy tắc vi phạm. |
| Cấu hình hợp lệ trong Editor nhưng gameplay vẫn sai. | Thiếu kiểm tra logic liên hệ với scene, asset, animation, vật lý hoặc dữ liệu tải vào. | Test theo tình huống thật, dùng log có ngữ cảnh và Profiler nếu liên quan hiệu năng. |

## 12. Thực hành: xây dựng cấu hình wave có thể kiểm tra ngay trong Inspector

**Tình huống:** nhóm phát triển game Unity cần tạo một đợt kẻ địch với cấu hình mặc định: **ít nhất 2**, **nhiều nhất 6** kẻ địch, bán kính xuất hiện **5 đơn vị thế giới**, khoảng thời gian giữa hai lần sinh **1 giây**, một prefab kẻ địch và một Transform làm tâm spawn.

### Yêu cầu thực hiện

1. Tạo `WaveController` trong scene, thêm script `WaveSpawnSettings`; xem các trường xuất hiện dưới hai nhóm số lượng/thời gian và một nhóm tham chiếu.
2. Tạo prefab kẻ địch đơn giản, kéo vào `Enemy Prefab`; tạo child `SpawnCenter` và kéo vào `Spawn Center`. Giải thích vì sao tham chiếu tới child có thể được lưu trong cùng prefab `WaveController` khi chuyển thành asset.
3. Nhập các giá trị biên và ghi kết quả: `Min Enemies = 0`, `Max Enemies = 1`, `Spawn Radius = -2`, `Interval Seconds = 20`. Quan sát những giá trị nào được đưa về miền hợp lệ và vì sao.
4. Thiết lập lại `Min Enemies = 2`, `Max Enemies = 6`; sau đó nhập `Min Enemies = 9`. Theo `OnValidate` của bài, hãy dự đoán `Max Enemies` sẽ là bao nhiêu trước khi quan sát.
5. Tạm xóa `Enemy Prefab`, dùng menu ngữ cảnh **Kiểm tra cấu hình** và nút của Custom Editor; so sánh hai cách báo lỗi. Gán lại để kiểm tra thành công.
6. Tạo prefab `WaveController` rồi kéo hai instance vào scene. Chỉnh instance A thành `Min = 2, Max = 6`; instance B thành `Min = 4, Max = 10`. Kiểm tra override và giải thích vì sao A và B khác nhau dù dùng chung prefab.
7. Tạo asset `DifficultySettings` và gán tham chiếu vào một component sử dụng cấu hình này (có thể tạo một script thử chỉ chứa field `[SerializeField] private DifficultySettings difficulty;`). Quan sát việc nhiều component cùng trỏ đến một asset cấu hình.
8. Thử Play Mode với cấu hình hợp lệ rồi thiếu một tham chiếu để xác nhận `Awake()` báo lỗi và vô hiệu hóa component. Nếu cần build thử, kiểm tra rằng mã Custom Editor không nằm trong bản build và bộ quy tắc runtime vẫn hoạt động.

### Bảng đối chiếu các giá trị biên

| Giá trị nhập | Quy tắc được áp dụng | Kết quả kỳ vọng sau `OnValidate()`/UI Inspector |
| --- | --- | --- |
| `Min Enemies = 0` | Ít nhất 1. | `Min Enemies = 1`. |
| `Max Enemies = 1` trong khi `Min Enemies = 2` | Max không nhỏ hơn Min. | `Max Enemies = 2`. |
| `Spawn Radius = -2` | Bán kính không âm. | `Spawn Radius = 0`. |
| `Interval Seconds = 20` | Trong `0.1…10` giây. | `Interval Seconds = 10`. |
| `Min Enemies = 9`, `Max Enemies = 6` | Giữ `Max >= Min` bằng cách tăng Max. | `Min = 9`, `Max = 9`. |
| `Enemy Prefab = None` | Tham chiếu bắt buộc. | `TryValidate()` trả `false`, báo thiếu prefab. |

Kết quả các bước phụ thuộc vào việc **field nào được chỉnh trước** vì `OnValidate()` có thể sửa ngay các field liên quan. Để kiểm tra từng trường hợp độc lập trong bảng, hãy trả các field về giá trị mặc định thích hợp trước mỗi lần thử. Đừng cộng dồn các ví dụ thành một trạng thái rồi mong mọi dòng trong bảng xuất hiện cùng lúc.

### Câu hỏi tự kiểm tra

1. `[SerializeField]` khác `[Range]` về trách nhiệm như thế nào?
2. Vì sao `Tooltip` và `Header` không thể thay thế kiểm tra thiếu prefab?
3. Khi `minEnemies > maxEnemies`, nên tự đổi giá trị hay thông báo lỗi? Điều gì quyết định lựa chọn?
4. Vì sao không nên gọi `Instantiate()` trong `OnValidate()` để “thử” một prefab vừa được gán?
5. Custom Editor có thể chạy trong bản build Android/iOS không? Mã xác thực quan trọng nên đặt ở đâu?
6. Vì sao `Health` hoặc `WaveSpawnSettings` cần kiểm tra runtime dù các trường đã có slider Inspector?
7. Khi đổi giá trị trên prefab asset nhưng một instance giữ giá trị cũ, nguyên nhân nào cần kiểm tra đầu tiên?
8. `[Serializable]` trên `LootSettings` có tự khiến lớp này được gọi `OnValidate()` như `MonoBehaviour` không?
9. Sự khác biệt giữa cấu hình trên `ScriptableObject` asset và trạng thái máu/đạn đang dùng của một nhân vật là gì?
10. Nếu danh sách spawn point có `5` phần tử nhưng phần tử thứ ba bằng `null`, kiểm tra chỉ bằng `Count > 0` có đủ không?

**Gợi ý trả lời:** (1) `SerializeField` chọn field được Unity lưu; `Range` tạo giới hạn nhập phù hợp cho field số trong Inspector. (2) Chúng chỉ hướng dẫn/trình bày. (3) Tùy quy tắc thiết kế và mức độ an toàn của tự sửa; phải nhất quán, minh bạch. (4) `OnValidate` có thể chạy nhiều lúc/luồng không phù hợp cho thao tác tạo scene object. (5) Không; nên dùng `TryValidate` hoặc API runtime riêng, Editor chỉ gọi chung chúng để hỗ trợ người thiết kế. (6) Dữ liệu có thể bị thay đổi hoặc nhận từ nguồn ngoài Editor. (7) Instance/variant overrides. (8) Không; dữ liệu serializable thông thường không tự nhận callback đó. (9) Asset cấu hình có thể được chia sẻ, còn trạng thái runtime thuộc phiên chơi/instance. (10) Không; cần kiểm tra từng phần tử và báo chỉ số lỗi.

## Kết luận

Thiết lập ràng buộc bằng **Inspector attributes** giúp dữ liệu của scene, GameObject và prefab dễ nhập và ít sai hơn. `OnValidate()` thích hợp để chuẩn hóa những field đơn giản trong Editor; **phương thức xác thực tường minh** giúp báo lỗi liên quan nhiều trường hoặc tham chiếu và được gọi lại khi gameplay sử dụng dữ liệu. Custom Editor và `ScriptableObject` mở rộng khả năng kiểm tra, trình bày và chia sẻ cấu hình giữa nhiều prefab/scene. Khi tách rõ **dữ liệu thiết kế**, **trạng thái runtime** và **dữ liệu lưu tiến trình**, đồng thời kiểm tra override và bản build trên thiết bị đích, người phát triển Unity có thể giảm lỗi cấu hình trước khi tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và các hệ thống trò chơi phức tạp hơn.
