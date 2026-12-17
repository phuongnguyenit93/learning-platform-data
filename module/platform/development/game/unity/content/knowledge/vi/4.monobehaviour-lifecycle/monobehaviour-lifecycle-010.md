# Phân biệt đối tượng C# thông thường với UnityEngine.Object

Trong Unity, cùng một đoạn C# có thể thao tác với **đối tượng C# thông thường** (một instance của lớp tự định nghĩa) và **đối tượng do Unity quản lý** như `GameObject`, `Transform`, `MonoBehaviour`, `ScriptableObject`, `Material` hoặc `Texture`. Hai loại đều được tham chiếu bằng biến C#, nhưng khác nhau về cách tạo, cách xuất hiện trong scene/Inspector, vòng đời, xử lý bộ nhớ và hành vi khi so sánh với `null`.

Nắm được sự khác biệt này giúp người học thiết kế scene, prefab và component đúng cách, tránh dùng `new` để tạo một `MonoBehaviour`, tránh gọi một component đã bị `Destroy`, cũng như phân biệt đối tượng dữ liệu được GC quản lý với tài nguyên native của engine. Đây là kiến thức nền cho việc phát triển trò chơi bằng Unity và kiểm soát lỗi, bộ nhớ, hiệu năng trên thiết bị đích.

## 1. Hai khái niệm thường bị gọi chung là “object”

### 1.1. Đối tượng C# thông thường

Trong C#, `class` tạo ra một **reference type**. Khi gọi `new` đối với một lớp C# thông thường, chương trình tạo instance và nhận một tham chiếu tới instance ấy. Ví dụ:

```csharp
public sealed class PlayerProgress
{
    public int Level { get; private set; }

    public PlayerProgress(int startingLevel)
    {
        Level = startingLevel;
    }

    public void UnlockNextLevel()
    {
        Level++;
    }
}

// Có thể dùng trong một phương thức C#:
PlayerProgress progress = new PlayerProgress(1);
progress.UnlockNextLevel(); // Level = 2.
```

`PlayerProgress` là lớp C# bình thường. Nó **không tự xuất hiện trong Hierarchy**, không gắn vào `GameObject`, không được Unity tự gọi `Update`, và không cần `Destroy`. Nếu không còn tham chiếu nào giữ nó sống, bộ gom rác managed (**GC**) có thể thu hồi bộ nhớ của instance về sau.

Lớp này có thể được một `MonoBehaviour` sử dụng để lưu tiến trình người chơi, thuật toán tính sát thương hoặc trạng thái nhiệm vụ. Việc sử dụng nó trong trò chơi Unity **không biến nó thành `UnityEngine.Object`**.

### 1.2. Đối tượng kế thừa UnityEngine.Object

`UnityEngine.Object` là lớp nền của nhiều kiểu đối tượng mà **Unity engine** quản lý. Cây kế thừa rút gọn:

```text
System.Object
└── UnityEngine.Object
    ├── GameObject
    ├── Component
    │   └── Behaviour
    │       └── MonoBehaviour
    ├── ScriptableObject
    └── Nhiều loại asset/tài nguyên: Material, Texture, Mesh, ...
```

Điểm phân biệt quan trọng: một instance `UnityEngine.Object` thường có **phần đối tượng/nguồn lực native trong engine** và một **đối tượng C# làm lớp đại diện (managed wrapper)** để script thao tác. Đối tượng wrapper không phải toàn bộ tài nguyên mà Unity sở hữu.

Ví dụ, `GameObject` là thực thể trong scene; `Transform` là một `Component` thuộc GameObject; một script kế thừa `MonoBehaviour` cũng là `Component` và tham gia vòng đời của Unity. `ScriptableObject` là đối tượng dữ liệu do Unity quản lý nhưng không phải component gắn trực tiếp vào GameObject.

**Chú ý:** `UnityEngine.Object` vẫn kế thừa từ `System.Object` nên cũng là một đối tượng C# theo nghĩa ngôn ngữ. Trong bài này, cụm “đối tượng C# thông thường” chỉ **lớp dữ liệu không kế thừa `UnityEngine.Object`**. Sự phân biệt nằm ở **quyền sở hữu và hành vi của Unity**, không phải ở chỗ một bên viết bằng C# còn bên kia viết bằng ngôn ngữ khác.

### 1.3. Không nhầm với value type

Các kiểu như `int`, `float`, `Vector2`, `Vector3`, `Quaternion` và `Color` là **value type** (đa số là `struct`), không phải `UnityEngine.Object`.

```csharp
Vector3 a = new Vector3(1f, 2f, 3f);
Vector3 b = a;

b.x = 99f;

// a.x vẫn là 1f: b chứa một bản sao giá trị.
```

Việc `Vector3` có tiền tố `UnityEngine` **không làm nó trở thành đối tượng native cần `Destroy`**. Một biến value type cũng không mặc nhiên gây cấp phát managed heap ở mỗi lần khởi tạo; cách lưu trữ phụ thuộc nơi biến được đặt và hoạt động của runtime.

## 2. Bảng so sánh nhanh

