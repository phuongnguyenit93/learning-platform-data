# Sử dụng collection, generic và quy ước tổ chức mã trong C# cho Unity

## 1. Mục tiêu và bối cảnh

Trong trò chơi Unity, một `MonoBehaviour` hiếm khi chỉ làm việc với một đối tượng. Hệ thống gameplay cần lưu danh sách kẻ địch, ánh xạ mã vật phẩm sang điểm thưởng, kiểm tra một GameObject đã được đăng ký hay chưa, hoặc xếp hàng yêu cầu sinh quái. **Collection** giúp lưu và truy xuất nhiều phần tử; **generic** giúp mô tả chính xác kiểu dữ liệu và tái sử dụng thuật toán; **quy ước tổ chức mã** giúp các scene, prefab và script C# được duy trì nhất quán khi dự án lớn dần.

Sau bài thuộc chương **C# cho Unity**, bạn có thể:

- Chọn collection phù hợp với thao tác thường dùng thay vì mặc định dùng `List<T>` cho mọi trường hợp.
- Viết và sử dụng phương thức, lớp generic có kiểu dữ liệu an toàn tại thời điểm biên dịch.
- Phân biệt dữ liệu collection có thể hiển thị trong Inspector với cấu trúc dùng riêng lúc chạy.
- Hạn chế cấp phát bộ nhớ và thao tác tìm kiếm không cần thiết trong vòng lặp gameplay.
- Tổ chức lớp, namespace, thư mục, tên và trách nhiệm của mã C# để dễ dùng với GameObject, prefab và scene.

Các đoạn mã sử dụng Unity với cú pháp C# thông dụng; mỗi lớp `MonoBehaviour` được đặt trong tệp `.cs` cùng tên. Những đoạn minh họa thao tác collection không có lớp bao ngoài là mã đặt **bên trong một phương thức** khi sử dụng thực tế. Những ví dụ dùng `GameObject`, `Component` và `Transform` phải chạy trong môi trường Unity Editor hoặc bản build Unity.

## 2. Chọn collection dựa trên cách sử dụng

`System.Collections.Generic` cung cấp các collection định kiểu. Với Unity, bạn thường dùng:

| Kiểu | Đặc điểm | Ví dụ trong game | Lưu ý |
| --- | --- | --- | --- |
| `T[]` | Mảng có độ dài cố định, truy cập theo chỉ số | Các ô trang bị cố định, bộ điểm spawn được định trước | Không tự tăng kích thước; truy cập phần tử `O(1)` |
| `List<T>` | Danh sách có thứ tự, có thể thêm/bớt phần tử | Danh sách waypoint, các prefab chọn trong Inspector | Truy cập theo chỉ số nhanh; tìm kiếm hoặc xóa phần tử ở giữa thường `O(n)` |
| `Dictionary<TKey, TValue>` | Tra cứu giá trị từ khóa duy nhất | Mã vật phẩm → điểm; ID người chơi → dữ liệu | Tra cứu trung bình `O(1)`; không nên phụ thuộc vào thứ tự duyệt |
| `HashSet<T>` | Tập phần tử không trùng lặp theo bộ so sánh | Những đối tượng trong vùng tương tác, ID đã xử lý | Kiểm tra có/không trung bình `O(1)`; không có thứ tự duyệt đảm bảo |
| `Queue<T>` | Hàng đợi vào trước, ra trước (FIFO) | Lệnh sinh kẻ địch theo thứ tự, sự kiện chờ xử lý | `Enqueue`, `Dequeue`, `Peek`; kiểm tra `Count` trước khi lấy |
| `Stack<T>` | Ngăn xếp vào sau, ra trước (LIFO) | Các màn hình UI quay lại, trạng thái Undo tùy biến | `Push`, `Pop`, `Peek`; kiểm tra `Count` trước khi lấy |

`O(1)` và `O(n)` ở đây mô tả độ phức tạp theo số phần tử `n`, không phải cam kết về số mili giây. Với `Dictionary` và `HashSet`, hiệu năng trung bình còn phụ thuộc hàm băm, bộ so sánh và phân bố khóa.

### 2.1. Mảng và List: quản lý một chuỗi có thứ tự

