# Serialize collection, kiểu tùy chỉnh và tham chiếu theo khả năng hỗ trợ

> **Chương:** Dữ liệu và serialization  
> **Phạm vi:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

Trong C#, bạn có thể tạo `List<T>`, `Dictionary<TKey, TValue>`, lớp dữ liệu riêng, tham chiếu đến `Transform` hoặc một cây object có nhiều kiểu con. Nhưng **viết được bằng C# không có nghĩa Unity tự lưu và hiển thị toàn bộ dữ liệu đó trong Inspector**.

Chẳng hạn, một danh sách vật phẩm có thể hiển thị và được lưu khi bạn đặt nó trong component; một `Dictionary<string, int>` thông thường không được Unity serialize trực tiếp như danh sách; một đối tượng lớp tự viết có thể được lưu **theo giá trị**, khiến quan hệ tham chiếu mà bạn mong muốn không được giữ lại. Hiểu giới hạn của Unity serializer giúp tránh lỗi mất dữ liệu khi lưu scene, chỉnh prefab, mở lại dự án hoặc chạy trên thiết bị đích.

Bài này hướng dẫn cách **chọn cấu trúc dữ liệu phù hợp với khả năng serialization của Unity**, có ví dụ tự chạy trong Editor và phân biệt rõ **dữ liệu cấu hình đã lưu** với **trạng thái phát sinh khi Play**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích serialization của Unity làm gì và phân biệt nó với save game/JSON thông thường.
2. Biết điều kiện cơ bản để một **field C#** được Unity serialize; phân biệt `[SerializeField]`, `[System.Serializable]`, `[SerializeReference]` và `[NonSerialized]`.
3. Dùng **mảng một chiều** và **`List<T>`** với phần tử thuộc kiểu được hỗ trợ; nhận biết những container không được hỗ trợ trực tiếp như `Dictionary<TKey, TValue>` và danh sách lồng nhau.
4. Khai báo kiểu dữ liệu tùy chỉnh bằng `[Serializable]`, đặt field serializable trong `MonoBehaviour` hoặc `ScriptableObject`.
5. Phân biệt **dữ liệu class nhúng inline**, **managed reference** với `[SerializeReference]` và **reference tới UnityEngine.Object** như `GameObject`, `AudioClip`, `Sprite` hoặc `ScriptableObject`.
6. Tạo asset cấu hình danh sách vật phẩm qua Inspector, sử dụng chúng từ scene và kiểm tra dữ liệu sau khi lưu/mở lại.
7. Chọn giải pháp thay thế cho dictionary, đa hình, đồ thị dữ liệu, shared asset hoặc dữ liệu chỉ tồn tại trong runtime.

## 2. Unity serialization là gì?

**Serialization** là quá trình Unity chuyển trạng thái của những field được hỗ trợ thành biểu diễn dữ liệu có thể lưu và khôi phục. Nó được dùng trong nhiều quy trình quen thuộc:

- Lưu cấu hình GameObject và component vào **scene** (`.unity`).
- Lưu GameObject mẫu và thuộc tính component vào **prefab** (`.prefab`).
- Lưu dữ liệu của **ScriptableObject asset** (`.asset`).
- Hiển thị/chỉnh field trong **Inspector**, hỗ trợ một số cơ chế Undo, prefab override và nạp lại dữ liệu.
- Khôi phục dữ liệu nhất định khi Unity thực hiện serialization/deserialization trong vòng đời Editor, tùy thiết lập và cơ chế reload.

Unity có **quy tắc serializer riêng**. Không thể suy ra rằng một kiểu serializable bởi thư viện .NET, một JSON framework hoặc C# nói chung thì cũng được Unity Inspector lưu.

### 2.1. Serialization khác với lưu tiến trình trò chơi

Giả sử một prefab enemy có:

```csharp
[SerializeField] private int maxHealth = 100;
private int currentHealth;
```

`maxHealth` là **cấu hình** dùng để thiết kế prefab/instance. `currentHealth` có thể được khởi tạo lúc chạy và thay đổi khi enemy bị bắn. Việc Unity lưu prefab **không đồng nghĩa** nó tự lưu 35 máu hiện tại vào file save của người chơi.

Để lưu tiến trình qua nhiều lần mở game, bạn cần thiết kế **save/load runtime** (ví dụ một DTO thuần dữ liệu và định dạng lưu phù hợp). `JsonUtility` là một tùy chọn cho dữ liệu tương thích với mô hình serializer của Unity, nhưng nó không tự khắc phục mọi giới hạn về container, kiểu tham chiếu hay đối tượng scene.

### 2.2. Unity serialize field, không tự serialize mọi property

Ví dụ một component:

```csharp
using UnityEngine;

public class PlayerSettings : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField] private string displayName = "Player";

    [System.NonSerialized] public int temporaryCombo;
    private int currentHealth;

    public int MaxHealth => maxHealth;
    public string DisplayName => displayName;
}
```

- `maxHealth` và `displayName` là **private field có `[SerializeField]`**, được Unity lưu khi kiểu phù hợp.
- `temporaryCombo` là public field nhưng đánh dấu **`[NonSerialized]`**, nên Unity không serialize nó theo quy tắc thông thường.
- `currentHealth` là field private không có `[SerializeField]`, dùng làm trạng thái runtime.
- `MaxHealth` và `DisplayName` là **C# property** chỉ đọc; bản thân property không tự được serialize như field. Giá trị được lấy từ hai field phía sau.
- `[Min]` chỉ cung cấp ràng buộc cho Inspector; dữ liệu nhận từ code/save ngoài vẫn cần kiểm tra hợp lệ khi sử dụng.

Trong một số tình huống đặc biệt, C# auto-property có thể được gắn thuộc tính trên **backing field**; nhưng khi học serialization cơ bản, khai báo field minh bạch là cách ít gây nhầm lẫn nhất.

## 3. Điều kiện để Unity serialize một field

Một field **thường** được serialize khi nó vừa có **cách khai báo phù hợp** vừa dùng **kiểu dữ liệu được hỗ trợ**.

### 3.1. Quy tắc khai báo thông dụng

- Field là **instance field**, không phải `static`.
- Field không phải `const` hoặc `readonly`.
- Field là `public` hoặc có `[SerializeField]` (với trường hợp `[SerializeReference]` dành cho managed reference).
- Field không bị đánh dấu `[NonSerialized]`.
- Kiểu của field và, với collection, **kiểu phần tử**, thuộc nhóm Unity hỗ trợ.
- Với lớp/struct tùy chỉnh lưu inline, kiểu đó được đánh dấu `[System.Serializable]` và không phải một kiểu tùy chỉnh Unity không hỗ trợ theo quy tắc cụ thể.

