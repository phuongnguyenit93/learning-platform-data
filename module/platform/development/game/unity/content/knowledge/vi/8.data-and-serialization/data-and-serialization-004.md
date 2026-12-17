# Thiết kế ScriptableObject làm tài nguyên dữ liệu dùng chung

## 1. Bài toán: nhiều GameObject cùng cần một bộ dữ liệu

Trong game Unity, nhiều Scene, GameObject, Prefab và script C# có thể cần truy cập cùng thông tin: tên và biểu tượng vật phẩm, sát thương cơ bản của vũ khí, cấu hình âm thanh, tốc độ nhân vật, độ khó của một loại kẻ địch hoặc dữ liệu từng nhiệm vụ. Nếu mỗi MonoBehaviour tự lưu một bản sao của những thông số này, việc đổi thiết kế sẽ phải lặp lại ở nhiều nơi, dễ sai lệch giữa các Scene và khó theo dõi nguồn dữ liệu chuẩn.

**ScriptableObject** là một lớp kế thừa `UnityEngine.ScriptableObject` dùng để tạo đối tượng dữ liệu có thể được Unity serialize thành **asset** trong Project. Các MonoBehaviour và Prefab có thể cùng tham chiếu **một asset**, nhờ đó cùng đọc định nghĩa được chỉnh trong Inspector mà không cần đặt thêm GameObject chỉ để chứa dữ liệu.

Ví dụ: ba Prefab vật phẩm đặt ở hai level cùng tham chiếu asset `GemBlue.asset` chứa `id = gem.blue`, tên “Tinh thể xanh”, biểu tượng, giá bán và giới hạn số lượng. Khi người thiết kế đổi tên hiển thị trong asset, những nơi đọc tên từ asset sẽ dùng giá trị mới. Nhưng **số tinh thể mà mỗi người chơi đã nhặt** phải nằm trong dữ liệu runtime của phiên chơi, không nằm trong định nghĩa tài nguyên dùng chung.

Sau bài này, bạn có thể:

1. Phân biệt asset ScriptableObject với Scene, Prefab, MonoBehaviour và trạng thái phiên chơi.
2. Thiết kế một `ItemDefinition` dùng chung, tạo các asset trong Editor và tham chiếu chúng từ Prefab.
3. Tạo danh mục tra cứu bằng định danh ổn định, đồng thời lưu số lượng vật phẩm ở đối tượng runtime riêng.
4. Hiểu giới hạn serialization của Unity, tác động của việc sửa asset và cơ chế nạp tài nguyên vào build.
5. Kiểm tra dữ liệu, tham chiếu, phạm vi thay đổi và hành vi khi chuyển Scene hoặc khởi động lại game.

## 2. ScriptableObject nằm ở đâu trong kiến trúc Unity?

| Cơ chế | Lưu gì? | Vòng đời và nơi sử dụng |
| --- | --- | --- |
| **Scene** | GameObject và Component của màn chơi hoặc UI | Tải/dỡ theo màn, chứa instance đang hoạt động. |
| **Prefab** | Mẫu GameObject/Component và các tham chiếu được serialize | Dùng tạo instance trong Scene hoặc khi `Instantiate`. |
| **MonoBehaviour** | Hành vi và trạng thái của một GameObject đang hoạt động | Chịu vòng đời `Awake`, `OnEnable`, `Update`, `OnDestroy`. |
| **ScriptableObject asset** | Định nghĩa hoặc cấu hình dùng chung | Tồn tại dưới dạng asset, có thể được nhiều Prefab/Scene tham chiếu. |
| **Lớp C# runtime thông thường** | Dữ liệu thay đổi của một phiên chơi | Do code tạo, cập nhật và hủy; không tự thành asset Unity. |
| **Dữ liệu lưu game** | Snapshot cần khôi phục sau khi thoát game | Phải được ghi/đọc bằng cơ chế lưu trữ có chủ đích. |

ScriptableObject **không phải Component**, nên không kéo trực tiếp nó vào GameObject như `MonoBehaviour`. Thay vào đó, ta tạo asset trong cửa sổ Project, sau đó kéo asset đó vào **field tham chiếu** trên Component hoặc một ScriptableObject khác.

Một ScriptableObject có thể được tạo ở runtime bằng `ScriptableObject.CreateInstance<T>()` hoặc nhân bản từ asset bằng `Instantiate`. Nhưng đối tượng runtime đó không tự trở thành file asset được lưu trong Project. Asset trong Project là một khái niệm riêng: nó được lưu bởi Editor, có đường tham chiếu và metadata tương ứng.

### Sơ đồ nguồn dữ liệu và nơi sử dụng

```mermaid
flowchart LR
    A[GemBlue.asset: ItemDefinition] --> B[GemPickup.prefab]
    B --> C[Pickup A ở Level01]
    B --> D[Pickup B ở Level02]
    A --> E[ItemCatalog.asset]
    C --> F[Inventory: số lượng runtime]
    D --> F
    F --> G[HUD: hiển thị số lượng]
```

