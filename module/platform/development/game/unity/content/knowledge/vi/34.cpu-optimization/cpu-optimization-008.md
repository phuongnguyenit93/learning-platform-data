# Lựa chọn thuật toán và cấu trúc dữ liệu theo khối lượng thực tế

## Mục tiêu học tập

Một game Unity có 30 Enemy vẫn chạy tốt khi mỗi Enemy duyệt toàn bộ Player/Target trong `Update()`. Khi tăng lên 600 NPC và hàng trăm đối tượng tương tác, cùng kiểu code có thể gây chậm CPU rõ rệt. Tuy nhiên, thay mọi `List<T>` bằng `Dictionary<TKey,TValue>`, thêm Quadtree cho bất kỳ scene nào hoặc chuyển cả game sang DOTS chưa chắc giúp nhanh hơn: mỗi lựa chọn có **chi phí tạo chỉ mục, bộ nhớ, khả năng tận dụng cache và chi phí cập nhật khi dữ liệu thay đổi**.

Bài thuộc chương **Tối ưu CPU** của module **GAME_UNITY**, hướng tới phát triển game bằng Unity: scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **chọn thuật toán/cấu trúc dữ liệu theo tải thực tế của chính game**, không học thuộc một danh sách Big-O rồi áp dụng máy móc.

Sau bài học, bạn có thể:

1. Mô tả workload bằng **N phần tử, Q truy vấn/giây, tần suất thêm/xóa/di chuyển, kích thước dữ liệu, thời hạn phản hồi và bộ nhớ**.
2. So sánh `T[]`, `List<T>`, `Dictionary<K,V>`, `HashSet<T>`, `Queue<T>`, heap và các chỉ mục không gian theo đúng pattern truy cập.
3. Nhận ra khi **O(N) tuyến tính nhanh hơn O(1) trung bình** nhờ dữ liệu nhỏ, liên tiếp và ít tạo chỉ mục.
4. Dùng **spatial grid** cho tìm mục tiêu lân cận trong 2D, biết chi phí xây lại và rủi ro stale index.
5. Kết hợp **List + Dictionary chỉ mục ID** để tìm/xóa GameObject nhanh mà không vô tình phụ thuộc thứ tự danh sách.
6. Biết lúc nào tận dụng **Physics2D/Physics3D broadphase**, Jobs/Burst hoặc NativeCollections thay vì tự xây hệ phức tạp.
7. Đặt ProfilerMarker, so A/B cùng môi trường và kiểm **đúng gameplay** trước khi công bố tối ưu hiệu quả.

> **Nguyên tắc:** độ phức tạp cho biết thuật toán **tăng chi phí theo quy mô thế nào**; Profiler và bài kiểm thử đúng dữ liệu mới xác nhận cách nào **thực sự nhanh và đủ đúng** trong Unity Player trên thiết bị đích.

---

## 1. Trước khi chọn cấu trúc: mô tả đúng workload

Đừng hỏi chung “List hay Dictionary nhanh hơn?”. Hãy hỏi: **có bao nhiêu object, ai truy vấn, truy vấn bao lần, dữ liệu đổi khi nào, và kết quả phải chính xác đến mức nào?**

| Câu hỏi | Dữ liệu cần ghi | Tại sao quan trọng |
| --- | --- | --- |
| **Có bao nhiêu phần tử?** | 10 / 500 / 50.000 Targets. | Một vòng lặp O(N) có thể hoàn toàn chấp nhận với N nhỏ. |
| **Có bao nhiêu truy vấn?** | 1 lần khi mở UI hay 600 NPC × 10 lần/giây? | Tần suất thường quan trọng hơn số phần tử đơn lẻ. |
| **Truy vấn kiểu gì?** | Theo ID, kiểm tồn tại, lấy phần tử gần nhất, top-k, theo bán kính? | Mỗi kiểu ưu tiên một cấu trúc khác nhau. |
| **Dữ liệu đổi ra sao?** | Chỉ load lúc mở scene, thêm/xóa 20 lần/giây, di chuyển mỗi frame? | Chỉ mục nhanh khi tìm có thể đắt khi cập nhật. |
| **Thứ tự có ý nghĩa?** | Danh sách inventory có thứ tự hiển thị; Enemy registry không? | Quyết định có thể dùng swap-back khi xóa. |
| **Dữ liệu nằm ở đâu?** | C# objects/Transform, unmanaged structs, dữ liệu từ Physics2D? | Ảnh hưởng cache, GC, thread safety, Burst. |
| **Cần kết quả mới đến mức nào?** | Hit detection tức thời hay NPC xa cập nhật 0,2 giây/lần? | Chỉ mục tái xây định kỳ có thể bỏ sót đối tượng mới di chuyển. |
| **Bộ nhớ và startup budget?** | Mobile RAM thấp, scene streaming, prewarm tải đồng thời? | Một index lớn có thể tăng memory/hitch. |

### Công thức ước lượng tổng việc

Một thuật toán có thể gồm ba chi phí:

\[
C_{\text{chu kỳ}}
\approx C_{\text{xây chỉ mục}}
+Q\cdot C_{\text{truy vấn}}
+U\cdot C_{\text{cập nhật}},
\]

trong đó:

- `Q` là **số truy vấn trong chu kỳ**;
- `U` là **số lần dữ liệu đổi**;
- các `C` là **chi phí thao tác**, không nhất thiết đều có đơn vị “một phép tính”.

Đây là **mô hình để so phương án**, không phải đồng hồ CPU thực. Nếu chỉ có 20 phần tử và 1 truy vấn/phút, duyệt List có thể nhanh/đơn giản hơn tạo Dictionary và quản lý tính nhất quán của nó.

## 2. Big-O hữu ích nhưng chưa đủ

### 2.1. Nhìn theo quy mô và tần suất

Giả sử mỗi NPC cần tìm mục tiêu gần nhất trong danh sách targets. Duyệt tất cả mục tiêu mỗi lượt có chi phí thời gian:

\[
T_{\mathrm{linear}}=O(QN),
\]

với `Q` lượt tìm và `N` mục tiêu. Nếu tìm mỗi frame của 60 FPS và có `A` NPC:

\[
\text{Số cặp xét/giây}=A\times N\times60.
\]

| Workload giả định | Phép kiểm tra khoảng cách/giây | Cách nhìn |
| --- | ---: | --- |
| 30 NPC, 20 targets, 10 Hz | 6.000 | Quét tuyến tính có thể đủ nhanh. |
| 600 NPC, 40 targets, 10 Hz | 240.000 | Cần profile; vẫn có thể chấp nhận tùy thiết bị và công việc mỗi lần. |
| 600 NPC, 400 targets, 60 Hz | 14.400.000 | Đáng xem giảm nhịp và loại bỏ đối tượng không gần. |
| 600 NPC, 400 targets, 10 Hz | 2.400.000 | Chỉ giảm nhịp đã giảm **6× số lần xét** so với 60 Hz. |

**Các con số chỉ đếm lượt kiểm tra giả định**, không phải thời gian CPU thực hay kết quả benchmark. Một lượt có thể chỉ gồm `sqrMagnitude`, hoặc lại chứa `Physics.Raycast`/`GetComponent`/`NavMeshAgent.SetDestination` đắt hơn nhiều; không thể suy mili giây từ số cặp.