**Lưu ý:** `public` mô tả phạm vi truy cập trong C#, không phải mục đích “cần serialize”. Nếu chỉ muốn chỉnh trong Inspector, nên cân nhắc `[SerializeField] private` để giữ quyền điều khiển trạng thái của component.

### 3.2. Nhóm kiểu thường được Unity hỗ trợ

| Nhóm kiểu | Ví dụ | Mức hỗ trợ và lưu ý |
| --- | --- | --- |
| Kiểu cơ bản | `bool`, `int`, `float`, `double`, `string`, `char` và các kiểu số nguyên hỗ trợ | Thường serialize dưới dạng giá trị field. |
| `enum` | `EnemyState.Idle`, `ItemRarity.Rare` | Hiển thị thành lựa chọn trong Inspector. |
| Một số struct Unity | `Vector2`, `Vector3`, `Quaternion`, `Color`, `Rect` | Unity có serialization cho nhiều kiểu dữ liệu dựng sẵn. |
| Lớp/struct tùy chỉnh | `[Serializable] class LootEntry` | Lưu **inline** theo field khi thỏa các quy tắc. |
| Reference tới đối tượng Unity | `GameObject`, `Transform`, `AudioClip`, `Sprite`, `Material`, `ScriptableObject` | Lưu tham chiếu theo cơ chế `UnityEngine.Object`; asset/scene reference có giới hạn vòng đời và vị trí lưu. |
| Mảng một chiều | `LootEntry[]`, `Transform[]`, `int[]` | Hỗ trợ nếu kiểu phần tử được hỗ trợ. |
| `List<T>` một tầng | `List<LootEntry>`, `List<GameObject>` | Hỗ trợ nếu kiểu phần tử phù hợp. |
| Managed reference | Field hoặc phần tử collection đánh dấu `[SerializeReference]` | Có thể lưu subtype, `null`, quan hệ tham chiếu trong phạm vi host khi loại đối tượng phù hợp. |

**Không nên coi bảng là cam kết cho mọi biến thể generic hoặc version Editor.** Những kiểu custom/generic phức tạp có thể đòi wrapper hoặc hệ thống lưu riêng. Đối với dự án thật, xác nhận bằng việc lưu scene/asset, đóng và mở lại, và thử trên đúng Editor đang dùng.

### 3.3. Bảng đối chiếu: cái gì có thể hiển thị/lưu?

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class SpawnEntry
{
    public GameObject prefab;
    public int count = 1;
}

public class SpawnConfig : MonoBehaviour
{
    public int roundNumber = 1;                     // Thường được lưu
    [SerializeField] private float delay = 0.5f;    // Được lưu
    [SerializeField] private SpawnEntry[] entries;  // Được lưu inline
    [SerializeField] private List<int> scores;      // Được lưu

    [NonSerialized] public int runtimeScore;        // Không được Unity lưu
    private int secretCounter;                      // Không được Unity lưu
    private static int allSessions;                 // Không được Unity lưu
    private readonly int createdAt = 1;             // Không được Unity lưu

    public int SecretCounter => secretCounter;      // Property không tự lưu
}
```

Mẫu trên chỉ minh họa **quy tắc field**, không có logic gameplay. Nếu bạn đặt script vào file **`SpawnConfig.cs`**, lớp `SpawnEntry` và `SpawnConfig` có thể nằm cùng file; field `entries` chứa các bản ghi `SpawnEntry` có thể chỉnh trong Inspector.

## 4. Collection: mảng và List là điểm khởi đầu an toàn

### 4.1. Mảng một chiều `T[]`

Mảng có số phần tử xác định sau khi tạo. Với danh sách điểm spawn cố định:

```csharp
[SerializeField] private Transform[] spawnPoints;
```

Trong Inspector, bạn chọn kích thước mảng và kéo từng Transform vào ô phần tử. Khi dùng:

```csharp
private void Start()
{
    if (spawnPoints == null || spawnPoints.Length == 0)
    {
        Debug.LogWarning("Chưa gán spawn point.", this);
        return;
    }

    for (int i = 0; i < spawnPoints.Length; i++)
    {
        Transform point = spawnPoints[i];
        if (point != null)
        {
            Debug.Log($"Điểm {i}: {point.position}");
        }
    }
}
```

Đoạn này giả định field `spawnPoints` thuộc cùng lớp `MonoBehaviour`. Mảng có thể chứa những reference `null` khi chưa gán phần tử; Inspector hiển thị phần tử không có nghĩa mọi phần tử đã hợp lệ.

### 4.2. `List<T>` linh hoạt khi cần thay đổi số phần tử

```csharp
using System.Collections.Generic;
using UnityEngine;

public class WaveSettings : MonoBehaviour
{
    [SerializeField] private List<int> enemyCounts = new List<int>
    {
        3, 5, 8
    };

    private void Start()
    {
        int total = 0;

        foreach (int count in enemyCounts)
        {
            total += Mathf.Max(0, count);
        }

        Debug.Log($"Tổng số enemy theo cấu hình: {total}");
    }
}
```

Trong Inspector, danh sách `enemyCounts` có thể tăng/giảm kích thước và sửa từng phần tử. `List<T>` thường dễ dùng cho dữ liệu thiết kế như wave, bộ loot, danh sách animation clip hoặc tham chiếu prefab.

**Phân biệt:** Unity serialize **nội dung collection** được hỗ trợ, nhưng không đảm bảo bạn sẽ giữ nguyên **danh tính C# của một list object** sau quá trình deserialization. Nếu một hệ thống khác đang giữ reference tới list cũ, phải xem lại cách quản lý vòng đời, nhất là sau reload.

### 4.3. Collection trực tiếp không được hỗ trợ

Các khai báo dưới đây **không được Unity serialize trực tiếp bằng serializer thông thường** như mảng một chiều hoặc `List<T>`:

```csharp
// Ví dụ minh họa kiểu dữ liệu, không dùng làm field Inspector cần lưu.
private Dictionary<string, int> countsById;
private HashSet<string> collectedItemIds;
private Queue<int> pendingRewards;
private List<List<int>> nestedLists;
private int[,] grid2D;
private int[][] jaggedRows;
```

Vấn đề có hai dạng khác nhau:

- `Dictionary<TKey, TValue>`, `HashSet<T>`, `Queue<T>` không nằm trong nhóm container mặc định được Unity serialize như một field Inspector thông thường.
- Mảng nhiều chiều, mảng răng cưa và collection lồng trực tiếp (chẳng hạn `List<List<int>>`) không được hỗ trợ trực tiếp theo quy tắc serialization thông dụng.

Đừng hiểu là **C# không thể dùng chúng**. Chúng hoàn toàn có thể là cấu trúc **runtime**. Nếu muốn lưu dữ liệu bằng Unity, hãy chuyển sang cấu trúc được hỗ trợ hoặc dùng một giải pháp serialization khác.

### 4.4. Dùng lớp wrapper để biểu diễn cấu trúc nhiều tầng

Ví dụ thay cho `List<List<int>>`, tạo một kiểu record cho từng wave:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class WaveRow
{
    [SerializeField] private string waveName;
    [SerializeField] private List<int> enemyCounts = new List<int>();
}

public class WaveSequence : MonoBehaviour
{
    [SerializeField] private List<WaveRow> waves = new List<WaveRow>();
}
```

