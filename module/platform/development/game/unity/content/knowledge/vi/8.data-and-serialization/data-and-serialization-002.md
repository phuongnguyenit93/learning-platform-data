# Sử dụng SerializeField, thuộc tính Inspector và cấu hình dữ liệu

## Mục tiêu học tập

Trong Unity, lập trình viên thường muốn **giữ dữ liệu của component ở phạm vi `private`** để tránh mã khác sửa tùy tiện, đồng thời vẫn cho người thiết kế màn chơi điều chỉnh thông số ngay trong **Inspector**. `[SerializeField]` và các thuộc tính hiển thị Inspector giúp thực hiện điều đó, nhưng chúng chỉ phát huy hiệu quả khi ta hiểu **Unity lưu dữ liệu gì, giá trị nào được ưu tiên và lúc nào cần kiểm tra tính hợp lệ**.

Sau bài này, bạn có thể:

1. Phân biệt **field được Unity serialize**, **property C#**, dữ liệu chỉ tồn tại khi chạy và giá trị hiển thị trên Inspector.
2. Dùng `[SerializeField]` cùng `[Header]`, `[Tooltip]`, `[Range]`, `[Min]`, `[TextArea]` và `[HideInInspector]` đúng mục đích.
3. Cấu hình dữ liệu cho `MonoBehaviour` trên GameObject/prefab và `ScriptableObject` cho nhiều đối tượng dùng chung.
4. Sử dụng `[Serializable]`, `List<T>`, tham chiếu asset/component và nhận biết các giới hạn serialization theo phiên bản Unity.
5. Kiểm tra dữ liệu bằng `OnValidate` và kiểm tra lại ở runtime, tránh giả định Inspector luôn bảo đảm tính đúng đắn.
6. Bảo toàn dữ liệu khi đổi tên field, quản lý prefab override và kiểm thử cấu hình khi build lên thiết bị đích.

Đây là bài thuộc chương **Dữ liệu và serialization**, phục vụ module **GAME_UNITY**: phát triển trò chơi bằng Unity với scene, GameObject, prefab, hành vi C# và `MonoBehaviour`, cùng cấu hình vật lý, hình ảnh, âm thanh, quản lý tài nguyên và hiệu năng.

> **Lưu ý phiên bản:** tài liệu dưới đây dùng quy tắc Unity 6, đồng thời chỉ rõ điểm thay đổi tại **Unity 6.6** liên quan đến `Dictionary<TKey, TValue>`. Trước khi áp dụng một API hoặc thuộc tính mới, đối chiếu với tài liệu đúng phiên bản Unity Editor của dự án.

---

## 1. Serialization và Inspector liên quan với nhau ra sao?

**Serialization** là quá trình Unity chuyển dữ liệu từ các object thành dạng có thể lưu trữ/khôi phục. Unity dùng quá trình này để lưu scene, prefab, `ScriptableObject` và dữ liệu component; cũng sử dụng nó trong những thao tác như reload assembly hoặc hiển thị/sửa thuộc tính trong Inspector.

**Inspector** là giao diện Editor để xem và thay đổi các giá trị đã được Unity hỗ trợ hiển thị. Nói cách khác:

- **Serialization** quyết định một field có thể được lưu/khôi phục hay không.
- **Hiển thị trong Inspector** quyết định người dùng có thể chỉnh field đó qua giao diện mặc định hay không.
- **Phạm vi truy cập C#** (`private`, `public`) quyết định mã C# bên ngoài có được đọc/ghi field trực tiếp hay không.
- **Giá trị runtime** có thể thay đổi trong lúc Play, nhưng thay đổi này không tự trở thành hệ thống save game.

Ba vấn đề đầu tiên liên quan chặt chẽ, nhưng **không đồng nhất**. Một field có thể được serialize mà vẫn bị ẩn trong Inspector. Ngược lại, một C# property `public` không tự động xuất hiện trên Inspector.

### Ví dụ đầu tiên

~~~csharp
using UnityEngine;

public class PlayerMovement : MonoBehaviour
{
    public float publicSpeed = 4f;

    [SerializeField]
    private float privateSpeed = 5f;

    private float temporaryAcceleration = 2f;

    public float Speed => privateSpeed;
}
~~~

Trên Inspector mặc định của một component `PlayerMovement`:

| Thành viên | Unity serialize trong trường hợp thông thường? | Hiện trên Inspector mặc định? | Code bên ngoài truy cập trực tiếp? |
| --- | --- | --- | --- |
| `publicSpeed` | Có | Có | Có |
| `privateSpeed` có `[SerializeField]` | Có | Có | Không, vì `private` |
| `temporaryAcceleration` chỉ `private` | Không | Không | Không |
| `Speed` là property chỉ đọc | Không serialize property trực tiếp | Không | Có thể đọc qua getter |

Field `privateSpeed` vẫn được Unity lưu cùng component, dù mã ngoài không được sửa `privateSpeed` bằng cách truy cập trực tiếp. Đây là lý do **`[SerializeField] private` thường là lựa chọn mặc định tốt cho thông số thiết kế**.

Một thuộc tính Inspector không tự biến field thành property C#: `[SerializeField]` là **attribute của field**, không tạo setter, getter, xác thực hay sự kiện thay đổi.

## 2. Quy tắc cơ bản để Unity serialize field

Đối với serialization thông thường trên `MonoBehaviour` hoặc `ScriptableObject`, một field cần thỏa đồng thời:

