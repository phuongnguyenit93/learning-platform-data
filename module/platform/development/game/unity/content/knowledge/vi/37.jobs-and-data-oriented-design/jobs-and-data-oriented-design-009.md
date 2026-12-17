# Đánh giá chi phí chuyển dữ liệu và mức lợi ích thực tế khi dùng Jobs trong Unity

Trong một game Unity có vài nghìn đơn vị AI, lập trình viên dễ nghĩ: “Chuyển vòng lặp `Update()` sang Job System và Burst sẽ nhanh hơn.” Nhưng mỗi lần chạy job có thể phải **đọc trạng thái GameObject trên main thread**, **đóng gói dữ liệu vào NativeArray**, **lên lịch job**, **chờ kết quả**, rồi **chuyển kết quả về hệ MonoBehaviour**. Với bài toán quá nhỏ, thời gian điều phối và chuyển dữ liệu thậm chí lớn hơn thời gian tính toán đã tiết kiệm.

Bài thuộc chương **Jobs và dữ liệu** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **đo toàn bộ đường đi của dữ liệu** để xác định khi nào Job System/Burst thực sự đáng dùng, khi nào nên giữ xử lý trên main thread và khi nào nên tổ chức lại nguồn dữ liệu theo hướng data-oriented.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thời gian tính toán**, **chi phí chuyển dữ liệu**, **chi phí schedule** và **chi phí chờ đồng bộ**.
2. Chỉ ra ranh giới giữa `Transform`/`MonoBehaviour` và vùng nhớ `NativeArray<T>` mà jobs có thể truy cập an toàn.
3. Tính điểm **hòa vốn (break-even)** khi đưa một vòng lặp sang `IJobParallelFor`.
4. Giải thích ảnh hưởng của `BurstCompile`, kích thước batch, số worker threads và tính song song của thuật toán.
5. Đo `CopyIn`, `Schedule`, `Complete`, `CopyOut`, `Apply` riêng thay vì chỉ đo `Execute()`.
6. Viết một phép so sánh **C# tuần tự với Job + Burst** có cùng công thức và cùng dữ liệu.
7. Dùng `Allocator.Persistent`, `Dispose()` và `JobHandle.Complete()` đúng vòng đời native containers.
8. Nhận diện lúc **dữ liệu đã nằm trong NativeArray/ECS chunks** giúp giảm chi phí đóng gói.
9. Phân biệt việc tăng tổng CPU work với việc rút ngắn **main-thread critical path** hoặc frame time.
10. Thiết kế benchmark A/B, kiểm tra kết quả số học và giới hạn gameplay trên Player build.

## 2. Hiểu toàn bộ pipeline trước khi nói “nhanh hơn”

Một job không thể trực tiếp đọc/ghi tùy ý vào hàng nghìn `MonoBehaviour` như vòng lặp `Update()` thông thường. Nhiều UnityEngine objects và API chỉ được sử dụng trong ngữ cảnh main thread. Ta phải xác định **input nào cần tách khỏi scene** và **output nào cần áp lại**.