| Khía cạnh | Lớp C# thông thường | `UnityEngine.Object` và các kiểu con |
| --- | --- | --- |
| Ví dụ | `PlayerProgress`, `InventoryModel`, `DamageResult` kiểu class | `GameObject`, `Transform`, `MonoBehaviour`, `ScriptableObject`, `Material` |
| Tạo instance | Thường dùng `new PlayerProgress(...)` | Dùng API **phù hợp từng kiểu**: `AddComponent<T>`, `Instantiate`, `ScriptableObject.CreateInstance<T>`, ... |
| Gắn với scene | Không tự có mặt trong scene | `GameObject` và `Component` thuộc scene; tài nguyên/asset có thể tồn tại độc lập |
| Tự chạy vòng đời `MonoBehaviour` | Không; phải gọi phương thức trực tiếp | **Chỉ `MonoBehaviour`** được Unity gọi các callback tương ứng; không phải mọi `UnityEngine.Object` đều có `Update` |
| Inspector/serialization | Dữ liệu của lớp `[Serializable]` có thể nhúng trong một host được Unity serialize | Field tham chiếu `UnityEngine.Object` có thể liên kết tới đối tượng/asset hợp lệ theo kiểu và ngữ cảnh |
| Danh tính | Tham chiếu CLR và logic `Equals` của lớp (nếu có) | Danh tính engine/instance ID; các toán tử so sánh trên `UnityEngine.Object` được Unity định nghĩa riêng |
| Vòng đời | Thông thường theo tham chiếu managed và GC | Native/engine có vòng đời riêng; wrapper C# còn có thể tồn tại sau khi native bị hủy |
| Kết thúc sử dụng | Bỏ tham chiếu; giải phóng tài nguyên riêng qua `Dispose` nếu lớp sở hữu `IDisposable` | `Destroy`, unload/release tài nguyên phù hợp hoặc cơ chế quản lý scene/asset |
| `null` sau hủy | Tham chiếu C# còn tồn tại thì khác `null` | Có thể xảy ra **Unity fake null**: `obj == null` đúng dù wrapper còn tồn tại |

Không phải mọi đối tượng C# đều sống trên managed heap trong mọi tình huống: `struct` là value type, một số thao tác có thể được tối ưu hóa. Cũng không phải mọi loại `UnityEngine.Object` đều bắt buộc phải tạo bằng một API duy nhất: **`new GameObject(...)` và `new Texture2D(...)` là các ví dụ hợp lệ cho những kiểu cụ thể**, trong khi `MonoBehaviour` và `ScriptableObject` có quy trình tạo riêng.

## 3. Tạo đối tượng đúng với mục đích

### 3.1. Dùng `new` cho lớp dữ liệu C#

Ví dụ mô hình máu không phụ thuộc vào scene:

```csharp
using System;

public sealed class HealthModel
{
    public int Current { get; private set; }

    public HealthModel(int initialHealth)
    {
        Current = Math.Max(0, initialHealth);
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0) return;
        Current = Math.Max(0, Current - amount);
    }
}
```

Một `MonoBehaviour` có thể sở hữu model:

```csharp
using UnityEngine;

public sealed class EnemyHealth : MonoBehaviour
{
    [SerializeField, Min(1)] private int startingHealth = 100;

    private HealthModel model;

    private void Awake()
    {
        model = new HealthModel(startingHealth);
    }

    public void TakeDamage(int amount)
    {
        model.TakeDamage(amount);

        if (model.Current == 0)
        {
            Destroy(gameObject);
        }
    }
}
```

Trong ví dụ này:

- `new HealthModel(...)` tạo **instance lớp C# thông thường**.
- `EnemyHealth` là **component** gắn vào GameObject; Unity quản lý việc tạo instance và gọi `Awake`.
- `Destroy(gameObject)` yêu cầu Unity hủy GameObject chứa component khi máu bằng 0.
- `HealthModel` không có callback `Awake`, `Update` hay `OnDestroy` được gọi tự động; nếu cần giải phóng tài nguyên riêng, lớp phải có giao ước xử lý rõ ràng.

Không nên viết `new EnemyHealth()` để “gắn script vào game”. Unity phải tạo component thông qua hệ thống GameObject; dùng `AddComponent<EnemyHealth>()` nếu muốn gắn component bằng code.

### 3.2. Các cách tạo UnityEngine.Object phổ biến

```csharp
using UnityEngine;

public sealed class SpawnExample : MonoBehaviour
{
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField] private Transform spawnPoint;

    public void SpawnEnemy()
    {
        if (enemyPrefab == null || spawnPoint == null) return;

        // Tạo instance từ prefab đã có, giữ cấu trúc component của prefab.
        GameObject enemy = Instantiate(
            enemyPrefab,
            spawnPoint.position,
            spawnPoint.rotation);

        // Lấy component trên GameObject đã được tạo.
        EnemyHealth health = enemy.GetComponent<EnemyHealth>();
        // health có thể null nếu prefab không chứa EnemyHealth.
    }

    public void CreateEmptyObject()
    {
        // Constructor của GameObject là API được Unity hỗ trợ.
        GameObject holder = new GameObject("RuntimeHolder");

        // Tạo component gắn vào holder.
        holder.AddComponent<EnemyHealth>();
    }
}
```