Ở đây `waves` là **một `List<WaveRow>`**, mỗi `WaveRow` là **đối tượng dữ liệu tùy chỉnh** có một field `List<int>`. Đây là một cấu trúc có thể serialize theo các quy tắc thông thường, vì collection bên trong là **field của kiểu custom được hỗ trợ**, thay vì một collection được đặt trực tiếp làm phần tử của collection khác.

Với dữ liệu bảng hai chiều phức tạp, bạn có thể dùng **row wrapper** với kích thước được xác định rõ, hoặc chuyển sang ScriptableObject/định dạng lưu khác phù hợp. Đừng cố ép mảng nhiều chiều vào Inspector rồi trông chờ nó tự hoạt động.

## 5. Kiểu tùy chỉnh: `[System.Serializable]`

### 5.1. Lớp dữ liệu thông thường cần đánh dấu serializable

Ví dụ game cần một danh sách vật phẩm với mã, số lượng và prefab để hiển thị hoặc sinh vật phẩm:

```csharp
using System;
using UnityEngine;

[Serializable]
public class LootEntry
{
    [SerializeField] private string itemId;
    [SerializeField, Min(1)] private int amount = 1;
    [SerializeField] private GameObject pickupPrefab;

    public string ItemId => itemId;
    public int Amount => amount;
    public GameObject PickupPrefab => pickupPrefab;
}
```

`[Serializable]` thông báo kiểu `LootEntry` thuộc nhóm custom class Unity có thể serialize theo quy tắc của nó. Các field riêng bên trong cần được Unity nhận diện để lưu; ở đây chúng có `[SerializeField]`.

**Không nhầm:** đánh dấu `[Serializable]` **không biến một class bất kỳ thành `UnityEngine.Object`**. `LootEntry` là object C# dữ liệu bình thường; nó không phải GameObject, MonoBehaviour hay asset độc lập. Nó thường được lưu **inline** khi xuất hiện trong field của một host được Unity serialize.

### 5.2. Class và struct: dùng theo ý nghĩa

Có thể tạo `[Serializable] struct` nếu record nhỏ và có ngữ nghĩa giá trị. C# `struct` được sao chép theo giá trị khi gán; class là reference type khi xử lý trong bộ nhớ. Tuy nhiên, với **serialization inline**, Unity vẫn có quy tắc riêng về cách lưu/khôi phục class; không nên giả định mọi quan hệ alias giữa các object class sẽ được bảo toàn như lúc runtime.

Ví dụ một struct dữ liệu đơn giản:

```csharp
using System;
using UnityEngine;

[Serializable]
public struct DamageRange
{
    [Min(0)] public int minimum;
    [Min(0)] public int maximum;
}
```

Nếu gameplay cần giữ **một object được nhiều field cùng tham chiếu**, hoặc cần đa hình, hãy xem `[SerializeReference]` hoặc một ScriptableObject asset thay vì chỉ dùng inline class.

### 5.3. Dữ liệu nested qua một class wrapper

Giả sử mỗi wave chứa nhiều `LootEntry`, có thể dùng:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class LootWave
{
    [SerializeField] private string waveName = "Wave";
    [SerializeField] private List<LootEntry> entries =
        new List<LootEntry>();

    public string WaveName => waveName;
    public IReadOnlyList<LootEntry> Entries => entries;
}
```

Bên trong `LootWave` là field `List<LootEntry>` (kiểu phần tử custom serializable); một host có thể có `List<LootWave>`. Đây là cách biểu diễn rõ ràng danh sách có phân nhóm mà Unity có thể lưu và chỉnh qua Inspector.

**Chú ý:** các C# property `ItemId`, `WaveName`, `Entries` giúp code khác **đọc** dữ liệu. Unity lưu những **field** phía sau, không serialize bản thân các property này như cấu hình độc lập.

## 6. Ví dụ hoàn chỉnh: ScriptableObject chứa nhiều collection và kiểu tùy chỉnh

Bài thực hành chính gồm hai file:

- **`LootTableAsset.cs`:** định nghĩa `LootEntry`, `LootWave` và một `ScriptableObject` chứa danh sách wave.
- **`LootTablePreview.cs`:** component `MonoBehaviour` trong scene tham chiếu tới asset để in tóm tắt dữ liệu.

Mẫu này minh họa đồng thời: **`List<T>` → custom class → `List<T>` → custom class → tham chiếu GameObject prefab**. Cấu trúc được chia thành **các field serializable hợp lệ**, không dùng `List<List<T>>` trực tiếp.

### 6.1. Tạo file `LootTableAsset.cs`

Lưu toàn bộ code vào **`Assets/Scripts/LootTableAsset.cs`**:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class LootEntry
{
    [SerializeField] private string itemId = "";
    [SerializeField, Min(1)] private int amount = 1;
    [SerializeField] private GameObject pickupPrefab;

    public string ItemId => itemId;
    public int Amount => amount;
    public GameObject PickupPrefab => pickupPrefab;
}

[Serializable]
public class LootWave
{
    [SerializeField] private string waveName = "Wave";
    [SerializeField] private List<LootEntry> entries =
        new List<LootEntry>();

    public string WaveName => waveName;
    public IReadOnlyList<LootEntry> Entries => entries;
}

[CreateAssetMenu(
    fileName = "LootTable",
    menuName = "Game Unity/Loot Table"
)]
public class LootTableAsset : ScriptableObject
{
    [SerializeField] private List<LootWave> waves =
        new List<LootWave>();

    public int CountAllItems()
    {
        int total = 0;

        if (waves == null)
        {
            return total;
        }

        foreach (LootWave wave in waves)
        {
            if (wave == null || wave.Entries == null)
            {
                continue;
            }

            foreach (LootEntry entry in wave.Entries)
            {
                if (entry == null)
                {
                    continue;
                }

                total += Mathf.Max(0, entry.Amount);
            }
        }

        return total;
    }

    public void PrintSummary()
    {
        if (waves == null)
        {
            return;
        }

        foreach (LootWave wave in waves)
        {
            if (wave == null || wave.Entries == null)
            {
                continue;
            }

            foreach (LootEntry entry in wave.Entries)
            {
                if (entry == null)
                {
                    continue;
                }

                Debug.Log(
                    $"Wave {wave.WaveName}: "
                    + $"{entry.ItemId} x{entry.Amount}, "
                    + $"Prefab={(entry.PickupPrefab != null ? "Có" : "Chưa gán")}",
                    this
                );
            }
        }
    }
}
```

