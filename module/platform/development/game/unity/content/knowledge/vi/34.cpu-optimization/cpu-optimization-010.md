# Đo lại và kiểm tra tính đúng sau từng thay đổi

> **Chương:** Tối ưu CPU  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập **baseline** CPU có khả năng lặp lại trước khi tối ưu một hệ thống Unity.
2. Phân biệt **CPU frame time, Main Thread, Render Thread, GC Alloc, GC spike và GPU frame time**; đọc đúng số liệu trung vị và phân vị 95 (P95).
3. Tổ chức chu trình **đo → giả thuyết → sửa một biến → xác minh hành vi → đo lại → quyết định giữ/hoàn nguyên**.
4. Dùng `ProfilerMarker` để tìm một đoạn code trong Unity Profiler; hiểu giới hạn của microbenchmark và Deep Profile.
5. So sánh hai cách truy vấn kẻ địch trong vùng bán kính, bảo đảm kết quả trả về đúng danh sách và thứ tự trước/sau tối ưu.
6. Viết NUnit Edit Mode test cho dữ liệu biên, dùng Play Mode/scene để kiểm tra hành vi khi MonoBehaviour thực sự chạy.
7. Đánh giá cải thiện trên **player build và thiết bị đích**, ghi điều kiện đo và không hi sinh tính đúng để đổi lấy FPS.

## 1. Tối ưu CPU không kết thúc khi code chạy nhanh hơn

Một thay đổi có thể giảm thời gian `Update` nhưng vô tình:

- Bỏ sót kẻ địch ở đúng mép vùng phát hiện.
- Đổi thứ tự danh sách mục tiêu làm AI chọn nhầm người.
- Giữ cache của prefab cũ sau khi đổi scene.
- Tiết kiệm CPU nhưng tạo thêm bộ nhớ, khiến **GC spike** xuất hiện vài phút sau.
- Làm CPU nhanh hơn song **GPU vẫn là nút thắt**, nên FPS thực tế không tăng.

Vì vậy, **“đã tối ưu” = hành vi còn đúng + số đo cải thiện đủ rõ + kết quả lặp lại được**. Một kết quả đẹp ở một frame Editor chưa đủ để chấp nhận thay đổi.

```mermaid
flowchart TD
    A[Xác định kịch bản và mục tiêu] --> B[Baseline: profile nhiều frame]
    B --> C[Đặt giả thuyết về CPU / GC]
    C --> D[Thay đúng một yếu tố]
    D --> E[Kiểm thử tính đúng và các ca biên]
    E -->|Sai| F[Hoàn nguyên / sửa và test lại]
    E -->|Đúng| G[Đo lại cùng điều kiện]
    G --> H{Lợi ích vượt nhiễu và không tăng chi phí khác?}
    H -->|Không| F
    H -->|Có| I[Ghi kết quả và giữ thay đổi]
    F --> C
```

### Định nghĩa “đúng” trước khi tối ưu

Với hệ AI, kết quả đúng không chỉ là số lượng kẻ địch. Nó có thể bao gồm **đúng ID, đúng thứ tự, đúng ngưỡng khoảng cách, không lặp mục tiêu, không bỏ sót đối tượng bị vô hiệu hóa**, cùng kết quả gameplay khi nhiều hệ cùng cập nhật.

Với hệ lưu tiến trình, “đúng” còn là không mất dữ liệu; với UI là đúng trạng thái và pointer; với physics là không bỏ trigger/collision. **Hợp đồng chức năng** phải được ghi trước khi thay thuật toán. Nếu thiết kế muốn đổi hành vi, đó là một thay đổi gameplay riêng, không nên giấu trong PR chỉ có nhãn “performance”.

## 2. Chọn đúng số liệu CPU

| Chỉ số | Đơn vị | Ý nghĩa | Cạm bẫy |
| --- | --- | --- | --- |
| **CPU frame time** | ms/frame | Thời gian CPU cần cho một frame theo công cụ đo và cách tổng hợp. | Không đồng nghĩa GPU time; thread chờ có thể chiếm nhiều thời gian biểu kiến. |
| **Main Thread** | ms/frame | Công việc script, physics, animation, player loop và những phần chạy trên main thread. | Không thể cộng thẳng mọi thread rồi gọi là tổng frame. |
| **Render Thread / Job Workers** | ms/frame | Phần CPU chuẩn bị render và công việc song song. | Một thread chờ không chứng minh nó đang làm việc hữu ích. |
| **GC Alloc** | byte/frame hoặc byte trong marker | Bộ nhớ managed cấp phát từ C# trong khoảng đo. | 0 byte GC Alloc không có nghĩa 0 native allocation hoặc 0 CPU work. |
| **GC.Collect / GC spike** | ms/lần hoặc timeline | Chi phí thu gom managed memory, thường gây giật hình. | Một frame không GC chưa chứng minh không tạo rác ở các frame trước. |
| **GPU frame time** | ms/frame | Thời gian GPU xử lý công việc khi nền tảng hỗ trợ đo. | CPU tối ưu không nhất thiết tăng FPS nếu GPU đang chặn. |
| **P50 / P95 frame time** | ms | Trung vị và mức mà khoảng 95% mẫu không vượt quá. | Trung bình thấp vẫn có thể che một số frame rất chậm. |

Với mục tiêu **60 FPS**, ngân sách một frame khoảng **16,67 ms**; với **30 FPS**, khoảng **33,33 ms**. Đây là ngân sách toàn khung hình, **không phải** 16,67 ms dành riêng cho `Update` hoặc main thread.

\[
t_{\mathrm{frame}}\text{ (ms)}=\frac{1000}{\mathrm{FPS}}.
\]

**Không đánh đồng:** nếu công cụ báo Main Thread 11 ms, GPU 19 ms và game quanh 52 FPS, việc giảm script từ 11 ms xuống 8 ms có thể chưa làm FPS tăng vì GPU vẫn mất khoảng 19 ms. Ngược lại, CPU có thể đang chờ VSync/Present, làm một vùng thời gian chờ trông lớn mà không phải là CPU bottleneck thật.

### Chọn công cụ

