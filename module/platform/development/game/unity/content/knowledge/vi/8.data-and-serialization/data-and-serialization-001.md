# Hiểu dữ liệu nào được Unity serialize và hiển thị trong Inspector

Khi tạo một GameObject, gắn script C# và đặt giá trị trong **Inspector**, Unity cần biết giá trị nào được lưu lại để có thể khôi phục scene, prefab hoặc asset ở lần mở tiếp theo. Cơ chế này gọi là **serialization**: chuyển trạng thái của những trường dữ liệu được hỗ trợ thành biểu diễn có thể lưu và nạp lại. Điểm dễ nhầm là **một biến tồn tại khi chương trình chạy chưa chắc được serialize**, và **một dữ liệu được serialize chưa chắc đang hiển thị trong Inspector**.

Bài học thuộc chương **Dữ liệu và serialization** của module **GAME_UNITY**. Khi phát triển trò chơi Unity bằng scene, GameObject, prefab, script C#/MonoBehaviour và các asset hình ảnh, âm thanh, cấu hình, bạn cần biết chính xác phần dữ liệu nào là nội dung đã lưu và phần nào chỉ tồn tại tạm trong bộ nhớ. Đây cũng là cơ sở để tổ chức tài nguyên, lưu trạng thái trò chơi và kiểm thử bản dựng trên thiết bị đích.

Sau bài này, bạn có thể:

- Phân biệt **field được Unity serialize**, **field được Inspector hiển thị** và **giá trị runtime**.
- Dự đoán ảnh hưởng của `public`, `private`, `[SerializeField]`, `[HideInInspector]` và `[NonSerialized]`.
- Nhận biết kiểu dữ liệu Unity lưu trực tiếp, kiểu lưu bằng tham chiếu và những kiểu không được serializer mặc định hỗ trợ.
- Giải thích cách lớp `[Serializable]`, `[SerializeReference]`, `ScriptableObject` và prefab hoạt động.
- Tránh mất dữ liệu khi đổi tên field, thay cấu trúc dữ liệu hoặc nhầm thông số Inspector với dữ liệu save của người chơi.
- Tự tạo một scene thử nghiệm để chứng minh các quy tắc bằng cách lưu, mở lại, Play và dừng Play.

## 1. Serialization và Inspector có liên quan nhưng khác nhau

Ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dữ liệu được Unity serialize** | Unity ghi và khôi phục những field thuộc loại được hỗ trợ khi lưu/nạp scene, prefab hoặc asset. | `maxHealth` được lưu trong scene, danh sách vật phẩm trong prefab, cấu hình của một ScriptableObject. |
| **Field hiển thị trong Inspector mặc định** | Unity tạo ô để người phát triển xem/chỉnh những field phù hợp. | `public int health` hoặc `[SerializeField] private float speed` xuất hiện dưới component. |
| **Trạng thái runtime** | Giá trị tồn tại khi code đang chạy và có thể thay đổi do logic trò chơi. | Lượng sát thương đã nhận trong phiên, cache tính toán, trạng thái kết nối hoặc một Dictionary dùng để tra cứu. |

Thông thường, Inspector mặc định hiển thị các **field được serialize** (trừ khi có thuộc tính ẩn hoặc công cụ Inspector tùy chỉnh). Tuy nhiên, UI Inspector có thể hiển thị thông tin mà serializer không lưu nếu dự án viết **Custom Editor** hoặc **PropertyDrawer**. Vì vậy, không nên định nghĩa “đã serialize” chỉ bằng việc “tôi nhìn thấy một ô trên màn hình”.

**Unity serialize field, không tự serialize mọi C# property.** Ví dụ `public int Level { get; set; }` không tự động trở thành dữ liệu lưu/ô chỉnh trong Inspector chỉ vì nó là `public`. Ngoài ra, hệ thống lưu scene/prefab **khác** với việc tạo savegame JSON hoặc lưu tùy chọn bằng `PlayerPrefs`; một field được Unity serialize vào scene không có nghĩa trạng thái người chơi sẽ được tự động ghi vào ổ đĩa khi đang chơi.

## 2. Quy tắc chọn field

Đối với serializer mặc định của Unity, một field thường cần thỏa mãn đồng thời:

1. Là **field** của lớp/struct được Unity xử lý, **không** phải property thông thường.
2. **Không phải** `static`, `const` hoặc `readonly`.
3. Có độ truy cập **`public`**, hoặc nếu không public thì có **`[SerializeField]`**; đồng thời không bị loại trừ bằng `[NonSerialized]`.
4. Kiểu dữ liệu của field được Unity hỗ trợ, ví dụ `int`, `Vector3`, tham chiếu tới `UnityEngine.Object`, lớp được đánh dấu `[Serializable]` hoặc danh sách một chiều gồm phần tử phù hợp.