```csharp
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Gameplay
{
    public sealed class CheckpointRoute : MonoBehaviour
    {
        [SerializeField]
        private List<Transform> _checkpoints = new List<Transform>();

        private int _nextIndex;

        public Transform TakeNext()
        {
            if (_nextIndex >= _checkpoints.Count)
            {
                return null;
            }

            return _checkpoints[_nextIndex++];
        }

        public void RestartRoute()
        {
            _nextIndex = 0;
        }
    }
}
```

Gắn `CheckpointRoute` vào một GameObject, rồi kéo các Transform của checkpoint vào danh sách `_checkpoints` trong Inspector. `TakeNext()` trả checkpoint kế tiếp hoặc `null` khi đã hết danh sách. Ví dụ chủ động trả về tham chiếu để hệ thống di chuyển khác sử dụng; bản thân nó chưa điều khiển nhân vật.

Với danh sách thay đổi trong khi chơi, bạn có thể gọi `Add`, `Remove`, `RemoveAt`, `Clear`. Nếu số waypoint luôn cố định, mảng `Transform[]` cũng phù hợp. `List<T>.Clear()` đưa `Count` về 0 nhưng thường giữ lại vùng nhớ nội bộ để tái sử dụng; đừng hiểu `Clear` là giải phóng ngay toàn bộ dung lượng.

### 2.2. Dictionary: tra cứu theo khóa

Trong hệ thống thưởng, mã `"coin"` trỏ đến 10 điểm và `"gem"` trỏ đến 50 điểm:

```csharp
using System;
using System.Collections.Generic;

Dictionary<string, int> pointsById =
    new Dictionary<string, int>(StringComparer.Ordinal);

pointsById.Add("coin", 10);
pointsById.Add("gem", 50);

if (pointsById.TryGetValue("gem", out int points))
{
    // points == 50
}
```

`StringComparer.Ordinal` khiến so sánh ID phân biệt chữ hoa/chữ thường theo ký tự, phù hợp khi ID được định nghĩa chính xác. `pointsById["missing"]` ném `KeyNotFoundException` nếu khóa không tồn tại, nên dùng `TryGetValue` khi việc thiếu khóa là tình huống bình thường. `Add` cũng ném lỗi nếu thêm khóa đã có; có thể dùng `ContainsKey` để kiểm tra hoặc gán bằng chỉ số khi chủ ý cập nhật giá trị.

Chọn khóa ổn định: số ID hoặc chuỗi ID không thay đổi là lựa chọn dễ kiểm soát. Nếu tự viết kiểu khóa phức tạp, cần hiểu cách `Equals` và `GetHashCode` quyết định hai khóa có bằng nhau không; không thay đổi các trường tham gia phép băm khi khóa đã nằm trong dictionary.

### 2.3. HashSet, Queue và Stack: quản lý trạng thái đặc thù

```csharp
using System.Collections.Generic;

HashSet<int> openedDoors = new HashSet<int>();
openedDoors.Add(101);
openedDoors.Add(101);          // Không thêm phần tử trùng
bool isOpen = openedDoors.Contains(101); // true

Queue<string> spawnRequests = new Queue<string>();
spawnRequests.Enqueue("Slime");
spawnRequests.Enqueue("Bat");
string nextEnemy = spawnRequests.Dequeue(); // "Slime"

Stack<string> uiHistory = new Stack<string>();
uiHistory.Push("MainMenu");
uiHistory.Push("Settings");
string currentScreen = uiHistory.Pop(); // "Settings"
```

Trong code thực tế, `Dequeue` và `Pop` cần kiểm tra `Count > 0` trước khi gọi, nếu không collection có thể ném `InvalidOperationException` vì rỗng. `HashSet<T>` phù hợp khi không cần vị trí phần tử; nếu gameplay phụ thuộc thứ tự, hãy dùng thêm danh sách có thứ tự hoặc một cấu trúc khác đáp ứng yêu cầu.

## 3. Generic: tái sử dụng mã mà vẫn kiểm tra kiểu

### 3.1. Vì sao cần `T`?