### 2.2. Hằng số, locality và chi phí cấp phát

Hai thuật toán đều `O(N)` vẫn có thể chênh lệch rõ:

- Một `int[]` hoặc `List<MyStruct>` có dữ liệu liên tiếp, CPU tận dụng cache tốt.
- Một `List<MonoBehaviour>` gồm nhiều reference khiến code phải theo con trỏ và truy cập Component/Transform rải rác.
- `Dictionary<int,Transform>` phải tính hash và tra bucket; trung bình rất tốt cho tìm đúng ID nhưng có overhead lớn hơn một phép so sánh tuyến tính đơn giản.
- `HashSet<int>` hỗ trợ kiểm tồn tại nhanh; song với 5 phần tử, vòng `for` có thể đơn giản và nhanh hơn.
- Một thuật toán “tối ưu” nhưng tạo `new List<T>`, mảng hoặc closure mỗi frame có thể gây **GC Alloc** khiến tổng frame time xấu đi.

**Ngưỡng “N=32 là phải dùng Dictionary” không phải quy tắc Unity.** Tìm điểm giao bằng benchmark theo **nhiều kích thước dữ liệu thực**.

## 3. Bảng chọn cấu trúc dữ liệu cho Unity/C#

Bảng Big-O dưới đây mô tả trường hợp thông thường; “trung bình” của bảng băm phụ thuộc hash, phân phối khóa, hệ số tải và resize.

| Cấu trúc | Truy cập/tìm | Thêm/xóa | Phù hợp với | Cần chú ý |
| --- | --- | --- | --- | --- |
| **`T[]`** | Index `O(1)`, tìm giá trị `O(N)`. | Kích thước cố định; muốn chèn thường phải copy. | Dữ liệu cố định theo frame, loop liên tục, buffer đã cấp đủ. | Không linh hoạt khi spawn/despawn, không tự an toàn cho thread/job. |
| **`List<T>`** | Index `O(1)`, `Contains`/`Find` thường `O(N)`. | `Add` cuối khấu hao `O(1)`; `RemoveAt(i)` giữa `O(N)`. | Thứ tự, duyệt tuần tự, quy mô nhỏ/vừa. | Resize có thể cấp phát; `RemoveAt` dịch phần tử. |
| **`Dictionary<K,V>`** | Tra theo khóa trung bình `O(1)`. | Thêm/xóa trung bình `O(1)`. | Tra cứu item ID, entity ID, trạng thái theo key. | Hash/GC/memory overhead; resize; không dùng thứ tự duyệt làm thứ tự gameplay. |
| **`HashSet<T>`** | `Contains` trung bình `O(1)`. | Add/Remove trung bình `O(1)`. | Membership: target đã đánh dấu, quest flag, dedupe. | Không cho biết vị trí/giá trị bổ sung; không phụ thuộc thứ tự. |
| **`Queue<T>`** | Lấy phần tử đầu `O(1)`. | Enqueue/Dequeue khấu hao `O(1)`. | FIFO events, spawn queue, request budget. | Không hỗ trợ tùy ý “lấy ưu tiên cao nhất”. |
| **`Stack<T>`** | Peek/Pop `O(1)`. | Push/Pop khấu hao `O(1)`. | Undo, traversal DFS, object reuse LIFO. | Không phù hợp khi cần FIFO. |
| **Binary heap / priority queue** | Xem ưu tiên cao nhất `O(1)`. | Push/Pop `O(log N)`. | Sắp lịch AI, event có deadline, A* open set. | Cần xử lý priority thay đổi, item trùng, tie-breaking; API có sẵn phụ thuộc runtime/package. |
| **Danh sách đã sort + binary search** | Tìm `O(log N)`. | Chèn/xóa giữa `O(N)`. | Catalog gần như bất biến, thường tra cứu theo key. | Phải giữ thứ tự sắp; sort đầu kỳ `O(NlogN)`. |
| **Uniform grid / spatial hash** | Trung bình phụ thuộc số ô và số ứng viên gần. | Xây/cập nhật chỉ mục theo sự di chuyển. | Nhiều truy vấn bán kính trong 2D/3D phân bố tương đối đều. | Cell size, vùng đông đặc, stale index và memory bucket. |

### Các lựa chọn điển hình

**Case A — Inventory 20 item, vẽ UI mỗi khi mở menu.** Dùng `List<Item>` duy trì thứ tự; tìm ID tuyến tính 20 phần tử một lần mở có thể quá nhỏ để đáng tạo bảng băm riêng.

**Case B — Catalog 50.000 item, hàng trăm lượt tra ID/giây.** Dùng `Dictionary<int,ItemData>` hoặc dữ liệu **sorted + binary search** nếu chỉ mục ổn định; benchmark memory và thời gian xây bảng khi load.

**Case C — 400 targets di chuyển, 600 NPC tìm mục tiêu trong bán kính 8 unit.** Dùng một **index không gian** có thể giảm số ứng viên xét; chỉ tốt khi chi phí xây/cập nhật thấp hơn phần truy vấn tiết kiệm được.

**Case D — AI scheduler có deadline theo thời gian.** Nếu luôn cần item “hạn sớm nhất”, binary heap thường hợp hơn sort toàn bộ queue mỗi frame; nhưng nếu chỉ có vài mục, List + quét min có thể đơn giản hơn.

**Case E — Nhiều object cùng cần kiểm “đã xử lý trong frame này?”** Dùng `HashSet<int>` để dedupe, sau frame có thể `Clear` rồi reuse; không tạo HashSet mới mỗi frame nếu không cần.

## 4. Chọn thuật toán trước khi chọn container

Sai lầm phổ biến là giữ nguyên **câu hỏi đắt** rồi thay List bằng Dictionary. Ví dụ:

~~~csharp
// Mỗi Enemy tìm target gần nhất bằng cách duyệt toàn bộ.
Transform best = null;
float bestSq = radius * radius;

foreach (Transform t in allTargets)
{
    if (t == null)
        continue;

    Vector3 delta = t.position - transform.position;
    float sq = delta.sqrMagnitude;
    if (sq < bestSq)
    {
        bestSq = sq;
        best = t;
    }
}
~~~

Đưa `allTargets` vào `Dictionary<int,Transform>` **không tự giúp truy vấn “gần nhất”**. Dictionary tối ưu tra **một key**, không tối ưu quan hệ không gian khi chưa biết key. Ba hướng đúng hơn:

1. **Giảm số lần cần tìm**: chỉ đổi target khi target cũ biến mất/quá xa hoặc theo cadence phù hợp; combat threat event vẫn xử lý tức thời.
2. **Lọc theo không gian**: Physics2D/Physics3D query hoặc uniform grid để chỉ xét ứng viên gần.
3. **Không truy vấn lại điều đã biết**: cache target còn hợp lệ, cập nhật khi có sự kiện spawn/despawn/move thay đổi kết quả.

### Sử dụng `sqrMagnitude` khi chỉ cần so khoảng cách

So:

~~~csharp
float distance = (target.position - origin).magnitude;
if (distance < radius)
{
    // ...
}
~~~