| Khai báo | Unity serialize mặc định? | Inspector mặc định hiển thị? | Ghi chú |
| --- | --- | --- | --- |
| `public int health = 100;` | Có | Có | Kiểu `int` được hỗ trợ. |
| `private int health = 100;` | Không | Không | Riêng tư và thiếu `[SerializeField]`. |
| `[SerializeField] private int health = 100;` | Có | Có | Cách thông dụng để giữ tính đóng gói. |
| `[HideInInspector] public int health;` | Có | Không | Vẫn được lưu, chỉ ẩn khỏi Inspector mặc định. |
| `[NonSerialized] public int damageThisRun;` | Không | Không | Loại khỏi Unity serialization. |
| `public static int activePlayers;` | Không | Không | Field tĩnh không thuộc dữ liệu của một instance. |
| `public readonly int initialLives = 3;` | Không | Không | Field `readonly` không được Unity serialize. |
| `public const int MaxLevel = 50;` | Không | Không | Hằng số được xác định ở lúc biên dịch. |
| `public int Score { get; set; }` | Không | Không | Đây là property C#, không phải field thông thường. |
| `[SerializeField] private Dictionary<string, int> counts;` | Không | Không | `Dictionary<TKey,TValue>` không được serializer mặc định hỗ trợ. |

**Hai điều kiện phải đúng cùng lúc: field hợp lệ và kiểu của nó được hỗ trợ.** Gắn `[SerializeField]` lên một `Dictionary` không tự biến Dictionary thành kiểu Unity có thể serialize. Tương tự, việc khai báo `public` cho một lớp dữ liệu tùy ý không bảo đảm Unity biết cách lưu các đối tượng thuộc lớp đó.

### Vì sao nên dùng private + SerializeField?

```csharp
using UnityEngine;

public class EnemyStats : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int maxHealth = 100;

    public int MaxHealth => maxHealth;
}
```

Inspector vẫn cho phép người thiết kế đặt `maxHealth` trên mỗi enemy prefab. Code bên ngoài chỉ **đọc** qua `MaxHealth`, hạn chế việc sửa tùy tiện từ script khác. Thuộc tính `[Min(1)]` hỗ trợ ràng buộc thao tác nhập trong Inspector; nếu dữ liệu đến từ mạng, code hay savegame thì logic runtime vẫn phải xác minh giá trị theo quy tắc trò chơi.

**Ngoại lệ cần biết:** C# auto-property có thể dùng attribute nhắm vào backing field, chẳng hạn `[field: SerializeField]`, nhưng phải hiểu cơ chế field được compiler tạo, phiên bản Unity và khả năng hiển thị tương ứng. Với bài học nền tảng, dùng field tường minh là cách dễ đọc và dễ dự đoán nhất. Unity cũng có hành vi serialize tạm thời trong một số quy trình **hot reload** khi sửa script trong Editor; không được lấy hành vi này làm bảo đảm dữ liệu sẽ lưu trong scene hoặc Player.

## 3. Những kiểu dữ liệu nào được hỗ trợ?

Unity không hoạt động như một bộ serializer .NET tổng quát cho mọi object graph. Những nhóm điển hình được hỗ trợ gồm:

| Nhóm kiểu | Ví dụ | Đặc điểm |
| --- | --- | --- |
| **Kiểu nguyên thủy hỗ trợ** | `bool`, `int`, `float`, `double`, `long`, `string`, các kiểu số phù hợp | Lưu giá trị trực tiếp; một số kiểu C# khác như `decimal` không nằm trong tập hỗ trợ mặc định. |
| **Enum** | `enum Difficulty { Easy, Normal, Hard }` | Thường hiện ô chọn trong Inspector. |
| **Unity value types** | `Vector2`, `Vector3`, `Quaternion`, `Color`, `Rect`, `Bounds` | Hiển thị bằng các control thích hợp trong Inspector. |
| **Các loại dữ liệu Unity hỗ trợ riêng** | `AnimationCurve`, `Gradient` | Dùng giao diện chỉnh sửa đặc thù. |
| **Tham chiếu Unity Object** | `GameObject`, `Transform`, `AudioClip`, `Material`, `ScriptableObject`, một component tùy chỉnh kế thừa `MonoBehaviour` | Unity lưu tham chiếu đến đối tượng/asset có thể được nhận diện. |
| **Lớp hoặc struct dữ liệu tùy chỉnh** | `[Serializable] class LootEntry`, `[Serializable] struct StatValue` | Các field hợp lệ bên trong được lưu theo giá trị (*inline*) theo quy tắc của Unity. |
| **Mảng một chiều, List<T>** | `int[]`, `List<Vector3>`, `List<LootEntry>` | Phần tử `T` phải được hỗ trợ; hỗ trợ danh sách một cấp. |