`List<Transform>` và `List<int>` đều dùng cùng cấu trúc danh sách nhưng chỉ chứa phần tử đúng kiểu khai báo. Compiler phát hiện lỗi khi bạn đưa `int` vào `List<Transform>`, tránh việc ép kiểu từ `object` ở nhiều nơi. Với **generic**, ta có thể viết phương thức dùng được cho nhiều kiểu dữ liệu:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Common
{
    public static class CollectionUtility
    {
        public static T PickRandom<T>(IReadOnlyList<T> items)
        {
            if (items == null)
            {
                throw new ArgumentNullException(nameof(items));
            }

            if (items.Count == 0)
            {
                throw new ArgumentException("Danh sách rỗng.", nameof(items));
            }

            int index = UnityEngine.Random.Range(0, items.Count);
            return items[index];
        }
    }
}
```

`T` là tham số kiểu. Khi gọi `CollectionUtility.PickRandom(prefabs)` với `List<GameObject>`, `T` được suy ra là `GameObject`; nếu gọi bằng `List<int>`, kết quả là `int`. `IReadOnlyList<T>` biểu thị rằng hàm chỉ cần khả năng đọc phần tử theo chỉ số và số lượng, thay vì quyền sửa nội dung danh sách. Với dạng `Random.Range(int minInclusive, int maxExclusive)`, chỉ số trả về nằm từ 0 đến `Count - 1`.

Phương thức kiểm tra đầu vào rỗng trước khi lấy ngẫu nhiên. Nếu dùng trong gameplay thường xuyên, hãy đảm bảo danh sách hợp lệ từ giai đoạn khởi tạo để không biến exception thành cách điều khiển luồng thông thường.

### 3.2. Ràng buộc kiểu bằng `where`

Generic có thể giới hạn kiểu bằng constraint. Ví dụ tiện ích lấy component có sẵn hoặc thêm một component mới:

```csharp
using System;
using UnityEngine;

namespace MiniRunner.Common
{
    public static class ComponentUtility
    {
        public static T GetOrAdd<T>(GameObject owner) where T : Component
        {
            if (owner == null)
            {
                throw new ArgumentNullException(nameof(owner));
            }

            T component = owner.GetComponent<T>();
            return component != null
                ? component
                : owner.AddComponent<T>();
        }
    }
}
```

Gọi `Rigidbody body = ComponentUtility.GetOrAdd<Rigidbody>(gameObject);` từ một `MonoBehaviour` và nhập namespace `MiniRunner.Common` ở đầu tệp. `where T : Component` yêu cầu `T` là component của Unity; ví dụ này chỉ nên dùng với **kiểu component cụ thể có thể thêm vào GameObject**. Một interface không thỏa ràng buộc sẽ bị compiler từ chối; một lớp component abstract hoặc kiểu không thể thêm có thể gây lỗi khi chạy. Unity cũng có sẵn các API generic như `GetComponent<T>()`, `TryGetComponent<T>()` và `AddComponent<T>()`.

Ngoài `where T : Component`, C# còn có các ràng buộc như `where T : class`, `where T : struct`, `where T : new()` và ràng buộc interface. Chỉ thêm constraint khi thuật toán thực sự cần thao tác do constraint đảm bảo.

### 3.3. Generic class và MonoBehaviour trong Unity

Có thể tạo một generic class C# thuần, chẳng hạn `Cache<TKey, TValue>`, để lưu logic không phụ thuộc scene. Tuy nhiên, một lớp `MonoBehaviour` generic **mở** như `InventoryView<T>` không phải script component thông thường có thể kéo trực tiếp lên GameObject trong Inspector. Khi muốn gắn script vào GameObject, hãy dùng lớp component cụ thể và đưa thuật toán generic vào lớp hỗ trợ độc lập hoặc lớp cơ sở phù hợp.

Không dùng `new` để khởi tạo `MonoBehaviour`; hãy thêm nó lên GameObject bằng `AddComponent<T>()` hoặc tạo prefab/GameObject chứa sẵn component. Tương tự, không viết code truy cập hoặc thay đổi `Transform` và các API GameObject của Unity từ luồng xử lý nền tùy ý.

## 4. Collection và quy tắc serialization của Unity

**Dữ liệu runtime** và **dữ liệu Inspector** có nhu cầu khác nhau. Unity serialization tích hợp hỗ trợ nhiều kiểu field như giá trị nguyên thủy, `UnityEngine.Object` reference, mảng và `List<T>` chứa kiểu được Unity hỗ trợ, cùng các class/struct tùy chỉnh được đánh dấu `[Serializable]`. Field không phải `public` có thể hiển thị với `[SerializeField]` nếu thỏa các quy tắc serialization. Cách Unity lưu dữ liệu này không hoàn toàn trùng với mọi khả năng của C# serializer thông thường.

Ví dụ thực tế: người thiết kế điền danh sách phần thưởng trong Inspector, còn khi chơi cần tra cứu điểm nhanh bằng dictionary. Hãy **lưu danh sách có thể serialize** và **xây dictionary runtime**:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Gameplay
{
    public sealed class CollectibleCatalog : MonoBehaviour
    {
        [Serializable]
        private struct RewardEntry
        {
            [SerializeField] private string _id;
            [SerializeField] private int _points;

            public string Id => _id;
            public int Points => _points;
        }

        [SerializeField]
        private List<RewardEntry> _entries = new List<RewardEntry>();

        private readonly Dictionary<string, int> _pointsById =
            new Dictionary<string, int>(StringComparer.Ordinal);

        private void Awake()
        {
            _pointsById.Clear();

            foreach (RewardEntry entry in _entries)
            {
                if (string.IsNullOrWhiteSpace(entry.Id))
                {
                    Debug.LogWarning("Mã vật phẩm rỗng.", this);
                    continue;
                }

                if (_pointsById.ContainsKey(entry.Id))
                {
                    Debug.LogWarning($"Trùng mã vật phẩm: {entry.Id}", this);
                    continue;
                }

                _pointsById.Add(entry.Id, entry.Points);
            }
        }

        public bool TryGetPoints(string itemId, out int points)
        {
            if (string.IsNullOrWhiteSpace(itemId))
            {
                points = 0;
                return false;
            }

            return _pointsById.TryGetValue(itemId, out points);
        }
    }
}
```