Các cách tạo tương ứng:

| Muốn tạo | API điển hình | Giải thích |
| --- | --- | --- |
| Instance của lớp dữ liệu thường | `new HealthModel(100)` | GC quản lý bộ nhớ managed |
| GameObject mới rỗng | `new GameObject("Name")` | Constructor được Unity hỗ trợ cho GameObject |
| Component trên GameObject | `gameObject.AddComponent<T>()` | Unity tạo và gắn component vào GameObject |
| Bản sao GameObject/prefab | `Instantiate(prefab)` | Sao chép GameObject và các component/tài nguyên liên quan theo ngữ nghĩa Unity |
| Instance ScriptableObject lúc chạy | `ScriptableObject.CreateInstance<T>()` | Tạo đối tượng dữ liệu do Unity quản lý |
| Tham chiếu component đã tồn tại | `GetComponent<T>()` hoặc field Inspector | Không tạo component mới; truy xuất đối tượng hiện có |

`GetComponent<T>()` có thể trả về `null` nếu thiếu component. Gọi quá nhiều lần trong vòng lặp nóng cũng có chi phí tìm kiếm; khi thành phần cố định, có thể cache tham chiếu trong `Awake` và kiểm tra lại nếu vòng đời có thể thay đổi.

**Không dùng `new` để tạo `MonoBehaviour` hoặc một instance `ScriptableObject` thông thường.** `MonoBehaviour` cần được Unity gắn vào GameObject; `ScriptableObject` cần `CreateInstance` hoặc tải một asset đã có. Quy tắc này không đồng nghĩa “tất cả lớp kế thừa `UnityEngine.Object` đều cấm constructor”.

### 3.3. ScriptableObject khác class dữ liệu thường ở đâu?

```csharp
using UnityEngine;

[CreateAssetMenu(menuName = "Game/Weapon Definition")]
public sealed class WeaponDefinition : ScriptableObject
{
    [SerializeField, Min(0)] private int damage = 10;

    public int Damage => damage;
}
```

`WeaponDefinition` có thể được lưu thành **asset** qua Unity Editor hoặc được tạo runtime bằng `ScriptableObject.CreateInstance<WeaponDefinition>()`. Script khác có thể kéo tham chiếu asset vào Inspector để sử dụng chung dữ liệu cấu hình. Khác với `HealthModel`, `WeaponDefinition` là `UnityEngine.Object`, có danh tính Unity và tham gia cơ chế tham chiếu/tải asset của engine.

Không dùng một asset ScriptableObject cấu hình dùng chung làm nơi tùy tiện ghi **trạng thái riêng của từng kẻ địch**: nhiều prefab/scene có thể cùng trỏ tới một asset. Nếu cần trạng thái riêng, hãy lưu trong class/struct riêng của từng instance hoặc tạo instance ScriptableObject runtime khi thiết kế yêu cầu. Khi đối tượng runtime được tạo và thuộc quyền sở hữu của script, cần xác định thời điểm release/`Destroy` phù hợp; **đừng hủy nhầm asset dùng chung của dự án**.

## 4. Vòng đời: GC khác Destroy như thế nào?

### 4.1. Lớp C# thường do managed references quyết định sự tồn tại

```csharp
HealthModel first = new HealthModel(100);
HealthModel second = first;

first = null;

// second vẫn trỏ tới HealthModel đã tạo.
second.TakeDamage(25);
```

Gán `first = null` **không hủy đối tượng ngay lập tức** vì `second` còn giữ tham chiếu. Khi không còn tham chiếu mạnh nào tới instance, GC có thể thu hồi bộ nhớ của nó ở một thời điểm không xác định. **GC không phải là cơ chế thay thế cho thao tác `Dispose`** nếu lớp C# đang sở hữu file, socket hoặc tài nguyên cần giải phóng đúng hạn.

Không nên ép `GC.Collect()` mỗi lần GameObject bị hủy để “dọn bộ nhớ”: làm vậy có thể gây spike và không đảm bảo giải phóng native resources của Unity.

### 4.2. Unity Object có vòng đời do engine quyết định

Với `GameObject` và component, các thao tác thường dùng là:

```csharp
Destroy(gameObject);  // Hủy GameObject và các component bên trong.
Destroy(this);        // Chỉ hủy component MonoBehaviour hiện tại.
```

`Destroy` đánh dấu đối tượng Unity để hủy theo quy trình engine; **việc hủy không đồng nghĩa biến C# lập tức được gán `null`**. Trong runtime thông thường, Unity thực hiện hủy sau vòng cập nhật hiện tại và trước khi render frame tương ứng. Vì vậy, đừng dựa vào việc một object đã lập tức biến mất ngay ở dòng C# kế tiếp sau `Destroy`.

`DestroyImmediate` có thể hủy ngay lập tức nhưng chủ yếu dành cho các thao tác Editor, khi không ở Play Mode hoặc có yêu cầu biên tập đặc thù. Thông thường **không dùng `DestroyImmediate` trong gameplay runtime** vì hủy ngay khi hệ thống đang duyệt đối tượng có thể dẫn tới hành vi không mong muốn.