- **Unity Profiler (CPU Usage, Timeline/Hierarchy):** tìm marker nặng, số lần gọi, GC Alloc và thread đang làm việc/chờ.
- **ProfilerMarker:** tự đặt tên cho đoạn code gameplay; so cùng marker trong trước/sau.
- **ProfilerRecorder** (nếu phiên bản hỗ trợ): lấy counters/markers theo API để tự động hóa đo; phải kiểm tra tên, đơn vị và tính khả dụng của counter ở phiên bản/nền tảng cụ thể.
- **Memory Profiler / GC allocations:** phân tích nguồn cấp phát; CPU Profiler có thể hiển thị managed allocation theo frame/sample.
- **Profile Analyzer hoặc công cụ thống kê:** so nhiều frame và phân phối; số liệu có ý nghĩa hơn một ảnh chụp đơn lẻ.

**Deep Profile** hữu ích khi cần tìm lời gọi lồng nhau nhưng tăng overhead đáng kể; **không dùng mẫu đo thời gian Deep Profile để kết luận cải thiện bao nhiêu ms**. Tương tự, Editor có thể tạo thêm CPU/GC cho Inspector, Scene View, gizmos và scripts Editor; kiểm thử bản **Development Build** (kèm profiler khi cần) và bản phát hành đại diện trên thiết bị đích.

## 3. Cố định điều kiện trước/sau

Một phép so sánh hợp lệ phải giữ đủ điều kiện để **sự khác biệt đáng tin là do thay đổi code**.

| Điều kiện | Cần ghi hoặc giữ nguyên |
| --- | --- |
| **Mã và build** | Commit/nhánh A và B, Unity version, scripting backend (Mono/IL2CPP), Development Build, compiler optimization. |
| **Scene / gameplay** | Cùng map, số NPC, vị trí Camera/Player, đường di chuyển AI, thời gian từ lúc vào scene. |
| **Chất lượng hình ảnh** | Resolution, target FPS, VSync, URP/HDRP/Built-in asset, shadow, post-processing. |
| **Thiết bị** | Model, OS, power mode, mức pin, nhiệt độ, tiến trình nền, nguồn sạc nếu ảnh hưởng nhiệt. |
| **Trạng thái chạy** | Warm-up, shader/asset loading, lần GC đầu tiên, pool đã được khởi tạo. |
| **Khoảng đo** | Cùng số frame, cùng thời điểm gameplay và cách lấy P50/P95/GC. |
| **Công cụ** | Profiler có attach hay không, Deep Profile bật/tắt, mức instrumentation giống nhau. |

**Đề xuất thực hành:** ít nhất một lượt làm nóng, sau đó lấy **vài trăm frame** cho mỗi biến thể trong tình huống lặp lại; đo nhiều lượt độc lập, xen kẽ A/B nếu nhiệt độ và hệ điều hành làm lệch dần theo thời gian. Số frame tối ưu thực tế tùy game và độ biến động, không có một con số cố định hợp lệ cho mọi bài đo.

### Một bảng kết quả có ích

| Kịch bản | Main Thread P50 | Main Thread P95 | GC Alloc/frame | Kiểm thử |
| --- | ---: | ---: | ---: | --- |
| A – Baseline | *Điền số thực đo* | *Điền số thực đo* | *Điền số thực đo* | Đã chạy bộ test gốc. |
| B – Optimized | *Điền số thực đo* | *Điền số thực đo* | *Điền số thực đo* | Bộ test cũ và ca biên đều đạt. |

Ghi **đơn vị** và **điều kiện** cạnh bảng. Không nên báo “CPU giảm 30%” nếu mới chỉ có hai snapshot profiler ở hai scene, hay lấy lượng GC Alloc của một marker rồi nhầm thành GC Alloc **toàn frame**.

## 4. Ví dụ xuyên suốt: tìm kẻ địch gần nhân vật

Giả sử game 2D/3D dùng một bước truy vấn các vị trí mục tiêu để phát hiện ai nằm trong bán kính. Dữ liệu đầu vào là **danh sách Vector2** theo thứ tự cố định. Đầu ra là các **chỉ số phần tử** thỏa điều kiện; thứ tự đầu ra giữ nguyên thứ tự đầu vào, không tự sắp theo khoảng cách.

**Hợp đồng cần giữ trước và sau:**

- Mục tiêu có khoảng cách **nhỏ hơn hoặc bằng** `radius` đều được nhận.
- Trả về **chỉ số theo đúng thứ tự** xuất hiện trong danh sách, kể cả khi hai mục tiêu cùng vị trí.
- `radius = 0` chỉ nhận mục tiêu trùng vị trí tâm.
- `radius < 0`, `NaN`, `Infinity` hoặc danh sách `null` bị từ chối với ngoại lệ rõ ràng.
- Dữ liệu vị trí trong ví dụ được giả định là **giá trị float hữu hạn ở tọa độ thế giới bình thường**; nếu dự án chấp nhận vị trí cực lớn/không hữu hạn phải đặt quy tắc riêng.

Trước tối ưu, mỗi lần quét tạo một `List<int>` mới và dùng căn bậc hai qua `Vector2.Distance`. Sau tối ưu, phép kiểm tra sử dụng **khoảng cách bình phương** và **List tái sử dụng**.

| Thành phần | Baseline | Optimized |
| --- | --- | --- |
| Kiểm tra khoảng cách | `Vector2.Distance(a, b) <= radius` | `(a - b).sqrMagnitude <= radius * radius` |
| Kết quả | `new List<int>()` mỗi lượt | `results.Clear()` trên list có sẵn |
| Thứ tự kết quả | Theo thứ tự đầu vào | **Phải giữ giống hệt** |
| Vùng biên | Có thể khác một chút khi float làm tròn | **Phải kiểm tra** ở trường hợp sát bán kính |
| Cấp phát managed | Có List và buffer khi tăng capacity | Có thể 0 B sau warm-up nếu capacity đủ, ngoài chi phí của caller |

**Cảnh báo về số thực:** căn bậc hai và so bình phương có sai khác làm tròn tại một số giá trị **rất sát ngưỡng**. Vì vậy, “tối ưu đúng” không thể chỉ chứng minh bằng công thức đại số trong trường hợp float. Cần test các điểm biên có ý nghĩa cho gameplay và xác định rõ dung sai; nếu lựa chọn mục tiêu ở ranh giới cực nhạy, không tự thay thuật toán khi chưa xử lý được điều này.