`GemBlue.asset` là **định nghĩa**; `Inventory` là **trạng thái thực tế**; HUD là **phần trình bày**. Tách ba vai trò này giúp thay hình ảnh hoặc giá trị thiết kế mà không ghi đè số lượng của người chơi.

## 3. Khi nào nên dùng ScriptableObject?

| Nhu cầu | Có phù hợp? | Lý do |
| --- | --- | --- |
| Danh mục vật phẩm, kỹ năng, loại đạn, loại kẻ địch | **Có** | Nhiều nơi cùng đọc một định nghĩa. |
| Cấu hình âm thanh, mức độ khó, cân bằng game | **Có** | Người thiết kế chỉnh trong Inspector mà ít phải sửa code. |
| Bảng tham chiếu sprite/audio clip cho UI hoặc Prefab | **Có** | Lưu liên kết đến Unity asset. |
| Máu hiện tại của từng kẻ địch được spawn từ một Prefab | **Không nên lưu trực tiếp trên asset** | Mỗi instance cần trạng thái riêng; nếu sửa asset, các đối tượng cùng tham chiếu có thể thấy cùng thay đổi. |
| Điểm hiện tại, số lượng item trong túi đồ của người chơi | **Không nên dùng asset làm nơi lưu duy nhất** | Đây là dữ liệu thay đổi theo phiên và cần cơ chế reset/lưu game. |
| Lưu tiến trình sau khi đóng ứng dụng | **Không tự đáp ứng** | Asset ScriptableObject không phải hệ thống lưu game của bản build. |

**Quy tắc thực dụng:** dữ liệu trả lời câu hỏi “loại vật phẩm này **là gì**?” phù hợp với ScriptableObject; dữ liệu trả lời “người chơi này **đang có bao nhiêu**?” phù hợp với trạng thái runtime hoặc bản lưu.

ScriptableObject không tự làm dữ liệu bất biến. Các field vẫn có thể bị code sửa nếu được mở quyền ghi; nhiều đối tượng cùng trỏ vào asset có thể quan sát thay đổi đó. Vì vậy, thiết kế **chỉ đọc từ bên ngoài** là một quy ước quan trọng cho asset cấu hình.

## 4. Thiết kế một `ItemDefinition` có trách nhiệm rõ ràng

Giả sử game 2D có ba loại vật phẩm: tinh thể xanh, bình hồi máu và chìa khóa. Mỗi loại có mã ổn định, tên hiển thị, biểu tượng, giá bán và số lượng tối đa cho **một ô chứa loại vật phẩm đó** trong prototype.

Tạo file `ItemDefinition.cs` với nội dung:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "Item_New",
    menuName = "Game Data/Item Definition")]
public sealed class ItemDefinition : ScriptableObject
{
    [Header("Định danh")]
    [SerializeField] private string itemId = "item.new";
    [SerializeField] private string displayName = "Vật phẩm";

    [Header("Hiển thị và cân bằng")]
    [SerializeField] private Sprite icon;
    [SerializeField, Min(1)] private int maxStack = 1;
    [SerializeField, Min(0)] private int sellPrice = 0;

    public string ItemId => itemId;
    public string DisplayName => displayName;
    public Sprite Icon => icon;
    public int MaxStack => Mathf.Max(1, maxStack);
    public int SellPrice => Mathf.Max(0, sellPrice);