Việc `Destroy` hủy đối tượng native **không tự động xóa mọi tham chiếu managed** mà các script khác giữ. Unity sẽ quản lý wrapper theo cơ chế riêng, còn GC chỉ thu hồi wrapper khi không còn tham chiếu. Tương tự, với asset, texture, mesh, Addressables hoặc Resource loading, cần tuân thủ **quy tắc tải/release và quyền sở hữu** của hệ thống đó; không giả định chỉ `Destroy(gameObject)` là giải phóng mọi texture từng dùng.

### 4.3. Tắt component khác với hủy component

```csharp
enemyHealth.enabled = false;     // Component còn tồn tại nhưng bị disable.
enemyHealth.gameObject.SetActive(false); // GameObject tạm không active.
Destroy(enemyHealth);            // Yêu cầu hủy component.
```

Ở ví dụ, `enabled = false` ảnh hưởng callback của `Behaviour` như `Update`; `SetActive(false)` ảnh hưởng trạng thái active của GameObject và các thành phần bên dưới. **Cả hai đều không tương đương với `Destroy`**. Một component bị disable vẫn có thể giữ dữ liệu, nhận lời gọi từ script khác hoặc giữ tham chiếu tới tài nguyên.

Trong đời sống một `MonoBehaviour`, Unity có thể gọi các callback như `Awake`, `OnEnable`, `Start`, `Update`, `OnDisable`, `OnDestroy` tùy điều kiện. **Lớp C# thông thường có phương thức trùng tên cũng không tự được Unity gọi**. `OnDisable` có thể xảy ra khi chỉ tắt component/GameObject; `OnDestroy` gắn với việc đối tượng Unity bị hủy theo điều kiện vòng đời, không phải với mỗi lần tắt.

### 4.4. Một đối tượng C# có thể sống lâu hơn GameObject

Nếu một singleton hoặc biến static giữ `HealthModel` do một component từng tạo ra, `HealthModel` vẫn sống dù GameObject chứa component đã bị hủy. Điều này có thể đúng nếu đây là dữ liệu lưu tiến trình, nhưng cũng có thể là **lỗi giữ tham chiếu** nếu model còn giữ delegate/event hoặc một `UnityEngine.Object` đã bị hủy.

Ngược lại, một script có thể đang giữ biến `Transform target` sau khi GameObject đích bị hủy. C# vẫn còn wrapper để tham chiếu, nhưng tài nguyên engine tương ứng không còn hợp lệ. Trường hợp ấy dẫn tới cơ chế `null` đặc biệt của Unity.

## 5. Unity “fake null”: tại sao đối tượng bị Destroy vẫn khác null theo CLR?

### 5.1. Hai phép kiểm tra trả lời hai câu hỏi khác nhau

Với đối tượng C# bình thường:

```csharp
PlayerProgress value = new PlayerProgress(1);
bool missing = value == null; // false; kiểm tra tham chiếu thường.
```

Với `UnityEngine.Object`, Unity **nạp chồng** các toán tử `==` và `!=`. Khi đối tượng native đã bị hủy, một biến vẫn có thể giữ wrapper C# nhưng Unity xử lý nó như một tham chiếu **không còn hợp lệ**:

```csharp
GameObject go = /* một GameObject đã được tạo hợp lệ */ null;

// Sau khi go từng được tạo rồi bị Destroy hoàn tất:
// go == null                  có thể là true (Unity null).
// ReferenceEquals(go, null)   có thể là false (wrapper CLR vẫn tồn tại).
```

Hai phép kiểm tra có ý nghĩa:

- `go == null` với biến có kiểu tĩnh `GameObject` hoặc `UnityEngine.Object` gọi ngữ nghĩa so sánh của Unity, phát hiện cả đối tượng đã bị hủy.
- `ReferenceEquals(go, null)` kiểm tra **tham chiếu CLR thuần túy**. Nếu wrapper vẫn tồn tại dù native bị hủy, kết quả là `false`.
- `go is null` là phép kiểm tra mẫu `null` của C#, **không gọi** toán tử `==` do Unity nạp chồng.
- Nếu ép sang `object`, phép so sánh qua kiểu `object` có thể dùng ngữ nghĩa tham chiếu thông thường, không còn hoạt động giống `UnityEngine.Object == null`.

Dùng `== null` hoặc kiểm tra boolean được Unity hỗ trợ khi muốn hỏi **“đối tượng Unity này còn hợp lệ để truy cập API engine hay không?”**.

### 5.2. Vì sao `?.` và `??` dễ gây lỗi?

Cú pháp null-conditional `?.` và null-coalescing `??` của C# dựa trên **tham chiếu null ở cấp ngôn ngữ**, không gọi toán tử `==` nạp chồng của `UnityEngine.Object`. Khi wrapper còn sống nhưng native đã bị hủy, đoạn sau **không phải biện pháp bảo vệ đáng tin cậy**:

```csharp
// target là Transform được lấy từ Unity.
// Sau Destroy(target.gameObject), target có thể là Unity fake null.

Vector3? position = target?.position;
// Null-conditional có thể vẫn truy cập wrapper đã bị hủy.
```