## 5. C# hai biến thể và phạm vi tính đúng

Tạo **`NearbyTargetQuery.cs`** trong assembly runtime. Hai hàm có cùng hợp đồng đầu vào, nhưng khác chính sách sở hữu bộ nhớ đầu ra:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public static class NearbyTargetQuery
{
    // Baseline: mỗi lần gọi tạo List mới.
    public static List<int> FindBaseline(
        IReadOnlyList<Vector2> points, Vector2 center, float radius)
    {
        Validate(points, radius);
        var indices = new List<int>();

        for (int i = 0; i < points.Count; i++)
        {
            if (Vector2.Distance(points[i], center) <= radius)
                indices.Add(i);
        }

        return indices;
    }

    // Optimized: caller sở hữu và tái sử dụng List.
    public static void FillOptimized(
        IReadOnlyList<Vector2> points, Vector2 center,
        float radius, List<int> results)
    {
        Validate(points, radius);
        if (results == null)
            throw new ArgumentNullException(nameof(results));

        results.Clear();
        float radiusSquared = radius * radius;

        for (int i = 0; i < points.Count; i++)
        {
            Vector2 displacement = points[i] - center;
            if (displacement.sqrMagnitude <= radiusSquared)
                results.Add(i);
        }
    }

    private static void Validate(
        IReadOnlyList<Vector2> points, float radius)
    {
        if (points == null)
            throw new ArgumentNullException(nameof(points));
        if (radius < 0f ||
            float.IsNaN(radius) ||
            float.IsInfinity(radius))
            throw new ArgumentOutOfRangeException(nameof(radius));
    }
}
```

### Vì sao tối ưu này có thể cải thiện CPU?

1. Kiểm tra `sqrMagnitude <= radiusSquared` tránh căn bậc hai trên từng mục tiêu. Tác dụng thực tế tùy số lượng mục tiêu, compiler/JIT/IL2CPP và CPU của nền tảng.
2. `results.Clear()` thường chỉ đặt `Count` về 0, giữ **capacity** bên trong. Nếu capacity đã đủ, lượt quét không phải tạo `List` hoặc cấp phát mảng mới.
3. Trên các lượt quét nhiều lần, giảm cấp phát nhỏ có thể giảm áp lực GC. Tuy nhiên, việc quét toàn bộ \(N\) mục tiêu vẫn là **O(N)**; tối ưu này không giải quyết bài toán số lượng mục tiêu quá lớn như spatial partitioning.

### Những lỗi cần tránh khi đưa vào gameplay

- **Không return cache dùng chung cho nhiều hệ** nếu hệ khác có thể `Clear`/ghi nó trong lúc một consumer còn đang đọc. Trong mẫu, caller sở hữu `results` và phải dùng nó xong trước lần ghi tiếp.
- Nếu danh sách mục tiêu thay đổi thứ tự khi enemy spawn/despawn, các **index** cũng thay; gameplay có thể cần **ID ổn định** hoặc danh sách reference tương ứng.
- Nếu `points.Count` tăng vượt capacity, `List` **vẫn có thể cấp phát** để mở rộng. Đặt capacity phù hợp sau khi profiling; không cần mặc định giữ một mảng rất lớn trên mọi nhân vật.
- Truy vấn `Vector2` thuần **không kiểm tra vật cản/line of sight, tag, collider, NavMesh**. Nếu hệ AI cũ có các bước lọc đó, phiên bản mới phải giữ đủ các bước; bài này chỉ tối ưu **đúng phần truy vấn bán kính**.
- Không tùy tiện thay `Vector2.Distance` bằng biểu thức khác trên tọa độ NaN/Infinity hoặc cực lớn; khi cần tính đúng trong các miền dữ liệu ấy, xác định một hợp đồng số học phù hợp và test riêng.

## 6. Đánh dấu công việc CPU bằng `ProfilerMarker`

Để so riêng đoạn quét trong một scene kiểm thử, tạo **`NearbyQueryScenario.cs`**. Script sinh một tập điểm **cố định từ seed riêng**, lặp một số truy vấn ở mỗi frame và đặt marker tách hai biến thể.

```csharp
using System;
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

[DisallowMultipleComponent]
public sealed class NearbyQueryScenario : MonoBehaviour
{
    public enum Variant
    {
        Baseline,
        Optimized
    }

    [SerializeField] private Variant variant = Variant.Baseline;
    [SerializeField, Min(1)] private int targetCount = 512;
    [SerializeField, Min(1)] private int scansPerFrame = 16;
    [SerializeField, Min(0f)] private float radius = 25f;

    private static readonly ProfilerMarker BaselineMarker =
        new ProfilerMarker("AI.Nearby.Baseline");
    private static readonly ProfilerMarker OptimizedMarker =
        new ProfilerMarker("AI.Nearby.Optimized");

    private Vector2[] positions;
    private List<int> scratch;
    private readonly Vector2 center = Vector2.zero;

    public int LastHitSum { get; private set; }

    private void Awake()
    {
        // System.Random cục bộ: không đổi trạng thái Random gameplay.
        var random = new System.Random(2026);
        positions = new Vector2[Mathf.Max(1, targetCount)];

        for (int i = 0; i < positions.Length; i++)
        {
            float x = (float)(random.NextDouble() * 200.0 - 100.0);
            float y = (float)(random.NextDouble() * 200.0 - 100.0);
            positions[i] = new Vector2(x, y);
        }

        // Cấp phát trước một lần để biến thể tối ưu có thể tái sử dụng.
        scratch = new List<int>(positions.Length);
    }

    public void UseBaseline() => variant = Variant.Baseline;
    public void UseOptimized() => variant = Variant.Optimized;