~~~mermaid
flowchart TD
    A[Scene: Transform / MonoBehaviour] --> B[Gather trên main thread]
    B --> C[CopyIn / đóng gói NativeArray]
    C --> D[JobHandle.Schedule]
    D --> E[IJobParallelFor / Burst / worker threads]
    E --> F[JobHandle.Complete: dependency và đồng bộ]
    F --> G[CopyOut / tổng hợp]
    G --> H[Apply tới gameplay / Transform / UI]
    I[C# tuần tự] --> J[Gather → Compute → Apply]
~~~

| Giai đoạn | Nguồn chi phí | Cần quan sát |
| --- | --- | --- |
| **Gather** | Đọc `Transform.position`, lọc/null check, truy cập hierarchy | Main-thread time, số entity |
| **CopyIn** | Managed array → native buffer hoặc chuyển struct | Bytes copy, memory bandwidth |
| **Schedule** | Tạo/lên lịch work item và dependency | Schedule overhead, kích thước batch |
| **Execute** | Thuật toán tính toán trong worker | Worker time, parallel utilization, Burst |
| **Complete** | Đợi job hoặc các dependency chưa xong | Stall trên main thread, việc khác chờ theo |
| **CopyOut** | Native results → managed array hoặc view model | Bytes copy, allocations |
| **Apply** | Ghi Transform, Animator, HUD, event | Main-thread work, layout/physics side effects |

**Bài toán cần tối ưu là tổng chi phí của một đường cập nhật**, không phải chỉ thay thế một hàm compute bằng code Burst nhanh hơn. Nếu `Gather` và `Apply` đã chiếm phần lớn frame, tối ưu `Execute` có thể không tạo khác biệt thấy được.

## 3. Ba nguồn lợi ích khác nhau của Jobs và Burst

| Kỹ thuật | Lợi ích chính | Không tự giải quyết |
| --- | --- | --- |
| **Data-oriented layout** | Dữ liệu liên tục, ít pointer chasing, đọc/ghi có thứ tự | Không tự làm phép tính ngắn trở nên đáng schedule |
| **Burst** | Biên dịch native tối ưu cho code dữ liệu/thuật toán tương thích | Không xóa chi phí đọc GameObject hoặc sync point |
| **Job System** | Phân phối công việc độc lập ra worker threads, quản lý dependencies | Không tự song song hóa code phụ thuộc tuần tự |

**Burst và Jobs không phải cùng một thứ.** Một job có thể chạy mà Burst chưa được bật; một thuật toán Burst-compiled chạy tốt vẫn có thể thua vòng lặp C# khi workload quá nhỏ và phải đóng gói dữ liệu nhiều.

**Jobs không phải GPU compute.** `IJobParallelFor` và Burst chủ yếu khai thác CPU cores; không tự chạy lên GPU. Muốn dùng GPU compute cần kiến trúc, API và đường truyền CPU↔GPU khác, có chi phí riêng.

### Ví dụ về workload

- 50 enemy, mỗi enemy chỉ tính một phép so khoảng cách: **có thể không đáng** chuyển sang job.
- 20.000 agents, mỗi agent thực hiện hàng trăm phép toán độc lập trên dữ liệu đã nằm trong native arrays: **ứng viên tốt hơn**.
- Một boss duy nhất với state machine phức tạp phụ thuộc Animator, Physics callbacks, UI và scene graph: khó có lợi nếu cố chia thành nhiều jobs li ti.
- Simulation lưới, xử lý vị trí/velocity của hàng chục nghìn thực thể: đáng cân nhắc **lưu state dạng mảng liên tục**, không liên tục chuyển từ GameObject sang mảng rồi lại trả về.

Từ “có thể” rất quan trọng: quyết định chỉ hợp lệ sau khi đo trên workload và thiết bị đích.

## 4. Mô hình chi phí và điều kiện hòa vốn

Đặt các ký hiệu:

\[
T_{\mathrm{main}} = T_{\mathrm{gather}} +
T_{\mathrm{compute,main}} + T_{\mathrm{apply}}
\]

\[
T_{\mathrm{job}} = T_{\mathrm{gather}} +
T_{\mathrm{copyIn}} + T_{\mathrm{schedule}} +
T_{\mathrm{wait}} + T_{\mathrm{copyOut}} +
T_{\mathrm{apply}}
\]

Đây là **mô hình đơn giản của đường chờ đồng bộ trong một frame**. `T_wait` là thời gian main thread chờ tại `Complete()`, không luôn bằng toàn bộ thời gian job chạy: nếu job được schedule sớm, một phần công việc đã hoàn thành song song trong lúc main thread làm việc khác.

Job đáng thử khi:

\[
T_{\mathrm{copyIn}} + T_{\mathrm{schedule}} +
T_{\mathrm{wait}} + T_{\mathrm{copyOut}}
< T_{\mathrm{compute,main}}
\]

với giả định `Gather` và `Apply` như nhau. Nếu jobs cần thêm bước chuyển dữ liệu, validation hoặc kết quả bị trễ một frame, phải tính các yếu tố đó vào cả hiệu năng lẫn tính đúng.

### Ví dụ số học giả định

| Giai đoạn, ms/frame | C# tuần tự | Job + Burst |
| --- | ---: | ---: |
| Gather Transforms | 0,80 | 0,80 |
| Compute trên main thread | 2,80 | — |
| CopyIn | — | 0,24 |
| Schedule | — | 0,09 |
| Complete (thời gian chờ) | — | 0,95 |
| CopyOut | — | 0,16 |
| Apply | 0,35 | 0,35 |
| **Tổng** | **3,95** | **2,59** |

Các giá trị **giả định để học cách cộng**, không phải benchmark của Unity. Chênh lệch khoảng **1,36 ms/frame** trong ví dụ này có ý nghĩa nếu scene thật bị giới hạn bởi CPU main thread. Nhưng nếu `Complete()` bị chờ 3 ms do worker threads bận, tổng job tăng thành **4,64 ms**, tức còn chậm hơn C#.

**Không lấy “thời gian Schedule thấp” làm chứng cứ.** Schedule chủ yếu gửi công việc cho hệ; chi phí thực có thể xuất hiện sau đó trên worker hoặc lúc main thread chờ Complete.

## 5. Chi phí dữ liệu: số byte và số lượt chuyển

Một phép so sánh bắt đầu bằng kích thước dữ liệu đi qua ranh giới:

- `float3` thường chứa ba số `float`, tương ứng **12 bytes** dữ liệu.
- `float` dùng **4 bytes**.
- Nếu job nhận N vị trí và trả N điểm số, **một lượt input + output** tối thiểu tương ứng khoảng \(12N + 4N = 16N\) bytes dữ liệu hữu ích.
- Nếu ứng dụng vừa giữ **managed arrays** vừa giữ **NativeArrays**, bộ nhớ các phần dữ liệu này cộng lại xấp xỉ \(32N\) bytes, chưa kể array headers, alignment, allocator, Transform và runtime structures.

| Số agent | Input+output một lượt | Hai bản managed/native (ước lượng dữ liệu thô) |
| ---: | ---: | ---: |
| 100 | ~1,6 KB | ~3,2 KB |
| 1.000 | ~16 KB | ~32 KB |
| 10.000 | ~160 KB | ~320 KB |
| 100.000 | ~1,6 MB | ~3,2 MB |

**Giới hạn phép tính:** dữ liệu có thể nằm cache, được copy nhiều lần, có padding và storage phụ; không suy thời gian copy trực tiếp từ số byte với một băng thông giả định. Đặc biệt, đi qua 10.000 `Transform.position` có thể bị chi phối bởi **truy cập component rải rác**, không chỉ 120 KB vị trí được copy.

### Thế nào là một thiết kế có ít chuyển dữ liệu?

- Tốt hơn: hệ simulation sở hữu `NativeArray<AgentState>` qua nhiều frames; jobs xử lý trực tiếp; chỉ đưa **kết quả cần hiển thị** về GameObjects.
- Có thể tệ hơn: mỗi frame đọc toàn bộ Transform → tạo List mới → chuyển sang NativeArray → job → copy ra managed → ghi ngược vào Transform, dù chỉ có 20 đơn vị.
- Cần đo kỹ: dùng `TransformAccessArray`/`IJobParallelForTransform` cho công việc transform phù hợp, vì API này có overhead riêng và không cho phép làm mọi thao tác MonoBehaviour bên trong job.

**Data-oriented không đồng nghĩa “cứ dùng NativeArray là miễn phí”.** Quan trọng là **ai sở hữu state lâu dài**, tần suất chuyển format và số thực thể cần được biểu diễn qua scene graph.

## 6. Chọn kiểu dữ liệu và allocator theo vòng đời

### Các container phổ biến

| Container | Đặc tính | Ràng buộc chính |
| --- | --- | --- |
| `NativeArray<T>` | Mảng native độ dài cố định, truy cập tuần tự | T cần tương thích với NativeContainer/unmanaged constraints |
| `NativeList<T>` | Danh sách native có thể thay đổi kích thước theo API cho phép | Phải kiểm soát resize và dependencies đang chạy |
| `NativeParallelHashMap<K,V>` | Tra cứu key/value native, tùy pattern truy cập | Chi phí truy cập/hash và write concurrency khác mảng liên tục |
| Managed `T[]` | Mảng managed phù hợp code C# và Unity main thread | Job Burst không trực tiếp dùng như native container |
| Entities chunk/component data | Nhiều component cùng kiểu trong chunks | ECS version, archetype/structural change policy |

Khi chọn native container, cần hiểu **lifetime**:

| Allocator | Dùng khi | Lưu ý |
| --- | --- | --- |
| `Allocator.Temp` | Dữ liệu cực ngắn trong phạm vi cho phép | Không dùng làm container tồn tại qua nhiều frame/job không tương thích |
| `Allocator.TempJob` | Dữ liệu tạm cho job trong thời gian ngắn | Có giới hạn lifetime, thường phải dispose trong khoảng vài frame theo hướng dẫn Unity |
| `Allocator.Persistent` | Buffer được tái sử dụng qua nhiều frames | **Phải Dispose** khi owner kết thúc |

Đối với ví dụ benchmark chạy mỗi frame, **Persistent + resize khi số lượng thay đổi** giúp tránh cấp phát NativeArray liên tục. Nhưng buffer persistent có memory footprint cố định theo capacity; khi 100.000 agents giảm về 1.000, cần policy shrink/trim nếu memory quan trọng.

### Safety và data race

- Job được quyền **đọc/ghi đúng container đã khai báo** trong thời gian được schedule.
- Main thread **không nên đọc/ghi NativeArray đang bị job chiếm quyền truy cập**; chờ `JobHandle.Complete()` hoặc thiết kế dependency đúng.
- `[ReadOnly]` và `[WriteOnly]` giúp mô tả quyền sử dụng dữ liệu; không sửa chung cùng index từ nhiều jobs nếu không có cơ chế đồng bộ hợp lệ.
- Không Dispose container khi còn job sử dụng nó.
- Không nhét `Transform`, `GameObject`, `List<MonoBehaviour>` hay closure managed vào `IJobParallelFor.Execute` và kỳ vọng Burst chạy.

**Không tắt safety checks để một thiết kế data race “chạy nhanh hơn”.** Đầu tiên phải đúng và không rò memory; sau đó mới đo overhead trong điều kiện profiling/release có kiểm soát.

## 7. Ví dụ xuyên suốt: tính điểm đe dọa cho nhiều agents

**Bối cảnh:** mỗi agent có `Transform` trong scene; hệ logic tính một **điểm đe dọa** từ khoảng cách tới Player bằng nhiều lần toán học. Đây là phép toán CPU **độc lập theo agent** nên thích hợp minh họa `IJobParallelFor`.

Ta sẽ dùng **cùng công thức** cho hai đường xử lý:

1. **C# tuần tự:** đọc positions từ Transform vào managed array → tính điểm → cộng kết quả.
2. **Job + Burst:** đọc cùng positions → CopyIn sang NativeArray → Schedule → Complete → CopyOut về managed result → cộng kết quả.

Mô hình cố ý chứa **cả hai lượt copy** ở nhánh job để người học thấy chi phí ranh giới managed/native. Trong dự án data-oriented thực sự, có thể giữ state/result ở native và bỏ hoặc giảm lượt copy.

### Công thức mô phỏng

Mỗi agent thực hiện K lần tích lũy:

\[
\mathrm{score}_i = \sum_{k=0}^{K-1}
\frac{1}
{(k+1)\sqrt{d_i^2 + 0.01 + 0.25k}}
\]

với \(d_i^2\) là bình phương khoảng cách tới Player. Công thức này **chỉ phục vụ benchmark**, không phải hệ AI ra quyết định hoàn chỉnh.

- K nhỏ: chi phí tính toán thấp, overhead job có thể chiếm phần lớn.
- K lớn: compute tăng trong khi dữ liệu cần copy gần như không đổi.
- Số agents lớn: có nhiều phần việc độc lập hơn để các worker threads chia nhau.

**Tất cả dữ liệu và phép tính được giữ như nhau giữa hai nhánh.** Chỉ thay cách thực thi. Kết quả có thể sai khác nhỏ do Burst/float optimization; test dùng sai số thích hợp thay vì ép so bit tuyệt đối.

## 8. C# hoàn chỉnh: so main thread với IJobParallelFor + Burst

Tạo file `ThreatScoreBenchmark.cs`. Dùng Unity phiên bản hỗ trợ Job System cùng các package/namespace `Unity.Collections`, `Unity.Jobs`, `Unity.Mathematics`, `Unity.Burst` và `Unity.Profiling`. Phiên bản package/API có thể khác tùy project; cấu hình Burst compilation theo Editor/Player thực tế.

~~~csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using Unity.Profiling;
using UnityEngine;

public static class ThreatScoreMath
{
    public static float Evaluate(
        float3 position, float3 playerPosition, int iterations)
    {
        float3 delta = position - playerPosition;
        float distanceSquared = math.lengthsq(delta) + 0.01f;
        float score = 0f;

        for (int step = 0; step < iterations; step++)
        {
            score += math.rsqrt(
                distanceSquared + 0.25f * step) /
                (step + 1f);
        }

        return score;
    }
}

[BurstCompile]
public struct ThreatScoreJob : IJobParallelFor
{
    [ReadOnly] public NativeArray<float3> Positions;
    [WriteOnly] public NativeArray<float> Scores;
    public float3 PlayerPosition;
    public int Iterations;

    public void Execute(int index)
    {
        Scores[index] = ThreatScoreMath.Evaluate(
            Positions[index], PlayerPosition, Iterations);
    }
}

public sealed class ThreatScoreBenchmark : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private Transform[] agents;
    [SerializeField] private bool useJobs = true;
    [SerializeField, Range(1, 64)] private int iterations = 16;
    [SerializeField, Range(1, 256)] private int batchSize = 64;

    private float3[] managedPositions;
    private float[] managedScores;
    private NativeArray<float3> nativePositions;
    private NativeArray<float> nativeScores;

    private static readonly ProfilerMarker CaptureMarker =
        new ProfilerMarker("Threat.CaptureTransforms");

    private static readonly ProfilerMarker MainComputeMarker =
        new ProfilerMarker("Threat.MainCompute");

    private static readonly ProfilerMarker CopyInMarker =
        new ProfilerMarker("Threat.CopyIn");

    private static readonly ProfilerMarker ScheduleMarker =
        new ProfilerMarker("Threat.Schedule");

    private static readonly ProfilerMarker CompleteMarker =
        new ProfilerMarker("Threat.Complete");

    private static readonly ProfilerMarker CopyOutMarker =
        new ProfilerMarker("Threat.CopyOut");

    private static readonly ProfilerMarker ConsumeMarker =
        new ProfilerMarker("Threat.ConsumeResults");

    public float LastAggregateScore { get; private set; }

    private void Update()
    {
        int count = agents == null ? 0 : agents.Length;

        if (count == 0)
        {
            LastAggregateScore = 0f;
            return;
        }

        EnsureBuffers(count);

        float3 playerPosition = player != null
            ? (float3)player.position : float3.zero;

        using (CaptureMarker.Auto())
        {
            for (int i = 0; i < count; i++)
            {
                Transform source = agents[i];
                managedPositions[i] = source != null
                    ? (float3)source.position : float3.zero;
            }
        }

        int work = Mathf.Clamp(iterations, 1, 64);

        if (useJobs)
        {
            using (CopyInMarker.Auto())
            {
                nativePositions.CopyFrom(managedPositions);
            }

            var job = new ThreatScoreJob
            {
                Positions = nativePositions,
                Scores = nativeScores,
                PlayerPosition = playerPosition,
                Iterations = work
            };

            JobHandle handle;
            using (ScheduleMarker.Auto())
            {
                handle = job.Schedule(
                    count, Mathf.Max(1, batchSize));
            }

            using (CompleteMarker.Auto())
            {
                // Đồng bộ ngay trong frame, để đo rõ overhead.
                handle.Complete();
            }

            using (CopyOutMarker.Auto())
            {
                nativeScores.CopyTo(managedScores);
            }
        }
        else
        {
            using (MainComputeMarker.Auto())
            {
                for (int i = 0; i < count; i++)
                {
                    managedScores[i] = ThreatScoreMath.Evaluate(
                        managedPositions[i], playerPosition, work);
                }
            }
        }

        using (ConsumeMarker.Auto())
        {
            float sum = 0f;

            for (int i = 0; i < count; i++)
                sum += managedScores[i];

            LastAggregateScore = sum;
        }
    }

    private void EnsureBuffers(int count)
    {
        if (managedPositions != null &&
            managedPositions.Length == count &&
            nativePositions.IsCreated &&
            nativeScores.IsCreated)
        {
            return;
        }

        // Job được Complete trong Update trước khi resize.
        DisposeNativeBuffers();

        managedPositions = new float3[count];
        managedScores = new float[count];

        nativePositions = new NativeArray<float3>(
            count, Allocator.Persistent);
        nativeScores = new NativeArray<float>(
            count, Allocator.Persistent);
    }

    private void OnDisable()
    {
        // Không có job pending vì Update gọi Complete.
        DisposeNativeBuffers();
        managedPositions = null;
        managedScores = null;
    }

    private void DisposeNativeBuffers()
    {
        if (nativePositions.IsCreated)
            nativePositions.Dispose();

        if (nativeScores.IsCreated)
            nativeScores.Dispose();
    }
}
~~~