Một số dạng **không được Unity serializer mặc định hỗ trợ trực tiếp**:

- `Dictionary<TKey, TValue>` và nhiều collection tổng quát như `HashSet<T>`.
- Mảng nhiều chiều như `int[,]` hoặc mảng răng cưa như `int[][]`.
- Cấu trúc chứa container lồng container, ví dụ `List<List<int>>`.
- Kiểu dữ liệu tùy chỉnh chưa được đánh dấu `[Serializable]`, trừ khi thuộc nhóm Unity xử lý đặc biệt.
- Field khai báo bằng interface hoặc base class trừu tượng trong trường hợp cần đa hình nhưng không có cơ chế phù hợp, ví dụ thiếu `[SerializeReference]`.
- `System.Object` hoặc đối tượng bất kỳ không nằm trong những dạng được hỗ trợ.

Nếu cần danh sách lồng nhau, hãy tạo một **lớp bọc được đánh dấu [Serializable]** rồi cho lớp đó chứa một `List<T>`, ví dụ `List<WaveConfig>` với mỗi `WaveConfig` có `List<EnemyConfig>`. Đây là mô hình dữ liệu có ý nghĩa hơn và tránh để `List<List<T>>` trực tiếp trong field.

## 4. Ví dụ quan sát trực tiếp trong Inspector

Tạo tệp **`SerializationProbe.cs`**. Hai lớp cùng xuất hiện trong một tệp: `LootEntry` là lớp dữ liệu, còn `SerializationProbe` là component gắn lên GameObject.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class LootEntry
{
    public string itemId = "coin";

    [Range(0f, 1f)]
    public float dropChance = 0.25f;

    // Không có SerializeField nên không được lưu.
    private int cachedRollCount;
}

public class SerializationProbe : MonoBehaviour
{
    public int publicHealth = 100;

    [SerializeField, Min(0f)]
    private float moveSpeed = 4f;

    [HideInInspector]
    public int hiddenCheckpoint = 1;

    [NonSerialized]
    public int runtimeDamageTaken;

    public static int activeInstances;
    public readonly int initialLives = 3;

    public int CurrentHealth =>
        Mathf.Max(0, publicHealth - runtimeDamageTaken);

    [SerializeField]
    private Transform target;

    [SerializeField]
    private List<LootEntry> loot = new List<LootEntry>();

    [SerializeField]
    private int[] upgradeCosts = { 10, 20, 50 };

    // Không được Unity serialize theo quy tắc mặc định.
    private Dictionary<string, int> runtimeCounts =
        new Dictionary<string, int>();

    private void Awake()
    {
        activeInstances++;
        runtimeDamageTaken = 0;
        runtimeCounts["coin"] = 10;
    }

    [ContextMenu("Log Serialization Probe")]
    private void LogProbe()
    {
        Debug.Log(
            $"health={publicHealth}, speed={moveSpeed}, " +
            $"checkpoint={hiddenCheckpoint}, " +
            $"damage={runtimeDamageTaken}, " +
            $"currentHealth={CurrentHealth}, " +
            $"target={(target != null ? target.name : "none")}, " +
            $"lootEntries={loot.Count}", this);
    }
}
```

Trong một scene thử nghiệm, tạo Empty GameObject tên `DataProbe` và gắn script `SerializationProbe`. Inspector mặc định sẽ cho thấy:

| Field | Kỳ vọng trong Inspector | Có trong dữ liệu scene/prefab khi lưu? |
| --- | --- | --- |
| `publicHealth` | Ô số nguyên | Có |
| `moveSpeed` | Ô số với mức tối thiểu do attribute hỗ trợ | Có |
| `hiddenCheckpoint` | Không hiển thị | **Có** |
| `runtimeDamageTaken` | Không hiển thị | Không |
| `activeInstances` | Không hiển thị | Không |
| `initialLives` | Không hiển thị | Không |
| `CurrentHealth` | Không hiển thị dưới dạng field mặc định | Không; giá trị property được tính khi truy cập |
| `target` | Ô gán Transform | Có, nếu tham chiếu hợp lệ và có thể lưu |
| `loot` | Danh sách các `LootEntry` với `itemId` và `dropChance` | Có |
| `upgradeCosts` | Mảng số nguyên | Có |
| `runtimeCounts` | Không hiển thị | Không |

**Chú ý về `activeInstances`:** ví dụ tăng biến static trong `Awake` chỉ nhằm chứng minh trạng thái runtime không được serialize. Nó **không** có logic giảm khi destroy, vì vậy không dùng biến này làm bộ đếm instance chuẩn trong trò chơi thật.

`[ContextMenu]` chỉ tạo lệnh gọi thử `LogProbe` từ Inspector; attribute này không quyết định field nào được serialize. Tương tự, `[Range]`, `[Min]`, `[Header]` và `[Tooltip]` chủ yếu hỗ trợ cách chỉnh/sắp xếp và hướng dẫn nhập liệu trong Inspector, không thay đổi quy tắc field/type cơ bản.

## 5. Lớp [Serializable] lưu inline và tham chiếu UnityEngine.Object

Đây là hai cơ chế quan trọng nhưng có hành vi khác nhau.

### Dữ liệu thuần C# được serialize theo giá trị

```csharp
using System;
using UnityEngine;