    private void Update()
    {
        int sum = 0;

        if (variant == Variant.Baseline)
        {
            using (BaselineMarker.Auto())
            {
                for (int i = 0; i < scansPerFrame; i++)
                    sum += NearbyTargetQuery
                        .FindBaseline(positions, center, radius).Count;
            }
        }
        else
        {
            using (OptimizedMarker.Auto())
            {
                for (int i = 0; i < scansPerFrame; i++)
                {
                    NearbyTargetQuery.FillOptimized(
                        positions, center, radius, scratch);
                    sum += scratch.Count;
                }
            }
        }

        LastHitSum = sum;
    }
}
```

**Thiết lập:** tạo một GameObject rỗng, gắn component, giữ `targetCount = 512`, `scansPerFrame = 16`, `radius = 25`. Trong CPU Profiler, tìm hai marker `AI.Nearby.Baseline` hoặc `AI.Nearby.Optimized` tùy biến thể đang bật. Có thể dùng UI Button gọi `UseBaseline`/`UseOptimized` hoặc đổi `variant` trong Inspector lúc Play Mode.

**Kịch bản nhân tạo này không phải benchmark toàn game.** Nó không bao gồm `Transform`, Animator, physics, pathfinding, camera hay các hệ AI khác. Mục đích là kiểm chứng **đúng một thay đổi trong vùng đo tách biệt**. Việc sinh điểm và cấp phát `scratch` nằm trong `Awake`, ngoài marker, nhưng vẫn có chi phí khởi tạo và bộ nhớ; cần tính đến nó nếu ứng dụng liên tục spawn/despawn rất nhiều detector.

Khi đo **toàn frame**, nên chạy A và B trong **các lượt đo riêng** nhưng cùng scene, chờ ổn định sau khi chuyển variant. Nếu cần so đo thời gian một hàm rất nhỏ, lặp nó trong một đoạn có marker như ví dụ để tín hiệu đủ lớn; **không** dùng một số liệu microbenchmark thay thế các kết quả CPU/GPU của gameplay thật.

## 7. NUnit: chứng minh hai phiên bản trả cùng kết quả

Những bài kiểm thử về **thuật toán thuần** nên chạy nhanh trong **Edit Mode**. Tạo test assembly có tham chiếu runtime assembly chứa `NearbyTargetQuery`, rồi thêm **`NearbyTargetQueryTests.cs`**:

```csharp
using System;
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;

public sealed class NearbyTargetQueryTests
{
    [Test]
    public void Boundary_Included_OrderAndDuplicatesPreserved()
    {
        Vector2[] points =
        {
            new Vector2(3f, 4f),     // Khoảng cách đúng bằng 5.
            new Vector2(5.001f, 0f), // Ngoài vùng.
            new Vector2(-3f, -4f),   // Cũng đúng bằng 5.
            Vector2.zero,            // Ngay tại tâm.
            new Vector2(6f, 0f)      // Ngoài vùng.
        };

        List<int> baseline =
            NearbyTargetQuery.FindBaseline(points, Vector2.zero, 5f);
        var optimized = new List<int>(points.Length);
        NearbyTargetQuery.FillOptimized(
            points, Vector2.zero, 5f, optimized);

        CollectionAssert.AreEqual(new[] { 0, 2, 3 }, baseline);
        CollectionAssert.AreEqual(baseline, optimized);
    }

    [Test]
    public void ZeroRadius_ReturnsOnlySamePosition()
    {
        Vector2 center = new Vector2(1f, 2f);
        Vector2[] points = { center, new Vector2(1f, 2.01f), center };
        var reusable = new List<int>(points.Length);

        NearbyTargetQuery.FillOptimized(points, center, 0f, reusable);
        CollectionAssert.AreEqual(new[] { 0, 2 }, reusable);
    }

    [Test]
    public void ReusingList_DoesNotRetainPreviousResults()
    {
        Vector2[] points =
        {
            new Vector2(1f, 0f),
            new Vector2(3f, 0f),
            new Vector2(9f, 0f)
        };
        var reusable = new List<int>(points.Length);

        NearbyTargetQuery.FillOptimized(
            points, Vector2.zero, 10f, reusable);
        CollectionAssert.AreEqual(new[] { 0, 1, 2 }, reusable);

        NearbyTargetQuery.FillOptimized(
            points, Vector2.zero, 2f, reusable);
        CollectionAssert.AreEqual(new[] { 0 }, reusable);
    }

    [Test]
    public void InvalidRadius_IsRejected()
    {
        Vector2[] points = { Vector2.zero };

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            NearbyTargetQuery.FindBaseline(points, Vector2.zero, -1f));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            NearbyTargetQuery.FillOptimized(
                points, Vector2.zero, float.NaN, new List<int>()));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            NearbyTargetQuery.FindBaseline(
                points, Vector2.zero, float.PositiveInfinity));
    }

    [Test]
    public void SeededSample_MatchesBaselineForCommonWorldValues()
    {
        var random = new System.Random(42);
        var points = new Vector2[128];
        var optimized = new List<int>(points.Length);

        for (int trial = 0; trial < 100; trial++)
        {
            for (int i = 0; i < points.Length; i++)
            {
                points[i] = new Vector2(
                    (float)(random.NextDouble() * 80 - 40),
                    (float)(random.NextDouble() * 80 - 40));
            }

            Vector2 center = new Vector2(
                (float)(random.NextDouble() * 20 - 10),
                (float)(random.NextDouble() * 20 - 10));
            float radius = (float)(random.NextDouble() * 30);

            List<int> baseline =
                NearbyTargetQuery.FindBaseline(points, center, radius);
            NearbyTargetQuery.FillOptimized(
                points, center, radius, optimized);

            CollectionAssert.AreEqual(
                baseline, optimized, $"Khác nhau ở trial {trial}");
        }
    }
}
```

**Những gì test này chứng minh:** với dữ kiện hữu hạn, tâm/bán kính hợp lệ và các điểm biên đã nêu, hai hàm giữ **thứ tự và nội dung chỉ số**; list tối ưu không còn kết quả của lượt trước.

**Những gì test này chưa chứng minh:** mọi cặp `float` sát ranh giới đều giống bit-by-bit; dữ liệu đầu vào thực từ `Transform`/physics luôn hữu hạn; hoặc optimized chắc chắn nhanh hơn trên mọi CPU. Nếu game cần phân biệt **đúng 1 đơn vị float cuối** ở mép bán kính, tạo test bổ sung với dữ liệu thực và xem lại chính sách làm tròn trước khi thay thuật toán.

### Kiểm thử tích hợp bằng Play Mode

NUnit Edit Mode kiểm tra phần toán. Nhưng khi script nằm trong scene, còn các câu hỏi: `Awake` đã chuẩn bị buffer chưa? Chuyển mode khi đang Play có hoạt động? Một `MonoBehaviour` sau `Update` có trả giá trị tương đương không?

Tạo **`NearbyQueryPlayModeTests.cs`** trong một **Play Mode test assembly** tham chiếu runtime:

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class NearbyQueryPlayModeTests
{
    private GameObject fixture;

    [UnityTearDown]
    public IEnumerator Cleanup()
    {
        if (fixture != null)
            Object.Destroy(fixture);
        fixture = null;
        yield return null;
    }

    [UnityTest]
    public IEnumerator SwitchingVariant_KeepsSameHitCount()
    {
        fixture = new GameObject("NearbyQuery_Fixture");
        var scenario = fixture.AddComponent<NearbyQueryScenario>();

        scenario.UseBaseline();
        yield return null;
        yield return null;
        int baseline = scenario.LastHitSum;

        scenario.UseOptimized();
        yield return null;
        yield return null;

        Assert.AreEqual(baseline, scenario.LastHitSum);
    }
}
```