với:

~~~csharp
Vector3 delta = target.position - origin;
if (delta.sqrMagnitude < radius * radius)
{
    // ...
}
~~~

Phương án bình phương tránh phép căn bậc hai trong đường nóng khi **chỉ cần so** khoảng cách. Nhưng nếu có 40 target, chi phí lớn nhất có thể vẫn là **số lần gọi, truy cập Transform hoặc Physics queries**; không nên gọi `sqrMagnitude` là tối ưu đủ để cứu 600 NPC trong mọi tình huống.

**Không được bình phương bán kính âm** rồi coi truy vấn hợp lệ: cần kiểm `radius > 0`. Với game 2D, chỉ so `(x,y)`; nếu dùng Vector3.`sqrMagnitude` sẽ tính cả Z và có thể loại sai một object chỉ vì sorting depth.

## 5. Spatial grid: tại sao nhiều truy vấn lân cận có thể nhanh hơn quét toàn bộ?

Đối với một thế giới 2D kích thước khoảng **100×100 world units**, chia thành các ô **8×8**. Mỗi target thuộc một ô xác định bởi:

\[
cellX=\left\lfloor\frac{x}{cellSize}\right\rfloor,\qquad
cellY=\left\lfloor\frac{y}{cellSize}\right\rfloor.
\]

Ví dụ `cellSize=8`:

- `x=3, y=10` → ô `(0,1)`.
- `x=9, y=10` → ô `(1,1)`.
- `x=-0,1, y=0` → ô `(-1,0)`, **không phải (0,0)**; cần **FloorToInt**, không ép kiểu cắt về 0.

Một NPC hỏi “target nào gần nhất trong bán kính 8?” chỉ cần quét các ô **giao với hình vuông bao quanh hình tròn**, rồi lọc ứng viên bằng **khoảng cách thật**.

~~~mermaid
flowchart LR
    A["400 Targets<br/>tọa độ XY"] --> B["Xây grid: CellKey -> List"]
    B --> C["600 NPC truy vấn radius=8"]
    C --> D["Chỉ duyệt ô liên quan"]
    D --> E["So sqrDistance ứng viên"]
    E --> F["Mục tiêu gần nhất hoặc null"]
    A --> G["Target di chuyển/spawn/despawn"]
    G --> H["Cập nhật index đúng thời điểm"]
    H --> B
~~~

### Ước lượng theo phân bố đều — không phải benchmark

Nếu 400 target phân bố gần đều trong 100×100 units, có khoảng `(100/8)^2≈156` ô diện tích tương đương. Mỗi ô có trung bình `400/156≈2,56` targets. Một truy vấn radius 8 thường xem khoảng 3×3 ô, cho cỡ `9×2,56≈23` ứng viên trước khi lọc hình tròn.

Với 600 NPC query 10 Hz:

- **Quét toàn bộ:** \(600\times400\times10=2\,400\,000\) phép so khoảng cách/giây.
- **Grid, ước lượng phân bố đều:** \(600\times23\times10\approx138\,000\) phép so ứng viên/giây.
- **Công việc thêm:** duy trì grid, phép hash, truy cập buckets, cache, bộ nhớ; rebuild 400 target mỗi `0,2 s` tương đương **2.000 lần đưa target vào bucket/giây**, chưa tính việc duyệt/clear các bucket.

**Không kết luận grid chắc chắn nhanh 17 lần.** Một đám đông 400 target dồn vào cùng ô khiến mỗi query gần đó vẫn phải duyệt hàng trăm candidates; chi phí Dictionary/List/cache và build index có thể làm phương án grid **thậm chí chậm hơn** quét array nhỏ. Cần profile với phân bố **đều, dồn cụm, thưa, chuyển động liên tục**.

### Khi không nên tự viết spatial grid

- Nếu cần phát hiện Collider thực theo lớp, trigger, hình dạng: ưu tiên **Physics2D.OverlapCircle** hoặc `Physics.OverlapSphere` với filter và buffer có thể tái sử dụng; Unity đã có **physics broadphase**.
- Nếu chỉ có 5–20 targets và rất ít truy vấn: `for` trên array có thể đủ.
- Nếu đối tượng chuyển ô mỗi frame, query đòi tuyệt đối chính xác: phải cập nhật index khi di chuyển hoặc dùng physics/spatial system chịu trách nhiệm sự nhất quán.
- Nếu thế giới kéo dài vô hạn/có các cụm rất chênh mật độ: cần quản lý bucket lifecycle, nhiều cấp độ ô hoặc cấu trúc khác.
- Nếu query “mục tiêu gần nhất trên đường NavMesh” chứ không phải khoảng cách Euclid: chỉ mục Euclid **chỉ tạo ứng viên**, còn phải tính path length/path validity theo cơ chế điều hướng.

## 6. C# thực hành: baseline tuyến tính và uniform grid 2D

Tạo file `TargetLookup2D.cs` và gắn lên GameObject quản lý của scene. Kéo các target `Transform[]` qua Inspector. Mẫu chỉ dùng **tọa độ XY**, không phải physics overlap, không xét vật cản và **không xác định mục tiêu gameplay authoritative**. Nó có hai hàm cho A/B cùng dữ liệu.

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using Unity.Profiling;

public sealed class TargetLookup2D : MonoBehaviour
{
    [SerializeField] private Transform[] targets;
    [SerializeField, Min(0.25f)] private float cellSize = 8f;
    [SerializeField, Min(0.02f)] private float rebuildSeconds = 0.2f;
    [SerializeField] private bool maintainGrid = true;

    // Reuse buckets: không new Dictionary/List mỗi frame.
    private readonly Dictionary<Vector2Int, List<Transform>> grid =
        new Dictionary<Vector2Int, List<Transform>>();

    private static readonly ProfilerMarker RebuildMarker =
        new ProfilerMarker("Game.TargetIndex.Rebuild");

    private static readonly ProfilerMarker LinearMarker =
        new ProfilerMarker("Game.TargetIndex.FindLinear");

    private static readonly ProfilerMarker GridMarker =
        new ProfilerMarker("Game.TargetIndex.FindGrid");

    private float nextRebuild;
    private bool ready;

    private float CellWidth => Mathf.Max(0.25f, cellSize);

    private void OnEnable()
    {
        ready = false;
        nextRebuild = Time.unscaledTime;
    }

    private void Update()
    {
        // Tắt ở baseline Linear A/B để không đo chi phí grid.
        if (!maintainGrid)
            return;

        if (Time.unscaledTime >= nextRebuild)
            Rebuild();
    }

    private Vector2Int CellOf(Vector3 p)
    {
        float s = CellWidth;

        return new Vector2Int(
            Mathf.FloorToInt(p.x / s),
            Mathf.FloorToInt(p.y / s));
    }

    // Chỉ gọi khi thay danh sách nguồn, ví dụ scene load.
    // Snapshot array do bên gọi sở hữu, không tự clone.
    public void SetTargets(Transform[] newTargets)
    {
        targets = newTargets;
        ready = false;
    }