Để tránh tên lớp trùng nhau trong một dự án, **chỉ tạo một định nghĩa** cho `LootEntry` và `LootWave`. Các snippet phần 5 là minh họa riêng; không cần sao chép thêm thành lớp trùng tên bên cạnh file hoàn chỉnh này.

**Giải thích:**

- `[Serializable]` trên `LootEntry` và `LootWave` giúp các bản ghi dữ liệu được Unity lưu **inline** trong danh sách của asset.
- `[CreateAssetMenu]` cho phép tạo một asset `LootTableAsset` trong cửa sổ Project.
- `GameObject pickupPrefab` là **UnityEngine.Object reference**, có thể trỏ tới prefab asset trong Project, không phải là dữ liệu GameObject được nhúng inline vào LootEntry.
- `CountAllItems` và `PrintSummary` là code C# chạy khi được gọi; **phương thức không được Unity serialize**. Unity lưu dữ liệu ở các field.
- `IReadOnlyList<LootEntry> Entries` chỉ là kiểu trả về cho code đọc dữ liệu; field thực tế `entries` vẫn là `List<LootEntry>`.
- Thao tác duyệt có kiểm tra `null`; ngoài ra game thật cần kiểm tra mã item trùng, số lượng hợp lệ, prefab chưa gán và quy tắc gameplay trước khi spawn.

### 6.2. Tạo component đọc asset trong scene

Lưu file **`Assets/Scripts/LootTablePreview.cs`**:

```csharp
using UnityEngine;

public class LootTablePreview : MonoBehaviour
{
    [SerializeField] private LootTableAsset lootTable;

    private void Start()
    {
        if (lootTable == null)
        {
            Debug.LogWarning("Chưa gán Loot Table asset.", this);
            return;
        }

        Debug.Log(
            $"Tổng vật phẩm trong cấu hình: {lootTable.CountAllItems()}",
            this
        );

        lootTable.PrintSummary();
    }
}
```

Khi chạy, component này đọc **ScriptableObject asset đã gán**, không tự sinh vật phẩm. Tách đọc dữ liệu khỏi hành vi spawn giúp bài tập tập trung vào khả năng serialization và reference.

### 6.3. Các bước làm trong Editor

1. Mở một dự án Unity đã có scene, tạo thư mục `Assets/Scripts` nếu cần, thêm hai file và chờ biên dịch thành công.
2. Trong Project, chọn **Create → Game Unity → Loot Table** (tên menu theo `CreateAssetMenu`), đặt asset `StarterLootTable` vào `Assets/Data`.
3. Chọn asset, mở Inspector, đặt **Waves** có 2 phần tử.
4. Với wave thứ nhất, đặt `Wave Name = Wave 1`, thêm hai entry: `coin` số lượng **3**, `potion` số lượng **1**.
5. Với wave thứ hai, đặt `Wave Name = Wave 2`, thêm một entry: `coin` số lượng **5**.
6. Tạo một Cube rồi kéo vào `Assets/Prefabs` để thành prefab `PickupCube`. Kéo **prefab asset** này vào field `Pickup Prefab` của những LootEntry muốn dùng mẫu đó; để trống một entry nếu muốn kiểm tra cảnh báo chưa gán prefab.
7. Trong Hierarchy, tạo Empty GameObject `LootDiagnostics` rồi gắn component **LootTablePreview**.
8. Kéo asset `StarterLootTable` từ Project vào field **Loot Table** của component, lưu scene/asset rồi nhấn **Play**.
9. Mở **Console**. Kết quả đếm phải là **9** vật phẩm (3 + 1 + 5). Các dòng tóm tắt thể hiện wave, mã, số lượng và trạng thái reference prefab.
10. Tắt Play, lưu thay đổi Edit Mode, đóng/mở lại scene hoặc dự án theo điều kiện phù hợp. Chọn lại asset và xác nhận các wave, entry, số lượng và prefab reference còn nguyên.

### 6.4. Vì sao ví dụ này được serialize?

Cấu trúc dữ liệu thực tế:

```text
StarterLootTable.asset : LootTableAsset (ScriptableObject)
└── waves : List<LootWave>
    ├── [0] LootWave (custom class inline)
    │   ├── waveName : string = "Wave 1"
    │   └── entries : List<LootEntry>
    │       ├── [0] LootEntry
    │       │   ├── itemId : string = "coin"
    │       │   ├── amount : int = 3
    │       │   └── pickupPrefab : GameObject reference
    │       └── [1] LootEntry
    │           └── itemId : string = "potion"
    └── [1] LootWave
        └── entries : List<LootEntry>
            └── [0] LootEntry
                ├── itemId : string = "coin"
                └── amount : int = 5
```

Unity lưu những field cơ bản và custom class inline, đồng thời lưu reference tới prefab asset qua cơ chế định danh Unity. Nó **không serialize một `List<List<LootEntry>>` trực tiếp**; wrapper `LootWave` là một đối tượng dữ liệu có các field hợp lệ.

**Phân biệt hai lớp dữ liệu:** `StarterLootTable.asset` chứa cấu hình có thể dùng lại ở nhiều scene; `LootDiagnostics` chỉ giữ reference tới asset đó. Đổi mã/amount trong asset sẽ ảnh hưởng những nơi cùng đọc asset, còn việc đặt `LootDiagnostics` ở vị trí nào trong scene không thay nội dung asset.