Ở ví dụ này `System.Random(2026)` tạo cùng 512 tọa độ trong `Awake` và `center`, `radius` không đổi. Vì hai phiên bản quét **đúng cùng input**, phép so có nghĩa. Đây là **test chức năng của component**, không phải test performance: nếu CPU của test runner chậm hơn, chỉ số kết quả vẫn phải giống nhau. `[UnityTearDown]` hủy fixture để không còn script quét chạy trong những test tiếp theo.

### Cần thêm test nào khi áp vào hệ AI thật?

- Spawn/despawn đối tượng giữa hai lần quét; xác nhận index/ID không bị nhầm sau khi danh sách đổi.
- Thay đổi vị trí Player và mục tiêu đúng các mốc trước/sau bán kính.
- Tạm disable enemy hoặc chuyển scene; cache được reset, không giữ reference đã hủy.
- Nếu hệ AI dùng coroutine/`FixedUpdate`, xác nhận dữ liệu được đọc ở đúng thời điểm gameplay, không làm AI phát hiện mục tiêu trễ thêm một frame.
- Nếu query là một phần hệ thống server-authoritative hoặc lockstep multiplayer, kiểm tra yêu cầu **tính xác định**: thay thuật toán float có thể ảnh hưởng kết quả đồng bộ mạng, dù trông giống nhau trong Play Mode.

## 8. Phân biệt kiểm thử tính đúng và đo tốc độ

Không nên trộn “bài test phải pass” với “benchmark phải đạt 0,02 ms” thành cùng một assertion trên CI. Máy CI có thể chậm hơn thiết bị tham chiếu, CPU bị chia sẻ hoặc ngắt bởi hệ điều hành; một ngưỡng thời gian tuyệt đối trong Unit Test dễ tạo **test flaky**.

| Nhánh xác minh | Tiêu chí pass | Dùng để quyết định |
| --- | --- | --- |
| **Edit Mode NUnit** | Cùng danh sách kết quả, đúng điều kiện biên, từ chối input lỗi. | Thuật toán mới không phá hợp đồng. |
| **Play Mode UnityTest** | Component khởi tạo, cập nhật, đổi mode, cleanup đúng. | Logic chạy đúng với vòng đời Unity. |
| **Profiler marker A/B** | Chênh lệch CPU của vùng code lặp lại qua nhiều frame. | Cơ chế mới có giảm chi phí đoạn đang xét không? |
| **Main Thread/GPU/GC toàn frame** | P50/P95 và lượng rác không tệ hơn ở workload thật. | Thay đổi có ích cho trải nghiệm tổng thể không? |
| **Device soak/regression** | Không có giật hình kéo dài, hỏng cache, tăng RAM qua nhiều phút. | Có thể phát hành cho thiết bị đích không? |

Những tối ưu giảm cấp phát thường **không làm P50 thay đổi nhiều**, nhưng có thể làm giảm số đợt GC và cải thiện **P95/P99** khi chạy lâu. Ngược lại, một thuật toán giảm GC Alloc nhưng dùng quá nhiều thao tác CPU có thể khiến P50/P95 xấu đi. Phải đo cả hai, không chọn duy nhất một chỉ số đẹp.

## 9. Quy trình re-profile sau một thay đổi

Với scene `NearbyQueryScenario`, làm từng lượt độc lập:

1. **Baseline A:** chọn `Baseline`, giữ `512` mục tiêu, `16` lần quét/frame, `radius=25`; chạy cho scene ổn định và ghi marker `AI.Nearby.Baseline`, CPU Main Thread, GC Alloc và GPU frame time.
2. Chụp bằng chứng: Unity version, target, build config, các profiler modules đang bật, frame range và điều kiện gameplay. Nếu có thermal throttling hoặc background load, ghi nhận và loại phép đo đó theo quy tắc chung cho cả hai biến thể.
3. **Change B:** chọn `Optimized` mà không thay scene, số lượng mục tiêu hoặc tần suất quét; dùng cùng seed, bán kính và logic tiêu thụ kết quả. Chạy đủ warm-up rồi lấy cùng số frame.
4. Kiểm tra **giá trị `LastHitSum` của A và B bằng nhau**, sau đó chạy NUnit/Play Mode regression. Không chỉ dựa vào tổng số hit nếu gameplay thật còn cần đúng thứ tự/ID.
5. So **marker time** và **GC Alloc trong marker**, rồi so **Main Thread P50/P95, frame time và GC toàn frame**. Dùng nhiều lần đo để đánh giá nhiễu.
6. Kiểm tra **GPU time** và bộ nhớ: thay đổi CPU không được tình cờ kéo theo render quality, thêm allocation native hoặc cache không giới hạn.
7. Quyết định **giữ, sửa tiếp hoặc hoàn nguyên**; lưu cùng số liệu vào PR/issue. Khi tối ưu bước tiếp theo, lấy bản đã chấp nhận làm baseline **mới**.

### Một kết quả minh họa, không phải phép đo thật

Các số dưới đây **được giả định cho bài toán**, không phải benchmark được chạy trong Unity:

| Chỉ số cùng một kịch bản | Baseline A | Optimized B | Cách diễn giải |
| --- | ---: | ---: | --- |
| Main Thread P50 | **12,4 ms** | **11,7 ms** | Giảm 0,7 ms, khoảng **5,6%** so với A. |
| Main Thread P95 | **22,6 ms** | **19,8 ms** | Giảm 2,8 ms, khoảng **12,4%**. |
| GC Alloc toàn frame | **3,2 KiB/frame** | **0,8 KiB/frame** | Giảm 2,4 KiB; vẫn còn nguồn cấp phát khác. |
| GPU frame time P50 | **18,0 ms** | **18,1 ms** | Gần như không cải thiện; có thể GPU-bound. |
| Bài test chức năng | PASS | PASS | Cần kiểm tra đúng input/bản build. |

Tính phần trăm cải thiện của đại lượng **thấp hơn là tốt hơn**:

\[
\%\text{ giảm}=\frac{\text{Giá trị A}-\text{Giá trị B}}
{\text{Giá trị A}}\times100\%.
\]

Chẳng hạn, `(12,4 - 11,7)/12,4 × 100 ≈ 5,6%`. **Không trừ P50 CPU khỏi P50 GPU để tìm thời gian tiết kiệm toàn frame:** CPU và GPU có thể hoạt động song song, chờ đồng bộ hoặc bị giới hạn bởi VSync. GPU 18,0→18,1 ms trong ví dụ còn cho thấy một tối ưu CPU có thể **không giúp đạt 60 FPS**.

### Tín hiệu cải thiện có vượt nhiễu?

Không nên so duy nhất P50 của một lần chạy. Nếu A ở ba lượt có P50 `12,1 / 12,5 / 12,3 ms` và B có `12,2 / 12,4 / 12,2 ms`, chênh lệch rất nhỏ so với dao động tự nhiên; không vội tuyên bố thắng. Nếu B liên tục thấp hơn trong nhiều lượt cùng điều kiện, P95 không xấu đi và test đều pass, kết luận sẽ vững hơn.

**P95 không phải “frame chậm nhất”**; đó là phân vị 95 trong tập mẫu. Khi thống kê frame time, nên lưu thêm spike lớn nhất, P99 hoặc số frame vượt ngân sách nếu người chơi cảm nhận giật hình. Số lượng sample ít, thời gian ấm máy và việc trộn các cảnh khác nhau có thể làm P95 không đại diện.

## 10. Giữ cải thiện mà không phá chức năng

Sau khi đo, dùng một **cổng chấp nhận** đơn giản:

| Cổng | Câu hỏi | Nếu không đạt |
| --- | --- | --- |
| **Correctness** | Cùng kết quả, thứ tự, các ca biên và điều kiện gameplay? | **Không merge** chỉ vì CPU nhanh hơn. |
| **Performance** | Thời gian vùng mục tiêu có giảm lặp lại trên thiết bị đích? | Giữ baseline, thử giả thuyết khác. |
| **Frame budget** | Main Thread/GPU/P95 thực tế có cải thiện hoặc ít nhất không thoái lui đáng kể? | Đánh giá bottleneck trước khi tối ưu tiếp. |
| **Memory / GC** | Có giảm rác nhưng không tăng RAM/cache vô hạn? | Đặt giới hạn cache, đo memory và thời gian sống object. |
| **Maintenance** | Code mới có đủ rõ, test được, không làm API trở nên nguy hiểm? | Cân nhắc lợi ích so với chi phí bảo trì. |
| **Target coverage** | Android/iOS/PC hoặc thiết bị thấp nhất còn hoạt động đúng? | Cần thêm test/điều kiện build trước khi phát hành. |

**Ví dụ quyết định:** nếu đổi `Vector2.Distance` thành `sqrMagnitude` cho kết quả đúng trong toàn bộ test và giảm thời gian rõ, việc giữ thay đổi có cơ sở. Nếu điều kiện sát ngưỡng bị sai làm AI phát hiện lệch mục tiêu quan trọng, **phải sửa semantics hoặc hoàn nguyên**; chênh lệch vài microsecond không cho phép đổi luật gameplay âm thầm.

### Ghi nhận để không tối ưu lại cùng vấn đề

Trong PR/issue, nên lưu ngắn gọn:

```text
Vấn đề: AI quét 512 vị trí, 16 lần/frame.
Baseline: commit A, device/OS, Unity version, quality settings.
Giả thuyết: new List và phép sqrt gây GC/CPU.
Thay đổi: List tái sử dụng + squared distance.
Correctness: 5 test Edit Mode + 1 Play Mode pass; ca biên đã kiểm tra.
Profiler: thời gian marker + P50/P95 + GC Alloc của A/B.
Đánh đổi: thêm một buffer sống suốt vòng đời detector.
Quyết định: giữ hoặc hoàn nguyên; nêu lý do dựa trên dữ liệu.
```

Đừng ghi kết quả benchmark **giả định** ở mục 9 vào PR như số liệu thực. Bằng chứng tốt gồm **file capture kết quả profiler, điều kiện đo và commit tương ứng**, do người thực hiện tạo trên workspace dự án. Nếu lần đo sau không lặp lại, đánh dấu phép đo chưa đủ tin cậy thay vì chọn lại duy nhất frame đẹp nhất.