1. Là field instance có phạm vi `public` **hoặc** có `[SerializeField]`.
2. Không phải `static`, `const` hoặc `readonly`.
3. Có kiểu dữ liệu mà Unity serializer của phiên bản đang dùng hỗ trợ.
4. Không bị loại khỏi serialization bằng `[System.NonSerialized]`.

| Khai báo | Kết quả thông thường | Giải thích |
| --- | --- | --- |
| `public int lives = 3;` | Được serialize và hiện trong Inspector | Field public, kiểu `int` được hỗ trợ. |
| `[SerializeField] private int lives = 3;` | Được serialize và hiện | Field private được cho phép rõ ràng. |
| `private int lives = 3;` | Không serialize và không hiện | Không có `[SerializeField]`. |
| `[HideInInspector] public int lives = 3;` | Vẫn serialize nhưng ẩn | Chỉ thay đổi hiển thị; vẫn có thể bị mã khác sửa do public. |
| `[System.NonSerialized] public int runtimeLives;` | Không serialize | Chủ động loại khỏi dữ liệu lưu, dù public. |
| `public static int TotalKills;` | Không serialize như field instance | Static thuộc lớp, không thuộc mỗi component/asset. |
| `[SerializeField] private readonly int id = 7;` | Không serialize theo quy tắc chuẩn | `readonly` không trở thành serialize được chỉ nhờ attribute. |
| `public int Lives { get; private set; }` | Không serialize property theo cách thông thường | Property không phải serialized field trực tiếp. |

**Ngoại lệ cần biết:** Unity có cơ chế serialization khi hot reload khác với lưu scene/prefab thông thường; một số field có thể được xử lý khác trong giai đoạn reload. Không dựa vào quan sát “vẫn giữ giá trị sau khi sửa script” để kết luận field đó được lưu ổn định trong scene hoặc prefab.

### Có thể serialize những kiểu dữ liệu nào?

Những kiểu phổ biến:

- `int`, `float`, `double`, `bool`, `string` và enum phù hợp.
- `Vector2`, `Vector3`, `Quaternion`, `Color`, `Rect`, `AnimationCurve` và các kiểu tích hợp được Unity hỗ trợ.
- Tham chiếu tới kiểu kế thừa `UnityEngine.Object`: `GameObject`, `Transform`, `AudioClip`, `Sprite`, `Material`, `ScriptableObject`…
- Struct/class tự định nghĩa được đánh dấu `[System.Serializable]` khi đáp ứng quy tắc kiểu.
- Mảng và `List<T>` có phần tử thuộc loại Unity hỗ trợ.

Ví dụ:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public struct LootEntry
{
    public string ItemId;

    [Min(1)]
    public int Quantity;
}

public class LootTableHolder : MonoBehaviour
{
    [SerializeField]
    private List<LootEntry> loot = new List<LootEntry>();
}
~~~

`[Serializable]` ở **kiểu `LootEntry`** cho phép Unity serialize các field phù hợp bên trong nó; `[SerializeField]` ở **field `loot`** cho phép Unity serialize và hiển thị danh sách trên component `LootTableHolder`. Hai attribute phục vụ hai tầng khác nhau.

### Dictionary thay đổi theo phiên bản Unity

Đây là một điểm đặc biệt dễ nhầm vì nhiều hướng dẫn cũ viết “Unity không serialize `Dictionary`”:

| Phiên bản Editor | Cách xử lý `Dictionary<TKey, TValue>` |
| --- | --- |
| **Trước Unity 6.6** | Serializer tích hợp không lưu trực tiếp dictionary theo cách thông thường; cần danh sách/cấu trúc trung gian hoặc `ISerializationCallbackReceiver`, hoặc giải pháp khác. |
| **Từ Unity 6.6, gồm Unity 6.7** | Unity hỗ trợ serialize trực tiếp một số dictionary với **kiểu khai báo chính xác `Dictionary<TKey, TValue>` và gắn `[SerializeField]`**; key/value phải thuộc kiểu được phép. Inspector hỗ trợ chỉnh cặp khóa/giá trị. |

Ví dụ **chỉ dành cho bản hỗ trợ dictionary tích hợp**:

~~~csharp
using System.Collections.Generic;
using UnityEngine;

public class DamageLookup : MonoBehaviour
{
    [SerializeField]
    private Dictionary<string, float> damageByWeapon =
        new Dictionary<string, float>();
}
~~~

`[SerializeField]` **bắt buộc cả khi field dictionary là public** với cơ chế mới. Không dùng `[SerializeReference]` cho field dictionary. Hệ thống kiểm tra quy tắc serialization của Unity 6.7 sẽ cảnh báo/lỗi nếu cấu trúc không được hỗ trợ; đừng mặc định áp dụng ví dụ này cho Unity 2022 LTS hoặc Unity 6.3.

Các cấu trúc **đa tầng** như mảng hai chiều, mảng jagged, container lồng nhau hoặc các loại collection đặc biệt vẫn cần đọc quy tắc phiên bản và có thể phải bọc trong class/struct có `[Serializable]` hoặc dùng serialization tùy chỉnh.

Tham khảo [Serialization rules – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/rules) và [Dictionary serialization – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/dictionaries).

## 3. SerializeField và property: giữ quyền kiểm soát dữ liệu

### 3.1. Quy ước nên dùng

Một script có thể lưu thông số Inspector bằng `private`, rồi công bố khả năng đọc cho mã khác bằng property chỉ đọc:

~~~csharp
using UnityEngine;

