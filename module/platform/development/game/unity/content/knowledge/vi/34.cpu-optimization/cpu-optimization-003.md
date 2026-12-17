# Giảm cấp phát tạm, boxing và thao tác collection không cần thiết

Trong một game Unity, vài dòng C# chạy mỗi `Update` có thể tạo mảng tạm, chuỗi mới, closure hoặc đối tượng LINQ. Một lần cấp phát nhỏ chưa chắc đáng quan tâm; nhưng khi 100 NPC thực hiện cùng thao tác hàng chục lần mỗi giây, lượng rác managed tăng nhanh, dẫn đến nhiều việc cho **garbage collector (GC)** và đôi lúc xuất hiện khung hình chậm. Ngược lại, cố loại bỏ mọi allocation có thể làm code khó hiểu mà không cải thiện FPS nếu giới hạn thực sự nằm ở physics hoặc GPU.

Bài thuộc chương **Tối ưu CPU** của module `GAME_UNITY`. Mục tiêu là nhận diện và giảm **cấp phát tạm**, **boxing** và **thao tác collection không cần thiết** trong các hệ thống scene, `GameObject`, prefab, C#/`MonoBehaviour`, AI, va chạm và UI; sau đó kiểm chứng bằng **Unity Profiler trên Player build**. Trọng tâm là thay đổi có cơ sở đo đạc, không phải quy tắc máy móc “không bao giờ dùng `new`”.

## 1. Phân biệt GC Alloc, CPU time và bộ nhớ native

**Managed allocation** xảy ra khi chương trình cấp một đối tượng trên heap do runtime C# quản lý: `new List<T>()`, `new string`, `ToArray()`, một số closure và box value type. GC theo dõi các object này và thu gom khi không còn được tham chiếu.

**Native allocation** có thể do Unity engine, renderer, audio hoặc physics thực hiện; không phải mọi chi phí của `Instantiate`, texture, `Mesh` hay `RenderTexture` đều hiện trong cột **GC Alloc**. Một đoạn có 0 B GC Alloc vẫn có thể làm CPU chậm hoặc tăng native/graphics memory.

| Chỉ số | Trả lời câu hỏi | Không được suy ra |
| --- | --- | --- |
| `GC Alloc` | Đoạn code hoặc frame tạo bao nhiêu managed memory theo khả năng ghi nhận của profiler? | 0 B nghĩa là CPU nhanh hoặc không dùng bộ nhớ native |
| CPU **Self/Total Time** | Code tốn bao nhiêu thời gian CPU, gồm hàm con hay không? | Thời gian CPU bằng thời gian GPU |
| `GC.Collect` và spike | Có giai đoạn thu gom rác làm tăng thời gian frame không? | Một lần GC đồng nghĩa toàn bộ allocation trong đúng frame ấy là nguyên nhân |
| Memory Used/Reserved | Bộ nhớ đang dùng so với vùng allocator đang giữ | Reserved lớn hơn Used là memory leak |
| Frame time p50/p95 | Trò chơi có đáp ứng mục tiêu ổn định không, kể cả các frame chậm? | FPS trung bình cao bảo đảm mọi frame đều mượt |

Ở 60 FPS, thời gian một frame khoảng **16,67 ms**. Nếu một hệ thống tạo **2,4 KiB rác mỗi frame**, riêng tốc độ cấp phát đó tương đương:

```text
2,4 KiB/frame × 60 frame/s = 144 KiB/s
144 KiB/s × 60 s = 8.640 KiB/phút ≈ 8,44 MiB/phút
```

Con số này là **lượng cấp phát cộng dồn**, không phải lượng RAM sẽ tăng đúng 8,44 MiB sau một phút: GC có thể đã thu hồi các object. Tác hại cần đo là chi phí tạo đối tượng, áp lực GC và **độ trễ khung hình**; mức ảnh hưởng thực tế khác theo phiên bản Unity, backend, thiết bị và tần suất thao tác.

### 1.1. Ưu tiên theo tần suất × chi phí

Đặt câu hỏi: một đoạn chạy **bao nhiêu lần mỗi frame/giây**, có cấp phát bao nhiêu byte và chiếm bao nhiêu CPU time? Ba ví dụ:

- `new List<int>()` một lần khi mở màn hình Settings có thể hoàn toàn chấp nhận được.
- `ToList()` trong `Update` của 200 enemy có thể đáng đo và thay thế.
- Khởi tạo một buffer dùng lại trong `Awake` có thể là **cấp phát có chủ đích** để tránh cấp phát lặp trong combat.

Đừng đánh đổi độ đúng gameplay, độ an toàn thread hoặc cấu trúc dễ bảo trì chỉ để bảng Profiler hiện `0 B` cho một hàm vốn không phải nút thắt.