## 7. Tham chiếu trong Unity: ba cơ chế rất khác nhau

Từ “reference” trong C# bao phủ nhiều cơ chế. Để chọn đúng loại field, cần tách ba trường hợp sau.

| Cơ chế | Ví dụ | Unity lưu theo cách nào? | Phù hợp khi |
| --- | --- | --- | --- |
| **Inline custom class** | `[SerializeField] LootEntry entry;` | Serialize dữ liệu field của class trực tiếp trong host. | Dữ liệu đơn giản, không cần giữ identity độc lập/đa hình. |
| **Managed reference** | `[SerializeReference] RewardRule rule;` | Lưu dữ liệu đối tượng managed và thông tin subtype/reference trong phạm vi host. | Cần `null`, đa hình, chia sẻ reference hoặc cấu trúc tham chiếu phức tạp. |
| **Unity object reference** | `[SerializeField] Transform target;` hoặc `LootTableAsset table;` | Lưu tham chiếu tới object/asset theo cơ chế `UnityEngine.Object`. | Kết nối tới GameObject, component, prefab, Sprite, AudioClip, ScriptableObject. |

### 7.1. Inline class không bảo toàn mọi danh tính tham chiếu C#

Xét một custom class:

```csharp
[System.Serializable]
public class EffectData
{
    public int power;
}
```

Ở runtime, hai field C# có thể cùng trỏ tới một instance `EffectData`. Nhưng khi Unity **serialize inline** các class dữ liệu kiểu này, nó lưu nội dung theo từng vị trí field. Nếu cần bảo toàn alias/shared identity khi deserialize, **không nên dựa vào inline serialization**.

Tương tự, kiểu class gắn vào field kiểu base thường không giữ đầy đủ thông tin subtype chỉ nhờ `[Serializable]` và `[SerializeField]`. Những trường hợp cần đa hình/đồ thị tham chiếu là lý do tồn tại `[SerializeReference]`.

### 7.2. Reference đến UnityEngine.Object

Ví dụ:

```csharp
[SerializeField] private GameObject enemyPrefab;
[SerializeField] private Transform target;
[SerializeField] private AudioClip hitSound;
[SerializeField] private Sprite icon;
[SerializeField] private LootTableAsset lootTable;
```

Đây là reference đến đối tượng Unity, với những khác biệt về nơi tồn tại:

- **Asset reference:** prefab, AudioClip, Sprite hoặc ScriptableObject trong Project có thể được tham chiếu từ những asset/scene tương thích.
- **Scene object reference:** một component trong scene có thể trỏ tới Transform/GameObject thuộc scene phù hợp. Một **Prefab Asset độc lập** thường không thể giữ bền vững reference tới một GameObject chỉ tồn tại ở scene cụ thể.
- **Runtime reference:** object vừa được `Instantiate` phải được chuyển tới component cần dùng qua kết quả trả về, phương thức khởi tạo hoặc cơ chế đăng ký. Đổi tên hay đường dẫn trong Hierarchy không phải cơ chế định danh runtime đáng tin.
- **Đối tượng bị Destroy:** reference tới `UnityEngine.Object` có quy tắc so sánh `== null` đặc biệt; cần kiểm tra trước khi truy cập. Field vẫn có thể mất reference khi asset/object bị xóa hoặc GUID bị thay.

**Không dùng `[SerializeReference]` để thay cho reference tới GameObject/Transform/ScriptableObject.** Thuộc tính này dành cho các **managed object C# phù hợp**, không dùng để lưu instance kế thừa `UnityEngine.Object`.

### 7.3. ScriptableObject cho dữ liệu chia sẻ

Nếu nhiều component/prefab cần đọc **cùng một bộ cấu hình** và muốn chỉnh tập trung, một ScriptableObject asset thường hợp lý hơn việc sao chép inline class vào từng nơi.

Ví dụ, `LootTablePreview` của ba scene cùng trỏ tới `StarterLootTable.asset`. Khi bạn sửa cấu hình asset ở Edit Mode, cả ba nơi cùng đọc một nguồn. Khi gameplay muốn thay dữ liệu chỉ cho một phiên chơi, nên tạo/copy dữ liệu runtime phù hợp hoặc tách trạng thái runtime khỏi asset; đừng tự ý sửa asset dùng chung như một cách lưu tình trạng tạm thời của một instance.

## 8. `[SerializeReference]`: hỗ trợ đa hình và quan hệ tham chiếu

### 8.1. Khi nào cần?

Không phải mọi class cần `[SerializeReference]`. Nó dành cho trường hợp như:

- Một field kiểu **abstract base class** hoặc **interface** cần chứa các instance concrete subtype khác nhau.
- Danh sách chứa nhiều loại hành vi/dữ liệu con, mỗi loại có thêm field riêng.
- Cần bảo toàn `null` hoặc quan hệ nhiều field cùng tham chiếu **một managed object** trong cùng host serialize.
- Cấu trúc tham chiếu có quan hệ vòng mà inline serialization không biểu diễn hợp lý.

Managed reference có **chi phí và độ phức tạp** cao hơn inline trong một số tình huống. Với danh sách record đơn giản như `LootEntry`, `[Serializable]` + `[SerializeField]` thường đủ.

### 8.2. Ví dụ các quy tắc phần thưởng đa hình

Tạo file **`Assets/Scripts/RewardRulesExample.cs`**:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public abstract class RewardRule
{
    public abstract int GetCoins(int playerLevel);
}

[Serializable]
public sealed class FlatCoinsRule : RewardRule
{
    [SerializeField, Min(0)] private int coins = 10;

    public override int GetCoins(int playerLevel)
    {
        return coins;
    }
}

[Serializable]
public sealed class LevelCoinsRule : RewardRule
{
    [SerializeField, Min(0)] private int coinsPerLevel = 2;

    public override int GetCoins(int playerLevel)
    {
        return Mathf.Max(0, playerLevel) * coinsPerLevel;
    }
}

public class RewardRulesExample : MonoBehaviour
{
    [SerializeField, Min(1)] private int playerLevel = 3;

    // SerializeReference áp dụng cho các phần tử managed
    // trong collection này, giúp giữ kiểu con thực tế.
    [SerializeReference] private List<RewardRule> rules =
        new List<RewardRule>();

    private void Reset()
    {
        // Unity gọi Reset khi thêm component trong Editor,
        // hoặc khi người dùng chọn Reset ở component.
        rules = new List<RewardRule>
        {
            new FlatCoinsRule(),
            new LevelCoinsRule()
        };
    }