public class PlayerStats : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int maxHealth = 100;

    private int currentHealth;

    public int MaxHealth => maxHealth;
    public int CurrentHealth => currentHealth;

    private void Awake()
    {
        // Runtime state bắt đầu từ config của Inspector.
        currentHealth = Mathf.Max(1, maxHealth);
    }

    public void TakeDamage(int damage)
    {
        if (damage <= 0)
            return;

        currentHealth = Mathf.Max(0, currentHealth - damage);
    }
}
~~~

Ý nghĩa:

- `maxHealth`: **cấu hình** được lưu trong scene/prefab và sửa qua Inspector.
- `currentHealth`: **trạng thái runtime** phát sinh trong khi chơi, không serialize do chỉ là private field.
- `MaxHealth` và `CurrentHealth`: các **property để đọc**; không phải các field Inspector riêng.
- `TakeDamage`: API có kiểm soát để thay đổi máu; tránh công khai `public int currentHealth` rồi để script bất kỳ gán giá trị âm.

Nếu game muốn hiển thị `currentHealth` trên Inspector khi gỡ lỗi, có thể dùng một công cụ debug chuyên dụng. Việc thêm `[SerializeField]` vào một trạng thái chỉ để xem debug cần cân nhắc vì nó thay đổi vòng đời persistence của field. Nếu không muốn serialize, có thể xem bằng log/Debugger hoặc Custom Inspector có chủ đích.

### 3.2. Property có setter không tự nhận thao tác Inspector

C# property:

~~~csharp
public int MaxHealth
{
    get => maxHealth;
    set => maxHealth = Mathf.Max(1, value);
}
~~~

Setter này chạy khi code gọi `stats.MaxHealth = value`. Nhưng **Inspector mặc định chỉnh serialized field trực tiếp, không gọi getter/setter C#**. Do đó:

- `[Range]` hay `[Min]` hỗ trợ thao tác UI, **không thay thế validation ở runtime**.
- Setter riêng không bảo đảm mọi giá trị Inspector đều được kiểm tra.
- Nếu cần tránh dữ liệu sai từ Inspector, dùng `OnValidate` để kiểm tra field và vẫn kiểm tra khi sử dụng runtime.

Unity cũng hỗ trợ cú pháp đánh dấu **field hậu thuẫn của auto-property** trong một số trường hợp:

~~~csharp
[field: SerializeField]
public int StartingGold { get; private set; } = 50;
~~~

Đây là cách đánh dấu **backing field** do compiler sinh ra; không có nghĩa Unity serialize property như một cơ chế độc lập. Tên field tự sinh có thể không trực quan khi so sánh YAML/prefab. Với các cấu hình sống lâu trong dự án, một field private đặt tên rõ ràng thường dễ bảo trì hơn.

## 4. Thuộc tính Inspector thường dùng

Những attribute sau chủ yếu làm Inspector dễ đọc hoặc hạn chế thao tác chỉnh dữ liệu trong Editor.

| Attribute | Ví dụ | Vai trò |
| --- | --- | --- |
| `[SerializeField]` | `[SerializeField] private float speed;` | Cho phép serialize và hiển thị field private đủ điều kiện. |
| `[Header("Movement")]` | Đặt trước field | Thêm tiêu đề nhóm trong Inspector. |
| `[Tooltip("Units per second")]` | Đặt trước field | Hiện mô tả khi rê chuột, hữu ích để ghi đơn vị/ý nghĩa. |
| `[Range(0f, 20f)]` | Field `float` hoặc `int` | Thanh trượt và dải giá trị khi sửa qua Inspector. |
| `[Min(0f)]` | Field số | Quy định ngưỡng nhỏ nhất khi chỉnh Inspector. |
| `[Space(8)]` | Đặt trước field | Tạo khoảng trống để phân nhóm. |
| `[TextArea(2, 5)]` | Field `string` | Hộp nhập nhiều dòng, từ hai tới năm dòng hiển thị. |
| `[Multiline(4)]` | Field `string` | Kiểu nhập chuỗi nhiều dòng. |
| `[HideInInspector]` | Field vốn được serialize | Ẩn khỏi Inspector mà không ngăn serialization. |
| `[System.NonSerialized]` | Field public | Loại field khỏi serialization thông thường. |
| `[FormerlySerializedAs("oldName")]` | Field đã đổi tên | Giúp đọc lại dữ liệu lưu dưới tên cũ. |

Ví dụ hiển thị:

~~~csharp
using UnityEngine;

public class ProjectileSettings : MonoBehaviour
{
    [Header("Di chuyển")]
    [Tooltip("Tốc độ bay theo đơn vị Unity/giây.")]
    [SerializeField, Min(0f)]
    private float speed = 12f;

    [Space(8)]
    [Header("Sát thương")]
    [Tooltip("Hệ số chí mạng từ 0 đến 1.")]
    [SerializeField, Range(0f, 1f)]
    private float criticalChance = 0.15f;

    [SerializeField, Min(1)]
    private int baseDamage = 10;

    [Header("Hiển thị")]
    [SerializeField]
    private Color trailColor = Color.cyan;

    [SerializeField, TextArea(2, 4)]
    private string designerNote = "Đạn của nhân vật chính.";
}
~~~

Cách nhóm field giúp level designer nhận diện thông số cần chỉnh mà không phải mở mã C#. Đặt tooltip có **đơn vị** để tránh nhầm “12” là 12 mét/giây, 12 pixel/frame hay 12 giây.

**Giới hạn thiết kế:** `[Range]` tác động đến cách người dùng nhập thông số từ Inspector, còn giá trị có thể thay đổi bởi code, dữ liệu nạp hoặc một quy trình tùy chỉnh. Với ràng buộc nghiệp vụ quan trọng, hãy kiểm tra giá trị tại điểm sử dụng.