    private void OnValidate()
    {
        maxStack = Mathf.Max(1, maxStack);
        sellPrice = Mathf.Max(0, sellPrice);
    }
}
```

Đọc lần lượt các quyết định:

- `CreateAssetMenu` thêm lệnh tạo asset trong menu **Assets > Create > Game Data > Item Definition** (vị trí hiển thị có thể khác theo phiên bản Unity).
- Các field `private` có `[SerializeField]` để Unity lưu và cho chỉnh trong Inspector; các property `public` chỉ cung cấp quyền **đọc**.
- `Sprite icon` giữ một tham chiếu đến asset hình ảnh có thể dùng chung. Tham chiếu này không sao chép nội dung ảnh vào mỗi Component.
- `[Min]` hỗ trợ nhập liệu trong Inspector; `OnValidate` củng cố giới hạn ở Editor. Không xem `OnValidate` là logic runtime hoặc công cụ xác minh duy nhất khi nhận dữ liệu từ hệ thống khác.
- `itemId` là định danh của **loại vật phẩm**, không phải mã của từng instance trong Scene. Phải duy trì duy nhất và ổn định khi phát triển hệ thống lưu game.

Việc đặt `ItemId` thành property chỉ đọc **không bảo đảm asset bất biến tuyệt đối**: Editor vẫn có thể sửa field serialize, và code ở chính lớp cũng có thể sửa. Đó là một ranh giới API có chủ đích nhằm ngăn phần lớn script gameplay vô tình ghi cấu hình.

### 4.1. Tạo asset trong Editor

1. Lưu `ItemDefinition.cs`, đợi Unity compile thành công.
2. Trong Project, tạo thư mục ví dụ `Assets/Game/Data/Items`.
3. Chọn **Create > Game Data > Item Definition** ba lần, tạo `GemBlue.asset`, `SmallPotion.asset` và `BronzeKey.asset`.
4. Chọn từng asset trong Inspector, nhập dữ liệu ở bảng sau, kéo Sprite đúng vào ô `Icon`.
5. Lưu Project/asset theo quy trình của Editor và giữ cả file `.meta` khi đưa asset vào quản lý phiên bản.

| Asset | `ItemId` | Tên hiển thị | `MaxStack` | `SellPrice` |
| --- | --- | --- | ---: | ---: |
| `GemBlue.asset` | `gem.blue` | Tinh thể xanh | 10 | 25 |
| `SmallPotion.asset` | `potion.small` | Bình hồi máu nhỏ | 5 | 40 |
| `BronzeKey.asset` | `key.bronze` | Chìa khóa đồng | 1 | 0 |

Đây là **dữ liệu ví dụ của bài học**, không phải quy tắc cân bằng mọi game. Dùng dấu chấm trong ID chỉ là quy ước dễ đọc; ứng dụng có thể chọn chuẩn đặt tên khác, miễn là thống nhất và có kiểm tra trùng lặp.

### 4.2. Vì sao định danh ổn định quan trọng hơn tên asset?

`displayName` có thể dịch, `GemBlue.asset` có thể đổi tên file, và Unity có định danh asset nội bộ trong file `.meta`. Nhưng khi thiết kế save game độc lập với phiên bản asset, nên có một **ID logic ổn định** như `gem.blue` để lưu và tra cứu.

Không dùng `GetInstanceID()` làm mã lưu lâu dài: ID runtime không phải định danh ổn định xuyên phiên chơi. Cũng không nên dùng tên hiển thị đã dịch làm khóa dữ liệu, vì biên tập nội dung hoặc bản địa hóa có thể thay đổi chuỗi đó.

## 5. Tạo một danh mục ScriptableObject dùng chung

Với vài asset, Prefab có thể tham chiếu trực tiếp từng `ItemDefinition`. Khi cần tra cứu từ mã trong bản lưu, UI danh sách hoặc nhiệm vụ, một asset danh mục giúp tập hợp dữ liệu.

Tạo `ItemCatalog.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(
    fileName = "ItemCatalog",
    menuName = "Game Data/Item Catalog")]
public sealed class ItemCatalog : ScriptableObject
{
    [SerializeField] private List<ItemDefinition> items =
        new List<ItemDefinition>();

    public ItemDefinition FindById(string id)
    {
        if (string.IsNullOrEmpty(id)) return null;

        foreach (ItemDefinition item in items)
        {
            if (item != null &&
                string.Equals(item.ItemId, id, StringComparison.Ordinal))
            {
                return item;
            }
        }

        return null;
    }
}
```

Tạo `ItemCatalog.asset`, kéo ba asset vật phẩm vào danh sách `Items`. Việc `ItemCatalog` tham chiếu đến `GemBlue` **không tạo bản sao của GemBlue**: nó giữ tham chiếu đến cùng asset. Thay `DisplayName` trong `GemBlue.asset` sẽ được những nơi dùng asset đó đọc lại theo giá trị mới.

Ví dụ dùng `FindById("gem.blue")` khi khôi phục túi đồ từ bản lưu. Nếu không tìm thấy mã, phương thức trả về `null`; mã gọi phải quyết định bỏ qua bản ghi, dùng dữ liệu thay thế hay báo lỗi có kiểm soát.

**Giới hạn của ví dụ:** tra cứu tuyến tính có độ phức tạp O(n), hợp lý với danh mục nhỏ. Với hàng nghìn định nghĩa hoặc tra cứu liên tục, có thể tạo `Dictionary<string, ItemDefinition>` **runtime** để tăng tốc và kiểm tra trùng ID khi khởi tạo. Dictionary đó là cache được dựng lại từ danh sách serialized, không phải trường mà Unity mặc định serialize thành asset.

### Kiểm tra chất lượng dữ liệu danh mục

Trước khi đưa vào build, kiểm tra:

- Mỗi `ItemId` có giá trị và **duy nhất** trong danh mục.
- Mỗi entry không `null`; không có cùng một asset bị thêm hai lần ngoài chủ đích.
- Giá trị giới hạn phù hợp: `MaxStack >= 1`, `SellPrice >= 0`.
- Sprite và những tham chiếu bắt buộc đã được gán.
- Asset mới xuất hiện trong catalog nếu tính năng tra cứu qua ID phụ thuộc vào catalog.

`OnValidate` có thể hỗ trợ cảnh báo trong Editor, nhưng với dự án nhiều asset nên có bước kiểm tra dữ liệu trước khi build. Một ScriptableObject không tự bảo đảm tính duy nhất xuyên nhiều asset chỉ bằng việc khai báo `[SerializeField]`.

## 6. Kết hợp ScriptableObject với Prefab và MonoBehaviour

Tạo một Prefab `GemPickup` để thử vật phẩm xuất hiện trong Scene. GameObject chứa `SpriteRenderer`, `Collider2D` bật **Is Trigger** và Component `ItemPickup`. Trường `Item` của Component trỏ trực tiếp tới `GemBlue.asset`.

```mermaid
flowchart LR
    A[GemBlue.asset] -->|tham chiếu| B[GemPickup.prefab]
    B --> C[GemPickup A trong Scene]
    B --> D[GemPickup B trong Scene]
    C --> E[Inventory của Player]
    D --> E