[Serializable]
public class MovementSettings
{
    public float speed = 5f;
    public float jumpHeight = 2f;
}

public class CharacterSetup : MonoBehaviour
{
    [SerializeField] private MovementSettings movement =
        new MovementSettings();
}
```

`MovementSettings` không kế thừa `UnityEngine.Object`. Với field loại này, serializer thông thường lưu **nội dung các field được hỗ trợ ngay bên trong dữ liệu của object sở hữu** (*inline/by value*). Nếu hai field cùng trỏ tới một instance của lớp dữ liệu thuần C#, Unity serialization inline **không bảo đảm giữ nguyên quan hệ dùng chung một object** sau khi serialize rồi deserialize. Đối với cấu trúc tham chiếu vòng hoặc dữ liệu đồ thị, cách lưu inline có thể gây vấn đề; cân nhắc thiết kế lại hoặc dùng managed references.

### UnityEngine.Object được giữ bằng tham chiếu

```csharp
using UnityEngine;

public class AttackVfx : MonoBehaviour
{
    [SerializeField] private ParticleSystem hitEffectPrefab;
    [SerializeField] private AudioClip hitSound;
    [SerializeField] private Transform muzzle;
}
```

Ở đây, `hitEffectPrefab`, `hitSound` và `muzzle` là tham chiếu đến đối tượng/component/asset Unity, không phải bản sao nội dung đầy đủ được nhúng trong field. Một prefab instance có thể tham chiếu đến một asset dùng chung; khi gọi `Instantiate` trên prefab, Unity tạo các instance runtime mới và xử lý các tham chiếu theo quy tắc clone của nó.

**Giới hạn quan trọng:** tham chiếu đến **scene object** được ghi trong ngữ cảnh scene phù hợp; một `ScriptableObject` asset trong Project không phải chỗ lưu bền vững cho tham chiếu trực tiếp tới một GameObject chỉ tồn tại trong scene. Nếu cần liên kết runtime từ asset tới đối tượng trong scene, hãy giải quyết tham chiếu lúc khởi tạo scene hoặc dùng ID/đường ánh xạ có chủ đích.

### SerializeReference dùng khi nào?

Khi cần **đa hình của lớp C# thuần** hoặc giữ quan hệ tham chiếu giữa các object managed trong một object host, có thể dùng `[SerializeReference]`:

```csharp
using System;
using UnityEngine;

[Serializable]
public abstract class DamageRule
{
    public string label = "Rule";
    public abstract float Apply(float damage);
}

[Serializable]
public sealed class BonusDamageRule : DamageRule
{
    public float bonus = 5f;

    public override float Apply(float damage)
    {
        return damage + bonus;
    }
}

public class AttackSettings : MonoBehaviour
{
    [SerializeReference]
    private DamageRule rule = new BonusDamageRule();
}
```

Với `[SerializeReference]`, Unity lưu một **managed reference** và thông tin loại thực tế của object phù hợp, nhờ đó field khai báo bằng base class hoặc interface có thể giữ instance của lớp dẫn xuất. Quy tắc và giao diện chọn loại hiển thị trong Inspector có thể khác nhau theo phiên bản Unity hoặc công cụ Inspector được cài, nên không mặc định luôn có một menu chọn subtype trực quan.

**[SerializeReference] không dùng để thay thế tham chiếu UnityEngine.Object.** Nó dành cho instance của lớp C# thuần đáp ứng yêu cầu Unity serializer, không phải `GameObject`, `MonoBehaviour` hoặc `ScriptableObject`. Managed reference được quản lý trong phạm vi object *host* chứa field; đừng mặc định dùng chung cùng một managed instance giữa nhiều host khác nhau chỉ vì chúng đã gán cùng một object trong bộ nhớ.

## 6. Dữ liệu cấu hình ScriptableObject và prefab

Trong một dự án game, không nên đặt mọi con số cấu hình trực tiếp trong từng `MonoBehaviour`. **ScriptableObject** là một cách dùng Unity serialization để lưu bộ dữ liệu thành asset riêng, có thể được nhiều prefab, scene hoặc hệ thống tham chiếu.

Tạo `WeaponConfig.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "WeaponConfig",
    menuName = "Game/Weapon Config")]