### Thiết lập và sử dụng

1. Tạo GameObject `ThreatBenchmark` và gắn `ThreatScoreBenchmark`.
2. Tạo Player Transform và các agent Transforms; gán vào `player` và `agents` qua Inspector hoặc một hệ setup benchmark.
3. Chạy lần đầu với **100 agents**, `iterations = 16` và `batchSize = 64`.
4. Chuyển `useJobs` giữa false và true khi benchmark đã warm-up, giữ danh sách agents không đổi.
5. Xem marker `Threat.CaptureTransforms` ở cả hai nhánh; nhánh C# có `Threat.MainCompute`, nhánh Jobs có `Threat.CopyIn`, `Threat.Schedule`, `Threat.Complete`, `Threat.CopyOut`.
6. So `LastAggregateScore` sau hai lần chạy với cùng positions; dùng sai số tương đối/ tuyệt đối nhỏ theo float, không so bit-for-bit.
7. Lặp với 1.000, 10.000 agents và K = 4, 16, 64 để tìm ngưỡng lợi ích.

**Đọc chính xác phạm vi của ví dụ:**

- `EnsureBuffers` chỉ cấp phát khi kích thước thay đổi; **không allocation NativeArray mỗi frame** trong chế độ kích thước ổn định.
- `CopyFrom` và `CopyTo` là **chi phí hữu hình** của nhánh Jobs; chúng không “biến mất” chỉ vì Execute được Burst tối ưu.
- `JobHandle.Complete` được gọi **ngay sau Schedule** để phơi bày chi phí sync khi không làm việc khác song song. Đây là thiết kế benchmark có chủ đích, **không phải lịch Job System tối ưu nhất**.
- `OnDisable` Dispose buffers do component sở hữu. Nếu sau này để job chạy qua nhiều frame, **phải lưu JobHandle, Complete dependency trước khi Dispose hoặc dùng cơ chế Dispose(handle)** đúng phiên bản.
- `managedPositions` và `managedScores` vẫn là dữ liệu managed, còn `nativePositions`/`nativeScores` ở vùng nhớ native. Đây là **mô hình có hai bản dữ liệu**; mục tiêu bài là đo chi phí chuyển đổi đó.
- Null Transform được mô phỏng bằng `float3.zero` để code tập trung vào đo. Một hệ AI thật cần policy riêng để bỏ qua agent đã bị Destroy, thay đổi số lượng hoặc loại khỏi job.
- Không viết kết quả lên `Transform` trong mã mẫu để tránh trộn CPU transformation/physics/rendering vào chi phí math. Hệ gameplay thật phải đo thêm `Apply` khi kết quả tác động tới scene.