**Cách thử trong Unity:** Tạo GameObject `GameRules`, thêm component `CollectibleCatalog`, tạo hai dòng trong `_entries`: `coin` → `10` và `gem` → `50`. Khi Play Mode bắt đầu, `Awake()` tạo bảng tra cứu runtime. Script nhận vật phẩm có thể gọi `TryGetPoints("coin", out int points)` để nhận `true` và `points == 10`. Nếu nhập hai dòng có cùng ID, mẫu trên giữ dòng đầu và ghi cảnh báo ở Console.

Những điểm cần nhớ:

- `Dictionary<TKey, TValue>` và `HashSet<T>` không được Unity Inspector serialization mặc định hỗ trợ như `List<T>`. Chỉ gắn `[SerializeField]` trước dictionary không làm nó xuất hiện với dữ liệu có thể chỉnh sửa trực tiếp trong Inspector mặc định.
- `RewardEntry` được đánh dấu `[Serializable]` để Unity lưu các field `_id`, `_points` trong danh sách. Với những kiểu tùy chỉnh không được hỗ trợ, cần giải pháp serialization hoặc wrapper phù hợp.
- Những cấu trúc lồng như `List<List<int>>` không được hỗ trợ trực tiếp bởi serialization field thông thường của Unity; có thể tạo lớp bao `[Serializable]` chứa danh sách bên trong khi cần.
- `Awake()` trong ví dụ lập bảng tra cứu một lần. Nếu chỉnh `_entries` bằng script trong khi chạy, phải có cơ chế cập nhật lại `_pointsById`; không giả định dictionary tự đồng bộ.
- `SerializeReference` giải quyết một số trường hợp managed reference đa hình, nhưng không tự động biến mọi generic collection hay dictionary thành field Inspector hỗ trợ đầy đủ.

## 5. Quản lý collection trong vòng đời MonoBehaviour

### 5.1. Khởi tạo đúng thời điểm, giữ tham chiếu nhất quán

Đối với dữ liệu cấu hình để designer chỉnh trong scene/prefab, dùng `[SerializeField]` và kiểm tra hợp lệ khi `Awake`/`Start`. Đối với cache runtime, có thể khai báo `readonly` và khởi tạo ngay tại field, sau đó đổ dữ liệu khi Unity gọi `Awake()` hoặc hệ thống cần thiết.

Ví dụ: `CollectibleCatalog` nhận dữ liệu Inspector, tạo dictionary trong `Awake()` và cung cấp phương thức truy vấn `TryGetPoints`. Một component khác phụ thuộc catalog nên lấy tham chiếu trực tiếp từ Inspector (hoặc được code khác cung cấp) và sử dụng sau khi catalog đã khởi tạo. Nếu hai component phụ thuộc thứ tự khởi tạo, hãy thiết kế luồng khởi tạo rõ ràng; không tùy tiện giả định `Awake()` giữa các GameObject khác nhau sẽ chạy theo một thứ tự cố định.

### 5.2. Xóa phần tử trong khi duyệt