## 11. Khi kết quả đo và tính đúng mâu thuẫn

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xác minh/sửa |
| --- | --- | --- |
| Marker nhanh hơn, FPS không đổi | GPU-bound, VSync/target FPS, công việc CPU khác chiếm phần lớn frame. | Xem CPU/GPU timeline, target frame rate và bottleneck thực. |
| P50 tốt hơn nhưng P95 xấu đi | GC hoặc spike định kỳ, cache tăng/resize, job sync. | Ghi nhiều frame, tìm spike trong Timeline, đo GC Alloc. |
| GC Alloc=0 nhưng RAM tăng | List/array preallocated quá lớn hoặc native allocation/cache giữ lâu. | Memory Profiler và vòng đời object. |
| A/B trả số mục tiêu bằng nhau nhưng AI hành động khác | Thứ tự/ID trùng, list cache bị overwrite hoặc consumer giữ reference quá lâu. | So **toàn bộ chỉ số/ID** và test gameplay, không chỉ Count. |
| Một enemy ở rìa bị nhận khác | Floating-point rounding của `Distance` so với bình phương. | Thêm ca biên, quy định tolerance và xác nhận thay đổi luật. |
| Editor cải thiện nhưng mobile không | JIT/IL2CPP, kiến trúc CPU, nhiệt/GC/backend khác. | Đo trên target player, cùng scene và quality. |
| So được một frame có 0,1 ms, frame sau 1,2 ms | Workload hoặc profiler overhead thay đổi; data sample quá ít. | Warm-up, mẫu nhiều frame, dùng P50/P95 và nhiều lượt. |
| Script mới gây giật khi spawn | Dồn cấp phát/khởi tạo buffer sang `Awake`. | Profile startup và pooling, đo cả warm/cold paths. |
| List tái sử dụng vẫn cấp phát | Capacity thiếu, consumer copy `ToArray()`/`ToList()`, log/string format trong hot path. | Xem allocation call stack và mã consumer. |
| Test Play Mode thất bại sau lượt đo | Component/cache/scene/static state bị bỏ sót khi cleanup. | `[UnityTearDown]`, tách fixture, reset timeScale/static events. |
| Tối ưu làm physics phát hiện trễ | Dời truy vấn từ FixedUpdate sang lịch thưa nhưng không sửa hợp đồng. | Test thời điểm trigger/response và gameplay ở FPS thấp. |
| Deep Profile làm code có vẻ chậm hơn nhiều | Instrumentation khiến overhead tăng. | Dùng nó tìm call path, đo timing chính thức khi tắt. |

### Đừng lạm dụng phép đo nhỏ

Trong một game thật, giảm 10 µs ở một hàm gọi **một lần mỗi phút** thường ít quan trọng hơn giảm 0,3 ms ở hàm chạy **mỗi frame**. Ngược lại, thay O(N²) bằng cấu trúc không gian có thể giúp workload lớn, nhưng độ phức tạp cache và cập nhật dữ liệu sẽ tăng. Trước mọi tối ưu, hỏi:

1. Đoạn này chiếm bao nhiêu phần trăm **frame budget**?
2. Nó chạy bao nhiêu lần mỗi frame hoặc khi load?
3. Chi phí thuộc **CPU, memory/GC, GPU hay đồng bộ thread**?
4. Tối ưu này có đổi thời điểm/kết quả gameplay không?
5. Nếu giữ buffer, cache hoặc pool, vòng đời và cleanup nằm ở đâu?

## 12. Bài thực hành: tối ưu bộ quét mục tiêu mà không làm sai AI

**Tình huống:** game Unity có một hệ phát hiện kẻ địch trong bán kính. Bạn được yêu cầu giảm CPU/GC nhưng vẫn phải trả về đúng các mục tiêu. Dự án đang có một màn thử trên thiết bị đích, mục tiêu chất lượng **60 FPS**. Đây là bài về **quy trình đo và kiểm tra tính đúng**, không phải thi xem ai viết ít dòng C# hơn.

### Dữ kiện bài tập

| Thành phần | Giá trị cố định |
| --- | --- |
| Kịch bản synthetic | **512 vị trí** sinh bởi `System.Random(2026)`. |
| Tần suất thử | **16 lần truy vấn trên mỗi frame**. |
| Tâm và bán kính | `(0,0)`, bán kính **25 world units**. |
| Hai biến thể | `FindBaseline` và `FillOptimized` trên **cùng mảng**. |
| Kết quả cần so | Số chỉ số, **toàn bộ chỉ số/thứ tự**, hành vi cập nhật. |
| Chỉ số hiệu năng | Thời gian marker, Main Thread P50/P95, GC Alloc, GPU time. |
| Mục tiêu 60 FPS | **16,67 ms/frame** (ngân sách tổng). |
| Phạm vi đo | Editor để tìm nguyên nhân; **player build trên thiết bị đích** để kết luận. |

### Phần A — Khóa baseline và ghi hợp đồng

1. Tạo `NearbyTargetQuery.cs` và `NearbyQueryScenario.cs` theo mục 5–6. Đặt script trên một GameObject rỗng trong scene, gán `Baseline`.
2. Đặt `targetCount=512`, `scansPerFrame=16`, `radius=25`. Xác nhận scene không có script khác thay các dữ kiện này khi benchmark.
3. Chạy Edit Mode tests ở mục 7; ghi kết quả. Nếu test lỗi, **chưa được đo tối ưu** với hy vọng bản nhanh sẽ chữa được hành vi.
4. Play Mode test phải xác nhận cùng tổng hit giữa hai biến thể. Kiểm tra tay ca biên: với các điểm `(3,4)`, `(5.001,0)`, `(-3,-4)`, `(0,0)`, `(6,0)` và tâm `(0,0)`, bán kính `5`, danh sách index đúng là **`[0, 2, 3]`**.
5. Mở Unity Profiler, tắt Deep Profile cho lần đo chính, chọn những module cần thiết. Chạy warm-up rồi ghi thời gian marker `AI.Nearby.Baseline`, CPU P50/P95 và GC Alloc theo **một khoảng nhiều frame**.

### Phần B — Đổi đúng một yếu tố và xác minh

1. Chuyển variant sang `Optimized`, giữ nguyên scene, random seed, số lần quét và bán kính.
2. Chạy lại toàn bộ test. Nếu `CollectionAssert` thất bại, in/ghi bộ dữ kiện đầu vào, xác định mục tiêu/điểm biên bị khác; **không** chỉ sửa expected output theo kết quả mới.
3. Chú ý list `scratch`: nó được cấp phát trong `Awake`, có capacity bằng số mục tiêu; sau khi warm-up, `FillOptimized` không nên tự `new List` mỗi lần. Kiểm tra mã consumer có đang gọi `ToArray()` hoặc sao chép kết quả hay không.
4. So marker `AI.Nearby.Optimized` với baseline và đo **toàn frame** trong cùng điều kiện. Ghi cả P95/GC, không chỉ P50.
5. Thử thêm một tình huống **load/spawn/despawn** trong game thật để chắc chắn cache không giữ dữ liệu cũ; đây là ca mở rộng độc lập, **không cộng vào phép đo synthetic ban đầu**.

### Phần C — Lập báo cáo và quyết định