### Không nên lạm dụng HideInInspector

~~~csharp
[HideInInspector]
public int currentScore;
~~~

`currentScore` vẫn là field public được serialize, chỉ bị ẩn khỏi Inspector. Nếu mục tiêu của bạn là trạng thái runtime và không muốn Unity lưu nó, hãy dùng field private không có `[SerializeField]`, hoặc `[NonSerialized]` cho public field trong trường hợp thật sự cần thiết.

**Ẩn Inspector không đồng nghĩa với bảo mật**: dữ liệu vẫn có thể nằm trong asset/scene theo cơ chế serialization, và mã C# có thể đọc/ghi nếu mức truy cập cho phép.

## 5. Tạo cấu hình dữ liệu nhiều trường với Serializable

Thường một vũ khí không chỉ có “damage”; nó còn có tốc độ bắn, âm thanh và hiệu ứng. Ta có thể gom các thông số thành một kiểu dữ liệu có cấu trúc:

~~~csharp
using System;
using UnityEngine;

[Serializable]
public class WeaponTuning
{
    [Min(1)] public int BaseDamage = 10;
    [Min(0.1f)] public float ShotsPerSecond = 2f;
    [Range(0f, 1f)] public float CriticalChance = 0.1f;
    public AudioClip FireSound;
}

public class WeaponController : MonoBehaviour
{
    [SerializeField]
    private WeaponTuning tuning = new WeaponTuning();

    public int BaseDamage => tuning.BaseDamage;

    private void Awake()
    {
        // Bảo vệ code runtime trước dữ liệu không hợp lệ.
        tuning.BaseDamage = Mathf.Max(1, tuning.BaseDamage);
        tuning.ShotsPerSecond =
            Mathf.Max(0.1f, tuning.ShotsPerSecond);
        tuning.CriticalChance =
            Mathf.Clamp01(tuning.CriticalChance);
    }
}
~~~

Khi gắn `WeaponController` vào một GameObject, Inspector hiển thị nhóm `tuning` để sửa các field con. `[Serializable]` giúp Unity biết cách lưu `WeaponTuning`; không cần biến tất cả field thành `public` ở lớp `WeaponController`.

Dùng một class dữ liệu lồng bên trong không tự động tạo asset độc lập để nhiều prefab dùng chung. Với serialization mặc định **inline/by value**, mỗi host giữ bản dữ liệu được lưu như giá trị của chính nó. Khi cần **cùng một nguồn cấu hình** cho nhiều prefab, hãy cân nhắc `ScriptableObject`.

### Inline value, SerializeReference và UnityEngine.Object reference

| Cách lưu | Phù hợp | Hành vi liên quan |
| --- | --- | --- |
| `[Serializable]` class/struct thông thường trong field | Dữ liệu đơn giản lồng trong một component. | Custom class thường serialize **inline**; nếu hai field trỏ cùng một instance managed, chúng không nhất thiết giữ cùng identity sau khi deserialize. |
| `[SerializeReference]` | Cần polymorphism, `null` thực, chia sẻ identity trong **cùng host** hoặc đồ thị có chu trình. | Unity lưu managed reference theo host, có overhead; không biến object thành asset dùng chung giữa nhiều GameObject. |
| Field kiểu `UnityEngine.Object` (`Sprite`, `AudioClip`, `ScriptableObject`, prefab…) | Cần tham chiếu tới một Unity asset/object riêng. | Unity serialize **tham chiếu tới object**, không nhúng toàn bộ nội dung object khác vào field. |

Một ví dụ `[SerializeReference]` cho dữ liệu đa hình:

~~~csharp
using System;
using UnityEngine;

[Serializable]
public abstract class RewardRule
{
    public string RuleId;
}

[Serializable]
public sealed class GoldReward : RewardRule
{
    public int Amount = 20;
}

public class RewardHolder : MonoBehaviour
{
    [SerializeReference]
    private RewardRule reward = new GoldReward();
}
~~~

Kiểu khai báo là `RewardRule` nhưng instance có thể là `GoldReward`, với điều kiện lớp triển khai được Unity hỗ trợ. Giao diện chỉnh **kiểu concrete** của managed reference trong Inspector tùy phiên bản Editor hoặc công cụ Inspector; đừng hứa rằng mọi bản Unity đều có cùng trình chọn kiểu.

Với dữ liệu cấu hình bình thường, **ưu tiên inline** để đơn giản. Chỉ dùng managed reference khi thật sự cần identity/polymorphism; với dữ liệu chia sẻ giữa các prefab/scene, `ScriptableObject` thường dễ quản lý hơn.

## 6. ScriptableObject: tách cấu hình chung khỏi GameObject

Giả sử game có 15 enemy prefab, tất cả dùng cùng bộ thông số “Goblin thường”. Nếu mỗi prefab có một bản sao `baseDamage`, `maxHealth` và `moveSpeed` thì việc cân bằng game cần chỉnh nhiều nơi. Một **`ScriptableObject` asset** giúp lưu cấu hình tập trung:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "EnemyConfig",
    menuName = "Game/Enemy Config")]
public sealed class EnemyConfig : ScriptableObject
{
    [Header("Chỉ số")]
    [SerializeField, Min(1)]
    private int maxHealth = 60;

    [SerializeField, Min(0f)]
    private float moveSpeed = 3.5f;

    [SerializeField, Min(0)]
    private int contactDamage = 8;