Không thay đổi cấu trúc của `List<T>` bên trong `foreach` đang duyệt chính danh sách đó; thao tác này thường gây `InvalidOperationException` khi vòng lặp tiếp tục. Nếu cần xóa phần tử theo điều kiện, có thể duyệt từ cuối lên đầu:

```csharp
for (int i = enemies.Count - 1; i >= 0; i--)
{
    if (enemies[i] == null)
    {
        enemies.RemoveAt(i);
    }
}
```

Trong ví dụ trên, `enemies` được giả định là một `List<GameObject>` hoặc `List<Transform>` có sẵn. Unity có cơ chế so sánh với `null` đặc biệt cho `UnityEngine.Object`: đối tượng đã bị `Destroy` có thể trông như `null` dù reference C# vẫn tồn tại. Cần lọc các tham chiếu đã hủy khi dùng chúng trong danh sách hoặc bộ nhớ đệm runtime.

### 5.3. Hiệu năng và cấp phát bộ nhớ

Vòng `Update()` thường chạy mỗi frame, nên các thao tác lặp lại có thể tích lũy chi phí CPU và **Garbage Collection (GC)**:

| Thói quen dễ gây chi phí | Cách cân nhắc cải thiện |
| --- | --- |
| Tạo `new List<T>()` mỗi frame chỉ để chứa kết quả tạm | Tái sử dụng collection và gọi `Clear()` khi phù hợp; theo dõi vòng đời các reference |
| Tìm phần tử bằng `List.Contains` nhiều lần trên tập lớn | Dùng `HashSet<T>` cho tra cứu có/không, hoặc `Dictionary` khi cần lấy dữ liệu từ khóa |
| Duyệt toàn bộ danh sách để tra cứu một ID mỗi frame | Chuẩn bị dictionary một lần và dùng `TryGetValue` |
| Gọi chuỗi thao tác LINQ (`Where`, `ToList`, `OrderBy`) mỗi frame mà không đo | Ưu tiên vòng lặp rõ ràng ở đoạn code nóng, cache kết quả khi hợp lệ, rồi đo bằng Profiler |
| `GetComponent` hoặc tìm đối tượng nhiều lần không cần thiết | Cache component/reference tại thời điểm khởi tạo phù hợp |

Không kết luận `foreach` luôn cấp phát hoặc `List<T>` luôn chậm: chi phí còn phụ thuộc kiểu collection, phiên bản runtime, boxing và cách sử dụng. Trước khi tối ưu, mở **Unity Profiler**, xem CPU Usage và GC Alloc trên thiết bị/điều kiện đại diện. Tránh tạo cache thiếu cơ chế đồng bộ khiến gameplay sai chỉ để tiết kiệm vài thao tác nhỏ.

## 6. Quy ước tổ chức mã C# trong dự án Unity

### 6.1. Thư mục, tệp và namespace

Với một game quy mô nhỏ, có thể nhóm mã theo tính năng:

```text
Assets/
└── _Game/
    ├── Scenes/
    ├── Prefabs/
    └── Scripts/
        ├── Gameplay/
        │   ├── Collectibles/
        │   │   └── CollectibleCatalog.cs
        │   └── Navigation/
        │       └── CheckpointRoute.cs
        ├── UI/
        │   └── ScoreView.cs
        ├── Common/
        │   ├── CollectionUtility.cs
        │   └── ComponentUtility.cs
        └── Editor/
            └── LevelToolsWindow.cs
```

Tên file của một `MonoBehaviour` nên trùng chính xác với tên lớp component để Unity nhận diện và quản lý thuận tiện: `CollectibleCatalog.cs` chứa `CollectibleCatalog`. Mỗi lớp có trách nhiệm rõ ràng. Mã editor-only nên được tách vào thư mục `Editor` hoặc assembly dành cho Editor, tránh phụ thuộc runtime vào API `UnityEditor`.

Namespace ngăn trùng tên giữa tính năng và package:

```csharp
namespace MiniRunner.Gameplay
{
    public sealed class ScoreCounter
    {
        public int Value { get; private set; }

        public void Add(int amount)
        {
            if (amount > 0)
            {
                Value += amount;
            }
        }
    }
}
```

`ScoreCounter` là lớp C# thuần, không cần GameObject để tồn tại. Khi cần dùng từ component khác, thêm `using MiniRunner.Gameplay;`. Đặt tên namespace dựa trên dự án và tính năng, không phụ thuộc tuyệt đối vào đường dẫn vật lý, nhưng nên duy trì ánh xạ dễ hiểu giữa hai phần.