## 2. Tạo baseline bằng Unity Profiler

Quy trình đo lặp lại:

1. Chọn **scene và thiết bị đích**: ví dụ Android có 80 enemy di chuyển trong `Forest`, cùng camera và Quality Settings.
2. Mở **Window → Analysis → Profiler**, chọn **CPU Usage** và **Memory** khi cần. Ghi lại Unity version, backend, độ phân giải, target FPS và cấu hình VSync.
3. Thu nhanh trong Editor để tìm vấn đề; sau đó chạy **Development Build trên thiết bị đích** và kết nối Profiler theo phiên bản. Tránh so trực tiếp số tuyệt đối Editor với Player vì overhead khác nhau.
4. Sau warm-up, ghi một khoảng hoạt động đại diện, ví dụ 20–30 giây chiến đấu. Xem **CPU Usage → Timeline/Hierarchy**, tìm marker ứng dụng và cột `GC Alloc`; theo dõi p50/p95 frame time và các spike.
5. Khi chưa xác định được nguồn allocation, dùng **Allocation Call Stacks** hoặc **Deep Profile** trong phạm vi nhỏ nếu bản Unity hỗ trợ, rồi tắt chúng ở phép benchmark thông thường vì overhead có thể làm sai lệch kết quả.
6. Sửa một nguyên nhân, **chạy lại cùng kịch bản** và ghi cả CPU time lẫn GC Alloc. Kiểm tra AI/collision/UI vẫn đúng hành vi.

Ví dụ log kết quả cần có:

| Mẫu | Trước thay đổi | Sau thay đổi |
| --- | ---: | ---: |
| p95 frame time | 24 ms | 17 ms |
| Marker `AI.SearchTargets` trong frame đại diện | 5,8 ms | 1,4 ms |
| GC Alloc của hệ thống quét mục tiêu/lượt | 1,5 KiB | 0 B trong phép đo |
| Số lượt quét/giây | 240 | 240 |
| Số target bị bỏ sót | Chưa kiểm tra | Phải bằng 0 theo bộ test hành vi |

Đây là **số liệu minh họa**, không phải benchmark của một thiết bị cụ thể. Dù p95 đã giảm, **17 ms vẫn vượt mục tiêu 16,67 ms** ở 60 FPS; cần tiếp tục phân tích phần frame chậm còn lại. Nếu giảm GC Alloc nhưng CPU time không thay đổi đáng kể, không nên tuyên bố tối ưu FPS thành công.

**Lưu ý:** khi tắt domain reload hoặc chạy lại Play Mode, cache/static collections có thể tồn tại ngoài dự kiến. Hãy reset state đúng vòng đời để các phép đo có điều kiện bắt đầu tương đương.

## 3. Loại bỏ collection tạm trong đường chạy nóng

### 3.1. Một ví dụ tạo nhiều object mỗi lần quét

Giả sử AI cần tìm enemy gần nhất trong một mảng target. Mã sau ngắn nhưng tạo công việc và cấp phát không cần thiết nếu gọi liên tục:

```csharp
using System.Linq;
using UnityEngine;

public static class ExpensiveSearch
{
    public static Transform Closest(
        Transform origin, Transform[] candidates, float radius)
    {
        // Minh họa anti-pattern, không dùng trong hot path.
        return candidates
            .Where(t => t != null &&
                (t.position - origin.position).sqrMagnitude
                    <= radius * radius)
            .OrderBy(t =>
                (t.position - origin.position).sqrMagnitude)
            .FirstOrDefault();
    }
}
```

Đoạn trên có nhiều vấn đề:

- `Where` và `OrderBy` tạo chuỗi iterator/enumerable; việc sắp xếp còn tốn CPU và bộ nhớ nội bộ.
- Các lambda tham chiếu `origin`/`radius` từ tham số ngoài biểu thức có thể cần **closure**; biểu hiện allocation phụ thuộc compiler, runtime và cách dùng cụ thể.
- Để tìm **một** target gần nhất không cần sắp xếp toàn bộ tập hợp.
- `origin.position` và `radius * radius` bị đọc/tính lặp; `GetComponent`, `Transform` và các property khác cũng có thể tốn thời gian dù không nhất thiết cấp phát.
- Nếu `candidates` là null hoặc có `Transform` đã `Destroy`, code cần contract và kiểm tra thích hợp.

`OrderBy` không phải “sai” ở mọi nơi: sắp xếp danh sách một lần để dựng menu loadout có thể hợp lý. Vấn đề là **dùng công việc mạnh hơn nhu cầu** ngay trong loop tần suất cao.

### 3.2. Quét một lần bằng vòng for