    private void Start()
    {
        foreach (RewardRule rule in rules)
        {
            if (rule == null)
            {
                continue;
            }

            Debug.Log(
                $"{rule.GetType().Name}: {rule.GetCoins(playerLevel)}",
                this
            );
        }
    }
}
```

Với `playerLevel = 3`, kết quả dự kiến là:

- `FlatCoinsRule: 10`.
- `LevelCoinsRule: 6`.

Hai phần tử có **kiểu cụ thể khác nhau**, dù danh sách có kiểu `List<RewardRule>`. Vì field đánh dấu `[SerializeReference]`, Unity có thể lưu subtype và field riêng của từng instance.

**Cách thử:**

1. Gắn component **RewardRulesExample** lên một Empty GameObject.
2. Unity gọi `Reset` khi thêm component trong Editor; nếu danh sách chưa có phần tử, thử lệnh **Reset** của component ở Edit Mode.
3. Xem trường `Rules` trong Inspector. Khả năng chọn subtype và cách hiển thị managed reference có thể khác giữa các phiên bản Unity hoặc custom editor; nếu không có bộ chọn kiểu, ví dụ vẫn tạo hai subtype qua `Reset`.
4. Đặt `Player Level = 3`; lưu scene, Play và kiểm tra Console. Dừng Play, lưu/mở lại scene rồi kiểm tra các loại phần tử được giữ.
5. Sửa giá trị `Coins` hoặc `Coins Per Level` của từng rule trong Inspector nếu phiên bản Editor cho chỉnh phần tử; Play lại và kiểm tra kết quả.

**Chú ý về giới hạn:** managed reference gắn với **host** đang serialize (chẳng hạn một component hoặc ScriptableObject). Nó có thể bảo toàn việc nhiều field trong cùng host trỏ tới cùng object managed, nhưng **không tạo thành một asset dùng chung giữa nhiều component/host khác nhau**. Muốn chia sẻ dữ liệu giữa nhiều host, cân nhắc `ScriptableObject`.

### 8.3. Điều kiện của kiểu dùng với SerializeReference

Các instance gán cho `[SerializeReference]` phải là **đối tượng managed phù hợp**, thông thường là class custom có thể serialize, không phải struct value type, và không kế thừa `UnityEngine.Object`. Kiểu thực tế phải tương thích với kiểu field khai báo.

Nếu bạn đổi tên lớp, namespace hoặc assembly chứa subtype đã được lưu, Unity có thể không còn phân giải được managed reference cũ. Vì vậy, khi refactor các kiểu dữ liệu dùng `SerializeReference`, cần **kế hoạch migration**, kiểm tra dữ liệu đã lưu và sử dụng cơ chế tương thích phiên bản phù hợp.

## 9. Dictionary: chọn cấu trúc thay thế thay vì ép serializer

Một bảng tra cứu số lượng theo mã vật phẩm trong gameplay có thể rất hợp với C# `Dictionary<string, int>`:

```csharp
private Dictionary<string, int> countByItemId =
    new Dictionary<string, int>();
```

Đây là cấu trúc runtime hợp lệ. Tuy nhiên, **Unity không serialize trực tiếp Dictionary như một field Inspector tiêu chuẩn**.

### 9.1. Cách đơn giản: lưu List bản ghi, dựng Dictionary khi chạy

Dùng một list các cặp dữ liệu có thể chỉnh trong Inspector:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public class ItemCount
{
    public string itemId;
    [Min(0)] public int count;
}

public class ItemIndexExample : MonoBehaviour
{
    [SerializeField] private List<ItemCount> items =
        new List<ItemCount>();

    // Index runtime: không cần Unity serialize trực tiếp.
    private Dictionary<string, int> lookup;

    private void Awake()
    {
        lookup = new Dictionary<string, int>();

        foreach (ItemCount entry in items)
        {
            if (entry == null || string.IsNullOrEmpty(entry.itemId))
            {
                continue;
            }

            if (lookup.ContainsKey(entry.itemId))
            {
                Debug.LogWarning(
                    $"Mã vật phẩm bị trùng: {entry.itemId}", this
                );
                continue;
            }

            lookup.Add(entry.itemId, Mathf.Max(0, entry.count));
        }
    }

    public int GetCount(string itemId)
    {
        if (lookup != null &&
            !string.IsNullOrEmpty(itemId) &&
            lookup.TryGetValue(itemId, out int count))
        {
            return count;
        }

        return 0;
    }
}
```

Cách này có ưu điểm rõ ràng:

- Unity lưu **`List<ItemCount>`** vì kiểu bản ghi và collection được hỗ trợ.
- Inspector cho phép người thiết kế thêm/bớt entry mà không cần custom drawer.
- `Dictionary` chỉ là **index runtime** để tra cứu nhanh, được dựng từ dữ liệu đã lưu.
- Có nơi rõ ràng để kiểm tra mã rỗng, trùng khóa và số lượng âm.

**Giới hạn:** nếu list cấu hình thay đổi **sau `Awake`** trong runtime, bạn cần chủ động dựng lại `lookup` hoặc cập nhật hai cấu trúc theo cùng một quy trình. Unity không tự giữ chúng đồng bộ.

### 9.2. Khi nào dùng ISerializationCallbackReceiver?

Unity cung cấp interface `ISerializationCallbackReceiver` với `OnBeforeSerialize()` và `OnAfterDeserialize()`. Một phương án nâng cao là chuyển dữ liệu giữa **dictionary runtime** và **cặp list key/value serializable**.

Tuy nhiên, trước khi làm, cần xác định rõ:

- Nguồn dữ liệu chuẩn là dictionary hay list? Chỉnh dữ liệu qua Inspector có bị ghi đè bởi callback tiếp theo không?
- Hai list có cùng độ dài không? Khóa bị trùng hoặc rỗng được giải quyết thế nào?
- Dữ liệu có ổn định khi prefab override, reload hoặc chạy trong Editor không?
- Callback serialization có thể chạy ở ngữ cảnh/luồng không phù hợp cho nhiều Unity API. **Không gọi `Instantiate`, sửa scene, truy cập đa số Unity API hay làm việc nặng trong callback**; chỉ chuyển đổi dữ liệu C# cần thiết.

Với khóa học hoặc dữ liệu thiết kế đơn giản, **List + dựng index khi chạy** thường dễ hiểu và dễ bảo trì hơn một wrapper phức tạp. Chỉ thêm callback nếu thật sự cần và đã thiết kế quy tắc đồng bộ.