**Không dùng ví dụ như benchmark tuyệt đối giữa các thiết bị.** Tính năng Burst, IL2CPP/Mono, CPU architecture, worker count, safety checks, job debugger và nhiệt độ thiết bị ảnh hưởng mạnh đến kết quả.

## 9. Điều cần đo từ chính đoạn mã

| Marker | Cần ghi | Câu hỏi |
| --- | --- | --- |
| `Threat.CaptureTransforms` | Median/p95 CPU ms, Calls | Có đang mất thời gian chủ yếu vì đọc scene không? |
| `Threat.MainCompute` | C# compute ms | Giá gốc nếu chưa dùng Jobs là bao nhiêu? |
| `Threat.CopyIn` | Ms/bytes mỗi lượt | Cost từ managed sang native lớn không? |
| `Threat.Schedule` | Ms/số job/batch | Task quá nhỏ hoặc batch quá nhỏ? |
| `Threat.Complete` | Main-thread wait/stall | Job đã kịp chạy xong trước khi cần result không? |
| Worker Timeline | Job execution duration và overlap | Có thật sự chạy song song và tận dụng cores? |
| `Threat.CopyOut` | Ms/bytes | Có đang copy về nhiều dữ liệu hơn game cần? |
| `Threat.ConsumeResults` | Ms/Calls | Tổng hợp/áp kết quả có lấn át compute không? |
| Frame CPU/GPU | p50/p95 frame time | Tối ưu có ảnh hưởng frame thật không? |
| GC Alloc + Native memory | Bytes/allocations/capacity | Có đang tạo buffer/managed array liên tục? |