Thay vào đó:

```csharp
using UnityEngine;

public sealed class FollowTarget : MonoBehaviour
{
    [SerializeField] private Transform target;

    private void Update()
    {
        if (target == null) // Dùng Unity null semantics.
        {
            return;
        }

        transform.position = target.position;
    }
}
```

Tương tự, đừng dựa vào `target ?? fallback` để thay một Unity Object đã bị hủy. Lệnh này có thể giữ lại wrapper không hợp lệ. Nếu truy cập một wrapper đã hủy, Unity có thể báo `MissingReferenceException` trong Editor hoặc một ngoại lệ tham chiếu khác ở Player tùy runtime/ngữ cảnh; điều quan trọng là **không sử dụng đối tượng đó sau khi native đã mất**.

**Lưu ý về thời điểm:** sau `Destroy(go)` trong cùng frame, kết quả `go == null` có thể chưa đổi ngay vì yêu cầu hủy thường được hoãn. Không lấy phép kiểm tra này làm cách bảo đảm `Destroy` đã hoàn tất trong chính câu lệnh kế tiếp.

### 5.3. Thực nghiệm có thể chạy trong Unity

Tạo file `UnityObjectLifetimeProbe.cs` chứa:

```csharp
using System.Collections;
using UnityEngine;

public sealed class UnityObjectLifetimeProbe : MonoBehaviour
{
    private sealed class PlainState
    {
        public int Score;
    }

    private PlainState state;
    private GameObject temporary;

    private IEnumerator Start()
    {
        state = new PlainState { Score = 5 };

        // new GameObject là một constructor Unity hỗ trợ.
        temporary = new GameObject("Temporary_Probe");

        Destroy(temporary);

        // Đợi qua một frame để Unity xử lý yêu cầu hủy.
        yield return null;

        Debug.Log("Unity null: " + (temporary == null));
        Debug.Log(
            "CLR null: " + ReferenceEquals(temporary, null));
        Debug.Log("Plain state: " + state.Score);
    }
}
```

Gắn component lên một GameObject **khác** trong scene (không phải `Temporary_Probe`), sau đó nhấn Play. Sau khi Unity đã hủy `Temporary_Probe`, kết quả thường thấy là:

```text
Unity null: True
CLR null: False
Plain state: 5
```

Đây là phép thử để người học thấy **Unity native object đã bị hủy nhưng wrapper C# vẫn được biến `temporary` giữ lại**. `PlainState` không bị ảnh hưởng vì nó là đối tượng dữ liệu riêng do field `state` tham chiếu. Khi component chứa `state` bị hủy và không còn ai giữ model, GC có thể thu hồi `PlainState` sau đó.

Đừng xây logic gameplay phụ thuộc tuyệt đối vào thời điểm trình ghi log của một frame. Để tránh nhầm lẫn khi thử, đảm bảo không có lỗi biên dịch và không có script khác hủy GameObject chứa `UnityObjectLifetimeProbe` trước lúc coroutine hoàn tất.

## 6. Unity serialization: lưu dữ liệu trực tiếp hay lưu tham chiếu engine?

### 6.1. Lớp dữ liệu `[Serializable]` được nhúng vào host

Một class bình thường có thể xuất hiện như **dữ liệu được nhúng** trong Inspector nếu lớp được đánh dấu `[System.Serializable]` và field trong `MonoBehaviour`/host hợp lệ được Unity serialize:

```csharp
using System;
using UnityEngine;

[Serializable]
public sealed class MovementSettings
{
    [Min(0f)] public float speed = 4f;
    [Range(0f, 1f)] public float turning = 0.5f;
}

public sealed class PlayerMover : MonoBehaviour
{
    [SerializeField] private MovementSettings settings =
        new MovementSettings();

    private void Update()
    {
        transform.Translate(
            Vector3.forward * (settings.speed * Time.deltaTime));
    }
}
```

Trong Inspector của `PlayerMover`, `MovementSettings` xuất hiện như các field con của component. Mặc định, nhiều lớp `[Serializable]` không kế thừa `UnityEngine.Object` được Unity serialize **theo giá trị trong host**. Người dùng chỉnh thuộc tính cấu hình trong host, không kéo một `MovementSettings` từ Hierarchy như kéo `Transform` hoặc prefab.

Khi thiết kế dữ liệu đa hình hoặc đồ thị tham chiếu giữa các lớp managed, có thể cần `[SerializeReference]` để Unity serialize **managed reference** thay vì inline. Tính năng này có điều kiện hỗ trợ riêng, không biến class đó thành `UnityEngine.Object` và không biến nó thành asset dùng chung giữa các host.

Một `class` bình thường **không được Unity tự serialize chỉ vì nó có tên file C# trong `Assets`**. Field và kiểu phải đáp ứng quy tắc serialization của Unity; auto-property cũng không mặc nhiên được lưu như field serialized.

### 6.2. Field UnityEngine.Object lưu tham chiếu tới scene object hoặc asset