## 10. Các giới hạn dễ gây mất dữ liệu khi refactor

### 10.1. Đổi tên field đã có dữ liệu

Unity thường dựa vào tên field trong dữ liệu serialize. Khi đổi `enemyCount` thành `spawnCount` trong code, các scene/prefab/asset đã lưu có thể không còn ánh xạ giá trị cũ vào field mới.

Nếu đang thực hiện **đổi tên field** mà muốn giữ dữ liệu, cân nhắc `FormerlySerializedAs`:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public class SpawnLimit : MonoBehaviour
{
    [FormerlySerializedAs("enemyCount")]
    [SerializeField] private int spawnCount = 5;
}
```

Thuộc tính này giúp Unity nhận diện tên field cũ khi deserialize. Nó **không phải** công cụ tự động xử lý mọi thay đổi kiểu dữ liệu, chuyển class, thay schema collection hay đổi tên subtype của `[SerializeReference]`. Với migration phức tạp, cần bản sao dữ liệu và quy trình chuyển đổi có kiểm chứng.

### 10.2. Static, readonly và property dễ tạo kỳ vọng sai

- `static` thuộc trạng thái lớp trong quá trình chạy; Unity không serialize nó theo quy tắc field thông thường.
- `readonly` và `const` không phải field Unity lưu như cấu hình Inspector thông dụng.
- C# property không tự trở thành một field serialized. Bạn có thể có getter trả giá trị từ field được serialize, nhưng không nên kỳ vọng một getter tính toán xuất hiện như cấu hình có thể lưu.
- Một custom class có `[Serializable]` không biến mọi field ở mọi cấp thành dữ liệu hợp lệ: những field bên trong vẫn phải phù hợp với quy tắc serializer.
- `[HideInInspector]` có thể ẩn một field đang được serialize; **ẩn khỏi Inspector không đồng nghĩa loại trừ serialization**.

### 10.3. Sự khác biệt giữa asset, scene và prefab instance

| Nơi lưu | Ví dụ field/reference | Điều cần để ý |
| --- | --- | --- |
| **ScriptableObject asset** | `List<LootWave>`, reference tới prefab/audio/sprite asset | Dùng lại qua nhiều scene; sửa asset có thể ảnh hưởng mọi nơi cùng trỏ tới. |
| **Prefab asset** | Field trên component, reference nội bộ prefab, reference tới asset ngoài | Không nên kỳ vọng prefab asset lưu direct reference bền vững đến object chỉ có ở scene. |
| **Instance trong scene** | Override list/field, reference tới GameObject cùng scene | Sửa instance có thể chỉ tạo override; cần lưu scene để giữ cấu hình. |
| **Instance runtime** | `Instantiate` một prefab rồi gọi `SetTarget` hoặc sửa list | Thay đổi thông thường không tự ghi lại file prefab/scene khi thoát Play. |

Khi copy, chuyển hoặc xóa asset, giữ **`.meta`** phù hợp vì Unity dùng metadata/identifier để duy trì nhiều asset reference. Xóa và tạo lại asset với một GUID khác có thể khiến reference thành **Missing**.

### 10.4. Serialization không thay thế validation

Inspector có thể cho phép người thiết kế nhập chuỗi trống, phần tử `null`, trùng mã, số lượng không hợp lý hoặc reference tới prefab sai vai trò. Vì vậy, các hệ thống nhận dữ liệu cần kiểm tra:

```csharp
if (string.IsNullOrWhiteSpace(itemId))
{
    Debug.LogError("Mã vật phẩm không hợp lệ.", this);
    return;
}

if (pickupPrefab == null)
{
    Debug.LogError("Thiếu prefab vật phẩm.", this);
    return;
}
```

Đây là các đoạn mẫu đặt trong **phương thức của một MonoBehaviour** có sẵn biến `itemId` và `pickupPrefab`. Trong game thật, validation còn có thể đặt ở `OnValidate()` (Editor callback) với giới hạn phù hợp, trong code import asset hoặc trong công cụ kiểm tra dữ liệu trước khi build.

Không sửa hoặc khởi tạo đối tượng phức tạp một cách tùy tiện trong các callback Editor/serialization có thể được gọi nhiều lần. Ưu tiên cảnh báo có thông tin cụ thể và dữ liệu được chuẩn hóa bởi một quy trình rõ ràng.

## 11. Chọn cách lưu theo bài toán

| Yêu cầu | Cách lựa chọn thông thường | Vì sao |
| --- | --- | --- |
| Danh sách prefab enemy có số lượng thay đổi | `List<GameObject>` hoặc `List<SpawnEntry>` serializable | Dễ cấu hình trong Inspector. |
| Mảng điểm spawn cố định theo thứ tự | `Transform[]` | Một chiều, tham chiếu trực tiếp tới scene object. |
| Nhiều wave, mỗi wave có nhiều entry | `List<WaveRow>` với `WaveRow` có `List<Entry>` | Wrapper phù hợp quy tắc serialization. |
| Tra cứu `itemId -> count` nhanh lúc runtime | Serialized `List<ItemCount>` + `Dictionary` runtime | Giữ dữ liệu dễ chỉnh, lookup nhanh. |
| Nhiều kiểu quy tắc thưởng kế thừa base class | `[SerializeReference] List<RewardRule>` | Cần lưu subtype thực tế. |
| Nhiều component cùng dùng một bảng cấu hình | `ScriptableObject` asset reference | Một nguồn dữ liệu chia sẻ độc lập scene. |
| Camera cần Player Transform trong scene | `[SerializeField] Transform target` | Unity object reference rõ ràng, không tìm theo tên. |
| Prefab asset phải dùng Player spawn khi Play | Truyền reference qua `Initialize/SetTarget` sau `Instantiate` | Scene object được xác định theo vòng đời runtime. |
| Cần lưu progress người chơi giữa các phiên chơi | Hệ thống save/load riêng | Unity scene/prefab serialization không tự là file save của người chơi. |
| Cần serialize đồ thị managed nhiều loại node | `[SerializeReference]` hoặc hệ thống lưu chuyên dụng | Inline class không phù hợp để giữ mọi alias/cycle. |

## 12. Bài tập thực hành

### Bài 1 — Phân loại field

Xét component:

```csharp
[System.Serializable]
public class ItemRecord
{
    public string id;
    public int amount;
}