### Đọc Timeline đúng cách

Một job có thể chạy trên worker trong khi main thread vẫn thực hiện UI, animation hoặc render preparation. **Tổng CPU time tính trên mọi cores có thể tăng**, nhưng main-thread critical path giảm. Ngược lại, nếu lập tức gọi `Complete()` rồi đứng chờ, nhiều core không được tận dụng để che độ trễ.

**Không cộng thời gian các worker threads vào main thread theo kiểu cộng tuần tự.** Đọc CPU Timeline theo trục thời gian và xem phần overlap. Khi so benchmark, ưu tiên **wall-clock frame time/độ trễ đến lúc cần kết quả** và giới hạn CPU/thermal, không chỉ tổng ms của các samples.

### Kết quả số học phải đúng

Sau khi chuyển sang Burst, phép tính float có thể khác một chút do thứ tự/biến đổi tối ưu. So:

\[
|\mathrm{score}_{\mathrm{job}} - \mathrm{score}_{\mathrm{main}}|
\le \varepsilon_{\mathrm{abs}} +
\varepsilon_{\mathrm{rel}}
|\mathrm{score}_{\mathrm{main}}|.
\]

Chọn epsilon dựa trên độ nhạy gameplay. Nếu điểm số quyết định sát thương/hit validity trên network, cần yêu cầu **determinism hoặc reconciliation** rõ, không chỉ nói “khác 0,001 cũng được”.

## 10. Kích thước batch và số lượng agent tạo điểm hòa vốn

`IJobParallelFor.Schedule(count, innerloopBatchCount)` phân phối công việc theo batch. Batch quá nhỏ có thể tạo chi phí điều phối cao; batch quá lớn có thể khiến ít worker xử lý công việc hoặc tải giữa các worker không cân bằng.

| Tình huống | Batch size nên thử | Điều cần quan sát |
| --- | --- | --- |
| 100 agents, phép tính rất nhẹ | 32–128 hoặc giữ C# | Overhead schedule có lớn hơn compute? |
| 5.000 agents, math tương đối nặng | 32–128 làm điểm bắt đầu | Worker utilization và wait |
| 50.000 agents, mỗi agent nhiều phép tính | Thử 16, 32, 64, 128 | Distribution, cache và chunking |
| Agents có chi phí lệch nhau nhiều | Batch nhỏ hơn có thể cân bằng tải | Schedule overhead và tail latency |

**Không có một batch size tối ưu cho mọi job.** Trong bài mẫu, tất cả agents có cùng K nên workload đều; một hệ pathfinding hay collision candidate list có thể không đều. Batch là tham số cần đo, không phải “64 luôn nhanh nhất”.

### Vì sao số lượng đơn vị quan trọng?

Với N nhỏ, thời gian compute \(O(N)\) rất thấp nhưng schedule/copy có một mức chi phí cố định. Khi N tăng, việc chia compute ra nhiều cores mới có cơ hội vượt overhead. Điểm hòa vốn còn phụ thuộc:

- K hoặc **lượng việc CPU cho mỗi entity**.
- Số cores và mức độ bận của worker threads.
- Loại phép tính có tối ưu SIMD/Burst tốt không.
- Data cache locality và kích thước native buffers.
- Việc main thread có công việc độc lập để làm trước `Complete` không.
- Bao nhiêu output phải **copy về Apply cho GameObjects**.

Một phép tính nhẹ 100.000 lần có thể vẫn thua một phép tính phức tạp 10.000 lần ở góc độ lợi ích Job System nếu overhead chuyển dữ liệu và apply quá lớn.

## 11. Đừng gọi Complete quá sớm: overlap và độ trễ kết quả

Trong ví dụ ở mục 8:

~~~text
Main thread: Capture → CopyIn → Schedule → Complete [CHỜ] → CopyOut
Workers:                           [   Job Execute    ]
~~~

Hệ gameplay có thể cải thiện bằng cách:

~~~text
Main thread: Capture → CopyIn → Schedule → Xử lý việc độc lập → Complete → Apply
Workers:                           [    Job Execute     ]
~~~

Sự khác biệt là **job có thời gian chạy song song** trong lúc main thread làm công việc không dùng output đó.

### Hai chính sách

1. **Cần kết quả trong cùng frame:** schedule càng sớm càng hợp lý, giữ các tác vụ độc lập ở giữa, Complete sát thời điểm consume. Vẫn phải tính dependency và frame timing thực tế.
2. **Chấp nhận trễ một frame:** schedule ở frame N, ở frame N+1 hoàn tất và dùng output trước. Có thể cần **double buffering**, phân biệt frame ID/generation và kiểm tra tính hợp lệ khi agent bị spawn/despawn.

**`JobHandle.IsCompleted` không thay thế `Complete` khi muốn truy cập dữ liệu/giải phóng container**: sau khi đã thấy job xong, vẫn cần hoàn tất dependency theo hợp đồng Job System. Không tự đọc NativeArray khi job còn quyền ghi.

### Tính đúng của dữ liệu bị trễ

- Nếu hệ thống dùng score để vẽ minimap/crowd LOD, trễ một frame có thể chấp nhận.
- Nếu score quyết định hit confirmation hoặc bước vật lý tiếp theo, trễ một frame có thể làm sai tương tác.
- Nếu Player/Enemy có thể chết hoặc bị Destroy trước khi kết quả về, cần stable ID, generation và buffer index để không áp kết quả vào instance mới ở cùng vị trí mảng.

**Không pipeline chỉ để có số CPU đẹp** rồi bỏ qua latency gameplay. Cần thỏa cả performance budget và correctness contract.

## 12. Đừng đẩy dữ liệu trở về GameObjects nếu không cần

Ở ví dụ, `nativeScores.CopyTo(managedScores)` copy N kết quả vì ta muốn đánh giá đầy đủ cost. Trong game thật, chỉ một phần output có thể cần cập nhật gameplay presentation.

### Ba cấp độ dữ liệu

| Cách thiết kế | Luồng dữ liệu | Chi phí tiềm năng |
| --- | --- | --- |
| **Bridge toàn phần** | Transform → managed → native → job → managed → mọi Transform | Gather + hai copies + Apply lớn |
| **Bridge chọn lọc** | State native → job → những entity visible/changed mới Apply | Ít dữ liệu qua biên giới hơn |
| **Data-oriented lâu dài** | Native/ECS state → jobs → state native/chunk → rendering adapter | Ít copies, nhưng có chi phí kiến trúc và sync khác |

Ví dụ một job tính cờ “nguy hiểm” cho 20.000 kẻ địch nhưng HUD chỉ hiển thị **số lượng nguy hiểm**. Thay vì copy về 20.000 floats rồi tính tổng trên main, có thể thiết kế **reduction job** hoặc một cấu trúc output nhỏ. Tuy nhiên, reduction song song cần quản lý partial sums, dependencies và thứ tự phép cộng float; không nên giả định chỉ thêm một shared counter vào `IJobParallelFor` là an toàn.

### Những cách giảm Gather/Apply

- Lưu vị trí simulation trong **native state** rồi chỉ đồng bộ Transform của thực thể cần render/interaction.
- Nếu Transform chính là owner thật, xem API như `TransformAccessArray`/`IJobParallelForTransform` cho bài toán phù hợp, nhưng vẫn phải đo overhead và giới hạn API.
- Chia nhóm theo activity/visibility/LOD; không đưa agent ở xa không cần kết quả vào job mỗi frame.
- Batch changes: tránh gọi các setters gây layout/physics side effects nếu state không đổi.
- Gộp output theo vùng/chunk thay vì tạo một event C# riêng cho từng phần tử nếu gameplay cho phép.
- Không copy dữ liệu chỉ để log hoặc tạo GUI debug mỗi frame trong benchmark.

**Giữ gameplay authoritative rõ ràng.** Nếu một Transform được điều khiển đồng thời bởi physics, animation/root motion và job result, chi phí sync có thể chưa phải vấn đề lớn nhất; vấn đề đầu tiên là **quyền sở hữu state và thứ tự cập nhật**.

## 13. IJobParallelFor, Transform jobs và ECS không đồng nhất

Có nhiều mức độ áp dụng data-oriented:

### MonoBehaviour + tính toán tách riêng

- Dữ liệu gốc là GameObjects/Transforms.
- Một Job xử lý toán học trên NativeArray.
- Phần đóng gói/áp kết quả còn ở main thread.
- Thích hợp để **thử một bottleneck có ranh giới rõ**, ít thay kiến trúc.

### TransformAccessArray / IJobParallelForTransform

- Có API chuyên để đưa công việc Transform phù hợp vào job theo cơ chế Unity quản lý.
- Không cho phép tùy ý gọi `GetComponent`, tạo prefab hay thao tác mọi Unity API từ `Execute`.
- Chi phí duy trì `TransformAccessArray` khi spawn/despawn, việc đọc/ghi Transform và đồng bộ vẫn cần đo.
- Không coi nó là cách thay thế hoàn toàn ECS.

### Entities/DOTS (khi dự án chọn dùng)

- Game state được tổ chức thành **components/chunks** để systems/jobs xử lý dữ liệu theo nhóm.
- Nhiều trường hợp không cần liên tục marshal **MonoBehaviour → NativeArray** vì dữ liệu nguồn đã được lưu theo kiến trúc native/data-oriented.
- Đổi lại có chi phí chuyển kiến trúc, authoring/baking, bridging với animation/physics/UI, structural changes và bộ nhớ chunk.
- API `IJobEntity`, `IJobChunk`, Systems, baking và graphics integration **phụ thuộc Entities package version**; không sao chép ví dụ cũ mà không xem tài liệu đúng phiên bản.

**Không chuyển toàn bộ game sang ECS để tối ưu một vòng lặp 100 objects.** Nếu cấu trúc GameObject hiện tại vẫn đạt frame budget, đơn giản và dễ bảo trì có thể có lợi hơn mức tối ưu chưa được chứng minh.