```csharp
using UnityEngine;
using Unity.Profiling;

public sealed class EnemyTargetSelector : MonoBehaviour
{
    private static readonly ProfilerMarker SearchMarker =
        new ProfilerMarker("AI.SearchTargets");

    [SerializeField] private Transform[] candidates;
    [SerializeField, Min(0f)] private float searchRadius = 8f;
    [SerializeField, Min(0.01f)] private float scanInterval = 0.2f;

    private float nextScanTime;
    public Transform CurrentTarget { get; private set; }

    private void Update()
    {
        if (Time.time < nextScanTime)
            return;

        nextScanTime = Time.time + scanInterval;
        CurrentTarget = FindClosest();
    }

    private Transform FindClosest()
    {
        using (SearchMarker.Auto())
        {
            if (candidates == null)
                return null;

            Vector3 origin = transform.position;
            float bestDistanceSq = searchRadius * searchRadius;
            Transform closest = null;

            for (int i = 0; i < candidates.Length; i++)
            {
                Transform target = candidates[i];

                // Unity == null cũng nhận diện native object bị hủy.
                if (target == null)
                    continue;

                float distanceSq =
                    (target.position - origin).sqrMagnitude;

                if (distanceSq < bestDistanceSq)
                {
                    bestDistanceSq = distanceSq;
                    closest = target;
                }
            }

            return closest;
        }
    }
}
```

Đây là ví dụ gắn `Transform[]` trong Inspector và dùng `Unity.Profiling.ProfilerMarker` trên bản Unity hỗ trợ API này. **Vòng for không tạo list hoặc LINQ iterator mới trong mỗi lần quét**; `Vector3` và `float` là value type, việc khai báo biến cục bộ không đồng nghĩa boxing/heap allocation. Tuy nhiên, Profiler vẫn cần xác nhận chi phí của code và các callback xung quanh.

Hai thay đổi độc lập cần được đo tách biệt nếu muốn biết **nguyên nhân**:

1. Thay LINQ/sorting bằng vòng duyệt tìm min giúp giảm việc tạo enumerable và công việc sắp xếp, độ phức tạp tìm min từ kiểu sắp xếp `O(n log n)` về `O(n)`.
2. `scanInterval = 0.2f` giảm từ mỗi frame xuống khoảng **5 lượt/giây** trong điều kiện gameplay bình thường; đây là thay đổi **tần suất AI**, có thể tạo độ trễ nhận target mới. Cần kiểm tra gameplay (target mới đi vào vùng, target chết, player di chuyển nhanh).

`Time.time` dùng thời gian chịu `timeScale`; khi game pause, việc quét thường nên dừng. Nếu AI cần chạy cả lúc pause, phải chọn đồng hồ khác và có quy tắc gameplay rõ.

**Độ đúng:** nếu nhiều target có cùng khoảng cách, ví dụ trả target đầu tiên trong mảng. Nếu muốn tie-break theo ID hoặc ưu tiên enemy quan trọng, hãy thể hiện điều đó bằng điều kiện riêng, không dựa vào thứ tự không được bảo đảm của một API physics.

## 4. Tái sử dụng List, array và buffer một cách an toàn

**Một buffer dùng lại** thường hiệu quả khi số phần tử biến động nhưng một hệ thống gọi API nhiều lần. Chọn đúng cấu trúc:

| Nhu cầu | Lựa chọn | Điều cần nhớ |
| --- | --- | --- |
| Danh sách có thể tăng/giảm, cần duyệt tuần tự | `List<T>` được cache, `Clear()` rồi tái sử dụng | `Clear()` không thu nhỏ capacity; nếu tăng vượt capacity có thể cấp phát lại |
| Số phần tử tối đa cố định | Array được cấp một lần | Cần lưu **count hợp lệ**, bỏ qua ô còn sót từ lượt trước |
| Kiểm tra phần tử đã xuất hiện chưa | `HashSet<T>` | Chi phí hashing và bộ nhớ; chỉ nhanh hơn khi bài toán phù hợp |
| Tra cứu từ ID tới dữ liệu | `Dictionary<TKey,TValue>` | `TryGetValue` tránh lookup lặp; không tự tạo bộ nhớ ở mỗi truy vấn |
| Lấy phần tử theo thứ tự vào–ra | `Queue<T>` | Tránh `List.RemoveAt(0)` phải dời phần tử còn lại |
| Dữ liệu gắn với bộ xương/physics/memory native | Container/API Unity chuyên dụng nếu được hỗ trợ | Phải tuân thủ lifecycle và dispose; không thay bằng managed List một cách mù quáng |