    [Header("Tài nguyên")]
    [SerializeField]
    private Sprite portrait;

    [SerializeField]
    private AudioClip hitSound;

    public int MaxHealth => maxHealth;
    public float MoveSpeed => moveSpeed;
    public int ContactDamage => contactDamage;
    public Sprite Portrait => portrait;
    public AudioClip HitSound => hitSound;

    private void OnValidate()
    {
        maxHealth = Mathf.Max(1, maxHealth);
        moveSpeed = Mathf.Max(0f, moveSpeed);
        contactDamage = Mathf.Max(0, contactDamage);
    }
}
~~~

Tạo component dùng dữ liệu:

~~~csharp
using UnityEngine;

public sealed class EnemyActor : MonoBehaviour
{
    [SerializeField]
    private EnemyConfig config;

    private int currentHealth;
    private float moveSpeed;

    private void Awake()
    {
        if (config == null)
        {
            Debug.LogError(
                "EnemyActor chưa được gán EnemyConfig.",
                this);
            enabled = false;
            return;
        }

        // Sao chép config sang runtime state khi cần thay đổi.
        currentHealth = Mathf.Max(1, config.MaxHealth);
        moveSpeed = Mathf.Max(0f, config.MoveSpeed);
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || currentHealth <= 0)
            return;

        currentHealth = Mathf.Max(0, currentHealth - amount);
    }
}
~~~

### Các bước tạo trong Unity Editor

1. Lưu `EnemyConfig.cs` và `EnemyActor.cs`, đợi Unity compile không có lỗi.
2. Trong **Project**, chọn **Assets > Create > Game > Enemy Config** (tên đường dẫn do `CreateAssetMenu` quy định).
3. Đặt tên asset, ví dụ `GoblinBasic.asset`; điền `Max Health = 60`, `Move Speed = 3.5` và `Contact Damage = 8`.
4. Tạo prefab Enemy có `EnemyActor`, kéo `GoblinBasic.asset` từ Project vào field `Config` trong Inspector.
5. Tạo hai instance của prefab trong scene. Cả hai đọc chung asset cấu hình, nhưng mỗi instance có **currentHealth riêng**.
6. Sửa `GoblinBasic.asset` thành `Max Health = 80`, kiểm tra các instance mới tạo hoặc reset từ config có dùng giá trị mới. Nếu sửa khi đang Play, cần xác định rõ khi nào instance đọc lại asset; ví dụ trên chỉ sao chép trong `Awake`.

### Điều gì được chia sẻ, điều gì không?

~~~mermaid
flowchart TD
    Config["GoblinBasic.asset<br/>EnemyConfig<br/>MaxHealth = 60"]
    A["Enemy instance A<br/>currentHealth = 45"]
    B["Enemy instance B<br/>currentHealth = 60"]
    C["Enemy instance C<br/>currentHealth = 20"]
    Config --> A
    Config --> B
    Config --> C
~~~

Các Enemy dùng cùng **cấu hình asset**, còn máu hiện tại là **trạng thái của từng instance**. Tuyệt đối không trừ máu trực tiếp trên `EnemyConfig.maxHealth` cho từng con quái: khi đó mọi đối tượng dùng asset đều có nguy cơ chịu tác động chung.

**ScriptableObject không tự là save game.** Trong bản build, thay đổi nội dung một asset lúc chạy không có nghĩa Unity tự ghi asset ngược vào file để lần mở game sau vẫn giữ. Muốn lưu tiến độ, thiết kế save data riêng (ví dụ JSON/File hoặc dịch vụ lưu trạng thái được kiểm soát). Các asset reference cũng có thể tác động đến đóng gói nội dung và sử dụng bộ nhớ: không lưu catalog asset khổng lồ chỉ vì Inspector kéo thả tiện.

## 7. OnValidate và kiểm soát giá trị

`OnValidate()` là callback **chỉ dùng trong Editor** mà Unity gọi khi dữ liệu serialized thay đổi hoặc khi script được tải, import, vào Play Mode hay thực hiện một số thao tác Editor khác. Tần suất và thời điểm có thể khác nhau.

Cách dùng phù hợp:

~~~csharp
using UnityEngine;

public class ProjectileBalance : MonoBehaviour
{
    [SerializeField] private float lifetime = 3f;
    [SerializeField] private float speed = 12f;

    private void OnValidate()
    {
        lifetime = Mathf.Max(0.1f, lifetime);
        speed = Mathf.Max(0f, speed);
    }

    private void Awake()
    {
        // Lớp phòng vệ runtime, kể cả khi thông số
        // được gán qua code hoặc bản build không gọi OnValidate.
        lifetime = Mathf.Max(0.1f, lifetime);
        speed = Mathf.Max(0f, speed);
    }
}
~~~

**Không nên làm trong `OnValidate`:**

- Tự động `Instantiate`/`Destroy` hàng loạt GameObject, thay đổi scene hierarchy của đối tượng khác.
- Gọi API Unity không an toàn với thread, xử lý render/camera hoặc thao tác có thể được gọi ở luồng tải.
- Truy xuất mạng, đọc file lớn, tính toán nặng hay ghi asset như một thao tác implicit.
- Giả định callback này luôn chạy đúng một lần hoặc luôn ở main thread.

Tài liệu Unity nêu `OnValidate` có thể được gọi thường xuyên và **trên luồng khác main thread**. Vì vậy hãy giữ hàm này nhỏ, chủ yếu kiểm tra/chỉnh field số/chữ của **chính object**. `OnValidate` không tự bảo đảm rằng các chỉnh sửa của nó đã được lưu vào scene/asset trên đĩa; lưu phụ thuộc vào quá trình lưu trữ của Editor. Nếu cần công cụ chỉnh cấu trúc Editor phức tạp, dùng editor tooling chuyên biệt và quản lý Undo/dirty/save đúng cách.