    public void Rebuild()
    {
        using (RebuildMarker.Auto())
        {
            foreach (KeyValuePair<Vector2Int, List<Transform>> pair
                     in grid)
            {
                pair.Value.Clear();
            }

            if (targets != null)
            {
                foreach (Transform target in targets)
                {
                    if (target == null || !target.gameObject.activeInHierarchy)
                        continue;

                    Vector2Int key = CellOf(target.position);

                    if (!grid.TryGetValue(key, out List<Transform> bucket))
                    {
                        bucket = new List<Transform>(8);
                        grid.Add(key, bucket);
                    }

                    bucket.Add(target);
                }
            }

            ready = true;
            nextRebuild = Time.unscaledTime +
                Mathf.Max(0.02f, rebuildSeconds);
        }
    }

    // Baseline chính xác với snapshot Transform hiện tại.
    public Transform FindNearestLinear(Vector3 point, float radius)
    {
        using (LinearMarker.Auto())
        {
            if (targets == null || radius <= 0f)
                return null;

            float bestSq = radius * radius;
            Transform best = null;

            foreach (Transform target in targets)
            {
                if (target == null || !target.gameObject.activeInHierarchy)
                    continue;

                Vector3 pos = target.position;
                float dx = pos.x - point.x;
                float dy = pos.y - point.y;
                float sq = dx * dx + dy * dy;

                if (sq < bestSq)
                {
                    bestSq = sq;
                    best = target;
                }
            }

            return best;
        }
    }

    public Transform FindNearestGrid(Vector3 point, float radius)
    {
        using (GridMarker.Auto())
        {
            if (radius <= 0f)
                return null;

            if (!ready)
                Rebuild();

            float s = CellWidth;
            int minX = Mathf.FloorToInt((point.x - radius) / s);
            int maxX = Mathf.FloorToInt((point.x + radius) / s);
            int minY = Mathf.FloorToInt((point.y - radius) / s);
            int maxY = Mathf.FloorToInt((point.y + radius) / s);

            // Query bán kính quá lớn -> quét tuyến tính
            // thay vì duyệt hàng nghìn ô rỗng.
            long rows = (long)maxY - minY + 1;
            long columns = (long)maxX - minX + 1;
            if (rows <= 0 || columns <= 0 ||
                rows > 256 || columns > 256 ||
                rows * columns > 256)
                return FindNearestLinear(point, radius);

            float bestSq = radius * radius;
            Transform best = null;

            // Duyệt bằng offset để tránh overflow ở int.MaxValue.
            for (int iy = 0; iy < (int)rows; iy++)
            {
                int y = minY + iy;
                for (int ix = 0; ix < (int)columns; ix++)
                {
                    int x = minX + ix;
                    var key = new Vector2Int(x, y);

                    if (!grid.TryGetValue(key, out List<Transform> bucket))
                        continue;

                    foreach (Transform target in bucket)
                    {
                        if (target == null ||
                            !target.gameObject.activeInHierarchy)
                            continue;

                        Vector3 pos = target.position;
                        float dx = pos.x - point.x;
                        float dy = pos.y - point.y;
                        float sq = dx * dx + dy * dy;

                        if (sq < bestSq)
                        {
                            bestSq = sq;
                            best = target;
                        }
                    }
                }
            }

            return best;
        }
    }
}
~~~

### Những quyết định quan trọng trong mẫu

**1. Một index chung cho nhiều NPC.** Không gắn một Dictionary riêng lên từng NPC. Một manager chứa 400 targets, NPC dùng hàm `FindNearestGrid`; tiết kiệm xây lại và không giữ nhiều bản sao dữ liệu.

**2. Phân biệt cadence query và cadence rebuild.** Khi `maintainGrid=true`, `Rebuild` chạy khi hết `rebuildSeconds` theo `Time.unscaledTime`. **Tắt `maintainGrid` cho baseline tuyến tính**, bật lại khi đo Grid để không tính thừa công việc xây chỉ mục cho A/B. NPC có thể query 10 Hz hoặc theo event. Chỉ mục chỉ **đúng vị trí target ở lần rebuild cuối**, không bảo đảm target chuyển động còn trong ô cũ.

**3. Không dùng để xác thực va chạm.** Nếu target di chuyển xuyên biên ô trước rebuild, Grid có thể **bỏ sót target hợp lệ** dù kiểm khoảng cách ứng viên bằng vị trí hiện tại. Với hit/damage, dùng physics query hoặc cập nhật index sau mỗi bước di chuyển có chủ sở hữu.

**4. Bucket được reuse, nhưng key có thể tăng.** `grid` không được `Clear`; thay vào đó xóa **nội dung của từng bucket** để reuse `List<Transform>`. Nếu game có bản đồ rộng và targets đi qua hàng chục nghìn ô theo thời gian, Dictionary vẫn **giữ mọi key từng tạo**, tiêu hao bộ nhớ và làm `Rebuild` dần tốn. Bản production phải **prune bucket rỗng theo chu kỳ, giới hạn theo chunk/scene** hoặc xây thiết kế pool/index khác có đo thực tế.

**5. Không có cấp phát do kết quả query.** Query trả một Transform, không tạo `List<Transform>` cho mỗi NPC. Nhưng lần đầu chạm ô mới `new List<Transform>` vẫn cấp phát; resize Dictionary/bucket và các truy cập UnityEngine.Object cũng có chi phí cần đo. **Đừng quảng cáo zero GC Alloc vĩnh viễn**.

**6. Cơ chế tie.** Nếu hai target có cùng khoảng cách, thứ tự bucket khác thứ tự mảng có thể chọn đối tượng khác. Hệ AI cần kết quả ổn định nên đặt tie-break bằng **ID ổn định** hoặc so độ gần trong ngưỡng epsilon có policy, rồi kiểm A/B theo luật đó.

**7. Pool/scene lifecycle.** Khi despawn target, mảng nguồn phải được cập nhật; phần tử Unity đã Destroy so null theo quy tắc Unity, nhưng **slot mảng vẫn tồn tại** cho tới lúc thay/sửa. Với pooling, object inactive cần bị loại khỏi index hoặc được bỏ qua, và phải refresh khi reactivated.

### Khi dùng Unity 2D Physics thay grid

Nếu target đại diện cho Collider2D và cần kết quả phản ánh **hình dạng collider, layer mask, trigger**:

~~~csharp
using System.Collections.Generic;
using UnityEngine;

// Đoạn minh họa nằm trong component có các field bên dưới.
private readonly List<Collider2D> overlaps =
    new List<Collider2D>(64);

[SerializeField] private LayerMask targetLayer;
[SerializeField, Min(0.1f)] private float detectionRadius = 8f;

private int QueryTargetColliders(Vector2 origin)
{
    var filter = new ContactFilter2D();
    filter.SetLayerMask(targetLayer);
    filter.useTriggers = true; // Theo chính sách gameplay.

    // Hàm ghi kết quả vào List có thể reuse capacity.
    // Nếu capacity không đủ, List vẫn có thể tăng/cấp phát.
    return Physics2D.OverlapCircle(
        origin, detectionRadius, filter, overlaps);
}
~~~