### 4.1. GetComponents không cần tạo mảng mới mỗi lần

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class ColliderCache : MonoBehaviour
{
    private readonly List<Collider> colliders =
        new List<Collider>(16);

    public int RefreshColliders()
    {
        colliders.Clear();

        // Ghi kết quả vào List có thể tái sử dụng.
        GetComponents(colliders);

        return colliders.Count;
    }
}
```

So với `GetComponents<Collider>()` trả mảng kết quả, overload `GetComponents(List<T>)` có thể giúp **tái sử dụng bộ chứa**. Nếu số collider vượt `Capacity`, `List<T>` vẫn có thể phải mở rộng; hãy đo và chọn capacity theo nhu cầu thực tế, không đặt số cực lớn theo cảm tính.

`List<T>.Clear()` đặt `Count` về 0 và giải phóng các reference đang giữ trong phần tử thuộc danh sách theo semantics của .NET, nhưng **giữ lại backing array** để tái sử dụng. Dung lượng tối đa tăng vọt một lần có thể khiến backing array lớn ở lại lâu; cân nhắc tạo lại hoặc giới hạn cache tại điểm lifecycle rõ nếu cần.

**Không cache vô thời hạn một `List<Transform>` từ scene đã unload**. Danh sách có thể giữ wrapper Unity đã bị hủy; cần xóa/rebind khi đối tượng rời scene hoặc được trả về pool. Kiểm tra `target == null` trước khi dùng; không dùng `ReferenceEquals(target, null)` thay cho Unity-null check.

### 4.2. Truy vấn vật lý kiểu NonAlloc

Một số API vật lý Unity cho phép truyền vào buffer được cấp trước, ví dụ truy vấn 3D:

```csharp
using UnityEngine;

public sealed class NearbyHitQuery : MonoBehaviour
{
    [SerializeField, Min(0f)] private float radius = 5f;
    [SerializeField] private LayerMask targetLayers;

    private readonly Collider[] results = new Collider[32];

    public int Scan()
    {
        int count = Physics.OverlapSphereNonAlloc(
            transform.position,
            radius,
            results,
            targetLayers,
            QueryTriggerInteraction.Ignore);

        for (int i = 0; i < count; i++)
        {
            Collider hit = results[i];
            if (hit == null)
                continue;

            // Xử lý hit hợp lệ; không giữ kết quả qua nhiều frame
            // nếu hệ thống không quản lý lifetime của collider.
        }

        if (count == results.Length)
        {
            Debug.LogWarning(
                "Hit buffer có thể đã đầy: cần kiểm tra ngưỡng 32.",
                this);
        }

        return count;
    }
}
```

Truy vấn `OverlapSphereNonAlloc` nhận **mảng đích** và số kết quả hợp lệ; không cần tạo một mảng mới cho mỗi lần gọi. Tuy nhiên:

- **Nếu `count == results.Length`**, có thể còn collider chưa được trả về; API không đảm bảo đã lấy đủ mọi target. Quy tắc gameplay cần chịu được thiếu hoặc dùng chiến lược buffer lớn hơn/truy vấn khác.
- Chỉ duyệt `[0, count)`; các ô phía sau có thể chứa kết quả **cũ**. Nếu lưu mảng này lâu dài và muốn bỏ tham chiếu, cần xóa phần tử không còn sử dụng theo chính sách.
- Không giả định thứ tự kết quả ổn định; nếu chọn mục tiêu gần nhất, tự tính khoảng cách trong `count` hợp lệ.
- `Collider[]` và buffer riêng vẫn dùng bộ nhớ. Một **static buffer** chia sẻ giữa nhiều query có thể bị ghi đè hoặc gây lỗi khi tái nhập/reentrancy; ưu tiên sở hữu rõ theo component/system.
- API vật lý 2D có overload và bộ lọc riêng, có thể thay đổi theo Unity version. Dùng **`Physics2D` và đúng overload nhận array/List/ContactFilter2D** trong phiên bản dự án; đừng đưa collider 3D vào một game chỉ dùng `Rigidbody2D`.

**NonAlloc không đồng nghĩa miễn phí CPU.** Physics engine vẫn phải tìm collider và trả kết quả; nếu gọi 500 truy vấn rộng mỗi frame, thời gian tính toán có thể là vấn đề chính dù `GC Alloc = 0 B`.

## 5. Boxing: khi value type trở thành object

`int`, `float`, `Vector3` và nhiều `struct` là **value type**. Chúng không tự động tạo object heap mỗi khi xuất hiện trong code. **Boxing** xảy ra khi một giá trị được đóng gói thành `object` hoặc một interface phù hợp, tạo wrapper managed trong những trường hợp runtime cần.

```csharp
int health = 75;

object boxed = health;          // Boxing: int -> object.
int restored = (int)boxed;      // Unboxing.

System.Collections.ArrayList legacy =
    new System.Collections.ArrayList();
legacy.Add(health);             // Boxing mỗi int thêm vào.