```csharp
using UnityEngine;

public sealed class PlayerAttack : MonoBehaviour
{
    [SerializeField] private Transform attackOrigin;
    [SerializeField] private GameObject projectilePrefab;
    [SerializeField] private WeaponDefinition weapon;

    public void Fire()
    {
        if (attackOrigin == null ||
            projectilePrefab == null ||
            weapon == null)
        {
            Debug.LogWarning("Missing attack references.", this);
            return;
        }

        Instantiate(
            projectilePrefab,
            attackOrigin.position,
            attackOrigin.rotation);
    }
}
```

Trong Inspector:

- `attackOrigin` là tham chiếu tới `Transform` hợp lệ trong ngữ cảnh scene/prefab.
- `projectilePrefab` thường là asset prefab chứa GameObject và component cấu hình sẵn.
- `weapon` có thể trỏ tới một asset `WeaponDefinition` (ScriptableObject) dùng chung.

Unity lưu **liên kết tới đối tượng/asset** theo cơ chế serialization của engine; nó không đơn giản sao chép toàn bộ `GameObject` vào field hay tự tạo một object mới mỗi khi dùng. Nếu tham chiếu bị mất sau khi đổi asset, xóa file `.meta` hoặc hủy GameObject, field có thể hiển thị là **Missing** hoặc truy cập thành null theo ngữ nghĩa Unity.

Một **prefab asset** và một **prefab instance** trong scene có quan hệ nguồn-gốc, nhưng là các đối tượng Unity khác nhau. Khi dùng `Instantiate(prefab)`, nhận một instance mới; thay đổi instance lúc chạy không tự ghi ngược vào asset prefab.

### 6.3. Không nhầm serializer với constructor C#

Khi Unity tải scene, prefab hoặc dữ liệu serialized, engine có thể khôi phục giá trị field theo cơ chế riêng. Không được dựa vào **constructor của một class dữ liệu serialized** như nơi chắc chắn mọi lần tải đều gọi API Unity hoặc tạo tài nguyên runtime.

Hãy dùng constructor để khởi tạo **object C# mà code tự tạo bằng `new`**; dùng `Awake`/`Start` của `MonoBehaviour` để khởi tạo phụ thuộc scene/runtime, hoặc dùng callback serialization hợp lệ nếu thật sự cần xử lý dữ liệu sau deserialize. **Không gọi phần lớn Unity API trong constructor, field initializer hoặc mã đang chạy trên luồng serialization** vì ngữ cảnh engine có thể chưa sẵn sàng.

## 7. Quản lý tham chiếu, sự kiện và bộ nhớ theo vòng đời

### 7.1. Unity Object bị hủy nhưng delegate vẫn giữ wrapper

Một hệ thống sự kiện static có thể giữ reference tới một `MonoBehaviour` sau khi scene kết thúc nếu component đăng ký mà không hủy đăng ký. Khi callback được gọi về sau, code có nguy cơ chạm tới native object đã bị hủy hoặc giữ nhiều dữ liệu managed ngoài dự kiến.

Mẫu đăng ký/ngắt đăng ký theo trạng thái enable:

```csharp
using System;
using UnityEngine;

public static class DamageEvents
{
    public static event Action<GameObject, int> DamageRequested;

    public static void RequestDamage(GameObject target, int amount)
    {
        DamageRequested?.Invoke(target, amount);
    }
}

public sealed class DamageReceiver : MonoBehaviour
{
    private int health = 100;

    private void OnEnable()
    {
        DamageEvents.DamageRequested += HandleDamage;
    }

    private void OnDisable()
    {
        DamageEvents.DamageRequested -= HandleDamage;
    }

    private void HandleDamage(GameObject target, int amount)
    {
        if (target != gameObject) return;

        health -= Mathf.Max(0, amount);

        if (health <= 0)
        {
            Destroy(gameObject);
        }
    }
}
```

Ví dụ này minh họa cách ghép **event C# thông thường** với vòng đời của **MonoBehaviour**. Khi gọi `DamageEvents.RequestDamage(enemyObject, amount)`, mỗi listener nhận sự kiện nhưng chỉ component trên GameObject trùng `target` mới trừ máu; trong dự án lớn có thể thiết kế sự kiện hướng đích để tránh phát tới tất cả. `OnEnable`/`OnDisable` phù hợp khi component chỉ nên nhận sự kiện lúc hoạt động. Nếu yêu cầu vẫn nhận sự kiện khi disable, phải chọn cặp đăng ký và cleanup khác phù hợp với thiết kế.

`DamageRequested?.Invoke(amount)` ở đây **an toàn theo nghĩa kiểm tra null của delegate C# bình thường**; cảnh báo về `?.` ở mục 5 áp dụng cho tham chiếu `UnityEngine.Object` có native wrapper đã bị hủy, không có nghĩa toán tử `?.` luôn sai.

Với chế độ Enter Play Mode tắt **Domain Reload**, một số dữ liệu static và event static có thể giữ trạng thái qua lượt Play; cần có chính sách reset dữ liệu static thích hợp để không cộng dồn listener.

### 7.2. Vấn đề thread và Unity API