### Validation theo tầng

| Lớp | Mục đích | Ví dụ |
| --- | --- | --- |
| Inspector attribute | Hướng dẫn thao tác khi người dùng chỉnh dữ liệu. | `[Range(0f, 1f)]` cho xác suất. |
| `OnValidate` | Phát hiện/chặn giá trị sai khi chỉnh trong Editor. | Không cho `speed` âm. |
| Kiểm tra runtime | Bảo vệ gameplay khỏi dữ liệu gán bằng code, save không hợp lệ hoặc dữ liệu cũ. | `Mathf.Clamp01(chance)` khi tính xác suất. |
| Kiểm thử scene/prefab/build | Phát hiện lỗi thiếu reference, sai unit và sai hành vi trên thiết bị thật. | Prefab không có AudioSource, config chưa gán. |

**Không thay thế runtime validation bằng các thuộc tính trang trí Inspector**. Một file save cũ hoặc mã nguồn bên ngoài Inspector có thể tạo giá trị khác với dải đang hiển thị.

## 8. Giá trị trong Inspector, giá trị khởi tạo trong code và prefab override

Giả sử code ban đầu:

~~~csharp
[SerializeField] private int maxHealth = 100;
~~~

Bạn gắn script lên một prefab, dùng Inspector đổi thành `maxHealth = 150` rồi lưu. Sau đó sửa code thành:

~~~csharp
[SerializeField] private int maxHealth = 80;
~~~

Khi mở lại **prefab đã lưu giá trị 150**, Unity tiếp tục dùng **giá trị serialized đã lưu**, không tự thay bằng 80. Giá trị mặc định được viết trong code chủ yếu có tác dụng khi khởi tạo object/field mới hoặc khi dữ liệu chưa có giá trị đã lưu tương ứng.

### Phân biệt ba cấp độ cấu hình

| Cấp độ | Nơi sửa | Tác động |
| --- | --- | --- |
| **Giá trị khởi tạo trong code** | Field initializer trong script C#. | Gợi ý mặc định khi tạo object mới/không có giá trị serialized tương ứng. |
| **Prefab asset** | Chỉnh trong Prefab Mode hoặc apply có chủ đích. | Ảnh hưởng các prefab instance chưa override field đó. |
| **Prefab instance override** | Chỉnh một instance trong scene. | Có ưu tiên hơn giá trị từ prefab asset cho instance đó. |

Nếu chỉnh `maxHealth` trên một instance từ `150` thành `200`, rồi đổi prefab asset về `120`, instance vẫn có thể giữ `200` do **override**. Trong Inspector, xem mục **Overrides**, chọn **Revert** nếu muốn dùng lại giá trị prefab, hoặc **Apply** khi thật sự muốn cập nhật asset. Hãy cân nhắc ảnh hưởng đến toàn bộ scene trước khi Apply một override.

Một số giá trị như root Transform của prefab có cách ghi nhận override riêng; không suy mọi thuộc tính Transform đều được xử lý giống các field gameplay thông thường.

### Giá trị ở Play Mode

- Thử chỉnh trường `moveSpeed` khi đang Play giúp quan sát tác động nhanh, nhưng thay đổi runtime thường **không được xem là cấu hình đã lưu để phát hành**.
- Khi thoát Play Mode, scene/prefab có thể trở lại trạng thái trước khi Play tùy loại đối tượng và workflow Editor. Muốn giữ một thiết lập, chỉnh ở Edit Mode hoặc áp dụng thay đổi đúng cách và xác nhận bằng việc lưu.
- `ScriptableObject` asset có cơ chế lưu Editor khác scene instance; nếu sửa asset lúc Play, cần kiểm soát việc lưu và khôi phục cấu hình. Đừng coi hành vi của Play Mode trên asset như một hợp đồng save game runtime.

Tham khảo [Prefab overrides – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/working-with-gameobjects/prefabs/override/prefab-instance-overrides).

## 9. Đổi tên field mà không làm mất cấu hình cũ

Một thay đổi nhỏ về tên field C# có thể làm dữ liệu serialized cũ không còn map tới đúng field mới. Ví dụ nhiều prefab đang lưu `attackPower`:

~~~csharp
using UnityEngine;

public class EnemyAttack : MonoBehaviour
{
    [SerializeField] private int attackPower = 12;
}
~~~

Nếu bạn đổi field thành `baseDamage` mà không có kế hoạch chuyển đổi, giá trị đã chỉnh trên prefab có thể bị bỏ lỡ khi deserialize. Dùng `[FormerlySerializedAs]`:

~~~csharp
using UnityEngine;
using UnityEngine.Serialization;

public class EnemyAttack : MonoBehaviour
{
    [FormerlySerializedAs("attackPower")]
    [SerializeField, Min(0)]
    private int baseDamage = 12;
}
~~~

Điều kiện áp dụng:

1. Có `using UnityEngine.Serialization;`.
2. Đặt **tên field cũ chính xác** trong `FormerlySerializedAs`.
3. Giữ kiểu dữ liệu và cấu trúc tương thích nếu có thể; đổi kiểu phức tạp có thể cần migration riêng.
4. Mở prefab/scene và xác minh những giá trị đã custom từ trước còn đúng, rồi lưu thay đổi có kiểm soát.
5. Kiểm tra các prefab variant và instance override. Đừng chỉ thử trên một GameObject mới vì nó không chứa dữ liệu cũ.