var typed = new System.Collections.Generic.List<int>();
typed.Add(health);              // Không cần boxing int để lưu.
```

`List<int>` không loại bỏ mọi allocation: bản thân List/backing array vẫn cần bộ nhớ khi tạo hoặc tăng capacity. Nhưng phần tử `int` được lưu **theo kiểu cụ thể**, không buộc phải box từng giá trị như `ArrayList`.

### 5.1. Những nguồn boxing dễ bị bỏ qua

| Mã/cách dùng | Điều có thể xảy ra | Phương án |
| --- | --- | --- |
| `object value = someInt` | Box `int` | Giữ kiểu `int` hoặc dùng generic |
| `ArrayList.Add(structValue)` | Box phần tử | `List<T>`/`Dictionary<TKey,TValue>` |
| API nhận `object` mà truyền value type | Có thể boxing tại chỗ truyền | Kiểm tra signature; tránh gọi trên hot path |
| Struct dùng `Equals`/`GetHashCode` mặc định trong collection | Có thể có chi phí đáng kể; boxing phụ thuộc kiểu/runtime | Cân nhắc `IEquatable<T>` và hash phù hợp |
| `foreach` qua interface enumerable của một `List<T>` | Có thể box enumerator kiểu struct hoặc tạo iterator | Duyệt collection bằng kiểu cụ thể hoặc `for` nếu profiler xác nhận |
| Logging định dạng giá trị mỗi frame | String/boxing tùy overload/cú pháp | Chỉ log khi debug, cập nhật khi giá trị đổi |

**Không tuyên bố mọi `foreach` đều cấp phát.** Duyệt trực tiếp `T[]` hoặc `List<T>` có kiểu cụ thể thường không cần heap allocation cho enumerator với trình biên dịch/runtime phù hợp; nhưng duyệt qua `IEnumerable<T>`, iterator LINQ hoặc một implementation khác có thể phát sinh chi phí. **Profiler là cơ sở quyết định**, không chỉ từ khóa `foreach`.

### 5.2. Struct làm key trong HashSet/Dictionary

Với tọa độ ô lưới dùng nhiều lần để tìm cell/tile, có thể triển khai equality theo kiểu cụ thể:

```csharp
using System;

public readonly struct GridCell : IEquatable<GridCell>
{
    public readonly int X;
    public readonly int Y;

    public GridCell(int x, int y)
    {
        X = x;
        Y = y;
    }

    public bool Equals(GridCell other) =>
        X == other.X && Y == other.Y;

    public override bool Equals(object obj) =>
        obj is GridCell other && Equals(other);

    public override int GetHashCode()
    {
        unchecked
        {
            return (X * 397) ^ Y;
        }
    }
}
```

Với `Dictionary<GridCell, TileData>` hoặc `HashSet<GridCell>`, `IEquatable<GridCell>` giúp collection gọi phép so sánh theo `GridCell` trong đường generic mà không cần đưa từng key thành `object` chỉ để so sánh. `GetHashCode` cũng tránh phép hash mặc định có thể đắt với một số struct.

**Không kỳ vọng `IEquatable<T>` tự bảo đảm 0 B cho mọi lời gọi**: API nhận `object`, string formatting, boxing ở nơi khác và đặc điểm runtime vẫn phải được xem xét. Tối ưu hash phải giữ luật: nếu `a.Equals(b)` là `true` thì `a.GetHashCode() == b.GetHashCode()`.

## 6. Closure, delegate, LINQ và iterator

**Closure** là đối tượng/biểu diễn compiler sử dụng khi lambda hoặc local function cần giữ biến ở scope ngoài. Không phải mọi lambda đều tạo closure mới, nhưng một lambda capture trong đường chạy nóng dễ phát sinh allocation.

```csharp
// Ví dụ không nên lặp mỗi Update:
float radius = 8f;
var nearby = enemies.Where(enemy =>
    enemy != null && enemy.Distance < radius).ToList();