Lớp C# thuần túy, nếu không dùng API Unity, có thể xử lý tính toán ở luồng khác **khi có thiết kế đồng bộ và thread safety phù hợp**. Trong khi đó, phần lớn thao tác scene/GameObject/Component và nhiều Unity API cần được thực hiện trên **main thread** của Unity.

Ví dụ, bạn có thể tính thuật toán đường đi bằng dữ liệu C# riêng ở tác vụ nền rồi gửi kết quả về main thread để cập nhật `Transform`. **Không tùy tiện truy cập `transform.position` hoặc `Instantiate` từ worker thread** chỉ vì dữ liệu đang được giữ trong biến C#.

### 7.3. Đối tượng bị hủy không đồng nghĩa bộ nhớ lập tức giảm

Khi đo bằng Unity Profiler hoặc Memory Profiler, phân biệt:

- **Managed allocation/GC:** tạo và thu hồi các instance C# thông thường, delegate, mảng và wrapper.
- **Native/engine memory:** tài nguyên và cấu trúc do Unity quản lý, ví dụ texture, mesh, render target và nội dung scene.
- **Referenced assets:** tài nguyên có thể còn sống do prefab, scene khác, cache, handle Addressables hoặc hệ thống loader giữ tham chiếu.

Nếu scene đã unload mà bộ nhớ không giảm, đừng kết luận ngay rằng GC hỏng; trước tiên xem có tài nguyên native hoặc tham chiếu còn sống không. Đối với bộ nhớ managed, so sánh snapshot và các đường giữ tham chiếu; với asset runtime, kiểm tra cơ chế release/unload đúng cho hệ thống đã dùng.

## 8. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Viết `new EnemyHealth()` nhưng component không xuất hiện | `MonoBehaviour` cần được Unity tạo và gắn vào GameObject | Dùng `AddComponent<EnemyHealth>()` hoặc thêm trong Inspector/prefab |
| Có biến `HealthModel` nhưng không thấy trong Hierarchy | Class managed không phải GameObject/Component | Gắn một MonoBehaviour điều phối và chứa model, nếu cần thể hiện trong scene |
| `Destroy(go)` nhưng biến `go` vẫn có tham chiếu CLR | Native object đã hủy, wrapper C# còn tồn tại | Kiểm tra bằng Unity `== null`; bỏ reference cũ và không truy cập API engine sau hủy |
| `target?.position` gây lỗi sau khi target bị hủy | `?.` không tôn trọng Unity fake null | Dùng `if (target == null) return;` trước khi truy cập |
| Inspector báo Missing reference | GameObject/asset bị xóa, prefab mất liên kết, `.meta` thay GUID hoặc scene không hợp lệ | Gán lại object hợp lệ; quản lý GUID và `.meta` đúng khi đổi asset |
| Dữ liệu trong ScriptableObject asset thay đổi ở nhiều prefab | Nhiều instance dùng chung tham chiếu asset | Tách cấu hình dùng chung và trạng thái riêng, tạo state instance phù hợp |
| Event gọi vào component sau khi unload scene | Listener chưa hủy đăng ký hoặc static cache còn giữ wrapper | Unsubscribe theo vòng đời; quản lý dữ liệu static |
| `Update` trong class thường không chạy | Class không phải `MonoBehaviour` do Unity quản lý | Gọi từ component/controller hoặc chuyển hành vi cần lifecycle vào MonoBehaviour |
| GC Alloc ít nhưng bộ nhớ ứng dụng vẫn cao | Native assets, texture, mesh hoặc cache còn giữ | Kiểm tra Memory Profiler, asset lifecycle và release đúng quyền sở hữu |
| Dùng `DestroyImmediate` trong gameplay gây lỗi khó tái hiện | Hủy ngay trong khi code/hệ thống đang sử dụng object | Dùng `Destroy` và thiết kế trạng thái pending-destroy |

## 9. Bài thực hành: chọn đúng loại đối tượng và kiểm chứng vòng đời

### 9.1. Bối cảnh

Một game Unity 3D có prefab `Enemy` với `EnemyHealth : MonoBehaviour`, một asset `WeaponDefinition : ScriptableObject`, cùng dữ liệu tiến trình `PlayerProgress` được tạo khi bắt đầu phiên chơi. Người chơi có thể vào/ra scene chiến đấu nhiều lần, spawn kẻ địch và bắn projectile.

Các yêu cầu:

1. Mỗi kẻ địch phải có máu riêng; khi máu bằng 0, chỉ GameObject kẻ địch ấy bị hủy.
2. Mọi kẻ địch cùng đọc sát thương cơ bản từ một asset `WeaponDefinition` nhưng không ghi máu vào asset.
3. Tiến trình mở khóa level phải được giữ qua scene bằng một hệ thống lưu tiến trình phù hợp.
4. Khi target bị hủy, script bám mục tiêu phải ngừng cập nhật vị trí và không gây ngoại lệ.
5. Mở/đóng scene nhiều lần không làm callback sát thương bị đăng ký trùng.

### 9.2. Câu hỏi