public class WeaponConfig : ScriptableObject
{
    [SerializeField] private string displayName = "Sword";
    [SerializeField, Min(0f)] private float damage = 10f;
    [SerializeField] private AudioClip attackSound;

    public string DisplayName => displayName;
    public float Damage => damage;
    public AudioClip AttackSound => attackSound;
}
```

Sau khi Unity biên dịch script, tạo asset từ menu **Assets → Create → Game → Weapon Config**. Một script khác có thể tham chiếu:

```csharp
using UnityEngine;

public class WeaponHandler : MonoBehaviour
{
    [SerializeField] private WeaponConfig config;

    private void Start()
    {
        if (config == null)
        {
            Debug.LogError("WeaponConfig chưa được gán.", this);
            return;
        }

        Debug.Log(
            $"Equipped: {config.DisplayName}, damage={config.Damage}",
            this);
    }
}
```

`WeaponHandler.config` là một **tham chiếu đến asset WeaponConfig**, còn các field private có `[SerializeField]` bên trong `WeaponConfig` là **dữ liệu được lưu trong asset đó**. Các prefab tham chiếu cùng asset nhìn thấy cùng cấu hình nguồn; nếu gameplay cần chỉ số thay đổi riêng cho từng nhân vật, hãy tạo **trạng thái runtime riêng** thay vì thay đổi trực tiếp asset chia sẻ trong quá trình chơi.

**Prefab** lưu cấu hình các GameObject/component và các field serializable của chúng. Một **prefab instance** trong scene có thể lưu các thay đổi *override* khác với prefab nguồn. Thay đổi trường trên prefab nguồn có thể ảnh hưởng đến nhiều instance, trừ các giá trị đã bị override hoặc có cơ chế liên kết khác. Điều này rất hữu ích với scene/prefab nhưng cũng có thể gây nhầm nếu bạn không biết giá trị đang sửa thuộc **prefab asset**, **instance trong scene** hay chỉ là **trạng thái tạm thời lúc Play**.

## 7. Những attribute thường dùng và ý nghĩa thật

| Attribute | Tác dụng chính | Có tự biến kiểu không được hỗ trợ thành serializable? |
| --- | --- | --- |
| `[SerializeField]` | Cho Unity serialize và Inspector mặc định hiển thị field không public hợp lệ. | Không |
| `[SerializeReference]` | Dùng cơ chế managed-reference cho lớp C# thuần phù hợp, hỗ trợ đa hình/quan hệ tham chiếu. | Không phải cho mọi kiểu |
| `[HideInInspector]` | Ẩn field đã được serialize khỏi Inspector mặc định. | Không |
| `[NonSerialized]` | Loại field khỏi serialization, kể cả khi public. | Không |
| `[Serializable]` trên class/struct | Cho phép Unity serialize các field được hỗ trợ của kiểu tùy chỉnh inline. | Chỉ trong giới hạn serializer |
| `[Header("Combat")]`, `[Space]` | Sắp xếp giao diện Inspector. | Không |
| `[Tooltip("...")]` | Hiển thị chú giải khi chỉnh Inspector. | Không |
| `[Range(0f, 1f)]` | Đưa giao diện thanh kéo cho số phù hợp; hỗ trợ giới hạn thao tác nhập. | Không |
| `[Min(0f)]` | Hỗ trợ giới hạn dưới trong Inspector đối với field số phù hợp. | Không |
| `[TextArea]` | Hiển thị trường chuỗi nhiều dòng. | Không |
| `[FormerlySerializedAs("oldName")]` | Hỗ trợ ánh xạ dữ liệu từ tên field cũ sang tên mới. | Không |

Khi đổi tên field đang chứa dữ liệu trên nhiều prefab hoặc scene, Unity có thể không tự nhận biết tên cũ và tên mới tương ứng. Ví dụ:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public class HeroMovement : MonoBehaviour
{
    [FormerlySerializedAs("walkSpeed")]
    [SerializeField]
    private float moveSpeed = 5f;
}
```

Attribute `[FormerlySerializedAs]` giúp Unity chuyển dữ liệu đã lưu ở `walkSpeed` sang `moveSpeed` khi deserialization. Nó **không** phải phép đổi tên tự động trong mọi loại JSON tùy chỉnh, không thay thế kế hoạch migration khi đổi kiểu hoặc cấu trúc lồng nhau, và không sửa logic truy cập field trong code. Khi refactor dữ liệu đang có trong prefab/scene quan trọng, hãy kiểm tra một bản sao an toàn và lưu lại kết quả sau khi xác minh.

## 8. Dữ liệu tồn tại bao lâu?

**Được serialize trong scene/prefab** không đồng nghĩa **tự động là savegame**. Cần nhận biết những nơi lưu khác nhau:

| Nơi chứa | Dùng cho | Ví dụ |
| --- | --- | --- |
| **Scene asset** | Trạng thái ban đầu của GameObject/component thuộc scene. | Điểm spawn, tham chiếu camera, cấu hình enemy đặt sẵn. |
| **Prefab asset** | Mẫu đối tượng tái sử dụng. | Máu mặc định, collider, hiệu ứng va chạm, tham chiếu material. |
| **ScriptableObject asset** | Cấu hình hoặc bộ dữ liệu dùng chung. | Danh sách vũ khí, mức sát thương, thông số âm thanh. |
| **Bộ nhớ runtime** | Trạng thái chỉ cần trong phiên đang chạy. | Current HP, cooldown, cache, Dictionary tra cứu, trạng thái kết nối. |
| **Savegame / PlayerPrefs / tệp ngoài** | Dữ liệu cần giữ sau khi thoát ứng dụng theo quy tắc riêng. | Cấp độ đã mở, tùy chọn âm lượng, tiến trình người chơi. |

Trong **Edit Mode**, sửa field serializable của scene rồi lưu scene sẽ lưu giá trị vào scene. Trong **Play Mode**, phần lớn những thay đổi lên instance của scene sẽ bị khôi phục khi thoát Play, nên đừng xem thao tác Play như cách lưu vĩnh viễn trạng thái người chơi.

**Cẩn thận với ScriptableObject asset:** thay đổi dữ liệu asset trong lúc Play trong Editor có thể làm thay đổi asset thật và tồn tại sau khi thoát Play, tùy đường thao tác. Vì vậy, nếu một bộ chỉ số được dùng chung cho tất cả nhân vật, hãy đọc cấu hình từ asset rồi tạo trạng thái runtime độc lập cho từng nhân vật, thay vì ghi ngược trực tiếp vào asset.

Một ứng dụng Player đã được build thường nạp trạng thái khởi đầu từ nội dung được đóng gói. Khi người chơi tăng điểm hoặc giảm máu, Unity **không tự sửa prefab/scene nguồn trên máy phát triển**. Nếu muốn lưu tiến trình, bạn phải thiết kế cơ chế save riêng, ví dụ dữ liệu C# có thể serialize thành JSON trong `Application.persistentDataPath`.

### JsonUtility không phải lối tắt để serialize mọi object

`JsonUtility` sử dụng các quy tắc serialization có quan hệ với hệ thống của Unity: nó làm việc với **field** thuộc kiểu được hỗ trợ, không tự lưu property thông thường hoặc `Dictionary`. Không nên kỳ vọng `JsonUtility.ToJson` sẽ tự tạo savegame hoàn chỉnh chứa mối quan hệ GameObject, prefab, component hoặc tài nguyên Unity và khôi phục toàn bộ scene như lúc chơi.

Ví dụ dữ liệu save thuần:

```csharp
using System;
using UnityEngine;

[Serializable]
public class PlayerProgressData
{
    public int unlockedLevel;
    public int coins;
}

// Dùng trong một phương thức C# phù hợp:
var progress = new PlayerProgressData
{
    unlockedLevel = 4,
    coins = 120
};

string json = JsonUtility.ToJson(progress);
Debug.Log(json);
```

Đoạn trên minh họa **biến đổi dữ liệu thành chuỗi**, chưa ghi tệp và chưa kiểm soát lỗi. Trong sản phẩm thật, cần đọc/ghi ở đường dẫn được phép, xử lý trường hợp dữ liệu hỏng, quản lý phiên bản định dạng và kiểm thử trên nền tảng đích. `PlayerPrefs` thích hợp cho vài tùy chọn đơn giản, không được thiết kế làm hệ thống savegame có tính an toàn hay bảo mật cao.

## 9. Serialization callback và xác thực dữ liệu

Unity có `ISerializationCallbackReceiver` với hai callback `OnBeforeSerialize()` và `OnAfterDeserialize()`. Chúng có thể dùng để chuyển dữ liệu giữa dạng Unity hỗ trợ và cấu trúc runtime khác, ví dụ lưu hai danh sách key/value rồi dựng lại `Dictionary` sau khi deserialize.

Tuy nhiên, **không** dùng callback serialization để:

- Gọi API Unity bất kỳ có yêu cầu main thread hoặc truy cập mạnh vào scene/GameObject.
- Gọi network, tạo/xóa GameObject hoặc làm công việc tốn thời gian.
- Dựa vào thứ tự khởi tạo của service, vì quá trình serialize/deserialize có thể xảy ra trong nhiều ngữ cảnh Editor và runtime, kể cả worker thread theo cơ chế Unity.

Trong callback, ưu tiên logic chuyển đổi dữ liệu tối thiểu, độc lập và có thể lặp lại an toàn. Việc dựng tham chiếu runtime, đăng ký sự kiện hoặc sử dụng service nên thực hiện ở một pha khởi tạo phù hợp sau khi dữ liệu đã được nạp.