```

Ở đây `radius` có thể bị capture; chuỗi LINQ và `ToList()` còn tạo thêm dữ liệu. Với yêu cầu chỉ đếm enemy gần, một vòng `for` cộng biến `count` là đủ.

**Ba trường hợp cần phân biệt:**

1. **Lambda không capture** dùng lại một delegate có thể được compiler/runtime cache tùy trường hợp; không gộp nó với lambda capture mới ở mỗi frame.
2. **Lambda capture** khi đăng ký một lần ở `Awake` để xử lý `Button.onClick` thường là chi phí khởi tạo chấp nhận được, nhưng phải quản lý việc **unsubscribe**. Tạo lambda khác có nội dung giống hệt để unsubscribe không đồng nghĩa cùng delegate instance.
3. **`yield return` iterator/coroutine** thường có state machine/enumerator; tạo lại coroutine mỗi frame có thể tăng allocation và công việc. Coroutine không chạy trên thread nền chỉ vì có `yield`.

`LINQ` vẫn hữu ích khi xử lý data trong Editor tool, khi xây menu một lần hoặc trong bài toán cần cách diễn đạt rõ. Với `Update`, `FixedUpdate`, AI mỗi tick, HUD nhiều đối tượng hoặc callback physics, nên **đo trước**, rồi thay phần gây allocation/CPU bằng vòng lặp hay truy vấn chuyên dụng.

## 7. Chuỗi, logging và UI: tối ưu tần suất thay vì cấm tạo string

```csharp
private void Update()
{
    // Anti-pattern khi điểm không đổi liên tục.
    scoreText.text = "Coins: " + coins.ToString();
    Debug.Log("Coins: " + coins);
}
```

Chuỗi C# **immutable**: ghép chuỗi, interpolated string, `ToString()` hoặc `string.Format` có thể tạo object string mới. Một số overload nhận `object` còn có khả năng boxing value type. `Debug.Log` chạy liên tục cũng gây chi phí Console/file logging, không chỉ GC.

Cách đơn giản và thường hiệu quả hơn:

```csharp
using TMPro;
using UnityEngine;

public sealed class CoinHud : MonoBehaviour
{
    [SerializeField] private TMP_Text scoreText;
    private int lastShown = int.MinValue;

    public void PresentCoins(int coins)
    {
        if (scoreText == null || coins == lastShown)
            return;

        lastShown = coins;
        scoreText.text = $"Coins: {coins}";
    }