public class StorageExample : MonoBehaviour
{
    [SerializeField] private List<ItemRecord> items;
    [SerializeField] private Dictionary<string, int> amounts;
    [SerializeField] private int[,] tileGrid;
    [SerializeField] private GameObject playerPrefab;
    private int runtimeCounter;
}
```

Hỏi: những field nào **thông thường được Unity serialize trực tiếp**? Hai field collection nào cần chuyển cấu trúc? `runtimeCounter` có được lưu mặc định không?

### Bài 2 — Thiết kế nested collection hợp lệ

Bạn cần lưu ba wave, mỗi wave có một danh sách mã item và số lượng. Hãy đề xuất kiểu `[Serializable]` phù hợp; giải thích vì sao `List<WaveData>`, với `WaveData` chứa `List<Entry>`, có thể là lựa chọn dễ cấu hình hơn `List<List<Entry>>`.

### Bài 3 — Giá trị inline và tham chiếu

Hai enemy component cần dùng **chung một bộ dữ liệu sát thương**. Hãy chọn giữa:

1. Mỗi component có `[SerializeField] DamageData` (custom class inline).
2. Mỗi component có reference tới cùng một ScriptableObject `DamageConfigAsset`.
3. Mỗi component dùng `[SerializeReference] DamageRule`.

Giải thích trường hợp nào phù hợp nếu cần **chia sẻ một cấu hình asset duy nhất** và trường hợp nào phù hợp nếu chỉ cần **nhiều subtype quy tắc riêng trên một host**.

### Bài 4 — Kiểm tra dữ liệu sau khi serialize

Làm lại `StarterLootTable` ở phần 6: hai wave gồm `coin x3`, `potion x1` và `coin x5`. Sau khi lưu và mở lại asset/scene:

- Có bao nhiêu `LootEntry` tổng cộng?
- `CountAllItems()` phải trả bao nhiêu?
- Nếu bỏ một prefab reference, điều gì xảy ra với kết quả đếm?
- Nếu đổi tên `amount` thành `quantity` trong code mà không migration, có nguy cơ gì?

### Bài 5 — Managed reference

Dùng `RewardRulesExample` với `playerLevel = 3`, gồm `FlatCoinsRule` (10 coin) và `LevelCoinsRule` (2 coin/level). Dự đoán Console, rồi giải thích vì sao danh sách `List<RewardRule>` ở ví dụ đánh dấu `[SerializeReference]` thay vì chỉ `[SerializeField]`.

### Đáp án/gợi ý tự đối chiếu

**Bài 1:** `items` và `playerPrefab` thuộc nhóm hỗ trợ; `amounts` (`Dictionary`) và `tileGrid` (mảng hai chiều) không được hỗ trợ trực tiếp bởi serializer thông thường. `runtimeCounter` là private field không có `[SerializeField]`, nên không được lưu theo quy tắc thông thường.

**Bài 2:** tạo `[Serializable] class Entry { public string id; public int amount; }` và `[Serializable] class WaveData { public List<Entry> entries; }`. Host khai báo `[SerializeField] List<WaveData> waves;`. Unity nhìn mỗi cấp container như một field của một kiểu hỗ trợ.

**Bài 3:** chọn **ScriptableObject asset** khi hai enemy ở hai component/host cần cùng một cấu hình chia sẻ và được chỉnh tập trung. Inline class phù hợp dữ liệu riêng theo giá trị; `[SerializeReference]` phù hợp subtype/managed identity **trong host**, không thay cho một asset dùng chung xuyên nhiều host.

**Bài 4:** có **3 entry** (2 ở wave đầu, 1 ở wave sau); tổng amount **9**. Thiếu prefab reference không tự làm `CountAllItems` giảm vì code hiện tại vẫn cộng số lượng của entry — nhưng `PrintSummary` sẽ báo “Chưa gán”; muốn không cho spawn phải validation riêng. Đổi tên field mà không migration có thể khiến dữ liệu amount cũ không còn ánh xạ sang field mới; cân nhắc `[FormerlySerializedAs("amount")]`.

**Bài 5:** Console dự kiến `FlatCoinsRule: 10` và `LevelCoinsRule: 6`. `[SerializeReference]` giữ thông tin subtype cụ thể trong danh sách, cho phép các field và cách tính riêng của từng rule.

## 13. Checklist trước khi dùng serialization trong dự án thật

- [ ] Chọn field với kiểu được Unity hỗ trợ, và biết khi nào cần `[SerializeField]` hoặc `[Serializable]`.
- [ ] Dùng mảng một chiều/`List<T>` có kiểu phần tử phù hợp; đã thay trực tiếp `Dictionary`, mảng nhiều chiều hoặc nested collection bằng cấu trúc hỗ trợ khi muốn lưu trong Inspector.
- [ ] Phân biệt **inline class**, **managed reference** (`[SerializeReference]`) và **UnityEngine.Object reference**.
- [ ] Chọn `ScriptableObject` khi nhiều object cần dùng chung cấu hình asset.
- [ ] Đã thử lưu scene/asset, đóng/mở lại và xác minh số lượng phần tử, subtype, giá trị và reference vẫn đúng.
- [ ] Không kỳ vọng chỉnh dữ liệu runtime ở Play Mode sẽ tự ghi lại prefab/scene hoặc trở thành save game.
- [ ] Có quy tắc xử lý khóa trùng, entry rỗng, reference Missing, giá trị không hợp lệ.
- [ ] Dùng `FormerlySerializedAs` hoặc migration có kiểm chứng khi refactor tên field đang được lưu.
- [ ] Giữ file `.meta` cùng asset và theo dõi thay đổi scene/prefab/asset trong version control.
- [ ] Khi dùng `ISerializationCallbackReceiver`, chỉ chuyển đổi dữ liệu an toàn, tránh thao tác Unity API/scene và công việc nặng trong callback.
- [ ] Đã kiểm tra trong Editor và cân nhắc hành vi trên bản build/thiết bị đích, nhất là với dữ liệu được load, spawn và lưu runtime.

**Kết quả mong đợi:** người học biết chọn collection, kiểu tùy chỉnh và loại tham chiếu phù hợp với quy tắc Unity serialization; tạo được asset dữ liệu chứa danh sách lồng qua wrapper, dùng reference tới prefab từ scene, và hiểu khi nào cần managed reference, dữ liệu runtime hoặc hệ thống save/load riêng. Kiến thức này giúp các hệ thống prefab, nhân vật, vật lý, hình ảnh, âm thanh và quản lý tài nguyên dễ bảo trì hơn khi game lớn dần.