**`OnValidate()` không phải serialization callback dùng để đảm bảo dữ liệu runtime.** Nó là callback Editor thường được gọi khi giá trị Inspector hoặc script thay đổi, hữu ích để cảnh báo/điều chỉnh cấu hình phát triển. Game vẫn cần xác thực đầu vào runtime, đặc biệt khi đọc dữ liệu từ file, mạng hoặc savegame.

## 10. Bài thực hành: đoán trước rồi xác nhận Inspector

**Mục tiêu:** phân biệt đúng field nào hiện ra, field nào được lưu trong scene, và field nào chỉ tồn tại tạm thời khi chạy.

**Chuẩn bị:** một dự án Unity mở được với scene có thể lưu, không cần package bên ngoài.

1. Tạo `SerializationProbe.cs` đúng như mục 4. Thêm GameObject `DataProbe` và gắn component.
2. Trước khi nhìn Inspector, dự đoán trong bảng mục 4 field nào sẽ hiện. Sau đó kiểm tra từng trường; thử mở rộng `loot`, thêm hai phần tử, đặt `itemId` lần lượt là `coin` và `gem` cùng `dropChance` khác nhau.
3. Đặt `publicHealth = 150`, `moveSpeed = 6`, `upgradeCosts` thành ba giá trị mới. Tạo một GameObject khác và kéo Transform của nó vào `target`.
4. **Lưu scene**, đóng/mở lại scene hoặc dự án theo quy trình nhóm. Xác nhận các field serializable vẫn giữ giá trị đã lưu và `target` còn tham chiếu hợp lệ trong scene.
5. Chạy Play Mode, chọn lệnh `Log Serialization Probe` qua menu ngữ cảnh component và quan sát thông tin Console. Có thể viết thêm mã thử thay đổi `runtimeDamageTaken` và so sánh `CurrentHealth` với `publicHealth`.
6. Thoát Play Mode, xác minh những thay đổi runtime trên scene instance không trở thành một savegame tự động. Đối chiếu xem giá trị nào khôi phục về trạng thái Edit Mode.
7. Tạo một **prefab** từ `DataProbe`, đặt prefab instance ở scene khác, thay `publicHealth` của instance và quan sát dấu hiệu override. Thử so sánh với giá trị mặc định trong prefab asset.
8. Tạo `WeaponConfig` như mục 6, chỉnh thông số trong asset và gán asset cho `WeaponHandler` ở hai GameObject khác nhau. Quan sát cả hai đang tham chiếu cùng asset cấu hình.

### Dữ kiện mong đợi và tự đối chiếu

| Thử nghiệm | Kỳ vọng chính |
| --- | --- |
| `publicHealth` và `moveSpeed` | Xuất hiện và được lưu trong scene/prefab khi thao tác Edit Mode rồi lưu. |
| `loot` và `upgradeCosts` | Xuất hiện dạng collection với phần tử phù hợp; dữ liệu được lưu cùng đối tượng sở hữu. |
| `hiddenCheckpoint` | Không có ô Inspector mặc định nhưng vẫn serializable. Có thể chứng minh bằng custom Inspector, API `SerializedObject` hoặc quan sát dữ liệu lưu trong môi trường phù hợp, không nên dựa đơn thuần vào việc thấy/không thấy ô. |
| `runtimeDamageTaken`, `runtimeCounts` | Không được Unity serializer mặc định lưu; giá trị runtime không tự trở thành dữ liệu scene/prefab. |
| `activeInstances`, `initialLives`, `CurrentHealth` | Không thuộc bộ field serializable thông thường; static, readonly và property cần phân biệt. |
| `target` | Tham chiếu Transform được Unity lưu theo cơ chế tham chiếu object hợp lệ. |
| `WeaponHandler.config` | Hai đối tượng có thể tham chiếu cùng một `WeaponConfig` asset, không sao chép toàn bộ cấu hình thành hai bộ riêng trong field tham chiếu. |
| Prefab instance override | Giá trị thay đổi trên instance có thể khác prefab nguồn và được lưu dưới dạng override. |

**Tiêu chí hoàn thành:** giải thích được vì sao `[SerializeField]` trên một `Dictionary` không có tác dụng mong muốn, vì sao property không tự xuất hiện trong Inspector, vì sao `[HideInInspector]` không đồng nghĩa ngừng lưu và vì sao dữ liệu nhân vật đang thay đổi lúc Play không tự thành savegame.