### 6.2. Quy tắc đặt tên và mức truy cập

| Thành phần | Quy ước đề xuất | Ví dụ |
| --- | --- | --- |
| Lớp, struct, enum, property, method | `PascalCase` | `EnemySpawner`, `CurrentHealth`, `SpawnWave()` |
| Tham số, biến cục bộ | `camelCase` | `spawnPoint`, `damage` |
| Field private | `_camelCase` | `_moveSpeed`, `_activeEnemies` |
| Hằng số | `PascalCase` (theo quy ước nhóm) | `MaxWaveCount` |
| Interface | Tiền tố `I` | `IDamageable` |
| Namespace | Nhóm theo miền chức năng | `MiniRunner.Gameplay`, `MiniRunner.UI` |

Unity thường dùng field `[SerializeField] private` để Inspector chỉnh được giá trị trong khi code bên ngoài không thể gán trực tiếp:

```csharp
using UnityEngine;

public sealed class PlayerMovementSettings : MonoBehaviour
{
    [SerializeField, Min(0f)] private float _moveSpeed = 5f;

    public float MoveSpeed => _moveSpeed;
}
```

Tránh dùng `public` chỉ để field hiện trong Inspector vì vô tình mở quyền sửa từ mọi script. Property như `public float MoveSpeed => _moveSpeed;` cung cấp quyền đọc nhưng không trao quyền gán. Trong serialization mặc định, Unity chủ yếu lưu **field**, không tự lưu mọi C# property thông thường.

### 6.3. Giảm phụ thuộc giữa hệ thống

Để code dễ mở rộng và test:

1. Để `MonoBehaviour` quản lý tương tác với scene, prefab, Inspector và vòng đời Unity; tách phép tính hoặc quy tắc thuần C# ra lớp không phụ thuộc `GameObject` khi hợp lý.
2. Thiết kế API nhỏ theo nhu cầu: ví dụ `TryGetPoints` chỉ cho phép tra cứu, thay vì trả dictionary có thể bị mọi nơi sửa trực tiếp.
3. Truyền dependency bằng field Inspector, constructor của lớp C# thuần hoặc phương thức khởi tạo có chủ đích; tránh để script tự tìm toàn bộ scene mỗi frame.
4. Nếu dự án phát triển lớn, cân nhắc **Assembly Definition** (`.asmdef`) để nhóm mã thành assembly có phụ thuộc rõ ràng. Tránh tạo tham chiếu vòng giữa các assembly; chỉ chia tách khi nhu cầu tổ chức và thời gian biên dịch biện minh cho nó.
5. Mỗi script nên thể hiện trách nhiệm trong tên gọi: `EnemySpawner` điều phối sinh quái, `ScoreCounter` quản lý điểm, `ScoreView` hiển thị điểm; không gom cả ba chức năng vào một `GameManager` ngày càng dài.

## 7. Thực hành: bảng phần thưởng và nhóm vật thể tương tác

**Tình huống:** Game `MiniRunner` có ba loại vật phẩm `coin`, `gem`, `key`. Designer cần chỉnh điểm trong Inspector, còn code gameplay cần tra cứu nhanh theo ID và không cộng điểm hai lần cho cùng một ID đối tượng đã thu thập trong một lượt chơi.

**Yêu cầu thực hiện:**

1. Tạo `CollectibleCatalog.cs` theo ví dụ ở mục 4, gắn lên GameObject `GameRules` và nhập `coin = 10`, `gem = 50`, `key = 0` trong Inspector.
2. Tạo một `HashSet<int>` runtime để ghi những **ID số nguyên duy nhất** của vật phẩm đã nhặt; chọn ID sao cho không đổi trong suốt lượt chơi. Dùng kết quả `Add(id)` (trả `true` khi phần tử mới) để quyết định có xử lý lượt nhặt hay bỏ qua.
3. Với vật phẩm chưa nhặt, gọi `TryGetPoints(itemId, out int points)` trên catalog. Nếu có ID trong danh mục, tăng điểm tổng; nếu không có, ghi cảnh báo hoặc xử lý nhãn thiếu theo yêu cầu gameplay.
4. Viết lớp C# thuần `ScoreCounter` giữ tổng điểm và nhận số điểm hợp lệ; UI chỉ đọc số điểm để cập nhật giao diện.
5. Chạy Play Mode, nhặt hai vật phẩm khác nhau và thử nhặt lại một vật phẩm có ID số nguyên đã ghi nhận. Quan sát Console và giá trị tổng điểm.