Đây là **đoạn minh họa API**, không phải class standalone vì field được đặt trong component tùy game. `overlaps` là list được reuse; nếu có rất nhiều collider, kiểm `Capacity` và số result trước khi chốt GC. `ContactFilter2D` cho phép lọc theo layer/Z; **normal angle không dùng cho overlap queries**. Không mặc định `OverlapCircleAll`/mảng cấp phát mới mỗi frame là tương đương chi phí.

Nguồn: [Physics2D.OverlapCircle — Unity 6](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/physics2d/overlapcircle).

## 7. C# thực hành: registry ID dùng List + Dictionary, xóa O(1) trung bình

Một bảng spawn/despawn NPC thường cần:

- duyệt tuần tự tất cả NPC để tick theo ngân sách;
- lấy đúng NPC theo **runtime ID**;
- thêm/xóa nhanh;
- **không cần** duy trì thứ tự vật lý của danh sách.

Lựa chọn thực dụng là một `List<Entry>` để duyệt, kèm `Dictionary<int,int>` ánh xạ ID sang chỉ số. Khi xóa, **chuyển phần tử cuối về lỗ trống** (*swap-back*) để tránh dịch hàng nghìn phần tử.

Tạo `ActorRegistry.cs`:

~~~csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class ActorRegistry : MonoBehaviour
{
    private struct Entry
    {
        public int id;
        public Transform actor;
    }

    private readonly List<Entry> entries = new List<Entry>(256);
    private readonly Dictionary<int, int> indexById =
        new Dictionary<int, int>(256);

    public int Count => entries.Count;

    public bool Register(int id, Transform actor)
    {
        if (id <= 0 || actor == null ||
            indexById.ContainsKey(id))
            return false;

        int index = entries.Count;
        entries.Add(new Entry { id = id, actor = actor });
        indexById.Add(id, index);
        return true;
    }

    public bool TryGet(int id, out Transform actor)
    {
        actor = null;

        if (!indexById.TryGetValue(id, out int index))
            return false;

        if (index < 0 || index >= entries.Count)
            return false;

        actor = entries[index].actor;
        return actor != null;
    }

    public bool Unregister(int id)
    {
        if (!indexById.TryGetValue(id, out int index))
            return false;

        int lastIndex = entries.Count - 1;

        // Giữ O(1) xóa bằng đổi chỗ phần tử cuối.
        if (index != lastIndex)
        {
            Entry moved = entries[lastIndex];
            entries[index] = moved;
            indexById[moved.id] = index;
        }

        entries.RemoveAt(lastIndex);
        indexById.Remove(id);
        return true;
    }

    public void ClearRegistry()
    {
        entries.Clear();
        indexById.Clear();
    }

    // Trong bản production, index duyệt phải được
    // quản lý bởi scheduler nếu có spawn/despawn giữa tick.
}
~~~

### Vì sao cách xóa này hợp với nhiều NPC?

- `List.RemoveAt(index)` ở giữa phải dịch các phần tử phía sau, chi phí `O(N)`.
- Swap-back gán phần tử cuối vào vị trí bị xóa, cập nhật Dictionary và RemoveAt cuối List, thời gian trung bình **O(1)**, trừ resize/rehash bất thường.
- Duyệt `entries` có locality tốt hơn duyệt cấu trúc nút liên kết.
- Lookup ID dùng Dictionary trung bình O(1).

**Đổi lại:** thứ tự `entries` thay đổi sau `Unregister`. Với inventory UI có thứ tự sắp xếp hoặc turn order combat, swap-back **không thể dùng vô điều kiện**. Ngoài ra, mọi actor phải **Register đúng một lần, Unregister khi despawn/pool release**, không dùng một ID đã tái sử dụng trong khi event cũ còn tham chiếu. `Transform` Unity đã bị Destroy có thể so null nhưng Dictionary vẫn giữ ID nếu không unregister; cần owner và cleanup.

**Định danh trong game không phải mã lưu game tự động:** một số runtime ID hay `GetInstanceID()` chỉ có ý nghĩa trong phiên chạy; nếu cần lưu/restore lâu dài, thiết kế **stable gameplay ID** riêng và kiểm collision.

## 8. Sắp xếp, ưu tiên và top-k theo đúng nhu cầu

### Trường hợp 1: chọn một item có deadline sớm nhất

Nếu chỉ có 6 tasks, duyệt List tìm thời hạn nhỏ nhất có `O(N)` và không cần heap. Nếu có 10.000 jobs với hàng nghìn lượt push/pop, binary heap có thể phù hợp:

| Tác vụ | List không sort | Sorted List | Binary heap |
| --- | --- | --- | --- |
| Thêm item | O(1) khấu hao | O(N) để giữ sorted | O(log N) |
| Tìm item có priority nhỏ nhất | O(N) | O(1) ở đầu | O(1) ở root |
| Lấy & xóa item ưu tiên nhất | O(N) + xóa | O(N) do dịch | O(log N) |
| Cập nhật priority item đang nằm trong cấu trúc | Cần quét/tìm | Có thể resort | Cần handle/index hoặc thêm bản ghi mới kèm version |

**Không mặc định `System.Collections.Generic.PriorityQueue<TElement,TPriority>` có sẵn trong mọi API Compatibility Level của Unity**; kiểm phiên bản .NET API thực tế trước khi dùng. Có thể dùng heap implementation đã kiểm thử hoặc một collection được dự án chấp nhận.

### Trường hợp 2: chỉ cần 5 item gần nhất

Sort toàn bộ 10.000 targets mỗi frame tốn `O(Nlog N)` và có thể tạo allocation nếu dùng LINQ `OrderBy(...).ToArray()`. Nếu chỉ cần **top-5**, cân nhắc:

- duyệt một lượt và giữ **mảng 5 ứng viên đã sắp**: khoảng `O(N×5)`, dễ hiểu khi `k=5`;
- max-heap kích thước k: `O(Nlog k)`;
- spatial filtering trước rồi chọn top-k trong số ứng viên.

**Đừng sort toàn bộ dữ liệu khi bài toán chỉ hỏi một phần tử nhỏ.** Nhưng với N=30, sort một lần khi mở bảng điểm có thể đủ đơn giản và nhanh.

### Trường hợp 3: cache dữ liệu sau sort

Đối với bảng item đứng yên hầu hết thời gian, sort **khi dữ liệu đổi** chứ không sort lại mỗi frame để render UI. Một `dirtyVersion`/event cập nhật có thể giảm chi phí mạnh hơn đổi thuật toán sort.

## 9. Data layout, GC và locality ảnh hưởng CPU thực

### 9.1. Dữ liệu liên tiếp so với đối tượng rải rác

Mô hình `MonoBehaviour[]` chứa 10.000 objects có thể khiến CPU đi qua nhiều tham chiếu và các component khác nhau. Nếu chỉ cần tính chuyển động bằng vị trí/vận tốc, dạng dữ liệu số thuần:

~~~csharp
// Minh họa kiểu dữ liệu cho thuật toán số,
// không phải mã Job đầy đủ.
public struct Motion2D
{
    public Vector2 position;
    public Vector2 velocity;
}
~~~

trong `Motion2D[]` hay `NativeArray<Motion2D>` có thể được duyệt liên tiếp, giảm indirection; nhưng còn chi phí **đồng bộ dữ liệu về Transform/Renderer/Physics**. Nếu 10 NPC, việc chép dữ liệu ra NativeArray mỗi frame có thể đắt hơn lợi ích xử lý.