## 11. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Field private không hiện | Thiếu `[SerializeField]` hoặc kiểu không được hỗ trợ. | Kiểm tra cả điều kiện field và kiểu, không chỉ access modifier. |
| Field public vẫn không hiện | `static`/`readonly`/`const`, `[NonSerialized]` hoặc kiểu không hỗ trợ. | Đổi mô hình dữ liệu phù hợp với Unity serializer. |
| `Dictionary` trống/mất sau khi nạp | Unity serializer mặc định không lưu Dictionary. | Dùng list entry serializable, hai list key/value có callback cẩn thận, hoặc serializer khác phù hợp. |
| Property không thấy dù có getter/setter public | Property thông thường không được Unity serialize. | Dùng backing field `[SerializeField]` và public getter theo nhu cầu. |
| Lớp dữ liệu tùy chỉnh không mở ra được trong Inspector | Thiếu `[Serializable]` hoặc chứa field kiểu không hỗ trợ. | Đánh dấu lớp và rà soát từng field bên trong. |
| Tham chiếu scene bị mất trong asset | Asset không nên phụ thuộc trực tiếp vào scene-only object. | Liên kết tham chiếu ở runtime hoặc dùng cơ chế ID/lookup. |
| Thay đổi dữ liệu rồi mất khi thoát Play | Sửa trạng thái instance runtime, không lưu savegame. | Lưu cấu hình ở Edit Mode; tạo cơ chế save cho tiến trình runtime. |
| Dữ liệu prefab bị reset khi đổi tên field | Tên field serializable thay đổi mà thiếu migration. | Cân nhắc `[FormerlySerializedAs]` và kiểm chứng dữ liệu sau refactor. |
| Scale/thuộc tính hiệu ứng có giá trị lạ khi nạp | Thông số có thể được deserialize từ asset/scene trước khi logic runtime kiểm tra. | Tách validation ở Editor và runtime, kiểm tra giá trị đầu vào thực tế. |

## 12. Câu hỏi tự kiểm tra

Hãy tự trả lời trước khi xem đáp án:

1. `private float speed = 3f` có tự hiển thị trong Inspector mặc định không? Thêm gì để có thể lưu/chỉnh nó?
2. `[HideInInspector] public int checkpoint;` có bị loại khỏi serialization hay chỉ bị ẩn?
3. Vì sao `public static int score;` và `public int Score { get; set; }` không được Unity serializer mặc định lưu như `public int score;`?
4. Khi nào dùng `[Serializable]` cho lớp C# thuần, khi nào dùng tham chiếu tới `ScriptableObject`?
5. `[SerializeReference]` giải quyết trường hợp nào? Có dùng nó để lưu trực tiếp một `GameObject` không?
6. Tại sao `List<int>` thường hiển thị được nhưng `List<List<int>>` không phải dạng hỗ trợ trực tiếp của serializer mặc định?
7. Nếu tăng máu một đối tượng trong Play Mode rồi thoát Play, điều đó có chứng minh Unity đã lưu savegame không?
8. Khi đổi tên field serialized `walkSpeed` thành `moveSpeed`, công cụ gì giúp Unity nhận diện tên cũ?

**Đáp án tự đối chiếu:**

1. **Không.** Field private thiếu dấu hiệu cho Unity serialize; có thể thêm `[SerializeField]` nếu kiểu dữ liệu được hỗ trợ.
2. **Chỉ ẩn khỏi Inspector mặc định.** Field public hợp lệ vẫn được Unity serialize.
3. `static` không thuộc trạng thái của instance; `Score` là property C#, còn serializer mặc định tập trung vào field hợp lệ.
4. `[Serializable]` phù hợp dữ liệu con lưu inline trong object chủ; `ScriptableObject` phù hợp bộ cấu hình có identity riêng dưới dạng asset chia sẻ.
5. `[SerializeReference]` hỗ trợ managed-reference cho lớp C# thuần, đặc biệt đa hình và object graph; **không** thay thế cơ chế tham chiếu `UnityEngine.Object`.
6. Unity hỗ trợ collection một cấp với phần tử phù hợp; nested container như `List<List<int>>` vượt giới hạn hỗ trợ trực tiếp.
7. **Không.** Đó là trạng thái runtime; muốn giữ tiến trình sau khi thoát ứng dụng phải có cơ chế save riêng.
8. Dùng `[FormerlySerializedAs("walkSpeed")]` trên field mới và kiểm tra migration trên dữ liệu thực.

**Nguyên tắc cốt lõi:** với mỗi thông số Unity, hãy hỏi **“Đây là field hay property? Unity có hỗ trợ kiểu này không? Nó được lưu trong scene, prefab, asset, hay chỉ là trạng thái runtime?”** Trả lời đúng ba câu hỏi này giúp bạn thiết kế dữ liệu dễ bảo trì, tránh mất giá trị Inspector khi refactor, quản lý prefab/ScriptableObject nhất quán và xây dựng cơ chế lưu tiến trình phù hợp cho trò chơi phát hành.