## 14. Amdahl: tăng tốc một phần chưa chắc tăng FPS tương ứng

Giả sử trên main thread, một hệ compute chiếm **30%** thời gian một frame. Nếu tối ưu phần đó nhanh gấp **4 lần**, tốc độ tổng thể theo mô hình Amdahl là:

\[
S_{\mathrm{overall}} =
\frac{1}{(1-p)+\frac{p}{s}}
=
\frac{1}{0.70 + \frac{0.30}{4}}
\approx 1.29.
\]

Tức **tổng công việc tuần tự lý tưởng chỉ nhanh hơn khoảng 1,29 lần**, không phải 4 lần. Đây còn **chưa tính chi phí copy/schedule/Complete** hay một GPU bottleneck có thể giới hạn frame time.

### Phân tích ví dụ

| Điều kiện | Điều dự kiến |
| --- | --- |
| Compute chiếm 5% frame, tăng tốc 10× | Lợi ích tổng thể vẫn nhỏ |
| Compute chiếm 60% frame, tăng tốc 3× | Có nhiều tiềm năng hơn |
| Compute lớn nhưng Gather/Apply tăng mạnh | Lợi ích có thể mất |
| GPU-bound, CPU đã rảnh hoặc bị VSync cap | FPS có thể hầu như không đổi |
| Job chạy trên worker trong khi main bận | Có thể giảm critical path nếu dependency hợp lý |
| Dùng quá nhiều worker, CPU nhiệt/điện tăng | Mobile có thể chậm sau thời gian dài do throttling |

**Cần đo cả frame time p95/p99**, không chỉ giá trị trung bình và tổng CPU. Một hệ có throughput cao nhưng `Complete` thỉnh thoảng stall 15 ms có thể gây giật rõ rệt.

## 15. Chẩn đoán các tình huống “job nhanh nhưng game chậm”

| Hiện tượng | Khả năng cao | Cách kiểm tra |
| --- | --- | --- |
| `Threat.Schedule` rất nhỏ, FPS không tăng | Chi phí còn ở Complete hoặc GPU | CPU Timeline, GPU frame time |
| `Threat.Complete` cao | Complete quá sớm, workers bận, batch chưa phù hợp | Schedule sớm hơn, xem worker overlap |
| `Threat.CopyIn` tăng theo N | Copy full input mỗi frame | Xem có thể giữ state native không |
| `Threat.CaptureTransforms` chiếm phần lớn | Đọc hàng nghìn component rải rác | Chuyển ownership/cache/Transform jobs |
| `Threat.CopyOut` lớn nhưng HUD chỉ cần một số | Copy output dư thừa | Reduction/filtered output |
| Job chậm hơn C# ở N nhỏ | Schedule/copy cố định lớn so với compute | Giữ main thread hoặc gom batches |
| Job không nhanh dù N lớn | Iterations ít, contention, Burst không enabled | Kiểm tra Burst + worker timing |
| GC tăng khi dùng Job System | Tạo managed arrays/List/log strings mỗi frame | Reuse buffers và kiểm tra GC Alloc |
| Native memory tăng mỗi lần vào scene | Quên Dispose Persistent NativeArray | OnDisable/OnDestroy, owner lifecycle |
| Crash/NativeArray safety error | Dispose khi job còn chạy, data race | Complete dependencies, safety attributes |
| Gameplay sai sau 1 frame delay | Dùng output cũ cho agent mới | Stable ID/generation/version |
| C# và Burst ra điểm khác | Float math/optimization/order | Tolerance, validation và determinism policy |
| Chạy tốt trong Editor, mobile chậm | Device CPU/thermal khác | Development Player và chạy stress đủ lâu |
| Frame time không đổi dù compute giảm | GPU/render/VSync là giới hạn | GPU Profiler, Main/Render thread Timeline |

### Quy trình phân tích nhanh

1. Xác minh **kết quả số học đúng** cho cùng input.
2. Xác minh **nhiều agent** và đủ mức compute để job có cơ hội hòa vốn.
3. Đọc từng marker CopyIn/Schedule/Complete/CopyOut/Apply.
4. Xem **worker timeline**: job thực sự chạy trên những thread nào và overlap bao nhiêu.
5. Đo **native memory và allocations** sau nhiều vòng enable/disable.
6. Thử một thay đổi mỗi lần: batch size, K, N, schedule timing hoặc ownership state.
7. Kiểm tra **CPU/GPU frame time và hành vi gameplay** trên Player build.

## 16. Bài thực hành: tìm điểm hòa vốn của một job theo số agent

**Bối cảnh:** một game Unity 3D có Player và N agent Transforms. Người học cần đánh giá xem việc tính điểm khoảng cách như mục 7–8 có đáng đưa sang Burst Job System hay không.

### Dữ kiện kiểm thử

| Yếu tố | Giá trị |
| --- | --- |
| N agents | **100, 1.000, 10.000** |
| K phép lặp/agent | **4, 16, 64** |
| Batch sizes | **16, 64, 128** |
| Hai phương án | C# tuần tự và Job + Burst |
| Dữ liệu | Vị trí agent/Player không đổi giữa hai nhánh so sánh |
| Số warm-up | Ít nhất vài giây trước đo |
| Mẫu đo | 300–600 frames/ca nếu điều kiện cho phép |
| Chỉ số | p50/p95 frame ms, Capture/CopyIn/Schedule/Complete/CopyOut/Consume, GC, memory |
| Device | Desktop và thiết bị mobile target nếu có |
| Độ đúng | Score tổng trong sai số float đã thống nhất |

### Phần A — Thiết lập

1. Tạo scene benchmark riêng, thêm `ThreatScoreBenchmark` vào một GameObject.
2. Sinh các agent ở vị trí xác định bằng một seed cố định; tránh randomize mỗi lượt A/B.
3. Gán Transform references, chọn K = 16 và batch = 64.
4. Build **Development Player** có thể gắn Profiler, xác minh Burst compilation và worker threads theo cấu hình dự án.
5. Warm-up để tránh thời gian khởi tạo Job System/Burst/asset làm lệch ca đầu.