**Tự đối chiếu:** Giả sử nhặt vật phẩm có ID đối tượng `1001` với mã `coin`, sau đó ID `1002` với mã `gem`, rồi thử lại ID `1001`: tổng điểm mong đợi là **60** vì ID `1001` chỉ được xử lý lần đầu. Mã `key` trả `0` điểm nhưng vẫn được coi là khóa hợp lệ của catalog. Phân biệt **ID loại vật phẩm** (`coin`, `gem`) dùng để tìm điểm với **ID đối tượng cụ thể** (`1001`, `1002`) dùng để chống nhặt trùng; hai loại ID phục vụ mục đích khác nhau.

**Câu hỏi tự kiểm tra:**

- Vì sao dùng `Dictionary<string, int>` để tra cứu điểm, còn `HashSet<int>` để lưu ID đã nhặt?
- Vì sao không lưu trực tiếp dictionary trong Inspector bằng `[SerializeField]`?
- Khi người thiết kế đổi điểm `gem` trong Inspector lúc không chạy game, logic nào cập nhật bảng tra cứu khi vào Play Mode?
- Nếu mỗi giây sinh ra hàng nghìn vật phẩm mới, cần đo thành phần nào trong Profiler trước khi quyết định tối ưu?

## 8. Các lỗi hay gặp

| Vấn đề | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- |
| `ArgumentOutOfRangeException` khi truy cập List | Chỉ số âm hoặc lớn hơn/equal `Count` | Kiểm tra điều kiện trước khi truy cập; phân biệt `Count` và chỉ số cuối `Count - 1` |
| `KeyNotFoundException` | Dùng `dictionary[key]` khi key chưa có | Dùng `TryGetValue` hoặc kiểm tra trước khi lấy |
| `InvalidOperationException` khi duyệt | Xóa/thêm vào cùng collection trong `foreach` hoặc lấy phần tử Queue/Stack rỗng | Duyệt List ngược khi xóa; kiểm tra `Count` trước `Dequeue`/`Pop` |
| Danh sách hiện trong Inspector nhưng Dictionary không hiện | Cơ chế serialization của Unity hỗ trợ khác nhau giữa các kiểu | Lưu cấu hình dưới dạng `List` serializable rồi dựng Dictionary ở runtime |
| Script component không kéo vào GameObject được | Sai tên file/lớp, lỗi biên dịch, lớp không phải component attach được hoặc là generic mở | Kiểm tra Console, tên file/lớp, `MonoBehaviour`, kiểu cụ thể và namespace |
| Tăng GC Alloc khi Play Mode | Tạo collection hoặc kết quả LINQ lặp lại trong `Update` | Dùng Profiler xác định nguồn cấp phát, cân nhắc tái sử dụng bộ nhớ |
| Prefab/scene mất reference sau khi tổ chức lại mã | Đổi tên/lớp, mất `.meta`, di chuyển tệp sai hoặc lỗi compile | Di chuyển bằng Unity Editor và giữ `.meta`, kiểm tra Console và tham chiếu prefab |

## 9. Ghi nhớ

Collection giải quyết **cách lưu và tìm dữ liệu**: `List` cho dãy có thứ tự, `Dictionary` cho ánh xạ, `HashSet` cho tập không trùng, `Queue` cho FIFO và `Stack` cho LIFO. Generic giúp dùng những cấu trúc đó với kiểu rõ ràng; các constraint bảo vệ những thao tác chỉ hợp lệ với một nhóm kiểu. Trong Unity, cần thiết kế thêm ranh giới giữa **cấu hình serialize trong Inspector** và **cấu trúc tối ưu cho runtime**, đồng thời tổ chức script theo trách nhiệm để scene, prefab và hệ thống gameplay dễ duy trì.

### Gợi ý tra cứu tiếp

- Microsoft Learn: **Collections and Data Structures**, **Generics** và **Generic type constraints** trong tài liệu C#/.NET.
- Unity Manual: **Script serialization**, **MonoBehaviour**, **Assembly definitions** và **Unity Profiler**.
- Unity Scripting API: `GetComponent<T>()`, `Random.Range`, `SerializeField`, `GameObject.AddComponent<T>()`.