```

Nếu kéo Prefab vào nhiều Scene, mỗi instance có vị trí và vòng đời riêng nhưng có thể cùng đọc định nghĩa `GemBlue.asset`. Sửa **tham chiếu** của một instance sang `SmallPotion.asset` là một thay đổi tại field của instance (có thể thành Prefab override); sửa **nội dung** `GemBlue.asset` là thay đổi đối với mọi nơi đang tham chiếu GemBlue.

### 6.1. Trạng thái runtime thuộc về `Inventory`

Trong prototype này, `Inventory` hỗ trợ tối đa **một stack cho mỗi loại item**; giới hạn từ `MaxStack` là tổng số lượng tối đa của loại đó trong Inventory. Game thực tế có nhiều ô, túi trang bị hoặc cơ chế chia stack sẽ cần mô hình rộng hơn.

Tạo `Inventory.cs` và gắn lên Player:

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class Inventory : MonoBehaviour
{
    // Chỉ lưu trong RAM của phiên chơi; Unity không serialize Dictionary này.
    private readonly Dictionary<ItemDefinition, int> counts =
        new Dictionary<ItemDefinition, int>();

    public bool TryAdd(ItemDefinition definition, int amount)
    {
        if (definition == null || amount <= 0) return false;

        int current;
        counts.TryGetValue(definition, out current);

        // Chỉ chấp nhận toàn bộ yêu cầu nếu còn chỗ trong một stack.
        if (amount > definition.MaxStack - current) return false;

        int updated = current + amount;
        counts[definition] = updated;

        Debug.Log(
            $"Nhặt {definition.DisplayName}: {updated}/{definition.MaxStack}");
        return true;
    }

    public int GetCount(ItemDefinition definition)
    {
        if (definition == null) return 0;

        int count;
        return counts.TryGetValue(definition, out count) ? count : 0;
    }
}
```

Dictionary dùng `ItemDefinition` làm khóa vì các Pickup cùng dùng **cùng tham chiếu asset**. Điều này phù hợp để đếm vật phẩm trong một phiên runtime. Khi lưu/khôi phục qua nhiều lần chạy ứng dụng, nên chuyển sang ID logic thay vì ghi `GetInstanceID` hoặc dựa vào tham chiếu đối tượng runtime.

### 6.2. Prefab Pickup chỉ tham chiếu định nghĩa

Tạo `ItemPickup.cs`, gắn vào Prefab chứa Collider2D trigger:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class ItemPickup : MonoBehaviour
{
    [SerializeField] private ItemDefinition item;
    [SerializeField, Min(1)] private int quantity = 1;

    private bool collected;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || item == null) return;

        // Cho phép Collider2D nằm trên Player hoặc một đối tượng con.
        Inventory inventory = other.GetComponentInParent<Inventory>();
        if (inventory == null || !inventory.TryAdd(item, quantity))
            return;

        collected = true;
        Destroy(gameObject);
    }
}
```

Để trigger chạy trong vật lý 2D, cấu hình Player có Collider2D và Rigidbody2D phù hợp, Pickup có Collider2D bật `Is Trigger`; đừng trộn `Collider` 3D với callback `OnTriggerEnter2D`. Với game top-down, Player thường đặt Gravity Scale bằng 0. Đảm bảo bảng va chạm layer cho phép hai đối tượng tương tác.

**Luồng thực thi:** khi Player chạm Pickup, `ItemPickup` lấy `ItemDefinition` và số lượng trên instance, gọi `Inventory.TryAdd`. Inventory cập nhật số lượng **riêng của Player**. Chỉ khi thêm thành công, Pickup mới bị hủy. `ItemDefinition` vẫn giữ nguyên `MaxStack`, `SellPrice`, `DisplayName`.

Nếu hai pickup cùng tham chiếu `GemBlue.asset` với lượng lần lượt 2 và 3, sau khi nhặt Player có 5 tinh thể. Không có “count” nào được tăng trên `GemBlue.asset`, nên Player khác hoặc phiên chơi mới không tự nhận số lượng 5 đó.

## 7. Phân biệt định nghĩa dùng chung và trạng thái có thể thay đổi

Đây là lỗi thiết kế quan trọng nhất khi mới dùng ScriptableObject:

```csharp
// Cách làm dễ gây nhầm nếu đây là asset dùng chung:
// public int CurrentHealth;  // bị nhiều Enemy cùng ghi vào một asset