1. Phân loại `PlayerProgress`, `EnemyHealth`, `Enemy GameObject`, `WeaponDefinition`, `Vector3` thành class C# thường, `UnityEngine.Object` hoặc value type. Kiểu nào được Unity gọi `Update` trực tiếp?
2. Chọn API đúng để: tạo tiến trình, tạo kẻ địch từ prefab, gắn `EnemyHealth` vào GameObject thiếu component, tạo bản sao runtime của ScriptableObject nếu cần và hủy một kẻ địch.
3. Sau khi `Destroy(enemy)` hoàn tất, giả sử biến `GameObject enemy` vẫn giữ wrapper. Dự đoán kết quả của `enemy == null`, `ReferenceEquals(enemy, null)` và giải thích vì sao `enemy?.transform` không phải phép kiểm tra an toàn.
4. Phác thảo cách phân chia dữ liệu Inspector: trường nào nên là `[SerializeField]` tham chiếu asset/`Transform`, trường nào là model C# riêng, trường nào là dữ liệu `[Serializable]` nhúng trong component?
5. Nếu sau mười lần tải scene, một sự kiện gây mười lần gọi `HandleDamage`, đâu là giả thuyết và cách xác minh/sửa?

### 9.3. Tự đối chiếu

**Câu 1.** `PlayerProgress` là class C# bình thường. `EnemyHealth` là `MonoBehaviour` → `Behaviour` → `Component` → `UnityEngine.Object`; `Enemy GameObject` cũng là `UnityEngine.Object`; `WeaponDefinition` kế thừa `ScriptableObject` → `UnityEngine.Object`; `Vector3` là struct/value type. Trong danh sách này, chỉ `EnemyHealth` có thể nhận callback `Update` theo cơ chế Unity nếu được gắn hợp lệ, enabled và GameObject active. Đối với `EnemyHealth` ví dụ ở mục 3, không có phương thức `Update` nên Unity cũng không có đoạn mã `Update` nào của class ấy để thực thi.

**Câu 2.** Dùng `new PlayerProgress(...)`, `Instantiate(enemyPrefab)`, `gameObject.AddComponent<EnemyHealth>()`, `ScriptableObject.CreateInstance<WeaponDefinition>()` và `Destroy(enemy)`. Chỉ tạo runtime ScriptableObject mới khi thiết kế thực sự cần bản riêng; nếu mục tiêu là dữ liệu cấu hình dùng chung, tham chiếu asset đã tạo thường thích hợp hơn.

**Câu 3.** Sau khi native object hủy nhưng wrapper còn trong biến, `enemy == null` thường là `true` theo Unity; `ReferenceEquals(enemy, null)` là `false` theo CLR. `?.` kiểm tra tham chiếu CLR nên có thể cố truy cập wrapper đã hủy. Nên dùng `if (enemy == null) ...` trước khi đọc Unity API.

**Câu 4.** Tham chiếu prefab, `Transform` điểm spawn và asset `WeaponDefinition` là field `[SerializeField]` có kiểu Unity Object phù hợp để cấu hình bằng Inspector. Máu runtime riêng của từng kẻ địch có thể lưu trong `HealthModel` do mỗi `EnemyHealth` tạo. Các thông số nhỏ như speed/range có thể dùng class `[Serializable]` được nhúng dưới `[SerializeField]` nếu không cần asset dùng chung hay vòng đời độc lập.

**Câu 5.** Một giả thuyết là script đăng ký event mỗi lần khởi tạo/kích hoạt nhưng không hủy đăng ký, hoặc một event static tồn tại qua nhiều lần Play khi Domain Reload bị tắt. Dùng breakpoint/Console kiểm tra số lần đăng ký và số listener; hủy đăng ký cùng callback trong `OnDisable` hoặc `OnDestroy` theo thiết kế, reset static event khi thích hợp và thử lại qua nhiều lần load scene. Đừng mặc định GC có trách nhiệm gỡ event handler.

### 9.4. Tiêu chí hoàn thành

- Giải thích được **một `UnityEngine.Object` có wrapper C# và phần đối tượng/tài nguyên Unity quản lý**, còn class C# thường chịu vòng đời managed.
- Chọn đúng giữa **`new`, `AddComponent`, `Instantiate`, `CreateInstance` và `Destroy`** dựa trên kiểu.
- Phân biệt **disable**, **destroy**, **GC**, **release/unload asset** và hệ quả của từng thao tác.
- Nhận diện **Unity fake null** và tránh `?.`, `??`, `is null` như cách thay thế kiểm tra hợp lệ của Unity Object.
- Biết khi nào nên nhúng dữ liệu `[Serializable]`, khi nào giữ **tham chiếu asset/scene** và cách xử lý event để không giữ object đã hủy.

**Kết quả cần đạt sau bài học:** người học thiết kế được mối quan hệ giữa model C# thuần túy, GameObject, component MonoBehaviour và ScriptableObject trong một scene/prefab Unity; tạo, truy cập và hủy từng loại bằng API đúng; xử lý trường hợp Unity Object đã bị hủy nhưng wrapper C# còn tham chiếu; đồng thời kiểm tra được lỗi serialization, event và vòng đời có thể dẫn tới exception hoặc giữ bộ nhớ trên thiết bị đích.