`FormerlySerializedAs` giúp đổi tên field trong dữ liệu serialized; nó không tự đổi tên mọi API C#, JSON save game bên ngoài Unity hoặc cấu trúc data tùy biến. Nếu một field mới trùng tên cũ được giữ làm alias, có thể gây xung đột tên serialization; tránh duy trì hai tên cùng ánh xạ tới một giá trị.

## 10. Tránh những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Field private không hiện trong Inspector | Chưa gắn `[SerializeField]`, thuộc tính bị ẩn hoặc kiểu không được hỗ trợ. | Kiểm tra declaration và serialization rules của đúng Editor. |
| Property `public int Health { get; set; }` không hiện | Inspector không serialize trực tiếp property. | Dùng private serialized backing field hoặc `[field: SerializeField]` khi phù hợp. |
| Giá trị mã mặc định đã sửa nhưng prefab vẫn giữ số cũ | Prefab/scene đã lưu giá trị serialized hoặc có override. | Kiểm tra prefab asset/instance Overrides và Revert/Apply. |
| `[Range]` không chặn giá trị âm do code gán | Thuộc tính Inspector không bảo vệ runtime. | Validate trong setter/phương thức sử dụng, `Awake`, cấu hình runtime. |
| Field `readonly` hoặc `static` không được lưu | Bị loại khỏi serialization thông thường. | Tách config instance khỏi state class/static. |
| Class lồng không mở field trên Inspector | Thiếu `[Serializable]` hoặc một field bên trong có kiểu không hỗ trợ. | Đánh dấu class/struct và dùng field serializable. |
| Dictionary không lưu ở Unity cũ | Tính năng built-in chỉ hỗ trợ từ Unity 6.6. | Dùng cấu trúc trung gian + callback hoặc nâng cấp với kiểm thử phù hợp. |
| Dictionary không lưu ở Unity 6.7 | Thiếu `[SerializeField]`, khai báo kiểu không đúng hoặc key/value không hợp lệ. | Dùng field `Dictionary<TKey,TValue>` chính xác, gắn attribute, xem cảnh báo analyzer. |
| Tham chiếu asset/component hiện **Missing** | Asset/script bị xóa, thay GUID, hoặc scene/prefab bị thay đổi. | Khôi phục asset và `.meta` nếu cần, gán lại reference và xem Console. |
| Inspector chỉnh field nhưng setter C# không chạy | Unity chỉnh serialized field trực tiếp. | Đặt validation ở nơi thích hợp, không dựa vào setter được gọi. |
| OnValidate gây lag hoặc lỗi lúc import | Gọi API nặng hoặc không an toàn với thread. | Chỉ xác thực field cục bộ, chuyển công việc phức tạp sang Editor tool. |
| Hai enemy cùng mất máu khi một enemy bị trúng đòn | Ghi currentHealth trực tiếp vào ScriptableObject dùng chung. | Tách cấu hình asset và runtime state trên từng instance. |
| Nâng cấp/đổi tên field làm mất dữ liệu | Tên field serialized thay đổi, migration không chuẩn. | `FormerlySerializedAs` và kiểm thử prefab/scene cũ có override. |

### Lỗi quan trọng về tham chiếu scene và asset

Serialized reference tới `GameObject` hoặc `Transform` của một scene **không phải định danh bền vững của đối tượng sau khi scene bị unload**. Một `MonoBehaviour` của scene mới nên được gán reference mới từ scene hiện tại, hoặc nhận object sau khi spawner tạo nó. Nếu dùng `ScriptableObject` asset làm cấu hình chia sẻ, ưu tiên **tham chiếu asset** và ID ổn định; đừng cố dùng asset làm nơi lưu con trỏ tới các scene object sinh tạm thời.

## 11. Bài thực hành: cấu hình ba enemy prefab

### Đề bài

Bạn đang xây dựng game 2D dùng Unity. Scene `Forest` có ba enemy prefab cùng loại: `GoblinSmall`, `GoblinFast` và `GoblinElite`. Cả ba có `EnemyActor : MonoBehaviour`, `SpriteRenderer` và `AudioSource`. Level designer muốn chỉnh thông số qua Inspector mà không sửa code.

Giả định dữ liệu thiết kế:

| Prefab | Máu tối đa | Tốc độ (Unity unit/giây) | Sát thương chạm |
| --- | ---: | ---: | ---: |
| `GoblinSmall` | 40 | 2.5 | 5 |
| `GoblinFast` | 35 | 4.5 | 4 |
| `GoblinElite` | 120 | 2.0 | 15 |

Mỗi enemy có **máu hiện tại riêng** khi gameplay chạy. `GoblinFast` và `GoblinSmall` dùng chung một `AudioClip` bị trúng đòn. Scene dùng hai instance của `GoblinSmall` và một instance mỗi loại còn lại.

**Yêu cầu:**