1. Điền bảng trước/sau bằng **số liệu thu được**. Nếu một lần chạy có spike do lần đầu load asset, tách nó khỏi giai đoạn gameplay ổn định thay vì xóa các frame xấu một cách tùy ý.
2. Lặp phép đo nhiều lượt; nếu nhiệt độ/power mode thay đổi, ghi lại và so ở điều kiện tương đương.
3. Tính mức giảm phần trăm theo công thức mục 9. Phân biệt số liệu của **marker riêng** và **toàn Main Thread**.
4. Chỉ đề xuất merge nếu dữ liệu đúng, cải thiện đáng tin và không có thoái lui về frame time, GC, RAM, startup hoặc gameplay.
5. Ghi commit của hai biến thể và quyết định **giữ/hoàn nguyên** cùng lý do.

### Bảng tự đối chiếu kiến thức và số học

| Câu hỏi độc lập | Kết quả đúng |
| --- | --- |
| `512` vị trí, `16` lần quét/frame | **8.192 lần kiểm tra mục tiêu/frame** nếu không bỏ qua phần tử. |
| Baseline gọi một lần tạo bao nhiêu List kết quả? | **Một `List<int>` mới**; 16 lần quét tạo **16 List mới/frame** trong mẫu. |
| Optimized có buffer đủ capacity? | Dùng lại **một `List<int>`**; không cấp phát List mới trong mỗi `FillOptimized`. |
| Điểm cách tâm đúng 5 với bán kính 5 | **Được nhận** trong hai biến thể ở ca `(3,4)`. |
| Điểm cách tâm `5.001`, bán kính 5 | **Bị loại**. |
| Gọi optimized hai lần với hai bán kính khác nhau | Danh sách lượt sau **không** giữ hit của lượt trước, vì `Clear()`. |
| P50 Main Thread từ 12,4 xuống 11,7 ms | Giảm **0,7 ms ≈ 5,6%** trong bảng minh họa. |
| P95 từ 22,6 xuống 19,8 ms | Giảm **2,8 ms ≈ 12,4%** trong bảng minh họa. |
| GC Alloc 3,2 xuống 0,8 KiB/frame | Giảm **2,4 KiB/frame** trong bảng minh họa; không đồng nghĩa 0 B toàn frame. |
| GPU vẫn quanh 18 ms/frame | CPU nhanh hơn **không bảo đảm đạt 60 FPS**. |

**Nhớ phân biệt:** bảng tính sử dụng **dữ kiện học tập và số liệu minh họa**. Các phép tính 8.192 kiểm tra, 16 List/frame và ngưỡng khoảng cách là suy ra từ mã. Các giá trị P50/P95/GC/GPU ở mục 9 **không phải kết quả thu được bằng cách chạy Unity**; muốn báo cáo một tối ưu thực tế, phải tự lấy profile trên bản build.

## 13. Câu hỏi tự kiểm tra

1. Vì sao một tối ưu chỉ giảm CPU time nhưng đổi thứ tự mục tiêu phải bị coi là có nguy cơ sai?
2. Đo `Update` của một hàm trong Editor có đủ để kết luận FPS trên mobile sẽ tăng không?
3. CPU Main Thread time, GPU time và frame time liên hệ với nhau thế nào khi có VSync hoặc thread chờ?
4. Vì sao P95 frame time quan trọng khi người chơi phàn nàn game “giật” dù FPS trung bình ổn?
5. Khi đổi `Vector2.Distance` sang `sqrMagnitude`, phải thêm test ở trường hợp nào?
6. Vì sao `Clear()` trên `List<T>` có thể giảm GC mà không đồng nghĩa xóa dung lượng đã cấp phát?
7. Điều gì xảy ra nếu `results` đang được consumer giữ reference và detector ghi lại vào frame sau?
8. Vì sao không đặt assertion “mỗi query phải nhanh hơn 0,05 ms” trong NUnit CI như điều kiện chức năng?
9. `ProfilerMarker` giải thích được điều gì? Nó có tự đo chính xác GPU time không?
10. Nếu marker giảm 20% nhưng Main Thread P95 không thay đổi, cần làm gì?
11. Khi một thay đổi làm giảm GC Alloc nhưng RAM tăng dần, đây đã là tối ưu tốt chưa?
12. Nếu một GameObject bị destroy mà cache detector vẫn chứa index cũ, nên bổ sung kiểm thử nào?
13. Khi nào nên hoàn nguyên thay đổi dù kết quả benchmark tốt hơn?

**Gợi ý đáp án:** (1) Kết quả gameplay phải giữ nguyên hợp đồng. (2) Không, còn backend/build/thiết bị/GPU. (3) Không thể cộng trừ trực tiếp; có thể chạy song song hoặc chờ. (4) P95 cho biết phần đuôi frame chậm. (5) Sát ranh giới và với tọa độ/float đặc biệt có ý nghĩa. (6) List giữ capacity. (7) Kết quả cũ bị overwrite, phải xác định ownership. (8) Thời gian CI nhiễu và phụ thuộc máy. (9) Vùng CPU được instrument, không thay GPU timer. (10) Tìm bottleneck thật, đo lại nhiều lượt. (11) Chưa; cần xem memory lifetime và spike. (12) Spawn/despawn, scene transition, ID mapping. (13) Sai hành vi, tăng P95/GPU/memory hoặc không cải thiện ngoài nhiễu.

## Kết luận

Tối ưu CPU trong Unity phải được kiểm chứng **sau từng thay đổi**, không kết thúc ở việc thay mã C# hoặc thấy Profiler có một frame đẹp hơn. Hãy bắt đầu bằng **hợp đồng tính đúng và baseline tái hiện được**, chỉ thay một yếu tố, chạy **Edit Mode/Play Mode regression tests**, rồi đo lại **marker CPU, Main Thread P50/P95, GC Alloc, memory và GPU/frame time** trong cùng điều kiện. Ví dụ tái sử dụng `List<int>` và kiểm tra khoảng cách bình phương có thể giảm cấp phát/công việc CPU, nhưng vẫn cần xét ngưỡng float, thứ tự kết quả, vòng đời cache và việc GPU đang giới hạn frame. Khi lưu đầy đủ dữ kiện, kết quả đo và lý do giữ/hoàn nguyên trên **bản build thiết bị đích**, nhóm phát triển có thể tăng hiệu năng mà không đánh đổi hành vi, tính ổn định hoặc khả năng bảo trì trò chơi.