### 9.2. Đừng tạo collection mới trong đường nóng

~~~csharp
// Không nên: cấp phát mảng/list mỗi lần tìm.
private Transform[] GetCandidatesEveryUpdate()
{
    return FindObjectsByType<Transform>(
        FindObjectsSortMode.None);
}
~~~

Ngoài chi phí gọi vào engine, mẫu còn tạo **một mảng kết quả mới**. Dùng cho công cụ, initialization hoặc thao tác hiếm; không làm baseline mặc định cho 600 NPC mỗi frame.

Ngược lại:

~~~csharp
// Danh sách được cấp một lần và tái sử dụng.
private readonly List<int> candidateIds = new List<int>(128);

private void BeginQuery()
{
    candidateIds.Clear();
    // Fill candidateIds rồi xử lý, tránh tạo list mới mỗi tick.
}
~~~

- `List.Clear` giữ capacity đã cấp (trừ khi bạn chủ động TrimExcess).
- `List.Add` vẫn có thể cấp phát khi vượt capacity; cần đo peak và tăng dự phòng hợp lý.
- `Dictionary`/`HashSet` cũng có chi phí resize/rehash nếu tăng số phần tử.
- `foreach` trên `List<T>` thường dùng struct enumerator và không nhất thiết cấp phát; **không áp kết luận “foreach luôn gây GC”** cho mọi collection. Tránh boxing qua interface, iterator/lambda closure/LINQ trong hot path khi Profiler chứng minh chúng tạo allocations.
- Một `UnityEngine.Object` đã bị Destroy có thể giữ managed wrapper; cache cần được invalidated. Đừng giữ Transform của scene cũ trong static dictionary qua scene unload.