// Nên tách:
// EnemyStatsDefinition (ScriptableObject): MaxHealth, BaseDamage
// EnemyHealth (MonoBehaviour): currentHealth của từng Enemy instance
```

Giả sử mười Enemy cùng tham chiếu một `EnemyStatsDefinition.asset` có `MaxHealth = 100`:

| Dữ liệu | Đặt ở đâu? | Lý do |
| --- | --- | --- |
| Máu tối đa mặc định = 100 | `EnemyStatsDefinition.asset` | Cả loại Enemy dùng chung thông số cân bằng. |
| Máu hiện tại của Enemy A = 60 | `EnemyHealth` trên instance A | Chỉ A chịu sát thương. |
| Máu hiện tại của Enemy B = 100 | `EnemyHealth` trên instance B | Không bị thay theo A. |
| Tiền và vật phẩm người chơi có | `GameSession` / `Inventory` runtime | Gắn với một phiên chơi hoặc người chơi cụ thể. |
| Dữ liệu cần nhớ sau khi thoát game | Bản lưu có định dạng và vị trí lưu riêng | Cần thao tác lưu/đọc và chính sách phiên bản dữ liệu. |

### Vì sao không ghi trực tiếp vào asset lúc Play?

ScriptableObject là đối tượng có thể thay đổi trong bộ nhớ. Khi code ghi vào asset cấu hình dùng chung trong Play Mode, các hệ thống tham chiếu cùng đối tượng có thể nhìn thấy thay đổi **ngay trong phiên đó**. Trong Editor, thay đổi trên asset có thể còn ảnh hưởng dữ liệu dự án tùy thao tác và cách Editor đánh dấu/lưu asset; trong bản build, việc ghi vào đối tượng runtime **không tự lưu vĩnh viễn thành file asset** cho lần mở ứng dụng sau.

Do đó, đừng dựa vào việc đóng Play Mode để chắc chắn dữ liệu thiết kế trở về mặc định, và đừng coi việc tăng một field trên ScriptableObject là tính năng save game. Với thông số tạm riêng mỗi thực thể, hãy sao chép dữ liệu cần thiết vào một lớp runtime hoặc tạo **bản sao ScriptableObject runtime** khi có lý do cụ thể:

```csharp
// Tạo một bản sao runtime nếu thực sự cần một ScriptableObject độc lập.
ItemDefinition workingCopy = Object.Instantiate(sourceDefinition);

// Các hệ thống khác vẫn trỏ tới sourceDefinition nếu chưa chuyển tham chiếu.
// Khi hết dùng bản sao, chủ sở hữu phải dọn nó đúng vòng đời:
Object.Destroy(workingCopy);
```

Đây là mẫu minh họa ý tưởng; hai dòng tạo/hủy nằm ở **các thời điểm khác nhau**, không được đặt sát nhau trong luồng thực tế nếu còn cần sử dụng `workingCopy`. Bài mẫu Inventory phía trên **không cần clone** vì mọi số lượng được lưu riêng.

## 8. Unity serialize những gì trong một ScriptableObject?

Khi thấy giá trị trong Inspector và muốn nó sống qua lần mở dự án tiếp theo, cần hiểu phạm vi serialization của Unity:

| Trường hợp | Hành vi cần nhớ |
| --- | --- |
| Field `public` thuộc kiểu được Unity hỗ trợ | Thường được serialize nếu không bị loại bởi thuộc tính/quy tắc khác. |
| Field `private` có `[SerializeField]` và kiểu hỗ trợ | Được Unity serialize; nên dùng để giữ API chỉ đọc bên ngoài. |
| `static`, `const`, field `readonly` | Không được Unity serialize theo cơ chế field thông thường. |
| Property C# `public int Count { get; set; }` | Không được serialize chỉ vì có getter/setter; cần backing field phù hợp. |
| Mảng, `List<T>` với phần tử được hỗ trợ | Có thể serialize; thích hợp cho danh mục asset. |
| Class dữ liệu lồng có `[System.Serializable]` và cấu trúc hỗ trợ | Có thể serialize inline theo quy tắc của Unity. |
| `Dictionary<TKey,TValue>` | Không được Inspector/serializer chuẩn của Unity serialize trực tiếp như field thông thường; dùng danh sách hoặc cơ chế chuyển đổi riêng. |
| Tham chiếu `Sprite`, `AudioClip`, `Material`, `ScriptableObject` | Unity lưu tham chiếu đến `UnityEngine.Object` liên quan. |

`[SerializeReference]` cho phép biểu diễn một số tham chiếu managed và quan hệ đa hình phức tạp hơn, nhưng cần thiết kế riêng; không phải điều kiện để field tham chiếu đến một ScriptableObject asset hoạt động. Trong ví dụ `ItemDefinition`, field `Sprite` và `List<ItemDefinition>` trên Catalog đã là tham chiếu tới các Unity asset.

**Chú ý thay đổi schema:** đổi tên field serialized có thể làm dữ liệu cũ không còn ánh xạ theo tên mới nếu không có cơ chế chuyển đổi. Khi cần giữ giá trị cũ, Unity cung cấp những công cụ như `[FormerlySerializedAs]` cho một số trường hợp đổi tên field. Không tùy tiện xóa/đổi cấu trúc dữ liệu sau khi nhiều asset đã được nhập bằng Inspector.

## 9. Dùng ID khi thiết kế lưu game và tải lại tài nguyên

Hãy phân biệt **lưu định nghĩa** và **lưu trạng thái**. Asset `GemBlue.asset` đã được đóng gói theo cấu hình build và được tham chiếu bởi Prefab/Catalog. Nếu muốn nhớ Player có 5 tinh thể, một bản lưu có thể giữ dữ liệu như sau:

```json
{
  "version": 1,
  "items": [
    { "itemId": "gem.blue", "count": 5 },
    { "itemId": "key.bronze", "count": 1 }
  ]
}
```

Một DTO C# phù hợp với `JsonUtility` của Unity là:

```csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class InventoryEntrySave
{
    public string itemId;
    public int count;
}