    private void OnEnable()
    {
        // Scene owner/presenter cần đẩy snapshot điểm hiện tại
        // khi HUD vừa được bật hoặc được bind lại.
        lastShown = int.MinValue;
    }
}
```

Ví dụ vẫn có thể tạo chuỗi **mỗi lần điểm thật sự thay đổi**, nhưng không tạo mỗi frame khi điểm đứng yên. Với TextMeshPro, một số overload `TMP_Text.SetText` cho phép định dạng số với ít cấp phát hơn; phải kiểm tra phiên bản TextMeshPro và phạm vi/độ chính xác số trước khi thay. Dù dùng phương thức nào, **cập nhật UI theo dữ liệu thay đổi** thường quan trọng hơn tối ưu vi mô một chuỗi.

Tương tự, mỗi `OnCollisionEnter` không cần in toàn bộ tên collider trong build phát hành. Dùng log có điều kiện phục vụ phát triển; đo GC Alloc trong kịch bản thực mà người chơi sẽ trải nghiệm.

## 8. Tránh thao tác collection dư thừa về CPU

Giảm allocation không đủ nếu collection vẫn dùng sai thuật toán. Một số cặp nên cân nhắc:

| Thao tác hiện tại | Chi phí/lý do nên xem lại | Thay thế khi phù hợp |
| --- | --- | --- |
| `List<T>.Contains(id)` cho mỗi enemy trong một tập ID lớn | Duyệt tuyến tính `O(n)` mỗi lần | `HashSet<T>.Contains` trung bình gần `O(1)` nếu hashing tốt |
| `List<T>.RemoveAt(0)` để lấy FIFO | Dời nhiều phần tử còn lại `O(n)` | `Queue<T>.Dequeue` |
| `list.OrderBy(...).First()` để lấy minimum | Sắp xếp nhiều phần tử khi chỉ cần một | Quét tìm min trong `O(n)` |
| `dictionary.ContainsKey(k)` rồi `dictionary[k]` | Có thể hash/lookup hai lần | `TryGetValue(k, out value)` |
| `ToArray()`/ `ToList()` mỗi lần xử lý | Copy dữ liệu, tạo vùng chứa mới | Đọc trực tiếp hoặc fill buffer tái sử dụng |
| `new List<T>()` ở mỗi `Update` | Lặp lại cấp phát List/backing array | Field cache + `Clear()` |
| Gọi tìm mọi component/scene object mỗi frame | Chi phí truy vấn hierarchy, có API trả array | Cache ở initialization hoặc cập nhật khi spawn/despawn |
| Tạo/hủy projectile liên tục | `Instantiate`/`Destroy` kèm chi phí managed/native | Pool khi tần suất đủ cao và reset đúng lifetime |

**HashSet/Dictionary không phải luôn nhanh hơn List.** Với danh sách rất nhỏ, tuần tự/không ổn định, List có thể đơn giản và có locality tốt. HashSet cũng có capacity, hashing, resize, và yêu cầu equality/hash đúng. Cần đo lượng dữ liệu và tần suất thực trước khi thay.

**Pool cũng có cái giá của nó.** Một pool projectile có thể tránh chi phí tạo/hủy lặp nhưng giữ object, collider, audio source và texture liên quan sống lâu hơn. Khi trả object về pool, phải reset velocity, coroutine, event subscription, state damage, particle/audio và target reference; nếu không, hiệu năng tốt hơn nhưng gameplay sai hoặc rò reference. Không dùng pool không giới hạn chỉ để đạt 0 GC Alloc.

## 9. Quy trình tối ưu có kiểm chứng

Dùng thứ tự sau cho một đường chạy nóng:

1. **Chọn hotspot cụ thể** qua Profiler (ví dụ `AI.SearchTargets`, `Inventory.Refresh`, `Physics.QueryHits`), không bắt đầu bằng việc tìm từ khóa `new` trên toàn project.
2. **Xác định tần suất**: số object sở hữu script, số lời gọi/frame, action xảy ra bao lâu và trong scene nào.
3. **Xác định allocation và CPU riêng**: mảng/list/LINQ/closure/string/boxing; hay quét `O(n²)`, hash lặp, sắp xếp, physics query rộng.
4. **Thay đổi nhỏ, giữ cùng contract**: ví dụ dùng buffer có capacity và count, không làm mất target hợp lệ; tránh thay đồng thời tần suất AI và thuật toán nếu cần chứng minh riêng tác động.
5. **Kiểm thử tính đúng**: prefab spawn/despawn, target bị hủy, scene unload, full buffer, target ở ranh giới bán kính, input/physics và thứ tự kết quả.
6. **Profile lại trên Player**: cùng thiết bị/scene/quality và warm-up. So p50/p95, marker time, GC Alloc, CPU physics và memory khi cần.
7. **Quyết định giữ hay hoàn nguyên**: nếu phức tạp tăng mà lợi ích nhỏ hoặc gây lỗi, không nên giữ tối ưu chỉ để có mã “zero allocation”.

### 9.1. Những bẫy khi đo

- **GC Alloc = 0 B trong một marker** không chứng minh cả frame không cấp phát; allocation có thể nằm ngoài marker hoặc ở hệ thống con khác.
- **0 B managed** không chứng minh không tạo native object, texture, audio buffer hoặc chi phí upload GPU.
- **Deep Profile/Editor** có thể thay đổi timing, tạo overhead; dùng phép đo Development Player đại diện để quyết định.
- **CPU Self Time thấp** ở caller không có nghĩa hệ thống rẻ nếu chi phí nằm ở các hàm con; xem Total Time và Timeline.
- **Giảm một đợt allocation** không luôn làm mất ngay GC spike vì heap/collector và các hệ thống khác vẫn tác động.
- **Capacity lớn** tránh resize nhưng chiếm bộ nhớ lâu; trên mobile cần cân nhắc RAM.
- **Truy vấn NonAlloc buffer đầy** có thể âm thầm bỏ kết quả, gây bug gameplay nghiêm trọng hơn lợi ích hiệu năng.
- **Thay `foreach` bằng `for` mọi nơi** có thể không tạo khác biệt vì `foreach` trên array/`List<T>` cụ thể nhiều trường hợp vốn đã không cấp phát.

## 10. Bài thực hành: giảm rác managed khi quét mục tiêu

### 10.1. Dữ kiện

Game Unity 3D có scene `Arena` với **80 enemy AI**. Mỗi enemy quét target **3 lần/giây** trong combat kéo dài **60 giây**. Bản đầu dùng LINQ + `ToList` và tạo trung bình **1,5 KiB GC Alloc/lượt quét**. Một bản thử thay bằng vòng lặp và List dùng lại còn **0,45 KiB/lượt** do một thao tác tạo string/debug chưa được bỏ. Để đơn giản, giả định mọi enemy đều quét đủ số lượt, không có spawn/despawn, và `1 KiB = 1024 byte`.

Profiler ở cùng thiết bị Android báo:

| Chỉ số | Trước sửa | Sau sửa |
| --- | ---: | ---: |
| `AI.SearchTargets` CPU time trong frame đại diện | 5,0 ms | 1,6 ms |
| Frame time p50 | 20 ms | 15 ms |
| Frame time p95 | 28 ms | 19 ms |
| GC Alloc/lượt quét | 1,5 KiB | 0,45 KiB |

**Yêu cầu:**

1. Tính **số lượt quét trong một giây** và trong cả 60 giây.
2. Tính lượng managed allocation do thao tác quét trong **một giây** và **60 giây**, trước và sau sửa (theo KiB và MiB). Tính phần trăm giảm.
3. Giải thích vì sao **p50 = 15 ms** không đủ chứng minh game đạt 60 FPS ổn định nếu p95 vẫn bằng 19 ms.
4. Nêu ít nhất ba nguồn cấp phát hoặc công việc dư thừa từ LINQ, collection và boxing có thể kiểm tra bằng Profiler.
5. Đề xuất cách thay `OrderBy(...).FirstOrDefault()` bằng một phép quét không cần sort; xử lý target đã bị `Destroy` và hai target cách đều nhau ra sao?
6. Nếu dùng `Physics.OverlapSphereNonAlloc` với buffer 32 nhưng có 45 collider trong bán kính, vì sao không được coi `count = 32` là toàn bộ kết quả?
7. Thiết kế ít nhất bốn test regression về gameplay và hiệu năng, gồm target spawn/despawn, buffer đầy và build thiết bị đích.

### 10.2. Tự đối chiếu

**Câu 1.** `80 × 3 = 240 lượt/giây`; trong 60 giây là `240 × 60 = 14.400 lượt`.

**Câu 2.** Trước sửa: `240 × 1,5 = 360 KiB/s`, trong 60 giây `360 × 60 = 21.600 KiB ≈ 21,09 MiB`. Sau sửa: `240 × 0,45 = 108 KiB/s`, trong 60 giây `6.480 KiB ≈ 6,33 MiB`. Giảm `(1,5 - 0,45) / 1,5 = 70%`. Đây là **lượng cấp phát cộng dồn**, không đồng nghĩa RAM tăng đúng lượng ấy.

**Câu 3.** Ngân sách 60 FPS là `1000/60 ≈ 16,67 ms`. p50 = 15 ms nằm trong ngân sách, nhưng p95 = 19 ms vượt ngưỡng; vẫn có một tỷ lệ frame chậm đáng chú ý. Cần điều tra các spike còn lại, không chỉ nhìn FPS trung bình hoặc một marker AI.

**Câu 4.** Ví dụ: `Where` + `OrderBy` tạo iterator/công việc sort, `ToList` tạo list/backing array, lambda capture có thể tạo closure, `object`/API nhận `object` có thể box `int`/`Vector3`, và debug string mỗi lần quét có thể tạo string/boxing. Phải tìm **nguồn cụ thể** bằng Profiler; không gán lỗi cho mọi lambda/`foreach` mà chưa đo.

**Câu 5.** Duyệt từng `Transform` bằng `for`, bỏ target `== null` theo Unity semantics, tính `(position - origin).sqrMagnitude` và giữ giá trị nhỏ nhất. Với hai target bằng khoảng cách, quy định rõ chọn phần tử đầu hoặc tie-break ổn định theo ID, tránh phụ thuộc vào thứ tự trả về ngẫu nhiên từ physics.

**Câu 6.** API chỉ ghi tối đa theo kích thước buffer; nếu buffer 32 đầy, có thể có target chưa được trả về. Với 45 collider, kết quả bị giới hạn và không thể kết luận đã duyệt toàn bộ. Cần chính sách buffer lớn hơn, truy vấn lại hoặc lọc/cắt phạm vi theo đúng gameplay.

**Câu 7.** Test: (a) target mới spawn trong phạm vi được nhận ở lượt quét kế tiếp theo interval; (b) target bị Destroy không gây `MissingReferenceException`; (c) hai target ngang khoảng cách cho kết quả theo quy tắc; (d) buffer đầy được phát hiện, không làm thiếu target quan trọng; (e) scene reload/AI disable–enable không giữ reference cũ; (f) cùng Development Player Android cho thấy GC Alloc/marker CPU giảm và p95 được đánh giá riêng.

### 10.3. Tiêu chí hoàn thành

- Phân biệt đúng **GC Alloc**, CPU time, native memory và frame time p50/p95.
- Phát hiện các nguồn **temporary array/List, LINQ iterator, closure, boxing và string** trong đường chạy nóng.
- Dùng `List<T>`, array và API NonAlloc với **buffer/count/capacity** hợp lý; không bỏ sót dữ liệu.
- Chọn `List`, `HashSet`, `Dictionary` và `Queue` theo bài toán thay vì thay mọi collection bằng cấu trúc phức tạp.
- Bảo toàn logic gameplay, scene lifecycle và tính đúng của target/hit sau tối ưu.
- Đo lại trên thiết bị đích và chỉ chấp nhận thay đổi khi **tính đúng và hiệu năng** cùng được chứng minh.

**Kết quả cần đạt:** người học biết giảm cấp phát managed tạm, boxing và thao tác collection dư thừa trong code Unity theo cách có thể đo kiểm; tổ chức buffer dùng lại và thuật toán phù hợp cho AI, physics, UI và prefab, nhận ra rủi ro khi cố tối ưu quá mức, đồng thời xác minh GC Alloc và độ ổn định frame time trên Player build thiết bị đích.