1. Tạo một script `MonoBehaviour` với các **private field** cho cấu hình và dùng `[SerializeField]` để chỉnh trong Inspector.
2. Dùng `[Header]`, `[Tooltip]` và `[Min]` cho máu, tốc độ, sát thương; ghi rõ đơn vị tốc độ.
3. Cho phép tham chiếu `AudioSource` trên prefab bằng field được serialize, nhưng xử lý null an toàn khi chưa gán.
4. Khởi tạo `currentHealth` bằng `maxHealth` khi đối tượng được tạo; khi nhận damage, chỉ đổi máu của instance bị đánh.
5. Tạo ba prefab và nhập các giá trị đúng bảng. Đặt hai instance GoblinSmall trong scene với vị trí khác nhau.
6. Đổi máu một instance `GoblinSmall` từ 40 thành 50; quan sát prefab override và thử Revert. Giải thích vì sao đổi giá trị khởi tạo ở code không tự cập nhật mọi prefab đã lưu.
7. **Mở rộng:** chuyển thông số từ các prefab sang ba `EnemyConfig : ScriptableObject` assets, để prefab tham chiếu config. Kiểm tra việc sửa một asset ảnh hưởng đến những instance nào và khi nào runtime state đọc lại dữ liệu.
8. Đổi tên field `maxHealth` thành `maximumHealth` bằng `[FormerlySerializedAs("maxHealth")]`, rồi kiểm tra dữ liệu cũ trên prefab/scene đã lưu.
9. Thử gán giá trị âm vào field bằng code để chứng minh `[Min]` trong Inspector **không tự thay thế** runtime validation.
10. Ghi kết quả kiểm tra trong Editor và, nếu có môi trường, build trên thiết bị đích để đánh giá sprite, âm thanh và ảnh hưởng của các config/asset references.

### Gợi ý tự đối chiếu

- Các thông số cấu hình có `[SerializeField] private`; code bên ngoài không trực tiếp đổi field tùy ý.
- Có phân biệt **config serialized** với **runtime state**; máu hiện tại không được ghi chung lên ScriptableObject.
- Values của ba prefab đúng bảng, không tự cộng dồn hoặc suy ra giá trị ngoài đề.
- Một prefab instance override có thể giữ giá trị riêng dù prefab asset thay đổi; Revert đưa nó về giá trị từ asset.
- Có xác thực dữ liệu trong runtime; không chỉ dựa vào `Min` hoặc `Range`.
- Việc đổi tên field duy trì được giá trị trên các prefab **có dữ liệu cũ** nhờ `FormerlySerializedAs`.
- Dữ liệu asset chỉ tồn tại bền vững theo cơ chế Editor/asset; sửa runtime không tự là save game.
- Reference `AudioSource` và `AudioClip` được kiểm tra trước khi dùng; Console không có lỗi thiếu component hoặc prefab.

## 12. Ghi nhớ và quy tắc áp dụng

~~~text
Thông số cần chỉnh trong Inspector?
  ├─ Riêng một component/prefab → [SerializeField] private field
  ├─ Nhiều field hợp thành một nhóm → [Serializable] class/struct
  ├─ Nhiều prefab cùng dùng cấu hình → ScriptableObject asset
  └─ Chỉ dùng trong runtime → private field không serialize
                   hoặc class state tách riêng

Giá trị có ràng buộc?
  ├─ Hỗ trợ người chỉnh → Header / Tooltip / Range / Min
  ├─ Kiểm tra dữ liệu trong Editor → OnValidate nhẹ, an toàn
  └─ Bảo vệ game chạy thật → runtime validation và test

Cần thay tên hoặc cấu trúc field?
  ├─ Rename đơn giản → FormerlySerializedAs
  └─ Đổi kiểu/cấu trúc lớn → kế hoạch migration và readback prefab
~~~

**Quy tắc nền tảng:** lưu **cấu hình thiết kế** ở field serializable có quyền truy cập phù hợp; giữ **trạng thái thay đổi mỗi phiên chơi** tách biệt; dùng ScriptableObject khi thật sự cần chia sẻ một nguồn dữ liệu; kiểm tra thay đổi Inspector và prefab override bằng dữ liệu thực tế. Cấu hình tốt giúp nhóm thiết kế game, lập trình, làm hình ảnh và âm thanh phối hợp mà ít gây sai lệch giữa Editor và bản build.

## Tài liệu chính thức

1. Unity, [Script serialization – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization) — cách Unity lưu và khôi phục dữ liệu.
2. Unity, [Serialization rules – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/rules) — các field và kiểu dữ liệu được hỗ trợ.
3. Unity, [How Unity uses serialization – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/how-unity-uses) — Inspector và quy tắc chỉnh field trực tiếp.
4. Unity, [SerializeField – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/serializefield) — serialize field private.
5. Unity, [Dictionary serialization – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/dictionaries) — điều kiện hỗ trợ dictionary từ Unity 6.6.
6. Unity, [Serialization rules analyzer – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/analyzer) — phát hiện field/dictionary không hợp lệ.
7. Unity, [RangeAttribute – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/rangeattribute) — điều chỉnh giá trị bằng slider trên Inspector.
8. Unity, [MonoBehaviour.OnValidate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour/onvalidate) — kiểm tra field trong Editor và giới hạn về thread.
9. Unity, [ScriptableObject data assets – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/scripting/get-started/fundamental-unity-types/scriptable-object) — cấu hình dùng chung và vòng đời asset.
10. Unity, [Prefab instance overrides – Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/working-with-gameobjects/prefabs/override/prefab-instance-overrides) — quyền ưu tiên của override và Apply/Revert.
11. Unity, [FormerlySerializedAsAttribute](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/serialization/formerlyserializedasattribute) — đổi tên field mà vẫn đọc dữ liệu serialized cũ.

> Khi đưa cấu hình vào game đã phát hành, kiểm tra đầy đủ prefab, scene, mã gameplay, âm thanh, quản lý asset và hiệu năng trên thiết bị đích. Một thiết lập “hiển thị đúng trong Inspector” mới chỉ là bước đầu của kiểm thử.