[Serializable]
public sealed class InventorySave
{
    public int version = 1;
    public List<InventoryEntrySave> items =
        new List<InventoryEntrySave>();
}
```

Khi lưu, chuyển Dictionary runtime thành danh sách các cặp `ItemId` và `count`. Khi tải, dùng `ItemCatalog.FindById` để lấy lại định nghĩa; sau đó xác thực `count` (không âm, không vượt quy tắc stack) trước khi dựng trạng thái. Nếu một ID đã bị xóa khỏi dự án, quy trình tải cần xử lý mục thiếu một cách tường minh. Dữ liệu thật cũng cần quy tắc về vị trí lưu (thường dựa trên `Application.persistentDataPath`), thời điểm ghi, khôi phục khi lỗi và nâng phiên bản schema.

`JsonUtility` không serialize trực tiếp Dictionary runtime trong ví dụ Inventory; dùng danh sách DTO như trên là cách rõ ràng. Không ghi `name` của GameObject hoặc `GetInstanceID` làm khóa lâu dài, vì hai giá trị đó không được thiết kế để thay thế ID dữ liệu ổn định.

## 10. Tác động của việc sửa một asset được nhiều Scene dùng chung

Một lợi ích lớn cũng chính là rủi ro lớn của ScriptableObject: **một thay đổi có thể lan sang nhiều nơi**.

Giả sử `GemBlue.asset` đang được tham chiếu bởi `GemPickup.prefab`, hai Scene, UI danh mục và hệ thống bán đồ:

| Thao tác | Điều xảy ra |
| --- | --- |
| Đổi `DisplayName` của `GemBlue.asset` | Những nơi đọc tên từ asset thấy giá trị mới khi dữ liệu được nạp/đọc lại. UI đã cache chuỗi có thể cần refresh. |
| Đổi `SellPrice` từ 25 thành 30 | Những nơi dùng đúng asset và đọc giá hiện tại nhận 30; logic đã sao chép giá vào dữ liệu runtime từ trước không tự cập nhật. |
| Trên **một Prefab instance**, đổi field `item` sang `SmallPotion.asset` | Chỉ tham chiếu của instance đó thay đổi (có thể được lưu như Prefab override); bản thân GemBlue không đổi. |
| Trong Prefab Mode, đổi field `item` trên `GemPickup.prefab` | Những instance không override tham chiếu này có thể nhận asset được gán mới. |
| Sửa `CurrentHealth` lưu nhầm trong asset Enemy | Mọi đối tượng dùng chung asset có thể thấy cùng một giá trị runtime; lỗi chia sẻ trạng thái. |

Trước khi chỉnh asset dùng chung, hãy trả lời: **ai đang tham chiếu, thay đổi là định nghĩa toàn cục hay ngoại lệ cục bộ, và có runtime cache nào phải đồng bộ không?** Với vài trăm Prefab được spawn, một thay đổi tăng số Sprite lớn hoặc thêm AudioClip tham chiếu cũng có thể ảnh hưởng chi phí tài nguyên ở nhiều nơi.

### Tài nguyên và build

Một tham chiếu trực tiếp từ Scene/Prefab tới ScriptableObject và từ ScriptableObject tới Sprite/AudioClip tạo quan hệ phụ thuộc asset. Các tài nguyên cần thiết phải được Unity đưa vào nội dung build theo hệ thống đóng gói đang dùng; việc asset **chỉ nằm trong Project** chưa bảo đảm nó tự có mặt trong build nếu không thuộc nhóm được tham chiếu/đưa vào.

Với game nhỏ, tham chiếu Inspector trực tiếp thường đủ và dễ kiểm thử. Khi dữ liệu có số lượng lớn hoặc cần tải theo yêu cầu, có thể cân nhắc **Addressables** hay cơ chế quản lý asset khác, nhưng khi đó phải theo dõi handle, vòng đời tải/giải phóng và tính sẵn sàng bất đồng bộ. ScriptableObject không tự làm tài nguyên nhẹ hơn hoặc tự tổ chức streaming.

## 11. Thực hành hoàn chỉnh trong Unity Editor

Thực hành sau giới hạn ở một Scene thử nghiệm và một người chơi, tập trung vào định nghĩa dùng chung:

1. Tạo `ItemDefinition.cs`, `ItemCatalog.cs`, `Inventory.cs` và `ItemPickup.cs` như các phần trên; đợi Console không còn lỗi compile.
2. Tạo ba asset `GemBlue`, `SmallPotion`, `BronzeKey` và một asset `ItemCatalog`, nhập dữ liệu của bảng phần 4.
3. Tạo Player có Sprite, Collider2D, Rigidbody2D và Component `Inventory`. Với game 2D nhìn từ trên xuống, đặt `Gravity Scale = 0` cho Rigidbody2D; thêm cách di chuyển đơn giản đã có trong project.
4. Tạo một Prefab `GemPickup` với Collider2D bật trigger, gắn `ItemPickup`, kéo `GemBlue.asset` vào field `Item` và đặt `Quantity = 2`.
5. Kéo hai instance từ Prefab vào Scene. Ở instance thứ hai, đổi `Quantity = 3` (override cục bộ của field trên Component), không chỉnh asset `GemBlue`.
6. Play và cho Player chạm hai pickup. Console phải báo tổng `2/10` rồi `5/10`; cả hai pickup biến mất, còn dữ liệu trong `GemBlue.asset` không có field số lượng bị tăng.
7. Bố trí thêm một pickup thứ ba có `Quantity = 6`. Khi Player đã có 5/10, `TryAdd` từ chối thêm 6 vì vượt giới hạn; pickup vẫn ở Scene. Đây là quy tắc **nhận toàn bộ hoặc từ chối** của prototype, không phải hành vi tự chia stack.
8. Thoát Play. Chỉnh `SellPrice` của `GemBlue.asset` thành 30 trong Inspector khi không Play; mở lại các instance/prefab dùng GemBlue và kiểm tra những nơi đọc `SellPrice` nhận cấu hình mới. Sau đó hoàn nguyên giá nếu chỉ dùng để thử.
9. Chạy lại Play từ trạng thái khởi tạo Player mới: số lượng runtime phải bắt đầu từ 0, trừ khi project có quy tắc khôi phục dữ liệu riêng.

**Bằng chứng nên ghi lại:** ảnh Project chứa các asset và Catalog, Inspector của hai Pickup cùng trỏ tới GemBlue, Console sau lần nhặt thứ hai, và kết quả trường hợp vượt MaxStack. Đây là bằng chứng cho thiết kế dữ liệu, không yêu cầu trang trí hình ảnh hay triển khai hệ thống âm thanh trong bài này.

### Bảng kiểm thử theo mục tiêu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai Prefab instance dùng chung `GemBlue` | Cả hai đọc cùng ID, tên và MaxStack của asset. |
| Nhặt số lượng 2 rồi 3 | `Inventory.GetCount(gemBlue) == 5`; không thay đổi asset. |
| Nhặt thêm 6 khi đã có 5/10 | Bị từ chối; pickup chưa bị hủy; tổng vẫn là 5. |
| Player mới ở phiên chơi mới | Inventory mới bắt đầu rỗng. |
| Thay `SellPrice` của một asset | Các nơi đọc asset mới thấy giá trị cập nhật, không ép thay đổi trạng thái riêng của Player. |
| `ItemCatalog.FindById("gem.blue")` | Trả về đúng asset; ID không tồn tại trả `null`. |
| Hai asset có cùng `ItemId` | Báo lỗi cấu hình khi kiểm tra danh mục; phải sửa ID trùng trước khi phát hành. |
| Build trên thiết bị đích | Prefab tải được, Sprite và dữ liệu cần thiết xuất hiện, không có tham chiếu thiếu. |

## 12. Lỗi hay gặp và cách khoanh vùng

| Biểu hiện | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy lệnh tạo Item Definition | Script compile lỗi, tên file/tên lớp sai hoặc thiếu `CreateAssetMenu` | Kiểm tra Console, tên `ItemDefinition.cs` và khai báo lớp. |
| Field trong Inspector không giữ giá trị | Field không được serialize, kiểu không hỗ trợ hoặc đang dùng property thay cho field | Kiểm tra `[SerializeField]` và các quy tắc ở phần 8. |
| Sửa một item làm nhiều Enemy đổi cùng máu hiện tại | Đã đưa trạng thái thay đổi lên ScriptableObject dùng chung | Chuyển trạng thái sang Component/lớp runtime của từng instance. |
| Script bị `NullReferenceException` khi đọc Item | Asset chưa được kéo vào field hoặc Catalog chứa entry rỗng | Kiểm tra tham chiếu trên Prefab và các override tại Scene. |
| `FindById` trả nhầm loại item | ID trùng hoặc quy tắc ID không được kiểm tra | Xác minh danh mục, giữ định danh duy nhất và ổn định. |
| Sau khi restart game, số lượng item biến mất | Chỉ lưu Dictionary runtime, chưa có cơ chế save/load | Chuyển thành DTO ID + count và lưu/đọc theo vòng đời game. |
| Đổi mã ID khiến bản lưu cũ không tải được | Xem `ItemId` như nhãn tùy ý thay đổi | Dùng quy tắc migration hoặc ánh xạ ID cũ sang ID mới. |
| Build thiếu Sprite/dữ liệu | Asset không được tham chiếu/đóng gói theo cấu hình build | Kiểm tra phụ thuộc, Scene đưa vào build và quy trình tải asset. |
| Tốn bộ nhớ dù đã dùng ScriptableObject | Nhiều asset lớn được giữ tham chiếu hoặc cơ chế nạp/giải phóng chưa phù hợp | Dùng Unity Profiler/Memory Profiler, kiểm tra vòng đời tham chiếu trên thiết bị đích. |

Những asset ScriptableObject tham chiếu chung giúp quản lý dữ liệu dễ hơn, nhưng không thay thế phép đo. Nếu thay một Sprite nhỏ bằng texture lớn hoặc thêm nhiều AudioClip vào catalog, chi phí bộ nhớ và thời gian nạp có thể thay đổi. Khi tối ưu, đo trên build/thiết bị đích với cùng tình huống thử, thay vì suy luận chỉ từ số lượng ScriptableObject.

## 13. Bài tập vận dụng: thiết kế danh mục vũ khí

Một game có ba loại vũ khí: `Sword`, `Bow`, `Staff`. Mỗi loại có `WeaponId`, tên, Icon, `BaseDamage`, `AttackCooldown` và prefab hiệu ứng tương ứng. Hai người chơi cùng chọn `Sword`, nhưng người chơi A được tăng sát thương +5 bởi một buff tạm thời.

Hãy:

1. Đề xuất một ScriptableObject `WeaponDefinition` và nêu những field nên được serialize.
2. Chỉ ra nơi lưu `BaseDamage`, nơi lưu buff +5 và nơi tính sát thương thực khi tấn công.
3. Quyết định cách tạo danh mục `WeaponCatalog` để tra cứu qua ID khi tải bản lưu.
4. Mô tả điều gì xảy ra nếu người thiết kế đổi `BaseDamage` trên asset từ 10 thành 12; Player A có nên tự mất buff +5 không?
5. Viết ba ca kiểm thử: hai Player dùng chung định nghĩa, một Player nhận buff, và khởi động lại game với buff không được lưu.

### Gợi ý tự đối chiếu

- `WeaponDefinition` chứa dữ liệu **mặc định**: ID, tên, icon, sát thương cơ bản, cooldown và tham chiếu effect prefab.
- Mỗi Player có `WeaponRuntimeState` hoặc Component tương đương giữ buff/độ bền/đạn hiện có. Khi tính sát thương đơn giản: `Damage = Definition.BaseDamage + RuntimeBonus`.
- Cả hai cùng tham chiếu `Sword.asset`, nhưng chỉ Player A có `RuntimeBonus = 5`. Nếu `BaseDamage` tăng từ 10 lên 12 và game đọc giá trị hiện hành từ asset, A gây 17 và B gây 12; buff +5 của A không bị ghi lên asset.
- Nếu không muốn buff tồn tại sau khi thoát game, khởi tạo runtime state mới. Nếu muốn lưu, lưu ID vũ khí và trạng thái buff trong snapshot có schema phù hợp.
- Không sửa `Sword.asset` chỉ để cấp buff cho một Player, vì như thế có thể ảnh hưởng mọi người chơi và mọi đối tượng cùng tham chiếu định nghĩa.

## 14. Nguyên tắc chốt khi đưa vào dự án Unity

1. **Một asset cho một định nghĩa dùng chung:** ScriptableObject mô tả loại vật phẩm, vũ khí hoặc cấu hình; GameObject và Prefab trỏ tới định nghĩa.
2. **Trạng thái có chủ sở hữu runtime:** số lượng, HP hiện tại, cooldown hay buff thuộc phiên chơi/instance riêng, có quy tắc reset và lưu game rõ ràng.
3. **API đọc rõ ràng, dữ liệu serialize đúng:** field `[SerializeField]` với property đọc, chú ý kiểu dữ liệu được Unity hỗ trợ và thay đổi schema.
4. **ID ổn định, kiểm tra tham chiếu:** tránh ID trùng, field null và mất liên kết asset khi di chuyển/chỉnh sửa Project; giữ file `.meta` trong quản lý phiên bản.
5. **Xem phạm vi ảnh hưởng trước khi sửa:** thay cấu hình trong ScriptableObject asset có thể tác động nhiều Scene, Prefab và hệ thống UI; so sánh riêng dữ liệu định nghĩa với cache/runtime state.
6. **Kiểm chứng trên build thật:** các bước nạp Scene, tài nguyên hình ảnh/âm thanh và đo bộ nhớ/hiệu năng vẫn cần kiểm thử trên thiết bị đích.

Thiết kế tốt giúp **nhiều hệ thống cùng đọc một sự thật về loại dữ liệu**, trong khi mỗi phiên chơi giữ được trạng thái riêng. Đó là vai trò cốt lõi của ScriptableObject trong kiến trúc Unity: chia sẻ định nghĩa thuận tiện, dễ chỉnh trong Editor, có ranh giới rõ với Scene, Prefab, MonoBehaviour và hệ thống lưu game.