### Phần B — So từng biến

6. Với **N = 100, K = 16**, chạy C# rồi Job trên cùng dữ liệu. Ghi tổng các marker và frame time.
7. Giữ K = 16, đổi N lần lượt **1.000** và **10.000**; tìm số lượng mà Job bắt đầu tiết kiệm thời gian rõ ràng.
8. Giữ N = 1.000, đổi K = 4, 16, 64. Kiểm tra nếu compute càng nặng thì phần copy/schedule càng nhỏ so với công việc thật.
9. Giữ N = 10.000 và K = 16, thử batch = 16/64/128. Chọn theo kết quả Worker Timeline và Complete wait, không đoán.
10. Kiểm tra `LastAggregateScore` của hai nhánh trên input giống hệt; ghi sai số tuyệt đối và tương đối.
11. Tắt/bật GameObject nhiều lần hoặc thay kích thước agent array; native buffers phải được Dispose/recreate đúng, không tăng memory vô hạn.
12. Dùng một biến thể nâng cấp: giữ positions trực tiếp ở NativeArray hoặc chỉ trả một aggregate về main, rồi **đo giảm copy** và xác minh gameplay state có owner đúng.

### Bảng kết quả cần tự điền

| N | K | Mode | Capture ms | CopyIn+Out ms | Schedule+Complete ms | Compute ms | Frame p95 ms | Sai số |
| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 16 | Main | … | — | — | … | … | 0 |
| 100 | 16 | Job | … | … | … | Worker: … | … | … |
| 1.000 | 16 | Main | … | — | — | … | … | 0 |
| 1.000 | 16 | Job | … | … | … | Worker: … | … | … |
| 10.000 | 16 | Main | … | — | — | … | … | 0 |
| 10.000 | 16 | Job | … | … | … | Worker: … | … | … |

Các ô “…” là số liệu **phải đo trên build thật**. Không cộng worker CPU duration vào main-thread duration như thể chúng chạy tuần tự; dùng Timeline để xác định overlap.

### Tiêu chí nghiệm thu

- Cùng input và K cho kết quả tương đương giữa C# và Job.
- Có báo cáo **điểm hòa vốn theo N/K**, không chỉ một câu “Jobs nhanh hơn”.
- Đo riêng Gather/CopyIn/Schedule/Complete/CopyOut; không bỏ qua chi phí chuyển dữ liệu.
- Có chỉ ra khi nào main thread thật sự chờ và cơ hội schedule sớm/overlap.
- NativeArray Persistent được tái sử dụng và Dispose đúng lúc; không có safety error hoặc native memory tăng qua nhiều vòng.
- Có một phép thử thay data ownership để giảm số lần chuyển qua biên giới managed/native.
- FPS/CPU/GPU, p95 và hành vi gameplay được kiểm tra trên thiết bị đích, không chỉ Editor.
- Kết luận gắn với **số lượng entity, số phép toán/agent, mức độ chấp nhận trễ và độ phức tạp bảo trì**.

## 17. Câu hỏi ôn tập

1. Vì sao `IJobParallelFor.Execute` không thể tùy ý truy cập mọi `MonoBehaviour` và `GameObject`?
2. Một job có chi phí Execute thấp hơn C# nhưng tổng frame chậm hơn có thể do những giai đoạn nào?
3. `BurstCompile`, Job System và data-oriented layout đem lại ba loại lợi ích gì khác nhau?
4. Vì sao Schedule nhanh không có nghĩa job đã tính xong?
5. `JobHandle.Complete()` có thể làm main thread đứng chờ trong tình huống nào?
6. Vì sao nên schedule sớm rồi mới Complete sát lúc cần kết quả?
7. Khi nào chấp nhận output trễ một frame và rủi ro của nó là gì?
8. Với N agents, một `float3` input và một `float` output tương ứng tối thiểu bao nhiêu bytes dữ liệu một lượt?
9. Dùng hai bản managed/native đồng thời có thể tăng memory footprint ra sao?
10. Tại sao persistent native buffers phải Dispose theo owner?
11. `Allocator.TempJob` khác `Allocator.Persistent` về vòng đời và trách nhiệm gì?
12. Vì sao resize NativeArray khi job chưa Complete là nguy hiểm?
13. Batch size nhỏ hơn luôn tốt hơn không? Cần đo những chỉ số nào?
14. Dữ liệu đã nằm trong ECS chunks giúp giảm chi phí cầu nối ở điểm nào?
15. `TransformAccessArray` có thay thế hoàn toàn ECS hoặc xóa mọi chi phí Transform không?
16. Tại sao phép cộng Total Time của nhiều worker threads không bằng frame wall time?
17. Amdahl cho biết gì khi chỉ 10% frame là đoạn code có thể tăng tốc?
18. Những trường hợp nào khiến GPU/VSync giới hạn FPS dù main compute đã nhanh hơn?
19. Vì sao cần kiểm tra sai số số học giữa Burst và code C#?
20. Một benchmark hợp lệ cần giữ cố định những biến nào trước khi so main thread và jobs?

**Kết luận:** Đánh giá Jobs trong Unity phải tính **toàn bộ đường dữ liệu**, từ scene/MonoBehaviour tới NativeArray, qua Schedule/Execute/Complete rồi trở về hệ gameplay. Burst và worker threads chỉ có lợi nếu phần compute đủ lớn, dependencies hợp lý và không bị **Gather/Copy/Apply** lấn át. Dữ liệu đã được sở hữu lâu dài theo hướng data-oriented thường giúp giảm cầu nối hơn việc copy toàn bộ GameObjects mỗi frame. Hãy đo điểm hòa vốn theo N/K, xem Worker Timeline, kiểm tra kết quả và bộ nhớ, rồi quyết định bằng **Player build của thiết bị đích**, không bằng một benchmark Execute tách rời.