Nguồn: [Unity 6 – Optimizing arrays](https://docs.unity.com/en-us/engine/6000.5/manual/scripting/optimization/performance-optimizing-code-managed-memory/arrays), [Optimizing managed memory](https://docs.unity.com/en-us/engine/6000.6/manual/scripting/optimization/performance-optimizing-code-managed-memory).

## 10. Khi nào cần Jobs, Burst và NativeCollections?

Dùng **C# Job System + Burst** khi đã thấy công việc số học nhiều, dữ liệu đủ lớn và có thể xử lý độc lập. Nó **không tự làm một thuật toán O(N²) trở thành O(N)**.

| Lựa chọn | Khi đáng thử | Điều phải tính thêm |
| --- | --- | --- |
| **Managed List/Dictionary + MonoBehaviour** | Tải nhỏ/vừa, logic có nhiều tương tác UnityEngine.Object. | Main-thread CPU, GC, cache. |
| **NativeArray<T> + IJobParallelFor + Burst** | Nhiều phép tính thuần dữ liệu, dễ chia thành các job độc lập. | Copy/sync, schedule/complete, dependency, Dispose, safety checks. |
| **NativeList<T>/NativeParallelHashMap<K,V>** | Cần container unmanaged trong Jobs/Burst (package Collections). | Allocator/lifetime, capacity, parallel write, API phiên bản package. |
| **DOTS/ECS** | Hàng nghìn entities có dữ liệu đồng nhất, cần data locality, batch/system scheduling. | Chi phí chuyển kiến trúc, bridging với GameObject/Animator/NavMesh/authoring. |

**Ba cảnh báo:**

1. `Dictionary<int,Transform>` managed và `UnityEngine.Transform` **không thể tự đưa nguyên vào Burst job**. Phải đưa dữ liệu **unmanaged** (ID, float2/float3, flags) vào container phù hợp.
2. Chuyển dữ liệu từ GameObject sang NativeArray rồi trả kết quả về Transform có thể trở thành điểm nghẽn mới khi N nhỏ.
3. Mỗi `NativeArray`/`NativeList` cấp phát theo Allocator cần **Dispose đúng vòng đời**, không dùng lại sau Dispose và không đọc buffer khi job vẫn đang ghi. Khi chạy `Schedule` và `Complete` liên tục trong cùng frame, overhead đồng bộ có thể xóa mất lợi ích song song.

Unity khuyên **đo bottleneck trước** rồi mới chọn giải pháp về data layout/DOTS. Không gắn nhãn “Jobify hết mọi Update” như best practice phổ quát.

Nguồn: [Unity Job System – Thread-safe types](https://docs.unity.cn/Documentation/Manual/job-system-native-container.html), [Unity C# và DOTS Performance Tips](https://learn.unity.com/article/c-and-dots-specific-performance-tips).

## 11. Benchmark đúng: đo thuật toán lẫn chi phí cập nhật index

### 11.1. Chọn các phép đo

| Marker/chỉ số | Câu hỏi |
| --- | --- |
| `Game.TargetIndex.FindLinear` | Quét tuyến tính thực sự mất bao lâu? |
| `Game.TargetIndex.FindGrid` | Grid query hết bao lâu, có bao gồm fallback sang linear không? |
| `Game.TargetIndex.Rebuild` | Tạo lại index mất bao lâu mỗi 0,2 giây? |
| **Q/s** và candidates/query | Index đang giảm **lượng công việc** hay chỉ thêm hash lookup? |
| **GC Alloc B/frame** | Buckets có tăng capacity/tạo key mới gây allocation? |
| **CPU p50/p95/p99** | Có giảm chi phí đều và hitch trong scene đông không? |
| **Memory retained/peak** | Bucket rỗng tích lũy qua nhiều vùng có vượt RAM không? |
| **Gameplay correctness** | Target nào được chọn, target di chuyển nhanh có bị bỏ sót? |

### 11.2. Benchmark các phương án công bằng

**Không chạy FindLinear và FindGrid liên tiếp trên cùng 600 NPC ở mỗi frame rồi so “cái nào nhẹ” bằng FPS tổng**: lúc đó bạn đang đo **cả hai**. Chạy các cấu hình riêng:

- **A – Linear 60 Hz:** 600 NPC, 400 targets; query 60 lần/giây mỗi NPC, `maintainGrid=false`.
- **B – Linear 10 Hz:** giữ cùng targets/logic, chỉ giảm cadence, `maintainGrid=false`.
- **C – Grid 10 Hz, rebuild 0,2 s:** `maintainGrid=true`, đếm cả `Rebuild` và query.
- **D – Physics2D query 10 Hz:** nếu gameplay thật cần Collider/layer filtering và không chỉ Transform positions.

Với mỗi phương án:

1. Dùng **cùng scene/seed, camera path, spawn counts, thiết bị và chất lượng render**.
2. Warm-up trước capture; đo số frame đủ lớn và chạy vài lượt để tránh nhiễu.
3. Chạy **Development Build, Profiler thông thường**, chỉ bật module cần thiết; không dùng **Deep Profile** để công bố FPS.
4. Báo cả **tổng CPU của hệ** (build + query + scheduling) chứ không chỉ thời gian một query thành công.
5. Xác nhận trên **release-like Player** để tránh kết luận dựa vào instrumentation.
6. Khi so D với C, đảm bảo luật mục tiêu/Collider giống nhau; nếu physics kiểm hình dạng vật thể mà grid chỉ kiểm tâm Transform, hai bài toán **không tương đương**.

### 11.3. Bảng số đo giả định để tập kết luận

| Phương án | Query + index p95 (ms/frame) | GC Alloc trong lúc chạy ổn định | Kết quả gameplay |
| --- | ---: | --- | --- |
| A – Linear 60 Hz | 7,0 ms | 0–64 B/frame | Đúng, nhưng chậm. |
| B – Linear 10 Hz | 1,4 ms | 0–64 B/frame | Có độ trễ tìm target 0,1 s. |
| C – Grid 10 Hz + rebuild 0,2 s | 0,5 ms | Có thể phát sinh khi mở bucket mới | Có nguy cơ stale index đến 0,2 s. |
| D – Physics2D query 10 Hz | 0,9 ms | Tùy buffer/overlap API | Phù hợp collision-based query hơn. |

**Số trong bảng là giả định hoàn toàn**, không phải benchmark Unity. Độ trễ ở B/C có thể không chấp nhận được cho combat; lúc đó dùng event/instant update cho đối tượng gần và ưu tiên critical, còn NPC xa dùng cadence thấp.

### 11.4. Làm sao nhận biết đã “tối ưu sai”?

- `FindGrid` nhanh hơn nhưng **số Enemy mất target** tăng vì target chạy nhanh qua cell.
- CPU sense giảm nhưng `SetDestination`/physics/collider queries tăng và p95 tổng không đổi.
- Dictionary giảm lookup thời gian, nhưng memory tăng qua mỗi lần scene unload.
- Sort list ít hơn nhưng UI hiển thị sai thứ tự vì một index được invalidated.
- Burst job chạy nhanh nhưng main thread `JobHandle.Complete` chờ lâu, khung hình vẫn giật.
- Trên desktop nhanh, Android GPU-bound nên FPS không đổi; tối ưu CPU không làm giảm GPU cost tự động.

**Một cải thiện đúng phải đồng thời đạt: đúng chức năng, đủ tài nguyên, cải thiện chỉ số liên quan trên thiết bị đích.**

## 12. Ma trận kiểm thử thuật toán và data structure

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **A01** | N=0 và targets=null. | Query trả null/không throw. |
| **A02** | N=1, target nằm trong/ngoài radius. | Linear và Grid trả cùng kết quả hợp lệ. |
| **A03** | Negative coordinates gần (−0,1;0). | FloorToInt đưa vào ô âm đúng. |
| **A04** | Hai target cùng khoảng cách. | Có tie-break policy nếu gameplay cần deterministic. |
| **A05** | 400 targets phân bố đều. | Grid lọc ứng viên hợp lý và được đo build cost. |
| **A06** | 400 targets dồn một ô. | Không giả định grid luôn nhanh; fallback/chọn phương án khác. |
| **A07** | Targets di chuyển vượt ô giữa hai rebuild. | Phát hiện sai lệch/stale theo policy, không dùng cho hit authoritative. |
| **A08** | Despawn/Pool Release/Respawn. | Không giữ stale Transform/ID; register/unregister rõ. |
| **A09** | Radius rất lớn với nhiều ô rỗng. | Grid fallback linear theo giới hạn, không quét vô hạn. |
| **A10** | Grid đã qua 20 vùng scene khác nhau. | Memory bucket không tăng vô hạn; policy cleanup/chunk. |
| **A11** | Registry xóa phần tử đầu/giữa/cuối. | ID→index vẫn đúng sau swap-back. |
| **A12** | Registry Register ID trùng. | Bị từ chối, không làm hỏng danh sách. |
| **A13** | Actor bị Destroy mà chưa Unregister. | Xác định owner phải cleanup; lookup không trả object usable. |
| **A14** | Inventory UI cần giữ thứ tự. | Không dùng swap-back làm đổi thứ tự ngoài ý muốn. |
| **A15** | 600 NPC × 400 targets × 10/60 Hz. | Đo Q/s, candidate counts, CPU/GC, không dùng phỏng đoán thay kết quả. |
| **A16** | Graphics/physics khác nhau theo device. | Báo CPU/gameplay đúng trên Android và PC riêng biệt. |
| **A17** | NativeArray/Burst job khi thử. | Đọc/ghi data đúng job dependency, Dispose, không chờ Complete quá lâu. |
| **A18** | So build Dev và release-like. | Giữ kiểm thử correctness, đo p95 thực, không dùng Deep Profile chốt FPS. |

**Khi một ca chưa chạy được trên thiết bị**, ghi `BLOCKED` hoặc `NOT APPLICABLE` với lý do thay vì khai PASS. Các tình huống A07/A10 là **thử giới hạn** để phát hiện điểm yếu của chỉ mục mẫu, không phải lời hứa rằng mã demo đã xử lý tất cả.

## 13. Bài thực hành: chọn giải pháp cho 600 NPC và 400 targets

### Dữ kiện

Một game hành động Unity 2D có:

- Scene `SCN_Arena600` với **600 NPC**, **400 target transforms**, vùng chơi gần **100×100 world units**.
- NPC chỉ cần **một target gần nhất trong bán kính 8 units** để chọn hướng di chuyển. Tấn công/đòn trúng vẫn được xác nhận bởi physics/combat system khác.
- Một số target **di chuyển**; phần lớn có thể spawn/despawn trong combat và qua object pool.
- Cách A query **60 Hz**, cách B và C **10 Hz**; C dùng `TargetLookup2D` với `cellSize=8`, `rebuildSeconds=0,2`.
- NPC cần phản ứng khẩn cấp với damage/player proximity theo event, **không chờ 0,2 s** cho tác vụ gameplay quan trọng.
- Có một registry Actor riêng dùng `ActorRegistry` cho ID lookup và spawn/despawn; danh sách không cần thứ tự ổn định.
- Môi trường dự kiến: Unity 6, 60 FPS, mục tiêu lý thuyết **16,67 ms/frame**; dùng PC và Android nếu có.
- **Không có số liệu FPS, frame time hoặc bộ nhớ thực đo**; người học phải thu bằng Profiler.

### Nhiệm vụ

1. Mô tả workload: `N=400`, `A=600`, `Q mỗi NPC = 60/10 Hz`, tần suất spawn/despawn và vận tốc target.
2. Tính số lần so khoảng cách/giây cho Linear 60 Hz và 10 Hz; giải thích sự khác biệt giữa **lượt so** và CPU ms thực tế.
3. Thiết lập `TargetLookup2D`; điền mảng targets, gắn markers, tạo một scheduler gọi FindNearestGrid ở 10 Hz cho mỗi NPC.
4. Test phương án A/B/C riêng; tắt script đo không liên quan giữa các run.
5. Tính dự đoán ứng viên mỗi query nếu targets phân bố đều với cellSize 8; sau đó thử **dồn 400 targets vào vài ô** để quan sát sai lệch dự đoán.
6. Chọn 5 targets di chuyển qua biên ô trong dưới 0,2 giây; ghi chính xác khi nào Grid trả kết quả khác Linear và đề xuất policy sửa.
7. Spawn/despawn 50 targets liên tục; thay mảng hoặc register/unregister đúng owner; kiểm target đã Destroy không còn được chọn.
8. Dùng `ActorRegistry` register 600 NPC IDs; thử xóa ID đầu/giữa/cuối và tra lại bằng Dictionary; không dựa vào thứ tự List cũ.
9. Với Inventory 20 item, thử so tuyến tính và Dictionary; nêu vì sao giải pháp nhanh hơn **có thể không đáng chi phí phức tạp**.
10. Nếu game dùng Collider2D, thử `Physics2D.OverlapCircle` với reusable result List/layer filter; so semantics của phép query với Spatial grid.
11. Đo CPU p50/p95/p99, `FindLinear/FindGrid/Rebuild`, GC Alloc và memory sau vài vòng scene.
12. Nếu làm thử Burst/Jobs, ghi cả thời gian copy Transform→Native, Schedule/Complete, memory và correctness.
13. Lập bảng PASS/FAIL/BLOCKED cho A01–A18; chọn giải pháp cuối dựa trên **kết quả đo và luật gameplay**, không chọn theo Big-O một mình.

### Tự đối chiếu

- 600×400×60 = **14.400.000** lượt xét/giây; 600×400×10 = **2.400.000** lượt xét/giây.
- Với density giả định 400/156≈2,56 targets/ô, 9 ô có khoảng **23 candidates/query**; đó chỉ là **kỳ vọng xấp xỉ khi phân bố đều**.
- Lúc 10 Hz, 600×23×10 ≈ **138.000** lượt xét ứng viên/giây, **chưa tính** hash/buckets/index build, không phải tốc độ CPU đã đo.
- Khi target di chuyển giữa rebuild, grid cũ có thể sai; không dùng nó để ra quyết định sát thương.
- `Dictionary<int,int>` tăng tốc ID lookup nhưng **không** trả ngay nearest spatial target.
- Swap-back giúp xóa trong registry nhanh, nhưng thay đổi thứ tự List; inventory UI có thứ tự không được dùng bừa.
- NativeArray/Burst có chi phí chuyển dữ liệu và lifetime, không bảo đảm nhanh hơn với workload nhỏ.
- Kết quả đúng phải gồm **cả gameplay, CPU p95 và memory** trên thiết bị thực.

## 14. Checklist trước khi thay thuật toán production

- [ ] Biết số phần tử, tần suất query, update rate và peak concurrent count của scene thật.
- [ ] Có baseline CPU/GC trên Player build và xác nhận không phải GPU-bound.
- [ ] Chọn cấu trúc theo loại truy vấn: ID, membership, thứ tự, priority, không gian.
- [ ] Đã tính chi phí tạo/cập nhật chỉ mục, không chỉ query time.
- [ ] Dữ liệu nhỏ không bị phức tạp hóa khi linear scan đã đủ.
- [ ] Có test 0 phần tử, một phần tử, nhiều phần tử, duplicate và destroyed object.
- [ ] Spatial index xử lý tọa độ âm, bán kính lớn, vùng dồn cụm, di chuyển qua cell.
- [ ] Không dùng spatial cache chậm để xác thực physics/hit quan trọng.
- [ ] Cập nhật cache khi spawn/despawn, pooling và scene unload; không giữ stale Unity refs.
- [ ] Mảng/List/Dictionary đã tránh tạo mới/resize không cần thiết trong hot path.
- [ ] Không coi Big-O là mili giây; ProfilerMarker có tên rõ, đo query + rebuild + scheduling.
- [ ] Không dùng Deep Profiling để so FPS sản phẩm; đo dev và xác nhận release-like.
- [ ] Có luật tie-break nếu AI/gameplay cần deterministic.
- [ ] Với Jobs/Burst, có kế hoạch sync, dependency, Dispose và bridge dữ liệu.
- [ ] Các ca regression bao gồm cả NPC đông, inventory nhỏ, mất target và chuyển scene.
- [ ] Quyết định cuối cùng được giải thích bằng **khối lượng thực, chi phí đo và tính đúng**.

## 15. Kết luận và tài liệu tham khảo

**Thuật toán tốt nhất là thuật toán phù hợp truy vấn và tần suất thực tế, không phải cấu trúc có Big-O đẹp nhất trong sách.** Một vòng duyệt Array/List có thể thắng Dictionary cho dữ liệu nhỏ. Dictionary/HashSet hữu ích với nhiều tra cứu khóa/membership; heap phù hợp xử lý deadline; uniform grid có thể giảm số ứng viên truy vấn lân cận nhưng cần cập nhật index đúng; Physics2D broadphase thường phù hợp hơn grid tự viết khi câu hỏi thực sự là giao cắt Collider; Jobs/Burst chỉ phát huy khi dữ liệu thuần và đủ lớn để bù chi phí scheduling.

**Nguồn Unity chính thức và học liệu:**

1. [Unity Learn – General C# and DOTS-specific performance tips (2026)](https://learn.unity.com/article/c-and-dots-specific-performance-tips) — chọn bottleneck từ số đo thực, xem xét data layout và DOTS.
2. [Unity 6 – Optimizing managed memory](https://docs.unity.com/en-us/engine/6000.6/manual/scripting/optimization/performance-optimizing-code-managed-memory) — cấp phát, collection và GC.
3. [Unity 6 – Optimizing arrays](https://docs.unity.com/en-us/engine/6000.5/manual/scripting/optimization/performance-optimizing-code-managed-memory/arrays) — reuse array/buffer và tránh mảng mới mỗi frame.
4. [Unity 6 – Garbage Collector](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/performance-memory/managed-memory/garbage-collector) — các yếu tố gây GC Alloc và hitch.
5. [Unity 6 – Reusable objects / pooling](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory/optimizing-code-managed-memory/reusable-code) — ObjectPool, List/Dictionary reuse và lifecycle.
6. [Unity 6 – Physics2D.OverlapCircle](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/physics2d/overlapcircle) — ContactFilter2D, List/Array kết quả tái sử dụng.
7. [Unity Job System – Thread-safe NativeContainers](https://docs.unity.cn/Documentation/Manual/job-system-native-container.html) — NativeArray, unmanaged data và job safety.
8. [Unity 6 – ProfilerMarker](https://docs.unity.com/en-us/engine/6000.0/script-reference/unity/profiling/profilermarker) — custom sample và API Auto().
9. [Unity 6 – Profiler](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/introduction) — CPU Usage, frame time và GC.
10. [Unity – Profile Analyzer](https://unity.com/how-to/optimize-your-game-unity-profile-analyzer) — so A/B nhiều frame và đánh giá phân phối.
11. [Unity 6 – Managed memory overview](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/managed-memory) — managed heap/GC trong Mono và IL2CPP.

> **Phạm vi:** mã minh họa viết cho Unity 6 với MonoBehaviour và C#; chưa được biên dịch hoặc chạy Player ở bước tạo nội dung. Các số liệu về lượt so sánh, candidate density và CPU trong bảng là **mô hình/giả định**, không phải kết quả Profiler; API và package Unity.Collections/Jobs cần đối chiếu đúng phiên bản project. Vòng Content QA học thuật chuyên sâu thuộc STEP 6.
